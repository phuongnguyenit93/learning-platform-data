# Đọc địa chỉ, cổng, cờ và dấu thời gian của một luồng cụ thể

Một người dùng báo ứng dụng HTTPS đôi khi mất hơn 3 giây mới mở trang. Tệp capture có hàng nghìn gói từ nhiều kết nối. Nếu chỉ tìm `tcp.analysis.retransmission` rồi kết luận «mạng mất gói», hoặc nhìn cổng `443` rồi gán mọi packet cho đúng API đang lỗi, kết luận sẽ rất dễ sai. **Việc đầu tiên là chọn chính xác một luồng, xác định đầu nào gửi/nhận, và dựng lại chuỗi sự kiện theo thời gian.**

Bài thuộc chương **Phân tích Wireshark** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là đọc địa chỉ IP/MAC, cổng TCP/UDP, các cờ TCP, sequence/acknowledgment và dấu thời gian; sử dụng bộ lọc phù hợp để biến một pcap lớn thành **bằng chứng cho một kết nối cụ thể**. Phương pháp này hỗ trợ chẩn đoán từ DNS, IP, routing, TCP, TLS đến HTTP mà **không thay cấu hình khi chưa khoanh vùng được nguyên nhân**.

> **Quy ước:** `192.0.2.10` (client), `198.51.100.20` (server), `203.0.113.5` (gateway) là các địa chỉ IPv4 trong dải dành cho tài liệu; `2001:db8::/32` là dải IPv6 ví dụ. Timestamp, port, TCP sequence và log trong bài đều là **dữ liệu giả định**, không phải kết quả đo hệ thống thật. Chỉ capture lưu lượng trong phạm vi được cấp quyền; pcap có thể chứa địa chỉ cá nhân, hostname, token, cookie và dữ liệu nghiệp vụ.

## 1. Học xong cần làm được gì?

Sau bài học, người học có thể:

1. Xác định **luồng cần điều tra** từ hostname, IP, transport, cặp cổng, thời gian và máy quan sát, thay vì lọc toàn bộ cổng 443 rồi đoán.
2. Phân biệt **capture filter** với **display filter**, và biết giới hạn của từng loại khi dữ liệu có NAT, tunnel hoặc packet loss.
3. Đọc **source/destination IP, MAC, source/destination port**, xác định phía khởi tạo TCP và hướng của từng packet trong bối cảnh quan sát.
4. Diễn giải **SYN, ACK, FIN, RST, PSH**, sequence/ack number và TCP retransmission mà không nhầm cờ với nguyên nhân.
5. Dựng **timeline** từ frame timestamps: SYN → SYN-ACK → ACK → TLS/ứng dụng → FIN/RST, đồng thời nhận biết sai lệch khi so đồng hồ nhiều máy.
6. Nhận diện giới hạn của pcap đối với HTTPS/TLS, HTTP/2 multiplexing, UDP/QUIC và các packet bị ảnh hưởng bởi NIC offload.
7. Tạo biên bản sự cố tách rõ **quan sát, suy luận, giả thuyết và phép kiểm tiếp theo**.

### Một cách đọc nhất quán theo tầng

~~~mermaid
flowchart LR
    A["Chọn đúng sự cố\nthời gian + endpoint"] --> B["Chọn đúng flow\nIP/port/protocol"]
    B --> C["Đọc packet hai chiều\nflags, seq/ack"]
    C --> D["Sắp timeline\nframe timestamp"]
    D --> E["Đối chiếu retransmit,\nTLS/HTTP và log"]
    E --> F["Khoanh vùng chặng lỗi\nvà độ chắc chắn"]
~~~

Đầu ra tốt **không phải** «có 14 packet TCP» mà là, ví dụ: «Client `192.0.2.10:53142` gửi SYN tới `198.51.100.20:443` lúc 10:00:00.000; server trả SYN-ACK sau 32 ms; TCP bắt tay hoàn chỉnh; dữ liệu phía server bắt đầu chậm thêm 2,8 giây. Chưa có bằng chứng mất SYN». Khi đó mới kiểm TLS, HTTP/server processing hoặc proxy bằng phép đo bổ sung.

## 2. Ba khung giao diện Wireshark và nguyên tắc chọn packet

Wireshark thường hiển thị ba vùng:

| Vùng | Chức năng | Thông tin nên đọc |
| --- | --- | --- |
| **Packet List** | Mỗi dòng là packet/frame đã capture hoặc dissect | No., Time, Source, Destination, Protocol, Length, Info; có thể thêm cột tùy chỉnh |
| **Packet Details** | Cây phân tích từng protocol layer | Ethernet, IPv4/IPv6, TCP/UDP, flags, sequence, checksum, TLS và thông tin dissector |
| **Packet Bytes** | Byte thực đã lưu từ frame | Dùng kiểm header/offset, nhưng **độ dài capture có thể bị cắt** bởi snaplen |

Trình tự thao tác cho một packet:

1. Chọn packet trong **Packet List** bằng thời gian/địa chỉ/cổng, **không dựa riêng cột Info**.
2. Mở **Internet Protocol Version 4/6** để đọc source/destination IP, TTL/Hop Limit, Total Length và các cờ nếu cần.
3. Mở **Transmission Control Protocol** hoặc **User Datagram Protocol** để đọc cổng và các trường transport.
4. Với TCP, xem **Flags, Sequence Number, Acknowledgment Number, Window, TCP options**.
5. Ghi **frame timestamp** và so với packet trước/sau trong cùng flow.
6. Kiểm dữ liệu có bị ảnh hưởng bởi **capture point, filter, dropped packets, truncated snaplen, offload** hay không.

**Cột Protocol là kết quả dissector nhận diện**, không phải bằng chứng độc lập rằng ứng dụng giao tiếp đúng. Ví dụ TCP/443 có thể là TLS, một proxy tunnel hoặc dịch vụ không chuẩn. Cột Source/Destination trong Wireshark cũng thường hiện tầng đã được chọn, có thể được **name resolution** chuyển IP thành tên; bật hiển thị địa chỉ số khi cần đối chiếu.

### Không nhầm tên đã phân giải với địa chỉ gói thật

Wireshark có thể đổi `198.51.100.20` thành hostname nếu bật name resolution; dịch vụ cổng `443` có thể hiện `https` trong một cột. Khi lập biên bản, nên lưu **IP literal và port số**, rồi kèm hostname nếu có bằng chứng từ DNS/SNI/log. **Tên gợi ý không phải định danh được TLS xác minh** và không chứng minh đúng backend sau load balancer.

## 3. Định nghĩa «một luồng cụ thể»: 5-tuple và hai chiều

Một TCP/UDP flow thường được bắt đầu nhận diện bằng **5-tuple**:

\[
(\text{Source IP},\ \text{Source port},\ \text{Destination IP},\ \text{Destination port},\ \text{IP protocol})
\]

Giả sử trình duyệt mở một kết nối TCP:

~~~text
Client 192.0.2.10:53142  ---- TCP --->  Server 198.51.100.20:443
Server 198.51.100.20:443 ---- TCP --->  Client 192.0.2.10:53142
~~~

Hai hướng trên thường thuộc **cùng một TCP conversation**, dù thứ tự source/destination đảo lại. Khi dùng filter chỉ bằng `ip.src` + `tcp.srcport`, bạn sẽ **bỏ sót chiều về**. Một hostname cũng có thể tạo nhiều conversation (HTTP/1.1 nhiều connection, HTTP/2 pooling, IPv4/IPv6 đua kết nối, retry).

| Trường | Packet client → server | Packet server → client |
| --- | --- | --- |
| IP source | `192.0.2.10` | `198.51.100.20` |
| TCP source port | `53142` | `443` |
| IP destination | `198.51.100.20` | `192.0.2.10` |
| TCP destination port | `443` | `53142` |
| Protocol | `TCP (IP protocol 6)` | `TCP (IP protocol 6)` |

**Source port 53142** thường là cổng tạm do client chọn, nhưng không phải mọi phiên đều mang cổng client lớn và server 443. Proxy, NAT, port forwarding, custom service ports và client/server role đặc thù có thể đảo giả định. **Phía gửi SYN đầu tiên**, log endpoint và kiến trúc dịch vụ là bằng chứng tốt hơn việc đoán vai trò từ số cổng.

### Một flow không tương đương một request

- **HTTP/1.1 keep-alive:** nhiều HTTP requests có thể lần lượt đi qua một TCP connection.
- **HTTP/2:** nhiều streams/requests có thể **multiplex đồng thời** trên cùng TCP connection.
- **gRPC native trên HTTP/2:** một RPC thường là một HTTP/2 stream, nhưng nhiều RPC chia sẻ một TCP connection.
- **WebSocket:** sau handshake, một connection có thể truyền nhiều messages lâu dài.
- **QUIC/HTTP/3:** dùng UDP, có connection ID và có thể thay đổi 5-tuple khi NAT rebinding hoặc migration.

Vì thế `tcp.stream == 7` trong Wireshark là một TCP conversation **trong tệp capture đó**, **không** phải mã ứng dụng, request ID hay số stream HTTP/2. Không dùng `tcp.stream` để ghép trực tiếp hai tệp pcap ở hai thiết bị: chỉ số này được dissector tạo **cục bộ theo từng capture**.

## 4. Capture filter khác display filter như thế nào?

**Capture filter** được áp dụng **khi bắt gói**, thường dùng cú pháp BPF/libpcap. Packet không khớp có thể **không được lưu**; bạn không thể lấy lại từ chính pcap đó. **Display filter** được áp dụng **khi xem** trong Wireshark; nó ẩn các gói khỏi danh sách nhưng không xóa chúng khỏi file.

| Mục đích | Capture filter (BPF/tcpdump) | Display filter (Wireshark) |
| --- | --- | --- |
| Chọn TCP/443 | `tcp port 443` | `tcp.port == 443` |
| Chọn địa chỉ nguồn hoặc đích | `host 192.0.2.10` | `ip.addr == 192.0.2.10` |
| Chọn IPv6 | `ip6` | `ipv6` |
| Chọn UDP/53 | `udp port 53` | `udp.port == 53` |
| Chọn IPv4 hai host | `host 192.0.2.10 and host 198.51.100.20` | `ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20` |
| Chọn TCP stream số 7 | **Không** có cú pháp tương đương `tcp.stream` trong capture filter thuần | `tcp.stream == 7` |
| Lọc TCP RST | `tcp[tcpflags] & tcp-rst != 0` (BPF, tùy link/IP encapsulation) | `tcp.flags.reset == 1` |

**Bẫy phổ biến:** nhập `tcp.port == 443` vào ô capture filter hoặc `tcp port 443` vào display filter rồi tưởng công cụ bị lỗi. Cần dùng đúng cú pháp của vùng đang nhập.

### Capture vừa đủ phạm vi mà vẫn giữ bằng chứng cần thiết

Khi được phép bắt lưu lượng trên Linux:

~~~bash
# Interface eth0 và các IP chỉ là ví dụ, không thực thi trên mạng ngoài quyền.
# Bắt tối đa 200 gói TCP hai chiều giữa hai IP.
sudo tcpdump -ni eth0 -s 0 -c 200 \
  'tcp and host 192.0.2.10 and host 198.51.100.20'

# Chỉ bắt một cặp port cụ thể nếu đã biết flow:
sudo tcpdump -ni eth0 -s 0 -c 200 \
  'tcp and host 192.0.2.10 and host 198.51.100.20 and port 443'
~~~

`-s 0` yêu cầu capture toàn packet theo khả năng hệ thống, có nguy cơ thu payload nhạy cảm. Chỉ dùng khi được cho phép và thật sự cần; có thể dùng snaplen ngắn hơn khi chỉ cần header, nhưng phải ghi rõ **packet bị truncate**. `-c 200` giới hạn số packet được nhận vào phép thử, **không** bảo đảm capture đủ từ SYN đến FIN nếu có nhiều flow.

Không bật capture toàn mạng rồi để chạy vô hạn. Trên thiết bị bận, capture có thể tạo tải, ghi dữ liệu nhạy cảm và **drop gói ở chính quá trình capture**. Nếu lưu pcap, đặt giới hạn kích thước/thời gian, quyền truy cập và vòng đời lưu trữ theo quy định, không gửi raw pcap ra ngoài tổ chức khi chưa có phép.

## 5. Tìm một TCP conversation bằng Wireshark

Giả sử biết client `192.0.2.10`, server `198.51.100.20` và TCP/443.

**Bước 1 — Hạn chế theo endpoint:**

~~~text
tcp && ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20
~~~

Filter này chọn TCP packets mà địa chỉ IPv4 ở hai phía chính là hai IP đó (không phụ thuộc cổng). Nó vẫn có thể gồm **nhiều TCP conversations** giữa hai host.

**Bước 2 — Giới hạn theo cặp cổng nếu đã biết:**

~~~text
tcp && (
  (ip.src == 192.0.2.10 && tcp.srcport == 53142 &&
   ip.dst == 198.51.100.20 && tcp.dstport == 443)
  ||
  (ip.src == 198.51.100.20 && tcp.srcport == 443 &&
   ip.dst == 192.0.2.10 && tcp.dstport == 53142)
)
~~~

Đây là filter **hai chiều** cho 4-tuple TCP cụ thể; với TCP cùng IP/port được tái sử dụng về sau, có thể có **hơn một kết nối theo thời gian**. Nếu Wireshark nhận diện riêng conversations, bước tiếp dùng TCP stream index và timeline.

**Bước 3 — Dùng Conversations hoặc Follow TCP Stream:**

- Trong **Statistics → Conversations → TCP**, xem endpoints, số packets/bytes và khoảng thời gian tương ứng. Các mục menu có thể thay đổi theo phiên bản.
- Chọn packet thuộc kết nối mong muốn rồi dùng **Follow → TCP Stream** để đặt filter như `tcp.stream == 7` cho stream được dissector đánh số.
- Xem **packet list sau khi lọc**, không chỉ cửa sổ Follow Stream: cửa sổ này thường trình bày dữ liệu theo thứ tự và có thể làm bạn bỏ qua các gói handshake, ACK-only hoặc retransmission.
- Trong **Analyze / TCP Stream Graphs** (tên menu phụ thuộc bản), có thể dùng **Time-Sequence (Stevens)**, RTT graph hoặc throughput graph để hỗ trợ phân tích, nhưng dữ liệu đồ thị cần đối chiếu với packet flags và vị trí capture.

**Bước 4 — Ghi nguồn và tính đủ của pcap:** điểm bắt (client/server/firewall/SPAN), interface, thời gian bắt đầu, capture filter, packet drops, snaplen và trạng thái TLS decryption (nếu có). Một TCP stream mà capture bắt đầu **giữa phiên** sẽ không có SYN dù kết nối thật đã bắt tay trước đó.

### Flow IPv6 thì thay gì?

Wireshark dùng `ipv6.src`, `ipv6.dst` và `ipv6.addr` khi cần lọc IPv6. Ví dụ:

~~~text
tcp && ipv6.addr == 2001:db8:1::10 && ipv6.addr == 2001:db8:1::20
~~~

Địa chỉ IPv6 link-local `fe80::/10` cần gắn **interface/scope** khi kiểm ở hệ điều hành; trong pcap có interface capture liên quan. Nếu có tunnel/NAT64, packet có thể mang **inner/outer IP** khác nhau, do đó chọn field đúng tầng đang phân tích thay vì chỉ tin cột Source hiển thị.

## 6. Địa chỉ và cổng: xác định hướng gói trước khi đọc cờ

Một packet có thể có nhiều tầng địa chỉ:

~~~text
Ethernet:
  Source MAC      02:11:22:33:44:55
  Destination MAC 02:aa:bb:cc:dd:ee

IPv4:
  Source IP       192.0.2.10
  Destination IP  198.51.100.20
  Protocol        TCP (6)

TCP:
  Source port     53142
  Destination port 443
~~~

MAC trong ví dụ chỉ minh họa một frame trên link đang bắt. **MAC đích của frame Ethernet thường là next hop cục bộ**, không nhất thiết MAC của server Internet. Sau router, MAC thay đổi theo từng link; IP có thể giữ nguyên nếu không NAT, nhưng **TTL giảm** và checksum header IPv4 được cập nhật. Vì vậy không dùng MAC khác nhau ở hai capture để kết luận packet không thuộc cùng flow.

### Khi đi qua SNAT hoặc DNAT

Nếu client đi qua NAT, cùng một packet logic có thể xuất hiện như sau:

~~~text
Trước SNAT (gateway LAN ingress):
  192.0.2.10:53142 -> 198.51.100.20:443  TCP

Sau SNAT (gateway WAN egress):
  203.0.113.5:41234 -> 198.51.100.20:443 TCP

Phản hồi trước reverse NAT:
  198.51.100.20:443 -> 203.0.113.5:41234 TCP

Phản hồi sau reverse NAT:
  198.51.100.20:443 -> 192.0.2.10:53142 TCP
~~~

Hai pcap ở hai phía NAT sẽ không có cùng tuple theo nghĩa đen. Để ghép đúng một connection cần **NAT/session translation log, timestamp, TCP sequence/ACK, packet lengths, direction** và bối cảnh routing. Nếu reverse proxy **terminate TCP rồi tạo upstream connection mới**, TCP sequence và stream cũng **không còn được bảo toàn** như NAT đơn thuần; ghép bằng request/trace ID hoặc log proxy.

| Quan sát | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| IP client → IP server, source port tạm, destination 443 | Đây là một packet TCP đi tới port 443 của endpoint đang capture | TLS xác thực thành công hoặc HTTP status 200 |
| Có SYN đầu tiên từ source port 53142 | Phía đó **khởi tạo** TCP connection trong capture đủ | Phía đó luôn là «người dùng cuối» nếu có proxy |
| Cổng 443 thấy nhiều `tcp.stream` | Có nhiều TCP connections tới/qua cổng đó | Mỗi stream luôn tương ứng một HTTP request |
| Ở WAN NAT source port đổi | Có translation hoặc một kết nối/tuyến khác | Server tự đổi port TCP sau khi bắt tay |
| IP packet được encapsulate trong VPN | Cột Source có thể hiển thị outer hoặc inner tùy lớp dissector | Outer IP và inner IP là một cặp endpoint |

**Ghi nguồn quan sát trước khi gọi một IP là client/server.** Ví dụ ở reverse proxy, `source IP` trên upstream connection chính là proxy, còn người dùng thật chỉ có thể hiện trong access log hoặc header được hệ thống tin cậy truyền tiếp. `X-Forwarded-For` không có mặt mặc định trong TCP header và có thể bị giả mạo nếu gateway không kiểm soát; không dùng nó làm chứng cứ độc lập từ pcap đã mã hóa.

## 7. Đọc TCP flags đúng tầng và đúng hướng

TCP header có các **cờ điều khiển** giúp nhận biết việc bắt đầu/duy trì/đóng phiên. Trong Wireshark, mở **Transmission Control Protocol → Flags**; cột Info thường ghi `[SYN]`, `[SYN, ACK]`, `[ACK]`, `[PSH, ACK]`, `[FIN, ACK]` hoặc `[RST, ACK]`.

| Flag | Ý nghĩa chính | Gợi ý khi phân tích |
| --- | --- | --- |
| **SYN** | Đồng bộ sequence number, khởi tạo kết nối | Xác định phía mở TCP, SYN retransmission, server có trả SYN-ACK không |
| **ACK** | Acknowledgment number có hiệu lực | Biết peer đã xác nhận byte TCP đến đâu, **không chứng minh ứng dụng xử lý byte đó** |
| **FIN** | Bên gửi đã hết dữ liệu theo chiều gửi của mình | Đóng một chiều (half-close); TCP có thể còn nhận theo chiều kia |
| **RST** | Reset TCP connection | Có thể do endpoint, proxy, firewall/middlebox; cần xác định nơi phát và bối cảnh |
| **PSH** | Yêu cầu ưu tiên chuyển data đang có lên ứng dụng theo semantics TCP | **Không** định danh một HTTP request hay message riêng |
| **URG** | Urgent pointer có ý nghĩa | Hiếm trong ứng dụng hiện đại; không dùng làm chỉ báo «gói khẩn cấp mạng» |
| **ECE/CWR** | Tín hiệu liên quan Explicit Congestion Notification (ECN) | Có ích khi điều tra congestion/ECN; không đồng nghĩa packet loss |

Những bit khác và định dạng header có thể hiện tùy TCP options/phiên bản Wireshark. Quan sát **một cờ riêng lẻ phải gắn với sequence/ACK, payload length, stream state và chiều packet**.

### Bộ lọc display cho TCP flags

~~~text
# Các dòng sau là từng display filter riêng; không nhập dòng chú thích vào UI.
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.flags.fin == 1
tcp.flags.push == 1
tcp.flags.ack == 1
~~~

Ví dụ `tcp.flags.syn == 1 && tcp.flags.ack == 0` tìm SYN khởi tạo kiểu điển hình; `tcp.flags.syn == 1 && tcp.flags.ack == 1` tìm SYN-ACK. **Không** lấy `tcp.flags.ack == 1` làm tiêu chí xác định packet đang có dữ liệu: phần lớn các segment khi TCP established cũng mang ACK, kể cả ACK-only.

### Ba bẫy điển hình

1. **FIN không nhất thiết là lỗi.** Server chủ động đóng kết nối idle, client gọi `close()` hoặc HTTP keep-alive hết thời hạn đều có thể dẫn đến FIN bình thường. Muốn biết «ai yêu cầu đóng», so packet FIN đầu tiên của flow với log endpoint và policy.
2. **RST không tự chứng minh firewall reset.** Server có thể reset vì socket không còn tồn tại, client có thể abort, proxy có thể gửi RST khi timeout hoặc middlebox có thể inject RST. Cần capture ở nhiều chặng và log để quy nguồn.
3. **PSH không đồng nghĩa HTTP 200 hay một record TLS.** TCP là byte stream; một message ứng dụng có thể nằm trong nhiều TCP segments và một segment có thể chứa dữ liệu từ nhiều thao tác ứng dụng.

Với HTTPS, ngay cả khi bắt đầy đủ TCP data, nội dung HTTP **được mã hóa bởi TLS**. Không thể dùng một packet `[PSH, ACK] Len=512` để khẳng định nó là HTTP response body, một database record hay thông điệp gRPC, trừ khi có dữ liệu/tín hiệu ứng dụng tương ứng được giải mã và có quyền.

## 8. Sequence number, ACK và độ dài payload của TCP

TCP dùng **sequence number** để đánh số các byte trong từng chiều truyền và **acknowledgment number** để báo byte kế tiếp mong đợi. Wireshark thường bật **relative sequence numbers** theo mặc định để số bắt đầu quanh 0/1 dễ đọc. Đây là chế độ hiển thị; giá trị raw 32-bit trên wire khác.

Ví dụ một TCP connection mới, giả định relative sequence:

~~~text
Client -> Server: SYN        Seq=0, Len=0
Server -> Client: SYN, ACK   Seq=0, Ack=1, Len=0
Client -> Server: ACK        Seq=1, Ack=1, Len=0
Client -> Server: PSH, ACK   Seq=1, Ack=1, Len=148
Server -> Client: ACK        Seq=1, Ack=149, Len=0
Server -> Client: PSH, ACK   Seq=1, Ack=149, Len=512
Client -> Server: ACK        Seq=149, Ack=513, Len=0
~~~

Điều cần tính:

- **SYN chiếm một đơn vị sequence space** dù `TCP payload Len=0`; sau SYN Seq=0, byte dữ liệu đầu thường bắt đầu ở relative Seq=1.
- Client gửi `Len=148` bắt đầu tại `Seq=1`, nên server trả `Ack=149`, nghĩa là đang chờ byte thứ 149 theo relative numbering.
- Server gửi `Len=512` bắt đầu tại `Seq=1`, client trả `Ack=513`. Hai chiều có **sequence space độc lập**.
- **FIN cũng chiếm một đơn vị sequence space**. ACK-only không tiêu tốn byte sequence space như DATA/SYN/FIN.

Nếu một packet DATA mang `Seq=149 Len=500` thì byte tiếp theo dự kiến là `649`. Nếu client gửi lại đúng `Seq=149 Len=500` sau đó, Wireshark có thể gắn nhãn retransmission tùy ngữ cảnh. Nhưng **phải kiểm gói cũ, ACK, timestamp và capture completeness**, không kết luận mất gói chỉ vì một nhãn tự động.

### TCP sequence không phải thứ tự request

Với HTTP/2, một TCP DATA segment có thể chứa frames thuộc nhiều HTTP/2 streams, hoặc chỉ một phần frame. **Sequence number đánh số byte của TCP connection**, không đánh số HTTP request/RPC. Với TLS, record boundaries cũng không trùng chắc với segment boundaries.

### ACK chứng minh được gì?

ACK hợp lệ từ server chứng minh TCP receiver đã **nhận byte vào cơ chế TCP** theo ngữ cảnh sequence/ACK, nhưng **không** chứng minh server application đã đọc, xử lý hoặc commit dữ liệu. Nếu receiver gửi window size 0, TCP có thể đã ACK đủ dữ liệu đang chứa trong receive buffer trong khi ứng dụng **không tiêu thụ kịp**. Để phân biệt, xem `tcp.analysis.zero_window`, receiver buffer, app/DB logs và thời điểm handler response.

## 9. Đọc dấu thời gian: Absolute, Relative và Delta

Wireshark có các cách hiển thị thời gian. Trong menu **View → Time Display Format** (tên/nhóm lệnh có thể thay theo phiên bản), người phân tích thường chọn:

| Cách đọc | Ví dụ | Phù hợp khi |
| --- | --- | --- |
| **Date and Time / absolute timestamp** | `2026-12-08 10:00:00.032+07:00` | Ghép với log ứng dụng, gateway, server và thời điểm sự cố |
| **Seconds Since Beginning of Capture** | `0.032000` | Dựng một timeline tính từ frame đầu file |
| **Seconds Since Previous Captured Packet** | `0.000400` | Tìm khoảng trống giữa các packets liên tiếp **trong toàn capture** |
| **Seconds Since Previous Displayed Packet** | `0.032000` | Tìm khoảng trống giữa các packets **sau khi áp display filter** |
| **Seconds Since Reference Packet** | Tùy packet được đặt làm reference | So một handshake/request cụ thể khi capture bắt đầu quá sớm |

Các trường display hữu ích:

~~~text
frame.number
frame.time
frame.time_epoch
frame.time_relative
frame.time_delta
frame.time_delta_displayed
tcp.stream
tcp.len
~~~

Có thể thêm chúng làm **custom columns** bằng thao tác với packet detail/column preferences tùy bản Wireshark. `frame.time_epoch` thường tiện để ghép dữ liệu dưới dạng epoch seconds, nhưng cần biết **độ phân giải và nguồn clock của hệ thống capture**. `frame.time_relative` tính từ mốc capture/reference; nếu đặt time reference tùy chỉnh, phải ghi mốc tham chiếu.

### Vì sao hai kiểu delta khác nhau?

Giả sử file có:

~~~text
Frame #    Time        Flow                       Thông tin
100        1.000000    TCP stream 7               SYN client
101        1.001000    UDP DNS (stream khác)      Query
102        1.010000    TCP stream 9               ACK
103        1.032000    TCP stream 7               SYN,ACK server
~~~

Nếu lọc `tcp.stream == 7`, giữa frame 100 và 103 là **32 ms**. Nhưng `frame.time_delta` của frame 103 được tính theo packet **trước trong capture**, tức frame 102 (22 ms), còn `frame.time_delta_displayed` theo packet **trước còn hiển thị** là frame 100 (32 ms). Khi xác định độ trễ handshake của một flow, đừng lấy nhầm delta toàn capture có chứa các luồng khác.

Tương tự, hai packets liên tiếp theo số frame không nhất thiết liên tiếp trong **một request ứng dụng**. Phải xác định stream, direction, payload boundaries và frame do ứng dụng thực sự liên quan.

### Đồng hồ capture không phải đồng hồ chuẩn tuyệt đối

Frame timestamp có thể được gắn ở kernel/driver/hardware hoặc bởi hệ thống capture. Nó chịu tác động của:

- Độ chính xác và độ phân giải clock; NTP/PTP/clock drift; timezone và timestamp export.
- SPAN/mirror port hoặc thiết bị probe có thể bị **queue hoặc drop**, tạo chênh lệch thời điểm packet tới điểm bắt.
- Multi-interface capture có thể có nguồn timestamp khác nhau; một số hệ thống xử lý packet theo batch, làm các timestamp sát nhau hoặc hơi lệch.
- TLS, HTTP/2, buffering và ứng dụng có thể xử lý dữ liệu sau khi packet đã tới TCP stack.

**Trừ timestamp của hai packet trên cùng máy capture** thường hữu ích hơn trừ timestamp giữa server và client có đồng hồ chưa đồng bộ. Khi so nhiều pcap, dùng flow-identifying bytes, TCP seq/ACK, ICMP quoted packet, request ID hoặc một packet chung làm mốc rồi ước lượng sai lệch clock trước khi kết luận latency một chiều.

## 10. Ví dụ hoàn chỉnh: dựng timeline của một TCP stream

Giả định Wireshark đã lọc đúng `tcp.stream == 7`, điểm capture đặt gần **client** và pcap không bị mất gói liên quan. Relative TCP sequence numbers được bật.

| No. | Time từ SYN (s) | Hướng | TCP Flags | Seq | Ack | TCP Len | Diễn giải |
| ---: | ---: | --- | --- | ---: | ---: | ---: | --- |
| 120 | **0.0000** | Client → Server | `SYN` | 0 | — | 0 | Client mở TCP |
| 121 | **0.0320** | Server → Client | `SYN, ACK` | 0 | 1 | 0 | Server phản hồi mở kết nối |
| 122 | **0.0325** | Client → Server | `ACK` | 1 | 1 | 0 | TCP three-way handshake hoàn tất ở client |
| 123 | **0.0350** | Client → Server | `PSH, ACK` | 1 | 1 | 148 | Client gửi 148 byte TCP data |
| 124 | **0.0680** | Server → Client | `ACK` | 1 | 149 | 0 | Server TCP ACK 148 byte |
| 125 | **2.8680** | Server → Client | `PSH, ACK` | 1 | 149 | 512 | 512 byte data đầu quan sát từ phía server |
| 126 | **2.9000** | Client → Server | `ACK` | 149 | 513 | 0 | Client ACK data từ server |
| 127 | **2.9100** | Server → Client | `FIN, ACK` | 513 | 149 | 0 | Server kết thúc chiều gửi |
| 128 | **2.9105** | Client → Server | `ACK` | 149 | 514 | 0 | Client ACK FIN của server |
| 129 | **2.9120** | Client → Server | `FIN, ACK` | 149 | 514 | 0 | Client kết thúc chiều gửi |
| 130 | **2.9440** | Server → Client | `ACK` | 514 | 150 | 0 | Server ACK FIN của client |

<text color="secondary" size="xs">Bảng là ví dụ mô phỏng để luyện tính thời gian và sequence. Cờ PSH, độ dài TCP data và thứ tự đóng thực tế phụ thuộc ứng dụng/OS; không coi các giá trị là mẫu bắt buộc của HTTP/TLS.</text>

### 10.1. Tính thời gian bắt tay và phản hồi

- **SYN → SYN-ACK:** `0.0320 − 0.0000 = 32.0 ms`. Đây là thời gian quan sát tại client giữa SYN và SYN-ACK, **xấp xỉ** một vòng trao đổi TCP tới phía server cộng thời gian xử lý; không phải one-way latency.
- **SYN → ACK cuối của handshake:** `0.0325 − 0.0000 = 32.5 ms`. Đây là mốc TCP handshake hoàn tất tại điểm quan sát gần client.
- **Client data bắt đầu → server data đầu:** `2.8680 − 0.0350 = 2.8330 s`. Đây là **khoảng quan sát trên TCP** từ dữ liệu client đến dữ liệu server, **không chứng minh server handler tiêu tốn đúng 2.833 giây**.
- **Server ACK client data → server gửi data:** `2.8680 − 0.0680 = 2.8000 s`. Vì server TCP đã ACK dữ liệu, khoảng này gợi ý kiểm tầng TLS/ứng dụng, proxy, queue hoặc downstream, nhưng phải xác định dữ liệu đó thực chất là gì.
- **Server FIN → client ACK:** `2.9105 − 2.9100 = 0.5 ms` tại điểm capture giả định. FIN là kết thúc chiều gửi, không tự là lỗi.

Nếu payload nằm trong **TLS handshake** hoặc ứng dụng gửi data trước khi handshake bảo mật hoàn tất, đừng gán `frame 123` là «HTTP request» chỉ vì có 148 byte TCP data. Cần thêm TLS record type, ALPN, application log hoặc thông tin đã giải mã hợp lệ.

### 10.2. Vì sao response chậm không nhất thiết do TCP?

Với bảng trên, TCP SYN/SYN-ACK đến nhanh và có ACK của server cho client data. Đó là bằng chứng **tầng TCP vận chuyển một phần dữ liệu đã hoạt động**. Tuy nhiên 2.8 giây có thể đến từ server application, TLS/mTLS handshake, proxy upstream, backend queue hoặc packet bị trì hoãn ở một chặng mà capture gần client chưa nhìn thấy. Phép đo tiếp theo:

1. So log **request arrival/handler start/handler end** tại server/proxy.
2. Capture tại server để biết **data từ client thực sự tới lúc nào** và khi nào server gửi data đầu.
3. Nếu có nhiều TCP connections qua proxy, ghép bằng **request ID** và địa chỉ/port của **từng chặng**, không dùng `tcp.stream == 7` qua mọi pcap.
4. Kiểm capture có bị thiếu một segment hoặc Wireshark decode sai không; nếu TLS được mã hóa, chỉ khẳng định số byte/timing chứ chưa biết HTTP status.

### 10.3. Biểu đồ hữu ích

Khi lọc một TCP stream, có thể dùng **Statistics → I/O Graphs** để thấy traffic burst/gap hoặc **TCP Stream Graphs → Time-Sequence (Stevens)** để theo dõi sequence theo thời gian. RTT graph và throughput graph hỗ trợ tìm biến đổi của transport, nhưng **không thể thay log HTTP/server** khi đánh giá thời gian xử lý nghiệp vụ. Với flow chỉ vài packet, bảng mốc thời gian thường rõ hơn đồ thị.

## 11. Đọc các dấu hiệu TCP bất thường mà không kết luận vội

Wireshark có trường phân tích như:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.analysis.window_full
tcp.analysis.ack_rtt
~~~

Chúng là **phân loại hoặc phép tính của dissector dựa trên packet thấy được**, không phải báo cáo giám định nguyên nhân chắc chắn. Kết quả phụ thuộc capture completeness, thứ tự packet, offload, thiết lập Wireshark và diễn biến thực trên đường.

### 11.1. Retransmission

Giả sử server phát TCP segment `Seq=513 Len=1000`; không thấy ACK tiến lên `1513`; sau một khoảng, server gửi lại segment tương ứng. Wireshark có thể ghi `[TCP Retransmission]`. Các giả thuyết:

- Segment gốc **mất trên đường đi** (congestion/drop/firewall/routing).
- ACK của client **mất trên đường về**, nên server tưởng data chưa nhận.
- Packet gốc hoặc ACK **có đi qua mạng nhưng không được capture** ở điểm đo; pcap bị drop hoặc bắt không đủ.
- Đường có **reordering**, DSACK/SACK/duplicate ACK hoặc logic TCP fast retransmit làm Wireshark phân loại theo heuristic.

**Không ghi «mạng mất 5% gói» chỉ vì 5% dòng trong Wireshark mang nhãn retransmission.** Cần mẫu đủ lớn, thống kê theo chiều, ACK tiến triển, NIC counters và capture hai phía. Một packet retransmission vẫn có thể được receiver chấp nhận và không kéo theo lỗi ứng dụng.

### 11.2. Duplicate ACK

Một TCP ACK liên tiếp giữ nguyên acknowledgment number có thể do receiver tiếp tục chờ một lỗ hổng dữ liệu, nhưng cũng có thể liên quan out-of-order, ACK policy và window/SACK. Đọc cùng **SACK blocks**, sequence của DATA vừa nhận và thời điểm. **Ba duplicate ACK** có thể liên hệ fast retransmit trong các thuật toán TCP truyền thống, nhưng không phải điều kiện cố định cho mọi TCP stack hiện đại.

### 11.3. Out-of-order

Packet sequence xuất hiện không theo thứ tự dự kiến ở điểm capture có thể do **packet reordering thật**, ECMP, parallel processing/offload hoặc **capture artifact**. Muốn kết luận packet mất/cần retransmit, phải so ACK/SACK và quan sát receiver. Có TCP out-of-order không nhất thiết là ứng dụng gặp lỗi.

### 11.4. Zero Window và Window Full

- **Zero Window:** receiver quảng bá cửa sổ nhận bằng 0, thường gợi ý buffer TCP chưa được ứng dụng tiêu thụ hoặc stack/flow-control bị giới hạn. Xem `Recv-Q`, app read rate, log server, và **Zero Window Probe** nếu xuất hiện.
- **Window Full:** Wireshark có thể báo sender đã sử dụng hết không gian cửa sổ receiver đang quảng bá tại thời điểm đó; cần phân biệt **receive flow control** với **congestion control**.
- **TCP congestion window (cwnd)** không được truyền trực tiếp trong mỗi TCP header; `Window Size` trong packet TCP **không** phải giá trị cwnd. Cần sender-side telemetry/kernel metrics để phân tích cwnd thật.

Nếu server trả lời chậm trong khi client đang quảng bá Zero Window, việc server không gửi thêm DATA có thể đến từ **receiver-side backpressure**, không phải router chặn IP. Tương tự, ACK toàn bộ TCP data **không** chứng minh handler đã hoàn thành request.

### 11.5. Các cờ đóng và reset

Một `RST` xuất hiện sau `FIN` có thể là hệ quả lifecycle socket hoặc peer gửi data vào connection đã đóng; RST trước khi có SYN-ACK có thể do listener không tồn tại hoặc thiết bị trung gian reject. Cần kiểm **who sent first**, original tuple, TCP sequence validity, firewall/proxy logs và chính sách RST. Packet RST có source IP server không nhất thiết do server thật phát, vì middlebox có thể gửi reset với source phù hợp flow.

## 12. UDP không có SYN/ACK/FIN: đọc một flow theo cách khác

Với UDP datagram, Wireshark vẫn hiển thị IP nguồn/đích, UDP source/destination ports, Length và Checksum, nhưng **UDP không có TCP flags hay ACK sequence**. Một UDP flow có thể là DNS, QUIC, VoIP hoặc ứng dụng tự định nghĩa.

Ví dụ DNS/UDP:

~~~text
Time 0.000000: 192.0.2.10:55221 -> 198.51.100.53:53 UDP, DNS Query ID=0x1234
Time 0.026000: 198.51.100.53:53 -> 192.0.2.10:55221 UDP, DNS Response ID=0x1234
~~~

Ở đây thời gian `26 ms` là **chênh lệch query–response tại capture point**, bao gồm mạng và thời gian resolver xử lý. Không đọc nó là «RTT thuần của mạng». Muốn xác định đúng DNS transaction, cần **DNS ID, QNAME, QTYPE, response code, client source port**, và lưu ý DNS có thể retry, dùng TCP fallback, qua proxy hoặc được cache.

~~~text
udp
udp.port == 53
dns
dns.id == 0x1234
~~~

Đây là từng display filter độc lập. `udp.stream` có thể giúp chọn UDP conversation trong Wireshark nếu bản sử dụng hỗ trợ, nhưng một UDP conversation có thể chứa **nhiều DNS queries** hoặc nhiều exchange; `dns.id` cũng có thể được tái sử dụng. Không coi `udp.stream` là một DNS request ID.

### QUIC, NAT rebinding và cổng không ổn định

QUIC/HTTP3 chạy trên UDP và có **connection ID** cùng packet number/ACK theo QUIC khi có thể quan sát. Trong một cuộc gọi dài, NAT có thể đổi external port hoặc thiết bị di động đổi mạng, tạo **5-tuple mới** trong khi kết nối QUIC logic vẫn tiếp tục nhờ migration/rebinding nếu endpoint hỗ trợ.

| Quan sát | Cách đọc phù hợp |
| --- | --- |
| UDP/443, không có TCP SYN | Có thể là QUIC hoặc UDP service khác; phải kiểm dissector/protocol |
| External UDP port đổi | Có thể NAT remapping/QUIC migration; không tự là ứng dụng reconnect |
| Không thấy response UDP | Chưa phân biệt server không gửi, firewall drop, NAT state timeout hay capture thiếu |
| Có ICMP Port Unreachable | Dùng ICMP type/code, quoted packet và source router; không mặc nhiên UDP app lỗi |
| QUIC payload không đọc được | Phần lớn QUIC được mã hóa; dùng endpoint telemetry hoặc giải mã có phép nếu cần |

Tìm IPv4 fragmentation nếu nghi UDP message lớn bị chia gói: **fragment không đầu có thể không chứa UDP header/port**. Một capture filter `udp port 443` có thể bỏ sót chúng. Đọc IPv4 ID, MF, Fragment Offset và giao thức IP để ghép mảnh, thay vì chỉ lọc UDP port.

## 13. TLS và HTTP/2: trong một TCP stream có thể có nhiều việc

Khi packet chứa TCP/443, Wireshark có thể nhận diện TLS records, handshake messages, ALPN hoặc HTTP/2 nếu luồng đã được giải mã hợp lệ. Tuy nhiên, **TLS bảo vệ phần lớn dữ liệu ứng dụng**; một capture không có session keys được phép thường chỉ giúp quan sát **packet lengths, timing, TLS visible metadata và TCP transport behavior**.

### Những gì có thể và không thể kết luận từ TLS pcap

| Thấy được | Thường dùng được để kết luận | Không nên suy ra |
| --- | --- | --- |
| TCP three-way handshake đầy đủ | TCP connection đã thiết lập tại điểm quan sát | TLS hoặc HTTP hoàn tất |
| TLS ClientHello (nếu thấy) | Client đã bắt đầu TLS và một số tham số handshake | Server đã nhận request ứng dụng |
| TLS alert trước khi hoàn tất | Có lỗi/chủ động từ chối TLS cần điều tra | Lỗi chắc là CA/SAN nếu chưa có nội dung alert và log |
| TLS application data records | Có dữ liệu TLS được truyền ở một chiều | Đó chắc là HTTP 200 hoặc một business operation |
| TCP retransmission của segment chứa TLS | Một đoạn TCP byte được truyền lại theo quan sát | Payload TLS bị server ứng dụng từ chối |

Trong TLS 1.3, phần certificate của server nằm trong **handshake được mã hóa**; không tự giả định xem được SAN từ một pcap thụ động. SNI thật có thể bị che bởi **ECH** khi được hỗ trợ. Để xác minh hostname/TLS identity, kết hợp **client TLS logs, endpoint inspection hoặc công cụ như `openssl s_client`** trong phạm vi được phép.

### HTTP/2 multiplexing

Một HTTP/2 TCP connection có thể chở nhiều `http2.streamid` đồng thời, mỗi stream thuộc một HTTP request hoặc gRPC call theo semantics. Do đó:

~~~text
tcp.stream == 7
http2.streamid == 1
http2.streamid == 3
http2.streamid == 5
~~~

Ba HTTP/2 stream IDs ví dụ có thể cùng đi trên **TCP stream 7**. Không thể dùng khoảng thời gian từ TCP SYN đến FIN để biểu diễn latency của riêng một RPC nếu connection còn phục vụ nhiều RPC khác. Khi có dữ liệu HTTP/2 đã giải mã theo quyền, dùng stream ID, `:path`, `:authority`, `RST_STREAM`, `GOAWAY`, `grpc-status` trailers và request ID; nếu TLS vẫn mã hóa, cần client/proxy/server logs để ghép.

**HTTP/2 `RST_STREAM` khác TCP `RST`.** Một stream HTTP/2 reset không nhất thiết đóng TCP connection đang phục vụ các stream khác. Với HTTP/3 qua QUIC, còn một lớp stream/connection khác nữa; không áp filter TCP hoặc HTTP/2 cho UDP/443.

## 14. So hai điểm capture để phân biệt mạng với ứng dụng

Một capture gần client có thể cho thấy client gửi DATA lúc T=0 và chỉ nhận phản hồi lúc T=2.8s. Để kết luận chậm thuộc mạng hay server, cần thêm capture ở server hoặc proxy:

~~~mermaid
sequenceDiagram
    participant C as Client capture
    participant P as Gateway/proxy
    participant S as Server capture
    C->>P: TCP data (seq/len xác định)
    P->>S: Data qua đường phù hợp
    Note over S: Ghi lúc nhận; so app log/handler
    S-->>P: TCP data response
    P-->>C: Response qua return path
    Note over C,S: Timestamp máy khác phải hiệu chỉnh clock skew
~~~

| Quan sát hai điểm | Giả thuyết ưu tiên | Bằng chứng cần thêm |
| --- | --- | --- |
| Client gửi gói, server không thấy | Mất/drop/route/NAT/ACL hoặc điểm capture sai | Gateway ingress/egress, firewall counters, capture drops |
| Server thấy request sớm, phản hồi muộn | Server/proxy/backend queue, app/dependency xử lý lâu | Handler start/end, DB logs, TLS/gRPC tracing |
| Server gửi phản hồi sớm, client nhận muộn | Đường về, queue/packet loss, proxy buffering | Capture ở từng hop, ACK, queue, NAT state |
| Server đã gửi TCP ACK nhưng chưa trả data | Receiver TCP đã ACK byte, tầng trên có thể chưa xử lý | App logs, TLS progress, zero window, upstream |
| Hai pcap có chênh lệch thời gian lớn nhưng cùng packet | Có thể clock offset giữa máy capture | Đồng bộ NTP/PTP hoặc tính offset theo packet chung |

**Không tính one-way latency bằng cách trừ timestamp từ hai host không đồng bộ.** Ví dụ client clock nhanh hơn server 500 ms thì «server nhận trước client gửi» là ảo giác. Có thể hiệu chỉnh sơ bộ offset qua một số packets chung và mốc TCP sequence, nhưng để kết luận độ trễ chính xác cần nguồn đồng hồ đủ tin cậy và vị trí timestamp rõ ràng.

### So khớp khi NAT hoặc proxy đổi tuple

Ở NAT, IP/port thay đổi nhưng TCP sequence thường liên hệ được nếu gateway chỉ dịch địa chỉ/cổng và không làm proxy TCP; log session translation giúp định danh. Ở L7 reverse proxy, upstream connection có sequence/port mới; cần trace ID, log gateway request start/upstream connect/read và application ID. Với TLS offload, client-side TCP stream mã hóa và backend HTTP plaintext là **hai phiên giao thức khác nhau**; chỉ so timestamp byte lengths có thể không đủ.

## 15. Tám tình huống chẩn đoán có lời giải

### Ca A — Cùng một server: chọn nhầm TCP stream

**Bối cảnh giả định:** người dùng nói request tới `api.example.test` bắt đầu lúc 10:05:00 bị chậm. Pcap có 12 kết nối từ client `192.0.2.10` tới server `198.51.100.20:443` trong một phút. Một kỹ sư lọc `tcp.port == 443` và chọn stream có retransmission lớn nhất.

**Vì sao chưa đủ:** cổng 443 và server IP không định danh một **request**. Có thể đó là kết nối khác của trình duyệt hoặc tác vụ nền. Phép đo cần đối chiếu **thời điểm request, client source port, `tcp.stream`, DNS/SNI nếu thấy, HTTP/2 stream/request ID hoặc log ứng dụng**. Sau đó mới kiểm retransmission thuộc đúng lần lỗi.

**Kết luận đúng:** chưa chứng minh retransmission giải thích request chậm. **Chọn sai flow có thể dẫn tới sửa sai thành phần**.

### Ca B — SYN retransmission và không thấy SYN-ACK

**Bối cảnh:** trong đúng `tcp.stream == 4`, client gửi SYN lúc 0s, 1s và 3s; không thấy SYN-ACK hay RST. Phần còn lại của mạng vẫn chạy.

**Các khả năng:** SYN không rời client, SYN bị firewall/drop giữa đường, server không nghe port, SYN-ACK mất chiều về, hoặc điểm capture không thấy phản hồi.

**Điểm đo tiếp:** capture ở client NIC, gateway ingress/egress và server ingress; đối chiếu đúng source port và sequence SYN, firewall session/drop log, route chiều về. Nếu server chưa nhận SYN thì chưa có căn cứ điều tra TLS/HTTP body.

**Lưu ý:** «không thấy SYN-ACK» là quan sát ở **điểm bắt gói**, không đồng nghĩa server chắc chắn không gửi SYN-ACK.

### Ca C — RST đến sau khi client gửi request

**Bối cảnh:** TCP handshake hoàn chỉnh; client gửi 256 byte, server-side IP trả `RST, ACK` trong 2 ms. Ứng dụng báo `connection reset by peer`.

**Diễn giải:** quan sát cho thấy connection bị reset sau khi gửi data. Chưa đủ để phân biệt application server abort, reverse proxy không chấp nhận protocol, firewall inject reset hoặc một phiên TCP không còn tồn tại ở endpoint. Xem **sequence hợp lệ, TTL/hop của reset, capture hai phía, app/server logs và policy timeout**.

**Không được kết luận:** «IP source trùng server ⇒ chắc server app gửi RST». Middlebox có thể tạo RST với source IP phù hợp tuple.

### Ca D — Handshake 30 ms, phản hồi đầu sau 2,8 giây

**Bối cảnh:** TCP SYN/SYN-ACK cách 30 ms; client gửi TLS data và server TCP ACK trong 35 ms; DATA phía server đến sau 2,8 giây, không thấy TCP retransmission rõ.

**Diễn giải:** TCP thiết lập được và server TCP đã xác nhận byte. Chưa biết handler mất 2,8 giây hay server/proxy đang chờ TLS/client authentication, upstream, DB. Cần log TLS/HTTP hoặc capture ở upstream endpoint. **Không dùng RTT 30 ms để khẳng định server response 2,8 giây là do mạng**.

### Ca E — Hai capture khác IP/port vì NAT

**Bối cảnh:** LAN capture ghi `192.0.2.10:53142 → 198.51.100.20:443`; WAN capture ghi `203.0.113.5:41234 → 198.51.100.20:443`, thời điểm và TCP data/sequence phù hợp.

**Diễn giải:** có dấu hiệu SNAT; hai gói có thể thuộc cùng một kết nối logic. Phải đối chiếu **NAT translation log, timestamps và seq/ack**, không chỉ ghép vì cùng server và gần cùng giờ. Nếu WAN không có phản hồi, kiểm chiều return và reverse NAT. Nếu upstream là reverse proxy TCP termination, chiến lược ghép khác vì sequence mới.

### Ca F — TLS timeout với packet lớn nhưng SYN bình thường

**Bối cảnh:** TCP SYN/SYN-ACK/ACK đầy đủ. Một số packet lớn mang DF=1 bị retransmit liên tục khi đi vào VPN; ping nhỏ tốt. Tại tunnel gateway có ICMP `Fragmentation Needed` hoặc IPv6 `Packet Too Big` tương ứng.

**Diễn giải:** cần kiểm **Path MTU, tunnel overhead, ICMP return path và packet sizes trên wire**. Không suy từ TCP handshake tốt rằng mọi packet lớn đều đi được. Nhưng riêng nhãn `TCP Retransmission` **chưa chứng minh** MTU; nó cũng có thể do loss/congestion, receiver issues hoặc capture artifact.

### Ca G — gRPC báo DEADLINE_EXCEEDED trên HTTP/2

**Bối cảnh:** một TCP stream có 8 HTTP/2 streams đồng thời. Client log RPC `GetOrder` hết deadline, trong khi TCP không có RST và vẫn chuyển DATA của nhiều RPC khác.

**Diễn giải:** TCP connection **không nhất thiết chết** vì một RPC hết deadline. Đọc `http2.streamid` của RPC (khi có dữ liệu giải mã hợp lệ), `grpc-status`, `RST_STREAM` và log client/proxy/server. `tcp.stream` chỉ nhóm connection; HTTP/2 stream mới là đơn vị cần ghép với RPC. Nếu dữ liệu TLS bị mã hóa, không thể dùng pcap raw để khẳng định status của một RPC cụ thể.

### Ca H — UDP source port đổi nhưng QUIC vẫn tiếp tục

**Bối cảnh:** client dùng HTTP/3. Pcap đầu thấy UDP `192.0.2.10:54400 → 198.51.100.20:443`; sau VPN/NAT rebinding, external tuple đổi. Ứng dụng vẫn nhận response.

**Diễn giải:** UDP 5-tuple thay đổi **không nhất thiết có kết nối ứng dụng mới**; QUIC có connection ID và path migration theo triển khai. Cần endpoint QUIC logs/connection ID và capture ở đúng phía NAT. Không tìm TCP SYN/FIN để diễn giải UDP flow.

## 16. Quy trình quyết định trong một ca Wireshark

~~~mermaid
flowchart TD
    A["Ghi triệu chứng, thời điểm, endpoint và protocol"] --> B["Xác định điểm capture, filter, drop/snaplen"]
    B --> C["Lọc hai host rồi chọn đúng conversation/stream"]
    C --> D["Đọc IP/port và chiều qua từng chặng"]
    D --> E{"Có TCP SYN/SYN-ACK/ACK đủ trong capture?"}
    E -- "Không" --> F["Capture bắt đầu giữa phiên?\nSYN hoặc phản hồi mất đường?\nĐọc firewall/route"]
    E -- "Có" --> G["Dựng timeline của data, ACK, FIN/RST"]
    G --> H{"Có TCP retransmit, zero-window, reset hoặc gap?"}
    H -- "Có" --> I["So seq/ACK, chiều, hai điểm đo,\ncapture artifact"]
    H -- "Không" --> J["Kiểm TLS/HTTP/app timings\nkhông tự kết luận mạng tốt tuyệt đối"]
    F --> K["Phép thử/capture bổ sung có phạm vi"]
    I --> K
    J --> K
    K --> L["Ghi bằng chứng, độ chắc chắn, điểm lỗi\nvà kiểm chứng sau xử lý"]
~~~

Các bước áp dụng:

1. **Chốt triệu chứng và mốc thời gian:** request/transaction ID nếu có, hostname, địa chỉ client, remote endpoint, protocol và thời gian sự cố.
2. **Kiểm nguồn dữ liệu:** chụp ở client, server, switch SPAN, proxy hay firewall? Capture có bắt đủ từ SYN không, có lost packets/truncated bytes/offload không?
3. **Lọc hai phía IP**, sau đó chọn đúng source/dest ports, TCP stream hoặc UDP conversation. Nếu có NAT/proxy, ghi **tuple của từng chặng**.
4. **Đọc flags cùng chiều:** SYN từ ai, SYN-ACK có về, ACK tiến thế nào, FIN/RST đầu tiên do hướng nào phát?
5. **Dựng timeline:** frame number, absolute time, relative time, interval từ SYN tới SYN-ACK, thời gian từ data cuối của request tới data đầu của response (với giới hạn TLS).
6. **Kiểm phân tích TCP:** retransmission, duplicate ACK, out-of-order, zero-window, stream/connection reset; luôn đối chiếu ACK và capture completeness.
7. **Đọc tầng cao hơn khi có thể:** DNS transaction, TLS handshake, HTTP/2 stream, gRPC trailers, application logs; không suy payload khi TLS vẫn mã hóa.
8. **Tìm hop đầu tiên không phù hợp:** so capture ingress/egress, NAT mapping, route/firewall logs và server request time. Chỉ so timestamp khác máy khi biết clock skew.
9. **Đề xuất phép đo hoặc khắc phục đúng nguyên nhân:** đo một biến mỗi lần, có quyền/phê duyệt; không tắt firewall hoặc TLS verification vì Wireshark thấy lỗi.
10. **Báo cáo kết quả kiểm chứng:** TCP/TLS/HTTP/gRPC đạt điều kiện nào, latency và tỷ lệ errors thay đổi thế nào, còn caveat nào.

### Phân loại nhanh theo chuỗi packet

| Chuỗi quan sát | Ưu tiên kiểm | Không nên kết luận |
| --- | --- | --- |
| SYN, SYN, SYN; không SYN-ACK | Route/ACL/SYN-ACK return path/listener | «TLS hỏng» |
| SYN, SYN-ACK, ACK; sau đó RST | App/proxy/LB/reset reason và seq validity | «Server chắc hết tài nguyên» |
| Handshake nhanh, ACK data, response chậm | TLS, proxy, queue, handler, downstream | «RTT 30 ms ⇒ server chậm chắc chắn» |
| DATA retransmit nhiều, ACK không tăng | Packet/ACK loss, congestion, PMTU, capture gaps | «Wireshark ghi retransmission ⇒ firewall drop» |
| ACK vẫn tiến, receiver quảng bá zero-window | Receiver flow control/app read rate | «Băng thông WAN luôn thiếu» |
| TCP ổn, một HTTP/2 stream lỗi | HTTP/2 stream/gRPC/app | «TCP connection chết» |
| UDP request không có reply | App/resolver, NAT state, ACL, route | «UDP packet bị firewall drop» |

## 17. Bài tập tự đánh giá và đáp án

| Câu hỏi/quan sát | Trả lời có căn cứ |
| --- | --- |
| `tcp.port == 443` trong display filter có chọn đúng một request? | **Không**. Có thể chứa nhiều connections, HTTP/2 streams và ứng dụng. |
| Muốn lọc một conversation TCP Wireshark đánh số 7? | Dùng `tcp.stream == 7` trong **capture đang mở**, sau khi kiểm nó đúng connection. |
| `tcp.stream == 7` có dùng trực tiếp làm capture filter BPF không? | **Không**. BPF thường lọc theo host/port/protocol, không có chỉ số stream dissector. |
| Client `192.0.2.10:53142` gửi tới `198.51.100.20:443`, chiều về có source port gì? | **443**, destination port **53142**, nếu không có chặng proxy/translation làm biến đổi view. |
| Một TCP packet có `ACK=1, Len=0` chứng minh app đã xử lý request? | **Không**; ACK TCP xác nhận byte TCP theo sequence state. |
| SYN `Seq=0`, SYN-ACK `Ack=1`, TCP payload vẫn Len=0: tại sao ACK tăng? | **SYN tiêu thụ một số sequence**. |
| Client DATA `Seq=1 Len=148`, server ACK dự kiến là gì? | **Ack=149** nếu receiver đã nhận liên tục 148 byte. |
| Server DATA `Seq=1 Len=512`, client ACK bao nhiêu? | **Ack=513** theo relative sequence. |
| FIN `Seq=513` được ACK bằng giá trị nào? | **514**, vì FIN cũng tiêu thụ một số sequence. |
| `[PSH, ACK] Len=512` có phải một HTTP response hoàn chỉnh? | **Không**; TCP segment không bảo đảm trùng application message/TLS record. |
| SYN lúc 0 ms, SYN-ACK lúc 32 ms gần client: có thể gọi 32 ms là network one-way latency? | **Không**; đó là thời gian quan sát của lượt SYN→SYN-ACK. |
| `frame.time_delta` sau khi display filter còn đúng khoảng cách tới packet trước trong cùng flow không? | **Chưa chắc**; xem `frame.time_delta_displayed` hoặc trừ mốc có chủ đích. |
| `tcp.analysis.retransmission` chứng minh packet đã mất trên WAN? | **Không**; còn ACK loss, reordering, capture gap và heuristic. |
| `tcp.analysis.zero_window` thường gợi ý gì? | Receiver flow control/buffer, cần kiểm app read và receiver metrics. |
| Cùng IP ID nhưng khác source/dest IP có phải cùng IPv4 datagram? | **Không**; cần tuple, protocol, timestamp và fragment context. |
| TCP RST có source IP server có chắc server thật phát? | **Không**; proxy/middlebox có thể tạo reset phù hợp tuple. |
| Source port ngoài NAT thay đổi, có thể ghép hai pcap chỉ bằng 5-tuple không? | **Không**; cần NAT translation log và dấu vết tương quan. |
| UDP/443 không có SYN, có phải capture hỏng không? | **Không**; UDP không có TCP flags, có thể là QUIC/HTTP3. |
| HTTP/2 stream ID=5 có đồng nghĩa TCP stream=5? | **Không**; hai hệ đánh số khác nhau. |
| Capture TLS 1.3 không thấy HTTP status, được kết luận server không trả HTTP? | **Không**; application data được mã hóa, phải dùng telemetry hợp lệ. |

### Bài tập A — Tính timeline

**Đề:** TCP SYN ở `frame.time_relative = 1.000s`; SYN-ACK ở `1.045s`; ACK ở `1.046s`; request-side TCP DATA đầu ở `1.060s`; response-side TCP DATA đầu ở `2.400s`. Tính mốc kết nối và khoảng trống data quan sát.

**Đáp án:** SYN→SYN-ACK = `45 ms`; SYN→ACK = `46 ms`; client data→server data đầu = `2.400 − 1.060 = 1.340s`. Đó là **khoảng quan sát tại capture**, không chứng minh handler mất đúng 1.340 giây. Cần TLS/application logs và điểm đo server để phân tách.

### Bài tập B — Đọc cờ đóng

**Đề:** Client gửi `FIN, ACK Seq=901`; server trả `ACK=902` nhưng sau đó server còn gửi 200 byte data theo chiều về trước khi phát FIN của nó. Có mâu thuẫn TCP không?

**Đáp án:** không nhất thiết. FIN đóng **chiều gửi** của client, server có thể còn gửi dữ liệu theo chiều server→client. TCP hỗ trợ half-close; cần kiểm server sequence/ACK độc lập và log ứng dụng.

### Bài tập C — Xác minh retransmission

**Đề:** Client pcap ghi `[TCP Retransmission]` ở Seq=1501 Len=1200. Server pcap thấy segment gốc tới và đã phát ACK nhưng client không thấy ACK trong bản capture. Có thể kết luận client→server bị mất packet gốc không?

**Đáp án:** **Không**; bản server đã nhận segment gốc. Cần kiểm ACK server→client qua gateway, khả năng capture mất ACK, clock skew và ACK được gửi theo route nào. Có thể là **ACK loss ở chiều về**, không phải mất DATA chiều đi.

### Bài tập D — Lọc stream thật

**Đề:** Hai kết nối tới cùng IPv4 server port 443: source ports 53142 và 53143. Browser log request chậm mở lúc 10:05:00.100. Pcap có stream 4 (port 53142, mở 10:03) và stream 5 (port 53143, mở 10:05). Có thể chỉ dùng giờ mở để khẳng định stream 5 là request lỗi?

**Đáp án:** **Chưa chắc**. Stream 4 có thể được tái sử dụng (keep-alive), stream 5 có thể là request khác. Cần browser/SDK connection logs, HTTP/2 stream ID, request ID, remote address và packet/activity timeline của cả hai.

### Bài tập E — NAT và đồng hồ

**Đề:** LAN pcap gần client có packet `192.0.2.10:53142 → 198.51.100.20:443` lúc 10:00:00.100; WAN pcap ghi `203.0.113.5:41234 → 198.51.100.20:443` lúc 10:00:00.050. Có phải packet WAN «đi ngược thời gian» 50 ms?

**Đáp án:** không thể kết luận. Hai máy capture có thể **lệch đồng hồ 50 ms hoặc hơn**; cần NAT mapping và seq/ack để ghép flow, hiệu chỉnh clock offset rồi mới tính one-way delay. Packet WAN timestamp sớm hơn không tự chứng minh hệ thống ghi sai hay bị tấn công.

## 18. Mẫu biên bản một luồng Wireshark

~~~text
Sự cố/triệu chứng và thời gian (kèm múi giờ):
Máy/điểm capture, interface, TCP/UDP, OS và Wireshark version:
Capture duration, capture filter, snaplen, drop counters, offload:
Hostname/request ID nếu có (không đưa credential bí mật):
Client IP:port và server IP:port ở điểm capture:
TCP/UDP, IPv4/IPv6; NAT/proxy/tunnel có liên quan không:
Wireshark tcp.stream/udp.stream trong chính pcap này:
Từ packet số ... đến số ..., timestamp tuyệt đối:
SYN và SYN-ACK timestamp, thời gian bắt tay:
Frame đầu có TCP data, seq/ack/len, chiều gửi:
Frame data/ACK/FIN/RST cuối quan trọng, timestamp:
TCP retransmission/duplicate ACK/zero-window có bằng chứng gì:
Điểm capture khác: packet có đi qua từng hop không:
TLS/HTTP2/gRPC có được giải mã/quan sát hợp lệ không:
Server/proxy logs, request ID, clock offset:
Sự kiện đã quan sát chắc chắn:
Giả thuyết còn mở (với mức độ tin cậy):
Phép thử kế tiếp, điều kiện an toàn/phê duyệt:
Khắc phục đã thực hiện (nếu có), rollback và kết quả sau sửa:
~~~

## 19. Điều cần ghi nhớ

Để đọc Wireshark đúng, hãy bắt đầu bằng **một flow có nguồn gốc rõ ràng**, không phải một filter theo cổng hoặc một nhãn cảnh báo. Lấy **IP nguồn/đích, cổng hai chiều, protocol và thời gian**, tìm TCP conversation phù hợp rồi đọc **SYN/SYN-ACK/ACK, DATA, seq/ack, FIN/RST** theo đúng thứ tự. `tcp.stream` chỉ là nhãn cục bộ trong pcap, không đồng nghĩa HTTP request; `PSH` và `ACK` không xác nhận nội dung ứng dụng đã thành công.

**Timestamp là thời gian quan sát tại điểm bắt gói.** Phân biệt absolute, relative, delta toàn capture và delta theo packet đang hiển thị; không so trực tiếp thời gian giữa hai máy chưa đồng bộ. Nhãn `TCP Retransmission`, `Out-of-Order` hoặc `Zero Window` là **dữ kiện để đặt giả thuyết**, không thay thế đối chiếu sequence/ACK, capture hai phía và log ứng dụng.

Một kết luận có chất lượng cần thể hiện rõ **địa chỉ/cổng/chiều → flags/seq/ACK → timeline → điểm mất hoặc chậm đầu tiên → dữ kiện phản chứng → phép đo tiếp theo**. Với NAT, proxy, TLS, HTTP/2 hoặc QUIC, phải biết dữ liệu được dịch/đóng gói/mã hóa ra sao trước khi quy lỗi. **Khoanh vùng bằng packet và log trước khi đổi route, firewall, timeout hay cấu hình dịch vụ theo phỏng đoán.**
