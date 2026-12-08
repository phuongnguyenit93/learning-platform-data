# Dùng phép thử kích thước gói phù hợp với giao thức và hệ điều hành

## Mục tiêu học tập

Trong chương **MTU và phân mảnh** của mô-đun **NETWORK_TROUBLESHOOTING**, một kết nối có thể **ping gói nhỏ thành công, TCP bắt tay được nhưng tải trang, truyền file, kết nối VPN hoặc gRPC stream bị treo khi dữ liệu lớn hơn**. Triệu chứng dễ bị gán nhầm cho DNS, TLS, HTTP hoặc backend chậm, trong khi nguyên nhân thực có thể liên quan **Path MTU, IPv4 fragmentation, ICMP Packet Too Big bị chặn, tunnel encapsulation, TCP MSS hoặc chính sách xử lý UDP datagram**.

Bài này hướng dẫn chọn **phép thử kích thước gói đúng giao thức và đúng hệ điều hành**, tính từ **MTU của gói IP** thay vì lấy kích thước payload một cách tùy tiện, ghi nhận giới hạn kết luận của ICMP Echo, rồi đối chiếu bằng **TCP/UDP/TLS/HTTP logs, packet capture và thiết bị mạng**. Mục tiêu là khoanh vùng bằng bằng chứng, không chỉnh MTU hoặc bật fragmentation theo phỏng đoán.

Sau bài học, bạn có thể:

1. Phân biệt **MTU đường truyền, Path MTU (PMTU), MSS của TCP, kích thước payload ICMP/UDP** và kích thước ứng dụng.
2. Tính đúng kích thước thử cho **IPv4/IPv6**, kể cả overhead IP, ICMP, TCP, UDP và tunnel khi biết encapsulation thực tế.
3. Sử dụng **Linux `ping -M do -s`**, **Windows `ping -f -l`**, và cú pháp BSD/macOS phù hợp, không nhầm flag giữa các hệ điều hành.
4. Hiểu vì sao **IPv6 router không phân mảnh**, cần ICMPv6 **Packet Too Big**; với IPv4 có DF, ICMP **Fragmentation Needed** và khả năng phân mảnh khi DF không được đặt.
5. Giải thích vì sao ping nhỏ/thậm chí ping lớn thành công **không tự chứng minh** TCP, TLS, QUIC hoặc HTTP hoạt động.
6. Dùng các phép thử tăng kích thước có kiểm soát, `tracepath`, `ip route`, `ss`, `tcpdump`, cURL và log để tách lỗi MTU khỏi lọc ICMP, packet loss, congestion, ACL hoặc ứng dụng.
7. Đọc **gói đi, phản hồi ICMP báo MTU, TCP retransmission, MSS quảng bá, tunnel overhead và đường trả** theo mốc thời gian.
8. Lập biên bản có **công thức tính, điểm đo, lệnh đã dùng, kích thước thành công/thất bại, giả thuyết và phép thử tiếp theo**.

> **Nguyên tắc:** “ping được với 1472 byte” chỉ là một quan sát **ICMP ở đường, chiều và thời điểm thử**, không chứng minh mọi flow dùng cùng PMTU. “Ping gói lớn timeout” cũng chưa chứng minh MTU là nguyên nhân: ICMP có thể bị rate-limit, lọc hoặc bị định tuyến khác TCP.

## 1. Đọc đúng ba đơn vị: MTU, IP packet và payload phép thử

**MTU (Maximum Transmission Unit)** của một interface IP thường chỉ **kích thước tối đa của gói lớp IP** mà interface có thể chuyển tiếp trực tiếp theo cấu hình, không tính Ethernet framing ở lớp 2. **Path MTU** là giới hạn phù hợp trên **đường đi IP cụ thể**, có thể nhỏ hơn MTU interface cục bộ vì tunnel, đường WAN hoặc một hop trung gian.

~~~text
Ứng dụng / API / RPC
       |
       v
Transport: TCP / UDP / ICMP(v6)
       |
       v
IPv4 hoặc IPv6 packet (kích thước so với IP MTU)
       |
       v
Ethernet / PPPoE / Wi-Fi / VPN tunnel / overlay encapsulation
       |
       v
Từng link có giới hạn riêng; PMTU phụ thuộc đường đi
~~~

Ví dụ một host Ethernet có MTU IP 1500 không bảo đảm toàn bộ tuyến qua VPN có PMTU 1500. Nếu tunnel thêm outer IP/UDP/encapsulation headers nhưng underlay giữ MTU 1500, **kích thước IP packet bên trong** có thể phải giảm.

### 1.1. Vì sao không cộng Ethernet header vào công thức ping?

Với Ethernet thông thường, IP MTU 1500 là **1500 byte của IP packet**; Ethernet header, FCS và tag VLAN thuộc framing lớp 2 và **không được cộng trực tiếp vào 1500 khi tính ICMP payload**. VLAN tag có thể làm frame trên dây dài hơn; không có quy tắc “cứ có VLAN thì luôn trừ 4 byte IP MTU” nếu thiết bị hỗ trợ frame kích thước thích hợp.

Khi gặp PPPoE, GRE, IPsec, WireGuard, VXLAN, Geneve hoặc cloud overlay, phải xác định **overhead nào thực sự tiêu tốn MTU underlay** và MTU các interface ở hai đầu; không dùng một con số overhead cố định cho mọi triển khai.

### 1.2. Các kích thước khác nhau dễ bị nhầm

| Thông số | Đơn vị/đối tượng | Điều đo được |
| --- | --- | --- |
| Interface MTU | Byte của IP packet trên một interface theo ngữ cảnh | Giới hạn cấu hình cục bộ, chưa chắc PMTU toàn tuyến |
| **PMTU** | Byte của IP packet trên tuyến một chiều/flow | Giới hạn hiệu quả qua các hop |
| **TCP MSS** | Byte payload TCP được quảng bá/chọn theo hướng | Không phải kích thước đầy đủ của IP packet |
| **ICMP Echo data size** | Byte dữ liệu Echo sau ICMP header | Thường là `-s` trên Linux/macOS, `-l` trên Windows |
| **UDP payload length** | Byte dữ liệu ứng dụng sau UDP header | Không tính 8 byte UDP header hay IP header |
| **HTTP body length** | Byte payload ứng dụng sau TCP/TLS/HTTP framing | Một body lớn được chia thành nhiều TCP segments |
| **Ethernet frame size** | Bao gồm framing lớp 2 theo cách thiết bị hiển thị | Không đồng nhất IP MTU |

**Không dùng kích thước file tải về để suy kích thước IP packet.** File 10 MB có thể được truyền qua hàng nghìn TCP segments nhỏ hơn PMTU; ngược lại một UDP datagram 1600 byte có thể gặp vấn đề ở PMTU 1500 nếu không có cơ chế chia nhỏ ở lớp ứng dụng/transport.

## 2. Công thức tính ICMP Echo payload không vượt MTU

Khi thử ping, `payload size` thường là số byte **dữ liệu của ICMP Echo**, không bao gồm ICMP header và IP header.

### 2.1. IPv4 không có IP options

~~~text
IPv4 packet = IPv4 header + ICMPv4 header + Echo data
            = 20 byte    + 8 byte       + Echo data

Muốn IP packet bằng MTU:
Echo data = MTU - 20 - 8
          = MTU - 28
~~~

Với **MTU = 1500**:

\[
\text{IPv4 Echo data}=1500-20-8=\mathbf{1472\ bytes}
\]

Như vậy, Linux `ping -s 1472` hoặc Windows `ping -l 1472` (khi dùng đúng các tùy chọn) tạo gói IPv4 Echo Request có độ dài IP khoảng **1500 byte** nếu IPv4 header không có options. Nếu thử 1473 byte, packet IPv4 thông thường cần 1501 byte, vượt MTU 1500.

### 2.2. IPv6 không có extension headers

~~~text
IPv6 packet = IPv6 base header + ICMPv6 header + Echo data
            = 40 byte          + 8 byte        + Echo data

Echo data = MTU - 40 - 8
          = MTU - 48
~~~

Với **MTU = 1500**:

\[
\text{IPv6 Echo data}=1500-40-8=\mathbf{1452\ bytes}
\]

Với **MTU = 1280**:

\[
\text{IPv6 Echo data}=1280-40-8=\mathbf{1232\ bytes}
\]

**Giả định quan trọng:** công thức dùng IP headers cơ bản; nếu có **IPv4 options, IPv6 extension headers hoặc cơ chế encapsulation bên ngoài**, phải tính thêm overhead thực tế. Một lệnh ping có thể còn tương tác với PMTU cache và chính sách tạo IPv6 Fragment header của hệ điều hành; không coi mọi gói do ping tạo là một IP packet đơn lẻ trên dây nếu chưa kiểm tra capture.

### 2.3. Bảng tra nhanh theo MTU ứng viên

| MTU IP dự kiến (byte) | IPv4 Echo data tối đa (MTU−28) | IPv6 Echo data tối đa (MTU−48) | Ngữ cảnh thường cần kiểm chứng |
| ---: | ---: | ---: | --- |
| 1500 | 1472 | 1452 | Ethernet thông thường |
| 1492 | 1464 | 1444 | Một số đường PPPoE |
| 1480 | 1452 | 1432 | Tunnel/encapsulation giả định |
| 1450 | 1422 | 1402 | Overlay giả định |
| 1400 | 1372 | 1352 | VPN/tunnel giả định |
| 1280 | 1252 | 1232 | IPv6 minimum MTU và một số tunnel |

Các giá trị 1492/1480/1450/1400 trong bảng là **ứng viên tính toán**, không xác nhận mạng của bạn thực dùng MTU đó. Nếu interface MTU nhỏ hơn con số muốn thử, ping có thể bị chặn **ngay tại máy gửi**; nếu PMTU giữa đường nhỏ hơn, kết quả tùy DF, phản hồi ICMP và firewall.

## 3. TCP MSS khác ICMP data size: không dùng 1472 làm TCP MSS

Với IPv4 TCP header cơ bản **20 byte**, tại MTU 1500:

~~~text
IPv4 TCP packet = IPv4 header 20 + TCP header 20 + TCP payload
TCP MSS cơ bản  = 1500 - 20 - 20 = 1460 bytes
~~~

Với IPv6 không có extension headers:

~~~text
IPv6 TCP packet = IPv6 header 40 + TCP header 20 + TCP payload
TCP MSS cơ bản  = 1500 - 40 - 20 = 1440 bytes
~~~

| Trên tuyến có MTU 1500 | Header cơ bản | Dữ liệu còn lại |
| --- | --- | --- |
| ICMPv4 Echo | IPv4 20 + ICMP 8 | **1472 byte Echo data** |
| ICMPv6 Echo | IPv6 40 + ICMPv6 8 | **1452 byte Echo data** |
| TCP/IPv4 | IPv4 20 + TCP 20 | **1460 byte TCP MSS cơ bản** |
| TCP/IPv6 | IPv6 40 + TCP 20 | **1440 byte TCP MSS cơ bản** |
| UDP/IPv4 | IPv4 20 + UDP 8 | **1472 byte UDP payload** |
| UDP/IPv6 | IPv6 40 + UDP 8 | **1452 byte UDP payload** |

**Lưu ý:** TCP options, timestamps, SACK, TCP segmentation offload và đường tunnel có thể ảnh hưởng actual segment sizes; giá trị MSS trong SYN, PMTU đã học và kích thước packet thực cần được quan sát theo flow. MSS được **quảng bá theo từng hướng**; không mặc định cả hai chiều có MSS bằng nhau.

Một kết nối TCP có thể truyền payload lớn hơn MSS **bằng nhiều segments**; MSS không phải kích thước tối đa của HTTP body hoặc gRPC message.

### 3.1. MSS clamping là xử lý có điều kiện, không phải bước đầu

Trong một số tuyến qua tunnel có PMTU nhỏ, thiết bị có thể dùng **TCP MSS clamping** ở SYN để giúp TCP endpoint chọn segment nhỏ. Đây có thể giảm triệu chứng khi PMTUD bị lỗi, nhưng:

- Không thay thế việc cho phép các ICMP PTB cần thiết theo chính sách.
- Không tự sửa đường **UDP/QUIC** vốn không dùng TCP MSS.
- Không chữa lỗi routing, packet loss hoặc backend.
- Có thể ảnh hưởng hai chiều và throughput.
- Cần xét SYN options, hiệu lực rule tại đúng hook và NAT/proxy termination.

**Không sửa MSS clamp hoặc interface MTU trước khi có bằng chứng** về PMTU, đường đi và tác động.

## 4. IPv4 DF, phân mảnh và ICMP Fragmentation Needed

IPv4 có cờ **Don't Fragment (DF)**. Với gói IPv4 lớn hơn MTU egress:

- Nếu **DF được đặt**, router phù hợp **không được phân mảnh** gói đó; nó có thể bỏ gói và gửi **ICMP Destination Unreachable, Fragmentation Needed** (IPv4 Type 3 Code 4) kèm thông tin MTU nếu hỗ trợ.
- Nếu **DF không đặt**, một router IPv4 có thể phân mảnh gói khi được phép, dù một số mạng/firewall vẫn chặn fragments hoặc có điều kiện khác.
- Bên nhận thường cần **reassemble fragments** trước khi transport/application xử lý packet gốc.

### 4.1. Fragmentation có thật nhưng không phải giải pháp mặc định

~~~text
Sender IPv4 packet 1500 bytes, DF=0
               |
           Hop MTU 1400
               |
   Router có thể tạo nhiều IPv4 fragments
               |
   Receiver reassemble trước khi giao cho UDP/TCP
~~~

IPv4 fragments dùng **Identification, fragment offset (đơn vị 8 byte) và More Fragments flag** theo quy tắc. Chúng có thể bị drop vì filtering, reassembly timeout, thiếu fragment, overlap policy hoặc thiết bị trung gian. Fragment đầu có thể chứa TCP/UDP header, fragment sau không chứa đầy đủ port để firewall phân loại.

**Một gói nhỏ được nhưng gói lớn có DF=0 được fragment rồi mất** là một dạng lỗi khác với DF=1 bị drop và ICMP Fragmentation Needed bị chặn. Phải đọc IP flags/fragment offsets và traffic thực, không gộp mọi trường hợp “lớn hơn MTU” thành cùng kết luận.

### 4.2. PMTUD và black hole

Trong **Path MTU Discovery (PMTUD)** kiểu truyền thống, sender phát gói phù hợp DF/PMTU, router báo không forward được packet quá lớn, sender điều chỉnh độ lớn packet về mức cho phép.

~~~text
Host A (interface MTU 1500)              Router R (egress MTU 1400)
   | IPv4 1500 bytes, DF=1 ----------------->|
   |                                        | Không forward fragment
   |<---- ICMP Type 3 Code 4 (MTU 1400) ----|
   | Sender cập nhật PMTU/segment size      |
   | IPv4 packet <=1400 -------------------->|
~~~

Nếu ICMP báo MTU bị firewall chặn, sender có thể tiếp tục gửi packet quá lớn hoặc chờ retry/backoff; người dùng thấy **kết nối được nhưng dữ liệu lớn treo**. Đây là một dạng **PMTU black hole**.

Tuy nhiên, **ICMP không nhận được** không tự chứng minh chính firewall đã drop thông báo; ICMP có thể bị rate-limit, route ngược lỗi, không được router tạo, hoặc packet không tới hop liên quan. Phải đối chiếu gói gửi, log/counters và capture ở hai đầu hoặc gần nút nghẽn.

### 4.3. Cảnh báo về IPv4 DF probe

Một lệnh ping IPv4 có DF chỉ kiểm tra **một ICMP Echo path** và chính sách tại thời điểm đó. Nếu máy gửi trả `message too long` ngay lập tức, đây có thể là **giới hạn interface/local PMTU cache**. Nếu gửi được nhưng nhận ICMP Fragmentation Needed từ router, có bằng chứng về một hop có MTU nhỏ hơn. Nếu chỉ `Request timed out`, nguyên nhân chưa xác định.

## 5. IPv6: router không phân mảnh, Packet Too Big là thiết yếu

Khác IPv4, **router IPv6 không phân mảnh gói**. Khi một packet quá lớn cho hop tiếp theo, router bỏ packet và có thể gửi **ICMPv6 Packet Too Big, Type 2**, thông báo MTU cho sender. Nếu cần fragmentation trong IPv6, **source node** xử lý theo cơ chế IPv6 Fragment extension header khi thích hợp; router không chủ động chia packet như IPv4.

~~~text
IPv6 Host A                         Router R, downstream MTU 1280
    | IPv6 packet 1500 bytes ----------->|
    |                                    | Quá lớn; không fragment
    |<---- ICMPv6 Packet Too Big 1280 ---|
    | Host A điều chỉnh packetization    |
    | IPv6 packet <=1280 --------------->|
~~~

**IPv6 quy định minimum link MTU 1280 byte** (với những cơ chế/ngoại lệ đặc thù khi link không thể chuyển trực tiếp kích thước đó). Một tuyến IPv6 có thể có PMTU nhỏ hơn 1500 nhưng vẫn cần đảm bảo xử lý Packet Too Big đúng.

### 5.1. Không có DF bit tương đương trong IPv6

- Windows `ping -f` đặt **IPv4 DF**, không dùng làm phép thử tương đương trên IPv6.
- Linux `ping -M do` chủ yếu thường dùng trong bài này để kiểm soát **IPv4 DF/PMTUD**, không coi nó là cách tạo một “DF bit của IPv6”.
- Với IPv6, gửi Echo payload có kích thước tính đúng rồi đọc **local error, Packet Too Big và gói thực**; nếu mục tiêu là kiểm tra **một packet không phân mảnh**, cần xác minh bằng capture/source behavior thay vì chỉ suy từ exit code ping.
- ICMPv6 dùng cho nhiều chức năng thiết yếu như Neighbor Discovery và Path MTU. Không đề xuất chặn toàn bộ ICMPv6 để “an toàn” vì có thể phá kết nối.

### 5.2. Công thức 1452 và 1232 không phải ngưỡng chung mọi gói IPv6

Gói có extension headers cần thêm overhead. Một IPv6 packet 1500 có thêm 16 byte extension headers sẽ còn ít Echo data hơn so với công thức chỉ 40+8; do đó, phải biết định dạng gói thực. Tương tự, tunnel/overlay có thể làm **outer packet** lớn hơn inner IPv6 packet, khiến effective inner PMTU nhỏ hơn.

## 6. Chọn đúng tùy chọn ping theo hệ điều hành

**Các flag có cùng chữ cái có thể mang ý nghĩa khác nhau giữa Linux, Windows và macOS.** Không sao chép lệnh không kiểm tra nền tảng. Đặc biệt, **`-f` trên Windows ping là IPv4 Don't Fragment**, nhưng **`-f` trên nhiều bản Linux ping có nghĩa flood ping**, không dùng trong bài thực hành an toàn.

| Hệ điều hành/công cụ | Chỉ định Echo data size | Chỉ định IPv4 DF | Giới hạn số Echo Request | Điểm cần nhớ |
| --- | --- | --- | --- | --- |
| Linux iputils `ping` | `-s BYTES` | `-M do` | `-c COUNT` | `-M` tùy implementation, không phổ quát cho mọi BusyBox |
| Windows `ping.exe` | `-l BYTES` | `-f` khi `-4` | `-n COUNT` | `-w` timeout thường tính **milliseconds** |
| macOS/BSD `ping` | `-s BYTES` | Thường `-D` với macOS IPv4 | `-c COUNT` | Xác nhận bằng `man ping`/help đúng phiên bản |
| IPv6 trên nhiều Linux | `ping -6 -s BYTES` | Không có IPv6 DF bit | `-c COUNT` | Cần đọc ICMPv6 PTB/IPv6 Fragment |
| IPv6 Windows | `ping -6 -l BYTES` | Không dùng `-f` | `-n COUNT` | Đừng sao chép DF flag của IPv4 |

**Khuyến cáo khi copy lệnh:** các địa chỉ `192.0.2.20`, `203.0.113.20` và `2001:db8::20` dưới đây chỉ là dữ liệu tài liệu, **không phải endpoint thử được**. Phải thay bằng máy/bên đối tác có quyền đo và có thể trả ICMP Echo. Không đo lưu lượng ngoài phạm vi cho phép.

## 7. Linux: phép thử IPv4 DF theo kích thước

### 7.1. Kiểm tra MTU interface và đường đi trước

~~~bash
# Mốc UTC để ghép với log/pcap.
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Xem interface MTU, địa chỉ và trạng thái.
ip -br link
ip -br address

# Route được kernel chọn cho IP đích minh họa.
ip route get 192.0.2.20

# Chi tiết interface nghi dùng, nếu có quyền.
ip -d link show dev eth0
~~~

**Giới hạn:** `ip route get` chạy trong network namespace hiện tại; khi có container, VRF, policy routing, source-based routing, VPN tunnel hoặc service mesh, đường thật của ứng dụng có thể khác. Nếu không có `eth0`, chọn interface thực; không tự tạo/chỉnh interface.

### 7.2. Ping DF ở một vài kích thước, giới hạn số lượng

~~~bash
# IPv4, 3 Echo Requests, mỗi reply tối đa khoảng 2 giây theo iputils.
# Chỉ chạy tới IP được cho phép.
ping -4 -M do -s 1200 -c 3 -W 2 192.0.2.20

# Tại ứng viên IP MTU 1400: Echo data = 1400 - 28 = 1372.
ping -4 -M do -s 1372 -c 3 -W 2 192.0.2.20

# Tại ứng viên IP MTU 1500: Echo data = 1500 - 28 = 1472.
ping -4 -M do -s 1472 -c 3 -W 2 192.0.2.20
~~~

**Diễn giải từng trường:**

- `-4` bắt buộc IPv4 để không lẫn với đường IPv6.
- `-s 1472` yêu cầu **1472 byte Echo data**, IP packet thông thường 1500 byte.
- `-M do` của iputils chọn PMTU discovery mode có DF, **không cho router IPv4 fragment packet trong phép thử**.
- `-c 3` giới hạn 3 probes, tránh ping liên tục.
- `-W 2` trên iputils Linux đặt thời gian chờ theo giây cho reply theo semantics phiên bản.

Nếu lệnh báo `invalid option` hoặc BusyBox không hỗ trợ `-M`, đó **không phải lỗi network MTU**. Dùng bản ping có hỗ trợ tính năng hoặc công cụ quan sát đã được phê duyệt; kiểm tra `ping -h`/`ping --help` tại máy.

### 7.3. Cách đọc ba kiểu kết quả

~~~text
A. Echo Reply nhận được:
64 bytes from 192.0.2.20: icmp_seq=1 ...

B. Local/kernel error:
ping: local error: message too long, mtu=1400

C. Router trả ICMP báo PMTU:
Frag needed and DF set (mtu = 1400)

D. Không có reply trong deadline:
Request timeout / 100% packet loss trong phép thử
~~~

**A:** có phản hồi ICMP Echo ở kích thước/đường hiện tại; chưa chứng minh TCP/HTTPS hoặc UDP hoạt động ở cùng size.  
**B:** host hoặc kernel PMTU cache **đã biết** không thể gửi packet theo điều kiện yêu cầu; có thể không phát packet thật ra interface.  
**C:** có bằng chứng về một hop phản hồi lỗi quá MTU theo path đã đo (cần ghép source/time).  
**D:** thiếu ICMP Echo Reply trong thời gian thử, **không tự chứng minh MTU là nguyên nhân**: có thể Echo/ICMP PTB bị chặn, host rate-limit, đường mất gói, host không phản hồi hoặc packet không tới.

Không coi giá trị MTU in từ lỗi kernel như số đo trực tiếp mới nhất của tất cả hop; kernel có thể dùng **route PMTU cache** trước đó.

### 7.4. Xác định ngưỡng gần đúng, không flood

Giả sử Echo data 1372 thành công, 1472 không thành công. Có thể thử có kiểm soát:

~~~bash
# Tại MTU 1450: Echo data 1422.
ping -4 -M do -s 1422 -c 3 -W 2 192.0.2.20

# Tại MTU 1420: Echo data 1392.
ping -4 -M do -s 1392 -c 3 -W 2 192.0.2.20
~~~

Có thể thu hẹp theo **nhị phân hoặc một vài giá trị đã dự tính**, không thực hiện vòng lặp hàng nghìn kích thước. Chỉ gọi đó là **ngưỡng ứng viên của đường ICMP** nếu mẫu lặp lại và đã loại trừ packet loss/rate limiting; chưa được đổi cấu hình MTU của dịch vụ từ riêng kết quả đó.

### 7.5. Linux tracepath bổ sung ngữ cảnh

~~~bash
# Nếu tracepath đã được cài; xem tuyến và PMTU gợi ý.
tracepath -n 192.0.2.20
~~~

`tracepath` trên Linux thường sử dụng các probes phù hợp để suy PMTU và hop, nhưng kết quả phụ thuộc **router ICMP responses, routing, firewall, container privilege và phiên bản**. Không xuất hiện thông tin PMTU hoặc dấu hỏi ở một hop không chứng minh đoạn đó khỏe hay hỏng. `tracepath` không phải bằng chứng thay thế cho TCP/UDP traffic ứng dụng.

## 8. Windows: dùng ping -f -l cho IPv4, không trộn flag Linux

### 8.1. Xem interface và MTU IP

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# NlMtu là giá trị MTU được Windows báo cho IP interface.
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, ConnectionState

# Một cách xem MTU IPv4 theo interface mà không thay đổi.
netsh interface ipv4 show subinterfaces

# Kiểm tra đường TCP/443, không chứng minh PMTU.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed
~~~

Trong Windows, **`NlMtu` là MTU interface/stack nhìn thấy**, không phải PMTU đã xác minh trên toàn tuyến. Một VPN hoặc virtual adapter có thể có MTU khác Wi-Fi/Ethernet. `Test-NetConnection` chỉ kiểm tra khả năng **TCP connect** tới port, không kiểm tra packet data lớn hoặc TLS/HTTP end-to-end.

### 8.2. Ping IPv4 với DF

~~~powershell
# 3 Echo Requests, data size 1200, timeout 2000 milliseconds.
ping -4 -f -l 1200 -n 3 -w 2000 192.0.2.20

# MTU ứng viên 1400 => 1372 Echo data.
ping -4 -f -l 1372 -n 3 -w 2000 192.0.2.20

# MTU ứng viên 1500 => 1472 Echo data.
ping -4 -f -l 1472 -n 3 -w 2000 192.0.2.20
~~~

Ý nghĩa Windows:

- `-4` dùng IPv4.
- `-f` đặt DF cho IPv4 packet.
- `-l 1472` là Echo data payload size, **không phải IP packet total length**.
- `-n 3` gửi ba Echo Requests, không chạy liên tục.
- `-w 2000` chờ tối đa khoảng **2000 milliseconds** mỗi Echo Reply.

**Đặc biệt quan trọng:** trên Linux iputils, `ping -f` thường là **flood ping**, không phải DF. Không sao chép Windows command sang Linux.

### 8.3. Đọc phản hồi Windows

Có thể gặp những dạng thông báo như:

~~~text
Reply from ...: bytes=... time=... TTL=...
Packet needs to be fragmented but DF set.
Request timed out.
Destination host unreachable.
General failure.
~~~

**Packet needs to be fragmented but DF set** ủng hộ việc packet không thể đi theo kích thước/DF hiện tại, nhưng cần biết thông báo do **máy cục bộ hay router** trả và route/PMTU cache. **Request timed out** không chỉ rõ packet quá lớn; có thể ICMP bị lọc hoặc remote không phản hồi. **Destination unreachable/General failure** đòi hỏi kiểm tra routing, interface, policy và ngữ cảnh OS trước khi kết luận MTU.

Windows firewall, VPN policy hoặc mạng doanh nghiệp có thể chặn ICMP Echo; kết quả `ping` phải đối chiếu với phép thử TCP/UDP thực.

## 9. macOS và BSD: không giả định -M do hoặc -f giống Linux/Windows

Trên các bản macOS dùng BSD-style ping, **`-s`** quy định Echo data size và `-c` giới hạn số request. Tùy hệ thống, **`-D`** thường dùng để đặt IPv4 Don't Fragment; hãy **xác minh bằng `man ping` của chính bản macOS** trước khi chạy.

~~~bash
# Xem MTU trên interface thực, ví dụ en0, nếu phù hợp.
ifconfig en0

# IPv4 DF theo cú pháp macOS hỗ trợ -D.
ping -D -s 1200 -c 3 192.0.2.20

# IPv4 Echo data 1472 => IP packet 1500 nếu IPv4 header 20.
ping -D -s 1472 -c 3 192.0.2.20
~~~

**Không dùng** `ping -M do` của Linux trên macOS nếu OS không hỗ trợ. Ngược lại, **`-D` trên một số iputils Linux lại mang ý nghĩa timestamp**, không phải DF; đây là ví dụ cho thấy tên flag không thể suy từ ký tự.

Nếu macOS/BSD hoặc bản build cụ thể không có tùy chọn DF như mong đợi, không ép dùng flag khác theo cảm giác. Kiểm tra `man ping`, `ping -h` hoặc công cụ được tổ chức hỗ trợ để có một phép thử tương đương.

### 9.1. Các điểm khác có thể làm kết quả macOS khác Windows

- App có thể chọn **IPv6** trong khi ping IPv4 dùng IPv4-only destination.
- Máy có thể đi qua **utun/VPN interface** chứ không phải `en0`.
- macOS routing và PMTU cache có thể khác trong từng flow.
- Chế độ sleep/wake hoặc đổi Wi-Fi/VPN có thể làm đường đi khác.
- Một số ICMP error bị policy hạn chế trên mạng, không liên quan flag ping.

**Dùng cùng IP đích, cùng interface/route hợp lệ, cùng mức tải và cùng thời gian** khi so hai hệ điều hành. Không lấy khác biệt một lần ping làm bằng chứng OS nào có bug.

## 10. IPv6 ping theo kích thước trên Linux và Windows

### 10.1. Linux IPv6: dùng -6 và công thức MTU−48

~~~bash
# 2001:db8::20 là IPv6 địa chỉ tài liệu.
# 1232 data => IPv6 packet 1280 nếu không extension headers.
ping -6 -s 1232 -c 3 -W 2 2001:db8::20

# 1352 data => IPv6 packet 1400.
ping -6 -s 1352 -c 3 -W 2 2001:db8::20

# 1452 data => IPv6 packet 1500.
ping -6 -s 1452 -c 3 -W 2 2001:db8::20
~~~

**Giới hạn:** không có một IPv6 DF bit như IPv4. Nếu kích thước đủ lớn để source chọn fragmentation hoặc local error, cần đọc gói thật và ICMPv6 PTB để biết có một packet đơn lẻ đang được thử hay không. Không tuyên bố ngưỡng PMTU từ chỉ exit code ping, nhất là khi remote Echo Reply bị lọc.

### 10.2. Windows IPv6: -6 và -l, không dùng -f

~~~powershell
# 3 Echo Requests IPv6, payload 1232/1452 bytes.
ping -6 -l 1232 -n 3 -w 2000 2001:db8::20
ping -6 -l 1452 -n 3 -w 2000 2001:db8::20
~~~

`-f` của Windows chỉ dùng cho IPv4; với IPv6 cần đọc **Packet Too Big**, route/PMTU cache và cách stack phát packet thật.

### 10.3. macOS IPv6

Trên các bản macOS có `ping6`, có thể dùng ví dụ sau sau khi kiểm tra manual của phiên bản cài đặt:

~~~bash
# Chỉ khi ping6 có sẵn và hỗ trợ -s/-c theo hệ thống.
ping6 -s 1232 -c 3 2001:db8::20
ping6 -s 1452 -c 3 2001:db8::20
~~~

Nếu không có `ping6` hay cú pháp khác, xem tài liệu CLI của hệ điều hành thay vì thử các tùy chọn bằng đoán. **Kết quả IPv6 phải được phân tích riêng với IPv4**; hai địa chỉ có thể đi qua tunnel/router khác nhau.

## 11. Cách xác định ngưỡng kích thước mà không vội gọi đó là PMTU

Một phép thử hữu ích phải phân biệt các biến **payload size, IP family, DF, địa chỉ đích, route, thời điểm, rate và timeout**.

### 11.1. Bảng kết quả giả định

| IPv4 Echo data | IP packet dự tính | Kết quả | Điều có thể nói |
| ---: | ---: | --- | --- |
| 100 | 128 | 3/3 replies | ICMP nhỏ trả lời được |
| 1200 | 1228 | 3/3 replies | ICMP ở kích thước này trả lời được |
| 1372 | 1400 | 3/3 replies | Đường ICMP có thể chuyển gói ~1400 theo phép thử |
| 1422 | 1450 | 0/3, có ICMP Frag Needed MTU 1400 | Có phản hồi rõ gợi ý giới hạn PMTU 1400 |
| 1472 | 1500 | Local error `message too long, mtu=1400` | Kernel đã có giới hạn PMTU cache/local 1400 |
| 1200 (lặp lại) | 1228 | 3/3 replies | Kết nối ICMP nhỏ vẫn hoạt động |

**Với dữ kiện này**, có cơ sở cho ứng viên PMTU IPv4 **1400** trên đường được đo, vì **ICMP báo MTU cụ thể** và các kết quả nhất quán. Nếu hàng 1422 chỉ timeout mà không có PTB, cần xét loss/filter/rate limiting trước khi kết luận.

### 11.2. Mức độ tin cậy của quan sát

| Quan sát | Độ mạnh khi kết luận MTU | Bước kế tiếp |
| --- | --- | --- |
| Local `EMSGSIZE/message too long` kèm MTU | Mạnh cho giới hạn **local/PMTU cache** hiện tại | Xem route/cache và gói có được gửi thật không |
| ICMPv4 Fragmentation Needed có MTU | Mạnh cho một hop báo PMTU thấp | Ghép flow, nguồn ICMP, route, packet size |
| ICMPv6 Packet Too Big có MTU | Mạnh cho IPv6 path segment báo PMTU | Kiểm tra PTB được sender nhận và dùng |
| Large DF Echo reply thành công | Có bằng chứng gói ICMP chiều đi/về dùng kích thước tương ứng qua path hiện tại | So flow/giao thức thực nếu ứng dụng vẫn lỗi |
| Large DF Echo timeout, small Echo success | **Chưa đủ**: có thể PMTU, ACL theo size, rate limit hoặc loss | Capture, PTB logs, TCP/UDP test |
| Mọi Echo đều timeout, TCP hoạt động | ICMP có thể bị chặn | Đừng dùng ping làm bằng chứng MTU |
| TCP handshake thành công, TLS response treo | Có thể phù hợp PMTU black hole nhưng không duy nhất | MSS, TLS flight, retrans, ICMP PTB và backend log |

Không coi mốc “thành công tối đa” từ một vài ping là phép đo chính xác cho mọi tuyến nếu có **ECMP, load balancing, policy routing, asymmetric return path, thay đổi VPN hoặc PMTU cache**.

### 11.3. Vì sao phép thử dần kích thước đáng tin hơn một packet?

- **Giới hạn cục bộ:** một kích thước lớn hơn egress interface MTU sẽ bị stack từ chối ngay; không nói được hop trung gian.
- **Packet loss ngẫu nhiên:** thử 1 ping có thể timeout dù size hợp lệ; một ít mẫu và lặp lại nhỏ giúp phân biệt.
- **ICMP rate limit:** gửi dồn dập có thể bị rate-limit, tạo ngưỡng giả.
- **Thay đổi route:** mobile/VPN/Wi-Fi chuyển đường làm ngưỡng thay đổi.
- **Traffic shaping/policy:** có thể phân biệt ICMP với TCP/UDP, hoặc phân loại theo port.
- **PMTU cache:** phép thử trước đã cập nhật cache khiến lệnh sau báo lỗi local sớm hơn, không có packet mới ra wire.

Vì vậy, ghi **thứ tự phép thử**, thời điểm và cả lệnh nhỏ chạy lại sau khi thấy size lớn lỗi.

## 12. Tunnel, VPN, VLAN, PPPoE, overlay: tính inner/outer overhead đúng lớp

Khi encapsulation thêm outer headers, **inner packet size tối đa** phụ thuộc **underlay MTU** và tổng overhead thực tế.

~~~text
Inner IP packet
      |
      + encapsulation / tunnel header(s)
      + outer IP header
      + outer UDP/ESP/GRE/... headers nếu dùng
      v
Outer IP packet cần <= MTU của underlay next hop
~~~

Công thức khái quát:

\[
\text{Inner PMTU ứng viên}\ \leq\ \text{Underlay PMTU}-\text{Encapsulation overhead}
\]

**Chú ý đơn vị:** nếu underlay MTU đo bằng **outer IP packet size**, overhead phải gồm những phần của encapsulation nằm bên trong outer IP packet phù hợp. Không trừ hai lần Ethernet header hoặc VLAN tag, và không dùng “overhead 50 byte” cho mọi VXLAN vì các tổ hợp outer IPv4/IPv6, security header và lớp 2 khác nhau.

### 12.1. Ví dụ overhead đã được xác nhận là 80 byte

Giả sử underlay PMTU **1500** và công cụ/thiết kế xác nhận tổng overhead của đường tunnel là **80 byte** tính theo cùng đơn vị:

~~~text
Underlay PMTU       1500 bytes
Encapsulation         80 bytes
-----------------------------
Inner IP MTU ứng viên 1420 bytes

IPv4 ICMP Echo data = 1420 - 28 = 1392 bytes
IPv6 ICMP Echo data = 1420 - 48 = 1372 bytes
~~~

Đây là **ví dụ toán học**; số 80 không được coi là overhead mặc định cho WireGuard, IPsec hay VXLAN. Muốn khẳng định effective MTU, cần xem **tunnel type, outer IPv4/IPv6, encryption/auth headers, padding, VLAN/PPPoE và underlay configuration thực tế**.

### 12.2. MTU của tunnel interface không phải luôn là underlay MTU

Một VPN có thể đặt MTU trên virtual interface nhỏ hơn physical NIC. Khi dùng `ip -d link` hoặc `Get-NetIPInterface`, ghi đúng interface mà **ứng dụng/route** sử dụng: `tun0`, `wg0`, `utun`, `vEthernet` hoặc NIC vật lý. Kiểm tra tunnel endpoint route/outer path, vì inner route và outer encapsulated path có thể khác.

### 12.3. Jumbo frames không tự cải thiện end-to-end

Nếu LAN nội bộ bật MTU 9000 nhưng WAN/VPN có PMTU 1500/1400, packet quá lớn vẫn cần được segment/fragment hoặc nhận PTB. **Jumbo frame chỉ có lợi khi toàn bộ đoạn liên quan hỗ trợ và ứng dụng có cơ chế phù hợp**. Không tăng MTU mọi NIC lên 9000 chỉ vì muốn tăng throughput, nhất là với LAG, virtual switches, cloud NIC và overlay.

## 13. Khi ping pass nhưng TCP/TLS/HTTPS vẫn bị treo

Một path có thể trả lời ICMP Echo 1472 byte nhưng HTTP/gRPC vẫn lỗi vì **giao thức, hướng hoặc đường đi khác nhau**.

### 13.1. Mẫu PMTU black hole trong TCP/TLS

~~~text
Client -> Server: TCP SYN (packet nhỏ)            OK
Server -> Client: TCP SYN-ACK (packet nhỏ)        OK
Client -> Server: TLS ClientHello (nhỏ)           OK
Server -> Client: TLS handshake flight lớn       Có đoạn TCP bị mất/không ACK
Server retransmits cùng TCP segment              Tiếp tục timeout
Client: TLS handshake timeout
~~~

Khả năng cạnh tranh:

- PMTU nhỏ trên đường **Server → Client**; ICMP PTB bị chặn, sender không điều chỉnh kịp.
- TCP MSS quảng bá không phù hợp với tunnel/route thực.
- Firewall lọc gói IP fragment hoặc packet-size policy.
- TCP congestion/packet loss khác không liên quan MTU.
- Middlebox/LB/TLS inspection/MTU offload interaction.
- Server hoặc client thư viện TLS bị lỗi nội bộ.

**Không nói** “chứng chỉ TLS quá lớn gây lỗi” chỉ vì timeout xuất hiện lúc certificate flight. TLS record có thể được chia TCP segments; phải kiểm tra kích thước IP packets **trên wire**, MSS, retransmission/ACK, ICMP PTB và log TLS. Một certificate chain lớn chỉ có thể **làm triệu chứng lộ rõ** chứ chưa phải nguyên nhân cuối cùng.

### 13.2. TCP segment hóa, GSO/GRO và capture trên host

Trên Linux, NIC và kernel có thể dùng **TSO/GSO** để segment outbound data sau khi capture tại host, và **GRO/LRO** để gộp inbound data trước điểm capture. Vì thế, pcap trên host có thể hiển thị một buffer “TCP packet” lớn hơn MTU dù **frame trên dây không vượt MTU**.

Cách kiểm chứng:

- Đọc interface MTU, MSS trong TCP SYN và trạng thái `ss -ti`.
- Capture ở **phía đường mạng hoặc thiết bị khác** nếu được phép.
- Ghi vị trí capture/driver/offload.
- Không tắt TSO/GRO trên production chỉ để cho đồ họa đẹp hơn vì đây là thay đổi runtime ảnh hưởng hiệu năng.

### 13.3. cURL chỉ đo HTTP/TLS, không trực tiếp thử một IP packet lớn

~~~bash
# Endpoint GET đọc an toàn đã được cấp quyền.
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

Các trường thời gian của cURL như `time_connect`/`time_appconnect`/`time_total` là **các mốc cộng dồn** từ lúc bắt đầu phép đo. `http_code=000` có thể xuất hiện nếu chưa nhận được HTTP status, không phải một status HTTP thật.

Nếu kết nối TCP/TLS nhanh nhưng TTFB hoặc download treo, cần xem **chặng upstream/backend, TLS, TCP retransmission, MSS và MTU path**. Không kết luận MTU từ mỗi độ trễ HTTP.

### 13.4. Thử body nhỏ/lớn ở cùng endpoint có kiểm soát

Trong môi trường được phép, dùng **một tài nguyên đọc an toàn** có hỗ trợ HTTP Range để đối chiếu response nhỏ và lớn:

~~~bash
# Chỉ ví dụ kỹ thuật khi server xác nhận hỗ trợ Range và GET an toàn.
curl --silent --show-error --output /dev/null \
  --range 0-1023 --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'small: code=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/test-object.bin'

curl --silent --show-error --output /dev/null \
  --range 0-262143 --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'large: code=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/test-object.bin'
~~~

**Phải kiểm tra** server trả `206 Partial Content` và `Content-Range` đúng; nếu server bỏ qua Range, trả toàn file, thay nội dung động, nén khác hoặc đi qua CDN cache khác, phép so **không còn tương đương**. Range thay kích thước **HTTP response body**, không phải trực tiếp đặt IP packet size. Phép thử này chỉ là bằng chứng bổ sung về triệu chứng ứng dụng khi tải tăng.

Không tải dữ liệu nhạy cảm/khổng lồ hoặc dùng POST có side effect chỉ để đo.

## 14. UDP, QUIC và DNS: kích thước datagram khác TCP MSS

UDP giữ ranh giới **datagram** ở lớp transport. Một UDP application payload lớn có thể tạo một IP datagram lớn hơn PMTU và cần cơ chế phù hợp (tránh vượt size, PMTUD/DPLPMTUD, fragmentation do sender ở IPv6 hoặc IPv4 fragmentation khi cho phép).

### 14.1. UDP overhead ở MTU 1500

~~~text
UDP/IPv4:  IPv4 20 + UDP 8 + payload 1472 = IP packet 1500
UDP/IPv6:  IPv6 40 + UDP 8 + payload 1452 = IP packet 1500
~~~

Nếu dùng application UDP payload **1472 byte**, nó không tự giống TCP MSS 1460. Ngược lại, một ứng dụng QUIC/HTTP3 có header/packetization của riêng nó nằm **bên trong UDP payload**, nên effective application data còn nhỏ hơn datagram.

### 14.2. QUIC và datagram PMTU

QUIC trên UDP/443 có thể dùng **Path MTU discovery / Datagram Packetization Layer PMTUD** để chọn datagram size. Một phiên có thể kết nối bằng packet kích thước nhỏ hơn nhưng gặp vấn đề khi phát datagrams lớn. Cần xem:

- **UDP source/destination tuple** thực, NAT, đường đi tới IP/port nào.
- QUIC connection IDs, packet loss/ACK và transport logs nếu có.
- **Datagram size** và PMTU probe outcome từ implementation.
- Firewall có chặn UDP/443, ICMP PTB hay fragment không.
- Tunnel/overlay overhead, đặc biệt khi client dùng VPN.

**Không dùng TCP ping hoặc OpenSSL s_client qua TCP/443 để khẳng định QUIC/HTTP3 path khỏe.** Chúng là giao thức/đường đi khác.

### 14.3. DNS lớn và EDNS(0)

DNS thường dùng UDP/53, nhưng kích thước response có thể lớn tùy **EDNS(0) UDP payload size**, DNSSEC, record count và server policy. Nếu response không phù hợp kích thước UDP/path, hệ thống có thể:

- Giảm kích thước UDP response hoặc dùng **TC (truncated)** và retry qua TCP theo quy tắc.
- Bị mất fragments hoặc PMTU/ICMP phản hồi không đến, gây **DNS timeout** với truy vấn lớn.
- Chạy DoT/DoH sử dụng TCP/TLS/HTTPS, khác hoàn toàn phép thử UDP/53.

**Không gọi mọi DNS failure là “DNS server chết”** nếu chỉ một số loại query hoặc response lớn lỗi. So query type, flags, EDNS size, resolver logs, packet sizes và TCP fallback.

### 14.4. Đo UDP bằng công cụ chủ động chỉ trong lab

Có thể dùng `iperf3` để thử UDP trong **môi trường kiểm thử được phê duyệt** với server riêng và rate/time giới hạn:

~~~bash
# CHỈ LAB: đã triển khai iperf3 server ở peer được phép.
# Giới hạn 100 Kbps, thời gian 5 giây, datagram length 1200.
iperf3 -u -c 192.0.2.20 -b 100K -l 1200 -t 5
~~~

Đây **không phải** lệnh chẩn đoán production mặc định: nó tạo traffic mới và phụ thuộc cách iperf3 packetize, server receiver, firewall/policy, measurement interval. Kết quả UDP loss/jitter cao không tự chứng minh MTU; có thể do congestion, CPU, rate limit hoặc đường UDP khác ICMP.

## 15. Dùng trace, logs và packet capture để kiểm chứng nguyên nhân

### 15.1. Những trường thông tin cần ghép

| Nguồn | Nên ghi | Không suy quá mức |
| --- | --- | --- |
| Client ping | OS/implementation, family, flags, data size, RTT/loss, local/PTB error | Ping thành công đồng nghĩa HTTP/gRPC khỏe |
| Route/interface | Interface, gateway, local MTU, route/VRF/namespace | Interface MTU bằng toàn bộ PMTU |
| TCP SYN/SYN-ACK | MSS options ở **hai phía**, source/destination tuple, TCP window | MSS quảng bá bảo đảm mọi segment size đúng |
| TCP data trace | IP total length, DF, retrans/ACK, timestamp | Truncated/GRO capture là frame kích thước thật |
| ICMPv4 Type 3 Code 4 | Source router, advertised MTU, embedded original headers | Mọi ICMP error đúng với một flow nếu không ghép |
| ICMPv6 Type 2 | MTU báo, inner IPv6 packet liên quan | Mọi IPv6 Echo timeout do PTB bị chặn |
| Tunnel logs | Inner/outer MTU, encapsulation, fragmentation/drop counters | Overhead của mọi deployment bằng một con số |
| TLS/HTTP/gRPC logs | Handshake stage, request ID, response completeness, deadline | Timeout ứng dụng chỉ do MTU |

### 15.2. Tcpdump ngắn chỉ thu control-plane liên quan MTU

~~~bash
# Chọn interface thật; giới hạn 15 giây hoặc 120 gói.
# ICMPv4/ICMPv6 và TCP tới endpoint minh họa.
sudo timeout 15 tcpdump -ni eth0 -c 120 -s 160 -vv \
  'icmp or icmp6 or (tcp and host 192.0.2.20)'
~~~

Trong tcpdump:

- IPv4 DF có thể được hiển thị theo flags.
- IPv4 fragment offset/MF cho thấy phân mảnh khi capture đúng điểm.
- ICMPv4 Fragmentation Needed và ICMPv6 Packet Too Big mang thông tin cần đối chiếu.
- TCP SYN options có thể chứa MSS, cần đủ snaplen để quan sát.
- Capturing ở host có thể bị ảnh hưởng offload; xem egress/underlay khi cần.

**Không bật capture toàn mạng, không xuất TLS traffic secrets và không lưu payload nhạy cảm** nếu chưa có phê duyệt. Chỉ cần header/timing là đủ cho nhiều giả thuyết PMTU; pcap có thể lộ IP nội bộ, hostname và dữ liệu ứng dụng.

### 15.3. Wireshark: dùng filter phù hợp với điểm đo

~~~text
icmp
icmp.type == 3 && icmp.code == 4
icmpv6
icmpv6.type == 2
tcp.flags.syn == 1
tcp.analysis.retransmission
ip.flags.df == 1
ip.frag_offset > 0
~~~

**Ghi chú:**

- `icmp.type == 3 && icmp.code == 4` tìm IPv4 Destination Unreachable/Fragmentation Needed khi Wireshark decode đúng.
- `icmpv6.type == 2` tìm IPv6 Packet Too Big.
- `tcp.flags.syn == 1` hỗ trợ xem MSS trong SYN/SYN-ACK.
- `tcp.analysis.retransmission` là heuristic về TCP retransmissions; không chỉ ra một mình nguyên nhân packet loss.
- `ip.flags.df == 1` và `ip.frag_offset > 0` là trường IPv4; **không có DF bit tương đương trong IPv6**.
- Tên trường có thể khác theo phiên bản Wireshark và giải mã; filter không thấy packet không tự chứng minh packet không tồn tại.

Đừng coi một Wireshark capture trống do filter sai là chứng cứ. Ghi cả điều kiện capture/display filter và điểm đặt tap.

### 15.4. Đối chiếu hai phía nếu PTB không tới sender

~~~text
Sender A                            Router R                       Receiver B
  |  IP packet lớn + DF -------------->|
  |                                    | Drop do egress MTU
  |                                    | Phát ICMP Frag Needed
  |<--- ICMP PTB ? ---------------------|
  | (A có nhận hay bị chặn/lost?)       |
~~~

Để định vị ICMP PTB bị mất, cần tối thiểu các dữ kiện:

1. Sender thực sự **phát gói lớn** trên wire, không phải local EMSGSIZE.
2. Router/hop có **thấy gói lớn** và có tạo ICMP PTB không.
3. PTB có rời hop và đến sender theo return path không.
4. Sender có nhận/áp dụng thông tin PMTU không.
5. TCP/UDP packetization thay đổi sau PTB hay không.

Không phải lúc nào bạn có quyền capture trên router trung gian; trong trường hợp đó, ghi rõ **phạm vi bằng chứng giới hạn** và dùng log/counters của nhà cung cấp khi có.

## 16. Chẩn đoán từng lớp: DNS, TCP, TLS, HTTP, gRPC và QUIC

Một triệu chứng “gói lớn lỗi” có thể bắt đầu ở nhiều lớp, do đó nên dùng **cây quyết định có thứ tự**:

~~~text
Ứng dụng lỗi theo kích thước dữ liệu?
    |
    +-- DNS/IP chưa ổn -> kiểm tra resolver, route, IPv4/IPv6
    |
    +-- TCP connect fail -> kiểm tra SYN/SYN-ACK, ACL, listener
    |
    +-- TCP connect OK; TLS handshake dừng sau flight lớn
    |       -> xem MSS, retransmission, PTB, certificate/TLS logs
    |
    +-- TLS OK; HTTP headers OK nhưng body lớn treo
    |       -> xem response segmentation, flow control, app/log
    |
    +-- HTTP/2 / gRPC streaming dừng
    |       -> phân biệt stream idle, WINDOW_UPDATE, deadline, MTU
    |
    +-- QUIC/HTTP3 qua UDP fail nhưng HTTPS/TCP OK
            -> xem UDP/443, NAT, QUIC datagrams, PMTU, ALPN
~~~

### 16.1. TCP SYN nhỏ không phải phép đo packet data lớn

Một TCP 3-way handshake dùng packet tương đối nhỏ. TCP `ESTABLISHED` chỉ chứng minh TCP state, chưa chứng minh PMTU đủ cho payload lớn. Nếu gói data lớn retransmit liên tục, cần xem **MSS advertised/actual, route/tunnel MTU, window/ACK và ICMP PTB**.

### 16.2. TLS record size không đồng nhất IP packet size

Một TLS record có thể được chia thành nhiều TCP segments; không lấy độ dài TLS record rồi kết luận mỗi packet IP dài bằng record. TLS 1.3 còn mã hóa nhiều handshake messages, khiến pcap không giải mã khó thấy nội dung. Kết hợp **TCP/IP packet header và TLS endpoint log**, đừng suy từ một record “Application Data” rằng HTTP đã trả dữ liệu.

### 16.3. HTTP 200 headers nhưng body chưa hoàn tất

Nếu proxy đã gửi HTTP 200 headers nhưng một segment response data lớn không đến, client có thể thấy **body bị truncated** hoặc timeout, không nhất thiết nhận HTTP 504. Kiểm tra completion/end-of-stream, Content-Length/chunked state, response bytes và TCP retransmission. Đừng báo “HTTP thành công” từ status 200 ban đầu.

### 16.4. gRPC deadline và HTTP/2 flow control là giả thuyết cạnh tranh

Một gRPC stream có thể bị reset do **client deadline**, **stream idle timeout**, **flow-control window về 0**, **upstream read timeout**, hoặc lỗi PMTU. Nếu packet capture chỉ có TCP retransmission, chưa đủ quy cho PMTU; nếu server log cho thấy không gửi DATA vì WINDOW_UPDATE chưa tới, cần điều tra HTTP/2 flow control và receiver.

### 16.5. QUIC không được chứng minh bằng phép thử TCP/443

HTTP/3/QUIC dùng UDP/443, có packetization và PMTU discovery riêng. TCP ping/HTTPS thành công có thể chỉ nói về **một flow TCP**, không nói được QUIC path. Ghi rõ HTTP version/ALPN `h3` hay `h2` và kết quả client hỗ trợ QUIC.

## 17. Các tình huống thực hành

### Tình huống A — Linux báo local message too long trước khi gửi

**Dữ kiện:**

~~~text
Host interface/tunnel route MTU = 1400
Linux: ping -4 -M do -s 1372 -c 3    -> Echo replies
Linux: ping -4 -M do -s 1472 -c 3    -> local error: mtu=1400
Capture egress không thấy request 1472 trên wire
~~~

**Kết luận:** host/kernel đã áp giới hạn khoảng **1400** cho packet IPv4 trong đường thử; packet 1500 không được gửi theo yêu cầu DF. **Chưa kết luận** mạng xa có hop 1400 hay chỉ là MTU virtual interface cục bộ. Xem route/tunnel/PMTU cache trước khi yêu cầu thay MTU.

### Tình huống B — Router báo Fragmentation Needed nhưng ICMP không tới ứng dụng

Gói IPv4 1500 byte DF=1 đi qua tunnel có egress MTU 1400. Router ghi đã phát ICMP Type 3 Code 4 (MTU 1400); sender capture không thấy ICMP, TCP tiếp tục retransmit segment lớn.

**Giả thuyết:** ICMP PTB bị lọc/mất trên return path, gây PMTU black hole. **Phép kiểm chứng:** capture/log ở router/sender, ACL ICMP liên quan, route về, TCP MSS/PMTU cache. **Không tự mở toàn bộ ICMP**; cho phép loại ICMP cần thiết theo chính sách đã được duyệt.

### Tình huống C — Windows 1472 byte fail, 1372 byte pass

Trên Windows:

~~~text
ping -4 -f -l 1472 -n 3 -> Packet needs fragmentation / no reply
ping -4 -f -l 1372 -n 3 -> 3/3 replies
ping -4 -f -l 1422 -n 3 -> lỗi hoặc PTB
~~~

**Diễn giải:** đường ICMP IPv4/DF có ngưỡng ứng viên trong khoảng thử, có thể liên quan MTU 1400 nếu **có thông điệp Fragmentation Needed chỉ rõ MTU**. Nếu chỉ timeout, còn phải phân biệt ICMP filtering/rate limiting/loss. Không lập tức đặt tất cả NIC MTU=1400.

### Tình huống D — macOS dùng sai flag từ Linux

Một kỹ thuật viên nhập `ping -M do -s 1472` trên macOS; công cụ báo invalid option. Người này kết luận “VPN làm mất ICMP”.

**Đáp án:** đây là **cú pháp không được hỗ trợ**, chưa phải kết quả mạng. Kiểm tra `man ping`, dùng tùy chọn IPv4 DF của đúng macOS build (thường `-D`), giới hạn `-c` và xác định VPN route thực.

### Tình huống E — IPv6 Packet Too Big bị chặn

Client IPv6 gửi packet 1500 qua hop MTU 1280, router tạo ICMPv6 Packet Too Big nhưng security policy chặn trên đường về. TCP handshake và request nhỏ thành công, response lớn/stream có timeout.

**Kết luận có điều kiện:** có bằng chứng cho **IPv6 PMTUD bị gián đoạn** nếu xác minh PTB rời router mà không đến sender. **Không dùng IPv4 DF để thử tương đương** vì IPv6 router không phân mảnh. Cần phép kiểm đúng IPv6, policy ICMPv6 PTB và packetization.

### Tình huống F — TCP MSS clamp giúp HTTP nhưng QUIC vẫn lỗi

Thiết bị tunnel áp TCP MSS clamp phù hợp inner PMTU; HTTPS/TCP tải file ổn. HTTP/3/QUIC qua UDP/443 vẫn mất dữ liệu khi tăng datagram size.

**Diễn giải:** MSS clamp chỉ có tác dụng trực tiếp với TCP SYN/segment sizes, **không sửa QUIC UDP datagrams**. Điều tra QUIC PMTU/UDP path/NAT/firewall và underlay MTU riêng, không kết luận tunnel MTU đã hoàn toàn khỏe.

### Tình huống G — Pcap trên host hiện “TCP packet 8 KB” dù NIC MTU 1500

Host dùng GSO/TSO; tcpdump trên host trước segmentation hiển thị payload lớn, còn capture ở thiết bị mạng sau NIC cho thấy các IP packets đúng MTU.

**Kết luận:** do **offload/capture observation point**, không tự chứng minh gói jumbo thực sự đi qua link MTU 1500. Ghi điểm capture/offload; không tắt offload production chỉ để thuận tiện.

### Tình huống H — DNSSEC response lớn bị timeout, truy vấn A nhỏ được

DNS UDP query A trả lời nhỏ, nhưng một response lớn có DNSSEC/EDNS bị lỗi; capture thấy các fragments bị lọc hoặc response không tới. TCP fallback không hoạt động do ACL/transport policy.

**Hướng điều tra:** kích thước UDP/EDNS, flags TC, fragment loss, DNS-over-TCP, resolver logs. Đây có thể là đường MTU/fragmentation hoặc firewall, không đủ nói DNS authority thiếu record.

### Tình huống I — HTTP Range nhỏ thành công, Range lớn thất bại

Cùng tài nguyên được phép đọc, response 206 cho range nhỏ hoàn tất; range lớn treo nhưng TLS/TCP connect nhanh. Proxy log và TCP capture cho thấy server retransmit gói data ở một hướng; chưa có PTB.

**Giả thuyết:** có thể PMTU black hole, TCP loss/congestion, downstream flow control hoặc backend/proxy buffering. Phải đọc MSS, IP packet length, retransmission ACK, request IDs và đường về; kết quả Range **không tự chứng minh** packet size vượt PMTU.

### Tình huống J — Jumbo frame nội bộ hoạt động, VPN public thất bại

Một server LAN MTU 9000 truyền file tới server cùng VLAN ổn; qua VPN WAN underlay 1500 có overhead, các transfers lớn treo hoặc throughput thấp.

**Hướng điều tra:** route thực, inner/outer MTU, tunnel overhead, PMTU messages, MSS/fragmentation, VPN endpoint capture. Không đổi MTU toàn LAN xuống 1500 hoặc đặt 9000 cho WAN khi chưa xác minh đường và nhu cầu.

## 18. Bài tập tự đánh giá và đáp án

### Bài 1 — IPv4 Echo data cho MTU 1500

Muốn tạo IPv4 ICMP Echo Request có total IP length 1500, IPv4 header 20 và ICMP header 8, đặt payload bao nhiêu?

**Đáp án:** **1472 byte**, theo 1500 − 20 − 8.

### Bài 2 — IPv6 Echo data cho MTU 1500

IPv6 base header 40, ICMPv6 header 8; Echo data phải bằng bao nhiêu?

**Đáp án:** **1452 byte**, theo 1500 − 40 − 8, giả định không extension headers.

### Bài 3 — MTU 1400 thì TCP MSS IPv4 cơ bản bao nhiêu?

Giả định IPv4 header 20 và TCP header 20.

**Đáp án:** **1360 byte** theo 1400 − 20 − 20. Actual segment sizes có thể chịu TCP options, PMTU và stack behavior.

### Bài 4 — Vì sao không dùng Linux ping -f để đặt DF?

Một kỹ thuật viên copy Windows `ping -f -l 1472` sang Linux.

**Đáp án:** trên Linux iputils `-f` thường là **flood ping**, không phải DF, và `-l` không tương đương payload size `-s`. Dùng `ping -4 -M do -s 1472 -c 3` nếu công cụ hỗ trợ, theo quyền.

### Bài 5 — Local EMSGSIZE và remote PTB khác nhau ở đâu?

Linux báo `message too long, mtu=1400` ngay; có bắt buộc packet 1500 đã rời NIC rồi bị router chặn không?

**Đáp án:** **không**. Kernel có thể từ chối cục bộ dựa trên interface MTU hoặc PMTU cache; cần capture egress để biết packet đã rời host chưa.

### Bài 6 — Chỉ ping lớn timeout có đủ nói PMTU thấp?

Ping 100 byte thành công, ping 1472 byte timeout, không nhận PTB.

**Đáp án:** **chưa**. Có thể PMTU black hole, ICMP size policy, rate limit, packet loss, asymmetric route hoặc capture/filter issue. Cần lặp kiểm soát, trace/PTB và thử TCP/UDP thực.

### Bài 7 — IPv6 router có chia fragment để qua MTU 1280 không?

Sender gửi packet IPv6 1500, router tiếp theo chỉ có MTU 1280.

**Đáp án:** **không**. IPv6 router không fragment packet; nó bỏ packet và gửi ICMPv6 Packet Too Big nếu phù hợp. Source điều chỉnh packetization hoặc dùng IPv6 Fragment header khi cần.

### Bài 8 — DNS response lớn bị lỗi nên tăng UDP timeout?

DNS query nhỏ thành công, DNSSEC response lớn bị mất fragments. Giải pháp đầu tiên là tăng timeout client từ 2 lên 20 giây?

**Đáp án:** không. Cần kiểm tra EDNS UDP payload size, TC/TCP fallback, IP fragmentation, PTB và ACL. Tăng timeout có thể chỉ kéo dài thời gian chờ mà không giải quyết packet loss.

### Bài 9 — TLS certificate flight lớn bị treo có chắc cert sai?

TCP và ClientHello thành công, server gửi nhiều TCP segments rồi client TLS timeout.

**Đáp án:** không. Có thể PMTU, retransmission, routing, server processing hoặc certificate verify. Đọc TCP/IP packet trace, MSS, PTB và log TLS certificate/verify trước khi kết luận.

### Bài 10 — TCP MSS clamp có chữa UDP/QUIC không?

Tunnel có MSS clamp 1360 làm HTTPS/TCP hoạt động, nhưng QUIC UDP/443 vẫn fail khi dùng datagram lớn.

**Đáp án:** **không**. MSS là thông số TCP; UDP/QUIC cần packetization/PMTU discovery riêng. Kiểm tra UDP path, tunnel overhead và QUIC logs.

### Bài 11 — IPv6 MTU 1280 thì Echo data bao nhiêu?

Không có IPv6 extension headers, ICMPv6 Echo data nào tạo packet 1280?

**Đáp án:** **1232 byte**, vì 1280 − 40 − 8.

### Bài 12 — IPv4 MTU 1492 thì -s/-l bao nhiêu?

Cần gói IPv4 Echo Request đúng 1492 byte và dùng đúng Linux/Windows.

**Đáp án:** Echo data **1464 byte**; Linux iputils `-s 1464` kèm `-M do`/ `-4`; Windows `-l 1464` kèm `-f`/ `-4`; đều giới hạn số probe.

### Bài 13 — Pcap host lớn hơn MTU chứng minh fragmentation?

Tcpdump trên Linux host thấy một TCP “packet” dài ~8 KB dù MTU interface 1500. Có chắc wire có gói IP 8 KB?

**Đáp án:** chưa. TSO/GSO/GRO/LRO có thể làm host capture hiển thị các buffers lớn; cần điểm capture sau segmentation, SYN MSS và IP length trên wire.

### Bài 14 — Vì sao Echo 1472 pass mà HTTPS vẫn lỗi?

Một client chạy IPv4 DF ping 1472 thành công, nhưng tải HTTPS lớn vẫn treo.

**Đáp án:** ICMP path/chính sách có thể khác TCP flow/hướng; reverse path, TCP MSS, TLS record segmentation, proxy, load balancing, HTTP flow control hoặc application timeout đều có thể liên quan. Cần trace chính TCP connection đang lỗi.

## 19. Mẫu nhật ký đo và báo cáo PMTU

~~~text
Incident / người ghi:
Mốc UTC và cửa sổ sự cố:
Client OS/version, công cụ ping/version:
Client IP, IPv4 hay IPv6, remote IP thực (sau DNS):
Ứng dụng, protocol TCP/UDP/QUIC/HTTP version, URL/RPC:
Source/destination IP:port, route/VRF/VPN/namespace:
Interface thực, interface MTU, underlay/overlay interfaces:
Đã xác minh encapsulation overhead theo cách tính nào:
Giao thức ICMPv4 hay ICMPv6; DF hoặc cách phát IPv6:
Header IP size được giả định, extension/options nếu có:
Kích thước Echo data, IP packet total dự tính:
Lệnh thực dùng và số gói/thời gian/timeout:
Kết quả nhỏ/trung bình/lớn, thứ tự thử, tỷ lệ reply:
Local EMSGSIZE, ICMP Frag Needed hoặc ICMPv6 PTB:
Source của ICMP error, advertised MTU, embedded tuple:
PMTU cache/route state nếu được quan sát:
TCP SYN MSS hai chiều, actual data packets, retrans/ACK:
UDP datagram size/QUIC PMTU logs nếu liên quan:
DNS/HTTP/TLS/gRPC status, deadline, response completeness:
Capture point ingress/egress, snaplen, offload, dropped packets:
Firewall/ACL ICMP/PTB counters ở các hop khi có quyền:
Giả thuyết H1/H2, điều ủng hộ/phản bác:
Phép đo phân biệt ít tác động, quyền thực hiện:
Thay đổi (nếu được phép), baseline, canary, rollback:
Kết quả sau thay đổi và giới hạn kết luận:
~~~

**Ví dụ kết luận có thể kiểm chứng:**

> Trong cửa sổ 02:10–02:14 UTC, client Linux A sử dụng đường IPv4 qua VPN `tun0`. `ip route get` cho biết egress qua tunnel có MTU 1400. Phép thử `ping -4 -M do -s 1372 -c 3` nhận đủ replies; `-s 1472` trả lỗi local `message too long, mtu=1400` và capture egress không thấy gói 1500 byte của phép thử. Dữ kiện xác nhận giới hạn gửi tại host/tunnel đối với phép thử IPv4 DF; **chưa chứng minh** hop xa hơn có PMTU 1400 hay ICMP PTB bị chặn. Bước kế tiếp là đọc cấu hình underlay/encapsulation và đối chiếu TCP MSS/packet size của ứng dụng lỗi, không tăng MTU dựa trên ping đơn lẻ.

Cách viết này tách **quan sát** (lỗi local, route/capture) khỏi **suy luận** (PMTU xa, cấu hình tunnel, firewall).

## 20. Checklist trước khi điều chỉnh MTU hoặc MSS

- [ ] Tôi đã ghi IP đích thực sau DNS, family **IPv4/IPv6**, protocol và source/route/VPN.
- [ ] Tôi phân biệt **interface MTU, PMTU, TCP MSS, ICMP data size và UDP payload**.
- [ ] Tôi tính Echo data đúng: IPv4 `MTU−28`, IPv6 `MTU−48` khi không có options/extension.
- [ ] Tôi không tính Ethernet header/VLAN tag như IP payload overhead theo cách máy móc.
- [ ] Tôi đã xác định encapsulation và underlay/inner MTU, không dùng overhead mặc định tùy tiện.
- [ ] Tôi dùng đúng OS flags: Linux iputils `-M do -s`, Windows `-f -l`, macOS/BSD đúng manual.
- [ ] Tôi không dùng Linux `ping -f` để thử DF vì có thể tạo flood.
- [ ] Tôi giới hạn số probes và timeout, không tự chạy size scan liên tục hoặc tạo tải cao.
- [ ] Tôi ghi thứ tự size thử, mốc UTC, số replies và nội dung local/PTB errors.
- [ ] Tôi phân biệt local EMSGSIZE, ICMP PTB và im lặng do timeout.
- [ ] Với IPv6, tôi nhớ router không phân mảnh và cần ICMPv6 Packet Too Big.
- [ ] Tôi không coi ping timeout là chứng minh mất PMTU, cũng không coi ping pass là HTTPS/gRPC/QUIC khỏe.
- [ ] Tôi đọc TCP SYN MSS, packet length thật, retransmissions, ACK, routes và NAT/ECMP nếu liên quan.
- [ ] Tôi xem offload GSO/TSO/GRO khi pcap host hiển thị packet vượt MTU.
- [ ] Tôi phân biệt UDP/QUIC datagram sizing với TCP MSS clamping.
- [ ] Khi ứng dụng streaming treo, tôi phân biệt PMTU với read/idle timeout, flow control và backend.
- [ ] Tôi xác minh policy ICMPv4 Frag Needed/ICMPv6 PTB theo nguồn/đường thay vì cho phép tất cả ICMP vô điều kiện.
- [ ] Nếu cần thay đổi MTU/MSS/firewall/tunnel, tôi có baseline, owner, canary, giám sát tác động và rollback.
- [ ] Kết luận nêu **phép thử, kích thước, điểm quan sát, bằng chứng, giới hạn và phép kiểm tiếp theo**.

**Kết luận bài học:** chọn kích thước ping đúng không chỉ là tìm con số lớn nhất trả lời. Cần biết **MTU đang đo ở lớp IP**, công thức tính payload của IPv4/IPv6, các **flag khác nhau giữa Linux, Windows và macOS**, vai trò của **IPv4 DF/Fragmentation Needed** và **IPv6 Packet Too Big**, cùng ảnh hưởng của **TCP MSS, UDP datagrams, tunnel overhead và packet capture offload**. Một phép thử tốt có giới hạn, tái hiện được, được ghép với log/capture và chỉ rút ra kết luận trong phạm vi đã đo. Nhờ vậy, người học có thể khoanh vùng PMTU black hole hoặc vấn đề fragmentation mà không phải giảm MTU, bật MSS clamping hoặc thay firewall theo phỏng đoán.

