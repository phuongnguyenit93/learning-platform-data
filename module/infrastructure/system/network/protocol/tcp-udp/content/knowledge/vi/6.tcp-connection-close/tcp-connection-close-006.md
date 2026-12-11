# RST và đóng kết nối đột ngột

TCP có hai cách kết thúc kết nối thường gặp. Cách đóng có trật tự dùng FIN để báo rằng một đầu đã gửi xong dữ liệu; hai phía trao đổi FIN và ACK để đóng từng chiều của luồng. Cách kết thúc đột ngột dùng **RST (reset)** để hủy trạng thái kết nối ngay lập tức. RST thường xuất hiện khi một cổng không có dịch vụ lắng nghe, ứng dụng chủ động hủy socket, hoặc thiết bị trung gian từ chối luồng TCP.

RST khác FIN cả về ý nghĩa lẫn hậu quả. FIN cho phép dữ liệu đã gửi tiếp tục được xác nhận và đọc theo thứ tự; RST báo rằng kết nối bị hủy và dữ liệu chưa được xử lý có thể bị mất. Khi chẩn đoán lỗi mạng, cần đọc gói tin và trạng thái socket để xác định ai gửi RST, vì gói reset không nhất thiết do chính ứng dụng ở máy chủ tạo ra.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này giúp hiểu hành vi TCP khi kết nối kết thúc bất thường, các lỗi ứng dụng thường thấy và cách dùng công cụ phân tích gói tin để tìm nguyên nhân. Sau bài học, bạn có thể phân biệt FIN với RST, giải thích các tình huống tạo reset, nhận diện tác động lên dữ liệu đang truyền và xây dựng quy trình chẩn đoán.

## 1. FIN và RST biểu thị hai cách kết thúc khác nhau

TCP cung cấp luồng byte hai chiều. Mỗi phía có thể ngừng gửi dữ liệu độc lập với phía còn lại. Vì vậy, đóng kết nối bình thường thường gồm các bước trao đổi FIN/ACK theo từng chiều:

~~~text
Máy khách                                      Máy chủ
  |                                               |
  |  FIN                                          |
  |---------------------------------------------->|
  |  ACK                                          |
  |<----------------------------------------------|
  |                                               |
  |  (máy chủ có thể tiếp tục gửi dữ liệu)        |
  |                                               |
  |  FIN                                          |
  |<----------------------------------------------|
  |  ACK                                          |
  |---------------------------------------------->|
  |                                               |
  |       Kết nối đóng theo trình tự              |
~~~

FIN có nghĩa là đầu gửi không còn dữ liệu nào để gửi theo chiều đó. Đầu nhận vẫn có thể gửi dữ liệu theo chiều ngược lại cho đến khi nó cũng gửi FIN. Đây là lý do đóng TCP bình thường thường được gọi là **half-close** ở mỗi bước: một chiều đã kết thúc nhưng chiều kia có thể còn hoạt động.

RST mang ý nghĩa khác: **hủy kết nối ngay lập tức**. Nó không phải lời thông báo rằng ứng dụng đã gửi hết dữ liệu. Khi một endpoint chấp nhận RST hợp lệ cho kết nối đang hoạt động, trạng thái kết nối bị xóa; dữ liệu chưa được giao hoặc chưa được ứng dụng xử lý có thể bị loại bỏ.

| Đặc điểm | FIN | RST |
|---|---|---|
| Ý nghĩa | Kết thúc có trật tự một chiều gửi | Hủy kết nối |
| Dữ liệu đang truyền | Có thể tiếp tục xác nhận và đọc theo thứ tự | Dữ liệu chưa được xử lý có thể bị bỏ |
| Trao đổi | Thường có ACK; mỗi chiều có thể gửi FIN riêng | Reset là tín hiệu hủy, không có quy trình FIN/ACK đóng hai chiều |
| Trạng thái ứng dụng | Đọc có thể trả EOF sau khi dữ liệu trước FIN được đọc hết | Thường nhận lỗi reset như connection reset |
| Trường hợp sử dụng | Hoàn tất giao tiếp bình thường | Lỗi hoặc hủy bỏ kết nối |

RST không thay thế cho quy trình đóng có trật tự. Nếu ứng dụng cần bảo đảm dữ liệu đã được xử lý, nó phải có xác nhận ở tầng ứng dụng; chỉ nhận ACK TCP không chứng minh chương trình phía bên kia đã đọc hoặc lưu dữ liệu.

## 2. RST là gì trong một TCP segment?

RST là một cờ điều khiển trong TCP header. Khi cờ RST được đặt, segment báo cho đầu kia rằng kết nối hoặc yêu cầu kết nối không thể tiếp tục theo trạng thái hiện tại.

Một số trường hợp thường thấy:

- Máy khách gửi SYN đến cổng TCP không có listener; máy đích trả RST để từ chối yêu cầu.
- Một ứng dụng đóng socket theo chế độ abortive close, khiến hệ điều hành phát RST.
- Một ứng dụng hoặc hệ điều hành nhận dữ liệu trên socket đã bị hủy, và trạng thái kết nối không còn phù hợp.
- Firewall, load balancer, proxy hoặc thiết bị an ninh chủ động reset kết nối.
- Endpoint nhận một segment không thuộc kết nối hợp lệ và phản hồi theo quy tắc TCP tương ứng.

RST là một segment điều khiển, không chứa dữ liệu ứng dụng cần được giao như một phần của luồng byte. Nó không có nghĩa là một thông điệp lỗi HTTP hoặc một phản hồi của giao thức ứng dụng; nó hoạt động ở tầng TCP.

### Khi nào RST được chấp nhận?

TCP không nên hủy một kết nối chỉ vì nhận bất kỳ gói nào có cờ RST. Segment phải khớp với kết nối và vượt qua các kiểm tra sequence number theo quy tắc của TCP. Các triển khai hiện đại có thể dùng cơ chế kiểm tra chặt hơn và gửi challenge ACK khi nhận RST có sequence number nằm trong cửa sổ nhưng không đúng vị trí mong đợi.

Vì vậy, khi xem Wireshark, một gói có cờ RST là bằng chứng cần điều tra, nhưng chưa đủ để khẳng định endpoint đã chấp nhận reset. Hãy xem sequence/acknowledgment number, phản hồi tiếp theo và trạng thái của socket.

## 3. Các nguyên nhân phổ biến tạo RST

### Không có socket lắng nghe tại cổng đích

Nếu máy khách gửi SYN đến một TCP port mà máy nhận không có socket phù hợp ở trạng thái LISTEN, ngăn xếp TCP thường trả RST/ACK. Máy khách nhận phản hồi này và lời gọi kết nối thường thất bại nhanh với lỗi connection refused.

~~~text
Máy khách                                      Máy chủ
  |                                               |
  |  SYN                                          |
  |---------------------------------------------->|
  |                                               |
  |  RST + ACK                                    |
  |<----------------------------------------------|
  |                                               |
  |  connect() báo Connection refused             |
~~~

Đừng chỉ kiểm tra số cổng. Socket có thể bind vào loopback hoặc một IP cụ thể, trong khi máy khách đang truy cập qua địa chỉ khác. Cũng cần kiểm tra IPv4 và IPv6: dịch vụ có thể lắng nghe trên một họ địa chỉ nhưng máy khách lại kết nối đến họ còn lại.

### Ứng dụng chủ động hủy socket

Một ứng dụng có thể quyết định hủy kết nối khi giao thức không hợp lệ, tài nguyên cạn, phiên làm việc bị hủy hoặc thời hạn xử lý đã hết. Hệ điều hành cung cấp các API để ứng dụng đóng socket; tùy cách đóng và trạng thái dữ liệu đang chờ, kết nối có thể kết thúc bằng FIN hoặc RST.

Trên các API socket kiểu BSD, một cách phổ biến để yêu cầu đóng abortive là bật SO_LINGER với thời gian chờ bằng không trước khi đóng socket. Khi đó hệ điều hành thường gửi RST thay cho việc chờ đóng có trật tự. Chi tiết triển khai và hành vi khi có dữ liệu chưa đọc có thể khác giữa hệ điều hành, vì vậy ứng dụng không nên dựa vào giả định rằng mọi lời gọi close() đều phát ra cùng một loại segment.

### Thiết bị trung gian reset kết nối

Firewall, proxy hoặc load balancer có thể gửi RST để kết thúc một luồng. Ví dụ:

- Chính sách firewall REJECT có thể trả TCP RST cho kết nối không được phép.
- Proxy đóng kết nối tới backend khi backend không sẵn sàng.
- Load balancer loại bỏ phiên khi endpoint đích bị đánh dấu không khỏe.
- Thiết bị bảo mật phát hiện luồng vi phạm chính sách và reset nó.

Trong những trường hợp này, địa chỉ IP nguồn của RST có thể là địa chỉ của máy chủ hoặc địa chỉ được thiết bị trung gian giả lập. Bắt gói ở hai phía thiết bị và kiểm tra log giúp xác định nguồn thực tế.

### Endpoint hoặc ứng dụng gặp lỗi

Ứng dụng có thể bị dừng, khởi động lại hoặc đóng socket trong lúc máy khách đang trao đổi dữ liệu. Tùy cách hệ điều hành xử lý socket và dữ liệu còn trong bộ đệm, máy khách có thể thấy FIN, RST hoặc chỉ thấy kết nối im lặng rồi timeout. Không thể kết luận rằng mọi lần tiến trình bị crash đều tạo RST.

## 4. Đóng abortive và ảnh hưởng của dữ liệu chưa đọc

Đóng bình thường cho phép TCP hoàn tất việc gửi dữ liệu đã xếp hàng và trao đổi FIN theo trình tự. Đóng abortive yêu cầu hủy phiên. Nếu dữ liệu vẫn còn trong bộ đệm nhận hoặc gửi, việc reset có thể khiến dữ liệu đó không được ứng dụng xử lý.

Hãy xét một máy khách gửi một yêu cầu lớn đến máy chủ:

1. Máy khách gọi send/write; một phần byte được đưa vào bộ đệm gửi của TCP.
2. Máy chủ nhận một số segment và TCP ACK các byte đã nhận.
3. Tiến trình máy chủ chưa đọc hết dữ liệu từ socket.
4. Ứng dụng hoặc một thiết bị trung gian reset kết nối.
5. Socket bị hủy; dữ liệu chưa được ứng dụng đọc hoặc xử lý có thể bị mất.

ACK TCP chỉ xác nhận rằng TCP ở đầu nhận đã nhận các byte đến sequence number tương ứng. Nó không xác nhận ứng dụng đã đọc, xác thực, ghi cơ sở dữ liệu hay hoàn tất giao dịch. Nếu cần bảo đảm nghiệp vụ, giao thức ứng dụng phải trả về xác nhận riêng sau khi công việc đã được thực hiện.

Ví dụ, một ứng dụng gửi lệnh thanh toán và nhận ACK TCP cho toàn bộ byte. Nếu kết nối bị reset trước khi nhận phản hồi ứng dụng, phía gửi không thể biết chắc giao dịch đã được xử lý hay chưa. Gửi lại yêu cầu một cách mù quáng có thể tạo giao dịch trùng. Ứng dụng cần mã yêu cầu duy nhất (idempotency key), trạng thái giao dịch có thể truy vấn hoặc cơ chế xác nhận ở tầng ứng dụng.

## 5. Ứng dụng nhận biết RST như thế nào?

Khi kết nối đang hoạt động bị reset, API socket thường báo lỗi thay vì trả về EOF như khi nhận FIN bình thường:

| Tình huống | Hành vi API thường gặp |
|---|---|
| Đầu kia gửi FIN và dữ liệu trước FIN đã được đọc hết | recv/read trả về 0 byte (EOF) |
| Đầu kia reset kết nối | recv/read hoặc thao tác I/O tiếp theo báo lỗi reset |
| Ứng dụng ghi vào socket đã bị đóng/reset | Có thể nhận lỗi broken pipe hoặc connection reset |
| Kết nối bị hủy ở phía cục bộ | Các thao tác I/O sau đó thường báo lỗi tương ứng với API/hệ điều hành |

Trên hệ thống POSIX, một lần đọc socket bị reset thường có thể trả ECONNRESET. Một lần ghi vào socket đã mất đầu kia có thể trả EPIPE và phát SIGPIPE, tùy cách chương trình xử lý tín hiệu. Trên Windows, lỗi tương ứng thường được biểu diễn bằng WSAECONNRESET hoặc các mã lỗi socket khác.

Lỗi chính xác phụ thuộc thời điểm reset, trạng thái bộ đệm, thao tác I/O và hệ điều hành. Một lần read() trả về EOF không giống một lần read() báo ECONNRESET: EOF thường biểu thị đầu kia đã đóng chiều gửi có trật tự, còn ECONNRESET biểu thị kết nối bị hủy.

Ứng dụng cần xử lý reset như một lỗi giao tiếp có thể xảy ra. Không nên coi reset là dấu hiệu chắc chắn rằng dữ liệu chưa được xử lý; trạng thái nghiệp vụ có thể không rõ nếu kết nối bị mất sau khi máy chủ đã thực hiện hành động nhưng trước khi gửi phản hồi.

## 6. Đọc gói FIN và RST trong Wireshark

Trong Wireshark, mở một bản bắt gói và lọc theo địa chỉ máy chủ hoặc cổng dịch vụ. Các display filter sau thường hữu ích:

~~~text
# TCP reset
tcp.flags.reset == 1

# FIN
tcp.flags.fin == 1

# SYN mở kết nối
tcp.flags.syn == 1 && tcp.flags.ack == 0

# Segment có FIN hoặc RST
tcp.flags.fin == 1 || tcp.flags.reset == 1

# TCP retransmission được Wireshark nhận diện
tcp.analysis.retransmission
~~~

Khi mở chi tiết một TCP segment, chú ý:

- Source và Destination: địa chỉ IP cùng cổng ở hai đầu.
- Flags: SYN, ACK, FIN, RST và các cờ khác.
- Sequence Number và Acknowledgment Number: vị trí byte trong luồng và byte tiếp theo mà đầu nhận mong đợi.
- Window: kích thước cửa sổ nhận được quảng bá.
- Thời điểm: RST xảy ra ngay sau SYN, giữa lúc truyền dữ liệu hay sau một khoảng im lặng.

Một số dấu vết thường gặp:

| Dấu vết | Diễn giải cần kiểm tra |
|---|---|
| SYN rồi RST/ACK ngay | Không có listener phù hợp hoặc thiết bị chủ động từ chối |
| Handshake hoàn tất, dữ liệu trao đổi, sau đó RST | Ứng dụng hoặc thiết bị trung gian hủy phiên |
| FIN rồi ACK, sau đó FIN/ACK chiều ngược lại | Đóng kết nối theo trình tự |
| RST sau một khoảng truyền lại | Có thể endpoint hoặc thiết bị đã hủy phiên sau khi không nhận được dữ liệu mong đợi |
| RST xuất hiện chỉ ở một điểm bắt gói | Có thể RST được tạo hoặc bị loại bỏ ở thiết bị nằm giữa hai điểm |

Đừng chỉ dựa vào nhãn [RST] trong danh sách packet. Hãy mở segment, kiểm tra luồng TCP (Follow TCP Stream), sequence number và các packet ngay trước/sau reset. Nếu có thể, lấy bản bắt gói ở cả client và server.

## 7. Kiểm tra socket và tiến trình trên máy chủ

Trước khi kết luận ứng dụng chủ động reset, hãy xác minh tiến trình có lắng nghe đúng địa chỉ/cổng và có còn hoạt động không.

### Linux

~~~bash
# Liệt kê TCP listener cùng tiến trình sở hữu nếu có quyền
sudo ss -lntp

# Xem các kết nối TCP đang tồn tại
sudo ss -ntp

# Xem socket đang ở trạng thái CLOSE-WAIT
ss -nt state close-wait

# Tìm tiến trình đang dùng TCP port 443
sudo lsof -nP -iTCP:443
~~~

CLOSE-WAIT thường cho biết TCP đã nhận FIN từ đầu kia và ứng dụng cục bộ chưa đóng socket của mình. Đây là trạng thái khác với RST. Nhiều socket CLOSE-WAIT kéo dài có thể gợi ý ứng dụng không giải phóng socket đúng cách.

### Windows PowerShell

~~~powershell
# Xem listener TCP
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Xem kết nối đã reset không còn ở bảng kết nối; kiểm tra các kết nối hiện có
Get-NetTCPConnection |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Tra tên tiến trình từ PID
Get-Process -Id 1234
~~~

Trên Windows, có thể dùng netstat -ano để xem endpoint và PID. Nếu kết nối đã biến mất khỏi bảng trạng thái, cần kết hợp log ứng dụng và packet capture; bảng socket hiện tại không lưu lại lịch sử đầy đủ của một reset đã xảy ra.

## 8. Chẩn đoán từ máy khách

Thử kết nối với địa chỉ IP và cổng cụ thể để phân biệt lỗi DNS với lỗi TCP:

### Linux và macOS

~~~bash
# Kiểm tra TCP tới máy chủ
nc -vz -w 5 203.0.113.20 443

# Hiển thị quá trình kết nối và TLS/HTTP
curl -v --connect-timeout 5 https://service.example/

# Kiểm tra đường định tuyến trên Linux
ip route get 203.0.113.20
~~~

### Windows PowerShell

~~~powershell
# Kiểm tra kết nối TCP
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed

# Xem kết nối TCP hiện tại
Get-NetTCPConnection |
  Where-Object { $_.RemoteAddress -eq '203.0.113.20' } |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

Các công cụ này cho biết kết nối có thành công hoặc có lỗi hay không, nhưng không phải lúc nào cũng cho biết ai tạo RST. Khi cần xác định nguồn reset, phải kiểm tra packet capture ở vị trí phù hợp.

## 9. Quy trình tìm nguyên nhân một kết nối bị reset

Giả sử ứng dụng đang trao đổi dữ liệu với máy chủ và bất ngờ nhận lỗi connection reset by peer. Có thể tiến hành theo thứ tự:

1. **Ghi lại thời điểm và endpoint:** IP nguồn/đích, cổng nguồn/đích, giao thức và thời điểm lỗi.
2. **Xác nhận giai đoạn:** reset xảy ra trước handshake, ngay sau handshake hay giữa lúc trao đổi dữ liệu?
3. **Bắt gói tại client:** tìm segment RST và xem packet trước đó là SYN, dữ liệu hay FIN.
4. **Bắt gói tại server:** xác định server có nhận cùng RST không, hoặc server có tự gửi RST ra không.
5. **Kiểm tra tiến trình:** dịch vụ có restart, crash, timeout nội bộ, cạn tài nguyên hoặc chủ động hủy socket không?
6. **Kiểm tra thiết bị trung gian:** xem log firewall, load balancer, proxy và NAT quanh thời điểm reset.
7. **Đối chiếu log ứng dụng:** xác định yêu cầu đã được xử lý đến đâu trước khi socket bị reset.
8. **Thử lại có kiểm soát:** dùng cùng endpoint, ghi lại kết quả và tránh gửi lại thao tác nghiệp vụ không idempotent nếu chưa biết lần trước đã được xử lý chưa.

### Ví dụ: server reset sau khi nhận request

Máy khách thiết lập TCP thành công, gửi request, sau đó nhận RST thay vì phản hồi ứng dụng. Bản bắt gói ở máy chủ cũng cho thấy RST rời giao diện server.

Điều tra tiếp:

- Xem log ứng dụng tại đúng thời điểm và request ID.
- Kiểm tra ứng dụng có gọi đóng abortive hoặc kết thúc worker bất thường không.
- Xem giới hạn bộ nhớ, file descriptor, số kết nối và các timeout nội bộ.
- Kiểm tra request có vi phạm giao thức hoặc kích thước giới hạn của dịch vụ không.

Nếu bản bắt gói tại server không thấy RST rời server nhưng client lại thấy RST, hãy xem thiết bị trung gian. Một proxy có thể reset kết nối phía client khi backend lỗi, dù backend và client là hai TCP connection riêng.

## 10. RST và an toàn mạng

Vì RST có thể hủy kết nối, kẻ tấn công hoặc thiết bị trung gian có thể tìm cách gửi reset giả mạo để làm gián đoạn phiên TCP. Các triển khai TCP hiện đại kiểm tra tính hợp lệ của RST bằng trạng thái kết nối và sequence number; một số còn dùng challenge ACK để tránh chấp nhận reset không chính xác.

Khi điều tra một RST bất thường:

- Xác định packet có thuộc đúng 5-tuple của kết nối không (giao thức, IP nguồn, cổng nguồn, IP đích, cổng đích).
- So sánh sequence number với dữ liệu trước đó trong luồng.
- Kiểm tra RST có xuất hiện đồng thời ở hai đầu hay chỉ tại một điểm quan sát.
- Đối chiếu log firewall, proxy và hệ điều hành.
- Xem xét thời điểm và tần suất; một RST đơn lẻ có thể là hành vi bình thường của dịch vụ hoặc thiết bị.

Không nên kết luận có tấn công chỉ vì thấy RST. Nó là một cơ chế TCP hợp lệ để từ chối hoặc hủy kết nối; cần thêm bằng chứng về nguồn, tính hợp lệ và bối cảnh.

## 11. Những nhầm lẫn thường gặp

- **RST không phải FIN.** FIN kết thúc có trật tự một chiều gửi; RST hủy kết nối.
- **RST không xác nhận ứng dụng đã xử lý dữ liệu.** ACK TCP chỉ xác nhận dữ liệu đã tới ngăn xếp TCP ở đầu nhận.
- **Connection reset by peer không chứng minh máy chủ ứng dụng là bên gửi RST.** Firewall, proxy hoặc load balancer cũng có thể tạo reset.
- **Không phải mọi lần tiến trình dừng đều tạo RST.** Hành vi phụ thuộc cách socket được đóng và trạng thái dữ liệu.
- **Đọc trả EOF và đọc báo ECONNRESET là hai kết quả khác nhau.** EOF thường gắn với đóng có trật tự; ECONNRESET biểu thị kết nối bị reset.
- **Một gói có cờ RST chưa đủ chứng minh reset được chấp nhận.** Cần xem sequence number và phản ứng tiếp theo.
- **Nếu giao dịch quan trọng, phải có xác nhận ở tầng ứng dụng.** Không thể suy ra kết quả nghiệp vụ chỉ từ ACK hoặc RST của TCP.

## Tự kiểm tra

1. Một client nhận FIN từ server sau khi server gửi hết dữ liệu. Hành vi của read() sau khi đọc hết dữ liệu thường khác thế nào so với khi client nhận RST?
2. Máy khách gửi SYN đến TCP port không có listener và nhận RST/ACK. Vì sao công cụ thường báo connection refused?
3. Một server đã ACK toàn bộ byte của request nhưng kết nối bị reset trước khi gửi response. Client có thể kết luận request đã được xử lý thành công không? Vì sao?
4. Một bản bắt gói tại client có RST, nhưng bản bắt tại server không có RST đi ra. Bạn nên kiểm tra đâu tiếp theo?
5. Ứng dụng muốn hủy kết nối ngay lập tức thay vì đóng có trật tự. Cơ chế socket nào có thể được dùng trên một số hệ điều hành và cần lưu ý điều gì?

**Gợi ý trả lời:** (1) Sau FIN và khi dữ liệu trước FIN đã đọc hết, read() thường trả 0 byte (EOF); sau RST, thao tác I/O thường báo lỗi reset. (2) RST là phản hồi chủ động cho biết endpoint hoặc thiết bị từ chối kết nối. (3) Không; ACK TCP không chứng minh ứng dụng đã xử lý nghiệp vụ, nên cần xác nhận ở tầng ứng dụng. (4) Kiểm tra firewall, proxy, load balancer hoặc thiết bị trung gian nằm giữa hai điểm bắt gói. (5) Có thể dùng SO_LINGER với thời gian chờ bằng không để yêu cầu abortive close; hành vi chi tiết phụ thuộc hệ điều hành và có thể làm mất dữ liệu chưa được xử lý.
