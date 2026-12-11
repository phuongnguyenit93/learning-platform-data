# EOF khi đọc và dữ liệu còn lại trong bộ đệm

TCP cung cấp một luồng byte có thứ tự cho ứng dụng. Khi peer kết thúc chiều gửi bằng cách gửi FIN, TCP ghi nhận rằng sẽ không còn byte mới nào đến từ chiều đó. Tuy nhiên, ứng dụng có thể vẫn còn dữ liệu đã nhận trước FIN đang chờ trong receive buffer. Vì vậy, một lần gọi `recv()` không nhất thiết trả về EOF ngay khi FIN vừa đến.

Ứng dụng đọc được các byte đã xếp hàng trước. Chỉ sau khi dữ liệu trước FIN đã được tiêu thụ hết, thao tác đọc tiếp theo mới báo kết thúc luồng bằng giá trị trả về đặc biệt của API: `recv()` trả về 0 byte trong socket TCP; Python trả về `b""`. Đây là EOF ở chiều nhận. Kết nối TCP có thể vẫn còn chiều ngược lại hoạt động nếu ứng dụng chỉ đóng một nửa kết nối.

Sau bài học, bạn có thể:

- Giải thích mối quan hệ giữa FIN của TCP và EOF mà ứng dụng quan sát khi đọc socket.
- Phân biệt FIN đã đến với việc ứng dụng đã đọc hết dữ liệu còn trong receive buffer.
- Viết vòng lặp đọc TCP xử lý partial reads và EOF đúng cách.
- Giải thích half-close và vì sao một chiều có thể kết thúc trong khi chiều kia vẫn gửi dữ liệu.
- Phân biệt EOF trên TCP với datagram UDP rỗng, timeout và lỗi reset kết nối.
- Chẩn đoán tình huống ứng dụng đọc thiếu dữ liệu hoặc chờ mãi vì không xử lý EOF.

## 1. EOF là dấu hiệu kết thúc một chiều của luồng TCP

TCP là giao thức song công toàn phần (*full-duplex*): hai đầu có thể gửi dữ liệu độc lập theo hai chiều. Mỗi chiều có không gian số thứ tự riêng và có thể kết thúc độc lập.

Khi một ứng dụng không còn dữ liệu để gửi, nó có thể yêu cầu TCP đóng chiều gửi. TCP gửi một segment có cờ **FIN**. FIN tiêu thụ một vị trí trong sequence space, giống SYN; peer xác nhận FIN bằng ACK. Sau khi TCP nhận FIN đúng thứ tự, nó biết rằng peer sẽ không gửi thêm byte nào trong chiều đó.

Ở API socket kiểu luồng, trạng thái kết thúc này được biểu diễn bằng EOF khi ứng dụng đọc. EOF không phải một byte đặc biệt nằm trong payload. Nó là kết quả đọc do TCP stack cung cấp khi chiều nhận đã kết thúc và dữ liệu đã nhận trước đó không còn trong hàng đợi đọc.

```text
Peer gửi                         Ứng dụng nhận
   |                                  |
   |  DATA: "Hello"                  |
   |--------------------------------->|  dữ liệu được xếp vào receive buffer
   |                                  |
   |  FIN                             |
   |--------------------------------->|  TCP ghi nhận kết thúc chiều gửi
   |                                  |
   |                         recv() -> "Hello"
   |                         recv() -> b"" / 0 byte (EOF)
```

Sơ đồ mô tả trường hợp đơn giản khi toàn bộ dữ liệu đã đến và được đọc. Trong thực tế, dữ liệu có thể đến thành nhiều segment, được đọc thành nhiều lần và FIN có thể đến khi ứng dụng vẫn còn dữ liệu chưa đọc.

## 2. FIN đến không có nghĩa receive buffer đã rỗng

TCP bảo toàn thứ tự byte. Nếu peer gửi dữ liệu rồi gửi FIN, FIN đứng sau các byte đã gửi trong sequence space của chiều đó. TCP stack chỉ đưa luồng dữ liệu lên ứng dụng theo thứ tự. Dữ liệu trước FIN có thể đã được nhận và nằm trong receive buffer nhưng ứng dụng chưa kịp đọc.

Ví dụ peer gửi 10.000 byte rồi gửi FIN. Ứng dụng gọi `recv(4096)` nhiều lần. Một cách chia kết quả có thể là:

| Lần đọc | Kết quả | Ý nghĩa |
|---:|---:|---|
| 1 | 4096 byte | Có dữ liệu sẵn trong receive buffer |
| 2 | 4096 byte | Còn dữ liệu đã nhận đang chờ |
| 3 | 1808 byte | Đọc hết 10.000 byte trước FIN |
| 4 | 0 byte | Không còn dữ liệu trước FIN; chiều gửi của peer đã kết thúc |

Các kích thước trả về thực tế có thể khác. `recv(n)` có thể trả về ít hơn `n` byte ngay cả khi peer chưa đóng kết nối, bởi TCP là luồng byte và API trả về số byte hiện có theo điều kiện của hệ điều hành. Ứng dụng không được giả định một lần `recv(4096)` luôn trả đủ 4096 byte.

Điều quan trọng là **dữ liệu đã nhận được đọc trước EOF**. Nếu ứng dụng dừng đọc ngay khi biết peer đã gửi FIN hoặc khi một sự kiện báo socket readable xuất hiện, nó có thể bỏ sót dữ liệu đang nằm trong buffer.

### Receive buffer và thứ tự giao cho ứng dụng

Receive buffer là vùng đệm do TCP stack quản lý cho socket. Khi segment đến, TCP kiểm tra sequence number, xử lý dữ liệu trùng lặp hoặc sai thứ tự, rồi cung cấp luồng byte liên tục cho ứng dụng. Các byte chưa đủ điều kiện giao theo thứ tự có thể được giữ lại trong bộ nhớ đệm của TCP.

Khi FIN được chấp nhận sau tất cả byte trước nó trong luồng, TCP ghi nhận trạng thái kết thúc chiều nhận. Nếu ứng dụng chưa đọc hết byte đã xếp hàng, các byte đó vẫn được trả về trước khi API báo EOF. Do đó, thời điểm FIN đến trên mạng và thời điểm ứng dụng quan sát EOF có thể cách nhau đáng kể nếu ứng dụng đọc chậm.

## 3. Đọc TCP đúng cách: partial read và EOF

Một vòng lặp đọc TCP cần xử lý ba trường hợp chính:

1. API trả về một số byte lớn hơn 0: xử lý đúng số byte vừa nhận rồi tiếp tục đọc.
2. API trả về 0 byte với yêu cầu đọc có độ dài lớn hơn 0: peer đã kết thúc chiều gửi một cách có trật tự và dữ liệu trước FIN đã được đọc hết.
3. API báo lỗi: xử lý theo loại lỗi, chẳng hạn kết nối bị reset hoặc socket bị đóng cục bộ.

### Ví dụ Python

```python
def read_until_eof(sock):
    chunks = []

    while True:
        data = sock.recv(4096)

        if data == b"":
            # TCP peer đã kết thúc chiều gửi và buffer đã được đọc hết.
            break

        chunks.append(data)

    return b"".join(chunks)
```

Ví dụ này đọc đến EOF rồi ghép các phần thành một khối dữ liệu. Với dữ liệu lớn, không nên giữ toàn bộ nội dung trong RAM; hãy xử lý hoặc ghi từng phần ngay khi nhận được.

```python
def copy_until_eof(sock, output_file):
    total = 0

    while True:
        data = sock.recv(4096)
        if data == b"":
            return total

        output_file.write(data)
        total += len(data)
```

Hai ví dụ giả định socket đang ở chế độ blocking và không có timeout được cấu hình. Nếu socket non-blocking, thao tác đọc có thể báo `BlockingIOError`/`EAGAIN` khi hiện chưa có dữ liệu; đó không phải EOF. Nếu có timeout, timeout cũng là một trạng thái khác EOF.

Không gọi `recv(0)` để kiểm tra EOF: yêu cầu đọc 0 byte có thể trả về chuỗi rỗng ngay cả khi kết nối vẫn đang mở. Hãy dùng kích thước đọc lớn hơn 0 và diễn giải kết quả theo đúng loại socket.

## 4. Half-close: đóng một chiều, giữ chiều còn lại

TCP hỗ trợ đóng một nửa kết nối (*half-close*). Một ứng dụng có thể báo rằng nó không gửi thêm dữ liệu, nhưng vẫn tiếp tục nhận dữ liệu từ peer.

Ví dụ, một client gửi yêu cầu rồi báo kết thúc chiều gửi bằng `shutdown(SHUT_WR)`. Server đọc đến EOF, biết rằng yêu cầu đã kết thúc, sau đó gửi phản hồi về cho client. Client tiếp tục đọc phản hồi đến khi server cũng đóng chiều gửi.

```text
Client                                      Server
  |                                           |
  |  Request bytes                            |
  |------------------------------------------>|
  |                                           |
  |  FIN (shutdown chiều gửi của client)      |
  |------------------------------------------>|
  |                                           |  đọc hết request
  |                                           |  recv() -> EOF
  |                                           |
  |  Response bytes                           |
  |<------------------------------------------|
  |                                           |
  |  FIN (server kết thúc chiều gửi)          |
  |<------------------------------------------|
  |                                           |
  |  recv() -> EOF                             |
  |                                           |
```

Trong Python, client có thể làm như sau:

```python
import socket

with socket.create_connection(("127.0.0.1", 9000)) as sock:
    sock.sendall(b"request body")
    sock.shutdown(socket.SHUT_WR)

    response_parts = []
    while True:
        part = sock.recv(4096)
        if part == b"":
            break
        response_parts.append(part)

    response = b"".join(response_parts)
    print(response)
```

`shutdown(SHUT_WR)` báo TCP không còn dữ liệu để gửi theo chiều từ client. Nó không đóng chiều nhận, vì vậy client vẫn có thể nhận phản hồi. Trong ví dụ, `with` sẽ đóng socket khi thoát khối; lúc đó vòng đời socket cục bộ kết thúc.

Ở phía server, vòng lặp nhận đến EOF có thể xác định yêu cầu đã kết thúc:

```python
def handle_client(conn):
    request_parts = []

    while True:
        part = conn.recv(4096)
        if part == b"":
            break
        request_parts.append(part)

    request = b"".join(request_parts)
    response = process_request(request)
    conn.sendall(response)
    conn.shutdown(socket.SHUT_WR)
```

Đây là ví dụ minh họa. Trong server thực tế, cần xử lý ngoại lệ, giới hạn kích thước yêu cầu, xác thực dữ liệu và tránh ghép khối dữ liệu không giới hạn vào RAM.

### `shutdown()` khác `close()` như thế nào?

- `shutdown(SHUT_WR)` kết thúc chiều gửi của socket, thường khiến TCP gửi FIN sau dữ liệu đã xếp hàng để gửi. Socket vẫn có thể đọc.
- `shutdown(SHUT_RD)` tắt việc nhận ở phía cục bộ theo hành vi của hệ điều hành; nó không phải cách yêu cầu peer gửi EOF.
- `shutdown(SHUT_RDWR)` tắt cả hai chiều ở mức socket.
- `close()` giải phóng một tham chiếu đến socket/file descriptor. Khi TCP stack thực sự đóng kết nối phụ thuộc trạng thái socket, các tham chiếu còn lại và cấu hình như linger; không nên coi `close()` là phép đồng nghĩa chính xác với `shutdown(SHUT_WR)`.

Trong giao thức ứng dụng, half-close hữu ích khi một phía cần dùng EOF để đánh dấu kết thúc phần yêu cầu nhưng vẫn mong nhận kết quả ở chiều ngược lại.

## 5. EOF khác timeout và reset như thế nào?

Ứng dụng cần phân biệt kết thúc có trật tự với việc tạm thời không có dữ liệu hoặc kết nối bị lỗi.

| Tình huống | Điều ứng dụng quan sát | Ý nghĩa |
|---|---|---|
| TCP peer gửi FIN và dữ liệu trước FIN đã được đọc hết | `recv(n)` với `n > 0` trả về 0; Python trả `b""` | EOF: peer kết thúc chiều gửi có trật tự |
| Chưa có byte mới, peer chưa gửi FIN | Blocking `recv()` tiếp tục chờ; non-blocking có thể báo `EAGAIN`/`BlockingIOError` | Chưa có dữ liệu; luồng vẫn có thể mở |
| Timeout được cấu hình hết hạn | API báo timeout hoặc lỗi tương ứng | Hết thời gian chờ; không chứng minh peer đã đóng |
| Peer gửi RST hoặc kết nối bị reset | Thường nhận lỗi như `ECONNRESET`/`ConnectionResetError`; chi tiết phụ thuộc trạng thái và hệ điều hành | Kết nối bị hủy bất thường |
| Ứng dụng đóng socket cục bộ | Các thao tác tiếp theo trên socket đó không còn hợp lệ hoặc báo lỗi | Tài nguyên cục bộ đã được đóng |

FIN biểu thị kết thúc có trật tự của một chiều TCP. RST biểu thị hủy/reset trạng thái kết nối. Khi có RST, ứng dụng không nên coi lỗi reset là một EOF bình thường hoặc mặc định dữ liệu nghiệp vụ đã hoàn tất.

### Vì sao `recv()` có thể báo readable khi không còn payload?

Trong API multiplexing như `select()`, `poll()` hoặc `epoll`, socket TCP có thể được báo sẵn sàng đọc khi:

- Có dữ liệu đang chờ trong receive buffer.
- Peer đã đóng chiều gửi và ứng dụng có thể đọc EOF.
- Có một số trạng thái lỗi cần được ứng dụng quan sát.

Vì thế, sự kiện readable chỉ có nghĩa thao tác đọc sẽ không phải chờ theo cùng cách như khi socket hoàn toàn chưa có gì để báo. Nó không đảm bảo lần đọc tiếp theo trả về payload có độ dài lớn hơn 0. Ứng dụng phải gọi `recv()` và kiểm tra kết quả.

Với event loop dùng edge-triggered I/O, cần tuân thủ quy tắc đọc đến khi không còn dữ liệu sẵn sàng hoặc nhận `EAGAIN`, đồng thời ghi nhận EOF để tránh chờ một sự kiện mới sẽ không đến. Cách triển khai chi tiết phụ thuộc API và hệ điều hành.

## 6. TCP EOF không giống datagram UDP rỗng

Hai API có thể trả về một giá trị biểu diễn không có byte payload, nhưng ý nghĩa giao thức khác nhau:

| Đặc tính | TCP stream socket | UDP datagram socket |
|---|---|---|
| Đơn vị dữ liệu | Luồng byte liên tục | Datagram độc lập |
| `recv()`/`recvfrom()` trả 0 byte | EOF nếu yêu cầu đọc có độ dài lớn hơn 0 và dữ liệu trước FIN đã hết | Có thể là datagram hợp lệ có payload rỗng |
| Kết thúc peer | FIN đóng một chiều của luồng | UDP không có FIN hay EOF ở tầng giao vận |
| Lần nhận kế tiếp | Sau EOF có trật tự, không có byte mới từ chiều đó | Có thể nhận datagram tiếp theo, kể cả datagram rỗng |

Vì vậy, không nên dùng cùng một vòng lặp hoặc cùng cách diễn giải cho TCP và UDP nếu chỉ dựa vào độ dài dữ liệu trả về. Với UDP, cần biết có datagram nào được nhận và payload của nó dài bao nhiêu; payload rỗng không có nghĩa là peer đã đóng socket.

## 7. Dùng EOF để đóng khung thông điệp ứng dụng

Vì TCP là luồng byte, ứng dụng cần một quy tắc xác định khi nào một thông điệp hoặc nội dung đã hoàn tất. Một số giao thức có thể dùng EOF làm dấu kết thúc nội dung nếu mỗi kết nối chỉ mang một nội dung theo chiều đó. Cách này đơn giản nhưng thường không phù hợp khi cần gửi nhiều thông điệp liên tiếp trên cùng một kết nối.

Các cách đóng khung phổ biến gồm:

- **Độ dài cố định:** mỗi bản tin có kích thước đã biết.
- **Trường độ dài:** header ứng dụng khai báo số byte của phần nội dung; bên nhận đọc đủ số byte đó.
- **Dấu phân cách:** một chuỗi byte đặc biệt đánh dấu kết thúc, với quy tắc escape nếu dấu đó có thể xuất hiện trong nội dung.
- **EOF:** bên gửi kết thúc chiều gửi để báo không còn byte nào cho nội dung hiện tại.

Nếu dùng EOF để đóng khung, ứng dụng phải bảo đảm peer thực sự sẽ half-close sau khi gửi nội dung. Nếu peer vẫn giữ chiều gửi mở để chờ phản hồi hoặc gửi thông điệp khác, bên nhận có thể chờ mãi. Nếu dùng trường độ dài hoặc dấu phân cách, EOF thường được xem là kết thúc sớm hoặc dữ liệu bị thiếu nếu chưa nhận đủ nội dung theo quy tắc.

Ví dụ, một server đọc yêu cầu đến EOF phù hợp với giao thức một yêu cầu mỗi kết nối. Với HTTP/1.1, việc xác định độ dài body thường dựa vào framing của HTTP như Content-Length hoặc chunked transfer coding; không thể mặc định mọi phản hồi HTTP kết thúc bằng TCP FIN. EOF chỉ là một trong những dấu hiệu kết thúc mà giao thức ứng dụng có thể sử dụng trong điều kiện xác định.

## 8. Chẩn đoán dữ liệu còn lại trong buffer

Khi ứng dụng có vẻ nhận thiếu dữ liệu hoặc không nhận ra kết thúc, hãy kiểm tra từ TCP đến logic ứng dụng:

1. **Xác nhận FIN trong capture:** tìm segment có cờ FIN ở đúng chiều dữ liệu. Xác định FIN có được ACK hay không.
2. **Kiểm tra dữ liệu đứng trước FIN:** so sánh Sequence Number, payload length và ACK để biết các byte trước FIN đã được nhận liên tục chưa.
3. **Kiểm tra vòng lặp đọc:** xác nhận ứng dụng tiếp tục đọc sau mỗi partial read và chỉ dừng khi `recv()` trả về 0 với buffer size lớn hơn 0.
4. **Kiểm tra giới hạn ứng dụng:** tìm xem code có dừng sau một lần `recv()`, giả định một lần đọc trả đủ yêu cầu, hoặc bỏ dữ liệu sau khi phát hiện FIN không.
5. **Phân biệt FIN với RST:** FIN là đóng có trật tự một chiều; RST thường làm thao tác socket báo lỗi.
6. **Kiểm tra timeout và event loop:** timeout, `EAGAIN` và sự kiện readable không phải EOF. Đảm bảo code xử lý riêng từng trạng thái.

### Wireshark filter hữu ích

| Display filter | Mục đích |
|---|---|
| `tcp.flags.fin == 1` | Tìm TCP segment có cờ FIN |
| `tcp.flags.reset == 1` | Tìm TCP segment có cờ RST |
| `tcp.len > 0` | Tìm segment mang payload TCP |
| `tcp.stream == 0` | Xem một luồng TCP cụ thể; thay `0` bằng số stream cần kiểm tra |
| `tcp.analysis.retransmission` | Tìm segment Wireshark nhận diện là retransmission |

Trong một luồng cụ thể, chọn Follow TCP Stream để xem dữ liệu hai chiều theo thứ tự tái lắp ráp của Wireshark. Sau đó đối chiếu với packet list để tìm FIN, RST và các segment dữ liệu cuối cùng. Follow TCP Stream là góc nhìn đã tái lắp ráp, vì vậy cần xem packet gốc khi điều tra mất gói, retransmission hoặc segment đến sai thứ tự.

## 9. Bài thực hành

### Bài 1: quan sát dữ liệu trước EOF

Chạy một TCP server cục bộ nhận dữ liệu bằng vòng lặp `recv(4)` và in độ dài mỗi phần. Từ client gửi một chuỗi dài hơn 4 byte rồi gọi `shutdown(SHUT_WR)`. Quan sát server đọc nhiều phần trước khi `recv()` trả về 0. Giải thích vì sao FIN không xóa dữ liệu đã nhận trong buffer.

### Bài 2: half-close và phản hồi

Tạo server đọc đến EOF, sau đó gửi một phản hồi. Client gửi yêu cầu, gọi `shutdown(SHUT_WR)` rồi tiếp tục đọc phản hồi đến EOF. Xác nhận cả hai chiều có thể kết thúc ở thời điểm khác nhau.

### Bài 3: phân biệt EOF với timeout

Chạy client với socket timeout. Thử hai trường hợp: server vẫn giữ kết nối mở nhưng chưa gửi dữ liệu; server gửi FIN sau khi gửi một số byte. Ghi lại khác biệt giữa timeout và `recv()` trả về dữ liệu rồi `b""`.

### Bài 4: so sánh FIN và RST

Trong môi trường lab do bạn kiểm soát, quan sát một kết nối được đóng có trật tự và một kết nối bị reset. So sánh cờ FIN/RST trong Wireshark và cách ứng dụng nhận biết kết quả. Hành vi chi tiết khi reset có thể phụ thuộc trạng thái socket và hệ điều hành.

### Bài 5: phân biệt TCP EOF với UDP datagram rỗng

Gửi một datagram UDP có payload rỗng và nhận nó bằng `recvfrom()`. So sánh với TCP peer gửi FIN sau dữ liệu. Giải thích vì sao kết quả rỗng của UDP là một datagram, còn kết quả rỗng của TCP stream biểu thị EOF trong điều kiện đọc hợp lệ.

## 10. Những nhầm lẫn thường gặp

- **“Nhận FIN là phải bỏ dữ liệu còn trong buffer.”** Không đúng. TCP cung cấp các byte trước FIN theo thứ tự; ứng dụng đọc chúng trước khi thấy EOF.
- **“Một lần `recv(4096)` luôn trả đủ 4096 byte.”** Không đúng. TCP là luồng byte; một lần đọc có thể trả ít byte hơn yêu cầu.
- **“`recv()` trả 0 nghĩa là timeout.”** Không đúng với TCP stream khi yêu cầu đọc có độ dài lớn hơn 0. Timeout được báo theo cách riêng của API.
- **“EOF đóng cả hai chiều TCP.”** Không đúng. FIN kết thúc chiều gửi của peer; chiều ngược lại vẫn có thể hoạt động.
- **“FIN và RST đều là đóng bình thường.”** Không đúng. FIN đóng có trật tự một chiều; RST reset kết nối bất thường.
- **“Socket readable nghĩa là chắc chắn có payload.”** Không đúng. Readable cũng có thể báo rằng đọc sẽ trả EOF hoặc trạng thái lỗi.
- **“UDP trả payload rỗng nghĩa là peer đóng.”** Không đúng. UDP có datagram rỗng hợp lệ và không có FIN/EOF ở tầng giao vận.
- **“EOF luôn là cách tốt nhất để phân định thông điệp.”** Không đúng. Nó phù hợp với một số giao thức một chiều hoặc một nội dung mỗi kết nối; nhiều giao thức cần trường độ dài hoặc dấu phân cách.

## 11. Kiểm tra mức độ nắm vững

Trước khi chuyển sang bài tiếp theo, hãy tự trả lời:

- [ ] FIN báo hiệu điều gì đối với chiều gửi của peer?
- [ ] Vì sao ứng dụng có thể vẫn đọc được dữ liệu sau khi FIN đã đến?
- [ ] Khi nào `recv(n)` trên TCP stream trả về 0 byte?
- [ ] Vì sao phải xử lý partial reads thay vì giả định một lần đọc đủ dữ liệu?
- [ ] `shutdown(SHUT_WR)` khác `close()` như thế nào ở mức ý nghĩa?
- [ ] Half-close cho phép ứng dụng thực hiện quy trình nào?
- [ ] Phân biệt EOF, timeout, `EAGAIN` và reset kết nối ra sao?
- [ ] Vì sao sự kiện readable không nhất thiết có payload?
- [ ] Vì sao `recvfrom()` trả payload rỗng trên UDP không có nghĩa là EOF?
- [ ] Khi nào EOF có thể dùng làm dấu kết thúc thông điệp ứng dụng?

Bạn đã nắm vững chủ đề khi có thể giải thích vì sao TCP giữ lại và giao cho ứng dụng các byte đứng trước FIN, viết vòng lặp đọc đến EOF đúng cách và xử lý được half-close mà không nhầm với timeout, reset hoặc datagram UDP rỗng.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| EOF (End of File) | Kết quả đọc báo chiều TCP nhận đã kết thúc và dữ liệu trước FIN đã được tiêu thụ hết |
| FIN | Cờ TCP báo bên gửi không còn dữ liệu để gửi theo chiều đó |
| Receive buffer | Bộ đệm chứa byte TCP đã nhận đang chờ ứng dụng đọc |
| Partial read | Một lần đọc trả về ít byte hơn kích thước ứng dụng yêu cầu |
| Half-close | Đóng một chiều TCP trong khi vẫn giữ chiều còn lại có thể sử dụng |
| `shutdown(SHUT_WR)` | Kết thúc chiều gửi của socket |
| RST | Cờ TCP yêu cầu reset kết nối |
| Blocking I/O | Thao tác đọc có thể chờ đến khi dữ liệu, EOF hoặc lỗi xuất hiện |
| EAGAIN / EWOULDBLOCK | Trạng thái non-blocking cho biết hiện chưa có dữ liệu để đọc |
| Framing | Quy tắc tầng ứng dụng xác định ranh giới hoặc độ dài thông điệp trên luồng byte |
