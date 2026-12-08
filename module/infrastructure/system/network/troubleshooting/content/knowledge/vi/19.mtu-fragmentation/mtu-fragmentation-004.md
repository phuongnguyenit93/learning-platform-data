# Đọc thông báo ICMP cần phân mảnh hoặc Packet Too Big

## 1. Tình huống: gói nhỏ đi được, gói lớn thì timeout

Người dùng truy cập ứng dụng nội bộ qua VPN: trang đăng nhập mở được, `ping` gói nhỏ có phản hồi, TCP/443 cũng bắt tay thành công. Nhưng khi tải tệp hoặc nhận response API lớn, kết nối chờ rất lâu rồi timeout. Trên một capture có dòng:

~~~text
ICMP Destination Unreachable: Fragmentation Needed (DF set)
Next-Hop MTU: 1400
~~~

Ở luồng IPv6, kỹ thuật viên khác lại thấy:

~~~text
ICMPv6 Packet Too Big
MTU: 1280
~~~

Cả hai đều là tín hiệu liên quan tới **kích thước gói IP**. Tuy nhiên, chưa thể nói “VPN hỏng” hoặc “phải giảm MTU toàn mạng”: phải xác định **gói nào kích hoạt lỗi, router nào gửi, MTU bao nhiêu, ICMP có tới đúng nguồn hay không, và nguồn có điều chỉnh kích thước truyền không**. Cần loại trừ cả lỗi firewall, mất gói do congestion, TCP/TLS và proxy/application.

Bài học thuộc chương **MTU và phân mảnh** trong module **NETWORK_TROUBLESHOOTING**, rèn quy trình đo đạc và phân tích gói tin/log để khoanh vùng lỗi DNS, IP, routing, TCP, TLS và HTTP thay vì thay đổi cấu hình theo phỏng đoán.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **interface MTU**, **path MTU (PMTU)**, **IP fragmentation** và **TCP MSS**.
2. Đọc IPv4 **ICMP Destination Unreachable Type 3/Code 4** và trường **Next-Hop MTU**.
3. Đọc IPv6 **ICMPv6 Packet Too Big Type 2/Code 0** và trường **MTU**.
4. Đối chiếu phần **quoted original packet** bên trong thông báo với đúng flow, kể cả khi có NAT/tunnel.
5. Dùng `ping`, `tracepath`, `tcpdump`, Wireshark, lệnh Windows và log thiết bị để kiểm chứng ngưỡng kích thước.
6. Phân biệt **PMTU black hole** với lỗi ACL, retransmission, chứng chỉ TLS, HTTP 413, DNS hoặc backend.
7. Lập phép thử đối chứng và đưa đề xuất MTU, MSS clamping hoặc chính sách ICMP có kiểm soát.

> **An toàn:** `api.example.test` và các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` trong bài chỉ là dữ liệu minh họa. Chỉ kiểm tra hệ thống được phép; hạn chế số probe và dung lượng capture. Không hạ MTU, tắt TLS verification, đổi firewall hoặc đẩy tải lớn lên production chỉ để “xem lỗi có hết không”.

## 2. MTU, PMTU, TCP MSS và kích thước payload

**MTU (Maximum Transmission Unit)** của interface thường là kích thước tối đa của gói ở lớp IP (L3) được truyền qua interface đó. Với Ethernet thông thường, **IP MTU 1.500 byte** không bao gồm các header/FCS Ethernet ở lớp liên kết.

**PMTU (Path MTU)** là kích thước tối đa phù hợp với **toàn bộ đường đi theo một hướng**. Một client có MTU 1.500 và server có MTU 1.500 không bảo đảm PMTU 1.500, vì VPN/tunnel hoặc một mạng trung gian có thể có giới hạn 1.400.

**TCP MSS (Maximum Segment Size)** là lượng **dữ liệu TCP** trong một segment, không bao gồm IP/TCP header. Với IPv4 header cơ bản 20 byte và TCP header cơ bản 20 byte, MSS tham khảo bằng `PMTU - 40`. Với IPv6 header cơ bản 40 byte, TCP header cơ bản 20 byte, MSS tham khảo bằng `PMTU - 60`.

| IP MTU giả định | IPv4 ping payload tối đa (20+8 B overhead) | IPv6 ping payload tối đa (40+8 B overhead) | TCP MSS IPv4 cơ bản | TCP MSS IPv6 cơ bản |
| --- | ---: | ---: | ---: | ---: |
| 1.500 B | 1.472 B | 1.452 B | 1.460 B | 1.440 B |
| 1.400 B | 1.372 B | 1.352 B | 1.360 B | 1.340 B |
| 1.280 B | 1.252 B | 1.232 B | 1.240 B | 1.220 B |

Các giá trị này chỉ đúng trong **mô hình không có IPv4 options, IPv6 extension headers hoặc IP/TCP options bổ sung ảnh hưởng cách gói được đóng**. TCP options, encapsulation, VPN overhead và implementation có thể làm kích thước packet thực tế khác mô hình. Dùng pcap để kiểm tra gói trên wire khi cần.

### 2.1. Payload của ping không phải IP MTU

Với ICMP Echo Request IPv4 không có IP options:

\[
L_{\mathrm{IPv4\ IP}}=20_{\mathrm{IPv4}}+8_{\mathrm{ICMP}}+L_{\mathrm{payload}}
\]

Với ICMPv6 Echo Request không có extension headers:

\[
L_{\mathrm{IPv6\ IP}}=40_{\mathrm{IPv6}}+8_{\mathrm{ICMPv6}}+L_{\mathrm{payload}}
\]

Vì vậy `ping -s 1472` (Linux) hoặc `ping -l 1472` (Windows) tạo một **IPv4 packet dài khoảng 1.500 byte**, chứ không phải packet 1.472 byte. Cổng và tùy chọn lệnh khác nhau giữa hệ điều hành; không copy cú pháp máy này sang máy khác.

### 2.2. MTU của tunnel thấp hơn outer MTU

Ví dụ mô hình:

~~~text
Outer path IPv4 MTU:                1500 byte
Tunnel headers, crypto, padding:      80 byte (ví dụ, không cố định)
Inner IP MTU phù hợp:              1420 byte
Client physical NIC MTU:           1500 byte
Server physical NIC MTU:           1500 byte
~~~

**Overhead 80 byte chỉ là ví dụ**. GRE, VXLAN, GENEVE, IPsec ESP, NAT-T, WireGuard, PPPoE, IPv4/IPv6 outer headers và padding có overhead khác nhau theo cấu hình. Nếu không biết được inner/outer packet đang đo ở đâu, rất dễ giảm MTU sai interface.

~~~mermaid
flowchart LR
    A["Client<br/>interface MTU 1500"] --> B["Router LAN<br/>MTU 1500"]
    B --> C["VPN tunnel<br/>inner PMTU 1400"]
    C --> D["Internet<br/>MTU 1500"]
    D --> E["Server<br/>interface MTU 1500"]
    C -. "ICMP báo packet quá lớn" .-> A
~~~

Thông báo về PMTU xuất hiện vì **một chặng thực** không mang được packet; không nhất thiết MTU trên NIC đầu/cuối cấu hình sai.

## 3. IPv4 ICMP: Destination Unreachable Type 3, Code 4

Trong IPv4, router có thể phân mảnh datagram nếu datagram quá lớn và **DF (Don't Fragment)** không bật, tùy thiết bị/chính sách. Khi **DF=1**, packet vượt MTU của chặng kế tiếp sẽ không được router phân mảnh. Một router có thể loại packet và tạo:

- **ICMP Type 3:** Destination Unreachable.
- **ICMP Code 4:** Fragmentation Needed, DF set.
- **Next-Hop MTU:** MTU của chặng kế tiếp mà router đang báo, nếu được cung cấp.

Cần đọc **đủ Type và Code**. IPv4 ICMP Type 3/Code 3 là *Port Unreachable*; Type 3/Code 4 mới liên quan trực tiếp “Fragmentation Needed”. Tên chung “Destination Unreachable” không có nghĩa DNS hoặc server đã down.

### 3.1. Cấu trúc một IPv4 error

~~~text
Outer IPv4 packet:
  source IP      = 10.0.0.254    (router phát ICMP)
  destination IP = 10.20.1.10    (nguồn của packet lỗi)
  IP protocol    = 1 (ICMP)

ICMPv4 body:
  Type           = 3
  Code           = 4
  Checksum       = ...
  Next-Hop MTU   = 1400          (nếu được báo)
  Quoted packet  = IPv4 header + phần đầu payload của gói kích hoạt
~~~

Trường Next-Hop MTU ở cách biểu diễn PMTUD thông dụng là **giá trị 16-bit**. Một số router/triển khai cũ có thể **để trường này bằng 0**, nghĩa là không có giá trị MTU hữu ích trong thông báo, **không phải đường truyền có MTU 0 byte**. Sender có thể cần cơ chế ước lượng/dò kích thước khác.

### 3.2. Phần quoted packet cho biết flow nào bị ảnh hưởng

ICMP error thường chứa **IPv4 header gốc và ít nhất 8 byte đầu payload gốc** trong định dạng truyền thống; thiết bị có thể trích nhiều hơn. Với TCP/UDP thông thường, phần này thường đủ chứa source/destination ports, nhưng không bảo đảm luôn giải mã hoàn chỉnh nếu có IP options, fragment, encapsulation hoặc quote bị cắt.

~~~text
ICMP Type 3 Code 4, Next-Hop MTU 1400
Quoted IPv4 original:
  src=10.20.1.10, dst=203.0.113.30
  protocol=TCP (6), src_port=51024, dst_port=443
  DF=1, original IP total length=1500 (nếu decoder còn dữ liệu)
~~~

**Diễn giải chính xác:** một packet IPv4 thuộc TCP flow `10.20.1.10:51024 → 203.0.113.30:443` quá lớn đối với chặng mà router báo. **Không được kết luận** mọi kết nối TCP cùng server đều hỏng, hoặc server đã nhận request ứng dụng.

### 3.3. Khi IPv4 DF không bật

IPv4 packet có `DF=0` có thể bị router chia thành các fragment có cùng IP Identification, các giá trị Fragment Offset và cờ **More Fragments (MF)** phù hợp. Nhưng fragment có rủi ro: chỉ cần mất một fragment là toàn datagram có thể không tái lắp được; firewall/NAT có thể xử lý fragment khác nhau, làm tăng khó khăn quan sát.

Không chọn “tắt DF để router fragment mọi thứ” làm sửa lỗi mặc định. Phát hiện và xử lý **PMTU đúng cách** thường có lợi hơn. Một kết nối **không nhận ICMP Type3/Code4** không có nghĩa DF chắc chắn bằng 0: ICMP có thể bị drop hoặc không được phát.

## 4. IPv6 ICMP: Packet Too Big Type 2, Code 0

Ở IPv6, **router trung gian không phân mảnh packet đang chuyển tiếp** theo kiểu IPv4. Khi một IPv6 packet lớn hơn MTU của liên kết kế tiếp, router gửi thông báo:

- **ICMPv6 Type 2:** Packet Too Big.
- **ICMPv6 Code 0:** code chuẩn của Packet Too Big.
- **MTU:** trường 32-bit mô tả giới hạn mà router đang quảng bá.
- **Quoted packet:** một phần packet IPv6 đã kích hoạt lỗi để nguồn đối chiếu.

~~~text
Outer IPv6 packet:
  source      = 2001:db8:100::1
  destination = 2001:db8:1::10
  next header = ICMPv6 (58)

ICMPv6:
  Type       = 2 (Packet Too Big)
  Code       = 0
  MTU        = 1280
  Quoted IPv6 packet:
      src=2001:db8:1::10
      dst=2001:db8:2::20
      upper-layer=TCP/UDP nếu decode được
~~~

**IPv6 không có cờ DF trong base header**, vì vậy không được diễn giải Packet Too Big là “IPv6 DF set” hay yêu cầu “bật DF cho IPv6”.

### 4.1. Ngưỡng IPv6 1.280 byte

Kiến trúc IPv6 yêu cầu link hỗ trợ IPv6 MTU tối thiểu **1.280 byte**, hoặc có lớp liên kết phù hợp khi giới hạn vật lý bên dưới nhỏ hơn. Nếu sender nhận PTB với MTU **nhỏ hơn 1.280**, nó không đơn thuần đặt PMTU IP xuống một giá trị dưới 1.280; có cơ chế xử lý theo ngưỡng tối thiểu và phân mảnh ở **nguồn** khi cần theo quy tắc IPv6.

Trong IPv6, **fragmentation là trách nhiệm của source**, không phải router transit. Đừng đề xuất “cho router IPv6 tự fragment gói lớn” khi router báo Type 2/Code 0.

### 4.2. ICMPv6 là thành phần thiết yếu

ICMPv6 không chỉ phục vụ ping. Packet Too Big, Neighbor Discovery và Router Discovery có vai trò quan trọng. Một policy **deny all ICMPv6** có thể làm IPv6 hoạt động chập chờn hoặc thất bại. Tuy nhiên việc cho phép ICMPv6 cũng cần giới hạn đúng type/code, zone và kiểm tra packet liên quan flow theo quy định bảo mật.

### 4.3. Ví dụ packet IPv6 vượt 1.280 byte

~~~text
16:40:00.100 Source 2001:db8:1::10 gửi IP packet 1500 B
16:40:00.112 Router 2001:db8:100::1 không forward được qua MTU 1280
16:40:00.114 ICMPv6 Type 2 Code 0 MTU=1280 gửi về source
16:40:00.130 Source nhận ICMPv6 và có thể điều chỉnh packetization
~~~

Không thể chỉ từ bốn dòng nói TCP/HTTP đã hồi phục; cần quan sát **các packet sau thông báo, retry, HTTP response và tỷ lệ lỗi thực tế**.

## 5. Bảng phân biệt hai loại ICMP cần đọc

| Đặc điểm | IPv4 | IPv6 |
| --- | --- | --- |
| Tên | ICMP Destination Unreachable / Fragmentation Needed | ICMPv6 Packet Too Big |
| Type | **3** | **2** |
| Code | **4** | **0** |
| Trường MTU | Next-Hop MTU, thông thường 16-bit, có thể 0 ở thiết bị cũ | MTU 32-bit |
| Lý do điển hình | Packet vượt next-hop MTU và **IPv4 DF=1** | Router không thể forward vì packet lớn hơn next-hop MTU |
| Router có thể fragment? | Có thể nếu DF=0 | **Không** |
| Cờ DF? | Có trong IPv4 | Không có trong IPv6 base header |
| Quoted original | IPv4 header và một phần payload | IPv6 header và một phần gói kích hoạt |
| Giới hạn tối thiểu IPv6 | Không áp dụng | **1.280 B** |

**Cả hai** thường là tín hiệu giúp sender điều chỉnh packet size. Sự xuất hiện của chúng **không tự là lỗi cấu hình**: trong một hệ PMTUD tốt, ICMP có thể được tạo, nhận, xử lý và connection vẫn hoạt động.

## 6. Path MTU Discovery hoạt động thế nào?

### 6.1. Trình tự PMTUD lý tưởng

~~~mermaid
sequenceDiagram
    participant C as Sender
    participant R as Router/tunnel PMTU=1400
    participant S as Server
    C->>R: IP packet 1500 B (IPv4 DF=1 hoặc IPv6)
    Note over R: Chặng kế tiếp không mang được 1500 B
    R-->>C: ICMP Frag Needed / PTB, MTU=1400
    Note over C: Kiểm tra ICMP, cập nhật PMTU phù hợp
    C->>R: Packet <=1400 B
    R->>S: Forward packet
    S-->>C: Response
~~~

Muốn xác minh PMTUD hoạt động, cần **ba mắt xích**:

1. Router/thiết bị liên quan **phát ICMP error**.
2. Sender **thật sự nhận** error qua firewall/NAT/return path.
3. Sender hoặc transport stack **chấp nhận và áp dụng** thông tin để phát các packet tiếp theo với kích thước phù hợp.

Thấy ICMP ở router **không chứng minh** client nhận được. Thấy ICMP ở client **không chứng minh** OS đã thay đổi PMTU/packetization.

### 6.2. PMTU black hole

**PMTU black hole** là khi các packet lớn không thể đi qua đường, nhưng sender **không có hoặc không sử dụng được tín hiệu giảm packet size**, khiến dữ liệu bị rơi/lặp lại/timeout.

Các nguyên nhân cần kiểm tra:

- Router không phát hoặc rate-limit thông báo ICMP cần thiết.
- ACL chặn ICMP error trên đường về sender.
- NAT/firewall không liên kết được quoted 5-tuple với flow.
- Inner/outer PMTU của tunnel không truyền thông tin thích hợp cho endpoint.
- ICMP không khớp flow hoặc có dấu hiệu giả mạo, sender bỏ qua để bảo vệ.
- Path thay đổi, route ECMP, packet đi đường khác so với phép thử.

**Không phải mọi packet lớn rơi là PMTU black hole**. Có thể là traffic policing theo kích thước, queue congestion, UDP filtering, server upload limits hoặc ứng dụng chậm. Cần bằng chứng kích thước và thông báo ICMP đúng flow.

### 6.3. PLPMTUD và DPLPMTUD

Một số TCP/UDP stack có thể dùng **Packetization Layer PMTU Discovery** hoặc **Datagram PLPMTUD**: dò kích thước packet dựa trên tín hiệu ở tầng transport, không hoàn toàn phụ thuộc vào ICMP. QUIC/HTTP/3 có các cơ chế packet sizing, loss detection và path validation riêng.

Vì vậy **không thấy ICMP** không tự chứng minh giao thức không thể tìm PMTU; nhưng cũng không bảo đảm implementation thực có khả năng tự phục hồi. Hãy xem TCP metrics/QUIC qlog, packet sizes và thời gian khi sender thay đổi.

### 6.4. PMTU là thuộc tính của một đường theo một hướng

Đường đi từ client tới server có thể khác đường từ server về client. Tunnel, NAT, ECMP, IPv4/IPv6 hoặc CDN POP có thể khiến chúng có **PMTU và policy khác**.

Một ping nhỏ từ client tới server thành công **không loại trừ** việc **download server → client** bị chặn bởi một đường chiều về có PMTU nhỏ. Đo đúng chiều tải dữ liệu và kết hợp capture hai bên.

## 7. Đọc outer header và quoted original packet

Một ICMP error có ít nhất **ba lớp thông tin**:

~~~mermaid
flowchart TD
    A["ICMP error"] --> B["Outer IP header<br/>Ai phát ICMP? gửi về IP nào?"]
    A --> C["ICMP Type/Code/MTU<br/>Packet vượt ngưỡng bao nhiêu?"]
    A --> D["Quoted original IP packet<br/>Flow TCP/UDP nào kích hoạt?"]
    D --> E["Source/dest, protocol, ports,<br/>IPv4 DF, timestamp, NAT mapping"]
~~~

### 7.1. Đừng dùng outer source thay quoted source

~~~text
Outer ICMP:
  src=10.0.0.254
  dst=10.20.1.10

Quoted packet:
  src=10.20.1.10
  dst=203.0.113.30
  protocol=TCP
  src_port=51025
  dst_port=443
~~~

Địa chỉ `10.0.0.254` là **node gửi thông báo**, không phải client ban đầu. Quoted header chỉ ra flow bị ảnh hưởng. Nếu người dùng có nhiều TCP connections cùng lúc, phải nối theo **source/destination IP:port, protocol và thời điểm**, không chỉ theo outer ICMP source.

### 7.2. Tình huống có NAT

~~~text
Trước NAT:
  TCP 10.20.1.10:51025 -> 203.0.113.40:443

Sau NAT:
  TCP 198.51.100.20:41001 -> 203.0.113.40:443

ICMP error ngoài mạng:
  Outer destination = 198.51.100.20
  Quoted source có thể là 198.51.100.20:41001
~~~

NAT cần xử lý ICMP error liên quan và chuyển tiếp thích hợp để client nội bộ nhận thông tin PMTU. Nếu NAT không liên hệ được quoted tuple hoặc ACL chặn error, sender có thể tiếp tục gửi packet lớn.

**Cách đo:** capture trước NAT, sau NAT và log translation trong cùng cửa sổ. Không tự coi địa chỉ/port trong quote ngoài mạng là original tuple trước NAT.

### 7.3. Trường hợp quote không đủ dữ liệu

- IPv4 options hoặc IPv6 extension headers làm transport header nằm sâu hơn.
- Quoted payload chỉ có một số byte; capture snaplen quá nhỏ.
- IP fragmentation khiến một fragment không chứa đầu TCP/UDP.
- NAT/encapsulation làm quoted source/destination khác flow nhìn thấy tại client.
- ICMP error giả mạo hoặc không khớp flow hiện hữu.

Nếu không định danh được flow, hãy ghi **“chưa khớp quoted packet”**, không chọn ngẫu nhiên một connection cùng server để sửa.

## 8. Các phép thử kích thước gói trên Linux

### 8.1. IPv4 ping với Don't Fragment

Trên Linux dùng `ping` của iputils có hỗ trợ `-M`:

~~~bash
# IPv4, DF, chỉ 3 lần thử; IP packet cơ bản dài 1500 B
ping -4 -M do -s 1472 -c 3 api.example.test

# Packet IP cơ bản 1400 B (20 IPv4 + 8 ICMP + 1372 payload)
ping -4 -M do -s 1372 -c 3 api.example.test

# Packet IP cơ bản 1401 B, để đối chiếu ngưỡng
ping -4 -M do -s 1373 -c 3 api.example.test
~~~

`-s N` là **payload Echo**, `-M do` yêu cầu DF và không phân mảnh ở host cho thử nghiệm IPv4 theo công cụ. Không áp cú pháp này cho mọi bản ping/OS.

Phân biệt hai kiểu báo lỗi:

- **Router gửi ICMP Type 3/Code 4:** packet thực sự đã đi tới điểm mạng phát thông báo, nếu capture xác nhận.
- **`local error: message too long, mtu=...`:** kernel có thể phát hiện vượt MTU route/interface **trước khi gói được gửi**, không có router ngoài mạng nào buộc phải tạo ICMP.

Nếu ping timeout mà **không nhận ICMP**, chưa thể suy chính xác MTU; có thể Echo bị chặn, rate-limit hoặc đi đường khác.

### 8.2. Tính ngưỡng qua phép thử có điều kiện

Giả sử **cùng client, cùng IPv4 đích, cùng route và cùng thời điểm**:

~~~text
ping -4 -M do -s 1372 => 3/3 reply
ping -4 -M do -s 1373 => ICMP Frag Needed, Next-Hop MTU 1400
~~~

Với gói IPv4/ICMP cơ bản:

\[
1372+20+8=1400\ \text{byte}
\]

Đây là bằng chứng **phù hợp PMTU=1.400 cho đường Echo đó**, nhất là khi MTU field ghi 1.400. Nếu lần 1 hỏi IP A còn lần 2 hỏi IP B do DNS/CDN, không được tính ngưỡng như đang cùng đường.

### 8.3. IPv6 không có DF

~~~bash
# Gói IPv6 Echo cơ bản 1500 B
ping -6 -s 1452 -c 3 api.example.test

# Gói IPv6 Echo cơ bản 1280 B
ping -6 -s 1232 -c 3 api.example.test
~~~

Tham số `-s` vẫn chỉ payload. **Đừng nói “bật IPv6 DF bằng -M do”** vì IPv6 base header không có DF. Một số implementation có hành vi kiểm tra packet size/fragment khác nhau; dùng Wireshark/capture để đọc ICMPv6 Type 2 Code 0 khi cần.

### 8.4. Giới hạn của ping

ICMP Echo không nhất thiết được router/server ưu tiên giống data plane TCP/443 hoặc UDP/443. ECMP có thể chọn đường theo protocol/port. Echo Reply còn phải đi chiều ngược lại. **Một ping nhỏ thành công hoặc một ping lớn thất bại không thể thay thế packet capture của flow ứng dụng**.

## 9. Các lệnh Linux quan sát PMTU, route và ICMP

### 9.1. Interface và route

~~~bash
# Chỉ đọc
ip -br link show
ip -d link show
ip route get 203.0.113.30
ip -6 route get 2001:db8:2::20

# Socket TCP và thông tin RTT/MSS/retransmission nếu kernel/iproute2 hỗ trợ
ss -ntoi state established
~~~

**Interface MTU không bằng PMTU**. `ip route get` có thể cho route/source/interface và một số cached metrics tùy kernel; nếu không thấy giá trị PMTU trong output, **chưa chứng minh không có PMTU cache**. `ss` phải đối chiếu **đúng socket** (IP/port/PID nếu có), không nhầm với connection khác tới cùng dịch vụ.

### 9.2. tracepath

~~~bash
# Tracepath dùng probe và nhận ICMP error để ước lượng PMTU nếu hỗ trợ
tracepath -n 203.0.113.30
tracepath -n 2001:db8:2::20
~~~

Ví dụ giả định:

~~~text
 1?: [LOCALHOST]             pmtu 1500
 1:  10.0.0.1                0.9ms
 2:  10.8.0.1                2.7ms
 2:  10.8.0.1                pmtu 1400
 3:  203.0.113.30           18.0ms reached
~~~

`tracepath` thường dùng UDP probe và đường khác ứng dụng TCP/443; ECMP, router policy và TTL/Hop Limit có thể làm hop hiển thị khác. **Dấu sao/mất phản hồi ở hop giữa không có nghĩa data packets bị chặn ở đó**. Trên distro không có tracepath, không cài tool trên production ngoài quy trình.

### 9.3. tcpdump: xem ICMP và TCP cùng thời gian

~~~bash
# Thay eth0 bằng interface đúng, giới hạn số gói; cần quyền capture
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 250 \
  'icmp or icmp6 or (host 203.0.113.30 and tcp port 443)'
~~~

**Không lọc ICMP chỉ theo IP server**: ICMP error có source IP của **router trung gian**, không phải source của server, nên filter `host 203.0.113.30` một mình có thể bỏ lỡ thông báo.

Nếu có quyền và cần quoted data đầy đủ, có thể dùng snaplen lớn hơn ở lab hoặc capture giới hạn; `-s 256` không bảo đảm chứa mọi phần quoted IPv6/extension. Không capture dữ liệu người dùng không cần thiết.

Filter BPF tập trung IPv4:

~~~bash
sudo tcpdump -ni eth0 -tttt -vv -c 80 \
  'icmp and icmp[0] = 3 and icmp[1] = 4'
~~~

Đối với IPv6, filter rộng `icmp6` thường an toàn hơn giả định offset cố định trong packet có IPv6 extension headers:

~~~bash
sudo tcpdump -ni eth0 -tttt -vv -c 80 'icmp6'
~~~

### 9.4. Wireshark display filter

Các display filter giúp tìm đúng loại thông báo:

~~~text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
~~~

Khi mở packet, đọc **outer source/destination**, Type/Code, MTU field, **quoted original IP header và port**, IPv4 DF/IP total length hoặc IPv6 headers nếu có, timestamp. Sau đó tìm các data packets tiếp theo để xem sender **đã giảm packet size** chưa.

**Bẫy quan trọng:** các kỹ thuật **TSO, GSO, GRO, LRO** có thể làm packet được capture **trong host** trông lớn hơn MTU thực trên wire. Không suy router nhận “TCP packet 16 KB” chỉ vì host pcap hiển thị như vậy. So với SPAN/capture gần wire và NIC counters khi được phép, không tắt offload ngay.

## 10. Windows: đọc DF, Payload và trạng thái kết nối

### 10.1. IPv4 ping với cờ DF

~~~powershell
# Windows: -f đặt DF cho IPv4, -l số byte payload, -n số lần
ping -4 -f -l 1472 -n 3 api.example.test
ping -4 -f -l 1372 -n 3 api.example.test

# Traceroute thông thường không tự xác nhận PMTU
tracert -4 api.example.test
~~~

Thông báo “Packet needs to be fragmented but DF set” hỗ trợ giả thuyết MTU nhỏ hơn kích thước thử nghiệm, nhưng cần biết lỗi là **local** hay từ router và có tương ứng với flow ứng dụng không.

### 10.2. IPv6 ping

~~~powershell
ping -6 -l 1452 -n 3 api.example.test
ping -6 -l 1232 -n 3 api.example.test
tracert -6 api.example.test
~~~

Với IPv6 **không dùng `-f` như DF của IPv4**. Một số phiên bản Windows có cách hiển thị lỗi khác, nên Wireshark/ETW/packet capture được phép sẽ hữu ích để đọc chính xác **ICMPv6 Type 2/Code 0 và MTU**.

### 10.3. TCP connect không kiểm tra được PMTU toàn đường

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

Lệnh thành công chỉ xác nhận một kết nối TCP mới tới endpoint đã chọn, **không xác nhận đường có thể tải packet lớn**. Nếu response HTTPS lớn bị treo, phải thu timing/body size và log/capture ở **đúng chiều server → client**.

## 11. Phân biệt PMTU với lỗi TCP, TLS và HTTP

### 11.1. Tại sao SYN tốt nhưng TLS hoặc body bị kẹt?

TCP SYN/SYN-ACK thông thường là packet khá nhỏ. Một TCP connection có thể **thiết lập xong** dù path không chuyển được packet IP gần 1.500 byte. Lỗi chỉ xuất hiện khi sender bắt đầu gửi data segment lớn, ví dụ TLS certificate chain hoặc response body.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as VPN router / PMTU 1400
    participant S as HTTPS server
    C->>S: TCP SYN nhỏ
    S-->>C: SYN ACK nhỏ
    C->>S: ACK
    S-->>R: TLS/HTTP packet 1500 B với DF
    Note over R: Packet lớn hơn 1400 B
    R-->>S: ICMP Type3 Code4, Next-Hop MTU=1400
    Note over S: Nếu không nhận/xử lý ICMP sẽ retransmit quá lớn
~~~

Tuy nhiên **TLS treo không tự đồng nghĩa PMTU**. Cần đối chiếu TLS handshake/certificate, SNI, ALPN, CPU, proxy và path, không chỉ kích thước response.

### 11.2. MSS và MTU: tính đúng phạm vi

Giả sử đường **IPv4 PMTU 1.400** đã xác minh và không có options trong mô hình:

\[
MSS_{\mathrm{IPv4}} \approx 1400-20-20=1360\ B
\]

Với IPv6:

\[
MSS_{\mathrm{IPv6}} \approx 1400-40-20=1340\ B
\]

**MSS là TCP data**, khác kích thước IP packet và ICMP MTU. TCP options, IPv4 options, IPv6 extension headers và segmentation có thể ảnh hưởng thực tế. SYN MSS là giá trị quảng bá của khả năng nhận, không chứng minh mọi gói outbound đã tuân theo PMTU mới.

### 11.3. MSS clamping: có ích nhưng không phải thuốc chung

Một router/proxy có thể chỉnh **TCP MSS option trên SYN/SYN-ACK** để hạn chế TCP data segment qua VPN/tunnel PMTU nhỏ. Khi có bằng chứng tốt về PMTU và đường ICMP khó khắc phục, MSS clamping đôi khi là giải pháp thiết kế phù hợp.

Nhưng:

- Chỉ tác động vào **TCP**, không sửa trực tiếp QUIC/UDP, DNS/UDP hoặc ICMP Echo.
- Thường ảnh hưởng quá trình **thiết lập connection mới**; không mặc định sửa các connection cũ.
- MSS quá thấp tăng overhead và có thể giảm throughput.
- Không sửa HTTP 413, TLS cert mismatch, proxy 502 hay lỗi backend.
- Không thay thế việc kiểm tra ICMP PMTUD và root cause nếu firewall đang chặn sai.

**Không đề xuất giảm MSS về một số đoán chừng trên mọi interface.** Cần xác định đúng tunnel, outer/inner MTU, chiều flow, loại traffic và phép đo trước/sau.

### 11.4. HTTP response lớn không phải một IP packet lớn

Một HTTP response 50 MiB được TCP/QUIC phân thành nhiều packet. Không so kích thước file 50 MiB trực tiếp với MTU 1.500. PMTU liên quan **mỗi IP packet/datagram đang được truyền**. Nếu HTTP upload bị **413 Payload Too Large**, đó thường là chính sách HTTP proxy/app, không phải ICMP fragmentation error.

### 11.5. Khi nào ưu tiên hướng mạng khác?

| Triệu chứng | PMTU có khả năng không? | Kiểm tra phân biệt |
| --- | --- | --- |
| Ping nhỏ OK, lớn DF fail và nhận ICMP Type3/Code4 đúng flow | Có bằng chứng mạnh | MTU field, quote, sender reaction |
| IPv6 Type2/Code0 có MTU 1280 và response lớn treo | Có bằng chứng đáng kể | IPv6 path, PTB delivery, packet size |
| TCP SYN timeout ngay cả với gói nhỏ | Chưa ưu tiên | Routing, ACL, SYN/SYN-ACK, server listener |
| TCP established nhưng HTTP 413 | Không phải lời giải thích trực tiếp | HTTP body limits, proxy |
| TLS certificate invalid | Không phải vấn đề MTU chính | SNI/certificate/CA chain |
| TCP retransmissions ở mọi kích thước với queue drops cao | Có thể loss/congestion | Counter queue, RTT, pcap |
| Chỉ HTTP/3 qua UDP lỗi còn HTTP/2 OK | Có thể nhưng chưa đủ | UDP ACL, QUIC logs, PMTU/datagram size |
| Một CDN edge lỗi, edge khác tốt | Có thể do path/edge | Giữ IP, TLS/HTTP logs và packet capture |

## 12. UDP/QUIC và tunnel: không dùng TCP MSS để chữa mọi lỗi

### 12.1. UDP không có TCP segmentation

UDP packet được ứng dụng/transport tạo thành datagram; không có TCP MSS ở UDP. Với IPv4, router có thể fragment nếu điều kiện cho phép; với IPv6 router không fragment. Một ứng dụng UDP cần chọn datagram size phù hợp, có thể dựa vào PTB/PLPMTUD hoặc giới hạn thiết kế.

Nếu một VPN mang IP packets bên trong UDP, phải phân biệt **UDP datagram outer** với **inner TCP/UDP packet**. ICMP PTB từ underlay có thể gửi tới **tunnel endpoint**, không trực tiếp tới ứng dụng client. Tunnel cần xử lý PMTU/fragmentation/metadata đúng theo kiến trúc.

### 12.2. QUIC Initial và ngưỡng 1.200 byte

QUIC v1 dùng UDP. Trong handshake, client Initial datagram cần đủ **tối thiểu 1.200 byte UDP payload** theo quy định giao thức. Điều này **không có nghĩa PMTU=1.200**:

- IPv4 basic header 20 B + UDP header 8 B + QUIC UDP payload 1.200 B = khoảng **1.228 B IP packet**.
- IPv6 basic header 40 B + UDP header 8 B + payload 1.200 B = khoảng **1.248 B IP packet**.

Có extension/encapsulation thì tổng kích thước khác. Với QUIC, tìm **log handshake, packet size, loss/PTO, DPLPMTUD/qlog** và ICMP PTB nếu có. Một kết quả `curl --http3-only` lỗi trong khi HTTP/2 chạy **chưa đủ chứng minh MTU**; còn UDP ACL/NAT, QUIC version/TLS/ALPN và edge routing.

### 12.3. Ví dụ inner/outer VPN

~~~text
Inner IPv4 client packet:           1500 B
Tunnel overhead giả định:             80 B
Outer packet cần truyền:            1580 B
Outer path MTU:                      1500 B
Inner effective ceiling:            1420 B (mô hình đơn giản)
~~~

Nếu encapsulation không xử lý thích hợp, outer packet không đi được. Một PTB outer có thể gửi tới gateway; gateway có thể cần cập nhật tunnel PMTU hoặc phát thông tin hữu ích cho inner sender. Đừng kết luận client đã nhận cùng một ICMP từ underlay.

### 12.4. IPv4/IPv6 và chiều đi khác nhau

Một hostname có A/AAAA; IPv4 và IPv6 có thể đi đường khác. VPN còn có split tunneling hoặc MTU khác giữa hai hướng. Khi so HTTP/2 vs HTTP/3, hoặc ping IPv4 vs IPv6, phải ghi **IP thực, protocol, source, route, thời điểm và endpoint** để không nhầm kết quả của đường khác.

## 13. Vì sao không thấy ICMP chưa đủ kết luận?

### 13.1. Router có thể rate-limit hoặc firewall drop

ICMP là control-plane traffic trong nhiều thiết bị; rate limit có thể khiến không phải mọi packet quá lớn đều có phản hồi. Firewall/NAT đường về có thể chặn ICMP error, hoặc thiết bị tunnel không gửi error về inner sender đúng cách.

**Ba kết luận cần tránh:**

- “Không có ICMP ở client, chắc chắn không phải MTU.”
- “Router đã phát ICMP, vậy client chắc chắn biết PMTU.”
- “Client nhận PTB, vậy dữ liệu TCP/HTTP chắc chắn hồi phục.”

Mỗi điều cần phép đo **độc lập**: capture router, capture sender, transport behavior và HTTP result.

### 13.2. ICMPv4 và ICMPv6 có các Type gần giống tên nhưng khác nghĩa

| Thông báo | Ý nghĩa |
| --- | --- |
| ICMPv4 Type 3 Code 4 | Fragmentation Needed / DF |
| ICMPv4 Type 3 Code 3 | Port Unreachable |
| ICMPv4 Type 11 | Time Exceeded |
| ICMPv6 Type 2 Code 0 | Packet Too Big |
| ICMPv6 Type 1 | Destination Unreachable |
| ICMPv6 Type 3 | Time Exceeded |
| ICMP Echo Reply | Phản hồi phép thử Echo |

**Không gọi ICMPv6 Type 3 là Packet Too Big.** Cũng không gọi Time Exceeded ở hop traceroute là một thông báo PMTU.

### 13.3. Thông báo ICMP giả mạo và giá trị MTU không hợp lệ

ICMP error có thể bị tạo giả. Endpoint/firewall cần kiểm tra **quoted flow có đang tồn tại, giá trị có hợp lệ theo protocol và nguồn có liên quan không**. Một PTB lẻ báo MTU rất thấp không nên được dùng để thay đổi cấu hình toàn hệ thống. Tuy nhiên chặn **mọi PTB** để tránh spoof sẽ gây black hole; cần chính sách cân bằng.

## 14. Quy trình chẩn đoán theo bằng chứng

~~~mermaid
flowchart TD
    A["Chốt source/dest, protocol, chiều lỗi, thời điểm"] --> B["Kiểm tra DNS, IP family, route, tunnel/MTU"]
    B --> C["Đối chứng request nhỏ và lớn trong cùng điều kiện"]
    C --> D{"Lỗi có tương quan packet size?"}
    D -->|Không rõ| E["Đo TCP/TLS/HTTP, queue loss, ACL và server logs"]
    D -->|Có| F["Bắt packet kích hoạt và ICMP tại ranh giới"]
    F --> G{"Đúng IPv4 Type3/Code4 hoặc IPv6 Type2/Code0?"}
    G -->|Không| H["Kiểm tra loại ICMP, filter, điểm capture và giả thuyết khác"]
    G -->|Có| I["Đọc MTU và quoted original flow"]
    I --> J{"Sender nhận ICMP và giảm packet size?"}
    J -->|Không| K["Đo return path, NAT, firewall, PMTU cache, transport"]
    J -->|Có| L["Kiểm tra request/throughput sau điều chỉnh"]
    E --> M["Chọn phép thử phân biệt và biện pháp có phê duyệt"]
    H --> M
    K --> M
    L --> M
~~~

### Bước 1 — Mô tả lỗi đúng tầng

Ghi URL/flow, source IP:port, destination IP:port, protocol, IPv4/IPv6, VPN, route, client/server, thời gian có timezone, request ID và biểu hiện **upload hay download**, **gói nhỏ hay gói lớn**.

Một mô tả tốt:

> “Từ VPN A, GET nhỏ 200 nhưng download lớn timeout. TCP handshake OK; server phát packet IPv4 1.500 B DF=1, router tunnel báo ICMP Type3/Code4 MTU 1.400. Chưa xác minh server đã nhận PTB và giảm packet size.”

### Bước 2 — Kiểm tra địa chỉ và đường thật

Thu DNS A/AAAA được client dùng, `remote_ip` hoặc socket peer thực, VPN/tunnel path, inner/outer interface MTU, proxy/LB termination. Nếu route ECMP, gói ICMP Echo có thể không đi cùng đường 5-tuple TCP/UDP của ứng dụng.

### Bước 3 — Tìm bằng chứng kích thước

Ghi IP total length/IPv6 payload length, cờ DF trên IPv4, các fragment nếu có, packet size trên **wire** và so với MTU interface/underlay. Nếu pcap trong host thấy segment lớn bất thường, xét **TSO/GSO/GRO** trước khi kết luận packet vượt MTU đã lên wire.

### Bước 4 — Ghép ICMP với flow đúng

Đọc outer source, Type/Code, MTU, quoted original source/destination/protocol/ports, timestamp. Qua NAT hoặc tunnel cần mapping log/capture hai đầu; không dùng outer ICMP source để tìm application socket.

### Bước 5 — Theo chiều về và phản ứng sender

ICMP đã đến source chưa? Source đã đổi packet size, TCP data segment hoặc QUIC probe chưa? Nếu không, tìm firewall drop, NAT quote translation, PMTU cache, endpoint policy, transport errors và route thay đổi.

### Bước 6 — Loại giả thuyết cạnh tranh

Đặt cạnh MTU các giả thuyết **congestion loss, ACL, TLS certificate, HTTP 413/502/504, server body pacing, client receive window, proxy buffering**. Một phép ping lớn fail không loại trừ những nguyên nhân này.

### Bước 7 — Chỉ thay đổi có kiểm soát

| Bằng chứng đã thu | Biện pháp có thể cân nhắc | Giới hạn |
| --- | --- | --- |
| Router phát ICMP đúng flow nhưng ACL chặn đường về | Cho phép ICMP error liên quan flow theo type/code/policy | Không mở vô điều kiện |
| Tunnel inner MTU cấu hình vượt khả năng outer đã xác minh | Điều chỉnh MTU đúng tunnel/encapsulation | Tránh giảm toàn hệ thống |
| TCP thường bị black hole trên một tunnel và PMTUD bị chặn | Sửa PMTUD; khi cần cân nhắc TCP MSS clamp | Không sửa UDP/QUIC |
| PTB đến và sender tự thích nghi, request thành công | Giám sát hiệu năng và SLA | Không cần chỉnh chỉ vì có PTB |
| HTTP 413 hoặc proxy error, không có bằng chứng MTU | Sửa policy/ứng dụng theo quyền | MTU không thay upload limit |
| QUIC lỗi nhưng chưa biết packet size | Kiểm tra UDP/QUIC logs, NAT, TLS/ALPN và PMTU | Không gán MTU từ HTTP/2 fallback |

Mọi thay đổi yêu cầu **quyền thực hiện, phạm vi hẹp, rollback và đo trước/sau cùng mức tải**.

## 15. Tám ca chẩn đoán thực tế

### Ca A — IPv4 PMTUD đang hoạt động đúng

**Dữ liệu giả định:** server gửi packet 1.500 B với DF=1; router tunnel trả Type3/Code4 MTU=1.400; server nhận ICMP, sau đó gửi packet nhỏ hơn hoặc bằng 1.400 B; download hoàn tất.

**Suy luận:** thông báo ICMP **không phải bằng chứng mạng hỏng**, mà có thể chứng minh PMTUD đang thích nghi. Nếu khởi đầu chậm vượt SLA, đo thời gian hội tụ/path variation thay vì chặn ICMP.

### Ca B — Firewall drop ICMP trên đường về tạo black hole

**Dữ liệu:** router phát Type3/Code4 đúng TCP flow, firewall ingress ghi drop của ICMP error, server không nhận, tiếp tục retransmit packet 1.500 B; chặng tunnel chỉ mang 1.400.

**Suy luận:** có bằng chứng mạnh về **feedback PMTU không tới sender**. Kiểm tra policy, quoted 5-tuple và đường NAT, đề xuất allow ICMP đúng loại/flow nếu phù hợp. Không chỉnh DNS hoặc certificate vì TCP handshake đã thành công.

### Ca C — IPv6 Type2/Code0 bị chặn nhưng IPv4 tốt

**Dữ liệu:** IPv6 client đến server qua tunnel, router phát Packet Too Big MTU=1.280; security policy chặn ICMPv6 Type 2. Cùng hostname qua IPv4 sử dụng đường khác và hoàn tất download.

**Suy luận:** IPv6 PMTUD black hole là giả thuyết ưu tiên, nhưng cần chứng minh quoted flow và đường thực. Không dùng `-f` để thử DF IPv6; không giảm IPv6 MTU dưới 1.280 theo phỏng đoán.

### Ca D — Lỗi local Message too long

**Dữ liệu:** Linux `ping -M do -s 1472` báo `local error: message too long, mtu=1400`; tunnel interface MTU=1.400, host không phát packet tương ứng trên interface.

**Suy luận:** đây là kiểm tra MTU tại kernel/route **trước khi gửi**, không phải bằng chứng router Internet đã phát Type3/Code4. Thử kích thước phù hợp và capture flow thật trước khi quy router bên ngoài.

### Ca E — HTTP 413 bị hiểu sai thành fragmentation

**Dữ liệu:** upload 30 MiB trả HTTP 413 ngay từ reverse proxy; TCP/TLS OK; access log ghi request body limit, không có packet drop/PTB liên quan.

**Suy luận:** vấn đề là **giới hạn HTTP upload**, không phải IP MTU. Hướng sửa thuộc quy định upload/cấu hình proxy hoặc thiết kế chunk upload, không phải MSS clamp.

### Ca F — HTTP/3 qua VPN timeout, HTTP/2 qua TCP chạy

**Dữ liệu:** curl h3-only timeout qua VPN nhưng h2 200. Capture cho thấy gói QUIC UDP lớn gặp drop theo kích thước trong tunnel; log QUIC ghi probes/loss; không có ACL block UDP/443 hoặc lỗi QUIC version/ALPN.

**Suy luận:** PMTU/datagram sizing là giả thuyết mạnh sau khi đã thu thêm bằng chứng, **không phải chỉ từ fallback sang TCP**. TCP MSS clamp không giải quyết QUIC vì QUIC dùng UDP.

### Ca G — Host capture hiển thị TCP segment 16 KB

**Dữ liệu:** MTU NIC 1.500, host tcpdump hiển thị super-packet lớn, nhưng switch mirror thấy frame phù hợp MTU, offload TSO/GSO bật, không có ICMP PTB, ứng dụng bình thường.

**Suy luận:** đây là **hiệu ứng offload tại điểm capture**, không chứng minh MTU ngoài mạng bị vi phạm. Không tắt offload hoặc giảm MTU toàn host chỉ để hiển thị pcap.

### Ca H — Hai lần ping đi hai IP CDN khác nhau

**Dữ liệu:** `ping -M do -s 1372` thành công tới IP A; phép `-s 1373` fail nhưng hostname phân giải sang IP B. Không có ICMP MTU rõ ràng.

**Suy luận:** không thể kết luận PMTU=1.400 vì phép đối chứng **đổi IP đích/đường đi**. Giữ destination IP/source/time, ghi route, thử kích thước và tìm ICMP đúng quoted flow.

## 16. Bài tập thực hành có hướng giải

### Bài 1 — Xác định đúng thông báo PMTU

Cho các log:

~~~text
A. ICMPv4 Type 3 Code 4; Next-Hop MTU 1400
B. ICMPv4 Type 3 Code 3
C. ICMPv6 Type 2 Code 0; MTU 1280
D. ICMPv6 Type 3 Code 0
~~~

**Hỏi:** dòng nào trực tiếp nói packet vượt MTU?

**Đáp án:** **A và C**. B là Port Unreachable IPv4; D là Time Exceeded IPv6. Không đánh đồng các thông điệp có từ “unreachable” hoặc “time”.

### Bài 2 — Tính payload ping cho MTU 1.420

Giả định không có IPv4 options/IPv6 extension headers, ICMP header 8 byte. Tính payload Echo lớn nhất để IP packet không vượt **1.420 B**.

\[
IPv4:\ 1420-20-8=\boxed{1392\ B}
\]

\[
IPv6:\ 1420-40-8=\boxed{1372\ B}
\]

**Lưu ý:** giá trị truyền cho `ping -s` hoặc `ping -l` là payload, không phải toàn IP packet. Kiểm tra hệ điều hành, protocol và điểm capture.

### Bài 3 — Tính MSS tham khảo

Đường PMTU=1.380 B, IP/TCP header cơ bản, không có options trong mô hình. Tính MSS TCP.

**Đáp án:** IPv4 `1380-20-20=1340 B`; IPv6 `1380-40-20=1320 B`. Không dùng các giá trị như lệnh MSS clamp tức thì; còn phải kiểm tra tunnel overhead, SYN MSS và data packet thực.

### Bài 4 — Ghép ICMP với đúng flow

~~~text
Flow A: 10.20.1.10:51024 -> 203.0.113.30:443 TCP
Flow B: 10.20.1.10:51025 -> 203.0.113.40:443 TCP

Outer ICMP source: 10.0.0.254
Type3 Code4, MTU=1360
Quoted: 10.20.1.10:51025 -> 203.0.113.40:443 TCP
~~~

**Đáp án:** thông báo khớp **Flow B**, không phải A; outer source là node gửi ICMP. Không đặt MTU toàn mạng 1.360 chỉ từ thông báo của một hướng/đường.

### Bài 5 — Router gửi nhưng client không nhận

~~~text
Router: emitted ICMPv4 Type3/Code4 MTU=1400
Firewall inbound: packet received
Firewall outbound: packet denied
Client sender: continues IPv4 DF packets length 1500, retransmissions
~~~

**Hỏi:** giả thuyết mạnh và cách xác minh?

**Gợi ý:** ICMP PMTU feedback bị chặn là giả thuyết mạnh. Kiểm tra quoted tuple, NAT mapping và policy, đối chiếu cùng flow/timestamp; đề xuất cho phép error liên quan theo type/code và giám sát sau thay đổi có quyền.

### Bài 6 — ICMPv6 MTU khác TCP MSS

Wireshark thấy `ICMPv6 Type2 Code0, MTU=1280` cho TCP flow IPv6. Có nên đặt MSS bằng 1.280?

**Đáp án:** **không**, 1.280 là **IP MTU**, không phải TCP data MSS. Với IPv6 header 40 B và TCP header cơ bản 20 B, MSS tham khảo `1280-40-20=1220 B`. Còn options/extension, transport implementation và direction cần xác minh.

### Bài 7 — Chọn giả thuyết nào?

~~~text
Case 1: upload lớn trả HTTP 413, proxy logs body limit
Case 2: download treo, ICMPv4 Type3/Code4 quoted đúng TCP flow, MTU=1380
Case 3: TCP retransmission mọi packet size, queue drop tăng cao
~~~

**Đáp án định hướng:** Case 2 ưu tiên PMTUD vì có thông báo kích thước **đúng flow**. Case 1 ưu tiên HTTP/proxy policy, Case 3 ưu tiên congestion/queue loss. Dù vậy cần kiểm tra sender reaction trong Case 2 trước khi khẳng định nguyên nhân gốc.

### Bài 8 — Lập kế hoạch an toàn cho VPN production

Ticket: “Người dùng VPN tải file lớn timeout; quản trị viên đề xuất giảm mọi MTU xuống 1.200.”

**Yêu cầu:** viết tối thiểu tám bước trước khi chỉnh.

**Gợi ý:**

1. Ghi client/source, VPN, hostname/IP thực, IPv4/IPv6, request ID và timestamp.
2. Xác định upload hay download, TCP/HTTP2 hay QUIC/HTTP3, proxy/CDN/edge.
3. So request nhỏ và lớn **cùng nguồn/đích/route**, tải nhẹ được phép.
4. Đọc inner/outer MTU, tunnel overhead thực và next-hop/route.
5. Dùng ping IPv4 DF hoặc IPv6 Echo ở kích thước kiểm soát nếu policy cho phép.
6. Capture gói kích hoạt và ICMP tại router/tunnel, đọc Type/Code/MTU/quoted flow.
7. Xác minh ICMP tới sender và sender thay đổi packet sizes/transport stats.
8. Đo hai chiều và trước/sau NAT; so LAN/VPN/IPv4/IPv6 với các biến giữ nguyên.
9. Loại trừ proxy HTTP 413/502, TLS errors, server pacing, loss/ACL.
10. Chỉ sửa ICMP policy/MTU tunnel/TCP MSS khi có quyền phê duyệt, số đo trước/sau và rollback; không đặt IPv6 MTU 1.200 tùy tiện.

## 17. Các lỗi diễn giải cần tránh

| Phát biểu sai | Điều đúng hơn |
| --- | --- |
| “ICMPv4 Type 3 nào cũng là MTU.” | Chỉ **Type3/Code4** liên quan trực tiếp Fragmentation Needed |
| “ICMPv6 Type3 là Packet Too Big.” | PTB là **Type2/Code0** |
| “MTU=1400 nghĩa TCP MSS=1400.” | MSS là TCP payload, phải trừ IP/TCP headers và xét options |
| “Ping -s 1400 là IP packet 1400 B.” | Tham số là **Echo payload**, cần cộng headers |
| “IPv6 có DF giống IPv4.” | IPv6 router không fragment, base header không có DF |
| “Không thấy ICMP ở client tức router không phát.” | Firewall/NAT/return path/rate-limit có thể chặn |
| “Router phát ICMP nghĩa sender đã sửa PMTU.” | Phải thấy sender nhận và packetization thay đổi |
| “Ping nhỏ OK chứng minh download lớn OK.” | Khác packet sizes/chiều/flow/policy |
| “HTTP 413 là IP fragmentation.” | 413 là HTTP application/proxy body limit |
| “TCP handshake tốt chứng minh MTU toàn đường tốt.” | SYN nhỏ hơn data packet |
| “MSS clamp sửa mọi UDP/QUIC.” | MSS clamp chỉ tác động TCP SYN negotiation |
| “IPv6 MTU có thể tùy tiện giảm xuống 576.” | IPv6 có ngưỡng tối thiểu 1.280 theo kiến trúc |
| “Host pcap thấy 16 KB nên wire vượt MTU.” | Có thể là TSO/GSO/GRO, cần wire-side capture |
| “Chặn tất cả ICMP không ảnh hưởng HTTPS.” | PMTUD cần error phù hợp |
| “PTB bất kỳ đều đáng tin.” | Phải đối chiếu quoted flow, tính hợp lệ, chính sách |
| “MTU NIC 1500 nghĩa PMTU cũng 1500.” | Chặng tunnel/overlay/route có thể thấp hơn |
| “Mỗi HTTP response lớn là một IP packet lớn.” | TCP/QUIC packetizes thành nhiều packet |
| “Không có ICMP thì chắc chắn không phải PMTU.” | Có thể black hole hoặc PLPMTUD không dùng ICMP |
| “Mọi hướng có cùng PMTU.” | Hướng đi/về, ECMP và IPv4/IPv6 khác đường |

## 18. Mẫu phiếu điều tra MTU và PMTUD

~~~text
Mã sự cố, mức ảnh hưởng, thời điểm và múi giờ:
Ứng dụng/URL/method, status/timeout, response size:
Client/server/source IP:port, destination IP:port, protocol:
DNS A/AAAA, IP thực, IPv4/IPv6, VPN/proxy/CDN/edge:
Chiều lỗi: upload client->server hay download server->client:
Interface/inner/outer MTU và loại tunnel, encapsulation overhead:
Route, source interface, ECMP/VRF/NAT mapping:
IP packet size, IPv4 DF hoặc IPv6 headers (đúng điểm capture):
ICMP Type/Code và Next-Hop MTU / IPv6 MTU:
Outer ICMP source/destination, timestamp:
Quoted original IP/ports/protocol, có khớp flow không:
ICMP phát tại router, qua firewall, tới sender hay bị drop:
Sender có đổi packet size/PMTU/MSS/QUIC probe sau khi nhận không:
TCP SYN MSS, retransmission, TLS timing và HTTP response:
UDP/QUIC datagram size, loss/PTO, qlog hoặc server logs:
Đối chứng payload nhỏ/lớn, IPv4/IPv6, LAN/VPN, cùng IP:
Host offload và ranh giới capture (wire-side hay inside stack):
Giả thuyết chính, dữ liệu xác minh:
Giả thuyết cạnh tranh và phần chưa có bằng chứng:
Phép thử tiếp theo, quyền thực hiện, rủi ro:
Thay đổi được duyệt, phạm vi, rollback và đo lại:
Kết quả end-to-end của request người dùng sau thay đổi:
~~~

Một ghi chú “MTU thấp” chưa đủ để người trực ca sau hành động. Cần nói rõ **MTU của chặng nào, hướng nào, thông báo từ ai, flow gốc là gì, client có nhận và giảm kích thước packet hay không**.

## 19. Tổng kết

- Với **IPv4**, thông báo **ICMP Destination Unreachable Type 3/Code 4 – Fragmentation Needed** xuất hiện khi một packet DF không forward được vì chặng kế tiếp có MTU thấp hơn. **Next-Hop MTU** thường có trong ICMP và có thể bằng 0 ở thiết bị cũ.
- Với **IPv6**, router không fragment packet transit; nó báo **ICMPv6 Packet Too Big Type 2/Code 0** với trường **MTU**. IPv6 có ngưỡng tối thiểu **1.280 B** và không có DF trong base header.
- **Outer IP header** cho biết ai phát ICMP; **quoted original packet** cho biết flow nào kích hoạt. Qua NAT/tunnel, phải đối chiếu translation và điểm capture.
- **PMTUD black hole** cần chứng minh packet lớn bị rơi và sender không nhận/sử dụng feedback thích hợp; ping nhỏ thành công hoặc thiếu ICMP không đủ để kết luận.
- **Ping payload, IP MTU và TCP MSS là ba số khác nhau**. Hãy cộng/trừ headers đúng, ghi IPv4/IPv6, options và encapsulation.
- **MSS clamping chỉ liên quan TCP**, không trực tiếp sửa QUIC/UDP. Lỗi TLS, HTTP 413, proxy/backend hoặc congestion có thể có biểu hiện tương tự.
- Giữ chính sách bảo mật: cho phép ICMP error thiết yếu **theo type/code/flow**, kiểm tra spoof và không thu capture quá mức.
- Chỉ đề xuất điều chỉnh **sau khi** đã có packet size, ICMP Type/Code/MTU, quoted flow, bằng chứng ở sender, và phép đo end-to-end trước/sau với rollback.

**Nguyên tắc cuối:** khi gặp “Fragmentation Needed” hoặc “Packet Too Big”, hãy trả lời bằng bằng chứng **ai phát thông báo, gói IP nào quá lớn, MTU nào được quảng bá, thông báo có đến nguồn không, và nguồn có thay đổi kích thước truyền không**. Nếu chưa biết một mắt xích, ưu tiên **đo thêm** thay vì **đổi MTU/MSS/firewall**.
