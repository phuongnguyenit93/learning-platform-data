# Tạo độ trễ, mất gói, trùng và đảo thứ tự bằng netem

Ứng dụng mạng thường chạy tốt trong LAN ổn định nhưng gặp lỗi khi RTT tăng, packet bị mất theo đợt, datagram đến trùng hoặc packet đến sai thứ tự. Để kiểm thử các tình huống đó một cách lặp lại, Linux cung cấp **netem** (Network Emulator), một queueing discipline của traffic control (tc). Netem có thể trì hoãn packet, tạo jitter, làm rơi, nhân bản và đảo thứ tự packet trên một interface.

Netem tác động lên packet ở hàng đợi egress của interface được cấu hình. Nó giúp mô phỏng điều kiện đường truyền để quan sát cách ứng dụng và transport phản ứng. TCP thường che giấu một phần mất, trùng và đảo thứ tự bằng ACK, retransmission và sắp xếp byte; UDP để ứng dụng nhìn thấy nhiều hiện tượng đó trực tiếp hơn.

Bài học này hướng dẫn cấu hình tc netem, dựng một lab cô lập bằng network namespace và veth, áp dụng từng loại lỗi, đo kết quả bằng ping/iperf3/packet capture và dọn cấu hình sau thử nghiệm. Mục tiêu là hiểu tác động thực tế của impairment và tạo được bài test có thể lặp lại.

## 1. Netem nằm ở đâu trong đường truyền?

Linux dùng traffic control để quản lý packet trước khi chúng được đưa xuống driver và NIC. Netem là một qdisc có thể trì hoãn hoặc thay đổi cách packet được phát ra.

~~~text
Ứng dụng
   |
   v
Socket / TCP hoặc UDP
   |
   v
IP output
   |
   v
Traffic control (qdisc)
   |-- netem: delay, loss, duplicate, reorder
   v
Driver / NIC
   |
   v
Mạng
~~~

Khi gắn netem vào interface veth-a, các packet đi ra khỏi veth-a chịu impairment. Packet đi vào interface đó không tự động bị tác động bởi cùng qdisc. Muốn mô phỏng hai chiều, cấu hình qdisc trên egress của cả hai đầu hoặc đặt impairment trên egress của phía gửi tương ứng.

Netem không sửa logic TCP hay UDP. Nó làm thay đổi việc packet được xếp hàng và phát ra, để transport và ứng dụng phải phản ứng như khi mạng có điều kiện kém hơn.

## 2. Chuẩn bị công cụ và quyền

Lab Linux cần:

- iproute2, cung cấp ip và tc.
- Kernel có hỗ trợ sch_netem.
- Quyền root hoặc capability phù hợp để tạo network namespace, veth và qdisc.
- ping để kiểm tra reachability/RTT.
- iperf3 để tạo tải TCP hoặc UDP.
- tcpdump hoặc Wireshark để quan sát packet nếu cần.

Kiểm tra công cụ:

~~~bash
ip -Version
tc -Version
tc qdisc help netem
~~~

Nếu kernel chưa nạp module netem, trên hệ thống dùng module có thể thử:

~~~bash
sudo modprobe sch_netem
~~~

Tên module và khả năng nạp module phụ thuộc kernel/distribution. Một số hệ thống tích hợp netem sẵn trong kernel.

Các lệnh trong bài là ví dụ Linux. Chúng được chạy trong môi trường lab riêng. Không áp dụng lệnh thay root qdisc trên interface production hoặc interface đang mang kết nối quản trị nếu chưa hiểu cấu hình traffic control hiện tại.

## 3. Vì sao nên dùng network namespace và veth?

Thử nghiệm trực tiếp trên eth0 hoặc interface Wi-Fi thật có thể ảnh hưởng mọi kết nối đi qua interface đó. Một cách an toàn và dễ lặp lại là tạo hai network namespace nối với nhau bằng một cặp virtual Ethernet (veth):

~~~text
+---------------------+       veth pair       +---------------------+
| namespace ns-a      |=======================| namespace ns-b      |
| 192.0.2.1/24        |                       | 192.0.2.2/24        |
| veth-a              |                       | veth-b              |
+---------------------+                       +---------------------+
~~~

Hai namespace có network stack riêng. Qdisc netem gắn trên veth-a chỉ làm chậm/làm rơi packet rời namespace ns-a qua cặp veth. Việc này tạo một lab không cần thay đổi qdisc trên card mạng vật lý của máy.

### Tạo lab

Chạy các lệnh sau với quyền root:

~~~bash
ip netns add ns-a
ip netns add ns-b

ip link add veth-a type veth peer name veth-b
ip link set veth-a netns ns-a
ip link set veth-b netns ns-b

ip -n ns-a link set lo up
ip -n ns-b link set lo up

ip -n ns-a addr add 192.0.2.1/24 dev veth-a
ip -n ns-b addr add 192.0.2.2/24 dev veth-b

ip -n ns-a link set veth-a up
ip -n ns-b link set veth-b up
~~~

Địa chỉ 192.0.2.0/24 thuộc dải dành cho tài liệu và ví dụ. Nếu lab của bạn đã dùng dải này trong một mạng khác, chọn một subnet test riêng.

Kiểm tra kết nối ban đầu:

~~~bash
ip netns exec ns-a ping -c 3 192.0.2.2
~~~

Trước khi thêm netem, ping nên thành công với RTT thấp trong môi trường lab. Nếu chưa thành công, kiểm tra interface, địa chỉ IP và trạng thái namespace trước khi tiếp tục.

## 4. Xem qdisc hiện tại

Lệnh tc qdisc show hiển thị qdisc trên interface:

~~~bash
ip netns exec ns-a tc qdisc show dev veth-a
ip netns exec ns-b tc qdisc show dev veth-b
~~~

Một interface thường có qdisc mặc định như noqueue hoặc fq_codel, tùy loại interface và hệ thống. Khi dùng tc qdisc replace ... root netem, qdisc root hiện tại của interface đó được thay bằng netem.

Trong lab mới tạo, việc thay root qdisc trên veth là phù hợp. Trên interface đang dùng thật, thay root qdisc có thể xóa hoặc thay đổi cấu hình shaping/QoS trước đó. Hãy lưu cấu hình hiện tại và biết cách khôi phục trước khi thử nghiệm.

## 5. Tạo độ trễ cố định

Độ trễ là thời gian packet nằm chờ trong qdisc trước khi được phát. Dùng delay để tạo độ trễ:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 100ms
~~~

Lệnh trên thêm khoảng 100 ms vào chiều ns-a gửi sang ns-b. Nếu chạy ping từ ns-a đến ns-b, echo request chịu thêm delay; echo reply đi chiều ngược lại không chịu delay từ qdisc này.

Quan sát:

~~~bash
ip netns exec ns-a ping -c 10 192.0.2.2
ip netns exec ns-a tc -s qdisc show dev veth-a
~~~

RTT sẽ tăng xấp xỉ phần delay đã thêm vào chiều đi, cộng với thời gian xử lý và chiều về. Nếu thêm delay ở cả veth-a và veth-b, cả request và reply đều chịu delay, nên RTT tăng gần gấp đôi tổng delay một chiều.

Độ trễ cố định hữu ích để kiểm thử:

- Timeout kết nối hoặc timeout request.
- TCP throughput khi RTT tăng.
- Cách ứng dụng giữ request đang chờ.
- Thời gian hoàn thành retry hoặc handshake.
- Ảnh hưởng của RTT đến giao thức ứng dụng.

## 6. Tạo jitter bằng delay variation

Mạng thực tế không có độ trễ cố định. Packet liên tiếp có thể đến với thời gian khác nhau do hàng đợi, scheduling, Wi-Fi retransmission hoặc thay đổi tuyến. **Jitter** là biến động thời gian đến/độ trễ giữa các packet.

Netem nhận một giá trị delay và một mức variation:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 100ms 20ms
~~~

Ví dụ này tạo delay trung bình khoảng 100 ms với variation 20 ms theo cách phân phối mặc định của netem. Có thể chọn distribution:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 100ms 20ms distribution normal
~~~

Một số distribution được hỗ trợ gồm uniform, normal, pareto và paretonormal, tùy phiên bản kernel/iproute2. normal mô phỏng biến động tập trung quanh giá trị trung bình; nó không có nghĩa mọi packet đều nằm chính xác trong khoảng ±20 ms.

Jitter hữu ích để kiểm thử:

- Jitter buffer của audio/video.
- Deadline và late packet handling.
- Bộ lọc smoothing/estimator.
- Retry policy và timeout.
- Ứng dụng đồng bộ dữ liệu từ nhiều nguồn.

Đo nhiều mẫu và xem phân vị p50/p95/p99 thay vì kết luận từ một lần ping.

## 7. Tạo packet loss

Netem có thể làm rơi một tỷ lệ packet trên egress:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem loss 1%
~~~

Ví dụ này tạo xác suất drop khoảng 1% theo mô hình ngẫu nhiên. Packet bị drop tại qdisc không được chuyển tiếp qua interface.

Để kết hợp delay và loss:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 50ms loss 1%
~~~

### Loss ngẫu nhiên và loss theo đợt

Loss ngẫu nhiên độc lập là mô hình đơn giản, nhưng mạng thực có thể mất nhiều packet liên tiếp khi queue overflow, radio fade hoặc link bị gián đoạn. Netem hỗ trợ các mô hình loss nâng cao có tương quan/trạng thái ở các phiên bản phù hợp. Ví dụ một cấu hình có correlation:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem loss 1% 25%
~~~

Tham số correlation làm kết quả có phụ thuộc theo trạng thái loss trước đó; nó không phải một tỷ lệ burst chính xác có thể suy ra trực tiếp bằng phép nhân. Để mô phỏng một đường truyền cụ thể, cần đọc cú pháp tc qdisc help netem trên máy đang chạy và đo kết quả thực tế.

### TCP và UDP phản ứng khác nhau

Với TCP:

- Segment bị mất có thể được phát hiện qua duplicate ACK hoặc timeout.
- TCP retransmit byte còn thiếu.
- Congestion control có thể giảm tốc độ gửi.
- Ứng dụng thường nhận byte theo thứ tự, nhưng có thể bị head-of-line blocking khi thiếu segment.

Với UDP:

- UDP không tự retransmit datagram.
- Ứng dụng có thể thấy sequence gap nếu giao thức có sequence number.
- Ứng dụng cần quyết định bỏ, yêu cầu gửi lại, dùng FEC hoặc chấp nhận mất dữ liệu.

## 8. Tạo packet duplication

Netem có thể nhân bản một tỷ lệ packet:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem duplicate 1%
~~~

Khi packet được duplicate, một bản sao bổ sung được đưa vào đường truyền. Đây là cách kiểm thử receiver có xử lý trùng lặp đúng không.

Tác động phụ thuộc transport:

- UDP receiver có thể nhận cùng datagram nhiều lần. Nếu ứng dụng không có message ID/sequence number, thao tác nghiệp vụ có thể bị thực hiện lặp.
- TCP dùng sequence number để nhận biết byte đã nhận. Segment trùng thường không được giao lại thành byte trùng cho ứng dụng; nó có thể dẫn đến ACK lặp hoặc xử lý duplicate ở TCP stack.
- Giao thức ứng dụng trên TCP vẫn có thể nhận request trùng nếu client gửi lại request mới sau timeout. Đó là retry tầng ứng dụng, khác với duplicate TCP segment.

Kiểm thử duplication đặc biệt hữu ích cho UDP command, telemetry, protocol có retry và API cần idempotency key.

## 9. Tạo packet reordering

Packet reordering xảy ra khi packet gửi sau đến receiver trước packet gửi trước. Netem có thể tạo reordering:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 10ms reorder 25% 50%
~~~

Lệnh này kết hợp delay với xác suất reorder. Tham số correlation làm kết quả có tính tương quan theo packet trước; mức reorder quan sát được có thể khác với con số cấu hình do tải, queue và nhịp phát.

Có thể kiểm tra cú pháp và thống kê của qdisc trên hệ thống:

~~~bash
ip netns exec ns-a tc qdisc help netem
ip netns exec ns-a tc -s qdisc show dev veth-a
~~~

### TCP khi packet đến sai thứ tự

TCP receiver dùng sequence number để sắp xếp byte. Nếu segment sau đến trước segment chứa byte còn thiếu:

- TCP có thể giữ segment đến trước trong receive queue.
- Receiver có thể gửi duplicate ACK để báo vị trí byte đang chờ.
- Sender có thể retransmit segment thiếu.
- Ứng dụng chỉ đọc được byte theo thứ tự sau khi khoảng trống được lấp.

Vì vậy, packet capture có thể cho thấy packet out-of-order nhưng ứng dụng TCP vẫn nhận byte đúng thứ tự. Đổi lại, dữ liệu phía sau khoảng trống có thể phải chờ.

### UDP khi packet đến sai thứ tự

UDP không sắp xếp datagram. Ứng dụng nhận datagram theo thứ tự kernel giao chúng lên socket. Nếu thứ tự quan trọng, giao thức ứng dụng phải thêm sequence number/timestamp và có thể dùng reorder buffer với deadline.

## 10. Kết hợp nhiều impairment

Netem cho phép ghép nhiều điều kiện trong một qdisc:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem \
    delay 80ms 15ms distribution normal \
    loss 0.5% \
    duplicate 0.1% \
    reorder 10% 50%
~~~

Cấu hình này tạo một đường thử nghiệm có delay, jitter, loss, duplicate và reordering. Nó phù hợp để kiểm tra ứng dụng có chịu được điều kiện tổng hợp hay không.

Không nên bắt đầu bằng cách bật tất cả impairment cùng lúc. Trình tự dễ chẩn đoán hơn:

1. Đo baseline không impairment.
2. Thêm delay.
3. Thêm jitter.
4. Thêm loss.
5. Thêm duplicate.
6. Thêm reorder.
7. Kết hợp các yếu tố sau khi hiểu tác động riêng của từng yếu tố.

Khi thay đổi nhiều biến một lúc, khó xác định nguyên nhân của một regression.

## 11. Giới hạn hàng đợi netem

Netem cần queue để giữ packet trong thời gian delay hoặc variation. Tham số limit giới hạn số packet có thể xếp hàng:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 100ms limit 1000
~~~

Nếu packet đến nhanh hơn tốc độ qdisc có thể phát và queue đạt giới hạn, packet mới có thể bị drop. Khi đó, loss quan sát được có thể đến từ queue limit chứ không phải tham số loss đã cấu hình.

Một bài test cần ghi lại:

- Delay/jitter đã cấu hình.
- Loss/duplicate/reorder đã cấu hình.
- Queue limit.
- Tốc độ gửi và packet size.
- Số packet qdisc gửi/drop/overlimit.

Không nên tăng limit vô hạn để loại mọi drop. Queue quá lớn có thể tạo latency cao và làm kết quả xa thực tế.

## 12. Quan sát qdisc bằng thống kê

Lệnh sau hiển thị bộ đếm qdisc:

~~~bash
ip netns exec ns-a tc -s qdisc show dev veth-a
~~~

Các trường thường gặp gồm packet/byte đã gửi, số packet drop, overlimit và backlog. Tên/chi tiết có thể khác theo qdisc và phiên bản kernel.

So sánh thống kê trước và sau một bài test:

1. Đọc counter ban đầu.
2. Chạy ping hoặc iperf3 trong khoảng thời gian xác định.
3. Đọc counter lần nữa.
4. Tính delta packet/byte/drop.
5. Đối chiếu với số packet sender gửi và receiver nhận.

Nếu counter qdisc không tăng như kỳ vọng, kiểm tra đúng interface, đúng namespace và đúng chiều egress. Cũng kiểm tra traffic có đi qua qdisc đó hay bị route sang interface khác.

## 13. Kiểm thử RTT và mất gói bằng ping

Ping hữu ích để quan sát RTT và phản hồi ICMP:

~~~bash
ip netns exec ns-a ping -c 50 192.0.2.2
~~~

Với delay 100 ms chỉ trên chiều đi, RTT thường tăng xấp xỉ 100 ms. Nếu đặt delay trên cả hai đầu veth, RTT có thể tăng xấp xỉ 200 ms.

Ping không đo trực tiếp hiệu năng TCP/UDP ứng dụng. ICMP có thể bị xử lý khác với traffic ứng dụng; kết quả cần được đối chiếu với socket metrics và packet capture.

## 14. Kiểm thử TCP bằng iperf3

Mở server trong namespace ns-b ở terminal thứ nhất:

~~~bash
ip netns exec ns-b iperf3 -s
~~~

Ở terminal thứ hai, chạy client trong namespace ns-a:

~~~bash
ip netns exec ns-a iperf3 -c 192.0.2.2 -t 20
~~~

Thử lại sau khi thêm delay/loss. Quan sát:

- Throughput giảm khi RTT tăng hoặc loss xuất hiện.
- Retransmission tăng khi packet loss/reordering tạo tín hiệu mất segment.
- TCP congestion control điều chỉnh tốc độ gửi.
- Kết quả có thể khác giữa một stream và nhiều stream song song.

iperf3 có thể dùng nhiều luồng song song. Khi so sánh, giữ số stream, thời gian, CPU và điều kiện test giống nhau để tránh kết luận sai.

## 15. Kiểm thử UDP bằng iperf3

Chạy UDP server:

~~~bash
ip netns exec ns-b iperf3 -s
~~~

Chạy UDP client với tốc độ mục tiêu:

~~~bash
ip netns exec ns-a iperf3 -c 192.0.2.2 -u -b 5M -t 20
~~~

Tốc độ 5M là ví dụ. Chọn bitrate phù hợp năng lực lab. UDP sender có thể tiếp tục gửi ở tốc độ yêu cầu trong khi receiver bị mất packet; báo cáo của iperf3 giúp quan sát datagram loss và jitter ở tầng ứng dụng đo.

Nếu bitrate vượt năng lực receiver hoặc interface, loss có thể đến từ queue overflow chứ không chỉ netem. Đọc qdisc counters và kiểm tra CPU/network stack để phân biệt.

## 16. Quan sát packet bằng tcpdump và Wireshark

Trong namespace, có thể bắt gói trên veth:

~~~bash
ip netns exec ns-a tcpdump -ni veth-a -vv 'icmp or tcp or udp'
~~~

Hoặc ghi PCAP để phân tích sau:

~~~bash
ip netns exec ns-a tcpdump -ni veth-a -s 0 -w /tmp/netem-test.pcap 'tcp or udp or icmp'
~~~

Trong Wireshark, có thể quan sát:

- TCP retransmission và duplicate ACK.
- TCP out-of-order segment.
- UDP datagram trùng theo payload/sequence.
- Khoảng cách thời gian giữa packet.
- ICMP response và RTT.

Một packet bị netem drop sẽ không xuất hiện ở capture đặt sau điểm drop. Capture ở phía sender trước qdisc và capture ở receiver có thể cho thấy packet đã phát nhưng không đến nơi. Vị trí capture rất quan trọng; NIC offload và virtual interface có thể làm cách hiển thị packet khác nhau.

## 17. Mô phỏng impairment hai chiều

Qdisc netem chỉ áp dụng cho egress của interface nơi nó được gắn. Muốn tạo delay/loss cả hai chiều trong lab:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 50ms loss 0.5%
ip netns exec ns-b tc qdisc replace dev veth-b root netem delay 50ms loss 0.5%
~~~

Khi đó packet từ ns-a sang ns-b chịu qdisc ở veth-a; packet từ ns-b về ns-a chịu qdisc ở veth-b.

Để mô phỏng bất đối xứng, đặt thông số khác nhau trên hai đầu. Ví dụ chiều đi có delay 20 ms, chiều về 100 ms. Bất đối xứng có thể làm RTT, timeout và hiệu năng ACK khác với mô hình đối xứng.

## 18. Impairment ingress trên một máy

Netem gắn vào egress. Nếu chỉ có quyền điều khiển một host và muốn làm chậm traffic đi vào host, có thể chuyển hướng ingress sang một interface ảo IFB rồi gắn netem lên egress của IFB. Cách này cần cấu hình ifb, ingress qdisc và filter mirred; chi tiết phụ thuộc kernel/iproute2.

Trong lab hai namespace, thường đơn giản và rõ ràng hơn khi gắn netem vào egress của namespace đóng vai sender. Khi kiểm thử hệ thống thực, xác định rõ muốn gây impairment trên chiều nào trước khi chọn IFB hay cấu hình ở peer.

Không nhầm ingress của host với egress của peer: cùng một packet, đó là hai góc nhìn của cùng chiều truyền.

## 19. Xóa netem và dọn lab

Trong lab, xóa qdisc netem:

~~~bash
ip netns exec ns-a tc qdisc del dev veth-a root
~~~

Nếu đã đặt netem ở veth-b, xóa tương tự:

~~~bash
ip netns exec ns-b tc qdisc del dev veth-b root
~~~

Sau khi kết thúc, xóa namespace:

~~~bash
ip netns del ns-a
ip netns del ns-b
~~~

Xóa namespace cũng loại bỏ interface veth nằm bên trong namespace. Nếu lệnh tạo lab thất bại giữa chừng, kiểm tra namespace còn tồn tại và xóa những tài nguyên đã tạo.

Trên interface thật, lệnh:

~~~bash
sudo tc qdisc del dev eth0 root
~~~

có thể loại bỏ root qdisc hiện tại, kể cả cấu hình QoS/shaping đã tồn tại trước đó. Chỉ chạy nếu bạn biết chắc qdisc cần xóa và có phương án khôi phục. Trong môi trường production, nên lưu cấu hình ban đầu và có cửa sổ thay đổi được phê duyệt.

## 20. Tác động khác nhau lên TCP và UDP

| Impairment | TCP | UDP |
|---|---|---|
| Delay | RTT tăng; handshake, ACK và request chậm hơn | Datagram đến muộn; deadline có thể bị lỡ |
| Jitter | RTT/ACK timing dao động; có thể ảnh hưởng pacing và timeout | Arrival interval biến động; jitter buffer có thể cần tăng |
| Loss | Retransmission, duplicate ACK, congestion response, throughput giảm | Datagram mất; ứng dụng tự xử lý hoặc bỏ |
| Duplicate | TCP sequence logic loại byte trùng khỏi stream ứng dụng | Ứng dụng có thể nhận datagram trùng |
| Reorder | TCP sắp xếp byte; có thể phát sinh duplicate ACK và head-of-line delay | Datagram có thể được giao sai thứ tự |

Khi đánh giá ứng dụng, cần đo cả transport lẫn trải nghiệm ứng dụng. TCP có thể giữ dữ liệu đúng nhưng làm tăng latency; UDP có thể giữ latency thấp nhưng làm lộ mất gói hoặc reorder cho ứng dụng.

## 21. Thiết kế ma trận kiểm thử

Một ma trận test có thể bắt đầu từ các trường hợp đơn lẻ rồi tăng dần độ khó:

| Test | Cấu hình ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Baseline | Không netem | Throughput, RTT, loss bình thường là bao nhiêu? |
| Delay | delay 100ms | Timeout có đủ dài không? |
| Jitter | delay 100ms 20ms | Buffer/deadline phản ứng thế nào? |
| Loss | loss 1% | TCP retransmit ra sao? UDP mất bao nhiêu datagram? |
| Duplicate | duplicate 1% | Request/command có bị xử lý hai lần không? |
| Reorder | delay 10ms reorder 25% 50% | Parser và sequence handling có đúng không? |
| Hai chiều | Delay/loss trên cả hai veth | Hệ thống phản ứng với RTT và ACK delay thế nào? |
| Kết hợp | Delay + loss + reorder | Hành vi dưới điều kiện tổng hợp có ổn định không? |

Với mỗi test, ghi lại:

- Phiên bản kernel và iproute2.
- Interface/namespace được cấu hình.
- Lệnh tc chính xác.
- Thời gian chạy và bitrate.
- Số packet gửi/nhận/drop.
- RTT, jitter, throughput, retransmission.
- Log ứng dụng, timeout và lỗi.
- Kết quả trước và sau khi bỏ netem.

Lưu cấu hình và kết quả giúp lần chạy sau có thể so sánh. Netem là công cụ mô phỏng xác suất và scheduling, nên kết quả không nhất thiết giống hệt từng packet giữa hai lần chạy.

## 22. Các giới hạn khi dùng netem

- Netem không mô phỏng đầy đủ mọi đặc tính của mạng thật như routing động, radio channel, queue nhiều hop, firewall hay NAT.
- Loss ngẫu nhiên đơn giản không giống mọi mô hình burst loss ngoài thực tế.
- CPU scheduling, packet batching, offload và tải hệ thống có thể làm kết quả quan sát khác dự kiến.
- Qdisc tác động trên egress của interface được gắn; sai chiều sẽ tạo test không đúng mục tiêu.
- Delay queue cần bộ nhớ; queue limit có thể tạo thêm drop.
- Một số tổ hợp tham số hoặc distribution phụ thuộc phiên bản kernel/iproute2.
- Packet capture ở các điểm khác nhau có thể cho kết quả khác nhau vì packet bị drop trước/sau điểm capture.
- Ping/ICMP không đại diện hoàn toàn cho TCP hoặc UDP application traffic.

Netem phù hợp để kiểm thử có kiểm soát và tái hiện lỗi. Nó không thay thế kiểm thử trên môi trường staging hoặc mạng thật có telemetry.

## 23. Những hiểu lầm thường gặp

- **Netem làm chậm toàn bộ máy:** không đúng. Qdisc chỉ tác động traffic egress của interface được cấu hình.
- **Gắn netem trên một interface làm chậm cả hai chiều:** không đúng. Muốn impairment hai chiều, cấu hình egress ở cả hai đầu hoặc dùng cơ chế ingress phù hợp.
- **loss 1% có nghĩa cứ 100 packet sẽ mất đúng một packet:** không đúng. Đây là xác suất theo mô hình, số lượng thực tế có thể dao động.
- **TCP ứng dụng sẽ nhận byte trùng khi netem duplicate segment:** thông thường không. TCP dùng sequence number để loại dữ liệu trùng trong stream.
- **UDP tự sắp xếp datagram sau reorder:** không đúng. UDP không cung cấp ordering.
- **Tăng delay luôn làm throughput giảm theo một tỷ lệ cố định:** không đúng. Kết quả phụ thuộc BDP, window, congestion control, số stream và ứng dụng.
- **Packet không thấy trong capture chắc chắn không được gửi:** có thể capture nằm sau điểm qdisc drop; cần xác định vị trí bắt gói.
- **Xóa netem trên interface thật luôn an toàn:** không đúng. Lệnh xóa root qdisc có thể xóa cấu hình QoS hiện có.
- **Một bài test netem mô phỏng hoàn toàn mạng Internet:** không đúng. Netem mô phỏng một số impairment cụ thể tại một điểm trong đường truyền.

## 24. Ghi nhớ

- Netem là qdisc của Linux traffic control, cấu hình bằng tc.
- Netem tác động lên egress của interface được gắn; xác định chiều packet trước khi test.
- delay tạo độ trễ; delay kèm variation/distribution tạo jitter.
- loss tạo packet loss; loss ngẫu nhiên và loss theo đợt là những mô hình khác nhau.
- duplicate kiểm tra xử lý datagram trùng và idempotency.
- reorder kiểm tra TCP sequence handling và UDP reorder buffer.
- Dùng network namespace và veth để cô lập lab, tránh sửa qdisc của interface production.
- tc -s qdisc show cho biết packet, byte, drop và backlog của qdisc.
- ping đo RTT cơ bản; iperf3 tạo tải TCP/UDP; tcpdump/Wireshark giúp đối chiếu packet.
- TCP retransmission và congestion control có thể che giấu loss nhưng tăng latency; UDP để ứng dụng tự xử lý loss/reorder/duplicate.
- Netem cần queue; limit quá nhỏ có thể gây drop ngoài tham số loss.
- Thay đổi một impairment mỗi lần trước khi kết hợp nhiều yếu tố; ghi lại cấu hình và kết quả.
- Xóa qdisc trong lab và dọn namespace sau test; trên interface thật, kiểm tra cấu hình root qdisc trước khi thay hoặc xóa.

Khi kiểm thử một ứng dụng TCP/UDP, hãy bắt đầu bằng baseline, thêm từng impairment bằng netem và đo cả packet lẫn hành vi ứng dụng. Dùng namespace/veth để tạo môi trường lặp lại, xác nhận đúng chiều egress, theo dõi qdisc counters và dọn lab sau khi hoàn tất. Cách làm này giúp biết ứng dụng chịu được bao nhiêu delay, jitter, loss, duplicate và reorder trước khi lỗi xuất hiện.
