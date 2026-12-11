# CLOSE-WAIT và LAST-ACK

Khi một phía của kết nối TCP gửi FIN, nó thông báo rằng mình đã gửi xong dữ liệu theo chiều đó. Phía còn lại xác nhận FIN bằng ACK, nhưng kết nối chưa nhất thiết đóng ngay: ứng dụng ở phía nhận FIN vẫn có thể đọc hết dữ liệu đã đến và tiếp tục gửi dữ liệu theo chiều ngược lại. Hai trạng thái thể hiện giai đoạn này là **CLOSE-WAIT** và **LAST-ACK**.

**CLOSE-WAIT** xuất hiện sau khi TCP nhận FIN từ đầu bên kia và đã xác nhận FIN. Socket ở trạng thái này chờ ứng dụng cục bộ đóng chiều gửi của nó. Khi ứng dụng đóng socket và TCP gửi FIN của mình, kết nối chuyển sang **LAST-ACK**, chờ ACK xác nhận FIN cuối cùng. Khi ACK đến, TCP có thể giải phóng trạng thái kết nối.

Hai trạng thái này rất hữu ích khi chẩn đoán ứng dụng. Nhiều kết nối CLOSE-WAIT tồn tại lâu thường cho thấy ứng dụng không đóng socket sau khi đầu bên kia đã ngừng gửi. LAST-ACK kéo dài có thể cho thấy FIN cuối cùng chưa được xác nhận, do mất gói, lỗi đường trả về hoặc đầu bên kia không còn phản hồi.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này giúp liên hệ trạng thái TCP với hành vi của socket, vòng đời ứng dụng và dấu vết gói tin. Sau bài học, bạn có thể giải thích các chuyển trạng thái, phân biệt CLOSE-WAIT với FIN-WAIT-2 và TIME-WAIT, tìm nguyên nhân socket bị giữ lâu, và dùng công cụ hệ thống để điều tra.

## 1. TCP đóng từng chiều của luồng

TCP là giao thức song công toàn phần (full-duplex): mỗi đầu có một chiều gửi và một chiều nhận độc lập. FIN chỉ đóng chiều gửi của bên phát FIN. Sau khi nhận FIN, phía bên kia xác nhận rằng nó đã nhận thông báo kết thúc chiều gửi đó; nó vẫn có thể gửi dữ liệu cho đến khi tự gửi FIN.

Đóng kết nối bình thường thường có bốn segment điều khiển:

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
  |             Hoàn tất đóng TCP                 |
~~~

Thứ tự thực tế có thể khác về thời điểm và có thể gộp cờ ACK với FIN trong một segment. Sơ đồ minh họa trường hợp phổ biến khi máy khách chủ động đóng trước và máy chủ gửi dữ liệu còn lại trước khi đóng chiều của nó.

Các trạng thái quan trọng trong quá trình này:

- **ESTABLISHED:** kết nối đã bắt tay xong, hai phía có thể gửi và nhận dữ liệu.
- **FIN-WAIT-1:** phía chủ động đóng đã gửi FIN và chờ ACK.
- **FIN-WAIT-2:** FIN của phía chủ động đóng đã được ACK; nó chờ FIN từ phía còn lại.
- **CLOSE-WAIT:** phía nhận FIN đã ACK FIN và đang chờ ứng dụng cục bộ đóng socket.
- **LAST-ACK:** phía đã ở CLOSE-WAIT gửi FIN của mình và chờ ACK cuối.
- **TIME-WAIT:** phía nhận FIN cuối cùng đã ACK và giữ trạng thái trong một khoảng thời gian để xử lý segment trễ và bảo vệ kết nối mới dùng lại cùng endpoint.
- **CLOSED:** không còn trạng thái kết nối TCP.

## 2. CLOSE-WAIT bắt đầu khi nhận FIN

Giả sử máy khách chủ động đóng kết nối. Máy chủ nhận FIN từ máy khách, gửi ACK và chuyển socket kết nối sang CLOSE-WAIT:

~~~text
Máy khách                                      Máy chủ
  |                                               |
  |  FIN                                          |
  |---------------------------------------------->|
  |                                               | CLOSE-WAIT
  |  ACK                                          |
  |<----------------------------------------------|
  |                                               |
  |                  (chờ ứng dụng)               |
~~~

Ở phía máy chủ, TCP đã nhận thông báo rằng máy khách không còn gửi dữ liệu. Khi ứng dụng gọi recv/read, nó vẫn có thể đọc những byte đã nằm trong bộ đệm nhận. Sau khi đọc hết dữ liệu trước FIN, lần đọc tiếp theo thường trả về 0 byte (EOF), cho biết đầu bên kia đã đóng chiều gửi một cách có trật tự.

EOF không tự động đóng socket ở phía máy chủ. Ứng dụng vẫn phải quyết định khi nào kết thúc phiên và gọi close() hoặc shutdown() phù hợp. Trong thời gian ở CLOSE-WAIT, máy chủ vẫn có thể gửi dữ liệu cho máy khách vì chiều gửi từ máy chủ chưa bị đóng.

Vì thế, CLOSE-WAIT không phải lỗi giao thức tự thân. Nó là trạng thái hợp lệ trong lúc ứng dụng xử lý việc đầu bên kia đóng chiều gửi. Một kết nối có thể ở CLOSE-WAIT trong thời gian ngắn mà không có vấn đề.

### Vì sao CLOSE-WAIT có thể tồn tại lâu?

Nếu ứng dụng không đóng socket, TCP không thể tự suy đoán rằng ứng dụng đã hoàn tất. Các nguyên nhân thường gặp gồm:

- Mã xử lý EOF không gọi close() hoặc không giải phóng đối tượng socket.
- Một nhánh lỗi hoặc exception bỏ qua khối cleanup.
- Ứng dụng chờ một tác vụ nền, callback hoặc thread kết thúc nhưng tác vụ đó bị kẹt.
- Socket được giữ bởi nhiều tham chiếu; một file descriptor hoặc handle khác vẫn còn mở.
- Pool kết nối hoặc thư viện mạng không trả socket về trạng thái đóng đúng cách.
- Ứng dụng cố tình tiếp tục gửi dữ liệu sau khi nhận EOF nhưng không bao giờ hoàn tất phiên.

Một số socket CLOSE-WAIT trong thời gian ngắn là bình thường. Điều đáng quan tâm là số lượng tăng dần hoặc các socket tồn tại lâu hơn vòng đời yêu cầu của ứng dụng.

## 3. LAST-ACK bắt đầu khi ứng dụng đóng socket

Sau khi ứng dụng phía máy chủ xử lý xong dữ liệu và đóng socket, TCP gửi FIN để kết thúc chiều gửi còn lại. Vì máy chủ đã nhận FIN từ máy khách trước đó, socket chuyển từ CLOSE-WAIT sang LAST-ACK:

~~~text
Máy khách                                      Máy chủ
  |                                               |
  |  FIN                                          |
  |---------------------------------------------->|
  |                                               | CLOSE-WAIT
  |  ACK                                          |
  |<----------------------------------------------|
  |                                               |
  |  (ứng dụng máy chủ xử lý dữ liệu và đóng)     |
  |                                               |
  |  FIN                                          |
  |<----------------------------------------------| LAST-ACK
  |  ACK                                          |
  |---------------------------------------------->|
  |                                               | CLOSED
~~~

Trong LAST-ACK, máy chủ đã gửi FIN nhưng chưa nhận được ACK cho FIN đó. Khi ACK hợp lệ đến, TCP chuyển kết nối sang CLOSED và giải phóng trạng thái tương ứng.

LAST-ACK thường chỉ tồn tại ngắn. Nếu kéo dài, hãy xem FIN có được truyền lại hay không và ACK có quay về không. Một số nguyên nhân:

- FIN bị mất trên đường từ máy chủ đến máy khách.
- ACK của máy khách bị mất trên đường về.
- Máy khách đã tắt hoặc mất kết nối trước khi nhận FIN.
- Firewall, NAT hoặc thiết bị trung gian loại bỏ FIN/ACK.
- Đường định tuyến bất đối xứng làm gói trả lời không đến được máy gửi FIN.

TCP có thể truyền lại FIN khi chưa được xác nhận. Thời điểm và số lần truyền lại phụ thuộc ngăn xếp TCP và cấu hình hệ thống; không nên suy ra một thời hạn cố định cho mọi hệ điều hành.

## 4. So sánh CLOSE-WAIT, LAST-ACK và các trạng thái dễ nhầm

| Trạng thái | FIN nào đã được nhận/gửi? | TCP đang chờ điều gì? | Phía nào thường ở trạng thái đó? |
|---|---|---|---|
| CLOSE-WAIT | Đã nhận FIN từ peer, đã ACK; ứng dụng chưa gửi FIN cục bộ | Ứng dụng cục bộ đóng socket/chiều gửi | Phía nhận FIN trước |
| LAST-ACK | Đã nhận FIN từ peer và đã gửi FIN cục bộ | ACK xác nhận FIN cục bộ | Phía gửi FIN thứ hai |
| FIN-WAIT-1 | Đã gửi FIN cục bộ | ACK cho FIN và/hoặc FIN từ peer | Phía chủ động đóng trước |
| FIN-WAIT-2 | FIN cục bộ đã được ACK | FIN từ peer | Phía chủ động đóng trước |
| TIME-WAIT | Đã nhận FIN cuối cùng và gửi ACK | Hết thời gian TIME-WAIT để xử lý segment trễ | Phía nhận FIN cuối |

Điểm dễ nhầm nhất là CLOSE-WAIT và FIN-WAIT-2:

- CLOSE-WAIT nghĩa là **đã nhận FIN từ peer** và ứng dụng cục bộ chưa đóng.
- FIN-WAIT-2 nghĩa là **đã gửi FIN của mình và đã nhận ACK**, nhưng peer chưa gửi FIN.

TIME-WAIT cũng không giống LAST-ACK. Trong TIME-WAIT, phía đang giữ trạng thái đã gửi ACK cho FIN cuối cùng và chờ hết thời gian bảo vệ. Trong LAST-ACK, phía đó đang chờ ACK cho FIN mà chính nó vừa gửi.

## 5. Half-close và API socket

Half-close là việc đóng một chiều gửi nhưng giữ chiều còn lại hoạt động. Nó cho phép một bên báo đã gửi xong request mà vẫn tiếp tục nhận response.

Ví dụ, một client gửi toàn bộ nội dung request rồi gọi shutdown(SHUT_WR). Hệ điều hành gửi FIN theo chiều client-to-server. Server đọc đến EOF, xử lý request và vẫn có thể gửi response về client. Khi server hoàn tất, server mới đóng chiều gửi của nó.

~~~text
Client                                         Server
  |                                               |
  |  Gửi request                                  |
  |---------------------------------------------->|
  |  shutdown(SHUT_WR) -> FIN                      |
  |---------------------------------------------->|
  |                                               | đọc đến EOF
  |                                               | xử lý request
  |  Response                                     |
  |<----------------------------------------------|
  |  FIN                                          |
  |<----------------------------------------------|
  |  ACK                                          |
  |---------------------------------------------->|
~~~

Một số API thường gặp:

- POSIX `shutdown(fd, SHUT_WR)`: ngừng gửi dữ liệu qua socket nhưng vẫn có thể nhận dữ liệu.
- POSIX `shutdown(fd, SHUT_RD)`: ngừng nhận dữ liệu; hành vi chi tiết tùy hệ điều hành.
- POSIX `shutdown(fd, SHUT_RDWR)`: ngừng cả hai chiều ở mức socket.
- `close(fd)`: giải phóng một file descriptor. Nếu có descriptor khác tham chiếu cùng socket, socket có thể chưa được đóng hoàn toàn cho đến khi tham chiếu cuối cùng được giải phóng.
- Windows Winsock cung cấp `shutdown(socket, SD_SEND)`, `SD_RECEIVE` và `SD_BOTH`; `closesocket()` giải phóng socket handle.

Không nên đồng nhất close() với việc FIN chắc chắn được phát ngay lập tức. Hành vi còn phụ thuộc dữ liệu đang xếp hàng, linger option, các tham chiếu còn lại và trạng thái socket. Nếu cần giao thức đóng có trật tự, ứng dụng phải xử lý dữ liệu và EOF rõ ràng, sau đó đóng socket đúng cách.

## 6. Vì sao nhiều CLOSE-WAIT thường chỉ ra lỗi ở ứng dụng?

TCP đã làm phần việc của nó khi nhận FIN và gửi ACK. Từ thời điểm đó, việc chuyển sang LAST-ACK phụ thuộc vào hành động đóng socket của ứng dụng cục bộ. Nếu ứng dụng bỏ quên socket, kết nối có thể nằm trong CLOSE-WAIT rất lâu.

Một số hệ quả:

- File descriptor/handle bị giữ lại, có thể dẫn đến cạn tài nguyên khi số lượng kết nối tăng.
- Bộ nhớ dành cho socket và cấu trúc theo dõi kết nối tiếp tục được sử dụng.
- Pool kết nối hoặc giới hạn số phiên có thể bị chiếm chỗ.
- Người vận hành thấy nhiều kết nối CLOSE-WAIT dù phía đối tác đã đóng chiều gửi.
- Các yêu cầu mới có thể thất bại gián tiếp khi ứng dụng cạn tài nguyên.

Hãy nhìn xu hướng theo thời gian thay vì chỉ một ảnh chụp. Nếu số CLOSE-WAIT liên tục tăng, kiểm tra vòng đời socket và đường xử lý EOF trong ứng dụng. Nếu số lượng ổn định và thấp, có thể đó là các phiên đang được ứng dụng xử lý bình thường.

LAST-ACK kéo dài có cách điều tra khác. Ứng dụng đã đóng socket và TCP đã gửi FIN; vấn đề có thể nằm ở việc FIN hoặc ACK bị mất, peer ngừng hoạt động hoặc đường mạng lọc gói. Hãy đối chiếu packet capture và trạng thái ở cả hai đầu.

## 7. Kiểm tra trạng thái trên Linux

Lệnh `ss` cho phép lọc socket theo trạng thái:

~~~bash
# Đếm số socket CLOSE-WAIT
ss -tan state close-wait | wc -l

# Xem socket CLOSE-WAIT cùng tiến trình sở hữu
sudo ss -tanp state close-wait

# Xem socket LAST-ACK
sudo ss -tanp state last-ack

# Xem các trạng thái TCP và thông tin tiến trình
sudo ss -tanp
~~~

Lệnh đếm đơn giản có thể bao gồm dòng tiêu đề; khi cần số chính xác, lọc bỏ dòng đầu hoặc dùng công cụ thống kê phù hợp. Hãy kiểm tra cột Local Address:Port, Peer Address:Port, thời gian và tiến trình nếu có quyền.

Có thể dùng `lsof` để xem file descriptor của tiến trình:

~~~bash
# Liệt kê các TCP socket của tiến trình có PID 1234
sudo lsof -nP -a -p 1234 -iTCP
~~~

Nếu thấy nhiều CLOSE-WAIT thuộc cùng một tiến trình, kiểm tra log ứng dụng và đường code xử lý EOF/cleanup. Nếu thấy LAST-ACK, bắt gói để xem FIN có được truyền lại và ACK có quay về hay không.

## 8. Kiểm tra trạng thái trên Windows

PowerShell có thể lọc các TCP connection theo trạng thái:

~~~powershell
# Xem socket ở CLOSE-WAIT
Get-NetTCPConnection -State CloseWait |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# Xem socket ở LAST-ACK
Get-NetTCPConnection -State LastAck |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# Tra tiến trình từ PID
Get-Process -Id 1234
~~~

Nếu phiên bản Windows hoặc module NetTCPIP không chấp nhận tên trạng thái trong tham số `-State`, có thể lấy danh sách rồi lọc thuộc tính:

~~~powershell
Get-NetTCPConnection |
  Where-Object { $_.State -in @('CloseWait', 'LastAck') } |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
~~~

Một cách khác là dùng:

~~~powershell
netstat -ano
~~~

Trong cột State, tìm CLOSE_WAIT hoặc LAST_ACK; cột PID cho biết tiến trình sở hữu endpoint. Dùng Task Manager hoặc `Get-Process` để tra PID. Bảng trạng thái hiện tại chỉ là ảnh chụp tại thời điểm chạy lệnh, vì vậy cần lặp lại phép đo để nhận ra xu hướng tăng hoặc giảm.

## 9. Phân tích FIN và ACK trong Wireshark

Khi điều tra một socket bị giữ lâu, hãy bắt gói ở cả hai đầu nếu có thể. Một số display filter:

~~~text
# FIN
tcp.flags.fin == 1

# ACK
tcp.flags.ack == 1

# Segment có FIN hoặc RST
tcp.flags.fin == 1 || tcp.flags.reset == 1

# Retransmission do Wireshark nhận diện
tcp.analysis.retransmission
~~~

Để đọc một lần đóng bình thường dẫn đến CLOSE-WAIT rồi LAST-ACK:

1. Tìm FIN từ peer gửi trước.
2. Xác nhận phía nhận gửi ACK cho FIN đó.
3. Quan sát dữ liệu ứng dụng còn lại (nếu có) và thời gian trước khi FIN thứ hai xuất hiện.
4. Tìm FIN từ phía đang ở CLOSE-WAIT; đó là dấu hiệu ứng dụng cục bộ đã đóng chiều gửi.
5. Xác nhận ACK cho FIN thứ hai quay về; khi ACK hợp lệ được nhận, phía gửi FIN cuối có thể rời LAST-ACK.

Nếu thấy FIN đầu tiên và ACK nhưng không có FIN thứ hai trong thời gian dài, hãy kiểm tra ứng dụng phía nhận FIN. Nếu FIN thứ hai được truyền lại nhưng không có ACK, hãy kiểm tra đường về và trạng thái peer.

Wireshark có thể gắn nhãn FIN hoặc retransmission, nhưng không phải lúc nào cũng biết trạng thái socket của hệ điều hành. Kết hợp bản bắt gói với `ss`, `Get-NetTCPConnection` và log ứng dụng sẽ cho bức tranh đầy đủ hơn.

## 10. Quy trình chẩn đoán thực tế

Giả sử máy chủ có hàng nghìn kết nối CLOSE-WAIT và người dùng báo dịch vụ bắt đầu từ chối kết nối mới. Có thể điều tra theo thứ tự:

1. **Đo trạng thái:** đếm CLOSE-WAIT theo thời gian, phân nhóm theo local port và PID.
2. **Tìm tiến trình nổi bật:** xác định ứng dụng nào sở hữu phần lớn socket; kiểm tra số file descriptor/handle và tài nguyên.
3. **Kiểm tra log:** tìm lỗi đọc EOF, exception, timeout xử lý, tác vụ nền không kết thúc hoặc nhánh cleanup bị bỏ qua.
4. **Kiểm tra vòng đời socket:** xác minh mọi đường code đều đóng socket sau EOF, lỗi và hủy tác vụ; kiểm tra descriptor/handle trùng hoặc bị giữ trong pool.
5. **Bắt gói một phiên mẫu:** xác nhận peer đã gửi FIN và server đã ACK; xem server có gửi FIN sau khi ứng dụng hoàn tất hay không.
6. **Sửa và quan sát:** sau khi sửa logic cleanup, theo dõi số CLOSE-WAIT có giảm và tài nguyên được giải phóng không.

Với LAST-ACK kéo dài:

1. Xác định endpoint đã gửi FIN cuối và thời điểm gửi.
2. Xem FIN có được truyền lại hay không.
3. Bắt gói ở phía peer để xác định FIN có đến nơi.
4. Kiểm tra ACK có được peer gửi và có quay lại endpoint ban đầu không.
5. Kiểm tra firewall, NAT, route và thiết bị trung gian theo cả hai chiều.

### Ví dụ đọc trạng thái

Một máy chủ ghi nhận:

~~~text
State       Local Address:Port       Peer Address:Port
CLOSE-WAIT  10.0.0.5:8080            10.0.0.8:51422
CLOSE-WAIT  10.0.0.5:8080            10.0.0.9:51423
LAST-ACK    10.0.0.5:8080            10.0.0.10:51424
~~~

Hai socket CLOSE-WAIT cho biết hai peer đã gửi FIN và máy chủ đã xác nhận, nhưng ứng dụng máy chủ chưa hoàn tất việc đóng các socket đó. Socket LAST-ACK cho biết máy chủ đã gửi FIN của mình và đang chờ ACK từ peer. Không thể kết luận nguyên nhân chỉ từ bảng này; cần tra PID, thời gian tồn tại và packet capture.

## 11. Những nhầm lẫn thường gặp

- **CLOSE-WAIT không có nghĩa peer đang chờ máy chủ gửi dữ liệu.** Nó cho biết máy chủ đã nhận FIN và chờ ứng dụng cục bộ đóng socket.
- **LAST-ACK không phải TIME-WAIT.** LAST-ACK chờ ACK cho FIN của chính mình; TIME-WAIT giữ trạng thái sau khi đã ACK FIN cuối cùng.
- **CLOSE-WAIT kéo dài thường liên quan đến ứng dụng.** TCP đã ACK FIN; ứng dụng cần giải phóng socket để chuyển tiếp.
- **LAST-ACK kéo dài thường cần kiểm tra đường truyền và peer.** FIN cuối có thể bị mất hoặc ACK không quay về.
- **FIN không đóng cả hai chiều ngay lập tức.** FIN chỉ đóng chiều gửi của phía phát FIN; chiều ngược lại có thể còn dữ liệu.
- **ACK TCP không chứng minh ứng dụng đã xử lý dữ liệu.** Nó xác nhận dữ liệu đã tới ngăn xếp TCP ở đầu nhận.
- **Một ảnh chụp trạng thái không đủ để xác định rò rỉ socket.** Cần theo dõi số lượng và thời gian tồn tại theo PID.

## Tự kiểm tra

1. Một máy chủ nhận FIN từ client và gửi ACK. Ứng dụng máy chủ chưa gọi close(). Socket ở trạng thái nào, và vì sao?
2. Ứng dụng máy chủ đóng socket sau khi nhận FIN từ client, TCP gửi FIN của máy chủ. Socket chuyển sang trạng thái nào và đang chờ gì?
3. CLOSE-WAIT khác FIN-WAIT-2 ở việc FIN được gửi/nhận như thế nào?
4. Một máy chủ có nhiều CLOSE-WAIT tăng dần theo thời gian. Bạn nên kiểm tra những phần nào trong ứng dụng?
5. Một socket ở LAST-ACK và FIN được truyền lại nhưng ACK không quay về. Những thành phần mạng nào cần kiểm tra?

**Gợi ý trả lời:** (1) CLOSE-WAIT; TCP đã nhận và ACK FIN, đang chờ ứng dụng cục bộ đóng chiều gửi. (2) LAST-ACK; chờ ACK xác nhận FIN do máy chủ gửi. (3) CLOSE-WAIT đã nhận FIN từ peer nhưng chưa gửi FIN cục bộ; FIN-WAIT-2 đã gửi FIN cục bộ và nhận ACK, đang chờ FIN từ peer. (4) Đường xử lý EOF, close()/shutdown(), nhánh exception/cleanup, tác vụ nền, pool và các tham chiếu file descriptor/handle. (5) Kiểm tra đường truyền về, firewall, NAT, định tuyến bất đối xứng và trạng thái của peer.
