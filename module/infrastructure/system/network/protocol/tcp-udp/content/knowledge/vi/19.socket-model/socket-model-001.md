# Socket API và ranh giới giữa ứng dụng với hệ điều hành

Ứng dụng không tự tạo TCP segment hay UDP datagram bằng cách điều khiển card mạng trực tiếp. Thay vào đó, ứng dụng dùng **Socket API** để yêu cầu hệ điều hành tạo endpoint mạng, gắn endpoint với địa chỉ và cổng, gửi dữ liệu, nhận dữ liệu và quản lý vòng đời giao tiếp. Kernel giữ trạng thái giao thức, bộ đệm, hàng đợi packet và tương tác với thiết bị mạng.

Socket là ranh giới giữa logic ứng dụng và ngăn xếp mạng của hệ điều hành. Ứng dụng làm việc với byte, datagram, địa chỉ và trạng thái I/O qua các lời gọi như **socket()**, **bind()**, **connect()**, **listen()**, **accept()**, **send()**, **recv()** và **close()**. Kernel đảm nhận các chi tiết như TCP handshake, sequence number, ACK, retransmission, UDP header, IP routing và truyền packet qua interface.

Trong module NETWORK_PROTOCOL_TCP_UDP, cần hiểu rõ socket không phải là một TCP packet hay một kết nối mạng theo nghĩa vật lý. Socket là đối tượng do hệ điều hành quản lý, được ứng dụng thao tác qua descriptor/handle. Cùng một API có thể tạo TCP stream socket hoặc UDP datagram socket; cách gửi, nhận, báo lỗi và đóng socket phụ thuộc loại socket và giao thức.

## 1. Socket là gì?

**Socket** là một endpoint giao tiếp được hệ điều hành cung cấp cho tiến trình. Với Internet socket, endpoint thường gắn với:

- Họ địa chỉ, chẳng hạn IPv4 (AF_INET) hoặc IPv6 (AF_INET6).
- Loại socket, chẳng hạn stream (SOCK_STREAM) hoặc datagram (SOCK_DGRAM).
- Giao thức, thường là TCP hoặc UDP.
- Địa chỉ IP và cổng cục bộ; khi có peer cụ thể, còn có địa chỉ IP và cổng ở phía đối diện.

Trên hệ điều hành kiểu Unix, socket() trả về một **file descriptor (FD)**, thường là một số nguyên không âm. FD là mục trong bảng descriptor của tiến trình, tham chiếu đến đối tượng socket do kernel quản lý. Trên Windows, Winsock dùng SOCKET handle và các hàm khởi tạo/quản lý riêng; khái niệm endpoint và ranh giới kernel vẫn tương tự.

Một FD không đồng nghĩa với một kết nối TCP:

- TCP listening socket đại diện cho endpoint đang chờ kết nối đến.
- Mỗi lần accept() thành công, server nhận một socket mới đại diện cho một kết nối cụ thể.
- TCP client thường có một socket cho kết nối mà nó chủ động tạo bằng connect().
- UDP socket có thể gửi và nhận nhiều datagram, có thể từ nhiều peer nếu không gắn peer bằng connect().

~~~text
Ứng dụng (user space)
    |
    | socket(), bind(), connect(), send(), recv()
    v
================ Ranh giới syscall ================
    |
    v
Kernel / Socket layer
    |-- socket state và protocol state
    |-- send/receive buffers
    |-- TCP hoặc UDP
    |-- IP routing, neighbor resolution
    |-- queue của network interface
    v
Network interface / driver
    |
    v
Mạng
~~~

Sơ đồ là mô hình khái quát. Đường đi thực tế có thể đi qua firewall, namespace, virtual interface, tunnel, proxy hoặc phần cứng offload trước khi packet rời máy.

## 2. socket() tạo endpoint và chọn kiểu giao tiếp

Lời gọi POSIX phổ biến:

~~~c
int fd = socket(AF_INET, SOCK_STREAM, 0);
~~~

Ba tham số chính:

| Tham số | Ví dụ | Ý nghĩa |
|---|---|---|
| domain | AF_INET, AF_INET6 | Họ địa chỉ dùng cho socket |
| type | SOCK_STREAM, SOCK_DGRAM | Ngữ nghĩa truyền dữ liệu |
| protocol | 0, IPPROTO_TCP, IPPROTO_UDP | Giao thức cụ thể; 0 thường yêu cầu hệ điều hành chọn giao thức mặc định phù hợp với domain/type |

Các kết hợp thường gặp:

| Domain | Type | Protocol | Mục đích |
|---|---|---|---|
| AF_INET | SOCK_STREAM | IPPROTO_TCP hoặc 0 | TCP qua IPv4 |
| AF_INET6 | SOCK_STREAM | IPPROTO_TCP hoặc 0 | TCP qua IPv6 |
| AF_INET | SOCK_DGRAM | IPPROTO_UDP hoặc 0 | UDP qua IPv4 |
| AF_INET6 | SOCK_DGRAM | IPPROTO_UDP hoặc 0 | UDP qua IPv6 |

SOCK_STREAM biểu thị luồng byte có kết nối, có thứ tự và có cơ chế truyền tin cậy khi dùng TCP. SOCK_DGRAM biểu thị việc trao đổi các datagram riêng biệt; với UDP, mỗi lần gửi tạo một đơn vị dữ liệu có ranh giới riêng, nhưng giao nhận và thứ tự không được UDP bảo đảm.

socket() thường chỉ tạo đối tượng cục bộ trong kernel. Nó chưa nhất thiết gửi packet ra mạng. Với TCP, handshake chỉ bắt đầu khi ứng dụng gọi connect() hoặc khi server nhận kết nối đến. Với UDP, tạo socket cũng không tạo handshake.

## 3. Địa chỉ socket: IP, port và cấu trúc sockaddr

Socket API dùng các cấu trúc địa chỉ để biểu diễn endpoint. Các hàm như bind() và connect() nhận con trỏ kiểu struct sockaddr *, dù ứng dụng thường xây dựng cấu trúc cụ thể như sockaddr_in hoặc sockaddr_in6.

IPv4:

~~~c
struct sockaddr_in addr = {0};
addr.sin_family = AF_INET;
addr.sin_port = htons(8080);
inet_pton(AF_INET, "192.0.2.10", &addr.sin_addr);
~~~

IPv6:

~~~c
struct sockaddr_in6 addr6 = {0};
addr6.sin6_family = AF_INET6;
addr6.sin6_port = htons(8080);
inet_pton(AF_INET6, "2001:db8::10", &addr6.sin6_addr);
~~~

Port trong cấu trúc socket được biểu diễn theo **network byte order**. htons() chuyển số 16 bit từ host byte order sang network byte order; ntohs() chuyển ngược lại. Với địa chỉ 32 bit, có htonl() và ntohl().

inet_pton() chuyển địa chỉ IP dạng văn bản thành dạng nhị phân. Khi xử lý địa chỉ chưa biết trước họ IPv4 hay IPv6, ứng dụng thường dùng getaddrinfo() để lấy danh sách địa chỉ phù hợp thay vì tự phân tích chuỗi IP.

Khi cần một vùng chứa địa chỉ có thể chứa IPv4 hoặc IPv6, dùng struct sockaddr_storage. Cấu trúc này đủ lớn và được căn chỉnh phù hợp cho các kiểu địa chỉ socket thông dụng.

### Địa chỉ wildcard và loopback

- 0.0.0.0 trong bind() IPv4 thường có nghĩa lắng nghe trên mọi địa chỉ IPv4 cục bộ.
- 127.0.0.1 là loopback IPv4, chỉ dùng giao tiếp trong máy.
- :: là địa chỉ wildcard IPv6.
- ::1 là loopback IPv6.

Bind vào wildcard không có nghĩa socket tự nhận packet gửi đến mọi interface bất kể firewall hoặc routing. Nó chỉ yêu cầu kernel gắn socket với các địa chỉ cục bộ phù hợp; chính sách mạng vẫn quyết định packet có đến được socket hay không.

## 4. bind() gắn socket với địa chỉ cục bộ

bind() yêu cầu kernel gắn socket với địa chỉ IP và port ở phía máy cục bộ:

~~~c
if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) == -1) {
    perror("bind");
    close(fd);
}
~~~

Server thường bind một port đã biết để client có thể kết nối đến. UDP server cũng thường bind port cố định để nhận datagram gửi đến port đó.

Client TCP hoặc UDP không nhất thiết phải gọi bind() trước khi gửi. Nếu chưa bind, kernel có thể tự chọn địa chỉ nguồn phù hợp theo route và cấp một ephemeral port. getsockname() có thể dùng để xem địa chỉ/port cục bộ đã được gán.

Lỗi bind() thường gặp:

- EADDRINUSE: địa chỉ/port đang được sử dụng theo quy tắc bind hiện hành.
- EACCES: không có quyền bind trong một số trường hợp, chẳng hạn port đặc quyền trên hệ thống Unix.
- EADDRNOTAVAIL: địa chỉ IP yêu cầu không tồn tại hoặc không khả dụng trên máy.

SO_REUSEADDR và SO_REUSEPORT có thể thay đổi quy tắc bind hoặc phân phối kết nối/datagram trên một số hệ điều hành. Ngữ nghĩa khác nhau theo nền tảng; không nên bật chúng theo thói quen mà không hiểu yêu cầu triển khai.

## 5. TCP server: listen() và accept()

TCP server thường tạo listening socket theo trình tự:

1. socket() tạo TCP socket.
2. setsockopt() có thể đặt tùy chọn cần thiết.
3. bind() gắn socket với địa chỉ và port cục bộ.
4. listen() chuyển socket sang trạng thái chờ kết nối.
5. accept() lấy một kết nối đã hoàn thành handshake khỏi hàng đợi và trả về socket mới.
6. Server dùng socket mới để recv()/send() dữ liệu với client.
7. Server close() socket kết nối khi hoàn tất; listening socket có thể tiếp tục nhận client khác.

~~~mermaid
flowchart TD
    A["socket(AF_INET, SOCK_STREAM)"] --> B["setsockopt (nếu cần)"]
    B --> C["bind(local IP, port)"]
    C --> D["listen(backlog)"]
    D --> E["accept()"]
    E --> F["Socket mới cho một client"]
    F --> G["recv() / send()"]
    G --> H["close() socket client"]
    H --> E
~~~

Ví dụ vòng đời:

~~~c
int listen_fd = socket(AF_INET, SOCK_STREAM, 0);
if (listen_fd == -1) {
    perror("socket");
    exit(EXIT_FAILURE);
}

if (bind(listen_fd, (struct sockaddr *)&addr, sizeof(addr)) == -1) {
    perror("bind");
    close(listen_fd);
    exit(EXIT_FAILURE);
}

if (listen(listen_fd, 128) == -1) {
    perror("listen");
    close(listen_fd);
    exit(EXIT_FAILURE);
}

for (;;) {
    struct sockaddr_storage peer;
    socklen_t peer_len = sizeof(peer);
    int client_fd = accept(listen_fd,
                           (struct sockaddr *)&peer,
                           &peer_len);
    if (client_fd == -1) {
        if (errno == EINTR)
            continue;
        perror("accept");
        break;
    }

    /* Xử lý client_fd trong thread, process hoặc event loop. */
}

close(listen_fd);
~~~

Đoạn mã minh họa bỏ qua chi tiết quản lý thread/process và xử lý lỗi theo chính sách ứng dụng. Trong server thực tế, không nên xử lý mọi client tuần tự trong vòng lặp nếu một client có thể chặn việc nhận client khác.

listen_fd và client_fd có vai trò khác nhau. Listening socket tiếp tục chờ kết nối mới. Socket trả về từ accept() đại diện cho một phiên TCP cụ thể, có peer IP/port và trạng thái TCP riêng.

backlog là gợi ý về lượng kết nối đang chờ được accept. Cách kernel quản lý hàng đợi SYN và hàng đợi accept hoàn tất khác nhau theo hệ điều hành và cấu hình; không nên hiểu backlog là giới hạn tổng số client mà server có thể phục vụ trong suốt vòng đời.

## 6. TCP client: connect() yêu cầu thiết lập kết nối

TCP client tạo socket rồi gọi connect() với địa chỉ server:

~~~c
int fd = socket(AF_INET, SOCK_STREAM, 0);
if (fd == -1) {
    perror("socket");
    exit(EXIT_FAILURE);
}

if (connect(fd, (struct sockaddr *)&server, sizeof(server)) == -1) {
    perror("connect");
    close(fd);
    exit(EXIT_FAILURE);
}

/* Kết nối TCP đã được thiết lập theo kết quả connect(). */
~~~

Với socket blocking, connect() thường chờ cho đến khi handshake hoàn tất hoặc lỗi được xác định. Kernel gửi SYN, xử lý SYN-ACK, gửi ACK và cập nhật trạng thái TCP. Ứng dụng không cần tự tạo ba packet handshake.

Khi connect() thành công, điều đó cho biết kết nối TCP đã được thiết lập ở tầng vận chuyển tại thời điểm trả về. Nó không chứng minh server application đã sẵn sàng xử lý một request nghiệp vụ cụ thể.

Nếu socket non-blocking, connect() có thể trả -1 với errno == EINPROGRESS. Ứng dụng chờ socket báo writable qua poll()/epoll() rồi đọc SO_ERROR để xác định kết nối thực sự thành công hay thất bại. Writable chỉ báo thao tác kết nối đã có kết quả; cần kiểm tra SO_ERROR.

## 7. UDP socket: không có listen() hay accept()

UDP không thiết lập kết nối theo kiểu TCP. UDP server thường:

1. Gọi socket(AF_INET, SOCK_DGRAM, 0).
2. Gọi bind() vào port cần nhận.
3. Gọi recvfrom() hoặc recvmsg() để nhận datagram và địa chỉ nguồn.
4. Gọi sendto() để trả datagram đến địa chỉ đích.

~~~mermaid
flowchart TD
    A["socket(AF_INET, SOCK_DGRAM)"] --> B["bind(local IP, port)"]
    B --> C["recvfrom() / recvmsg()"]
    C --> D["Xử lý một datagram"]
    D --> E["sendto() nếu cần phản hồi"]
    E --> C
~~~

UDP không có listen() hay accept() vì không có handshake và không tạo một socket riêng cho mỗi peer theo mô hình TCP server. Một UDP socket có thể nhận datagram từ nhiều nguồn; ứng dụng đọc địa chỉ nguồn đi kèm từng datagram.

Ví dụ nhận một datagram:

~~~c
char buffer[2048];
struct sockaddr_storage peer;
socklen_t peer_len = sizeof(peer);

ssize_t n = recvfrom(fd, buffer, sizeof(buffer), 0,
                    (struct sockaddr *)&peer, &peer_len);
if (n == -1) {
    perror("recvfrom");
} else {
    /* n là số byte của datagram nhận được. */
}
~~~

Một lần recvfrom() nhận tối đa một datagram. Nếu buffer nhỏ hơn datagram, phần dư có thể bị cắt bỏ; cách phát hiện truncation phụ thuộc API/flag và hệ điều hành. Với recvmsg(), ứng dụng có thể kiểm tra MSG_TRUNC và dùng cờ phù hợp để biết datagram đã bị cắt.

Datagram UDP có payload dài 0 byte là hợp lệ. Vì vậy, recvfrom() trả về 0 trên UDP có thể là một datagram rỗng, không có nghĩa peer đã đóng socket. Điều này khác với TCP, nơi recv() trả 0 khi peer đã đóng chiều gửi một cách có trật tự và dữ liệu còn lại đã được đọc hết.

## 8. connect() trên UDP không tạo handshake

Socket UDP cũng có thể gọi connect():

~~~c
connect(udp_fd, (struct sockaddr *)&peer, sizeof(peer));
~~~

Đối với UDP, connect() chỉ gắn peer mặc định vào socket cục bộ. Kernel thường dùng thông tin này để:

- Cho phép ứng dụng dùng send() thay cho sendto() mà không chỉ định đích mỗi lần.
- Lọc datagram nhận theo peer đã gắn, tùy nền tảng.
- Chọn route và địa chỉ nguồn phù hợp.
- Gắn một số lỗi bất đồng bộ, chẳng hạn ICMP error, với socket cụ thể hơn.

Không có SYN, SYN-ACK hay ACK handshake. connect() UDP thường không gửi packet ra mạng và không chứng minh peer tồn tại. Lỗi có thể chỉ xuất hiện sau khi ứng dụng gửi datagram và kernel nhận được ICMP error hoặc phát hiện lỗi cục bộ.

## 9. Ranh giới giữa byte stream và datagram

Đây là khác biệt API quan trọng nhất giữa TCP và UDP.

### TCP: luồng byte không giữ ranh giới message

TCP cung cấp một luồng byte liên tục. Một lần send() ở sender không tương ứng bắt buộc với một lần recv() ở receiver.

Ví dụ sender thực hiện:

~~~c
send(fd, "HELLO", 5, 0);
send(fd, "WORLD", 5, 0);
~~~

Receiver có thể đọc:

- Một lần nhận 10 byte: HELLOWORLD.
- Hai lần nhận 5 byte.
- Một lần nhận 3 byte rồi 7 byte.
- Nhiều lần nhận với kích thước khác, tùy buffer và lịch truyền.

Ứng dụng phải tự định nghĩa **framing** để biết message kết thúc ở đâu. Các cách phổ biến gồm:

- Prefix độ dài: header cho biết số byte payload.
- Delimiter: ký tự phân cách, có quy tắc escape nếu delimiter xuất hiện trong dữ liệu.
- Kích thước cố định: mọi message có cùng độ dài đã biết.
- Framing ở tầng ứng dụng như HTTP/2 frame hoặc giao thức nhị phân riêng.

### UDP: giữ ranh giới datagram

Với UDP, mỗi lần gửi một datagram tương ứng với một đơn vị nhận ở phía kia nếu datagram đến và buffer đủ lớn. Hai lần gửi riêng biệt không tự động ghép thành một datagram lớn.

~~~c
sendto(fd, message_a, len_a, 0, ...);
sendto(fd, message_b, len_b, 0, ...);
~~~

Receiver gọi recvfrom() hai lần sẽ nhận từng datagram riêng nếu cả hai đến và được xử lý. Datagram có thể mất, trùng, đảo thứ tự hoặc bị cắt nếu buffer nhận không đủ.

| Hành vi | TCP SOCK_STREAM | UDP SOCK_DGRAM |
|---|---|---|
| Đơn vị API | Byte stream | Datagram |
| Ranh giới lần gửi | Không được giữ | Được giữ cho mỗi datagram nhận đầy đủ |
| Thứ tự | TCP sắp xếp byte theo sequence space | Không bảo đảm thứ tự |
| Giao nhận | ACK/retransmission ở TCP | Không có bảo đảm giao nhận mặc định |
| Đọc ngắn | recv() có thể trả ít byte hơn yêu cầu | Một lần nhận xử lý một datagram; buffer nhỏ có thể cắt dữ liệu |
| Dữ liệu 0 byte | recv() == 0 báo EOF có trật tự | Datagram rỗng hợp lệ |

## 10. send() không có nghĩa dữ liệu đã đến ứng dụng đích

Khi ứng dụng gọi send() trên TCP, kernel thường sao chép hoặc tham chiếu dữ liệu vào send buffer, sau đó TCP lên lịch truyền. Nếu send() trả về số byte dương, điều đó thường chỉ xác nhận kernel cục bộ đã chấp nhận số byte đó.

Các bước sau vẫn có thể xảy ra:

1. TCP chia luồng byte thành segment phù hợp.
2. IP đóng gói segment và chọn route.
3. Driver/NIC truyền packet.
4. Peer nhận packet, kiểm tra và đưa dữ liệu vào receive buffer.
5. TCP ở peer gửi ACK.
6. Ứng dụng peer gọi recv() và xử lý byte.

ACK TCP xác nhận byte đã được TCP stack bên nhận chấp nhận theo quy tắc TCP; nó không chứng minh ứng dụng peer đã đọc hoặc commit dữ liệu. Nếu cần xác nhận nghiệp vụ, giao thức ứng dụng phải có response hoặc acknowledgment riêng.

Với UDP, sendto() thành công cũng không chứng minh datagram đã đến host đích, được socket đích nhận hay được ứng dụng xử lý. UDP không có ACK ở tầng vận chuyển.

## 11. Partial send và partial receive trên TCP

Ứng dụng không nên giả định một lời gọi send() sẽ gửi hết toàn bộ buffer. send() có thể trả về số byte nhỏ hơn độ dài yêu cầu, đặc biệt với socket non-blocking hoặc khi buffer gửi không còn chỗ.

Mẫu xử lý blocking socket:

~~~c
size_t sent = 0;
while (sent < length) {
    ssize_t n = send(fd, data + sent, length - sent, 0);
    if (n > 0) {
        sent += (size_t)n;
        continue;
    }
    if (n == -1 && errno == EINTR)
        continue;
    /* Xử lý EAGAIN, lỗi khác hoặc kết nối đóng theo chính sách. */
    break;
}
~~~

Tương tự, recv() có thể trả ít byte hơn số byte yêu cầu. Nó trả dữ liệu đang có sẵn, không chờ cho đến khi buffer ứng dụng đầy. Muốn đọc đủ một header hoặc một frame, ứng dụng phải duy trì trạng thái parser qua nhiều lần nhận.

Với socket non-blocking, EAGAIN hoặc EWOULDBLOCK thường có nghĩa hiện tại không thể tiến hành mà không chờ thêm. EINTR có nghĩa syscall bị ngắt bởi signal và có thể thử lại nếu thao tác vẫn hợp lệ.

Không nên dùng vòng lặp busy-wait khi gặp EAGAIN; hãy chờ readiness bằng poll()/epoll() hoặc cơ chế event phù hợp.

## 12. Buffer gửi và nhận nằm ở kernel

Mỗi socket thường có buffer gửi và nhận do kernel quản lý:

- **Send buffer:** chứa dữ liệu ứng dụng đã gửi nhưng chưa được xử lý hết bởi stack/thiết bị; với TCP còn liên quan đến dữ liệu cần giữ để retransmit cho đến khi ACK.
- **Receive buffer:** chứa dữ liệu đã đến và được protocol stack chấp nhận, chờ ứng dụng đọc.

Khi receive buffer đầy:

- TCP có thể quảng bá receive window nhỏ hoặc zero window để điều tiết sender.
- UDP có thể drop datagram mới nếu socket receive queue không còn chỗ, tùy kernel và điều kiện.

Ứng dụng có thể xem hoặc điều chỉnh một số kích thước buffer qua SO_SNDBUF và SO_RCVBUF. Hệ điều hành có thể áp dụng giới hạn, tự động điều chỉnh hoặc tính thêm overhead; giá trị cấu hình không nhất thiết bằng payload thực tế có thể giữ.

~~~c
int buffer_size = 256 * 1024;
setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &buffer_size, sizeof(buffer_size));
setsockopt(fd, SOL_SOCKET, SO_SNDBUF,
           &buffer_size, sizeof(buffer_size));
~~~

Tăng buffer có thể hấp thụ burst nhưng cũng tiêu thụ bộ nhớ và có thể tăng độ trễ nếu dữ liệu xếp hàng lâu. Cần đo thông lượng, RTT, drop và số socket đồng thời trước khi điều chỉnh.

## 13. Blocking và non-blocking socket

Socket mặc định thường là blocking. Một lời gọi như accept(), connect(), recv() hoặc send() có thể chờ khi điều kiện chưa sẵn sàng, tùy trạng thái và loại thao tác.

**Non-blocking socket** cho phép syscall trả về sớm thay vì chờ. Trên POSIX, có thể bật O_NONBLOCK bằng fcntl():

~~~c
int flags = fcntl(fd, F_GETFL, 0);
if (flags != -1)
    fcntl(fd, F_SETFL, flags | O_NONBLOCK);
~~~

Các kết quả thường gặp:

| Thao tác | Blocking | Non-blocking |
|---|---|---|
| accept() không có client | Chờ kết nối đến | Trả EAGAIN/EWOULDBLOCK |
| recv() chưa có dữ liệu | Chờ dữ liệu hoặc EOF/lỗi | Trả EAGAIN/EWOULDBLOCK |
| send() buffer đầy | Có thể chờ buffer trống | Có thể gửi một phần hoặc trả EAGAIN |
| connect() TCP | Chờ handshake hoặc lỗi | Thường trả EINPROGRESS khi đang kết nối |

Non-blocking không tự làm chương trình nhanh hơn. Nó chuyển trách nhiệm quản lý trạng thái chờ sang ứng dụng. Event loop phải theo dõi readiness, xử lý partial I/O và tiếp tục khi socket sẵn sàng.

## 14. select(), poll() và epoll() theo dõi readiness

Một ứng dụng server có thể phục vụ nhiều socket bằng cách chờ sự kiện I/O thay vì tạo một thread chặn riêng cho từng socket.

- select() theo dõi tập descriptor có thể đọc, ghi hoặc có exception; có giới hạn về số FD và cần xây dựng lại tập sau mỗi lần gọi.
- poll() dùng mảng pollfd, tránh giới hạn bitmap cố định như cách dùng select() truyền thống, nhưng vẫn xét các descriptor được đưa vào mỗi lần gọi.
- epoll trên Linux quản lý tập FD quan tâm và cung cấp sự kiện sẵn sàng; phù hợp với số lượng kết nối lớn.

Readiness không đồng nghĩa với một message hoàn chỉnh:

- Socket readable có thể chỉ có một vài byte, chưa đủ một frame ứng dụng.
- Socket writable chỉ có nghĩa có thể ghi ít nhất một lượng dữ liệu mà không block; không bảo đảm send() sẽ nhận hết buffer.
- Socket có thể báo readable vì peer đã đóng chiều gửi; recv() trả 0 trên TCP.
- Socket có thể báo lỗi; ứng dụng cần đọc SO_ERROR hoặc xử lý lỗi I/O.

Với edge-triggered epoll, ứng dụng thường phải đọc/ghi cho đến khi nhận EAGAIN, nếu không có thể bỏ lỡ cơ hội xử lý tiếp cho đến khi có cạnh sự kiện mới. Với level-triggered, sự kiện tiếp tục được báo khi điều kiện sẵn sàng còn tồn tại.

~~~mermaid
flowchart TD
    A["Event loop"] --> B["epoll_wait()"]
    B --> C{"Sự kiện trên socket"}
    C -->|Readable| D["recv() đến khi EAGAIN"]
    C -->|Writable| E["send() dữ liệu còn chờ"]
    C -->|Error / HUP| F["Đọc SO_ERROR, xử lý đóng/lỗi"]
    D --> A
    E --> A
    F --> A
~~~

## 15. Đóng socket: shutdown() và close()

close(fd) giải phóng một descriptor của tiến trình. Với TCP, khi tham chiếu cuối cùng đến socket được đóng, kernel thường thực hiện quy trình đóng TCP theo trạng thái và dữ liệu còn pending. Nếu có dữ liệu gửi chưa được xác nhận, hành vi cụ thể còn phụ thuộc linger option và hệ điều hành.

shutdown() cho phép đóng một hoặc cả hai chiều giao tiếp mà vẫn giữ descriptor:

- shutdown(fd, SHUT_RD): không nhận thêm dữ liệu từ socket.
- shutdown(fd, SHUT_WR): đóng chiều gửi; với TCP, kernel gửi FIN sau dữ liệu đã xếp hàng theo quy tắc.
- shutdown(fd, SHUT_RDWR): tắt cả chiều gửi và nhận.

Half-close hữu ích khi client gửi xong request và muốn báo EOF cho server nhưng vẫn chờ response. Server có thể đọc đến EOF, xử lý và trả kết quả trên chiều ngược lại.

Với UDP, shutdown() và close() không thực hiện FIN handshake như TCP. Đóng UDP socket giải phóng tài nguyên socket cục bộ; không có quy trình đóng kết nối UDP ở tầng vận chuyển.

Trên Unix, dup(), fork() hoặc việc chuyển FD giữa tiến trình có thể tạo nhiều tham chiếu đến cùng đối tượng socket. Đóng một FD không nhất thiết đóng socket ngay nếu còn descriptor khác tham chiếu đến nó. Điều này có thể gây rò rỉ kết nối nếu ứng dụng không quản lý vòng đời descriptor rõ ràng.

## 16. TCP socket và UDP socket báo lỗi khác nhau

Lỗi socket có thể xuất hiện đồng bộ trong syscall hoặc bất đồng bộ sau một sự kiện mạng:

- ECONNREFUSED: thường gặp khi TCP connect đến port không có listener; trên UDP có thể là ICMP Port Unreachable được ánh xạ lên socket.
- ETIMEDOUT: thao tác kết nối hoặc truyền dữ liệu hết thời gian theo quy tắc hệ điều hành.
- ECONNRESET: peer hoặc thiết bị trung gian reset kết nối TCP.
- EPIPE: ứng dụng ghi vào một stream đã bị đóng ở phía đọc; trên một số hệ thống có thể phát SIGPIPE.
- EAGAIN/EWOULDBLOCK: socket non-blocking hiện chưa thể thực hiện I/O.
- EINTR: syscall bị ngắt bởi signal.
- EMSGSIZE: datagram hoặc message vượt giới hạn cho phép trong một số trường hợp.

Với TCP, RST, FIN và timeout có ý nghĩa khác nhau. FIN báo đóng có trật tự một chiều; RST hủy kết nối; timeout biểu thị không nhận được phản hồi cần thiết trước giới hạn. Với UDP, ICMP error có thể đến muộn và không phải mọi ICMP đều được chuyển lên ứng dụng.

Ứng dụng cần kiểm tra errno ngay sau syscall thất bại vì giá trị có thể bị thay đổi bởi lời gọi tiếp theo. Khi socket báo lỗi readiness, getsockopt(SO_ERROR) có thể cung cấp lỗi đang chờ; trên một số nền tảng việc đọc SO_ERROR cũng xóa trạng thái lỗi đó.

## 17. getaddrinfo() giúp ứng dụng không phụ thuộc IPv4

Ứng dụng không nên giả định mọi server chỉ có IPv4. getaddrinfo() phân giải hostname và trả danh sách địa chỉ phù hợp với các gợi ý về họ địa chỉ, loại socket và giao thức.

~~~c
struct addrinfo hints = {0};
struct addrinfo *results = NULL;

hints.ai_family = AF_UNSPEC;       /* IPv4 hoặc IPv6 */
hints.ai_socktype = SOCK_STREAM;   /* TCP */
hints.ai_protocol = IPPROTO_TCP;

int rc = getaddrinfo("example.com", "443", &hints, &results);
if (rc != 0) {
    fprintf(stderr, "getaddrinfo: %s\n", gai_strerror(rc));
} else {
    for (struct addrinfo *it = results; it != NULL; it = it->ai_next) {
        int fd = socket(it->ai_family, it->ai_socktype, it->ai_protocol);
        if (fd == -1)
            continue;
        if (connect(fd, it->ai_addr, it->ai_addrlen) == 0) {
            /* Đã kết nối; giữ fd và thoát vòng lặp. */
            break;
        }
        close(fd);
    }
    freeaddrinfo(results);
}
~~~

Đây là ví dụ rút gọn; chương trình thực tế cần quản lý descriptor thành công, timeout, thử các địa chỉ còn lại, xử lý signal và bảo đảm freeaddrinfo() được gọi ở mọi nhánh phù hợp. Với hệ thống cần chuyển đổi giữa IPv4/IPv6 nhanh, có thể áp dụng chiến lược Happy Eyeballs ở tầng kết nối.

## 18. Một luồng dữ liệu đi qua socket như thế nào?

Khi ứng dụng gửi TCP data:

1. Ứng dụng gọi send() với byte trong user space.
2. Kernel kiểm tra socket và quyền gửi, sau đó nhận dữ liệu vào send buffer nếu có chỗ.
3. TCP áp dụng flow control, congestion control, sequence number và retransmission state.
4. IP tạo packet và chọn route/next hop.
5. Packet được đưa qua network stack, qdisc, driver và NIC.
6. Peer nhận packet; NIC/driver chuyển dữ liệu lên kernel.
7. IP và TCP xác thực packet, xử lý thứ tự, ACK và đưa byte hợp lệ vào receive buffer.
8. Ứng dụng peer được đánh thức hoặc thấy socket readable, rồi gọi recv().

UDP đi qua đường tương tự ở mức IP và thiết bị, nhưng không có TCP connection state, ACK cộng dồn hay retransmission ở tầng UDP. Kernel thêm UDP header cho mỗi datagram và giữ ranh giới datagram trong receive queue.

~~~mermaid
flowchart TD
    A["Ứng dụng gọi send/sendto"] --> B["Socket API / kernel"]
    B --> C{"Loại socket"}
    C -->|TCP stream| D["Send buffer + TCP state<br/>sequence, ACK, congestion control"]
    C -->|UDP datagram| E["Tạo UDP datagram<br/>không có ACK/retransmission mặc định"]
    D --> F["IP routing và packet output"]
    E --> F
    F --> G["Driver / NIC / mạng"]
    G --> H["Kernel ở máy nhận"]
    H --> I{"TCP hay UDP"}
    I -->|TCP| J["Sắp xếp byte, kiểm tra và receive buffer"]
    I -->|UDP| K["Kiểm tra datagram và receive queue"]
    J --> L["Ứng dụng recv()"]
    K --> M["Ứng dụng recvfrom()/recvmsg()"]
~~~

Đường đi này là mô hình logic; kernel có thể dùng zero-copy, segmentation offload, receive coalescing, DMA và các tối ưu khác. Các tối ưu thay đổi cách dữ liệu được chuyển trong máy nhưng không thay đổi hợp đồng API mà ứng dụng nhìn thấy.

## 19. TCP framing: ứng dụng phải tự xác định ranh giới message

Một lỗi phổ biến là giả định mỗi send() tương ứng với một recv(). TCP không bảo đảm điều đó vì nó truyền luồng byte. Nếu giao thức ứng dụng gửi các message có độ dài biến đổi, receiver cần parser.

Một định dạng length-prefix đơn giản:

~~~text
+----------------------+----------------------+
| Length (4 bytes)     | Payload (Length bytes)|
+----------------------+----------------------+
~~~

Receiver thực hiện:

1. Đọc đủ 4 byte header, có thể qua nhiều lần recv().
2. Chuyển length từ network byte order.
3. Kiểm tra length không vượt giới hạn cho phép.
4. Đọc đủ số byte payload, tiếp tục qua nhiều lần recv() nếu cần.
5. Chuyển frame hoàn chỉnh cho logic ứng dụng.

Khi ghi, sender cũng cần gửi hết header và payload bằng vòng lặp partial-send hoặc hàng đợi output non-blocking. Parser phải xử lý nhiều frame trong một lần recv() và một frame bị chia qua nhiều lần recv().

## 20. Kích thước dữ liệu và giới hạn UDP

Một UDP datagram có ranh giới riêng, nhưng không có nghĩa ứng dụng nên gửi payload tùy ý lớn. Kích thước datagram bị giới hạn bởi độ dài IP, UDP và MTU đường truyền. IP fragmentation có thể làm một datagram phụ thuộc vào nhiều fragment; mất một fragment có thể khiến toàn bộ datagram không thể ghép lại.

Với IPv4, độ dài UDP tối đa theo trường Length là 65.535 byte tính cả UDP header, nhưng giới hạn packet IP và MTU thực tế thường thấp hơn. Với IPv6, UDP Length và giới hạn jumbogram có quy tắc riêng; ứng dụng thông thường nên tránh dựa vào datagram cực lớn.

Nếu datagram quá lớn so với giới hạn socket hoặc đường truyền, ứng dụng có thể gặp EMSGSIZE hoặc ICMP Packet Too Big/Fragmentation Needed tùy nền tảng và cấu hình. Hãy thiết kế payload phù hợp PMTU, cân nhắc chia message ở tầng ứng dụng và thêm sequence/reassembly nếu thực sự cần ghép.

## 21. Tóm tắt vòng đời API

| Vai trò | TCP server | TCP client | UDP endpoint |
|---|---|---|---|
| Tạo | socket(SOCK_STREAM) | socket(SOCK_STREAM) | socket(SOCK_DGRAM) |
| Gắn địa chỉ cục bộ | bind() | Tùy chọn; kernel có thể tự chọn | Thường bind() nếu cần nhận ở port cố định |
| Bắt đầu giao tiếp | listen() rồi accept() | connect() | Không có listen/accept; sendto() hoặc UDP connect() |
| Gửi | send()/write() | send()/write() | sendto()/send() |
| Nhận | recv()/read() | recv()/read() | recvfrom()/recvmsg() |
| Đóng | shutdown()/close() | shutdown()/close() | close(); không có FIN handshake |

## 22. Những hiểu lầm thường gặp

- **Socket chính là một kết nối TCP:** không đúng. Listening socket, accepted socket và UDP socket có vai trò khác nhau.
- **socket() đã gửi SYN:** không đúng. TCP handshake thường bắt đầu khi gọi connect() hoặc khi server nhận SYN đến.
- **connect() trên UDP thực hiện handshake:** không đúng. Nó chỉ gắn peer mặc định ở API cục bộ.
- **Một lần send() luôn tương ứng một lần recv():** không đúng với TCP vì TCP là byte stream.
- **recv() TCP chờ đủ buffer:** không đúng. Nó có thể trả số byte hiện có ít hơn yêu cầu.
- **recvfrom() trả 0 nghĩa là UDP peer đóng:** không đúng. Datagram UDP rỗng hợp lệ; recv() TCP trả 0 mới biểu thị EOF có trật tự.
- **accept() trả lại listening socket:** không đúng. Nó trả socket mới cho một kết nối; listening socket tiếp tục chờ client khác.
- **send() thành công nghĩa ứng dụng đích đã xử lý:** không đúng. Nó thường chỉ có nghĩa kernel cục bộ chấp nhận dữ liệu.
- **Socket readable nghĩa đã có một message hoàn chỉnh:** không đúng. Có thể chỉ có một phần header hoặc payload.
- **Tăng socket buffer luôn làm mạng nhanh hơn:** không đúng. Buffer lớn tiêu thụ bộ nhớ và có thể tăng queueing delay.
- **Đóng một FD luôn đóng socket ngay:** không nhất thiết nếu còn descriptor khác tham chiếu cùng đối tượng socket.

## 23. Ghi nhớ

- Socket là endpoint do kernel quản lý; ứng dụng thao tác qua FD/handle và Socket API.
- socket() chọn domain, type và protocol; nó thường chưa tạo kết nối mạng.
- bind() gắn địa chỉ cục bộ; TCP server dùng listen()/accept(), TCP client dùng connect().
- accept() trả socket mới cho từng TCP connection; listening socket vẫn tiếp tục nhận kết nối.
- UDP không có listen()/accept(); ứng dụng nhận datagram bằng recvfrom()/recvmsg() và gửi bằng sendto().
- UDP connect() chỉ gắn peer mặc định, không gửi handshake.
- TCP là byte stream nên ứng dụng phải tự làm framing và xử lý partial send/receive.
- UDP giữ ranh giới datagram; datagram rỗng hợp lệ và buffer nhận quá nhỏ có thể làm mất phần dữ liệu còn lại.
- Send buffer, receive buffer và protocol state nằm trong kernel; send() thành công không xác nhận ứng dụng peer đã xử lý.
- Blocking/non-blocking và select()/poll()/epoll() quyết định cách ứng dụng chờ I/O; readiness không đồng nghĩa message hoàn chỉnh.
- shutdown() có thể half-close TCP; close() giải phóng descriptor và không tạo FIN handshake cho UDP.
- Khi chẩn đoán, kết hợp syscall result, errno, SO_ERROR, socket state, packet capture và log ứng dụng để phân biệt lỗi API, kernel, mạng và giao thức.

Khi chọn hoặc chẩn đoán Socket API, hãy bắt đầu từ loại socket và hợp đồng dữ liệu mà ứng dụng cần: TCP cung cấp luồng byte có thứ tự nên ứng dụng phải định nghĩa framing; UDP giữ từng datagram nên ứng dụng phải tự xử lý mất, trùng, đảo thứ tự và deadline. Hiểu ranh giới giữa user space và kernel giúp xác định chính xác dữ liệu đang nằm ở đâu, syscall nào có thể chờ và một kết quả thành công thực sự xác nhận điều gì.
