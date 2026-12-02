# Điều khiển tắc nghẽn, khởi đầu chậm và thay đổi cửa sổ tắc nghẽn

TCP không chỉ chia dữ liệu thành segment và truyền tới máy nhận. Sender còn phải điều chỉnh lượng dữ liệu đang đưa vào mạng để tránh làm các router và đường truyền quá tải. Cơ chế này gọi là **điều khiển tắc nghẽn** (*congestion control*). TCP theo dõi tín hiệu từ mạng như ACK, mất segment và ECN để thay đổi **cửa sổ tắc nghẽn** (*congestion window*, `cwnd`).

Khi bắt đầu một kết nối hoặc sau một giai đoạn không có đủ thông tin về năng lực đường truyền, TCP thường dùng **slow start** để tăng lượng dữ liệu đang truyền nhanh từ mức ban đầu. Khi đạt ngưỡng hoặc nhận thấy dấu hiệu tắc nghẽn, sender chuyển sang cách tăng thận trọng hơn trong **congestion avoidance**. Khi phát hiện mất dữ liệu, TCP giảm tốc độ gửi và thực hiện phục hồi theo thuật toán đang dùng.

Bài học thuộc chương **TCP và UDP** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối TCP ACK, retransmission, flow control, router queue, RTT và băng thông để giải thích cách một kết nối TCP thích nghi với đường truyền. Hiểu `cwnd` và các giai đoạn điều khiển tắc nghẽn giúp phân tích throughput, latency, packet loss và hành vi của nhiều luồng cùng chia sẻ mạng.

Sau bài này, bạn có thể:

- Phân biệt congestion control với flow control.
- Giải thích `cwnd`, `rwnd`, MSS, flight size và cửa sổ gửi hiệu dụng.
- Mô tả ACK clocking và cách ACK làm sender tăng lượng dữ liệu có thể gửi.
- Giải thích slow start, `ssthresh` và congestion avoidance.
- Phân biệt duplicate ACK, fast retransmit, fast recovery và retransmission timeout.
- Mô tả cách TCP giảm `cwnd` khi phát hiện tắc nghẽn.
- So sánh hành vi khái quát của Tahoe, Reno, NewReno, CUBIC và BBR.
- Giải thích ECN và các yếu tố ảnh hưởng tới throughput.
- Đọc ví dụ thay đổi `cwnd` và chẩn đoán vấn đề hiệu năng TCP.

## 1. Vì sao TCP cần điều khiển tắc nghẽn?

Một đường truyền có dung lượng hữu hạn. Nhiều máy có thể đồng thời gửi dữ liệu qua cùng router, switch, liên kết WAN hoặc điểm nghẽn. Nếu tổng tốc độ dữ liệu đến vượt quá tốc độ thiết bị có thể chuyển tiếp trong một khoảng thời gian, hàng đợi trong mạng sẽ tăng.

Khi queue đầy, thiết bị có thể loại bỏ packet. Ngay cả trước khi packet bị loại, queue dài cũng làm tăng độ trễ. Nếu sender tiếp tục tăng tốc độ bất chấp các dấu hiệu này, nhiều packet có thể bị mất, phải truyền lại và tiêu tốn thêm băng thông.

### 1.1. Tắc nghẽn và congestion collapse

**Tắc nghẽn** (*congestion*) xảy ra khi lượng tải đưa vào một phần mạng vượt quá khả năng xử lý hoặc truyền tải của phần đó. Hệ quả thường gặp:

- Queue tại router tăng và RTT tăng.
- Packet bị drop khi queue đầy.
- Sender retransmit các segment bị mất.
- Packet retransmission lại chiếm thêm dung lượng mạng.
- Thông lượng hữu ích có thể giảm dù tổng lượng packet truyền tăng.

Trong tình huống nghiêm trọng, mạng có thể tiến tới **congestion collapse**: phần lớn tài nguyên bị dùng cho packet bị drop hoặc retransmit, trong khi dữ liệu mới hữu ích tới đích giảm mạnh.

### 1.2. Congestion control là cơ chế thích nghi

TCP sender không biết trước chính xác băng thông khả dụng của toàn bộ đường đi. Nó phải ước lượng khả năng mạng từ phản hồi nhận được. ACK cho biết dữ liệu đã tới receiver; mất packet hoặc ECN có thể cho thấy mạng đang gặp tải cao.

Điều khiển tắc nghẽn vì vậy là một vòng phản hồi:

```mermaid
flowchart LR
    A["TCP sender<br/>cwnd quyết định lượng dữ liệu gửi"] --> B["Network path<br/>router queues và links"]
    B --> C["TCP receiver<br/>ACK / ECN feedback"]
    C --> D["Sender cập nhật cwnd"]
    D --> A
    B -. "packet loss / delay" .-> D
```

Mục tiêu là sử dụng tốt dung lượng mạng nhưng vẫn phản ứng khi đường truyền có dấu hiệu quá tải.

## 2. Congestion control khác flow control

TCP có hai cơ chế điều chỉnh lượng dữ liệu đang bay trên mạng:

- **Flow control:** tránh sender gửi nhanh hơn khả năng receiver tiếp nhận và lưu dữ liệu.
- **Congestion control:** tránh sender đưa quá nhiều dữ liệu vào mạng so với khả năng của đường truyền.

Hai cơ chế giải quyết hai nút thắt khác nhau. Receiver có thể còn nhiều buffer trống nhưng router trên đường truyền vẫn đang tắc nghẽn. Ngược lại, mạng có thể rất nhanh nhưng receiver có buffer nhỏ hoặc ứng dụng đọc socket chậm.

### 2.1. Receive window (`rwnd`)

Receiver quảng bá receive window trong TCP header để cho sender biết lượng dữ liệu nó có thể tiếp nhận thêm. `rwnd` phụ thuộc buffer nhận còn trống và cách receiver quản lý dữ liệu đã nhận nhưng ứng dụng chưa đọc.

Nếu receiver quảng bá `rwnd = 0`, sender phải ngừng gửi dữ liệu thông thường và dùng cơ chế persist/zero-window probe theo quy tắc TCP để kiểm tra khi nào receiver mở cửa sổ lại.

### 2.2. Congestion window (`cwnd`)

`cwnd` là giới hạn do sender duy trì để kiểm soát lượng dữ liệu chưa được xác nhận có thể nằm trong mạng. Nó phản ánh ước lượng của sender về mức tải mà đường truyền có thể chịu.

Khác với `rwnd`, `cwnd` không được receiver quảng bá. Sender tự cập nhật nó dựa trên ACK và tín hiệu tắc nghẽn.

### 2.3. Cửa sổ gửi hiệu dụng

Trong mô hình TCP thông thường, lượng dữ liệu chưa được ACK mà sender có thể giữ đang bay bị giới hạn bởi cả hai cửa sổ:

```text
effective send window = min(cwnd, rwnd)
```

Sender còn phải tính lượng dữ liệu đã gửi nhưng chưa được ACK (*FlightSize*). Nếu FlightSize đã bằng cửa sổ hiệu dụng, sender phải chờ ACK hoặc sự kiện làm cửa sổ mở rộng trước khi gửi thêm dữ liệu.

| Trường hợp | `cwnd` | `rwnd` | Giới hạn chi phối |
| --- | ---: | ---: | --- |
| Mạng hạn chế | 32 MSS | 8 MSS | `rwnd` |
| Receiver hạn chế | 8 MSS | 32 MSS | `cwnd` |
| Cả hai đều lớn | 32 MSS | 48 MSS | `cwnd` |
| Cả hai đều nhỏ | 4 MSS | 3 MSS | `rwnd` |

Ví dụ: nếu `cwnd` là 32 MSS nhưng receiver chỉ quảng bá 8 MSS, sender không được phép có 32 MSS dữ liệu chưa ACK chỉ dựa vào `cwnd`; `rwnd` đang giới hạn lượng dữ liệu receiver có thể nhận.

## 3. Các đại lượng cần biết

### 3.1. MSS — Maximum Segment Size

**MSS** là lượng dữ liệu TCP tối đa trong payload của một segment theo giá trị hai đầu thương lượng và giới hạn đường truyền. MSS không tính TCP header và IP header. MSS thường được quảng bá trong SYN; giá trị phù hợp phụ thuộc MTU và các header liên quan.

Trong các ví dụ, ta dùng đơn vị MSS để dễ theo dõi. Khi cần đổi sang byte, giả sử MSS bằng 1.460 byte chỉ để minh họa một kết nối TCP/IPv4 qua Ethernet MTU 1.500 byte không có IP/TCP options bổ sung.

### 3.2. FlightSize

**FlightSize** là lượng dữ liệu đã gửi nhưng chưa được xác nhận. Đây là lượng byte thực tế đang outstanding theo cách tính của TCP, không phải tổng dung lượng buffer ứng dụng.

`cwnd` là giới hạn; FlightSize là lượng dữ liệu đang sử dụng giới hạn đó. Hai giá trị có thể khác nhau nếu sender chưa có đủ dữ liệu ứng dụng, bị giới hạn bởi `rwnd` hoặc không có segment sẵn sàng để gửi.

### 3.3. RTT và bandwidth-delay product

**RTT (Round-Trip Time)** là thời gian một tín hiệu đi từ sender tới receiver và phản hồi quay về sender. Để giữ đường truyền bận, sender cần có đủ dữ liệu đang bay.

**Bandwidth-delay product (BDP)** xấp xỉ lượng dữ liệu có thể nằm trên đường truyền trong một RTT:

$$
BDP = Bandwidth \times RTT
$$

Ví dụ, đường truyền 100 Mbit/s có RTT 40 ms:

$$
BDP = 100\times 10^6 \times 0,04 / 8
     = 500.000\text{ byte}
$$

Để lấp đầy đường truyền trong điều kiện lý tưởng, cửa sổ gửi có thể cần khoảng 500 KB dữ liệu đang bay. Nếu `cwnd` quá nhỏ so với BDP, sender có thể không cung cấp đủ dữ liệu để tận dụng băng thông.

### 3.4. ACK clocking

Khi receiver nhận segment và gửi ACK, ACK quay về sender tạo tín hiệu rằng một phần dữ liệu đã rời khỏi mạng và cửa sổ có thể được sử dụng lại. Sender dùng nhịp ACK (*ACK clocking*) để điều tiết việc phát dữ liệu mới.

ACK clocking không có nghĩa mỗi ACK luôn tương ứng đúng một segment: delayed ACK, ACK aggregation, SACK, retransmission và các cơ chế khác có thể làm nhịp ACK thay đổi. Vì vậy, mô hình “mỗi ACK mở chỗ cho một segment” chỉ là cách giải thích cơ bản.

## 4. `cwnd` thay đổi theo phản hồi mạng

Sender điều chỉnh `cwnd` theo trạng thái của kết nối. Ở mức khái niệm:

- Khi nhận ACK trong điều kiện chưa có dấu hiệu tắc nghẽn, sender có thể tăng `cwnd`.
- Khi phát hiện mất dữ liệu hoặc nhận tín hiệu ECN, sender giảm mức gửi theo thuật toán.
- Khi hết retransmission timeout (RTO), sender xem đây là tín hiệu mạnh cho thấy có thể đã xảy ra tắc nghẽn và thường giảm tốc đáng kể.

`cwnd` thường được tính bằng byte, nhưng tài liệu và biểu đồ thường biểu diễn theo MSS để dễ đọc. Giá trị khởi tạo và thuật toán chính xác phụ thuộc RFC, hệ điều hành, cấu hình và congestion-control algorithm đang dùng.

### 4.1. Slow start threshold (`ssthresh`)

`ssthresh` là ngưỡng dùng trong các thuật toán TCP kiểu Reno cổ điển để phân biệt giai đoạn slow start với congestion avoidance:

- Khi `cwnd` thấp hơn `ssthresh`, sender tăng theo slow start.
- Khi `cwnd` đạt hoặc vượt ngưỡng, sender chuyển sang congestion avoidance.

`ssthresh` không phải dung lượng vật lý của router hay một giá trị cố định cho toàn mạng. Nó là trạng thái của sender và được cập nhật khi có sự kiện tắc nghẽn theo quy tắc của thuật toán.

### 4.2. Các tín hiệu tắc nghẽn

TCP có thể nhận biết tắc nghẽn qua:

- **Duplicate ACK:** receiver tiếp tục ACK cùng số byte kế tiếp mong đợi, thường do segment đến sau bị thiếu.
- **Retransmission timeout:** sender không nhận ACK cần thiết trong khoảng timeout.
- **ECN:** mạng đánh dấu packet để báo tắc nghẽn thay vì chỉ dựa vào drop, nếu hai đầu và đường truyền hỗ trợ ECN.
- **RTT tăng:** có thể phản ánh queueing delay, nhưng RTT tăng đơn lẻ không nhất thiết là tín hiệu loss event trong mọi thuật toán.

Mất packet không phải lúc nào cũng do tắc nghẽn; lỗi liên kết hoặc sự cố khác cũng có thể gây drop. Tuy vậy, nhiều thuật toán TCP truyền thống dùng loss như một tín hiệu tắc nghẽn vì nó là dấu hiệu phổ biến và có thể quan sát ở đầu cuối.

## 5. Slow start — khởi đầu chậm

Khi một kết nối TCP mới bắt đầu, sender chưa biết năng lực khả dụng của đường truyền. Nếu gửi ngay một lượng dữ liệu lớn, nó có thể làm queue tăng hoặc gây drop. Nếu tăng quá chậm, kết nối sẽ mất nhiều RTT để sử dụng hết băng thông.

**Slow start** giải quyết bài toán bằng cách bắt đầu từ `cwnd` ban đầu rồi tăng nhanh theo ACK. Tên gọi “slow start” có thể gây hiểu nhầm: cửa sổ thường tăng theo cấp số nhân gần đúng theo từng RTT, nhanh hơn giai đoạn congestion avoidance.

### 5.1. Quy tắc tăng cơ bản

Trong mô hình đơn giản, mỗi ACK xác nhận một segment mới có thể làm `cwnd` tăng khoảng một MSS khi đang ở slow start. Tổng mức tăng thực tế phụ thuộc số byte mới được ACK và quy tắc cập nhật của TCP stack; delayed ACK có thể xác nhận nhiều segment trong một ACK. Nếu sender nhận ACK cho tất cả segment đã gửi trong một RTT, `cwnd` có thể gần như tăng gấp đôi sau mỗi RTT.

```text
Đầu RTT       Cuối RTT (xấp xỉ)
  1 MSS   ->    2 MSS
  2 MSS   ->    4 MSS
  4 MSS   ->    8 MSS
  8 MSS   ->   16 MSS
 16 MSS   ->   32 MSS
```

Đây là mô hình lý tưởng với ACK đều và không có mất gói. Delayed ACK, ACK compression, giới hạn receiver, pacing, application-limited sending và chi tiết triển khai có thể khiến mức tăng thực tế khác.

### 5.2. Ví dụ tăng theo ACK

Giả sử `cwnd = 4 MSS` và sender truyền bốn segment. Nếu receiver ACK lần lượt các segment mới, trong mô hình cơ bản:

| Sự kiện | `cwnd` xấp xỉ |
| --- | ---: |
| Trước khi gửi | 4 MSS |
| Nhận ACK mới thứ nhất | 5 MSS |
| Nhận ACK mới thứ hai | 6 MSS |
| Nhận ACK mới thứ ba | 7 MSS |
| Nhận ACK mới thứ tư | 8 MSS |

Vì vậy, sau một RTT với bốn ACK riêng lẻ, cửa sổ tăng từ 4 lên khoảng 8 MSS.

### 5.3. Khi nào slow start kết thúc?

Slow start thường kết thúc khi:

- `cwnd` đạt `ssthresh`, sau đó sender chuyển sang congestion avoidance.
- Sender phát hiện mất packet hoặc một sự kiện congestion khác và phải thực hiện giảm cửa sổ/phục hồi.
- Receiver window hoặc lượng dữ liệu ứng dụng giới hạn việc gửi, khiến cửa sổ không thể tiếp tục tăng theo nhịp ACK.

Slow start không nhất thiết chạy tới khi mạng bị mất packet. Nếu sender đạt `ssthresh` trước, nó chuyển sang giai đoạn tăng thận trọng hơn.

### 5.4. Initial window

Initial window (IW) là giá trị `cwnd` khi khởi tạo kết nối hoặc bắt đầu gửi theo quy tắc tương ứng. Giá trị cụ thể đã thay đổi qua các RFC và triển khai; nhiều hệ thống hiện đại có thể dùng initial window lớn hơn các TCP stack cũ.

Không nên học thuộc một giá trị duy nhất như quy luật của mọi TCP. Khi phân tích thực tế, cần biết hệ điều hành, phiên bản, cấu hình và thuật toán congestion control.

## 6. Congestion avoidance — tăng thận trọng

Khi `cwnd` đã đủ lớn hoặc đạt `ssthresh`, tăng gấp đôi mỗi RTT có thể làm tải tăng quá nhanh. **Congestion avoidance** thường tăng `cwnd` theo kiểu tuyến tính gần đúng: khoảng một MSS mỗi RTT trong mô hình AIMD cổ điển.

### 6.1. Additive increase

Với TCP Reno cổ điển, một cách mô tả cập nhật gần đúng trên mỗi ACK mới là:

```text
cwnd = cwnd + MSS * MSS / cwnd
```

Nếu nhận khoảng `cwnd / MSS` ACK trong một RTT, tổng mức tăng xấp xỉ một MSS mỗi RTT.

Ví dụ:

| Đầu RTT | Cuối RTT xấp xỉ |
| ---: | ---: |
| 10 MSS | 11 MSS |
| 11 MSS | 12 MSS |
| 12 MSS | 13 MSS |
| 13 MSS | 14 MSS |

Đây là cách tăng tuyến tính thay vì nhân đôi. Thuật toán hiện đại có thể dùng quy tắc khác; công thức này mô tả AIMD kiểu Reno.

### 6.2. Multiplicative decrease

Khi phát hiện tắc nghẽn, Reno cổ điển giảm cửa sổ theo hệ số nhân. Một quy tắc kinh điển là:

```text
ssthresh = max(FlightSize / 2, 2 * MSS)
```

FlightSize là lượng dữ liệu đang outstanding tại thời điểm phát hiện congestion. Ngưỡng tối thiểu 2 MSS trong mô hình Reno giúp tránh đặt threshold quá nhỏ; chi tiết và biến thể phụ thuộc đặc tả TCP được áp dụng.

```text
Trước loss:   cwnd ≈ 20 MSS
Sau giảm:     ssthresh ≈ 10 MSS
```

Sau khi phục hồi loss, sender thường tiếp tục ở congestion avoidance quanh mức cửa sổ đã giảm, thay vì tiếp tục tăng theo cấp số nhân.

### 6.3. AIMD

**AIMD (Additive Increase, Multiplicative Decrease)** kết hợp:

- Tăng dần khi mạng có vẻ còn khả năng nhận thêm tải.
- Giảm theo tỷ lệ khi phát hiện dấu hiệu tắc nghẽn.

Cách điều chỉnh này tạo một cơ chế phản hồi tương đối ổn định và hỗ trợ chia sẻ công bằng trong một số điều kiện. Tính công bằng thực tế còn phụ thuộc RTT, thuật toán, bottleneck, số luồng và chính sách mạng.

## 7. Mất packet: duplicate ACK và retransmission timeout

TCP cần phân biệt mất packet sớm với tình huống ACK bị trì hoãn hoặc đường truyền có RTT biến động. Hai tín hiệu thường gặp là duplicate ACK và RTO.

### 7.1. Duplicate ACK

Receiver thường ACK số byte kế tiếp đang mong đợi. Nếu nhận segment có số thứ tự lớn hơn trong khi một đoạn trước đó bị thiếu, receiver có thể gửi lại ACK cho cùng số byte mong đợi.

Ví dụ:

```text
Sender gửi:  [1] [2] [3] [4] [5]
Receiver nhận: [1] [2] [4] [5]

Receiver ACK:
  ACK 2
  ACK 2  (duplicate)
  ACK 2  (duplicate)
```

ACK lặp báo cho sender biết receiver đã nhận dữ liệu phía sau nhưng vẫn thiếu đoạn bắt đầu từ byte 2. Duplicate ACK không phải lúc nào cũng chứng minh chắc chắn một segment đã mất; reordering trên mạng cũng có thể tạo ACK lặp.

### 7.2. Fast retransmit

Trong TCP Reno cổ điển, khi sender nhận ba duplicate ACK liên tiếp phù hợp với điều kiện thuật toán, nó suy đoán một segment đã mất và retransmit segment đó mà không cần đợi RTO. Cơ chế này gọi là **fast retransmit**.

Ngưỡng ba duplicate ACK là quy tắc kinh điển của Reno, không phải cách duy nhất mọi thuật toán hiện đại phát hiện loss. SACK, RACK và các thuật toán khác có thể dùng thêm thông tin hoặc thời gian để nhận diện segment mất.

### 7.3. Retransmission timeout (RTO)

Nếu sender không nhận ACK cần thiết trước khi retransmission timer hết hạn, nó thực hiện retransmission timeout. RTO thường là tín hiệu nghiêm trọng hơn duplicate ACK vì sender không nhận được phản hồi tiến triển trong khoảng thời gian dự kiến.

TCP ước lượng RTT và độ biến thiên RTT để tính RTO; RTO không phải một hằng số giống nhau cho mọi kết nối. Khi timeout xảy ra, sender retransmit dữ liệu cần thiết và giảm tốc độ gửi theo thuật toán.

### 7.4. Fast recovery

Fast recovery cho phép sender sau fast retransmit tiếp tục gửi dữ liệu ở tốc độ giảm thay vì quay về khởi đầu từ mức rất thấp trong mọi trường hợp. Cách xử lý phụ thuộc biến thể TCP:

- Tahoe thường đặt `cwnd` về mức initial window sau loss.
- Reno dùng fast recovery để duy trì một lượng dữ liệu đang bay và sau đó đặt `cwnd` về `ssthresh` khi nhận ACK phục hồi.
- NewReno cải thiện xử lý nhiều segment bị mất trong cùng một cửa sổ bằng partial ACK.

Các chi tiết chính xác sẽ được so sánh ở mục tiếp theo. Cần nhớ fast retransmit phát hiện và gửi lại dữ liệu mất; fast recovery điều chỉnh trạng thái cửa sổ trong giai đoạn phục hồi.

## 8. Tahoe, Reno và NewReno

Tahoe, Reno và NewReno là các biến thể TCP congestion control kinh điển, hữu ích để hiểu cách `cwnd` thay đổi khi có loss. Các hệ điều hành hiện đại có thể dùng thuật toán khác; không nên mặc định mọi kết nối TCP ngày nay chạy Reno.

### 8.1. TCP Tahoe

Tahoe kết hợp slow start, congestion avoidance và fast retransmit. Khi phát hiện loss qua duplicate ACK hoặc RTO, Tahoe:

1. Đặt `ssthresh` theo quy tắc giảm, thường là max(FlightSize / 2, 2 MSS) trong mô hình Reno cổ điển.
2. Đặt `cwnd` về mức khởi động lại thấp. Trong mô hình Tahoe kinh điển thường là 1 MSS; quy tắc initial window cụ thể phụ thuộc đặc tả và implementation.
3. Retransmit dữ liệu mất.
4. Chạy slow start trở lại cho tới khi đạt `ssthresh`, rồi chuyển sang congestion avoidance.

Tahoe phản ứng thận trọng, nhưng sau fast retransmit cũng quay lại slow start nên có thể làm throughput giảm đáng kể.

### 8.2. TCP Reno

Reno bổ sung fast recovery cho trường hợp fast retransmit:

1. Khi nhận đủ duplicate ACK theo quy tắc Reno, retransmit segment mất.
2. Đặt `ssthresh` theo quy tắc giảm, thường là max(FlightSize / 2, 2 MSS).
3. Đặt `cwnd` tạm thời bằng `ssthresh + 3 MSS` để phản ánh ba duplicate ACK; mỗi duplicate ACK bổ sung có thể làm `cwnd` tăng thêm một MSS trong fast recovery cổ điển.
4. Khi nhận ACK mới xác nhận dữ liệu được retransmit, kết thúc fast recovery và đặt `cwnd` về `ssthresh`.

Nếu RTO xảy ra, Reno vẫn giảm mạnh và thường quay về slow start. Reno cổ điển xử lý tốt một loss trong cửa sổ nhưng có thể phục hồi kém hiệu quả khi nhiều segment trong cùng cửa sổ bị mất.

### 8.3. NewReno

NewReno cải thiện fast recovery khi có nhiều segment bị mất trong cùng một cửa sổ. Nó dùng **partial ACK** để biết vẫn còn dữ liệu bị mất cần retransmit, tiếp tục phục hồi mà không thoát fast recovery quá sớm sau ACK đầu tiên chỉ xác nhận một phần dữ liệu.

### 8.4. So sánh khái quát

| Đặc điểm | Tahoe | Reno | NewReno |
| --- | --- | --- | --- |
| Slow start | Có | Có | Có |
| Congestion avoidance | Có | Có | Có |
| Fast retransmit | Có | Có | Có |
| Fast recovery | Không theo kiểu Reno | Có | Có, xử lý partial ACK tốt hơn |
| Nhiều loss trong một cửa sổ | Thường phải khởi động lại slow start | Có thể phục hồi chưa tối ưu | Cải thiện bằng partial ACK |

Các mô tả trên là mô hình giáo khoa. Hành vi thực tế còn phụ thuộc SACK, RTO, ECN, implementation và thuật toán congestion control được chọn.

## 9. SACK và các cơ chế phát hiện mất dữ liệu

TCP ACK thông thường xác nhận byte liên tục đã nhận theo thứ tự. Khi có segment đến sau nhưng thiếu đoạn ở giữa, ACK tích lũy chưa thể xác nhận phần dữ liệu ngoài khoảng liên tục đó.

**SACK (Selective Acknowledgment)** cho phép receiver thông báo các block dữ liệu đã nhận ngoài vùng liên tục, giúp sender biết chính xác hơn phần nào đã tới và phần nào còn thiếu.

### 9.1. Vì sao SACK hữu ích?

Ví dụ receiver đã nhận các byte:

```text
Đã nhận liên tục:  0 - 999
Bị thiếu:          1000 - 1999
Đã nhận thêm:      2000 - 2999
Đã nhận thêm:      4000 - 4999
```

ACK tích lũy vẫn có thể chỉ xác nhận tới byte 1000, nhưng SACK có thể báo hai block 2000–2999 và 4000–4999 đã nhận. Sender tránh retransmit dữ liệu đã tới và tập trung vào vùng bị thiếu.

### 9.2. SACK không thay thế congestion control

SACK giúp phát hiện và phục hồi loss hiệu quả hơn, nhưng sender vẫn cần giảm tốc độ khi loss là dấu hiệu tắc nghẽn. SACK cung cấp thông tin về trạng thái nhận dữ liệu; congestion-control algorithm quyết định cách thay đổi `cwnd`.

### 9.3. RACK và phát hiện loss theo thời gian

**RACK (Recent ACKnowledgment)** là một cơ chế phát hiện loss hiện đại dựa trên thời điểm các segment được xác nhận. Nó có thể phát hiện segment bị mất khi các segment gửi sau đã được ACK và đủ khoảng thời gian reordering đã trôi qua, thay vì chỉ dựa vào một số lượng duplicate ACK cố định.

RACK là cơ chế phát hiện mất dữ liệu; nó phối hợp với recovery và congestion control của TCP stack. Không nên đồng nhất RACK với một thuật toán điều khiển `cwnd`.

## 10. ECN — báo tắc nghẽn mà không cần drop packet

**Explicit Congestion Notification (ECN)** cho phép thiết bị mạng đánh dấu packet khi có dấu hiệu queue congestion thay vì phải loại bỏ packet để báo cho sender. Để dùng được ECN, hai đầu TCP và các thiết bị trên đường đi phải hỗ trợ và không loại bỏ hoặc làm sai các trường ECN.

### 10.1. Quy trình khái quát

1. Hai đầu TCP thương lượng hỗ trợ ECN trong quá trình bắt tay.
2. Router hỗ trợ ECN đánh dấu packet bằng trạng thái Congestion Experienced (CE) khi queue đạt điều kiện tắc nghẽn.
3. Receiver phản hồi dấu CE bằng cờ ECE trong TCP ACK.
4. Sender giảm tốc độ/`cwnd` theo thuật toán và gửi tín hiệu CWR để báo đã phản ứng với congestion notification.

ECN có thể giúp báo congestion trước khi packet bị drop, từ đó giảm retransmission. Cờ ECE/CWR và trạng thái ECN được quản lý theo quy tắc TCP; receiver có thể tiếp tục phản ánh ECE cho tới khi sender báo CWR. ECN không loại bỏ nhu cầu điều khiển tắc nghẽn và không bảo đảm mọi mạng đều bật ECN.

### 10.2. ECN và loss-based congestion control

Loss-based algorithm thường dùng packet loss làm tín hiệu chính để giảm `cwnd`. ECN cung cấp thêm tín hiệu tắc nghẽn mà không cần drop. Thuật toán cụ thể quyết định mức giảm và cách tránh phản ứng lặp nhiều lần cho cùng một đợt congestion.

## 11. Thuật toán hiện đại: CUBIC và BBR

TCP congestion control đã phát triển vượt khỏi mô hình Reno cổ điển. Các thuật toán khác nhau dùng mô hình khác nhau để tăng tốc độ và phản ứng với congestion.

### 11.1. CUBIC

**CUBIC** là thuật toán loss-based được thiết kế để hoạt động tốt trên đường truyền tốc độ cao và RTT lớn. Thay vì tăng tuyến tính đơn giản như Reno, CUBIC điều chỉnh cửa sổ theo hàm cubic theo thời gian kể từ congestion event gần nhất.

Ý tưởng:

- Sau loss, giảm cửa sổ theo hệ số của thuật toán.
- Tăng nhanh khi còn xa mức cửa sổ trước loss.
- Tăng chậm hơn khi tiến gần mức trước loss để thăm dò ổn định.
- Tiếp tục tăng vượt mức cũ theo cách có kiểm soát nếu mạng còn khả năng.

CUBIC được dùng rộng rãi trong nhiều hệ thống Linux, nhưng thuật toán mặc định có thể thay đổi theo hệ điều hành, cấu hình và môi trường.

### 11.2. BBR

**BBR (Bottleneck Bandwidth and Round-trip propagation time)** xây dựng mô hình ước lượng băng thông nút thắt và RTT lan truyền tối thiểu để điều chỉnh tốc độ gửi và lượng dữ liệu đang bay.

BBR không chỉ tăng/giảm `cwnd` theo loss như Reno/CUBIC. Nó ước lượng:

- Bottleneck bandwidth (BtlBw): tốc độ truyền hữu ích tại nút thắt.
- Round-trip propagation time (RTprop): RTT nền khi queueing delay thấp.

Từ mô hình này, BBR điều chỉnh pacing rate và lượng dữ liệu in-flight để tận dụng đường truyền mà không cố giữ queue lớn liên tục. Phiên bản BBR khác nhau có cơ chế và đặc tính khác nhau; không nên coi mọi BBR implementation là giống nhau.

### 11.3. So sánh mô hình

| Thuật toán | Tín hiệu/mô hình chính | Cách điều chỉnh khái quát |
| --- | --- | --- |
| Reno | Loss, ACK clocking | AIMD, tăng tuyến tính và giảm theo hệ số |
| CUBIC | Loss và thời gian từ congestion event | Tăng cửa sổ theo hàm cubic |
| BBR | Ước lượng bottleneck bandwidth và propagation RTT | Điều chỉnh pacing rate và in-flight data theo mô hình |

Không có thuật toán tốt nhất cho mọi mạng. Hiệu quả phụ thuộc RTT, loss, queue management, số luồng cạnh tranh, pacing, ECN và mục tiêu latency/throughput.

## 12. Throughput, RTT và fairness

### 12.1. Cửa sổ và throughput

Trong điều kiện sender luôn có dữ liệu, receiver window đủ lớn và không bị giới hạn khác, throughput có thể được ước lượng gần đúng bằng:

$$
Throughput \approx \frac{cwnd}{RTT}
$$

Nếu `cwnd` là byte và RTT là giây, kết quả có đơn vị byte/giây. Ví dụ `cwnd = 500 KB`, RTT = 50 ms:

$$
Throughput \approx 500.000 / 0,05
               = 10.000.000\text{ byte/s}
$$

Tức khoảng 10 MB/s theo đơn vị thập phân, nếu không có giới hạn khác. Đây là ước lượng, không phải cam kết thông lượng ứng dụng; overhead header, ACK, loss, pacing, receiver window và giới hạn CPU đều ảnh hưởng kết quả.

### 12.2. Fairness giữa các luồng

Khi nhiều TCP flow chia sẻ cùng một bottleneck, mỗi flow có thể điều chỉnh `cwnd` dựa trên tín hiệu mà nó quan sát. AIMD kiểu Reno có một số đặc tính fairness trong điều kiện giả định, nhưng thực tế:

- Flow có RTT thấp có thể tăng cửa sổ nhanh hơn theo thời gian.
- Thuật toán khác nhau có thể cạnh tranh không cân bằng.
- Một ứng dụng mở nhiều kết nối có thể chiếm phần lớn tài nguyên hơn ứng dụng mở một kết nối.
- Queue management và pacing ảnh hưởng độ trễ và mức chia sẻ.

Fairness không chỉ là chia đều byte/giây. Có thể cần cân nhắc fairness theo người dùng, ứng dụng, tenant hoặc độ ưu tiên dịch vụ.

### 12.3. Bufferbloat

**Bufferbloat** là hiện tượng buffer mạng quá lớn và giữ packet quá lâu, làm RTT tăng cao dù packet loss chưa xuất hiện. Loss-based sender có thể tiếp tục tăng `cwnd` khi chưa thấy loss, khiến queueing delay kéo dài.

Active Queue Management (AQM) như CoDel hoặc PIE và ECN có thể giúp kiểm soát queue delay bằng cách đánh dấu hoặc drop có chủ đích khi queue bắt đầu quá dài. Congestion control ở sender và queue management trong mạng bổ trợ nhau.

## 13. Ví dụ theo dõi `cwnd` qua nhiều RTT

Giả sử một kết nối dùng mô hình slow start và congestion avoidance kiểu Reno, với các giá trị minh họa:

- Initial `cwnd = 4 MSS`.
- `ssthresh = 16 MSS`.
- Không có receiver-window limit.
- ACK đến đều và mỗi segment mới được ACK riêng.

| RTT | `cwnd` đầu RTT | Giai đoạn | `cwnd` cuối RTT (xấp xỉ) |
| ---: | ---: | --- | ---: |
| 1 | 4 MSS | Slow start | 8 MSS |
| 2 | 8 MSS | Slow start | 16 MSS |
| 3 | 16 MSS | Congestion avoidance | 17 MSS |
| 4 | 17 MSS | Congestion avoidance | 18 MSS |

Giả sử sau RTT 4 sender phát hiện loss và FlightSize lúc đó khoảng 18 MSS. Theo mô hình Reno đơn giản, `ssthresh` mới xấp xỉ 9 MSS. Sender retransmit dữ liệu mất và đi qua fast recovery; sau khi recovery hoàn tất, `cwnd` quay về vùng `ssthresh` theo quy tắc Reno.

```text
cwnd (MSS)
 18 |                         *
 16 |              *
 14 |
 12 |
 10 |                           loss -> giảm
  8 |       *
  4 | *
    +-------------------------------- RTT
      1      2      3      4
```

Biểu đồ chỉ minh họa xu hướng. Trong kết nối thật, ACK có thể đến theo burst, delayed ACK, loss nhiều segment, RTO hoặc ECN có thể làm đường cong khác đáng kể.

### 13.1. Tính cửa sổ theo byte

Nếu MSS minh họa là 1.460 byte:

- 4 MSS = 5.840 byte.
- 8 MSS = 11.680 byte.
- 16 MSS = 23.360 byte.
- 18 MSS = 26.280 byte.

Nếu RTT là 40 ms và `cwnd` là 16 MSS:

$$
cwnd = 16 \times 1.460 = 23.360\text{ byte}
$$

$$
Throughput \approx 23.360 / 0,04
               = 584.000\text{ byte/s}
$$

Ước lượng này chỉ đúng trong các giả định đã nêu và khi không bị giới hạn bởi `rwnd`, ứng dụng, pacing hay băng thông thực tế.

## 14. Đọc dấu hiệu congestion control trong thực tế

Khi một kết nối chậm, không nên mặc định nguyên nhân là `cwnd` nhỏ. Cần xem sender đang bị giới hạn bởi congestion window, receive window, dữ liệu ứng dụng, RTT, loss hay CPU.

### 14.1. Các dấu hiệu thường gặp

| Quan sát | Khả năng cần kiểm tra |
| --- | --- |
| `cwnd` nhỏ, nhiều retransmission | Loss, RTO, congestion event hoặc đường truyền lỗi |
| `rwnd` nhỏ/zero window | Receiver buffer đầy hoặc ứng dụng nhận đọc chậm |
| RTT tăng nhưng chưa có loss | Queueing delay, bufferbloat hoặc đường đi thay đổi |
| Throughput thấp, `cwnd` và `rwnd` đều lớn | Sender application-limited, CPU-limited hoặc bottleneck khác |
| Nhiều duplicate ACK | Segment mất hoặc packet reordering |
| RTO lặp lại | ACK không về đúng hạn, loss nặng hoặc RTT estimation/đường truyền bất ổn |
| ECN marking tăng | Router đang báo congestion dù chưa nhất thiết drop packet |

### 14.2. Công cụ quan sát

Trên Linux, có thể dùng:

```bash
# Xem socket TCP và thông tin timer/window tổng quát
ss -ti

# Xem thống kê TCP toàn hệ thống
nstat -az

# Bắt packet để quan sát ACK, retransmission và ECN
tcpdump -i eth0 -nn 'tcp'
```

Đầu ra và trường có sẵn phụ thuộc kernel, iproute2, quyền và cấu hình. Packet capture có thể bị ảnh hưởng bởi offload; cần xác định điểm capture trước khi kết luận về kích thước segment hoặc checksum.

### 14.3. Quy trình phân tích

1. Xác định sender, receiver, RTT và đường đi.
2. Kiểm tra `cwnd`, `rwnd` và lượng dữ liệu in-flight nếu công cụ cung cấp.
3. Kiểm tra retransmission, duplicate ACK, RTO và SACK.
4. Xem RTT có tăng do queueing delay hay không.
5. Kiểm tra ECN, loss ở interface và thống kê thiết bị mạng.
6. Xác định ứng dụng có liên tục cung cấp dữ liệu hay đang application-limited.
7. So sánh kết quả ở các thời điểm và tải khác nhau.

Một phép đo đơn lẻ không đủ để xác định nguyên nhân. Cần kết hợp TCP statistics, packet capture, metric ứng dụng và metric thiết bị mạng.

## 15. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Congestion control và flow control là một.” | Congestion control bảo vệ mạng; flow control bảo vệ khả năng tiếp nhận của receiver. |
| “`cwnd` do receiver gửi về.” | Receiver quảng bá `rwnd`; sender tự duy trì `cwnd`. |
| “Slow start tăng chậm từng byte.” | Trong mô hình cơ bản, `cwnd` tăng gần gấp đôi mỗi RTT khi ACK đều. |
| “Slow start luôn chạy tới khi packet loss.” | Nó có thể dừng khi đạt `ssthresh` hoặc do điều kiện/giới hạn khác. |
| “Congestion avoidance tiếp tục tăng gấp đôi mỗi RTT.” | Reno cổ điển tăng gần một MSS mỗi RTT theo AIMD. |
| “Ba duplicate ACK chắc chắn nghĩa packet bị mất.” | Có thể là reordering; ba duplicate ACK là quy tắc phát hiện loss kinh điển của Reno. |
| “Fast retransmit và fast recovery là một.” | Fast retransmit gửi lại segment được suy đoán mất; fast recovery điều chỉnh cửa sổ trong giai đoạn phục hồi. |
| “Mọi TCP hiện đại đều dùng Reno.” | CUBIC, BBR và các thuật toán khác có thể được cấu hình hoặc dùng mặc định tùy hệ thống. |
| “ECN loại bỏ hoàn toàn packet loss.” | ECN có thể báo congestion bằng marking nhưng không ngăn mọi nguyên nhân mất packet. |
| “`cwnd / RTT` luôn bằng throughput ứng dụng.” | Đây là ước lượng trong điều kiện giới hạn khác không chi phối; overhead, `rwnd`, pacing và ứng dụng ảnh hưởng kết quả. |
| “SACK tự giảm `cwnd`.” | SACK cung cấp thông tin block đã nhận; congestion-control algorithm quyết định điều chỉnh `cwnd`. |

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Congestion control giải quyết vấn đề gì?

**Trả lời:** Điều chỉnh lượng dữ liệu sender đưa vào mạng để tránh quá tải đường truyền và router queue.

**Câu 2.** Phân biệt `cwnd` và `rwnd`.

**Trả lời:** `cwnd` là giới hạn do sender đặt theo ước lượng congestion; `rwnd` là cửa sổ receiver quảng bá để bảo vệ khả năng tiếp nhận dữ liệu.

**Câu 3.** Nếu `cwnd = 20 MSS` và `rwnd = 8 MSS`, cửa sổ gửi hiệu dụng bị giới hạn bởi giá trị nào?

**Trả lời:** `min(cwnd, rwnd) = 8 MSS`, nên receiver window là giới hạn.

**Câu 4.** Vì sao slow start có thể làm `cwnd` gần gấp đôi sau mỗi RTT?

**Trả lời:** Trong mô hình cơ bản, mỗi ACK cho segment mới làm `cwnd` tăng khoảng một MSS; một RTT có xấp xỉ một ACK cho mỗi segment đang bay.

**Câu 5.** Vai trò của `ssthresh` là gì?

**Trả lời:** Là ngưỡng chuyển từ slow start sang congestion avoidance trong các thuật toán kiểu Reno cổ điển.

**Câu 6.** AIMD có nghĩa gì?

**Trả lời:** Additive Increase, Multiplicative Decrease: tăng dần khi chưa thấy congestion và giảm theo hệ số khi phát hiện congestion.

**Câu 7.** Fast retransmit khác RTO như thế nào?

**Trả lời:** Fast retransmit thường dựa trên duplicate ACK để gửi lại sớm; RTO xảy ra khi timer hết hạn mà ACK cần thiết chưa tới.

**Câu 8.** SACK giúp sender điều gì?

**Trả lời:** Biết các block dữ liệu ngoài vùng ACK liên tục đã được receiver nhận, từ đó chỉ retransmit phần còn thiếu.

**Câu 9.** ECN báo congestion bằng cách nào?

**Trả lời:** Thiết bị mạng đánh dấu packet; receiver phản hồi dấu hiệu đó để sender giảm tốc mà không nhất thiết phải drop packet.

**Câu 10.** Vì sao `cwnd / RTT` chỉ là ước lượng throughput?

**Trả lời:** Vì sender còn bị giới hạn bởi `rwnd`, dữ liệu ứng dụng, pacing, loss, overhead giao thức, CPU và băng thông thực tế.

## Ghi nhớ

TCP congestion control điều chỉnh lượng dữ liệu chưa ACK được phép nằm trên mạng thông qua `cwnd`. Sender đồng thời phải tuân theo `rwnd` do receiver quảng bá; cửa sổ gửi hiệu dụng bị giới hạn bởi giá trị nhỏ hơn giữa hai cửa sổ. ACK tạo nhịp gửi, còn duplicate ACK, RTO và ECN cung cấp tín hiệu về trạng thái mạng.

Slow start tăng `cwnd` nhanh theo ACK, gần gấp đôi mỗi RTT trong mô hình lý tưởng. Khi đạt `ssthresh`, congestion avoidance kiểu Reno tăng tuyến tính gần một MSS mỗi RTT. Khi phát hiện loss, sender retransmit và giảm cửa sổ; Tahoe, Reno và NewReno khác nhau ở fast recovery. SACK giúp xác định vùng dữ liệu đã nhận, ECN báo congestion bằng marking, còn CUBIC và BBR dùng mô hình điều khiển hiện đại khác nhau. Khi phân tích throughput, hãy xét đồng thời `cwnd`, `rwnd`, RTT, BDP, loss, queueing delay và mức dữ liệu ứng dụng cung cấp.
