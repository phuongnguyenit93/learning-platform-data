# Truyền tệp, truy vấn dữ liệu và giao dịch nghiệp vụ

Chọn TCP hay UDP phụ thuộc vào điều ứng dụng cần bảo đảm. Truyền tệp thường cần nhận đủ dữ liệu theo đúng thứ tự; truy vấn dữ liệu cần ghép đúng yêu cầu với phản hồi; giao dịch nghiệp vụ còn cần biết thao tác đã được xử lý và commit hay chưa. TCP cung cấp luồng byte tin cậy, có thứ tự trong phạm vi một kết nối. UDP gửi datagram độc lập với overhead transport nhỏ hơn, nhưng không tự xác nhận, sắp xếp hoặc truyền lại datagram.

Không có quy tắc rằng TCP luôn chậm hoặc UDP luôn nhanh. TCP thường phù hợp khi ứng dụng cần luồng byte tin cậy và muốn dựa vào cơ chế retransmission, flow control và congestion control có sẵn. UDP phù hợp khi ranh giới datagram, khả năng chấp nhận mất dữ liệu hoặc yêu cầu độ trễ đặc thù quan trọng hơn, hoặc khi một giao thức tầng trên như QUIC tự triển khai các bảo đảm cần thiết.

Bài học này áp dụng các khác biệt đó vào ba nhóm công việc: truyền tệp, truy vấn dữ liệu và giao dịch nghiệp vụ. Trọng tâm là chọn giao thức dựa trên yêu cầu về tính đầy đủ, thứ tự, độ trễ, khả năng retry và mức xác nhận mà ứng dụng cần.

## 1. Bắt đầu từ yêu cầu của ứng dụng

Trước khi chọn transport protocol, hãy trả lời những câu hỏi sau:

- Dữ liệu có bắt buộc đến đầy đủ không?
- Các phần dữ liệu có cần được giao đúng thứ tự không?
- Một thông điệp cũ đến muộn còn hữu ích không?
- Có thể chấp nhận mất một số bản cập nhật hoặc mẫu dữ liệu không?
- Ứng dụng có cần biết peer đã nhận, đã xử lý hay đã commit dữ liệu không?
- Có thể xây dựng sequence number, ACK, retry và chống trùng ở tầng ứng dụng không?
- Hai đầu có cần kiểm soát tốc độ theo khả năng nhận và tình trạng mạng không?
- Kích thước thông điệp có phù hợp với MTU/PMTU hay cần phân đoạn?

Những câu hỏi này quan trọng hơn việc chỉ so sánh kích thước header. UDP header cơ bản chỉ dài 8 byte, còn TCP header cơ bản dài 20 byte, nhưng chênh lệch header không quyết định toàn bộ độ trễ. Handshake, RTT, retransmission, cách ứng dụng đóng gói dữ liệu, buffering, congestion control và cách triển khai mới quyết định hiệu năng đầu-cuối.

## 2. TCP và UDP cung cấp những bảo đảm nào?

| Thuộc tính | TCP | UDP |
|---|---|---|
| Mô hình | Kết nối, luồng byte | Không kết nối, datagram |
| Ranh giới thông điệp | Không giữ ranh giới lần gửi; ứng dụng phải framing | Mỗi datagram giữ ranh giới riêng |
| Thứ tự | Giao byte cho ứng dụng theo thứ tự | Datagram có thể mất, trùng hoặc đến sai thứ tự |
| Độ tin cậy vận chuyển | ACK và retransmission trong kết nối | Không có ACK/retransmission tích hợp |
| Flow control | Receive window bảo vệ bên nhận | Ứng dụng hoặc giao thức phía trên tự xử lý |
| Congestion control | TCP stack điều chỉnh tốc độ gửi | UDP không có thuật toán tích hợp; ứng dụng/giao thức phía trên phải xử lý phù hợp |
| Chi phí bắt đầu | Thường cần handshake TCP trước khi trao đổi dữ liệu ứng dụng | Có thể gửi datagram ngay, nhưng ứng dụng có thể cần cơ chế thiết lập riêng |
| Phù hợp điển hình | Truyền tệp, database protocol, API và giao dịch cần luồng tin cậy | DNS query, DHCP, NTP, telemetry, thoại/video thời gian thực |
| Bảo mật | Thường kết hợp TLS | Có thể dùng DTLS hoặc giao thức bảo mật phía trên; QUIC tích hợp TLS 1.3 |

TCP bảo đảm dữ liệu được cung cấp cho ứng dụng theo thứ tự trong kết nối nếu kết nối hoàn tất thành công. Điều này không có nghĩa TCP bảo đảm một file đã được lưu bền vững hoặc một giao dịch đã commit. Những kết quả đó thuộc tầng ứng dụng và hệ thống lưu trữ.

UDP không ngăn ứng dụng xây dựng độ tin cậy. Một giao thức trên UDP có thể bổ sung sequence number, ACK, retransmission, flow control, congestion control và mã hóa. QUIC là ví dụ rõ ràng: nó chạy trên UDP nhưng cung cấp stream tin cậy và các cơ chế điều khiển ở tầng QUIC.

## 3. Chọn giao thức cho truyền tệp

Truyền tệp thường cần mọi byte đến đủ và đúng thứ tự. Thiếu một đoạn nhỏ cũng có thể khiến file không mở được hoặc nội dung bị sai. Vì vậy, TCP là lựa chọn phổ biến cho truyền tệp.

### Vì sao TCP phù hợp?

TCP cung cấp các đặc tính hữu ích cho truyền tệp:

- **Luồng byte có thứ tự:** ứng dụng đọc dữ liệu theo thứ tự gửi.
- **ACK và retransmission:** TCP truyền lại segment chưa được xác nhận trong khi kết nối còn có thể phục hồi.
- **Flow control:** receiver quảng bá khả năng tiếp nhận để sender không làm tràn bộ đệm.
- **Congestion control:** sender điều chỉnh lượng dữ liệu đưa vào mạng.
- **Checksum transport:** TCP checksum giúp phát hiện lỗi trong segment và pseudo-header, dù không phải cơ chế xác thực mật mã.

Các giao thức truyền tệp quen thuộc thường chạy trên TCP, ví dụ HTTPS download/upload, SFTP và nhiều giao thức đồng bộ dữ liệu. Ứng dụng có thể dùng một kết nối TCP lâu dài hoặc tạo kết nối mới tùy giao thức.

### TCP không tự bảo đảm file đã hoàn chỉnh trên đĩa

Nếu kết nối bị đứt giữa chừng, TCP có thể báo lỗi cho ứng dụng. Ứng dụng phải xác định file đã nhận bao nhiêu byte, có thể tiếp tục từ offset nào và làm sao xác minh nội dung cuối cùng.

Một quy trình truyền tệp an toàn thường gồm:

1. Trao đổi tên/ID file, kích thước dự kiến và metadata.
2. Truyền dữ liệu theo framing hoặc luồng có độ dài đã biết.
3. Ghi dữ liệu vào file tạm hoặc vùng staging.
4. Theo dõi offset đã ghi và xử lý lỗi khi kết nối mất.
5. Xác minh kích thước và checksum/hash toàn file.
6. Chỉ đổi tên hoặc công bố file sau khi xác minh thành công.

TCP bảo vệ luồng byte trong kết nối. Hash toàn file hoặc chữ ký ở tầng ứng dụng có thể kiểm tra nội dung cuối cùng, còn cơ chế resume giúp tiếp tục sau khi kết nối mới được tạo.

### UDP có phù hợp để truyền tệp không?

UDP có thể dùng cho truyền tệp nếu ứng dụng hoặc giao thức tầng trên tự xây dựng đủ cơ chế:

- Đánh số block hoặc datagram.
- ACK hoặc selective acknowledgment.
- Phát hiện mất và trùng lặp.
- Retransmission có giới hạn.
- Điều khiển tốc độ, congestion control và pacing.
- Xác minh toàn vẹn file sau khi nhận.
- Resume hoặc truyền lại từng block sau khi reconnect.

Nếu phải tự xây dựng tất cả những cơ chế này, ứng dụng đang tạo một giao thức truyền tin cậy trên UDP. Chỉ nên chọn hướng đó khi có lý do kỹ thuật rõ ràng, chẳng hạn cần một mô hình truyền chuyên biệt, cần tích hợp với giao thức đã tồn tại hoặc cần kiểm soát retransmission theo deadline.

QUIC là một lựa chọn khác khi muốn dùng UDP làm transport bên dưới nhưng vẫn cần stream tin cậy. Ứng dụng dùng QUIC không phải tự viết lại toàn bộ cơ chế ACK, retransmission, flow control và congestion control.

| Nhu cầu truyền tệp | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Tải lên/tải xuống thông thường | TCP hoặc HTTPS trên TCP | Luồng byte tin cậy, hệ sinh thái và công cụ rộng |
| Truyền file qua HTTP/3 | QUIC trên UDP | Stream tin cậy ở QUIC, multiplexing và bảo mật tích hợp |
| Truyền file trong mạng chuyên dụng bằng UDP | UDP với giao thức tin cậy riêng | Chỉ khi ứng dụng có cơ chế block, ACK, retry và congestion control đã được thiết kế |
| Gửi file nhỏ không quan trọng, có thể mất | UDP có thể chấp nhận | Chỉ khi nghiệp vụ chấp nhận mất và không cần xác nhận đầy đủ |

## 4. Chọn giao thức cho truy vấn dữ liệu

Truy vấn dữ liệu thường có dạng request/response: client gửi điều kiện truy vấn, server xử lý và trả kết quả. TCP phù hợp với nhiều giao thức cơ sở dữ liệu và API vì phản hồi có thể dài, cần đầy đủ và thường gồm nhiều trường có thứ tự.

### Truy vấn qua TCP

Một kết nối TCP có thể mang nhiều yêu cầu và phản hồi trong suốt vòng đời kết nối. Ứng dụng có thể tái sử dụng connection pool để tránh handshake mới cho từng truy vấn.

Luồng khái quát:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as TCP
    participant S as Data service
    C->>T: Gửi request đã framing
    T->>S: Cung cấp byte theo thứ tự
    S->>T: Gửi response
    T-->>C: Cung cấp byte tin cậy
    Note over C,S: Ứng dụng ghép response với request ID
~~~

TCP không giữ ranh giới request. Một lần ghi từ client có thể được chia thành nhiều segment, và nhiều lần ghi có thể được ghép lại. Vì vậy, giao thức ứng dụng phải định nghĩa framing, chẳng hạn:

- Header có trường độ dài thông điệp.
- Delimiter rõ ràng, nếu payload không chứa delimiter hoặc có cơ chế escape.
- Frame cố định kích thước.
- Định dạng có cấu trúc với length prefix.

Client cũng cần gắn response với đúng request. Với nhiều request đồng thời trên một connection, giao thức phải quy định request ID hoặc thứ tự phản hồi.

### Truy vấn qua UDP

Một số truy vấn ngắn phù hợp với UDP, đặc biệt khi một request vừa trong một datagram và phản hồi thường nhỏ. DNS là ví dụ quen thuộc: client gửi query datagram và server trả response datagram. DNS có transaction ID để ghép phản hồi với truy vấn, cùng cơ chế timeout và retry ở tầng ứng dụng.

Nếu DNS response bị cắt do không đủ không gian datagram, cờ TC có thể yêu cầu client thử lại qua TCP. DNS cũng hỗ trợ TCP; không nên giả định DNS chỉ chạy trên UDP.

UDP phù hợp với truy vấn khi:

- Request/response nhỏ và thường hoàn thành trong một lượt trao đổi.
- Ứng dụng có timeout, transaction ID và chính sách retry phù hợp.
- Mất một query có thể được xử lý bằng cách gửi lại.
- Kích thước datagram được kiểm soát để tránh phân mảnh IP.
- Giao thức có cơ chế chống giả mạo và lạm dụng phù hợp.

Với response lớn hoặc truy vấn cần truyền nhiều dữ liệu, TCP hoặc QUIC thường phù hợp hơn. UDP không tự chia response thành nhiều datagram tin cậy, không tự sắp xếp và không tự truyền lại phần bị mất.

### Truy vấn đọc và truy vấn ghi có rủi ro khác nhau

Một truy vấn đọc thường có thể gửi lại nếu timeout, nhưng kết quả có thể thay đổi giữa hai lần đọc do dữ liệu cập nhật. Nếu cần snapshot nhất quán, ứng dụng phải dùng transaction/isolation phù hợp.

Truy vấn ghi có thể tạo tác dụng phụ. Nếu client timeout sau khi gửi, server có thể đã thực hiện thao tác. Gửi lại yêu cầu như một thao tác mới có thể tạo bản ghi trùng hoặc thực hiện tác dụng phụ lần hai. Đây là vấn đề ngữ nghĩa ứng dụng, không được giải quyết chỉ bằng việc chọn TCP.

## 5. Chọn giao thức cho giao dịch nghiệp vụ

Giao dịch nghiệp vụ có thể là tạo đơn hàng, đặt chỗ, trừ tiền, cập nhật hồ sơ hoặc phát lệnh điều khiển. Với loại công việc này, câu hỏi quan trọng nhất thường là: **máy khách có biết thao tác đã đạt trạng thái nào không?**

TCP ACK chỉ xác nhận byte trong luồng đã được TCP phía bên kia xác nhận. Nó không chứng minh ứng dụng đã đọc request, đã kiểm tra điều kiện, đã ghi cơ sở dữ liệu hoặc đã commit transaction.

### Một tình huống kết quả chưa xác định

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Business service
    participant DB as Database
    C->>S: Request tạo đơn hàng (R42)
    S-->>C: TCP ACK
    S->>DB: Insert order
    DB-->>S: Commit thành công
    S--xC: Response committed bị mất
    Note over C: Timeout; chưa biết đơn hàng đã tạo hay chưa
~~~

Client đã gửi request và có thể đã nhận TCP ACK. Server đã commit đơn hàng nhưng response bị mất. Client timeout không thể kết luận request thất bại. Nếu gửi lại bằng một ID mới, đơn hàng thứ hai có thể được tạo.

### Request ID và idempotency

Với thao tác có tác dụng phụ, nên dùng một ID cho mỗi thao tác logic và giữ nguyên ID khi retry. Server lưu kết quả gắn với ID để nhận diện request lặp.

Ví dụ request:

~~~json
{
  "request_id": "order-R42",
  "operation": "create_order",
  "payload": {
    "product_id": "P17",
    "quantity": 2
  }
}
~~~

Ví dụ response:

~~~json
{
  "request_id": "order-R42",
  "status": "committed",
  "order_id": "O9001"
}
~~~

Nếu client gửi lại cùng `request_id`, server có thể trả lại kết quả `O9001` thay vì tạo đơn mới. Để tránh lỗi giữa lúc ghi dữ liệu nghiệp vụ và ghi nhận idempotency key, hai thay đổi cần được lưu nhất quán, thường trong cùng transaction nếu chúng cùng một cơ sở dữ liệu.

Các trạng thái ứng dụng nên có ý nghĩa rõ ràng:

| Trạng thái | Ý nghĩa cần quy định |
|---|---|
| `received` | Ứng dụng đã nhận request |
| `accepted` | Request đã qua bước tiếp nhận hoặc được xếp hàng |
| `processing` | Công việc đang thực thi |
| `committed` | Thay đổi nghiệp vụ đã commit theo cam kết của dịch vụ |
| `completed` | Công việc đạt điều kiện hoàn tất đã định nghĩa |
| `rejected` / `failed` | Không thể thực hiện; cần mã lỗi phù hợp |

Một response `accepted` không nhất thiết có nghĩa giao dịch đã hoàn tất. Nếu xử lý bất đồng bộ, client cần job ID hoặc request ID để tra cứu trạng thái cuối.

### TCP hay UDP cho giao dịch?

TCP thường là lựa chọn đơn giản và phổ biến cho giao dịch nghiệp vụ vì cung cấp luồng byte tin cậy, thứ tự, flow control và congestion control. Nhưng UDP vẫn có thể được dùng nếu giao thức ứng dụng phía trên định nghĩa đầy đủ xác nhận, retry, chống trùng, bảo mật và điều khiển tải.

Với giao dịch quan trọng, hãy chọn giao thức tầng ứng dụng và cơ chế trạng thái trước; transport chỉ là một phần của thiết kế. Không có transport protocol nào tự bảo đảm transaction cơ sở dữ liệu được commit đúng một lần.

## 6. Độ trễ: UDP có luôn nhanh hơn TCP không?

UDP không cần handshake TCP trước khi gửi datagram đầu tiên. Điều đó có thể giảm số lượt trao đổi ban đầu đối với một request nhỏ. Tuy nhiên, so sánh thực tế cần tính thêm:

- Ứng dụng UDP có phải tự thiết lập session hoặc trao đổi token không?
- Có phải gửi ACK hoặc retry ở tầng ứng dụng không?
- Packet có bị mất và phải gửi lại không?
- TCP connection có thể được tái sử dụng không?
- TCP có phải retransmit một segment bị mất trước khi giao byte tiếp theo không?
- Ứng dụng có cần bảo mật, xác thực hoặc mã hóa không?
- Có congestion control và pacing phù hợp không?

TCP cung cấp luồng byte theo thứ tự. Nếu một segment bị mất, byte phía sau có thể đã đến nhưng ứng dụng không được đọc vượt qua khoảng trống đó cho đến khi dữ liệu thiếu được phục hồi. Đây là head-of-line blocking trong một TCP byte stream.

UDP không có thứ tự vận chuyển nên một datagram độc lập có thể được ứng dụng xử lý ngay cả khi datagram trước bị mất. Điều này hữu ích cho dữ liệu thời gian thực, nơi một mẫu mới có thể có giá trị hơn mẫu cũ. Nhưng nếu ứng dụng cần thứ tự hoặc retry, nó phải tự thiết kế các cơ chế đó.

QUIC dùng UDP bên dưới nhưng cung cấp nhiều stream độc lập. Mất dữ liệu trên một stream không nhất thiết chặn việc giao dữ liệu đã sẵn sàng trên stream khác. QUIC vẫn có congestion control và retransmission; nó không biến mạng thành không mất gói.

**Kết luận thực tế:** UDP có thể giảm chi phí khởi tạo transport, nhưng không tự bảo đảm latency thấp hơn. TCP trên kết nối đã mở và tái sử dụng có thể có độ trễ rất tốt. Hãy đo thời gian hoàn thành request ở tầng ứng dụng, không chỉ so sánh kích thước header.

## 7. Kích thước dữ liệu và MTU ảnh hưởng lựa chọn

TCP chia luồng byte thành segment phù hợp MSS/PMTU và truyền lại phần thiếu. UDP giữ ranh giới datagram; một datagram lớn có thể vượt PMTU và dẫn đến phân mảnh IP hoặc bị loại bỏ nếu không thể phân mảnh.

Với UDP, mất một fragment có thể khiến toàn bộ datagram không ghép lại được. Vì vậy, giao thức UDP thường cần giới hạn kích thước datagram, dùng PMTU discovery hoặc phân đoạn thông điệp ở tầng ứng dụng.

| Kiểu dữ liệu | Cân nhắc |
|---|---|
| File lớn | TCP/QUIC stream thường thuận tiện; có thể tiếp tục bằng offset ở tầng ứng dụng |
| Kết quả truy vấn lớn | TCP hoặc QUIC stream để truyền dữ liệu liên tục |
| Query nhỏ, response nhỏ | UDP có thể phù hợp nếu có transaction ID, timeout và retry |
| Telemetry nhỏ, định kỳ | UDP phù hợp nếu chấp nhận mất mẫu và kích thước datagram được kiểm soát |
| Lệnh điều khiển quan trọng | Cần ACK ứng dụng, request ID, retry có kiểm soát và chống trùng, dù dùng TCP hay UDP |
| Audio/video thời gian thực | UDP/RTP hoặc QUIC/WebRTC tùy kiến trúc; ưu tiên deadline và thích nghi bitrate |

## 8. Bảo mật không được quyết định chỉ bởi TCP hay UDP

TCP và UDP không tự mã hóa dữ liệu ứng dụng. Chọn TCP không đồng nghĩa dữ liệu an toàn; chọn UDP cũng không có nghĩa phải gửi plaintext.

Các cách bảo vệ phổ biến:

- TLS thường bảo vệ giao thức ứng dụng chạy trên TCP.
- DTLS cung cấp mô hình bảo mật datagram cho ứng dụng UDP.
- QUIC tích hợp TLS 1.3 trong giao thức chạy trên UDP.
- Ứng dụng cần xác thực peer, quản lý khóa, chống replay và bảo vệ metadata theo yêu cầu.

Checksum TCP/UDP chỉ giúp phát hiện một số lỗi truyền dữ liệu, không phải cơ chế xác thực hoặc chống sửa đổi có chủ đích. Với giao dịch nghiệp vụ, bảo mật transport cần đi kèm kiểm tra quyền, xác thực request và bảo vệ dữ liệu lưu trữ.

## 9. Bảng quyết định nhanh

| Câu hỏi | Nếu câu trả lời là “có” | Hướng lựa chọn |
|---|---|---|
| Cần nhận đủ một luồng byte theo thứ tự? | Dữ liệu không thể thiếu hoặc đảo thứ tự | TCP hoặc QUIC stream |
| Cần datagram độc lập và có thể bỏ dữ liệu cũ? | Mỗi mẫu có thời hạn riêng | UDP có thể phù hợp |
| Request/response rất nhỏ, một lượt trao đổi? | Có thể xử lý timeout và retry ở ứng dụng | UDP có thể phù hợp |
| Response có thể lớn hoặc cần streaming? | Cần giao liên tục và phục hồi mất dữ liệu | TCP hoặc QUIC |
| Thao tác có tác dụng phụ? | Cần biết kết quả và tránh thực hiện trùng | Thiết kế request ID/idempotency ở tầng ứng dụng; TCP thường đơn giản |
| Cần latency thấp nhưng vẫn cần độ tin cậy? | Cần cân bằng mất gói, thứ tự và nhiều luồng | Đánh giá QUIC hoặc giao thức chuyên dụng |
| Không có nguồn lực xây ACK, retry, congestion control? | Không thể tự triển khai các cơ chế đó an toàn | Ưu tiên TCP hoặc QUIC thay vì UDP thuần |

Một quy trình chọn lựa:

~~~mermaid
flowchart TD
    A[Bắt đầu từ yêu cầu ứng dụng] --> B{Có cần nhận đủ dữ liệu theo thứ tự?}
    B -->|Có| C{Cần stream tin cậy?}
    C -->|Có| D[TCP hoặc QUIC stream]
    B -->|Không| E{Datagram độc lập, có thể mất hoặc đến muộn?}
    E -->|Có| F[Đánh giá UDP]
    E -->|Không| D
    F --> G{Ứng dụng đã có feedback và congestion control phù hợp?}
    G -->|Có| H[UDP theo giao thức ứng dụng]
    G -->|Không| I[Chọn QUIC hoặc bổ sung giao thức tin cậy đã được kiểm chứng]
    D --> J[Thiết kế framing, bảo mật và xử lý lỗi]
    H --> K[Thiết kế sequence, timeout và giới hạn tải nếu cần]
    I --> J
~~~

## 10. Ví dụ thiết kế cho ba tình huống

### Tình huống A: tải file cấu hình

Một client tải file cấu hình 20 MB từ server. File phải đầy đủ và chính xác. TCP hoặc HTTPS trên TCP là lựa chọn hợp lý. Ứng dụng dùng Content-Length hoặc framing để biết kích thước, ghi file tạm, xác minh hash rồi mới thay file chính. Nếu kết nối đứt, ứng dụng có thể tiếp tục từ offset nếu server hỗ trợ range/resume.

UDP thuần không phải lựa chọn đơn giản cho trường hợp này vì phải tự xây block numbering, ACK, retry, reassembly, congestion control và kiểm tra file.

### Tình huống B: truy vấn trạng thái thiết bị

Client hỏi trạng thái hiện tại của một thiết bị bằng một request nhỏ. Nếu response nhỏ và query có thể retry, UDP có thể phù hợp. Giao thức cần transaction ID, timeout, xác thực phản hồi và giới hạn retry. Nếu response lớn hoặc cần truyền nhiều kết quả, dùng TCP hoặc QUIC stream sẽ thuận tiện hơn.

### Tình huống C: tạo đơn hàng

Client gửi yêu cầu tạo đơn hàng. TCP thường phù hợp vì dữ liệu request/response cần tin cậy và giao thức HTTP/API phổ biến đã có framing, TLS và công cụ hỗ trợ. Tuy nhiên, nếu server commit xong nhưng response bị mất, client vẫn cần request ID/idempotency key để retry an toàn. TCP ACK không thay thế xác nhận `committed` ở tầng ứng dụng.

## 11. Kiểm thử và đo hiệu năng đúng cách

Không nên chọn giao thức chỉ từ một phép đo ping hoặc một benchmark throughput. Hãy đo toàn bộ hành vi ứng dụng:

- **Latency:** thời gian từ lúc client phát request đến lúc nhận kết quả ứng dụng.
- **Tail latency:** p95/p99 để thấy các trường hợp chậm do loss, queueing hoặc retry.
- **Goodput:** lượng dữ liệu ứng dụng hữu ích hoàn tất trong một đơn vị thời gian.
- **Loss rate:** tỷ lệ datagram hoặc thông điệp ứng dụng bị thiếu.
- **Retransmission:** số lần truyền lại ở TCP hoặc giao thức ứng dụng.
- **CPU/memory:** chi phí framing, mã hóa, copy buffer và xử lý retry.
- **Fairness:** tác động đến các luồng khác cùng chia sẻ liên kết.
- **Recovery:** thời gian tiếp tục sau timeout, reconnect hoặc mất packet.

Thử nghiệm cần dùng cùng payload, cùng đường truyền, cùng mức tải và cùng yêu cầu bảo mật. Với UDP, phải triển khai feedback và congestion control phù hợp trước khi so sánh tải lớn trên mạng dùng chung. Một phép thử UDP gửi tốc độ cố định có thể đạt throughput cao bằng cách đẩy packet loss và độ trễ sang các luồng khác; đó không phải so sánh công bằng với TCP.

## 12. Chẩn đoán bằng Wireshark và công cụ hệ thống

### Với TCP

Các dấu hiệu cần xem:

- SYN/SYN-ACK/ACK để xác định handshake và thời gian thiết lập.
- Sequence number và ACK để theo dõi byte đã xác nhận.
- Retransmission và duplicate ACK để tìm mất segment.
- Receive window để xem flow control có giới hạn sender không.
- RTT và thời gian phản hồi để phát hiện queueing delay hoặc server chậm.
- FIN/RST để xác định cách kết nối kết thúc.

Display filter:

~~~text
tcp.flags.syn == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.window_size
tcp.flags.reset == 1
tcp.flags.fin == 1
~~~

### Với UDP

Các dấu hiệu cần xem:

- Địa chỉ và cổng nguồn/đích.
- UDP Length và kích thước datagram.
- Transaction ID hoặc sequence number của giao thức ứng dụng.
- ICMP Port Unreachable, Fragmentation Needed hoặc Packet Too Big.
- Khoảng trống sequence ứng dụng nếu protocol có đánh số.
- Packet loss và độ trễ được đo từ phản hồi ứng dụng.

Display filter:

~~~text
udp
udp.length > 8
icmp.type == 3
icmpv6.type == 2
~~~

Wireshark chỉ quan sát packet tại vị trí capture. Nếu cần xác định packet bị mất ở sender, mạng hay receiver, hãy capture ở nhiều điểm và đối chiếu log ứng dụng có request ID. Với UDP thuần không có sequence number, capture một phía thường không đủ để biết chính xác datagram nào đã mất.

### Linux

~~~bash
# Xem socket TCP và UDP
ss -tan
ss -uan

# Thống kê UDP
netstat -su

# Xem thống kê giao diện
ip -s link show dev eth0

# Thu TCP và UDP để phân tích
sudo tcpdump -ni eth0 -s 0 -w transport-check.pcap 'tcp or udp'
~~~

### Windows

~~~powershell
# TCP connections
Get-NetTCPConnection

# UDP endpoints
Get-NetUDPEndpoint

# Protocol statistics
netstat -s -p tcp
netstat -s -p udp
~~~

Khi đối chiếu, hãy ghép thời điểm packet với log request ID, thời điểm ứng dụng đọc dữ liệu, trạng thái xử lý và kết quả commit. Packet capture cho biết hành vi vận chuyển; log và dữ liệu nghiệp vụ mới cho biết request đã hoàn tất đến đâu.

## 13. Những sai lầm thường gặp khi chọn TCP/UDP

| Sai lầm | Cách hiểu đúng |
|---|---|
| UDP luôn nhanh hơn TCP | UDP bỏ một số cơ chế transport; mất gói, retry ứng dụng và handshake riêng có thể làm tổng độ trễ cao hơn. |
| TCP bảo đảm giao dịch đã commit | TCP ACK chỉ xác nhận byte ở tầng TCP; ứng dụng phải trả trạng thái nghiệp vụ rõ ràng. |
| UDP không thể truyền file tin cậy | Có thể xây giao thức tin cậy trên UDP, nhưng phải tự triển khai nhiều cơ chế hoặc dùng giao thức như QUIC. |
| TCP giữ ranh giới mỗi lần send() | TCP là luồng byte; ứng dụng phải tự framing request và response. |
| UDP phù hợp với mọi request nhỏ | Cần tính đến retry, spoofing, amplification, kích thước datagram và yêu cầu congestion control. |
| Tăng retry luôn tăng độ tin cậy | Retry quá mức có thể khuếch đại congestion hoặc thực hiện tác dụng phụ trùng lặp. |
| Chỉ cần chọn transport là đủ | Framing, timeout, idempotency, bảo mật, flow control và congestion control ở tầng ứng dụng vẫn rất quan trọng. |
| Thấy UDP trong capture nghĩa là không có congestion control | Giao thức phía trên như QUIC có thể tự điều khiển luồng và tắc nghẽn. |

## 14. Tự kiểm tra

1. **Truyền file lớn cần đủ từng byte và đúng thứ tự.** TCP hoặc QUIC stream thường phù hợp; ứng dụng vẫn cần xác minh file và hỗ trợ resume nếu cần.
2. **Một DNS query nhỏ có response nhỏ.** UDP thường phù hợp vì request/response độc lập, nhưng client vẫn cần transaction ID, timeout và retry.
3. **DNS response bị cắt.** Client có thể thử lại qua TCP; DNS không chỉ sử dụng UDP.
4. **Một API tạo đơn hàng nhận TCP ACK nhưng client timeout trước response.** Trạng thái nghiệp vụ chưa xác định; cần query trạng thái hoặc retry với cùng idempotency key.
5. **Một datagram trạng thái mới nhất đến sau deadline.** Ứng dụng có thể bỏ datagram cũ thay vì retransmit, nếu nghiệp vụ cho phép.
6. **Ứng dụng cần stream tin cậy nhưng muốn chạy trên UDP.** Có thể đánh giá QUIC thay vì tự xây toàn bộ ACK, retransmission, flow control và congestion control.
7. **Benchmark UDP nhanh hơn TCP nhưng làm loss và p99 latency tăng mạnh.** Kết quả không thể coi là tốt hơn nếu không đáp ứng mục tiêu chất lượng và công bằng của hệ thống.
8. **TCP connection đã được tái sử dụng.** Không cần thực hiện lại handshake cho từng request trên cùng kết nối; lợi thế khởi tạo của UDP có thể không còn đáng kể.

Khi chọn TCP hay UDP, hãy bắt đầu từ yêu cầu dữ liệu và trạng thái nghiệp vụ. Truyền tệp và kết quả truy vấn lớn thường cần stream tin cậy; truy vấn ngắn hoặc dữ liệu thời gian thực có thể dùng UDP nếu ứng dụng có timeout, feedback và chính sách tải phù hợp. Với giao dịch có tác dụng phụ, request ID, idempotency và phản hồi xác nhận commit quan trọng hơn việc chỉ nhìn TCP ACK. TCP, UDP và các giao thức tầng trên như QUIC là những công cụ khác nhau; lựa chọn tốt là lựa chọn đáp ứng đầy đủ yêu cầu về tính đúng đắn, độ trễ và khả năng vận hành.
