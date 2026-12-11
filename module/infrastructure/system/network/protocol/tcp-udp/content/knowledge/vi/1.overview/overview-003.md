# Mối liên hệ giữa ứng dụng, socket, TCP/UDP và IP

Khi một ứng dụng gửi dữ liệu qua mạng, dữ liệu đi qua nhiều thành phần của hệ điều hành và ngăn xếp mạng. Ứng dụng quyết định **gửi nội dung gì**; socket cung cấp giao diện để ứng dụng yêu cầu hệ điều hành truyền và nhận dữ liệu; TCP hoặc UDP đảm nhiệm giao tiếp giữa các tiến trình; IP đưa gói tin đến địa chỉ mạng đích. Mỗi thành phần giải quyết một phần khác nhau của bài toán.

Hiểu mối liên hệ này giúp ta chọn đúng TCP hay UDP, đọc được địa chỉ và cổng trong log, hiểu vì sao một kết nối không đến được ứng dụng, và biết nên kiểm tra socket, transport hay đường định tuyến IP khi chẩn đoán.

## 1. Nhìn toàn bộ đường đi của dữ liệu

Một ứng dụng thường sử dụng giao thức tầng ứng dụng như HTTP, DNS hoặc SSH. Ứng dụng gọi socket API của hệ điều hành để gửi hoặc nhận dữ liệu. Socket được cấu hình để sử dụng một giao thức tầng vận chuyển, thường là TCP hoặc UDP. TCP/UDP đóng gói dữ liệu cùng thông tin cổng, rồi chuyển xuống IP. IP thêm địa chỉ nguồn và đích để các router chuyển gói tin qua mạng.

```mermaid
flowchart TB
    A[Ứng dụng và giao thức ứng dụng<br/>HTTP, DNS, SSH...] --> B[Socket API của hệ điều hành]
    B --> C{Giao thức vận chuyển}
    C -->|SOCK_STREAM| D[TCP<br/>luồng byte có kết nối]
    C -->|SOCK_DGRAM| E[UDP<br/>datagram]
    D --> F[IP<br/>địa chỉ nguồn/đích và định tuyến]
    E --> F
    F --> G[Tầng liên kết<br/>Ethernet, Wi-Fi...]
    G --> H[Mạng và thiết bị đích]
```

Có thể ghi nhớ trách nhiệm chính của từng phần như sau:

| Thành phần | Câu hỏi nó giải quyết | Thông tin hoặc hành vi tiêu biểu |
| --- | --- | --- |
| Ứng dụng | Dữ liệu có ý nghĩa gì và cần trao đổi theo quy tắc nào? | HTTP request, DNS query, thông điệp của ứng dụng |
| Socket API và socket | Ứng dụng giao tiếp với ngăn xếp mạng của hệ điều hành bằng cách nào? | Tạo socket, bind, connect, send, recv |
| TCP hoặc UDP | Dữ liệu được chuyển giữa các tiến trình theo cách nào? | Cổng, kết nối TCP, luồng byte hoặc datagram |
| IP | Gói tin cần đến địa chỉ mạng nào? | Địa chỉ IP nguồn/đích, định tuyến, chuyển tiếp gói tin |
| Tầng liên kết | Gói IP được chuyển qua liên kết mạng cục bộ ra sao? | Ethernet frame, Wi-Fi frame, địa chỉ MAC trên từng chặng liên kết |

Đây là mô hình khái niệm. Socket là giao diện lập trình do hệ điều hành cung cấp, không phải một lớp header nằm trong gói tin. Khi dữ liệu rời máy, các header của TCP hoặc UDP và IP mới được thêm vào; bản thân lời gọi `send()` hay đối tượng socket không được truyền nguyên vẹn qua mạng.

## 2. IP xác định máy đích, TCP/UDP xác định điểm nhận trên máy

IP cung cấp địa chỉ logic cho giao diện mạng và cơ chế định tuyến gói tin giữa các mạng. Một gói IP có địa chỉ IP nguồn và địa chỉ IP đích. Router chủ yếu dựa vào địa chỉ đích để quyết định chuyển gói tin qua chặng tiếp theo.

IP không tự xác định ứng dụng nào trên máy đích cần nhận dữ liệu. Vai trò đó thuộc về TCP hoặc UDP. Header TCP và UDP chứa **cổng nguồn** và **cổng đích**. Hệ điều hành dùng thông tin giao thức cùng địa chỉ và cổng để phân phối dữ liệu đến socket phù hợp.

Ví dụ, khi trình duyệt kết nối đến máy chủ `203.0.113.20` ở cổng TCP `443`, thông tin endpoint có dạng:

```text
Giao thức: TCP
Nguồn:     192.0.2.15:53124
Đích:      203.0.113.20:443
```

Trong ví dụ này:

- `192.0.2.15` và `203.0.113.20` là địa chỉ IP ở hai đầu giao tiếp.
- `53124` là cổng tạm thời do hệ điều hành phía máy khách chọn; ứng dụng thường không cần tự chọn cổng nguồn.
- `443` là cổng đích mà dịch vụ HTTPS truyền thống thường lắng nghe bằng TCP.
- TCP là giao thức vận chuyển. UDP cũng có không gian cổng riêng; TCP cổng `53` và UDP cổng `53` là hai endpoint khác nhau.

Một kết nối TCP đang hoạt động thường được phân biệt bằng bộ bốn **IP nguồn, cổng nguồn, IP đích, cổng đích**, cùng với giao thức TCP. Vì vậy, một máy chủ có thể phục vụ nhiều máy khách cùng kết nối đến một cổng dịch vụ. Mỗi kết nối có bộ bốn riêng. Socket lắng nghe của máy chủ vẫn tiếp tục nhận yêu cầu kết nối mới trong khi các socket kết nối đã được tạo để trao đổi dữ liệu với từng máy khách.

Địa chỉ và cổng có phạm vi khác nhau. `127.0.0.1` là địa chỉ loopback IPv4, dùng để giao tiếp với chính máy đó. `0.0.0.0` thường được dùng khi bind socket IPv4 để lắng nghe trên mọi giao diện IPv4 cục bộ. Cổng `0` khi bind thường yêu cầu hệ điều hành tự chọn một cổng khả dụng. Bind vào loopback thường chỉ cho phép máy cục bộ truy cập; bind vào mọi giao diện có thể cho phép máy khác kết nối nếu định tuyến và tường lửa cho phép.

## 3. Socket là điểm giao tiếp giữa ứng dụng và hệ điều hành

Socket là một đối tượng do hệ điều hành quản lý, đại diện cho một điểm giao tiếp mạng. Ứng dụng thao tác với socket thông qua API. Trên hệ thống kiểu Unix, socket thường được tham chiếu bằng một file descriptor; trên Windows, ứng dụng sử dụng một socket handle. Cách gọi API cụ thể khác nhau theo ngôn ngữ và hệ điều hành, nhưng các ý tưởng chính tương tự nhau.

Khi tạo socket, ứng dụng thường chỉ định:

- **Address family**: họ địa chỉ, chẳng hạn `AF_INET` cho IPv4 hoặc `AF_INET6` cho IPv6.
- **Socket type**: kiểu giao tiếp, thường là `SOCK_STREAM` cho TCP hoặc `SOCK_DGRAM` cho UDP.
- **Protocol**: giao thức cụ thể; trong cách dùng thông thường, hệ điều hành có thể suy ra TCP hoặc UDP từ socket type và address family.

Các lời gọi thường gặp có ý nghĩa như sau:

| Lời gọi | Vai trò |
| --- | --- |
| `socket()` | Tạo socket với họ địa chỉ và kiểu giao tiếp đã chọn. |
| `bind()` | Gắn socket với địa chỉ IP và cổng cục bộ. Máy chủ thường bind vào cổng dịch vụ cần cung cấp. |
| `listen()` | Đưa socket TCP phía máy chủ vào trạng thái chờ kết nối đến. |
| `accept()` | Nhận một kết nối TCP mới và trả về socket riêng để trao đổi dữ liệu với máy khách đó. |
| `connect()` | Với TCP, khởi tạo kết nối đến endpoint từ xa. Với UDP, lời gọi này chỉ thiết lập peer mặc định ở mức socket, không thực hiện bắt tay TCP. |
| `send()` / `sendall()` | Gửi dữ liệu qua socket; chi tiết phụ thuộc loại socket và API. |
| `recv()` | Đọc dữ liệu từ socket TCP dưới dạng một phần của luồng byte. |
| `sendto()` / `recvfrom()` | Gửi datagram đến một địa chỉ cụ thể và nhận datagram kèm địa chỉ bên gửi, thường dùng với UDP. |

### Vòng đời socket TCP

Máy chủ TCP thường tạo socket, bind vào cổng, gọi `listen()` rồi lặp lại `accept()` để nhận kết nối. Mỗi lần `accept()` thành công, hệ điều hành trả về một socket kết nối mới. Socket lắng nghe vẫn tồn tại để nhận các kết nối tiếp theo.

Máy khách TCP tạo socket rồi gọi `connect()` đến địa chỉ IP và cổng của máy chủ. Sau khi kết nối được thiết lập, hai phía gửi và nhận dữ liệu qua socket kết nối đó. Việc đóng socket kết thúc việc sử dụng endpoint ở phía ứng dụng; TCP thực hiện các bước đóng kết nối theo trạng thái giao thức.

### Vòng đời socket UDP

Máy chủ UDP thường tạo socket rồi bind vào cổng cần nhận datagram. Nó dùng `recvfrom()` để nhận dữ liệu và biết địa chỉ bên gửi, sau đó có thể trả lời bằng `sendto()`. UDP không có các bước `listen()` và `accept()` như TCP vì bản thân UDP không thiết lập kết nối vận chuyển.

Ứng dụng UDP có thể gọi `connect()` để đặt một peer mặc định, nhờ đó có thể dùng `send()` và `recv()` trên socket. Đây là thiết lập ở API và hệ điều hành để tiện gửi/nhận với peer đó; nó không tạo handshake, không đảm bảo datagram được giao và không biến UDP thành TCP.

## 4. Dữ liệu được đóng gói như thế nào?

Khi gửi dữ liệu, mỗi tầng bổ sung thông tin điều khiển của mình. Quá trình này gọi là **đóng gói** (encapsulation). Ở phía nhận, các header được xử lý theo chiều ngược lại để chuyển dữ liệu lên tầng phù hợp.

```text
Dữ liệu ứng dụng
       |
       v
+----------------------+-------------------------+
| Header TCP           | Byte dữ liệu ứng dụng    |  TCP segment
| cổng, sequence, ACK  |                         |
+----------------------+-------------------------+
       |
       v
+----------------------+-------------------------+
| Header IP            | TCP segment              |  IP packet
| IP nguồn/đích        |                          |
+----------------------+-------------------------+
       |
       v
+----------------------+-------------------------+----------+
| Header liên kết      | IP packet                | Trailer  |  Frame
| địa chỉ MAC...       |                          |          |
+----------------------+-------------------------+----------+
```

Với UDP, header UDP chứa cổng nguồn, cổng đích, độ dài và checksum; phần dữ liệu UDP là một datagram của ứng dụng. IP tiếp tục đóng gói datagram UDP như cách IP đóng gói segment TCP.

Khi gói tin đến máy đích, hệ điều hành xử lý frame, kiểm tra header IP, nhận biết giao thức vận chuyển là TCP hay UDP, rồi dùng thông tin cổng và trạng thái socket để phân phối dữ liệu. Ứng dụng đọc dữ liệu bằng socket API.

Điểm quan trọng là ranh giới dữ liệu ở tầng ứng dụng không phải lúc nào cũng trùng với ranh giới gói tin:

- TCP cung cấp **luồng byte** liên tục. Một lần `send()` có thể được chia thành nhiều segment; nhiều lần gửi cũng có thể được gom lại. Một lần `recv()` có thể trả về ít byte hơn số byte ứng dụng mong muốn. Nếu ứng dụng cần phân biệt thông điệp, nó phải tự định nghĩa quy tắc phân khung (framing), chẳng hạn độ dài cố định, dấu phân cách hoặc trường độ dài ở đầu thông điệp.
- UDP cung cấp **datagram**. Mỗi lần gửi tạo một datagram riêng và phía nhận đọc theo từng datagram. Nếu bộ đệm nhận nhỏ hơn datagram, phần dư có thể bị cắt bỏ tùy API; ứng dụng cần cấp bộ đệm phù hợp và xử lý datagram quá lớn.

## 5. TCP và UDP mang lại những đặc tính khác nhau

Socket type thường cho ứng dụng lựa chọn giữa hai cách giao tiếp phổ biến:

| Đặc tính | TCP (`SOCK_STREAM`) | UDP (`SOCK_DGRAM`) |
| --- | --- | --- |
| Mô hình | Có kết nối logic giữa hai endpoint | Không cần thiết lập kết nối vận chuyển |
| Đơn vị dữ liệu | Luồng byte, không giữ ranh giới từng lần gửi | Datagram, giữ ranh giới từng lần gửi |
| Thứ tự | Cung cấp byte theo đúng thứ tự | Không đảm bảo thứ tự datagram |
| Độ tin cậy | ACK và truyền lại giúp giao luồng byte tin cậy | Không tự đảm bảo giao nhận hoặc truyền lại |
| Điều khiển | Có flow control và congestion control | Không có các cơ chế tương đương trong UDP cơ bản |
| Chi phí | Có trạng thái kết nối và chi phí điều khiển cao hơn | Header gọn và ít trạng thái vận chuyển hơn |
| Ví dụ thường gặp | HTTPS truyền thống, SSH, truyền file | DNS phổ biến, thoại/video thời gian thực, truy vấn ngắn |

TCP thường bắt đầu bằng **three-way handshake**: máy khách gửi `SYN`, máy chủ trả `SYN-ACK`, rồi máy khách gửi `ACK`. Sau đó hai bên trao đổi byte trong luồng TCP. Sequence number và ACK giúp TCP theo dõi dữ liệu đã nhận; nếu dữ liệu bị mất, TCP có thể truyền lại. TCP sắp xếp byte theo thứ tự trước khi giao cho ứng dụng.

TCP còn có hai cơ chế điều khiển cần phân biệt:

- **Flow control** bảo vệ bên nhận khỏi bị gửi nhanh hơn khả năng tiếp nhận và xử lý của nó. TCP sử dụng cửa sổ nhận (receive window) để thông báo lượng dữ liệu bên nhận có thể tiếp tục nhận.
- **Congestion control** điều chỉnh tốc độ gửi để giảm nguy cơ làm quá tải mạng. Cơ chế này dựa trên tín hiệu tắc nghẽn và trạng thái truyền nhận, không đơn giản chỉ dựa vào khả năng của máy nhận.

UDP gửi datagram mà không thực hiện handshake TCP. UDP có checksum để phát hiện lỗi dữ liệu trong các trường hợp được áp dụng, nhưng không tự truyền lại datagram bị mất, không sắp xếp lại datagram và không cung cấp luồng byte tin cậy. Nếu ứng dụng cần các tính năng đó, nó phải tự xây dựng hoặc sử dụng một giao thức cao hơn.

UDP không đồng nghĩa với việc ứng dụng không có phiên giao tiếp. Ví dụ, QUIC chạy trên UDP nhưng tự triển khai các luồng tin cậy, kiểm soát tắc nghẽn và bảo mật ở tầng cao hơn. HTTP/3 sử dụng QUIC; HTTP/1.1 và HTTP/2 thường được triển khai trên TCP. Điều này cho thấy đặc tính cuối cùng phụ thuộc cả giao thức ứng dụng và transport mà nó sử dụng.

## 6. Theo dấu một yêu cầu HTTPS

Giả sử người dùng mở `https://example.com/` bằng trình duyệt và trình duyệt sử dụng HTTPS trên TCP. Một lượt giao tiếp khái quát diễn ra như sau:

1. Trình duyệt cần địa chỉ IP của `example.com`, nên sử dụng cơ chế phân giải DNS. DNS có thể dùng UDP hoặc TCP tùy tình huống và cách triển khai.
2. Trình duyệt yêu cầu hệ điều hành tạo socket TCP và kết nối đến IP đã phân giải ở cổng đích `443`. Hệ điều hành chọn một cổng nguồn tạm thời nếu ứng dụng không bind cổng cụ thể.
3. TCP thực hiện handshake để thiết lập kết nối logic giữa hai endpoint. IP chuyển các gói tin giữa địa chỉ của máy khách và máy chủ qua các mạng trung gian.
4. Sau khi TCP kết nối thành công, hai phía thực hiện TLS handshake để thương lượng bảo mật. TLS nằm phía trên TCP trong mô hình HTTPS truyền thống.
5. Trình duyệt gửi dữ liệu HTTP qua socket. TCP chuyển dữ liệu dưới dạng luồng byte; IP đảm nhiệm việc chuyển các packet đến máy chủ.
6. Ở máy chủ, hệ điều hành nhận packet, xử lý IP và TCP, rồi phân phối byte đến socket TCP đã được tạo cho kết nối đó. Tiến trình máy chủ đọc byte từ socket và xử lý yêu cầu HTTP.
7. Phản hồi đi theo chiều ngược lại. TCP đảm bảo luồng byte được giao theo thứ tự trong phạm vi kết nối; ứng dụng máy khách đọc và diễn giải phản hồi.

Nếu trình duyệt sử dụng HTTP/3, đường đi khác ở tầng vận chuyển: QUIC chạy trên UDP, và QUIC đảm nhiệm nhiều chức năng mà ứng dụng trước đây thường dựa vào TCP. IP vẫn vận chuyển các packet đến địa chỉ đích.

## 7. Ví dụ sử dụng socket

Đoạn mã Python sau minh họa một máy chủ TCP đơn giản lắng nghe cổng `9000`, nhận một kết nối, đọc dữ liệu và gửi lại dữ liệu đó. Ví dụ chỉ xử lý một thông điệp ngắn để minh họa API; ứng dụng thực tế cần quy định framing và vòng lặp đọc/ghi phù hợp.

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", 9000))
    server.listen()

    connection, peer = server.accept()
    with connection:
        print("Client:", peer)
        data = connection.recv(1024)
        connection.sendall(data)
```

Máy khách kết nối đến socket đang lắng nghe:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.connect(("127.0.0.1", 9000))
    client.sendall(b"hello")
    reply = client.recv(1024)
    print(reply)
```

Trong ví dụ này, máy chủ bind `0.0.0.0:9000`, nghĩa là lắng nghe trên các giao diện IPv4 cục bộ. Máy khách kết nối tới `127.0.0.1:9000`, nên hai tiến trình phải chạy trên cùng máy. Khi chạy trên hai máy khác nhau, máy khách phải dùng địa chỉ IP có thể định tuyến của máy chủ và tường lửa phải cho phép lưu lượng đến cổng đó.

Ví dụ UDP cho thấy ứng dụng gửi một datagram đến địa chỉ đích mà không gọi `listen()` hoặc `accept()`:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
    client.sendto(b"hello", ("127.0.0.1", 9001))
    reply, peer = client.recvfrom(2048)
    print("Reply from", peer, ":", reply)
```

Để đoạn UDP này nhận được phản hồi, cần có một tiến trình UDP khác bind vào `127.0.0.1:9001` hoặc một địa chỉ cục bộ phù hợp, nhận datagram bằng `recvfrom()` và gửi trả lời bằng `sendto()`. Không có handshake TCP giữa hai tiến trình.

## 8. Dùng mối liên hệ này để chẩn đoán mạng

Khi một ứng dụng không giao tiếp được, hãy lần theo từng phần của đường đi thay vì chỉ kiểm tra một địa chỉ IP.

| Dấu hiệu | Thành phần nên kiểm tra | Cách diễn giải ban đầu |
| --- | --- | --- |
| Ứng dụng báo không thể bind | Socket và cổng cục bộ | Cổng có thể đã được socket khác sử dụng, hoặc địa chỉ bind không thuộc máy. Kiểm tra địa chỉ và giao thức đang chiếm cổng. |
| TCP báo `connection refused` | Socket lắng nghe ở máy đích, firewall | Thường có nghĩa máy đích hoặc thiết bị trung gian chủ động từ chối; có thể không có tiến trình lắng nghe tại cổng đó. |
| TCP kết nối bị timeout | Đường IP, firewall, máy đích và dịch vụ | Gói SYN hoặc phản hồi có thể bị mất, bị lọc, hoặc máy đích không phản hồi. Timeout tự nó chưa chỉ ra chính xác nguyên nhân. |
| TCP handshake thành công nhưng ứng dụng lỗi | TLS hoặc giao thức ứng dụng | Kết nối vận chuyển đã được thiết lập; kiểm tra chứng chỉ, phiên bản TLS, định dạng thông điệp và log ứng dụng. |
| UDP không nhận được phản hồi | Ứng dụng UDP, cổng, firewall và đường IP | UDP không có handshake để xác nhận peer đang hoạt động; cần kiểm tra cả datagram gửi đi và phản hồi mong đợi. |
| Máy cục bộ truy cập được nhưng máy khác không truy cập được | Địa chỉ bind, route và firewall | Dịch vụ có thể chỉ bind vào loopback, hoặc lưu lượng từ mạng ngoài chưa được định tuyến/cho phép. |

Một số công cụ hữu ích trên Linux:

```bash
# Xem socket TCP/UDP đang lắng nghe cùng tiến trình sở hữu
ss -lntup

# Xem bảng định tuyến
ip route

# Theo dõi gói TCP đến hoặc đi qua cổng 443
sudo tcpdump -nn -i any 'tcp port 443'
```

Trên Windows, `netstat -ano` giúp xem endpoint đang lắng nghe hoặc đang kết nối và PID sở hữu chúng. Wireshark có thể phân tích packet trên nhiều hệ điều hành; hãy xem địa chỉ IP, cổng nguồn/đích, cờ TCP như `SYN`, `ACK`, `RST`, số sequence/acknowledgment và các lần truyền lại. Với UDP, cần đối chiếu datagram gửi và nhận vì giao thức không tự cung cấp xác nhận giao nhận.

Khi đọc một packet capture, hãy đặt ba câu hỏi theo thứ tự:

1. **IP có chuyển packet đến đúng máy không?** Kiểm tra địa chỉ nguồn/đích, route, gateway và dấu hiệu bị lọc.
2. **TCP/UDP có đưa dữ liệu đến đúng socket không?** Kiểm tra giao thức, cổng, trạng thái lắng nghe và địa chỉ bind.
3. **Ứng dụng có hiểu dữ liệu nhận được không?** Kiểm tra framing của luồng TCP, ranh giới datagram UDP, TLS và định dạng giao thức ứng dụng.

## 9. Những điểm cần nhớ

- Ứng dụng định nghĩa ý nghĩa dữ liệu; socket API cho phép ứng dụng sử dụng dịch vụ mạng của hệ điều hành.
- Socket là điểm giao tiếp được hệ điều hành quản lý. `SOCK_STREAM` thường dùng TCP; `SOCK_DGRAM` thường dùng UDP.
- IP định địa chỉ và chuyển packet giữa các máy hoặc giao diện mạng. TCP/UDP dùng cổng để phân phối dữ liệu đến đúng endpoint vận chuyển trên máy.
- TCP cung cấp luồng byte có kết nối, có thứ tự và cơ chế truyền lại; ứng dụng phải tự tạo ranh giới thông điệp.
- UDP chuyển datagram gọn nhẹ, giữ ranh giới từng lần gửi nhưng không tự đảm bảo giao nhận, thứ tự hay truyền lại.
- Khi chẩn đoán, kiểm tra lần lượt đường IP, socket/TCP/UDP và cách ứng dụng xử lý dữ liệu. Một kết nối IP thành công chưa chứng minh giao thức ứng dụng hoạt động đúng.
