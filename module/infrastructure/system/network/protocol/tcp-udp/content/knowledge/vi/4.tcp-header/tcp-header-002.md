# Cổng nguồn và cổng đích trong phần đầu TCP

Khi một máy khách mở kết nối đến máy chủ web, TCP cần biết dữ liệu đến từ đầu nào và phải được chuyển đến dịch vụ nào ở đầu kia. Hai trường **Source Port (cổng nguồn)** và **Destination Port (cổng đích)** trong phần đầu TCP (TCP header) mang thông tin đó. Mỗi trường dài 16 bit, cho phép biểu diễn số cổng từ 0 đến 65535.

Hai trường cổng luôn được hiểu theo chiều của từng segment TCP. Segment đi từ máy khách đến máy chủ thường có cổng nguồn tạm thời của máy khách và cổng đích của dịch vụ trên máy chủ. Segment phản hồi đi theo chiều ngược lại sẽ đảo vai trò địa chỉ và cổng. Hệ điều hành kết hợp địa chỉ IP, cổng và trạng thái kết nối để phân phối segment đến đúng socket.

## 1. Vị trí của hai trường cổng trong TCP header

TCP header có độ dài tối thiểu 20 byte và có thể dài hơn khi chứa các TCP option. Hai trường cổng nằm ở bốn byte đầu tiên:

```text
  0               15 16              31
 +------------------+------------------+
 | Source Port (16) | Destination Port (16) |
 +------------------+------------------+
 |       Sequence Number (32 bit)      |
 +-------------------------------------+
 |    Acknowledgment Number (32 bit)    |
 +-------------------------------------+
 | Các trường điều khiển, Window,       |
 | Checksum, Urgent Pointer, Options... |
 +-------------------------------------+
```

Mỗi trường port là một số nguyên không dấu 16 bit. Các byte trong header được truyền theo **network byte order** (big-endian), tức byte có trọng số cao xuất hiện trước. Khi đọc bản bắt gói, công cụ phân tích thường đã chuyển hai byte thành số thập phân dễ đọc.

Hai trường này không chứa tên ứng dụng, địa chỉ IP hay thông tin xác thực. Chúng chỉ cung cấp số cổng ở tầng vận chuyển. IP header mang địa chỉ IP nguồn và đích; TCP header mang cổng nguồn và đích. Kết hợp hai tầng mới mô tả được hai đầu giao tiếp.

## 2. Cổng nguồn và cổng đích có ý nghĩa gì?

**Source Port** cho biết cổng ở phía gửi segment. **Destination Port** cho biết cổng ở phía nhận segment. “Nguồn” và “đích” được xác định theo chiều của segment đang xem, không phải vai trò cố định của máy trong toàn bộ phiên giao tiếp.

Ví dụ, máy khách `192.0.2.10` mở kết nối HTTPS đến máy chủ `198.51.100.20`. Hệ điều hành máy khách chọn cổng nguồn tạm thời `51514`, còn dịch vụ HTTPS trên máy chủ nhận kết nối ở TCP/443:

```text
Máy khách                                      Máy chủ
192.0.2.10:51514  -------------------------->  198.51.100.20:443
Source Port: 51514                              Destination Port: 443
Destination Port: 443                           Source Port: 51514 (khi phản hồi)
```

Khi máy khách gửi `SYN`, segment có:

| Trường | Giá trị |
|---|---|
| IP nguồn | `192.0.2.10` |
| TCP Source Port | `51514` |
| IP đích | `198.51.100.20` |
| TCP Destination Port | `443` |
| Cờ TCP | `SYN` |

Khi máy chủ gửi `SYN-ACK`, chiều giao tiếp đảo lại:

| Trường | Giá trị |
|---|---|
| IP nguồn | `198.51.100.20` |
| TCP Source Port | `443` |
| IP đích | `192.0.2.10` |
| TCP Destination Port | `51514` |
| Cờ TCP | `SYN`, `ACK` |

Vì vậy, không nên mặc định rằng cổng nguồn luôn là cổng máy khách hoặc cổng đích luôn là cổng máy chủ. Đó chỉ là cách thường gặp khi quan sát segment mở kết nối từ máy khách đến máy chủ. Trong segment phản hồi, vai trò hai trường đổi chỗ.

## 3. Cổng dịch vụ và cổng tạm thời

Máy chủ thường bind socket vào một cổng đã biết để máy khách có thể tìm dịch vụ. Một số ví dụ quen thuộc:

| Dịch vụ | Cổng TCP thường dùng | Ghi chú |
|---|---:|---|
| SSH | 22 | Truy cập shell từ xa |
| HTTP | 80 | Web không mã hóa ở tầng HTTP |
| HTTPS | 443 | HTTPS phổ biến trên TCP; HTTP/3 dùng QUIC trên UDP/443 |
| DNS | 53 | DNS có thể sử dụng cả UDP và TCP |
| SMTP submission | 587 | Gửi thư từ ứng dụng hoặc máy khách đến máy chủ thư |

Các số trên là quy ước phổ biến, không phải bằng chứng rằng một dịch vụ đang hoạt động. Quản trị viên có thể cấu hình ứng dụng dùng cổng khác; một cổng cũng có thể không có tiến trình nào lắng nghe.

Máy khách thường không cần một cổng cố định để bắt đầu kết nối. Hệ điều hành cấp một **ephemeral port** (cổng tạm thời) còn phù hợp từ dải cổng động được cấu hình trên máy. Ví dụ `51514` trong phần trước chỉ là một giá trị minh họa. Dải cổng tạm thời khác nhau giữa hệ điều hành và có thể được quản trị viên thay đổi.

Các dải cổng được IANA phân loại như sau:

| Phạm vi | Tên | Mục đích chung |
|---|---|---|
| 0–1023 | System / Well-Known Ports | Các dịch vụ hệ thống và dịch vụ phổ biến |
| 1024–49151 | User / Registered Ports | Các cổng được đăng ký cho ứng dụng và dịch vụ |
| 49152–65535 | Dynamic / Private Ports | Thường được dùng cho cấp phát động hoặc mục đích riêng |

Cổng 0 được dành riêng; trong API socket, bind vào cổng 0 thường yêu cầu hệ điều hành chọn một cổng khả dụng. Dải ephemeral thực tế không nhất thiết trùng hoàn toàn với dải Dynamic/Private của IANA. Do đó, không nên suy ra một cổng chắc chắn là cổng tạm thời chỉ từ con số của nó.

## 4. Cách hệ điều hành dùng cổng để phân phối kết nối

Trên máy chủ, chương trình thường tạo socket TCP, bind vào địa chỉ IP và cổng dịch vụ, rồi gọi `listen` để chờ kết nối. Khi có kết nối đến, `accept` trả về một socket đã thiết lập cho máy khách đó. Socket đang lắng nghe tiếp tục nhận các yêu cầu kết nối mới.

Một máy chủ có thể phục vụ nhiều máy khách trên cùng cổng TCP/443 vì mỗi kết nối được phân biệt bằng thông tin hai đầu. Ví dụ:

| Kết nối | Đầu khách | Đầu máy chủ |
|---|---|---|
| A | `192.0.2.10:51514` | `198.51.100.20:443` |
| B | `192.0.2.11:51514` | `198.51.100.20:443` |
| C | `192.0.2.10:51515` | `198.51.100.20:443` |

Ba kết nối có thể cùng dùng cổng đích 443 nhưng vẫn khác nhau vì địa chỉ nguồn hoặc cổng nguồn khác nhau. Kernel dùng địa chỉ và cổng ở cả hai đầu cùng giao thức TCP để xác định socket của kết nối đã thiết lập. Khi máy chủ gửi dữ liệu về một máy khách, nó dùng địa chỉ và cổng của đầu khách làm đích.

Một cách mô tả đầy đủ luồng TCP là **5-tuple**:

1. Địa chỉ IP nguồn.
2. Cổng nguồn.
3. Địa chỉ IP đích.
4. Cổng đích.
5. Giao thức vận chuyển (`TCP` trong trường hợp này).

Trong phạm vi TCP, bộ bốn địa chỉ/cổng hai đầu thường được gọi là 4-tuple của kết nối; thêm giao thức thành 5-tuple giúp phân biệt với lưu lượng UDP hoặc giao thức vận chuyển khác. Chỉ có số cổng đích không đủ để xác định duy nhất một kết nối.

## 5. NAT có thể thay đổi cổng nguồn hoặc cổng đích

Trong mạng có NAT/PAT, thiết bị trung gian có thể thay đổi địa chỉ IP và đôi khi cả số cổng để nhiều máy nội bộ chia sẻ một địa chỉ IP công cộng. Ví dụ:

```text
Trước NAT:
192.168.1.25:51514  ->  198.51.100.20:443

Sau NAT:
203.0.113.8:62001  ->  198.51.100.20:443
```

Máy chủ nhìn thấy kết nối đến từ `203.0.113.8:62001`. Thiết bị NAT lưu bảng ánh xạ để chuyển segment phản hồi về đúng máy nội bộ `192.168.1.25:51514`. Cổng nguồn có thể được giữ nguyên nếu không xung đột, hoặc được đổi sang giá trị khác như trong ví dụ.

Khi NAT sửa địa chỉ IP hoặc trường cổng, nó cũng phải cập nhật checksum TCP phù hợp vì checksum TCP bao gồm toàn bộ TCP segment (header và dữ liệu) cùng pseudo-header chứa địa chỉ IP nguồn/đích. Vì vậy, bản bắt gói ở máy nội bộ và bản bắt gói phía ngoài NAT có thể hiển thị cổng nguồn khác nhau mà vẫn thuộc cùng một kết nối.

NAT không làm thay đổi ý nghĩa cơ bản của hai trường: Source Port vẫn là cổng nguồn trong segment tại điểm quan sát, Destination Port vẫn là cổng đích tại điểm quan sát. Khi đối chiếu log và packet capture, luôn ghi rõ vị trí bắt gói nằm trước hay sau NAT.

## 6. Đọc cổng trong Wireshark và tcpdump

Khi điều tra một kết nối, hãy ghi lại cả địa chỉ IP và cổng hai đầu. Trong Wireshark, các display filter sau thường hữu ích:

| Bộ lọc | Ý nghĩa |
|---|---|
| `tcp.srcport == 51514` | Segment có cổng nguồn TCP là 51514 |
| `tcp.dstport == 443` | Segment có cổng đích TCP là 443 |
| `tcp.port == 443` | Segment có cổng nguồn hoặc cổng đích là 443 |
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Segment SYN mở kết nối, chưa phải SYN-ACK |
| `ip.addr == 198.51.100.20 && tcp.port == 443` | TCP có một đầu là máy chủ ví dụ và một đầu dùng cổng 443 |

Để xem toàn bộ một cuộc trao đổi cụ thể, chọn một packet thuộc kết nối rồi dùng Follow TCP Stream. Wireshark sẽ nhóm các segment theo luồng TCP, giúp quan sát cả hai chiều dù Source Port và Destination Port đổi chỗ trong các segment phản hồi.

Trên Linux, `tcpdump` có thể lọc theo máy chủ và cổng:

```bash
sudo tcpdump -nn -i any 'tcp and host 198.51.100.20 and port 443'
```

Tùy chọn `-nn` giữ địa chỉ và cổng ở dạng số để tránh phân giải tên dịch vụ. Biểu thức `port 443` khớp khi cổng nguồn hoặc cổng đích là 443; nếu chỉ muốn một chiều, dùng `src port 51514` hoặc `dst port 443` kết hợp với địa chỉ phù hợp.

Trên máy Linux, có thể xem socket TCP đang hoạt động bằng:

```bash
ss -tnp
ss -ltnp 'sport = :443'
```

Lệnh đầu hiển thị các kết nối TCP cùng địa chỉ/cổng hai đầu; lệnh thứ hai lọc socket TCP đang lắng nghe ở cổng cục bộ 443. Trên Windows PowerShell:

```powershell
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

Get-NetTCPConnection -State Listen -LocalPort 443
```

Trong bảng của Windows, `LocalPort` là cổng ở phía máy đang chạy lệnh; `RemotePort` là cổng phía bên kia. Trên máy khách, LocalPort thường là ephemeral và RemotePort thường là cổng dịch vụ. Trên máy chủ, một kết nối đã thiết lập có LocalPort là cổng dịch vụ và RemotePort là cổng máy khách.

## 7. Quy trình chẩn đoán khi kết nối TCP không đến đúng dịch vụ

Khi máy khách không kết nối được, hãy kiểm tra theo thứ tự để xác định vấn đề nằm ở địa chỉ, cổng hay dịch vụ:

1. **Xác định endpoint dự kiến:** ghi địa chỉ IP máy chủ và cổng TCP dịch vụ. Xác nhận ứng dụng đang dùng TCP; số cổng giống nhau trên UDP không chứng minh TCP có dịch vụ.
2. **Kiểm tra máy chủ có bind/listen đúng không:** dùng `ss -ltnp` trên Linux hoặc `Get-NetTCPConnection -State Listen` trên Windows. Xem địa chỉ bind là `0.0.0.0`, `::` hay một IP cụ thể; dịch vụ chỉ bind loopback sẽ không nhận kết nối từ máy khác.
3. **Kiểm tra kết nối từ máy khách:** dùng `Test-NetConnection <host> -Port 443` trên Windows hoặc `nc -vz <host> 443` trên hệ thống có netcat. Đây là phép thử TCP, không phải kiểm tra nội dung HTTPS.
4. **Bắt gói ở hai đầu:** xem SYN có đến máy chủ không, SYN-ACK có được gửi lại không, và segment phản hồi có quay về máy khách không. Kiểm tra cả cổng nguồn/đích ở từng chiều.
5. **Xem xét NAT và firewall:** xác minh quy tắc cho phép đúng giao thức TCP, địa chỉ và cổng. Đối chiếu bảng NAT để biết cổng có bị dịch hay không.
6. **Kiểm tra tầng ứng dụng sau khi TCP kết nối:** nếu bắt tay TCP thành công nhưng ứng dụng vẫn lỗi, kiểm tra TLS, HTTP, xác thực, proxy và log dịch vụ.

Một số dấu hiệu thường gặp:

- **SYN gửi đến đúng IP nhưng sai Destination Port:** máy khách có thể đang dùng nhầm cổng hoặc cấu hình URL/endpoint không đúng.
- **SYN đến máy chủ nhưng không có socket lắng nghe:** máy chủ có thể gửi RST hoặc từ chối kết nối tùy trạng thái và chính sách hệ thống.
- **SYN không xuất hiện ở máy chủ:** xem đường định tuyến, firewall, NAT và điểm bắt gói để tìm nơi packet bị loại bỏ.
- **SYN-ACK rời máy chủ nhưng không đến máy khách:** kiểm tra đường về, NAT state và chính sách lọc theo chiều ngược lại.
- **Cổng trong log khác với cổng trong packet capture:** xác định vị trí log/bắt gói so với NAT, proxy hoặc load balancer; các thiết bị này có thể kết thúc hoặc tạo kết nối TCP mới.

## 8. Những nhầm lẫn cần tránh

**“Cổng nguồn luôn là cổng ngẫu nhiên của máy khách.”** Không hẳn. Máy khách thường được hệ điều hành cấp ephemeral port, nhưng ứng dụng có thể bind một cổng nguồn cụ thể. Một segment từ máy chủ phản hồi cũng dùng cổng dịch vụ làm Source Port.

**“Cổng đích là định danh duy nhất của kết nối.”** Không đúng. Nhiều máy khách có thể kết nối cùng một cổng dịch vụ trên máy chủ. Cần địa chỉ IP và cổng của cả hai đầu, cùng giao thức, để phân biệt kết nối.

**“Cổng 443 có nghĩa chắc chắn là HTTPS.”** Không đúng. Cổng là quy ước. Muốn xác nhận giao thức ứng dụng phải xem nội dung trao đổi, cấu hình dịch vụ hoặc quá trình TLS/HTTP. TCP/443 và UDP/443 cũng là hai endpoint vận chuyển khác nhau.

**“Cổng nguồn và cổng đích giữ nguyên trong suốt phiên.”** Không đúng khi đổi chiều segment. Segment phản hồi đảo địa chỉ IP và cổng nguồn/đích. NAT hoặc proxy còn có thể thay đổi endpoint quan sát được.

**“Thấy một cổng đang LISTEN nghĩa là máy khác chắc chắn truy cập được.”** Không đúng. Socket có thể chỉ bind loopback hoặc một interface cụ thể; firewall, định tuyến, NAT và chính sách mạng vẫn có thể chặn truy cập.

## 9. Nguyên tắc ghi nhận endpoint

Khi ghi log, cấu hình firewall hoặc báo cáo sự cố, hãy ghi đầy đủ giao thức, địa chỉ IP và cổng ở cả hai đầu. Ví dụ:

```text
TCP 192.0.2.10:51514 -> 198.51.100.20:443
```

Đây là cách ghi theo chiều của segment đang quan sát. Khi đọc segment phản hồi, viết lại theo chiều ngược lại. Nếu có NAT hoặc proxy, ghi thêm điểm quan sát để người khác có thể đối chiếu cùng một phiên trên các đoạn mạng khác nhau.

Hai trường Source Port và Destination Port là phần đầu tiên của TCP header, nhưng chỉ có ý nghĩa khi đặt trong ngữ cảnh địa chỉ IP và chiều truyền. Nắm được cách cổng nguồn, cổng đích, socket lắng nghe và 4-tuple phối hợp sẽ giúp đọc packet capture chính xác và khoanh vùng lỗi kết nối nhanh hơn.
