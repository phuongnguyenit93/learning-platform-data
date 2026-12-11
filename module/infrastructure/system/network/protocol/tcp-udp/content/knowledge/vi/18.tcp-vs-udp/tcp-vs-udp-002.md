# So sánh chi phí bắt tay, phần đầu và trạng thái kết nối

TCP và UDP đều chuyển dữ liệu ứng dụng qua IP, nhưng chi phí vận hành khác nhau. TCP cần thiết lập và duy trì trạng thái kết nối để cung cấp luồng byte có thứ tự, ACK, retransmission, flow control và congestion control. UDP gửi datagram độc lập với header nhỏ hơn và không có handshake vận chuyển bắt buộc; ứng dụng tự quyết định có cần xác nhận, gửi lại hoặc quản lý phiên hay không.

Vì vậy, TCP thường có thêm chi phí thiết lập kết nối, header và trạng thái cho từng kết nối. UDP có chi phí vận chuyển tối thiểu thấp hơn, đặc biệt với thông điệp nhỏ hoặc trao đổi ngắn. Tuy nhiên, điều đó không có nghĩa UDP luôn nhanh hơn hoặc rẻ hơn trong toàn bộ ứng dụng. Nếu ứng dụng phải tự thêm ACK, retry, sequence number, bảo mật và congestion control, phần chi phí tự triển khai có thể lớn hơn lợi ích ban đầu.

Bài học này so sánh ba nhóm chi phí: **bắt tay và độ trễ khởi tạo**, **header và overhead trên đường truyền**, **trạng thái và tài nguyên tại hai đầu**. Sau đó ta xem xét cách tính gần đúng, ảnh hưởng của tái sử dụng kết nối, các trường hợp thực tế và quy trình lựa chọn giao thức.

## 1. Chi phí bắt tay và thời gian trước khi gửi dữ liệu

### TCP cần thiết lập kết nối

Trước khi truyền dữ liệu thông thường, TCP thiết lập kết nối bằng three-way handshake:

~~~text
Client                                      Server
  |                                           |
  |---------------- SYN -------------------->|
  |                                           |
  |<------------- SYN + ACK -----------------|
  |                                           |
  |---------------- ACK -------------------->|
  |                                           |
  |========== Kết nối TCP sẵn sàng ===========|
~~~

Quy trình này đồng bộ số thứ tự ban đầu và xác nhận hai phía có thể trao đổi segment TCP. Trong điều kiện mạng bình thường, việc thiết lập kết nối cần khoảng một RTT (round-trip time) trước khi client có thể gửi dữ liệu ứng dụng theo cách thông thường.

Ví dụ, nếu RTT giữa client và server là 40 ms, riêng handshake TCP có thể thêm xấp xỉ 40 ms trước khi dữ liệu ứng dụng bắt đầu. Đây là ước lượng lý tưởng hóa; thời gian thực tế còn phụ thuộc xử lý máy chủ, mất gói, retransmission SYN, queueing và đường truyền.

Khi kết nối đã mở, nhiều lần gửi tiếp theo có thể dùng lại cùng kết nối. Ứng dụng không phải trả lại chi phí handshake cho từng thông điệp nếu connection pool hoặc cơ chế keep-alive giữ kết nối hoạt động.

### UDP có thể gửi ngay datagram đầu tiên

UDP không có handshake ở tầng vận chuyển. Khi ứng dụng đã biết địa chỉ IP và port đích, nó có thể gửi datagram đầu tiên:

~~~text
Client                                      Server
  |                                           |
  |------------ UDP datagram ---------------->|
  |                                           |
  |<----------- UDP response -----------------|
  |                                           |
~~~

Không có SYN, SYN-ACK và ACK để mở kết nối trước khi gửi. Nếu server cần phản hồi, ứng dụng gửi một datagram khác. Nếu cần xác nhận rằng thông điệp đã được nhận hoặc xử lý, ứng dụng phải tự định nghĩa ACK ở tầng ứng dụng.

UDP socket cũng có thể gọi connect(), nhưng thao tác đó chỉ đặt peer mặc định và cấu hình hành vi socket cục bộ. Nó không thực hiện handshake từ xa, không chứng minh port đích đang mở và không tạo độ tin cậy như TCP.

### So sánh độ trễ khởi tạo

| Công đoạn | TCP | UDP thuần |
|---|---|---|
| Tạo socket cục bộ | Có | Có |
| Thiết lập trạng thái peer ở tầng vận chuyển | Three-way handshake | Không cần |
| Thời gian trước datagram/segment ứng dụng đầu tiên | Thường khoảng 1 RTT cho handshake, chưa tính các bước khác | Có thể gửi ngay sau khi có địa chỉ đích |
| Xác nhận peer sẵn sàng ở tầng vận chuyển | Có trong handshake TCP | Không |
| Xác nhận ứng dụng đã xử lý thông điệp | Không được bảo đảm chỉ bởi handshake; cần phản hồi ứng dụng nếu cần | Cần phản hồi ứng dụng nếu cần |

UDP loại bỏ chi phí handshake vận chuyển, nhưng không loại bỏ độ trễ của IP routing, queueing, DNS, xử lý ứng dụng hay việc chờ phản hồi. Nếu ứng dụng UDP gửi request rồi chờ response, thời gian khứ hồi của trao đổi vẫn tồn tại.

## 2. TLS và giao thức ứng dụng có thể thêm chi phí

So sánh TCP với UDP cần phân biệt handshake vận chuyển và handshake bảo mật. Một ứng dụng HTTPS truyền thống thường dùng TCP rồi TLS:

~~~text
DNS lookup (nếu cần)
    |
TCP three-way handshake
    |
TLS handshake
    |
HTTP request / response
~~~

Với TLS 1.3, handshake đầy đủ thường cần thêm một RTT sau khi TCP kết nối được thiết lập, tùy cách triển khai và cấu hình. Do đó, một kết nối HTTPS TCP mới có thể mất nhiều hơn một RTT trước khi dữ liệu ứng dụng được trao đổi an toàn. Session resumption và các kỹ thuật tối ưu có thể giảm chi phí này.

UDP thuần không tự cung cấp mã hóa hoặc xác thực. Nếu ứng dụng cần bảo mật, nó phải dùng một giao thức bảo mật phù hợp. **QUIC** là ví dụ quan trọng: QUIC chạy trên UDP nhưng có handshake bảo mật dựa trên TLS 1.3, quản lý kết nối, ACK, retransmission và congestion control ở tầng QUIC. Vì vậy, “dùng UDP” không đồng nghĩa “không có handshake” khi xét toàn bộ stack.

### TCP Fast Open và dữ liệu sớm

Một số hệ thống có thể dùng TCP Fast Open để gửi một phần dữ liệu cùng SYN trong những điều kiện nhất định, dựa trên cookie và hỗ trợ của hai đầu. Đây là tối ưu đặc biệt, không phải hành vi mặc định có thể giả định ở mọi client, server hoặc middlebox. Dữ liệu sớm cũng cần cân nhắc replay và ngữ nghĩa thao tác.

Tương tự, TLS 1.3 0-RTT có thể cho phép gửi dữ liệu sớm trong một số lần kết nối được resume. Dữ liệu 0-RTT có rủi ro replay, nên chỉ phù hợp với thao tác được thiết kế an toàn khi có thể phát lại.

Khi đo độ trễ, cần ghi rõ đang đo TCP handshake, TLS handshake hay thời gian đến phản hồi ứng dụng. Nếu gộp tất cả thành “thời gian kết nối”, khó xác định giao thức hoặc công đoạn nào tạo ra độ trễ.

## 3. Kích thước header: TCP và UDP

Header là phần dữ liệu điều khiển được thêm vào mỗi segment hoặc datagram. Với IPv4, header IP cơ bản thường là 20 byte; với IPv6, header cơ bản là 40 byte. Phần header IP này dùng chung cho cả TCP và UDP, chưa tính extension header của IPv6 hoặc IP options của IPv4.

| Thành phần | Kích thước tối thiểu/thông thường |
|---|---:|
| IPv4 header không có options | 20 byte |
| IPv6 base header | 40 byte |
| UDP header | 8 byte |
| TCP header tối thiểu | 20 byte |
| TCP options | Có thể làm header TCP dài hơn; tối đa header TCP là 60 byte |

Với IPv4 không options:

- IPv4 + UDP có ít nhất 28 byte header ở tầng IP và UDP.
- IPv4 + TCP có ít nhất 40 byte header ở tầng IP và TCP.

Với IPv6 base header:

- IPv6 + UDP có ít nhất 48 byte.
- IPv6 + TCP có ít nhất 60 byte.

Các con số trên chưa tính header tầng liên kết như Ethernet, VLAN, tunnel, mã hóa, extension header IPv6, TCP options hoặc dữ liệu điều khiển khác. TCP thường sử dụng options như MSS, window scaling, SACK permitted và timestamps để hỗ trợ hiệu năng hoặc độ tin cậy; các options này làm header TCP thực tế lớn hơn mức tối thiểu.

### Ví dụ tỷ lệ overhead

Giả sử ứng dụng gửi payload 20 byte qua IPv4, bỏ qua header tầng liên kết và TCP options:

| Giao thức | Header IP + transport | Payload | Tổng kích thước IP | Tỷ lệ header trong gói |
|---|---:|---:|---:|---:|
| UDP/IPv4 | 28 byte | 20 byte | 48 byte | khoảng 58,3% |
| TCP/IPv4 tối thiểu | 40 byte | 20 byte | 60 byte | khoảng 66,7% |

Với payload là 1.000 byte, cùng các header tối thiểu sẽ tạo tỷ lệ overhead thấp hơn nhiều:

| Giao thức | Header IP + transport | Payload | Tổng kích thước IP | Tỷ lệ header trong gói |
|---|---:|---:|---:|---:|
| UDP/IPv4 | 28 byte | 1.000 byte | 1.028 byte | khoảng 2,7% |
| TCP/IPv4 tối thiểu | 40 byte | 1.000 byte | 1.040 byte | khoảng 3,8% |

Điều này cho thấy chênh lệch header quan trọng hơn tương đối với nhiều thông điệp nhỏ. Với luồng dữ liệu lớn, chi phí header thường được phân bổ trên nhiều byte payload. Tuy nhiên, TCP còn có ACK, window update, retransmission và các segment điều khiển; tổng overhead thực tế phụ thuộc kiểu trao đổi.

## 4. TCP có thể tạo thêm lưu lượng điều khiển

Ngoài header trên segment mang dữ liệu, TCP có thể trao đổi các segment không mang payload ứng dụng hoặc mang rất ít dữ liệu:

- SYN, SYN-ACK và ACK trong quá trình mở kết nối.
- ACK để xác nhận dữ liệu nhận được.
- FIN và ACK khi đóng kết nối có trật tự.
- RST khi kết nối bị reset.
- Window update để báo thay đổi receive window.
- Retransmission khi segment hoặc ACK bị mất.
- Các segment điều khiển liên quan đến congestion control và duy trì trạng thái.

ACK có thể được trì hoãn hoặc gộp theo quy tắc TCP, nên không nhất thiết mỗi segment dữ liệu đều có một ACK riêng ngay lập tức. SACK và các TCP options cũng có thể giúp giảm lượng dữ liệu phải gửi lại khi mất gói.

UDP thuần chỉ có header 8 byte cho mỗi datagram và không tự gửi ACK. Nhưng nếu ứng dụng UDP cần xác nhận, retry hoặc đồng bộ trạng thái, nó sẽ tạo thêm datagram điều khiển riêng. Khi đó, cần tính cả các thông điệp ứng dụng bổ sung vào tổng chi phí.

### Một request-response ngắn

~~~text
TCP, kết nối mới:
  SYN
  SYN-ACK
  ACK
  DATA request
  ACK / DATA response (tùy thời điểm và cơ chế ACK)
  FIN / ACK khi đóng nếu kết thúc kết nối

UDP:
  DATA request
  DATA response (nếu ứng dụng yêu cầu phản hồi)
~~~

Sơ đồ chỉ mô tả các bước khái niệm; TCP có thể piggyback ACK với dữ liệu, trì hoãn ACK hoặc giữ kết nối để dùng lại. Nếu TCP connection đã được mở và tái sử dụng, chi phí SYN/SYN-ACK/ACK không lặp cho từng request. Vì vậy, so sánh một TCP connection mới cho mỗi request với một UDP datagram thường sẽ phóng đại chi phí của TCP trong ứng dụng có connection reuse.

## 5. Trạng thái kết nối và tài nguyên ở hai đầu

### TCP duy trì trạng thái theo từng kết nối

TCP là giao thức hướng kết nối. Mỗi kết nối có trạng thái riêng ở hai đầu. Tùy hệ điều hành và triển khai, trạng thái đó có thể gồm:

- Endpoint cục bộ và từ xa: địa chỉ IP, port và giao thức.
- Trạng thái TCP như SYN-SENT, ESTABLISHED, FIN-WAIT, CLOSE-WAIT hoặc TIME-WAIT.
- Sequence number và acknowledgment number.
- Send buffer và receive buffer.
- Advertised receive window và trạng thái flow control.
- Ước lượng RTT, retransmission timer và trạng thái retransmission.
- Congestion window, slow-start threshold và các tham số congestion control.
- Thông tin TCP options được thương lượng hoặc sử dụng.

Server có thể phục vụ nhiều kết nối TCP đồng thời trên cùng port lắng nghe. Mỗi kết nối được phân biệt bằng endpoint của hai phía và có trạng thái riêng. Khi số kết nối đồng thời tăng, bộ nhớ cho socket buffer, cấu trúc trạng thái, timer và chi phí scheduling cũng có thể tăng.

Không phải mọi hệ điều hành cấp phát đúng cùng một lượng bộ nhớ cố định cho mỗi kết nối. Buffer có thể được cấp phát động, chia sẻ hoặc điều chỉnh theo tải. Vì vậy, không nên nhân một con số bộ nhớ giả định với số kết nối để dự báo dung lượng; cần đo trên hệ điều hành và workload thực tế.

### UDP ít trạng thái ở tầng vận chuyển

UDP không thiết lập trạng thái kết nối tin cậy cho mỗi cặp peer. Một UDP socket được bind có thể nhận datagram từ nhiều địa chỉ nguồn và gửi đến nhiều peer bằng sendto. Tầng UDP không duy trì sequence space, ACK state, retransmission timer hay congestion window cho từng phiên như TCP.

Tuy vậy, UDP không có nghĩa là hệ thống hoàn toàn không có trạng thái:

- Socket UDP vẫn có trạng thái cục bộ, buffer nhận/gửi, địa chỉ bind và quyền truy cập.
- Một UDP socket đã connect vẫn lưu peer mặc định ở phía cục bộ.
- NAT và firewall có thể tạo mapping hoặc state theo luồng UDP và timeout chúng sau một khoảng không hoạt động.
- Ứng dụng có thể duy trì session, sequence number, timeout, retransmission, xác thực và trạng thái nghiệp vụ riêng.
- Giao thức chạy trên UDP như QUIC duy trì trạng thái kết nối phong phú ở tầng giao thức đó.

Vì thế, lợi ích của UDP là tầng UDP không bắt buộc quản lý stateful reliable connection như TCP. Nếu ứng dụng cần tính năng tương đương, state có thể được chuyển lên tầng ứng dụng.

### So sánh trạng thái và tài nguyên

| Hạng mục | TCP | UDP thuần |
|---|---|---|
| Trạng thái kết nối peer ở tầng vận chuyển | Có, theo từng kết nối | Không bắt buộc |
| Sequence/ACK state | Có | Không |
| Retransmission timer ở tầng vận chuyển | Có | Không |
| Congestion state ở tầng vận chuyển | Có | Không |
| Send/receive socket buffer | Có | Có |
| Server nhận nhiều peer trên một socket | Thường qua nhiều accepted connection/socket | Có thể nhận nhiều peer qua cùng socket bind |
| Trạng thái phiên ứng dụng | Có thể có | Có thể có nếu ứng dụng cần |
| State do NAT/firewall tạo | Có thể có | Có thể có |

## 6. Chi phí đóng kết nối và thời gian giữ tài nguyên

TCP có quy trình đóng kết nối có trật tự, thường dùng FIN và ACK ở hai chiều. Sau khi đóng, một endpoint có thể giữ trạng thái TIME-WAIT trong một khoảng thời gian theo quy tắc TCP để xử lý segment cũ và bảo vệ việc tái sử dụng endpoint. TIME-WAIT thường xuất hiện ở phía chủ động đóng kết nối, nhưng chi tiết phụ thuộc cách đóng và hệ điều hành.

Nếu ứng dụng tạo kết nối TCP mới cho từng request ngắn, nó có thể tạo nhiều handshake và teardown, đồng thời tăng số socket ở các trạng thái đóng chờ. Điều này làm tăng tải CPU, bộ nhớ và áp lực lên port ephemeral hoặc bảng trạng thái mạng.

UDP không có FIN handshake. Đóng UDP socket là thao tác cục bộ; không có thông điệp đóng bắt buộc gửi đến peer. Tuy nhiên, NAT mapping và trạng thái firewall có thể tồn tại đến khi timeout. Ứng dụng cũng cần tự hết hạn session để tránh giữ dữ liệu và tài nguyên lâu hơn cần thiết.

### Connection reuse làm thay đổi phép so sánh

Một HTTP client dùng connection pooling hoặc keep-alive có thể gửi nhiều request qua cùng một TCP connection. Chi phí handshake được chia sẻ trên nhiều request:

~~~text
TCP connection được mở một lần
    |
    +-- Request 1 / Response 1
    +-- Request 2 / Response 2
    +-- Request 3 / Response 3
    +-- ...
    |
TCP connection được đóng khi không còn cần
~~~

Trong trường hợp này, chi phí handshake trên mỗi request giảm khi số request dùng chung kết nối tăng. Nếu connection tồn tại lâu và mang nhiều dữ liệu, chênh lệch chi phí khởi tạo so với UDP thuần có thể nhỏ so với tổng thời gian truyền và xử lý.

Ngược lại, với hàng triệu thông điệp nhỏ gửi một lần đến nhiều peer, UDP có thể tránh chi phí mở và duy trì từng TCP connection. Nhưng nếu ứng dụng cần reliability, bảo mật, kiểm soát tắc nghẽn hoặc phiên, hãy tính chi phí của các cơ chế đó trước khi kết luận.

## 7. Độ trễ, thông lượng và chi phí CPU

Không thể dự đoán hiệu năng chỉ từ kích thước header hoặc số bước handshake. Cần xét workload:

**Thông điệp nhỏ, trao đổi một lần.** UDP có thể có lợi vì gửi ngay, header transport nhỏ và không cần thiết lập kết nối. TCP mới phải trả handshake và có thể thêm teardown nếu đóng ngay.

**Luồng dữ liệu dài.** TCP có thể tận dụng congestion control, window scaling, ACK, retransmission và tối ưu của hệ điều hành/NIC. Chi phí handshake được phân bổ trên nhiều dữ liệu. UDP thuần có ít overhead vận chuyển hơn nhưng ứng dụng phải điều chỉnh tốc độ gửi và xử lý mất gói.

**Nhiều request trên cùng peer.** TCP connection reuse giúp amortize handshake. UDP vẫn không cần connection handshake, nhưng một giao thức ứng dụng có thể cần session setup, xác thực hoặc trao đổi trạng thái riêng.

**Mạng có mất gói hoặc RTT biến động.** TCP tự điều chỉnh retransmission và congestion control. UDP không tự phục hồi; nếu ứng dụng không xử lý mất gói, kết quả có thể thiếu dữ liệu. Nếu ứng dụng tự retransmit quá mạnh, CPU và băng thông có thể tăng hơn TCP.

**Số lượng peer rất lớn.** TCP phải duy trì state cho mỗi kết nối; UDP socket có thể phục vụ nhiều peer, nhưng ứng dụng vẫn phải giới hạn session, buffer và tốc độ. Một UDP server không có connection state không đồng nghĩa không có chi phí cho mỗi datagram.

CPU cũng phụ thuộc vào kích thước gói, số packet mỗi giây, syscall, copy dữ liệu, mã hóa, checksum offload, batching và cách triển khai. UDP có thể giảm một số công việc tầng vận chuyển nhưng giao thức ứng dụng tự viết có thể tăng chi phí parsing, ACK, timer và quản lý trạng thái.

## 8. Ví dụ định lượng để so sánh

Giả sử một ứng dụng gửi 100 request nhỏ đến cùng một server. RTT là 30 ms, mỗi request cần một response và mỗi request có payload 100 byte. Ta chỉ xét độ trễ khởi tạo và header tối thiểu, chưa tính xử lý server, TLS, Ethernet, ACK TCP chi tiết hoặc mất gói.

### Trường hợp A: TCP mở kết nối mới cho từng request

Mỗi request cần một handshake TCP trước khi gửi dữ liệu ứng dụng. Nếu đóng kết nối sau response, còn có thêm lưu lượng teardown. Chi phí khởi tạo xấp xỉ 100 lần một RTT handshake.

### Trường hợp B: TCP tái sử dụng một kết nối

Chỉ cần một handshake TCP cho 100 request. Các request tiếp theo dùng kết nối đã mở, dù vẫn chịu flow control, congestion control, ACK và các chi phí segment liên quan.

### Trường hợp C: UDP request-response

Ứng dụng gửi 100 datagram request và nhận 100 datagram response. Không có handshake UDP; nếu cần xác nhận, response chính là thông điệp ứng dụng xác nhận theo định nghĩa của giao thức. Nếu cần chống mất hoặc chống trùng, phải tính thêm ACK/retry state và timeout.

| Mô hình | Số lần handshake TCP | Header transport tối thiểu |
|---|---:|---:|
| TCP connection mới cho mỗi request | 100 | TCP 20 byte, chưa tính options |
| TCP connection dùng lại | 1 | TCP 20 byte, chưa tính options |
| UDP thuần | 0 | UDP 8 byte |

Không thể suy ra tổng thời gian chỉ bằng phép nhân 100 × RTT: nhiều request có thể chạy song song, TCP có thể gửi dữ liệu trước khi teardown, server có thể xử lý đồng thời và kết nối reuse có thể pipeline hoặc multiplex ở tầng ứng dụng. Bảng chỉ cho thấy connection reuse làm giảm số handshake như thế nào.

### Ước lượng overhead header cho 100 request

Nếu mỗi request có một datagram/segment mang 100 byte payload, bỏ qua response và các segment điều khiển:

- UDP/IPv4 tối thiểu: 100 × (20 byte IP + 8 byte UDP) = 2.800 byte header.
- TCP/IPv4 tối thiểu: 100 × (20 byte IP + 20 byte TCP) = 4.000 byte header.

Đây chỉ là overhead header của 100 gói mang dữ liệu theo giả định một request mỗi gói. Nó chưa cộng SYN, ACK, FIN, retransmission, TCP options, phản hồi, IP fragmentation, Ethernet hoặc tunnel. Không dùng con số này như dự báo tổng băng thông của một ứng dụng thật nếu chưa đo packetization và traffic pattern.

## 9. Khi nào chi phí UDP có thể tăng trở lại?

Một ứng dụng bắt đầu với UDP thuần có thể dần bổ sung:

- Sequence number để phát hiện mất hoặc đảo thứ tự.
- ACK/NACK để xác nhận nhận dữ liệu.
- Retransmission và timeout để khôi phục datagram bị mất.
- Congestion control để điều chỉnh tốc độ gửi.
- Flow control hoặc giới hạn receive window để tránh làm tràn buffer.
- Session ID, handshake ứng dụng và xác thực peer.
- Mã hóa, integrity protection và quản lý khóa.
- Duplicate suppression và idempotency để xử lý retransmission an toàn.

Các tính năng đó có thể tạo thêm packet điều khiển, timer, trạng thái, bộ đệm và CPU. Nếu giao thức UDP tự triển khai đã gần giống một reliable transport, nên đánh giá liệu dùng một giao thức đã được kiểm chứng như TCP hoặc QUIC có đơn giản và an toàn hơn không.

QUIC đặc biệt đáng chú ý vì chạy trên UDP nhưng cung cấp stream, reliability, congestion control, mã hóa tích hợp và multiplexing. Do đó, khi so sánh “TCP hay UDP”, phải xác định đang nói về UDP thuần hay một giao thức tầng cao chạy trên UDP.

## 10. Quy trình lựa chọn TCP hay UDP theo chi phí

Hãy đánh giá theo yêu cầu của ứng dụng:

1. **Độ dài phiên:** một thông điệp đơn lẻ, nhiều request ngắn hay một luồng dài?
2. **Số peer đồng thời:** server cần giữ bao nhiêu kết nối hoặc session?
3. **Độ nhạy với RTT khởi tạo:** có chấp nhận thêm khoảng một RTT cho TCP handshake không?
4. **Khả năng tái sử dụng kết nối:** có thể dùng connection pooling, keep-alive hoặc multiplexing không?
5. **Kích thước và tần suất gói:** payload nhỏ gửi thường xuyên có làm header và packet-per-second overhead trở nên quan trọng không?
6. **Độ tin cậy và thứ tự:** ứng dụng có cần mọi byte/thông điệp theo thứ tự hay có thể bỏ một số datagram?
7. **Congestion control:** ai chịu trách nhiệm điều chỉnh tốc độ gửi khi mạng quá tải?
8. **Bảo mật:** cần TLS trên TCP, DTLS cho datagram hay QUIC với TLS tích hợp?
9. **Tài nguyên:** đo socket state, buffer, CPU, timer, memory và port usage trong workload thực tế.
10. **Khả năng vận hành:** firewall, NAT, load balancer và công cụ giám sát của môi trường hỗ trợ giao thức ra sao?

### Gợi ý theo tình huống

| Tình huống | Lựa chọn thường hợp lý | Lý do |
|---|---|---|
| API, truyền tệp, cơ sở dữ liệu cần dữ liệu đầy đủ và đúng thứ tự | TCP | Reliability và stream semantics có sẵn; có thể reuse connection. |
| Telemetry hoặc truy vấn nhỏ có thể chấp nhận mất và cần gửi ngay | UDP | Không cần handshake vận chuyển; ứng dụng có thể bỏ datagram lỗi thời. |
| Media thời gian thực cần kiểm soát jitter và mất gói | UDP với giao thức media phù hợp | Ứng dụng quyết định deadline playout và cách xử lý mất; vẫn cần kiểm soát tắc nghẽn. |
| Web hiện đại cần multiplexing và giảm một số chi phí kết nối | Có thể cân nhắc QUIC/HTTP/3 | QUIC chạy trên UDP nhưng cung cấp reliability, TLS và congestion control. |
| Giao thức nội bộ cần đơn giản, có nhiều request cùng server | TCP với connection pool | Handshake được chia sẻ trên nhiều request, giảm độ phức tạp tự quản lý reliability. |

Đây là gợi ý ban đầu, không phải luật tuyệt đối. Đo trên mạng mục tiêu và kiểm tra semantics của ứng dụng trước khi chọn.

## 11. Đo và chẩn đoán chi phí thực tế

### Đo handshake TCP

Trong Wireshark, lọc SYN ban đầu:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

Đối chiếu SYN với SYN-ACK để ước lượng thời gian phản hồi handshake. Sau đó xác định ACK hoàn tất handshake và thời điểm segment dữ liệu ứng dụng đầu tiên xuất hiện. Nếu dùng TLS, quan sát riêng TLS ClientHello/ServerHello và các bước tiếp theo để phân biệt chi phí TCP với TLS.

### So sánh header và packet rate

Wireshark có thể hiển thị TCP header length, UDP length, IP total length và payload length. Hãy kiểm tra:

- Kích thước TCP header và các options.
- Số segment ACK-only, SYN, FIN và retransmission.
- Kích thước UDP datagram và tỷ lệ header/payload.
- Packet rate, payload rate và số datagram bị mất hoặc đến lặp ở tầng ứng dụng.

Ví dụ display filter:

~~~text
tcp
tcp.analysis.retransmission
udp
udp.port == 9000
~~~

### Kiểm tra trạng thái socket

Trên Linux:

~~~bash
ss -tan
ss -uan
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection
Get-NetUDPEndpoint
~~~

Các lệnh giúp xem số socket TCP theo trạng thái và endpoint UDP đang bind. Để đánh giá tài nguyên, kết hợp với metric bộ nhớ, số kết nối đồng thời, buffer, CPU, packet rate và thời gian giữ kết nối. Chỉ đếm socket không đủ để xác định chi phí thực tế.

### Thiết kế phép đo công bằng

Khi benchmark TCP và UDP:

- Dùng cùng payload, cùng endpoint, cùng đường truyền và cùng tải ứng dụng.
- Tách phép đo cold connection với warm/reused connection.
- Ghi rõ có TLS, QUIC, xác nhận ứng dụng, retry và congestion control hay không.
- Đo latency percentile, throughput, packet loss, CPU, memory và số socket đồng thời.
- Thử cả mạng có RTT cao, jitter, mất gói và tải cạnh tranh.
- Không chỉ đo thời gian send syscall; cần đo đến khi ứng dụng đích nhận hoặc hoàn thành xử lý theo định nghĩa của bài thử.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| UDP không có handshake nên mọi ứng dụng UDP đều không handshake. | UDP thuần không có handshake vận chuyển; giao thức ứng dụng hoặc QUIC vẫn có thể thiết lập phiên và bảo mật. |
| TCP handshake phải trả cho mỗi request. | Nếu tái sử dụng kết nối, nhiều request dùng chung một handshake. |
| UDP header nhỏ hơn nên tổng lưu lượng luôn nhỏ hơn. | ACK, retry, bảo mật và congestion control do ứng dụng thêm có thể làm tăng overhead. |
| TCP có trạng thái nên luôn tiêu tốn quá nhiều bộ nhớ. | Trạng thái có chi phí nhưng được tối ưu và có thể cấp phát động; cần đo trên workload thật. |
| UDP hoàn toàn không có trạng thái. | Socket, NAT, firewall và ứng dụng vẫn có thể duy trì state. |
| TCP luôn chậm hơn UDP. | Handshake có thể tăng latency khởi tạo; với kết nối reuse, luồng dài hoặc mạng mất gói, kết quả phụ thuộc workload và triển khai. |
| QUIC là UDP thuần nên không có reliability. | QUIC chạy trên UDP nhưng tự cung cấp stream, ACK, retransmission, congestion control và TLS. |

## 13. Ghi nhớ

- TCP thường cần khoảng một RTT cho three-way handshake trước khi gửi dữ liệu ứng dụng theo cách thông thường; UDP thuần có thể gửi datagram đầu tiên ngay.
- TLS và giao thức ứng dụng có thể thêm handshake; QUIC chạy trên UDP nhưng vẫn có handshake bảo mật và trạng thái kết nối.
- UDP header dài 8 byte; TCP header tối thiểu 20 byte và có thể dài hơn do options.
- Header IP là chi phí chung cho cả TCP và UDP: IPv4 cơ bản 20 byte, IPv6 base header 40 byte.
- TCP tạo thêm ACK, retransmission và các segment điều khiển; UDP thuần không có chúng nhưng ứng dụng có thể tự thêm.
- TCP giữ trạng thái theo từng kết nối, gồm sequence, ACK, buffer, timer và congestion state. UDP thuần không có reliable connection state theo từng peer ở tầng vận chuyển.
- UDP socket, NAT, firewall và ứng dụng vẫn có thể duy trì trạng thái; “connectionless” không có nghĩa toàn hệ thống stateless.
- Connection pooling và keep-alive làm giảm chi phí handshake trên mỗi request TCP.
- Không kết luận UDP luôn nhanh hơn hoặc rẻ hơn. Hãy tính cả reliability, bảo mật, congestion control, packet rate, tài nguyên và chi phí vận hành.

### Tự kiểm tra

1. Vì sao TCP handshake thường làm tăng khoảng một RTT trước dữ liệu ứng dụng đầu tiên?
2. Nếu một TCP connection phục vụ 100 request, chi phí handshake được phân bổ như thế nào so với việc mở 100 kết nối riêng?
3. Với IPv4 không options, header IP + UDP và IP + TCP tối thiểu khác nhau bao nhiêu byte?
4. Vì sao tỷ lệ overhead header thường đáng kể hơn với payload 20 byte so với payload 1.000 byte?
5. Kể tên ít nhất bốn loại trạng thái TCP cần duy trì cho một kết nối và giải thích mục đích của chúng.
6. UDP thuần không có connection state ở tầng vận chuyển, nhưng NAT và ứng dụng vẫn có thể giữ state ra sao?
7. Vì sao không thể gọi QUIC là “UDP không handshake” dù QUIC chạy trên UDP?
8. Khi benchmark TCP với UDP, cần tách những trường hợp nào để kết quả không bị sai lệch bởi connection reuse hoặc bảo mật?
