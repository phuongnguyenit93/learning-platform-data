# Kết nối bị từ chối, bị lọc và hết thời gian chờ

Khi một ứng dụng mở kết nối TCP, lời gọi `connect()` không chỉ gửi dữ liệu đến một cổng. Máy khách phải hoàn tất bắt tay TCP với đúng địa chỉ và cổng đích. Nếu đầu kia từ chối, tường lửa loại bỏ gói tin, đường truyền làm mất gói hoặc phản hồi không quay về được, kết nối có thể thất bại theo những cách khác nhau.

Ba kết quả thường gặp là **connection refused** (kết nối bị từ chối), **filtered** (lưu lượng bị lọc hoặc không có phản hồi đủ để xác định trạng thái cổng) và **timeout** (hết thời gian chờ). Chúng không phải ba trạng thái TCP tương đương nhau. Mỗi kết quả là dấu hiệu giúp khoanh vùng sự cố; cần kết hợp thông báo lỗi của ứng dụng với gói tin quan sát được trên mạng.

Trong module `NETWORK_PROTOCOL_TCP_UDP`, bài học này nối cơ chế handshake, socket và trạng thái TCP với công việc chẩn đoán thực tế. Sau bài học, bạn có thể giải thích một lần `connect()` thất bại ở bước nào, đọc chuỗi SYN/SYN-ACK/RST, phân biệt phản hồi từ máy chủ với hành vi của tường lửa, và chọn công cụ kiểm tra phù hợp trên Linux, Windows hoặc Wireshark.

## 1. Bắt tay TCP diễn ra như thế nào?

TCP thiết lập kết nối bằng quy trình bắt tay ba bước (three-way handshake). Giả sử máy khách muốn kết nối đến máy chủ `203.0.113.20` tại TCP port `443`:

~~~text
Máy khách                                      Máy chủ
  |                                               |
  |  SYN, Seq = x                                 |
  |---------------------------------------------->|
  |                                               |
  |  SYN + ACK, Seq = y, Ack = x + 1              |
  |<----------------------------------------------|
  |                                               |
  |  ACK, Ack = y + 1                             |
  |---------------------------------------------->|
  |                                               |
  |           Kết nối TCP được thiết lập          |
~~~

1. **SYN:** máy khách gửi yêu cầu mở kết nối và thông báo số thứ tự ban đầu của nó, ký hiệu là `x`.
2. **SYN-ACK:** máy chủ chấp nhận yêu cầu ở mức TCP, gửi số thứ tự ban đầu của máy chủ là `y`, đồng thời xác nhận SYN của máy khách bằng `Ack = x + 1`.
3. **ACK:** máy khách xác nhận SYN của máy chủ bằng `Ack = y + 1`. Hai đầu có thể bắt đầu trao đổi dữ liệu TCP.

SYN và FIN mỗi gói tiêu thụ một vị trí trong không gian sequence number, vì vậy ACK cho SYN thường bằng số thứ tự ban đầu cộng một. Số thứ tự thực tế thường được khởi tạo từ giá trị khó đoán; ký hiệu `x` và `y` chỉ dùng để giải thích.

Ở phía máy khách, socket thường chuyển sang trạng thái `SYN-SENT` khi đang chờ phản hồi. Ở phía máy chủ, socket lắng nghe nhận SYN có thể tạo trạng thái `SYN-RECEIVED` trong lúc chờ ACK cuối. Sau khi bắt tay hoàn tất, socket kết nối chuyển sang `ESTABLISHED`.

Máy chủ dùng socket `LISTEN` để chờ kết nối mới. Khi bắt tay thành công, hệ điều hành cung cấp socket kết nối riêng cho phiên đó; socket lắng nghe tiếp tục nhận các yêu cầu mới. Vì vậy, nhiều máy khách có thể kết nối cùng một cổng dịch vụ.

## 2. Connection refused: đầu kia chủ động từ chối

Khi máy khách gửi SYN đến một địa chỉ/cổng TCP mà không có socket phù hợp đang lắng nghe, ngăn xếp TCP ở đầu nhận thường trả về gói **RST** (reset), thường đi kèm ACK. Máy khách nhận được phản hồi này và lời gọi `connect()` thường kết thúc nhanh với lỗi như `Connection refused` hoặc `ECONNREFUSED`.

~~~text
Máy khách                                      Máy chủ
  |                                               |
  |  SYN                                          |
  |---------------------------------------------->|
  |                                               |
  |  RST + ACK                                    |
  |<----------------------------------------------|
  |                                               |
  |  connect() trả lỗi: Connection refused        |
~~~

Đây là phản hồi rõ ràng rằng kết nối TCP không được chấp nhận tại endpoint hoặc bởi một thiết bị đang thay mặt endpoint trả lời. Tuy nhiên, RST không chứng minh chắc chắn tiến trình ứng dụng đã tắt. Một số nguyên nhân có thể là:

- Không có tiến trình nào bind vào cổng TCP đích.
- Dịch vụ chỉ bind vào địa chỉ loopback hoặc một địa chỉ IP khác.
- Dịch vụ chỉ lắng nghe IPv4 trong khi máy khách kết nối đến địa chỉ IPv6, hoặc ngược lại.
- Dịch vụ đang khởi động lại, vừa dừng, hoặc chưa mở socket lắng nghe.
- Tường lửa dùng chính sách REJECT và chủ động trả TCP RST.
- NAT hoặc port forwarding chuyển kết nối đến sai máy hoặc sai cổng nội bộ, nơi không có dịch vụ phù hợp.

Vì vậy, hãy kiểm tra địa chỉ IP, giao thức và cổng mà máy khách thực sự sử dụng, sau đó kiểm tra socket đang lắng nghe trên máy chủ. Nếu thấy RST trong bản bắt gói, hãy xác định gói RST được phát ra từ máy chủ hay từ một thiết bị trung gian nếu có thể bắt gói ở cả hai phía.

## 3. Filtered: gói tin bị chặn hoặc không nhận được phản hồi

Nhiều công cụ chẩn đoán hoặc quét cổng dùng nhãn **filtered** khi chúng không nhận được phản hồi đủ rõ để xác định cổng đang mở hay đóng. Một nguyên nhân phổ biến là tường lửa dùng chính sách DROP: nó âm thầm loại bỏ gói SYN thay vì gửi RST hoặc thông báo lỗi.

~~~text
Máy khách                  Tường lửa                 Máy chủ
  |                           |                        |
  |  SYN                      |                        |
  |-------------------------->|  DROP                  |
  |                           X                        |
  |                                                    |
  |  Không có phản hồi; máy khách có thể gửi lại SYN   |
  |                                                    |
~~~

Trong trường hợp này, máy khách không biết chắc SYN đã bị tường lửa loại bỏ, bị mất trên đường truyền hay đã đến máy chủ nhưng phản hồi không quay về. Nhãn filtered là cách mô tả kết quả quan sát, không phải trạng thái nội bộ của TCP.

Tường lửa cũng có thể dùng chính sách **REJECT** thay vì DROP. REJECT thường gửi một phản hồi rõ ràng, chẳng hạn TCP RST hoặc ICMP báo không được phép. Một số công cụ sẽ phân loại trường hợp này khác với filtered tùy loại phản hồi và cách triển khai.

Các nguyên nhân thường gặp:

- Tường lửa trên máy khách, máy chủ hoặc thiết bị mạng chặn TCP SYN.
- Danh sách kiểm soát truy cập (ACL) chỉ cho phép một số địa chỉ nguồn.
- Thiết bị NAT không có quy tắc chuyển tiếp cổng phù hợp.
- Đường trả về đi qua router hoặc chính sách khác với đường đi, khiến SYN-ACK không đến được máy khách.
- Mạng trung gian mất gói hoặc thiết bị an ninh giới hạn kết nối.

Nếu bắt gói tại máy khách chỉ thấy SYN được gửi đi lặp lại mà không có phản hồi, chưa thể kết luận chính xác thiết bị nào đã chặn gói. Bắt gói đồng thời ở giao diện máy chủ và kiểm tra log tường lửa giúp xác định gói dừng ở đâu.

## 4. Timeout: kết nối không hoàn tất trước thời hạn

**Timeout** là kết quả khi ứng dụng hoặc hệ điều hành chờ quá thời gian cho phép mà chưa nhận được điều kiện cần để tiếp tục. Với TCP, trường hợp phổ biến là máy khách gửi SYN nhưng không nhận được SYN-ACK hoặc RST trước khi hết thời gian chờ.

TCP thường truyền lại SYN khi chưa nhận được phản hồi. Khoảng chờ giữa các lần truyền lại thường tăng dần theo thuật toán của hệ điều hành. Số lần thử và tổng thời gian chờ phụ thuộc hệ điều hành, cấu hình socket và ứng dụng; không nên dựa vào một mốc giây cố định cho mọi máy.

~~~text
Máy khách                                      Mạng / máy chủ
  |                                                  |
  |  SYN                                             |
  |------------------------------------------------->|
  |                                                  |
  |  Không nhận được phản hồi                        |
  |                                                  |
  |  SYN truyền lại                                  |
  |------------------------------------------------->|
  |                                                  |
  |  Vẫn không có phản hồi                          |
  |                                                  |
  |  Hết thời gian chờ                               |
  |  connect() trả lỗi timeout                       |
~~~

Timeout không cho biết cổng chắc chắn đóng. Nó chỉ cho biết kết nối không hoàn tất trong thời hạn. Có thể SYN bị DROP, gói bị mất, máy chủ không phản hồi kịp, hoặc gói trả lời bị mất trên đường về.

Ngoài timeout ở bước TCP connect, ứng dụng còn có thể hết thời gian chờ ở các giai đoạn sau:

- **DNS timeout:** chưa phân giải được tên máy chủ thành địa chỉ IP.
- **TCP connect timeout:** chưa hoàn tất bắt tay TCP.
- **TLS handshake timeout:** TCP đã kết nối nhưng quá trình thương lượng TLS chưa hoàn tất.
- **Application timeout:** kết nối đã thiết lập, nhưng ứng dụng hoặc máy chủ không trả lời yêu cầu đúng hạn.

Đọc thông báo lỗi và log theo từng giai đoạn giúp tránh nhầm timeout của truy vấn DNS hoặc phản hồi HTTP với timeout khi bắt tay TCP.

## 5. Đọc dấu vết gói tin để phân biệt ba trường hợp

Điểm khác nhau quan trọng nhất nằm ở phản hồi quan sát được sau SYN:

| Dấu vết tại máy khách | Cách diễn giải ban đầu | Hướng kiểm tra |
|---|---|---|
| SYN rồi nhận RST/ACK | Endpoint hoặc thiết bị trung gian từ chối kết nối | Kiểm tra listener, bind address và chính sách REJECT |
| SYN lặp lại, không có phản hồi | Gói hoặc phản hồi có thể bị DROP/mất | Kiểm tra firewall, ACL, route và đường trả về |
| SYN, SYN-ACK, rồi ACK | Bắt tay TCP thành công | Nếu ứng dụng vẫn lỗi, kiểm tra TLS và giao thức ứng dụng |
| SYN-ACK được gửi từ máy chủ nhưng máy khách không thấy | Có thể có vấn đề trên đường trả về hoặc thiết bị trung gian | Bắt gói ở cả hai phía, kiểm tra NAT và định tuyến bất đối xứng |
| Bắt tay hoàn tất rồi mới có RST | Kết nối đã được thiết lập trước khi bị reset | Kiểm tra tiến trình, ứng dụng, proxy hoặc thiết bị trung gian |

Một gói RST không luôn được phát ra từ máy chủ ứng dụng. Tường lửa stateful, load balancer hoặc proxy có thể chủ động reset kết nối. Địa chỉ nguồn của gói RST là manh mối hữu ích, nhưng thiết bị trung gian có thể giả lập địa chỉ nguồn của endpoint; bắt gói ở nhiều vị trí và đối chiếu log sẽ đáng tin cậy hơn.

Nếu bắt gói ở máy khách, hãy chú ý cả chiều gửi và chiều nhận. Nếu chỉ bắt được SYN đi mà không thấy phản hồi, bản bắt gói đó không cho biết SYN có tới máy chủ hay không. Nếu máy chủ ghi nhận SYN và phát SYN-ACK, nhưng máy khách không thấy SYN-ACK, hãy tập trung vào đường trả về.

## 6. Những nguyên nhân cần kiểm tra trên máy chủ

Khi gặp connection refused hoặc timeout, trước tiên xác minh dịch vụ có thực sự lắng nghe đúng endpoint hay không.

### Kiểm tra socket lắng nghe trên Linux

~~~bash
# Liệt kê các TCP socket đang lắng nghe
sudo ss -lntp

# Chỉ xem listener có cổng nguồn là 443
sudo ss -lntp 'sport = :443'

# Xem các kết nối đang chờ hoàn tất bắt tay ở phía máy chủ
sudo ss -nt state syn-recv
~~~

Trong kết quả, kiểm tra cột Local Address:Port. Các trường hợp như `127.0.0.1:443`, `0.0.0.0:443`, `[::1]:443` và `[::]:443` có phạm vi nhận kết nối khác nhau. `0.0.0.0` thường biểu thị mọi giao diện IPv4 cục bộ; `::` là wildcard IPv6 và khả năng nhận IPv4-mapped traffic còn tùy cấu hình hệ điều hành/socket.

### Kiểm tra socket trên Windows PowerShell

~~~powershell
# Tìm TCP listener trên port 443
Get-NetTCPConnection -State Listen -LocalPort 443 |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Tra tiến trình sở hữu socket, thay 1234 bằng PID ở trên
Get-Process -Id 1234

# Xem các kết nối đang ở trạng thái SYN-SENT hoặc SYN-RECEIVED
Get-NetTCPConnection |
  Where-Object { $_.State -in @('SynSent', 'SynReceived') } |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

Nếu không có listener, kiểm tra dịch vụ có khởi động thành công không và log có báo lỗi bind port hoặc địa chỉ không. Nếu có listener, xác minh nó gắn với đúng địa chỉ IP và đúng phiên bản IP mà máy khách đang sử dụng.

## 7. Kiểm tra từ máy khách

Thử kết nối bằng địa chỉ IP và cổng cụ thể để tách lỗi kết nối khỏi lỗi phân giải tên.

### Linux và macOS

~~~bash
# Thử mở TCP đến một địa chỉ/cổng; chờ tối đa 3 giây theo cấu hình nc
nc -vz -w 3 203.0.113.20 443

# Xem chi tiết DNS, TCP, TLS và HTTP; giới hạn thời gian kết nối
curl -v --connect-timeout 5 https://service.example/

# Xem đường định tuyến mà kernel chọn trên Linux
ip route get 203.0.113.20
~~~

Thông báo từ `nc` khác nhau giữa các phiên bản. Một kết quả refused thường cho biết có RST hoặc phản hồi từ chối rõ ràng; timeout cho biết không có phản hồi thích hợp trước thời hạn. `curl -v` giúp xác định tiến trình dừng ở phân giải tên, kết nối TCP, TLS hay trao đổi HTTP.

### Windows PowerShell

~~~powershell
# Kiểm tra kết nối TCP đến IP và port cụ thể
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed

# Kiểm tra phân giải tên riêng nếu đang dùng hostname
Resolve-DnsName service.example
~~~

Trường `TcpTestSucceeded` cho biết phép thử TCP có thiết lập được kết nối hay không. Nếu kết quả là `False`, hãy xem địa chỉ đích, thời gian chờ và thông tin định tuyến; kết quả này tự nó không phân biệt chắc chắn DROP, mất gói hay endpoint từ chối nếu công cụ không hiển thị phản hồi cụ thể.

## 8. Bắt gói với tcpdump và Wireshark

Trên Linux, có thể bắt gói giữa máy khách và máy chủ theo IP/cổng:

~~~bash
sudo tcpdump -ni any 'host 203.0.113.20 and tcp port 443'
~~~

Trong Wireshark, các display filter sau giúp tập trung vào handshake và lỗi:

~~~text
# SYN mở kết nối, chưa có ACK
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK từ đầu nhận
tcp.flags.syn == 1 && tcp.flags.ack == 1

# TCP RST
tcp.flags.reset == 1

# TCP retransmission mà Wireshark nhận diện
tcp.analysis.retransmission

# IPv4 ICMP báo bị cấm về mặt quản trị
icmp.type == 3 && icmp.code == 13
~~~

Một quy trình đọc bản bắt gói:

1. Lọc theo IP máy chủ và TCP port đích.
2. Tìm SYN đầu tiên từ máy khách, ghi lại IP/cổng nguồn và IP/cổng đích.
3. Tìm SYN-ACK hoặc RST trả về cùng luồng.
4. Nếu có SYN-ACK, kiểm tra ACK cuối của máy khách.
5. Nếu SYN được truyền lại, kiểm tra xem có phản hồi nào xen giữa các lần thử không.
6. Nếu bắt gói ở máy chủ, xác định SYN có tới giao diện máy chủ và phản hồi có được phát ra hay không.

Ví dụ, nếu máy khách phát SYN nhiều lần, máy chủ không thấy SYN nào, sự cố có thể nằm trên đường đi hoặc tại một bộ lọc trước máy chủ. Nếu máy chủ nhận SYN nhưng không phát SYN-ACK, kiểm tra listener, firewall cục bộ và trạng thái hệ thống. Nếu máy chủ phát SYN-ACK nhưng máy khách không nhận được, kiểm tra đường trả về, NAT và ACL theo chiều ngược lại.

## 9. NAT, firewall và định tuyến bất đối xứng

Một kết nối TCP cần đường đi và đường trả lời hoạt động. Với NAT, router có thể tạo ánh xạ từ endpoint công khai đến địa chỉ/cổng nội bộ. Nếu ánh xạ sai, hết hạn hoặc chuyển đến máy không có listener, kết quả có thể là refused hoặc timeout tùy cách thiết bị xử lý.

Tường lửa stateful thường cho phép gói trả lời thuộc một kết nối đã được theo dõi. Nếu đường trả lời đi qua một thiết bị khác không có trạng thái tương ứng, SYN-ACK hoặc ACK có thể bị loại bỏ. Đây là một dạng định tuyến bất đối xứng (asymmetric routing) có thể khiến bắt tay không hoàn tất.

Khi kiểm tra quy tắc firewall, cần xác định đủ các thành phần:

- Giao thức là TCP.
- Địa chỉ nguồn và cổng nguồn của máy khách.
- Địa chỉ đích và cổng dịch vụ.
- Chiều lưu lượng và interface đi qua.
- Chính sách là ACCEPT, DROP hay REJECT.
- Quy tắc NAT/port forwarding và đường trả về nếu có.

Không nên mở rộng quyền truy cập cho mọi địa chỉ chỉ để thử một kết nối. Hãy dùng địa chỉ nguồn, đích và cổng cụ thể trong phép thử; kiểm tra log hoặc packet counter để xác định quy tắc đang tác động.

## 10. Ví dụ chẩn đoán theo triệu chứng

### Trường hợp A: kết nối bị từ chối ngay

Máy khách chạy `nc -vz 203.0.113.20 443` và nhận `Connection refused`. Bản bắt gói cho thấy SYN đi và RST/ACK quay lại gần như ngay lập tức.

Hướng xử lý:

1. Trên máy chủ, kiểm tra `ss -lntp` hoặc `Get-NetTCPConnection -State Listen`.
2. Xác minh dịch vụ có bind vào địa chỉ mà máy khách truy cập không.
3. Kiểm tra RST có xuất phát từ máy chủ hay firewall/load balancer.
4. Nếu listener không tồn tại, xem log khởi động và cấu hình cổng dịch vụ.

### Trường hợp B: kết nối chờ lâu rồi timeout

Máy khách gửi SYN nhiều lần nhưng không thấy SYN-ACK hoặc RST. Một số máy khách trong cùng mạng có thể kết nối, trong khi một mạng khác thì không.

Hướng xử lý:

1. So sánh địa chỉ nguồn của máy khách hoạt động và máy khách lỗi.
2. Kiểm tra ACL hoặc firewall có giới hạn theo dải IP nguồn không.
3. Bắt gói tại máy chủ để xác định SYN có đến không.
4. Nếu SYN đến và SYN-ACK rời máy chủ, kiểm tra router/NAT và đường trả lời.

### Trường hợp C: TCP kết nối được nhưng trang web vẫn treo

Bản bắt gói cho thấy SYN, SYN-ACK và ACK đã hoàn tất. Sau đó client gửi dữ liệu nhưng không nhận được phản hồi ứng dụng.

Điều này cho thấy TCP handshake đã thành công. Hãy kiểm tra TLS handshake, proxy, log máy chủ web, xác thực và thời gian xử lý yêu cầu. Không nên tiếp tục xem đây là lỗi cổng TCP chỉ vì trình duyệt cuối cùng báo timeout.

## 11. Phân biệt lỗi mạng với lỗi ứng dụng

Thông báo lỗi mà người dùng nhìn thấy thường gộp nhiều giai đoạn. Một quy trình chẩn đoán có thứ tự sẽ giúp thu hẹp phạm vi:

| Giai đoạn | Dấu hiệu | Công cụ phù hợp |
|---|---|---|
| Phân giải tên | Không lấy được địa chỉ IP hoặc lấy sai địa chỉ | `Resolve-DnsName`, `dig` |
| Định tuyến | Không có route phù hợp hoặc route đi sai interface | `ip route get`, `traceroute`, `tracert` |
| TCP handshake | SYN không có phản hồi, RST hoặc handshake thành công | `nc`, `Test-NetConnection`, `tcpdump`, Wireshark |
| TLS handshake | TCP đã thiết lập nhưng TLS thất bại hoặc chờ lâu | `curl -v`, log TLS, Wireshark |
| Ứng dụng | HTTP hoặc giao thức ứng dụng trả lỗi/chậm | Log ứng dụng, proxy và máy chủ |

Một lần kiểm tra TCP thành công chỉ chứng minh có thể thiết lập kết nối đến endpoint tại thời điểm đó. Nó không chứng minh dịch vụ ứng dụng hoạt động đúng, chứng chỉ TLS hợp lệ hay người dùng đã được xác thực.

## 12. Những nhầm lẫn thường gặp

- **Connection refused không đồng nghĩa chắc chắn tiến trình đã tắt.** Listener có thể bind sai địa chỉ, sai phiên bản IP hoặc firewall có thể chủ động REJECT.
- **Filtered không phải trạng thái TCP.** Đây thường là cách công cụ mô tả việc không nhận được phản hồi đủ rõ.
- **Timeout không chứng minh cổng đóng.** SYN hoặc phản hồi có thể bị mất, bị DROP hoặc không quay về được.
- **RST và timeout là hai dấu vết khác nhau.** RST là phản hồi chủ động; timeout là hết thời hạn mà không có phản hồi thích hợp.
- **Bắt tay hoàn tất không có nghĩa ứng dụng đã sẵn sàng.** TLS hoặc giao thức ứng dụng vẫn có thể lỗi sau đó.
- **Cần kiểm tra cả địa chỉ bind.** Một listener trên loopback không nhận kết nối từ máy khác qua IP LAN.
- **Cần kiểm tra cả chiều đi và chiều về.** Một SYN đến được máy chủ nhưng SYN-ACK không quay về vẫn khiến client chờ rồi timeout.

## Tự kiểm tra

1. Máy khách gửi SYN đến TCP port không có listener và nhận RST/ACK ngay lập tức. Kết quả này thường dẫn đến thông báo lỗi nào ở `connect()`?
2. Máy khách gửi SYN nhiều lần nhưng không nhận được phản hồi. Vì sao chưa thể kết luận cổng đóng?
3. Firewall DROP và firewall REJECT khác nhau thế nào khi quan sát từ máy khách?
4. Máy chủ đã gửi SYN-ACK nhưng máy khách không nhận được. Bạn nên kiểm tra những thành phần nào tiếp theo?
5. Nếu bắt tay TCP hoàn tất nhưng `curl` vẫn chờ, cần kiểm tra những giai đoạn nào sau TCP?

**Gợi ý trả lời:** (1) Thường là `Connection refused` hoặc `ECONNREFUSED`. (2) SYN hoặc phản hồi có thể bị mất, bị lọc hoặc đường trả về có vấn đề; không có phản hồi không chứng minh endpoint đóng. (3) DROP âm thầm loại bỏ gói nên thường dẫn đến retransmission/timeout; REJECT chủ động gửi RST hoặc thông báo ICMP phù hợp. (4) Kiểm tra đường trả về, NAT, ACL, firewall trung gian và định tuyến bất đối xứng. (5) Kiểm tra TLS handshake, proxy và phản hồi của giao thức ứng dụng.
