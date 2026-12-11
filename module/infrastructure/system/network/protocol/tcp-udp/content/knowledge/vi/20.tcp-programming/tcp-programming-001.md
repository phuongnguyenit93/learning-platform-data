# Thiết kế TCP client và server tối thiểu

Một chương trình TCP cần tạo socket, thiết lập kết nối, trao đổi dữ liệu và đóng kết nối đúng cách. Ở phía server, ứng dụng tạo socket, bind vào địa chỉ/cổng, listen và accept kết nối đến. Ở phía client, ứng dụng connect đến server rồi gửi và nhận byte. TCP cung cấp luồng byte có thứ tự và tin cậy trong phạm vi kết nối, nhưng không giữ ranh giới của từng lần `send()` hoặc `recv()`.

Bài học này xây dựng một TCP echo server và client nhỏ bằng Python. Hai đầu dùng giao thức framing có tiền tố độ dài 4 byte để biết mỗi thông điệp kết thúc ở đâu. Ví dụ xử lý cả trường hợp `recv()` trả về ít byte hơn yêu cầu, giới hạn kích thước thông điệp, đặt timeout và xử lý peer đóng kết nối.

## 1. Vòng đời của TCP server và client

Một TCP server IPv4 tối thiểu thường đi qua các bước:

1. Tạo socket kiểu `SOCK_STREAM` với họ địa chỉ `AF_INET`.
2. Cấu hình các tùy chọn cần thiết, ví dụ `SO_REUSEADDR` để thuận tiện khởi động lại server.
3. Gọi `bind()` để gắn socket với địa chỉ IP và cổng cục bộ.
4. Gọi `listen()` để chuyển socket sang trạng thái chờ kết nối.
5. Gọi `accept()` để nhận một kết nối; thao tác này trả về socket kết nối riêng cho client đó.
6. Dùng socket kết nối để `recv()` và `sendall()` dữ liệu.
7. Đóng socket kết nối sau khi trao đổi xong; socket lắng nghe tiếp tục nhận kết nối khác.

TCP client thường đơn giản hơn:

1. Tạo socket và gọi `connect()` đến địa chỉ server.
2. Gửi dữ liệu bằng `sendall()`.
3. Đọc phản hồi bằng `recv()` theo giao thức framing đã định nghĩa.
4. Đóng socket khi hoàn tất.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP server
    C->>S: connect() / TCP handshake
    S-->>C: accept() trả socket kết nối
    C->>S: bytes của request
    S->>C: bytes của response
    C->>S: close() / FIN
    S-->>C: đóng kết nối theo TCP
~~~

TCP handshake được hệ điều hành thực hiện trong quá trình `connect()` và `accept()`. Ứng dụng không tự tạo SYN, SYN-ACK hay ACK bằng các lời gọi socket thông thường.

## 2. Phân biệt socket lắng nghe và socket kết nối

Server có hai loại socket với vai trò khác nhau:

| Socket | Được tạo bởi | Vai trò |
|---|---|---|
| Listening socket | `socket()`, `bind()`, `listen()` | Chờ các kết nối TCP mới đến |
| Connected socket | Giá trị trả về từ `accept()` | Trao đổi byte với một client cụ thể |

Một listening socket có thể nhận nhiều kết nối theo thời gian. Mỗi lần `accept()` thành công, server nhận một socket mới và một địa chỉ peer. Socket lắng nghe không được dùng để đọc payload của client.

Trên client, socket được tạo bởi `socket()` và kết nối bằng `connect()`. Hệ điều hành thường tự chọn một cổng nguồn tạm thời (*ephemeral port*) nếu ứng dụng không bind cổng nguồn trước.

## 3. Địa chỉ bind, cổng và backlog

Địa chỉ bind quyết định giao diện mạng nào nhận kết nối:

| Địa chỉ bind | Ý nghĩa |
|---|---|
| `127.0.0.1` | Chỉ nhận kết nối từ máy cục bộ qua loopback |
| `0.0.0.0` | Lắng nghe trên mọi giao diện IPv4 |
| Địa chỉ IP cụ thể | Chỉ lắng nghe trên giao diện có địa chỉ đó |

Khi học và thử nghiệm trên một máy, bind vào `127.0.0.1` là lựa chọn an toàn và dễ kiểm soát. Nếu cần cho máy khác trong LAN kết nối, có thể bind vào địa chỉ LAN hoặc `0.0.0.0`, đồng thời cấu hình firewall và xác thực phù hợp. Không nên mở server ra mọi giao diện nếu không có chủ đích.

Tham số `listen(backlog)` gợi ý kích thước hàng đợi kết nối đang chờ được ứng dụng accept. Nó không phải số client đồng thời tối đa và cũng không tự tạo worker xử lý client. Hệ điều hành có giới hạn và cách diễn giải backlog riêng.

`SO_REUSEADDR` thường hữu ích khi khởi động lại server trong quá trình phát triển. Hành vi chi tiết phụ thuộc hệ điều hành; nó không có nghĩa hai tiến trình luôn có thể bind cùng địa chỉ/cổng theo mọi cấu hình.

## 4. TCP là luồng byte: vì sao cần framing?

Một lần gọi `sendall(b"HELLO")` không đồng nghĩa bên nhận sẽ có đúng một lần `recv()` trả về `b"HELLO"`. TCP chỉ bảo đảm thứ tự byte, không bảo toàn ranh giới lần gửi của ứng dụng.

Ví dụ, client gửi hai lần:

~~~python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
~~~

Server có thể đọc:

- Một lần `recv()` trả về `b"HELLOWORLD"`.
- Hai lần đọc lần lượt `b"HELLO"` và `b"WORLD"`.
- Nhiều lần đọc với các mảnh nhỏ hơn, ví dụ `b"HE"`, `b"LLOW"` và `b"ORLD"`.

Tất cả đều hợp lệ nếu chuỗi byte cuối cùng được giữ nguyên và đúng thứ tự. Vì vậy, giao thức ứng dụng phải định nghĩa cách xác định ranh giới thông điệp (*message framing*).

Các cách framing phổ biến:

| Cách | Mô tả | Khi phù hợp |
|---|---|---|
| Delimiter | Kết thúc bằng newline hoặc ký tự phân cách | Dữ liệu dạng dòng, delimiter có thể escape hoặc không xuất hiện trong payload |
| Length prefix | Header chứa độ dài payload | Payload nhị phân hoặc thông điệp có kích thước thay đổi |
| Fixed length | Mỗi thông điệp có kích thước cố định | Bản ghi có cấu trúc cố định |
| Self-describing format | Định dạng có độ dài/ranh giới riêng | Protocol có parser và quy tắc framing rõ |

Bài thực hành dùng length prefix 4 byte theo thứ tự byte mạng. Header biểu diễn số byte payload bằng unsigned integer 32 bit; payload theo sau header.

~~~text
+--------------------------------+-----------------------------+
| Length: 4 bytes (network order) | Payload: Length bytes       |
+--------------------------------+-----------------------------+
~~~

Ví dụ payload `HELLO` có độ dài 5, nên frame chứa header biểu diễn số 5 rồi đến 5 byte nội dung. Một kết nối có thể mang nhiều frame liên tiếp.

## 5. Đọc đủ số byte cần thiết

`recv(n)` có thể trả về từ 1 đến `n` byte khi dữ liệu đã có sẵn; nó không có nghĩa “đọc đúng n byte”. Nếu ứng dụng cần đủ header hoặc payload, phải lặp lại cho đến khi đủ dữ liệu hoặc phát hiện EOF.

Hàm `recv_exact()` dưới đây xử lý hai trường hợp:

- Peer đóng kết nối trước khi gửi byte nào của phần tiếp theo: trả về `None` để báo EOF sạch tại ranh giới frame.
- Peer đóng kết nối sau khi mới gửi một phần header/payload: phát sinh `ConnectionError` vì frame bị cắt dở.

Nếu yêu cầu đọc bằng 0 byte, hàm trả về `b""`.

## 6. Chương trình TCP echo server và client bằng Python

Ví dụ dưới đây dùng một file `tcp_echo.py` với hai chế độ `server` và `client`. Server xử lý lần lượt từng client để giữ ví dụ ngắn và dễ theo dõi. Nó giới hạn mỗi frame ở 1 MiB và đặt timeout để một peer không giữ socket vô thời hạn.

~~~python
import socket
import struct
import sys

HOST = "127.0.0.1"
PORT = 9000
MAX_FRAME = 1024 * 1024  # 1 MiB


def recv_exact(sock, size):
    """Read exactly size bytes, or return None on clean EOF before any byte."""
    data = bytearray()

    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            if not data:
                return None
            raise ConnectionError("peer closed in the middle of a frame")
        data.extend(chunk)

    return bytes(data)


def send_frame(sock, payload):
    """Send one length-prefixed application message."""
    if len(payload) > MAX_FRAME:
        raise ValueError("message exceeds MAX_FRAME")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def recv_frame(sock):
    """Return one payload, or None when peer closes between frames."""
    header = recv_exact(sock, 4)
    if header is None:
        return None

    (length,) = struct.unpack("!I", header)
    if length > MAX_FRAME:
        raise ValueError("peer announced an oversized frame")

    payload = recv_exact(sock, length)
    if payload is None:
        raise ConnectionError("peer closed before sending the full payload")

    return payload


def run_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen(16)

        print(f"Listening on {HOST}:{PORT}")

        while True:
            conn, peer = listener.accept()
            print(f"Connected: {peer}")

            with conn:
                conn.settimeout(30)

                try:
                    while True:
                        request = recv_frame(conn)
                        if request is None:
                            print(f"Client closed: {peer}")
                            break

                        # Echo exactly the payload received.
                        send_frame(conn, request)

                except (OSError, ValueError) as exc:
                    print(f"Connection ended for {peer}: {exc}")


def run_client(message):
    payload = message.encode("utf-8")

    with socket.create_connection((HOST, PORT), timeout=5) as sock:
        sock.settimeout(5)
        send_frame(sock, payload)

        response = recv_frame(sock)
        if response is None:
            raise ConnectionError("server closed without a response")

        print("Server replied:", response.decode("utf-8"))


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("server", "client"):
        print('Usage: python tcp_echo.py server')
        print('   or: python tcp_echo.py client "message"')
        raise SystemExit(2)

    if sys.argv[1] == "server":
        run_server()
    else:
        message = " ".join(sys.argv[2:]) or "Xin chao TCP"
        run_client(message)


if __name__ == "__main__":
    main()
~~~

Các điểm quan trọng trong ví dụ:

- `AF_INET` chọn IPv4; `SOCK_STREAM` chọn TCP.
- `bind()` gắn server vào địa chỉ và cổng.
- `listen(16)` đặt backlog gợi ý.
- `accept()` trả về socket cho một client.
- `struct.pack("!I", length)` mã hóa độ dài 32 bit theo network byte order (big-endian).
- `sendall()` lặp việc gửi cho đến khi toàn bộ buffer được chuyển cho socket layer hoặc có lỗi.
- `recv_exact()` gom các phần dữ liệu cho đến khi đủ số byte cần thiết.
- `MAX_FRAME` ngăn peer yêu cầu payload quá lớn.
- `settimeout()` giới hạn thời gian chờ cho thao tác socket.
- Các khối `with` đảm bảo socket được đóng khi thoát khỏi phạm vi.

## 7. Chạy thử server và client

Lưu đoạn code thành `tcp_echo.py`. Mở hai terminal trong cùng thư mục.

Terminal thứ nhất:

~~~bash
python tcp_echo.py server
~~~

Kết quả mong đợi:

~~~text
Listening on 127.0.0.1:9000
~~~

Terminal thứ hai:

~~~bash
python tcp_echo.py client "Xin chao TCP"
~~~

Kết quả mong đợi:

~~~text
Server replied: Xin chao TCP
~~~

Terminal server sẽ ghi nhận địa chỉ peer và thời điểm client đóng kết nối. Có thể chạy client nhiều lần; server tiếp tục accept kết nối mới.

Ví dụ chỉ bind loopback nên client phải chạy trên cùng máy. Muốn thử từ máy khác trong LAN, đổi `HOST` sang địa chỉ LAN phù hợp hoặc `0.0.0.0` cho listener, rồi kết nối client đến IP LAN của server. Chỉ mở cổng trên firewall khi cần và chỉ trong mạng bạn kiểm soát.

## 8. Xử lý EOF, close và half-close

Khi peer đóng đầu gửi một cách bình thường, `recv()` trả về `b""`. Với giao thức length-prefix, EOF chỉ sạch nếu xảy ra ở ranh giới giữa hai frame. Nếu header hoặc payload mới chỉ nhận một phần rồi EOF, frame bị cắt và ứng dụng phải xử lý lỗi.

`close()` đóng socket ở phía ứng dụng; TCP thực hiện quy trình đóng tương ứng theo trạng thái kết nối. Một bên có thể gọi `shutdown(socket.SHUT_WR)` để báo không gửi thêm dữ liệu nhưng vẫn tiếp tục nhận phản hồi. Đây là half-close.

Half-close hữu ích trong giao thức mà client gửi xong request rồi báo EOF để server biết request đã hoàn tất, sau đó chờ server trả response. Chỉ dùng khi giao thức ứng dụng định nghĩa rõ ý nghĩa của EOF; với giao thức nhiều frame hai chiều, có thể dùng thông điệp kết thúc riêng.

FIN là đóng có trật tự của một chiều luồng. RST báo kết thúc bất thường hoặc từ chối kết nối. Ứng dụng cần phân biệt EOF, timeout và reset để quyết định có retry, ghi log hay báo lỗi cho người dùng.

## 9. Timeout và xử lý lỗi

Không nên để thao tác mạng chờ vô hạn. Một client tối thiểu thường đặt timeout cho connect và cho các lần đọc/ghi tiếp theo.

| Tình huống | Biểu hiện thường gặp | Cách xử lý |
|---|---|---|
| Server chưa chạy hoặc không reachable | `ConnectionRefusedError`, timeout hoặc lỗi route | Kiểm tra địa chỉ, cổng, listener, firewall và route |
| Peer im lặng quá lâu | `socket.timeout` | Ghi log, hủy thao tác hoặc retry theo deadline |
| Peer đóng giữa frame | `ConnectionError` trong ví dụ | Loại bỏ frame dở; không parse payload thiếu |
| Frame vượt giới hạn | `ValueError` trong ví dụ | Đóng kết nối hoặc trả lỗi protocol; không cấp phát buffer theo độ dài tùy ý |
| Peer reset kết nối | `ConnectionResetError` | Xử lý như kết nối hỏng; xác định request có thể đã được xử lý hay chưa |
| Gửi thành công nhưng không có response | Timeout khi đọc | Trạng thái nghiệp vụ có thể chưa xác định; dùng request ID/status query cho thao tác có tác dụng phụ |

Retry kết nối không đồng nghĩa có thể gửi lại mọi request một cách an toàn. Nếu request tạo tác dụng phụ, client cần request ID hoặc idempotency key để tránh thực hiện trùng khi response bị mất sau khi server đã xử lý.

## 10. Server tuần tự và xử lý nhiều client

Ví dụ ở trên xử lý một client tại một thời điểm. Khi server đang chờ client A gửi dữ liệu, client B có thể đã hoàn thành handshake nhưng phải chờ server accept/đọc tiếp. Đây là cách triển khai dễ hiểu cho bài học, không phải mô hình phục vụ tải cao.

Các cách mở rộng phổ biến:

| Mô hình | Cách hoạt động | Đánh đổi |
|---|---|---|
| Một thread mỗi client | Tạo thread xử lý từng socket được accept | Dễ hiểu nhưng số thread và bộ nhớ tăng theo client |
| Thread pool | Đưa connection/task vào số worker giới hạn | Kiểm soát tài nguyên tốt hơn; cần thiết kế hàng đợi |
| `selectors` / event loop | Theo dõi nhiều socket không blocking | Hiệu quả với nhiều kết nối; logic state machine phức tạp hơn |
| Async I/O | Dùng `asyncio` hoặc framework tương tự | Dễ ghép nhiều thao tác I/O; cần tuân thủ mô hình async |
| Process pool | Tách công việc CPU-bound sang process | Có overhead IPC; không phải giải pháp mặc định cho I/O-bound |

Với server thật, còn cần giới hạn số kết nối, giới hạn kích thước frame, xác thực client, TLS, rate limiting, logging, graceful shutdown và giám sát tài nguyên. Không nên tạo một thread vô hạn cho mỗi kết nối không được kiểm soát.

## 11. Thiết kế protocol ứng dụng trên TCP

Một socket TCP chỉ cung cấp byte stream. Giao thức ứng dụng cần định nghĩa cấu trúc message và hành vi lỗi. Một frame length-prefix 4 byte có thể được mở rộng như sau:

~~~text
+-------------------+----------------+-----------------------+
| Length (4 bytes)  | Message Type   | Payload               |
+-------------------+----------------+-----------------------+
~~~

Nếu length bao gồm cả message type, quy tắc phải được ghi rõ. Các phiên bản protocol có thể thêm version, flags, request ID hoặc mã lỗi. Không nên để parser đoán cấu trúc từ nội dung không rõ ràng.

Những quyết định cần ghi thành đặc tả:

- Byte order của các trường số.
- Độ dài tối đa cho header và payload.
- Cách biểu diễn message type và version.
- Message nào là request, response, event hoặc error.
- Cách ghép response với request khi có nhiều yêu cầu đồng thời.
- Timeout cho request và thời hạn kết nối.
- Cách đóng kết nối bình thường.
- Cách xử lý frame sai định dạng, thiếu byte hoặc version không hỗ trợ.
- Cách xác thực, mã hóa và phân quyền.

Nếu nhiều request cùng tồn tại trên một kết nối, request ID giúp ghép response với request. Tuy nhiên, server/client phải quy định response có thể đến sai thứ tự hay không và ai chịu trách nhiệm ghép chúng. TCP chỉ bảo đảm thứ tự byte, không tự hiểu khái niệm request.

## 12. Bảo mật và vận hành

Một TCP server mở cổng có thể nhận dữ liệu từ bất kỳ peer nào được phép tiếp cận qua mạng. Một số nguyên tắc tối thiểu:

- Bind vào loopback khi chỉ phục vụ tiến trình trên cùng máy.
- Nếu mở ra LAN/Internet, xác thực peer và phân quyền thao tác.
- Dùng TLS khi dữ liệu cần bảo mật trên đường truyền.
- Giới hạn kích thước frame và số kết nối.
- Đặt timeout và deadline cho các bước giao tiếp.
- Không tin độ dài hoặc message type do peer gửi; kiểm tra trước khi xử lý.
- Ghi log lỗi và trạng thái kết nối nhưng tránh ghi secret hoặc payload nhạy cảm.
- Có graceful shutdown để ngừng nhận kết nối mới và đóng các kết nối đang xử lý theo chính sách.

`SO_REUSEADDR` không phải tùy chọn bảo mật. `listen(backlog)` cũng không phải giới hạn đầy đủ cho tài nguyên ứng dụng. Các giới hạn phải được đặt ở tầng server và hệ điều hành phù hợp.

## 13. Quan sát TCP client/server bằng công cụ

### Linux

~~~bash
# Xem socket TCP đang lắng nghe
ss -ltn

# Xem kết nối TCP và trạng thái
ss -tan

# Xem tiến trình đang giữ cổng 9000 (nếu đủ quyền)
sudo ss -ltnp 'sport = :9000'

# Thu packet TCP port 9000
sudo tcpdump -ni lo -s 0 -w tcp-echo.pcap 'tcp port 9000'
~~~

Vì ví dụ bind vào `127.0.0.1`, trên Linux có thể capture loopback `lo`. Nếu chạy trên giao diện LAN, thay bằng tên giao diện đó.

### Windows

~~~powershell
# Xem cổng TCP đang lắng nghe
Get-NetTCPConnection -State Listen -LocalPort 9000

# Xem tiến trình đang lắng nghe cổng 9000
Get-NetTCPConnection -State Listen -LocalPort 9000 |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Tra cứu PID
Get-Process -Id <PID>
~~~

Thay `<PID>` bằng giá trị `OwningProcess` trả về.

### Wireshark

Một số display filter hữu ích:

~~~text
tcp.port == 9000
tcp.flags.syn == 1
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.len > 0
tcp.analysis.retransmission
~~~

Quan sát:

- SYN, SYN-ACK và ACK để xác định handshake.
- Source port tạm thời và destination port 9000.
- Sequence/ACK number để theo dõi byte stream.
- TCP payload và frame length prefix ở tầng ứng dụng.
- FIN/RST để xác định cách kết nối kết thúc.
- Retransmission, duplicate ACK và RTT khi có vấn đề mạng.

Packet capture có thể hiển thị segment khác với ranh giới lần `sendall()` của ứng dụng. Để hiểu message, cần giải mã length prefix ở tầng ứng dụng hoặc xem log client/server.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Giả định một `recv(1024)` đọc đủ một message | Message bị cắt hoặc dính với message kế tiếp | Dùng framing và vòng lặp đọc đủ byte |
| Không giới hạn length prefix | Peer có thể yêu cầu buffer rất lớn | Kiểm tra độ dài trước khi đọc payload |
| Dùng `send()` rồi giả định gửi hết | Có thể chỉ một phần buffer được gửi | Dùng `sendall()` hoặc vòng lặp gửi |
| Không đặt timeout | Client/server có thể chờ vô hạn | Đặt timeout/deadline theo yêu cầu |
| Dùng listening socket để đọc dữ liệu client | Nhầm vai trò socket | Dùng socket do `accept()` trả về |
| Cho rằng TCP ACK nghĩa server đã xử lý nghiệp vụ | Client có thể kết luận thành công quá sớm | Phản hồi ứng dụng xác nhận trạng thái xử lý/commit |
| Retry mọi request khi timeout | Có thể tạo tác dụng phụ trùng | Dùng request ID và idempotency |
| Mở bind `0.0.0.0` mà không kiểm soát | Server có thể lộ ra các giao diện ngoài dự kiến | Chọn địa chỉ bind, firewall và xác thực có chủ đích |
| Xử lý tất cả client tuần tự trong server tải cao | Một client chậm có thể chặn các client khác | Dùng worker pool hoặc I/O bất đồng bộ có giới hạn |

## 15. Checklist trước khi đưa TCP service vào sử dụng

- [ ] Địa chỉ bind và cổng đúng với môi trường triển khai.
- [ ] Listening socket và connected socket được quản lý riêng.
- [ ] Protocol có framing rõ ràng và byte order cố định.
- [ ] Có giới hạn kích thước message và kiểm tra dữ liệu đầu vào.
- [ ] Đọc đủ byte, xử lý EOF và frame bị cắt.
- [ ] Có timeout/deadline cho connect, read và write.
- [ ] Có chính sách giới hạn kết nối và xử lý đồng thời.
- [ ] Retry an toàn với request ID/idempotency khi có tác dụng phụ.
- [ ] Có TLS/xác thực nếu dữ liệu hoặc thao tác cần bảo vệ.
- [ ] Có log, metrics và hướng dẫn chẩn đoán.
- [ ] Có graceful shutdown và giải phóng socket.
- [ ] Đã kiểm thử peer đóng bình thường, reset, timeout và gửi frame sai.

## 16. Tự kiểm tra

1. **Server gọi `listen()` rồi `accept()`.** `accept()` trả về socket kết nối riêng để trao đổi dữ liệu với một peer.
2. **Client gửi hai lần `sendall()`.** Server có thể nhận hai lần, một lần gộp hoặc nhiều phần nhỏ; TCP không bảo toàn ranh giới lần gửi.
3. **`recv(100)` trả về 35 byte.** Đây là hành vi hợp lệ; nếu cần đủ 100 byte, ứng dụng phải tiếp tục đọc.
4. **Peer đóng socket giữa header 4 byte.** Parser phải báo frame không hoàn chỉnh thay vì cố giải mã độ dài thiếu.
5. **Length prefix báo payload 100 MiB nhưng protocol chỉ cho phép 1 MiB.** Server phải từ chối frame trước khi cấp phát hoặc đọc payload quá lớn.
6. **`sendall()` thành công.** Điều này không chứng minh ứng dụng peer đã xử lý hoặc commit request; cần response ở tầng ứng dụng.
7. **Client timeout sau khi gửi lệnh tạo giao dịch.** Kết quả có thể chưa xác định; tra cứu bằng request ID hoặc retry cùng idempotency key.
8. **Một client không gửi thêm dữ liệu.** Timeout và giới hạn kết nối giúp server giải phóng tài nguyên theo chính sách.

TCP client/server tối thiểu cần quản lý đúng vòng đời socket và định nghĩa framing cho luồng byte. `bind()`, `listen()` và `accept()` tạo phía server; `connect()`, `sendall()` và `recv()` tạo phía client. Ứng dụng phải xử lý partial read, EOF, timeout, giới hạn message và lỗi kết nối. TCP đảm bảo luồng byte có thứ tự trong kết nối, còn ranh giới thông điệp, xác nhận nghiệp vụ, bảo mật và chính sách retry vẫn thuộc thiết kế ứng dụng.
