# Đo TCP dưới các mức RTT, mất gói và băng thông

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Thiết kế một phép đo TCP có baseline, workload và điều kiện mạng được kiểm soát.
- Giải thích ảnh hưởng của RTT, packet loss và giới hạn băng thông đến throughput TCP.
- Tính bandwidth-delay product (BDP) và liên hệ nó với cửa sổ TCP.
- Dùng `iperf3`, `tc netem`, `tc htb`, `ss`, `nstat` và `tcpdump` để tạo tải và thu thập bằng chứng.
- Phân biệt giới hạn do congestion window, receive window, socket buffer, CPU và shaping.
- Chạy phép thử theo từng biến, lặp lại và ghi nhận kết quả có thể tái lập.
- Diễn giải sự khác nhau giữa một TCP flow và nhiều flow song song.
- Tránh kết luận về mạng chỉ từ một lần benchmark hoặc một con số throughput.

## 1. Bài đo cần trả lời câu hỏi nào?

TCP throughput phụ thuộc nhiều yếu tố cùng lúc: băng thông đường truyền, round-trip time (RTT), packet loss, congestion control, receive window, socket buffer, CPU, ứng dụng gửi/nhận và thiết bị trung gian. Một benchmark chỉ có ý nghĩa khi biết chính xác điều kiện nào đã được thay đổi và chỉ số nào đang được đo.

Ví dụ câu hỏi có thể kiểm chứng:

- Khi RTT tăng từ 10 ms lên 100 ms, một TCP flow còn đạt bao nhiêu throughput?
- Khi thêm loss ngẫu nhiên 0,1%, retransmission và throughput thay đổi thế nào?
- Khi giới hạn đường truyền ở 20 Mbit/s, TCP có tiến gần giới hạn đó không?
- Nhiều flow song song có cải thiện tổng throughput hay chỉ che giấu giới hạn của một flow?
- Khi throughput thấp, bottleneck nằm ở congestion, receive window, CPU hay shaping?

Không gộp các câu hỏi này thành một lần thử duy nhất. Hãy đo baseline trước, sau đó thay đổi RTT, loss hoặc bandwidth từng yếu tố một.

~~~mermaid
flowchart TD
    A[Baseline không impairment] --> B[Đo RTT và throughput]
    B --> C[Thay đổi RTT, giữ nguyên yếu tố khác]
    C --> D[Khôi phục baseline]
    D --> E[Thay đổi packet loss]
    E --> F[Khôi phục baseline]
    F --> G[Giới hạn bandwidth]
    G --> H[Thử một flow và nhiều flow]
    H --> I[Đối chiếu TCP state, capture và host metrics]
    I --> J[Kết luận trong phạm vi điều kiện đã đo]
~~~

## 2. Chuẩn bị topology và công cụ

Phép thử tối thiểu có hai endpoint:

| Thành phần | Vai trò |
|---|---|
| Client/sender | Chạy `iperf3 -c`, tạo TCP traffic. |
| Server/receiver | Chạy `iperf3 -s`, nhận traffic. |
| Link hoặc network path | Nơi áp dụng delay, loss và bandwidth cap. |
| Capture phía gửi | Quan sát segment rời điểm gửi, ACK và retransmission. |
| Capture phía nhận | Xác nhận segment có đến điểm nhận hay không. |

Có thể dùng hai Linux network namespace, hai VM hoặc hai máy vật lý. Namespace/VM phù hợp cho phép thử lặp lại; máy vật lý cần thiết khi muốn đo NIC, driver, hardware offload hoặc đường truyền thực.

Ví dụ địa chỉ tài liệu:

- Client: `192.0.2.10/24`
- Server: `192.0.2.20/24`
- TCP test port: `5201`

Dải `192.0.2.0/24` dành cho tài liệu. Thay bằng địa chỉ thuộc lab riêng của bạn. Xác nhận route, interface và quyền quản trị trước khi thay đổi qdisc. Không áp dụng `tc` lên interface production hoặc interface đang mang traffic không thuộc lab.

Kiểm tra trước khi benchmark:

~~~bash
ip addr
ip route get 192.0.2.20
ping -c 4 192.0.2.20
iperf3 --version
tc -V
~~~

Ping chỉ kiểm tra ICMP nếu được cho phép; nó không chứng minh TCP port 5201 hoạt động. Sau đó kiểm tra listener bằng `ss -ltnp` hoặc thực hiện một kết nối TCP thử nghiệm.

## 3. Khởi chạy iperf3 và tạo baseline

Trên server, mở listener:

~~~bash
iperf3 -s -B 192.0.2.20 -p 5201
~~~

Trên client, chạy một flow TCP trong 30 giây, bỏ qua 3 giây đầu để giảm ảnh hưởng giai đoạn khởi động:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -i 1
~~~

Các tùy chọn chính:

- `-c`: chạy client và kết nối đến server.
- `-s`: chạy server.
- `-t 30`: thời lượng gửi 30 giây.
- `-O 3`: bỏ qua 3 giây đầu trong phần thống kê throughput.
- `-i 1`: in thống kê theo khoảng 1 giây.
- `-p 5201`: chọn port thử nghiệm.

Ghi nhận throughput ở cả phía sender và receiver nếu output cung cấp. Với TCP, số liệu receiver thường hữu ích để biết lượng dữ liệu đã đến đầu nhận; chênh lệch giữa hai phía có thể xuất hiện do cách tính interval, retransmission và thời điểm kết thúc.

Lặp baseline ít nhất vài lần trong cùng điều kiện. Ghi median và khoảng dao động, không chỉ chọn lần chạy cao nhất. Nếu kết quả biến động mạnh ngay cả khi chưa thêm impairment, hãy điều tra CPU, background traffic, virtual machine scheduling, link negotiation và tải host trước khi so sánh các kịch bản.

Có thể lưu kết quả JSON để phân tích sau:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -J > baseline.json
~~~

Giữ lại lệnh, phiên bản iperf3, timestamp, endpoint và file output cùng nhau. Không chạy nhiều benchmark đồng thời trên cùng một link nếu mục tiêu là đo một flow riêng lẻ.

## 4. Hiểu RTT, bandwidth-delay product và TCP window

RTT là thời gian một packet đi từ sender đến receiver và ACK tương ứng quay lại sender. Với cùng băng thông, RTT càng cao thì lượng dữ liệu cần được giữ “đang bay” để lấp đầy đường truyền càng lớn.

**Bandwidth-delay product (BDP)** ước lượng số bit/byte có thể nằm trên đường truyền trong một RTT:

\[
\text{BDP (bits)} = \text{Bandwidth (bits/s)} \times \text{RTT (s)}
\]

Đổi sang byte bằng cách chia cho 8.

Ví dụ đường truyền 100 Mbit/s và RTT 80 ms:

\[
100{,}000{,}000 \times 0.08 = 8{,}000{,}000\text{ bits}
\]

\[
8{,}000{,}000 / 8 = 1{,}000{,}000\text{ bytes}
\]

Khoảng 1 MB dữ liệu cần được giữ đang bay để có cơ hội sử dụng hết link 100 Mbit/s ở RTT 80 ms. Nếu congestion window hoặc receive window nhỏ hơn nhiều so với BDP, một flow TCP có thể không lấp đầy đường truyền.

TCP sender bị giới hạn bởi cả congestion window (`cwnd`) và receiver advertised window (`rwnd`). Một cách nhìn khái quát là lượng dữ liệu chưa được ACK có thể bị giới hạn bởi giá trị nhỏ hơn trong hai cửa sổ này. Socket buffer và giới hạn hệ điều hành cũng có thể ảnh hưởng khả năng đạt window cần thiết.

### Bảng BDP tham khảo

| Băng thông | RTT | BDP xấp xỉ |
|---:|---:|---:|
| 10 Mbit/s | 20 ms | 25 KB |
| 100 Mbit/s | 20 ms | 250 KB |
| 100 Mbit/s | 100 ms | 1,25 MB |
| 1 Gbit/s | 20 ms | 2,5 MB |
| 1 Gbit/s | 100 ms | 12,5 MB |

Đây là phép tính lý tưởng theo bandwidth và RTT. Nó không tính overhead Ethernet/IP/TCP, ACK path, loss, pacing, giới hạn CPU hoặc các flow khác cùng chia sẻ link. Dùng BDP để hình thành giả thuyết về window; xác minh bằng TCP metrics và phép đo thực tế.

## 5. Tạo RTT cao bằng tc netem

`tc netem` mô phỏng delay, jitter, loss và một số đặc tính khác trên egress của interface. Nếu thêm delay 50 ms ở phía client và 50 ms ở phía server, RTT quan sát được thường tăng khoảng 100 ms, cộng thêm thời gian xử lý và các thành phần khác. Nếu chỉ thêm 50 ms ở một chiều, RTT tăng xấp xỉ 50 ms.

Ví dụ áp dụng 50 ms delay mỗi chiều:

~~~bash
# Trên client: trì hoãn packet đi từ client đến server.
sudo tc qdisc replace dev eth0 root netem delay 50ms

# Trên server: trì hoãn packet đi từ server về client.
sudo tc qdisc replace dev eth0 root netem delay 50ms
~~~

Thay `eth0` bằng interface đúng ở từng endpoint. Với network namespace, chạy lệnh trong namespace tương ứng và dùng tên veth ở namespace đó.

Kiểm tra cấu hình:

~~~bash
tc qdisc show dev eth0
~~~

Đo RTT trước và sau bằng ping hoặc `iperf3`/TCP metrics. Ping chỉ là tham chiếu ICMP; RTT của TCP có thể khác do queueing, ACK policy và đường đi của traffic.

Thử các mức delay theo từng bước, ví dụ 0 ms, 10 ms, 25 ms và 50 ms mỗi chiều. Mỗi lần chỉ thay delay, giữ nguyên loss, bandwidth cap, payload, số flow và thời lượng.

### Thêm jitter

Ví dụ thêm độ trễ trung bình 40 ms với biến động 5 ms:

~~~bash
sudo tc qdisc replace dev eth0 root netem delay 40ms 5ms
~~~

Jitter làm thời gian packet đến không đều. Điều này có thể làm RTT sample dao động và khiến ứng dụng có latency biến động. `netem` tạo phân bố delay theo cấu hình; nó không tái tạo mọi đặc tính của mạng di động, Wi-Fi hoặc WAN thực.

## 6. Tạo packet loss có kiểm soát

TCP được thiết kế để phát hiện loss và retransmit dữ liệu cần thiết. Khi loss tăng, TCP có thể giảm congestion window, chờ retransmission timeout hoặc phục hồi qua duplicate ACK/SACK tùy tình huống. Vì vậy throughput có thể giảm đáng kể dù băng thông danh nghĩa không đổi.

Ví dụ tạo loss ngẫu nhiên 0,1% trên chiều client → server:

~~~bash
sudo tc qdisc replace dev eth0 root netem loss 0.1%
~~~

Để mô phỏng loss cả hai chiều, áp dụng qdisc tương ứng ở egress của cả client và server. Loss trên chiều ACK cũng có thể ảnh hưởng tiến triển TCP, dù data segment chiều đi không mất.

Thử theo bậc nhỏ, chẳng hạn 0%, 0,05%, 0,1%, 0,5% và 1%. Đây là các mức thí nghiệm minh họa; không cần chạy mọi mức nếu baseline hoặc mức thấp đã cho thấy cơ chế rõ ràng.

Không chỉ nhìn throughput. Ghi thêm:

- TCP retransmission count.
- RTT và RTT variation.
- Congestion window nếu công cụ cung cấp.
- Duplicate ACK và SACK nếu được thương lượng.
- Packet drops tại qdisc, interface và capture engine.
- CPU sender/receiver.

Loss do `netem` được tạo ở egress của interface nơi gắn qdisc. Nó không mô phỏng chính xác vị trí mất packet trên một đường mạng nhiều hop. Capture trước và sau qdisc có thể nhìn thấy khác nhau tùy điểm capture và kernel path.

## 7. Giới hạn băng thông bằng HTB

Để kiểm tra TCP dưới một giới hạn băng thông xác định, có thể dùng HTB (Hierarchical Token Bucket) làm root qdisc và gắn class cho traffic. Ví dụ dưới đây giới hạn egress của một interface ở 20 Mbit/s:

~~~bash
sudo tc qdisc replace dev eth0 root handle 1: htb default 10
sudo tc class replace dev eth0 parent 1: classid 1:10 htb rate 20mbit ceil 20mbit
~~~

Kiểm tra:

~~~bash
tc -s qdisc show dev eth0
tc -s class show dev eth0
~~~

HTB điều tiết traffic đi ra từ interface đó. Nếu muốn giới hạn cả hai chiều, cấu hình riêng ở egress của cả hai endpoint hoặc dùng một router namespace có qdisc trên từng interface. Đừng giả định một qdisc egress tự giới hạn traffic nhận vào cùng interface.

### Kết hợp delay/loss với giới hạn băng thông

Có thể gắn `netem` làm qdisc con của HTB class:

~~~bash
sudo tc qdisc replace dev eth0 root handle 1: htb default 10
sudo tc class replace dev eth0 parent 1: classid 1:10 htb rate 20mbit ceil 20mbit
sudo tc qdisc replace dev eth0 parent 1:10 handle 10: netem delay 40ms loss 0.1%
~~~

Thứ tự xếp hàng và shaping có thể ảnh hưởng cách delay/loss được áp dụng. Với mục tiêu học tập, xác minh bằng `tc -s` và packet capture rằng traffic thực sự đi qua class đã cấu hình. Nếu cần một mô hình phức tạp hơn, xây dựng qdisc hierarchy theo tài liệu `tc` của kernel đang dùng.

Khi dùng HTB, `rate` là tốc độ được cấp cho class và `ceil` là tốc độ tối đa class có thể mượn trong hierarchy. Ví dụ trên đặt hai giá trị bằng nhau để biểu diễn một giới hạn đơn giản. Trên một host dùng chung, background traffic cũng có thể bị ảnh hưởng nếu không phân loại traffic riêng; chỉ chạy trong lab cô lập.

## 8. Dọn impairment và khôi phục baseline

Sau mỗi kịch bản, xóa qdisc root ở đúng interface:

~~~bash
sudo tc qdisc del dev eth0 root
~~~

Nếu lệnh báo không có qdisc hoặc interface không đúng, kiểm tra bằng `tc qdisc show dev eth0`. Không xóa qdisc trên interface không thuộc lab. Trước khi chạy kịch bản kế tiếp, xác nhận impairment cũ đã được gỡ và chạy lại baseline ngắn.

Với hai endpoint, dọn qdisc ở cả hai đầu nếu đã cấu hình cả hai chiều. Ghi lại lệnh cleanup trong kết quả để người khác có thể tái lập trạng thái ban đầu.

## 9. Đo một flow và nhiều flow song song

Một TCP flow chịu ảnh hưởng bởi RTT, loss, congestion window, receive window và giới hạn socket. Nhiều flow song song có thể đạt tổng throughput cao hơn vì mỗi flow có state congestion riêng, nhưng điều đó không nhất thiết có nghĩa một ứng dụng đơn sẽ nhanh hơn.

Chạy một flow:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -P 1
~~~

Chạy bốn flow song song:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -P 4
~~~

Thử chiều ngược lại:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -R
~~~

`-R` đảo chiều gửi để server gửi dữ liệu về client. Chiều ngược có thể gặp qdisc, route, NIC hoặc giới hạn khác. Hãy ghi rõ endpoint nào là sender cho từng phép thử.

So sánh:

- Tổng throughput một flow và nhiều flow.
- Throughput từng flow nếu output cung cấp.
- CPU và retransmission.
- Fairness giữa flow và tác động đến traffic khác.
- RTT và queueing delay khi link bị lấp đầy.

Không dùng `-P 4` làm kết quả đại diện duy nhất. Nếu bốn flow đạt gần giới hạn link nhưng một flow thấp, cần điều tra BDP, window, congestion control và workload thực tế.

## 10. Quan sát TCP state và retransmission

Trong lúc benchmark, mở terminal khác trên sender:

~~~bash
ss -ti dst 192.0.2.20
~~~

Thông tin có thể gồm RTT, retransmission, congestion window (`cwnd`), pacing rate, delivery rate và các trường liên quan. Trường hiển thị phụ thuộc kernel, iproute2 và trạng thái socket. Chụp nhiều lần trong quá trình chạy để xem giá trị thay đổi theo thời gian.

Đọc bộ đếm TCP hệ thống trước và sau test:

~~~bash
nstat -az TcpRetransSegs TcpOutSegs TcpInSegs
~~~

Các bộ đếm này thường tích lũy từ khi boot hoặc theo network namespace; chênh lệch trước/sau test có ý nghĩa hơn giá trị tuyệt đối. Trên máy dùng chung, traffic khác cũng làm bộ đếm tăng. Khi cần attribution chính xác hơn, dùng socket metrics, namespace riêng hoặc capture theo flow.

Kiểm tra interface counters:

~~~bash
ip -s link show dev eth0
~~~

Nếu NIC hỗ trợ, `ethtool -S eth0` có thể hiển thị counters phần cứng như RX/TX drops, errors hoặc queue statistics. Tên counter phụ thuộc driver và NIC; không phải mọi trường đều có trên mọi thiết bị.

## 11. Packet capture để xác nhận điều kiện thử nghiệm

Capture toàn flow trong lúc benchmark:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 \
  'host 192.0.2.20 and tcp port 5201' \
  -w tcp-benchmark.pcap
~~~

Trong Wireshark, các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.stream == 0` | Cô lập một TCP stream. |
| `tcp.len > 0` | Hiển thị segment có payload. |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện. |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK. |
| `tcp.analysis.zero_window` | Tìm receiver quảng bá receive window bằng 0. |
| `tcp.analysis.window_full` | Tìm dấu hiệu sender đã lấp đầy cửa sổ được quảng bá. |
| `tcp.flags.syn == 1` | Xem handshake và TCP options. |

Capture có thể bị ảnh hưởng bởi TSO/GSO/GRO/LRO, checksum offload, vị trí hook và packet drops. Một packet lớn trong capture sender không nhất thiết là frame Ethernet thực tế; NIC có thể phân đoạn sau điểm capture. Khi so sánh với capture receiver, chú ý sequence range và byte payload thay vì chỉ đếm số packet.

Nếu tcpdump báo packet dropped by kernel, không thể dùng sự vắng mặt của packet trong pcap làm bằng chứng chắc chắn packet mất trên đường truyền. Tăng buffer capture hoặc giảm phạm vi/time window theo cách có kiểm soát, rồi lặp lại phép đo.

## 12. Đo RTT và throughput đúng cách

### RTT

RTT có thể được đo bằng ping hoặc TCP stack. Ping là tham chiếu round trip ICMP, còn TCP RTT estimator phản ánh ACK timing của flow và có thể chịu ảnh hưởng delayed ACK, retransmission và scheduling. Ghi rõ RTT lấy từ công cụ nào.

Không lấy RTT hai chiều chia đôi để khẳng định one-way delay. Đường đi có thể bất đối xứng và endpoint có thời gian xử lý. Muốn đo one-way delay giữa hai host, cần đồng bộ clock và biết offset cùng sai số.

### Throughput

Throughput là lượng dữ liệu hữu ích được chuyển trong một khoảng thời gian. Nếu đo byte nhận được:

\[
\text{Throughput (bit/s)} = \frac{\text{Received bytes} \times 8}{\text{Elapsed seconds}}
\]

Phân biệt:

- **Link rate:** tốc độ danh nghĩa của interface/link.
- **TCP goodput:** tốc độ payload TCP hữu ích nhận được, không tính retransmitted bytes như dữ liệu mới của ứng dụng.
- **Application throughput:** tốc độ dữ liệu ứng dụng thực sự tiêu thụ hoặc xử lý.

Các công cụ có thể tính interval và tổng thời gian khác nhau. Ghi rõ dùng số liệu sender hay receiver và có bỏ qua warm-up hay không.

## 13. Ma trận thử nghiệm RTT, loss và bandwidth

Chạy một yếu tố thay đổi tại một thời điểm. Một ma trận gọn có thể gồm:

| Nhóm | Mức thử nghiệm ví dụ | Điều cần quan sát |
|---|---|---|
| RTT | 0, 10, 25, 50 ms mỗi chiều | Throughput, RTT sample, BDP/window. |
| Loss | 0, 0,05%, 0,1%, 0,5% | Retransmission, cwnd, throughput, timeout. |
| Bandwidth cap | 10, 20, 50, 100 Mbit/s | Throughput nhận, queueing delay, fairness. |
| Flow count | 1, 2, 4, 8 | Tổng throughput và throughput mỗi flow. |
| Direction | Client → server, server → client | Bất đối xứng route, shaping và NIC. |

Không cần chạy toàn bộ tích Descartes của mọi giá trị. Bắt đầu với baseline, thay một yếu tố để thấy xu hướng, sau đó chọn vài tổ hợp có ý nghĩa để kiểm tra tương tác. Nếu thay cả RTT, loss và bandwidth cùng lúc, rất khó quy kết nguyên nhân của thay đổi throughput.

### Mẫu bảng kết quả

| Run | RTT cấu hình | Loss cấu hình | Bandwidth cap | Flow | Receiver throughput | Retransmits | Ghi chú |
|---|---:|---:|---:|---:|---:|---:|---|
| A | 0 ms | 0% | Không giới hạn | 1 | Ghi số đo | Ghi số đo | Baseline |
| B | 25 ms mỗi chiều | 0% | Không giới hạn | 1 | Ghi số đo | Ghi số đo | Chỉ tăng RTT |
| C | 0 ms | 0,1% | Không giới hạn | 1 | Ghi số đo | Ghi số đo | Chỉ thêm loss |
| D | 0 ms | 0% | 20 Mbit/s | 1 | Ghi số đo | Ghi số đo | Chỉ giới hạn rate |
| E | 25 ms mỗi chiều | 0,1% | 20 Mbit/s | 1 | Ghi số đo | Ghi số đo | Tổ hợp sau khi có baseline riêng |

Các dòng là mẫu để điền, không phải kết quả benchmark thực tế. Lặp lại mỗi run, ghi median và độ phân tán. Không tự điền số liệu giả định vào báo cáo như thể đã đo.

## 14. Diễn giải ảnh hưởng của RTT

Khi RTT tăng nhưng bandwidth không đổi:

- BDP tăng, nên cần window lớn hơn để giữ đủ byte đang bay.
- Một flow có thể cần thời gian lâu hơn để tăng congestion window sau khi bắt đầu.
- Mất packet có thể gây tác động kéo dài hơn vì feedback ACK và recovery mất thời gian hơn.
- Request-response ngắn có thể bị latency chi phối ngay cả khi bulk throughput tốt.

Nếu throughput giảm theo RTT, kiểm tra `cwnd`, `rwnd`, socket buffer và số flow. Không mặc định TCP luôn giảm throughput tỷ lệ nghịch với RTT; kết quả phụ thuộc congestion control, window scaling, loss, pacing và workload.

## 15. Diễn giải ảnh hưởng của packet loss

Packet loss có thể làm TCP retransmit và điều chỉnh congestion window. Tác động phụ thuộc thuật toán congestion control, loss pattern, RTT, SACK, mức độ burst và vị trí mất.

- Loss ngẫu nhiên nhẹ có thể làm throughput giảm mà không tạo timeout lớn.
- Loss theo burst có thể làm mất nhiều segment gần nhau và khiến recovery khó hơn.
- Loss của ACK cũng có thể làm sender phải đợi ACK khác hoặc retransmit theo timer.
- Loss tại receiver socket queue khác với loss trên đường truyền; capture ở interface và socket counters giúp phân biệt.

Nếu throughput giảm nhưng retransmission không tăng, kiểm tra các giới hạn khác như CPU, receive window, shaping hoặc application read rate. Nếu retransmission tăng mạnh, so sánh capture hai đầu để xác định packet nào thực sự không đến điểm nhận.

## 16. Diễn giải ảnh hưởng của bandwidth cap

Khi HTB giới hạn link ở 20 Mbit/s, throughput TCP nhận được thường không vượt đáng kể giới hạn đó trong một test ổn định, nhưng có thể thấp hơn vì overhead, ACK path, shaping burst, CPU và các flow khác.

Nếu throughput thấp hơn nhiều so với cap:

- Kiểm tra RTT/BDP và cửa sổ TCP.
- Kiểm tra loss và retransmission.
- Kiểm tra qdisc counters, class rate và backlog.
- Kiểm tra CPU, NIC và ứng dụng nhận.
- Kiểm tra traffic khác đang chia sẻ class/link.

Nếu throughput vượt con số cap trong output ngắn, xem lại interval, cách tính goodput, qdisc gắn đúng interface/chiều chưa và liệu test có đi qua interface được shaping không. Không kết luận qdisc lỗi chỉ từ một interval ngắn.

## 17. Một flow thấp nhưng nhiều flow cao

Nhiều flow song song có thể tận dụng tổng băng thông tốt hơn một flow đơn. Các nguyên nhân có thể gồm:

- Một flow chưa tăng đủ `cwnd` hoặc bị giới hạn bởi RTT/window.
- Socket buffer hoặc application pipeline của một flow chưa đủ lớn.
- Một flow gặp loss hoặc hash vào một path khác trong mạng multipath.
- Nhiều flow cùng chia sẻ congestion control và tạo tổng cửa sổ lớn hơn.

Điều này không đồng nghĩa nên tăng số connection vô hạn. Nhiều flow có thể gây unfairness, tăng CPU, tăng memory và làm ảnh hưởng các ứng dụng khác. Benchmark nhiều flow là công cụ chẩn đoán; chọn concurrency production theo yêu cầu workload và chính sách mạng.

## 18. Các nguồn sai lệch và lỗi benchmark

- **CPU bottleneck:** một core bão hòa có thể giới hạn packet processing hoặc encryption dù link còn dư.
- **Virtualization:** scheduling và virtual switch có thể làm RTT/throughput khác máy vật lý.
- **Background traffic:** traffic ngoài bài test làm tăng queue và ảnh hưởng counters.
- **Offload:** TSO/GSO/GRO/LRO làm packet count và kích thước capture khác packet trên dây.
- **Capture drops:** công cụ không ghi kịp packet; pcap thiếu không đồng nghĩa network loss.
- **Warm-up:** TCP slow start và khởi động process làm các giây đầu khác trạng thái ổn định.
- **Một lần chạy:** nhiễu môi trường có thể tạo kết quả ngoại lệ.
- **Shaping sai chiều:** qdisc egress chỉ tác động chiều đi ra từ interface được cấu hình.
- **Qdisc còn sót:** impairment từ lần test trước làm sai baseline.
- **So sánh workload khác nhau:** payload, thời lượng, flow count và hướng truyền không giống nhau.

## 19. Quy trình benchmark có thể tái lập

1. Ghi topology, endpoint, interface, OS/kernel và phiên bản iperf3.
2. Kiểm tra route, listener, link state, MTU và đồng hồ.
3. Chạy baseline không impairment nhiều lần.
4. Lưu throughput, RTT, retransmission, CPU, socket metrics và capture.
5. Thêm đúng một impairment: RTT hoặc loss hoặc bandwidth cap.
6. Chạy cùng workload và thời lượng; không thay payload/flow count cùng lúc.
7. Lặp lại để xác định độ ổn định và tính toán median/range.
8. Dọn qdisc, xác nhận không còn impairment và chạy baseline lại.
9. Thử chiều ngược và số flow khác nếu câu hỏi yêu cầu.
10. Viết kết luận kèm dữ liệu, cấu hình và giới hạn phép đo.

### Metadata cần lưu

~~~text
Test ID:
Timestamp UTC:
Client / Server:
Interface / route:
OS / kernel / iperf3 version:
TCP congestion control:
RTT / jitter / loss:
Bandwidth cap:
Flow count / direction:
Test duration / warm-up:
Receiver throughput:
Retransmissions / RTT / cwnd / rwnd:
CPU / interface drops / qdisc counters:
Capture file / capture drop count:
Qdisc cleanup confirmed:
Notes / limitations:
~~~

## 20. Những nhầm lẫn thường gặp

- **“RTT 100 ms nghĩa là bandwidth giảm.”** RTT làm tăng BDP và có thể giới hạn một flow, nhưng không tự thay đổi tốc độ danh nghĩa của link.
- **“Một TCP flow luôn đạt link rate.”** Window, congestion control, RTT, loss, CPU và ứng dụng có thể giới hạn throughput.
- **“Packet loss 0,1% luôn làm throughput giảm cùng một tỷ lệ.”** TCP phản ứng với loss theo congestion algorithm, RTT, pattern và recovery; không có quan hệ tuyến tính đơn giản.
- **“iperf3 UDP loss là số packet mất trên router.”** Datagrams có thể bị drop ở sender, NIC, network, receive queue hoặc process; cần đối chiếu counters và capture.
- **“Thêm delay 50 ms một chiều tạo RTT thêm 100 ms.”** Nó thường thêm khoảng 50 ms RTT; muốn thêm khoảng 100 ms, áp dụng 50 ms ở cả hai chiều.
- **“HTB trên một interface giới hạn cả hai chiều.”** Qdisc egress chỉ điều tiết chiều đi ra từ interface đó.
- **“Bốn flow nhanh hơn một flow nghĩa là TCP đơn bị lỗi.”** Nhiều flow có state congestion riêng; so sánh này gợi ý giới hạn per-flow nhưng cần thêm metrics.
- **“Capture có retransmission chứng minh packet mất trên mạng.”** Capture có thể bỏ lỡ packet; kiểm tra hai đầu và drop counters.
- **“Throughput sender là goodput receiver.”** Cách tính và thời điểm đo khác nhau; ghi rõ số liệu đang dùng.
- **“Benchmark một lần đủ kết luận.”** Cần lặp lại, giữ điều kiện và báo cáo độ phân tán.

## Ghi nhớ

Đo TCP dưới RTT, loss và bandwidth cần một baseline và các phép thử chỉ thay đổi một yếu tố mỗi lần. RTT làm tăng BDP; nếu `cwnd`, `rwnd` hoặc socket buffer nhỏ hơn lượng dữ liệu cần giữ đang bay, một flow có thể không lấp đầy link. Packet loss có thể làm TCP retransmit và giảm congestion window; mức tác động phụ thuộc RTT, thuật toán và loss pattern. Dùng `iperf3` để tạo workload, `tc netem` để mô phỏng delay/loss, HTB để giới hạn egress bandwidth, `ss`/`nstat` để quan sát TCP state và `tcpdump` để giữ bằng chứng. So sánh một flow với nhiều flow, hai chiều truyền và receiver goodput. Lặp lại benchmark, kiểm tra CPU/capture drops/offload, dọn qdisc sau mỗi test và lưu đầy đủ điều kiện để kết quả có thể tái lập.
