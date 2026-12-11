# Datagram lớn hơn bộ đệm đọc và nguy cơ bị cắt

UDP giữ ranh giới datagram: mỗi lần gửi tạo ra một đơn vị dữ liệu độc lập ở tầng UDP. Ở phía nhận, một lần đọc socket lấy một datagram từ hàng đợi. Nếu bộ đệm mà ứng dụng cung cấp nhỏ hơn datagram, phần dữ liệu vượt quá có thể bị cắt bỏ. Phần còn thiếu không được trả lại trong lần đọc kế tiếp; lần đọc tiếp theo nhận datagram kế tiếp trong hàng đợi.

Đây là một lỗi dễ bỏ sót vì ứng dụng vẫn có thể nhận được một phần dữ liệu và xử lý như thể thông điệp đã hoàn chỉnh. Hậu quả có thể là thông điệp bị parse sai, thiếu trường ở cuối, checksum hoặc chữ ký ứng dụng không khớp, hay dữ liệu bị diễn giải sai.

Cần phân biệt ba tình huống:

- **Truncation ở API nhận:** datagram đã đến socket, nhưng buffer của lần gọi recv quá nhỏ nên chỉ phần đầu được sao chép cho ứng dụng.
- **Receive-queue overflow:** kernel không còn chỗ trong hàng đợi socket để giữ datagram mới, nên datagram có thể bị loại bỏ trước khi ứng dụng đọc.
- **IP fragmentation/reassembly failure:** IP packet bị phân mảnh trên đường truyền và thiếu fragment; IP không tái lắp được packet nên UDP không nhận được datagram.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này giải thích cách UDP xử lý datagram lớn hơn buffer, cách nhận biết và xử lý cờ truncation, sự khác nhau giữa buffer của một lần đọc và socket receive buffer, cùng cách thiết kế kích thước thông điệp an toàn. Sau bài học, bạn có thể chọn buffer phù hợp, viết code nhận có kiểm tra truncation trên Linux/Unix và Windows, và chẩn đoán sự cố bằng Wireshark cùng thống kê hệ điều hành.

## 1. UDP bảo toàn ranh giới datagram

TCP cung cấp một luồng byte. Một lần gọi read() có thể trả về một phần dữ liệu, nhiều phần dữ liệu gộp lại hoặc ít byte hơn số lượng ứng dụng yêu cầu. Ứng dụng phải tự xác định ranh giới thông điệp.

UDP hoạt động khác: mỗi datagram là một đơn vị độc lập. Nếu máy gửi gọi sendto() ba lần để gửi ba datagram, máy nhận sẽ nhận từng datagram riêng biệt qua các lần đọc socket tương ứng, miễn là chúng đến và được xếp hàng thành công.

~~~text
Máy gửi:
sendto("HELLO")
sendto("WORLD")
sendto("BYE")
     |
     v
UDP datagram riêng biệt
     |
     v
Máy nhận:
recvfrom() -> "HELLO"
recvfrom() -> "WORLD"
recvfrom() -> "BYE"
~~~

Ranh giới datagram được bảo toàn, nhưng UDP không bảo đảm datagram sẽ đến, đến đúng thứ tự hoặc chỉ đến một lần. Nếu một datagram bị cắt ở buffer ứng dụng, lần recv tiếp theo không tiếp tục đọc phần còn lại của datagram đó.

## 2. Điều gì xảy ra khi buffer nhỏ hơn datagram?

Giả sử máy gửi phát một datagram có 2000 byte payload, nhưng ứng dụng nhận chỉ cung cấp buffer 1200 byte:

~~~text
Datagram UDP đến socket:
+----------------------------------------------------------+
|                 2000 byte payload                       |
+----------------------------------------------------------+

Buffer ứng dụng:
+----------------------------------+
|        1200 byte                 |
+----------------------------------+

Kết quả:
+----------------------------------+-----------------------+
| 1200 byte được sao chép          | 800 byte bị loại bỏ   |
+----------------------------------+-----------------------+
~~~

Trên các API datagram phổ biến, datagram được lấy khỏi hàng đợi như một đơn vị. Khi buffer không đủ, phần vượt quá bị loại bỏ. Ứng dụng không thể gọi recv() lần nữa để lấy 800 byte còn thiếu vì chúng không còn là một datagram đang chờ; lần đọc sau sẽ lấy datagram tiếp theo.

Tùy hệ điều hành và API:

- POSIX cung cấp cờ `MSG_TRUNC` trong `msg_flags` của `recvmsg()` để báo rằng datagram đã bị cắt do buffer không đủ.
- Trên Linux, `recvmsg()` với cờ `MSG_TRUNC` đầu vào có thể trả về độ dài thực của datagram thay vì chỉ số byte được sao chép; hành vi này là đặc thù triển khai, cần kiểm tra tài liệu nền tảng.
- Trên Windows Winsock, `recvfrom()` thường báo `SOCKET_ERROR` với `WSAEMSGSIZE` khi datagram lớn hơn buffer; phần dư bị mất.
- Một số wrapper hoặc ngôn ngữ lập trình có thể biểu diễn truncation khác nhau. Ứng dụng cần đọc tài liệu API cụ thể, không giả định mọi nền tảng trả cùng một giá trị.

Điểm quan trọng là phải phát hiện truncation trước khi parse payload như một thông điệp hoàn chỉnh. Nếu không có cờ hoặc lỗi được kiểm tra, ứng dụng có thể xử lý dữ liệu không đầy đủ mà không biết.

## 3. Truncation khác với mất toàn bộ datagram

Một datagram có thể không đến được ứng dụng vì nhiều nguyên nhân. Phân biệt chúng giúp chọn đúng nơi điều tra:

| Tình huống | Datagram đã đến IP/UDP của máy nhận? | Ứng dụng nhận được gì? | Phần dữ liệu bị thiếu ở đâu? |
|---|---|---|---|
| Buffer đọc quá nhỏ | Có, socket đã lấy datagram | Một phần payload hoặc lỗi truncation tùy API | Bị bỏ ở thao tác nhận socket |
| Socket receive queue đầy | Có thể đến giao diện/IP nhưng không được xếp hàng | Không nhận datagram đó | Kernel loại bỏ trước khi ứng dụng đọc |
| IP fragment bị mất | Không có IP packet hoàn chỉnh để giao lên UDP | Không nhận datagram | IP không tái lắp được packet |
| Firewall/NAT loại bỏ packet | Có thể không đến host/socket | Không nhận datagram | Thiết bị trung gian loại bỏ |
| Ứng dụng không gọi recv kịp | Datagram có thể được xếp hàng rồi bị overflow | Có thể nhận một số datagram, mất số khác | Hàng đợi socket đầy theo thời gian |

Truncation xảy ra sau khi datagram đã đến socket và ứng dụng cung cấp buffer nhỏ. Receive-queue overflow xảy ra trước đó: kernel không giữ được datagram trong hàng đợi. Hai lỗi này có triệu chứng khác nhau và cần cách đo khác nhau.

## 4. Buffer của lần đọc và SO_RCVBUF không giống nhau

Có hai loại kích thước buffer thường bị nhầm:

- **Application receive buffer:** vùng nhớ mà ứng dụng truyền vào một lần gọi recvfrom(), recvmsg() hoặc API tương đương. Kích thước này giới hạn số byte được sao chép cho một datagram trong lần đọc đó.
- **Socket receive buffer (SO_RCVBUF):** dung lượng hàng đợi kernel dùng để giữ các datagram đã đến trong khi ứng dụng chưa đọc. Nó ảnh hưởng số lượng/tổng dữ liệu có thể chờ, không tự động làm buffer của lần recv lớn hơn.

Ví dụ, socket có SO_RCVBUF lớn nhưng ứng dụng vẫn gọi recvfrom() với buffer 512 byte. Datagram 1400 byte vẫn có nguy cơ bị cắt ở lần đọc đó. Ngược lại, ứng dụng có buffer 9000 byte nhưng socket receive queue quá nhỏ hoặc ứng dụng đọc quá chậm thì datagram vẫn có thể bị kernel loại trước khi ứng dụng lấy ra.

~~~text
Mạng
 |
 v
IP/UDP
 |
 v
Socket receive queue (SO_RCVBUF)
 |   Có thể overflow nếu ứng dụng đọc chậm
 v
recvfrom(buffer, length)
 |   Có thể truncation nếu length nhỏ hơn datagram
 v
Ứng dụng parse payload
~~~

Tăng SO_RCVBUF có thể giảm nguy cơ overflow khi ứng dụng có những khoảng thời gian đọc chậm. Nó không phải cách sửa trực tiếp cho buffer nhận mỗi datagram quá nhỏ. Muốn tránh truncation, cần cấp buffer phù hợp hoặc dùng API cho phép phát hiện và xử lý datagram quá lớn.

## 5. Cách chọn kích thước buffer

Không có một kích thước duy nhất phù hợp với mọi giao thức UDP. Hãy bắt đầu từ giới hạn thông điệp của giao thức ứng dụng:

1. Xác định payload lớn nhất mà giao thức cho phép.
2. Xác định UDP Length và các phần header không nằm trong buffer ứng dụng.
3. Cấp buffer đủ chứa payload tối đa, hoặc dùng API có thể phát hiện truncation rồi xử lý lỗi.
4. Nếu datagram có kích thước thay đổi lớn, đặt giới hạn tối đa hợp lý và cấp phát theo giới hạn đó.
5. Kiểm tra kích thước thực tế bằng packet capture và log ứng dụng.

UDP Length bao gồm UDP header 8 byte và dữ liệu UDP. Buffer nhận của ứng dụng thường chứa payload UDP, không chứa UDP header do kernel đã xử lý header trước khi giao payload cho socket.

Ví dụ, nếu giao thức ứng dụng cho phép payload tối đa 4096 byte, buffer nhận phải có ít nhất 4096 byte. Nếu buffer chỉ 4000 byte, một thông điệp hợp lệ dài 4096 byte vẫn có thể bị cắt.

Về mặt giao thức, UDP Length là trường 16 bit. Tuy nhiên, giới hạn datagram thực tế còn phụ thuộc IP version, header IP, đường truyền và khả năng phân mảnh/tái lắp. Với IPv4 không có IP options, payload UDP tối đa về mặt độ dài IP là 65507 byte; với IPv6 không có extension header và không dùng jumbogram, UDP payload tối đa thông thường là 65527 byte. Đây là giới hạn lý thuyết, không phải kích thước khuyến nghị cho mọi đường mạng.

Datagram rất lớn có thể bị IP fragmentation khi vượt MTU. Mất một fragment làm mất toàn bộ IP datagram sau khi hết thời gian tái lắp. Vì vậy, chọn buffer đủ lớn không giải quyết được mọi rủi ro khi gửi datagram lớn qua mạng.

## 6. Phát hiện truncation bằng recvmsg() trên POSIX

Trên Unix-like systems, `recvmsg()` cung cấp cấu trúc `msghdr` có trường `msg_flags`. Khi datagram lớn hơn vùng buffer được cung cấp, cờ `MSG_TRUNC` có thể được đặt để ứng dụng biết dữ liệu đã bị cắt.

Ví dụ C:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/uio.h>
#include <stdio.h>
#include <errno.h>

int receive_one_datagram(int fd) {
    char buffer[1200];
    struct iovec iov;
    struct msghdr msg;

    iov.iov_base = buffer;
    iov.iov_len = sizeof(buffer);

    msg.msg_name = NULL;
    msg.msg_namelen = 0;
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;
    msg.msg_control = NULL;
    msg.msg_controllen = 0;
    msg.msg_flags = 0;

    ssize_t n = recvmsg(fd, &msg, 0);
    if (n < 0) {
        perror("recvmsg");
        return -1;
    }

    if (msg.msg_flags & MSG_TRUNC) {
        fprintf(stderr, "UDP datagram truncated; copied bytes=%zd\n", n);
        return -2;
    }

    printf("Received complete datagram: %zd bytes\n", n);
    /* Chỉ parse buffer sau khi đã xác nhận không bị truncation. */
    return 0;
}
~~~

Ví dụ trên dùng cờ đầu ra `msg_flags` để phát hiện truncation. Giá trị `n` và cách báo độ dài gốc có thể khác khi dùng cờ đầu vào `MSG_TRUNC` trên Linux. Nếu cần lấy chính xác độ dài datagram mà không sao chép toàn bộ, hãy kiểm tra tài liệu của hệ điều hành và API đang dùng; không dựa vào hành vi Linux-specific trong mã đa nền tảng.

Nếu `MSG_TRUNC` được đặt, ứng dụng nên từ chối datagram hoặc ghi nhận lỗi. Không nên parse phần đầu như thể đó là thông điệp đầy đủ, trừ khi giao thức ứng dụng định nghĩa rõ cách xử lý phần dữ liệu có thể thiếu.

## 7. Xử lý truncation bằng Winsock trên Windows

Trên Windows, `recvfrom()` nhận buffer có độ dài do ứng dụng cung cấp. Nếu datagram lớn hơn buffer, Winsock thường trả `SOCKET_ERROR` và `WSAGetLastError()` trả `WSAEMSGSIZE`. Phần vượt quá bị loại bỏ; lần gọi tiếp theo nhận datagram tiếp theo.

Ví dụ C:

~~~c
#include <winsock2.h>
#include <stdio.h>

int receive_one_datagram(SOCKET s) {
    char buffer[1200];
    struct sockaddr_storage peer;
    int peer_len = sizeof(peer);

    int n = recvfrom(s, buffer, sizeof(buffer), 0,
                     (struct sockaddr *)&peer, &peer_len);

    if (n == SOCKET_ERROR) {
        int err = WSAGetLastError();
        if (err == WSAEMSGSIZE) {
            fprintf(stderr, "UDP datagram exceeded receive buffer\n");
            return -2;
        }
        fprintf(stderr, "recvfrom failed: %d\n", err);
        return -1;
    }

    printf("Received complete datagram: %d bytes\n", n);
    /* Chỉ parse khi đã nhận thành công và biết datagram không bị cắt. */
    return 0;
}
~~~

Đoạn mã cần được gọi sau khi Winsock đã khởi tạo và socket đã được bind hoặc cấu hình phù hợp. Trong ứng dụng thực tế, cần xử lý lỗi theo từng mã WSA, giải phóng tài nguyên và ghi lại địa chỉ peer khi cần.

## 8. Datagram rỗng không phải EOF

UDP cho phép datagram có payload dài 0 byte. Một lần recvfrom() trả về 0 trên socket UDP có thể có nghĩa ứng dụng đã nhận một datagram rỗng; nó không biểu thị peer đã đóng kết nối như EOF của TCP.

Đây là khác biệt quan trọng khi dùng API chung cho TCP và UDP:

| Kết quả đọc | TCP stream | UDP datagram |
|---|---|---|
| Trả về số byte dương | Có dữ liệu luồng | Payload datagram có dữ liệu |
| Trả về 0 | Thường là EOF khi peer đóng chiều gửi có trật tự | Có thể là một datagram rỗng hợp lệ |
| Lỗi buffer quá nhỏ | Stream thường tiếp tục đọc byte còn lại trong lần sau | Datagram bị cắt; phần dư không còn để đọc tiếp |

Nếu ứng dụng dùng cùng một abstraction cho TCP và UDP, cần giữ nguyên ngữ nghĩa của transport. Không được xử lý recvfrom() trả 0 trên UDP như dấu hiệu kết thúc phiên TCP.

## 9. MSG_PEEK không khôi phục phần datagram đã bị cắt

Một số API hỗ trợ `MSG_PEEK` để xem dữ liệu mà không lấy nó khỏi hàng đợi. Với UDP, peek cho phép ứng dụng quan sát datagram kế tiếp mà chưa tiêu thụ nó. Tuy nhiên, nếu buffer peek nhỏ hơn datagram, việc peek vẫn có thể chỉ quan sát được một phần hoặc báo truncation tùy API.

`MSG_PEEK` không chia datagram thành nhiều phần để đọc lần lượt. Nó cũng không biến một lần recv nhỏ thành cơ chế stream. Nếu cần biết độ dài trước khi cấp buffer, có thể dùng API hoặc ioctl đặc thù của nền tảng để truy vấn kích thước datagram kế tiếp, nhưng cần chú ý race condition nếu có nhiều thread cùng đọc socket.

Thiết kế đơn giản và dễ kiểm soát hơn thường là:

- Chọn giới hạn payload tối đa của giao thức.
- Cấp buffer đủ lớn cho giới hạn đó.
- Kiểm tra truncation ở mỗi lần nhận.
- Từ chối datagram vượt giới hạn và ghi log phù hợp.

## 10. Nếu thông điệp ứng dụng lớn hơn một datagram?

Nếu ứng dụng cần truyền dữ liệu lớn hơn kích thước datagram thực tế phù hợp với đường mạng, hãy chia dữ liệu ở tầng ứng dụng thành các đơn vị nhỏ hơn. Mỗi đơn vị nên có thông tin giúp tái lắp và phát hiện thiếu dữ liệu, chẳng hạn:

- Message ID để nhận diện thông điệp tổng thể.
- Fragment index hoặc byte offset để xác định vị trí phần dữ liệu.
- Tổng số fragment hoặc tổng độ dài thông điệp.
- Giới hạn kích thước và số fragment để tránh tiêu thụ bộ nhớ không giới hạn.
- Timeout tái lắp để giải phóng trạng thái khi thiếu fragment.
- Cơ chế phát hiện trùng lặp và kiểm tra tính toàn vẹn.

~~~text
Thông điệp ứng dụng lớn
          |
          v
Chia thành các datagram nhỏ
  +--------------------------+
  | Message ID | Part 1      |
  +--------------------------+
  | Message ID | Part 2      |
  +--------------------------+
  | Message ID | Part 3      |
  +--------------------------+
          |
          v
Máy nhận kiểm tra đủ phần rồi tái lắp
~~~

UDP không tự cung cấp retransmission hay tái lắp fragment ở tầng ứng dụng. Nếu một phần bị mất, ứng dụng cần quyết định bỏ toàn bộ thông điệp, yêu cầu gửi lại, hoặc chấp nhận dữ liệu không hoàn chỉnh tùy mục tiêu. Việc tự thêm reliability phải đi kèm flow control và congestion control phù hợp; không nên gửi lại vô hạn.

Nếu giao thức không cần tự xây dựng những cơ chế này, cân nhắc dùng TCP hoặc một giao thức cấp cao hơn đã giải quyết framing, reliability và congestion control.

## 11. Truncation, IP fragmentation và PMTU

Datagram lớn có thể gây vấn đề ở cả tầng IP và tầng ứng dụng, nhưng hai vấn đề xảy ra ở vị trí khác nhau:

**IP fragmentation:** IP packet lớn hơn MTU có thể bị phân mảnh theo quy tắc IPv4 hoặc nguồn IPv6. IP ở máy nhận phải có đủ fragment để tái lắp trước khi giao UDP datagram lên socket. Nếu thiếu fragment, ứng dụng không nhận được datagram.

**Application buffer truncation:** IP packet đã đến, IP đã tái lắp và UDP đã chuyển datagram vào socket. Khi ứng dụng gọi recv với buffer nhỏ hơn payload, API chỉ sao chép phần vừa buffer và báo truncation theo cơ chế nền tảng.

~~~text
Đường mạng
  |
  v
IP nhận và tái lắp packet
  |  Thiếu fragment -> không có UDP datagram hoàn chỉnh
  v
UDP socket receive queue
  |  Queue đầy -> kernel có thể drop datagram
  v
Ứng dụng recv(buffer)
  |  Buffer nhỏ -> datagram bị truncation
  v
Ứng dụng parse payload
~~~

Giảm kích thước datagram theo Path MTU có thể tránh một số trường hợp IP fragmentation. Tuy nhiên, ngay cả datagram không phân mảnh vẫn có thể bị cắt nếu buffer ứng dụng nhỏ hơn payload. Ngược lại, buffer ứng dụng đủ lớn không bảo đảm packet sẽ đến được nếu fragment bị mất trên đường.

## 12. Receive queue overflow: khi ứng dụng đọc không kịp

Socket receive buffer là hàng đợi kernel giữ datagram đã đến trong lúc ứng dụng chưa gọi recv. Nếu datagram đến nhanh hơn tốc độ ứng dụng đọc, hàng đợi có thể đầy. Khi đó, kernel có thể loại bỏ datagram mới và tăng bộ đếm lỗi liên quan.

Các dấu hiệu thường gặp:

- Ứng dụng không báo `MSG_TRUNC` hoặc `WSAEMSGSIZE`, nhưng vẫn thiếu một số datagram.
- Packet capture ở giao diện máy nhận thấy datagram đến, nhưng ứng dụng không nhận được tất cả.
- Bộ đếm `UdpRcvbufErrors` hoặc thống kê receive buffer tăng trên Linux.
- Tăng tốc độ đọc, giảm tải xử lý hoặc điều chỉnh SO_RCVBUF làm thay đổi tỷ lệ mất datagram.

Tăng SO_RCVBUF có thể giúp hấp thụ burst ngắn, nhưng không giải quyết được tình trạng ứng dụng xử lý chậm kéo dài. Cần xem cả tốc độ datagram đến, thời gian xử lý mỗi thông điệp, số worker và kích thước hàng đợi.

## 13. Giám sát và chẩn đoán trên Linux

Các lệnh sau giúp phân biệt socket, hàng đợi và thống kê UDP:

~~~bash
# Xem UDP socket và hàng đợi bộ nhớ
sudo ss -u -a -m -n

# Xem thống kê UDP
netstat -su

# Xem các bộ đếm UDP quan trọng (nếu nstat có sẵn)
nstat -az | grep -E 'UdpInErrors|UdpRcvbufErrors|UdpInCsumErrors|UdpNoPorts'
~~~

`ss -m` hiển thị thông tin bộ nhớ socket; ý nghĩa và tên trường phụ thuộc phiên bản iproute2/kernel. `netstat -su` hoặc `nstat` có thể cho thấy datagram nhận, lỗi checksum, lỗi receive buffer hoặc datagram không có port đích. Bộ đếm hệ thống thường tổng hợp nhiều socket, vì vậy hãy kết hợp với PID, log và packet capture.

Để xác nhận datagram trên giao diện:

~~~bash
# Bắt UDP tới một port dịch vụ
sudo tcpdump -ni any -s 0 'udp port 5353'

# Lưu capture để phân tích chi tiết
sudo tcpdump -ni any -s 0 -w udp-receive.pcap 'udp port 5353'
~~~

Nếu packet capture có UDP datagram dài hơn buffer ứng dụng nhưng socket không báo truncation vì ứng dụng không kiểm tra cờ, cần sửa đường nhận. Nếu capture cho thấy datagram đến nhưng bộ đếm receive-buffer error tăng, hãy điều tra queue overflow.

## 14. Kiểm tra trên Windows

PowerShell có thể xác nhận endpoint UDP và PID:

~~~powershell
# Xem UDP endpoint theo local port
Get-NetUDPEndpoint -LocalPort 5353 |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Tra tiến trình sở hữu socket
Get-Process -Id 1234

# Xem thống kê giao thức UDP
netstat -s -p udp
~~~

Winsock báo `WSAEMSGSIZE` khi datagram lớn hơn buffer của `recvfrom()`. Ghi log mã lỗi này riêng với timeout hoặc lỗi socket khác để có thể phân biệt truncation với mất datagram.

Để xem packet đến máy, dùng Wireshark hoặc pktmon. So sánh UDP Length trong packet với kích thước buffer ứng dụng và kiểm tra log nhận. Endpoint tồn tại chỉ chứng minh socket đã bind; nó không chứng minh ứng dụng đã đọc hoặc xử lý mọi datagram.

## 15. Phân tích bằng Wireshark

Các display filter hữu ích:

~~~text
# UDP traffic
udp

# Datagram có UDP Length lớn hơn 1200 byte
udp.length > 1200

# UDP source/destination port 5353
udp.port == 5353

# IPv4 fragment: More Fragments hoặc fragment offset khác 0
ip.flags.mf == 1 || ip.frag_offset > 0

# ICMP báo lỗi liên quan đến packet
icmp
~~~

Khi phân tích:

1. Chọn đúng luồng UDP theo địa chỉ IP và port.
2. Xem UDP Length; nhớ giá trị này bao gồm 8 byte UDP header.
3. Trừ 8 byte để tính payload UDP mà socket thường giao cho ứng dụng.
4. So sánh payload với kích thước buffer mà ứng dụng truyền vào recv.
5. Kiểm tra ứng dụng có báo cờ `MSG_TRUNC` hoặc lỗi `WSAEMSGSIZE` không.
6. Xem có IP fragmentation và dấu hiệu thiếu fragment hay không.
7. Đối chiếu bộ đếm receive queue để phát hiện kernel drop.

Packet capture tại giao diện thường cho thấy packet trước khi nó được giao vào socket. Nó không trực tiếp cho biết ứng dụng đã cấp buffer bao nhiêu byte hoặc có parse payload thành công hay không. Cần ghép capture với log và cấu hình ứng dụng.

## 16. Ví dụ: parser nhận thiếu trường cuối

Một dịch vụ telemetry nhận datagram có payload 1800 byte. Ứng dụng dùng buffer cố định 1024 byte và parse payload như một bản ghi hoàn chỉnh. Một số bản ghi có trường checksum và chữ ký ở cuối, nằm ngoài 1024 byte.

Hậu quả có thể là:

- Parser báo thiếu trường hoặc dữ liệu không hợp lệ.
- Nếu parser không kiểm tra độ dài, có thể dùng dữ liệu chưa đầy đủ và đưa ra kết quả sai.
- Ứng dụng có thể ghi nhận lỗi như lỗi định dạng, khiến nguyên nhân buffer truncation khó nhận ra.
- Lần recv kế tiếp lấy datagram tiếp theo; phần 776 byte bị thiếu của bản ghi trước không còn để đọc.

Cách xử lý:

1. Xác định kích thước payload tối đa trong giao thức telemetry.
2. Tăng buffer để chứa trọn thông điệp hợp lệ, hoặc dùng API phát hiện truncation.
3. Nếu thông điệp vượt giới hạn, từ chối rõ ràng và ghi log độ dài.
4. Nếu cần truyền dữ liệu lớn, thiết kế phân mảnh ở tầng ứng dụng với ID, offset, giới hạn và timeout tái lắp.
5. Kiểm tra packet capture để xác nhận datagram thực tế và kiểm thử trường hợp lớn nhất.

## 17. Những nhầm lẫn thường gặp

- **UDP không trả phần còn lại ở lần recv tiếp theo.** Mỗi datagram là một đơn vị; phần vượt buffer bị loại bỏ khi truncation xảy ra.
- **Buffer của recv không phải SO_RCVBUF.** Một cái giới hạn số byte sao chép cho một datagram; cái kia là hàng đợi kernel.
- **Truncation không giống packet loss.** Truncation xảy ra khi ứng dụng đọc datagram đã đến bằng buffer quá nhỏ.
- **Receive-queue overflow khác truncation.** Kernel có thể drop datagram trước khi ứng dụng gọi recv.
- **IP fragmentation failure xảy ra trước UDP.** Thiếu fragment khiến IP không giao datagram hoàn chỉnh lên socket.
- **recvfrom() trả 0 trên UDP không phải EOF.** Nó có thể biểu thị datagram rỗng hợp lệ.
- **MSG_PEEK không cho phép đọc datagram thành nhiều phần.** Nó chỉ xem dữ liệu mà chưa tiêu thụ datagram.
- **Tăng SO_RCVBUF không tự sửa buffer nhận quá nhỏ.** Cần điều chỉnh kích thước buffer của từng lần đọc hoặc dùng API phát hiện truncation.
- **Một datagram lớn không luôn tốt hơn nhiều datagram nhỏ.** Cần cân nhắc MTU, fragmentation, giới hạn giao thức và chi phí tái lắp.

## Tự kiểm tra

1. Một datagram có payload 1800 byte được nhận bằng buffer 1200 byte. Vì sao lần recv tiếp theo không trả 600 byte còn lại?
2. `SO_RCVBUF` và buffer truyền vào `recvfrom()` giới hạn hai điều gì khác nhau?
3. Trên POSIX, cờ nào trong `msg_flags` giúp nhận biết datagram bị cắt khi dùng `recvmsg()`?
4. Trên Windows Winsock, lỗi nào thường báo datagram lớn hơn buffer `recvfrom()`?
5. Một datagram không bị truncation ở API nhưng vẫn mất trước khi ứng dụng đọc. Hãy nêu một nguyên nhân ở kernel và một nguyên nhân ở tầng IP.
6. Vì sao `recvfrom()` trả 0 trên UDP không nên được xử lý như EOF của TCP?

**Gợi ý trả lời:** (1) UDP giữ ranh giới datagram; phần dư đã bị loại bỏ khi lần nhận lấy datagram ra khỏi hàng đợi. (2) SO_RCVBUF là dung lượng hàng đợi kernel; buffer recv là vùng nhớ ứng dụng cấp cho một lần nhận. (3) MSG_TRUNC. (4) WSAEMSGSIZE. (5) Kernel receive queue overflow hoặc IP không tái lắp được datagram do thiếu fragment. (6) UDP cho phép payload rỗng; trả về 0 có thể là một datagram rỗng hợp lệ, còn EOF là ngữ nghĩa của luồng TCP đã đóng chiều gửi.
