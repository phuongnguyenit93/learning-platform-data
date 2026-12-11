# Bộ địa chỉ định danh luồng và kết nối

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt vai trò của địa chỉ IP, số cổng và địa chỉ ở tầng liên kết.
- Đọc một endpoint và phân tích bộ năm thành phần (5-tuple) của một luồng mạng.
- Giải thích cách TCP phân biệt nhiều kết nối cùng đến một cổng dịch vụ.
- Phân biệt socket lắng nghe, socket kết nối và cách UDP được nhận diện khi không có kết nối ở tầng giao vận.
- Nhận biết ảnh hưởng của cổng tạm, địa chỉ wildcard, NAT và firewall khi chẩn đoán sự cố.

## 1. Vì sao cần nhiều loại địa chỉ?

Một gói tin đi qua nhiều tầng mạng. Mỗi tầng dùng thông tin định danh riêng để đưa dữ liệu đến đúng nơi:

~~~mermaid
flowchart TD
    A[Ứng dụng: dữ liệu và dịch vụ]
    T[Tầng giao vận: cổng nguồn và cổng đích]
    I[Tầng Internet: địa chỉ IP nguồn và đích]
    L[Tầng liên kết: địa chỉ MAC trên từng chặng]
    A --> T --> I --> L
~~~

- **Địa chỉ IP** xác định giao diện mạng ở tầng Internet để định tuyến gói tin giữa các mạng. IPv4 dùng địa chỉ 32 bit; IPv6 dùng địa chỉ 128 bit.
- **Số cổng** xác định điểm giao tiếp của một ứng dụng hoặc dịch vụ trong phạm vi một giao thức tầng giao vận trên máy nhận.
- **Địa chỉ MAC** được dùng để chuyển frame trên một liên kết mạng cục bộ. Địa chỉ MAC đích thường thay đổi qua từng chặng khi gói IP đi qua router.

Vì vậy, IP giúp gói tin đến đúng giao diện mạng, còn cổng giúp hệ điều hành phân phối dữ liệu đến đúng socket. Chỉ biết IP đích chưa đủ để phân biệt máy chủ web, máy chủ DNS và các ứng dụng khác đang chạy trên cùng máy.

Địa chỉ IP cũng không nhất thiết là định danh cố định của một máy vật lý. Một máy có thể có nhiều giao diện và nhiều địa chỉ; địa chỉ có thể được cấp động, là địa chỉ riêng trong mạng nội bộ hoặc được ánh xạ qua NAT khi đi ra Internet.

## 2. Số cổng và endpoint

Số cổng TCP hoặc UDP có độ dài 16 bit, nên có các giá trị từ 0 đến 65535. Cổng được xét trong phạm vi một giao thức: TCP/53 và UDP/53 là hai điểm giao tiếp khác nhau, dù cùng mang số 53. Port 0 được dành riêng cho mục đích đặc biệt và không phải cổng dịch vụ thông thường.

Các dải cổng thường được IANA phân loại như sau:

| Dải | Tên | Cách sử dụng thường gặp |
|---|---|---|
| 0–1023 | System / well-known ports | Dịch vụ phổ biến như HTTP TCP/80, HTTPS TCP/443 và DNS UDP hoặc TCP/53. |
| 1024–49151 | User / registered ports | Ứng dụng và dịch vụ được đăng ký hoặc cấu hình sử dụng. |
| 49152–65535 | Dynamic / private ports | Thường được dùng làm cổng tạm cho phía khởi tạo kết nối. |

Hệ điều hành thường chọn một **ephemeral port** (cổng tạm) cho ứng dụng khách khi ứng dụng mở kết nối đi. Dải cổng tạm thực tế có thể cấu hình theo hệ điều hành và chính sách mạng; không nên giả định mọi máy đều chỉ chọn trong cùng một dải cố định.

Một **endpoint** ở tầng giao vận có thể được mô tả bằng bộ ba:

`(địa chỉ IP, số cổng, giao thức)`

Ví dụ:

- `192.0.2.10:443/TCP` là endpoint IPv4 dùng TCP trên cổng 443.
- `192.0.2.10:53/UDP` là endpoint trên cùng địa chỉ IP nhưng dùng UDP và cổng 53.
- `[2001:db8::10]:443/TCP` là cách viết endpoint IPv6; dấu ngoặc vuông giúp phân biệt phần địa chỉ IPv6 có chứa dấu hai chấm với phần cổng.

Địa chỉ `127.0.0.1` (IPv4) và `::1` (IPv6) là địa chỉ loopback, dùng để một tiến trình giao tiếp với dịch vụ trên cùng máy. Chúng không đại diện cho địa chỉ có thể định tuyến đến một máy khác trên mạng.

## 3. Bộ năm thành phần định danh một luồng

Khi phân tích gói tin hoặc log mạng, người ta thường dùng **5-tuple** để mô tả luồng giao tiếp:

1. Địa chỉ IP nguồn
2. Cổng nguồn
3. Địa chỉ IP đích
4. Cổng đích
5. Giao thức tầng giao vận (TCP hoặc UDP)

Ví dụ một máy khách mở kết nối HTTPS:

| Thành phần | Giá trị ví dụ |
|---|---|
| IP nguồn | `192.0.2.25` |
| Cổng nguồn | `53014` |
| IP đích | `198.51.100.20` |
| Cổng đích | `443` |
| Giao thức | `TCP` |

Có thể viết gọn chiều đi là:

`TCP 192.0.2.25:53014 → 198.51.100.20:443`

Máy chủ phản hồi theo chiều ngược lại:

`TCP 198.51.100.20:443 → 192.0.2.25:53014`

Chiều ngược có cùng hai endpoint nhưng vị trí nguồn và đích được hoán đổi. Khi phân tích lưu lượng, cần xác định rõ chiều gói đang quan sát. Một hệ thống giám sát có thể lưu hai chiều thành hai luồng riêng hoặc chuẩn hóa chúng thành một phiên hai chiều.

5-tuple có ích vì một địa chỉ IP máy chủ và một cổng dịch vụ có thể phục vụ nhiều luồng đồng thời. Ví dụ, hai máy khách cùng truy cập `198.51.100.20:443` nhưng dùng cổng nguồn lần lượt là `53014` và `53015`; hai kết nối có 5-tuple khác nhau và hệ điều hành có thể chuyển dữ liệu đến đúng socket tương ứng.

**Không có một số cổng đơn lẻ nào định danh duy nhất một kết nối trên toàn mạng.** Muốn phân biệt luồng, phải xét địa chỉ ở hai đầu, cổng ở hai đầu và giao thức.

## 4. TCP dùng cặp socket để phân biệt kết nối

Với TCP, một kết nối được nhận diện bằng cặp socket ở hai đầu: socket cục bộ và socket từ xa. Mỗi socket endpoint bao gồm địa chỉ IP và cổng; giao thức TCP xác định không gian kết nối đang xét. Vì vậy, trong thực tế, bộ 5-tuple của chiều gói là cách thuận tiện để nhận diện một luồng TCP cụ thể.

Máy chủ thường bind một socket vào cổng dịch vụ rồi chuyển socket sang trạng thái lắng nghe. Ví dụ, máy chủ HTTPS có thể lắng nghe trên TCP/443. Khi các máy khách kết nối, hệ điều hành tạo socket kết nối riêng cho từng kết nối được chấp nhận. Socket lắng nghe tiếp tục nhận yêu cầu kết nối mới.

~~~mermaid
flowchart TD
    C1[Máy khách A<br/>192.0.2.25:53014]
    C2[Máy khách B<br/>192.0.2.26:53015]
    L[Socket lắng nghe<br/>198.51.100.20:443/TCP]
    S1[Socket kết nối A<br/>192.0.2.25:53014 ↔ 198.51.100.20:443]
    S2[Socket kết nối B<br/>192.0.2.26:53015 ↔ 198.51.100.20:443]
    C1 --> S1
    C2 --> S2
    L --> S1
    L --> S2
~~~

Hai kết nối trên có cùng IP và cổng phía máy chủ, nhưng endpoint phía máy khách khác nhau. Vì vậy, một máy chủ không cần cấp một cổng dịch vụ mới cho từng khách hàng. Một tiến trình máy chủ có thể quản lý nhiều socket kết nối cùng lúc.

Phân biệt ba khái niệm:

- **Socket lắng nghe (listening socket):** chờ yêu cầu kết nối đến trên địa chỉ/cổng cục bộ.
- **Socket kết nối (connected socket):** đại diện cho một kết nối TCP cụ thể với endpoint cục bộ và từ xa.
- **Cổng dịch vụ:** số cổng mà ứng dụng máy chủ công bố hoặc cấu hình để máy khách kết nối.

## 5. Địa chỉ wildcard và địa chỉ bind

Khi một ứng dụng máy chủ bind socket, nó có thể chọn một địa chỉ IP cụ thể hoặc địa chỉ wildcard:

| Địa chỉ bind | Ý nghĩa thường gặp |
|---|---|
| `127.0.0.1:8080` | Chỉ nhận kết nối IPv4 qua loopback trên chính máy đó. |
| `192.0.2.10:8080` | Nhận kết nối qua giao diện có địa chỉ IPv4 cụ thể này. |
| `0.0.0.0:8080` | Bind trên mọi giao diện IPv4 cục bộ phù hợp. |
| `[::1]:8080` | Chỉ nhận kết nối IPv6 qua loopback. |
| `[::]:8080` | Bind wildcard trên các giao diện IPv6; hành vi nhận cả IPv4 còn tùy cấu hình dual-stack của hệ điều hành và socket. |

`0.0.0.0` và `::` là địa chỉ wildcard dùng khi bind, không phải địa chỉ đích mà máy khách thông thường dùng để truy cập máy chủ. Nếu dịch vụ chỉ bind vào loopback, máy khác trong mạng sẽ không thể kết nối trực tiếp đến dịch vụ đó qua địa chỉ LAN của máy chủ.

Việc chọn địa chỉ bind ảnh hưởng trực tiếp đến khả năng truy cập. Khi một dịch vụ báo đang chạy nhưng máy khách không kết nối được, hãy kiểm tra nó đang lắng nghe trên loopback, một giao diện cụ thể hay wildcard.

## 6. UDP và khái niệm luồng

UDP không thiết lập kết nối ở tầng giao vận. Mỗi datagram chứa thông tin cổng nguồn và cổng đích; IP bên ngoài cung cấp địa chỉ nguồn và địa chỉ đích. Công cụ giám sát vẫn có thể nhóm các datagram có cùng 5-tuple thành một luồng UDP để thống kê hoặc phân tích.

Điều đó không có nghĩa UDP có kết nối tin cậy giống TCP. UDP không duy trì handshake, số thứ tự, ACK hay trạng thái truyền lại tích hợp. Một ứng dụng có thể tạo UDP socket ở chế độ “connected” để đặt peer mặc định hoặc lọc datagram từ peer đó; thao tác API này không thực hiện bắt tay TCP và không biến UDP thành giao thức có bảo đảm giao nhận.

Ví dụ, một máy khách DNS có thể gửi truy vấn từ `192.0.2.25:53014` đến máy chủ `198.51.100.53:53` bằng UDP. Phản hồi thường đi theo chiều ngược lại. Cổng nguồn có thể thay đổi giữa các truy vấn hoặc socket; máy chủ dùng địa chỉ và cổng nguồn của datagram để gửi phản hồi về đúng endpoint.

## 7. NAT làm thay đổi bộ địa chỉ quan sát được

Trong mạng gia đình hoặc doanh nghiệp, nhiều máy dùng địa chỉ IP riêng và chia sẻ một địa chỉ IP công cộng thông qua NAT/PAT. Bộ định tuyến có thể thay đổi địa chỉ IP nguồn và cả cổng nguồn để phân biệt các luồng đi ra.

Ví dụ trước NAT:

`TCP 10.0.0.8:51522 → 203.0.113.40:443`

Sau khi NAT ánh xạ:

`TCP 198.51.100.7:62001 → 203.0.113.40:443`

Thiết bị NAT lưu ánh xạ để chuyển gói phản hồi từ `203.0.113.40:443` về đúng máy nội bộ `10.0.0.8:51522`. Khi NAT thay đổi địa chỉ hoặc cổng trong header, nó cũng xử lý các checksum liên quan để gói tin còn hợp lệ.

Do đó, cùng một kết nối có thể xuất hiện với 5-tuple khác nhau ở hai phía thiết bị NAT. Khi đối chiếu bản ghi firewall, log máy chủ và bản bắt gói ở máy khách, cần xác định vị trí bắt gói và xem xét ánh xạ NAT. Nếu cấu hình port forwarding, NAT còn có thể thay đổi cả endpoint đích để chuyển lưu lượng từ một cổng công khai đến máy chủ nội bộ.

## 8. Dùng địa chỉ và cổng để chẩn đoán

Khi một kết nối thất bại, hãy ghi lại đủ năm thành phần và chiều lưu lượng trước khi kết luận. Những công cụ sau giúp kiểm tra socket và gói tin:

| Công cụ | Ví dụ | Mục đích |
|---|---|---|
| `ss` trên Linux | `ss -lntp` | Xem socket TCP đang lắng nghe và tiến trình liên quan. |
| `ss` trên Linux | `ss -lunp` | Xem endpoint UDP đang được bind. |
| PowerShell | `Get-NetTCPConnection -LocalPort 443` | Kiểm tra các kết nối TCP có cổng cục bộ 443. |
| PowerShell | `Get-NetUDPEndpoint -LocalPort 53` | Kiểm tra endpoint UDP đang bind cổng cục bộ 53. |
| Wireshark | `tcp.port == 443` | Lọc gói TCP có cổng nguồn hoặc đích là 443. |
| Wireshark | `udp.port == 53` | Lọc gói UDP có cổng nguồn hoặc đích là 53. |

Một quy trình thực hành:

1. Ghi lại giao thức, IP nguồn, cổng nguồn, IP đích và cổng đích mà ứng dụng thực sự sử dụng.
2. Kiểm tra IP đích có đúng với máy chủ dự kiến không; với IPv6, xác nhận ứng dụng có đang dùng địa chỉ IPv6 trong khi dịch vụ chỉ lắng nghe IPv4 hay không.
3. Trên máy chủ, kiểm tra dịch vụ có bind đúng cổng và đúng giao diện mạng hay không. Một dịch vụ chỉ bind vào `127.0.0.1` sẽ không nhận kết nối đến từ máy khác.
4. Kiểm tra firewall theo đúng giao thức và chiều lưu lượng. Quy tắc cho TCP/443 không tự động cho phép UDP/443.
5. Nếu có NAT hoặc load balancer, so sánh 5-tuple ở hai phía thiết bị để xác định địa chỉ/cổng đã được ánh xạ như thế nào.
6. Với TCP, đối chiếu tuple của SYN, SYN-ACK và ACK để xác định hai đầu có đang nói về cùng một kết nối hay không. Với UDP, kiểm tra datagram và phản hồi theo tuple tương ứng.

Không nên chỉ tìm một số cổng trong log rồi kết luận đã tìm thấy đúng kết nối. Nhiều ứng dụng có thể dùng cùng số cổng ở các địa chỉ khác nhau; TCP và UDP cũng có không gian cổng riêng. Hãy đối chiếu đầy đủ giao thức, địa chỉ và cổng ở cả hai đầu.

## 9. Các nhầm lẫn thường gặp

- **“Cổng 443 luôn là HTTPS.”** 443 thường được dùng cho HTTPS, nhưng số cổng không chứng minh nội dung ứng dụng. Dịch vụ khác vẫn có thể bind cổng này nếu hệ điều hành và cấu hình cho phép.
- **“Một cổng máy chủ chỉ phục vụ được một máy khách.”** Một socket lắng nghe có thể chấp nhận nhiều kết nối TCP; từng kết nối được phân biệt bằng endpoint ở hai đầu.
- **“UDP có connected socket nên UDP có handshake.”** Connected UDP socket là lựa chọn ở API hệ điều hành; UDP vẫn không có handshake và bảo đảm giao nhận như TCP.
- **“Địa chỉ wildcard là địa chỉ máy chủ để kết nối.”** Wildcard chỉ có ý nghĩa bind cục bộ. Máy khách cần địa chỉ cụ thể có thể định tuyến hoặc địa chỉ loopback nếu chạy cùng máy.
- **“5-tuple luôn giống nhau ở mọi điểm bắt gói.”** NAT, proxy hoặc load balancer có thể thay đổi một hay nhiều thành phần trên đường đi.

## Ghi nhớ

Địa chỉ IP định vị giao diện mạng, số cổng phân biệt điểm giao tiếp của ứng dụng trong một giao thức, còn địa chỉ liên kết phục vụ chuyển frame trên từng chặng. 5-tuple gồm IP nguồn, cổng nguồn, IP đích, cổng đích và giao thức; nó giúp nhận diện luồng mạng theo một chiều. TCP dùng cặp endpoint để phân biệt nhiều kết nối cùng chia sẻ một cổng dịch vụ. UDP không có kết nối ở tầng giao vận nhưng datagram vẫn có thể được nhóm theo 5-tuple. Khi chẩn đoán, cần xét wildcard bind, cổng tạm, NAT và chiều lưu lượng để hiểu đúng bộ địa chỉ quan sát được.
