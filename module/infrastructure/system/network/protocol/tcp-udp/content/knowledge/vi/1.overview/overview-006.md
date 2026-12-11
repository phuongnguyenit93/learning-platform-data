# Băng thông, thông lượng, độ trễ, RTT và jitter

Khi đánh giá một kết nối mạng, câu hỏi “mạng nhanh hay chậm?” thường chưa đủ cụ thể. Một đường truyền có thể có băng thông lớn nhưng phản hồi chậm; có thể truyền tệp rất tốt nhưng cuộc gọi thoại bị giật; hoặc có RTT thấp khi rảnh nhưng tăng mạnh khi nhiều thiết bị cùng tải dữ liệu. Muốn chẩn đoán đúng, cần phân biệt năm khái niệm: **băng thông (bandwidth), thông lượng (throughput), độ trễ (latency), thời gian khứ hồi (RTT) và độ biến thiên độ trễ (jitter)**.

Trong module TCP/UDP, các chỉ số này giúp giải thích vì sao TCP có thể đạt tốc độ thấp trên đường truyền có RTT cao, vì sao UDP phù hợp với một số ứng dụng thời gian thực, và vì sao chỉ nhìn tốc độ gói tin hoặc kết quả `ping` là chưa đủ để kết luận chất lượng mạng.

Sau bài học, bạn có thể:

- Phân biệt dung lượng tối đa của đường truyền với lượng dữ liệu thực sự được chuyển đi.
- Giải thích các thành phần tạo nên độ trễ và cách RTT được đo.
- Nhận biết jitter ảnh hưởng thế nào đến thoại, video và trò chơi trực tuyến.
- Liên hệ RTT, mất gói, cửa sổ TCP và kiểm soát tắc nghẽn với thông lượng.
- Chọn công cụ và cách đo phù hợp để khoanh vùng vấn đề.

## 1. Năm khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Câu hỏi nó trả lời |
|---|---|---|
| Băng thông | Khả năng truyền tối đa hoặc tốc độ danh định của một liên kết trong điều kiện xác định | Đường truyền có thể mang bao nhiêu bit mỗi giây? |
| Thông lượng | Lượng dữ liệu thực tế đi qua một điểm trong một khoảng thời gian | Hiện tại đang truyền được bao nhiêu dữ liệu mỗi giây? |
| Độ trễ | Thời gian dữ liệu đi từ điểm gửi đến điểm nhận | Một gói tin mất bao lâu để đến đích? |
| RTT | Thời gian từ lúc gửi một gói hoặc yêu cầu đến lúc nhận phản hồi tương ứng | Một vòng gửi và nhận mất bao lâu? |
| Jitter | Mức thay đổi độ trễ giữa các gói hoặc giữa các lần đo | Thời gian đến của các gói có ổn định không? |

Các chỉ số có liên quan nhưng không thể thay thế cho nhau. Băng thông và thông lượng thường được biểu diễn bằng bit/giây; độ trễ, RTT và jitter thường được biểu diễn bằng mili giây (ms).

### 1.1. Băng thông (bandwidth)

Băng thông mô tả khả năng truyền dữ liệu của một liên kết. Trong thực tế, người ta thường dùng từ này để nói về tốc độ danh định của cổng mạng hoặc gói dịch vụ, chẳng hạn 100 Mb/s, 1 Gb/s hay 10 Gb/s. Đây là giới hạn hoặc năng lực của một đoạn đường truyền, không phải cam kết rằng một ứng dụng luôn nhận được đúng tốc độ đó.

Hãy hình dung một đường ống nước. Đường kính ống quyết định lượng nước tối đa có thể chảy qua trong một khoảng thời gian. Băng thông tương tự khả năng của đường truyền: một liên kết 1 Gb/s có năng lực danh định cao hơn liên kết 100 Mb/s.

Đơn vị cần được đọc chính xác:

- `b` là bit; `B` là byte. Một byte có 8 bit.
- `Mb/s` là megabit mỗi giây; `MB/s` là megabyte mỗi giây.
- Theo cách quy đổi thập phân thường dùng cho tốc độ mạng, 1 Mb/s = 1.000.000 bit/s và 1 GB = 1.000.000.000 byte.
- Tốc độ 80 Mb/s tương đương tối đa khoảng 10 MB/s trước khi tính overhead và các yếu tố làm giảm tốc độ ứng dụng.

Vì vậy, khi một công cụ báo 80 Mb/s còn hộp thoại tải tệp báo khoảng 10 MB/s, hai con số có thể đang mô tả cùng một tốc độ theo hai đơn vị khác nhau.

Băng thông đầu cuối còn bị giới hạn bởi mắt xích hẹp nhất trên tuyến. Ví dụ, máy tính có cổng 1 Gb/s nhưng kết nối Wi-Fi, switch, router hoặc đường Internet ở một đoạn chỉ đạt 100 Mb/s thì tốc độ toàn tuyến không thể duy trì 1 Gb/s.

### 1.2. Thông lượng (throughput) và goodput

**Thông lượng** là lượng dữ liệu thực tế được truyền qua một điểm trong một đơn vị thời gian. Nếu một liên kết có băng thông danh định 1 Gb/s nhưng trong một lần đo chỉ chuyển được 620 Mb/s, thông lượng quan sát được là khoảng 620 Mb/s.

Thông lượng thường thấp hơn băng thông do nhiều nguyên nhân:

- Nhiều luồng hoặc thiết bị cùng chia sẻ liên kết.
- Gói tin chứa header của Ethernet, IP, TCP/UDP và các lớp khác; không phải toàn bộ bit trên đường truyền đều là dữ liệu ứng dụng.
- TCP phải xử lý ACK, retransmission khi mất gói và các giới hạn của cửa sổ gửi/nhận.
- Tắc nghẽn, nhiễu Wi-Fi, lỗi vật lý, giới hạn CPU, bộ nhớ hoặc tốc độ đọc/ghi đĩa làm giảm tốc độ.
- Máy chủ hoặc dịch vụ ở đầu bên kia có thể tự giới hạn tốc độ.

**Goodput** là tốc độ dữ liệu hữu ích của ứng dụng, thường không tính header, dữ liệu điều khiển và phần dữ liệu phải truyền lại. Chẳng hạn, bộ đếm giao diện mạng có thể ghi nhận 100 Mb/s, nhưng ứng dụng chỉ nhận được 92 Mb/s nội dung hữu ích. Khi so sánh các công cụ, cần xem chúng đang đo thông lượng ở lớp nào.

Không nên kết luận một đường truyền “không đạt băng thông” chỉ từ một lần tải tệp. Hãy xác định điểm đo, giao thức, máy chủ đích, thời gian đo và các thiết bị đang chia sẻ đường truyền.

### 1.3. Độ trễ (latency)

Độ trễ là khoảng thời gian dữ liệu cần để đi từ nguồn đến đích. Độ trễ một chiều phụ thuộc vào tuyến đường, khoảng cách vật lý, tốc độ xử lý của thiết bị và tình trạng hàng đợi trên mạng.

Có thể phân rã độ trễ qua một chặng mạng thành bốn thành phần chính:

1. **Độ trễ xử lý (processing delay):** thời gian router, switch hoặc máy chủ kiểm tra header, tra bảng định tuyến và quyết định xử lý gói.
2. **Độ trễ xếp hàng (queuing delay):** thời gian gói phải chờ trong hàng đợi khi cổng ra bận. Thành phần này thường tăng mạnh khi liên kết bị tải cao.
3. **Độ trễ truyền (transmission delay):** thời gian đẩy toàn bộ bit của gói lên liên kết.
4. **Độ trễ lan truyền (propagation delay):** thời gian tín hiệu di chuyển qua môi trường truyền dẫn.

Hai công thức đơn giản giúp phân biệt độ trễ truyền và độ trễ lan truyền:

\[
d_{transmission} = \frac{L}{R}
\]

Trong đó `L` là kích thước gói tính bằng bit và `R` là tốc độ liên kết tính bằng bit/giây.

\[
d_{propagation} = \frac{D}{S}
\]

Trong đó `D` là chiều dài đường truyền và `S` là tốc độ lan truyền tín hiệu trong môi trường đó.

Ví dụ, đẩy một gói 1.500 byte lên liên kết 10 Mb/s cần khoảng 1,2 ms (chưa tính các overhead khác). Nếu cùng gói đó đi qua liên kết 1 Gb/s, thời gian truyền chỉ khoảng 0,012 ms. Tuy nhiên, tăng tốc độ liên kết không làm khoảng cách địa lý biến mất: tín hiệu vẫn cần thời gian để đi từ Việt Nam đến một máy chủ ở châu Âu.

Độ trễ đầu cuối là tổng các thành phần trên qua các chặng, cộng với thời gian xử lý ở các hệ thống trung gian và máy đích. Tuyến mạng dài, thiết bị quá tải hoặc hàng đợi lớn đều có thể làm tăng độ trễ.

### 1.4. RTT (Round-Trip Time)

RTT là thời gian từ lúc bên gửi phát một gói/yêu cầu đến lúc nhận được phản hồi tương ứng. Với một phép đo `ping`, RTT thường được tính từ lúc gửi Echo Request đến lúc nhận Echo Reply. RTT bao gồm chiều đi, thời gian xử lý ở đầu kia và chiều về.

Nếu độ trễ một chiều là 20 ms ở cả hai hướng và thời gian xử lý phản hồi rất nhỏ, RTT xấp xỉ 40 ms. Nhưng đường đi và đường về có thể khác nhau, vì vậy không nên luôn chia RTT cho hai rồi coi đó là độ trễ một chiều chính xác.

RTT rất quan trọng với TCP. TCP cần ACK để xác nhận dữ liệu đã đến; RTT ảnh hưởng đến thời gian một vòng gửi dữ liệu và nhận xác nhận. Khi RTT tăng, một kết nối có cửa sổ dữ liệu nhỏ có thể không giữ đủ dữ liệu đang bay trên đường truyền để tận dụng hết băng thông.

RTT cũng có thể thay đổi theo tải. Nếu `ping` khi mạng rảnh là 18 ms nhưng tăng lên 180 ms khi tải tệp lớn, hàng đợi ở router hoặc modem có thể đang tích tụ quá nhiều dữ liệu. Hiện tượng này thường được gọi là *bufferbloat*.

### 1.5. Jitter

Jitter mô tả sự thay đổi độ trễ giữa các gói tin hoặc giữa các lần đo. Ví dụ, các gói UDP được gửi đều đặn mỗi 20 ms nhưng đến nơi lần lượt sau 25 ms, 26 ms, 48 ms và 27 ms. Thời gian đến không ổn định; gói thứ ba bị trễ nhiều hơn các gói còn lại.

Trong cách đo đơn giản, có thể quan sát độ biến thiên giữa độ trễ của hai gói liên tiếp:

\[
J_i = |D_i - D_{i-1}|
\]

Trong đó `D_i` là độ trễ của gói thứ `i`. Các công cụ và giao thức khác nhau có thể dùng cách tổng hợp jitter khác nhau, chẳng hạn trung bình trượt hoặc thống kê độ biến thiên trong một cửa sổ đo. Vì vậy, khi đọc báo cáo cần xem định nghĩa cụ thể của công cụ.

Jitter cao đặc biệt gây khó chịu cho ứng dụng âm thanh, video và trò chơi thời gian thực. Những ứng dụng này thường nhận dữ liệu theo luồng thời gian. Chúng dùng **jitter buffer** để giữ lại một lượng dữ liệu nhỏ, sắp xếp và phát đều đặn. Buffer lớn hơn có thể làm âm thanh ổn định hơn nhưng cũng tăng độ trễ đầu cuối. Nếu gói đến quá muộn hoặc vượt quá khả năng buffer, ứng dụng có thể phải bỏ gói, phát âm thanh bị khuyết hoặc làm hình ảnh giật.

Jitter thấp không đồng nghĩa độ trễ thấp. Một đường truyền luôn mất 120 ms để chuyển gói có thể có jitter thấp nếu độ trễ ổn định; một đường truyền trung bình 25 ms nhưng lúc 20 ms, lúc 90 ms có thể gây trải nghiệm kém hơn cho thoại tương tác.

## 2. Các chỉ số ảnh hưởng lẫn nhau như thế nào?

### 2.1. Băng thông cao không bảo đảm RTT thấp

Băng thông mô tả khả năng mang dữ liệu, còn RTT mô tả thời gian của một vòng gửi/nhận. Hai đại lượng này độc lập ở mức khái niệm.

Ví dụ:

- Một máy chủ ở cùng thành phố qua liên kết 100 Mb/s có thể phản hồi trong 5 ms.
- Một máy chủ ở châu lục khác qua liên kết 10 Gb/s vẫn có thể có RTT 180 ms do khoảng cách và tuyến truyền.

Liên kết thứ hai có băng thông cao hơn nhiều nhưng không nhất thiết phù hợp hơn cho thao tác cần phản hồi tức thời. Ngược lại, tải một tệp lớn có thể hưởng lợi từ băng thông cao dù RTT tương đối lớn.

### 2.2. RTT, cửa sổ TCP và băng thông độ trễ (BDP)

TCP có thể gửi nhiều dữ liệu trước khi nhận ACK, nhưng lượng dữ liệu đang được phép lưu hành bị giới hạn bởi cửa sổ nhận (receive window) và cửa sổ tắc nghẽn (congestion window). Một cách ước lượng giới hạn dữ liệu đang bay trên đường truyền là:

\[
BDP = Bandwidth \times RTT
\]

BDP (*Bandwidth-Delay Product*) cho biết lượng dữ liệu cần có trên đường truyền để lấp đầy một liên kết ở tốc độ xác định trong một RTT. Dùng đơn vị nhất quán: bit/s nhân giây sẽ ra bit.

Ví dụ, liên kết 100 Mb/s với RTT 40 ms có:

\[
100.000.000 \times 0,04 = 4.000.000\ bits
\]

Tức khoảng 500.000 byte, hay xấp xỉ 500 kB theo đơn vị thập phân. Nếu cửa sổ TCP hữu hiệu chỉ cho phép 64 kB dữ liệu đang bay, kết nối có thể không tận dụng hết liên kết 100 Mb/s dù không có tắc nghẽn nào khác. TCP Window Scaling cho phép sử dụng cửa sổ lớn hơn khi cần.

Đây là lý do một kết nối TCP qua mạng đường dài có thể đạt tốc độ thấp dù bài kiểm tra băng thông của đường truyền cho kết quả cao. Cần xem xét RTT, cửa sổ, mất gói và thuật toán congestion control cùng lúc.

### 2.3. Mất gói và kiểm soát tắc nghẽn TCP

TCP cung cấp luồng byte tin cậy, có thứ tự. Khi phát hiện mất dữ liệu, TCP có thể truyền lại. Việc phát hiện mất gói và truyền lại giúp ứng dụng nhận dữ liệu đầy đủ, nhưng làm tăng thời gian hoàn thành và tiêu tốn thêm băng thông.

TCP cũng điều chỉnh tốc độ gửi thông qua kiểm soát tắc nghẽn. Khi mạng có dấu hiệu tắc nghẽn, cửa sổ tắc nghẽn có thể bị giảm để tránh làm hàng đợi và mất gói nghiêm trọng hơn. Do đó, mất gói dù ở tỷ lệ nhỏ cũng có thể làm thông lượng TCP giảm đáng kể, đặc biệt trên đường truyền có RTT cao.

Flow control và congestion control giải quyết hai vấn đề khác nhau:

- **Flow control** bảo vệ bên nhận khỏi bị gửi nhanh hơn khả năng tiếp nhận và xử lý.
- **Congestion control** điều chỉnh lượng dữ liệu đưa vào mạng để hạn chế tắc nghẽn trên đường đi.

Khi đo TCP, thông lượng thấp có thể do cửa sổ nhận, cửa sổ tắc nghẽn, RTT, mất gói hoặc giới hạn ở máy chủ; không thể quy tất cả cho băng thông đường truyền.

### 2.4. UDP và yêu cầu thời gian thực

UDP gửi từng datagram độc lập và không tự cung cấp cơ chế xác nhận, truyền lại, sắp xếp thứ tự hay kiểm soát tắc nghẽn như TCP. Vì vậy, ứng dụng UDP có thể tránh được một số độ trễ do chờ retransmission và chờ dữ liệu trước đó, nhưng phải tự quyết định cách xử lý mất gói, thứ tự và tốc độ gửi khi cần.

Thoại và trò chơi trực tuyến thường ưu tiên dữ liệu mới đến đúng lúc hơn là chờ một gói cũ bị mất được truyền lại. Một gói âm thanh đã quá thời điểm phát có thể không còn giá trị. Tuy nhiên, UDP không tự làm mạng nhanh hơn và cũng không bảo đảm jitter thấp. Nếu gửi vượt khả năng liên kết, UDP có thể gây mất gói và làm chất lượng ứng dụng xấu đi.

Một số ứng dụng dùng UDP kết hợp với cơ chế riêng để điều khiển tốc độ, đánh số gói, ước lượng jitter, sửa lỗi hoặc truyền lại có chọn lọc. Khi đánh giá ứng dụng, cần xét giao thức ở tầng ứng dụng bên trên UDP, không chỉ nhìn tên giao thức vận chuyển.

## 3. Ví dụ chọn chỉ số theo loại ứng dụng

| Tình huống | Chỉ số cần quan tâm | Vì sao |
|---|---|---|
| Tải tệp lớn hoặc sao lưu | Thông lượng/goodput, băng thông, RTT, mất gói | Cần chuyển nhiều dữ liệu hữu ích; TCP và RTT có thể giới hạn tốc độ. |
| Gọi thoại hoặc họp video | Độ trễ một chiều, jitter, mất gói | Âm thanh đến muộn hoặc không đều gây ngắt quãng; buffer chỉ hấp thụ được một mức jitter nhất định. |
| Trò chơi trực tuyến | RTT, jitter, mất gói | Phản hồi trễ và biến động làm thao tác thiếu nhất quán. |
| API hoặc website | RTT, thời gian xử lý máy chủ, thông lượng khi tải | Mỗi lượt trao đổi có thể chịu chi phí RTT; máy chủ chậm cũng làm tăng thời gian phản hồi. |
| Truyền video theo yêu cầu | Thông lượng ổn định, mất gói, độ trễ khởi phát | Bộ đệm có thể hấp thụ biến động ngắn, nhưng thông lượng lâu dài phải đủ cho bitrate video. |

Ví dụ, một đường truyền có thông lượng tải xuống 300 Mb/s, RTT 35 ms và jitter thấp có thể rất tốt cho xem video và tải tệp. Nhưng nếu khi tải nặng RTT tăng lên 250 ms, các cuộc gọi tương tác đồng thời có thể bị trễ dù tốc độ tải xuống vẫn cao. Đây là dấu hiệu cần kiểm tra hàng đợi và quản lý tải trên router.

## 4. Đo và quan sát trong thực tế

Không có một công cụ đơn lẻ đo được tất cả năm chỉ số. Hãy chọn phép đo phù hợp với câu hỏi cần trả lời và đo trên cùng tuyến mạng, cùng thời điểm khi so sánh.

### 4.1. `ping`: RTT, biến động và mất gói

Trên Linux hoặc macOS:

```bash
ping -c 20 example.com
```

Trên Windows:

```powershell
ping -n 20 example.com
```

Kết quả thường cho biết RTT từng lần gửi, số gói gửi/nhận, tỷ lệ mất gói và thống kê min/avg/max. Chênh lệch lớn giữa min và max có thể gợi ý jitter hoặc hàng đợi biến động, nhưng cần xem chuỗi mẫu và phép tính cụ thể thay vì coi chênh lệch max-min là định nghĩa jitter chuẩn.

`ping` dùng ICMP Echo. Một số máy chủ hoặc thiết bị mạng giới hạn, ưu tiên thấp hoặc chặn ICMP. Vì vậy, ping thất bại không luôn chứng minh dịch vụ TCP/UDP đích không truy cập được; ping thành công cũng không bảo đảm ứng dụng hoạt động tốt.

### 4.2. `traceroute` hoặc `tracert`: xem các chặng

Linux/macOS:

```bash
traceroute example.com
```

Windows:

```powershell
tracert example.com
```

Công cụ hiển thị các hop trên đường đi và thời gian phản hồi của các probe. Nó giúp nhận biết đoạn nào có độ trễ tăng rõ rệt hoặc tuyến đi thay đổi. Một hop không trả lời có thể chỉ đang lọc hoặc giới hạn probe; nếu các hop sau vẫn phản hồi bình thường thì không thể kết luận hop đó làm rơi lưu lượng ứng dụng.

`mtr` kết hợp ý tưởng của traceroute với việc gửi probe lặp lại, hữu ích để quan sát độ trễ và mất gói theo thời gian:

```bash
mtr -rw example.com
```

Khi đọc kết quả, hãy chú ý mất gói còn tiếp diễn ở các hop sau và ở đích. Tỷ lệ mất gói chỉ xuất hiện tại một hop trung gian nhưng không xuất hiện ở các hop tiếp theo thường có thể là do thiết bị giới hạn phản hồi cho probe.

### 4.3. `iperf3`: thông lượng TCP và tải UDP

`iperf3` đo hiệu năng giữa hai đầu cuối do bạn kiểm soát. Trên máy chủ:

```bash
iperf3 -s
```

Trên máy khách để đo TCP trong 30 giây:

```bash
iperf3 -c 192.0.2.10 -t 30
```

Để đo theo chiều ngược lại:

```bash
iperf3 -c 192.0.2.10 -R -t 30
```

Để thử UDP với tốc độ gửi mục tiêu 20 Mb/s:

```bash
iperf3 -c 192.0.2.10 -u -b 20M -t 30
```

Ở chế độ UDP, hãy đọc tốc độ gửi, tốc độ nhận, jitter và số datagram bị mất trong báo cáo. Tham số `-b` đặt tốc độ gửi mục tiêu; nó không chứng minh đường truyền có thể nhận ổn định ở tốc độ đó. Có thể tăng tải từng bước trong môi trường kiểm thử được phép để tìm ngưỡng bắt đầu mất gói.

Để kết quả có ý nghĩa, hai đầu cuối cần đủ năng lực CPU, có tuyến kết nối đại diện cho ứng dụng thật và không bị giới hạn bởi firewall hoặc cấu hình máy chủ. Không chạy phép thử tải lớn trên mạng sản xuất nếu chưa được phép, vì chính phép thử có thể gây tắc nghẽn cho người khác.

### 4.4. `ss`, `tcpdump` và Wireshark

Trên Linux, `ss` có thể hiển thị thông tin socket TCP và một số chỉ số của kết nối:

```bash
ss -ti
```

Tùy phiên bản và quyền truy cập, đầu ra có thể gồm RTT ước lượng, retransmission, trạng thái TCP và thông tin cửa sổ. Đây là dữ liệu hữu ích để kiểm tra một kết nối cụ thể thay vì chỉ đo ICMP.

`tcpdump` có thể thu gói để phân tích:

```bash
sudo tcpdump -i eth0 -nn host 192.0.2.10
```

Có thể lưu capture rồi mở bằng Wireshark để xem thời điểm gói đến, TCP handshake, ACK, retransmission, khoảng cách giữa các datagram UDP và các dấu hiệu bất thường. Khi so sánh thời gian ở hai đầu, cần chú ý đồng bộ đồng hồ; timestamp trên một máy chỉ cho biết thời điểm quan sát tại máy đó.

Capture có thể chứa địa chỉ IP, tên máy chủ, metadata và dữ liệu ứng dụng không mã hóa. Chỉ thu thập trên hệ thống bạn có quyền kiểm tra và bảo vệ tệp capture như dữ liệu vận hành nhạy cảm.

## 5. Quy trình chẩn đoán khi mạng chậm hoặc không ổn định

Một quy trình thực tế giúp tránh suy luận từ một con số đơn lẻ:

1. **Xác định triệu chứng và điểm đo.** Ứng dụng nào bị ảnh hưởng? Chỉ một máy hay nhiều máy? Kết nối nội bộ hay Internet? Chậm liên tục hay chỉ khi tải cao?
2. **Đo đường cơ sở khi mạng rảnh.** Ghi lại RTT, mất gói và thông lượng đến một máy chủ kiểm thử phù hợp.
3. **Đo khi có tải.** Lặp lại ping trong lúc chạy phép thử TCP hoặc tải tệp. Nếu RTT tăng mạnh khi tải, kiểm tra hàng đợi trên router/modem và hiện tượng bufferbloat.
4. **So sánh hai chiều.** Dùng phép thử chiều thuận và chiều ngược để phát hiện giới hạn không đối xứng, chẳng hạn upload yếu hơn download.
5. **Kiểm tra tuyến và từng chặng.** Dùng traceroute hoặc mtr để tìm thay đổi tuyến và vùng có dấu hiệu bất thường; không kết luận từ một hop đơn lẻ không phản hồi.
6. **Xem số liệu giao thức.** Với TCP, kiểm tra retransmission, RTT và cửa sổ; với UDP, kiểm tra jitter, tốc độ gửi/nhận và mất datagram.
7. **Đối chiếu máy đầu cuối.** Kiểm tra CPU, Wi-Fi, driver, cáp, cổng mạng, tải máy chủ và giới hạn của ứng dụng.

Bảng sau gợi ý hướng kiểm tra ban đầu:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Băng thông danh định cao nhưng throughput thấp | Liên kết nghẽn, nhiều người dùng chia sẻ, giới hạn máy chủ/CPU/đĩa, overhead hoặc cấu hình TCP. |
| RTT cao ngay cả khi mạng rảnh | Khoảng cách địa lý, tuyến định tuyến dài, xử lý trung gian hoặc đường truyền vệ tinh/di động. |
| RTT chỉ tăng mạnh khi tải | Hàng đợi quá dài, bufferbloat, router/modem quá tải hoặc chính sách QoS chưa phù hợp. |
| TCP có nhiều retransmission và throughput giảm | Mất gói, lỗi liên kết, nhiễu Wi-Fi, tắc nghẽn hoặc đường truyền không ổn định. |
| RTT trung bình chấp nhận được nhưng jitter cao | Hàng đợi biến động, Wi-Fi nhiễu, tải cạnh tranh hoặc tuyến thay đổi. |
| Ping tốt nhưng ứng dụng vẫn chậm | Máy chủ xử lý chậm, DNS/TLS, nhiều lượt trao đổi, giới hạn ứng dụng hoặc ICMP không đại diện cho luồng thực. |
| UDP mất gói khi tăng tốc độ gửi | Tốc độ gửi vượt năng lực đường truyền/thiết bị nhận, hàng đợi đầy hoặc có mất gói trên tuyến. |

Các dòng trong bảng là giả thuyết để kiểm tra, không phải kết luận tự động. Hãy xác nhận bằng phép đo trên luồng ứng dụng hoặc bằng capture khi cần.

## 6. Những nhầm lẫn thường gặp

- **“Gói Internet 1 Gb/s nghĩa là mọi ứng dụng luôn đạt 1 Gb/s.”** Băng thông danh định không bảo đảm thông lượng đầu cuối; các đoạn mạng, thiết bị và máy chủ đều có thể giới hạn.
- **“Ping thấp nghĩa là tải tệp sẽ nhanh.”** RTT thấp giúp các lượt trao đổi phản hồi nhanh, nhưng thông lượng còn phụ thuộc băng thông, cửa sổ TCP, mất gói và năng lực hai đầu.
- **“RTT chính là độ trễ một chiều.”** RTT gồm chiều đi và chiều về cùng thời gian xử lý phản hồi; hai chiều có thể không đối xứng.
- **“Jitter chỉ là ping cao.”** Jitter là độ biến thiên. Độ trễ cao nhưng ổn định vẫn có thể có jitter thấp.
- **“UDP nhanh và không mất gói.”** UDP giảm các cơ chế tin cậy tích hợp ở tầng vận chuyển, nhưng datagram vẫn có thể bị trễ, đảo thứ tự hoặc mất trên mạng.
- **“Một hop traceroute mất gói là nguyên nhân gây mất gói.”** Thiết bị trung gian có thể giới hạn phản hồi probe trong khi vẫn chuyển tiếp lưu lượng bình thường.
- **“Speed test là tốc độ của mọi kết nối.”** Kết quả phụ thuộc máy chủ đo, số luồng, giao thức, thời điểm và tuyến mạng đến máy chủ đó.

## 7. Tự kiểm tra

**Tình huống 1:** Một liên kết có băng thông danh định 200 Mb/s. Khi tải tệp, ứng dụng chỉ nhận 12 MB/s. Con số này có nhất thiết cho thấy đường truyền bị lỗi không?

**Gợi ý:** 12 MB/s tương đương khoảng 96 Mb/s trước khi xét cách công cụ tính dữ liệu. Hãy kiểm tra đơn vị, overhead, số luồng, máy chủ nguồn, thiết bị chia sẻ và các giới hạn đầu cuối trước khi kết luận.

**Tình huống 2:** `ping` khi rảnh cho RTT trung bình 22 ms. Trong lúc tải lên, RTT tăng lên 220 ms và cuộc gọi thoại bị giật. Nên kiểm tra điều gì?

**Gợi ý:** Độ trễ tăng theo tải gợi ý hàng đợi bị tích tụ. Hãy đo đồng thời RTT và thông lượng khi tải, kiểm tra upload có bão hòa hay không, rồi xem cấu hình quản lý hàng đợi/QoS trên router.

**Tình huống 3:** Một luồng UDP gửi đều đặn nhưng báo jitter cao và mất datagram. Tăng tốc độ gửi có phải cách khắc phục không?

**Gợi ý:** Không nên tăng tốc độ khi chưa tìm nguyên nhân. Hãy giảm tốc độ gửi để kiểm tra ngưỡng ổn định, xác định mất gói xảy ra ở đâu và xem ứng dụng có cơ chế thích ứng bitrate, buffer hoặc sửa lỗi phù hợp không.

## Kết luận

Băng thông cho biết năng lực truyền, thông lượng cho biết kết quả thực tế, độ trễ cho biết thời gian đi một chiều, RTT đo một vòng gửi/nhận và jitter cho biết độ ổn định của thời gian đến. Khi phân tích TCP, cần đặt RTT và mất gói cạnh cửa sổ nhận, cửa sổ tắc nghẽn và retransmission. Với UDP, cần quan sát tốc độ gửi/nhận, jitter và mất datagram. Kết hợp các phép đo `ping`, `traceroute`/`mtr`, `iperf3`, `ss` và phân tích gói tin sẽ giúp xác định vấn đề nằm ở đường truyền, hàng đợi, giao thức hay máy đầu cuối.
