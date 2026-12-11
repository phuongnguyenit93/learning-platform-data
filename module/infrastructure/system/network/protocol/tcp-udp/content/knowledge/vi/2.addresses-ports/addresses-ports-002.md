# Cổng nguồn, cổng đích và phân kênh tới tiến trình

Một địa chỉ IP giúp gói tin tìm đến đúng giao diện mạng, nhưng một máy có thể chạy đồng thời máy chủ web, dịch vụ DNS, SSH và nhiều ứng dụng khác. Hệ điều hành cần thêm thông tin để chuyển dữ liệu đến đúng socket của ứng dụng. Thông tin đó nằm ở **giao thức tầng vận chuyển** (TCP hoặc UDP) và **cổng** (port).

Trong module `NETWORK_PROTOCOL_TCP_UDP`, đây là nền tảng để hiểu TCP truyền một luồng byte có kết nối và UDP gửi từng datagram độc lập. Cả hai đều dùng cổng để phân kênh dữ liệu, nhưng cách chúng quản lý kết nối và socket khác nhau.

Sau bài học, bạn có thể đọc địa chỉ đầu cuối trong một gói tin, xác định vai trò của cổng nguồn và cổng đích, giải thích cách hệ điều hành phân phối dữ liệu tới tiến trình, và dùng công cụ hệ thống hoặc công cụ bắt gói để tìm lỗi liên quan đến cổng.

## 1. Địa chỉ IP xác định máy/giao diện; cổng xác định điểm nhận của ứng dụng

Hãy hình dung một máy chủ có một địa chỉ IP và nhiều dịch vụ cùng hoạt động:

- Máy chủ web nhận kết nối HTTPS trên TCP port `443`.
- Máy chủ SSH nhận kết nối trên TCP port `22`.
- Dịch vụ DNS thường nhận truy vấn trên UDP port `53`, đồng thời cũng hỗ trợ TCP port `53` trong các trường hợp cần thiết.

Địa chỉ IP đưa lưu lượng đến đúng giao diện mạng. Cổng giúp ngăn xếp TCP/IP của hệ điều hành chọn đúng socket đang chờ dữ liệu. Vì vậy, một đầu cuối mạng thường được mô tả bằng cặp **địa chỉ IP và cổng**, kèm giao thức vận chuyển.

Ví dụ:

```text
192.0.2.10:53124  ->  203.0.113.20:443  TCP
       nguồn                 đích
```

Gói tin trên có:

- IP nguồn `192.0.2.10` và cổng nguồn `53124`: đầu cuối gửi gói tin.
- IP đích `203.0.113.20` và cổng đích `443`: đầu cuối nhận gói tin.
- Giao thức TCP: cho biết phần dữ liệu tầng vận chuyển là một TCP segment.

Tên **nguồn** và **đích** được xác định theo chiều của từng gói tin. Khi máy chủ trả lời, chiều thường đảo ngược: máy chủ dùng cổng `443` làm cổng nguồn và máy khách dùng `53124` làm cổng đích.

Một máy có thể có nhiều địa chỉ IP, chẳng hạn một địa chỉ cho mạng nội bộ, một địa chỉ cho mạng ngoài, và địa chỉ loopback. Do đó, không nên hiểu IP là một mã duy nhất gắn vĩnh viễn với toàn bộ máy tính; địa chỉ IP được gán cho giao diện mạng và có thể thay đổi theo cấu hình.

## 2. Cổng là gì và các dải cổng

TCP và UDP dùng trường cổng dài **16 bit**, nên giá trị cổng nằm trong khoảng `0` đến `65535`. Cổng là số định danh logic trong ngữ cảnh một giao thức vận chuyển và một địa chỉ mạng. Nó không phải số hiệu tiến trình, cũng không đại diện cho một ổ cắm vật lý trên máy tính.

IANA chia không gian cổng thành ba dải thường được gọi như sau:

| Dải cổng | Tên thường dùng | Ý nghĩa |
|---|---|---|
| `0–1023` | Well-known / system ports | Các dịch vụ phổ biến, được đăng ký cho những giao thức chuẩn. |
| `1024–49151` | Registered ports | Các ứng dụng hoặc dịch vụ có thể đăng ký sử dụng. |
| `49152–65535` | Dynamic / private ports | Dải thường được dùng cho cổng tạm thời hoặc mục đích riêng. |

Các dải trên mô tả quy ước đăng ký cổng. Hệ điều hành có thể cấu hình dải cổng tạm thời (ephemeral port range) khác nhau, vì vậy đừng giả định mọi máy đều chọn cổng máy khách từ đúng cùng một khoảng. Cổng `0` được dành riêng; trong API socket, ứng dụng thường bind vào cổng `0` để yêu cầu hệ điều hành tự chọn một cổng khả dụng.

Một số cổng dịch vụ thường gặp:

| Dịch vụ | Giao thức và cổng phổ biến | Ghi chú |
|---|---|---|
| HTTP | TCP `80` | Web không mã hóa theo mặc định. |
| HTTPS | TCP `443` | Web thường dùng TLS trên TCP; HTTP/3 dùng QUIC trên UDP `443`. |
| SSH | TCP `22` | Truy cập shell từ xa. |
| DNS | UDP `53`, TCP `53` | UDP phổ biến cho truy vấn thông thường; TCP cũng được dùng, ví dụ khi phản hồi lớn hoặc truyền vùng. |
| DHCP server/client | UDP `67` / `68` | Dùng trong quá trình cấp cấu hình mạng IPv4. |

Số cổng chỉ là quy ước giúp hai phía thống nhất cách tìm dịch vụ. Một ứng dụng có thể chạy trên cổng khác nếu máy chủ và máy khách được cấu hình tương ứng. Thấy port `443` cũng chưa đủ để kết luận dữ liệu chắc chắn là HTTPS hoặc đã được mã hóa; cần kiểm tra giao thức thực tế.

Trong URL, cổng có thể được ghi tường minh, ví dụ `https://example.com:8443/`. Nếu bỏ qua, ứng dụng thường dùng cổng mặc định theo scheme, chẳng hạn HTTP là `80` và HTTPS là `443`.

## 3. Cổng nguồn và cổng đích trong một phiên trao đổi

Với kết nối điển hình từ máy khách đến máy chủ, máy chủ cung cấp một cổng dịch vụ đã biết, còn hệ điều hành máy khách thường cấp một cổng tạm thời cho socket phía máy khách.

```text
Máy khách                                      Máy chủ
10.1.1.20:53000  ---- TCP ---->  203.0.113.10:443
       cổng nguồn                    cổng đích

10.1.1.20:53000  <--- TCP -----  203.0.113.10:443
       cổng đích                    cổng nguồn
```

Trong chiều đi, `53000` là cổng nguồn và `443` là cổng đích. Trong chiều trả lời, máy chủ gửi từ `443` về `53000`. Cổng nguồn không nhất thiết luôn là cổng tạm thời: một máy chủ có thể khởi tạo kết nối đi, và một ứng dụng có thể bind vào cổng cụ thể theo nhu cầu. Hãy đọc hai cột nguồn/đích của từng gói tin thay vì suy đoán vai trò chỉ từ con số.

Hai máy khách có thể cùng kết nối đến TCP port `443` của một máy chủ:

```text
10.1.1.20:53000  ->  203.0.113.10:443  TCP
10.1.1.21:53001  ->  203.0.113.10:443  TCP
```

Máy chủ vẫn phân biệt được hai kết nối vì địa chỉ và cổng phía máy khách khác nhau. Với TCP, một kết nối đang hoạt động thường được nhận diện bằng bộ bốn giá trị: IP nguồn, cổng nguồn, IP đích và cổng đích; giao thức TCP xác định không gian kết nối tương ứng. Cách gọi **5-tuple** bổ sung giao thức vào bộ bốn này và thường được dùng trong tường lửa, NAT hoặc phân tích luồng mạng.

## 4. Phân kênh và ghép kênh hoạt động như thế nào?

**Ghép kênh (multiplexing)** là quá trình phía gửi cho phép nhiều ứng dụng dùng chung ngăn xếp mạng. Mỗi ứng dụng gửi dữ liệu qua socket của mình; tầng vận chuyển thêm thông tin TCP/UDP và cổng vào segment hoặc datagram để dữ liệu có thể được phân biệt khi đến nơi.

**Phân kênh (demultiplexing)** là quá trình phía nhận dùng thông tin trong gói tin để chuyển dữ liệu đến socket phù hợp. Có thể hình dung luồng xử lý đơn giản như sau:

```text
Ứng dụng gửi
    |
    v
Socket của ứng dụng
    |
    v
TCP hoặc UDP thêm header (cổng nguồn, cổng đích)
    |
    v
IP chuyển gói tin đến giao diện đích
    |
    v
Hệ điều hành xác định TCP/UDP và socket phù hợp
    |
    v
Ứng dụng nhận dữ liệu qua socket
```

Hệ điều hành xét giao thức vận chuyển, địa chỉ IP và cổng cùng trạng thái của socket. Với TCP, socket lắng nghe nhận yêu cầu kết nối; sau khi bắt tay thành công, hệ điều hành tạo socket đã kết nối cho phiên cụ thể. Với UDP, ứng dụng thường bind một socket vào địa chỉ/cổng cục bộ và nhận các datagram gửi đến đó. UDP không cần thiết lập kết nối trước khi gửi từng datagram.

Một điểm quan trọng: **TCP port `53` và UDP port `53` là hai điểm nhận khác nhau**. TCP và UDP có không gian cổng riêng theo giao thức, nên một máy có thể đồng thời chạy dịch vụ TCP và UDP trên cùng một số cổng nếu ứng dụng và hệ điều hành cho phép.

## 5. Socket: giao diện giữa ứng dụng và mạng

Socket là đối tượng/giao diện mà ứng dụng dùng để gửi và nhận dữ liệu qua mạng. Một socket gắn với họ địa chỉ (ví dụ IPv4 hoặc IPv6), kiểu truyền tải (stream hoặc datagram), giao thức và thông tin địa chỉ/cổng liên quan. Socket là khái niệm ở tầng API của hệ điều hành; không nên đồng nhất nó với một cổng mạng vật lý.

### Socket TCP

Một máy chủ TCP thường thực hiện các bước:

1. `socket()`: tạo socket kiểu stream dùng TCP.
2. `bind()`: gắn socket với địa chỉ IP và cổng cục bộ cần phục vụ.
3. `listen()`: chuyển socket thành socket chờ kết nối.
4. `accept()`: nhận một kết nối đến và lấy về socket đã kết nối để trao đổi dữ liệu.

Socket lắng nghe tiếp tục chờ các kết nối mới. Mỗi lần `accept()` thành công, máy chủ có một socket kết nối riêng với thông tin đầu cuối của máy khách đó. Đây là lý do nhiều máy khách có thể cùng truy cập một cổng dịch vụ TCP trên máy chủ.

Máy khách thường tạo socket rồi gọi `connect()` đến IP và cổng máy chủ. TCP thực hiện bắt tay để thiết lập kết nối trước khi ứng dụng trao đổi luồng byte. Cổng giúp xác định dịch vụ đích; bắt tay, ACK và retransmission là các cơ chế TCP quản lý việc truyền dữ liệu trên kết nối.

### Socket UDP

Một ứng dụng UDP thường tạo socket kiểu datagram, rồi có thể `bind()` vào cổng cục bộ để nhận datagram. Ứng dụng gửi dữ liệu đến một địa chỉ/cổng đích bằng `sendto()` và nhận dữ liệu cùng thông tin người gửi bằng `recvfrom()`.

UDP không có bước `listen()`/`accept()` giống TCP và không thực hiện bắt tay TCP. Một socket UDP đã bind có thể nhận datagram từ nhiều máy gửi. API cũng cho phép gọi `connect()` trên socket UDP để đặt địa chỉ ngang hàng mặc định; thao tác này chỉ cấu hình cách gửi/nhận ở phía ứng dụng và hệ điều hành, không tạo ra handshake hay bảo đảm tin cậy như kết nối TCP.

### Địa chỉ bind và phạm vi lắng nghe

Địa chỉ mà máy chủ bind ảnh hưởng đến giao diện có thể nhận kết nối:

- `127.0.0.1`: chỉ nhận qua loopback IPv4 trên chính máy đó.
- `::1`: loopback IPv6.
- `0.0.0.0`: bind wildcard IPv4, thường có nghĩa là lắng nghe trên mọi giao diện IPv4 cục bộ.
- `::`: địa chỉ wildcard IPv6. Việc socket này có đồng thời nhận IPv4-mapped traffic hay không phụ thuộc cấu hình hệ điều hành và tùy chọn socket.
- Một địa chỉ IP cụ thể: chỉ bind vào địa chỉ đó, nếu địa chỉ đã được gán cho máy.

Nếu dịch vụ chỉ bind vào `127.0.0.1:8080`, người dùng từ máy khác không thể truy cập dịch vụ qua địa chỉ mạng LAN của máy chủ, dù tiến trình vẫn báo đang lắng nghe port `8080`. Khi kiểm tra sự cố, hãy xem cả **địa chỉ bind** và **cổng**, không chỉ nhìn thấy số cổng.

## 6. NAT và tường lửa có thể thay đổi cách nhìn về cổng

Trong mạng có NAT, router có thể thay địa chỉ IP và đôi khi cả cổng nguồn hoặc cổng đích khi chuyển tiếp gói tin. Ví dụ, router công khai `198.51.100.8:8443` có thể chuyển tiếp lưu lượng đến `10.0.0.5:443` trong mạng nội bộ. Máy khách bên ngoài nhìn thấy cổng `8443`, trong khi máy chủ nội bộ nhận kết nối tại cổng `443`.

Vì vậy, khi phân tích gói tin, hãy ghi rõ điểm bắt gói nằm ở phía trước hay phía sau NAT. Cùng một luồng có thể xuất hiện với các cặp IP/cổng khác nhau ở hai phía thiết bị dịch địa chỉ.

Tường lửa có thể cho phép hoặc chặn lưu lượng dựa trên giao thức, địa chỉ nguồn/đích và cổng. Một dịch vụ muốn truy cập được từ máy khác thường cần đồng thời:

- Tiến trình đang chạy và bind đúng địa chỉ/cổng.
- Đường định tuyến đến máy đích hoạt động.
- Tường lửa trên máy và thiết bị mạng cho phép luồng cần thiết.
- NAT hoặc port forwarding được cấu hình đúng nếu có sử dụng.

Một cổng được cho phép qua tường lửa không tự làm xuất hiện dịch vụ. Ngược lại, tiến trình đang lắng nghe cũng không bảo đảm gói tin từ bên ngoài đến được nó.

## 7. Kiểm tra cổng bằng công cụ hệ thống

Khi một dịch vụ không truy cập được, hãy kiểm tra từ máy chủ trước, sau đó kiểm tra đường đi từ máy khách.

### Linux và macOS

Liệt kê socket TCP đang lắng nghe và các socket UDP:

```bash
# Socket TCP đang lắng nghe
ss -lnt

# Socket UDP đang bind
ss -lun

# Hiển thị thêm tiến trình nếu có đủ quyền
sudo ss -lntup

# Tìm tiến trình dùng TCP port 443 (macOS/Linux có lsof)
sudo lsof -nP -iTCP:443 -sTCP:LISTEN
```

`ss` có sẵn trên Linux; `-l` lọc socket listening, `-n` giữ địa chỉ/cổng ở dạng số, `-t` chọn TCP, `-u` chọn UDP và `-p` hiển thị tiến trình khi quyền cho phép. Một socket UDP không có trạng thái `LISTEN` theo nghĩa TCP; dùng `ss -lun` để xem socket UDP đã bind. macOS thường không cài sẵn `ss`; dùng lệnh `lsof` trong ví dụ trên để tìm tiến trình sở hữu socket, hoặc `netstat -anv -p tcp` để xem trạng thái TCP.

### Windows PowerShell

```powershell
# TCP đang lắng nghe
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Các endpoint UDP cục bộ
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Tìm tên tiến trình từ PID, thay 1234 bằng OwningProcess
Get-Process -Id 1234

# Kiểm tra khả năng mở kết nối TCP đến máy chủ từ máy khách
Test-NetConnection example.com -Port 443
```

Trên Windows, có thể dùng `netstat -ano` để xem địa chỉ/cổng và PID; sau đó tra PID bằng `Get-Process`. Cần quyền phù hợp để xem đầy đủ thông tin tiến trình.

### Kiểm tra từ máy khách

```bash
# Thử thiết lập kết nối TCP đến port 443
nc -vz example.com 443

# Quan sát quá trình kết nối HTTP/TLS ở mức ứng dụng
curl -v https://example.com/
```

`nc -vz` kiểm tra TCP; nó không xác nhận một dịch vụ UDP hoạt động. Với DNS, có thể thử truy vấn cụ thể bằng `dig`, ví dụ `dig @1.1.1.1 example.com A`. Công cụ UDP thường khó kết luận chỉ từ việc không nhận được phản hồi, vì UDP không có handshake và ứng dụng có thể im lặng khi bỏ gói hoặc khi truy vấn không hợp lệ.

## 8. Đọc gói tin để xác định đúng cổng

Khi cần biết gói tin có đến máy chủ hay không, hãy bắt gói tại giao diện phù hợp và lọc theo giao thức/cổng.

```bash
# Linux: bắt gói trên mọi giao diện, lọc TCP port 443
sudo tcpdump -ni any 'tcp port 443'

# Linux: lọc UDP port 53
sudo tcpdump -ni any 'udp port 53'

# macOS: thay en0 bằng tên giao diện mạng thực tế
sudo tcpdump -ni en0 'tcp port 443 or udp port 53'
```

Trong Wireshark, một số display filter hữu ích:

```text
tcp.port == 443
udp.port == 53
ip.addr == 203.0.113.10 && tcp.port == 443
tcp.flags.syn == 1
```

Hãy đọc lần lượt giao thức, IP nguồn, cổng nguồn, IP đích và cổng đích. Một số dấu hiệu thường gặp:

- Máy khách gửi TCP SYN nhưng không thấy phản hồi: gói có thể bị chặn, bị mất trên đường đi hoặc phản hồi không quay về được. So sánh bản bắt gói ở máy khách và máy chủ để thu hẹp vị trí.
- Máy khách nhận TCP RST: thường có nghĩa đầu kia từ chối hoặc không có socket TCP phù hợp đang lắng nghe tại địa chỉ/cổng đó; cũng cần xét thiết bị trung gian có thể chủ động gửi RST.
- Bắt tay TCP hoàn tất nhưng ứng dụng vẫn lỗi: đường TCP đã thiết lập được, nên tiếp tục kiểm tra TLS, giao thức ứng dụng, xác thực hoặc nội dung yêu cầu.
- UDP không có phản hồi: chưa thể kết luận cổng đóng. Máy nhận có thể không có ứng dụng phù hợp, tường lửa có thể bỏ gói, hoặc ứng dụng không gửi phản hồi cho datagram đó.

Kết quả kiểm tra TCP từ xa chỉ cho biết khả năng thiết lập kết nối đến endpoint tại thời điểm kiểm tra. Nó không chứng minh toàn bộ chức năng ứng dụng hoạt động đúng.

## 9. Quy trình chẩn đoán nhanh

Giả sử người dùng không truy cập được `https://service.example:8443/`. Có thể kiểm tra theo trình tự:

1. **Xác nhận đích:** tên miền phân giải ra IP nào? Máy khách đang dùng IPv4 hay IPv6? URL có chỉ rõ port `8443` không?
2. **Kiểm tra listener trên máy chủ:** có socket TCP bind vào `8443` không? Nó bind vào `0.0.0.0`, một IP mạng cụ thể hay chỉ `127.0.0.1`?
3. **Xác nhận tiến trình:** PID nào sở hữu socket? Đó có phải dịch vụ dự kiến không?
4. **Thử từ máy khách:** dùng `Test-NetConnection` hoặc `nc -vz` để kiểm tra TCP. Ghi lại IP đích thực tế và kết quả.
5. **Kiểm tra tường lửa/NAT:** quy tắc có cho phép TCP `8443` không? Port forwarding có chuyển đến đúng máy và đúng cổng nội bộ không?
6. **Bắt gói hai phía nếu cần:** nếu SYN đến máy chủ nhưng không có SYN-ACK, kiểm tra listener và chính sách lọc; nếu máy chủ gửi SYN-ACK nhưng máy khách không thấy, kiểm tra đường trả về hoặc NAT.
7. **Kiểm tra tầng ứng dụng:** nếu TCP đã kết nối, xem log dịch vụ và dùng `curl -v` để tìm lỗi TLS hoặc HTTP.

Trình tự này giúp phân biệt lỗi phân giải tên, lỗi bind/socket, lỗi định tuyến, lỗi lọc gói và lỗi ứng dụng. Đừng thay đổi cấu hình tường lửa hoặc mở thêm cổng trước khi xác định được luồng cần cho phép.

## 10. Những nhầm lẫn thường gặp

- **Cổng không phải PID.** Cổng là thông tin endpoint; hệ điều hành liên kết socket với tiến trình sở hữu nó.
- **Cổng nguồn và cổng đích thay đổi theo chiều gói tin.** Cùng một phiên trao đổi có thể có vai trò nguồn/đích đảo ngược ở gói trả lời.
- **TCP và UDP có không gian cổng riêng.** TCP `53` và UDP `53` không phải cùng một socket.
- **Có listener không đồng nghĩa truy cập được từ Internet.** Bind address, route, firewall và NAT đều có thể ảnh hưởng.
- **Không thấy UDP phản hồi không chứng minh port đóng.** UDP không có handshake hay cơ chế báo lỗi kết nối tương đương TCP.
- **Số cổng không chứng minh giao thức ứng dụng.** Dịch vụ có thể chạy trên cổng tùy chỉnh; cần quan sát nội dung hoặc handshake để xác định giao thức.

## Tự kiểm tra

1. Máy khách `192.0.2.15:54001` gửi TCP đến `203.0.113.8:443`. Đâu là cổng nguồn và cổng đích? Khi máy chủ trả lời, hai cổng thường xuất hiện theo thứ tự nào?
2. Một máy chủ có TCP listener trên `0.0.0.0:8080`, nhưng không có listener UDP trên port `8080`. Máy khách gửi UDP đến port đó có được chuyển đến socket TCP không? Vì sao?
3. Dịch vụ đang bind `127.0.0.1:3000`. Vì sao máy khác trong mạng LAN không truy cập được bằng IP LAN của máy chủ?
4. Một lần kiểm tra UDP không nhận được phản hồi. Bạn cần kiểm tra thêm điều gì trước khi kết luận port bị đóng?

**Gợi ý trả lời:** (1) `54001` là nguồn, `443` là đích; gói trả lời thường có nguồn `443` và đích `54001`. (2) Không; hệ điều hành phân biệt giao thức vận chuyển, nên UDP được xử lý trong không gian socket UDP. (3) `127.0.0.1` chỉ là loopback của chính máy chủ. (4) Kiểm tra ứng dụng có bind đúng UDP IP/port không, datagram có đến máy chủ không, quy tắc lọc gói và điều kiện để ứng dụng gửi phản hồi.
