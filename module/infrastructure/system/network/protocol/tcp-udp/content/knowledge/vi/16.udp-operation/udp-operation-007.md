# ICMP báo lỗi và cách lỗi được chuyển tới ứng dụng

UDP không thiết lập kết nối và không tự truyền lại datagram khi bị mất. Tuy vậy, trong một số tình huống, ứng dụng gửi UDP vẫn có thể nhận được thông tin rằng packet không đến được đích. Thông tin đó thường đến từ **ICMP (Internet Control Message Protocol)** hoặc ICMPv6. Router, máy đích hay một thiết bị mạng có thể gửi thông báo lỗi về địa chỉ nguồn của packet ban đầu.

Ví dụ, một ứng dụng gửi UDP đến cổng không có tiến trình lắng nghe. Máy đích có thể trả về ICMP Destination Unreachable với mã Port Unreachable. Hệ điều hành ở máy gửi có thể ánh xạ thông báo này thành lỗi socket như ECONNREFUSED. Ứng dụng nhận lỗi qua các lời gọi socket hoặc qua cơ chế error queue của hệ điều hành.

ICMP không biến UDP thành giao thức tin cậy. Thông báo lỗi có thể bị lọc, giới hạn tốc độ hoặc không đến được ứng dụng. Ứng dụng cần hiểu loại lỗi, xác định socket và datagram liên quan, rồi quyết định có thử lại, đổi đích, giảm kích thước packet hay báo lỗi cho người dùng.

## 1. ICMP nằm ở đâu trong quá trình gửi UDP?

UDP hoạt động ở tầng vận chuyển, còn ICMP là giao thức điều khiển ở tầng Internet. Khi một router hoặc máy đích không thể chuyển tiếp hay xử lý một IP packet, nó có thể tạo ICMP error message để thông báo cho nguồn gửi.

Một luồng đơn giản:

1. Ứng dụng gọi sendto() hoặc send() để gửi một UDP datagram.
2. Kernel đóng gói dữ liệu UDP trong IP packet và chuyển packet ra mạng.
3. Router hoặc máy đích gặp một điều kiện lỗi, ví dụ không có route hoặc không có socket nhận ở cổng đích.
4. Thiết bị tạo ICMP error message, thường kèm một phần packet gốc để nguồn nhận diện packet gây lỗi.
5. ICMP error quay về máy gửi.
6. Kernel đối chiếu thông tin packet gốc với socket UDP phù hợp và có thể ghi nhận lỗi đang chờ cho socket đó.
7. Ứng dụng nhìn thấy lỗi qua recv(), recvfrom(), getsockopt(SO_ERROR), poll/epoll hoặc error queue tùy hệ điều hành và cấu hình.

~~~mermaid
sequenceDiagram
    participant A as UDP application
    participant K as Sender kernel
    participant N as Router / destination
    A->>K: sendto(UDP datagram)
    K->>N: IP packet carrying UDP
    N-->>K: ICMP error quoting original packet
    Note over K: Match quoted IP/UDP tuple to socket
    K-->>A: Socket error / error queue event
~~~

ICMP error là phản hồi ở tầng mạng. Nó không phải ACK UDP và không xác nhận rằng ứng dụng đích đã đọc hay xử lý dữ liệu.

## 2. ICMP error message chứa những gì?

ICMP error message có phần header riêng và thường kèm một phần của packet đã gây ra lỗi. Phần packet được trích dẫn giúp máy gửi xác định lỗi liên quan đến datagram nào.

Với ICMPv4, thông báo lỗi truyền thống chứa header IP gốc và ít nhất 8 byte đầu của payload gốc theo định nghĩa giao thức. Với UDP, phần được trích dẫn thường đủ để thấy UDP source port và destination port. Các triển khai và loại ICMP cụ thể có thể mang thêm dữ liệu.

Đối với ICMPv6, thông báo lỗi cũng kèm packet gây ra lỗi theo quy tắc của ICMPv6, với giới hạn kích thước và xử lý theo MTU của đường truyền.

Những thông tin thường cần khi phân tích:

- Địa chỉ IP nguồn và đích của packet gốc.
- Giao thức vận chuyển của packet gốc, ví dụ UDP.
- Source port và destination port của UDP nếu phần trích dẫn có chứa header UDP.
- ICMP Type và Code để biết loại lỗi.
- Địa chỉ của thiết bị phát sinh lỗi, nếu thông báo cung cấp và hệ điều hành giữ lại thông tin này.

Ứng dụng thông thường không cần tự giải mã toàn bộ ICMP packet. Kernel có thể ánh xạ lỗi thành errno hoặc cung cấp metadata mở rộng qua socket API. Raw socket và packet capture hữu ích khi cần xem nguyên bản ICMP message trên mạng.

## 3. Các ICMP error thường gặp với UDP

ICMPv4 và ICMPv6 có mã type/code khác nhau. Không nên dùng số type/code của IPv4 để diễn giải một ICMPv6 packet.

### ICMPv4

| ICMP Type | Code | Tên thường gặp | Ý nghĩa khái quát |
|---:|---:|---|---|
| 3 | 0 | Network Unreachable | Không thể chuyển packet đến mạng đích |
| 3 | 1 | Host Unreachable | Không thể đến host đích |
| 3 | 3 | Port Unreachable | Host đích có thể đến được nhưng không có ứng dụng nhận ở UDP port đó |
| 3 | 4 | Fragmentation Needed | Packet cần phân mảnh nhưng không thể phân mảnh theo điều kiện đường truyền |
| 3 | 9, 10, 13 | Administratively Prohibited | Bị chính sách quản trị hoặc lọc chặn |
| 11 | 0 | Time Exceeded in Transit | TTL hết hạn khi packet đang được chuyển tiếp |
| 12 | 0 | Parameter Problem | Có vấn đề trong header IP |

### ICMPv6

| ICMPv6 Type | Code | Tên thường gặp | Ý nghĩa khái quát |
|---:|---:|---|---|
| 1 | 0 | No Route to Destination | Không có route đến đích |
| 1 | 1 | Communication with Destination Administratively Prohibited | Bị chính sách quản trị chặn |
| 1 | 3 | Address Unreachable | Không thể đến địa chỉ đích |
| 1 | 4 | Port Unreachable | Không có ứng dụng nhận tại UDP port đích |
| 2 | 0 | Packet Too Big | Packet vượt MTU của đường đi |
| 3 | 0 | Hop Limit Exceeded in Transit | Hop Limit hết hạn |
| 4 | 0 | Erroneous Header Field | Trường header có giá trị không hợp lệ |

Danh sách trên là những mã tiêu biểu, không phải toàn bộ ICMP type/code. Một số mã có ngữ nghĩa chi tiết hơn theo RFC và nền tảng. Khi chẩn đoán, cần đọc cả phiên bản IP, type, code và packet gốc được trích dẫn.

## 4. Port Unreachable có nghĩa gì?

Một UDP socket không cần handshake trước khi gửi. Vì vậy, sender có thể gửi datagram đến một host dù tại cổng đích không có ứng dụng đang bind.

Nếu host đích nhận packet và không có UDP socket phù hợp, hệ điều hành có thể gửi ICMP Port Unreachable về sender:

~~~text
Client                                  Server
  |                                       |
  |--- UDP to server:9000 --------------->|
  |                                       | No UDP listener on port 9000
  |<-- ICMP Destination Unreachable ------|
       (Port Unreachable)
~~~

Trên IPv4, trường hợp này thường là ICMP Type 3, Code 3. Trên IPv6, đó là ICMPv6 Type 1, Code 4.

Điều này khác với TCP: TCP thường phản hồi SYN đến một cổng không có listener bằng RST. UDP không có SYN, không có trạng thái kết nối bắt tay và không có ACK mặc định. ICMP Port Unreachable là thông báo lỗi của IP stack, không phải phản hồi ứng dụng UDP.

Không phải mọi hệ điều hành hay firewall đều gửi Port Unreachable. Firewall có thể drop packet âm thầm, host có thể không phản hồi, hoặc ICMP có thể bị chặn trên đường về. Vì vậy, không nhận được ICMP không chứng minh UDP port đích đang mở.

## 5. Kernel ánh xạ ICMP error về UDP socket

Khi ICMP error quay về, kernel đọc phần packet gốc được trích dẫn. Nếu thông tin đủ để xác định luồng UDP, kernel có thể tìm socket tương ứng dựa trên địa chỉ và cổng, cùng trạng thái socket và các quy tắc định tuyến.

Với UDP socket đã connect() đến một peer, việc ánh xạ thường rõ hơn vì socket gắn với địa chỉ và cổng đích cụ thể. Trên một số hệ điều hành, lỗi bất đồng bộ từ ICMP có thể được trả về ở lần gọi socket tiếp theo, kể cả khi lỗi xuất phát từ datagram đã gửi trước đó.

Với socket UDP không connect(), một socket có thể gửi đến nhiều đích bằng sendto(). Việc ánh xạ và cách giao lỗi phụ thuộc hệ điều hành. Trên Linux, ứng dụng có thể bật IP_RECVERR hoặc IPV6_RECVERR để nhận metadata lỗi chi tiết trong error queue, bao gồm địa chỉ đích gốc và địa chỉ thiết bị báo lỗi.

Điểm quan trọng:

- Lỗi ICMP có thể đến muộn hơn lời gọi sendto() đã tạo datagram.
- Một syscall sau đó có thể nhận lỗi phát sinh từ lần gửi trước.
- Một lỗi trên UDP socket không nhất thiết liên quan đến payload của lần recv() tiếp theo.
- Ứng dụng nên lưu lại thời điểm gửi, đích, port và request ID để tương quan lỗi.
- Cách một hệ điều hành gắn lỗi với socket có thể khác hệ điều hành khác.

## 6. Connected UDP và unconnected UDP

UDP không có handshake, nhưng API socket cho phép ứng dụng gọi connect() trên một UDP socket. Việc này không tạo bắt tay mạng như TCP; nó chỉ gắn socket cục bộ với peer mặc định.

| Đặc điểm | UDP socket đã connect() | UDP socket không connect() |
|---|---|---|
| Đích gửi | Một peer mặc định | Có thể gửi đến nhiều đích qua sendto() |
| Nhận dữ liệu | Thường lọc theo peer đã gắn | Có thể nhận từ nhiều nguồn, tùy bind và API |
| Gửi | Có thể dùng send() | Thường dùng sendto() |
| Ánh xạ lỗi ICMP | Thường xác định được peer gắn với socket | Có thể cần metadata error queue để phân biệt đích |
| Handshake mạng | Không có | Không có |

Một UDP socket đã connect() vẫn không biết chắc peer đang sống. Lời gọi connect() trên UDP chủ yếu thiết lập peer mặc định và giúp kernel áp dụng lọc/định tuyến socket. Không có SYN, SYN-ACK hay xác nhận từ máy đích.

Trên Linux, lỗi ICMP bất đồng bộ có thể được giao cho UDP socket kể cả khi socket không connect(). Ứng dụng portable không nên giả định hành vi giống hệt trên mọi hệ điều hành; cần kiểm tra tài liệu nền tảng và dùng error queue khi cần phân biệt lỗi theo đích.

## 7. Ứng dụng nhìn thấy lỗi qua socket API như thế nào?

Có nhiều cách để ứng dụng quan sát lỗi:

### Lỗi trả về từ send() hoặc sendto()

Một số lỗi có thể được phát hiện ngay tại thời điểm gửi, chẳng hạn địa chỉ không hợp lệ hoặc lỗi cục bộ. Nhưng ICMP error thường là bất đồng bộ, nên sendto() ban đầu có thể trả về số byte đã gửi thành công vào mạng hoặc được kernel chấp nhận.

Một lỗi ICMP đến sau đó có thể được báo ở một syscall socket kế tiếp. Do đó, không nên coi kết quả sendto() thành công là bằng chứng packet đến ứng dụng đích.

### Lỗi trả về từ recv() hoặc recvfrom()

Trên một số nền tảng, một ICMP error liên quan đến socket UDP có thể khiến recv() hoặc recvfrom() trả về -1 và đặt errno. Ví dụ, ICMP Port Unreachable có thể được ánh xạ thành ECONNREFUSED trên Linux đối với một connected UDP socket.

Lỗi có thể thuộc về datagram trước đó. Nếu ứng dụng gửi nhiều datagram đến nhiều đích, cần cẩn thận khi gắn lỗi trả về với request hiện tại.

### SO_ERROR

Ứng dụng có thể gọi getsockopt() với SO_ERROR để đọc lỗi đang chờ trên socket:

~~~c
int error_code = 0;
socklen_t error_length = sizeof(error_code);

if (getsockopt(fd, SOL_SOCKET, SO_ERROR,
               &error_code, &error_length) == 0) {
    if (error_code != 0) {
        /* Xử lý lỗi socket đang chờ */
    }
}
~~~

Trên nhiều hệ điều hành, đọc SO_ERROR lấy và xóa lỗi đang chờ. Ứng dụng nên đọc giá trị ngay khi poll/epoll báo lỗi hoặc khi một thao tác socket trả lỗi, thay vì giả định lỗi sẽ còn nguyên để đọc lại sau.

### poll(), select() và epoll()

Một socket có lỗi bất đồng bộ có thể làm poll/epoll báo trạng thái lỗi, chẳng hạn POLLERR hoặc EPOLLERR. Ứng dụng cần gọi getsockopt(SO_ERROR) hoặc đọc error queue để biết chi tiết. Sự kiện lỗi không có nghĩa socket nhất thiết đã đóng; ứng dụng phải quyết định có tiếp tục dùng, reset trạng thái hay đóng socket.

## 8. Linux error queue với IP_RECVERR

Linux cung cấp error queue để ứng dụng nhận metadata của các lỗi mạng bất đồng bộ. Với IPv4, bật tùy chọn IP_RECVERR ở mức SOL_IP. Với IPv6, dùng IPV6_RECVERR ở mức IPPROTO_IPV6.

Ví dụ bật nhận extended error cho UDP socket IPv4:

~~~c
int enabled = 1;

if (setsockopt(fd, SOL_IP, IP_RECVERR,
               &enabled, sizeof(enabled)) == -1) {
    perror("setsockopt IP_RECVERR");
}
~~~

Sau đó, ứng dụng có thể gọi recvmsg() với cờ MSG_ERRQUEUE để đọc lỗi bất đồng bộ:

~~~c
char payload[256];
char control[512];
struct sockaddr_storage original_destination;
struct iovec iov = {
    .iov_base = payload,
    .iov_len = sizeof(payload)
};
struct msghdr msg = {0};

msg.msg_name = &original_destination;
msg.msg_namelen = sizeof(original_destination);
msg.msg_iov = &iov;
msg.msg_iovlen = 1;
msg.msg_control = control;
msg.msg_controllen = sizeof(control);

ssize_t n = recvmsg(fd, &msg, MSG_ERRQUEUE | MSG_DONTWAIT);
if (n >= 0) {
    for (struct cmsghdr *cmsg = CMSG_FIRSTHDR(&msg);
         cmsg != NULL;
         cmsg = CMSG_NXTHDR(&msg, cmsg)) {
        if (cmsg->cmsg_level == SOL_IP &&
            cmsg->cmsg_type == IP_RECVERR) {
            struct sock_extended_err *err =
                (struct sock_extended_err *)CMSG_DATA(cmsg);
            /* Đọc err->ee_errno, ee_origin, ee_type, ee_code */
        }
    }
}
~~~

Ví dụ là khung minh họa cho Linux; chương trình đầy đủ cần include các header phù hợp, kiểm tra MSG_CTRUNC, xử lý EAGAIN/EWOULDBLOCK và kiểm tra kích thước control message trước khi đọc. Khi cần địa chỉ thiết bị báo lỗi, Linux cung cấp macro SO_EE_OFFENDER(err) để truy cập địa chỉ offender theo cấu trúc extended error.

Các trường thường quan tâm trong struct sock_extended_err:

| Trường | Ý nghĩa |
|---|---|
| ee_errno | Lỗi được ánh xạ thành errno |
| ee_origin | Nguồn gốc lỗi, ví dụ ICMP hoặc ICMPv6 |
| ee_type | ICMP Type hoặc ICMPv6 Type |
| ee_code | ICMP Code hoặc ICMPv6 Code |
| ee_info | Thông tin bổ sung tùy loại lỗi; có thể chứa MTU trong một số lỗi PMTU |
| ee_data | Dữ liệu bổ sung tùy loại lỗi |

Thông tin đích gốc có thể được trả qua msg_name; địa chỉ thiết bị báo lỗi có thể lấy qua SO_EE_OFFENDER. Cần phân biệt hai địa chỉ: một địa chỉ là đích của datagram gốc, địa chỉ kia là nơi phát sinh thông báo ICMP.

## 9. IPv6 dùng IPV6_RECVERR

Với UDP trên IPv6, ứng dụng có thể bật IPV6_RECVERR:

~~~c
int enabled = 1;

if (setsockopt(fd, IPPROTO_IPV6, IPV6_RECVERR,
               &enabled, sizeof(enabled)) == -1) {
    perror("setsockopt IPV6_RECVERR");
}
~~~

Sau đó, recvmsg(MSG_ERRQUEUE) có thể trả ancillary data ở mức IPPROTO_IPV6 với loại IPV6_RECVERR. Phần extended error chứa thông tin ICMPv6 như origin, type và code.

Không được diễn giải ICMPv6 Type/Code theo bảng ICMPv4. Ví dụ, ICMPv6 Packet Too Big là Type 2; ICMPv4 Fragmentation Needed là Type 3, Code 4. Cả hai đều liên quan đến khả năng truyền packet theo MTU đường đi, nhưng định dạng và quy tắc giao thức khác nhau.

Nếu ứng dụng hỗ trợ cả IPv4 và IPv6, cần xử lý hai cấp cmsg và hai bộ mã lỗi riêng. Kiểm tra họ địa chỉ của socket và metadata trả về trước khi ép kiểu sockaddr.

## 10. Path MTU Discovery và ICMP báo packet quá lớn

Một UDP datagram có thể quá lớn so với MTU của một liên kết trên đường đi. Với IPv4, router có thể cần phân mảnh packet nếu DF không được đặt. Nếu packet không thể phân mảnh, router có thể gửi ICMP Destination Unreachable, Code Fragmentation Needed. Với IPv6, router không phân mảnh packet thay cho nguồn; nếu packet quá lớn, nó gửi ICMPv6 Packet Too Big.

Các thông báo này là cơ sở cho **Path MTU Discovery (PMTUD)**. Sender dùng thông tin MTU để giảm kích thước packet IP gửi đi sao cho phù hợp với đường truyền.

Đối với UDP, ứng dụng thường phải tự chọn kích thước datagram phù hợp. Nếu datagram lớn và cần phân mảnh IP, mất một fragment có thể khiến toàn bộ datagram không thể được ghép lại. Điều này làm giảm hiệu quả và tăng xác suất mất toàn bộ thông điệp.

Khuyến nghị thực hành:

- Tránh gửi UDP datagram lớn hơn mức cần thiết.
- Ưu tiên thông điệp nhỏ, có ranh giới và kích thước phù hợp với MTU đường đi.
- Khi nhận ICMP Packet Too Big hoặc Fragmentation Needed, cập nhật kích thước gửi nếu ứng dụng có thể thích nghi.
- Nếu dùng protocol có cơ chế PMTU discovery, xử lý thông tin MTU theo đúng API và phiên bản IP.
- Không mặc định mọi ICMP báo MTU đều sẽ đến ứng dụng; firewall có thể lọc hoặc đường về có thể mất.

## 11. ICMP Time Exceeded và traceroute

Traceroute thường gửi probe với TTL (IPv4) hoặc Hop Limit (IPv6) tăng dần. Khi TTL/Hop Limit giảm về 0 tại một router, router có thể gửi ICMP Time Exceeded về nguồn. Bằng cách đo phản hồi từ các hop, công cụ ước lượng đường đi và thời gian đến từng router.

Một số chế độ traceroute dùng UDP probe đến các cổng đích cao; khi probe đến host đích mà không có dịch vụ ở cổng đó, host có thể trả Port Unreachable để báo rằng đã đến đích. Các chế độ khác dùng ICMP Echo hoặc TCP SYN probe.

Traceroute không chứng minh mọi hop trên đường đi đều chuyển tiếp dữ liệu ứng dụng theo cùng cách. Router có thể giới hạn hoặc không trả ICMP, và đường đi chiều về có thể khác chiều đi. Một hop không trả lời không nhất thiết là packet dữ liệu bị mất tại hop đó.

~~~text
Nguồn ---- UDP probe TTL=1 ----> Router 1
Nguồn <--- ICMP Time Exceeded --

Nguồn ---- UDP probe TTL=2 --------> Router 1 ----> Router 2
Nguồn <--- ICMP Time Exceeded ---------------------

Nguồn ---- UDP probe TTL=3 -----------------------> Đích
Nguồn <--- ICMP Port Unreachable ------------------
~~~

ICMP Time Exceeded là thông báo điều khiển, không phải ACK cho UDP datagram và không chứng minh ứng dụng đích đã xử lý dữ liệu.

## 12. ICMP có thể bị lọc hoặc giới hạn tốc độ

ICMP error là công cụ chẩn đoán và điều khiển quan trọng, nhưng một số firewall chặn ICMP quá rộng hoặc router giới hạn tốc độ gửi ICMP. Khi đó, ứng dụng có thể chỉ thấy timeout dù packet ban đầu gặp lỗi có thể báo được.

Một số tình huống:

- ICMP Port Unreachable bị chặn, nên ứng dụng không biết cổng UDP đích không có listener.
- ICMP Packet Too Big bị chặn, khiến PMTUD thất bại và tạo ra PMTU black hole.
- ICMP Time Exceeded bị giới hạn, khiến traceroute hiển thị các hop không phản hồi.
- ICMP error đến sau khi ứng dụng đã timeout hoặc đóng socket, nên không còn được xử lý như mong muốn.

Không nên chặn toàn bộ ICMP/ICMPv6 theo mặc định. Hãy xây dựng chính sách lọc có chọn lọc, cho phép các loại ICMP cần thiết theo kiến trúc mạng và yêu cầu bảo mật. ICMPv6 đặc biệt quan trọng với Neighbor Discovery và Path MTU Discovery; lọc quá rộng có thể làm hỏng hoạt động IPv6.

ICMP cũng có thể bị giả mạo. Ứng dụng không nên xem một ICMP error là bằng chứng xác thực rằng máy chủ đích đã gửi thông báo. Kernel thường kiểm tra thông tin packet được trích dẫn trước khi ánh xạ lỗi, nhưng ứng dụng vẫn cần xử lý lỗi như tín hiệu mạng có thể không hoàn hảo.

## 13. UDP không tự truyền lại khi nhận ICMP error

ICMP error không kích hoạt một cơ chế retransmission chuẩn trong UDP. UDP không lưu trạng thái gửi, không có sequence number ở tầng UDP và không duy trì retransmission buffer như TCP.

Nếu ứng dụng cần thử lại sau lỗi, ứng dụng phải tự quyết định:

- Có nên retry cùng đích hay không.
- Lỗi là tạm thời hay vĩnh viễn.
- Có cần chờ backoff trước khi gửi lại không.
- Có cần đổi server hoặc địa chỉ IP không.
- Có thể giảm payload hoặc thay đổi kích thước datagram không.
- Request có idempotent hay có nguy cơ xử lý hai lần.

Ví dụ, Port Unreachable thường cho thấy không có listener tại cổng đó ở thời điểm packet đến. Retry liên tục cùng IP/port thường không giúp ích nếu cấu hình dịch vụ không thay đổi. Ngược lại, lỗi do route tạm thời có thể được thử lại sau một khoảng chờ, tùy ứng dụng.

Không nên retry mọi ICMP error như nhau. Hãy phân loại theo errno, ICMP type/code, đích gốc và ngữ cảnh request.

## 14. Ví dụ xử lý lỗi theo loại

| Lỗi quan sát được | Diễn giải có thể có | Hành động ứng dụng thường cân nhắc |
|---|---|---|
| ECONNREFUSED từ UDP | Có thể là ICMP Port Unreachable cho datagram trước đó | Kiểm tra IP/port và trạng thái service; tránh retry dày liên tục |
| ENETUNREACH | Không có route phù hợp đến mạng | Kiểm tra route, VPN, interface; thử lại sau khi đường đi phục hồi |
| EHOSTUNREACH | Không thể đến host đích | Kiểm tra host, gateway, firewall và trạng thái mạng |
| EMSGSIZE | Datagram quá lớn hoặc vượt giới hạn đường truyền/socket | Giảm kích thước payload, xử lý PMTU |
| ETIMEDOUT hoặc không có phản hồi | Có thể là timeout do tầng ứng dụng hoặc nền tảng | Dùng deadline, kiểm tra capture hai đầu và retry có backoff nếu an toàn |

Các errno cụ thể và việc kernel ánh xạ ICMP thành errno nào phụ thuộc hệ điều hành, phiên bản và loại socket. Bảng này là hướng dẫn chẩn đoán, không phải bảng ánh xạ bắt buộc trên mọi nền tảng.

## 15. Đọc ICMP và UDP bằng Wireshark

Khi một UDP application báo lỗi, nên bắt cả UDP datagram gốc và ICMP error tương ứng. Một số display filter hữu ích:

~~~text
udp
icmp
icmpv6
icmp.type == 3
icmpv6.type == 1
~~~

Tên trường filter và khả năng hiển thị chi tiết phụ thuộc phiên bản Wireshark. Khi chọn một ICMP error:

1. Xem ICMP Type và Code.
2. Mở phần packet gốc được trích dẫn trong ICMP payload.
3. Kiểm tra địa chỉ IP nguồn/đích của packet gốc.
4. Kiểm tra UDP source port và destination port nếu có trong phần trích dẫn.
5. Đối chiếu timestamp với thời điểm ứng dụng gửi datagram.
6. Xác định thiết bị gửi ICMP và so sánh capture ở phía nguồn/đích nếu có thể.

Ví dụ, nếu thấy UDP từ 192.0.2.10:53000 đến 198.51.100.20:9000, sau đó ICMP Destination Unreachable Port Unreachable trích dẫn đúng packet này, có cơ sở để liên hệ lỗi với datagram gửi đến port 9000.

Nếu chỉ bắt gói ở client, không thấy ICMP có thể do thông báo bị lọc trên đường về hoặc capture bỏ lỡ packet. Nếu bắt gói ở server, kiểm tra UDP datagram có đến hay không và server có socket bind đúng địa chỉ/cổng không.

## 16. Tình huống thực tế

### Gửi UDP đến cổng không có listener

Client gửi datagram đến server port 9000. Server không có socket UDP bind cổng đó, nên hệ điều hành có thể trả ICMP Port Unreachable. Client nhận ECONNREFUSED ở thao tác socket sau đó hoặc qua error queue. Cần kiểm tra service và cấu hình port trước khi retry.

### UDP datagram vượt MTU

Ứng dụng gửi datagram lớn qua VPN. Router hoặc endpoint phát hiện packet không thể được chuyển tiếp theo MTU. Với IPv4, nguồn có thể nhận Fragmentation Needed; với IPv6, nhận Packet Too Big. Ứng dụng cần giảm kích thước payload hoặc cập nhật PMTU để tránh lặp lại packet quá lớn.

### Firewall drop ICMP

UDP packet đến một mạng đích nhưng bị firewall chặn. Firewall không gửi ICMP error hoặc chặn cả ICMP trả về. Ứng dụng chỉ thấy timeout. Packet capture ở hai phía và log firewall giúp phân biệt drop chính sách với server không có listener.

### Một ứng dụng gửi UDP đến nhiều server

Một socket không connect gửi đến nhiều địa chỉ bằng sendto(). Một ICMP error quay về có thể liên quan đến một đích cụ thể. Nếu chỉ đọc errno chung mà không giữ thông tin destination và thời điểm gửi, ứng dụng có thể gán nhầm lỗi cho request khác. Linux IP_RECVERR cùng recvmsg(MSG_ERRQUEUE) giúp lấy metadata đích gốc và ICMP error.

### Traceroute không hiện một hop

Router trung gian chuyển tiếp UDP probe nhưng không gửi hoặc giới hạn ICMP Time Exceeded. Traceroute hiển thị dấu sao ở hop đó, nhưng các hop sau vẫn phản hồi. Điều này không tự chứng minh router đã drop traffic ứng dụng.

## 17. Những hiểu lầm thường gặp

- **UDP luôn im lặng khi đích không nhận được packet:** không hoàn toàn đúng. IP stack có thể gửi ICMP error, nhưng thông báo không được bảo đảm đến ứng dụng.
- **ICMP Port Unreachable là ACK của UDP:** không đúng. Đây là thông báo lỗi ở tầng Internet, không phải xác nhận payload đã được ứng dụng nhận.
- **sendto() thành công nghĩa là server đã nhận datagram:** không đúng. Nó thường chỉ xác nhận kernel cục bộ chấp nhận dữ liệu để gửi.
- **Mọi hệ điều hành giao lỗi UDP giống Linux:** không đúng. Cách báo lỗi bất đồng bộ và error queue khác nhau theo nền tảng.
- **Không nhận ICMP nghĩa là port đang mở:** không đúng. ICMP có thể bị lọc, giới hạn tốc độ hoặc mất trên đường về.
- **ICMP error tự làm UDP truyền lại:** không đúng. UDP không có cơ chế retransmission chuẩn; ứng dụng phải tự quyết định.
- **Connected UDP có handshake:** không đúng. connect() trên UDP chỉ gắn peer mặc định ở socket API.
- **Có thể chặn toàn bộ ICMP mà không ảnh hưởng mạng:** không đúng. PMTUD và các chức năng IPv6 phụ thuộc vào một số ICMP message.
- **ICMP error xác thực danh tính server:** không đúng. ICMP có thể bị giả mạo và cần được xem như tín hiệu mạng, không phải bằng chứng xác thực ứng dụng.

## 18. Ghi nhớ

- ICMP và ICMPv6 báo lỗi ở tầng Internet; kernel có thể ánh xạ lỗi về UDP socket phù hợp.
- ICMP error thường trích dẫn packet gốc để nguồn nhận diện IP và UDP tuple gây lỗi.
- IPv4 Port Unreachable thường là Type 3, Code 3; IPv6 Port Unreachable là Type 1, Code 4.
- Fragmentation Needed của IPv4 và Packet Too Big của IPv6 cung cấp thông tin quan trọng cho Path MTU Discovery.
- UDP không có handshake, ACK hay retransmission mặc định. ICMP error không biến UDP thành giao thức tin cậy.
- ICMP error có thể đến bất đồng bộ sau sendto(); một syscall sau đó có thể nhận lỗi của datagram trước.
- SO_ERROR cho biết lỗi đang chờ; Linux IP_RECVERR/IPV6_RECVERR cùng recvmsg(MSG_ERRQUEUE) cung cấp metadata chi tiết hơn.
- Connected UDP gắn peer mặc định nhưng không thực hiện bắt tay mạng; unconnected UDP có thể gửi đến nhiều đích và cần tương quan lỗi cẩn thận.
- ICMP có thể bị lọc, giới hạn tốc độ hoặc giả mạo. Không nhận được ICMP không chứng minh packet thành công.
- Ứng dụng phải phân loại lỗi, đặt deadline và quyết định retry/backoff, đổi đích hoặc giảm payload theo ngữ nghĩa của từng lỗi.

Khi UDP application gặp timeout hoặc socket error, hãy đối chiếu ICMP Type/Code với packet gốc được trích dẫn, xác định lỗi được ánh xạ về socket nào và kiểm tra cách hệ điều hành chuyển lỗi lên ứng dụng. Việc phân biệt ICMP error với ACK ứng dụng giúp xử lý đúng Port Unreachable, lỗi route, MTU và các trường hợp mạng im lặng.
