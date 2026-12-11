# Giả mạo RST, chèn dữ liệu và ý nghĩa số thứ tự

TCP dùng số thứ tự (sequence number) và số xác nhận (acknowledgment number) để sắp xếp luồng byte, phát hiện dữ liệu bị lặp và xác định phần dữ liệu đã nhận. Những trường này giúp TCP truyền dữ liệu tin cậy, nhưng bản thân chúng không phải cơ chế xác thực danh tính peer. Nếu kẻ tấn công có thể quan sát lưu lượng hoặc đoán đủ thông tin về một kết nối, họ có thể tìm cách giả mạo segment TCP, chẳng hạn gửi RST để làm gián đoạn kết nối hoặc chèn dữ liệu vào một luồng không được bảo vệ ở tầng ứng dụng.

Rủi ro phụ thuộc vị trí của kẻ tấn công, khả năng quan sát sequence number, chất lượng ngẫu nhiên của initial sequence number, cửa sổ nhận và các biện pháp bảo vệ của hệ điều hành. Một kẻ tấn công trên đường truyền có lợi thế lớn vì có thể quan sát và can thiệp packet; một kẻ tấn công ngoài đường truyền phải suy đoán thông tin khó biết hơn. TLS bảo vệ tính toàn vẹn và bí mật của dữ liệu ứng dụng, nhưng không ngăn được mọi hình thức làm gián đoạn TCP connection.

Bài học này giải thích ý nghĩa sequence/acknowledgment number, cách TCP nhận diện segment hợp lệ, khác biệt giữa giả mạo RST và chèn payload, vai trò của RFC 5961, TLS và cơ chế xác thực TCP, cùng cách quan sát dấu hiệu tấn công bằng packet capture và log.

## 1. Sequence number và acknowledgment number

TCP cung cấp một luồng byte có thứ tự. Mỗi byte trong luồng được gán một vị trí trong không gian sequence number 32 bit. Sequence number trong header của một segment chỉ vị trí của byte dữ liệu đầu tiên trong segment đó. Nếu segment không mang payload, ý nghĩa sequence number còn phụ thuộc cờ điều khiển như SYN hoặc FIN, vì các cờ này cũng tiêu thụ một vị trí sequence space.

Acknowledgment number thường biểu thị byte tiếp theo mà bên gửi ACK đang mong đợi nhận. Ví dụ, nếu receiver đã nhận liên tục mọi byte đến vị trí 1049, nó có thể gửi ACK 1050 để báo rằng byte tiếp theo cần là 1050.

~~~text
Sender                                      Receiver
  |                                            |
  |--- SEQ=1000, payload 100 bytes ----------->|
  |                                            |
  |<---------------- ACK=1100 -----------------|
  |                                            |
  |--- SEQ=1100, payload 50 bytes ------------>|
  |                                            |
  |<---------------- ACK=1150 -----------------|
  |                                            |
~~~

Số thứ tự tăng theo số byte, không phải tăng một đơn vị cho mỗi packet. Nếu một segment mang 1.000 byte bắt đầu tại SEQ 5.000, byte kế tiếp trong luồng có sequence 6.000. Khi số thứ tự vượt giới hạn 32 bit, nó quay vòng theo modulo \(2^{32}\); TCP có quy tắc so sánh sequence trong không gian vòng này.

### Initial Sequence Number

Khi bắt đầu kết nối, mỗi phía chọn một Initial Sequence Number (ISN) riêng. SYN mang ISN của phía gửi; SYN-ACK mang ISN của phía còn lại và ACK xác nhận ISN đầu tiên cộng một. Việc chọn ISN khó đoán giúp giảm khả năng một bên ngoài kết nối giả mạo segment phù hợp với một connection tuple đang tồn tại.

ISN không phải mật khẩu hay khóa mật mã. Nó chỉ là một phần của cơ chế quản lý luồng và chống một số dạng đoán sequence. Khi kẻ tấn công quan sát được lưu lượng trên đường truyền, việc sequence number khó đoán trước đó không còn là hàng rào đủ mạnh.

### Bốn thành phần nhận diện một TCP connection

Một kết nối TCP thông thường được nhận diện bằng bộ bốn:

- Địa chỉ IP nguồn.
- Port nguồn.
- Địa chỉ IP đích.
- Port đích.

Giao thức TCP xác định loại transport. Một segment giả mạo cần khớp đúng connection tuple và vượt qua các kiểm tra trạng thái, sequence, acknowledgment, checksum và cửa sổ của stack nhận. Chỉ biết port dịch vụ là không đủ để tạo một segment hợp lệ cho một kết nối cụ thể.

## 2. TCP kiểm tra segment đến như thế nào?

Khi nhận segment, TCP stack kiểm tra nhiều điều kiện trước khi đưa payload lên ứng dụng hoặc thay đổi trạng thái kết nối:

1. Header và checksum có hợp lệ không?
2. Segment có thuộc đúng connection tuple đang tồn tại không?
3. Sequence number có nằm trong phạm vi được chấp nhận theo trạng thái và receive window không?
4. Acknowledgment number có hợp lệ so với dữ liệu đã gửi không?
5. Các cờ điều khiển có hợp lệ trong trạng thái hiện tại không?
6. Segment có chứa byte mới, byte trùng, byte đến sai thứ tự hoặc dữ liệu ngoài cửa sổ không?

Receive window giới hạn phần sequence space mà receiver sẵn sàng nhận. Segment đến ngoài phạm vi được chấp nhận có thể bị bỏ hoặc gây phản hồi theo quy tắc TCP. Segment đến sai thứ tự nhưng vẫn nằm trong cửa sổ có thể được giữ trong buffer cho đến khi khoảng trống được lấp.

Những kiểm tra này giảm khả năng segment ngẫu nhiên làm hỏng kết nối. Tuy nhiên, chúng không phải xác thực mật mã. Nếu kẻ tấn công biết hoặc suy đoán được tuple, sequence number, acknowledgment number và trạng thái liên quan, một segment giả mạo có thể trông hợp lệ với stack nhận.

### Sequence number không phải chữ ký

Sequence number trả lời câu hỏi “byte này ở vị trí nào trong luồng?”, không trả lời “ai đã tạo segment?”. TCP checksum phát hiện một số lỗi truyền dữ liệu, nhưng không phải message authentication code. Kẻ tấn công chủ động tạo packet có thể tính lại checksum.

Muốn xác thực peer hoặc bảo vệ nội dung trước sửa đổi, cần cơ chế mật mã ở tầng phù hợp, chẳng hạn TLS cho giao thức ứng dụng, IPsec cho lưu lượng IP hoặc TCP-AO cho những môi trường TCP được hỗ trợ.

## 3. Giả mạo TCP RST

RST (reset) là cờ TCP dùng để từ chối hoặc hủy một kết nối trong những tình huống giao thức xác định. Khi stack nhận một RST hợp lệ cho kết nối đang tồn tại, nó có thể chuyển kết nối sang trạng thái đóng/reset và báo lỗi cho ứng dụng. Ứng dụng thường thấy lỗi như connection reset hoặc một lỗi I/O tương đương.

Giả mạo RST xảy ra khi một bên không phải endpoint hợp lệ gửi segment có cờ RST nhưng giả danh một endpoint của kết nối. Nếu segment vượt qua các kiểm tra của TCP stack, nó có thể làm kết nối bị đóng đột ngột.

~~~text
Client                 Mạng                 Server
  |                      |                     |
  |<========== TCP connection đang mở ========>|
  |                      |                     |
  |              RST giả mạo                  |
  |<-------------------------------------------|
  |                      |                     |
  |  Stack có thể reset connection nếu RST     |
  |  vượt qua kiểm tra trạng thái/sequence     |
  |                      |                     |
  |  Ứng dụng nhận lỗi kết nối                 |
~~~

Hệ quả thường là mất tính sẵn sàng của connection:

- Request đang truyền có thể thất bại.
- Response chưa đọc hết có thể bị mất ở phía ứng dụng.
- Connection pool có thể loại bỏ socket.
- Client phải tạo connection mới.
- Nếu request đã được server xử lý nhưng response bị mất, client có thể không biết nghiệp vụ đã hoàn tất hay chưa.

TCP không thể tự quyết định request ứng dụng có thể retry an toàn hay không. Với thao tác có tác dụng phụ, ứng dụng cần request ID hoặc idempotency key để tránh thực hiện hai lần.

## 4. Vì sao sequence number quan trọng với RST?

Một RST không được chấp nhận chỉ vì nó có đúng địa chỉ nguồn và port. TCP stack còn kiểm tra sequence number theo trạng thái connection và quy tắc triển khai.

Các stack TCP cũ hơn thường có cách xử lý RST dựa trên việc sequence number có nằm trong receive window hay không. Một số tình huống trong cửa sổ có thể khiến RST được chấp nhận dù sequence không trùng chính xác byte tiếp theo mà receiver đang mong đợi. Điều này tạo cơ hội cho một số dạng tấn công blind/off-path nếu kẻ tấn công đoán được đủ thông tin.

RFC 5961 tăng cường xử lý các segment có khả năng gây thay đổi trạng thái, bao gồm RST. Với cách xử lý được mô tả trong RFC này, RST có sequence number khớp chính xác RCV.NXT có thể được chấp nhận; RST nằm trong cửa sổ nhưng không khớp chính xác có thể dẫn đến challenge ACK thay vì reset ngay. RST ngoài cửa sổ bị xử lý theo quy tắc tương ứng.

~~~text
RST đến cho một connection
          |
          v
Kiểm tra tuple và trạng thái TCP
          |
          v
Kiểm tra sequence number
          |
    +-----+------------------+
    |                        |
Khớp điều kiện          Trong cửa sổ nhưng
chấp nhận theo stack    không khớp chính xác
    |                        |
    v                        v
Reset theo quy tắc       Challenge ACK / từ chối
RFC và trạng thái        theo triển khai
~~~

Challenge ACK là phản hồi kiểm tra trạng thái, không phải một cơ chế mã hóa hoặc xác thực đầy đủ. Nó làm khó một số dạng giả mạo ngoài đường truyền vì kẻ tấn công phải đoán chính xác hơn, nhưng không ngăn được kẻ đang quan sát hoặc kiểm soát đường truyền. Chi tiết triển khai và giới hạn tốc độ challenge ACK phụ thuộc hệ điều hành.

## 5. Tấn công ngoài đường truyền và trên đường truyền

### Kẻ tấn công ngoài đường truyền (off-path)

Kẻ tấn công không quan sát trực tiếp packet giữa hai endpoint. Họ phải suy đoán hoặc thu thập thông tin về:

- Địa chỉ và port của hai đầu.
- Sequence number hiện tại.
- Acknowledgment number và receive window.
- Trạng thái connection tại thời điểm gửi segment giả.

ISN khó đoán, kiểm tra sequence chặt hơn và challenge ACK làm giảm khả năng thành công của một số tấn công blind. Tuy vậy, rò rỉ thông tin qua side channel, cấu hình yếu hoặc triển khai cũ có thể làm giảm độ khó.

### Kẻ tấn công trên đường truyền (on-path)

Kẻ tấn công có khả năng quan sát hoặc sửa packet trên đường truyền, chẳng hạn qua một mạng bị xâm nhập hoặc thiết bị trung gian độc hại. Họ có thể thấy sequence/acknowledgment number thực tế và can thiệp packet dễ hơn nhiều so với kẻ ngoài đường truyền.

Trong trường hợp này, tính khó đoán của ISN không đủ để bảo vệ kết nối. Cần xác thực và bảo vệ toàn vẹn bằng mật mã, đồng thời bảo vệ hạ tầng mạng và đường truyền.

### So sánh

| Khía cạnh | Off-path | On-path |
|---|---|---|
| Quan sát packet hợp lệ | Không trực tiếp | Có thể |
| Biết sequence/ACK hiện tại | Phải đoán hoặc suy ra | Có thể đọc từ packet |
| Giả mạo RST | Khó hơn, phụ thuộc khả năng dự đoán | Dễ hơn nếu có thể can thiệp đường truyền |
| Chèn payload | Phải vượt qua kiểm tra sequence/window và các cơ chế bảo vệ | Có thể can thiệp luồng, nhưng TLS vẫn bảo vệ tính toàn vẹn payload |
| Biện pháp quan trọng | ISN khó đoán, RFC 5961, chống spoofing, xác thực mật mã | TLS/IPsec/TCP-AO, bảo vệ mạng và endpoint |

## 6. Chèn dữ liệu vào TCP stream

Chèn dữ liệu là cố đưa byte do kẻ tấn công tạo vào luồng mà ứng dụng nhận. TCP chỉ cung cấp luồng byte; nó không biết byte đó là lệnh, nội dung trang web hay bản ghi giao dịch. Nếu một segment có sequence/acknowledgment phù hợp và được stack chấp nhận, payload có thể được đưa vào luồng theo quy tắc TCP.

Mức độ ảnh hưởng phụ thuộc ứng dụng:

- Với giao thức plaintext không xác thực, payload bị chèn có thể bị ứng dụng hiểu như dữ liệu thật.
- Với giao thức có framing, byte chèn có thể làm lệch ranh giới message hoặc khiến parser lỗi.
- Với giao thức có xác thực mật mã như TLS, payload giả không có khóa hợp lệ sẽ không tạo được record hợp lệ; ứng dụng TLS có thể báo lỗi integrity và đóng phiên.
- Kẻ tấn công trên đường truyền vẫn có thể sửa, drop hoặc reorder packet để gây gián đoạn, dù không thể tạo nội dung TLS hợp lệ.

### Vì sao TCP checksum không chống chèn dữ liệu có chủ đích?

TCP checksum được thiết kế để phát hiện lỗi ngẫu nhiên trong quá trình truyền, không phải để xác thực nguồn. Người tạo packet có thể tính checksum phù hợp với header và payload do họ tạo. Vì vậy, checksum không thay thế MAC hoặc chữ ký mật mã.

### TCP stream không giữ ranh giới message

Nếu ứng dụng đọc TCP stream bằng read/recv, một lần đọc có thể nhận một phần message, nhiều message hoặc phần dữ liệu ghép từ nhiều lần ghi. Nếu dữ liệu bị chèn vào luồng plaintext, parser có thể diễn giải sai nếu giao thức không có framing và xác thực rõ ràng.

Thiết kế ứng dụng nên có:

- Framing rõ ràng: độ dài, delimiter có escape hoặc định dạng record.
- Xác thực thông điệp hoặc bảo vệ toàn bộ stream bằng TLS.
- Kiểm tra độ dài, loại message và trạng thái phiên.
- Giới hạn kích thước để tránh parser và buffer exhaustion.
- Không thực thi lệnh hoặc cập nhật trạng thái chỉ dựa trên dữ liệu chưa xác thực.

## 7. TLS bảo vệ gì và không bảo vệ gì?

TLS cung cấp mã hóa, xác thực peer theo cấu hình chứng chỉ/khóa và tính toàn vẹn của record ứng dụng. Khi được cấu hình đúng, một bên không có khóa phiên không thể tự tạo payload TLS hợp lệ để ứng dụng nhận như dữ liệu thật.

TLS không biến TCP thành giao thức chống gián đoạn:

- Kẻ tấn công vẫn có thể drop packet hoặc làm tăng latency.
- RST giả mạo có thể làm connection bị reset nếu TCP stack chấp nhận nó.
- Kẻ tấn công có thể cắt kết nối hoặc làm handshake thất bại.
- TLS không bảo vệ khỏi endpoint bị xâm nhập hoặc ứng dụng xác thực chứng chỉ sai.

Vì vậy, TLS chủ yếu bảo vệ nội dung và danh tính peer ở tầng bảo mật. Tính sẵn sàng vẫn cần timeout, retry an toàn, redundancy, network filtering và giám sát.

### Không tắt xác minh chứng chỉ

Nếu client chấp nhận mọi chứng chỉ hoặc bỏ qua hostname verification, TLS có thể mất khả năng xác thực server. Mã hóa khi đó không đủ để ngăn một trung gian giả làm endpoint. Dùng trust store phù hợp, xác minh hostname và quản lý certificate rotation.

### Bảo vệ ở tầng TCP: TCP-AO và TCP MD5

Trong một số môi trường cần bảo vệ chính TCP segment, có các cơ chế xác thực:

- **TCP-AO (TCP Authentication Option, RFC 5925):** cung cấp xác thực cho segment TCP giữa các peer được cấu hình khóa; có cơ chế quản lý key và hỗ trợ thay đổi khóa theo thiết kế.
- **TCP MD5 Signature (RFC 2385):** cơ chế cũ từng được dùng rộng rãi cho một số phiên BGP; hiện được xem là giải pháp legacy khi hệ thống chưa chuyển sang lựa chọn mới hơn.

Các cơ chế này không phổ biến cho mọi kết nối ứng dụng và cần hỗ trợ từ cả hai endpoint cùng cấu hình khóa phù hợp. Chúng không thay TLS khi cần mã hóa nội dung ứng dụng.

## 8. IPsec và bảo vệ đường truyền

IPsec có thể bảo vệ lưu lượng ở tầng IP. ESP có thể cung cấp mã hóa và xác thực toàn vẹn theo chế độ và thuật toán được cấu hình; AH tập trung vào xác thực/toàn vẹn header và payload IP nhưng không mã hóa nội dung. Cấu hình IPsec phù hợp có thể bảo vệ TCP/UDP giữa các host hoặc gateway.

IPsec đặc biệt hữu ích khi cần bảo vệ nhiều ứng dụng mà không sửa từng giao thức. Tuy nhiên, triển khai cần quản lý khóa, chính sách selector, route, NAT traversal và khả năng tương thích. Một tunnel IPsec không tự sửa lỗi ứng dụng, không loại bỏ DoS và không thay thế xác thực ở endpoint.

## 9. Chống giả mạo địa chỉ nguồn và lọc mạng

Một số dạng tấn công ngoài đường truyền dựa vào khả năng gửi packet với địa chỉ nguồn giả. Mạng có thể giảm cơ hội này bằng ingress/egress filtering:

- Router hoặc mạng truy cập chỉ cho phép source prefix hợp lệ đi ra.
- Mạng không cho packet có source address không thuộc phạm vi được phép.
- Firewall giới hạn kết nối theo chính sách thực tế, không dựa riêng vào port nguồn dễ đoán.
- Hệ thống giám sát phát hiện RST bất thường hoặc nhiều connection reset trong thời gian ngắn.

BCP 38 và các hướng dẫn lọc source address khuyến khích chặn packet có địa chỉ nguồn giả ở biên mạng. Hiệu quả phụ thuộc việc triển khai trên các mạng liên quan; một tổ chức không thể tự bảo vệ toàn Internet chỉ bằng cấu hình ở một router.

Không nên chặn tất cả TCP RST một cách máy móc. RST là một phần hợp lệ của TCP và cần thiết để báo một số lỗi. Lọc RST quá rộng có thể làm kết nối lỗi kéo dài đến timeout, gây rò rỉ tài nguyên hoặc làm chẩn đoán khó hơn. Hãy áp dụng chính sách có hiểu biết về topology và trạng thái kết nối.

## 10. Rủi ro vận hành khi RST hoặc chèn dữ liệu xảy ra

Một reset bất thường có thể tạo chuỗi lỗi ở tầng ứng dụng:

1. Một request đang gửi hoặc chờ response bị lỗi.
2. Connection pool đánh dấu socket không dùng được.
3. Ứng dụng mở connection mới.
4. Nếu lỗi lặp lại, số connection mới và handshake tăng.
5. Retry không giới hạn có thể làm tải server tăng thêm.

Nếu request đã được xử lý trước khi RST làm mất response, client không thể suy ra nghiệp vụ chưa thực hiện. Với thao tác thanh toán, tạo đơn hàng hoặc thay đổi cấu hình, retry cần idempotency key hoặc request ID để server trả lại kết quả cũ thay vì thực hiện lần nữa.

Một hệ thống tốt cần phân biệt:

- Lỗi kết nối trước khi gửi request.
- Lỗi trong khi gửi request.
- Lỗi sau khi gửi xong nhưng trước khi nhận response.
- Response đã nhận một phần rồi connection bị reset.

Các trạng thái này có mức độ không chắc chắn khác nhau về việc server đã xử lý request hay chưa.

## 11. Nhận diện RST bất thường trong packet capture

Wireshark có thể lọc segment mang cờ RST:

~~~text
tcp.flags.reset == 1
~~~

Lọc một kết nối theo địa chỉ và port:

~~~text
ip.addr == 192.0.2.10 && tcp.port == 443 && tcp.flags.reset == 1
~~~

Địa chỉ 192.0.2.10 là địa chỉ tài liệu; thay bằng endpoint trong môi trường kiểm thử.

Trong packet details, kiểm tra:

- Source/destination IP và port có thuộc connection tuple không.
- RST đến từ phía client, server hay thiết bị trung gian.
- Sequence và acknowledgment number có phù hợp với trạng thái luồng tại thời điểm đó không.
- RST xuất hiện sau một FIN, timeout hoặc lỗi ứng dụng hợp lệ hay không.
- Có nhiều RST bất thường từ các nguồn khác nhau không.
- Hai đầu có cùng nhìn thấy segment RST trong capture hay chỉ một điểm quan sát?

Wireshark có thể hiển thị relative sequence numbers theo mặc định. Để so sánh giá trị raw trong nhiều capture hoặc đối chiếu với log, cần biết chế độ hiển thị sequence number đang bật hay tắt. Không kết luận giả mạo chỉ từ việc sequence number nhìn lạ khi công cụ đang dùng số tương đối.

### tcpdump

Trên Linux, có thể bắt RST trên một giao diện:

~~~bash
sudo tcpdump -nn -i any 'tcp[tcpflags] & tcp-rst != 0'
~~~

Giới hạn theo một host:

~~~bash
sudo tcpdump -nn -i any 'host 192.0.2.10 and tcp[tcpflags] & tcp-rst != 0'
~~~

Capture ở một host có thể không thấy packet bị drop trước khi đến host đó. Nếu nghi ngờ thiết bị trung gian can thiệp, cần đối chiếu capture ở hai đầu hoặc trên điểm mirror phù hợp.

### Log và metric ứng dụng

Theo dõi:

- Số lỗi connection reset theo peer và service.
- Tỷ lệ request thất bại theo giai đoạn gửi/nhận.
- Số connection bị loại khỏi pool.
- Tốc độ reconnect và retry.
- Request ID, idempotency key và kết quả nghiệp vụ.
- Thời điểm RST so với deploy, firewall change hoặc sự cố mạng.

Không ghi payload nhạy cảm vào log để tìm dấu hiệu injection. Dùng request ID, mã lỗi, metadata kết nối và capture có kiểm soát.

## 12. Phân biệt RST hợp lệ với RST đáng ngờ

RST không tự động là dấu hiệu tấn công. Nó có thể xuất hiện hợp lệ khi:

- Ứng dụng đóng socket bất thường hoặc hủy kết nối.
- Host nhận segment cho một port không có socket tương ứng.
- Một endpoint từ chối connection hoặc không còn trạng thái.
- Firewall hoặc load balancer chủ động reset theo chính sách.
- Process server restart hoặc crash.

Một RST đáng điều tra hơn khi:

- Xuất hiện từ địa chỉ không thuộc endpoint hoặc thiết bị được phép.
- Đến bất ngờ trong một connection đang hoạt động mà không có nguyên nhân triển khai/vận hành.
- Sequence/ACK không phù hợp với luồng quan sát được.
- Có nhiều reset theo mẫu thời gian hoặc nhiều kết nối bị ảnh hưởng cùng lúc.
- Client và server ghi nhận nguyên nhân khác nhau.

Hãy đối chiếu packet capture với log ở cả hai đầu, bảng trạng thái firewall/load balancer và lịch sử thay đổi cấu hình. Một thiết bị trung gian có thể phát RST hợp lệ theo chính sách của nó, dù ứng dụng chỉ nhìn thấy connection reset.

## 13. Những biện pháp bảo vệ theo lớp

| Lớp | Biện pháp | Phạm vi bảo vệ |
|---|---|---|
| TCP stack | ISN khó đoán, kiểm tra sequence chặt, RFC 5961/challenge ACK | Giảm một số dạng giả mạo ngoài đường truyền |
| Mạng | Ingress/egress filtering, firewall stateful, phân đoạn mạng | Giảm spoofing và giới hạn nguồn có thể tiếp cận |
| Transport/network security | TCP-AO hoặc IPsec khi phù hợp | Xác thực segment hoặc bảo vệ lưu lượng IP |
| Ứng dụng | TLS với xác minh chứng chỉ đúng, message authentication, framing | Bảo vệ nội dung và danh tính peer ở tầng ứng dụng |
| Vận hành | Timeout, retry có giới hạn, idempotency, redundancy | Giảm tác động của reset và tránh lặp nghiệp vụ |
| Quan sát | Packet capture, reset counters, connection logs | Phát hiện và điều tra hành vi bất thường |

Không có một biện pháp đơn lẻ giải quyết mọi rủi ro. Ví dụ, TLS bảo vệ payload nhưng không ngăn packet bị drop; firewall giảm nguồn truy cập nhưng không xác thực nội dung; RFC 5961 tăng độ khó của một số RST giả mạo nhưng không chống được kẻ trên đường truyền.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Sequence number là bí mật xác thực của TCP. | Nó xác định vị trí byte trong stream; không phải khóa hoặc chữ ký. |
| TCP checksum ngăn kẻ tấn công tạo packet giả. | Checksum phát hiện lỗi truyền ngẫu nhiên; người tạo packet có thể tính lại checksum. |
| Biết port server là đủ để giả mạo RST. | Cần khớp connection tuple và vượt qua kiểm tra trạng thái/sequence; còn có các biện pháp bảo vệ của stack. |
| RFC 5961 khiến TCP không thể bị reset giả mạo. | Nó giảm một số tấn công blind/off-path; không ngăn kẻ có khả năng quan sát hoặc can thiệp đường truyền. |
| TLS ngăn mọi RST. | TLS bảo vệ nội dung và tính toàn vẹn record; TCP connection vẫn có thể bị làm gián đoạn. |
| Mọi RST đều là tấn công. | RST là cờ TCP hợp lệ; cần xác định nguồn, trạng thái và bối cảnh. |
| Chặn toàn bộ RST là cách bảo vệ tốt. | Có thể làm lỗi kết nối kéo dài và phá vỡ hành vi TCP bình thường. |
| Retry sau connection reset luôn an toàn. | Server có thể đã thực hiện request; thao tác có tác dụng phụ cần idempotency. |

## 15. Quy trình ứng phó khi nghi ngờ giả mạo RST hoặc chèn dữ liệu

1. **Giữ bằng chứng:** lưu packet capture ở endpoint liên quan, log ứng dụng và thời điểm sự cố.
2. **Xác định connection tuple:** ghi IP/port hai đầu, giao thức, thời gian mở và trạng thái connection.
3. **Phân tích RST:** xác định nguồn packet, cờ, sequence/ACK và packet ngay trước/sau nó.
4. **Đối chiếu hai đầu:** xem client và server có cùng thấy RST hay chỉ một bên; kiểm tra firewall/load balancer.
5. **Đánh giá khả năng on-path:** xác định segment có thể bị quan sát/sửa ở mạng trung gian hay không.
6. **Bảo vệ nội dung:** xác minh TLS, chứng chỉ, hostname và xác thực ứng dụng đang hoạt động đúng.
7. **Giảm tác động:** giới hạn retry, dùng idempotency key và chuyển traffic sang endpoint khỏe nếu có.
8. **Kiểm tra stack và mạng:** xác nhận OS đã cập nhật, hỗ trợ xử lý RST theo RFC 5961 và có filtering source phù hợp.
9. **Khôi phục dịch vụ:** chỉ thay đổi firewall hoặc TCP options sau khi hiểu ảnh hưởng đến connection hợp lệ.
10. **Lập báo cáo:** ghi phạm vi kết nối, số request bị ảnh hưởng, nguyên nhân đã xác nhận và phần còn chưa chắc chắn.

Nếu có khả năng dữ liệu ứng dụng đã bị chèn vào một giao thức plaintext, hãy xác định những thao tác nghiệp vụ nào đã được thực thi và kiểm tra tính toàn vẹn của dữ liệu lưu trữ. Không chỉ đóng connection rồi coi sự cố đã kết thúc.

## 16. Ghi nhớ

- TCP sequence number đánh dấu vị trí byte trong luồng; acknowledgment number thường xác nhận byte tiếp theo mà receiver mong đợi.
- Sequence number 32 bit và receive window giúp TCP sắp xếp, loại trùng và kiểm tra dữ liệu đến; chúng không xác thực danh tính peer.
- RST hợp lệ có thể hủy connection. RST giả mạo tìm cách làm stack nhận tin rằng một endpoint đã yêu cầu reset.
- RFC 5961 tăng cường kiểm tra RST; RST nằm trong cửa sổ nhưng không khớp chính xác có thể dẫn đến challenge ACK. Đây không phải xác thực mật mã.
- Off-path attacker phải suy đoán trạng thái; on-path attacker có thể quan sát sequence/ACK và có lợi thế lớn hơn.
- TCP checksum không bảo vệ khỏi packet được tạo có chủ đích; TLS, IPsec hoặc TCP-AO cung cấp bảo vệ toàn vẹn/xác thực ở các lớp phù hợp.
- TLS bảo vệ payload ứng dụng nhưng không bảo đảm TCP connection không bị reset hoặc drop.
- RST có thể hợp lệ do ứng dụng, server, firewall hoặc load balancer; cần đối chiếu hai đầu và bối cảnh.
- Retry sau reset có thể lặp tác dụng phụ; dùng request ID hoặc idempotency key.
- Điều tra bằng Wireshark/tcpdump, log reset, connection pool metrics và packet capture ở hai đầu.

### Tự kiểm tra

1. Sequence number và acknowledgment number biểu diễn điều gì trong TCP stream?
2. Vì sao sequence number khó đoán không phải là cơ chế xác thực peer?
3. RST giả mạo có thể ảnh hưởng thế nào đến một request đang chờ response?
4. RFC 5961 thay đổi cách xử lý RST trong cửa sổ nhưng không khớp chính xác ra sao?
5. Vì sao kẻ tấn công on-path có lợi thế hơn kẻ off-path khi giả mạo segment TCP?
6. TCP checksum khác message authentication code ở điểm nào?
7. TLS có thể ngăn payload giả được chấp nhận như record hợp lệ, nhưng vì sao vẫn không ngăn được DoS bằng reset?
8. Khi Wireshark cho thấy RST, cần kiểm tra những yếu tố nào trước khi kết luận đó là tấn công?
9. Nếu client nhận connection reset sau khi gửi một lệnh tạo giao dịch, vì sao cần idempotency key trước khi retry?
