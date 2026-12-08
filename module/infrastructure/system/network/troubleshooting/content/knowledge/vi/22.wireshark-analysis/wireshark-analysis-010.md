# Xác định giới hạn đọc nội dung khi giao thức đã mã hóa

## 1. Tình huống mở đầu: pcap có gói nhưng không thấy URL

Một người dùng báo rằng khi kết nối VPN, ứng dụng gọi `https://api.example.com/orders` bị chậm rồi nhận lỗi `504 Gateway Timeout`. Kỹ sư bắt gói ở cổng mạng của client và thấy TCP 443 bắt tay xong, tiếp theo là các bản ghi TLS `Application Data` có kích thước khác nhau. Nhưng Wireshark không hiển thị `GET /orders`, HTTP status `504` hay nội dung phản hồi. Có người kết luận “ứng dụng chưa gửi request HTTP”. Người khác đề xuất tắt TLS tạm thời để có thể đọc được packet.

**Cả hai hướng xử lý đều không hợp lý.** Không thấy HTTP plaintext trong một pcap HTTPS mã hóa là hành vi bình thường. Wireshark có thể chứng minh rằng có packet ở từng chiều, đánh giá TCP handshake/retransmission, thời điểm và kích thước của dữ liệu được mã hóa, cùng một số metadata TLS; nhưng **không tự suy ra URL, body, HTTP status, gRPC message, quyền truy cập hay kết quả nghiệp vụ**. Để biết ứng dụng đã trả `504` hay chưa, phải đối chiếu **client logs, reverse proxy/access logs hoặc telemetry tại nơi kết thúc TLS** trong phạm vi được cấp quyền.

Bài thuộc chương **Phân tích Wireshark** của mô-đun **NETWORK_TROUBLESHOOTING**. Cách tiếp cận vẫn là khoanh vùng theo triệu chứng, phạm vi ảnh hưởng, DNS/IP/routing, TCP/UDP, TLS, HTTP/gRPC, sau đó so log và packet capture để kết luận dựa trên chứng cứ, **không thay cấu hình hoặc vô hiệu hóa bảo mật theo phỏng đoán**.

Sau bài học, bạn có thể:

1. Xác định chính xác những gì **có thể** và **không thể** nhìn thấy trong pcap khi lưu lượng được bảo vệ bởi TLS, QUIC, SSH, VPN hoặc IPsec.
2. Phân biệt **IP/TCP/UDP metadata**, **TLS handshake metadata**, **encrypted handshake**, **application ciphertext**, **dữ liệu được giải mã hợp lệ** và thông tin chỉ có tại ứng dụng.
3. So sánh TLS 1.2 với TLS 1.3 về mức hiển thị certificate, alert, SNI, ALPN và bản ghi mã hóa; giải thích vai trò của ECH.
4. Giải thích vì sao HTTPS/HTTP/2/gRPC qua TLS không tự để lộ HTTP method, path, status hay stream, và vì sao HTTP/3/QUIC khác TLS-over-TCP.
5. Sử dụng bộ lọc hiển thị Wireshark/TShark để tìm ClientHello, TCP stream, QUIC Initial, UDP 443, ICMP và retransmission **mà không diễn giải vượt phạm vi**.
6. Biết khi nào được phép sử dụng **TLS session secrets/key log** trong lab được ủy quyền, và vì sao chỉ có private key của server **thường không đủ** giải mã TLS hiện đại.
7. Chọn điểm capture client, gateway, reverse proxy hay backend; phối hợp packet timing với access/error log, trace ID, TLS metrics và gRPC status.
8. Viết báo cáo mô tả được **mức độ quan sát, giới hạn, giả thuyết cạnh tranh và phép kiểm chứng tiếp theo**.

> **Nguyên tắc nền:** “Có packet” không có nghĩa “đọc được nội dung”. “Không thấy nội dung trong pcap” không có nghĩa “nội dung chưa được gửi”. “Đã giải mã được một phần handshake” cũng **không** có nghĩa “đã giải mã được dữ liệu ứng dụng”.

Các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` sử dụng dưới đây là dải dành cho tài liệu. `api.example.com` là hostname minh họa. Không chủ động thu, giải mã hoặc lưu dữ liệu phiên thực của người khác nếu chưa có quyền và mục đích rõ ràng.

## 2. Một gói tin có nhiều lớp, không phải tất cả đều được mã hóa

**Mã hóa bảo vệ những byte nằm trong phạm vi cơ chế mã hóa**, không nhất thiết che mọi header trên đường truyền. Với một HTTPS kết nối TCP/TLS thông thường:

~~~text
Ethernet / L2:
  [MAC src | MAC dst | EtherType | ...]
                        |
IPv4 / IPv6:
  [IP src | IP dst | IP header / extension headers]
                        |
TCP:
  [src port | dst port | seq/ack | flags | window]
                        |
TLS over TCP:
  [TLS record header | encrypted record payload]
                        |
HTTP:
  method, path, authority, headers, body, status ...
  (nằm trong phần được TLS bảo vệ)
~~~

Ở điểm bắt trên NIC thông thường, Wireshark vẫn có thể thấy **IP, port, TCP flags, sequence/ACK, thời điểm, hướng, kích thước và một số TLS record/handshake fields**. Nó không thể tự hiển thị payload HTTP plaintext nằm trong TLS ciphertext.

Với VPN hoặc QUIC, sơ đồ khác:

~~~text
HTTPS/TLS over TCP:
  Outer IP ─ TCP ─ TLS records ─ encrypted HTTP

HTTP/3 over QUIC:
  Outer IP ─ UDP ─ QUIC packets ─ protected HTTP/3 streams
                  (không phải TLS record layer trên TCP)

WireGuard VPN:
  Outer IP ─ UDP ─ encrypted tunnel packet [inner IP ...]

IPsec ESP tunnel:
  Outer IP ─ ESP (hoặc UDP NAT-T + ESP) ─ encrypted inner traffic
~~~

Do đó, **một từ “mã hóa” không đủ** để xác định Wireshark thấy gì. Phải trả lời hai câu hỏi: **mã hóa bắt đầu ở lớp nào?** Và **packet được bắt ở trước hay sau điểm mã hóa/giải mã?**

### 2.1. Bốn mức thông tin

| Mức | Ví dụ | Có thể quan sát thế nào? | Bẫy kết luận |
| --- | --- | --- | --- |
| **Metadata mạng ngoài lớp mã hóa** | IP:port, TCP flags, UDP length, packet timing | Header ở capture point, nếu không bị che bởi tunnel ngoài | Không nói được nội dung app |
| **Metadata protocol chưa được mã hóa** | TLS ClientHello thông thường, QUIC Initial có thể được decode, SSH version banner | Wireshark dissector khi packet đầy đủ và format hỗ trợ | Không đồng nghĩa đọc toàn bộ session |
| **Ciphertext** | TLS application records, QUIC 1-RTT, WireGuard data, ESP payload | Thấy độ dài/số packet/thời điểm, không thấy plaintext | Không suy URL, status hoặc user action |
| **Plaintext tại endpoint được ủy quyền** | HTTP request trong access log, decrypted gRPC frames, app trace | Log/telemetry hoặc decryption hợp lệ ở điểm kết thúc bảo vệ | Không có nghĩa mọi trung gian mạng đều thấy plaintext |

**“Đã có ciphertext” không phải “không có dữ liệu”.** Packet sizes, sequence/ACK, throughput, retransmission, RTT và thời gian ngừng gửi vẫn là bằng chứng quan trọng để chẩn đoán lỗi truyền tải. Nhưng chúng là bằng chứng **về transport và tiến trình trao đổi**, không phải bằng chứng trực tiếp về nội dung nghiệp vụ.

## 3. Bảng khả năng quan sát theo giao thức

| Giao thức và điểm capture | Thông tin thường nhìn được | Thông tin không tự đọc được nếu không có quyền/khóa/điểm phù hợp |
| --- | --- | --- |
| TCP/TLS HTTPS trên NIC client | IP:port, SYN/ACK/RST/FIN, timing, TLS ClientHello phổ biến, sizes | URL, HTTP headers/body/status bên trong TLS |
| TLS 1.2 full handshake thông dụng | Phần lớn handshake trước ChangeCipherSpec, thường có server certificate | Encrypted application data; kết luận nghiệp vụ |
| TLS 1.3 full handshake thông dụng | ClientHello và một số thông tin đầu handshake; ServerHello | Certificate, nhiều handshake messages sau ServerHello, application data |
| TLS 1.3 với ECH hoạt động | ClientHelloOuter và các metadata ngoài đường hầm ECH | SNI/ClientHelloInner và hostname thật được ECH bảo vệ |
| HTTP/2/gRPC qua TLS | TCP/TLS flow metadata và transport events | HTTP/2 stream IDs, gRPC method/status/trailers nếu không giải mã |
| HTTP/3/QUIC | UDP metadata, QUIC packet header ở mức cho phép, có thể decode Initial | 1-RTT HTTP/3 frames, path, body, status nếu không có secrets |
| DNS plaintext UDP/TCP 53 | Query name/type/ID, response code, A/AAAA nếu capture đúng nơi | DNS traffic qua DoH/DoT/DoQ chỉ từ packet DNS plaintext |
| DoT, DoH, DoQ | Endpoint IP, port, timing, một số TLS/QUIC metadata | Query name/answer DNS đã được mã hóa |
| SSH sau key exchange | IP/TCP, packet sizes/timing, phần banner/KEX ban đầu | Username/password, commands, terminal content và file data |
| WireGuard trên underlay | Outer peer IP:UDP port, length/timing, một số message metadata | Inner IP/port, DNS/HTTP/SSH trong tunnel |
| IPsec ESP trên underlay | Outer IP, ESP SPI/sequence và sizes theo mode, UDP 4500 nếu NAT-T | Inner IP/port/payload ESP được mã hóa trong tunnel mode |
| Capture tại reverse proxy sau TLS termination | Upstream connection metadata, có thể plaintext nếu upstream không mã hóa | Không tự thấy nội dung đã bị TLS re-encrypt sang upstream |

Các dòng trên là mô hình điển hình, không phải cam kết cho mọi cipher/version, ECH deployment, NIC, VPN mode, capture link type và dissector. Nếu thiết bị ngoài lớp còn mã hóa toàn payload, ngay cả inner IP cũng không thể thấy trên underlay.

## 4. TLS là gì dưới góc nhìn Wireshark?

TLS bảo vệ dữ liệu ở tầng trên transport được sử dụng. Với TLS **truyền thống qua TCP**, Wireshark có thể nhận diện một số TLS records và handshake messages nếu đủ dữ liệu và dissector được cấu hình. Với QUIC, TLS 1.3 được dùng cho **handshake và key establishment**, nhưng TLS records không chạy trên TCP: handshake data nằm trong **QUIC CRYPTO frames**.

Một chuỗi HTTPS TCP giả định:

~~~text
Client                                   Server
  | SYN                                     |
  |---------------------------------------->|
  | SYN-ACK                                 |
  |<----------------------------------------|
  | ACK                                     |
  |---------------------------------------->|
  | TLS ClientHello                         |
  |---------------------------------------->|
  | TLS ServerHello ...                     |
  |<----------------------------------------|
  | [phần handshake có thể được mã hóa]      |
  |<=======================================>|
  | TLS protected application data          |
  |<=======================================>|
  | FIN/RST, close events (tùy phiên)        |
~~~

Wireshark có thể cho biết **một ClientHello đã tới điểm đo**, **ServerHello có xuất hiện không**, có alert dễ nhận diện hay không, và **có protected data sau đó không**. Chỉ riêng các record này **chưa chứng minh** TLS handshake được ứng dụng chấp nhận, certificate hợp lệ, user được xác thực hoặc HTTP response đã hoàn tất.

### 4.1. TCP port 443 không bảo đảm đó là TLS

Port 443 thường được dùng cho HTTPS qua TCP hoặc QUIC qua UDP. Nhưng một TCP port có thể chạy protocol khác, TLS có thể chạy trên cổng tùy ý, và HTTP proxy có thể dùng CONNECT tunnel. Khi bộ giải mã không tự nhận diện TLS:

- Xác minh server IP, destination port và **actual application protocol**.
- Tìm ClientHello hoặc protocol signature nếu có đủ packet.
- Cân nhắc **Analyze → Decode As** trong Wireshark khi **đã biết** protocol thực, không tự đổi diễn giải để phù hợp kỳ vọng.
- Kiểm tra packet có bị truncate, capture sai interface hoặc bị encapsulation không.

`tcp.port == 443` chỉ là một bộ lọc **transport metadata**, không xác nhận TLS hay HTTPS đã chạy.

## 5. TLS 1.2 và TLS 1.3: những gì khác nhau ở handshake

TLS 1.2 và TLS 1.3 có **ranh giới mã hóa handshake khác nhau**, nên mức quan sát của một pcap cũng khác.

### 5.1. TLS 1.2 full handshake điển hình

~~~text
TLS 1.2 full handshake (giản lược, biến thể còn tùy cipher):
  ClientHello          thường plaintext
  ServerHello          thường plaintext
  Certificate          thường plaintext trong full handshake
  Key exchange messages...
  ChangeCipherSpec
  Finished             được bảo vệ
  Application Data     được bảo vệ
~~~

Vì server certificate thường có trong handshake TLS 1.2 plaintext, một pcap đủ dữ liệu **có thể** cho xem certificate chain và một số thông tin. Tuy nhiên:

- Session resumption/handshake variants có thể không gửi certificate mới.
- Một số extension/trường có thể không có hoặc được bảo vệ trong cơ chế khác.
- Wireshark thấy certificate chain được gửi **không đồng nghĩa** client chấp nhận chain/trust.
- Server certificate **không** đồng nghĩa ứng dụng user được xác thực.
- Với ciphersuites dùng forward secrecy (ví dụ ECDHE), **private key của server không tự giải mã dữ liệu** phiên.

### 5.2. TLS 1.3 full handshake điển hình

~~~text
TLS 1.3 full handshake (giản lược):
  ClientHello                        thường chưa mã hóa
  ServerHello                        có thông tin ban đầu chưa mã hóa
  [Handshake keys được thiết lập]
  EncryptedExtensions                mã hóa
  Certificate                        mã hóa
  CertificateVerify                  mã hóa
  Finished                           mã hóa
  Application Data                   mã hóa
~~~

TLS 1.3 có thể dùng session resumption/PSK, 0-RTT và các biến thể xác thực; không phải mọi phiên đều có certificate handshake như sơ đồ full handshake. Với capture **không có session secrets**, không được kết luận “server không gửi certificate” chỉ vì Wireshark không hiển thị Certificate message sau ServerHello.

### 5.3. So sánh minh bạch

| Thông tin | TLS 1.2 trong full handshake phổ biến | TLS 1.3 trong full handshake phổ biến |
| --- | --- | --- |
| ClientHello | Thường đọc được | Thường đọc được phần outer ClientHello |
| ServerHello | Thường đọc được | Thường đọc được phần ServerHello |
| Server certificate | Thường xuất hiện plaintext nếu full handshake | Được bảo vệ sau ServerHello |
| Selected ALPN | Thường trong ServerHello, có thể đọc được | Thường trong EncryptedExtensions, được bảo vệ |
| Post-handshake/application data | Mã hóa | Mã hóa |
| Alert | Trước khi có keys có thể thấy; sau đó được bảo vệ | Nhiều alerts được bảo vệ, có thể không thấy alert type |
| Dùng chỉ server private key giải mã | Chỉ trong vài kịch bản TLS 1.2/RSA key exchange cũ và đầy đủ điều kiện | Không giải mã phiên TLS 1.3 hiện đại |

**Điểm rất dễ sai:** Trường `legacy_version` hoặc TLS record version `0x0303` trong TLS 1.3 có thể mang giá trị tương thích với TLS 1.2. Đừng kết luận negotiated TLS version chỉ từ **một** record header. Xem các extension/version negotiation fields mà dissector hỗ trợ và kiểm tra endpoint logs.

### 5.4. TLS 1.3 “Application Data” không đồng nghĩa HTTP data

Sau một giai đoạn TLS 1.3, những record mang **outer content type application_data (23)** có thể chứa **handshake messages được mã hóa, alerts được mã hóa hoặc application data**. Nếu bạn chỉ thấy nhãn “Application Data”, không được suy rằng HTTP request đã bắt đầu ngay trong record đó.

Để xác minh HTTP data thực sự đã được gửi, cần client instrumentation, logs tại TLS endpoint hoặc decryption **được cấp quyền**. Packet timing có thể chỉ giúp đưa ra giả thuyết về thời điểm trao đổi tiếp diễn.

## 6. ClientHello, SNI, ALPN và ECH: metadata có thể lộ nhưng không chắc chắn

### 6.1. SNI

Trong một TLS ClientHello thông thường, extension **Server Name Indication (SNI)** có thể cho thấy hostname client muốn kết nối:

~~~text
tls.handshake.type == 1
tls.handshake.extensions_server_name == "api.example.com"
~~~

Tên trường tùy phiên bản Wireshark; kiểm tra Packet Details/autocomplete hoặc `tshark -G fields`. Có thể có các lý do khiến SNI không thấy:

- Client dùng IP literal, phiên TLS/protocol khác hoặc không gửi SNI.
- ECH hoạt động làm hostname thực nằm trong ClientHelloInner được bảo vệ.
- Capture bắt sau khi ClientHello đã đi qua, hoặc bị snaplen cắt/thiếu fragment.
- ClientHello ở interface/tunnel khác, protocol không được dissector nhận diện.
- Lưu lượng là QUIC hay TLS ở cổng khác và cần chọn đúng dissector.

**SNI không chứng minh HTTP Host hoặc URL path.** Một hostname có thể trỏ đến CDN/LB chung; HTTP authority/path có thể khác và nằm trong payload mã hóa. SNI có thể là tên bao phủ/placeholder khi dùng ECH.

### 6.2. ALPN

**Application-Layer Protocol Negotiation (ALPN)** giúp endpoints thương lượng giao thức ứng dụng như `h2` hoặc `http/1.1`. Trong ClientHello không được bảo vệ bởi ECH, Wireshark có thể đọc **danh sách client đề xuất**; nó không tự chứng minh server đã chọn giao thức nào. Với TLS 1.3, selected ALPN thường nằm trong **EncryptedExtensions**, nên không đọc được nếu thiếu secrets/endpoint logs.

Ví dụ:

~~~text
ClientHello offered ALPN: h2, http/1.1

Được hỗ trợ: client đề xuất hai giao thức.
KHÔNG được hỗ trợ: HTTP/2 chắc chắn đã thương lượng thành công.
~~~

Trong TLS 1.2, negotiated ALPN có thể hiện trong ServerHello nếu handshake tương ứng được capture. Với TLS 1.3, cần endpoint telemetry hoặc decryption hợp lệ để xác nhận negotiated ALPN. Không đoán ứng dụng HTTP/2 chỉ vì server port 443.

### 6.3. ECH (Encrypted Client Hello)

**ECH** nhằm bảo vệ các thông tin nhạy cảm trong ClientHelloInner, trong đó có hostname thực. Capture mạng có thể vẫn thấy **ClientHelloOuter**, IP server, packet sizes/timing và một số thông tin/extension công khai; **không mặc nhiên biết hostname thực**.

~~~text
Không ECH (trường hợp thường gặp):
  Outer ClientHello có SNI api.example.com

ECH được triển khai và chấp nhận:
  ClientHelloOuter có thể mang tên công khai/cover name
  ClientHelloInner được mã hóa chứa hostname/metadata thật
~~~

**Không thể đơn giản kiểm có extension liên quan ECH rồi kết luận toàn bộ ECH handshake thành công.** Phải xét version, khả năng hỗ trợ, retry/fallback và telemetry endpoint. Một hostname hiện trong outer SNI **có thể không phải** đích ứng dụng thật; ngược lại, ECH **không giấu IP đích, port và mọi đặc điểm timing** khỏi người quan sát ở đường mạng.

### 6.4. Certificate trong TLS 1.3

Không có `tls.handshake.certificate` trong pcap TLS 1.3 bình thường **không chứng minh server thiếu certificate**. Certificate thường nằm trong **encrypted handshake**; nếu cần kiểm tra trust, expiry, SAN, chain hoặc mTLS client certificate, hãy dùng **logs/diagnostics ở endpoint** hoặc một phép kiểm tra TLS chủ động được cấp quyền. Một phép kiểm tra từ máy khác/CA store khác cũng không tự chứng minh client thật có cùng kết quả trust.

## 7. Dữ liệu nào Wireshark vẫn chẩn đoán được dù không có plaintext?

Encryption hạn chế **nội dung**, nhưng không làm vô hiệu hóa mọi packet analysis.

### 7.1. Trên TCP

| Dữ kiện trong pcap | Có thể nói | Không thể tự suy |
| --- | --- | --- |
| SYN, SYN-ACK, ACK | Có tiến trình mở kết nối TCP ở điểm đo | TLS và HTTP đã thành công |
| Không thấy SYN-ACK trong cửa sổ | Ở điểm đo này chưa quan sát được reply | Firewall chắc chắn chặn; có thể sai interface/filter/return path |
| TCP RST | Một phía hoặc thiết bị trung gian gửi reset tới flow | Endpoint ứng dụng cụ thể là nguyên nhân gốc |
| TCP retransmission (Wireshark analysis) | Có dấu hiệu retransmission theo tập packet đã thu | Gói đã mất trên đường thật, nếu capture thiếu/đảo thứ tự |
| TCP zero-window | Bên nhận quảng bá window rất nhỏ hoặc zero trong flow | Lỗi do MTU hay firewall |
| TCP ACK, bytes theo thời gian | Có tiến triển truyền dữ liệu ở tầng TCP | Server đã commit giao dịch hoặc client đã đọc HTTP body |
| Nhiều TLS encrypted records | Có traffic được bảo vệ mang bytes giữa hai phía | Bao nhiêu HTTP requests, path, status hoặc nội dung |
| Connection đóng FIN | TCP peer báo đóng theo protocol | HTTP/gRPC request thành công |

Wireshark Expert Analysis như `tcp.analysis.retransmission` là **suy luận dựa trên packet đã capture**, không phải flag trong TCP header. Packet bị SPAN drop, timestamp sai, offload hoặc capture thiếu một chiều có thể khiến nhận định sai lệch.

### 7.2. Trên UDP/QUIC

- Thấy UDP datagrams tới IP:port của peer, số packet, lengths và timing.
- Có thể nhận diện QUIC long headers, versions, connection IDs hoặc Initial khi giao thức/phiên bản được Wireshark hỗ trợ.
- Không thể mặc định nhìn thấy QUIC 1-RTT STREAM/HTTP3 payload, HTTP status hoặc gRPC-like application semantics trong ciphertext.
- UDP không có TCP ACK/sequence/retransmission flags để suy giống TCP.
- Một QUIC logical connection có thể thay source IP/port qua NAT rebinding/migration; gán toàn bộ conversation bằng một 5-tuple có thể thiếu phần sau.

### 7.3. Lưu lượng hai chiều không chứng minh thành công nghiệp vụ

~~~text
Quan sát được:
  TCP established
  TLS ClientHello/ServerHello
  8 KB encrypted data client→server
  2 KB encrypted data server→client
  FIN bình thường

Không biết chỉ từ pcap:
  Có bao nhiêu HTTP requests?
  URL/method/path nào?
  Server trả 200, 401, 403, 502 hay 504?
  POST đã commit vào database chưa?
  gRPC stream kết thúc status OK không?
~~~

Đây là ranh giới **protocol evidence vs business outcome**. Một HTTP 500 có thể được truyền qua TLS/TCP rất “bình thường”; một TCP retransmission nhẹ không nhất thiết gây lỗi ứng dụng.

## 8. HTTP/1.1, HTTP/2 và gRPC trong TLS

### 8.1. HTTP/1.1 over HTTPS

Trong HTTP plaintext, Wireshark có thể đọc:

~~~text
GET /health HTTP/1.1
Host: api.example.com
...
HTTP/1.1 200 OK
~~~

Khi HTTP được bảo vệ bởi TLS, **method, path, Host/authority, headers, body và status** nằm trong ciphertext. Các bộ lọc:

~~~text
http.request.method == "GET"
http.request.uri contains "/health"
http.response.code >= 500
~~~

chỉ hữu ích nếu HTTP đã được dissector **giải mã/nhận diện hợp lệ**. Không có match trong file HTTPS mã hóa **không có nghĩa** client không gửi GET hoặc server không trả 5xx.

### 8.2. HTTP/2 multiplexing

HTTP/2 có thể mang nhiều stream trên **một TCP connection**:

~~~text
TCP conversation #C1 ─ TLS
    ├── HTTP/2 stream ID 1: GET /health
    ├── HTTP/2 stream ID 3: POST /orders
    └── HTTP/2 stream ID 5: gRPC request
~~~

Khi không có TLS secrets, `tcp.stream == 3` có thể chọn **toàn TCP connection**, nhưng không cho biết **HTTP/2 stream IDs** và dữ liệu HTTP/2 bên trong. Bộ lọc:

~~~text
tcp.stream == 3
tcp.stream == 3 && http2.streamid == 5
~~~

có ý nghĩa khác nhau: biểu thức thứ hai chỉ có kết quả nếu HTTP/2 được Wireshark decode. Một filter `http2.streamid == 5` không match **không chứng minh HTTP/2 không chạy** nếu TLS chưa được giải mã.

### 8.3. gRPC

gRPC thường sử dụng HTTP/2, trong đó method, metadata, message frames, trailers và `grpc-status` đi trong kênh được bảo vệ bởi TLS. Nếu chỉ thấy TCP/TLS:

- Không xác nhận RPC method cụ thể chỉ từ `tcp.port == 443`.
- Không xác nhận mã `grpc-status = 0` hay `UNAVAILABLE` nếu trailers mã hóa.
- Không phân biệt một **gRPC bidirectional stream** với nhiều unary RPCs từ tổng số TLS records.
- Không chứng minh client deadline hay server commit dựa trên FIN/RST.

Để chẩn đoán gRPC, đối chiếu `RPC method`, `deadline`, `grpc-status`, `trace ID`, `connection reset/GOAWAY` và backend metrics từ client/gateway/service logs. Nếu endpoint cho phép giải mã hợp lệ, lúc đó mới phân tích HTTP/2 frames và stream IDs trong Wireshark.

### 8.4. HTTP status cuối không thể đọc từ kích thước ciphertext

Một response encrypted 200 byte có thể là status 200 body nhỏ, redirect, error JSON hay TLS alert/handshake data tùy thời điểm. Không thiết kế quy tắc “packet 200 byte = HTTP 403”. **Traffic analysis** dựa trên kích thước/thời gian chỉ tạo giả thuyết thống kê và có thể sai, không thay application logs.

## 9. HTTP/3 và QUIC: không có TLS records trên TCP

QUIC sử dụng **UDP** và tích hợp TLS 1.3 handshake vào transport. HTTP/3 streams được mã hóa trong QUIC. Không thể lọc HTTP/3 bằng `tcp.stream` hay suy nó là “TLS over UDP với record layer giống TCP”.

~~~text
HTTP/2 over TLS/TCP:
  IP → TCP → TLS records → HTTP/2 frames

HTTP/3 over QUIC:
  IP → UDP → QUIC Initial/Handshake/1-RTT packets
                  → encrypted HTTP/3 streams
~~~

### 9.1. Những packet QUIC có mức quan sát khác nhau

| Cấp độ packet QUIC | Có thể thấy/giải mã điều gì? | Giới hạn |
| --- | --- | --- |
| Version Negotiation/Retry nếu có | Header/version/connection metadata theo phiên bản | Không mô tả application status |
| **Initial** | QUIC Initial protection dùng keys có thể được suy ra từ dữ liệu công khai theo quy tắc phiên bản; Wireshark hỗ trợ có thể đọc Initial/CRYPTO/TLS ClientHello | Không đồng nghĩa có secrets cho Handshake/1-RTT |
| **Handshake** | Header metadata ở mức protocol cho phép | Payload bảo vệ bằng handshake keys được thỏa thuận; không tự đọc nếu không có secrets |
| **0-RTT** | Một số metadata/length | Early application data được bảo vệ; không tự biết nội dung hay server đã chấp nhận |
| **1-RTT** | Outer IP/UDP, một số QUIC header/CID nếu hiển thị, timing/length | HTTP/3 frame, stream ID, status và body không đọc được nếu chưa giải mã hợp lệ |

**Lưu ý quan trọng:** QUIC **Initial** có cơ chế bảo vệ khác 1-RTT; nhiều bộ phân tích có thể giải mã Initial **mà không có session secrets bí mật**, vì keys Initial được suy ra theo phiên bản và Destination Connection ID gốc. Điều đó phục vụ nhận diện handshake, **không phá mã hóa ứng dụng**. Hỗ trợ/khả năng giải mã cụ thể phụ thuộc QUIC version, packet đủ bytes và Wireshark version.

### 9.2. Tránh kết luận sai từ QUIC Initial

~~~text
Đã thấy QUIC Initial và TLS ClientHello:
  Có bằng chứng client đã thử khởi tạo QUIC handshake
  tại điểm capture này.

Chưa thể khẳng định:
  QUIC handshake hoàn tất.
  HTTP/3 request đã gửi và được xử lý.
  Server trả HTTP 200/503.
  ECH đã được chấp nhận.
~~~

Để xác minh handshake/HTTP3, cần endpoint telemetry, qlog nếu được cấp quyền, log gateway/CDN, QUIC path metrics và có thể decryption hợp lệ. Một bản capture chỉ ở client thấy Initial nhưng không thấy reply có thể vì UDP bị chặn, route khác, capture thiếu packet hoặc timeout; không tự gán lỗi cho firewall.

### 9.3. Connection ID và NAT rebinding

QUIC có Connection ID, cho phép triển khai giữ kết nối logic khi 5-tuple mạng thay đổi theo điều kiện giao thức. Một số packet/connection IDs được rút gọn hoặc thay đổi; khả năng liên kết chỉ bằng pcap có giới hạn. Đừng dùng **một `udp.stream == N` hoặc một cặp IP:port** làm bằng chứng hoàn chỉnh cho cả đời QUIC connection nếu có NAT rebinding/migration.

### 9.4. UDP 443 không tự chứng minh QUIC

~~~text
udp.port == 443
quic
~~~

`udp.port == 443` chỉ xác nhận UDP datagram có port 443; có thể là QUIC hoặc giao thức UDP khác. `quic` chỉ match nếu dissector nhận diện; không match cũng **chưa loại trừ QUIC** nếu packet bị mã hóa/thiếu/chưa hỗ trợ version hoặc không bắt được Initial. Kết hợp log endpoint và chặng UDP tương ứng.

## 10. DNS: plaintext, DoT, DoH và DoQ

Không phải mọi hoạt động DNS đều hiện dưới filter `dns`.

### 10.1. Truy vấn DNS truyền thống

DNS qua UDP/TCP 53 thường không mã hóa trên đường giữa client và resolver, nên tại điểm đo phù hợp có thể xem:

~~~text
dns
dns.qry.name == "api.example.com"
dns.flags.rcode == 3
~~~

Trong một capture đủ dữ liệu, query name, type, response code (ví dụ NXDOMAIN) và A/AAAA có thể đọc được. Tuy nhiên DNS ở loopback, cache, split DNS/VPN hoặc DoH/DoT sẽ tạo khác biệt.

### 10.2. DNS-over-TLS (DoT)

DoT thường sử dụng TLS trên TCP 853, nhưng endpoint/port có thể thay đổi theo thiết kế. Người quan sát mạng có thể thấy `TCP 853` và TLS metadata; **DNS query/answer bên trong TLS không còn plaintext**. Không suy tên miền được tra từ record lengths hoặc chỉ vì một DNS server IP xuất hiện.

### 10.3. DNS-over-HTTPS (DoH)

DoH gửi truy vấn DNS dưới dạng HTTP/HTTPS, phổ biến trên TCP/TLS 443 hoặc transport thích hợp. Một capture từ client có thể chỉ thấy:

~~~text
Client → resolver.example:443/TCP
TLS records / application data
~~~

Nó **không tự hiện** `dns.qry.name` khi HTTPS mã hóa. Nhiều client còn dùng local resolver/cache hoặc proxy; do đó “không có UDP 53” không chứng minh không có DNS.

### 10.4. DNS-over-QUIC (DoQ)

DoQ sử dụng QUIC, thường có cổng được quy định cho dịch vụ DNS-over-QUIC nhưng deployment có thể khác. Metadata UDP/QUIC có thể nhìn thấy, nhưng DNS messages bên trong QUIC được bảo vệ. Một số QUIC Initial metadata có thể decode, **không có nghĩa** DNS query/answer đã lộ.

### 10.5. Bảng suy luận DNS an toàn

| Quan sát | Nhận định được phép | Không được kết luận |
| --- | --- | --- |
| `dns.qry.name` và response plaintext | DNS message đó tồn tại tại điểm đo | Đây là lookup duy nhất của ứng dụng |
| TCP 853/TLS tới resolver | Có traffic phù hợp DoT candidate | Đã biết query hostname nào |
| HTTPS 443 tới resolver DoH | Có kết nối tới resolver endpoint | Đã đọc được DNS query |
| Không thấy UDP 53 | Không quan sát DNS UDP 53 trong tập capture | Client không phân giải tên |
| QUIC Initial tới DNS server | Có nỗ lực QUIC handshake | Có DNS answer và app đã dùng IP đó |

## 11. SSH, VPN và IPsec: giới hạn ở những lớp khác

### 11.1. SSH

SSH thường bắt đầu bằng version banner và trao đổi key-exchange metadata mà packet analyzer có thể nhận diện trong phạm vi phù hợp. Sau khi keys được thiết lập, authentication messages, commands, terminal output, file transfer payload và nhiều metadata nội bộ **được bảo vệ**.

~~~text
Quan sát có thể thấy:
  TCP 22 hoặc custom port, SYN/ACK/FIN/RST
  SSH identification banner, một số KEX metadata
  Encrypted packet lengths/timing

Không tự biết từ pcap sau encryption:
  Username/password thực, lệnh shell đã chạy,
  Nội dung file, kết quả của SSH command, quyền user
~~~

Thấy một SSH connection có nhiều bytes không chứng minh đã đăng nhập thành công: có thể có handshake, authentication failure hoặc dữ liệu từ phiên trước. Dùng SSH daemon/client logs được phép để xác minh authentication, session lifecycle và error codes.

### 11.2. WireGuard

Trên underlay, WireGuard thường mang UDP encrypted tunnel messages. Điểm capture có thể thấy **outer peer IP/UDP port, datagram size, timing và một số message type metadata** khi dissector nhận diện. Nó **không nhìn thấy inner IP/port hay payload** được bảo vệ.

~~~text
Outer capture trên physical eth0:
  198.51.100.10:51820 ↔ 203.0.113.10:51820/UDP
  WireGuard encrypted data

Inner capture trên wg0 ở tunnel endpoint (nếu được phép):
  192.0.2.10:53124 ↔ 198.51.100.20:443/TCP
  TLS encrypted traffic bên trong, nếu app dùng HTTPS
~~~

**Giải mã một lớp VPN không nhất thiết giải mã TLS của ứng dụng**. Tại `wg0` có thể thấy inner TCP, nhưng HTTP vẫn nằm trong TLS ciphertext. Đừng gộp “VPN decrypt” với “HTTPS decrypt”.

### 11.3. IPsec ESP và NAT-T

ESP có thể bảo vệ IP payload/inner packet, tùy transport hay tunnel mode. Trên underlay:

- Có thể nhìn thấy outer IP, ESP SPI và sequence number (tùy encapsulation/capture), packet length/timing.
- Với NAT-T thường xuất hiện UDP 4500 chứa ESP, nhưng cần xác minh mode/port thật.
- **Inner IP/port và application payload trong tunnel mode** không tự đọc được.
- IKE control traffic có mức bảo vệ thay đổi qua trao đổi; không coi mọi IKE packet plaintext hoặc mọi IKE traffic là data payload.

Một filter `tcp.port == 443` tại NIC underlay có thể **không thấy HTTPS inner** vì traffic đang nằm trong ESP/UDP tunnel. Ở gateway sau IPsec decapsulation hoặc host trong protected network, capture có thể thấy inner TCP/TLS, nhưng HTTP vẫn mã hóa riêng nếu dùng HTTPS.

### 11.4. VPN nhiều lớp và reverse proxy

~~~text
Client HTTPS over VPN
      |
      v
Physical NIC:
  Outer WireGuard/IPsec ciphertext
      |
      v
VPN tunnel interface sau decapsulation:
  Inner IP + TCP + TLS ciphertext
      |
      v
Reverse proxy sau TLS termination:
  HTTP request metadata có thể có trong access logs
      |
      v
Proxy→backend (có thể là mTLS khác):
  TCP + TLS ciphertext mới, session keys khác
~~~

**Không có một điểm capture duy nhất mặc định cho biết toàn bộ yêu cầu**. Mỗi lớp dừng mã hóa ở vị trí riêng; một cuộc điều tra mạng cần chọn nơi quan sát phù hợp và có quyền.

## 12. Tìm đúng điểm đo trước khi mở Wireshark

### 12.1. Ma trận điểm quan sát

| Điểm capture | Thấy thường gặp | Không nên kỳ vọng |
| --- | --- | --- |
| Client physical NIC không VPN | IP/TCP/UDP, TLS/QUIC ciphertext, handshake metadata | HTTP plaintext trong HTTPS |
| Client physical NIC khi VPN full tunnel | Outer VPN peer/UDP hoặc ESP | Inner destination IP/HTTPS flow ở header ngoài |
| Client VPN interface | Inner IP/TCP/UDP và TLS/QUIC bên trong | HTTP plaintext nếu ứng dụng còn dùng TLS |
| Reverse proxy frontend NIC | Client↔proxy TLS sessions | Backend HTTP request plaintext chỉ vì proxy có TLS termination |
| Proxy application/access log | Method/path/status/latency theo cấu hình có quyền | Raw user secrets nên giữ tự do |
| Proxy→backend NIC | Một TCP/TLS connection mới hoặc plaintext theo kiến trúc | Client TLS session secrets tự áp cho upstream |
| Backend host | Kết nối upstream và app telemetry | IP client gốc nếu đã SNAT/proxy mà không có metadata |
| Kubernetes pod veth | Inner pod IP/port/TLS | Toàn overlay outer tunnel |
| Node underlay NIC | VXLAN/Geneve/ESP/WireGuard outer traffic | Inner plaintext nếu mã hóa/encapsulation che |

Trong container, `eth0` của pod không phải `eth0` của node. Với tunnel, `wg0` hoặc `tun0` có thể thấy inner traffic nhưng NIC vật lý thấy encrypted outer flow. Với load balancer, IP/port và TCP connection ID có thể thay đổi, nên **filter của chặng client không tự match ở chặng backend**.

### 12.2. Vì sao ghi endpoint thực rất quan trọng?

Một hostname có thể được DNS trả nhiều A/AAAA records, CDN IP hoặc proxy endpoint. Bắt vào `198.51.100.20:443` chỉ chứng minh traffic với IP đó, không biết chắc request path. Khi nghi site-to-site VPN, IP:port ở NIC underlay có thể là VPN peer chứ không phải API server.

Ghi:

~~~text
Capture point: client physical / VPN interface / proxy frontend / backend
Interface: ...
IP family: IPv4/IPv6
Observed 5-tuple: src IP:port → dst IP:port, protocol
Possible NAT/proxy/tunnel translation: ...
Start/end time + timezone: ...
Capture filter and snaplen: ...
Payload protection layers: VPN? TLS? QUIC?
~~~

## 13. Wireshark: quy trình phân tích mà không vượt phạm vi

### Bước 1 — Kiểm tra file và chất lượng capture

Mở pcap/pcapng bằng Wireshark, **clear Display Filter** trước khi nhìn packet list. Ghi tổng số packets, khoảng thời gian và capture interface. Kiểm capture có bị truncate (captured length nhỏ hơn original length), số drop tại collector, SPAN oversubscription, offload và timestamp/clock drift.

Nếu file được thu bằng capture filter `tcp port 443`, DNS/ICMP/UDP không match đã **không được giữ**. Không thể xóa display filter để khôi phục những packet đó. Một bản capture thiếu đầu handshake cũng không thể kết luận “ClientHello không tồn tại”.

### Bước 2 — Tìm cuộc hội thoại đúng

Dùng **Statistics → Endpoints** và **Statistics → Conversations** hoặc packet details để chọn **hai endpoint và cổng** trong cửa sổ lỗi. Với TCP, dùng `tcp.stream == N` sau khi xác định index của file; với UDP, có thể dùng `udp.stream == N` nếu bản Wireshark hỗ trợ.

~~~text
ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20
tcp.port == 443
tcp.stream == 3
udp.port == 443
~~~

**`tcp.stream` là index cục bộ của file, không phải trường on-wire.** Một TCP connection có thể chứa nhiều HTTP/2/gRPC streams; với TLS chưa giải mã, bạn chỉ đang phân tích **transport conversation**.

### Bước 3 — Tách TCP/TLS hay UDP/QUIC

Chọn nhánh phù hợp:

~~~text
TCP candidate:
  TCP SYN/SYN-ACK/ACK → TLS handshake → encrypted records

UDP/QUIC candidate:
  UDP flow → QUIC long-header/Initial (nếu nhận diện)
           → protected Handshake/1-RTT packets
~~~

Đừng thử `tcp.stream` cho HTTP/3. Đừng gọi mọi UDP 443 là QUIC. Nếu Wireshark không decode đúng giao thức trên port lạ, kiểm protocol/Decode As trong phạm vi hợp lệ trước khi suy dữ liệu trống.

### Bước 4 — Xem TLS handshake metadata nếu có

~~~text
tls
tls.handshake.type == 1
tls.handshake.type == 2
tls.handshake.extensions_server_name == "api.example.com"
~~~

Những filter trên có thể không match vì capture thiếu/không decode, ECH, QUIC layer hoặc TLS 1.3 encrypted handshake. Không cố gắng ép filter hiển thị **Certificate** trong TLS 1.3 khi không có secrets được phép.

### Bước 5 — Đo timing, size và transport errors

~~~text
tcp.stream == 3 && tcp.flags.reset == 1
tcp.stream == 3 && tcp.flags.fin == 1
tcp.stream == 3 && tcp.analysis.retransmission
tcp.stream == 3 && tcp.analysis.duplicate_ack
tcp.stream == 3 && tcp.analysis.zero_window
tcp.stream == 3 && tcp.len > 0
~~~

Đọc các packet liền kề khi đã lọc; các Expert flags là **heuristics**. Một TCP RST không tự chỉ ra user bị logout, backend gửi 502, TLS alert hay ai tạo reset. Một connection TCP được ACK không chứng minh app đã nhận/commit HTTP request.

### Bước 6 — Mở rộng khỏi TLS conversation

Khi nghi MTU/PMTUD, DNS, VPN hoặc proxy, clear filter stream và tìm:

~~~text
dns
icmp
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
udp.port == 443
~~~

ICMP PTB có thể đến **VPN gateway** chứ không phải client inner. DNS qua DoH/DoT không nằm trong DNS plaintext filter. Một pcap TCP-only có thể đã bỏ tất cả những packet này.

### Bước 7 — Viết rõ “nhìn thấy gì” và “không nhìn thấy gì”

Thay vì viết “Client đã gửi POST nhưng server không trả lời”, nếu pcap không giải mã:

> Quan sát được TCP handshake hoàn tất với edge IP, TLS ClientHello và encrypted records hai chiều. Trong cửa sổ lỗi có retransmissions và không thấy response TCP bytes trong 4,2 giây tại điểm đo. Không thể xác định HTTP method, path hoặc status từ ciphertext; cần request ID và proxy/backend logs để phân biệt upstream timeout với application delay.

Đây là kết luận **có giới hạn nhưng hữu ích**. Nó hướng đến phép kiểm tiếp theo mà không bịa ra dữ liệu ứng dụng.

## 14. Bộ lọc hiển thị cần biết và cách diễn giải

| Mục tiêu | Display filter ví dụ | Điều kiện/giới hạn |
| --- | --- | --- |
| TCP port 443 | `tcp.port == 443` | Không xác nhận đó là TLS/HTTPS |
| UDP 443 | `udp.port == 443` | Không xác nhận đó là QUIC |
| TLS được dissector nhận diện | `tls` | Phải có đủ packet và protocol dissection |
| TLS ClientHello | `tls.handshake.type == 1` | Không phải mọi ClientHello sẽ nằm trên TCP port 443 |
| TLS ServerHello | `tls.handshake.type == 2` | Không chứng minh handshake hoàn tất |
| SNI được decode | `tls.handshake.extensions_server_name == "api.example.com"` | Có thể ẩn/khác với ECH |
| TLS outer record Application Data | `tls.record.content_type == 23` | Với TLS 1.3 có thể chứa encrypted handshake/alerts |
| TLS alerts được decode | `tls.alert_message` | Alerts bảo vệ có thể không xuất hiện rõ |
| TCP RST | `tcp.flags.reset == 1` | Không tự xác định root cause |
| TCP retransmission candidate | `tcp.analysis.retransmission` | Phụ thuộc chất lượng capture |
| Zero-window | `tcp.analysis.zero_window` | Receiver backpressure, không tự là MTU |
| QUIC được nhận diện | `quic` | Dissector/version support và đủ packet |
| ICMPv4 PMTU | `icmp.type == 3 && icmp.code == 4` | Cần bắt ICMP ở đúng nơi |
| ICMPv6 PMTU | `icmpv6.type == 2` | Không phải mọi ICMP được capture |
| HTTP 5xx sau decode | `http.response.code >= 500` | HTTPS mã hóa không hiện status |
| HTTP/2 stream sau decode | `http2.streamid == 5` | Không có HTTP/2 field nếu TLS chưa decode |
| Một TCP connection | `tcp.stream == 3` | Index chỉ trong file |
| Client DNS plaintext | `dns.qry.name == "api.example.com"` | Không bao quát DoH/DoT/DoQ |

Tên trường có thể thay đổi theo phiên bản Wireshark. Nếu bộ lọc báo unknown field, kiểm **Packet Details/autocomplete** hoặc tài liệu `tshark -G fields` của bản cài; không coi đó là bằng chứng protocol không tồn tại.

### 14.1. Đừng nhầm `tls.record.content_type` và inner content type

Trong TLS 1.3, nhiều messages được đóng trong outer record kiểu Application Data 23, dù **inner plaintext type** thực là handshake, alert hoặc application data. Nếu không giải mã, Wireshark có thể chỉ biết outer type. Bởi vậy:

~~~text
tls.record.content_type == 23

Có thể suy: TLS record outer content type 23 được nhận diện.
Không thể suy: HTTP POST body đã được gửi.
~~~

### 14.2. Wireshark Follow TCP Stream không tự giải mã TLS

Follow TCP Stream có thể ghép các bytes theo thứ tự TCP và tách hướng. Với HTTPS, nội dung có thể là **TLS ciphertext**; xem chuỗi bytes không làm lộ HTTP method/status. Nếu decryption được phép và cấu hình đúng, Wireshark có thể làm việc trên phần protocol plaintext đã phục hồi; nếu không, dùng logs tại TLS terminator.

## 15. TShark và tcpdump: lệnh đọc-only an toàn

### 15.1. Quan sát giới hạn TCP/UDP metadata

~~~bash
# Ví dụ Linux trên interface eth0, chỉ với endpoint được phép.
# -nn: không resolve tên/IP/port; -c: giới hạn packet;
# -s 160: giới hạn bytes của mỗi packet được giữ.
sudo tcpdump -ni eth0 -nn -tttt -s 160 -c 120 \
  'host 192.0.2.10 and (tcp port 443 or udp port 443)'
~~~

**Lưu ý:** Snaplen 160 có thể cắt TLS ClientHello, QUIC Initial hoặc inner headers của nhiều tunnel. Nó hữu ích nếu mục tiêu chỉ là IP/TCP/UDP metadata và giảm thu payload, nhưng không thích hợp khi cần phân tích trường handshake nằm xa trong packet. Quyết định snaplen theo nhu cầu kỹ thuật **và quyền riêng tư**. `tcpdump` thấy oversized packet vì TSO/GSO/GRO chưa chắc packet đó đi trên dây.

### 15.2. TShark: đọc pcap về TCP flags và timestamps

~~~bash
# Đọc file đã có và được cấp quyền, không bắt traffic mới.
tshark -r /secure/approved/incident.pcapng \
  -Y 'tcp.stream == 3' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.flags -e tcp.len

# Các retransmission candidates, chỉ là heuristic
tshark -r /secure/approved/incident.pcapng \
  -Y 'tcp.stream == 3 && tcp.analysis.retransmission' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst -e tcp.seq
~~~

`frame.time_relative` thường tính từ mốc đầu **capture**, không tự tính từ đầu một TCP stream; khi chỉ display packet được chọn, nhiều frame xen giữa đã bị ẩn. Nếu có IPv6, các cột `ip.src`/`ip.dst` không đại diện cho `ipv6.src`/`ipv6.dst`, phải dùng trường phù hợp.

### 15.3. TShark: xem TLS metadata khi field được decode

~~~bash
tshark -r /secure/approved/incident.pcapng \
  -Y 'tls.handshake.type == 1' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst \
  -e tls.handshake.extensions_server_name

tshark -r /secure/approved/incident.pcapng \
  -Y 'tls.record.content_type == 23' \
  -T fields -e frame.number -e frame.len \
  -e ip.src -e ip.dst
~~~

Điều kiện SNI có thể trống vì ECH, ClientHello không có SNI, snaplen, IPv6/QUIC decoding hoặc khác phiên bản. Trong TLS 1.3, record type 23 **không đồng nghĩa application plaintext**. Không đặt secrets hoặc TLS key log contents vào dòng lệnh/report.

### 15.4. TShark: kiểm UDP/QUIC và ICMP

~~~bash
# UDP 443 là ứng viên QUIC; không chứng minh tất cả là QUIC
tshark -r /secure/approved/incident.pcapng \
  -Y 'udp.port == 443' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e udp.srcport -e ip.dst -e udp.dstport \
  -e frame.len

# Nhận diện QUIC khi phiên bản dissector hỗ trợ
tshark -r /secure/approved/incident.pcapng \
  -Y 'quic' \
  -T fields -e frame.number -e frame.time_relative \
  -e udp.srcport -e udp.dstport -e frame.len

# ICMP PTB/Fragmentation Needed đã capture
tshark -r /secure/approved/incident.pcapng \
  -Y '(icmp.type == 3 && icmp.code == 4) || icmpv6.type == 2' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst -e ipv6.src -e ipv6.dst
~~~

Nếu các lệnh cho **0 rows**, kiểm capture filters, interface, time window, decoder, IPv4/v6, encapsulation và phiên bản trước khi kết luận gói không tồn tại.

### 15.5. Kiểm tra field names

~~~bash
# Read-only: liệt kê field Wireshark/TShark đang hỗ trợ.
# Output có thể rất dài; có thể lọc cục bộ nếu được phép.
tshark -G fields
~~~

Tên field, khả năng decode QUIC Initial, HTTP/2 hoặc TLS extensions có thể thay theo phiên bản. Báo cáo nên ghi **Wireshark/TShark version**, nhất là khi so kết quả giữa hai máy phân tích.

## 16. Có nên giải mã TLS để đọc HTTP không?

**Chỉ giải mã trong môi trường hoặc phiên được ủy quyền** và khi mục tiêu kỹ thuật thật sự đòi hỏi nội dung plaintext. Trong nhiều sự cố mạng, **không cần giải mã**: TCP/TLS metadata, access logs, metrics và tracing đã đủ xác định chặng lỗi. Giải mã có thể làm lộ dữ liệu cá nhân, token, cookie, thông tin kinh doanh và nội dung nhạy cảm.

### 16.1. Những điều kiện tối thiểu trước khi nghĩ tới decryption

1. Có **quyền hợp lệ** đối với endpoint, phiên và dữ liệu cần phân tích.
2. Có mục đích rõ: cần phân biệt HTTP request/status nào, trong bao lâu, trên môi trường nào?
3. Có phạm vi dữ liệu tối thiểu: ưu tiên **lab, synthetic traffic, masked fixtures**, không chọn production user traffic mặc định.
4. Có phương án quản lý **session secrets** an toàn: sinh, lưu, phân quyền, thời hạn giữ, xóa và audit theo quy định.
5. Đã cân nhắc thay thế ít nhạy cảm hơn: access logs, tracing, endpoint debug metrics và request IDs.
6. Không làm suy giảm an toàn của dịch vụ bằng cách tắt TLS verification, downgrade crypto hoặc xuất private keys trái phép.

### 16.2. TLS session key log là gì?

Một số client/runtime trong **lab được cấp quyền** hỗ trợ xuất **per-session TLS traffic secrets** theo định dạng key log mà Wireshark có thể sử dụng để giải mã các packet tương ứng khi có đủ handshake/packet data.

~~~text
Lab client tạo TLS session
      |
      +-- pcap/pcapng được thu trong phạm vi thí nghiệm
      |
      +-- TLS session secrets được client xuất
          vào nơi lưu hạn chế quyền (nếu ứng dụng hỗ trợ)
      |
      v
Wireshark TLS preferences:
  (Pre)-Master-Secret log filename
      |
      v
Wireshark có thể decode thêm TLS/HTTP bytes
  của đúng phiên có secrets và packet đầy đủ.
~~~

Đây là sơ đồ **khái niệm**, không phải yêu cầu bật key logging trên production. Một số môi trường có biến môi trường `SSLKEYLOGFILE`, nhưng **không phải mọi client/OpenSSL runtime hỗ trợ hoặc luôn tôn trọng** biến đó. Không bật trên hệ thống nhiều user hoặc gửi file key log vào chat/ticket. File session secrets có thể trao cho người giữ nó khả năng đọc toàn bộ nội dung bảo vệ của những phiên tương ứng trong pcap.

### 16.3. Vì sao chỉ có private key của server thường không đủ?

Các phiên TLS hiện đại sử dụng (EC)DHE và **forward secrecy**. Traffic secrets được thỏa thuận từ ephemeral key agreement; **private key certificate của server không cho phép tự tính lại session keys**. TLS 1.3 không hỗ trợ kiểu giải mã “RSA key exchange dùng private key server” vốn chỉ tồn tại trong những cấu hình TLS 1.2 cũ và giới hạn.

Ngay cả với một key log được cấp quyền, Wireshark vẫn có thể không decode được toàn bộ nếu capture thiếu handshake liên quan, bị snaplen cắt, phiên có thay đổi keys mà secrets không đầy đủ, protocol/version không được hỗ trợ hoặc dữ liệu đã được mã hóa ở **lớp khác** (ví dụ TLS bên trong VPN).

### 16.4. Decryption không bảo đảm trả lời mọi câu hỏi nghiệp vụ

Ví dụ đã decode được HTTP POST và response `200` nhưng không thấy backend database commit. **HTTP 200** vẫn chỉ xác nhận response ứng dụng đã gửi tới một mức; cần business logs/DB telemetry để xác định side effects, idempotency và tính bền vững. Với gRPC bidirectional stream, giải mã packet có thể cho thấy DATA/trailers nhưng không tự xác nhận consumer cuối đã xử lý event.

### 16.5. QUIC decryption

QUIC Initial có thể được phân tích ở một mức **không cần session secrets** do cơ chế keys Initial; nhưng Handshake/1-RTT cần các keys được thỏa thuận và hỗ trợ đúng phiên bản/capture. Trong lab được phép, endpoint key logs có thể giúp dissector giải mã thêm QUIC/HTTP3. Không nhầm những keys Initial có thể suy từ public data với **traffic secrets dùng bảo vệ HTTP/3**.

## 17. Kết hợp Wireshark với log/telemetry để khoanh vùng

### 17.1. Bảng bằng chứng theo từng câu hỏi

| Câu hỏi | Wireshark có thể hỗ trợ | Nguồn xác minh tốt hơn cho nội dung |
| --- | --- | --- |
| Client có gửi TCP SYN không? | TCP flags tại client/edge capture | Client OS socket logs khi cần |
| SYN-ACK có tới client không? | Capture cả hai hướng + TCP sequence | Capture server/firewall nếu nghi mất đường về |
| TLS ClientHello đã đi chưa? | TLS dissector/packet timing | Client TLS logs |
| Certificate được client tin không? | Không tự xác nhận từ encrypted TLS 1.3 | Client trust/certificate validation logs |
| HTTP path/method nào? | Chỉ khi plaintext/decrypt hợp lệ | Access logs tại TLS terminator |
| Proxy trả 502 hay backend trả 502? | Không trực tiếp từ ciphertext client | Proxy upstream status/attempt logs |
| gRPC method/status gì? | Khi HTTP/2 decrypted hợp lệ | Client/server gRPC tracing |
| QUIC handshake/HTTP3 thành công? | Initial và UDP traffic, protocol metadata | QUIC qlog, endpoint logs và HTTP3 metrics |
| Có MTU/PMTUD vấn đề? | Packet sizes, TCP retransmits, ICMP PTB nếu capture | Tunnel gateway route/MTU counters/logs |
| VPN có chuyển payload inner không? | Outer lengths/timing; inner capture nếu có quyền | VPN endpoint counters/inner interface |

### 17.2. Correlation theo request ID và từng chặng

~~~text
Client request (trace_id=a1)
   |
   | client pcap: TCP/TLS ciphertext, timing
   v
Edge proxy log:
  trace_id=a1, method=GET, path=/orders,
  status=504, upstream=backend-2, upstream_time=10.0s
   |
   | edge→backend TCP/TLS riêng
   v
Backend log:
  trace_id=a1, DB timeout at 10.0s
~~~

Nếu chỉ nhìn client pcap, không thể biết status `504` và DB timeout. Khi ghép với log cùng `trace_id`, bạn có thể phân biệt network TCP retransmission với backend chậm, retry và timeout. **Đây là ví dụ giả định**, không phải số liệu thật.

### 17.3. Thời gian và phân biệt correlation với causation

Một spike retransmission xuất hiện cùng lúc HTTP 504 không tự chứng minh retransmission gây timeout: có thể backend đang quá tải, proxy retry, capture drop hoặc cùng bị ảnh hưởng bởi sự cố khác. Ghi:

- Mốc thời gian tuyệt đối và timezone ở mỗi nguồn.
- Clock offset/skew ước lượng (NTP/time sync có hoạt động không).
- 5-tuple ở mỗi chặng và mapping NAT/proxy.
- Request/trace ID, upstream attempt index, backend identity.
- Metrics p95/p99 latency, connect time, TLS handshake time, upstream response time.
- Kiểm tra dữ liệu **phản chứng**: request khác cùng connection vẫn tốt hay cùng backend khác cũng lỗi?

**Không gộp** nhiều upstream attempts của proxy thành một conversation vì client chỉ có một HTTP response cuối. Một request có thể sinh nhiều backend TCP connections khi proxy retry.

## 18. Quy trình quyết định: nên phân tích tiếp ở đâu?

~~~text
Client báo lỗi API/TLS/HTTP/gRPC/QUIC
                       |
                       v
          Packet có tại điểm đo đúng không?
             | Không → capture point/filter,
             |          NAT/tunnel/routing/drop
             | Có
             v
          Đã chọn đúng TCP/UDP conversation?
             | Không → endpoint IP/port/time,
             |          Statistics → Conversations
             | Có
             v
          Transport setup có bất thường?
             | Có → SYN/SYN-ACK/RST, ACK,
             |        retransmit, route, firewall
             | Không / Chưa rõ
             v
          Có handshake metadata đọc được?
             | Có → ClientHello, ALPN offered,
             |       SNI outer/ECH caveats
             | Không → TLS/QUIC decoder,
             |          snaplen, capture window
             v
          Nội dung app đang mã hóa?
             | Có → không suy URL/status từ ciphertext
             |       → app/proxy/endpoint telemetry
             | Không hoặc lab decode hợp lệ
             |       → HTTP/h2/gRPC fields
             v
          Đã đối chiếu source độc lập + clock?
             | Chưa → logs, trace IDs, second capture
             | Rồi
             v
          Kết luận có giới hạn + phép thử bác bỏ
~~~

### Tám bước thao tác

1. **Chốt triệu chứng:** Client nào, app/URL, transport, thời điểm/múi giờ, lỗi gốc, phạm vi user/site, kích thước/tần suất thất bại.
2. **Vẽ đường:** Client → DNS/proxy/VPN/LB → TLS terminator → backend. Ghi ở đâu TLS/QUIC/VPN/SSH/IPsec bắt đầu và kết thúc bảo vệ.
3. **Xác minh capture scope:** Interface, IP/port thực, pre/post NAT, inner/outer tunnel, capture filter, snaplen, drop/offload/time.
4. **Chọn conversation:** `Statistics → Conversations`, 5-tuple hai chiều, `tcp.stream/udp.stream`; không đồng nhất connection với RPC.
5. **Đọc metadata đáng tin:** SYN/ACK/RST, direction, TCP loss candidates, lengths/timing, TLS ClientHello, QUIC Initial/UDP, ICMP PMTU.
6. **Ghi rõ giới hạn:** TLS1.3 certificate encrypted? ECH? ALPN negotiated hidden? HTTP2/gRPC/HTTP3 opaque? Những field nào không quan sát được và vì sao?
7. **Chọn chứng cứ thay thế:** Client TLS logs, proxy access/error logs, trace ID, backend metrics, QUIC qlog hoặc lab decryption được duyệt khi thật cần.
8. **Kết luận và bàn giao:** Một giả thuyết được hỗ trợ, một giả thuyết cạnh tranh, phép thử an toàn phân biệt, không hạ TLS/thu secrets thiếu quyền hoặc sửa network config đồng loạt.

## 19. Mười hai tình huống chẩn đoán có lời giải

### Tình huống A — TLS 1.3 không thấy Certificate

**Bối cảnh giả định:** Wireshark thấy TLS ClientHello và ServerHello nhưng không có trường `tls.handshake.certificate`. Client vẫn truy cập HTTPS bình thường.

**Bằng chứng:** TLS 1.3 full handshake, các handshake messages sau ServerHello được bảo vệ; pcap không có session secrets. Client TLS log ghi certificate validation thành công.

**Nhận định:** **Không thấy Certificate trong pcap không chứng minh server không gửi certificate**. Đó là giới hạn đọc TLS 1.3. Nếu user báo lỗi trust thực, dùng logs và phép kiểm tra endpoint đã được duyệt, không tắt TLS hoặc đòi server private key.

### Tình huống B — Không có HTTP 504 nhưng user báo nhận 504

**Bối cảnh:** Client pcap có nhiều TLS Application Data records, nhưng `http.response.code == 504` không match.

**Bằng chứng:** Kết nối là HTTPS/TLS mã hóa; reverse proxy access log của cùng request ID ghi status 504 do upstream timeout.

**Nhận định:** Không có HTTP field là **dự kiến khi TLS chưa giải mã**, không phải bằng chứng user nói sai. Dùng proxy upstream time/status và backend log để tách network transport với application timeout.

### Tình huống C — SNI hiện một tên không giống URL do ECH

**Bối cảnh:** Client truy cập một hostname ứng dụng, pcap thấy outer ClientHello có SNI tên bao phủ khác, không thấy tên thật.

**Bằng chứng:** Endpoint logs cho biết ECH được dùng và handshake được chấp nhận; pcap chỉ thấy ClientHelloOuter cùng IP/timing.

**Nhận định:** Outer SNI **không nhất thiết là hostname ứng dụng** khi ECH được dùng. Không suy người dùng truy cập host khác chỉ từ outer SNI; xác minh metadata từ client/terminator được cấp quyền.

### Tình huống D — ClientHello ALPN có `h2` nhưng request không dùng HTTP/2

**Bối cảnh:** Wireshark thấy offered ALPN `h2,http/1.1`. Kỹ sư kết luận kết nối chắc chắn sử dụng HTTP/2.

**Bằng chứng:** TLS 1.3 negotiated ALPN thường nằm trong EncryptedExtensions; endpoint log cho biết server chọn `http/1.1`.

**Nhận định:** Offered protocols **không phải selected protocol**. Để xác định thực sự dùng HTTP/2, cần thông tin từ TLS endpoint hoặc decryption hợp lệ, không chỉ ClientHello.

### Tình huống E — HTTP/3 Initial đọc được, dữ liệu 1-RTT không đọc được

**Bối cảnh:** Wireshark đọc được QUIC Initial và TLS ClientHello, nhưng `http3` filter không ra HTTP status/body.

**Bằng chứng:** Initial protection có thể được bộ phân tích xử lý bằng keys suy ra từ dữ liệu công khai; 1-RTT data đã bảo vệ bằng secrets phiên.

**Nhận định:** **Decode Initial không đồng nghĩa decrypt HTTP/3**. Dùng qlog, endpoint HTTP/3 metrics hoặc key log lab được cấp quyền khi thật sự cần.

### Tình huống F — DoH khiến pcap không có DNS query name

**Bối cảnh:** Capture trên client không có `dns.qry.name` nhưng client vẫn dùng resolver và mở được HTTPS tới API.

**Bằng chứng:** Client DNS config cho thấy dùng DoH, traffic tới resolver qua HTTPS. Không có DNS UDP 53 plaintext trong cửa sổ capture.

**Nhận định:** Không nhìn thấy DNS query **không chứng minh không có lookup**. Thay vì ép DNS filter, kiểm client resolver/DoH telemetry và DNS cache theo quyền, tránh tắt encrypted DNS theo phỏng đoán.

### Tình huống G — WireGuard outer capture không thấy backend IP

**Bối cảnh:** Ở NIC vật lý, Wireshark chỉ thấy UDP giữa VPN peers; `ip.addr == 203.0.113.20` không match dù app qua VPN truy cập backend đó.

**Bằng chứng:** Inner packet được WireGuard mã hóa; capture tại `wg0` của endpoint được phép thấy inner IP/TCP 443, nhưng TLS vẫn mã hóa HTTP.

**Nhận định:** Tách hai lớp: **outer VPN ciphertext** và **inner HTTPS ciphertext**. Không có backend IP ở outer capture là điều bình thường; chọn điểm đo đúng để xem inner routing mà không xâm phạm nội dung HTTPS.

### Tình huống H — TLS 1.3 outer Application Data không chứng minh POST được gửi

**Bối cảnh:** Ngay sau ServerHello xuất hiện TLS record content type 23. Kỹ sư gọi đó là POST request đến backend.

**Bằng chứng:** TLS 1.3 bảo vệ các handshake messages tiếp theo trong outer Application Data records. App instrumentation chưa ghi POST trong cửa sổ đó.

**Nhận định:** **Outer type 23 không đủ phân biệt handshake, alert và application data**. Cần state/timing và client/proxy log, không gán HTTP method từ một TLS record label.

### Tình huống I — SSH xác thực thất bại nhưng pcap có nhiều encrypted bytes

**Bối cảnh:** Capture thấy TCP 22, SSH banner, key exchange và encrypted traffic hai chiều. Đội vận hành nói “đăng nhập SSH thành công”.

**Bằng chứng:** SSH daemon log báo authentication rejected; pcap không thể đọc nội dung bảo vệ sau key exchange.

**Nhận định:** Có traffic SSH không có nghĩa user authentication success. Dùng auth logs theo quyền; không thu password hoặc tìm cách xem plaintext user input trái phép.

### Tình huống J — 502 do proxy upstream mTLS, không phải client TLS

**Bối cảnh:** Client↔proxy TLS thành công. Client nhận 502. Chỉ có pcap client và người phân tích kết luận client certificate sai.

**Bằng chứng:** Proxy logs ghi upstream handshake failure tới backend qua mTLS với nguyên nhân server/backend trust policy. Đây là TLS **phiên thứ hai** khác client↔proxy.

**Nhận định:** Cần phân biệt **TLS chặng client→proxy** và **TLS chặng proxy→backend**. Một pcap client không thể cho biết certificate validation của upstream session. Chẩn đoán theo proxy upstream log và backend mTLS server log đã được cấp quyền; không tắt mTLS để thử.

### Tình huống K — TCP retransmission nhưng HTTP thành công

**Bối cảnh:** Pcap có một số `tcp.analysis.retransmission`, ứng dụng vẫn nhận HTTP 200 và latency trong SLO.

**Bằng chứng:** Client/proxy request logs và telemetry xác nhận request thành công; capture ở SPAN có một ít packet loss. Retransmission được Wireshark gán heuristic.

**Nhận định:** Không thể nói transport hoàn toàn không vấn đề, nhưng **retransmission ≠ thất bại HTTP**, và có thể bị ảnh hưởng bởi capture quality. Đánh giá tỷ lệ/RTT/counters và tác động người dùng thay vì thay TCP timeout.

### Tình huống L — TLS handshake không hoàn tất, alert không hiện

**Bối cảnh:** ClientHello/ServerHello xuất hiện, sau đó ciphertext ngắn rồi FIN hoặc timeout. Kỹ sư kết luận “server không gửi TLS alert vì không thấy Alert message”.

**Bằng chứng:** TLS 1.3 có thể mã hóa alerts; pcap không có secrets và có thể thiếu packet. Client logs cho biết certificate validation error hoặc handshake alert sau phần encrypted handshake.

**Nhận định:** Không thấy alert plaintext **không chứng minh không có alert**. Thu client/server TLS diagnostics và đối chiếu thời gian; packet chỉ hỗ trợ điểm ngừng trao đổi và close behavior.

## 20. Những lỗi suy luận cần tránh

1. **Đọc `TLS Application Data` thành HTTP request body.** TLS 1.3 còn dùng outer type này cho encrypted handshake/alerts.
2. **Không thấy HTTP 500 trong HTTPS pcap rồi nói API không trả 500.** HTTP status nằm trong ciphertext.
3. **Không thấy TLS 1.3 Certificate rồi nói server không gửi certificate.** Certificate thường được mã hóa.
4. **Coi TLS ClientHello offered ALPN là giao thức đã chọn.** Phải xác minh negotiated protocol.
5. **Coi SNI outer luôn là hostname thật.** ECH có thể bảo vệ ClientHelloInner.
6. **Coi một record TLS chứa một HTTP request.** Record boundaries không nhất thiết trùng message boundaries.
7. **Coi TCP ACK là chứng cứ application commit.** ACK chỉ ở mức TCP receive/acknowledgment.
8. **Coi QUIC Initial decode được là HTTP/3 1-RTT đã giải mã.** Keys bảo vệ khác nhau.
9. **Coi UDP 443 chắc chắn là QUIC.** Cần dissector/endpoint evidence.
10. **Dùng `tcp.stream` để tìm HTTP/3.** HTTP/3 chạy trên QUIC/UDP.
11. **Dùng `http2.streamid` trong TLS chưa giải mã và suy không có HTTP/2.** Field không xuất hiện vì payload không đọc được.
12. **Coi DNS UDP 53 vắng mặt là không có DNS.** DoH/DoT/DoQ, cache và resolver khác vị trí.
13. **Tìm IP backend trong outer WireGuard/ESP capture.** Inner IP có thể bị mã hóa.
14. **Chỉ nhìn một điểm đo rồi suy proxy/backend traffic.** TLS termination tạo chặng/connection khác.
15. **Không xét capture filter/snaplen.** File có thể đã mất packet/bytes quyết định trước Wireshark.
16. **Không xét TSO/GSO/GRO, capture drop và clock drift.** Timing/size/analysis có thể lệch.
17. **Thấy một RST rồi quy lỗi cho server ứng dụng.** Phải xác định nguồn tại từng chặng.
18. **Đề nghị lấy server private key để giải mã TLS 1.3.** Không hoạt động với forward-secure TLS hiện đại và gây rủi ro bảo mật.
19. **Bật TLS session key logging cho production user traffic khi chưa được cấp quyền.** Session secrets rất nhạy cảm.
20. **Tắt TLS, ECH, VPN, mTLS hoặc verification chỉ để dễ đọc pcap.** Tăng rủi ro và thay đổi hành vi hệ thống đang điều tra.
21. **Dùng ciphertext size làm bằng chứng URL/status.** Chỉ là chỉ dấu metadata, không phải plaintext.
22. **Không đối chiếu log ở TLS terminator.** Có thể bỏ sót 502/504 do upstream/app dù TCP client vẫn bình thường.

## 21. Mẫu bàn giao kết luận

~~~text
Sự cố / tác động / mức độ: ...
Thời điểm + timezone + clock offset ước lượng: ...
Client app, URL, protocol giả định và protocol quan sát: ...
Capture point, interface, namespace, inner/outer tunnel: ...
File pcap ID/hash nếu quy trình yêu cầu: ...
Capture filter/snaplen/cửa sổ/packet drops: ...
5-tuple, TCP stream hoặc UDP/QUIC conversation: ...
NAT, LB/proxy, TLS termination và các chặng đã đối chiếu: ...
TLS version & handshake fields quan sát được: ...
SNI outer / offered ALPN / ECH caveats: ...
TLS certificate/selected ALPN/HTTP status có thể đọc không?: ...
Nếu không: mã hóa, thiếu packet, chưa decode hay khác điểm?: ...
TCP SYN/ACK/RST/FIN, retransmits, window, RTT candidates: ...
UDP/QUIC Initial/1-RTT và packet sizes: ...
ICMP/PTB/DNS/outside-connection evidence: ...
Server/client/proxy logs, request/trace IDs, upstream attempt: ...
Chứng cứ dương tính hỗ trợ kết luận: ...
Những điều KHÔNG thể khẳng định từ pcap: ...
Giả thuyết cạnh tranh và phép thử phân biệt: ...
Decryption có được cấp quyền? Lưu session secrets? (nếu có): ...
Owner, phương án ít rủi ro, rollback, retention/an toàn dữ liệu: ...
~~~

Không đưa certificate private keys, TLS key logs, WireGuard keys, IPsec secrets, authorization headers, session cookies hay raw user payload vào ticket/chat. Khi chia sẻ screenshot Wireshark, kiểm endpoint/IP/hostname cũng có thể là thông tin nhạy cảm. **Display filter chỉ ẩn packet trong giao diện, không xóa dữ liệu khỏi file pcap gốc**.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Wireshark nhìn thấy TCP SYN/SYN-ACK và TLS records hai chiều. Có kết luận HTTP request thành công không?

**Đáp án:** Không. Đó là chứng cứ TCP/TLS trao đổi ở điểm đo; HTTP method/status/commit nằm trong application layer và có thể được mã hóa.

**Câu 2.** Vì sao `http.response.code == 504` không match trong HTTPS pcap không có secrets?

**Đáp án:** HTTP response code nằm trong TLS ciphertext, Wireshark không đọc được field HTTP. Cần log tại TLS terminator hoặc decryption hợp lệ.

**Câu 3.** TLS 1.3 full handshake không thấy Certificate sau ServerHello. Đây có phải lỗi server?

**Đáp án:** Chưa. Certificate và nhiều handshake messages sau ServerHello được mã hóa; pcap không có session secrets sẽ không hiển thị plaintext.

**Câu 4.** TLS 1.2 full handshake thông dụng có thể hiển thị server certificate không?

**Đáp án:** Có thể, vì phần lớn handshake trước khi bật bảo vệ thường plaintext. Session resumption/cipher/handshake variant và capture đủ dữ liệu vẫn cần xét.

**Câu 5.** `tls.record.content_type == 23` trong TLS 1.3 chứng minh record đó là HTTP POST không?

**Đáp án:** Không. Outer Application Data record có thể mang encrypted handshake/alert hoặc application data; không đọc được inner type nếu không giải mã.

**Câu 6.** ClientHello offered ALPN `h2,http/1.1` chứng minh server đã chọn `h2` chưa?

**Đáp án:** Chưa. Offered list khác negotiated ALPN; TLS 1.3 chọn giao thức trong EncryptedExtensions thường được bảo vệ.

**Câu 7.** Nếu ECH hoạt động, có thể coi outer SNI là hostname ứng dụng thật không?

**Đáp án:** Không mặc định. Hostname thật có thể nằm trong ClientHelloInner được bảo vệ; outer SNI có thể chỉ là cover/public name.

**Câu 8.** ECH có che IP đích và packet timing ở lớp IP không?

**Đáp án:** Không. ECH bảo vệ thông tin ClientHelloInner, không ẩn toàn bộ metadata đường mạng.

**Câu 9.** `tls.handshake.type == 1` không match. Có nghĩa client không gửi ClientHello không?

**Đáp án:** Không đủ. Có thể capture bắt muộn, filter sai, snaplen cắt, tunnel che, QUIC dissection khác, hoặc TLS protocol không được nhận diện.

**Câu 10.** QUIC Initial thường có thể decode một phần mà không có session secrets riêng vì sao?

**Đáp án:** Initial keys trong các phiên bản QUIC tương ứng được suy từ thông tin công khai theo quy tắc giao thức. Điều này không giải mã được 1-RTT application data.

**Câu 11.** HTTP/3 qua QUIC có thể chọn bằng `tcp.stream == N` không?

**Đáp án:** Không. HTTP/3 dùng QUIC/UDP. Phải phân tích UDP/QUIC conversations, IDs và endpoint telemetry.

**Câu 12.** `udp.port == 443` có chắc là QUIC không?

**Đáp án:** Không. Nó chỉ là UDP trên port 443; cần dissector và evidence giao thức.

**Câu 13.** Một TCP stream có thể chứa nhiều gRPC RPCs không?

**Đáp án:** Có. HTTP/2 multiplex nhiều streams trên cùng TCP connection, nhưng không có secrets/HTTP2 decoding thì không tự thấy từng stream/method/status.

**Câu 14.** Không thấy `dns.qry.name` trong capture client có chứng minh client không lookup DNS?

**Đáp án:** Không. Có thể cache, local resolver, DoH/DoT/DoQ, capture filter sai hoặc DNS diễn ra trước cửa sổ bắt.

**Câu 15.** WireGuard underlay capture không có inner backend IP; có kết luận VPN không chuyển traffic không?

**Đáp án:** Không. Inner IP nằm trong encrypted tunnel packet; cần inner interface capture ở endpoint và VPN counters/logs được phép.

**Câu 16.** Capture ở `wg0` đã thấy inner TCP 443; có đọc được HTTP body không?

**Đáp án:** Không tự động. WireGuard đã được decapsulate, nhưng HTTP vẫn được TLS bảo vệ nếu dùng HTTPS.

**Câu 17.** Server private key đủ giải mã TLS 1.3 có ECDHE không?

**Đáp án:** Không. TLS 1.3 dùng forward-secure key agreement; private key certificate không cung cấp traffic secrets của phiên.

**Câu 18.** File TLS session key log có nhạy cảm không?

**Đáp án:** Rất nhạy cảm: có thể cho phép giải mã nội dung các phiên tương ứng. Chỉ tạo/dùng trong phạm vi được ủy quyền và quản lý như secrets.

**Câu 19.** Wireshark thấy retransmission, có chắc firewall drop không?

**Đáp án:** Không. Wireshark retransmission là heuristic; có thể do network loss, reordering, capture drop hoặc điểm đo. Cần capture/log/counters đối chứng.

**Câu 20.** TCP FIN hoặc ACK có xác nhận app đã commit database không?

**Đáp án:** Không. Đó là tín hiệu transport; cần ứng dụng/business telemetry để biết kết quả giao dịch.

**Câu 21.** TLS 1.3 không hiển thị TLS alert message sau handshake. Có chứng minh không có alert không?

**Đáp án:** Không. Alerts có thể được mã hóa, hoặc capture thiếu packet; dùng TLS endpoint logs và sự kiện close/timeout.

**Câu 22.** Khi nào nên cần decryption để điều tra?

**Đáp án:** Chỉ khi thật cần trường plaintext để phân biệt giả thuyết, và có quyền, phạm vi dữ liệu tối thiểu, cách bảo vệ secrets, lab hoặc nguồn phù hợp. Ưu tiên logs/metrics/tracing nếu đủ.

**Câu 23.** Trong Wireshark, nút Follow TCP Stream có biến ciphertext thành plaintext không?

**Đáp án:** Không. Follow giúp gom các byte của TCP connection; nếu TLS mã hóa, dữ liệu vẫn không đọc được nếu không có decryption hợp lệ.

**Câu 24.** Vì sao phải xác định TLS termination point khi điều tra HTTP 502?

**Đáp án:** Client↔proxy và proxy↔backend có thể là hai TLS sessions, TCP conversations và chính sách khác nhau. HTTP status/upstream error thường chỉ được xác minh ở proxy hoặc backend logs.

## 23. Bài thực hành tổng hợp: điều tra HTTPS/QUIC mà không giải mã trái phép

Sử dụng **lab đã được cấp phép hoặc pcap/pcapng được làm sạch**. Chuẩn bị các phần dữ liệu sau (có thể dựng packet timeline mô phỏng nếu không có capture thật):

- Một client gọi HTTPS TCP 443 với TLS 1.3; có ClientHello, ServerHello, encrypted records, một đoạn retransmission và proxy trả `504` theo access log.
- Một thử nghiệm QUIC/HTTP3 trên UDP 443 với QUIC Initial và 1-RTT packets; chỉ Initial có metadata handshake được decode.
- Một DNS query plaintext và một lượt DNS qua DoH mà query name không hiện trong pcap.
- Một tunnel WireGuard với capture **outer peer UDP** và **inner TCP/TLS** tại endpoint được phép.
- Một bảng proxy/backend logs có cùng trace ID, ghi upstream connect/response time.

### Nhiệm vụ A — Ghi đúng mức quan sát

Tạo bảng từng packet nhóm: **IP/port/timing có thấy? ClientHello/SNI/ALPN offered có thấy? TLS 1.3 Certificate có thể đọc? HTTP path/status có thể đọc?** Ghi bằng chứng có/không, giải thích tại sao **không thấy** khác **không tồn tại**.

### Nhiệm vụ B — Dùng filter theo từng tầng

Lọc `tcp.port == 443`, `tls.handshake.type == 1`, `tcp.analysis.retransmission`, `udp.port == 443`, `quic` và ICMP PTB trên bản capture có dữ liệu tương ứng. Không ép HTTP display filters vào ciphertext rồi coi 0 rows là HTTP chưa hoạt động.

### Nhiệm vụ C — Chỉ ra giới hạn của QUIC Initial và ECH

Giải thích vì sao Initial decode được **không đồng nghĩa HTTP3 decryption**, vì sao offered ALPN không bằng selected ALPN, và vì sao hostname trong outer SNI không nhất thiết là hostname ứng dụng khi ECH hoạt động.

### Nhiệm vụ D — Đối chiếu packet với log

Từ một TCP stream có 5 giây ít hoặc không có response bytes, dùng `trace_id` và proxy/backend logs để phân biệt **network loss** so với **upstream application delay**. Ghi rõ packet capture có hỗ trợ giả thuyết nào và không hỗ trợ điều gì.

### Nhiệm vụ E — Báo cáo bảo mật

Không thu TLS session secrets thực, không tắt TLS/DoH/VPN/mTLS. Nếu dùng lab key log giả định, chỉ mô tả vai trò và cách bảo vệ, không nộp file key log hoặc plaintext nhạy cảm. Đưa ra phép thử bổ sung **không làm suy yếu bảo mật** và tên owner của bước đó.

**Điều kiện đạt:** Người học nộp bảng có **capture point, protection boundary, display filters, metadata quan sát được, nội dung không thể đọc, chứng cứ log tương ứng, giả thuyết cạnh tranh và phép thử an toàn**. Kết luận phải phân biệt rành mạch **bắt được packet**, **nhận diện handshake**, **giải mã nội dung ứng dụng** và **xác minh kết quả nghiệp vụ** — bốn mức không được đánh đồng.
