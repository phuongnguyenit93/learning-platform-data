# EOF, half-close, reset và cách nhận biết kết thúc kênh

## 1. Kết thúc một kênh mạng không chỉ là đóng socket

Khi hai chương trình giao tiếp qua mạng, chúng cần biết lúc nào dữ liệu đã kết thúc, lúc nào phía bên kia không còn gửi thêm dữ liệu, và lúc nào kết nối đã bị hủy bất thường. Nếu hiểu sai tín hiệu kết thúc, ứng dụng có thể chờ vô hạn, bỏ sót dữ liệu cuối, xử lý một phản hồi chưa đầy đủ như thể đã hoàn chỉnh hoặc thử gửi thêm dữ liệu trên một kết nối không còn sử dụng được.

Trong lập trình mạng, đặc biệt với TCP, cần phân biệt bốn khái niệm:

- **EOF (End Of File):** trạng thái mà giao diện đọc cho biết không còn byte nào nữa từ luồng theo chiều đang đọc. Với socket TCP, `recv()` trả về 0 khi phía gửi đã đóng chiều gửi một cách có trật tự và dữ liệu đã gửi trước đó đã được đọc hết.
- **Half-close:** một đầu kết nối ngừng gửi dữ liệu nhưng vẫn giữ khả năng nhận dữ liệu ở chiều ngược lại.
- **FIN:** cờ TCP báo rằng phía gửi sẽ không gửi thêm byte nào trên chiều truyền đó. FIN là kết thúc có trật tự của một chiều luồng TCP.
- **RST (Reset):** tín hiệu TCP hủy kết nối bất thường. Ứng dụng thường nhận lỗi thay vì một EOF có trật tự.

Một kết nối TCP là luồng byte hai chiều. Hai chiều có thể kết thúc ở những thời điểm khác nhau. Vì vậy, nhận EOF khi đọc không nhất thiết có nghĩa socket đã hoàn toàn không thể gửi dữ liệu.

Bài học tập trung vào TCP và API socket dạng luồng. Các giao thức khác như UDP, QUIC hoặc giao thức ứng dụng có quy tắc kết thúc riêng, cần được phân biệt rõ.

## 2. EOF trong TCP và API socket

### 2.1. EOF là kết quả của thao tác đọc

TCP cung cấp một luồng byte có thứ tự, tin cậy trong phạm vi kết nối. TCP không đánh dấu ranh giới giữa các lần `send()` hay giữa các thông điệp của ứng dụng. Một lần gửi 100 byte có thể được nhận qua nhiều lần đọc; nhiều lần gửi nhỏ cũng có thể được trả về trong một lần đọc.

Khi phía bên kia gọi thao tác đóng chiều gửi một cách có trật tự, TCP truyền FIN. Sau khi dữ liệu đã được nhận trước FIN được ứng dụng đọc hết, thao tác đọc ở phía nhận báo kết thúc luồng bằng giá trị trả về 0.

Trong API socket kiểu POSIX:

- `recv(fd, buf, size, 0) > 0`: đã nhận được số byte tương ứng.
- `recv(fd, buf, size, 0) == 0`: phía gửi đã kết thúc luồng TCP theo chiều đang đọc và không còn dữ liệu nào đang chờ.
- `recv(fd, buf, size, 0) == -1`: thao tác đọc gặp lỗi; cần kiểm tra `errno`.

Giá trị 0 có ý nghĩa đặc biệt với TCP stream socket. Nó không phải là một byte có giá trị 0 và cũng không có nghĩa “hiện tại chưa có dữ liệu”. Với socket không blocking, chưa có dữ liệu thường được biểu thị bằng `EAGAIN` hoặc `EWOULDBLOCK`, tùy API và nền tảng.

### 2.2. EOF không phải một byte đặc biệt

EOF không được gửi như một ký tự hoặc byte nằm trong luồng. FIN là một tín hiệu ở tầng TCP, không phải dữ liệu ứng dụng. Khi TCP đã xử lý FIN và dữ liệu trước đó được đọc hết, API socket mới biểu diễn trạng thái kết thúc bằng giá trị đọc 0.

Do đó, ứng dụng không thể tìm một byte EOF bên trong dữ liệu TCP. Nếu giao thức ứng dụng cần phân biệt nhiều thông điệp trên cùng một kết nối, nó phải tự định nghĩa cách phân khung (framing), chẳng hạn:

- Trường độ dài ở đầu thông điệp.
- Dấu phân cách như dòng kết thúc bằng CRLF.
- Cú pháp chunked hoặc cấu trúc có trường kết thúc.
- Đóng chiều gửi hoặc đóng kết nối để biểu thị kết thúc nội dung.

Dùng EOF làm dấu kết thúc nội dung chỉ phù hợp khi giao thức quy định mỗi luồng gửi sẽ kết thúc sau một phần dữ liệu. Nếu cần gửi nhiều thông điệp trên cùng kết nối, đóng chiều gửi sau mỗi thông điệp thường không phù hợp.

### 2.3. Đọc dữ liệu theo vòng lặp

Ứng dụng phải xử lý trường hợp một lần đọc trả về ít byte hơn số byte yêu cầu. Ví dụ, nếu giao thức quy định phần đầu thông điệp có độ dài cố định 8 byte, ứng dụng cần lặp cho tới khi nhận đủ 8 byte, gặp EOF hoặc gặp lỗi.

Ví dụ C đơn giản với socket blocking:

```c
#include <sys/socket.h>
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

ssize_t read_exact(int fd, void *buffer, size_t length) {
    size_t received = 0;
    unsigned char *p = buffer;

    while (received < length) {
        ssize_t n = recv(fd, p + received, length - received, 0);

        if (n > 0) {
            received += (size_t)n;
            continue;
        }

        if (n == 0) {
            // EOF trước khi nhận đủ length byte
            return (ssize_t)received;
        }

        if (errno == EINTR) {
            continue;
        }

        return -1; // lỗi khác
    }

    return (ssize_t)received;
}
```

Hàm trên minh họa cách tích lũy dữ liệu và xử lý EOF sớm. Trong chương trình thực tế, cần quy định rõ giá trị trả về biểu thị đọc đủ, EOF một phần hay lỗi; đồng thời kiểm tra giới hạn kích thước và xử lý socket non-blocking riêng.

Nếu `read_exact()` trả về ít byte hơn độ dài cần thiết, ứng dụng không được tự động coi phần dữ liệu đó là một thông điệp hoàn chỉnh. Nó phải áp dụng quy tắc giao thức: báo thông điệp bị cắt cụt, xử lý phần dữ liệu hợp lệ đã nhận hoặc hủy thao tác.

## 3. FIN: kết thúc có trật tự một chiều TCP

### 3.1. FIN có nghĩa gì?

TCP hỗ trợ truyền dữ liệu theo hai chiều độc lập. Mỗi chiều có số thứ tự byte và trạng thái đóng riêng. Khi một đầu gửi FIN, nó thông báo rằng không còn byte ứng dụng nào được gửi tiếp theo chiều đó.

FIN được xác nhận bằng ACK. FIN cũng chiếm một vị trí trong không gian số thứ tự TCP, dù bản thân FIN không mang byte dữ liệu ứng dụng. Dữ liệu đã gửi trước FIN vẫn có thể được chuyển tới ứng dụng nhận theo đúng thứ tự trước khi EOF được báo.

Một kết nối đóng hoàn toàn thường cần mỗi phía kết thúc chiều gửi của mình. Vì hai phía có thể gửi FIN vào những thời điểm khác nhau, quá trình đóng thường được mô tả bằng bắt tay bốn bước, dù một số gói ACK/FIN có thể được gộp khi điều kiện phù hợp.

### 3.2. Trình tự đóng kết nối thông thường

Giả sử A chủ động kết thúc trước:

1. A gửi FIN để báo không gửi thêm dữ liệu.
2. B xác nhận FIN bằng ACK. B có thể tiếp tục gửi dữ liệu cho A.
3. Khi B hoàn tất chiều gửi, B gửi FIN.
4. A xác nhận FIN của B bằng ACK.
5. TCP ở hai đầu đi qua các trạng thái kết thúc tương ứng; phía chủ động đóng có thể ở TIME_WAIT trong một khoảng thời gian.

Sơ đồ khái quát:

    A (chủ động đóng)                       B
          |                                 |
          |------------- FIN ------------->|
          |<------------ ACK ---------------|
          |                                 |
          |       B vẫn có thể gửi          |
          |<---------- dữ liệu -------------|
          |                                 |
          |<------------ FIN ---------------|
          |------------- ACK -------------->|
          |                                 |
          v                                 v
       kết thúc                         kết thúc

FIN chỉ kết thúc chiều gửi của bên phát FIN. Bên nhận FIN vẫn có thể gửi dữ liệu ngược lại cho đến khi nó kết thúc chiều gửi của mình.

### 3.3. EOF xuất hiện khi nào ở phía nhận?

Khi TCP nhận FIN, nó biết phía gửi sẽ không gửi thêm byte. Tuy nhiên, nếu trước FIN còn dữ liệu trong receive buffer, ứng dụng phải đọc hết phần dữ liệu đó trước. Sau khi dữ liệu đã được tiêu thụ, lần đọc tiếp theo trả về 0.

Điều này quan trọng khi dùng API đọc theo khối. Ứng dụng có thể nhận dữ liệu trong nhiều lần `recv()`, rồi chỉ ở lần cuối mới nhận 0. Không được bỏ qua những byte đã nhận trước khi gặp EOF.

### 3.4. FIN khác với RST

FIN thể hiện đóng có trật tự một chiều: dữ liệu đã gửi trước đó được xử lý theo thứ tự TCP, và phía nhận có thể đọc hết dữ liệu rồi nhận EOF.

RST thể hiện kết nối bị reset. Nó thường xảy ra khi một đầu không có trạng thái kết nối phù hợp, ứng dụng đóng kết nối theo cách abortive, hoặc hệ thống gặp điều kiện cần hủy kết nối. Phía nhận thường thấy lỗi như `ECONNRESET` thay vì một EOF bình thường.

## 4. Half-close: đóng một chiều, giữ chiều còn lại

### 4.1. Half-close là gì?

**Half-close** xảy ra khi một đầu kết nối TCP kết thúc chiều gửi nhưng vẫn tiếp tục nhận dữ liệu từ phía bên kia. Đây là đặc tính tự nhiên của TCP hai chiều, không phải một kết nối mới hay một loại socket khác.

Trên POSIX, `shutdown(fd, SHUT_WR)` yêu cầu hệ thống ngừng gửi dữ liệu qua socket và thực hiện đóng có trật tự chiều gửi. Phía bên kia sẽ nhận FIN sau khi dữ liệu đã được xếp trước đó được xử lý theo quy tắc TCP. Socket cục bộ vẫn có thể nhận dữ liệu.

Ngược lại, `shutdown(fd, SHUT_RD)` tắt việc nhận ở phía cục bộ theo ngữ nghĩa nền tảng; nó không phải cách báo cho peer rằng ta đã gửi xong dữ liệu. `shutdown(fd, SHUT_RDWR)` yêu cầu tắt cả hai hướng ở phía cục bộ.

### 4.2. Ví dụ: gửi yêu cầu rồi chờ phản hồi đến EOF

Một giao thức đơn giản có thể quy định client gửi toàn bộ nội dung yêu cầu, sau đó half-close chiều gửi. Server đọc tới EOF để biết request đã hoàn tất, xử lý nội dung rồi gửi phản hồi. Client vẫn giữ chiều nhận để đọc phản hồi.

Client:

```c
send_all(fd, request, request_length);
shutdown(fd, SHUT_WR);  // không gửi thêm; vẫn có thể nhận
read_response_until_eof(fd);
```

Server:

```c
read_request_until_eof(fd);  // FIN từ client tạo EOF sau dữ liệu
process_request();
send_all(fd, response, response_length);
shutdown(fd, SHUT_WR);      // kết thúc chiều phản hồi
close(fd);
```

Đây là ví dụ khái niệm; cần triển khai kiểm tra lỗi, timeout, giới hạn kích thước và vòng lặp gửi/nhận đầy đủ. Nếu server cần giữ kết nối để trao đổi nhiều yêu cầu, giao thức nên dùng framing riêng thay vì dùng EOF để kết thúc từng request.

### 4.3. Vì sao half-close hữu ích?

Half-close phù hợp với giao thức mà một phía cần báo “tôi đã gửi hết dữ liệu đầu vào” nhưng vẫn cần nhận kết quả. Một số lợi ích:

- Bên nhận biết nội dung đầu vào đã hoàn tất mà không cần đoán dựa trên thời gian im lặng.
- Bên gửi không phải đóng hoàn toàn socket nên vẫn đọc được phản hồi.
- Hai chiều có thể kết thúc độc lập, giúp giao thức biểu đạt rõ vòng đời dữ liệu.
- Có thể tránh phải dùng dấu kết thúc đặc biệt trong một giao thức mà EOF đã được quy định làm dấu kết thúc.

Half-close không thay thế framing nếu một kết nối cần nhiều thông điệp hoặc nhiều request-response. Nó chỉ cho biết một chiều byte stream đã kết thúc.

### 4.4. close() khác shutdown()

`close(fd)` giải phóng một file descriptor trong tiến trình. Với socket, khi tham chiếu cuối cùng tới socket được đóng, hệ thống thường bắt đầu quy trình đóng TCP theo cấu hình. Nếu descriptor được nhân bản bằng `dup()` hoặc được kế thừa qua `fork()`, một lần `close()` có thể chỉ giảm số tham chiếu mà socket vẫn còn mở.

`shutdown(fd, SHUT_WR)` tác động trực tiếp lên hướng gửi của socket, ngay cả khi các descriptor tham chiếu tới socket còn tồn tại. Nó phù hợp khi cần half-close.

Bảng phân biệt:

| Thao tác | Tác động chính | Còn nhận được dữ liệu không? |
|---|---|---|
| `shutdown(SHUT_WR)` | Kết thúc chiều gửi cục bộ | Có, chiều nhận vẫn hoạt động |
| `shutdown(SHUT_RD)` | Tắt nhận ở phía cục bộ theo API | Không nên dùng để báo peer đã gửi xong |
| `shutdown(SHUT_RDWR)` | Tắt cả hai chiều ở phía cục bộ | Không |
| `close(fd)` | Đóng descriptor; socket chỉ hết tham chiếu khi không còn descriptor liên quan | Phụ thuộc các tham chiếu còn lại và trạng thái socket |

Chi tiết đóng socket và linger có thể khác nhau theo hệ điều hành và cấu hình. Không nên suy ra toàn bộ trạng thái TCP chỉ từ việc một descriptor đã được đóng.

## 5. RST: kết thúc bất thường và lỗi kết nối

### 5.1. RST biểu thị điều gì?

**RST (Reset)** là cờ TCP dùng để từ chối hoặc hủy một kết nối. Nó không biểu thị “đã gửi hết dữ liệu bình thường” như FIN. Một số tình huống có thể tạo RST:

- Gói tin đến một cổng không có tiến trình lắng nghe.
- Gói tin đến một kết nối mà hệ thống không còn trạng thái tương ứng.
- Ứng dụng hoặc hệ điều hành hủy kết nối theo cách abortive.
- Một số điều kiện lỗi giao thức hoặc trạng thái TCP khiến kết nối phải bị reset.

Khi nhận RST hợp lệ cho kết nối, TCP báo kết nối bị reset cho ứng dụng. Lần đọc hoặc ghi tiếp theo có thể trả lỗi như `ECONNRESET`, tùy thời điểm và trạng thái dữ liệu đã đệm.

### 5.2. FIN và RST khác nhau thế nào?

| Tiêu chí | FIN | RST |
|---|---|---|
| Ý nghĩa | Kết thúc có trật tự một chiều | Hủy kết nối bất thường |
| Dữ liệu đã gửi trước đó | Được xử lý theo thứ tự TCP; ứng dụng có thể đọc hết trước EOF | Không có bảo đảm kết thúc ứng dụng theo luồng bình thường |
| Kết quả đọc phổ biến | Dữ liệu còn lại, sau đó trả về 0 | Lỗi reset như ECONNRESET; chi tiết phụ thuộc trạng thái |
| Half-close | Có thể tiếp tục chiều ngược lại | Kết nối bị reset, không dùng như half-close |
| Dùng trong giao thức | Báo không còn byte ở một chiều | Báo kết nối không còn hợp lệ |

Không nên xem RST là một dạng EOF khác. Nếu ứng dụng cần phân biệt kết thúc hợp lệ với lỗi truyền thông, nó phải xử lý riêng kết quả đọc 0 và các mã lỗi.

### 5.3. Abortive close và dữ liệu chưa đọc

Nếu một ứng dụng đóng socket khi còn dữ liệu chưa đọc, hoặc cấu hình linger theo chế độ abortive trên một số nền tảng, kết nối có thể bị reset thay vì đóng theo quy trình thông thường. Ngữ nghĩa chính xác của `SO_LINGER`, thời gian chờ và hành vi khi còn dữ liệu phụ thuộc hệ điều hành.

Không nên dựa vào việc đóng socket để bảo đảm dữ liệu ứng dụng đã được peer xử lý. `send()` thành công thường chỉ có nghĩa dữ liệu đã được hệ điều hành chấp nhận vào bộ đệm gửi; nó không chứng minh ứng dụng phía bên kia đã đọc, xác thực hoặc lưu bền vững dữ liệu.

Nếu cần xác nhận xử lý ở tầng ứng dụng, giao thức nên có phản hồi hoặc acknowledgement riêng, chẳng hạn mã giao dịch và trạng thái hoàn tất.

## 6. Nhận biết kết thúc bằng API socket

### 6.1. Blocking socket

Với socket blocking, `recv()` có thể chờ cho tới khi có dữ liệu, EOF hoặc lỗi. Ứng dụng thường đọc trong vòng lặp:

```c
for (;;) {
    ssize_t n = recv(fd, buffer, sizeof buffer, 0);

    if (n > 0) {
        consume_bytes(buffer, (size_t)n);
    } else if (n == 0) {
        // EOF có trật tự ở chiều peer -> local
        finish_input_stream();
        break;
    } else if (errno == EINTR) {
        continue;
    } else {
        handle_socket_error(errno);
        break;
    }
}
```

Vòng lặp phải xử lý dữ liệu trước khi xử lý EOF. Nếu ứng dụng đang đọc một thông điệp có độ dài xác định, nó cần so sánh số byte đã nhận với độ dài yêu cầu. EOF đến trước khi đủ byte là thông điệp bị cắt cụt, trừ khi giao thức cho phép nội dung ngắn hơn.

### 6.2. Non-blocking socket

Với socket non-blocking, `recv()` có thể trả về `EAGAIN` hoặc `EWOULDBLOCK` khi hiện chưa có dữ liệu. Điều đó không phải EOF. Ứng dụng cần chờ sự kiện tiếp theo qua `poll`, `select`, `epoll`, kqueue hoặc API tương đương.

Khi `recv()` trả 0 trên TCP stream socket, chiều nhận đã đạt EOF. Trạng thái đó là khác với “chưa có dữ liệu ngay lúc này”.

### 6.3. Readiness event và hangup event

Các API multiplexing có thể báo các sự kiện như readable, hangup hoặc peer half-close. Ví dụ trên Linux:

- `EPOLLIN`: có thể đọc mà không cần chờ thêm theo điều kiện hiện tại; vẫn phải gọi `recv()` để lấy dữ liệu và kiểm tra kết quả.
- `EPOLLRDHUP`: peer đã đóng hoặc đang đóng chiều gửi; dữ liệu đã gửi trước đó vẫn có thể còn trong receive buffer.
- `EPOLLHUP`: hangup trên đối tượng; vẫn cần đọc phần dữ liệu còn lại nếu API cho phép.
- `EPOLLERR`: có lỗi cần kiểm tra, thường bằng thao tác đọc trạng thái lỗi hoặc thử I/O phù hợp.

Không nên đóng socket ngay khi nhận HUP hoặc RDHUP mà chưa đọc hết dữ liệu đang chờ. Một sự kiện hangup có thể cùng xuất hiện với khả năng đọc dữ liệu còn lại. Kết quả cuối cùng của `recv()` và trạng thái giao thức mới cho biết luồng đã kết thúc.

Tên sự kiện và ngữ nghĩa cụ thể khác nhau giữa Linux epoll, BSD kqueue, Windows select/IOCP và các runtime. Cần theo tài liệu của API đang sử dụng.

## 7. EOF ở tầng ứng dụng: framing và giao thức

### 7.1. TCP không giữ ranh giới thông điệp

TCP cung cấp byte stream. Nếu ứng dụng gọi:

```c
send(fd, "HELLO", 5, 0);
send(fd, "WORLD", 5, 0);
```

Phía nhận không được giả định sẽ nhận đúng hai lần, mỗi lần 5 byte. Nó có thể nhận 10 byte trong một lần, 5 byte rồi 5 byte, hoặc các phân đoạn khác. Vì vậy, giao thức phải tự định nghĩa ranh giới thông điệp.

### 7.2. Ba cách framing phổ biến

**Độ dài cố định hoặc trường độ dài.** Mỗi thông điệp có phần đầu chứa độ dài payload. Bên nhận đọc đủ header, phân tích độ dài, kiểm tra giới hạn rồi đọc đủ payload. EOF trước khi nhận đủ dữ liệu là thông điệp không hoàn chỉnh.

**Dấu phân cách.** Thông điệp kết thúc bằng chuỗi đặc biệt như CRLF. Bên nhận tích lũy dữ liệu tới khi tìm được dấu phân cách. Nếu dữ liệu có thể chứa dấu đó, giao thức cần cơ chế escape hoặc mã hóa phù hợp.

**EOF/đóng chiều gửi.** Giao thức quy định toàn bộ phần còn lại của chiều gửi là một nội dung. Phía gửi dùng FIN để báo hết dữ liệu; phía nhận đọc đến 0. Cách này đơn giản cho một request hoặc một body đơn lẻ nhưng không hỗ trợ nhiều thông điệp độc lập trong cùng chiều nếu không có framing bổ sung.

### 7.3. Ví dụ HTTP

HTTP/1.1 có nhiều cách xác định độ dài phần thân phản hồi, chẳng hạn `Content-Length`, chunked transfer coding hoặc quy tắc kết thúc theo đóng kết nối trong một số trường hợp. Nếu biết `Content-Length`, client phải đọc đủ số byte đã công bố. Nếu dùng chunked, client phải đọc và phân tích các chunk đến chunk kết thúc. Nếu response được định nghĩa kết thúc bằng đóng kết nối, EOF có thể là tín hiệu hoàn tất body.

Không nên lấy EOF TCP làm dấu kết thúc mặc định cho mọi phản hồi HTTP. Một kết nối HTTP persistent có thể được giữ mở để gửi nhiều request/response.

### 7.4. TLS close_notify khác với TCP FIN

Với TLS, tầng bảo mật có thông điệp đóng riêng là alert `close_notify`. Nó báo cho peer rằng bên gửi đã kết thúc dữ liệu TLS một cách có trật tự. TCP FIN chỉ báo kết thúc byte stream TCP; nó không thay thế thông điệp đóng của TLS.

Nếu kết nối TLS kết thúc bằng TCP FIN mà không có `close_notify`, thư viện TLS có thể coi đó là kết thúc không sạch hoặc truncation, vì không thể xác định chắc dữ liệu ứng dụng đã được kết thúc có chủ ý hay bị cắt cụt. Hành vi API phụ thuộc phiên bản TLS và thư viện, nhưng ứng dụng cần phân biệt đóng TLS có trật tự với EOF TCP bất ngờ.

## 8. Xử lý kết thúc kênh an toàn trong ứng dụng

Một ứng dụng mạng đáng tin cậy nên xác định trước hành vi khi nhận EOF, FIN, RST, timeout và lỗi I/O.

### 8.1. Xây dựng state machine rõ ràng

Có thể mô hình hóa trạng thái kết nối ở cấp ứng dụng:

| Trạng thái | Ý nghĩa | Hành động thường gặp |
|---|---|---|
| OPEN | Có thể gửi và nhận | Trao đổi dữ liệu theo giao thức |
| LOCAL_SEND_CLOSED | Đã half-close chiều gửi | Không gửi thêm; vẫn đọc phản hồi |
| PEER_SEND_CLOSED | Đã nhận EOF từ peer | Đọc hết dữ liệu, hoàn tất phần nhập; có thể còn gửi |
| BOTH_SEND_CLOSED | Hai chiều gửi đã kết thúc | Hoàn tất giao thức và giải phóng socket |
| RESET / FAILED | Kết nối bị reset hoặc lỗi | Hủy thao tác chưa hoàn tất, ghi nhận lỗi |
| CLOSED | Ứng dụng đã giải phóng socket | Không thực hiện I/O tiếp |

Tên trạng thái chỉ mang tính khái niệm. Một ứng dụng có thể cần trạng thái chi tiết hơn, chẳng hạn đang chờ xác nhận, đang drain dữ liệu hoặc đang timeout.

### 8.2. Giới hạn thời gian và kích thước

Nếu ứng dụng đọc tới EOF, peer có thể giữ kết nối mở vô hạn mà không gửi thêm byte. Vì vậy, cần đặt timeout hoặc deadline phù hợp. Đồng thời, cần giới hạn tổng kích thước dữ liệu để tránh một peer gửi nội dung không giới hạn và làm cạn bộ nhớ.

Với giao thức yêu cầu độ dài cố định, cần từ chối độ dài vượt ngưỡng trước khi cấp phát bộ nhớ. Với framing bằng delimiter, cần giới hạn độ dài tối đa trước khi delimiter xuất hiện.

### 8.3. Không nhầm EOF với timeout hoặc lỗi

| Kết quả | Ý nghĩa | Cách xử lý |
|---|---|---|
| `recv() > 0` | Có dữ liệu | Tiêu thụ số byte đã nhận |
| `recv() == 0` trên TCP stream | EOF có trật tự ở chiều nhận | Hoàn tất luồng nhập sau khi xử lý dữ liệu còn lại |
| `EAGAIN` / `EWOULDBLOCK` | Chưa có dữ liệu ngay lúc này trên socket non-blocking | Chờ sự kiện hoặc thử lại sau |
| Timeout | Quá thời hạn chờ theo chính sách ứng dụng | Hủy, thử lại hoặc chuyển trạng thái theo giao thức |
| `ECONNRESET` | Kết nối bị reset | Xử lý lỗi; không coi là kết thúc bình thường |
| `EPIPE` / SIGPIPE khi gửi | Đầu kia không còn nhận hoặc socket đã đóng theo trạng thái liên quan | Ngừng gửi và xử lý lỗi |

Các mã lỗi chính xác phụ thuộc hệ điều hành, thời điểm và trạng thái socket. Ứng dụng cần phân biệt lỗi tạm thời với lỗi kết nối đã hỏng.

### 8.4. Gửi xong không có nghĩa peer đã xử lý xong

Một lần `send()` thành công chỉ cho biết dữ liệu đã được chấp nhận vào đường gửi của hệ điều hành ở mức API. Nó không chứng minh dữ liệu đã tới ứng dụng peer hoặc được ghi bền vững.

Nếu cần xác nhận xử lý, giao thức cần phản hồi ở tầng ứng dụng, ví dụ:

- ACK xác nhận đã nhận đủ thông điệp.
- Response chứa mã giao dịch và kết quả xử lý.
- Commit acknowledgement xác nhận dữ liệu đã được lưu bền vững theo cam kết của dịch vụ.

FIN không phải ACK nghiệp vụ. Nó chỉ báo kết thúc một chiều byte stream.

## 9. Ví dụ tổng hợp: client gửi tệp và nhận kết quả

Giả sử client tải một tệp lên server bằng một kết nối TCP riêng. Giao thức quy định client gửi toàn bộ nội dung rồi half-close chiều gửi; server đọc tới EOF để biết tệp đã được truyền xong.

Quy trình:

1. Client kết nối tới server và gửi metadata như tên tệp, kích thước dự kiến và mã giao dịch.
2. Client gửi dữ liệu theo từng khối; mỗi lần `send()` có thể gửi ít byte hơn yêu cầu nên cần vòng lặp gửi đủ.
3. Khi gửi hết, client gọi `shutdown(SHUT_WR)`.
4. Server tiếp tục đọc dữ liệu còn trong TCP buffer, sau đó `recv()` trả 0 khi nhận hết luồng.
5. Server kiểm tra kích thước, checksum hoặc chữ ký theo giao thức; nếu dữ liệu hợp lệ, server lưu tệp và tạo kết quả.
6. Server gửi phản hồi qua chiều gửi còn mở, rồi gọi `shutdown(SHUT_WR)` hoặc đóng socket theo giao thức.
7. Client đọc phản hồi tới khi hoàn tất, kiểm tra trạng thái và giải phóng socket.

Nếu client nhận RST thay vì EOF, nó phải xem kết nối đã bị hủy bất thường và xác định trạng thái tải lên bằng mã giao dịch hoặc truy vấn trạng thái riêng. Không nên tự động gửi lại toàn bộ nội dung như một giao dịch mới nếu server có thể đã lưu tệp.

Nếu server không nhận đủ kích thước dự kiến trước EOF, nó có thể đánh dấu tải lên bị cắt cụt và không công bố tệp như một bản hoàn chỉnh.

## 10. Những nhầm lẫn thường gặp

**“EOF là một byte đặc biệt được gửi qua mạng.”** Không. Với TCP, EOF là kết quả của thao tác đọc sau khi chiều gửi peer đã kết thúc và dữ liệu còn lại đã được đọc hết.

**“Nhận EOF nghĩa là không thể gửi thêm dữ liệu.”** Không. Peer có thể chỉ đóng chiều gửi của nó. Ứng dụng cục bộ vẫn có thể gửi phản hồi nếu chiều ngược lại còn mở.

**“FIN và RST đều chỉ là cách đóng socket.”** FIN là đóng có trật tự một chiều; RST là reset bất thường. Ứng dụng cần xử lý hai kết quả khác nhau.

**“close() và shutdown(SHUT_WR) giống nhau.”** close giải phóng descriptor và chỉ đóng socket khi không còn tham chiếu phù hợp; shutdown tác động lên hướng giao tiếp của socket, hỗ trợ half-close.

**“recv() trả EAGAIN nghĩa là peer đã kết thúc.”** EAGAIN trên socket non-blocking có nghĩa hiện chưa có dữ liệu để đọc. EOF trên TCP stream được biểu diễn bằng kết quả 0.

**“TCP giữ nguyên ranh giới các lần send().”** Không. TCP là byte stream; ứng dụng phải tự định nghĩa framing.

**“send() thành công nghĩa server đã xử lý dữ liệu.”** Không. Nó thường chỉ xác nhận dữ liệu được chấp nhận ở phía gửi. Cần acknowledgement ở tầng ứng dụng nếu cần xác nhận xử lý.

**“Đóng TCP là đủ để kết thúc TLS an toàn.”** Không. TLS có `close_notify` để báo kết thúc tầng TLS có trật tự; TCP FIN đơn thuần có thể bị thư viện xem là truncation.

## 11. Kết nối với nền tảng hệ thống máy tính

EOF, half-close và reset kết nối là điểm giao giữa nhiều lớp:

- **Mạng máy tính:** FIN, ACK và RST là các cờ TCP điều khiển vòng đời luồng byte.
- **Hệ điều hành:** socket API biểu diễn EOF, lỗi, timeout và trạng thái readiness; kernel quản lý buffer gửi/nhận.
- **Tiến trình và luồng:** ứng dụng có thể block, dùng non-blocking I/O hoặc event loop để xử lý dữ liệu và sự kiện kết thúc.
- **Thiết bị và I/O:** card mạng, DMA, interrupt và receive queue đưa dữ liệu vào bộ nhớ trước khi ứng dụng đọc.
- **Mật mã và kênh an toàn:** TLS dùng `close_notify` để phân biệt đóng TLS có trật tự với kết thúc TCP bất ngờ.
- **Hệ phân tán:** timeout hoặc reset không chứng minh thao tác phía server chưa xảy ra; mã giao dịch và idempotency giúp đối soát, tránh tác dụng phụ lặp.

Khi thiết kế một giao thức, hãy xác định rõ ai có thể kết thúc chiều gửi, bên nhận nhận biết EOF bằng cách nào, thông điệp được đóng khung ra sao, RST và timeout được xử lý thế nào, và ứng dụng cần acknowledgement nào để biết công việc đã thực sự hoàn tất. Những quy tắc đó giúp kênh mạng kết thúc rõ ràng và dữ liệu không bị nhầm là hoàn chỉnh khi thực tế đã bị cắt cụt.

