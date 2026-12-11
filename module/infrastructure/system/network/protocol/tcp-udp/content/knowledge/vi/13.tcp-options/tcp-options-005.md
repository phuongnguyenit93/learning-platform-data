# TCP Fast Open Cookie

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích TCP Fast Open (TFO) giảm độ trễ thiết lập kết nối bằng cách nào.
- Mô tả quy trình yêu cầu, nhận, lưu và gửi lại TFO cookie.
- Nhận diện TCP Fast Open option trong SYN và SYN-ACK.
- Tính vùng sequence number khi SYN mang kèm dữ liệu ứng dụng.
- Phân biệt kết nối lấy cookie lần đầu với kết nối tái sử dụng cookie.
- Nhận biết các tình huống fallback, rủi ro replay và cách kiểm tra TFO trong packet capture.

## 1. Vì sao cần TCP Fast Open?

Trong TCP thông thường, ứng dụng thường phải chờ three-way handshake hoàn tất trước khi gửi dữ liệu ứng dụng:

1. Client gửi SYN.
2. Server trả lời SYN-ACK.
3. Client gửi ACK; sau đó hai đầu có thể trao đổi dữ liệu theo cách thông thường.

Với một giao dịch ngắn, chẳng hạn client gửi một yêu cầu nhỏ rồi chờ phản hồi, việc chờ handshake có thể thêm gần một RTT trước khi dữ liệu ứng dụng bắt đầu được gửi. **TCP Fast Open (TFO)** cho phép client gửi dữ liệu ứng dụng ngay trong SYN của một kết nối mới khi client có cookie hợp lệ do server cấp trước đó.

Server hỗ trợ TFO có thể xác thực cookie và chấp nhận dữ liệu trong SYN trước khi handshake hoàn tất. Nhờ đó, yêu cầu có thể đến server sớm hơn khoảng một RTT so với cách gửi dữ liệu sau handshake thông thường.

TFO không loại bỏ handshake. SYN, SYN-ACK và ACK vẫn cần thiết để thiết lập trạng thái TCP. TFO thay đổi thời điểm dữ liệu ứng dụng được gửi và có thể được xử lý.

~~~mermaid
flowchart TD
    A[Client cần mở TCP connection] --> B{Có TFO cookie hợp lệ?}
    B -->|Chưa có| C[Request cookie trong SYN]
    C --> D[Server trả cookie trong SYN-ACK]
    D --> E[Client lưu cookie]
    E --> F[Kết nối sau: gửi cookie và data trong SYN]
    B -->|Đã có| F
    F --> G[Server kiểm tra cookie]
    G --> H[Chấp nhận data sớm nếu hợp lệ và được policy cho phép]
    H --> I[Handshake tiếp tục hoàn tất]
~~~

## 2. TFO cookie dùng để làm gì?

TFO cookie là một giá trị do server tạo và gửi cho client. Client lưu cookie để sử dụng trong lần kết nối sau đến server đó. Cookie giúp server kiểm tra rằng client đã từng liên lạc với server từ địa chỉ nguồn tương ứng, qua đó giảm nguy cơ kẻ giả mạo địa chỉ nguồn gửi SYN kèm dữ liệu khiến server xử lý hoặc tạo phản hồi cho một nguồn không thể nhận chúng.

Cookie không phải mật khẩu người dùng, không xác thực danh tính người dùng và không mã hóa dữ liệu. Nó là cơ chế xác nhận ở tầng TCP phục vụ việc cho phép xử lý dữ liệu sớm trong SYN. Ứng dụng vẫn cần cơ chế xác thực và bảo vệ dữ liệu riêng.

Trong thiết kế TFO theo RFC 7413:

- Tùy chọn TCP Fast Open có **Kind = 34**.
- Tùy chọn có phần Kind, Length và cookie tùy chọn.
- Cookie có độ dài từ 4 đến 16 byte.
- Client có thể gửi option không có cookie để yêu cầu server cấp cookie.
- Server có thể trả cookie trong SYN-ACK; client lưu lại để dùng trong kết nối sau.

Cookie thường được tạo bằng một cơ chế mật mã dựa trên bí mật phía server và địa chỉ IP client. Chi tiết tạo, kiểm tra, xoay vòng bí mật và thời hạn hiệu lực phụ thuộc triển khai. Client nên xem cookie là dữ liệu opaque: lưu và gửi lại nguyên vẹn, không tự giải mã hoặc tự tạo.

## 3. Lần kết nối đầu tiên: yêu cầu cookie

Khi client chưa có cookie, nó có thể gửi SYN chứa TCP Fast Open option với phần cookie rỗng. Đây là yêu cầu server cấp cookie; client chưa thể dùng TFO để gửi dữ liệu sớm dựa trên cookie trong lần đầu này.

Quy trình khái quát:

1. Client gửi SYN với TFO option không chứa cookie.
2. Server nhận yêu cầu và, nếu chính sách cho phép, gửi SYN-ACK có TFO cookie.
3. Client nhận SYN-ACK, lưu cookie và gửi ACK hoàn tất handshake.
4. Kết nối được thiết lập theo TCP thông thường. Ứng dụng có thể trao đổi dữ liệu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server hỗ trợ TFO
    C->>S: SYN + TFO option (cookie rỗng)
    S-->>C: SYN-ACK + TFO cookie
    C->>S: ACK
    Note over C,S: Handshake hoàn tất; client lưu cookie
~~~

Lần đầu vẫn cần handshake như TCP thông thường. Lợi ích của TFO xuất hiện ở lần kết nối tiếp theo, khi client có thể gửi cookie cùng dữ liệu ứng dụng trong SYN.

Server không bắt buộc phải cấp cookie trong mọi trường hợp. Chính sách bảo mật, tải server, cấu hình hệ điều hành hoặc thiết bị mạng có thể khiến TFO không được sử dụng. Nếu không có cookie, client có thể tiếp tục bằng TCP thông thường.

## 4. Kết nối sau: gửi cookie và dữ liệu trong SYN

Khi client đã lưu cookie hợp lệ, nó có thể mở kết nối mới bằng cách gửi SYN chứa cả TFO cookie và dữ liệu ứng dụng ban đầu. Server kiểm tra cookie; nếu cookie hợp lệ và chính sách chấp nhận dữ liệu sớm, server có thể đưa dữ liệu đó lên xử lý trước khi handshake hoàn tất.

Quy trình điển hình:

1. Client gửi SYN chứa TFO cookie và payload ứng dụng.
2. Server xác thực cookie. Nếu hợp lệ và được phép, server chấp nhận payload trong SYN.
3. Server trả SYN-ACK; Acknowledgment Number có thể xác nhận cả SYN và các byte dữ liệu đã được chấp nhận.
4. Client gửi ACK; handshake hoàn tất.
5. Server tiếp tục trao đổi dữ liệu như một kết nối TCP bình thường.

~~~mermaid
sequenceDiagram
    participant C as Client có cookie
    participant S as Server TFO
    C->>S: SYN + cookie + request data
    Note over S: Kiểm tra cookie và policy
    S-->>C: SYN-ACK, ACK xác nhận SYN và data được chấp nhận
    C->>S: ACK
    Note over C,S: Kết nối TCP đã thiết lập
    S-->>C: Response data
~~~

TFO giúp server nhận được request sớm hơn vì payload không phải chờ client gửi một segment dữ liệu riêng sau handshake. Tùy ứng dụng, server cũng có thể gửi dữ liệu trong SYN-ACK; việc này có các giới hạn và cân nhắc bảo mật riêng.

## 5. Sequence Number khi SYN mang dữ liệu

SYN tiêu thụ một số thứ tự trong không gian sequence number. Nếu SYN mang payload, byte dữ liệu đầu tiên bắt đầu ngay sau vị trí SYN.

Giả sử client chọn Initial Sequence Number (ISN) là `1000` và gửi 120 byte dữ liệu trong SYN:

- SYN có Sequence Number `1000`.
- Byte dữ liệu đầu tiên có sequence number `1001`.
- 120 byte dữ liệu chiếm vùng `[1001, 1121)` tức byte `1001` đến `1120`.
- Nếu server chấp nhận cả SYN và 120 byte dữ liệu, ACK có thể là `1121`.

| Thành phần | Giá trị |
|---|---:|
| Client ISN | 1000 |
| SYN tiêu thụ | 1 số thứ tự |
| Dữ liệu trong SYN | 120 byte |
| Byte đầu payload | 1001 |
| Byte tiếp theo sau payload | 1121 |
| ACK xác nhận SYN và payload | 1121 |

Nếu server không chấp nhận payload trong SYN, ACK của SYN-ACK có thể chỉ xác nhận SYN (`1001`) và dữ liệu cần được truyền lại sau khi kết nối hoàn tất theo cơ chế fallback. Vì vậy, khi đọc capture, hãy so sánh Acknowledgment Number trong SYN-ACK với ISN và độ dài payload SYN để biết dữ liệu sớm đã được xác nhận hay chưa.

## 6. Cookie hợp lệ, không hợp lệ và fallback

Không phải mọi SYN có TFO option đều được xử lý theo đường nhanh. Server có thể không hỗ trợ TFO, TFO bị tắt, cookie không hợp lệ hoặc chính sách server quyết định không nhận dữ liệu sớm.

| Tình huống | Hành vi có thể xảy ra | Hệ quả với ứng dụng |
|---|---|---|
| Server hỗ trợ TFO, cookie hợp lệ, policy cho phép | Server có thể chấp nhận dữ liệu trong SYN trước khi handshake hoàn tất. | Request có thể được xử lý sớm hơn. |
| Client chưa có cookie | Server có thể cấp cookie trong SYN-ACK. | Kết nối đầu tiên vẫn theo handshake thông thường. |
| Server không hỗ trợ TFO hoặc TFO bị tắt | TFO option có thể bị bỏ qua; handshake TCP thông thường tiếp tục. | Client gửi dữ liệu sau handshake. |
| Cookie không hợp lệ | Server không chấp nhận dữ liệu sớm; kết nối có thể fallback về TCP thường. | Dữ liệu cần được gửi sau khi handshake hoàn tất. |
| Thiết bị trung gian loại bỏ SYN có option hoặc payload | SYN có thể bị mất hoặc kết nối phải thử lại theo cơ chế TCP. | TFO có thể không đem lại lợi ích; độ trễ thậm chí tăng nếu phải fallback sau timeout. |

Client và server cần triển khai fallback an toàn. Ứng dụng không được giả định rằng dữ liệu trong SYN chắc chắn đã được server nhận hoặc xử lý. Hãy dựa trên ACK và giao thức ứng dụng để xác định dữ liệu đã được chuyển giao đến đâu.

## 7. Lợi ích và giới hạn về độ trễ

TFO có thể giảm gần một RTT trước khi server nhận được request đầu tiên trong một kết nối mới có cookie hợp lệ. Điều này đặc biệt hữu ích với các giao dịch ngắn, nơi thời gian handshake chiếm tỷ trọng lớn so với thời gian truyền dữ liệu.

TFO không làm giảm RTT vật lý, không tăng băng thông đường truyền và không loại bỏ thời gian xử lý của ứng dụng. Nếu ứng dụng cần nhiều lượt trao đổi sau request đầu tiên, lợi ích tổng thể phụ thuộc số RTT mà giao thức ứng dụng cần.

Một số giới hạn:

- Lần kết nối đầu tiên thường chỉ lấy cookie, nên chưa tận dụng được gửi dữ liệu sớm dựa trên cookie.
- Server có thể từ chối dữ liệu trong SYN theo chính sách hoặc khi quá tải.
- Middlebox, firewall, NAT hoặc thiết bị kiểm tra TCP có thể không xử lý tốt SYN chứa option hoặc payload.
- Payload trong SYN có giới hạn thực tế do MTU, MSS, TCP options và chính sách server; không nên gửi request lớn trong SYN.
- TFO không bảo đảm mọi kết nối đều nhanh hơn; fallback, retransmission hoặc thiết bị trung gian có thể làm tăng độ trễ.

## 8. Rủi ro replay và thiết kế ứng dụng an toàn

Một điểm quan trọng của TFO là server có thể xử lý dữ liệu trong SYN trước khi handshake hoàn tất. Trong một số tình huống mạng, SYN hoặc dữ liệu trong SYN có thể được phát lại (replay). TCP không thể bảo đảm một request được gửi trong SYN chỉ được ứng dụng xử lý đúng một lần.

Vì vậy, dữ liệu gửi sớm nên được thiết kế để an toàn khi xử lý lặp:

- Ưu tiên thao tác đọc hoặc request idempotent, tức xử lý lặp không tạo thêm tác động ngoài dự kiến.
- Với thao tác làm thay đổi trạng thái, dùng request identifier, deduplication hoặc cơ chế idempotency ở tầng ứng dụng.
- Không xem TFO cookie là thông tin xác thực người dùng hoặc bằng chứng cho phép thực hiện giao dịch nhạy cảm.
- Server cần giới hạn lượng dữ liệu xử lý sớm và có chính sách chống lạm dụng phù hợp.
- Với request không thể xử lý lặp an toàn, trì hoãn tác động nghiệp vụ đến khi có xác nhận phù hợp ở tầng ứng dụng.

Ví dụ, request lấy thông tin sản phẩm thường có thể đọc lặp mà không gây tác động. Request chuyển tiền hoặc tạo đơn hàng có thể gây tác động lặp nếu server xử lý lại cùng payload trong SYN; các thao tác như vậy cần idempotency key và kiểm soát trùng lặp ở tầng ứng dụng.

TFO cũng không thay thế TLS. TFO xử lý việc gửi dữ liệu sớm ở tầng TCP; TLS vẫn chịu trách nhiệm mã hóa, xác thực server và bảo vệ dữ liệu theo cấu hình TLS. TLS 0-RTT là cơ chế riêng của TLS 1.3, có quy tắc replay riêng; không đồng nhất TLS early data với TFO cookie.

## 9. Quan sát TCP Fast Open trong Wireshark

Khi phân tích TFO, cần bắt đầu từ SYN và SYN-ACK của cùng một TCP stream. Trong Wireshark, chọn packet và mở **Transmission Control Protocol → Options** để tìm tùy chọn TCP Fast Open.

Quy trình đọc:

1. Tìm SYN đầu tiên của client và xem có TCP Fast Open option hay không.
2. Nếu option có cookie rỗng, đó thường là yêu cầu cấp cookie; kiểm tra SYN-ACK có trả cookie hay không.
3. Ở một kết nối sau, xem SYN có cookie và payload ứng dụng hay không.
4. Kiểm tra SYN-ACK có TFO option và Acknowledgment Number có xác nhận vùng dữ liệu trong SYN hay không.
5. Nếu ACK chỉ xác nhận SYN mà chưa xác nhận payload, kiểm tra dữ liệu có được gửi lại sau handshake không.
6. Tìm retransmission hoặc SYN lặp để xác định fallback, mất gói hoặc middlebox ảnh hưởng đến TFO.

Các display filter có thể dùng để bắt đầu:

| Filter | Mục đích |
|---|---|
| `tcp.flags.syn == 1` | Hiển thị SYN và SYN-ACK. |
| `tcp.len > 0 && tcp.flags.syn == 1` | Tìm segment SYN có payload TCP. |
| `tcp.options.tfo` | Tìm packet có TCP Fast Open option trong các phiên bản Wireshark hỗ trợ trường này. |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện. |
| `tcp.stream == 0` | Giới hạn phân tích trong một TCP stream. |

Tên display filter có thể khác theo phiên bản Wireshark. Nếu `tcp.options.tfo` không được nhận diện, hãy mở trực tiếp phần TCP Options và tìm option Kind 34. Capture phải bao gồm handshake để xác định đầy đủ cookie request/response và trạng thái thương lượng.

## 10. Kiểm tra hỗ trợ TFO trên Linux

Trên Linux, có thể kiểm tra cấu hình TCP Fast Open toàn hệ thống bằng:

~~~bash
sysctl net.ipv4.tcp_fastopen
~~~

Giá trị và các bit cấu hình có thể khác theo phiên bản kernel. Một số hệ thống cho phép bật TFO cho client, server hoặc cả hai thông qua bitmask; hãy đọc tài liệu của kernel đang chạy trước khi thay đổi cấu hình.

Không nên thay đổi sysctl trên máy production chỉ để thử nghiệm. Hãy kiểm tra ứng dụng có dùng API/socket option hỗ trợ TFO hay không, server có chính sách cấp và xác thực cookie hay không, và packet capture có thực sự cho thấy SYN mang dữ liệu hay không.

## 11. Những nhầm lẫn thường gặp

- **“TFO bỏ qua three-way handshake.”** TFO vẫn thực hiện handshake; nó cho phép gửi và có thể xử lý dữ liệu sớm trong SYN.
- **“Cookie là mật khẩu hoặc token đăng nhập.”** Cookie là dữ liệu opaque do server cấp để hỗ trợ kiểm tra nguồn client; nó không xác thực người dùng và không mã hóa payload.
- **“Lần đầu kết nối luôn gửi được request sớm.”** Lần đầu thường yêu cầu cookie; lợi ích gửi dữ liệu sớm thường xuất hiện ở lần kết nối sau khi cookie đã được lưu.
- **“Có payload trong SYN nghĩa là server chắc chắn đã xử lý payload.”** Phải kiểm tra cookie, chính sách server và ACK xác nhận dữ liệu; nếu không được chấp nhận, client cần fallback.
- **“TFO bảo đảm request chỉ xử lý một lần.”** Dữ liệu trong SYN có thể bị replay; ứng dụng cần thao tác idempotent hoặc cơ chế chống xử lý trùng.
- **“TFO và TLS 1.3 0-RTT là cùng một tính năng.”** TFO thuộc TCP; TLS 0-RTT thuộc TLS và có quy tắc bảo mật/replay riêng.
- **“TFO luôn giảm thời gian kết nối.”** Middlebox, mất gói, cookie không hợp lệ hoặc server policy có thể khiến kết nối fallback và không đạt lợi ích mong muốn.

## Ghi nhớ

TCP Fast Open dùng cookie do server cấp để cho phép client gửi dữ liệu ứng dụng trong SYN của một kết nối sau. TCP Fast Open option có Kind 34; client có thể yêu cầu cookie bằng option rỗng, server trả cookie trong SYN-ACK, rồi client lưu và gửi lại ở lần kết nối tiếp theo. Khi cookie hợp lệ và server cho phép, dữ liệu trong SYN có thể được chấp nhận trước khi handshake hoàn tất, giúp tiết kiệm gần một RTT cho request ngắn. TFO vẫn cần handshake, có thể fallback về TCP thường và có rủi ro replay; ứng dụng phải thiết kế thao tác gửi sớm an toàn khi bị xử lý lặp.
