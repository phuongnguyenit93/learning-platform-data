# Xây dựng giao tiếp socket với đọc, ghi một phần và áp lực ngược

Socket cung cấp điểm cuối để hai tiến trình trao đổi dữ liệu qua mạng hoặc ngay trên cùng một máy. Khi dùng TCP, ứng dụng làm việc với một luồng byte có thứ tự. TCP không giữ ranh giới giữa các lần send() của bên gửi và recv() của bên nhận. Một lần gửi có thể được nhận qua nhiều lần đọc; nhiều lần gửi cũng có thể được trả về trong một lần đọc.

Vì vậy, chương trình mạng phải tự định nghĩa cách phân chia thông điệp, xử lý đọc/ghi một phần và quản lý bộ đệm. Khi tốc độ tạo dữ liệu cao hơn tốc độ bên nhận xử lý, dữ liệu chờ có thể tích tụ trong bộ nhớ. **Áp lực ngược (backpressure)** là cơ chế làm chậm hoặc tạm dừng phía tạo dữ liệu để hàng đợi không tăng vô hạn.

Bài học này xây dựng một giao thức TCP có header độ dài, triển khai vòng đọc/ghi chính xác, rồi mở rộng sang socket non-blocking và event loop. Người học sẽ kết hợp kiến thức về buffer, byte order, tiến trình, luồng, đồng bộ, timeout, TCP flow control và giới hạn tài nguyên để tạo một dịch vụ chịu được client chậm hoặc gửi dữ liệu bất thường.

## 1. Socket là điểm cuối giao tiếp

Socket là một abstraction do hệ điều hành cung cấp. Ứng dụng dùng file descriptor hoặc socket handle để gửi và nhận dữ liệu; kernel quản lý trạng thái kết nối, buffer, giao thức vận chuyển và giao diện với card mạng.

Một kết nối TCP thường được nhận diện bởi bộ bốn địa chỉ:

    (source IP, source port, destination IP, destination port)

Kết nối còn gắn với protocol TCP. Một server có thể lắng nghe trên một địa chỉ/port và chấp nhận nhiều kết nối client; mỗi kết nối đã accept có socket riêng.

### 1.1. Vòng đời server TCP

    socket()
       |
       v
    setsockopt()       cấu hình tùy chọn
       |
       v
    bind()             gắn địa chỉ local
       |
       v
    listen()           chuyển sang trạng thái lắng nghe
       |
       v
    accept()           nhận kết nối mới
       |
       v
    recv() / send()    trao đổi byte
       |
       v
    shutdown() / close()

Client thường thực hiện:

    socket() -> connect() -> send()/recv() -> close()

listen() tạo một socket lắng nghe; accept() trả về socket mới đại diện cho một kết nối cụ thể. Không dùng socket listening để trao đổi dữ liệu ứng dụng với từng client.

### 1.2. TCP là byte stream

TCP bảo đảm byte stream có thứ tự và phát hiện mất mát/corruption theo cơ chế của giao thức. TCP không cung cấp ranh giới message cho ứng dụng.

Giả sử bên gửi gọi:

~~~c
send(fd, "HELLO", 5, 0);
send(fd, "WORLD", 5, 0);
~~~

Bên nhận có thể quan sát:

~~~text
recv() lần 1: "HE"
recv() lần 2: "LLOWORLD"
~~~

Hoặc:

~~~text
recv() lần 1: "HELLOWORLD"
~~~

Hoặc một cách phân mảnh khác. Ứng dụng phải tự xây dựng framing protocol để biết message bắt đầu và kết thúc ở đâu.

### 1.3. TCP không bảo đảm ứng dụng đã xử lý dữ liệu

Khi send() trả về số byte dương, điều đó chỉ cho biết kernel đã nhận số byte đó từ ứng dụng để gửi theo socket semantics. Nó không chứng minh peer đã nhận, parse, lưu bền vững hoặc xử lý nghiệp vụ.

Muốn biết thao tác ứng dụng đã được xử lý, protocol cần response/acknowledgment ở tầng ứng dụng. Với thao tác có side effect, cần thêm request ID hoặc idempotency key để xử lý retry an toàn.

## 2. Vì sao phải xử lý đọc và ghi một phần?

Các API socket thường trả về số byte đã chuyển, không hứa chuyển hết buffer trong một lần gọi.

### 2.1. Partial read

Nếu ứng dụng cần 100 byte nhưng recv() trả về 24, 24 byte đó là dữ liệu hợp lệ đã đọc. Ứng dụng phải giữ lại trạng thái và đọc tiếp 76 byte còn lại.

Nguyên nhân có thể gồm:

- Chỉ có một phần dữ liệu đã đến socket receive buffer.
- Kernel trả dữ liệu hiện có thay vì chờ đủ toàn bộ buffer.
- Socket non-blocking chỉ có dữ liệu sẵn sàng tại thời điểm gọi.
- Một tín hiệu hoặc trạng thái socket làm lời gọi kết thúc sớm.

### 2.2. Partial write

Nếu ứng dụng muốn gửi 100 byte nhưng send() chỉ trả về 40, 40 byte đầu đã được chấp nhận. 60 byte còn lại vẫn thuộc trách nhiệm của ứng dụng.

Nguyên nhân có thể gồm:

- Socket send buffer còn chỗ cho một phần dữ liệu.
- Socket non-blocking không thể nhận thêm byte tại thời điểm đó.
- Giới hạn buffer hoặc điều kiện tài nguyên.
- Lời gọi bị ngắt hoặc gặp trạng thái đặc biệt.

### 2.3. Không được gửi lại từ đầu

Nếu đã gửi thành công 40/100 byte, lần tiếp theo phải gửi từ offset 40. Gửi lại toàn bộ 100 byte sẽ làm peer nhận dữ liệu lặp và làm hỏng framing.

Một invariant hữu ích:

    bytes_sent + bytes_remaining = total_bytes

Offset chỉ tăng theo số byte mà send() thực sự chấp nhận.

## 3. Xây dựng framing protocol

Vì TCP chỉ là byte stream, hai phía cần thống nhất cách mã hóa message. Các cách phổ biến:

- Fixed-size message: mọi message có độ dài cố định.
- Delimiter-based: kết thúc bằng ký tự phân cách, ví dụ newline.
- Length-prefixed: header cho biết số byte payload.
- Self-describing format: format có cấu trúc và quy tắc parse riêng.

Trong bài này dùng length-prefixed framing vì dễ minh họa partial read và giới hạn kích thước.

### 3.1. Định dạng message

Mỗi message gồm:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Length | 4 byte | Độ dài payload, không tính header |
| Payload | 0 đến MAX_FRAME_SIZE byte | Nội dung UTF-8 hoặc dữ liệu nhị phân theo protocol |

Header là số nguyên unsigned 32-bit theo network byte order (big-endian).

Ví dụ payload PING:

~~~text
00 00 00 04 50 49 4E 47
|-----------| |-------|
 length = 4    "PING"
~~~

Hai bên phải thống nhất:

- Byte order của length.
- Header có bao gồm chính nó hay chỉ payload.
- Payload có được phép rỗng không.
- Encoding của payload.
- Giới hạn payload tối đa.
- Cách biểu diễn lỗi và đóng kết nối.

### 3.2. Vì sao phải giới hạn frame size?

Nếu client gửi length bằng một giá trị cực lớn, server có thể cấp phát hàng gigabyte cho một connection. Nhiều client làm điều này có thể gây cạn RAM.

Server phải kiểm tra length trước khi cấp phát hoặc tiếp tục nhận payload:

    if length > MAX_FRAME_SIZE:
        reject connection

Không được tin length do client gửi. Giới hạn nên phù hợp với nghiệp vụ, RAM, số connection đồng thời và giới hạn request tổng.

### 3.3. Chuyển đổi network byte order

Các hàm htonl() và ntohl() chuyển đổi số nguyên 32-bit giữa host byte order và network byte order trong socket API kiểu POSIX.

~~~c
uint32_t wire_length = htonl(payload_length);
uint32_t host_length = ntohl(wire_length);
~~~

Không gửi trực tiếp một uint32_t bằng cách giả định mọi máy có cùng endianness. Protocol cần định nghĩa byte order độc lập với CPU.

## 4. Đọc chính xác N byte trên blocking socket

Với blocking socket, helper read_exact() có thể lặp đến khi nhận đủ số byte, peer đóng kết nối hoặc xảy ra lỗi.

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>

/*
 * Return:
 *   1  đủ length byte
 *   0  EOF trước khi nhận byte nào (đóng sạch giữa các frame)
 *  -2  EOF sau khi đã nhận một phần dữ liệu (frame bị cắt)
 *  -1  lỗi
 */
int read_exact(int fd, void *buffer, size_t length) {
    unsigned char *p = buffer;
    size_t received = 0;

    while (received < length) {
        ssize_t n = recv(fd, p + received, length - received, 0);

        if (n > 0) {
            received += (size_t)n;
            continue;
        }

        if (n == 0) {
            return received == 0 ? 0 : -2;
        }

        if (errno == EINTR) {
            continue; /* thử lại sau signal */
        }

        return -1;
    }

    return 1;
}
~~~

### 4.1. Vì sao cần kiểm tra EINTR?

Một system call có thể bị ngắt bởi signal trước khi hoàn tất. Với errno == EINTR, ứng dụng thường thử lại thao tác nếu protocol và trạng thái ứng dụng cho phép.

Không được coi mọi lỗi là EINTR. ECONNRESET, ETIMEDOUT, EBADF và các lỗi khác cần được xử lý theo chính sách riêng.

### 4.2. EOF giữa header và payload

Nếu peer đóng kết nối khi server mới đọc được 2 trong 4 byte header, frame không hoàn chỉnh. Server phải coi đây là protocol truncation và đóng hoặc ghi nhận lỗi.

Nếu peer đóng sau khi gửi đủ header nhưng mới gửi một phần payload, frame cũng không hoàn chỉnh.

Chỉ khi đủ header và đủ payload mới có thể chuyển frame cho parser nghiệp vụ.

### 4.3. Đọc zero-length payload

Nếu protocol cho phép payload rỗng, sau khi đọc header có length bằng 0, frame đã hoàn chỉnh ngay. Không gọi read_exact() với length 0 để chờ thêm byte; helper sẽ trả thành công ngay.

## 5. Ghi chính xác N byte trên blocking socket

Helper write_all() lặp cho đến khi toàn bộ buffer được chấp nhận hoặc gặp lỗi.

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>

/*
 * Return:
 *   0  toàn bộ byte đã được kernel chấp nhận
 *  -1  lỗi
 */
int write_all(int fd, const void *buffer, size_t length) {
    const unsigned char *p = buffer;
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = send(fd, p + sent, length - sent, 0);

        if (n > 0) {
            sent += (size_t)n;
            continue;
        }

        if (n < 0 && errno == EINTR) {
            continue;
        }

        if (n == 0) {
            errno = EPIPE;
            return -1;
        }

        return -1;
    }

    return 0;
}
~~~

### 5.1. SIGPIPE và EPIPE

Trên một số hệ POSIX, ghi vào socket đã bị peer đóng có thể phát sinh SIGPIPE. Nếu signal có hành vi mặc định, tiến trình có thể bị kết thúc.

Ứng dụng cần chọn chính sách rõ ràng, chẳng hạn:

- Bỏ qua SIGPIPE ở cấp tiến trình rồi xử lý lỗi EPIPE.
- Trên nền tảng hỗ trợ, dùng cờ MSG_NOSIGNAL cho send().
- Dùng tùy chọn socket tương đương nếu hệ điều hành cung cấp.

Không giả định MSG_NOSIGNAL có mặt trên mọi nền tảng. Chương trình portable cần có lớp tương thích.

### 5.2. write_all() không phải lúc nào cũng phù hợp

Helper trên phù hợp với blocking socket. Nếu dùng non-blocking socket, send() có thể trả EAGAIN hoặc EWOULDBLOCK khi send buffer đầy. Khi đó không được quay vòng bận liên tục; ứng dụng phải giữ offset và chờ socket writable.

## 6. Gửi và nhận một frame hoàn chỉnh

Hàm gửi frame cần mã hóa header, sau đó gửi header và payload. Nếu gửi hai phần bằng hai lần write_all(), TCP vẫn tạo một byte stream liên tục; peer không được giả định hai phần sẽ đến trong hai lần recv().

~~~c
#include <arpa/inet.h>
#include <stdint.h>
#include <stddef.h>

#define MAX_FRAME_SIZE (1024U * 1024U)

int send_frame(int fd, const void *payload, uint32_t length) {
    if (length > MAX_FRAME_SIZE) {
        return -1;
    }

    uint32_t wire_length = htonl(length);

    if (write_all(fd, &wire_length, sizeof(wire_length)) < 0) {
        return -1;
    }

    if (length > 0 && write_all(fd, payload, length) < 0) {
        return -1;
    }

    return 0;
}
~~~

Hàm nhận frame:

~~~c
#include <arpa/inet.h>
#include <stdint.h>
#include <stdlib.h>

/*
 * Return:
 *   1  nhận được frame; caller sở hữu *payload_out
 *   0  EOF sạch trước header mới
 *  -2  EOF giữa header hoặc payload
 *  -1  lỗi I/O hoặc frame không hợp lệ
 */
int recv_frame(int fd, unsigned char **payload_out, uint32_t *length_out) {
    uint32_t wire_length;
    int rc = read_exact(fd, &wire_length, sizeof(wire_length));
    if (rc <= 0) {
        return rc;
    }

    uint32_t length = ntohl(wire_length);
    if (length > MAX_FRAME_SIZE) {
        return -1;
    }

    unsigned char *payload = NULL;
    if (length > 0) {
        payload = malloc(length);
        if (payload == NULL) {
            return -1;
        }

        rc = read_exact(fd, payload, length);
        if (rc <= 0) {
            free(payload);
            return rc;
        }
    }

    *payload_out = payload;
    *length_out = length;
    return 1;
}
~~~

Đây là ví dụ minh họa giao thức. Nếu header đã được gửi nhưng payload chỉ gửi được một phần rồi gặp lỗi, stream đã chứa một frame không hoàn chỉnh; ứng dụng thường phải đóng connection thay vì tiếp tục gửi frame khác trên cùng stream. Chương trình hoàn chỉnh cần đặt timeout, xử lý lỗi có phân loại, giới hạn số frame trên mỗi connection và giải phóng payload sau khi xử lý.

## 7. Một connection có thể chứa nhiều frame

Sau khi nhận xong một frame, server có thể tiếp tục đọc frame tiếp theo cho đến EOF hoặc lỗi. TCP không tự báo ranh giới frame; parser phải giữ trạng thái giữa các lần đọc.

    TCP byte stream:
    +---------+----------+---------+----------+
    | Header1 | Payload1 | Header2 | Payload2 |
    +---------+----------+---------+----------+

Một lần recv() có thể trả:

- Một phần header đầu tiên.
- Header hoàn chỉnh và một phần payload.
- Phần cuối payload 1 cùng header 2.
- Nhiều frame liền nhau.

Vì vậy, code không nên gọi một lần recv() rồi parse ngay như thể buffer chứa đúng một frame.

## 8. Bộ đệm nhận và parser state machine

Với non-blocking I/O hoặc event loop, thay vì chờ đủ N byte trong một hàm, connection giữ một receive buffer và parser state.

Một state machine tối thiểu:

    NEED_HEADER
       |
       | đủ 4 byte
       v
    VALIDATE_LENGTH
       |
       | length hợp lệ
       v
    NEED_PAYLOAD
       |
       | đủ length byte
       v
    FRAME_READY
       |
       | dispatch / consume
       v
    NEED_HEADER

### 8.1. Trạng thái connection

Mỗi connection có thể giữ:

- Receive buffer và số byte đang có.
- Offset đã parse.
- Số byte header còn thiếu.
- Length của frame hiện tại.
- Số byte payload còn thiếu.
- Danh sách frame đã parse nhưng chưa xử lý.
- Send queue và offset của frame đang gửi.
- Trạng thái đọc/ghi, timeout và close.

Parser cần xử lý trường hợp một lần đọc chứa nhiều frame và trường hợp frame bị chia qua nhiều lần đọc.

### 8.2. Không cấp phát theo header trước khi kiểm tra

Parser phải:

1. Chờ đủ 4 byte header.
2. Giải mã length.
3. Kiểm tra length không vượt MAX_FRAME_SIZE.
4. Kiểm tra giới hạn buffer tổng của connection.
5. Chỉ sau đó mới dành chỗ cho payload.

Nếu dùng buffer tăng động, cần kiểm tra tràn số khi tính header_size + payload_length và khi nhân kích thước phần tử.

## 9. Socket non-blocking và readiness notification

Với blocking socket, lời gọi recv() có thể chờ dữ liệu; send() có thể chờ send buffer còn chỗ. Cách này dễ hiểu nhưng một thread bị chặn có thể không phục vụ connection khác.

Với non-blocking socket, lời gọi không chờ vô hạn:

- recv() trả dữ liệu hiện có, trả 0 khi peer đóng theo chiều gửi, hoặc báo EAGAIN/EWOULDBLOCK nếu hiện chưa có dữ liệu.
- send() gửi được một phần hoặc báo EAGAIN/EWOULDBLOCK nếu send buffer chưa nhận thêm được.
- Ứng dụng giữ trạng thái và quay lại khi socket sẵn sàng.

### 9.1. Đặt socket non-blocking

Trên POSIX, có thể dùng fcntl():

~~~c
#include <fcntl.h>

int set_nonblocking(int fd) {
    int flags = fcntl(fd, F_GETFL, 0);
    if (flags < 0) {
        return -1;
    }
    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}
~~~

Trên Linux, accept4() có thể tạo accepted socket với SOCK_NONBLOCK và SOCK_CLOEXEC. Trên hệ điều hành khác, API và cách cấu hình có thể khác.

### 9.2. Readiness không phải completion

poll(), select() và epoll() thông báo socket có khả năng thực hiện một thao tác mà không bị block tại thời điểm kiểm tra. Chúng không báo rằng toàn bộ message đã đến hoặc toàn bộ buffer sẽ được gửi thành công.

Sau readiness event, recv()/send() vẫn có thể chỉ xử lý một phần. Ứng dụng tiếp tục theo dõi offset và state.

### 9.3. Level-triggered và edge-triggered

- **Level-triggered:** event tiếp tục được báo khi điều kiện sẵn sàng vẫn còn. Ứng dụng có thể xử lý một phần rồi quay lại event loop.
- **Edge-triggered:** event thường được báo khi trạng thái chuyển từ không sẵn sàng sang sẵn sàng. Ứng dụng cần đọc/ghi cho đến khi gặp EAGAIN/EWOULDBLOCK để không bỏ sót dữ liệu còn trong buffer.

Với edge-triggered epoll, nếu chỉ đọc một lần rồi dừng dù vẫn còn dữ liệu, có thể không nhận thêm event mới và connection bị kẹt.

## 10. Vòng đọc non-blocking

Một handler đọc thường lặp recv() đến khi:

- recv() trả EAGAIN/EWOULDBLOCK: hiện đã đọc hết dữ liệu sẵn sàng.
- recv() trả 0: peer đóng chiều gửi.
- Gặp lỗi thật: đóng hoặc xử lý connection theo chính sách.
- Đạt giới hạn công việc mỗi lượt: trả quyền điều khiển cho event loop để không chiếm CPU quá lâu.

Pseudocode:

~~~text
on_readable(connection):
    while connection.read_enabled:
        n = recv(fd, temporary_buffer)

        if n > 0:
            append_to_bounded_input_buffer(data[0:n])
            parse_complete_frames()
            if input_high_watermark_reached:
                pause_reading()
                break
            continue

        if n == 0:
            mark_peer_write_closed()
            handle_eof_and_partial_frame()
            break

        if error == EINTR:
            continue

        if error == EAGAIN or error == EWOULDBLOCK:
            break

        close_connection()
        break
~~~

Đây là pseudocode. Buffer append phải kiểm tra capacity trước khi sao chép; parser không được xử lý frame vượt giới hạn.

## 11. Vòng ghi non-blocking và send queue

Ứng dụng thường tạo response nhanh hơn khả năng gửi của network hoặc peer. Mỗi connection cần send queue chứa dữ liệu đang chờ gửi và offset của phần đã gửi.

Pseudocode:

~~~text
on_writable(connection):
    while send_queue_not_empty:
        item = front(send_queue)
        n = send(fd, item.data + item.offset,
                 item.length - item.offset)

        if n > 0:
            item.offset += n
            if item.offset == item.length:
                pop_front(send_queue)
            continue

        if error == EINTR:
            continue

        if error == EAGAIN or error == EWOULDBLOCK:
            keep_write_interest()
            return

        close_connection()
        return

    disable_write_interest()
    maybe_resume_reading()
~~~

### 11.1. Chỉ đăng ký writable khi có dữ liệu

Một socket TCP thường được xem là writable trong phần lớn thời gian khi send buffer còn chỗ. Nếu event loop luôn đăng ký writable dù send queue rỗng, nó có thể liên tục nhận event và tiêu thụ CPU.

Chỉ bật write interest khi send queue có dữ liệu; tắt khi queue đã rỗng.

### 11.2. Không bỏ offset khi EAGAIN

Nếu send() gửi 120 byte rồi trả EAGAIN ở lần tiếp theo, send queue phải giữ offset 120. Khi socket writable trở lại, tiếp tục từ byte 120.

Không tạo một bản sao message mới và gửi lại từ đầu.

### 11.3. Giới hạn số byte xử lý mỗi lượt

Một connection có thể luôn có dữ liệu. Nếu handler đọc/ghi đến khi hết vô hạn, một client bận có thể chiếm event loop và làm client khác đói CPU.

Có thể đặt budget theo số byte, số frame hoặc thời gian cho mỗi lượt; sau đó đưa connection về event loop để xử lý các connection khác.

## 12. Backpressure là gì?

Backpressure là tín hiệu hoặc chính sách truyền ngược từ nơi đang bị quá tải đến nơi tạo thêm công việc. Mục tiêu là giữ queue hữu hạn, bảo vệ bộ nhớ và duy trì latency có thể dự đoán.

Ví dụ, server nhận request rồi tạo response lớn. Client đọc chậm, send queue tăng liên tục. Nếu server tiếp tục đọc và xử lý request mới, nó có thể tạo thêm response và làm RAM tăng không giới hạn.

Một chính sách backpressure:

    Client gửi request
          |
          v
      Server xử lý
          |
          v
       Send queue
          |
          +---- dưới high watermark ---> tiếp tục nhận
          |
          +---- đạt high watermark ----> pause đọc request mới
          |
          v
       Socket send buffer
          |
          v
       Client đọc chậm
          |
          v
      Queue giảm xuống low watermark
          |
          v
       resume đọc request

### 12.1. High và low watermark

Một connection có thể dùng hai ngưỡng:

- **High watermark:** khi queue đạt hoặc vượt ngưỡng, tạm dừng nhận thêm công việc.
- **Low watermark:** khi queue giảm xuống dưới ngưỡng thấp hơn, tiếp tục nhận công việc.

Ví dụ, high watermark 1 MiB và low watermark 512 KiB. Khoảng cách giữa hai ngưỡng giúp tránh bật/tắt đọc liên tục khi queue dao động quanh một giá trị.

Ngưỡng thực tế cần dựa trên response size, số connection, RAM và SLO. Đây chỉ là ví dụ, không phải cấu hình chung.

### 12.2. Backpressure ở tầng ứng dụng

Ứng dụng có thể:

- Tạm ngừng đọc request mới từ client.
- Giảm số tác vụ đang chạy.
- Giới hạn số response đang chờ.
- Chặn producer khi bounded queue đầy.
- Từ chối request mới bằng status hoặc protocol error phù hợp.
- Điều tiết tốc độ gửi dữ liệu từ upstream.

Backpressure phải được truyền đến đúng nguồn tạo dữ liệu. Chỉ tăng socket buffer thường trì hoãn thời điểm queue đầy mà không giải quyết overload.

## 13. Ba cơ chế điều tiết cần phân biệt

TCP và ứng dụng đều có cơ chế kiểm soát dữ liệu, nhưng chúng giải quyết vấn đề ở các phạm vi khác nhau.

| Cơ chế | Phạm vi | Mục đích |
|---|---|---|
| TCP flow control | Giữa hai TCP endpoint | Không gửi vượt khả năng receive buffer của peer, thông qua receive window |
| TCP congestion control | Đường truyền mạng | Điều chỉnh tốc độ gửi để tránh gây congestion trên mạng |
| Application backpressure | Pipeline của ứng dụng | Điều tiết producer theo khả năng xử lý, queue và tài nguyên của consumer |

### 13.1. TCP flow control

Receiver quảng bá receive window (rwnd) để sender biết lượng dữ liệu có thể gửi thêm mà không vượt buffer nhận TCP của peer. Khi ứng dụng bên nhận đọc chậm, receive buffer có thể đầy và window giảm.

Điều này bảo vệ receive buffer TCP, nhưng không biết queue nghiệp vụ của ứng dụng còn bao nhiêu chỗ.

### 13.2. TCP congestion control

Sender điều chỉnh lượng dữ liệu đang in-flight dựa trên tín hiệu congestion của mạng. Congestion control bảo vệ mạng khỏi việc sender bơm quá nhiều dữ liệu vào đường truyền.

Nó không giải quyết trường hợp server đã nhận dữ liệu nhưng worker pool, database hoặc send queue ứng dụng đang quá tải.

### 13.3. Application backpressure

Ứng dụng biết thêm trạng thái như:

- Số request đang xử lý.
- Dung lượng send queue.
- Số tác vụ chờ worker.
- Mức sử dụng bộ nhớ.
- Tốc độ consumer hoàn tất công việc.

Vì vậy, application backpressure có thể dừng nhận request trước khi TCP receive buffer đầy. Đây là lớp điều tiết cần thiết cho server có pipeline nhiều bước.

## 14. Giới hạn bộ nhớ theo connection và toàn server

Giới hạn queue cho từng connection chưa đủ nếu server cho phép hàng chục nghìn connection. Cần giới hạn cả từng connection lẫn tổng tài nguyên.

### 14.1. Ngân sách bộ nhớ

Một connection có thể dùng bộ nhớ cho:

- Receive buffer.
- Send queue.
- Frame đang được parse.
- Request đang xử lý.
- Response đang chờ.
- Metadata, timer và cấu trúc quản lý.

Nếu mỗi connection được phép dùng tối đa 2 MiB và có 10.000 connection, ngân sách lý thuyết riêng cho các buffer có thể lên tới:

\[
2\ \text{MiB} \times 10{,}000 = 20{,}000\ \text{MiB}
\]

Tức gần 19,5 GiB, chưa tính kernel socket buffers, thread stack, allocator overhead và dữ liệu nghiệp vụ. Vì vậy, per-connection limit cần đi cùng global limit.

### 14.2. Các giới hạn nên có

- Maximum frame size.
- Maximum receive buffer per connection.
- Maximum send queue per connection.
- Maximum queued bytes toàn server.
- Maximum in-flight request per connection.
- Maximum connection count.
- Maximum concurrent worker tasks.
- Maximum request rate hoặc quota theo client.
- Maximum thời gian giữ connection idle.

Khi đạt giới hạn, server cần có hành vi xác định: pause reading, trả lỗi, từ chối frame mới hoặc đóng connection. Không nên để allocator tự trở thành cơ chế backpressure cuối cùng.

### 14.3. Queue theo byte và queue theo item

Giới hạn 100 message không bảo đảm giới hạn bộ nhớ nếu message có kích thước thay đổi từ vài byte đến vài megabyte.

Nên giới hạn cả:

- Số item để kiểm soát overhead và scheduling.
- Tổng byte để kiểm soát RAM.

Với message lớn, có thể cần giới hạn thêm số frame lớn đang xử lý đồng thời.

## 15. Producer-consumer và bounded queue

Trong server đa luồng, network I/O thread có thể parse request rồi đẩy vào worker queue. Worker xử lý nghiệp vụ và tạo response đưa về send queue.

    Socket event loop
          |
          v
       Parser
          |
          v
    Bounded work queue
          |
       +--+--+
       v     v
    Worker  Worker
       |     |
       +--+--+
          |
          v
    Bounded completion queue
          |
          v
       Send queue
          |
          v
       Socket

### 15.1. Vì sao bounded queue?

Nếu producer tạo request nhanh hơn worker xử lý, queue không giới hạn sẽ tăng cho đến khi hết RAM. Bounded queue tạo điểm dừng rõ ràng.

Khi queue đầy:

- Producer chờ một slot.
- Event loop tạm dừng đọc connection tạo ra công việc.
- Server có thể từ chối request mới nếu chờ không phù hợp.
- Worker hoàn tất một item sẽ đánh thức producer hoặc phát tín hiệu resume.

### 15.2. Tránh chặn event loop

Nếu event loop gọi blocking push() vào worker queue đã đầy, nó có thể ngừng phục vụ tất cả connection. Thay vào đó, event loop nên thử enqueue không chặn; nếu queue đầy, ghi nhận trạng thái paused và tạm tắt read interest cho connection tương ứng.

Khi worker lấy bớt item, hệ thống báo event loop bật lại read interest. Việc đánh thức có thể dùng eventfd, pipe, condition kết hợp dispatcher hoặc cơ chế phù hợp với runtime.

### 15.3. Không để completion queue vô hạn

Worker cũng có thể tạo response nhanh hơn network gửi đi. Completion queue và send queue phải có giới hạn tương ứng. Backpressure cần truyền xuyên pipeline, không chỉ ở một queue.

## 16. Backpressure xuyên qua pipeline nhiều dịch vụ

Một request có thể đi qua nhiều stage:

    Socket -> Parse -> Validate -> Worker -> Database -> Encode -> Send

Nếu database chậm:

1. Worker hoàn tất ít request hơn.
2. Work queue tăng.
3. Event loop giảm nhận request mới.
4. Client nhận tín hiệu chậm hoặc lỗi có kiểm soát.

Nếu chỉ giới hạn send queue mà không giới hạn worker queue, overload có thể tích tụ trước database. Nếu chỉ giới hạn worker queue mà response queue không giới hạn, overload có thể tích tụ ở chiều gửi.

Mỗi stage cần:

- Capacity hữu hạn.
- Metric về queue length và queue wait.
- Quy tắc khi đầy.
- Timeout hoặc deadline.
- Cách truyền tín hiệu backpressure đến stage trước.

### 16.1. Queueing và Little's Law

Little's Law:

\[
L = \lambda W
\]

Trong đó L là số công việc trung bình trong hệ thống, lambda là tốc độ hoàn tất/đến ở trạng thái ổn định theo phạm vi đo, W là thời gian trung bình ở trong hệ thống.

Nếu server xử lý 2.000 request/giây và một request ở trong pipeline trung bình 50 ms:

\[
L \approx 2{,}000 \times 0.05 = 100
\]

Trung bình khoảng 100 request đang ở trong pipeline. Nếu throughput không tăng nhưng queue tăng, latency sẽ tăng theo.

Little's Law không chọn queue limit tối ưu; nó giúp kiểm tra quan hệ giữa concurrency, throughput và thời gian chờ.

## 17. Client chậm, Slowloris và timeout

Client có thể kết nối rồi gửi header hoặc payload rất chậm. Nếu server giữ buffer và connection vô thời hạn, kẻ tấn công có thể chiếm socket, file descriptor, memory và worker.

### 17.1. Các timeout nên phân biệt

- **Connect timeout:** giới hạn thời gian thiết lập kết nối outbound.
- **Header timeout:** giới hạn thời gian nhận đủ header/frame prefix.
- **Body timeout:** giới hạn thời gian nhận payload.
- **Idle timeout:** giới hạn thời gian không có hoạt động hợp lệ.
- **Request deadline:** giới hạn tổng thời gian xử lý request.
- **Write timeout:** giới hạn thời gian send queue bị nghẽn.
- **Graceful shutdown deadline:** thời gian tối đa chờ request đang chạy hoàn tất.

Không nên dùng một timeout duy nhất cho mọi giai đoạn. Một upload lớn có thể cần thời gian body dài hơn API nhỏ, nhưng vẫn cần giới hạn tốc độ tối thiểu hoặc tổng deadline.

### 17.2. Minimum progress rate

Ngoài deadline, server có thể kiểm tra client có tiến triển đủ nhanh không. Ví dụ, sau một khoảng thời gian, nếu payload chưa tăng thêm số byte tối thiểu, server có thể đóng connection.

Chính sách cần cân nhắc mạng di động hoặc client có băng thông thấp; ngưỡng quá cao có thể từ chối người dùng hợp lệ.

### 17.3. Giới hạn frame và request

- Từ chối frame length vượt giới hạn.
- Không cấp phát payload trước khi xác thực length.
- Giới hạn số frame chưa xử lý trên connection.
- Giới hạn tổng request đang chờ.
- Đặt timeout cho frame chưa hoàn tất.
- Giới hạn nesting hoặc độ sâu parse nếu payload là format lồng nhau.

## 18. EOF, half-close và đóng kết nối

TCP hỗ trợ đóng từng chiều độc lập. Một peer có thể ngừng gửi nhưng vẫn tiếp tục nhận dữ liệu.

### 18.1. recv() trả 0

Với TCP stream, recv() trả 0 khi peer đã đóng chiều gửi một cách có trật tự và không còn byte nào để đọc. Đây là EOF, không phải một message rỗng.

Nếu protocol dùng length prefix, EOF chỉ hợp lệ giữa các frame khi parser đang ở trạng thái chờ header mới và chưa nhận byte header nào. EOF giữa header hoặc payload là frame bị cắt cụt.

### 18.2. shutdown(SHUT_WR)

shutdown(fd, SHUT_WR) ngừng gửi dữ liệu trên chiều local-to-peer nhưng vẫn cho phép nhận dữ liệu từ peer. Đây là half-close.

Ví dụ client gửi xong request rồi shutdown chiều ghi, sau đó tiếp tục đọc response đến EOF.

### 18.3. close()

close() giải phóng descriptor ở tiến trình. TCP teardown và việc gửi dữ liệu đã buffer phụ thuộc trạng thái socket, kernel và tùy chọn socket. Nếu cần graceful shutdown:

1. Ngừng nhận công việc mới.
2. Hoàn tất hoặc hủy request đang chạy theo deadline.
3. Gửi response đã xếp hàng trong giới hạn thời gian.
4. Có thể shutdown chiều ghi khi đã gửi hết.
5. Đọc phần còn lại nếu protocol yêu cầu.
6. close() socket.

### 18.4. Reset và timeout

ECONNRESET thường cho biết peer reset kết nối. ETIMEDOUT có thể xuất hiện khi kết nối hoặc hoạt động mạng vượt thời hạn của hệ điều hành/socket. Ứng dụng cần giải phóng state và không giả định dữ liệu chưa được xử lý ở peer.

Nếu request có side effect và kết nối mất trước response, client không biết server đã thực hiện hay chưa. Request ID/idempotency key giúp client retry mà không tạo thao tác trùng.

## 19. Nagle, delayed ACK và TCP_NODELAY

TCP có thể gom dữ liệu nhỏ để giảm overhead packet. Thuật toán Nagle hạn chế gửi nhiều segment nhỏ khi còn dữ liệu chưa được xác nhận; delayed ACK có thể trì hoãn ACK trong một khoảng ngắn để gom phản hồi.

Trong một số giao thức request/response nhỏ, tương tác giữa Nagle và delayed ACK có thể làm tăng latency. TCP_NODELAY tắt Nagle trên socket, cho phép gửi dữ liệu nhỏ mà không chờ gom theo thuật toán đó.

Không nên bật TCP_NODELAY một cách mặc định cho mọi workload:

- Có thể tăng số packet và overhead.
- Không giải quyết partial write hoặc framing.
- Không thay thế batching ở tầng ứng dụng.
- Không làm mạng hoặc peer nhanh hơn.

Đo latency thực tế trước khi thay đổi socket option.

## 20. Thiết kế event loop cho nhiều connection

Event loop quản lý nhiều socket non-blocking bằng poll(), epoll() hoặc cơ chế tương đương. Mỗi connection có state độc lập.

### 20.1. Dữ liệu connection

Một cấu trúc khái niệm:

~~~c
typedef struct {
    int fd;
    unsigned char *input;
    size_t input_length;
    size_t input_capacity;

    unsigned char *output;
    size_t output_length;
    size_t output_offset;

    int read_paused;
    int peer_write_closed;
    int closing;
} Connection;
~~~

Đây là cấu trúc minh họa. Một triển khai thật thường dùng ring buffer hoặc danh sách chunk thay vì một output buffer duy nhất; cần quản lý nhiều frame và lifetime của payload.

### 20.2. Xử lý một event

Pseudocode:

~~~text
for each event:
    connection = lookup(event.fd)

    if event.readable and not connection.read_paused:
        drain recv() until EAGAIN or fairness budget
        append bytes to bounded input buffer
        parse all complete frames within work budget
        dispatch only if downstream capacity exists

    if event.writable:
        drain send queue until EAGAIN or fairness budget
        preserve offset after partial send
        disable writable interest when queue becomes empty

    update read/write interests
    enforce deadlines and queue limits
    close only after protocol and pending output policy is satisfied
~~~

### 20.3. Fairness trong event loop

Một connection luôn readable có thể khiến loop dành toàn bộ thời gian cho nó. Đặt budget byte/frame mỗi lượt để các connection khác cũng được phục vụ.

Nếu còn dữ liệu sau khi hết budget, level-triggered poller sẽ báo lại; với edge-triggered, cần một ready queue nội bộ để tiếp tục drain mà không chờ edge mới.

## 21. Xây dựng server echo có framing và backpressure

Một bài thực hành tích hợp có thể dùng protocol echo: client gửi một frame, server trả lại cùng payload. Dù nghiệp vụ đơn giản, server vẫn phải giải quyết framing, partial I/O, queue và đóng kết nối.

### 21.1. Quy tắc protocol

- Header 4 byte unsigned length, big-endian.
- Payload tối đa 1 MiB.
- Server chỉ echo frame sau khi nhận đủ header và payload.
- Payload rỗng được phép.
- Frame vượt giới hạn là protocol error.
- EOF giữa hai frame là đóng sạch.
- EOF giữa header hoặc payload là truncated frame.

### 21.2. Luồng xử lý

    accept client
         |
         v
    set non-blocking
         |
         v
    receive bytes
         |
         v
    parse complete frame
         |
         v
    append response to bounded send queue
         |
         v
    socket writable?
       /       \
     no         yes
     |           |
  wait event     send from current offset
     |           |
     +----<------+
         |
         v
    queue below low watermark?
         |
         v
    resume reading

### 21.3. Pseudocode cho connection state

~~~text
on_frame(connection, frame):
    if frame.length > MAX_FRAME_SIZE:
        protocol_error(connection)
        return

    if connection.send_bytes + frame.length + HEADER_SIZE
       > MAX_SEND_BYTES:
        pause_reading(connection)
        keep_frame_or_reject_by_policy()
        return

    encoded = encode_length_prefix(frame.length) + frame.payload
    enqueue(connection.send_queue, encoded)
    connection.send_bytes += encoded.length
    enable_write_interest(connection)

    if connection.send_bytes >= HIGH_WATERMARK:
        pause_reading(connection)

on_write_progress(connection, bytes_sent):
    advance_front_item_offset(bytes_sent)
    connection.send_bytes -= bytes_sent

    if connection.send_bytes == 0:
        disable_write_interest(connection)

    if connection.read_paused
       and connection.send_bytes <= LOW_WATERMARK
       and global_capacity_available:
        resume_reading(connection)
~~~

Pseudocode cần được điều chỉnh khi frame được tham chiếu từ nhiều queue. Không được trừ send_bytes hai lần hoặc giải phóng payload trước khi send queue không còn tham chiếu.

### 21.4. Không giữ frame ngoài giới hạn

Nếu send queue đã đầy khi parser hoàn tất một frame, server có thể:

- Giữ frame trong một bounded pending queue riêng nếu còn ngân sách.
- Tạm dừng đọc trước khi parser nhận frame tiếp theo.
- Trả lỗi overload nếu protocol cho phép.
- Đóng connection nếu client vi phạm quota hoặc không thể tiếp tục an toàn.

Không được parse và cấp phát vô hạn frame rồi mới kiểm tra send queue.

## 22. Accept loop và giới hạn connection

Server non-blocking cần xử lý socket listening tương tự các socket khác.

Pseudocode:

~~~text
on_listener_readable(listener):
    accepted_count = 0

    while accepted_count < ACCEPT_BUDGET:
        client_fd = accept_nonblocking(listener)

        if client_fd >= 0:
            if connection_limit_reached:
                close(client_fd)
            else:
                configure_socket(client_fd)
                register_connection(client_fd)
            accepted_count += 1
            continue

        if error == EINTR:
            continue

        if error == EAGAIN or error == EWOULDBLOCK:
            break

        record_accept_error()
        break
~~~

### 22.1. Backlog không phải giới hạn tổng connection

Tham số backlog của listen() liên quan đến hàng đợi kết nối chờ accept theo semantics của hệ điều hành. Nó không phải giới hạn số connection đang hoạt động và không thay thế connection limit của ứng dụng.

### 22.2. Giới hạn file descriptor

Mỗi socket thường tiêu thụ một file descriptor. Server cần xử lý:

- Giới hạn descriptor của tiến trình.
- Lỗi EMFILE/ENFILE khi không còn descriptor.
- Giới hạn connection theo client hoặc tenant.
- Tài nguyên cho TLS, buffer và worker.
- Chính sách overload khi không thể accept thêm.

### 22.3. CLOEXEC và socket options

Dùng close-on-exec cho descriptor không cần truyền sang tiến trình con. Điều này tránh vô tình giữ socket mở sau exec và làm connection không đóng như mong đợi.

SO_REUSEADDR, SO_KEEPALIVE, TCP_NODELAY và các socket option khác có semantics phụ thuộc hệ điều hành. Chỉ bật khi hiểu mục đích; chúng không thay thế timeout hoặc backpressure.

## 23. Bảo mật giao thức socket

Socket server nhận dữ liệu không tin cậy. Framing và backpressure cũng là một phần của bảo mật.

### 23.1. Length validation

- Kiểm tra header đủ byte trước khi decode.
- Kiểm tra length nhỏ hơn hoặc bằng MAX_FRAME_SIZE.
- Kiểm tra phép cộng kích thước không overflow.
- Giới hạn tổng buffer và số frame outstanding.
- Không parse payload trước khi frame hoàn chỉnh.

### 23.2. Slow sender và slow reader

Slow sender gửi từng byte rất chậm để giữ connection và parser state. Slow reader không đọc response khiến send queue tăng. Cần header/body timeout, idle timeout, write timeout, minimum progress rate và giới hạn queue.

### 23.3. TLS

Nếu dữ liệu đi qua mạng không tin cậy, cần TLS để bảo vệ confidentiality và integrity, đồng thời xác thực server. Với service-to-service, mutual TLS có thể xác thực cả hai phía.

TLS không giải quyết framing sai, buffer không giới hạn hoặc retry không idempotent. TLS record cũng không tạo message boundary cho ứng dụng; protocol framing vẫn cần thiết.

### 23.4. Authentication và authorization

Kết nối TCP thành công không có nghĩa client được phép gọi mọi chức năng. Protocol cần xác thực danh tính và kiểm tra quyền cho từng operation hoặc resource.

Không đặt token hoặc password trong log. Dùng secret handling, certificate validation và rotation phù hợp.

### 23.5. Resource exhaustion

Kẻ tấn công có thể mở nhiều connection, gửi frame lớn, giữ connection idle hoặc khiến server tạo response lớn. Cần kết hợp:

- Connection limit.
- Rate limit.
- Frame size limit.
- Per-connection/global queue limit.
- Timeout và minimum progress.
- Worker concurrency limit.
- Admission control và load shedding.

## 24. Lỗi thường gặp và cách xử lý

| Tình huống | Ý nghĩa | Hành động thường phù hợp |
|---|---|---|
| recv() trả số byte dương nhỏ hơn yêu cầu | Partial read bình thường | Giữ state và đọc tiếp |
| send() trả số byte dương nhỏ hơn buffer | Partial write bình thường | Tăng offset, gửi phần còn lại |
| recv() trả 0 giữa frame | Peer đóng, frame bị cắt | Báo protocol truncation và đóng |
| recv() trả 0 giữa các frame | Peer đóng sạch chiều gửi | Hoàn tất response còn lại theo policy |
| EINTR | System call bị signal ngắt | Thử lại nếu an toàn |
| EAGAIN/EWOULDBLOCK | Socket non-blocking chưa sẵn sàng | Chờ readiness event |
| EPIPE/SIGPIPE | Ghi vào peer đã đóng | Dọn connection, xử lý lỗi |
| ECONNRESET | Peer reset | Giải phóng state, không giả định nghiệp vụ chưa chạy |
| ETIMEDOUT | Kết nối/hoạt động vượt timeout | Hủy hoặc kết thúc request theo deadline |
| Frame length quá lớn | Protocol violation hoặc tấn công | Từ chối trước khi cấp phát |
| Send queue đạt high watermark | Peer tiêu thụ chậm | Pause read hoặc load shed |
| Worker queue đầy | Năng lực xử lý phía sau thiếu | Truyền backpressure đến connection tạo việc |

Không nên log toàn bộ payload khi có lỗi. Log request ID, connection ID, error class, byte count và state cần thiết; tránh lưu dữ liệu nhạy cảm.

## 25. Kiểm thử partial read, partial write và backpressure

Một bài kiểm thử tốt phải chủ động tạo các trường hợp TCP có thể xảy ra, không dựa vào việc một lần chạy tình cờ phân mảnh packet.

### 25.1. Kiểm thử framing

1. Gửi header 4 byte thành bốn lần, mỗi lần một byte.
2. Gửi header và payload trong một lần write.
3. Gửi hai frame liên tiếp trong một lần write.
4. Gửi một frame chia thành nhiều chunk ngẫu nhiên.
5. Gửi payload length bằng 0.
6. Gửi length đúng bằng giới hạn.
7. Gửi length lớn hơn giới hạn.
8. Đóng kết nối giữa header hoặc giữa payload.

### 25.2. Kiểm thử send queue

1. Client kết nối nhưng không đọc response.
2. Server tạo response lớn có kiểm soát.
3. Quan sát send queue tăng đến high watermark.
4. Xác nhận server tạm dừng đọc request mới hoặc từ chối theo policy.
5. Cho client đọc trở lại.
6. Xác nhận queue giảm xuống low watermark và server resume.
7. Xác nhận bộ nhớ không vượt global limit.

### 25.3. Kiểm thử concurrency

- Nhiều client gửi frame nhỏ liên tục.
- Một client gửi frame lớn chậm.
- Một client đọc response rất chậm.
- Một client ngắt kết nối đột ngột.
- Worker pool bị làm chậm có kiểm soát.
- Server shutdown khi còn request và response đang chờ.

### 25.4. Kiểm tra invariant

- Byte stream được parse đúng dù phân mảnh hoặc coalescing.
- Mỗi frame hợp lệ được dispatch đúng một lần.
- Offset send chỉ tăng theo số byte thực gửi.
- Queue byte không âm và không vượt limit.
- Không xử lý frame chưa hoàn chỉnh.
- Connection đóng thì mọi buffer/task liên quan được giải phóng hoặc hủy có kiểm soát.

## 26. Đo hiệu năng và khả năng chịu tải

Các metric nên theo dõi:

- Connections active, accepted, rejected và closed.
- Request rate và response rate.
- Bytes received/sent.
- Partial read/write count.
- Receive/send queue bytes.
- Work queue length và completion queue length.
- Queue wait time theo từng stage.
- Request processing latency p50/p95/p99.
- Timeout, reset, protocol error và overload rejection.
- RSS, heap usage, file descriptor và worker utilization.

### 26.1. Throughput không đủ để đánh giá

Server có thể đạt throughput cao nhưng p99 latency rất lớn do queue sâu. Cũng có thể latency thấp nhưng throughput thấp vì concurrency chưa đủ hoặc worker pool bị giới hạn.

Đánh giá cần kết hợp throughput, latency, memory, queue depth và tỷ lệ lỗi.

### 26.2. Load test theo nhiều tốc độ client

Thử:

- Client nhanh, gửi và đọc đều.
- Client gửi nhanh nhưng đọc chậm.
- Client gửi chậm.
- Nhiều client đồng thời.
- Backend worker chậm hơn network.

Backpressure tốt cần giữ bộ nhớ hữu hạn và hệ thống phục hồi sau burst mà không làm connection khỏe bị ảnh hưởng quá mức.

## 27. Mô hình triển khai: thread-per-connection và event loop

### 27.1. Thread-per-connection

Mỗi connection được phục vụ bởi một thread blocking.

Ưu điểm:

- Luồng điều khiển dễ hiểu.
- Có thể dùng read_exact/write_all đơn giản.
- Lỗi của một connection ít ảnh hưởng trực tiếp đến state của connection khác.

Hạn chế:

- Nhiều connection tạo nhiều thread stack và context switch.
- Một client chậm giữ thread trong thời gian dài.
- Cần giới hạn thread và queue công việc.

### 27.2. Event loop

Một hoặc một số thread quản lý nhiều non-blocking socket.

Ưu điểm:

- Ít thread hơn khi có nhiều connection idle.
- Dễ áp dụng readiness notification và per-connection state.
- Có thể kiểm soát queue và backpressure tập trung.

Hạn chế:

- State machine phức tạp hơn.
- Một handler blocking có thể chặn nhiều connection.
- Cần fairness budget, ownership và đồng bộ giữa worker với event loop.

### 27.3. Hybrid

Một mô hình phổ biến là event loop xử lý socket và worker pool xử lý nghiệp vụ. Hai phần trao đổi qua bounded queue và completion queue.

Đây là mô hình cân bằng giữa I/O concurrency và công việc CPU/blocking. Cần đảm bảo worker không trực tiếp sửa state connection nếu event loop là owner, trừ khi có cơ chế đồng bộ rõ ràng.

## 28. Checklist thiết kế protocol và server

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Framing | Header, byte order, length và encoding là gì? |
| Validation | MAX_FRAME_SIZE và overflow check ở đâu? |
| Partial I/O | Offset và parser state được lưu ở đâu? |
| EOF | EOF sạch và truncated frame khác nhau thế nào? |
| Error | EINTR, EAGAIN, reset, timeout và SIGPIPE được xử lý ra sao? |
| Backpressure | High/low watermark và queue limit là bao nhiêu? |
| Capacity | Per-connection và global memory budget là gì? |
| Fairness | Mỗi event được xử lý tối đa bao nhiêu byte/frame? |
| Timeout | Header, body, idle, write và request deadline là gì? |
| Durability | Khi nào response xác nhận thao tác đã hoàn tất? |
| Security | TLS, authentication, authorization và rate limit ở đâu? |
| Shutdown | Drain, half-close và deadline đóng connection thế nào? |
| Observability | Queue, latency, throughput và error metrics nào được thu thập? |

## 29. Những nhầm lẫn thường gặp

- **Một send() không tương ứng một recv().** TCP cung cấp byte stream, không bảo toàn message boundary.
- **recv() trả ít byte hơn yêu cầu không nhất thiết là lỗi.** Ứng dụng cần tích lũy đến khi đủ frame.
- **send() trả thành công không chứng minh peer đã xử lý dữ liệu.** Cần acknowledgment ở tầng ứng dụng nếu nghiệp vụ yêu cầu.
- **Partial write phải tiếp tục từ offset đã gửi.** Gửi lại từ đầu làm dữ liệu trùng.
- **EAGAIN không phải lỗi kết nối.** Nó cho biết socket non-blocking hiện chưa sẵn sàng.
- **Readiness event không có nghĩa toàn bộ message đã sẵn sàng.** Vẫn phải đọc/ghi một phần và giữ state.
- **TCP flow control không thay thế application backpressure.** TCP không biết worker queue hoặc database đang quá tải.
- **Tăng socket buffer không giải quyết overload.** Nó có thể chỉ làm backlog tồn tại lâu hơn.
- **Queue limit theo số item không đủ nếu payload có kích thước biến đổi.** Cần giới hạn cả byte.
- **Backpressure chỉ ở send queue là chưa đủ.** Worker queue và mọi stage trong pipeline cũng cần bounded capacity.
- **EOF giữa frame là protocol truncation.** Không được chuyển payload chưa đủ cho nghiệp vụ.
- **TLS không tạo framing và không ngăn resource exhaustion.** Vẫn cần parser limit và timeout.
- **listen backlog không phải giới hạn connection đang hoạt động.** Ứng dụng cần connection limit riêng.
- **Event loop không được chạy handler blocking.** Một handler có thể làm mọi connection cùng chậm.
- **Throughput cao không bảo đảm tail latency tốt.** Cần theo dõi p95/p99 và queue wait.

## 30. Tự kiểm tra

1. Socket là gì và vòng đời server TCP gồm những bước nào?
2. Vì sao TCP được gọi là byte stream?
3. Partial read và partial write xảy ra trong trường hợp nào?
4. Vì sao phải lưu offset sau mỗi lần send()?
5. Length-prefixed framing hoạt động ra sao?
6. Vì sao header length phải dùng network byte order và giới hạn MAX_FRAME_SIZE?
7. read_exact() cần phân biệt EOF sạch với EOF giữa frame như thế nào?
8. EAGAIN/EWOULDBLOCK khác EINTR ra sao?
9. Readiness notification khác completion notification như thế nào?
10. Level-triggered và edge-triggered khác nhau ra sao?
11. Vì sao edge-triggered handler cần drain đến EAGAIN?
12. Send queue và receive buffer cần giới hạn những gì?
13. High watermark và low watermark giúp tránh trạng thái nào?
14. TCP flow control, congestion control và application backpressure khác nhau thế nào?
15. Vì sao bounded queue cần giới hạn cả số item và tổng byte?
16. Làm thế nào để worker queue đầy mà không chặn event loop?
17. Slowloris và slow reader có thể chiếm tài nguyên như thế nào?
18. EOF, half-close, shutdown() và close() khác nhau ra sao?
19. Vì sao client mất kết nối sau khi gửi request không biết chắc server đã xử lý hay chưa?
20. Cần kiểm thử những trường hợp nào để chứng minh framing và backpressure đúng?

Khi hoàn thành bài học và thực hành, người học có thể xây dựng protocol trên TCP byte stream, xử lý partial read/write bằng state và offset, triển khai parser length-prefixed an toàn, quản lý non-blocking socket và event loop, đồng thời truyền backpressure xuyên pipeline bằng queue hữu hạn, watermark, timeout và giới hạn tài nguyên.
