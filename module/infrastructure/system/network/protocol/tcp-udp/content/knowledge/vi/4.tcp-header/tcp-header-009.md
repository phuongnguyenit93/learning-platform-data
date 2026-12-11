# Urgent Pointer và giới hạn dữ liệu khẩn

TCP cung cấp một luồng byte tin cậy và đúng thứ tự. Trong header TCP có hai trường liên quan đến dữ liệu khẩn: cờ **URG** và trường **Urgent Pointer**. Chúng cho phép một đầu kết nối đánh dấu một vị trí trong luồng byte để báo cho ứng dụng biết có dữ liệu cần được chú ý đặc biệt.

Cơ chế này thường được gọi là TCP urgent data hoặc out-of-band (OOB) data. Tuy nhiên, nó không tạo ra một kênh truyền riêng nằm ngoài luồng TCP. Dữ liệu khẩn vẫn thuộc sequence space của kết nối, vẫn chịu xác nhận, truyền lại, điều khiển luồng và điều khiển tắc nghẽn của TCP. Hiểu đúng giới hạn này giúp tránh nhầm URG với một cơ chế ưu tiên gói tin hoặc một đường truyền có độ trễ thấp.

## 1. Vị trí Urgent Pointer trong TCP header

TCP header cơ bản có độ dài tối thiểu 20 byte. Trường Urgent Pointer nằm ở hai byte cuối của phần header cố định, tại byte offset 18 và 19 tính từ đầu TCP header. Đây là trường số nguyên không dấu 16 bit, được truyền theo thứ tự byte mạng (big-endian).

Các trường liên quan trong header:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Sequence Number | 32 bit | Số thứ tự của byte đầu tiên trong segment theo sequence space TCP |
| Flags | Các bit điều khiển | Bao gồm URG, ACK, PSH, RST, SYN và FIN |
| Urgent Pointer | 16 bit | Độ lệch dùng để xác định ranh giới kết thúc dữ liệu khẩn khi URG được bật |

**URG** là một bit trong nhóm cờ điều khiển. Khi URG bằng 1, Urgent Pointer có ý nghĩa và bên nhận TCP cần xử lý thông tin về vị trí khẩn. Khi URG bằng 0, ứng dụng và người phân tích không nên diễn giải giá trị của trường Urgent Pointer như một dấu mốc dữ liệu khẩn.

~~~text
TCP header (các trường cơ bản, không theo tỷ lệ kích thước)

  0                   15 16                  31
 +----------------------+----------------------+
 | Source Port          | Destination Port     |
 +----------------------+----------------------+
 | Sequence Number                             |
 +---------------------------------------------+
 | Acknowledgment Number                       |
 +----------+--------+-------------------------+
 | Data     | Flags  | Window                  |
 | Offset   | URG... |                         |
 +----------------------+----------------------+
 | Checksum              | Urgent Pointer       |
 +----------------------+----------------------+
 | Options (nếu có) và Padding                 |
 +---------------------------------------------+
 | Data                                        |
 +---------------------------------------------+
~~~

Trường Urgent Pointer luôn chiếm hai byte trong TCP header cơ bản, kể cả khi URG không được bật. Nó không phải là trường độ dài payload, không phải cửa sổ nhận và cũng không phải số thứ tự tuyệt đối 32 bit.

## 2. Urgent Pointer đánh dấu điều gì?

Theo đặc tả TCP hiện hành, Urgent Pointer biểu thị độ lệch từ Sequence Number của segment đến số thứ tự của byte **ngay sau phần dữ liệu khẩn**. Nói cách khác, khi cộng giá trị pointer vào Sequence Number, ta xác định được ranh giới kết thúc vùng dữ liệu được đánh dấu khẩn trong sequence space.

Ví dụ đơn giản:

- Segment có Sequence Number bằng 1000.
- URG được bật.
- Urgent Pointer bằng 5.

Ranh giới sau dữ liệu khẩn nằm tại sequence number 1005. Nếu vùng khẩn bắt đầu ngay ở byte đầu tiên của segment này, các byte mang sequence number 1000 đến 1004 là năm byte đứng trước ranh giới đó.

~~~text
Sequence Number = 1000
Urgent Pointer  = 5

Byte trong sequence space:
  1000   1001   1002   1003   1004   1005
  [ U ]  [ U ]  [ U ]  [ U ]  [ U ]  ^
   <--------- dữ liệu khẩn --------> |
                                     +-- byte ngay sau vùng khẩn
~~~

Ví dụ trên giả định dữ liệu khẩn bắt đầu tại Sequence Number của segment. Trong thực tế, ứng dụng và ngăn xếp TCP phải xét vị trí dấu mốc trong toàn bộ luồng byte; pointer không phải một trường độ dài thông điệp độc lập.

Sequence Number có 32 bit và tăng theo số byte trong luồng, theo modulo 2^32. Vì thế, khi tính ranh giới, phép cộng được hiểu trong sequence space TCP và có thể đi qua điểm wrap-around của số thứ tự. Không nên so sánh Sequence Number như các số nguyên thông thường mà bỏ qua quy tắc modulo và cửa sổ hợp lệ của TCP.

## 3. Dữ liệu khẩn vẫn nằm trong luồng TCP

Tên gọi out-of-band dễ gây hiểu nhầm. TCP urgent data không được gửi trên một kết nối thứ hai và cũng không bỏ qua cơ chế truyền tin cậy của TCP. Dữ liệu vẫn chiếm các vị trí byte trong luồng:

- Bên gửi vẫn đánh số byte bằng Sequence Number.
- Bên nhận vẫn xác nhận byte bằng ACK.
- Nếu segment mang dữ liệu khẩn bị mất, TCP vẫn cần phát hiện và truyền lại dữ liệu theo cơ chế bình thường.
- Dữ liệu khẩn vẫn chịu điều khiển luồng và điều khiển tắc nghẽn.
- Thứ tự byte của luồng TCP vẫn được giữ nguyên khi giao dữ liệu theo cách thông thường.

URG chỉ đánh dấu một vị trí đặc biệt để tầng socket hoặc ứng dụng có thể nhận biết. Nó không làm router chuyển tiếp segment nhanh hơn, không tăng cửa sổ nhận, không bỏ qua hàng đợi mạng và không đảm bảo ứng dụng được chạy ngay lập tức.

Một số hệ điều hành cung cấp cách đọc dữ liệu khẩn riêng thông qua API socket. Một số hệ điều hành cho phép đưa dữ liệu khẩn vào luồng đọc bình thường và đánh dấu vị trí khẩn. Dù ứng dụng chọn cách nào, dữ liệu vẫn có quan hệ thứ tự với các byte khác trong cùng kết nối.

## 4. Giới hạn 16 bit của Urgent Pointer

Urgent Pointer là trường không dấu 16 bit, nên giá trị biểu diễn nằm trong khoảng từ 0 đến 65.535. Vì pointer là độ lệch trong sequence space, một giá trị trong header có thể xác định ranh giới cách Sequence Number của segment tối đa 65.535 vị trí byte về phía trước.

Giới hạn này cần được hiểu chính xác:

- Đây là giới hạn độ lệch mà một trường Urgent Pointer có thể biểu diễn trong một segment.
- Nó không phải giới hạn tổng số byte mà một kết nối TCP được phép truyền.
- Nó không phải giới hạn tổng payload của một segment TCP; kích thước segment còn bị giới hạn bởi MSS, MTU, cửa sổ và các yếu tố khác.
- Nó cũng không có nghĩa ứng dụng có thể gửi một thông điệp khẩn dài 65.535 byte và nhận được bảo đảm ưu tiên hoặc giao hàng đặc biệt.

Nếu ứng dụng cần đánh dấu một vùng dữ liệu rất dài, một pointer đơn lẻ không thể biểu diễn một khoảng cách tùy ý lớn hơn 65.535 byte tính từ Sequence Number của segment đang xét. TCP có thể tiếp tục truyền các segment với thông tin sequence space tương ứng, nhưng cách các ngăn xếp và API socket thể hiện nhiều dấu mốc khẩn liên tiếp không hoàn toàn đồng nhất. Ứng dụng không nên dựa vào việc mở rộng cơ chế OOB thành một kênh truyền thông điệp dài.

Giới hạn 16 bit của pointer cũng không làm thay đổi giới hạn sequence number 32 bit. Hai trường có chức năng và kích thước khác nhau: Sequence Number định vị byte trong toàn bộ không gian thứ tự của kết nối; Urgent Pointer là một độ lệch ngắn dùng để đánh dấu ranh giới liên quan đến segment.

## 5. Khác biệt lịch sử trong cách diễn giải

Đặc tả TCP hiện hành mô tả Urgent Pointer là vị trí của byte ngay sau dữ liệu khẩn. Tuy nhiên, một số triển khai TCP cũ, đặc biệt các hệ thống theo quy ước BSD lịch sử, diễn giải pointer như vị trí của byte cuối cùng thuộc vùng khẩn. Sự khác biệt một byte này có thể gây lỗi khi hai đầu dùng quy ước không tương thích.

RFC 6093 thảo luận các vấn đề tương thích của cơ chế urgent và khuyến nghị cách xử lý thận trọng. RFC 9293 là đặc tả TCP hiện hành và giữ cách diễn đạt ranh giới sau dữ liệu khẩn. Khi viết ứng dụng cần chạy trên nhiều hệ điều hành, hãy kiểm tra hành vi thực tế của các stack đích thay vì giả định mọi API đều thể hiện dấu mốc giống nhau.

Sự khác biệt còn xuất hiện ở giao diện ứng dụng:

- Một số API cho phép đọc một byte OOB riêng bằng cờ MSG_OOB.
- Một số stack có thể chỉ hỗ trợ hoặc thể hiện một byte khẩn theo cách phổ biến của hệ điều hành đó.
- Tùy chọn SO_OOBINLINE có thể đưa dữ liệu khẩn vào luồng đọc bình thường thay vì yêu cầu đọc riêng.
- Cách thông báo sự kiện khẩn qua select(), poll() hoặc cơ chế tương đương phụ thuộc nền tảng.

Vì vậy, một ứng dụng di động giữa các nền tảng không nên dùng TCP urgent data như cơ chế framing tổng quát cho các thông điệp có độ dài tùy ý.

## 6. Gửi và nhận dữ liệu khẩn qua socket

Trên các hệ điều hành kiểu Unix, API socket thường cung cấp cờ **MSG_OOB** để gửi hoặc nhận dữ liệu ngoài băng gắn với kết nối TCP. Ví dụ minh họa gửi một byte:

~~~c
char urgent_byte = '!';

ssize_t sent = send(sock, &urgent_byte, 1, MSG_OOB);
if (sent < 0) {
    perror("send MSG_OOB");
}
~~~

Phía nhận có thể đọc dữ liệu OOB bằng:

~~~c
char urgent_byte;

ssize_t received = recv(sock, &urgent_byte, 1, MSG_OOB);
if (received < 0) {
    perror("recv MSG_OOB");
}
~~~

Đây là ví dụ minh họa API, không phải chương trình hoàn chỉnh. Socket phải là socket TCP đã kết nối; mã thực tế cần xử lý trạng thái kết nối, lỗi tạm thời, timeout và trường hợp chưa có dữ liệu OOB để đọc. Hành vi đối với nhiều byte khẩn và cách đồng bộ với luồng dữ liệu bình thường phụ thuộc hệ điều hành.

Ứng dụng có thể chờ sự kiện khẩn bằng cơ chế multiplexing. Trên các API kiểu select(), socket thường được đưa vào tập ngoại lệ; với poll(), một số hệ thống dùng sự kiện POLLPRI. Khi được báo sự kiện, ứng dụng vẫn phải gọi API đọc thích hợp và xử lý dấu mốc theo quy tắc của nền tảng.

Nếu bật **SO_OOBINLINE**, dữ liệu khẩn có thể được đưa vào luồng nhận bình thường. Trong chế độ này, ứng dụng thường cần biết vị trí dấu mốc để xác định byte nào thuộc vùng khẩn. Một số hệ thống cung cấp ioctl như SIOCATMARK để kiểm tra socket đã đọc đến vị trí dấu mốc hay chưa. Tên API và chi tiết hỗ trợ cần được xác nhận trên nền tảng triển khai.

Không nên dùng MSG_OOB cho mọi thông điệp điều khiển. Nếu ứng dụng cần nhiều loại thông điệp, độ dài khác nhau hoặc thứ tự xử lý rõ ràng, một giao thức ứng dụng có trường loại thông điệp và trường độ dài thường dễ kiểm thử và tương thích hơn.

## 7. Phân biệt URG với các cờ TCP khác

URG thường bị nhầm với PSH hoặc ACK vì cả ba đều là cờ điều khiển trong TCP header. Chúng có mục đích khác nhau:

| Cờ | Chức năng | Điều cờ đó không có nghĩa |
|---|---|---|
| URG | Cho biết Urgent Pointer có ý nghĩa và đánh dấu ranh giới dữ liệu khẩn | Không tạo kênh truyền riêng hoặc bảo đảm ưu tiên trên mạng |
| PSH | Yêu cầu ngăn xếp TCP chuyển dữ liệu đã nhận lên ứng dụng theo cách push thay vì chờ thêm dữ liệu | Không đánh dấu dữ liệu OOB và không thay thế framing |
| ACK | Cho biết trường Acknowledgment Number có ý nghĩa | Không có nghĩa mọi dữ liệu trong segment là dữ liệu khẩn |
| SYN | Thiết lập và đồng bộ sequence space khi mở kết nối | Không dùng để báo dữ liệu khẩn |
| FIN | Báo kết thúc luồng gửi theo hướng tương ứng | Không phải dấu kết thúc của một thông điệp ứng dụng |

URG và PSH có thể cùng xuất hiện trong một segment, nhưng chúng vẫn là hai tín hiệu độc lập. PSH không làm ứng dụng bỏ qua các byte trước đó trong luồng; URG cũng không thay thế quy tắc đọc luồng byte.

## 8. Quan sát URG và Urgent Pointer trong packet capture

Khi phân tích TCP, cần xem cả cờ URG, Sequence Number và giá trị Urgent Pointer. Chỉ nhìn một con số pointer mà không kiểm tra cờ URG có thể dẫn đến kết luận sai, vì trường này không có ý nghĩa khẩn khi URG không được bật.

Trong Wireshark, có thể lọc các segment bật URG bằng:

~~~text
tcp.flags.urg == 1
~~~

Có thể chọn một segment và mở phần TCP để xem Sequence Number, cờ URG và Urgent Pointer. Nếu cần tìm trường pointer cụ thể, bộ lọc trường thường dùng là:

~~~text
tcp.urgent_pointer > 0
~~~

Trên Linux, tcpdump có thể lọc theo bit URG trong byte flags của TCP header:

~~~bash
sudo tcpdump -i eth0 -nn -vv 'tcp[13] & 0x20 != 0'
~~~

Trong biểu thức BPF trên, byte TCP ở offset 13 chứa các cờ điều khiển cơ bản; mặt nạ 0x20 kiểm tra bit URG. Capture có thể cho biết segment nào bật URG, sequence number và pointer được quảng bá, nhưng muốn hiểu ứng dụng xử lý dấu mốc ra sao vẫn cần đối chiếu log hoặc mã socket ở hai đầu.

Khi phân tích, hãy kiểm tra:

1. URG có thực sự được bật hay không.
2. Sequence Number của segment và Urgent Pointer có tạo ra ranh giới hợp lý trong sequence space không.
3. Các segment trước và sau có tiếp tục cùng luồng dữ liệu hay không.
4. Ứng dụng nhận đang dùng MSG_OOB, SO_OOBINLINE hay cơ chế socket khác.
5. Có mất gói, retransmission hoặc khác biệt giữa hai hệ điều hành có thể làm thay đổi cách ứng dụng quan sát dấu mốc hay không.

Một segment có URG không chứng minh rằng dữ liệu đã được ứng dụng xử lý ngay. Capture chỉ cho thấy thông tin trên đường truyền tại điểm bắt gói; nó không cho biết chính xác thời điểm tiến trình nhận được CPU hoặc hoàn thành xử lý.

## 9. Tình huống ứng dụng và lựa chọn thiết kế

### Tín hiệu ngắt trong ứng dụng terminal

Một ứng dụng terminal tương tác có thể cần báo cho tiến trình ở đầu kia rằng người dùng vừa yêu cầu ngắt một thao tác đang chạy. Một số giao thức cũ dùng TCP urgent mechanism để đánh dấu dữ liệu điều khiển như vậy. Dấu mốc cho phép ứng dụng nhận biết một sự kiện đặc biệt trong luồng.

Tuy nhiên, nếu chương trình phải hoạt động trên nhiều hệ điều hành, cần kiểm tra quy ước urgent pointer và API OOB ở từng nền tảng. Một thông điệp điều khiển có cấu trúc rõ ràng trong giao thức ứng dụng thường dễ bảo trì hơn.

### Gửi lệnh điều khiển trong một giao thức riêng

Giả sử ứng dụng truyền một tệp lớn và đôi khi cần gửi lệnh dừng. Nếu lệnh dừng nằm sau hàng megabyte dữ liệu trong cùng một luồng TCP, nó vẫn phải chờ các byte trước nó được giao theo thứ tự. Đánh dấu một byte trong phần sau bằng URG không biến nó thành một gói ưu tiên có thể vượt qua dữ liệu trước đó trên mạng.

Nếu cần điều khiển độc lập với luồng truyền tệp, có thể thiết kế một kênh điều khiển riêng hoặc một giao thức multiplexing có nhiều luồng. Cần cân nhắc bảo mật, xác thực, đồng bộ trạng thái và cách xử lý khi một trong các kênh bị ngắt.

### Thông điệp khẩn dài hoặc có nhiều loại

Nếu dữ liệu điều khiển có thể dài hàng trăm kilobyte, có nhiều loại thông điệp hoặc cần retry theo nghiệp vụ, Urgent Pointer không phải cơ chế phù hợp. Hãy thiết kế framing ở tầng ứng dụng, ví dụ:

- Một trường loại thông điệp để phân biệt lệnh, dữ liệu và phản hồi.
- Một trường độ dài để bên nhận biết số byte cần đọc.
- Một mã yêu cầu để ghép phản hồi với thao tác tương ứng.
- Chính sách ưu tiên và giới hạn hàng đợi ở tầng ứng dụng.

Nếu các thông điệp vẫn nằm trong cùng một kết nối TCP, chúng vẫn tuân theo thứ tự byte của luồng. Muốn giảm chặn đầu dòng giữa các loại dữ liệu, cần xem xét kiến trúc nhiều luồng hoặc kênh truyền phù hợp với yêu cầu độ trễ.

## 10. Các hiểu lầm thường gặp

- **URG có nghĩa là router ưu tiên segment:** không đúng. URG là tín hiệu ở tầng TCP; nó không tự thay đổi chính sách lập lịch của router hay QoS.
- **Urgent data nằm ngoài luồng TCP:** không đúng. Byte khẩn vẫn có sequence number và chịu ACK, retransmission, flow control và congestion control.
- **Urgent Pointer là số byte payload của segment:** không đúng. Nó là độ lệch trong sequence space từ Sequence Number đến ranh giới sau dữ liệu khẩn theo đặc tả hiện hành.
- **Pointer 16 bit giới hạn toàn bộ dữ liệu TCP ở 64 KB:** không đúng. Giới hạn này áp dụng cho độ lệch mà trường pointer có thể biểu diễn, không phải tổng dữ liệu của kết nối.
- **URG và PSH giống nhau:** không đúng. URG đánh dấu thông tin về dữ liệu khẩn; PSH liên quan đến việc push dữ liệu lên ứng dụng.
- **Một lần send(MSG_OOB) luôn tạo ra một thông điệp khẩn nhiều byte:** không đúng. API và cách triển khai có khác biệt; nhiều nền tảng thể hiện OOB như một byte hoặc một dấu mốc.
- **Bật URG bảo đảm ứng dụng xử lý ngay:** không đúng. Lịch chạy tiến trình, bộ đệm socket và tải hệ thống vẫn ảnh hưởng thời điểm xử lý.

## 11. Ghi nhớ

- Urgent Pointer là trường 16 bit nằm ở byte 18–19 của TCP header cơ bản.
- Trường pointer chỉ có ý nghĩa khi cờ URG được bật.
- Theo đặc tả TCP hiện hành, pointer xác định số thứ tự của byte ngay sau dữ liệu khẩn, tính bằng độ lệch từ Sequence Number của segment.
- Giá trị tối đa 65.535 giới hạn độ lệch có thể biểu diễn trong một trường pointer; nó không giới hạn tổng dữ liệu của kết nối.
- Dữ liệu khẩn vẫn nằm trong sequence space TCP và chịu các cơ chế tin cậy, điều khiển luồng, điều khiển tắc nghẽn.
- Các hệ điều hành có thể khác nhau trong cách thể hiện dữ liệu OOB qua socket; cần kiểm tra tính tương thích.
- URG không thay thế framing ứng dụng và không bảo đảm ưu tiên truyền trên mạng.

Khi cần đánh dấu một sự kiện đặc biệt trong luồng TCP, hãy hiểu rõ ý nghĩa của URG, ranh giới do Urgent Pointer chỉ ra và giới hạn 16 bit của trường này. Với giao thức ứng dụng hiện đại, framing tường minh và một kênh điều khiển được thiết kế rõ ràng thường dễ vận hành hơn việc dựa vào TCP urgent data.
