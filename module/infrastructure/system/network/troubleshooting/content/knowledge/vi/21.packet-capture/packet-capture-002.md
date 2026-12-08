# Xác định đúng giao diện, chiều lưu lượng và không gian mạng

## Mục tiêu bài học

Bài học thuộc chương **Bắt gói tin** của mô-đun **NETWORK_TROUBLESHOOTING**. Một file PCAP không thấy TCP SYN, DNS query hoặc HTTP request **không đủ để kết luận gói tin chưa từng được gửi**. Có thể người điều tra đã bắt sai interface, sai chiều, sai network namespace, dùng bộ lọc không khớp địa chỉ sau NAT, quan sát nhầm luồng đến proxy, hoặc gói được xử lý qua một datapath không hiển thị tại điểm bắt đã chọn.

Mục tiêu của bài là rèn quy trình **xác định điểm quan sát trước, bắt gói sau**: từ triệu chứng, xác định process thực, socket/5-tuple, giao diện egress/ingress, routing domain, container/Pod namespace và các ranh giới proxy, firewall, LB, NAT, tunnel. Sau đó đặt các capture tại những cạnh có thể bác bỏ giả thuyết, thay vì bắt mọi gói rồi tìm ngẫu nhiên.

Kết thúc bài, người học có thể:

- Phân biệt **giao diện mạng**, **địa chỉ IP**, **route/next hop**, **network namespace**, **VRF**, **network bridge**, **veth pair** và **tunnel**, biết cái nào quyết định packet xuất hiện ở đâu.
- Xác định **client/source thật**, đích TCP/UDP thật và interface của flow theo IPv4/IPv6, kể cả khi client dùng forward proxy, sidecar hoặc DNS chọn nhiều địa chỉ.
- Chọn điểm bắt trên **client, router/firewall trước–sau, proxy downstream/upstream, Pod, node, server** và ghép hai chiều theo timestamp/flow ID.
- Dùng `ip`, `ss`, `tcpdump`, `tshark`, Wireshark, `ip netns`, `nsenter` và các công cụ nền tảng tương ứng trong phạm vi được cấp quyền.
- Diễn giải chính xác tác dụng và giới hạn của `tcpdump -i any`, `-Q in/out`, BPF capture filters, Wireshark display filters và tên interface.
- Nhận ra **capture loss, snaplen/truncation, checksum offloading, GRO/GSO/TSO, VLAN tag stripping, XDP/eBPF/hardware offload** và các nguồn làm dữ liệu PCAP không đầy đủ.
- Viết bảng bằng chứng “**có thấy / không thấy / chưa xác minh**”, từ đó chọn một phép thử tiếp theo mà không thay DNS, firewall, route hoặc restart service theo phỏng đoán.

> **Thông điệp chính:** Packet capture là **ảnh chụp tại một điểm nhìn**, không phải camera quan sát toàn bộ mạng. Không thấy gói ở một interface khác với chứng minh gói đã bị mất trên toàn tuyến.

## 1. Bài toán khởi đầu: “Không thấy SYN” có thật là client không gửi?

Giả sử ứng dụng trong một Kubernetes Pod gọi `https://api.example.com/health`, và client báo **TCP connect timeout**. Người điều tra SSH vào node, chạy:

```bash
sudo tcpdump -ni eth0 'host 203.0.113.80 and tcp port 443'
```

Không thấy gói nào. Một kết luận vội vàng là “ứng dụng chưa gửi request” hoặc “DNS lỗi”. Nhưng những khả năng khác bao gồm:

- Pod dùng **interface veth/overlay** và node egress thực là `ens192`, không phải `eth0`.
- Ứng dụng dùng **forward proxy**; đích TCP thật là `10.20.0.10:3128` chứ không phải `203.0.113.80:443`.
- DNS chọn **AAAA**, kết nối thực dùng IPv6 `2001:db8:20::80` trong khi filter chỉ khớp IPv4.
- Traffic đi qua **WireGuard tunnel `wg0`**, overlay `vxlan0` hoặc egress gateway khác.
- CNI dùng **eBPF datapath** và điểm capture không nằm trên nhánh packet xử lý.
- Firewall hoặc NAT **đổi địa chỉ/cổng**, filter ở phía sau không còn khớp tuple ban đầu.
- Capture chỉ bắt sau khi request timeout; hoặc bộ đếm dropped packets cho thấy PCAP đã mất gói.
- Process dùng **một TCP socket đã mở trước đó**: yêu cầu mới không phát SYN.
- Packet đi trong **loopback** đến local proxy/sidecar, không xuất hiện trên NIC vật lý theo cách bạn tưởng.

Để xử lý, hãy bắt đầu từ **process và flow thật**, rồi mới chọn interface.

### 1.1. Sơ đồ câu hỏi tối thiểu

```text
Ứng dụng nào đang lỗi?
    |
    v
Process chạy ở host/VM/Pod/container/network namespace nào?
    |
    v
Ứng dụng mở kết nối TCP/UDP tới IP:port nào?
    |               \
    |                \-- Proxy/sidecar? Đích thật có thể là proxy
    v
Kernel/VRF/policy chọn source IP, interface, next hop nào?
    |
    v
Gói được nhìn ở interface nào, theo chiều nào?
    |
    v
Sau NAT/bridge/tunnel/proxy, tuple và giao thức có đổi không?
    |
    v
Đặt capture thứ hai ở đâu để biết gói đi tới đâu?
```

**Nguyên tắc:** Một phép đo từ laptop quản trị không đại diện cho route, interface và socket của Pod/VM đang phát sinh lỗi.

## 2. Hiểu “đúng giao diện” qua đường đi của packet

### 2.1. Giao diện mạng có nhiều loại

| Loại interface | Ví dụ | Điểm cần lưu ý khi capture |
|---|---|---|
| **Physical Ethernet NIC** | `eth0`, `ens160`, `enp3s0` | Thấy traffic thuộc host/interface tại điểm OS; không mặc định thấy mọi port của switch |
| **Loopback** | `lo` | Traffic local-to-local; có thể không xuất hiện trên NIC vật lý |
| **Veth pair** | `eth0` trong Pod, `veth...` ở node | Hai đầu thuộc các network namespaces; cần xác định cặp và hướng |
| **Bridge** | `br0`, `docker0`, `cni0` | Có thể thấy traffic được bridge xử lý, nhưng đường cụ thể phụ thuộc datapath |
| **VLAN subinterface** | `eth0.100` | Có thể thấy lưu lượng đã phân tách VLAN; NIC offload làm tag hiển thị khác kỳ vọng |
| **Bond/team** | `bond0`, `team0` | Gói có thể đi qua thành viên vật lý khác tùy hashing/mode |
| **Tunnel/VPN** | `tun0`, `wg0`, `vxlan0`, `gre0` | Inner packet và outer encapsulated packet là hai điểm nhìn khác nhau |
| **Virtual machine NIC** | `ens192` trong VM | Guest thường chỉ thấy traffic của vNIC, không phải mọi gói ở hypervisor |
| **Container/Pod interface** | `eth0` trong container | Tên `eth0` có thể trùng với host nhưng **không phải cùng interface** |
| **Traffic mirror/SPAN interface** | Cổng monitor chuyên dụng | Chỉ thấy những gì mirror session cung cấp; có thể thiếu/drop khi quá tải |
| **SR-IOV VF/DPDK** | VF của VM/Pod, userspace NIC | Packet có thể bypass kernel capture thông thường |

Cùng tên `eth0` trên hai network namespaces **không có nghĩa cùng một interface**. Cần ghép namespace + interface index/tên + địa chỉ + topology.

### 2.2. Interface nào cũng có một góc nhìn

Ví dụ host có hai NIC:

```text
Application A
    |
    +--> eth0: 10.10.1.15/24, default route Internet
    |
    +--> eth1: 10.30.0.15/24, mạng private/backend
```

Nếu ứng dụng kết nối tới `10.30.0.25:8443`, route có thể chọn `eth1`. Capture `-i eth0` không thấy packet là bình thường. Tương tự một server có **policy route** chọn interface theo source IP, fwmark hoặc VRF; nhìn default route đơn giản không đủ.

### 2.3. Đường đi dự kiến và đường quan sát thực

```mermaid
flowchart LR
    A["Process<br/>network namespace N"] --> R["Route lookup<br/>source, rule, VRF"]
    R --> V["Interface nội bộ<br/>veth / bridge / lo"]
    V --> T["NAT / tunnel / CNI<br/>có thể thay tuple"]
    T --> E["Interface egress thực"]
    E --> FW["Gateway / firewall / LB"]
    FW --> B["Server / proxy endpoint"]
```

Mỗi cạnh có thể là **một vị trí bắt khác**. Sơ đồ không nói mặc định mọi flow có tất cả các hop; nó giúp đặt đúng câu hỏi về những thành phần thực sự tồn tại.

## 3. Xác định process, socket và IP đích trước khi chạy tcpdump

### 3.1. Phân biệt hostname với endpoint TCP thật

URL `https://api.example.com/health` có hostname dùng cho DNS, TLS SNI và HTTP Host/`:authority`. Nhưng TCP connection có thể tới:

- IPv4 `203.0.113.80:443` từ một bản ghi A.
- IPv6 `[2001:db8:20::80]:443` từ AAAA.
- Forward proxy `10.20.0.10:3128` qua HTTP CONNECT.
- Local sidecar `127.0.0.1:15001` hoặc địa chỉ được redirect bởi CNI/iptables/eBPF.
- Một CDN/LB VIP khác với IP backend được thấy trong application logs.

Nếu backend là một **L7 reverse proxy**, còn có upstream connection độc lập proxy→service. Bộ lọc gói ở client không tự quan sát được upstream socket của proxy.

### 3.2. Các lệnh quan sát Linux

```bash
# Xem tất cả socket TCP và process khi quyền cho phép.
ss -tnp
ss -ltnp

# UDP socket nếu ứng dụng dùng DNS hoặc QUIC.
ss -unp

# Kiểm tra DNS theo resolver hệ thống; chưa khẳng định ứng dụng dùng cùng resolver.
getent ahosts api.example.com

# Xem proxy environment của chính môi trường đang chạy (che secrets).
env | grep -iE '^(http_proxy|https_proxy|all_proxy|no_proxy)='
```

**Giới hạn của `ss`:** Chỉ nhìn được socket trong **network namespace hiện tại**, và một số thông tin process cần quyền tương ứng. Kết nối ngắn có thể đã đóng trước lúc chạy lệnh. Ở HTTP/2, nhiều request có thể dùng **một socket đang hoạt động**; không trông đợi một socket/SYN cho mỗi request.

### 3.3. Kết nối không phải lúc nào cũng bắt đầu bằng SYN trong cửa sổ capture

```text
09:00:00  TCP SYN -> SYN,ACK -> ACK (socket được mở)
09:00:01  HTTP request #1 / response #1
09:01:00  HTTP request #2 / response #2 qua CÙNG socket
09:01:10  Bạn bắt gói chỉ từ thời điểm này
```

Capture từ 09:01:10 sẽ không có SYN của connection đã mở lúc 09:00:00. Điều này **không chứng minh không có TCP connection**. Khi kiểm tra reuse/keepalive, dùng `ss`, proxy connection ID, packet history và ghi thời điểm tạo socket; khởi động capture **trước** giai đoạn cần quan sát.

## 4. Route lookup: câu hỏi “gói sẽ rời qua đâu?”

### 4.1. Kiểm tra IPv4 và IPv6 riêng

```bash
# Liệt kê interfaces, địa chỉ, trạng thái link.
ip -br address
ip -d link show

# Route/policy IPv4.
ip -4 rule show
ip -4 route show table all
ip -4 route get 203.0.113.80

# Route/policy IPv6.
ip -6 rule show
ip -6 route show table all
ip -6 route get 2001:db8:20::80

# Neighbor/next hop (IPv4 ARP, IPv6 NDP).
ip -4 neigh show
ip -6 neigh show
```

Ví dụ giả định:

```text
$ ip -4 route get 203.0.113.80
203.0.113.80 via 10.10.1.1 dev ens160 src 10.10.1.15
```

Đây là bằng chứng kernel **dự kiến** chọn `ens160`, source `10.10.1.15`, gateway `10.10.1.1` cho ngữ cảnh lookup, nhưng không chứng minh packet thực sự đã rời `ens160`. Nếu socket bind một source khác, policy fwmark, VRF, tunnel hoặc explicit proxy, lookup theo lệnh trên có thể không mô tả flow thật.

### 4.2. Route theo source/VRF/policy

```bash
# Khi biết source IP của process, thử ngữ cảnh route phù hợp.
ip -4 route get 203.0.113.80 from 10.10.1.15

# Đọc các bảng và rule có thể thay đổi đường đi.
ip -4 rule show
ip -4 route show table all

# Xem các link gắn vào VRF/tunnel/bridge trong phạm vi host.
ip -d link show
```

**Không tự giả định** `ip route get` không có mark/VRF là mô phỏng đầy đủ socket: policy routing có thể phụ thuộc incoming interface, TOS, fwmark, cgroup/UID và các thuộc tính khác. Nếu một flow thật đi khác route dự kiến, ghi lại **socket/source/namespace/mark** trước khi kết luận kernel route sai.

### 4.3. Reverse path cũng cần interface riêng

Nếu client gửi SYN qua gateway A nhưng server trả SYN-ACK qua firewall B, capture chỉ ở A có thể thấy chiều đi mà không thấy reply. Điều đó không tự chứng minh A chặn gói. Kiểm tra **server egress route tới source mà server thật sự thấy sau SNAT**, state owner và các router trung gian.

## 5. Chiều lưu lượng: “in/out” không đồng nghĩa “request/response”

### 5.1. Hai khái niệm khác nhau

- **Interface direction:** Packet đi **vào** hoặc **ra** một interface ở điểm đo.
- **Application direction:** Client gửi request, server gửi response.
- **TCP direction:** Traffic của chiều original và reply trong một 5-tuple.
- **Firewall direction:** Ingress/egress zone hoặc policy direction theo thiết kế/vendor.

Trên client, SYN request thường là **out** và SYN-ACK là **in**. Trên server, SYN request thường là **in** và SYN-ACK là **out**. Trên một firewall trung gian, **cùng request** có thể là **in trên interface phía client và out trên interface phía server**.

### 5.2. Bảng quan sát một handshake

| Điểm bắt | Packet | Chiều giao diện kỳ vọng | Vai trò ứng dụng |
|---|---|---|---|
| Client `eth0` | Client→server SYN | Out | Bắt đầu connect |
| Firewall `lan0` | Client→server SYN | In | Ingress hướng client |
| Firewall `wan0` | Client→server SYN | Out | Egress hướng server |
| Server `eth0` | Client→server SYN | In | Nhận connect |
| Server `eth0` | Server→client SYN-ACK | Out | Trả lời connect |
| Firewall `wan0` | Server→client SYN-ACK | In | Ingress chiều về |
| Firewall `lan0` | Server→client SYN-ACK | Out | Egress chiều về |
| Client `eth0` | Server→client SYN-ACK | In | Nhận reply |

Đây là **mô hình không proxy, không NAT đặc biệt** và route qua cùng firewall. Nếu dùng NAT, tuple thay đổi; nếu dùng proxy, TCP connection mới bắt đầu tại proxy; nếu đi bất đối xứng, chiều về có thể qua thiết bị khác.

### 5.3. tcpdump -Q in/out: hữu ích nhưng có giới hạn

Trên nền tảng và phiên bản libpcap/tcpdump hỗ trợ:

```bash
# Chỉ packet ingress của interface eth0.
sudo tcpdump -ni eth0 -Q in 'tcp port 443'

# Chỉ packet egress của interface eth0.
sudo tcpdump -ni eth0 -Q out 'tcp port 443'

# Không giới hạn chiều.
sudo tcpdump -ni eth0 'tcp port 443'
```

**Cần nhớ:**

- `-Q` có thể **không được hỗ trợ** hoặc có hành vi giới hạn tùy OS, link type, interface và capture driver.
- Với `-i any`, Linux cooked capture, bridge, veth hoặc traffic được redirect, khái niệm inbound/outbound có thể khác trực giác về request/response.
- Chiều trên interface host **không có cùng nghĩa** với chiều trên veth đầu Pod.
- Để phân tích incident quan trọng, **đừng chỉ dựa vào -Q**; đối chiếu source/destination IP/port, TCP flags và hướng flow thực.
- Nếu một filter chiều làm mất gói mong đợi, thử capture **không lọc chiều** trong thời gian ngắn trước khi quy lỗi.

## 6. tcpdump -i any: công cụ thăm dò, không phải điểm nhìn toàn năng

### 6.1. Khi nào dùng any?

Trên Linux, `any` là interface capture đặc biệt của libpcap, hữu ích khi **chưa biết interface nào đang mang traffic** trong **network namespace hiện tại**.

```bash
# Thăm dò nhanh interface liên quan trong namespace hiện tại.
sudo tcpdump -ni any -nn -tttt -c 80 \
  '(tcp port 443) or (udp port 53) or (tcp port 53)'
```

Khi thấy packet, dựa vào metadata/interface, routing và `ip -d link` để chọn **interface cụ thể** cho phép đo xác nhận. Nếu cần Ethernet source/destination MAC, VLAN tags hay hướng truyền rõ, nên bắt trên interface có loại link-layer thích hợp.

### 6.2. Những giới hạn quan trọng của any

- **Không vượt qua ranh giới network namespace:** `-i any` trên host không tự bắt mọi packet trong Pod netns hoặc VM guest.
- **Không tự quan sát được mọi đường NIC hardware/DPDK/eBPF bypass:** một phần traffic có thể nằm ngoài packet capture hook thông thường.
- **Có thể dùng Linux cooked capture (SLL/SLL2)** thay vì Ethernet headers nguyên dạng; ý nghĩa và các trường link-layer khác capture `-i eth0 -e`.
- **Có thể thấy cùng một gói nhiều lần** khi packet đi qua veth/bridge/loopback/forwarding path trong namespace; không vội gọi đó là TCP retransmission.
- **Không mặc định bao gồm traffic của interface mới tạo** hoặc interface không được libpcap liệt kê đúng theo nền tảng; xác minh phạm vi capture.
- **Không đồng nghĩa thấy “trước NAT” lẫn “sau NAT” đầy đủ**: vị trí kernel capture hooks và datapath thay đổi.
- Dễ thu nhiều dữ liệu không liên quan, gây **capture drop** và rủi ro lộ thông tin.

### 6.3. Lựa chọn hai giai đoạn

**Giai đoạn khám phá:** capture ngắn, giới hạn packet/time và metadata để tìm interface/đích thật.

**Giai đoạn chứng minh:** đặt filter cụ thể trên hai interface/points liên quan, bắt **đồng thời** từ trước thời điểm tái hiện và đối chiếu log/counter. Không dùng file từ `-i any` làm bằng chứng duy nhất để khẳng định gói đã rời NIC vật lý.

## 7. Network namespace: chiếc bẫy thường gặp nhất trong container

### 7.1. Mỗi network namespace có interfaces/routes/sockets riêng

Một Linux network namespace có thể có riêng:

- Interfaces, địa chỉ, loopback.
- Route tables, policy rules, neighbor caches.
- TCP/UDP socket namespace và một số trạng thái network.
- Netfilter/conntrack state trong phạm vi namespace và datapath tương ứng.

Một process trong Pod nhìn thấy `eth0`, `lo` và route của Pod; process trên host nhìn thấy NIC, veth peers, bridge và route của host. Chạy `tcpdump -i eth0` trên host **không phải** chạy `tcpdump -i eth0` trong Pod.

### 7.2. Minh họa veth pair

```text
Network namespace của Pod             Host/node network namespace
+------------------------------+     +----------------------------------+
| Pod process                  |     |                                  |
|  TCP 10.42.5.17:51500        |     |                                  |
|         |                    |     |                                  |
|       eth0  <--- veth pair --------> vethXYZ (host-side peer)        |
|         |                    |     |          |                       |
+------------------------------+     |     CNI bridge / eBPF / route    |
                                     |          |                       |
                                     |        ens192 --> gateway        |
                                     +----------------------------------+
```

**Cùng packet** có thể quan sát ở:

1. `eth0` trong Pod.
2. Host-side veth.
3. CNI bridge/TC/XDP điểm xử lý phù hợp.
4. NIC node egress `ens192`.

Nhưng **không bảo đảm** mọi packet hiện ở cả bốn vị trí: policy có thể drop sớm, NAT thay tuple, tunnel encapsulate, datapath offload hoặc direct routing bỏ qua bridge đã vẽ.

### 7.3. Tìm network namespace đúng của process

Trên Linux host có quyền phù hợp, một số phép đo đọc-only:

```bash
# Các namespace có tên tạo bằng ip netns, không đại diện mọi container.
ip netns list

# Xem namespace của process đã biết PID.
readlink /proc/12345/ns/net

# Xem namespace của shell hiện tại để so sánh.
readlink /proc/self/ns/net

# Xem interface và route trong namespace có tên (chỉ đọc).
sudo ip netns exec demo-ns ip -br address
sudo ip netns exec demo-ns ip -4 route show
```

`ip netns list` có thể **trống** dù có nhiều Pod/container: các netns do runtime tạo không nhất thiết được đăng ký tên dưới cơ chế `ip netns`. Khi dùng container runtime, cần xác định PID của process thuộc Pod/container theo công cụ vận hành đã được phê duyệt, rồi kiểm tra netns của PID đó.

**Không tự dùng PID 12345 trong ví dụ**; phải lấy PID thật đúng container/Pod và xác nhận trước khi thao tác.

### 7.4. Capture trong namespace theo PID đã xác minh

Nếu có quyền `CAP_SYS_ADMIN`/`CAP_NET_RAW` hoặc quyền tương ứng và công cụ hỗ trợ, quản trị viên có thể thực hiện:

```bash
# Chỉ ví dụ: thay 12345 bằng PID process đúng netns sau khi xác minh.
sudo nsenter -t 12345 -n ip -br address
sudo nsenter -t 12345 -n ip -4 route get 203.0.113.80

# Bắt gói từ netns của process, trên eth0 mà process nhìn thấy.
sudo nsenter -t 12345 -n tcpdump -ni eth0 \
  -s 160 -c 200 -w /tmp/pod-flow.pcap \
  'tcp port 443'
```

Cú pháp `nsenter -t PID -n` chạy **lệnh trong network namespace của PID**; binary `tcpdump` có thể nằm ở host và không cần cài trong container. Tuy nhiên, việc mở file đầu ra chịu filesystem namespace/mount khác nhau tùy cách dùng `nsenter` và quyền, nên phải xác nhận file output và đường dẫn thực trước khi bàn giao.

**An toàn:** Việc vào namespace chỉ phục vụ quan sát, không sửa route/ip rule, không gắn/detach interface, không bật promiscuous mode trái phép. Trong Kubernetes hoặc môi trường đa tenant, thao tác này có thể cần phối hợp với quản trị node/bảo mật.

### 7.5. Đọc từ Pod bằng kubectl nếu đã có quyền

```bash
# Xem Pod đang ở node nào và IP nào.
kubectl -n demo get pod orders-api-0 -o wide

# Quan sát interface/route trong Pod nếu image có công cụ.
kubectl -n demo exec orders-api-0 -- ip -br address
kubectl -n demo exec orders-api-0 -- ip -4 route show
kubectl -n demo exec orders-api-0 -- ip -6 route show
```

Không phải Pod nào cũng có `ip` hoặc `tcpdump`; không cài package, thêm capability hoặc tạo privileged debug Pod trong production khi chưa được phép. Khi không có quyền bắt gói trực tiếp, có thể dùng **CNI flow observability**, capture ở node hoặc log từ egress gateway để thu bằng chứng tại điểm phù hợp.

## 8. Bridge, VLAN, bond và overlay: interface thấy gì?

### 8.1. Bridge và veth

Một Linux bridge có thể nối các veth peers hoặc NICs ở tầng 2. Capture trên `br0`, veth host-side và physical NIC đôi khi thấy **cùng flow nhiều lần**, nhưng mỗi điểm có semantics khác nhau.

```text
Pod A veth --> Linux bridge --> Pod B veth
                    |
                    +--> Node uplink / tunnel (nếu có)
```

Nếu Pod A nói trực tiếp với Pod B trên cùng node qua bridge, traffic có thể **không rời NIC vật lý**. Capture `ens192` không thấy là bình thường. Nếu traffic dùng eBPF direct routing, nó có thể không đi qua bridge được mô tả; phải xem datapath thực.

### 8.2. VLAN: tag có thể biến mất trong capture

Một mạng 802.1Q VLAN có thể dùng interface như `eth0.100` hoặc VLAN ID 100 trên switch. Tuy nhiên, NIC **VLAN hardware offload** có thể tháo tag trước khi packet được libpcap quan sát, và tag có thể hiện trong metadata thay vì raw frame.

```bash
# Xem thông tin link chi tiết và VLAN subinterfaces.
ip -d link show

# Nếu Ethernet link-layer phù hợp, -e in MAC và một số thông tin L2.
sudo tcpdump -eni eth0 -c 40 'tcp port 443'
```

Không kết luận “traffic không có VLAN” chỉ vì PCAP thiếu trường 802.1Q. Cần đối chiếu VLAN config của interface/switch, offload và điểm capture. `tcpdump` filter dùng `vlan` thay đổi cách BPF tính offsets trong một số trường hợp; chỉ dùng khi biết tag thực sự có trong điểm nhìn.

### 8.3. Bond: logical device và physical members

Trên bonded interfaces, route có thể trả `bond0`, nhưng packet thực đi qua `eno1` hoặc `eno2` theo hashing/mode. Để tìm physical link có packet:

- Xem cấu hình bond/team qua công cụ hệ thống.
- Quan sát interface counters.
- Bắt `bond0` và một hoặc cả member có liên quan nếu được phép.
- Nhớ rằng **flow hash có thể cố định** vào một member khác với flow đối chứng.
- Khi switch port mirroring, cần mirror đúng member; không mặc định một port của LAG thấy tất cả.

Một physical member không thấy gói trong khi bond logical có traffic có thể là hành vi bình thường, không chứng minh packet bị mất.

### 8.4. Overlay VXLAN/GRE và encapsulation

```text
Pod A (inner packet)
10.42.1.5 -> 10.42.2.7, TCP 8080
       |
       v
VTEP / overlay encapsulation
Node A 192.0.2.10 -> Node B 192.0.2.11, UDP VXLAN (thường 4789)
       |
       v
Node B decapsulation -> Pod B TCP 8080
```

Bộ lọc `host 10.42.2.7 and tcp port 8080` ở physical uplink **có thể không match** vì outer packet đang là UDP giữa node IPs. Capture trước/ sau encapsulation hoặc filter đúng UDP overlay để quan sát. Tùy CNI, port và tunnel type có thể khác; không giả định mọi Kubernetes dùng VXLAN/4789.

### 8.5. Nhận diện tunnel từ gói

| Điểm bắt | Có thể thấy | Công cụ/bằng chứng cần ghép |
|---|---|---|
| Pod `eth0` | Inner source/destination, TCP/UDP ứng dụng | Pod route, CNI policy |
| Host-side veth/bridge | Inner traffic hoặc transformed data theo datapath | veth peer, bridge/TC/eBPF |
| Physical NIC node | Outer node↔node traffic VXLAN/GRE/IPsec/WireGuard | CNI/tunnel config, physical route |
| Remote node tunnel interface | Inner packet sau decapsulation | Tunnel metadata, CNI counters |
| Server Pod | Packet đã đến namespace đích | Listener/socket và app logs |

Nếu chỉ capture outer tunnel, **không kết luận đã thấy HTTP request bên trong**, nhất là khi tunnel được mã hóa.

## 9. VPN, IPsec, WireGuard: inner và outer là hai đường quan sát

Một người dùng kết nối tới API qua VPN:

```text
Ứng dụng
   |
   | Inner: 10.8.0.10 -> 10.30.0.25:443 TCP
   v
tun0 / wg0 / IPsec virtual path
   |
   | Outer: 192.0.2.10 -> VPN gateway 198.51.100.30
   | UDP/ESP hoặc giao thức encapsulation thực
   v
Physical eth0 -> Internet -> VPN gateway -> Backend
```

Nếu bắt ở `tun0`/`wg0`, có thể quan sát **inner IP/TCP**. Nếu bắt ở `eth0`, có thể chỉ thấy **outer encrypted VPN packets**, không thấy `10.30.0.25:443`. Bộ lọc `host 10.30.0.25 and tcp port 443` trên physical uplink sẽ không match outer packets.

### 9.1. Chọn điểm bắt theo câu hỏi

- **Ứng dụng có phát SYN tới backend qua VPN?** Bắt inner ở tunnel interface hoặc namespace ứng dụng.
- **Encrypted tunnel packets có rời máy không?** Bắt physical uplink với outer peer/protocol.
- **VPN gateway có decapsulate và forward không?** Bắt tunnel ingress và backend-side egress tại gateway.
- **Có mất reply chiều về không?** Bắt server egress, gateway return, client tunnel ingress.
- **MTU/PMTUD?** Ghi size, retransmission, ICMP/ICMPv6 Packet Too Big và overhead tunnel.

Không tự đổi MTU, route VPN hoặc disable encryption khi chưa xác định chặng lỗi.

### 9.2. Một lỗi thường gặp

```bash
# Sai ngữ cảnh nếu inner flow bị mã hóa ngoài eth0:
sudo tcpdump -ni eth0 'host 10.30.0.25 and tcp port 443'

# Đo gần ứng dụng, nếu VPN interface thực là wg0:
sudo tcpdump -ni wg0 'host 10.30.0.25 and tcp port 443'

# Đo outer path trên eth0 bằng peer gateway thực;
# filter ví dụ phải thay theo VPN deployment:
sudo tcpdump -ni eth0 'host 198.51.100.30'
```

Phép đo thứ hai và ba **trả lời hai câu hỏi khác nhau**. Một inner SYN xuất hiện ở `wg0` chưa chứng minh encrypted outer packet đã ra `eth0`; outer packet ra `eth0` cũng chưa chứng minh remote gateway đã chuyển inner packet tới backend.

## 10. Proxy, LB, NAT: phải bắt trên từng leg

### 10.1. Forward proxy: đích TCP thật là proxy

Giả định client dùng `HTTPS_PROXY=http://proxy.corp.example:3128`:

```text
Client                  Forward proxy                    Origin
  |                         |                                |
  | -- TCP A:3128 ---------> |                                |
  | -- CONNECT origin:443 -> |                                |
  | <- 200 Connection Established (nếu cho phép)             |
  |                         | -- TCP B:443 -----------------> |
  |                         |                                |
  | <== TLS bên trong tunnel (nếu proxy không intercept) ===> |
```

Nếu bắt `tcp port 443` trên client NIC, có thể **không thấy gì**, vì outer TCP connection của client tới proxy là port `3128`; HTTPS/TLS tới origin nằm **trong tunnel CONNECT**. Nếu proxy làm TLS interception, còn có hai TLS sessions độc lập.

Phép kiểm tra:

```bash
# Đọc remote/proxy thật trong log curl, không in secret ra báo cáo.
curl -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

Trong report, ghi **client→proxy** và **proxy→origin** là hai đoạn cần phép đo khác nhau, đặc biệt khi client nhận HTTP 502/504 từ proxy.

### 10.2. Reverse proxy/L7 LB: frontend và upstream là hai TCP connections

```text
Client                    Reverse proxy                   Backend
10.10.1.15                203.0.113.80                    10.30.0.25
     |                          |                                |
     | -- TCP/TLS A:443 -------> |                                |
     |                          | -- TCP/TLS B:8080 ------------> |
     |                          | <--- HTTP/gRPC response ------ |
     | <--- HTTP 200/502/504 --- |                                |
```

Nếu client nhận HTTP 502 và capture frontend TCP/TLS tốt, phải chuyển điểm bắt sang **proxy upstream interface/namespace**, đích `10.30.0.25:8080` thực. Không dùng capture TCP/443 ở laptop để quy chính xác backend đã RST hoặc TLS upstream lỗi.

### 10.3. NAT làm tuple không giống nhau ở hai bên

```text
Trước SNAT:
  10.10.1.15:51500 -> 203.0.113.80:443 TCP

Sau SNAT:
  198.51.100.25:62011 -> 203.0.113.80:443 TCP

Reply trước reverse NAT:
  203.0.113.80:443 -> 198.51.100.25:62011

Reply sau reverse NAT:
  203.0.113.80:443 -> 10.10.1.15:51500
```

Khi so PCAP hai phía NAT:

1. Lấy mapping từ firewall/conntrack/session table ở đúng owner.
2. Ghi original/reply 5-tuples và timestamp.
3. Dùng TCP seq/ACK, packet size, timing để hỗ trợ ghép.
4. Nếu proxy terminate TCP, **không** dùng TCP seq/ACK để ghép hai connection độc lập; dùng request/trace/connection IDs.

### 10.4. Bắt trước hay sau NAT trên cùng Linux?

Netfilter có nhiều hooks và priorities; packet capture tại interface Linux được thấy ở những thời điểm cụ thể của datapath, có thể khác theo bridge, tc/eBPF, XDP, routing hoặc offloading. Không có quy tắc đủ chính xác cho mọi hệ thống rằng:

> “Bắt `-i lan0` luôn thấy packet trước NAT, `-i wan0` luôn thấy packet sau NAT.”

Hãy **đọc tuple thực trong PCAP**, mapping NAT và vị trí hook/config của nền tảng. Nếu một filter ở wan0 dùng source `10.10.1.15` nhưng traffic đã SNAT thành `198.51.100.25`, bạn có thể bỏ sót mọi packet dù chúng đã được forward.

## 11. BPF capture filter và Wireshark display filter là hai thứ khác

### 11.1. Capture filter được áp trước khi lưu

Ví dụ tcpdump/libpcap BPF:

```bash
# Chỉ TCP 443 cho một IPv4 endpoint (sử dụng khi chắc endpoint là IP này).
sudo tcpdump -ni eth0 -c 100 \
  'host 203.0.113.80 and tcp port 443'

# Lọc DNS truyền thống trên UDP/TCP port 53.
sudo tcpdump -ni eth0 -c 100 \
  'udp port 53 or tcp port 53'

# TCP SYN không mang ACK, ví dụ xác định connect attempts.
sudo tcpdump -ni eth0 -c 100 \
  'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
```

Nếu filter capture **không match**, packet không được lưu và bạn không thể phục hồi nó từ file PCAP. Vì vậy phải xây dựng filter theo **IP family, port và điểm nhìn** thực, và để biên độ rộng vừa đủ ở giai đoạn khám phá.

### 11.2. Display filter dùng sau khi đã lưu

Trong Wireshark:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
dns
tls.handshake.type == 1
http.response.code >= 400
ip.addr == 203.0.113.80
ipv6.addr == 2001:db8:20::80
tcp.stream == 3
```

**Không** đưa `tcp.analysis.retransmission` hoặc `ip.addr == ...` trực tiếp vào `tcpdump` như capture BPF. Với `tshark`, `-f` thường biểu diễn capture filter, `-Y` biểu diễn display filter trên packets đã decode.

### 11.3. Sai filter có thể tạo “mất gói giả”

| Sai sót | Vì sao gây bỏ sót | Cách kiểm tra |
|---|---|---|
| Lọc IPv4 nhưng client chọn AAAA | Packet đi IPv6 | Kiểm tra DNS/client remote IP, capture `ip6` |
| Lọc origin IP trong khi client dùng proxy | TCP đích thật là proxy | Đọc proxy config/socket/verbose log |
| Lọc port 443 sau DNAT thành 8443 | Egress packet đổi destination port | Xem NAT mapping, filter cổng đúng phía |
| Lọc Pod IP trên physical VXLAN | Outer IP là node-to-node, UDP tunnel | Bắt inner ở Pod/tunnel hoặc outer đúng peer |
| Lọc `tcp` khi browser dùng HTTP/3 | QUIC dùng UDP/443 | Kiểm tra ALPN/protocol và filter UDP |
| Lọc `src host client` phía sau SNAT | Source đã bị đổi | Lấy tuple translated |
| Lọc `-Q out` ở server khi tìm SYN ingress | Sai chiều interface | Tạm bỏ `-Q` hoặc dùng `in` |
| Lọc TCP SYN khi kiểm tra HTTP/2 reused socket | Không có SYN mới | Bắt connection đã mở sớm hơn hoặc data packets |
| Lọc host đích kèm ICMP | ICMP từ router khác địa chỉ server | Cho ICMP/ICMPv6 vào filter riêng khi phù hợp |

### 11.4. Tránh lấy filter quá rộng làm default production

```bash
# Trên một host yên tĩnh/lab, chỉ in metadata 50 packet để tìm interface.
sudo tcpdump -ni any -c 50 -s 96 \
  'tcp or udp or icmp or icmp6'
```

Ngay cả với `-s 96`, packet metadata có thể lộ IP nội bộ, DNS names, SNI hoặc một phần payload; không có “capture tuyệt đối an toàn” khi chưa xét dữ liệu. Trên production tải cao, filter này vẫn có thể nhiều traffic; phải có quyền, thời lượng và phương án lưu trữ phù hợp.

## 12. Capture trước khi tái hiện: timestamp, snaplen và mất gói

### 12.1. Thu đủ hai phía và cùng cửa sổ

```text
09:10:00.000   Start capture at client
09:10:00.000   Start capture at firewall ingress
09:10:00.000   Start capture at firewall egress
09:10:00.000   Start capture at server
09:10:02.000   Trigger one approved request
09:10:05.000   Record client error/status
09:10:06.000   Stop all captures, collect counters
```

Đồng hồ giữa các máy có thể lệch; ghi UTC offset, NTP sync và độ chính xác timestamp. Nếu không đồng bộ, cần dùng TCP sequence, NAT mapping, request ID và các sự kiện phân biệt được để căn chỉnh; không giả định timestamp cách nhau vài millisecond chắc là gói cùng flow.

### 12.2. Chọn snaplen phù hợp

`tcpdump -s <N>` giới hạn số byte mỗi packet được lưu. `-s 0` thường yêu cầu capture full packet theo khả năng hiện đại, nhưng:

- **Full payload** có thể chứa cookie/token, DNS data, tài liệu nghiệp vụ hoặc dữ liệu cá nhân.
- Snaplen nhỏ hơn có thể đủ để đọc IP/TCP headers, nhưng sẽ thiếu TCP options hoặc tunnel/IPv6 extension headers nếu quá nhỏ.
- Với VXLAN/MPLS/encapsulation, overhead làm metadata trong inner packet xuất hiện sâu hơn; `-s 96` có thể không đủ để phân tích inner TCP.
- TLS handshake decode có thể cần nhiều byte hơn và có thể còn mã hóa; không thu full payload chỉ để tìm FIN/RST.

Một cách làm tốt là **bắt metadata trước**, tăng snaplen có phạm vi và được cấp phép khi mục tiêu chẩn đoán thật sự đòi hỏi.

### 12.3. Giới hạn thời lượng và số packet

```bash
# Cửa sổ ngắn, giới hạn 120 packet; ghi file để phân tích lại.
sudo tcpdump -ni eth0 -s 160 -c 120 \
  -w /tmp/flow-short.pcap \
  'host 203.0.113.80 and tcp port 443'

# Trên Linux có GNU timeout, một ví dụ chạy tối đa 20 giây.
sudo timeout 20 tcpdump -ni eth0 -s 160 \
  -w /tmp/flow-20s.pcap \
  'host 203.0.113.80 and tcp port 443'
```

Các đường dẫn `/tmp` chỉ minh họa. Thực tế phải lưu trong vị trí được cấp quyền, không ghi dữ liệu nhạy cảm ra thư mục chia sẻ hoặc máy cá nhân. Nếu không có `timeout`, sử dụng tính năng duration của công cụ có sẵn hoặc dừng thủ công theo quy trình.

### 12.4. Đọc packet drop counters của capture

Khi dừng `tcpdump`, công cụ thường hiển thị đại loại:

```text
120 packets captured
150 packets received by filter
20 packets dropped by kernel
```

Các bộ đếm có ý nghĩa cụ thể tùy OS/libpcap và không nhất thiết liên hệ đơn giản theo phép trừ. Nhưng nếu reported **packets dropped by kernel** tăng, PCAP có thể thiếu packet. Cần giảm lưu lượng, chọn filter/cửa sổ ngắn, buffer phù hợp và đối chiếu điểm capture khác.

**Không thấy SYN trong một PCAP đã drop nhiều packets không đủ để kết luận SYN chưa tới điểm đó.**

### 12.5. Ring buffers và khả năng truy hồi

Khi cần bắt sự cố không thường xuyên, công cụ có thể hỗ trợ rotation theo size/time. Việc duy trì capture liên tục phải tuân thủ bảo mật, dung lượng và quyền vận hành. Không tự bật long-running full payload capture trên toàn máy chỉ vì lỗi khó tái hiện.

Nếu dùng `dumpcap`/`tshark` hoặc hệ thống observability, ghi rõ **số packet drop, filter, interface ID, snaplen, thời gian bắt và policy retention** để kết quả có thể tái lập.

## 13. Offloading và chuyển tiếp tăng tốc: PCAP không phải dây mạng nguyên trạng

### 13.1. Checksum offloading

Ở outbound TCP, OS có thể đưa packet chưa hoàn thiện checksum cho NIC rồi **NIC mới tính checksum trên dây**. `tcpdump` trên host có thể hiển thị “bad TCP checksum” dù packet được gửi hoàn toàn hợp lệ.

```text
Host TCP stack: checksum chưa hoàn tất
        |
        v
tcpdump nhìn outbound packet
        |
        v
NIC tính checksum trước khi gửi ra dây
```

Không kết luận checksum corruption từ **mỗi cảnh báo checksum outbound trong PCAP local**. Đối chiếu capture ở thiết bị nhận hoặc offload settings do quản trị viên cung cấp. Không tắt checksum offload production chỉ để file trông đẹp.

### 13.2. GSO/TSO/GRO/LRO và “gói quá lớn”

| Cơ chế | Hiệu ứng có thể thấy tại capture host | Bẫy diễn giải |
|---|---|---|
| **TSO / GSO** | Outbound packet/segment lớn trước khi NIC/kernel phân mảnh thành wire segments | Tưởng frame MTU trên dây quá lớn |
| **GRO / LRO** | Inbound nhiều wire segments có thể được hợp nhất khi lên stack | Tưởng peer gửi một packet TCP rất lớn |
| **Checksum offload** | Outbound checksum chưa điền xong trong PCAP | Tưởng data bị hỏng trên đường |
| **VLAN stripping/insertion** | 802.1Q tag vắng hoặc xuất hiện khác ở host capture | Tưởng VLAN ID bị mất |
| **Flow/hardware offload** | Một phần forwarded traffic bypass hook capture dự kiến | Tưởng traffic không đi qua thiết bị |
| **XDP/eBPF early drop/redirect** | Packet có thể bị xử lý trước điểm libpcap đang bắt | Không thấy ở tcpdump không đồng nghĩa không tới NIC |

Nếu cần xác minh **wire behavior**, dùng capture ở peer, switch mirror hoặc điểm quan sát ngoài host phù hợp. Cần hiểu thiết bị mirror có thể bỏ packet khi quá tải và không tự chứng minh hoàn toàn không loss.

### 13.3. Bật/tắt offload không phải bước chẩn đoán mặc định

`ethtool -k` có thể đọc một số tính năng NIC trên Linux:

```bash
# Chỉ đọc offload capabilities/status, không thay cấu hình.
ethtool -k eth0
```

Việc **tắt TSO/GRO/checksum offload** có thể tăng CPU, giảm throughput và làm thay đổi timing của sự cố. Chỉ thực hiện trong lab hoặc canary đã được phê duyệt. Một capture đầu nhận và đầu gửi cùng flow thường hữu ích hơn một thay đổi NIC config tùy tiện.

## 14. VM, switch SPAN, TAP, SR-IOV và DPDK: sai tầng quan sát

### 14.1. Capture trong VM khác capture trên hypervisor

VM guest chỉ thấy traffic đến/đi qua **virtual NIC của guest** theo virtual switch policy. Capture trên host hypervisor ở uplink có thể thấy **outer tunnel traffic** hoặc traffic từ nhiều VMs. Không tự giả định một VM có thể promiscuous sniff toàn bộ vSwitch, hoặc một NIC vật lý nhận mọi gói của VLAN.

### 14.2. Switch mirror có giới hạn

SPAN/mirror session chỉ phản chiếu **những cổng, VLAN hoặc chiều được cấu hình**:

- Mirror chỉ port ingress có thể thiếu reply egress.
- Mirror một link của LAG có thể thiếu các flows qua member khác.
- Tốc độ mirror output thấp hơn tổng traffic có thể mất packet.
- Một số switch không mirror traffic đã bị hardware ACL drop tại vị trí trước/sau hook theo cách bạn mong.
- ERSPAN/remote mirror thêm encapsulation và có thể gây loss/jitter.

Cần ghi rõ **source ports, directions, VLAN selection, destination monitor port và counters** của mirror session.

### 14.3. SR-IOV/DPDK/userspace datapath

Với SR-IOV VF hoặc DPDK, packet có thể đi từ hardware queue tới userspace application và **không qua kernel network stack thông thường**. `tcpdump -i eth0` trên host không phải luôn thấy traffic của VF/DPDK app.

Điều tra theo datapath thực: NIC hardware counters, virtual function, vSwitch/OVS datapath, DPDK telemetry, application capture hoặc mirror có quyền. Đừng suy “client không gửi request” từ một kernel PCAP ở host khi flow bypass hoàn toàn host stack.

## 15. IPv4, IPv6, DNS và HTTP/3: chọn family/giao thức trước khi lọc

### 15.1. So IPv4 và IPv6 từ đúng nguồn

```bash
dig +short api.example.com. A
dig +short api.example.com. AAAA

curl -4 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health

curl -6 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

Nếu `curl -4` OK nhưng `curl -6` timeout, kiểm tra source IPv6, RA/NDP/default route, firewall IPv6, listener/VIP và đường về. Không xem `tcpdump -i eth0 'host 203.0.113.80'` là phép kiểm tra IPv6.

### 15.2. QUIC/HTTP/3 dùng UDP

Browser có thể thương lượng **HTTP/3 qua QUIC/UDP port 443**. Bắt chỉ `tcp port 443` không thấy ứng dụng, mặc dù kết nối QUIC hoạt động.

```bash
# Để quan sát cả TCP và UDP/443 trên một interface thực.
sudo tcpdump -ni eth0 -c 100 \
  'tcp port 443 or udp port 443'
```

Nếu QUIC hoạt động qua IPv6, cần xem `ip6`, UDP/443, QUIC connection IDs, handshake và network logs. QUIC có connection migration nên 5-tuple có thể thay đổi khi vẫn giữ một logical connection; không suy hai tuples luôn là hai sessions ứng dụng khác nhau.

### 15.3. DNS-over-HTTPS và DNS-over-TLS

Không thấy UDP/TCP 53 không chứng minh process không thực hiện name resolution. Một ứng dụng/browser có thể dùng:

- Local DNS cache hoặc `/etc/hosts`.
- DNS-over-TLS (thường TCP 853).
- DNS-over-HTTPS qua HTTPS/HTTP/2 hoặc HTTP/3 tới resolver.
- Resolver riêng của ứng dụng hoặc forward proxy làm origin DNS.

Cần xác định **resolver path thật**, không bắt DNS cổng 53 trên interface bất kỳ rồi kết luận DNS không được gọi.

## 16. Đọc đúng gói SYN, ACK, FIN, RST và retransmission theo vị trí

### 16.1. Các mẫu quan sát thường gặp

| Client capture | Gateway/firewall capture | Server capture | Giải thích ban đầu |
|---|---|---|---|
| Có SYN, không SYN-ACK | Chưa đo | Chưa đo | Chưa biết gói mất ở đâu |
| Có SYN | Ingress có, egress không | Không SYN | Cần phân biệt drop/routing/NAT/capture ở gateway |
| Có SYN | Ingress+egress có | Server không thấy | Kiểm tra chặng gateway→server hoặc sai filter |
| Có SYN, không reply | Firewall chiều đi có | Server có SYN, gửi SYN-ACK | Điều tra **đường về**, không chỉ request |
| Có RST | Firewall có RST | Server không gửi RST | Có thể middlebox/proxy phát reset; cần xác minh |
| TCP hoàn tất, TLS treo | TCP/TLS packets có | TLS endpoint nhận ClientHello | Kiểm tra TLS/MTU/inspection chứ không chỉ firewall SYN |
| Client nhận HTTP 502 | TCP/TLS frontend OK | Backend chưa rõ | Chuyển capture sang proxy→backend connection |
| Không thấy SYN khi app có request | Có socket ESTABLISHED | — | Có thể **connection reuse** hoặc capture bắt muộn |

### 16.2. Ví dụ một kết nối qua firewall

```text
Client capture C:
  09:00:01.000 C->S SYN
  09:00:02.000 C->S SYN retransmission

Firewall capture FI (inside):
  09:00:01.002 C->S SYN

Firewall capture FO (outside):
  Không có packet phù hợp trong window

Firewall decision log:
  09:00:01.003 DROP policy_id=demo-deny-44
  original tuple khớp C->S SYN
```

Đây là **bằng chứng mạnh** firewall drop SYN tại đoạn FI→FO nếu filter/interface/counters đều đã được xác minh và logs thuộc đúng flow. Nhưng nếu FO bắt nhầm interface hoặc packet sau NAT thay IP/port, không thể kết luận tương tự.

### 16.3. SYN-ACK mất trên đường về

```text
Client C:         SYN outbound, không thấy SYN-ACK
Firewall inside:  SYN inbound
Firewall outside: SYN outbound
Server:           nhận SYN, gửi SYN-ACK
Firewall outside: không thấy SYN-ACK (hoặc FW-B khác thấy)
```

Vì server đã gửi SYN-ACK, **không được nói firewall chặn SYN chiều đi** chỉ vì client timeout. Cần tra route từ server tới source **sau SNAT**, ECMP, firewall session/NAT owner và capture ở đường reply. Nếu SYN-ACK đi firewall khác không có state, đó có thể là asymmetric routing gây stateful drop.

### 16.4. RST và FIN không tự có nguồn gốc chắc chắn

Một RST có IP source của backend **không bảo đảm** backend application tạo reset: firewall/NAT/LB/proxy có thể gửi thay mặt peer. Capture hai phía của thiết bị nghi ngờ và logs. FIN thường biểu thị graceful close, RST là abort/reset; nhưng nguyên nhân nghiệp vụ/idle/drain cần xác minh bằng timing và request context.

### 16.5. TCP retransmission từ một PCAP có thể là giả

Khi bắt trên `-i any`, một forwarded packet có thể được thấy ở nhiều interfaces, tạo các frame giống nhau. Wireshark có thể báo retransmission/out-of-order dựa trên thứ tự nhìn và timestamp. Nếu đã nghi duplication do nhiều điểm capture, phân tách theo interface/point trước khi tính packet loss.

## 17. Quy trình chẩn đoán chuẩn theo mười bước

### Bước 1 — Ghi triệu chứng đúng tầng

Ví dụ: “Lúc 09:10 ICT, 8/20 lần GET `/health` từ Pod `orders-api` tới `api.example.com:443` báo connect timeout; request đối chứng từ host node thành công.” Ghi source, namespace, protocol, hostname, remote IP thực, request/attempt ID.

### Bước 2 — Xác định người tạo socket

Ứng dụng mở TCP/UDP trực tiếp hay qua forward proxy/sidecar? Có connection pool/reuse không? Dùng logs/`ss` hoặc tài liệu cấu hình do chủ hệ thống cung cấp. Đừng mặc định URL hostname là đích packet ở client.

### Bước 3 — Xác định network namespace của process

Nếu process chạy trong Pod/container, xác minh namespace và interface/route của **process**, không lấy `eth0` host để thay. Với VM, phân biệt guest vNIC và hypervisor; với DPDK, xác định userspace datapath.

### Bước 4 — Tìm interface/route và tunnel

`ip route get`, `ip -d link`, interface status/VRF, địa chỉ source và next hop. Nếu có bridge/veth, tunnel, VPN, overlay, ghi **inner vs outer** IPs và vị trí encapsulation.

### Bước 5 — Chọn đúng capture filter cho điểm nhìn

Lọc bằng tuple thực tại interface đó; dự phòng NAT, IPv4/IPv6, proxy port và HTTP/3/UDP. Nếu chưa biết, capture thăm dò ngắn `-i any` **trong đúng namespace**, rồi dùng interface cụ thể.

### Bước 6 — Đặt hai điểm bắt kề ranh giới nghi ngờ

Ví dụ client egress và gateway ingress, hoặc firewall ingress và egress, hoặc proxy upstream và backend ingress. Bắt **đồng thời**, trước lúc gửi request, với filter phù hợp từng phía.

### Bước 7 — Tái hiện một phép thử ít tác động

Dùng endpoint đọc/health được phép, cùng URL/SNI/port/family và timeout. Ghi exact start/end time, remote/local IP, HTTP/gRPC status và lỗi stderr. Không gửi hàng nghìn requests hay tắt firewall để tạo khác biệt.

### Bước 8 — Đọc PCAP và giới hạn của capture

Ghi có SYN/ACK/FIN/RST/data, timestamps, TCP stream, ICMP/ICMPv6 và NAT tuple. Kiểm tra capture drop, offload, snaplen, duplicated packets trên `any`, độ lệch đồng hồ và interface ID.

### Bước 9 — Bác bỏ hoặc giữ giả thuyết bằng điểm bắt tiếp theo

Nếu điểm A thấy packet nhưng B không, đừng tự động gán drop tại A. Kiểm tra route, NAT, interface, LB/bridge, policy logs rồi thêm điểm C nếu cần. Nếu backend có response nhưng client không, chuyển sang đường về và stateful session.

### Bước 10 — Kết luận và kiểm tra sau thay đổi

Báo cáo **đã quan sát** và **chưa xác minh**; chỉ đề xuất thay đổi đúng thiết bị/lớp khi đủ bằng chứng. Sau khắc phục, đo lại TCP/TLS/HTTP/gRPC và kết quả nghiệp vụ, không chỉ “ping OK”.

## 18. Bảy tình huống thực hành

### Tình huống A — Bắt sai interface trên server có hai NIC

**Triệu chứng:** Backend có `eth0` (management) và `eth1` (data). Client gọi `10.30.0.25:8443`, server log xác nhận request đã tới nhưng `tcpdump -i eth0` không thấy packet.

**Phép thử:** Chạy `ip -4 route get 10.10.1.15` trên server để hiểu reply, kiểm tra local address/bind, `ss -ltnp`, và capture đúng `eth1` cho tuple thực. Với traffic ingress, local destination/interface là tín hiệu quan trọng; route reply không phải lúc nào cũng cho biết interface SYN ingress.

**Kết luận:** “Không thấy trên eth0” là điều có thể xảy ra khi traffic vào eth1. Không suy rằng client không gửi request; xác định interface data bằng capture/counters.

### Tình huống B — Pod gọi API nhưng host tcpdump -i eth0 trống

**Triệu chứng:** Pod `10.42.5.17` báo TCP timeout; node capture `eth0` với filter Pod IP không có packet. Pod có route qua CNI và node egress dùng `ens192` sau SNAT.

**Phép thử:**

1. Trong Pod hoặc netns, xem `ip -br address` và `ip route get`.
2. Xem host-side veth/CNI datapath hoặc node flow logs được cấp quyền.
3. Capture trên node egress `ens192` với **source sau SNAT**, không lọc Pod IP cố định.
4. Nếu dùng overlay, bắt outer tunnel và inner ở Pod để đối chiếu.

**Kết luận:** Host eth0 không chứng minh packet không rời Pod. Cần đúng namespace, interface và NAT mapping.

### Tình huống C — Forward proxy làm filter HTTPS port 443 ở client sai

**Triệu chứng:** Ứng dụng dùng `HTTPS_PROXY=http://proxy.corp.example:3128`, `tcpdump -i eth0 'tcp port 443'` không thấy traffic khi thực hiện HTTPS.

**Phân tích:** Client mở TCP tới proxy port 3128, không nhất thiết tới origin port 443. HTTP CONNECT và TLS tunnel nằm trong connection đó. Nếu proxy tạo upstream connection mới, phải đo trên máy proxy.

**Phép thử:** Xem socket remote IP/port và `curl -v` (che credentials); bắt `host <proxy-ip> and tcp port 3128` ở client, rồi ghép proxy logs với upstream TCP/443. Không quy lỗi DNS origin khi client chưa tự làm origin DNS.

### Tình huống D — VXLAN làm physical NIC không thấy Pod TCP

**Triệu chứng:** Pod A gọi Pod B TCP 8080, Pod A capture có request, node uplink chỉ thấy UDP 4789 giữa node IPs.

**Phân tích:** Traffic được encapsulate vào VXLAN; filter `host <pod-b-ip> and tcp port 8080` trên physical NIC bỏ qua outer UDP header.

**Phép thử:** Bắt Pod/veth/tunnel interface cho inner traffic; bắt node uplink cho outer node-to-node UDP, so timestamps và tunnel endpoints. Xem capture remote node sau decapsulation. Không gọi “TCP 8080 không rời node” chỉ vì uplink chỉ hiện UDP.

### Tình huống E — Hai phía firewall không thấy cùng source IP

**Triệu chứng:** Capture inside thấy `10.10.1.15:51500→203.0.113.80:443`; capture outside thấy `198.51.100.25:62011→203.0.113.80:443`. Người điều tra nói đó là hai clients khác nhau.

**Phân tích:** Đây có thể là **cùng flow sau SNAT**, phải đối chiếu mapping/conntrack và TCP timing/sequence. Source IP/port khác là điều dự kiến. Nếu không có mapping, chỉ nên nói “có khả năng tương ứng”, không ghép chắc.

**Phép thử:** Lấy original/reply tuples, timestamp và interface ở NAT gateway; kiểm tra reply reverse translation. Không chỉ lọc source IP private ở outside.

### Tình huống F — tcpdump -i any tạo packet “trùng” và báo retransmission giả

**Triệu chứng:** Trên node forward traffic, PCAP từ `-i any` có một packet TCP xuất hiện hai lần gần như cùng thời điểm; Wireshark phân loại một bản là retransmission. Nhưng client/server không ghi nhận loss.

**Phân tích:** `any` có thể quan sát packet ở **hai interfaces/hook khác nhau** trong cùng namespace. Hãy tách theo interface metadata, 5-tuple, TCP sequence, timestamp và capture một interface cụ thể. Nếu chỉ một duplicate do điểm bắt, không kết luận TCP peer thực sự retransmit.

**Phép thử:** Bắt đồng thời trên veth host-side và NIC egress riêng; kiểm tra có đúng hai điểm nhìn. Với NAT/proxy, tuple/sequence có thể thay đổi nên ghép theo mapping/log.

### Tình huống G — VPN chỉ thấy lưu lượng outer, TLS “biến mất”

**Triệu chứng:** User gọi HTTPS backend private qua WireGuard. Capture `wg0` thấy TCP đến `10.30.0.25:443`, capture `eth0` chỉ thấy UDP packets tới VPN gateway.

**Phân tích:** Đây là hành vi dự kiến: `wg0` thấy **inner TCP**, `eth0` thấy **outer encrypted tunnel**. Không có TCP 443 trên physical NIC không chứng minh ứng dụng chưa gửi.

**Phép thử:** So inner SYN và outer encrypted packets theo cửa sổ thời gian; kiểm tra đầu gateway sau decapsulation và đường reply. Nếu TLS bị treo chỉ với payload lớn, tiếp tục xem MTU/PMTUD/ICMP chứ không đổi backend certificate theo phỏng đoán.

## 19. Mẫu bảng bằng chứng từng điểm quan sát

Một bảng kết quả giả định:

| Điểm | Namespace/interface | Địa chỉ tại điểm bắt | Quan sát | Diễn giải |
|---|---|---|---|---|
| C0 | Pod netns `eth0` | `10.42.5.17:51500→203.0.113.80:443` | SYN thấy lúc 09:10:01 | Pod đã cố gửi SYN |
| C1 | Host node veth | Cùng inner tuple | SYN thấy | Qua đầu Pod veth |
| C2 | Node egress `ens192` | `198.51.100.25:62011→203.0.113.80:443` | SYN thấy | SNAT và gửi ra node theo capture |
| C3 | Firewall ingress | Tuple sau SNAT | SYN thấy | Gói tới firewall |
| C4 | Firewall egress | Tuple sau NAT | Không thấy | Chưa rõ: policy, route, filter, offload |
| C5 | Backend ingress | Chưa có | Chưa thu | Không thể khẳng định backend không nhận |
| R1 | Firewall reply | Chưa thu | Chưa rõ | Chưa biết đường về |

**Đánh giá:** Có chứng cứ gói đến C3. Chưa đủ để nói C3 đã drop vì C4 không thấy; cần log chính sách, interface egress thực, NAT/route và capture loss. Không được kết luận “backend không nhận” chỉ vì C5 chưa thu.

### 19.1. Thang phân loại kết quả

- **PASS/SEEN:** Packet hoặc event cùng flow được quan sát tại điểm đo, có timestamp.
- **NOT SEEN WITH VALID CAPTURE:** Không thấy sau khi đã kiểm tra interface, thời gian, filter, namespace và drop counters.
- **UNKNOWN:** Chưa thu/không đủ dữ liệu để quyết định.
- **EXPECTED ONLY:** Theo sơ đồ hoặc route config, nhưng chưa có packet.
- **INFERRED:** Giả thuyết nối nhiều dữ kiện, chưa được xác nhận trực tiếp.

Khi báo cáo, tránh viết `DROP` cho trường hợp chỉ có **NOT SEEN**. `DROP` là quyết định/policy cần bằng chứng riêng nếu muốn quy tác nhân.

## 20. Mẫu báo cáo sự cố về lựa chọn điểm bắt gói

```text
INCIDENT ID             : PCAP-DEMO-002
Mô tả                   : Pod không gọi được API sau khi thay đổi egress policy
Thời gian               : 2026-12-08 09:10–09:20 ICT (UTC+07:00)
Nguồn ứng dụng          : Pod orders-api, namespace orders, node A
Network namespace      : Đã xác minh netns thuộc Pod; PID lưu trong ticket
Source IP:port           : 10.42.5.17:51500 (tại Pod)
Destination hostname    : api.example.com, GET /health
Destination IP:port      : 203.0.113.80:443, TCP IPv4
Proxy/sidecar            : Không quan sát explicit proxy; CNI datapath có kiểm tra
Pod route               : eth0 -> CNI/node egress (đã đọc trong Pod)
Node egress interface   : ens192, không phải eth0 management
NAT mapping             : 10.42.5.17:51500 -> 198.51.100.25:62011
Captures                : Pod eth0, node veth, node ens192, FW ingress/egress
Capture filter          : Ghi riêng pre/post NAT; 20 giây, metadata snaplen
Capture loss            : Không có drop counters báo loss ở các phiên liên quan
Observed P0/P1          : SYN cùng TCP flow ở Pod eth0 và node veth
Observed P2/P3          : SYN sau NAT ở node ens192 và FW ingress
Observed P4             : Không thấy SYN tại FW egress (đã kiểm tra interface)
FW rule/event           : Chưa có — chưa kết luận policy drop
Backend ingress         : Chưa được thu — không suy đoán
Client outcome          : TCP connect timeout; TLS chưa bắt đầu
Giả thuyết              : Lỗi forwarding/policy giữa FW ingress và egress
Kế hoạch xác minh       : Tra policy log/rule/counters, route egress, NAT mapping
                         và xác nhận capture path trên FW
Không thực hiện         : Không đổi CNI, firewall, DNS hoặc flush conntrack
Kết quả cần sau xử lý   : SYN qua FW, SYN-ACK về Pod, TCP/TLS/HTTP OK
An toàn dữ liệu         : PCAP/log được giới hạn thời gian và che identifiers
```

### 20.1. Dữ liệu tối thiểu đi cùng mỗi PCAP

Khi bàn giao PCAP cho nhóm khác, gửi metadata:

| Trường | Ví dụ |
|---|---|
| Điểm bắt | Node A, namespace host, interface `ens192` |
| Mạng/zone | Egress phía ngoài CNI, trước firewall |
| Thời gian | UTC/ICT offset, start–end, clock sync status |
| Bộ lọc | `host 203.0.113.80 and tcp port 443` |
| Snaplen | 160 byte; đủ IP/TCP metadata theo flow này |
| Packet loss | Counter của tcpdump/libpcap, ghi cả chưa biết |
| NAT mapping | Original/translated tuples và session ID |
| Đặc điểm datapath | SNAT, overlay tunnel, eBPF/offload nếu có |
| Dữ liệu nhạy cảm | Bản đã redact/giới hạn truy cập |
| Request reference | Request/attempt ID, timestamp, outcome |

PCAP **không tự mang toàn bộ bối cảnh**. Một file tên `capture.pcap` không cho người đọc biết đang là Pod veth hay switch mirror, có translation hay đã loại bỏ payload.

## 21. Những sai lầm phổ biến

- **“tcpdump -i any thấy toàn bộ mạng.”** Nó thường chỉ bao phủ interface có thể capture trong **namespace hiện tại**.
- **“Không thấy SYN thì ứng dụng không gửi.”** Có thể bắt muộn, reused socket, sai interface, sai filter hoặc proxy.
- **“Bắt trên eth0 là đúng vì máy có eth0.”** Process có thể dùng NIC/namespace/route khác.
- **“Host eth0 và Pod eth0 là một.”** Hai interfaces có tên trùng nhưng ở hai namespaces.
- **“ip netns list rỗng nghĩa không có container netns.”** Runtime-created namespaces có thể không có tên `ip netns`.
- **“Route lookup bằng shell host đúng cho socket trong Pod.”** Source/policy/CNI khác nhau.
- **“In/out chính là request/response.”** Chiều giao diện phụ thuộc điểm bắt; request trên firewall có cả in và out.
- **“Bắt -Q out không thấy SYN-ACK trên server tức server không trả lời.”** SYN-ACK thường out trên server, nhưng còn phụ thuộc interface và hỗ trợ `-Q`.
- **“Một packet xuất hiện hai lần trên -i any là retransmission.”** Có thể là hai lần nhìn tại veth/bridge.
- **“Không thấy TCP backend trên NIC physical có nghĩa packet không rời node.”** Inner TCP có thể được VXLAN/ESP/WireGuard encapsulate.
- **“Không thấy VLAN tag nghĩa frame không thuộc VLAN.”** VLAN offload/capture link type có thể ẩn tag.
- **“PCAP bad checksum outbound chứng minh packet trên dây hỏng.”** Có thể là checksum offloading.
- **“Một TCP segment khổng lồ trong host PCAP chứng minh vượt MTU.”** Có thể do TSO/GSO/GRO.
- **“Firewall ingress có packet, egress không có nên chắc firewall DROP.”** Cần kiểm tra route, NAT, interface, offload và policy logs.
- **“Giữ nguyên capture filter hai phía NAT.”** IP/port đã bị translation, phải điều chỉnh filter theo point.
- **“Capture frontend proxy đủ để biết upstream reset.”** Proxy có hai TCP connections độc lập.
- **“DNS query luôn ở UDP/53.”** Cache, DoH/DoT/proxy resolver có thể khác.
- **“Client HTTPS luôn dùng TCP 443.”** HTTP/3/QUIC có thể dùng UDP 443.
- **“Một PCAP không có packet nghĩa không có traffic.”** Capture drop, snaplen/filter và time window có thể che.
- **“Thấy HTTP 200 headers thì backend/stream hoàn tất.”** Response có thể bị cắt hoặc gRPC trailer non-OK.
- **“Bắt full payload trên production là vô hại.”** PCAP có thể lộ secrets, token và thông tin người dùng.
- **“Tắt offload, mở promiscuous, sửa route/firewall để kiểm tra ngay.”** Những thay đổi này có thể ảnh hưởng dịch vụ và làm mất bằng chứng.
- **“Một interface mirror thấy mọi flow trên LAG.”** Mirror scope và hashing có thể khiến traffic nằm trên member khác.
- **“Một file từ một điểm chứng minh nơi packet rơi.”** Cần điểm đo thứ hai và, khi cần, logs từ thiết bị giữa hai điểm.

## 22. Bài tập tự đánh giá

### Bài tập 1 — Đúng interface nhưng sai namespace?

Một Pod có `eth0` và một node cũng có `eth0`. `tcpdump -i eth0` trên node không thấy Pod TCP SYN, trong Pod ứng dụng báo connect timeout. Có thể kết luận Pod chưa gửi SYN không?

**Đáp án:** Chưa. Host và Pod ở network namespaces khác; phải kiểm tra đúng Pod `eth0`/veth host-side, CNI path và node egress interface thực, cùng filter sau NAT. Không dùng trùng tên interface để suy cùng điểm bắt.

### Bài tập 2 — -i any có bắt mọi Pod không?

Quản trị viên chạy `tcpdump -i any` trên host và không thấy một Pod gửi TCP, nhưng CNI flow logs chứng minh Pod đã gửi packet. Tại sao?

**Đáp án:** `any` chỉ quan sát interfaces/hook được hỗ trợ trong **host network namespace**, không tự đi vào mọi Pod netns hoặc userspace/hardware datapath. Traffic có thể bị xử lý ở CNI eBPF, tunnel hoặc interfaces khác trước khi tới điểm libpcap.

### Bài tập 3 — Chiều “out” ở firewall là gì?

SYN từ client đi qua firewall và đến server. Packet có thể đồng thời là “in” hay “out” đối với firewall không?

**Đáp án:** Có; **in** tại interface phía client và **out** tại interface phía server. Direction phụ thuộc interface/điểm đo, không phải toàn bộ request được gắn một chiều.

### Bài tập 4 — Proxy khiến bộ lọc sai

Client dùng proxy TCP/3128; filter `tcp port 443` tại client không thấy traffic. Cần kiểm tra gì?

**Đáp án:** Đọc proxy environment và socket remote; client có thể chỉ mở TCP tới proxy port 3128 và gửi CONNECT origin:443. Bắt client↔proxy rồi lấy log/capture proxy↔origin; không mặc định client nối thẳng tới origin.

### Bài tập 5 — NAT mapping thay source

Một capture inside có source `10.10.1.15:51500`, outside có source `198.51.100.25:62011`. Đó là hai flows khác nhau?

**Đáp án:** Có thể là **cùng flow sau SNAT**. Cần original/reply tuples trong NAT session, timestamps, sequence/ACK hỗ trợ; không suy hai flows chỉ vì địa chỉ nguồn khác.

### Bài tập 6 — VXLAN trên physical NIC

Pod A gửi TCP 8080 tới Pod B; uplink chỉ có UDP 4789 giữa node IPs. Vì sao filter `tcp port 8080` trên uplink trống?

**Đáp án:** Inner TCP được VXLAN encapsulate vào outer UDP node-to-node; cần bắt trong Pod/veth/tunnel cho inner hoặc dùng filter outer UDP/port theo CNI, sau đó đối chiếu remote node decapsulation.

### Bài tập 7 — Hai bản của cùng packet trên any

Wireshark gắn nhãn retransmission khi packet xuất hiện hai lần trên capture `-i any` nhưng chỉ cách nhau vài microsecond. Bạn nên làm gì?

**Đáp án:** Kiểm tra interface/packet metadata và khả năng cùng một forwarded packet được thấy ở veth và bridge/NIC. Bắt trên một interface cụ thể, so TCP seq, thời gian và ACK trước khi kết luận peer retransmit thật.

### Bài tập 8 — VPN inner/outer

Capture `wg0` có TCP 443 tới backend private; capture `eth0` chỉ thấy UDP đến VPN gateway. Mạng có đang chặn TCP 443 trên eth0 không?

**Đáp án:** Không thể suy vậy. Khi VPN encapsulate traffic, physical NIC mang outer UDP encrypted, còn TCP private chỉ thấy trên tunnel/inner point. Cần bắt phía gateway và theo chiều reply để xác minh.

### Bài tập 9 — RST với source IP server

Client nhận RST có source IP backend, nhưng backend capture không ghi đã gửi RST. Điều gì phải kiểm tra?

**Đáp án:** Middlebox/LB/firewall có thể phát RST thay flow; cũng có thể capture tại backend thiếu packet. Thu capture hai phía của thiết bị, đọc NAT/session logs và xác minh timestamp/tuple trước khi quy backend là nguồn RST.

### Bài tập 10 — Không thấy packet ở firewall egress

Capture P1 firewall ingress có SYN, P2 firewall egress không có SYN; không có rule log. Có thể kết luận firewall drop theo policy không?

**Đáp án:** Chưa. Cần kiểm tra route egress thật, interface khác, DNAT/changed tuple, filter, local delivery, offload, missing logs/counters, capture loss. Chỉ khi có bằng chứng drop cùng flow và điểm quan sát hợp lệ mới kết luận.

### Bài tập 11 — Không thấy DNS/53

Trong PCAP client không có traffic UDP/53 nhưng trình duyệt vẫn phân giải hostname. DNS có bị bỏ qua không?

**Đáp án:** Chưa. Có thể dùng cache, hosts, DoH/DoT, resolver library hoặc proxy thực hiện origin DNS. Kiểm tra resolver của ứng dụng và điểm lưu traffic; đừng coi port 53 là phương thức duy nhất.

### Bài tập 12 — Checksum “bad” outbound

`tcpdump` trên host báo TCP checksum invalid outbound nhưng peer nhận request bình thường. Tình huống gì thường gây ra?

**Đáp án:** Checksum offloading có thể làm capture thấy checksum chưa được NIC hoàn thiện. Kiểm tra NIC features/capture ở peer, không tắt offload production hoặc kết luận packet hỏng chỉ từ cảnh báo này.

### Bài tập 13 — Đo HTTP/3 bằng TCP capture

Browser dùng HTTP/3/QUIC tới VIP. Bạn bắt `tcp port 443` và không thấy packet. Có phải browser không gửi?

**Đáp án:** Chưa. HTTP/3 chạy trên QUIC/UDP; cần xác định protocol thật và lọc UDP/443 hoặc dùng QUIC-aware logs/capture, đồng thời xét IPv4/IPv6.

### Bài tập 14 — Gói không có SYN trong capture

Một HTTP/2 request được gửi sau khi kết nối mở sẵn 10 phút. PCAP bắt đầu ngay lúc request; không có SYN nhưng có TLS application data. Điều này chứng tỏ gì?

**Đáp án:** Request có thể sử dụng **connection đã established**; không cần SYN mới. Cần xác định socket/connection ID, stream và thời điểm capture; không gán lỗi “TCP không connect” vì không thấy SYN.

---

**Ghi nhớ:** Trước khi chọn lệnh `tcpdump`, hãy trả lời lần lượt: **(1) Process nào phát request và ở network namespace nào? (2) Nó thực sự nói chuyện với IP:port nào — origin, proxy hay sidecar? (3) Route/policy chọn interface, source và next hop nào? (4) Ở điểm bắt đó, packet là ingress hay egress, inner hay outer tunnel, trước hay sau NAT? (5) Capture filter, thời gian và offloading có khiến dữ liệu bị thiếu/trùng không? (6) Điểm bắt thứ hai nào có thể xác minh gói đã qua hoặc bị rơi?**. Chỉ từ các điểm nhìn đúng và bằng chứng hai chiều, ta mới khoanh vùng nguyên nhân DNS, IP, routing, TCP, TLS hoặc HTTP/gRPC mà không thay cấu hình theo phỏng đoán.

