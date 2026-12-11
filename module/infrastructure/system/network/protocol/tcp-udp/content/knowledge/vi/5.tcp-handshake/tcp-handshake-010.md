# TCP Fast Open: mục tiêu, điều kiện và giới hạn

Với TCP thông thường, client phải hoàn tất bắt tay ba bước trước khi gửi dữ liệu ứng dụng. Trên một đường truyền có độ trễ cao, client thường phải chờ ít nhất một vòng khứ hồi (RTT) sau khi gửi SYN mới có thể bắt đầu gửi yêu cầu. **TCP Fast Open (TFO)** giảm khoảng chờ này bằng cách cho phép client gửi một phần dữ liệu ứng dụng ngay trong SYN, khi client đã có cookie hợp lệ do server cấp.

TFO có thể giúp các giao dịch ngắn, thường xuyên lặp lại đến cùng một server tiết kiệm một RTT. Tuy nhiên, tính năng này cần được hỗ trợ ở cả hai đầu, cần cookie được cấp và chấp nhận, đồng thời yêu cầu ứng dụng xử lý an toàn dữ liệu có thể được gửi lại. TFO không thay thế TCP handshake và không tự cung cấp xác thực người dùng hay mã hóa.

Sau bài học, bạn có thể:

- Giải thích độ trễ mà TCP Fast Open hướng tới giảm.
- Mô tả quá trình yêu cầu cookie, nhận cookie và gửi dữ liệu trong SYN.
- Phân biệt kết nối TCP thông thường với kết nối dùng TFO.
- Nhận biết các điều kiện khiến TFO không được sử dụng hoặc phải fallback.
- Đánh giá nguy cơ replay và lựa chọn loại dữ liệu phù hợp để gửi sớm.
- Kiểm tra dấu hiệu TFO trong capture và cấu hình hệ điều hành.

## 1. Vấn đề về độ trễ của TCP handshake

Trong TCP thông thường, trình tự khái quát như sau:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: Kết nối TCP được thiết lập
    C->>S: Yêu cầu ứng dụng
    S->>C: Phản hồi ứng dụng
```

Client gửi SYN, chờ SYN-ACK, rồi gửi ACK. Sau khi handshake hoàn tất, client mới gửi yêu cầu ứng dụng theo cách thông thường. Với một giao dịch ngắn, thời gian chờ handshake có thể chiếm phần đáng kể tổng thời gian phản hồi, nhất là khi client và server ở xa nhau.

Ví dụ, một ứng dụng di động gửi một truy vấn nhỏ đến API. Nếu RTT giữa thiết bị và server là 80 ms, việc phải chờ handshake trước khi gửi truy vấn có thể thêm xấp xỉ một RTT vào thời gian bắt đầu giao dịch. TFO hướng tới cho phép client gửi truy vấn cùng SYN để server có thể bắt đầu xử lý sớm hơn.

TFO đặc biệt có ích với các giao dịch ngắn, lặp lại và có dữ liệu yêu cầu nhỏ. Nó thường mang lại ít lợi ích hơn cho kết nối dài, nơi chi phí handshake được chia đều trên lượng dữ liệu lớn, hoặc ứng dụng vốn phải thực hiện nhiều bước xác thực và trao đổi ở tầng trên.

## 2. Cách TCP Fast Open hoạt động

TFO sử dụng tùy chọn TCP Fast Open và một **cookie** do server cấp. Cookie cho phép server nhận diện rằng client đã từng liên hệ và có thể gửi dữ liệu sớm trong SYN ở lần kết nối sau.

### 2.1. Lần đầu: client yêu cầu cookie

Khi client chưa có cookie, nó có thể gửi SYN kèm tùy chọn TFO yêu cầu server cấp cookie. Ở lần này, client thường chưa gửi dữ liệu ứng dụng sớm vì chưa có cookie để server kiểm tra.

Nếu server hỗ trợ TFO và quyết định cấp cookie, SYN-ACK sẽ mang cookie trong tùy chọn TFO. Client lưu cookie để dùng cho lần kết nối tiếp theo đến server đó.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + yêu cầu TFO cookie
    S->>C: SYN-ACK + TFO cookie
    C->>S: ACK
    Note over C,S: Handshake hoàn tất; client lưu cookie
```

Server không nhất thiết phải cấp cookie trong mọi trường hợp. Nó có thể không hỗ trợ TFO, tắt tính năng, từ chối yêu cầu hoặc không gửi cookie do chính sách và trạng thái vận hành.

### 2.2. Lần sau: client gửi cookie và dữ liệu trong SYN

Khi client đã lưu cookie, nó có thể gửi SYN tiếp theo kèm cookie và dữ liệu ứng dụng sớm. Server kiểm tra cookie. Nếu cookie hợp lệ và chính sách cho phép, server có thể chấp nhận dữ liệu trong SYN, chuyển dữ liệu lên ứng dụng trước khi handshake hoàn tất và xử lý yêu cầu sớm hơn.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + cookie + dữ liệu yêu cầu
    Note over S: Kiểm tra cookie và xử lý dữ liệu sớm
    S->>C: SYN-ACK + ACK dữ liệu SYN (có thể kèm dữ liệu phản hồi)
    C->>S: ACK
    Note over C,S: Kết nối TCP ở trạng thái ESTABLISHED
```

Điểm quan trọng là dữ liệu ứng dụng được gửi cùng SYN, không phải chờ đến sau ACK thứ ba. Tùy triển khai và ứng dụng, server có thể xử lý yêu cầu sớm và gửi một phần phản hồi cùng SYN-ACK. Dữ liệu và xác nhận vẫn tuân theo số thứ tự TCP; SYN tiêu thụ một vị trí sequence number, còn các byte dữ liệu trong SYN chiếm các vị trí tiếp theo.

TFO không bỏ qua handshake. SYN, SYN-ACK và ACK vẫn cần được trao đổi để kết nối đạt trạng thái bình thường. TFO thay đổi thời điểm dữ liệu ứng dụng có thể được gửi và xử lý.

## 3. Cookie TFO có vai trò gì?

Cookie được server tạo và gửi cho client trong quá trình cấp cookie. Trong các triển khai chuẩn, cookie được tạo bằng cơ chế mật mã dựa trên bí mật phía server và thông tin địa chỉ client. Server có thể kiểm tra cookie khi client gửi lại mà không cần duy trì một phiên trạng thái riêng cho từng cookie đã cấp.

Cookie giúp server đánh giá rằng nguồn gửi đã nhận được thông tin từ server trước đó và giảm nguy cơ chấp nhận dữ liệu SYN từ một địa chỉ nguồn giả mạo. Nó là một cơ chế kiểm tra khả năng tiếp cận địa chỉ (reachability), không phải thông tin đăng nhập.

Cookie TFO:

- Được cấp bởi server và lưu ở client để dùng cho kết nối sau.
- Được gửi lại trong tùy chọn TCP Fast Open của SYN tiếp theo.
- Có thể bị từ chối nếu không hợp lệ, hết hiệu lực theo chính sách hoặc không còn phù hợp với bí mật hiện tại của server.
- Không chứng minh người dùng đã xác thực hoặc có quyền thực hiện thao tác nghiệp vụ.
- Không ngăn mọi hình thức phát lại dữ liệu (replay) của SYN.

Server có thể luân phiên bí mật dùng để tạo cookie. Khi bí mật thay đổi, cookie cũ có thể không còn được chấp nhận; client có thể cần thực hiện một kết nối thông thường để xin cookie mới.

## 4. So sánh TCP thường và TCP Fast Open

| Đặc điểm | TCP thông thường | TCP Fast Open |
|---|---|---|
| SYN đầu tiên | Chỉ khởi tạo kết nối và có thể mang TCP options | Có thể yêu cầu cấp TFO cookie |
| SYN ở lần kết nối sau | Thường không mang dữ liệu ứng dụng | Có thể mang cookie và dữ liệu ứng dụng sớm |
| Thời điểm server có thể xử lý yêu cầu | Sau khi kết nối được thiết lập và dữ liệu đến | Có thể xử lý dữ liệu SYN sau khi kiểm tra cookie, trước khi handshake hoàn tất |
| Handshake TCP | Ba bước | Vẫn cần ba bước |
| Tiềm năng giảm độ trễ | Không giảm RTT bắt đầu gửi dữ liệu theo cách thông thường | Có thể tiết kiệm khoảng một RTT cho dữ liệu gửi sớm |
| Điều kiện | TCP hoạt động bình thường | Hỗ trợ TFO, cookie hợp lệ, chính sách và đường truyền cho phép |
| Rủi ro ứng dụng | Xử lý yêu cầu theo luồng TCP thông thường | Cần xem xét replay và xử lý yêu cầu lặp an toàn |

Lợi ích thực tế phụ thuộc kích thước dữ liệu, RTT, tỉ lệ client có cookie, khả năng hỗ trợ của server và mạng trung gian. Không nên mặc định rằng bật TFO sẽ làm mọi kết nối nhanh hơn.

## 5. Điều kiện để TFO được sử dụng

Để dữ liệu trong SYN được chấp nhận, cần nhiều điều kiện phối hợp:

1. **Client hỗ trợ TFO:** ngăn xếp TCP và ứng dụng phải có khả năng yêu cầu hoặc sử dụng TFO.
2. **Client có cookie phù hợp:** client cần cookie đã nhận từ server cho đích tương ứng.
3. **Server hỗ trợ và bật TFO:** server cần bật tính năng và có thể xác minh cookie.
4. **Chính sách server cho phép dữ liệu sớm:** server có thể giới hạn lượng dữ liệu trong SYN hoặc từ chối xử lý sớm theo chính sách.
5. **Mạng trung gian chuyển tiếp tùy chọn và dữ liệu:** firewall, NAT hoặc thiết bị kiểm tra gói không được làm hỏng hay loại bỏ lưu lượng TFO.
6. **Ứng dụng chấp nhận ngữ nghĩa gửi sớm:** thao tác được gửi trong SYN phải an toàn nếu có khả năng bị gửi lại.

Nếu một điều kiện không thỏa, kết nối có thể quay về hành vi TCP thông thường. TFO là tối ưu hóa tùy chọn; ứng dụng không nên phụ thuộc vào nó để bảo đảm tính đúng đắn của giao dịch.

## 6. Fallback và tương thích với thiết bị mạng

Một số firewall, NAT, load balancer hoặc hệ thống kiểm tra gói cũ có thể không xử lý đúng tùy chọn TFO hoặc dữ liệu đi kèm SYN. Một số thiết bị chỉ cho phép SYN có định dạng quen thuộc, hoặc có thể loại bỏ SYN mang payload. Điều này khiến client không nhận được phản hồi như mong đợi.

Ngăn xếp TCP có thể phát hiện tình huống TFO không hoạt động và thử lại bằng SYN thông thường, không kèm dữ liệu sớm. Cách phát hiện và fallback phụ thuộc hệ điều hành và phiên bản triển khai. Một số hệ thống cũng ghi nhận đường truyền hoặc peer có vấn đề để hạn chế thử TFO lặp lại.

Fallback giúp duy trì khả năng kết nối, nhưng có thể làm lần thử đầu tiên chậm hơn do phải chờ timeout hoặc retransmission trước khi gửi lại theo cách thường. Khi chẩn đoán, cần xem cả gói SYN đầu, lần retransmission và handshake sau đó để biết kết nối đã chuyển sang chế độ thường hay chưa.

Không nên kết luận TFO bị từ chối chỉ vì capture không thấy dữ liệu trong SYN. Client có thể chưa có cookie, ứng dụng chưa yêu cầu TFO, server chưa cấp cookie hoặc chính sách hệ điều hành không cho phép.

## 7. Rủi ro replay và yêu cầu thiết kế ứng dụng

Điểm cần chú ý nhất khi dùng TFO là dữ liệu trong SYN có thể được phát lại. TCP handshake chưa hoàn tất khi server nhận dữ liệu sớm. Một kẻ trung gian hoặc tình huống mạng có thể khiến SYN được gửi lại; server cũng có thể nhận một bản sao của yêu cầu sớm. Cookie giúp kiểm tra khả năng tiếp cận địa chỉ nguồn, nhưng không cung cấp bảo đảm rằng payload chỉ được xử lý đúng một lần.

Vì vậy, ứng dụng chỉ nên gửi sớm những yêu cầu có thể xử lý an toàn khi lặp lại. Ví dụ:

- **Thường phù hợp hơn:** truy vấn đọc dữ liệu, yêu cầu lấy trạng thái hoặc thao tác không tạo thay đổi nếu được thực hiện nhiều lần.
- **Cần thiết kế cẩn thận:** cập nhật cấu hình, tạo tài nguyên, gửi biểu mẫu hoặc thao tác có thể gây tác động nếu chạy lặp.
- **Không nên gửi sớm nếu chưa có bảo vệ phù hợp:** chuyển tiền, đặt hàng, ghi nhận thanh toán, cấp quyền hoặc thao tác không thể lặp an toàn.

Nếu muốn tối ưu một thao tác có tác động, ứng dụng cần cơ chế chống xử lý trùng ở tầng nghiệp vụ, chẳng hạn:

- Khóa idempotency duy nhất cho mỗi yêu cầu logic.
- Lưu trạng thái xử lý theo mã yêu cầu và trả lại kết quả cũ khi nhận bản sao.
- Kiểm tra quyền và điều kiện nghiệp vụ trước khi thực hiện thay đổi.
- Không coi cookie TFO hoặc địa chỉ IP nguồn là bằng chứng xác thực người dùng.

Ngay cả với yêu cầu đọc, server vẫn nên giới hạn kích thước dữ liệu sớm, kiểm tra cú pháp và tránh thực hiện công việc tốn tài nguyên trước khi có trạng thái kết nối phù hợp. TFO là tối ưu hóa vận chuyển, không phải ranh giới bảo mật cho ứng dụng.

## 8. TFO và TLS 1.3 0-RTT là hai cơ chế khác nhau

TCP Fast Open hoạt động ở tầng TCP. Nó cho phép dữ liệu TCP được mang trong SYN và có thể được chuyển lên tầng trên sớm khi server chấp nhận.

TLS 1.3 0-RTT (early data) hoạt động ở tầng TLS. Nó cho phép client đã có thông tin phiên phù hợp gửi một phần dữ liệu ứng dụng được bảo vệ bằng khóa early-data trong giai đoạn bắt tay TLS, trước khi handshake TLS hoàn tất.

Hai cơ chế giải quyết độ trễ ở hai tầng khác nhau:

| Cơ chế | Tầng | Điều kiện chính | Rủi ro cần lưu ý |
|---|---|---|---|
| TCP Fast Open | TCP / vận chuyển | TFO được hỗ trợ và client có cookie phù hợp | Payload SYN có thể bị replay; cần xử lý lặp an toàn |
| TLS 1.3 0-RTT | TLS / bảo mật | Có trạng thái phiên hoặc PSK phù hợp và server cho phép early data | Early data có nguy cơ replay; ứng dụng cần giới hạn thao tác |

TFO không thay thế TLS, không tự mã hóa payload và không xác thực người dùng. TLS 0-RTT cũng không thay thế TCP handshake khi chạy trên TCP. Hai cơ chế có thể được triển khai độc lập; khi kết hợp, cần hiểu rõ cả hai lớp và chính sách replay của từng lớp.

## 9. Quan sát TFO bằng công cụ

### 9.1. Kiểm tra cấu hình trên Linux

Trên Linux, có thể xem trạng thái hỗ trợ TFO của kernel bằng:

```bash
sysctl net.ipv4.tcp_fastopen
```

Giá trị là bitmask biểu thị các vai trò hoặc chế độ được hỗ trợ theo kernel. Ý nghĩa cụ thể của từng bit phụ thuộc phiên bản Linux; hãy đối chiếu tài liệu của kernel đang chạy trước khi thay đổi. Việc có TFO trong cấu hình hệ thống chưa chứng minh ứng dụng đang sử dụng nó.

Ứng dụng cũng cần dùng API socket phù hợp để yêu cầu TFO ở phía client hoặc server. Cách bật và sử dụng API khác nhau giữa hệ điều hành và framework. Không nên thay đổi cấu hình hệ thống trên máy sản xuất chỉ dựa vào một giá trị tìm được trong ví dụ.

### 9.2. Quan sát trong Wireshark

Trong Wireshark, chọn SYN hoặc SYN-ACK rồi mở phần TCP Options. Tìm tùy chọn **TCP Fast Open** và kiểm tra:

- SYN đầu tiên có yêu cầu cấp cookie hay không.
- SYN-ACK có trả cookie hay không.
- SYN ở lần kết nối tiếp theo có gửi lại cookie và payload hay không.
- Server có ACK dữ liệu được mang trong SYN hay không.
- Kết nối có retransmission hoặc fallback sang SYN thông thường không.

Có thể bắt đầu bằng display filter tổng quát:

```text
tcp.flags.syn == 1
```

Sau đó xem TCP Options và chiều dài payload trong Packet Details. Tên trường filter dành riêng cho TFO có thể khác theo phiên bản Wireshark; dùng bộ lọc trường do chính Wireshark gợi ý nếu muốn lọc chính xác tùy chọn này.

### 9.3. Dùng tcpdump để lưu capture

```bash
# Bắt SYN và SYN-ACK đến dịch vụ TCP port 443
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-syn|tcp-ack) != 0)'

# Lưu toàn bộ luồng để kiểm tra TCP options và payload
sudo tcpdump -nn -i any 'host 198.51.100.10 and tcp port 443' -s 0 -w tfo-check.pcap
```

Mở tệp `tfo-check.pcap` bằng Wireshark để kiểm tra tùy chọn và payload. Capture ở một điểm có thể không thấy toàn bộ hành vi do offload, NAT hoặc vị trí bắt gói; khi cần, hãy so sánh capture ở client và server.

## 10. Khi nào nên cân nhắc TFO?

TFO có thể phù hợp khi ứng dụng thường xuyên tạo kết nối mới đến cùng một server, yêu cầu nhỏ và có thể xử lý an toàn nếu được lặp lại. Ví dụ là truy vấn đọc trạng thái hoặc yêu cầu lấy dữ liệu không làm thay đổi trạng thái hệ thống.

Trước khi triển khai, cần xem xét:

1. Tỉ lệ client có cookie và số lần kết nối lặp lại đến cùng server.
2. RTT hiện tại và phần thời gian handshake trong tổng thời gian phản hồi.
3. Khả năng hỗ trợ của hệ điều hành, thư viện socket, server và thiết bị trung gian.
4. Loại yêu cầu được phép gửi sớm và khả năng chống xử lý trùng ở tầng ứng dụng.
5. Cách giám sát fallback, retransmission, lỗi kết nối và hiệu quả thực tế.

TFO có thể không đem lại lợi ích rõ rệt nếu client ít khi quay lại, cookie thường xuyên không hợp lệ, kết nối được tái sử dụng lâu dài hoặc độ trễ chủ yếu nằm ở xử lý ứng dụng. Cần đo trên lưu lượng thực tế và triển khai có kiểm soát.

## 11. Quy trình khoanh vùng khi TFO không hoạt động

Khi kỳ vọng dữ liệu được gửi sớm nhưng capture cho thấy handshake TCP thông thường, hãy kiểm tra theo trình tự:

1. **Xác nhận client có yêu cầu TFO:** xem SYN đầu tiên có tùy chọn yêu cầu cookie hay không.
2. **Kiểm tra việc cấp cookie:** server có gửi cookie trong SYN-ACK không; nếu không, kiểm tra hỗ trợ và chính sách server.
3. **Kiểm tra lần kết nối tiếp theo:** client có gửi lại cookie trong SYN và có payload sớm hay không.
4. **Kiểm tra phía server:** cookie có được chấp nhận không, server có nhận dữ liệu sớm và chuyển lên ứng dụng không.
5. **Kiểm tra thiết bị trung gian:** đối chiếu capture hai phía để xem SYN có payload bị loại bỏ hoặc thay đổi trên đường truyền không.
6. **Quan sát fallback:** kiểm tra retransmission và SYN tiếp theo để xác định ngăn xếp TCP có chuyển sang kết nối thông thường không.
7. **Đánh giá ứng dụng:** xác nhận yêu cầu sớm có thể được xử lý lặp an toàn và có cơ chế idempotency nếu cần.

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| SYN yêu cầu cookie nhưng SYN-ACK không trả cookie | Server không hỗ trợ, TFO bị tắt hoặc chính sách không cấp cookie |
| Client có cookie nhưng SYN tiếp theo không mang cookie | Ứng dụng hoặc ngăn xếp TCP không yêu cầu TFO cho kết nối này |
| SYN có cookie và payload nhưng server không ACK phần dữ liệu | Cookie bị từ chối, server không chấp nhận early data hoặc thiết bị trung gian can thiệp |
| Có retransmission rồi handshake thường thành công | Có thể đã xảy ra fallback; cần kiểm tra đường truyền và hỗ trợ TFO |
| TFO hoạt động nhưng yêu cầu bị xử lý hai lần | Kiểm tra replay, retry và cơ chế idempotency của ứng dụng |

## 12. Những nhầm lẫn thường gặp

- **“TCP Fast Open bỏ qua ba bước handshake.”** TFO vẫn cần SYN, SYN-ACK và ACK; nó cho phép gửi dữ liệu sớm trong SYN.
- **“Có cookie nghĩa là client đã đăng nhập.”** Cookie TFO hỗ trợ kiểm tra khả năng tiếp cận địa chỉ nguồn, không xác thực người dùng.
- **“Cookie ngăn mọi replay.”** Cookie không bảo đảm payload SYN chỉ được xử lý một lần.
- **“Mọi dữ liệu ứng dụng đều nên gửi trong SYN.”** Chỉ nên gửi sớm dữ liệu có thể xử lý an toàn khi bị lặp lại và trong giới hạn được phép.
- **“Bật TFO ở kernel là mọi ứng dụng tự dùng.”** Ứng dụng và API socket phải yêu cầu tính năng; server và đường truyền cũng phải hỗ trợ.
- **“TFO thay thế TLS 0-RTT.”** TFO hoạt động ở TCP; TLS 0-RTT hoạt động ở tầng TLS và có điều kiện riêng.
- **“Không thấy payload trong SYN chứng minh mạng chặn TFO.”** Client có thể chưa có cookie hoặc ứng dụng chưa yêu cầu gửi sớm.

## 13. Ghi nhớ

TCP Fast Open giảm thời gian chờ gửi dữ liệu bằng cách cho phép client có cookie hợp lệ mang dữ liệu ứng dụng trong SYN. Server kiểm tra cookie và có thể chuyển dữ liệu lên ứng dụng trước khi handshake hoàn tất. Lần đầu thường dùng để yêu cầu và nhận cookie; các lần sau mới có thể gửi dữ liệu sớm.

TFO vẫn giữ handshake TCP và có thể fallback về cách kết nối thông thường khi không được hỗ trợ hoặc không hoạt động. Cookie không phải thông tin xác thực và không loại bỏ nguy cơ replay. Chỉ dùng TFO cho yêu cầu phù hợp, thiết kế idempotency cho thao tác có tác động, rồi xác minh hiệu quả bằng capture và số liệu độ trễ thực tế.
