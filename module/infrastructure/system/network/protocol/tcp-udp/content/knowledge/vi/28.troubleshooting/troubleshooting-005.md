# Broken Pipe, EOF và ghi vào kết nối đã đóng

Khi lập trình TCP, hai biểu hiện thường bị nhầm lẫn là **EOF khi đọc** và **Broken Pipe khi ghi**. EOF thường có nghĩa peer đã đóng chiều gửi của luồng một cách có trật tự: ứng dụng nhận đọc hết dữ liệu đang chờ rồi nhận trạng thái kết thúc luồng. Broken Pipe là lỗi ở chiều ghi: chương trình cố gửi dữ liệu qua một socket mà phía nhận không còn tiếp nhận dữ liệu, hoặc kết nối đã bị đóng/reset theo cách khiến thao tác ghi thất bại.

Hai tình huống có liên quan đến vòng đời kết nối TCP nhưng không đồng nghĩa. TCP hỗ trợ **half-close**, vì vậy một phía có thể ngừng gửi mà vẫn tiếp tục nhận. Một ứng dụng có thể đọc EOF rồi vẫn được phép gửi phản hồi cuối cùng nếu giao thức cho phép. Ngược lại, một lần send thành công chỉ cho biết dữ liệu đã được chấp nhận ở phía local; lỗi do peer đóng kết nối có thể xuất hiện ở lần ghi sau.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, chương **Xử lý sự cố**. Nội dung giúp hiểu FIN/RST, phân biệt lỗi đọc và ghi, xử lý EPIPE/BrokenPipeError, dùng shutdown() và close() đúng cách, đồng thời chẩn đoán bằng log và packet capture.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt EOF ở chiều đọc với Broken Pipe ở chiều ghi.
- Giải thích FIN, RST và trạng thái half-close của TCP.
- Hiểu vì sao một lần ghi có thể thành công dù peer đã bắt đầu đóng kết nối.
- Phân biệt shutdown() với close() và vai trò của SO_LINGER.
- Xử lý EPIPE, SIGPIPE, BrokenPipeError và EOF trong các ứng dụng.
- Thiết kế giao thức đóng kết nối có thứ tự, timeout và phản hồi cuối.
- Dùng Wireshark, tcpdump và log ứng dụng để tìm nguyên nhân.
- Tránh retry mù quáng hoặc tiếp tục ghi dữ liệu vào socket đã hỏng.

## 1. EOF và Broken Pipe thuộc hai chiều khác nhau

TCP là một luồng byte hai chiều. Mỗi chiều có thể được đóng độc lập:

- **Chiều đọc:** ứng dụng nhận dữ liệu từ peer.
- **Chiều ghi:** ứng dụng gửi dữ liệu đến peer.

EOF là trạng thái mà ứng dụng quan sát ở chiều đọc. Broken Pipe là lỗi khi ứng dụng ghi vào một kết nối mà phía nhận không còn tiếp nhận dữ liệu.

| Biểu hiện | Thao tác | Ý nghĩa thường gặp |
|---|---|---|
| EOF | recv() trả về 0 byte | Peer đã kết thúc chiều gửi một cách có trật tự và dữ liệu đã đọc hết |
| Broken Pipe / EPIPE | send() hoặc write() thất bại | Chiều gửi không còn có thể chuyển dữ liệu đến peer |
| Connection reset / ECONNRESET | Đọc hoặc ghi thất bại | TCP stack nhận RST hoặc kết nối bị reset |
| Would block / EAGAIN | Socket non-blocking | Tạm thời chưa thể đọc/ghi; không có nghĩa peer đã đóng |
| Timeout | I/O chờ quá thời hạn | Chưa có bằng chứng trực tiếp rằng peer đã đóng |

Tên exception và mã lỗi cụ thể phụ thuộc hệ điều hành, runtime và API. Trên Unix-like systems, lỗi ghi phổ biến là EPIPE; Python thường hiển thị BrokenPipeError. Một số tình huống có thể trả về ECONNRESET thay vì EPIPE.

### EOF không phải một packet riêng

EOF là kết quả ở API socket, không phải một byte đặc biệt được gửi qua mạng. TCP báo kết thúc chiều gửi bằng FIN. Khi TCP stack phía nhận đã giao hết dữ liệu trước FIN cho ứng dụng, lần đọc tiếp theo trả về 0 byte (hoặc chuỗi byte rỗng trong Python).

Nếu ứng dụng gọi recv với buffer đủ lớn và nhận dữ liệu trước FIN, nó có thể nhận dữ liệu trước; chỉ lần đọc tiếp theo mới quan sát EOF. Nếu FIN đến khi buffer vẫn còn dữ liệu chưa đọc, dữ liệu đó vẫn được giao trước EOF theo thứ tự của TCP stream.

## 2. FIN: đóng một chiều của TCP

FIN là tín hiệu TCP cho biết sender không còn byte nào để gửi trong chiều đó. FIN tiêu thụ một sequence number trong TCP sequence space.

Một kết nối TCP có hai luồng dữ liệu độc lập. Khi client gửi FIN, client nói rằng nó đã kết thúc chiều gửi của mình. Server vẫn có thể gửi dữ liệu về client cho đến khi chiều gửi của server cũng được đóng.

~~~text
Client                                      Server
  |                                           |
  |---- request bytes ----------------------->|
  |                                           |
  |---- FIN --------------------------------->|
  |                                           |
  |<--- ACK ----------------------------------|
  |                                           |
  |<--- response bytes -----------------------|
  |                                           |
  |<--- FIN ----------------------------------|
  |                                           |
  |---- ACK --------------------------------->|
  |                                           |
~~~

Đây là ví dụ đóng có trật tự với half-close: client ngừng gửi request nhưng tiếp tục đọc response. Server nhận EOF ở chiều đọc request, xử lý phần dữ liệu đã nhận rồi gửi response và đóng chiều gửi của nó.

### Half-close

Half-close là trạng thái một chiều của kết nối đã đóng nhưng chiều còn lại vẫn hoạt động.

Một pattern hữu ích:

1. Client gửi toàn bộ request.
2. Client gọi shutdown(SHUT_WR) để báo không còn gửi thêm dữ liệu.
3. Server đọc đến EOF và biết request đã kết thúc.
4. Server gửi response.
5. Client tiếp tục đọc response đến EOF hoặc theo framing của giao thức.

Half-close hữu ích khi EOF là dấu hiệu kết thúc request. Tuy nhiên, nó không phù hợp với mọi giao thức. Nếu một kết nối cần mang nhiều request-response độc lập, nên dùng message framing và quy tắc kết thúc phiên riêng thay vì dùng FIN sau mỗi request.

## 3. RST: reset kết nối

RST (Reset) báo rằng kết nối TCP bị hủy hoặc packet không thuộc trạng thái kết nối hợp lệ theo TCP stack. Khác với FIN, RST không biểu thị một kết thúc có trật tự sau khi dữ liệu được trao đổi đầy đủ.

Một số nguyên nhân thường gặp:

- Ứng dụng đóng socket theo cách làm kết nối bị abort.
- Một endpoint nhận packet cho kết nối không còn tồn tại.
- Ứng dụng hoặc hệ điều hành từ chối kết nối.
- Firewall hoặc middlebox chủ động gửi TCP reset.
- Socket có dữ liệu chưa đọc khi bị đóng trong một số điều kiện triển khai.
- Một thao tác I/O phát hiện kết nối đã bị reset.

Khi peer nhận RST, các byte chưa được giao cho ứng dụng có thể bị mất. Ứng dụng thường nhận lỗi reset thay vì EOF bình thường.

### FIN và RST khác nhau thế nào?

| Thuộc tính | FIN | RST |
|---|---|---|
| Ý nghĩa | Kết thúc có trật tự một chiều gửi | Hủy/reset trạng thái kết nối |
| Dữ liệu đã gửi trước đó | Được giữ thứ tự và có thể đọc trước EOF | Dữ liệu chưa giao có thể bị loại bỏ |
| Kết quả đọc thường gặp | Đọc hết dữ liệu rồi nhận EOF | Lỗi reset, ví dụ ECONNRESET |
| Đóng kết nối | Có thể tiếp tục chiều còn lại | Kết nối bị hủy |
| Dấu hiệu trong capture | TCP FIN flag | TCP RST flag |

Không phải mọi FIN đều là lỗi. FIN là một phần bình thường của TCP lifecycle. RST có thể hợp lệ trong một số tình huống, nhưng RST bất ngờ trong lúc ứng dụng đang trao đổi dữ liệu thường cần điều tra.

## 4. Vì sao send() có thể thành công sau khi peer đã đóng?

TCP hoạt động bất đồng bộ. Ứng dụng local và peer không cùng nhìn thấy trạng thái kết nối tại đúng một thời điểm.

Ví dụ:

1. Peer gửi FIN hoặc đóng socket.
2. FIN đang trên đường truyền hoặc đã đến NIC nhưng chưa được ứng dụng local xử lý.
3. Ứng dụng local gọi send().
4. Kernel local có thể vẫn nhận byte vào send buffer và trả về số byte đã chấp nhận.
5. Sau đó kernel xử lý FIN/RST hoặc nhận lỗi từ mạng.
6. Lần ghi tiếp theo có thể thất bại với EPIPE, ECONNRESET hoặc lỗi liên quan.

Vì vậy, không được diễn giải send() thành công là peer đã nhận hoặc xử lý dữ liệu. Nó chỉ xác nhận một bước ở phía local.

### Ba mức xác nhận cần phân biệt

| Mức | Điều được xác nhận |
|---|---|
| send() trả về thành công | Local socket API đã chấp nhận một số byte |
| TCP ACK | TCP stack phía peer đã nhận dữ liệu theo sequence space |
| ACK nghiệp vụ từ ứng dụng | Ứng dụng peer đã xác nhận một trạng thái xử lý được định nghĩa |

Ngay cả TCP ACK cũng không chứng minh ứng dụng đã parse request, ghi database hoặc hoàn tất giao dịch. Nếu thao tác quan trọng, cần response/commit acknowledgment ở tầng ứng dụng và cơ chế idempotency khi retry.

## 5. shutdown() và close() khác nhau thế nào?

shutdown() điều khiển một hoặc cả hai chiều truyền dữ liệu của socket. close() giải phóng một socket descriptor/handle ở tiến trình hiện tại và khởi động quy trình đóng socket theo semantics của hệ điều hành.

### shutdown(SHUT_WR)

Ngừng gửi dữ liệu trên socket. Kernel gửi FIN sau khi dữ liệu đã xếp hàng trong chiều gửi được xử lý theo quy tắc TCP. Ứng dụng vẫn có thể đọc dữ liệu từ peer.

Dùng khi ứng dụng muốn báo “tôi đã gửi xong” nhưng vẫn cần nhận response.

### shutdown(SHUT_RD)

Ngừng nhận dữ liệu ở phía local. Hành vi xử lý dữ liệu đến sau đó phụ thuộc hệ điều hành và API. Đây không phải cách thông thường để báo peer rằng request đã kết thúc; nếu cần báo kết thúc chiều gửi, dùng SHUT_WR.

### shutdown(SHUT_RDWR)

Ngừng cả chiều gửi và nhận. Sau đó socket không còn dùng được cho trao đổi dữ liệu bình thường.

### close()

Đóng descriptor/handle hiện tại. Nếu descriptor được chia sẻ hoặc được duplicate, việc đóng một descriptor không nhất thiết giải phóng hoàn toàn underlying socket ngay lập tức. Khi tham chiếu cuối cùng được đóng, kernel thực hiện quy trình đóng theo cấu hình socket và trạng thái TCP.

close() không phải một thông điệp ứng dụng. Nếu protocol cần xác nhận đã hoàn thành một thao tác, hãy gửi response nghiệp vụ trước khi đóng.

## 6. SO_LINGER và đóng graceful/abortive

SO_LINGER điều khiển cách close() xử lý dữ liệu gửi còn đang chờ trong một số điều kiện. Chi tiết có thể khác giữa hệ điều hành, vì vậy phải đọc tài liệu của platform đang triển khai.

Hai trường hợp cần nhận biết:

- **Graceful close:** dữ liệu đã xếp hàng được xử lý theo TCP và chiều gửi kết thúc bằng FIN.
- **Abortive close:** socket bị hủy ngay và peer có thể nhận RST; dữ liệu chưa giao có thể mất.

Trên nhiều hệ điều hành kiểu BSD/POSIX, cấu hình linger bật với thời gian chờ bằng 0 thường yêu cầu abortive close. Đây là cách chủ động hủy kết nối, không phải cách đảm bảo gửi dữ liệu cuối cùng.

Nếu linger bật với thời gian chờ dương, close() có thể chờ dữ liệu được gửi/ACK trong giới hạn timeout. Hành vi cụ thể, bao gồm việc trả lỗi khi timeout, phụ thuộc platform.

Không dùng SO_LINGER(0) như một mẹo sửa Broken Pipe. Nó thay đổi semantics đóng kết nối và có thể khiến peer mất dữ liệu đang chờ.

## 7. Xử lý Broken Pipe trong C

Trên Unix-like systems, ghi vào một socket đã mất peer có thể trả lỗi EPIPE và đồng thời phát tín hiệu SIGPIPE. Mặc định, SIGPIPE có thể kết thúc tiến trình nếu ứng dụng không xử lý hoặc bỏ qua tín hiệu đó.

Ứng dụng có thể chọn một trong các cách:

- Dùng send() với cờ MSG_NOSIGNAL trên nền tảng hỗ trợ.
- Cấu hình SO_NOSIGPIPE trên một số hệ điều hành như macOS/BSD.
- Bỏ qua hoặc xử lý SIGPIPE ở mức tiến trình khi phù hợp.
- Luôn kiểm tra giá trị trả về của send()/write() và xử lý EPIPE, ECONNRESET cùng lỗi khác.

Ví dụ C trên Linux:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

int send_all_no_sigpipe(int fd, const void *buffer, size_t length) {
    const char *p = (const char *)buffer;
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = send(fd, p + sent, length - sent, MSG_NOSIGNAL);

        if (n > 0) {
            sent += (size_t)n;
            continue;
        }

        if (n < 0 && errno == EINTR) {
            continue;
        }

        if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
            /* Non-blocking socket: chờ writable bằng poll/epoll/select,
               có deadline, rồi tiếp tục từ offset sent. */
            return -2;
        }

        if (n < 0 && errno == EPIPE) {
            return -1;
        }

        if (n < 0 && errno == ECONNRESET) {
            return -3;
        }

        return -4;
    }

    return 0;
}
~~~

Đây là ví dụ minh họa cho Linux. MSG_NOSIGNAL không có trên mọi hệ điều hành. Với non-blocking socket, hàm phải tích hợp poll, epoll hoặc event loop và tiếp tục từ offset đã gửi; không được coi EAGAIN là peer đã đóng.

### Không retry vô hạn khi gặp EPIPE

Khi đã nhận EPIPE, kết nối hiện tại không còn là nơi phù hợp để gửi tiếp. Không lặp send() liên tục trên cùng socket. Hãy dừng write path, ghi nhận lỗi, đóng/thu hồi connection và để tầng quản lý kết nối quyết định có thiết lập kết nối mới hay không.

## 8. Xử lý EOF và BrokenPipe trong Python

Trong Python, socket.recv() trả về chuỗi byte rỗng khi peer đã đóng chiều gửi một cách có trật tự và dữ liệu đã đọc hết. Khi ghi vào socket đã đóng hoặc peer không còn nhận dữ liệu, send() hoặc sendall() có thể phát sinh BrokenPipeError, ConnectionResetError hoặc một OSError khác.

Ví dụ đọc đến EOF:

~~~python
def read_until_eof(sock):
    chunks = []

    while True:
        data = sock.recv(4096)

        if data == b"":
            # Peer đã kết thúc chiều gửi.
            break

        chunks.append(data)

    return b"".join(chunks)
~~~

Nếu protocol có framing, không nhất thiết phải đọc đến EOF. Có thể đọc đủ frame theo length prefix hoặc delimiter rồi tiếp tục trao đổi trên cùng connection.

Ví dụ xử lý lỗi ghi:

~~~python
import socket

def send_response(sock, payload):
    try:
        sock.sendall(payload)
    except BrokenPipeError:
        # Peer không còn nhận dữ liệu trên connection này.
        return False
    except ConnectionResetError:
        # Connection đã bị reset.
        return False
    except OSError:
        # Ghi nhận và phân loại lỗi còn lại theo hệ điều hành.
        raise

    return True
~~~

Khi hàm trả về False, caller cần ngừng sử dụng connection đó. Không tự động gửi lại request nghiệp vụ trên connection mới nếu chưa biết request cũ đã được server xử lý đến đâu. Với thao tác có tác động trạng thái, dùng request ID hoặc idempotency key để tránh thực hiện hai lần.

## 9. Pattern half-close trong Python

Một client có thể gửi request, báo hết dữ liệu bằng shutdown(SHUT_WR), rồi đọc response đến EOF:

~~~python
import socket

def request_then_read_response(host, port, request):
    chunks = []

    with socket.create_connection((host, port), timeout=5) as sock:
        sock.settimeout(10)
        sock.sendall(request)

        # Báo server rằng client không gửi thêm request bytes.
        sock.shutdown(socket.SHUT_WR)

        while True:
            data = sock.recv(4096)
            if data == b"":
                break
            chunks.append(data)

    return b"".join(chunks)
~~~

Server có thể đọc đến EOF để biết request đã kết thúc, sau đó gửi response. Ví dụ này chỉ phù hợp với protocol quy định EOF là dấu kết thúc request. Nếu server cần giữ kết nối để nhận nhiều request, không nên half-close sau mỗi request.

Trong code thực tế, cần đặt timeout tổng cho cả request/response, giới hạn kích thước dữ liệu và xử lý lỗi ở cả chiều đọc lẫn ghi.

## 10. Nguyên nhân thường gặp của Broken Pipe

| Nguyên nhân | Dấu hiệu | Hướng kiểm tra |
|---|---|---|
| Peer đóng socket trước khi server ghi response | Client log đóng sớm; server nhận EPIPE | Đối chiếu thứ tự FIN và thời điểm send |
| Peer gửi FIN ở chiều gửi nhưng vẫn chờ response | Server đọc EOF rồi ghi response thành công | Đây có thể là half-close hợp lệ |
| Peer đóng toàn bộ connection | FIN hoặc RST; write có thể lỗi | Kiểm tra lifecycle và protocol close |
| Peer reset connection | ECONNRESET hoặc lỗi tương tự | Tìm RST trong capture |
| Client timeout rồi đóng socket | Lỗi xuất hiện sau thời gian chờ phía client | So sánh timeout client/server |
| Server xử lý quá chậm | Client bỏ chờ và đóng trước response | Đo latency và queue depth |
| Server ghi sau khi đã đóng local socket | Lỗi descriptor/socket đã đóng | Kiểm tra ownership và concurrency |
| Proxy/load balancer hết idle timeout | Kết nối bị đóng giữa hai phía | Xem timeout và log middlebox |
| Ứng dụng retry/close không đồng bộ | Race giữa worker và connection cleanup | Kiểm tra state machine và synchronization |

### Client timeout không đồng nghĩa server chưa xử lý request

Một tình huống quan trọng:

1. Client gửi request.
2. Server nhận và thực hiện thao tác.
3. Server tạo response nhưng mạng hoặc xử lý bị chậm.
4. Client hết timeout và đóng socket.
5. Server gọi send() và nhận Broken Pipe.

Thao tác nghiệp vụ có thể đã hoàn tất dù response không đến client. Nếu client tự động retry trên connection mới, server có thể thực hiện thao tác lần hai. Vì vậy, retry cần request ID/idempotency và server cần lưu trạng thái kết quả theo chính sách phù hợp.

## 11. Đóng kết nối đúng theo protocol

Một quy trình graceful close thường gồm:

1. Ngừng nhận request mới trên connection.
2. Hoàn tất hoặc từ chối các request đang xử lý theo deadline.
3. Gửi response cuối cùng cho request đã chấp nhận.
4. Gửi thông điệp close ở tầng ứng dụng nếu protocol có định nghĩa.
5. Gọi shutdown(SHUT_WR) nếu cần báo hết dữ liệu gửi.
6. Tiếp tục đọc dữ liệu/ACK cuối nếu protocol yêu cầu.
7. Đóng socket sau khi quy trình kết thúc hoặc timeout.

Không phải protocol nào cũng cần mọi bước. Một protocol dùng EOF làm delimiter có thể đóng chiều gửi sau request; protocol multiplex nhiều request thường cần message-level close hoặc idle timeout.

### Phân biệt ba kiểu kết thúc

| Kiểu | Cách thực hiện | Tác động |
|---|---|---|
| Kết thúc message | Framing length/delimiter | Chỉ kết thúc một message; connection vẫn mở |
| Half-close | shutdown(SHUT_WR) | Đóng chiều gửi, vẫn có thể đọc |
| Đóng socket | close() | Giải phóng handle và khởi động đóng connection theo OS |
| Abortive close | Ví dụ linger zero trên platform hỗ trợ | Hủy connection; peer có thể nhận RST |

Nếu chỉ muốn kết thúc một message, không dùng FIN thay cho framing. FIN kết thúc toàn bộ chiều gửi của TCP stream, không chỉ message hiện tại.

## 12. Chẩn đoán bằng Wireshark và tcpdump

Khi thấy Broken Pipe hoặc EOF bất ngờ, cần xác định packet nào đến trước và chiều nào đã đóng.

### Display filter Wireshark

Chỉ xem FIN:

~~~text
tcp.flags.fin == 1
~~~

Chỉ xem RST:

~~~text
tcp.flags.reset == 1
~~~

Xem một TCP stream:

~~~text
tcp.stream == 0
~~~

Xem packet thuộc stream có FIN hoặc RST:

~~~text
tcp.stream == 0 && (tcp.flags.fin == 1 || tcp.flags.reset == 1)
~~~

Xem retransmission trong stream:

~~~text
tcp.stream == 0 && tcp.analysis.retransmission
~~~

Stream index 0 chỉ là ví dụ. Chọn một packet trong connection cần điều tra và dùng Follow TCP Stream để xem byte stream đã tái lắp ráp.

### Capture bằng tcpdump

Capture một host và port dịch vụ:

~~~bash
sudo tcpdump -ni eth0 -s 0 -nn -w close-debug.pcap 'host 192.0.2.10 and tcp port 8443'
~~~

Capture FIN/RST của một flow bằng capture filter có kiểm tra TCP flags:

~~~bash
sudo tcpdump -ni eth0 -nn 'tcp port 8443 and (tcp[tcpflags] & (tcp-fin|tcp-rst) != 0)'
~~~

Biểu thức offset TCP này phù hợp với packet TCP thông thường. Với IPv6 extension headers hoặc fragment, không nên coi nó là bộ lọc bao quát mọi trường hợp.

### Cần capture ở cả hai phía

Một capture tại server cho biết server nhìn thấy packet gì ở interface của nó. Capture tại client giúp xác định client đã gửi FIN/RST hay chưa và thời điểm tương ứng.

Nếu có proxy hoặc load balancer, kết nối client-proxy và proxy-server là hai TCP connection độc lập. FIN/RST ở một phía không nhất thiết xuất hiện như cùng một packet ở phía kia. Cần đối chiếu log và capture trên từng leg.

## 13. Đọc chuỗi FIN/RST theo thời gian

Ví dụ một close có trật tự:

~~~text
Client -> Server: FIN
Server -> Client: ACK
Server -> Client: response data
Server -> Client: FIN
Client -> Server: ACK
~~~

Ví dụ server reset trước khi response hoàn tất:

~~~text
Client -> Server: request data
Server -> Client: RST
Client application: read/write error
~~~

Ví dụ client đóng sớm:

~~~text
Client -> Server: request
Client -> Server: FIN
Server application: recv() -> EOF
Server -> Client: response attempt
Server application: may receive EPIPE later
~~~

Packet sequence thực tế có thể có ACK gộp, retransmission, delayed ACK hoặc các packet khác xen kẽ. Hãy xem sequence number, acknowledgment number, direction, timestamp và TCP state; đừng chỉ nhìn một dòng FIN.

### FIN không nhất thiết có nghĩa process đã thoát

FIN là trạng thái của TCP send direction. Ứng dụng peer có thể vẫn chạy và tiếp tục xử lý chiều còn lại. Nếu peer gọi shutdown(SHUT_WR), socket vẫn có thể nhận dữ liệu.

Ngược lại, process có thể thoát và hệ điều hành đóng socket thay cho nó. Khi đó FIN/RST phụ thuộc dữ liệu còn pending, socket options và trạng thái kết nối.

## 14. Ghi log hữu ích khi xử lý lỗi

Một log tốt giúp ghép lỗi socket với connection và request cụ thể. Nên ghi:

- Connection ID nội bộ và request/correlation ID.
- Local/remote IP và port theo chính sách bảo vệ dữ liệu.
- Thời điểm connect, first byte, request complete và response write.
- Số byte đã đọc/ghi.
- Trạng thái parser: header, payload, frame complete hay EOF.
- API và operation gặp lỗi (recv, send, shutdown, close).
- Error code/name (EPIPE, ECONNRESET, timeout, EOF).
- Timeout đã cấu hình và thời gian thực tế.
- Connection lifecycle state khi lỗi xảy ra.
- FIN/RST hoặc retransmission liên quan nếu có capture.

Không log token, mật khẩu, private key hoặc toàn bộ payload nhạy cảm. Nếu cần correlation, dùng ID ngẫu nhiên không mang dữ liệu bí mật.

## 15. Các lỗi triển khai thường gặp

- **Coi EOF là lỗi mạng:** EOF có thể là kết thúc hợp lệ của chiều gửi.
- **Coi EOF là đóng cả hai chiều:** TCP hỗ trợ half-close; peer vẫn có thể nhận response.
- **Coi send() thành công là peer đã xử lý:** thành công chỉ xác nhận local socket API đã nhận byte.
- **Retry ngay sau Broken Pipe:** có thể thực hiện nghiệp vụ hai lần nếu request trước đã được xử lý.
- **Gọi close() từ nhiều thread mà không quản lý ownership:** tạo race giữa worker và cleanup.
- **Dùng SO_LINGER(0) để tránh lỗi:** có thể gửi RST và làm mất dữ liệu đang chờ.
- **Không xử lý SIGPIPE trong C:** process có thể bị kết thúc ngoài dự kiến.
- **Xem EAGAIN là Broken Pipe:** EAGAIN trên non-blocking socket chỉ báo hiện tại chưa thể tiến hành I/O.
- **Đọc đến EOF dù protocol dùng framing:** có thể làm connection bị giữ lâu hoặc không hỗ trợ nhiều request.
- **Bỏ qua timeout:** server giữ tài nguyên cho peer đã không còn chờ response.
- **Đóng socket trước khi ghi response cuối:** tạo lỗi ghi và làm client không nhận được kết quả.
- **Coi TCP FIN là một delimiter cho từng message:** FIN kết thúc chiều gửi của stream, không chỉ một frame.

## 16. Quy trình xử lý sự cố

Khi log xuất hiện Broken Pipe hoặc EOF, có thể thực hiện theo thứ tự:

1. **Xác định API và chiều I/O:** lỗi xảy ra ở recv, send, shutdown hay close?
2. **Ghi nhận trạng thái:** EOF, EPIPE, ECONNRESET, EAGAIN hay timeout?
3. **Ghép request:** xác định request ID và trạng thái xử lý nghiệp vụ.
4. **Kiểm tra lifecycle:** client có timeout, cancel hoặc đóng socket sớm không?
5. **Xem capture:** tìm FIN, RST, retransmission và thời điểm liên quan.
6. **Kiểm tra half-close:** protocol có cho phép peer kết thúc chiều gửi nhưng vẫn nhận response không?
7. **Kiểm tra middlebox:** proxy/load balancer/NAT có idle timeout hoặc reset không?
8. **Đánh giá retry:** request cũ đã được xử lý chưa; có idempotency không?
9. **Sửa nguyên nhân:** điều chỉnh timeout, framing, cleanup, backpressure hoặc close sequence.
10. **Kiểm thử:** peer đóng sớm, gửi FIN, reset, timeout, chậm đọc và ngắt giữa frame.

## 17. Tự kiểm tra

**Câu 1:** recv() trả về chuỗi byte rỗng trong Python thường có nghĩa gì?

**Trả lời:** Peer đã kết thúc chiều gửi một cách có trật tự và mọi byte trước FIN đã được đọc hết. Đây là EOF ở chiều đọc, không nhất thiết đóng chiều gửi của local.

**Câu 2:** EOF có đồng nghĩa peer đã đóng cả kết nối hai chiều không?

**Trả lời:** Không. TCP hỗ trợ half-close. Peer có thể đã ngừng gửi nhưng vẫn tiếp tục nhận dữ liệu.

**Câu 3:** Vì sao sendall() có thể thành công dù peer đã đóng socket?

**Trả lời:** Kernel local có thể chưa biết peer đã đóng hoặc vẫn chấp nhận byte vào send buffer. Lỗi có thể xuất hiện ở lần ghi sau khi FIN/RST hoặc lỗi mạng được xử lý.

**Câu 4:** FIN và RST khác nhau thế nào?

**Trả lời:** FIN kết thúc có trật tự một chiều gửi; RST hủy/reset trạng thái kết nối và có thể làm mất dữ liệu chưa giao.

**Câu 5:** Khi nào shutdown(SHUT_WR) hữu ích?

**Trả lời:** Khi ứng dụng đã gửi xong request và muốn báo peer EOF ở chiều gửi nhưng vẫn tiếp tục đọc response.

**Câu 6:** Vì sao không nên retry một thao tác ngay sau Broken Pipe?

**Trả lời:** Server có thể đã xử lý request trước khi client đóng kết nối; retry không có request ID/idempotency có thể thực hiện thao tác hai lần.

## Ghi nhớ

EOF là trạng thái đọc khi peer kết thúc chiều gửi bằng FIN và dữ liệu đã được đọc hết; Broken Pipe là lỗi ghi khi chiều gửi không còn dùng được, thường liên quan EPIPE/SIGPIPE. TCP hỗ trợ half-close nên nhận EOF không luôn ngăn local gửi response. Một lần send() thành công không chứng minh peer đã nhận hoặc xử lý dữ liệu; lỗi đóng kết nối có thể xuất hiện bất đồng bộ ở lần ghi sau. Dùng shutdown(SHUT_WR) khi cần kết thúc một chiều mà vẫn đọc, hiểu rõ tác động của close() và SO_LINGER, xử lý SIGPIPE/EPIPE theo platform và thiết kế retry có idempotency. Khi điều tra, ghép log request với FIN/RST, timeout và capture ở cả hai phía trước khi kết luận.

