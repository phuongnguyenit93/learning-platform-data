# Đo RTT, độ trễ một chiều và yêu cầu đồng bộ thời gian

## 1. Tình huống mở đầu: RTT thấp nhưng ứng dụng vẫn chậm

Một ứng dụng tại chi nhánh gọi API ở trung tâm dữ liệu. Lệnh `ping` từ máy khách tới IP máy chủ hiển thị **RTT khoảng 22 ms**, nhưng request HTTPS có những lần mất **700–900 ms** mới nhận byte đầu tiên. Nhóm vận hành mở hai file `tcpdump`: một được bắt trên client, một trên server. Khi trừ timestamp của hai file, có vài packet cho kết quả **độ trễ một chiều âm 4 ms**. Một kỹ thuật viên kết luận mạng đang “đi ngược thời gian”; người khác lấy RTT chia hai rồi báo độ trễ client → server bằng 11 ms.

Ba kết luận ấy đều chưa đủ căn cứ:

- **RTT của ICMP Echo** không phải thời gian hoàn thành HTTPS request, vì request còn DNS, TCP, TLS, proxy, queue và xử lý ứng dụng.
- **RTT/2** chỉ có thể là một phép **ước lượng theo giả định đối xứng**, không phải phép đo riêng chiều đi khi đường đi và queueing có thể khác chiều về.
- **Độ trễ một chiều âm** giữa hai capture thường là dấu hiệu **đồng hồ hoặc điểm timestamp chưa được chuẩn hóa**, phép ghép packet sai, hay đo ở các tầng khác nhau, chứ không phải gói thật đi ngược thời gian.

Bài thuộc chương **Hiệu năng mạng** của module **NETWORK_TROUBLESHOOTING**. Theo mục tiêu module, chúng ta bắt đầu từ triệu chứng và phạm vi ảnh hưởng, đo DNS/IP/routing/TCP/TLS/HTTP, xem packet và log để khoanh vùng nguyên nhân **trước khi sửa cấu hình theo phỏng đoán**.

### Bạn sẽ làm được gì sau bài này?

1. Phân biệt **round-trip time (RTT)**, **one-way delay (OWD)**, **response time**, **RTT ở các tầng khác nhau**, **jitter/packet delay variation** và **packet loss**.
2. Tính RTT từ một đồng hồ và tính OWD từ **hai đồng hồ đã có thông tin đồng bộ**; nhận biết độ lệch và độ trôi của đồng hồ.
3. Đọc đúng công thức bốn timestamp kiểu NTP/TWAMP, hiểu **giả định đường đi đối xứng** và giới hạn khi suy one-way delay từ handshake.
4. Lựa chọn phép đo **ICMP, TCP, UDP, QUIC, curl, packet capture, flow logs** theo câu hỏi và theo chiều lưu lượng.
5. Kiểm tra tình trạng đồng bộ bằng **chrony/NTP, Windows Time, PTP** và đánh giá clock offset, jitter, root distance, thời gian từ lần sync gần nhất.
6. Giải thích sai số do **software/hardware timestamping, NIC/offload, buffer, NAT, proxy và ECMP/asymmetric routing**.
7. Xây kế hoạch đo có **baseline, percentiles, sample count, loss, kiểm chứng tải, phạm vi thay đổi và rollback**, cùng báo cáo đủ điều kiện bàn giao.

> **An toàn:** các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32`, tên `api.example.test` chỉ dùng minh họa. Chạy lệnh tại hệ thống bạn có quyền. Không bật flood ping/iperf saturate production, không chỉnh NTP/PTP, không chỉnh giờ hệ thống, không bật full packet capture có dữ liệu nhạy cảm chỉ để làm phép thử.

## 2. Định nghĩa và ranh giới đo: RTT không phải OWD

### 2.1. RTT — vòng đi và về

**RTT (Round-Trip Time)** là thời gian từ một sự kiện gửi ở điểm A đến khi A nhận được phản hồi/ACK được dùng cho phép đo ấy. Ví dụ:

- **ICMP Echo RTT:** từ lúc host gửi Echo Request đến lúc nhận Echo Reply tương ứng.
- **TCP handshake RTT gần đúng:** khoảng từ lúc client phát SYN đến lúc nhận SYN-ACK; còn gồm thời gian stack/server xử lý SYN và đường phản hồi.
- **TCP data/ACK RTT sample:** từ lúc gửi segment dữ liệu đến khi thấy ACK liên quan, phụ thuộc quy tắc ACK, delayed ACK, khả năng phân biệt retransmission và điểm capture.
- **Application request-response round trip:** từ client gửi request tới nhận response, **bao gồm thời gian backend/proxy xử lý và có thể nhiều packet/stream**.

**Đừng gọi mọi loại trên là cùng một số RTT.** Một `ping` tới router không đo TCP RTT tới backend. Một `curl time_total` không phải raw network RTT.

### 2.2. OWD — một hướng xác định

**OWD (One-Way Delay)** từ A đến B là thời gian một packet đi từ **điểm xuất phát đo ở A** tới **điểm tiếp nhận đo ở B**. Độ trễ B → A là một đại lượng khác.

Nếu đánh dấu timestamp lúc A gửi packet là \(t_{A,send}\) và B nhận packet là \(t_{B,recv}\), về mặt vật lý:

\[
D_{A\to B} = T_{B,recv}-T_{A,send}
\]

Trong đó \(T\) là **thời gian vật lý trên một hệ quy chiếu chung**, không phải chỉ hai chữ số timestamp ghi trên hai máy bất kỳ. Khi A và B dùng đồng hồ khác nhau, bạn phải **điều chỉnh offset và sai số đồng hồ** mới ước lượng được đại lượng này.

**Chiều đo là một phần của kết quả.** “OWD=12 ms” không đầy đủ nếu không ghi A→B hay B→A, layer timestamp, flow, time window, phương pháp đồng bộ và độ không chắc chắn.

### 2.3. Hai chiều có thể bất đối xứng

~~~mermaid
flowchart LR
    A["Client A"] -->|"A → B: 8 ms"| X["Path đi<br/>VPN/ISP-1"]
    X --> B["Server B"]
    B -->|"B → A: 32 ms"| Y["Path về<br/>ISP-2/firewall queue"]
    Y --> A
~~~

Với cùng hai endpoints và một phản hồi tức thời lý tưởng:

\[
RTT \approx D_{A\to B}+D_{B\to A}=8+32=40\text{ ms}
\]

**RTT/2 = 20 ms** trong ví dụ này **không bằng** OWD của hướng đi (8 ms) hoặc hướng về (32 ms). Trên thực tế RTT của ping còn có thời gian tạo/đưa phản hồi vào hàng đợi và chi phí đo; vì vậy ngay cả tổng hai OWD có thể không bằng RTT đo ở tầng khác.

### 2.4. Bảng phân biệt chỉ số

| Chỉ số | Đơn vị | Cần đồng hồ đồng bộ giữa hai máy? | Trả lời điều gì? |
| --- | --- | --- | --- |
| ICMP Echo RTT | ms | **Không**, nếu đo bằng một đồng hồ ở sender | Echo đi-về trên đường của ICMP |
| TCP RTT sample tại sender | ms | **Không** cho phép đo tại một máy | Segment/ACK round trip theo TCP stack |
| TCP connect time | ms | Không cho phép đo tại một client | Thời gian thiết lập TCP, có thể bao gồm overhead OS/proxy |
| OWD A→B từ timestamp hai đầu | ms/µs | **Có**, hoặc cần phép ước lượng quan hệ hai đồng hồ đủ chính xác | Độ trễ riêng một hướng |
| OWD B→A | ms/µs | **Có** | Độ trễ hướng ngược |
| DNS lookup time | ms | Không nếu client đo | DNS resolver/request path, có thể từ cache |
| TLS handshake duration | ms | Không nếu một client đo | TLS và các vòng trao đổi, xử lý crypto |
| HTTP time to first byte (TTFB) | ms | Không nếu một client đo | Transport + proxy/server processing + first response |
| Packet delay variation | ms/µs | Tùy cách đo; OWD variation cần timestamp/clock tốt | Độ biến thiên trễ, không đồng nghĩa packet loss |
| Packet loss rate | % | Không nhất thiết | Phần packet/probe không nhận theo định nghĩa và thời gian đo |

### 2.5. Quan sát tách các tầng

Ví dụ:

~~~text
ICMP Echo RTT p50:                  22 ms
TCP connect time p50:               26 ms
TLS connection establishment p50:   73 ms
HTTP TTFB p50:                     420 ms
HTTP total p50:                    790 ms
~~~

Các đại lượng thuộc các phép đo khác nhau và có thể **cộng dồn hoặc lồng nhau tùy công cụ**; không cộng thẳng thành “1.331 ms” rồi gọi tổng latency. Với `curl`, thời gian `time_connect` là mốc **kể từ đầu transfer**, `time_appconnect` cũng là mốc cộng dồn, không tự là thời lượng riêng của TLS. Cần lấy **hiệu giữa các mốc phù hợp** nếu muốn ước lượng một giai đoạn.

## 3. Thành phần tạo độ trễ: tránh đổ mọi thứ cho propagation

Một packet đi qua một chặng chịu nhiều nguồn trễ:

\[
D_{\text{hop}} \approx D_{\text{processing}} + D_{\text{queueing}}
+ D_{\text{serialization}} + D_{\text{propagation}}
\]

- **Propagation:** thời gian tín hiệu di chuyển trên cáp/quang/vô tuyến; phụ thuộc chiều dài và tốc độ lan truyền trong môi trường.
- **Serialization/transmission:** thời gian đẩy bits của frame ra đường truyền; phụ thuộc kích thước packet và tốc độ link.
- **Queueing:** thời gian chờ tài nguyên tại router/NIC/firewall/tunnel; thường biến thiên mạnh theo tải.
- **Processing:** phân loại, kiểm tra chính sách, routing, crypto, thiết bị/stack xử lý packet.

Công thức này là mô hình khái niệm; trong thực tế có **overlap/pipelining**, buffering, retransmission và nhiều hops.

### 3.1. Tính serialization để thấy vì sao link chậm ảnh hưởng

Với 1.500 byte, chỉ xét payload 12.000 bit:

\[
D_{\text{serialization}} = \frac{12\,000\ \text{bit}}{\text{link rate bit/s}}
\]

| Link | Thời gian serialize 1.500 B (xấp xỉ) |
| --- | ---: |
| 10 Mb/s | 1,2 ms |
| 100 Mb/s | 0,12 ms |
| 1 Gb/s | 0,012 ms |
| 10 Gb/s | 0,0012 ms |

Bảng **chưa tính overhead L2/PHY, framing, inter-frame gap và queueing**. Trên link 10 Mb/s đang nghẽn, queueing có thể lớn hơn nhiều 1,2 ms. Không nhìn một gói lớn rồi kết luận tất cả 100 ms trễ do serialization.

### 3.2. Propagation không giải thích mọi đỉnh p99

Trong sợi quang, tốc độ lan truyền tín hiệu xấp xỉ **200.000 km/s**, nên 1.000 km đường quang lý tưởng tương ứng khoảng **5 ms một chiều** chỉ cho propagation. Đường cáp thực uốn quanh địa lý và có routers, WAN overlay; đừng lấy khoảng cách địa lý đường chim bay để tuyên bố SLA 5 ms.

Nếu RTT bình thường 22 ms nhưng p99 250 ms khi peak traffic, **queueing, retry, CPU scheduling hoặc path change** thường đáng kiểm tra hơn giả thuyết tốc độ ánh sáng “chậm lúc cao điểm”.

### 3.3. Trong ứng dụng, response time bao gồm nhiều tầng

~~~mermaid
flowchart LR
    C["Client"] --> D["DNS / route / TCP / TLS"]
    D --> P["Edge / proxy queue"]
    P --> A["App handler / DB"]
    A --> R["Response serialization / transport"]
    R --> C
~~~

Một HTTP request mất 700 ms trong khi TCP RTT ổn định 20 ms có thể do **server processing, DB lock, connection pool wait, proxy buffering hoặc retries**, không phải OWD WAN lớn. Muốn kết luận, ghép **request ID, TCP timings, proxy upstream timings, application traces**.

## 4. Phép đo RTT đơn giản và giới hạn của ICMP ping

### 4.1. Linux: đo có giới hạn và thống kê phân bố

~~~bash
# 20 Echo Requests, khoảng cách 200 ms; chỉ dùng trên đích được phép
ping -4 -n -c 20 -i 0.2 203.0.113.30

# Thử IPv6 nếu hệ thống có tuyến/địa chỉ IPv6 phù hợp
ping -6 -n -c 20 -i 0.2 2001:db8:2::20
~~~

`-n` tránh DNS reverse lookup gây nhiễu hiển thị, `-c` giới hạn số lượng. Đầu ra thường có min/avg/max/mdev (tên cụ thể tùy phiên bản). Đây là **RTT của ICMP Echo**, không phải OWD. Giá trị `mdev` là cách công cụ tóm tắt độ phân tán sample, **không tự là jitter theo một chuẩn duy nhất**.

Lưu ý khi giải thích:

- ICMP có thể bị **deny/rate-limit/low-priority** trên control plane.
- Response Echo do kernel/router phát có chi phí xử lý khác TCP/HTTPS.
- Có thể có **ICMP loss nhưng TCP/443 vẫn tốt**, hoặc ngược lại.
- DNS, route và source interface có thể khác giữa ping và ứng dụng.
- Thử IPv4 và IPv6 riêng; hostname có A/AAAA và CDN edges khác nhau.

Một phép `ping` 20 lần có ích làm **baseline nhanh**, nhưng không đủ để khẳng định p99 hoặc SLA ổn định theo giờ.

### 4.2. Windows: cú pháp tương ứng

~~~powershell
# Windows: -n là số gói, không phải no-DNS như ping trên Linux
ping -4 -n 20 203.0.113.30
ping -6 -n 20 2001:db8:2::20

# Chỉ xác minh TCP kết nối tới port; không đo OWD
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

Cú pháp `-n` của Windows và Linux **khác nghĩa**. `Test-NetConnection` thành công là kết quả kiểm tra TCP kết nối; không chuyển Boolean thành một RTT chuẩn. Nếu cần độ trễ TCP/TLS/HTTP, dùng công cụ có mốc thời gian phù hợp và đúng endpoint.

### 4.3. Không so RTT tới router với RTT tới backend

Giả sử:

~~~text
Client -> gateway LAN:       ping RTT 1 ms
Client -> VPN peer:          ping RTT 15 ms
Client -> api.example.test:  ping RTT 30 ms
Client -> application TLS:   connect/handshake varies
~~~

Các gói **khác đích, đường về, loại ICMP responder và queue**. Không trừ 30−15=15 ms rồi tuyên bố “đoạn gateway→API có OWD=15 ms”. Ping tới các intermediate routers còn có **control-plane rate limiting** làm RTT tại hop không đại diện forwarding delay.

### 4.4. traceroute/MTR không biến hop RTT thành các OWD cộng được

~~~bash
# Dùng khi có quyền và đã được cài; số liệu là probe RTT theo hop
tracepath -n 203.0.113.30
traceroute -n 203.0.113.30
~~~

Probe traceroute dựa trên TTL/Hop Limit và ICMP Time Exceeded (hoặc cách probe khác); mỗi hop có **đường quay về và lịch xử lý ICMP khác**. Không lấy hop N RTT trừ hop N−1 RTT để đo chính xác thời gian truyền một chiều giữa hai router. Một hop trả RTT lớn hoặc dấu sao nhưng các hop sau vẫn thấp có thể là router **deprioritize control plane**, không phải data plane mất gói.

## 5. RTT của TCP và sự khác biệt với ICMP

### 5.1. Đo từ cùng sender bằng TCP stack

Trên Linux, thông tin socket có thể hiển thị RTT ước lượng và retransmission:

~~~bash
# Chỉ đọc sockets TCP trong namespace hiện tại
ss -ti state established

# Tập trung một đích nếu cần, lọc output theo thực tế
ss -ntoi state established
~~~

Một số `ss -i` output có các trường như `rtt:18.4/3.1`, `rto`, `retrans`, `cwnd`, `pacing_rate` tùy kernel/iproute2 và socket. Giá trị `rtt` thường là **ước lượng được làm mượt của TCP stack**, không phải RTT của riêng packet cuối cùng; số sau dấu `/` không phải luôn “max RTT”. Đọc định nghĩa và phiên bản. Nếu app nằm trong pod/namespace khác, `ss` trên host có thể **không nhìn đúng socket**.

### 5.2. TCP SYN → SYN-ACK là một sample có điều kiện

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN (t=0 ms tại client)
    Note over S: Xử lý SYN, SYN cookies/backlog nếu áp dụng
    S-->>C: SYN-ACK (t=35 ms client nhận)
    C->>S: ACK
    Note over C: SYN-to-SYNACK khoảng 35 ms trên client
~~~

Thời gian 35 ms chứa **forward path, server TCP processing và return path**, không bảo đảm bằng một network RTT trừ xử lý. SYN retransmissions, SYN cookies, TCP Fast Open và firewall SYN proxy có thể thay mô hình; SYN-ACK có thể do middlebox phát thay server thật.

Dùng cùng network endpoint/port như ứng dụng khi có thể, không lấy ping tới IP khác làm RTT TCP.

### 5.3. TCP data-to-ACK sample không luôn là propagation RTT

Nếu packet data được ACK sau 60 ms, độ trễ ấy có thể bao gồm:

- Forward propagation + queueing;
- Receiver-side processing/ACK generation;
- **Delayed ACK** theo TCP stack;
- Return propagation + queueing;
- Sender capture/scheduling uncertainty.

Wireshark `tcp.analysis.ack_rtt` và các nhãn TCP analysis chỉ là **ước lượng dựa trên packet đã capture**, có thể sai khi capture thiếu packet, có retransmission, GRO/GSO, reorder hoặc asymmetry. Không nói `ack_rtt=60 ms` nghĩa forward OWD=30 ms.

### 5.4. TCP retransmission làm tăng app latency dù baseline RTT thấp

Một API có p50 RTT 20 ms nhưng loss ngẫu nhiên có thể gặp RTO/fast retransmit và p99 response tăng mạnh. Do đó báo cáo hiệu năng phải kết hợp **RTT distribution + loss/retransmissions + queue/CPU + response time**, không chỉ trung bình RTT.

## 6. Các giao thức khác: UDP, QUIC, DNS, TLS và HTTP

### 6.1. UDP echo hay application ping

Một dịch vụ UDP có thể trả response cho datagram probe. Sender đo **round-trip elapsed time** bằng **một đồng hồ**. Đó là RTT theo semantics của probe, có thể chứa service processing. Không tự biến nó thành OWD của UDP một chiều nếu không có đồng bộ clocks hoặc protocol đo thiết kế tương ứng.

### 6.2. QUIC/HTTP/3

QUIC dùng UDP, có RTT estimator trong loss recovery dựa trên ACK frames và các điều chỉnh như ACK delay theo định nghĩa QUIC. Quản trị viên có thể xem `qlog` hoặc endpoint diagnostics khi được phép. Một số kết nối có **spin bit** giúp passive RTT estimation nếu endpoint bật và đường thấy rõ, nhưng spin bit **không bắt buộc** và có thể bị tắt/ẩn; không thể dựa vào nó trên mọi QUIC session.

QUIC RTT estimator không đo OWD hướng client→server. NAT rebinding/migration, PMTU, packetization, UDP ACL và server-side ACK handling có thể làm so RTT với TCP thiếu tương đương.

### 6.3. DNS

Một ứng dụng “DNS mất 200 ms” có thể do:

- Resolver selection, cache miss, retries, UDP→TCP fallback;
- Search domains, DNSSEC validation;
- DoH/DoT qua TLS, đường qua proxy;
- Server authoritative latency hoặc packet loss.

Nếu DNS được cache, công cụ đo khác có thể trả gần 0 ms. Đừng quy mọi chênh lệch DNS time thành **network OWD**. Cần ghi đúng resolver path và loại truy vấn.

### 6.4. TLS

TLS handshake có thể cần thêm network round trips và có chi phí CPU/crypto/certificate validation. TLS 1.3, session resumption, TLS 1.2 và mTLS khác nhau về số trao đổi. Một TLS handshake 100 ms qua đường TCP RTT 20 ms **không có nghĩa** một chiều 50 ms. So version, session reuse, SNI, ALPN, cert chain và điểm termination.

### 6.5. HTTP/1.1, HTTP/2 và gRPC

HTTP/2 multiplex nhiều streams trên một connection; gRPC RPC deadlines chịu **queueing, server processing, flow control, backpressure và retries**. HTTP TTFB hay gRPC latency đo end-to-end không phải raw network RTT. Một proxy có thể terminate client connection và mở upstream connection mới: RTT của chặng **client→proxy** và **proxy→backend** là hai phép đo độc lập.

## 7. OWD từ hai timestamp: phải hiểu clock offset

Giả sử cùng một packet được quan sát ở hai máy:

- A ghi \(a_s\): timestamp khi packet được gửi tại điểm capture A.
- B ghi \(b_r\): timestamp khi packet được nhận tại điểm capture B.
- Gọi \(\Delta = C_B-C_A\): độ lệch giữa đồng hồ B và đồng hồ A **tại thời điểm liên quan** (B nhanh hơn A nếu \(\Delta>0\)).

Phép đo sơ cấp từ hai log là \(b_r-a_s\). Nó chứa cả delay thật và offset:

\[
b_r-a_s \approx D_{A\to B}+\Delta
\]

Do đó ước lượng một chiều:

\[
\boxed{\widehat D_{A\to B}=(b_r-a_s)-\widehat{\Delta}}
\]

Trong đó \(\widehat{\Delta}\) là **ước lượng clock offset phù hợp với thời điểm đo**, không phải chỉ nhìn “hai máy có NTP” rồi cho \(\Delta=0\).

### 7.1. Ví dụ phát sinh OWD âm

~~~text
A gửi packet ở timestamp A = 12:00:00.100
B nhận packet ở timestamp B = 12:00:00.096

Naive subtraction: -4 ms
B's clock is 20 ms behind A:
  Delta = C_B - C_A = -20 ms

Corrected OWD:
  (-4 ms) - (-20 ms) = 16 ms
~~~

**Dữ kiện giả định:** B thực sự chậm hơn A 20 ms theo phép kiểm đồng bộ độc lập. Kết quả 16 ms có ý nghĩa khi hai packet records đúng cùng event/hook definition và clock offset đủ ổn định. Nếu không biết \(\Delta\), bạn **không thể** khẳng định OWD bằng −4 ms hoặc 16 ms.

### 7.2. Sai số không chỉ nằm ở clock

Dùng timestamp software tại application send và kernel receive có thể khiến ước lượng gồm:

- Hàng đợi của app/OS scheduler;
- Kernel stack, socket buffer, NIC queue;
- Timestamp placement khác giữa TX/RX;
- Packet capture buffering hoặc timestamp resolution;
- Clock-offset estimation error;
- Timestamp clock rate drift, step hoặc clock domain khác.

Vì vậy **OWD phải định nghĩa tại những measurement points rõ ràng**: application→application, kernel TX→kernel RX, NIC hardware TX→NIC hardware RX, hay wire-side TAP→wire-side TAP. Hai phép đo OWD khác điểm timestamp có thể không bằng nhau dù path giống nhau.

### 7.3. Nếu clock không đồng bộ thì đo gì thay?

Khi không có quality assurance cho synchronization, có thể **đo RTT bằng một đồng hồ** ở sender hoặc đặt hai timestamps trên một thiết bị/clock domain chung. Có thể đo tương quan **inter-packet gaps** hoặc delay variation tương đối với các giả định bổ sung, nhưng không thể tự đưa ra **OWD tuyệt đối đáng tin** chỉ bằng hai file pcap thiếu đồng bộ. Báo cáo giới hạn thay vì “chữa” số âm bằng cách tùy ý lấy trị tuyệt đối.

## 8. Bốn timestamp kiểu NTP: đo RTT và ước lượng offset

Một phép trao đổi thời gian hai chiều thường dùng bốn timestamps:

~~~mermaid
sequenceDiagram
    participant A as Client A clock
    participant B as Time peer B clock
    A->>B: Request sent at t1 (A clock)
    Note right of B: Received at t2 (B clock)
    B-->>A: Reply sent at t3 (B clock)
    Note left of A: Received at t4 (A clock)
~~~

- \(t_1\): A gửi request theo clock A.
- \(t_2\): B nhận request theo clock B.
- \(t_3\): B gửi response theo clock B.
- \(t_4\): A nhận response theo clock A.

Nếu clock không đổi offset trong thời gian ngắn của phép đo, có thể tính **round-trip network delay đã trừ thời gian B xử lý**:

\[
\boxed{\delta = (t_4-t_1)-(t_3-t_2)}
\]

Phép tính \(\delta\) dùng hai khoảng thời gian đo **trên từng clock riêng**; offset hằng số của hai clocks triệt tiêu. Tuy nhiên clock rate error và timestamping placement vẫn ảnh hưởng.

Ước lượng **offset B so với A** theo giả định forward/reverse delay tương đối đối xứng:

\[
\boxed{\theta = \frac{(t_2-t_1)+(t_3-t_4)}{2}}
\]

Dấu của \(\theta\): dương nghĩa **B chạy trước A** trong quy ước ví dụ. NTP có các thuật toán chọn mẫu/lọc và quality discipline phức tạp hơn một phép tính trên một exchange.

### 8.1. Ví dụ số với đường đối xứng giả định

Đặt đơn vị milliseconds:

~~~text
t1 = 1000 ms  A sends
t2 = 1012 ms  B receives
t3 = 1014 ms  B sends
t4 = 1027 ms  A receives
~~~

Khi đó:

\[
\delta=(1027-1000)-(1014-1012)=27-2=25\text{ ms}
\]

\[
\theta=\frac{(1012-1000)+(1014-1027)}2
=\frac{12-13}{2}=-0.5\text{ ms}
\]

Nếu **thật sự forward/reverse propagation gần đối xứng** và sai số nhỏ, ước lượng OWD A→B là khoảng \(12-(-0.5)=12.5\) ms, B→A là \(13+(-0.5)=12.5\) ms. Đây là **ước lượng theo giả định**, không phải phép đo riêng hai hướng được chứng minh bởi bốn timestamp.

### 8.2. Khi path không đối xứng, offset ước lượng bị thiên lệch

Giả sử:

~~~text
t1=1000 ms A
t2=1021 ms B
t3=1023 ms B
t4=1042 ms A
~~~

Tính:

\[
\delta=(1042-1000)-(1023-1021)=40\text{ ms}
\]

\[
\theta=\frac{(1021-1000)+(1023-1042)}2=1\text{ ms}
\]

Nếu không biết sự bất đối xứng, công thức offset đưa ra **1 ms**, nhưng một kịch bản vật lý cũng khớp bốn timestamp là **B thực sự nhanh hơn A 5 ms**, forward delay **16 ms** và reverse delay **24 ms**. Vì:

\[
1021=1000+16+5,\qquad
1042=(1023-5)+24
\]

Đây là giới hạn cơ bản: chỉ từ một round-trip exchange, **không thể tách riêng offset thật với path asymmetry** khi không có thêm giả định/điểm chuẩn. Do đó dùng NTP với WAN bất đối xứng rồi báo OWD chính xác 1 µs là không có cơ sở.

### 8.3. NTP bốn timestamps không giống hai timestamp pcap tùy ý

NTP/TWAMP có semantics rõ ràng về thời điểm origin/receive/transmit/return. Hai file tcpdump bất kỳ có thể timestamp tại kernel hook, trong buffer khác nhau; không tự thay \(t_1,t_2,t_3,t_4\) của một protocol đo. Phải ghi rõ điểm capture và hướng khi sử dụng công thức.

## 9. Đồng hồ: offset, drift, jitter, step và độ tin cậy

### 9.1. Clock offset

**Offset** là sai khác hai clock tại một thời điểm. Ví dụ B nhanh hơn A 3 ms thì một packet A→B có delay vật lý 10 ms có thể được tính naïve thành 13 ms nếu không chỉnh offset.

Offset **không nhất thiết bằng 0** dù cả hai clocks cùng hiển thị giờ UTC và tự động NTP. Trạng thái “synchronized” có nghĩa clock đang được discipline theo cơ chế đã cấu hình, không phải bảo đảm sai số đủ nhỏ cho một SLO bất kỳ.

### 9.2. Clock drift và skew

**Clock skew** là sai khác về tốc độ chạy của clock; **drift** có thể nói tới thay đổi offset qua thời gian. Ví dụ một clock có sai lệch tốc độ **10 ppm** so với clock chuẩn:

\[
10\ \text{ppm}=10\ \mu s/\text{s}=0.01\text{ ms/s}
\]

Nếu không được sửa, sau **60 giây** offset có thể trôi thêm:

\[
60\times0.01=0.6\text{ ms}
\]

Sau 10 phút có thể là khoảng **6 ms** trong mô hình ổn định. Với OWD yêu cầu độ tin cậy dưới 1 ms, **không thể lấy offset 10 phút trước rồi bỏ qua tốc độ trôi**.

### 9.3. Clock step vs slew

- **Step:** hệ thống nhảy giờ nhanh/chậm để sửa offset. Hai timestamps wall-clock trên cùng host có thể bị đảo thứ tự nếu clock nhảy lùi.
- **Slew:** điều chỉnh tốc độ clock từ từ; monotonic interval đo có thể khác wall clock nhưng không có bước nhảy đột ngột như step.
- **Leap second/leap smear:** các hệ thống có thể xử lý UTC leap seconds khác nhau, gây chênh giữa clocks trong cửa sổ nhất định.

Đừng xem `Date.now()`, wall-clock timestamp hoặc ISO time string là nguồn đo elapsed time chắc chắn. **Đo duration trên một máy** nên dùng clock monotonic/higher-resolution timer phù hợp ngôn ngữ/hệ điều hành, còn **ghép timestamp giữa hai máy** cần time scale chung, offset correction và chất lượng sync.

### 9.4. Sai số đo OWD có thể lớn hơn giá trị cần đo

Giả sử hai điểm dùng software capture:

~~~text
Observed timestamp difference:     3.0 ms
Estimated clock offset:           +1.5 ms
Corrected OWD estimate:            1.5 ms

Clock offset uncertainty:         ±2.0 ms
Timestamp placement uncertainty:  ±0.5 ms (illustrative)
~~~

Ngay cả trong mô hình cộng sai số bảo thủ, **kết quả 1,5 ms với độ không chắc chắn tới vài ms** không đủ tuyên bố “OWD chính xác 1,5 ms” hoặc phân biệt OWD 1 ms với 2 ms.

Phải nói rõ **độ không chắc chắn và phương pháp ước lượng**. Nếu từng clock có sai số tối đa \(\pm e_A\), \(\pm e_B\) so với chuẩn độc lập, sai số tệ nhất của phép trừ có thể lên tới \(e_A+e_B\), **chưa tính timestamp placement**. Nếu metric đồng bộ đã báo **sai số offset giữa hai clocks**, không được cộng lại toàn bộ bound lần nữa; hãy áp đúng định nghĩa.

### 9.5. Bảng chọn clock quality theo câu hỏi

| Mục tiêu vận hành minh họa | Độ chính xác/độ không chắc chắn cần xem xét | Hướng đo phù hợp |
| --- | --- | --- |
| RTT WAN 50–200 ms, xu hướng tăng 20 ms | Không cần đồng bộ hai máy nếu đo RTT tại một client | Ping/TCP RTT, mẫu nhiều thời điểm |
| OWD WAN ~50 ms, so hai hướng chênh 10 ms | Clock offset error phải **nhỏ đáng kể hơn 10 ms** | Sync được kiểm chứng, timestamp hai đầu |
| OWD liên datacenter 5–10 ms, cần phát hiện thay đổi 1 ms | Sync và timestamp error phải **nhỏ hơn biến động cần phát hiện** | NTP chất lượng tốt/giám sát offset, cân nhắc PTP |
| OWD trong LAN vài trăm µs | Software timestamps/NTP WAN có thể không đủ | PTP với hardware timestamp + thiết bị hỗ trợ, đo uncertainty |
| Đo latency trong process vài µs | Network clock sync không nhất thiết quan trọng nếu cùng host | Monotonic high-res timer, profiler |

**Không có quy tắc “dùng NTP luôn đạt 1 ms, PTP luôn đạt 1 µs”**. Kết quả phụ thuộc topology, đường đồng bộ, phần cứng, tải, asymmetry, servo và cấu hình, cần **đo quality thực**.

## 10. NTP, chrony và Windows Time: đo độ tin cậy đồng bộ

### 10.1. Linux: đọc trạng thái thời gian hiện có

Các lệnh read-only trên máy có chrony/systemd:

~~~bash
# Nhìn clock timezone và trạng thái NTP sơ bộ
timedatectl status

# Nếu máy chạy chronyd:
chronyc tracking
chronyc sources -v
chronyc sourcestats -v
~~~

Khi đọc `chronyc tracking`, quan tâm:

- **Reference ID / source**: clock đang bám nguồn nào.
- **System time**: ước lượng clock của hệ thống nhanh/chậm so với NTP time theo công cụ.
- **Last offset / RMS offset**: chất lượng offset ước tính.
- **Frequency / residual frequency**: drift/discipline ước tính.
- **Root delay / root dispersion**: ảnh hưởng từ chuỗi nguồn và độ bất định.
- **Leap status** và **update interval**: source có hoạt động, mẫu có mới không.

Giá trị `System time` nhỏ ở thời điểm check không bảo đảm **tất cả packet timestamps trước đó** cũng chính xác; nguồn có thể mất sync hoặc clock step giữa chừng. `chronyc sources` có thể liệt kê nhiều sources nhưng không có source đủ điều kiện; xem ký hiệu chọn/khả năng reach và lần cập nhật, không chỉ tên.

Không chỉnh bằng `chronyc makestep` hoặc thay `/etc/chrony.conf` trong bước chỉ đo; những lệnh đó **thay clock**, có thể phá logs, token TTL, DB sequencing và làm biến dạng capture.

### 10.2. Nếu dùng systemd-timesyncd hoặc ntpd

`timedatectl timesync-status` có thể cung cấp thông tin trên hệ dùng **systemd-timesyncd**, không phải luôn áp dụng nếu máy dùng chronyd. Với `ntpd`, có công cụ như `ntpq -p` nếu được cài. Xác định **time sync daemon đang thực sự hoạt động** rồi đọc đúng công cụ; đừng suy có hai nguồn độc lập chỉ vì hai package cùng tồn tại.

### 10.3. Windows: xem trạng thái Windows Time

PowerShell/CMD được phép:

~~~powershell
w32tm /query /status
w32tm /query /peers
w32tm /query /source
~~~

Có thể tham khảo phép đo stripchart theo thời gian, **không đổi cấu hình**:

~~~powershell
# Đích phải là time peer có quyền truy vấn và phản hồi hợp lệ
w32tm /stripchart /computer:time.example.test /samples:5 /dataonly
~~~

Đọc kết quả cùng nguồn time thực, khả năng mạng tới peer, thời điểm check, policy domain/AD và version của Windows. **Stripchart đo offset so với một peer dưới giả định/điều kiện của phép trao đổi**, không tự bảo đảm time của peer chính xác hoặc OWD của luồng ứng dụng đã đạt microsecond.

### 10.4. Giám sát liên tục quan trọng hơn ảnh chụp trạng thái

Một lần `chronyc tracking` “offset 0,2 ms” lúc 10:00 không chứng minh log pcap lúc 09:30 đúng trong khoảng đó. Với sự cố tái diễn, cần **time-series clock offset/dispersion/reach/update interval**, đồng bộ logs và packet timestamps cùng cửa sổ. Đánh dấu các đợt **clock step, nguồn NTP đổi, mất nguồn, VM migration**.

## 11. PTP và hardware timestamping: khi OWD cần độ phân giải cao

### 11.1. PTP khác gì NTP?

**Precision Time Protocol (PTP, IEEE 1588)** có thể kết hợp network-aware timing, phần cứng NIC/switch, boundary/transparent clocks và đồng hồ phần cứng để giảm sai số đồng bộ. PTP cũng có thể chạy software timestamp tùy triển khai, nên không mặc nhiên chính xác ở mức µs.

Trong môi trường hỗ trợ, quá trình gồm:

- Grandmaster/reference clock và lựa chọn/giám sát nguồn;
- PTP message exchange và đo path delay;
- Boundary/transparent clock hỗ trợ nếu topology cần;
- NIC **PHC (PTP Hardware Clock)** và timestamp hardware;
- Discipline từ PHC sang system clock khi cần đo bằng OS clock;
- Theo dõi **offsetFromMaster, path delay, servo state, steps, packet drops**.

**Path asymmetry vẫn có thể tạo bias** ngay cả với PTP. Chỉ có “PTP enabled” không đủ để bảo đảm hai host dùng chung time scale chính xác.

### 11.2. Kiểm tra khả năng hardware timestamp của NIC trên Linux

~~~bash
# Đọc capability, không thay NIC timestamp configuration
ethtool -T eth0
~~~

Tùy driver/NIC, output có thể nói **hardware-transmit, hardware-receive, PTP Hardware Clock index** hoặc chỉ software timestamp. Có capability chưa chứng minh process capture đang sử dụng hardware timestamp, hay PHC đã được đồng bộ.

Trên máy đã có dịch vụ PTP, có thể đọc log dịch vụ theo quyền:

~~~bash
# Nếu unit names thực tế tương ứng; chỉ đọc log
journalctl -u ptp4l --since "30 minutes ago"
journalctl -u phc2sys --since "30 minutes ago"
~~~

**Đừng khởi động mới `ptp4l` hoặc `phc2sys` chỉ để thử**, vì chúng có thể tác động clocks/network và cần topology/permissions đúng. Nếu dịch vụ tên khác hoặc dùng appliance, lấy time-sync metrics từ hệ thống được quản trị.

### 11.3. Software vs hardware timestamp

~~~mermaid
flowchart LR
    A["Application send"] --> B["Kernel network stack"]
    B --> C["NIC queue"]
    C --> D["NIC hardware TX timestamp"]
    D --> E["Network wire"]
    E --> F["NIC hardware RX timestamp"]
    F --> G["Kernel software RX timestamp"]
    G --> H["Application receive"]
~~~

**Application timestamp** có thể bao gồm scheduler/queue. **Kernel timestamp** thường gần packet processing hơn, nhưng vẫn cách thời điểm wire. **NIC hardware timestamp** có thể sát TX/RX trên link hơn nhưng đòi clocks NIC/PHC được đồng bộ và đúng API/driver. Trong cùng một báo cáo, **không trộn application send của A với hardware receive của B** rồi gọi nó là pure network propagation OWD nếu không định nghĩa đo và độ trễ OS.

### 11.4. Mục tiêu SLA phải quyết định phương pháp đồng bộ

Nếu bạn cần biết p99 OWD A→B tăng từ 3 ms lên 5 ms, một hệ đồng bộ có offset uncertainty ±5 ms **không đủ**. Nếu chỉ cần biết RTT tăng từ 50 ms lên 150 ms, đo tại một sender bằng monotonic clock có thể đủ và **không cần triển khai PTP toàn mạng**.

Chọn kỹ thuật theo **độ chênh cần phân biệt**, không vì công cụ càng phức tạp thì kết luận càng đúng.

## 12. Đồng hồ và vị trí capture: một bài toán hai chiều

### 12.1. Định nghĩa measurement points trước

~~~text
A1: app gửi HTTP request (process clock)
A2: kernel/NIC TX của client (network clock)
B1: NIC/kernel RX của server
B2: server application nhận request (process clock)
B3: server app gửi response
B4: server NIC TX response
A3: client NIC RX response
A4: client app nhận response
~~~

Nếu bạn muốn **network OWD**, chọn A2→B1 và B4→A3 với định nghĩa timestamp rõ và clock synchronization. Nếu chọn A1→B2, kết quả là **app-to-app one-way elapsed**, bao gồm local stack, queueing và scheduling. Không nhầm hai khái niệm, nhất là trong container/VM có scheduler jitter.

### 12.2. Packet capture trên Linux

~~~bash
# Một interface cụ thể, giới hạn số packet
sudo tcpdump -ni eth0 -tttt -vv -c 160 \
  'host 203.0.113.30 and tcp port 443'

# Tập trung TCP/443 nhưng vẫn cần thêm logs ở proxy/TLS endpoint
sudo tcpdump -ni eth0 -s 160 -c 200 \
  -w /tmp/lab-network-performance.pcap \
  'host 203.0.113.30 and tcp port 443'
~~~

`-tttt` hiển thị thời gian theo định dạng dễ đọc, **không tự đồng bộ hai hosts**. pcap timestamp source, resolution và clock correctness phải kiểm tra riêng. `-s 160` hạn chế payload để giảm nhạy cảm, nhưng có thể cắt transport options/headers phức tạp hoặc phần ICMP quote cần dùng.

Một file bị capture drop, BPF filter sai sau NAT hoặc capture ở `-i any` với nhiều hook lặp **không thể dùng trực tiếp** để suy OWD packet-by-packet.

### 12.3. NIC checksum/GSO/GRO và packet identity

GSO/TSO làm host-side capture thấy large skb trước segmentation; GRO/LRO có thể gom receive packets. Nếu một bên nhìn một super-packet, bên kia nhìn nhiều wire packets, **không có mapping 1:1** giữa packet records. Đối chiếu TCP sequence ranges, NIC counters và điểm sau offload nếu cần, không chọn đại packet có timestamp gần nhất rồi tính delay.

### 12.4. NAT và full proxy

Qua NAT, original IP/port có thể đổi; ghép packet theo NAT translation logs. Qua full proxy/TLS termination, upstream TCP connection có **5-tuple/sequence/clock riêng**; không lấy timestamp client SYN để trừ timestamp backend SYN và gọi là OWD packet đó. Có thể đo **thời gian xử lý/queueing ở proxy** bằng log và trace, nhưng phải đặt tên khác với network one-way latency.

### 12.5. ECMP, bất đối xứng và queueing theo hướng

Lưu lượng A→B có thể đi qua VPN/ISP path khác B→A, source/dest ports thay do NAT, QUIC migration, LB hashing. Một `ping` tới IP literal vẫn có thể chọn route/traffic class khác TCP/443 của ứng dụng. Ghi **route/source/interface/DSCP/ECN/transport/5-tuple** và xác nhận điểm capture nằm trên path thực.

## 13. Ghép hai file packet capture để đo OWD đúng cách

### 13.1. Điều kiện trước khi trừ timestamp

Muốn gọi chênh lệch timestamp từ hai máy là **one-way delay**, phải kiểm tra:

| Điều kiện | Xác minh | Nếu bỏ qua |
| --- | --- | --- |
| Cùng packet | 5-tuple, TCP seq range, flags, NAT map, timestamp | Ghép nhầm retransmission |
| Cùng tầng đo | NIC TX→NIC RX, kernel→kernel, app→app được định nghĩa | Trộn queue/scheduling với network |
| Clock relation | Offset B−A, uncertainty, time source tại thời điểm đo | OWD âm hoặc bị bias |
| Clock ổn định | Không step/source change/drift quá lớn | Offset trước đó hết giá trị |
| Capture đầy đủ | BPF đúng, interface/namespace đúng, capture drop thấp | Không thấy packet bị suy là loss |
| Flow representation | NAT, tunnel, proxy, offload, IP family | Không có mapping record 1:1 |

Nếu chưa đủ quality, dùng **RTT đo từ một sender**, app/proxy traces hoặc ghi rõ OWD chỉ là **ước lượng không xác minh**.

### 13.2. Ví dụ hai hướng khác nhau

Giả sử clock B nhanh hơn A **3 ms** theo một phép đo đồng bộ độc lập trong lab:

~~~text
A TX packet: tA1=1000 ms
B RX packet: tB2=1012 ms
B TX reply:  tB3=1018 ms
A RX reply:  tA4=1040 ms
offset B-A = +3 ms
~~~

\[
D_{A\to B}=(1012-1000)-3=9\text{ ms}
\]

\[
D_{B\to A}=(1040-1018)+3=25\text{ ms}
\]

B giữ request trong 6 ms. RTT của cả exchange tại A là 40 ms = 9+6+25. **RTT/2=20 ms không bằng một trong hai OWD.** Nếu sai số offset ±2 ms, các OWD phải được báo kèm uncertainty, không chính xác tuyệt đối.

### 13.3. Cùng TCP sequence có thể là lần gửi lại

~~~text
A TX #1 seq=8001:9449 at 10:00:00.100
A TX #2 seq=8001:9449 at 10:00:00.350
B RX    seq=8001:9449 at 10:00:00.370
~~~

Nếu B nhận TX #2, dùng TX #1 tạo delay **giả** ~270 ms. Đối chiếu IP ID khi hữu ích, TCP timestamps, ACK/SACK, packet length, captures trung gian và retransmission timeline. Nếu không định danh được lần truyền, ghi **ambiguous sample**, không dùng để tính OWD distribution.

### 13.4. NAT, proxy, tunnel và offload

Qua NAT, original 5-tuple đổi thành translated 5-tuple; cần NAT mapping. Qua tunnel, inner TCP thành outer UDP/ESP và có thể segmentation/fragmentation. Qua full proxy, upstream và downstream TCP là **hai connections với sequence spaces khác nhau**, không phải cùng packet. Qua GSO/TSO/GRO, một record ở host có thể tương ứng nhiều frames trên wire; không ghép theo packet count. Đường ECMP và routing bất đối xứng còn đòi xác minh đúng interface ở từng hướng.

### 13.5. Ví dụ qua SNAT

~~~text
Client NIC TX:
  10.20.1.12:51024 -> 203.0.113.30:443 TCP seq=9001
  tA=10:00:00.100

Edge NIC RX:
  198.51.100.20:42011 -> 203.0.113.30:443 TCP seq=9001
  tB=10:00:00.116

NAT logs: original -> translated tuple confirmed
Clock offset B-A: +2 ms +/-0.5 ms
~~~

Ước lượng OWD A→B \(=16-2=14\) ms, **độ không chắc chắn ít nhất ±0,5 ms** do offset, cộng uncertainty của timestamp placement. Chỉ đúng nếu hai packets được ghép chính xác và hai capture points thuộc cùng flow.

## 14. Active, passive measurement, OWAMP và TWAMP

### 14.1. Active probes

**Active measurement** dùng packet có sequence/size/time biết trước: ICMP Echo, TCP connect, UDP reflector, HTTP health check và OWD probes. Ưu điểm là kiểm soát sample interval, payload, DSCP, endpoints; nhược điểm là **probe có thể đi khác đường** ứng dụng theo ECMP/QoS/VPN hoặc có responder processing khác. Không flood production; xác định phạm vi và quyền trước.

### 14.2. Passive traffic measurements

**Passive** dùng TCP SRTT, QUIC qlog, pcap, flow logs, proxy timings và NIC counters của traffic thật. Lưu ý packet capture có thể sampling/drops, multi-interface duplicated observations, NAT/proxy transformations hoặc TLS encryption. Passive OWD xuyên hai machines **vẫn cần đồng bộ clock đủ tốt**, không chỉ hai pcap và một phép trừ.

### 14.3. OWAMP

**OWAMP (One-Way Active Measurement Protocol)** có session sender/receiver, sequence và timestamp để đo delay/loss một chiều. Nó giúp standardize measurements, nhưng **không loại bỏ sai số offset/drift**: endpoints cần clocks đủ đồng bộ, biết timestamp points và kiểm uncertainty.

### 14.4. TWAMP và TWAMP-Light

**TWAMP (Two-Way Active Measurement Protocol)** dùng sender/reflector và timestamps cho phép đo hai chiều. Với khoảng trao đổi ngắn và stable clock rates, có thể tính round-trip intervals dù hai clock offset không đồng nhất. **Muốn tách OWD từng hướng vẫn cần clock relationship đáng tin**, hoặc nêu giả định path symmetry.

Vendor **TWAMP-Light** và các simplified responders khác nhau về timestamps/fields; không mặc định output `one-way delay` của thiết bị bất kỳ có accuracy đủ cho SLA.

### 14.5. QUIC spin bit

Một số QUIC connections bật spin bit hỗ trợ passive RTT estimation; đây là **tùy chọn**, có thể disabled và chịu hạn chế flow migration/sampling. Không thấy spin bit không có nghĩa RTT=0. Có thể dùng endpoint qlog hoặc QUIC ACK RTT estimators khi có quyền.

## 15. Jitter, packet delay variation và percentiles

### 15.1. Cần định nghĩa “jitter”

- **RTT variation:** biến thiên RTT sample, có thể mdev hoặc standard deviation.
- **IP packet delay variation (IPDV):** hiệu OWD của hai packets xác định, có thể signed.
- **RTP interarrival jitter:** estimator dựa trên relative transit times cho realtime media.
- **QUIC RTT variance:** thành phần loss recovery, không mặc nhiên là voice jitter.

Dashboard chỉ ghi `jitter=5 ms` mà thiếu protocol, hướng, estimator và sample window thì chưa đủ để đánh giá SLA.

### 15.2. Signed IPDV

Giả sử OWD A→B: `10, 18, 12, 17 ms`. Hiệu delay giữa các packets liên tiếp là:

\[
\Delta D_2=+8\text{ ms},\quad
\Delta D_3=-6\text{ ms},\quad
\Delta D_4=+5\text{ ms}
\]

Đây là IPDV **có dấu**, không tự là một chỉ số jitter chuẩn khác. Clock drift/step giữa samples sẽ làm variation sai.

### 15.3. p50/p95/p99 và loss

~~~text
RTT p50: 18 ms
RTT p95: 29 ms
RTT p99: 190 ms
Probe loss: 0.4%
Successful samples: 10000 / 10 minutes
~~~

Phải ghi sample count, percentile algorithm, payload, timeout treatment và time window. **p99 từ 20 mẫu không đáng tin** để kết luận SLO tail; mất gói hoàn toàn có thể khiến RTT distribution chỉ trên replies thành công **underreport tail impact**.

Về thống kê, thông thường:

\[
p95(X+Y)\ne p95(X)+p95(Y)
\]

Không cộng p95 OWD đi và về thành p95 RTT. Những samples có thể không ghép cùng một exchange/không tương quan và RTT còn có responder processing.

### 15.4. Đo under load

| Window | RTT p50 | RTT p99 | Loss | Uplink load |
| --- | ---: | ---: | ---: | ---: |
| Idle | 18 ms | 25 ms | 0% | 10% |
| Peak | 24 ms | 240 ms | 1,2% | 95% |
| Post-peak | 19 ms | 31 ms | 0,1% | 25% |

Ví dụ này ủng hộ **queueing, congestion hoặc shaper pressure** nhưng vẫn cần router queues, link drops, Wi-Fi airtime, CPU và DSCP policy. Không sửa NTP để “giảm RTT” vốn đã tăng thật trên một đồng hồ sender.

## 16. Tách DNS, TCP, TLS và HTTP với curl

### 16.1. Các mốc thời gian trong curl

~~~bash
# Endpoint /health chỉ là minh họa; phép thử phải có quyền và không gây side effect
curl -sS -o /dev/null \
  -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} pretransfer=%{time_pretransfer} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

`time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer`, `time_total` thường là các **mốc cộng dồn tính từ đầu transfer bằng giây**, không phải durations độc lập. Connection reuse, HTTP/2, TLS resumption, proxy và HTTP/3 có thể thay hành vi.

### 16.2. Tính hiệu các mốc

~~~text
dns=0.010
connect=0.040
tls=0.090
pretransfer=0.091
ttfb=0.450
total=0.800
~~~

Ước lượng DNS 10 ms, TCP thêm 30 ms, TLS thêm 50 ms, pretransfer→TTFB thêm ~359 ms, body còn ~350 ms. **359 ms gồm request path, proxy/server work và return path**, không phải OWD.

### 16.3. Cố định IP của HTTPS endpoint khi đối chứng

~~~bash
curl --resolve api.example.test:443:203.0.113.30 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

`--resolve` giữ Host/TLS SNI theo URL trong khi chọn IP cụ thể. Không dùng `-k` bỏ certificate verification như “sửa” kết nối production. Ghi IPv4/IPv6, source route và proxy/connection reuse.

Trên Windows dùng `curl.exe`, output sink NUL và cú pháp PowerShell phù hợp; không nhầm alias curl với Invoke-WebRequest.

## 17. Ma trận chẩn đoán từ RTT, OWD và ứng dụng

| Quan sát | Giả thuyết cần kiểm | Phép thử tiếp |
| --- | --- | --- |
| ICMP RTT 20 ms nhưng HTTP TTFB 600 ms | Backend/DB queue, proxy time | Curl phases, request trace |
| RTT p99 cao theo tải uplink | Congestion/queueing/shaping | Queue counters, traffic class và loss |
| Hop traceroute 200 ms nhưng đích 30 ms | ICMP control-plane low priority | End-to-end HTTP/TCP, forwarding counters |
| TCP SRTT thấp, gRPC deadline fail | Server queue, HTTP/2 flow control, retries | gRPC/proxy/app trace |
| OWD từ hai pcap âm | Offset/step hoặc packet matching sai | Clock sync logs, seq/timestamp/NAT |
| A→B 9 ms, B→A 25 ms được đo tốt | Directional routing/QoS asymmetry | Per-direction path/queue capture |
| PTP enabled nhưng OWD noise lớn | PHC sync/servo, timestamp placement | Time series PTP, hardware capability |
| IPv4 RTT tốt, IPv6 RTT cao | CDN/path/PMTU/QoS khác | A/AAAA, actual IP/route |
| HTTP/3 chậm hơn HTTP/2 | UDP/QUIC/NAT/path khác | qlog, UDP/443, same endpoint |
| SYN/SYN-ACK RTT tăng | Network, SYN proxy, server backlog | SYN captures hai đầu |

**Ma trận là công cụ đặt giả thuyết, không phải bằng chứng root cause.** Chỉ dùng metric khi endpoint/protocol/direction/capture quality đáp ứng đúng câu hỏi.

## 18. Tám tình huống chẩn đoán có bằng chứng

### Tình huống A — OWD âm do đồng hồ chậm 20 ms

**Triệu chứng:** capture A ghi TCP TX lúc 12:00:00.100, capture B ghi RX cùng segment lúc 12:00:00.096. Người vận hành báo “network latency −4 ms”.

**Dữ liệu đối chứng:** trong cửa sổ ấy, phép kiểm độc lập cho thấy B chậm hơn A **20 ms**; không có clock step; flow được ghép theo 5-tuple, TCP seq/len và capture interface chính xác.

**Tính:** \(\widehat D_{A\to B}=(-4)-(-20)=16\) ms, **chưa tính sai số clock/timestamp**. Nếu phép đo offset không đủ chính xác, ghi đây là **ước lượng 16 ms**, không phải số tuyệt đối.

**Kết luận:** thời gian âm ở log xuất phát từ việc hai clocks không trên cùng hệ quy chiếu; chưa có bằng chứng gói đi ngược thời gian hoặc routing lỗi.

### Tình huống B — NTP offset estimator bị thiên lệch vì path bất đối xứng

**Triệu chứng:** NTP client báo offset gần 0; nhóm muốn lấy RTT chia đôi và báo OWD hai chiều bằng nhau.

**Dữ liệu:** request A→B qua VPN/ISP1, reply B→A qua ISP2 có queue lớn. Bốn timestamp trao đổi có thể khớp nhiều tổ hợp **offset thật + directional delays**.

**Suy luận:** RTT exchange (sau trừ server processing) có thể đo bằng hai clocks ổn định ngắn hạn, nhưng offset NTP theo giả định **forward/reverse delay đối xứng** có thể bị bias. Không có clock reference đáng tin độc lập thì **chưa đo được OWD riêng từng hướng** từ một exchange.

**Bước tiếp theo:** kiểm quality/synchronization độc lập, đối chứng route hai hướng, hoặc giới hạn kết luận ở RTT và response time.

### Tình huống C — RTT tốt, HTTP TTFB p95 cao vì backend

**Triệu chứng:** ICMP RTT p50 ~25 ms, TCP connect ~28 ms, nhưng HTTP TTFB p95 ~850 ms.

**Bằng chứng:** proxy logs có upstream connect ~30 ms và backend trace của request ID lỗi ghi queue ~600 ms, DB query ~160 ms; không có đỉnh transport RTT tương ứng.

**Kết luận:** phần lớn thời gian nằm ở **proxy/app/DB**, không phải OWD 425 ms theo phép chia TTFB/2. Ưu tiên app queue và DB instrumentation. Tiếp tục giữ TCP RTT/loss như baseline khi sửa ứng dụng.

### Tình huống D — Hop traceroute 200 ms, đích chỉ 30 ms

**Triệu chứng:** traceroute hop 4 trả 200 ms; hop 5 và đích trả 30 ms, ứng dụng bình thường.

**Bằng chứng:** hop 4 giới hạn việc tạo ICMP Time Exceeded, forwarding counters không báo drop transit đáng kể; TCP RTT tới đích thấp.

**Kết luận:** hop 4 có thể **deprioritize control-plane ICMP**. Không suy rằng đoạn hop 3→4 tăng 170 ms OWD hoặc phải thay router. Cần đo data-plane traffic đi qua cùng ranh giới trước khi quy lỗi mạng.

### Tình huống E — Bufferbloat làm tail RTT tăng khi uplink bận

**Triệu chứng:** idle RTT ~18 ms, trong giờ upload liên tục p99 RTT lên ~280 ms; thoại/video giật.

**Bằng chứng:** uplink sử dụng gần giới hạn, interface queue length/drops tăng đúng thời điểm; RTT giảm về baseline khi tải giảm, packet sizes/route giữ tương đối ổn định.

**Kết luận:** queueing/congestion/shaping đáng ưu tiên. Kiểm QoS/AQM, pacing và capacity bằng phép thử có phê duyệt; **không chỉnh NTP để “chữa RTT”** vì RTT được đo bằng một đồng hồ tại client.

### Tình huống F — TCP request đi qua full proxy bị gọi nhầm OWD 70 ms

**Triệu chứng:** client capture thấy TLS request lúc 10:00:00.100, backend capture thấy upstream SYN lúc 10:00:00.170. Kỹ thuật viên trừ timestamps và báo one-way network latency 70 ms.

**Bằng chứng:** reverse proxy terminate TLS, kiểm auth, đợi connection pool rồi mở **một TCP connection mới** tới backend.

**Kết luận:** hai packets **không phải cùng packet**, 70 ms chứa proxy dwell/TLS/queue. Muốn tìm bottleneck, ghép request ID và đo client→edge RTT/OWD, proxy dwell, edge→backend RTT/OWD **riêng biệt**.

### Tình huống G — PTP grandmaster failover tạo spike OWD giả

**Triệu chứng:** dashboard OWD nhảy thêm 12 ms lúc 02:00, nhưng RTT probes từ cùng sender vẫn ~20 ms; app latency không thay đổi.

**Bằng chứng:** PTP grandmaster switch, servo unlock/PHC step xuất hiện trong logs, trong khi packet-loss và link utilization không đổi.

**Kết luận:** nghi **clock artifact** trong phép đo OWD, chưa có bằng chứng latency path tăng 12 ms. Đánh dấu các samples trong cửa sổ sync không ổn định và kiểm timestamp source; không vội đổi routing.

### Tình huống H — Ping RTT tốt nhưng QUIC voice jitter cao

**Triệu chứng:** ICMP Echo RTT ổn 15–20 ms, thoại/video qua QUIC giật trong lúc Wi-Fi tải cao.

**Bằng chứng:** QUIC qlog ghi ACK/loss/PTO tăng và packet pacing biến thiên; AP radio counters có airtime contention và 802.11 retries; UDP/443 qua QoS/policy khác ICMP.

**Kết luận:** ping RTT không đại diện cho **media packet delay variation**. Đo QUIC/UDP, AP radio QoS, jitter buffer underruns và user-experience; không quy lỗi cho TCP MSS.

## 19. Tám bài tập có lời giải định hướng

### Bài tập 1 — RTT và clock offset từ bốn timestamp

~~~text
t1=1000 ms (A sends)
t2=1015 ms (B receives)
t3=1017 ms (B sends)
t4=1032 ms (A receives)
~~~

**Yêu cầu:** tính round-trip delay \(\delta\) đã trừ thời gian peer và offset estimator \(\theta\).

**Đáp án:**

\[
\delta=(1032-1000)-(1017-1015)=30\text{ ms}
\]

\[
\theta=\frac{(1015-1000)+(1017-1032)}2=0\text{ ms}
\]

Offset estimator bằng 0 không tự chứng minh hai clocks thật không lệch nếu path đi/về bất đối xứng.

### Bài tập 2 — OWD khi biết offset và uncertainty

A TX tại 1000 ms trên clock A, B RX tại 1013 ms trên clock B. B nhanh hơn A 4 ms, offset uncertainty **±1,5 ms**.

**Đáp án:** \(\widehat D_{A\to B}=13-4=9\) ms. Báo **OWD ước lượng ~9 ms, sai số offset ít nhất ±1,5 ms**, chưa kể timestamp hook/driver. Không làm tròn thành “9,000000 ms chính xác”.

### Bài tập 3 — Path asymmetry làm NTP estimator khác offset thật

~~~text
t1=100 ms A
t2=123 ms B
t3=124 ms B
t4=150 ms A
~~~

**Yêu cầu:** tính \(\delta\), \(\theta\) và chỉ ra một kịch bản bất đối xứng.

**Đáp án:**

\[
\delta=(150-100)-(124-123)=49\text{ ms}
\]

\[
\theta=\frac{23+(124-150)}2=-1.5\text{ ms}
\]

Một kịch bản vẫn khớp bốn timestamp: **B thực sự nhanh hơn A 10 ms**, forward OWD 13 ms, reverse OWD 36 ms. Vì \(123=100+13+10\) và \(150=(124-10)+36\), bốn timestamp không tự xác định riêng clock offset và hai OWD.

### Bài tập 4 — Clock drift 10 ppm sau 5 phút

Một clock có frequency error tương đối 10 ppm và không được đồng bộ trong **300 giây**. Sai số offset có thể tích lũy theo mô hình ổn định:

\[
10\ \mu s/\text{s}\times300\ \text{s}=3000\ \mu s=3\text{ ms}
\]

**Kết luận:** mục tiêu OWD uncertainty dưới 1 ms không thể dùng offset 5 phút trước mà bỏ qua drift và time source state.

### Bài tập 5 — Median/mean và p99 với ít mẫu

Mười RTT samples (ms): `10, 10, 11, 11, 12, 12, 15, 20, 100, 200`.

**Yêu cầu:** tính median, mean và nêu giới hạn nếu báo p99.

**Đáp án:** median \((12+12)/2=12\) ms; tổng 401 ms nên mean **40,1 ms**. Mean bị tail kéo mạnh. **p99 từ 10 mẫu không đủ tin cho SLO**, phụ thuộc các cực trị và thuật toán percentile; cần samples lớn, time windows và loss/timeout rate.

### Bài tập 6 — Hai hướng OWD từ bốn event timestamps

~~~text
A sends:   1000 ms (A clock)
B receives: 1012 ms (B clock)
B sends:   1018 ms (B clock)
A receives: 1040 ms (A clock)
B is ahead A: +3 ms
~~~

**Đáp án:** forward OWD \(12-3=9\) ms; reverse \(22+3=25\) ms; dwell tại B là 6 ms; round-trip elapsed tại A 40 ms. Không thay OWD bằng 20 ms mỗi chiều.

### Bài tập 7 — Ping hop giữa rơi 30%, endpoint HTTPS khỏe

Ticket: traceroute tới hop 3 báo “30% loss” cho ICMP reply nhưng HTTP thành công và TCP SRTT tới đích ổn định ~20 ms.

**Hỏi:** có đủ kết luận 30% data-plane loss tại hop 3 không?

**Hướng giải:** **chưa**. Router có thể rate-limit ICMP TTL Exceeded/control-plane traffic. Đo end-to-end TCP retransmissions, HTTP error rate, NIC/switch drop counters, đúng flow/time window. Không trừ hop RTT để suy directional OWD.

### Bài tập 8 — Thiết kế OWD cho WAN bất đối xứng

Bài toán: muốn biết A→B và B→A ở giờ peak chênh nhau **hơn 5 ms** hay không. Hai hosts chạy chrony nhưng chưa có clock offset uncertainty, giữa chúng có VPN/NAT/ECMP và L7 proxy.

**Yêu cầu:** đề xuất ít nhất mười bước không thay cấu hình trước khi đo.

**Gợi ý:**

1. Xác định source/destination và ranh giới **NIC→NIC**, tránh trừ timestamp qua full proxy.
2. Ghi chiều A→B, B→A, 5-tuple, IPv4/IPv6, DSCP, UDP/TCP và payload size.
3. Kiểm DNS, route, tunnel/NAT mappings, LB backend selection và ECMP.
4. Đọc chrony/PTP health ở **cả hai máy**, cùng cửa sổ thử.
5. Định lượng offset/uncertainty; nếu chưa đủ phân biệt 5 ms, **không** báo OWD chính xác.
6. Xác minh timestamp source/hardware capability, đồng nhất tầng measurement.
7. Lựa chọn active probes có sequence IDs hoặc passive captures có packet identity.
8. Đồng bộ capture start/stop, timezone và đồng hồ, kiểm BPF và drops.
9. Thu samples baseline và peak an toàn, gồm packet loss/timeouts.
10. Ghép packets qua NAT/tunnel; tránh retransmission matching ambiguity.
11. Tính corrected OWD mỗi hướng, uncertainty và p50/p95/p99 khi sample count đủ.
12. Đối chiếu queue counters, TCP RTT, proxy/app traces; đề xuất có approval/rollback sau khi phân biệt root cause.

## 20. Playbook xử lý sự cố hiệu năng mạng

~~~mermaid
flowchart TD
    A["User báo chậm, timeout hoặc jitter"] --> B["Xác định endpoint, protocol, SLO và cửa sổ"]
    B --> C{"Cần RTT hay OWD?"}
    C -->|RTT| D["Đo bằng một đồng hồ client"]
    C -->|OWD| E["Kiểm clock offset, drift và uncertainty"]
    E --> F{"Sync đủ theo mục tiêu?"}
    F -->|Không| G["Ghi giới hạn OWD; đo RTT/ứng dụng thay"]
    F -->|Có| H["Chọn đúng timestamp TX/RX, flow và direction"]
    D --> I["Đo baseline/peak, p50/p95/p99, loss"]
    G --> I
    H --> I
    I --> J["Ghép DNS/TCP/TLS/HTTP, proxy/server traces"]
    J --> K{"Ranh giới gây latency ở đâu?"}
    K -->|Network| L["Đo queue, loss, route/ECMP theo chiều"]
    K -->|Application| M["Đo backend, DB, pool, flow control và retries"]
    L --> N["Phép thử đối chứng, change có quyền và rollback"]
    M --> N
~~~

### Bước 1 — Định nghĩa triệu chứng người dùng

Ghi URL, source/destination IP:port, actual DNS A/AAAA, VPN/ISP/proxy, error/TLS/HTTP/gRPC status, request ID, time window/múi giờ, kích thước body và chiều upload/download. Một ticket “mạng chậm” quá mơ hồ để chọn RTT hay OWD.

### Bước 2 — Chọn đúng metric và clock domain

- **RTT:** đo ở một sender bằng timing thích hợp; không cần clock ở peer đồng bộ tuyệt đối.
- **OWD:** đo packet cùng flow tại hai điểm timestamp xác định; cần clock relation + error bound.
- **Application latency:** ghi DNS, connect, TLS, TTFB, body, proxy/app/DB time.
- **Jitter/loss:** nêu protocol, definition, count và chiều.

Không đổi NTP/PTP chỉ vì user thấy HTTP chậm mà chưa kiểm response phases.

### Bước 3 — Kiểm đồng hồ nếu cần OWD

Thu time source, last update, offset, residual frequency/drift, dispersion, leap/servo state và clock steps từ **đúng thời gian sự cố**. Xác minh software/hardware timestamp point. Nếu uncertainty lớn hơn mục tiêu, không tuyên bố “OWD=1,3 ms chính xác” dù pcap hiện nhiều chữ số thập phân.

### Bước 4 — Đo thực nghiệm đủ mẫu

Thu baseline/peak theo cùng source/target/protocol/traffic class, không dùng quá nhiều probes gây tải. Ghi số packet gửi, replies, loss/timeouts, mẫu hợp lệ, percentile method và instrument uncertainty. ICMP/control-plane chỉ là một phép thử, phải đối chiếu flow TCP/UDP thật.

### Bước 5 — Kết hợp cross-layer data

Nếu RTT ổn mà TTFB cao, xem proxy/backends. Nếu RTT p99 tăng theo uplink utilization, xem queue/softirq/shaper. Nếu OWD chỉ tăng chiều về, kiểm return route/QoS nhưng **cũng kiểm clock/capture**. Nếu QUIC chậm nhưng TCP khỏe, kiểm UDP/QUIC endpoints, NAT và TLS/ALPN.

### Bước 6 — Đề xuất thay đổi theo bằng chứng

| Đã kiểm chứng | Hướng xem xét | Điều kiện |
| --- | --- | --- |
| Queueing p99 tăng tại uplink giờ peak | AQM/QoS, pacing/shaping, capacity | Queue counters, canary/rollback |
| Loss/retransmission rõ trên một đoạn | Physical/link, ACL, policer, routing | Capture hai phía và NIC counters |
| Route B→A dài hơn/đông tải | ISP/ECMP/VRF policy | Directional OWD có sync đạt chuẩn |
| Proxy/backend chiếm phần lớn TTFB | Pooling, app/DB query, backpressure | Request-correlated trace |
| Đồng bộ clock không đủ đo OWD | Cải thiện NTP/PTP design/monitoring | Time source/servo/clock step risk |
| ICMP hop RTT cao nhưng app khỏe | Thay metric/monitoring interpretation | End-to-end data-plane đối chứng |
| QUIC realtime jitter cao | WLAN RF/QoS/UDP path | qlog, AP telemetry và QoE |

**Mọi change phải có người phê duyệt, rollback và đo lại theo điều kiện tương đương.**

## 21. Những hiểu lầm dễ làm sai báo cáo

| Khẳng định vội | Lý do sai |
| --- | --- |
| “RTT/2 luôn bằng OWD một chiều.” | Delay đi/về và queueing có thể bất đối xứng |
| “Ping RTT thấp thì HTTP chắc chắn nhanh.” | App/proxy/DB/TLS có thời gian riêng |
| “OWD âm nghĩa gói đi ngược thời gian.” | Offset/step/capture match sai |
| “Cả hai máy bật NTP nghĩa clock offset=0.” | Sync có uncertainty, drift và asymmetric path |
| “PTP enabled tức timestamps chính xác đến µs.” | Software timestamps, PHC discipline, servo và topology khác nhau |
| “Một NTP exchange tìm được hai OWD độc lập.” | Không tách được offset khỏi path asymmetry nếu thiếu giả định |
| “Clock offset kiểm lúc 12:00 bảo đảm pcap lúc 11:00.” | Clock step/drift/source switch |
| “Trừ hai ISO timestamps là đo OWD.” | Thiếu clock relation và measurement points |
| “RTT từ SYN/SYN-ACK chỉ là network propagation.” | Có server TCP processing, SYN proxy/backlog |
| “Wireshark ack_rtt là RTT thực của mọi packet.” | Delayed ACK, capture loss, retransmission ambiguity |
| “Hop traceroute RTT là mỗi link latency.” | ICMP control-plane và reverse path khác |
| “Mất ICMP reply ở hop giữa nghĩa transit loss bằng thế.” | Router có thể rate-limit phản hồi |
| “Curl total là network RTT.” | Gồm DNS/TCP/TLS/server/body |
| “Cộng connect+TLS+TTFB+total là tổng latency.” | Curl trả các mốc cộng dồn |
| “Đo qua full proxy là một packet end-to-end.” | Proxy có kết nối upstream riêng |
| “HTTP/3 dùng TCP SYN RTT.” | QUIC chạy UDP |
| “Tính p99 từ 20 probes đủ đánh giá SLA.” | Tail sample size quá nhỏ |
| “p95 đi cộng p95 về bằng p95 RTT.” | Quantiles không cộng tuyến tính |
| “Jitter luôn là max RTT−min RTT.” | Có nhiều definitions |
| “Capture drop là network packet loss.” | Drop có thể trong pipeline thu |
| “RTT bình thường lúc idle chứng minh peak cũng tốt.” | Queueing dưới tải làm tail tăng |
| “Sửa đồng hồ NTP sẽ chữa congestion RTT.” | RTT đo từ một clock không phụ thuộc clock offset giữa hosts |

## 22. Mẫu phiếu điều tra RTT, OWD và time synchronization

~~~text
Mã sự cố, mức ảnh hưởng/SLO, người chịu trách nhiệm:
Thời gian bắt đầu/kết thúc, timezone, baseline và peak:
Client/edge/server, source/destination IP:port, protocol:
DNS A/AAAA, IPv4/IPv6, VPN/proxy/LB/NAT/ECMP route:
Loại metric: ICMP RTT / TCP SRTT / OWD A->B / OWD B->A:
Measurement point TX/RX: app/kernel/NIC/wire, direction:
Payload size, DSCP/ECN, probe interval và packet count:
Tool/version, capture formats, snaplen/filter/clock resolution:
Time reference A, offset, drift, update age, leap/servo state:
Time reference B, offset, drift, update age, leap/servo state:
Clock offset B-A estimate, bound và timestamp uncertainty:
Clock steps/source changes xảy ra trong measurement window?:
NAT original/translated 5-tuples, TLS/proxy request IDs:
Matching method giữa same packet/retransmissions:
Capture path/quality: interface, kernel drops, offload, timestamp:
RTT p50/p95/p99/min/max, số successful replies:
OWD A->B distribution và uncertainty (nếu đủ điều kiện):
OWD B->A distribution và uncertainty (nếu đủ điều kiện):
Jitter definition, metric và window:
Loss/timeout count, packet queue/drop counters, link utilization:
DNS/connect/TLS/TTFB/total, HTTP/gRPC status:
Proxy/backend/DB timings cùng request IDs:
Giả thuyết H1/H2 và dữ liệu ủng hộ/bác bỏ:
Giới hạn phép đo: sync, sampling, route, capture, uncertainty:
Phép thử phân biệt tiếp theo:
Đề xuất có phê duyệt, risk/rollback:
Kết quả đo lại cùng conditions, owner và monitoring:
Raw pcap/log location, privacy/access controls, retention:
~~~

Một câu **“OWD A→B p95 ~14 ms với uncertainty ±2 ms, trong 10 phút, n=20.000 packets, không có clock step, packet match và NAT mapping đã kiểm”** có nhiều giá trị hơn **“mạng 14 ms”**. Tuy nhiên phải định nghĩa ±2 ms là bound nào và xác định measurement layer để người tiếp nhận đánh giá đúng.

## 23. Ghi nhớ

- **RTT** là thời gian đi-về theo semantics của probe, **OWD** đo riêng hướng A→B hoặc B→A giữa hai measurement points xác định. **RTT/2 không tự bằng OWD.**
- **RTT từ một đồng hồ** không yêu cầu đồng bộ clock giữa hosts. **OWD từ hai hosts** cần offset, clock drift, sai số đồng bộ và timestamp quality phù hợp.
- Công thức bốn timestamps có thể đo network round trip sau trừ peer processing và ước lượng offset, nhưng **path asymmetry làm offset estimator bị bias**.
- NTP/chrony/PTP không chỉ là checkbox: cần xem **time source, reach, last offset, RMS/dispersion, servo lock, steps và timestamp layer** đúng cửa sổ.
- **Software vs hardware timestamps**, NIC offload, kernel queueing, packet capture drops và sự thay đổi qua NAT/tunnel/proxy đều có thể làm OWD sai.
- **ICMP RTT, TCP RTT, QUIC RTT, TLS time, HTTP TTFB và total response time** đo những thứ khác nhau; dùng cùng URL/flow/route và request IDs khi đối chiếu.
- Báo **median/p95/p99, sample count, packet loss, jitter definition và uncertainty**, dưới baseline lẫn peak; không lấy trung bình ngắn hạn che đuôi trễ.
- Không dùng hop RTT traceroute để tự cộng/trừ thành OWD giữa routers; router ICMP có thể bị rate-limit.
- Chỉ đề xuất sửa routing, QoS, proxy/backend hoặc time-sync sau khi **tìm đúng ranh giới gây trễ**, có quyền thay đổi, rollback và số đo trước/sau.

**Nguyên tắc cuối:** trước câu “mạng trễ bao nhiêu mili giây một chiều?”, hãy chỉ rõ **packet nào, hướng nào, hai điểm timestamp nào, clocks lệch bao nhiêu, sai số phép đo là bao nhiêu và phần nào là network hay application processing**. Nếu chưa có câu trả lời, đo thêm và kiểm chứng thay vì lấy RTT chia đôi hoặc điều chỉnh hệ thống theo phỏng đoán.

