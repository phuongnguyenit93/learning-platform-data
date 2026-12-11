# SYN và FIN chiếm không gian số thứ tự

TCP đánh số dữ liệu theo **byte trong luồng**, không đánh số theo từng packet. Ngoài byte dữ liệu, hai cờ điều khiển `SYN` và `FIN` cũng chiếm mỗi cờ một vị trí trong không gian số thứ tự (*sequence space*). Quy tắc này giúp TCP xác nhận việc thiết lập và kết thúc từng chiều kết nối bằng cùng cơ chế sequence number và acknowledgment number.

Điểm cần nhớ là `SYN` dùng một số thứ tự để đánh dấu điểm bắt đầu luồng; byte dữ liệu đầu tiên sau SYN có số thứ tự kế tiếp. `FIN` đánh dấu vị trí kết thúc sau byte dữ liệu cuối cùng và cũng chiếm một số thứ tự. Vì vậy, ACK xác nhận SYN hoặc FIN thường tăng thêm một, ngay cả khi segment không mang dữ liệu ứng dụng.

## 1. Sequence number đếm byte, không đếm segment

Mỗi chiều của kết nối TCP có không gian số thứ tự riêng. Sequence number trong segment cho biết vị trí của byte đầu tiên trong phần dữ liệu; nếu segment mang SYN, số đó là Initial Sequence Number (ISN). TCP dùng số thứ tự để ghép dữ liệu đúng thứ tự, nhận biết dữ liệu trùng lặp và xác định phần nào đã được xác nhận.

Ví dụ, nếu một segment có:

```text
Sequence Number = 1000
TCP payload length = 500 bytes
```

thì segment mang các byte có số thứ tự từ 1000 đến 1499. Byte tiếp theo mà đầu nhận mong đợi là 1500, nên ACK cộng dồn có thể là `1500`.

```text
Không gian số thứ tự trong một chiều

1000                       1499 1500
  |--------------------------|   |
       500 byte dữ liệu          Byte kế tiếp
                                 được mong đợi
```

TCP không yêu cầu mỗi lần `send()` của ứng dụng tạo đúng một segment. Một lần gửi có thể được chia thành nhiều segment, và nhiều lần gửi có thể được ghép vào một segment. Sequence number vẫn đếm byte liên tục trong luồng, nên ranh giới lần gọi API không quyết định cách đánh số.

## 2. SYN chiếm một vị trí trong sequence space

Khi một đầu gửi SYN để mở kết nối, trường Sequence Number mang ISN của đầu đó. SYN tiêu thụ một vị trí trong sequence space dù không chứa byte dữ liệu ứng dụng. Do đó, byte đầu tiên được gửi sau SYN bắt đầu tại `ISN + 1`.

Giả sử máy khách chọn `ISN = 1000`:

```text
Máy khách -> Máy chủ
  SYN: Seq = 1000

Máy chủ -> Máy khách
  SYN-ACK: Ack = 1001

Máy khách -> Máy chủ
  ACK: Seq = 1001
```

SYN-ACK xác nhận SYN của máy khách bằng `Ack = 1001`, nghĩa là máy chủ đã nhận vị trí SYN 1000 và đang chờ byte hoặc vị trí tiếp theo là 1001. Nếu máy khách gửi dữ liệu ngay sau khi bắt tay, dữ liệu đầu tiên của nó bắt đầu ở sequence number 1001.

### Bắt tay ba bước với hai ISN

Máy khách và máy chủ chọn ISN độc lập. Giả sử máy khách chọn `x = 1000`, máy chủ chọn `y = 7000`:

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: SYN, Seq = 1000
    S-->>C: SYN-ACK, Seq = 7000, Ack = 1001
    C->>S: ACK, Seq = 1001, Ack = 7001
    Note over C,S: Hai chiều dữ liệu bắt đầu sau ISN tương ứng
```

Hai trường sequence number và acknowledgment number thuộc hai chiều khác nhau:

- `Seq = 1000` trong SYN của máy khách thuộc không gian số thứ tự máy khách đến máy chủ.
- `Ack = 1001` trong SYN-ACK xác nhận không gian số thứ tự máy khách đến máy chủ.
- `Seq = 7000` trong SYN-ACK thuộc không gian số thứ tự máy chủ đến máy khách.
- `Ack = 7001` trong ACK cuối xác nhận SYN của máy chủ.

Không cộng sequence number của hai chiều với nhau. Mỗi đầu theo dõi số thứ tự gửi của chính mình và ACK để xác nhận dữ liệu từ đầu kia.

## 3. Dữ liệu gửi sau SYN bắt đầu ở ISN cộng một

Sau khi SYN đã chiếm một vị trí, payload đầu tiên bắt đầu tại số thứ tự kế tiếp. Nếu máy khách có `ISN = 1000` và gửi 300 byte dữ liệu sau khi bắt tay, dải byte đó là 1001–1300. Byte tiếp theo có thể được gửi sẽ là 1301.

| Sự kiện theo chiều máy khách đến máy chủ | Sequence number | Số vị trí được tiêu thụ |
|---|---:|---:|
| SYN | 1000 | 1 |
| 300 byte dữ liệu | 1001–1300 | 300 |
| Byte tiếp theo | 1301 | Chưa được gửi |

Trong một số cơ chế như TCP Fast Open, segment SYN có thể mang dữ liệu ứng dụng. Khi đó SYN vẫn chiếm một vị trí; dữ liệu đi kèm SYN bắt đầu ở `ISN + 1`. Nếu SYN có 20 byte dữ liệu với ISN 1000, các byte dữ liệu có số thứ tự 1001–1020 và vị trí tiếp theo sau phần dữ liệu là 1021.

Điều này cho thấy không nên suy luận rằng segment có cờ SYN luôn có payload bằng 0. Cần đọc cả cờ, sequence number và độ dài payload trong bản capture.

## 4. FIN chiếm một vị trí sau byte dữ liệu cuối cùng

Khi một đầu không gửi thêm dữ liệu theo một chiều, TCP gửi FIN. FIN được đặt sau byte dữ liệu cuối cùng trong sequence space và tiêu thụ một vị trí. Nếu không có dữ liệu mới, sequence number của FIN là số thứ tự kế tiếp mà đầu gửi đang dùng.

Ví dụ, máy khách đã gửi 300 byte bắt đầu tại 1001, tức byte cuối cùng là 1300. Nếu máy khách kết thúc chiều gửi ngay sau đó, FIN có `Sequence Number = 1301`:

```text
Máy khách -> Máy chủ
  SYN:  Seq = 1000
  Data: Seq = 1001, Length = 300  (byte 1001 đến 1300)
  FIN:  Seq = 1301

Máy chủ -> Máy khách
  ACK:  Ack = 1302
```

ACK `1302` xác nhận cả dữ liệu đến byte 1300 và FIN ở vị trí 1301. Nếu FIN đến đúng thứ tự, đầu nhận đã nhận toàn bộ sequence space liên tục đến hết FIN và đang chờ vị trí 1302 tiếp theo.

FIN không phải byte dữ liệu ứng dụng. Nó là một vị trí điều khiển trong sequence space, vì vậy không làm tăng số byte payload TCP mà ứng dụng đọc được.

## 5. Segment có thể mang dữ liệu và FIN cùng lúc

FIN có thể được gửi trong cùng segment với những byte dữ liệu cuối cùng. Trong trường hợp đó, Sequence Number của segment chỉ vị trí byte dữ liệu đầu tiên; FIN chiếm vị trí ngay sau toàn bộ payload.

Giả sử một segment có:

```text
Sequence Number = 2000
TCP payload length = 100 bytes
Flags = FIN, ACK
```

Payload mang byte 2000–2099. FIN chiếm vị trí 2100. Nếu nhận liên tục toàn bộ segment, ACK tiếp theo là `2101`.

\[
\text{Next ACK} = \text{Seq} + \text{Payload Length} + 1_{FIN}
\]

Trong đó `1_FIN` bằng 1 nếu cờ FIN được đặt, và bằng 0 nếu không. Nếu segment cũng có SYN, SYN được tính ở đầu sequence space theo quy tắc riêng; một segment thông thường không đồng thời dùng SYN và FIN cho một luồng kết nối đã thiết lập.

Với segment chỉ mang dữ liệu, không có SYN hoặc FIN, số thứ tự kế tiếp là:

\[
\text{Next Seq} = \text{Seq} + \text{Payload Length}
\]

Hai công thức giúp đọc nhanh sequence number và ACK trong capture mà không nhầm độ dài payload với số vị trí đã tiêu thụ.

## 6. ACK xác nhận cả byte dữ liệu và vị trí SYN/FIN

ACK cộng dồn (*cumulative acknowledgment*) thường cho biết byte hoặc vị trí sequence space tiếp theo mà bên nhận đang mong đợi. Khi ACK tiến lên, nó xác nhận tất cả dữ liệu liên tục trước vị trí đó, bao gồm cả SYN hoặc FIN nếu các cờ đó nằm trong phần sequence space đã nhận.

Ví dụ theo chiều máy khách đến máy chủ:

| Đã nhận liên tục | ACK tiếp theo |
|---|---:|
| SYN ở 1000 | 1001 |
| SYN 1000 và dữ liệu 1001–1300 | 1301 |
| SYN, dữ liệu đến 1300 và FIN ở 1301 | 1302 |

ACK trong segment là thông tin xác nhận chiều ngược lại. Ví dụ, ACK `1302` do máy chủ gửi xác nhận dữ liệu và FIN mà máy khách đã gửi; nó không nói gì về byte dữ liệu máy chủ đang gửi về máy khách. Muốn đọc chiều máy chủ đến máy khách, cần theo dõi sequence number riêng của máy chủ.

Nếu một đoạn dữ liệu bị mất hoặc đến sai thứ tự, ACK cộng dồn thường không vượt qua khoảng trống. Ví dụ, nếu bên nhận đã có byte 1001–1100 nhưng thiếu 1101–1200, ACK tiếp tục chỉ byte 1101 là vị trí đang mong đợi, dù các byte phía sau có thể đã đến. Khi khoảng trống được lấp, ACK mới có thể tiến lên.

## 7. Truyền lại không cấp số thứ tự mới

Nếu SYN, dữ liệu hoặc FIN bị mất, TCP có thể truyền lại phần sequence space chưa được xác nhận. Bản truyền lại đại diện cho cùng vị trí trong luồng và thường giữ nguyên sequence number, chứ không tạo một dải số mới.

Ví dụ, máy khách gửi FIN với `Seq = 1301`, nhưng ACK cho FIN bị mất. Máy khách có thể truyền lại FIN ở cùng vị trí `1301`. Máy chủ nhận FIN trùng lặp có thể gửi lại ACK `1302`.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant N as Mạng
    participant S as Máy chủ
    C->>S: FIN, Seq = 1301
    S-->>N: ACK, Ack = 1302
    Note over N: ACK bị mất
    C->>S: FIN truyền lại, Seq = 1301
    S-->>C: ACK truyền lại, Ack = 1302
```

Việc lặp lại cùng sequence number giúp TCP nhận biết dữ liệu hoặc cờ điều khiển trùng lặp. Đầu nhận không giao lại byte đã nhận cho ứng dụng như dữ liệu mới; nó xử lý segment theo trạng thái và vị trí sequence space rồi gửi ACK phù hợp.

## 8. Sequence space quay vòng theo modulo 2³²

Sequence Number và Acknowledgment Number là trường 32 bit. Sau giá trị lớn nhất `2^32 - 1`, số thứ tự quay vòng về 0. Phép cộng sequence number phải được hiểu theo modulo `2^32`:

\[
\text{Next Seq} = (\text{Seq} + \text{Length} + \text{Control}) \bmod 2^{32}
\]

`Control` là số vị trí tiêu thụ bởi SYN và/hoặc FIN. Với một segment TCP thông thường, mỗi cờ SYN hoặc FIN đóng góp một vị trí nếu được đặt.

Ví dụ, nếu một segment có sequence number `2^32 - 2` và mang 4 byte dữ liệu, dải sequence space sẽ đi qua điểm quay vòng. Giá trị số thứ tự sau khi cộng không còn tăng như số nguyên không giới hạn. TCP dùng phép so sánh số thứ tự theo modulo và giới hạn cửa sổ để phân biệt dữ liệu mới với dữ liệu cũ.

Khi xem Wireshark, số thứ tự thường được hiển thị ở dạng tương đối để dễ theo dõi, bắt đầu từ 0 hoặc một mốc thuận tiện của luồng. Có thể bật hiển thị số thứ tự tuyệt đối trong tùy chọn TCP nếu cần đối chiếu giá trị thô. Đừng so sánh sequence number tương đối của hai luồng khác nhau như thể chúng dùng chung một gốc.

## 9. Cách đọc sequence number và ACK trong Wireshark

Khi chọn một TCP packet trong Wireshark, mở phần **Transmission Control Protocol** và quan sát:

- `Sequence Number`: vị trí bắt đầu của segment trong sequence space gửi.
- `Acknowledgment Number`: vị trí tiếp theo mà bên gửi ACK đang mong đợi ở chiều ngược lại, khi cờ ACK được bật.
- `TCP Segment Len` hoặc `tcp.len`: số byte payload TCP trong segment.
- `Flags`: kiểm tra SYN và FIN để biết segment có tiêu thụ thêm vị trí điều khiển hay không.
- `Next Sequence Number`: nếu được Wireshark giải mã, đây là vị trí kế tiếp sau payload và các cờ tiêu thụ sequence space.

Một số display filter hữu ích:

```text
tcp.flags.syn == 1
tcp.flags.fin == 1
tcp.flags.ack == 1
tcp.len > 0
tcp.analysis.retransmission
```

Ví dụ, nếu một segment có `Seq = 1001`, `tcp.len = 300`, không có SYN hoặc FIN, thì vị trí kế tiếp là 1301. Nếu segment kế tiếp có FIN tại `Seq = 1301`, ACK sau khi nhận liên tục FIN sẽ là 1302.

Wireshark có thể hiển thị sequence number tương đối theo luồng. Khi đối chiếu hai bản capture hoặc so sánh với log của hệ điều hành, hãy kiểm tra xem công cụ có đang dùng relative sequence numbers hay raw sequence numbers.

## 10. Kiểm tra bằng tcpdump

Trên Linux, có thể thu các packet của một kết nối rồi xem sequence number và cờ TCP:

```bash
# Thu packet TCP trên cổng 443
sudo tcpdump -ni eth0 -s 0 -w sequence-check.pcap 'tcp port 443'

# Đọc file và yêu cầu hiển thị sequence number tuyệt đối
tcpdump -nn -S -vv -r sequence-check.pcap
```

Tùy chọn `-S` yêu cầu tcpdump hiển thị sequence number tuyệt đối thay vì dạng tương đối. Thay `eth0` bằng giao diện thực tế. Nếu cần phân tích chính xác ACK và cờ SYN/FIN, có thể mở file pcap trong Wireshark để xem từng trường đã giải mã.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Sequence number đếm packet | TCP đánh số byte dữ liệu trong luồng; SYN và FIN cũng chiếm mỗi cờ một vị trí. |
| SYN không có payload nên không ảnh hưởng ACK | SYN tiêu thụ một vị trí, nên ACK xác nhận SYN là ISN cộng một. |
| FIN không mang dữ liệu nên không có sequence number riêng | FIN nằm ở vị trí kế tiếp sau dữ liệu cuối và tiêu thụ một vị trí. |
| ACK xác nhận số packet đã nhận | ACK cộng dồn xác nhận sequence space liên tục đến vị trí tiếp theo đang chờ. |
| Segment truyền lại được cấp sequence number mới | Retransmission dùng lại vị trí sequence space của dữ liệu hoặc cờ cần xác nhận. |
| Sequence number hai chiều dùng chung một dãy | Mỗi chiều TCP có ISN và sequence space độc lập. |
| FIN luôn là segment riêng không có payload | FIN có thể đi cùng dữ liệu cuối cùng; vị trí FIN nằm sau payload. |

## 12. Tự kiểm tra

1. **Máy khách gửi SYN với `Seq = 5000`.** Máy chủ xác nhận bằng `Ack = 5001` vì SYN tiêu thụ một vị trí.
2. **Sau SYN, máy khách gửi 200 byte bắt đầu ở `Seq = 5001`.** Byte cuối là 5200 và vị trí tiếp theo là 5201.
3. **Máy khách gửi FIN sau phần dữ liệu trên.** FIN có `Seq = 5201`; ACK xác nhận FIN đúng thứ tự là 5202.
4. **Một segment có `Seq = 900`, payload 50 byte và cờ FIN.** Payload chiếm 900–949, FIN chiếm 950, nên ACK tiếp theo là 951 nếu nhận liên tục.
5. **ACK cho FIN bị mất và FIN được truyền lại.** FIN truyền lại vẫn dùng sequence number cũ; đầu nhận có thể gửi lại cùng ACK.
6. **Hai chiều TCP có ISN khác nhau.** Sequence number và ACK phải được phân tích theo chiều gửi tương ứng, không cộng trộn hai dãy.
7. **Một segment có sequence number gần `2^32 - 1`.** Phép cộng phải quay vòng theo modulo `2^32`, không coi sequence number là số nguyên không giới hạn.

Khi tính ACK tiếp theo, hãy bắt đầu từ sequence number của segment, cộng số byte payload, rồi cộng thêm một cho mỗi cờ SYN hoặc FIN có tiêu thụ sequence space. Theo dõi riêng từng chiều và nhớ phép quay vòng 32 bit. Quy tắc này giải thích vì sao một SYN hoặc FIN không mang byte ứng dụng vẫn làm số ACK tăng lên.
