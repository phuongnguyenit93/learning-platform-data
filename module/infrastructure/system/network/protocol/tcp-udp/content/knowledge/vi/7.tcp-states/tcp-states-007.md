# CLOSING

`CLOSING` là một trạng thái TCP xuất hiện trong trường hợp hai đầu **đóng kết nối đồng thời** và các segment `FIN` giao nhau trên đường truyền. Mỗi đầu đã gửi FIN của mình, nhưng lại nhận FIN từ peer trước khi nhận được ACK xác nhận FIN đã gửi. TCP phải xác nhận FIN của peer, đồng thời tiếp tục chờ ACK cho FIN của chính mình. Khi ACK đó đến, kết nối chuyển sang `TIME_WAIT`.

Trạng thái này thường tồn tại ngắn. Nó giúp mô tả chính xác một tình huống khác với đóng chủ động thông thường (`FIN_WAIT_1` → `FIN_WAIT_2` → `TIME_WAIT`) và đóng thụ động (`CLOSE_WAIT` → `LAST_ACK`). Hiểu điều kiện vào `CLOSING`, ý nghĩa của ACK và thứ tự các segment sẽ giúp đọc packet capture mà không nhầm `CLOSING` với `CLOSE_WAIT` hoặc `LAST_ACK`.

## 1. Vì sao TCP cần trạng thái CLOSING?

TCP là giao thức song công toàn phần. Mỗi chiều dữ liệu có thể kết thúc độc lập bằng FIN. Trong trường hợp thông thường, một đầu gửi FIN trước; đầu kia nhận FIN, gửi ACK, tiếp tục gửi dữ liệu nếu còn, rồi gửi FIN của nó. Đây là active close và passive close.

Nhưng hai ứng dụng có thể hoàn tất công việc gần như cùng lúc. A gửi FIN để đóng chiều A → B. Trước khi nhận FIN của A, B cũng gửi FIN để đóng chiều B → A. Hai FIN đang trên đường truyền theo hai hướng. Khi mỗi đầu nhận FIN của peer, nó đã gửi FIN của mình và vẫn đang chờ ACK cho FIN đó. Đây là tình huống dẫn đến `CLOSING`.

Điều kiện cốt lõi để một đầu vào `CLOSING` là:

- Đầu đó đang ở `FIN_WAIT_1`, nghĩa là đã gửi FIN và chưa nhận ACK xác nhận FIN của mình.
- Đầu đó nhận được FIN từ peer.
- FIN nhận được chưa đồng thời xác nhận FIN của chính đầu đó.

Khi nhận FIN của peer, TCP phải gửi ACK để xác nhận FIN ấy. Tuy nhiên, việc gửi ACK này không tự động xác nhận FIN mà đầu hiện tại đã gửi trước đó. Vì vậy, nó ở `CLOSING` và tiếp tục chờ ACK cho FIN của mình.

## 2. Trình tự đóng đồng thời và các gói FIN/ACK

Giả sử A và B đang ở trạng thái `ESTABLISHED`. Mỗi bên quyết định đóng chiều gửi của mình trước khi nhận FIN từ bên kia:

1. A gửi `FIN_A` và chuyển sang `FIN_WAIT_1`.
2. B gửi `FIN_B` và cũng chuyển sang `FIN_WAIT_1`.
3. A nhận `FIN_B`, gửi ACK xác nhận FIN của B. Vì A chưa nhận ACK cho `FIN_A`, A chuyển sang `CLOSING`.
4. B nhận `FIN_A`, gửi ACK xác nhận FIN của A. Vì B chưa nhận ACK cho `FIN_B`, B chuyển sang `CLOSING`.
5. A nhận ACK từ B xác nhận `FIN_A`, rồi chuyển sang `TIME_WAIT`.
6. B nhận ACK từ A xác nhận `FIN_B`, rồi chuyển sang `TIME_WAIT`.
7. Sau thời gian `2MSL`, mỗi đầu rời `TIME_WAIT` và chuyển sang `CLOSED`.

```mermaid
sequenceDiagram
    participant A as Đầu A
    participant B as Đầu B
    A->>B: FIN_A (A: ESTABLISHED → FIN_WAIT_1)
    B->>A: FIN_B (B: ESTABLISHED → FIN_WAIT_1)
    Note over A: Nhận FIN_B trước ACK cho FIN_A
    Note over A,B: Mỗi đầu nhận FIN peer trước ACK cho FIN của mình, gửi ACK và vào CLOSING
    par ACK xác nhận FIN_B
        A->>B: ACK_B (B nhận ACK cho FIN_B → TIME_WAIT)
    and ACK xác nhận FIN_A
        B->>A: ACK_A (A nhận ACK cho FIN_A → TIME_WAIT)
    end
    Note over A,B: Chờ 2MSL rồi chuyển CLOSED
```

Sơ đồ minh họa hai FIN giao nhau và hai ACK riêng. Trong thực tế, TCP có thể gộp ACK với dữ liệu hoặc với FIN ở chiều ngược lại. Nếu segment FIN nhận được đã có ACK xác nhận FIN của đầu hiện tại, đầu nhận có thể đi thẳng từ `FIN_WAIT_1` sang `TIME_WAIT` mà không ở `CLOSING`. Vì vậy, không phải mọi trường hợp hai ứng dụng đóng gần nhau đều tạo ra trạng thái `CLOSING` quan sát được.

## 3. ACK xác nhận FIN như thế nào?

FIN tiêu thụ một số thứ tự TCP, giống như một byte trong không gian sequence number. Nếu FIN không mang dữ liệu và có sequence number là `x`, ACK xác nhận FIN sẽ có acknowledgment number là `x + 1` (tính theo modulo `2^32`). Nếu segment chứa `n` byte dữ liệu bắt đầu tại `x` rồi mới đến FIN, ACK sẽ xác nhận đến `x + n + 1`.

Ví dụ đơn giản:

| Segment | Sequence number | Dữ liệu | Cờ | Ý nghĩa |
|---|---:|---:|---|---|
| A → B | 5000 | 0 byte | FIN | A kết thúc chiều gửi; FIN chiếm số thứ tự 5000 |
| B → A | 9000 | 0 byte | FIN | B kết thúc chiều gửi; FIN chiếm số thứ tự 9000 |
| A → B | 5001 | 0 byte | ACK | ACK number 9001 xác nhận FIN của B |
| B → A | 9001 | 0 byte | ACK | ACK number 5001 xác nhận FIN của A |

Các giá trị trên chỉ minh họa số thứ tự và ACK; ACK segment có thể có sequence number riêng theo trạng thái luồng dữ liệu ở chiều gửi. Điều quan trọng là phân biệt ACK nào xác nhận FIN của peer và ACK nào xác nhận FIN do đầu hiện tại gửi.

Khi A gửi ACK number 9001, A xác nhận FIN của B. ACK này không nhất thiết xác nhận FIN_A. Chỉ khi A nhận một segment có acknowledgment number bao phủ số thứ tự FIN_A thì A mới biết FIN của mình đã được peer nhận. Đây là lý do A có thể ở `CLOSING` sau khi đã ACK FIN của B.

## 4. Chuyển trạng thái vào và ra khỏi CLOSING

`CLOSING` là một trạng thái chuyển tiếp giữa `FIN_WAIT_1` và `TIME_WAIT` trong simultaneous close. Luồng cơ bản:

```mermaid
stateDiagram-v2
    ESTABLISHED --> FIN_WAIT_1: Gửi FIN của mình
    FIN_WAIT_1 --> FIN_WAIT_2: Nhận ACK xác nhận FIN của mình
    FIN_WAIT_1 --> CLOSING: Nhận FIN peer trước ACK cho FIN của mình
    FIN_WAIT_1 --> TIME_WAIT: Nhận FIN peer kèm ACK xác nhận FIN của mình
    CLOSING --> TIME_WAIT: Nhận ACK xác nhận FIN của mình
    FIN_WAIT_2 --> TIME_WAIT: Nhận FIN peer / gửi ACK
    TIME_WAIT --> CLOSED: Hết 2MSL
```

Trong `CLOSING`, TCP đã nhận FIN của peer và gửi ACK để xác nhận. Kết nối vẫn chưa thể hoàn tất vì FIN của chính mình chưa được xác nhận. Khi ACK cho FIN của mình đến, TCP chuyển sang `TIME_WAIT`. Nếu ACK bị mất, peer có thể truyền lại FIN; đầu đang ở `CLOSING` sẽ ACK lại FIN lặp. Nếu FIN của chính mình chưa được ACK, TCP cũng có thể truyền lại FIN theo cơ chế retransmission và bộ định thời của TCP.

Các nhánh reset và timeout có thể kết thúc kết nối theo cách khác. Nếu nhận RST hợp lệ, TCP xử lý reset thay vì tiếp tục trình tự đóng bình thường. Thời gian retransmission và cách xử lý timeout phụ thuộc thuật toán TCP cùng triển khai hệ điều hành; không có một thời lượng `CLOSING` cố định áp dụng cho mọi nền tảng.

## 5. Phân biệt CLOSING với các trạng thái đóng gần giống

Các trạng thái sau đều có thể xuất hiện quanh lúc kết nối kết thúc, nhưng chúng biểu thị những sự kiện khác nhau:

| Trạng thái | FIN của đầu cục bộ đã gửi? | FIN của peer đã nhận? | Đang chờ điều gì? |
|---|---|---|---|
| `FIN_WAIT_1` | Có | Chưa | ACK cho FIN của mình hoặc FIN từ peer |
| `FIN_WAIT_2` | Có | Có thể chưa | FIN từ peer; FIN của mình đã được ACK |
| `CLOSE_WAIT` | Chưa | Có | Ứng dụng cục bộ hoàn tất và đóng chiều gửi |
| `CLOSING` | Có | Có | ACK xác nhận FIN của mình |
| `LAST_ACK` | Có | Có | ACK cho FIN cuối do bên đóng thụ động gửi |
| `TIME_WAIT` | Có | Có | Hết thời gian 2MSL sau ACK cuối |

### CLOSING và CLOSE_WAIT

`CLOSE_WAIT` xảy ra khi đầu cục bộ nhận FIN trước khi tự gửi FIN. TCP ACK FIN của peer, báo cho ứng dụng rằng peer đã kết thúc chiều gửi, rồi chờ ứng dụng đóng chiều gửi cục bộ. Nếu `CLOSE_WAIT` kéo dài, thường cần kiểm tra ứng dụng có quên gọi `close()` hoặc `shutdown()` hay không.

`CLOSING` xảy ra sau khi đầu cục bộ đã gửi FIN nhưng chưa nhận ACK cho FIN đó, rồi mới nhận FIN từ peer. Nó không chờ ứng dụng quyết định gửi FIN; FIN cục bộ đã được gửi rồi. Nó chờ ACK xác nhận FIN cục bộ.

### CLOSING và LAST_ACK

`LAST_ACK` là trạng thái của bên đóng thụ động sau khi ứng dụng đã đóng chiều gửi và TCP gửi FIN cuối cùng. FIN của peer đã được ACK trước đó, còn FIN cục bộ đang chờ ACK. `CLOSING` cũng chờ ACK cho FIN cục bộ, nhưng FIN của peer đến khi FIN cục bộ vẫn chưa được ACK, tạo ra tình huống FIN giao nhau.

### CLOSING và TIME_WAIT

Trong `CLOSING`, FIN của chính mình chưa được ACK. Trong `TIME_WAIT`, FIN của mình đã được xác nhận, FIN của peer đã được nhận và ACK cuối đã được gửi. `TIME_WAIT` giữ trạng thái để xử lý FIN truyền lại và ngăn segment cũ ảnh hưởng đến một kết nối mới dùng lại cùng endpoint.

## 6. Vì sao trạng thái CLOSING thường tồn tại ngắn?

Khi FIN giao nhau, mỗi đầu gửi ACK cho FIN của peer. Các ACK này xác nhận FIN đang chờ ở đầu kia. Khi ACK đến nơi, đầu đang ở `CLOSING` có thể chuyển sang `TIME_WAIT`. Nếu mạng hoạt động bình thường và không mất gói, khoảng thời gian này thường ngắn.

`CLOSING` kéo dài hoặc retransmission lặp lại có thể gợi ý:

- ACK xác nhận FIN bị mất trên đường truyền.
- FIN hoặc ACK bị lọc bởi firewall, NAT hay thiết bị trung gian.
- Đường đi bất đối xứng khiến một chiều lưu lượng gặp lỗi.
- Peer bị dừng, mất kết nối hoặc không còn xử lý segment.
- Packet capture chỉ được thực hiện ở một phía nên không quan sát được ACK đã đến đầu kia hay chưa.

Không nên kết luận lỗi chỉ từ một lần nhìn thấy `CLOSING`. Hãy xem thời điểm bắt đầu, thời gian tồn tại, các segment FIN/ACK và số lần truyền lại. Một socket thoáng qua ở `CLOSING` có thể là kết quả bình thường của simultaneous close.

## 7. Quan sát CLOSING trên Linux và Windows

Trên Linux, `ss` có thể lọc socket theo trạng thái TCP:

```bash
# Liệt kê socket TCP ở trạng thái CLOSING
ss -tan state closing

# Xem các trạng thái TCP khác để đối chiếu
ss -tan
```

Các cột địa chỉ/cổng cục bộ và peer giúp xác định kết nối nào đang ở trạng thái này. Nếu cần biết tiến trình sở hữu socket, có thể dùng quyền phù hợp với `ss -tanp state closing`.

Trên Windows PowerShell, lọc các kết nối theo thuộc tính `State`:

```powershell
Get-NetTCPConnection |
    Where-Object { $_.State -eq 'Closing' } |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

Nếu hệ điều hành hoặc phiên bản công cụ không hiển thị trạng thái này trong danh sách, hãy dựa vào packet capture để xác định trình tự FIN/ACK. Có thể dùng `netstat -ano` để đối chiếu endpoint và PID, sau đó kiểm tra tiến trình liên quan.

## 8. Phân tích FIN và ACK trong Wireshark

Để hiểu vì sao một socket vào `CLOSING`, cần bắt gói từ trước khi hai đầu đóng kết nối. Trong Wireshark, tìm đúng TCP stream rồi lần theo sequence number, acknowledgment number và cờ FIN/ACK.

| Display filter | Mục đích |
|---|---|
| `tcp.stream eq 0` | Giới hạn vào một luồng TCP (thay `0` bằng số stream cần xem) |
| `tcp.flags.fin == 1` | Tìm các segment mang FIN |
| `tcp.flags.ack == 1` | Tìm các segment có ACK |
| `tcp.flags.reset == 1` | Tìm segment mang RST |
| `tcp.analysis.retransmission` | Tìm segment được Wireshark nhận diện là truyền lại |
| `tcp.analysis.duplicate_ack` | Tìm ACK trùng lặp được Wireshark nhận diện |

Một cách đọc thực tế:

1. Tìm FIN đầu tiên của A và ghi lại sequence number.
2. Tìm FIN của B và xác nhận nó được gửi trước khi B nhận FIN của A (nếu có thể quan sát ở cả hai phía).
3. Xem ACK của A xác nhận FIN_B; ACK number phải bao phủ byte FIN của B.
4. Xem ACK của B xác nhận FIN_A; ACK number phải bao phủ byte FIN của A.
5. Kiểm tra FIN hoặc ACK có bị truyền lại, mất hoặc bị RST thay thế hay không.

Ví dụ, nếu A gửi FIN có sequence number 5000 và B gửi FIN có sequence number 9000, ACK từ A xác nhận FIN_B thường có acknowledgment number 9001; ACK từ B xác nhận FIN_A thường có acknowledgment number 5001 nếu hai FIN không mang dữ liệu. Nếu có payload trước FIN, tính thêm số byte payload.

Có thể bắt các segment kết thúc bằng `tcpdump`:

```bash
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-fin|tcp-rst) != 0)'
```

Lệnh này tìm FIN hoặc RST trên cổng TCP 443. Để phân tích đầy đủ ACK xác nhận FIN, nên bắt toàn bộ TCP stream trong khoảng thời gian đóng kết nối, vì ACK có thể không mang FIN hoặc RST.

## 9. Các tình huống thực tế và cách xử lý

### Hai dịch vụ chủ động đóng cùng lúc

Một ứng dụng client và một server đều có timeout riêng. Khi timeout gần nhau, cả hai có thể gọi thao tác đóng và gửi FIN trước khi nhận FIN từ peer. Nếu các FIN giao nhau trước ACK tương ứng, hai TCP stack có thể đi qua `CLOSING`. Đây là hành vi giao thức bình thường. Không cần sửa ứng dụng chỉ vì trạng thái này xuất hiện thoáng qua.

### ACK cho FIN bị mất

Giả sử A nhận FIN_B và gửi ACK, nhưng ACK bị mất. B chưa biết FIN_B đã được A nhận nên có thể truyền lại FIN_B. A còn giữ trạng thái đủ để ACK lại FIN lặp. Khi ACK đến được B và ACK cho FIN_A cũng được trao đổi đầy đủ, các bên mới tiến đến `TIME_WAIT` hoặc đóng hoàn toàn theo trạng thái tương ứng.

### Chỉ thấy một phía ở CLOSING

Không bắt buộc cả hai máy đều phải được quan sát ở `CLOSING` cùng lúc. Packet có thể đến theo thứ tự khác, ACK có thể được gộp với segment khác, hoặc một đầu có thể nhận FIN kèm ACK xác nhận FIN của mình và đi thẳng đến `TIME_WAIT`. Hãy đánh giá trạng thái mỗi đầu độc lập dựa trên segment thực tế.

### Ứng dụng báo kết nối đã đóng nhưng kernel vẫn giữ trạng thái

Ứng dụng có thể đã gọi `shutdown()` hoặc `close()`, nhưng TCP vẫn cần xử lý ACK, retransmission hoặc TIME_WAIT. Trạng thái socket trong kernel không nhất thiết biến mất ngay khi hàm đóng ở ứng dụng trả về. Cần phân biệt vòng đời file descriptor với vòng đời trạng thái TCP.

## 10. Những hiểu lầm cần tránh

**“CLOSING có nghĩa ứng dụng đang đóng socket.”** Không chính xác. Đây là trạng thái của TCP stack, được xác định bởi các sự kiện FIN/ACK cụ thể; tên trạng thái không phản ánh trực tiếp một lệnh đang chạy trong ứng dụng.

**“CLOSING giống CLOSE_WAIT.”** Không đúng. `CLOSE_WAIT` nghĩa là đã nhận FIN của peer nhưng chưa gửi FIN cục bộ. `CLOSING` nghĩa là FIN cục bộ đã được gửi, FIN của peer cũng đã đến, nhưng FIN cục bộ chưa được ACK.

**“Hai bên gửi FIN là chắc chắn thấy CLOSING.”** Không luôn luôn. Nếu FIN nhận được đồng thời ACK xác nhận FIN cục bộ, trạng thái có thể chuyển trực tiếp sang `TIME_WAIT`. Thứ tự đến của FIN và ACK quyết định nhánh chuyển trạng thái.

**“CLOSING kéo dài luôn là lỗi ứng dụng.”** Không nhất thiết. Có thể do ACK hoặc FIN bị mất, đường truyền bất đối xứng hoặc timeout. Cần xem packet capture và trạng thái ở cả hai đầu trước khi kết luận.

**“ACK cho FIN của peer cũng xác nhận FIN của mình.”** Không đúng trừ khi acknowledgment number trong segment đó thực sự bao phủ sequence number của FIN cục bộ. Phải đọc đúng chiều và đúng ACK number.

## 11. Quy trình ghi nhận sự cố CLOSING

Khi gặp socket `CLOSING`, ghi lại địa chỉ IP và cổng của hai đầu, PID/tiến trình sở hữu socket, thời điểm bắt đầu và thời gian tồn tại. Thu thập packet capture chứa FIN, ACK, sequence number, acknowledgment number và retransmission. Nếu có thể, bắt gói đồng thời ở hai đầu để xác định ACK có rời một đầu, đến đầu kia và được xử lý hay không.

Hãy xác nhận lần lượt: mỗi đầu đã gửi FIN chưa; FIN của peer đến trước hay sau ACK cho FIN cục bộ; ACK number nào xác nhận FIN nào; có retransmission hoặc RST không; và trạng thái có chuyển sang `TIME_WAIT` hay không. Sau đó đối chiếu với log ứng dụng để biết hai ứng dụng chủ động kết thúc gần như đồng thời hay có lỗi trong quá trình truyền.

`CLOSING` là trạng thái ngắn thường gắn với simultaneous close. Nó thể hiện TCP đang xác nhận FIN của peer trong khi vẫn chờ ACK cho FIN của chính mình. Khi đọc đúng thứ tự FIN/ACK và sequence number, ta có thể phân biệt trạng thái này với `CLOSE_WAIT`, `LAST_ACK` và `TIME_WAIT`, đồng thời xác định liệu đây là kết quả đóng bình thường hay dấu hiệu mất gói trên đường truyền.
