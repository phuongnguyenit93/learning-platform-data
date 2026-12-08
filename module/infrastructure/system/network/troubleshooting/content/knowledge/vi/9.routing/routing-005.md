# Đánh giá định tuyến bất đối xứng và đường phản hồi qua thiết bị khác

Một ứng dụng nội bộ gửi kết nối TCP đến máy chủ: phía máy chủ nhìn thấy gói `SYN`, nhưng phía máy khách không nhận được `SYN-ACK` và kết nối hết thời gian chờ. Kiểm tra chiều đi cho thấy các router đều có route và interface hoạt động. Một nguyên nhân có thể là **gói phản hồi đã đi theo tuyến khác, qua một firewall không có trạng thái phiên**, nên bị loại bỏ. Tuy nhiên, **định tuyến bất đối xứng tự nó không đồng nghĩa với sự cố**: trong mạng IP, tuyến đi và tuyến về không bắt buộc giống nhau, và nhiều mạng vận hành bất đối xứng bình thường.

Bài học thuộc chương **Định tuyến** của mô-đun **NETWORK_TROUBLESHOOTING**. Nội dung hướng dẫn đánh giá *asymmetric routing* bằng cách xác định hai luồng thực tế, đọc route và chính sách định tuyến, đo TCP/ICMP có kiểm soát, phân tích gói và log trên từng điểm quan sát. Mục tiêu là tìm chính xác nơi gói bị mất hoặc bị từ chối, thay vì tùy tiện đổi metric, tắt firewall hay ép hai chiều dùng cùng gateway.

## 1. Định tuyến bất đối xứng là gì?

Định tuyến bất đối xứng (*asymmetric routing*) xảy ra khi các gói của một giao dịch truyền từ **A → B** qua một tập thiết bị/đường đi khác với các gói **B → A**. Hai đường đi có thể khác ở một đoạn hoặc hoàn toàn khác nhau. Internet, WAN đa nhà mạng, mạng dùng ECMP, policy-based routing, VPN, load balancer và các cụm router/firewall đều có thể tạo ra hiện tượng này.

Ví dụ minh họa:

~~~mermaid
flowchart LR
    C["Client\n10.10.10.50"] -->|"1. SYN A → B"| FA["Firewall A"]
    FA -->|"2. SYN"| S["Server\n10.30.40.20:443"]
    S -->|"3. SYN-ACK B → A"| FB["Firewall B"]
    FB -->|"4. Phản hồi nếu được phép"| C
~~~

Trong sơ đồ, chiều đi từ client tới server đi qua **Firewall A**, chiều về đi qua **Firewall B**. Nếu cả hai đều chỉ làm IP forwarding/stateless filtering và có route hợp lệ, thiết kế có thể hoạt động. Nếu Firewall B chỉ cho phép gói thuộc phiên được nó theo dõi, nhưng gói `SYN` ban đầu chỉ đi qua Firewall A và hai firewall không đồng bộ trạng thái, Firewall B **có thể** loại `SYN-ACK` vì không nhận ra phiên.

Hãy tách ba câu hỏi:

1. **Có bất đối xứng thật không?** Chứng minh đường đi và đường về của **cùng luồng** khác nhau bằng route, capture hoặc log tại đúng thời điểm.
2. **Bất đối xứng có gây lỗi không?** Xác định thiết bị nào cần nhìn thấy cả hai chiều, hoặc có giới hạn về đường về, NAT, ACL, reverse-path filtering.
3. **Gói bị mất ở đâu?** Chỉ ra điểm có bằng chứng gói đi vào nhưng không đi ra, hoặc có log drop/deny phù hợp, thay vì kết luận từ một traceroute.

### Bất đối xứng khác với mất route chiều về

| Tình trạng | Mô tả | Hệ quả có thể quan sát |
| --- | --- | --- |
| **Đường đi và về khác nhau nhưng đều hợp lệ** | A → B qua R1, B → A qua R2; router/firewall hỗ trợ thiết kế | Giao dịch hoàn tất bình thường |
| **Thiếu đường về** | Server hoặc router gần server không có route tới địa chỉ nguồn của client | Gói phản hồi không gửi được hoặc đi vào default route sai |
| **Có đường về nhưng bị lọc** | Phản hồi qua firewall không có state, ACL, uRPF/rp_filter hoặc policy không cho phép | Gói bị drop/reject trước khi tới client |
| **NAT không tương thích với đường về** | Gói đi qua thiết bị SNAT, phản hồi quay về thiết bị khác không có mapping | Phiên có thể thất bại mặc dù địa chỉ đích ban đầu đúng |
| **Bất đối xứng theo một số luồng** | ECMP/PBR/đa WAN khiến các flow 5-tuple khác nhau dùng next hop khác nhau | Lỗi khó lặp lại, chỉ một số kết nối hoặc nguồn/cổng bị ảnh hưởng |

Không dùng cụm «routing bất đối xứng gây lỗi» nếu chưa xác định **cơ chế cụ thể** làm gói bị mất.

## 2. Phải đánh giá hai hướng riêng biệt

Một phiên TCP từ client `10.10.10.50:51432` đến server `10.30.40.20:443` có thể được nhận diện ban đầu qua **5-tuple**:

~~~text
Protocol: TCP
Chiều đi:  src=10.10.10.50:51432  dst=10.30.40.20:443
Chiều về:  src=10.30.40.20:443   dst=10.10.10.50:51432
~~~

Nếu NAT hoặc proxy tham gia, các địa chỉ/cổng tại một số điểm sẽ khác; phải đối chiếu bảng dịch NAT, log hoặc request ID để ghép đúng hai hướng.

~~~mermaid
flowchart TD
    A["Ghi IP nguồn/đích, port, protocol, timestamp"] --> B["Chiều đi: A → B"]
    A --> C["Chiều về: B → A"]
    B --> D["Xác nhận next hop, interface và thiết bị đi qua"]
    C --> E["Xác nhận next hop, interface và thiết bị đi qua"]
    D --> F["Đối chiếu hai đường + trạng thái firewall/NAT"]
    E --> F
    F --> G["Tìm điểm có drop hoặc gói không quay về"]
~~~

**Đường đi là quyết định tại mỗi hop**, không phải một thuộc tính duy nhất của client. Router thứ hai có thể có route hoặc policy khác router thứ nhất. Khi đánh giá server hồi đáp, cần tra cứu route **tại server và từng gateway chiều về** tới IP nguồn mà server **thực sự nhìn thấy**, không nhất thiết là IP gốc của client trước NAT.

### Bảng theo dấu một phiên

| Điểm đo | SYN chiều đi | SYN-ACK chiều về | Điều có thể suy ra |
| --- | --- | --- | --- |
| Client | Thấy phát SYN | Không thấy SYN-ACK | Kết nối chưa hoàn tất ở client; chưa xác định nơi rơi |
| Firewall A | Thấy SYN vào và ra | Có thể không thấy SYN-ACK | Đường đi qua A; chưa chứng minh chiều về đã rơi |
| Server | Thấy SYN vào và phát SYN-ACK | N/A tại cùng điểm | Server nhận yêu cầu tạo TCP và đã cố gửi phản hồi |
| Firewall B | Có thể không thấy SYN | Thấy SYN-ACK vào; log `invalid-state/drop` | Bằng chứng phản hồi đi qua B và có thể bị stateful policy chặn |
| Client sau thay đổi có kiểm soát | Thấy SYN phát | Thấy SYN-ACK và gửi ACK | Bắt tay TCP hoàn tất; vẫn cần kiểm tra TLS/HTTP |

Bảng trên là **một tình huống giả định**, không phải hành vi mặc định của mọi firewall. Có thiết bị cho phép luồng bất đối xứng theo policy, chia sẻ state giữa các node HA, hoặc xử lý return traffic ở tầng khác. Cần đọc đúng log và tài liệu vận hành của nền tảng.

## 3. Vì sao các thiết bị xử lý bất đối xứng khác nhau?

### 3.1. Router thuần và ACL không trạng thái

Router định tuyến IP thường quyết định next hop từ bảng định tuyến tại thời điểm gói đi qua. Nó không cần thấy cả hai chiều một TCP session để forward một gói hợp lệ. ACL tĩnh có thể xét IP, cổng hoặc protocol; nếu policy cho phép cả chiều đi và chiều về, đường bất đối xứng vẫn hoạt động.

Tuy nhiên, một ACL chỉ cho TCP SYN từ client mà quên cho gói trả về, hoặc chính sách anti-spoofing trên một interface không phù hợp, vẫn có thể gây lỗi. Vì vậy **stateless không đồng nghĩa luôn cho phép**.

### 3.2. Stateful firewall và connection tracking

Firewall stateful thường theo dõi phiên TCP/UDP theo địa chỉ, cổng, trạng thái và timeout. Một thiết bị chỉ nhìn thấy `SYN-ACK` của phiên do thiết bị khác thấy `SYN` có thể đánh giá packet không thuộc phiên hợp lệ. Biểu hiện có thể là log `out-of-state`, `invalid connection`, `no session`, `TCP state violation` hoặc mã khác tùy hãng.

Nếu dùng cụm firewall HA, cần phân biệt **state synchronization**, **session ownership**, **đường dataplane** và chế độ failover. Có đồng bộ state không bảo đảm mọi kiểu forwarding bất đối xứng đều được hỗ trợ: hash chọn node, NAT, zone, phiên bản phần mềm và chính sách vẫn ảnh hưởng.

### 3.3. NAT làm địa chỉ trên đường về thay đổi

Giả sử client nội bộ `10.10.10.50` gửi tới một dịch vụ công cộng qua Firewall A:

~~~text
Client 10.10.10.50:51432
       |
       v
Firewall A SNAT: 198.51.100.17:62000  ---> Internet server 203.0.113.20:443
                                               |
                                               v
                                    SYN-ACK gửi về 198.51.100.17:62000
                                               |
                                               v
                              Return path có thể tới Firewall B
~~~

Địa chỉ `198.51.100.0/24` và `203.0.113.0/24` là dải tài liệu. Nếu Firewall B nhận phản hồi mà không nắm mapping `198.51.100.17:62000 ↔ 10.10.10.50:51432`, nó có thể không biết chuyển gói tới client nào, hoặc drop do chính sách/state. Trường hợp gateway sử dụng IP công cộng theo kiểu floating/cluster, cần kiểm tra kiến trúc HA/NAT thực tế trước khi đưa ra kết luận.

**Câu hỏi mấu chốt:** địa chỉ nguồn mà server thấy **sau NAT** là gì, và route tới địa chỉ đó dẫn gói phản hồi qua thiết bị nào? Một kết quả `ip route get` ở client đối với IP public không trả lời được câu hỏi đường về sau SNAT.

### 3.4. Reverse Path Forwarding (RPF)

Cơ chế kiểm tra đường ngược có thể loại gói nếu interface nhận gói không phù hợp với route tới **IP nguồn của gói**:

- **Strict RPF:** thường yêu cầu đường tốt nhất trở về nguồn đi qua chính interface nhận. Trong mạng đa đường bất đối xứng, yêu cầu này có thể gây drop ngay cả khi gói là hợp lệ.
- **Loose RPF:** thường chỉ yêu cầu IP nguồn có thể đạt tới qua một route phù hợp, không bắt buộc cùng interface. Chính sách thực tế có thể bổ sung điều kiện khác.
- **Không áp dụng RPF ở chặng đó:** bất đối xứng có thể được cho qua, nếu các chính sách khác không chặn.

Trên Linux, `rp_filter` là tính năng cho **IPv4**. Giá trị điển hình: `0` tắt, `1` strict, `2` loose; cấu hình hiệu lực cần xét cả `all` và từng interface theo cách kernel xử lý (thường lấy giá trị lớn nhất). Không mở rộng suy luận này cho IPv6 mà chưa kiểm tra cơ chế/policy tương ứng. Không đổi `rp_filter` để «thử cho nhanh» trên hệ thống vận hành: cần chứng cứ packet bị loại do kiểm tra đường ngược và đánh giá tác động chống giả mạo nguồn.

### 3.5. Load balancer và Direct Server Return (DSR)

Một số mô hình load balancing cố ý dùng **đường yêu cầu qua load balancer, đường phản hồi từ server đi trực tiếp tới client**. Đây là Direct Server Return hoặc các mô hình forwarding tương tự. Bất đối xứng khi đó là **thiết kế**, miễn địa chỉ, NAT, ARP, route và firewall được cấu hình đúng. Không nên ép phản hồi đi qua load balancer chỉ vì hai chiều khác nhau.

## 4. Những nguyên nhân thường tạo ra đường bất đối xứng

| Cơ chế | Đường đi thay đổi ra sao? | Cần kiểm tra gì? |
| --- | --- | --- |
| **Hai default gateway/đa uplink** | Chiều đi chọn WAN A, chiều về được mạng khác ưu tiên WAN B | Default route hai phía, metric, PBR, trạng thái ISP |
| **Policy-based routing (PBR)** | Source, DSCP, interface, port hoặc mark khiến gói dùng bảng/next hop riêng | Rule/policy, thứ tự áp dụng, log hit counter |
| **ECMP** | Nhiều next hop cùng chi phí; từng flow có thể băm vào đường khác nhau | Hash inputs, 5-tuple, next hop, sự kiện hội tụ route |
| **OSPF/IS-IS/BGP** | Mỗi chiều có bảng route, chính sách quảng bá và path selection khác nhau | Prefix, next hop, route preference, AS/path, sự kiện convergence |
| **VPN/split tunnel/SD-WAN** | Đi qua tunnel một chiều, chiều kia qua Internet/MPLS hoặc tunnel khác | Selector, overlay/underlay, route, NAT, policy |
| **Host/server nhiều NIC** | Server nhận qua NIC A nhưng phản hồi bằng default route của NIC B | Routing table ở server, source address, policy, socket |
| **Firewall HA hoặc nhiều zone** | Chiều đi và về vào hai member/zone khác nhau | Đồng bộ state, NAT ownership, zone policy, log drop |
| **Load balancer/DSR** | Yêu cầu đến qua thiết bị cân bằng, phản hồi có thể về trực tiếp | Thiết kế DSR, VIP, ARP, security policy |

Một số cơ chế có thể cùng tồn tại. Ví dụ ECMP đưa SYN tới Firewall A, trong khi policy-based routing trên server đưa SYN-ACK về Firewall B. Để chứng minh phải kiểm tra **đúng flow** (cùng IP/port/protocol) và cùng thời điểm, vì hash, route và trạng thái kết nối có thể thay đổi.

## 5. Trước khi chạy lệnh: thu thập bối cảnh phiên lỗi

Ghi các dữ kiện tối thiểu:

1. **Nguồn và đích thực:** IP:port trước NAT, sau NAT nếu có, giao thức TCP/UDP/ICMP; URL/hostname chỉ là đầu vào, không thay thế IP thực tế sau DNS.
2. **Nguồn gọi:** máy thật, container, pod, VPN, VRF/network namespace và interface. Bảng route của host có thể khác bảng route của ứng dụng trong container.
3. **Khoảng thời gian:** timestamp cùng múi giờ của client, gateway, firewall và server; kiểm tra mức lệch đồng hồ trước khi ghép log.
4. **Triệu chứng nguyên bản:** TCP timeout, RST, ICMP unreachable, TLS lỗi hay HTTP 502/504. HTTP status do gateway tạo không chứng minh origin đã nhận request.
5. **Điểm đối chứng:** một flow thành công với đích, port và nguồn tương đương; nếu thay đổi source port sẽ đổi ECMP hash, ghi rõ biến này.

Đặc biệt tránh trộn **mất kết nối TCP** với **lỗi TLS/HTTP**. Nếu client nhận phản hồi HTTP từ server/gateway, một chặng có thể đã thiết lập kết nối thành công; còn nếu client chỉ gửi SYN và timeout, tập trung vào TCP, route và policy trước khi điều tra payload HTTP.

## 6. Kiểm tra route chiều đi và chiều về trên Linux

Thao tác từ **đúng host và network namespace** phát sinh lưu lượng, trước hết chỉ dùng các lệnh đọc:

~~~bash
# Xác nhận địa chỉ, interface, route và rule:
ip -br addr
ip -4 route show
ip -4 rule show
ip -4 route show table all

# Client: route dự kiến tới server:
ip -4 route get 10.30.40.20 from 10.10.10.50

# Trên server: route dự kiến tới client (dùng IP nguồn thực tế thấy tại server):
ip -4 route get 10.10.10.50 from 10.30.40.20

# Mỗi host có thể thuộc namespace riêng:
readlink /proc/self/ns/net
~~~

Kết quả ví dụ ở client:

~~~text
10.30.40.20 via 10.10.10.1 dev eth0 src 10.10.10.50
~~~

Kết quả ví dụ ở server:

~~~text
10.10.10.50 via 10.30.40.2 dev ens192 src 10.30.40.20
~~~

Nếu gateway `10.10.10.1` ở đầu client dẫn qua Firewall A, còn `10.30.40.2` ở đầu server dẫn qua Firewall B, đây là **dấu hiệu khả dĩ** của bất đối xứng; vẫn phải kiểm tra thiết bị kế tiếp và đường đi sau đó. Các kết quả này chỉ là **route dự kiến của một tra cứu**, chưa chứng minh packet thực tế đi qua đúng những hop hay không.

Với policy routing, `ip route get` cần được chạy với thông tin liên quan như source, mark, incoming interface, VRF khi thích hợp và được hỗ trợ. Quy tắc ở `ip rule` có thể chọn một bảng route khác, còn ứng dụng bind nguồn hoặc dùng proxy lại thay đổi đích/nguồn thực tế. Vì vậy phải đối chiếu bằng socket và capture.

### Xem kết nối thật trên client/server

~~~bash
# Xem các phiên TCP và địa chỉ/cổng local, peer:
ss -tn

# Xem thêm thông tin process nếu quyền cho phép:
ss -ntp

# Nếu muốn xác định client dùng IP nguồn nào:
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

Tên `api.example.test` là minh họa; chỉ thay bằng dịch vụ được phép kiểm tra. `ss` liệt kê địa chỉ socket ở nơi chạy lệnh, **không phải địa chỉ sau NAT** tại thiết bị trung gian. `curl` có thể đang đi qua proxy hoặc dùng IPv6 nếu tên có nhiều bản ghi; đọc log `-v` và IP peer thực tế, không đoán từ URL.

### Kiểm tra RPF trên Linux nếu có dấu hiệu drop

~~~bash
# Đọc cấu hình, chưa thay đổi:
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter

# Route về địa chỉ nguồn của gói đến, để đối chiếu hướng:
ip -4 route get 10.10.10.50
~~~

Đổi `eth0` thành interface thật. Kết quả RPF phụ thuộc cả route/policy theo ngữ cảnh gói, cấu hình `all` và interface. Không có log hay counter xác nhận thì giá trị `rp_filter=1` chỉ là **nghi vấn**, chưa chứng minh gói bị drop bởi RPF. Trên một số hệ thống, mark/policy còn ảnh hưởng cách đánh giá chiều ngược.

## 7. Kiểm tra tại router, firewall và hệ thống mạng

### 7.1. Xác định tuyến tới *source* trên thiết bị nhận phản hồi

Trên thiết bị Cisco IOS/IOS XE phù hợp, các lệnh **chỉ đọc** thường gặp:

~~~text
show ip route 10.30.40.20
show ip route 10.10.10.50
show ip cef 10.10.10.50
show ip cef exact-route 10.30.40.20 10.10.10.50
show interfaces
show logging
~~~

Lệnh và định dạng tùy nền tảng/phiên bản, VRF và cấu hình chuyển tiếp CEF; một số lệnh `exact-route` dùng source/destination để mô phỏng chọn đường theo flow và không có trên mọi thiết bị. Khi đường đi dùng **VRF**, cần chỉ định đúng VRF hoặc dùng lệnh tương đương. Kiểm tra cả forwarding plane và routing control plane nếu chúng có thể chưa đồng bộ trong sự cố.

Trên firewall hãy tìm **session table**, **policy deny/drop**, **NAT translation**, **interface/zone in-out** và bộ đếm/drop reason, chỉ trong phạm vi quyền đã được cấp. Lệnh cụ thể rất khác giữa Cisco ASA/FTD, Palo Alto, Fortinet, Juniper, Linux conntrack/nftables; không dùng tùy tiện câu lệnh của một hãng cho hãng khác.

Nếu firewall Linux có `conntrack` và người vận hành có quyền xem:

~~~bash
# Xem trạng thái flow TCP đang theo dõi (có thể yêu cầu root/CAP_NET_ADMIN).
sudo conntrack -L -p tcp

# Xem thống kê giao diện, lỗi và drop từ OS:
ip -s link show
~~~

Trong một bảng conntrack, hướng origin và reply có thể mang các địa chỉ trước/sau NAT; đọc đúng từng tuple và timeout, không chỉ grep hostname. **Không thấy session** có thể do query sai namespace/zone, flow đã hết hạn, offload, hoặc thiết bị khác đang sở hữu state; chưa chứng minh firewall đã drop.

### 7.2. Không chỉ kiểm tra bảng route tại một thiết bị

Một cách làm có hệ thống là ghi:

| Chặng | Route tới IP đích ở chiều đi | Route tới IP nguồn ở chiều về | Firewall/NAT/VRF có liên quan? |
| --- | --- | --- | --- |
| Client và gateway nguồn | Tra cứu tới `10.30.40.20` | N/A | Default route, policy, VPN |
| Firewall A | Forward SYN đi đâu? | Có nhìn thấy return không? | NAT, state table, zone |
| Server và gateway server | Route về `10.10.10.50` hoặc IP SNAT | Next hop nào? | Multi-NIC, host firewall, rp_filter |
| Firewall B | Có nhận SYN-ACK không? | Có forward được tới client không? | Stateful deny, NAT translation, RPF |

Việc đọc bảng route lúc **đã hết sự cố** có thể không khớp quyết định trong thời gian lỗi do BGP/OSPF, route flap, failover hoặc policy thay đổi. Ghi thời điểm thay đổi và log convergence, tránh suy từ snapshot hiện tại về quá khứ.

## 8. Traceroute, ping và giới hạn của phép đo đường đi

Trên Linux có phiên bản traceroute hỗ trợ TCP probe:

~~~bash
# ICMP chỉ kiểm tra echo/reply trong điều kiện hiện tại:
ping -c 4 10.30.40.20

# UDP probe (tùy công cụ và cấu hình):
traceroute 10.30.40.20

# TCP probe tới cổng thực sự dùng bởi dịch vụ, nếu traceroute hỗ trợ:
traceroute -T -p 443 10.30.40.20
~~~

Trên Windows:

~~~powershell
tracert 10.30.40.20
Test-NetConnection -ComputerName 10.30.40.20 -Port 443 -InformationLevel Detailed
~~~

**Quan trọng: traceroute từ client đến server không tự hiển thị đường phản hồi.** Traceroute dựa vào phản hồi từ các hop theo TTL/hop limit; chính các ICMP phản hồi đó có thể dùng tuyến khác so với luồng dịch vụ. Traceroute chạy ngược từ server về client là phép đo **từ điểm xuất phát khác**, không chứng minh chính xác đường của SYN-ACK nếu probe có 5-tuple, policy, NAT hoặc VRF khác.

| Quan sát | Không nên suy ra | Cách tăng độ tin cậy |
| --- | --- | --- |
| Một hop hiện dấu `*` | Hop đang làm rơi TCP ứng dụng | Router có thể không trả TTL exceeded; kiểm hop sau và capture |
| Traceroute đi/về khác nhau | Firewall chắc chắn lỗi | Kiểm tra session/NAT/log drop và flow TCP thực |
| Ping thành công | TCP 443 và TLS/HTTP đều thành công | Thử đúng TCP cổng dịch vụ và log ứng dụng |
| TCP SYN timeout | Chắc chắn do định tuyến bất đối xứng | Bắt gói hai đầu, xét listener/ACL/firewall/NAT/route |
| TCP nhận RST | Router làm rơi gói chiều về | Xác định ai phát RST, tại thiết bị nào và policy tương ứng |

Các cơ chế **ECMP hashing** thường dùng các trường flow như source/destination IP, protocol và cổng nguồn/đích. Ping, traceroute và HTTPS có thể đi đường khác nhau chỉ vì chúng không cùng flow. Đánh giá càng sát **5-tuple thực tế** thì kết luận càng đáng tin.

## 9. Packet capture: quan sát chính xác chặng rơi gói

Khi có quyền và được phép thu thập, bắt gói có giới hạn tại client, server và interface liên quan của firewall/router. Trên Linux:

~~~bash
# Ở client: chỉ theo TCP tới server, tối đa 60 gói.
sudo tcpdump -ni any -c 60 \
  'host 10.30.40.20 and tcp port 443'

# Ở server: chỉ theo TCP từ client, tối đa 60 gói.
sudo tcpdump -ni any -c 60 \
  'host 10.10.10.50 and tcp port 443'

# Nếu đã biết interface thực sự trên Linux:
sudo tcpdump -ni eth0 -c 60 \
  'host 10.30.40.20 and tcp port 443'
~~~

Nếu có NAT, filter tại server/gateway cần dùng **IP thực tế tại điểm đó**, không giữ nguyên IP nội bộ một cách máy móc. Nếu luồng là UDP, HTTP/3 (QUIC) hoặc giao thức khác, filter `tcp port 443` sẽ không thấy lưu lượng tương ứng.

### Thứ tự bằng chứng của một bắt tay TCP

~~~text
Client            FW-A                 Server              FW-B
  |-- SYN --------->|-- SYN ------------>|                   |
  |                 |                    |-- SYN-ACK -------->|
  |                 |                    |                   |-- DROP? (state)
  |  ... timeout ...|                    |                   |
~~~

Đây là mô hình giả định để phân tích; vị trí thật của thiết bị cần xác nhận theo topology và capture.

- **Client phát SYN, server không thấy SYN:** tìm trong chặng client → server; chưa cần quy trách nhiệm cho đường về.
- **Server thấy SYN và phát SYN-ACK, client không thấy:** ưu tiên kiểm tra chặng server → client, đường về, NAT và firewall state.
- **Firewall B thấy SYN-ACK vào nhưng không có gói ra, kèm log drop cùng 5-tuple:** bằng chứng mạnh chỉ ra điểm chặn ở B.
- **Client nhận SYN-ACK và hoàn tất ACK nhưng ứng dụng vẫn lỗi:** đường TCP handshake đã hoạt động cho phiên đó; tiếp tục kiểm TLS, HTTP, MTU/PMTUD, app hoặc các gói dữ liệu sau handshake.
- **Chỉ mất gói dữ liệu lớn:** còn có thể do MTU/PMTUD, lọc ICMP «fragmentation needed» hoặc lỗi truyền dẫn; bất đối xứng có thể liên quan nhưng chưa phải kết luận mặc định.

**Giới hạn capture:** `-i any` có thể không hiện mọi chi tiết lớp 2; NIC offloading, policy routing, netns, tunnel, hardware offload, mirror/SPAN và filter có thể khiến người quan sát không thấy gói dù hệ thống vẫn xử lý. Bắt gói trước và sau NAT tại các vị trí khác nhau cũng tạo ra địa chỉ khác nhau. Cần gắn **timestamp**, địa chỉ/cổng, hướng interface và trạng thái log; giới hạn thời gian/lưu lượng và bảo vệ dữ liệu có thể chứa thông tin nhạy cảm.

## 10. Điều tra các lỗi theo nhóm nguyên nhân

### 10.1. Firewall stateful chặn phản hồi khác đường

**Tình huống:** chiều đi qua FW-A, chiều về qua FW-B. FW-B log packet `SYN-ACK` từ `10.30.40.20:443` tới `10.10.10.50:51432` bị `no-session`.

**Bằng chứng cần có:** client thấy SYN, server thấy SYN và phát SYN-ACK, FW-B thấy gói trả về kèm log drop. Kiểm tra session table ở A/B và cơ chế đồng bộ state/cluster theo đúng vendor. Nếu các thiết bị không chia sẻ state theo thiết kế, route/policy cần được điều chỉnh **có phê duyệt** để bảo đảm traffic đi qua thiết bị phù hợp, hoặc dùng cơ chế asymmetry chính thức được nhà sản xuất hỗ trợ; không tắt kiểm tra TCP state tùy tiện.

### 10.2. Server nhiều card mạng trả lời qua gateway khác

**Tình huống:** server nhận gói qua `ens160`, nhưng có default route ưu tiên `ens192`. Response tới client thuộc mạng không có route cụ thể; `ip route get <IP-client> from <IP-server>` cho next hop ở `ens192`.

**Kiểm tra:** IP/prefix trên hai interface, `ip rule`, các bảng route, khả năng ứng dụng bind socket, VRF và capture trên cả hai cổng. Route default dùng để đi Internet chưa chắc phù hợp trả lời mạng nội bộ; có thể cần route cụ thể hoặc policy dựa trên nguồn **theo thiết kế**, nhưng không sửa vội khi chưa biết đường đối ứng.

### 10.3. Đa WAN có SNAT và đường Internet trả về lệch

**Tình huống:** lưu lượng ra WAN-A được SNAT thành địa chỉ công cộng do thiết bị A quản lý; đường về tới địa chỉ đó lại tới thiết bị B, không có phiên hoặc mapping NAT hợp lệ.

**Kiểm tra:** địa chỉ/cổng SNAT thật, route/BGP quảng bá IP public, NAT table và session owner. Cần phân biệt việc một gói bị drop do **thiếu mapping** với việc mất route Internet trước khi gói tới thiết bị. Việc tự ép quảng bá BGP hoặc chuyển gateway có thể ảnh hưởng nhiều phiên, phải tuân theo thay đổi được phê duyệt.

### 10.4. ECMP: chỉ một phần kết nối lỗi

**Tình huống:** cùng source/destination IP nhưng một số kết nối TCP với source port khác nhau thành công, số khác timeout, phù hợp việc ECMP chọn hai đường. Một đường đi qua firewall có state phù hợp; đường còn lại đi qua thiết bị không có state hoặc interface lỗi.

**Kiểm tra:** ghi **5-tuple** cho luồng tốt và luồng lỗi; đối chiếu flow-based hash và next hop tại router hỗ trợ; kiểm log/counter của từng path. Không thể khẳng định ECMP dựa duy nhất vào việc retry lại thì thành công, vì mạng hoặc ứng dụng cũng có thể thay đổi theo thời gian.

### 10.5. RPF/anti-spoofing nghi ngờ gói hợp lệ

**Tình huống:** gói từ `10.10.10.50` đi vào interface X của một Linux gateway, nhưng tra cứu đường ngược về `10.10.10.50` lại chọn interface Y; interface X có strict `rp_filter`.

**Kiểm tra:** cấu hình hiệu lực, route/rule, capture trước điểm xử lý và các chỉ số/log drop RPF nếu có. Nếu thiết kế chấp nhận bất đối xứng, cần lựa chọn giải pháp RPF/chính sách đúng theo yêu cầu chống giả mạo nguồn. Không tự gán mọi packet loss là RPF chỉ vì đường đi khác đường về.

## 11. Quy trình chẩn đoán từ triệu chứng tới nguyên nhân

~~~mermaid
flowchart TD
    A["Ghi flow 5-tuple, timestamp, mạng nguồn và đích"] --> B{"Gói yêu cầu đến server chưa?"}
    B -- "Chưa" --> C["Theo chiều đi: route, PBR/ECMP, firewall, NAT, ACL"]
    B -- "Rồi" --> D{"Server có phát phản hồi đúng nguồn/đích không?"}
    D -- "Chưa" --> E["Kiểm listener, host firewall, TCP state, app và route ở server"]
    D -- "Rồi" --> F{"Client có nhận phản hồi không?"}
    F -- "Có" --> G["Kiểm handshake, TLS, HTTP và lỗi sau kết nối"]
    F -- "Không" --> H["Theo chiều về: next hop, stateful FW, NAT, RPF, route/ACL"]
    H --> I{"Đã thấy drop/log khớp flow ở một thiết bị?"}
    I -- "Rồi" --> J["Khoanh vùng cơ chế và đối chiếu thiết kế"]
    I -- "Chưa" --> K["Thêm điểm capture/log có quyền để thu hẹp chặng rơi"]
    C --> K
    E --> K
    J --> L["Kiểm chứng sau thay đổi có kiểm soát"]
~~~

Quy trình cụ thể:

1. **Tái hiện một flow được phép thử** và ghi timestamp, 5-tuple, IP trước/sau NAT nếu có.
2. **Xác minh chiều đi** từ client, gateway, firewall, server. Nếu server không nhận SYN, chưa được khẳng định vấn đề nằm ở đường phản hồi.
3. **Xác minh server có gửi phản hồi** và server lựa chọn IP nguồn, interface, next hop nào.
4. **Theo dõi phản hồi ở các chặng đường về**, đặc biệt thiết bị không thấy chiều đi, và ghi log session/NAT/ACL/RPF.
5. **Đọc route và policy ở đúng điểm, đúng thời điểm**, bao gồm VRF, PBR, ECMP, VPN và route thay đổi trong failover.
6. **Phân biệt được bất đối xứng với nguyên nhân gây drop** trước khi đề xuất thay đổi. Đối chiếu chính sách bảo mật và thiết kế HA, tránh làm yếu firewall chỉ để thử.
7. **Kiểm chứng sau khắc phục** bằng cùng flow/ứng dụng, TCP handshake, TLS/HTTP, log không còn drop và phép thử hồi quy từ các nguồn khác.

## 12. Bài tập thực hành và lời giải

| Ca | Dữ kiện | Kết luận và phép đo tiếp theo |
| --- | --- | --- |
| **1** | Client gửi SYN, server nhận SYN và phát SYN-ACK; FW-B log `invalid-state` của SYN-ACK, FW-A có session chiều đi | Có bằng chứng mạnh về return path qua firewall không sở hữu state. Xác nhận topology/session sync/NAT rồi đề xuất sửa theo thiết kế |
| **2** | Traceroute từ client và từ server hiển thị router khác nhau; HTTPS vẫn trả HTTP 200 | Có dấu hiệu đường probe không đối xứng; **chưa có lỗi**. Không thay route chỉ vì traceroute khác |
| **3** | Trên server hai NIC, `ip route get` về IP client trỏ gateway khác interface nhận SYN | Có thể là asymmetric return. Xác minh capture gói SYN-ACK thực, policy và có thiết bị stateful trên đường về không |
| **4** | FW-A SNAT client thành `198.51.100.17`; server trả về IP đó; FW-B không có NAT mapping | Return path/NAT ownership có khả năng làm phiên thất bại. Đối chiếu route tới IP SNAT, mapping và log cả hai firewall |
| **5** | Chỉ một số source port của TCP/443 thất bại, router có ECMP | Nghi vấn chọn next hop theo 5-tuple. Ghi flow thành công/lỗi, xem hash/forwarding và capture tại hai nhánh |
| **6** | IPv4 strict `rp_filter` bật ở interface nhận; đường ngược tới IP nguồn qua interface khác; không có log drop | Có nguy cơ RPF; **chưa đủ xác nhận**. Kiểm tra chính sách hiệu lực và counter/log/trace trước khi quy nguyên nhân |
| **7** | TCP bắt tay thành công, HTTPS tải trang lớn bị treo; traceroute hai chiều khác nhau | Không vội kết luận return path bị chặn hoàn toàn. Kiểm packet data/ACK, PMTUD, MTU/tunnel, TLS và app |
| **8** | Gateway vừa failover, route hiện tại đối xứng; log trước thời điểm failover báo TCP timeout | Snapshot sau sự cố không đủ đại diện. Cần lịch sử route/failover, timestamp và log/capture theo thời điểm lỗi |

### Phiếu ghi nhận một sự cố nghi bất đối xứng

~~~text
Thời gian, timezone và khoảng tái hiện:
Nguồn gọi, namespace/VRF/VPN, IP nguồn trước NAT:
Đích thực tế IP:port, giao thức; DNS answer nếu bắt đầu từ hostname:
5-tuple chiều đi và chiều về tại các điểm quan sát:
NAT translation / IP nguồn mà server thật sự nhìn thấy:
Đường đi: từng next hop, interface, router/firewall, route/PBR/ECMP:
Đường về: từng next hop, interface, router/firewall, route/PBR/ECMP:
Firewall session owner, state sync, ACL/RPF/NAT logs và counter:
Capture SYN, SYN-ACK, ACK hoặc gói dữ liệu, timestamp, vị trí:
Điều đã chứng minh:
Giả thuyết chưa chứng minh:
Thay đổi được phê duyệt, phương án quay lui và kết quả kiểm chứng:
~~~

## 13. Ghi nhớ

**Định tuyến bất đối xứng là đặc điểm của đường đi, không tự nó là lỗi.** Lỗi xuất hiện khi một thành phần phụ thuộc vào việc nhìn thấy hai chiều (stateful firewall, NAT, một số cơ chế anti-spoofing) hoặc khi thiếu route/policy phù hợp cho chiều về. Vì vậy cần đo hai hướng độc lập, đúng **IP nguồn và đích sau các điểm NAT**, đúng namespace/VRF, theo đúng **flow và thời điểm**.

Trình tự đáng tin cậy là **chứng minh gói yêu cầu tới đâu → xác nhận máy đích có phát phản hồi không → theo dấu phản hồi qua các thiết bị → đối chiếu state/NAT/RPF/route với log drop → kiểm chứng sau điều chỉnh**. Traceroute một chiều, metric hiện tại hoặc log thiếu session riêng lẻ đều chưa đủ để kết luận. Khi chỉ thay đổi cấu hình sau khi xác định điểm và cơ chế rơi gói, việc xử lý sự cố sẽ an toàn và có thể lặp lại.
