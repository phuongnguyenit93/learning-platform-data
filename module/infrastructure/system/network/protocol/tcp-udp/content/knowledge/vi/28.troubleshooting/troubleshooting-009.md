# Truyền chậm do mất gói, RTT cao hoặc cửa sổ nhỏ

Khi tải file hoặc truyền dữ liệu qua TCP chậm hơn nhiều so với tốc độ đường truyền danh định, hãy kiểm tra ba yếu tố thường gặp: **packet loss**, **RTT cao** và **cửa sổ TCP hiệu dụng nhỏ**. Chúng có thể xuất hiện cùng lúc và khuếch đại ảnh hưởng của nhau. Một liên kết 1 Gb/s không bảo đảm một TCP flow đạt 1 Gb/s: sender chỉ có thể giữ một lượng dữ liệu nhất định đang chờ ACK, và lượng đó bị giới hạn bởi congestion control, flow control, ứng dụng cùng tài nguyên endpoint.

Hai cửa sổ quan trọng là **congestion window (`cwnd`)**, do TCP sender điều chỉnh để tránh làm quá tải mạng, và **receive window (`rwnd`)**, do receiver quảng bá để giới hạn lượng dữ liệu chưa được ứng dụng đọc. Lượng dữ liệu đang outstanding thường không vượt quá giá trị nhỏ hơn giữa `cwnd` và `rwnd`. Nếu RTT lớn mà cửa sổ nhỏ, sender phải chờ ACK thường xuyên và không thể lấp đầy đường truyền. Nếu packet loss xảy ra, TCP có thể retransmit và giảm `cwnd`, khiến throughput giảm thêm.

Chẩn đoán tốt cần đo RTT, loss/retransmission, cửa sổ, tốc độ đọc/ghi của ứng dụng và throughput tại receiver trong cùng khoảng thời gian. Không nên kết luận chỉ từ link speed, một lần ping hoặc nhãn retransmission trong một capture.

## 1. Ba nguyên nhân và dấu hiệu thường gặp

| Nguyên nhân | Cơ chế làm chậm | Dấu hiệu có thể quan sát |
|---|---|---|
| Packet loss | TCP phải gửi lại dữ liệu; congestion control thường giảm `cwnd` khi phát hiện congestion | Retransmission, duplicate ACK/SACK, RTO, delivery rate giảm |
| RTT cao | ACK phản hồi chậm; cần cửa sổ lớn hơn để giữ đủ dữ liệu trên đường truyền | RTT lớn, throughput một flow thấp khi `cwnd`/`rwnd` nhỏ so với BDP |
| Cửa sổ nhỏ | Lượng byte chưa ACK bị giới hạn, sender không thể giữ đủ dữ liệu in-flight | `cwnd` hoặc `rwnd` thấp, receive window nhỏ/zero, throughput xấp xỉ window/RTT |

Các nguyên nhân khác cũng có thể tạo biểu hiện tương tự: ứng dụng đọc/ghi chậm, CPU bão hòa, disk chậm, TLS/compression tốn CPU, MTU/PMTUD lỗi, bufferbloat hoặc shaping ở middlebox. Hãy xem loss, RTT và window như các giả thuyết cần kiểm chứng.

## 2. Hiểu cwnd và rwnd

TCP có hai cơ chế điều khiển khác nhau:

- **Congestion control (cwnd):** giới hạn lượng dữ liệu sender được phép đưa vào mạng mà chưa nhận ACK. Sender điều chỉnh cửa sổ dựa trên tín hiệu congestion và thuật toán congestion control.
- **Flow control (rwnd):** receiver quảng bá lượng buffer nhận còn có thể sử dụng, để sender không gửi nhanh hơn khả năng receiver tiếp nhận và đọc dữ liệu.

Ở mức khái quát, lượng dữ liệu đang outstanding bị giới hạn bởi:

```text
in-flight data <= min(cwnd, rwnd)
```

Ngoài hai cửa sổ, sender còn bị giới hạn bởi dữ liệu ứng dụng đã cung cấp, socket buffers, pacing, giới hạn đường truyền và tốc độ CPU. Một mô hình đơn giản để ước lượng throughput tối đa do cửa sổ:

```text
throughput_window (bytes/s) ≈ min(cwnd, rwnd) / RTT

throughput_window (bits/s) ≈ min(cwnd, rwnd) * 8 / RTT
```

Đây là giới hạn lý tưởng gần đúng khi sender luôn có dữ liệu để gửi và ACK clock hoạt động ổn định. Throughput thực tế thường thấp hơn do packet/header overhead, loss, processing, pacing và các giới hạn khác.

### Vì sao phải phân biệt hai cửa sổ?

Nếu `rwnd` nhỏ, receiver đang giới hạn sender vì buffer nhận có ít chỗ trống hoặc ứng dụng đọc dữ liệu chậm. Nếu `cwnd` nhỏ, sender đang giới hạn tốc độ đưa dữ liệu vào mạng, thường do khởi đầu kết nối, congestion control hoặc loss.

Tăng receive buffer không trực tiếp sửa congestion window bị giảm do loss. Tăng congestion window bằng cách thay đổi thuật toán cũng không giải quyết được receiver đang quảng bá zero window. Cần xác định cửa sổ nào đang là giới hạn trước khi điều chỉnh.

## 3. RTT cao và Bandwidth-Delay Product (BDP)

**RTT (Round-Trip Time)** là thời gian một tín hiệu đi từ sender đến receiver và phản hồi tương ứng quay về sender. TCP dùng ACK để xác nhận dữ liệu và điều chỉnh tốc độ; RTT càng lớn thì phản hồi điều khiển càng mất thời gian.

**Bandwidth-Delay Product (BDP)** ước lượng lượng dữ liệu cần có trên đường truyền để giữ một bottleneck link hoạt động đầy đủ trong một RTT:

```text
BDP (bytes) = bottleneck bandwidth (bits/s) * RTT (seconds) / 8
```

Ví dụ một đường truyền có bottleneck 1 Gb/s và RTT 80 ms:

```text
BDP = 1,000,000,000 * 0.080 / 8
    = 10,000,000 bytes
    = 10 MB (thập phân)
    ≈ 9.54 MiB
```

Để đạt gần 1 Gb/s trong điều kiện lý tưởng, sender cần có khả năng giữ khoảng 10 MB dữ liệu outstanding. Nếu cửa sổ hiệu dụng chỉ 256 KiB:

```text
throughput ≈ 262,144 * 8 / 0.080
           ≈ 26.2 Mb/s
```

Nếu cửa sổ chỉ 64 KiB:

```text
throughput ≈ 65,536 * 8 / 0.080
           ≈ 6.55 Mb/s
```

Ví dụ cho thấy một TCP flow có thể truyền chậm trên liên kết nhanh khi cửa sổ nhỏ so với BDP. RTT cao tự nó không nhất thiết làm throughput thấp nếu cửa sổ và congestion control đủ lớn; vấn đề xuất hiện khi sender không thể giữ đủ byte in-flight hoặc khi phản hồi congestion/loss làm tốc độ bị giới hạn.

RTT còn ảnh hưởng thời gian hoàn tất handshake, thời gian phục hồi sau loss và độ trễ của request-response nhỏ. Với ứng dụng nhiều lượt trao đổi tuần tự, RTT cao có thể làm thời gian hoàn tất tăng ngay cả khi throughput bulk transfer tốt.

## 4. Receive window và TCP Window Scale

TCP header có trường Window 16 bit để receiver quảng bá receive window. Không có Window Scale, giá trị trường này tối đa là 65.535 byte. Với RTT lớn, mức đó có thể quá nhỏ để lấp đầy một liên kết nhanh.

TCP Window Scale option cho phép hai đầu thương lượng hệ số scale trong SYN/SYN-ACK. Giá trị window được quảng bá sau handshake được diễn giải theo hệ số đã thương lượng. Window Scale phải được hai đầu hỗ trợ và thương lượng khi thiết lập kết nối; không thể bật hồi tố giữa một connection đã tồn tại.

Khi chẩn đoán:

- Kiểm tra SYN và SYN-ACK có Window Scale option hay không.
- Xem giá trị scale factor được hai bên quảng bá.
- Theo dõi advertised window trong suốt connection, không chỉ packet đầu.
- Kiểm tra receiver application có đọc socket đủ nhanh để cửa sổ mở lại hay không.
- Kiểm tra socket receive buffer và TCP autotuning của hệ điều hành.

Không nên kết luận window nhỏ chỉ từ con số 16 bit thô trong Wireshark nếu connection đã thương lượng Window Scale. Công cụ có thể hiển thị cả raw window và calculated/scaled window; cần đọc đúng trường.

### Zero window và window update

Nếu receiver hết chỗ trong receive buffer, nó có thể quảng bá **zero window**. Sender tạm dừng gửi dữ liệu mới và chờ window update; TCP có thể dùng persist timer/probe để kiểm tra khi nào receiver mở cửa sổ lại.

Zero window thường hướng điều tra về receiver: ứng dụng không đọc socket, xử lý bị block, buffer bị giữ hoặc downstream chậm. Đây là dấu hiệu flow control, không tự chứng minh mạng bị congestion.

## 5. Congestion window nhỏ và slow start

Khi TCP connection mới bắt đầu, sender chưa biết chính xác khả năng của đường truyền. Congestion control thường khởi đầu với congestion window tương đối nhỏ rồi tăng trong giai đoạn slow start khi nhận ACK. Sau đó thuật toán chuyển sang giai đoạn tăng thận trọng hơn theo congestion avoidance.

Vì vậy, một file nhỏ hoặc phép đo quá ngắn có thể kết thúc trước khi TCP đạt tốc độ ổn định. Khi benchmark:

- Chạy warm-up trước khi lấy mẫu.
- Đo đủ lâu để tách giai đoạn khởi động khỏi steady state.
- Báo cáo cả thời gian hoàn tất tác vụ nhỏ và throughput steady-state của bulk transfer.
- So sánh cùng điều kiện giữa các lần thử.

`cwnd` có thể giảm khi TCP phát hiện congestion/loss. Cách giảm và phục hồi phụ thuộc congestion control algorithm và tín hiệu được nhận diện. Không phải mọi lần retransmission đều có cùng tác động; RTO thường nghiêm trọng hơn vì sender phải chờ timeout, trong khi fast retransmit/recovery có thể phục hồi sớm hơn khi có đủ ACK/SACK feedback.

## 6. Packet loss làm TCP chậm như thế nào?

Khi một segment bị mất, receiver có thể tiếp tục nhận các segment đến sau và gửi duplicate ACK hoặc SACK information để báo khoảng sequence còn thiếu. Sender có thể dùng fast retransmit để gửi lại dữ liệu bị thiếu mà không chờ RTO.

Nếu không nhận được đủ feedback để retransmit nhanh, sender có thể đợi **Retransmission Timeout (RTO)** rồi gửi lại. RTO được tính từ ước lượng RTT và biến thiên RTT, có cơ chế backoff; một timeout có thể làm gián đoạn luồng lâu hơn đáng kể so với một lần fast retransmit.

Congestion control thường giảm `cwnd` khi loss được xem là dấu hiệu congestion. Điều này bảo vệ mạng khỏi tiếp tục bị quá tải, nhưng làm throughput của flow giảm cho đến khi cửa sổ tăng trở lại.

### Những nguồn gây loss

- Queue ở router/switch đầy khi traffic burst vượt khả năng xử lý.
- Wi-Fi nhiễu, tín hiệu yếu hoặc retransmission ở tầng liên kết.
- NIC/driver, interface hoặc virtual switch drop packet.
- Congestion trên uplink hoặc tại ISP/transit.
- Policing/shaping hoặc firewall/middlebox loại packet.
- MTU mismatch hoặc Path MTU Discovery bị lỗi, khiến packet lớn không đi qua được.
- CPU hoặc receive queue của endpoint không xử lý kịp packet.

Không phải mọi packet drop đều do congestion. Tuy nhiên, TCP congestion control thường phải phản ứng thận trọng vì sender không thể luôn biết nguyên nhân chính xác của loss.

### Duplicate ACK không luôn đồng nghĩa packet mất

Duplicate ACK có thể xuất hiện khi segment đến sai thứ tự. Receiver vẫn đang chờ một sequence range, nên tiếp tục ACK byte kế tiếp còn thiếu dù các byte phía sau đã đến. Reordering có thể xảy ra do multipath, load balancing hoặc thay đổi đường đi.

Wireshark có thể gắn nhãn retransmission hoặc fast retransmission dựa trên trace quan sát được. Hãy xem packet lân cận, SACK blocks, capture drop và trace ở phía nhận trước khi kết luận loss trên mạng.

## 7. SACK và phục hồi sau nhiều segment bị mất

Selective Acknowledgment (SACK) cho phép receiver báo các khối dữ liệu đã nhận ngoài phần byte liên tục đã được cumulative ACK xác nhận. Sender nhờ đó biết khoảng sequence nào còn thiếu và có thể retransmit chọn lọc, thay vì phải suy đoán chỉ từ ACK tích lũy.

SACK hữu ích khi nhiều segment trong cùng một cửa sổ bị mất. Kiểm tra SACK Permitted option trong SYN và SACK blocks trong các ACK khi phân tích capture.

SACK không sửa được đường truyền bị loss; nó giúp sender xác định dữ liệu cần gửi lại hiệu quả hơn. Throughput vẫn có thể giảm vì retransmission tiêu thụ capacity và congestion control điều chỉnh `cwnd`.

## 8. Ví dụ phân biệt loss, RTT và cửa sổ nhỏ

Giả sử một máy tải file từ server qua đường truyền danh định 1 Gb/s. Ba lần đo có kết quả:

| Trường hợp | RTT | Cửa sổ hiệu dụng | Dấu hiệu loss | Throughput ước lượng/quan sát |
|---|---:|---:|---|---:|
| A | 80 ms | 256 KiB | Không thấy loss đáng kể | Tối đa theo window khoảng 26.2 Mb/s |
| B | 10 ms | 10 MB | Không thấy loss đáng kể | Window đủ lớn cho 1 Gb/s về mặt BDP |
| C | 10 ms | Ban đầu lớn, sau loss giảm | Retransmission/RTO xuất hiện | Throughput dao động và giảm sau loss |

Ở A, giới hạn chính có thể là window/RTT. Ở B, BDP không phải nút thắt rõ ràng; nếu throughput vẫn thấp, cần tìm bottleneck khác như ứng dụng, CPU, disk hoặc link capacity. Ở C, loss và congestion response có thể làm `cwnd` giảm và throughput dao động.

Các con số trong bảng chỉ minh họa phép suy luận. Kết quả thực tế phụ thuộc MSS, ACK behavior, congestion control, pacing, socket buffer, bottleneck capacity và traffic cạnh tranh.

## 9. Quy trình đo trước khi thay đổi cấu hình

Đo cùng một luồng theo một quy trình nhất quán:

1. Xác định sender, receiver, protocol, port, route và chiều truyền.
2. Ghi link speed, MTU, RTT cơ bản và vị trí bottleneck dự kiến.
3. Đo throughput một TCP flow đủ lâu; bỏ qua warm-up khi tính steady state.
4. Đo chiều ngược lại để phát hiện bất đối xứng.
5. Nếu phù hợp, so sánh một flow với nhiều flow; ghi rõ số stream.
6. Đo ở receiver/application, không chỉ dựa trên sender hoặc interface counter.
7. Thu thập TCP state, retransmission, RTT, `cwnd`/`rwnd` và socket queue trong cùng khoảng thời gian.
8. Kiểm tra CPU, memory, disk, app read/write rate và downstream.
9. Lặp lại phép đo vài lần và so sánh median cùng độ biến thiên.

### iperf3: TCP một luồng và nhiều luồng

Trên máy nhận:

```bash
iperf3 -s
```

Trên máy gửi, đo một luồng trong 30 giây và bỏ qua 3 giây đầu:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3
```

So sánh bốn luồng song song:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -P 4
```

Đo chiều ngược lại:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -R
```

Nếu nhiều luồng đạt tổng throughput cao hơn đáng kể một luồng, có thể mỗi flow đơn bị giới hạn bởi RTT/window/congestion hoặc giới hạn per-flow. Điều đó là manh mối, không phải bằng chứng duy nhất. Nhiều luồng có thể che lấp vấn đề và làm tăng tổng tải; không nên xem `-P 4` là giải pháp mặc định cho ứng dụng.

iperf3 đo throughput của luồng thử nghiệm ở cấp socket/application theo cách công cụ định nghĩa. Nó không thay thế phép đo goodput của workload thật có mã hóa, framing, xử lý và lưu trữ.

## 10. Đọc RTT và đường đi

`ping` có thể cung cấp RTT tham khảo tới endpoint, còn `traceroute`/`mtr` giúp quan sát các hop và thay đổi đường đi. Tuy nhiên:

- ICMP có thể bị rate-limit hoặc xử lý khác traffic TCP.
- RTT của ping không nhất thiết bằng RTT của TCP flow nếu route, policy hoặc queue khác nhau.
- Một hop không trả lời traceroute không chứng minh hop đó đang drop traffic ứng dụng.
- RTT tăng theo tải có thể là dấu hiệu queueing/bufferbloat.

Đối chiếu RTT của TCP từ socket statistics với ping/mtr. Nếu RTT TCP tăng cùng retransmission và throughput giảm, kiểm tra congestion/queue. Nếu ping ổn định nhưng TCP chậm, xem window, socket, ứng dụng, firewall và policy theo protocol.

## 11. Quan sát TCP state trên Linux

`ss -ti` có thể hiển thị thông tin TCP nội bộ theo connection như RTT, RTO, congestion window, retransmission và delivery rate tùy phiên bản kernel:

```bash
ss -ti dst 192.0.2.20
```

Một số trường cần chú ý:

| Trường | Ý nghĩa khái quát |
|---|---|
| `rtt` | Ước lượng RTT của TCP connection |
| `rto` | Retransmission timeout hiện tại |
| `cwnd` | Congestion window do sender duy trì |
| `mss` | Maximum Segment Size của TCP |
| `retrans` | Thông tin segment đã retransmit |
| `delivery_rate` | Ước lượng tốc độ dữ liệu được TCP delivery |
| `pacing_rate` | Tốc độ pacing mà TCP stack áp dụng nếu có |

Các trường và cách hiển thị thay đổi theo kernel. `delivery_rate` không nhất thiết bằng goodput ứng dụng; cần đối chiếu với byte receiver thực sự đọc/ghi.

Để xem socket queue:

```bash
ss -tinm
```

`Recv-Q`/`Send-Q` và memory information giúp nhận diện socket có dữ liệu chờ. Diễn giải theo vai trò socket và chiều truyền; queue lớn ở receiver có thể phản ánh ứng dụng đọc chậm, trong khi send queue lớn có thể phản ánh peer/network không nhận kịp.

## 12. Phân tích packet capture bằng Wireshark

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.analysis.retransmission` | Xem retransmission được Wireshark nhận diện |
| `tcp.analysis.fast_retransmission` | Xem fast retransmission được nhận diện |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK |
| `tcp.analysis.zero_window` | Tìm packet quảng bá zero window |
| `tcp.analysis.window_update` | Tìm window update |
| `tcp.options.wscale.shift` | Xem TCP Window Scale option nếu được giải mã |
| `tcp.stream eq 0` | Theo dõi một TCP stream |

Trong một stream, kiểm tra:

- SYN/SYN-ACK có thương lượng MSS, SACK Permitted và Window Scale không.
- Advertised receive window có nhỏ dần hoặc về zero không.
- Có sequence gap, duplicate ACK, SACK block và retransmission không.
- RTT/ACK timing có tăng theo thời gian không.
- Sender có bị giới hạn bởi receiver window hay congestion window không.
- Có FIN/RST hoặc khoảng im lặng dài do RTO không.

Một capture tại sender có thể bỏ lỡ packet hoặc không cho thấy điều receiver đã nhận. Khi nghi ngờ loss, capture đồng thời hai đầu hoặc dùng socket counters để phân biệt network loss với capture loss và ACK loss.

## 13. Receive window nhỏ: điều tra phía receiver

Nếu advertised `rwnd` thường xuyên nhỏ hoặc zero:

1. Kiểm tra receiver application có đọc socket liên tục hay bị block khi xử lý.
2. Kiểm tra thread/worker pool có bị cạn hoặc queue nội bộ đầy không.
3. Kiểm tra socket receive buffer và TCP autotuning của hệ điều hành.
4. Kiểm tra CPU, memory pressure và garbage collection/runtime pauses.
5. Kiểm tra ứng dụng có đọc theo chunk nhỏ hoặc giữ dữ liệu trong buffer lâu không.
6. Xem `Recv-Q`, socket memory và window update theo thời gian.

Không tăng receive buffer vô hạn. Buffer lớn có thể tăng memory use và che giấu ứng dụng đọc chậm; nếu queue dài, latency cũng có thể tăng. Ưu tiên sửa tốc độ đọc/processing và đặt giới hạn memory hợp lý.

## 14. Congestion window nhỏ hoặc thường xuyên giảm: điều tra đường truyền

Nếu `rwnd` lớn nhưng `cwnd` nhỏ hoặc liên tục giảm:

- Kiểm tra retransmission, duplicate ACK, SACK và RTO.
- So sánh loss theo thời gian với throughput và RTT.
- Kiểm tra interface drops/errors ở hai đầu và thiết bị trung gian.
- Kiểm tra queue congestion ở uplink, Wi-Fi, VPN hoặc WAN.
- Kiểm tra MTU/PMTUD, ICMP filtering và packet size.
- Xác định congestion control algorithm đang dùng; không thay đổi thuật toán trước khi có baseline.

Một số môi trường có thể dùng ECN để báo congestion mà không cần drop packet; khi đó cần xem ECN negotiation/counters và phản ứng congestion control nếu có. Không phải mọi đường truyền đều bật hoặc hỗ trợ ECN.

## 15. RTT cao: xác định propagation delay hay queueing

RTT cao có thể do khoảng cách địa lý, route dài, tunnel/VPN, xử lý middlebox hoặc queueing. Hãy phân biệt:

- **Propagation/route latency:** RTT nền tương đối ổn định do khoảng cách và đường đi.
- **Queueing delay:** RTT tăng khi link hoặc thiết bị bị tải; có thể biến động mạnh.
- **Processing delay:** endpoint, firewall, proxy hoặc appliance xử lý chậm.
- **Retransmission wait:** RTO hoặc recovery làm thời gian truyền tăng vượt RTT bình thường.

Nếu RTT nền cao nhưng ổn định, tăng cửa sổ phù hợp BDP có thể cải thiện bulk throughput. Nếu RTT tăng mạnh theo tải, cần xử lý queueing/congestion; chỉ tăng socket buffer có thể làm bufferbloat nặng hơn.

Đặt server gần client, dùng CDN/edge, giảm số lượt request-response tuần tự hoặc tối ưu route có thể giảm ảnh hưởng RTT. Với ứng dụng nhiều round trip, gộp request hoặc pipeline có thể hiệu quả hơn chỉ tăng bandwidth.

## 16. MTU, MSS và Path MTU Discovery

MTU thấp hơn dự kiến, tunnel overhead hoặc PMTUD bị chặn có thể làm packet lớn không truyền được. Dấu hiệu có thể là handshake thành công nhưng truyền payload lớn bị treo, retransmission tập trung ở segment lớn hoặc throughput giảm không rõ nguyên nhân.

- MSS là lượng TCP payload tối đa trong một segment, được thương lượng trong SYN.
- MTU là kích thước packet tối đa ở một liên kết; header IP/TCP làm payload nhỏ hơn MTU.
- Path MTU Discovery giúp sender tránh gửi packet vượt kích thước đường đi; ICMP “fragmentation needed” (IPv4) hoặc “Packet Too Big” (IPv6) có vai trò quan trọng.
- Một số firewall lọc ICMP cần thiết có thể tạo PMTUD black hole.

Kiểm tra MSS, MTU trên interface/tunnel, ICMP feedback và packet size trong capture. Không tùy tiện giảm MTU toàn mạng; xác định đúng hop/tunnel và cấu hình phù hợp.

## 17. UDP dùng để đối chiếu, nhưng không thay thế TCP diagnosis

UDP không có congestion window, receive window, ACK hay retransmission tích hợp như TCP. Một bài test UDP có thể giúp đo offered load, receive rate, packet loss và jitter, nhưng không cho thấy trực tiếp TCP window behavior.

Ví dụ:

```bash
iperf3 -c 192.0.2.20 -u -b 50M -l 1200 -t 30
```

Tăng bitrate từng bước và theo dõi loss/jitter phía receiver. Nếu UDP ở bitrate vừa phải cũng bị loss, có thể có bottleneck hoặc queue drop trên đường đi. Nếu UDP nhận tốt nhưng TCP một flow chậm, cần xem TCP window, congestion control, ACK path, socket và ứng dụng. Kết quả này vẫn chỉ là manh mối vì UDP và TCP có thể chịu policy khác nhau.

Không nên dùng UDP send rate làm bằng chứng link có thể phục vụ TCP ở cùng tốc độ. UDP không tự điều chỉnh congestion như TCP; ứng dụng UDP phải có rate/congestion control thích hợp trên mạng chia sẻ.

## 18. Những hiểu lầm cần tránh

**“RTT cao luôn có nghĩa đường truyền chậm.”** Không đúng. RTT cao làm BDP lớn và feedback chậm; nếu cửa sổ đủ lớn, bulk throughput vẫn có thể cao.

**“Tăng receive buffer sẽ sửa mọi TCP throughput thấp.”** Không đúng. Bottleneck có thể là `cwnd`, loss, CPU, app read rate, congestion hoặc đường truyền.

**“Duplicate ACK chứng minh packet bị mất.”** Không luôn đúng. Reordering hoặc capture artifact cũng có thể tạo duplicate ACK/nhãn retransmission.

**“Zero window là dấu hiệu mạng congestion.”** Không nhất thiết. Zero window cho biết receiver không quảng bá thêm chỗ nhận; thường cần điều tra ứng dụng và receive buffer phía nhận.

**“Một TCP flow chậm thì phải tăng số luồng.”** Nhiều flow có thể che lấp per-flow limitation và làm tăng tải. Trước tiên phải xác định nguyên nhân của một flow.

**“Tăng backlog giúp tăng TCP throughput.”** Không đúng. Backlog liên quan kết nối chờ accept, không tăng cửa sổ dữ liệu của connection đã thiết lập.

**“iperf3 cao nghĩa ứng dụng thật phải đạt cùng tốc độ.”** Không đúng. Ứng dụng còn có framing, mã hóa, disk, processing, concurrency và downstream.

## 19. Quy trình xử lý TCP truyền chậm

Khi TCP truyền chậm, làm theo thứ tự:

1. Đo throughput một flow ở cả hai chiều và ghi RTT trong cùng khoảng thời gian.
2. So sánh với nhiều flow để nhận diện giới hạn per-flow, nhưng giữ phép đo single-flow làm baseline.
3. Thu thập `ss -ti`, socket queue, retransmission, RTO, `cwnd`, `rwnd` và delivery rate nếu hệ điều hành cung cấp.
4. Capture ở sender và receiver để xác minh sequence gap, ACK/SACK, retransmission, zero window và Window Scale.
5. Nếu loss cao, kiểm tra NIC/driver, Wi-Fi, interface drops, queue, firewall, MTU và middlebox.
6. Nếu RTT cao, xác định RTT nền và queueing delay; kiểm tra route, tunnel, bufferbloat và vị trí server.
7. Nếu `rwnd` nhỏ/zero, điều tra receiver application, socket buffer, worker và khả năng xử lý.
8. Nếu `cwnd` nhỏ/giảm, điều tra congestion/loss và trạng thái ACK path.
9. Nếu cả hai cửa sổ đủ lớn, kiểm tra CPU, disk, TLS, application framing, sender read rate và receiver write rate.
10. Thay đổi một yếu tố mỗi lần, chạy lại cùng benchmark và so sánh goodput, latency, loss cùng tài nguyên.

## 20. Checklist trước khi kết luận

- Đã đo throughput tại receiver thay vì chỉ nhìn sender?
- Đã ghi RTT và chiều truyền?
- Đã phân biệt `cwnd` với `rwnd`?
- Đã tính BDP để biết cửa sổ cần thiết?
- Đã kiểm tra Window Scale option trong handshake?
- Đã phân biệt retransmission, reordering và capture loss?
- Đã kiểm tra zero window/window update?
- Đã xem RTO, SACK và congestion response?
- Đã kiểm tra app read/write rate, CPU, disk và socket queues?
- Đã xác minh MTU/PMTUD và interface drops?
- Đã so sánh một flow với nhiều flow mà không nhầm chúng là cùng một phép đo?
- Đã lặp lại benchmark sau mỗi thay đổi?

TCP truyền chậm thường là kết quả của lượng dữ liệu in-flight không đủ, loss khiến phải truyền lại và giảm congestion window, hoặc receiver không mở đủ receive window. RTT cao làm lượng dữ liệu cần in-flight tăng theo BDP; cửa sổ nhỏ sẽ giới hạn throughput ngay cả trên link nhanh. Đo đúng RTT, `cwnd`, `rwnd`, retransmission và tốc độ xử lý ở hai endpoint sẽ giúp xác định giới hạn nằm ở mạng, receiver hay ứng dụng.
