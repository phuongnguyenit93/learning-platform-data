# Xác định dữ liệu quan sát được và giới hạn phân tích khi QUIC mã hóa

Trong **NETWORK_TROUBLESHOOTING**, nhiều kết nối HTTPS hiện đại sử dụng **HTTP/3 trên QUIC**, thường qua UDP/443, thay vì HTTP/2 trên TCP/443. Khi điều tra “web chậm”, “VPN làm HTTP/3 timeout” hoặc “thấy UDP packet nhưng không đọc được HTTP request”, người vận hành phải phân biệt **thứ thật sự nhìn thấy trong packet capture**, **thứ được suy luận có điều kiện** và **thứ chỉ endpoint mới có thể xác nhận**. QUIC mã hóa phần lớn thông tin vận chuyển và ứng dụng, nên áp dụng nguyên xi phương pháp TCP sequence/ACK hoặc tìm HTTP Host/Status trong pcap thường dẫn tới kết luận sai.

Bài học thuộc chương **UDP và QUIC**, gắn với mục tiêu của module: xuất phát từ triệu chứng, xác định phạm vi ảnh hưởng, kiểm tra DNS, IP, routing, UDP, TLS, HTTP và dùng phép đo cùng log để khoanh vùng nguyên nhân. Trọng tâm không phải phá mã hóa, mà là **biết giới hạn quan sát, chọn điểm đo và loại bằng chứng phù hợp**, tránh sửa firewall, MTU, proxy hoặc tuyến theo phỏng đoán.

> **Phạm vi minh họa:** `api.demo.example` và các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` là địa chỉ phục vụ tài liệu. Không coi chúng là endpoint Internet đang hoạt động. Chỉ kiểm tra đích được phép, bảo vệ pcap và log vì có thể chứa metadata cá nhân hoặc bí mật phiên.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **UDP là dịch vụ datagram**, còn QUIC cung cấp kết nối, bảo mật, phục hồi mất dữ liệu và multiplex stream **ở phía trên UDP**; HTTP/3 chạy trên QUIC chứ không dùng một kết nối TCP.
2. Nhận biết trong pcap các dữ kiện như IP/UDP 5-tuple, độ dài datagram, thời điểm, hướng, ECN/DSCP (nếu có), QUIC version/long-header fields và giới hạn quan sát Connection ID.
3. Phân biệt mức mã hóa **Initial, Handshake, 0-RTT, 1-RTT**, biết trường hợp nào Wireshark có thể giải mã QUIC Initial v1 từ dữ liệu công khai và trường hợp nào phải có khóa từ endpoint.
4. Nêu rõ vì sao packet capture thụ động thông thường **không thể đọc HTTP/3 method/path/status, ACK ranges, packet numbers và connection close reason** của traffic 1-RTT mà không có thông tin giải mã phù hợp.
5. Giải thích sự khác nhau giữa **gói UDP**, **gói QUIC**, **QUIC Connection ID** và một “kết nối” khi NAT rebinding hoặc migration đổi IP/port.
6. Kết hợp pcap tại nhiều ranh giới, client/server metrics, **qlog**, TLS/QUIC logs, HTTP logs và phép thử TCP/HTTP/2 đối chứng để phân biệt UDP blocked, handshake failure, loss recovery, MTU và lỗi ứng dụng.
7. Viết báo cáo có mức chắc chắn: dữ kiện quan sát trực tiếp, giả thuyết được hỗ trợ, giới hạn do mã hóa và phép đo tiếp theo.

## 2. Phân lớp đúng trước khi xem packet

| Lớp | Chức năng trong luồng HTTP/3 | Dữ kiện có thể kiểm tra |
| --- | --- | --- |
| **DNS** | Trả A/AAAA và có thể HTTPS/SVCB cho đích, thông báo endpoint/khả năng giao thức | Resolver, kết quả tên miền, cache, DNS policy/DoH |
| **IP/routing** | Chọn nguồn, đường đi, next hop, VLAN/VPN, NAT, ACL | Route, interface, flow logs, TTL/Hop Limit, IP trước–sau NAT |
| **UDP** | Gửi datagram không có handshake, ACK hay reliability của riêng UDP | IP/UDP 5-tuple, cổng, chiều, payload size, thời gian |
| **QUIC transport** | Kết nối được bảo mật, stream, packet/ACK/loss recovery, congestion control, path validation/migration | Header metadata có giới hạn, endpoint metrics, qlog, log QUIC |
| **TLS 1.3 trong QUIC** | Thỏa thuận bảo mật, xác thực server, thiết lập keying material | Một phần thông tin Initial, TLS/QUIC handshake logs và lỗi endpoint |
| **HTTP/3** | Semantics HTTP, header/data, response status, request ID ở ứng dụng | Browser/server/proxy HTTP logs, client HTTP version, qlog khi phù hợp |

```mermaid
flowchart LR
    C["Client / trình duyệt"] --> D["DNS A/AAAA + HTTPS/SVCB hoặc Alt-Svc"]
    D --> Q["UDP datagrams"]
    Q --> T["QUIC: TLS 1.3, stream, ACK/loss"]
    T --> H["HTTP/3 request/response"]
    H --> S["Server / reverse proxy / CDN"]
    P["pcap thụ động"] -. "Đọc IP/UDP metadata, một phần QUIC header" .-> Q
    L["Endpoint qlog + app logs"] -. "Thấy kết quả, stream, ACK/loss, lỗi" .-> T
```

**UDP không có khái niệm “Connected” tương đương bắt tay TCP ba bước.** Một UDP socket có thể được gọi `connect()` ở API để cố định peer và nhận lỗi thuận tiện, nhưng việc đó không tạo TCP handshake hay chứng minh peer phản hồi. QUIC xây dựng một cơ chế kết nối riêng trên UDP, sử dụng TLS 1.3 và các frame được bảo vệ.

### 2.1. TCP HTTPS và QUIC HTTPS không cùng dấu vết

| Thuộc tính | HTTP/1.1 hoặc HTTP/2 trên TCP + TLS | HTTP/3 trên QUIC + TLS 1.3 |
| --- | --- | --- |
| Lớp vận chuyển bên dưới | TCP | UDP |
| Thiết lập transport | TCP SYN/SYN-ACK/ACK | QUIC Initial/Handshake trên UDP |
| Bảo mật | TLS chạy trên TCP | TLS handshake tích hợp trong QUIC |
| TCP SEQ/ACK trong pcap | Có thể đọc header TCP khi bắt đúng chặng | **Không có** TCP SEQ/ACK để đọc |
| Khôi phục mất dữ liệu | TCP retransmission bytes/segments | QUIC packet/ACK/loss recovery ở cấp QUIC |
| Multiplex HTTP | HTTP/2 streams trên một TCP byte stream | HTTP/3 streams trên QUIC |
| Trạng thái ứng dụng trong pcap thụ động | HTTP body/header vẫn được TLS mã hóa | HTTP/3 frame và nội dung được QUIC mã hóa |
| Công cụ trực tiếp có ích | tcpdump TCP + Wireshark TCP + app logs | pcap UDP/QUIC + qlog/client/server metrics |

**Không tìm `tcp.analysis.retransmission` trên một HTTP/3 connection rồi kết luận “không mất gói”.** QUIC truyền trên UDP và có cách đánh số, ACK và phục hồi riêng; phải nhìn QUIC endpoint hoặc dữ liệu giải mã được phép.

## 3. Dữ liệu nhìn thấy được trong pcap thụ động

Một capture trên router, switch mirror, host hoặc thiết bị biên thường thấy **IP header, UDP header và các byte UDP payload** nếu không bị encapsulation che ở điểm bắt. Với QUIC, phần payload có cấu trúc nhưng phần lớn dữ liệu được bảo vệ.

| Trường | Thường thấy từ pcap UDP/QUIC? | Giới hạn diễn giải |
| --- | --- | --- |
| Timestamp packet | Có, theo đồng hồ/độ chính xác của điểm bắt | Lệch giờ, buffering hoặc sampling làm thời điểm không đồng nhất |
| Source/destination IP | Có trên đoạn IP đang bắt | NAT, VPN, proxy làm IP đổi theo chặng |
| Source/destination UDP port | Có | `443` thường gặp cho HTTP/3 nhưng không độc quyền; QUIC có thể dùng port khác |
| IP version, TTL/Hop Limit | Thường có | TTL/Hop Limit tại một điểm không cho biết toàn bộ route |
| DSCP/ECN | Có nếu header được thu | Giá trị có thể bị rewrite; ECN marking không tự cho biết QUIC phản ứng ra sao |
| IP total length / UDP length | Có | UDP datagram có thể chứa nhiều QUIC packet, padding, hoặc bị offload |
| Hướng và nhịp UDP traffic | Có khi capture đủ hai chiều | Thiếu phản hồi có thể do capture/route, chưa chắc server im lặng |
| QUIC long-header form, version | Với packet QUIC định dạng được nhận dạng và không bị che bởi outer tunnel | Có các trường header không mã hóa nhưng payload vẫn bị bảo vệ |
| QUIC long-header Destination/Source Connection ID | Có ở packet format tương ứng | CID không phải định danh người dùng; CID có thể đổi và chứa routing information |
| QUIC Retry/Version Negotiation | Có thể phân loại ở giai đoạn handshake | Không bảo đảm một trace thụ động chứng minh handshake hoàn tất |
| QUIC short-header 1-RTT | Có thể nhận dạng bằng ngữ cảnh/heuristic | Không hiển thị rõ length của DCID nếu không biết ngữ cảnh; packet number được bảo vệ |
| HTTP method, URL path, status, cookies | **Không đọc trực tiếp** với traffic 1-RTT mã hóa | Phải dùng log endpoint hoặc giải mã được cấp quyền |
| QUIC ACK ranges, stream offsets, frame types | **Không đọc trực tiếp** trong encrypted 1-RTT | Cần endpoint qlog/keys, decoder và tương quan phiên |

**Cần tách “một UDP datagram” và “một QUIC packet”.** QUIC có thể *coalesce* nhiều packet (ví dụ Initial và Handshake) vào **một UDP datagram**. Ngược lại, offload GSO/GRO có thể làm capture ở host hiển thị packet lớn hoặc gộp/tách khác packet ngoài dây. Vì vậy, **đếm số datagram UDP không bằng đếm số packet QUIC hoặc số request HTTP**.

### 3.1. Ví dụ hai dòng pcap

```text
10:10:00.001  192.0.2.10:53028 -> 198.51.100.20:443 UDP len 1200
10:10:00.033  198.51.100.20:443 -> 192.0.2.10:53028 UDP len 1200
```

Với đúng capture đủ dữ liệu, có thể nói đã thấy **datagram UDP hai chiều** giữa IP/port đó, cách nhau 32 ms theo đồng hồ điểm bắt. **Chưa thể nói**:

- RTT QUIC chính xác là 32 ms; một datagram phản hồi có thể chứa nhiều QUIC packet khác, ACK delay và xử lý khác nhau.
- TLS đã hoàn tất, server certificate hợp lệ hoặc HTTP trả `200`.
- Hai datagram tương ứng một request, một ACK hoặc một stream.
- Không có packet loss nếu một bản ghi chỉ gồm hai datagram.

Để liên kết với handshake, cần giải mã/nhận dạng QUIC header đúng version, phân tích sequence thời gian và sử dụng log endpoint khi có.

## 4. QUIC packet header: phần công khai và phần được bảo vệ

QUIC v1 (định dạng chuẩn trong RFC 9000/9001) dùng hai dạng header chính: **long header** chủ yếu trong quá trình khởi tạo và một số packet đặc biệt; **short header** thường cho dữ liệu 1-RTT sau khi thiết lập. Không áp các chi tiết định dạng v1 một cách máy móc cho QUIC version khác.

### 4.1. Long header

Trong QUIC v1, các trường cơ bản có thể quan sát ở long header:

- Header form/packet type ở mức nhận dạng tương ứng.
- **Version** (ví dụ QUIC v1 sử dụng mã phiên bản trên wire).
- **Destination Connection ID (DCID)** và **Source Connection ID (SCID)** với độ dài trong header.
- Với **Initial**, có token length/token field và packet length theo định dạng; một số trường như packet number thuộc phần header được **header protection** bảo vệ.
- Với **Retry**, packet mang token được server yêu cầu client sử dụng khi gửi lại Initial; token là **opaque**, không giải thích nội dung token nếu không biết định dạng riêng của server.
- **Version Negotiation** có format đặc biệt để trao đổi phiên bản; không nên xem riêng packet VN thụ động là bằng chứng xác thực hoặc bằng chứng application handshake thành công.

```mermaid
flowchart TD
    U[UDP payload] --> Q{Có vẻ là QUIC?}
    Q -->|Long header| L[Kiểm version, CID, loại packet, kích thước]
    Q -->|Short header| S[Đánh dấu context connection / CID và size / thời gian]
    L --> E{Có khả năng giải mã Initial?}
    E -->|Đúng QUIC version và tool hỗ trợ| I[Một phần TLS ClientHello/transport metadata]
    E -->|Không| M[Giữ ở mức metadata]
    S --> K{Có endpoint key log/qlog hợp lệ?}
    K -->|Có| D[Phân tích ACK / stream / lỗi với ngữ cảnh và quyền]
    K -->|Không| M
```

**Long header không đồng nghĩa “không mã hóa”.** Cấu trúc header có một số trường công khai, nhưng nội dung frame/payload của Initial/Handshake/0-RTT đều cần cơ chế giải mã thích hợp; packet number có thể được bảo vệ bởi header protection. Đặc biệt, **đừng đọc packet number trực tiếp từ các byte thô** mà chưa xử lý header protection.

### 4.2. Short header và những tín hiệu có điều kiện

Packet **1-RTT** của QUIC v1 thường dùng short header. Với thiết bị quan sát thụ động:

- Một số bit cố định và **spin bit** theo quy định của version có thể hiện diện; phần còn lại của header, nhất là **packet number**, được bảo vệ.
- **Destination Connection ID** có thể hiện diện nhưng độ dài **không tự mô tả** trong short header; decoder cần ngữ cảnh kết nối.
- CID có thể **zero-length** trong một số bối cảnh được phép, hoặc được thay đổi/luân phiên vì migration, load balancing và quyền riêng tư.
- Payload chứa các frame (ACK, STREAM, CONNECTION_CLOSE, PING, v.v.) được mã hóa; **không biết frame nào hiện diện chỉ bằng nhìn độ dài UDP datagram**.
- Không thể dùng một giá trị 5-tuple duy nhất hoặc một CID duy nhất làm định danh bất biến cho mọi phiên.

**Spin bit không phải đồng hồ RTT bảo đảm.** Một số endpoint có thể không cung cấp tín hiệu spin hữu ích hoặc vô hiệu hóa/ngẫu nhiên theo điều kiện bảo vệ quyền riêng tư; routing, reordering, ACK behavior và capture sampling làm ước tính RTT sai lệch. Không được viết “RTT = chênh hai packet UDP liên tiếp” hoặc “spin bit không đổi = zero latency”.

## 5. Các mức mã hóa QUIC và dữ liệu có thể giải mã

QUIC tích hợp **TLS 1.3** nhưng không truyền TLS record trên TCP như HTTPS/2. TLS cung cấp bí mật cho các **encryption levels** khác nhau; mức nào giải mã được phụ thuộc vào version, packet và việc có bí mật phiên hợp lệ.

| Mức/loại QUIC packet | Bảo vệ nội dung | Khả năng quan sát khi không có secret từ endpoint |
| --- | --- | --- |
| **Initial** (QUIC v1) | Được mã hóa bằng khóa **có thể suy ra công khai** từ thông tin header/QUIC v1 salt | Tool hỗ trợ có thể giải mã QUIC Initial để xem một phần TLS ClientHello và thông số trao đổi ban đầu; **không phải mã hóa riêng tư mạnh cho Initial** |
| **Handshake** | Khóa bắt nguồn từ TLS handshake secrets | Không giải mã được chỉ từ Initial/DCID; cần secrets từ endpoint nếu phân tích sâu |
| **0-RTT** | Bảo vệ bằng secrets gắn với phiên được nối lại | Không giải mã công khai chỉ bằng quan sát UDP; chỉ có trong ngữ cảnh session resumption phù hợp |
| **1-RTT** | Application traffic keys, với khả năng key update | Mã hóa QUIC frames/HTTP/3; cần secrets/log từ endpoint để xem nội dung |
| **Retry** | Không mang encrypted application frames như 1-RTT; có cơ chế integrity riêng cho Retry | Có thể thấy việc Retry và token opaque, không suy được thông tin xác thực người dùng |
| **Version Negotiation** | Định dạng điều khiển đặc biệt trong giai đoạn chọn version | Thấy version list/metadata tùy decoder; không dựa vào một packet riêng để kết luận kết nối đã xác thực |

### 5.1. Vì sao Initial có thể bị giải mã mà HTTPS vẫn được bảo vệ?

Ở **QUIC v1**, initial secrets được dẫn xuất từ **DCID của client Initial** và salt của phiên bản theo thuật toán công khai. Vì thế một Wireshark phiên bản phù hợp, có đủ packet Initial và ngữ cảnh, **có thể** giải mã Initial mà không cần private key hoặc key log. Điều này cho phép thấy các **TLS ClientHello fields** nằm trong CRYPTO frames của Initial, chẳng hạn danh sách ALPN được client đề xuất và SNI ở những cấu hình không che bằng ECH.

Nhưng:

- **Giải mã được Initial không đồng nghĩa giải mã được Handshake, 0-RTT hay 1-RTT.**
- **ClientHello có thể chưa được thu đầy đủ**; packet thiếu, capture bắt muộn, QUIC version khác hoặc dissector không hỗ trợ khiến Wireshark không dựng được nội dung.
- **SNI không nhất thiết đọc được hostname đích thật.** TLS Encrypted ClientHello (**ECH**) có thể che ClientHello Inner; thông tin quan sát được có thể chỉ là tên công khai trong ClientHello Outer hoặc một phần metadata. Không quy SNI hiển thị thành domain người dùng thực sự yêu cầu.
- **Client đề xuất ALPN `h3` không chứng minh server đã chọn HTTP/3.** ALPN negotiation result do server quyết định và thông tin xác nhận trong EncryptedExtensions được bảo vệ ở handshake level.
- **QUIC Initial là dữ liệu chưa nên coi là riêng tư**, nhưng vẫn chứa metadata cần quản lý đúng chính sách.

### 5.2. TLS secrets/keys ở đâu?

Khóa phục vụ giải mã Handshake/1-RTT là bí mật phiên từ **endpoint hoặc môi trường giải mã được ủy quyền**. Có thể sử dụng TLS key log của **client/server mà người điều tra có quyền vận hành**, khi ứng dụng hỗ trợ cơ chế xuất key log tương thích với Wireshark. Không phải mọi QUIC implementation hỗ trợ cùng format/tùy chọn, và không có một biến môi trường áp dụng cho tất cả.

**Không thể dùng chỉ private key của chứng chỉ server để tự động giải mã mọi QUIC traffic**: TLS 1.3 có các bí mật phiên độc lập từ quá trình bắt tay. **Không thu thập, xuất hoặc chia sẻ traffic secrets của người dùng trong sản xuất chỉ để xem một request.** Nếu cần key log, chỉ dùng lab cô lập hoặc quy trình debug được phê duyệt, hạn chế quyền, ghi thời điểm, xóa secrets theo chính sách.

## 6. Những thứ pcap thụ động không thể tự trả lời

| Câu hỏi | pcap không có key log/qlog trả lời được không? | Nguồn đáng tin hơn |
| --- | --- | --- |
| Có UDP datagram tới IP/port máy đích? | **Có**, nếu bắt đúng chặng và filter | Pcap hai đầu, cloud flow logs |
| QUIC v1 Initial/Retry/Handshake packet có xuất hiện? | **Có thể**, nếu packet format được nhận dạng | Wireshark/QUIC decoder, endpoint handshake log |
| TLS ClientHello có đề xuất ALPN `h3`? | **Có thể** từ Initial v1 đã giải mã | Client TLS log, Wireshark khi giải mã được |
| ALPN được server chọn là gì? | **Không thể xác quyết** từ plaintext UDP thụ động | Client/server TLS/QUIC logs, kết quả công cụ HTTP |
| HTTP method/path/query/header/status là gì? | **Không** với traffic 1-RTT mã hóa | Browser devtools, server/proxy/access logs |
| QUIC packet number hoặc ACK ranges cho 1-RTT? | **Không**, chúng được bảo vệ/mã hóa | Endpoint qlog hoặc pcap có secrets phù hợp |
| Một QUIC packet có bị mất không? | **Không thể kết luận chắc** chỉ từ nhịp UDP | qlog sent/received/lost, pcap cả hai đầu và packet identity |
| Một stream đã reset/HTTP/3 GOAWAY? | **Không nhìn trực tiếp** trong encrypted payload | Endpoint qlog và HTTP/3 logs |
| RTT/RTT variance, cwnd, bytes-in-flight? | Không trực tiếp, spin bit chỉ cung cấp gợi ý hạn chế | QUIC transport metrics và qlog |
| Vì sao handshake/connection bị đóng? | Thường không thể xác định nguyên nhân chỉ qua pcap mã hóa | Endpoint close/error reason, TLS logs, firewall logs |
| NAT rebinding hay connection migration thực sự? | Có thể thấy tuple/CID đổi, **chỉ đủ gợi ý** | Endpoint path validation/migration logs và topology |
| Server đã trả HTTP `200`? | **Không** từ UDP datagram mã hóa | Client HTTP result hoặc server response log |

**Mức diễn giải tối thiểu đúng:** “Thấy UDP datagram hai chiều tại gateway” khác hoàn toàn với “QUIC handshake xong”, “HTTP/3 đã chạy” hoặc “server không mất dữ liệu”. Mỗi bước cần một chứng cứ bổ sung.

## 7. UDP/443 không tự chứng minh HTTP/3

QUIC thường dùng UDP/443, nhưng port này không bảo đảm một datagram thuộc QUIC/HTTP/3. Có thể là một protocol UDP khác, gói tự tạo, traffic VPN/proxy hoặc QUIC phục vụ ứng dụng không phải HTTP/3. Ngược lại, QUIC hợp lệ có thể dùng **UDP port khác 443**.

Để nhận diện đáng tin hơn:

1. Xác định **IP và port** từ phiên thực tế trên client; ghi DNS, proxy và NAT.
2. Kiểm tra packet content bằng dissector QUIC có hỗ trợ version; xem **long-header/version/CID** khi có.
3. Đối chiếu client/server protocol result, ví dụ công cụ HTTP xác nhận `HTTP/3` hoặc access log của server ghi protocol.
4. Khi có QUIC 1-RTT short-header không đủ ngữ cảnh, ghi “UDP traffic có khả năng là QUIC theo phiên đã xác thực ở endpoint”, không khẳng định chỉ từ byte đầu hoặc cổng UDP.

Với **HTTP/3**, header HTTP/3 sử dụng QPACK, request body/headers và frames HTTP/3 nằm trong QUIC streams được mã hóa. Cố tìm chuỗi `GET /path` hoặc `HTTP/3 200` trong pcap bình thường thường không có ý nghĩa. Khi endpoint báo HTTP status, đó là thông tin từ ứng dụng, không phải trường công khai trong UDP.

## 8. Connection ID, NAT rebinding và migration

TCP thường được xác định bằng 5-tuple (source/destination IP, source/destination port, protocol) trong một phiên tại một vị trí. **QUIC được thiết kế để connection có thể tồn tại khi địa chỉ mạng hoặc cổng UDP thay đổi**. QUIC Connection ID (CID) giúp endpoint/thiết bị biên liên kết một số đường đi với cùng connection.

Ví dụ giả định:

```text
Trước khi đổi mạng: 192.0.2.10:51001 -> 198.51.100.20:443 UDP
Sau khi đổi NAT:  192.0.2.10:62044 -> 198.51.100.20:443 UDP
Hoặc client chuyển Wi-Fi -> mạng di động, IP nguồn cũng thay đổi
```

Nếu endpoint QUIC hỗ trợ và cho phép migration/path validation, hai 5-tuple **có thể** thuộc cùng một QUIC connection. Nhưng cũng có thể là **hai connection mới**, hoặc CID được thay đổi/ẩn để chống correlation. Do đó:

- **Thấy IP/port đổi không đủ chứng minh reconnect** hoặc connection bị mất.
- **Thấy CID giống nhau không tự xác nhận** một connection đã được endpoint chấp nhận path mới, vì có thể có điều kiện routing, reuse, capture thiếu, hoặc format/version khác.
- **Short-header CID length** không self-describing; cần biết ngữ cảnh và packet version trước khi lọc CID.
- QUIC có thể phát **NEW_CONNECTION_ID/RETIRE_CONNECTION_ID** trong 1-RTT encrypted frames; passive observer không đọc được danh sách CID mới từ payload mã hóa.
- **NAT rebinding** khác **active connection migration**: một sự thay đổi do NAT mapping có thể xảy ra dù client không chủ động chuyển mạng; endpoint vẫn cần xử lý đường đi phù hợp.
- **Stateless reset** có thể kết thúc kết nối trong một số tình huống, nhưng packet bên ngoài có dạng khó phân biệt với dữ liệu ngẫu nhiên nếu không biết reset token/keys; không khẳng định “server stateless reset” chỉ từ UDP packet ngắn lạ.

### 8.1. Quan sát connection khi đường đi thay đổi

```mermaid
sequenceDiagram
    participant C as QUIC Client
    participant N as NAT / mạng
    participant S as QUIC Server
    C->>N: UDP từ IP:port A
    N->>S: QUIC packets theo tuple A
    Note over C,N: NAT mapping hoặc network path thay đổi
    C->>N: UDP từ IP:port B
    N->>S: QUIC packets theo tuple B
    S-->>C: Phản hồi / path validation theo QUIC
    Note over C,S: Connection có thể tiếp tục hoặc không, phải xem endpoint log
```

**Connection ID còn có tác động bảo mật/quyền riêng tư.** Một số triển khai encode thông tin routing/load balancing trong CID; không tự diễn giải các byte CID như mã khách hàng hoặc danh tính. Hạn chế lưu CID lâu dài và không dùng nó để theo dõi người dùng trái mục đích được phép.

## 9. QUIC loss recovery không giống TCP retransmission

QUIC có **packet number spaces** và ACK frames, nhưng nội dung ACK/packet number dùng cho 1-RTT được bảo vệ. Khi thông tin đã truyền trong packet bị mất, QUIC **không retransmit nguyên packet number như TCP có thể lặp lại một khoảng SEQ**. Thay vào đó, QUIC có thể gửi lại những **frames/thông tin cần phục hồi** trong **packet mới có packet number mới**.

Hệ quả:

- Không tìm cùng “UDP payload lặp lại” để đếm QUIC retransmission như cách xem TCP SEQ trùng.
- **UDP datagram trùng size** không chứng minh resend cùng frame; có thể là các stream data khác, padding, ACK/PING hoặc packet coalescing.
- Thiếu một packet tại một điểm bắt không tự chứng minh loss; capture có thể bị sampling, dropped records hoặc điểm thu không nhìn đầy đủ.
- **ACK ranges** và loss detection của QUIC nằm bên trong encrypted payload. Nếu chỉ có pcap thụ động thông thường, **không được** viết “server retransmit QUIC packet #123” như quan sát trực tiếp.
- QUIC stream độc lập giúp tránh **TCP byte-stream head-of-line blocking** giữa các stream ở tầng transport; nhưng mất packet và congestion-control vẫn có thể làm trễ request, nhất là khi nhiều stream chia sẻ một congestion window/đường mạng.

### 9.1. Nguồn nào đo loss và RTT chính xác hơn?

**Endpoint metrics/qlog** có thể cung cấp:

- Packet sent/received/lost theo packet number space và encryption level (theo khả năng implement).
- ACK received, ACK ranges, loss detection, PTO (*Probe Timeout*), RTT estimate, RTT variance.
- Congestion window, bytes in flight, pacing, ECN validation/feedback.
- Stream data, stream reset, flow control và transport/application errors.
- Path validation, migration, CID updates, handshake state và close reason.

Không phải mọi endpoint công bố đầy đủ các trường. **qlog là định dạng logging/cấu trúc sự kiện**, không tự bật trên mọi triển khai. Cần biết version/implementation, lấy dữ liệu phù hợp và tránh tiết lộ secrets hoặc request metadata.

### 9.2. PTO khác TCP RTO

QUIC có cơ chế loss recovery và **Probe Timeout (PTO)** để kích hoạt gửi probe khi thiếu thông tin ACK. QUIC tính thời điểm liên quan từ RTT, RTT variance và quy tắc ACK delay theo trạng thái kết nối, chứ không dùng nguyên timer TCP RTO cho một UDP datagram.

Trong pcap không có khóa, khoảng trống 300 ms rồi thấy UDP datagram mới **không đủ** kết luận “PTO=300 ms”. Nó có thể là application idle, pacing, ACK-eliciting packet, keepalive hoặc đường probe khác. Hãy tra qlog/transport metrics và timeline ứng dụng.

### 9.3. Spin bit: phép đo RTT ở mạng với giới hạn rõ ràng

Với một số QUIC v1 short-header packets, **spin bit** có thể được phản ánh để bên quan sát mạng ước lượng RTT. Nhưng:

1. Endpoint có thể làm tín hiệu không hữu ích vì quyền riêng tư hoặc thiết lập implementation.
2. Spin hoạt động theo packet direction và trạng thái kết nối, không đồng nhất với mỗi packet mới.
3. ECMP, NAT rebinding, reordering, capture drops, proxy hoặc migration gây nhiễu mẫu.
4. Không quan sát được ACK delay/packet number trong encrypted 1-RTT payload.
5. Không được dùng một hoặc hai packet làm cơ sở khẳng định RTT p99 hoặc retransmission.

Khi cần RTT phục vụ chẩn đoán, ưu tiên **qlog/endpoint RTT metrics**, và ghi spin-bit chỉ là một phép ước lượng bổ trợ khi đủ điều kiện.

## 10. QUIC handshake: khoanh vùng từng ranh giới

Đối với kết nối mới, một trace có thể có client **Initial**, server Initial/Handshake, các trao đổi tiếp theo và 1-RTT traffic. **Client Initial trong QUIC v1 được padding để UDP datagram chứa Initial có ít nhất 1200 byte** (theo các điều kiện giao thức), nhằm kiểm tra khả năng đường mang datagram tối thiểu. Điều này khiến việc đo UDP datagram khoảng 1200 byte hữu ích khi nghi firewall/MTU, nhưng kích thước 1200 **không tự chứng minh** đó là Initial QUIC.

### 10.1. Phân biệt những trạng thái thường bị gộp

| Bước | Có thể thấy thụ động? | Bằng chứng để xác nhận |
| --- | --- | --- |
| DNS và lựa chọn endpoint | DNS có thể nhìn thấy nếu không bị DoH/DoT mã hóa và bắt đúng điểm | Client DNS logs, kết quả resolver |
| Client phát UDP datagram | Có trên điểm capture tương ứng | Pcap client, IP/port/timestamp |
| Client Initial QUIC v1 | Có thể phân loại/decrypt Initial nếu capture đủ và dissector hỗ trợ | Wireshark, endpoint initial log |
| Server nhận Initial | **Không** chứng minh từ client pcap | Server edge capture/QUIC log |
| Server gửi response/Retry | Thấy UDP response ở chặng được bắt; có thể nhận dạng header | Server/client capture, Retry log, token handling |
| TLS handshake thành công | Không chỉ từ thấy datagram hai chiều | Client/server handshake completion logs |
| Client/Server xác nhận 1-RTT keys | Chỉ gợi ý từ short-header traffic | Endpoint QUIC/TLS state |
| HTTP/3 được thương lượng và request trả response | Không từ encrypted 1-RTT payload đơn thuần | Client HTTP version/status, server access log |

**Retry** là cơ chế tùy chọn giúp server xác minh địa chỉ nguồn trước khi dành nhiều tài nguyên. Token trong Retry/Initial có thể thấy ở wire format nhưng **opaque**; không dùng token đó làm bằng chứng client đã đăng nhập hay đã vượt qua xác thực ứng dụng.

### 10.2. Anti-amplification và đường trả lời

Trước khi xác minh địa chỉ của client, QUIC server có các giới hạn **anti-amplification**: nó không được gửi vượt một tỷ lệ nhất định so với số byte đã nhận trên đường chưa được xác minh. Trong QUIC v1, giới hạn phổ biến là **3 lần số byte nhận được** trước khi address validation, với các điều kiện cụ thể theo giao thức.

Điều này có thể làm handshake chậm nếu packet từ client mất, server không nhận thêm dữ liệu để mở ngân sách hoặc đường trả lời bị mất. Nhưng một capture thấy “server dừng sau vài datagram” **không đủ** kết luận anti-amplification: cần server trace cho **address validation state, bytes received/sent, QUIC error** và so đường đi/về.

### 10.3. Không nhầm TLS 1.3 trong QUIC với TLS/TCP

`openssl s_client -connect host:443` thông thường kiểm tra **TLS trên TCP**, không trực tiếp kiểm tra QUIC/HTTP/3. Một kết quả thành công ở TCP/443 chứng minh endpoint TCP/TLS tương ứng, **không chứng minh UDP/443 được phép hoặc QUIC đã thiết lập**. Ngược lại, UDP/443 bị chặn không nhất thiết làm HTTP/2/TCP/443 thất bại.

Khi client báo lỗi TLS trong HTTP/3, xem QUIC/TLS handshake logs, chứng chỉ/hostname/SNI, ALPN, TLS settings và client error code. **Không suy loại lỗi TLS** từ độ dài UDP datagram.

## 11. HTTP/3 discovery, fallback và phép thử đối chứng

Một trình duyệt hoặc client có thể biết server hỗ trợ HTTP/3 qua **Alt-Svc** do dịch vụ công bố, bản ghi **HTTPS/SVCB** của DNS hoặc cấu hình ứng dụng/URL. Việc **thấy Alt-Svc** không có nghĩa request hiện tại đã dùng HTTP/3: client có thể dùng HTTP/2 rồi thử chuyển sau, hoặc fallback theo chính sách.

Các kiểm tra cần phân biệt:

| Câu hỏi | Phép kiểm phù hợp |
| --- | --- |
| Client phân giải endpoint nào? | DNS A/AAAA, HTTPS/SVCB nếu triển khai, proxy/DoH/split DNS |
| Client thực tế dùng HTTP version nào? | `curl -w '%{http_version}'`, browser DevTools Protocol column hoặc server logs |
| HTTP/3 bắt buộc có dùng được không? | Client/build hỗ trợ `curl --http3-only` tới URL được phép |
| HTTP/2 qua TCP hoạt động không? | `curl --http2` hoặc công cụ HTTP/2 tương ứng |
| UDP/443 có đi/về không? | Client/server pcap ở cả hai phía firewall/VPN/NAT |
| HTTP/3 thất bại vì TLS hay routing/MTU? | Endpoint QUIC logs, capture ranh giới, kết quả size-sensitive |

### 11.1. Ví dụ lệnh curl trên Linux/macOS

```bash
# Xác nhận bản curl có hỗ trợ HTTP/3 hay không
curl --version

# Kiểm tra HTTP version thực tế của phiên mặc định
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} http=%{http_code} version=%{http_version} total=%{time_total}s\n' \
  'https://api.demo.example/health'

# Khi curl được build với HTTP/3 support: ép chỉ HTTP/3; báo lỗi nếu không chạy được
curl --http3-only -v --connect-timeout 3 --max-time 12 \
  'https://api.demo.example/health'

# So đối chứng HTTP/2 qua TCP với cùng hostname/URL
curl --http2 -v --connect-timeout 3 --max-time 12 \
  'https://api.demo.example/health'
```

**Kiểm tra `curl --version`**: không phải mọi bản curl được build với thư viện QUIC/HTTP3; nếu thiếu, `--http3-only` có thể báo không hỗ trợ trước khi gửi lưu lượng. `--http3` (khác `--http3-only`) có thể sử dụng logic thử/fallback tùy phiên curl; muốn biết đã thật sự dùng HTTP/3, **luôn ghi `http_version` và verbose output**. `--http2` cũng không bảo đảm server chọn HTTP/2: ghi kết quả ALPN/protocol thực tế.

**Không đánh đồng timeout:** `--connect-timeout` và `--max-time` là giới hạn của công cụ, không phải timer QUIC PTO. HTTP `200` cho biết ứng dụng trả phản hồi trên URL đó; HTTP `403/5xx` cho biết request đã đến tầng có thể tạo HTTP response, không tự chứng minh toàn bộ đường mạng khỏe.

### 11.2. Windows PowerShell

```powershell
# curl.exe tránh alias curl trong một số phiên PowerShell cũ
curl.exe --version
curl.exe -sS -o NUL --connect-timeout 3 --max-time 12 -w 'peer=%{remote_ip} http=%{http_code} version=%{http_version} total=%{time_total}s\n' 'https://api.demo.example/health'

# Chỉ khi curl.exe phiên bản đó hỗ trợ HTTP/3
curl.exe --http3-only -v --connect-timeout 3 --max-time 12 'https://api.demo.example/health'
curl.exe --http2 -v --connect-timeout 3 --max-time 12 'https://api.demo.example/health'
```

Nếu trình duyệt dùng HTTP/3 nhưng `curl.exe` không hỗ trợ, **không thể lấy lỗi curl thiếu feature làm bằng chứng UDP/QUIC bị chặn**. Dùng browser DevTools/NetLog hoặc một công cụ QUIC được triển khai trong lab với quyền phù hợp.

## 12. Bắt gói và đọc Wireshark đúng khả năng

### 12.1. tcpdump chỉ cung cấp byte và metadata theo điểm bắt

Trên Linux tại điểm được phép:

```bash
# Thay eth0 bằng interface thực và IP khi cần. Giữ ICMP để theo dõi MTU/lỗi.
sudo tcpdump -i eth0 -nn -s 0 -w quic-udp.pcap \
  '(udp port 443 or icmp or icmp6)'

# Có thể thu gọn theo IP peer thực để giảm dữ liệu nhạy cảm
sudo tcpdump -i eth0 -nn -s 0 -w quic-peer.pcap \
  'host 198.51.100.20 and (udp or icmp or icmp6)'
```

Dừng bằng Ctrl+C sau cửa sổ tái hiện. Hai bộ lọc trên là **capture filter BPF**; `host 198.51.100.20` không còn khớp tại điểm đã đổi địa chỉ qua NAT hoặc proxy, và không nhất thiết bao gồm các packet ICMP cần tìm nếu packet quote khác. Nếu cần chứng minh ICMP PTB phản hồi đến host, bắt ICMP riêng ở điểm thích hợp.

Không nên để `-s 0` chạy lâu trên lưu lượng rộng trong sản xuất: nó lưu toàn bộ payload (dù mã hóa vẫn có metadata nhạy cảm), dễ tiêu thụ dung lượng; sử dụng filter, thời gian và chính sách lưu trữ thích hợp. Capture trên interface `any` hoặc NIC có **UDP GSO/GRO/offload** có thể hiển thị packet gộp/nhân bản khác wire, vì thế phải xác định điểm đo và giới hạn trước khi đếm datagram.

### 12.2. Wireshark display filters

```text
# Chọn riêng từng biểu thức tùy phiên bản dissector
udp.port == 443
udp && ip.addr == 198.51.100.20
quic
quic.version
quic.dcid
quic.scid
icmp
icmpv6
dns

# Nhìn đối chứng TCP nếu cùng endpoint hỗ trợ
tcp.port == 443
```

Đây là **display filters**, không phải syntax của `tcpdump`. Trường QUIC cụ thể và cách đặt tên (ví dụ version/CID/packet type) **tùy phiên bản Wireshark**, và một bộ lọc như `quic.version` chỉ có tác dụng nếu dissector thật sự nhận dạng QUIC. Trong bản hiển thị có thể phải bật **Decode As… QUIC** cho cổng không chuẩn; không ép decoder QUIC rồi coi mọi frame phân tích được là bằng chứng gói hợp lệ.

### 12.3. Trình tự kiểm tra một phiên QUIC

1. **Chọn điểm đo, interface và khung giờ**; đồng bộ timestamp với app log, tránh mất gói do capture.
2. Ghi **IP/port trước và sau NAT**, chú ý UDP port client có thể thay đổi; nhận diện endpoint đúng từ DNS hoặc client result.
3. Lọc UDP flow, xem **packet size/direction/rate/time gap**; kiểm tra có cả client→server và server→client.
4. Thử nhận dạng **Initial/version/Retry/Handshake**; nếu là QUIC v1 và có đủ dữ liệu, để Wireshark xử lý Initial decryption.
5. Ghi **những trường thực sự hiển thị**: version, DCID/SCID, token opaque, ClientHello được giải mã nếu đủ; tuyệt đối không gọi một chuỗi byte mã hóa là “HTTP body”.
6. Nếu chỉ thấy short-header encrypted packets, ghi rõ **không quan sát ACK/packet numbers/HTTP status** từ pcap này.
7. Kết hợp **HTTP version và status từ client**, qlog/server log, flow logs hoặc bản bắt tại peer để xác minh chặng.
8. Kết luận theo ranh giới cuối thấy dữ liệu, nêu các biến còn chưa xác minh; tránh suy “QUIC đang retransmit” chỉ từ UDP time gaps.

### 12.4. Ví dụ về giới hạn một pcap

```text
Client pcap:
  UDP 192.0.2.10:55010 -> 198.51.100.20:443, nhiều datagram 1200 B
  Không thấy UDP datagram từ server trở lại trong 5 giây

Thông tin còn thiếu:
  Server có nhận datagram đó không?
  Packet là QUIC Initial hợp lệ hay UDP traffic khác?
  Firewall phía server có silent drop?
  Server có gửi response ra một IP/port khác?
  NAT/route chiều về có thay đổi?
  Điểm capture có bị miss hoặc filter sai?
```

**Kết luận phù hợp:** “Tại interface client và thời điểm đo, quan sát datagram UDP outbound tới IP/port đã nêu; chưa quan sát UDP inbound từ peer trong filter sử dụng.” **Không viết:** “Server QUIC bị hỏng” hoặc “TLS thất bại vì cert” khi chưa có endpoint log.

## 13. qlog, endpoint logs và quan sát khi không giải mã pcap

**qlog** là cách các QUIC implementation có thể xuất log sự kiện theo cấu trúc để quan sát transport/HTTP3 hoạt động, tùy phiên bản và phần mềm. Nó không đồng nghĩa “một file pcap đã được giải mã”; qlog do **endpoint** hoặc hệ thống có quyền truy cập trạng thái QUIC tạo ra.

### 13.1. Nguồn dữ liệu và mục đích

| Nguồn | Có thể giúp biết | Giới hạn |
| --- | --- | --- |
| **Client qlog/QUIC event log** | Connection state, packets sent/received, ACK/loss, RTT/cwnd, path changes, close reason | Theo implementation, logging level và clock; không phải mọi sự kiện được ghi |
| **Server qlog** | Initial/Handshake nhận, packet loss, PTO, path validation, server close, stream state | Có thể không có nếu request bị drop trước process |
| **Server HTTP access log** | URL/path, HTTP status, duration, request ID, protocol | Log có thể thiếu request nếu handshake chưa xong hoặc lỗi ở edge |
| **TLS/QUIC handshake log** | TLS errors, ALPN, certificate, SNI/ECH behavior trong phạm vi cho phép | Có thể ẩn chi tiết vì bảo mật; cần tránh lộ credential |
| **Firewall/cloud flow logs** | UDP 5-tuple, action allow/drop, byte count theo điểm | ACCEPT không chứng minh QUIC decryption/HTTP success |
| **Network pcap** | Size, timing, header metadata, dấu hiệu UDP được forward ở từng ranh giới | Không giải thích được encrypted ACK/stream/HTTP3 nếu thiếu secrets |
| **Browser DevTools/NetLog** | Protocol, timing, request status, một số QUIC/net errors | Cột/field theo trình duyệt; thông tin có thể chứa dữ liệu người dùng |

### 13.2. Phối hợp timestamp khi dữ liệu bất đối xứng

Giả sử client qlog ghi “gửi QUIC Initial” lúc 09:10:00.100; edge pcap thấy UDP cùng tuple lúc 09:10:00.102; server log **không ghi handshake**. Không thể lấy “server log thiếu” làm bằng chứng packet không tới server process: log có thể bắt đầu sau validation, log bị sampling hoặc edge firewall drop trước process.

Thu thêm **server edge capture / firewall action** trên cùng cửa sổ rồi đặt câu hỏi:

- Edge có thấy datagram không?
- Nếu có, firewall/policy có chuyển tới QUIC listener không?
- Listener có log packet parser/version mismatch hay token validation error không?
- Server có phát response ra đúng tuple, và response đã quay tới client chưa?

Trên nhiều hệ thống, qlog timestamps là tương đối theo một mốc cục bộ hoặc đơn vị khác với pcap. Phải đọc định nghĩa timestamp và **ước lượng clock offset** trước khi tính latency xuyên máy.

### 13.3. Khi nào giải mã được bảo mật phù hợp?

Trong **lab hoặc phiên debug được ủy quyền**, endpoint hỗ trợ có thể xuất secrets nhằm để Wireshark giải mã Handshake/1-RTT. Quy trình khái niệm:

1. Xác nhận chính sách cho phép debug phiên QUIC cụ thể và phạm vi dữ liệu.
2. Bật logging/secrets theo tài liệu **của chính QUIC implementation**; không tự động lấy key của người dùng hay server production.
3. Bắt pcap cùng kết nối; lưu mapping giữa phiên, IP/CID, file key log và timestamp.
4. Nạp key log qua tính năng TLS secrets của Wireshark nếu định dạng/phiên bản tương thích.
5. Giải mã/kiểm chứng ở phiên có quyền; chỉ trích bằng chứng cần thiết, tránh xuất header/cookie/token/response body không liên quan.
6. Tắt key logging, kiểm soát quyền và hủy secrets đúng quy định sau điều tra.

**Việc sở hữu key log không bảo đảm giải mã thành công**: phiên bản QUIC, key update, các packet bị thiếu, connection ID context và parser compatibility vẫn ảnh hưởng. Không dùng key log giả hoặc thử “bẻ khóa” lưu lượng của bên thứ ba.

## 14. Chẩn đoán UDP bị chặn, QUIC lỗi và fallback TCP

Một website có thể tải được bằng HTTP/2/TCP nhưng HTTP/3/UDP bị lỗi; cũng có thể cả hai thất bại vì DNS, route hoặc server. Quy trình nên đi từ **cùng URL, cùng IP peer, cùng điểm đo**, nhưng ghi protocol thực sự:

```mermaid
flowchart TD
    A["HTTP/3 chậm hoặc timeout"] --> B["Xác minh DNS, IP/port, proxy, HTTP version"]
    B --> C{"Client thực sự đã thử QUIC?"}
    C -->|Chưa xác nhận| D["Client HTTP/debug logs hoặc curl --http3-only"]
    C -->|Có| E["Bắt UDP hai đầu ranh giới"]
    E --> F{"Server edge nhận UDP?"}
    F -->|Không thấy| G["Routing, NAT, firewall, UDP policy, capture"]
    F -->|Có| H["Server QUIC handshake/Retry/qlog"]
    H --> I{"1-RTT và HTTP/3 thành công?"}
    I -->|Chưa| J["TLS/ALPN, MTU, PTO, path validation, app errors"]
    I -->|Có| K["So latency, loss, backend, HTTP status"]
    D --> E
```

**Không bật “allow UDP/443 từ mọi nguồn” chỉ vì HTTP/3 bị timeout.** Chính sách có thể cố ý chặn UDP hoặc cho HTTP/3 qua gateway riêng. Nếu cần thay ACL, phải xác định flow được phép và có sự chấp thuận. Cũng không tắt QUIC toàn hệ thống trước khi lưu bằng chứng vì browser fallback có thể làm triệu chứng tạm biến mất, che nguyên nhân.

### 14.1. Mẫu bằng chứng đối chứng

| Thử nghiệm | Kết quả giả định | Có thể nói | Không thể nói |
| --- | --- | --- | --- |
| `curl --http3-only` từ site A | Timeout | Một phép thử HTTP/3 từ site A không hoàn thành | Tất cả UDP/QUIC Internet bị lỗi |
| `curl --http2` từ cùng site A | HTTP `200` | TCP/TLS/HTTP2 tới endpoint được thử có thể hoạt động | UDP/443 chắc bị firewall chặn |
| Pcap client cho thấy UDP Initial outbound | Có | Client đã gửi datagram ở điểm đo | Server đã nhận và giải mã thành công |
| Pcap server edge không thấy inbound trong cùng cửa sổ | Không thấy | Giới hạn nghi vấn trước edge/điểm bắt | ISP chắc chắn chặn nếu chưa kiểm tra NAT/capture |
| Firewall log có DROP đúng tuple/time | Có | Có bằng chứng chính sách chặn tại thiết bị phát log | Nên mở policy mà chưa xác minh yêu cầu truy cập |

Nếu client/browser fallback sang HTTP/2, người dùng có thể **không thấy lỗi** nhưng startup time cao, hoặc ngược lại fallback nhanh khiến monitoring chỉ thấy HTTP 200. Vì vậy khi đánh giá tác động cần ghi **HTTP version mỗi request** và tỷ lệ retry/fallback, không chỉ tổng error rate.

## 15. MTU, PMTUD và QUIC qua VPN/overlay

QUIC qua UDP có thể nhạy với **kích thước datagram, MTU đường đi, overhead VPN/encapsulation và ICMP báo lỗi**. QUIC v1 khởi tạo đường với giả định vận chuyển datagram đủ kích thước tối thiểu theo quy tắc protocol; một số đường/tunnel có MTU nhỏ, phân mảnh hoặc chặn ICMP có thể làm handshake gián đoạn.

### 15.1. Dấu hiệu cần phân biệt

| Quan sát | Giả thuyết có thể kiểm tra |
| --- | --- |
| TCP/443 dùng được, HTTP/3/UDP khởi tạo không được | UDP policy, QUIC listener, 1200-byte datagram/MTU, NAT idle/return |
| Client Initial nhiều lần, server không log nhận | UDP filter, route/NAT, tunnel encapsulation, capture ở edge |
| Server phản hồi được một phần, handshake không hoàn tất | Loss, return route, MTU, Retry/address validation, TLS/ALPN |
| Request nhỏ qua HTTP/3 tốt, response lớn treo | MTU/PMTUD, QUIC loss/congestion, flow control, server/backend |
| IPv6 chỉ lỗi với HTTP/3 | IPv6 route, ICMPv6 Packet Too Big, QUIC endpoint binding, UDP ACL |
| Vấn đề chỉ khi di chuyển Wi-Fi → 4G | Path validation/migration, NAT rebinding, UDP policy mới, PMTU mới |

**QUIC v1 yêu cầu triển khai xử lý gói tối thiểu 1200 byte của UDP payload ở giai đoạn ban đầu**, nhưng đừng suy luận tất cả QUIC packet đều 1200 byte hoặc mọi path có PMTU 1200. Các datagram khác có thể nhỏ/lớn; packet coalescing/padding/offload thay đổi kích thước thấy ở pcap.

### 15.2. IPv4 và IPv6 báo MTU khác nhau

- **IPv4:** router có thể báo **ICMPv4 Destination Unreachable – Fragmentation Needed (Type 3/Code 4)** nếu gói lớn, DF không cho phân mảnh. Nguồn hoặc hệ thống QUIC phải chọn kích thước phù hợp.
- **IPv6:** router không phân mảnh gói đang chuyển tiếp; thông điệp là **ICMPv6 Packet Too Big (Type 2/Code 0)** và Path MTU Discovery có vai trò thiết yếu.
- Với **VPN**, IP MTU inner có thể thấp hơn outer do header IPsec/UDP/GRE/WireGuard hoặc overlay khác; hãy đo **đúng đường và chiều**.
- Không tự kết luận “mất QUIC packet” chỉ từ việc thấy ICMP MTU: cần ghép lỗi với gói được quote, kích thước datagram và endpoint QUIC metrics.

### 15.3. Các phép đo thụ động an toàn

1. Xem interface/tunnel MTU của các đoạn liên quan và route hiệu lực, **không tự giảm MTU**.
2. Bắt UDP/443 cùng ICMP/ICMPv6 tại client và gateway, ghi gói có kích thước lớn và lỗi ICMP báo MTU nếu có.
3. So hai phía VPN: datagram nào thấy ở inner ingress nhưng không tới outer/peer, datagram nào ở chiều ngược bị thiếu?
4. Lấy qlog/transport metrics cho **probe timeout, RTT, packet loss, path MTU discovery**, nếu implementation cung cấp.
5. Kiểm chứng sau điều chỉnh được phê duyệt bằng **cùng HTTP/3 request nhỏ/lớn**, cùng endpoint và network path.

Không dùng một con số MSS TCP như “1360” để quyết định trực tiếp QUIC UDP datagram size. TCP MSS và QUIC packetization/PMTUD thuộc cơ chế khác nhau. Mọi thay đổi MTU/UDP filter trong hệ thống thật cần kế hoạch rollback và phép đo có thể so sánh.

## 16. Những giới hạn thường khiến phân tích pcap sai lệch

### 16.1. Kết nối được mã hóa là giới hạn có chủ ý

Nếu bạn chỉ có pcap từ switch mirror:

- Không có quyền xác định HTTP/3 path/status hoặc URL query từ encrypted 1-RTT.
- Không nhìn rõ QUIC ACK frames/packet number của 1-RTT; không xác quyết data loss, retransmission, congestion window.
- Connection close frame/error reason nằm trong phần được bảo vệ; một UDP stream ngừng xuất hiện không tự nói “quic transport error”.
- Không biết client đang chờ server hay chủ động không phát lưu lượng; **idle không phải lỗi**.

Đây là đặc tính bảo mật, không phải “Wireshark bắt sai” nếu dissector không cho xem nội dung.

### 16.2. Bản bắt thiếu gói hoặc sai vị trí

- Capture bắt đầu **sau handshake**, không có Initial/CID context nên decoder khó gán short-header packets.
- Client 5-tuple thay do NAT/migration; filter cố định bỏ mất traffic tiếp theo.
- Router mirror port chỉ thấy một chiều hoặc bỏ gói khi tải cao.
- Capture tại host bị **UDP GSO/GRO**, checksum offload, batching hoặc timestamp không phản ánh packet thực trên dây.
- Cloud flow log có sampling/aggregation hoặc chỉ thấy packet đã qua policy một phần.
- Tính **bytes** ở một điểm không đồng nghĩa payload ứng dụng thật do padding/coalescing và encrypted overhead.
- NAT/LB/Proxy đổi source/destination IP, port hoặc terminate QUIC rồi mở connection mới; cần tách từng phiên.

**Không có bản ghi không chứng minh packet không tồn tại.** Trước khi kết luận drop ở đâu, xem capture statistics/dropped packets, interface và filter, đồng hồ và điểm bắt dự kiến.

### 16.3. Metadata tự nó cũng có độ nhạy

IP, port, timestamp, CID, DNS query và kích thước/gần đúng của request có thể tiết lộ thói quen truy cập hoặc hệ thống nội bộ, dù payload đã mã hóa. Chỉ lưu và chia sẻ đúng phạm vi cần thiết. Không suy đoán danh tính/người dùng, endpoint đích hoặc nội dung request từ traffic pattern khi không có bằng chứng trực tiếp.

## 17. Chẩn đoán theo ranh giới: client → mạng → server

```mermaid
flowchart LR
    C["Client<br/>DNS, HTTP3 result, qlog"] --> A["Client pcap<br/>UDP/ICMP"]
    A --> F["Wi-Fi / FW / VPN / NAT"]
    F --> E["Server edge pcap<br/>UDP/ICMP"]
    E --> Q["QUIC listener<br/>handshake/qlog"]
    Q --> H["HTTP/3 application<br/>status/log"]
    R["Return path"] -. "Kiểm tra hai chiều" .-> F
```

| Ranh giới cuối có bằng chứng | Điều có thể kết luận | Phép kiểm tiếp |
| --- | --- | --- |
| Client HTTP logs báo thử QUIC, client pcap không thấy UDP | Có thể đang chọn interface khác, proxy, capture sai hoặc client chưa gửi | Route/source interface, browser netlog, VPN/proxy |
| Client pcap thấy UDP outbound, site gateway không thấy | Gói chưa được quan sát tới site | Wi-Fi/L2/VLAN, NAT, route, firewall, filter |
| Site gateway thấy UDP, server edge không thấy | Nghi đoạn WAN/VPN/cloud ingress hoặc capture edge | Firewall/flow logs, pcap hai phía, NAT before/after |
| Server edge thấy datagram nhưng QUIC listener không log | Nghi service binding, L4 LB, policy, parser/version, logging gap | Server socket/listener, LB routing, parser/error logs |
| Server qlog ghi xử lý Initial và phát response; client không thấy | Nghi return route/NAT/UDP policy hoặc capture client | Server egress, firewall action, client ingress, 5-tuple |
| Client/server báo QUIC 1-RTT, HTTP/3 response lỗi | Transport đã đạt mức nhất định, ứng dụng/chính sách/backend có thể lỗi | HTTP access logs, request ID, endpoint qlog, TLS/HTTP status |
| Cùng request HTTP/2 nhanh, HTTP/3 chậm | Khác biệt theo protocol/path/implementation | UDP loss, MTU, fallback, HTTP version, server edge |

Trong trường hợp **server qlog thấy request** nhưng HTTP access log không thấy, vẫn có thể request chưa được xử lý đến tầng HTTP: connection close, stream reset, flow-control, endpoint logging policy hoặc application routing. Không gán lỗi cho “HTTP/3 backend” nếu chưa có HTTP request event.

## 18. Tình huống A — UDP/443 bị firewall chặn nhưng TCP/443 bình thường

**Dữ liệu giả định:** laptop trên site A truy cập một URL bằng `curl --http2` được HTTP 200. Khi chạy bản curl hỗ trợ `--http3-only`, yêu cầu timeout. Client pcap thấy QUIC Initial v1 UDP/443 đi ra, firewall site log có `DROP UDP 443` đúng source/destination/time, không thấy response server.

**Kết luận có cơ sở:** policy tại firewall đã chặn UDP/443 của luồng được thử; đó là một nguyên nhân đủ giải thích vì sao HTTP/3-only không hoàn thành. Không phải lỗi chứng chỉ TLS theo dữ liệu hiện có.

**Hành động kiểm chứng:** người phụ trách kiểm tra chính sách dịch vụ cho phép QUIC hay không. Nếu được phép thay rule cụ thể, kiểm lại đúng URL/IP/HTTP version, chứng minh UDP two-way, QUIC handshake và HTTP response; ghi rollback. Không mở mọi UDP từ Internet.

## 19. Tình huống B — Có UDP hai chiều nhưng không biết HTTP/3 có chạy

**Dữ liệu giả định:** switch pcap cho thấy UDP/443 nhiều datagram ở hai chiều và một phần packet header QUIC v1; không có key log/qlog. Một dashboard ghi HTTP 504 trong cùng giờ.

**Điều đã biết:** có datagram UDP hai chiều tại điểm bắt. Một số packet giống QUIC v1 theo dissector. **Chưa biết** chúng thuộc request HTTP 504 nào; QUIC handshake đã hoàn thành chưa; HTTP/3 status 504 có được phát từ backend nào hay không.

**Bước tiếp:** lấy client request ID/HTTP version và server access logs, xem route/proxy/NAT; nếu có quyền, lấy qlog cùng connection/timestamp. Không đọc UDP packet lớn như “HTTP response body đang tải”.

## 20. Tình huống C — Chỉ HTTP/3 qua VPN bị chậm hoặc timeout

**Dữ liệu giả định:** HTTP/2/TCP tới cùng hostname hoạt động; HTTP/3 qua VPN gián đoạn. Client gửi UDP Initial datagram khoảng 1200 byte nhưng peer edge không nhìn thấy một số datagram; gateway có log drops liên quan tunnel outer MTU. Khi dùng đường không qua VPN, HTTP/3 thành công.

**Giả thuyết:** tunnel encapsulation/MTU hoặc policy UDP theo đường VPN có thể là yếu tố phân biệt. Cần xem MTU inner/outer, ICMP báo lỗi, path route, UDP filters và capture tại trước/sau tunnel.

**Không đủ để kết luận:** chỉ thấy “HTTP/3 UDP chậm” chưa đủ gọi PMTU black hole. Nếu có ICMPv4 Frag Needed/ICMPv6 Packet Too Big quote đúng datagram hoặc qlog mất packet theo kích thước, giả thuyết mạnh hơn. Sau chỉnh có kiểm soát, thử request nhỏ và lớn cùng hostname/HTTP version.

## 21. Tình huống D — Client đổi mạng nhưng QUIC vẫn có thể tiếp tục

**Dữ liệu giả định:** điện thoại đang truyền HTTP/3 qua Wi-Fi, sau đó chuyển sang mạng di động. Pcap tại edge thấy nguồn UDP 5-tuple thay đổi, QUIC CID có thể cũng thay; ứng dụng không báo reconnect.

**Diễn giải:** đây có thể là QUIC connection migration hoặc NAT rebinding, nhưng pcap thụ động chưa đủ xác nhận. Cần client/server path-validation logs, CID management events, kết quả HTTP stream và timeline. Nếu server gửi challenge/response path validation, chúng là **encrypted frames** ở 1-RTT nên pcap không có keys không đọc được nội dung.

**Kết luận cần tránh:** “5-tuple đổi nên TCP/QUIC connection chắc chắn bị reset”. TCP và QUIC có cơ chế nhận dạng phiên khác; QUIC có thể sống qua thay đổi đường đi nếu implementation/network cho phép.

## 22. Tình huống E — Giải mã Initial được nhưng vẫn không thấy HTTP

**Dữ liệu giả định:** Wireshark hiển thị QUIC v1 Initial và TLS ClientHello, thấy client đề xuất ALPN `h3`; mọi 1-RTT packet vẫn là encrypted payload. Người phân tích nói “không có HTTP request nên client chưa gửi”.

**Sai ở đâu?** Việc **không nhìn thấy plaintext HTTP** là kỳ vọng khi 1-RTT được mã hóa. Đọc ClientHello từ Initial công khai **không mở khóa** 1-RTT. Client đề xuất `h3` không chứng minh server đã chọn `h3`; cần client HTTP version/server logs.

**Bước đúng:** thu protocol result tại client, server handshake/HTTP log hoặc endpoint qlog. Nếu cần kiểm tra nội dung và được ủy quyền, dùng key log tương thích trong lab thay vì suy từ thiếu plaintext.

## 23. Tình huống F — UDP time gap bị hiểu nhầm là QUIC retransmission

**Dữ liệu giả định:** capture ghi datagram UDP cùng size 1.250 byte lúc 10:00:00.000 và 10:00:00.300; người vận hành cho rằng “QUIC retransmit sau 300 ms”.

**Giới hạn:** size giống nhau và khoảng trống 300 ms không chứng minh hai QUIC packet chứa dữ liệu giống nhau, cũng không cho biết packet number, ACK, PTO hay request. Chúng có thể là application pacing, keepalive, response khác, coalescing hoặc dữ liệu đã được phục hồi trong packet mới.

**Kiểm chứng:** xem qlog lost/acked/sent events, packet number, encryption level, stream data và RTT/PTO của đúng connection. Nếu qlog xác nhận packet loss, kết hợp capture hai đầu để tìm ranh giới. Không dựa trên chênh hai timestamp UDP làm RTT hoặc RTO.

## 24. Tình huống G — IPv6/QUIC lỗi, IPv4/QUIC ổn

**Dữ liệu giả định:** hostname có A và AAAA. HTTP/3 từ IPv4 hoàn thành; khi client chọn IPv6, request treo sau một vài UDP datagram. Trên đường có tunnel IPv6 với MTU thấp và policy lọc ICMPv6 Packet Too Big.

**Giả thuyết:** PMTUD IPv6 bị ngăn, hoặc route/UDP policy theo IPv6 khác IPv4. Cần kiểm source/dest v6, route, ICMPv6 Type 2/Code 0, MTU inner/outer và qlog path metrics. Không kết luận “server QUIC không hỗ trợ IPv6” chỉ vì một đường IPv6 lỗi.

**Phép đo lại:** ép từng họ địa chỉ bằng client/curl hỗ trợ, **xác minh IP peer và HTTP version thực tế**, dùng cùng URL và payload trước/sau thay đổi theo quy trình.

## 25. Ma trận quyết định từ dấu vết thụ động

| Dấu vết | Điều tối thiểu có thể báo | Điều chưa chứng minh | Nguồn/điểm kiểm tiếp |
| --- | --- | --- | --- |
| UDP/443 outbound không có inbound | Không thấy UDP phản hồi tại điểm bắt | Server đã nhận hay UDP bị chặn nơi nào | Pcap server edge, firewall/NAT logs |
| Long-header QUIC v1 Initial | Có Initial theo dissector; một số metadata quan sát được | TLS handshake xong | Client/server handshake logs |
| Retry packet | Server/edge có thể yêu cầu token validation | Xác thực người dùng thành công | QUIC Retry/connection logs |
| TLS ClientHello giải mã từ Initial | Client đề xuất thông số TLS/ALPN nhất định | Server đã chọn ALPN hoặc HTTP request đã gửi | Endpoint TLS/HTTP logs |
| 1-RTT short-header traffic | Có traffic được nhận dạng trong giai đoạn sau | HTTP status, ACK range, close code | qlog / endpoint logs |
| UDP packets cùng kích thước lặp lại | Size và timing tương tự | Retransmission hoặc packet loss | qlog sent/lost/ack events |
| Đổi 5-tuple/CID | Có thay đổi tuple/header metadata | Migration thành công hay reconnect | Path validation/migration logs |
| Spin-bit pattern | Có một tín hiệu RTT tiềm năng | RTT chính xác hay congestion | Endpoint RTT metrics |
| Flow log ACCEPT | Policy tại điểm log cho flow qua | QUIC decrypt/HTTP3 request thành công | Listener/qlog/access log |
| ICMP Packet Too Big | Đường báo giới hạn MTU cho gói được quote | Toàn bộ UDP hỏng vì MTU | MTU/encap, qlog, pcap 2 phía |
| HTTP/2 tốt, HTTP/3 không tốt | Khác biệt thực nghiệm giữa protocol paths | Chỉ do UDP firewall | Flow/QUIC/TLS/MTU logs |
| Không thấy HTTP path trong pcap | Payload bị mã hóa, có giới hạn quan sát | Client chưa gửi request | Client/server HTTP logs |

## 26. Mẫu biên bản chẩn đoán và bàn giao

```text
Incident ID / thời gian ISO 8601 có múi giờ:
Triệu chứng cụ thể (HTTP error, timeout, fallback, latency):
Client và server/edge ID, hệ điều hành, client/curl/browser version:
Hostname / DNS A, AAAA, HTTPS/SVCB / proxy, VPN:
Protocol thực tế (HTTP/1.1, HTTP/2, HTTP/3) và cách xác nhận:
Source/destination IP, UDP port, interface, 5-tuple tại mỗi điểm:
NAT trước/sau; khả năng rebinding/migration:
QUIC version, long-header types, CID (chỉ khi được phép lưu):
Initial giải mã được? ClientHello/ALPN đề xuất? ECH có thể áp dụng?
Handshake/Retry/TLS/ALPN kết quả từ endpoint:
Kết quả client HTTP status / curl exit / request ID:
Client pcap: datagram count, size, direction, thời gian, dropped capture:
Site gateway/FW/VPN logs: rule/allow/drop, ICMP, MTU:
Server edge pcap: inbound/outbound UDP đúng tuple:
Server qlog: handshake, packet sent/received/lost, PTO, RTT, migration:
HTTP access logs: path/status/duration nếu có và được phép:
Đã so HTTP/2/TCP với HTTP/3/UDP cùng hostname/IP chưa?
Điểm cuối có dữ liệu quan sát trực tiếp:
Điều bị mã hóa nên không thể đọc từ pcap:
Giả thuyết được hỗ trợ / bằng chứng bác bỏ:
Giới hạn hiện còn (NAT, clock, keys, capture, policy):
Thay đổi được ủy quyền, rollback, chủ sở hữu:
Đo lại cùng URL/size/version/path và kết quả:
```

### Cách viết kết luận đạt chuẩn

Một kết luận có chất lượng không cố biến suy luận thành sự thật. Ví dụ:

> “Từ client C, curl với `--http3-only` timeout trên URL X, trong khi HTTP/2/TCP tới cùng hostname hoạt động. Pcap client ghi QUIC v1 Initial outbound qua UDP/443 nhưng không ghi datagram inbound trong cửa sổ kiểm tra; firewall log tại site cho thấy drop UDP/443 khớp tuple và thời gian. Chưa có log phía server. Giả thuyết chính là policy firewall site chặn QUIC; chưa có bằng chứng về lỗi QUIC TLS hay HTTP/3 backend.”

Đây là kết luận có thể bàn giao để người quản trị chính sách kiểm tra, thay vì “QUIC hỏng vì mã hóa” hoặc “server chậm”.

## 27. Bài thực hành và câu hỏi tự đánh giá

Thực hành trong **lab cách ly** hoặc trên hệ thống được cấp phép. Không xuất QUIC/TLS traffic secrets của người dùng, không mở rộng phạm vi bắt gói ngoài mục đích và không cố tình tấn công UDP/QUIC endpoint.

### Bài 1 — Phân loại dữ liệu nhìn thấy trong pcap

Một pcap chỉ có UDP datagram, IP/port, kích thước và timestamp; Wireshark nhận ra vài QUIC v1 long-header packets nhưng không có key log.

**Yêu cầu:** xác định ba thông tin có thể ghi trực tiếp và ba thông tin **không** thể kết luận.

**Gợi ý đáp án:** có thể ghi IP/port/chiều, size/timing và version/CID của long-header được nhận dạng. Không khẳng định HTTP method/path/status, ACK ranges của 1-RTT hay packet loss chỉ từ pcap.

### Bài 2 — Vì sao Initial có thể đọc ClientHello?

**Yêu cầu:** giải thích lý do Wireshark có thể giải mã QUIC v1 Initial mà không có key log, và vì sao vẫn không đọc được HTTP/3 response.

**Gợi ý:** Initial keys của QUIC v1 có thể dẫn xuất từ DCID và public version salt nên decoder có thể giải mã Initial khi có đủ packet. Handshake/1-RTT application secrets không dẫn xuất công khai từ Initial, HTTP/3 nằm trong encrypted QUIC streams.

### Bài 3 — ALPN và ECH

Pcap giải mã Initial thấy ClientHello đề xuất ALPN `h3` và một tên server. Kết luận “client chắc chắn đã gọi đúng domain đó qua HTTP/3” có vững không?

**Đáp án:** chưa. Client chỉ **đề xuất** ALPN; server có thể không chọn `h3`. ECH có thể che hostname thực, và Initial không chứng minh HTTP request đã đến. Xem endpoint protocol, TLS/HTTP logs.

### Bài 4 — Một UDP datagram có phải một QUIC packet?

**Yêu cầu:** nêu hai lý do không thể đếm UDP datagram như số QUIC packet/request.

**Đáp án:** QUIC có thể coalesce nhiều packet trong một UDP datagram, và UDP/GSO/GRO ở điểm bắt có thể thay đổi cách packet được hiển thị; ngoài ra mỗi QUIC packet có thể mang nhiều frame/stream data hoặc chỉ control, không tương đương HTTP request.

### Bài 5 — Chẩn đoán UDP drop

HTTP/2/TCP trả `200`; HTTP/3-only timeout; client pcap thấy Initial outbound; firewall site có log `DROP UDP/443` đúng tuple/time.

**Yêu cầu:** nêu kết luận tối thiểu, phép kiểm bổ sung và hành động phải tránh.

**Đáp án:** có bằng chứng UDP/443 bị chặn tại policy đó. Kiểm server edge pcap và chính sách có cho phép HTTP/3 không; nếu có quyền thay rule, đo lại protocol/status. Không mở rộng “allow all UDP” hoặc sửa DNS bừa bãi.

### Bài 6 — Packet loss hay khoảng lặng ứng dụng?

Pcap cho hai UDP datagram giống size cách nhau 400 ms; không có key log. Có thể báo “PTO 400 ms, loss 1 packet” không?

**Đáp án:** không. Không biết packet number, ACK/loss state hay nội dung encrypted frame; khoảng lặng có thể là app idle, pacing hoặc event khác. Cần qlog sent/received/lost, RTT/PTO và timeline ứng dụng.

### Bài 7 — Migration hay reconnect?

Client thay Wi-Fi bằng mạng di động, nguồn UDP 5-tuple đổi nhưng HTTP download không bị lỗi. Có đủ chứng minh một QUIC connection tiếp tục không?

**Đáp án:** chưa; kết quả ứng dụng có thể được giữ nhờ reconnect/retry. Cần client/server connection IDs, path validation/migration logs, qlog hoặc session identity đáng tin. CID có thể thay đổi vì quyền riêng tư và không luôn tự mô tả trên short header.

### Bài 8 — QUIC và MTU của VPN

HTTP/3 qua VPN lỗi với datagram lớn; HTTP/2 ổn, gateway ghi ICMPv4 Type 3/Code 4 cho packet có DF.

**Yêu cầu:** kiểm gì trước khi đổi MTU?

**Đáp án:** ghi quoted packet, reported MTU, source của ICMP, inner/outer tunnel MTU, path chiều đi/về, client có nhận ICMP không, qlog packet loss theo size; xác minh đây đúng luồng QUIC. Chỉ thay MTU/UDP policy có kế hoạch và đo lại.

### Bài 9 — Giải mã có được đồng nghĩa được phép?

Trong môi trường production, người điều tra đề nghị bật key logging cho toàn bộ khách hàng để Wireshark đọc HTTPS/3.

**Đáp án:** không phù hợp theo mặc định. Secrets và dữ liệu giải mã có thể nhạy cảm; cần quyền rõ ràng, phạm vi hẹp, sự chấp thuận, lưu trữ có kiểm soát hoặc chọn endpoint qlog/log tổng hợp không tiết lộ nội dung.

### Bài 10 — Có HTTP/3 status nhưng không thấy QUIC trên mirror?

Server log có HTTP/3 `200`; pcap từ một switch LAN không thấy UDP/443.

**Đáp án:** không thể nói server log sai ngay. Client có thể dùng đường khác, proxy/CDN terminate QUIC tại edge, mirror không nằm trong path, traffic đi cổng UDP khác hoặc filter/NAT làm bỏ sót. Xác định topology/5-tuple thực và điểm bắt trước.

### Câu hỏi kiểm tra nhanh

1. **UDP có ACK/retransmission như TCP không?** Không; QUIC triển khai reliability/loss recovery phía trên UDP.
2. **QUIC v1 Initial có được mã hóa không?** Có, nhưng Initial keys có thể dẫn xuất từ thông tin công khai phù hợp với version và DCID.
3. **Giải mã Initial có cho đọc HTTP/3 URL không?** Không; HTTP/3 chạy trong encrypted 1-RTT streams.
4. **Packet number 1-RTT có plaintext trên wire?** Không; QUIC header protection bảo vệ packet number.
5. **SACK và tcp.analysis.retransmission có dùng trực tiếp để chẩn đoán HTTP/3/QUIC?** Không; đó là khái niệm/bộ lọc TCP.
6. **QUIC retransmit nguyên packet number đã mất?** Không; dữ liệu có thể được phát lại trong packet mới có packet number mới.
7. **Có UDP/443 hai chiều chứng minh HTTP `200`?** Không; cần endpoint HTTP result/log.
8. **Đổi 5-tuple có nghĩa chắc chắn QUIC reconnect?** Không; có thể NAT rebinding/migration.
9. **Spin bit luôn cho RTT chính xác?** Không; đây là tín hiệu tùy chọn/giới hạn có thể không hữu ích.
10. **HTTP/2/TCP thành công xác nhận HTTP/3/UDP cũng thành công?** Không; hai đường vận chuyển và chính sách có thể khác.
11. **Flow log ACCEPT đồng nghĩa QUIC server đã nhận dữ liệu ứng dụng?** Không; chỉ nêu action tại điểm log.
12. **Nếu Wireshark không có key log, có được kết luận QUIC không có ACK?** Không; ACK frames có thể hiện diện trong encrypted payload.

## 28. Tiêu chí hoàn thành một phiên điều tra QUIC đã mã hóa

Một báo cáo đủ chất lượng cần chỉ ra:

1. **Ứng dụng thật dùng gì?** HTTP/3/QUIC hay HTTP/2/TCP, đã xác nhận từ client/server logs hay chỉ đoán qua UDP/443?
2. **Dữ liệu trực tiếp là gì?** IP/port, size, timestamp, direction, version/long header/CID và những trường Initial thực sự giải mã được; ghi điểm bắt/NAT.
3. **Những gì bị mã hóa?** Packet number, ACK ranges, stream contents, HTTP/3 header/body/status, error frames của 1-RTT; không gán giá trị chưa thấy.
4. **Handshake có thành công không?** Có log endpoint hoặc HTTP result xác nhận, hay chỉ thấy Initial/Retry/UDP hai chiều?
5. **Loss/RTT/latency có đo được không?** Nếu không có qlog/endpoint metrics, ghi rõ chỉ có UDP timing và giới hạn suy luận.
6. **Đã so TCP/HTTP2 và UDP/HTTP3 đúng điều kiện chưa?** Ghi hostname/IP/version, proxy, VPN, request size, thời gian và fallback.
7. **Đường đi/về có được khoanh vùng bằng hai điểm đo không?** Client, site firewall/VPN/NAT, server edge, QUIC listener và HTTP app được đối chiếu.
8. **Các rủi ro bảo mật được kiểm soát không?** Key logs/qlog/pcap được thu trong phạm vi được phép, không lộ secrets hoặc dữ liệu cá nhân ngoài nhu cầu.
9. **Sau xử lý, chính request lỗi ban đầu đã chạy lại thành công chưa?** Kiểm đúng HTTP version/status, latency, cùng path/peer hoặc giải thích khác biệt.

Kết luận tốt có thể chỉ là: **“Client phát QUIC v1 Initial qua UDP/443 và gateway đã chuyển tiếp; trong pcap tại server edge chưa thấy datagram tương ứng. Chưa có bằng chứng server QUIC listener nhận packet, nên cần kiểm tra đoạn WAN/cloud ingress và tính đầy đủ của capture; không thể đọc HTTP/3 status hay ACK/loss từ pcap mã hóa này.”** Kết luận như vậy tạo hướng điều tra kiểm chứng được và tránh suy đoán sai từ mã hóa.

Tinh thần của **NETWORK_TROUBLESHOOTING** là **xác nhận từng ranh giới quan sát và nhận diện giới hạn của chính công cụ**. QUIC làm nội dung và nhiều cơ chế vận chuyển trở nên riêng tư hơn trên đường truyền; vì thế phải kết hợp metadata có thể thấy, log/qlog ở endpoint, DNS/IP/routing, thử nghiệm UDP/TCP/TLS/HTTP và packet capture đa điểm trước khi xác định nguyên nhân hay thay đổi cấu hình.
