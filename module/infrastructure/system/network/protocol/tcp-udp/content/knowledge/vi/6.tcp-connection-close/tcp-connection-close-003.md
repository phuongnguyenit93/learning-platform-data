# Phân biệt đóng chiều gửi với đóng toàn bộ socket

TCP là giao thức truyền luồng byte hai chiều. Sau khi kết nối được thiết lập, mỗi đầu có thể vừa gửi vừa nhận dữ liệu độc lập. Vì vậy, “ngừng gửi dữ liệu” và “kết thúc socket” là hai thao tác khác nhau. Một chương trình có thể đóng riêng chiều gửi để báo rằng nó đã gửi xong, trong khi vẫn tiếp tục nhận phản hồi từ peer. Cách làm này được gọi là **half-close** (đóng một nửa kết nối).

Hiểu rõ sự khác nhau giữa `shutdown()` và `close()` giúp thiết kế giao thức ứng dụng đúng, tránh mất dữ liệu cuối luồng, tránh deadlock khi hai bên cùng chờ nhau và phân tích chính xác FIN/RST trong packet capture.

Sau bài học, bạn có thể:

- Phân biệt chiều gửi và chiều nhận trong một kết nối TCP full-duplex.
- Giải thích ý nghĩa của FIN, EOF, `shutdown()` và `close()`.
- Dùng half-close để báo hết dữ liệu gửi nhưng vẫn nhận phản hồi.
- Nhận biết khi nào ứng dụng đã đóng descriptor/socket và khi nào TCP đã kết thúc hoàn toàn.
- Phân tích FIN, ACK, RST và các trạng thái đóng kết nối trong Wireshark.

## 1. TCP là kết nối hai chiều độc lập

### 1.1. Full-duplex trong TCP

Một kết nối TCP có hai luồng dữ liệu logic:

- Luồng từ A đến B: A gửi byte, B nhận byte.
- Luồng từ B đến A: B gửi byte, A nhận byte.

Hai luồng này hoạt động độc lập. A có thể ngừng gửi trong khi B vẫn tiếp tục gửi dữ liệu cho A. Tương tự, B có thể ngừng gửi mà vẫn nhận dữ liệu từ A.

Ví dụ, một client gửi yêu cầu đến server. Sau khi gửi hết phần request, client có thể báo “tôi sẽ không gửi thêm byte nào nữa”, nhưng vẫn giữ chiều nhận mở để nhận kết quả từ server. Server đọc đến EOF ở chiều request, xử lý dữ liệu, sau đó gửi response về client.

### 1.2. FIN đóng một chiều

Trong TCP, FIN là tín hiệu cho biết bên gửi sẽ không gửi thêm dữ liệu trên chiều đó. FIN tiêu thụ một số thứ tự sequence number, vì vậy nó được xác nhận bằng ACK như dữ liệu TCP.

Khi A gửi FIN đến B:

- B biết A đã kết thúc chiều gửi A → B.
- B vẫn có thể gửi dữ liệu theo chiều B → A.
- B có thể tiếp tục đọc những byte đã được A gửi trước FIN; TCP bảo toàn thứ tự byte.
- Ứng dụng ở B thường nhận EOF khi đã đọc hết dữ liệu trước FIN.

FIN không có nghĩa là “cả kết nối đã biến mất ngay lập tức”. Nó chỉ kết thúc một hướng truyền. Để đóng cả hai hướng một cách bình thường, hai đầu thường lần lượt kết thúc chiều gửi của mình và trao đổi FIN/ACK.

## 2. `shutdown()` và `close()` khác nhau thế nào?

### 2.1. `shutdown()` thay đổi trạng thái giao tiếp của socket

`shutdown()` yêu cầu hệ điều hành ngừng một hoặc cả hai hướng giao tiếp trên socket đang mở. Trong API socket kiểu Berkeley/POSIX, tham số thường gặp là:

| Giá trị | Ý nghĩa |
|---|---|
| `SHUT_RD` | Tắt chiều nhận ở socket cục bộ. |
| `SHUT_WR` | Tắt chiều gửi ở socket cục bộ; TCP gửi FIN sau dữ liệu đã xếp hàng. |
| `SHUT_RDWR` | Tắt cả chiều gửi và chiều nhận ở socket cục bộ. |

Tên hằng số và API tương đương có thể khác theo ngôn ngữ hoặc nền tảng. Trên Windows Winsock, các giá trị tương ứng thường là `SD_RECEIVE`, `SD_SEND` và `SD_BOTH`.

Điểm quan trọng là `shutdown(SHUT_WR)` không giải phóng socket descriptor. Ứng dụng vẫn có thể gọi `recv()` để đọc dữ liệu từ peer sau khi đã ngừng gửi.

### 2.2. `close()` giải phóng tham chiếu đến socket

`close()` đóng file descriptor trên hệ thống kiểu POSIX. Sau khi descriptor cuối cùng tham chiếu đến socket được đóng, ứng dụng không còn dùng descriptor đó để gửi hoặc nhận dữ liệu nữa. TCP stack tiếp tục xử lý việc kết thúc kết nối theo trạng thái giao thức và cấu hình socket.

Trên hệ điều hành khác, tên API có thể là `closesocket()` (Winsock). Ý nghĩa ở mức ứng dụng tương tự: giải phóng socket handle, sau đó hệ điều hành quản lý phần teardown còn lại.

Không nên coi `close()` là một lệnh “gửi FIN và lập tức xóa kết nối”. Lệnh giải phóng handle ở phía ứng dụng và quá trình TCP FIN/ACK trên mạng là hai việc liên quan nhưng không đồng thời kết thúc trong một bước. Với mặc định thông thường và dữ liệu đã được xử lý đúng, hệ điều hành thường thực hiện đóng có trật tự; hành vi cụ thể còn phụ thuộc dữ liệu đang chờ gửi, trạng thái socket và tùy chọn linger.

### 2.3. So sánh nhanh

| Thao tác | Chiều gửi | Chiều nhận | Socket/descriptor |
|---|---|---|---|
| `shutdown(SHUT_WR)` | Ngừng gửi; TCP kết thúc chiều gửi bằng FIN | Vẫn có thể nhận | Vẫn mở để đọc và quản lý socket |
| `shutdown(SHUT_RD)` | Vẫn có thể gửi | Ứng dụng tắt chiều nhận cục bộ | Vẫn mở |
| `shutdown(SHUT_RDWR)` | Ngừng gửi | Tắt nhận cục bộ | Handle vẫn tồn tại cho đến khi đóng |
| `close()` / `closesocket()` | Ứng dụng không tiếp tục gửi qua handle đã đóng | Ứng dụng không tiếp tục nhận qua handle đã đóng | Giải phóng handle/descriptor; TCP teardown tiếp tục theo quy tắc hệ điều hành |

`shutdown(SHUT_RD)` và `shutdown(SHUT_RDWR)` không tương đương với việc gửi FIN từ cả hai phía. FIN là tín hiệu TCP về chiều gửi; tắt khả năng đọc ở ứng dụng là quyết định cục bộ. Nếu cần kết thúc giao thức một cách có trật tự, ứng dụng thường phối hợp `shutdown(SHUT_WR)`, đọc phản hồi/EOF rồi `close()`.

## 3. Half-close hoạt động như thế nào?

### 3.1. Trình tự phổ biến

Giả sử client A gửi một yêu cầu cho server B. A không cần gửi thêm dữ liệu sau request nhưng vẫn cần nhận response.

```text
Client A                                      Server B
   |                                             |
   |------------- Request bytes ---------------->|  A gửi request
   |                                             |
   |------------- FIN -------------------------->|  A shutdown(SHUT_WR)
   |<------------ ACK ---------------------------|  B xác nhận FIN
   |                                             |
   |                               B đọc hết request, nhận EOF
   |                                             |
   |<------------ Response bytes ---------------|  B gửi phản hồi
   |<------------ FIN --------------------------|  B kết thúc chiều gửi
   |------------- ACK -------------------------->|  A xác nhận FIN
   |                                             |
   |  A đọc hết response và nhận EOF             |
   |                                             |
```

Trong ví dụ này, client đã gửi FIN ở chiều A → B ngay sau request. Server vẫn gửi response theo chiều B → A. Khi server gửi FIN, client nhận EOF sau khi đọc hết response. Hai hướng đã được kết thúc, dù các bước FIN/ACK có thể diễn ra gần nhau và trạng thái TCP chính xác phụ thuộc thứ tự sự kiện.

### 3.2. EOF có ý nghĩa gì?

Ở nhiều API socket dạng stream, khi peer gửi FIN và ứng dụng đã đọc hết các byte trước FIN, thao tác `recv()`/`read()` trả về 0 byte. Đây là dấu hiệu EOF trên chiều nhận đó.

EOF không phải là một byte dữ liệu đặc biệt được truyền qua mạng. Nó là cách API thông báo rằng peer đã kết thúc chiều gửi của mình và không còn byte nào nữa trên luồng đó.

Nếu `recv()` trả về dữ liệu, ứng dụng cần xử lý số byte thực tế nhận được. Một lần `recv()` không bảo đảm trả về toàn bộ request hoặc toàn bộ response. TCP là byte stream, vì vậy ứng dụng phải tự xác định ranh giới thông điệp bằng độ dài, delimiter hoặc quy tắc framing riêng.

### 3.3. Khi nào half-close hữu ích?

- **Gửi request có độ dài thay đổi:** client gửi đến hết request rồi half-close để server biết không còn byte request nào nữa.
- **Giao thức kiểu producer/consumer:** một bên kết thúc luồng dữ liệu đầu vào nhưng vẫn cần nhận kết quả xử lý.
- **Proxy hoặc gateway:** một hướng dữ liệu đã kết thúc nhưng hướng còn lại vẫn cần chuyển tiếp dữ liệu đang đến.
- **Truyền dữ liệu rồi chờ xác nhận cuối:** bên gửi báo hết nội dung và vẫn giữ socket để nhận trạng thái hoàn tất.

Half-close hữu ích khi ứng dụng cần một tín hiệu EOF rõ ràng mà vẫn phải duy trì chiều phản hồi.

## 4. Ví dụ Python: gửi xong request nhưng vẫn nhận response

Ví dụ sau dùng TCP loopback để minh họa. Server đọc request cho đến EOF, sau đó gửi phản hồi. Client gửi request, gọi `shutdown(socket.SHUT_WR)`, rồi tiếp tục đọc cho đến khi server đóng chiều gửi.

```python
import socket
import threading

HOST = "127.0.0.1"
PORT = 50007
server_ready = threading.Event()

def run_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen(1)
        server_ready.set()

        conn, peer = listener.accept()
        with conn:
            request_parts = []
            while True:
                chunk = conn.recv(4096)
                if chunk == b"":       # EOF: client đã gửi FIN
                    break
                request_parts.append(chunk)

            request = b"".join(request_parts)
            response = b"Da nhan: " + request
            conn.sendall(response)
            # Rời khối with sẽ đóng socket và kết thúc chiều gửi server.

def run_client():
    with socket.create_connection((HOST, PORT)) as sock:
        sock.sendall(b"hello server")
        sock.shutdown(socket.SHUT_WR)  # Không gửi thêm; vẫn có thể recv()

        response_parts = []
        while True:
            chunk = sock.recv(4096)
            if chunk == b"":           # EOF từ chiều gửi của server
                break
            response_parts.append(chunk)

        print(b"".join(response_parts).decode("utf-8"))

thread = threading.Thread(target=run_server, daemon=True)
thread.start()
server_ready.wait()
run_client()
thread.join()
```

Kết quả dự kiến:

```text
Da nhan: hello server
```

Điểm cần quan sát:

1. `sendall()` gửi toàn bộ byte request mà socket có thể chấp nhận; ứng dụng không được giả định một lần `send()` luôn gửi hết.
2. `shutdown(SHUT_WR)` kết thúc chiều gửi của client bằng FIN sau dữ liệu đã gửi trước đó.
3. Server đọc đến khi `recv()` trả về `b""`, tức đã nhận hết request.
4. Server gửi response trong chiều ngược lại; client vẫn nhận bình thường dù đã shutdown chiều gửi.
5. Khi server đóng socket sau khi gửi response, client đọc hết dữ liệu rồi nhận EOF.

Ví dụ dùng `with` để tự đóng socket khi rời khối. Trong chương trình thật, cần xử lý ngoại lệ, timeout, hủy kết nối và giới hạn kích thước request để tránh giữ tài nguyên vô hạn.

## 5. Điều gì xảy ra nếu dùng `close()` ngay sau khi gửi?

### 5.1. Không còn handle để đọc phản hồi

Nếu client gửi request rồi gọi `close()` ngay, ứng dụng không còn handle để gọi `recv()` và đọc response trên socket đó. TCP stack có thể tiếp tục quá trình đóng theo quy tắc của hệ điều hành, nhưng chương trình đã từ bỏ khả năng nhận dữ liệu qua handle vừa đóng.

Đây là khác biệt thực tế quan trọng: `shutdown(SHUT_WR)` giữ socket cho chiều nhận; `close()` giải phóng handle và ứng dụng không thể dùng handle đó để nhận phản hồi.

### 5.2. Đóng descriptor không nhất thiết kết thúc socket ngay

Trên POSIX, một socket có thể được tham chiếu bởi nhiều descriptor sau `dup()`, hoặc được chia sẻ qua tiến trình sau `fork()`. Đóng một descriptor chỉ giảm số tham chiếu; socket vẫn còn mở nếu descriptor khác vẫn giữ tham chiếu đến nó.

Một số thư viện cũng tạo wrapper hoặc file object giữ tham chiếu đến socket. Ví dụ Python `socket.makefile()` tạo file object dùng chung socket; đóng một đối tượng chưa chắc giải phóng socket cho đến khi các tham chiếu liên quan được đóng.

Vì vậy, khi kiểm tra vì sao kết nối vẫn tồn tại sau một lệnh `close()`, hãy xác minh còn descriptor hoặc wrapper nào giữ socket hay không.

### 5.3. Dữ liệu đang chờ gửi và linger

TCP có thể còn dữ liệu đã được ứng dụng đưa vào send buffer nhưng chưa được peer xác nhận. Khi ứng dụng đóng socket, hành vi xử lý dữ liệu đang chờ phụ thuộc trạng thái TCP, hệ điều hành và tùy chọn `SO_LINGER`.

- Với hành vi đóng có trật tự thông thường, TCP stack cố gắng hoàn tất việc gửi dữ liệu đã xếp hàng rồi thực hiện FIN theo quy tắc giao thức.
- Nếu bật linger với thời gian chờ hữu hạn, thao tác đóng có thể chờ một khoảng thời gian để dữ liệu được gửi/được xác nhận; cách chờ và kết quả timeout phụ thuộc nền tảng.
- Cấu hình linger với thời gian bằng 0 thường yêu cầu đóng abortive, có thể khiến kết nối bị reset (RST) và dữ liệu chưa được giao bị mất.

Không nên dùng `SO_LINGER` với giá trị 0 như cách đóng nhanh mặc định nếu ứng dụng cần đảm bảo peer nhận đủ dữ liệu. Đây là lựa chọn thay đổi ngữ nghĩa đóng kết nối và cần được kiểm thử trên nền tảng triển khai.

## 6. Đóng có trật tự và đóng bất thường

### 6.1. FIN và RST không giống nhau

| Cờ TCP | Ý nghĩa | Hành vi phía peer |
|---|---|---|
| FIN | Bên gửi kết thúc chiều gửi một cách có trật tự | Peer xác nhận FIN; dữ liệu đã gửi trước FIN vẫn được giao theo thứ tự nếu kết nối không gặp lỗi khác. |
| RST | Reset kết nối, thường do lỗi hoặc đóng abortive | Peer được thông báo kết nối bị hủy; dữ liệu chưa đọc/chưa được giao có thể bị mất. |

FIN là một phần của quy trình TCP bình thường. RST thường biểu thị kết thúc bất thường hoặc từ chối kết nối, nhưng cần xem ngữ cảnh trước khi kết luận nguyên nhân. Ví dụ, ứng dụng có thể chủ động abortive close; hệ điều hành cũng có thể gửi RST khi nhận segment không phù hợp với trạng thái socket.

### 6.2. FIN/ACK không phải lúc nào cũng xuất hiện thành bốn packet riêng biệt

Mô tả phổ biến về đóng TCP gồm bốn bước: FIN, ACK, FIN, ACK. Đây là mô hình dễ học khi mỗi đầu kết thúc chiều gửi ở thời điểm khác nhau.

Trong capture thực tế:

- ACK có thể được gộp với FIN của chiều ngược lại.
- Một đầu có thể đã gửi FIN trước đó do half-close.
- FIN có thể được gửi sau khi dữ liệu cuối cùng trong cùng một segment.
- Retransmission có thể khiến FIN xuất hiện nhiều lần nếu ACK bị mất.
- Packet capture có thể bắt đầu giữa chừng và không thấy đầy đủ handshake hoặc teardown.

Vì thế, hãy đọc sequence number, acknowledgment number, hướng truyền và trạng thái TCP thay vì chỉ đếm số packet có cờ FIN.

### 6.3. TIME_WAIT

Sau khi đóng có trật tự, một đầu TCP có thể đi vào trạng thái TIME_WAIT để bảo đảm ACK cuối có cơ hội được truyền lại nếu FIN trước đó bị gửi lại, đồng thời tránh nhầm segment cũ với kết nối mới có cùng bộ bốn địa chỉ/cổng.

Trong mô hình đóng chủ động phổ biến, phía gửi FIN cuối cùng thường đi vào TIME_WAIT. Tuy nhiên, ứng dụng không nên dựa vào giả định rằng một vai trò client/server cố định luôn giữ trạng thái này; bên nào hoàn tất quy trình đóng theo thứ tự tương ứng có thể là bên vào TIME_WAIT.

TIME_WAIT là trạng thái TCP do hệ điều hành quản lý sau khi ứng dụng đã đóng socket. Nó không có nghĩa ứng dụng còn có thể đọc hoặc ghi dữ liệu qua descriptor đã đóng.

## 7. Những lỗi thiết kế thường gặp

### 7.1. Hai bên cùng chờ EOF trước khi gửi

Giả sử client chỉ gửi FIN sau khi nhận EOF từ server, trong khi server chỉ gửi FIN sau khi nhận EOF từ client. Cả hai đều chờ đối phương kết thúc chiều gửi trước, nên không bên nào gửi FIN. Kết nối có thể chờ vô hạn.

Để tránh deadlock, giao thức ứng dụng phải xác định rõ bên nào kết thúc chiều gửi trước, hoặc dùng thông điệp kết thúc request/response có framing rõ ràng. Timeout và hủy kết nối cũng cần được thiết kế.

### 7.2. Coi một lần `recv()` là toàn bộ thông điệp

TCP không giữ ranh giới giữa các lần `send()`. Một request có thể được chia thành nhiều lần `recv()`, hoặc nhiều request có thể đến chung một lần đọc. EOF chỉ báo peer không gửi thêm byte trên chiều đó; nó không thay thế framing nếu một kết nối mang nhiều thông điệp.

### 7.3. Gọi `shutdown(SHUT_RDWR)` quá sớm

Nếu client đã gọi `shutdown(SHUT_RDWR)` ngay sau khi gửi request, ứng dụng không còn sử dụng chiều nhận để đọc response. Nếu mục tiêu là gửi xong request nhưng cần kết quả, hãy shutdown riêng chiều gửi bằng `SHUT_WR`/`SD_SEND`.

### 7.4. Cho rằng `close()` luôn gửi RST

Đóng socket không đồng nghĩa với reset. Với cấu hình thông thường, TCP thường kết thúc có trật tự bằng FIN. RST có thể xuất hiện do trạng thái không hợp lệ, dữ liệu chưa đọc trong một số tình huống, hoặc cấu hình abortive linger. Hãy xem packet capture và tùy chọn socket thay vì suy luận từ tên hàm.

## 8. Phân tích half-close trong Wireshark

Khi phân tích một phiên TCP, hãy:

1. Lọc theo luồng bằng `tcp.stream eq N` (thay `N` bằng số luồng cần xem).
2. Xác định endpoint nào gửi FIN trước và chiều của FIN.
3. Kiểm tra ACK xác nhận FIN; FIN tiêu thụ một sequence number.
4. Sau FIN đầu tiên, xem peer có tiếp tục gửi dữ liệu theo chiều ngược lại hay không.
5. Tìm thời điểm ứng dụng phía nhận có thể nhận EOF sau khi đọc hết dữ liệu trước FIN.
6. Kiểm tra FIN thứ hai, ACK cuối và trạng thái TIME_WAIT nếu capture/telemetry có hiển thị.
7. Nếu xuất hiện RST, kiểm tra packet trước đó, trạng thái ứng dụng và tùy chọn linger để xác định liệu kết nối bị reset chủ động hay do lỗi.

Một số bộ lọc hữu ích:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.flags.ack == 1
tcp.stream eq 0
```

Các filter trên tìm packet theo cờ hoặc luồng. Để phân biệt half-close với full close, cần quan sát cả hai hướng và dữ liệu xuất hiện sau FIN đầu tiên.

## 9. Quy tắc thực hành

- Dùng `shutdown(SHUT_WR)` khi ứng dụng cần báo hết dữ liệu gửi nhưng vẫn cần nhận phản hồi.
- Đọc đến EOF nếu giao thức ứng dụng dùng việc kết thúc chiều gửi để đánh dấu hết request.
- Dùng `close()`/`closesocket()` khi ứng dụng đã hoàn tất sử dụng socket và muốn giải phóng handle.
- Đảm bảo mọi descriptor, wrapper hoặc file object giữ socket đều được quản lý và đóng đúng lúc.
- Không giả định `close()` đã hoàn tất FIN/ACK trước khi hàm trả về; TCP teardown có thể tiếp tục trong kernel.
- Chỉ dùng abortive close/RST khi ứng dụng thực sự muốn hủy kết nối và chấp nhận mất dữ liệu chưa giao.
- Thiết kế giao thức để hai phía không cùng chờ EOF theo cách tạo deadlock.
- Dùng framing, timeout và xử lý lỗi rõ ràng; TCP EOF không thay thế ranh giới thông điệp trong mọi giao thức.

## 10. Tự kiểm tra

**Tình huống 1:** Client gửi xong request và cần chờ server trả response. Nên gọi `shutdown(SHUT_WR)` hay `close()`? Vì sao?

**Gợi ý:** Dùng `shutdown(SHUT_WR)` để gửi FIN trên chiều client → server nhưng vẫn giữ socket cho phép nhận dữ liệu theo chiều server → client.

**Tình huống 2:** Server nhận FIN từ client. Server có bắt buộc phải đóng socket ngay không?

**Gợi ý:** Không. FIN chỉ kết thúc chiều gửi của client. Server có thể đọc hết dữ liệu còn lại, xử lý request và tiếp tục gửi response.

**Tình huống 3:** Một packet capture cho thấy client gửi FIN, server ACK rồi gửi thêm dữ liệu. Đây có phải lỗi giao thức TCP không?

**Gợi ý:** Không. Đây là hành vi half-close hợp lệ: client đã kết thúc chiều gửi, còn server vẫn có thể truyền dữ liệu theo chiều ngược lại.

**Tình huống 4:** Ứng dụng gọi `close()` nhưng packet capture không thấy FIN ngay lập tức. Cần kiểm tra gì?

**Gợi ý:** Kiểm tra còn descriptor hoặc wrapper tham chiếu đến socket hay không, trạng thái socket, dữ liệu đang chờ gửi và cấu hình `SO_LINGER`. Cũng cần xác nhận capture được đặt đúng giao diện và đúng thời điểm.

## Kết luận

TCP full-duplex có hai chiều gửi/nhận độc lập. `shutdown(SHUT_WR)` kết thúc riêng chiều gửi bằng FIN nhưng giữ socket để ứng dụng tiếp tục nhận dữ liệu; peer có thể đọc đến EOF rồi vẫn gửi phản hồi. `close()` giải phóng handle/descriptor và ứng dụng không còn dùng handle đó, trong khi TCP stack tiếp tục teardown theo trạng thái và cấu hình. Phân biệt đúng hai thao tác, cùng FIN, RST, EOF và TIME_WAIT, giúp xây dựng giao thức request/response an toàn và đọc packet capture chính xác.
