# Phân tích trình tự bắt tay, truyền dữ liệu và đóng kết nối

Một người dùng báo “kết nối API lúc được lúc không”. Bản ghi DNS trả đúng IP, một lần `ping` thành công và đội vận hành nhìn thấy `TCP Retransmission` trong Wireshark. Nếu lập tức kết luận “mạng mất gói” hoặc sửa timeout theo phỏng đoán, có thể bỏ qua sự thật quan trọng: **TCP SYN chưa bao giờ nhận SYN-ACK, backend chủ động gửi RST, ứng dụng chờ dữ liệu quá lâu, hay connection được đóng bình thường bằng FIN?** Các trường hợp ấy cần cách khắc phục hoàn toàn khác nhau.

Wireshark giúp tái dựng **trình tự sự kiện trên đường đi của một flow**, không chỉ tìm một dòng được tô đỏ. Bằng việc xác định hướng client/server, đọc cờ TCP, số thứ tự `Sequence Number`, `Acknowledgment Number`, độ dài payload, quảng cáo cửa sổ và thời điểm, chúng ta có thể mô tả bằng chứng cho **bắt tay ba bước, truyền dữ liệu, truyền lại, flow control và kết thúc kết nối**. Nhưng capture tại một điểm đo **không chứng minh mọi gói đã tới đầu còn lại**; phân tích đúng luôn cần nêu vị trí capture, đồng bộ đồng hồ và giới hạn quan sát.

Bài thuộc chương **Phân tích Wireshark** trong mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu chung là chẩn đoán sự cố từ triệu chứng và phạm vi, xác minh DNS/IP/routing/TCP/TLS/HTTP bằng gói tin và log, khoanh vùng nguyên nhân trước khi đề xuất chỉnh cấu hình.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định một TCP flow bằng **5-tuple** (source/destination IP và port, protocol) và `tcp.stream`, phân biệt hướng client→server và server→client.
2. Nhận biết **SYN, SYN-ACK, ACK** và các TCP options trong ba bước bắt tay, đọc số thứ tự/ACK tương đối đúng nguyên tắc.
3. Theo dõi **TCP data segments, ACK tích lũy, SACK, sliding receive window**, retransmission và khác biệt giữa message ứng dụng với segment TCP.
4. Đọc **FIN, ACK, RST**, half-close, kết thúc bình thường hoặc kết thúc bất thường; giải thích giới hạn của TIME_WAIT trong packet capture.
5. Sử dụng **capture filters và display filters** đúng cú pháp; theo dõi một stream trong Wireshark, mở Packet Details, Follow TCP Stream, Expert Information, Conversations và biểu đồ I/O/RTT/sequence.
6. Phân biệt **Wireshark heuristic** (`TCP Retransmission`, `Out-of-Order`, `Dup ACK`) với bằng chứng mất gói thực, xét asymmetric capture và NIC offload.
7. Tách TCP khỏi **TLS handshake, HTTP/1.1, HTTP/2/gRPC và QUIC/HTTP/3**; không cho rằng TCP kết nối được thì ứng dụng chắc hoạt động.
8. Xây dựng timeline có bằng chứng từ client/server/proxy, nêu điểm chưa chắc chắn, hoàn thành biên bản điều tra và đề xuất phép thử an toàn.

Các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là địa chỉ tài liệu; máy `198.51.100.10` và `203.0.113.20` bên dưới chỉ là hai đầu nối minh họa. Chỉ thực hành trên hệ thống, network interface và dữ liệu bạn được phép quan sát; không capture lưu lượng người khác hoặc giải mã thông tin nhạy cảm không có thẩm quyền.

## 2. Trước khi mở Wireshark: xác định câu hỏi và điểm đo

### 2.1. Từ triệu chứng đến flow cụ thể

Một mô tả hữu ích hơn “API chậm” là:

~~~text
Triệu chứng: HTTPS GET /api/items đôi lúc timeout sau 8 s
Thời điểm: 2026-12-08 09:42:11 UTC
Client: 198.51.100.10, TCP source port 53214
Destination từ DNS: api.example.com -> 203.0.113.20:443
Kết quả TCP: chưa rõ; kết quả TLS/HTTP: client timeout
Nguồn capture A: NIC client, interface eth0
Nguồn capture B: NIC backend/proxy, interface ens160
Request ID nếu có: req-2459
Giả thuyết ban đầu: TCP SYN bị mất hoặc server không phản hồi
~~~

Địa chỉ trong ví dụ không route Internet thật. Từ cùng một hostname có thể có nhiều A/AAAA; proxy hoặc NAT có thể đổi IP/cổng giữa hai điểm capture. Trước khi lọc, cần biết **client đã dùng địa chỉ đích nào**, không chỉ dựa vào bản ghi DNS nhìn thấy từ một máy khác.

### 2.2. 5-tuple và điểm đo

Một TCP flow được nhận diện theo bộ:

\[
(\text{source IP},\ \text{source port},\ \text{destination IP},\ \text{destination port},\ \text{TCP})
\]

Ví dụ:

~~~text
Client side:
198.51.100.10:53214  ->  203.0.113.20:443/TCP

Sau SNAT tại gateway (giả định):
192.0.2.55:42001     ->  203.0.113.20:443/TCP
~~~

Hai packet captures có thể cùng mô tả **một session logic** nhưng 5-tuple khác do NAT. Cần NAT translation logs hoặc flow IDs để ghép, không dùng địa chỉ nguồn trước NAT để filter capture sau NAT một cách máy móc.

~~~mermaid
flowchart LR
    C["Ứng dụng client"] --> A["Capture A: client NIC"]
    A --> N["Router / firewall / NAT"]
    N --> B["Capture B: server NIC"]
    B --> S["Application server"]
~~~

Capture ở A chứng minh gói đã được quan sát tại A, không bảo đảm B nhận. Capture ở B và A cùng thời điểm có thể khoanh vùng đường đi/đường về, nhưng cũng phải xét sai interface, drop của công cụ capture, đồng hồ lệch và gói bị biến đổi bởi NAT/proxy.

### 2.3. Capture filter khác display filter

**Capture filter** áp dụng khi bắt gói, thường theo cú pháp libpcap/BPF. Nó giảm lượng dữ liệu thu nhưng có thể làm mất bằng chứng nếu quá hẹp.

~~~text
tcp and host 203.0.113.20 and port 443
tcp and src host 198.51.100.10
ip6 and tcp port 443
~~~

**Display filter** dùng trong Wireshark sau khi có frame; cú pháp là tên field và toán tử:

~~~wireshark
tcp
tcp.port == 443
ip.addr == 203.0.113.20
tcp.stream == 7
tcp.flags.syn == 1
~~~

Không dán `tcp.stream == 7` vào capture filter: nó là display field chỉ có sau khi Wireshark phân tích stream. Ngược lại, `tcp and host 203.0.113.20` là biểu thức capture filter, không phải cú pháp display filter thông thường.

### 2.4. Capturing đúng chặng và quyền riêng tư

- Chọn interface thực: Wi-Fi, Ethernet, tunnel/VPN, pod veth, bridge hoặc cloud mirror theo nguồn cần kiểm tra.
- Dùng snapshot length (`snaplen`) phù hợp: cắt quá ngắn có thể mất TCP options hoặc phần ứng dụng cần phân tích.
- Ghi timestamp UTC, timezone, nguồn thời gian và đồng bộ clock giữa các máy; nếu thiếu đồng bộ, **đừng diễn giải chênh thời gian hai PCAP như độ trễ một chiều chính xác**.
- Đặt giới hạn thời gian/kích thước, filter hợp lý và kiểm tra dropped packets của capture engine.
- Với TLS, PCAP có thể chứa hostname, IP, độ dài bản tin và metadata nhạy cảm dù payload được mã hóa; quản lý quyền truy cập, retention và nơi lưu file.
- Không upload PCAP production hoặc TLS key logs lên dịch vụ công khai ngoài quy trình được phê duyệt.
- Một capture từ host có thể chịu ảnh hưởng GRO/LRO/TSO/checksum offload, khiến gói “ảo” trong PCAP có kích thước khác wire packets hoặc Wireshark gắn cờ checksum không hợp lệ. Cần xác định capture vantage/offload trước khi kết luận mạng hỏng.

## 3. Tổng quan vòng đời một TCP connection

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, seq=x
    S-->>C: SYN+ACK, seq=y, ack=x+1
    C->>S: ACK, seq=x+1, ack=y+1
    Note over C,S: ESTABLISHED (sẵn sàng trao đổi bytes)
    C->>S: PSH/ACK hoặc ACK + data, len=n
    S-->>C: ACK, ack=x+1+n
    S-->>C: ACK + response data, len=m
    C->>S: ACK, ack=y+1+m
    C->>S: FIN+ACK, seq=x+1+n
    S-->>C: ACK, ack=x+2+n
    S-->>C: FIN+ACK, seq=y+1+m
    C->>S: ACK, ack=y+2+m
~~~

Đây là ví dụ lý tưởng hóa: dữ liệu có thể được chia thành nhiều segments, có TCP options, piggyback ACK, delayed ACK, ACK-only packets, SACK, retransmission, FIN có thể đi kèm data và server có thể đóng trước client. Không áp dòng seq trong sơ đồ như một log thực nếu có dữ liệu phát sinh thêm.

**Mấu chốt để đọc capture:**

- **SYN** dùng để bắt đầu đồng bộ sequence numbers và trao đổi options; **SYN chiếm một số thứ tự**.
- **ACK** xác nhận byte nhận liên tục đến trước giá trị ACK; **ACK-only không tiêu thụ sequence space**.
- **Data** tiêu thụ số thứ tự theo **số byte payload TCP**, không theo số packets.
- **FIN** báo hết dữ liệu theo một chiều và **chiếm một số thứ tự**.
- **RST** báo reset/abort, không phải cách kết thúc graceful giống FIN.

## 4. Bắt tay TCP ba bước: đọc đúng SYN, SYN-ACK, ACK

### 4.1. Trace mẫu với số thứ tự tuyệt đối

Giả sử client chọn initial sequence number (ISN) `1000`, server chọn ISN `7000`:

| # | Hướng | Flags | Seq tuyệt đối | Ack tuyệt đối | TCP payload | Diễn giải |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 1 | C→S | SYN | 1000 | — | 0 B | Client bắt đầu, đề xuất options |
| 2 | S→C | SYN, ACK | 7000 | 1001 | 0 B | Server xác nhận SYN và gửi ISN |
| 3 | C→S | ACK | 1001 | 7001 | 0 B | Client xác nhận SYN server |
| 4 | C→S | ACK + data | 1001 | 7001 | 120 B | Client gửi bytes 1001–1120 |
| 5 | S→C | ACK | 7001 | 1121 | 0 B | Server đã nhận liên tục qua byte 1120 |

Các ISN là ví dụ để tính toán; trong kết nối thật chúng được chọn theo implementation và có tính ngẫu nhiên/khó đoán. Nếu Wireshark bật **Relative sequence numbers**, nó có thể hiển thị SYN client Seq=0, SYN server Seq=0 và các ACK đầu là 1. Đừng nhầm “Seq=0” trong UI với ISN thực bằng 0.

### 4.2. SYN chiếm một sequence number dù không có application data

Công thức với segment dữ liệu thông thường:

\[
\text{NextSeq} = \text{Seq} + \text{TCP payload bytes} + \mathbf{1}_{SYN} + \mathbf{1}_{FIN}.
\]

Trong đó `1` là một đơn vị sequence space cho SYN hoặc FIN nếu flag được đặt. Ví dụ:

- Client SYN Seq=1000, Len=0 → next expected = 1001.
- Client gửi 120 B từ Seq=1001 → next expected = 1121.
- Client FIN Seq=1121, Len=0 → next expected = 1122.

Một packet có ACK flag nhưng không có payload, SYN/FIN thì **không làm tăng Seq**.

### 4.3. Đọc trường ACK như “byte tiếp theo mong đợi”

`Ack=1121` nghĩa là bên gửi ACK đã nhận **liên tục tất cả byte trước 1121** trong chiều đối diện theo sequence space (modulo 2³²), không nhất thiết ứng dụng đã xử lý xong 120 B đó.

ACK không phải “số gói đã nhận”. Với delayed ACK hoặc ACK piggybacked, một ACK có thể xác nhận nhiều TCP segments. Nếu có mất một khoảng, ACK tích lũy có thể đứng lại dù receiver nhận được những đoạn sau; **SACK blocks** có thể báo thêm các dải bytes đã nhận ngoài vùng liên tục.

### 4.4. SYN và SYN-ACK là bằng chứng điều gì?

Nếu thấy:

~~~text
C -> S: SYN
S -> C: SYN,ACK
C -> S: ACK
~~~

Có bằng chứng TCP three-way handshake diễn ra trên đường quan sát. **Chưa chứng minh TLS handshake hay HTTP request thành công.** Một client có thể đóng ngay sau ACK, một gateway có thể reset hoặc backend không còn khả dụng trước khi trao đổi dữ liệu.

Nếu chỉ thấy SYN từ client, chưa có phản hồi, đó có thể là timeout do route/ACL/firewall/listener/drop hoặc capture mất một chiều. **Không tự kết luận server không nhận SYN** khi chưa có capture/log ở server.

## 5. Tính đúng độ dài dữ liệu và biên TCP segment

### 5.1. TCP là byte stream, không giữ ranh giới message

Một ứng dụng gửi HTTP request 600 B có thể được TCP chia thành 2 segments hoặc gộp với dữ liệu khác tùy stack. Ngược lại một TCP segment có thể chứa một phần TLS record hoặc nhiều record. Cờ `PSH` **không đánh dấu biên HTTP message đáng tin** và không đảm bảo ứng dụng đã gọi `read()` đúng một lần.

Ví dụ:

~~~text
Ứng dụng client gọi write() tổng 600 B
  TCP segment 1: Seq=1001, Len=400
  TCP segment 2: Seq=1401, Len=200
Server ACK: Ack=1601
~~~

Ack=1601 chứng tỏ đã nhận đủ **600 bytes liên tục** trong TCP sequence space; không nói rằng HTTP server đã parse/commit transaction.

### 5.2. ACK có thể piggyback với data

Một packet server vừa mang response data vừa xác nhận request:

~~~text
S -> C: Flags=ACK, Seq=7001, Ack=1601, TCP Len=200
C -> S: Flags=ACK, Seq=1601, Ack=7201, TCP Len=0
~~~

Server đã xác nhận 600 B request và gửi 200 B response cùng lúc. Client `Ack=7201` xác nhận 200 B response. Không mong mỗi data segment đều có một ACK-only packet riêng.

### 5.3. TCP sequence number wraps và reassembly

Sequence numbers có 32 bit và có thể wrap; Wireshark áp logic phân tích/reassembly để theo byte stream. Với kết nối lâu hoặc lớn, tự lấy “Ack - Seq” theo số nguyên thô có thể sai quanh điểm wrap. Ưu tiên phân tích theo relative sequence numbers/graph và TCP segment lengths với cùng direction.

TCP reassembly có thể cần đủ segments để ghép TLS/HTTP; nếu capture thiếu gói giữa chừng, Wireshark có thể không giải mã application protocol dù TCP end-to-end vẫn hoạt động.

## 6. TCP options và thông số bắt tay

Các tùy chọn TCP được thương lượng qua SYN/SYN-ACK ảnh hưởng cách hiểu hiệu năng:

| Option | Thường quan sát | Ý nghĩa và giới hạn |
| --- | --- | --- |
| **MSS** | `Maximum segment size` trong SYN | Kích thước TCP payload tối đa bên gửi option muốn nhận (theo IP header assumptions); không phải MTU của toàn tuyến |
| **Window Scale** | SYN/SYN-ACK, shift count | Cách diễn giải advertised receive window 16-bit ở kết nối đủ điều kiện |
| **SACK Permitted** | SYN/SYN-ACK | Hai bên thông báo khả năng dùng SACK trong connection |
| **Timestamps** | TSval/TSecr khi được dùng | Hỗ trợ RTT measurement/PAWS, không mặc định là UTC |
| **ECN** | Flags/options ở các cơ chế hỗ trợ | Phát hiện phản hồi congestion dựa explicit notification nếu được thương lượng |
| **TCP Fast Open** | Chỉ trong thiết kế hỗ trợ | Có thể mang dữ liệu trong SYN theo điều kiện, không áp giả định “SYN luôn không có payload” với mọi extension |

### 6.1. MSS khác Path MTU

Với IPv4/Ethernet truyền thống, nếu MTU L3 là 1500 B và TCP/IPv4 headers không có options: MSS có thể gần 1460 B. Với IPv6 base header 40 B + TCP 20 B, MSS thường gần 1440 B cho MTU 1500, trước khi tính extension headers/options.

Đây là ví dụ lý tưởng. MTU thực có thể khác do tunnel/VPN/PPPoE/overlay; các tùy chọn TCP/IPv6 extension headers ảnh hưởng segment sizing. Không sửa MSS clamp theo phỏng đoán từ một SYN; cần so actual packet size, ICMP/ICMPv6 Packet Too Big, retransmissions và PMTU trên đúng path.

### 6.2. Window Scale chỉ được đàm phán khi bắt tay

Một advertised window raw `Win=65535` không nhất thiết là cửa sổ hiệu lực 65535 B nếu window scaling được thương lượng. Nếu SYN vắng mặt trong capture, Wireshark có thể không biết window scale và giải thích window/zero-window khác. Không kết luận server advertising “window quá nhỏ” chỉ từ một gói giữa stream bị capture thiếu handshake.

### 6.3. SACK giúp quan sát khoảng thiếu

Khi receiver nhận các dải byte sau một khoảng bị thiếu, TCP ACK tích lũy vẫn dừng ở byte thiếu đầu, nhưng SACK blocks có thể báo những khoảng phía sau đã tới. SACK giúp sender chọn retransmit mà không gửi lại tất cả. Bật Wireshark view option SACK và kiểm tra capture đủ hai chiều; **không phải mọi DUP ACK đều mang SACK** và không phải mọi implementation dùng SACK giống nhau.

## 7. Thao tác Wireshark để đọc đúng một conversation

### 7.1. Chọn stream

Quy trình:

1. Mở PCAP/PCAPNG đúng nguồn, ghi interface, thời gian capture và filter đang dùng.
2. Tìm SYN bằng display filter `tcp.flags.syn == 1 && tcp.flags.ack == 0` nếu capture có handshake.
3. Chọn một packet thuộc phiên cần xét, chuột phải **Conversation Filter → TCP** hoặc **Follow → TCP Stream** tùy phiên bản UI.
4. Ghi giá trị `tcp.stream` của phiên, ví dụ `7`.
5. Lọc `tcp.stream == 7`; kiểm tra 5-tuple và hướng kết nối trước khi đưa ra nhận định.
6. Đổi column/time display thành thời gian phù hợp (absolute UTC và relative/delta) để so khoảng chờ.
7. Mở **Packet Details → Transmission Control Protocol** để đọc flags, Seq, Ack, Len, window, options và phân tích của Wireshark.
8. Xem **Statistics → Conversations** và **Expert Information** để tổng hợp, nhưng quay lại từng frame và bối cảnh khi kết luận.

Giá trị `tcp.stream` là **chỉ số Wireshark gán trong capture/file sau dissection**, không phải TCP connection ID gửi trên wire; một capture khác có thể gán số stream khác dù cùng kết nối logic.

### 7.2. Relative vs absolute sequence numbers

Trong Wireshark có thiết lập hiển thị relative sequence numbers (mặc định có thể bật tùy phiên bản/cấu hình). Khi dạy hoặc báo cáo cần ghi rõ:

~~~text
Wireshark relative:
  C -> S SYN       Seq=0
  S -> C SYN,ACK   Seq=0, Ack=1
  C -> S ACK       Seq=1, Ack=1

Với absolute ISN giả định:
  C ISN=1000, S ISN=7000
  C -> S SYN       Seq=1000
  S -> C SYN,ACK   Seq=7000, Ack=1001
  C -> S ACK       Seq=1001, Ack=7001
~~~

Không so relative Seq từ hai PCAP độc lập như thể đó là cùng giá trị absolute: capture bắt giữa stream có thể chọn base khác. Khi đối chiếu, ghi TCP raw sequence values và tuple/timestamp để map chính xác nếu cần.

### 7.3. Follow TCP Stream và tính riêng tư

**Follow TCP Stream** tái dựng byte stream ứng dụng mà Wireshark nhìn thấy theo hai chiều. Với HTTP plain có thể thấy headers/body; với HTTPS chưa có TLS secrets thường chỉ thấy bytes đã mã hóa và cấu trúc TLS. Không “Follow TCP Stream” rồi coi những bytes mã hóa là HTTP.

Follow Stream có thể chứa credentials/cookies/tokens nếu traffic không mã hóa hoặc TLS được giải mã hợp lệ. Chỉ truy cập và lưu trong môi trường có quyền, redact trước khi đưa vào ticket.

## 8. Các display filters dùng thường xuyên

| Mục đích | Display filter | Diễn giải |
| --- | --- | --- |
| Một TCP conversation | `tcp.stream == 7` | Dựa trên stream index của capture hiện tại |
| Chỉ SYN khởi tạo (không ACK) | `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Tìm các attempt mở mới, kể cả SYN retransmission |
| SYN-ACK | `tcp.flags.syn == 1 && tcp.flags.ack == 1` | Tìm phản hồi handshake |
| RST | `tcp.flags.reset == 1` | Tìm reset; xác minh nguồn và lý do |
| FIN | `tcp.flags.fin == 1` | Tìm đóng chiều gửi |
| ACK flag | `tcp.flags.ack == 1` | Không đồng nghĩa ACK-only, data thường cũng có ACK flag |
| Payload TCP | `tcp.len > 0` | Có TCP payload trong segment |
| TCP retransmission heuristic | `tcp.analysis.retransmission` | Gợi ý segment được Wireshark đánh dấu retransmitted |
| Fast retransmission heuristic | `tcp.analysis.fast_retransmission` | Có thể liên quan duplicate ACK/SACK patterns |
| Out-of-order heuristic | `tcp.analysis.out_of_order` | Không tự chứng minh drop/mất gói |
| Duplicate ACK heuristic | `tcp.analysis.duplicate_ack` | Cần đối chiếu ACK number/timing |
| Zero window | `tcp.analysis.zero_window` | Receiver quảng cáo hết receive window tại thời điểm đó |
| Window update | `tcp.analysis.window_update` | Receiver thông báo window đã thay đổi |
| TCP một IP | `ip.addr == 203.0.113.20 && tcp` | Chỉ IPv4; dùng `ipv6.addr` với IPv6 |
| TCP có IPv6 endpoint | `ipv6.addr == 2001:db8::20 && tcp` | IPv6 field cần địa chỉ thật trong capture |

Tên một số `tcp.analysis.*` là nhãn do Wireshark suy luận với điều kiện capture/config nhất định, **không phải wire-level TCP flags**. Các field và vị trí menu có thể thay theo version; khi gặp phiên bản khác, tìm trường tương ứng trong display filter autocomplete và xem Wireshark documentation của phiên bản được dùng.

Các filters phân loại không thay việc kiểm tra toàn bộ stream. Nếu chỉ lọc `tcp.analysis.retransmission`, có thể che SYN, ACK, FIN và request dẫn tới retransmission; nên bắt đầu từ `tcp.stream == N`, rồi dùng nhãn để đặt câu hỏi.
## 9. Đọc thời gian và RTT thay vì chỉ nhìn màu frame

### 9.1. Ba đồng hồ khác nhau

Wireshark có thể hiển thị:

- **Absolute time**: timestamp capture của từng frame, dùng ghép với log hệ thống.
- **Relative time**: thời gian tính từ đầu capture hoặc mốc hiển thị tùy cấu hình.
- **Delta time**: khoảng giữa các frames theo thứ tự capture/hiển thị, không mặc định là network latency.
- **TCP ACK RTT (analysis)**: ước lượng từ quan sát một segment và ACK tương ứng ở **cùng một điểm capture**, không phải tổng HTTP response time.

Ví dụ:

~~~text
09:42:11.000 C -> S SYN
09:42:11.040 S -> C SYN,ACK
09:42:11.041 C -> S ACK
09:42:11.050 C -> S TLS ClientHello
09:42:11.160 S -> C TLS ServerHello + ...
~~~

SYN→SYN-ACK quan sát tại client mất 40 ms có thể gần RTT cho handshake đó (gồm thời gian xử lý tại server và timestamp/capture effects), **không chứng minh thời gian truyền một chiều là 20 ms**. Khoảng từ ClientHello→ServerHello phản ánh cả RTT, TLS server processing, queue và capture delays; phải tách các thành phần có bằng chứng.

### 9.2. Gói bị lọc làm sai phép đo

Nếu display filter chỉ hiển thị `tcp.len > 0` thì ACK-only packets bị ẩn. Nếu đo khoảng giữa hai data packets và gọi đó là RTT, kết luận sai. Tạm xóa filter hạn chế, xem stream toàn diện, dùng TCP Stream Graphs/RTT Graph nếu có và nêu thuật toán/giới hạn.

Khi PCAP từ hai hosts có đồng hồ lệch 120 ms, không cộng trừ timestamps trực tiếp để khẳng định network path delay. Sử dụng NTP/PTP/clock offset evidence và matching sequence/ACK để ước lượng có kiểm soát.

### 9.3. I/O Graph không tự chỉ ra nút nghẽn

**Statistics → I/O Graphs**, Conversations, TCP Stream Graphs (Sequence Number, Time-Sequence/Stevens, Throughput, RTT tùy phiên bản) giúp thấy throughput và pauses. Một khoảng trống trên biểu đồ có thể do **ứng dụng chưa gửi data**, receiver window nhỏ, packet loss, capture drop hoặc không có traffic. Phải đối chiếu ACK/window/flow và app logs mới quy nguyên nhân.

## 10. Retransmission: thấy nhãn không có nghĩa đường truyền chắc mất gói

### 10.1. Retransmission là gì?

TCP sender có thể phát lại cùng dải sequence bytes khi nghi segment hoặc ACK chưa tới, chẳng hạn sau retransmission timeout (RTO) hoặc sau các tín hiệu ACK/SACK cho thấy có khoảng thiếu. Wireshark đánh dấu những gói như `[TCP Retransmission]` dựa **trạng thái phân tích được từ packets đã capture**, không dựa vào ý định ẩn của TCP stack.

Một trace minh họa ở client:

~~~text
t=0.000  C -> S SYN Seq=1000
t=1.003  C -> S SYN Seq=1000  [SYN retransmission, nếu có]
t=3.010  C -> S SYN Seq=1000  [SYN retransmission, nếu có]
t=...    Client connect timeout
~~~

Độ trễ retransmission ở ví dụ chỉ minh họa; thực tế phụ thuộc OS, RTO backoff, SYN retries, application timeout và network conditions.

### 10.2. Bốn khả năng khi thấy data retransmitted

| Quan sát | Cách hiểu có thể | Cần thêm |
| --- | --- | --- |
| Sender phát lại cùng seq range, ACK chưa tăng | Segment đầu hoặc ACK có thể mất; timeout/fast recovery | Capture ở receiver, ACK/SACK timeline |
| Sender thấy duplicate ACKs báo byte còn thiếu | Receiver có thể đã nhận segment về sau nhưng thiếu khoảng trước | SACK blocks, packet ordering hai phía |
| Wireshark gắn retransmission trong PCAP có capture drop | Có thể capture đã bỏ frame gốc/ACK, khiến suy luận lệch | Capture interface drop stats, capture khác |
| Hai điểm đo thấy “duplicate” do mirror/SPAN | Capture setup có thể nhân đôi cùng packet | NIC direction, timestamp/TTL/TCP options, tap topology |

Không phải mọi lần retransmit đều do physical link hỏng; có thể do **congestion, queue drops, path asymmetry, MTU/PMTU, firewall drops, receiver processing, hoặc ACK loss**. Cần xác định packet nào được nhận ở đầu kia.

### 10.3. TCP retransmission không bằng HTTP retry

Nếu TCP gửi lại cùng sequence bytes, ứng dụng phía trên thường không tạo **HTTP request mới** vì TCP cung cấp byte stream tin cậy cho connection đó. Ngược lại một HTTP client có thể retry toàn request qua **connection mới**, có request ID khác và TCP sequence space hoàn toàn mới. Đừng gom HTTP retry vào TCP retransmission; cần app/proxy logs và HTTP idempotency để đánh giá có gây side effects không.

### 10.4. SYN retransmission phân biệt với data retransmission

**SYN retransmission** trước khi handshake xong gợi ý vấn đề ở kết nối, không phải app payload. **Data retransmission** xảy ra sau khi established, có thể kèm congestion, loss hoặc receiver window issues. Một TCP reset sau retransmission có thể do idle timeout, app process đóng, proxy/firewall hoặc abort; cần trình tự đầy đủ.

## 11. Duplicate ACK, SACK, Out-of-Order và loss recovery

### 11.1. ACK tích lũy đứng lại khi có gap

Giả sử client gửi ba đoạn:

~~~text
Segment A: Seq=1001, TCP Len=100 -> bytes 1001..1100
Segment B: Seq=1101, TCP Len=100 -> bytes 1101..1200 [mất trên đường]
Segment C: Seq=1201, TCP Len=100 -> bytes 1201..1300 [receiver nhận]

Receiver:
  ACK=1101 sau A
  ACK=1101 tiếp theo khi nhận C nhưng thiếu B
  (Có thể đính kèm SACK block cho bytes 1201..1300)
Sender:
  Retransmit Seq=1101, Len=100 khi recovery được kích hoạt
Receiver:
  ACK=1301 sau khi gap được lấp đầy
~~~

`ACK=1101` là byte tiếp theo mong đợi, không phải ACK cho riêng gói C. Trong SACK, block thường biểu diễn khoảng sequence theo cặp left edge/right edge, cần đọc đúng semantics; đừng coi SACK là ACK tích lũy cho toàn bộ dữ liệu.

### 11.2. “Duplicate ACK” không phải bản sao packet bị lỗi

Wireshark `[TCP Dup ACK]` chỉ ra mô hình ACK không tiến như mong đợi theo heuristic. Nó có thể do segment bị mất, **out-of-order arrival**, reordering trên ECMP, receiver window update, capture thiếu frames hoặc các biến thể TCP/ACK policy. Không kết luận hỏng cáp chỉ vì nhiều Dup ACK.

**SACK Permitted** được thương lượng trong handshake hỗ trợ diễn giải SACK. Nếu capture bắt đầu giữa connection và không thấy SYN options, kết luận về “SACK bị tắt” là thiếu cơ sở.

### 11.3. Out-of-Order không chứng minh packet loss

Hai TCP segments có thể tới capture không theo thứ tự sequence do load balancing, path reordering, parallel queues, offload hoặc capture timestamps. Nếu receiver cuối vẫn nhận đủ và ACK tiến đều, không nhất thiết mất dữ liệu hay có lỗi người dùng.

Một Wireshark trace tại server cho thấy packet C đến trước B nhưng ở client packet B/C xuất đúng thứ tự là bằng chứng **reordering trên đường hoặc trong capture path**, chưa đủ phân biệt chính xác điểm nếu không có thêm vantage.

### 11.4. Phân biệt fast retransmit và timeout

Fast retransmit/recovery thường được kích hoạt bởi tín hiệu ACK/SACK về gap, không cần chờ RTO; timer retransmit xảy ra khi không có đủ bằng chứng nhận. Các thuật toán TCP congestion control/recovery hiện đại khác nhau (ví dụ SACK/RACK/TLP hoặc các triển khai khác), do đó tên Wireshark heuristic không luôn mô tả đúng thuật toán đang dùng của sender.

Để báo cáo, mô tả **“Sender phát lại Seq=1101 sau các ACK=1101/SACK tương ứng”** tốt hơn khẳng định “kernel chắc dùng Reno fast retransmit” khi không có kernel telemetry.

## 12. Receive window, Zero Window và flow control

### 12.1. Receive window khác congestion window

- **Advertised receive window**: receiver báo sender có bao nhiêu bytes có thể nhận thêm trong buffer, phụ thuộc receive window scaling.
- **Congestion window (cwnd)**: giới hạn sender do TCP congestion control quản lý; **không được gửi trực tiếp dưới dạng một field TCP window** trong mọi packet.
- **Sender flight size**: bytes đã gửi nhưng chưa ACK; có thể bị giới hạn bởi min(cwnd, receive window) và các điều kiện khác.

Nếu Wireshark hiển thị `Window size value` hoặc `Calculated window size`, xác định window scale đã được thương lượng và hướng receiver đang quảng cáo. Không đọc raw 16-bit window như hiệu lực cuối nếu scaling có mặt.

### 12.2. Zero Window có thể là ứng dụng nhận đọc chậm

~~~text
S -> C: ACK Ack=1501 Win=0   (S receiver tạm không nhận thêm)
C -> S: Zero Window Probe    (kiểm tra khi nào window mở)
S -> C: Window Update Win>0
C -> S: Tiếp tục gửi data
~~~

Đây là mô tả logic; TCP zero-window probes có nhiều cách hiện thực (có thể dùng segment 1 byte/sequence đặc biệt) và không phải mọi gói đều được Wireshark gắn nhãn giống nhau. Một receiver quảng cáo window 0 kéo dài có thể do application không đọc socket, process bị pause, CPU/storage/DB saturation hoặc buffer policy; không quy lỗi đầu tiên cho dây mạng.

### 12.3. Zero Window vs ZeroWindowProbe và Window Full

- `tcp.analysis.zero_window` gợi ý receiver quảng cáo cửa sổ bằng 0.
- `tcp.analysis.zero_window_probe` gợi ý sender đang thử lại khi cửa sổ còn đóng.
- `tcp.analysis.window_full` gợi ý sender đã tiêu thụ advertised window trong điều kiện Wireshark suy ra, không nhất thiết là packet loss.
- `tcp.analysis.window_update` cho thấy receiver mở rộng window, thường không có payload.

**Bước tiếp:** xem receiver CPU/memory, socket receive queues, application read patterns và backend logs. Nếu window có lại ngay rồi throughput phục hồi, đó có thể là một pha flow control bình thường. Một sample ngắn không cho phép kết luận ứng dụng “treo vĩnh viễn”.

## 13. Kết thúc bằng FIN: đóng theo từng chiều, không nhất thiết bốn packets

### 13.1. TCP hỗ trợ half-close

Một phía có thể gửi FIN để báo **không còn gửi thêm bytes** nhưng vẫn nhận bytes từ phía kia. Vì vậy:

- Client gửi FIN không đồng nghĩa server lập tức đóng toàn connection.
- Server có thể ACK FIN, xử lý dữ liệu còn tồn và trả response trước khi gửi FIN của nó.
- FIN của mỗi chiều tiêu thụ **một sequence number**, ACK thường xác nhận FIN bằng `seq+1`.
- FIN và ACK hoặc data có thể piggyback; các trường hợp đóng gần đồng thời có thể ít/hơn bốn packets.

### 13.2. Tính Seq/Ack khi close

Tiếp tục trace ở trên với client đã gửi 120 B (`Seq=1001 Len=120`) và server gửi 220 B từ `Seq=7001`.

| # | Hướng | Flags | Seq | Ack | Len | Giải thích |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 6 | S→C | ACK + data | 7001 | 1121 | 220 | Server gửi response bytes 7001–7220 |
| 7 | C→S | ACK | 1121 | 7221 | 0 | Client nhận đủ 220 B |
| 8 | C→S | FIN, ACK | 1121 | 7221 | 0 | Client đóng chiều gửi |
| 9 | S→C | ACK | 7221 | 1122 | 0 | Server ACK FIN của client |
| 10 | S→C | FIN, ACK | 7221 | 1122 | 0 | Server đóng chiều gửi |
| 11 | C→S | ACK | 1122 | 7222 | 0 | Client ACK FIN của server |

Trong trace lý tưởng này, `Ack=1122` xác nhận cả 120 bytes dữ liệu và FIN của client; `Ack=7222` xác nhận 220 bytes response và FIN server. Nếu có data mới giữa hai FIN, số thứ tự sẽ khác. Một ACK có thể piggyback lên FIN nên thứ tự/số gói biến đổi.

### 13.3. TIME_WAIT không phải cờ TCP trên wire

Khi đóng graceful, phía **active closer** thông thường có thể đi vào `TIME_WAIT` để xử lý delayed segments và bảo vệ dùng lại cùng tuple; thời gian và biến thể trạng thái phụ thuộc OS/điều kiện. `TIME_WAIT` là **trạng thái local TCP socket**, không có packet “TIME_WAIT flag”.

Wireshark nhìn thấy FIN/ACK cuối nhưng không tự chứng minh kernel đã giữ TIME_WAIT bao lâu. Muốn kiểm tra, dùng `ss -tan state time-wait` (Linux) hoặc công cụ OS thích hợp, ghép đúng 5-tuple/timestamp. Đừng chỉnh kernel timeout/TIME_WAIT theo phỏng đoán khi thấy nhiều connections gần đóng.

### 13.4. FIN thường là đóng có kiểm soát, nhưng chưa chắc nghiệp vụ thành công

Một TCP stream có FIN đầy đủ có thể vẫn chứa HTTP 500, response bị truncate ở tầng ứng dụng, hoặc TLS close_notify không được gửi đúng theo giao thức. Đánh giá cả **TCP closure và kết quả L7**. “Thấy FIN” chỉ cho thấy tiến trình kết thúc chiều gửi, không chứng minh transaction đã commit hoặc response JSON hợp lệ.

## 14. RST: kết thúc đột ngột và nguồn reset

### 14.1. RST ở giai đoạn kết nối

Nếu client gửi SYN tới một port không có listener, host nhận SYN có thể trả:

~~~text
C -> S SYN, Seq=1000
S -> C RST,ACK, Ack=1001
~~~

Điều này thường tương ứng “connection refused”, nhưng một firewall/middlebox cũng có thể chủ động tạo TCP RST để reject; phải xác định **nguồn packet thật**, TTL/hop/path (chỉ là manh mối), capture và firewall logs. Không suy “ứng dụng server gửi RST” chỉ vì source IP trên packet là địa chỉ của server: thiết bị trung gian có thể tạo packet mô phỏng/masquerade theo policy.

### 14.2. RST giữa stream

~~~text
TCP established
C -> S HTTP request / TLS application data
S -> C RST, Seq=...
Client: connection reset by peer
~~~

Có thể do application crash/abortive close, kernel resource, proxy timeout, firewall session policy, TLS/protocol mismatch hoặc load balancer draining. Một RST không mặc định là “server lỗi” nếu capture ở chặng có NAT/proxy; yêu cầu timestamp, selected upstream, app/backend logs, OS socket state và 5-tuple.

### 14.3. RST không đồng nghĩa FIN

| FIN | RST |
| --- | --- |
| Báo không gửi thêm dữ liệu theo một chiều | Báo abort/reset connection |
| Có thể vẫn nhận bytes sau FIN (half-close) | Thường khiến peer socket kết thúc với lỗi hoặc bị reset |
| FIN tiêu thụ 1 sequence number | RST không tự tiêu thụ data sequence space như FIN |
| Có cơ chế ACK FIN và trạng thái close | Không có handshake FIN đôi chiều graceful |
| Thường dùng khi shutdown orderly | Có thể do lỗi ứng dụng, firewall, protocol/timeout hoặc deliberate abort |

Cần xem đầy đủ bối cảnh. Một ứng dụng có thể đóng TCP bằng FIN dù response HTTP là lỗi; và một client có thể gửi RST vì chính nó hủy request, không phải backend reset từ xa.

## 15. Keep-alive, idle timeout và connections lâu dài

### 15.1. Ba thứ hay bị gọi chung “keep-alive”

- **TCP keepalive**: probes ở transport để phát hiện peer/path đã chết trên connection idle; thường được bật và điều chỉnh bởi OS/application.
- **HTTP/1.1 persistent connection**: tái sử dụng TCP connection cho nhiều HTTP requests, không đồng nghĩa với TCP keepalive probes.
- **HTTP/2/gRPC keepalive/PING**: protocol-level frames/strategies kiểm tra connection hoặc giữ nó hoạt động; khác TCP keepalive.

Một gateway có idle timeout 60 s có thể đóng connection khi không có traffic mà nó coi là hoạt động, trong khi client giữ pool tới 5 phút. Nhưng hành vi phụ thuộc **provider, tầng giao thức, proxy settings và loại gói được tính là hoạt động**. Không lấy ví dụ 60 s làm mặc định.

### 15.2. Timeline lỗi stale connection

~~~text
t=0 s   Client và proxy có TCP ESTABLISHED; request 1 -> 200.
t=65 s  Firewall/proxy idle timeout; state bị xóa hoặc FIN/RST phát ra.
t=70 s  Client cố dùng connection cũ gửi request 2.
        Có thể nhận RST, timeout, lỗi broken pipe hoặc retry qua connection mới.
t=71 s  New TCP connection -> request 2 có thể thành công.
~~~

Đây là mô hình minh họa. Kiểm tra packet capture có FIN/RST thật hay chỉ flow state biến mất mà không báo, log idle timeout, TCP retransmissions, HTTP connection reuse và client retry policy. Nếu proxy tạo TCP connection upstream riêng, idle timeout có thể ở **client→proxy** hoặc **proxy→backend**, hai chặng hoàn toàn khác.

### 15.3. NAT/firewall state không thể suy từ PCAP một phía

Nếu client gửi data sau idle nhưng không nhận ACK, có thể NAT mapping hết hạn, firewall drop, backend không còn listen hoặc tuyến bị lỗi. Cần logs tại enforcement point, 5-tuple sau translation và capture server. Đừng tăng mọi timeout network toàn hệ thống chỉ vì một stream idle 70 s; xác minh đúng rule/session state và mức tải.
## 16. Tách TCP handshake khỏi TLS, HTTP và gRPC

Một HTTPS request thường có **TCP SYN/SYN-ACK/ACK**, sau đó TLS ClientHello/ServerHello và các handshake messages, rồi mới có dữ liệu HTTP mã hóa. Thành công ở giai đoạn TCP không chứng minh TLS certificate hợp lệ, và TLS thành công không chứng minh endpoint trả nội dung đúng.

~~~mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as TLS/HTTP edge
    C->>S: SYN
    S-->>C: SYN+ACK
    C->>S: ACK
    C->>S: TCP data chứa TLS ClientHello
    S-->>C: TLS handshake response
    Note over C,S: TLS thiết lập channel mã hóa
    C->>S: Encrypted HTTP request
    S-->>C: Encrypted HTTP response
    C->>S: FIN hoặc tiếp tục keep-alive
~~~

Sơ đồ đơn giản hóa: TLS 1.3 có handshake flights, resumption và có thể coalescing một số writes. Một TCP ACK xác nhận **bytes của TLS ClientHello** chỉ nghĩa TCP stack peer đã nhận liên tục các bytes đó; nó không bảo đảm TLS process đã xử lý xong.

**Nếu ClientHello không có phản hồi**, xem bytes đã được ACK chưa, SYN/TCP established có thực không, TLS alert/RST có xuất hiện không, và capture của server/proxy có thấy những bytes này không. Nguyên nhân có thể là firewall/TLS inspection, TLS server overload, SNI, certificate, ALPN, network return path hoặc PCAP thiếu segments.

**TLS close_notify khác TCP FIN.** FIN cho biết đóng chiều gửi TCP, không tự chứng minh TLS shutdown orderly; với TLS mã hóa, Wireshark không nhất thiết hiển thị được close_notify nếu không có phương pháp giải mã được cho phép.

**HTTP/2/gRPC:** nhiều HTTP/2 logical streams có thể chạy trên **một TCP connection**. Một HTTP/2 `RST_STREAM` không phải TCP RST. gRPC dùng `grpc-status` trong trailers, nên HTTP/2 `:status 200` chưa có nghĩa RPC thành công. Một HTTP/2 stream dài có thể có nhiều segments/retransmissions mà vẫn là cùng một TCP stream.

**HTTP/3/QUIC:** chạy trên UDP, không có TCP SYN/SYN-ACK/FIN của chính HTTP/3 session. Nếu browser đang dùng HTTP/3, lọc `tcp.stream` có thể chỉ thấy fallback chứ không thấy traffic chính. Cần kiểm tra giao thức thực qua browser/network logs và QUIC capture.

## 17. Những giới hạn capture làm đổi nhận định

### 17.1. Không có SYN trong PCAP chưa chắc thiếu bắt tay

Capture bắt đầu sau khi TCP established sẽ không có SYN, không có ISN/options và có thể làm window scaling hoặc relative Seq thiếu cơ sở. Một Wireshark `Previous segment not captured` có thể do **bản ghi PCAP thiếu gói**, không tự chứng minh gói bị drop trên mạng thật.

### 17.2. NIC offload và checksum

TSO/GSO, GRO/LRO và checksum offload có thể làm PCAP bắt trên host thấy TCP “segment” lớn hơn wire MTU hoặc checksum chưa hoàn tất, đôi khi bị Wireshark báo bad checksum. Trước khi quy packet corruption, kiểm tra interface, chiều capture và offload state; nếu thực sự cần, tạo phép thử có phê duyệt hoặc so capture phía ngoài host. Không tắt offload toàn production chỉ để Wireshark không báo warning.

### 17.3. SPAN/TAP/mirror và đồng hồ

Mirroring có thể oversubscribe, làm rơi packet hoặc thu trùng gói từ hai directions. NTP/clock offset giữa client và server làm so timestamp tuyệt đối sai. Chỉ báo one-way delay chính xác khi đồng hồ có bằng chứng đồng bộ; nếu không, dùng cùng-point RTT và quan sát thứ tự Seq/Ack.

### 17.4. TCP proxy chấm dứt và tạo hai connections

Một L7 reverse proxy có **client→proxy** TCP connection và **proxy→backend** TCP connection, mỗi chặng có source port, ISN, window, Seq/Ack khác nhau. Không so trực tiếp Seq=1001 ở client với Seq=1001 ở backend như cùng flow. Ghép bằng request ID, proxy upstream logs, timestamp và thông tin NAT/proxy.

## 18. Trace hoàn chỉnh để tính Seq/Ack

### 18.1. Tình huống giả lập

~~~text
Client C = 198.51.100.10:53214
Server S = 203.0.113.20:8080
Client ISN=1000, Server ISN=7000
Client gửi 120 B, Server trả 220 B.
Không retransmission, SYN/FIN không mang data.
~~~

| # | Thời gian | Hướng | Flags | Seq | Ack | TCP Len | Kết quả |
| --- | ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | 0.000s | C→S | SYN | 1000 | — | 0 | Mở |
| 2 | 0.025s | S→C | SYN, ACK | 7000 | 1001 | 0 | Phản hồi |
| 3 | 0.026s | C→S | ACK | 1001 | 7001 | 0 | Established |
| 4 | 0.031s | C→S | ACK, data | 1001 | 7001 | 120 | Request bytes |
| 5 | 0.056s | S→C | ACK | 7001 | 1121 | 0 | Nhận request bytes |
| 6 | 0.071s | S→C | ACK, data | 7001 | 1121 | 220 | Response bytes |
| 7 | 0.096s | C→S | ACK | 1121 | 7221 | 0 | Nhận response bytes |
| 8 | 0.100s | C→S | FIN, ACK | 1121 | 7221 | 0 | Client half-close |
| 9 | 0.125s | S→C | ACK | 7221 | 1122 | 0 | ACK client FIN |
| 10 | 0.130s | S→C | FIN, ACK | 7221 | 1122 | 0 | Server half-close |
| 11 | 0.155s | C→S | ACK | 1122 | 7222 | 0 | ACK server FIN |

Cách tính:

- SYN C tại 1000 chiếm 1 → client data đầu Seq=1001.
- 120 bytes gửi từ 1001 → server ACK=1121.
- SYN S tại 7000 chiếm 1 → server data đầu Seq=7001.
- 220 bytes gửi từ 7001 → client ACK=7221.
- Client FIN Seq=1121 chiếm 1 → S ACK=1122.
- Server FIN Seq=7221 chiếm 1 → C ACK=7222.

Đây là trace **lý tưởng hóa**, không phải PCAP có thật. Wireshark khi bật relative sequence numbers có thể hiển thị SYN Seq=0, SYN-ACK Seq=0, ACK=1. Phải ghi kiểu hiển thị khi báo cáo hoặc ghép hai captures.

**Câu hỏi quan trọng:** server ACK=1121 có nghĩa đã xử lý xong request chưa? **Không**. Nó chỉ xác nhận dải bytes TCP được nhận liên tục, không xác nhận transaction tầng ứng dụng. Client FIN ở #8 có nghĩa server không thể gửi thêm? **Không**; TCP có half-close.

## 19. Quy trình phân tích theo ba pha và kết quả ứng dụng

1. **Xác định triệu chứng/vantage:** client nào, UTC, DNS IP, hostname, port, NAT/proxy, timeout, request ID, capture interface và tỷ lệ tái hiện.
2. **Chọn đúng stream:** filter theo 5-tuple và `tcp.stream`; không trộn hai HTTP retries có source port khác.
3. **Pha bắt tay:** SYN→SYN-ACK→ACK, timestamps, options, SYN retransmission/RST; nếu thiếu một chặng thì cần capture/log bên kia.
4. **Pha dữ liệu:** TCP Len/Seq/Ack từng hướng; gaps, duplicate ACK/SACK, retransmission, window và ứng dụng im lặng.
5. **Pha TLS/L7:** ClientHello, ServerHello/alert, SNI/ALPN/certificate, HTTP status/body hoặc gRPC trailers theo quyền có sẵn.
6. **Pha đóng:** ai gửi FIN/RST đầu tiên, Seq/Ack xác nhận FIN, thời gian từ payload cuối, có idle timeout hoặc client cancellation không.
7. **Đối chiếu nhiều điểm đo:** packet qua client/router/firewall/server; giữ NAT translation và clock offset rõ.
8. **Đề xuất thay đổi hẹp:** sửa đúng chặng đã chứng minh; có baseline, canary và rollback, xác minh same-flow TCP lẫn kết quả ứng dụng.

Không coi “Wireshark báo có retransmission” là chẩn đoán hoàn chỉnh. Một báo cáo tốt ghi **packet #, timestamp, src/dst, Seq/Ack/Len, cờ và hành vi đối ứng**, rồi giải thích giới hạn.

## 20. Ghép PCAP hai phía: kiểm tra đường đi và đường về

### 20.1. SYN rời client, không tới server

~~~text
Client: SYN lúc 09:42:11.000, retransmit 09:42:12.0 và 09:42:14.0.
Server: không thấy SYN tương ứng trong cùng cửa sổ sau khi xét NAT.
~~~

Gợi ý drop trước server hoặc capture thiếu; cần rule/flow logs trên firewall/router và một điểm đo trung gian để xác định vị trí. Không tự khẳng định firewall F chặn khi chưa có matched deny.

### 20.2. SYN tới server, SYN-ACK không về client

~~~text
Server: thấy SYN, gửi SYN-ACK.
Client: thấy SYN rời nguồn, không thấy SYN-ACK trở lại.
~~~

Điều tra **return path, NAT mapping, asymmetric routing, ACL ingress, stateful firewall**. Không “mở mọi cổng tạm” làm phép thử nếu chưa xác định lớp policy.

### 20.3. TCP proxy ACK rồi backend chưa nhận request

Nếu client capture cho thấy bytes đã được ACK, nhưng backend app chưa có log, một reverse proxy có thể đã ACK ở TCP phía client nhưng vẫn chưa gửi/hoàn tất request trên TCP phía backend. Phải so **hai TCP streams khác nhau** và proxy selected-upstream logs, không kéo dài kết luận từ một ACK phía client tới backend.

### 20.4. Đồng hồ lệch làm số đo delay sai

Client timestamp 09:42:11.000, server timestamp 09:42:11.070 không tự chứng minh one-way delay 70 ms nếu clocks chưa đồng bộ. Dùng NTP/PTP offset evidence hoặc báo interval quan sát tại **cùng một** capture point.

## 21. Statistics và Expert Information là gợi ý, không phải phán quyết

**Statistics → Conversations/Endpoints** giúp tìm TCP flows theo số packets, bytes, duration. **Analyze → Expert Information** hiển thị warnings/anomalies do Wireshark nhận diện. **TCP Stream Graphs** (Time-Sequence, Throughput, RTT tùy version) giúp phát hiện stall/retransmissions và window patterns.

Nhưng:

- Một đoạn không tăng sequence number có thể vì **ứng dụng chưa gửi bytes**, không hẳn do mạng mất gói.
- RTT graph suy từ ACK cùng vantage, không là đo chính xác một chiều.
- Wireshark có thể gắn `Retransmission`/`Out-of-Order` sai ngữ nghĩa khi PCAP thiếu một chiều hoặc NIC offload.
- Số packets nhiều không đồng nghĩa số HTTP requests nhiều, đặc biệt HTTP/2/gRPC.

Sau khi thấy Expert Info, hãy mở **stream đầy đủ**, xem packet trước/sau, tính Seq/Ack và ghép app/server logs.

## 22. Bộ lọc điều tra theo pha

~~~wireshark
# Bắt tay (display filter của Wireshark; # chỉ là nhãn giải thích nếu dán phải bỏ).
tcp.stream == 7 && tcp.flags.syn == 1
tcp.stream == 7 && tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.stream == 7 && tcp.flags.syn == 1 && tcp.flags.ack == 1

# Dữ liệu và các TCP analysis heuristics
tcp.stream == 7 && tcp.len > 0
tcp.stream == 7 && tcp.analysis.retransmission
tcp.stream == 7 && tcp.analysis.duplicate_ack
tcp.stream == 7 && tcp.analysis.out_of_order
tcp.stream == 7 && tcp.analysis.zero_window

# Đóng
tcp.stream == 7 && tcp.flags.fin == 1
tcp.stream == 7 && tcp.flags.reset == 1
tcp.stream == 7 && (tcp.flags.fin == 1 || tcp.flags.reset == 1)
~~~

**Ghi chú về cú pháp:** Các dòng bắt đầu bằng `#` là chú thích trong tài liệu, **không dán chúng vào ô Display Filter**. Không phải dòng nào cũng phù hợp với mọi capture; trường `tcp.analysis.*` do Wireshark suy luận, có thể không xuất hiện khi thiếu dữ liệu. Tập trung một stream trước; mỗi lần tìm nhãn đáng chú ý hãy bỏ filter hẹp để xem bối cảnh.

Capture filter cho lần thu kế tiếp dùng BPF, ví dụ `tcp and host 203.0.113.20 and port 443` hoặc `ip6 and tcp port 443`, **không** dùng `tcp.stream` trong capture filter. Không lọc quá hẹp làm mất DNS/ICMP/ICMPv6 PMTU hoặc traffic proxy chặng khác.

## 23. Ma trận chẩn đoán theo trình tự quan sát

| Trace quan sát | Kết luận có thể | Phép kiểm tra bổ sung |
| --- | --- | --- |
| SYN retrans, không SYN-ACK | Client không nhận phản hồi handshake | Server capture, NAT, route, firewall |
| SYN tới server, SYN-ACK không tới client | Có thể lỗi đường về | Reverse route/NAT/stateful ACL |
| SYN→RST,ACK tức thì | Một điểm từ chối TCP | Listener, RST source, firewall REJECT |
| SYN-ACK lặp lại, thiếu ACK cuối | Server không thấy ACK client | Client capture và path ACK |
| Handshake xong, không data | App chưa gửi hoặc capture thiếu | App logs, socket writes |
| TLS ClientHello đã ACK, không TLS reply | TCP nhận bytes nhưng TLS chưa đáp | TLS listener/server logs/policy |
| Retransmission, ACK không tiến | Segment/ACK loss hoặc path/capture vấn đề | SACK/sequence, PCAP receiver |
| Dup ACK + SACK gap | Receiver nhận out-of-order | Gap location, fast recovery |
| Zero window kéo dài | Receiver backpressure | Receive queues và app read |
| ACK request đầy đủ, server im lặng | Có thể app/dependency chậm | Thread pools, DB, logs |
| FIN hai phía, ACK đầy đủ | TCP đóng graceful | L7 result, TLS close, TIME_WAIT |
| RST sau idle/data | Abort/cancel/timeout/middlebox | RST source và connection logs |
| Không có FIN/RST trong PCAP | Chưa quan sát close | Capture duration/socket state |
| HTTP 200 nhưng grpc-status lỗi | TCP/HTTP chưa đủ | gRPC trailers/method |
| Browser dùng HTTP/3 | Có thể không có TCP trace chính | QUIC/UDP capture, browser protocol |
## 24. Tình huống A — SYN retransmission, không có SYN-ACK

**Bối cảnh giả định:** từ client `198.51.100.10:53214` tới API `203.0.113.20:443`, ứng dụng báo connect timeout. DNS A đã resolve đúng địa chỉ đích, nhưng chưa biết TCP handshake có hoàn thành không.

**Trace tại client:**

~~~text
0.000  C -> S  SYN      Seq=1000, Win=64240, MSS=1460
1.012  C -> S  SYN      Seq=1000, [SYN retransmission]
3.046  C -> S  SYN      Seq=1000, [SYN retransmission]
8.000  App timeout
~~~

**Điều quan sát được:** client gửi ít nhất ba SYN cùng dải sequence, **không quan sát SYN-ACK** trong PCAP client. Chưa có bằng chứng TLS hoặc HTTP bắt đầu. Không suy “cáp lỗi” từ nhãn `Retransmission`.

**Giả thuyết cần kiểm:** không có route/ACL cho flow, firewall drop, backend không có listener nhưng có policy DROP, NAT mapping sai, return SYN-ACK bị mất, hoặc PCAP ở client chưa thu đủ chiều về.

**Phép đối chứng:** đồng bộ cửa sổ, capture phía server và xem firewall verdict. Nếu server **không thấy SYN** sau khi xác nhận capture đúng interface/tuple thì khoanh vùng đường đi. Nếu server thấy SYN và trả SYN-ACK, điều tra **đường về**.

**Biện pháp không nên làm:** mở mọi cổng firewall hoặc tăng `connect timeout` gấp 10 lần mà chưa biết SYN dừng đâu.

## 25. Tình huống B — SYN-ACK bị chặn trên đường về

**Bối cảnh giả định:** client ở zone A gọi backend ở zone B. Hai firewall có routing bất đối xứng.

**Trace quan sát:**

~~~text
Client pcap:
  C -> S SYN       t=0.000
  C -> S SYN again t=1.000
  Không thấy SYN-ACK

Server pcap:
  SYN đến          t=0.0 (clock server khác)
  S -> C SYN,ACK   sau khi nhận SYN

Firewall F2 logs:
  state=INVALID/out_of_state, action=DROP, tuple đã qua NAT
~~~

**Nhận định:** server TCP stack đã nhận SYN và gửi SYN-ACK; response không quay tới client trong quan sát. Firewall F2 có matched drop trên tuple phù hợp là bằng chứng gợi ý **stateful inspection/return path**. Không dùng chênh timestamp hai PCAP chưa đồng bộ làm RTT.

**Cần kiểm:** route đi/route về, SNAT/DNAT, ECMP, state/session sync của F1/F2 và nơi đặt ACL stateless. Một security group stateful và NACL stateless có semantics khác nhau; không tự mở inbound toàn ephemeral port range.

**Xác minh:** cùng client source kết nối mới, cả ba bước handshake đều có trong client/server trace, TLS/HTTP thành công và policy ngoài phạm vi không bị nới.

## 26. Tình huống C — RST tức thì và “Connection refused”

**Bối cảnh giả định:** từ client đi tới `203.0.113.20:8443`. Ứng dụng báo “connection refused” nhanh, khác timeout dài.

~~~text
0.000 C -> S SYN      Seq=34560
0.013 S -> C RST,ACK  Ack=34561
~~~

**Giải thích:** một điểm đã chủ động từ chối TCP attempt. Có thể port 8443 không có listener, host firewall REJECT, load balancer không có endpoint hoặc middlebox sinh RST.

**Không thể suy chỉ từ source IP:** RST trên wire mang địa chỉ S nhưng có thể do firewall/proxy tạo thay, nên cần kiểm tra RST TTL/hop như manh mối, packet capture tại server, listener `ss -lntp` và matched firewall rule.

**Đối chứng:** TCP/443 có thể hoạt động, 8443 không; hãy kiểm tra service thực lắng nghe port nào và VIP/route chính xác trước khi mở firewall. Nếu RST phát từ application server vì port đóng, sửa listener/port mapping phù hợp, không tăng connect timeout.

## 27. Tình huống D — TCP bắt tay tốt nhưng TLS ClientHello chờ lâu

**Bối cảnh giả định:** HTTPS mới deploy certificate ở một edge. Client báo timeout trong TLS handshake, còn `nc -vz <ip> 443` báo TCP connect thành công.

**Trace mẫu:**

~~~text
0.000 C -> S SYN
0.028 S -> C SYN,ACK
0.029 C -> S ACK
0.035 C -> S TCP data (TLS ClientHello) Seq=1001 Len=420
0.064 S -> C ACK Ack=1421
... không thấy TLS ServerHello hoặc TLS Alert trong PCAP client ...
8.000 Client timeout
~~~

**Bằng chứng:** TCP handshake hoàn thành, TCP phía server/edge đã ACK 420 bytes ClientHello, nhưng client không nhận TLS response trong khoảng quan sát. **ACK không chứng minh TLS application đã xử lý ClientHello.**

**Điều tra tiếp:** TLS SNI, certificate/trust, ALPN, gateway TLS inspection, accept queue, app TLS logs, server CPU và TLS error counters. Nếu edge là TLS termination, origin không cần nhận ClientHello trực tiếp. Một capture ở backend không thấy ClientHello có thể hoàn toàn bình thường.

**Xác minh:** TLS handshake và hostname verification thành công, HTTP/gRPC thực trả kết quả đúng. Không tiếp tục chỉnh DNS/TCP firewall khi lỗi đã ở TLS termination/policy cụ thể.

## 28. Tình huống E — Data retransmission, duplicate ACK và SACK gap

**Bối cảnh giả định:** TCP established, ứng dụng upload dữ liệu qua kết nối dài, throughput giảm. Capture cho thấy các đoạn seq và ACK:

~~~text
C -> S Seq=1001 Len=100  [A]
S -> C Ack=1101
C -> S Seq=1101 Len=100  [B]
C -> S Seq=1201 Len=100  [C]
S -> C Ack=1101, SACK: [1201..1301]  (nếu hỗ trợ)
C -> S Seq=1101 Len=100  [retransmit B]
S -> C Ack=1301
~~~

**Phân tích:** khi receiver nhận C nhưng thiếu B, cumulative ACK đứng lại ở 1101, SACK có thể báo C đã tới. Sender gửi lại B và ACK tiến 1301. Điều này **ủng hộ có gap ở dải bytes B**. Nhưng một capture tại sender không cho biết B đã mất trên đường hay receiver/capture bỏ sót packet.

**Kiểm chứng:** capture tại server xem B có đến trước hay không; kiểm tra drops trên NIC/switch, congestion queue, policing, MTU và ACK/SACK timing. Đừng coi mọi duplicate ACK là bằng chứng physical cable lỗi hoặc cấu hình TCP buffer sai.

**Xác minh:** khi sửa đúng chặng, retrans rate giảm, throughput/latency trở về kỳ vọng dưới cùng tải và HTTP upload application response đúng.

## 29. Tình huống F — Zero Window do receiver không đọc kịp

**Bối cảnh giả định:** client upload file lớn tới server. Có nhiều đoạn `Zero Window` và `Zero Window Probe`, nhưng không có packet loss rõ ràng. Server đang bận ghi storage/DB, application đọc socket chậm.

~~~text
C -> S  Data Len=1200
S -> C  ACK, advertised receive window=0
C -> S  Zero Window Probe (theo implementation)
S -> C  ACK, window=0
... vài giây ...
S -> C  Window Update, window>0
C -> S  Data tiếp tục
~~~

**Giải thích:** receive flow control ngăn sender tràn buffer của server. Nó có thể là backpressure hợp lệ hoặc ứng dụng bị nghẽn. Không quy “mất mạng” chỉ vì thông lượng dừng. Xác minh window scaling đã được thương lượng trong SYN, tránh đọc sai window raw.

**Điều tra:** `ss -tin`/socket receive queue trên server (nếu quyền), app thread/event loop, disk/DB latency, CPU/memory và thời gian receiver mở window trở lại. Tách **zero receive window** khỏi congestion window: cwnd không được đọc trực tiếp từ advertised TCP Window field.

**Xác minh:** server đọc dữ liệu kịp hơn, Zero Window durations giảm khi cùng workload, request thành công; không tăng toàn bộ OS buffer limits bằng phỏng đoán.

## 30. Tình huống G — FIN half-close và response đến sau

**Bối cảnh giả định:** một client gửi hết request rồi đóng chiều ghi với `shutdown(SHUT_WR)`; server vẫn trả response trước khi đóng chiều của mình. Người đọc capture thấy client FIN trước response và tưởng “client hủy request”.

~~~text
C -> S Data Len=120, ACK
C -> S FIN,ACK Seq=1121
S -> C ACK Ack=1122
S -> C Data Len=220, ACK
C -> S ACK Ack=7221
S -> C FIN,ACK Seq=7221
C -> S ACK Ack=7222
~~~

**Phân tích:** FIN ở client chỉ tuyên bố “tôi không gửi thêm bytes”, không ngăn server gửi data. Đây là **half-close hợp lệ** với những ứng dụng/protocol có hợp đồng như vậy. Nếu server gửi response trước/đúng sequence và kết thúc graceful, không được gọi FIN client là RST.

**Cẩn trọng:** HTTP/1.1 keep-alive và nhiều frameworks không dùng shutdown half-close theo mẫu này; thực hành trên lab có hợp đồng phù hợp, không suy mọi HTTPS client FIN sớm đều bình thường.

**Xác minh:** so TCP close semantics với app protocol, response length/schema và logs; nếu app báo lỗi, root cause có thể là giao thức không hỗ trợ half-close chứ không phải packet loss.

## 31. Tình huống H — Connection idle bị reset sau một khoảng

**Bối cảnh giả định:** API gateway idle timeout ngắn hơn pool keep-alive của client. Một request đầu thành công, sau khi để idle vài phút, request tiếp theo trên socket cũ bị RST/timeout; retry trên connection mới thành công.

**Trace mẫu:**

~~~text
t=0 s   C <-> G TCP established, GET -> HTTP 200
t=65 s  Gateway/proxy/firewall có thể expire state hoặc gửi FIN/RST
t=70 s  C -> G encrypted request trên connection cũ
        C nhận RST hoặc data retransmissions không ACK
t=71 s  New TCP handshake -> GET -> HTTP 200
~~~

**Diễn giải:** TCP idle, HTTP keep-alive và gRPC/HTTP2 PING là các cơ chế khác nhau. Một firewall có thể xóa state mà không phát RST; khi đó packet mới bị DROP thay vì xuất hiện RST rõ. Nếu có reverse proxy, lỗi có thể ở client→proxy hoặc proxy→backend với **hai TCP connections độc lập**.

**Bằng chứng:** packet/flow logs của enforcement point, FIN/RST origin, socket timestamps, keepalive config và số requests trên connection. Không khẳng định “idle timeout đúng 60 s” từ một ví dụ 70 s.

**Khắc phục có kiểm soát:** căn chỉnh timeout/keepalive/reconnect theo hành vi app và chính sách mạng, kiểm tra idempotency khi retry, không tăng mọi timeout để che lỗi.
## 32. Bài tập tự kiểm tra và đáp án

### Bài 1 — SYN xác nhận gì?

Client gửi `SYN Seq=5000 Len=0`. Server cần ACK giá trị nào trong SYN-ACK?

**Đáp án:** `Ack=5001` vì SYN chiếm một TCP sequence number dù không mang application payload. Server đồng thời gửi SYN với ISN riêng.

### Bài 2 — ACK hoàn tất ba bước bắt tay

Server gửi `SYN,ACK Seq=9000 Ack=5001`. Client ACK cuối cần Seq/Ack nào nếu chưa gửi data?

**Đáp án:** Client `Seq=5001 Ack=9001` (có ACK flag). Đây là cách tính absolute Seq; Wireshark relative thường hiển thị ACK=1.

### Bài 3 — Data length và next ACK

Client sau SYN gửi `Seq=5001 TCP Len=300`. Server đã nhận liên tục đủ bytes. Ack kế tiếp?

**Đáp án:** `Ack=5301`, xác nhận các bytes 5001..5300. Không phải `Ack=5002` và không phụ thuộc có bao nhiêu TCP segments vật lý chứa 300 B.

### Bài 4 — ACK không xác nhận ứng dụng đã xử lý

Server ACK=5301 cho 300 bytes, nhưng không trả HTTP response trong 10 giây. Có chứng minh server application đã xử lý request không?

**Đáp án:** Không. TCP ACK chỉ là xác nhận transport receive continuity. Cần app logs, TLS decode/handshake, request ID, worker queue và dependency latency.

### Bài 5 — Relative Sequence Numbers

Vì sao Wireshark hiện SYN Seq=0 trong khi trace raw có ISN=5000?

**Đáp án:** Khi bật relative sequence display, Wireshark trừ base sequence cho dễ đọc. Không đồng nghĩa ISN thực bằng 0. Nêu rõ chế độ hiển thị nếu so nhiều captures.

### Bài 6 — Capture filter hay display filter?

`tcp.stream == 7` thuộc loại filter nào? Có thể đặt nó trước khi capture để chỉ lấy một stream chưa tồn tại không?

**Đáp án:** Đây là **display filter**, dùng chỉ số stream Wireshark gán sau dissection. Capture filters dùng BPF như `tcp and host 203.0.113.20 and port 443`; không có TCP stream index trên wire.

### Bài 7 — SYN retransmission

Client PCAP có ba SYN cùng Seq, không thấy SYN-ACK. Có đủ kết luận firewall bên server chặn không?

**Đáp án:** Không. Có thể lỗi route, NAT, firewall một chặng, server listener hoặc return path/capture thiếu. Cần server capture và flow verdict logs.

### Bài 8 — Đường về bất đối xứng

Server capture thấy SYN và SYN-ACK rời server, client không thấy SYN-ACK. Hướng điều tra ưu tiên?

**Đáp án:** Return route, NAT translation, asymmetric routing, ingress ACL/client firewall và stateful inspection của đường về. Không chỉ chỉnh server application.

### Bài 9 — RST sau SYN

Client gửi SYN, nhận RST,ACK ngay. Đây có chắc do server process crash không?

**Đáp án:** Không. Port không listen, host firewall REJECT, proxy/load balancer hoặc middlebox cũng có thể tạo RST. Xác minh nguồn qua capture, listener và logs.

### Bài 10 — FIN và sequence arithmetic

Client gửi 200 bytes ở `Seq=1001`, sau đó FIN không kèm data. FIN Seq bao nhiêu và ACK xác nhận FIN là bao nhiêu?

**Đáp án:** 200 bytes chiếm Seq 1001..1200 nên FIN `Seq=1201`; FIN chiếm 1 nên peer ACK=1202.

### Bài 11 — FIN trước response

Client FIN trước khi server gửi tiếp 100 bytes. Có chắc là client hủy cả TCP connection?

**Đáp án:** Không. FIN đóng chiều gửi client, TCP có thể half-close. Server vẫn có thể gửi data theo hợp đồng ứng dụng trước FIN phía server. Không nhầm FIN với RST.

### Bài 12 — TIME_WAIT

Có thể tìm một TCP flag tên TIME_WAIT trong packet không?

**Đáp án:** Không. TIME_WAIT là trạng thái socket local sau một kiểu đóng connection, không phải TCP flag trên wire. Dùng OS socket state và packet FIN/ACK timeline để đối chiếu.

### Bài 13 — Zero Window

Server quảng cáo receive window = 0 suốt nhiều giây, sau đó Window Update và upload tiếp tục. Đây có chắc là packet loss không?

**Đáp án:** Không. Nó cho thấy receiver flow control/backpressure; xem application read, receive queue, disk/DB/CPU và window scaling. Một stall không tự là loss.

### Bài 14 — Congestion window và advertised window

TCP header có `Window=4096`. Có thể kết luận sender congestion window `cwnd=4096` không?

**Đáp án:** Không. Header Window là **advertised receive window** của bên gửi packet; cwnd là sender-side congestion control state, thường cần kernel telemetry để đo. Thêm window scale để tính effective window.

### Bài 15 — Duplicate ACK và SACK

Receiver gửi lại `Ack=1101` kèm SACK bytes 1201..1300. Điều này gợi ý gì?

**Đáp án:** Đã nhận bytes phía sau nhưng vẫn thiếu khoảng bắt đầu ở 1101; sender có thể retransmit gap. Không tự kết luận packet B chắc bị hỏng trên cáp nếu chưa có counterpart capture.

### Bài 16 — Wireshark Retransmission heuristic

Wireshark gắn `TCP Retransmission` trong một PCAP bị dropped packets do mirror quá tải. Có thể báo chắc “network packet loss” không?

**Đáp án:** Không. Capture thiếu packets/ACKs hoặc duplicate mirroring có thể làm heuristic sai bối cảnh. Kiểm tra capture drop stats và đối chiếu capture hai phía, sequence và application impact.

### Bài 17 — TLS ClientHello

TCP handshake hoàn tất, server ACK bytes ClientHello nhưng không có ServerHello. Có thể kết luận TLS thành công không?

**Đáp án:** Không. TCP chỉ nhận bytes, TLS chưa có bằng chứng hoàn thành. Cần TLS logs/alerts/SNI/ALPN, server load và network return path.

### Bài 18 — HTTP/2 và TCP RST

gRPC có HTTP/2 `RST_STREAM` nhưng TCP connection vẫn ESTABLISHED. Có phải TCP reset toàn connection?

**Đáp án:** Không. `RST_STREAM` thuộc HTTP/2 stream, không phải TCP RST. Phải xem frame-level error, grpc-status/deadline và trạng thái TCP riêng.

### Bài 19 — HTTP/3

Browser dùng HTTP/3 qua QUIC, Wireshark chỉ lọc `tcp.port == 443` không thấy requests. Có nghĩa browser không gửi request?

**Đáp án:** Không. HTTP/3 dùng QUIC/UDP, cần capture/filter UDP/QUIC đúng cổng và protocol thực. Có thể có TCP fallback tách biệt.

### Bài 20 — TCP proxy hai kết nối

Client TCP Seq=1001 trên đường tới proxy, proxy→backend TCP Seq=40001. Có thể map thẳng hai seq không?

**Đáp án:** Không. Proxy terminate TCP rồi tạo connection mới với ISN/5-tuple khác; ghép request ID, upstream logs và timestamp. Seq/Ack của hai chặng độc lập.

### Bài 21 — Idle timeout

Client dùng lại connection sau 70 s và nhận RST; retry qua connection mới thành công. Có nên tăng mọi TCP timeout trên firewall?

**Đáp án:** Chưa. Xem RST origin, timeout ở client→proxy hay proxy→backend, TCP/HTTP/gRPC keepalive và idle session logs; chỉ chỉnh đúng layer với canary/rollback và semantics retry an toàn.

### Bài 22 — Checksum offload

Wireshark host capture thấy một số outbound TCP packet “bad checksum” nhưng capture wire/server nhận bình thường. Có chắc NIC hỏng không?

**Đáp án:** Không. Checksum offload có thể khiến PCAP nhìn thấy packet trước khi NIC tính checksum. So capture phía ngoài hoặc server và kiểm tra offload settings; không tắt offload production khi chưa có bằng chứng.

### Bài 23 — ACK-only có tăng Seq không?

Client gửi một packet `ACK Len=0`, không SYN/FIN. Seq có tăng 1 không?

**Đáp án:** Không. Pure ACK không tiêu thụ sequence space. Chỉ TCP payload bytes, SYN và FIN theo quy tắc mới thay đổi next sequence; RST không giống FIN.

### Bài 24 — Một frame Wireshark báo Previous segment not captured

Thấy `TCP Previous segment not captured` có chứng minh link đã drop packet không?

**Đáp án:** Không. Có thể capture bắt giữa stream, sai interface, snaplen/gói bị mất bởi capture engine, hoặc path thật có loss. Phải so seq/ACK và capture peer trước khi quy nguyên nhân.

### Bài 25 — Hai PCAP lệch đồng hồ

Client log SYN lúc 09:00:00.000, server log nhận SYN lúc 09:00:00.100. Có thể nói latency một chiều 100 ms không?

**Đáp án:** Chưa. Đồng hồ có thể lệch. Cần chứng cứ NTP/PTP/clock offset hoặc đo từ cùng điểm capture; ghi timestamp/clock uncertainty trong báo cáo.

### Bài 26 — Chọn biện pháp khắc phục

Server TCP ACK toàn request, rồi 8 giây không gửi bytes nào; server app log ghi DB query mất 8 giây. Nên ưu tiên thay TCP MSS hay tối ưu DB query?

**Đáp án:** Với bằng chứng đã có, ưu tiên điều tra DB/application processing và request deadline. Không thay MSS/MTU nếu chưa thấy retransmission, PMTU hoặc path issue; TCP ACK không chứng minh app đã xong, nhưng DB log làm rõ điểm chờ.

## 33. Mẫu biên bản phân tích Wireshark

~~~text
INCIDENT:
Ticket / owner / thời điểm UTC và cửa sổ capture:
Triệu chứng nguyên văn, tỷ lệ tái hiện, timeout/SLO:
Hostname, DNS A/AAAA, client OS/app, protocol thực:
HTTP/gRPC request ID, method/path và kết quả cuối (nếu có):

CAPTURE SETUP:
Nguồn capture và interface/namespace:
Vantage A (client/proxy/firewall) và vantage B (server):
Capture filter, display filter, snaplen và dropped packets:
Timestamps UTC, clock synchronization/offset:
NIC offload, SPAN/TAP/cloud mirror có ảnh hưởng không?
Chính sách bảo mật dữ liệu và PCAP retention:

FLOW ID:
Client source IP:port và server destination IP:port:
TCP/IPv4/IPv6, NAT/SNAT/DNAT mapping nếu có:
Wireshark tcp.stream index (chỉ trong file hiện tại):
Nếu là proxy, xác định mỗi TCP leg và request ID:
Relative hay absolute sequence numbers được sử dụng?

TCP HANDSHAKE:
SYN frame/time/Seq/options:
SYN-ACK frame/time/Seq/Ack/options:
Final ACK frame/time/Seq/Ack:
Có SYN retransmission/RST/connect timeout không?
MSS, Window Scale, SACK Permitted, Timestamp:
Có chứng cứ cả hai phía đã nhận handshake không?

DATA EXCHANGE:
Frame/time theo từng hướng; TCP Seq/Ack/Len:
Byte ranges đã ACK; gaps, SACK blocks, duplicate ACK:
Retransmission heuristic vs evidence receiver đã nhận:
Receive window/zero window, throughput, stalls:
TLS ClientHello/ServerHello/alerts; SNI/cert/ALPN:
HTTP/gRPC request/response/status/trace (nếu có quyền):
Thời gian app/backends/dependency từ logs:
Có network path/capture uncertainty không?

CONNECTION CLOSE:
FIN đầu tiên: phía nào, Seq/Ack/time:
ACK của FIN, FIN phía còn lại, ACK cuối:
Có half-close/data sau FIN không?
RST xuất hiện ở pha nào, source/TTL/flow logs:
Connection idle/keepalive/proxy policy:
TIME_WAIT/socket state quan sát được (nếu có):
TCP close có khớp application-level outcome không?

KẾT LUẬN:
Điểm thất bại đầu tiên có bằng chứng:
Những packet/frame hỗ trợ, lý do không suy quá:
Lỗ hổng dữ liệu, giả thuyết còn mở:
Mitigation vs root fix, owner và thay đổi có phạm vi:
Post-change cùng client/tải/route, regression checks:
TCP handshake success, retrans/zero-window/latency:
TLS/HTTP/gRPC kết quả đúng, thời gian theo dõi:
~~~

**Ví dụ nhận định đúng mức:** “PCAP tại client ghi SYN Seq=1000 tới 203.0.113.20:443 lúc 09:42:11.000 UTC và hai lần retransmit, không thấy SYN-ACK trong cửa sổ 8 s. PCAP tại backend không thấy SYN tương ứng nhưng capture phía backend có packet drop counters chưa đủ rõ. Chưa thể kết luận firewall cụ thể chặn; cần thêm firewall rule verdict, NAT mapping và xác minh capture completeness. Chưa có TCP handshake/TLS request thành công ở flow này.”

**Ví dụ sau khi có bằng chứng:** “Flow log của firewall F2 cho thấy DROP out-of-state trên SYN-ACK từ backend với tuple sau NAT, khớp thời điểm/5-tuple của hai PCAP. Packet tới backend và SYN-ACK rời backend, nhưng client không nhận. Điểm cần sửa là route return/stateful inspection giữa F1/F2 theo change process; không mở toàn bộ ingress port.”

## 34. Checklist nghiệm thu

- [ ] Ghi rõ triệu chứng, URL/DNS/IP, client/source và mốc UTC; không dùng một packet đơn lẻ thay toàn timeline.
- [ ] Xác định đúng capture interface/namespace, capture filter, thời gian, snaplen và dropped frames.
- [ ] Phân biệt capture filter BPF với display filter Wireshark và giá trị `tcp.stream` chỉ là index local.
- [ ] Xác nhận 5-tuple và NAT/proxy mapping; không trộn những HTTP requests/retries khác connection.
- [ ] Đọc SYN, SYN-ACK, ACK theo hướng và tính đúng Seq/Ack, nhớ SYN chiếm một sequence number.
- [ ] Ghi MSS, Window Scale, SACK Permitted và Timestamp options nếu handshake có mặt.
- [ ] Khi capture thiếu SYN hoặc một chiều, nói rõ giới hạn window scaling/relative sequence và kết luận.
- [ ] Phân biệt TCP payload bytes với HTTP/gRPC application messages; `PSH` không phải ranh giới message.
- [ ] Với data, tính các dải sequence đã được ACK, xem delayed ACK, SACK gaps và retransmission.
- [ ] Không coi các nhãn `Retransmission`, `Dup ACK` hoặc `Out-of-Order` là bằng chứng độc lập về network loss.
- [ ] Kiểm tra zero-window/flow control và receiver app/resource trước khi quy lỗi congestion.
- [ ] Đọc chiều và thứ tự FIN, ACK của FIN, data sau FIN, RST và connection idle.
- [ ] Không gọi TIME_WAIT là TCP flag; chỉ suy TCP state local với OS telemetry tương ứng.
- [ ] Không cho rằng một FIN graceful đồng nghĩa HTTP/gRPC nghiệp vụ thành công.
- [ ] Tách TCP handshake khỏi TLS certificate/SNI/ALPN và HTTP/gRPC status; nhận diện HTTP/2 RST_STREAM khác TCP RST.
- [ ] Nếu client dùng HTTP/3/QUIC, đã kiểm tra đúng UDP/protocol thay vì chỉ lọc TCP.
- [ ] Đối chiếu ít nhất hai vantage hoặc flow logs khi cần xác định packet biến mất ở đâu.
- [ ] Kiểm tra clock synchronization trước khi tính một chiều từ timestamps hai PCAP.
- [ ] Xem xét NIC offload, packet mirroring, capture drops và TLS encryption trước khi kết luận packet bị lỗi.
- [ ] Ghi packet/frame IDs, 5-tuple, Seq/Ack/Len, flags, timing và những giả thuyết chưa chứng minh.
- [ ] Đề xuất thay đổi nhỏ nhất có canary/rollback theo bằng chứng, không tắt firewall hay đổi TCP tuning diện rộng theo đoán.
- [ ] Post-change so cùng client, tải, TCP handshake/retransmission/latency và **kết quả TLS/HTTP/gRPC thực**.
- [ ] Bảo vệ PCAP, credentials và dữ liệu nhạy cảm; chỉ lưu/chia sẻ trong phạm vi được phép.

**Nguyên tắc cốt lõi:** **Wireshark cho thấy packet đã được quan sát tại một điểm; để kết luận nguyên nhân sự cố cần ghép đúng stream, thứ tự Seq/Ack/Len, hướng gói, thời gian, TCP state và ứng dụng.** Ba giai đoạn **SYN/SYN-ACK/ACK → dữ liệu/ACK/window/retransmission → FIN hoặc RST** giúp trả lời lần lượt: kết nối có thiết lập không, byte stream đi tới đâu, và ai kết thúc nó. Dùng thêm capture hai phía, firewall/proxy logs, TLS/HTTP/gRPC telemetry để biến một nhãn trong Wireshark thành kết luận có thể kiểm chứng, thay vì chỉnh cấu hình theo phỏng đoán.
