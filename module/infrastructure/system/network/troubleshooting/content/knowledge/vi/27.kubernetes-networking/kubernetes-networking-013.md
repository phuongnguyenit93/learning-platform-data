# Kiểm tra MTU overlay và vấn đề dual-stack trong cụm

Một ứng dụng trong Kubernetes gọi Service nội bộ rất nhanh với request nhỏ nhưng upload 200 KiB hoặc bắt tay TLS có chứng chỉ lớn lại bị treo. Pod trên cùng node gọi nhau tốt; Pod trên **hai node khác nhau** gặp lỗi. Nhóm vận hành thấy card vật lý `mtu 1500`, ping mặc định thành công và CoreDNS trả đúng địa chỉ nên muốn tăng timeout hoặc tắt NetworkPolicy. Đó chưa phải chẩn đoán: **overlay có thêm header làm giảm MTU hữu dụng**, ICMP báo *Packet Too Big* có thể bị lọc, hoặc một họ địa chỉ IPv6 trong cluster dual-stack đang được cấu hình/định tuyến khác IPv4.

Bài thuộc chương **Kubernetes** của dịch vụ **NETWORK_TROUBLESHOOTING**. Mục tiêu là đo đạc và diễn giải tuyến **Pod → node → overlay/tunnel → underlay → node → Pod/Service**, nhận diện lỗi MTU/Path MTU Discovery (PMTUD) và bất đối xứng IPv4/IPv6, rồi ghép dữ kiện IP, route, TCP, ICMP, TLS, HTTP/gRPC, packet capture và log trước khi thay cấu hình. Không có một giá trị MTU hay lệnh CNI đúng cho mọi cụm.

> **Phạm vi thực hành và an toàn:** Các tên `shop`, `web-abc`, `api-xyz`, `orders`, interface `eth0`/`ens192`, Pod IP `10.244.1.21`, `10.244.2.33`, IPv6 `fd00:10:244:1::21` và ClusterIP `10.96.40.15` đều là **ví dụ giả định**. Địa chỉ `192.0.2.10`, `198.51.100.20`, `2001:db8::/32` là dải tài liệu. Chỉ dùng lệnh quan sát trong cluster/namespace được cấp quyền. Không `kubectl apply/patch/delete`, tăng MTU, chỉnh MSS, tắt ICMP, tắt firewall, đổi CNI hoặc triển khai privileged debug Pod nếu chưa có phê duyệt và phương án rollback. Packet capture và log có thể lộ địa chỉ, token hoặc payload.

## 1. Mục tiêu học tập và bốn câu hỏi đầu tiên

Sau bài này, bạn có thể:

1. Phân biệt **interface MTU**, **underlay path MTU**, **overlay/tunnel overhead**, **Pod MTU** và **TCP MSS**.
2. Tính MTU hữu dụng bằng ngân sách header cho một kịch bản VXLAN/Geneve giả định; giải thích vì sao không áp mặc định `1450` cho mọi cluster.
3. Diễn giải **IPv4 DF/Fragmentation Needed**, **IPv6 Packet Too Big** và **PMTUD/PLPMTUD**, phân biệt ICMP bị lọc với lỗi route/firewall hoặc ứng dụng.
4. Kiểm tra các đoạn **Pod cùng node**, **Pod khác node**, **Pod → ClusterIP Service**, **Pod → địa chỉ ngoài cluster** để tìm chặng đầu tiên thay đổi triệu chứng.
5. Đọc `ip link`/`ip route`, node route/interface, Pod MTU, CNI/overlay mode, packet size/DF và TCP retransmission trong đúng namespace.
6. Xác nhận cluster dual-stack trên **node, Pod, Service, EndpointSlice, DNS A/AAAA, CNI và NetworkPolicy**, không nhầm một Service có IPv6 với mọi Pod có IPv6.
7. Chẩn đoán IPv4 thành công nhưng IPv6 thất bại, lỗi chỉ ở packet lớn, lỗi chỉ giữa các node và lỗi chỉ qua Service VIP.
8. Ghi biên bản có **bằng chứng, khoảng đo, giới hạn, phản chứng và phương án kiểm chứng** thay vì thay network config theo phỏng đoán.

Trước khi thu packet hãy trả lời:

- **Chặng nào lỗi?** Pod→Pod cùng node, Pod→Pod khác node, Pod→Service hay Pod→Internet?
- **Đúng họ IP nào?** IPv4, IPv6, hay client nhận cả A/AAAA nhưng chọn một họ không hoạt động?
- **Kích thước nào bắt đầu lỗi?** Payload nhỏ vẫn được nhưng lớn timeout có thể gợi ý PMTU; không phải bằng chứng duy nhất.
- **Datapath thực có encapsulation nào?** VXLAN, Geneve, IP-in-IP, WireGuard, IPsec, direct routing, cloud VPC hoặc kết hợp nhiều lớp?

~~~mermaid
flowchart LR
    C["Pod nguồn\neth0 / route / DNS"] --> V["veth / CNI datapath\nNetworkPolicy"]
    V --> T["Overlay encapsulation\nVXLAN/Geneve/tunnel nếu có"]
    T --> U["Underlay Node A → Node B\nNIC, gateway, fabric MTU"]
    U --> D["Decapsulation\nCNI / service dataplane"]
    D --> P["Pod đích\nTCP/UDP/TLS/HTTP"]
    U -. "ICMP Fragmentation Needed / IPv6 PTB" .-> C
~~~

Sơ đồ là mô hình khái niệm. Với **direct routing/eBPF/cloud-native Pod routing** có thể không có VXLAN/Geneve, và ICMP PMTU feedback có thể được xử lý ở tunnel endpoint/node trước khi tới Pod. Không được xem hình như tuyến vật lý đúng của mọi cluster.

## 2. MTU, Path MTU, MSS và packet size khác nhau thế nào?

**MTU (Maximum Transmission Unit)** của một interface IP là kích thước IP packet tối đa mà interface có thể truyền theo cấu hình, thông thường **không tính** Ethernet header/FCS/preamble. **Path MTU** là kích thước IP packet lớn nhất có thể đi qua **cả đường** không cần phân mảnh ở tầng xét đến. **TCP MSS** là lượng TCP payload tối đa trong một segment theo quảng bá/negotiation, chịu tác động của IP/TCP headers và cơ chế PMTU.

| Thuật ngữ | Ví dụ | Không nên hiểu thành |
| --- | --- | --- |
| **Underlay NIC MTU** | Node `ens192 mtu 1500` | Pod path MTU chắc là 1500 |
| **Overlay interface/Pod MTU** | Pod `eth0 mtu 1450` | Mọi packet tối đa 1450 byte **ứng dụng data** |
| **Underlay path MTU** | Giữa hai node qua mạng vật lý là 1500 | Đúng cho mọi node-pair, VPN và internet path |
| **Overlay overhead** | Header outer IP/UDP/VXLAN/inner Ethernet | Một con số cố định cho mọi CNI và mọi IP family |
| **TCP MSS** | IPv4/TCP không options, MTU 1450 → MSS cơ sở 1410 | TLS record/HTTP body sẽ được gửi nguyên khối 1410 |
| **Payload ứng dụng** | HTTP POST 200 KiB | Một packet IP 200 KiB bắt buộc không phân đoạn |
| **GSO/TSO/GRO** | Host capture hiển thị segment logic lớn | Wire thật có frame lớn như host pcap |

### 2.1. Công thức MTU hữu dụng

Với một datapath encapsulation đơn giản:

\[
\mathrm{MTU}_{\text{inner, tối đa}} \leq
\mathrm{PMTU}_{\text{outer path}} -
\mathrm{encapsulation\ overhead}
\]

**Overhead phải tính theo đường thực**: outer IPv4/IPv6, UDP, VXLAN/Geneve, Ethernet inner, tunnel security headers, options, thêm encapsulation và các ràng buộc CNI/provider. Nếu uplink NIC là 9000 nhưng một router/hop chỉ hỗ trợ 1500, lấy **underlay path MTU thực**, không lấy giá trị 9000 của NIC.

### 2.2. Ví dụ VXLAN cơ sở với outer IPv4/IPv6

Giả định **VXLAN cơ sở, không options/bổ sung encapsulation**, mang một Ethernet frame inner. Trong phép tính IP MTU thông dụng:

| Thành phần | Outer IPv4 | Outer IPv6 |
| --- | ---: | ---: |
| Outer IP header (không extensions/options) | 20 B | 40 B |
| UDP header | 8 B | 8 B |
| VXLAN header | 8 B | 8 B |
| Inner Ethernet header (không VLAN tag) | 14 B | 14 B |
| **Tổng overhead xấp xỉ** | **50 B** | **70 B** |

Với **underlay PMTU = 1500 B**:

\[
\mathrm{inner\ MTU}_{\text{outer IPv4 VXLAN}}
\approx 1500 - (20+8+8+14)=1450\ \mathrm{B}
\]

\[
\mathrm{inner\ MTU}_{\text{outer IPv6 VXLAN}}
\approx 1500 - (40+8+8+14)=1430\ \mathrm{B}
\]

Đây là **mô hình số học để hiểu cơ chế**, không phải quy định mỗi CNI buộc đặt Pod MTU 1450/1430. Một số đường bổ sung VLAN, Geneve options, encryption, nested tunnels, VPN hoặc dùng IP-in-IP/direct routing; Docker/Kubernetes networking còn có những cơ chế xử lý fragmentation/GSO khác nhau. Với Geneve, overhead cơ bản có thể giống lớp VXLAN ở phần header 8 byte nhưng **options biến thiên**, nên số 50/70 không tự đủ.

### 2.3. Ngân sách MTU và TCP MSS

Giả sử Pod IPv4 `eth0 mtu 1450`, TCP không có IP options và tính theo IP header 20 B + TCP header cơ sở 20 B:

\[
\mathrm{MSS}_{\mathrm{IPv4,\ cơ\ sở}}
\approx 1450 - 20 - 20 = 1410\ \mathrm{B}
\]

Giả sử Pod IPv6 `eth0 mtu 1450`, IPv6 header 40 B và TCP header cơ sở 20 B:

\[
\mathrm{MSS}_{\mathrm{IPv6,\ cơ\ sở}}
\approx 1450 - 40 - 20 = 1390\ \mathrm{B}
\]

TCP options và extension headers làm overhead mỗi segment thay đổi; offload có thể cho host capture thấy segment logic lớn. MSS advertised trong SYN có thể phản ánh giao diện/local route lúc handshake và được điều chỉnh theo PMTU/stack sau đó. **Không dùng riêng `MSS=1410` để chứng minh end-to-end outer PMTU đã đúng**, vì nested tunnel/underlay hops vẫn có thể làm path MTU nhỏ hơn.

## 3. Đường mạng Kubernetes: overlay hay direct routing?

Kubernetes network model đòi các Pod theo thiết kế cluster có khả năng giao tiếp với nhau qua mạng được CNI/đơn vị hạ tầng thiết lập. Nhưng **Kubernetes không bắt buộc tất cả CNIs dùng cùng một overlay**.

| Datapath | Mô hình thường gặp | Câu hỏi MTU cần hỏi |
| --- | --- | --- |
| **VXLAN** | Chèn UDP/VXLAN header giữa các node, inner Ethernet/IP | Outer family nào, PMTU underlay bao nhiêu, Pod MTU đã trừ overhead chưa? |
| **Geneve** | Tương tự tunneling với header/options mở rộng | Có Geneve options, thêm security/encapsulation không? |
| **IP-in-IP** | Inner IP encapsulated trong outer IP | Outer IPv4/IPv6, routing, DF và hành vi PMTUD ra sao? |
| **WireGuard/IPsec** | Mã hóa/lớp tunnel tùy CNI/service | Có overhead bảo mật làm inner MTU thấp hơn? |
| **Direct/native routing** | Route Pod CIDR giữa nodes/cloud fabric, không overlay kiểu VXLAN | Underlay thật đã biết route Pod CIDR, host firewall/ENI/MTU đồng nhất? |
| **Cloud provider CNI** | Pod IP/ENI, overlay hoặc tổ hợp tuỳ plugin | Giới hạn VPC fabric, jumbo frames, security groups/NAT và IPv6 support? |
| **Service proxy/eBPF** | Chuyển Service VIP tới backend thông qua policy/dataplane | Service path có NAT, tunnel hoặc backend path khác PodIP trực tiếp? |

Các công nghệ CNI như Flannel, Calico, Cilium hoặc cloud CNIs có **nhiều chế độ** tuỳ version và cấu hình. Đừng suy «cluster dùng Cilium nên chắc VXLAN» hoặc «Calico chắc IPIP». Tìm thông tin từ **cấu hình chính thức và runtime của cluster được phép đọc**, sau đó kiểm packet/counter trên đường thực.

### 3.1. Same-node thành công, cross-node thất bại gợi ý gì?

Hai Pods cùng node có thể đi qua veth/bridge/eBPF local datapath mà **không chạm underlay liên node**. Khi Pods nằm trên hai nodes, packet có thể đi qua tunnel/physical NIC, routers, security groups và MTU underlay. Nếu cross-node chỉ lỗi với packet lớn, ưu tiên giả thuyết **overlay overhead/PMTU**, nhưng vẫn xem:

- NetworkPolicy hoặc CNI policy phân biệt node hoặc namespace.
- Node route sai, IPIP/VXLAN/Geneve UDP port bị chặn, firewall/ACL hoặc tunnel peer unhealthy.
- Đường underlay giữa **cặp node cụ thể** có MTU nhỏ do VPN/peering/cloud fabric.
- Stateful firewall/NAT trả ICMP hoặc ACK về sai node, làm giả thành PMTUD black hole.
- App/proxy/LB chọn backend khác khi client ở node khác; không cùng một TCP 5-tuple.

### 3.2. Đường Pod → Service không nhất thiết giống PodIP trực tiếp

Client gọi **Service ClusterIP:port**, dataplane có thể chọn một Pod bất kỳ, thực hiện NAT/load balancing và áp traffic policy. Client gọi **PodIP:targetPort** trực tiếp lại kiểm một backend cụ thể. So hai đường giúp khoanh vùng Service proxy và backend, nhưng **cần biết Pod nào được chọn và node nào đặt backend** trước khi quy lỗi cho overlay. Sidecar/mTLS hoặc Ingress có thể thêm một TCP/TLS hop.

## 4. PMTUD: vì sao ping nhỏ chạy nhưng TLS/HTTP lớn treo?

Khi sender phát packet lớn hơn path MTU ở một hop, cơ chế dự kiến có thể báo về đường gửi để điều chỉnh packet size. Nhưng loại tín hiệu và quy tắc phân mảnh **khác IPv4 và IPv6**.

### 4.1. IPv4: DF và ICMP Fragmentation Needed

Với IPv4, router trung gian có thể phân mảnh packet **nếu giao thức/cấu hình cho phép và DF không đặt**; nếu packet vượt outgoing MTU và **Don't Fragment (DF)=1**, router thường phải drop và gửi **ICMP Destination Unreachable, type 3 code 4: Fragmentation Needed and DF set** (theo semantics RFC 1191 và triển khai liên quan), lý tưởng kèm next-hop MTU. Firewall có thể chặn ICMP chiều về, khiến sender không nhận phản hồi PMTU.

~~~text
Pod gửi IPv4 TCP packet có DF (ví dụ inner 1450 B)
  → node đóng VXLAN outer IPv4, thêm 50 B
  → underlay path thực chỉ cho 1460 B
  → encapsulated packet 1500 B quá lớn so với path
  → cần xử lý PMTU/ICMP hoặc giảm inner size

Nếu ICMP feedback bị lọc và TCP vẫn gửi segment quá lớn:
  → SYN và packet nhỏ vẫn đi
  → DATA/TLS lớn bị mất, retransmission/timeout
  → hiện tượng gợi ý PMTU black hole
~~~

**Không coi mọi failure packet lớn là ICMP bị block.** Node có thể tự drop vì egress MTU, CNI không xử lý tunnel PMTUD đúng, outer DF policy đặc thù, firewall drop fragment, hay server app không đọc. Cần capture/counters để xác định gói tới đâu.

### 4.2. IPv6: router không fragment, ICMPv6 Packet Too Big

IPv6 routers **không phân mảnh gói đang được forward** như IPv4. Khi packet vượt MTU của next hop, router drop và gửi **ICMPv6 Packet Too Big (type 2)** về nguồn; nguồn phải giảm kích thước packet hoặc dùng cơ chế fragmentation tại endpoint phù hợp. ICMPv6 PTB đặc biệt quan trọng đối với PMTUD (RFC 8200/8201).

Một IPv6 link có **minimum MTU 1280 B** theo IPv6. Overlay/tunnel cần đảm bảo đường IPv6 có khả năng vận chuyển datagram theo yêu cầu; chỉ trừ 70 B từ underlay 1280 thành «Pod IPv6 MTU 1210» rồi coi hợp lệ là cách lập luận sai. Tùy stack và tunnel có thể phải dùng **outer fragmentation ở nguồn, underlay MTU lớn hơn, giảm overhead hoặc giải pháp xử lý PMTU khác**.

**Không chặn toàn bộ ICMPv6 vì gọi là «ping»**: Neighbor Discovery, Packet Too Big và thông báo lỗi điều khiển là một phần hoạt động IPv6. Kiểm NetworkPolicy/CNI/node firewall thực tế và chính sách cho ICMPv6, không mở bừa mọi traffic khi chưa có yêu cầu.

### 4.3. Classical PMTUD và Packetization Layer PMTUD

- **Classical PMTUD** dựa vào phản hồi ICMP/ICMPv6 để biết chặng cần giảm kích thước.
- **Packetization Layer PMTUD (PLPMTUD)** và **Datagram PLPMTUD (DPLPMTUD)** kiểm thử kích thước ở tầng transport/packetization, tránh phụ thuộc hoàn toàn vào ICMP trong một số giao thức/stack. Việc có sử dụng hay không phụ thuộc ứng dụng/kernel/transport; **không giả định mọi TCP, UDP hoặc QUIC đều cùng một thuật toán**.
- **TCP MSS clamping** đôi khi được dùng ở tunnel/gateway để giới hạn TCP segment; nó **không tự chữa UDP, QUIC, ICMP hoặc datagram khác**. Một kết nối TCP đi tốt sau MSS clamp chưa chứng minh mọi giao thức trên overlay đã có PMTU đúng.
- **TLS records** có thể lớn hơn MTU nhưng TCP sẽ phân đoạn; lỗi xuất hiện khi các segments vượt **thực tế path MTU**, không phải cứ TLS certificate lớn nghĩa là TLS tự gửi một IP packet khổng lồ.

### 4.4. Dấu hiệu PMTU black hole cần tìm

| Dữ kiện | Vì sao phù hợp PMTU? | Phản chứng/giới hạn |
| --- | --- | --- |
| TCP SYN/SYN-ACK thành công, DATA lớn bị retransmit | TCP handshake gói nhỏ, DATA lớn vượt MTU | Receiver/app delay hoặc congestion vẫn có thể gây retransmission |
| DNS, ping mặc định thành công nhưng HTTPS tải trang lớn treo | Các packet nhỏ có thể đi qua | TLS/application errors độc lập cũng gây treo |
| Same-node tốt, cross-node lỗi khi packet lớn | Cross-node đi qua tunnel/underlay có overhead | CNI policy/node firewall cũng khác |
| Outer ICMP Frag Needed hoặc ICMPv6 PTB xuất hiện | Có tín hiệu path cần giảm kích thước | Phải ghép đúng source/flow, MTU value và hop |
| Trên nguồn không thấy phản hồi PTB, bên underlay có gửi | ICMP return path bị block/lạc đường | Capture source thiếu packet hoặc capture filter sai |
| Chỉ lỗi với một cặp nodes | Underlay path MTU có thể khác | Node placement và policy cũng khác |
| MSS thấp hơn mà thử nghiệm có phép thì request thành công | Gợi ý điều chỉnh segment size có ích | Không xác định được hop lỗi nếu không có capture/counters |

## 5. Bắt đầu bằng topology và bằng chứng Kubernetes, không bắt đầu bằng chỉnh MTU

Trước khi gửi probe, cần xác nhận **đúng cluster, namespace, nguồn, đích, Pod IP và vị trí node**. Một Pod bị recreate có thể đổi IP/node; một Service có thể chọn backend khác trong lần thử kế tiếp.

~~~bash
# Chỉ đọc context hiện tại; không chuyển sang cluster khác:
kubectl config current-context
kubectl version

# Liệt kê source/target Pods và node mà chúng đang chạy:
kubectl -n shop get pods -o wide
kubectl -n shop get pod web-abc -o yaml
kubectl -n shop get pod api-xyz -o yaml

# Xem địa chỉ và Pod CIDRs node được Kubernetes báo:
kubectl get nodes -o wide
kubectl get nodes -o yaml
~~~

**Cảnh báo:** `kubectl get nodes -o yaml` có thể rất dài và chứa nhãn/metadata nội bộ; chỉ trích field cần dùng nếu chia sẻ. `Node.spec.podCIDRs` và `Node.status.addresses` phản ánh control-plane state, **không tự chứng minh CNI route/tunnel thực đã được lập**. Một cluster có nhiều network attachments (Multus) cần xác định interface thực và NetworkAttachmentDefinition theo quyền, không suy chỉ từ `status.podIP`.

### 5.1. Dùng JSONPath để tách Pod IP, node và host IP

~~~bash
# Pod source IP, mọi họ IP nếu có:
kubectl -n shop get pod web-abc \
  -o jsonpath='{.status.podIP}{" "}{.status.podIPs}{"\n"}'

# Pod target IP, nodeName và hostIP:
kubectl -n shop get pod api-xyz \
  -o jsonpath='{.status.podIP}{" "}{.spec.nodeName}{" "}{.status.hostIP}{"\n"}'

# Node Pod CIDRs (có thể vắng hoặc phụ thuộc CNI):
kubectl get node worker-1 -o jsonpath='{.spec.podCIDRs}{"\n"}'
~~~

`worker-1` và các tên Pod là ví dụ. `status.podIPs` trong dual-stack có thể liệt kê **hai IP**; `status.podIP` chỉ một giá trị chính và không đủ để khẳng định host/Pod là single-stack. Một số CNI/cloud không dùng `spec.podCIDR` theo mô hình route đơn giản; trạng thái rỗng không tự là lỗi.

### 5.2. Kiểm Service và endpoint thật đang được chọn

~~~bash
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
kubectl -n shop get pods -l app=orders -o wide --show-labels
~~~

Ghi lại **Service ClusterIPs (IPv4/IPv6), `ipFamilies`, `ipFamilyPolicy`, selector, port/targetPort, EndpointSlice `addressType`, addresses/ports/conditions** và backend node. DNS A/AAAA của Service không chứng minh mọi endpoint tương ứng ready. Khi test cross-node, tốt nhất có một **PodIP đích đã xác minh** và một phép thử qua Service để tách Service dataplane khỏi overlay/CNI.

### 5.3. Tạo ma trận đo A/B trước khi đi sâu

| Từ source Pod | Đích | Họ IP | Điều muốn biết |
| --- | --- | --- | --- |
| Pod A node 1 | Pod B **cùng node 1** | IPv4 | Local datapath không chạm underlay cross-node |
| Pod A node 1 | Pod C **node 2** | IPv4 | Cross-node tunnel/route underlay |
| Pod A node 1 | Pod B **cùng node 1** | IPv6 | Local IPv6 CNI/ND/policy |
| Pod A node 1 | Pod C **node 2** | IPv6 | Cross-node IPv6 underlay/overlay and return path |
| Pod A | Service ClusterIP v4/v6 | Từng họ | DNS/Service selection + backend path |
| Pod A | IP ngoài cluster theo thiết kế | Từng họ | Egress gateway/NAT/VPN/cloud firewall/PMTU |

Không so **A gọi Pod B** với **A gọi Service chọn Pod C** rồi quy khác biệt về MTU: hai phép thử có thể đi qua backend/node và policy khác nhau. Kiểm với **cùng service/host/port và backend** nếu có thể để giảm biến nhiễu.

## 6. Kiểm MTU và route trong Pod namespace

Kubernetes không bảo đảm image container có `ip`, `ping`, `tracepath` hoặc `ss`. Với Pod đã có công cụ và quyền, bắt đầu bằng lệnh **chỉ đọc**:

~~~bash
# Interface và MTU trong namespace của Pod nguồn:
kubectl -n shop exec pod/web-abc -- ip -br link show
kubectl -n shop exec pod/web-abc -- ip -d link show
kubectl -n shop exec pod/web-abc -- ip -br address show

# Route thực tới IP đích, từng họ:
kubectl -n shop exec pod/web-abc -- ip -4 route get 10.244.2.33
kubectl -n shop exec pod/web-abc -- ip -6 route get fd00:10:244:2::33

# Routing tables và IP source selection:
kubectl -n shop exec pod/web-abc -- ip -4 route show
kubectl -n shop exec pod/web-abc -- ip -6 route show
~~~

Kết quả ví dụ:

~~~text
Pod web-abc:
  eth0@if123: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1450
  inet  10.244.1.21/24
  inet6 fd00:10:244:1::21/64

ip -4 route get 10.244.2.33:
  10.244.2.33 via 10.244.1.1 dev eth0 src 10.244.1.21

ip -6 route get fd00:10:244:2::33:
  fd00:10:244:2::33 via fe80::1 dev eth0 src fd00:10:244:1::21
~~~

Đây là **output mô phỏng**, prefix/gateway thực tùy CNI. `mtu 1450` ở `eth0` chỉ chứng minh MTU được cấu hình trên interface ở thời điểm xem; **không chứng minh outer path có PMTU 1500**. `ip route get` trả route/source do kernel dự kiến, **không kiểm TCP listener, tunnel health hoặc return path**.

### 6.1. Nếu `ip` không có trong image

- Không xem `exec: "ip": executable file not found` là lỗi mạng.
- Ưu tiên ứng dụng có health/metrics, `kubectl get/describe`, host/CNI observability do tổ chức hỗ trợ.
- Debug container/`kubectl debug`, `nsenter` hoặc chụp từ node có thể yêu cầu thêm RBAC, chính sách bảo mật và làm thay đổi quan sát; **không tự tạo privileged pod, sửa securityContext hoặc mount host namespaces** khi chưa được phép.
- Khi có pod đa-container, cùng một Pod **chia sẻ network namespace**; vẫn cần xác định process ứng dụng/sidecar nào thực nhận traffic.

### 6.2. So MTU của Pod và node

Trên node Linux được phép quan sát:

~~~bash
# Dùng terminal/node đã được cấp quyền, không chạy từ mọi Pod:
ip -br link show
ip -d link show
ip -4 route get 192.0.2.10
ip -6 route get 2001:db8::20

# Nếu biết đúng interface của datapath, kiểm counters:
ip -s link show dev ens192
~~~

Node có thể có `ens192 mtu 1500` nhưng tunnel `vxlan.calico`/`flannel.1`/`cilium_vxlan` hoặc tunnel device tên khác (chỉ là **ví dụ tên thường gặp, không khẳng định hiện diện**). Xác định CNI mode thật trước khi đọc. Nếu outer route tới node B **đi qua NIC khác/VPN**, MTU của `ens192` có thể hoàn toàn không liên quan.

### 6.3. Một packet có thể bị giới hạn ở nhiều nơi

~~~text
Pod eth0 MTU           1450
CNI tunnel inner MTU   1450 (giả định)
Node A physical MTU    1500
Gateway underlay PMTU  1480 (do đường VPN phụ, giả định)
Node B physical MTU    1500

Outer VXLAN IPv4 overhead 50:
  inner 1450 + 50 = 1500 > PMTU underlay 1480
  inner an toàn theo phép tính cơ sở phải <= 1430
~~~

Ở ví dụ này, chỉ nhìn **hai node NIC đều MTU 1500** sẽ bỏ qua hop VPN/peering chỉ cho **1480**. Với nested tunnel hoặc IPv6 outer, overhead còn khác. Phép tính cung cấp **giới hạn giả thuyết**; phải xem CNI encapsulation/DF/fragmentation, ICMP và packet thực trước khi kết luận gói nào bị drop.

## 7. Thử kích thước packet bằng ping và tracepath: điều kiện và giới hạn

`ping` mặc định dùng packet nhỏ, nên thành công **không xác nhận PMTU lớn**. Khi test có quyền, dùng **kích thước nhỏ tăng dần**, giữ nguyên source/destination/interface/family và đọc kết quả theo IP headers. Đặc biệt, `ping -s` đo **ICMP payload**, không phải kích thước IP datagram.

### 7.1. IPv4 trên Linux: payload + 8 + 20

Trong bài toán **IPv4 không options**, ICMP Echo header 8 B, IPv4 header 20 B. Để kiểm giới hạn local IP MTU 1450:

\[
\mathrm{IPv4\ datagram}=\mathrm{ICMP\ payload}+8+20
\]

\[
1450 = 1422+8+20
\]

~~~bash
# Ví dụ chạy ở host hoặc container có ping của iputils hỗ trợ -M do:
# Đích phải là một IP Pod có quyền kiểm tra và phản hồi ICMP.
ping -4 -c 3 -W 2 -M do -s 1200 10.244.2.33
ping -4 -c 3 -W 2 -M do -s 1400 10.244.2.33
ping -4 -c 3 -W 2 -M do -s 1422 10.244.2.33
~~~

Với `-M do` trên **Linux iputils**, probe yêu cầu đường IPv4 DF/PMTUD phù hợp. Cụ thể support/cờ có thể khác giữa BusyBox, distro và ping version; **không áp cho mọi hệ điều hành**. Không tăng payload đến mức cố tình tạo flood/fragmentation không kiểm soát. `1422` là kích thước tổng **1450** trong ví dụ không IP options, **không tự là giới hạn path toàn tuyến** nếu kernel/CNI/protocol xử lý encapsulation/fragmentation theo cách khác.

Nếu thử `-s 1423` trên interface thật MTU 1450 và DF áp dụng, lỗi kiểu `message too long, mtu=1450` có thể xảy ra **ngay tại nguồn**: đó là **local MTU validation**, chưa chứng minh underlay gói đã đi đến hop nào. Ngược lại, mất echo reply không tự chỉ ra MTU (ICMP policy, CPU, rate limit hoặc destination không trả lời cũng có thể).

### 7.2. IPv6: payload + 8 + 40 (không extension headers)

~~~bash
# IPv6 echo payload kiểm thấp và gần giới hạn, tùy ping implementation.
ping -6 -c 3 -W 2 -s 1200 fd00:10:244:2::33
ping -6 -c 3 -W 2 -s 1402 fd00:10:244:2::33
~~~

Với IPv6 header 40 B và ICMPv6 Echo header 8 B, payload `1402` → IP packet **1450 B** nếu không extension headers. Không phải mọi `ping` IPv6 có cùng option `-M`/DF semantics; nhiều hệ thống để kernel quản lý IPv6 PMTUD. Khi không thấy reply, phải xem **ICMPv6 Packet Too Big**, routing, policy và Echo Reply return path, không kết luận ngay «IPv6 MTU sai».

### 7.3. tracepath giúp gì?

~~~bash
# Nếu image có tracepath và namespace/ACL cho phép:
tracepath -n 10.244.2.33
tracepath -6 -n fd00:10:244:2::33

# Từ node, kiểm PMTU underlay giữa node IPs nếu biết và được phép:
tracepath -n 192.0.2.10
tracepath -6 -n 2001:db8::20
~~~

`tracepath` có thể in `pmtu` theo route/hop khi hệ thống nhận phản hồi phù hợp. **Không có pmtu được báo** chưa chứng minh path cho mọi kích thước; firewall ICMP/UDP, routing/tunnel và permissions có thể giới hạn quan sát. `tracepath` tới **PodIP** không nhất thiết phản ánh outer underlay path; để xác minh encapsulation phải biết node IP/encapsulation route và đo ở chặng underlay đúng.

### 7.4. Chọn cỡ thử theo điều kiện đúng

| Kích thước thử | Dữ kiện có thể rút ra | Không chứng minh |
| --- | --- | --- |
| Echo 56 B thành công | Đích phản hồi ICMP nhỏ trên path đó | TCP/gRPC large packets hoặc PMTU hợp lệ |
| IPv4 DF với payload 1422 B thành công | Datagrams 1450 B có thể qua path theo điều kiện ping | HTTP body 200 KiB luôn thành công |
| Local `Message too long` | Kernel source biết giới hạn local/route MTU thấp hơn request | Router xa đã drop packet |
| ICMP Frag Needed/PTB có MTU | Một hop/tunnel báo phải giảm kích thước | Đây là hop root cause duy nhất không có policy khác |
| Echo timeout với mọi cỡ | ICMP bị lọc/route/host down cũng có thể | MTU chắc chắn sai |
| IPv4 pass, IPv6 fail cùng payload | Khác biệt family/path đáng điều tra | IPv6 nhất thiết thiếu MTU; có thể route/policy/DNS |

**Luôn ghi chính xác:** shell/host namespace, tool version, IP family, source/destination, payload size, DF behavior, kết quả lỗi nguyên văn, timestamp và node placement. Hai phép ping từ hai nơi khác nhau không phải phép so sánh tương đương.

## 8. Packet capture: tìm ICMP PMTU và packet biến mất ở chặng nào

`tcpdump`/Wireshark cho phép đối chiếu **inner IP/TCP/UDP trong Pod** và **outer tunnel packets giữa nodes**. Capture cần điểm bắt phù hợp; một pcap duy nhất trên node thường không đủ để gán drop cho tunnel, firewall hay remote.

### 8.1. Chọn điểm bắt: Pod, tunnel, NIC underlay

| Điểm quan sát | Gói có thể nhìn thấy | Rủi ro khi diễn giải |
| --- | --- | --- |
| **Pod eth0** | IP/TCP/UDP inner theo network namespace của Pod | Không nhìn thấy outer VXLAN/Geneve header của node |
| **Node veth/CNI datapath** | Inner traffic qua host networking, có thể đã qua BPF/NAT | Tên veth thay khi Pod recreate, hook capture có thể không thấy tất cả |
| **Tunnel interface** | Inner/outer tuỳ driver/hook capture | Interface/hình thức khác giữa các CNIs |
| **Node physical egress** | Outer encapsulated packet hướng sang node B | TSO/GSO có thể cho kích thước logic lớn hơn wire |
| **Node physical ingress** | Outer packets từ node A | NIC/GRO/offload/SPAN có thể ảnh hưởng thống kê |
| **Pod đích eth0** | Inner packet sau decapsulation và policy | Không nhìn thấy outer ICMP báo lỗi trên underlay |

Để khoanh vùng một vấn đề cross-node, một chuỗi bằng chứng mạnh là: **Pod A phát DATA → Node A egress outer packet → Node B ingress → Pod B ingress → TCP ACK/response chiều về**, cùng timestamps, tuple trước/sau NAT và capture drop counters. Nếu Node A egress không có packet trong khi Pod A có, xem route/CNI encapsulation ở node A; nếu outer packet có ở A nhưng không tới B, xem underlay path/ACL; nếu B nhận outer nhưng Pod B không thấy inner, xem decapsulation, policy, route và Pod state.

### 8.2. Bộ lọc tập trung vào IPv4/IPv6 PMTU

Trên node Linux được phép bắt gói, ở **interface đã xác minh**:

~~~bash
# IPv4: ICMP Destination Unreachable, type 3 code 4 (Frag Needed).
# BPF syntax ví dụ cho tcpdump/libpcap trên Linux:
sudo tcpdump -ni ens192 -s 160 -c 100 \
  'icmp and icmp[0] = 3 and icmp[1] = 4'

# IPv6: ICMPv6 Packet Too Big là type 2:
sudo tcpdump -ni ens192 -s 160 -c 100 \
  'icmp6 and ip6[40] = 2'

# Tổng quát, bắt ICMP/ICMPv6 nếu cần cả message khác:
sudo tcpdump -ni ens192 -s 160 -c 120 \
  'icmp or icmp6'
~~~

**Cảnh báo quan trọng:** BPF `ip6[40] = 2` chỉ đọc byte ngay sau IPv6 base header và **không đáng tin khi có IPv6 extension headers**; hơn nữa cú pháp filter/offset có thể không hoạt động giống nhau trên mọi link type. Khi cần đầy đủ, capture `icmp6` với snaplen đủ rồi dùng Wireshark/tshark decode `icmpv6.type == 2`. Không dựa vào một filter hẹp để tuyên bố **không có PTB**; có thể filter bỏ qua packet hợp lệ.

Ví dụ trên bắt **chỉ 100–120 packets** để tránh thu vô hạn; không chạy capture trên cluster production không được phép. Khi cần ghép ICMP error với flow, ICMP thường trích một phần **original offending packet**: kiểm inner quoted source/destination/protocol, next-hop MTU và node nào phát ICMP; đừng chỉ đếm tổng ICMP type 3 hoặc type 2 không liên quan.

### 8.3. Bắt outer encapsulation theo CNI xác nhận

~~~bash
# Ví dụ chỉ khi runtime cho biết thực sự dùng VXLAN UDP/4789:
sudo tcpdump -ni ens192 -s 200 -c 100 \
  'udp port 4789'

# Geneve thường dùng UDP/6081 nhưng port/cấu hình có thể thay:
sudo tcpdump -ni ens192 -s 200 -c 100 \
  'udp port 6081'

# Packet tới node B ở một địa chỉ underlay được phép:
sudo tcpdump -ni ens192 -s 200 -c 120 \
  'host 192.0.2.10'
~~~

**Không được suy VXLAN/Geneve chắc dùng port mặc định trong cluster**, và không coi không thấy UDP/4789 là chứng minh không dùng overlay: CNI có thể đi direct routing, IP-in-IP, encrypted transport, cloud offload hoặc port khác. Ghi rõ CNI mode/config và kiểm Node A/Node B IP trước khi đặt capture filter.

### 8.4. Wireshark: quan sát các trường nào?

| Tầng | Trường/hiện tượng | Diễn giải |
| --- | --- | --- |
| **Inner IPv4** | `ip.len`, `ip.flags.df`, `ip.frag_offset` | Kích thước packet, DF/fragmentation nếu có |
| **Outer IPv4** | IPv4 total length + DF/fragment flags | Đối chiếu inner + tunnel overhead, PMTU underlay |
| **Outer IPv6** | IPv6 payload length, next header/extension chain | Router không fragment; kiểm PTB, source fragmentation nếu có |
| **ICMPv4** | `icmp.type==3 && icmp.code==4` | Fragmentation Needed theo semantics IPv4 |
| **ICMPv6** | `icmpv6.type==2` | Packet Too Big, thường kèm MTU |
| **TCP** | SYN MSS option, Seq/Ack, retransmission, zero-window | Mức segment được dùng và phản hồi chiều về |
| **UDP/QUIC** | UDP datagram size và retransmission ở transport/app | Không dùng TCP MSS để giải thích QUIC |
| **VXLAN/Geneve** | UDP encapsulation, inner/outer headers, options | Tính overhead đúng với gói quan sát |

Tên trường Wireshark/tshark có thể khác theo version/protocol dissection. Nếu packet encrypted bằng WireGuard/IPsec, nội dung inner có thể **không giải được từ outer pcap**; cần điểm capture ở trước mã hóa/sau giải mã được phép. TLS payload mã hóa cũng không cho thấy HTTP body/status từ pcap nếu không có log/giải mã hợp lệ.

### 8.5. Tránh sai kết luận do offload và thiếu capture

- **TSO/GSO** có thể khiến capture ở host egress ghi TCP segment logic > MTU; NIC mới chia thành wire frames. Không kết luận node đã phát một Ethernet frame 64 KiB trên đường 1500 chỉ vì `frame.len` của host pcap như vậy.
- **GRO/LRO** có thể gộp segments ở host ingress; packet count khác capture trên switch tap.
- **Checksum offload** có thể tạo cảnh báo «TCP checksum incorrect» tại host capture trước khi NIC tính checksum.
- **Capture drops, snaplen thấp, BPF chỉ một chiều** có thể khiến một ICMP error hoặc fragment vắng mặt trong pcap. Dùng counters của tool và đánh dấu giới hạn.
- **Hai node clock skew** khiến raw timestamps không trực tiếp dùng đo một chiều. Dùng đồng bộ clock hoặc packet anchors; báo uncertainty.

## 9. Kiểm tra dual-stack: node và Pod có cả hai họ IP thật không?

**Dual-stack** trong Kubernetes là khả năng làm việc với IPv4 và IPv6 theo cluster/CNI/network configuration. Không phải cứ trong manifest có một field IPv6 hoặc DNS trả AAAA thì **mọi node, Pod và service đều vận hành trên IPv6**. Có thể cluster dual-stack nhưng một Pod/Service thực dùng single-stack theo policy; hoặc Pod có hai IP nhưng đường IPv6 cross-node chưa route/PMTU đúng.

### 9.1. Bốn lớp cần đối chiếu

| Lớp | Dữ liệu nên đọc | Cạm bẫy |
| --- | --- | --- |
| **Node** | `status.addresses` (InternalIP/ExternalIP nếu có), `spec.podCIDRs`, routes và physical/tunnel interfaces | Node có IPv6 management IP chưa bảo đảm CNI đã cấp IPv6 Pod CIDR |
| **Pod** | `status.podIPs`, `ip -4/-6 addr`, route/source address theo family | Pod có IPv6 link-local chưa có routable IPv6 Pod address |
| **Service** | `spec.ipFamilies`, `ipFamilyPolicy`, `clusterIPs`, `ports[]` | ClusterIP dual-stack không nói backend endpoints v6 ready |
| **EndpointSlice** | `addressType`, `ports[]`, `endpoints[].addresses/conditions` | IPv4 và IPv6 là các slices khác nhau; phải đọc đủ |
| **Client resolver** | DNS A/AAAA, `/etc/resolv.conf`, application address selection | Có AAAA không nghĩa application thực chọn IPv6 hoặc connect được |
| **Underlay/CNI** | Node-to-node IPv4/IPv6 underlay, tunnel family, egress policies, MTU | IPv6 Pod traffic có thể được chở trong IPv4 tunnel và ngược lại, tùy implementation |

### 9.2. Đọc Node và Pod addresses

~~~bash
# Đọc các trường Kubernetes object:
kubectl get nodes -o wide
kubectl get node worker-1 \
  -o jsonpath='{.status.addresses}{"\n"}{.spec.podCIDRs}{"\n"}'

kubectl -n shop get pod web-abc \
  -o jsonpath='{.status.podIPs}{"\n"}'
kubectl -n shop get pod api-xyz \
  -o jsonpath='{.status.podIPs}{"\n"}'

# Nếu Pod image có iproute2:
kubectl -n shop exec pod/web-abc -- ip -4 addr show
kubectl -n shop exec pod/web-abc -- ip -6 addr show
kubectl -n shop exec pod/web-abc -- ip -4 route show
kubectl -n shop exec pod/web-abc -- ip -6 route show
~~~

Kết quả minh họa của một Pod dual-stack:

~~~text
Pod status.podIPs:
  10.244.1.21
  fd00:10:244:1::21

eth0:
  inet  10.244.1.21/24
  inet6 fd00:10:244:1::21/64 scope global
  inet6 fe80::1234/64 scope link

ip -4 route get 10.244.2.33:
  ... dev eth0 src 10.244.1.21

ip -6 route get fd00:10:244:2::33:
  ... dev eth0 src fd00:10:244:1::21
~~~

IPv6 `fe80::/10` link-local **không phải routable Pod IPv6 across nodes** theo đường thông thường; khi dùng địa chỉ link-local còn cần interface zone. IPv6 ULA `fd00::/8` có thể hoạt động trong cluster/private network nhưng không tự route ra Internet; ghi tách **IPv6 internal reachability** với **IPv6 Internet egress**.

### 9.3. IPv4 và IPv6 trong cùng Pod không có cùng MTU path

Một Pod có `eth0 mtu 1450` cho cả IPv4/IPv6 không đảm bảo outer packets có cùng overhead/PMTU. Những cấu hình có thể:

- **Inner IPv4 → outer IPv4 VXLAN**: overhead mẫu 50 B.
- **Inner IPv6 → outer IPv4 VXLAN**: outer header vẫn 20 B, nên overhead base vẫn 50 B (dù inner header TCP/ICMPv6 khác).
- **Inner IPv4 → outer IPv6 VXLAN**: overhead mẫu 70 B.
- **Inner IPv6 → outer IPv6 Geneve**: ít nhất phải tính outer IPv6/UDP/Geneve/inner Ethernet, cộng Geneve options.
- **IPv6 direct routing không tunnel**: có thể không mang VXLAN overhead nhưng vẫn phụ thuộc underlay path MTU và ICMPv6 PTB.

**Tuyệt đối không suy từ IPv6 inner address rằng overlay outer cũng là IPv6.** Dùng route/node IP/tunnel packet capture để xác minh outer family. Chẩn đoán PMTU cần cả **IP family của traffic ứng dụng** và **IP family của transport underlay**.

## 10. Service dual-stack, DNS A/AAAA và EndpointSlice

Một Service có thể có IP family policy như `SingleStack`, `PreferDualStack`, `RequireDualStack` tùy cấu hình/khả năng cluster. Kubernetes sẽ cấp các Service IP tương ứng khi cluster/network đáp ứng yêu cầu. **Không sửa `ipFamilyPolicy` để «bật IPv6» nếu CNI, cluster service CIDR và node routing chưa hỗ trợ**.

### 10.1. YAML Service dual-stack minh họa

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  ipFamilyPolicy: RequireDualStack
  ipFamilies:
    - IPv4
    - IPv6
  clusterIPs:
    - 10.96.40.15
    - fd00:10:96::40
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Đây là **cấu trúc giả định**, không phải manifest sẽ hợp lệ nguyên xi trên mọi cluster: IP phải thuộc Service CIDRs đã cấu hình, policy phải được hỗ trợ, cách cấp `clusterIPs` và quyền update có giới hạn. **Không apply manifest này trong cluster thật**. Điểm học thuật là Service có thể có **hai địa chỉ VIP** cho IPv4 và IPv6, nhưng có VIP không chứng minh endpoint backend tương ứng hoạt động.

### 10.2. Đọc Service family và endpoints theo family

~~~bash
kubectl -n shop get svc orders -o wide
kubectl -n shop get svc orders -o jsonpath='{.spec.ipFamilyPolicy}{"\n"}'
kubectl -n shop get svc orders -o jsonpath='{.spec.ipFamilies}{"\n"}'
kubectl -n shop get svc orders -o jsonpath='{.spec.clusterIPs}{"\n"}'

# Danh sách tất cả EndpointSlices cùng Service label:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

Ví dụ cấu trúc đối chiếu:

~~~text
Service:
  IPv4 ClusterIP: 10.96.40.15
  IPv6 ClusterIP: fd00:10:96::40

EndpointSlice addressType=IPv4:
  10.244.1.21:8080 ready=true
  10.244.2.33:8080 ready=true

EndpointSlice addressType=IPv6:
  fd00:10:244:1::21:8080 ready=true
  fd00:10:244:2::33:8080 ready=false
~~~

Trong ví dụ trên, đừng lấy **2 IPv4 ready** rồi kết luận IPv6 có 2 backend ready. Phải kiểm **`addressType`** và `conditions.ready/serving/terminating` của từng endpoint. `targetPort` có thể là named port; `EndpointSlice.ports[].port` mới là backend port đã resolve tương ứng cho nhóm endpoint.

### 10.3. DNS A/AAAA của Service và client address selection

~~~bash
# Nếu client Pod có getent:
kubectl -n shop exec pod/web-abc -- \
  getent ahosts orders.shop.svc.cluster.local

# Nếu có dig:
kubectl -n shop exec pod/web-abc -- \
  dig +time=2 +tries=1 A orders.shop.svc.cluster.local
kubectl -n shop exec pod/web-abc -- \
  dig +time=2 +tries=1 AAAA orders.shop.svc.cluster.local

# Nếu có curl, ép một họ cho phép thử A/B độc lập:
kubectl -n shop exec pod/web-abc -- \
  curl -4 -v --connect-timeout 3 --max-time 10 http://orders.shop.svc:80/health
kubectl -n shop exec pod/web-abc -- \
  curl -6 -v --connect-timeout 3 --max-time 10 http://orders.shop.svc:80/health
~~~

Các lệnh đòi image có binary; `getent ahosts` có thể dùng resolver behavior riêng theo libc, không phải thay thế hoàn hảo cho DNS A/AAAA query. Đối với client dual-stack, thư viện có thể ưu tiên IPv6, IPv4 hoặc thử song song theo cơ chế kiểu Happy Eyeballs. **Cần xác minh IP family socket thực đang dùng** bằng client trace, socket/pcap, không chỉ nhìn DNS record và đoán.

### 10.4. IPv4 OK, IPv6 failed: phải phân biệt bốn nguyên nhân

1. **Không có IPv6 Service address/AAAA**: Service single-stack hoặc cluster/DNS config không cấp v6 như kỳ vọng.
2. **Service có IPv6 VIP nhưng không có ready IPv6 endpoint**: Pod/CNI chưa cấp IPv6, endpoints NotReady, selector/port mapping sai.
3. **IPv6 endpoint ready nhưng route/policy không thông**: IPv6 Pod route/ND, NetworkPolicy/CNI, service proxy/eBPF, host firewall và return path.
4. **IPv6 kết nối nhỏ OK, lớn timeout**: kiểm **IPv6 PMTUD/ICMPv6 PTB**, overlay outer family/overhead, tunnel MTU và packet captures.

Không restart CoreDNS khi DNS AAAA trả đúng VIP mà TCPv6 không tới Pod; không tăng HTTP timeout khi chỉ đường IPv6 gặp PTB black hole.

## 11. NetworkPolicy, CNI, node firewall và ICMP PMTU

Một EndpointSlice có địa chỉ IPv6 Ready và một Node có route hợp lệ **không đủ để packet được phép đi qua**. Trong Kubernetes, packet có thể chịu nhiều lớp policy: NetworkPolicy của nguồn/đích, CNI-specific policy, host firewall, cloud security group/network ACL, tunnel port ACL, egress gateway và các rule trong service mesh.

### 11.1. Đọc chính sách, không vô hiệu hóa ngay

~~~bash
# Chỉ đọc policies của namespace liên quan:
kubectl -n shop get networkpolicies
kubectl -n shop get networkpolicies -o yaml

# Kiểm labels và node placement vì selectors có thể áp dụng khác nhau:
kubectl -n shop get pods -o wide --show-labels
kubectl get namespace shop --show-labels

# Service và EndpointSlice đã chọn đúng backend/family chưa:
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

**NetworkPolicy chuẩn** trong API Kubernetes chủ yếu mô tả quy tắc L3/L4 dựa trên Pod/namespace/IPBlock và protocols TCP/UDP/SCTP. Việc kiểm soát **ICMP/ICMPv6, host traffic, underlay tunnel và NAT before/after policy** có thể phụ thuộc vào CNI và policy extensions. Không suy rằng một policy chỉ khai báo `allow TCP/443` tự giải thích mọi hành vi IPv6 PTB, cũng không gọi «không có NetworkPolicy» là «không có firewall».

### 11.2. ICMP cần được xử lý đúng chiều

**IPv4**:

- Khi packet có DF vượt PMTU, một router/tunnel node có thể gửi ICMP **Destination Unreachable, type 3 code 4**.
- Feedback có thể đi ngược về **node encapsulator** thay vì được nhìn thấy trực tiếp trong Pod, tùy tunnel implementation.
- Nếu ICMP bị bỏ trên return path, nguồn không cập nhật path MTU kịp; TCP có thể retransmit cùng kích thước quá lớn.

**IPv6**:

- ICMPv6 **Packet Too Big type 2** là thành phần cốt lõi của PMTUD.
- ICMPv6 Neighbor Solicitation/Advertisement và Router Advertisement cũng có thể quan trọng tùy datapath; không chặn ICMPv6 tổng quát vì coi toàn bộ là ping.
- Router trung gian IPv6 không fragment; tunnel endpoint/host phải xử lý inner/outer packet size thích hợp.

**Không khuyến nghị mở «allow all ICMP» như biện pháp sửa mặc định.** Nếu xác nhận một rule làm drop PTB cần thiết, đề xuất rule hẹp đúng type/source/destination/zone theo thiết kế bảo mật; kiểm log/counter và test lại. Không đưa ra cú pháp thay đổi firewall vì bài tập này chỉ yêu cầu chẩn đoán.

### 11.3. Service VIP/NAT có thể thay đường đi

Khi client kết nối `orders:80`, dataplane có thể chuyển Service VIP tới PodIP, thêm NAT, session affinity và traffic policy. Với backend khác node, đường có thể qua overlay; với backend cùng node, packet có thể đi theo local path và không có outer tunnel.

Nếu request **qua Service lúc tốt lúc lỗi**, còn gọi PodIP cố định ổn, phải kiểm:

1. Service chọn backend nào tại thời điểm lỗi, đặc biệt khi selector quá rộng hoặc EndpointSlice mixed readiness.
2. Backend trên node nào, có trùng node client không.
3. `internalTrafficPolicy: Local`, session affinity, topology distribution nếu được hỗ trợ.
4. Lỗi có đúng chỉ khi **cross-node**, **IPv6** hoặc **payload lớn** không.
5. CNI proxy/conntrack/network policy khác giữa Service path và direct Pod path.

**Đừng kết luận kube-proxy/eBPF hỏng chỉ vì direct PodIP thành công mà Service VIP thất bại.** Hai phép thử có thể không chọn cùng backend, family, source IP và policy path.

### 11.4. Lưu ý loại traffic khác TCP

| Traffic | Vấn đề MTU có thể gặp | Phép đo |
| --- | --- | --- |
| **TCP/HTTPS/gRPC** | SYN nhỏ đi được, DATA lớn retransmit; MSS/PMTU bất hợp lý | SYN MSS, Seq/Ack, ICMP/PTB, TLS/app logs |
| **UDP telemetry** | Datagrams lớn bị drop, không có TCP MSS điều chỉnh | UDP length, datagram IDs (nếu ứng dụng có), receiver logs |
| **QUIC/HTTP3** | UDP PMTU/fragmentation/transport probes và server/client retry | QUIC endpoint logs, UDP pcap, ICMP/PTB |
| **DNS UDP** | EDNS0 response lớn vượt UDP/path/fragment policy, fallback TCP tùy resolver | Query/response, `TC` bit, TCP fallback, capture |
| **ICMP Echo** | Echo request/reply bị policy/rate limit, payload size tests | Kích thước/datagram/ICMP type, node capture |
| **IPv6 Neighbor Discovery** | NS/NA không đi đúng link hoặc bị policy sai | ICMPv6 NS/NA, neighbor state, L2/CNI logs |

Một phép `ping` thành công không chứng minh UDP/gRPC tốt; một phép `curl -4` thành công không chứng minh `curl -6` tốt. **Mỗi test phải ghi rõ giao thức và IP family thực.**

## 12. Phân biệt lỗi MTU, routing, DNS và ứng dụng bằng triệu chứng

### 12.1. Bảng «triệu chứng → phép đo kế»

| Triệu chứng | Các giả thuyết ưu tiên | Bằng chứng bổ sung cần |
| --- | --- | --- |
| **Mọi kích thước, cả cùng node và khác node đều fail** | Service selector/port, listener, policy, DNS hoặc Pod down | Service/EndpointSlice, readiness, Pod listener, DNS |
| **Cùng node OK, khác node fail cả gói nhỏ** | CNI tunnel peer/route, underlay ACL, node firewall, NetworkPolicy | Node route, outer packets, CNI logs, cross-node ping nhỏ |
| **Cùng node OK, khác node chỉ fail gói lớn** | Overlay MTU/PMTUD, underlay bottleneck, ICMP feedback | MTU budget, DF probes, outer capture, ICMP Frag Needed/PTB |
| **IPv4 OK, IPv6 fail cả gói nhỏ** | Missing v6 routes/IPAM, Service v6 endpoints, policy/ND, app bind | Pod v6 IP/route, Service v6 VIP, EndpointSlice v6, TCPv6 SYN |
| **IPv4/IPv6 nhỏ OK, IPv6 lớn fail** | IPv6 PMTU/ICMPv6 PTB, outer family/overhead | IPv6 size probes, PTB, tunnel egress, TCPv6 segments |
| **DNS có A, không có AAAA** | Service single-stack, DNS resolver/client lookup, cluster config | `ipFamilies/clusterIPs`, A/AAAA, Pod v6 support |
| **DNS có AAAA, TCPv6 timeout** | IPv6 Service proxy, endpoint readiness, CNI v6/return path | Service v6 VIP→Pod v6, captures, policies |
| **TCP OK, HTTP 503** | Proxy/backend/app readiness/dependency | Request ID, upstream/service logs, EndpointSlice conditions |
| **TLS chứng chỉ sai tên, TCP OK** | SNI/SAN/CA/hostname của endpoint | TLS logs/certificate, đúng FQDN |
| **Timeout sau khi thay node/rollout** | Node placement, endpoint change, MTU mismatch, network policy | Pod UID/node, EndpointSlices/history, CNI path |

### 12.2. Các cặp phép thử giúp loại trừ nhanh

**Thử 1: Cùng source Pod và cùng target Pod, tăng kích thước**

Nếu ping nhỏ đi, kích thước gần giới hạn không đi, **PMTU là giả thuyết đáng kiểm**. Nhưng ping chỉ dùng ICMP, cần thêm TCP packet/ACK và ICMP feedback để xác định loại protocol bị ảnh hưởng.

**Thử 2: Cùng source Pod, một target Pod local và một target Pod remote**

Nếu remote fail mà local pass, xác định **cross-node path** khác local. Hạn chế: targets khác nhau có thể có app/policy khác. Tốt nhất chọn cùng deployment/port/protocol, đọc readiness và route; không gọi đây là bằng chứng tuyệt đối CNI lỗi.

**Thử 3: Cùng Pod/service, ép IPv4 và IPv6**

`curl -4` và `curl -6` chỉ đáng so khi cả hai cùng FQDN, port, TLS hostname, endpoint availability và backend behavior tương ứng. Nếu IPv6 fails, bắt v6 SYN/PTB và xem Service/EndpointSlice v6; không thay DNS A record vì IPv6 path hỏng.

**Thử 4: Service VIP so với PodIP trực tiếp**

Nếu direct PodIP đi được còn Service VIP fail, kiểm service proxy/selection/family. Tuy nhiên direct PodIP có thể bypass policy/NAT và chọn endpoint khác; phải ghi rõ chặng và không đánh đồng hai path.

**Thử 5: TCP small request so với large HTTP response**

Giữ cùng endpoint/HTTP route (nếu có). Khi small thành công, large fail sau một mốc byte nhất định, tìm retransmission/MSS, dropped outer packets hoặc PTB. Nếu server chậm tạo response vì CPU/db, MTU có thể hoàn toàn bình thường; request logs và TCP ACK quyết định.

### 12.3. Sai lầm «đổi MTU xuống 1400 là xong»

Giảm MTU thử trong lab có thể làm một đường hoạt động, nhưng đó chỉ là **bằng chứng mối liên hệ với packet size**. Không biết underlay hop thực mà áp `1400` toàn cluster có thể:

- Che **ICMP/PMTU bị drop** nhưng giữ sai policy gốc.
- Giảm hiệu năng/packet rate vì số segments tăng.
- Không chữa đường có thêm overhead WireGuard/IPsec/nested tunnel.
- Chỉ tác động TCP/IPv4, trong khi UDP/IPv6 vẫn bị lỗi.
- Gây tác động bất ngờ cho Pods đã chạy, CNI dataplane hoặc Cloud networking.

Quyết định MTU cần dựa trên **outer path MTU, encapsulation overhead, IPv6 minimum MTU, CNI support và policy rollout/rollback**. Bài này không yêu cầu thay bất kỳ giá trị MTU nào.

## 13. Quy trình 12 bước điều tra có thể lặp lại

1. **Định nghĩa lỗi:** ứng dụng nào, source/destination/FQDN/port, HTTP/gRPC status, thời điểm, tần suất, kích thước request/response, pod nào gặp.
2. **Khóa cluster context và đối tượng:** `kubectl config current-context`, namespace, Pod names + UIDs, node placement, version/rollout; tránh nhầm staging/prod hoặc Pod vừa recreate.
3. **Vẽ topology:** Pod→Service/PodIP→CNI overlay/direct→node underlay→Pod đích, IPv4/IPv6 inner và outer, NAT/ingress/service mesh nếu có.
4. **Chốt cấu hình MTU:** Pod `ip link`, node physical/tunnel interface, underlay route, known PMTU, CNI encapsulation/encryption overhead.
5. **Lấy Service/dual-stack state:** `ipFamilies/clusterIPs/selector/ports`, tất cả EndpointSlices `addressType/ports/conditions`, PodIPs, Pod readiness.
6. **Đọc route/source theo từng family:** `ip -4/-6 route get` từ đúng Pod/netns tới PodIP và node IP liên quan; kiểm policy/IPv6 ND nếu cần.
7. **Lập ma trận phép thử:** local vs remote Pod, direct vs Service VIP, small vs larger probes, IPv4 vs IPv6; ghi rõ các biến khác nhau.
8. **Đo PMTU read-only:** ICMP Echo kích thước với giới hạn, `tracepath` nếu hỗ trợ, không tạo tải lớn hoặc thay system MTU.
9. **Capture đúng chặng:** inner Pod/host interface, outer underlay A/B, ICMPv4 type 3 code 4 hoặc ICMPv6 type 2, TCP MSS/Seq/Ack và dropped capture counters.
10. **Đối chiếu policy/dataplane:** CNI mode, NetworkPolicy, node firewall/security group, tunnel ports, service proxy/eBPF/conntrack, TCP/UDP/QUIC handling.
11. **Kiểm phản chứng:** ứng dụng có thật sự listen/đáp ứng, CPU/GC/db latency, TLS error/hostname, DNS address selection, packet capture thiếu hoặc clock lệch.
12. **Báo cáo và kiểm chứng:** chỉ thay cấu hình khi có owner/phê duyệt, mục tiêu/rollback; đo lại **từng family, node path, packet size, p95/p99 và error rate** dưới tải tương đương.

### Các field nên lưu để không trộn dữ kiện

| Nhóm | Field cần lưu |
| --- | --- |
| **Scope** | Cluster context, namespace, source/target Pod UID, node, timestamp + timezone |
| **Datapath** | CNI/driver/mode, outer transport family, node underlay IP, Pod interface name/MTU |
| **L3** | Pod v4/v6 IP, Service ClusterIPs, route lookup `dev/src/via`, underlay PMTU |
| **L4** | TCP MSS, Seq/Ack/retransmit, UDP length, ICMPv4/v6 type/code, PTB MTU |
| **Kubernetes** | Service ports, ipFamilies, EndpointSlice family/ports/ready, NetworkPolicy, trafficPolicy |
| **L7** | DNS A/AAAA, TLS/SNI/cert, HTTP TTFB/status, gRPC code/deadline, request ID |
| **Evidence limits** | RBAC, missing tools, capture filter/drop, offload, clock skew, proxy layer |

**Nếu thiếu một chặng, không bịa số liệu.** Ví dụ có `ip link mtu 1450` ở Pod và thấy TLS timeout không đủ để tuyên bố «underlay không cho 1500»; cần chứng minh đường thực và điều xảy ra với packet vượt ngưỡng.

## 14. Mười ca chẩn đoán MTU overlay và dual-stack

### Ca A — VXLAN có Pod MTU 1450 nhưng underlay PMTU thực chỉ 1480

**Triệu chứng giả định:** Hai Pods trên node khác nhau gọi HTTPS/TCP gói nhỏ được, upload lớn timeout. CNI dùng VXLAN outer IPv4 và Pod `eth0 mtu 1450`. Hai physical NIC ghi `mtu 1500`.

~~~text
Node A physical NIC MTU:          1500
Node B physical NIC MTU:          1500
Actual underlay path MTU A→B:     1480 (một hop VPN/peering)
VXLAN IPv4 overhead (base):         50
Pod inner MTU hiện tại:           1450

Inner 1450 + outer overhead 50 = 1500 > 1480
Upper bound theo phép tính cơ sở = 1480 - 50 = 1430
~~~

**Giả thuyết:** tunnel packet ở kích thước tối đa không đi qua một chặng underlay có PMTU nhỏ hơn NIC. **Kiểm chứng:** xác nhận outer encapsulation thật, tracepath/ICMPv4 Frag Needed đúng node flow, capture Node A egress và hop nhận khi packet lớn bị mất; kiểm DF và khả năng CNI xử lý tunnel PMTU. Không kết luận từ số học một mình, vì một implementation có thể xử lý outer fragmentation/MSS theo cách riêng.

**Không nên làm:** đổi Pod MTU của cả cluster xuống 1430 chỉ vì một phép tính từ tuyến chưa xác minh; kiểm ownership underlay/overlay, cấu hình mã hóa/nested tunnels và rollout impact trước.

### Ca B — ICMPv4 Fragmentation Needed bị firewall chặn chiều về

**Triệu chứng:** TCP SYN/SYN-ACK hoàn tất, request nhỏ tốt, TCP DATA lớn retransmit lặp lại với kích thước tương tự; node egress nhìn thấy outer packet lớn.

**Bằng chứng nhiều điểm:** Một router underlay ghi nhận drop/ICMP type 3 code 4 với next-hop MTU 1460, nhưng capture tại node encapsulator không thấy ICMP error tương ứng. Firewall counter/ACL ở chiều ICMP return tăng đúng thời điểm.

**Khoanh vùng:** PMTUD feedback có dấu hiệu **không quay về đúng nguồn xử lý outer packet**. Không đủ căn cứ chỉ vì «node không bắt được» nếu capture filter/snaplen/dropped packets chưa được kiểm. Khi có chứng cứ firewall đã chặn, đề xuất rule hẹp và kiểm lại TCP segmentation theo phê duyệt, không tắt toàn bộ firewall.

### Ca C — IPv6 Packet Too Big bị lọc, IPv4 bình thường

**Triệu chứng:** `curl -4` tới Service thành công với payload lớn; `curl -6` thiết lập TCP được nhưng tải nội dung lớn treo. Pod và Service có IPv6, EndpointSlice IPv6 Ready.

**Bằng chứng:** Outer IPv6 packet gặp MTU hạn chế trên một hop; capture ở node/router thấy **ICMPv6 type 2 Packet Too Big** phát ra, còn client/node nguồn không nhận được. Một policy hoặc route return chặn PTB, theo log/counters.

**Kết luận có giới hạn:** Đây là ứng viên **IPv6 PMTU black hole**. Kiểm node underlay route, IPv6 PTB flow/quoted packet, policy và cả source/destination IPv6, rồi đo lại kích thước và HTTP/TLS. Không thay DNS AAAA hoặc tắt IPv6 chỉ vì một đường chưa xử lý PTB đúng.

### Ca D — IPv6 link-local có nhưng Pod không có IPv6 routable address

**Triệu chứng:** Mọi Pod đều có `fe80::.../64` khi chạy `ip -6 addr`; một kỹ sư cho rằng dual-stack đã được bật. `kubectl get pod -o jsonpath='{.status.podIPs}'` chỉ có IPv4; Service `ipFamilies` cũng chỉ có IPv4.

**Giải thích:** IPv6 link-local không chứng minh cluster CNI cấp **IPv6 Pod address có thể route giữa nodes**. Phải đọc `status.podIPs`, CNI IPAM/Pod IPv6 routes, node Pod CIDR/family và Service `ipFamilies/clusterIPs`.

**Hành động phù hợp:** Xác minh yêu cầu kiến trúc có đòi dual-stack không, phạm vi cluster/service và khả năng CNI/cloud. Không tự gắn IPv6 Pod IP hoặc sửa Service `RequireDualStack` khi toàn cluster chưa hỗ trợ.

### Ca E — Dual-stack Service có IPv6 ClusterIP nhưng không có Ready IPv6 endpoint

**Triệu chứng:** DNS trả cả A và AAAA. IPv4 client tốt; IPv6 client timeout. Service YAML có hai ClusterIPs; Pod API phiên bản mới Ready trên IPv4 nhưng IPv6 EndpointSlice chỉ chứa endpoint `ready=false`.

**Giải thích:** IPv6 VIP tồn tại **không tạo backend eligible**. Điều tra Pod `podIPs`, IPv6 interface/route, EndpointSlice `addressType/conditions`, named targetPort và readiness; nếu IPv6 listener khác IPv4, kiểm socket bind. Không đổ lỗi CoreDNS khi AAAA đã trả đúng Service VIP.

**Kiểm sau khắc phục:** đủ IPv6 backend ready theo thiết kế và TCPv6/HTTP chạy từ đúng client, cùng phép kiểm IPv4 để tránh regression.

### Ca F — Same-node OK, cross-node IPv6 fail từ packet nhỏ

**Triệu chứng:** Pod A và B cùng node kết nối IPv6 ổn. Khi B chuyển sang worker-2, cả IPv6 ping nhỏ và TCPv6 đều thất bại, trong khi IPv4 cross-node vẫn hoạt động.

**Giả thuyết ưu tiên:** **IPv6 CNI routing/underlay/tunnel/NetworkPolicy/ND** bị thiếu hoặc sai trên một node-pair; không khẳng định PMTU khi **packet nhỏ cũng fail**. Kiểm IPv6 route get cả hai chiều, node underlay IPv6 reachability hoặc outer IPv4 tunnel nếu dùng, EndpointSlices/Pod IP/NodeName mới và packet ở tunnel endpoints.

**Phản chứng:** nếu Node A không có IPv6 Pod route đúng sau reschedule, lỗi có thể nằm ở control/dataplane route propagation; nếu outer packets tới Node B nhưng inner không ra Pod, xem decapsulation/policy.

### Ca G — Cross-node UDP telemetry lớn lỗi, TCP HTTP tốt

**Triệu chứng:** HTTP/TCP qua Service bình thường, nhưng UDP telemetry datagram cỡ 1450 B thường không tới remote Pod. Một thay đổi trước đó đã đặt MSS clamp cho TCP tunnel.

**Giải thích:** **MSS clamp chỉ tác động TCP**, không giới hạn kích thước mọi UDP datagram. UDP có thể bị drop/fragment và phụ thuộc PMTUD/DPLPMTUD hay application segmentation. Đo UDP length trong sender/receiver captures, ICMPv4 Frag Needed/IPv6 PTB, CNI outer size và application datagram framing; không dùng HTTP thành công để loại trừ UDP MTU.

### Ca H — DNS trả AAAA đúng nhưng client chọn IPv6 không có return path

**Triệu chứng:** `dig AAAA orders.shop.svc` trả IPv6 VIP hợp lệ; `curl -4` nhanh, `curl -6` timeout ngay cả với request nhỏ. EndpointSlice v6 Ready; SYN đến backend Pod, SYN-ACK từ server phát nhưng client không nhận.

**Giải thích:** Chặng **reverse IPv6 routing/policy/conntrack** có dấu hiệu trục trặc; PMTU không phải giả thuyết đầu tiên vì SYN nhỏ đã tới, reply không quay lại. Kiểm route từ Pod/server node về source v6, NetworkPolicy egress/ingress, node firewall, symmetric/asymmetric paths và packet capture hai chiều.

### Ca I — Lỗi sau rollout chỉ ở Pod trên node mới

**Triệu chứng:** Deploy đẩy Pod API sang worker-4; một số requests HTTPS lớn qua Service bị timeout, nhưng khi Service chọn Pod trên worker-1/2 thì tốt. `kubectl get svc` không đổi, DNS ổn.

**Bằng chứng:** EndpointSlice mới có PodIP trên worker-4; traffic từ client khác node đi qua VPN/underlay path có PMTU thấp hơn, hoặc policy/tunnel health khác. Captures/logs cho biết backend lỗi tương ứng worker-4.

**Khoanh vùng:** So CNI mode, MTU, physical egress, route/node path, Node conditions và EndpointSlice backend selection. Không restart CoreDNS, không thay Service port khi vấn đề correlates với **node placement**.

### Ca J — HTTP/gRPC timeout do ứng dụng chậm, không phải MTU

**Triệu chứng:** Client báo HTTP p99 cao với response lớn. Ping gói lớn (trên path được phép) thành công, TCP captures không có retransmission bất thường, server nhận đủ request và trả ACK; app trace cho thấy handler chờ database 2 giây.

**Diễn giải:** Dữ kiện hướng về **application/backend processing** hơn MTU; HTTP body lớn có thể chỉ khiến phần việc nhiều hơn. Không đủ bằng chứng để đổi MSS/MTU. Tiếp tục kiểm worker threads, DB dependency, GC, TLS CPU, HTTP2 flow control hoặc gRPC deadline theo trace.

### Bảng tách nhanh

| Ca | Dấu hiệu mấu chốt | Nghi vấn ưu tiên |
| --- | --- | --- |
| A | Inner 1450 + 50 > underlay PMTU 1480 | Overlay MTU budget |
| B | Outer ICMPv4 Frag Needed không trở về node | IPv4 PMTUD feedback |
| C | IPv4 OK, IPv6 large fail + PTB bị chặn | IPv6 PMTUD |
| D | Chỉ có fe80:: nhưng Pod `podIPs` chỉ IPv4 | Chưa cấp Pod v6 |
| E | IPv6 VIP có, slice v6 NotReady | Không có backend IPv6 eligible |
| F | IPv6 cross-node **small** fail | IPv6 route/CNI/policy, chưa đủ bằng chứng MTU |
| G | TCP OK nhờ MSS, UDP lớn fail | UDP datagram/PMTU |
| H | IPv6 SYN tới, SYN-ACK không về | Return path/policy |
| I | Chỉ fail khi backend ở một node | Node/path-specific MTU hoặc CNI |
| J | TCP đủ ACK, app handler chờ DB | Ứng dụng, không phải MTU |

## 15. Cây quyết định MTU overlay và dual-stack

~~~mermaid
flowchart TD
    A["Pod/Service timeout hoặc request lớn treo"] --> B["Xác nhận cluster, source/target Pods và node"]
    B --> C["Kiểm DNS, Service family/EndpointSlice, PodIP/route"]
    C --> D{"Lỗi chỉ IPv4 hay IPv6?"}
    D -- "Chỉ IPv6" --> E["Pod v6 IP, v6 VIP/ready endpoints,\nroute/ND/NetworkPolicy"]
    D -- "Cả hai" --> F["So same-node vs cross-node,\nPodIP vs Service VIP"]
    E --> G{"Packet nhỏ cùng family có đi không?"}
    F --> G
    G -- "Không" --> H["Route, tunnel peer, CNI, policy,\nbackend listener, return path"]
    G -- "Có, lớn lỗi" --> I["Pod MTU + encapsulation overhead\nvs underlay PMTU"]
    I --> J["Capture outer packets + ICMPv4 type3/code4\nhoặc ICMPv6 PTB type2"]
    J --> K{"PTB/Frag Needed liên quan flow?"}
    K -- "Có" --> L["Xác minh MTU/hop và đường ICMP về,\nDF/fragmentation/PMTUD handling"]
    K -- "Không/không thấy" --> M["Kiểm capture completeness,\nCPU/app/conntrack/UDP/TCP"]
    H --> N["Phản chứng bằng TCP/UDP, route, logs"]
    L --> N
    M --> N
    N --> O["Thay đổi có phê duyệt, rollback,\nđo lại từng IP family/size/node"]
~~~

### Vì sao thứ tự này giảm «sửa mò»?

Một lỗi **IPv6 small packet** chưa được chứng minh là PMTU. Một lỗi **large packet chỉ cross-node** gợi ý overlay PMTU nhưng có thể do firewall drop fragments/transport. Một lỗi **Service VIP** có thể do backend selector/EndpointSlice/traffic policy. Cây quyết định buộc tách tầng theo bằng chứng thay vì áp một bản `sysctl` hoặc hạ MTU toàn cluster cho mọi triệu chứng timeout.

## 16. Bài tập tự đánh giá và đáp án

| Tình huống hoặc câu hỏi | Đáp án có căn cứ |
| --- | --- |
| Node physical MTU 1500, VXLAN outer IPv4 overhead cơ sở 50 B | Inner MTU tối đa theo phép tính đơn giản **1450 B** |
| Node physical MTU 1500, VXLAN outer IPv6 overhead cơ sở 70 B | Inner MTU tối đa theo phép tính đơn giản **1430 B** |
| Underlay path MTU thật 1480, outer IPv4 VXLAN 50 B | Giới hạn inner khoảng **1430 B**, chưa tính lớp khác |
| Outer IP là IPv4, inner Pod IP là IPv6 | Overhead outer IPv4 của VXLAN cơ sở **vẫn 50 B**, không tự là 70 B |
| Node NIC 9000, hop giữa hai node PMTU 1500 | Không dùng 9000 để tính tunnel; xét **underlay path MTU 1500** |
| Geneve có options/đường mã hóa | Không mặc định overhead cố định 50/70 B; đo theo header thật |
| IPv4 MTU 1450, TCP header cơ sở 20 + IP 20 | MSS lý thuyết cơ sở **1410 B** |
| IPv6 MTU 1450, TCP header cơ sở 20 + IP 40 | MSS lý thuyết cơ sở **1390 B** |
| IPv4 ping payload 1422 B, không IP options | IP datagram **1450 B** vì cộng 20+8 B |
| IPv6 ping payload 1402 B, không extension headers | IP datagram **1450 B** vì cộng 40+8 B |
| `ping -M do` báo `Message too long` ngay ở nguồn | Có thể local/route MTU đã ngăn phát; **không** chứng minh router xa drop |
| Ping 56 B thành công | Chỉ xác minh ICMP nhỏ trên path đó; không xác nhận large TCP/UDP |
| Same-node OK, cross-node large fail | Nghi overlay/underlay PMTU; vẫn cần loại trừ CNI policy/route |
| Same-node OK, cross-node **small** fail | Trước tiên kiểm route, CNI tunnel/policy và return path |
| IPv4 router gặp DF packet lớn hơn outgoing MTU | Có thể gửi **ICMPv4 type 3 code 4** (Fragmentation Needed) |
| IPv6 router nhận packet lớn hơn outgoing MTU | Drop và gửi **ICMPv6 Packet Too Big type 2** theo thiết kế |
| Chặn toàn bộ ICMPv6 vì «chỉ ping» | **Sai**; PTB và Neighbor Discovery quan trọng |
| `/proc/net/softnet_stat` không tăng drops | Không loại trừ loss ở NIC, tunnel, firewall hoặc underlay |
| Host pcap thấy segment >MTU | Có thể do TSO/GSO, không tự là wire frame oversize |
| TCP MSS clamp giúp HTTPS nhưng UDP lớn vẫn lỗi | Hoàn toàn có thể vì MSS chỉ tác động **TCP** |
| Pod chỉ có `fe80::` link-local | Chưa chứng minh dual-stack routable Pod IPv6 |
| `Pod.status.podIPs` chỉ IPv4 | Không dùng một IPv6 link-local để kết luận Pod có IPv6 routable |
| Service `ipFamilies=[IPv4,IPv6]` | Service có hai family theo config; không bảo đảm IPv6 endpoints ready |
| EndpointSlice `addressType=IPv6` có ready=false | IPv4 ready endpoints không thay thế IPv6 readiness |
| DNS có AAAA, TCPv6 không SYN-ACK | Có thể CNI/service/route/policy/return path, không mặc định DNS sai |
| `curl -4` thành công, `curl -6` timeout | Cần so actual IP family, backend/readiness/route và PTB nếu large |
| IPv6 inner qua **outer IPv4** tunnel | PMTU feedback outer có thể là **ICMPv4**, tùy datapath |
| IPv4 inner qua **outer IPv6** tunnel | Feedback outer có thể là **ICMPv6 PTB** |
| Service VIP fail, PodIP trực tiếp tốt | Chưa đủ kết luận proxy lỗi; backend/policy/path có thể khác |
| IPv6 tối thiểu 1280 nhưng phép tính inner cho 1210 | Không coi interface IPv6 MTU 1210 là giải pháp chuẩn; cần xử lý đường/tunnel đúng |
| HTTP/gRPC timeout với packets nhỏ và lớn như nhau | Chưa có dấu hiệu đặc hiệu MTU; kiểm L7/route/policy |
| Cùng PodIP/port nhưng thay node rồi lỗi | Có thể thay underlay path/CNI, cần ghép Pod UID/node/route |

### Bài A — Tính budget MTU VXLAN outer IPv4 và IPv6

**Đề:** Underlay có PMTU 1500 B. CNI dùng VXLAN cơ sở, outer IP có thể là IPv4 hoặc IPv6. Không có Geneve options, VLAN tags hay encryption. Tính inner MTU giới hạn trong hai trường hợp.

**Lời giải:**

~~~text
Outer IPv4:
  IP20 + UDP8 + VXLAN8 + innerEthernet14 = 50 bytes
  Max inner IP MTU = 1500 - 50 = 1450 bytes

Outer IPv6:
  IP40 + UDP8 + VXLAN8 + innerEthernet14 = 70 bytes
  Max inner IP MTU = 1500 - 70 = 1430 bytes
~~~

Con số 1450/1430 là **ước lượng theo giả định**; nếu tunnel mã hóa, nested encapsulation, outer PMTU khác hoặc wire headers/options thay đổi, phải tính lại. CNI có thể yêu cầu padding/overhead khác theo datapath thực.

### Bài B — Underlay PMTU thấp hơn MTU của hai NIC

**Đề:** Node A và B có NIC MTU 1500, CNI VXLAN outer IPv4 overhead cơ sở 50. Một chặng mạng giữa chúng có PMTU 1460. Pod MTU đang 1450. Có thể gửi inner packet 1450 qua path mà không dùng fragmentation/PMTUD adjustment không?

**Lời giải:** Không theo mô hình đơn giản: outer size = 1450 + 50 = **1500**, vượt underlay PMTU **1460**. Upper bound inner = 1460 − 50 = **1410 B**. Quan sát `ip link` ở hai node không phát hiện chặng 1460. Để kết luận root cause cần outer capture, route/tracepath, ICMP Frag Needed hoặc dữ kiện driver/router, không chỉ phép trừ.

### Bài C — TCP MSS và ICMP payload

**Đề:** Pod IPv4 interface MTU 1450, IP/TCP cơ sở không options. Tính TCP MSS cơ sở và cỡ `ping -4 -s` tạo IPv4 datagram 1450. Sau đó tính MSS cơ sở cho IPv6 trên cùng MTU và payload `ping -6` tương ứng.

**Lời giải:**

~~~text
IPv4 TCP MSS = 1450 - 20 (IPv4) - 20 (TCP) = 1410 B
IPv4 ICMP payload = 1450 - 20 (IPv4) - 8 (Echo) = 1422 B

IPv6 TCP MSS = 1450 - 40 (IPv6) - 20 (TCP) = 1390 B
IPv6 ICMPv6 payload = 1450 - 40 (IPv6) - 8 (Echo) = 1402 B
~~~

Đó là các giá trị **header cơ sở không extension/options**. Không mặc định TLS record size = MSS và không dùng một phép ping để chứng minh TCP PMTUD của mọi node path.

### Bài D — IPv6 minimum MTU và tunnel overhead

**Đề:** Outer IPv6 underlay PMTU chỉ 1280 B. VXLAN outer IPv6 overhead cơ sở 70 B. Phép trừ cho inner 1210 B. Có thể cấu hình Pod IPv6 MTU 1210 rồi xem vấn đề đã giải quyết chuẩn chưa?

**Lời giải:** **Không**. IPv6 yêu cầu tối thiểu **1280 B** ở link (trừ các cơ chế thích ứng được định nghĩa cho tunnel/link), nên chỉ đặt Pod IPv6 MTU 1210 là cách xử lý không thích hợp. Cần đánh giá **underlay path MTU cao hơn, giảm/đổi tunnel overhead, xử lý outer fragmentation ở tunnel endpoint theo chuẩn/implementation hoặc PMTU adaptation hợp lệ**. Không tự chỉnh cluster MTU thấp hơn mức IPv6 hỗ trợ trong lúc điều tra.

### Bài E — IPv6 DNS đúng nhưng thiếu EndpointSlice IPv6

**Đề:** Service có `clusterIPs=[10.96.40.15, fd00:10:96::40]`. DNS A/AAAA đều trả đúng. EndpointSlice IPv4 có 3 Ready endpoints, IPv6 chỉ có endpoint `ready=false`. Client `curl -4` thành công, `curl -6` timeout. Cần ưu tiên điều tra gì?

**Lời giải:** Trước hết kiểm **IPv6 backend availability** và readiness: Pod `status.podIPs`, IPv6 address/route, named targetPort, Service/EndpointSlice `addressType=IPv6`, `ready/serving/terminating` và readiness probes. DNS AAAA hoạt động không tạo ra ready IPv6 backend. Nếu v6 endpoints sẵn mà timeout tiếp, lúc đó kiểm Service dataplane/CNI/NetworkPolicy/return path và PTB nếu chỉ large fails.

### Bài F — Đường trả về hỏng, không phải lỗi MTU

**Đề:** Client Pod IPv6 gửi SYN nhỏ đến backend remote. Server Pod capture thấy SYN và phát SYN-ACK, Node B egress thấy SYN-ACK, Node A ingress không thấy nó. `tracepath` không báo PMTU issue. Có thể kết luận TCPv6 handshake thất bại do MTU không?

**Lời giải:** **Chưa**. SYN/SYN-ACK nhỏ vốn không gợi ý vượt MTU. Cần kiểm đường B→A, IPv6 route/ND, node firewall/policy, tunnel peer, NAT/conntrack và capture completeness. Phải chứng minh SYN-ACK bị drop ở chặng nào trước khi quy cho PMTU; `tracepath` không báo cũng không tự loại trừ mọi PMTU issue.

### Bài G — TCP sau MSS clamp tốt, QUIC vẫn treo

**Đề:** Nền tảng đã chỉnh MSS clamp cho TCP tại tunnel edge trong một lần thay đổi có phê duyệt; HTTPS/TCP vận hành. QUIC/HTTP3 trên UDP/443 vẫn timeout khi response lớn. Có được kết luận mọi MTU issue đã hết không?

**Lời giải:** **Không**. MSS clamp chỉ ảnh hưởng TCP segment sizing, trong khi QUIC dựa trên UDP/transport packetization và PMTU/PLPMTUD riêng. Kiểm QUIC sender/receiver logs, UDP datagram sizes, outer tunnel packets, IPv4 Frag Needed hoặc IPv6 PTB và policy fragments. Không tắt HTTP3/QUIC chỉ để che lỗi nếu chưa có quyết định về trải nghiệm và rollback.

### Bài H — Lỗi chỉ ở backend khác node trong Service

**Đề:** Pod `web` chạy worker-1; Service `orders` có hai Ready endpoints `10.244.1.21` ở worker-1 và `10.244.2.33` ở worker-2. Một nửa request lớn timeout; direct PodIP ở worker-1 luôn tốt, worker-2 fail khi gửi gói lớn. Nguyên nhân ưu tiên và giới hạn?

**Lời giải:** Nên điều tra **cross-node path của backend worker-2**, gồm tunnel overhead/PMTU/ICMP feedback, nhưng cũng phải kiểm CNI policy/route/backend listener và cách Service chọn endpoint. Việc một nửa request lỗi gợi ý phân phối backend khác nhau nhưng không chứng minh xác suất 50/50; session affinity/retries và load balancer policy có thể đổi tỷ lệ.

### Bài I — Đọc packet capture có offload

**Đề:** Host egress pcap hiển thị một TCP «packet» 16 KiB, trong khi physical NIC MTU 1500. Switch capture (được phép) thấy các frames nhỏ gần 1500. Host đang bật TSO. Có thể kết luận switch fragment 16 KiB IPv4 packet không?

**Lời giải:** **Không**. TSO cho host stack/capture nhìn segment logic lớn trước NIC segmentation; switch thấy các frames đã được chia. Muốn kiểm IP fragmentation phải đọc IPv4 identification/MF/fragment offset (hoặc IPv6 Fragment header ở nguồn) và actual wire packets, không chỉ so `frame.len` hai capture.

## 17. Mẫu biên bản chẩn đoán MTU và dual-stack

Để người khác kiểm toán sự cố, phải ghi **từng phép đo và giả thuyết có giới hạn**, đặc biệt khi lỗi ngắt quãng hoặc Pod đã thay node.

~~~text
Incident ID, người thực hiện, thời gian + timezone:
Triệu chứng ứng dụng: DNS / connect / TLS / HTTP / gRPC / UDP / QUIC:
URL/FQDN, request ID, transport, source Pod và destination thực:
Cluster context/version, namespace và RBAC/công cụ cho phép:
Source Pod name/UID/node, PodIP/podIPs, interface, MTU, route:
Target Pod name/UID/node, PodIP/podIPs, listener IP:port:
Service type, ipFamilies/ipFamilyPolicy/clusterIPs/selector/port:
EndpointSlices theo addressType, addresses, ports, readiness:
CNI name/version, datapath mode, tunnel/encapsulation/encryption:
Outer IP family, node underlay IPs, interface, tunnel/physical MTUs:
Underlay route/PMTU evidence, intermediate VPN/peering/MTU changes:
Overlay overhead calculation assumptions (headers/options/tags):
IPv4 PMTUD (DF, ICMP type3 code4), IPv6 PTB type2:
TCP SYN MSS, data size, Seq/Ack/retransmits/zero-window:
UDP/QUIC datagram lengths hoặc PMTU probes nếu liên quan:
Test A/B: same-node vs cross-node, direct PodIP vs Service:
Test A/B: IPv4 vs IPv6, small vs large, request vs response:
DNS A/AAAA và client actual selected address family:
NetworkPolicy/CNI/host firewall/cloud ACL/return path:
Capture points, capture filters, snaplen, packet drops, offload:
Clock sync/offset khi so nhiều captures/nodes:
Logs kubelet/CNI/app/proxy/TLS/service/backend nếu có quyền:
Điều đã chứng minh (source/time/packet/counter):
Phản chứng và các giả thuyết chưa loại trừ:
Giới hạn phép đo: permissions, missing tools, unavailable counters:
Kế hoạch xử lý được phê duyệt, risk, owner, rollback:
Kết quả kiểm chứng sau sửa cho từng IP family/size/node/flow:
Error rate, p95/p99 latency, TCP retries và business outcome:
~~~

### Bảng kết quả phép thử minh họa

| Nguồn → đích | Họ IP | Kích thước/đường | Kết quả giả định | Diễn giải đúng |
| --- | --- | --- | --- | --- |
| Pod A → Pod B cùng node | v4 | Echo nhỏ | Pass | Local path cho ICMP nhỏ hoạt động |
| Pod A → Pod B cùng node | v4 | 1450 B datagram | Pass | Local path nhận packet theo điều kiện probe |
| Pod A → Pod C khác node | v4 | Echo nhỏ | Pass | Cross-node ICMP nhỏ hoạt động |
| Pod A → Pod C khác node | v4 | 1450 B datagram | Timeout | Nghi size-dependent cross-node path, chưa xác định drop hop |
| Pod A → Pod C khác node | v4 | 1400 B datagram | Pass | Giảm size đổi kết quả; PMTU có dấu hiệu |
| Pod A → Pod C khác node | v6 | Echo nhỏ | Pass | IPv6 nhỏ đi được, không bảo đảm PMTU lớn |
| Pod A → Pod C khác node | v6 | 1450 B datagram | Timeout | Kiểm IPv6 PTB/outer family/path và policy |
| Pod A → Service VIP | v6 | TCP handshake | Pass | Có backend/path handshake hoạt động lúc đó |
| Pod A → Service VIP | v6 | HTTP response lớn | Timeout | Cần ghép backend thực, TCP retransmits và app logs |

**Không kết luận con số PMTU chính xác chỉ từ hai probes pass/fail**: bạn mới biết có sự thay đổi trong hành vi ở khoảng sizes thử, cùng nhiều khả năng nhiễu như ICMP rate limiting, application sizing, packet capture gaps hoặc MTU cache. Nếu muốn ước lượng ngưỡng, đo thêm những cỡ xen giữa **trong lab có phép**, kiểm ICMP/PTB và packet thực.

### Biên bản phân biệt fact, hypothesis và quyết định

| Mức chắc chắn | Ví dụ cách ghi |
| --- | --- |
| **Fact** | «Node A egress thấy VXLAN outer IPv4 total length 1500; gateway báo ICMP type3/code4 next-hop MTU 1480 đúng quoted flow». |
| **Fact có giới hạn** | «Không thấy ICMP error ở source node trong capture 20 giây; chưa xác minh BPF, offload và capture drops». |
| **Hypothesis** | «PMTUD feedback bị mất trên return path làm sender tiếp tục outer packet quá lớn». |
| **Phản chứng cần** | «Kiểm firewall counters và capture hai phía chặng trả ICMP, so outer packet size sau feedback». |
| **Quyết định có phép** | «Sửa đúng ACL/MTU design theo owner, rollout nhỏ có rollback, đo lại cross-node v4/v6 packet sizes và API p99». |

## 18. Điều cần ghi nhớ

**MTU của Pod không phải MTU của đường underlay.** Overlay có thể thêm VXLAN/Geneve/outer IP/UDP/Ethernet headers và cả lớp mã hóa/tunnel khác. Với phép tính VXLAN cơ sở, **outer IPv4 thường thêm khoảng 50 B, outer IPv6 khoảng 70 B**; underlay PMTU 1500 vì thế cho giới hạn inner tương ứng khoảng 1450/1430 B *theo giả định*, không phải giá trị cấu hình mặc định cho mọi CNI.

**Ping nhỏ, DNS tốt hoặc TCP handshake hoàn tất không loại trừ PMTU black hole.** Kiểm packet lớn qua **cùng flow/đường**, ghi TCP MSS/Seq/Ack, IPv4 DF và **ICMPv4 Fragmentation Needed type 3 code 4**, IPv6 **Packet Too Big type 2**, cả chiều trả lời/return path. Đừng nhầm host pcap GSO/TSO với wire frames, đừng cộng tunnel overhead khi chưa biết outer IP family và route thật.

**Dual-stack phải được chứng minh theo từng tầng và từng họ IP.** Node có IPv6 chưa chắc CNI đã cấp Pod IPv6; Pod có `fe80::` chưa có nghĩa IPv6 routable; Service có hai ClusterIPs và DNS A/AAAA chưa chứng minh hai nhóm **EndpointSlice IPv4/IPv6 ready**. Khi IPv4 chạy còn IPv6 lỗi, kiểm **PodIPs, Service/EndpointSlices, client address selection, IPv6 routes/ND, NetworkPolicy, CNI dataplane và ICMPv6 PTB** trước khi sửa DNS hoặc tắt IPv6.

Quy trình là **xác nhận cluster/Pod/node và triệu chứng → vẽ đường Pod/Service/overlay/underlay → đo MTU và overhead theo route thực → so IPv4/IPv6, local/cross-node, small/large → capture ICMP/PTB và TCP/UDP giữa các chặng → tìm điểm đầu tiên packet không tiến triển → đối chiếu app/log → thay đổi có phê duyệt và đo lại**. Nếu chưa có bằng chứng đúng thời điểm và đúng luồng, **không thay MTU, MSS, CNI, Service hay firewall theo phỏng đoán**.
