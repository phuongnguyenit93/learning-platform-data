# Cổng phổ biến, cổng đăng ký và cổng tạm thời

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu cách TCP truyền một luồng byte có kết nối và cách UDP gửi các datagram độc lập. Hai giao thức có những đánh đổi khác nhau về thứ tự, độ tin cậy và độ trễ: TCP thiết lập kết nối, dùng ACK và truyền lại dữ liệu khi cần, đồng thời có cơ chế điều khiển luồng và điều khiển tắc nghẽn; UDP giữ phần vận chuyển gọn nhẹ và để ứng dụng tự quyết định có cần bổ sung các cơ chế đó hay không. Dù dùng giao thức nào, hệ điều hành vẫn cần một cách xác định dữ liệu đến thuộc về tiến trình hoặc dịch vụ nào. **Cổng (port)** đảm nhiệm một phần việc đó.

Bài học này giải thích các dải cổng phổ biến, cổng đăng ký và cổng tạm thời; cách đọc một cặp địa chỉ IP–cổng; và cách kiểm tra cổng khi chẩn đoán kết nối TCP/UDP.

## 1. Cổng là gì và dùng để làm gì?

Địa chỉ IP giúp định vị một giao diện mạng trên máy chủ hoặc thiết bị. Cổng giúp tầng vận chuyển phân phối dữ liệu đến đúng socket của ứng dụng trên thiết bị đó. Trong TCP và UDP, số cổng có độ dài 16 bit, vì vậy có các giá trị từ `0` đến `65535`.

Một gói TCP hoặc UDP có cổng nguồn và cổng đích:

- **Cổng nguồn (source port):** thường xác định socket phía gửi. Với kết nối do máy khách khởi tạo, hệ điều hành thường tự chọn một cổng tạm thời.
- **Cổng đích (destination port):** thường xác định dịch vụ hoặc socket mà phía nhận muốn liên lạc. Ví dụ, máy chủ web thường nhận HTTPS trên TCP cổng `443`.

Ví dụ, khi trình duyệt mở kết nối HTTPS đến máy chủ `203.0.113.20`, một kết nối có thể dùng bộ thông tin sau:

```text
Máy khách: 192.0.2.10:53124
Máy chủ:   203.0.113.20:443
Giao thức: TCP

Chiều gửi: 192.0.2.10:53124  -> 203.0.113.20:443
Chiều về:  203.0.113.20:443 -> 192.0.2.10:53124
```

`53124` là ví dụ về cổng nguồn tạm thời của máy khách; `443` là cổng đích mà dịch vụ HTTPS thường sử dụng. Địa chỉ IP và cổng kết hợp giúp phân biệt các đầu cuối giao tiếp.

### Cổng TCP và cổng UDP là hai không gian riêng

TCP và UDP đều có trường cổng 16 bit, nhưng một số cổng được xét cùng với giao thức vận chuyển. Do đó, TCP `443` và UDP `443` là hai điểm cuối khác nhau. Một máy có thể đồng thời cung cấp HTTPS qua TCP `443` và HTTP/3 qua QUIC trên UDP `443`, miễn là các ứng dụng và cấu hình socket tương ứng cho phép.

Không nên chỉ ghi “cổng 443 đang mở” khi chẩn đoán. Cần nói rõ **TCP hay UDP**, địa chỉ đích nào, và đang kiểm tra từ mạng nào. Tường lửa có thể cho phép TCP `443` nhưng chặn UDP `443`.

## 2. Ba dải cổng theo quy ước IANA

IANA chia không gian số cổng TCP/UDP thành ba dải chính. Đây là quy ước phân bổ và đăng ký; nó giúp các nhà phát triển, quản trị viên và công cụ mạng dùng số cổng nhất quán.

| Dải cổng | Tên thường dùng | Mục đích |
|---|---|---|
| `0–1023` | System Ports, thường gọi là well-known ports | Các dịch vụ và giao thức phổ biến, có số cổng được biết rộng rãi. |
| `1024–49151` | User Ports, thường gọi là registered ports | Các ứng dụng hoặc dịch vụ được đăng ký với IANA để tránh xung đột tên cổng trong hệ sinh thái. |
| `49152–65535` | Dynamic/Private Ports, thường gọi là ephemeral ports trong nhiều tài liệu | Dải dành cho việc cấp phát động hoặc sử dụng riêng; thường được dùng làm cổng tạm thời phía máy khách. |

### 2.1. Cổng hệ thống (0–1023)

Đây là nhóm chứa nhiều cổng quen thuộc như HTTP `80`, HTTPS `443`, DNS `53` và SSH `22`. Khi thấy một dịch vụ lắng nghe trên một trong các cổng này, ta có thể hình thành giả thuyết ban đầu về loại dịch vụ đang chạy.

Số `0` có vị trí đặc biệt và được dành riêng; ứng dụng thông thường không cấu hình một dịch vụ mạng để lắng nghe như một cổng dịch vụ thông thường trên cổng `0`. Trong nhiều API socket, yêu cầu bind vào cổng `0` có nghĩa là đề nghị hệ điều hành tự chọn một cổng khả dụng.

### 2.2. Cổng đăng ký (1024–49151)

Nhà cung cấp có thể đăng ký một cổng trong dải này cho ứng dụng hoặc giao thức của mình. Ví dụ thường gặp là MySQL TCP `3306` và PostgreSQL TCP `5432`. Việc đăng ký giúp giảm nguy cơ nhiều ứng dụng độc lập tự chọn cùng một số cổng theo những ý nghĩa khác nhau.

“Đã đăng ký” không có nghĩa là mọi máy đều phải chạy dịch vụ đó trên cổng ấy, cũng không có nghĩa cổng luôn mở. Quản trị viên có thể cấu hình ứng dụng dùng cổng khác; một máy không cài ứng dụng tương ứng sẽ không có tiến trình lắng nghe.

### 2.3. Cổng tạm thời (dynamic/ephemeral)

Khi máy khách chủ động kết nối đến một máy chủ, nó thường cần một cổng nguồn để phân biệt phiên giao tiếp. Hệ điều hành có thể tự cấp một cổng còn trống trong phạm vi cổng tạm thời đang được cấu hình.

Ví dụ, trình duyệt có thể mở nhiều kết nối đồng thời đến cùng máy chủ HTTPS. Các kết nối đó có thể có chung địa chỉ IP và cổng đích `443`, nhưng dùng các cổng nguồn khác nhau:

```text
192.0.2.10:53124 -> 203.0.113.20:443  TCP
192.0.2.10:53125 -> 203.0.113.20:443  TCP
192.0.2.10:53126 -> 203.0.113.20:443  TCP
```

Nhờ vậy, hệ điều hành có thể ghép dữ liệu trả về với đúng socket và kết nối đã khởi tạo. Phạm vi cổng tạm thời thực tế do hệ điều hành và cấu hình quyết định; không phải hệ điều hành nào cũng luôn dùng đúng `49152–65535`. Vì vậy, dải IANA là quy ước tham chiếu, còn khi phân tích máy thật cần xem cấu hình đang hoạt động.

## 3. Một số cổng phổ biến cần nhận biết

Bảng sau liệt kê các cổng thường gặp khi học và vận hành mạng. Đây là các giá trị mặc định hoặc thông dụng; ứng dụng có thể được cấu hình dùng cổng khác. Cột giao thức đặc biệt quan trọng vì cùng một số cổng có thể có hành vi khác nhau giữa TCP và UDP.

| Cổng | Giao thức vận chuyển | Dịch vụ / mục đích thường gặp |
|---:|---|---|
| `20`, `21` | TCP | FTP: cổng dữ liệu và điều khiển trong cách triển khai truyền thống. |
| `22` | TCP | SSH: truy cập dòng lệnh và truyền tệp an toàn qua SSH. |
| `23` | TCP | Telnet: truy cập dòng lệnh từ xa; không mã hóa, nên không phù hợp cho quản trị qua mạng không tin cậy. |
| `25` | TCP | SMTP: chuyển thư giữa các máy chủ thư. |
| `53` | UDP và TCP | DNS: phân giải tên miền; DNS dùng UDP phổ biến cho truy vấn thông thường và cũng cần hỗ trợ TCP cho các trường hợp như phản hồi bị cắt ngắn hoặc truyền vùng. |
| `67`, `68` | UDP | DHCP: trao đổi giữa máy chủ DHCP và máy khách để cấp cấu hình mạng. |
| `69` | UDP | TFTP: truyền tệp đơn giản, thường gặp trong một số môi trường khởi động hoặc thiết bị mạng. |
| `80` | TCP | HTTP: lưu lượng web không mã hóa theo cách triển khai truyền thống. |
| `110` | TCP | POP3: truy xuất thư điện tử. |
| `123` | UDP | NTP: đồng bộ thời gian. |
| `143` | TCP | IMAP: truy cập và quản lý thư điện tử trên máy chủ. |
| `161`, `162` | UDP | SNMP: truy vấn/quản lý thiết bị và nhận thông báo (trap/inform). |
| `389` | TCP (thông dụng) | LDAP: truy vấn và quản lý thư mục. |
| `443` | TCP và UDP | TCP thường dùng cho HTTPS; UDP thường dùng cho QUIC, nền tảng của HTTP/3. |
| `445` | TCP | SMB: chia sẻ tệp và máy in trong nhiều mạng Windows. |
| `465` | TCP | SMTP submission với TLS ngầm định trong cấu hình phổ biến. |
| `587` | TCP | SMTP message submission, thường bắt đầu bằng kết nối thường rồi nâng cấp TLS bằng STARTTLS. |
| `993`, `995` | TCP | IMAP qua TLS và POP3 qua TLS. |
| `3306` | TCP | MySQL. |
| `3389` | TCP và UDP | Remote Desktop Protocol (RDP), tùy tính năng và cấu hình. |
| `5432` | TCP | PostgreSQL. |

Một vài điểm dễ nhầm:

- DNS không chỉ dùng UDP. Nếu chỉ cho phép UDP `53` mà chặn TCP `53`, một số thao tác DNS vẫn có thể thất bại.
- HTTPS thường gắn với TCP `443`, nhưng HTTP/3 chạy qua QUIC trên UDP `443`. Kiểm tra một giao thức không chứng minh giao thức kia hoạt động.
- Cổng `25`, `465` và `587` đều liên quan đến SMTP nhưng phục vụ các kiểu trao đổi thư khác nhau. Không nên coi chúng là các cổng thay thế hoàn toàn cho nhau.
- Cổng mặc định chỉ là manh mối. Muốn biết chính xác dịch vụ nào đang chạy, cần kiểm tra tiến trình, cấu hình hoặc nội dung lưu lượng.

## 4. Socket, cổng lắng nghe và một kết nối

Socket là điểm cuối giao tiếp mà ứng dụng dùng để gửi hoặc nhận dữ liệu qua mạng. Khi một máy chủ khởi động dịch vụ, ứng dụng thường tạo socket và bind vào địa chỉ IP cùng cổng, sau đó đưa socket TCP vào trạng thái lắng nghe hoặc chuẩn bị nhận datagram UDP.

Với TCP, một kết nối được phân biệt bằng tổ hợp giao thức và bốn giá trị:

```text
địa chỉ IP nguồn, cổng nguồn,
địa chỉ IP đích, cổng đích
```

Ví dụ:

```text
TCP 192.0.2.10:53124 -> 203.0.113.20:443
TCP 192.0.2.11:53124 -> 203.0.113.20:443
TCP 192.0.2.10:53125 -> 203.0.113.20:443
```

Ba kết nối trên khác nhau dù cùng đi đến máy chủ `203.0.113.20` và cổng `443`. Vì vậy, một máy chủ có thể phục vụ nhiều máy khách đồng thời trên cùng cổng lắng nghe. Socket lắng nghe nhận yêu cầu kết nối mới; hệ điều hành tạo hoặc quản lý socket kết nối tương ứng cho từng phiên.

UDP không thiết lập kết nối theo handshake TCP. Ứng dụng gửi và nhận từng datagram qua socket UDP. Một socket UDP có thể nhận datagram từ nhiều địa chỉ gửi khác nhau, tùy cách bind và cấu hình socket. Dù UDP không có trạng thái kết nối như TCP, cổng đích vẫn giúp hệ điều hành chuyển datagram đến socket phù hợp.

### Phân biệt cổng lắng nghe với cổng tạm thời

Giả sử máy tính mở trình duyệt để truy cập một trang web:

1. Trình duyệt yêu cầu hệ điều hành tạo socket TCP và kết nối đến địa chỉ máy chủ tại cổng `443`.
2. Hệ điều hành chọn một cổng nguồn tạm thời, ví dụ `53124`.
3. Máy chủ nhận yêu cầu tại socket đang lắng nghe trên TCP `443`.
4. Khi phản hồi quay về `192.0.2.10:53124`, hệ điều hành chuyển dữ liệu đến socket của trình duyệt.

Trong tình huống này, `443` là cổng dịch vụ phía máy chủ; `53124` là cổng nguồn phía máy khách. Vai trò của chúng được xác định theo từng chiều giao tiếp, không phải do số cổng tự mang thuộc tính “máy chủ” hay “máy khách”.

## 5. Cổng và NAT, tường lửa

NAT (Network Address Translation) có thể thay đổi địa chỉ IP và đôi khi cả số cổng khi lưu lượng đi qua router. Ví dụ, nhiều thiết bị trong mạng riêng cùng truy cập Internet; router dùng các ánh xạ địa chỉ/cổng để phân biệt luồng và chuyển gói trả về đúng thiết bị. Vì vậy, cổng nguồn nhìn thấy trên Internet có thể khác cổng nguồn trên máy khách.

Chuyển tiếp cổng (port forwarding) là cấu hình trên router hoặc tường lửa để chuyển lưu lượng đến một cổng bên ngoài tới một địa chỉ IP và cổng bên trong. Chẳng hạn, lưu lượng TCP đến cổng công khai `443` có thể được chuyển tới máy chủ web nội bộ `10.0.0.20:8443`.

Tường lửa thường xét giao thức, địa chỉ nguồn/đích và cổng nguồn/đích để quyết định cho phép hay chặn lưu lượng. Một quy tắc cho phép TCP `443` không tự động cho phép UDP `443`. Khi kiểm tra sự cố, hãy xác định chiều kết nối và quy tắc áp dụng cho từng giao thức.

Số cổng không phải cơ chế xác thực hay mã hóa. Một dịch vụ chạy trên cổng ít phổ biến vẫn có thể bị phát hiện; đổi cổng mặc định có thể giảm một số lưu lượng quét tự động đơn giản nhưng không thay thế cập nhật bảo mật, xác thực mạnh, mã hóa và giới hạn truy cập.

## 6. Thực hành kiểm tra cổng

Khi một ứng dụng không kết nối được, hãy kiểm tra theo thứ tự: dịch vụ có đang chạy không, dịch vụ có lắng nghe đúng địa chỉ/cổng không, máy khách có thể tiếp cận cổng qua mạng không, và lưu lượng có đúng giao thức không.

### 6.1. Xem cổng đang lắng nghe trên Linux

```bash
# Liệt kê socket TCP/UDP đang lắng nghe và tiến trình (có thể cần quyền sudo)
sudo ss -lntup

# Lọc các socket TCP đang lắng nghe trên cổng 443
sudo ss -lntp 'sport = :443'

# Xem các socket UDP đang lắng nghe
sudo ss -lnup
```

Các tùy chọn thường dùng của `ss`:

- `-l`: chỉ hiển thị socket đang lắng nghe.
- `-n`: hiển thị số cổng và địa chỉ dạng số, không tra cứu tên dịch vụ.
- `-t`: lọc TCP.
- `-u`: lọc UDP.
- `-p`: hiển thị tiến trình sở hữu socket nếu có đủ quyền.

Trên hệ thống có `lsof`, có thể xem tiến trình đang giữ cổng TCP `443`:

```bash
sudo lsof -nP -iTCP:443 -sTCP:LISTEN
```

### 6.2. Kiểm tra từ máy Windows

```powershell
# Liệt kê các endpoint TCP đang ở trạng thái lắng nghe
Get-NetTCPConnection -State Listen

# Liệt kê các endpoint UDP
Get-NetUDPEndpoint

# Kiểm tra khả năng thiết lập kết nối TCP đến máy chủ và cổng cụ thể
Test-NetConnection example.com -Port 443
```

`Test-NetConnection -Port` kiểm tra kết nối TCP. Kết quả thành công không chứng minh HTTP/HTTPS hoạt động đúng ở tầng ứng dụng, và lệnh này không kiểm tra khả năng gửi/nhận UDP.

### 6.3. Kiểm tra dịch vụ và quan sát gói tin

Với DNS, có thể gửi truy vấn bằng `dig`:

```bash
dig @1.1.1.1 example.com A
```

Lệnh trên thường gửi truy vấn DNS qua UDP. Để yêu cầu `dig` dùng TCP:

```bash
dig +tcp @1.1.1.1 example.com A
```

Để kiểm tra khả năng mở kết nối TCP đến cổng HTTPS:

```bash
nc -vz example.com 443
```

`nc -vz` kiểm tra việc thiết lập kết nối TCP đến cổng đích; nó không xác nhận chứng chỉ TLS, nội dung HTTP hay khả năng hoạt động của UDP.

Có thể dùng `tcpdump` để quan sát lưu lượng đến hoặc đi qua cổng `443`:

```bash
sudo tcpdump -ni any 'tcp port 443 or udp port 443'
```

Trong Wireshark, có thể lọc:

```text
tcp.port == 443
udp.port == 443
dns
```

Khi phân tích gói tin, hãy đọc cả địa chỉ IP, cổng nguồn, cổng đích và giao thức. Ví dụ, nếu thấy nhiều gói từ cổng nguồn cao của máy khách đến TCP `443`, đó có thể là các kết nối HTTPS. Nếu thấy UDP `443`, lưu lượng có thể là QUIC/HTTP/3; cần xem thêm chi tiết gói tin để xác nhận.

## 7. Quy trình chẩn đoán một cổng không truy cập được

Giả sử máy khách không mở được ứng dụng web trên `app.example.com:443`:

1. **Xác định đúng đích:** kiểm tra tên miền phân giải thành địa chỉ IP nào; bảo đảm đang kiểm tra đúng máy chủ và môi trường.
2. **Xác định giao thức:** ứng dụng đang dùng TCP `443`, UDP `443` hay cả hai? Không suy ra UDP hoạt động chỉ từ kết quả kiểm tra TCP.
3. **Kiểm tra máy chủ:** xác nhận tiến trình đang chạy và có socket lắng nghe trên địa chỉ/cổng mong đợi. Một dịch vụ chỉ bind vào `127.0.0.1` có thể truy cập được từ chính máy chủ nhưng không nhận kết nối từ máy khác.
4. **Kiểm tra đường mạng:** xem quy tắc tường lửa trên máy chủ, tường lửa mạng, NAT và port forwarding. Xác minh cả chiều đi lẫn chiều về.
5. **Quan sát gói tin:** dùng Wireshark hoặc `tcpdump` để xác định SYN có đến máy chủ không, máy chủ có trả SYN-ACK không, hoặc datagram UDP có phản hồi không.
6. **Kiểm tra tầng ứng dụng:** nếu TCP kết nối được, tiếp tục kiểm tra TLS, chứng chỉ, tên máy chủ, HTTP và log ứng dụng. Kết nối TCP thành công mới chỉ xác nhận một phần đường đi.

Một số dấu hiệu thường gặp:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Không có tiến trình lắng nghe trên cổng đích | Dịch vụ chưa chạy, cấu hình sai cổng hoặc chỉ bind vào địa chỉ loopback. |
| Gói SYN rời máy khách nhưng không thấy đến máy chủ | Tuyến mạng, ACL hoặc tường lửa ở giữa có thể đang chặn. |
| Máy chủ nhận SYN nhưng không trả lời | Tường lửa máy chủ, chính sách lọc hoặc vấn đề ở ngăn xếp mạng. |
| Máy chủ trả RST | Không có socket TCP phù hợp đang lắng nghe, hoặc thiết bị trung gian chủ động từ chối. |
| TCP bắt tay thành công nhưng trình duyệt báo lỗi TLS/HTTP | Cần kiểm tra TLS, chứng chỉ, cấu hình máy chủ web và ứng dụng. |
| DNS chỉ lỗi với phản hồi lớn hoặc một số truy vấn | Kiểm tra cả UDP `53` và TCP `53`, kích thước phản hồi và đường đi DNS. |

Với TCP, bắt tay ba bước (SYN, SYN-ACK, ACK) cho biết hai đầu đã thiết lập trạng thái kết nối. Sau đó, ACK, truyền lại, điều khiển luồng và điều khiển tắc nghẽn hỗ trợ việc truyền luồng byte tin cậy. Với UDP, không có bắt tay TCP; việc không thấy phản hồi có thể do ứng dụng không trả lời, cổng không được xử lý, hoặc gói tin bị lọc. Một phép thử TCP đơn lẻ không thể kết luận tình trạng UDP.

## 8. Những điều cần ghi nhớ

- Cổng là số 16 bit trong TCP hoặc UDP, giúp hệ điều hành phân phối dữ liệu đến socket phù hợp.
- Ba dải IANA là `0–1023` (System), `1024–49151` (User/Registered) và `49152–65535` (Dynamic/Private).
- Máy chủ thường lắng nghe trên cổng dịch vụ; máy khách thường dùng cổng nguồn tạm thời do hệ điều hành cấp.
- TCP và UDP có không gian cổng riêng. Luôn ghi rõ giao thức khi mô tả hoặc kiểm tra một cổng.
- Cổng phổ biến là quy ước hữu ích để nhận diện dịch vụ, không phải bằng chứng chắc chắn về ứng dụng đang chạy.
- Socket, NAT, tường lửa và công cụ phân tích gói tin giúp lần theo đường đi từ cổng nguồn đến cổng đích.
- Khi chẩn đoán, kiểm tra đúng địa chỉ, giao thức, cổng lắng nghe, chính sách lọc và phản hồi ở tầng ứng dụng.

Hiểu cổng và socket giúp ta đọc được một phiên giao tiếp TCP/UDP từ địa chỉ nguồn đến địa chỉ đích, nhận diện dịch vụ phổ biến và thu hẹp nguyên nhân khi kết nối mạng gặp sự cố.
