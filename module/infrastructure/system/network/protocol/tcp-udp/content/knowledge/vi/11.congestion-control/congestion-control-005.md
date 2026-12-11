# Phản ứng với timeout so với phát hiện mất gói nhanh

TCP cần phát hiện dữ liệu bị mất để truyền lại và điều chỉnh tốc độ gửi nhằm tránh làm mạng tắc nghẽn hơn. Có hai cách phát hiện mất gói cơ bản: **Retransmission Timeout (RTO)** khi không nhận được ACK trong thời gian dự kiến, và **Fast Retransmit** khi sender nhận một chuỗi Duplicate ACK cho thấy receiver tiếp tục nhận dữ liệu phía sau một khoảng trống. Hai cách này khác nhau về tín hiệu, thời gian phát hiện và mức độ sender giảm tốc độ gửi.

RTO là cơ chế dự phòng quan trọng, đặc biệt khi mất gói ở cuối một đợt truyền và không có segment phía sau để tạo Duplicate ACK. Fast Retransmit thường phát hiện mất segment sớm hơn khi còn dữ liệu phía sau đến receiver. Sau khi phát hiện mất, TCP còn phải thực hiện **Fast Recovery** hoặc quay lại Slow Start để điều chỉnh congestion window (`cwnd`). Các TCP stack hiện đại có thể kết hợp SACK, RACK và Tail Loss Probe để phát hiện và phục hồi hiệu quả hơn.

## 1. Vì sao TCP cần cả timeout và phát hiện nhanh?

TCP đánh số byte trong luồng dữ liệu. Receiver gửi cumulative ACK để báo byte tiếp theo mà nó đang chờ. Nếu một segment bị mất nhưng các segment sau vẫn đến, receiver không thể tăng ACK qua vùng bị thiếu. Nó có thể gửi nhiều ACK có cùng số ACK, gọi là Duplicate ACK.

Sender có thể dùng các Duplicate ACK để suy ra rằng một segment ở phía trước đã mất hoặc đến quá trễ. Tuy nhiên, nếu segment cuối của một burst bị mất, không có segment sau đến receiver để tạo ACK lặp. Khi đó sender cần dựa vào RTO.

Hai tình huống điển hình:

- **Mất ở giữa burst:** segment phía sau vẫn đến receiver, tạo Duplicate ACK hoặc SACK block; sender có thể phát hiện mất nhanh.
- **Mất ở cuối burst:** không còn dữ liệu phía sau để tạo Duplicate ACK; sender có thể phải đợi timer, trừ khi cơ chế như TLP tạo probe để khơi gợi phản hồi.

```mermaid
flowchart TD
    A[Sender phát hiện dữ liệu chưa được ACK] --> B{Có phản hồi mới từ receiver?}
    B -->|Có Duplicate ACK / SACK| C[Fast Retransmit hoặc RACK phát hiện mất]
    B -->|Không có phản hồi đủ mạnh| D[Chờ retransmission timer]
    D --> E{RTO hết hạn?}
    E -->|Không| D
    E -->|Có| F[RTO retransmission]
    C --> G[Fast Recovery / điều chỉnh cwnd]
    F --> H[Giảm cwnd mạnh hơn, quay lại Slow Start]
```

## 2. RTO: phát hiện mất gói bằng bộ định thời

**Retransmission Timeout (RTO)** là khoảng thời gian sender chờ ACK cho dữ liệu đã gửi. Nếu dữ liệu chưa được xác nhận khi RTO hết hạn, sender coi đây là dấu hiệu mất gói và truyền lại dữ liệu chưa được ACK, thường bắt đầu từ segment cũ nhất còn thiếu xác nhận.

RTO phải thích nghi với độ trễ của đường truyền. Nếu timer quá ngắn, sender có thể retransmit trong khi packet gốc chỉ đang bị trễ, làm tăng lưu lượng không cần thiết. Nếu timer quá dài, phục hồi mất gói sẽ chậm. TCP vì vậy ước lượng RTT từ các lần gửi và nhận ACK.

### Ước lượng RTT và tính RTO

TCP duy trì hai giá trị chính:

- **SRTT (Smoothed Round-Trip Time):** RTT trung bình đã được làm mượt.
- **RTTVAR (RTT Variation):** mức biến thiên của các mẫu RTT quanh SRTT.

Theo thuật toán trong RFC 6298, khi có mẫu RTT đầu tiên `R`:

```text
SRTT   = R
RTTVAR = R / 2
RTO    = SRTT + max(G, 4 × RTTVAR)
```

Với các mẫu tiếp theo, sử dụng giá trị SRTT cũ để cập nhật RTTVAR trước:

```text
RTTVAR = (1 - beta) × RTTVAR + beta × |SRTT_old - R|
SRTT   = (1 - alpha) × SRTT_old + alpha × R
RTO    = SRTT + max(G, 4 × RTTVAR)
```

Trong đó `alpha = 1/8`, `beta = 1/4`, còn `G` là độ phân giải đồng hồ timer. RFC 6298 khuyến nghị RTO tối thiểu một giây trong thuật toán chuẩn; hệ điều hành có thể có chi tiết triển khai hoặc chính sách cấu hình riêng.

Ví dụ, nếu SRTT là 100 ms và RTTVAR là 20 ms, bỏ qua độ phân giải đồng hồ:

```text
RTO = 100 ms + 4 × 20 ms
    = 180 ms
```

Đây chỉ là phép minh họa công thức; mức RTO thực tế còn chịu giới hạn tối thiểu, cập nhật theo RTT mới và chính sách của TCP stack.

### Exponential backoff khi timeout lặp lại

Nếu retransmission sau một lần RTO vẫn không được ACK trước lần timeout tiếp theo, TCP tăng RTO theo **exponential backoff**. Trong mô hình chuẩn, giá trị timeout được nhân đôi sau mỗi lần hết hạn liên tiếp:

```text
RTO lần 1: T
RTO lần 2: 2T
RTO lần 3: 4T
RTO lần 4: 8T
```

Backoff giảm tốc độ retransmission khi đường truyền có thể đang tắc nghẽn hoặc không hoạt động. Nếu cứ gửi lại với chu kỳ ngắn, sender có thể làm tình trạng quá tải trầm trọng hơn.

### Karn's Algorithm và mẫu RTT sau retransmission

Nếu sender retransmit một segment rồi nhận ACK, nó có thể không biết ACK đó xác nhận lần gửi ban đầu hay lần retransmission. Vì vậy, mẫu RTT tương ứng bị mơ hồ. **Karn's Algorithm** tránh dùng các mẫu RTT mơ hồ từ segment đã retransmit để cập nhật RTT estimator, trừ khi có cơ chế như TCP Timestamp giúp phân biệt lần truyền.

## 3. Fast Retransmit: phát hiện mất gói từ Duplicate ACK

Khi receiver nhận segment có sequence number nằm sau byte đang chờ, nó có thể gửi ACK lặp với cùng ACK number. Sender tiếp tục nhận ACK lặp khi các segment sau gap đến nơi.

Trong TCP cổ điển, sender thường kích hoạt **Fast Retransmit** khi nhận ba Duplicate ACK. Sender truyền lại segment đầu tiên chưa được xác nhận mà không cần đợi RTO hết hạn.

Ví dụ sender gửi các vùng byte liên tiếp:

| Segment | Dải byte | Kết quả tại receiver |
|---|---|---|
| 1 | `[1000, 1500)` | Đến nơi |
| 2 | `[1500, 2000)` | Bị mất |
| 3 | `[2000, 2500)` | Đến nơi, receiver vẫn ACK 1500 |
| 4 | `[2500, 3000)` | Đến nơi, receiver tiếp tục ACK 1500 |
| 5 | `[3000, 3500)` | Đến nơi, receiver tiếp tục ACK 1500 |

Sau ba Duplicate ACK trong ví dụ cổ điển, sender retransmit `[1500, 2000)`. Khi vùng thiếu đến nơi và dữ liệu đã đệm trở thành liên tục, receiver có thể ACK tiến đến `3500`.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment [1000,1500)
    R-->>S: ACK 1500
    S-xR: Segment [1500,2000) bị mất
    S->>R: Segment [2000,2500)
    R-->>S: ACK 1500 (Dup ACK 1)
    S->>R: Segment [2500,3000)
    R-->>S: ACK 1500 (Dup ACK 2)
    S->>R: Segment [3000,3500)
    R-->>S: ACK 1500 (Dup ACK 3)
    S->>R: Fast retransmit [1500,2000)
    R-->>S: ACK 3500
```

Fast Retransmit thường nhanh hơn RTO vì sender không phải đợi timer. Nhưng nó cần receiver nhận được đủ packet phía sau gap để tạo các ACK lặp. Nếu không có dữ liệu phía sau, tín hiệu này có thể không xuất hiện.

## 4. Fast Recovery và thay đổi congestion window

Phát hiện mất gói cũng là một tín hiệu tắc nghẽn. TCP phải truyền lại dữ liệu và điều chỉnh lượng dữ liệu đang bay trên mạng. Hai biến thường được nhắc đến là:

- `cwnd` (congestion window): giới hạn dữ liệu sender đưa vào mạng do congestion control quản lý.
- `ssthresh` (slow-start threshold): ngưỡng phân biệt vùng Slow Start và Congestion Avoidance trong các thuật toán TCP truyền thống.

### Phản ứng khi Fast Retransmit

Trong Reno cổ điển, khi phát hiện mất bằng ba Duplicate ACK, sender tính `ssthresh` xấp xỉ một nửa `FlightSize` (lượng dữ liệu đã gửi nhưng chưa được ACK), với mức tối thiểu thường là hai SMSS. Sender retransmit segment bị mất và vào **Fast Recovery**.

Ở mô hình Reno đơn giản:

1. Đặt `ssthresh = max(FlightSize / 2, 2 × SMSS)`.
2. Đặt `cwnd = ssthresh + 3 × SMSS` khi vào Fast Recovery để phản ánh ba Duplicate ACK đã báo rằng các segment phía sau đã rời mạng và được receiver nhận.
3. Với mỗi Duplicate ACK bổ sung trong lúc phục hồi, Reno có thể tăng `cwnd` thêm một SMSS để duy trì truyền dữ liệu nếu có thể.
4. Khi ACK xác nhận dữ liệu bị mất và thoát Fast Recovery, `cwnd` được đưa về `ssthresh` theo quy tắc Reno.

Các con số này mô tả TCP Reno/NewReno cổ điển. CUBIC, SACK-based recovery và các TCP stack hiện đại có thể điều chỉnh cửa sổ và trạng thái phục hồi khác. Không nên dùng công thức Reno để suy ra chính xác `cwnd` của mọi hệ thống.

### Phản ứng khi RTO hết hạn

Timeout thường được xem là tín hiệu mất nghiêm trọng hơn vì sender không nhận được ACK tiến triển trong suốt một khoảng RTO. Trong TCP Reno cổ điển, sender:

1. Cập nhật `ssthresh` dựa trên khoảng dữ liệu đang bay, thường lấy một nửa `FlightSize` nhưng không thấp hơn hai SMSS.
2. Giảm `cwnd` về **Loss Window**, thường là một SMSS theo RFC 5681.
3. Retransmit segment cũ nhất chưa được xác nhận.
4. Quay lại Slow Start để tăng `cwnd` thận trọng cho đến khi đạt `ssthresh`, sau đó chuyển sang Congestion Avoidance.
5. Áp dụng exponential backoff nếu các lần RTO tiếp theo vẫn xảy ra.

Do đó, Fast Recovery giữ được nhiều khả năng truyền hơn trong khi phục hồi một mất gói được phát hiện nhanh. RTO làm sender giảm cửa sổ mạnh hơn vì không có phản hồi ACK đủ để chứng minh rằng các packet sau vẫn đang đến receiver.

## 5. So sánh phản ứng với timeout và phát hiện nhanh

| Tiêu chí | RTO timeout | Fast Retransmit / Fast Recovery |
|---|---|---|
| Tín hiệu | Không nhận ACK trước khi timer hết hạn | Nhận chuỗi Duplicate ACK, cổ điển thường là 3 |
| Thời điểm | Sau khoảng thời gian RTO đã ước lượng | Có thể chỉ sau vài RTT/ACK khi dữ liệu phía sau đến receiver |
| Điều kiện thuận lợi | Có dữ liệu chưa được ACK, kể cả tail loss | Có segment sau gap đến receiver để tạo ACK lặp |
| Hành động | Retransmit dữ liệu cũ nhất chưa ACK | Retransmit segment bị nghi mất |
| Phản ứng congestion cổ điển | `cwnd` giảm về Loss Window, thường 1 SMSS | `ssthresh` giảm; vào Fast Recovery với `cwnd` lớn hơn Loss Window |
| Hệ quả hiệu năng | Có thể tạo khoảng dừng dài và khởi động lại thận trọng | Thường phục hồi nhanh hơn, giữ được nhiều dữ liệu đang bay hơn |
| Hạn chế | Chờ timer; RTT estimator/backoff ảnh hưởng thời gian | Reordering có thể tạo Dup ACK dù packet không mất; tail loss có thể không tạo đủ Dup ACK |

Không phải cứ có timeout là chắc chắn packet dữ liệu bị mất. ACK trên đường về có thể bị mất, bị trì hoãn hoặc bị lọc; sender vẫn có thể hết RTO dù receiver đã nhận dữ liệu. TCP không thể biết chắc packet nào biến mất chỉ từ một timer, nên retransmission là hành động an toàn để khôi phục luồng byte.

## 6. SACK và các cơ chế phát hiện mất hiện đại

Duplicate ACK chỉ cho biết cumulative ACK chưa thể tiến qua byte đầu tiên còn thiếu. Khi nhiều segment bị mất, sender cần biết những vùng nào receiver đã nhận để tránh retransmit không cần thiết.

**Selective Acknowledgment (SACK)** cho phép receiver báo các khối byte đã nhận ngoài vùng liên tục được cumulative ACK xác nhận. Hai đầu thương lượng SACK Permitted trong SYN. Sender dùng SACK block để theo dõi vùng đã nhận và vùng còn thiếu, từ đó phục hồi nhiều mất gói hiệu quả hơn.

**RACK (Recent ACKnowledgment)** phát hiện mất dữ liệu dựa trên thời điểm gửi và phản hồi xác nhận packet mới hơn, đồng thời xét một khoảng dung sai cho reordering. RACK có thể phát hiện mất mà không cần chờ đủ ba Duplicate ACK.

**Tail Loss Probe (TLP)** gửi probe khi còn dữ liệu chưa được ACK ở cuối burst nhưng không có segment phía sau để tạo Duplicate ACK. Probe có thể là retransmission của dữ liệu cuối hoặc dữ liệu mới phù hợp, nhằm tạo phản hồi để RACK/SACK có thêm thông tin. Nếu probe không tạo phản hồi hữu ích, RTO vẫn là cơ chế dự phòng.

```mermaid
flowchart TD
    A[Phát hiện dữ liệu chưa được ACK] --> B{Có packet mới hơn được ACK?}
    B -->|Có| C[Duplicate ACK / SACK / RACK đánh giá gap]
    B -->|Không| D{Đang ở cuối burst?}
    D -->|Có| E[TLP probe nếu được hỗ trợ]
    D -->|Không hoặc không có phản hồi| F[Chờ RTO]
    E --> G{Có phản hồi hữu ích?}
    G -->|Có| C
    G -->|Không| F
    C --> H[Chọn dữ liệu cần retransmit]
    F --> I[RTO retransmission]
    H --> J[Điều chỉnh congestion state]
    I --> J
```

Các cơ chế hiện đại không loại bỏ RTO. Chúng giúp phát hiện mất sớm hơn trong những tình huống mà ACK lặp hoặc phản hồi mới cung cấp đủ bằng chứng. RTO vẫn cần thiết khi các tín hiệu sớm không xuất hiện hoặc không đủ để phục hồi.

## 7. Duplicate ACK có thể do reordering chứ không phải mất gói

Segment đến sai thứ tự có thể tạo Duplicate ACK dù packet không bị mất. Ví dụ segment `[2000, 2500)` đến trước `[1500, 2000)`. Receiver đang chờ byte `1500`, nên gửi ACK 1500. Nếu segment bị đảo thứ tự đến ngay sau đó, gap được lấp mà không cần retransmission.

Nếu sender phản ứng quá sớm với reordering, nó có thể retransmit không cần thiết và giảm congestion window. Fast Retransmit cổ điển dùng ngưỡng ba Duplicate ACK để giảm khả năng phản ứng với một lần đảo thứ tự ngắn, nhưng ngưỡng này không giải quyết mọi kiểu reordering.

RACK xét thời gian packet gửi và ACK của packet mới hơn, cùng reordering window, để hạn chế đánh dấu mất quá sớm. SACK giúp sender biết những vùng dữ liệu nào đã đến. Dù vậy, các cơ chế này vẫn là suy luận từ tín hiệu mạng; chúng không phải bằng chứng tuyệt đối rằng một router cụ thể đã loại bỏ packet.

## 8. Ví dụ tail loss và lý do phải có RTO/TLP

Giả sử sender gửi ba segment cuối của phản hồi:

| Segment | Dải byte | Trạng thái |
|---|---|---|
| A | `[4000, 4500)` | Đến receiver, ACK 4500 |
| B | `[4500, 5000)` | Đến receiver, ACK 5000 |
| C | `[5000, 5500)` | Bị mất |

Không có segment sau C đến receiver. Vì vậy, receiver không có dữ liệu mới phía sau gap để tạo ba Duplicate ACK. Sender không thể dùng Fast Retransmit cổ điển. Nếu TLP được hỗ trợ, sender có thể gửi probe trước RTO để tạo phản hồi; nếu không có phản hồi hoặc probe thất bại, RTO sẽ truyền lại segment chưa được xác nhận.

Điều này cho thấy Fast Retransmit và RTO không phải hai lựa chọn loại trừ nhau. Fast Retransmit xử lý tốt mất gói ở giữa burst; TLP/RACK có thể cải thiện phát hiện tail loss; RTO bảo đảm vẫn có cơ chế phục hồi khi các tín hiệu sớm không hoạt động.

## 9. Chẩn đoán timeout và phát hiện mất nhanh trong Wireshark

Để xác định TCP đang phục hồi theo đường nào, hãy bắt gói từ trước khi mất gói và giữ cả chiều dữ liệu lẫn ACK. Trong Wireshark, các display filter sau hữu ích:

| Display filter | Mục đích |
|---|---|
| `tcp.analysis.duplicate_ack` | Tìm ACK lặp được Wireshark nhận diện |
| `tcp.analysis.fast_retransmission` | Tìm retransmission được nhận diện là fast retransmission |
| `tcp.analysis.retransmission` | Tìm các segment được nhận diện là truyền lại |
| `tcp.analysis.out_of_order` | Tìm segment đến sai thứ tự |
| `tcp.options.sack_le` | Tìm thông tin SACK block |
| `tcp.stream eq 0` | Giới hạn vào một TCP stream cụ thể |

Không phải phiên bản Wireshark nào cũng có cùng cách phân loại hoặc nhãn phân tích. Các nhãn `tcp.analysis.*` là kết quả suy luận của Wireshark, không phải cờ trong TCP header. Cần kiểm tra trực tiếp sequence number, ACK number, payload length, timestamp và thời gian giữa các packet.

### Dấu hiệu của Fast Retransmit

- Một segment có sequence range chưa được xác nhận.
- Receiver gửi nhiều ACK có cùng ACK number trong khi các segment có sequence number cao hơn tiếp tục đến.
- Sender retransmit vùng byte còn thiếu trước khi hết RTO.
- ACK sau retransmission tiến lên qua khoảng trống.

### Dấu hiệu của RTO

- Có dữ liệu đã gửi nhưng chưa được ACK.
- Không có đủ phản hồi mới để kích hoạt phát hiện nhanh.
- Sau một khoảng chờ tương ứng với timer, sender retransmit segment chưa được xác nhận.
- Nếu tiếp tục không nhận ACK, các lần retransmission có thể cách nhau theo exponential backoff.

Không nên kết luận RTO chỉ từ khoảng cách thời gian giữa hai packet nếu không có socket metrics hoặc ngữ cảnh đầy đủ. Sender có thể retransmit vì nhiều lý do; capture ở một phía có thể thiếu ACK hoặc packet gốc.

## 10. Công cụ và số liệu hỗ trợ

Trên Linux, có thể bắt TCP stream để phân tích:

```bash
sudo tcpdump -nn -i any -s 0 -w tcp-recovery.pcap 'host 198.51.100.20 and tcp port 443'
```

Thay endpoint ví dụ bằng địa chỉ và cổng thực tế. `-s 0` yêu cầu bắt toàn bộ packet, `-w` lưu capture để mở bằng Wireshark. Bắt cả hai chiều nếu có thể để phân biệt mất data segment với mất ACK.

Thông tin socket trên Linux:

```bash
ss -ti
```

Tùy kernel và quyền truy cập, `ss -ti` có thể hiển thị RTT, RTO, retransmission, congestion window và các chỉ số TCP khác. Đây là thông tin hữu ích để đối chiếu timer với packet capture.

Trên Windows, có thể xem thống kê TCP tổng thể:

```powershell
Get-NetTCPStatistics
netstat -s -p tcp
```

Các bộ đếm tổng thể cho biết xu hướng retransmission ở cấp máy nhưng không xác định được một kết nối riêng lẻ. Dùng Wireshark/Npcap hoặc công cụ capture phù hợp để theo dõi một TCP stream cụ thể.

## 11. Những hiểu lầm cần tránh

**“RTO hết hạn chứng minh packet dữ liệu đã bị mất.”** Không đúng. Packet dữ liệu hoặc ACK phản hồi có thể bị mất, trễ hoặc lọc. RTO chỉ cho biết sender chưa nhận ACK đúng hạn.

**“Fast Retransmit luôn xảy ra sau đúng ba ACK giống nhau.”** Đây là quy tắc cổ điển thường gặp, nhưng các thuật toán hiện đại có thể dùng SACK, RACK và các ngưỡng khác.

**“Timeout và Fast Retransmit giảm congestion window giống nhau.”** Không đúng trong TCP Reno cổ điển. Fast Recovery giữ `cwnd` quanh `ssthresh` để tiếp tục truyền có kiểm soát; RTO đưa `cwnd` về Loss Window và khởi động lại thận trọng.

**“Không thấy Duplicate ACK nghĩa là không có mất gói.”** Không đúng. Mất segment cuối burst thường không tạo segment phía sau để sinh ACK lặp. Đây là lý do TLP và RTO vẫn cần thiết.

**“Duplicate ACK luôn có nghĩa packet bị mất.”** Không đúng. Reordering hoặc packet trùng có thể tạo ACK lặp. Cần xem segment còn thiếu có đến sau đó hay không và sender có retransmit hay không.

**“RTO chỉ là một giá trị cố định.”** Không đúng. RTO được tính từ RTT đã làm mượt và độ biến thiên RTT, sau đó có thể tăng theo exponential backoff khi timeout lặp.

## 12. Quy trình kết luận khi điều tra

Khi thấy một TCP stream chậm do retransmission, hãy xác định byte range đầu tiên chưa được ACK và thời điểm sender phát hiện vấn đề. Nếu receiver gửi nhiều Duplicate ACK hoặc SACK block sau khi nhận dữ liệu phía sau gap, kiểm tra Fast Retransmit, RACK và Fast Recovery. Nếu không có phản hồi đủ sớm và sender chỉ retransmit sau một khoảng timeout, kiểm tra RTO estimator, RTT, RTTVAR và exponential backoff.

Tiếp theo, xem congestion window thay đổi ra sao. Phản ứng kiểu Fast Recovery và phản ứng sau RTO khác nhau trong TCP Reno cổ điển; các thuật toán như CUBIC có chi tiết riêng. Cuối cùng, so sánh capture hai đầu, số liệu socket và trạng thái mạng để phân biệt mất packet, mất ACK, reordering và tắc nghẽn.

Fast Retransmit giúp TCP phục hồi sớm khi dữ liệu phía sau khoảng trống vẫn đến receiver. RTO đảm bảo sender vẫn phát hiện và truyền lại dữ liệu khi không có đủ ACK hoặc tín hiệu mới, đặc biệt ở cuối burst. SACK, RACK và TLP bổ sung thông tin hoặc tạo phản hồi để giảm thời gian chờ, trong khi congestion control điều chỉnh `cwnd` để mạng có thời gian phục hồi.
