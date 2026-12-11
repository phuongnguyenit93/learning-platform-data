# TCP User Timeout và dữ liệu chưa được xác nhận

Trong TCP, ứng dụng có thể ghi dữ liệu vào socket nhưng không nhận được xác nhận từ đầu bên kia. Nguyên nhân có thể là mất gói, đường truyền bị đứt, thiết bị trung gian lọc gói hoặc máy nhận không còn phản hồi. TCP sẽ thử truyền lại theo cơ chế của nó, nhưng ứng dụng cũng cần một giới hạn thời gian để biết khi nào nên từ bỏ kết nối. Giới hạn đó được gọi là **TCP User Timeout**.

Bài học này giải thích dữ liệu chưa được xác nhận được giữ và truyền lại như thế nào, phân biệt User Timeout với các bộ định thời TCP khác, và hướng dẫn cấu hình cũng như chẩn đoán bằng công cụ bắt gói.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao **send()** thành công chưa có nghĩa dữ liệu đã tới ứng dụng ở máy nhận.
- Phân biệt retransmission timeout (RTO), TCP User Timeout, keepalive và persist timer.
- Mô tả cách TCP xử lý dữ liệu chưa được ACK và tình huống cửa sổ nhận bằng 0.
- Cấu hình giới hạn chờ dữ liệu chưa được xác nhận trên Linux bằng **TCP_USER_TIMEOUT**.
- Đọc dấu hiệu retransmission, duplicate ACK, zero window và window update trong bản bắt gói.

## 1. Dữ liệu chưa được xác nhận trong TCP

TCP cung cấp một luồng byte có kết nối. Hai đầu dùng số thứ tự (sequence number) để xác định vị trí byte trong luồng và ACK để xác nhận dữ liệu đã nhận. ACK thông thường có tính tích lũy: ACK mang giá trị N cho biết bên nhận đang chờ byte N tiếp theo, tức các byte trước N đã được nhận liên tục. Nếu hai bên thương lượng Selective Acknowledgment (SACK), bên nhận còn có thể báo những khối byte đã nhận ngoài phần liên tục đó.

Khi ứng dụng gọi **send()**, hệ điều hành thường chỉ xác nhận rằng dữ liệu đã được chấp nhận vào bộ đệm gửi cục bộ. TCP có thể chia dữ liệu thành segment và truyền đi sau đó. Ứng dụng chưa thể suy ra rằng:

- Segment đã rời khỏi máy gửi.
- Máy nhận đã nhận đủ các byte.
- Ứng dụng ở máy nhận đã đọc hoặc xử lý dữ liệu.
- Một giao dịch ở tầng ứng dụng đã được lưu bền vững.

ACK TCP xác nhận việc nhận byte ở tầng TCP của đầu kia. Nó không phải xác nhận nghiệp vụ từ ứng dụng từ xa. Nếu máy nhận đã ACK dữ liệu nhưng tiến trình máy chủ bị treo trước khi xử lý yêu cầu, TCP vẫn có thể xem dữ liệu đã được xác nhận.

TCP giữ thông tin về dữ liệu đã gửi nhưng chưa được xác nhận để có thể truyền lại khi cần. Nếu ACK bị mất, segment có thể được truyền lại dù máy nhận đã nhận bản đầu tiên. TCP dùng sequence number để nhận diện byte trùng lặp và tránh đưa dữ liệu lặp vào luồng ứng dụng.

## 2. RTO và TCP User Timeout giải quyết hai vấn đề khác nhau

**Retransmission Timeout (RTO)** là thời gian TCP chờ ACK trước khi truyền lại dữ liệu chưa được xác nhận. TCP ước lượng thời gian khứ hồi (RTT) từ các lần trao đổi trước. Theo thuật toán trong RFC 6298, RTO được tính từ RTT trung bình và độ biến thiên RTT; khi hết RTO, TCP truyền lại dữ liệu và thường tăng thời gian chờ theo cấp số nhân để tránh gửi dồn dập trên đường truyền đang có vấn đề. Fast retransmit cũng có thể được kích hoạt bởi các ACK trùng lặp mà không cần đợi RTO hết hạn.

**TCP User Timeout (UTO)** đặt giới hạn thời gian mà một đầu TCP chấp nhận chờ dữ liệu đã gửi được xác nhận. Nếu dữ liệu vẫn chưa được xác nhận khi giới hạn này hết, TCP có thể hủy kết nối và báo lỗi cho ứng dụng. UTO quyết định khi nào việc tiếp tục giữ kết nối không còn hữu ích; nó không quyết định thời điểm gửi từng lần retransmission.

| Cơ chế | Câu hỏi nó trả lời | Hành động điển hình |
|---|---|---|
| RTO | Đã chờ ACK đủ lâu cho lần truyền hiện tại chưa? | Truyền lại segment chưa được xác nhận. |
| User Timeout | Ứng dụng còn chấp nhận chờ dữ liệu này được xác nhận không? | Hủy kết nối khi giới hạn chờ đã hết. |
| Keepalive | Kết nối đang nhàn rỗi có còn tới được đầu bên kia không? | Gửi probe sau một khoảng thời gian nhàn rỗi. |
| Persist timer | Đầu nhận đang quảng bá cửa sổ bằng 0; cửa sổ có mở lại không? | Gửi window probe theo chu kỳ để kiểm tra. |

Ví dụ, một ứng dụng đặt giới hạn chờ 30 giây. Khi dữ liệu chưa được ACK, TCP vẫn thực hiện các lần retransmission theo lịch RTO. Nếu sau 30 giây dữ liệu vẫn chưa được xác nhận, giới hạn User Timeout có thể khiến kết nối bị đóng. Khoảng cách giữa các lần retransmission không nhất thiết là 30 giây và không bị thay đổi chỉ vì ứng dụng đặt User Timeout.

Không nên coi một giá trị RTO riêng lẻ là thời hạn cuối cùng của kết nối. RTO có thể thay đổi theo RTT và cơ chế backoff; User Timeout là giới hạn chờ ở cấp kết nối/ứng dụng.

## 3. TCP User Timeout Option và tùy chọn socket của hệ điều hành

Có hai khái niệm liên quan nhưng cần phân biệt:

**TCP User Timeout Option** được mô tả trong RFC 5482. Đây là một TCP option trên đường truyền, cho phép một đầu TCP quảng bá giá trị User Timeout mà nó mong muốn đầu kia cân nhắc khi quyết định thời gian chờ ACK. Việc sử dụng option phụ thuộc vào hỗ trợ và chính sách của các TCP stack tham gia. Option này không thay thế sequence number, ACK hay cơ chế retransmission.

**TCP_USER_TIMEOUT** trên Linux là một tùy chọn socket cục bộ. Ứng dụng đặt số mili giây tối đa mà dữ liệu đã truyền có thể còn chưa được xác nhận trước khi TCP buộc đóng kết nối. Trên Linux, tùy chọn này cũng áp dụng khi dữ liệu bị giữ trong bộ đệm gửi vì đầu nhận quảng bá receive window bằng 0. Giá trị 0 khôi phục hành vi mặc định của hệ điều hành; nó không có nghĩa là tắt mọi giới hạn thời gian.

Không nên giả định rằng đặt tùy chọn socket cục bộ đồng nghĩa với việc giá trị đó chắc chắn được quảng bá cho peer bằng TCP option trên đường truyền. Đây là hai cơ chế ở hai vị trí khác nhau. Khả năng hỗ trợ và cách cấu hình cũng khác nhau giữa Linux, BSD, Windows và các nền tảng khác.

## 4. Khi đầu nhận quảng bá cửa sổ bằng 0

TCP dùng receive window để thông báo lượng dữ liệu mà đầu nhận còn có thể tiếp nhận. Nếu bộ đệm nhận gần đầy, đầu nhận có thể quảng bá cửa sổ bằng 0. Khi đó, bên gửi tạm dừng việc gửi thêm dữ liệu thông thường cho đến khi nhận được window update cho biết cửa sổ đã mở lại.

Để tránh tình trạng hai đầu chờ nhau vô hạn nếu một window update bị mất, TCP dùng **persist timer**. Bên gửi định kỳ gửi window probe để kiểm tra xem cửa sổ nhận đã thay đổi chưa. Khi cửa sổ mở lại, bên gửi có thể tiếp tục truyền dữ liệu đang chờ.

Trên Linux, **TCP_USER_TIMEOUT** còn giới hạn thời gian dữ liệu bị giữ lại do cửa sổ bằng 0. Điều này hữu ích khi ứng dụng không thể chấp nhận một peer giữ kết nối trong thời gian dài nhưng không đọc dữ liệu. Chi tiết này phụ thuộc vào hệ điều hành; khi chuyển ứng dụng sang nền tảng khác, cần kiểm tra tài liệu socket tương ứng.

Zero window không tự động có nghĩa mạng bị mất gói. Nó có thể cho thấy ứng dụng nhận đọc socket quá chậm, bộ đệm nhận đã đầy hoặc máy nhận đang chịu tải cao. Hãy xem các window update và trạng thái ứng dụng trước khi kết luận đường truyền bị lỗi.

## 5. Phân biệt User Timeout với keepalive và timeout tầng ứng dụng

Keepalive hữu ích với kết nối nhàn rỗi: không có dữ liệu ứng dụng đang truyền, nên không có ACK dữ liệu mới để theo dõi. Sau một khoảng thời gian cấu hình, TCP gửi probe để kiểm tra peer. Vì vậy keepalive và User Timeout giải quyết các tình huống khác nhau:

- Kết nối nhàn rỗi, không có dữ liệu đang chờ ACK: keepalive hoặc heartbeat ở tầng ứng dụng có thể giúp phát hiện peer không còn phản hồi.
- Có dữ liệu đang chờ ACK: User Timeout giới hạn thời gian TCP tiếp tục giữ kết nối chờ xác nhận.
- TCP đã nhận ACK nhưng ứng dụng từ xa không trả lời yêu cầu: cần timeout ở giao thức hoặc ứng dụng. User Timeout không đo thời gian xử lý nghiệp vụ.

Ví dụ, một HTTP client gửi yêu cầu và nhận ACK cho toàn bộ byte yêu cầu. Nếu máy chủ bị kẹt và không gửi HTTP response, TCP User Timeout có thể không kích hoạt vì dữ liệu đã được xác nhận ở tầng TCP. Client cần deadline cho toàn bộ request để tránh chờ phản hồi vô hạn.

Với UDP, giao thức không cung cấp ACK, retransmission hay flow control tích hợp như TCP. Nếu ứng dụng dùng UDP mà cần độ tin cậy, ứng dụng hoặc giao thức phía trên phải tự định nghĩa ACK, retry và deadline. User Timeout của TCP không áp dụng cho socket UDP.

## 6. Cấu hình TCP_USER_TIMEOUT trên Linux

Ứng dụng Linux có thể đặt **TCP_USER_TIMEOUT** bằng **setsockopt()** trên socket TCP. Ví dụ sau đặt giới hạn là 30 giây:

~~~c
#include <stdio.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>

int timeout_ms = 30000;

if (setsockopt(fd, IPPROTO_TCP, TCP_USER_TIMEOUT,
               &timeout_ms, sizeof(timeout_ms)) == -1) {
    perror("setsockopt TCP_USER_TIMEOUT");
}
~~~

Trong ví dụ:

- **fd** là file descriptor của socket TCP.
- Giá trị được tính bằng mili giây; **30000** tương ứng 30 giây.
- Ứng dụng cần kiểm tra giá trị trả về. Nếu **setsockopt()** thất bại, hãy xử lý lỗi thay vì giả định giới hạn đã được áp dụng.
- Tùy chọn này là đặc thù của hệ điều hành có hỗ trợ, chẳng hạn Linux; mã đa nền tảng cần kiểm tra khả năng có mặt của hằng số và API tương ứng.

Chọn thời hạn dựa trên yêu cầu của ứng dụng và đặc điểm mạng. Thời hạn quá ngắn có thể đóng kết nối trong lúc mạng chỉ bị nghẽn tạm thời hoặc RTT tăng đột biến. Thời hạn quá dài khiến ứng dụng phải chờ lâu mới phát hiện kết nối không thể tiến triển. Hãy phối hợp giới hạn TCP với deadline của request, chính sách retry và thời gian chờ của dịch vụ gọi.

## 7. Đọc dấu hiệu bằng tcpdump và Wireshark

Có thể bắt gói trên máy gửi hoặc máy nhận bằng **tcpdump**. Ví dụ, bắt lưu lượng TCP tới một máy chủ thử nghiệm ở cổng 443:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 \
  -w tcp-timeout.pcap \
  'host 192.0.2.10 and tcp port 443'
~~~

Mở file **tcp-timeout.pcap** trong Wireshark và dùng các display filter sau để thu hẹp dữ liệu:

| Display filter | Dấu hiệu cần xem |
|---|---|
| **tcp.analysis.retransmission** | Segment bị Wireshark nhận diện là truyền lại. |
| **tcp.analysis.fast_retransmission** | Fast retransmission được nhận diện. |
| **tcp.analysis.duplicate_ack** | ACK trùng lặp; có thể liên quan đến mất hoặc đến sai thứ tự segment. |
| **tcp.analysis.zero_window** | Đầu nhận quảng bá receive window bằng 0. |
| **tcp.analysis.window_update** | Đầu nhận thông báo cửa sổ đã thay đổi. |
| **tcp.flags.reset == 1** | Segment có cờ RST; kiểm tra bên gửi và bối cảnh đóng kết nối. |

Các nhãn **tcp.analysis.*** là phân tích của Wireshark dựa trên những gói bắt được, không phải kết luận tuyệt đối về nguyên nhân. Ví dụ, một segment có thể bị đánh dấu retransmission do gói trước đó không xuất hiện trong bản capture, kể cả khi gói đó đã đi qua mạng.

Khi điều tra, hãy:

1. Tìm luồng TCP bằng địa chỉ IP và cổng ở cả hai đầu.
2. Theo dõi sequence number và ACK number để xác định byte nào chưa được xác nhận.
3. Xem khoảng cách thời gian giữa các lần retransmission và kiểm tra xem ACK có tiến triển không.
4. Kiểm tra receive window. Nếu có zero window, tìm window update và các probe tiếp theo.
5. Mở phần TCP Options của các gói SYN/SYN-ACK để xem những option thực sự được trao đổi, nếu cần xác minh TCP User Timeout Option.
6. Nếu có thể, bắt gói đồng thời ở hai đầu. So sánh hai bản capture giúp xác định gói bị mất trước khi tới máy nhận hay ACK bị mất trên đường về.
7. Đối chiếu thời điểm trong capture với log ứng dụng, lỗi socket và cấu hình timeout.

Nếu chỉ thấy retransmission ở máy gửi, chưa thể kết luận máy chủ đã tắt. Có thể segment đi tới máy chủ nhưng ACK bị chặn trên đường về; cũng có thể firewall, NAT, tuyến mạng hoặc chính máy nhận đang gặp vấn đề.

## 8. Ví dụ chẩn đoán

Giả sử client gửi một yêu cầu qua TCP nhưng đường về không chuyển được ACK:

- Ứng dụng ghi byte vào socket; TCP đặt byte vào send buffer và truyền segment.
- Client không nhận được ACK. Khi RTO hết hạn, TCP truyền lại dữ liệu chưa được xác nhận.
- Các lần retransmission tiếp tục theo bộ định thời và chính sách backoff của TCP.
- Nếu dữ liệu vẫn không được xác nhận khi User Timeout hết, TCP đóng kết nối và báo lỗi cho ứng dụng.
- Ứng dụng cần ghi log lỗi, quyết định có retry request hay không, và tránh giả định rằng máy chủ chắc chắn chưa xử lý request.

Điểm cuối rất quan trọng: ACK bị mất không chứng minh máy chủ chưa xử lý yêu cầu. Máy chủ có thể đã nhận và thực hiện thao tác, nhưng phản hồi hoặc ACK bị mất trên mạng. Với thao tác có tác động như tạo đơn hàng hoặc chuyển trạng thái thanh toán, ứng dụng nên dùng mã yêu cầu/idempotency key và cơ chế tra cứu kết quả để retry an toàn.

Một tình huống khác là server quảng bá zero window vì ứng dụng server không đọc dữ liệu đủ nhanh. Client có thể thấy các window probe nhưng không thấy cửa sổ mở lại. Khi giới hạn User Timeout cục bộ hết, Linux có thể đóng kết nối. Trong trường hợp này, cần điều tra tốc độ đọc socket và bộ đệm ở server thay vì chỉ tăng thời gian chờ ở client.

## 9. Những nhầm lẫn thường gặp

- **send() trả về thành công nghĩa là server đã xử lý dữ liệu.** Không đúng; điều đó thường chỉ xác nhận dữ liệu được chấp nhận vào bộ đệm gửi cục bộ.
- **RTO và User Timeout là cùng một bộ định thời.** Không đúng; RTO kích hoạt retransmission, còn User Timeout giới hạn thời gian chờ dữ liệu được xác nhận.
- **Keepalive sẽ thay thế User Timeout.** Không đúng; keepalive chủ yếu kiểm tra kết nối nhàn rỗi, còn User Timeout xử lý dữ liệu chưa được xác nhận.
- **Có zero window nghĩa là gói tin đang bị mất.** Không nhất thiết; đầu nhận có thể đang hết dung lượng bộ đệm hoặc đọc dữ liệu quá chậm.
- **TCP ACK đồng nghĩa ứng dụng từ xa đã hoàn tất giao dịch.** Không đúng; ACK chỉ xác nhận byte ở tầng TCP.
- **Giá trị TCP_USER_TIMEOUT hoạt động giống nhau trên mọi hệ điều hành.** Không đúng; API và cách triển khai phụ thuộc nền tảng.

## Kết luận

TCP cần retransmission để xử lý mất gói, nhưng việc thử lại không thể kéo dài vô hạn đối với mọi ứng dụng. RTO điều khiển thời điểm truyền lại; User Timeout giới hạn thời gian chờ dữ liệu được xác nhận; keepalive kiểm tra kết nối nhàn rỗi; persist timer xử lý tình huống cửa sổ nhận bằng 0. Khi chẩn đoán, hãy kết hợp sequence/ACK, retransmission, receive window, bản bắt gói ở hai đầu và log ứng dụng để xác định đúng nơi tiến trình bị dừng.
