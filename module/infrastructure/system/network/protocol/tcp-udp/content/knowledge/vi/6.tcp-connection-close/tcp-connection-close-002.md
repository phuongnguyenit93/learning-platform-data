# Đóng một chiều và trạng thái half-close

TCP là giao thức song công toàn phần (*full-duplex*): hai đầu kết nối có thể gửi dữ liệu độc lập theo hai chiều. Vì vậy, việc một đầu ngừng gửi không nhất thiết có nghĩa là toàn bộ kết nối đã kết thúc. TCP hỗ trợ **đóng một chiều** (*half-close*): một đầu báo rằng nó sẽ không gửi thêm byte nào nữa, nhưng vẫn có thể tiếp tục nhận dữ liệu từ đầu bên kia.

Half-close hữu ích trong các giao thức mà bên gửi cần báo “tôi đã gửi xong yêu cầu” để bên nhận bắt đầu xử lý hoặc trả lời, trong khi kết quả vẫn được truyền về trên cùng kết nối. Hiểu đúng FIN, ACK và các trạng thái TCP giúp tránh đóng socket quá sớm hoặc chờ dữ liệu mãi vì hai ứng dụng không thống nhất cách kết thúc luồng.

## 1. Hai chiều truyền của TCP có thể kết thúc độc lập

Một kết nối TCP có hai luồng byte logic:

- Luồng từ máy khách đến máy chủ.
- Luồng từ máy chủ đến máy khách.

Mỗi chiều có thể truyền dữ liệu và được kết thúc riêng. Khi một đầu gửi segment có cờ **FIN**, nó thông báo rằng không còn byte dữ liệu nào được gửi thêm theo chiều đó. FIN được đánh số trong không gian sequence number và tiêu thụ một vị trí, giống SYN.

Đầu nhận xác nhận FIN bằng ACK. Sau khi nhận FIN, ứng dụng ở đầu nhận sẽ đọc hết dữ liệu đã đến trước FIN; khi không còn byte nào nữa, thao tác đọc thường trả về EOF (trên socket, `recv()` trả về 0 byte). EOF chỉ có nghĩa đầu bên kia đã đóng chiều gửi của nó. Đầu nhận vẫn có thể gửi dữ liệu theo chiều ngược lại.

Ví dụ: máy khách gửi một yêu cầu đến máy chủ rồi báo hết dữ liệu yêu cầu bằng FIN. Máy chủ nhận đủ yêu cầu, xử lý và gửi phản hồi. Trong lúc máy chủ gửi phản hồi, chiều gửi từ máy khách đã kết thúc nhưng kết nối TCP vẫn còn hoạt động theo chiều máy chủ đến máy khách.

## 2. Half-close diễn ra như thế nào?

Giả sử máy khách gửi yêu cầu và muốn máy chủ biết rằng yêu cầu đã hoàn tất. Máy khách thực hiện shutdown chiều gửi của socket. TCP gửi FIN sau các byte dữ liệu đã được xếp hàng trước đó. Máy chủ xác nhận FIN, đọc đến EOF, sau đó gửi phản hồi trên chiều còn mở.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: Dữ liệu yêu cầu
    C->>S: FIN (máy khách hết dữ liệu gửi)
    S-->>C: ACK cho FIN
    Note over C: FIN_WAIT_2; vẫn có thể nhận
    Note over S: CLOSE_WAIT; vẫn có thể gửi
    S-->>C: Dữ liệu phản hồi
    S-->>C: FIN (máy chủ hết dữ liệu gửi)
    C->>S: ACK cho FIN
    Note over C: TIME_WAIT
    Note over S: CLOSED sau khi nhận ACK
```

Trong ví dụ này:

1. Máy khách gửi các byte yêu cầu, sau đó gửi FIN để kết thúc chiều gửi của mình.
2. Máy chủ ACK FIN. Máy khách có thể chuyển sang `FIN-WAIT-2`; máy chủ chuyển sang `CLOSE-WAIT`.
3. Máy chủ vẫn gửi phản hồi vì chiều gửi từ máy chủ đến máy khách chưa kết thúc.
4. Khi phản hồi hoàn tất, máy chủ gửi FIN và chuyển sang `LAST-ACK`.
5. Máy khách ACK FIN của máy chủ, đi vào `TIME-WAIT`; máy chủ nhận ACK và chuyển sang `CLOSED`.

FIN có thể được gửi riêng hoặc đi kèm ACK và thậm chí có thể đi cùng dữ liệu cuối cùng. Điều quan trọng là FIN đánh dấu vị trí kết thúc trong luồng byte của chiều gửi, không phải một thông điệp ứng dụng có ranh giới riêng.

## 3. Các trạng thái khi đóng một chiều

TCP quản lý việc đóng kết nối bằng trạng thái ở mỗi đầu. Trong trường hợp máy khách chủ động đóng chiều gửi trước, các trạng thái thường gặp như sau:

| Đầu chủ động đóng (máy khách) | Ý nghĩa |
|---|---|
| `ESTABLISHED` | Kết nối đang truyền dữ liệu hai chiều. |
| `FIN-WAIT-1` | Đã gửi FIN và đang chờ ACK cho FIN hoặc FIN từ đầu kia. |
| `FIN-WAIT-2` | FIN đã được ACK; máy khách đã ngừng gửi nhưng vẫn chờ đầu kia kết thúc chiều gửi của nó. |
| `TIME-WAIT` | Đã nhận FIN từ đầu kia và gửi ACK cuối; chờ một khoảng thời gian để xử lý segment cũ hoặc truyền lại ACK cuối nếu cần. |
| `CLOSED` | Kết nối không còn trạng thái TCP hoạt động. |

Ở đầu thụ động nhận FIN (máy chủ):

| Trạng thái | Ý nghĩa |
|---|---|
| `ESTABLISHED` | Đang nhận và gửi dữ liệu bình thường. |
| `CLOSE-WAIT` | Đã nhận FIN và gửi ACK; ứng dụng được thông báo EOF ở chiều nhận nhưng vẫn có thể gửi dữ liệu. |
| `LAST-ACK` | Ứng dụng đã kết thúc chiều gửi và TCP đã gửi FIN; đang chờ ACK cho FIN đó. |
| `CLOSED` | Đã nhận ACK cuối và giải phóng trạng thái kết nối. |

Các trạng thái trên mô tả trình tự đóng thông thường. Nếu hai bên gửi FIN gần như đồng thời, TCP có thể đi qua trạng thái `CLOSING` trước khi vào `TIME-WAIT`. Vì vậy, không phải mọi kết nối đều chỉ đi qua một chuỗi trạng thái duy nhất.

## 4. Dùng `shutdown()` để đóng riêng chiều gửi

Trong API socket kiểu BSD/POSIX, `shutdown()` cho phép ứng dụng tắt một chiều của socket mà không đóng ngay toàn bộ socket:

| Tham số | Tác dụng |
|---|---|
| `SHUT_WR` | Ngừng gửi dữ liệu. TCP gửi FIN sau dữ liệu đã được xếp hàng; ứng dụng vẫn có thể nhận dữ liệu. |
| `SHUT_RD` | Ngừng nhận dữ liệu ở phía ứng dụng cục bộ. Cách xử lý dữ liệu đến sau đó phụ thuộc hệ điều hành; thao tác này không tương đương gửi FIN để báo peer hết dữ liệu gửi. |
| `SHUT_RDWR` | Tắt cả chiều gửi và chiều nhận ở socket cục bộ. |

Ví dụ bằng Python, máy khách gửi yêu cầu rồi dùng `shutdown(SHUT_WR)` để báo hết dữ liệu. Sau đó nó vẫn đọc phản hồi cho đến khi máy chủ đóng chiều gửi:

```python
import socket

sock = socket.create_connection(("example.com", 9000), timeout=5)
sock.sendall(b"REQUEST\n")

# Báo rằng máy khách sẽ không gửi thêm byte nào nữa.
# Chiều nhận vẫn mở để đọc phản hồi.
sock.shutdown(socket.SHUT_WR)

response = bytearray()
while True:
    chunk = sock.recv(4096)
    if not chunk:  # EOF: peer đã kết thúc chiều gửi
        break
    response.extend(chunk)

print(response.decode("utf-8", errors="replace"))
sock.close()
```

Đây là ví dụ minh họa giao thức ứng dụng trong đó máy chủ đọc yêu cầu đến EOF rồi mới gửi phản hồi và kết thúc chiều gửi. Địa chỉ máy chủ, cổng và định dạng yêu cầu phải khớp với dịch vụ thực tế. Nếu máy chủ không gửi FIN hoặc giao thức yêu cầu thêm dữ liệu, vòng lặp `recv()` có thể tiếp tục chờ; ứng dụng thực tế nên có timeout và quy tắc kết thúc rõ ràng.

`shutdown(SHUT_WR)` khác với `close()`. `shutdown(SHUT_WR)` giữ socket ở trạng thái có thể đọc, trong khi `close()` giải phóng descriptor của ứng dụng. Khi không còn descriptor tham chiếu và TCP thực hiện đóng bình thường, ngăn xếp TCP sẽ xử lý quá trình kết thúc kết nối. Chi tiết xử lý khi có nhiều descriptor dùng chung socket phụ thuộc API và hệ điều hành.

## 5. `close()` không đồng nghĩa ứng dụng đã trao đổi xong

Một lỗi thiết kế thường gặp là ứng dụng gọi `close()` ngay sau `send()`, rồi giả định dữ liệu đã được máy chủ xử lý. Thực tế, `send()` thường chỉ cho biết dữ liệu đã được chấp nhận vào bộ đệm gửi của hệ điều hành; nó không chứng minh peer đã nhận hoặc xử lý dữ liệu.

Nếu ứng dụng cần máy chủ nhận đủ yêu cầu trước khi trả lời, half-close có thể giúp biểu đạt rõ điều kiện kết thúc đầu vào: gửi dữ liệu, gọi `shutdown(SHUT_WR)`, sau đó tiếp tục đọc phản hồi. Nếu ứng dụng cần xác nhận nghiệp vụ như “đã lưu tệp thành công”, giao thức ứng dụng vẫn phải định nghĩa phản hồi xác nhận riêng. FIN và ACK của TCP không thay thế xác nhận nghiệp vụ.

Một số hệ điều hành cung cấp tùy chọn `SO_LINGER` để điều chỉnh cách `close()` chờ dữ liệu chưa gửi. Cấu hình linger bằng thời gian bằng 0 thường yêu cầu đóng kiểu abortive và có thể làm peer nhận RST thay vì quá trình FIN bình thường. Hành vi cụ thể phụ thuộc nền tảng; không nên dùng cấu hình này nếu mục tiêu là half-close hoặc đóng TCP có trật tự.

## 6. FIN, ACK và số thứ tự byte

FIN là một cờ điều khiển nhưng vẫn chiếm một vị trí trong không gian sequence number. Giả sử máy khách đã gửi liên tục các byte có số thứ tự từ 1000 đến 1499. Nếu FIN được gửi với `Sequence Number = 1500`, máy chủ xác nhận bằng `ACK = 1501`.

```text
Máy khách -> Máy chủ
  Data: Seq = 1000, Length = 500
  FIN:  Seq = 1500

Máy chủ -> Máy khách
  ACK:  Ack = 1501
```

ACK `1501` xác nhận cả các byte dữ liệu đến 1499 và FIN ở vị trí 1500. Nếu máy chủ còn gửi phản hồi trên chiều ngược lại, sequence number của chiều máy chủ đến máy khách được theo dõi độc lập.

FIN không làm mất dữ liệu đã được xếp trước nó trong cùng luồng TCP. TCP bảo đảm thứ tự byte: ứng dụng nhận đọc dữ liệu trước, sau đó mới gặp EOF. Nếu dữ liệu trước FIN bị mất, TCP phải xử lý việc truyền lại trước khi đầu nhận có thể giao luồng byte liên tục đến EOF.

## 7. Half-close và đóng đồng thời

Half-close do một đầu khởi tạo thường có một đầu gửi FIN trước và đầu kia gửi FIN sau khi hoàn tất công việc. Tuy nhiên, hai ứng dụng cũng có thể cùng quyết định kết thúc chiều gửi gần như đồng thời. Khi cả hai FIN đến trước khi đầu kia nhận ACK cho FIN của mình, trạng thái `CLOSING` có thể xuất hiện.

```mermaid
sequenceDiagram
    participant A as Đầu A
    participant B as Đầu B
    A->>B: FIN
    B->>A: FIN
    A-->>B: ACK cho FIN của B
    B-->>A: ACK cho FIN của A
    Note over A,B: Hai phía hoàn tất đóng; TIME_WAIT có thể xuất hiện
```

Trong đóng đồng thời, cả hai phía có thể đi qua `CLOSING` rồi `TIME-WAIT`. Việc phía nào giữ `TIME-WAIT` trong trường hợp cụ thể phụ thuộc trình tự nhận FIN và ACK. Đây là một lý do cần phân tích trạng thái và thứ tự packet thay vì giả định chỉ máy khách hoặc chỉ máy chủ luôn là bên vào `TIME-WAIT`.

## 8. Vì sao có trạng thái `TIME-WAIT`?

Trong quá trình đóng bình thường, bên chủ động hoàn tất trao đổi FIN/ACK cuối cùng thường vào `TIME-WAIT`. Trạng thái này tồn tại để:

- Cho phép truyền lại ACK cuối nếu FIN của peer được gửi lại vì ACK trước đó bị mất.
- Giảm nguy cơ segment cũ của kết nối trước bị nhầm với dữ liệu của một kết nối mới dùng cùng bộ địa chỉ/cổng.

Thời gian `TIME-WAIT` được xác định theo quy tắc TCP và triển khai hệ điều hành; không nên giả định một giá trị giống nhau ở mọi nền tảng. `TIME-WAIT` là trạng thái trong ngăn xếp TCP, không có nghĩa tiến trình ứng dụng vẫn đang chạy hoặc socket vẫn đang lắng nghe.

Half-close có thể kéo dài thời gian kết nối còn tồn tại: một đầu đã ngừng gửi nhưng vẫn giữ chiều nhận mở, trong khi chờ peer hoàn tất phản hồi. Nếu peer không gửi FIN hoặc ứng dụng không đặt timeout, kết nối có thể tồn tại lâu hơn dự kiến. Cần thiết kế thời hạn chờ ở tầng ứng dụng để tránh giữ tài nguyên vô hạn.

## 9. Các lỗi ứng dụng thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đóng socket ngay sau khi gửi yêu cầu nhưng vẫn mong đọc phản hồi | Ứng dụng không còn descriptor để đọc phản hồi | Dùng `shutdown(SHUT_WR)` rồi tiếp tục `recv()` nếu giao thức cần half-close |
| Máy chủ chờ EOF trước khi xử lý, máy khách chờ phản hồi trước khi gửi FIN | Hai phía chờ nhau, tạo deadlock ở tầng ứng dụng | Quy định rõ bên nào kết thúc luồng yêu cầu và thời điểm gửi FIN |
| Nghĩ ACK của TCP đồng nghĩa nghiệp vụ đã hoàn tất | Ứng dụng báo thành công quá sớm | Định nghĩa thông điệp xác nhận ở tầng ứng dụng |
| Chờ `recv()` đến EOF nhưng peer không đóng chiều gửi | Kết nối có thể chờ vô hạn | Đặt timeout, giới hạn thời gian xử lý và quy tắc đóng rõ ràng |
| Coi FIN là ranh giới của một message | Ghép hoặc tách dữ liệu ứng dụng sai | Dùng framing riêng như độ dài tiền tố, delimiter hoặc định dạng thông điệp |
| Bật linger bằng 0 khi muốn đóng nhẹ nhàng | Có thể phát RST và bỏ qua quá trình đóng có trật tự | Dùng cơ chế đóng bình thường và chỉ cấu hình linger khi hiểu rõ mục đích |

TCP là luồng byte nên ứng dụng phải tự định nghĩa ranh giới thông điệp. EOF có thể được dùng làm dấu kết thúc đầu vào trong một giao thức cụ thể, nhưng không phải mọi giao thức TCP đều kết thúc một yêu cầu bằng FIN.

## 10. Quan sát half-close bằng công cụ

### Wireshark

Trong Wireshark, lọc các segment FIN và ACK để xem trình tự đóng:

```text
tcp.flags.fin == 1
tcp.flags.fin == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.stream == 0
```

Chọn một FIN và xem `Sequence Number`, `Acknowledgment Number`, `Time`, địa chỉ/cổng nguồn và đích. Tiếp tục theo dõi ACK tương ứng và FIN từ chiều ngược lại. Nếu chỉ thấy một FIN rồi kết nối im lặng, cần kiểm tra liệu peer có tiếp tục gửi dữ liệu, có gửi FIN hay bị firewall/ứng dụng giữ kết nối hay không.

### Linux

```bash
# Xem các kết nối đang hoạt động và trạng thái TCP
ss -tan

# Lọc các kết nối ở trạng thái chờ đóng chiều gửi hoặc chờ FIN
ss -tan state fin-wait-1
ss -tan state fin-wait-2
ss -tan state close-wait
ss -tan state last-ack
ss -tan state time-wait
```

`CLOSE-WAIT` kéo dài thường gợi ý ứng dụng đã nhận FIN nhưng chưa đóng chiều gửi của mình. Đây có thể là thiết kế half-close có chủ đích, nhưng nếu tăng liên tục và không được giải phóng thì có thể là ứng dụng quên hoàn tất đóng socket.

### Windows

```powershell
# Xem các kết nối TCP và trạng thái
Get-NetTCPConnection | Sort-Object State, LocalPort

# Xem các kết nối ở một trạng thái cụ thể
Get-NetTCPConnection -State CloseWait
Get-NetTCPConnection -State FinWait2
Get-NetTCPConnection -State TimeWait
```

Có thể dùng `OwningProcess` trong kết quả để xác định tiến trình sở hữu kết nối. Các lệnh và tên trạng thái phụ thuộc phiên bản Windows và quyền truy cập.

## 11. Tình huống thực tế: gửi yêu cầu đến EOF rồi nhận phản hồi

Giả sử một công cụ xử lý tệp gửi nội dung tệp đến máy chủ. Máy chủ cần biết toàn bộ nội dung đã được gửi trước khi bắt đầu xử lý. Nếu giao thức dùng EOF làm dấu kết thúc phần upload, trình tự có thể là:

1. Máy khách gửi metadata và nội dung tệp.
2. Máy khách gọi `shutdown(SHUT_WR)`, khiến TCP gửi FIN sau byte cuối của tệp.
3. Máy chủ đọc dữ liệu cho đến khi `recv()` trả về 0 byte.
4. Máy chủ kiểm tra và xử lý tệp, rồi gửi kết quả qua chiều còn mở.
5. Máy chủ kết thúc chiều gửi bằng FIN.
6. Máy khách đọc phản hồi đến EOF và đóng socket.

Cách làm này cho phép dùng cùng một kết nối TCP cho cả upload và phản hồi. Tuy nhiên, giao thức cần quy định kích thước tối đa, timeout, xác thực nội dung và cách phản hồi lỗi. Với hệ thống cần nhiều yêu cầu trên cùng một kết nối, dùng framing bằng độ dài hoặc delimiter thường phù hợp hơn việc đóng chiều gửi sau mỗi yêu cầu.

## 12. Tự kiểm tra

1. **Máy khách gọi `shutdown(SHUT_WR)` sau khi gửi yêu cầu.** TCP kết thúc chiều máy khách đến máy chủ bằng FIN; máy khách vẫn có thể đọc phản hồi.
2. **Máy chủ nhận FIN và `recv()` trả về 0.** Máy chủ đã đọc hết byte trước FIN; nó vẫn có thể gửi dữ liệu về máy khách.
3. **Máy chủ ở `CLOSE-WAIT`.** Peer đã đóng chiều gửi; ứng dụng máy chủ cần quyết định khi nào kết thúc chiều gửi của mình.
4. **Máy khách ở `FIN-WAIT-2`.** FIN của máy khách đã được ACK; máy khách đang chờ peer gửi FIN ở chiều ngược lại.
5. **Máy chủ ở `LAST-ACK`.** Máy chủ đã gửi FIN và chờ ACK cuối để đóng trạng thái TCP.
6. **Một FIN có `Sequence Number = 1500`.** Nếu FIN được nhận đúng thứ tự, ACK xác nhận FIN sẽ có giá trị 1501.
7. **Ứng dụng cần xác nhận máy chủ đã lưu dữ liệu.** Cần thông điệp xác nhận ở tầng ứng dụng; ACK hoặc FIN của TCP không chứng minh thao tác lưu đã hoàn tất.

Khi thiết kế hoặc chẩn đoán đóng TCP, hãy xem mỗi chiều truyền như một luồng có thể kết thúc riêng. FIN báo hết dữ liệu theo một chiều, ACK xác nhận vị trí FIN, còn `shutdown(SHUT_WR)` cho phép ứng dụng tiếp tục nhận dữ liệu sau khi đã ngừng gửi. Nắm rõ ba điểm này giúp xây dựng giao thức không bị deadlock và phân tích chính xác các trạng thái half-close.
