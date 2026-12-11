# Đóng có trật tự bằng FIN và ACK

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích FIN biểu thị kết thúc một chiều luồng TCP như thế nào.
- Mô tả quy trình đóng kết nối thông thường bằng FIN và ACK.
- Tính Sequence Number và Acknowledgment Number khi đóng một chiều kết nối.
- Phân biệt active close, passive close và half-close.
- Nhận biết các trạng thái FIN_WAIT_1, FIN_WAIT_2, CLOSE_WAIT, LAST_ACK và TIME_WAIT.
- Dùng Wireshark và công cụ hệ điều hành để kiểm tra quá trình đóng TCP.

## 1. TCP đóng hai chiều độc lập

TCP là giao thức song công toàn phần (full-duplex): hai đầu có thể gửi dữ liệu độc lập theo hai chiều. Vì vậy, kết thúc kết nối không nhất thiết có nghĩa cả hai phía ngừng gửi cùng một thời điểm.

TCP dùng cờ **FIN (Finish)** để báo rằng phía gửi đã hoàn tất việc gửi dữ liệu trên chiều luồng của mình. FIN là một phần của không gian số thứ tự, giống SYN: nó tiêu thụ một số thứ tự dù không mang byte dữ liệu ứng dụng. Phía nhận xác nhận FIN bằng ACK. Sau khi nhận FIN, phía nhận biết rằng đầu kia sẽ không gửi thêm byte mới trên chiều đó, nhưng vẫn có thể gửi dữ liệu theo chiều ngược lại.

Đóng có trật tự thường gồm bốn segment: FIN, ACK, FIN, ACK. Trong một số tình huống, ACK có thể được gộp với dữ liệu hoặc FIN tiếp theo, nên số packet quan sát được có thể ít hơn bốn.

~~~mermaid
sequenceDiagram
    participant A as Đầu A
    participant B as Đầu B
    A->>B: FIN, Seq = x
    B-->>A: ACK, Ack = x + 1
    Note over B: B vẫn có thể gửi dữ liệu cho A
    B->>A: FIN, Seq = y
    A-->>B: ACK, Ack = y + 1
    Note over A,B: Hai chiều luồng đã kết thúc
~~~

FIN chỉ đóng chiều gửi của bên phát FIN. Nó không buộc bên kia phải ngừng gửi ngay lập tức. Đây là điểm quan trọng khi ứng dụng cần gửi yêu cầu xong nhưng vẫn muốn nhận phản hồi.

## 2. Trình tự FIN và ACK thông thường

Giả sử máy khách A chủ động kết thúc việc gửi dữ liệu, còn máy chủ B vẫn cần hoàn tất phản hồi trước khi đóng chiều gửi của mình.

1. A gửi dữ liệu cuối cùng, sau đó gửi FIN. FIN có Sequence Number tiếp theo sau byte dữ liệu cuối cùng.
2. B nhận FIN và gửi ACK xác nhận. ACK tiến lên một đơn vị sau Sequence Number của FIN.
3. B có thể tiếp tục gửi dữ liệu còn lại cho A. Khi B hoàn tất, B gửi FIN của chiều ngược lại.
4. A nhận FIN của B và gửi ACK cuối cùng. Sau khi hai chiều đều được đóng, A đi vào TIME_WAIT trong trường hợp đóng chủ động thông thường.

Ví dụ về số thứ tự:

- A đã gửi 500 byte bắt đầu tại `Seq = 1001`. Byte cuối cùng có số thứ tự 1500; byte tiếp theo là 1501.
- A gửi FIN với `Seq = 1501`.
- B xác nhận FIN bằng `Ack = 1502`.
- Nếu B có ISN và dữ liệu riêng, Sequence Number của FIN do B gửi được tính theo không gian số thứ tự của B, hoàn toàn độc lập với A.

Quy tắc tổng quát là:

`ACK cho FIN = Sequence Number của FIN + 1`

Nếu FIN được gửi sau một đoạn dữ liệu, phải tính hết số byte dữ liệu trước FIN. FIN có thể được gộp trong segment vừa mang dữ liệu vừa có cờ ACK; khi đọc capture, hãy xem cả Sequence Number, payload length và flags.

## 3. Các trạng thái khi đóng TCP

TCP theo dõi việc đóng kết nối bằng trạng thái riêng ở mỗi đầu. Hai phía không nhất thiết ở cùng trạng thái tại cùng một thời điểm.

| Trạng thái | Ý nghĩa |
|---|---|
| ESTABLISHED | Kết nối đã thiết lập; hai chiều có thể truyền dữ liệu. |
| FIN_WAIT_1 | Đầu chủ động đóng đã gửi FIN và đang chờ ACK cho FIN hoặc FIN từ đầu kia. |
| FIN_WAIT_2 | FIN của đầu chủ động đóng đã được ACK; đầu này đang chờ đầu kia gửi FIN. |
| CLOSE_WAIT | Đã nhận FIN từ đầu kia và đã ACK; ứng dụng cục bộ chưa đóng chiều gửi của mình. |
| LAST_ACK | Đầu đã ở CLOSE_WAIT gửi FIN của mình và đang chờ ACK cuối. |
| CLOSING | Hai phía đóng gần như đồng thời; đầu này đã nhận FIN trước khi nhận ACK cho FIN của chính nó. |
| TIME_WAIT | Đầu đóng chủ động chờ một khoảng thời gian để xử lý FIN bị truyền lại và để segment cũ hết hạn. |
| CLOSED | Không còn kết nối TCP ở trạng thái hoạt động. |

~~~mermaid
flowchart TD
    E[ESTABLISHED] -->|Gửi FIN| F[FIN_WAIT_1]
    F -->|Nhận ACK cho FIN| G[FIN_WAIT_2]
    G -->|Nhận FIN, gửi ACK| T[TIME_WAIT]
    F -->|Nhận FIN kèm ACK cho FIN mình| T
    T -->|Hết 2 MSL| X[CLOSED]
    E -->|Nhận FIN, gửi ACK| C[CLOSE_WAIT]
    C -->|Ứng dụng đóng, gửi FIN| L[LAST_ACK]
    L -->|Nhận ACK cho FIN| X
    F -->|Nhận FIN trước ACK của FIN mình| Q[CLOSING]
    Q -->|Nhận ACK cho FIN mình| T
~~~

Trong quy trình thông thường, phía gửi FIN đầu tiên là **active closer** (đầu đóng chủ động). Nó thường đi qua FIN_WAIT_1, FIN_WAIT_2 và TIME_WAIT. Phía nhận FIN đầu tiên là **passive closer** (đầu đóng thụ động), thường đi qua CLOSE_WAIT rồi LAST_ACK.

Nếu thấy nhiều socket ở CLOSE_WAIT, điều đó thường có nghĩa ứng dụng đã nhận FIN từ peer nhưng chưa đóng socket hoặc chưa hoàn tất logic gửi dữ liệu còn lại. Nếu có nhiều socket ở FIN_WAIT_2 kéo dài, đầu cục bộ đã gửi FIN và được xác nhận nhưng peer chưa kết thúc chiều gửi của nó. Cần xem thời gian tồn tại, ứng dụng và chính sách timeout của hệ điều hành trước khi kết luận có lỗi.

## 4. Active close, passive close và half-close

### Active close và passive close

**Active close** là phía bắt đầu kết thúc chiều gửi bằng cách phát FIN. **Passive close** là phía nhận FIN trước, xác nhận nó rồi quyết định khi nào kết thúc chiều gửi còn lại.

Phía passive close có thể cần thêm thời gian để xử lý dữ liệu đã nhận, gửi kết quả cuối cùng hoặc hoàn thành một giao dịch. Vì thế, việc nhận FIN không bắt buộc ứng dụng phải đóng socket ngay lập tức.

### Half-close

**Half-close** là trạng thái trong đó một chiều gửi đã kết thúc, nhưng chiều ngược lại vẫn mở. Ví dụ, máy khách gửi xong yêu cầu, gọi `shutdown()` cho chiều gửi và chờ máy chủ trả về kết quả. Máy chủ nhận EOF ở chiều yêu cầu nhưng vẫn gửi phản hồi qua chiều còn lại.

Trong API socket kiểu BSD/POSIX, `shutdown(sock, SHUT_WR)` yêu cầu TCP kết thúc chiều gửi của socket. Khi dữ liệu đã xếp hàng được gửi đi, TCP phát FIN. Ứng dụng vẫn có thể đọc dữ liệu từ peer. Trên các nền tảng khác, tên hằng và chi tiết API có thể khác, nhưng ý nghĩa half-close tương tự.

Khi một tiến trình nhận FIN và đã đọc hết dữ liệu còn trong receive buffer, thao tác `recv()` thường trả về 0 để báo EOF trên chiều đó. EOF có nghĩa peer sẽ không gửi thêm byte, không có nghĩa socket đã đóng hoàn toàn hoặc ứng dụng không thể gửi dữ liệu ngược lại.

## 5. TIME_WAIT và lý do phải chờ

Trong quy trình đóng chủ động thông thường, đầu gửi ACK cuối cùng cho FIN của peer sẽ đi vào **TIME_WAIT**. Thời gian chờ theo mô hình TCP cổ điển là 2 × MSL (Maximum Segment Lifetime), thường được gọi là **2 MSL**. MSL là thời gian tối đa một segment có thể tồn tại trong mạng trước khi bị xem là hết hạn; giá trị thực tế và cách triển khai timeout khác nhau giữa các hệ điều hành.

TIME_WAIT có hai mục đích chính:

1. **Cho phép gửi lại ACK cuối:** nếu ACK cuối bị mất, peer có thể retransmit FIN. Đầu ở TIME_WAIT vẫn còn đủ trạng thái để nhận FIN lặp và gửi lại ACK.
2. **Ngăn segment cũ làm nhiễu kết nối mới:** chờ đủ lâu để các segment cũ của kết nối trước hết hạn trước khi một kết nối mới dùng lại cùng bộ địa chỉ và cổng.

TIME_WAIT là trạng thái TCP hợp lệ và thường xuất hiện ở phía đóng chủ động. Một lượng TIME_WAIT nhất định là bình thường với máy chủ hoặc máy khách có nhiều kết nối ngắn. Chỉ riêng số lượng TIME_WAIT cao không chứng minh có rò rỉ tài nguyên; cần xem tốc độ tạo kết nối, thời gian tồn tại, cổng tạm và khả năng tái sử dụng kết nối.

## 6. FIN bị mất, ACK bị mất và retransmission

FIN và ACK được truyền qua mạng IP nên cũng có thể bị mất. TCP dùng cơ chế retransmission để phục hồi.

- **FIN bị mất:** bên gửi không nhận ACK cho FIN và có thể gửi lại FIN sau khi retransmission timeout hết hạn.
- **ACK xác nhận FIN bị mất:** bên gửi FIN có thể truyền lại FIN; bên nhận đang ở trạng thái phù hợp sẽ xác nhận lại.
- **ACK cuối bị mất:** peer có thể gửi lại FIN; đầu đang ở TIME_WAIT nhận FIN lặp và gửi lại ACK cuối.

~~~mermaid
sequenceDiagram
    participant A as Đầu A
    participant B as Đầu B
    A->>B: FIN
    Note over B: FIN đến nơi
    B--xA: ACK bị mất
    Note over A: Chờ hết retransmission timeout
    A->>B: FIN retransmission
    B-->>A: ACK gửi lại
~~~

Retransmission của FIN không giống việc ứng dụng gửi lại dữ liệu mới. Nó là TCP truyền lại segment điều khiển để hoàn tất quá trình đóng. Khi phân tích, hãy đối chiếu Sequence Number và ACK để nhận biết FIN lặp thuộc cùng một lần đóng.

## 7. FIN khác RST như thế nào?

FIN và RST đều có thể kết thúc một kết nối, nhưng ý nghĩa khác nhau:

| Đặc điểm | FIN | RST |
|---|---|---|
| Ý nghĩa | Kết thúc có trật tự một chiều luồng gửi | Đặt lại hoặc hủy trạng thái kết nối ngay lập tức |
| Xử lý dữ liệu đang chờ | TCP có thể gửi dữ liệu đã xếp hàng trước FIN; peer có thể tiếp tục gửi chiều ngược | Dữ liệu chưa được giao có thể bị loại bỏ; ứng dụng có thể nhận lỗi |
| ACK và trạng thái | FIN được xác nhận và đi qua các trạng thái đóng TCP | Không đi qua chu trình FIN_WAIT/LAST_ACK/TIME_WAIT thông thường |
| Trường hợp thường gặp | Ứng dụng hoàn tất trao đổi bình thường | Cổng không lắng nghe, ứng dụng hủy kết nối hoặc lỗi giao thức/socket |

Không nên xem RST là một cách đóng bình thường nhanh hơn. Nếu ứng dụng cần bảo toàn dữ liệu đã gửi và cho peer cơ hội đọc dữ liệu, hãy dùng đóng có trật tự. Một cấu hình abortive close, chẳng hạn SO_LINGER với timeout bằng 0 trên một số hệ điều hành, có thể khiến socket bị đóng bằng RST; hành vi cụ thể phụ thuộc nền tảng.

## 8. Đọc quá trình đóng trong Wireshark

Trong Wireshark, lọc theo TCP stream để xem toàn bộ quá trình đóng. Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.flags.fin == 1` | Tìm segment có FIN. |
| `tcp.flags.ack == 1` | Tìm segment có ACK. |
| `tcp.flags.reset == 1` | Tìm segment có RST. |
| `tcp.stream == 0` | Chỉ xem một TCP stream cụ thể. |
| `tcp.analysis.retransmission` | Tìm các segment được Wireshark nhận diện là retransmission. |
| `tcp.completeness` | Hỗ trợ lọc theo mức độ đầy đủ của quá trình bắt tay/đóng trong phiên bản Wireshark có trường này. |

Quy trình đọc:

1. Xác định hai endpoint và chiều gói.
2. Tìm FIN đầu tiên để biết phía nào chủ động đóng.
3. Kiểm tra ACK có xác nhận đúng `Seq(FIN) + 1` hay không.
4. Xem peer có tiếp tục gửi dữ liệu sau khi ACK FIN hay không; điều này có thể hợp lệ trong half-close.
5. Tìm FIN theo chiều ngược lại và ACK cuối cùng.
6. Kiểm tra retransmission nếu FIN hoặc ACK không xuất hiện như mong đợi.
7. Đối chiếu thời điểm với log ứng dụng và trạng thái socket trên máy.

Trên Linux, có thể xem trạng thái socket TCP bằng:

    ss -tan

Trên Windows PowerShell, có thể xem các kết nối TCP và trạng thái:

    Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State

Các công cụ có thể hiển thị trạng thái theo tên như `TIME_WAIT`, `CLOSE_WAIT` hoặc `FIN_WAIT_2`. Hãy so sánh theo endpoint và PID (nếu có) để xác định tiến trình liên quan.

Một bản capture bị bắt giữa chừng có thể không chứa handshake hoặc ACK cuối. Vì thế, thiếu một segment trong file capture không tự động chứng minh segment đó không được truyền trên mạng; có thể công cụ bắt đầu hoặc dừng quá muộn, hoặc bỏ lỡ packet.

## 9. Những nhầm lẫn thường gặp

- **“FIN đóng cả hai chiều ngay lập tức.”** FIN chỉ kết thúc chiều gửi của bên phát; peer vẫn có thể gửi dữ liệu ở chiều ngược lại.
- **“Nhận FIN nghĩa là socket phía nhận đã đóng.”** TCP báo EOF cho chiều nhận sau khi dữ liệu còn lại được đọc; ứng dụng vẫn có thể gửi dữ liệu.
- **“ACK cho FIN bằng chính Sequence Number của FIN.”** FIN tiêu thụ một số thứ tự, nên ACK thông thường là Sequence Number của FIN cộng 1.
- **“TIME_WAIT là lỗi hoặc rò rỉ socket.”** TIME_WAIT là trạng thái bảo vệ TCP cần thiết sau khi đóng chủ động; cần đánh giá theo tải và thời gian tồn tại.
- **“Bốn segment luôn xuất hiện riêng biệt.”** ACK có thể được gộp với dữ liệu hoặc FIN; số packet quan sát được có thể khác.
- **“FIN và RST có thể thay thế nhau.”** FIN đóng có trật tự; RST hủy/đặt lại kết nối và có thể làm mất dữ liệu chưa được giao.

## Ghi nhớ

TCP đóng từng chiều luồng bằng FIN và xác nhận FIN bằng ACK. Quy trình thường gặp là FIN, ACK, FIN, ACK; phía chủ động đóng đi qua FIN_WAIT_1, FIN_WAIT_2 và TIME_WAIT, trong khi phía nhận FIN đi qua CLOSE_WAIT và LAST_ACK. Half-close cho phép một chiều kết thúc trong khi chiều kia vẫn truyền dữ liệu. TIME_WAIT giúp xử lý FIN bị truyền lại và để segment cũ hết hạn. Khi chẩn đoán, hãy kiểm tra FIN, ACK, RST, retransmission và trạng thái socket trong ngữ cảnh toàn bộ TCP stream.
