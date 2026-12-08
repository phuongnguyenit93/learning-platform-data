# Theo dõi luồng TCP và ghép yêu cầu với phản hồi

Một người dùng phản ánh: “API thỉnh thoảng treo, nhưng Wireshark vẫn thấy server ACK”. Khi mở một tệp pcap, kỹ sư tìm thấy hàng trăm packet giữa client và TCP/443, nhiều kết nối cùng địa chỉ IP, một số retransmission và nhiều ứng dụng chia sẻ chung đường mạng. Nếu chỉ nhìn **ACK**, đếm packet hoặc chọn đại dòng **HTTP 200**, rất dễ kết luận sai request nào được xử lý, response nào thuộc request nào, hoặc vì sao client phải đợi.

Bài thuộc chương **Phân tích Wireshark**, mô-đun **NETWORK_TROUBLESHOOTING**: rèn quy trình chẩn đoán theo triệu chứng và phạm vi, kết hợp DNS, IP, routing, TCP, TLS, HTTP, packet capture và log để khoanh vùng nguyên nhân **bằng bằng chứng thay vì đổi cấu hình theo phỏng đoán**. Nội dung tập trung vào một kỹ năng: **tìm đúng TCP connection, theo dõi byte stream hai chiều và ghép yêu cầu với phản hồi ở đúng tầng giao thức**.

> **Giới hạn thực hành:** các địa chỉ `192.0.2.10`, `198.51.100.20`, `203.0.113.10` thuộc các dải TEST-NET dành cho tài liệu, không phải endpoint Internet để gửi thử. Ví dụ payload/sequence và thời gian bên dưới đều giả định; không phải trace thực. Chỉ bắt gói, mở log hoặc sử dụng TLS key logs trên môi trường được cho phép. Pcap có thể chứa IP, token, cookie, PII và dữ liệu nghiệp vụ; lưu trữ, ẩn danh và chia sẻ theo chính sách.

## 1. Kết quả cần đạt

Sau bài này bạn có thể:

1. Phân biệt **packet**, **TCP segment**, **TCP byte stream**, **TCP connection** và **HTTP request/response**; hiểu không có quan hệ 1:1 giữa chúng.
2. Dùng đúng **5-tuple**, thời gian, SYN/FIN/RST và bảng **Statistics → Conversations** để chọn kết nối cần điều tra thay vì nhầm các socket cùng server/port.
3. Sử dụng **Follow → TCP Stream** và `tcp.stream` để giới hạn một kết nối, xem hai chiều, TCP reassembly và nhận diện dữ liệu ứng dụng.
4. Đọc **Sequence Number, Acknowledgment Number, TCP payload length, flags** và tính byte đã được ACK để xác định packet, chiều đi và chiều về.
5. Ghép **HTTP/1.1 requests ↔ responses** trên một TCP connection khi payload quan sát được; phân biệt body dài, chunked encoding, keep-alive và pipelining.
6. Không áp cách ghép theo thứ tự response cho **HTTP/2 multiplexing**; dùng **HTTP/2 stream ID** và request ID/gRPC status khi được phép đọc protocol.
7. Giải thích vì sao TLS mã hóa cản xem HTTP, TCP ACK không phải phản hồi nghiệp vụ, và QUIC/HTTP/3 không phải luồng TCP.
8. Đọc retransmission, out-of-order, duplicate ACK, SACK, receive window, zero window, FIN/RST và phân biệt dấu hiệu mạng với giới hạn capture.
9. Ghép nhiều capture trước/sau NAT, proxy hoặc load balancer bằng tuple, SEQ/ACK, timestamp, request ID và log đúng chặng.
10. Lập timeline request–response có ranh giới bằng chứng, phân biệt client send delay, network RTT, server think time, proxy wait và thời gian chuyển payload.

## 2. Mô hình phân lớp: “luồng” không phải “yêu cầu”

| Khái niệm | Đơn vị và định danh | Điều nó **không tự chứng minh** |
| --- | --- | --- |
| Ethernet/IP packet | Một gói được bắt ở một interface/time | Chưa biết thuộc giao dịch ứng dụng nào |
| TCP segment | Header TCP + 0 hoặc nhiều byte dữ liệu | Một segment không đồng nghĩa một HTTP request |
| TCP connection | Hai endpoints IP:port, protocol TCP cùng vòng đời/state | Một connection có thể mang nhiều requests hoặc streams |
| TCP byte stream | Dãy byte có thứ tự theo từng hướng | Không có ranh giới message ứng dụng vốn có |
| TLS session/record | Luồng bytes được TLS bảo vệ (có thể có nhiều TLS records) | Không đọc HTTP chỉ từ TCP stream khi chưa giải mã |
| HTTP/1.1 request/response | Message theo start line, headers, framing/body | Một message có thể nằm trên nhiều TCP segments |
| HTTP/2 stream | `stream ID` trong một HTTP/2 connection | TCP segment có thể chứa frames của nhiều streams |
| gRPC RPC | Method + messages + status/trailers trên HTTP/2 | HTTP status 200 không đồng nghĩa RPC thành công |
| Request ID/trace span | Định danh logic giữa nhiều chặng proxy | Không phải TCP stream ID, có thể bị đổi/sampling |

### 2.1. Ví dụ một TCP connection mang ba requests

```mermaid
flowchart LR
    A["TCP connection<br/>C:51520 ↔ S:8080"] --> B["TCP byte stream"]
    B --> R1["HTTP request #1 → response #1"]
    B --> R2["HTTP request #2 → response #2"]
    B --> R3["HTTP request #3 → response #3"]
```

Với HTTP/1.1 keep-alive, ba request có thể lần lượt dùng **cùng socket**. Với HTTP/2, nhiều streams đồng thời cùng dùng socket nhưng không phải mọi frame có thứ tự request/response tuần tự trên wire. Cùng một host/port cũng có thể có **nhiều TCP connections** khác nhau, mỗi kết nối có port nguồn và TCP sequence space riêng.

### 2.2. Phân biệt ba dạng “ACK”

- **TCP ACK:** xác nhận đã nhận **byte TCP** đến một vị trí trong stream; không chứng minh server đã parse HTTP, gọi database, gửi response hay ghi durable storage.
- **HTTP status:** thành phần HTTP đã phát response headers/status, có thể là cache, WAF, proxy hoặc application; chưa chắc backend cuối xử lý.
- **Application/business acknowledgment:** nghiệp vụ xác nhận trạng thái theo logic của chính nó, ví dụ giao dịch ghi DB đã commit; không thể suy từ TCP ACK hoặc HTTP 200 nếu hợp đồng API khác.

**Thông điệp cốt lõi:** “server ACK byte của request” và “server trả HTTP response tương ứng” là **hai sự kiện khác nhau**, có thể cách nhau hàng giây hoặc không bao giờ xảy ra trước timeout.

## 3. 5-tuple xác định hướng trao đổi

Giả sử client `C = 192.0.2.10:51520` gọi server `S = 198.51.100.20:8080` bằng HTTP/1.1 trên TCP:

```text
Original direction (client -> server):
  (192.0.2.10, 51520, 198.51.100.20, 8080, TCP)

Reply direction (server -> client):
  (198.51.100.20, 8080, 192.0.2.10, 51520, TCP)
```

| Trường | Client → Server | Server → Client |
| --- | --- | --- |
| IPv4 source | `192.0.2.10` | `198.51.100.20` |
| TCP source port | `51520` | `8080` |
| IPv4 destination | `198.51.100.20` | `192.0.2.10` |
| TCP destination port | `8080` | `51520` |
| TCP protocol | 6 | 6 |
| Sequence space | Client→Server | Server→Client, **độc lập** |

TCP là **full-duplex**: mỗi chiều có sequence numbers riêng. ACK của client thường xác nhận bytes server→client; ACK của server xác nhận bytes client→server. Trong hai hướng, địa chỉ/cổng đảo nhau, nhưng một response không nhất thiết phát ngay sau segment request vừa nhìn thấy.

### 3.1. Cùng IP/port dịch vụ có thể có nhiều kết nối

```text
192.0.2.10:51520 -> 198.51.100.20:8080  TCP connection A
192.0.2.10:51532 -> 198.51.100.20:8080  TCP connection B
192.0.2.10:51601 -> 198.51.100.20:8080  TCP connection C
```

Lọc `ip.addr == 198.51.100.20 && tcp.port == 8080` có thể hiển thị **cả ba**, nên không dùng nó để kết luận response của connection B thuộc request ở connection A. Cần thêm client port, `tcp.stream` và thời gian/socket lifecycle.

### 3.2. Stream index không phải định danh toàn cục

Wireshark gán mỗi TCP connection một chỉ số như `tcp.stream == 7` **trong chính file/bối cảnh giải mã đang mở**. Chỉ số này không nằm trên packet wire và có thể thay đổi khi mở file capture khác, merge files, thay điều kiện giải mã hoặc bắt ở chặng khác. **Không dùng stream index 7 trong pcap client để tìm mặc định stream 7 trong pcap server**. Đối chiếu 5-tuple, TCP SYN, SEQ/ACK, timestamp và NAT translation; với proxy TCP termination, ghép bằng request ID/log.

## 4. Kiểm tra tính đầy đủ của packet capture trước khi phân tích

Một pcap hữu ích cần biết **được bắt ở đâu, khi nào và có đủ hai hướng không**. Thu thập metadata tối thiểu:

```text
Capture point / interface / namespace / SPAN:
Capture window start/end and timezone:
IPv4/IPv6, encapsulation (VLAN/VPN/tunnel):
Source and destination IP:port, protocol:
Filter used at capture time:
Packet/snaplen capture limits, dropped count:
NIC offload (TSO/GSO/GRO/LRO/checksum):
Clock synchronization and offset:
Proxy/NAT/LB layers on this path:
TLS encryption/decryption permission and scope:
```

Nếu capture bắt đầu **giữa một connection đang mở**, Wireshark có thể không thấy SYN/TCP window scaling setup, TLS handshake hoặc HTTP headers. Khi đó `tcp.analysis.lost_segment` hoặc thiếu request trong Follow TCP Stream **có thể là do điểm bắt không đầy đủ**, không chắc dữ liệu bị mất trên mạng.

Nếu chỉ có hướng client→server mà không có ACK/response, **không thể khẳng định** server không phản hồi. Có thể capture filter chỉ chọn outbound, SPAN thiếu chiều ingress, packet theo tuyến bất đối xứng hoặc NAT/proxy dùng interface khác.

### 4.1. Thu packet từ Linux với phạm vi tối thiểu

```bash
# Trên interface và endpoint được phép; IP là ví dụ phải thay
sudo tcpdump -i eth0 -nn -s 0 -w http-tcp.pcap \
  'host 198.51.100.20 and tcp port 8080'

# Nếu HTTPS qua TCP/443, chỉ capture headers encrypted trên wire
sudo tcpdump -i eth0 -nn -s 0 -w https-tcp.pcap \
  'host 198.51.100.20 and tcp port 443'

# Kiểm TCP flags bằng CLI mà không ghi pcap
sudo tcpdump -i eth0 -nn -vv \
  'host 198.51.100.20 and tcp port 8080'
```

Thay `eth0` bằng interface thật; trên máy có nhiều đường/namespace, `-i any` là lựa chọn khác nhưng có thể thay cách ghi link-layer header và thấy trùng/gộp traffic. `-s 0` giữ payload, có thể lộ dữ liệu nhạy cảm nếu plaintext; chỉ dùng khi cần và được phép. Không vô hiệu hóa TLS hay thêm HTTP plaintext vào production chỉ để dễ bắt gói.

### 4.2. Capture filter khác display filter

| Loại | Áp dụng khi nào? | Cú pháp minh họa | Tác động |
| --- | --- | --- | --- |
| **Capture filter BPF** | Trước/khi bắt, trong tcpdump hoặc Wireshark Capture Options | `host 198.51.100.20 and tcp port 8080` | Packet không match **không được ghi**, không khôi phục được sau |
| **Wireshark display filter** | Sau khi capture đã có hoặc khi xem live | `ip.addr == 198.51.100.20 && tcp.port == 8080` | Chỉ ẩn/hiện packet, dữ liệu capture không bị xóa |
| **Conversation filter** | Chọn flow từ packet/conversations | `tcp.stream == 7` | Giới hạn một connection trong file đang xem |
| **HTTP protocol filter** | Sau dissector/reassembly và nếu payload giải mã được | `http.request || http.response` | Chỉ hiện packet chứa các trường HTTP được nhận diện |

Không nhập biểu thức display `tcp.stream == 7` vào tcpdump như BPF; tcpdump không hiểu trường nội bộ của dissector Wireshark. Và nếu capture đã giới hạn chỉ `tcp dst port 8080`, có thể **bỏ toàn bộ chiều server→client** vì chiều reply có **source port 8080**. Bắt cả hai hướng bằng `tcp port 8080` khi mục tiêu là ghép request–response.

## 5. Chuẩn bị một phép đo lặp lại, ít nhiễu

Khi có môi trường lab hoặc endpoint được phép, nên:

1. Chọn **một client, một URL, một TCP endpoint**, tránh load tests và nhiều request song song trong bước đầu.
2. Ghi DNS answer và IP peer thực (có thể là CDN/proxy), source local IP/port và timestamp.
3. Bắt packet trước khi bắt đầu yêu cầu để thấy **TCP three-way handshake**.
4. Thực hiện một hoặc hai GET nhỏ **đọc-only**, ghi response headers/status, tổng thời gian và request ID nếu hệ thống cung cấp.
5. Ngừng bắt sau response/FIN/RST; kiểm dropped packets và giờ đồng bộ với log.
6. Mở pcap, chọn đúng TCP connection, Follow TCP Stream, dựng timeline.
7. Nếu ứng dụng là HTTPS/TLS, chấp nhận hạn chế payload encrypted; dùng client/edge/backend request logs được cấp quyền để ghép message.

### 5.1. Lệnh curl lấy peer/timing

```bash
# Địa chỉ chỉ là hostname minh họa; thay bằng service test được phép
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip}:%{local_port} code=%{http_code} ver=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

Các `time_*` của curl là **mốc tính từ đầu transfer**, không cộng chúng với nhau. Với connection reuse, proxy, redirect hoặc HTTP/2 multiplex, cần ghi kết nối/peer của đúng lần gọi. `http_code=000` thường chỉ chưa có HTTP status, không phải HTTP 500; xem exit code và stderr. `-I` dùng HEAD, có thể khác GET về route/cache/policy.

Nếu người dùng báo lỗi thỉnh thoảng, bắt một khoảng có **cả lượt thành công và lượt thất bại** cùng điều kiện để so. Không kết luận từ một pcap tốt rằng mọi thời điểm đều tốt.

## 6. Thao tác GUI Wireshark từ pcap đến TCP stream

### 6.1. Quy trình từng bước

1. **File → Open** và chọn pcap/pcapng được phép. Đọc metadata capture time, interface và số packets.
2. Xem **Statistics → Conversations → TCP** để tìm các endpoints và byte/packet counts; có thể sort theo port, address, duration, bytes.
3. Chọn packet của một kết nối nghi vấn trong **Packet List**. Kiểm source/destination IP:port, TCP flags, timestamp và protocol.
4. Trong **Packet Details**, mở phần **Transmission Control Protocol**, tìm **Stream index** và các trường SEQ/ACK/TCP Len.
5. Nhấp phải packet → **Follow → TCP Stream** (hoặc menu **Analyze → Follow → TCP Stream** tùy phiên bản).
6. Wireshark mở cửa sổ **Follow TCP Stream** và thường lọc main view theo `tcp.stream == N`. Cửa sổ Follow hiển thị dữ liệu **hai chiều** và có thể tô màu riêng mỗi hướng.
7. Trong Follow, chọn kiểu hiển thị như **ASCII/UTF-8/Raw/Hex Dump** theo định dạng dữ liệu, và chọn hiển thị **Both directions / client→server / server→client** nếu cần.
8. Quay về Packet List, kiểm filter `tcp.stream == N`, đánh dấu **SYN, request fragments, ACK, response fragments, FIN/RST** và đối chiếu HTTP dissector.
9. Ghi frame numbers, timestamps, SEQ/ACK và HTTP request/response fields trước khi kết luận.

**Tên menu và cách tô màu thay đổi giữa các phiên bản Wireshark.** Cửa sổ Follow là cách trình bày byte stream, **không phải log do ứng dụng tạo**; nếu stream bị thiếu segment, reassembly có thể không đầy đủ hoặc chứa khoảng trống.

### 6.2. Ba vùng giao diện cơ bản

| Vùng Wireshark | Nội dung | Khi nào dùng |
| --- | --- | --- |
| **Packet List** | Mỗi frame, Time, Source, Destination, Protocol, Length, Info | Tìm SYN, flags, thứ tự và các packet bất thường |
| **Packet Details** | Protocol tree, TCP seq/ack/len/options, HTTP fields, generated fields | Xác định sự kiện protocol cụ thể |
| **Packet Bytes** | Byte thực có trong packet đã capture | Kiểm header/body/fragment, khi có quyền và payload đọc được |
| **Follow TCP Stream** | Byte stream theo thứ tự, thường tách hai chiều | Xem message ứng dụng có thể được reassemble |

Đừng nhầm **Follow TCP Stream trình bày dữ liệu đã tái lắp** với trình tự packet theo thời gian. Khi xem một chuỗi HTTP request/response dài, cửa sổ Follow có thể ghép payload thành block liên tục dù chúng đến bằng nhiều TCP segments và có retransmissions. Muốn tìm nguyên nhân chậm/mất, quay lại **Packet List + SEQ/ACK/timestamps**.

### 6.3. Tìm connection nhanh từ context menu

Một số bản Wireshark có **Conversation Filter → TCP** khi nhấp phải packet; có thể tạo expression theo cặp endpoints/ports để xem cùng conversation. Tuy nhiên chỉ số `tcp.stream` thường là cách rõ ràng nhất để giới hạn một connection đã được dissector đánh chỉ số. Nếu capture có **port reuse** sau connection đóng, cần kiểm SYN/FIN/RST và thời gian để tránh nhầm cuộc hội thoại mới với cũ; phân tách của Wireshark có thể chịu ảnh hưởng capture thiếu handshake.

## 7. Bộ display filters cơ bản nên thuộc

```text
# Cả TCP connections đến cổng dịch vụ 8080
tcp.port == 8080

# TCP connection đã xác định trong file đang mở
tcp.stream == 7

# Chỉ một chiều của cùng stream (địa chỉ/cổng ví dụ)
tcp.stream == 7 && ip.src == 192.0.2.10
tcp.stream == 7 && ip.src == 198.51.100.20

# Ba bước handshake
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.ack == 1

# TCP payload hoặc đóng/reset
tcp.len > 0
tcp.flags.fin == 1
tcp.flags.reset == 1

# HTTP/1.x nếu dissector nhận diện plaintext hoặc payload đã giải mã
http.request
http.response
http.request.method == "GET"
http.response.code == 200

# TCP retransmission, duplicate ACK và out-of-order heuristic
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
```

Các dòng trên **là các filter riêng biệt**, không dán cả khối cùng lúc. Trong một số trường hợp, `tcp.flags.ack == 1` hiện phần lớn packet data của connection established nên quá rộng. Hãy kết hợp với `tcp.stream`, hướng, `tcp.len` và khoảng thời gian.

### 7.1. Filter logic đúng khi cần kết hợp

```text
# Các packet của stream 7 có HTTP request/response được nhận diện
tcp.stream == 7 && (http.request || http.response)

# Data packets của server trong stream 7
tcp.stream == 7 && ip.src == 198.51.100.20 && tcp.len > 0

# SYN, FIN, RST của riêng stream 7
tcp.stream == 7 && (tcp.flags.syn == 1 || tcp.flags.fin == 1 || tcp.flags.reset == 1)

# Retransmission hoặc out-of-order của stream 7
tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.out_of_order)
```

Nếu traffic TLS còn mã hóa, `http.request` và `http.response` **có thể không match packet nào** dù giao thức ứng dụng thực sự là HTTPS. Nếu protocol dissector không nhận diện cổng không chuẩn, cần kiểm **Analyze → Decode As** phù hợp **chỉ để phân tích**, không tự biến bytes encrypted thành HTTP plaintext.

## 8. Đọc TCP handshake và ranh giới vòng đời

Một kết nối TCP điển hình:

```mermaid
sequenceDiagram
    participant C as Client C:51520
    participant S as Server S:8080
    C->>S: SYN seq=x (SYN consumes one sequence number)
    S-->>C: SYN-ACK seq=y, ack=x+1
    C->>S: ACK seq=x+1, ack=y+1
    C->>S: HTTP request bytes
    S-->>C: TCP ACK for received bytes
    Note over S: Application parses request / computes response
    S-->>C: HTTP response bytes
    C->>S: TCP ACK for received response bytes
```

TCP SYN và FIN mỗi cái tiêu thụ **một sequence number**; ACK-only không tiêu thụ sequence numbers. RST không tiêu thụ số thứ tự như một byte dữ liệu. Khi đã dùng Wireshark **relative sequence numbers**, một SYN thường hiển thị Seq=0, SYN-ACK ACK=1, dữ liệu đầu tiên Seq=1, nhưng đó là cách hiển thị tương đối, không phải giá trị ISN tuyệt đối được đặt bằng 0.

### 8.1. Các cột nên thêm để dựng timeline

Nhấp phải field trong Packet Details và chọn **Apply as Column** cho các trường phù hợp, tùy phiên bản:

| Field | Lý do |
| --- | --- |
| `frame.number` | Tham chiếu packet trong báo cáo |
| `frame.time_epoch` hoặc Time relative | Ghép timestamp và tính khoảng chờ |
| `ip.src` / `ip.dst` | Nhận hướng, nhất là qua NAT |
| `tcp.srcport` / `tcp.dstport` | Phân biệt các client sockets |
| `tcp.stream` | Giữ một connection |
| `tcp.seq` / `tcp.ack` | Theo dõi byte offsets giữa hai hướng |
| `tcp.len` | Phân biệt ACK-only và data |
| TCP flags | SYN, ACK, PSH, FIN, RST |
| `http.request.method` / `http.response.code` | Ghép HTTP message khi được giải mã |

Trường hiển thị có thể được Wireshark tính (generated fields) và có thể không tồn tại nếu capture thiếu protocol context. Ghi rõ **relative hay absolute SEQ** trong báo cáo, không cộng trừ hai loại lẫn nhau.

### 8.2. PSH không là dấu kết thúc message

TCP **PSH** là tín hiệu liên quan cách đẩy dữ liệu lên receiving application, **không phải HTTP end-of-message delimiter**. Một HTTP request có thể trải qua nhiều PSH/data segments, nhiều requests có thể cùng nằm trong một segment; TLS record cũng không là TCP message boundary. Không ghép request với response chỉ bằng “gặp PSH thì kết thúc request”.

## 9. Cách tính sequence, acknowledgment và TCP payload length

Giả sử sử dụng **absolute sequence numbers minh họa** cho một connection đã established:

```text
Client -> Server:
  SEQ=1001, TCP Len=80    [HTTP request header fragment 1]
  SEQ=1081, TCP Len=40    [HTTP request header fragment 2]

Server -> Client:
  ACK=1121, TCP Len=0    [pure TCP ACK]
```

Vì `1001 + 80 + 40 = 1121`, ACK=1121 nói phía server đã **nhận liên tục các byte client từ SEQ 1001 đến 1120** ở tầng TCP. Nó **không** nói HTTP parser đã xử lý xong, không nói method có hợp lệ, và càng không nói server đã phát HTTP response.

### 9.1. Công thức theo từng chiều

Với một segment dữ liệu không SYN/FIN:

\[
\text{Next expected SEQ} = \text{SEG.SEQ} + \text{TCP payload length}
\]

Nếu có SYN hoặc FIN:

\[
\text{Sequence space consumed} = \text{TCP payload length} + I_{\mathrm{SYN}} + I_{\mathrm{FIN}}
\]

Trong đó \(I_{\mathrm{SYN}}\) hoặc \(I_{\mathrm{FIN}}\) bằng 1 khi flag tương ứng có. **ACK number của một bên** trỏ tới **byte kế tiếp mà nó mong đợi từ bên kia**, không phải số packet đã nhận. Với cumulative ACK, nó có thể ACK nhiều segments bằng một ACK.

### 9.2. Ví dụ có một segment thất lạc

```text
Client -> Server:
  SEQ=1001 Len=100  (bytes 1001..1100) arrived
  SEQ=1101 Len=100  (bytes 1101..1200) lost
  SEQ=1201 Len=100  (bytes 1201..1300) arrived out of order

Server -> Client:
  ACK=1101 (still waiting for byte 1101)
  ACK=1101 + SACK block for 1201..1301 (if negotiated)

Client retransmits:
  SEQ=1101 Len=100

Server -> Client:
  ACK=1301 (all contiguous bytes now received)
```

SACK block boundaries ở ví dụ là nửa mở theo cách ghi byte range: `1201..1301` biểu thị dữ liệu bắt đầu tại 1201 và **kết thúc trước 1301**; đừng nhầm với số byte. **Không thể kết luận mất packet ở dây chỉ vì Wireshark thấy một retransmission**: có thể do mất ACK, packet reordering hoặc bản bắt thiếu dữ liệu.

## 10. TCP reassembly: một HTTP message có thể nằm trong nhiều segments

TCP vận chuyển một **chuỗi byte**; ranh giới HTTP message do protocol application quy định. Với HTTP/1.1:

```text
GET /v1/items/42 HTTP/1.1\r\n
Host: api.demo.example\r\n
X-Request-ID: lab-42\r\n
\r\n
```

Các bytes này có thể chia ra:

| TCP segment | TCP Seq (ví dụ) | TCP Len | Nội dung được nhìn thấy |
| --- | ---: | ---: | --- |
| 1 | 1001 | 23 | Đầu request line và một phần headers |
| 2 | 1024 | 28 | Phần tiếp theo của headers |
| 3 | 1052 | 32 | Các headers còn lại + CRLFCRLF |

**Các con số chỉ để minh họa sự phân mảnh**, không phải bytes được đếm từ chuỗi ở trên. Tùy MSS, Nagle, TLS records, write() calls và OS offload, segment boundaries có thể hoàn toàn khác nhau. Wireshark HTTP dissector có thể chỉ hiển thị message hoàn chỉnh ở segment cuối sau reassembly, hoặc đánh dấu TCP segment of a reassembled PDU.

### 10.1. Ba mức quan sát

1. **Packet List:** nhìn từng TCP segment, flags, payload length, retransmissions, ACK và time.
2. **Follow TCP Stream:** đọc byte stream đã tập hợp theo từng hướng, hữu ích để tìm HTTP start lines/headers khi plaintext.
3. **HTTP protocol details:** xem dissector trích xuất `http.request`, `http.response`, URI, status, Content-Length/Transfer-Encoding và các generated links giữa messages.

Đừng cho rằng một packet không có nhãn “HTTP” nghĩa là không có byte của HTTP request. Nó có thể chỉ chứa **fragment** của message, hoặc traffic không được dissector decode vì port/custom protocol/TLS encrypted.

### 10.2. TCP reassembly có thể phụ thuộc preferences

Trong **Edit → Preferences → Protocols → TCP**, có tùy chọn liên quan việc cho phép subdissectors reassemble TCP streams (tên thay đổi theo phiên bản). Một số dissectors như HTTP cũng có preference reassembly riêng. Khi thay tùy chọn, cách gắn nhãn HTTP frame/segment có thể đổi; **đó là thay đổi cách phân tích của Wireshark, không phải packet trên wire đã đổi**.

Reassembly có thể gặp khoảng trống nếu mất segment hoặc snaplen cắt mất dữ liệu. Không dùng Follow TCP Stream để chứng minh dữ liệu đã tới ứng dụng nếu pcap bắt ở SPAN trước server host firewall; cần thêm receive-side evidence/log.

## 11. Ghép HTTP/1.1 request với response khi payload đọc được

**Phạm vi:** HTTP/1.0/HTTP/1.1 plaintext hoặc dữ liệu HTTP/1.x đã được giải mã hợp lệ và protocol dissector nhận diện. Không suy được URL/status của HTTPS chưa giải mã.

### 11.1. Một request–response tối thiểu

```text
Client -> Server:
GET /v1/items/42 HTTP/1.1
Host: api.demo.example
X-Request-ID: lab-42

Server -> Client:
HTTP/1.1 200 OK
Content-Length: 15
Content-Type: text/plain

Item #42: ready
```

Ở đây **HTTP status line và headers** nằm trong server→client byte stream, còn request line nằm trong client→server stream. Khi chúng xuất hiện trong một kết nối HTTP/1.1 không pipelining, ta có thể ghép request hiện tại với final response theo thứ tự và framing. Nhưng nếu capture chỉ bắt giữa chừng hoặc proxy tạo local reply, cần thêm log/time/context để xác định request thực sự.

### 11.2. Quy trình ghép có bằng chứng

1. Lọc đúng `tcp.stream == N` và tìm **HTTP request start line** hoặc `http.request` trong hướng client→server.
2. Ghi method, URI đã ẩn thông tin nhạy cảm, Host, request ID, frame và thời điểm request **hoàn thành headers/body** theo HTTP framing.
3. Tìm **HTTP response** theo cùng TCP connection, ghi status, framing, final response và thời điểm response bắt đầu/hoàn tất.
4. Khi có nhiều requests, theo dõi **message boundaries**: header terminator `CRLFCRLF`, `Content-Length` hoặc `Transfer-Encoding: chunked`/body rules.
5. Nếu Wireshark có các generated link fields như **response in frame / request in frame**, dùng chúng để kiểm tra chéo với flow và message ordering; đừng xem chúng là bằng chứng tuyệt đối khi capture thiếu segment.
6. Đối chiếu client/access log bằng request ID, timestamps và HTTP status; nếu nhiều proxy, ghi origin/upstream attribution.
7. Dựng **timeline của từng request** và ghi có TLS encryption, HTTP/2 multiplex hoặc retry nào làm mất khả năng ghép từ wire không.

### 11.3. Các generated fields hữu ích của Wireshark HTTP/1.x

```text
# Có thể dùng khi HTTP dissector đã nhận diện
http.request
http.response
http.request.method
http.request.uri
http.response.code
http.request_in
http.response_in
http.time
```

Ý nghĩa thường gặp: một **HTTP response** có thể chứa liên kết “Request in frame” (ví dụ `http.request_in`), và request có thể hiển thị “Response in frame” (ví dụ `http.response_in`). `http.time` có thể là thời gian từ request đến response theo cách dissector tính. **Đây là generated analysis fields, không được gửi trên mạng**; availability/meaning phụ thuộc phiên bản, reassembly và capture completeness. Kiểm thực tế trong Packet Details trước khi dùng giá trị làm SLA.

### 11.4. HTTP 100 Continue khác final response

Một request có thể nhận **interim response 100 Continue** rồi mới có **200/400/500** cuối. Các 1xx khác như 103 Early Hints cũng có thể xuất hiện. Không lấy HTTP 100 làm kết luận request đã hoàn tất; ghép request với **final response** và ghi interim messages riêng. Với `Expect: 100-continue`, client có thể chờ tín hiệu trước khi gửi body, làm timeline khác thông thường.

### 11.5. Body framing và persistent connections

HTTP/1.1 message boundary phụ thuộc Content-Length, chunked transfer encoding, một số trường hợp no-body (ví dụ HEAD response, 204, 304), hoặc connection close theo các quy tắc protocol. Trong keep-alive, **không lấy FIN làm dấu kết thúc mỗi HTTP response**, vì socket có thể giữ mở để xử lý request tiếp theo.

## 12. HTTP/1.1 keep-alive, pipelining và thứ tự responses

Một connection HTTP/1.1 persistent có thể mang request A, response A rồi request B, response B mà **không mở TCP handshake mới**.

```mermaid
sequenceDiagram
    participant C as Client HTTP/1.1
    participant S as Server
    C->>S: GET /items/42 (req-A)
    S-->>C: HTTP/1.1 200 response A
    C->>S: GET /items/43 (req-B), same TCP connection
    S-->>C: HTTP/1.1 404 response B
```

Trong ví dụ này, **stream index không thay đổi**, nhưng có **hai giao dịch HTTP** và hai status codes. Nếu kỹ sư tìm một packet 404 rồi quy toàn bộ TCP connection lỗi, đó là nhầm phạm vi.

### 12.1. HTTP/1.1 pipelining: nhiều requests trước một response

HTTP/1.1 có cơ chế **pipelining**: client có thể gửi nhiều requests tuần tự mà chưa chờ response trước. Đối với một kết nối pipelined hợp lệ, server phải trả **final responses theo thứ tự các requests** (không phải multiplex tùy ý như HTTP/2). Pipelining ít phổ biến trong nhiều client hiện đại, nhưng vẫn phải phân biệt nó với HTTP/2.

```text
C -> S: GET /a HTTP/1.1
C -> S: GET /b HTTP/1.1
S -> C: HTTP/1.1 200   (response for /a)
S -> C: HTTP/1.1 404   (response for /b)
```

Không dựa vào “response gần packet request nhất” để ghép khi cả hai requests được gửi trước. Thay vào đó, dùng **HTTP message framing, thứ tự protocol, generated links và request IDs/logs**. Với 1xx interim responses, phải nhận diện final status đúng.

### 12.2. Một TCP segment có thể chứa hai HTTP messages

Nếu app write một buffer chứa cuối response A và đầu response B, transport có thể gom vào cùng TCP segment. Ngược lại, một HTTP header có thể bị chia qua ba segments. Vì vậy **frame.number** của một HTTP message có thể chỉ trỏ nơi dissector nhận diện message sau reassembly, không nhất thiết là packet đầu tiên chứa mọi byte của message.

### 12.3. Response thiếu thì kiểm ba loại bằng chứng

Khi thấy request A trong Follow TCP Stream nhưng không thấy response A:

1. **TCP evidence:** server có ACK request bytes không? client có retransmit? reply packets có được capture không?
2. **HTTP evidence:** đã nhận đủ headers/body theo framing? server có gửi 100 Continue, response cuối, hoặc đóng connection trước response?
3. **Server/proxy evidence:** request đã được nhận bởi component nào? Có timeout/retry, cache, auth middleware, upstream reset hay backend app log?

**Không có HTTP response trong pcap không chứng minh server chưa xử lý request**: response có thể gửi qua đường capture không thấy, proxy trả ở connection khác, TLS encrypted hoặc pcap kết thúc sớm. Cần ghi rõ điều chưa quan sát.

## 13. HTTP/2: ghép bằng stream ID, không phải chỉ theo TCP thứ tự

HTTP/2 dùng **một TCP connection** để multiplex nhiều streams. Các frames HEADERS/DATA của hai streams có thể **xen kẽ** nhau trên wire; response của request B có thể hoàn tất trước response của request A mà không vi phạm quy tắc như HTTP/1.1 pipelining.

```mermaid
sequenceDiagram
    participant C as Client HTTP/2
    participant S as Server HTTP/2
    C->>S: HEADERS stream=1 GET /slow
    C->>S: HEADERS stream=3 GET /fast
    S-->>C: HEADERS stream=3 :status=200
    S-->>C: DATA stream=3 END_STREAM
    S-->>C: HEADERS stream=1 :status=200
    S-->>C: DATA stream=1 END_STREAM
```

Các HTTP/2 stream IDs ở ví dụ là **1 và 3**; trong một connection HTTP/2 client-initiated streams thường dùng IDs lẻ. Stream ID là định danh **trong HTTP/2 connection**, không phải TCP `tcp.stream`, không phải port, cũng không phải distributed trace ID.

### 13.1. Khi payload HTTP/2 có thể được dissect

Lọc một TCP connection và ghép các frames theo:

```text
# Một TCP connection của HTTP/2 khi đã được dissector nhận diện
tcp.stream == 7 && http2

# Một HTTP/2 stream ID cụ thể trong TCP connection đã chọn
tcp.stream == 7 && http2.streamid == 3

# Tìm tất cả HTTP/2 frames nếu protocol được nhận diện
http2
```

Trong **Packet Details** xem HTTP/2 frame type, stream identifier, HEADERS, DATA, flags **END_STREAM**, **RST_STREAM**, và các HTTP/2-specific status/headers khi có. HTTP/2 còn có **WINDOW_UPDATE**, **SETTINGS**, **PING** và **GOAWAY** thuộc điều khiển connection/stream; không gán chúng thành HTTP responses.

### 13.2. Không dùng một SEQ range để xác định một HTTP/2 request

HTTP/2 frames thuộc nhiều streams cùng được tuần tự hóa thành TCP bytes. TCP ACK có thể xác nhận **bytes chứa HEADERS của stream 1, DATA của stream 3 và SETTINGS** cùng lúc. Vì vậy:

- TCP ACK là theo **byte stream của connection**, không có “TCP ACK riêng của HTTP/2 stream 3”.
- Để ghép request và response, cần **HTTP/2 stream ID** và headers/trailers, không chỉ SEQ hoặc thứ tự response.
- Một TCP packet có thể mang nhiều HTTP/2 frames và một frame có thể bị chia qua segments.
- HTTP/2 stream ID trong connection khác là một namespace **khác**; phải kết hợp với TCP connection identity.

Nếu HTTPS HTTP/2 vẫn mã hóa, Wireshark chỉ thấy TLS records/ TCP byte stream **trừ khi có giải mã hợp lệ**. Không thể dựa vào port 443 để khẳng định frame nào là request A/B.

### 13.3. gRPC trên HTTP/2: HTTP 200 không đủ

Một gRPC RPC thường ánh xạ vào một HTTP/2 stream với path như `/catalog.Items/Get`, message frames và **trailers chứa `grpc-status`**. RPC có thể trả HTTP `:status: 200` nhưng `grpc-status: 7` (**PERMISSION_DENIED**) hoặc `grpc-status: 14` (**UNAVAILABLE**).

Nếu dữ liệu HTTP/2 đọc được, cần ghi **HTTP/2 stream ID, gRPC method, request/response messages theo framing, grpc-status/trailers, deadline và request/trace ID**. Không gọi “gRPC thành công” chỉ vì có HTTP 200. Nếu có API gateway gRPC→HTTP/1.1, sự tương ứng giữa requests phải lấy từ gateway logs/trace; không suy qua TCP stream index.

## 14. TLS mã hóa: Follow TCP Stream nhìn thấy gì?

Đối với `https://api.demo.example` thông thường:

```text
TCP SYN / SYN-ACK / ACK
TLS ClientHello / ServerHello ...
TLS Application Data (encrypted)
TLS Application Data (encrypted)
TCP FIN/RST when connection closes
```

Trong Wireshark, Follow TCP Stream có thể cho thấy binary/hex hoặc dữ liệu không đọc được của TLS. **Không thấy `GET /path` hoặc `HTTP/1.1 200` không có nghĩa client chưa gửi request**. HTTP đã được bảo vệ trong TLS; TCP byte stream không chứa HTTP plaintext có thể đọc nếu thiếu thông tin giải mã.

### 14.1. Có thể kết luận gì từ TLS-encrypted pcap?

| Có thể quan sát (tùy TLS/packet/capture) | Không thể mặc nhiên suy |
| --- | --- |
| TCP SYN/ACK, IP/port, packet size, RTT/ACK/retransmission | HTTP method/URI, status và body |
| TLS handshake messages phần còn quan sát được | Nội dung HTTP request bên trong TLS |
| TLS record sizes, direction, timing | Một TLS record = một request/response |
| SNI trong ClientHello khi không bị ECH che | Đúng URL path, backend thực xử lý |
| ALPN negotiation nếu nhìn được ở client/log | Toàn bộ HTTP/2 streams mà không giải mã |
| TCP FIN/RST và capture position | Nguyên nhân nghiệp vụ đóng connection |

Với TLS 1.3, một số handshake content được mã hóa; với ECH, không thể suy tên dịch vụ nội bộ chỉ từ visible ClientHello như hệ thống không sử dụng ECH. Số bytes và hướng có thể gợi ý traffic pattern nhưng **không chứng minh đó là HTTP response cụ thể**.

### 14.2. Giải mã chỉ khi được cấp phép

Trong **môi trường lab được phép**, một số ứng dụng hỗ trợ xuất **TLS key log** (ví dụ theo cơ chế `SSLKEYLOGFILE` khi thư viện TLS/browser hỗ trợ) để Wireshark giải mã session tương ứng. Khi đó một số payload TLS/HTTP có thể được phân tích. Tuy nhiên:

- Quyền sở hữu key log và pcap phải rõ; **session secrets là dữ liệu cực kỳ nhạy cảm**.
- Không bật export keys trên máy khách/production không có phê duyệt; không yêu cầu user chia sẻ secrets vào ticket/chat.
- Key log chỉ giúp cho các sessions được hỗ trợ và bắt đúng handshake/traffic; không bảo đảm giải mã mọi connection hoặc mọi chặng proxy.
- TLS 1.3 forward secrecy nghĩa **private key certificate server riêng lẻ thông thường không đủ** để giải mã nội dung session.
- Một proxy terminate TLS rồi tạo TLS mới **là session khác**; giải mã client-facing không tự giải mã upstream.

Nếu không được phép giải mã, thay bằng **client HTTP logs, reverse proxy access logs, server application traces và request IDs**; ghi rõ rằng mối liên hệ request↔response là **ứng dụng/log-level**, không phải bằng chứng payload đọc trực tiếp từ pcap.

## 15. HTTP/3/QUIC không phải TCP stream

HTTP/3 chạy trên **QUIC/UDP**, không sử dụng TCP; vì vậy `tcp.stream`/Follow TCP Stream và TCP retransmission filters **không áp dụng** cho một HTTP/3 connection đang chạy trên QUIC. Nếu browser trang web tải qua QUIC/UDP/443:

- Xác định protocol thực tại client/edge, không dựa mỗi tên URL `https`.
- Lọc UDP/QUIC và đọc **QUIC connection IDs/packet metadata** khi có; không dùng TCP SEQ/ACK vì QUIC không có TCP header.
- QUIC frames và HTTP/3 streams phần lớn được mã hóa; muốn biết request↔response cần **HTTP/3 endpoint logging/qlog hoặc giải mã được phép**.
- Nếu client fallback sang HTTP/2 TCP, đó là **connection khác**, không thể ghép một UDP response vào `tcp.stream` chỉ vì cùng hostname.

### 15.1. So sánh ba loại định danh

| Tầng | Định danh | Phạm vi |
| --- | --- | --- |
| TCP | `tcp.stream` (chỉ số Wireshark) | Một capture / dissected conversation |
| HTTP/2 | `http2.streamid` | Một HTTP/2 connection |
| QUIC | Connection ID và stream identifiers | QUIC connection / endpoint state, có thể thay CID khi migration |
| Ứng dụng | Request ID / trace ID | Logical request qua nhiều connection/hops, theo chính sách propagate |

Không tìm request HTTP/3 theo `tcp.stream == N`; khi triage ghi chính xác client đã sử dụng **HTTP/1.1**, **HTTP/2** hay **HTTP/3** để chọn công cụ.

## 16. NAT, load balancer và proxy: một request có thể đi qua nhiều connections

Với một **NAT L3/L4 thuần**, địa chỉ/cổng trên hai phía đổi nhưng TCP connection logic tiếp tục; trong nhiều trường hợp **TCP sequence/ACK và dữ liệu tương ứng** trên hai phía có thể đối chiếu để ghép cùng packets.

```text
Before SNAT (LAN):
  192.0.2.10:51520 -> 198.51.100.20:8080
After SNAT (WAN):
  203.0.113.10:42017 -> 198.51.100.20:8080
Return WAN:
  198.51.100.20:8080 -> 203.0.113.10:42017
Return LAN after reverse NAT:
  198.51.100.20:8080 -> 192.0.2.10:51520
```

Nếu nhìn hai pcaps, **client TCP port 51520 không xuất hiện trên WAN** trong ví dụ PAT; cần NAT translation log và match SEQ/ACK/timestamps, không chỉ ghép 5-tuple nguyên văn.

### 16.1. TCP proxy khác NAT

```mermaid
flowchart LR
    C["Client C:51520"] == "TCP connection A / TLS A" ==> P["Reverse proxy / LB"]
    P == "TCP connection B / TLS B or HTTP" ==> S["Backend S:8080"]
```

Proxy có thể terminate TCP/TLS rồi mở upstream TCP mới. Khi đó:

- `tcp.stream` phía client và phía upstream thuộc **hai conversations khác nhau**.
- TCP SEQ/ACK của hai connections **không cần khớp**.
- Source IP/port trên connection B thường là proxy, không phải client.
- Proxy có thể **reuse một upstream TCP connection** cho nhiều downstream requests hoặc retry một downstream request qua **nhiều backends**.
- HTTP request ID/trace ID, host/path, timestamps và **proxy per-request upstream logs** là dữ liệu ghép mạnh hơn packet length đơn thuần.

Không được kết luận server không nhận request chỉ vì pcap ở backend không thấy source IP của client: proxy đã tạo connection mới với source là chính proxy.

### 16.2. Một request có thể tạo nhiều upstream attempts

Giả sử client gọi `GET /v1/items/42` qua gateway. Gateway thử backend A, gặp upstream reset rồi retry backend B, B trả HTTP 200. Client chỉ thấy **một TCP connection với gateway và một HTTP 200**, còn phía sau có **hai upstream attempts**.

Để ghép:

1. Client request ID/trace ID và timestamp.
2. Gateway downstream connection/request log.
3. Gateway upstream attempt list, host:port, reset/retry reason.
4. Backend A và B access/trace logs (có thể chỉ một backend thực sự parse request).
5. Client response hoàn chỉnh.

Không tự coi GET/POST retry đều an toàn: POST có thể đã gây side effect trước khi gateway mất response; cần idempotency hoặc policy ứng dụng khi đánh giá lỗi.

## 17. TCP RTT và request latency: đừng trừ sai thời điểm

TCP ACK/timestamp giúp đánh giá **độ trễ mạng** nhưng **HTTP response time không bằng TCP RTT**. Một request có thể được ACK nhanh rồi server xử lý DB chậm; hoặc app trả nhanh nhưng TCP response retransmit và mất nhiều thời gian tới client.

### 17.1. Timeline minh họa

```text
Time from client capture (ms)
0    TCP connection established already
10   Last byte of HTTP request leaves client
35   Server TCP ACK of complete request arrives at client
180  First byte of HTTP response arrives
240  Last byte of HTTP response arrives
245  Client ACKs response byte range
```

Theo ví dụ, client thấy khoảng **170 ms từ request-last-byte-send đến first response byte arrival** (`180-10`). Không được gọi cả 170 ms là “server processing time”: nó chứa **mạng chiều đi, queue/proxy, xử lý server, mạng chiều về**. TCP ACK đến ở 35 ms cho biết những request bytes tương ứng đã được xác nhận ở TCP (nếu đúng ACK), **không định vị application handler bắt đầu/hoàn tất**.

### 17.2. Những mốc thường cần ghi

| Mốc | Quan sát | Giới hạn |
| --- | --- | --- |
| TCP SYN send → SYN-ACK receive | Ước lượng connection handshake RTT và khả năng reachability | Có thể có SYN retries, SYN cookies, middleboxes |
| TLS handshake start → ready | Client/TLS log hoặc capture nếu quan sát được | Có thể qua proxy, resumption/0-RTT khác nhau |
| Request first/last byte sent | Client pcap hoặc app log | TCP segments không đánh dấu HTTP message nếu encrypted |
| Server ACK request bytes | TCP ACK at client | Chỉ xác nhận bytes, không xác nhận handler |
| First HTTP response byte | Plaintext HTTP packet hoặc client log/TLS-decrypted | Có thể là interim 100/103, không phải final |
| Final response headers/body complete | HTTP framing/client/app logs | Chunked, connection reuse và streaming cần tính riêng |
| FIN/RST/connection close | TCP packet/log | Không đồng nghĩa HTTP response cuối |

### 17.3. TTFB theo client khác response time theo server

Server access log có thể ghi duration từ lúc application nhận request đến lúc response xong; client **time_starttransfer** của curl là từ bắt đầu transfer đến khi nhận byte đầu (gồm những pha đã áp dụng như DNS/connect/TLS/đường mạng). Chỉ trừ hai mốc khi đã đồng bộ clock và thống nhất định nghĩa. Nếu cần đo “server think time”, ưu tiên app span/trace ở server, không suy chỉ từ TCP ACK và response arrival của client.

## 18. Retransmission, duplicate ACK, out-of-order: chứng cứ nào đáng tin?

Wireshark **TCP Analysis** gắn nhãn heuristic dựa trên packets trong capture:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
tcp.analysis.ack_rtt
```

**Không phải mọi trường luôn xuất hiện**, tùy capture, TCP analysis preferences và Wireshark version. Một segment bị Wireshark đánh nhãn retransmission có thể là:

- Segment gốc **thật sự bị mất** và sender gửi lại.
- Segment gốc đến server nhưng **ACK bị mất** trên đường về.
- Packets đến **khác thứ tự** nên analyzer phân loại theo timing.
- Một bản capture/SPAN **thiếu packet gốc** hoặc có duplicate packets từ nhiều điểm bắt.
- Hardware offload/GRO/GSO gây khác biệt giữa packet host và wire.

### 18.1. Đọc một chuỗi loss có SACK

```mermaid
sequenceDiagram
    participant C as Client sender
    participant S as Server receiver
    C->>S: SEQ 1001 Len 100
    S-->>C: ACK 1101
    C-xS: SEQ 1101 Len 100 (lost)
    C->>S: SEQ 1201 Len 100
    S-->>C: ACK 1101 + SACK [1201,1301)
    C->>S: Retransmit SEQ 1101 Len 100
    S-->>C: ACK 1301
```

Tại receiver, **cumulative ACK đứng ở 1101** vì còn thiếu byte 1101–1200, dù bytes 1201–1300 đã đến. SACK (nếu negotiated và được dùng) cho sender biết block nào đã nhận out-of-order. Khi segment thiếu đến, cumulative ACK có thể nhảy tới 1301. Đây là mô hình minh họa, **không nhất thiết mọi TCP stack sẽ gửi cùng số ACK hoặc recovery timing**.

### 18.2. Cách xác định packet mất ở đoạn nào

Một pcap **chỉ tại client** cho thấy retransmission, nhưng không định vị nơi mất. Để khoanh:

1. Xem client outbound gửi segment gốc hay không.
2. Xem server inbound có nhận đúng SEQ/Len không (nếu có quyền capture).
3. Xem server outbound đã phát ACK cho range đó chưa.
4. Xem ACK có quay lại client không.
5. Đối chiếu NAT/firewall/transit capture khi chặng không thấy packet.
6. Kiểm capture dropped count, filter, interface, clock và offload.

Nếu server nhận segment gốc và ACK, còn client không nhận ACK, **không gọi đó là mất segment data ở chiều đi**. Nếu pcap server không có segment nhưng capture client có, chỉ khi coverage đủ mới nghi đoạn giữa hai điểm.

### 18.3. RTO và fast retransmit

TCP có thể retransmit sau **Retransmission Timeout (RTO)** khi không có đủ xác nhận, hoặc khôi phục nhanh dựa trên duplicate ACK/SACK/RACK tùy TCP stack. RTO thường backoff khi tiếp tục không nhận ACK. Do vậy “retransmission sau 200 ms” chưa chắc do “server xử lý mất 200 ms”; đó có thể là timer recovery của TCP. Một request có ít packet nhưng mất **segment cuối** có thể phải chờ lâu hơn request có nhiều data phía sau giúp sinh dupACK.

## 19. Phân biệt mất data, mất ACK và retransmission giả

| Bằng chứng từ hai phía | Khả năng | Chưa thể kết luận |
| --- | --- | --- |
| Client gửi SEQ X, server không thấy; client retransmit, server thấy lần hai | Mất data segment giữa hai capture points | Firewall hay congestion cụ thể nếu không có transit log |
| Client gửi SEQ X, server thấy và ACK; ACK không tới client; client retransmit | Mất ACK chiều về | Server chưa từng nhận request bytes |
| Server nhận segment đầu và bản retransmit, có DSACK | Có thể spurious retransmission | Chính xác nguyên nhân, nếu chưa biết timing/path |
| Server thấy SEQ 1201 trước 1101, SACK block cho 1201 | Out-of-order hoặc data gap | Mọi trường hợp là physical packet loss |
| Capture client có hai packet hệt nhau, capture server chỉ một | Có thể duplicate capture/offload hoặc retransmit thật | Cần kiểm source, timestamps, SEQ/flags |

**DSACK** (Duplicate SACK) khi được hỗ trợ có thể giúp nhận diện dữ liệu trùng đã tới receiver; nó vẫn cần diễn giải cùng SEQ/ACK, timing và capture completeness. SACK thường cho biết **byte ranges**, không tự cho biết nguyên nhân packet biến mất.

### 19.1. Time delta và RTT field của Wireshark

Một số generated fields như `tcp.analysis.ack_rtt` ước lượng thời gian từ data segment đến ACK được quan sát; nó không nhất thiết là RTT mạng thuần vì **delayed ACK**, ACK aggregation, retransmissions và vị trí capture. Nếu pcap chỉ ở một phía và timestamps không đồng bộ với server logs, phải gọi đây là **ước lượng từ capture**, không thành số RTT chính xác giữa mọi thành phần.

## 20. Receive window, zero window và ứng dụng đọc chậm

Một TCP receiver quảng bá **receive window** để báo sender còn bao nhiêu không gian đệm nhận. Nếu ứng dụng bên nhận xử lý/đọc chậm, receive buffer có thể đầy và receiver quảng bá **ZeroWindow**, khiến sender phải chờ window update hoặc thực hiện zero-window probes theo TCP stack. Đây **không phải packet loss** chỉ vì transfer đứng lại.

```text
# Wireshark analysis filters khi capture đủ context
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.zero_window_probe_ack
tcp.analysis.window_full
tcp.window_size_value
```

**Phân biệt:** advertised receive window, TCP congestion window (**cwnd**) của sender, server application read rate và TCP retransmission là các khái niệm khác nhau. **Window scaling** được đàm phán trong SYN handshake; nếu capture bắt giữa connection, Wireshark có thể không biết hệ số scale chính xác. Không đọc raw window field thành throughput capacity cố định nếu thiếu context.

### 20.1. Ví dụ server chậm đọc request body

Client gửi POST body lớn, server ACK ban đầu, sau đó quảng bá window=0 vì process không đọc body kịp. Client đợi window update; request latency tăng nhưng không có loss rõ ràng. Đây là manh mối **receiver-side flow control** và app/backpressure, không chứng minh firewall chặn response. Cần xác minh server receive buffer, application log, I/O và socket state.

## 21. FIN, RST, half-close và response bị cắt

TCP connection có thể đóng hợp lệ bằng FIN/ACK hoặc bị reset bằng RST. Nhưng một FIN **không mặc định là lỗi**:

| Quan sát | Có thể là | Cần kiểm |
| --- | --- | --- |
| Server gửi response đầy đủ rồi FIN | Đóng connection có chủ đích | HTTP body framing, server keepalive policy |
| Client gửi FIN sau request nhưng vẫn chờ response | TCP half-close hợp lệ trong một số ứng dụng/protocol | App protocol và sequence |
| Server RST trước response | Server/proxy/kernel reset, app crash hoặc policy | RST source, timing, server logs |
| Client RST khi đang nhận response | Client timeout/cancel hoặc middlebox | Client log, deadline, pcap hai phía |
| FIN đến khi còn thiếu body bytes | Response có thể bị truncate | Content-Length/chunked framing, seq/ACK |
| Không FIN/RST nhưng timeout | Idle, loss, firewall state hoặc app wait | Last data/ACK, conntrack, heartbeat |

### 21.1. Một response HTTP/1.1 bị cắt

Giả sử headers ghi `Content-Length: 10000` nhưng client chỉ nhận 6500 body bytes rồi RST hoặc FIN. Việc thấy `HTTP/1.1 200 OK` **không đủ** coi transfer thành công: phải kiểm body completion, checksum ứng dụng nếu có, curl exit/error và client parser. Trong HTTP/2, một stream có thể kết thúc lỗi bằng `RST_STREAM` dù TCP connection vẫn còn hoạt động cho streams khác.

### 21.2. Đừng suy nguồn RST bằng IP source đơn lẻ

Firewall/proxy có thể tự phát TCP RST (với các thuộc tính header phù hợp) mà source IP nhìn giống endpoint ở một chặng. Cần đối chiếu RST có thực phát ở server NIC không, sequence context, TTL/hop limit, NAT path và logs. Một RST hợp lệ khi socket đã đóng khác với RST do policy middlebox.

## 22. TCP Stream Graphs và Statistics

Ngoài Follow TCP Stream, Wireshark cung cấp **Statistics → TCP Stream Graphs** (vị trí/tên có thể khác theo phiên bản) để xem các phép đo:

| Graph/Statistics | Dùng khi nào? | Cạm bẫy |
| --- | --- | --- |
| **Time-Sequence (Stevens)** | Xem SEQ theo thời gian, data gaps/retransmissions | Dốc đồ thị phụ thuộc chiều stream, SEQ relative/absolute |
| **Time-Sequence (tcptrace)** | Thấy ACK, outstanding bytes và các dạng recovery khi hỗ trợ | Không trực tiếp là HTTP request duration |
| **Round Trip Time** | Phân bố các RTT estimates từ ACK | Delayed ACK, capture point, retransmit làm lệch |
| **Throughput** | Theo dõi tốc độ TCP stream theo thời gian | Không phân biệt app wait, flow control, loss chỉ từ một graph |
| **Window Scaling/Receive Window** | Xem advertised window và zero-window behavior | Capture thiếu SYN có thể không có scale |
| **Statistics → Conversations → TCP** | Chọn connection theo endpoints/bytes/duration | Không ghép được HTTP messages riêng |
| **Statistics → I/O Graphs** | So traffic trong cửa sổ sự cố | Aggregate nhiều flows che lỗi của một stream |
| **Statistics → Flow Graph** | Trực quan hóa thứ tự packets/conversations | Không đồng nghĩa distributed trace app |

Chọn đúng `tcp.stream == N` và đúng chiều trước khi nhìn graph. Một đồ thị retransmission đẹp không đảm bảo HTTP request nào hoàn tất: phải quay lại **message framing/logs** và tách connection-level với request-level.

### 22.1. Cách dùng graph để trả lời câu hỏi

**Câu hỏi:** “Latency p99 tăng do network loss hay server chậm?” Không đủ nếu chỉ dùng throughput graph. Cần đối chiếu:

1. Timestamps của request last byte và response first byte trong **HTTP/application timeline**.
2. TCP sequence progress, ACK gaps/retransmissions, receive window ở chặng liên quan.
3. Server access/trace duration cho **cùng request ID**.
4. Capture ở client và server/proxy (nếu có) để tách loss, queue và app processing.

Một TCP stream có thể khỏe về RTT/ACK mà vẫn chậm do DB/backend. Ngược lại server xử lý nhanh nhưng response packet/ACK bị drop có thể làm client thấy timeout.


## 23. Tránh bẫy capture thiếu, offload và timestamp

Wireshark làm việc trên những bytes **đã được ghi lại**, không phải toàn bộ gói trên wire. Các dấu hiệu sau có thể làm sai phép ghép:

| Hiện tượng | Biểu hiện sai lệch | Cách giảm sai lệch |
| --- | --- | --- |
| Capture bắt giữa phiên | Thiếu SYN, window scaling unknown, TLS/HTTP headers thiếu | Bắt trước khi kết nối; ghi start time |
| Capture filter chỉ `dst port 8080` | Có request nhưng không có reply | Bắt hai hướng bằng `tcp port 8080` |
| Snaplen quá nhỏ | Headers/payload bị cắt, không reassemble | So captured length vs original length |
| SPAN/mirror drops | Gap giả, `lost_segment`/retransmission phân loại sai | Đọc counters, capture endpoint |
| TSO/GSO/GRO/LRO | Segment sizes khác packet trên dây | So capture trên NIC/remote, kiểm offload |
| Checksum offload | “Checksum incorrect” ở outbound | Xác minh tính checksum trên wire trước kết luận |
| Multi-interface capture | Packet ghi hai lần | Xem capture interface ID, tunnel/veth |
| NAT/PAT | IP/port thay giữa hai điểm | Dùng original/reply mapping và SEQ/ACK |
| TCP/L7 proxy | SEQ spaces độc lập | Request ID, logs, upstream host |
| Clock skew | Response có vẻ trước request | Đo đồng bộ/offset và so mốc cùng pcap |
| Packet reordering | SEQ graph có bước ngược | SACK/ACK và pcap hai đầu |
| HTTPS encrypted | Không có HTTP method/status trong pcap | Log/trace hoặc giải mã lab có quyền |

### 23.1. TCP lost_segment không tự chứng minh packet loss

Một nhãn `tcp.analysis.lost_segment` có thể xuất hiện khi **bản bắt thiếu một segment**. Đó không phải kết luận packet thật mất trên network. Nếu SPAN port quá tải, packet gốc có thể đã đến server nhưng không có trong file. Kiểm capture drop statistics, peer ACK progression, packet timestamps và điểm đo thứ hai trước khi tuyên bố root cause.

### 23.2. Timestamps từ nhiều máy không tự đồng bộ

Nếu máy client ghi 10:00:00.200 và server ghi 10:00:00.150, có thể là **clock skew**, không phải response được tạo trước request. Dùng local relative times trong cùng capture, và khi ghép thiết bị khác thì ghi NTP/PTP offset, time zone, connection/request IDs, định nghĩa timestamp. Không trừ timestamps không đồng bộ để nói chính xác latency chặng.

## 24. Response được phát bởi TCP peer nào, backend nào?

Wireshark ở client có thể hiển thị HTTP 200/403/404/502 từ **TCP peer**, nhưng peer đó có thể là CDN, WAF, ingress hoặc reverse proxy. Nên phân cấp mức khẳng định:

| Khẳng định | Bằng chứng |
| --- | --- |
| Client nhận HTTP 200 ở connection này | HTTP response được decode và framing/body hoàn chỉnh |
| Client nhận từ TCP peer X | IP/port, TCP stream và packet ở client capture |
| Edge forward tới origin | Edge cache MISS, upstream attempt/request ID |
| Ingress chọn backend B | Route + upstream cluster/host + attempt logs |
| Backend B xử lý handler | Backend application access/trace log đúng request ID |
| Nghiệp vụ thành công | API contract / durable application result, không chỉ ACK/HTTP 200 |

Một 404 có thể do **ingress no-route**, app resource not found hoặc cache. Client pcap chỉ nhìn thấy **response của component phía client-facing**, không luôn biết nơi sinh status. Khi packet TLS còn mã hóa, cần client logs/trace để chứng minh status.

### 24.1. Request ID và traceparent

Headers như `X-Request-ID`, `X-Correlation-ID` và `traceparent` hữu ích khi ghép qua proxy, nhưng ID do client cung cấp có thể giả/trùng và proxy có thể thay; trace sampling có thể mất span. Đối chiếu timestamp, method/path đã redact, upstream host, route, source context và số attempts. Không chia sẻ nguyên Authorization, Cookie, bearer token hay session secrets từ pcap.

### 24.2. Proxy có thể reuse hoặc retry

Một upstream TCP connection từ gateway có thể mang requests từ **nhiều downstream clients**; một downstream request có thể được retry tới hai upstream servers. Vì vậy không thể chỉ dùng port, sequence hoặc `tcp.stream` để ghép xuyên TCP proxy. Dùng HTTP stream ID theo từng connection, request/trace ID và logs per-request/per-attempt.

## 25. Bộ lọc và TShark để dựng timeline có thể kiểm chứng

Các ví dụ sau **chỉ đọc pcap offline**, không gửi traffic và không sửa hệ thống. Chỉ chạy trên tệp capture được phép; fields phụ thuộc phiên bản Wireshark/TShark và dissector.

### 25.1. TCP conversations và byte timeline

```bash
# Statistics TCP conversations trong pcap
tshark -r capture.pcapng -q -z conv,tcp

# Các TCP segments của stream đã xác định
tshark -r capture.pcapng \
  -Y 'tcp.stream == 7' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len
```

Với IPv6, thêm `ipv6.src`/`ipv6.dst` vì `ip.src`/`ip.dst` là IPv4 fields. Stream 7 chỉ là ví dụ trong một file. Relative capture time không là timestamp UTC server.

### 25.2. HTTP/1.x requests và responses đã được dissector nhận diện

```bash
tshark -r capture.pcapng \
  -Y 'tcp.stream == 7 && (http.request || http.response)' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e tcp.stream -e http.request.method -e http.request.uri \
  -e http.response.code -e http.request_in -e http.response_in
```

**Không có output** có thể do TCP stream number khác, payload TLS encrypted, HTTP protocol không nhận diện, capture thiếu dữ liệu hoặc connection dùng HTTP/2/3. Không suy “server không trả HTTP” chỉ vì lọc `http.response` không có kết quả.

### 25.3. Gói nghi vấn loss/reordering

```bash
tshark -r capture.pcapng \
  -Y 'tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.fast_retransmission || tcp.analysis.out_of_order || tcp.analysis.duplicate_ack)' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e tcp.seq -e tcp.ack -e tcp.len
```

Các nhãn dissector là **heuristic**, không tự là bằng chứng firewall/ISP drop; cần ghép ACK và đo hai đầu.

### 25.4. Bộ display filters theo câu hỏi

| Câu hỏi | Wireshark display filter |
| --- | --- |
| Một connection? | `tcp.stream == 7` |
| Có TCP payload? | `tcp.stream == 7 && tcp.len > 0` |
| HTTP/1.x request? | `tcp.stream == 7 && http.request` |
| HTTP/1.x response? | `tcp.stream == 7 && http.response` |
| HTTP 500 đã decode? | `tcp.stream == 7 && http.response.code == 500` |
| Retransmission? | `tcp.stream == 7 && tcp.analysis.retransmission` |
| Duplicate ACK? | `tcp.stream == 7 && tcp.analysis.duplicate_ack` |
| Zero window? | `tcp.stream == 7 && tcp.analysis.zero_window` |
| TCP reset? | `tcp.stream == 7 && tcp.flags.reset == 1` |
| Server data? | `tcp.stream == 7 && ip.src == 198.51.100.20 && tcp.len > 0` |
| HTTP/2 stream 3? | `tcp.stream == 7 && http2.streamid == 3` |
| IPv6 TCP? | `ipv6.addr == 2001:db8::10 && tcp.port == 443` |

Lọc một TCP connection trước, sau đó thêm điều kiện HTTP/TCP-analysis; đừng dùng một `http.request` filter trên traffic HTTPS encrypted để khẳng định không có request.


## 26. Tình huống A — GET bị chia thành nhiều TCP segments

**Dữ liệu pcap giả định:** Một TCP connection C:51520 ↔ S:8080 đã established. Wireshark hiển thị:
 
| Frame | Thời gian từ đầu capture (ms) | Hướng | SEQ | TCP Len | ACK | Diễn giải |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| 12 | 100 | C→S | 1001 | 70 | 5001 | Phần đầu HTTP GET/headers |
| 13 | 102 | C→S | 1071 | 30 | 5001 | Phần còn lại, kết thúc headers |
| 14 | 124 | S→C | 5001 | 0 | 1101 | TCP ACK đủ 100 request bytes |
| 25 | 280 | S→C | 5001 | 84 | 1101 | HTTP/1.1 200 response bytes |
| 26 | 300 | C→S | 1101 | 0 | 5085 | TCP ACK đủ 84 response bytes |

**Nhận định:** `SEQ=1001 Len=70` rồi `SEQ=1071 Len=30` tạo dãy liên tục 100 bytes, kế tiếp là 1101; ACK server=1101 khẳng định đã nhận bytes ấy ở tầng TCP. **Frame 14 không phải HTTP response**. HTTP response thực bắt đầu ở **frame 25**; TCP ACK client sau đó trỏ tới `5001+84=5085`.

**Hạn chế:** các timestamp là client capture minh họa, khoảng 178 ms giữa last request segment (102 ms) và first response data (280 ms) **không thuần là server think time** vì có network/proxy delays. Cần app log cùng request ID để xác minh thời gian handler.

**Bài học:** đừng tìm HTTP response ở packet ACK-only; phải đọc `tcp.len`, dữ liệu ứng dụng được reassemble và response framing.

## 27. Tình huống B — Một TCP stream có hai HTTP/1.1 transactions

**Dữ liệu giả định:** Follow TCP Stream plaintext hiển thị theo thứ tự:
 
```text
C -> S: GET /v1/items/42 HTTP/1.1
S -> C: HTTP/1.1 200 OK
C -> S: GET /v1/items/99 HTTP/1.1
S -> C: HTTP/1.1 404 Not Found
```

Cả hai nằm trong **`tcp.stream == 5`**, không có SYN mới giữa chúng. Wireshark generated fields hoặc response framing liên kết request đầu với 200, request sau với 404.

**Kết luận:** đây là HTTP/1.1 keep-alive gồm hai requests, không phải toàn bộ connection fail. TCP stream ID chỉ là **connection ID trong file**, không phải request ID.

**Biến thể pipelining:** nếu cả GET A và GET B được gửi trước response A, hãy ghép responses theo **quy tắc thứ tự final responses của HTTP/1.1** và protocol framing, không dựa vào packet gần nhất. Nếu có `HTTP/1.1 100 Continue`, đừng ghép 100 thành final response.

## 28. Tình huống C — HTTPS có ACK nhưng không thấy GET

**Dữ liệu giả định:** Client mở TCP/443, TLS handshake thành công. Follow TCP Stream chỉ thấy bytes TLS không đọc được. Có TLS Application Data client→server, server ACK liên tục, sau 1,2 giây lại có TLS Application Data server→client. Kỹ sư không thấy `http.request` hoặc `http.response` và kết luận “server không gửi HTTP”.

**Giải thích:** pcap đang mã hóa; **không thấy HTTP fields là điều bình thường**. ACK xác nhận bytes TLS, không nói HTTP method/status và cũng không xác nhận app xử lý. Khối server→client có thể là HTTP response encrypted, nhưng chỉ từ kích thước/chiều không thể phân biệt response nào nếu có nhiều requests/streams.

**Bước kiểm:** lấy client HTTP result/status, request ID và server/proxy logs đã được cấp quyền. Nếu lab cho phép TLS key log, giải mã session tương ứng để đối chiếu, nhưng không bật secret export tùy tiện trong production.

## 29. Tình huống D — HTTP/2 streams trả response đảo thứ tự

**Dữ liệu giả định:** HTTP/2 được decode trên một TCP connection:
 
```text
t=10ms  HEADERS stream=1  GET /slow
t=12ms  HEADERS stream=3  GET /fast
t=40ms  HEADERS stream=3  :status=200
t=43ms  DATA    stream=3  END_STREAM
t=240ms HEADERS stream=1  :status=200
t=330ms DATA    stream=1  END_STREAM
```

**Kết luận:** response /fast thuộc **HTTP/2 stream 3**, còn /slow thuộc **stream 1**. Việc response stream 3 đến trước stream 1 **không** có nghĩa server ghép nhầm requests; đó là multiplexing bình thường. Lọc `tcp.stream == N && http2.streamid == 3` để đọc giao dịch /fast.

**gRPC biến thể:** một stream có HTTP `:status=200` và trailers `grpc-status: 14` thì RPC **UNAVAILABLE**, không thành công. Cần đọc trailers và trace/server logs, không lấy ACK của TCP hoặc HTTP 200 làm application success.

## 30. Tình huống E — NAT khiến tcp.stream index và source port khác nhau

**Dữ liệu giả định:** Pcap client LAN và gateway WAN được bắt cùng thời điểm:
 
```text
LAN C -> S: 192.0.2.10:51520 -> 198.51.100.20:8080
WAN C -> S: 203.0.113.10:42017 -> 198.51.100.20:8080
LAN SEQ 1001 Len 120; WAN SEQ 1001 Len 120
WAN reply: 198.51.100.20:8080 -> 203.0.113.10:42017
LAN reply: 198.51.100.20:8080 -> 192.0.2.10:51520
```

Wireshark cho stream index 2 ở file LAN và index 9 ở file WAN; chúng **không cần cùng số**. Địa chỉ nguồn và port cũng khác sau PAT.

**Nhận định:** đó có thể là cùng TCP connection qua NAT; đối chiếu translated original/reply tuple, timestamps, SEQ/ACK và TCP payload length. Không cần giả định hai file có stream index giống nhau.

**Phản ví dụ:** nếu gateway là **TCP proxy** mở upstream connection mới, SEQ/ACK và connection identity khác nhau; phải dùng proxy logs/request ID thay vì ép ghép bằng TCP SEQ.

## 31. Tình huống F — Data segment mất, duplicate ACK và SACK

**Dữ liệu giả định:**

```text
C sends: SEQ=1001 Len=100      S receives -> ACK=1101
C sends: SEQ=1101 Len=100      not seen at S
C sends: SEQ=1201 Len=100      S receives, out of order
S sends: ACK=1101 + SACK block [1201,1301)
C retransmits: SEQ=1101 Len=100
S sends: ACK=1301
```

**Kết luận giới hạn:** dấu hiệu phù hợp mất hoặc trễ segment chứa bytes 1101–1200; SACK cho thấy server có bytes 1201–1300 nhưng thiếu khúc trước. Nếu client capture thấy segment gốc ra khỏi NIC còn server capture không thấy, khi coverage đủ có thể khoanh mất ở đoạn giữa.

**Không kết luận:** “router A drop” chỉ từ một phía capture, hoặc “HTTP response mất” khi vấn đề đang ở request data. Kiểm retransmission timing, server ACK, NAT/firewall counters và vị trí khác trước khi gán nguyên nhân.

## 32. Tình huống G — Request data đã tới, ACK chiều về bị mất

**Dữ liệu giả định:** Client gửi `SEQ=1001 Len=150`. Server capture ghi đã nhận và phát ACK=1151. Client pcap không thấy ACK tương ứng, đến lúc retransmission timer client gửi lại `SEQ=1001 Len=150`. Server nhận duplicate bytes, tiếp tục ACK và có thể gửi response.

**Nhận định:** data segment gốc **đã đến server**; có bằng chứng **ACK thiếu trên chặng server→client** (nếu hai capture đủ tin cậy), hoặc capture ở client đã bỏ packet ACK. Không được gọi “server chưa bao giờ nhận request” chỉ vì client retransmit.

**Phân biệt nghiệp vụ:** app có thể đã xử lý request trước khi ACK tới client; nếu client/gateway retry ở tầng HTTP, có nguy cơ duplicate side effects đối với thao tác không idempotent. Ghi rõ transport retransmission **khác** application retry.

## 33. Tình huống H — Zero window làm request body đứng lại

**Dữ liệu giả định:** Client upload body HTTP POST lớn qua TCP connection. Server ban đầu ACK data, sau đó phát advertised window=0; Wireshark đánh dấu `tcp.analysis.zero_window`, client gửi zero-window probes. Không thấy lost data segments đáng kể, nhưng upload kéo dài.

**Nhận định:** receiver flow control/backpressure là dấu hiệu nổi bật. Một nguyên nhân có thể là server process chưa đọc socket nhanh đủ, không phải firewall cắt chiều phản hồi.

**Phép kiểm:** capture đủ SYN để đọc window scaling; xem advertised receive window, client outstanding bytes, server socket receive buffer, application read rate/CPU/I/O. Không nhầm receive window với congestion window của client; cũng không tăng TCP buffers tùy tiện mà chưa tìm nguyên nhân app.
 
## 34. Tình huống I — Server ACK nhanh nhưng response bắt đầu muộn

**Dữ liệu giả định từ client pcap trên một HTTP/1.1 plaintext connection:**
 
```text
t=10ms   Last byte of request leaves client
t=30ms   TCP ACK acknowledging last request byte arrives
t=420ms  First HTTP final response byte arrives
t=445ms  Last response body byte arrives
```

**Nhận định:** server TCP đã ACK request bytes nhanh, nhưng client đợi lâu mới nhận HTTP response. Có thể là application processing, DB, proxy queue, upstream retry hoặc network delay chiều về. Không thể gọi **390 ms** từ ACK đến first response là “DB latency” nếu chưa có server span.

**Phép kiểm:** request ID trong server/proxy access log, upstream connect/response timing, retries, clock offset, capture at server ingress/egress; so lần thành công và lỗi cùng route/endpoint.

## 35. Tình huống J — HTTP 200 nhưng body bị cắt và RST

**Dữ liệu giả định:** Response headers có `HTTP/1.1 200 OK`, `Content-Length: 10000`. Client nhận 6500 body bytes thì server/proxy gửi RST. Client báo transfer incomplete, dù Wireshark vẫn lọc được `http.response.code == 200`.

**Kết luận:** nhận **HTTP status 200** chưa chứng minh nhận đủ body. Cần theo TCP byte counts và HTTP framing; một kết nối bị reset giữa response có thể làm request thất bại ở tầng ứng dụng. Với HTTP/2, một stream có thể có `RST_STREAM` riêng trong khi TCP connection vẫn sống.

**Phép kiểm:** client error, application response length, RST source và timestamp, backend/proxy logs, retransmissions/FIN/RST; không kết luận server app đã tạo đủ 10000 bytes chỉ từ response headers.


## 36. Tình huống K — Gateway trả 502, backend có thể chưa nhận request

**Dữ liệu giả định:** Client kết nối TCP/TLS đến reverse proxy; client access log ghi HTTP 502 cho request ID `req-42`. Tại pcap client có server→client TLS Application Data và TCP ACK, nhưng không thể đọc HTTP nếu chưa giải mã. Proxy log ghi `upstream_connect_error` khi chọn `10.50.3.12:8443`, không ghi upstream HTTP status thực. Backend access log không có request ID.

**Nhận định:** đây là dấu hiệu gateway đã **tự tạo 502** do upstream connect/TLS failure, không đủ bằng chứng backend app đã trả 502. Packet capture client chỉ chứng minh transport tới proxy, không trực tiếp cho biết upstream request có đi tới backend.

**Phép kiểm:** downstream request ID, proxy route, selected upstream host, connect/TLS error reason, pcap upstream, backend listener/log, NAT/firewall state. Phải phân biệt “không thấy request trong app log” với “không có packet trên server NIC” vì middleware có thể reject trước access logger hoặc log bị sampling.

### 36.1. Tình huống L — HTTP/2 stream reset trong TCP connection còn sống

**Dữ liệu giả định:** Client gửi HTTP/2 HEADERS stream 3 và 5 qua cùng TCP connection; server trả HEADERS/DATA stream 3 thành công rồi gửi `RST_STREAM` cho stream 5. TCP connection vẫn truyền dữ liệu mới trên stream 7.

**Kết luận:** chỉ stream 5 bị reset theo HTTP/2; không phải toàn TCP connection hỏng. Wireshark lọc `tcp.stream == N` sẽ hiện cả ba streams, nên phải xem `http2.streamid` và error code/trailers. Nếu HTTP/2 payload TLS encrypted, cần endpoint logs và request IDs để xác định stream cụ thể.

**Phép kiểm:** server/gateway HTTP/2 logs, stream ID, request ID, deadline/cancel, gRPC trailers nếu có; không đánh đồng `RST_STREAM` với TCP `RST`.

## 37. Thực hành lab: từ pcap đến bảng request–response

### 37.1. Đề bài và phạm vi

Trong môi trường lab cô lập hoặc hệ thống được cấp quyền, có client `192.0.2.10`, service HTTP/1.1 `198.51.100.20:8080` và một proxy HTTPS tùy chọn. Dữ liệu ví dụ chỉ mô tả quy trình; để chạy thật, thay bằng endpoint lab hợp lệ và không dùng thông tin người dùng thật.

**Nhiệm vụ:** Với một pcap HTTP/1.1 có ít nhất hai GET nối tiếp và một response lỗi, tạo bảng xác định:
 
- TCP 5-tuple của từng connection và stream index trong **chính file**.
- TCP SYN, SYN-ACK, ACK, thời gian handshake và chiều request.
- HTTP requests với method/URI/Host đã redact, frame, thời gian.
- HTTP final responses với code/body length/frame và thời gian.
- TCP ACK đã xác nhận request byte nào; đoạn nào retransmit/out-of-order nếu có.
- Nguồn tạo HTTP response nếu có proxy/cache/WAF và log tương ứng.
- Giới hạn capture: mất segment, thiếu FIN, encrypted data, proxy state hoặc clock skew.

### 37.2. Bước 1 — Mở và chọn đúng conversation

1. Vào **File → Open** pcapng.
2. Ghi capture metadata, **Statistics → Conversations → TCP**, chọn flow đúng client/server/port/time.
3. Xem first SYN (nếu có) và xác nhận TCP 5-tuple; nếu nhiều client ports, không gom các connections chỉ vì cùng server port.
4. Ghi **tcp.stream index** của connection, áp `tcp.stream == N` để lọc.
5. Kiểm hai chiều có đủ packets; nếu thiếu response, xem capture filter và điểm đo.

### 37.3. Bước 2 — Theo dõi byte stream

1. Nhấp phải data packet → **Follow → TCP Stream**.
2. Đọc **cả hai hướng**; nếu HTTP plaintext, xác định start lines `GET ... HTTP/1.1` và `HTTP/1.1 ...`.
3. Nếu HTTP headers bị chia, nhìn HTTP reassembly trong Packet Details và so SEQ/Len; không lấy số segment làm số requests.
4. Với từng response, xem Content-Length/chunked, 1xx interim, close semantics và body completion.
5. Ghi request–response links của Wireshark khi có, và kiểm bằng HTTP/1.1 ordering/URI/timestamps.

### 37.4. Bước 3 — Dựng timeline SEQ/ACK

Dùng frame/relative-time, chiều, TCP Seq/Ack/Len và message fields. Mẫu:

| Frame | t (ms) | Hướng | TCP Seq/Len | TCP ACK | Application | Kết luận |
| --- | ---: | --- | --- | --- | --- | --- |
| 4 | 0 | C→S | SYN | — | — | Mở kết nối |
| 5 | 16 | S→C | SYN-ACK | SYN+1 | — | Có phản hồi TCP |
| 6 | 18 | C→S | ACK | SYN+1 | — | Handshake xong |
| 7 | 20 | C→S | 1001/100 | 5001 | GET /a | Request bytes |
| 8 | 39 | S→C | 5001/0 | 1101 | — | ACK TCP, không là HTTP response |
| 9 | 110 | S→C | 5001/160 | 1101 | HTTP 200 | Response A bytes |
| 10 | 130 | C→S | 1101/0 | 5161 | — | ACK response A |
| 11 | 140 | C→S | 1101/100 | 5161 | GET /b | Request B trong cùng connection |
| 12 | 250 | S→C | 5161/130 | 1201 | HTTP 404 | Response B bytes |

**Giới hạn:** table là mô hình minh họa, không phải tính từ một capture thật; TCP SEQ numbers đã chọn để nhất quán. Nếu Wireshark dùng **relative SEQ**, các giá trị sẽ khác với absolute numbers trong ví dụ. Một số HTTP messages có thể bắt đầu ở frame trước nơi Wireshark gắn nhãn HTTP vì reassembly.

### 37.5. Bước 4 — Nếu là HTTP/2/TLS/proxy

- **HTTPS encrypted:** không có HTTP details trong pcap là bình thường; chuyển sang client/gateway logs hoặc authorized decryption trong lab.
- **HTTP/2:** trong một TCP connection lọc thêm `http2.streamid`, không ghép theo thứ tự response trên wire.
- **gRPC:** đọc `grpc-status` trong trailers, không chỉ HTTP `:status`.
- **NAT:** dùng original/reply mapping và SEQ/ACK giữa capture points.
- **TCP proxy:** xác định downstream/upstream connections riêng, ghép bằng request ID/trace/upstream logs, không trông chờ TCP sequence tương đương.
- **HTTP/3:** dùng UDP/QUIC/qlog, không Follow TCP Stream.

### 37.6. Bước 5 — So lỗi với một request thành công

Một bảng đối chứng nên giữ cùng Host, path, method, source site/VPN, address family và HTTP version trong phạm vi có thể. Ghi **request finish time, first response time, response completion, retransmission/duplicate ACK count, receive window, upstream duration và error detail**. Không lấy sự khác biệt một pcap thành bằng chứng nguyên nhân nếu còn khác proxy/backend/region/version.

## 38. Bài tập có lời giải

### Bài 1 — Tìm HTTP response trong chuỗi ACK

Client gửi TCP Len=120, server trả packet ACK-only với `tcp.len=0` và ACK tăng 120. HTTP response đã xuất hiện chưa?

**Đáp án:** chưa có bằng chứng HTTP response. ACK chỉ xác nhận TCP bytes request; cần server→client data có HTTP framing hoặc application log.

### Bài 2 — Dịch ACK sang bytes

Client gửi SEQ=2001, Len=80 rồi SEQ=2081, Len=40. Server ACK=2121.

**Đáp án:** server đã nhận liên tục bytes `2001..2120`, tổng 120 bytes, nếu packet/ACK thuộc cùng connection và không có dữ liệu trước chưa xét. ACK=2121 là byte kế tiếp mong đợi; không xác nhận xử lý HTTP.

### Bài 3 — Hai sockets cùng server

Client mở `:51520→S:8080` và `:51532→S:8080`. Có thể dùng `tcp.port == 8080` để ghép response một cách chắc chắn không?

**Đáp án:** không; filter ấy lấy cả hai connections. Chọn đúng 5-tuple/time/stream index rồi mới ghép messages của mỗi connection.

### Bài 4 — TCP stream index qua hai pcap

LAN pcap đánh stream 3; WAN pcap đánh stream 8. Hai file có thể ghi cùng một connection qua NAT không?

**Đáp án:** có. Stream index là số nội bộ từng capture; ghép NAT tuples, SEQ/ACK, timestamp, packet fingerprints. Nếu proxy terminate TCP thì dùng request logs.

### Bài 5 — Một GET bị chia làm ba segments

Client gửi ba segments mang các phần của cùng HTTP GET; Wireshark chỉ hiện HTTP label trên segment cuối sau reassembly.

**Đáp án:** đó có thể là một request hoàn chỉnh, không phải ba requests. Dùng Follow TCP Stream và HTTP framing; kiểm TCP segment reassembly preferences và captured lengths.

### Bài 6 — HTTP/1.1 keep-alive có hai status

Một TCP connection có GET /a→200 và GET /b→404. Status của connection là gì?

**Đáp án:** không có một HTTP status duy nhất cho TCP connection. Có hai HTTP transactions; response A=200, B=404. Lưu request ID/method/URI/frame của từng cặp.

### Bài 7 — Pipelining

Client gửi GET /a rồi GET /b trước response đầu; server trả 200 rồi 404. Ghép cách nào?

**Đáp án:** với HTTP/1.1 pipelining hợp lệ, final responses theo thứ tự requests; kiểm message framing, 1xx interim và generated links. Không chọn request gần response nhất chỉ bằng packet timing.

### Bài 8 — HTTP 100 Continue

Client gửi headers với `Expect: 100-continue`, nhận 100, gửi body, cuối cùng nhận 201.

**Đáp án:** 100 là response tạm, **201 mới là final status**. Ghi timing của headers, 100, body và 201; không gọi request đã hoàn thành ở 100.

### Bài 9 — HTTP/2 response B đến trước A

HTTP/2 stream 1 là GET /slow, stream 3 là GET /fast; response stream 3 tới trước.

**Đáp án:** bình thường với multiplexing. Ghép bằng `http2.streamid` trong TCP connection cụ thể, không bằng thứ tự các HTTP/2 frames trên toàn TCP connection.

### Bài 10 — HTTPS không có HTTP fields

Wireshark thấy TLS Application Data và TCP ACK nhưng `http.request` không hiện.

**Đáp án:** không thể kết luận request không tồn tại; TLS mã hóa. Dùng log/trace hoặc giải mã hợp lệ trong lab. Không xuất session secrets production.

### Bài 11 — Mất data hay mất ACK?

Client retransmit SEQ=1001. Server pcap cho thấy đã nhận bản gốc và gửi ACK; client pcap không thấy ACK.

**Đáp án:** nghi ACK loss chiều về hoặc client capture thiếu ACK, không phải data segment gốc chưa đến server. Kiểm capture coverage/route/state trước quy nguyên nhân.

### Bài 12 — SACK và cumulative ACK

Server ACK=1101 dù đã nhận bytes 1201–1300 và báo SACK [1201,1301). Vì sao ACK không là 1301?

**Đáp án:** còn thiếu bytes 1101–1200 nên cumulative ACK dừng ở 1101. SACK chỉ ghi nhận vùng ngoài thứ tự; khi bytes thiếu tới, ACK có thể nhảy.

### Bài 13 — Zero window

Server quảng bá window=0 trong quá trình nhận POST body; client gửi zero-window probes.

**Đáp án:** nghi receiver flow control/backpressure. Đọc server read rate/buffer và TCP window scale; không tự gọi là packet loss hay lỗi firewall inbound.

### Bài 14 — HTTP 200 nhưng transfer lỗi

Response `Content-Length: 10000`, client nhận 6500 bytes rồi RST.

**Đáp án:** status 200 đã đến nhưng body incomplete; giao dịch có thể fail. Cần framing, server/proxy logs và RST source. Không kết luận thành công chỉ từ `http.response.code == 200`.

### Bài 15 — HTTP/2 RST_STREAM và TCP RST

HTTP/2 stream 5 bị `RST_STREAM` nhưng stream 7 tiếp tục hoạt động.

**Đáp án:** lỗi/đóng ở **HTTP/2 stream 5**, không nhất thiết đóng TCP connection. TCP `RST` là cấp connection, khác HTTP/2 `RST_STREAM`.

### Bài 16 — gRPC 200 với grpc-status 14

HTTP/2 response `:status: 200` và trailers `grpc-status: 14`.

**Đáp án:** RPC **UNAVAILABLE**, chưa thành công. Ghép HTTP/2 stream, gRPC method, trailers và backend logs; không dùng HTTP 200/TCP ACK làm kết quả RPC.

### Bài 17 — RTT thấp, API chậm

TCP ACK hoàn tất request sau khoảng 25 ms, HTTP first response byte tới sau 400 ms.

**Đáp án:** chưa thể gán toàn bộ 375 ms cho server/DB. Cần request ID, server/proxy timing, TCP capture hai đầu, mạng chiều về và queue; RTT/ACK khác application processing.

### Bài 18 — Không thấy server response trong pcap

Capture filter chỉ `tcp dst port 8080`; mở Follow TCP Stream thấy client requests nhưng không có server responses.

**Đáp án:** filter **loại các replies** (chúng có source port 8080, destination client ephemeral). Phải bắt cả hai chiều bằng `tcp port 8080` trong cửa sổ có quyền, trước khi kết luận server không phản hồi.

### Bài 19 — Một request đi qua TCP proxy

Pcap client có SEQ=1001 cho GET, pcap backend có SEQ=7001 cho upstream GET. Cả hai có cùng request ID.

**Đáp án:** TCP proxy terminate connection và tạo upstream TCP connection khác có sequence space riêng. Request ID/trace/proxy upstream logs dùng để ghép; không tìm SEQ giống nhau.

### Bài 20 — QUIC không xuất hiện trong `tcp.stream`

Browser báo HTTP/3, client pcap thấy UDP/443; Wireshark TCP conversation table không có socket liên quan.

**Đáp án:** HTTP/3 chạy QUIC/UDP. Dùng UDP/QUIC, endpoint qlog và HTTP/3 logs/decryption hợp lệ; không áp TCP stream filters.

## 39. Mẫu biên bản điều tra và ví dụ kết luận

```text
Incident ID / timestamp ISO 8601 + timezone:
Triệu chứng / endpoint / user scope / frequency:
Client site, source IP:port, DNS answer, remote peer IP:port:
IPv4/IPv6, VPN, NAT, proxy/LB, TLS/HTTP protocol:
Pcap source interface/namespace, window start/end, capture filter:
Dropped packets / snaplen / offload / clock synchronization:
TCP original/reply 5-tuples and tcp.stream index IN THIS FILE:
TCP SYN/SYN-ACK/ACK, first/last packets, FIN/RST:
Relative or absolute SEQ mode, TCP Len, ACK progression:
Requests: frame/time/method/URI (redacted)/request ID:
Responses: frame/time/status, final vs interim, body completion:
HTTP/1.x keep-alive/pipelining or HTTP/2 stream IDs:
TLS encrypted/decrypted status and permission:
gRPC grpc-status/trailers if applicable:
TCP retransmissions, dupACK/SACK, out-of-order, lost capture:
Receive window/zero window, RTT sample interpretation:
Request last-byte send to first-response-byte arrival:
Server/proxy app durations and upstream attempts if available:
Backend selected and request ID correlation:
Points where packets were directly observed and absent:
Alternative hypotheses and evidence gaps:
Policy owner / approved remediation / rollback:
Post-change comparison from same client/endpoint/protocol:
```

**Ví dụ kết luận dựa trên một pcap client và server access log:**

> “Trên TCP connection `192.0.2.10:51520 ↔ 198.51.100.20:8080`, Wireshark `tcp.stream=7` ghi GET /v1/items/42 đã được tái lắp từ hai TCP segments, tổng request payload 100 bytes. Server TCP ACK=1101 xác nhận nhận đủ bytes request, nhưng ACK này không xác nhận xử lý HTTP. Sau đó frame 25 mang HTTP/1.1 200 response cho request tương ứng, với body đã nhận đủ theo framing. Server access log cùng request ID ghi status 200. Chưa có dữ liệu chứng minh request tương tự khác không bị chậm hoặc backend phía sau gateway nào tạo nội dung.”

**Ví dụ kết luận thiếu căn cứ:**

> “Server ACK ngay nên server xử lý nhanh; Wireshark không thấy GET trong HTTPS nên HTTP không chạy; network chắc chắn không có lỗi.”

Câu trên sai vì TCP ACK khác application response, HTTPS mã hóa và một capture không tự chứng minh toàn bộ mạng không lỗi.

## 40. Checklist hoàn thành và kết luận

Một lần phân tích **theo dõi luồng TCP và ghép yêu cầu với phản hồi** đủ chất lượng khi:

1. **Đúng connection:** ghi client/server IP:port, protocol, capture point và `tcp.stream` chỉ số **trong file đang mở**; không nhầm nhiều sockets cùng server.
2. **Đúng hai chiều:** xác nhận capture có SYN/ACK/data/reply/FIN/RST hoặc ghi rõ thiếu chiều nào vì filter/điểm bắt.
3. **Đúng tầng:** TCP ACK xác nhận bytes, không tự chứng minh HTTP response hoặc kết quả nghiệp vụ.
4. **Đúng byte sequence:** kiểm SEQ/ACK, TCP Len, reassembly, packet loss/reorder/ACK loss và relative/absolute SEQ.
5. **Đúng request boundary:** HTTP/1.x message framing, Content-Length/chunked/interim response, keep-alive/pipelining; không giả định một packet = một request.
6. **Đúng multiplexing:** HTTP/2 ghép theo `http2.streamid` trong đúng connection; gRPC đọc `grpc-status`; QUIC/HTTP/3 không dùng TCP stream.
7. **Đúng encryption:** ghi TLS có được giải mã hợp lệ không, không suy HTTP method/status nếu chỉ có encrypted Application Data.
8. **Đúng topology:** NAT thay tuple nhưng có thể giữ TCP sequence; proxy terminate TCP tạo stream mới, cần request ID/trace/upstream logs.
9. **Đúng nguyên nhân tiềm năng:** phân biệt retransmission, ACK loss, zero window, server think time, proxy retry, FIN/RST và capture artifacts.
10. **Đúng timeline và mức chắc chắn:** ghi frame/timestamp, request first/last byte, ACK, response first/last byte, clock offset, capture gaps và log tương ứng.
11. **Đúng bảo mật:** chỉ bắt nội dung có quyền, redact credentials/tokens/PII, không xuất TLS secrets của production để tiện debug.
12. **Có phép kiểm chứng:** sau thay đổi được chủ sở hữu phê duyệt, đo lại cùng client/endpoint/protocol và kết quả TCP/TLS/HTTP/gRPC, không chỉ một ACK hoặc một HTTP header.

**Điều cần nhớ:** **một TCP connection là hai byte streams, có thể mang nhiều giao dịch ứng dụng; TCP ACK là xác nhận byte, không phải xác nhận xử lý HTTP.** Wireshark giúp ghép request–response khi ta chọn đúng connection, hiểu reassembly và protocol framing, xem đúng HTTP/1.1 hay HTTP/2 stream IDs, đồng thời thừa nhận những gì TLS và capture thiếu không thể cho thấy. Đó là nguyên tắc của **NETWORK_TROUBLESHOOTING**: kết hợp packet, SEQ/ACK, log và trace để định vị triệu chứng tới từng ranh giới, thay vì đổi cấu hình theo phỏng đoán.
