# Tái tạo dòng thời gian sự cố từ nhiều bản bắt gói

Một ứng dụng HTTPS báo mất gần ba giây mới nhận phản hồi. Capture ở máy khách cho thấy TCP request được gửi đúng lúc, còn capture ở server lại ghi thời điểm nhận request **sớm hơn thời điểm client gửi**. Kỹ sư khác ghép hai tệp pcap, sắp xếp theo Time rồi kết luận «packet đã đi ngược thời gian». Thực ra, đồng hồ của hai máy có thể lệch nhau hàng trăm mili giây hoặc nhiều hơn. Một gói cũng có thể xuất hiện với địa chỉ/cổng khác sau NAT, thậm chí thành **TCP connection mới** sau reverse proxy.

Bài học thuộc chương **Phân tích Wireshark** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là dựng lại **chuỗi sự kiện của cùng một giao dịch mạng qua nhiều điểm quan sát**, đo khoảng chậm ở từng chặng, phân biệt gói không đi qua với gói bị điểm capture bỏ sót, và ghép kết quả với log DNS, TCP, TLS, HTTP/gRPC. Tư duy xuyên suốt: **dùng bằng chứng có nguồn gốc, độ chính xác và giới hạn rõ ràng trước khi thay cấu hình theo phỏng đoán**.

> **Quy ước:** `192.0.2.10` là client; `198.51.100.20` là server; `203.0.113.5` là NAT gateway minh họa. Chúng thuộc dải IPv4 dành cho tài liệu, không phải endpoint cần thử trên Internet. Mọi mốc giờ, thời lượng, tuple, frame số và log trong bài đều **giả định**. Chỉ bắt gói ở mạng/dịch vụ được cấp phép. Pcap có thể chứa IP cá nhân, DNS hostname, token, cookie, nội dung trao đổi hoặc thông tin nội bộ cần bảo vệ.

## 1. Kết quả học tập và câu hỏi cốt lõi

Sau bài, người học có thể:

1. Lập **sơ đồ các điểm capture**: client, gateway ingress/egress, load balancer, proxy và server.
2. Đọc và ghi **metadata nguồn capture** gồm máy, interface, chiều, bộ lọc, thời gian, độ phân giải timestamp, clock sync, snaplen và dropped packets.
3. Ghép **cùng một TCP/UDP/IP packet** qua nhiều điểm bằng tuple, TCP sequence/acknowledgment, packet length, flags và các dấu hiệu phù hợp, kể cả khi NAT thay IP/port.
4. Phân biệt **chênh lệch đồng hồ (clock offset)**, **trôi đồng hồ (clock drift)**, độ trễ truyền thật, độ trễ ở điểm bắt gói và thời gian xử lý ứng dụng.
5. Dùng Wireshark, `tshark`, `editcap` và `mergecap` để phân tích bản **sao** có thể truy vết mà không sửa dữ liệu gốc.
6. Xác định **chặng đầu tiên** có gói bị drop, bị chậm, bị reset hoặc không còn đủ dữ kiện; kiểm tra bằng capture hai chiều và log thiết bị.
7. Trình bày timeline có **độ bất định**, phân biệt quan sát chắc chắn với giả thuyết chưa chứng minh.

Ba câu hỏi dẫn đường là: **Gói nào? Đi qua điểm nào? Đồng hồ của điểm đó đúng tới mức nào?** Nếu thiếu bất kỳ câu trả lời nào, không nên lấy phép trừ timestamp để định tội một thiết bị.

## 2. Một giao dịch, nhiều góc nhìn và nhiều lớp kết nối

Xét tuyến giả định:

~~~mermaid
flowchart LR
    C["A — Client\ncapture trên NIC"] --> G1["B1 — NAT LAN ingress"]
    G1 --> G2["B2 — NAT WAN egress"]
    G2 --> S["C — Server\ncapture trên NIC"]
    S -. "TCP response qua đường về" .-> G2
    G2 -. "Reverse NAT" .-> G1
    G1 -. "Đến client" .-> C
~~~

Ở đường đi, cùng packet có thể mang:

~~~text
Trước NAT — capture A hoặc B1:
  TCP 192.0.2.10:53142  -> 198.51.100.20:443

Sau NAT — capture B2 hoặc C:
  TCP 203.0.113.5:41234 -> 198.51.100.20:443

Chiều về trước reverse NAT:
  TCP 198.51.100.20:443 -> 203.0.113.5:41234

Chiều về sau reverse NAT:
  TCP 198.51.100.20:443 -> 192.0.2.10:53142
~~~

**IP nguồn và source port không nhất thiết giống nhau ở mọi capture**. Ngược lại, nếu có **reverse proxy hoặc TLS termination**, hai phía proxy có thể là **hai TCP connections độc lập**, có TCP sequence space, source port và TLS session khác nhau. Không thể giả định một segment ở client có bản sao từng byte ở server.

| Điểm | Bằng chứng có thể cung cấp | Không thể tự khẳng định |
| --- | --- | --- |
| **A — Client NIC** | Client đã phát SYN/DATA, thấy ACK, FIN/RST, lỗi ICMP tới client | Packet đã rời toàn bộ mạng LAN hoặc tới server |
| **B1 — Gateway ingress** | Packet đã tới cổng vào gateway; 5-tuple phía trong | Packet chắc chắn đã qua ACL/NAT và ra ngoài |
| **B2 — Gateway egress** | Packet qua xử lý gateway, tuple đã NAT; byte đã tới điểm bắt egress | Packet chắc chắn đã tới server/được ứng dụng xử lý |
| **C — Server NIC** | Packet đã tới NIC/capture path phía server; server có phát reply không | Handler HTTP, DB transaction đã thành công |
| **Proxy/LB termination** | Kết nối downstream/upstream riêng, upstream connect, reset reason | Hai `tcp.stream` khác nhau có chung request nếu không có correlation |

Một **transaction ứng dụng** có thể trải qua nhiều flow: DNS query/response, TCP/TLS, retry, HTTP/2 multiplexing, proxy upstream và kết nối mới do load balancer. Bài này bắt đầu từ **một flow/attempt có định danh rõ**, sau đó nối các flow liên quan theo log/trace để hoàn thiện timeline.

### Quan sát và kết luận phải tách đôi

Ví dụ:

> **Quan sát:** Cùng một TCP segment `Seq=5001 Len=1200` xuất hiện tại B1 nhưng không thấy tại B2 trong cửa sổ đã chụp.

> **Giả thuyết:** Gateway đã drop hoặc không forward segment.

Chưa được viết «gateway drop» nếu chưa kiểm **capture filter, packet loss trong trình bắt, offload/hardware fast path, egress interface khác, routing/ECMP và NAT translation**. Nếu firewall drop counter/log khớp tuple và timestamp, giả thuyết mới mạnh hơn.

## 3. Thiết kế điểm bắt trước khi bấm Capture

Để tái tạo timeline, điểm capture cần trả lời câu hỏi cụ thể; thêm nhiều pcap không có metadata đúng đôi khi **làm kết luận kém tin cậy hơn**.

| Hạng mục bắt buộc | Ví dụ ghi nhận | Vì sao quan trọng |
| --- | --- | --- |
| **Thiết bị/điểm bắt** | Client Windows NIC; firewall LAN ingress; firewall WAN egress; server Linux | Xác định gói đã qua đâu và chưa qua đâu |
| **Interface/zone** | `eth0`, `wan0`, VLAN 120, VRF blue, container namespace | Packet có thể đi interface khác theo route |
| **Tuyến và họ IP** | IPv4/TCP, tunnel IPv6, NAT64, proxy TCP termination | 5-tuple có thể đổi, IP inner/outer không giống |
| **Thời gian** | Ngày giờ, timezone, NTP/PTP source/status, clock offset quan sát | Không phép trừ timestamp khi chưa đối chiếu clock |
| **Bộ lọc khi capture** | `host 192.0.2.10 and tcp` | BPF có thể loại sẵn gói cần điều tra |
| **Snaplen** | `-s 160` hoặc `-s 0` theo chính sách | Gói bị truncate có thể thiếu flags/options/payload cần ghép |
| **Dropped packet counters** | tcpdump summary, thiết bị SPAN drop, NIC counters | «Không thấy packet» chưa đủ chứng minh packet không đi |
| **Phiên bản và định dạng** | Wireshark/tshark, pcapng/pcap, hardware timestamp nếu có | Trường, độ phân giải thời gian và giao diện có thể khác |
| **Chính sách dữ liệu** | Ai được phép thu, thời gian lưu, mã hóa/ẩn thông tin | Pcap có thể chứa dữ liệu nhạy cảm |

### Chọn cùng một cửa sổ và flow

Giả định lỗi xảy ra từ 10:00:00 đến 10:00:08. Mọi điểm nên bắt **trước T0** (để có TCP handshake/DNS) và đủ lâu **sau T0** để thấy ACK, retransmission, reset hoặc response. Nếu pcap B bắt đầu khi flow đã established, thiếu SYN tại B **không** có nghĩa gateway chưa từng thấy SYN.

Một phép bắt có giới hạn trên Linux được cấp quyền:

~~~bash
# Bắt TCP và ICMP trong phạm vi đủ hẹp; thay eth0/IP theo máy thật.
# --timeout không phải tham số phổ quát của tcpdump; dùng -c hoặc
# cơ chế giới hạn thời gian được phê duyệt của hệ điều hành.
sudo tcpdump -ni eth0 -s 160 -c 300 \
  'host 192.0.2.10 and (tcp or icmp)'

# Tại WAN sau SNAT phải dùng IP ngoài và đích thực:
sudo tcpdump -ni wan0 -s 160 -c 300 \
  'host 203.0.113.5 and host 198.51.100.20 and tcp'
~~~

Đây là **mẫu lệnh học tập**, không yêu cầu chạy trên mạng sản xuất. `-c 300` giới hạn số gói, không bảo đảm tất cả phase của connection được thu nếu host có nhiều flow. Khi cần payload phục vụ kiểm chứng được phép, cân nhắc snaplen lớn hơn theo chính sách; tránh ghi TLS keys, cookies, bearer tokens và dữ liệu khách hàng vào tệp chia sẻ.

**Đừng dùng cùng một BPF filter chứa địa chỉ trước NAT ở cả WAN và LAN.** Packet sẽ đổi IP:port sau dịch địa chỉ. Đừng chỉ bắt `tcp port 443` nếu cần chứng minh đường **DNS lookup**, **ICMP lỗi PMTU** hay UDP/QUIC trước khi HTTPS hoạt động.

## 4. Đồng hồ nào tạo ra timestamp trong pcap?

Mốc `frame.time` trong Wireshark là **thời điểm hệ thống capture gắn cho frame ở điểm đó**, không phải thời điểm server handler chạy hoặc thời điểm người dùng nhìn thấy kết quả. Nó có thể xuất phát từ kernel, driver, NIC hardware timestamp, thiết bị chuyên dụng hoặc quá trình SPAN/mirror; cách lấy và độ chính xác phụ thuộc nền tảng.

### Ba yếu tố cần phân biệt

| Yếu tố | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Clock offset** | Đồng hồ gateway nhanh hơn client 100 ms | Gói ở gateway có timestamp «muộn hơn» dù delay thật chỉ 25 ms |
| **Clock drift / rate error** | Gateway đi nhanh thêm vài ms trong 30 phút | Dùng một offset ở đầu capture khiến cuối capture bị lệch |
| **Timestamp uncertainty / jitter** | Software capture, scheduler, SPAN batching, clock resolution | Hai gói cách nhau vài micro giây chưa chắc đo được chính xác |

**Timezone** chủ yếu là cách hiển thị timestamp tuyệt đối. Một pcap lưu epoch có thể được Wireshark hiển thị theo múi giờ máy đọc file; thời gian local `10:00:00+07:00` không được trừ trực tiếp với `03:00:00Z` như hai thời điểm khác nhau. Hãy quy đổi thống nhất về UTC/epoch khi ghép logs và ghi timezone của các hệ thống.

### Khi có NTP hoặc PTP

- **NTP** giúp đồng bộ thời gian nhưng không đảm bảo hai host luôn có offset bằng 0 hoặc precision microsecond, đặc biệt khi network jitter cao.
- **PTP/hardware timestamps** có thể cải thiện precision đáng kể nếu toàn đường capture được triển khai và đồng bộ đúng; không tự khẳng định mọi NIC có PTP đều chính xác.
- Thông tin `clock synchronized` trong log cần có **trạng thái tại lúc sự cố**, không lấy trạng thái «đã sync» sau sự cố làm bằng chứng tuyệt đối.
- Nếu không đo được offset/drift, chỉ dùng **thời lượng tương đối trên cùng một capture** và báo khoảng không chắc chắn khi so hai máy.

## 5. Đọc mốc thời gian trong Wireshark cho đúng

Wireshark có các cách hiển thị thời gian ở **View → Time Display Format** (tên menu có thể thay theo phiên bản):

| Dạng | Ví dụ | Công dụng |
| --- | --- | --- |
| **Absolute date/time** | `2026-12-08 10:00:00.125+07:00` | Ghép với log gateway/server đã biết timezone |
| **Epoch seconds** | Một số giây Unix và phần lẻ | Dễ chuẩn hóa giữa hệ thống, cần chú ý precision |
| **Seconds since beginning/reference** | `0.125000` | Xem tiến trình bên trong **một capture** |
| **Delta from previous captured** | `0.000100` | Khoảng cách giữa frame hiện tại và frame trước trong file |
| **Delta from previous displayed** | `0.025000` | Khoảng cách giữa hai packet **đang hiển thị sau filter** |

Các display fields thường dùng:

~~~text
frame.number
frame.time
frame.time_epoch
frame.time_relative
frame.time_delta
frame.time_delta_displayed
frame.len
frame.cap_len
~~~

**`frame.time_delta` không phải thời gian kể từ packet trước trong TCP stream** nếu pcap chứa nhiều flow. Khi lọc riêng một flow, `frame.time_delta_displayed` phù hợp hơn để tìm khoảng trống giữa các packet **đang hiển thị**. Nhưng với hai capture từ hai đồng hồ, bạn vẫn phải **hiệu chỉnh offset/drift trước khi so thời điểm tuyệt đối**, dù display filter đã đúng.

### Một ví dụ dễ nhầm delta

~~~text
Frame  Time relative    Flow
100    1.000000        TCP stream 4, SYN
101    1.005000        DNS transaction khác
102    1.010000        TCP stream 8, ACK
103    1.030000        TCP stream 4, SYN-ACK
~~~

Khoảng SYN→SYN-ACK của stream 4 ở cùng điểm capture là **30 ms**. Nhưng `frame.time_delta` của frame 103 so frame 102 chỉ là **20 ms**. Sau khi lọc `tcp.stream == 4`, `frame.time_delta_displayed` giữa 100 và 103 là **30 ms**. Chú ý `tcp.stream` là nhãn **cục bộ của từng pcap**, không dùng số stream 4 để ghép một pcap trên server với pcap ở client.

## 6. Ghép đúng một packet giữa hai bản capture

Để nói «đây là cùng một packet tại A và B», cần một **dấu vân tay đủ nhiều thành phần**, xét cả các trường có thể thay đổi trên đường.

| Thành phần | Packet TCP qua router/NAT thông thường | Điểm dễ nhầm |
| --- | --- | --- |
| IP source/destination | Có thể đổi khi NAT; IP inner/outer khác khi tunnel | Không đòi IP source phải giống nhau trước/sau NAT |
| TCP source/destination ports | Source port có thể bị SNAT; destination port bị DNAT | Dùng NAT translation log và phía/chiều của gói |
| **TCP sequence và ACK** | Thường được giữ nếu chỉ NAT L3/L4 và không có TCP proxy | TCP proxy/SYN proxy hoặc sequence adjustment có thể làm khác |
| **TCP flags** | SYN, ACK, FIN, RST, PSH giúp phân loại | Nhiều packet có cùng flags; không đủ để định danh |
| **TCP payload length** | Hữu ích cùng Seq/Ack; có thể khác do segmentation/coalescing | TSO/GSO/GRO, middlebox normalization, MSS |
| **TCP timestamp option TSval/TSecr** | Có thể là điểm bổ trợ nếu được truyền qua | Không phải packet nào cũng có; có thể bị middlebox đổi/bỏ |
| **IPv4 Identification** | Có ích với IP fragments và một số loại gói | ID 16-bit lặp; NAT/encapsulation có thể đổi; DF=1 có quy tắc riêng |
| **TTL/Hop Limit** | Thường giảm qua router | Không dùng TTL khác để phủ nhận cùng packet |
| **MAC source/destination** | Thay đổi ở từng link Ethernet | Địa chỉ MAC chỉ mô tả link cục bộ |
| **IP/TCP checksum** | IP checksum đổi khi TTL/IP đổi; TCP checksum đổi khi NAT | NIC offload khiến capture hiển thị checksum chưa tính xong |
| **Payload fingerprint (nếu hợp lệ)** | Có thể giúp khi data bytes giống nhau ở hai điểm | TLS termination/proxy có thể đổi data; hạn chế xử lý payload nhạy cảm |

**Khuyến nghị:** chọn nhiều thuộc tính độc lập như **TCP Seq/Ack + Len + Flags + địa chỉ/port sau mapping + hướng + vị trí trong timeline**, thay vì dùng một trường đơn lẻ. Khi không có SYN, sử dụng vài packet liên tiếp theo sequence để giảm khả năng trùng ngẫu nhiên.

### Ví dụ ghép một packet TCP qua SNAT

~~~text
Capture A, client side:
  time=10:00:00.050
  192.0.2.10:53142 -> 198.51.100.20:443
  TCP [PSH,ACK] Seq=1001 Ack=7001 Len=512

Capture B, WAN side:
  time=10:00:00.170  (đồng hồ B có thể lệch)
  203.0.113.5:41234 -> 198.51.100.20:443
  TCP [PSH,ACK] Seq=1001 Ack=7001 Len=512

Gateway NAT table/log:
  192.0.2.10:53142 <-> 203.0.113.5:41234
  destination=198.51.100.20:443
~~~

Nếu B chỉ nhanh hơn A **100 ms** và delay thực **20 ms**, hai timestamps trên hoàn toàn hợp lý. Nhưng sự giống nhau của Seq/Ack/Len chưa đủ để nói chắc chắn nếu pcap có nhiều flow reuse cùng tuple; phải kiểm **đúng phiên TCP, hướng và thời điểm tạo session**.

### TCP relative sequence numbers và nhãn stream

Wireshark thường hiển thị **relative Seq/Ack**, trong đó SYN ban đầu có thể hiện `Seq=0`. Nếu A bắt được từ SYN nhưng B bắt giữa phiên, các số relative có thể **không cùng gốc**. Để so:

1. Kiểm TCP sequence thật, ví dụ trường `tcp.seq_raw` nếu phiên bản dissector hỗ trợ.
2. Hoặc xác định ISN/gốc số tương đối của **cùng connection** rồi quy đổi.
3. Nếu NAT là **TCP proxy** thực thụ, không thể áp phép trừ ISN trực tiếp như một flow được forward.
4. `tcp.stream==4` trong A và `tcp.stream==4` trong B **không bảo đảm cùng phiên**.

Với các trường bị NAT rewrite, cách kiểm hợp lệ là ghép **entry NAT/conntrack** rồi đối chiếu TCP sequence, direction và time; không cố ghép chỉ bằng `ip.addr` gốc trên cả hai bản.

## 7. Ghép các giao thức khác: DNS/UDP, ICMP, IPv6, QUIC và HTTP

### 7.1. DNS qua UDP

UDP không có TCP SYN, Seq/Ack hoặc retransmission nội tại. Để ghép DNS query ở client với query đi tới resolver, dùng:

- IP nguồn/đích, UDP source/destination port theo từng chặng (có thể bị NAT).
- **DNS Transaction ID**, QNAME, QTYPE, opcode và dấu query/response.
- Kích thước DNS message, EDNS metadata nếu phù hợp.
- Timestamp và thứ tự các query/retry cùng tên, vì DNS ID **có thể tái sử dụng**.

~~~text
A: 192.0.2.10:55001 -> 198.51.100.53:53
   DNS ID=0x1a2b QNAME=api.example.test QTYPE=AAAA

B: 203.0.113.5:42201 -> 198.51.100.53:53
   DNS ID=0x1a2b QNAME=api.example.test QTYPE=AAAA
~~~

Khi client dùng **DoH/DoT** hoặc DNS proxy, upstream transaction có thể đổi source port, DNS ID, protocol hoặc được cache và **không tạo query mới**. Khi đó pcap đơn thuần có thể không nối được từng query; cần resolver/proxy logs và request ID nếu có.

### 7.2. ICMP Echo và lỗi ICMP

Để ghép ICMP Echo, so **type, identifier, sequence number, data length/pattern** nếu đã được phép thu và IP source/destination. NAT có thể viết lại ICMP identifier hoặc quoted packet trong lỗi ICMP. Với ICMP Destination Unreachable hoặc Fragmentation Needed, phải đọc **quoted original IP header/transport bytes**, không nhầm outer IP source của ICMP (thường là router) với server ứng dụng.

### 7.3. IPv4 fragments và encapsulation

Một IPv4 datagram có thể thành nhiều IP fragments có **MF**, **Fragment Offset**, **Identification** và thời điểm khác nhau. Fragment không đầu thường **không chứa TCP/UDP ports** để BPF theo cổng nhận diện. Nếu capture filter chỉ là `udp port 443`, các fragment không đầu có thể bị loại ngay từ đầu. Để ghép, dùng IP nguồn/đích, IP Protocol, ID, offset, MF và context NAT/tunnel.

Qua VPN/tunnel, pcap tại WAN có thể chứa **outer IPv4/IPv6** trong khi phía trong có **inner flow**. Một outer packet có thể mang inner packet mã hóa, không có TCP headers gốc để so trực tiếp; phải dùng tunnel counters, SPI/peer metadata hoặc capture hợp lệ sau decapsulation. Không giả định hai pcap cùng nhìn thấy cùng một header.

### 7.4. QUIC/HTTP/3

QUIC chạy trên UDP và có **Connection ID**, packet numbers và stream state theo khả năng quan sát/decryption. NAT rebinding có thể đổi 5-tuple nhưng QUIC logic vẫn tiếp tục nếu triển khai hỗ trợ migration. Do vậy **đổi source port không tự chứng minh reconnect**. Một phần QUIC header/payload được bảo vệ; để biết packet/frame nào ACK/mất, cần endpoint QUIC telemetry hoặc cơ chế giải mã được cấp phép, không suy từ UDP Length riêng lẻ.

### 7.5. TLS và L7 proxy

Với HTTPS, TLS records trong TCP stream thường **không cho phép đọc HTTP status, gRPC trailers hay request ID từ pcap thụ động**. Khi proxy terminate TLS, dữ liệu upstream có thể được **mã hóa lại** hoặc chuyển giao thức; không còn cùng byte sequence. Phải nối **HTTP trace ID, server/proxy request logs, connection IDs và thời điểm upstream request**. **Không thu private key hay bật session key logging trên production** chỉ để làm cho hai file pcap «giống nhau».

## 8. Hiệu chỉnh lệch đồng hồ: đo offset thay vì đoán

Gọi:

- `t_A`: timestamp do capture A gắn cho một packet.
- `t_B`: timestamp do capture B gắn cho **chính packet đó**.
- `δ`: clock offset `clock_B − clock_A`.
- `d_AB`: thời gian thực packet đi từ điểm A đến B, luôn không âm theo thứ tự quan sát phù hợp.

Với **một packet đi từ A tới B**:

\[
t_{B,\mathrm{in}}-t_{A,\mathrm{out}}=\delta+d_{AB}
\]

Phép trừ timestamp raw giữa hai máy gồm **cả offset và thời gian truyền**, nên **không được xem ngay là one-way network latency**. Nếu packet ở B muộn 125 ms so với A, điều đó không có nghĩa packet thật đã đi 125 ms.

Nếu có **một packet khác đi từ B về A**, và đồng hồ không trôi đáng kể trong khoảng đo:

\[
t_{A,\mathrm{in}}-t_{B,\mathrm{out}}=-\delta+d_{BA}
\]

Từ hai quan sát, ta suy ra **tổng delay hai hướng**:

\[
d_{AB}+d_{BA}=(t_{B,\mathrm{in}}-t_{A,\mathrm{out}})
                 +(t_{A,\mathrm{in}}-t_{B,\mathrm{out}})
\]

**Không thể tự tách offset và hai one-way delays từ đúng hai hiệu số mà không thêm giả định.** Nếu khoảng đường và queue hai chiều gần đối xứng, có thể **ước lượng**:

\[
\hat\delta \approx \frac{(t_{B,\mathrm{in}}-t_{A,\mathrm{out}})
                      -(t_{A,\mathrm{in}}-t_{B,\mathrm{out}})}{2}
\]

\[
\hat d\approx\frac{(t_{B,\mathrm{in}}-t_{A,\mathrm{out}})
                 +(t_{A,\mathrm{in}}-t_{B,\mathrm{out}})}{2}
\]

Đây là **ước lượng dưới giả định gần đối xứng**, không phải chứng minh one-way delay tuyệt đối. Đường đi/về có thể khác route, tải, queue và điểm timestamp; sai số có thể lớn dù công thức đúng về đại số.

### Bài toán số: gateway nhanh hơn client 100 ms

Giả định hai capture A (client) và B (gateway) có các timestamp:

| Sự kiện | Điểm capture | Timestamp theo clock của điểm đó |
| --- | --- | --- |
| Client gửi TCP SYN | A, outbound | **10:00:00.000** |
| Chính SYN tới gateway | B, inbound | **10:00:00.125** |
| Gateway gửi TCP SYN-ACK về (ví dụ giao dịch khác hoặc gateway endpoint) | B, outbound | **10:00:00.150** |
| Chính SYN-ACK đến client | A, inbound | **10:00:00.075** |

Để tránh hiểu nhầm topology, ở bài số này giả sử **B có khả năng trực tiếp phát packet chiều về phù hợp** hoặc là điểm capture cho packet phản hồi từ tuyến phía B. Điều quan trọng là **so đúng cùng packet ở hai đầu mỗi chiều**, không chỉ so SYN từ client với một TCP ACK của giao dịch khác.

Ta tính:

~~~text
Hiệu timestamp chiều A -> B:
  00.125 - 00.000 = +125 ms

Hiệu timestamp chiều B -> A:
  00.075 - 00.150 = -75 ms

Ước lượng offset B - A nếu đường gần đối xứng:
  delta = (125 - (-75)) / 2 = +100 ms

Ước lượng một chiều:
  (125 + (-75)) / 2 = 25 ms
~~~

Sau khi dịch clock B **lùi 100 ms**, các mốc trở thành:

~~~text
Client A:   SYN out      00.000
Gateway B:  SYN in       00.025  (raw 00.125 - 0.100)
Gateway B:  SYN-ACK out  00.050  (raw 00.150 - 0.100)
Client A:   SYN-ACK in   00.075
~~~

Hai chiều đều có khoảng **25 ms theo giả định**. Gateway có thêm **25 ms** giữa nhận SYN và gửi SYN-ACK trong ví dụ; khoảng đó không phải wire propagation delay. Dùng **timestamps của cùng packet tại hai điểm** để đo link/path transit; còn thời gian giữa **hai packets khác nhau ở cùng điểm** có thể gồm xử lý, chờ ứng dụng và queue.

### Quy tắc biên (bounds) khi không tin giả định đối xứng

Vì `d_AB ≥ 0`, từ packet A→B có `δ ≤ t_Bin − t_Aout`. Vì `d_BA ≥ 0`, từ packet B→A có `δ ≥ −(t_Ain − t_Bout)`. Do đó:

\[
-(t_{A,\mathrm{in}}-t_{B,\mathrm{out}})
\leq \delta \leq
(t_{B,\mathrm{in}}-t_{A,\mathrm{out}})
\]

Trong ví dụ, offset thuộc khoảng **75–125 ms**, rồi giả định đối xứng cho ước lượng **100 ms**. Khoảng này chưa tính sai số timestamp/capture pipeline; khi clock drift hoặc queuing lớn, bounds cần dựa trên nhiều mẫu và báo độ bất định rộng hơn.

**Cảnh báo:** Nếu hai capture không ở endpoint trực tiếp của một chặng, packet đi qua router/proxy và điểm đặt khác nhau, `d_AB` có thể chứa nhiều hop/queue. Công thức vẫn mô tả **tổng thời gian quan sát giữa A và B** nếu bạn đã ghép đúng cùng packet, chứ không tách được delay của từng hop trung gian.

## 9. Clock drift: tại sao một phép time shift không đủ cho capture dài?

Một cách viết đơn giản cho đồng hồ B so với A:

\[
\mathrm{clock}_B(t)\approx \alpha\,\mathrm{clock}_A(t)+\beta
\]

Trong đó `β` mô tả offset gần mốc quy chiếu, còn `α` mô tả tỉ lệ chạy nhanh/chậm. `α=1` nghĩa là không có drift theo mô hình; `α≠1` khiến sai lệch **thay đổi theo thời gian**. Một bản bắt 5 phút có thể dùng một shift đủ chính xác cho nhu cầu phân tích thô, nhưng bản bắt nhiều giờ có thể cần kiểm lại tại đầu/giữa/cuối.

### Ví dụ nhận diện drift

Giả sử dựa trên các packet đối sánh hợp lệ:

~~~text
Ở đầu capture: offset B-A ước lượng +100 ms
Sau 10 phút:  offset B-A ước lượng +106 ms
Sau 20 phút:  offset B-A ước lượng +112 ms
~~~

Nếu số liệu đủ tin cậy và điều kiện đường tương tự, B có thể đang **chạy nhanh hơn A khoảng 6 ms/10 phút** hoặc có sự kiện clock adjustment. Đừng lấy thay đổi đó làm drift chắc chắn khi các mốc đã dùng trải qua **thay đổi queue/path** hoặc một thiết bị NTP vừa step clock. Nên dùng **nhiều packet pairs**, đường hai chiều, log time-sync và phương pháp robust với outliers.

Nếu chỉ cần biết «gói đến gateway trước hay sau server xử lý 3 giây», offset có sai số vài ms có thể chấp nhận. Nếu mục tiêu là xác định «latency một chiều tăng 200 microsecond», **NTP software timestamp và một phép time shift thủ công thường không đủ**. Phải công bố độ phân giải, phương thức sync và error bounds tương ứng với kết luận muốn đưa ra.

### Hiệu chỉnh drift không được bịa ra timestamps mới

Giữ nguyên **pcap gốc**, lưu phương trình/biến đổi, điểm neo và giả định. Nếu cần một bản phân tích đã hiệu chỉnh, tạo **bản sao** và đánh dấu rõ đây là **derived timeline**, không phải dữ liệu gốc. Dịch tất cả timestamps theo một hằng số chỉ sửa **offset**, không sửa **drift**. Việc làm thẳng thời gian qua nhiều anchors cần công cụ thích hợp và kiểm soát sai số; không gọi kết quả đã chỉnh là «capture nguyên bản».

## 10. Công cụ thực tế: Wireshark, tshark, editcap và mergecap

Quy trình nên gồm **đọc gốc → chọn flow → ghép packet → ước lượng offset/drift → tạo bản sao đã chỉnh → kiểm tra → dựng bảng sự kiện**. Đừng gộp ngay các capture có đồng hồ không đồng bộ rồi tin thứ tự sắp xếp của Wireshark.

### 10.1. Wireshark: tìm flow và xuất các mốc

Trong từng bản capture **riêng**:

1. Ghi tên file, điểm bắt, thời gian, capture/drop info và timezone.
2. Dùng **Statistics → Conversations** để tìm địa chỉ và cổng; chọn packet liên quan rồi dùng **Follow → TCP Stream** khi thích hợp. Tên menu có thể thay đổi theo phiên bản.
3. Chọn đúng `tcp.stream` trong **từng file**; stream index ở client không nhất thiết bằng server.
4. Đổi **View → Time Display Format** sang absolute/epoch để đọc gốc, rồi thử relative/delta để xem nội bộ một file.
5. Dùng **custom columns** như `frame.time_epoch`, `frame.number`, `ip.src`, `tcp.seq_raw`, `tcp.ack_raw`, `tcp.len`, `tcp.flags` nếu phiên bản hỗ trợ.
6. Tìm **các packet anchors** ở cả hai capture: SYN, SYN-ACK, ACK/Data với Seq/Ack/Len có khả năng phân biệt tốt.
7. Có thể sử dụng tính năng **Edit → Time Shift** nếu Wireshark phiên bản đó hỗ trợ. Ghi lại số shift, kiểm đơn vị và chỉ áp lên **bản sao** được quản lý.

**Display filters tham khảo**, từng dòng là một phép lọc độc lập:

~~~text
tcp && ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20
tcp.stream == 7
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.zero_window
icmp.type == 3 && icmp.code == 4
frame.time_epoch
~~~

`frame.time_epoch` riêng lẻ là **field** để hiển thị/trích xuất, không phải tiêu chí lựa chọn một flow. Với IPv6, dùng `ipv6.addr` và ICMPv6 filter phù hợp. Với NAT, bản B cần lọc địa chỉ sau NAT chứ không chỉ copy filter từ A.

### 10.2. tshark: trích bảng có thể kiểm toán

Trên máy phân tích **được phép xử lý các pcap** (đường dẫn là tên ví dụ):

~~~bash
# Xem TCP packets của một stream trong capture CLIENT:
tshark -r client.pcapng \
  -Y "tcp.stream == 7" \
  -T fields -E header=y -E separator=, -E quote=d \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.seq_raw -e tcp.ack_raw -e tcp.len -e tcp.flags

# Sau NAT trên capture WAN, chỉ số stream có thể khác:
tshark -r gateway-wan.pcapng \
  -Y "tcp && ip.addr == 198.51.100.20" \
  -T fields -E header=y -E separator=, -E quote=d \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.seq_raw -e tcp.ack_raw -e tcp.len -e tcp.flags
~~~

Chức năng/field names phụ thuộc phiên bản tshark; xác nhận trường có sẵn trong bản dùng. Với IPv6, cần thêm `-e ipv6.src` và `-e ipv6.dst`. **Không tự động merge dòng theo `tcp.seq_raw` đơn lẻ**: TCP sequence 32 bit có thể wrap, retransmission có thể lặp Seq/Len, và nhiều connections có thể tái sử dụng cùng tuple sau một thời gian.

Các tùy chọn `-Y` là **display filter trên pcap đã ghi**, không hồi phục những packet bị capture filter bỏ trước đó. Cờ `-T fields` giúp tạo cột, nhưng bản CSV trích xuất từ pcap cũng có thể chứa địa chỉ/metadata nhạy cảm.

### 10.3. editcap: dịch timestamp trên bản sao

Giả sử phân tích đã ước lượng **đồng hồ của gateway nhanh hơn client 100 ms**, và giả định offset gần cố định trong cửa sổ nhỏ:

~~~bash
# Tạo file mới với toàn bộ timestamp gateway LÙI 0.100 giây.
# Không ghi đè file gateway-original.pcapng.
editcap -t -0.100 gateway-original.pcapng gateway-aligned.pcapng
~~~

`-t` là cách điều chỉnh thời gian của `editcap` trong các phiên bản có hỗ trợ; kiểm `editcap -h` tại máy phân tích trước khi áp. Số âm được dùng vì B đang **nhanh hơn** tham chiếu A. Một shift `-0.100` không có nghĩa gateway truyền gói nhanh 100 ms; nó chỉ thay **tọa độ thời gian** để so hai điểm capture.

Nếu offset đã được đo với mức bất định ±20 ms, shift không biến dữ liệu thành phép đo chính xác ±1 µs. Nếu drift thay đổi trong giờ ghi, một shift cố định chỉ phù hợp trong khoảng nhỏ. **Không sửa pcap nguyên bản rồi xóa dấu vết giá trị offset đã dùng**.

### 10.4. mergecap: chỉ merge sau khi đã kiểm thời gian

~~~bash
# Ghép các tệp cùng hệ quy chiếu thời gian thành bản làm việc mới:
mergecap -w merged-aligned.pcapng \
  client-original.pcapng gateway-aligned.pcapng
~~~

`mergecap` thường sắp gói theo timestamp khi merge; thao tác này **không tự đo hoặc sửa clock skew**. Nó không biết gói nào là bản sao ở hai điểm bắt. Vì vậy sau merge, bạn có thể thấy **hai dòng Wireshark cho cùng một packet vật lý đi qua hai tap**, chứ không phải sender gửi hai packet khác nhau. Không đếm mỗi dòng của merged capture là một network transmission độc lập.

Đặc biệt, `tcp.stream` và dissected flow indexes có thể được **đánh số lại** sau merge. Giữ bản đối chiếu **file + frame number ban đầu**, tên interface/section khi pcapng lưu được metadata, và packet anchors/tuple để truy nguồn. Nếu thiết bị/format không giữ metadata điểm đo, **không dùng bản merged làm nguồn duy nhất**.

### 10.5. Kiểm kết quả sau chỉnh time

Với vài packet anchors đã chọn, kiểm:

- Thứ tự **cùng packet**: timestamp ở điểm trước phải đến không muộn hơn điểm sau trong sai số đã biết.
- Timestamp sau shift không làm thay đổi **khoảng cách giữa hai packet trong chính một capture** (khi shift hằng số).
- Các hiệu số A→B và B→A có độ lớn hợp lý, không tạo delay âm vượt bất định.
- TCP Seq/Ack/Len và NAT mapping vẫn khớp, kể cả khi dòng trong merged capture được sắp lại.
- Ghi rõ **bản gốc, bản chỉnh, phép dịch, anchors và giả định** trong biên bản.

## 11. Bài thực hành ba điểm: dựng timeline sau khi chỉnh clock

Giả sử có ba capture trên một đường **client → NAT gateway → server**:

- **A — Client** được chọn làm đồng hồ tham chiếu.
- **B — NAT gateway** nhanh hơn A **100 ms** theo ước lượng đã kiểm từ nhiều packet.
- **C — Server** chậm hơn A **60 ms** theo ước lượng phù hợp.

Ta có các mốc **thời gian thật quy chiếu về đồng hồ A** (đây là mô phỏng có chủ đích, không phải phép đo ngoài đời):

| Sự kiện và cùng packet/phase | Điểm | Thời gian raw tại điểm | Thời gian đã quy chiếu về A |
| --- | --- | --- | --- |
| Client gửi SYN | A outbound | **10:00:00.000** | **00.000 s** |
| SYN tới gateway LAN | B ingress | **10:00:00.110** | **00.010 s** |
| SYN ra gateway WAN, đã SNAT | B egress | **10:00:00.112** | **00.012 s** |
| SYN tới server | C ingress | **09:59:59.972** | **00.032 s** |
| Server gửi SYN-ACK | C egress | **09:59:59.977** | **00.037 s** |
| SYN-ACK về gateway WAN | B ingress | **10:00:00.157** | **00.057 s** |
| SYN-ACK ra gateway LAN | B egress | **10:00:00.160** | **00.060 s** |
| Client nhận SYN-ACK | A ingress | **10:00:00.070** | **00.070 s** |
| Client gửi request-side TCP data | A outbound | **10:00:00.080** | **00.080 s** |
| Cùng data tới gateway LAN | B ingress | **10:00:00.190** | **00.090 s** |
| Cùng data ra gateway WAN | B egress | **10:00:00.193** | **00.093 s** |
| Cùng data tới server | C ingress | **10:00:00.055** | **00.115 s** |
| Server gửi response-side TCP data đầu | C egress | **10:00:01.555** | **01.615 s** |
| Response data về gateway WAN | B ingress | **10:00:01.735** | **01.635 s** |
| Response data ra gateway LAN | B egress | **10:00:01.737** | **01.637 s** |
| Client nhận response data | A ingress | **10:00:01.647** | **01.647 s** |

**Cách tính lại thời gian raw**:

~~~text
Capture B (nhanh +100 ms):
  corrected_B = raw_B - 0.100 s

Capture C (chậm -60 ms):
  corrected_C = raw_C + 0.060 s

Capture A:
  corrected_A = raw_A
~~~

Mốc **09:59:59.972** tại C là **32 ms sau 10:00:00.000 của A** trên timeline đã chỉnh, không phải server nhận packet 28 ms trước khi client gửi.

### 11.1. Tính độ trễ theo cùng một packet

Ví dụ với **TCP SYN**, giả định các điểm capture cùng ghi được chính SYN đó:

~~~text
Client A out -> gateway B LAN in:
  00.010 - 00.000 = 10 ms

Gateway B LAN in -> B WAN out:
  00.012 - 00.010 = 2 ms

Gateway B WAN out -> server C in:
  00.032 - 00.012 = 20 ms

Tổng A out -> C in:
  00.032 - 00.000 = 32 ms
~~~

Với **SYN-ACK** chiều về:

~~~text
Server C out -> gateway B WAN in: 00.057 - 00.037 = 20 ms
Gateway B WAN in -> B LAN out:    00.060 - 00.057 =  3 ms
Gateway B LAN out -> client A in: 00.070 - 00.060 = 10 ms
~~~

Khoảng 2 ms/3 ms ở gateway là **thời gian giữa hai điểm quan sát** tại gateway (có thể gồm queue, processing, timestamp/capture pipeline), không phải «CPU xử lý NAT chính xác 2 ms» nếu không có instrument chuyên dụng. Khoảng 10/20 ms cũng **chỉ là one-way estimate** khi offset đã được hiệu chỉnh đúng; công bố độ bất định của offset, đường đi và điểm tap.

### 11.2. Xác định chặng chậm thật

Client phát TCP data lúc `00.080`, server nhận lúc `00.115` → **35 ms** theo các điểm đã chỉnh. Server **bắt đầu gửi response-side TCP data** lúc `01.615` → chênh từ lúc data tới server đến data đầu rời server là **1.500 giây**. Response đi từ server tới client trong khoảng `01.647 − 01.615 = 32 ms`.

Điều đó hỗ trợ nhận định: **phần lớn khoảng chờ của giao dịch nằm giữa lúc TCP data tới server và lúc TCP data phản hồi bắt đầu rời server**, chứ không nằm ở WAN transit cho những packet đã đối sánh. Nhưng **1.500 giây chưa thể gọi là handler time**: nó có thể gồm TLS handshake, request chưa đủ byte, queue, application processing, downstream database hoặc proxy. Phải xem **TCP ACK progression, TLS/HTTP phase và log handler** trước khi quy lỗi backend.

### 11.3. Không tự gán TCP data thành HTTP request

Giao dịch có thể dùng TLS và HTTP/2, nên `TCP data at 00.080` chưa chắc là **HTTP request hoàn chỉnh**; `response TCP data at 01.615` chưa chắc là HTTP status `200`. Nếu cần phân biệt TTFB/application time, lấy **client instrumentation và server/proxy request logs** được phép, hoặc dữ liệu giải mã hợp lệ. TCP pcap chỉ chứng minh **byte truyền và thời gian quan sát**, không chứng minh thông điệp nghiệp vụ.

## 12. Khi một packet không xuất hiện ở điểm kế tiếp

Nguyên tắc chẩn đoán: **«A thấy, B không thấy» là dấu hiệu cần kiểm, không phải kết luận drop**. Có ít nhất năm khả năng:

1. Packet thật sự bị **ACL/firewall/NAT/queue drop** giữa hai điểm.
2. Packet đi **đường khác** vì ECMP, policy routing, failover hoặc tunnel; B không phải điểm thực nó đi qua.
3. Filter ở B **không khớp** do NAT, IP version, VLAN, tunnel, fragmentation hoặc cổng khác.
4. B **bắt thiếu packet** do buffer overflow/SPAN oversubscription, snaplen, hardware offload/fast path hoặc capture bắt đầu quá muộn.
5. «Packet được so» **không thực sự cùng packet**: khác TCP connection, sequence relative, proxy termination, IP fragment hoặc retry.

### Bảng phân biệt tại các điểm A/B/C

| Quan sát có kiểm chứng | Nghi vấn ưu tiên | Điều phải xác minh trước khi kết luận |
| --- | --- | --- |
| A client gửi SYN; B ingress không thấy | Chặng client→gateway/L2/routing/host firewall | Capture đúng interface/time/filter, neighbor, route, drop counters |
| B LAN thấy SYN; B WAN không thấy | Gateway forwarding/filter/NAT/egress path | NAT mapping, firewall drop reason, alternative interface/offload |
| B WAN thấy SYN; C server không thấy | Đường WAN, LB, ACL chiều đi | Capture đúng server node, route/BGP, transit counters |
| C nhận SYN và gửi SYN-ACK; A không nhận | **Return path** hoặc ACL/NAT chiều về | Packet qua C→B→A, tuple translation, firewall session |
| C nhận request sớm, gửi data rất muộn | TLS/app/proxy/dependency hoặc server queue | Server handler timestamps, app logs, full request receipt |
| C gửi response sớm; A nhận muộn | Return transit, queue/drop, retransmission, buffer | Chọn đúng same packet ở C→B→A và clock alignment |
| TCP DATA có retransmission tại A; C thấy DATA gốc | ACK loss/capture gap hoặc network chiều về | Tìm ACK từ C và theo ACK qua B đến A |
| Một proxy có downstream flow nhưng không thấy upstream | Proxy route/policy/queue/buffer, không phải chắc NAT | Proxy access logs, upstream connect, request IDs |

### Phân tích retransmission bằng hai capture

~~~text
Client A:
  0.000  TCP DATA Seq=1001 Len=1000
  1.000  TCP DATA Seq=1001 Len=1000  [Retransmission]

Server C:
  0.030  Nhận DATA Seq=1001 Len=1000
  0.031  Gửi ACK=2001

Gateway B / client side:
  Không thấy ACK=2001 qua chiều về, hoặc có drop log cùng tuple
~~~

Giả sử các mốc đã quy chiếu chung và flow match đúng, đoạn dữ liệu **đã tới server**; retransmission tại client không chứng minh **DATA gốc mất ở chiều đi**. Nghi ACK bị mất/không về hoặc capture A thiếu ACK. Nếu ACK có thật tại A nhưng client retransmit, cần kiểm TCP stack, reordering, packet corruption, timestamps và tính đầy đủ của pcap. **Không đếm mỗi retransmission trong merged capture là network packet loss** vì cùng packet có thể xuất hiện ở nhiều điểm.

### Packet duplication khi merge

Một SYN xuất hiện ở A, B1, B2 và C nghĩa là **một logical packet được quan sát bốn lần** (nếu ghép chính xác), không phải bốn SYN. Để tính loss/retransmission:

- Lấy **gói được phát tại một điểm nguồn** làm tập gốc.
- Đối sánh với điểm đích/hop kế, chứ không đếm số dòng toàn merged file.
- Tách **retransmission thật do sender phát lại** (packet mới ở nguồn cùng TCP seq) khỏi **bản sao capture** (cùng packet ở hai vantage).
- Đánh dấu packet không đối sánh và các trường hợp ambiguous, không tự ép mọi packet vào một cặp.

## 13. Những bẫy khiến timeline nhiều pcap sai lệch

### 13.1. Capture có packet loss hoặc bắt không đủ hai chiều

`tcpdump` thường in thống kê như **packets captured / received by filter / dropped by kernel** khi kết thúc. Ý nghĩa cụ thể của bộ đếm khác theo OS/cơ chế capture; **drop bằng 0 trong công cụ không chứng minh không có loss trước điểm capture** (ví dụ NIC/ring/SPAN/tap đã mất packet).

- Capture gần server không thấy SYN có thể do **bắt đầu sau lúc handshake**.
- SPAN/mirror quá tải có thể bỏ một chiều packet và tạo **TCP analysis false positives**.
- Capture filter `tcp port 443` có thể bỏ ICMP error, DNS/UDP hoặc fragments không chứa cổng transport.
- Snaplen thấp làm thiếu TLS record hoặc TCP options cần đối sánh; frame vẫn được ghi với **captured length nhỏ hơn wire length**.
- Capture ở VM/container có thể ở veth/tap hoặc host namespace khác, không thấy cùng traffic như NIC vật lý.

Trước khi nói «packet mất trên mạng», phải ghi **có nhìn được hai chiều tại cùng điểm không**, số packet có vẻ bị capture drop và packet nào có thể được BPF loại trước khi lưu.

### 13.2. NIC offload và gói lớn «không có trên dây»

Các tính năng **TSO/GSO/GRO/LRO/checksum offload** có thể khiến host capture nhìn thấy:

- Một TCP segment/packet logic lớn hơn kích thước frame thực trên wire vì dữ liệu sẽ được NIC chia nhỏ.
- Nhiều segment nhận bị gộp vào một buffer trước lúc capture.
- TCP checksum được đánh dấu **incorrect/unverified** do checksum sẽ được phần cứng hoàn tất ở bước sau.

Khi so client host capture với gateway SPAN, **một record lớn ở client có thể ứng với nhiều packets nhỏ ở gateway**. Không kết luận gateway tự phân mảnh IPv4 chỉ vì `tcp.len`/`frame.len` khác; kiểm **IP fragmentation DF/MF/offset** và TCP segmentation thực. Tắt offload trên production là thao tác ảnh hưởng hiệu năng, chỉ thực hiện khi có phê duyệt và kế hoạch kiểm chứng.

### 13.3. TCP relative sequence và data trên nhiều kết nối

Hai capture có thể dùng relative TCP Seq=1 khác nhau nếu:

- Một capture bỏ lỡ SYN hoặc Wireshark khởi tạo relative numbering theo cách riêng.
- Có nhiều TCP connections tái sử dụng cặp địa chỉ/cổng theo thời gian.
- SYN proxy, L7 proxy hoặc load balancer terminate connection và tạo **ISN mới**.
- Middlebox sửa TCP sequence/ACK vì xử lý protocol hoặc TCP normalization.

Chọn **raw Seq/Ack (khi có)** và xác định từng connection dựa trên SYN/ISN, endpoint và khoảng thời gian. Không lấy `Seq=1 Len=1000` ở hai file rồi tuyên bố cùng packet khi chưa xem các điều kiện khác.

### 13.4. Timestamp có độ phân giải thấp hoặc clock «nhảy»

Một capture ghi timestamp tới microsecond nhưng thực tế hardware/software clock có thể chính xác kém hơn; **số chữ số sau dấu phẩy không phải độ chính xác bảo đảm**. NTP step, VM pause/resume, đồng hồ bị chỉnh tay hoặc pcap từ máy lệch timezone có thể tạo timestamp không đơn điệu. Kiểm log time-sync và dấu **clock jump** trước khi hiệu chỉnh drift tuyến tính.

Nếu merged capture có:

~~~text
Client SYN out        10:00:00.100
Server SYN in         10:00:00.080
Client SYN-ACK in     10:00:00.150
~~~

đừng sửa bằng cách giả định SYN server đến sớm hơn vật lý. Xác minh **hai packet đầu có đúng cùng flow** không, **time reference/time zone** có khớp không, và có **clock offset hoặc timestamp artifact**. Không xóa gói chỉ vì thứ tự thời gian gây khó hiểu.

### 13.5. Mỗi dòng mergecap không phải một packet mới

Trong một merged capture, cùng packet có thể xuất hiện nhiều lần do **nhiều capture points**, SPAN duplicates hoặc packet thật được retransmit. Phân loại:

| Hiện tượng | Nhận biết bằng | Nguyên tắc |
| --- | --- | --- |
| **Bản sao quan sát** | Cùng TCP tuple (sau mapping), Seq/Ack/Len/Flags, các mốc ở A/B/C | Một lần sender phát, nhiều lần được capture |
| **TCP retransmission thật** | Sender phát lại cùng vùng sequence ở **cùng điểm phát**, timestamp mới | Một segment/byte range được gửi thêm lần nữa |
| **Packet duplicated trên mạng** | Cùng packet đến nhiều lần ở một điểm nhận mà sender chỉ phát một lần | Kiểm đường/ECMP/L2, không đồng nhất retransmission |
| **False duplicate do số định danh lặp** | ID/Seq/port giống nhưng connection/time khác | Ghép thêm ngữ cảnh và sequence history |

### 13.6. Đồng bộ tốt nhưng mạng không đối xứng

Ngay cả khi PTP/NTP rất tốt, packet đi A→C và C→A có thể qua **những tuyến khác nhau**, firewall khác, hàng đợi khác và MTU khác. Không áp ước lượng offset dựa trên **độ trễ hai chiều bằng nhau** nếu đã có bằng chứng path bất đối xứng; ưu tiên đo **clock offset từ nguồn tin cậy** hoặc dùng **bounds** và công bố độ không chắc.

### 13.7. TLS, HTTP/2 và gRPC bị che trong cùng connection

Một TCP connection đang chuyển dữ liệu không nói request nào đã được xử lý:

- Với **HTTP/2**, nhiều requests/RPCs có thể cùng dùng một TCP connection; cần HTTP/2 stream ID và trace ID **ở điểm được giải mã hợp lệ**.
- Với **gRPC**, HTTP `200` có thể đi với `grpc-status` lỗi trong trailers; pcap mã hóa không cho phép suy status từ TCP ACK.
- Với **WebSocket**, connection có thể sống lâu nhưng ứng dụng không có message; FIN/RST là vận chuyển, không nói reason ở tầng WS nếu Close frame không quan sát được.
- Với **HTTP/3**, dùng QUIC/UDP, không có TCP SYN/FIN để làm mốc.

Vì vậy timeline **TCP** là một tầng trong timeline **giao dịch**. Muốn nói «server handler mất 1,5 giây», cần **log handler** hoặc tracing, không chỉ một khoảng TCP silence.

## 14. Bảy ca phân tích nhiều capture và bài học rút ra

### Ca A — «Packet tới server trước khi client gửi»

**Bối cảnh:** Client capture A ghi SYN out 10:00:00.000; server capture C ghi cùng SYN in 09:59:59.972. Một kỹ sư kết luận pcap bị giả mạo.

**Bằng chứng cần:** cùng raw TCP SYN sequence/options, NAT translation nếu có; clock NTP/PTP và một số packet hai chiều làm anchors. Trong ví dụ chuẩn hóa của bài, đồng hồ C chậm hơn A **60 ms**, nên sau khi hiệu chỉnh server nhận ở **10:00:00.032**.

**Kết luận:** thứ tự raw phản ánh **clock offset**, không chứng minh gói đi ngược thời gian. Báo thời gian đã chỉnh kèm giả định và sai số.

### Ca B — Firewall ingress thấy SYN, egress không thấy

**Bối cảnh:** Client và firewall LAN ingress đều có SYN, firewall WAN egress không thấy trong vòng 3 giây.

**Chẩn đoán:** kiểm source/dest trước/sau NAT, route/egress interface, HA failover, capture filter và offload. Nếu firewall drop log **cùng tuple, policy rule và timestamp** tăng, kết luận về **drop tại firewall** mạnh hơn. Nếu gói ra một interface WAN khác, thiếu gói ở WAN đã chọn **không** phải drop.

**Bài học:** «không thấy trong pcap» luôn đi kèm danh sách các đường thoát và giới hạn capture.

### Ca C — Client retransmit nhưng server đã nhận DATA

**Bối cảnh:** Client bắt được retransmission của `Seq=1001 Len=1000`. Server capture cho thấy DATA gốc tới và ACK=2001 đã phát, nhưng gateway không forward ACK về client.

**Chẩn đoán:** nghi **return-path ACK loss/drop**, không phải mất DATA chiều đi. Theo ACK ở server egress → gateway ingress/egress → client ingress, kiểm stateful firewall/NAT mapping và route. Ghi rõ **không suy chắc server app đã đọc** từ TCP ACK.

### Ca D — Proxy tạo connection mới và làm sai seq matching

**Bối cảnh:** Client→edge TLS connection có Seq=4001 Len=600, còn proxy→backend dùng source port và Seq mới, phân đoạn dữ liệu khác vì proxy xử lý/re-encrypt.

**Chẩn đoán:** không phải «gói mất ở proxy» chỉ vì không tìm được Seq=4001 ở backend. Đây là **hai TCP conversations riêng**. Ghép bằng proxy connection/request IDs, HTTP/2 stream IDs nếu có, upstream connect/TTFB logs và clock aligned. Tách latency client→proxy, queue proxy và proxy→backend.

### Ca E — Server mất 2 giây mới gửi response, WAN chỉ mất 25 ms

**Bối cảnh:** Sau hiệu chỉnh clocks, request-side TCP DATA đến server lúc 10:00:00.100, server phát response-side DATA đầu lúc 10:00:02.100. Response tới client lúc 10:00:02.125.

**Diễn giải:** khoảng **2 giây giữa server ingress và server egress** đáng điều tra ở server/proxy/TLS/app; response transit server→client trong ví dụ là **25 ms**. Nhưng chỉ nếu đã chứng minh **đúng giao dịch và packet**, không có dữ liệu request bị thiếu và clock alignment đáng tin. Chưa thể gọi 2 giây là handler time trước khi xem log.

### Ca F — Nhiều packet «duplicate» sau khi mergecap

**Bối cảnh:** Khi merge ba capture, cùng SYN hiện ở ba frame với time chênh 10–30 ms. Một script thống kê ngây thơ đếm ba SYN và báo «SYN flood» hay «retransmission rate 200%».

**Diễn giải:** đây có thể chỉ là **một SYN được quan sát ở ba điểm**. Giữ trường origin capture/interface, de-duplicate theo tuple/packet fingerprint, tính retransmission từ cùng điểm sender và ghép nhiều vantage để hiểu propagation. Không dùng thống kê toàn merged pcap như lưu lượng nguyên bản của một NIC.

### Ca G — UDP/DNS query bị timeout ở client nhưng resolver đã trả lời

**Bối cảnh:** Client hỏi DNS/UDP ID `0x1a2b`, source port 55001; gateway WAN chuyển query bằng source port 42201, resolver nhận và trả lời sau 30 ms. Client không nhận response.

**Chẩn đoán:** ghép **DNS ID/QNAME/QTYPE** và NAT mapping; theo phản hồi tại resolver egress, gateway WAN ingress rồi LAN egress. Nếu WAN thấy response nhưng LAN không có và conntrack báo mapping timeout/ACL drop, lỗi thuộc chặng reverse NAT/policy. Nếu LAN có response mà client không thấy, kiểm client L2/firewall/capture completeness.

**Bài học:** timeout ứng dụng **không nói resolver chắc chắn không trả lời**, và UDP không có TCP retransmission để đánh giá cùng cách.

## 15. Cây quyết định dựng timeline sự cố

~~~mermaid
flowchart TD
    A["Có ≥2 bản capture cùng ca lỗi"] --> B["Ghi nguồn, interface, thời gian, filter, drops"]
    B --> C["Xác định flow/giao dịch và NAT/proxy/tunnel topology"]
    C --> D{"Có packet anchors đủ chắc ở các điểm?"}
    D -- "Không" --> E["Bổ sung log/trace ID, thử capture có phạm vi\nKhông gán ghép theo stream index"]
    D -- "Có" --> F["Đo/ước lượng clock offset và drift\nGhi độ bất định"]
    F --> G["Tạo bản sao aligned, không sửa pcap gốc"]
    G --> H["Ghép các packet theo hướng và các chặng"]
    H --> I{"Gói thiếu tại điểm tiếp theo?"}
    I -- "Có" --> J["Kiểm NAT/route/ACL, capture drop,\nfilter, offload, đường khác"]
    I -- "Không" --> K["Đo delay mỗi chặng và chờ giữa các phase"]
    J --> L["Đối chiếu firewall counters và logs"]
    K --> M["Đối chiếu TCP/TLS/HTTP/app traces"]
    E --> N["Báo rõ không đủ bằng chứng"]
    L --> O["Chỉ kết luận điều có căn cứ,\nđề xuất phép đo/khắc phục"]
    M --> O
~~~

### Quy trình thao tác mười bước

1. **Định danh sự cố:** thời gian tuyệt đối có timezone, hostname, IP/port, loại transport, request/trace ID và triệu chứng người dùng.
2. **Lập topology:** những điểm capture thực tế trên route đi/về; NAT, proxy, HA, VRF, tunnel và DNS/CDN có thể đổi path.
3. **Kiểm chất lượng pcap:** có cả chiều đi/về, bắt từ SYN không, capture filter, snaplen, offload, dropped packet counters và đồng hồ máy.
4. **Chọn cùng packet anchors:** source/destination đã map, Seq/Ack/Len/Flags, IP fragment/ICMP quoted info hoặc DNS transaction, tránh IDs dễ trùng.
5. **Hiệu chỉnh thời gian:** dùng nguồn đồng bộ được kiểm chứng hoặc ước lượng từ nhiều packet hai chiều; đánh dấu clock offset/drift/uncertainty.
6. **Giữ dữ liệu gốc:** tạo bản sao aligned/merged nếu cần, kèm nhật ký phép biến đổi; không dùng số `tcp.stream` của merged file làm ID bất biến.
7. **Dựng bảng sự kiện:** mỗi dòng có event, capture point, raw time, corrected time, flow, packet fingerprint và nguồn chứng cứ.
8. **Tìm chặng đầu tiên khác kỳ vọng:** packet không forward, ACK không về, server không phát DATA, TLS/HTTP response chưa được tạo hay buffer ở proxy.
9. **Tìm phản chứng:** route khác, clock error, missing capture, retransmission duplicate hoặc ứng dụng đang chờ downstream. Chỉ gọi «root cause» khi đã loại các giả thuyết chính.
10. **Kiểm sau hành động có phê duyệt:** tái hiện cùng flow/đường, đo lại chặng lỗi, xác nhận TCP/TLS/HTTP hoặc business outcome, không chỉ thấy `ping` thành công.

## 16. Bài tập tự đánh giá kèm đáp án

| Dữ kiện | Câu hỏi | Đáp án có căn cứ |
| --- | --- | --- |
| Cùng TCP SYN ở client và gateway nhưng raw time gateway muộn 125 ms | WAN delay chắc 125 ms? | **Không**; hiệu số gồm clock offset và path delay |
| Hai packet đối sánh A→B và B→A cho chênh timestamp +125 ms và −75 ms | Offset B−A nếu giả định gần đối xứng? | **+100 ms**, one-way delay ước lượng **25 ms** |
| Chỉ có một packet A→B, chênh raw time +125 ms | Có tính chính xác offset và one-way latency được không? | **Không**; một phương trình có hai đại lượng chưa biết |
| Gateway B có offset +100 ms so A | Dùng `editcap -t` với dấu gì để quy B về A? | Dịch timestamp **−0.100 giây** trên bản sao, nếu offset cố định |
| Offset đầu capture +100 ms, sau 20 phút +112 ms | Một shift cố định có đúng toàn bộ không? | **Không nhất thiết**; kiểm clock drift và thay đổi queue/path |
| Cùng SYN xuất hiện 4 lần sau khi ghép bốn điểm capture | Có phải 4 SYN được client gửi? | **Không**; có thể một SYN được quan sát tại 4 vantage |
| `tcp.stream == 7` trong client và server capture | Có chắc cùng connection không? | **Không**; index do Wireshark đặt cục bộ theo từng capture |
| NAT đổi client port 53142 thành port 41234 | Có phải TCP connection mới? | **Không nhất thiết**; SNAT có thể đổi source port |
| Reverse proxy upstream dùng TCP Seq khác client | Có chắc packet mất trong proxy? | **Không**; hai TCP connections độc lập cần ghép bằng logs |
| Wireshark relative Seq=1 ở hai captures | Hai packet có raw Seq giống không? | Chưa chắc; kiểm **ISN/raw Seq và capture start** |
| TCP RST có source IP server | Chắc server thật đã phát? | **Chưa**; firewall/proxy có thể inject RST |
| A thấy DATA, C nhận DATA, nhưng A retransmit vì chưa ACK | DATA gốc chắc mất chiều A→C? | **Không**; kiểm ACK loss ở chiều về hoặc capture gap |
| Pcap B không có packet mà A có | Đủ chứng minh B firewall drop? | **Không**; kiểm BPF, NAT, route khác, offload và drop counters |
| Wireshark merge nhiều file rồi thấy nhãn Retransmission | Đếm nhãn làm tỷ lệ packet loss được không? | Không trực tiếp; packet duplicate từ nhiều vantage phá phép đếm |
| Packet timestamp epoch hợp lệ nhưng hai máy ở timezone khác | Có được trừ local wall-clock strings không? | **Không**; chuyển về cùng epoch/UTC và xác nhận độ chính xác clock |
| Server ingress có DATA lúc T=0.100, egress có DATA trả lúc T=1.600 | Handler mất chắc 1.500 s? | **Không**; đó là khoảng quan sát, còn TLS/queue/app/dependency |
| DNS ID và QNAME trùng nhưng query cách nhau 5 phút | Là cùng DNS request? | **Không khẳng định**; ID có thể được dùng lại |
| IPv4 fragment thứ hai không có UDP port | Capture filter `udp port 443` sẽ luôn bắt được? | **Không**; non-initial fragment có thể bị bỏ qua |
| TLS 1.3 pcap không đọc thấy HTTP status | Server chưa gửi response? | **Không**; payload ứng dụng có thể được mã hóa |
| QUIC đổi 5-tuple sau NAT rebinding | Ứng dụng chắc mở connection mới? | **Không**; kiểm QUIC connection ID/migration logs |
| Một capture ở NIC sender thấy TCP «packet» lớn bất thường | Router đã phân mảnh IPv4 chắc? | **Không**; có thể do TSO/GSO trước khi lên wire |

### Bài tập A — Tính offset và delay từ hai chiều

**Đề:** Hai capture A và B quan sát những packet đã được ghép chính xác. Packet A→B có `t_B,in − t_A,out = +84 ms`. Packet B→A có `t_A,in − t_B,out = −36 ms`. Giả sử cùng một cửa sổ ngắn, clock ổn định và thời gian truyền hai chiều gần bằng nhau. Ước lượng clock offset và delay.

**Lời giải:**

~~~text
Offset B-A ≈ (84 - (-36)) / 2 = +60 ms
Delay 1 chiều ≈ (84 + (-36)) / 2 = 24 ms
Delay vòng A->B + B->A ≈ 48 ms
~~~

Với **chỉ giả định độ trễ hai chiều không âm**, offset nằm trong khoảng **36–84 ms**; giá trị 60 ms là ước lượng khi gần đối xứng. Nếu hai chiều đi route khác hoặc queue bất thường, không coi 24 ms là số đo one-way chính xác.

### Bài tập B — Phân biệt delay của gateway và của path

**Đề:** Sau khi đồng bộ time, cùng SYN được thấy ở A out lúc 0 ms, B LAN ingress lúc 8 ms, B WAN egress lúc 13 ms và C server ingress lúc 35 ms. Hỏi hai đoạn transit và khoảng quan sát trong gateway?

**Lời giải:**

- A→B LAN = **8 ms**.
- B LAN ingress→B WAN egress = **5 ms**.
- B WAN→C ingress = **22 ms**.
- A→C = **35 ms**.

Đây là chênh lệch tại các điểm capture, không tự khẳng định 5 ms **toàn bộ** là thời gian CPU xử lý NAT: còn queue, timestamp path, SPAN và độ bất định alignment.

### Bài tập C — Tìm phản chứng cho giả thuyết mất packet

**Đề:** Server C đã thấy TCP DATA Seq=1001 Len=1000 và phát ACK=2001. Client A ghi retransmission cùng byte range. Firewall B WAN có ACK, nhưng LAN egress cũng có cùng ACK đã forward. Client A **không thấy ACK** trong pcap ngắn có drop counter tăng. Có thể kết luận firewall B drop ACK không?

**Lời giải:** **Không**. Bằng chứng B LAN cho thấy ACK đã được forward theo quan sát ở đó; giả thuyết B drop bị phản chứng. Kiểm chặng B→A, capture A bị thiếu, source socket/seq validity và network interface counters. Tránh kết luận từ việc pcap A không có ACK khi **bản bắt A đã mất packet**.

### Bài tập D — NAT, proxy và log request

**Đề:** Ở client, TLS flow `192.0.2.10:53142 → 198.51.100.20:443` có TCP Seq=5001 Len=800. Ở backend sau reverse proxy, thấy `203.0.113.5:45555 → 10.20.30.40:8080` với Seq=12345 Len=600. Trường nào giúp ghép hai phase?

**Lời giải:** **Proxy request ID/trace ID**, downstream/upstream connection metadata, timestamp đã aligned, HTTP method/path (nếu logs có và được phép), upstream target, headers được proxy tin cậy tạo và application logs. Không chờ TCP Seq/Len/IP/port giống nhau bởi proxy **terminate và tạo một kết nối khác**.

### Bài tập E — So hai pcap nhưng không thấy fragment

**Đề:** Một UDP message lớn tại client được quan sát dưới dạng IPv4 datagram có DF=0. Capture gateway dùng BPF `udp port 443` thấy fragment đầu, còn capture server dùng filter `ip proto 17` có cả hai fragments. Có thể tuyên bố gateway mất fragment cuối không?

**Lời giải:** **Không**. BPF theo UDP port tại gateway có thể bỏ **non-initial fragments** vì chúng không chứa UDP header. Kiểm MF/Fragment Offset/Identification, ghép điểm capture theo IP, dùng filter phù hợp và đánh giá drop counters trước khi kết luận.

### Bài tập F — Lấy mốc nào để so HTTP chậm?

**Đề:** Client gửi TLS application data lúc 0.000 s, server TCP ACK ở 0.040 s. Server lần đầu gửi TLS application data ở 2.000 s, client nhận 2.030 s. Kỹ sư nói «handler mất 1.960 s». Có đủ căn cứ?

**Lời giải:** **Chưa**. ACK chỉ xác nhận data ở TCP, dữ liệu có thể vẫn là một phần TLS handshake hoặc request chưa đầy đủ. Phải ghép protocol phase, full request receipt, server handler start/end và downstream timings. Có thể nói **khoảng giữa TCP ACK được quan sát và server DATA đầu** là 1.960 giây, theo đồng hồ/timeline đã xác minh; không gọi ngay là app processing time.

## 17. Mẫu biên bản tái tạo timeline nhiều bản capture

~~~text
Mã sự cố, người thực hiện, thời gian và timezone:
Triệu chứng, request/transaction/trace ID (không lộ bí mật):
Endpoint/hostname, giao thức, IPv4/IPv6, đường đi và chiều về:
Các điểm capture A/B/C/... và interface/VRF/VLAN/namespace:
Tên bản pcap gốc, vị trí lưu an toàn và checksum để kiểm toàn vẹn:
Capture start/end, filter BPF, snaplen, loss/drop/capture gaps:
OS, Wireshark/tshark version, nguồn timestamp (software/hardware):
Clock sync status tại lúc sự cố, timezone, resolution, skew/drift:
Từng flow 5-tuple trước/sau NAT; proxy termination/HTTP2 streams:
Anchors đối sánh: frame number per-file, flags, Seq/Ack/Len, hướng:
Ước lượng offset từng máy so reference, cách tính và uncertainty:
Time shift trên bản sao (giá trị/dấu), drift adjustment nếu có:
Các mốc sau khi aligned: A out, B in/out, C in/out, chiều về:
Delay theo từng chặng và khoảng chờ server/proxy:
Gói thiếu/duplicate/retransmitted, counter/drop reasons kèm bằng chứng:
DNS/TLS/HTTP/gRPC/ứng dụng logs dùng để ghép giao dịch:
Điều đã chứng minh (có packet/log ref):
Giả thuyết chưa chứng minh hoặc bị phản chứng:
Giới hạn phép đo và mức tin cậy của kết luận:
Phép đo kế tiếp hoặc thay đổi được phê duyệt, rollback:
Kết quả xác minh sau sửa và các rủi ro còn lại:
~~~

### Bảng sự kiện nên đi kèm biên bản

| Event ID | Điểm | Packet / request fingerprint | Raw time | Corrected time | Bằng chứng, độ chắc chắn |
| --- | --- | --- | --- | --- | --- |
| E1 | A outbound | TCP SYN, tuple gốc, Seq=X | `00.000` | `00.000` | Pcap A, xác nhận packet |
| E2 | B ingress | Cùng SYN sau NAT mapping | `00.110` | `00.010` | Pcap B + NAT log, offset B−A=100 ms |
| E3 | B egress | Cùng SYN sau SNAT | `00.112` | `00.012` | Pcap B; 2 ms quan sát trong gateway |
| E4 | C ingress | Cùng SYN tới server | `−00.028` | `00.032` | Pcap C; offset C−A=−60 ms |
| E5 | C egress | Data phản hồi đầu sau request | `01.555` | `01.615` | Pcap C; chưa gắn nhãn HTTP status |
| E6 | A ingress | Response-side DATA | `01.647` | `01.647` | Pcap A; so byte/Seq theo đúng chiều |

Các số **khớp ví dụ mô phỏng** ở mục 11. Trong thực tế, thêm **độ phân giải, uncertainty và error bars** khi khác clock; không ghi time corrected với sáu chữ số thập phân rồi tuyên bố chính xác tới microsecond nếu sync không hỗ trợ.

## 18. Ghi nhớ

**Hai pcap không tự tạo ra một timeline đúng chỉ vì đã được merge.** Trước hết phải biết **điểm bắt, interface, clock, đường đi và cách ghép cùng một packet**. NAT thay IP/port; proxy tạo flow mới; TLS/HTTP2/QUIC có thể che request/stream; NIC offload và filter/capture drops có thể làm packet trông như «mất» hoặc «nhân đôi».

**Timestamp raw từ hai máy khác nhau không trực tiếp là độ trễ mạng.** Tách clock offset, clock drift và uncertainty khỏi thời gian truyền; dùng nhiều packet hai chiều hoặc nguồn time sync tin cậy, giữ pcap gốc và áp phép chỉnh thời gian chỉ trên bản sao. Khi không đủ chứng cứ, báo **khoảng ước lượng** hoặc chưa xác định, đừng bịa độ chính xác.

Quy trình cuối cùng là **xác định giao dịch → chọn nhiều điểm capture → ghép packet/flow đúng tầng → hiệu chỉnh thời gian có kiểm chứng → dựng chuỗi A out/B in/B out/C in và chiều về → tìm hop đầu tiên mất hoặc chậm → đối chiếu log và phản chứng → kiểm lại sau khắc phục**. Chỉ sửa DNS, IP, route, TCP, TLS, firewall, MTU hay timeout khi timeline cho thấy **cơ chế gây sự cố** thay vì thay cấu hình theo phỏng đoán.
