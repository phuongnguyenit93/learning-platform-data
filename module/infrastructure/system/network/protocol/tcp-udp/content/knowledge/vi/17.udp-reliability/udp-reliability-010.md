# Ranh giới giữa tự xây giao thức và dùng giao thức đã có

UDP chỉ cung cấp việc gửi và nhận datagram. Nó không tự bảo đảm datagram sẽ đến, không loại bỏ bản trùng, không sắp xếp lại dữ liệu, không truyền lại khi mất và không cung cấp flow control hay congestion control cho ứng dụng. Khi một hệ thống cần các thuộc tính này, nhóm phát triển phải quyết định nên dùng một giao thức đã có hay tự xây thêm cơ chế ở tầng ứng dụng.

Quyết định không chỉ là chọn TCP hay UDP. Cần xác định chính xác dữ liệu nào phải đáng tin cậy, dữ liệu nào có thể hết hạn, thứ tự nào quan trọng, độ trễ tối đa là bao nhiêu, và hệ thống có đủ khả năng vận hành một giao thức riêng hay không. Tự xây giao thức có thể phù hợp khi ngữ nghĩa truyền tải đặc thù không được giao thức hiện có đáp ứng. Nhưng nó cũng tạo ra trách nhiệm lâu dài về phục hồi mất gói, điều khiển tắc nghẽn, bảo mật, tương thích và giám sát.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này giúp đặt ranh giới giữa UDP đơn giản, reliability do ứng dụng tự triển khai và các giao thức đã được thiết kế/kiểm chứng. Sau bài học, bạn có thể chuyển yêu cầu nghiệp vụ thành thuộc tính truyền tải, so sánh TCP, QUIC và UDP, nhận diện khi nào cần reliability tùy biến, và lập danh sách nghĩa vụ kỹ thuật trước khi quyết định tự xây.

## 1. Bắt đầu từ yêu cầu của dữ liệu

Không phải mọi dữ liệu đều cần cùng một kiểu độ tin cậy. Một lệnh chuyển tiền, một bản cập nhật vị trí và một khung hình video có hậu quả rất khác nhau nếu datagram bị mất hoặc đến trễ.

Hãy mô tả từng loại dữ liệu bằng các câu hỏi:

- **Mất dữ liệu có chấp nhận được không?** Nếu mất một mẫu đo, ứng dụng có thể bỏ qua và dùng mẫu mới không?
- **Thứ tự có quan trọng không?** Dữ liệu mới có vô hiệu hóa dữ liệu cũ không, hay mọi bản ghi đều phải được xử lý theo thứ tự?
- **Dữ liệu có thời hạn không?** Một thông điệp đến sau deadline còn giá trị không?
- **Có cần xác nhận không?** Chỉ cần biết peer đã nhận packet, hay cần biết ứng dụng đã xử lý và lưu kết quả?
- **Có cần gửi lại không?** Gửi lại có thể cải thiện độ tin cậy nhưng cũng tăng độ trễ và tải mạng.
- **Tải có thể tăng đột biến không?** Hệ thống cần giới hạn tốc độ, hàng đợi và lượng dữ liệu đang chờ như thế nào?
- **Có nhiều người nhận không?** Multicast hoặc broadcast có thể khiến ACK riêng từ mọi người nhận gây bùng nổ phản hồi.
- **Có yêu cầu bảo mật không?** Cần xác thực peer, mã hóa, chống giả mạo và chống replay ở mức nào?

Một bảng yêu cầu ngắn thường giúp tránh tranh luận chung chung về việc “UDP nhanh hơn” hay “TCP đáng tin cậy hơn”:

| Loại dữ liệu | Mất một đơn vị | Thứ tự | Deadline | Hướng thiết kế thường phù hợp |
|---|---|---|---|---|
| Lệnh cập nhật tài khoản | Không chấp nhận | Theo nghiệp vụ | Có thể chờ xác nhận | Giao thức đáng tin cậy, xác nhận nghiệp vụ và idempotency |
| Telemetry định kỳ | Có thể bỏ một mẫu | Mẫu mới có thể thay mẫu cũ | Ngắn | UDP hoặc giao thức datagram có giới hạn tốc độ |
| Tệp cấu hình | Không chấp nhận | Phải đúng thứ tự hoặc có offset | Thường không quá gấp | TCP, QUIC stream hoặc giao thức truyền tệp hiện có |
| Âm thanh thời gian thực | Có thể mất một số frame | Thứ tự và timestamp quan trọng | Rất ngắn | RTP/UDP với jitter buffer, concealment và kiểm soát tải |
| Trạng thái điều khiển mới nhất | Bản cũ hết hạn nhanh | Chỉ trạng thái mới nhất quan trọng | Rất ngắn | Datagram có sequence/version và chính sách bỏ dữ liệu cũ |

Không nên chọn giao thức chỉ theo tên dữ liệu. Một hệ thống telemetry có thể cần gửi sự kiện kiểm toán không được mất, trong khi các mẫu cảm biến định kỳ có thể bỏ qua. Hãy phân loại theo từng loại thông điệp.

## 2. UDP cung cấp gì và để lại việc gì cho ứng dụng?

UDP cung cấp datagram có ranh giới thông điệp, port để phân kênh đến socket và checksum theo quy tắc UDP/IP. Mỗi lần gửi là một datagram độc lập. UDP không thiết lập kết nối có trạng thái như TCP và không có cơ chế truyền tải tin cậy tích hợp.

Ứng dụng dùng UDP trực tiếp cần chấp nhận hoặc tự xử lý các tình huống:

- Datagram bị mất mà không có thông báo trực tiếp từ UDP.
- Datagram đến sai thứ tự.
- Datagram bị lặp.
- Datagram quá lớn hoặc bị cắt ở buffer nhận.
- Socket receive queue đầy và kernel loại bỏ datagram.
- Peer không còn hoạt động nhưng ứng dụng chưa phát hiện.
- Mạng bị tắc nghẽn khi ứng dụng gửi quá nhanh.

UDP không có handshake không đồng nghĩa rằng ứng dụng không cần thiết lập phiên. Nếu ứng dụng cần thương lượng phiên bản, xác thực, trao đổi khóa, cấp phát session ID hoặc đồng bộ trạng thái, nó vẫn phải thiết kế những bước đó hoặc dùng một giao thức đã cung cấp.

Một nguyên tắc quan trọng: **không tự thêm reliability chỉ vì UDP không có ACK**. Trước hết hãy hỏi liệu nghiệp vụ có thật sự cần truyền lại mọi datagram hay không. Với dữ liệu thời gian thực, một bản tin đến sau deadline đôi khi gây hại hơn việc bỏ bản tin đó.

## 3. Những giao thức có sẵn giải quyết những bài toán nào?

### TCP

TCP cung cấp luồng byte đáng tin cậy và có thứ tự. Nó xử lý sequence number, ACK, retransmission, flow control và congestion control. Ứng dụng vẫn phải tự định nghĩa framing để xác định ranh giới thông điệp, và phải xử lý lỗi kết nối hoặc kết quả nghiệp vụ không rõ ràng khi kết nối đứt.

TCP phù hợp khi mọi byte cần được giao theo thứ tự và việc chờ retransmission có thể chấp nhận được. Một nhược điểm là head-of-line blocking trong cùng byte stream: mất một đoạn byte có thể chặn việc giao các byte phía sau.

### QUIC

QUIC chạy trên UDP nhưng tự cung cấp bảo mật, reliability và congestion control cho các stream. Nhiều stream có thứ tự độc lập, giúp giảm việc một khoảng mất trong stream này chặn dữ liệu của stream khác. QUIC cũng có cơ chế DATAGRAM cho dữ liệu không cần reliability theo stream, nếu ứng dụng và thư viện hỗ trợ.

QUIC phù hợp khi cần nhiều luồng logic, bảo mật hiện đại và kiểm soát truyền tải mà TCP không đáp ứng tốt về kiến trúc. Tuy nhiên, ứng dụng vẫn phải chọn giữa stream đáng tin cậy và datagram không tin cậy, xử lý deadline và thiết kế semantics nghiệp vụ.

### RTP và các giao thức thời gian thực

RTP thường được dùng để vận chuyển media thời gian thực, thường trên UDP. RTP cung cấp sequence number và timestamp để ứng dụng nhận biết mất gói, sắp xếp và đồng bộ media. RTP không tự bảo đảm truyền lại mọi packet; ứng dụng có thể dùng jitter buffer, packet loss concealment, FEC hoặc cơ chế phản hồi phù hợp với deadline.

### DTLS

DTLS cung cấp bảo mật cho datagram, bao gồm xác thực và mã hóa theo cấu hình phiên bản. DTLS không biến UDP thành luồng truyền tin cậy có thứ tự như TCP. Datagram vẫn có thể mất hoặc đến sai thứ tự; ứng dụng vẫn cần quyết định reliability.

| Công nghệ | Reliability/ordering | Bảo mật | Khi nào cân nhắc |
|---|---|---|---|
| UDP thuần | Không có bảo đảm giao nhận/thứ tự | Không tự mã hóa | Mất gói chấp nhận được hoặc ứng dụng đã có cơ chế riêng |
| TCP | Byte stream tin cậy, có thứ tự | Cần TLS hoặc cơ chế khác | Truyền dữ liệu đầy đủ theo thứ tự |
| QUIC stream | Stream tin cậy, có thứ tự riêng | Bảo mật tích hợp trong QUIC | Nhiều stream độc lập, cần reliability và bảo mật |
| QUIC DATAGRAM | Datagram không tin cậy theo ngữ nghĩa datagram | Bảo mật theo QUIC connection | Dữ liệu có deadline, không cần retransmit như stream |
| RTP/UDP | Có sequence/timestamp; reliability tùy ứng dụng | Có thể dùng SRTP | Audio/video thời gian thực |
| DTLS/UDP | Bảo mật datagram; không thêm reliability kiểu TCP | Có | Cần bảo mật nhưng giữ semantics datagram |

Đừng nhầm một giao thức bảo mật với một giao thức reliability. DTLS giải quyết bảo mật datagram; nó không cung cấp retransmission và thứ tự byte như TCP.

## 4. Khi nào nên dùng giao thức đã có?

Ưu tiên giao thức đã có khi:

- Yêu cầu là truyền đầy đủ dữ liệu theo thứ tự và TCP đáp ứng được.
- Ứng dụng cần nhiều stream độc lập và QUIC đáp ứng được.
- Bài toán thuộc một miền đã có giao thức phổ biến, như media thời gian thực hoặc đồng bộ thời gian.
- Nhóm chưa có kinh nghiệm thiết kế congestion control, bảo mật và vận hành giao thức.
- Cần tương tác với thiết bị, thư viện hoặc đối tác bên ngoài.
- Hệ thống cần triển khai nhanh, có thể quan sát và debug bằng công cụ phổ biến.

Giao thức đã có thường đem lại lợi ích ngoài phần mã nguồn: tài liệu, thư viện, khả năng tương tác, công cụ chẩn đoán, kinh nghiệm vận hành và các bài học bảo mật từ cộng đồng.

Tuy nhiên, “đã có” không tự động đồng nghĩa “phù hợp”. Hãy kiểm tra semantics, giới hạn kích thước, hỗ trợ trên nền tảng mục tiêu, proxy/firewall, khả năng triển khai, yêu cầu latency và chi phí vận hành.

## 5. Khi nào có lý do để tự xây reliability trên UDP?

Tự xây chỉ nên được cân nhắc khi yêu cầu cụ thể không thể đáp ứng hợp lý bằng giao thức có sẵn hoặc thư viện đã được kiểm chứng. Một số trường hợp có thể có lý do:

- **Partial reliability:** chỉ cần truyền lại một số loại thông điệp; dữ liệu hết hạn thì bỏ.
- **Latest-value semantics:** chỉ trạng thái mới nhất có giá trị, các bản cũ có thể loại bỏ.
- **Deadline-aware recovery:** retransmission chỉ hữu ích nếu còn kịp deadline.
- **Selective repair:** chỉ sửa một phần dữ liệu quan trọng thay vì truyền lại toàn bộ.
- **FEC:** thêm dữ liệu dư để phục hồi một số mất mát mà không cần chờ retransmission.
- **Multicast hoặc fan-out đặc thù:** một nguồn gửi đến nhiều người nhận và ACK riêng lẻ từ mọi peer không khả thi.
- **Tích hợp với thiết bị hoặc giao thức chuyên dụng:** thiết bị yêu cầu một wire format riêng mà stack hiện có không hỗ trợ.

Đây là các lý do về semantics và kiến trúc, không phải lý do đơn thuần như “UDP ít header hơn” hoặc “muốn nhanh hơn”. Một giao thức tùy biến có thể tạo thêm handshake, ACK, retransmission và bảo mật, khiến tổng độ trễ và độ phức tạp cao hơn giải pháp có sẵn.

## 6. Chi phí thực sự của reliability tự xây

Khi thêm reliability lên UDP, nhóm phải tự thiết kế và kiểm thử ít nhất các thành phần sau:

| Thành phần | Câu hỏi thiết kế |
|---|---|
| Message ID / sequence | Làm sao nhận diện thông điệp, phát hiện trùng và wraparound? |
| ACK semantics | ACK xác nhận đã nhận packet, đã nhận dữ liệu hay đã xử lý nghiệp vụ? |
| Retransmission | Khi nào gửi lại, gửi lại phần nào và dừng khi nào? |
| RTT/RTO | Ước lượng độ trễ và đặt timeout thế nào để tránh retransmit quá sớm hoặc quá muộn? |
| Reordering | Giữ dữ liệu ngoài thứ tự bao lâu và khi nào bỏ khoảng trống? |
| Duplicate suppression | Lưu lịch sử ID trong bao lâu và xử lý bản tin lặp ra sao? |
| Flow control | Làm sao tránh làm đầy bộ đệm của peer? |
| Congestion control | Làm sao giảm tải khi mạng tắc nghẽn và chia sẻ công bằng với traffic khác? |
| Fragmentation/reassembly | Giới hạn kích thước, số mảnh, bộ nhớ và timeout tái lắp thế nào? |
| Session lifecycle | Phát hiện peer mất, tái kết nối và hết hạn trạng thái thế nào? |
| Security | Xác thực peer, mã hóa, chống replay và chống giả mạo ra sao? |
| Versioning | Hai phiên bản phần mềm thương lượng tính năng và tương thích thế nào? |
| Observability | Làm sao đo loss, retry, RTT, queue depth và lỗi giao thức? |

Một implementation có ACK và retransmission nhưng không có congestion control có thể làm mạng tệ hơn khi đã có mất gói do tắc nghẽn. Một implementation có retransmission nhưng không giới hạn hàng đợi có thể giữ vô hạn dữ liệu chưa được xác nhận. Một implementation có sequence number nhưng không chống replay có thể xử lý lại thông điệp cũ.

Vì vậy, reliability không phải một cờ bật/tắt. Nó là một tập hợp các quy tắc cần nhất quán từ wire format đến vòng đời ứng dụng.

## 7. ACK phải nói rõ nó xác nhận điều gì

ACK là phần dễ bị hiểu sai khi tự thiết kế protocol. Có ít nhất ba mức xác nhận:

1. **Packet/datagram received:** datagram đã đến stack hoặc ứng dụng nhận.
2. **Message accepted:** ứng dụng đã parse và chấp nhận thông điệp.
3. **Operation committed:** nghiệp vụ đã hoàn tất và trạng thái đã được lưu bền vững.

Ba mức này không tương đương. Nếu server gửi ACK ngay khi nhận datagram nhưng process crash trước khi lưu dữ liệu, client có thể tin nhầm rằng thao tác đã hoàn tất.

Ví dụ một lệnh tạo đơn hàng:

~~~text
Client                     Server
  |                          |
  | CREATE order_id=abc      |
  |------------------------->|
  |                          | nhận datagram
  | ACK received             |
  |<-------------------------|
  |                          | ghi DB thất bại
  |                          |
~~~

Client nhận ACK nhưng đơn hàng chưa được tạo. Nếu yêu cầu là xác nhận nghiệp vụ, server phải trả kết quả sau khi commit hoặc cung cấp API truy vấn trạng thái.

Ngay cả khi server đã commit nhưng ACK bị mất, client có thể retransmit yêu cầu. Vì vậy, lệnh không idempotent cần request ID hoặc idempotency key để server nhận ra bản gửi lại và không thực hiện nghiệp vụ hai lần.

## 8. Retransmission cần deadline, backoff và giới hạn

Nếu tự xây retransmission, không nên gửi lại ngay lập tức và vô hạn. Một chiến lược cơ bản cần:

- Đặt timeout ban đầu dựa trên RTT đo được hoặc cấu hình phù hợp.
- Dùng backoff khi liên tiếp không nhận ACK, thường tăng thời gian chờ theo cấp số nhân có giới hạn.
- Thêm jitter để nhiều client không đồng bộ retransmit cùng lúc.
- Giới hạn số lần thử hoặc thời gian tồn tại của thông điệp.
- Bỏ thông điệp nếu deadline đã qua và dữ liệu không còn hữu ích.
- Dùng ACK/SACK hoặc bitmap để xác định phần nào đã nhận, tránh gửi lại toàn bộ không cần thiết.

Ví dụ minh họa:

~~~text
Gửi message 42
  |
  +-- chờ 100 ms -> chưa ACK
  |
  +-- retransmit, chờ 200 ms -> chưa ACK
  |
  +-- retransmit, chờ 400 ms -> chưa ACK
  |
  +-- hết deadline -> đánh dấu thất bại, báo ứng dụng
~~~

Các con số trên chỉ minh họa cách backoff, không phải giá trị chuẩn cho mọi mạng. RTO thực tế cần ước lượng RTT và biến thiên RTT; timeout cố định quá thấp có thể tạo retransmission giả khi packet chỉ bị trễ.

Với dữ liệu thời gian thực, gửi lại một packet sau deadline có thể chiếm băng thông và làm chậm dữ liệu mới. Ứng dụng nên phân loại thông điệp nào cần repair và thông điệp nào nên bỏ.

## 9. Flow control và congestion control không được bỏ qua

UDP thuần không có cửa sổ nhận hay congestion window như TCP. Nếu ứng dụng tự xây reliability, nó phải có chính sách giới hạn dữ liệu đang chờ và tốc độ gửi.

**Flow control** bảo vệ peer nhận: giới hạn số thông điệp hoặc byte đang chờ xử lý, quảng bá credit hoặc window, và áp dụng backpressure khi peer không đọc kịp.

**Congestion control** bảo vệ mạng: giảm tốc độ khi phát hiện tắc nghẽn, tránh burst không kiểm soát, chia sẻ công bằng với traffic khác và không retransmit vô hạn khi mạng đang mất gói.

Các yêu cầu tối thiểu:

- Có giới hạn byte/packet đang bay.
- Có giới hạn hàng đợi gửi và nhận.
- Có pacing hoặc cơ chế tránh burst lớn.
- Có phản ứng rõ ràng với loss/ECN/RTT tăng.
- Có retry budget và backoff.
- Có kiểm thử khi nhiều client cùng hoạt động.

Không nên tự thiết kế một thuật toán congestion control trong dự án thông thường nếu có thể dùng TCP, QUIC hoặc thư viện giao thức đã được kiểm chứng. Gửi UDP tốc độ cao mà không có cơ chế congestion control phù hợp có thể gây hại cho các luồng khác trên cùng đường mạng.

## 10. Bảo mật và khả năng tương tác là một phần của giao thức

Một protocol UDP tùy biến cần xem xét:

- **Authentication:** làm sao biết datagram đến từ peer hợp lệ?
- **Integrity:** làm sao phát hiện payload bị sửa?
- **Confidentiality:** dữ liệu có cần mã hóa không?
- **Replay protection:** packet cũ bị phát lại có thể gây tác động gì?
- **Amplification:** request nhỏ có thể khiến server gửi response lớn cho địa chỉ giả mạo không?
- **Resource limits:** attacker có thể tạo nhiều session ID, fragment hoặc request chưa hoàn tất để làm cạn bộ nhớ không?
- **Key lifecycle:** khóa được thiết lập, thay đổi và thu hồi thế nào?

Checksum UDP chỉ phát hiện một số lỗi truyền bit; nó không xác thực người gửi và không chống giả mạo. Nếu cần bảo mật datagram, hãy xem xét DTLS hoặc QUIC thay vì tự thiết kế mã hóa và xác thực.

Wire format cũng cần version, length, loại thông điệp, giới hạn trường và quy tắc bỏ qua extension chưa biết. Không có versioning, một bản cập nhật client có thể gửi thông điệp mà server cũ diễn giải sai.

## 11. Ví dụ quyết định: telemetry cảm biến

Một hệ thống nhận mẫu nhiệt độ từ hàng nghìn cảm biến mỗi giây. Mỗi mẫu chứa sensor ID, sequence number, timestamp và giá trị đo. Mẫu mới đến sau có thể thay thế mẫu cũ; dữ liệu trễ hơn 2 giây không còn hữu ích.

Một thiết kế UDP đơn giản có thể hợp lý nếu:

- Mất một số mẫu không gây hậu quả nghiêm trọng.
- Mỗi datagram tự mô tả và có sequence number/timestamp.
- Server loại bỏ bản trùng và mẫu cũ.
- Server giới hạn tốc độ gửi và hàng đợi.
- Hệ thống có cơ chế thống kê loss và cảnh báo khi tỷ lệ mất vượt ngưỡng.

Không cần retransmit mọi mẫu đã mất vì mẫu mới đã thay thế mẫu cũ. Nhưng nếu có thông điệp cấu hình cảm biến hoặc lệnh điều khiển, chúng có thể cần reliability và xác nhận nghiệp vụ riêng.

Một hệ thống như vậy có thể dùng hai đường truyền: UDP cho mẫu định kỳ, và một giao thức tin cậy đã có cho cấu hình/lệnh. Không cần ép mọi loại dữ liệu vào cùng một semantics.

## 12. Ví dụ quyết định: truyền tệp cấu hình

Một thiết bị nhận file cấu hình 2 MB và chỉ được áp dụng khi nhận đủ, đúng thứ tự, đã kiểm tra tính toàn vẹn.

Tự xây reliability trên UDP sẽ cần:

- Chia file thành chunk và đánh số offset.
- ACK hoặc bitmap xác nhận chunk đã nhận.
- Retransmit chunk thiếu.
- Giới hạn số chunk đang bay và tốc độ gửi.
- Kiểm tra hash toàn file.
- Xử lý resume, timeout, version và xác thực.
- Chống ghi file trùng hoặc áp dụng một phiên bản cũ.

TCP hoặc QUIC stream đã cung cấp reliable ordered delivery, giúp giảm đáng kể phần giao thức phải tự xây. Ứng dụng vẫn cần framing, kiểm tra hash, xác thực file, commit an toàn và xử lý trường hợp kết nối đứt giữa chừng.

Nếu không có yêu cầu đặc biệt khiến UDP có lợi thế rõ ràng, dùng TCP/QUIC thường đơn giản và dễ vận hành hơn.

## 13. Quy trình ra quyết định thực tế

Hãy dùng quy trình sau trước khi phê duyệt một giao thức truyền tải mới:

1. **Liệt kê loại thông điệp:** tách dữ liệu thời gian thực, dữ liệu có thể bỏ, lệnh nghiệp vụ và dữ liệu lưu trữ.
2. **Ghi rõ semantics:** xác định yêu cầu về mất gói, thứ tự, duplicate, deadline và xác nhận nghiệp vụ.
3. **Thử giao thức hiện có:** kiểm tra TCP, QUIC stream/datagram, RTP, DTLS hoặc giao thức miền ứng dụng phù hợp.
4. **Đo trên môi trường đại diện:** đo RTT, loss, throughput, tail latency, CPU, memory và hành vi khi mạng đổi trạng thái.
5. **Chỉ rõ khoảng trống:** ghi lại yêu cầu cụ thể mà giao thức hiện có không đáp ứng.
6. **Tính chi phí tự xây:** ước lượng implementation, kiểm thử, bảo mật, tương thích, tài liệu và vận hành dài hạn.
7. **Định nghĩa failure behavior:** quy định timeout, retry budget, queue limit, backpressure và hành vi khi peer khởi động lại.
8. **Kiểm thử bất lợi:** mô phỏng loss, duplication, reordering, delay, burst, MTU thấp và peer crash.
9. **Đặt tiêu chí dừng:** nếu custom protocol không đạt latency, loss hoặc chi phí vận hành đã đặt, quay lại phương án có sẵn.

Một quyết định tốt phải giải thích được cả lợi ích lẫn trách nhiệm mới phát sinh. “UDP nhanh hơn” không phải bằng chứng; hãy so sánh toàn bộ hệ thống gồm handshake, retry, ACK, congestion control, mã hóa và xử lý lỗi.

## 14. Ma trận lựa chọn nhanh

| Yêu cầu chính | Lựa chọn nên đánh giá trước | Lý do |
|---|---|---|
| Mọi byte phải đến đúng thứ tự | TCP | Reliability và ordering đã có |
| Nhiều luồng tin cậy độc lập | QUIC streams | Giảm HOL giữa các stream |
| Media thời gian thực, packet cũ hết hạn | RTP/UDP hoặc giải pháp media hiện có | Timestamp, sequence và xử lý deadline |
| Datagram cần bảo mật nhưng không cần reliability kiểu TCP | DTLS/UDP hoặc QUIC DATAGRAM | Bảo mật mà vẫn giữ semantics datagram |
| Trạng thái mới nhất quan trọng hơn trạng thái cũ | UDP với sequence/timestamp hoặc giao thức phù hợp | Có thể bỏ dữ liệu cũ thay vì retransmit |
| Multicast đến nhiều người nhận | UDP/multicast cùng giao thức điều khiển phù hợp | Tránh ACK riêng lẻ từ mọi receiver |
| Giao thức thiết bị chuyên dụng có semantics riêng | Đánh giá protocol hiện có trước; custom chỉ khi cần | Có thể cần wire format hoặc partial reliability đặc thù |

Ma trận này là điểm bắt đầu, không thay thế việc đo và kiểm tra yêu cầu bảo mật, triển khai, tương thích mạng và vận hành.

## 15. Những nhầm lẫn thường gặp

- **UDP không có reliability tích hợp, nhưng ứng dụng không phải lúc nào cũng cần tự xây reliability.** Có thể chấp nhận mất hoặc dùng giao thức đã có.
- **TCP đáng tin cậy ở tầng byte, không xác nhận nghiệp vụ đã commit.** Ứng dụng vẫn cần response và idempotency phù hợp.
- **QUIC không phải UDP thuần.** QUIC bổ sung stream, reliability, congestion control và bảo mật trên UDP.
- **DTLS cung cấp bảo mật datagram, không cung cấp thứ tự và retransmission như TCP.**
- **ACK không đồng nghĩa đã xử lý.** Cần định nghĩa ACK xác nhận nhận, chấp nhận hay commit.
- **Retransmission không phải lúc nào cũng hữu ích.** Dữ liệu đã hết hạn có thể nên bỏ.
- **Reliability tùy biến vẫn phải có congestion control.** Không thể gửi lại vô hạn khi mạng đang tắc nghẽn.
- **Checksum UDP không phải authentication.** Nó không ngăn giả mạo source hoặc replay.
- **Custom protocol có chi phí vận hành lâu dài.** Cần versioning, logging, metrics, compatibility và kiểm thử mạng bất lợi.

## Tự kiểm tra

1. Một ứng dụng gửi mẫu telemetry mỗi 100 ms; mẫu mới thay thế mẫu cũ và mẫu trễ hơn 1 giây không còn giá trị. Có nhất thiết retransmit mọi datagram bị mất không? Vì sao?
2. Một file cấu hình phải được nhận đủ và đúng thứ tự. Vì sao TCP hoặc QUIC stream thường là lựa chọn đầu tiên để đánh giá?
3. Server gửi ACK ngay khi nhận datagram tạo đơn hàng, nhưng chưa commit database. ACK đó chứng minh điều gì và không chứng minh điều gì?
4. Vì sao tự thêm ACK và retransmission lên UDP mà không có congestion control là thiết kế nguy hiểm?
5. DTLS giải quyết vấn đề gì và không tự giải quyết vấn đề gì?
6. Nêu ít nhất ba lý do có thể biện minh cho một reliability protocol tùy biến trên UDP.

**Gợi ý trả lời:** (1) Không; mẫu cũ đã hết hạn và được thay bởi mẫu mới, nên retransmit có thể tăng tải mà không tăng giá trị. (2) TCP và QUIC stream đã cung cấp reliable ordered delivery, giảm lượng cơ chế phải tự triển khai; ứng dụng vẫn cần xác thực, framing và kiểm tra tính toàn vẹn. (3) ACK chỉ chứng minh mức nhận đã được xác nhận theo semantics của protocol; nó không chứng minh thao tác nghiệp vụ đã commit. (4) Retransmission làm tăng traffic đúng lúc mạng có thể đang tắc nghẽn, gây thêm mất gói và ảnh hưởng các luồng khác. (5) DTLS cung cấp bảo mật cho datagram; nó không biến UDP thành byte stream tin cậy có thứ tự. (6) Ví dụ: partial reliability theo deadline, latest-value semantics, selective repair/FEC, multicast đặc thù hoặc tích hợp thiết bị với wire protocol chuyên dụng.
