# Thiết kế phản hồi an toàn và giới hạn lưu lượng

UDP không thiết lập kết nối trước khi gửi datagram. Server có thể nhận packet từ một địa chỉ nguồn chưa từng liên hệ và ứng dụng có thể phản hồi ngay. Đặc điểm này thuận tiện cho các dịch vụ request-response gọn nhẹ, nhưng cũng tạo rủi ro: kẻ tấn công có thể giả mạo địa chỉ nguồn để khiến server gửi phản hồi đến nạn nhân, hoặc gửi lượng request lớn làm cạn băng thông, CPU, bộ nhớ và socket queue.

Một dịch vụ UDP an toàn cần kiểm soát **ai được phép nhận phản hồi**, **phản hồi lớn đến đâu**, **bao nhiêu request được xử lý**, và **tốc độ gửi ra mạng**. Các biện pháp phải phối hợp: xác minh nguồn giúp hạn chế phản hồi giả mạo; giới hạn kích thước và tốc độ giảm khả năng khuếch đại; congestion control bảo vệ mạng; quota và backpressure bảo vệ tài nguyên server.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, trong chương **Lập trình UDP**. Nội dung tập trung vào thiết kế phản hồi an toàn, chống UDP reflection/amplification, giới hạn lưu lượng và chẩn đoán hành vi khi dịch vụ bị quá tải.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích UDP reflection và amplification attack.
- Phân biệt giả mạo địa chỉ nguồn, khuếch đại phản hồi và flood trực tiếp.
- Thiết kế xác minh nguồn bằng cookie hoặc challenge-response trước khi gửi phản hồi lớn.
- Giới hạn kích thước phản hồi cho request chưa xác thực.
- Áp dụng rate limiting theo IP, prefix, phiên, tài khoản và toàn dịch vụ.
- Hiểu token bucket, burst allowance, pacing và backpressure.
- Phân biệt rate limiting chống lạm dụng với congestion control.
- Thiết kế retry/backoff để tránh khuếch đại tải khi mạng hoặc server đang lỗi.
- Giám sát số liệu và kiểm thử các giới hạn trong môi trường có kiểm soát.

## 1. Vì sao phản hồi UDP cần được kiểm soát?

UDP không có handshake vận chuyển như TCP. Server nhận datagram cùng địa chỉ/cổng nguồn. Địa chỉ nguồn trong packet không phải bằng chứng mật mã rằng người gửi thực sự sở hữu địa chỉ đó.

Nếu server trả lời ngay, có thể xảy ra các trường hợp:

- Client hợp lệ gửi request và nhận response.
- Client gửi request nhưng địa chỉ nguồn bị giả mạo.
- Kẻ tấn công gửi request với nguồn giả là địa chỉ của nạn nhân; response được gửi đến nạn nhân.
- Nhiều máy gửi request đồng thời làm server phải xử lý và phản hồi nhanh hơn khả năng phục vụ.
- Request nhỏ kích hoạt response lớn, khiến lượng traffic phản hồi lớn hơn nhiều lượng traffic request.

Server UDP cần một chính sách phản hồi rõ ràng. Mặc định an toàn thường là xử lý ít trạng thái và gửi ít byte trước khi xác minh được peer.

### UDP checksum không xác thực người gửi

UDP checksum giúp phát hiện lỗi dữ liệu trong quá trình truyền theo quy tắc IPv4/IPv6. Nó không chứng minh datagram đến từ người dùng đáng tin cậy. Một packet có checksum hợp lệ vẫn có thể mang địa chỉ IP nguồn bị giả mạo.

Tương tự, source port và source IP chỉ là thông tin định tuyến/định danh endpoint ở tầng mạng. Chúng không thay thế xác thực ứng dụng, MAC hoặc chữ ký mật mã.

## 2. Reflection và amplification attack

**Reflection attack** xảy ra khi kẻ tấn công gửi request đến một dịch vụ UDP với địa chỉ nguồn giả mạo là địa chỉ của nạn nhân. Server phản hồi đến nạn nhân thay vì máy gửi request.

**Amplification attack** là trường hợp response lớn hơn request, khiến một lượng traffic request nhỏ tạo ra lượng traffic phản hồi lớn hơn. Khi kết hợp với reflection, nhiều server có thể trở thành nguồn phát traffic đến nạn nhân.

~~~text
Attacker                 UDP service                  Victim
   |                          |                           |
   |-- request nhỏ ---------->|                           |
   |   source = Victim        |                           |
   |                          |                           |
   |                          |-- response lớn ---------->|
   |                          |                           |
   |                          |       Victim bị ngập traffic
~~~

Một request chỉ vài chục byte có thể kích hoạt response hàng trăm hoặc hàng nghìn byte nếu dịch vụ cho phép truy vấn trả về nhiều bản ghi. Tỷ lệ khuếch đại theo byte khi đó lớn hơn 1.

Tỷ lệ khuếch đại có thể mô tả đơn giản:

\[
A = \frac{\text{bytes response sent}}{\text{bytes request received}}
\]

Khi tính toán vận hành, cần nói rõ có tính IP/UDP header, Ethernet overhead và retransmission hay không. Tỷ lệ chỉ tính payload ứng dụng có thể khác tỷ lệ băng thông quan sát trên đường truyền.

Không phải mọi response lớn đều là tấn công. Client hợp lệ có thể cần tải dữ liệu lớn. Rủi ro phát sinh khi server gửi response lớn trước khi xác minh nguồn hoặc không giới hạn lượng phản hồi theo client.

## 3. Xác minh nguồn trước khi gửi phản hồi lớn

Mục tiêu của xác minh nguồn là kiểm tra liệu bên gửi có thực sự nhận được packet gửi đến địa chỉ nguồn mà nó khai báo hay không. Một cách phổ biến với UDP là challenge-response hoặc cookie stateless.

### Quy trình cookie đơn giản

1. Client gửi HELLO nhỏ.
2. Server tạo cookie dựa trên địa chỉ/cổng nguồn, nonce và secret của server.
3. Server trả cookie ngắn, không cấp nhiều trạng thái và không gửi dữ liệu lớn.
4. Client gửi lại cookie trong request kế tiếp.
5. Server xác minh cookie; chỉ sau đó mới cấp session hoặc gửi response lớn hơn theo chính sách.

~~~text
Client                                UDP server
  |                                        |
  |---- HELLO ---------------------------->|
  |                                        |
  |<--- COOKIE / CHALLENGE ----------------|
  |                                        |
  |---- HELLO + COOKIE ------------------->|
  |                                        |
  |          Server validates cookie       |
  |                                        |
  |<--- Response after validation ---------|
~~~

Nếu kẻ tấn công giả mạo địa chỉ nạn nhân, cookie sẽ được gửi đến nạn nhân. Kẻ tấn công khó hoàn tất bước tiếp theo nếu không nhận được cookie đó. Challenge phải nhỏ và được thiết kế để không tạo amplification đáng kể.

### Cookie cần có những thuộc tính gì?

Một cookie stateless có thể được tạo bằng HMAC trên dữ liệu đã chuẩn hóa:

\[
cookie = HMAC_K(IP \parallel port \parallel nonce \parallel time\_bucket \parallel context)
\]

Trong đó:

- K là secret chỉ server biết.
- IP và port là endpoint được dùng để ràng buộc cookie.
- nonce là giá trị ngẫu nhiên từ client hoặc challenge.
- time_bucket giới hạn thời gian hiệu lực.
- context ràng buộc cookie với dịch vụ, phiên bản hoặc loại request.

Server có thể xác minh cookie bằng cách tính lại HMAC và so sánh theo cách constant-time. Secret cần được bảo vệ và luân chuyển có kế hoạch. Cookie nên có thời hạn ngắn, scope rõ ràng và không chứa thông tin nhạy cảm.

Ràng buộc theo IP/port giúp cookie khó bị dùng từ endpoint khác, nhưng có thể gây bất tiện khi NAT rebinding hoặc client đổi mạng. Nếu dịch vụ hỗ trợ migration, cần quy trình xác minh endpoint mới riêng; không tự động tin một địa chỉ mới chỉ vì nó gửi cùng session ID.

### Challenge-response không phải xác thực danh tính đầy đủ

Cookie chứng minh bên gửi có khả năng nhận packet gửi đến endpoint mà nó khai báo trong khoảng thời gian challenge. Nó không chứng minh danh tính người dùng hoặc quyền truy cập dữ liệu.

Sau khi xác minh đường về, server vẫn cần xác thực tài khoản, token hoặc khóa phiên trước khi trả dữ liệu riêng tư hay thực hiện thao tác có tác động trạng thái.

## 4. Giới hạn response trước và sau xác minh

Một chính sách thực tế chia request thành các mức tin cậy:

| Trạng thái request | Phản hồi phù hợp |
|---|---|
| Chưa xác minh nguồn | Im lặng hoặc response nhỏ, cố định, không nhạy cảm |
| Đã chứng minh khả năng nhận challenge | Có thể gửi response lớn hơn trong quota |
| Đã xác thực ứng dụng | Cho phép chức năng theo quyền và quota của tài khoản |
| Phiên hết hạn hoặc xác thực lỗi | Từ chối gọn, không tiết lộ dữ liệu hoặc trạng thái nội bộ |

Với request chưa xác minh, nên giữ response nhỏ và tránh phản hồi có kích thước lớn hơn nhiều request. Một chính sách bảo thủ là giới hạn response payload không vượt request payload hoặc chỉ gửi challenge ngắn. Đây là quy tắc thiết kế hữu ích, không phải một giới hạn giao thức áp dụng cho mọi dịch vụ.

Một số giao thức chuẩn có ngân sách amplification riêng. Ví dụ, QUIC giới hạn lượng dữ liệu server gửi đến một địa chỉ chưa được xác minh theo quy tắc của giao thức. Nếu thiết kế giao thức UDP riêng, hãy định nghĩa rõ ngân sách trước xác minh, cách tính byte và thời điểm ngân sách được mở rộng.

### Không trả lỗi chi tiết cho request chưa xác thực

Một response lỗi lớn hoặc giàu thông tin cũng có thể bị dùng làm reflector. Trước khi xác minh nguồn, tránh gửi stack trace, danh sách tài nguyên, thông tin phiên, phiên bản chi tiết hoặc dữ liệu có thể hỗ trợ dò quét.

Nếu request sai định dạng, server có thể bỏ qua hoặc gửi một lỗi ngắn theo chính sách. Việc im lặng có thể phù hợp hơn khi response sẽ tạo amplification hoặc khi packet có dấu hiệu giả mạo.

## 5. Rate limiting: giới hạn số request và response

Rate limiting giới hạn lượng công việc hoặc traffic mà một đối tượng có thể tạo ra trong một khoảng thời gian. Với UDP service, nên áp dụng nhiều lớp thay vì chỉ giới hạn theo một IP.

Các chiều giới hạn có thể gồm:

- IP nguồn hoặc prefix mạng.
- Session ID đã xác minh.
- Tài khoản hoặc API key đã xác thực.
- Loại thao tác hoặc endpoint.
- Địa chỉ đích hoặc nhóm tài nguyên đắt đỏ.
- Tổng lưu lượng của tiến trình và toàn cụm server.

### Vì sao không chỉ giới hạn theo IP?

Nhiều người dùng hợp lệ có thể nằm sau cùng một NAT và dùng chung một địa chỉ IP công khai. Một giới hạn quá thấp theo IP có thể chặn nhầm cả văn phòng, trường học hoặc mạng di động.

Ngược lại, kẻ tấn công có thể phân tán request qua nhiều IP. Vì vậy, giới hạn theo IP cần kết hợp quota toàn cục, giới hạn theo tài khoản/phiên đã xác minh, giới hạn theo loại thao tác và bảo vệ ở lớp mạng.

Prefix limit có thể giúp giảm việc né giới hạn bằng nhiều địa chỉ gần nhau, nhưng cần thận trọng với mạng di động, CGNAT và các mạng lớn có nhiều người dùng hợp lệ chung prefix.

## 6. Token bucket

Token bucket là thuật toán phổ biến để giới hạn tốc độ đồng thời cho phép burst ngắn.

Bucket có:

- **Capacity B:** số token tối đa có thể tích lũy.
- **Refill rate r:** số token được thêm mỗi giây.
- **Cost c:** số token một request hoặc response tiêu thụ.

Mỗi khi có request, server kiểm tra bucket. Nếu đủ token, trừ token và cho phép xử lý. Nếu không đủ, server từ chối, trì hoãn hoặc giảm mức phản hồi theo chính sách.

Số token tại thời điểm hiện tại có thể mô tả:

\[
tokens = \min(B,\ tokens_{old} + r \times \Delta t)
\]

Nếu một request tốn một token, bucket capacity 20 và refill rate 5 token/giây, client có thể gửi burst tối đa 20 request khi bucket đầy; sau đó tốc độ dài hạn trung bình không vượt khoảng 5 request/giây.

### Pseudocode token bucket

~~~text
allow_request(key, now):
    bucket = buckets[key]
    elapsed = max(0, now - bucket.last_update)

    bucket.tokens = min(
        CAPACITY,
        bucket.tokens + elapsed * REFILL_RATE
    )
    bucket.last_update = now

    if bucket.tokens < REQUEST_COST:
        return false

    bucket.tokens -= REQUEST_COST
    return true
~~~

Đây là pseudocode. Triển khai thật phải xử lý đồng thời an toàn khi nhiều worker cập nhật cùng bucket, đồng hồ monotonic, giới hạn số bucket và thu hồi bucket không còn hoạt động.

### Chi phí theo loại request

Không phải request nào cũng tốn tài nguyên như nhau. Tra cứu cache có thể rẻ, trong khi truy vấn cần tính toán hoặc truy cập database có thể đắt. Có thể đặt cost khác nhau theo loại request hoặc theo kích thước response dự kiến.

| Request | Cost minh họa |
|---|---:|
| Health check công khai, response nhỏ | 1 token |
| Tra cứu thông tin đã cache | 1 token |
| Truy vấn phức tạp | 5 token |
| Tạo báo cáo lớn | 10 token |

Các giá trị cần được hiệu chỉnh bằng benchmark và năng lực server. Không nên dùng một cost duy nhất nếu request có mức tiêu thụ CPU, I/O và băng thông rất khác nhau.

## 7. Giới hạn nhiều tầng và quota toàn cục

Rate limit theo từng client không bảo vệ được server nếu có hàng triệu client gửi ở mức thấp nhưng tổng tải vẫn quá lớn. Cần giới hạn ở nhiều tầng:

1. **Per-source:** giới hạn theo IP hoặc prefix để giảm flood từ một nguồn.
2. **Per-session:** giới hạn hành vi của một phiên đã xác minh.
3. **Per-account/API key:** áp dụng quota theo quyền sử dụng.
4. **Per-operation:** bảo vệ thao tác tốn CPU, database hoặc tạo response lớn.
5. **Global process:** giới hạn tổng request/response trên một tiến trình.
6. **Cluster/service:** giới hạn tổng tải trên nhiều instance.
7. **Network edge:** firewall, load balancer hoặc DDoS protection lọc traffic trước khi đến ứng dụng.

Nếu server có nhiều instance, bucket chỉ nằm trong bộ nhớ một tiến trình sẽ tạo giới hạn riêng cho từng instance. Tổng quota khi đó có thể tăng theo số instance. Nếu cần quota toàn cụm, dùng bộ đếm phân tán, gateway hoặc phân bổ quota theo instance. Bộ đếm phân tán phải cân bằng tính nhất quán, độ trễ và khả năng hoạt động khi kho quota gặp sự cố.

### Giới hạn concurrency và queue

Rate limit kiểm soát tốc độ đến; concurrency limit kiểm soát số công việc đang chạy cùng lúc. Queue limit kiểm soát số request chờ xử lý.

Một dịch vụ có thể áp dụng:

- Tối đa 100 request xử lý đồng thời cho một loại thao tác.
- Queue tối đa 500 request.
- Khi queue đầy, từ chối sớm thay vì tiếp tục giữ datagram trong bộ nhớ.
- Deadline cho mỗi request để công việc quá hạn được loại bỏ.
- Backpressure giữa socket receiver và worker pool.

Các con số chỉ là ví dụ. Cần xác định bằng đo tải và giới hạn tài nguyên thật.

## 8. Giới hạn response theo byte và amplification budget

Giới hạn request/giây chưa đủ nếu một request có thể tạo response rất lớn. Server cần kiểm soát cả số request lẫn số byte gửi ra.

Các biện pháp:

- Đặt response cap theo loại request.
- Với request chưa xác minh, chỉ gửi challenge nhỏ.
- Theo dõi tổng byte response theo IP, session, account và toàn dịch vụ.
- Giới hạn số bản ghi trả về; hỗ trợ pagination hoặc cursor.
- Yêu cầu client gửi request tiếp theo để lấy trang kế tiếp.
- Dùng compression chỉ khi có xác thực phù hợp và giới hạn kích thước sau giải nén.
- Không tạo response lớn hơn nhiều chỉ vì một trường input nhỏ do client cung cấp.

### Ngân sách amplification

Server có thể theo dõi:

\[
budget_{out} \leq \alpha \times bytes_{in}
\]

Trong đó alpha là hệ số được thiết kế theo giao thức và trạng thái xác minh. Với request chưa xác minh, có thể chọn alpha gần 1 hoặc thấp hơn, hoặc chỉ cho phép challenge có kích thước cố định nhỏ. Sau khi xác minh nguồn, ngân sách có thể được mở rộng theo quota và quyền.

Ngân sách phải tính theo byte thực tế gửi ra, bao gồm response được tạo từ nhiều datagram. Nếu chỉ kiểm tra từng packet riêng lẻ, client có thể gửi nhiều request nhỏ để vượt tổng giới hạn.

## 9. Congestion control và pacing cho UDP

Rate limiting chống lạm dụng và congestion control giải quyết hai vấn đề khác nhau.

- **Rate limiting** áp dụng chính sách cho client, account, operation hoặc dịch vụ.
- **Congestion control** điều chỉnh tốc độ gửi theo tình trạng mạng để tránh gây quá tải và chia sẻ tài nguyên công bằng.
- **Pacing** phân bố packet theo thời gian để tránh phát thành burst lớn.

Một UDP application gửi unicast qua Internet cần phản ứng với congestion. Nếu loss hoặc RTT tăng, sender có thể phải giảm tốc độ, giảm bitrate hoặc giảm số packet đang bay. Không nên phát ở tốc độ cố định cao rồi chỉ dựa vào socket send success.

Với ứng dụng media, có thể điều chỉnh bitrate và frame rate theo feedback. Với truyền dữ liệu tin cậy trên UDP, giao thức cần cơ chế congestion control và loss recovery đã được thiết kế kỹ. Nếu không muốn tự triển khai transport, cân nhắc QUIC hoặc giao thức chuẩn phù hợp.

### Pacing

Giả sử server được phép gửi 100 datagram trong một giây. Nếu gửi cả 100 datagram cùng lúc, burst có thể lấp đầy queue ở NIC hoặc router. Pacing dàn chúng theo thời gian, gần một datagram mỗi 10 ms trong ví dụ lý tưởng.

Pacing không tăng quota và không làm thay đổi tổng byte được phép gửi; nó giảm độ dồn của lưu lượng. Timer, scheduler và kích thước packet ảnh hưởng khoảng cách thực tế.

### Retry phải có backoff

Nếu client không nhận phản hồi, gửi lại ngay liên tục có thể tạo retry storm. Khi server quá tải, retry làm tải tăng thêm và khiến phục hồi chậm hơn.

Một chính sách retry nên có:

- Timeout dựa trên RTT hoặc đặc điểm dịch vụ.
- Exponential backoff hoặc backoff tăng dần.
- Random jitter để nhiều client không retry cùng lúc.
- Số lần retry tối đa.
- Deadline tổng cho request.
- Idempotency key hoặc request ID để chống xử lý lặp.
- Giới hạn tổng số request đang chờ ACK.

Không retry mọi datagram. Dữ liệu đã hết hạn, telemetry mới thay thế mẫu cũ hoặc media packet có thể được bỏ thay vì truyền lại.

## 10. Kích thước datagram và chi phí tài nguyên

Datagram quá lớn có thể bị IP fragmentation. Mất một fragment khiến toàn bộ datagram không được giao sau reassembly. Fragment còn có thể bị firewall/NAT xử lý không nhất quán và tiêu thụ bộ nhớ reassembly.

Giới hạn payload theo PMTU và tránh fragmentation là một phần của thiết kế an toàn. Với PMTU 1500 và header cơ bản:

- IPv4: UDP payload tối đa thường là 1472 byte (1500 - 20 - 8).
- IPv6: UDP payload tối đa thường là 1452 byte (1500 - 40 - 8).

Tunnel, IPv4 options hoặc IPv6 extension headers có thể làm payload tối đa nhỏ hơn. Đừng dùng một kích thước cố định cho mọi đường mạng nếu ứng dụng chạy qua VPN, mạng di động hoặc overlay.

Ngoài băng thông, mỗi datagram còn tiêu thụ:

- CPU để parse header và xác thực.
- Bộ nhớ socket receive queue.
- Entry trong session table hoặc duplicate cache.
- Worker slot và queue item.
- I/O database hoặc cache.
- Bộ nhớ reassembly nếu ứng dụng tự phân mảnh message.

Giới hạn số byte chưa đủ nếu một request nhỏ kích hoạt một phép tính rất đắt. Cần quota theo cost và giới hạn concurrency.

## 11. Thiết kế server UDP an toàn theo pipeline

Một pipeline xử lý có thể được sắp xếp để loại bỏ request rẻ trước khi thực hiện công việc đắt:

~~~text
UDP socket receive
       |
       v
Kiểm tra kích thước datagram và header tối thiểu
       |
       v
Rate limit sơ bộ theo nguồn / prefix
       |
       v
Parse cấu trúc, version, length và flags
       |
       v
Cookie / xác minh khả năng nhận phản hồi
       |
       v
Xác thực session / MAC / quyền thao tác
       |
       v
Quota theo session, account và operation
       |
       v
Giới hạn concurrency + queue
       |
       v
Xử lý request
       |
       v
Response cap + amplification budget
       |
       v
Pacing / egress rate limit
       |
       v
Gửi response
~~~

Thứ tự có thể thay đổi theo giao thức, nhưng nguyên tắc là tránh cấp tài nguyên lớn trước khi kiểm tra đầu vào và xác minh nguồn. Một số kiểm tra rẻ như kiểm tra datagram length và version cần thực hiện trước khi xác thực; không được parse sâu hoặc cấp phát lớn dựa trên length chưa kiểm tra.

### Không giữ trạng thái cho mọi nguồn chưa xác minh

Nếu mỗi HELLO tạo một session entry, kẻ tấn công có thể gửi hàng triệu HELLO với địa chỉ giả để làm cạn bộ nhớ. Cookie stateless giúp server kiểm tra khả năng nhận phản hồi mà không phải lưu trạng thái cho từng request ban đầu.

Sau khi client chứng minh được khả năng nhận challenge, server vẫn phải áp dụng quota tạo phiên và timeout. Xác minh nguồn không có nghĩa client được tin cậy vô hạn.

## 12. Ví dụ token bucket bằng Python

Ví dụ sau minh họa bucket theo một khóa client. Trong dịch vụ thực, nên kết hợp bucket theo nguồn với quota account, operation và global. Mã dưới đây tập trung vào thuật toán; nó chưa xử lý đồng thời hoặc lưu trữ phân tán.

~~~python
import time

class TokenBucket:
    def __init__(self, capacity: float, refill_per_second: float):
        self.capacity = capacity
        self.refill_rate = refill_per_second
        self.tokens = capacity
        self.updated_at = time.monotonic()

    def allow(self, cost: float = 1.0) -> bool:
        now = time.monotonic()
        elapsed = max(0.0, now - self.updated_at)

        self.tokens = min(
            self.capacity,
            self.tokens + elapsed * self.refill_rate
        )
        self.updated_at = now

        if cost > self.tokens:
            return False

        self.tokens -= cost
        return True

bucket = TokenBucket(capacity=20, refill_per_second=5)

if bucket.allow():
    handle_request()
else:
    drop_or_reply_with_small_busy_signal()
~~~

Các lưu ý khi đưa vào production:

- Dùng đồng hồ monotonic thay vì wall clock để tính elapsed time.
- Bảo vệ cập nhật bucket khi nhiều thread/worker dùng chung.
- Giới hạn số key trong bảng bucket và dọn key hết hạn.
- Không tạo bucket mới vô hạn theo mỗi source port ngẫu nhiên.
- Không gửi response lỗi lớn cho request bị rate limit.
- Dùng global limiter để bảo vệ server khi có nhiều nguồn cùng gửi.

## 13. Phản hồi khi bị rate limit

Server có vài lựa chọn khi request vượt giới hạn:

- **Drop im lặng:** không gửi response; phù hợp khi nguồn chưa xác minh hoặc phản hồi có thể bị reflection.
- **Busy/retry-after nhỏ:** gửi một response ngắn cho peer đã xác minh, kèm thời gian chờ.
- **Queue có giới hạn:** chỉ dùng khi request còn deadline và queue còn capacity.
- **Giảm chất lượng:** trả dữ liệu ít hơn, hạ bitrate hoặc bỏ phần không thiết yếu.
- **Từ chối theo quota:** trả mã lỗi ứng dụng gọn cho account/session đã xác thực.

Không nên để mỗi packet bị drop tạo một response lớn. Nếu client nhận được tín hiệu busy, client cần tôn trọng retry-after và dùng jitter; nếu không, phản hồi busy có thể kích hoạt một vòng retry storm mới.

### Tránh phản hồi vòng lặp

Nếu hai dịch vụ UDP cùng trả lời mọi packet lạ, chúng có thể tạo traffic qua lại không mong muốn. Quy tắc response cần giới hạn loại packet nào được trả lời. Không trả lỗi cho response packet, packet có cờ control không phù hợp hoặc packet không thuộc request hợp lệ theo giao thức.

## 14. Giám sát và cảnh báo

Rate limit có ích khi được quan sát. Nếu chỉ drop packet mà không ghi số liệu, khó phân biệt tấn công, client lỗi và quota quá thấp.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| UDP datagrams received/s | Tốc độ đầu vào |
| Requests accepted/rejected | Tỷ lệ request được xử lý |
| Responses sent/s và bytes/s | Tải egress và amplification |
| Amplification ratio | Tỷ lệ byte response/request |
| Cookie challenge issued/validated | Hiệu quả xác minh nguồn |
| Rate-limit drops theo tầng | Biết giới hạn nào đang kích hoạt |
| Queue depth và queue drops | Phát hiện worker quá tải |
| CPU time theo operation | Tìm request đắt |
| Socket receive drops | Phát hiện kernel/socket không theo kịp |
| Retry và timeout rate | Nhận biết retry storm hoặc lỗi đường truyền |
| Session creation/expiry | Phát hiện tạo phiên bất thường |
| Response p95/p99 | Theo dõi độ trễ xử lý |

Metric theo IP nguồn có thể tạo cardinality rất cao. Không đưa mọi IP vào label của hệ thống metrics vô hạn. Dùng histogram, top-N, sampling hoặc log có kiểm soát; bảo vệ dữ liệu định danh theo chính sách riêng tư.

### Phân biệt flood mạng với quá tải ứng dụng

- Nếu interface nhận nhiều packet nhưng ứng dụng không xử lý kịp, xem NIC drops, kernel counters và socket receive queue.
- Nếu packet vào ổn định nhưng CPU tăng ở một operation, xem chi phí parse, xác thực hoặc truy vấn.
- Nếu bytes out tăng mạnh so với bytes in, xem amplification và response policy.
- Nếu queue tăng và p99 latency tăng, giảm concurrency hoặc load shedding có thể cần thiết.
- Nếu retry tăng cùng lúc với timeout, kiểm tra backoff và feedback từ client.

## 15. Kiểm thử giới hạn trong môi trường an toàn

Kiểm thử nên mô phỏng hành vi hợp lệ và lỗi mà không tạo tải gây ảnh hưởng mạng dùng chung.

Các kịch bản:

1. Client hợp lệ gửi request trong quota và nhận response.
2. Request chưa xác minh chỉ nhận challenge nhỏ.
3. Cookie hợp lệ được trả lại và server mở quyền xử lý theo policy.
4. Cookie hết hạn hoặc sai endpoint bị từ chối.
5. Một nguồn vượt rate limit và không làm cạn queue.
6. Nhiều nguồn cùng gửi làm global limiter hoạt động.
7. Request đắt bị giới hạn concurrency.
8. Queue đầy dẫn đến load shedding có kiểm soát.
9. Client retry theo backoff và không tạo burst đồng bộ.
10. Response lớn bị giới hạn theo amplification budget.
11. Datagram malformed hoặc length bất hợp lệ bị loại bỏ trước khi cấp phát lớn.
12. Server restart hoặc key rotation không làm cookie/session cũ được chấp nhận ngoài thời hạn.

Có thể dùng công cụ tạo traffic trong lab, packet capture và bộ đếm hệ điều hành. Đặt giới hạn tốc độ thấp, chỉ kiểm thử trên host/mạng được phép và theo dõi ảnh hưởng đến dịch vụ khác.

### Kiểm tra bằng tcpdump và Wireshark

Capture lưu lượng UDP:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w udp-service.pcap 'udp'
~~~

Một số display filter hữu ích:

- udp — toàn bộ UDP.
- udp.port == 9000 — port dịch vụ ví dụ.
- udp.length > 1200 — datagram có UDP length lớn hơn 1200 byte.
- ip.src == 192.0.2.10 — nguồn ví dụ trong dải tài liệu.
- icmp hoặc icmpv6 — xem thông báo lỗi mạng liên quan.

Trong capture, so sánh kích thước request và response, tần suất, địa chỉ đích, thời điểm challenge/response và các burst egress. Packet capture không tự giải mã session hoặc cookie của giao thức tùy chỉnh nếu không có dissector.

## 16. Những nhầm lẫn thường gặp

- **“UDP checksum xác minh địa chỉ nguồn.”** Sai. Checksum phát hiện lỗi dữ liệu theo quy tắc giao thức, không xác thực danh tính người gửi.
- **“Chỉ cần rate limit theo IP.”** Sai. NAT có thể gom nhiều người dùng vào một IP và attacker có thể phân tán nguồn; cần quota nhiều tầng.
- **“Cookie chứng minh người dùng đã đăng nhập.”** Sai. Cookie challenge chỉ chứng minh khả năng nhận packet tại endpoint đã ràng buộc; xác thực ứng dụng vẫn cần thiết.
- **“Request nhỏ thì response lớn luôn an toàn.”** Sai. Response lớn trước khi xác minh nguồn có thể tạo amplification.
- **“Rate limiting thay thế congestion control.”** Sai. Rate limiting là chính sách quota; congestion control phản ứng với trạng thái mạng.
- **“Tăng queue giúp server chịu được mọi burst.”** Sai. Queue vô hạn làm tăng bộ nhớ và độ trễ; queue cần giới hạn và có load shedding.
- **“Drop packet là đủ chống quá tải.”** Sai. Nếu parse sâu, cấp phát hoặc truy vấn trước khi drop, tài nguyên đã bị tiêu tốn.
- **“Retry ngay giúp request thành công nhanh hơn.”** Sai. Retry đồng bộ có thể tạo storm và làm dịch vụ phục hồi chậm hơn.
- **“Pacing là giới hạn tổng request.”** Sai. Pacing dàn thời điểm gửi; quota/rate limiter mới giới hạn tổng tốc độ hoặc lượng công việc.
- **“Xác minh nguồn nghĩa là có thể gửi response không giới hạn.”** Sai. Vẫn cần quota, response cap, authentication và congestion control.

## 17. Tự kiểm tra

**Câu 1:** UDP reflection attack hoạt động như thế nào?

**Trả lời:** Attacker gửi request đến server UDP với địa chỉ nguồn giả là địa chỉ nạn nhân. Server phản hồi đến nạn nhân, biến server thành reflector.

**Câu 2:** Vì sao request nhỏ tạo response lớn là rủi ro?

**Trả lời:** Nó tạo amplification: attacker cần gửi ít byte nhưng có thể khiến server phát nhiều byte đến nạn nhân. Nhiều reflector có thể cộng dồn thành flood lớn.

**Câu 3:** Cookie challenge giúp xác minh điều gì?

**Trả lời:** Nó kiểm tra khả năng nhận packet tại địa chỉ/cổng mà client khai báo. Nó không tự xác thực danh tính người dùng hoặc quyền truy cập dữ liệu.

**Câu 4:** Vì sao nên giới hạn theo nhiều tầng thay vì chỉ theo IP?

**Trả lời:** Một IP có thể đại diện nhiều người dùng sau NAT, còn attacker có thể phân tán nguồn. Quota theo session/account/operation và global bảo vệ các phần khác nhau của dịch vụ.

**Câu 5:** Token bucket cho phép điều gì mà fixed interval limit khó biểu diễn hơn?

**Trả lời:** Nó cho phép burst ngắn đến capacity khi bucket có token, đồng thời giữ tốc độ trung bình dài hạn theo refill rate.

**Câu 6:** Rate limiting và congestion control khác nhau thế nào?

**Trả lời:** Rate limiting áp dụng quota hoặc chính sách sử dụng; congestion control điều chỉnh tốc độ truyền theo tình trạng mạng để tránh quá tải và chia sẻ tài nguyên.

## Ghi nhớ

Server UDP có thể phản hồi một datagram mà không có handshake vận chuyển, vì vậy cần đề phòng source spoofing, reflection và amplification. Hãy dùng cookie/challenge nhỏ để xác minh khả năng nhận phản hồi trước khi gửi dữ liệu lớn; giới hạn response theo byte và quota; áp dụng rate limit theo nguồn, phiên, tài khoản, operation và toàn dịch vụ. Token bucket kiểm soát burst và tốc độ trung bình, còn concurrency/queue limits bảo vệ CPU và bộ nhớ. Rate limiting không thay thế congestion control: UDP unicast qua Internet vẫn cần pacing và phản ứng với congestion. Retry phải có backoff, jitter, deadline và giới hạn lần thử. Theo dõi cả request, response, byte egress, amplification ratio, queue drops và latency để điều chỉnh chính sách bằng số liệu.

