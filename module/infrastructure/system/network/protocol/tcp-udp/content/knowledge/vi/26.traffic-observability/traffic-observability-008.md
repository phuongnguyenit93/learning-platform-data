# Thống kê luồng UDP, tốc độ, mất gói và jitter

UDP không có ACK, sequence number hay retransmission tích hợp như TCP. Vì vậy, chỉ nhìn socket đang mở hoặc số byte gửi đi chưa đủ để biết một luồng UDP có hoạt động tốt hay không. Muốn đo chất lượng luồng, ứng dụng hoặc công cụ đo cần ghi nhận số datagram, byte, tốc độ gửi/nhận, khoảng cách thời gian giữa các packet, packet bị thiếu, packet trùng và packet đến sai thứ tự.

Ba nhóm chỉ số quan trọng là **rate** (tốc độ), **packet loss** (mất datagram) và **jitter** (mức biến động thời gian đến). Cần đo riêng chiều gửi và chiều nhận, xác định điểm đặt bộ đo, đồng bộ thời gian khi so sánh hai máy và phân biệt packet mất trên mạng với packet bị drop ở NIC, kernel, socket queue, ứng dụng hoặc chính công cụ capture.

Sau bài học, bạn có thể:

- Tính bitrate và packet rate (PPS) từ số byte, số datagram và khoảng thời gian đo.
- Phân biệt tốc độ gửi với tốc độ nhận và hiểu vì sao hai giá trị có thể khác nhau.
- Ước lượng packet loss bằng sequence number ở tầng ứng dụng hoặc báo cáo của công cụ đo.
- Phân biệt loss, duplicate, reordering và datagram đến trễ.
- Giải thích jitter và công thức interarrival jitter được dùng trong RTP.
- Đo UDP bằng `iperf3`, Wireshark, `tcpdump`, `ss`, `nstat` và counter NIC.
- Xây dựng phép đo có baseline, interval, percentile và điểm capture rõ ràng.
- Khoanh vùng drop ở mạng, NIC, kernel socket queue hay ứng dụng.

## 1. UDP cần telemetry ở tầng ứng dụng

### 1.1. UDP không tự báo packet đã đến hay bị mất

UDP cung cấp datagram độc lập, không thiết lập kết nối và không xác nhận từng datagram bằng ACK. Khi sender gọi `sendto()` thành công, điều đó thường chỉ cho biết dữ liệu đã được chấp nhận ở phía gửi theo hợp đồng của API; nó không chứng minh datagram đã đến NIC của peer, được kernel peer nhận hoặc được ứng dụng peer xử lý.

UDP cũng không có sequence number transport để receiver nhận biết một datagram bị mất. Nếu ứng dụng cần đo loss, nó phải thêm sequence number hoặc dùng một giao thức đo như RTP/RTCP, hoặc dùng công cụ như `iperf3` có cơ chế thống kê riêng.

### 1.2. Định nghĩa luồng cần đo

Trước khi đo, hãy xác định một luồng theo các thuộc tính phù hợp:

- Source và destination IP/port.
- Họ địa chỉ IPv4 hoặc IPv6.
- Giao thức ứng dụng, phiên bản và stream/session ID nếu có.
- Hướng đo: sender → receiver hay receiver → sender.
- Khoảng thời gian, kích thước datagram và tốc độ mục tiêu.
- Điểm đặt bộ đếm: ứng dụng, socket, host NIC, switch mirror hoặc đầu nhận.

Một cặp IP/port có thể mang nhiều loại message hoặc nhiều session logic. Nếu cần tách riêng từng luồng nghiệp vụ, nên có flow ID hoặc session ID ở header ứng dụng thay vì chỉ dựa vào tuple UDP.

### 1.3. Bộ chỉ số cơ bản

| Chỉ số | Ý nghĩa | Đơn vị thường dùng |
|---|---|---|
| Datagrams sent/received | Số datagram ứng dụng gửi/nhận trong khoảng đo | packet hoặc datagram |
| Bytes sent/received | Tổng số byte payload hoặc byte ở một layer đã chọn | byte, KiB, MiB |
| Bitrate | Lượng bit mỗi giây | bit/s, kbit/s, Mbit/s |
| Packet rate | Số datagram mỗi giây | packet/s (PPS) |
| Loss count/ratio | Số và tỷ lệ datagram không quan sát được ở đầu nhận | packet, % |
| Reordering | Datagrams đến không theo sequence order | packet, % |
| Duplicate | Datagram có sequence number đã thấy trước đó | packet, % |
| Jitter | Mức biến động thời gian đến giữa các datagram | ms hoặc đơn vị clock |
| Latency | Thời gian từ mốc gửi đến mốc nhận/response | ms, p50/p95/p99 |

Không trộn payload bitrate với wire bitrate. Payload bitrate chỉ tính byte ứng dụng; wire bitrate còn gồm UDP, IP, Ethernet và overhead của liên kết. Khi so sánh công cụ, phải dùng cùng định nghĩa ở cả hai đầu.

## 2. Tính bitrate và packet rate

### 2.1. Bitrate nhận được

Nếu receiver đếm được `B` byte trong khoảng thời gian `T` giây, bitrate payload trung bình là:

\[
Rate_{bit} = \frac{8B}{T}\quad bits/s
\]

Ví dụ, ứng dụng nhận 15.000.000 byte trong 10 giây:

\[
Rate_{bit} = \frac{8 \times 15.000.000}{10}
= 12.000.000\ bits/s = 12\ Mbit/s
\]

Đây là bitrate payload theo bộ đếm ứng dụng. Nếu tính cả header UDP/IP hoặc Ethernet, kết quả sẽ cao hơn.

### 2.2. Packet rate

Nếu nhận `N` datagram trong `T` giây:

\[
PPS = \frac{N}{T}\quad datagrams/s
\]

Ví dụ, nhận 50.000 datagram trong 5 giây thì tốc độ là 10.000 datagram/s. Kết hợp PPS với bitrate giúp phát hiện workload nhiều packet nhỏ hoặc ít packet lớn.

### 2.3. Kích thước datagram trung bình

Nếu tổng payload là `B` byte và số datagram là `N`:

\[
AveragePayload = \frac{B}{N}\quad bytes/datagram
\]

Chỉ số trung bình có thể che giấu phân bố kích thước. Nếu có cả datagram 80 byte và 1.200 byte, nên theo dõi histogram hoặc các percentile kích thước thay vì chỉ dùng average.

### 2.4. Rate theo từng interval

Một con số trung bình trong 60 giây có thể che mất burst hoặc khoảng ngừng. Chia phép đo thành interval ngắn hơn, ví dụ 1 giây:

| Interval | Datagrams nhận | Payload bytes | Bitrate payload | PPS |
|---|---:|---:|---:|---:|
| 0–1 s | 8.000 | 8.000.000 | 64 Mbit/s | 8.000 |
| 1–2 s | 12.000 | 12.000.000 | 96 Mbit/s | 12.000 |
| 2–3 s | 4.000 | 4.000.000 | 32 Mbit/s | 4.000 |

Interval cho thấy tải thay đổi theo thời gian. Với workload realtime, nên quan sát cả average và các khoảng ngắn để tìm burst, gap và queue buildup.

## 3. Đo packet loss bằng sequence number

### 3.1. Thêm sequence number ở tầng ứng dụng

Vì UDP không cung cấp sequence number, một protocol đo có thể thêm số thứ tự vào header của từng datagram:

```text
+------------------+------------------+-------------------+
| Version / Flags  | Stream ID        | Sequence Number   |
+------------------+------------------+-------------------+
| Send Timestamp   | Payload Length   | Application Data  |
+------------------+------------------+-------------------+
```

Receiver ghi nhận sequence number, phát hiện khoảng trống, packet đến sai thứ tự và packet trùng. Header cần quy định rõ byte order, độ rộng sequence number, cách wrap-around và cách nhận diện stream/session.

### 3.2. Tỷ lệ mất gói

Trong một phép đo đơn giản, nếu sender gửi `N_sent` datagram có sequence number duy nhất và receiver quan sát được `N_received_unique` datagram tương ứng trong cùng cửa sổ đo:

\[
LossCount = N_{sent} - N_{received\_unique}
\]

\[
LossRate = \frac{N_{sent} - N_{received\_unique}}{N_{sent}} \times 100\%
\]

Ví dụ sender gửi 100.000 datagram; receiver nhận được 99.700 sequence number duy nhất:

\[
LossRate = \frac{100.000 - 99.700}{100.000}\times100\%
= 0,3\%
\]

Phép tính cần xử lý datagram đến muộn và packet reorder. Nếu receiver chốt cửa sổ quá sớm, packet chỉ đến trễ có thể bị tính nhầm là mất. Hãy định nghĩa thời gian chờ/reorder window và báo cáo late arrival riêng nếu phù hợp.

### 3.3. Reordering và duplicate không phải loss

Giả sử sender phát sequence `100, 101, 102, 103`; receiver thấy `100, 102, 101, 103`. Không có packet nào bị mất, nhưng `102` đến trước `101`: đây là reordering.

Nếu receiver thấy `100, 101, 101, 102`, sequence `101` xuất hiện hai lần: đây là duplicate. Một duplicate không đồng nghĩa có thêm một datagram mới được gửi thành công.

| Quan sát | Diễn giải |
|---|---|
| Sequence gap tạm thời rồi packet đến bù | Reordering hoặc packet đến trễ; chưa kết luận loss cuối cùng. |
| Sequence gap vẫn còn sau reorder timeout | Có thể tính là loss theo chính sách đo. |
| Cùng sequence xuất hiện nhiều lần | Duplicate datagram hoặc sender retransmit ở tầng ứng dụng. |
| Packet đến sau deadline ứng dụng | Late packet; có thể vô dụng với ứng dụng realtime dù không mất ở transport. |

### 3.4. Sequence number wrap-around

Nếu sequence number có độ rộng hữu hạn, nó sẽ quay về 0 sau giá trị tối đa. Với trường 16 bit, giá trị tăng từ 65.535 về 0; với 32 bit, chu kỳ dài hơn nhiều. Receiver phải so sánh sequence theo phép toán modulo và giới hạn cửa sổ reorder để phân biệt packet mới với packet cũ.

Không nên dùng phép so sánh số nguyên thông thường mà bỏ qua wrap-around. Nếu nhiều stream dùng chung socket, mỗi stream cần sequence space riêng hoặc có stream ID để tránh ghép nhầm.

### 3.5. Đồng bộ bộ đếm gửi và nhận

Để tính loss chính xác, sender và receiver cần cùng định nghĩa cửa sổ đo. Có thể dùng session ID, sequence range và thời điểm bắt đầu/kết thúc. Nếu hai máy không đồng bộ clock, không nên trừ timestamp tuyệt đối của chúng để suy ra latency một chiều.

Sequence number giúp đo số datagram thiếu mà không cần đồng hồ hai máy đồng bộ. Muốn đo one-way latency, cần đồng bộ thời gian bằng cơ chế phù hợp và biết sai số đồng bộ; nếu không, dùng round-trip measurement hoặc timestamp cùng clock ở một đầu.

## 4. Jitter là gì?

### 4.1. Độ trễ không cố định

Hai datagram gửi cách nhau 20 ms có thể đến cách nhau 20 ms, 18 ms hoặc 45 ms. Sự thay đổi khoảng cách đến được gọi chung là packet delay variation; trong nhiều ứng dụng realtime, nó thường được gọi là jitter.

Jitter cao có thể khiến âm thanh/video bị giật, buffer phát phải tăng để bù, hoặc packet đến sau deadline không còn hữu ích. Jitter khác latency: một luồng có thể có latency cao nhưng ổn định, hoặc latency trung bình thấp nhưng biến động mạnh.

### 4.2. Khoảng cách thời gian đến

Gọi `A_i` là thời điểm receiver nhận datagram thứ `i`. Interarrival time là:

\[
I_i = A_i - A_{i-1}
\]

Nếu sender phát đều mỗi 20 ms, receiver có thể quan sát interarrival lần lượt 19 ms, 21 ms, 35 ms, 5 ms. Sự biến động quanh chu kỳ gửi phản ánh jitter và burst.

Có nhiều cách thống kê jitter. Một dashboard cần ghi rõ dùng độ lệch chuẩn interarrival, peak-to-peak variation, percentile của delay variation hay thuật toán RTP interarrival jitter; các con số này không thể thay thế cho nhau.

### 4.3. RTP interarrival jitter

RTP (RFC 3550) định nghĩa một ước lượng interarrival jitter dựa trên chênh lệch transit time giữa các packet liên tiếp. Gọi:

- `S_i` là timestamp gửi của packet `i`, quy đổi sang clock rate RTP.
- `R_i` là thời điểm nhận của packet `i`, dùng cùng đơn vị clock.
- `T_i = R_i - S_i` là transit time.
- `D(i-1,i) = T_i - T_{i-1}` là biến thiên transit giữa hai packet liên tiếp.

Receiver cập nhật jitter estimate theo công thức làm mượt:

\[
J_i = J_{i-1} + \frac{|D(i-1,i)| - J_{i-1}}{16}
\]

Đây là bộ lọc làm mượt, giúp giá trị không nhảy theo từng packet đơn lẻ. Kết quả thường được báo cáo theo đơn vị timestamp clock của RTP và có thể quy đổi sang milliseconds bằng clock rate tương ứng.

Ví dụ với audio RTP clock 8.000 Hz, một đơn vị timestamp tương đương 1/8.000 giây = 0,125 ms. Jitter estimate 80 đơn vị tương đương khoảng 10 ms. Clock rate phải lấy từ payload format/codec; không mặc định mọi RTP stream dùng 8 kHz.

### 4.4. Jitter không phải một phép đo duy nhất

Trong công cụ hoặc ứng dụng không dùng RTP, “jitter” có thể được tính theo cách khác. Ví dụ, có nơi dùng độ lệch chuẩn của interarrival time, có nơi dùng trung bình trị tuyệt đối của chênh lệch transit, có nơi báo delay variation theo percentile.

Khi so sánh hai báo cáo, cần hỏi:

- Timestamp được lấy ở sender hay receiver?
- Đồng hồ có đồng bộ không?
- Jitter tính trên packet liên tiếp hay theo chu kỳ phát dự kiến?
- Có loại packet reorder, duplicate và late packet ra khỏi phép tính không?
- Bộ lọc có làm mượt theo hệ số nào?
- Đơn vị là ms, microsecond hay RTP clock tick?

## 5. Loss, latency, jitter và throughput liên hệ thế nào?

### 5.1. Các chỉ số mô tả vấn đề khác nhau

| Chỉ số | Câu hỏi trả lời | Ví dụ vấn đề |
|---|---|---|
| Throughput/bitrate | Bao nhiêu dữ liệu đến trong một đơn vị thời gian? | Link hoặc receiver không đạt tốc độ mục tiêu. |
| PPS | Có bao nhiêu datagram được xử lý mỗi giây? | CPU hoặc NIC chạm giới hạn packet rate. |
| Loss | Bao nhiêu datagram không đến trong cửa sổ đo? | Queue overflow, congestion, firewall drop hoặc lỗi đường truyền. |
| Latency | Packet mất bao lâu để đến/được phản hồi? | Route dài, queueing, xử lý ứng dụng chậm. |
| Jitter | Delay thay đổi mạnh đến mức nào giữa các packet? | Queue biến động, scheduling, wireless contention hoặc route change. |
| Reordering | Packet có đến khác thứ tự gửi không? | Multi-path, load balancing hoặc đường đi có độ trễ khác nhau. |

Một luồng có throughput trung bình tốt vẫn có thể có loss burst hoặc jitter cao. Với realtime media, p95/p99 latency, jitter và late packet có thể quan trọng hơn average bitrate.

### 5.2. Queueing tạo latency và jitter

Khi packet đến nhanh hơn khả năng xử lý/chuyển tiếp, chúng xếp hàng. Độ sâu queue tăng làm latency tăng; nếu độ sâu thay đổi nhanh, interarrival time ở receiver cũng biến động. Khi queue đầy, packet bị drop.

Đây là lý do một đường truyền có thể đồng thời xuất hiện latency cao, jitter cao và packet loss. Tuy nhiên, ba chỉ số không nhất thiết luôn tăng cùng nhau; cần đo riêng.

### 5.3. Loss burst và loss ngẫu nhiên

Hai phép đo có cùng loss rate 1% có thể có tác động khác nhau:

- Random loss: packet mất rải rác, ví dụ một packet trong mỗi 100 packet.
- Burst loss: nhiều packet liên tiếp mất rồi có giai đoạn không mất.

Ứng dụng realtime thường nhạy với burst loss vì nhiều frame hoặc một đoạn audio liên tiếp có thể bị ảnh hưởng. Hãy báo cáo loss theo interval, số packet mất liên tiếp lớn nhất và thời gian phục hồi, không chỉ tỷ lệ trung bình toàn phiên.

## 6. Đo UDP bằng iperf3

### 6.1. Chạy server

Trên máy nhận:

```bash
iperf3 -s
```

Mặc định server chờ client kết nối điều khiển và nhận luồng đo. Kiểm tra firewall cho phép cổng điều khiển và luồng UDP data theo cấu hình iperf3 đang dùng.

### 6.2. Đo UDP ở tốc độ mục tiêu

Trên máy gửi:

```bash
iperf3 -c 192.0.2.60 -u -b 20M -l 1200 -t 30 -i 1
```

Ý nghĩa:

- `-c`: địa chỉ máy chủ đo.
- `-u`: dùng UDP.
- `-b 20M`: tốc độ gửi mục tiêu 20 Mbit/s.
- `-l 1200`: kích thước buffer/datagram payload được yêu cầu cho luồng đo.
- `-t 30`: chạy 30 giây.
- `-i 1`: báo cáo theo interval 1 giây.

Thay địa chỉ, bitrate và kích thước bằng giá trị phù hợp với môi trường được phép. `-b` là tốc độ mục tiêu của sender; kết quả receiver có thể thấp hơn nếu packet bị drop hoặc đường truyền không đáp ứng.

### 6.3. Đo chiều ngược

```bash
iperf3 -c 192.0.2.60 -u -b 20M -l 1200 -t 30 -i 1 -R
```

`-R` yêu cầu server gửi về client, giúp đo chiều ngược. Không giả định hai chiều có cùng chất lượng; route, shaping, Wi-Fi, firewall và tải thiết bị có thể bất đối xứng.

### 6.4. Đọc kết quả

Báo cáo UDP của iperf3 thường có bitrate, số datagram, jitter và lost/total datagrams ở phía nhận. Các trường cụ thể phụ thuộc phiên bản. Hãy xem receiver report và server output để tránh chỉ dựa vào số liệu sender.

Ví dụ diễn giải giả định:

```text
Sender target:       20.0 Mbit/s
Receiver bitrate:    18.7 Mbit/s
Datagrams:           50,000 total
Lost datagrams:      250
Loss ratio:          0.5%
Jitter estimate:     4.2 ms
```

Kết quả cho thấy receiver quan sát thấp hơn tốc độ mục tiêu, có 0,5% datagram bị tính là mất và jitter estimate 4,2 ms theo cách iperf3 đo. Đây chỉ là ví dụ minh họa, không phải ngưỡng chất lượng chung cho mọi ứng dụng.

### 6.5. Tăng tải có kiểm soát

Chạy nhiều mức bitrate và kích thước datagram để tìm điểm bắt đầu tăng loss/jitter. Tăng tải từng bước, giữ thời gian đo đủ dài và dừng khi vượt giới hạn an toàn của môi trường. UDP không tự giảm tốc độ khi mạng tắc nghẽn; sender cần đặt bitrate phù hợp.

`iperf3` là công cụ đo tải, không phải mô hình đầy đủ của ứng dụng thực. Nó không mô phỏng chính xác mọi pattern burst, codec, pacing, packet size distribution hoặc logic deadline của hệ thống production.

## 7. Đo bằng sequence number trong ứng dụng

### 7.1. Header đo tối thiểu

Một datagram đo có thể chứa:

```text
struct MeasurementHeader {
    uint32_t stream_id;
    uint32_t sequence;
    uint64_t send_timestamp_ns;
    uint16_t payload_length;
    uint16_t flags;
}
```

Đây là cấu trúc khái niệm; khi triển khai cần quy định network byte order, căn chỉnh, phiên bản và cách xử lý wrap-around. Không gửi trực tiếp struct native giữa kiến trúc khác nhau mà không serialize rõ ràng.

### 7.2. Receiver cập nhật thống kê

Receiver có thể duy trì theo từng stream:

- `received_unique`: sequence number mới, hợp lệ.
- `duplicate_count`: sequence đã thấy.
- `reordered_count`: sequence đến sau một sequence lớn hơn đã được nhận.
- `missing_pending`: gap chưa hết reorder window.
- `lost_final`: gap còn thiếu sau khi hết thời gian chờ.
- `bytes_received`: tổng payload byte.
- `arrival_interval`: khoảng cách giữa timestamp nhận liên tiếp.

Nếu message đến trễ sau khi đã được tính loss, cần chính sách late arrival: giữ thống kê loss cuối, ghi nhận late recovery riêng hoặc điều chỉnh kết quả trong một cửa sổ hiệu chỉnh. Không nên âm thầm thay đổi lịch sử mà không ghi rõ quy tắc.

### 7.3. Pseudocode phát hiện gap và reorder

```text
on_datagram(stream_id, sequence, payload, arrival_time):
    state = stream_state[stream_id]

    if sequence already seen:
        duplicate_count += 1
        return

    mark sequence as seen
    received_unique += 1
    bytes_received += payload.length

    if sequence is behind highest_sequence:
        reordered_count += 1
    else if sequence > highest_sequence + 1:
        add missing sequence range to pending gaps

    highest_sequence = max_sequence_under_modulo_rules(...)
    expire gaps older than reorder_deadline as lost
```

Pseudocode bỏ qua chi tiết modulo arithmetic và giới hạn bộ nhớ. Trong hệ thống thật, cần giới hạn số sequence được giữ, xác định reorder window, bảo vệ khỏi header không hợp lệ và tránh cấp phát không giới hạn theo sequence do peer gửi.

### 7.4. Tính latency một chiều

Nếu sender ghi timestamp `S_i` và receiver ghi timestamp `R_i`, one-way delay được ước lượng bằng `R_i - S_i` chỉ khi đồng hồ hai máy đồng bộ đủ chính xác và biết sai số. NTP có thể đủ cho một số phép đo vận hành; phép đo chính xác cao có thể cần PTP hoặc phần cứng timestamp.

Nếu không có đồng bộ clock đáng tin cậy, đo round-trip time bằng request/response trên cùng đồng hồ ở một đầu, hoặc chỉ đo interarrival jitter tại receiver. Không trừ timestamp của hai máy không đồng bộ rồi coi kết quả là latency thực.

## 8. Quan sát bằng Wireshark và tcpdump

### 8.1. Wireshark display filter

Một số filter hữu ích:

```text
udp
udp.port == 5004
udp.length > 1200
ip.addr == 192.0.2.60 && udp
```

Thay port, địa chỉ và ngưỡng bằng giá trị của luồng đo. `udp.length` gồm UDP header và payload, nên payload length thường nhỏ hơn 8 byte so với UDP length.

### 8.2. Statistics và I/O Graphs

Trong Wireshark, các mục như Conversations, Endpoints và I/O Graphs giúp xem:

- Số packet theo interval.
- Bytes hoặc bits theo interval.
- Top endpoint và cặp địa chỉ/port trao đổi nhiều dữ liệu.
- Burst, khoảng im lặng và thay đổi tốc độ.
- Phân bố packet size.

Chọn đúng đơn vị và interval. Graph bytes/s không giống packets/s; graph theo toàn bộ capture cũng có thể gộp nhiều luồng không liên quan. Dùng display filter để cô lập luồng cần phân tích.

### 8.3. RTP analysis

Nếu UDP mang RTP, Wireshark có công cụ RTP Stream Analysis để xem sequence number, packet loss, jitter và thống kê stream sau khi Wireshark nhận diện/giải mã được RTP. Chỉ số RTP jitter tuân theo mô hình interarrival jitter; cần hiểu clock rate của payload format.

Nếu payload là UDP protocol tùy biến, Wireshark không thể tự suy ra packet loss chỉ từ UDP header. Cần dissector hoặc sequence number ở payload ứng dụng.

### 8.4. Thu capture bằng tcpdump

```bash
sudo tcpdump -ni eth0 -s 0 -w udp-observation.pcap 'udp and host 192.0.2.60'
```

`-s 0` yêu cầu lưu snaplen đầy đủ theo khả năng công cụ. Chọn interface và filter phù hợp để giảm tải capture. Khi PPS cao, chính capture process hoặc kernel capture buffer cũng có thể drop packet; kiểm tra thống kê cuối phiên của tcpdump và cân nhắc capture ở điểm độc lập.

### 8.5. Capture drop không phải network loss

Nếu tcpdump báo packet dropped by kernel, điều đó có thể nghĩa capture socket không lấy kịp packet. Không được tính các packet thiếu trong file pcap như network loss nếu capture point đã tự drop.

So sánh capture sender/receiver, counter NIC/kernel và sequence number ứng dụng. Nếu receiver application báo thiếu nhưng capture tại receiver thấy datagram đầy đủ, điều tra socket queue, truncation hoặc ứng dụng đọc chậm. Nếu capture tại sender thấy packet phát ra nhưng capture tại receiver không thấy, tiếp tục khoanh vùng đường truyền hoặc điểm capture.

## 9. Counter hệ điều hành và socket

### 9.1. Linux: UDP MIB counters

```bash
nstat -az | grep -E 'Udp(In|Out|Rcvbuf|Sndbuf|InErrors)'
netstat -su
```

Các counter thường gặp, tùy kernel:

- `UdpInDatagrams`: datagram UDP được giao cho ứng dụng/socket.
- `UdpOutDatagrams`: datagram UDP được gửi từ host.
- `UdpInErrors`: lỗi nhận UDP tổng hợp.
- `UdpRcvbufErrors`: datagram bị drop do receive buffer/socket queue không đủ.
- `UdpSndbufErrors`: lỗi liên quan send buffer hoặc tài nguyên gửi.
- `UdpInCsumErrors`: lỗi checksum UDP được phát hiện.

Counter MIB là số tích lũy và có thể khác theo phiên bản kernel. Ghi lại giá trị đầu/cuối để tính delta. Một counter tăng không nhất thiết chỉ ra packet loss trên đường truyền; ví dụ `UdpRcvbufErrors` gợi ý drop ở receive buffer phía host.

### 9.2. Xem socket memory và queue

```bash
ss -u -a -m
```

Lệnh có thể hiển thị socket UDP và thông tin bộ nhớ/queue theo kernel/iproute2. Kiểm tra socket nào có receive memory tăng, queue lớn hoặc trạng thái bất thường. Cách hiển thị không giống nhau trên mọi phiên bản.

`SO_RCVBUF` điều chỉnh kernel receive buffer, không phải kích thước buffer của từng lần `recvfrom()`. Tăng receive buffer có thể hấp thụ burst nhưng không sửa ứng dụng đọc quá chậm kéo dài; nó cũng làm tăng memory footprint khi có nhiều socket.

### 9.3. NIC và interface counters

```bash
ip -s link show dev eth0
ethtool -S eth0
```

`ip -s link` cho số packet/byte/error/drop ở interface. `ethtool -S` cung cấp counter chi tiết theo driver/NIC, có thể gồm RX missed, no-buffer, queue drop hoặc lỗi phần cứng. Tên counter phụ thuộc vendor/driver.

Nếu NIC drop tăng nhưng `UdpRcvbufErrors` không tăng tương ứng, packet có thể bị mất trước khi đến UDP socket. Nếu socket receive errors tăng trong khi NIC counters ổn định, điều tra kernel queue và tốc độ ứng dụng đọc.

### 9.4. Windows

PowerShell:

```powershell
Get-NetAdapterStatistics
Get-NetUDPEndpoint
netstat -s -p udp
```

Các lệnh giúp xem thống kê adapter, endpoint UDP và counter giao thức. Mức chi tiết phụ thuộc phiên bản Windows và driver. Đối chiếu counter hệ điều hành với log ứng dụng có sequence number; counter adapter không thay thế phép đo end-to-end.

## 10. Jitter buffer và deadline của ứng dụng realtime

### 10.1. Jitter buffer làm gì?

Ứng dụng voice/video thường dùng jitter buffer để giữ packet trong một khoảng ngắn, sắp xếp theo sequence/timestamp rồi phát theo timeline. Buffer hấp thụ biến động thời gian đến và packet reorder.

Buffer quá nhỏ có thể làm packet đến hơi trễ bị loại dù packet không mất trên mạng. Buffer quá lớn làm tăng latency tương tác. Cần chọn kích thước theo đặc điểm codec, packetization interval, jitter distribution và độ trễ ứng dụng chấp nhận được.

### 10.2. Late packet khác lost packet

Một packet có thể đến sau thời điểm ứng dụng cần phát. Ở tầng mạng, packet đã đến; ở tầng ứng dụng, nó đã quá deadline và có thể bị loại. Báo cáo nên phân biệt:

- Network loss: sequence không được nhận trong thời hạn đo/reorder policy.
- Late arrival: packet đến sau deadline playback/processing.
- Reordering: packet đến không theo sequence order nhưng vẫn còn trong cửa sổ chờ.
- Duplicate: cùng sequence được nhận nhiều lần.

Với media realtime, late loss có thể quan trọng hơn việc packet cuối cùng có đến hay không.

### 10.3. Chọn buffer theo percentile

Không nên đặt jitter buffer chỉ theo jitter trung bình. Nếu p95 delay variation là 18 ms nhưng p99 là 70 ms, buffer 20 ms sẽ xử lý phần lớn packet nhưng vẫn có late packet trong tail. Chọn buffer cần cân bằng độ trễ và tỷ lệ packet đến kịp deadline.

Theo dõi p50/p95/p99 interarrival variation, late packet ratio và end-to-end latency trong cùng workload. Không có một ngưỡng jitter phù hợp cho mọi codec, mạng và trải nghiệm người dùng.

## 11. Quy trình đo và khoanh vùng

Khi một luồng UDP có bitrate thấp, loss cao hoặc jitter bất thường:

1. Xác định stream ID/tuple, hướng truyền, packet size, bitrate mục tiêu và interval.
2. Đo sender datagrams/bytes và receiver unique datagrams/bytes trong cùng cửa sổ session.
3. Nếu cần loss end-to-end, dùng sequence number hoặc công cụ đo có sequence tracking; xử lý reorder và late arrival rõ ràng.
4. Đo jitter tại receiver, ghi rõ thuật toán, clock rate và đơn vị.
5. Chạy `iperf3 -u` với tải tăng từng bước để xác định điểm bắt đầu xuất hiện loss/jitter.
6. Thu capture ở sender và receiver; kiểm tra capture drop trước khi kết luận network loss.
7. Đọc `UdpRcvbufErrors`, NIC RX drops, interface counters và socket memory để tìm drop trong host.
8. Kiểm tra CPU, PPS, worker queue và tốc độ ứng dụng gọi `recvfrom()`.
9. Kiểm tra Wi-Fi signal/retry, switch/router queue, QoS, shaping, firewall và đường đi nếu packet mất giữa hai điểm capture.
10. Lặp lại cùng phép đo sau mỗi thay đổi và so sánh throughput, loss, jitter, latency p95/p99 cùng CPU.

### 11.1. Bảng định hướng nguyên nhân

| Quan sát | Nơi cần kiểm tra trước |
|---|---|
| Sender count cao, receiver count thấp; sender capture có packet, receiver capture không có | Đường truyền, switch/router, wireless, firewall hoặc điểm capture trung gian. |
| Receiver capture thấy packet nhưng app sequence counter thiếu | NIC/driver/kernel/socket queue, filter, truncation hoặc ứng dụng đọc/parsing. |
| `UdpRcvbufErrors` tăng | Socket receive buffer/queue và tốc độ đọc của ứng dụng. |
| NIC RX missed/drop tăng | RX ring, driver, IRQ/softirq, RSS và CPU packet processing. |
| Loss thấp nhưng jitter cao | Queueing, scheduling, wireless contention, route variation hoặc burst sender. |
| Average bitrate đạt nhưng p99 jitter/loss burst xấu | Interval ngắn, queue depth, burst pattern và deadline ứng dụng. |
| Sender bitrate thực tế thấp hơn mục tiêu | Sender pacing, CPU, send buffer, qdisc hoặc giới hạn công cụ. |
| Capture báo kernel drops | Capture host không đủ nhanh; không dùng pcap đó làm ground truth loss. |

## 12. Thiết kế dashboard và báo cáo

Một dashboard cho mỗi luồng UDP nên có:

- Sent/received datagrams và payload bytes.
- Send/receive bitrate và PPS theo interval.
- Loss count, loss ratio và burst loss length.
- Duplicate, reordering và late packet count.
- Jitter estimate cùng định nghĩa/clock rate.
- Latency p50/p95/p99 nếu phép đo clock hợp lệ.
- Datagram size histogram.
- Socket/NIC drop counters và capture drop counters.
- CPU per-core/softirq, queue depth và thời gian xử lý ứng dụng.

Gắn nhãn dashboard với phiên bản ứng dụng, vị trí receiver, interface, đường mạng, packet size và cấu hình QoS. Khi chỉ hiển thị “UDP loss 1%” mà không ghi cách đo, cửa sổ đo và điểm quan sát, kết quả khó so sánh và dễ dẫn đến chẩn đoán sai.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `sendto()` thành công nghĩa peer đã nhận datagram | Nó chỉ xác nhận thao tác gửi ở phía local theo API; UDP không có ACK transport. |
| UDP tự có sequence number để tính loss | Muốn phát hiện loss/reorder ở ứng dụng, cần sequence number hoặc giao thức như RTP. |
| Loss ratio chỉ cần lấy sender count trừ receiver count ngay lập tức | Cần session/window thống nhất và reorder timeout để tránh tính packet đến trễ thành loss. |
| Reordering là packet loss | Packet có thể đến sai thứ tự nhưng vẫn đầy đủ. |
| Jitter và latency là một | Latency là độ trễ; jitter là mức biến động delay/interarrival theo định nghĩa đo. |
| Jitter average mô tả đầy đủ chất lượng realtime | Cần xem phân bố, percentile, burst và late packet. |
| Bitrate cao nghĩa packet processing không nghẽn | PPS cao với packet nhỏ có thể bão hòa CPU/NIC trước khi đạt line rate. |
| `UdpRcvbufErrors` là packet bị mất trên Internet | Đây là dấu hiệu drop ở receive buffer phía host, không định vị loss trên đường truyền. |
| Packet thiếu trong pcap luôn là network loss | Capture socket/kernel cũng có thể drop packet. |
| Tăng `SO_RCVBUF` giải quyết mọi loss | Nó có thể hấp thụ burst nhưng không sửa NIC drop, đường truyền loss hoặc ứng dụng xử lý chậm kéo dài. |
| RTP jitter và mọi công cụ jitter có cùng công thức | Cần ghi rõ thuật toán, clock rate và đơn vị của từng công cụ. |

## 14. Tự kiểm tra

**Tình huống 1:** Receiver ghi nhận 24.000.000 byte payload trong 8 giây. Bitrate payload trung bình là bao nhiêu?

**Gợi ý:** `8 × 24.000.000 / 8 = 24.000.000 bit/s`, tương đương 24 Mbit/s.

**Tình huống 2:** Sender gửi 200.000 sequence number duy nhất; receiver nhận 199.000 sequence duy nhất sau khi hết reorder window. Loss ratio là bao nhiêu?

**Gợi ý:** `(200.000 - 199.000) / 200.000 × 100% = 0,5%`.

**Tình huống 3:** Receiver thấy sequence `10, 12, 11, 13`. Có packet loss không?

**Gợi ý:** Không có loss cuối cùng trong chuỗi này; packet 12 đến trước 11 nên đây là reordering.

**Tình huống 4:** Jitter RTP estimate là 80 timestamp units với clock rate 8 kHz. Quy đổi sang milliseconds thế nào?

**Gợi ý:** `80 / 8000` giây = 0,01 giây = 10 ms.

**Tình huống 5:** `UdpRcvbufErrors` tăng cùng lúc ứng dụng nhận ít datagram hơn sender. Nên điều tra ở đâu?

**Gợi ý:** Kiểm tra socket receive buffer/queue, tốc độ ứng dụng đọc, worker backlog và memory pressure trước khi kết luận packet mất trên đường truyền.

**Tình huống 6:** Receiver capture thấy đủ packet nhưng ứng dụng báo sequence gap. Những nguyên nhân nào có thể xảy ra?

**Gợi ý:** Packet có thể bị drop sau capture point ở NIC/driver/kernel/socket queue, bị truncation, bị filter hoặc parser loại bỏ. Đối chiếu socket/NIC counters và log ứng dụng.

## Kết luận

UDP không tự cung cấp ACK hay sequence number, nên phép đo loss và thứ tự cần dựa vào sequence tracking ở tầng ứng dụng hoặc công cụ chuyên dụng. Tính bitrate từ byte và thời gian, tính PPS từ số datagram và interval, còn jitter phải được báo cáo cùng thuật toán và đơn vị. Với RTP, interarrival jitter là ước lượng làm mượt từ biến thiên transit time; với protocol khác, cần nêu rõ cách tính. Để tìm nguyên nhân, đối chiếu sender/receiver counts, packet capture, capture drops, UDP MIB counters, NIC drops, socket queue và tốc độ ứng dụng đọc. Một báo cáo tốt luôn tách network loss, host queue drop, truncation, reordering và late packet, đồng thời giữ nguyên workload và interval khi so sánh trước/sau.
