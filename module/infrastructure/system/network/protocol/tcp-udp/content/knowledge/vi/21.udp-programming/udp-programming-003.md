# Chuẩn bị bộ đệm nhận và phát hiện nguy cơ cắt datagram

UDP giữ ranh giới datagram: mỗi lần gửi tạo một đơn vị dữ liệu riêng và một lần nhận trên socket datagram lấy tối đa một datagram. Tuy nhiên, nếu ứng dụng cấp bộ đệm nhận nhỏ hơn datagram đến, phần dữ liệu vượt quá có thể bị cắt và loại bỏ. Phần còn thiếu không tự xuất hiện trong lần `recvfrom()` tiếp theo. Đây là lỗi dễ gây hỏng thông điệp vì ứng dụng có thể chỉ nhìn thấy một payload ngắn hơn mà không nhận ra dữ liệu đã bị cắt.

Để nhận UDP an toàn, ứng dụng cần xác định kích thước datagram tối đa của giao thức, cấp bộ đệm phù hợp và dùng API có thể báo hiệu truncation khi cần. Cũng cần phân biệt **truncation ở bộ đệm ứng dụng**, **packet loss trên mạng** và **drop do hàng đợi socket đầy**. Ba hiện tượng có nguyên nhân và cách xử lý khác nhau.

Sau bài học, bạn có thể:

- Giải thích điều gì xảy ra khi datagram lớn hơn buffer truyền vào `recvfrom()`.
- Phân biệt ranh giới datagram với cách TCP trả về byte stream.
- Dùng `recvmsg()` và cờ `MSG_TRUNC` trên nền tảng hỗ trợ để phát hiện datagram bị cắt.
- Nhận biết hành vi lỗi buffer nhỏ trên Windows Winsock.
- Chọn kích thước buffer dựa trên giới hạn giao thức và Path MTU.
- Phân biệt truncation, IP fragmentation, packet loss và receive-queue overflow.
- Thiết kế kiểm thử và log để phát hiện payload không đầy đủ.

## 1. Ranh giới datagram và bộ đệm nhận

### 1.1. Một lần nhận lấy một datagram

UDP là giao thức datagram không kết nối. Khi ứng dụng gửi một datagram, UDP giữ nó như một đơn vị riêng. Nếu receiver gọi `recvfrom()` hoặc `recvmsg()` trên socket UDP, thao tác nhận lấy một datagram đang chờ (hoặc một phần của datagram nếu buffer quá nhỏ theo hành vi nền tảng).

Ví dụ sender gửi ba datagram:

```text
Datagram 1: "HELLO"
Datagram 2: "WORLD"
Datagram 3: "12345"
```

Receiver sẽ nhận các datagram riêng biệt. Một lần nhận không tự gộp Datagram 1 và Datagram 2 thành một luồng byte liên tục như TCP. Ngược lại, một datagram cũng không được chia thành nhiều lần nhận để ứng dụng đọc dần phần còn lại.

### 1.2. Buffer nhỏ có thể làm mất phần đuôi datagram

Giả sử sender gửi datagram 1.200 byte, nhưng receiver gọi:

```python
data, peer = sock.recvfrom(512)
```

Buffer ứng dụng chỉ chứa được tối đa 512 byte. Với hành vi datagram phổ biến, receiver nhận phần đầu vừa buffer và phần còn lại bị loại bỏ. Lần gọi `recvfrom()` tiếp theo lấy datagram kế tiếp đang chờ; nó không tiếp tục đọc 688 byte còn lại của datagram trước.

Điểm này khác TCP. Với TCP, ứng dụng có thể gọi `recv()` nhiều lần để lấy các byte tiếp theo trong cùng stream. Với UDP, datagram là một đơn vị: nếu bị cắt ở lần nhận, phần đuôi đã mất đối với ứng dụng.

### 1.3. Datagram rỗng vẫn là một datagram hợp lệ

UDP cho phép payload có độ dài bằng 0. Vì vậy, trong Python:

```python
data, peer = sock.recvfrom(2048)
if data == b"":
    print("Received a zero-length UDP datagram")
```

`data == b""` có nghĩa ứng dụng đã nhận một datagram rỗng. Nó **không** mang ý nghĩa EOF như `recv()` trên socket TCP stream. Ứng dụng không nên dùng chuỗi byte rỗng để kết luận peer đã đóng socket UDP.

## 2. Phân biệt ba loại giới hạn

### 2.1. Buffer của lần nhận

Buffer nhận là vùng nhớ ứng dụng đưa cho API khi gọi `recvfrom()`, `recvmsg()` hoặc API tương đương. Kích thước này quyết định ứng dụng có thể lấy bao nhiêu byte từ một datagram trong lần nhận đó.

Nếu buffer nhỏ hơn datagram, datagram có thể bị truncation. Đây là giới hạn ở ranh giới giữa kernel và buffer của ứng dụng.

### 2.2. Socket receive queue

Socket còn có hàng đợi nhận trong kernel. Datagram đã đến máy có thể chờ trong hàng đợi này trước khi ứng dụng gọi `recvfrom()`.

Nếu ứng dụng đọc quá chậm và hàng đợi đầy, kernel có thể loại bỏ các datagram mới đến. Đây là **receive-queue overflow/drop**, không phải truncation do buffer của một lần `recvfrom()` quá nhỏ.

`SO_RCVBUF` thường điều chỉnh dung lượng bộ đệm nhận ở mức socket/kernel, tùy giới hạn và cách triển khai của hệ điều hành. Nó không tự làm cho buffer truyền vào `recvfrom(bufsize)` lớn hơn. Hai kích thước này cần được cấu hình và quan sát riêng.

### 2.3. MTU và kích thước datagram trên đường truyền

MTU giới hạn kích thước packet lớp mạng có thể đi qua một liên kết mà không cần xử lý phân mảnh tại chặng đó. Một UDP datagram lớn có thể phải phân mảnh ở IP layer nếu vượt MTU và cơ chế phân mảnh được phép.

Nếu một fragment IP bị mất, receiver thường không thể lắp ráp datagram IP hoàn chỉnh để giao cho UDP. Ứng dụng có thể không nhận được datagram nào cả. Đây là packet loss liên quan đến fragmentation, khác với trường hợp datagram đã đến socket nhưng buffer ứng dụng quá nhỏ.

### 2.4. Bảng phân biệt

| Hiện tượng | Điều gì xảy ra? | Dấu hiệu có thể thấy | Hướng xử lý |
|---|---|---|---|
| Buffer nhận quá nhỏ | Datagram đến socket nhưng payload vượt kích thước buffer của lần nhận | `MSG_TRUNC` trên API hỗ trợ; hoặc lỗi kích thước theo nền tảng | Tăng buffer hoặc giảm giới hạn datagram; phát hiện truncation rõ ràng. |
| Receive queue đầy | Datagram đến khi ứng dụng chưa đọc kịp, hàng đợi kernel không còn chỗ | Drop counter tăng, capture thấy packet đến NIC nhưng ứng dụng không nhận đủ | Đọc socket nhanh hơn, xử lý bất đồng bộ, điều chỉnh queue/buffer có đo lường. |
| IP fragmentation/loss | Datagram bị chia thành fragment; thiếu fragment khiến không thể tái lắp ráp | IP fragments, reassembly failure hoặc không có datagram tại socket | Giảm payload theo PMTU, tránh fragmentation, kiểm tra đường truyền. |
| Packet loss thông thường | Datagram bị mất trên đường đi hoặc bị thiết bị mạng loại bỏ | Capture ở hai đầu không khớp, counter loss hoặc telemetry mạng | Điều tra đường đi, congestion, firewall và chính sách mạng. |

## 3. Chọn kích thước buffer nhận

### 3.1. Dựa trên giới hạn giao thức ứng dụng

Ứng dụng nên định nghĩa kích thước datagram tối đa được chấp nhận. Receiver cấp buffer đủ chứa payload tối đa đó và kiểm tra mọi trường độ dài trước khi truy cập dữ liệu.

Ví dụ, giao thức telemetry nội bộ quy định payload tối đa 1.200 byte. Receiver có thể cấp buffer lớn hơn hoặc bằng 1.200 byte để nhận toàn bộ payload. Nếu giao thức có header riêng nằm trong UDP payload, kích thước tối đa cần tính cả header ứng dụng và phần dữ liệu.

Không nên chọn buffer tùy tiện quá nhỏ rồi hy vọng sender sẽ tự chia dữ liệu. UDP không tự thương lượng kích thước ứng dụng tương đương TCP MSS.

### 3.2. Buffer nên tính cả header ứng dụng

Giả sử giao thức ứng dụng có:

- Header ứng dụng: 16 byte.
- Payload nghiệp vụ tối đa: 1.000 byte.
- Tổng UDP payload tối đa: `16 + 1000 = 1016 byte`.

Buffer nhận cần chứa tối thiểu 1.016 byte nếu muốn giữ trọn một datagram theo giới hạn giao thức. Nếu ứng dụng có nhiều phiên bản header hoặc extension, phải tính cả trường mở rộng tối đa được phép.

### 3.3. Đừng nhầm giới hạn UDP với kích thước nên dùng

UDP length field và giới hạn của IP cho phép datagram lớn hơn nhiều so với payload thường dùng trong ứng dụng. Tuy nhiên, kích thước lý thuyết tối đa không đồng nghĩa với kích thước an toàn trên mọi tuyến.

Datagram lớn có thể bị IP fragmentation, làm tăng xác suất mất toàn bộ datagram nếu một fragment bị mất. Một ứng dụng cần hoạt động qua Internet, VPN, tunnel hoặc nhiều loại mạng nên chọn payload phù hợp với Path MTU (PMTU), hoặc tự chia dữ liệu thành các đơn vị nhỏ hơn ở tầng ứng dụng.

Với Ethernet MTU 1.500 byte và header cơ bản:

- IPv4 + UDP: payload UDP tham khảo tối đa `1500 - 20 - 8 = 1472 byte` để vừa một IP packet.
- IPv6 + UDP: payload UDP tham khảo tối đa `1500 - 40 - 8 = 1452 byte` với IPv6 base header.

Đây chỉ là phép tính minh họa. Tunnel, IP options, IPv6 extension headers, VPN overhead hoặc PMTU nhỏ hơn làm giới hạn payload an toàn giảm xuống. Ứng dụng thực tế nên để khoảng dự phòng hoặc dùng PMTU discovery phù hợp với giao thức.

### 3.4. Dùng giới hạn rõ ràng và giới hạn bộ nhớ

Không nên cấp phát buffer theo một length field không đáng tin cậy mà chưa kiểm tra giới hạn. Một datagram có thể chứa header ứng dụng khai báo payload rất lớn, nhưng receiver phải từ chối hoặc xử lý theo chính sách nếu kích thước vượt mức được hỗ trợ.

Với server nhận nhiều datagram đồng thời, buffer lớn cho mỗi worker có thể làm tăng đáng kể bộ nhớ. Cân nhắc buffer pool, giới hạn số worker, giới hạn kích thước message và backpressure ở tầng ứng dụng.

## 4. Phát hiện truncation bằng Python

### 4.1. `recvfrom()` đơn giản

`recvfrom(bufsize)` trả về payload nhận được và địa chỉ peer:

```python
data, peer = sock.recvfrom(2048)
```

API này thuận tiện, nhưng không trả về cờ `msg_flags` để ứng dụng kiểm tra `MSG_TRUNC`. Nếu giao thức cho phép datagram lớn hơn 2.048 byte, việc chỉ kiểm tra `len(data)` không phải cách portable để biết datagram ban đầu có bị cắt hay không.

Nếu giao thức quy định payload tối đa nhỏ hơn hoặc bằng buffer, `recvfrom()` có thể phù hợp. Nhưng giới hạn phải được đảm bảo ở cả sender lẫn receiver, và cần có kiểm thử để xác nhận hành vi trên nền tảng triển khai.

### 4.2. `recvmsg()` và `MSG_TRUNC` trên nền tảng hỗ trợ

Trên các hệ thống hỗ trợ `recvmsg()` và cờ `MSG_TRUNC`, Python có thể trả về cờ cho biết datagram bị cắt:

```python
import socket

BUFFER_SIZE = 2048

data, ancillary, msg_flags, peer = sock.recvmsg(BUFFER_SIZE)

if msg_flags & socket.MSG_TRUNC:
    print("Datagram was truncated; discard this message")
else:
    process_datagram(data, peer)
```

`recvmsg()` trả về:

- `data`: phần payload được chép vào buffer.
- `ancillary`: dữ liệu điều khiển phụ nếu có.
- `msg_flags`: các cờ kết quả của lần nhận.
- `peer`: địa chỉ nguồn của datagram.

Khi có `MSG_TRUNC`, ứng dụng không nên xử lý `data` như một message hoàn chỉnh. Phần đuôi đã bị loại bỏ và không thể lấy tiếp bằng lần `recvmsg()` kế tiếp. Cần bỏ datagram đó, ghi nhận lỗi và điều chỉnh giới hạn giao thức hoặc buffer.

`recvmsg()` không có trên mọi nền tảng Python/socket. Hãy kiểm tra khả năng API trên hệ điều hành mục tiêu; ví dụ này phù hợp với môi trường có hỗ trợ `recvmsg()` và `MSG_TRUNC`.

### 4.3. Ví dụ receiver kiểm tra cờ truncation

```python
import socket

HOST = "0.0.0.0"
PORT = 9999
MAX_DATAGRAM = 2048

def process_datagram(data, peer):
    print(f"received {len(data)} bytes from {peer}")
    # Parse header và payload sau khi đã xác nhận datagram không bị cắt.

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind((HOST, PORT))

    while True:
        data, ancillary, flags, peer = sock.recvmsg(MAX_DATAGRAM)

        if flags & socket.MSG_TRUNC:
            print(f"truncated datagram from {peer}; discarded")
            continue

        if len(data) > MAX_DATAGRAM:
            # Kiểm tra phòng vệ cho logic ứng dụng.
            print("unexpected payload length")
            continue

        process_datagram(data, peer)
```

Ví dụ giả định nền tảng hỗ trợ `recvmsg()` và `MSG_TRUNC`. Trong hệ thống thực tế, cần thêm xác thực peer, giới hạn tốc độ, xử lý exception và chính sách dừng server.

### 4.4. Vì sao không gọi `recv()` lần nữa để lấy phần đuôi?

Với socket UDP, phần dư của datagram bị cắt không được giữ như phần còn lại của một stream. Lần nhận tiếp theo lấy datagram kế tiếp. Nếu gọi `recv()` lần nữa, ứng dụng có thể nhận nhầm một datagram khác và ghép dữ liệu của hai message không liên quan.

Vì thế, khi phát hiện truncation, hãy loại bỏ toàn bộ message hiện tại ở tầng ứng dụng và chờ datagram tiếp theo. Nếu cần chia dữ liệu lớn, sender và receiver phải dùng giao thức phân mảnh ở tầng ứng dụng có ID và chỉ số chunk rõ ràng.

## 5. Phát hiện truncation trong C/POSIX

### 5.1. Dùng `recvmsg()` và kiểm tra `msg_flags`

Trong API socket POSIX, `recvmsg()` trả về metadata của lần nhận trong `struct msghdr`. Cờ `MSG_TRUNC` trong `msg_flags` cho biết datagram bị cắt do buffer nhận không đủ trên nền tảng hỗ trợ cờ này.

Ví dụ C:

```c
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/uio.h>

int receive_one_datagram(int fd) {
    unsigned char buffer[2048];
    struct iovec iov;
    struct msghdr msg;

    memset(&msg, 0, sizeof(msg));
    iov.iov_base = buffer;
    iov.iov_len = sizeof(buffer);
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;

    ssize_t n = recvmsg(fd, &msg, 0);
    if (n < 0) {
        perror("recvmsg");
        return -1;
    }

    if (msg.msg_flags & MSG_TRUNC) {
        fprintf(stderr, "UDP datagram truncated; discard it\n");
        return 1;
    }

    printf("received %zd bytes\n", n);
    process_datagram(buffer, (size_t)n);
    return 0;
}
```

Đây là đoạn minh họa phần kiểm tra truncation; trong chương trình hoàn chỉnh cần thiết lập `msg_name` nếu muốn lấy địa chỉ peer, kiểm tra `errno`, và khai báo `process_datagram()` theo giao thức ứng dụng. Cách trả về độ dài gốc khi dùng cờ đầu vào `MSG_TRUNC` có khác biệt giữa hệ điều hành; ví dụ chỉ dựa vào cờ kết quả `msg.msg_flags`.

### 5.2. `recvfrom()` không cung cấp đầy đủ cờ kết quả

`recvfrom()` phù hợp cho nhiều ứng dụng UDP đơn giản, nhưng không cung cấp trường `msg_flags` giống `recvmsg()`. Nếu ứng dụng cần phát hiện truncation một cách rõ ràng trên POSIX, `recvmsg()` thường là lựa chọn phù hợp hơn.

Không nên suy luận datagram không bị cắt chỉ vì `recvfrom()` trả về đúng số byte buffer. Có thể datagram ban đầu có kích thước đúng bằng buffer hoặc lớn hơn buffer và đã bị cắt. Nếu không có metadata truncation, hai trường hợp này có thể không phân biệt được.

## 6. Windows Winsock

### 6.1. Hành vi khi buffer quá nhỏ

Trên Windows Winsock, khi datagram lớn hơn buffer nhận được cung cấp cho `recvfrom()` hoặc `WSARecvFrom()`, thao tác có thể thất bại với `WSAEMSGSIZE`. Datagram bị cắt và phần dư bị loại bỏ; ứng dụng không thể đọc phần còn lại bằng một lần nhận tiếp theo.

Ứng dụng cần kiểm tra mã lỗi socket cụ thể thay vì chỉ kiểm tra số byte trả về. Hành vi API và cách biểu diễn lỗi khác với `recvmsg()`/`MSG_TRUNC` trên hệ POSIX.

### 6.2. Mã C minh họa

```c
#include <winsock2.h>
#include <stdio.h>

int receive_udp(SOCKET s) {
    char buffer[2048];
    struct sockaddr_storage peer;
    int peer_len = sizeof(peer);

    int n = recvfrom(
        s,
        buffer,
        (int)sizeof(buffer),
        0,
        (struct sockaddr *)&peer,
        &peer_len
    );

    if (n == SOCKET_ERROR) {
        int err = WSAGetLastError();
        if (err == WSAEMSGSIZE) {
            fprintf(stderr, "UDP datagram too large for receive buffer\n");
            return 1;
        }
        fprintf(stderr, "recvfrom failed: %d\n", err);
        return -1;
    }

    printf("received %d bytes\n", n);
    process_datagram(buffer, (size_t)n);
    return 0;
}
```

Đây là phần minh họa xử lý lỗi cho Winsock; chương trình đầy đủ cần khởi tạo Winsock bằng `WSAStartup()`, quản lý vòng đời socket và định nghĩa hàm xử lý payload. Không dùng `MSG_TRUNC` như thể nó có cùng giao diện trên mọi nền tảng.

### 6.3. Bảng so sánh API

| Nền tảng/API | Cách nhận | Dấu hiệu buffer quá nhỏ |
|---|---|---|
| Python `recvfrom()` | Trả payload và địa chỉ peer | Không có `msg_flags` trực tiếp để kiểm tra truncation portable. |
| Python `recvmsg()` | Trả payload, ancillary data, flags và peer | Kiểm tra `msg_flags & socket.MSG_TRUNC` trên nền tảng hỗ trợ. |
| POSIX `recvmsg()` | Trả payload và `msghdr` | Kiểm tra `msg.msg_flags & MSG_TRUNC`. |
| Windows Winsock `recvfrom()` / `WSARecvFrom()` | Nhận datagram vào buffer được cung cấp | Kiểm tra `SOCKET_ERROR` và `WSAGetLastError() == WSAEMSGSIZE`. |

Luôn kiểm thử trên hệ điều hành và runtime thực tế. Không nên dựa vào một hành vi quan sát được trên Linux rồi mặc định Windows, BSD hoặc một runtime khác sẽ báo truncation giống hệt.

## 7. Ứng dụng nên làm gì khi datagram bị cắt?

### 7.1. Không xử lý payload không đầy đủ

Nếu API báo truncation, datagram hiện tại không còn nguyên vẹn. Không nên parse header hoặc payload như thể đã nhận đủ message, đặc biệt khi dữ liệu chứa:

- Trường độ dài hoặc offset.
- Chữ ký, checksum hoặc mã xác thực nằm ở cuối datagram.
- Bản ghi nhị phân có cấu trúc.
- Dữ liệu nén hoặc mã hóa cần toàn bộ khối.
- Lệnh điều khiển có thể gây thay đổi trạng thái.

Hãy loại bỏ datagram bị cắt, ghi nhận counter và có thể gửi thông báo lỗi ở tầng ứng dụng nếu giao thức hỗ trợ. UDP không tự yêu cầu sender truyền lại datagram.

### 7.2. Không ghép phần đuôi từ datagram tiếp theo

Mỗi datagram độc lập. Nếu datagram A bị cắt và datagram B đến sau, không được nối payload B vào payload A để tạo message giả. Chỉ ghép chunk khi giao thức ứng dụng có message ID, chunk index, tổng số chunk hoặc thông tin framing tương ứng.

### 7.3. Thiết kế phân mảnh ở tầng ứng dụng nếu cần

Nếu ứng dụng cần gửi nội dung lớn qua UDP, có thể chia nội dung thành nhiều datagram nhỏ hơn. Mỗi chunk nên có metadata như:

- Message ID để phân biệt các message đồng thời.
- Chunk index và tổng số chunk hoặc offset/total length.
- Giới hạn số chunk và tổng kích thước message.
- Checksum hoặc xác thực để phát hiện dữ liệu hỏng/giả mạo.
- Deadline hoặc thời gian hết hạn để loại bỏ message ghép dở.
- Cơ chế phát hiện mất chunk và retransmission nếu ứng dụng cần độ tin cậy.

Phân mảnh ở tầng ứng dụng làm tăng độ phức tạp. Nếu cần truyền tin cậy, thứ tự và kiểm soát tắc nghẽn, hãy cân nhắc một giao thức đã cung cấp các cơ chế đó thay vì tự xây dựng một giao thức lớn trên UDP mà không có thiết kế đầy đủ.

## 8. Receive buffer của socket và xử lý tải cao

### 8.1. Phân biệt buffer mỗi lần nhận với SO_RCVBUF

Có hai lớp buffer khác nhau:

1. **Application receive buffer:** vùng nhớ truyền vào `recvfrom()`/`recvmsg()`, chứa một datagram được giao cho ứng dụng.
2. **Kernel socket receive buffer (`SO_RCVBUF`):** hàng đợi kernel giữ các datagram đến trước khi ứng dụng đọc.

Tăng `SO_RCVBUF` có thể giúp hấp thụ burst datagram khi ứng dụng chưa kịp đọc, nhưng không sửa lỗi application buffer nhỏ. Ngược lại, tăng buffer cho mỗi lần `recvfrom()` không tự tăng khả năng giữ nhiều datagram đang chờ trong kernel.

### 8.2. Đọc socket đều đặn

Server UDP nên tách việc nhận datagram khỏi xử lý nặng nếu workload có tốc độ cao. Một mô hình thường dùng là:

1. Worker nhận đọc datagram nhanh vào buffer đã cấp phát.
2. Kiểm tra truncation và giới hạn kích thước.
3. Chuyển payload hợp lệ vào queue có giới hạn.
4. Worker xử lý message từ queue.
5. Khi queue đầy, áp dụng chính sách rõ ràng: drop, giảm tốc độ, hoặc gửi tín hiệu backpressure ở tầng ứng dụng nếu giao thức cho phép.

Queue không giới hạn có thể làm bộ nhớ tăng không kiểm soát khi tốc độ đến vượt tốc độ xử lý. Queue có giới hạn giúp hệ thống có hành vi xác định dưới tải cao.

### 8.3. Counter và telemetry

Nên theo dõi riêng:

- Số datagram nhận được.
- Số datagram bị truncation.
- Số datagram bị loại do vượt giới hạn ứng dụng.
- Số datagram drop do queue ứng dụng đầy.
- Số lỗi socket và lỗi hệ điều hành.
- Số message không hoàn chỉnh khi ghép chunk.
- Kích thước datagram nhỏ nhất, trung bình và lớn nhất.

Nếu hệ điều hành cung cấp counter về UDP receive errors hoặc socket drops, hãy đối chiếu với counter ứng dụng. Một counter tổng không luôn phân biệt được truncation với queue overflow; log theo từng nguyên nhân giúp khoanh vùng nhanh hơn.

## 9. Kiểm thử nguy cơ cắt datagram

### 9.1. Kiểm thử sát giới hạn

Nếu giao thức quy định payload tối đa là 1.200 byte, kiểm thử các kích thước:

| Payload gửi | Kỳ vọng |
|---:|---|
| 0 byte | Nhận datagram rỗng hợp lệ nếu giao thức cho phép. |
| 1 byte | Nhận đủ 1 byte. |
| 1.199 byte | Nhận đủ payload. |
| 1.200 byte | Nhận đủ payload ở giới hạn tối đa. |
| 1.201 byte | Sender từ chối hoặc receiver phát hiện vượt giới hạn theo thiết kế. |

Nếu buffer nhỏ hơn giới hạn giao thức, phải có kiểm thử xác nhận API báo truncation hoặc ứng dụng từ chối kích thước đó. Không chỉ kiểm thử với payload nhỏ thường gặp.

### 9.2. Kiểm thử truncation có chủ đích

Ví dụ Python trên hệ thống hỗ trợ `recvmsg()`:

```python
import socket

receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
receiver.bind(("127.0.0.1", 0))
address = receiver.getsockname()

sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sender.sendto(b"X" * 3000, address)

data, ancillary, flags, peer = receiver.recvmsg(512)
print("copied bytes:", len(data))
print("truncated:", bool(flags & socket.MSG_TRUNC))

sender.close()
receiver.close()
```

Khi buffer chỉ có 512 byte và datagram có 3.000 byte, nền tảng hỗ trợ `MSG_TRUNC` sẽ báo cờ truncation. Kết quả cụ thể của `len(data)` và cờ cần được xác minh trên runtime mục tiêu; điều quan trọng là ứng dụng không xử lý payload đó như một datagram hoàn chỉnh.

### 9.3. Kiểm thử queue overflow riêng

Để kiểm tra receive queue, tạo tải burst có kiểm soát trong môi trường thử nghiệm và làm chậm worker đọc socket. Theo dõi counter socket/kernel và counter ứng dụng. Đây là bài kiểm thử khác với việc cố tình đặt buffer nhận mỗi lần quá nhỏ.

Không nên tạo tải UDP lớn trên mạng sản xuất nếu chưa được cho phép. Một burst kiểm thử có thể làm mất dữ liệu của ứng dụng khác cùng chia sẻ liên kết.

## 10. Chẩn đoán bằng công cụ

### 10.1. Wireshark

Wireshark có thể hiển thị UDP length, payload length, địa chỉ nguồn/đích và các IP fragment nếu capture quan sát được chúng. Một số display filter hữu ích:

```text
udp
udp.length > 1200
ip.flags.mf == 1
ip.frag_offset > 0
ipv6.fragment
```

Thay ngưỡng 1.200 bằng giới hạn giao thức của bạn. Các filter fragment phụ thuộc phiên bản Wireshark và họ IP. Kiểm tra cả packet đã tái lắp ráp và các fragment riêng nếu có.

Wireshark capture ở host có thể không thấy đúng frame trên dây do NIC offload, capture point hoặc packet bị drop trước điểm quan sát. Để xác định truncation trong buffer ứng dụng, cần log cờ `MSG_TRUNC` hoặc lỗi API cùng thời điểm.

### 10.2. tcpdump

Thu UDP vào file để phân tích:

```bash
sudo tcpdump -ni eth0 -s 0 -w udp-buffer-test.pcap 'udp and port 9999'
```

`-s 0` yêu cầu capture toàn bộ packet theo giới hạn snaplen mà tcpdump hỗ trợ. Nếu snaplen bị giới hạn thấp, chính file capture cũng có thể bị cắt phần payload; đây là truncation của packet capture, không phải bằng chứng ứng dụng nhận datagram bị cắt.

### 10.3. Kiểm tra socket và hệ điều hành

Trên Linux, có thể xem thống kê UDP tổng quát:

```bash
netstat -su
```

Hoặc dùng:

```bash
ss -u -a -m
```

Các lệnh này có thể cho biết socket UDP, bộ nhớ socket và một số counter drop tùy phiên bản. Chúng không nhất thiết có counter riêng cho truncation ở buffer của ứng dụng.

Trên Windows, có thể xem thống kê UDP:

```powershell
netstat -s -p udp
```

Đối chiếu số liệu hệ điều hành với log ứng dụng, số datagram nhận và số lần `WSAEMSGSIZE` nếu dùng Winsock.

### 10.4. Quy trình khoanh vùng

1. Xác định kích thước UDP payload tối đa của giao thức ứng dụng.
2. Xác minh buffer truyền vào API nhận đủ lớn để chứa toàn datagram hợp lệ.
3. Nếu cần phát hiện truncation, dùng API cung cấp cờ/lỗi tương ứng trên nền tảng mục tiêu.
4. Ghi nhận kích thước datagram, peer, thời điểm và trạng thái truncation.
5. Kiểm tra riêng socket receive queue và drop counter để tìm overflow.
6. Kiểm tra IP fragmentation, PMTU và tunnel overhead nếu datagram lớn.
7. So sánh capture ở sender, receiver và log ứng dụng.
8. Kiểm thử các kích thước sát giới hạn và trường hợp peer gửi datagram lớn hơn quy định.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Gọi `recvfrom()` lần nữa sẽ lấy phần đuôi của datagram trước | Không. Phần đuôi bị cắt bị loại bỏ; lần nhận sau lấy datagram kế tiếp. |
| UDP hoạt động như TCP khi buffer nhỏ | Không. TCP là byte stream; UDP giữ ranh giới datagram và không cho đọc tiếp phần dư như stream. |
| `data == b""` nghĩa UDP peer đã đóng | Không. UDP cho phép datagram payload rỗng; đây không phải EOF. |
| `SO_RCVBUF` quyết định kích thước buffer của `recvfrom()` | Không. `SO_RCVBUF` điều chỉnh kernel receive queue; buffer mỗi lần nhận do ứng dụng truyền vào API. |
| `len(data) == buffer_size` chứng minh datagram vừa khít | Không nhất thiết. Datagram lớn hơn có thể đã bị cắt; cần cờ/lỗi truncation hoặc giới hạn giao thức được đảm bảo. |
| Truncation và packet loss là một | Truncation xảy ra khi buffer ứng dụng quá nhỏ; packet loss nghĩa datagram/fragment không đến nơi. |
| UDP tự retransmit datagram bị cắt | UDP không tự cung cấp retransmission; ứng dụng phải thiết kế nếu cần. |
| Kích thước UDP tối đa theo giao thức là kích thước nên dùng | Kích thước thực tế cần xét PMTU, tunnel, fragmentation và độ tin cậy của đường truyền. |
| Capture bị cắt payload chứng minh socket nhận bị cắt | Capture snaplen và application receive buffer là hai điểm cắt khác nhau. |

## 12. Tự kiểm tra

**Tình huống 1:** Sender gửi UDP datagram 1.500 byte, receiver gọi `recvfrom(512)`. Lần nhận tiếp theo có lấy được 988 byte còn lại không?

**Gợi ý:** Không. Với socket datagram, phần đuôi bị cắt bị loại bỏ; lần nhận tiếp theo lấy datagram kế tiếp.

**Tình huống 2:** Python `recvmsg()` trả `msg_flags` có `MSG_TRUNC`. Ứng dụng nên làm gì?

**Gợi ý:** Loại bỏ datagram hiện tại, ghi nhận truncation và điều chỉnh buffer hoặc giới hạn kích thước giao thức. Không parse payload như message hoàn chỉnh.

**Tình huống 3:** `recvfrom()` trả `b""` trên socket UDP. Có thể kết luận peer đã đóng không?

**Gợi ý:** Không. Đây có thể là một datagram rỗng hợp lệ. UDP không có EOF theo cách của TCP stream.

**Tình huống 4:** Ứng dụng tăng `SO_RCVBUF` nhưng vẫn nhận payload thiếu khi buffer `recvfrom()` là 256 byte. Vì sao?

**Gợi ý:** `SO_RCVBUF` điều chỉnh hàng đợi kernel, không thay đổi buffer 256 byte của lần nhận. Cần tăng buffer nhận hoặc giới hạn datagram ở tầng ứng dụng.

**Tình huống 5:** Capture tại NIC thấy datagram đầy đủ, nhưng ứng dụng báo truncation. Điều gì có thể giải thích?

**Gợi ý:** Buffer ứng dụng truyền vào `recvfrom()`/`recvmsg()` nhỏ hơn datagram. Capture ở NIC quan sát packet trước khi nó được chép vào buffer ứng dụng.

## Kết luận

UDP giữ ranh giới datagram, nhưng buffer nhận quá nhỏ có thể làm phần đuôi của datagram bị cắt và loại bỏ. Lần `recvfrom()` tiếp theo không thể lấy phần còn thiếu; nó nhận datagram kế tiếp. Dùng `recvmsg()` và `MSG_TRUNC` trên nền tảng hỗ trợ, hoặc kiểm tra `WSAEMSGSIZE` với Winsock, để phát hiện rõ trường hợp này. Đồng thời phân biệt buffer mỗi lần nhận với `SO_RCVBUF`, và phân biệt truncation với queue overflow hoặc IP fragmentation/loss. Chọn giới hạn datagram theo giao thức và PMTU, kiểm tra kích thước trước khi parse, ghi counter riêng và kiểm thử sát giới hạn để tránh xử lý payload không đầy đủ.
