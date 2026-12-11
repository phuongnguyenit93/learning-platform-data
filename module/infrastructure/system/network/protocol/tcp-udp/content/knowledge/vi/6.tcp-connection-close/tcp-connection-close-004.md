# Đóng chủ động, đóng thụ động và đóng đồng thời

TCP là kết nối hai chiều. Khi một ứng dụng hoàn tất việc gửi dữ liệu, nó cần thông báo cho đầu kia rằng mình sẽ không gửi thêm byte nào theo chiều đó. TCP dùng cờ **FIN** để đóng từng chiều của luồng byte; vì hai chiều độc lập, một kết nối thường cần hai lần FIN để đóng hoàn toàn. Cách hai đầu gửi FIN quyết định đây là **đóng chủ động (active close)**, **đóng thụ động (passive close)** hay **đóng đồng thời (simultaneous close)**.

Hiểu các kiểu đóng kết nối giúp đọc trạng thái TCP như `FIN_WAIT_1`, `CLOSE_WAIT`, `LAST_ACK` và `TIME_WAIT`, phân biệt đóng bình thường với reset bằng `RST`, đồng thời tìm nguyên nhân khi ứng dụng giữ socket quá lâu hoặc gặp lỗi đóng kết nối.

## 1. FIN đóng một chiều của luồng TCP

TCP cung cấp hai luồng byte độc lập: một chiều từ A sang B và một chiều từ B sang A. Khi A gửi `FIN`, A báo rằng nó đã gửi xong dữ liệu theo chiều A → B. B vẫn có thể gửi dữ liệu theo chiều B → A cho đến khi B cũng gửi FIN.

FIN là một cờ trong TCP header và tiêu thụ một số thứ tự (sequence number), giống như một byte trong không gian số thứ tự. Nếu FIN được gửi trong segment không có dữ liệu với sequence number là `x`, ACK xác nhận FIN sẽ có giá trị `x + 1` (tính theo modulo 2^32). Nếu segment mang `n` byte dữ liệu bắt đầu tại `x` rồi mới đến FIN, ACK sẽ xác nhận đến `x + n + 1`. Dữ liệu có thể được gửi cùng segment FIN nếu ứng dụng đã ghi dữ liệu cuối trước khi đóng chiều gửi.

FIN không có nghĩa toàn bộ ứng dụng ở đầu kia đã xử lý xong dữ liệu. ACK xác nhận TCP stack nhận FIN; ứng dụng cần tự định nghĩa phản hồi nghiệp vụ nếu cần xác nhận công việc đã hoàn tất.

## 2. Đóng chủ động (active close)

Đầu tiên gửi FIN được gọi là bên đóng chủ động. Đây có thể là máy khách hoặc máy chủ; vai trò phụ thuộc bên nào hoàn tất gửi trước. Bên đóng chủ động thường đi qua các trạng thái `FIN_WAIT_1`, `FIN_WAIT_2` rồi `TIME_WAIT`.

Giả sử máy khách hoàn tất việc gửi dữ liệu trước:

1. Máy khách gửi `FIN` và chuyển từ `ESTABLISHED` sang `FIN_WAIT_1`.
2. Máy chủ nhận FIN, xác nhận bằng `ACK`. Máy khách nhận ACK và chuyển sang `FIN_WAIT_2`.
3. Máy chủ có thể tiếp tục gửi dữ liệu theo chiều còn lại. Khi máy chủ hoàn tất, nó gửi FIN.
4. Máy khách nhận FIN, gửi ACK cuối cùng và chuyển sang `TIME_WAIT`.
5. Sau khi hết thời gian `TIME_WAIT`, máy khách chuyển sang `CLOSED`.

```mermaid
sequenceDiagram
    participant C as Máy khách (đóng chủ động)
    participant S as Máy chủ (đóng thụ động)
    C->>S: FIN (C: ESTABLISHED → FIN_WAIT_1)
    S->>C: ACK (C: FIN_WAIT_1 → FIN_WAIT_2)
    Note over S: CLOSE_WAIT; ứng dụng có thể tiếp tục gửi dữ liệu
    S->>C: Dữ liệu còn lại (nếu có)
    S->>C: FIN (S: CLOSE_WAIT → LAST_ACK)
    C->>S: ACK (C: FIN_WAIT_2 → TIME_WAIT)
    Note over C: Chờ 2MSL rồi CLOSED
    Note over S: Nhận ACK cuối → CLOSED
```

Đây là trình tự khái niệm thường gặp. Trong thực tế, segment ACK có thể được kết hợp với dữ liệu hoặc FIN ở chiều ngược lại. Vì vậy, đóng TCP thường được mô tả là trao đổi bốn bước, nhưng số packet quan sát được có thể ít hoặc nhiều hơn tùy thời điểm ứng dụng gửi dữ liệu và cách TCP gộp các cờ.

### Trạng thái của bên đóng chủ động

| Trạng thái | Ý nghĩa |
|---|---|
| `ESTABLISHED` | Kết nối đang trao đổi dữ liệu hai chiều |
| `FIN_WAIT_1` | Đã gửi FIN, đang chờ FIN được ACK hoặc nhận FIN từ peer |
| `FIN_WAIT_2` | FIN của mình đã được ACK; chờ peer gửi FIN để đóng chiều còn lại |
| `TIME_WAIT` | Đã nhận FIN của peer và gửi ACK cuối; chờ hết 2MSL |
| `CLOSED` | Không còn trạng thái kết nối TCP |

`FIN_WAIT_2` không nhất thiết là lỗi. Peer có thể vẫn cần thời gian gửi phản hồi hoặc hoàn tất xử lý. Tuy nhiên, nếu ứng dụng phía peer không bao giờ gửi FIN, kết nối có thể ở `FIN_WAIT_2` lâu; hệ điều hành có thể áp dụng timeout riêng cho trạng thái này.

## 3. Đóng thụ động (passive close)

Bên nhận FIN đầu tiên là bên đóng thụ động. Khi đang ở `ESTABLISHED`, nó nhận FIN và gửi ACK. TCP chuyển sang `CLOSE_WAIT`, thể hiện rằng chiều gửi của peer đã đóng, nhưng chiều gửi của chính nó vẫn còn mở.

Ứng dụng ở bên đóng thụ động có thể đọc hết dữ liệu đã được TCP nhận trước FIN. Sau khi hoàn tất xử lý và không còn dữ liệu cần gửi, ứng dụng đóng chiều gửi của mình; TCP gửi FIN và chuyển sang `LAST_ACK`. Khi nhận ACK cho FIN này, TCP chuyển sang `CLOSED`.

```mermaid
stateDiagram-v2
    [*] --> ESTABLISHED
    ESTABLISHED --> CLOSE_WAIT: Nhận FIN / gửi ACK
    CLOSE_WAIT --> LAST_ACK: Ứng dụng đóng chiều gửi / gửi FIN
    LAST_ACK --> CLOSED: Nhận ACK cho FIN
    CLOSED --> [*]
```

### Vì sao CLOSE_WAIT kéo dài đáng chú ý?

`CLOSE_WAIT` thường cho biết TCP stack đã nhận FIN và đã thông báo cho ứng dụng rằng peer không còn gửi dữ liệu. Ứng dụng vẫn giữ socket mở vì chưa gọi thao tác đóng chiều gửi hoặc chưa giải phóng socket.

Một vài kết nối `CLOSE_WAIT` trong thời gian ngắn là bình thường. Nếu số lượng tăng liên tục và không giảm, cần kiểm tra ứng dụng có bỏ quên `close()`/`shutdown()` trong nhánh xử lý lỗi, chờ một tác vụ không kết thúc, hoặc giữ tham chiếu đến socket quá lâu hay không. Đây thường là dấu hiệu quản lý vòng đời socket ở ứng dụng.

## 4. Đóng đồng thời (simultaneous close)

Đóng đồng thời xảy ra khi cả hai đầu gửi FIN trước khi nhận FIN từ đầu kia. Trường hợp này ít gặp hơn active/passive close nhưng TCP vẫn xử lý được.

Ví dụ, A và B cùng hoàn tất gửi gần như cùng lúc:

1. A gửi FIN và vào `FIN_WAIT_1`.
2. B cũng gửi FIN và vào `FIN_WAIT_1`.
3. A nhận FIN của B, gửi ACK và chuyển sang `CLOSING` vì FIN của A chưa được ACK.
4. B nhận FIN của A, gửi ACK và cũng chuyển sang `CLOSING`.
5. Khi mỗi bên nhận ACK xác nhận FIN của chính mình, bên đó chuyển sang `TIME_WAIT`.
6. Sau 2MSL, mỗi bên rời `TIME_WAIT` và chuyển sang `CLOSED`.

```mermaid
sequenceDiagram
    participant A as Đầu A
    participant B as Đầu B
    A->>B: FIN (A: FIN_WAIT_1)
    B->>A: FIN (B: FIN_WAIT_1)
    A->>B: ACK (A: CLOSING)
    B->>A: ACK (B: CLOSING)
    Note over A,B: Khi nhận ACK cho FIN của mình, mỗi đầu vào TIME_WAIT
    Note over A,B: Hết 2MSL rồi chuyển CLOSED
```

Trong một số trường hợp, FIN và ACK có thể đến theo thứ tự khác hoặc được gộp trong cùng segment. Điều quan trọng là phân biệt hai sự kiện: nhận FIN của peer và nhận ACK cho FIN của chính mình. Khi cả hai đầu đã gửi FIN trước khi nhận FIN đối diện, trạng thái `CLOSING` có thể xuất hiện.

## 5. Half-close: đóng một chiều nhưng vẫn nhận dữ liệu

Do TCP là song công toàn phần (full-duplex), một ứng dụng có thể ngừng gửi mà vẫn tiếp tục nhận. Đây gọi là **half-close** (đóng một nửa kết nối).

Ví dụ, một máy khách gửi xong yêu cầu đến máy chủ rồi gọi `shutdown(socket, SHUT_WR)` trên hệ thống POSIX. Hệ điều hành gửi FIN theo chiều máy khách → máy chủ. Máy khách vẫn có thể gọi `recv()` để đọc phản hồi từ máy chủ. Sau khi máy chủ gửi xong phản hồi và đóng chiều gửi, máy khách nhận FIN và hoàn tất đóng kết nối.

```text
Máy khách                         Máy chủ
Gửi yêu cầu ---------------------> Nhận yêu cầu
FIN (không gửi thêm) ------------> ACK
Đọc phản hồi <------------------- Gửi phản hồi
Nhận FIN <----------------------- FIN
ACK ----------------------------> Nhận ACK
```

Half-close hữu ích khi giao thức ứng dụng dùng việc kết thúc luồng gửi như một dấu hiệu “đã gửi hết yêu cầu”, trong khi vẫn cần nhận kết quả. Ví dụ, một client gửi toàn bộ nội dung đầu vào rồi half-close chiều ghi để server biết không còn byte yêu cầu nào, sau đó chờ phản hồi.

Các API socket có thể biểu diễn hành vi này theo cách khác nhau. Trên POSIX, `shutdown(fd, SHUT_WR)` đóng chiều gửi nhưng giữ chiều nhận; `SHUT_RD` tắt chiều nhận ở cấp API; `SHUT_RDWR` tắt cả hai chiều. Gọi `close()` giải phóng file descriptor; hành vi TCP cuối cùng còn phụ thuộc các tham chiếu descriptor, dữ liệu đang chờ và tùy chọn như `SO_LINGER`.

## 6. TIME_WAIT và vai trò của 2MSL

`TIME_WAIT` thường xuất hiện ở bên gửi ACK cuối cùng trong active close. Trong simultaneous close, cả hai đầu có thể đi vào TIME_WAIT. Trạng thái này là một phần bình thường của TCP, không phải dấu hiệu tự động của rò rỉ kết nối.

TCP giữ trạng thái TIME_WAIT trong khoảng **2MSL** (hai lần Maximum Segment Lifetime) theo mô hình giao thức. Mục đích chính gồm:

1. **Đảm bảo ACK cuối có cơ hội được gửi lại:** nếu ACK cuối bị mất, peer có thể truyền lại FIN. Đầu ở TIME_WAIT còn trạng thái để nhận FIN lặp lại và gửi ACK lần nữa.
2. **Ngăn segment cũ gây nhầm lẫn với kết nối mới:** các segment trễ từ kết nối cũ có thời gian biến mất trước khi cùng bộ địa chỉ/cổng được dùng lại theo cách có thể gây nhầm lẫn.

MSL là giới hạn thời gian một segment có thể tồn tại trong mạng theo mô hình TCP; giá trị timeout thực tế và cách triển khai có thể khác nhau giữa hệ điều hành. Không nên mặc định TIME_WAIT luôn bằng một con số giây giống nhau trên mọi nền tảng.

Một máy chủ có nhiều kết nối ngắn có thể có nhiều socket TIME_WAIT. Điều này thường là bình thường vì mỗi kết nối đã đóng vẫn cần giữ trạng thái trong khoảng chờ. Nếu cần giảm áp lực, trước hết nên xem xét tái sử dụng kết nối, connection pooling và thiết kế vòng đời kết nối. Không nên tùy tiện vô hiệu hóa TIME_WAIT hoặc chỉnh tham số hệ thống khi chưa hiểu tác động đến segment trễ và việc tái sử dụng endpoint.

## 7. Đóng bình thường bằng FIN và hủy kết nối bằng RST

FIN biểu thị việc một đầu đã hoàn tất gửi dữ liệu theo một chiều. TCP vẫn có thể xác nhận dữ liệu đã nhận và cho phép chiều còn lại tiếp tục hoạt động. Đây là cơ chế đóng có trật tự (graceful close).

`RST` (Reset) có ý nghĩa khác: nó đặt lại kết nối ngay lập tức. RST có thể xuất hiện khi một cổng không có dịch vụ nhận, ứng dụng hoặc hệ điều hành hủy kết nối, hoặc một thiết bị mạng chủ động từ chối. Khi nhận RST, ứng dụng thường nhận lỗi như `ECONNRESET` (tên lỗi tùy hệ điều hành) thay vì nhận một FIN để kết thúc luồng có trật tự.

| Đặc điểm | FIN | RST |
|---|---|---|
| Ý nghĩa | Đóng một chiều gửi | Đặt lại/hủy trạng thái kết nối |
| Có thể tiếp tục nhận dữ liệu chiều kia? | Có, cho đến khi chiều kia đóng | Thường không; kết nối bị hủy |
| Kết thúc thông thường | Có ACK và FIN từ hai chiều | Reset, không có trình tự FIN hai chiều |
| Dữ liệu đang chờ | TCP hoàn tất truyền/ACK theo trạng thái trước khi đóng | Có thể bị loại bỏ hoặc không được ứng dụng nhận đầy đủ |

RST không nhất thiết là bằng chứng của một cuộc tấn công. Khi chẩn đoán, cần xác định ai gửi RST, thời điểm gửi, trạng thái socket và log ứng dụng. Một RST từ máy chủ khi nhận SYN đến cổng không có dịch vụ lắng nghe khác với RST xuất hiện giữa một phiên đang truyền dữ liệu.

## 8. Trạng thái TCP khi đóng kết nối

Bảng dưới đây tóm tắt những trạng thái thường gặp trong quá trình đóng:

| Trạng thái | Sự kiện điển hình | Vai trò |
|---|---|---|
| `FIN_WAIT_1` | Đã gửi FIN, chờ ACK hoặc FIN từ peer | Bên đóng chủ động |
| `FIN_WAIT_2` | FIN của mình đã được ACK, chờ FIN của peer | Bên đóng chủ động |
| `CLOSE_WAIT` | Đã nhận FIN và gửi ACK; ứng dụng chưa đóng chiều gửi | Bên đóng thụ động |
| `LAST_ACK` | Bên đóng thụ động đã gửi FIN cuối, chờ ACK | Bên đóng thụ động |
| `CLOSING` | Cả hai gửi FIN; đã nhận FIN peer nhưng FIN của mình chưa được ACK | Đóng đồng thời |
| `TIME_WAIT` | Đã gửi ACK cuối sau khi nhận FIN của peer | Thường là bên đóng chủ động; có thể cả hai bên trong simultaneous close |
| `CLOSED` | Không còn trạng thái kết nối | Đã hoàn tất |

Sơ đồ khái quát cho active close và passive close:

```mermaid
stateDiagram-v2
    state "Đóng chủ động" as Active {
        [*] --> A_EST: ESTABLISHED
        A_EST --> FIN_WAIT_1: Gửi FIN
        FIN_WAIT_1 --> FIN_WAIT_2: Nhận ACK cho FIN
        FIN_WAIT_1 --> CLOSING: Nhận FIN trước ACK cho FIN của mình
        CLOSING --> TIME_WAIT: Nhận ACK cho FIN của mình
        FIN_WAIT_2 --> TIME_WAIT: Nhận FIN / gửi ACK
        TIME_WAIT --> [*]: Hết 2MSL
    }
    state "Đóng thụ động" as Passive {
        [*] --> P_EST: ESTABLISHED
        P_EST --> CLOSE_WAIT: Nhận FIN / gửi ACK
        CLOSE_WAIT --> LAST_ACK: Ứng dụng đóng chiều gửi / gửi FIN
        LAST_ACK --> [*]: Nhận ACK cho FIN
    }
```

Các chuyển trạng thái thực tế còn có nhánh xử lý retransmission, FIN đến trước hoặc sau ACK, timeout và reset. Bảng và sơ đồ tập trung vào luồng đóng bình thường để dễ đọc; khi phân tích packet capture, hãy đối chiếu từng segment với trạng thái cụ thể của từng đầu.

## 9. Chẩn đoán sự cố đóng kết nối

Khi ứng dụng hoặc máy chủ có nhiều socket ở trạng thái đóng, hãy kiểm tra cả trạng thái kernel và trình tự packet. Một số lệnh hữu ích:

```bash
# Xem kết nối TCP và trạng thái
ss -tan

# Đếm các kết nối theo trạng thái
ss -tan | awk 'NR > 1 {count[$1]++} END {for (state in count) print state, count[state]}'

# Bắt FIN, RST và các segment liên quan trên cổng dịch vụ
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-fin|tcp-rst) != 0)'
```

Trên Windows PowerShell:

```powershell
Get-NetTCPConnection |
    Group-Object State |
    Sort-Object Count -Descending |
    Select-Object Name, Count

Get-NetTCPConnection -State CloseWait
Get-NetTCPConnection -State TimeWait
```

Trong Wireshark, các display filter sau giúp quan sát:

| Filter | Mục đích |
|---|---|
| `tcp.flags.fin == 1` | Tìm segment có FIN |
| `tcp.flags.reset == 1` | Tìm segment có RST |
| `tcp.flags.ack == 1 && tcp.flags.fin == 1` | Tìm FIN được gửi kèm ACK |
| `tcp.analysis.retransmission` | Tìm segment TCP được nhận diện là truyền lại |
| `tcp.stream eq 0` | Giới hạn vào một TCP stream cụ thể (thay số theo stream cần xem) |

### Đọc các triệu chứng phổ biến

- **Nhiều socket `CLOSE_WAIT`:** peer đã gửi FIN nhưng ứng dụng cục bộ chưa đóng socket/chiều gửi. Kiểm tra đường đi code, tác vụ đang chờ và xử lý ngoại lệ để tìm nơi bỏ sót `close()` hoặc `shutdown()`.
- **Nhiều socket `FIN_WAIT_2`:** máy cục bộ đã gửi FIN và nhận ACK, nhưng peer chưa gửi FIN. Kiểm tra ứng dụng phía peer có hoàn tất giao thức và đóng chiều gửi hay không; cũng xem timeout của hệ điều hành.
- **Nhiều socket `TIME_WAIT`:** thường là hệ quả của nhiều kết nối ngắn mà máy này chủ động đóng. Xác định tốc độ tạo kết nối, endpoint chịu trách nhiệm active close và khả năng dùng connection pooling.
- **Thấy FIN truyền lại:** ACK cho FIN có thể đã mất hoặc peer chưa phản hồi. Kiểm tra packet capture ở hai đầu và đường đi của ACK.
- **Thấy RST giữa phiên:** xác định bên gửi RST, ứng dụng có abort socket, process có kết thúc bất thường hay thiết bị trung gian reset kết nối.
- **Ứng dụng báo lỗi sau khi đã gửi FIN:** có thể ứng dụng đã đóng chiều gửi nhưng vẫn cần đọc phản hồi; kiểm tra xem có vô tình đóng toàn bộ socket thay vì half-close hay không.

Một bản bắt gói ở một phía chỉ cho thấy những gì giao diện đó quan sát được. Nếu FIN rời máy A nhưng không thấy ở máy B, cần bắt gói ở cả hai đầu hoặc kiểm tra thiết bị trung gian để xác định vị trí mất packet. Đồng thời, nhớ rằng FIN/ACK thuộc tầng TCP; việc ứng dụng hoàn tất giao dịch cần được xác nhận bằng giao thức ứng dụng.

## 10. Nguyên tắc thiết kế ứng dụng

Ứng dụng nên xác định rõ bên nào chịu trách nhiệm kết thúc trao đổi, khi nào dữ liệu đã gửi hết và khi nào cần half-close. Với giao thức request/response, có thể gửi xong yêu cầu, half-close chiều ghi và tiếp tục đọc phản hồi nếu giao thức phía server hỗ trợ cách làm này. Với kết nối được tái sử dụng, chỉ đóng khi không còn công việc hoặc khi chính sách vòng đời yêu cầu.

Luôn xử lý các trường hợp peer đóng trước, peer reset, timeout, dữ liệu còn trong bộ đệm và lỗi xảy ra trong lúc đóng. Đảm bảo socket được giải phóng trên cả đường thành công lẫn đường lỗi. Khi thấy `CLOSE_WAIT`, kiểm tra ứng dụng chưa đóng; khi thấy `TIME_WAIT`, xác định đây có phải kết quả bình thường của active close; khi thấy `RST`, điều tra nguyên nhân hủy kết nối.

FIN đóng một chiều một cách có trật tự, RST hủy trạng thái kết nối, và active/passive/simultaneous close mô tả thứ tự hai đầu trao đổi FIN. Phân biệt các khái niệm này giúp quản lý socket đúng cách, tránh rò rỉ tài nguyên và đọc trạng thái TCP chính xác khi xử lý sự cố.
