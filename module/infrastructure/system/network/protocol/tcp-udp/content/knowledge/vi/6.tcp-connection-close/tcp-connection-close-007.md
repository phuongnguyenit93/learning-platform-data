# FIN bị mất, ACK bị mất và quá trình truyền lại

TCP đóng kết nối theo cách có xác nhận. Khi một endpoint gửi **FIN**, nó thông báo rằng đã gửi xong dữ liệu theo chiều của mình. Peer phải xác nhận FIN bằng **ACK**. Nếu FIN hoặc ACK bị mất trên đường truyền, hai endpoint có thể tạm thời nhìn thấy trạng thái khác nhau: một bên nghĩ rằng đã gửi yêu cầu đóng, bên kia vẫn nghĩ kết nối còn mở.

TCP xử lý tình huống này bằng cơ chế truyền lại. FIN chiếm một vị trí trong sequence space giống như một byte dữ liệu, nên FIN có thể được truyền lại nếu chưa được xác nhận. Khi peer nhận lại một FIN trùng lặp, TCP gửi lại ACK tương ứng. Hiểu cơ chế này giúp phân tích vì sao một kết nối ở `FIN-WAIT-1`, `CLOSE-WAIT`, `LAST-ACK` hoặc `TIME-WAIT` lâu hơn dự kiến và nhận diện được mất packet trong Wireshark.

## 1. FIN là dữ liệu điều khiển có sequence number

TCP là giao thức song công toàn phần. Mỗi chiều truyền có sequence number riêng và có thể được đóng độc lập. FIN kết thúc chiều gửi của endpoint phát FIN; peer vẫn có thể gửi dữ liệu theo chiều ngược lại cho đến khi chiều đó cũng được đóng.

FIN chiếm một vị trí sequence number. Giả sử endpoint A đã gửi dữ liệu đến byte `5000`, rồi phát FIN với `Seq=5001`. Peer B xác nhận bằng `ACK=5002`, nghĩa là byte tiếp theo B mong đợi nằm sau FIN.

```text
A -> B: FIN, ACK  Seq=5001
B -> A: ACK       Ack=5002
```

Nếu FIN mang theo dữ liệu cuối cùng, sequence number của FIN nằm ngay sau phần payload đó. ACK xác nhận cả các byte dữ liệu liên tục trước FIN và vị trí FIN. Khi FIN được truyền lại, nó giữ cùng sequence number logic; việc truyền lại không tạo ra một FIN mới ở vị trí khác trong luồng byte.

Các trạng thái quan trọng khi một bên chủ động đóng kết nối:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `ESTABLISHED` | Kết nối đang trao đổi dữ liệu hai chiều |
| `FIN-WAIT-1` | Đã gửi FIN và đang chờ ACK cho FIN hoặc FIN từ peer |
| `FIN-WAIT-2` | FIN của mình đã được ACK; đang chờ peer đóng chiều còn lại |
| `CLOSE-WAIT` | Đã nhận FIN từ peer và đã xác nhận; ứng dụng cục bộ chưa đóng chiều gửi |
| `LAST-ACK` | Đã gửi FIN sau khi nhận FIN từ peer; đang chờ ACK cuối |
| `CLOSING` | Hai bên gửi FIN gần như đồng thời; đang chờ ACK cho FIN của mình |
| `TIME-WAIT` | Đã gửi ACK cuối cho FIN của peer; chờ hết khoảng bảo vệ trước khi giải phóng trạng thái |

## 2. Đóng kết nối bình thường để làm mốc so sánh

Giả sử A chủ động đóng trước. A gửi FIN, B xác nhận FIN rồi có thể tiếp tục gửi dữ liệu. Khi B cũng đóng, A xác nhận FIN của B và đi vào `TIME-WAIT`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    Note over A,B: ESTABLISHED
    A->>B: FIN, ACK
    Note over A: FIN-WAIT-1
    B->>A: ACK
    Note over A: FIN-WAIT-2
    Note over B: CLOSE-WAIT
    B->>A: FIN, ACK
    Note over B: LAST-ACK
    A->>B: ACK
    Note over A: TIME-WAIT
    Note over B: CLOSED
    Note over A: Hết 2MSL thì CLOSED
```

ACK cho FIN đầu tiên không đóng toàn bộ kết nối. Nó chỉ xác nhận chiều gửi của A đã kết thúc. B có thể cần thêm thời gian xử lý dữ liệu đã nhận rồi mới gửi FIN của chính mình.

## 3. Trường hợp 1: FIN bị mất

Giả sử A gửi FIN nhưng packet bị mất trước khi đến B. A đã chuyển sang `FIN-WAIT-1`, nhưng B chưa nhận FIN nên vẫn ở `ESTABLISHED` và không có lý do để gửi ACK cho FIN đó.

TCP phía A khởi động retransmission timer. Nếu không nhận được ACK phù hợp trước khi timer hết hạn, A truyền lại FIN. Khi FIN đến B, B xử lý nó như yêu cầu đóng chiều gửi lần đầu, gửi ACK và chuyển sang `CLOSE-WAIT`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A-xB: FIN, ACK (bị mất)
    Note over A: FIN-WAIT-1, chờ ACK
    Note over B: Vẫn ESTABLISHED
    Note over A: Retransmission timer hết hạn
    A->>B: FIN, ACK (truyền lại)
    B->>A: ACK
    Note over A: FIN-WAIT-2
    Note over B: CLOSE-WAIT
```

Sau khi nhận ACK, A biết FIN đã đến TCP phía B. A chuyển sang `FIN-WAIT-2` và chờ B đóng chiều gửi còn lại. Nếu FIN truyền lại cũng bị mất, TCP có thể tiếp tục thử theo chính sách retransmission của hệ điều hành. Số lần thử và thời gian chờ cuối cùng phụ thuộc ngăn xếp TCP và cấu hình; không nên giả định một giá trị cố định cho mọi hệ điều hành.

## 4. Trường hợp 2: FIN đến nơi nhưng ACK bị mất

Đây là tình huống dễ gây nhầm lẫn. B đã nhận FIN từ A và gửi ACK, nhưng ACK bị mất trên đường về. Vì vậy:

- B đã xác nhận FIN ở tầng TCP và chuyển sang `CLOSE-WAIT`.
- Ứng dụng phía B có thể đọc EOF, nghĩa là không còn dữ liệu mới từ A.
- A chưa nhận được ACK nên vẫn ở `FIN-WAIT-1` và cho rằng FIN chưa được xác nhận.

Khi retransmission timer của A hết hạn, A gửi lại FIN với sequence number cũ. B nhận ra đây là FIN trùng lặp đã được xử lý. TCP phía B không giao một EOF mới cho ứng dụng; thay vào đó, B gửi lại ACK để xác nhận FIN.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN, ACK
    B-xA: ACK (bị mất)
    Note over A: Vẫn FIN-WAIT-1
    Note over B: CLOSE-WAIT; FIN đã được nhận
    Note over A: Retransmission timer hết hạn
    A->>B: FIN, ACK (FIN trùng lặp)
    B->>A: ACK (gửi lại)
    Note over A: FIN-WAIT-2
```

Điểm cần nhớ: TCP phía nhận thường không cần tự truyền lại ACK chỉ vì ACK trước đó bị mất. Sender phát hiện thiếu xác nhận và truyền lại FIN; packet trùng lặp này khiến receiver gửi ACK lại. Nhờ vậy, FIN được xác nhận mà không làm thay đổi luồng byte của ứng dụng.

## 5. Trường hợp 3: ACK cuối cho FIN của peer bị mất

Trong giai đoạn đóng cuối cùng, B gửi FIN và A xác nhận bằng ACK. Nếu ACK cuối này bị mất, B ở `LAST-ACK` không biết FIN đã được xác nhận và sẽ truyền lại FIN khi retransmission timer hết hạn.

A đã nhận FIN trước đó và đang ở `TIME-WAIT`. Khi nhận FIN trùng lặp, A gửi lại ACK. A tiếp tục chờ trong `TIME-WAIT` và khởi động lại khoảng chờ tương ứng để bảo đảm các bản sao FIN cũ không còn gây nhầm lẫn cho một kết nối mới dùng lại cùng endpoint.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    B->>A: FIN, ACK
    A->>B: ACK (bị mất)
    Note over A: TIME-WAIT
    Note over B: LAST-ACK, chờ ACK
    Note over B: Retransmission timer hết hạn
    B->>A: FIN, ACK (truyền lại)
    A->>B: ACK (gửi lại)
    Note over A: Tiếp tục TIME-WAIT
    Note over B: CLOSED khi nhận ACK
```

Trường hợp này giải thích một hành vi quan trọng của `TIME-WAIT`: endpoint ở TIME-WAIT vẫn cần nhận packet thuộc kết nối cũ và gửi lại ACK nếu FIN bị lặp. TIME-WAIT không đơn giản là trạng thái chờ ứng dụng; nó là một phần của độ tin cậy và an toàn của TCP.

## 6. Khi FIN hai chiều đi chéo nhau

Đôi khi A và B cùng quyết định đóng gần như đồng thời. A gửi FIN trong khi B cũng gửi FIN trước khi nhận FIN của A. Đây là **simultaneous close**.

Mỗi bên đã gửi FIN nên có thể ở `FIN-WAIT-1`. Khi nhận FIN của peer trước khi ACK cho FIN của chính mình đến, endpoint gửi ACK cho FIN peer và chuyển sang `CLOSING`. Khi ACK cho FIN của mình được nhận, endpoint chuyển sang `TIME-WAIT`.

Nếu một FIN hoặc ACK trong quá trình này bị mất, các quy tắc retransmission vẫn áp dụng: FIN chưa được ACK có thể được gửi lại; FIN trùng lặp được ACK lại. Thứ tự packet thực tế quyết định trạng thái trung gian, vì vậy không nên suy ra simultaneous close chỉ từ một FIN đơn lẻ.

## 7. Retransmission timer và RTO

TCP không gửi lại FIN theo một khoảng thời gian cố định do ứng dụng quy định. Việc truyền lại dựa trên **Retransmission Timeout (RTO)** của kết nối. RTO được tính toán từ ước lượng thời gian khứ hồi (RTT) và độ biến thiên RTT; thuật toán có thể điều chỉnh timeout theo tình hình mạng.

Khi segment chứa FIN chưa được xác nhận:

1. TCP lưu trạng thái cần thiết để truyền lại FIN.
2. Retransmission timer theo dõi thời gian chờ ACK.
3. Nếu ACK đến hợp lệ trước khi timeout, TCP hủy timer tương ứng và tiếp tục chuyển trạng thái đóng.
4. Nếu timeout xảy ra, TCP truyền lại FIN chưa được xác nhận.
5. Sau mỗi lần timeout, RTO thường được tăng theo cơ chế exponential backoff để tránh gửi lại quá dồn dập khi mạng đang gặp sự cố.
6. Nếu vượt giới hạn retry hoặc thời gian tồn tại của kết nối theo chính sách hệ điều hành, kết nối có thể bị từ bỏ và ứng dụng nhận lỗi.

Giá trị RTO, giới hạn retry và thời gian chờ cuối cùng khác nhau theo hệ điều hành, phiên bản và cấu hình. Packet capture cho thấy thời điểm retransmission thực tế; không nên suy ra một timer cố định chỉ từ một ví dụ.

FIN có thể đi kèm ACK và dữ liệu cuối cùng. Nếu FIN bị truyền lại, packet có thể được Wireshark gắn nhãn `TCP Retransmission` hoặc `TCP Spurious Retransmission` tùy dữ liệu capture và khả năng phân tích. Nhãn phân tích là gợi ý; cần xem sequence number, thời gian, ACK và hướng truyền để xác nhận.

## 8. Bảng tổng hợp các tình huống mất packet

| Sự cố | Trạng thái sender | Trạng thái receiver | Cơ chế phục hồi |
| --- | --- | --- | --- |
| FIN đầu tiên bị mất | `FIN-WAIT-1` | Vẫn `ESTABLISHED` | Sender timeout và truyền lại FIN; receiver nhận FIN rồi ACK |
| FIN đến, ACK của FIN bị mất | `FIN-WAIT-1` | Thường `CLOSE-WAIT` | Sender truyền lại FIN; receiver nhận FIN trùng lặp và gửi lại ACK |
| FIN của peer đến, ACK cuối bị mất | Thường `TIME-WAIT` | `LAST-ACK` | Receiver truyền lại FIN; endpoint TIME-WAIT gửi lại ACK |
| FIN và FIN đi chéo nhau | Có thể `FIN-WAIT-1`, rồi `CLOSING` | Tương tự ở chiều kia | Mỗi bên ACK FIN peer và chờ ACK cho FIN của mình |

Các trạng thái trong bảng mô tả đường đi phổ biến. Nếu ACK hoặc FIN khác cũng đến trong khoảng thời gian đó, trạng thái có thể chuyển nhanh hơn hoặc theo nhánh khác của TCP state machine.

## 9. Phân tích FIN retransmission bằng Wireshark và tcpdump

Khi kiểm tra một kết nối bị đóng chậm hoặc bị giữ ở trạng thái chờ, hãy lọc đúng cặp IP và cổng rồi theo dõi FIN cùng ACK theo thời gian.

Display filter Wireshark hữu ích:

```text
# Các segment có FIN
tcp.flags.fin == 1

# Các segment có ACK
tcp.flags.ack == 1

# Các lần truyền lại TCP được Wireshark nhận diện
tcp.analysis.retransmission

# FIN và retransmission cùng một luồng cụ thể
tcp.port == 443 && (tcp.flags.fin == 1 || tcp.analysis.retransmission)
```

Trên Linux:

```bash
# Bắt FIN, RST và các packet TCP trên cổng 443
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-fin|tcp-rst) != 0)'

# Xem các kết nối TCP cùng timer nếu kernel cung cấp thông tin
ss -tanop
```

Khi đọc capture, hãy trả lời các câu hỏi sau:

1. Endpoint nào gửi FIN đầu tiên? Ghi lại tuple, sequence number và thời điểm.
2. FIN có đến được capture ở đầu bên kia không?
3. Có ACK xác nhận FIN không? ACK có mang giá trị `FIN Seq + 1` (cộng thêm payload nếu FIN mang dữ liệu) không?
4. Nếu FIN xuất hiện lần nữa, nó có cùng sequence number và cùng chiều truyền không?
5. Receiver có gửi lại ACK sau FIN trùng lặp không?
6. Kết nối kết thúc bằng FIN/ACK hay RST? Trạng thái socket ở hai đầu có phù hợp với diễn biến capture không?

Một capture chỉ ở máy gửi có thể cho thấy FIN được phát đi nhưng không chứng minh packet đã đến peer. Một capture chỉ ở máy nhận có thể thấy FIN nhưng không biết ACK phản hồi có quay lại sender hay không. Nếu cần khoanh vùng chính xác, bắt gói ở cả hai đầu hoặc tại các điểm mạng trung gian.

## 10. Phân biệt retransmission với các hiện tượng khác

Không phải mọi FIN lặp lại đều có nghĩa ứng dụng gọi `close()` nhiều lần. TCP stack có thể tự truyền lại FIN vì chưa nhận được ACK. Cũng không nên nhầm retransmission với RST:

- **Retransmitted FIN** giữ sequence number logic của FIN chưa được xác nhận; mục tiêu là hoàn tất đóng kết nối tin cậy.
- **Duplicate FIN** là bản FIN receiver đã xử lý trước đó; receiver thường ACK lại mà không giao thêm một EOF mới cho ứng dụng.
- **RST** hủy kết nối theo cách abortive hoặc từ chối segment; nó không phải cơ chế truyền lại FIN.
- **Ứng dụng timeout** có thể đóng socket hoặc báo lỗi trong khi TCP vẫn đang thử retransmission; cần xem log ứng dụng cùng trạng thái kernel.

Ngoài ra, nếu một endpoint ở `FIN-WAIT-2` quá lâu, điều đó thường có nghĩa FIN của nó đã được ACK nhưng peer chưa gửi FIN chiều ngược lại. Đây có thể là ứng dụng peer chưa đóng socket sau khi nhận EOF. Vấn đề này khác với FIN bị mất hoặc ACK cho FIN bị mất.

## 11. Những điểm cần nhớ

- FIN tiêu thụ một vị trí sequence number; ACK xác nhận FIN bằng sequence number kế tiếp.
- Nếu FIN bị mất, sender ở `FIN-WAIT-1` truyền lại FIN sau RTO; receiver chỉ xử lý yêu cầu đóng khi FIN đến.
- Nếu ACK của FIN bị mất, sender truyền lại FIN; receiver nhận FIN trùng lặp và gửi ACK lại.
- Nếu ACK cuối cho FIN của peer bị mất, peer có thể truyền lại FIN; endpoint ở `TIME-WAIT` gửi lại ACK.
- TCP retransmission timer dựa trên RTO được tính từ RTT và biến thiên RTT; timeout thường tăng theo exponential backoff.
- `FIN-WAIT-1`, `FIN-WAIT-2`, `CLOSE-WAIT`, `LAST-ACK`, `CLOSING` và `TIME-WAIT` mô tả các giai đoạn khác nhau của quá trình đóng.
- Khi chẩn đoán, đối chiếu FIN, ACK, sequence number, thời điểm retransmission, trạng thái socket và packet capture ở cả hai đầu.
