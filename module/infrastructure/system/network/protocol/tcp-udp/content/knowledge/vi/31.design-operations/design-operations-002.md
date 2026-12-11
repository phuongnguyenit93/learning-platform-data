# Chọn giao thức, kiểu thông điệp và mô hình kết nối

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Chọn TCP hoặc UDP dựa trên yêu cầu về độ tin cậy, thứ tự, latency, throughput và kích thước dữ liệu.
- Phân biệt byte stream của TCP với datagram có ranh giới của UDP.
- Thiết kế framing và message format cho giao thức ứng dụng chạy trên TCP hoặc UDP.
- Chọn mô hình request-response, streaming, pub/sub hoặc trao đổi hai chiều liên tục.
- Quyết định khi nào dùng kết nối ngắn hạn, kết nối persistent, connection pool hoặc session logic ở tầng ứng dụng.
- Nhận biết các hệ quả của NAT, firewall, load balancer, reconnect và quản lý trạng thái server.
- Xác định khi nào nên dùng giao thức cấp cao như QUIC thay vì tự xây cơ chế tin cậy trên UDP.
- Ghi rõ trade-off và kiểm thử thiết kế bằng workload thực tế.

## 1. Bắt đầu từ yêu cầu của ứng dụng

Chọn transport protocol là quyết định kiến trúc. Không nên bắt đầu bằng câu hỏi “TCP hay UDP nhanh hơn?” vì hiệu năng thực tế phụ thuộc workload, mạng, implementation và mục tiêu của ứng dụng. Hãy xác định trước dữ liệu cần truyền, điều gì xảy ra nếu dữ liệu mất hoặc đến sai thứ tự, thời gian phản hồi cho phép và cách các endpoint quản lý phiên.

Các câu hỏi quan trọng:

1. **Dữ liệu có bắt buộc đến đầy đủ không?** Một giao dịch thanh toán hoặc cập nhật cấu hình thường không thể bỏ mất một phần dữ liệu.
2. **Thứ tự có quan trọng không?** Một luồng lệnh hoặc bản cập nhật trạng thái có thể cần xử lý theo thứ tự; một số telemetry độc lập có thể chấp nhận mất hoặc đảo thứ tự.
3. **Dữ liệu có thể được gửi lại không?** Với âm thanh/video thời gian thực, một packet đến quá muộn có thể không còn giá trị.
4. **Thông điệp có nhỏ và độc lập không?** Datagram phù hợp với các thông điệp riêng biệt có giới hạn kích thước.
5. **Ứng dụng cần streaming liên tục hay request-response?** TCP cung cấp stream; UDP cung cấp datagram; tầng ứng dụng quyết định cách đóng gói thông điệp.
6. **Có cần nhiều luồng logic trên một kết nối không?** Một giao thức multiplexing có thể giảm số connection nhưng cần xử lý flow control và head-of-line blocking.
7. **Môi trường mạng có NAT, firewall hoặc proxy nào?** Chính sách mạng có thể ảnh hưởng khả năng duy trì TCP connection hoặc UDP mapping.
8. **Ai chịu trách nhiệm retry, deduplication, authentication và congestion control?** Không được để các trách nhiệm này mơ hồ giữa client và server.

Một quyết định tốt mô tả cả yêu cầu chức năng lẫn hành vi khi lỗi. Ví dụ: “Telemetry gửi mỗi 100 ms; mỗi mẫu độc lập, mẫu cũ không cần gửi lại, nhưng receiver cần biết sequence gap và loại bỏ dữ liệu quá hạn.” Yêu cầu này dẫn đến thiết kế khác với “Lệnh điều khiển phải được xác nhận và thực thi đúng một lần về mặt nghiệp vụ.”

## 2. So sánh TCP và UDP ở tầng transport

| Đặc điểm | TCP | UDP |
|---|---|---|
| Mô hình | Connection-oriented byte stream | Connectionless datagram |
| Thiết lập | Three-way handshake | Không có handshake transport bắt buộc |
| Ranh giới message | Không bảo toàn ranh giới message của ứng dụng | Mỗi datagram giữ ranh giới riêng |
| Độ tin cậy | ACK, retransmission và xử lý mất dữ liệu trong connection | Không có ACK/retransmission mặc định ở transport |
| Thứ tự | Cung cấp byte stream theo thứ tự | Datagram có thể mất, trùng hoặc đến sai thứ tự |
| Flow control | Có receive window | Ứng dụng tự thiết kế nếu cần |
| Congestion control | TCP stack điều chỉnh theo thuật toán congestion control | Ứng dụng/protocol phía trên phải có cơ chế phù hợp; không được gửi vô hạn |
| Overhead | Header cơ bản tối thiểu 20 byte, chưa tính options | Header 8 byte |
| Phù hợp | File transfer, API, database, SSH, phần lớn giao dịch cần đầy đủ byte | DNS, telemetry, realtime media, discovery và thông điệp độc lập |

TCP giúp ứng dụng nhận một luồng byte có thứ tự và loại bỏ nhiều công việc transport mà ứng dụng sẽ phải tự xây nếu dùng UDP. Tuy nhiên, TCP không biết ranh giới request hoặc transaction. Ứng dụng vẫn phải định nghĩa framing và xử lý timeout ở tầng của mình.

UDP giữ ranh giới datagram nhưng không đảm bảo datagram sẽ đến. Một `sendto()` thành công chỉ cho biết datagram được hệ điều hành chấp nhận để gửi; không xác nhận receiver đã nhận hoặc xử lý nó. Nếu ứng dụng cần reliability, ordering hoặc congestion control, phải dùng một protocol đã được thiết kế và kiểm thử cho các yêu cầu đó.

## 3. Chọn TCP khi cần byte stream tin cậy

TCP thường là lựa chọn phù hợp khi:

- Dữ liệu phải đến đầy đủ và theo thứ tự.
- Ứng dụng truyền file, tài liệu, cấu hình hoặc nội dung lớn.
- Giao thức có request-response và server cần phản hồi dựa trên toàn bộ request.
- Có thể chấp nhận retransmission và độ trễ phát sinh khi mất packet.
- Muốn tận dụng TCP flow control, congestion control, retransmission và socket API phổ biến.

Ví dụ: một client gửi lệnh cập nhật cấu hình gồm nhiều trường. Nếu một đoạn byte bị mất, TCP retransmit và giao ứng dụng một byte stream liên tục. Ứng dụng vẫn phải xác nhận request hợp lệ, xác thực quyền, xử lý idempotency và trả kết quả nghiệp vụ.

TCP không bảo đảm rằng server đã thực hiện thao tác chỉ vì client nhận ACK. ACK ở TCP xác nhận byte đã được TCP stack phía nhận tiếp nhận theo semantics của transport; nó không phải acknowledgement của database commit hoặc hành động nghiệp vụ.

### Lưu ý về head-of-line blocking

TCP cung cấp byte stream theo thứ tự. Nếu một segment bị mất, dữ liệu mới hơn có thể đã đến receiver nhưng ứng dụng thường không được giao byte sau vùng bị thiếu cho đến khi gap được phục hồi. Đây là head-of-line blocking ở cấp stream.

Với một ứng dụng truyền file, chờ byte bị mất thường là lựa chọn đúng vì file cần đầy đủ và đúng thứ tự. Với nhiều luồng media hoặc dữ liệu độc lập cần latency thấp, việc một luồng chờ retransmission có thể làm chậm dữ liệu khác nếu tất cả cùng dùng một TCP stream.

## 4. Chọn UDP khi datagram là đơn vị dữ liệu tự nhiên

UDP thường phù hợp khi:

- Mỗi thông điệp nhỏ, độc lập và có thể xử lý riêng.
- Dữ liệu cũ mất giá trị nhanh; gửi lại có thể gây hại hơn bỏ qua.
- Ứng dụng cần kiểm soát thời điểm gửi và chấp nhận loss có giới hạn.
- Một request nhỏ cần response nhanh mà không muốn handshake transport riêng cho từng trao đổi.
- Protocol có cơ chế sequence, timeout, authentication và congestion control phù hợp với workload.

Ví dụ: client gửi vị trí thiết bị mỗi 100 ms. Nếu một mẫu bị mất, mẫu mới hơn có thể thay thế nó. Gửi lại mẫu cũ có thể làm receiver xử lý thông tin đã lỗi thời. Ứng dụng có thể đặt sequence number và timestamp để nhận diện gap, duplicate và dữ liệu quá hạn.

UDP không tự động nhanh hơn TCP. Nó tránh một số cơ chế transport như handshake, retransmission và ordered byte stream, nhưng ứng dụng có thể phải tự triển khai reliability, congestion control, pacing, security và session management. Một UDP protocol được thiết kế kém có thể tạo nhiều packet loss, congestion hoặc amplification hơn TCP.

### UDP cần congestion control

Không nên coi UDP là cách bỏ qua congestion control. Ứng dụng gửi UDP phải điều tiết tốc độ, phản ứng với congestion/loss và tuân thủ giới hạn đường truyền. Với media realtime, có thể dùng bitrate adaptation, pacing và feedback từ receiver. Với protocol mới, nên dựa trên tiêu chuẩn và implementation đã được đánh giá thay vì tự tạo thuật toán gửi không giới hạn.

## 5. Thiết kế kiểu thông điệp: stream hay datagram

Transport protocol không tự quyết định toàn bộ cấu trúc message. Ứng dụng cần xác định message type, version, length, identifier, payload và cách xử lý lỗi.

### TCP: framing cho byte stream

TCP có thể chia một lần `write()` thành nhiều segment hoặc gộp nhiều lần write trong quá trình truyền. Một lần `read()` cũng có thể trả về ít byte hơn yêu cầu. Vì vậy, không được giả định một lần write tương ứng một lần read.

Các kiểu framing phổ biến:

| Kiểu framing | Cách hoạt động | Phù hợp khi | Lưu ý |
|---|---|---|---|
| Fixed-size | Mỗi message có số byte cố định | Bản ghi đơn giản, cấu trúc cố định | Khó mở rộng khi payload thay đổi. |
| Delimiter-based | Kết thúc bằng ký tự/chuỗi phân cách | Dòng text, command protocol | Cần escape delimiter hoặc giới hạn line length. |
| Length-prefixed | Header chứa độ dài payload | Binary protocol và message có kích thước thay đổi | Kiểm tra length trước khi cấp phát; xử lý partial header/body. |
| Self-describing format | Dùng định dạng có cấu trúc như CBOR/Protobuf với framing rõ | Schema và versioning phức tạp | Vẫn cần quy tắc phân định message trên stream. |

Ví dụ length-prefixed frame:

~~~text
+----------------------+------------------------------+
| Length: 4 bytes      | Payload: Length bytes        |
+----------------------+------------------------------+
~~~

Pseudocode đọc frame phải lặp cho đến khi đủ header và payload:

~~~text
read_exactly(4 bytes) -> header
length = decode_length(header)
if length > MAX_FRAME_SIZE:
    reject_connection()
else:
    read_exactly(length bytes) -> payload
    parse_message(payload)
~~~

`read_exactly` là thao tác logic, không có nghĩa một lời gọi `recv()` sẽ luôn trả đủ byte. Implementation phải xử lý partial read, EOF, timeout và hủy connection. Kiểm tra overflow khi cộng header length với payload length.

### UDP: một datagram là một đơn vị nhận

UDP giữ ranh giới datagram. Nếu ứng dụng gửi một datagram, receiver đọc một datagram tương ứng. Tuy nhiên, nếu buffer nhận nhỏ hơn datagram, dữ liệu có thể bị truncate tùy API; receiver cần phát hiện truncation hoặc đặt giới hạn payload phù hợp.

Một UDP message có thể mang:

~~~text
+---------+---------+-----------+----------------+---------+
| Version | Type    | Message ID| Sequence/Time  | Payload |
+---------+---------+-----------+----------------+---------+
~~~

Các trường trên là ví dụ thiết kế. Chỉ thêm sequence number, timestamp, message ID hoặc flags khi ứng dụng có nhu cầu rõ ràng. Đặt giới hạn datagram size và tránh IP fragmentation; trên Internet, payload nhỏ hơn MTU hiệu dụng thường dễ vận hành hơn.

## 6. Versioning, message type và tương thích

Một protocol ứng dụng nên xác định cách client và server hiểu phiên bản message. Một header có thể gồm:

| Trường | Mục đích |
|---|---|
| Version | Xác định phiên bản schema/protocol. |
| Type | Phân biệt request, response, event, error hoặc control message. |
| Length | Xác định payload length nếu framing cần. |
| Request ID | Ghép response với request tương ứng. |
| Sequence number | Phát hiện gap, duplicate hoặc reorder nếu cần. |
| Flags | Tùy chọn như compression, fragmentation hoặc priority nếu protocol định nghĩa. |
| Payload | Nội dung nghiệp vụ. |

Không dùng một trường version để âm thầm thay đổi semantics mà client cũ không hiểu. Hãy định nghĩa quy tắc tương thích: field mới có optional không, unknown message type được bỏ qua hay trả lỗi, và client/server thương lượng tính năng như thế nào.

Với TCP, request ID hữu ích khi một connection có nhiều request đang chờ hoặc response có thể hoàn thành không theo thứ tự ở tầng ứng dụng. Với UDP, message ID/sequence number hữu ích để nhận diện datagram trùng, mất hoặc đến sai thứ tự. Tránh tái sử dụng ID quá nhanh nếu receiver có thể còn giữ state cũ.

## 7. Chọn mô hình giao tiếp ứng dụng

### Request-response

Client gửi request và chờ response. Đây là mô hình phổ biến cho API, RPC và truy vấn. TCP phù hợp khi request/response cần đầy đủ byte; UDP có thể phù hợp cho truy vấn nhỏ nếu protocol xử lý timeout, retry, response matching và amplification risk.

Một request-response protocol nên định nghĩa:

- Request ID hoặc correlation ID.
- Deadline/timeout cho mỗi request.
- Mã lỗi và quy tắc retry.
- Idempotency hoặc idempotency key cho thao tác có tác động.
- Kích thước request/response tối đa.
- Cách đóng hoặc tái sử dụng connection.

### Streaming

Streaming truyền dữ liệu liên tục hoặc theo chuỗi chunk. TCP thường phù hợp với file transfer, log stream và nội dung cần đầy đủ. UDP có thể phù hợp cho audio/video realtime khi frame quá hạn không cần retransmit; protocol thường cần timestamp, sequence, jitter buffer và feedback.

### Publish-subscribe

Publisher gửi event đến một hoặc nhiều subscriber thông qua broker hoặc multicast phù hợp. TCP thường dùng giữa client và broker để đảm bảo stream byte; UDP multicast có thể phù hợp trong mạng được quản lý khi một datagram cần đến nhiều receiver, nhưng delivery, membership và loss recovery cần được thiết kế riêng.

### Hai chiều liên tục

Một connection hai chiều có thể cho phép client và server gửi event bất cứ lúc nào. TCP persistent connection phù hợp cho control channel, WebSocket hoặc protocol riêng. Với UDP, hai endpoint gửi datagram độc lập và ứng dụng cần định nghĩa peer/session, authentication và state timeout.

## 8. Chọn mô hình kết nối và vòng đời

### Kết nối ngắn hạn

Client tạo kết nối, gửi một hoặc một nhóm request, nhận response rồi đóng. Mô hình này dễ hiểu và giới hạn state lâu dài, nhưng tạo thêm handshake, TLS setup và chi phí connection churn. Với nhiều request nhỏ, tạo connection mới cho từng request có thể tăng latency và tài nguyên.

### Kết nối persistent

Client giữ connection mở để gửi nhiều request hoặc stream dữ liệu. Lợi ích là giảm handshake lặp lại và hỗ trợ trao đổi hai chiều. Đổi lại, hệ thống cần xử lý idle timeout, keepalive, reconnect, server restart, connection draining và giới hạn số connection.

### Connection pool

Pool giữ một tập TCP connection để tái sử dụng. Cần đặt max connections, max idle, max lifetime, validation, queue timeout và retry policy. Connection có thể bị server hoặc middlebox đóng trong lúc idle; pool phải loại stale connection và chỉ retry thao tác an toàn.

### UDP peer/session

UDP không có connection handshake ở transport. Tuy nhiên, ứng dụng vẫn có thể duy trì session logic dựa trên peer address, token, connection ID hoặc trạng thái protocol. Session UDP cần idle timeout, giới hạn số session, authentication và cơ chế xử lý NAT rebinding nếu endpoint có thể thay đổi.

| Mô hình | Ưu điểm | Chi phí/rủi ro |
|---|---|---|
| TCP ngắn hạn | Vòng đời đơn giản, state tồn tại ngắn | Handshake và TLS setup lặp lại, connection churn. |
| TCP persistent | Giảm handshake, hỗ trợ stream hai chiều | Idle timeout, reconnect, state và resource management. |
| TCP connection pool | Tái sử dụng connection, kiểm soát concurrency | Stale connection, pool exhaustion, fairness và timeout nhiều tầng. |
| UDP stateless request | Ít state transport, phù hợp datagram nhỏ | Không có delivery guarantee; cần timeout, ID và chống spoofing. |
| UDP session logic | Hỗ trợ peer state và protocol realtime | Tự quản lý state, expiry, security, congestion và NAT rebinding. |

## 9. Multiplexing và head-of-line blocking

Multiplexing cho phép nhiều request hoặc stream logic dùng chung một transport connection. Nó giảm số connection và có thể cải thiện quản lý tài nguyên, nhưng semantics phụ thuộc protocol.

Nếu nhiều request chia sẻ một TCP byte stream, mất một segment có thể chặn việc giao các byte phía sau cho parser của stream đó. Một protocol có thể multiplex nhiều request nhưng vẫn chịu ảnh hưởng của TCP head-of-line blocking ở tầng transport.

QUIC chạy trên UDP và cung cấp nhiều stream độc lập với reliability, encryption và congestion control ở protocol QUIC. Mất dữ liệu của một stream không nhất thiết chặn việc giao dữ liệu đã sẵn sàng của stream khác, dù packet loss vẫn ảnh hưởng congestion và truyền lại các frame cần thiết. HTTP/3 dùng QUIC. Đây là ví dụ về việc dùng UDP làm nền cho một transport protocol cấp cao, không phải bằng chứng rằng UDP tự có reliability.

Chỉ chọn multiplexing khi ứng dụng cần concurrency hoặc stream independence. Đánh giá số stream, flow control, fairness, cancellation và hành vi khi một request chậm.

## 10. Security và bảo vệ giao thức

TCP hoặc UDP không tự xác thực người dùng hay mã hóa payload. Bảo vệ phụ thuộc protocol tầng trên:

- TLS thường được dùng trên TCP để xác thực server, mã hóa và bảo vệ integrity.
- DTLS cung cấp cơ chế bảo mật tương tự TLS cho datagram protocol phù hợp.
- QUIC tích hợp TLS 1.3 trong handshake và bảo vệ packet theo thiết kế QUIC.
- Application token hoặc message authentication có thể cần thêm cho session, tenant hoặc thiết bị.

Các nguyên tắc thiết kế:

- Xác thực trước khi cấp tài nguyên session lớn hoặc gửi response UDP lớn.
- Giới hạn message size, request rate, byte rate và số session.
- Đặt timeout cho handshake, request và idle connection.
- Chống replay nếu message có thể được gửi lại hoặc phát lại.
- Không tin source IP/port UDP là danh tính đã xác thực.
- Tránh response amplification đối với request UDP nhỏ chưa được xác minh.
- Không tự xây thuật toán mã hóa hoặc congestion control.

## 11. NAT, firewall và khả năng vận hành

TCP connection thường tạo state trên NAT và stateful firewall. Nếu connection idle lâu hơn timeout, mapping/state có thể bị xóa trong khi endpoint vẫn nghĩ socket còn mở. Ứng dụng persistent connection cần keepalive hoặc heartbeat phù hợp, idle eviction và reconnect.

UDP mapping thường được tạo hoặc làm mới khi NAT quan sát datagram. Mapping có thể hết hạn sau thời gian idle; public port có thể thay đổi khi mapping được tạo lại. Ứng dụng realtime hoặc peer-to-peer cần xem xét NAT traversal, endpoint discovery và NAT rebinding.

Một số môi trường chặn UDP hoặc chỉ cho phép UDP ở một số port. Nếu chọn UDP, kiểm tra firewall policy và fallback strategy nếu protocol hỗ trợ. Không giả định UDP luôn đi qua được chỉ vì TCP port tương ứng được phép.

Với load balancer L7, client-to-proxy và proxy-to-backend là hai connection độc lập. Cần quản lý timeout, connection pool, health check và backend draining ở cả hai phía.

## 12. Ví dụ chọn giao thức theo workload

| Workload | Lựa chọn thường phù hợp | Lý do và điều kiện |
|---|---|---|
| REST API và web service | TCP với TLS; HTTP/1.1 hoặc HTTP/2 | Cần request/response đầy đủ, ecosystem và tooling phổ biến. HTTP/3 dùng QUIC trên UDP khi client/server hỗ trợ. |
| Truyền file hoặc backup | TCP hoặc protocol tin cậy cấp cao | Byte cần đầy đủ và đúng thứ tự; retry/resume ở tầng ứng dụng vẫn có thể cần. |
| Database connection | TCP thường gặp | Protocol cần trao đổi command/response có thứ tự và session state. |
| DNS query thông thường | UDP thường dùng; TCP cũng được hỗ trợ khi cần | Datagram nhỏ và query-response; TCP dùng cho một số response lớn, zone transfer hoặc fallback theo protocol. |
| Voice/video realtime | UDP với RTP/RTCP hoặc transport phù hợp | Packet quá hạn có thể bỏ; cần jitter buffer, pacing, congestion feedback và bảo mật. |
| Telemetry mẫu độc lập | UDP có sequence/timestamp hoặc TCP nếu không được mất | Quyết định dựa trên việc có chấp nhận loss, lưu trữ lại và chi phí retry hay không. |
| SSH/remote shell | TCP | Cần byte stream tin cậy và tương tác theo thứ tự. |
| Game state realtime | UDP hoặc QUIC/transport chuyên dụng | Có thể ưu tiên state mới nhất, nhưng phải thiết kế reliability chọn lọc, authentication và congestion. |

Đây là lựa chọn phổ biến, không phải quy tắc cứng. Một hệ thống có thể dùng nhiều transport cho các loại traffic khác nhau: TCP cho control/configuration và UDP cho media hoặc telemetry realtime.

## 13. Ví dụ thiết kế message cho hai kiểu transport

### TCP control protocol

Một client gửi command cần response rõ ràng:

~~~text
Frame = Length(4 bytes) + Version(1) + Type(1) + RequestID(8) + Payload
~~~

Quy tắc:

1. Server đọc đủ 4 byte length.
2. Từ chối frame vượt `MAX_FRAME_SIZE` trước khi cấp phát.
3. Đọc đủ header và payload, xử lý partial read.
4. Xác thực message type/version và quyền của request.
5. Gửi response chứa cùng RequestID.
6. Client đặt deadline và phân biệt transport ACK với application response.
7. Khi reconnect, client không tự gửi lại thao tác không idempotent nếu chưa biết kết quả lần trước.

### UDP telemetry protocol

Một thiết bị gửi mẫu độc lập:

~~~text
Datagram = Version(1) + Type(1) + DeviceID(8) + Sequence(4) + Timestamp(8) + Payload
~~~

Quy tắc:

1. Giữ datagram dưới giới hạn kích thước đã chọn để giảm rủi ro fragmentation.
2. Receiver kiểm tra version, type, device identity/token và length.
3. Dùng sequence để phát hiện gap, duplicate và reorder.
4. Loại bỏ mẫu quá hạn nếu dữ liệu mới đã thay thế nó.
5. Giới hạn tốc độ gửi và phản ứng với congestion/loss.
6. Không tạo session state lớn trước khi xác thực nguồn theo thiết kế protocol.

Các kích thước trường trong ví dụ là minh họa. Protocol thực tế phải quy định byte order, alignment, maximum payload, version negotiation, authentication và cách xử lý malformed packet.

## 14. Retry, timeout và idempotency

TCP retransmission đảm bảo truyền lại byte ở tầng transport trong khi connection còn có thể phục hồi. Nó không thay thế retry request ở tầng ứng dụng. Nếu connection reset sau khi server đã thực hiện thao tác nhưng response bị mất, client không biết chắc thao tác đã thành công hay chưa.

Với thao tác có tác động, dùng idempotency key hoặc request ID được lưu bền vững để server nhận biết retry trùng. Đặt deadline tổng cho request; không để mỗi lần retry tự kéo dài vô hạn.

UDP request-response cần timeout và retry do ứng dụng quản lý nếu muốn reliability. Retry phải có backoff và jitter, giới hạn số lần, deduplicate ở server và congestion control. Gửi lại ngay lập tức khi không nhận response có thể làm congestion tệ hơn.

| Quyết định | Câu hỏi |
|---|---|
| Connect timeout | Mất bao lâu để thiết lập transport connection? |
| Handshake timeout | TLS hoặc application negotiation có deadline nào? |
| Request deadline | Toàn bộ thao tác được phép kéo dài bao lâu? |
| Read/write timeout | Ứng dụng chờ dữ liệu hoặc chờ gửi trong bao lâu? |
| Retry policy | Lỗi nào được retry, tối đa bao nhiêu lần và với backoff nào? |
| Idempotency | Nếu request được gửi hai lần, có gây tác động lặp không? |

## 15. Quy trình ra quyết định

Sử dụng trình tự sau khi thiết kế protocol:

1. Liệt kê message type, kích thước, tần suất và hướng truyền.
2. Phân loại message cần reliable delivery, ordering hay freshness.
3. Đặt latency/deadline và throughput mục tiêu.
4. Chọn TCP nếu cần ordered reliable byte stream và chấp nhận head-of-line behavior.
5. Chọn UDP nếu datagram độc lập, loss có thể chấp nhận hoặc protocol cấp cao có cơ chế phù hợp.
6. Nếu cần nhiều stream tin cậy với latency tốt hơn khi một stream mất packet, đánh giá QUIC thay vì tự xây transport trên UDP.
7. Chọn framing/message schema, versioning, request ID và error semantics.
8. Chọn connection lifecycle: short-lived, persistent, pool hoặc session logic.
9. Thiết kế timeout, retry, idempotency, authentication, rate limit và congestion control.
10. Kiểm tra NAT/firewall/load balancer và triển khai fallback khi transport không khả dụng.
11. Benchmark bằng workload gần thực tế và packet capture ở các điểm phù hợp.
12. Ghi lại lý do chọn, trade-off, failure mode và cách vận hành.

## 16. Ma trận kiểm thử trước khi triển khai

| Kịch bản | Điều cần kiểm tra |
|---|---|
| Packet loss | TCP retransmission; UDP sequence gap và feedback. |
| RTT/jitter cao | Deadline, timeout, buffering và user experience. |
| Reordering/duplicate | UDP deduplication và ordering logic; TCP stream semantics. |
| Payload lớn | TCP framing/flow control; UDP size limit và fragmentation. |
| Server restart | Reconnect, session recovery và request outcome ambiguity. |
| NAT idle timeout | Keepalive, heartbeat, stale mapping và reconnect. |
| Burst/concurrency | Rate limit, queue, backpressure và resource caps. |
| UDP bị chặn | Fallback hoặc báo lỗi rõ ràng nếu protocol hỗ trợ. |
| Malformed message | Parser bounds, validation và xử lý đóng kết nối. |
| Retry trùng | Idempotency key, duplicate suppression và consistency. |

## 17. Những nhầm lẫn thường gặp

- **“UDP luôn nhanh hơn TCP.”** UDP giảm một số transport behavior nhưng latency và throughput còn phụ thuộc workload, mạng và implementation.
- **“TCP gửi một message thì receiver đọc một message.”** TCP là byte stream; cần framing và xử lý partial read/write.
- **“UDP không cần congestion control.”** Ứng dụng/protocol dùng UDP vẫn phải điều tiết traffic và phản ứng với congestion.
- **“TCP ACK nghĩa là giao dịch đã commit.”** ACK chỉ thuộc transport; cần application acknowledgement cho kết quả nghiệp vụ.
- **“UDP socket `connect()` tạo TCP-style connection.”** UDP `connect()` thường chỉ đặt peer mặc định và lọc endpoint ở API/socket; không có three-way handshake UDP.
- **“Persistent connection luôn tốt hơn.”** Nó giảm handshake nhưng tăng state, timeout, reconnect và connection management.
- **“Tự thêm ACK/retry vào UDP là đủ để có transport tin cậy.”** Cần thêm ordering, deduplication, congestion control, flow control, security và xử lý edge case; ưu tiên protocol chuẩn khi phù hợp.
- **“QUIC là UDP không có khác biệt.”** QUIC xây transport tin cậy, mã hóa và multiplexed streams trên UDP; semantics khác UDP thuần.
- **“NAT mapping và application session là cùng một thứ.”** NAT state ở middlebox khác session state do ứng dụng quản lý.
- **“Source IP là danh tính client.”** NAT, proxy và spoofing khiến IP không thay thế authentication.

## Ghi nhớ

Chọn TCP khi ứng dụng cần ordered reliable byte stream và có thể chấp nhận retransmission cùng head-of-line blocking. Chọn UDP khi message là datagram độc lập, dữ liệu quá hạn có thể bỏ hoặc protocol cấp cao đã định nghĩa reliability, ordering, security và congestion behavior. TCP cần framing vì stream không bảo toàn ranh giới message; UDP giữ ranh giới datagram nhưng ứng dụng phải giới hạn kích thước và xử lý loss, duplicate, reorder. Chọn request-response, streaming, pub/sub hoặc hai chiều liên tục theo cách ứng dụng trao đổi dữ liệu; chọn short-lived, persistent, pool hoặc session logic theo latency và chi phí state. Định nghĩa version, message ID, timeout, retry, idempotency, authentication và rate limit. Kiểm tra NAT/firewall/load balancer, đo workload thực tế và ghi rõ trade-off trước khi triển khai.
