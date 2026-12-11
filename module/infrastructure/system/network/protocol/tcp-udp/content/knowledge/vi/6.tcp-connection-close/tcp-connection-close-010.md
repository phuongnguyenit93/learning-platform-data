# Dọn tài nguyên khi ứng dụng lỗi hoặc tiến trình kết thúc

Một kết nối TCP có thể còn tồn tại trong hệ điều hành ngay cả khi ứng dụng gặp lỗi hoặc tiến trình đã kết thúc. Khi ứng dụng đóng socket đúng cách, hệ điều hành giải phóng tài nguyên của tiến trình và thực hiện quá trình đóng TCP phù hợp. Nếu ứng dụng bị crash, bị buộc dừng hoặc máy mất điện, việc đóng có thể diễn ra đột ngột; peer có thể chỉ phát hiện sự cố sau khi timeout hoặc nhận một gói RST.

Muốn xử lý kết nối bền vững, cần phân biệt vòng đời của socket trong ứng dụng với trạng thái kết nối TCP trong kernel. Ứng dụng chịu trách nhiệm kết thúc phiên giao thức, đóng mọi tham chiếu đến socket và giải phóng tài nguyên liên quan. Kernel quản lý FIN, ACK, retransmission và các trạng thái TCP còn lại sau khi ứng dụng đóng socket.

Sau bài học, bạn có thể:

- Phân biệt đóng socket có trật tự, đóng đột ngột và mất kết nối do máy hoặc mạng ngừng hoạt động.
- Giải thích `close`, `shutdown`, FIN, RST và vai trò của `SO_LINGER`.
- Mô tả điều gì xảy ra với socket khi tiến trình thoát hoặc crash.
- Nhận biết socket còn tham chiếu, `CLOSE_WAIT`, `FIN_WAIT_2` và `TIME_WAIT`.
- Thiết kế cleanup an toàn khi ứng dụng gặp lỗi, timeout hoặc bị hủy.
- Dùng `ss`, `lsof`, `netstat` và PowerShell để tìm socket bị giữ lại hoặc tài nguyên không được giải phóng.

## 1. Hai vòng đời cần phân biệt

Một socket TCP có hai góc nhìn:

- **Tài nguyên tiến trình:** socket được ứng dụng tham chiếu bằng file descriptor trên Unix-like hoặc socket handle trên Windows. Ứng dụng cần đóng các tham chiếu khi không còn sử dụng.
- **Trạng thái TCP trong kernel:** kernel quản lý kết nối, số thứ tự, dữ liệu đang chờ, FIN/ACK, retransmission và các trạng thái đóng. Trạng thái này có thể tiếp tục tồn tại một thời gian sau khi ứng dụng đã gọi `close`.

Vì vậy, “ứng dụng đã đóng socket” không đồng nghĩa “mọi trạng thái TCP biến mất ngay lập tức”. Ví dụ, phía chủ động đóng thường đi qua `TIME_WAIT` sau khi hoàn tất trao đổi FIN. Đây là trạng thái TCP hợp lệ để xử lý segment cũ và hỗ trợ retransmission FIN cuối cùng, không tự động chứng minh có rò rỉ file descriptor.

```text
Ứng dụng                         Hệ điều hành / TCP
   |                                     |
   | close(socket)                       |
   |------------------------------------>|
   |                                     | Đóng tham chiếu của ứng dụng
   |                                     | Gửi FIN hoặc kết thúc theo lỗi
   |                                     | Duy trì trạng thái TCP cần thiết
   |                                     | Hoàn tất FIN/ACK và TIME_WAIT nếu phù hợp
```

## 2. Đóng kết nối có trật tự: FIN và ACK

Trong trường hợp bình thường, ứng dụng kết thúc giao tiếp, gửi dữ liệu cuối cùng nếu cần rồi đóng socket. TCP thực hiện đóng từng chiều. Một đầu cuối gửi `FIN` để thông báo rằng nó không còn byte nào cần gửi theo chiều đó. Peer xác nhận bằng `ACK`; peer vẫn có thể gửi dữ liệu theo chiều ngược lại cho đến khi chính nó đóng chiều gửi.

Ví dụ, client gửi yêu cầu xong và gọi `shutdown(SHUT_WR)` hoặc đóng socket. Server nhận FIN, đọc hết dữ liệu đã đến và có thể gửi phản hồi cuối trước khi đóng chiều gửi của mình.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: FIN (client không gửi thêm)
    S->>C: ACK
    Note over S: Server vẫn có thể gửi phản hồi
    S->>C: Dữ liệu phản hồi cuối
    S->>C: FIN (server không gửi thêm)
    C->>S: ACK
    Note over C,S: Hai chiều TCP đã đóng
```

Đây là lý do TCP hỗ trợ **half-close**: một phía có thể kết thúc chiều gửi mà vẫn tiếp tục nhận. FIN không có nghĩa là cả kết nối hai chiều lập tức biến mất.

## 3. `shutdown()` và `close()` khác nhau thế nào?

Hai lời gọi có mục đích khác nhau trên các API socket phổ biến:

| Lời gọi | Tác dụng chính |
|---|---|
| `shutdown(SHUT_WR)` | Ngừng gửi dữ liệu trên chiều gửi; TCP phát FIN sau dữ liệu đã xếp hàng theo quy tắc của stack. Socket vẫn có thể nhận dữ liệu. |
| `shutdown(SHUT_RD)` | Ngừng nhận dữ liệu ở phía ứng dụng; hành vi đối với dữ liệu đến sau đó phụ thuộc hệ điều hành và API. |
| `shutdown(SHUT_RDWR)` | Tắt cả hai chiều giao tiếp trên socket. |
| `close()` / `closesocket()` | Đóng một tham chiếu file descriptor hoặc socket handle của tiến trình. Khi tham chiếu cuối cùng được đóng, kernel giải phóng socket ứng dụng và xử lý kết nối TCP theo trạng thái hiện tại. |

Nếu giao thức ứng dụng cần nhận phản hồi sau khi đã gửi xong yêu cầu, `shutdown(SHUT_WR)` thường hữu ích: client báo hết dữ liệu gửi nhưng vẫn đọc cho đến EOF hoặc khi nhận đủ phản hồi. Chỉ gọi `close()` ngay sau khi gửi có thể làm ứng dụng không còn cơ hội đọc phản hồi.

Ví dụ Python minh họa một client gửi yêu cầu, kết thúc chiều gửi rồi đọc phản hồi:

```python
import socket


def request(host, port, payload):
    with socket.create_connection((host, port), timeout=5) as sock:
        sock.settimeout(5)
        sock.sendall(payload)
        sock.shutdown(socket.SHUT_WR)

        chunks = []
        while True:
            data = sock.recv(4096)
            if not data:
                break
            chunks.append(data)

        return b"".join(chunks)
```

Ví dụ giả định giao thức server trả lời sau khi nhận EOF từ client. Giao thức khác có thể cần dấu kết thúc thông điệp hoặc trường độ dài thay vì half-close. Timeout được đặt để ứng dụng không chờ vô hạn nếu peer không phản hồi.

## 4. Điều gì xảy ra khi ứng dụng gọi `close()`?

Khi ứng dụng gọi `close()` trên socket TCP, kernel đóng tham chiếu của tiến trình. Nếu đây là tham chiếu cuối cùng và kết nối đang hoạt động, kernel thường thực hiện đóng có trật tự: dữ liệu đã được xếp hàng có thể tiếp tục được gửi, sau đó FIN được phát theo quy tắc của TCP stack. Peer nhận FIN sẽ thấy EOF khi đọc hết dữ liệu đã đến.

Tuy nhiên, cần nhớ:

- Thành công từ `close()` không chứng minh peer đã nhận dữ liệu cuối cùng.
- Nó cũng không chứng minh ứng dụng peer đã đọc hoặc xử lý dữ liệu.
- Dữ liệu đang nằm trong bộ đệm gửi có thể chưa đến đích khi ứng dụng đã đóng tham chiếu.
- Lỗi xảy ra trong quá trình gửi hoặc đóng có thể khiến một phần dữ liệu không được giao.

Nếu kết quả nghiệp vụ quan trọng, ứng dụng cần phản hồi ở tầng giao thức hoặc xác nhận nghiệp vụ. Không nên xem `send()` hoặc `close()` thành công là bằng chứng giao dịch đã được hoàn tất ở phía bên kia.

## 5. Đóng đột ngột: RST và `SO_LINGER`

`RST` (reset) báo rằng kết nối bị đặt lại thay vì kết thúc theo trình tự FIN thông thường. Peer thường nhận lỗi kết nối bị reset khi đang đọc hoặc ghi. RST có thể xuất hiện trong nhiều tình huống, chẳng hạn kết nối không có trạng thái phù hợp, ứng dụng chủ động abort hoặc một thiết bị mạng tạo reset.

Một cách phổ biến để yêu cầu đóng TCP theo kiểu abortive trên một số API là đặt `SO_LINGER` với `l_onoff` bật và `l_linger` bằng 0 trước khi đóng. Khi đó, stack thường gửi RST và loại bỏ dữ liệu chưa được gửi thay vì chờ đóng có trật tự. Cú pháp và chi tiết có thể khác theo hệ điều hành.

Ví dụ C theo kiểu POSIX:

```c
struct linger option;
option.l_onoff = 1;
option.l_linger = 0;
setsockopt(fd, SOL_SOCKET, SO_LINGER, &option, sizeof(option));
close(fd);
```

Đóng abortive có thể hữu ích khi ứng dụng cần hủy ngay một kết nối lỗi hoặc không muốn peer tiếp tục dùng một phiên không còn hợp lệ. Nhưng nếu dùng không đúng, nó có thể làm mất dữ liệu đang chờ gửi và khiến peer không nhận được kết thúc giao thức mong đợi. Không nên bật chế độ này như mặc định cho mọi socket.

Nếu `SO_LINGER` được bật với thời gian chờ dương, hành vi chờ đóng và thời điểm lời gọi trả về phụ thuộc nền tảng. Ứng dụng vẫn cần timeout tổng thể và không được giả định rằng peer đã xử lý dữ liệu chỉ vì lời gọi đóng đã chờ.

## 6. Khi tiến trình kết thúc hoặc crash

### 6.1. Tiến trình thoát bình thường

Khi tiến trình kết thúc, hệ điều hành thu hồi các file descriptor hoặc socket handle còn thuộc tiến trình. Nếu socket không còn tham chiếu nào khác, kernel xử lý việc đóng TCP. Điều này giúp tránh việc socket tồn tại vô hạn chỉ vì ứng dụng đã thoát.

Tuy nhiên, quá trình kết thúc tiến trình không thay thế việc đóng phiên ở tầng ứng dụng. Nếu ứng dụng cần gửi thông điệp “hoàn tất”, flush dữ liệu, ghi trạng thái giao dịch hoặc thông báo lỗi cho peer, nó phải thực hiện trước khi thoát trong phần cleanup có kiểm soát.

### 6.2. Tiến trình bị crash hoặc buộc dừng

Khi tiến trình crash, bị kill hoặc runtime bị dừng đột ngột, các hàm cleanup của ứng dụng như `finally`, destructor hoặc callback đóng phiên có thể không chạy. Hệ điều hành vẫn thu hồi các handle của tiến trình khi kết thúc, nhưng ứng dụng không có cơ hội hoàn tất giao thức hoặc ghi log cuối cùng.

Nếu kernel còn hoạt động và có thể xử lý socket, peer có thể nhận FIN hoặc RST tùy trạng thái socket, dữ liệu chưa đọc, cấu hình linger và hành vi của TCP stack. Nếu máy bị mất điện, kernel panic hoặc đường mạng biến mất, không có bảo đảm rằng FIN/RST được gửi; peer có thể chỉ phát hiện qua retransmission timeout, keepalive hoặc timeout ở tầng ứng dụng.

Do đó, ba trường hợp cần phân biệt:

| Sự kiện | Khả năng quan sát ở peer | Hệ quả |
|---|---|---|
| Ứng dụng đóng socket có trật tự | Thường nhận FIN và EOF sau khi đọc hết dữ liệu | Peer có thể hoàn tất phiên giao thức |
| Tiến trình bị dừng khi kernel vẫn hoạt động | Có thể nhận FIN hoặc RST tùy trạng thái và cấu hình | Phiên có thể kết thúc mà không có thông điệp nghiệp vụ cuối |
| Máy hoặc đường mạng mất đột ngột | Không nhất thiết có FIN/RST | Peer có thể chờ retransmission, keepalive hoặc timeout |

### 6.3. Socket được chia sẻ hoặc nhân bản

Trên Unix-like, file descriptor có thể được nhân bản bằng `dup()` hoặc được kế thừa qua `fork()`. Nhiều descriptor có thể cùng tham chiếu đến một socket kernel. Đóng một descriptor không nhất thiết đóng socket nếu còn descriptor khác đang giữ tham chiếu.

Điều này thường gây nhầm lẫn trong ứng dụng dùng nhiều tiến trình: tiến trình cha đóng socket nhưng tiến trình con vẫn giữ bản sao, nên FIN chưa được gửi và peer tiếp tục thấy kết nối mở. Cần xác định tiến trình nào sở hữu từng tham chiếu và đóng bản sao không còn dùng ở tất cả các nhánh thực thi.

Trong ứng dụng đa luồng, một luồng kết thúc không đồng nghĩa toàn bộ tiến trình kết thúc. Socket vẫn có thể được luồng khác hoặc thành phần khác sử dụng. Cần quản lý quyền sở hữu socket rõ ràng để tránh đóng nhầm hoặc giữ socket quá lâu.

## 7. Các trạng thái TCP thường gặp khi cleanup

Sau khi đóng, socket có thể đi qua một số trạng thái TCP. Những trạng thái này giúp xác định đầu nào đã đóng và đầu nào còn giữ tài nguyên:

| Trạng thái | Ý nghĩa vận hành |
|---|---|
| `ESTABLISHED` | Kết nối đang hoạt động; cả hai chiều có thể truyền dữ liệu |
| `FIN-WAIT-1` | Đầu cuối đã gửi FIN và đang chờ ACK hoặc FIN từ peer |
| `FIN-WAIT-2` | FIN của đầu cục bộ đã được xác nhận; đang chờ peer kết thúc chiều gửi còn lại |
| `CLOSE-WAIT` | Đã nhận FIN từ peer; ứng dụng cục bộ chưa đóng chiều gửi/socket của mình |
| `LAST-ACK` | Đầu cuối đã gửi FIN sau khi nhận FIN từ peer và đang chờ ACK cuối |
| `TIME-WAIT` | Đầu cuối chờ hết thời gian quy định để xử lý segment cũ và retransmission FIN |
| `CLOSED` | Không còn trạng thái kết nối TCP hoạt động |

Luồng đóng thông thường khi client chủ động đóng:

```mermaid
stateDiagram-v2
    [*] --> ESTABLISHED
    ESTABLISHED --> FIN_WAIT_1: gửi FIN
    FIN_WAIT_1 --> FIN_WAIT_2: nhận ACK
    FIN_WAIT_2 --> TIME_WAIT: nhận FIN và gửi ACK
    TIME_WAIT --> [*]: hết thời gian chờ
```

Ở phía peer, khi nhận FIN, nó thường chuyển sang `CLOSE-WAIT`. Nếu ứng dụng peer không đóng socket, trạng thái `CLOSE-WAIT` có thể tồn tại lâu dài. Đây thường là dấu hiệu ứng dụng chưa xử lý EOF hoặc đường code cleanup bị thiếu.

`TIME_WAIT` thường là trạng thái bình thường ở phía chủ động đóng. Số lượng `TIME_WAIT` lớn có thể phản ánh nhiều kết nối ngắn được tạo và đóng liên tục; cần xem tốc độ tạo kết nối và kiến trúc pooling trước khi kết luận có rò rỉ.

## 8. Thiết kế cleanup an toàn trong ứng dụng

Một luồng cleanup tốt cần hoạt động cả khi thành công, lỗi I/O, timeout hoặc hủy tác vụ. Một số nguyên tắc:

1. **Xác định quyền sở hữu socket:** quy định thành phần nào tạo socket và thành phần nào phải đóng nó. Tránh nhiều nơi cùng đóng hoặc không nơi nào chịu trách nhiệm.
2. **Đóng trong mọi nhánh:** dùng `try/finally`, context manager, RAII hoặc cơ chế tương đương để đảm bảo đóng socket khi thoát hàm.
3. **Đặt timeout:** giới hạn thời gian connect, send, receive và chờ đóng để một peer không phản hồi không giữ tài nguyên vô hạn.
4. **Hoàn tất giao thức trước khi đóng:** gửi thông điệp kết thúc hoặc nhận phản hồi cuối nếu giao thức yêu cầu.
5. **Dùng half-close khi phù hợp:** kết thúc chiều gửi bằng `shutdown(SHUT_WR)` nhưng tiếp tục đọc phản hồi.
6. **Đóng mọi bản sao tham chiếu:** kiểm tra descriptor được nhân bản, kế thừa hoặc chuyển cho worker khác.
7. **Không dựa vào destructor để đảm bảo thời điểm đóng:** garbage collection hoặc finalizer có thể chạy muộn hoặc không chạy trong một số kiểu kết thúc.
8. **Ghi log nguyên nhân:** phân biệt peer đóng, timeout, reset, lỗi cục bộ và shutdown có chủ đích.

Ví dụ Python dùng context manager:

```python
import socket


def read_message(host, port):
    with socket.create_connection((host, port), timeout=3) as sock:
        sock.settimeout(3)
        sock.sendall(b"STATUS?\n")
        return sock.recv(4096)
```

Khối `with` đảm bảo socket được đóng khi hàm trả về hoặc khi có exception. Trong ứng dụng thực tế, cần có framing rõ ràng, vòng lặp đọc đủ thông điệp và quy tắc shutdown phù hợp với giao thức; ví dụ trên chỉ minh họa quản lý vòng đời socket.

### 8.1. Shutdown của dịch vụ

Khi dịch vụ cần dừng có kiểm soát, nên có quy trình shutdown:

- Ngừng nhận kết nối mới hoặc ngừng đưa kết nối mới vào hàng đợi xử lý.
- Báo cho worker dừng nhận công việc mới.
- Hoàn tất hoặc hủy công việc đang chạy theo deadline.
- Gửi phản hồi cuối hoặc thông điệp đóng phiên nếu giao thức yêu cầu.
- Đóng socket và các tài nguyên liên quan.
- Chờ worker kết thúc trong giới hạn thời gian, sau đó mới buộc dừng nếu cần.

Một hệ thống quản lý tiến trình có thể gửi tín hiệu yêu cầu dịch vụ dừng nhẹ trước khi buộc kết thúc. Ứng dụng nên xử lý tín hiệu shutdown để giải phóng socket và tài nguyên đúng cách. Không nên giả định rằng mọi kiểu kill hoặc crash đều cho phép cleanup chạy.

## 9. Keepalive và timeout khi peer biến mất

Nếu peer mất điện hoặc đường truyền bị đứt, kết nối TCP có thể vẫn xuất hiện là `ESTABLISHED` trong một khoảng thời gian. Không có FIN/RST tức thời vì không có đầu cuối nào gửi được thông báo đóng.

TCP keepalive có thể gửi probe trên kết nối nhàn rỗi để kiểm tra peer còn phản hồi hay không. Tuy nhiên, mặc định keepalive trên nhiều hệ thống có thể chờ khá lâu; nó không phải lúc nào cũng đáp ứng timeout nghiệp vụ của ứng dụng.

Ứng dụng nên cân nhắc:

- Timeout cho từng thao tác đọc/ghi.
- Deadline tổng thể cho một yêu cầu hoặc phiên.
- Heartbeat ở tầng ứng dụng khi cần phát hiện peer không còn hoạt động trong thời gian ngắn.
- TCP keepalive hoặc tùy chọn TCP user timeout nếu nền tảng hỗ trợ và phù hợp.
- Hủy công việc và đóng socket khi deadline đã hết.

Heartbeat ứng dụng cần có chu kỳ, timeout và chính sách tải hợp lý. Nó phát hiện peer không phản hồi ở mức ứng dụng, nhưng không thay thế xác nhận nghiệp vụ và cũng không đảm bảo mạng luôn khả dụng.

## 10. Chẩn đoán socket bị giữ lại hoặc đóng không đúng

### 10.1. Linux: `ss` và `lsof`

Liệt kê socket TCP theo trạng thái:

```bash
# Tất cả socket TCP, hiển thị số và tiến trình
sudo ss -tanp

# Socket ở CLOSE-WAIT
sudo ss -tanp state close-wait

# Socket ở FIN-WAIT-2
sudo ss -tanp state fin-wait-2

# Socket ở TIME-WAIT
ss -tan state time-wait
```

Tìm file descriptor liên quan đến một cổng:

```bash
sudo lsof -nP -iTCP:8080
```

Nếu nhiều socket `CLOSE-WAIT` thuộc cùng tiến trình và tồn tại lâu, kiểm tra các nhánh xử lý EOF/error có đóng socket không. Nếu socket vẫn được giữ dù tiến trình chính đã gọi close, kiểm tra descriptor được kế thừa hoặc nhân bản.

### 10.2. Windows: `netstat` và PowerShell

```powershell
# Liệt kê kết nối TCP và PID
netstat -ano -p tcp

# Lọc các kết nối ở CLOSE_WAIT
Get-NetTCPConnection -State CloseWait |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

# Xem các kết nối ở TIME_WAIT
Get-NetTCPConnection -State TimeWait

# Tra tiến trình từ PID
Get-Process -Id 4240
```

Thay PID minh họa bằng PID thực tế từ kết quả. `CLOSE_WAIT` kéo dài thường cần kiểm tra ứng dụng sở hữu socket; `TIME_WAIT` có thể là kết quả bình thường của nhiều kết nối ngắn.

### 10.3. Bắt FIN và RST bằng Wireshark

Các display filter hữu ích:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.flags.ack == 1
tcp.analysis.retransmission
tcp.stream == 0
```

Ghép gói theo TCP stream và xem thứ tự FIN/ACK/RST. Nếu thấy peer gửi FIN nhưng máy cục bộ tiếp tục ở `CLOSE-WAIT`, ứng dụng cục bộ có thể chưa đóng socket. Nếu thấy RST, hãy xác định địa chỉ nguồn và thời điểm để biết reset xuất phát từ endpoint hay thiết bị trung gian.

Capture ở một phía có thể bỏ lỡ gói trên chiều còn lại hoặc bị ảnh hưởng bởi offload. Khi cần xác định chính xác, hãy so sánh capture ở hai đầu cùng log ứng dụng và trạng thái socket.

## 11. Các tình huống thực tế

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Nhiều `CLOSE-WAIT` kéo dài | Ứng dụng nhận FIN nhưng không đóng socket | Xem đường code xử lý EOF, exception và quyền sở hữu socket |
| Nhiều `TIME-WAIT` sau đợt tải | Nhiều kết nối ngắn được đóng bình thường | Kiểm tra tốc độ tạo kết nối, connection pooling và phía chủ động đóng |
| Peer báo connection reset | Có RST từ endpoint hoặc thiết bị trung gian | Bắt gói hai phía, kiểm tra `SO_LINGER`, dữ liệu chưa đọc và log |
| Kết nối vẫn `ESTABLISHED` sau khi peer mất điện | Không có FIN/RST đến được đầu còn lại | Kiểm tra timeout, keepalive và heartbeat ứng dụng |
| Socket không đóng dù tiến trình cha đã thoát | Một tiến trình con hoặc descriptor khác còn tham chiếu | Kiểm tra tiến trình con, descriptor kế thừa/nhân bản |
| Lỗi cạn file descriptor hoặc socket handle | Ứng dụng giữ socket hoặc tài nguyên quá lâu | Theo dõi số descriptor/handle, tìm socket theo PID và kiểm tra cleanup |

Một số lỗi có thể xuất hiện đồng thời. Ví dụ, ứng dụng không đọc socket dẫn đến `CLOSE-WAIT` sau khi peer đóng; trong khi đó, các kết nối mới tiếp tục được mở và làm số descriptor tăng. Hãy xác định tiến trình sở hữu socket và thời gian tồn tại trước khi thay đổi giới hạn hệ thống.

## 12. Những nhầm lẫn thường gặp

- **“Tiến trình thoát thì TCP biến mất ngay.”** Kernel vẫn có thể cần hoàn tất FIN/ACK hoặc giữ `TIME_WAIT` sau khi tham chiếu ứng dụng được đóng.
- **“`close()` thành công nghĩa là peer đã nhận dữ liệu.”** Nó chỉ đóng tham chiếu cục bộ; không xác nhận peer đã nhận hoặc xử lý dữ liệu.
- **“FIN đóng cả hai chiều.”** FIN kết thúc chiều gửi của bên phát; peer vẫn có thể gửi dữ liệu theo chiều ngược lại.
- **“RST giống FIN.”** FIN là đóng có trật tự; RST đặt lại kết nối và có thể khiến dữ liệu đang chờ bị mất.
- **“Mọi `TIME_WAIT` đều là rò rỉ socket.”** `TIME_WAIT` thường là trạng thái TCP hợp lệ sau khi chủ động đóng.
- **“`CLOSE-WAIT` do peer không đóng.”** `CLOSE-WAIT` cho biết đã nhận FIN từ peer; phía cục bộ chưa đóng socket của mình.
- **“Một descriptor được đóng thì socket chắc chắn đã hết tham chiếu.”** Descriptor khác có thể cùng tham chiếu socket, chẳng hạn sau `dup()` hoặc `fork()`.
- **“Keepalive phát hiện mọi sự cố ngay lập tức.”** Thời gian phát hiện phụ thuộc cấu hình; timeout và heartbeat ứng dụng có thể cần thiết cho yêu cầu nghiệp vụ.

## 13. Ghi nhớ

Ứng dụng cần đóng socket trong mọi nhánh thực thi và hoàn tất giao thức trước khi kết thúc nếu cần bảo đảm dữ liệu nghiệp vụ. `shutdown(SHUT_WR)` cho phép kết thúc chiều gửi nhưng vẫn đọc phản hồi; `close()` giải phóng tham chiếu ứng dụng, còn kernel có thể tiếp tục quản lý FIN/ACK và trạng thái TCP. Đóng abortive hoặc RST có thể làm mất dữ liệu chưa được giao.

Khi tiến trình thoát, hệ điều hành thu hồi handle của tiến trình, nhưng socket có thể còn tham chiếu từ tiến trình khác hoặc còn trạng thái TCP trong kernel. `CLOSE-WAIT` kéo dài thường chỉ ra ứng dụng chưa đóng sau khi peer gửi FIN; `TIME-WAIT` thường là trạng thái đóng bình thường. Hãy dùng trạng thái socket, capture và log để xác định nguyên nhân trước khi điều chỉnh timeout hoặc giới hạn tài nguyên.
