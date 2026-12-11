# Mô hình đe dọa đối với truyền tải TCP và UDP

TCP và UDP chỉ cung cấp chức năng vận chuyển dữ liệu qua IP. Chúng không tự xác thực người dùng, không mã hóa dữ liệu ứng dụng và không quyết định một request có được phép thực hiện hay không. TCP có kết nối, sequence number, ACK, retransmission và điều khiển luồng/tắc nghẽn; UDP gửi datagram độc lập và không cung cấp các cơ chế tin cậy đó. Những khác biệt này tạo ra các bề mặt rủi ro khác nhau, nhưng cả hai đều cần được bảo vệ ở tầng mạng, tầng vận chuyển và tầng ứng dụng.

**Mô hình đe dọa** giúp xác định tài sản cần bảo vệ, ranh giới tin cậy, đối tượng có thể gửi dữ liệu, đường tấn công và biện pháp giảm thiểu. Thay vì cho rằng TCP an toàn vì có handshake hoặc UDP nguy hiểm vì không kết nối, hãy xem từng thuộc tính mà ứng dụng thực sự cần: xác thực peer, bảo mật nội dung, chống replay, giới hạn tài nguyên, tính sẵn sàng và tính toàn vẹn nghiệp vụ.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, chương **Bảo mật**. Nội dung giúp phân tích rủi ro của TCP và UDP, chọn cơ chế bảo vệ phù hợp và xây dựng quy trình kiểm tra cho một dịch vụ mạng.

## Mục tiêu

Sau bài học, bạn có thể:

- Xác định tài sản, tác nhân, trust boundary và bề mặt tấn công của dịch vụ TCP/UDP.
- Giải thích vì sao TCP handshake, UDP checksum và địa chỉ IP không thay thế xác thực.
- Nhận diện SYN flood, connection exhaustion, reset/injection và rủi ro parser trên TCP.
- Nhận diện source spoofing, reflection/amplification, replay và datagram flood trên UDP.
- Đánh giá rủi ro do fragmentation, timeout, queue và trạng thái phiên.
- Chọn TLS, DTLS, QUIC, IPsec hoặc xác thực tầng ứng dụng theo yêu cầu.
- Thiết kế rate limit, timeout, bounded buffer, backpressure và logging an toàn.
- Lập threat model và kiểm tra biện pháp phòng thủ theo tình huống thực tế.

## 1. TCP và UDP không phải cơ chế bảo mật

TCP và UDP là giao thức tầng vận chuyển. Chúng có nhiệm vụ đưa dữ liệu giữa các endpoint theo semantics riêng, nhưng không thể tự trả lời các câu hỏi bảo mật quan trọng:

- Người gửi có đúng là người mà ứng dụng mong đợi không?
- Người gửi có quyền truy cập tài nguyên được yêu cầu không?
- Dữ liệu có bị đọc hoặc sửa bởi bên trung gian không?
- Một thông điệp cũ bị phát lại có được chấp nhận không?
- Một peer có thể tiêu tốn bao nhiêu CPU, bộ nhớ, socket hoặc băng thông?
- Một request được xử lý một lần hay có thể bị thực hiện lặp?

### Những điều TCP cung cấp

TCP cung cấp luồng byte có thứ tự trong một kết nối. Nó dùng handshake để đồng bộ trạng thái kết nối, sequence number và ACK để theo dõi dữ liệu, retransmission để phục hồi mất segment, flow control để bảo vệ receiver và congestion control để điều chỉnh tải trên mạng.

Những cơ chế đó không xác thực danh tính ứng dụng. Một kết nối TCP đã thiết lập vẫn có thể đến từ client không được phép. Handshake TCP không mã hóa dữ liệu, không xác minh chứng thư và không bảo đảm request hợp lệ.

### Những điều UDP cung cấp

UDP cung cấp datagram có port nguồn/đích và checksum theo quy tắc IP version. Nó không có handshake vận chuyển, ACK, retransmission, ordering hay congestion control tích hợp.

UDP checksum giúp phát hiện một số lỗi dữ liệu, không phải MAC hay chữ ký mật mã. Địa chỉ IP nguồn cũng không phải bằng chứng danh tính vì trong một số môi trường packet có thể bị giả mạo.

### Bảo mật cần được xây dựng ở lớp phù hợp

| Nhu cầu | Cơ chế thường dùng |
|---|---|
| Xác thực server và mã hóa TCP application data | TLS |
| Xác thực hai phía | Mutual TLS hoặc cơ chế identity phù hợp |
| Bảo mật datagram UDP | DTLS hoặc giao thức có bảo mật tích hợp |
| Transport bảo mật, stream tin cậy trên UDP | QUIC |
| Bảo vệ traffic ở tầng IP | IPsec |
| Quyền truy cập và danh tính người dùng | Authentication/authorization ở ứng dụng |
| Chống request lặp | Request ID, nonce, replay window, idempotency |
| Giới hạn tài nguyên | Rate limit, concurrency limit, timeout, bounded queue |

Không nên tự thiết kế thuật toán mã hóa hoặc giao thức xác thực nếu đã có tiêu chuẩn và thư viện được kiểm chứng phù hợp.

## 2. Xây dựng threat model

Một threat model hữu ích bắt đầu từ kiến trúc và luồng dữ liệu thật. Với một TCP/UDP service, hãy ghi lại client, server, cổng lắng nghe, load balancer, firewall, NAT, tunnel, service nội bộ và nơi lưu dữ liệu.

### Tài sản cần bảo vệ

Ví dụ tài sản của một dịch vụ mạng:

- Dữ liệu truyền: thông tin đăng nhập, nội dung nghiệp vụ, telemetry hoặc lệnh điều khiển.
- Danh tính và credential: token, khóa phiên, chứng thư và secret.
- Tính toàn vẹn nghiệp vụ: giao dịch không bị sửa hoặc thực hiện lặp.
- Tính sẵn sàng: CPU, RAM, socket, worker pool, băng thông và database.
- Trạng thái phiên: session table, receive window, request cache và connection state.
- Metadata: địa chỉ, port, thời điểm, kích thước và tần suất trao đổi.

### Tác nhân và khả năng

Đừng giả định mọi attacker đều có cùng quyền. Hãy mô tả khả năng phù hợp với hệ thống:

| Tác nhân | Khả năng có thể có | Rủi ro cần xét |
|---|---|---|
| Client Internet chưa xác thực | Gửi TCP connect hoặc UDP datagram | Parser abuse, flood, resource exhaustion |
| Client hợp lệ bị chiếm quyền | Có credential hoặc session token | Lạm dụng API, truy cập vượt quyền, traffic bất thường |
| Người dùng cùng mạng LAN | Quan sát hoặc gửi traffic trong segment | Spoofing, sniffing nếu không mã hóa, truy cập dịch vụ nội bộ |
| On-path attacker | Quan sát, trì hoãn, bỏ hoặc sửa traffic tùy vị trí | Eavesdropping, tampering, replay hoặc reset |
| Hạ tầng trung gian lỗi/cấu hình sai | NAT, proxy, firewall, tunnel thay đổi packet | Sai routing, lộ dữ liệu, lỗi checksum/MTU |
| Botnet hoặc nhiều nguồn phân tán | Gửi traffic từ nhiều endpoint | DDoS, quota toàn cục bị vượt |

Khả năng của attacker phụ thuộc mạng, kiểm soát ingress filtering, mã hóa, topology và vị trí quan sát. Không được coi một kịch bản là khả thi ở mọi môi trường.

### Trust boundary

Ranh giới tin cậy là nơi dữ liệu đi từ vùng kiểm soát này sang vùng khác, ví dụ:

- Internet sang load balancer.
- Load balancer sang service.
- Client chưa xác thực sang session đã xác thực.
- Guest VM sang host hoặc virtual switch.
- Service nhận dữ liệu sang database.
- Mạng nội bộ sang mạng đối tác qua VPN.

Ở mỗi ranh giới, xác định dữ liệu nào đã được xác minh, dữ liệu nào còn không tin cậy và thành phần nào chịu trách nhiệm kiểm tra.

## 3. Bề mặt tấn công của TCP

TCP duy trì trạng thái cho mỗi kết nối. Trạng thái này giúp cung cấp luồng byte tin cậy nhưng cũng tiêu thụ tài nguyên và tạo các điểm cần bảo vệ.

### SYN flood và cạn trạng thái kết nối

Trong quá trình bắt tay TCP, server nhận SYN và có thể giữ trạng thái chờ hoàn tất handshake. Nếu có lượng lớn SYN mà không có ACK cuối hợp lệ, tài nguyên hàng đợi kết nối chờ có thể bị chiếm dụng.

Các biện pháp phòng thủ thường gồm:

- SYN cookies hoặc cơ chế chống SYN flood phù hợp của hệ điều hành/load balancer.
- Điều chỉnh backlog và giới hạn kết nối theo năng lực thực tế.
- Firewall hoặc DDoS protection ở lớp mạng.
- Giám sát số kết nối ở trạng thái SYN-RECEIVED và tốc độ handshake thất bại.
- Giới hạn kết nối mới theo nguồn khi phù hợp, kết hợp bảo vệ toàn cục.

SYN cookies giúp giảm nhu cầu giữ trạng thái cho một số kết nối chưa hoàn tất. Chúng không thay thế capacity planning, lọc traffic, giới hạn tài nguyên hoặc bảo vệ ứng dụng sau khi kết nối được thiết lập.

### Connection exhaustion

Một client có thể mở nhiều kết nối, giữ chúng lâu hoặc gửi request chậm khiến server phải duy trì socket, buffer và state. Dù handshake hoàn tất hợp lệ, số lượng kết nối quá lớn vẫn có thể làm cạn file descriptor, bộ nhớ hoặc worker.

Biện pháp:

- Giới hạn tổng kết nối và kết nối theo client/account.
- Đặt idle timeout và deadline cho request.
- Dùng event-driven I/O hoặc thread pool có giới hạn.
- Giới hạn số request đồng thời trên mỗi kết nối.
- Áp dụng backpressure khi ứng dụng hoặc downstream chậm.
- Đóng kết nối không hoạt động theo chính sách được công bố.

Không đặt timeout quá ngắn nếu dịch vụ phải hỗ trợ mạng có RTT cao hoặc client di động. Hãy chọn timeout theo SLA và đo dữ liệu thực tế.

### TCP reset và injection

TCP dùng sequence number để sắp xếp byte stream. Một packet giả mạo có thể gây rối trạng thái kết nối nếu nó vượt qua các kiểm tra của endpoint. Blind injection khó hơn khi sequence number được tạo đúng và stack thực hiện các kiểm tra hợp lệ, nhưng không nên coi sequence number là cơ chế xác thực.

Các biện pháp:

- Dùng TLS để bảo vệ nội dung và xác thực peer ở tầng ứng dụng.
- Cập nhật hệ điều hành và TCP stack để nhận các cải tiến kiểm tra packet.
- Không dựa vào địa chỉ IP/port đơn thuần để xác định danh tính.
- Dùng firewall/stateful filtering phù hợp với topology.
- Điều tra RST bất thường bằng capture hai phía và log kết nối.

TLS bảo vệ nội dung ứng dụng trước việc sửa đổi/đọc trộm trên đường truyền; nó không ngăn mọi dạng DoS hoặc việc một thiết bị trung gian cắt kết nối.

### Rủi ro parser trên TCP stream

Vì TCP là byte stream, parser phải tự đóng khung message. Parser dễ bị lỗi khi:

- Length prefix vượt giới hạn.
- Message bị cắt giữa header hoặc payload.
- Client gửi từng byte chậm để giữ tài nguyên.
- Một buffer chứa nhiều frame nhưng parser chỉ xử lý một frame.
- Encoding hoặc delimiter không hợp lệ.
- Server cấp phát bộ nhớ theo length chưa kiểm tra.

Biện pháp:

- Kiểm tra length trước khi cấp phát.
- Giới hạn frame size, buffer mỗi kết nối và tổng buffer.
- Đặt header timeout, frame completion timeout và idle timeout.
- Xử lý EOF giữa frame như dữ liệu không hoàn chỉnh.
- Validate version, message type, schema và quyền trước khi thực hiện thao tác.
- Dùng parser đã kiểm thử với partial read, coalescing và malformed input.

## 4. Bề mặt tấn công của UDP

UDP không cần handshake vận chuyển và không giữ trạng thái kết nối theo cách TCP làm. Điều đó giảm một số chi phí nhưng khiến server phải cẩn thận với nguồn gửi, response và state do ứng dụng tạo.

### Source IP spoofing

Một datagram có thể mang địa chỉ IP nguồn giả nếu mạng cho phép packet spoofing. Server không thể xác minh nguồn chỉ bằng cách đọc IP header hoặc UDP header.

Biện pháp:

- Triển khai xác thực ứng dụng bằng MAC, AEAD, DTLS hoặc QUIC khi phù hợp.
- Dùng cookie/challenge nhỏ trước khi cấp state hoặc gửi response lớn.
- Áp dụng ingress/egress filtering tại các mạng do tổ chức quản lý.
- Không coi source IP, source port hay session ID không xác thực là identity.
- Ràng buộc session với credential và chính sách endpoint migration rõ ràng.

Ingress filtering như BCP 38 giúp giảm khả năng phát packet có source address không hợp lệ từ mạng tham gia triển khai. Một server ứng dụng không thể tự sửa mọi vấn đề spoofing của Internet.

### Reflection và amplification

Nếu server trả lời request nhỏ bằng response lớn, attacker có thể giả mạo source IP để phản hồi hướng đến nạn nhân. Dịch vụ UDP công khai cần đặc biệt chú ý response size trước xác minh.

Biện pháp:

- Giữ response trước xác minh nhỏ và cố định.
- Dùng stateless cookie/challenge-response.
- Đặt amplification budget và response cap.
- Giới hạn byte egress theo nguồn, phiên và toàn dịch vụ.
- Không trả lỗi chi tiết hoặc dữ liệu lớn cho request không hợp lệ chưa xác thực.
- Triển khai rate limiting và DDoS protection ở edge.

Xác minh khả năng nhận challenge không thay thế authentication. Sau challenge, ứng dụng vẫn cần kiểm tra danh tính và quyền trước khi trả dữ liệu riêng tư.

### UDP flood và resource exhaustion

Một lượng lớn datagram có thể tiêu tốn băng thông, CPU parse, socket receive queue và worker. Request nhỏ nhưng đắt cũng có thể làm server quá tải mà không cần nhiều byte.

Biện pháp:

- Rate limit theo source/prefix, session, account, operation và global.
- Giới hạn kích thước datagram, concurrency và queue.
- Parse header tối thiểu trước khi làm công việc đắt.
- Dùng bounded buffer và tránh cấp phát theo length chưa xác thực.
- Load shedding khi queue đầy.
- Giám sát socket drops, CPU, packet rate và response bytes.

Rate limit theo IP đơn lẻ có thể chặn nhầm nhiều người dùng sau NAT hoặc bị né bởi nhiều nguồn. Kết hợp nhiều tầng quota để bảo vệ các tài nguyên khác nhau.

### Replay và duplicate

UDP không loại bỏ datagram lặp ở tầng vận chuyển. Một packet cũ có thể được gửi lại hoặc đến trễ. Nếu payload là lệnh thay đổi trạng thái, việc xử lý lại có thể gây hậu quả nghiệp vụ.

Biện pháp:

- Nonce hoặc sequence number theo phiên.
- Replay window có kích thước và thời hạn giới hạn.
- Xác thực integrity trước khi cập nhật trạng thái.
- Request ID/idempotency key cho thao tác nghiệp vụ.
- Hạn sử dụng message và session.
- Cache kết quả có giới hạn để trả lại kết quả cho request retry hợp lệ.

Sequence number không phải cơ chế xác thực. Nếu không có MAC/AEAD hoặc cơ chế xác minh tương đương, attacker có thể giả mạo giá trị sequence.

## 5. Fragmentation và packet parser

IP fragmentation có thể làm tăng chi phí reassembly và tạo khác biệt giữa cách endpoint, firewall và công cụ phân tích xử lý packet. Nếu một fragment mất, toàn bộ IP datagram có thể không được tái lắp ráp.

Rủi ro gồm:

- Tốn bộ nhớ và thời gian cho reassembly.
- Firewall hoặc NAT xử lý fragment không nhất quán.
- Fragment đến không đầy đủ hoặc sai thứ tự.
- Ứng dụng UDP nhận datagram bị cắt cụt do buffer không đủ.
- Parser xử lý sai length hoặc offset do đầu vào bất thường.

Biện pháp:

- Ưu tiên datagram UDP nhỏ hơn PMTU để tránh fragmentation.
- Dùng PMTUD/PLPMTUD theo giao thức và cho phép ICMP cần thiết.
- Giới hạn số fragment, thời gian reassembly và tài nguyên liên quan ở hệ thống có thể cấu hình.
- Kiểm tra kích thước datagram nhận và phát hiện truncation.
- Validate mọi length, offset, count và version trước khi truy cập buffer.
- Không tự xây reassembly nếu có thể dùng cơ chế chuẩn hoặc giao thức đã kiểm chứng.

Với IPv6, router không phân mảnh packet trên đường đi; nguồn phải xử lý Packet Too Big và có thể tạo fragment theo quy tắc IPv6 khi cần. Thiết kế ứng dụng vẫn nên tránh phụ thuộc vào fragmentation.

## 6. Threats phổ biến và biện pháp phòng thủ

| Rủi ro | TCP | UDP | Kiểm soát chính |
|---|---|---|---|
| Flood làm cạn băng thông | Có | Có | DDoS protection, filtering, capacity, rate control |
| Cạn trạng thái vận chuyển | SYN/backlog, nhiều kết nối | State do ứng dụng tự tạo | SYN cookies, connection limits, stateless challenge, quota |
| Source spoofing | Khó hơn với kết nối đã thiết lập nhưng không phải identity | Đặc biệt đáng chú ý | Authentication, ingress filtering, cookie |
| Reflection/amplification | Có thể có ở một số dịch vụ phản hồi | Rủi ro phổ biến ở request-response | Response cap, anti-amplification budget |
| Replay | Có thể xảy ra ở tầng ứng dụng | Có thể xảy ra ở tầng ứng dụng | Nonce, replay window, idempotency |
| Injection/tampering | TLS bảo vệ nội dung | DTLS/QUIC/AEAD bảo vệ datagram/transport | Xác thực mật mã |
| Parser abuse | Stream framing, length, slow sender | Datagram length, schema, fragment | Bounded parser, timeout, validation |
| Resource exhaustion | Socket, buffer, worker, TLS CPU | Receive queue, parser, session table, egress | Quota, concurrency, queue bounds |
| Mất dữ liệu/sai thứ tự | TCP phục hồi trong kết nối; app vẫn cần transaction semantics | UDP không tự phục hồi | Protocol design, ACK/retry nếu cần |
| Metadata exposure | IP/port/timing vẫn lộ dù có TLS | IP/port/timing vẫn lộ dù có DTLS | Giảm metadata, tunnel/VPN khi cần |

Không có một biện pháp duy nhất giải quyết mọi hàng trong bảng. Cần xác định threat model và đặt kiểm soát ở đúng ranh giới.

## 7. Mã hóa và xác thực: chọn đúng công cụ

### TLS cho TCP

TLS tạo kênh bảo mật trên TCP. Khi cấu hình đúng, TLS cung cấp:

- Xác thực server bằng chứng thư và kiểm tra hostname.
- Mã hóa dữ liệu ứng dụng trên đường truyền.
- Integrity để phát hiện sửa đổi dữ liệu.
- Mutual TLS nếu server cần xác thực client bằng chứng thư.

Ứng dụng phải kiểm tra chứng thư và hostname đúng cách. Tắt certificate verification để “sửa lỗi kết nối” làm mất khả năng xác thực server và tạo nguy cơ man-in-the-middle.

TLS không ngăn DoS ở tầng TCP hoặc mọi loại traffic analysis. Server vẫn cần connection limits, timeout, rate limiting và kiểm soát chi phí handshake.

### DTLS cho UDP

DTLS cung cấp bảo mật kiểu TLS cho datagram transport. Nó xử lý các đặc điểm datagram như mất, reorder và duplicate theo thiết kế của giao thức.

DTLS không tự biến UDP thành luồng byte tin cậy. Ứng dụng vẫn phải quyết định semantics giao hàng, thứ tự và retry phù hợp. Cần dùng thư viện DTLS được duy trì và cấu hình certificate/identity đúng.

### QUIC

QUIC chạy trên UDP nhưng cung cấp transport có bảo mật tích hợp, congestion control, loss recovery và stream tin cậy. Nó dùng connection ID và có cơ chế hỗ trợ migration theo quy tắc giao thức.

QUIC không phải UDP thuần. Ứng dụng dùng QUIC cần thư viện chuẩn, cấu hình xác thực chứng thư đúng và theo dõi các giới hạn resource/anti-amplification của triển khai.

### IPsec và VPN

IPsec có thể bảo vệ traffic ở tầng IP giữa hai host hoặc gateway. VPN giúp bảo vệ traffic qua mạng không tin cậy, nhưng không thay thế authentication/authorization ở ứng dụng. Khi traffic đi vào mạng nội bộ qua VPN, vẫn cần phân đoạn mạng và kiểm soát quyền truy cập.

## 8. Xác thực, phân quyền và danh tính peer

Không dùng địa chỉ IP hoặc port làm bằng chứng duy nhất cho danh tính. Endpoint có thể thay đổi do NAT, DHCP, roaming, proxy hoặc load balancer.

Một thiết kế tốt tách ba khái niệm:

- **Network endpoint:** IP và port mà packet đến từ đó.
- **Authenticated identity:** người dùng, thiết bị hoặc service đã chứng minh danh tính.
- **Authorization context:** quyền của identity đối với thao tác và tài nguyên cụ thể.

Một client có thể đã xác thực nhưng vẫn không có quyền gọi một operation. Một endpoint được allowlist ở firewall cũng không tự động trở thành user đã xác thực.

### Nguyên tắc

- Xác thực server trước khi gửi credential hoặc dữ liệu nhạy cảm.
- Dùng mutual TLS hoặc credential riêng cho service-to-service khi phù hợp.
- Gắn session với identity đã xác thực, thời hạn và quyền cụ thể.
- Thu hồi hoặc xoay vòng credential khi có dấu hiệu lộ.
- Không ghi token, private key hoặc secret vào log.
- Kiểm tra authorization cho từng operation, không chỉ lúc mở kết nối.
- Giới hạn phạm vi credential để một service bị chiếm quyền không mở rộng toàn hệ thống.

## 9. Quản lý trạng thái và giới hạn tài nguyên

Một service an toàn cần giả định peer có thể chậm, ngắt kết nối hoặc gửi dữ liệu không đầy đủ.

### Timeout

Các timeout có thể gồm:

- Connect/handshake timeout.
- Idle connection timeout.
- Header completion timeout.
- Message/frame completion timeout.
- Request processing deadline.
- Session idle expiry.
- Retransmission/ACK deadline do giao thức ứng dụng quản lý.

Timeout phải phản ánh loại dịch vụ và mạng mục tiêu. Timeout vô hạn giữ tài nguyên; timeout quá ngắn làm hỏng client hợp lệ.

### Bounded resource

Giới hạn rõ:

- Tổng kết nối TCP.
- Kết nối hoặc session theo identity.
- UDP datagram size.
- Buffer trên mỗi connection/session.
- Tổng buffer của process.
- Số request đang xử lý.
- Queue length.
- Số phiên chưa xác thực.
- Số request retry đang chờ.
- Kích thước response và byte egress.

Khi đạt giới hạn, từ chối sớm hoặc giảm tải theo chính sách. Không để queue vô hạn vì nó biến burst thành độ trễ và bộ nhớ tăng không giới hạn.

### Backpressure

Nếu database hoặc downstream chậm, service cần giảm lượng request nhận mới hoặc tạm từ chối. Backpressure có thể truyền ngược từ worker pool đến socket reader, giới hạn concurrency hoặc queue.

Với UDP, sender không tự nhận được flow-control signal ở tầng vận chuyển. Nếu ứng dụng cần điều tiết sender, protocol phải định nghĩa feedback hoặc sender phải dùng cơ chế congestion control thích hợp.

## 10. Thiết kế thông điệp an toàn

### Với TCP

- Dùng framing rõ ràng: fixed-length, delimiter có escaping hoặc length-prefix.
- Giới hạn length trước khi cấp phát.
- Validate version, type và schema.
- Xác thực và phân quyền trước thao tác nhạy cảm.
- Xử lý partial read/write và EOF giữa frame.
- Dùng TLS thay cho tự mã hóa payload.
- Dùng request ID/idempotency key cho thao tác có thể retry.

### Với UDP

- Giới hạn datagram theo PMTU và tránh fragmentation.
- Validate header và payload length trước khi parse sâu.
- Xác thực datagram bằng DTLS, QUIC hoặc MAC/AEAD theo thiết kế chuẩn.
- Dùng nonce/sequence và replay window nếu cần chống phát lại.
- Dùng cookie stateless trước khi cấp nhiều trạng thái hoặc gửi response lớn.
- Đặt amplification budget, response cap và rate limit.
- Có congestion control/pacing cho unicast qua Internet.
- Giới hạn reassembly và duplicate cache.

### Không tự tạo crypto protocol

Tự ghép encryption, nonce, MAC, key exchange và replay protection rất dễ sai. Hãy chọn TLS, DTLS, QUIC hoặc thư viện mật mã đã được kiểm chứng. Nếu bắt buộc phải có protocol riêng, cần review chuyên môn độc lập và đặc tả threat model rõ ràng.

## 11. Ví dụ: một dịch vụ telemetry UDP

Giả sử thiết bị gửi telemetry định kỳ đến server. Một mẫu mới có thể thay thế mẫu cũ, nhưng server không được chấp nhận dữ liệu giả mạo hoặc cho phép một thiết bị chiếm hết tài nguyên.

Thiết kế có thể gồm:

1. Thiết bị thiết lập identity bằng một quy trình xác thực phù hợp.
2. Server cấp session ID gắn với identity và thời hạn.
3. Mỗi datagram có version, session ID, sequence, timestamp và authentication tag.
4. Server kiểm tra kích thước và cấu trúc trước khi xử lý.
5. Server xác minh authentication tag và replay window.
6. Sequence cũ hoặc duplicate bị loại bỏ.
7. Dữ liệu mới hơn được xử lý theo quota thiết bị.
8. Datagram quá lớn hoặc vượt rate limit bị drop.
9. Server theo dõi packet loss, sequence gap, queue drops và response bytes.
10. Session hết hạn thì credential/session được xác minh lại trước khi tiếp tục.

~~~text
Device
  |
  | UDP datagram + session + sequence + auth tag
  v
Server socket
  |
  v
Length / version / size validation
  |
  v
Identity + integrity + replay checks
  |
  v
Per-device quota + global limit
  |
  v
Telemetry handler
  |
  v
Bounded storage queue
  |
  v
Database / monitoring
~~~

Nếu telemetry là dữ liệu kiểm toán bắt buộc không mất, UDP best-effort có thể không phù hợp nếu không có cơ chế durable queue, ACK, retry, deduplication và recovery. Khi đó hãy cân nhắc TCP hoặc một giao thức tin cậy chuẩn.

## 12. Ví dụ: API TCP có TLS

Một API TCP có thể dùng TLS để bảo vệ kênh, sau đó áp dụng authentication và authorization ở tầng ứng dụng.

~~~text
Client
  |
  | TCP connect
  v
Server TCP listener
  |
  | TLS handshake + certificate validation
  v
Authenticated secure channel
  |
  | Application frame + access token
  v
Authentication / authorization
  |
  | Bounded parser + request deadline
  v
Business handler
  |
  | Rate limit + idempotency
  v
Database / downstream
~~~

TLS handshake thành công chỉ cho biết kênh đã được thiết lập và các kiểm tra chứng thư theo cấu hình đã qua. Nó không có nghĩa mọi request bên trong đều hợp lệ hoặc được phép. Server vẫn phải validate input, kiểm tra quyền, giới hạn request và bảo vệ database.

## 13. Giám sát và phát hiện dấu hiệu bất thường

Không chỉ theo dõi số packet. Cần đo trạng thái ở tầng mạng, vận chuyển và ứng dụng.

| Chỉ số | TCP | UDP |
|---|---|---|
| Packet/byte rate | SYN, established traffic, retransmission | Datagram rate và byte rate |
| State | Backlog, connection count, state distribution | Session table, cookie/challenge state |
| Loss/recovery | Retransmission, duplicate ACK, RTO | Sequence gap, app retry, timeout |
| Resource | Socket, file descriptor, send/receive buffer | Receive queue, session cache, worker queue |
| Latency | Connect time, RTT, request p95/p99 | Request RTT, jitter, deadline miss |
| Abuse signals | SYN rate, reset rate, connection churn | Spoof-like patterns, amplification ratio, malformed datagrams |
| Application | Auth failures, authorization failures, request cost | Auth failures, replay drops, rate-limit drops |

Cần tránh đưa mọi IP nguồn vào label metrics không giới hạn vì có thể tạo cardinality rất lớn. Dùng aggregation, sampling hoặc log có kiểm soát; không ghi secret hoặc payload nhạy cảm.

### Công cụ chẩn đoán

- **Wireshark:** xem TCP handshake, RST, retransmission, UDP datagram, ICMP và fragmentation.
- **tcpdump:** capture có filter để đối chiếu packet ở các điểm.
- **ss:** quan sát socket và trạng thái TCP trên Linux.
- **ethtool:** xem thống kê và offload NIC khi cần điều tra packet.
- **Firewall/load balancer logs:** xem policy drop, connection rate và upstream health.
- **Application metrics:** xem auth failures, quota, request latency và queue depth.

Packet capture có thể chứa credential hoặc dữ liệu cá nhân nếu traffic chưa mã hóa. Bảo vệ file capture như dữ liệu nhạy cảm, giới hạn quyền truy cập và thời gian lưu.

## 14. Quy trình lập threat model cho một dịch vụ

Dùng checklist sau khi thiết kế hoặc review một TCP/UDP service:

1. **Vẽ luồng dữ liệu:** client, server, proxy, firewall, NAT, tunnel và downstream.
2. **Liệt kê tài sản:** dữ liệu, credential, session state, CPU, RAM, socket và băng thông.
3. **Xác định trust boundary:** Internet/LAN, unauthenticated/authenticated, service/database.
4. **Mô tả attacker:** nguồn traffic, vị trí, credential và khả năng spoof/observe.
5. **Liệt kê abuse case:** flood, spoofing, replay, injection, parser abuse, resource exhaustion.
6. **Xác định impact:** confidentiality, integrity, availability và hậu quả nghiệp vụ.
7. **Chọn controls:** TLS/DTLS/QUIC, authentication, authorization, rate limit, timeout và bounded resource.
8. **Xác định telemetry:** log, metric, alert và packet capture cần thiết.
9. **Kiểm thử failure mode:** mất gói, reorder, duplicate, malformed input, overload và restart.
10. **Review lại:** kiểm tra cấu hình, dependency, credential rotation và phản ứng sự cố.

### Ma trận đánh giá rủi ro

Có thể chấm từng rủi ro theo khả năng xảy ra và mức ảnh hưởng:

| Khả năng | Ảnh hưởng | Ưu tiên xử lý |
|---|---|---|
| Thấp | Thấp | Theo dõi |
| Thấp | Cao | Xem xét biện pháp phòng ngừa |
| Cao | Thấp | Giảm khả năng xảy ra và giám sát |
| Cao | Cao | Ưu tiên xử lý và kiểm thử |

Đây là cách phân loại đơn giản. Hệ thống quan trọng có thể cần thang đo chi tiết hơn, phân tích blast radius và yêu cầu phục hồi.

## 15. Tình huống thực tế

### Tình huống A: TCP listener nhận nhiều kết nối mới

Dấu hiệu: số SYN và kết nối chờ tăng nhanh, backlog thường xuyên đầy, client hợp lệ khó kết nối.

Hướng điều tra:

- Xem SYN rate và trạng thái kết nối.
- Kiểm tra SYN cookies/backlog và bộ đếm firewall.
- So sánh traffic ở edge với traffic đến host.
- Xác định tải là traffic hợp lệ, cấu hình sai hay flood.
- Bật DDoS protection/rate policy phù hợp và kiểm tra capacity.

Không chỉ tăng backlog vô hạn; điều đó có thể làm tăng tài nguyên bị giữ và không giải quyết được flood upstream.

### Tình huống B: TCP connection mở được nhưng request treo

Dấu hiệu: handshake thành công nhưng client gửi header chậm hoặc server giữ connection lâu.

Hướng điều tra:

- Kiểm tra header/frame completion timeout.
- Giới hạn buffer và số request đồng thời.
- Xem worker pool và downstream latency.
- Kiểm tra parser có chờ length quá lớn hay delimiter không xuất hiện không.
- Thêm deadline và backpressure.

### Tình huống C: UDP server gửi response lớn đến nhiều endpoint lạ

Dấu hiệu: bytes egress tăng mạnh, request đầu vào nhỏ, nhiều destination không có session hợp lệ.

Hướng điều tra:

- So sánh response/request byte ratio.
- Kiểm tra source validation và cookie challenge.
- Kiểm tra dịch vụ có phản hồi request chưa xác thực quá lớn không.
- Giới hạn response cap, amplification budget và egress rate.
- Phối hợp với network edge/provider nếu có DDoS.

### Tình huống D: UDP command bị thực hiện lặp

Dấu hiệu: cùng một lệnh xuất hiện nhiều lần sau timeout hoặc retry.

Hướng điều tra:

- Kiểm tra request ID, sequence và replay window.
- Xác thực message trước khi cập nhật state.
- Dùng idempotency key và lưu kết quả xử lý có thời hạn phù hợp.
- Phân biệt retry hợp lệ với replay từ nguồn không xác thực.
- Đảm bảo operation nhạy cảm có authorization riêng.

### Tình huống E: Dịch vụ nội bộ chỉ cho phép từ một subnet

Firewall allowlist subnet có thể giảm bề mặt truy cập, nhưng không xác thực từng service hoặc user trong subnet. Nếu một host bị chiếm quyền, attacker có thể gọi dịch vụ trong phạm vi được phép.

Bổ sung service identity, mutual TLS hoặc credential riêng, authorization theo operation và phân đoạn mạng. Network location là một lớp kiểm soát, không phải identity duy nhất.

## 16. Những nhầm lẫn thường gặp

- **“TCP có handshake nên peer đã được xác thực.”** Sai. TCP handshake đồng bộ trạng thái vận chuyển, không xác thực người dùng hoặc service identity.
- **“UDP checksum hợp lệ nghĩa packet đáng tin.”** Sai. Checksum không phải MAC và không chống giả mạo.
- **“IP allowlist thay thế authentication.”** Sai. IP có thể thay đổi, bị dùng chung hoặc bị giả mạo trong một số môi trường.
- **“TLS giải quyết mọi vấn đề của TCP.”** Sai. TLS bảo vệ kênh nhưng không ngăn mọi DoS, lỗi parser, quyền sai hoặc lạm dụng nghiệp vụ.
- **“UDP không có state nên không thể bị cạn tài nguyên.”** Sai. Ứng dụng, kernel và network edge vẫn có queue, buffer, session table và CPU.
- **“Sequence number chống replay.”** Chỉ khi sequence được xác thực và có replay window phù hợp; bản thân số thứ tự không phải bằng chứng tin cậy.
- **“Rate limit theo IP là đủ.”** Sai. NAT và traffic phân tán làm giới hạn đơn chiều dễ gây false positive hoặc bị né.
- **“Mọi packet lạ nên nhận một response lỗi.”** Sai. Response có thể bị reflection hoặc amplification; im lặng có thể an toàn hơn.
- **“Tăng timeout giúp client ổn định.”** Sai. Timeout dài vô hạn giữ tài nguyên; cần deadline và giới hạn buffer.
- **“Mạng nội bộ là vùng tin cậy.”** Sai. Lateral movement và host bị chiếm quyền vẫn có thể xảy ra trong LAN.

## 17. Tự kiểm tra

**Câu 1:** TCP three-way handshake có xác thực danh tính người dùng không?

**Trả lời:** Không. Nó thiết lập trạng thái TCP và đồng bộ sequence; xác thực danh tính cần TLS hoặc cơ chế ứng dụng phù hợp.

**Câu 2:** Vì sao UDP server cần cookie/challenge trước khi gửi response lớn?

**Trả lời:** Challenge nhỏ giúp kiểm tra khả năng nhận packet tại endpoint khai báo, giảm nguy cơ server bị lợi dụng làm reflector khi source IP bị giả mạo.

**Câu 3:** SYN cookies giải quyết hoàn toàn DDoS không?

**Trả lời:** Không. Chúng giảm trạng thái cần giữ cho một số kết nối chưa hoàn tất handshake, nhưng không loại bỏ flood băng thông, cạn CPU hoặc abuse sau khi kết nối được thiết lập.

**Câu 4:** Vì sao UDP sequence number không đủ để chống replay?

**Trả lời:** Attacker có thể giả mạo sequence nếu message không được xác thực. Cần MAC/AEAD hoặc cơ chế xác thực tương đương cùng replay window.

**Câu 5:** TLS và rate limiting giải quyết hai vấn đề gì khác nhau?

**Trả lời:** TLS bảo vệ tính bí mật, toàn vẹn và xác thực peer của kênh; rate limiting giới hạn tốc độ hoặc lượng công việc để bảo vệ tài nguyên.

**Câu 6:** Khi nào cần kiểm tra fragmentation trong threat model?

**Trả lời:** Khi dịch vụ nhận/gửi datagram lớn hoặc đi qua tunnel/đường có PMTU thấp. Fragmentation có thể làm mất datagram, tăng chi phí reassembly và gây khác biệt xử lý giữa endpoint với middlebox.

## Ghi nhớ

TCP và UDP cung cấp semantics vận chuyển, không tự tạo danh tính hay bảo vệ nội dung ứng dụng. Với TCP, chú ý SYN/state exhaustion, connection limits, stream parser, reset/injection và timeout. Với UDP, chú ý source spoofing, reflection/amplification, replay, datagram flood và resource exhaustion. Dùng TLS, DTLS, QUIC hoặc IPsec theo kiến trúc; xác thực và phân quyền ở tầng ứng dụng; giới hạn frame/datagram, buffer, queue, concurrency và thời gian xử lý. Xây threat model từ tài sản, tác nhân và trust boundary, sau đó kiểm thử bằng capture, metrics và tình huống lỗi. Không coi handshake, checksum, sequence number hay IP allowlist là biện pháp bảo mật toàn diện.

