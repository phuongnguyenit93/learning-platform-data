# Đo kết quả có kiểm soát và tránh nhầm lẫn do công cụ

Một bài kiểm thử TCP/UDP chỉ có ý nghĩa khi biết rõ đang đo đại lượng nào, ở đâu, trong điều kiện nào và công cụ đã quan sát phần nào của đường truyền. Một con số throughput cao không tự động chứng minh ứng dụng nhanh; một dòng retransmission không tự động chứng minh mạng làm mất packet; một UDP send thành công cũng không chứng minh receiver đã nhận datagram.

Đo có kiểm soát nghĩa là xác định giả thuyết, cố định các biến quan trọng, ghi lại cấu hình, chạy thử đủ lâu và lặp lại để xem kết quả có ổn định không. Cần phân biệt thông lượng, goodput, RTT, latency, jitter, loss, retransmission và giới hạn tài nguyên ở sender/receiver. Cũng cần hiểu cách công cụ tạo traffic và cách điểm capture, checksum offload, segmentation offload hoặc bộ lọc có thể làm kết quả hiển thị khác với packet thực tế trên dây.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, chương **Kiểm thử truyền tải**. Nội dung hướng dẫn thiết kế phép đo TCP/UDP có thể tái lập, đọc kết quả bằng iperf3 và công cụ hệ điều hành, đồng thời tránh các kết luận sai do cấu hình hoặc cách quan sát.

## Mục tiêu

Sau bài học, bạn có thể:

- Chọn đúng chỉ số cần đo: throughput, goodput, latency, RTT, jitter, loss hoặc retransmission.
- Thiết lập phép thử TCP và UDP có cùng điều kiện so sánh.
- Dùng iperf3 để đo throughput TCP và tốc độ gửi, loss, jitter của UDP.
- Kiểm soát chiều truyền, thời lượng, số stream, kích thước datagram và bitrate mục tiêu.
- Phân biệt giới hạn mạng với giới hạn CPU, NIC, socket buffer hoặc ứng dụng.
- Hiểu vì sao ping, traceroute, packet capture và benchmark ứng dụng có thể cho kết quả khác nhau.
- Nhận biết ảnh hưởng của TSO/GSO/GRO/LRO và checksum offload đến capture.
- Lặp lại phép đo, lưu cấu hình và báo cáo kết quả có thể tái lập.

## 1. Xác định câu hỏi trước khi đo

Trước khi chạy công cụ, hãy viết rõ câu hỏi mà phép thử cần trả lời. Ví dụ:

- Một TCP flow có thể chuyển được bao nhiêu dữ liệu hữu ích mỗi giây?
- UDP có thể nhận ổn định ở bitrate nào trước khi loss tăng?
- RTT tăng bao nhiêu khi đường truyền đang tải?
- Receiver có đủ CPU và receive buffer để xử lý packet rate không?
- Khác biệt giữa hai interface có đến từ MTU, Wi-Fi, route hay ứng dụng?
- Một thay đổi cấu hình có cải thiện kết quả lặp lại được không?

Không nên gộp tất cả câu hỏi vào một lần đo. Throughput, latency và packet loss có thể thay đổi theo cách khác nhau. Một bài test chỉ đo một vài chỉ số phù hợp với giả thuyết sẽ dễ diễn giải hơn.

### Phân biệt benchmark mạng và benchmark ứng dụng

Benchmark mạng tổng hợp thường dùng công cụ như iperf3 để tạo TCP stream hoặc UDP datagram giữa hai endpoint. Nó giúp đo năng lực của đường truyền và stack mạng trong một cấu hình nhất định.

Benchmark ứng dụng đo toàn bộ đường đi của request: framing, mã hóa, xác thực, parser, queue, database và xử lý nghiệp vụ. Ứng dụng có thể chậm dù iperf3 cho throughput cao, hoặc iperf3 có thể thấp vì một giới hạn không xuất hiện trong workload thật.

Dùng benchmark mạng để khoanh vùng tầng vận chuyển; dùng workload ứng dụng đại diện để xác nhận trải nghiệm thực tế.

## 2. Các chỉ số cần phân biệt

### Throughput

Throughput là lượng dữ liệu được chuyển qua một điểm trong một khoảng thời gian. Trong báo cáo mạng, thường dùng bit/s, kbit/s, Mbit/s hoặc Gbit/s.

Cần ghi rõ throughput được đo ở sender hay receiver. Số byte sender đưa vào socket có thể lớn hơn số byte receiver nhận được nếu có mất dữ liệu, retransmission hoặc khác biệt cách tính.

### Goodput

Goodput là tốc độ dữ liệu hữu ích của ứng dụng, thường không tính header giao thức, retransmission hoặc dữ liệu điều khiển. Hai phép đo cùng throughput có thể có goodput khác nhau nếu overhead hoặc retransmission khác nhau.

Khi đánh giá ứng dụng, goodput thường gần với câu hỏi “mỗi giây nhận được bao nhiêu dữ liệu có ích?”.

### Latency và RTT

Latency là thời gian để một sự kiện dữ liệu đi từ điểm này đến điểm khác. One-way latency cần đồng hồ hai đầu được đồng bộ đủ chính xác và timestamp phù hợp.

RTT (Round-Trip Time) là thời gian một probe đi đến peer và phản hồi quay lại. Ping thường đo RTT ICMP; con số này không đồng nghĩa latency của request TCP/UDP hoặc ứng dụng.

### Jitter

Jitter mô tả sự biến thiên độ trễ giữa các packet hoặc mẫu đo. Trong thực tế, công cụ có thể dùng định nghĩa và cách tính riêng. Khi báo cáo, ghi rõ công cụ và trường jitter đang đọc.

Jitter quan trọng với voice, video, game và telemetry thời gian thực, nơi độ trễ không ổn định có thể gây trải nghiệm kém dù throughput trung bình đủ cao.

### Packet loss

Packet loss là tỷ lệ packet gửi đi nhưng không được quan sát ở điểm nhận đã chọn. Trong UDP benchmark, công cụ có thể gắn sequence number và ước lượng datagram bị mất dựa trên packet nhận được.

Nếu receiver host bị quá tải, packet có thể đến NIC nhưng bị drop trong kernel hoặc receive queue. Vì vậy, loss do ứng dụng đo không tự động chứng minh router hoặc link đã làm mất packet.

### TCP retransmission

TCP retransmission là hoạt động gửi lại dữ liệu khi TCP không nhận được xác nhận như mong đợi hoặc cần phục hồi theo cơ chế loss recovery. Số retransmission không bằng số packet mất thực tế: reordering, ACK loss, capture drop hoặc heuristic của analyzer có thể ảnh hưởng cách quan sát.

Hãy đối chiếu retransmission với RTT, congestion window nếu có, interface counters và capture ở hai đầu.

### Bảng tóm tắt

| Chỉ số | Câu hỏi trả lời | Cạm bẫy thường gặp |
|---|---|---|
| Throughput | Bao nhiêu bit/byte mỗi giây đi qua điểm đo? | Nhầm sender với receiver, bit với byte |
| Goodput | Bao nhiêu dữ liệu hữu ích đến ứng dụng? | Không tính overhead hoặc retry |
| RTT | Một probe đi-về mất bao lâu? | Dùng ICMP RTT để đại diện app latency |
| One-way latency | Một chiều mất bao lâu? | Đồng hồ hai đầu lệch nhau |
| Jitter | Độ trễ biến thiên thế nào? | Không ghi rõ định nghĩa công cụ |
| UDP loss | Bao nhiêu datagram không được nhận? | Nhầm host drop với network drop |
| TCP retransmission | TCP phải phục hồi dữ liệu bao nhiêu? | Coi mọi retransmission là packet loss trên dây |
| CPU/queue drops | Endpoint có xử lý kịp không? | Quy lỗi cho network khi host đã quá tải |

## 3. Thiết kế phép đo công bằng

Một phép đo so sánh cần cố định hoặc ghi lại các biến sau:

- Hai endpoint và địa chỉ IP thực tế.
- Interface, route, VLAN, tunnel và đường truyền.
- IP version: IPv4 hoặc IPv6.
- Protocol: TCP hay UDP.
- Chiều truyền: client-to-server hay reverse.
- Thời lượng, thời gian warm-up và số lần lặp.
- Số stream song song.
- Kích thước payload/datagram.
- UDP target bitrate.
- Phiên bản công cụ và hệ điều hành.
- CPU, NIC, socket buffer và offload settings.
- Thời điểm đo, tải nền và các thay đổi cấu hình.

### Thay đổi từng biến

Nếu đồng thời thay số stream, kích thước payload, MTU và buffer, bạn sẽ khó biết biến nào tạo ra khác biệt.

Quy trình nên là:

1. Chạy baseline với cấu hình đã ghi.
2. Thay đúng một biến.
3. Lặp lại cùng thời lượng và chiều truyền.
4. So sánh nhiều lần chạy.
5. Khôi phục baseline trước khi thử biến tiếp theo.

### Lặp lại và báo cáo độ phân tán

Một lần chạy có thể bị ảnh hưởng bởi CPU scheduling, background traffic, cache, thermal throttling hoặc burst ngẫu nhiên. Chạy nhiều lần độc lập và báo cáo median cùng min/max hoặc percentile phù hợp.

Với latency, p50/p95/p99 thường hữu ích hơn chỉ có trung bình. Với throughput, báo cáo từng run và khoảng biến thiên để tránh chọn riêng lần chạy đẹp nhất.

### Warm-up và thời lượng

Một số hệ thống cần thời gian để đạt trạng thái ổn định: TCP congestion control tăng cửa sổ, cache nóng lên, CPU frequency thay đổi hoặc buffer được lấp đầy.

Tách giai đoạn warm-up khỏi khoảng lấy số liệu nếu công cụ hỗ trợ. Thời lượng quá ngắn dễ đo burst; thời lượng quá dài có thể làm phép thử ảnh hưởng workload khác. Chọn thời lượng theo câu hỏi và ghi lại.

## 4. Dùng iperf3 để đo TCP

iperf3 tạo traffic giữa client và server để đo hiệu năng transport. Nó không thay thế benchmark ứng dụng, nhưng hữu ích để xác định giới hạn đường truyền trong điều kiện thử nghiệm.

### Khởi động server

Trên máy nhận:

~~~bash
iperf3 -s
~~~

Mặc định iperf3 dùng port điều khiển TCP 5201, trừ khi được cấu hình khác. Kiểm tra firewall và đảm bảo client có thể kết nối đến server.

### Đo một TCP stream

Trên client:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1
~~~

Các tham số:

- -c: địa chỉ server.
- -t 30: chạy trong 30 giây.
- -i 1: in báo cáo theo khoảng một giây.

Địa chỉ 192.0.2.20 thuộc dải dành cho tài liệu; thay bằng server trong môi trường kiểm thử được phép.

Kết quả thường có báo cáo theo interval và tổng kết ở sender/receiver. Dùng báo cáo receiver để hiểu lượng dữ liệu đã đến phía nhận; xem sender, retransmissions và các chỉ số khác để hiểu hoạt động truyền.

### Đo chiều ngược lại

Dùng reverse mode:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1 -R
~~~

Chiều truyền có thể cho kết quả khác do route bất đối xứng, NIC, Wi-Fi, shaping, firewall, CPU hoặc giới hạn của một endpoint. Đo cả hai chiều nếu dịch vụ thực tế truyền dữ liệu hai chiều.

### Đo nhiều stream song song

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1 -P 4
~~~

-P 4 tạo bốn stream song song. Nhiều stream có thể tận dụng nhiều queue/CPU hoặc vượt giới hạn của một flow đơn lẻ, nhưng tổng throughput cao hơn không chứng minh một kết nối ứng dụng đơn sẽ đạt cùng kết quả.

Báo cáo rõ số stream. Không so sánh một TCP stream với bốn stream như thể cấu hình giống nhau.

### Bỏ qua giai đoạn đầu

Một số phiên bản iperf3 hỗ trợ tùy chọn omit để bỏ qua vài giây đầu khỏi thống kê:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -O 3
~~~

Kiểm tra phiên bản và trợ giúp của công cụ trước khi dùng tùy chọn này. Nếu dùng warm-up, ghi lại thời lượng bị bỏ qua.

## 5. Dùng iperf3 để đo UDP

UDP test khác TCP test: sender đặt bitrate mục tiêu và gửi datagram; receiver báo lượng nhận, loss và jitter theo khả năng của công cụ.

### Chạy UDP ở bitrate mục tiêu

~~~bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -i 1
~~~

Ý nghĩa:

- -u: dùng UDP data traffic.
- -b 20M: bitrate mục tiêu 20 Mbit/s.
- -l 1200: kích thước datagram theo đơn vị byte của công cụ.
- -t 30: chạy 30 giây.
- -i 1: báo cáo theo interval một giây.

Kích thước 1200 byte chỉ là ví dụ để tạo datagram tương đối gọn trên nhiều đường đi; không phải giới hạn phổ quát. Chọn payload theo PMTU và protocol thật. Kiểm tra trợ giúp iperf3 của phiên bản đang cài vì cách diễn giải đơn vị và mặc định có thể khác giữa bản phát hành.

Nếu không chỉ định bitrate, iperf3 có mặc định riêng cho UDP; không dựa vào mặc định khi so sánh. Luôn đặt -b rõ ràng và ghi lại.

### Đọc kết quả UDP

Chú ý:

- Bitrate sender cố gắng phát.
- Bitrate receiver thực sự nhận.
- Datagram lost/total và loss percentage.
- Jitter do công cụ tính.
- Datagram length.
- Interval có loss tăng hoặc jitter tăng.

Nếu sender phát 20 Mbit/s nhưng receiver chỉ nhận 17 Mbit/s, phần chênh lệch cần được điều tra. Nó có thể đến từ network loss, receive queue drops, CPU bottleneck, shaping hoặc capture/reporting limitations.

### UDP reverse mode

Có thể đo chiều ngược lại bằng:

~~~bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -R
~~~

Kiểm tra output để xác định endpoint nào đang phát và endpoint nào đang nhận. Ghi rõ chiều truyền trong báo cáo.

### UDP test vẫn có TCP control connection

iperf3 cần một kết nối điều khiển TCP để thiết lập và điều phối bài test, kể cả khi data traffic đang được gửi bằng UDP. Vì vậy, packet capture trong một UDP test có thể thấy cả TCP control traffic và UDP data traffic.

Đừng kết luận phép thử đã chạy TCP data chỉ vì capture thấy TCP port điều khiển. Hãy phân biệt control channel với data channel.

## 6. Chọn bitrate và kích thước UDP phù hợp

UDP sender có thể cố phát nhanh hơn khả năng của receiver hoặc đường truyền. Khi đó loss tăng là kết quả có thể dự đoán, không nhất thiết là lỗi của công cụ.

### Tăng bitrate theo từng nấc

Ví dụ kế hoạch:

| Run | Target bitrate | Mục đích |
|---|---:|---|
| 1 | 5 Mbit/s | Xác nhận đường cơ sở |
| 2 | 10 Mbit/s | Quan sát thay đổi |
| 3 | 20 Mbit/s | Kiểm tra mức tải cao hơn |
| 4 | 30 Mbit/s | Tìm vùng loss/jitter bắt đầu tăng |

Đây chỉ là ví dụ; chọn các mức phù hợp với năng lực mạng và giới hạn được phép. Không bắt đầu bằng mức tải cao trên mạng production hoặc mạng dùng chung.

### Kích thước datagram

Kích thước datagram ảnh hưởng packet rate và overhead:

- Datagram nhỏ: nhiều packet hơn cho cùng bitrate, tăng chi phí per-packet ở CPU/NIC.
- Datagram lớn: ít packet hơn, nhưng có nguy cơ vượt PMTU và bị fragmentation hoặc drop.
- Kích thước ứng dụng: có thể nhỏ hơn UDP payload do header ứng dụng.

Nếu thay đổi datagram length, giữ bitrate mục tiêu và thời lượng cố định để quan sát riêng tác động của packet rate và kích thước.

### Tính packet rate gần đúng

Nếu bitrate là R bit/s và mỗi UDP payload có L byte, packet rate payload gần đúng:

\[
\text{packets/s} \approx \frac{R}{8L}
\]

Ví dụ, 8 Mbit/s với payload 1000 byte tương đương khoảng 1000 datagram mỗi giây, chưa tính overhead và các khác biệt cách công cụ tính bitrate.

Cùng bitrate nhưng payload nhỏ hơn tạo packet rate cao hơn, có thể làm CPU/interrupt/queue trở thành bottleneck trước khi link bão hòa.

## 7. Đo latency và RTT đúng cách

### Ping đo gì?

Ping thường gửi ICMP Echo Request và đo thời gian đến khi nhận Echo Reply. Đây là RTT của probe ICMP tại điểm đo.

Ping hữu ích để:

- Xác nhận một endpoint có phản hồi ICMP.
- Theo dõi RTT và biến động theo thời gian.
- Phát hiện một số dạng loss hoặc thay đổi route.

Ping không trực tiếp đo:

- TCP handshake time.
- Thời gian một UDP request được ứng dụng xử lý.
- Latency của API hoặc database.
- Khả năng receiver đọc và xử lý datagram.

ICMP có thể bị rate-limit hoặc ưu tiên khác traffic ứng dụng. Một host có thể xử lý TCP/UDP bình thường dù ping không phản hồi, hoặc ping tốt trong khi ứng dụng vẫn chậm.

### Đo application RTT

Nếu cần đo latency request/response, thêm timestamp hoặc request ID ở tầng ứng dụng:

1. Sender ghi thời điểm trước khi gửi request.
2. Receiver nhận và xử lý request.
3. Receiver gửi response/ACK theo định nghĩa.
4. Sender ghi thời điểm nhận response.
5. Tính elapsed time bằng monotonic clock của sender.

Đây là application RTT. Nó bao gồm cả thời gian xử lý receiver và đường về, không phải one-way network latency thuần túy.

### One-way latency và đồng bộ đồng hồ

Để đo one-way latency bằng timestamp sender/receiver, hai đồng hồ cần được đồng bộ và biết sai số. NTP có thể đủ cho một số phép đo thô; yêu cầu chính xác cao thường cần PTP hoặc hệ thống timestamp phần cứng phù hợp.

Nếu đồng hồ lệch 5 ms, kết quả one-way latency có thể sai tương ứng. Không trừ hai timestamp từ hai máy mà không biết clock offset và uncertainty.

## 8. Đo TCP và UDP trong điều kiện tương đương

TCP và UDP có semantics khác nhau, nên không thể chỉ chạy một lệnh mỗi loại rồi so sánh một con số.

Một phép so sánh có kiểm soát cần:

- Cùng hai endpoint và cùng đường truyền.
- Cùng IP version.
- Cùng chiều truyền.
- Cùng khoảng thời gian đo.
- Ghi rõ số TCP stream và UDP stream.
- Ghi kích thước TCP write block/UDP datagram nếu cấu hình.
- Chọn bitrate UDP hợp lý, không giả định UDP tự thích nghi như TCP.
- Đo receiver goodput, loss/jitter và tài nguyên endpoint.
- Chạy các phép thử trong điều kiện tải nền tương đương.

### TCP tự điều chỉnh theo congestion

TCP congestion control điều chỉnh tốc độ gửi theo feedback của mạng. Throughput TCP là kết quả của congestion control, RTT, receive window, loss, buffer và năng lực endpoint.

### UDP giữ bitrate theo cấu hình thử

UDP không có congestion control tích hợp. Nếu sender được cấu hình 50 Mbit/s, nó cố gắng phát theo mục tiêu đó trong giới hạn công cụ và hệ thống. Receiver có thể nhận ít hơn vì loss hoặc drop ở host.

Vì vậy, so sánh TCP throughput với UDP target bitrate không công bằng. So sánh TCP achieved throughput với UDP receiver throughput, đồng thời báo cáo UDP loss/jitter và target bitrate.

## 9. Tìm bottleneck ở sender hoặc receiver

Một bài test mạng có thể bị giới hạn bởi CPU hoặc hệ điều hành trước khi băng thông vật lý bão hòa.

### CPU

Kiểm tra:

- Một core có đạt 100% không?
- Sender hay receiver là phía bận?
- Encryption/compression có nằm trong đường test không?
- Packet rate có cao do datagram nhỏ không?
- Có context switching hoặc softirq tăng không?

Một TCP stream có thể bị giới hạn bởi một core hoặc một queue. Dùng nhiều stream có thể tăng throughput nhưng cũng thay đổi workload.

### NIC và interface counters

Trên Linux:

~~~bash
ip -s link show dev eth0
sudo ethtool -S eth0
~~~

Tìm RX/TX errors, drops, missed packets, queue drops và driver counters. Tên counter khác nhau theo NIC/driver.

### Socket và UDP counters

Trên Linux:

~~~bash
sudo ss -tuna -m
netstat -su
nstat -az
~~~

Dùng các lệnh này để xem socket state, memory/queue và thống kê TCP/UDP. Counter tích lũy từ lúc boot hoặc lần reset trước; lấy mẫu trước/sau test hoặc so sánh delta, không đọc một giá trị tổng rồi gán toàn bộ cho phép thử vừa chạy.

### TCP retransmission và congestion

Quan sát retransmission, RTT và socket state. Một mức retransmission nhỏ có thể xuất hiện trong một số môi trường; điều quan trọng là xu hướng, tỷ lệ, tác động đến goodput và thời điểm tăng.

Nếu retransmission tăng cùng lúc throughput giảm và RTT tăng, có thể có congestion hoặc loss. Nhưng cần kiểm tra capture completeness, reordering và host counters trước khi quy lỗi cho link.

## 10. Tránh nhầm lẫn do packet capture và offload

Packet capture là quan sát tại một điểm trong đường xử lý. Bản capture trên host không nhất thiết giống từng frame đã rời NIC.

### Checksum offload

Với TX checksum offload, kernel có thể giao packet cho NIC với checksum chưa hoàn tất. Capture trước NIC có thể hiển thị checksum sai giả. Đối chiếu capture ở receiver hoặc TAP/SPAN trước khi kết luận packet trên dây bị hỏng.

### TSO/GSO

TSO/GSO cho phép host giao buffer lớn để NIC hoặc kernel chia thành segment. Capture trước segmentation có thể thấy packet lớn hơn MTU thông thường. Đây không nhất thiết là frame thực tế trên dây.

### GRO/LRO

GRO/LRO gộp packet nhận tương thích. Capture ở một số điểm có thể hiển thị đơn vị lớn hơn packet đã đi qua đường truyền.

### Capture drops

tcpdump có thể báo packet dropped by kernel khi kết thúc capture. Đây là packet capture process không kịp giữ mọi packet tại điểm quan sát; nó không trực tiếp cho biết mạng đã làm mất đúng số packet đó.

Khi capture drops tăng:

- Giảm phạm vi capture hoặc dùng capture filter phù hợp.
- Tăng năng lực máy capture nếu cần.
- Ghi lại snaplen và buffer.
- Tránh chạy nhiều analyzer nặng cùng lúc.
- Đối chiếu counter NIC/kernel và capture ở endpoint còn lại.

Không dùng một file capture bị drop nhiều packet để kết luận chính xác tỷ lệ network loss.

## 11. Loopback, LAN, Wi-Fi và đường Internet không tương đương

### Loopback

Loopback giúp kiểm tra code, socket và parser mà không đi qua NIC vật lý hoặc router. Nó không mô phỏng latency, MTU, congestion hay packet loss của mạng thật.

### LAN có dây

Kết quả phụ thuộc NIC, switch, duplex, speed, VLAN, queue, driver và cấu hình offload. Kiểm tra negotiated link speed và interface counters trước khi kết luận.

### Wi-Fi

Wi-Fi có contention, retransmission ở link layer, rate adaptation, roaming và biến thiên tín hiệu. Link rate hiển thị không phải goodput ứng dụng. Đo trong cùng vị trí, channel và mức tải nền để so sánh.

### VPN và tunnel

Encapsulation làm tăng overhead và có thể giảm MTU hiệu dụng. Route, crypto CPU, tunnel gateway và policy cũng ảnh hưởng throughput/latency. Ghi rõ test chạy trong tunnel hay ngoài tunnel.

### Internet

Đường Internet có thể thay đổi route, congestion và peering theo thời gian. Một lần đo không đại diện cho mọi thời điểm. Lặp lại ở nhiều khung thời gian và lưu endpoint/path metadata.

## 12. Tránh các lỗi đơn vị và cách đọc báo cáo

### Bit và byte

1 byte = 8 bit. Mbit/s và MB/s khác nhau theo hệ số 8, chưa kể overhead và cách làm tròn.

Ví dụ 80 Mbit/s tương đương tối đa khoảng 10 MB/s theo phép chia đơn giản, trước khi trừ overhead. Đừng so một báo cáo Mbit/s với tốc độ file copy MB/s mà không đổi đơn vị.

### Decimal và binary

Mbit/s thường dùng bội số 10; MiB/s dùng bội số 2. Kiểm tra công cụ đang báo đơn vị nào.

### Sender và receiver

Với TCP, sender bytes và receiver bytes có thể khác vì retransmission hoặc cách thống kê. Với UDP, target bitrate sender không phải bitrate receiver. Ghi rõ trường số liệu lấy từ endpoint nào.

### Per-stream và aggregate

Một báo cáo tổng bốn stream không thể so trực tiếp với tốc độ của một stream. Nếu ứng dụng chỉ có một flow, aggregate nhiều stream có thể đánh giá quá cao khả năng của workload thật.

### Interval và average

Average toàn bài test có thể che các đợt throughput giảm, jitter tăng hoặc loss burst. Xem interval để nhận biết biến động và báo cáo cả tổng kết lẫn phân bố theo thời gian.

## 13. Công cụ khác và giới hạn diễn giải

| Công cụ | Dùng để | Không nên suy diễn |
|---|---|---|
| iperf3 | Throughput TCP, UDP rate/loss/jitter | Hiệu năng toàn bộ ứng dụng |
| ping | ICMP RTT/loss | Application latency hoặc TCP handshake |
| traceroute/mtr | Quan sát đường đi và phản hồi hop | Mọi hop không phản hồi đều là packet loss forwarding |
| ss | Socket state, queue và process | Packet chắc chắn đã đến ứng dụng |
| ethtool | NIC capabilities và counters | Mọi counter đều chỉ lỗi trên dây |
| tcpdump/Wireshark | Packet tại capture point | Capture luôn giống frame trên dây |
| netstat/nstat | Network statistics | Counter tích lũy đều thuộc test hiện tại |
| Application metrics | Request latency, goodput, errors | Nguyên nhân network nếu chưa đối chiếu tầng dưới |

Traceroute/mtr có thể dùng probe khác nhau và router có thể rate-limit phản hồi TTL exceeded. Một hop không trả lời không có nghĩa traffic forwarding qua hop đó bị mất; hãy xem các hop sau và endpoint cuối.

## 14. Kịch bản đo mẫu có thể tái lập

Giả sử cần so sánh TCP throughput và UDP loss giữa hai máy thử nghiệm. Mục tiêu là tìm mức tải UDP mà receiver còn nhận ổn định và xác định TCP goodput trong cùng đường truyền.

### Chuẩn bị

Ghi lại:

- Server IP và client IP.
- Interface và route.
- Link speed, MTU và IP version.
- Phiên bản iperf3.
- CPU và NIC của hai máy.
- Firewall rule và port test.
- Tải nền trước khi bắt đầu.

Chọn một khoảng thời gian thử nghiệm được phép. Không chạy traffic cao trên mạng production hoặc mạng dùng chung nếu chưa có giới hạn tải và lịch kiểm thử.

### Baseline TCP

Server:

~~~bash
iperf3 -s
~~~

Client:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1
~~~

Lặp lại ít nhất vài lần, ghi receiver throughput, sender report, retransmissions và CPU hai đầu. Sau đó thử reverse mode và ghi riêng kết quả.

### UDP theo nấc bitrate

~~~bash
iperf3 -c 192.0.2.20 -u -b 5M -l 1200 -t 30 -i 1
iperf3 -c 192.0.2.20 -u -b 10M -l 1200 -t 30 -i 1
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -i 1
~~~

Mỗi mức chạy lặp lại với cùng payload, thời lượng và chiều. Ghi sender target, receiver bitrate, lost/total, loss percentage, jitter và CPU. Dừng tăng tải khi chạm giới hạn được định trước hoặc loss/jitter vượt ngưỡng an toàn của môi trường.

### Kiểm tra latency khi tải

Chạy probe latency trước test để lấy baseline, rồi đo lại trong lúc TCP/UDP test. Nếu RTT tăng mạnh khi tải, có thể có queueing/bufferbloat. Ghi rõ probe là ICMP RTT hay application RTT.

### Lưu kết quả

Một bảng báo cáo nên có:

| Trường | Giá trị cần lưu |
|---|---|
| Test ID | Mã run duy nhất |
| Thời gian | Bắt đầu/kết thúc và timezone |
| Endpoint | Client/server IP, hostname |
| Path | Interface, route, tunnel, VLAN |
| Protocol | TCP hoặc UDP |
| Direction | Forward hoặc reverse |
| Duration | Thời lượng và warm-up |
| Streams | Số stream song song |
| Payload | Kích thước block/datagram |
| Target rate | UDP bitrate nếu áp dụng |
| Result | Receiver throughput/goodput |
| Quality | Loss, jitter, retransmission, RTT |
| Host limits | CPU, NIC counters, queue drops |
| Tool | Phiên bản iperf3 và lệnh đầy đủ |

Lưu raw output cùng lệnh chạy. Một con số tổng hợp không đủ để tái lập hoặc điều tra khi có kết quả khác.

## 15. Ví dụ diễn giải kết quả

### Trường hợp A: TCP throughput cao hơn UDP receiver rate

TCP đạt 900 Mbit/s. UDP target là 1 Gbit/s nhưng receiver chỉ báo 850 Mbit/s và loss 15%.

Không thể kết luận TCP “nhanh hơn UDP” một cách tổng quát. UDP đang được phát ở bitrate mục tiêu cao hơn năng lực nhận trong điều kiện thử, còn TCP tự điều chỉnh tốc độ. Hãy hạ UDP target theo nấc, kiểm tra receiver CPU/queue và so sánh tại mức loss chấp nhận được.

### Trường hợp B: UDP loss tăng nhưng NIC không báo lỗi

Receiver application báo loss 3%, NIC không có RX error rõ ràng. Có thể packet đến NIC nhưng bị drop ở kernel socket queue hoặc ứng dụng đọc chậm. Kiểm tra RcvbufErrors, ss socket memory, CPU, scheduling và tốc độ recv.

NIC không báo lỗi vật lý không chứng minh mọi datagram đã đến ứng dụng.

### Trường hợp C: ping tốt nhưng ứng dụng TCP chậm

ICMP RTT ổn định nhưng API latency cao. Kiểm tra TCP handshake, DNS, TLS, server queue, database và application processing. Ping không đo các giai đoạn này.

### Trường hợp D: Wireshark hiển thị packet lớn hơn MTU

Capture trên host cho thấy TCP packet lớn hơn MTU. TSO/GSO có thể khiến capture nhìn thấy super-packet trước segmentation. Capture ngoài host hoặc trên receiver để xác minh segment thực tế trên đường truyền.

### Trường hợp E: retransmission xuất hiện chỉ trong một capture

Nếu capture bị drop packet hoặc bắt đầu giữa một flow, Wireshark có thể phân loại packet theo heuristic thiếu bối cảnh. So sánh capture hai đầu, sequence/ACK, capture drop count và socket statistics trước khi quy lỗi cho link.

## 16. Checklist trước khi công bố kết quả

- [ ] Câu hỏi đo và tiêu chí thành công đã được xác định.
- [ ] Hai endpoint, interface, route và IP version được ghi lại.
- [ ] Chiều truyền và số stream được ghi rõ.
- [ ] Thời lượng, warm-up và số lần lặp được cố định.
- [ ] UDP bitrate và datagram length được chỉ định rõ.
- [ ] Đã phân biệt sender target với receiver throughput.
- [ ] Đơn vị bit/byte và decimal/binary đã được kiểm tra.
- [ ] Đã xem CPU, NIC counters, socket queue và capture drops.
- [ ] Đã ghi nhận offload và vị trí capture.
- [ ] Ping được diễn giải là ICMP RTT, không phải app latency.
- [ ] Kết quả có median/percentile hoặc độ phân tán phù hợp.
- [ ] Raw output và lệnh chạy được lưu để tái lập.
- [ ] Tải thử nằm trong giới hạn được phép và không gây ảnh hưởng dịch vụ khác.

## 17. Những nhầm lẫn thường gặp

- **“send() thành công nghĩa dữ liệu đã đến receiver.”** Sai. Nó chỉ xác nhận local API đã chấp nhận dữ liệu.
- **“TCP throughput và UDP target bitrate là cùng một đại lượng.”** Sai. TCP tự điều chỉnh; UDP target là tốc độ sender cố phát.
- **“UDP loss chứng minh router làm rơi packet.”** Sai. Drop có thể xảy ra ở NIC, kernel queue, socket hoặc ứng dụng receiver.
- **“Ping RTT là latency của ứng dụng.”** Sai. Ping đo ICMP round trip, không bao gồm toàn bộ xử lý ứng dụng.
- **“Một TCP stream đại diện cho tổng năng lực đường truyền.”** Không nhất thiết. Một flow có thể bị giới hạn bởi CPU, congestion window hoặc per-flow policy.
- **“Bốn stream nhanh gấp bốn lần nghĩa một kết nối app cũng đạt tốc độ đó.”** Sai. Parallel streams tạo workload khác.
- **“Packet lớn hơn MTU trong capture chắc chắn đã đi trên dây.”** Sai. TSO/GSO có thể làm capture trước NIC thấy super-packet.
- **“Checksum bad trên sender capture luôn là packet lỗi.”** Sai. TX checksum offload có thể làm capture trước NIC thấy checksum chưa hoàn tất.
- **“Mọi retransmission đều là mất packet trên đường truyền.”** Sai. Reordering, ACK loss và capture artifacts có thể ảnh hưởng phân loại.
- **“Capture dropped packets bằng network loss.”** Sai. Capture drop là công cụ không giữ kịp packet tại điểm quan sát.
- **“Một lần chạy đủ để kết luận.”** Sai. Tải nền, CPU scheduling và biến động mạng có thể làm kết quả khác.
- **“Tăng UDP bitrate đến khi mất packet là cách benchmark an toàn.”** Sai. Phải đặt giới hạn tải, theo dõi tác động và dừng theo ngưỡng định trước.

## 18. Tự kiểm tra

**Câu 1:** iperf3 TCP throughput và UDP bitrate mục tiêu khác nhau thế nào?

**Trả lời:** TCP throughput là kết quả truyền đạt được trong cơ chế congestion control; UDP bitrate mục tiêu là tốc độ sender cố phát. Cần so sánh với UDP receiver rate và loss/jitter.

**Câu 2:** Vì sao UDP receiver báo loss nhưng NIC không có RX errors?

**Trả lời:** Datagram có thể đến NIC nhưng bị drop ở kernel, socket receive queue hoặc ứng dụng do buffer/CPU không theo kịp. Cần xem UDP counters và socket memory.

**Câu 3:** Vì sao phải đo cả chiều forward và reverse?

**Trả lời:** Route, shaping, Wi-Fi, NIC, CPU và chính sách mạng có thể bất đối xứng. Một chiều tốt không chứng minh chiều ngược lại tương đương.

**Câu 4:** Ping RTT có chứng minh ứng dụng TCP/UDP có latency thấp không?

**Trả lời:** Không. Ping đo ICMP RTT. Application latency còn gồm transport setup, queueing, parsing, authentication và xử lý nghiệp vụ.

**Câu 5:** Vì sao nhiều TCP stream có thể cho kết quả khác một stream?

**Trả lời:** Nhiều stream có thể tận dụng nhiều CPU/queue hoặc vượt giới hạn per-flow, nhưng tạo tải khác với một kết nối đơn. Báo cáo phải nêu rõ số stream.

**Câu 6:** Vì sao capture có packet lớn hơn MTU không đủ để kết luận frame trên dây bị quá khổ?

**Trả lời:** TSO/GSO có thể làm capture ở host thấy buffer lớn trước khi phân đoạn. Cần đối chiếu capture ngoài host hoặc phía nhận.

## Ghi nhớ

Đo TCP/UDP có kiểm soát bắt đầu bằng câu hỏi và chỉ số rõ ràng. Throughput, goodput, RTT, one-way latency, jitter, UDP loss và TCP retransmission mô tả các khía cạnh khác nhau. Dùng iperf3 với thời lượng, chiều, số stream, UDP bitrate và datagram length được ghi rõ; đo receiver rate thay vì chỉ nhìn sender target. Kiểm tra CPU, NIC, socket queue và counter trước khi kết luận mạng là bottleneck. Ping chỉ đo ICMP RTT; packet capture có thể bị ảnh hưởng bởi capture drops, checksum offload và segmentation/coalescing offload. Lặp lại phép đo, thay từng biến, lưu raw output và ghi đầy đủ môi trường để kết quả có thể tái lập và không bị hiểu sai.

