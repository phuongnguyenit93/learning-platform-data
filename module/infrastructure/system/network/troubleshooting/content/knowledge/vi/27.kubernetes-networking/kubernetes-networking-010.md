# Kiểm tra đường ra ngoài, SNAT và chính sách egress của cụm

## Mục tiêu học tập

Sau bài học, bạn có thể:

- **Vẽ đường đi egress** từ ứng dụng trong Pod qua network namespace, CNI/dataplane, node, mạng underlay/VPC/VNet, NAT gateway, firewall, proxy hoặc service mesh tới đích bên ngoài; chỉ ra điểm nào có thể thay đổi địa chỉ nguồn.
- **Phân biệt Pod IP, Node IP, địa chỉ IP của egress gateway, IP NAT gateway và địa chỉ IP công cộng mà server đích quan sát**; không mặc định server luôn thấy IP Pod hoặc Node.
- Phân loại vấn đề ở lớp **DNS → route/CNI → NetworkPolicy → SNAT/conntrack → cloud firewall/NAT → TCP/UDP → TLS/HTTP/gRPC** bằng bằng chứng ở đúng thời điểm.
- Hiểu ngữ nghĩa **Kubernetes NetworkPolicy egress**: Pod được policy chọn, `policyTypes`, default-deny, các luật được cộng gộp, `namespaceSelector`/`podSelector`, `ipBlock` và giới hạn phụ thuộc CNI; không nhầm NetworkPolicy chuẩn với chính sách FQDN riêng của plugin.
- Phân biệt chính sách cluster và bên ngoài: **CNI policy**, network namespace của host, cloud Security Group/NSG/NACL, route table, NAT gateway, firewall doanh nghiệp, proxy và service-mesh egress gateway.
- Dùng `kubectl`, thông tin Kubernetes API, những lệnh Linux quan sát đúng node/network namespace, DNS/TCP test có hạn mức, log/trace và packet capture có phê duyệt để khoanh vùng thay vì xóa NetworkPolicy hoặc đổi NAT bừa bãi.
- Điều tra các tình huống: DNS bị egress deny; FQDN resolve nhưng TCP timeout; Pod A/Node A ra ngoài được còn Pod B/Node B không; source IP sai allowlist; hết cổng SNAT/conntrack; proxy/TLS timeout; egress dual-stack IPv6 khác IPv4.
- Viết biên bản phân biệt **đã quan sát, giả thuyết, chưa chứng minh, phép kiểm chứng, owner và rollback**, có đủ flow, Pod, namespace, node, CNI, IP family, NAT stage và mốc thời gian.

Bài thuộc chương **Kubernetes** của mô-đun **NETWORK_TROUBLESHOOTING**: rèn quy trình chẩn đoán lỗi mạng từ triệu chứng/phạm vi đến kiểm tra DNS, IP, routing, TCP, TLS và HTTP bằng đo đạc, packet capture và log thay vì thay đổi cấu hình theo phỏng đoán. Mọi ví dụ cần được diễn giải trong phạm vi **một workload, một chặng và một thời điểm xác định**.

> **Giới hạn an toàn:** Các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là dải dành cho tài liệu. `api.example.test` và `payments.partner.example.test` là tên giả định. Đọc manifest, logs hoặc metrics cần quyền phù hợp. `kubectl exec` chạy process mới trong Pod; `curl`/`nc` tạo network traffic; `tcpdump` thu metadata/payload nhạy cảm. Chỉ thử lên đích được phép với giới hạn tốc độ/thời gian. Không tạo Pod debug, thêm ephemeral container, sửa NetworkPolicy, xóa conntrack, thay egress gateway hoặc restart CNI trong production nếu chưa được phê duyệt.

## 1. “Pod không ra ngoài được” là triệu chứng, chưa phải nguyên nhân

### 1.1. Phân biệt năm câu hỏi

1. **Pod có phân giải được tên?** DNS tới CoreDNS/NodeLocal DNSCache hoặc DNS ngoài; có trả A/AAAA đúng không?
2. **Pod có route và socket tới đúng IP/port không?** Route trong Pod, đường qua node/CNI, source IP và next hop?
3. **Luồng có được policy cho phép không?** Kubernetes NetworkPolicy, CNI-specific policy, host firewall, cloud firewall, proxy ACL?
4. **Packet ra cụm với nguồn nào?** Pod IP, Node IP, egress gateway IP, private NAT gateway IP hay IP công cộng?
5. **Server đích có nhận và trả được không?** TCP handshake, UDP protocol, TLS/SNI/CA, HTTP status, gRPC trailers và return path?

Một truy vấn DNS thành công **không chứng minh** TCP/443 ra ngoài hoạt động. TCP connect thành công **không chứng minh** TLS certificate, HTTP hostname, authorization hay proxy upstream đúng. Lệnh từ node chạy được **không chứng minh** traffic từ Pod được policy/NAT xử lý như nhau.

### 1.2. Mô tả sự cố có thể tái hiện

Không ghi “K8s egress down”. Ghi:

> “Từ namespace `orders`, Pod `worker-7f4...` trên node `node-b`, request HTTPS tới `payments.partner.example.test:443` lúc 10:21–10:24 trả connect timeout. CoreDNS đã trả `203.0.113.20`; Pod trên `node-a` cùng workload thành công. Cần kiểm tra NetworkPolicy, route/CNI, SNAT node, cloud NAT và đối chứng IP public mà partner thấy.”

Trường tối thiểu: cluster/context, namespace, Pod UID/name, node, CNI, FQDN + IP thực sau DNS, source/destination/port/protocol, IP family, container có sidecar không, thời điểm ISO 8601 có timezone, error message, kết quả cùng lúc từ một Pod/Node tốt và một Pod/Node lỗi.

### 1.3. Phạm vi có ích hơn phỏng đoán

| Phạm vi lỗi | Ưu tiên giả thuyết | Không nên kết luận vội |
| --- | --- | --- |
| Chỉ một Pod | DNS/cache/app/proxy, Pod label/policy, Pod IP/netns, workload-specific issue | NAT gateway của toàn cluster chắc chắn down |
| Mọi Pod trong một namespace | NetworkPolicy/labels, DNS/proxy config, namespace-specific CNI policy | Tất cả nodes mất Internet |
| Chỉ Pod trên node B | CNI agent/node route, conntrack, SNAT, cloud subnet/zone/firewall | Global DNS luôn lỗi |
| Nhiều Pod ở nhiều nodes cùng một subnet/zone | Route table/NAT gateway/SG/NACL, regional egress service | Cần redeploy mọi Pod |
| Chỉ một FQDN hoặc IP partner | Destination ACL/allowlist, DNS/CDN, TLS/SNI, proxy policy | Cluster egress mọi nơi hỏng |
| DNS thất bại nhưng IP literal TCP có thể chạy | DNS egress, resolver policy, CoreDNS/NodeLocal | TCP app port chắc chắn bị chặn |
| DNS và TCP thành công, HTTP 403/407 | Proxy/WAF/authentication/partner allowlist, source IP | Cluster thiếu default route |
| Chỉ IPv6 fail, IPv4 pass | IPv6 route/ACL/CNI/egress capability/AAAA listener | A/IPv4 record sai |

**Đơn vị quan sát là flow, không phải cluster tổng thể.** Ngay cả khi cluster có “Internet”, một Pod có thể bị chính sách egress được thiết kế để cô lập.

## 2. Đường egress đầy đủ từ Pod tới ngoài cluster

### 2.1. Sơ đồ nhiều tầng

~~~text
             Kubernetes Pod: orders/worker
       +--------------------------------------+
       | Application + optional sidecar/proxy |
       | TCP socket in Pod network namespace  |
       | eth0: 10.244.7.23 (ví dụ)            |
       +----------------+---------------------+
                        |
                 veth / dataplane CNI
                        |
                 Node node-b (private IP)
                        |
           [CNI policy / routing / BPF]
                        |
         [Node masquerade / conntrack nếu có]
                        |
          Node private IP: 10.10.4.12
                        |
         VPC/VNet subnet route / firewall
                        |
          [Egress gateway / NAT gateway?]
                        |
     Public SNAT IP: 198.51.100.72 (ví dụ)
                        |
               Internet / VPN / WAN
                        |
       Partner endpoint: 203.0.113.20:443
                        |
                Return packets/ACK
~~~

Sơ đồ thể hiện **các chặng có thể có**, không phải khẳng định mọi cluster đều thực hiện NAT tại node lẫn cloud NAT gateway. Một cluster có pod-routable CIDRs, Cilium eBPF masquerading, Calico BGP, private network peering, IPv6 native routing, cloud Egress NAT hoặc service mesh có thể khác hoàn toàn.

### 2.2. Điểm bắt gói phải gắn với network namespace

- **Trong Pod:** ứng dụng nhìn `10.244.7.23` là source; có thể thấy sidecar interception nhưng không nhất thiết thấy outer NAT.
- **Host-side veth/CNI:** thấy Pod IP hoặc packet sau dataplane transforms tùy điểm đo/driver.
- **Node uplink:** có thể thấy Node private IP sau masquerade, hoặc Pod IP nếu được định tuyến trực tiếp.
- **Cloud/VPC NAT/firewall:** có thể thấy node private IP thành egress public IP và port dịch.
- **Partner/server đích:** thấy địa chỉ public/gateway/proxy đang kết thúc TCP với nó; nếu HTTP proxy kết thúc connection thì partner thấy **proxy IP**, không trực tiếp Pod/Node IP.

Nếu server partner nói “thấy IP `198.51.100.72`” thì phải hỏi **ở tầng nào và do ai dịch**. Không tự lấy Pod IP `10.244.7.23` đưa vào allowlist public.

### 2.3. Cần biết cluster chạy ở môi trường nào

| Môi trường | Điều có thể khác nhau |
| --- | --- |
| Bare metal/Linux nodes | Pod CIDR qua CNI route/overlay, node firewall, NAT hoặc egress gateway riêng |
| Cloud managed Kubernetes | VPC/VNet route tables, per-subnet NAT gateway, cloud firewalls/SG/NSG/NACL, managed egress |
| CNI overlay | Inner Pod packet được đóng gói vào VXLAN/Geneve/IP-in-IP hoặc giải pháp tương tự; MTU/underlay trở thành điểm cần đo |
| CNI direct routing/native | Pod CIDR có thể được route qua L3, SNAT do plugin/node/cloud policy quyết định |
| IPv6/dual-stack | IPv6 có thể route trực tiếp không NAT66, hoặc dùng egress gateway/NAT64 theo thiết kế riêng; đừng giả định IPv4 SNAT áp y hệt |
| Service mesh | App → local proxy/sidecar → mesh/egress gateway → external peer; source IP và TLS policy đổi theo chặng |

**Không áp công thức NAT của một cloud/CNI cho tất cả clusters.** Cần xác minh tên/phiên bản CNI, topology, IPAM/Pod CIDRs, node placement, cloud subnet route và egress architecture thực.

## 3. Định nghĩa egress và các đường đi không giống nhau

### 3.1. Pod → IP public

~~~text
Pod (10.244.7.23:50012) -> 203.0.113.20:443
                       |
                     CNI / node
                       |
                 SNAT có thể xảy ra
                       |
                 VPC NAT / Internet
~~~

Trong phép thử này, có thể cần DNS nếu bắt đầu từ FQDN, route tới public IP, egress policy TCP/443, NAT/Internet gateway, TLS/SNI và server allowlist. Nếu Pod không có public source, outbound traffic thường cần thiết kế SNAT hoặc route public phù hợp.

### 3.2. Pod → mạng nội bộ/VPN/peering

~~~text
Pod 10.244.7.23 -> corporate 10.40.5.20:443
                       |
              CNI / node / VPN or peering
~~~

Nhiều cấu hình **không SNAT Pod CIDR** khi đi mạng nội bộ vì muốn giữ source Pod IP và có route chiều về. Nếu mạng doanh nghiệp không có route về Pod CIDR thì replies có thể mất. Ngược lại, nếu node SNAT Pod IP thành Node IP thì hệ thống nội bộ có thể nhìn source Node thay vì Pod. Phải biết thiết kế CIDR, route và non-masquerade policy.

### 3.3. Pod → ClusterIP Service

`ClusterIP` của Kubernetes là virtual service address nội bộ, thường load balance tới endpoints/Pods. Đây **không phải** đồng nghĩa Internet egress:

- Packet đi tới Service IP có thể được DNAT/eBPF load balancing tới endpoint.
- NetworkPolicy egress và ingress có thể áp dụng theo implementation/trình tự NAT; dựa trên flow thực và CNI.
- Một HTTP proxy hay gateway nội bộ có ClusterIP, nhưng Pod sau đó mới đi Internet qua gateway.

Nếu Pod gọi `https://external-api` qua `http-proxy.svc.cluster.local`, “Pod egress ra ngoài” thực tế có **hai connections**: Pod → proxy Service, proxy Pod/Node → Internet. Chính sách egress và SNAT cần kiểm tra ở **cả hai**.

### 3.4. Node → Internet không đại diện Pod → Internet

Node process dùng host networking/routing và có thể không chịu NetworkPolicy áp vào Pod thông thường. Một daemonset `hostNetwork: true` cũng có source, DNS policy và security semantics khác Pod non-hostNetwork.

Nếu `curl` từ node thành công còn từ Pod timeout, cần điều tra Pod-specific policy, CNI, SNAT, container proxy/DNS và namespace. Ngược lại, node outbound fail không phủ định một Pod đang dùng egress gateway riêng có đường tốt.

## 4. SNAT: ai thay đổi source IP và ở chặng nào?

### 4.1. Source IP/port có thể thay nhiều lần

~~~text
Stage A - Pod socket:
  10.244.7.23:50012 -> 203.0.113.20:443

Stage B - sau node masquerade (nếu có):
  10.10.4.12:61032 -> 203.0.113.20:443

Stage C - sau cloud NAT gateway (nếu có):
  198.51.100.72:45019 -> 203.0.113.20:443

Stage D - partner quan sát:
  source = 198.51.100.72:45019
~~~

Ví dụ cho thấy **SNAT đổi cả địa chỉ nguồn và có thể cả source port**. Không có quy tắc mọi chặng đều luôn dịch: một triển khai có thể chỉ dịch một lần, hoặc qua egress gateway với IP tĩnh, hoặc hoàn toàn không dịch nếu Pod subnet được route trực tiếp.

### 4.2. Vì sao SNAT cần trạng thái kết nối?

NAT thông thường lưu mapping để khi reply quay về `198.51.100.72:45019`, hệ thống có thể đưa nó về flow trong node/Pod tương ứng. Nguồn state có thể ở kernel conntrack, NAT gateway, eBPF map hoặc thiết bị chuyên dụng tùy kiến trúc.

Khi state bị hết chỗ, timeout quá sớm, asymmetric routing hoặc node/gateway failover:

- SYN đi nhưng SYN-ACK không tới Pod.
- Connection đang hoạt động bị reset/timeout.
- Nhiều outbound TCP connections cùng đích gặp port exhaustion.
- Chỉ một node/egress IP có error cao, trong khi node khác khỏe.

Không quy mọi TCP timeout thành thiếu rule NetworkPolicy; **đường return và NAT state** cũng quan trọng.

### 4.3. Source IP mà partner dùng allowlist

Partner có thể chỉ cho phép `198.51.100.72`. Nếu cluster thêm node/subnet/NAT gateway mới hoặc egress gateway failover, source public IP đổi thành `198.51.100.73` và partner trả timeout/403 tùy policy.

Hướng kiểm chứng:

1. Xác nhận IP mà **đúng Pod, đúng request** thực sự dùng khi ra ngoài.
2. So partner firewall/access logs theo thời điểm và source IP/port.
3. Xem gateway/NAT EIP assignments, VPC routing, per-zone/subnet NAT.
4. Đối chiếu nếu đi qua HTTP proxy: partner nhìn proxy public IP, không nhất thiết cloud node NAT.
5. Kiểm tra error là TCP timeout, TLS issue hay HTTP 403; bản chất khác nhau.

**Không đưa một endpoint “what is my IP” không rõ owner vào Pod production** để đo nếu chưa được phép; nó tạo kết nối ngoài và có thể lộ IP hạ tầng. Ưu tiên logs của egress gateway/NAT/partner và endpoint kiểm tra do tổ chức quản lý.

### 4.4. Masquerade và ip-masq-agent là cơ chế, không phải giả định

Trong nhiều cluster Linux, lưu lượng Pod tới các CIDR nằm ngoài cluster có thể bị **masquerade/SNAT tại node**. Một số triển khai cấu hình `ip-masq-agent` hoặc cơ chế tương đương với danh sách **non-masquerade CIDRs**:

- Đích thuộc prefix được giữ source Pod IP nếu route/return path cho phép.
- Đích ngoài danh sách có thể SNAT thành Node IP.
- CNI có thể tự quản lý eBPF masquerade hoặc iptables/nftables rules; policy có thể khác per-node, Pod, destination.
- Managed cluster có thể tự duy trì danh sách, đồng bộ cấu hình từ control plane.

Không khẳng định mọi node đều cài `ip-masq-agent`, hoặc file `/etc/config/ip-masq-agent` là nơi cấu hình chung. Chỉ kết luận sau khi đã đọc thiết kế CNI và state **thực tế**. Đổi non-masquerade CIDRs có thể làm mất đường về từ mạng doanh nghiệp; cần owner, route impact analysis và rollback.

### 4.5. DNAT khác SNAT

- **DNAT:** đổi **địa chỉ/port đích**, ví dụ ClusterIP Service → Pod endpoint, NodePort/ingress forwarding.
- **SNAT:** đổi **địa chỉ/port nguồn**, thường để egress/return traffic đi đúng qua node/NAT gateway.
- **Masquerade:** một cách SNAT lựa chọn source theo interface/route.
- **Proxy:** có thể **kết thúc một TCP connection và tạo connection mới**, không phải packet NAT đơn thuần.

Trong packet capture, nếu IP đích biến đổi sau load balance, đừng tự kết luận NetworkPolicy thấy cùng dest IP ở mọi phase: điểm thực thi policy và trước/sau translation phụ thuộc CNI/dataplane.

## 5. IPAM, Pod CIDR và node route ảnh hưởng egress thế nào?

### 5.1. Pod IP không nhất thiết được mạng ngoài định tuyến

Một Pod `10.244.7.23/24` có route default trong namespace:

~~~text
default via 169.254.1.1 dev eth0
10.244.7.0/24 dev eth0 ...
~~~

Đây là **một ví dụ dataplane**, không phải kubelet/CNI nào cũng dùng địa chỉ gateway dạng này. CNI như Cilium có thể dùng virtual gateway/link-local, Calico có thể dùng mô hình khác, cloud VPC-native CNI có thể gán Pod IP từ subnet routable. Vì vậy không coi gateway không cùng prefix Pod là lỗi khi thiết kế CNI dùng host route.

### 5.2. Underlay route và overlay encapsulation

~~~text
Pod A 10.244.7.23 (Node A)
      |
   CNI overlay
      |
Outer packet: Node A 10.10.4.12 -> Node B 10.10.5.18
      |
   Underlay route / cloud firewall
      |
Pod B 10.244.8.19 (Node B)
~~~

Pod-to-Pod cross-node failure có thể do underlay/encapsulation, nhưng bài này tập trung **egress ra ngoài**. Đối với Pod → Internet, outer path có thể chỉ đi tới egress gateway/node hoặc NAT gateway, tùy CNI. Không lấy cổng VXLAN giả định của Docker Swarm áp cho Kubernetes CNI: VXLAN/Geneve/IP-in-IP/eBPF-native routing ports và policy cần kiểm tra **đúng plugin/version**.

### 5.3. Kiểm tra route tới đúng destination

Nếu được phép thao tác trong container/Pod đang chạy và đã có công cụ:

~~~bash
ip -br addr
ip -4 route
ip -6 route
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
~~~

`ip route get` trong Pod cho **dự kiến source/interface/next hop của Pod namespace**, chưa cho biết sau node SNAT hoặc cloud NAT, partner sẽ thấy source gì. Trên node thật, lệnh route có thể trả một source/interface khác; đó không phải mâu thuẫn vì ở hai network stacks khác nhau.

### 5.4. Vấn đề trùng prefix

Một Pod CIDR `10.244.0.0/16` trùng với mạng doanh nghiệp hoặc cloud peering, hoặc một static route cụ thể hơn trỏ sai chỗ, có thể khiến packet của Pod bị route tới CNI overlay/thành phần không đúng. DNS có thể trả IP chính xác nhưng TCP không tới được.

Điều tra bằng Pod/node routes, CNI IPAM configuration, VPC route tables và reply path. **Không thay cluster Pod CIDR trong production theo phản xạ**: đây thường là thay đổi kiến trúc khó và có nguy cơ yêu cầu recreate nodes/cluster.

## 6. Kubernetes NetworkPolicy: egress isolation có điều kiện

### 6.1. NetworkPolicy chuẩn là chính sách L3/L4 của Pod

Kubernetes `NetworkPolicy` là API chuẩn dùng `podSelector` trong namespace để chọn những Pods mà policy áp dụng. Phần `egress` mô tả các đích/port được phép đối với các Pod được chọn **khi chúng bị cô lập egress**. Việc policy có hiệu lực **phụ thuộc network plugin/CNI thực thi NetworkPolicy**; Kubernetes API chấp nhận một object không đồng nghĩa dataplane đã enforce.

Các nguyên tắc quan trọng:

1. Một Pod mặc định **không bị cô lập egress** nếu không có NetworkPolicy nào chọn Pod đó cho egress.
2. Pod được một policy có `policyTypes: [Egress]` hoặc egress isolation tương ứng chọn sẽ bị giới hạn egress theo các rules được phép.
3. Các NetworkPolicies áp dụng cho cùng Pod có **ngữ nghĩa cộng gộp allow rules**, không phải “deny rule mới hơn thắng rule cũ”. Standard Kubernetes NetworkPolicy không có deny rule ưu tiên theo thứ tự.
4. Một kết nối Pod → Pod có thể cần **egress được cho phép ở nguồn** và **ingress được cho phép ở đích** khi phía nhận bị cô lập ingress; reply traffic của connections được phép có behavior theo enforcement/state của plugin.
5. Standard NetworkPolicy là chủ yếu **Pod L3/L4**, không phải kiểm soát HTTP hostname, TLS SNI, URL path hay domain-based allowlist có sẵn.

### 6.2. Egress default-deny: một ví dụ phải hiểu trước khi dùng

~~~yaml
# Ví dụ học thuật: KHÔNG áp vào production theo kiểu sao chép.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

Trong namespace `orders`, `podSelector: {}` chọn **mọi Pod**; `policyTypes: [Egress]` + `egress: []` yêu cầu không cho egress theo semantics của standard policy cho các Pods ấy. Điều này có thể chặn DNS, API access hoặc remote dependencies nếu không có **allow rules** từ policy khác.

**Cực kỳ quan trọng:** Mặc dù object tên “deny-all”, nếu có một NetworkPolicy khác chọn cùng Pod và cho phép egress tương ứng, union của allow rules có thể vẫn cho kết nối đi. Standard NetworkPolicy không có ordered hard deny; hiệu lực còn phụ thuộc CNI.

### 6.3. Kiểm tra policy có thực sự chọn Pod không

Một policy chỉ có tác dụng lên Pods thỏa `podSelector` trong **namespace nơi policy được tạo**. Ví dụ:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: worker-egress
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: worker
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.0/24
      ports:
        - protocol: TCP
          port: 443
~~~

Trong ví dụ này, rule cho phép **TCP/443** tới các địa chỉ thuộc `203.0.113.0/24` trong trường hợp CNI thực thi theo semantics/phase địa chỉ phù hợp. Nó **không** tự cho DNS UDP/TCP/53 tới CoreDNS, không cho mọi FQDN trỏ sang IP ngoài CIDR, và không bảo đảm cloud egress NAT/partner allowlist đã đúng.

Cần kiểm tra labels thật của Pod và namespace, không chỉ tên deployment. Nếu một Pod không có label `app=worker`, policy không chọn nó dù tên bắt đầu bằng `worker`. Một Pod mới sau rollout có labels khác có thể bị policy khác chọn.

### 6.4. Quy tắc OR và AND của selector

Trong một `egress.to`:

~~~yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            team: shared
        podSelector:
          matchLabels:
            app: proxy
    ports:
      - protocol: TCP
        port: 3128
~~~

`namespaceSelector` và `podSelector` trong **cùng một phần tử** của `to` mang nghĩa **AND**: chọn Pods `app=proxy` thuộc các namespaces có label `team=shared`. Nếu viết thành **hai phần tử** khác nhau trong danh sách `to`, kết quả là **OR** giữa hai tập đích, có thể rộng hơn nhiều.

~~~yaml
# Hai to-items = OR, phạm vi rộng hơn ví dụ trên:
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            team: shared
      - podSelector:
          matchLabels:
            app: proxy
    ports:
      - protocol: TCP
        port: 3128
~~~

Ở dạng OR, phần tử `podSelector` không kèm `namespaceSelector` chọn Pods trong **namespace của NetworkPolicy**, không phải mọi namespace. Đọc indentation YAML rất quan trọng; chỉ khác một dấu gạch đầu dòng có thể làm thay đổi tập đích được allow.

### 6.5. `ipBlock` và các giới hạn với Service/NAT

`ipBlock.cidr`/`except` là IP CIDR filters theo semantics của API, thường hữu ích với **đích ngoài cluster**. Với Pod IPs, ClusterIP Services, SNAT/DNAT và plugin implementation, điểm policy xử lý **trước hay sau translation** có thể khác. Kubernetes docs cũng lưu ý việc kết nối tới Service được rewrite trong pipeline có thể ảnh hưởng policy behavior; không suy `ipBlock` trên ClusterIP sẽ luôn khớp endpoint theo cùng cách ở mọi CNI.

**Khuyến nghị chẩn đoán:** ghi cả IP mà client muốn gọi (service/FQDN resolution) và IP backend sau translation nếu có, rồi xem policy verdict/traces của CNI. Đừng chỉ đọc `ipBlock` rồi khẳng định packet sẽ allow nếu chưa biết CNI dataplane.

### 6.6. NetworkPolicy chuẩn không cho phép theo FQDN trực tiếp

Standard `NetworkPolicy` có `podSelector`, `namespaceSelector`, `ipBlock`, ports và protocols; **không có trường `toFQDNs` chuẩn**. Một số CNI như Cilium hoặc Calico có CRDs hoặc policy engines mở rộng cho FQDN/HTTP/egress gateway, nhưng cú pháp/khả năng khác nhau theo CNI và phiên bản.

**Không đưa CRD của CNI này sang cluster dùng CNI khác**, không coi DNS record mới tức thì cập nhật mọi FQDN policy nếu plugin có DNS caching/TTL/hành vi riêng. Trước khi phân tích FQDN rules phải xác định CNI/policy resource thực.

## 7. DNS egress: vì sao DNS FAIL dù HTTPS được phép

### 7.1. Resolver trong Pod

Pod mặc định thường nhận `/etc/resolv.conf` được kubelet cấu hình theo `dnsPolicy`, cluster DNS, search suffix và tùy chọn ndots; có thể dùng CoreDNS Service ClusterIP hoặc NodeLocal DNSCache link-local address. DNS query thường là **UDP/53**, có thể fallback hoặc dùng **TCP/53** khi response lớn/truncated, DNSSEC hoặc các điều kiện khác.

Một network policy chỉ allow TCP/443 tới Internet nhưng không allow DNS → **FQDN không phân giải**, dù TCP tới IP literal có thể đi được nếu route/NAT đúng.

### 7.2. Ví dụ cho phép DNS tới Pods được chọn

Đây là **ví dụ cấu trúc** cho một cluster giả định, không phải rule copy-paste áp ngay. Nó giả sử CoreDNS Pods có label `k8s-app=kube-dns` trong namespace `kube-system`, và namespace `kube-system` có label `kubernetes.io/metadata.name=kube-system`. Phải xác minh labels và DNS mode của cluster trước khi áp:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-selected-dns
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: worker
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Giới hạn cần ghi rõ:** Nếu cluster dùng NodeLocal DNSCache trên host-network/link-local hoặc CNI policy xử lý Service DNAT theo cách khác, Pod-selector rule trên **CoreDNS Pods** có thể không mô tả đúng chặng mà Pod gửi DNS. Khi đó phải điều tra Pod `/etc/resolv.conf`, DNS Service/NodeLocal listener, CNI policy verdict và endpoint thật. Không suy policy này đủ cho mọi managed cluster.

### 7.3. DNS query thành công nhưng ứng dụng không ra ngoài

Một `nslookup`/`getent` có thể trả A `203.0.113.20`, nhưng:

- TCP/443 bị egress policy deny.
- DNS chỉ trỏ tới private/internal VIP mà thiếu route.
- Cloud NAT/SG/NACL/firewall chặn SYN/return.
- IP trả về thay đổi theo DNS/CDN, chính sách `ipBlock` đã stale.
- App dùng proxy/sidecar hoặc IPv6 AAAA thay vì A.
- TLS hostname/certificate hoặc HTTP authorization không đúng.

Không gọi “DNS lỗi” chỉ vì ứng dụng báo `Could not connect` sau khi resolver đã trả IP.

### 7.4. CoreDNS upstream cũng cần egress

Khi Pod → CoreDNS được allow nhưng CoreDNS không thể hỏi upstream recursive resolver:

~~~text
Workload Pod -> CoreDNS Service (PASS)
CoreDNS Pod -> upstream resolver (FAIL due policy/NAT/firewall)
Result: DNS SERVFAIL/timeout for external FQDN
~~~

Lúc này lỗi nằm ở **CoreDNS Pod/Node egress**, không ở workload Pod TCP/443. Cần xem CoreDNS logs/metrics, DNS forward plugin/upstream addresses, policy/route/NAT của namespace CoreDNS và timeout patterns. Không thêm public DNS một cách tùy tiện khi cluster yêu cầu DNS nội bộ/split-horizon.

### 7.5. Kiểm tra IP family

Một client dual-stack có thể nhận cả A/AAAA, ưu tiên IPv6 theo Happy Eyeballs/client behavior. Cluster có IPv4 egress NAT ổn nhưng không có IPv6 route/egress policy tương ứng sẽ làm IPv6 attempts fail hoặc gây latency trước fallback. Thử riêng IPv4 và IPv6 nếu đích hỗ trợ và được phép, thay vì gộp mọi lỗi vào một lần `curl`.

## 8. Chính sách egress có nhiều tầng độc lập

### 8.1. Chuỗi chính sách

~~~text
Pod L3/L4 egress NetworkPolicy (CNI-enforced)
         |
  Optional L7 CNI policy / sidecar outbound rules
         |
  Node firewall / host routing / conntrack / SNAT
         |
  Cloud SG/NSG/NACL / subnet route / NAT gateway
         |
  VPC/enterprise firewall / proxy / service mesh gateway
         |
  Partner allowlist, port, TLS, HTTP authorization
~~~

Một flow chỉ thành công nếu tất cả điều kiện liên quan đều cho phép. **Allow tại tầng A không override deny tại tầng B**. Ngược lại, Kubernetes NetworkPolicy không phải cấu hình cloud Security Group hay firewall của partner.

### 8.2. Kubernetes NetworkPolicy vs CNI extension

| Loại | Phạm vi thường gặp | Tính năng & giới hạn |
| --- | --- | --- |
| Standard `networking.k8s.io/v1 NetworkPolicy` | Pod-to-Pod/Pod-to-IP theo ingress/egress L3/L4 | Allow additive; không native FQDN/HTTP path/ordered deny |
| CNI-specific policies | Tùy plugin: Cilium/Calico/... | Có thể có FQDN, L7, global policy, egress gateway, ordered deny; API/behavior khác nhau |
| Host firewall/node policy | Host network stack, node egress, forwarding | Có thể chặn Pod traffic ngay cả khi NetworkPolicy cho phép |
| Cloud SG/NSG/NACL | ENI/VM/subnet, trạng thái stateful/stateless khác nhau | Thường không nhìn Pod labels; route & NAT còn quan trọng |
| HTTP proxy/mesh egress gateway | Application-level identity, hostname, TLS/SNI, URL | Tạo connection khác, source public IP có thể là gateway/proxy |
| Partner IP allowlist/WAF | Nhận diện source, mTLS, token, policy | Có thể trả TCP timeout hoặc HTTP 403 tùy triển khai |

Một node-level firewall có thể áp với `hostNetwork` hoặc forwarded packet theo cách khác Pod CNI policy. Khi CNI dùng eBPF/XDP/TC, chỉ xem iptables có thể thiếu nơi chính sách/NAT thực thi. Do đó không kết luận “iptables trống = cluster không có policy”.

### 8.3. Egress deny-all có thể là thiết kế

Một namespace thanh toán chỉ được phép ra DNS/partner hoặc proxy đã kiểm soát. Nếu Pod không gọi được `example.com`, không phải tự động incident. So **policy kỳ vọng của workload** với policy thực và business requirement. Bypass policy bằng chạy debug Pod ở namespace khác không chứng minh workload gốc khỏe; đó là **đối chứng khác security context** và có thể vi phạm yêu cầu.

## 9. Node, NAT gateway, firewall và egress gateway

### 9.1. Node-level masquerade

Node Linux có thể dùng `iptables`, `nftables` hoặc eBPF dataplane để NAT/forward. Khi Node A và Node B có egress khác nhau do CNI config drift, routes, conntrack pressure hoặc subnet khác:

- Pod cùng image/namespace trên Node A PASS, Node B TIMEOUT.
- Node IP/gateway public source có thể khác.
- Host route trên Node B có thể không tới NAT gateway/egress policy.
- Một CNI DaemonSet/node agent bị lỗi hoặc khác revision.

Không restart DaemonSet hoặc xóa conntrack theo phản xạ; thu Node/CNI logs và host counters trước.

### 9.2. Cloud subnet route và NAT gateway

Private nodes không có public IP có thể đi Internet qua NAT gateway/firewall được triển khai theo một hoặc nhiều zones. Các điều kiện cần:

1. Node subnet route gửi traffic tới NAT/gateway đúng.
2. NAT gateway có đường ra Internet/remote (Internet gateway, peering, transit, VPN tùy kiến trúc).
3. Firewall/security groups/NACLs cho egress và return traffic, đúng ports/ephemeral ports.
4. SNAT IP/port pool đủ capacity cho số kết nối đang mở.
5. Remote server/partner cho phép source IP và kết nối có TLS/HTTP đúng.

NAT gateway trong cloud không nhất thiết nhìn thấy Pod IP nếu node đã SNAT trước. Nhiều cloud NAT architectures có public egress IP theo zone, subnet hoặc route; **không suy một IP duy nhất cho mọi Pod** khi chưa đo/đọc cấu hình.

### 9.3. Egress gateway của CNI/mesh

Một plugin có thể triển khai **egress gateway** để buộc những Pods/traffic được chọn đi qua node/gateway với IP nguồn ổn định. Service mesh cũng có egress gateway proxy ở lớp ứng dụng. Hai loại khác nhau:

~~~text
CNI Egress Gateway:
 Pod packet -> CNI redirect/routing -> gateway node -> SNAT / routing
              (source IP và 5-tuple có thể được dịch)

Service Mesh Egress Gateway:
 App -> sidecar/proxy -> mesh gateway -> external TCP/TLS
              (có thể là kết nối mới, SNI/policy riêng)
~~~

Nếu partner allowlist một public IP, cần xem **gateway thật sự được dùng** và NAT tiếp theo. Chỉ tạo egress gateway resource không bảo đảm mọi Pod được chọn, mọi FQDN hoặc mọi IP family tự đi qua; selectors, mode, priority, destination CIDRs và plugin version quyết định.

### 9.4. Proxy environment và NO_PROXY

Ứng dụng có thể dùng `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY` hoặc service mesh transparent interception. Khi dùng HTTP proxy, socket của Pod có thể là:

~~~text
Pod 10.244.7.23:50120 -> proxy.svc.cluster.local:3128
Proxy Pod/Node -> partner 203.0.113.20:443
~~~

Một test trực tiếp từ Pod tới `203.0.113.20:443` **không đại diện** app traffic đi proxy, cũng không chứng minh proxy upstream bị lỗi. Proxy access logs, CONNECT response (ví dụ 407 authentication), TLS/SNI và source IP của proxy là bằng chứng riêng.

Không chạy `curl --noproxy '*'` để bypass bắt buộc của tổ chức nếu policy không cho phép. Nếu có thử đối chứng được duyệt, ghi rõ **đường direct khác đường production**.

### 9.5. Khi không cần SNAT

Trong private routed networks, Pod CIDRs có thể được định tuyến trực tiếp tới đối tác hoặc data center; server cần route ngược tới Pod IP. Khi đó cấu hình không SNAT có thể là **đúng thiết kế**, còn ép SNAT có thể phá audit/identity. Với IPv6 routed, SNAT không phải lúc nào cần thiết. Chẩn đoán phải dựa trên kiến trúc return routing/firewall, không mặc định “mọi egress bắt buộc phải NAT”.

## 10. Kubernetes API: xác minh Pod, node và cấu hình policy đang tồn tại

### 10.1. Bắt đầu từ context và namespace đúng

Các lệnh sau chủ yếu đọc Kubernetes API, nhưng có thể phơi topology nội bộ; chỉ dùng kubeconfig/cluster được cấp quyền:

~~~bash
kubectl config current-context
kubectl get namespaces
kubectl get pods -n orders -o wide
kubectl get nodes -o wide
~~~

**Cẩn trọng:** `kubectl config current-context` cho biết context đang chọn trong kubeconfig, **không đủ để xác minh môi trường production/staging theo chính sách vận hành**; cần đối chiếu cluster identity/owner theo nguồn đáng tin trước các lệnh có tác động. Không in toàn bộ `kubectl config view --raw` vào báo cáo vì có thể chứa credentials.

Ví dụ đầu ra `kubectl get pods -o wide`:

~~~text
NAME                 READY   STATUS    IP           NODE
worker-7f4-example   1/1     Running   10.244.7.23  node-b
worker-7f5-example   1/1     Running   10.244.6.18  node-a
~~~

Cùng image nhưng khác node có thể đi qua **subnet route, NAT gateway/zone, CNI agent, node firewall và egress IP** khác nhau. Luôn ghi Pod UID hoặc creation timestamp để tránh nhầm khi Deployment replace Pod trùng tên logic.

### 10.2. Labels, namespace labels và owner của workload

~~~bash
kubectl get pod -n orders worker-7f4-example --show-labels
kubectl get pod -n orders worker-7f4-example -o wide
kubectl get namespace orders --show-labels
kubectl describe pod -n orders worker-7f4-example
~~~

`describe pod` có thể hiển thị annotations, events, image, environment metadata và trạng thái sidecars. Không sao chép toàn bộ vào ticket nếu chứa hostname, container args hoặc config nhạy cảm. Những trường cần tách:

- Pod namespace/UID/labels, service account.
- Node hiện chạy, Pod IP/IPs, `hostNetwork`.
- Container có sidecar proxy, init container, mesh annotations?
- Dấu hiệu Pod restart liên tục/CrashLoop hoặc app không ready: có thể là lỗi app chứ không phải egress.
- Trạng thái CNI attach/lifecycle errors ở Events, nếu có.

**Quan trọng:** `kubectl get pod -o wide` chỉ nêu IP/node, không chứng minh Pod đã đi qua gateway/SNAT nào.

### 10.3. Standard NetworkPolicy objects

~~~bash
kubectl get networkpolicy -A
kubectl get networkpolicy -n orders -o wide
kubectl describe networkpolicy -n orders worker-egress
kubectl get networkpolicy -n orders worker-egress -o yaml
~~~

Nếu không có policy mang tên `worker-egress`, ví dụ chỉ minh họa; dùng tên policy thực. `kubectl describe` là cách xem policy source trong API, **không phải verdict của dataplane**. Để tính egress effective cho Pod:

1. Xác định tất cả NetworkPolicies **trong namespace Pod**.
2. Đọc `podSelector` của từng policy và so với labels thực.
3. Chọn những policies khiến Pod bị cô lập `Egress` theo `policyTypes`.
4. Lấy hợp của mọi allow `egress.to` và `ports` từ các policies chọn Pod.
5. Xem destination IP, protocol/port, IP family và CNI policy engine/extended CRDs.
6. Nếu đích là Pod trong cluster, kiểm tra ingress policy của **destination** (nếu bị ingress-isolated).
7. Xác minh dataplane enforcement qua plugin observability/traces/logs khi có.

Đừng chỉ xem một default-deny policy rồi kết luận tất cả traffic bị chặn; có thể có allow policy khác. Ngược lại, chỉ thấy một allow `TCP/443` chưa đủ cho DNS, NAT/firewall và response path.

### 10.4. Kiểm tra CNI và add-on mà không suy đoán theo tên folder

~~~bash
kubectl get daemonsets -A -o wide
kubectl get pods -n kube-system -o wide
kubectl api-resources --api-group=networking.k8s.io
~~~

Các thành phần như Calico, Cilium, Antrea, kube-router, cloud VPC CNI hoặc policy controller riêng có thể hiện diện. Một cluster có nhiều add-ons; **chỉ dựa tên DaemonSet để xác định implementation và phiên bản enforcement là chưa đủ**. Cần xác minh cluster design/CNI mode và config của plugin qua owner.

Plugin-specific CRDs có thể nằm trong các API groups khác nhau, ví dụ policy/egress gateway của CNI. Không giả định các CRDs có sẵn. Khi không có quyền đọc, báo giới hạn RBAC thay vì tự xin cluster-admin hoặc bật debug logging toàn cluster.

### 10.5. kube-proxy, eBPF và NetworkPolicy

`kube-proxy` có thể dùng iptables/IPVS/nftables, còn một số CNI thực hiện Service load balancing/eBPF thay thế; **NetworkPolicy enforcement không bắt buộc nằm trong kube-proxy**. Nếu `iptables -L` không hiện rule tương ứng, đừng kết luận NetworkPolicy không hoạt động. Một số plugin áp policy ở TC/eBPF, OVS hoặc hệ riêng.

Xem thiết kế được triển khai; đừng reset iptables/nftables, kube-proxy hay CNI agents trên production để “thử lại”.

## 11. Đo DNS, route và TCP từ đúng Pod mà không làm sai bối cảnh

### 11.1. Dùng công cụ đã có trong Pod nếu được phép

`kubectl exec` là hành động **tạo process mới trong container**, có thể tác động workload nhạy cảm. Ví dụ chỉ áp dụng khi có quyền và image đã chứa tool:

~~~bash
kubectl exec -n orders worker-7f4-example -- cat /etc/resolv.conf
kubectl exec -n orders worker-7f4-example -- ip -br addr
kubectl exec -n orders worker-7f4-example -- ip -4 route
kubectl exec -n orders worker-7f4-example -- ip -4 route get 203.0.113.20
~~~

Nếu Pod có nhiều containers, cần chỉ định `-c <container-name>` khi thích hợp. Dù các containers trong cùng Pod thường chia sẻ network namespace, chúng có thể khác file system, proxy environment, DNS runtime libraries và application logic.

Nếu image distroless/không có shell, `ip`, `getent` hoặc `curl`, **không tự cài package** hoặc gắn privileged debug container vào Pod production. Dùng cluster observability, logs/metrics, traffic mirror hoặc debug workflow được phê duyệt.

### 11.2. DNS trong Pod khác DNS từ node

Ví dụ với tool có sẵn:

~~~bash
kubectl exec -n orders worker-7f4-example -- getent ahosts payments.partner.example.test
~~~

`getent` phản ánh NSS/libc resolver trong container; một ứng dụng Java/Go/Node có thể dùng DNS cache hoặc resolver behavior khác. Đọc:

- `/etc/resolv.conf`: `nameserver` là ClusterIP CoreDNS, NodeLocal hoặc resolver custom?
- `search` suffix và `ndots`: có thể phát sinh nhiều DNS queries cho FQDN.
- A/AAAA responses và TTL nếu công cụ hiển thị; record có đổi theo thời gian?
- `dnsPolicy` Pod: `ClusterFirst`, `Default`, `None` hoặc `ClusterFirstWithHostNet` tùy spec; với `hostNetwork` behavior DNS policy cần xem riêng.
- CoreDNS/NodeLocal DNSCache logs và upstream resolver, nếu có quyền.

Một Pod với `dnsPolicy: None` và `dnsConfig` tùy chỉnh có thể bỏ qua CoreDNS theo thiết kế; đừng mặc định mọi Pod dùng `kube-dns` Service.

### 11.3. TCP/HTTPS phép thử có hạn mức

Nếu công cụ đã cài và endpoint thử được phê duyệt:

~~~bash
kubectl exec -n orders worker-7f4-example -- curl -4 -sS --connect-timeout 4 --max-time 12 -o /dev/null -w 'remote=%{remote_ip} local=%{local_ip} http=%{http_code} total_s=%{time_total}\n' https://payments.partner.example.test/health
~~~

`/health` là endpoint ví dụ; **không gọi endpoint partner thật** khi chưa xác nhận method, rate limit, auth và side effects. `-4` dùng IPv4, cần thử `-6` riêng nếu cluster dual-stack và đích hỗ trợ. `http=000` nghĩa chưa có HTTP response hợp lệ, không phải mã server 000.

`local_ip` là IP của TCP socket **trước SNAT** trong Pod namespace (hoặc proxy socket context), không phải source IP public được partner thấy. `remote_ip` có thể là IP **proxy** nếu curl dùng proxy environment; xác minh đường proxy trước khi suy DNS và NAT.

### 11.4. Kiểm tra IP cụ thể nhưng vẫn giữ FQDN và TLS SNI

Nếu DNS/CNI đã trả `203.0.113.20`, để đối chứng IP này với FQDN đúng và certificate validation bình thường (chỉ khi direct path được phép):

~~~bash
kubectl exec -n orders worker-7f4-example -- curl --resolve 'payments.partner.example.test:443:203.0.113.20' --connect-timeout 4 --max-time 12 -sS -o /dev/null 'https://payments.partner.example.test/health'
~~~

`--resolve` ghim IP cho host/port trong **phép thử**, vẫn dùng URL hostname cho TLS/HTTP. Nó bỏ qua DNS lựa chọn IP thông thường, vì thế một phép thử thành công **không chứng minh DNS hoạt động**. Nếu môi trường dùng mandatory HTTP proxy, curl có thể vẫn đi proxy theo config; không dùng `--noproxy` để bypass ngoài policy. Ghi rõ mode, proxy và sự khác biệt của test.

### 11.5. So lỗi DNS/TCP/TLS/HTTP

| Quan sát | Nhánh điều tra |
| --- | --- |
| `getent` không trả IP, CoreDNS timeout | Egress DNS, NodeLocal DNS, CoreDNS upstream, namespace policy |
| DNS trả IP đúng, `curl` connect timeout | Egress policy, CNI/node route/NAT, cloud firewall/partner ACL, return path |
| TCP refused nhanh | Destination listener, firewall reject/RST, backend policy, wrong IP/port |
| TCP connect, TLS certificate error | SNI/SAN/trust, mTLS, TLS interception proxy, CA trust inside image |
| TLS tốt, HTTP 403 | Partner IP allowlist/WAF/auth/business policy, proxy authorization |
| Proxy HTTP 407 | Proxy authentication/config, không phải mặc định Pod route |
| HTTP 502/504 | Proxy/upstream backend timeout/reset; tách từng TCP segment |
| gRPC DEADLINE_EXCEEDED | gRPC deadline/app/backend/HTTP2/TCP path; cần traces, không quy ngay NetworkPolicy |

Dữ liệu từ Pod thành công và Pod lỗi nên dùng **cùng FQDN, remote IP, IP family, method, headers, proxy và time window** nếu muốn so một biến. Khác endpoint/CDN có thể làm đối chứng không hợp lệ.

## 12. Đọc CNI policy verdict và luồng quan sát

### 12.1. Policy allow không đảm bảo packet đến đích

Một standard NetworkPolicy `allow TCP/443 to 203.0.113.0/24` có thể đúng, nhưng:

- CNI agent trên node chưa program rules.
- Cloud Security Group cấm outbound TCP/443.
- NAT gateway thiếu route hoặc không còn SNAT ports.
- Pod route có destination qua VPN không hỗ trợ.
- Partner chặn public egress IP.
- Proxy interception làm connection thật tới port 3128 hoặc gateway khác.

Do đó cần phân biệt **API policy được khai báo** với **dataplane verdict** và thực tế packet đến server.

### 12.2. CNI-aware logs/flows

Các plugin có telemetry riêng: ví dụ Cilium có thể có flow observation/policy verdict qua Hubble hoặc agent diagnostics; Calico có dataplane logs/flow logs/policy trace tùy edition/config; Antrea/OVS có khả năng theo dõi phù hợp. Những tool names, API schemas và fields thay đổi theo version, nên **không chạy command tự suy** hoặc bật verbose audit toàn cluster nếu chưa có tài liệu và quyền.

Một flow record hữu ích phải trả lời:

~~~text
time:       2026-12-08T10:21:24+07:00
source:     namespace=orders, podUID=..., podIP=10.244.7.23
dest:       203.0.113.20:443 / TCP
verdict:    FORWARDED / DROPPED / UNKNOWN
policy:     exact policy/rule ID if plugin reports it
node:       node-b
stage:      Pod egress, overlay, node uplink...
identity:   CNI identity / labels if available
~~~

Nếu telemetry có `DROPPED by policy` cho đúng flow/time, đây là bằng chứng mạnh; nếu chỉ có tổng dropped packets của node, không thể gán mọi drop vào request này.

### 12.3. CNI-specific FQDN egress: tên có thể đổi IP

Một extension cho phép FQDN có thể dùng DNS response observation/cache để map domain → IPs. Tình huống partner dùng CDN, TTL ngắn, nhiều A/AAAA, hoặc ứng dụng dùng DoH có thể làm policy FQDN không nhìn thấy DNS queries như mong đợi. Đọc plugin-specific FQDN cache/flow verdict và DNS thực của ứng dụng; đừng coi một dòng `toFQDNs` trong CRD là bảo đảm vĩnh viễn mọi IP CDN được allow.

### 12.4. Policy ảnh hưởng reply traffic thế nào?

Stateful tracking/established connection return handling phụ thuộc CNI/implementation. Standard NetworkPolicy không có syntax “allow ephemeral reply ports” như một firewall stateless. Cloud subnet NACL **stateless** (ở một số nhà cung cấp) có thể cần rules cho return ephemeral ports, trong khi Security Groups thường stateful. Phải đọc loại firewall đang dùng, không copy một danh sách TCP ephemeral ports vào mọi NetworkPolicy như thể bắt buộc.

## 13. Linux node: routing, masquerade, conntrack và firewall

### 13.1. Đúng node trước khi chạy lệnh

Từ `kubectl get pod -o wide` xác định node thật. Với node Linux và quy trình truy cập đã được cho phép, lệnh **đọc-only** có thể gồm:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -4 route
ip -6 route
ip -4 route get 203.0.113.20
ip -s link
ss -tn
~~~

Route lookup tại **node** thể hiện host namespace, khác Pod route và có thể khác trường hợp Pod được egress gateway redirect. Không tự SSH mọi node khi chỉ một Pod lỗi; ưu tiên node đang chứa Pod và một node đối chứng.

### 13.2. Masquerade/NAT ở đâu?

Trên hệ cho phép và dùng iptables:

~~~bash
# Read-only; output có thể lớn, cần lọc với đúng quyền.
sudo iptables -t nat -S
sudo iptables -S
~~~

Nếu hệ dùng nftables:

~~~bash
sudo nft list ruleset
~~~

**Giới hạn:**

- Một CNI có thể program eBPF masquerading/policy, không xuất hiện như iptables chain.
- kube-proxy có thể dùng iptables/IPVS/nftables hoặc được thay thế bằng CNI eBPF.
- Chỉ xem một rule `MASQUERADE` chưa chứng minh **đúng packet** đã khớp rule đó.
- Lệnh đọc rules có thể lộ CIDRs/ACL nội bộ; bảo vệ output.
- Không chạy `iptables -F`, `nft flush ruleset` hoặc tạo `ACCEPT all` để thử production.

Nếu cần chứng minh source IP, phải correlate capture tại Pod/node uplink, NAT gateway telemetry và đối tác, không chỉ đọc rule danh nghĩa.

### 13.3. Conntrack/NAT state exhaustion

Tùy kernel/dataplane và quyền:

~~~bash
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
sudo conntrack -S
~~~

`conntrack` utility không phải host nào cũng cài; eBPF CNI hoặc cloud NAT có thể quản lý thêm state ngoài Linux conntrack. Các số trên thường là **counter của host/netns**, không tự quy cho Pod bị lỗi.

Dấu hiệu nghi exhaustion:

- `nf_conntrack_count` gần `nf_conntrack_max`, kernel logs có thông báo table full hoặc drops tương ứng.
- Tỷ lệ TCP connect timeout tăng ở node cụ thể khi concurrency lớn.
- Nhiều Pod trên node ấy fail, node khác khỏe.
- Cloud NAT logs/metrics báo SNAT port exhaustion/failed connections khi node conntrack chưa đầy.
- Tỷ lệ lỗi thay theo dest IP:port do port allocation limits.

**Cảnh báo:** Conntrack table còn dư không loại cloud NAT port exhaustion; cloud NAT khỏe không loại CNI map capacity. Phải đọc đúng state location. **Không chạy `conntrack -F`** hoặc tăng limits hàng loạt như phép thử: xóa state có thể làm rơi hàng nghìn connections.

### 13.4. Node CNI agent và dataplane drift

Kiểm tra node placement của CNI DaemonSet/pod, version, readiness, restarts, recent deploy và kernel/rules changes theo timestamp. Một CNI agent không ready có thể làm network policy/route không được program hoặc giữ state cũ, nhưng **không khẳng định agent lỗi chỉ vì Pod egress fail**.

Các sự kiện cần đối chiếu:

- CNI restart/upgrade, kube-proxy mode change.
- Node drain/reschedule, cloud subnet/ENI IP exhaustion.
- NAT gateway failover, route update, IP allowlist change.
- Egress gateway assignment change.
- NetworkPolicy label/selector changes.
- DNS/CoreDNS/NodeLocal rollouts.

Không restart CNI DaemonSet hoặc kube-proxy **để xem có hết lỗi không** khi chưa có kế hoạch vận hành; có thể gây gián đoạn cho toàn node/cluster.

## 14. Kiểm tra cloud route/NAT/firewall và đối tác

### 14.1. Cloud route table theo subnet/zone

Khi lỗi chỉ xảy ra với Pods trên node B, hỏi:

- Node A và B có cùng subnet/VPC/VNet route table không?
- NAT gateway có theo zone/subnet hoặc private route table khác không?
- Source private IP trước NAT có nằm trong range firewall allow không?
- Security group/NSG hoặc NACL của subnet/node nào khác nhau?
- Có private endpoint/peering/VPN route cụ thể hơn default không?
- IPv6 default route/egress-only Internet gateway/firewall có khác IPv4 không?
- Egress gateway CNI có chọn node B/gateway khác khi reschedule không?

**Không dùng lệnh cloud thay route** trong bước thu thập. Nếu thiếu cloud access, yêu cầu cloud network owner đối chiếu route tables, security controls và NAT logs theo source/node/time.

### 14.2. Stateful vs stateless firewall và đường về

Một flow có SYN outbound và SYN-ACK inbound cần đi qua policy cho cả chiều và return-path state phù hợp. Security group stateful thường tự cho return của flow được cho phép; stateless ACL/NACL có thể cần explicit return ephemeral ranges. Thiết kế và port ranges khác theo cloud/OS/NAT.

Nếu capture tại node có SYN rời nhưng không thấy SYN-ACK:

- Có thể cloud firewall/NAT/partner không trả.
- Có thể SYN-ACK đến interface/host khác hoặc bị asymmetric route/drop.
- Có thể capture sai interface, offload hoặc filters/drops.
- Có thể proxy/TLS service thực kết nối tới IP khác.

Không chỉ từ một capture trên node mà khẳng định một NACL đã chặn. Cần cloud flow logs/partner logs/capture nhiều điểm.

### 14.3. Partner source IP allowlist

Một IP public có thể ổn định theo thiết kế (egress gateway/NAT EIP) nhưng vẫn có điều kiện:

- Một node/zone hoặc fallback NAT IP khác.
- Proxy egress path và direct path có source khác.
- TCP vs UDP, IPv4 vs IPv6 có egress source khác.
- Cloud route failover/scale out làm thay IP public.
- Một Pod có mesh egress gateway, Pod khác đi direct SNAT.

Đối chứng hiệu quả là **partner logs ghi source IP và timestamp** kết hợp NAT/gateway logs của tổ chức. Nếu partner chỉ trả HTTP 403 sau TLS thay vì drop SYN, điều tra policy allowlist/WAF và application authentication riêng.

### 14.4. Private endpoint, NAT64 và IPv6

Một FQDN có thể resolve về private endpoint/PrivateLink-like address thay vì public; flow tới đó đi VPC/peering route, có thể **không đi cloud public NAT gateway**. Nếu IPv6-only Pod gọi IPv4-only destination, một kiến trúc NAT64/DNS64 có thể tồn tại, nhưng **không mặc định** Kubernetes tự cấp NAT64. Phải xem CNI/cluster IP family, IPv6 routing và DNS64/translator cụ thể.

Do đó không dùng “what is my public IP” làm kiểm chứng cho mọi private endpoint kết nối: nó đo một path khác.

## 15. Kiểm tra packet capture đa điểm để định vị drop/SNAT

### 15.1. Các điểm đo theo đường đi

~~~text
C1  Pod eth0 / app socket
         |
C2  Node host-side CNI / veth / BPF dataplane
         |
C3  Node uplink / ENI / routed underlay
         |
C4  Egress gateway / cloud NAT / enterprise firewall
         |
C5  Partner / destination socket and logs
~~~

Các điểm đo chỉ có ý nghĩa khi ghi **đúng Pod UID, Node, source/dest tuple và thời điểm**. CNI eBPF/overlay hoặc proxy có thể tạo nhiều flow khác nhau. Với NAT, `10.244.7.23:50012` trước SNAT có thể thành `198.51.100.72:45019` sau NAT. Cần NAT flow logs hoặc correlation theo timestamp/translated 5-tuple, không chỉ tìm literal Pod IP ở partner.

### 15.2. Capture ngắn và giới hạn quyền

Trong Pod/Node có quyền và công cụ được duyệt, ví dụ **chỉ minh họa**:

~~~bash
# Không chạy nếu chưa có approval capture, và phải thay interface/IP thật.
sudo tcpdump -i eth0 -nn -tttt -s 128 -c 100 'host 203.0.113.20 and tcp port 443'
~~~

Trên node, interface ra ngoài có thể là `ens192`/`eth0`/ENI, veth hoặc tunnel khác; trong Pod thường `eth0` nhưng CNI có thể khác. Snapshot `-c 100` giới hạn packets chứ **không giới hạn thời gian** nếu không có traffic; tổ chức cần timeout/process management phù hợp. Capture có thể chứa IP topology, HTTP plaintext, TLS SNI/metadata và dữ liệu nhạy cảm; hạn chế access/retention.

### 15.3. Bảng đọc capture đúng tầng

| Kết quả C1–C5 | Có thể hỗ trợ | Chưa đủ để kết luận |
| --- | --- | --- |
| C1 không thấy SYN, app báo lỗi DNS | Resolver/ứng dụng chưa tạo TCP | CNI firewall đã drop |
| C1 thấy SYN, C2 báo CNI policy denied | Pod egress policy enforcement | Cloud NAT có lỗi |
| C1 thấy SYN, C3 không thấy packet | Node CNI/forwarding hoặc capture sai điểm | Chính CNI agent là root cause |
| C3 thấy SNAT Node IP, C4 không nhận | Underlay/cloud route/firewall hoặc C4 capture thiếu | Node SNAT chắc chắn sai |
| C4 thấy NAT public IP, C5 không thấy | WAN/partner firewall/route hoặc logs thiếu | Partner policy chắc chắn chặn |
| C5 thấy SYN nhưng không phản hồi | Partner listener/firewall/backlog | Pod NetworkPolicy chặn |
| C5 trả SYN-ACK, Pod không nhận | Return path, conntrack/NAT/ACL hoặc capture thiếu | DNS resolver lỗi |
| TCP/TLS PASS, HTTP 403 | Auth/WAF/allowlist/identity | Pod thiếu default gateway |
| DNS query tới CoreDNS PASS, CoreDNS upstream timeout | CoreDNS upstream egress path | Workload Pod egress TCP/443 bị deny |

**Không thấy packet** là bằng chứng cần kiểm tra **capture completeness, NIC/interface, filter, clock sync, encapsulation, NAT, sampling và direction** trước khi nói packet đã bị drop. Wireshark retransmission/expert labels cũng là heuristics khi capture không đủ.

### 15.4. TLS và HTTP vẫn có thể gây lỗi dù SYN/ACK thông

- TLS SNI/SAN/trust chain không đúng, CA trong image thiếu, mTLS credential hết hạn.
- Proxy CONNECT authorization, sidecar egress policy hoặc gateway upstream fail.
- HTTP 403/429/503/504 do partner rate limit/authorization/overload.
- gRPC DEADLINE_EXCEEDED, UNAVAILABLE, HTTP2 flow control/keepalive.
- Backoff/retries có thể che lỗi đầu hoặc khuếch đại tải.

Kết luận “network tốt” chỉ vì TCP connect thành công là quá rộng; nhưng sau khi TCP/TLS hoàn tất và HTTP 403 nhận từ server, thay route/SNAT thường không phải bước ưu tiên nếu chưa có evidence IP allowlist.

## 16. Ma trận phép thử có kiểm soát

Giả sử đích đã được phê duyệt `payments.partner.example.test:443`, IP đo `203.0.113.20`. Ma trận:

| Nguồn/chặng | DNS | TCP/443 | HTTPS/health | Source IP tại đích | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| Pod A trên Node A | PASS/FAIL | PASS/FAIL | Code/timeout | NAT/gateway/partner log | Baseline tốt/xấu |
| Pod B cùng namespace trên Node B | PASS/FAIL | PASS/FAIL | Code/timeout | So Node A | Cô lập node/subnet |
| Pod khác namespace trên Node B | PASS/FAIL | PASS/FAIL | Code/timeout | So B | Gợi ý namespace policy/identity |
| Host process trên Node B | Có thể khác | PASS/FAIL | Code/timeout | Node/NAT | Không chịu toàn bộ Pod policy |
| CoreDNS Pod/node → upstream DNS | N/A | TCP/UDP 53 | DNS response | DNS resolver path | Cô lập DNS upstream |
| Egress proxy/gateway → partner | Theo proxy | PASS/FAIL | Code/timeout | Proxy EIP | Phân biệt hai TCP hops |

**Quy tắc:** So cùng FQDN, record IP, IP family, time window, method, proxy, policy labels khi muốn quy kết một biến. Một debug Pod ở namespace `default` có policy khác `orders`, vì vậy thành công ở debug Pod chỉ là đối chứng, không chứng minh workload gốc không bị deny.

### 16.1. Các biến cần cố định hoặc ghi rõ

- Node/zone/subnet/egress gateway assignment.
- Pod labels, service account, NetworkPolicy selection và CNI identity.
- DNS IP record, TTL, A/AAAA, CoreDNS/NodeLocal endpoint.
- Proxy/mesh injection, environment variables, HTTP method, SNI.
- TCP vs UDP, target port, IP family, connection reuse.
- Tải nền, NAT port use/conntrack capacity, rollout/time of day.

Nếu vừa đổi node, vừa đổi namespace, vừa đổi image/debug tool và remote IP thì không thể nói kết quả khác chỉ do network policy.

## 17. Quy trình 12 bước điều tra egress production

### Bước 1 — Định nghĩa flow bị lỗi

Ghi cluster/context, namespace, Pod UID, workload, node, source Pod IP, FQDN và **IP thực**, protocol/port, timestamp, symptom và SLA.

### Bước 2 — Tách DNS khỏi data path

Trong chính context được phép, đọc resolver configuration, A/AAAA, CoreDNS/NodeLocal/upstream logs. Nếu DNS pass nhưng TCP fail, không đổi DNS tùy tiện.

### Bước 3 — Xác minh Pod spec và policy labels

Kiểm tra labels, namespace, `hostNetwork`, `dnsPolicy`, sidecar/proxy, recent rollouts. Không quy source host-network Pod theo mặc định của CNI Pod.

### Bước 4 — Đọc tất cả standard NetworkPolicies chọn Pod

Tính union allow `Egress`, selectors và port/protocol. Kiểm tra CNI có enforce và CRD-specific policy nào bổ sung deny/FQDN không.

### Bước 5 — Kiểm tra Pod route và TCP/HTTPS có hạn mức

`ip route get` trong Pod nếu có, `curl`/service logs, phân biệt timeout/refused/TLS/HTTP status. Ghi local IP và remote IP theo ứng dụng.

### Bước 6 — So Pod tốt trên node khác và Pod cùng node khác policy

Giữ nguyên service/dest/method/time. So lỗi chỉ ở node, namespace, Pod labels hay toàn cluster.

### Bước 7 — Đọc node/CNI dataplane

Host routes, veth/ENI, CNI status/verdict, SNAT/masquerade config, conntrack/NAT state. Không mặc định iptables chứa mọi rule nếu dùng eBPF.

### Bước 8 — Đối chiếu egress source IP qua các chặng

Pod source → node uplink source → egress gateway/NAT public source → partner observed source. Nếu không có flow logs đủ, nêu rõ chặng chưa chứng minh.

### Bước 9 — Xem cloud subnet/firewall/NAT

Routes per zone/subnet, SG/NSG/NACL, NAT pool/port exhaustion, peering/VPN/private endpoints và asymmetric return path. Nhờ owner cloud/network cung cấp logs nếu thiếu quyền.

### Bước 10 — Kiểm tra proxy/mesh và đích

Ghi app có đi `HTTPS_PROXY`/sidecar/egress gateway không; xem partner allowlist/TLS/WAF/access logs. Một egress proxy có thể là điểm NAT/TLS/HTTP thực.

### Bước 11 — Capture/trace đa điểm nếu còn chưa rõ

Thu ngắn từ Pod, node, gateway và partner theo phê duyệt; ghép TCP SYN/SYN-ACK, NAT tuple, policy verdict và timestamps. Kiểm tra capture drops, clock offset và flow transformation.

### Bước 12 — Chốt kết luận, kế hoạch sửa và rollback

Chia **observed/hypothesis/not proven**. Chỉ thay rule CNI/NetworkPolicy/route/NAT/gateway/DNS theo owner, kiểm thử canary và rollback rõ. Đo lại từ **Pod bị lỗi ban đầu** trên điều kiện tương đương, không chỉ một debug Pod dễ thông hơn.

## 18. Các “cách chữa nhanh” có thể làm mất chứng cứ

### 18.1. Xóa toàn bộ NetworkPolicy

Xóa default-deny có thể làm traffic thông, nhưng cũng mở hàng loạt egress không mong muốn, che rule sai và vi phạm yêu cầu bảo mật. Thay vì thế, kiểm tra selector/verdict cụ thể, đưa thay đổi **hẹp** cho đúng Pod, đích và port sau approval.

### 18.2. Tăng conntrack hoặc xóa table

Tăng limits chỉ hữu ích khi bottleneck được chứng minh. `conntrack -F` xóa state, có thể làm rơi connections đang chạy; không chạy chỉ vì TCP timeout. Cloud NAT port exhaustion có thể không liên quan node conntrack max.

### 18.3. Chuyển Pod sang `hostNetwork: true` để “test”

HostNetwork thay network namespace, nguồn IP, DNS policy và policy enforcement context, thường bypass nhiều chặng Pod networking. Nếu test hostNetwork PASS, chỉ chứng minh **đường khác** chạy được, không đủ xác định lỗi do CNI hay một NetworkPolicy cụ thể. Không chuyển production workload sang hostNetwork để né egress deny mà không được duyệt.

### 18.4. Mở egress `0.0.0.0/0:0-65535`

Cho mọi Pod egress toàn Internet có thể che nguyên nhân nhưng tăng nguy cơ exfiltration. Nếu cần debug exception, dùng endpoint allowlist, TTL/owner, audit và rollback do security team phê duyệt. Không tạo NetworkPolicy `allow all` trên namespace nhạy cảm theo lời khuyên chung.

### 18.5. Sửa DNS public

Nếu tenant cần split DNS/private endpoint, ép Pod hoặc CoreDNS dùng resolver public có thể đưa request tới IP sai, lộ tên nội bộ hoặc khiến VPN không route. Phải xác minh DNS failure thực và resolver policy trước.

### 18.6. Bỏ TLS verification

`curl -k`/`--insecure` hoặc tắt mTLS không giải quyết NetworkPolicy/SNAT và còn che vấn đề chứng thư. Dùng FQDN đúng, trust store được quản trị và log handshake, không bỏ xác thực như phương pháp sửa mạng.

## 19. Tình huống A — Egress default-deny vô tình chặn DNS

**Bối cảnh giả định:** namespace `orders` áp `deny-all-egress`. Pod `worker` gọi `https://payments.partner.example.test` báo lỗi phân giải tên, dù team đã tạo một policy cho phép TCP/443 đến partner.

**Bằng chứng cần thu:**

1. Pod labels/namespace xác nhận default-deny và allow-TCP/443 đều chọn Pod.
2. `/etc/resolv.conf` trỏ tới CoreDNS/NodeLocal endpoint thật.
3. DNS queries UDP/53 hoặc TCP/53 không được allow theo effective policy của Pod.
4. CNI flow verdict (nếu có) chỉ rõ DNS flow bị policy drop; CoreDNS đang phục vụ Pod khác bình thường.
5. Khi thử kết nối TCP tới IP đã biết trên endpoint được phép, có thể thấy khác biệt DNS failure và TCP path, nhưng không mặc định thử bypass DNS là hành vi production hợp lệ.

**Kết luận có điều kiện:** policy egress **thiếu allow DNS phù hợp** là ứng viên mạnh. Sửa bằng policy hẹp tới resolver endpoint thực, đúng TCP/UDP 53, xác minh implementation CNI và owner, không mở egress toàn Internet.

## 20. Tình huống B — Một policy khác làm “deny-all” không thực sự deny

**Bối cảnh:** namespace `orders` có NetworkPolicy tên `deny-all-egress` chọn mọi Pod; người trực vẫn thấy một số Pod gọi TCP/443 ra ngoài.

**Giải thích chính:** standard NetworkPolicy là **allow-list cộng gộp**. Một policy khác với `podSelector` trùng nhãn Pod có thể cho phép egress TCP/443. Object có tên “deny-all” không tự có thứ tự ưu tiên cấm mọi allow khác.

**Cần làm:**

- Liệt kê **tất cả** NetworkPolicy trong namespace.
- Tính policyTypes/selector/allow union theo labels thật.
- Kiểm tra CNI enforcement và extension policies.
- So đúng Pod identity và 5-tuple; một Pod `hostNetwork` hoặc một proxy có thể đi khác policy path.
- Không gọi thành “CNI bị bypass” khi một rule allow khác đã áp dụng hợp lệ.

**Kết luận:** tên object không phải ngữ nghĩa. Hành vi egress có thể đúng theo union, chỉ thay policy sau khi đánh giá yêu cầu bảo mật và owner.

## 21. Tình huống C — API nhận NetworkPolicy nhưng CNI không enforce

**Bối cảnh:** đội vận hành tạo policy chặn egress, YAML hợp lệ và `kubectl get networkpolicy` thấy object. Workload vẫn gọi endpoint ngoài được.

**Khả năng cần kiểm tra:**

- Cluster networking plugin không thực thi standard NetworkPolicy hoặc tính năng chưa bật.
- Pod không match `podSelector`/namespace.
- Có allow policy khác, hoặc CNI extension policy cho phép.
- Workload dùng `hostNetwork`, sidecar/proxy, hoặc đi một path khác.
- Test thực kết nối tới IP/port khác với rule đang đánh giá.

**Kết luận:** Kubernetes API lưu policy không bảo đảm dataplane enforce. Cần xác minh CNI implementation và flow verdict; không sửa firewall cloud mù quáng hoặc giả định policy đã được áp chỉ vì YAML apply thành công.

## 22. Tình huống D — NAT gateway theo zone khiến source public IP thay

**Bối cảnh:** partner chỉ allow `198.51.100.72`. Pod trên node A/zone A gọi API thành công; cùng Deployment khi schedule lên node B/zone B thì timeout. Cloud NAT ở zone B dùng EIP `198.51.100.73`.

~~~text
Pod A -> Node A -> NAT Gateway A -> 198.51.100.72 -> Partner PASS
Pod B -> Node B -> NAT Gateway B -> 198.51.100.73 -> Partner FAIL
~~~

**Quy trình:**

1. Đo cùng destination, DNS A/AAAA và method trên hai Pods.
2. So node/zone/subnet/route tables và gateway association.
3. Dùng NAT flow logs/partner logs để chứng minh public source IP **của request bị lỗi**.
4. Phân biệt TCP timeout (drop tại firewall partner) với HTTP 403 (allowlist/WAF ở L7).
5. Xác minh egress design có yêu cầu một hay nhiều IP allowlisted; không thêm EIP không thuộc quyền tổ chức vào partner list.

**Kết luận:** IP source theo zone/NAT gateway là nguyên nhân có cơ sở nếu partner logs xác nhận. Không thay Pod IP/namespace DNS để sửa public allowlist.

## 23. Tình huống E — Chỉ một node gặp conntrack exhaustion

**Bối cảnh:** hàng chục Pods trên node B gặp connect timeout khi traffic tăng; Pods trên node A khỏe. Node B có `nf_conntrack_count` gần `nf_conntrack_max`, logs có table-full/drop counters tương ứng.

**Phân tích:**

- Đối chiếu số liệu trong **cùng phút lỗi**, không chỉ một counter tổng tại thời điểm khác.
- Kiểm tra conntrack/kernel dataplane scope và tỷ lệ new flows từ Pods.
- Kiểm tra CNI eBPF conntrack/maps nếu plugin dùng, không coi Linux nf_conntrack là state duy nhất.
- Xem Node B có disk/CPU/CNI agent/log errors gây delay tương tự không.
- Nếu cloud NAT shared nhiều nodes, phân biệt cloud SNAT exhaustion với node conntrack.

**Kết luận:** pressure ở state table Node B là ứng viên mạnh khi count/limit/drops cùng tăng. Không chạy `conntrack -F` để chữa nhanh vì có thể ngắt tất cả established flows.

## 24. Tình huống F — Cloud NAT thiếu cổng SNAT dù node còn capacity

**Bối cảnh:** nhiều Pods mở hàng nghìn short-lived TCP connections tới cùng API `203.0.113.20:443`. Kernel conntrack node còn dư, nhưng cloud NAT telemetry báo lỗi phân bổ source ports cho một egress IP/destination set.

**Dấu hiệu:**

- New connection failures tăng cùng concurrency; established connections có thể vẫn hoạt động.
- NAT gateway logs/metrics cho failures hoặc port allocation pressure.
- Chỉ một NAT EIP/zone hoặc một đích IP:port bị nặng hơn.
- App retry không có backoff có thể khuếch đại số connections ngắn.
- Một test `curl` đơn lẻ trong giờ thấp tải có thể PASS và không tái hiện.

**Kết luận:** nút thắt ở **cloud NAT port/state allocation** chứ không nhất thiết ở node NetworkPolicy. Cải thiện connection reuse/keepalive/rate, SNAT capacity/egress architecture theo owner và rollback; không tăng conntrack node nếu không có bằng chứng node thiếu.

## 25. Tình huống G — Policy IPBlock cũ khi partner chuyển sang CDN IP khác

**Bối cảnh:** standard NetworkPolicy allow `203.0.113.0/24` trên TCP/443. DNS `payments.partner.example.test` chuyển sang IP ngoài prefix (ví dụ `198.51.100.20`), ứng dụng vẫn dùng FQDN và đột nhiên timeout.

**Quy trình:**

1. Ghi A/AAAA/IP thực được app dùng lúc lỗi, TTL và DNS/CNAME chain.
2. So CIDR policy và plugin verdict cho destination mới.
3. Kiểm tra path đến IP mới có NAT/route khác hay không.
4. Nếu cần domain-based rules, xác định CNI extension hỗ trợ FQDN và cache semantics, không giả định standard NetworkPolicy có `toFQDNs`.
5. Thiết kế allowlist CIDR hoặc egress proxy theo hợp đồng partner và security team; không tự thêm `0.0.0.0/0`.

**Kết luận:** IP allowlist có thể trở nên không đủ khi backend/CDN đổi IP. Nhưng DNS đổi IP **chưa tự chứng minh** policy drop nếu chưa có verdict và path proof.

## 26. Tình huống H — Non-masquerade cho mạng riêng nhưng thiếu route chiều về

**Bối cảnh:** Pod `10.244.7.23` gọi server nội bộ `10.40.5.20` qua peering; cấu hình CNI giữ source Pod IP, nhưng mạng partner chỉ biết route về Node IP, không biết route về `10.244.0.0/16`.

**Quan sát giả định:**

~~~text
Pod SYN:
  src=10.244.7.23 -> dst=10.40.5.20:443

Partner receives SYN:
  src=10.244.7.23 (source Pod IP preserved)

Partner reply:
  dst=10.244.7.23, missing/incorrect return route
~~~

**Đối chiếu:** capture ở partner thấy SYN, reply không tới Pod; route table/peering firewall không có đường về Pod CIDR. CNI policy có thể allow hết nhưng TCP vẫn timeout.

**Kết luận:** đây là vấn đề **return routing và thiết kế SNAT**. Có hai hướng kiến trúc khác nhau: route Pod CIDR end-to-end hoặc SNAT tại egress/gateway có kiểm soát. Không ép SNAT mọi traffic nếu audit/security yêu cầu giữ Pod IP; quyết định thuộc owner network/cluster.

## 27. Tình huống I — NodeLocal DNSCache thay đổi đích DNS cần allow

**Bối cảnh:** NetworkPolicy cho DNS egress tới Pods `k8s-app=kube-dns` trong `kube-system`. Cluster bật NodeLocal DNSCache, `/etc/resolv.conf` trong Pod trỏ địa chỉ link-local `169.254.20.10` (ví dụ), DNS queries bắt đầu timeout.

**Điều tra:**

- Xem DNS resolver IP thực, CoreDNS Service và NodeLocal DNSCache DaemonSet/listener.
- Kiểm tra CNI policy xử lý địa chỉ node-local/hostNetwork và Service DNAT tại điểm nào.
- So Pod không chịu policy và Pod chịu policy, cùng hostname/time.
- Đọc NodeLocal DNSCache logs, upstream/health, tránh kết luận chỉ do policy nếu agent không sẵn sàng.
- Thiết kế rule cho resolver **theo CNI implementation**, không copy selector rule dùng cho CoreDNS Pod mà không test.

**Kết luận:** DNS traffic có thể cần policy/routing khác với giả định “mọi query tới CoreDNS Pod IP”. Không thay DNS thành public để né DNSCache doanh nghiệp.

## 28. Tình huống J — Proxy nhận 407/502, direct path hoạt động

**Bối cảnh:** ứng dụng có `HTTPS_PROXY` trỏ tới một proxy nội bộ. Pod direct `curl` tới partner trong môi trường test được phép PASS, ứng dụng vẫn nhận 407 hoặc 502 qua proxy.

**Giải thích:**

- Proxy 407 là dấu hiệu proxy authentication; 502 có thể là proxy không kết nối được upstream.
- App TCP connect tới **proxy IP/port**, không nhất thiết partner `:443` trực tiếp.
- NetworkPolicy từ app Pod có thể chỉ cần allow tới proxy, còn proxy workload cần egress riêng tới partner.
- Proxy source public IP hoặc egress gateway khác Node NAT; partner allowlist cần nguồn thực.
- DoH/proxy DNS có thể xảy ra trên proxy, không phải Pod.

**Kết luận:** phải tách **Pod→proxy** và **proxy→partner**. Một test direct PASS không chứng minh proxy path tốt; không bypass corporate proxy policy để “fix”.

## 29. Tình huống K — IPv4 ra ngoài được, IPv6 bị thiếu đường

**Bối cảnh:** Pod dual-stack trả A và AAAA cho cùng FQDN; `curl -4` hoàn thành, `curl -6` timeout. Một số clients fallback, tạo tail latency nhưng cuối cùng HTTP 200.

**Bằng chứng:**

1. Ghi địa chỉ A/AAAA và remote IPv6 thực, cluster Pod `podIPs`.
2. Kiểm tra IPv6 route từ Pod/node và CNI support.
3. Đọc IPv6 NetworkPolicy rules/capability, cloud firewall/egress gateway, v6 return path.
4. Xem IPv6 NAT64/NAT66/egress-only gateway theo kiến trúc thực, **không mặc định phải có NAT66**.
5. Nếu TCP IPv6 PASS nhưng TLS fail, xử lý CA/SNI/backend IPv6 riêng.

**Kết luận:** final HTTP 200 không chứng minh IPv6 path ổn. Không tắt AAAA/IPv6 toàn cụm theo phản xạ trước khi xác định DNS, route hoặc server listener thực.

## 30. Tình huống L — Egress gateway chuyển node gây đổi source IP

**Bối cảnh:** CNI egress gateway được cấu hình cho Pods label `app=worker`. Sau rollout/gateway failover, một phần request đi từ gateway B có IP public khác gateway A, partner allowlist chỉ có gateway A.

**Điều tra:**

- Xác minh resource/selector của egress gateway, Pod labels và destination CIDRs theo CNI version.
- So placement/health của gateway nodes, routing/egress IP assignment tại thời điểm lỗi.
- Đọc CNI flow verdict, NAT/gateway logs và partner-observed IP.
- Nếu service mesh egress gateway được dùng thay CNI gateway, truy vết sidecar → gateway → partner theo request ID, không gộp thành NAT packet.
- Xem fallback behavior có được thiết kế/allowlisted không; không tuyên bố failover hoạt động đúng chỉ vì node Ready.

**Kết luận:** định tuyến qua gateway và allowlist có thể không đồng bộ sau failover. Cần sửa cấu hình/chính sách theo owner với canary và rollback, không cố pin Pod vào một node để che root cause.

## 31. Tình huống M — Pod trên node khác namespace policy nhưng hostNetwork test PASS

**Bối cảnh:** một Pod non-hostNetwork chịu egress default-deny không tới `203.0.113.20:443`. Một debug DaemonSet chạy `hostNetwork: true` trên cùng node tới đích thành công; người trực kết luận NetworkPolicy “không liên quan”.

**Phân tích:** test hostNetwork dùng **host TCP/IP network namespace**, source Node IP, có thể không được standard Pod NetworkPolicy enforce như workload ban đầu. Nó loại trừ một số hạn chế của node/cloud path đối với host-originated flow, nhưng không phủ định CNI Pod policy, Pod IP SNAT hoặc per-identity egress gateway của workload.

**Kết luận:** hostNetwork PASS chỉ là đối chứng khác data path. Test lại trong Pod network context được phép và so CNI verdict, không thay workload sang hostNetwork để bypass egress isolation.

## 32. Tình huống N — Pod truy cập ClusterIP proxy, không thực kết nối partner

**Bối cảnh:** ứng dụng gọi `proxy.shared.svc.cluster.local:3128`, được chuyển vào một proxy Pod ở namespace `shared`. Proxy Pod chuyển tiếp HTTPS ra Internet. NetworkPolicy của `orders` cho phép TCP/443 tới partner nhưng không allow TCP/3128 tới proxy; app fail trước khi có kết nối ra ngoài.

**Cách khoanh vùng:**

1. App logs/`HTTPS_PROXY` và TCP remote IP xác nhận Pod thực gọi **ClusterIP proxy:3128**.
2. NetworkPolicy ở `orders` cần được xem theo đích proxy/pod/port phù hợp implementation, không chỉ partner IP/443.
3. Nếu Pod→proxy PASS nhưng proxy→partner timeout, xem egress policy/NAT của **proxy Pod**, không tiếp tục đổi `orders`.
4. Kiểm tra TLS CONNECT, proxy auth, HTTP 407/502 và allowlist public IP trên đối tác.

**Kết luận:** cùng một business request có thể gồm nhiều TCP connections và nhiều lớp chính sách. Phải xác định chặng nào lỗi.

## 33. Tình huống O — Egress path khác khi gọi private endpoint

**Bối cảnh:** `storage.partner.example.test` resolve trong cluster thành IP private `10.60.3.40` qua private link/peering. Người trực kiểm tra NAT public IP rồi thấy không có flow và kết luận NAT gateway hỏng.

**Phân tích:**

- Private destination có route cụ thể hơn default Internet nên **không cần qua public NAT**.
- NetworkPolicy `ipBlock`, host/node route, VPC route, private endpoint DNS, SG/NACL và return path mới là nơi cần đo.
- Không có public NAT flow là điều có thể đúng.
- Nếu cùng hostname resolve public khi DNS server khác, so resolver/split DNS và IP thật, không gộp hai paths.

**Kết luận:** egress ra **ngoài cluster** không đồng nghĩa ra **Internet public**. Phải phân loại private peering/VPN vs public NAT trước khi chẩn đoán.

## 34. Ma trận quyết định theo dấu hiệu

| Quan sát với đúng Pod và đích | Ưu tiên kiểm tra | Chưa thể kết luận |
| --- | --- | --- |
| Pod không resolve FQDN, policy chỉ allow TCP/443 | DNS egress/NodeLocal/CoreDNS | NAT TCP/443 chắc chắn hỏng |
| DNS tốt, CNI flow verdict `DROP policy` | Effective NetworkPolicy/CNI policy | Cloud firewall là nguyên nhân |
| NetworkPolicy không thấy object nhưng egress vẫn drop | CNI CRD/global policy, host/cloud firewall, mesh | Cụm không có bất kỳ egress policy |
| Có object policy nhưng traffic vẫn PASS | CNI enforce, selector/allow union, test context | CNI hỏng chắc chắn |
| Node A PASS, Node B FAIL | Node CNI/route, subnet NAT/zone, conntrack | Global CoreDNS lỗi |
| Node conntrack count gần max và drops tăng | Node NAT state capacity | Cloud NAT chắc chắn cạn ports |
| Node conntrack còn dư, cloud NAT báo port allocation fail | Cloud gateway SNAT capacity | Cần tăng node conntrack |
| Partner chỉ allow EIP A, request dùng EIP B | Public SNAT/egress gateway/allowlist | Pod IP sai |
| Node capture source=Node IP, Pod capture source=Pod IP | Node masquerade có thể đang hoạt động | Packet chắc chắn tới Internet |
| Partner nhận Pod IP private nhưng không reply | No-SNAT private route/return path | Phải SNAT mọi địa chỉ |
| `ipBlock` không bao phủ IP CDN mới | CNI egress policy, dynamic DNS/backend | DNS record chắc chắn sai |
| CoreDNS Pod upstream timeout | CoreDNS namespace egress/upstream route | Workload TCP/443 bị chặn |
| NodeLocal DNSCache đang dùng link-local resolver | DNS policy/endpoint thực | Selector CoreDNS Pod luôn đủ |
| App qua `HTTPS_PROXY` nhưng test direct PASS | Proxy path/egress gateway/credentials | Pod app route giống direct test |
| HTTP 407 sau TCP | Proxy authentication | Pod thiếu default route |
| HTTP 403 từ partner sau TLS | Partner WAF/allowlist/auth, source IP | CNI chặn TCP SYN |
| IPv4 PASS, IPv6 timeout | AAAA/IPv6 CNI route/ACL/return path | Tất cả egress đều khỏe |
| HostNetwork Pod PASS, normal Pod FAIL | Pod CNI/policy/SNAT context | Node routing chắc chắn nguyên nhân |
| Private endpoint không đi public NAT | Peering/private route/DNS | NAT gateway đã down |
| TCP SYN tới partner, SYN-ACK không về Pod | Partner/firewall/return NAT/conntrack/capture gap | DNS phải sửa ngay |

## 35. Mẫu biên bản sự cố egress, SNAT và policy

Mẫu dữ liệu giả định, không đại diện một cluster thật:

~~~yaml
incident_id: NET-K8S-EGRESS-20261208-010
lesson: "Kiểm tra đường ra ngoài, SNAT và chính sách egress của cụm"
status: investigating
time_window:
  start: "2026-12-08T10:21:00+07:00"
  end: "2026-12-08T10:24:00+07:00"
  clock_sync: "chưa xác minh giữa cluster, NAT gateway và partner"
scope:
  cluster_context: "prod-cluster-example (tên giả định)"
  namespace: orders
  workload: "deployment/worker"
  pod_name: worker-7f4-example
  pod_uid: "cần ghi UID thật"
  node_name: node-b
  node_zone: "zone-b; cần xác minh"
  cni_name_version: "chưa xác minh"
  dataplane_mode: "iptables/nftables/eBPF; chưa xác minh"
  pod_ip: "10.244.7.23"
  node_private_ip: "10.10.4.12"
destination:
  fqdn: payments.partner.example.test
  dns_a_result: "203.0.113.20; giả định"
  dns_aaaa_result: "chưa xác minh"
  protocol: TCP
  port: 443
  http_method: "GET read-only; giả định"
  tls_sni: payments.partner.example.test
  request_id: "req-810; giả định"
egress_path:
  pod_route_source: "10.244.7.23; cần đối chiếu ip route get"
  cni_egress_verdict: "chưa có flow log"
  node_snat_enabled_for_destination: "chưa xác minh"
  source_after_node: "10.10.4.12; ví dụ nếu masquerade"
  nat_gateway: "gateway-b; giả định"
  nat_public_source: "198.51.100.73; cần đối chiếu logs"
  service_mesh_or_http_proxy: "chưa xác minh"
  source_observed_by_partner: "chưa có chứng cứ"
policy:
  selected_networkpolicies: "chưa tính union"
  policy_types: "Egress; xác minh"
  external_destination_cidr_allowed: "chưa xác minh"
  dns_udp_tcp_53_allowed: "chưa xác minh"
  cni_extended_policy: "chưa xác minh"
  host_cloud_firewall_policy: "chưa xác minh"
network_state:
  pod_tcp_result: "connect timeout theo báo cáo; cần tái hiện"
  node_route: "chưa đọc"
  node_conntrack_state: "chưa đọc"
  cloud_nat_port_allocations: "chưa có metrics"
  return_path: "chưa xác minh"
  tcp_retransmissions: "chưa đo"
controlled_comparison:
  pod_same_workload_node_a: "PASS theo tình huống giả định"
  pod_same_workload_node_b: "TIMEOUT theo tình huống giả định"
  host_network_test: "chưa làm; không thay Pod context"
observed:
  - "Request trên node-b timeout theo tình huống giả định"
hypotheses:
  - "NAT EIP ở zone-b chưa có trong partner allowlist"
  - "CNI policy hoặc node route/conntrack khác node-a"
  - "Partner reply bị mất sau SNAT"
not_proven:
  - "Chưa chứng minh SYN bị chặn ở CNI/cloud NAT/partner"
  - "Chưa xác minh source IP công cộng của request lỗi"
  - "Chưa chứng minh DNS là nguyên nhân"
next_actions:
  - "Đọc Pod/node/policy với đúng context và timestamp"
  - "Lấy CNI verdict và cloud NAT metrics/flow logs"
  - "Nhờ partner xác nhận observed source IP và lỗi TCP/TLS"
  - "Chỉ capture ngắn đa điểm khi có owner/approval"
changes_made: "Không xóa NetworkPolicy, không sửa NAT/route/DNS"
rollback_prepared: false
owner: "SRE/Kubernetes phối hợp CNI, cloud network và đối tác"
security:
  credentials_in_ticket: false
  pcap_and_flow_log_access: "theo RBAC/retention của tổ chức"
~~~

Biên bản thật cần nêu command/tool version, time offset, Pod UID/node/label, record IP thực, timeout/error class, source IP qua từng NAT chặng và policy verdict; **không đưa kubeconfig, service-account tokens, private keys hoặc raw packet payload lên ticket thiếu quyền**.

## 36. Bài tập và đáp án định hướng

### Bài A — DNS bị chặn

**Đề:** NetworkPolicy cho Pod chỉ allow TCP/443 đến `203.0.113.0/24`, nhưng `getent ahosts payments.partner.example.test` timeout. Nên kiểm tra gì?

**Đáp án:** Kiểm tra resolver IP trong Pod, NodeLocal/CoreDNS mode, policy cho DNS UDP/TCP 53 và CNI verdict; TCP/443 allow không tự allow DNS.

### Bài B — Standard NetworkPolicy có hard deny?

**Đề:** Namespace có policy `deny-all-egress` và một policy khác allow TCP/443 chọn cùng Pod. TCP/443 vẫn PASS. CNI chắc chắn vi phạm?

**Đáp án:** Không. Standard NetworkPolicy cộng gộp allow rules; tên policy không tạo priority/hard-deny. Đọc tất cả policy selectors và CNI enforcement.

### Bài C — Label selector

**Đề:** Policy chọn `app=worker` nhưng Pod có `app=worker-v2`. Có thể áp policy đó không?

**Đáp án:** Không theo exact-match selector minh họa. Phải so Pod labels thực và mọi policy khác trong namespace.

### Bài D — Selector AND vs OR

**Đề:** Một `to` item chứa đồng thời `namespaceSelector` và `podSelector`; khi tách thành hai items `to`, phạm vi thay gì?

**Đáp án:** Trong cùng item là AND (Pod nhãn phù hợp thuộc namespace được chọn); tách hai items là OR, có thể mở rộng allow đáng kể. `podSelector` riêng chọn Pod trong namespace của policy.

### Bài E — DNS Pod khác NodeLocal DNSCache

**Đề:** NetworkPolicy allow DNS tới CoreDNS Pod selectors nhưng `/etc/resolv.conf` của workload trỏ `169.254.20.10`. Vì sao vẫn fail?

**Đáp án:** NodeLocal DNSCache có endpoint/link-local/hostNetwork semantics khác. Phải kiểm tra CNI policy handling, NodeLocal listener/upstream, Pod DNS route; không mặc định selector CoreDNS đủ.

### Bài F — Source Pod IP khác partner-observed IP

**Đề:** Pod IP `10.244.7.23`, Node IP `10.10.4.12`, partner thấy `198.51.100.72`. Có sai không?

**Đáp án:** Không nhất thiết. Node SNAT và cloud NAT/egress gateway có thể đổi source nhiều lần. Xem NAT chain/logs, đúng request/5-tuple/time.

### Bài G — NAT gateway đổi zone

**Đề:** Partner allow `198.51.100.72`, Pod trên zone B ra qua `198.51.100.73` và bị TCP timeout. Bước ưu tiên?

**Đáp án:** Xác minh partner observed source/ACL, cloud NAT route/EIP per-zone và request logs; phối hợp cập nhật egress architecture/allowlist theo owner, không sửa DNS vô cớ.

### Bài H — Node conntrack vs cloud NAT

**Đề:** Node conntrack count thấp nhưng cloud NAT báo SNAT allocation failures. Nên tăng `nf_conntrack_max` không?

**Đáp án:** Không chỉ vì vậy. Bottleneck có thể ở NAT gateway port pool; cần cloud telemetry, rates, connection reuse và owner. Node conntrack limits không sửa cloud exhaustion.

### Bài I — Return route no-SNAT

**Đề:** Pod gửi SYN nguồn `10.244.7.23` đến corporate server; server nhận SYN nhưng không có route trả về Pod CIDR. Có phải Pod policy deny?

**Đáp án:** Không. Đó là vấn đề return routing/no-SNAT design. Cần định tuyến Pod CIDR hoặc SNAT được quản trị, kiểm tra cả firewall chiều về.

### Bài J — Node khác nhau

**Đề:** Cùng Deployment/namespace, Pod Node A PASS và Node B FAIL. Điều gì nên đo?

**Đáp án:** Node placement, CNI agent/verdict, node route/SNAT/conntrack, subnet/zone NAT, firewall/underlay, cùng IP/port/time. Không khẳng định global DNS lỗi.

### Bài K — NetworkPolicy object tồn tại nhưng không enforce

**Đề:** `kubectl get netpol` có policy deny-all nhưng traffic ra ngoài được. Có đủ nói CNI bug?

**Đáp án:** Chưa. Kiểm tra Pod selectors, union allow, CNI enforcement support, hostNetwork/proxy path và test IP/port đúng. API existence không bảo đảm dataplane enforce.

### Bài L — Service mesh egress gateway

**Đề:** Pod socket kết nối proxy nội bộ `:3128`, partner log thấy IP public của gateway. Có thể lấy Pod IP để partner allowlist không?

**Đáp án:** Thường không đủ. Partner thấy IP của egress proxy/gateway sau các chặng NAT. Cần logs ở gateway và source public thực, xem cả hai connections.

### Bài M — Dynamic CDN IP

**Đề:** Policy `ipBlock` cho một `/24`, FQDN partner đổi A sang IP ngoài prefix. Có nên mở `0.0.0.0/0`?

**Đáp án:** Không. Xác minh DNS IP/TTL và CNI verdict, dùng giải pháp allowlist/FQDN extension/egress proxy do owner bảo trì; tránh mở egress toàn Internet.

### Bài N — HTTP 403

**Đề:** TCP/TLS thông, partner trả HTTP 403 đúng request. Có thể khẳng định lỗi Pod route/SNAT?

**Đáp án:** Không. Ưu tiên identity/authorization/WAF/IP allowlist (source public). Có thể có egress IP chưa allow, nhưng phải đọc partner logs, không thay route ngay.

### Bài O — HostNetwork debug PASS

**Đề:** HostNetwork Pod tới Internet PASS, normal Pod fail. Có loại trừ NetworkPolicy không?

**Đáp án:** Không. HostNetwork khác source/network namespace và có thể khác CNI policy enforcement, proxy/DNS và SNAT. Cần test trong context normal Pod và đọc flow verdict.

### Bài P — IPv4 tốt, IPv6 timeout

**Đề:** `curl -4` PASS, `curl -6` timeout, ứng dụng dual-stack cuối cùng vẫn 200. Có thể báo “không có vấn đề IPv6” không?

**Đáp án:** Không. Có thể fallback che lỗi. Đo AAAA, IPv6 source/route/CNI/firewall/return path, TLS nếu TCP thành công.

### Bài Q — Private endpoint không xuất hiện ở NAT public logs

**Đề:** FQDN resolve `10.60.3.40` và traffic đi private peering; NAT public dashboard không có flow. NAT lỗi?

**Đáp án:** Không nhất thiết. Route private thường bỏ qua Internet NAT. Xem DNS private, VPC route/peering/ACL và return path.

### Bài R — IPBlock và Service DNAT

**Đề:** NetworkPolicy egress `ipBlock` trỏ ClusterIP một Service, nhưng client vẫn fail. Có thể khẳng định policy controller sai?

**Đáp án:** Chưa. Service DNAT/Pod endpoint và policy-before/after-NAT semantics khác theo CNI, `ipBlock` chủ yếu dành cho external CIDRs. Cần flow verdict và đúng endpoint IP/port, không suy từ ClusterIP string.

### Bài S — Tắt chính sách để test

**Đề:** Một kỹ sư đề nghị xóa mọi NetworkPolicy ở namespace thanh toán và thử lại. Vì sao không hợp lệ?

**Đáp án:** Có thể mở egress nguy hiểm, ảnh hưởng nhiều Pods và làm mất baseline. Ưu tiên đọc tất cả policies, CNI verdict, kiểm thử canary có quyền với rule tối thiểu và rollback.

### Bài T — Packet ở Node nhưng Pod không thấy reply

**Đề:** Node uplink nhận SYN-ACK từ Internet cho flow sau SNAT, nhưng Pod không nhận. Nên xem gì?

**Đáp án:** Reverse NAT/conntrack/eBPF state, route về Pod, CNI forwarding/policy, node firewall, capture point và timestamp. SYN-ACK ở node không chứng minh guest đã nhận; không sửa DNS vì TCP reply đã quay về node.

## Checklist cuối buổi chẩn đoán

1. Đã xác định **đúng cluster context, namespace, Pod UID/name, node/zone, CNI version** và thời điểm lỗi chưa?
2. Đã ghi **FQDN, A/AAAA, remote IP thực, TCP/UDP port, application method, IP family và proxy** chưa?
3. Có phân biệt DNS failure, TCP timeout/refused, TLS error, HTTP 403/502 và gRPC status theo đúng tầng chưa?
4. Đã đọc Pod labels/namespace labels và **tất cả NetworkPolicies chọn Pod**, không chỉ một default-deny?
5. Có nhớ standard NetworkPolicy có **additive allow rules**, không có hard ordered deny, và cần CNI enforcement không?
6. Có hiểu **`namespaceSelector` + `podSelector` cùng item là AND, khác items là OR** không?
7. Có kiểm tra DNS tới **CoreDNS/NodeLocal DNSCache** và cả CoreDNS upstream egress khi cần chưa?
8. Đã đối chiếu Pod source IP/route với **Node source/route**, không coi hai netns là một chưa?
9. Đã xác minh node masquerade/CNI eBPF/iptables/nftables và **non-masquerade CIDRs** theo triển khai?
10. Có xác định **public source IP mà partner thật thấy**, sau cloud NAT/egress gateway/proxy, không suy từ Pod IP?
11. Đã xem node conntrack và **cloud NAT SNAT port allocation** như hai state locations khác nhau?
12. Có kiểm tra subnet/zone route, SG/NSG/NACL, egress gateway assignments và return path chưa?
13. Nếu dùng policy FQDN, đã xác nhận đó là **CNI extension**, không phải trường chuẩn của NetworkPolicy?
14. Có phân biệt Pod→ClusterIP proxy, proxy→Internet và direct Pod→Internet thành **các connections khác nhau** chưa?
15. Có so **cùng workload/dest trên Node A và Node B**, đồng thời giới hạn các biến khác chưa?
16. Đã hiểu `hostNetwork: true`, debug Pod ở namespace khác và curl direct **không đại diện** Pod workload gốc chưa?
17. Nếu có dual-stack, đã thử **IPv4 và IPv6 riêng** cùng listener/policy/return path chưa?
18. Nếu có capture, đã chọn đúng **Pod/Node/NAT/partner points**, ghi NAT 5-tuple, timestamp, drop stats và phép đo không thiếu packets?
19. Có tránh xóa policies, flush conntrack, đổi DNS public, disable CNI/firewall, bỏ TLS verification hoặc scale flood theo phỏng đoán chưa?
20. Biên bản có **observed/hypothesis/not proven**, owner, approval, canary, cách kiểm chứng lại và rollback chưa?

## Ghi nhớ

**Egress của Kubernetes không phải một bước “Pod ra Internet”: đó là chuỗi DNS → Pod network namespace/CNI → policy → node route/SNAT → cloud NAT/firewall hoặc gateway/proxy → đích và đường về.** Một NetworkPolicy allow không bảo đảm cloud firewall/partner allow; Node Internet tốt không chứng minh Pod được phép; partner thấy IP gateway/public SNAT chứ không nhất thiết Pod hay Node IP. CNI có thể dùng iptables/nftables, eBPF hoặc các cơ chế gateway khác, nên phải đo đúng implementation, đúng source và đúng thời điểm. Chỉ sau khi ghép **Pod labels/policy verdict, DNS record, IP/port/route, NAT translations, conntrack/gateway logs, TCP/TLS/HTTP và phản hồi đối tác** mới đề xuất thay đổi có owner, thử nghiệm và rollback; không sửa cấu hình theo phỏng đoán.
