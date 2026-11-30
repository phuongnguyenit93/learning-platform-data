# UDP: datagram, bảo toàn ranh giới và trách nhiệm của ứng dụng

Trong module **Computer Science System Foundations**, mạng máy tính giúp các chương trình trao đổi dữ liệu qua những máy tính độc lập. Ở tầng vận chuyển, TCP và UDP cung cấp hai cách giao tiếp khác nhau. TCP cung cấp luồng byte tin cậy, có thứ tự; UDP gửi các thông điệp độc lập dưới dạng **datagram**. UDP có cấu trúc gọn và giữ ranh giới từng thông điệp, nhưng không tự bảo đảm thông điệp sẽ đến nơi, đến đúng thứ tự hoặc chỉ đến một lần.

Vì vậy, hiểu UDP đòi hỏi nhìn rõ cả hai phía: giao thức cung cấp những gì và ứng dụng phải tự chịu trách nhiệm cho những gì. Bài học tập trung vào datagram, ranh giới thông điệp, header UDP, giới hạn kích thước, cách sử dụng socket và những cơ chế ứng dụng cần bổ sung khi yêu cầu độ tin cậy.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích UDP là giao thức vận chuyển không kết nối và hướng thông điệp.
- Mô tả cấu trúc header UDP và vai trò của cổng nguồn, cổng đích, độ dài và checksum.
- Giải thích cách UDP bảo toàn ranh giới datagram qua giao diện socket.
- Phân biệt bảo toàn ranh giới thông điệp với bảo đảm giao hàng tin cậy.
- Nhận biết các tình huống mất gói, đảo thứ tự, trùng lặp, tràn bộ đệm và phân mảnh IP.
- Xác định trách nhiệm của ứng dụng về xác nhận, truyền lại, thứ tự, kiểm soát tắc nghẽn và bảo mật.
- Viết chương trình gửi và nhận datagram UDP đơn giản.
- Đánh giá khi nào UDP phù hợp và khi nào nên dùng TCP hoặc giao thức cấp cao hơn như QUIC.

## 1. UDP là gì?

**UDP** (*User Datagram Protocol*) là giao thức tầng vận chuyển cung cấp cơ chế gửi các thông điệp độc lập giữa các ứng dụng. UDP hoạt động trên IP và dùng số cổng để đưa datagram đến đúng socket hoặc tiến trình đích trên máy nhận.

UDP được gọi là giao thức **không kết nối** (*connectionless*) vì hai đầu không cần thực hiện một quá trình bắt tay để thiết lập kết nối trước khi gửi dữ liệu. Mỗi datagram được gửi độc lập và mang thông tin cần thiết để IP chuyển nó đến địa chỉ đích. Việc gửi một datagram không đồng nghĩa bên nhận đã nhận được hoặc ứng dụng bên nhận đã xử lý nó.

UDP cung cấp một số chức năng cơ bản:

- Phân biệt các ứng dụng bằng số cổng nguồn và cổng đích.
- Đóng gói dữ liệu ứng dụng thành datagram có header riêng.
- Giữ ranh giới giữa các thông điệp mà ứng dụng gửi.
- Cung cấp checksum để phát hiện lỗi trong header và dữ liệu, theo quy tắc của IPv4 hoặc IPv6.

UDP không tự cung cấp xác nhận giao hàng, truyền lại, sắp xếp lại thông điệp, loại bỏ bản sao, kiểm soát luồng hoặc kiểm soát tắc nghẽn. Đây là khác biệt quan trọng giữa UDP và TCP.

### Không kết nối không có nghĩa là ứng dụng không có phiên

Một ứng dụng vẫn có thể duy trì trạng thái phiên, đăng nhập, trao đổi khóa hoặc theo dõi nhiều thông điệp UDP thuộc cùng một cuộc giao tiếp. Khái niệm *connectionless* chỉ nói rằng bản thân UDP không thiết lập và quản lý kết nối vận chuyển như TCP.

Một số API socket cho phép gọi `connect()` trên socket UDP. Với UDP, thao tác này thường chỉ gắn socket với một địa chỉ và cổng peer mặc định để gửi/nhận thuận tiện hoặc lọc datagram từ peer đó. Nó không thực hiện bắt tay TCP và không tạo bảo đảm giao hàng tin cậy.

## 2. Datagram và ranh giới thông điệp

**Datagram** là một đơn vị thông điệp độc lập được gửi qua UDP. Khi ứng dụng gửi một thông điệp bằng socket kiểu datagram, hệ điều hành tạo một UDP datagram cho thông điệp đó. Ở phía nhận, một lần nhận thông thường lấy một datagram; dữ liệu của datagram không được ghép nối thành một luồng byte liên tục như TCP.

Ví dụ, ứng dụng gửi ba thông điệp:

```text
Lần gửi 1: "HELLO"
Lần gửi 2: "WORLD"
Lần gửi 3: "BYE"
```

Với UDP, phía nhận quan sát các datagram riêng:

```text
Datagram A: HELLO
Datagram B: WORLD
Datagram C: BYE
```

Nếu cả ba datagram đến nơi, ứng dụng nhận có thể đọc từng thông điệp riêng. Nếu datagram thứ hai bị mất, ứng dụng có thể nhận `HELLO` rồi `BYE`; UDP không tự gửi lại `WORLD`. Nếu datagram đến theo thứ tự khác, ứng dụng có thể nhận `WORLD`, `HELLO`, `BYE`. Ranh giới thông điệp vẫn được giữ, nhưng thứ tự gửi không được bảo đảm.

### UDP và TCP khác nhau ở cách biểu diễn dữ liệu

| Đặc điểm | UDP | TCP |
|---|---|---|
| Mô hình dữ liệu | Datagram, hướng thông điệp | Luồng byte liên tục |
| Ranh giới thông điệp | Được bảo toàn ở tầng UDP | Ứng dụng phải tự xác định ranh giới |
| Thiết lập kết nối vận chuyển | Không cần bắt tay | Có quá trình thiết lập kết nối |
| Giao hàng tin cậy | Không tự bảo đảm | Có xác nhận và truyền lại |
| Thứ tự dữ liệu | Không bảo đảm thứ tự datagram | Cung cấp luồng byte theo thứ tự |
| Kiểm soát luồng và tắc nghẽn | Ứng dụng hoặc giao thức cấp cao hơn phải xử lý | Được TCP cung cấp |

Với TCP, nếu ứng dụng gửi `HELLO` rồi `WORLD`, phía nhận có thể đọc `HELLOWORLD` trong một lần đọc hoặc đọc thành nhiều phần như `HE`, `LLOW`, `ORLD`. Ứng dụng phải dùng độ dài, dấu phân cách hoặc framing riêng để xác định thông điệp. UDP giữ ranh giới datagram, nhưng đổi lại ứng dụng phải tự xử lý những yêu cầu về tin cậy nếu cần.

### Điều gì xảy ra khi bộ đệm nhận quá nhỏ?

Một datagram được nhận như một đơn vị. Nếu bộ đệm của ứng dụng nhỏ hơn datagram đến, phần dữ liệu vượt quá có thể bị cắt bỏ; phần còn lại không được lấy tiếp bằng lần gọi `recvfrom()` tiếp theo như cách đọc luồng TCP. Cách API báo việc cắt cụt phụ thuộc nền tảng, chẳng hạn cờ `MSG_TRUNC` hoặc lỗi tương ứng.

Do đó, ứng dụng cần chọn kích thước bộ đệm phù hợp với kích thước thông điệp dự kiến và kiểm tra kết quả nhận. Nếu giao thức ứng dụng cho phép thông điệp lớn, cần có cách phát hiện và xử lý datagram bị cắt cụt.

## 3. Cấu trúc header UDP

Header UDP có kích thước cố định **8 byte**. Nó gồm bốn trường, mỗi trường dài 16 bit:

```text
  0               15 16              31
 +-----------------+-----------------+
 | Source Port     | Destination Port|
 +-----------------+-----------------+
 | Length          | Checksum        |
 +-----------------+-----------------+
 |                 Payload           |
 |              (nếu có)              |
 +-----------------------------------+
```

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Source Port | 16 bit | Cổng của ứng dụng gửi; có thể bằng 0 khi ứng dụng không dùng cổng nguồn |
| Destination Port | 16 bit | Cổng ứng dụng đích mà datagram hướng đến |
| Length | 16 bit | Độ dài toàn bộ UDP datagram, gồm header và dữ liệu; giá trị tối thiểu là 8 byte |
| Checksum | 16 bit | Giá trị kiểm tra lỗi cho header và dữ liệu UDP cùng pseudo-header IP theo quy định giao thức |

### Cổng nguồn và cổng đích

Địa chỉ IP xác định máy hoặc giao diện mạng đích ở tầng IP; số cổng giúp phân phối dữ liệu đến ứng dụng hoặc socket phù hợp trên máy đó. Ví dụ, một máy chủ DNS thường nhận truy vấn UDP trên cổng 53. Cổng nguồn cho phép ứng dụng nhận biết nơi gửi phản hồi, dù chi tiết quản lý socket và NAT có thể làm thay đổi cách nhìn thấy địa chỉ/cổng trên đường đi.

Số cổng UDP nằm trong khoảng 0 đến 65535. Các cổng được phân thành nhóm cổng hệ thống, cổng đăng ký và cổng động/riêng theo quy ước IANA. Một ứng dụng thường yêu cầu hệ điều hành gắn socket với một cổng cục bộ; hệ điều hành có thể cấp cổng tạm thời (*ephemeral port*) nếu ứng dụng không chỉ định.

### Độ dài

Trường `Length` tính cả 8 byte header UDP và phần payload. Vì thế, datagram không có payload vẫn có độ dài 8 byte. Độ dài này cho phép bộ nhận xác định kích thước thông điệp UDP trong gói IP.

### Checksum

Checksum UDP giúp phát hiện một số lỗi trong quá trình truyền. Phép tính bao gồm header UDP, payload và một **pseudo-header** lấy một số thông tin từ header IP, như địa chỉ IP nguồn, địa chỉ IP đích, số giao thức và độ dài UDP. Pseudo-header giúp phát hiện trường hợp dữ liệu được chuyển nhầm giữa các địa chỉ hoặc giao thức.

Với UDP trên IPv4, checksum có thể được bỏ qua; giá trị trường checksum bằng 0 biểu thị không sử dụng checksum. Với UDP trên IPv6, checksum được yêu cầu trong hoạt động thông thường của giao thức. Checksum chỉ hỗ trợ phát hiện lỗi ngẫu nhiên, không phải mã xác thực mật mã và không chứng minh người gửi là đáng tin cậy.

## 4. UDP hoạt động cùng IP như thế nào?

UDP không tự định tuyến datagram qua mạng. UDP tạo header vận chuyển và chuyển datagram xuống IP. IP chịu trách nhiệm chuyển gói qua các mạng đến địa chỉ IP đích. Ở máy nhận, IP chuyển payload của giao thức UDP đến ngăn xếp UDP; UDP dùng cổng đích để phân phối dữ liệu đến socket thích hợp.

```mermaid
flowchart LR
    A[Ứng dụng gửi] --> U1[UDP: thêm header]
    U1 --> I1[IP: thêm địa chỉ IP]
    I1 --> N[Mạng và các router]
    N --> I2[IP tại máy nhận]
    I2 --> U2[UDP: kiểm tra và phân phối theo cổng]
    U2 --> B[Socket / ứng dụng nhận]
```

Một UDP datagram được đặt bên trong một gói IP. Tại máy nhận, IP xử lý gói trước, sau đó UDP kiểm tra thông tin của mình và chuyển dữ liệu đến ứng dụng. Nếu checksum không hợp lệ, datagram thường bị loại bỏ. UDP không gửi thông báo xác nhận về cho bên gửi khi datagram bị loại bỏ.

### Địa chỉ và socket

Một socket UDP thường được xác định bởi giao thức, địa chỉ IP cục bộ và cổng cục bộ; khi cần, còn có thông tin peer đã được gắn. Một máy chủ có thể lắng nghe trên một cổng UDP và nhận datagram từ nhiều địa chỉ nguồn khác nhau. Mỗi datagram mang địa chỉ và cổng nguồn để ứng dụng có thể phản hồi đến peer tương ứng.

Ví dụ, máy chủ có thể nhận một truy vấn từ `192.0.2.10:53000` và gửi phản hồi đến địa chỉ/cổng nguồn đó. Datagram tiếp theo từ cùng máy có thể dùng cổng nguồn khác, và UDP không xem chúng là một kết nối đã được thiết lập.

## 5. UDP không bảo đảm giao hàng, thứ tự hoặc loại bỏ trùng lặp

UDP thường được mô tả là giao thức **best-effort**. Nó cố gắng chuyển datagram qua IP, nhưng không cam kết datagram sẽ đến ứng dụng đích. Một số tình huống có thể làm datagram không đến nơi:

- Router hoặc switch loại bỏ gói khi hàng đợi bị đầy.
- Liên kết không dây bị nhiễu hoặc mất tín hiệu.
- Firewall hoặc NAT chặn datagram theo chính sách.
- Datagram bị hỏng checksum và bị loại bỏ.
- Bộ đệm nhận của máy đích đầy nên hệ điều hành không thể giữ thêm datagram.
- Tiến trình nhận chưa chạy hoặc không có socket phù hợp với cổng đích.

UDP cũng không tự sắp xếp datagram theo thứ tự gửi. Nếu ứng dụng gửi thông điệp có số thứ tự 1, 2, 3, phía nhận có thể nhận 1, 3, 2. Mạng cũng có thể tạo ra bản sao datagram trong một số tình huống; UDP không cung cấp số thứ tự hoặc cơ chế loại bỏ bản sao ở tầng giao thức.

Vì vậy, ứng dụng không được suy luận rằng “đã gọi `sendto()` thành công” đồng nghĩa “máy nhận đã xử lý thông điệp”. Kết quả gửi thành công thường chỉ cho biết hệ điều hành đã chấp nhận dữ liệu để gửi.

## 6. Giới hạn kích thước, MTU và phân mảnh IP

Trường độ dài UDP có 16 bit, nhưng kích thước datagram thực tế còn bị giới hạn bởi IP và **MTU** (*Maximum Transmission Unit*) của đường truyền. Một datagram quá lớn có thể khiến gói IP bị phân mảnh hoặc bị loại bỏ nếu không thể phân mảnh theo cấu hình mạng.

Ví dụ, với MTU IP 1500 byte trên Ethernet thông thường:

- IPv4 không có tùy chọn: phần payload UDP tối đa để tránh phân mảnh là khoảng `1500 - 20 - 8 = 1472` byte.
- IPv6 không có extension header: phần payload UDP tối đa để vừa trong MTU là khoảng `1500 - 40 - 8 = 1452` byte.

Đây là ví dụ minh họa cho MTU 1500; MTU thực tế có thể nhỏ hơn do VPN, tunnel, PPPoE hoặc công nghệ mạng khác. Phần header IP và UDP đều chiếm dung lượng trong gói.

### Hệ quả của phân mảnh

IP có thể chia một gói lớn thành nhiều mảnh để truyền qua liên kết có giới hạn MTU. Máy nhận phải có đủ các mảnh để tái lắp thành gói IP ban đầu rồi mới chuyển payload UDP lên tầng vận chuyển. Nếu thiếu một mảnh, toàn bộ gói IP không thể được tái lắp và datagram UDP tương ứng bị mất.

Trong IPv4, router có thể phân mảnh gói nếu các cờ và chính sách cho phép. Trong IPv6, router trên đường đi không phân mảnh gói; việc phân mảnh, nếu cần, do nút nguồn thực hiện. Vì phân mảnh làm tăng chi phí và khiến một mảnh mất có thể làm mất cả datagram, ứng dụng Internet thường nên tránh gửi datagram lớn hơn kích thước an toàn theo path MTU.

Khi thiết kế giao thức ứng dụng, hãy:

- Giữ datagram nhỏ vừa với MTU đường đi dự kiến.
- Cân nhắc Path MTU Discovery hoặc cơ chế tương ứng của nền tảng.
- Có cách phát hiện lỗi khi thông điệp bị cắt cụt hoặc quá lớn.
- Nếu phải chia thông điệp thành nhiều datagram, bổ sung số thứ tự, mã định danh thông điệp và cơ chế tái lắp ở tầng ứng dụng.

Không nên mặc định rằng một datagram UDP có thể mang tùy ý một tệp lớn chỉ vì trường `Length` có 16 bit.

## 7. Trách nhiệm của ứng dụng khi dùng UDP

UDP cung cấp datagram và phân phối theo cổng. Ứng dụng cần tự xác định những bảo đảm bổ sung nào cần thiết cho bài toán.

### Xác nhận và truyền lại

Nếu thông điệp bắt buộc phải đến nơi, ứng dụng có thể dùng thông điệp xác nhận (*acknowledgment*, ACK). Bên gửi khởi động bộ đếm thời gian; nếu không nhận ACK trước deadline, ứng dụng có thể gửi lại. Cần thiết kế timeout dựa trên độ trễ mạng thực tế và có thể điều chỉnh theo quan sát, thay vì dùng một giá trị cố định không phù hợp.

Truyền lại tạo ra khả năng bên nhận thấy cùng một yêu cầu nhiều lần: phản hồi ACK có thể bị mất dù thao tác ban đầu đã được xử lý. Do đó, giao thức ứng dụng thường cần mã định danh yêu cầu và cơ chế loại bỏ hoặc xử lý an toàn bản sao (*duplicate suppression*). Với thao tác có tác dụng phụ, cần thiết kế idempotency hoặc lưu trạng thái xử lý để tránh thực hiện lặp.

### Số thứ tự và tái sắp xếp

Nếu ứng dụng cần xử lý theo thứ tự, mỗi thông điệp có thể mang số thứ tự hoặc số phiên bản. Bên nhận có thể:

- Xử lý ngay nếu thông điệp độc lập và thứ tự không quan trọng.
- Giữ tạm thông điệp đến sớm hơn thứ tự dự kiến.
- Yêu cầu gửi lại thông điệp bị thiếu.
- Loại bỏ thông điệp quá cũ hoặc đã xử lý.

Việc chờ đủ thứ tự có thể làm tăng độ trễ. Với âm thanh, video hoặc trò chơi thời gian thực, ứng dụng có thể chọn bỏ qua dữ liệu đã quá hạn thay vì chờ truyền lại.

### Kiểm soát luồng và tắc nghẽn

UDP không có cơ chế kiểm soát luồng và kiểm soát tắc nghẽn tích hợp như TCP. Ứng dụng gửi quá nhanh có thể làm đầy hàng đợi ở máy nhận hoặc router, gây mất gói và ảnh hưởng đến các luồng lưu lượng khác.

Ứng dụng chạy trên Internet cần có chính sách giới hạn tốc độ, phản ứng khi mất gói hoặc tăng độ trễ, và điều chỉnh tốc độ gửi theo tình trạng mạng. Không nên hiểu UDP là cách bỏ qua kiểm soát tắc nghẽn. Nếu giao thức ứng dụng cần gửi liên tục, phải thiết kế thuật toán kiểm soát tắc nghẽn phù hợp hoặc sử dụng một giao thức cấp cao đã cung cấp chức năng này.

### Bảo mật và xác thực

UDP không mã hóa dữ liệu và không xác thực danh tính peer. Địa chỉ IP nguồn có thể bị giả mạo trong một số môi trường. Checksum UDP chỉ phát hiện lỗi truyền ngẫu nhiên, không chống giả mạo hoặc sửa đổi có chủ ý.

Ứng dụng nhạy cảm cần dùng cơ chế xác thực và mã hóa phù hợp, chẳng hạn DTLS hoặc một giao thức cấp cao an toàn. Máy chủ UDP cũng cần giới hạn tốc độ, kiểm tra kích thước thông điệp và tránh phản hồi lớn cho yêu cầu nhỏ chưa được xác thực, nhằm giảm nguy cơ bị lợi dụng trong tấn công khuếch đại (*amplification attack*).

## 8. Ví dụ gửi và nhận UDP bằng Python

Socket kiểu `SOCK_DGRAM` cung cấp giao diện datagram. Máy chủ gắn socket vào một cổng rồi nhận từng thông điệp bằng `recvfrom()`. Hàm này trả về dữ liệu và địa chỉ peer gửi datagram.

Ví dụ máy chủ:

```python
import socket

HOST = "0.0.0.0"
PORT = 9999
BUFFER_SIZE = 2048

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    server.bind((HOST, PORT))
    print(f"UDP server listening on {HOST}:{PORT}")

    while True:
        data, peer = server.recvfrom(BUFFER_SIZE)
        print(f"Received {len(data)} bytes from {peer}: {data!r}")
        server.sendto(b"ACK", peer)
```

Ví dụ máy khách:

```python
import socket

SERVER = ("127.0.0.1", 9999)

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
    client.settimeout(2.0)
    client.sendto(b"Hello over UDP", SERVER)

    try:
        reply, peer = client.recvfrom(2048)
        print(f"Reply from {peer}: {reply!r}")
    except socket.timeout:
        print("No reply before timeout")
```

Mỗi lần `sendto()` gửi một datagram. Phía máy chủ nhận từng datagram bằng một lần `recvfrom()` và có thể phản hồi đến địa chỉ nguồn. Timeout trong ví dụ chỉ giúp máy khách ngừng chờ vô hạn; nó chưa tạo cơ chế truyền lại hoặc bảo đảm yêu cầu chỉ được xử lý một lần. Nếu máy khách gửi lại khi timeout, máy chủ có thể đã xử lý yêu cầu trước đó nhưng ACK bị mất.

Kích thước `BUFFER_SIZE` cần phù hợp với giao thức ứng dụng. Nếu datagram lớn hơn bộ đệm nhận, dữ liệu có thể bị cắt cụt tùy API và nền tảng; ví dụ trên chỉ minh họa cho các thông điệp nhỏ.

## 9. Những ứng dụng thường dùng UDP

UDP phù hợp với nhiều ứng dụng cần trao đổi thông điệp ngắn, độ trễ thấp hoặc có cơ chế riêng ở tầng ứng dụng:

| Ứng dụng/giao thức | Vì sao dùng UDP | Trách nhiệm bổ sung có thể có |
|---|---|---|
| DNS | Truy vấn và phản hồi thường nhỏ, trao đổi theo từng thông điệp | Timeout, thử lại, kiểm tra phản hồi; một số trường hợp chuyển sang TCP |
| DHCP | Trao đổi thông điệp cấu hình khi máy chưa có địa chỉ IP hoàn chỉnh | Quy trình trạng thái, retry và timeout ở cấp giao thức |
| VoIP và truyền thông thời gian thực | Dữ liệu đến muộn có thể ít giá trị hơn dữ liệu mới | Jitter buffer, số thứ tự, xử lý mất gói, mã hóa và kiểm soát tốc độ |
| Trò chơi trực tuyến | Cập nhật trạng thái thường xuyên, có thể ưu tiên trạng thái mới nhất | Số thứ tự, lọc bản cũ, dự đoán và đồng bộ trạng thái |
| NTP | Trao đổi thông điệp thời gian nhỏ | Tính toán độ lệch, độ trễ và chọn nguồn thời gian |
| QUIC | Dùng UDP làm lớp vận chuyển datagram bên dưới | QUIC tự cung cấp cơ chế tin cậy, kiểm soát tắc nghẽn, mã hóa và stream ở tầng cao hơn |

QUIC là ví dụ quan trọng: ứng dụng sử dụng UDP ở bên dưới nhưng vẫn có thể có luồng dữ liệu tin cậy và kiểm soát tắc nghẽn do QUIC thực hiện. Không nên kết luận rằng một ứng dụng dùng UDP thì toàn bộ giao tiếp của nó nhất thiết không tin cậy.

## 10. Khi nào nên chọn UDP?

UDP thường phù hợp khi:

- Ứng dụng cần bảo toàn ranh giới từng thông điệp.
- Mỗi thông điệp độc lập và có thể xử lý riêng.
- Ứng dụng có thể chấp nhận mất hoặc đảo thứ tự một số thông điệp.
- Ứng dụng cần tự kiểm soát cách xác nhận, truyền lại hoặc bỏ qua dữ liệu quá hạn.
- Giao thức cấp cao hơn sẽ bổ sung các chức năng tin cậy cần thiết.

TCP thường phù hợp hơn khi ứng dụng cần luồng byte tin cậy, có thứ tự và không muốn tự xây dựng cơ chế truyền lại, sắp xếp lại, kiểm soát luồng. Nếu cần cả đặc tính thông điệp và tin cậy, hãy cân nhắc giao thức cấp cao phù hợp thay vì tự thêm các cơ chế rời rạc mà không phân tích đầy đủ.

UDP không mặc nhiên nhanh hơn TCP trong mọi tình huống. UDP có header vận chuyển nhỏ và không phải duy trì trạng thái kết nối TCP, nhưng hiệu năng đầu-cuối còn phụ thuộc kích thước thông điệp, mất gói, xử lý ứng dụng, tắc nghẽn và chất lượng đường truyền. Nếu ứng dụng phải tự truyền lại, sắp xếp và kiểm soát tắc nghẽn, phần chi phí đó cũng cần được tính đến.

## 11. Quy trình thiết kế giao thức ứng dụng trên UDP

Trước khi dùng UDP cho một tính năng, hãy trả lời các câu hỏi sau:

1. **Ranh giới thông điệp:** một datagram đại diện cho một yêu cầu, một bản cập nhật hay một phần của thông điệp lớn?
2. **Kích thước:** datagram có vừa với MTU an toàn của đường đi không? Nếu phải chia nhỏ, ứng dụng tái lắp thế nào?
3. **Mất gói:** thông điệp có thể mất mà hệ thống vẫn hoạt động đúng không? Nếu không, ACK và truyền lại được thiết kế ra sao?
4. **Trùng lặp:** nếu yêu cầu được gửi lại, máy chủ làm sao nhận ra yêu cầu đã xử lý?
5. **Thứ tự:** thông điệp có phụ thuộc thứ tự không? Có cần sequence number hoặc cơ chế loại bỏ dữ liệu cũ?
6. **Tắc nghẽn:** ứng dụng điều chỉnh tốc độ gửi thế nào khi mạng bị nghẽn hoặc mất gói tăng?
7. **Timeout:** deadline và retry được tính bằng đồng hồ đơn điệu ra sao?
8. **Bảo mật:** peer được xác thực thế nào, dữ liệu được mã hóa ra sao và máy chủ chống giả mạo/khuếch đại như thế nào?
9. **Khả năng quan sát:** log và metric nào giúp phát hiện mất gói, trùng lặp, trễ, cắt cụt và lỗi xử lý?

Một giao thức UDP tốt phải xác định rõ những gì có thể mất, những gì phải được khôi phục và ai chịu trách nhiệm cho từng bảo đảm. Đó là cơ sở để cân bằng độ trễ, độ tin cậy, băng thông và độ phức tạp.

## Ghi nhớ

UDP gửi các thông điệp độc lập dưới dạng datagram và bảo toàn ranh giới thông điệp ở tầng vận chuyển. Header UDP chỉ có 8 byte, chứa cổng nguồn, cổng đích, độ dài và checksum. UDP không tự bảo đảm giao hàng, thứ tự, loại bỏ trùng lặp, kiểm soát luồng hay kiểm soát tắc nghẽn. Kích thước datagram còn bị giới hạn bởi MTU và phân mảnh IP. Ứng dụng phải quyết định có cần ACK, truyền lại, số thứ tự, loại bỏ bản sao, điều chỉnh tốc độ, xác thực và mã hóa hay không. Chọn UDP khi mô hình datagram phù hợp với yêu cầu ứng dụng và các trách nhiệm bổ sung đã được thiết kế rõ ràng.
