# TCP không đảm bảo thời hạn giao dữ liệu

TCP được thiết kế để cung cấp luồng byte tin cậy và có thứ tự. Khi dữ liệu bị mất, TCP có thể truyền lại; khi các byte đến sai thứ tự, TCP sắp xếp lại trước khi đưa chúng lên ứng dụng. Những cơ chế này giúp ứng dụng nhận được dữ liệu đầy đủ trong điều kiện kết nối còn hoạt động, nhưng chúng không bảo đảm dữ liệu sẽ tới nơi trước một thời hạn cụ thể.

Nếu một ứng dụng cần phản hồi trong 100 ms, TCP không thể cam kết yêu cầu sẽ được giao hoặc xử lý trong 100 ms. Mất gói, retransmission, congestion control, receive window bằng 0, hàng đợi mạng và lịch chạy của hệ điều hành đều có thể làm tăng độ trễ. TCP có thể tiếp tục cố gắng truyền dữ liệu sau khi thời hạn của ứng dụng đã hết.

Bài học này giải thích vì sao độ tin cậy của TCP không đồng nghĩa với bảo đảm thời gian, cách nhận diện các nguồn gây trễ và cách thiết kế deadline ở tầng ứng dụng. Đồng thời, bài học so sánh với UDP để lựa chọn cách truyền phù hợp với dữ liệu tương tác thời gian thực.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt bảo đảm truyền dữ liệu có thứ tự của TCP với yêu cầu giao dữ liệu trước deadline.
- Giải thích tác động của retransmission, head-of-line blocking, flow control và congestion control tới độ trễ.
- Hiểu vì sao send() thành công hoặc nhận TCP ACK không chứng minh ứng dụng từ xa đã xử lý yêu cầu.
- Thiết kế deadline ở tầng ứng dụng thay vì dựa vào một bộ định thời TCP.
- Chọn TCP, UDP hoặc giao thức tầng trên dựa trên mức độ quan trọng của dữ liệu và độ trễ cho phép.
- Dùng tcpdump và Wireshark để tìm dấu hiệu retransmission, zero window và ACK không tiến triển.

## 1. Độ tin cậy và thời hạn là hai yêu cầu khác nhau

TCP cung cấp một luồng byte có thứ tự. TCP đánh số byte bằng sequence number, xác nhận dữ liệu bằng ACK và truyền lại phần dữ liệu chưa được xác nhận khi cần. Nếu một segment bị mất nhưng kết nối vẫn hoạt động, TCP cố gắng khôi phục dữ liệu để ứng dụng tiếp tục nhận luồng byte liên tục.

Tuy nhiên, cơ chế này không đặt ra một giới hạn thời gian chung mà mọi dữ liệu phải được giao trước đó. TCP có thể phải chờ ACK, truyền lại nhiều lần, giảm tốc độ gửi hoặc chờ ứng dụng nhận đọc dữ liệu. Nếu đường truyền không thể phục hồi, TCP cuối cùng có thể báo lỗi hoặc kết nối bị đóng; nó không thể biến một đường truyền đang hỏng thành một đường truyền luôn đáp ứng deadline.

Cần phân biệt các câu hỏi:

| Yêu cầu | TCP giải quyết thế nào? |
|---|---|
| Dữ liệu có bị mất mà không được phát hiện không? | Sequence number, ACK và retransmission giúp phát hiện và phục hồi mất dữ liệu khi kết nối còn khả năng hoạt động. |
| Byte có được đưa lên ứng dụng theo đúng thứ tự không? | Có. TCP cung cấp luồng byte có thứ tự. |
| Ứng dụng có nhận dữ liệu trước 100 ms không? | Không có bảo đảm deadline chung. |
| Máy chủ đã xử lý yêu cầu nghiệp vụ chưa? | TCP ACK không xác nhận việc xử lý nghiệp vụ. |
| Kết nối có tiếp tục hoạt động khi mạng bị đứt vô hạn không? | Không. TCP có thể thử lại rồi báo lỗi hoặc đóng kết nối. |

Ví dụ, một client gửi lệnh điều khiển tới máy chủ. Nếu lệnh đến sau 2 giây trong khi ứng dụng chỉ chấp nhận dữ liệu mới trong 100 ms, dữ liệu có thể đã được TCP giao thành công nhưng không còn hữu ích. Với dữ liệu thời gian thực, một thông điệp đến muộn đôi khi có giá trị thấp hơn việc bỏ thông điệp đó và chuyển sang trạng thái mới nhất.

## 2. Vì sao dữ liệu TCP có thể đến muộn?

Nhiều cơ chế của TCP được thiết kế để duy trì độ tin cậy và chia sẻ tài nguyên mạng. Chúng có thể làm tăng thời gian chờ trong một số tình huống.

### Retransmission và RTO

Khi TCP gửi dữ liệu nhưng chưa nhận được ACK, nó theo dõi thời gian chờ. Retransmission Timeout (RTO) được tính động từ ước lượng RTT và độ biến thiên RTT. Khi RTO hết hạn, TCP truyền lại dữ liệu chưa được xác nhận. Sau các lần timeout, khoảng chờ thường tăng theo cơ chế backoff để tránh tạo thêm tải trên mạng đang gặp sự cố.

Fast retransmit có thể giúp truyền lại sớm khi TCP nhận đủ ACK trùng lặp, nhưng không phải lúc nào cũng có đủ tín hiệu để kích hoạt. Nếu ACK và segment đều bị mất hoặc đường truyền không phản hồi, TCP có thể phải chờ RTO.

Ví dụ:

~~~text
Client                               Server
  |                                    |
  |------ Segment chứa byte 1-100 ---->|
  |                                    | segment bị mất
  |                                    |
  |        chưa có ACK                  |
  |                                    |
  |------ retransmission ------------->|
  |<------------- ACK -----------------|
  |                                    |
  | ứng dụng tiếp tục nhận byte         |
~~~

Thời gian phát hiện mất gói và truyền lại phụ thuộc RTT, thuật toán TCP, trạng thái kết nối và tín hiệu nhận được. Vì vậy, không thể lấy một giá trị RTO cố định để suy ra mọi yêu cầu sẽ được hoàn tất trong một thời hạn xác định.

### Head-of-line blocking trong luồng byte

TCP chỉ đưa byte lên ứng dụng theo thứ tự. Giả sử các byte 1-100 bị mất nhưng các byte 101-200 đã tới máy nhận. TCP có thể giữ các byte phía sau trong bộ đệm, nhưng ứng dụng vẫn chưa đọc được phần dữ liệu liên tục bắt đầu từ byte 1.

Đây là hiện tượng **head-of-line blocking**: dữ liệu phía sau phải chờ phần dữ liệu trước đó được phục hồi. Việc truyền lại một đoạn byte có thể làm chậm cả phần thông tin phía sau trên cùng một TCP stream, dù các segment chứa dữ liệu đó đã tới máy nhận.

~~~text
Thứ tự byte:     [1 ... 100] [101 ... 200] [201 ... 300]
Tại máy nhận:    [   thiếu  ] [   đã tới  ] [   đã tới  ]
Ứng dụng đọc:    chưa thể đọc byte 101 trở đi theo thứ tự
                         |
                         v
               chờ byte 1 ... 100 được phục hồi
~~~

Nếu một giao thức ghép nhiều loại thông điệp vào cùng TCP connection, một phần dữ liệu bị mất có thể làm chậm cả những thông điệp phía sau trên luồng đó. HTTP/2 chạy trên một TCP connection vẫn chịu ảnh hưởng của head-of-line blocking ở tầng TCP giữa các stream.

### Flow control và receive window bằng 0

TCP dùng receive window để bên nhận thông báo dung lượng bộ đệm còn có thể tiếp nhận. Nếu ứng dụng nhận đọc dữ liệu chậm, bộ đệm có thể đầy và bên nhận quảng bá cửa sổ bằng 0. Bên gửi phải ngừng gửi dữ liệu thông thường cho đến khi nhận được window update.

Persist timer giúp bên gửi thăm dò khi cửa sổ bằng 0, nhưng nó không làm ứng dụng nhận đọc nhanh hơn. Nếu tiến trình nhận bị treo hoặc không tiêu thụ dữ liệu, thời gian chờ có thể kéo dài.

### Congestion control và hàng đợi mạng

TCP điều chỉnh tốc độ gửi theo trạng thái tắc nghẽn. Khi phát hiện dấu hiệu congestion, TCP có thể giảm congestion window và giảm tốc độ truyền. Cơ chế này bảo vệ mạng khỏi việc nhiều bên gửi dữ liệu quá nhanh, nhưng có thể khiến dữ liệu của ứng dụng tới chậm hơn.

Độ trễ còn có thể tăng bởi:

- Hàng đợi ở router, switch, modem, access point hoặc máy chủ.
- Tranh chấp sóng và retransmission ở Wi-Fi.
- Đường truyền thay đổi, định tuyến lại hoặc thiết bị trung gian xử lý gói chậm.
- CPU bận, lịch chạy tiến trình và bộ đệm socket ở hai đầu.
- TLS, proxy, load balancer và các tầng trung gian của ứng dụng.

Không phải mọi độ trễ đều do TCP. Cần đo thời gian ở từng tầng để xác định nơi phát sinh chờ.

## 3. send() và ACK không phải thời điểm hoàn tất nghiệp vụ

Khi ứng dụng gọi send(), hệ điều hành thường chỉ xác nhận rằng một số byte đã được chấp nhận vào bộ đệm gửi cục bộ. Lệnh có thể trả về trước khi dữ liệu được truyền đi, trước khi peer nhận được dữ liệu và trước khi ứng dụng từ xa xử lý nó.

TCP ACK xác nhận byte đã được TCP ở đầu kia nhận theo sequence number. ACK không chứng minh:

- Tiến trình máy chủ đã gọi recv() và đọc dữ liệu.
- Ứng dụng đã phân tích thông điệp.
- Cơ sở dữ liệu đã commit thay đổi.
- Một lệnh điều khiển đã được thiết bị thực hiện.
- Máy chủ đã tạo và gửi phản hồi nghiệp vụ.

Ví dụ, client gửi lệnh chuyển tiền và nhận TCP ACK cho toàn bộ byte yêu cầu. Máy chủ vẫn có thể đang chờ xử lý, bị lỗi trước khi commit hoặc không gửi được phản hồi. Nếu ứng dụng cần biết giao dịch đã hoàn tất, nó cần phản hồi ở tầng nghiệp vụ và một deadline riêng cho thao tác đó.

Một ứng dụng cũng không nên coi việc đóng socket sau timeout là bằng chứng yêu cầu chưa được xử lý. Dữ liệu có thể đã tới máy chủ trước khi client đóng kết nối. Với thao tác có tác động, cần dùng request ID, idempotency key hoặc cơ chế tra cứu trạng thái để retry an toàn.

## 4. Deadline phải được quản lý ở tầng ứng dụng

Một deadline là thời điểm tuyệt đối mà sau đó kết quả không còn được chấp nhận cho thao tác hiện tại. Deadline khác với timeout cho một lần đọc hoặc một lần ghi.

Ví dụ, ứng dụng có tổng ngân sách 500 ms cho một request. Nếu đã dùng 300 ms để kết nối và gửi yêu cầu, nó chỉ còn 200 ms để chờ phản hồi và xử lý. Không nên bắt đầu lại một timeout 500 ms mới sau mỗi lần đọc một phần dữ liệu, vì tổng thời gian có thể vượt xa ngân sách ban đầu.

Một cách triển khai là tạo deadline bằng đồng hồ monotonic và tính thời gian còn lại trước mỗi thao tác chặn:

~~~python
import socket
import time

deadline = time.monotonic() + 0.5  # tổng ngân sách 500 ms

def remaining_time():
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Request deadline exceeded")
    return remaining

sock = socket.create_connection(("192.0.2.10", 9000),
                                timeout=remaining_time())

try:
    sock.settimeout(remaining_time())
    sock.sendall(b"STATUS?")

    sock.settimeout(remaining_time())
    response = sock.recv(4096)

    print("Response:", response)
finally:
    sock.close()
~~~

Đây là ví dụ minh họa cho một lần gửi và một lần nhận. Giao thức thực tế cần xử lý framing, partial read, xác thực phản hồi và tính lại thời gian còn lại trước mọi lần I/O. Nếu thao tác gồm nhiều bước hoặc nhiều dịch vụ, hãy truyền cùng deadline hoặc ngân sách thời gian còn lại xuống các bước tiếp theo.

Một số nguyên tắc thiết kế:

1. Đặt deadline tổng thể cho request hoặc thao tác nghiệp vụ.
2. Chia ngân sách cho kết nối, gửi, nhận và xử lý; tránh đặt timeout độc lập quá dài ở từng bước.
3. Dùng đồng hồ monotonic để đo thời gian trôi qua, không dựa vào đồng hồ lịch có thể bị chỉnh.
4. Khi deadline hết, hủy công việc đang chờ ở tầng ứng dụng nếu có thể và ngừng chấp nhận kết quả đã lỗi thời.
5. Ghi nhận trạng thái kết quả chưa rõ nếu yêu cầu có thể đã tới máy chủ.
6. Chỉ retry theo chính sách có giới hạn, có backoff và jitter; thao tác không lũy đẳng phải dùng khóa chống trùng.

Deadline của ứng dụng không làm TCP dừng tức thì mọi hoạt động retransmission ở bên dưới. Nó giúp ứng dụng quyết định không tiếp tục chờ hoặc không sử dụng kết quả đến muộn.

## 5. TCP_USER_TIMEOUT và các bộ định thời khác

Một số hệ điều hành cung cấp tùy chọn để giới hạn thời gian TCP giữ dữ liệu đã gửi nhưng chưa được xác nhận. Trên Linux, socket option **TCP_USER_TIMEOUT** cho phép ứng dụng đặt khoảng thời gian tối đa (mili giây) mà dữ liệu đã truyền có thể vẫn chưa được ACK trước khi TCP buộc đóng kết nối. Tùy chọn này cũng áp dụng trong một số tình huống dữ liệu bị giữ do receive window bằng 0.

TCP_USER_TIMEOUT hữu ích để giới hạn việc giữ một kết nối không tiến triển, nhưng không phải deadline end-to-end cho một yêu cầu:

- Nó theo dõi dữ liệu chưa được TCP xác nhận, không đo thời gian xử lý nghiệp vụ ở máy chủ.
- Nếu máy chủ đã ACK request nhưng chưa gửi response, User Timeout có thể không kích hoạt.
- Nó không bảo đảm dữ liệu được giao trước giá trị đã đặt; khi quá giới hạn, kết nối có thể bị đóng.
- Đây là tùy chọn phụ thuộc nền tảng; hành vi và API cần được kiểm tra trên hệ điều hành mục tiêu.

Phân biệt các cơ chế:

| Cơ chế | Mục đích | Không bảo đảm |
|---|---|---|
| RTO | Quyết định thời điểm TCP truyền lại dữ liệu chưa ACK. | Không đặt deadline hoàn tất request. |
| TCP_USER_TIMEOUT | Giới hạn thời gian dữ liệu chưa được ACK được giữ trong TCP. | Không xác nhận ứng dụng từ xa đã xử lý. |
| Keepalive | Kiểm tra peer trên kết nối nhàn rỗi bằng probe. | Không phải timeout cho response của một request. |
| Persist timer | Thăm dò khi peer quảng bá receive window bằng 0. | Không buộc ứng dụng nhận giải phóng bộ đệm. |
| Application deadline | Giới hạn tổng thời gian ứng dụng chấp nhận chờ kết quả. | Không bảo đảm mạng giao dữ liệu trong thời hạn. |

## 6. UDP có giải quyết được deadline không?

UDP không tự truyền lại datagram và không chặn ứng dụng chờ một byte bị mất ở đầu luồng như TCP. Vì vậy, với dữ liệu thời gian thực có thể thay thế, UDP cho phép ứng dụng bỏ qua thông điệp cũ và tiếp tục xử lý thông điệp mới.

Ví dụ, một ứng dụng điều khiển từ xa gửi vị trí mới của con trỏ 60 lần mỗi giây. Nếu một bản cập nhật bị mất, chờ truyền lại bản cũ có thể không hữu ích; bản cập nhật tiếp theo chứa vị trí mới hơn. UDP cho phép ứng dụng nhận các datagram độc lập và tự chọn bỏ qua dữ liệu đã quá hạn.

Tuy nhiên, UDP **không bảo đảm datagram đến trước deadline**. Datagrams vẫn có thể bị trễ do hàng đợi mạng, mất gói, định tuyến, tắc nghẽn, Wi-Fi hoặc lịch chạy của máy. UDP chỉ không tự thêm cơ chế retransmission và sắp xếp lại của TCP.

Nếu ứng dụng tự xây dựng retry trên UDP, nó có thể tái tạo chính độ trễ do chờ truyền lại. Nếu gửi quá nhanh, nó còn có thể làm tăng congestion và gây hại cho các luồng khác. Giao thức chạy trên UDP vẫn cần kiểm soát tốc độ và phản ứng với tắc nghẽn.

### Chọn theo loại dữ liệu

| Loại dữ liệu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Tệp, cấu hình, bản ghi cần đầy đủ | TCP hoặc giao thức tin cậy phù hợp | Thiếu byte thường làm kết quả không sử dụng được. |
| Lệnh nghiệp vụ cần xác nhận | TCP thường thuận tiện; cần ACK nghiệp vụ và deadline riêng | TCP không thay thế xác nhận xử lý của ứng dụng. |
| Vị trí, telemetry hoặc trạng thái mới thay thế trạng thái cũ | UDP có thể phù hợp | Có thể bỏ bản cập nhật cũ và tiếp tục với bản mới. |
| Âm thanh/video thời gian thực | Thường dùng RTP/UDP hoặc giao thức phù hợp | Có thể ưu tiên dữ liệu mới, dùng jitter buffer và che giấu mất gói. |
| Truyền dữ liệu tin cậy qua UDP | Giao thức tầng trên như QUIC | Tự bổ sung stream tin cậy, ACK và congestion control trên UDP. |

Lựa chọn không chỉ dựa vào tốc độ. Hãy xác định dữ liệu có thể bị bỏ hay không, mức độ trễ tối đa, hậu quả khi mất gói và liệu ứng dụng có thể phục hồi hoặc tái tạo trạng thái mới nhất.

## 7. Dữ liệu thời gian thực: bỏ dữ liệu cũ và giữ dữ liệu mới

Với dữ liệu có tính cập nhật liên tục, ứng dụng có thể gắn sequence number hoặc timestamp vào mỗi datagram. Bên nhận so sánh với trạng thái hiện tại và bỏ qua thông điệp cũ hoặc đã quá hạn.

Ví dụ:

~~~text
Datagram #101: vị trí = (10, 20), timestamp = t1
Datagram #102: vị trí = (12, 21), timestamp = t2
Datagram #103: vị trí = (14, 23), timestamp = t3

Nếu #101 tới sau #103:
    bỏ #101 vì trạng thái mới hơn đã được áp dụng
~~~

Cách này phù hợp khi mỗi thông điệp biểu diễn trạng thái mới nhất, như vị trí, nhiệt độ hiện tại hoặc trạng thái cảm biến. Nó không phù hợp với sự kiện phải xử lý đủ từng cái, như lệnh tăng số dư, giao dịch hoặc chuỗi thao tác phụ thuộc nhau.

Với âm thanh và video, ứng dụng có thể dùng jitter buffer để cân bằng giữa phát đúng thứ tự và độ trễ. Buffer quá lớn làm tăng độ trễ đầu cuối; buffer quá nhỏ dễ phát ra tiếng giật hoặc mất khung hình khi mạng biến động. Forward Error Correction (FEC), concealment hoặc retransmission có giới hạn có thể giúp phục hồi một phần dữ liệu, nhưng mọi cơ chế phục hồi đều cần được cân nhắc theo deadline phát lại.

## 8. QUIC và các giao thức chạy trên UDP

Không phải mọi giao thức sử dụng UDP đều là best-effort thuần túy ở tầng ứng dụng. QUIC chạy trên UDP nhưng tự triển khai các cơ chế như ACK, retransmission, congestion control và stream tin cậy.

QUIC có thể tránh head-of-line blocking giữa các stream độc lập ở tầng truyền tải: mất dữ liệu của một stream không nhất thiết ngăn dữ liệu đã nhận đầy đủ của stream khác được giao cho ứng dụng. Tuy nhiên, dữ liệu bên trong một stream tin cậy vẫn có thứ tự; thiếu dữ liệu trước đó vẫn có thể chặn phần sau của chính stream đó.

Vì vậy, QUIC không biến mạng thành hệ thống có deadline chắc chắn. Nó thay đổi cách tổ chức stream và xử lý mất gói, nhưng vẫn phải đối mặt với congestion, RTT, retransmission và thời gian xử lý. Ứng dụng vẫn cần deadline và chính sách hủy hoặc bỏ dữ liệu lỗi thời.

## 9. Chẩn đoán độ trễ bằng tcpdump và Wireshark

Khi một request TCP vượt quá deadline, cần xác định thời gian bị tiêu tốn ở đâu: thiết lập kết nối, gửi dữ liệu, chờ ACK, chờ phản hồi hay xử lý ứng dụng.

Có thể bắt lưu lượng trên máy client:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w deadline-debug.pcap \
  'host 192.0.2.10 and tcp port 9000'
~~~

Trong Wireshark, dùng các filter sau để tìm dấu hiệu:

| Display filter | Ý nghĩa |
|---|---|
| **tcp.stream == 0** | Giới hạn vào một TCP stream cụ thể; thay 0 bằng stream index cần xem. |
| **tcp.analysis.retransmission** | Segment bị Wireshark nhận diện là retransmission. |
| **tcp.analysis.fast_retransmission** | Fast retransmission được nhận diện. |
| **tcp.analysis.duplicate_ack** | ACK trùng lặp; có thể liên quan đến mất hoặc sai thứ tự segment. |
| **tcp.analysis.zero_window** | Peer quảng bá receive window bằng 0. |
| **tcp.analysis.window_update** | Peer thông báo receive window thay đổi. |
| **tcp.flags.reset == 1** | Segment có cờ RST. |

Quy trình điều tra:

1. Chọn đúng TCP stream bằng địa chỉ IP và cổng của hai đầu.
2. Xác định thời điểm bắt đầu kết nối, hoàn tất handshake và gửi request.
3. Theo dõi sequence number và ACK number để biết dữ liệu đã được xác nhận đến đâu.
4. Tìm khoảng trống giữa lần gửi đầu và retransmission; so sánh với RTT và thời gian deadline.
5. Kiểm tra zero window và window update để phát hiện ứng dụng nhận đọc dữ liệu chậm.
6. Xác định thời điểm client nhận byte phản hồi đầu tiên và byte cuối cùng; phân biệt thời gian tới byte đầu tiên với thời gian nhận toàn bộ response.
7. Đối chiếu capture với log ứng dụng, thời gian xử lý máy chủ và thời điểm database commit.
8. Nếu có thể, bắt gói ở cả hai đầu để xác định gói hoặc ACK bị mất ở đoạn nào.

Wireshark suy ra retransmission từ các gói nhìn thấy trong capture. Nếu capture bị thiếu gói hoặc bắt đầu giữa một kết nối, một số phân tích có thể không chính xác. Một segment bị đánh dấu retransmission không tự nó chứng minh nguyên nhân là đường truyền; hãy đối chiếu capture ở hai đầu và thống kê giao diện mạng.

Đừng chỉ đo RTT rồi kết luận request sẽ hoàn thành trong khoảng RTT đó. RTT đo thời gian khứ hồi của gói ở tầng mạng; request còn có thể chờ xử lý ứng dụng, truy vấn cơ sở dữ liệu, hàng đợi và phản hồi.

## 10. Thiết kế chính sách timeout và retry

Một chính sách timeout tốt cần gắn với ý nghĩa nghiệp vụ:

- **Deadline tổng thể:** thời điểm cuối cùng mà kết quả còn có ích.
- **Connect timeout:** giới hạn thời gian chờ thiết lập TCP connection.
- **Read/write timeout:** giới hạn một thao tác I/O chặn.
- **Server processing deadline:** giới hạn thời gian máy chủ dành cho xử lý yêu cầu.
- **Retry budget:** giới hạn số lần thử lại hoặc tổng thời gian dành cho retry.

Khi deadline hết, client cần quyết định rõ:

- Dừng chờ và hiển thị trạng thái timeout.
- Hủy tác vụ phía client hoặc gửi tín hiệu hủy nếu giao thức hỗ trợ.
- Ghi nhận kết quả chưa rõ nếu request có thể đã được xử lý.
- Tra cứu hoặc retry bằng cùng request ID nếu thao tác có cơ chế idempotency.
- Bỏ phản hồi đến muộn nếu nó không còn phù hợp với trạng thái hiện tại.

Không retry tất cả lỗi theo cùng một cách. Lỗi xác thực hoặc dữ liệu không hợp lệ thường không thể giải quyết bằng retry. Lỗi tạm thời có thể retry với backoff và jitter, nhưng phải tôn trọng deadline và giới hạn tốc độ. Với thao tác không lũy đẳng, retry cần khóa chống trùng hoặc cơ chế tra cứu kết quả để tránh thực hiện tác động hai lần.

## 11. Những nhầm lẫn thường gặp

- **TCP tin cậy nên dữ liệu luôn đến đúng hạn.** Sai; TCP ưu tiên luồng byte đầy đủ và có thứ tự, không bảo đảm thời gian giao.
- **send() thành công nghĩa là máy chủ đã nhận và xử lý dữ liệu.** Sai; dữ liệu có thể chỉ mới được chấp nhận vào bộ đệm gửi cục bộ.
- **TCP ACK xác nhận giao dịch nghiệp vụ đã hoàn tất.** Sai; ACK xác nhận byte ở tầng TCP.
- **RTO là deadline tối đa của request.** Sai; RTO điều khiển retransmission và có thể thay đổi theo điều kiện mạng.
- **UDP bảo đảm độ trễ thấp.** Sai; UDP không tự retransmit nhưng datagram vẫn có thể bị trễ hoặc mất.
- **Dùng UDP thì không cần congestion control.** Sai; ứng dụng hoặc giao thức tầng trên vẫn phải phản ứng với tắc nghẽn.
- **Đóng TCP socket khi timeout chứng minh server chưa thực hiện request.** Sai; server có thể đã xử lý trước khi kết nối bị đóng.
- **QUIC chạy trên UDP nên không có retransmission.** Sai; QUIC có cơ chế truyền tin cậy riêng cho các stream tin cậy.

## Kết luận

TCP cung cấp luồng byte tin cậy và có thứ tự, nhưng retransmission, head-of-line blocking, flow control và congestion control có thể khiến dữ liệu đến sau thời hạn ứng dụng cần. TCP ACK cũng không xác nhận nghiệp vụ đã hoàn tất. Hãy đặt deadline tổng thể ở tầng ứng dụng, đo thời gian theo từng giai đoạn và thiết kế retry an toàn. UDP có thể phù hợp với dữ liệu mới thay thế dữ liệu cũ, nhưng bản thân UDP cũng không bảo đảm deadline; ứng dụng vẫn phải quản lý mất gói, tốc độ gửi và độ trễ theo yêu cầu thực tế.
