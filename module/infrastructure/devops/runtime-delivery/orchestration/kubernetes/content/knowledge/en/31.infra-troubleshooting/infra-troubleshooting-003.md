# Lỗi đường truyền giữa Pod, giữa node và tới dịch vụ ngoài

> **Chương:** Chẩn đoán hạ tầng
>
> **Bối cảnh:** Một ứng dụng Kubernetes có thể ở trạng thái Running, đạt số replica mong muốn nhưng vẫn không liên lạc được với backend trong cùng cluster hoặc với dịch vụ bên ngoài. Bài học kết hợp Pod, Deployment, Service, CNI, DNS, NetworkPolicy, scheduling, RBAC và quan sát hệ thống để xác định điểm đứt của đường truyền, kiểm chứng bằng dữ liệu và khắc phục an toàn.

## 1. Học cách xác định đường truyền bị lỗi ở đâu

Sau bài này, người học có thể:

1. Vẽ và kiểm tra ba đường đi: **Pod → Pod**, **Pod ở node A → Pod ở node B**, **Pod → dịch vụ ngoài cluster**.
2. Phân biệt trục trặc **DNS**, **Service discovery**, **Service load balancing**, **CNI/routing**, **NetworkPolicy**, **firewall/NAT** và **ứng dụng/TLS**.
3. Chọn phép thử **cùng nguồn, cùng đích, cùng giao thức và cổng** để khoanh vùng; không kết luận từ một lệnh ping thất bại.
4. Đọc Pod/Node status, EndpointSlice, sự kiện, nhãn chính sách và metrics/log phù hợp trước khi thay đổi hạ tầng.
5. Đề xuất phương án khắc phục dựa trên tác động tới dịch vụ và xác nhận hệ thống trở về trạng thái mong muốn.

### Ba đường đi phải phân biệt

~~~mermaid
flowchart LR
    subgraph N1["Node A"]
        P1["Pod frontend"]
        P2["Pod checkout-api"]
        C1["CNI datapath / veth"]
        P1 --> C1
        C1 --> P2
    end
    subgraph N2["Node B"]
        C2["CNI datapath / veth"]
        P3["Pod checkout-api"]
        C2 --> P3
    end
    C1 <-- "underlay / overlay; route + firewall + MTU" --> C2
    P1 -. "DNS" .-> DNS["CoreDNS / cluster DNS"]
    P1 -. "Service VIP hoặc eBPF LB" .-> S["Service checkout-api"]
    S -. "endpoint được chọn" .-> P2
    S -. "endpoint được chọn" .-> P3
    C1 --> GW["Egress NAT / proxy / gateway"]
    GW --> EXT["Dịch vụ ngoài cluster"]
~~~

Sơ đồ chỉ thể hiện **đường đi logic**. Trong triển khai thật, Service ClusterIP không nhất thiết là một giao diện mạng có IP đang lắng nghe; kube-proxy dùng iptables/IPVS hoặc một datapath eBPF có thể chuyển tiếp/lựa chọn endpoint. CNI có thể dùng overlay, native routing, BGP hoặc giải pháp cloud; không được mặc định mỗi cluster đều có VXLAN hay kube-proxy.

**Từ góc nhìn người dùng:** lỗi 5xx, timeout hoặc độ trễ tăng mới là tín hiệu chính để xác định mức nghiêm trọng. Việc một kết nối ICMP/ping thất bại, một counter drop tăng hoặc một Pod chưa sẵn sàng là bằng chứng hỗ trợ điều tra, chưa đủ kết luận toàn dịch vụ bị gián đoạn.

## 2. Thu thập bối cảnh trước khi chạy thử

Một kết quả thử kết nối chỉ có giá trị nếu biết **ai gọi ai**. Ghi lại đầy đủ:

| Thành phần | Cần ghi nhận | Vì sao quan trọng |
| --- | --- | --- |
| **Nguồn** | Cluster, namespace, Pod, container, nhãn, node, Pod IP | NetworkPolicy áp dụng theo Pod/namespace; một nguồn ở node khác có thể đi tuyến khác |
| **Đích** | Tên DNS, Service, Pod IP hoặc FQDN bên ngoài; IP sau phân giải | Phân biệt lỗi discovery, load balancing và đường truyền |
| **Giao thức** | TCP/UDP, port, HTTP path, HTTPS/SNI, DNS A/AAAA | Ping thành công không chứng minh TCP 443 hoặc UDP 53 hoạt động |
| **Thời điểm** | Mốc bắt đầu, kéo dài bao lâu, chỉ lúc rollout/scale hay liên tục | Đối chiếu thay đổi policy, node, CNI, DNS, version |
| **Phạm vi** | Một Pod, toàn Deployment, một node/zone hay nhiều dịch vụ | Giúp tìm yếu tố chung và chọn owner đúng |
| **Kết quả lỗi** | NXDOMAIN, SERVFAIL, timeout, connection refused, reset, lỗi TLS hay HTTP 403/500 | Mỗi loại đi qua các lớp khác nhau |

Ví dụ: **frontend** ở namespace **shop** gọi **checkout-api.shop.svc.cluster.local:8080**. Nếu gọi tên DNS lỗi, cần thử tiếp **ClusterIP** và **Pod IP** từ **cùng Pod nguồn**. Nếu từ Pod A lỗi nhưng từ Pod B thành công, so sánh node, network policy, nhãn, route và endpoint được chọn trước khi suy đoán lỗi toàn cluster.

### Phân biệt các triệu chứng thường gặp

| Triệu chứng | Điều đã biết | Chưa thể kết luận |
| --- | --- | --- |
| **NXDOMAIN** | DNS trả lời tên không tồn tại theo ngữ cảnh truy vấn | Không đồng nghĩa CNI đứt; có thể sai tên/namespace/search domain |
| **SERVFAIL** | Resolver không xử lý được truy vấn | Có thể là lỗi upstream, cấu hình CoreDNS hoặc dependency |
| **DNS timeout** | Không nhận phản hồi trong thời hạn | Có thể chặn UDP/TCP 53, DNS quá tải, route hoặc NetworkPolicy |
| **TCP connect timeout** | Bắt tay TCP không hoàn tất kịp | Có thể drop bởi policy/firewall, route, host/endpoint không đáp ứng |
| **Connection refused** | Có phản hồi từ một thành phần mạng từ chối kết nối | Thường liên quan port không lắng nghe/đích sai; không xác định chắc ai phát RST |
| **Connection reset** | Kết nối bị ngắt sau hoặc trong lúc thiết lập | Có thể do ứng dụng, proxy, middlebox hoặc timeout |
| **TLS certificate error** | Đã đi tới bước kiểm tra chứng chỉ | Kiểm tra CA, tên host/SNI, thời gian hệ thống và proxy |
| **HTTP 401/403/404/500** | Có phản hồi HTTP | Thường điều tra authorization/routing/ứng dụng trước khi quy cho mạng thuần túy |

**Nguyên tắc thử:** luôn dùng giao thức và port mà ứng dụng thật sử dụng. ICMP thường không được bật hoặc bị giới hạn; ClusterIP của Service cũng không có nghĩa phải trả lời ping.

## 3. Chẩn đoán theo ma trận kết nối

Tách từng lớp bằng phép thử từ **đúng Pod nguồn** hoặc một ephemeral debug container trong **cùng Pod đó**. Một Pod debug được tạo riêng có thể mang nhãn khác, ở node khác và chịu NetworkPolicy khác; kết quả của nó chỉ mang tính tham khảo nếu điều kiện khác workload thật.

| Phép thử từ Pod nguồn | Nếu thành công | Nếu thất bại |
| --- | --- | --- |
| Tra DNS tên Service | Resolver biết Service và trả về bản ghi | Kiểm tra tên, namespace, search domain, kube-dns/CoreDNS và policy DNS |
| TCP/HTTP tới **Pod IP** đích | Có đường đi tới backend cụ thể | Kiểm tra app listening, Pod IP, CNI, routing, policy, host firewall |
| TCP/HTTP tới **Service ClusterIP** | Đường đi Service và lựa chọn endpoint hoạt động | Nếu Pod IP được mà Service IP không: kiểm tra Service, EndpointSlice, kube-proxy/eBPF LB |
| TCP/HTTP tới **Service DNS** | DNS + Service + backend hoạt động | So sánh trực tiếp với ClusterIP để tách DNS |
| TCP/TLS tới **FQDN ngoài cluster** | DNS, egress, NAT/proxy và đích đáp ứng | Tách lần lượt DNS, IP/route, egress policy, SNAT, firewall, proxy/TLS |
| Cùng phép thử từ Pod ở **node khác** | Loại bớt giả thuyết lỗi toàn cluster | So sánh network path, node, MTU, firewall, CNI và endpoint trên từng node |

Với Service có nhiều endpoint, kết quả có thể **lúc được lúc không** nếu chỉ một backend lỗi. Chạy nhiều lần và ghi rõ IP backend thực sự được phục vụ (qua log/trace hoặc đáp ứng test), đồng thời kiểm tra readiness và EndpointSlice. Một lần curl thành công không chứng minh mọi replica đều kết nối được.

### Lệnh nền tảng chỉ đọc

~~~bash
# Nguồn, đích, node đang chạy, nhãn áp dụng policy
kubectl -n shop get pods -o wide --show-labels
kubectl get nodes -o wide
kubectl -n shop get deploy,svc -o wide

# Service và endpoint
kubectl -n shop describe svc checkout-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api -o yaml

# Sự kiện và cấu hình NetworkPolicy
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get networkpolicy -o yaml
kubectl get networkpolicy -A
kubectl get namespaces --show-labels
~~~

Tên namespace và resource là ví dụ. Chỉ dùng các câu lệnh với tên đã kiểm tra trong cluster thực; một số môi trường có chính sách cấp quyền RBAC hạn chế đọc events, policies hoặc EndpointSlice.

## 4. Pod ↔ Pod trong cùng node: kiểm tra ứng dụng và datapath nội bộ

Mỗi Pod thông thường có **network namespace** riêng, Pod IP và các container trong cùng Pod chia sẻ network namespace. CNI thực hiện kết nối interface và cấu hình đường truyền trên node; datapath có thể dựa trên veth/bridge, routing, iptables/nftables hoặc eBPF tùy plugin.

Điều cần xác minh theo thứ tự:

1. **Đích có còn tồn tại và Ready?** Pod IP thay đổi khi Pod bị tái tạo; IP đang dùng có thể là bản ghi cũ hoặc Pod đã kết thúc.
2. **Ứng dụng có lắng nghe đúng cổng và địa chỉ?** Một server chỉ bind **127.0.0.1** bên trong Pod sẽ không nhận kết nối trực tiếp từ Pod khác qua Pod IP; cần bind địa chỉ phù hợp, thường **0.0.0.0** cho IPv4.
3. **NetworkPolicy của nguồn và đích có cho phép?** Nguồn cần được cho phép **egress** nếu bị egress-isolated, đích cần cho phép **ingress** nếu bị ingress-isolated.
4. **Service hoặc proxy trung gian có can thiệp?** Nếu thử trực tiếp Pod IP, loại bỏ được một phần cơ chế Service load balancing nhưng có thể vẫn đi qua sidecar hoặc chính sách CNI.
5. **Datapath và node firewall có drop?** Nếu cùng node mà TCP timeout, dùng CNI flow logs/drop logs hoặc packet capture có kiểm soát tại hai đầu để tìm nơi gói tin dừng lại.

Một kết nối thất bại do server không lắng nghe có thể thể hiện **connection refused**; lỗi routing/policy thường là **timeout**, nhưng hành vi chính xác tùy implementation. Không nên biến sự khác biệt đó thành quy tắc tuyệt đối.

### Kiểm tra socket của container khi có công cụ

~~~bash
# Trong Pod nguồn hoặc ephemeral debug container ở cùng Pod
ip addr
ip route
cat /etc/resolv.conf
ss -lnt
nc -vz -w 3 10.244.1.20 8080
curl -sv --connect-timeout 3 --max-time 8 http://10.244.1.20:8080/ready
~~~

**10.244.1.20** chỉ là IP ví dụ: thay bằng **Pod IP thực tế** và đường dẫn health check phù hợp. Không phải image nào cũng có **ip**, **ss**, **nc** hoặc **curl**; có thể dùng ephemeral debug container nếu chính sách và quyền cluster cho phép. Một debug container trong cùng Pod chia sẻ network namespace, giúp giữ đúng đường đi của nguồn, dù nó không nhất thiết có cùng process namespace hoặc quyền truy cập file của container ứng dụng.

## 5. Pod ↔ Pod ở hai node: CNI, underlay, overlay và MTU

Đây là bước khác biệt quan trọng so với Pod trên cùng node. Với yêu cầu Kubernetes thông thường, Pod IP phải liên lạc được xuyên node mà ứng dụng không tự quản NAT giữa các Pod, trừ khi chính sách mạng chủ động hạn chế. Để đạt điều đó, cluster cần một **đường định tuyến hợp lệ** từ node nguồn đến Pod CIDR/node đích và đường hồi đáp tương ứng.

### Các cơ chế có thể gặp

| Datapath | Những thứ cần kiểm tra | Dạng lỗi đặc trưng |
| --- | --- | --- |
| **Overlay VXLAN/Geneve hoặc tunnel khác** | Tunnel endpoint, route, interface overlay, traffic được encapsulate và cổng tunnel do CNI cấu hình | Cùng node được, khác node timeout; bị chặn tunnel hoặc MTU |
| **Native routing/BGP** | Route tới Pod CIDR, neighbor/peering, cloud route table, giao thông hai chiều | Một hoặc nhiều dải Pod IP không có route hoặc route sai |
| **Cloud CNI dùng IP VPC/VNet** | Gắn NIC/IP, subnet route, security group/NACL, quota IP | Pod Pending do thiếu IP hoặc cross-node bị firewall/chính sách cloud |
| **CNI eBPF** | Node/Pod endpoint identity, policy, map/program, drop reason, chế độ tunneling/native | Service hoặc Pod connectivity không đồng đều theo node/endpoint |

Không tự suy đoán plugin đang dùng dựa vào tên metric hoặc một interface. Có cluster triển khai đường truyền trực tiếp mà **không dùng overlay**, nên việc không thấy VXLAN không phải lỗi.

### Dấu hiệu phân biệt lỗi xuyên node

- **Pod cùng node truy cập nhau được, khác node timeout:** ưu tiên kiểm tra tuyến liên node, CNI, firewall, encapsulation, routing bất đối xứng và MTU.
- **Chỉ các Pod đặt trên một node bị lỗi:** kiểm tra trạng thái CNI agent của node đó, interface, địa chỉ IP, route và tình trạng node.
- **Chỉ các kết nối payload lớn bị treo, request nhỏ thành công:** nghĩ đến **MTU/MSS/PMTUD**, nhất là khi tunnel thêm header làm giảm MTU hiệu dụng.
- **Chỉ traffic trả về không tới nơi:** kiểm tra route hồi đáp, SNAT và stateful firewall/conntrack.
- **Lỗi xuất hiện sau khi scale hoặc thêm node:** đối chiếu node mới với node cũ, CIDR allocation, route table và chính sách firewall.

### Lệnh kiểm tra ở tầng Kubernetes

~~~bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME
kubectl -n shop get pods -o wide
kubectl -n shop describe pod POD_NAME
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

Trong hạ tầng được cấp quyền, kỹ sư node/CNI có thể đọc **ip route**, **ip -s link**, **ip rule**, **tracepath**, thông số MTU và log của agent CNI trên **hai node**. Ví dụ trên Linux:

~~~bash
ip addr
ip route
ip -s link
ip route get 10.244.2.15
tracepath 10.244.2.15
~~~

IP ví dụ phải được thay bằng Pod IP thực tế. Các lệnh này cần chạy trong **network namespace phù hợp** và chỉ với quyền vận hành được cấp; route tra cứu trong container không đồng nhất với route tại host. Packet capture trên host/CNI cần được thực hiện có kiểm soát, tối thiểu thời gian và hạn chế nội dung nhạy cảm.

### MTU và đường hồi đáp

Một giao diện có MTU **1500** không đảm bảo mọi đường giữa hai Pod truyền được payload 1500 byte: overlay có thể làm phần payload hữu dụng nhỏ hơn. Nếu một gói quá lớn cần phân mảnh hoặc báo lỗi Path MTU nhưng ICMP cần thiết bị chặn, kết nối có thể **kết nối TCP thành công rồi treo khi truyền dữ liệu lớn**. Kiểm tra MTU hiệu dụng ở hai đầu, tunnel, cấu hình CNI, TCP MSS và Path MTU Discovery trước khi chỉnh sửa. Đừng hạ MTU toàn cluster chỉ vì một lệnh ping lớn thất bại.

**Lưu ý về cổng tunnel:** VXLAN thường dùng UDP 4789 và Geneve thường dùng UDP 6081, nhưng cổng, transport và đường tunnel thực tế do cấu hình CNI quyết định. Kiểm tra tài liệu/cấu hình của plugin và firewall trên cluster thật; không mở hàng loạt cổng theo danh sách mặc định.

## 6. Service và EndpointSlice: Pod IP được nhưng ClusterIP lỗi

Service là abstraction để client tìm các Pod backend qua tên và virtual IP (với Service kiểu ClusterIP). Service **selector** chọn Pod qua nhãn; **EndpointSlice** mô tả các endpoint; readiness và các điều kiện endpoint quyết định Pod nào được ưu tiên phục vụ tùy cấu hình Service.

Thứ tự điều tra:

1. **Đúng Service và namespace?** Tên **checkout-api.shop.svc.cluster.local** dùng cluster domain phổ biến **cluster.local**, nhưng domain có thể được tùy chỉnh.
2. **Service port và targetPort hợp lệ?** Ví dụ client gọi Service port 80, nhưng container thực lắng nghe 8080. Nếu targetPort là tên, kiểm tra tên cổng container.
3. **Service selector có khớp Pod labels?** Nếu không có endpoint, kiểm tra label mismatch hoặc backend không Ready.
4. **EndpointSlice có IP/port đúng và endpoint healthy?** Pod đang chạy nhưng readiness thất bại có thể bị loại khỏi luồng Service thông thường.
5. **Datapath của Service hoạt động?** Nếu gọi Pod IP thành công nhưng ClusterIP thất bại từ cùng nguồn, kiểm tra kube-proxy (nếu dùng) hoặc load balancer eBPF và policy áp dụng trên đường Service.

~~~bash
kubectl -n shop get svc checkout-api -o yaml
kubectl -n shop get pods --show-labels -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api -o yaml
kubectl -n shop describe deployment checkout-api
~~~

Nếu Service là **headless** (clusterIP: None), DNS có thể trả thẳng IP endpoint thay vì một virtual ClusterIP. Nếu Service dùng **ExternalName**, DNS trả bản ghi kiểu alias; không kiểm tra nó như ClusterIP. Nếu sử dụng Service Mesh, sidecar hoặc ambient proxy có thể làm thay đổi luồng L4/L7, chính sách và biểu hiện lỗi.

### Ví dụ phân tách nguyên nhân

Từ cùng Pod frontend, **curl tới Pod IP:8080 thành công**, nhưng **curl tới ClusterIP:80 bị timeout**. Đừng vội sửa DNS. Kiểm tra **Service port=80, targetPort=8080**, EndpointSlice và datapath Service trước. Nếu **ClusterIP:80 thành công nhưng checkout-api.shop.svc.cluster.local không phân giải**, vấn đề tập trung ở tên/DNS.

Một Service không có endpoint thường khiến kết nối không thành công nhưng hình thức lỗi có thể khác theo datapath. Vì vậy, **đọc EndpointSlice** là bằng chứng tốt hơn việc suy đoán từ một kiểu thông báo curl.

## 7. DNS: lỗi tên, lỗi truy vấn và lỗi tới resolver

Pod thường nhận cấu hình DNS trong **/etc/resolv.conf** từ kubelet. Dịch vụ DNS của cluster (thường là CoreDNS) trả lời tên Service và chuyển tiếp tên bên ngoài tùy cấu hình. Resolver có thể áp dụng **search domains** và **ndots**, dẫn tới nhiều truy vấn trước khi tới tên cuối cùng.

Ví dụ tên:

- **checkout-api**: có thể phân giải nhờ search path nếu client ở namespace **shop**.
- **checkout-api.shop**: có thể hoàn chỉnh thành tên Service trong cluster tùy cấu hình resolver.
- **checkout-api.shop.svc.cluster.local**: dạng đầy đủ theo cluster domain thông dụng.
- **api.partner.example**: tên ngoài cluster, có thể được forward đến resolver upstream.

### Các phép thử DNS

~~~bash
# Trong debug container dùng cùng network namespace với Pod nguồn
cat /etc/resolv.conf
dig +time=2 +tries=1 checkout-api.shop.svc.cluster.local A
dig +time=2 +tries=1 checkout-api.shop.svc.cluster.local AAAA
dig +time=2 +tries=1 api.partner.example A
dig +tcp +time=2 +tries=1 api.partner.example A
~~~

Tên **api.partner.example** chỉ là placeholder: thay bằng FQDN bên ngoài được phép kiểm tra. Lựa chọn bản ghi **A/AAAA** quan trọng trong cluster dual-stack; DNS có thể trả IPv6 nhưng đường egress IPv6 không hoạt động, hoặc ứng dụng ưu tiên một address family không khả dụng.

Ở lớp Kubernetes:

~~~bash
kubectl -n kube-system get services
kubectl -n kube-system get pods -o wide
kubectl -n shop get networkpolicy
~~~

Đừng mặc định Service DNS tên **kube-dns**, CoreDNS chạy ở kube-system hay mang nhãn cố định trong mọi cluster. Xác minh cấu hình thực tế của nhà cung cấp. Nếu dùng **NodeLocal DNSCache**, truy vấn có thể đi đến IP cache trên node trước khi tới CoreDNS; kiểm tra daemon/cache tương ứng.

**Cách đọc lỗi:**

| Kết quả | Đường kiểm tra tiếp |
| --- | --- |
| Service FQDN trả NXDOMAIN | Kiểm tra lỗi chính tả, namespace, Service tồn tại, cluster domain |
| Trả SERVFAIL | Kiểm tra CoreDNS, upstream resolver, forward policy, tải và log DNS |
| Timeout cả UDP lẫn TCP 53 | Kiểm tra reachability tới resolver, NetworkPolicy, CNI và DNS service health |
| UDP timeout nhưng TCP 53 hoạt động | Xem firewall/NetworkPolicy hoặc vấn đề UDP; không mặc định chỉ do kích thước gói |
| Chỉ tên bên ngoài lỗi | Kiểm tra DNS forwarding, upstream, split-horizon, proxy resolver |
| DNS phân giải được nhưng TCP tới IP lỗi | Chuyển sang route, policy, NAT/firewall hoặc dịch vụ đích |

**DNS query thành công không chứng minh HTTPS thành công.** Sau khi phân giải, ứng dụng còn phải mở TCP, thương lượng TLS/SNI và nhận phản hồi đúng từ đích.

## 8. NetworkPolicy: phân biệt ingress và egress

NetworkPolicy chuẩn của Kubernetes quy định lưu lượng **đến** và **đi từ** một nhóm Pod trong một namespace, chủ yếu ở lớp IP/port/protocol. **NetworkPolicy chỉ có hiệu lực khi CNI/network plugin thực thi nó**. Các nền tảng có thể bổ sung chính sách cluster-wide riêng ngoài API chuẩn; cần xác nhận cơ chế đang được sử dụng.

### Bốn quy tắc cần nhớ

1. **Mặc định, nếu không có policy khác áp dụng**, một Pod không bị cô lập bởi Kubernetes NetworkPolicy. Khi có policy chọn Pod và khai báo **Ingress**, Pod đó bị ingress-isolated; tương tự với **Egress**.
2. **Các policy có tính cộng gộp**: một kết nối được cho phép nếu có bất kỳ rule áp dụng nào cho phép theo hướng tương ứng. Không có cơ chế “deny override allow” trong API NetworkPolicy chuẩn.
3. Nếu **nguồn** bị egress-isolated và **đích** bị ingress-isolated, cả hai hướng quyền tương ứng phải cho phép đường truyền. Cho phép ingress ở đích **không tự mở** egress ở nguồn.
4. **podSelector** trong một rule chọn Pod cùng namespace với policy nếu không kèm namespaceSelector; **namespaceSelector** chọn namespace theo nhãn. Khi hai selector nằm **trong cùng phần tử** của danh sách from/to, điều kiện kết hợp theo AND; hai phần tử riêng là OR.

### Ví dụ chỉ cho Pod frontend gọi checkout-api

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-ingress-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: checkout-api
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
~~~

Policy trên **chọn các Pod checkout-api** trong namespace **shop** và cho phép TCP 8080 từ Pod có nhãn **app=frontend** cũng trong **shop**. Nó không cho phép truy cập từ frontend ở namespace khác; phải thêm **namespaceSelector** thích hợp khi thực sự cần. Nó cũng không tự giải quyết chính sách **egress** đang áp dụng cho nguồn. Port trong policy là port đích thực sự của Pod sau khi dịch địa chỉ tới endpoint, không nhất thiết là Service port được client gọi.

**Cảnh báo lab:** khi policy này chọn checkout-api, các kết nối ingress không được rule nào khác cho phép có thể bị chặn, gồm health checks từ workload khác, scraper hoặc traffic từ namespace khác. Không áp dụng trực tiếp vào production trước khi kiểm tra luồng phụ thuộc và chính sách hiện hữu. Cơ chế xử lý traffic từ node/kubelet có thể phụ thuộc plugin.

### Kiểm tra chính sách theo nhãn thật

~~~bash
kubectl -n shop get pods --show-labels
kubectl get namespaces --show-labels
kubectl -n shop get networkpolicy -o yaml
kubectl -n shop describe networkpolicy checkout-ingress-from-frontend
~~~

Nếu lệnh cuối báo policy không tồn tại, đó chỉ là tên minh họa. Với policy có **namespaceSelector**, kiểm tra nhãn namespace hiện hành; với **podSelector**, kiểm tra nhãn Pod đang chạy, không chỉ labels trong Deployment template mong muốn.

**DNS egress là ca đặc biệt:** một policy default-deny egress có thể chặn UDP/TCP 53 tới resolver, khiến ứng dụng báo lỗi “không tìm thấy host” dù đường TCP tới địa chỉ IP đích vẫn hoạt động. Muốn mở DNS cần đúng Pod/namespace selector, đích resolver và cả protocol/port theo cấu hình thực tế, kể cả NodeLocal DNSCache nếu dùng.

## 9. Pod → dịch vụ ngoài cluster: DNS, SNAT, gateway, proxy và TLS

Một kết nối từ Pod tới Internet, API đối tác hoặc dịch vụ trong VPC/VNet khác có thể đi qua nhiều lớp:

~~~mermaid
flowchart LR
    A["Ứng dụng trong Pod"] --> B["DNS lookup"]
    B --> C["Pod egress / NetworkPolicy"]
    C --> D["CNI routing"]
    D --> E["Node SNAT / egress gateway / NAT gateway"]
    E --> F["Firewall / proxy / đường mạng ngoài"]
    F --> G["Đích TCP + TLS + HTTP"]
    G -. "response path" .-> A
~~~

Không phải mọi cluster đều SNAT tại node: có hệ thống dùng VPC-native Pod IP, egress gateway hoặc proxy định tuyến; một số traffic tới subnet nội bộ không SNAT. Xác định **IP nguồn mà bên ngoài thực sự nhìn thấy** qua log egress/proxy hoặc thông tin của nền tảng trước khi cấu hình allowlist.

### Phân tích theo bước

1. **DNS:** FQDN có trả A/AAAA đúng? Có split-horizon DNS, private endpoint hoặc resolver doanh nghiệp không?
2. **NetworkPolicy/egress firewall:** có policy chọn Pod nguồn; có chặn IP/port đích hoặc cổng 53 không?
3. **Route và NAT:** node/subnet có route đến NAT gateway, Internet gateway, peering/VPN/private link hay egress gateway phù hợp? Return path có hợp lệ không?
4. **Security group, NACL, firewall doanh nghiệp:** cho phép đúng source IP/SNAT IP, destination, port và luồng phản hồi chưa?
5. **Proxy:** ứng dụng có dùng **HTTP_PROXY, HTTPS_PROXY, NO_PROXY** không? Địa chỉ Service nội bộ có bị đẩy nhầm qua proxy?
6. **TLS/SNI và ứng dụng:** tên host có khớp chứng chỉ; CA trust đúng; thời gian node/container đúng; đích có chính sách authentication/rate limit không?

**Cách tách lỗi DNS và đường TCP** từ môi trường được phép thử:

~~~bash
# Trong cùng network namespace của client bị lỗi
dig +time=2 +tries=1 api.partner.example A
curl -v --connect-timeout 5 --max-time 12 https://api.partner.example/

# Nếu đã xác minh IP của đích, có thể bỏ qua bước DNS mà vẫn giữ Host/SNI:
curl -v --connect-timeout 5 --max-time 12 \
  --resolve api.partner.example:443:203.0.113.25 \
  https://api.partner.example/
~~~

Tên và IP **api.partner.example / 203.0.113.25** chỉ là ví dụ tài liệu, **không phải đích để chạy trực tiếp**. Thay cả hai bằng FQDN và địa chỉ đã xác minh thuộc hệ thống được phép kiểm tra. **--resolve** giúp kiểm chứng DNS với cùng HTTPS Host/SNI; không dùng **-k/--insecure** làm cách xử lý lỗi TLS vì nó che lỗi chứng chỉ thực sự.

### Lỗi chỉ xuất hiện khi traffic tăng

Ngay cả khi DNS và route đúng, kết nối vẫn có thể gián đoạn do **conntrack table đầy**, **NAT port exhaustion**, timeout của stateful firewall, tăng retry/concurrency hoặc quá tải proxy. Dấu hiệu thường là timeout ngẫu nhiên, lỗi theo giờ cao điểm hoặc chỉ một node/subnet bị ảnh hưởng. Kiểm tra metrics/log của conntrack, egress gateway, NAT gateway và TCP retransmissions; đối chiếu request rate và số kết nối mới thay vì quy tất cả cho DNS.

### Điểm cần chú ý với IPv6 và dual-stack

Một FQDN có thể trả cả **A** và **AAAA**. Nếu ứng dụng ưu tiên IPv6 trong khi cluster không có egress IPv6 hợp lệ, truy cập có thể chậm hoặc timeout tùy hành vi fallback. So sánh cùng endpoint bằng IPv4/IPv6 khi công cụ hỗ trợ; không tắt IPv6 toàn cluster chỉ để xử lý một service chưa xác minh.

## 10. Lệnh chẩn đoán chuyên sâu và giới hạn quyền

**Ưu tiên công cụ có sẵn ở Pod nguồn.** Nếu image tối giản không có curl/dig/ip, dùng một **ephemeral debug container** trong Pod nguồn với image đã được tổ chức phê duyệt. Cần quyền RBAC để tạo ephemeral container, và một số cluster chặn bằng admission/security policy.

Ví dụ:

~~~bash
# Xem tên Pod và container nguồn
kubectl -n shop get pods -o wide
kubectl -n shop get pod FRONTEND_POD -o jsonpath='{.spec.containers[*].name}'

# Khi được phép, mở ephemeral debug container trong chính Pod đó
kubectl -n shop debug -it pod/FRONTEND_POD \
  --image=nicolaka/netshoot:v0.13 \
  --target=frontend -- /bin/bash
~~~

Thay **FRONTEND_POD** và tên container theo thông tin thực. Image ví dụ có thể không được pull trong môi trường riêng tư; dùng image diagnostic được phê duyệt nếu cần. Tùy runtime, **--target** không bảo đảm chia sẻ process namespace với container đích; debug container vẫn chia sẻ network namespace ở cấp Pod để thử đường truyền. Đừng xem quyền shell hoặc packet capture là mặc nhiên có.

Khi cần xem lưu lượng gói tin tại nguồn/đích trong môi trường được phân quyền, có thể quan sát header tối thiểu bằng **tcpdump** hoặc telemetry của CNI. Thực hiện trong thời gian ngắn, lọc đúng IP/port, không lưu payload chứa token hoặc dữ liệu người dùng. Ví dụ lọc TCP 8080:

~~~bash
tcpdump -ni any -c 30 'tcp port 8080'
~~~

Trong cluster dùng Cilium, Calico hoặc cloud CNI, có thể có flow logs, policy verdict, drop reason và tool chuyên biệt. Chọn **công cụ đúng plugin đã cài** và kiểm tra phiên bản trước khi diễn giải; không trộn lệnh của các CNI khác nhau.

## 11. Runbook xử lý sự cố kết nối

### Bước 1 — Xác nhận ảnh hưởng và phạm vi

- SLI nào suy giảm: tỷ lệ HTTP 5xx, gRPC failures, timeout, latency p95/p99, synthetic probe hoặc số transaction thất bại?
- Ai bị ảnh hưởng: một Pod, một node/zone, một route, toàn Service hay toàn namespace?
- Trước đó có thay đổi gì: deploy/rollout, chỉnh labels/NetworkPolicy, thêm node, thay CNI, DNS, route table, NAT, firewall hoặc proxy?
- Có đủ request để kết luận không? Khi **No data**, kiểm tra khả năng thu thập dữ liệu và probe độc lập.

### Bước 2 — Đối chiếu trạng thái Kubernetes

~~~bash
kubectl -n shop get deploy,svc,pods -o wide
kubectl -n shop rollout status deploy/checkout-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

Pod **Running** chưa chắc **Ready**; Service có thể mất endpoint healthy. Nếu Pod Pending vì lỗi scheduling/IP capacity, xử lý hướng đó trước khi điều tra datapath. Nếu Pod restart liên tục do OOMKilled, đứt kết nối có thể là hậu quả của vòng lặp container thay vì lỗi CNI.

### Bước 3 — Kiểm tra cùng nguồn theo thứ tự

1. **Tên DNS:** resolv.conf, dig A/AAAA; khi lỗi thì xét CoreDNS, DNSCache và policy cổng 53.
2. **Pod IP:** thử TCP/HTTP trực tiếp tới một endpoint đã xác minh Ready.
3. **Service ClusterIP:** thử port thực của Service; đối chiếu EndpointSlice và Service LB.
4. **Khác node:** chạy cùng phép thử với đích/nguồn trên node khác nếu có; so sánh CNI, route, tunnel, firewall, MTU.
5. **Ngoài cluster:** thử FQDN, so sánh kết nối tới IP đã xác minh, kiểm tra egress route/NAT/proxy/TLS.

Ghi kết quả trong bảng gồm **thời gian, source Pod/node, destination, protocol, port, DNS result, TCP result, HTTP/TLS result**. Phép thử đối chứng phải càng giống request thật càng tốt.

### Bước 4 — Chọn cách giảm tác động phù hợp

| Bằng chứng chắc hơn | Hướng xử lý có căn cứ | Điều cần thận trọng |
| --- | --- | --- |
| Service selector sai hoặc backend không Ready | Sửa selector, port/targetPort hoặc nguyên nhân readiness thông qua pipeline triển khai | Tránh đưa Pod chưa khỏe vào luồng traffic |
| Default-deny NetworkPolicy vô tình chặn frontend | Bổ sung rule tối thiểu theo đúng nhãn, namespace, port | Không mở ingress/egress toàn namespace vì tiện |
| CoreDNS quá tải hoặc DNS forwarding lỗi | Phân tích tải/cấu hình upstream, capacity, policy DNS rồi khôi phục theo runbook | Cache chỉ giảm triệu chứng; cấu hình forward sai vẫn gây lỗi |
| Chỉ cross-node lỗi sau đổi firewall/CNI | So sánh route/tunnel/MTU và thay đổi trước đó, sửa cấu hình gốc | Thay đổi routing/CNI có thể ảnh hưởng toàn cluster |
| Lỗi egress chỉ từ một subnet/node | Kiểm tra route, NAT/egress gateway, SNAT IP, conntrack và firewall | Không thay allowlist khi chưa biết IP nguồn thật |
| HTTPS fail nhưng TCP 443 kết nối được | Xem SNI, certificate chain, trust store, proxy và auth | Không tắt kiểm tra TLS để che sự cố |

Mọi thay đổi cấu hình nên qua quy trình được phân quyền, có phạm vi nhỏ, có phương án rollback và giám sát sau thay đổi. Khi nguồn dữ liệu chưa đủ, bảo toàn bằng chứng trước khi restart hàng loạt Pod, kube-proxy hoặc CNI agent.

### Bước 5 — Kiểm chứng phục hồi

Không đóng incident chỉ vì một lệnh curl thành công. Cần đo lại:

- **SLI phía người dùng:** 5xx/timeout, độ trễ, synthetic probe và tỉ lệ tác vụ thành công.
- **Tính ổn định Kubernetes:** desired/available replicas, readiness, EndpointSlice và lỗi scheduling/restart.
- **Đường truyền đa chiều:** từ Pod trên node khác nhau, DNS/Pod IP/Service IP/egress; cả kết nối ngắn và payload đủ lớn khi trước đó nghi MTU.
- **Telemetry:** CNI drops, TCP retrans, DNS SERVFAIL/timeout, conntrack/NAT saturation không tiếp tục tăng bất thường.
- **Tái diễn:** theo dõi sau rollout/scale và cập nhật runbook, SLI/alert, cấu hình GitOps nếu có thay đổi.

## 12. Lab an toàn: lập bản đồ đường truyền và thử NetworkPolicy

**Mục tiêu:** dựng một HTTP echo backend và một Pod chẩn đoán trong namespace riêng, kiểm tra Service DNS, Pod IP và tùy chọn khác node. Chỉ thực hành ở **cluster lab/staging** có quyền quản lý namespace; không chạy test traffic trên dịch vụ ngoài không được cấp phép.

### Phần A — Khởi tạo Service thử nghiệm

~~~bash
kubectl create namespace net-lab
kubectl -n net-lab create deployment echo \
  --image=hashicorp/http-echo:1.0.0 -- -text=ok -listen=:5678
kubectl -n net-lab expose deployment echo \
  --name=echo --port=5678 --target-port=5678
kubectl -n net-lab run diag \
  --image=nicolaka/netshoot:v0.13 --restart=Never \
  --command -- sleep 3600

kubectl -n net-lab rollout status deployment/echo
kubectl -n net-lab get pod,svc -o wide --show-labels
kubectl -n net-lab get endpointslice -l kubernetes.io/service-name=echo
~~~

Image/version chỉ mang tính thực hành; cần xác nhận có thể pull image trong môi trường của bạn. Nếu **net-lab** đã tồn tại hoặc có tài nguyên khác, không tự coi đây là namespace riêng của bài lab.

Từ Pod **diag**, kiểm tra:

~~~bash
kubectl -n net-lab exec diag -- cat /etc/resolv.conf
kubectl -n net-lab exec diag -- dig +time=2 +tries=1 echo.net-lab.svc.cluster.local
kubectl -n net-lab exec diag -- curl -sv --connect-timeout 3 --max-time 8 http://echo:5678/
~~~

**Kỳ vọng:** DNS có bản ghi Service; HTTP trả về nội dung **ok** khi echo Pod Ready. Xem Pod IP của echo trong **get pod -o wide**, sau đó chạy **curl trực tiếp tới Pod IP:5678** để so sánh. Nếu câu lệnh qua DNS thất bại, kiểm tra lần lượt DNS result, ClusterIP và direct Pod IP.

### Phần B — Tùy chọn kiểm tra xuyên node

Nếu cluster lab có **ít nhất hai node** đủ tài nguyên, tạo **diag-other-node.yml** để đặt Pod test trên node khác với Pod echo bằng podAntiAffinity:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: diag-other-node
  namespace: net-lab
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: echo
          topologyKey: kubernetes.io/hostname
  containers:
    - name: diag
      image: nicolaka/netshoot:v0.13
      command: ["sleep", "3600"]
~~~

Áp dụng và xác nhận node:

~~~bash
kubectl apply -f diag-other-node.yml
kubectl -n net-lab get pod -o wide
kubectl -n net-lab exec diag-other-node -- curl -sv --max-time 8 http://echo:5678/
~~~

**Kỳ vọng:** khi anti-affinity được thỏa, **diag-other-node** chạy trên node khác với echo và vẫn truy cập Service được. Nếu Pod Pending, đọc events: cluster có thể không đủ node hoặc node phù hợp; **Pending không chứng minh CNI cross-node hỏng**. Để tập trung vào CNI, thử thêm **Pod IP** đích từ Pod này, rồi so với kết quả từ **diag** trong bước A. Xác nhận node thực tế thay vì giả định scheduler đã đặt đúng.

### Phần C — Thử NetworkPolicy có kiểm soát

Chỉ khi plugin có hỗ trợ NetworkPolicy, tạo file **deny-echo-ingress.yml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-echo-ingress
  namespace: net-lab
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
    - Ingress
~~~

Policy này chọn backend echo, cô lập ingress và không có rule cho phép. Áp dụng trong **net-lab**:

~~~bash
kubectl apply -f deny-echo-ingress.yml
kubectl -n net-lab get networkpolicy
kubectl -n net-lab exec diag -- curl -sv --connect-timeout 3 --max-time 8 http://echo:5678/
~~~

**Kỳ vọng khi CNI thực thi chính sách:** kết nối từ **diag** tới echo bị chặn; loại lỗi có thể là timeout. Nếu kết nối vẫn thành công, kiểm tra Pod labels, chính sách khác có rule cho phép, plugin có enforcement hay không và có kết nối cũ được tái sử dụng hay không. Không kết luận YAML sai chỉ vì một lần curl thành công.

Gỡ policy rồi thử lại:

~~~bash
kubectl -n net-lab delete networkpolicy deny-echo-ingress
kubectl -n net-lab exec diag -- curl -sv --max-time 8 http://echo:5678/
~~~

### Phần D — Thu thập bằng chứng và dọn lab

Bản ghi tối thiểu cho bài thực hành:

| Phép thử | Nguồn / node | Đích | Kết quả và bằng chứng |
| --- | --- | --- | --- |
| Service DNS | diag / node A | echo.net-lab.svc.cluster.local | DNS answer / lỗi |
| Service HTTP | diag / node A | Service echo:5678 | Mã HTTP, thời gian |
| Direct Pod HTTP | diag / node A | Pod IP echo:5678 | Mã HTTP, thời gian |
| Cross-node HTTP | diag-other-node / node B | Service và Pod IP | Thành công / timeout |
| Sau deny NetworkPolicy | diag / node A | Service echo:5678 | Phản ứng khi policy áp dụng |
| Sau gỡ NetworkPolicy | diag / node A | Service echo:5678 | Xác nhận khôi phục |

~~~bash
# Chỉ dọn namespace nếu chính bài lab tạo ra và nó không chứa tài nguyên cần giữ.
kubectl delete namespace net-lab
~~~

Một bài lab hoàn thành khi người học **giải thích được tầng nào chịu trách nhiệm**, chứng minh bằng kết quả thử và biết tại sao ping hoặc một curl đơn lẻ không đủ kết luận.

## 13. Case study: lỗi xen kẽ sau khi bổ sung node mới

Một Service checkout-api có bốn Pod, nằm trên hai node. Frontend gọi Service đôi khi nhanh, đôi khi timeout. Dashboard ghi nhận tỷ lệ lỗi tăng sau đợt bổ sung node mới; DNS vẫn phân giải đúng và tất cả Pod đều Running.

**Giả thuyết và kiểm chứng:**

1. Kiểm tra **EndpointSlice**: có bốn endpoint Ready và Service selector đúng.
2. Gọi trực tiếp **Pod IP** từng endpoint từ frontend: hai endpoint trên node cũ hoạt động, hai endpoint trên node mới timeout.
3. Gọi cùng Pod IP từ một Pod trên node mới: kết quả có thể khác tùy đường local/cross-node. Ghi chính xác node nguồn/đích để xác định sự cố liên node, không quy ngay cho Service.
4. So sánh CNI datapath, node routing, policy và firewall trên node mới: phát hiện quy tắc firewall hạ tầng thiếu lưu lượng tunnel/underlay mà plugin thực tế dùng.
5. Khôi phục rule tối thiểu theo cấu hình mạng được phê duyệt và xác minh lại Pod IP, Service IP, HTTP 5xx, latency cùng các flow drops.

Đây là **tình huống giả định** để minh họa cách đặt giả thuyết. Nếu direct Pod IP hoạt động trên mọi node nhưng Service lỗi, hướng điều tra sẽ chuyển sang Service LB, EndpointSlice hoặc service mesh. Nếu chỉ request có payload lớn thất bại, phải bổ sung thử MTU/MSS thay vì kết luận firewall chặn hẳn đường truyền.

## 14. Bảng quyết định nhanh và checklist trước khi đóng sự cố

| Kết quả quan sát | Nghi phạm ưu tiên | Bằng chứng tiếp theo |
| --- | --- | --- |
| DNS FQDN lỗi; ClusterIP và Pod IP đều hoạt động | DNS/CoreDNS, search domain, DNS egress | resolv.conf, dig, DNSCache, policy UDP/TCP 53 |
| Pod IP hoạt động; Service ClusterIP lỗi | Service selector/port, EndpointSlice, kube-proxy/eBPF LB | svc/endpointslice YAML, datapath LB, readiness |
| Cùng node được; khác node lỗi | CNI, routing, tunnel, firewall, MTU | Node placement, route, CNI drops, MTU/path test |
| Từ một nguồn lỗi, nguồn khác được | NetworkPolicy, nhãn, node, nguồn SNAT | Pod/ns labels, policy ingress+egress, route |
| External FQDN phân giải nhưng TCP timeout | Egress route, NAT, firewall, proxy, upstream | IP nguồn thật, conntrack/NAT metrics, security group |
| TCP kết nối được, TLS fail | SNI, certificate, CA/time, proxy | TLS diagnostics và server certificate chain |
| Chỉ payload lớn hoặc traffic cao điểm lỗi | MTU/MSS/PMTUD, conntrack/NAT saturation | tracepath, retransmissions, drop counters, NAT/conntrack |
| Pod Running nhưng 503 tăng | Backend readiness, EndpointSlice, app/Service | Ready condition, deployment status, 5xx theo backend |

**Checklist vận hành:**

- Đã xác định **nguồn, đích, protocol, port, thời gian, phạm vi và tác động người dùng**.
- Đã phân biệt thành công/thất bại của **DNS → Pod IP → Service IP → đường xuyên node → egress** bằng phép thử cùng nguồn.
- Đã kiểm tra **Pod/Node/Deployment/Service/EndpointSlice**, nhãn và chính sách ingress/egress tương ứng.
- Nếu nghi CNI, đã kiểm tra **đường đi ở hai chiều**, route, tunnel, MTU, firewall và telemetry theo **plugin thực tế**.
- Nếu nghi egress, đã biết **DNS answer, route, IP nguồn sau NAT/proxy, firewall, TLS/SNI** và loại lỗi ứng dụng.
- Nếu sửa cấu hình, đã review theo RBAC/quy trình, kiểm chứng sau rollout và có phương án khôi phục.
- Đã xác nhận **SLI dịch vụ** về ngưỡng cho phép, cập nhật timeline, nguyên nhân, dashboard, alert và runbook.

Chẩn đoán mạng Kubernetes hiệu quả là quá trình **thu hẹp phạm vi bằng những phép thử có đối chứng**. Một kết nối hỏng có thể phát sinh ở ứng dụng, DNS, policy, datapath CNI, đường node-to-node hoặc egress ngoài cluster. Khi luôn giữ bối cảnh nguồn/đích và xác thực tác động lên dịch vụ, người vận hành sẽ xử lý đúng tầng, giảm thay đổi không cần thiết và đưa workload về trạng thái mong muốn một cách an toàn.
