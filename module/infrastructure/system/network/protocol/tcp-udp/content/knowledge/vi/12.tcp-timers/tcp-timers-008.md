# Phân biệt connect timeout, read timeout và write timeout của ứng dụng

Ứng dụng TCP thường cần giới hạn thời gian chờ ở nhiều giai đoạn khác nhau. **Connect timeout** giới hạn thời gian thiết lập kết nối; **read timeout** giới hạn thời gian chờ dữ liệu khi đọc; **write timeout** giới hạn thời gian chờ khi ghi dữ liệu. Ba timeout này bảo vệ các thao tác khác nhau và không thay thế cho nhau.

Một kết nối có thể thiết lập thành công nhưng sau đó không nhận được phản hồi, nên read timeout xảy ra dù connect timeout đã qua. Ngược lại, ứng dụng có thể ghi dữ liệu vào bộ đệm kernel nhanh chóng nhưng server không xử lý hoặc xác nhận nghiệp vụ. Vì vậy, cần phân biệt kết quả của lời gọi socket với trạng thái TCP và kết quả xử lý ở tầng ứng dụng.

Sau bài học, bạn có thể:

- Giải thích phạm vi của connect, read và write timeout.
- Phân biệt timeout của ứng dụng với TCP retransmission timeout và các timer khác của TCP.
- Nhận biết vì sao một thao tác đọc có thể trả về một phần dữ liệu trước khi hết timeout.
- Giải thích vì sao write timeout không cho biết chắc chắn peer đã nhận bao nhiêu dữ liệu.
- Dùng deadline tổng thể để giới hạn toàn bộ một thao tác hoặc request.
- Thiết kế retry an toàn khi kết quả ghi hoặc request chưa rõ ràng.
- Chẩn đoán timeout bằng log ứng dụng, trạng thái socket, Wireshark và công cụ hệ điều hành.

## 1. Timeout nằm ở những giai đoạn nào?

Một request TCP có thể trải qua nhiều bước trước khi ứng dụng nhận được kết quả:

```text
Phân giải tên
    |
    v
Chờ lấy kết nối từ pool (nếu có)
    |
    v
Thiết lập TCP -------------------- connect timeout
    |
    v
Thiết lập TLS / proxy tunnel ----- handshake timeout
    |
    v
Gửi request --------------------- write timeout
    |
    v
Chờ response ------------------- read timeout
    |
    v
Đọc đủ response và xử lý -------- request deadline
```

Đây là cách phân chia khái niệm. Thư viện HTTP, database driver hoặc framework có thể gộp một số bước, dùng một timeout tổng thể hoặc đặt timeout riêng cho từng thao tác. DNS resolution, chờ connection pool, TLS handshake và xử lý nghiệp vụ có thể nằm ngoài phạm vi timeout của lời gọi `connect()` hoặc `recv()`.

| Loại timeout | Thao tác được giới hạn | Ví dụ khi hết thời gian |
|---|---|---|
| Connect timeout | Thiết lập kết nối TCP đến địa chỉ/cổng đích | Không nhận được phản hồi bắt tay hoặc kết nối chưa hoàn tất trong thời hạn |
| Read timeout | Chờ dữ liệu từ socket | Server không gửi thêm dữ liệu trong thời gian cho phép |
| Write timeout | Chờ ghi dữ liệu vào socket hoặc chờ khả năng ghi tiếp | Bộ đệm gửi không có chỗ trống đủ lâu hoặc thao tác ghi bị chặn |
| Request deadline | Toàn bộ request từ lúc bắt đầu đến lúc có kết quả | Tổng thời gian DNS, connect, TLS, ghi, đọc và xử lý vượt ngân sách |

Một API có thể đặt tên timeout khác nhau, nhưng khi vận hành cần xác định rõ nó đo khoảng thời gian nào, bắt đầu ở thời điểm nào và có được làm mới sau mỗi lần I/O hay không.

## 2. Connect timeout: giới hạn thời gian thiết lập kết nối

Khi ứng dụng gọi `connect()` trên TCP, kernel gửi SYN và thực hiện bắt tay với peer. Connect timeout là giới hạn mà ứng dụng hoặc thư viện đặt cho việc chờ kết nối hoàn tất.

Connect có thể thất bại hoặc chậm vì:

- Địa chỉ đích không thể truy cập hoặc route không hợp lệ.
- SYN hoặc SYN-ACK bị mất, bị lọc bởi firewall hoặc không quay về.
- Server không phản hồi do quá tải hoặc lỗi mạng.
- Kết nối đến địa chỉ sai hoặc dịch vụ không sẵn sàng.
- DNS phân giải chậm trước khi socket bắt đầu kết nối, nếu thư viện tính bước này trong ngân sách chung.

Nếu server nhận SYN đến một cổng không có listener, nó thường trả RST và client nhận lỗi từ chối kết nối nhanh. Nếu SYN không nhận được phản hồi, client có thể chờ retransmission của SYN cho đến khi connect timeout của ứng dụng hoặc giới hạn retry của hệ điều hành kết thúc.

### 2.1. Connect timeout không phải TCP RTO

TCP RTO là bộ định thời nội bộ của kernel cho dữ liệu chưa được xác nhận. Trong giai đoạn mở kết nối, TCP cũng có thể retransmit SYN theo timer và chính sách riêng của stack. Connect timeout thường là giới hạn bên ngoài do ứng dụng/thư viện đặt cho toàn bộ thao tác thiết lập kết nối.

Ví dụ, ứng dụng đặt connect timeout 3 giây. Nếu TCP vẫn còn dự định retransmit SYN sau đó, thư viện có thể hủy socket và trả timeout trước khi TCP kết thúc mọi lần thử. Ngược lại, nếu không có connect timeout ở ứng dụng, thao tác có thể chờ theo chính sách của hệ điều hành lâu hơn kỳ vọng nghiệp vụ.

### 2.2. DNS và connection pool

DNS lookup thường diễn ra trước khi kết nối TCP đến địa chỉ IP. Một số thư viện áp dụng timeout tổng thể bao gồm DNS; một số API socket chỉ giới hạn phần connect sau khi đã có địa chỉ. Vì vậy, log “connect timeout” không phải lúc nào cũng chứng minh SYN đã được gửi.

Nếu ứng dụng dùng connection pool, request có thể chờ một kết nối rảnh trước khi cần gọi `connect()`. Thời gian chờ pool là pool-acquisition timeout, không phải connect timeout. Khi pool hết kết nối, tăng connect timeout sẽ không giải quyết được việc không lấy được connection.

TLS handshake và thiết lập proxy tunnel thường diễn ra sau khi TCP connect thành công. Chúng cần timeout riêng hoặc nằm trong request deadline.

## 3. Read timeout: giới hạn thời gian chờ dữ liệu

Read timeout giới hạn khoảng thời gian một thao tác đọc socket được phép chờ dữ liệu. Nếu không có dữ liệu đến trong thời gian đó, API có thể trả lỗi timeout hoặc exception.

Read timeout có thể xuất hiện khi:

- Server chưa xử lý xong request hoặc đang chờ một dependency.
- Server đã gửi một phần response nhưng phần còn lại bị chậm.
- Mạng mất gói, retransmission hoặc RTT tăng khiến dữ liệu đến muộn.
- Server không còn hoạt động nhưng kết nối chưa nhận FIN/RST.
- Giao thức ứng dụng cần thêm byte để hoàn thành frame nhưng peer chưa gửi tiếp.
- Ứng dụng client đọc dữ liệu theo nhịp chậm và deadline bị vượt.

Read timeout không tự chứng minh kết nối TCP đã đóng. Socket có thể vẫn ở trạng thái `ESTABLISHED`; ứng dụng có thể tiếp tục đọc sau timeout nếu chính sách và API cho phép. Một số thư viện hoặc framework có thể đóng socket khi timeout hoặc khi request bị hủy.

### 3.1. Một lần recv không tương đương một message

TCP là byte stream. Một lần `recv()` có thể trả về ít byte hơn số lượng ứng dụng yêu cầu, ngay cả khi chưa có lỗi. Nó cũng có thể trả về dữ liệu ngay khi chỉ nhận được một phần message.

Ví dụ, ứng dụng cần đọc một frame 1000 byte:

1. Lần `recv()` đầu trả 400 byte.
2. Lần tiếp theo trả 300 byte.
3. Lần thứ ba chờ thêm dữ liệu nhưng hết read timeout.

Ứng dụng đã nhận 700 byte trước khi timeout. Nó phải giữ trạng thái parser hoặc hủy request theo giao thức; không thể giả định timeout đồng nghĩa chưa nhận byte nào.

```python
data = sock.recv(1000)
```

Đoạn code trên không đảm bảo trả đủ 1000 byte. Nếu cần đọc đủ một frame có độ dài đã biết, ứng dụng phải lặp cho đến khi đủ byte, gặp EOF, lỗi hoặc deadline hết hạn.

### 3.2. Read timeout theo từng lần gọi và deadline tổng thể

Một số API áp dụng read timeout riêng cho từng lần đọc. Nếu ứng dụng nhận được một ít dữ liệu trước mỗi lần timeout, rồi tiếp tục đọc, tổng thời gian có thể kéo dài lâu hơn giá trị timeout ban đầu.

Ví dụ, nếu mỗi lần đọc có timeout 5 giây và peer gửi một byte sau mỗi 4 giây, vòng lặp có thể tiếp tục rất lâu dù ứng dụng đã chờ tổng cộng nhiều phút. Đây là lý do cần phân biệt idle/read timeout với deadline tổng thể.

## 4. Write timeout: giới hạn thời gian chờ gửi dữ liệu

Write timeout giới hạn thời gian ứng dụng chờ thao tác ghi có thể tiếp tục. Với TCP, `send()` thường ghi dữ liệu vào send buffer của kernel. Nếu buffer còn chỗ, lời gọi có thể trả về nhanh dù dữ liệu chưa đến peer. Nếu buffer đầy, lời gọi blocking có thể chờ ACK giải phóng chỗ hoặc chờ điều kiện ghi tiếp.

Các nguyên nhân write bị chặn gồm:

- Receiver đọc chậm và quảng bá receive window nhỏ hoặc zero window.
- Mạng tắc nghẽn khiến ACK về chậm và send buffer không được giải phóng.
- Peer ngừng đọc hoặc không phản hồi.
- Ứng dụng gửi burst lớn hơn khả năng thoát của đường truyền.
- Socket ở trạng thái lỗi hoặc đang đóng.

### 4.1. Ghi thành công không có nghĩa peer đã xử lý dữ liệu

Nếu `send()` trả về số byte dương, điều đó thường chỉ cho biết số byte đã được chấp nhận vào buffer gửi cục bộ. Nó không chứng minh:

- Byte đã rời máy gửi.
- Peer đã nhận byte.
- TCP ở peer đã giao byte cho ứng dụng.
- Ứng dụng peer đã xử lý request hoặc commit giao dịch.

Để biết peer đã nhận dữ liệu ở tầng TCP, cần ACK phù hợp; để biết ứng dụng đã xử lý, cần phản hồi ở tầng giao thức/nghiệp vụ.

### 4.2. Ghi một phần và timeout

Một lời gọi ghi có thể chỉ chấp nhận một phần dữ liệu. Ví dụ, ứng dụng muốn gửi 64 KB nhưng `send()` chỉ trả về 16 KB. Phần còn lại cần được gửi trong những lần gọi tiếp theo.

Nếu write timeout xảy ra sau khi một phần dữ liệu đã được chấp nhận, ứng dụng không thể mặc định rằng không có byte nào được gửi. Với một số API như `sendall()`, khi có exception, ứng dụng không nhận được số byte chính xác đã được gửi trước lỗi. Kết nối và trạng thái giao thức có thể trở nên không rõ ràng.

Vì vậy, không nên tự động gửi lại toàn bộ payload trên cùng hoặc một kết nối mới mà không xác định framing và khả năng lặp của thao tác. Với request làm thay đổi trạng thái, hãy dùng request ID/idempotency key và cơ chế truy vấn kết quả để tránh thực hiện hai lần.

## 5. Timeout của ứng dụng và TCP timers khác nhau

TCP có các timer nội bộ để duy trì tính đúng đắn và độ tin cậy. Timeout ứng dụng là ngân sách thời gian cho thao tác hoặc request. Chúng có thể tác động lẫn nhau nhưng không phải cùng một timer.

| Cơ chế | Mục đích | Ai quản lý? |
|---|---|---|
| Connect timeout | Giới hạn thời gian chờ kết nối được thiết lập | Ứng dụng/thư viện hoặc API hệ điều hành |
| Read timeout | Giới hạn thời gian chờ dữ liệu đọc | Ứng dụng/thư viện hoặc socket API |
| Write timeout | Giới hạn thời gian chờ ghi tiếp | Ứng dụng/thư viện hoặc socket API |
| Request deadline | Giới hạn tổng thời gian xử lý request | Ứng dụng/framework |
| TCP RTO | Retransmit dữ liệu chưa được ACK | TCP stack trong kernel |
| Persist timer | Kiểm tra receiver đã mở lại zero window chưa | TCP stack trong kernel |
| Keepalive timer | Kiểm tra peer trên kết nối nhàn rỗi | TCP stack trong kernel |
| TIME-WAIT timer | Giữ trạng thái sau khi đóng TCP | TCP stack trong kernel |

Ví dụ, server quảng bá zero window vì ứng dụng đọc chậm. Sender có thể dùng persist probe, trong khi ứng dụng gửi có thể đồng thời hết write timeout. Write timeout không có nghĩa persist timer hết hạn; hai cơ chế đang xử lý hai việc khác nhau.

## 6. Deadline tổng thể và monotonic clock

Một request thường cần một deadline tổng thể, bao trùm nhiều lần đọc/ghi và các bước xử lý. Deadline là thời điểm cuối cùng mà request phải hoàn tất. Trước mỗi thao tác, ứng dụng tính thời gian còn lại:

\[
remaining = deadline - now
\]

Nếu `remaining` nhỏ hơn hoặc bằng 0, request đã hết ngân sách thời gian. Nếu còn thời gian, ứng dụng đặt timeout của thao tác tiếp theo bằng giá trị còn lại, không đặt lại toàn bộ timeout ban đầu.

Nên dùng monotonic clock để đo thời lượng. Đồng hồ hệ thống có thể được đồng bộ hoặc điều chỉnh, làm thời gian lịch tăng/giảm; monotonic clock được thiết kế để đo khoảng thời gian ổn định trong tiến trình.

Ví dụ Python minh họa deadline bao trùm nhiều lần đọc:

```python
import socket
import time


def recv_exact(sock, size, deadline):
    chunks = []
    received = 0

    while received < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("request deadline exceeded")

        sock.settimeout(remaining)
        chunk = sock.recv(size - received)
        if not chunk:
            raise ConnectionError("peer closed before frame completed")

        chunks.append(chunk)
        received += len(chunk)

    return b"".join(chunks)
```

Hàm này đọc đúng số byte đã biết và dùng cùng một deadline cho mọi lần `recv()`. Nếu chỉ đặt lại timeout cố định trước mỗi lần đọc, peer có thể kéo dài tổng thời gian bằng cách gửi dữ liệu rất chậm.

Trong hệ thống thực tế, deadline cần được truyền xuyên qua các lớp gọi, bao gồm connection pool, connect, TLS, write, read và dependency. Mỗi lớp chỉ được tiêu thụ phần ngân sách còn lại.

## 7. Ví dụ Python: đặt timeout cho connect, write và read

Python socket hỗ trợ timeout cho các thao tác blocking thông qua `settimeout()`. Ví dụ sau minh họa cách tách các giai đoạn:

```python
import socket

host = "198.51.100.70"
port = 8080

# Giới hạn thao tác kết nối TCP.
sock = socket.create_connection((host, port), timeout=3.0)

try:
    # Timeout cho các thao tác I/O blocking tiếp theo.
    sock.settimeout(2.0)

    request = b"STATUS?\n"
    sock.sendall(request)

    response = sock.recv(4096)
    if not response:
        raise ConnectionError("server closed the connection")
finally:
    sock.close()
```

Ví dụ này đặt timeout riêng cho connect và I/O, nhưng chưa triển khai deadline tổng thể cho toàn bộ request. `sendall()` cố gửi hết dữ liệu; nếu timeout hoặc lỗi xảy ra, ứng dụng không biết chính xác bao nhiêu byte đã được chấp nhận trước exception. Không nên retry thao tác có tác động chỉ vì `sendall()` báo timeout.

Ngoài ra, phân giải tên qua `getaddrinfo()` có thể xảy ra trước thao tác connect và không nhất thiết chịu cùng timeout của socket. Nếu cần giới hạn toàn bộ DNS + connect + I/O, dùng deadline hoặc cơ chế timeout của thư viện cấp cao bao trùm các bước đó.

## 8. Khác biệt API giữa các ngôn ngữ

Tên và ngữ nghĩa timeout phụ thuộc nền tảng. Không nên giả định một tùy chọn socket có cùng phạm vi ở mọi ngôn ngữ.

| Nền tảng/API | Connect | Read | Write |
|---|---|---|---|
| Python `socket` | `create_connection(..., timeout=...)` hoặc timeout trên socket trước `connect()` | `settimeout()` giới hạn thao tác blocking đọc | `settimeout()` giới hạn thao tác blocking ghi; `sendall()` có ngữ nghĩa riêng về tổng thời gian gửi |
| Java `Socket` | `connect(address, timeout)` | `setSoTimeout()` giới hạn chờ đọc | API `Socket` cổ điển không có write timeout tương đương trực tiếp; thường cần NIO/non-blocking hoặc cơ chế deadline riêng |
| Go `net` | `net.Dialer{Timeout: ...}` hoặc `DialContext` | `SetReadDeadline()` | `SetWriteDeadline()` |
| POSIX socket | Non-blocking `connect()` kết hợp `poll/select/epoll` và `SO_ERROR` | `SO_RCVTIMEO` hoặc poll/deadline ở ứng dụng | `SO_SNDTIMEO` hoặc poll/deadline ở ứng dụng |

Với POSIX, `SO_RCVTIMEO` và `SO_SNDTIMEO` thường giới hạn thời gian một system call blocking. Nếu một phần dữ liệu đã được đọc/ghi, lời gọi có thể trả về số byte đã xử lý thay vì chờ đủ toàn bộ yêu cầu. Chi tiết lỗi và thời điểm timeout phụ thuộc hệ điều hành.

Với non-blocking I/O, `connect()` có thể trả về `EINPROGRESS` thay vì chờ. Ứng dụng theo dõi socket bằng `poll`, `select` hoặc `epoll`, rồi kiểm tra `SO_ERROR` để biết kết nối đã thành công hay thất bại. Deadline do ứng dụng quản lý.

## 9. Retry an toàn sau timeout

Timeout cho biết ứng dụng không nhận được kết quả trong thời gian cho phép; nó không luôn cho biết thao tác chưa xảy ra.

Ví dụ, client gửi yêu cầu tạo thanh toán. Server nhận và xử lý yêu cầu, nhưng response bị mất hoặc đến sau read timeout. Client không biết giao dịch đã hoàn tất hay chưa. Nếu gửi lại yêu cầu mới, server có thể tạo giao dịch thứ hai.

Các nguyên tắc:

- **Đọc:** nếu timeout giữa frame, giữ trạng thái parser khi tiếp tục trên cùng kết nối còn hợp lệ, hoặc đóng kết nối nếu giao thức không thể đồng bộ lại.
- **Ghi:** xác định API có thể đã gửi một phần dữ liệu hay chưa; tránh gửi lại toàn bộ payload mù quáng.
- **Request có tác động:** dùng idempotency key/request ID để server nhận biết retry của cùng một thao tác logic.
- **Deadline:** giới hạn tổng thời gian và số lần retry; không để mỗi lần retry tự cấp một timeout mới vô hạn.
- **Backoff và jitter:** nếu retry lỗi tạm thời, giãn cách các lần thử và tránh nhiều client retry đồng loạt.
- **Hủy kết nối:** nếu trạng thái stream không còn rõ ràng, đóng socket và tạo kết nối mới theo chính sách ứng dụng.

Không phải lỗi timeout nào cũng nên retry. Lỗi xác thực, dữ liệu không hợp lệ hoặc vi phạm quyền thường cần trả lỗi ngay. Retry chỉ phù hợp khi thao tác có thể thực hiện lại an toàn và lỗi có khả năng tạm thời.

## 10. Chẩn đoán connect timeout

Khi connect timeout xảy ra:

1. Xác nhận hostname đã phân giải ra địa chỉ IP nào và DNS mất bao lâu.
2. Xác định ứng dụng có lấy được connection từ pool hay đang mở socket mới.
3. Bắt gói ở client để xem SYN có được phát không.
4. Nếu có SYN, kiểm tra SYN-ACK có quay về không; nếu nhận RST, xác định thiết bị phát reset.
5. Bắt gói ở server để xem SYN có đến và server có phản hồi không.
6. Kiểm tra route, firewall, NAT, listener, backlog và tải server.
7. Đối chiếu thời gian connect timeout với thời điểm TCP SYN retransmission.

Trên Linux:

```bash
# Xem socket và trạng thái TCP
ss -tan

# Kiểm tra dịch vụ đang lắng nghe
ss -ltnp

# Bắt SYN/SYN-ACK/RST đến dịch vụ ví dụ
sudo tcpdump -nn -i any 'host 198.51.100.70 and tcp port 8080'
```

Trên Windows:

```powershell
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

netstat -ano -p tcp
```

`SYN-SENT` ở client cho thấy kết nối chưa hoàn tất; không có nghĩa chắc chắn server đã nhận SYN. `LISTEN` ở server xác nhận socket đang chờ kết nối tại địa chỉ/cổng đó, nhưng vẫn cần kiểm tra đường mạng và firewall.

## 11. Chẩn đoán read timeout

Khi read timeout xảy ra:

1. Xác định ứng dụng đang chờ byte nào hoặc frame nào.
2. Kiểm tra đã nhận một phần dữ liệu chưa; tránh nhầm partial read với EOF.
3. Xem capture có dữ liệu từ peer đến không, có retransmission, duplicate ACK hoặc zero window không.
4. Kiểm tra peer có đang xử lý request, chờ dependency hoặc bị block không.
5. Phân biệt idle timeout giữa hai lần nhận với deadline tổng thể của request.
6. Xác định socket còn dùng được hay framework đã đóng/hủy kết nối sau timeout.

Wireshark có thể dùng các filter:

```text
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.flags.fin == 1
tcp.flags.reset == 1
```

Nếu không có segment dữ liệu mới nhưng TCP vẫn `ESTABLISHED`, có thể peer đang xử lý lâu hoặc ứng dụng không gửi response. Nếu có retransmission, cần điều tra mất gói hoặc ACK. Nếu peer gửi FIN, ứng dụng có thể nhận EOF thay vì timeout; nếu RST, thao tác đọc thường báo reset.

## 12. Chẩn đoán write timeout

Khi write timeout xảy ra, cần xác định sender bị chặn ở đâu:

- Send buffer cục bộ đầy vì dữ liệu chưa được ACK.
- Receiver quảng bá window nhỏ hoặc bằng 0 do ứng dụng đọc chậm.
- Congestion window nhỏ hoặc mạng có mất gói/RTT cao.
- Peer đã đóng hoặc reset kết nối.
- Ứng dụng gửi dữ liệu quá nhanh so với khả năng xử lý của peer.

Trong capture, xem ACK và advertised window do receiver gửi. Các filter hữu ích:

```text
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.analysis.retransmission
tcp.analysis.rto
```

Trên Linux:

```bash
# Thông tin TCP và bộ nhớ socket
ss -tinm

# Bộ đếm retransmission tổng hợp
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts'
```

Nếu receiver quảng bá zero window, hãy kiểm tra ứng dụng nhận có đọc socket không. Nếu `rwnd` còn lớn nhưng sender vẫn không ghi được, xem congestion, RTT, retransmission và trạng thái send buffer. Nếu write timeout xảy ra ngay khi peer reset, xác định RST phát từ endpoint nào.

## 13. Quan sát timeout trong Wireshark

Wireshark phân tích gói tin, không trực tiếp biết timeout cấu hình bên trong ứng dụng. Hãy ghép timestamp trong capture với log ứng dụng để xác định chính xác thao tác nào hết thời gian.

Các display filter hữu ích:

```text
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.rto
tcp.analysis.zero_window
tcp.analysis.window_update
```

Trong một TCP stream, kiểm tra:

- Thời điểm SYN đầu tiên và SYN-ACK.
- Thời điểm bắt tay hoàn tất.
- Thời điểm ứng dụng bắt đầu gửi request (nếu payload có thể quan sát).
- Khoảng thời gian peer im lặng trước khi gửi response.
- Các lần retransmission và ACK tương ứng.
- FIN/RST trước hoặc sau khi ứng dụng ghi nhận timeout.

Nếu ứng dụng timeout ở giây thứ 3 nhưng TCP retransmit SYN tiếp tục sau đó, điều này cho thấy timeout ứng dụng đã hết trước chính sách retry của TCP. Nếu capture không có gói mới trong thời gian read timeout, cần kết hợp log server để biết peer đang xử lý hay không nhận request.

## 14. Thiết kế ngân sách timeout cho một request

Một request có thể được giới hạn bằng deadline tổng thể, sau đó chia ngân sách cho các giai đoạn. Ví dụ request có deadline 5 giây:

| Giai đoạn | Ngân sách ví dụ | Ghi chú |
|---|---:|---|
| DNS + lấy kết nối | 500 ms | Pool có thể dùng kết nối đã mở |
| TCP connect | 1 giây | Chỉ áp dụng nếu cần kết nối mới |
| TLS handshake | 1 giây | Sau khi TCP connect thành công |
| Gửi request | 500 ms | Bao gồm backpressure khi ghi |
| Chờ/đọc response | Phần thời gian còn lại | Không vượt deadline tổng thể |

Đây chỉ là cách chia ngân sách minh họa. Hệ thống cần dựa trên phân phối latency thực tế, mục tiêu dịch vụ và thời gian xử lý phía server. Các giai đoạn có thể chồng lấn hoặc được gộp bởi thư viện; điều quan trọng là tổng request không vượt deadline ngoài ý muốn.

Nếu connect đã tiêu thụ 2 giây trong deadline 5 giây, phần còn lại chỉ là 3 giây cho TLS, write, read và xử lý. Không nên đặt lại read timeout 5 giây sau khi connect đã dùng gần hết ngân sách.

## 15. Những nhầm lẫn thường gặp

- **“Connect timeout hết nghĩa là server không chạy.”** Firewall, route, NAT, DNS, backlog hoặc đường về cũng có thể gây timeout.
- **“Read timeout nghĩa là TCP đã đóng.”** Socket có thể vẫn `ESTABLISHED`; chỉ là không có dữ liệu trong khoảng chờ.
- **“Một lần recv trả ít byte là timeout.”** TCP là byte stream; partial read là hành vi bình thường.
- **“Write thành công nghĩa là server đã xử lý request.”** Thường chỉ có nghĩa dữ liệu đã được chấp nhận vào buffer gửi cục bộ.
- **“Write timeout nghĩa là không có byte nào được gửi.”** Một phần dữ liệu có thể đã được chấp nhận hoặc truyền đi trước khi timeout.
- **“Mỗi lần đọc có timeout 5 giây thì request tối đa 5 giây.”** Nếu timeout được đặt lại sau mỗi lần đọc, tổng thời gian có thể dài hơn nhiều.
- **“TCP RTO và read timeout là một.”** RTO do TCP stack quản lý; read timeout do ứng dụng/API đặt.
- **“Retry sau write/read timeout luôn an toàn.”** Peer có thể đã nhận và xử lý một phần hoặc toàn bộ thao tác; cần idempotency và request ID.

## 16. Ghi nhớ

Connect timeout giới hạn thời gian thiết lập kết nối; read timeout giới hạn thời gian chờ dữ liệu; write timeout giới hạn thời gian chờ ghi tiếp. Cả ba đều khác TCP RTO, persist timer và keepalive. Một thao tác read có thể nhận partial data; một thao tác write có thể đã gửi một phần trước khi timeout. Thành công của lời gọi socket không chứng minh ứng dụng peer đã xử lý dữ liệu.

Hãy dùng deadline tổng thể dựa trên monotonic clock để giới hạn toàn bộ request thay vì đặt lại timeout đầy đủ cho mỗi lần I/O. Khi timeout, ghép log ứng dụng với trạng thái socket và capture để xác định thao tác bị chặn ở đâu. Retry cần có giới hạn, backoff và idempotency phù hợp, đặc biệt khi kết quả ghi hoặc xử lý nghiệp vụ chưa rõ ràng.
