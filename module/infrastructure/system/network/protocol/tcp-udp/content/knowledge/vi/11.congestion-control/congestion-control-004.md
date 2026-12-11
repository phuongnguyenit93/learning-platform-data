# Congestion Avoidance và nguyên lý AIMD

TCP phải điều chỉnh lượng dữ liệu đang lưu chuyển để tránh đưa quá nhiều dữ liệu vào mạng. Nếu tốc độ gửi vượt khả năng chuyển tiếp của router, liên kết hoặc hàng đợi trung gian, hàng đợi có thể tăng dài, độ trễ tăng và packet bị loại bỏ. **Congestion avoidance** là giai đoạn TCP tăng tốc độ gửi một cách thận trọng sau khi đã thăm dò dung lượng ban đầu. Một nguyên lý kinh điển của giai đoạn này là **AIMD** (*Additive Increase, Multiplicative Decrease*): tăng cửa sổ từng bước nhỏ khi mạng hoạt động ổn định và giảm cửa sổ theo tỷ lệ khi phát hiện tín hiệu tắc nghẽn.

AIMD giúp TCP sử dụng dung lượng mạng hiệu quả mà vẫn phản ứng khi tải vượt quá khả năng phục vụ. Để hiểu đúng, cần phân biệt `cwnd` với cửa sổ nhận `rwnd`, nhận biết `ssthresh`, hiểu cách ACK tạo nhịp tăng cửa sổ và phân biệt phản ứng với mất gói hoặc ECN.

## 1. Congestion avoidance giải quyết vấn đề gì?

Một đường truyền có dung lượng hữu hạn. Nhiều luồng TCP, UDP và các loại lưu lượng khác có thể cùng chia sẻ router và liên kết. Nếu tổng lượng dữ liệu đến một nút vượt khả năng chuyển tiếp, packet phải chờ trong hàng đợi. Khi hàng đợi gần đầy, packet mới có thể bị loại bỏ. Hệ quả thường thấy là:

- RTT tăng do packet phải chờ lâu trong hàng đợi.
- Packet loss tăng khi hàng đợi hoặc bộ đệm bị đầy.
- TCP phải truyền lại dữ liệu bị mất, làm giảm thông lượng hữu ích.
- Các luồng cùng chia sẻ liên kết có thể ảnh hưởng lẫn nhau.

Điều khiển tắc nghẽn TCP giới hạn lượng dữ liệu được phép lưu chuyển trên mạng. Bên gửi duy trì **congestion window** (`cwnd`) để ước lượng mức dữ liệu đang bay (*flight size*) phù hợp với tình trạng mạng. `cwnd` được điều chỉnh theo phản hồi quan sát được, ví dụ ACK, mất gói hoặc thông báo ECN.

Congestion avoidance là một giai đoạn trong thuật toán điều khiển tắc nghẽn. Nó thường bắt đầu khi `cwnd` đạt ngưỡng `ssthresh`, sau giai đoạn slow start. Trong congestion avoidance, TCP tăng cửa sổ chậm hơn để thăm dò thêm dung lượng mà không tăng theo cấp số nhân.

## 2. Phân biệt `cwnd`, `rwnd` và `ssthresh`

Ba giá trị thường xuất hiện khi phân tích TCP nhưng có vai trò khác nhau:

| Giá trị | Ai duy trì hoặc quảng bá? | Ý nghĩa |
|---|---|---|
| `cwnd` | Bên gửi TCP duy trì | Giới hạn dữ liệu đang lưu chuyển theo ước lượng khả năng của mạng |
| `rwnd` | Bên nhận quảng bá trong TCP Window | Giới hạn dữ liệu theo dung lượng bộ đệm mà bên nhận sẵn sàng tiếp nhận |
| `ssthresh` | Bên gửi TCP duy trì | Ngưỡng phân biệt slow start với congestion avoidance trong các thuật toán kiểu Reno |

Lượng dữ liệu chưa được xác nhận mà bên gửi có thể duy trì thường bị giới hạn bởi cửa sổ nhỏ hơn giữa `cwnd` và `rwnd`:

\[
\text{FlightSize} \leq \min(\text{cwnd},\text{rwnd})
\]

`rwnd` bảo vệ máy nhận khỏi bị tràn bộ đệm; `cwnd` bảo vệ mạng khỏi lượng dữ liệu quá lớn. Một kết nối có thể bị giới hạn bởi một trong hai cửa sổ hoặc cả hai. Nếu `rwnd` nhỏ, tăng `cwnd` có thể không làm thông lượng tăng. Nếu `cwnd` nhỏ do tắc nghẽn, máy nhận còn nhiều bộ đệm cũng không cho phép bên gửi vượt giới hạn mạng.

`ssthresh` là ngưỡng nội bộ ở bên gửi, không phải trường được quảng bá trong TCP header. Nó cũng không phải kích thước bộ đệm nhận. Trong các thuật toán TCP Reno cổ điển, `ssthresh` thường được cập nhật khi phát hiện tắc nghẽn để lần tăng tiếp theo thận trọng hơn.

## 3. Slow start chuyển sang congestion avoidance

Khi bắt đầu một kết nối hoặc khởi động lại sau một số sự kiện mất gói, TCP thường dùng **slow start** để thăm dò dung lượng khả dụng. Trong slow start, `cwnd` tăng nhanh theo số ACK nhận được. Khi cửa sổ gần gấp đôi mỗi RTT, tốc độ thăm dò có tính chất tăng theo cấp số nhân trong mô hình lý tưởng.

Khi `cwnd` đạt hoặc vượt `ssthresh`, thuật toán chuyển sang congestion avoidance. Thay vì tiếp tục tăng nhanh, bên gửi tăng `cwnd` chậm hơn, xấp xỉ một MSS mỗi RTT trong TCP Reno cổ điển nếu cửa sổ được sử dụng đầy đủ và ACK đến đều.

```mermaid
stateDiagram-v2
    [*] --> SlowStart: Bắt đầu kết nối
    SlowStart --> CongestionAvoidance: cwnd đạt ssthresh
    CongestionAvoidance --> FastRecovery: Phát hiện mất gói bằng duplicate ACK
    FastRecovery --> CongestionAvoidance: Phục hồi theo thuật toán
    SlowStart --> SlowStart: Timeout / cwnd giảm về mức khởi đầu
    CongestionAvoidance --> SlowStart: Timeout / cwnd giảm mạnh
```

Sơ đồ mô tả khái quát một thuật toán kiểu Reno. Trạng thái và cách phục hồi chính xác thay đổi theo phiên bản TCP, loại tín hiệu tắc nghẽn và thuật toán được hệ điều hành sử dụng.

## 4. AIMD là gì?

AIMD kết hợp hai quy tắc:

- **Additive Increase (AI):** khi chưa có tín hiệu tắc nghẽn, tăng `cwnd` theo một lượng cộng gần như cố định trong mỗi RTT.
- **Multiplicative Decrease (MD):** khi phát hiện tắc nghẽn, nhân `cwnd` với một hệ số nhỏ hơn 1 để giảm tải nhanh.

Trong TCP Reno cổ điển, một mô tả thường dùng là tăng khoảng một MSS mỗi RTT và giảm cửa sổ còn khoảng một nửa khi phát hiện mất gói bằng fast retransmit. Hệ số giảm `β = 0.5` là ví dụ kinh điển của AIMD, không phải quy tắc bắt buộc cho mọi thuật toán TCP hiện đại.

Có thể biểu diễn nguyên lý ở dạng đơn giản:

\[
\text{Nếu không có tín hiệu tắc nghẽn: } cwnd \leftarrow cwnd + \alpha
\]

\[
\text{Nếu phát hiện tắc nghẽn: } cwnd \leftarrow \beta \cdot cwnd,
\quad 0 < \beta < 1
\]

Trong mô hình AIMD cổ điển, `α` là mức tăng cộng dồn trong một khoảng thời gian, thường được quy đổi thành khoảng một MSS mỗi RTT; `β` là hệ số giảm. TCP Reno thường dùng mức giảm gần một nửa khi phản ứng với một số dạng mất gói. Thuật toán khác có thể dùng hàm tăng/giảm khác.

## 5. Additive increase: tăng từng bước nhỏ

Trong congestion avoidance kiểu Reno, TCP dùng ACK để điều chỉnh `cwnd`. Một cách mô tả ở mức mỗi ACK là tăng một lượng xấp xỉ:

\[
\Delta cwnd \approx \frac{MSS^2}{cwnd}
\]

Khi một cửa sổ dữ liệu đầy được xác nhận qua một RTT, tổng các mức tăng nhỏ này xấp xỉ một MSS. Nhờ vậy, `cwnd` tăng tuyến tính theo thời gian thay vì tăng gấp đôi như slow start.

Ví dụ với MSS giả định là 1.000 byte và cửa sổ đang ở mức 10 MSS, TCP Reno có thể tăng tổng cộng khoảng 1 MSS trong một RTT. Nếu ACK đến đều và đường truyền chưa báo hiệu tắc nghẽn, cửa sổ có thể tiến từ 10 MSS lên khoảng 11 MSS sau một RTT.

Tốc độ tăng thực tế phụ thuộc số ACK, ACK aggregation, delayed ACK, ứng dụng có giữ đường truyền đầy dữ liệu hay không và chi tiết thuật toán. Vì vậy, “một MSS mỗi RTT” là mô hình giải thích hữu ích cho Reno, không phải cam kết rằng mọi kết nối sẽ tăng đúng như vậy trong mọi khoảng thời gian.

## 6. Multiplicative decrease: giảm theo tỷ lệ khi có tắc nghẽn

Khi TCP phát hiện tín hiệu tắc nghẽn, bên gửi giảm `cwnd` để giảm lượng dữ liệu đưa vào mạng. Với TCP Reno cổ điển, nếu phát hiện mất segment qua ba ACK trùng lặp (*triple duplicate ACK*), bên gửi thực hiện fast retransmit và giảm ngưỡng `ssthresh`, thường lấy xấp xỉ một nửa `FlightSize` nhưng không thấp hơn mức tối thiểu quy định. Cửa sổ được điều chỉnh để phục hồi theo fast recovery rồi quay lại congestion avoidance.

Ví dụ minh họa với `cwnd = 16 MSS` và hệ số giảm `β = 0.5`:

\[
16\ MSS \times 0.5 = 8\ MSS
\]

Sau khi giảm, TCP tăng lại từng bước nhỏ nếu ACK tiếp tục đến và không có tín hiệu tắc nghẽn mới. Điều này tạo khoảng trống cho hàng đợi giảm tải, giảm khả năng tiếp tục mất gói.

**Timeout** thường là tín hiệu nghiêm trọng hơn ba ACK trùng lặp vì bên gửi không nhận được ACK tiến triển trong thời gian chờ. Trong TCP Reno, timeout thường làm `ssthresh` giảm theo `FlightSize` và `cwnd` được đưa về cửa sổ khởi đầu để chạy slow start lại. Chi tiết chính xác phụ thuộc thuật toán và triển khai.

## 7. AIMD tạo dạng tăng tuyến tính và giảm đột ngột

Khi biểu diễn `cwnd` theo thời gian, AIMD cổ điển tạo hình dạng răng cưa: cửa sổ tăng dần khi mạng ổn định, sau đó giảm mạnh khi có tín hiệu tắc nghẽn, rồi tăng lại.

```text
cwnd
  |
16|                    /|                  /|
14|                 /  |               /  |
12|              /     |            /     |
10|           /        |         /        |
 8|        /           |      /           |
 6|     /              |   /              |
 4|  /                 | /                 |
  +-------------------+--------------------+----> thời gian
                 mất gói              mất gói
```

Đây là hình minh họa nguyên lý, không phải biểu đồ đo thực tế. Cửa sổ tăng tuyến tính trong congestion avoidance, rồi giảm theo tỷ lệ sau tín hiệu tắc nghẽn. Trong mạng thật, RTT, ACK, ứng dụng và thuật toán có thể khiến đường cong không đều.

## 8. Ví dụ từng bước với AIMD

Giả sử một luồng TCP Reno có MSS là 1.000 byte, đang ở congestion avoidance và `cwnd = 8 MSS`. Mạng chưa phát hiện tắc nghẽn trong các RTT tiếp theo:

| RTT giả định | `cwnd` đầu RTT | Thay đổi trong RTT | `cwnd` cuối RTT |
|---:|---:|---:|---:|
| 1 | 8 MSS | +1 MSS | 9 MSS |
| 2 | 9 MSS | +1 MSS | 10 MSS |
| 3 | 10 MSS | +1 MSS | 11 MSS |
| 4 | 11 MSS | +1 MSS | 12 MSS |
| 5 | 12 MSS | +1 MSS | 13 MSS |

Giả sử sau đó bên gửi phát hiện mất gói bằng fast retransmit và dùng hệ số giảm 0,5. Cửa sổ mục tiêu theo mô hình đơn giản giảm từ khoảng 13 MSS xuống khoảng 6,5 MSS; cách làm tròn và trạng thái fast recovery phụ thuộc thuật toán. Sau khi phục hồi, TCP tiếp tục tăng dần trong congestion avoidance.

Ví dụ này giả định ACK clock ổn định, `rwnd` không giới hạn luồng và ứng dụng luôn có dữ liệu để gửi. Nếu ứng dụng chỉ gửi một ít dữ liệu rồi nghỉ, `cwnd` có thể không được sử dụng đầy đủ và mức tăng quan sát được sẽ khác.

## 9. Vì sao AIMD có thể giúp các luồng chia sẻ công bằng?

AIMD có hai đặc tính hữu ích khi nhiều luồng cùng chia sẻ một liên kết:

- Tăng cộng dồn giúp các luồng đang có tốc độ thấp có cơ hội tăng dần khi còn dung lượng.
- Giảm theo tỷ lệ khiến luồng đang sử dụng nhiều dung lượng giảm nhiều hơn về lượng tuyệt đối khi cùng áp dụng một tỷ lệ giảm.

Trong mô hình lý tưởng với các luồng có RTT tương đương và cùng nhận tín hiệu tắc nghẽn, AIMD có xu hướng hội tụ về cách chia sẻ dung lượng tương đối công bằng. Đây là trực giác về tính công bằng và hội tụ, không phải bảo đảm mọi luồng Internet sẽ có throughput bằng nhau.

RTT khác nhau, điểm nghẽn khác nhau, ứng dụng không liên tục gửi dữ liệu, thuật toán congestion control khác nhau và chính sách hàng đợi có thể làm mức chia sẻ thực tế lệch đáng kể. Một luồng có RTT ngắn có thể nhận ACK nhanh hơn và tăng cửa sổ theo thời gian nhanh hơn trong một số mô hình.

## 10. Tín hiệu tắc nghẽn: mất gói và ECN

TCP cần tín hiệu để biết khi nào nên giảm `cwnd`. Hai loại tín hiệu thường được nhắc đến là mất gói và ECN.

### Mất gói

Mất segment có thể được suy ra từ ACK trùng lặp hoặc retransmission timeout:

- **Ba ACK trùng lặp trong TCP Reno cổ điển:** gợi ý một segment bị mất nhưng các segment phía sau vẫn đến được. TCP có thể fast retransmit segment bị thiếu và đi vào fast recovery.
- **Retransmission timeout:** không có ACK tiến triển trong thời gian chờ. TCP truyền lại dữ liệu và thường giảm tốc độ mạnh hơn so với fast recovery.

Mất gói thường được dùng làm tín hiệu tắc nghẽn trong TCP truyền thống, nhưng không phải mọi mất gói đều do hàng đợi mạng đầy. Lỗi đường truyền hoặc nhiễu vô tuyến cũng có thể gây mất segment. Thuật toán TCP có thể phản ứng với mất gói theo quy tắc của nó dù nguyên nhân vật lý là gì.

### Explicit Congestion Notification (ECN)

ECN cho phép thiết bị mạng báo hiệu tắc nghẽn bằng cách đánh dấu packet thay vì phải loại bỏ packet. Khi hai đầu TCP và đường truyền hỗ trợ, router có thể đặt dấu CE (*Congestion Experienced*) trong trường ECN của IP header. Đầu nhận báo tín hiệu đó về bên gửi qua cờ ECE trong TCP ACK. Bên gửi giảm cửa sổ tắc nghẽn rồi gửi segment có cờ CWR để báo đã phản ứng.

```mermaid
sequenceDiagram
    participant S as TCP bên gửi
    participant R as Router
    participant D as TCP bên nhận
    S->>R: IP packet ECN-capable
    Note over R: Hàng đợi có dấu hiệu tắc nghẽn
    R->>D: Packet được đánh dấu CE
    D-->>S: TCP ACK có ECE
    Note over S: Giảm cwnd theo thuật toán
    S->>D: Segment có CWR
```

ECN không loại bỏ mọi khả năng mất gói và không thay thế điều khiển tắc nghẽn. Nó bổ sung một tín hiệu sớm để bên gửi có thể phản ứng trước khi hàng đợi phải loại bỏ packet. Cách thương lượng và phản ứng chi tiết phụ thuộc TCP stack và thuật toán congestion control.

## 11. AIMD không phải thuật toán duy nhất của TCP hiện đại

AIMD là mô hình nền tảng để hiểu TCP congestion avoidance, đặc biệt với TCP Reno cổ điển. Các thuật toán hiện đại có thể điều chỉnh cửa sổ theo hàm khác, sử dụng ước lượng băng thông và RTT hoặc mô hình hóa độ trễ thay vì chỉ tăng một MSS mỗi RTT.

| Thuật toán | Ý tưởng khái quát | Lưu ý khi so sánh với AIMD cổ điển |
|---|---|---|
| TCP Reno | Tăng tuyến tính trong congestion avoidance; giảm cửa sổ khi phát hiện mất gói | Ví dụ điển hình để học AIMD |
| CUBIC | Tăng cửa sổ theo hàm cubic dựa trên thời gian từ lần tắc nghẽn gần nhất | Không tăng tuyến tính đúng một MSS mỗi RTT như Reno |
| BBR | Ước lượng băng thông và RTT tối thiểu để điều chỉnh tốc độ gửi và lượng dữ liệu đang bay | Dựa trên mô hình đường truyền, không phải AIMD Reno thuần túy |

Không nên giả định mọi hệ điều hành, phiên bản kernel hoặc ứng dụng đều dùng cùng một thuật toán. Trên Linux có thể xem thuật toán mặc định và thuật toán được hỗ trợ bằng các công cụ hệ thống; quyền và cấu hình có thể ảnh hưởng kết quả.

## 12. Quan sát congestion avoidance trong thực tế

### Dùng `ss` trên Linux

```bash
# Xem thông tin TCP chi tiết của các socket
ss -ti

# Xem thuật toán congestion control mặc định
sysctl net.ipv4.tcp_congestion_control

# Xem các thuật toán congestion control được kernel hỗ trợ
sysctl net.ipv4.tcp_available_congestion_control
```

`ss -ti` có thể hiển thị một số thông tin như RTT, retransmission, `cwnd`, `ssthresh` và thuật toán tùy kernel. Đây là ảnh chụp tại thời điểm truy vấn; không phải mọi trường đều xuất hiện trên mọi hệ thống.

### Dùng Wireshark

Wireshark giúp quan sát các dấu hiệu liên quan đến congestion control:

- Sequence number và ACK để xem tiến độ xác nhận.
- Duplicate ACK và retransmission để tìm dấu hiệu mất segment.
- RTT và thời gian giữa các packet để xem độ trễ thay đổi.
- Cờ ECE/CWR và trường ECN trong IP header nếu kết nối sử dụng ECN.
- Window quảng bá để phân biệt flow control với congestion control.

Một số display filter:

```text
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.flags.ece == 1
tcp.flags.cwr == 1
ip.dsfield.ecn != 0
ipv6.tclass.ecn != 0
```

Tên trường lọc có thể khác theo phiên bản Wireshark. Cần đối chiếu packet ở cả hai chiều nếu có thể. Một capture một phía có thể không nhìn thấy ACK hoặc packet bị mất trên đường về.

### Đo thông lượng có kiểm soát với `iperf3`

`iperf3` có thể tạo luồng TCP thử nghiệm để đo thông lượng giữa hai máy. Ví dụ:

```bash
# Máy nhận: khởi động server
iperf3 -s

# Máy gửi: chạy phép thử TCP trong 20 giây
iperf3 -c 192.0.2.20 -t 20
```

Thay địa chỉ ví dụ bằng máy thử nghiệm. Phép thử tạo tải thực lên mạng, nên chỉ chạy trong môi trường và khoảng thời gian được phép. Thông lượng đo được là kết quả tổng hợp của nhiều yếu tố như `cwnd`, `rwnd`, RTT, MSS, tốc độ ứng dụng, CPU và các luồng cạnh tranh; một con số throughput không tự chứng minh AIMD đang hoạt động đúng hay sai.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Congestion avoidance là toàn bộ congestion control | Đây là một giai đoạn trong thuật toán điều khiển tắc nghẽn, thường sau slow start. |
| `cwnd` là cửa sổ nhận do máy chủ quảng bá | `cwnd` do bên gửi duy trì; `rwnd` mới là cửa sổ nhận được quảng bá. |
| `ssthresh` là dung lượng bộ đệm nhận | Đây là ngưỡng chuyển giữa slow start và congestion avoidance trong các thuật toán kiểu Reno. |
| AIMD tăng gấp đôi cửa sổ mỗi RTT | Tăng theo cấp số nhân là đặc trưng của slow start; AIMD congestion avoidance tăng cộng dồn chậm hơn. |
| Mọi thuật toán TCP đều giảm `cwnd` đúng một nửa | Hệ số giảm 0,5 là mô hình Reno cổ điển; thuật toán hiện đại có quy tắc khác. |
| Mọi packet loss đều do congestion | Lỗi liên kết và nhiễu cũng có thể gây mất packet; TCP truyền thống vẫn có thể phản ứng với mất gói. |
| ACK tăng nghĩa là mạng còn dư dung lượng | ACK xác nhận dữ liệu; quyết định `cwnd` còn phụ thuộc thuật toán và tín hiệu tắc nghẽn. |
| ECN là một loại retransmission | ECN là tín hiệu đánh dấu tắc nghẽn, có thể cho phép giảm tải mà không cần loại bỏ packet. |

## 14. Tự kiểm tra

1. **`cwnd` tăng khoảng một MSS mỗi RTT trong TCP Reno congestion avoidance.** Đây là additive increase; mức tăng thực tế phụ thuộc ACK và việc luồng có giữ đường truyền đầy hay không.
2. **`cwnd = 16 MSS`, hệ số giảm minh họa là 0,5.** Sau multiplicative decrease, cửa sổ mục tiêu còn khoảng 8 MSS.
3. **`rwnd` nhỏ hơn `cwnd`.** Bên gửi bị giới hạn bởi khả năng tiếp nhận của máy nhận, dù mạng có thể còn dung lượng.
4. **TCP nhận ba ACK trùng lặp trong mô hình Reno.** Đây có thể là tín hiệu mất segment và kích hoạt fast retransmit/fast recovery.
5. **TCP gặp RTO.** Đây là tín hiệu không có ACK tiến triển trong thời gian chờ; Reno thường giảm `cwnd` mạnh hơn và bắt đầu slow start lại.
6. **ACK có ECE sau khi packet được đánh dấu CE.** Đây là tín hiệu ECN báo tắc nghẽn; bên gửi phản ứng bằng cách giảm tốc độ và có thể đánh dấu CWR.
7. **Wireshark hiển thị nhiều retransmission.** Đây là bằng chứng mất hoặc không quan sát được ACK cho một số segment; cần đối chiếu RTT, capture hai chiều, ECN và trạng thái mạng trước khi kết luận nguyên nhân.

Congestion avoidance dùng tăng cộng dồn để thăm dò dung lượng còn lại và giảm theo tỷ lệ khi mạng báo hiệu tắc nghẽn. AIMD giải thích trực giác của TCP Reno: tăng từ từ khi ACK tiến triển, giảm mạnh khi phát hiện mất gói. Khi phân tích hệ thống thực tế, hãy xem đồng thời `cwnd`, `rwnd`, `ssthresh`, RTT, retransmission và ECN để xác định giới hạn đến từ mạng hay từ khả năng tiếp nhận của máy nhận.
