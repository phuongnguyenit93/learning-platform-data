# Cạnh tranh giữa các luồng và tính công bằng

Khi nhiều kết nối cùng truyền qua một liên kết có băng thông hữu hạn, chúng cạnh tranh để sử dụng hàng đợi và dung lượng truyền. TCP congestion control điều chỉnh tốc độ của từng luồng dựa trên tín hiệu tắc nghẽn, nhưng việc các luồng cùng tồn tại không tự động bảo đảm mỗi ứng dụng hoặc người dùng nhận được phần băng thông như nhau.

Tính công bằng (fairness) phụ thuộc vào cách đo chia sẻ tài nguyên, số luồng mỗi ứng dụng mở, RTT, thuật toán congestion control, hàng đợi tại nút nghẽn và chính sách mạng. Một máy mở nhiều kết nối TCP có thể chiếm nhiều phần tài nguyên hơn một máy chỉ mở một kết nối, ngay cả khi cả hai chạy cùng một ứng dụng.

Sau bài học, bạn có thể:

- Giải thích cách nhiều TCP flow cạnh tranh tại bottleneck.
- Mô tả vì sao AIMD có xu hướng hội tụ về chia sẻ công bằng trong các điều kiện nhất định.
- Phân tích ảnh hưởng của RTT khác nhau và nhiều kết nối song song.
- Phân biệt công bằng theo flow, theo người dùng và theo ứng dụng.
- Tính và diễn giải chỉ số công bằng Jain.
- Giải thích vai trò của hàng đợi, AQM, ECN và per-flow queueing.
- Đo thông lượng nhiều luồng bằng `iperf3`, `ss`, `tc` và Wireshark.
- Nhận biết vì sao UDP hoặc một thuật toán congestion control không phù hợp có thể ảnh hưởng đến các luồng khác.

## 1. Cạnh tranh tại một bottleneck

Giả sử nhiều máy cùng gửi dữ liệu qua một router có liên kết ra Internet giới hạn ở 100 Mbit/s. Mỗi luồng TCP có thể tự tăng tốc khi ACK đến và giảm tốc khi phát hiện mất gói hoặc tín hiệu tắc nghẽn. Nhưng tổng tốc độ của tất cả luồng không thể vượt quá năng lực của liên kết trong thời gian dài.

```text
TCP flow A ----\
                \
TCP flow B ------> [Router / hàng đợi bottleneck] ----> 100 Mbit/s
                /
TCP flow C ----/
```

**Bottleneck** là liên kết hoặc tài nguyên có năng lực thấp hơn nhu cầu tổng hợp của các luồng. Hàng đợi trước bottleneck hấp thụ chênh lệch ngắn hạn giữa tốc độ đến và tốc độ phục vụ. Nếu hàng đợi đầy, gói có thể bị loại bỏ; nếu hàng đợi kéo dài, độ trễ tăng do bufferbloat.

Mỗi TCP flow điều chỉnh `cwnd` ở sender. Khi nhiều flow cùng chia sẻ một bottleneck, mỗi flow nhận tín hiệu từ ACK, loss hoặc ECN và tự điều chỉnh. Kết quả chia sẻ phụ thuộc cách từng thuật toán phản ứng và cách hàng đợi phân phối gói.

## 2. AIMD và trực giác về tính công bằng

Một mô hình cổ điển của TCP Reno là **AIMD (Additive Increase, Multiplicative Decrease)**:

- Khi mạng chưa báo tắc nghẽn, congestion window tăng dần (additive increase).
- Khi phát hiện congestion, congestion window giảm theo tỷ lệ (multiplicative decrease), thường gần một nửa trong mô hình Reno.

Giả sử hai flow A và B cùng đi qua một bottleneck, có RTT tương tự, cùng thuật toán Reno, luôn có dữ liệu để gửi và nhận tín hiệu tắc nghẽn tương tự. Khi tổng tốc độ vượt khả năng liên kết, cả hai giảm cửa sổ. Sau đó cả hai tăng dần. Theo thời gian, điểm hoạt động có xu hướng tiến gần vùng chia sẻ tương đối cân bằng.

```text
Tốc độ flow A
   ^       /|       /|       /|
   |      / |      / |      / |
   |     /  |     /  |     /  |
   |____/___|____/___|____/___|____> thời gian
        giảm       giảm       giảm

Tốc độ flow B có thể dao động tương tự nếu điều kiện hai flow gần giống nhau.
```

Đây là trực giác, không phải cam kết rằng mọi TCP flow sẽ nhận đúng một nửa băng thông. Kết quả phụ thuộc RTT, thuật toán, thời điểm bắt đầu, packet loss, queueing và cách router xử lý gói.

## 3. Công bằng theo flow khác công bằng theo người dùng

Mạng thường nhìn thấy các flow hoặc queue, không nhất thiết biết một flow thuộc về người dùng hay ứng dụng nào. Vì vậy cần xác định chính sách công bằng đang muốn đạt được:

- **Per-flow fairness:** mỗi flow nhận phần tài nguyên tương tự các flow khác.
- **Per-host fairness:** mỗi máy hoặc địa chỉ nguồn nhận phần tài nguyên tương tự, bất kể máy đó mở bao nhiêu flow.
- **Per-user fairness:** mỗi người dùng hoặc thuê bao nhận phần tài nguyên theo chính sách tài khoản.
- **Weighted fairness:** các flow hoặc nhóm được chia theo trọng số đã định, chẳng hạn một lớp dịch vụ được ưu tiên gấp đôi lớp khác.

Ví dụ, hai người dùng chia sẻ liên kết 100 Mbit/s. Người dùng A mở một kết nối TCP, người dùng B mở bốn kết nối TCP. Nếu router áp dụng chia sẻ công bằng theo flow và năm flow có điều kiện gần giống nhau, mỗi flow có thể nhận xấp xỉ 20 Mbit/s. Khi đó A nhận khoảng 20 Mbit/s, còn B nhận tổng cộng khoảng 80 Mbit/s. Mạng đang công bằng theo flow, nhưng không công bằng theo người dùng.

Nếu mục tiêu là mỗi người dùng nhận phần tương đương, cần phân loại hoặc lập lịch theo host, thuê bao, lớp dịch vụ hay danh tính người dùng. Chỉ dựa vào congestion control ở sender không thể bảo đảm chính sách công bằng ở cấp người dùng.

## 4. RTT khác nhau tạo ra thiên lệch

Với TCP Reno cổ điển, additive increase thường làm congestion window tăng gần một MSS mỗi RTT. Flow có RTT ngắn hoàn thành nhiều vòng khứ hồi trong cùng một khoảng thời gian, nên có nhiều cơ hội tăng cửa sổ hơn flow có RTT dài.

Ví dụ, hai flow chia sẻ cùng bottleneck:

| Thuộc tính | Flow A | Flow B |
|---|---:|---:|
| RTT | 20 ms | 100 ms |
| RTT mỗi giây, xấp xỉ | 50 | 10 |
| Thuật toán | Reno | Reno |

Trong mô hình additive increase lý tưởng, flow A có thể tăng cửa sổ nhanh hơn theo thời gian vì ACK cycle ngắn hơn. Điều này tạo lợi thế cho flow RTT thấp. Thực tế còn phụ thuộc MSS, delayed ACK, loss, queueing và congestion control đang dùng.

Các thuật toán hiện đại có thể giảm hoặc thay đổi mức thiên lệch RTT. Chẳng hạn CUBIC thiết kế tăng cửa sổ theo thời gian kể từ congestion event và ít phụ thuộc RTT hơn Reno trong một số điều kiện, nhưng không có nghĩa CUBIC hoàn toàn công bằng với mọi thuật toán hoặc mọi đường truyền. BBR ước lượng băng thông và RTT cơ sở để điều khiển tốc độ/pacing; tương tác với các flow khác phụ thuộc phiên bản, triển khai và hàng đợi.

Khi đo công bằng, không nên chỉ so sánh tốc độ tổng. Hãy ghi RTT, loss, thuật toán, MSS và số flow của từng bên.

## 5. Mở nhiều kết nối song song có thể chiếm nhiều phần hơn

Một ứng dụng có thể mở nhiều TCP connection song song để tăng thông lượng. Nếu mỗi connection được mạng đối xử như một flow riêng, mỗi connection có `cwnd` và phản ứng congestion control riêng. Ứng dụng mở nhiều flow có thể nhận tổng phần băng thông lớn hơn ứng dụng chỉ mở một flow.

Ví dụ với bottleneck 100 Mbit/s và điều kiện lý tưởng:

| Nhóm | Số flow | Phần trung bình mỗi flow nếu chia đều | Tổng nhóm |
|---|---:|---:|---:|
| Ứng dụng A | 1 | 20 Mbit/s | 20 Mbit/s |
| Ứng dụng B | 4 | 20 Mbit/s | 80 Mbit/s |

Bảng này minh họa chia sẻ theo flow, không dự đoán chính xác kết quả thực tế. Trong mạng thật, RTT, thuật toán, pacing và hàng đợi có thể làm phần chia khác đi.

Mở nhiều kết nối không phải lúc nào cũng cải thiện hiệu năng. Nó có thể:

- Tăng mức cạnh tranh với các ứng dụng khác.
- Làm server, NAT, firewall và thiết bị mạng duy trì nhiều trạng thái hơn.
- Tăng chi phí handshake, socket và bộ nhớ.
- Che giấu một flow đơn lẻ có `cwnd` thấp mà không giải quyết nguyên nhân gốc.
- Vi phạm chính sách công bằng của nhà cung cấp hoặc hệ thống nội bộ.

Nếu cần tăng thông lượng, trước hết xác định giới hạn đến từ một flow đơn, RTT, congestion control, CPU, disk, receive window hay bottleneck vật lý. Không mặc định tăng số kết nối là giải pháp phù hợp.

## 6. Chỉ số công bằng Jain

Chỉ số công bằng Jain (Jain's Fairness Index) dùng để đánh giá mức phân phối một tài nguyên giữa N đối tượng. Với tốc độ thông lượng của từng flow là `x_i`:

\[
J(x_1, x_2, \ldots, x_n) =
\frac{(\sum_{i=1}^{n} x_i)^2}
{n \sum_{i=1}^{n} x_i^2}
\]

Giá trị nằm trong khoảng từ `1/n` đến `1` khi các tốc độ không âm và có ít nhất một tốc độ dương:

- `1`: tất cả đối tượng nhận bằng nhau.
- Gần `1`: phân phối tương đối đồng đều.
- Gần `1/n`: một hoặc một vài đối tượng chiếm phần lớn tài nguyên.

Ví dụ với ba flow:

| Phân phối thông lượng | Jain index | Diễn giải |
|---|---:|---|
| 33,3 / 33,3 / 33,3 Mbit/s | 1,00 | Chia đều |
| 50 / 25 / 25 Mbit/s | 0,89 | Có chênh lệch nhưng chưa quá lớn |
| 90 / 5 / 5 Mbit/s | 0,40 | Một flow chiếm phần lớn |

Chỉ số Jain không nói tổng thông lượng có cao hay không. Ba flow cùng nhận 1 Mbit/s có Jain index bằng 1 nhưng hệ thống có thể đang hoạt động rất kém. Vì vậy hãy báo cáo cả tổng throughput, từng flow, RTT, loss và độ trễ hàng đợi.

Nếu các flow có trọng số khác nhau, cần chuẩn hóa tốc độ theo trọng số hoặc dùng thước đo phù hợp với chính sách weighted fairness. Không nên áp dụng chỉ số công bằng đồng đều cho một hệ thống cố ý ưu tiên các lớp dịch vụ khác nhau.

## 7. Vai trò của hàng đợi tại bottleneck

Ngay cả khi các sender dùng cùng thuật toán, cách router xếp hàng gói có thể ảnh hưởng mạnh đến kết quả.

### 7.1. Một hàng đợi FIFO chung

Trong hàng đợi FIFO (First In, First Out) đơn giản, gói từ nhiều flow được xếp chung theo thứ tự đến. Khi hàng đợi đầy, gói mới có thể bị drop. Một flow gửi burst lớn có thể chiếm nhiều vị trí trong queue, làm tăng độ trễ của các flow khác.

FIFO không nhất thiết phân phối băng thông công bằng theo flow. Nó phục vụ gói theo thứ tự vào queue; sender tự phản ứng với loss hoặc delay, nhưng flow mở nhiều connection vẫn có thể có lợi thế.

### 7.2. Active Queue Management

Active Queue Management (AQM) quản lý hàng đợi chủ động để tránh queue luôn đầy. Thay vì chờ đến khi buffer cạn mới drop, AQM có thể drop hoặc đánh dấu gói sớm hơn khi độ dài/độ trễ hàng đợi vượt ngưỡng.

RED là một thuật toán AQM lịch sử dùng xác suất drop theo mức hàng đợi trung bình. Các thuật toán hiện đại như CoDel và PIE tập trung kiểm soát queueing delay. AQM giúp giảm bufferbloat và tạo tín hiệu tắc nghẽn sớm hơn, nhưng bản thân AQM không tự bảo đảm per-user fairness nếu mọi flow vẫn dùng chung một queue.

### 7.3. Per-flow queueing và FQ-CoDel

Fair Queueing tạo queue riêng hoặc nhóm queue cho từng flow rồi lập lịch phục vụ luân phiên/có trọng số. Cách này hạn chế một flow gửi nhiều gói làm chặn các flow khác trong cùng hàng đợi.

FQ-CoDel kết hợp phân loại flow với quản lý độ trễ CoDel. Mục tiêu là chia sẻ công bằng hơn giữa các flow và giữ queueing delay thấp. Một số triển khai có thể phân loại flow bằng hash của địa chỉ/cổng; va chạm hash và cách phân loại có thể ảnh hưởng kết quả.

Per-flow fairness vẫn không đồng nghĩa per-user fairness. Nếu một người dùng mở nhiều flow, họ có thể nhận nhiều queue. Muốn công bằng theo host hoặc người dùng, cần cơ chế phân cấp hoặc phân loại ở cấp cao hơn.

## 8. ECN: báo hiệu tắc nghẽn mà không cần drop gói

Explicit Congestion Notification (ECN) cho phép router hỗ trợ ECN đánh dấu gói khi có dấu hiệu tắc nghẽn thay vì chỉ loại bỏ gói. Hai đầu cuối phải hỗ trợ và thương lượng ECN; sender nhận tín hiệu congestion echo rồi điều chỉnh tốc độ theo thuật toán phù hợp.

ECN có thể giúp giảm mất gói do queue overflow và giảm chi phí retransmission. Tuy nhiên:

- ECN cần hỗ trợ trên endpoint và thiết bị mạng liên quan.
- Thiết bị trung gian có thể xóa hoặc không giữ dấu ECN nếu cấu hình không tương thích.
- Sender vẫn phải phản ứng với tín hiệu congestion; ECN không phải giấy phép gửi không giới hạn.
- ECN không tự phân chia băng thông công bằng giữa người dùng.

Trong Wireshark, có thể xem ECN-related flags trong IP và TCP headers, nhưng cần phân biệt khả năng thương lượng ECN ở bắt tay với tín hiệu congestion được đánh dấu trên gói dữ liệu.

## 9. TCP và UDP khi cùng chia sẻ đường truyền

TCP có congestion control tích hợp và thường điều chỉnh tốc độ khi phát hiện mất gói hoặc tín hiệu tắc nghẽn. UDP thuần không có cơ chế congestion control ở tầng vận chuyển. Một ứng dụng UDP gửi liên tục ở tốc độ cố định có thể tiếp tục gây tải lên bottleneck ngay cả khi các TCP flow khác đang giảm tốc.

Điều này có thể khiến UDP chiếm hàng đợi, làm tăng loss và RTT của TCP. Ứng dụng UDP trên mạng dùng chung cần có cơ chế kiểm soát tốc độ, feedback về congestion hoặc sử dụng giao thức phía trên có congestion control, chẳng hạn RTP với cơ chế điều khiển phù hợp hoặc QUIC chạy trên UDP.

QUIC dùng UDP làm lớp vận chuyển nền nhưng tự triển khai congestion control và recovery ở tầng QUIC. Vì vậy, không nên đánh đồng mọi lưu lượng UDP với một nguồn gửi không kiểm soát.

Một số ứng dụng thời gian thực có thể chấp nhận mất một phần datagram để giữ độ trễ thấp. Tuy nhiên, việc bỏ retransmission không có nghĩa được phép bỏ qua congestion control. Ứng dụng vẫn cần giảm tốc độ hoặc điều chỉnh chất lượng khi mạng báo congestion.

## 10. Đo cạnh tranh giữa các luồng bằng iperf3

`iperf3` có thể tạo luồng TCP để đo thông lượng. Hãy dùng trong môi trường được phép và chọn thời lượng đủ để quan sát giai đoạn khởi động lẫn trạng thái ổn định.

Trên máy nhận, khởi động server:

```bash
iperf3 -s
```

Trên máy gửi, đo một flow:

```bash
iperf3 -c 198.51.100.50 -t 30
```

Đo bốn flow song song:

```bash
iperf3 -c 198.51.100.50 -t 30 -P 4
```

Đo theo từng giây để quan sát tốc độ thay đổi:

```bash
iperf3 -c 198.51.100.50 -t 30 -i 1
```

`-P 4` tạo bốn luồng song song trong một bài đo. So sánh kết quả một flow và bốn flow giúp phát hiện giới hạn per-flow hoặc tương tác giữa nhiều kết nối, nhưng không đủ để kết luận fairness nếu không có luồng cạnh tranh độc lập.

### 10.1. Thử nghiệm hai nhóm cạnh tranh

Một phép thử có kiểm soát:

1. Chạy một flow từ host A đến máy nhận và ghi throughput.
2. Trong khi flow A đang chạy, bắt đầu một flow từ host B qua cùng bottleneck.
3. Ghi throughput của A và B theo từng giây.
4. Lặp lại với B mở nhiều flow song song.
5. Đo RTT, retransmission, loss và queueing delay cùng thời điểm.
6. Lặp lại nhiều lần với cùng thời lượng và điều kiện mạng.

Không chạy phép thử tải trên mạng sản xuất nếu chưa được cho phép. Một bài đo `iperf3` có thể chiếm băng thông đáng kể và ảnh hưởng người dùng khác.

## 11. Công cụ quan sát hàng đợi và TCP

### 11.1. Linux: ss và nstat

```bash
# Trạng thái TCP chi tiết của các socket
ss -ti

# Thống kê TCP tổng hợp
nstat -az
```

`ss -ti` có thể cho biết `cwnd`, RTT, retransmission và một số thông tin pacing tùy kernel. `nstat` hiển thị bộ đếm tổng hợp, hữu ích để so sánh trước/sau bài đo nhưng không phân biệt đầy đủ từng flow.

### 11.2. Linux: tc qdisc

```bash
# Xem queueing discipline trên các giao diện
tc qdisc show

# Xem bộ đếm, drop và backlog của qdisc trên giao diện eth0
tc -s qdisc show dev eth0
```

Các trường `backlog`, `drops`, `overlimits` và thống kê của qdisc giúp xác định hàng đợi có đang tích lũy hoặc loại bỏ gói không. Tên và ý nghĩa chi tiết phụ thuộc qdisc đang dùng. Chỉ đọc cấu hình trước; thay đổi qdisc có thể tác động toàn bộ lưu lượng qua giao diện.

### 11.3. Wireshark

Các display filter hữu ích:

```text
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
ip.dsfield.ecn
tcp.flags.ece == 1
tcp.flags.cwr == 1
```

TCP stream graph và I/O graph giúp so sánh tốc độ của từng flow theo thời gian. Muốn đánh giá công bằng, cần lọc riêng từng stream, dùng cùng khoảng đo và ghi nhận tổng throughput. Một capture đơn lẻ không cho biết đầy đủ queueing ở router nếu không bắt tại thiết bị đó.

### 11.4. Windows

PowerShell có thể liệt kê các kết nối và PID:

```powershell
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

Thống kê TCP tổng hợp:

```powershell
netstat -s -p tcp
```

Để đo thông lượng và cạnh tranh, có thể chạy `iperf3` trên Windows nếu đã cài đặt. Wireshark giúp phân tích từng stream; Performance Monitor hỗ trợ đối chiếu CPU, network interface và hàng đợi ở tầng ứng dụng.

## 12. Quy trình đánh giá fairness

Khi cần xác định các flow có chia sẻ bottleneck hợp lý hay không:

1. **Xác định bottleneck:** tìm liên kết hoặc queue có mức sử dụng gần giới hạn.
2. **Xác định nhóm so sánh:** flow, host, ứng dụng hay người dùng; không trộn các mục tiêu khác nhau.
3. **Đo từng flow:** throughput, RTT, loss, số kết nối và thời gian hoạt động.
4. **Ghi nhận thuật toán:** congestion control, pacing, MSS, ECN và chính sách queue.
5. **Tính fairness:** dùng Jain index hoặc chính sách weighted fairness tương ứng.
6. **Kiểm tra tổng thông lượng và độ trễ:** fairness cao không đảm bảo hiệu năng tốt.
7. **Thử thay đổi từng yếu tố:** per-flow queueing, AQM, ECN hoặc giới hạn kết nối trong môi trường thử nghiệm.
8. **Đo lại:** giữ nguyên điều kiện tải và so sánh throughput, RTT, loss, queueing delay và fairness.

| Hiện tượng | Khả năng cần xem xét |
|---|---|
| Một host mở nhiều flow và nhận phần lớn băng thông | Per-flow fairness không đồng nghĩa per-host fairness |
| Flow RTT ngắn có tốc độ cao hơn | Thiên lệch RTT của thuật toán hoặc điều kiện đường đi khác nhau |
| UDP tốc độ cố định làm TCP chậm | UDP sender không phản ứng với congestion |
| Tổng throughput cao nhưng latency tăng mạnh | Hàng đợi bottleneck dài hoặc bufferbloat |
| Fairness index cao nhưng mọi flow đều chậm | Tài nguyên tổng thể thấp hoặc bottleneck khác chưa được xử lý |
| FQ-CoDel cải thiện độ trễ nhưng user vẫn chia không đều | Chính sách per-flow chưa đáp ứng mục tiêu per-user |

## 13. Những nhầm lẫn thường gặp

- **“TCP tự bảo đảm mọi người dùng nhận băng thông bằng nhau.”** Congestion control điều chỉnh từng flow; công bằng theo người dùng cần chính sách phân loại phù hợp.
- **“Một kết nối TCP tương đương một người dùng.”** Một ứng dụng hoặc người dùng có thể mở nhiều flow.
- **“Các flow cùng thuật toán luôn chia đều.”** RTT, thời điểm bắt đầu, loss và hàng đợi có thể tạo chênh lệch.
- **“Mở thêm kết nối luôn tăng hiệu năng miễn phí.”** Nó có thể chiếm thêm phần tài nguyên và tăng chi phí hệ thống.
- **“AQM đồng nghĩa fair queueing.”** AQM quản lý hàng đợi và độ trễ; per-flow queueing là cơ chế phân phối phục vụ giữa các flow.
- **“ECN loại bỏ nhu cầu congestion control.”** ECN chỉ báo hiệu congestion; sender vẫn phải điều chỉnh tốc độ.
- **“UDP luôn không công bằng.”** UDP thuần không có congestion control tích hợp, nhưng ứng dụng hoặc giao thức phía trên có thể triển khai điều khiển phù hợp.
- **“Jain index cao chứng minh mạng tốt.”** Chỉ số đo mức đồng đều, không đo tổng throughput, độ trễ hay chất lượng dịch vụ.

## 14. Ghi nhớ

Nhiều TCP flow cạnh tranh tại bottleneck và tự điều chỉnh qua congestion control. AIMD của Reno giúp tạo xu hướng chia sẻ tương đối cân bằng khi các flow có RTT, thuật toán và điều kiện tương tự. RTT khác nhau, số kết nối song song và chính sách queue có thể làm phân phối lệch đáng kể.

Hãy xác định rõ mục tiêu fairness là theo flow, host hay người dùng. Jain index đo mức đồng đều nhưng cần đi kèm tổng throughput, RTT, loss và queueing delay. AQM giúp kiểm soát hàng đợi; per-flow queueing như FQ-CoDel cải thiện chia sẻ giữa flow; ECN cung cấp tín hiệu congestion mà không nhất thiết phải drop gói. UDP thuần cần tự điều tiết để không gây bất lợi cho các flow khác. Đo từng flow trong cùng điều kiện là bước đầu để hiểu và cải thiện tính công bằng.
