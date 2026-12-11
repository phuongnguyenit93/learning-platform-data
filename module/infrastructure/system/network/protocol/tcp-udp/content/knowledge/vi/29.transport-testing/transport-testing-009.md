# Đặt tiêu chí đạt cho độ đúng, độ trễ, thông lượng và mất gói

Một bài kiểm thử TCP/UDP chỉ có ý nghĩa khi biết trước thế nào là đạt. “Chạy được”, “nhanh” hoặc “ít mất gói” là mô tả cảm tính nếu không gắn với workload, cách đo, thời gian quan sát và ngưỡng chấp nhận. Trước khi chạy benchmark, hãy xác định dữ liệu phải đúng ra sao, độ trễ được đo ở ranh giới nào, thông lượng hữu ích cần đạt bao nhiêu và mất gói được tính theo cách nào.

Bốn nhóm tiêu chí bổ sung cho nhau:

- **Độ đúng (correctness):** dữ liệu đến có đầy đủ, đúng nội dung, đúng thứ tự và không bị xử lý trùng theo semantics của ứng dụng hay không.
- **Độ trễ (latency):** một thao tác mất bao lâu; cần nhìn phân vị như p50, p95 và p99, không chỉ trung bình.
- **Thông lượng (throughput/goodput):** hệ thống xử lý được bao nhiêu byte hoặc message hữu ích trong một đơn vị thời gian.
- **Mất gói (packet loss):** bao nhiêu packet/datagram không đến điểm nhận trong phạm vi quan sát; với TCP cần tách packet retransmission khỏi mất dữ liệu ứng dụng cuối cùng.

Sau bài học, bạn có thể:

- Viết tiêu chí đạt có ngưỡng, đơn vị, workload và điểm đo rõ ràng.
- Phân biệt latency, RTT, one-way delay, throughput và goodput.
- Đo p50/p95/p99 và xác định cách xử lý timeout trong thống kê.
- Đo tính toàn vẹn dữ liệu TCP và loss/duplicate/reordering của UDP.
- Diễn giải retransmission của TCP mà không nhầm nó với mất dữ liệu ứng dụng.
- Thiết kế benchmark có baseline, warm-up, nhiều lần lặp và tải xác định.
- Chọn công cụ phù hợp và kết hợp kết quả với packet capture.
- Viết báo cáo pass/fail có thể lặp lại và giải thích được.

## 1. Bốn tiêu chí phải đo cùng một workload

Không nên đo latency ở tải nhẹ, throughput ở tải bão hòa và loss ở một bài test khác rồi ghép thành kết luận cho cùng một hệ thống. Mỗi kết quả phải gắn với profile workload cụ thể: kích thước payload, số connection, tốc độ gửi, thời lượng, chiều truyền và transport.

| Nhóm | Câu hỏi | Chỉ số thường dùng | Bằng chứng |
|---|---|---|---|
| Độ đúng | Receiver nhận đúng dữ liệu cần thiết không? | số message hợp lệ, checksum/hash, sequence gap, duplicate, out-of-order | kiểm tra payload và log ứng dụng |
| Độ trễ | Một thao tác mất bao lâu? | p50/p95/p99, max, timeout rate, RTT | timestamp tại client/server hoặc probe RTT |
| Thông lượng | Bao nhiêu dữ liệu hữu ích được xử lý mỗi giây? | bit/s, byte/s, message/s, goodput | byte/message đã xác nhận ở tầng ứng dụng |
| Mất gói | Packet/datagram nào không đến điểm nhận? | UDP sequence loss, duplicate, reorder, TCP retransmission | sequence ID, capture hai đầu, transport counters |

Một hệ thống có thể đạt throughput cao nhưng p99 latency rất tệ do queueing. Nó cũng có thể không mất dữ liệu cuối cùng trên TCP nhưng phải retransmit nhiều, làm tăng latency và giảm goodput. Với UDP, throughput gửi cao không chứng minh receiver đã nhận đủ datagram.

## 2. Viết tiêu chí đạt trước khi chạy

Một tiêu chí có thể kiểm tra cần có ít nhất:

1. **Điều kiện workload:** payload size, message rate, số client/flow, thời lượng và transport.
2. **Điểm đo:** client API, server application, NIC/interface hay packet capture.
3. **Cách tính:** công thức, đơn vị, cửa sổ thời gian và cách xử lý timeout.
4. **Ngưỡng:** giá trị mục tiêu hoặc giới hạn trên/dưới.
5. **Phạm vi áp dụng:** môi trường, đường truyền, phiên bản phần mềm và cấu hình.
6. **Số lần lặp:** số run và quy tắc tổng hợp kết quả.

Ví dụ một tiêu chí chưa đủ rõ:

> Hệ thống phải nhanh và không mất packet.

Viết lại thành các điều kiện có thể xác minh:

> Với 100 TCP connection đồng thời, payload request 1 KiB, tốc độ 2.000 request/giây trong 10 phút, p95 request latency không vượt 80 ms, p99 không vượt 150 ms, goodput đạt ít nhất 15 Mbit/s và không có request sai hash hoặc bị xử lý trùng. Chạy 5 lần sau warm-up 60 giây; từng run phải đạt ngưỡng.

Các con số trên chỉ là ví dụ minh họa cách viết acceptance criteria. Ngưỡng thật phải xuất phát từ yêu cầu sản phẩm, SLA/SLO, năng lực hạ tầng và trải nghiệm người dùng.

## 3. Độ đúng: dữ liệu nhận phải đúng theo semantics

Độ đúng là điều kiện nền. Một bài benchmark có throughput cao nhưng dữ liệu sai thì không đạt. Cách kiểm tra phụ thuộc TCP hay UDP và protocol ứng dụng.

### 3.1. Kiểm tra độ đúng trên TCP

TCP cung cấp byte stream tin cậy và có thứ tự trong phạm vi một kết nối. Nếu connection vẫn hoạt động và ứng dụng đọc hết stream, TCP xử lý retransmission và sắp xếp lại byte trước khi giao cho ứng dụng. Điều đó không tự đảm bảo message ứng dụng đúng hoặc nghiệp vụ chỉ được thực hiện một lần.

Kiểm tra ở tầng ứng dụng:

- Tổng số message gửi và nhận khớp theo protocol.
- Mỗi message có request ID hoặc sequence ID duy nhất.
- Payload sau khi parse khớp với dữ liệu nguồn.
- Hash/checksum ứng dụng của nội dung lớn khớp ở hai đầu.
- Không có message bị parse thiếu do framing sai.
- Retry không làm phát sinh tác vụ nghiệp vụ trùng.
- EOF/reset giữa frame được ghi nhận là lỗi thay vì âm thầm chấp nhận payload thiếu.

Ví dụ: client gửi 10.000 record có ID tăng dần. Server ghi nhận ID, kiểm tra schema và hash payload; cuối bài test so sánh tập ID gửi với tập ID xử lý thành công. TCP có thể retransmit packet bên dưới nhưng ứng dụng vẫn chỉ nhận byte stream đã được TCP sắp xếp.

### 3.2. Kiểm tra độ đúng trên UDP

UDP không bảo đảm delivery, thứ tự hoặc loại bỏ duplicate. Nếu ứng dụng cần các thuộc tính đó, test phải đo trực tiếp:

- Sequence ID được gửi và sequence ID nhận được.
- Số datagram thiếu, trùng và đến sai thứ tự.
- Hash hoặc checksum payload để phát hiện nội dung sai.
- Kích thước datagram và việc phân mảnh IP nếu có.
- Số datagram bị từ chối bởi ứng dụng do schema/phiên bản không hợp lệ.

Không dùng số byte mà sender đã truyền xuống socket làm số byte receiver đã nhận. Ghi lại sent_count tại sender và received_count tại receiver, dùng sequence ID để tìm gap. Nếu sender gửi 1.000 datagram nhưng receiver nhận 995, loss quan sát được theo sequence là 5/1.000 = 0,5%, với điều kiện không có sequence wrap hoặc ID trùng ngoài thiết kế.

### 3.3. Hash và checksum không thay thế xác thực

Hash như SHA-256 hữu ích để kiểm tra hai bản dữ liệu có giống nhau trong một bài test. UDP checksum và TCP checksum chủ yếu phát hiện lỗi truyền ở transport; chúng không chứng minh sender là ai và không thay thế authentication. Nếu test có yêu cầu bảo mật, kiểm tra thêm MAC/chữ ký hoặc TLS/DTLS/IPsec tùy kiến trúc.

## 4. Độ trễ: xác định chính xác đang đo gì

Latency là thời gian giữa một sự kiện bắt đầu và một sự kiện kết thúc. Nếu không định nghĩa hai mốc, hai nhóm có thể báo các số khác nhau dù cùng kiểm thử một hệ thống.

Các loại thường gặp:

- **Connect latency:** thời gian từ lúc bắt đầu connect đến khi TCP handshake hoàn tất.
- **Request latency:** từ lúc client bắt đầu gửi request đến lúc nhận đủ response theo framing ứng dụng.
- **Server processing time:** từ lúc server nhận đủ request đến lúc tạo xong response.
- **RTT:** thời gian một packet/echo request đi đến peer và phản hồi quay lại điểm đo.
- **One-way delay:** thời gian từ sender đến receiver; cần đồng bộ clock đủ chính xác hoặc thiết bị đo chung.
- **Queueing delay:** thời gian packet/message chờ trong queue trước khi được phục vụ.

Đừng gọi RTT là one-way latency. Chia RTT cho hai chỉ là ước lượng khi hai chiều gần đối xứng; mạng bất đối xứng có thể có delay hai chiều rất khác nhau.

### 4.1. Dùng phân vị thay vì chỉ dùng trung bình

Latency thường có phân bố lệch: phần lớn request nhanh nhưng một số request rất chậm. Các phân vị giúp mô tả phần đuôi:

| Chỉ số | Ý nghĩa |
|---|---|
| p50 | 50% mẫu có latency bằng hoặc thấp hơn giá trị này; gần median |
| p90 | 90% mẫu bằng hoặc thấp hơn |
| p95 | 95% mẫu bằng hoặc thấp hơn |
| p99 | 99% mẫu bằng hoặc thấp hơn; thể hiện tail latency |
| max | Mẫu chậm nhất trong tập đo; nhạy với outlier và số lượng mẫu |
| timeout rate | Tỷ lệ request không hoàn tất trong deadline quy định |

Ví dụ: p50 = 12 ms, p95 = 45 ms, p99 = 180 ms. Median khá thấp nhưng 1% request chậm nhất có thể gây trải nghiệm không tốt. Nếu chỉ báo average = 20 ms, tail latency bị che khuất.

Không bỏ các request timeout khỏi thống kê. Hãy báo riêng số timeout và định nghĩa cách đưa chúng vào latency distribution; nếu chỉ tính các request hoàn tất, hệ thống có thể trông nhanh hơn vì những request tệ nhất đã bị loại khỏi mẫu.

### 4.2. Ví dụ tiêu chí latency

Một SLO thử nghiệm có thể viết:

| Chỉ số | Ngưỡng ví dụ | Cửa sổ |
|---|---:|---|
| TCP connect p95 | ≤ 100 ms | 5 run, mỗi run 10 phút |
| Request latency p95 | ≤ 80 ms | workload ổn định |
| Request latency p99 | ≤ 150 ms | workload ổn định |
| Timeout rate | ≤ 0,1% | tính trên tổng request đã phát |
| Server processing p95 | ≤ 30 ms | đo tại server |

Các ngưỡng cần được điều chỉnh theo khoảng cách mạng, vùng triển khai, payload, TLS, số connection và yêu cầu người dùng. Đừng áp dụng một ngưỡng p99 giống nhau cho LAN, Internet liên vùng và mạng di động.

## 5. Thông lượng và goodput

**Throughput** mô tả lượng dữ liệu hoặc số message được truyền/xử lý trong một đơn vị thời gian. **Goodput** tập trung vào dữ liệu hữu ích của ứng dụng, loại trừ overhead protocol và dữ liệu bị truyền lại.

Công thức cơ bản:

~~~text
throughput (bit/s) = tổng số bit quan sát trong khoảng đo / thời lượng đo

goodput (bit/s) = số bit payload ứng dụng hợp lệ được nhận / thời lượng đo

message rate (msg/s) = số message hoàn tất / thời lượng đo
~~~

Ví dụ: receiver xử lý 600 MiB payload hợp lệ trong 60 giây:

~~~text
goodput = 600 MiB / 60 s = 10 MiB/s
        ≈ 83,9 Mbit/s
~~~

Khi so sánh, ghi rõ dùng MB hay MiB và Mbit/s hay MiB/s. 1 MB = 1.000.000 byte; 1 MiB = 1.048.576 byte. 1 Mbit/s = 1.000.000 bit/s.

Throughput ở NIC có thể tính cả header Ethernet/IP/TCP/UDP và retransmission tùy điểm đo. Goodput ứng dụng nên tính từ payload hợp lệ thực sự được receiver xử lý. Hai con số khác nhau là bình thường.

### 5.1. TCP throughput

Với TCP, throughput bị ảnh hưởng bởi:

- RTT và congestion window.
- Receive window và khả năng đọc của ứng dụng.
- MSS, MTU, packetization và overhead.
- Packet loss, retransmission và congestion control.
- Số connection đồng thời và fairness giữa các flow.
- CPU, copy, syscall, TLS encryption và storage/application processing.

Đo TCP bằng iperf3:

~~~bash
# Server
iperf3 -s

# Client: một TCP flow trong 30 giây
iperf3 -c 192.0.2.20 -t 30 -i 1

# Client: bốn flow song song
iperf3 -c 192.0.2.20 -t 30 -i 1 -P 4
~~~

iperf3 đo khả năng truyền TCP ở tầng transport. Nó hữu ích để kiểm tra đường truyền, nhưng không thay thế benchmark ứng dụng có serialization, TLS, database hoặc business logic. So sánh một flow và nhiều flow để thấy tác động concurrency; đừng dùng -P 4 nếu workload thật chỉ có một flow mà không giải thích mục tiêu.

### 5.2. UDP throughput

Với UDP, sender có thể phát nhanh hơn khả năng nhận hoặc xử lý của receiver. iperf3 hỗ trợ đặt tốc độ gửi UDP:

~~~bash
# Server
iperf3 -s

# Client gửi UDP ở tốc độ mục tiêu 20 Mbit/s trong 30 giây
iperf3 -c 192.0.2.20 -u -b 20M -t 30 -i 1
~~~

Kết quả cần xem cả bitrate gửi/nhận và datagram loss/jitter mà công cụ báo. Tăng -b theo từng bước để tìm mức tải mà loss hoặc latency bắt đầu vượt ngưỡng. UDP sender rate cao không có nghĩa receiver đạt goodput tương đương.

## 6. Mất gói: định nghĩa điểm đo và mẫu số

Một tỷ lệ loss chỉ có ý nghĩa khi biết packet nào được tính và tại điểm nào:

~~~text
loss_rate = lost_units / sent_units * 100%
~~~

lost_units có thể là UDP datagram không thấy ở receiver, sequence ID bị thiếu, hoặc packet không xuất hiện ở một capture point. Các cách đo này không đồng nghĩa.

Đối với UDP application test, sequence ID cho phép xác định datagram bị thiếu trong tập gửi. Đối với TCP, ứng dụng thường không thấy mất byte cuối cùng nếu connection hoàn tất bình thường; TCP retransmit để phục hồi. Vì vậy, dùng retransmission rate, duplicate ACK, SACK và RTO như chỉ báo transport loss/congestion, đồng thời kiểm tra application correctness riêng.

### 6.1. UDP loss, duplicate và reordering

Giả sử sender phát sequence ID từ 1 đến 10.000. Receiver ghi lại các ID:

- **Missing:** ID không xuất hiện trước khi kết thúc cửa sổ chờ.
- **Duplicate:** một ID xuất hiện nhiều hơn một lần.
- **Out-of-order:** ID đến nhỏ hơn ID đã nhận gần nhất, nhưng vẫn thuộc tập gửi.
- **Late:** ID đến sau deadline ứng dụng; có thể được tính là loss đối với realtime workload dù datagram cuối cùng vẫn đến.

Với realtime, packet đến sau deadline có thể không còn giá trị. Vì vậy nên báo cả network-observed loss và deadline loss ở tầng ứng dụng.

Sequence ID cần đủ rộng để tránh wrap trong thời lượng test, gắn với test run/flow và không bị tái sử dụng ngoài ý muốn. Nếu nhiều sender dùng chung một receiver, mỗi flow cần ID space riêng hoặc cặp (flow_id, sequence).

### 6.2. TCP retransmission không phải application loss

Khi TCP retransmit, sender gửi lại byte chưa được xác nhận. Receiver TCP loại bỏ byte trùng theo sequence space trước khi giao stream cho ứng dụng. Do đó:

- Retransmission rate cao có thể làm latency tăng và goodput giảm.
- Ứng dụng vẫn có thể nhận stream đầy đủ, đúng thứ tự.
- Nếu connection reset hoặc timeout trước khi hoàn tất, ứng dụng có thể chỉ nhận một phần dữ liệu.
- Packet capture tại một điểm có thể không thấy toàn bộ retransmission do offload, capture loss hoặc vị trí bắt.

Không ghi “TCP packet loss = 0” chỉ vì ứng dụng nhận đủ dữ liệu. Hãy ghi riêng “application data integrity passed” và “TCP retransmission observed/ratio”.

## 7. Chọn ngưỡng loss theo loại ứng dụng

Không có một ngưỡng loss chung cho mọi hệ thống. Ứng dụng file transfer trên TCP ưu tiên hoàn tất dữ liệu; thoại realtime trên UDP có thể chấp nhận một lượng mất nhỏ nhưng rất nhạy với burst loss và jitter.

| Workload | Độ đúng | Latency | Throughput/goodput | Loss |
|---|---|---|---|---|
| File transfer TCP | Hash cuối file phải khớp | Thời gian hoàn tất trong budget | Goodput tối thiểu | Theo dõi retransmission; không chấp nhận file thiếu/sai |
| API TCP | Response/schema đúng, không duplicate side effect | p95/p99 và timeout rate | Request/s ở tải mục tiêu | Theo dõi retransmission và failed request |
| Voice/video UDP | Sequence/payload và codec behavior hợp lệ | One-way/RTT, jitter và late packet | Bitrate cần thiết | Loss và burst loss theo cửa sổ ngắn |
| Telemetry UDP | Record hợp lệ, phát hiện gap/duplicate | Đến trước freshness deadline | Message/s hoặc byte/s | Tỷ lệ missing/late theo sequence ID |

Ví dụ cho voice/video có thể đặt mục tiêu loss trung bình dưới 1% trong cửa sổ 60 giây, nhưng burst loss liên tiếp vẫn có thể làm chất lượng giảm mạnh. Ngưỡng thật cần dựa trên codec, jitter buffer, FEC, packetization interval và trải nghiệm người dùng.

## 8. Jitter và burst loss

Với media/realtime, chỉ đo loss trung bình là chưa đủ. Hai luồng đều mất 1% packet nhưng một luồng mất rải rác, luồng còn lại mất liên tiếp 20 packet có thể tạo trải nghiệm rất khác.

Các số liệu nên bổ sung:

- **Inter-arrival variation/jitter:** độ thay đổi thời gian giữa các packet đến.
- **Burst length:** số datagram mất liên tiếp lớn nhất hoặc phân bố độ dài burst.
- **Late arrival:** packet đến sau playout/deadline.
- **Reordering depth:** mức độ sequence ID đến lệch thứ tự.
- **Loss theo cửa sổ:** tỷ lệ loss trên các cửa sổ ngắn, ví dụ 1 giây hoặc 10 giây.

Ghi rõ thuật toán jitter đang dùng. “Jitter” có nhiều định nghĩa: variation của inter-arrival time, estimator theo RTP hoặc độ lệch chuẩn. Không so sánh hai số jitter nếu công cụ dùng công thức khác nhau.

## 9. Thiết kế workload kiểm thử

Một benchmark phải đại diện cho cách ứng dụng thật sử dụng transport. Ghi rõ:

| Tham số | Ví dụ giá trị cần cố định |
|---|---|
| Transport | TCP hoặc UDP |
| Payload size | 64 B, 512 B, 1 KiB, 8 KiB hoặc phân bố thực tế |
| Connection/flow count | 1, 10, 100 hoặc số client thực tế |
| Send rate | request/s hoặc Mbit/s |
| Direction | một chiều hay hai chiều |
| Duration | thời gian warm-up và thời gian đo |
| Concurrency | số request đang in-flight |
| Security | TLS/DTLS bật hay tắt |
| Endpoint | cùng host, cùng LAN, liên vùng hay mobile |
| Receiver behavior | đọc liên tục, xử lý CPU, ghi disk hoặc queue |

Không thay đổi đồng thời nhiều tham số khi muốn tìm nguyên nhân. Ví dụ, nếu tăng số flow và payload size cùng lúc, throughput tăng hay latency xấu đi không cho biết yếu tố nào gây ra thay đổi.

## 10. Quy trình benchmark có thể lặp lại

1. **Định nghĩa câu hỏi:** kiểm tra giới hạn link, transport hay toàn ứng dụng?
2. **Viết acceptance criteria:** ngưỡng correctness, p95/p99 latency, goodput, loss và timeout.
3. **Ghi baseline:** cùng host/route/workload trước thay đổi.
4. **Chuẩn bị môi trường:** xác nhận CPU, memory, NIC, MTU, route, firewall và background traffic.
5. **Warm-up:** cho connection, cache và runtime ổn định trước khi lấy mẫu.
6. **Chạy tải mục tiêu:** giữ payload, flow count, rate và duration cố định.
7. **Thu thập ở cả hai đầu:** sender counters, receiver counters, application metrics và capture nếu cần.
8. **Lặp lại:** chạy nhiều lần, ghi kết quả từng run và điều kiện môi trường.
9. **Tính phân vị và delta:** p50/p95/p99, goodput, missing/late packet và retransmission.
10. **Đánh giá từng tiêu chí:** pass/fail riêng, không để một chỉ số tốt che một chỉ số không đạt.
11. **Điều tra sai lệch:** so sánh với baseline và tìm bằng chứng độc lập.
12. **Lưu báo cáo:** command line, phiên bản tool, config, timestamp, raw output và kết luận.

Nếu hệ thống có biến động theo giờ, chạy các lần lặp ở nhiều thời điểm hoặc dùng paired runs xen kẽ baseline/candidate để giảm ảnh hưởng tải nền. Không chỉ giữ run tốt nhất.

## 11. Công cụ đo và vai trò của từng công cụ

| Công cụ | Dùng để | Không tự chứng minh |
|---|---|---|
| iperf3 | TCP throughput, UDP bitrate/loss/jitter theo cách công cụ đo | Độ đúng nghiệp vụ, API latency hoặc behavior của ứng dụng hoàn chỉnh |
| ping | RTT ICMP và reachability ở mức ICMP | TCP port/service hoạt động hay latency ứng dụng |
| ss | Socket state, queue và một số TCP metrics trên Linux | Packet đã đến ứng dụng hoặc request đã được xử lý |
| nstat | Counter mạng/TCP/UDP toàn host | Connection cụ thể gây ra counter |
| tcpdump | Capture packet tại interface | Những gì không nằm trong capture point hoặc packet bị capture tool drop |
| Wireshark | Phân tích sequence, ACK, retransmission, UDP stream và timing | Nguyên nhân gốc chỉ từ heuristic label |
| Application metrics | Request count, latency, success/error, payload integrity | Packet-level cause nếu không có telemetry mạng |
| tc netem | Mô phỏng delay, loss, duplicate, reorder trong lab | Hành vi của mọi router/ISP production |

Một bộ kiểm thử thường cần nhiều nguồn. Ví dụ: iperf3 cho capacity, application instrumentation cho request latency/correctness, ss/nstat cho socket/system state và tcpdump khi cần điều tra packet.

## 12. Ví dụ: đo TCP và UDP bằng iperf3

### 12.1. TCP baseline

Trên receiver:

~~~bash
iperf3 -s
~~~

Trên sender:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1 --json > tcp-run.json
~~~

Chạy lại với cùng điều kiện ít nhất vài lần. Ghi bitrate sender/receiver và retransmission nếu output có cung cấp. Để so sánh nhiều stream:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1 -P 4 --json > tcp-parallel.json
~~~

Không dùng output một giây đầu làm đại diện steady state nếu connection và congestion window còn warm-up. Tách thời gian setup/warm-up khỏi cửa sổ đo khi thiết kế benchmark.

### 12.2. UDP ở tốc độ mục tiêu

~~~bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -i 1 --json > udp-20m.json
~~~

Ở đây:

- -u: dùng UDP.
- -b 20M: đặt bitrate mục tiêu theo cú pháp iperf3.
- -l 1200: đặt datagram payload length theo tool.
- -t 30: chạy 30 giây.
- -i 1: in interval mỗi giây.
- --json: xuất kết quả máy đọc được.

Tăng hoặc giảm bitrate theo từng bước, không tăng đột ngột đến mức gây tải không kiểm soát. Xem receiver bitrate, datagram loss và jitter. Kích thước datagram phải phù hợp MTU/path MTU để tránh fragmentation không chủ đích; nếu mục tiêu là test fragmentation, cần định nghĩa thành một profile riêng.

## 13. Mô phỏng loss, delay và reorder có kiểm soát

Trong Linux lab, tc netem có thể thêm đặc tính mạng vào interface thử nghiệm:

~~~bash
# Thêm 20 ms delay với variation 5 ms
sudo tc qdisc add dev veth-test root netem delay 20ms 5ms

# Thêm 0,5% random packet loss
sudo tc qdisc change dev veth-test root netem loss 0.5%

# Thêm reorder theo tỷ lệ minh họa
sudo tc qdisc change dev veth-test root netem delay 10ms reorder 10% 50%

# Gỡ qdisc sau bài test
sudo tc qdisc del dev veth-test root
~~~

Các lệnh trên là ví dụ cho interface lab veth-test; thay bằng interface ảo do bài lab tạo. change yêu cầu qdisc đã tồn tại. Nếu chạy trên interface vật lý hoặc interface quản trị, có thể làm gián đoạn kết nối. Luôn xác minh interface và có cách rollback trước khi áp dụng.

Khi thêm loss, ghi rõ loss áp dụng ở chiều nào. Nếu chỉ gắn qdisc trên egress của sender, chỉ một hướng bị tác động. Muốn mô phỏng loss hai chiều, cấu hình ở cả hai endpoint hoặc dùng topology có router trung gian thích hợp.

## 14. Ví dụ collector UDP theo sequence ID

Đo loss UDP ở tầng ứng dụng cần ID để receiver phát hiện gap. Mẫu đơn giản dưới đây minh họa receiver nhận datagram chứa sequence number 64 bit ở đầu payload:

~~~python
import socket
import struct
import time

HEADER = struct.Struct("!Q")
PORT = 9300
EXPECTED = 10000
seen = set()
first_seen = None
last_seen = None
duplicates = 0
invalid_ids = 0
out_of_order = 0
highest_seen = None

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", PORT))
sock.settimeout(0.25)
receive_deadline = time.monotonic() + 12.0

try:
    while time.monotonic() < receive_deadline:
        try:
            packet, peer = sock.recvfrom(2048)
        except socket.timeout:
            continue

        if len(packet) < HEADER.size:
            continue

        sequence = HEADER.unpack_from(packet)[0]
        if not 0 <= sequence < EXPECTED:
            invalid_ids += 1
            continue

        if sequence in seen:
            duplicates += 1
            continue

        if highest_seen is not None and sequence < highest_seen:
            out_of_order += 1
        highest_seen = sequence if highest_seen is None else max(highest_seen, sequence)

        now = time.monotonic()
        first_seen = now if first_seen is None else first_seen
        last_seen = now
        seen.add(sequence)
finally:
    sock.close()

unique_received = len(seen)
missing = EXPECTED - unique_received
loss_percent = missing * 100.0 / EXPECTED
print({
    "unique_received": unique_received,
    "missing": missing,
    "loss_percent": loss_percent,
    "duplicates": duplicates,
    "invalid_ids": invalid_ids,
    "out_of_order": out_of_order,
    "first_seen": first_seen,
    "last_seen": last_seen,
})
~~~

Đây là collector minh họa cho một run đơn, giả định sender phát sequence ID từ 0 đến EXPECTED-1 và không có nhiều flow trộn lẫn. Bắt đầu cửa sổ nhận sau khi sender bắt đầu phát; 12 giây là thời hạn ví dụ, cần điều chỉnh theo thời lượng workload. Collector kiểm tra ID trong miền hợp lệ, đếm duplicate và datagram đến lùi so với sequence ID cao nhất đã thấy. Với nhiều flow, cần đưa flow ID vào header và theo dõi sequence space riêng cho từng flow. Ở tốc độ cao, thay set bằng bitmap/window hoặc collector hiệu năng cao để tránh chi phí bộ nhớ và CPU.

Nếu datagram đến sau khi receiver kết thúc, nó sẽ không được tính. Vì vậy, kết quả là loss theo cửa sổ/deadline của bài test, không nhất thiết là packet bị drop vĩnh viễn trên mạng.

## 15. Tính p50, p95 và p99 đúng cách

Giả sử mỗi request có một latency sample tính bằng millisecond. Sắp xếp mẫu tăng dần rồi chọn percentile theo một quy ước nhất quán. Có nhiều phương pháp nội suy percentile; công cụ khác nhau có thể trả số hơi khác, nhất là khi số mẫu ít.

Một ví dụ Python cho percentile theo NumPy:

~~~python
import numpy as np

latencies_ms = [12.0, 13.5, 15.2, 18.0, 22.0, 25.0, 31.0, 42.0, 75.0]

for percentile in (50, 95, 99):
    value = np.percentile(latencies_ms, percentile, method="linear")
    print(f"p{percentile}={value:.2f} ms")
~~~

Trong báo cáo, ghi rõ phương pháp percentile và số mẫu. p99 từ 100 mẫu chỉ dựa vào phần đuôi rất ít điểm nên không ổn định; cần đủ lượng request để percentile có ý nghĩa. Đặt mục tiêu sample count trước khi benchmark.

Timeout và request lỗi phải được báo riêng. Ví dụ 10.000 request phát, 9.950 hoàn tất, 50 timeout: timeout rate = 0,5%. Nếu chỉ tính latency của 9.950 request thành công, p99 có thể che giấu việc 50 request không hoàn tất.

## 16. Tách latency mạng khỏi latency ứng dụng

Request latency tổng có thể gồm:

~~~text
client encode + client queue
    + network transit
    + server receive/queue
    + server processing
    + response network transit
    + client decode
~~~

Nếu chỉ đo thời gian từ client gửi đến khi nhận response, ta đo end-to-end request latency. Muốn tách server processing, cần timestamp ở server tại ranh giới nhận request và gửi response. Muốn đo one-way network delay, clock hai đầu phải được đồng bộ đủ chính xác và sai số clock phải nhỏ hơn độ trễ cần phân tích.

Không trừ hai timestamp từ hai host mà chưa biết clock offset. Với clock lệch 20 ms, phép đo one-way delay 5 ms có thể âm hoặc sai đáng kể.

## 17. Throughput ở tải tăng dần và điểm bão hòa

Một hệ thống thường có vùng tải mà throughput tăng gần tuyến tính, sau đó tiến đến saturation. Khi tiếp tục tăng offered load:

- Throughput hữu ích có thể gần như không tăng.
- Queueing delay và p95/p99 latency tăng.
- Timeout/retry tăng.
- CPU hoặc socket buffer đạt giới hạn.
- UDP loss có thể tăng nhanh khi receiver không theo kịp.
- TCP congestion control có thể giảm sending rate khi thấy congestion/loss.

Nên chạy load step, ví dụ 25%, 50%, 75%, 100%, 125% mức tải dự kiến, rồi ghi throughput và tail latency ở mỗi bước. Đừng chỉ tìm throughput tối đa; acceptance thường cần đạt tải mục tiêu trong khi latency và error rate vẫn nằm trong ngưỡng.

## 18. Đánh giá từng tiêu chí pass/fail

Không nên dùng một điểm tổng duy nhất để cho qua hệ thống. Dùng gate độc lập:

| Gate | Điều kiện pass ví dụ | Nếu fail |
|---|---|---|
| Correctness | 100% record bắt buộc hợp lệ; hash khớp; không duplicate side effect | Dừng đánh giá hiệu năng; sửa logic/framing trước |
| Latency | p95 và p99 đều dưới ngưỡng ở tải mục tiêu | Kiểm tra queueing, RTT, server processing và retry |
| Goodput | Receiver xử lý payload hữu ích đạt mức tối thiểu | Kiểm tra flow count, cwnd/rwnd, CPU, disk và app bottleneck |
| Loss | UDP loss/late rate dưới ngưỡng; TCP retransmission nằm trong budget đã định | Kiểm tra path, MTU, queue, congestion và receiver capacity |
| Stability | Không tăng lỗi hoặc suy giảm theo thời gian chạy | Kiểm tra memory, queue buildup, leak và connection churn |

Ví dụ cấu hình acceptance cho một API TCP có thể là:

- correctness: 100% response hợp lệ trong số request hoàn tất; không có side effect trùng.
- latency: p95 ≤ 80 ms và p99 ≤ 150 ms.
- throughput: ít nhất 2.000 request/s tại payload 1 KiB.
- timeout/error: tổng request timeout hoặc lỗi dưới 0,1%.
- retransmission: ghi nhận và điều tra nếu vượt baseline/budget, nhưng không dùng nó thay thế correctness.

Các ngưỡng này chỉ minh họa cấu trúc acceptance. Sản phẩm phải đặt giá trị dựa trên yêu cầu thực, không sao chép nguyên xi.

## 19. Mẫu báo cáo kết quả

Mỗi run nên ghi:

| Trường | Nội dung cần điền |
|---|---|
| Test ID | Mã duy nhất của run |
| Build/config | Commit, phiên bản binary, cấu hình service |
| Environment | Host, OS/kernel, CPU, NIC, route, MTU |
| Transport | TCP/UDP, TLS/DTLS nếu có |
| Workload | Payload size, flow count, request rate, duration |
| Warm-up | Thời gian warm-up trước đo |
| Correctness | Sent/received/valid/duplicate/missing/hash result |
| Latency | p50/p95/p99/max, timeout count và sample count |
| Throughput | Sender rate, receiver rate, goodput và đơn vị |
| Loss | UDP missing/late/reorder hoặc TCP retransmission delta |
| Evidence | iperf3 JSON, app metrics, PCAP, ss/nstat snapshot |
| Verdict | PASS/FAIL theo từng gate |

Không chỉ lưu ảnh chụp màn hình. Lưu raw output có timestamp, command line và cấu hình để người khác có thể lặp lại. Khi dữ liệu chứa IP, payload hoặc thông tin nhạy cảm, áp dụng chính sách access/retention phù hợp.

## 20. Những lỗi thiết kế benchmark thường gặp

- **Chỉ đo average latency:** che tail latency và timeout.
- **Bỏ request timeout khỏi mẫu:** làm kết quả trông tốt giả tạo.
- **Dùng sender throughput làm goodput:** không tính receiver drop hoặc payload không hợp lệ.
- **Gọi TCP retransmission là mất dữ liệu ứng dụng:** TCP có thể phục hồi byte stream đầy đủ.
- **Đo UDP loss bằng số byte sender gửi:** không chứng minh receiver nhận.
- **Không dùng sequence ID:** khó phát hiện missing, duplicate và reordering.
- **Chạy một lần:** dễ bị ảnh hưởng bởi background traffic, cache và trạng thái hệ thống.
- **Không warm-up:** trộn startup với steady-state.
- **Đổi nhiều biến cùng lúc:** không xác định được yếu tố gây thay đổi.
- **Không ghi payload/flow count:** kết quả không thể so sánh hoặc tái lập.
- **Dùng ping làm đại diện cho API latency:** ICMP và ứng dụng có path/queue/processing khác nhau.
- **Báo loss trung bình nhưng bỏ burst loss:** che giấu ảnh hưởng realtime.
- **Chỉ kiểm tra transport:** TCP connect/iperf thành công không chứng minh application correctness.

## 21. Checklist trước khi tuyên bố đạt

1. Acceptance criteria có con số, đơn vị, workload và điểm đo.
2. Correctness được kiểm tra bằng ID/hash/schema theo semantics ứng dụng.
3. Latency có p50/p95/p99, sample count và timeout rate.
4. Throughput ghi rõ sender rate, receiver rate và goodput.
5. UDP loss có sequence ID; duplicate, reorder và late được báo riêng.
6. TCP retransmission được tách khỏi application data loss.
7. Workload, payload size, flow count và thời lượng được cố định.
8. Có warm-up và nhiều lần lặp.
9. Baseline và candidate chạy trong điều kiện có thể so sánh.
10. Có evidence từ application metrics và công cụ mạng khi cần.
11. Mỗi gate pass/fail độc lập; không lấy trung bình để che một gate fail.
12. Báo cáo lưu raw output, phiên bản tool, config và timestamp.

## 22. Ghi nhớ

Đặt tiêu chí đạt trước khi chạy test và gắn từng ngưỡng với workload, điểm đo, công thức, đơn vị, cửa sổ thời gian và số lần lặp. Độ đúng phải xác minh payload/message ở tầng ứng dụng; TCP retransmission không đồng nghĩa ứng dụng mất byte, còn UDP cần sequence ID để phát hiện missing, duplicate, reorder và late datagram. Độ trễ nên báo p50/p95/p99 cùng timeout rate; throughput phải phân biệt sender rate với receiver goodput. Loss cần nêu rõ transport và capture point. Dùng benchmark lặp lại, baseline, warm-up và nhiều nguồn evidence; chỉ kết luận PASS khi từng gate correctness, latency, goodput và loss đều đạt ngưỡng đã thống nhất.
