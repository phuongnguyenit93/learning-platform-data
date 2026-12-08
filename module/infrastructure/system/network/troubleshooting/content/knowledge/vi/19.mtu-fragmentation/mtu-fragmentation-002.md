# Nhận diện tình huống gói nhỏ đi được nhưng truyền dữ liệu lớn bị treo

Một máy khách ping được gateway, kết nối TCP tới máy chủ HTTPS thành công và tải một trang thông báo ngắn. Nhưng khi download báo cáo, upload file hoặc chạy RPC có phản hồi dài, ứng dụng đứng chờ rồi timeout. Người vận hành dễ quy cho “thiếu băng thông” hoặc “server quá tải” và tăng timeout. Một cơ chế cần kiểm tra là **Path MTU thấp hơn kích thước gói IP mà sender đang cố chuyển**, trong khi thông điệp giúp sender điều chỉnh kích thước không đến được nơi cần nhận.

Bài thuộc chương **MTU và phân mảnh** trong module **NETWORK_TROUBLESHOOTING**. Mục tiêu là nhận biết mẫu lỗi gói nhỏ đi được nhưng truyền dữ liệu lớn bị treo, phân biệt MTU, Path MTU, TCP MSS, phân mảnh IPv4, PMTUD IPv4/IPv6, overhead tunnel và lỗi ở tầng ứng dụng. Phương pháp điều tra đi từ triệu chứng và phạm vi ảnh hưởng tới DNS, IP, routing, TCP, TLS, HTTP/gRPC, đối chiếu công cụ, packet capture và log trước khi thay đổi cấu hình.

Các IP thuộc **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, **2001:db8::/32**, hostname **api.example.test**, kết quả lệnh và timestamp sau đây đều là **minh họa**. Chỉ chạy thử trên hệ thống và mạng được cấp quyền.

## 1. Nhận diện triệu chứng, nhưng không xem đó là kết luận

| Quan sát | Vì sao có thể liên quan MTU/PMTUD? | Khả năng khác cần loại trừ |
| --- | --- | --- |
| Ping IPv4 kích thước nhỏ thành công, probe lớn có DF thất bại | Đoạn trên đường đi có PMTU nhỏ hoặc phản hồi PMTUD thất lạc | ICMP Echo bị lọc/rate-limit, thay tuyến, capture thiếu |
| TCP handshake thành công nhưng truyền dữ liệu đứng | Gói SYN nhỏ qua, data segment lớn bị rớt | Server không đọc, zero window, congestion, ACL |
| Download lớn treo; GET nhỏ bình thường | Đường server → client có thể gặp PMTU thấp | CDN/cache, proxy buffering, backend chậm |
| Upload lớn lỗi, download tốt | Chiều client → server có thể gặp giới hạn khác | HTTP 413, auth, WAF, app body limit |
| Qua VPN bị lỗi, qua đường trực tiếp tốt | Tunnel tăng overhead, giảm inner MTU khả dụng | Split routing, NAT, tunnel policy, CPU encryption |
| IPv6 bị treo, IPv4 thành công | ICMPv6 Packet Too Big không về được client | AAAA/route, IPv6 listener, firewall policy |
| TLS handshake treo với một endpoint có chain dài | Server có thể phải phát nhiều dữ liệu qua các TCP segments | SNI/SAN/CA, TLS version/cipher, mTLS |
| Sau thay đổi VXLAN/IPsec lỗi xuất hiện | Overhead hoặc đường underlay thay đổi | Routing, gateway ACL, tunnel state |

**Quan trọng:** HTTP body 10 MB **không tạo thành một gói IP 10 MB**. TCP chia một luồng byte thành các segment, thường nằm trong MTU; TLS record cũng không đồng nghĩa một packet IP. “File lớn treo” là tín hiệu điều tra, không chứng minh ngay PMTU black hole.

## 2. MTU, Path MTU và tunnel MTU là ba giới hạn khác nhau

**MTU (Maximum Transmission Unit)** trên giao diện mạng là giới hạn kích thước đơn vị dữ liệu lớp mạng có thể truyền qua giao diện ấy. Với Ethernet thông thường, **IP MTU 1500 byte** nói về kích thước gói tại lớp IP, không cộng toàn bộ Ethernet header, FCS hay VLAN tag trên dây.

**Path MTU (PMTU)** là giới hạn gói IP có thể chuyển qua các đoạn từ nguồn tới đích theo **một chiều** tại thời điểm đo, thường do đoạn hẹp nhất quyết định.

**Tunnel MTU** mô tả giới hạn của gói IP bên trong tunnel. Khi bọc thêm outer IP, UDP/ESP/GRE hoặc thông tin mã hóa, packet bên ngoài phải vừa MTU của đường underlay.

~~~mermaid
flowchart LR
    A["Client A<br/>Ethernet IP MTU 1500"] --> T1["Tunnel gateway A"]
    T1 -->|"Outer IP + overhead<br/>Underlay PMTU 1500"| T2["Tunnel gateway B"]
    T2 --> B["Server B"]
    T1 -. "Inner MTU có thể nhỏ hơn 1500" .-> T2
~~~

Ví dụ giả định: underlay PMTU **1500 byte**, tunnel overhead **80 byte**. Khi không có cơ chế đặc biệt để chia packet, ngân sách inner IP tối đa xấp xỉ **1420 byte**. **80 byte chỉ là số ví dụ**: IPsec, WireGuard, GRE, VXLAN, NAT-T và IPv4/IPv6 outer có overhead khác nhau, có thể có padding và nhiều lớp encapsulation.

| Khái niệm | Mô tả | Điều không được suy ra |
| --- | --- | --- |
| Interface MTU | Gói tối đa trên một giao diện | Các hop phía sau có cùng MTU |
| Path MTU | Giới hạn gói xuyên đường theo một chiều | Chiều về có cùng MTU |
| Inner tunnel MTU | Gói bên trong tunnel tối đa | Outer packet không có overhead |
| TCP MSS | Giới hạn TCP data payload được quảng bá khi bắt tay | MSS chính là Path MTU |
| TCP segment | Một vùng byte của luồng TCP | Một segment trong host PCAP luôn là một frame trên dây |
| HTTP body | Dữ liệu ứng dụng | Body lớn tất yếu tạo IP packet vượt MTU |

## 3. Tính kích thước IPv4, IPv6, TCP và ICMP

Trong trường hợp cơ bản **không có IPv4 options, IPv6 extension headers hoặc TCP options**:

\[
\text{TCP MSS IPv4 xấp xỉ} = \text{IP MTU} - 20_{\text{IPv4}} - 20_{\text{TCP}}
\]

\[
\text{TCP MSS IPv6 xấp xỉ} = \text{IP MTU} - 40_{\text{IPv6}} - 20_{\text{TCP}}
\]

| MTU ở lớp IP | TCP MSS IPv4 xấp xỉ | TCP MSS IPv6 xấp xỉ | Dữ liệu ICMPv4 Echo để tạo gói IP gần MTU |
| ---: | ---: | ---: | ---: |
| 1500 | 1460 | 1440 | 1472 |
| 1420 | 1380 | 1360 | 1392 |
| 1400 | 1360 | 1340 | 1372 |
| 1280 | 1240 | 1220 | 1252 |

Ví dụ IPv4 ICMP Echo với data **1472 byte** có **20 byte IPv4 header + 8 byte ICMP Echo header + 1472 byte data = 1500 byte**. Tương tự, ICMPv6 Echo với data 1452 byte sẽ có 40 byte IPv6 header + 8 byte ICMPv6 header + 1452 byte data = 1500 byte khi không có extension headers.

**TCP options, IP options, IPv6 extension headers và encapsulation làm thay đổi ngân sách thực.** MSS bên nhận quảng bá trong SYN không tự chứng minh sender đã biết MTU thấp hơn nằm giữa mạng. Các phép tính là công cụ thiết kế giả thuyết, không thay thế packet capture.

## 4. IPv4: DF bit, fragmentation và ICMP Fragmentation Needed

IPv4 có thể phân mảnh gói khi đi qua một liên kết nhỏ hơn:

- **DF = 0:** router có thể chia IPv4 packet thành fragments nếu hệ thống và chính sách cho phép; đích phải tái lắp đủ fragments. Fragmentation thường có chi phí và có thể làm tăng xác suất thất bại khi mất một mảnh.
- **DF = 1:** router không được phân mảnh packet. Nếu gói lớn hơn egress MTU, router loại bỏ packet và thông thường gửi **ICMPv4 Destination Unreachable, Type 3 Code 4: Fragmentation Needed and DF Set** về sender.
- ICMP Type 3 Code 4 có thể mang **Next-Hop MTU** để sender điều chỉnh gói sau.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Router egress MTU 1400
    participant B as Server B
    A->>R: IPv4 packet 1500 B, DF=1
    Note over R: Không thể chuyển qua MTU 1400
    R--xB: Packet bị loại bỏ
    R-->>A: ICMP Type 3 Code 4, MTU 1400
    A->>R: Packet được giảm kích thước phù hợp
    R->>B: Chuyển tiếp nếu đoạn sau cho phép
~~~

Sơ đồ biểu diễn **đường PMTUD lý tưởng**. Nếu ICMP bị lọc, không được tạo hoặc bị mất trên đường quay về, sender có thể tiếp tục phát gói quá lớn và không biết cần giảm kích thước. Đây là một dạng **Path MTU Discovery black hole**.

**Không mặc định giải pháp là tắt DF hoặc cho router phân mảnh mọi gói.** IPv4 fragmentation có thể làm phức tạp NAT, firewall, security inspection và tăng chi phí khi mất mảnh. Nên tìm giới hạn đường đi và tín hiệu ICMP thiết yếu trước.

## 5. IPv6: router không phân mảnh khi chuyển tiếp

IPv6 **không có DF bit** trong base header và router IPv6 **không fragment** gói đang forwarding. Nếu packet quá lớn cho đoạn tiếp theo, router loại bỏ và có thể gửi **ICMPv6 Packet Too Big, Type 2**, kèm thông tin MTU để nguồn điều chỉnh.

Trong IPv6, MTU liên kết cần đáp ứng tối thiểu **1280 byte** theo mô hình chuẩn; tunnel/đường thấp hơn phải xử lý thích hợp ở lớp dưới. Nguồn IPv6 có thể chủ động fragmentation trong một số trường hợp, nhưng không được dựa vào router làm việc đó.

Chặn **toàn bộ ICMPv6** có thể làm hỏng không chỉ PMTUD mà còn Neighbor Discovery và các chức năng cần thiết khác. Khi xét firewall, phải phân biệt các loại/code thiết yếu thay vì thêm một allow-any rộng hoặc deny-any tùy tiện.

## 6. PMTUD, PLPMTUD và triệu chứng black hole

**Classical PMTUD** dùng thông báo ICMP Fragmentation Needed (IPv4) hoặc Packet Too Big (IPv6) để điều chỉnh kích thước. Nó phụ thuộc đường về của ICMP và cách sender xử lý thông báo.

**Packetization Layer PMTUD (PLPMTUD)** cho phép một số giao thức/transport thăm dò kích thước packet và suy ra giới hạn qua dữ liệu truyền thành công/thất bại. RFC 8899 mô tả hướng tiếp cận cho datagram transports. Không phải mọi TCP/UDP/QUIC stack và ứng dụng đều bật hay hỗ trợ cùng cơ chế; không mặc định PLPMTUD tự chữa được mọi black hole.

| Bằng chứng | Điều có thể nói | Phép đo tiếp theo |
| --- | --- | --- |
| Router tạo ICMP Type 3 Code 4, client nhận | PMTUD có tín hiệu tới nguồn | Kiểm tra source có giảm gói, ACK tiếp tục không |
| Router tạo Type 3 Code 4, client không thấy | ICMP có thể bị chặn/mất trên đường về | So capture và ACL/ICMP policer chiều về |
| IPv6 router tạo Type 2, client không thấy | Nghi PTB bị chặn | So đường IPv6, firewall và IPv6 packet sizes |
| Không thấy ICMP, TCP retrans tăng | Có thể black hole, cũng có thể congestion/ACL | So packet size và counter MTU/drop |
| Gói nhỏ qua, gói lớn lỗi liên tục | Phù hợp giả thuyết phụ thuộc kích thước | Loại trừ policy ICMP và HTTP body limits |

**Black hole không đồng nghĩa mọi gói trên đường đều mất.** Thường chỉ một số packet lớn bị loại bỏ, còn ACK nhỏ, SYN hoặc keep-alive vẫn lưu thông, khiến kết nối trông như vẫn mở nhưng không có tiến triển truyền dữ liệu.

## 7. Tại sao tunnel làm lộ sai lệch MTU?

~~~text
Inner packet: [Inner IP][TCP/UDP][Payload]

Outer packet: [Outer IP][UDP/ESP/GRE/VXLAN...][Inner IP][TCP/UDP][Payload]
              \_________ overhead ________/

Outer packet phải vừa Path MTU của underlay.
~~~

Nếu underlay PMTU 1500 và overhead thực 80, inner packet 1500 sẽ tạo outer packet khoảng 1580, vượt ngân sách. Một interface tunnel có thể đặt inner MTU thấp hơn, thiết bị tạo ICMP PTB/frag-needed hoặc có cơ chế phân đoạn phù hợp. Nếu cấu hình không đồng bộ, chỉ các packet lớn mới gặp lỗi.

Các biến thể:

1. **IPsec/NAT-T:** overhead thay đổi theo mode, padding, thuật toán và outer IP.
2. **VXLAN/GRE:** header encapsulation và lớp overlay làm giảm phần dữ liệu hữu dụng; có thể cần cấu hình jumbo underlay phù hợp.
3. **WireGuard và tunnel khác:** khác nhau về UDP/outer header, tính toán theo đường thực.
4. **Tunnel lồng nhau:** cộng dồn nhiều lớp overhead.
5. **Asymmetric routing:** chiều đi/về có tunnel hoặc MTU khác.
6. **TCP MSS clamping:** có thể giảm TCP segment nhưng không tự sửa các UDP datagram.

**Không sử dụng một con số “MTU VPN chuẩn” cho mọi kiến trúc.** Đọc cấu hình, đường outer, tunnel overhead và packet thực theo nền tảng đang hoạt động.

## 8. Khảo sát route, interface và tunnel bằng Linux

Các lệnh sau là **chỉ đọc** và phải chạy trên host/namespace được phép:

~~~bash
date -Is
ip -br address
ip -d link show
ip -4 route get 203.0.113.80
ip -4 route show
ip -6 route show
ip -s link show
~~~

Nếu có interface cụ thể:

~~~bash
ip -d link show dev eth0
ip -d link show dev tun0
~~~

eth0/tun0 là tên minh họa. Kiểm tra interface MTU, loại tunnel, địa chỉ nguồn, next hop, VRF/VPN và các policy routing rules liên quan. **ip route get** phản ánh một phép tra cứu; ứng dụng có thể bind source IP/mark khác, đi proxy hoặc chuyển namespace nên kết quả cần đối chiếu theo chính flow.

Nếu công cụ có sẵn:

~~~bash
tracepath -n 203.0.113.80
~~~

tracepath có thể ước lượng PMTU trong một số điều kiện; kết quả phụ thuộc loại probe, ICMP policy, đường đi và phiên bản. Không coi một dòng “pmtu” là bằng chứng mọi TCP/QUIC flow sử dụng cùng PMTU.

## 9. Thử IPv4 theo kích thước bằng ping DF trên Linux

Với Linux iputils, các phép thử ngắn:

~~~bash
ping -4 -n -M do -c 3 -W 2 -s 1472 203.0.113.80
ping -4 -n -M do -c 3 -W 2 -s 1372 203.0.113.80
ping -4 -n -M do -c 3 -W 2 -s 1272 203.0.113.80
~~~

Giả sử IPv4 header 20 byte, ba data sizes này cho tổng kích thước IP **1500**, **1400** và **1300 byte**. **-M do** yêu cầu không phân mảnh theo cơ chế PMTUD của Linux iputils; tham số có thể khác trên hệ điều hành khác.

| Kết quả | Diễn giải đúng | Không nên kết luận |
| --- | --- | --- |
| 1500 lỗi, 1400 đáp ứng | Phép thử ICMP phụ thuộc kích thước trong mẫu | PMTU mọi chiều/flow chính xác bằng 1400 |
| “message too long” xuất hiện ngay tại máy gửi | Local kernel/route có thể đã biết giới hạn | Packet đã chắc chắn đi tới router rồi bị drop |
| ICMP Frag Needed có next-hop MTU | Router đã báo không chuyển packet DF quá lớn | Tất cả hop/chiều sau có MTU giống nhau |
| Mọi kích thước timeout | Có thể ICMP Echo bị chặn hoặc đường bị lỗi | Mặc định là PMTU black hole |
| Mọi kích thước thành công | Gói ICMP thử đã đi-về trong khoảng đo | TCP/TLS/QUIC chắc chắn không gặp MTU issue |

**Không tăng số lượng probe để bão hòa mạng.** ICMP Echo có thể bị filter/rate-limit theo kích thước, địa chỉ hoặc lưu lượng. Ghi số mẫu, source IP, thời gian và path; chỉ dùng phép thử DF như một phần của bộ bằng chứng.

## 10. Windows: xem MTU và thử IPv4 DF

PowerShell hoặc Command Prompt:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, ConnectionState
Get-NetRoute -AddressFamily IPv4
Get-NetAdapterStatistics
Test-NetConnection -ComputerName 203.0.113.80 -Port 443
ping -4 -f -l 1472 -n 3 203.0.113.80
ping -4 -f -l 1372 -n 3 203.0.113.80
~~~

Trên Windows, **-f** yêu cầu DF cho IPv4 và **-l** chỉ số byte ICMP Echo data, khác Linux **-M do** và **-s**. Không dùng Windows ping -f như phép thử IPv6. TCP connect thành công từ Test-NetConnection không xác minh dữ liệu HTTP lớn có thể đi trọn đường.

Khi phù hợp có thể đọc thêm:

~~~powershell
netsh interface ipv4 show subinterfaces
netsh interface ipv6 show subinterfaces
~~~

Không dùng lệnh **set subinterface mtu** trong bước điều tra đọc hiện trạng. Nếu ứng dụng có VPN/proxy, cần xác định MTU và route của **interface thực mang flow**, không chỉ Wi-Fi/Ethernet chính.

## 11. IPv6: phát hiện Packet Too Big

Trong lab IPv6:

~~~bash
ip -6 route get 2001:db8::80
ping -6 -n -c 3 -W 2 -s 1452 2001:db8::80
ping -6 -n -c 3 -W 2 -s 1232 2001:db8::80
~~~

Không có extension headers, hai payload ICMPv6 trên tương ứng IPv6 packet khoảng **1500** và **1280 byte**. Với IPv6, phải quan sát **ICMPv6 Packet Too Big Type 2** và đường về; thiếu Echo Reply không đủ định vị nguyên nhân.

So cả IPv4 và IPv6: AAAA có thể trỏ tới server/edge khác A, các route có thể bất đối xứng, firewall ICMPv6 khác IPv4. Không lấy một ping IPv4 thành công làm bằng chứng IPv6 PMTUD tốt.

## 12. TCP SYN MSS, sequence/ACK và retransmission

TCP SYN và SYN-ACK thường quảng bá **MSS option**:

~~~text
Client A                                Server B
  SYN MSS=1460 -------------------------->
  <---------------------- SYN-ACK MSS=1460
  ACK ---------------------------------->
  [TCP data theo byte ranges, kích thước có thể thay đổi]
~~~

MSS=1460 chỉ mô tả giới hạn TCP data mà bên gửi SYN có thể **nhận**, không tự đảm bảo sender khác biết đường có tunnel MTU 1400. Giới hạn thực còn phụ thuộc PMTU, TCP/IP options, socket và cơ chế sender.

Linux:

~~~bash
ss -tin '( dst 203.0.113.80 and dport = :443 )'
ss -s
nstat -az
~~~

Tùy kernel/iproute2, ss có thể hiển thị mss, pmtu, rtt, rto, retrans, cwnd. Không phải mọi trường đều sẵn có; nstat là counter host tổng hợp, cần so delta trong cửa sổ lỗi.

Một số Wireshark display filters:

~~~text
tcp.options.mss_val
tcp.seq
tcp.nxtseq
tcp.len
tcp.ack
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
~~~

**Không suy từ “Previous segment not captured” rằng mạng đã làm mất packet.** Capture có thể bắt giữa phiên hoặc bị drop. Phải so byte ranges và ACK/SACK ở hai đầu.

### Phân biệt PMTU black hole với TCP flow control

| Dấu hiệu | Giả thuyết |
| --- | --- |
| Những packet lớn lặp retrans; ACK nhỏ vẫn đi | Nghi PMTU, nhưng cũng có congestion/ACL |
| Receiver window bằng 0 | Receiver/application đang giới hạn luồng |
| RTT tăng cùng queue drops dưới tải | Nghẽn hoặc QoS/policing đáng điều tra |
| Server đã ACK đầy đủ request body; response vẫn chậm | App/backend hoặc response path, không tự suy request MTU |
| TLS alert hoặc certificate error rõ | TLS policy/trust, không mặc định do MTU |

**TSO/GSO và GRO/LRO** làm host packet capture có thể hiển thị segment lớn hơn MTU: NIC chia packet ở giai đoạn sau điểm capture hoặc driver gộp khi nhận. Đừng cho rằng packet 32 KB trong PCAP host là một frame IP 32 KB được phát trên dây.

## 13. Packet capture: phải nhìn cả ICMP từ router trung gian

Ở một client Linux có quyền bắt gói:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 0 -c 400 \
  'icmp or icmp6 or (tcp and host 203.0.113.80 and port 443)'
~~~

Nếu cần lưu PCAP có kiểm soát:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -c 400 \
  -w pmtu-client.pcap \
  'icmp or icmp6 or (tcp and host 203.0.113.80 and port 443)'
~~~

**Đừng lọc ICMP chỉ theo IP máy chủ**: ICMPv4 Fragmentation Needed và ICMPv6 Packet Too Big có thể được phát từ **router trung gian** với source IP khác. Kiểm tra type/code, quoted original header, đường về và timestamp để ghép với flow.

~~~text
Client A     Tunnel gateway A     Tunnel gateway B     Server B
  [C1] ------------ [C2] -------------- [C3] ------------ [C4]

C1: packet client cố phát và ICMP/ACK nhận
C2: inner packet trước bọc và outer packet sau bọc
C3: outer packet nhận và inner packet sau gỡ bọc
C4: data/ACK phía server
~~~

Những giới hạn cần ghi: **packet drops của capture**, SPAN overload, filter sai, NAT mapping, tunnel/outer IP khác inner, clock skew, asymmetric routing, hardware offload và TSO/GRO. Khi một packet xuất hiện C2 nhưng không C3, cần thêm **MTU/oversize drop counter hoặc ICMP log** để phân biệt MTU black hole với route, ACL hoặc capture miss.

## 14. Đối chiếu HTTP/TLS/gRPC, không chỉ ping

Chọn **endpoint thử nhỏ và endpoint thử lớn được phê duyệt**, cùng nguồn, IP, route, SNI và giao thức:

~~~bash
curl -v --http1.1 \
  --connect-timeout 5 --max-time 20 \
  'https://api.example.test/health'

curl -v --http1.1 \
  --connect-timeout 5 --max-time 30 \
  -o /dev/null \
  'https://api.example.test/approved-large-download'
~~~

approved-large-download là **placeholder**: chỉ thực hiện với endpoint thử được cấp quyền, không tạo tải nặng lên production tùy tiện.

Lấy các mốc timing khi cần:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} received=%{size_download}\n' \
  'https://api.example.test/approved-large-download'
~~~

Tách **chiều packet lớn**:

| Thao tác | Hướng data đáng điều tra |
| --- | --- |
| Upload/request body | Client → server |
| Download/response body | Server → client |
| TLS server certificate flight | Chủ yếu server → client |
| TLS client certificate/mTLS | Có thể client → server |
| gRPC response lớn | Server → client |
| HTTP/3/QUIC | UDP từng chiều; TCP MSS không áp dụng |

**TLS 1.3 Certificate message được mã hóa**, nên PCAP thụ động không nhất thiết cho thấy chứng thư. Chẩn đoán PMTU có thể dựa trên TCP seq/ACK, packet lengths và ICMP; kiểm tra lỗi chứng thư/SNI bằng TLS client được phép và endpoint logs.

HTTP 413 Request Entity Too Large, HTTP 429/503 hay gRPC status thất bại **sau khi server đã nhận request** là tín hiệu ở tầng ứng dụng cần phân biệt với silent packet loss. HTTP body limit hoặc proxy buffering có thể khiến chỉ request lớn bị lỗi mà đường MTU hoàn toàn phù hợp.

## 15. Ghim đúng IP nhưng giữ hostname TLS

~~~bash
dig api.example.test A +short
dig api.example.test AAAA +short
ip -4 route get 203.0.113.80
~~~

Nếu cần đối chứng một frontend đã biết:

~~~bash
curl -v --resolve api.example.test:443:203.0.113.80 \
  'https://api.example.test/health'
~~~

**--resolve** cho phép curl sử dụng một IP cụ thể nhưng vẫn giữ hostname trong URL để gửi SNI, xác minh chứng thư và Host/:authority khi kết nối trực tiếp. Nếu đi qua HTTP proxy, proxy có thể tự phân giải và chọn IP khác; cần ghi proxy setting, log và đường thử. Đừng dùng URL IP literal rồi kết luận lỗi TLS/MTU của hostname khi phép thử đã thay ngữ cảnh.

## 16. Tình huống A — IPv4 Frag Needed bị lọc

**Giả định:** R có egress MTU 1400 về phía client; server B gửi IPv4 packet 1500 DF=1 hướng B→A; download lớn treo.

~~~text
B -> R: packet IPv4 1500 B, DF=1
R: MTU egress 1400, drop packet
R -> B: ICMP Type 3 Code 4 (MTU 1400)
Firewall return path: DROP ICMP Frag Needed
B: tiếp tục phát/retransmit packet lớn
A: không nhận byte ranges đó, ACK không tiến
~~~

**Bằng chứng:** capture tại R cho thấy gói quá lớn và ICMP phản hồi; firewall ghi drop phù hợp tuple/thời gian; B không nhận ICMP và không điều chỉnh packetization; A thiếu dữ liệu. Đây là bằng chứng mạnh của **PMTUD black hole trên chiều B→A**.

**Không kết luận nguyên nhân gốc ngay:** ICMP bị chặn do policy có chủ ý, bản rollout mới hay route đổi? Kiểm tra ACL/change history. Nếu được duyệt, cho phép đúng ICMP cần thiết và sửa MTU/encapsulation thực, đo lại transfer.

## 17. Tình huống B — VPN có overhead mới

**Giả định:** underlay MTU 1500; tunnel mới có tổng overhead giả định 80; inner budget 1420 nhưng interface tunnel vẫn quảng bá 1500. Ping DF nhỏ qua, packet gần 1500 không qua; upload lỗi.

~~~text
Underlay Path MTU:             1500 B
Tunnel overhead giả định:        80 B
Inner IP budget:               1420 B
Tunnel MTU đang cấu hình:       1500 B
Inner TCP MSS IPv4 xấp xỉ:     1380 B
~~~

**Kiểm chứng:** đo overhead theo công nghệ thực, capture inner/outer, tunnel MTU/oversize drops và ICMP PTB. Không dùng 80 B làm ngưỡng cho mọi IPsec/WireGuard/VXLAN. Phương án sửa đúng điểm có thể là tunnel MTU phù hợp, PMTUD hoặc TCP MSS clamping khi được phép; phải xác minh cả UDP vì clamp không tác động tới UDP.

## 18. Tình huống C — IPv6 Packet Too Big bị chặn

**Giả định:** IPv4 hoạt động, IPv6 handshake TCP thành công nhưng transfer lớn đứng. Một router IPv6 thấy packet vượt egress MTU, phát **ICMPv6 Packet Too Big Type 2**, song firewall IPv6 loại bỏ thông điệp.

**Cơ sở xác minh:** capture ở router và host, type 2, MTU trường PTB, TCP byte ranges/retransmission và route IPv6 tương ứng; kiểm tra server/edge A/AAAA có cùng ứng dụng hay không. Không xóa AAAA chỉ để né lỗi mà chưa hiểu cơ chế; điều chỉnh ICMPv6 policy đúng loại và đường cần thiết theo phê duyệt.

## 19. Tình huống D — MSS clamping chỉ đúng một chiều

**Giả định:** VPN gateway clamp MSS trong SYN client→server nhưng không xử lý SYN-ACK hoặc luồng reply đi đường khác. Upload tốt, download treo.

MSS trong SYN/SYN-ACK nói về **kích thước dữ liệu mà bên quảng bá có thể nhận**. Nếu chỉ quan sát một MSS được giảm, chưa chứng minh peer ở chiều kia đã nhận giới hạn phù hợp. Capture cả hai SYN, SYN-ACK, xem MSS trước/sau gateway, actual data packet sizes và ICMP PTB trên **cả hai chiều**.

MSS clamping chỉ ảnh hưởng **TCP**, không tự bảo vệ QUIC/UDP, DNS hay ứng dụng gửi datagram lớn. Khi có lỗi từ một chiều, không mặc định do bug firmware; có thể do policy match, asymmetric route hoặc thiếu rule trên gateway thứ hai.

## 20. Tình huống E — TLS handshake chậm không phải lúc nào do MTU

Một backend mới dùng certificate chain dài làm HTTPS handshake treo sau ClientHello. Có hai nhóm giả thuyết:

1. **PMTU:** data flight server→client được TCP chia thành những packet quá lớn cho đường, có retransmissions và ICMP PTB/MTU drops tương ứng.
2. **TLS/policy:** SNI không đúng, chain không được tin, mTLS thất bại, TLS alert hoặc phiên bản/cipher không tương thích.

Xem curl/OpenSSL TLS error, server TLS logs, TCP sequence/ACK và packet sizes trước/sau tunnel. **Không giảm MTU nếu đã có hostname mismatch hoặc TLS alert rõ ràng mà thiếu chứng cứ packet loss.**

## 21. Tình huống F — Ứng dụng chậm, không phải PMTU

**Giả định:** các probe DF hợp lý thành công; TCP server ACK đầy đủ request body, nhưng HTTP response chờ 20 giây vì backend database query. TTFB tăng, log request ID xác nhận thời gian truy vấn.

**Kết luận:** bằng chứng hiện ưu tiên độ trễ ở ứng dụng/backend. Body lớn khiến workload xử lý lâu, không có cơ sở nói gói lớn vượt MTU. Không giảm MSS để giải quyết truy vấn chậm.

## 22. Tình huống G — Khác Path MTU giữa hai chiều

**Giả định:** A→B đi mạng WAN có MTU 1500, B→A quay về qua tunnel inner MTU 1400. Upload tốt, download lỗi; traceroute A→B vẫn bình thường.

**Kiểm tra:** route hai chiều, tunnel ingress/egress counters, packet/ICMP theo chiều B→A và ACK progression tại A. Traceroute một chiều không thể xác minh return path. Nếu ECMP/policy routing đổi đường theo 5-tuple, phải ghi flow, thời điểm và routing state.

## 23. Các nguyên nhân gần giống phải loại trừ

| Cơ chế | Bằng chứng phân biệt |
| --- | --- |
| Backend/app đọc chậm | Data đã được TCP ACK, application logs/worker pool |
| Zero window | Receiver window 0, zero-window probes |
| Congestion/QoS/policer | RTT/queue drops theo tải, mất packet nhiều kích thước |
| ACL/IPS theo kích thước | Rule/policy drop log rõ, không nhất thiết MTU |
| HTTP 413/WAF/body limit | HTTP response/status và proxy logs |
| DNS/CDN chọn IP khác | Resolved IP, route/edge khác giữa hai phép thử |
| TLS trust/SNI | TLS alert, SAN/CA errors |
| NAT/conntrack | Session timeout, translation failure, asymmetric state |
| Packet capture mất dữ liệu | Capture drops, offload/TSO/GRO |

Không suy MTU black hole từ một phép ping thất bại: **mẫu mạnh hơn** là packet vượt PMTU tại một thiết bị, không đi tiếp, ICMP PTB/frag-needed tương ứng không tới sender và TCP/ứng dụng có retransmission hoặc thiếu byte ranges cùng thời điểm.

## 24. Quy trình ra quyết định

~~~mermaid
flowchart TD
    A["Gói nhỏ được, truyền lớn treo"] --> B["Xác định DNS/IP/route, đúng ứng dụng và chiều dữ liệu"]
    B --> C["Đọc interface/tunnel MTU, outer overhead, MSS"]
    C --> D["Thử kích thước phù hợp, đọc ICMP PTB/Frag Needed"]
    D --> E{"Có dấu hiệu packet vượt Path MTU?"}
    E -->|Có| F["Capture hai phía tunnel/router và ICMP đường về"]
    E -->|Chưa rõ| G["Kiểm tra TCP window/retrans, congestion, TLS/HTTP logs"]
    F --> H{"Chứng minh MTU drop và PMTUD không hoạt động?"}
    H -->|Có| I["Sửa MTU/ICMP/MSS đúng điểm theo phê duyệt"]
    H -->|Không| G
    G --> J["Chọn phép đo bổ sung; không thay cấu hình ngẫu nhiên"]
    I --> K["Đối chứng TCP/UDP, TLS/HTTP hai chiều"]
~~~

Checklist vận hành:

1. Ghi **triệu chứng**: ai bị ảnh hưởng, endpoint/port, kích thước payload, upload/download, timestamp và tần suất.
2. Ghi **đường thực**: source IP, DNS A/AAAA, VPN/proxy, gateway, route hai chiều và tunnel/encapsulation.
3. Đọc **MTU** của interface, inner/outer tunnel, PMTU cache nếu có, overhead theo thiết kế thực.
4. Thử **IPv4 DF ping** có giới hạn và **IPv6 PTB** theo đúng giao thức, không xem ICMP Echo là toàn bộ phép thử.
5. Đọc **MSS trong SYN/SYN-ACK**, TCP seq/ACK/retransmission và receive window trên cùng connection.
6. Thu **capture tại nguồn, trước/sau chặng hẹp, đích**, ghi NAT/tunnel mapping, capture drop và clock offset.
7. Đọc **ICMP Type 3 Code 4 / ICMPv6 Type 2**, MTU/oversize drops, ACL/ICMP policer và routing counters.
8. Tách **TLS handshake** và **HTTP/gRPC status** khỏi packet loss; xem logs/trace ID.
9. Chỉ đề xuất **thay đổi tối thiểu được duyệt**, có rollback và tiêu chí đo trước/sau.
10. Nghiệm thu với **tác vụ lớn từng lỗi**, đúng nguồn/đích/đường, nhiều chiều và giao thức cần hỗ trợ.

## 25. Biện pháp khắc phục và giới hạn

| Biện pháp | Khi phù hợp | Lưu ý/rủi ro |
| --- | --- | --- |
| Cho phép ICMPv4 Type 3 Code 4 theo policy | PMTUD IPv4 mất thông báo | Đúng loại/chiều/trust boundary, không mở mọi ICMP |
| Cho phép ICMPv6 Packet Too Big Type 2 | IPv6 PMTUD bị chặn | Giữ các ICMPv6 thiết yếu, tránh deny-all |
| Đặt tunnel MTU theo overhead và underlay | Outer packet vượt underlay | Phải tính theo thiết bị và encapsulation thực |
| TCP MSS clamp đúng chặng/chiều | TCP qua tunnel có segment vượt giới hạn | Không khắc phục UDP/QUIC, chưa đủ nếu PMTUD vẫn hỏng |
| Sử dụng PLPMTUD khi stack hỗ trợ | Cần dò packet size ở tầng transport | Không mặc định có hoặc bảo đảm tự hồi phục |
| Sửa route/tunnel topology | Asymmetric PMTU hoặc wrong path | Cần đánh giá ảnh hưởng toàn mạng và rollback |

**Không nên** thay MTU toàn bộ host về giá trị thấp ngẫu nhiên, tắt DF đồng loạt, cho phép IP fragmentation tùy tiện, tắt firewall/TLS verification hoặc xóa PMTU cache trước khi ghi bằng chứng. Với mitigation khẩn cấp theo quy trình, vẫn ghi snapshot, change ID, người phê duyệt và kết quả đối chứng.

## 26. Mẫu biên bản điều tra MTU black hole

~~~text
Incident ID; timestamp ISO 8601 + timezone:
Triệu chứng và kích thước thao tác nhỏ/lớn đã thử:
Client/source IP/interface/OS, VLAN, VPN/proxy:
Hostname, A/AAAA, IP:port kết nối thực và giao thức:
Upload hay download; TCP/UDP/QUIC; IPv4/IPv6:
Route/next hop hai chiều, tunnel endpoints, overlay/underlay:
Interface MTU, tunnel inner MTU, underlay Path MTU:
Overhead encapsulation được xác minh và nguồn:
TCP MSS SYN/SYN-ACK, data packet sizes, seq/ACK/SACK:
IPv4 DF probe sizes/results; IPv6 PTB observations:
ICMP Type 3 Code 4 / ICMPv6 Type 2 và quoted packet:
Capture nguồn, trước/sau tunnel/router, đích:
Packet capture drops, offload, clock skew, NAT/tunnel mapping:
MTU/oversize drop counters, ICMP ACL/policer và firewall logs:
TLS handshake, HTTP/gRPC status, request/trace ID:
Các giả thuyết cạnh tranh và phép thử loại trừ:
Nguyên nhân trực tiếp được xác minh bằng chứng:
Nguyên nhân gốc hoặc thay đổi liên quan (nếu có):
Mitigation/rollback đã được phê duyệt:
Đối chứng sau sửa: chiều/giao thức/packet size/thao tác:
SLO, chủ sở hữu và phòng ngừa tái diễn:
~~~

**Cách ghi kết luận thận trọng:**

> “Ping IPv4 DF packet 1500 không nhận reply, packet 1400 có reply; HTTPS download lớn timeout. Có nghi vấn PMTU hoặc chính sách theo kích thước, nhưng chưa xác nhận vị trí drop. Cần so packet sizes, ICMP Fragmentation Needed, route và capture trên chặng tunnel.”

**Khi đã có bằng chứng nhiều điểm:**

> “Trong phiên B→A qua tunnel T, router R drop packet 1500 byte DF=1 vì egress MTU 1400, tạo ICMP Type 3 Code 4. Firewall chiều R→B drop thông điệp đó; B không cập nhật packet size và liên tục retransmit byte ranges A chưa nhận. Cơ chế trực tiếp là PMTUD black hole. Nguyên nhân gốc của ACL/MTU mismatch cần đối chiếu change history.”

## 27. Bài tự luyện có hướng dẫn

### Bài 1 — Ping IPv4 1500 byte

Với IPv4 header 20 byte và ICMP header 8 byte, chọn bao nhiêu byte data cho ping IPv4 IP packet 1500 byte?

**Gợi ý:** 1500 − 20 − 8 = **1472 byte**. Trên Linux dùng -s 1472 và -M do để thử DF theo cách iputils; phải ghi giới hạn của ICMP policy.

### Bài 2 — MSS IPv4 ở PMTU 1400

Ước lượng MSS TCP IPv4 khi Path MTU 1400 và không có IP/TCP options.

**Gợi ý:** 1400 − 20 − 20 = **1360 byte**.

### Bài 3 — IPv6 quá MTU

Router IPv6 nhận packet vượt egress MTU. Nó có fragment như router IPv4 không?

**Gợi ý:** không. Router IPv6 drop và có thể phát **ICMPv6 Packet Too Big Type 2**; source điều chỉnh packetization.

### Bài 4 — Probe theo kích thước

IPv4 DF packet 1300 thành công, 1500 lỗi. Có đủ suy chính xác PMTU là 1300 không?

**Gợi ý:** không. Đây là hai kết quả probe chịu ảnh hưởng ICMP policy. Cần đo thêm với giới hạn an toàn, xem ICMP Frag Needed, route, tunnel và TCP flow thật.

### Bài 5 — Tunnel overhead

Underlay PMTU 1500, overhead giả định 80. Inner budget bao nhiêu và có áp dụng cho mọi VPN không?

**Gợi ý:** **1420 byte**, và không: overhead thực thay đổi theo encapsulation, outer IPv4/IPv6, mã hóa và padding.

### Bài 6 — Host PCAP có segment 32 KB

Trong capture sender có TCP segment 32 KB dù mạng không hỗ trợ jumbo frames. Có bằng chứng packet 32 KB đã ra dây không?

**Gợi ý:** không. TSO/GSO có thể chia gói sau điểm bắt; so NIC offload, actual frames và byte ranges/ACK.

### Bài 7 — HTTP body khác IP packet

POST 8 MB treo, GET 100 byte được. Điều này tự chứng minh PMTU lỗi?

**Gợi ý:** không. TCP chia stream thành nhiều packet; kiểm tra actual IP sizes, retransmissions, HTTP body limits và backend logs.

### Bài 8 — TLS hostname mismatch

TCP kết nối được nhưng TLS báo hostname mismatch. Có nên giảm MTU ngay?

**Gợi ý:** không. Cần điều tra SNI/SAN và certificate verification trước; chỉ xét PMTU nếu có packet-size/ICMP/retrans evidence.

### Bài 9 — MSS clamp và QUIC

Sau MSS clamp, HTTPS/TCP hết treo nhưng HTTP/3 QUIC/UDP vẫn lỗi. Vì sao?

**Gợi ý:** MSS là TCP; UDP/QUIC có packetization/PLPMTUD và MTU riêng. Cần xem UDP packet sizes, tunnel và ICMP PTB.

### Bài 10 — Đường về khác đường đi

Upload tốt, download lỗi; traceroute A→B bình thường. Có loại trừ PMTU không?

**Gợi ý:** chưa. B→A có thể qua tunnel MTU thấp; đo route, capture, TCP và PTB theo chiều đó.

### Bài 11 — ICMP bị chặn

R báo packet DF 1500 vượt MTU 1400 và tạo Type 3 Code 4; firewall return path loại bỏ. Giải thích cơ chế.

**Gợi ý:** packet lớn không qua, tín hiệu điều chỉnh PMTU không tới sender, sender có thể retransmit mãi; cần sửa đúng ICMP policy/MTU theo thiết kế.

### Bài 12 — Không giảm MTU bừa bãi

Người vận hành muốn hạ mọi interface MTU về 1200 sau khi một upload treo. Cần bằng chứng gì trước?

**Gợi ý:** xác định DNS IP, route/chiều, tunnel overhead, ICMP PTB/frag-needed, actual TCP packet sizes, packet capture hai phía, policy và backend logs; sửa tối thiểu theo phê duyệt và có rollback.

## Ghi nhớ

**Gói nhỏ đi được nhưng truyền dữ liệu lớn bị treo** là dấu hiệu cần kiểm tra **Path MTU**, không phải chẩn đoán cuối cùng. Phải tách **kích thước HTTP body** khỏi **IP packet size**, **MTU** khỏi **TCP MSS**, **IPv4 DF/ICMP Type 3 Code 4** khỏi **IPv6 Packet Too Big Type 2**, và inner MTU khỏi outer tunnel overhead. Hãy đo đúng nguồn, đích, giao thức, kích thước và chiều; ghép route, packet capture, ICMP, TCP sequence/ACK/retrans, firewall counters và log TLS/HTTP/gRPC. Chỉ thay MTU, MSS hay ICMP policy sau khi có bằng chứng, phê duyệt, rollback và phép thử nghiệm thu ứng dụng thực.
