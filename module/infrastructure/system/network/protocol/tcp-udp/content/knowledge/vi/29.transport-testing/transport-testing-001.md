# Thiết kế môi trường lab và sơ đồ hai đầu truyền

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Thiết kế một lab TCP/UDP cô lập với hai endpoint có địa chỉ và vai trò rõ ràng.
- Chọn giữa loopback, network namespace, máy ảo và thiết bị vật lý theo mục tiêu kiểm thử.
- Lập sơ đồ đường đi, địa chỉ IP, subnet, interface, port và điểm capture ở hai đầu.
- Kiểm tra kết nối cơ bản trước khi đo TCP throughput, UDP packet rate, loss và latency.
- Thu thập packet capture đồng thời tại sender và receiver để đối chiếu cùng một luồng.
- Thêm độ trễ, jitter và packet loss có kiểm soát trong lab bằng network emulation.
- Phân biệt kết quả của lab với hành vi trên Internet hoặc hạ tầng production.
- Ghi lại cấu hình, lệnh chạy, thời gian, metrics và điều kiện để có thể lặp lại thí nghiệm.

## 1. Lab hai đầu truyền dùng để kiểm tra điều gì?

Một lab truyền tải cơ bản có hai endpoint:

- **Sender/client:** tạo kết nối hoặc phát datagram, gửi dữ liệu theo kịch bản đã định.
- **Receiver/server:** lắng nghe, nhận dữ liệu và ghi nhận số byte, packet, thời điểm hoặc kết quả ứng dụng.

Hai đầu có thể là hai process trên cùng máy, hai network namespace, hai máy ảo hoặc hai máy vật lý. Chọn cách triển khai theo câu hỏi cần trả lời. Nếu chỉ cần kiểm tra framing hoặc API socket, loopback thường đủ. Nếu cần quan sát routing, interface và capture hai đầu, dùng namespace hoặc VM. Nếu cần đánh giá NIC, offload hoặc hiệu năng phần cứng, phải dùng thiết bị vật lý và kiểm soát đường truyền thực tế.

Lab nên tách biệt với mạng production. Cấu hình thử nghiệm như packet loss, rate limit hoặc thay đổi MTU có thể làm gián đoạn traffic nếu áp dụng nhầm interface. Hãy dùng địa chỉ, interface và namespace dành riêng cho lab; kiểm tra lại đích trước khi chạy lệnh thay đổi network.

~~~mermaid
flowchart LR
    A[Endpoint A<br/>Client / Sender] <-->|TCP hoặc UDP<br/>Lab link| B[Endpoint B<br/>Server / Receiver]
    A --> CA[Capture A]
    B --> CB[Capture B]
    CA --> O[Đối chiếu packet và metrics]
    CB --> O
~~~

Mục tiêu không chỉ là làm cho `connect()` hoặc `ping` thành công. Một lab tốt cho phép xác định packet nào được gửi, packet nào được nhận, dữ liệu ứng dụng có khớp không, và thay đổi điều kiện mạng ảnh hưởng đến TCP/UDP ra sao.

## 2. Chọn mô hình lab phù hợp

| Mô hình | Sơ đồ | Phù hợp khi | Giới hạn |
|---|---|---|---|
| Loopback | Client và server trên `127.0.0.1` hoặc `::1` | Kiểm thử API socket, framing, parser và logic ứng dụng | Không mô phỏng NIC vật lý, router hoặc đường truyền giữa hai host. |
| Hai network namespace | Hai stack mạng logic trên cùng Linux host, nối bằng veth | Kiểm thử IP, route, firewall, TCP/UDP và capture hai phía | Chia sẻ kernel và phần cứng host; không đại diện hoàn toàn cho hai máy độc lập. |
| Hai VM | Client VM ↔ virtual switch ↔ Server VM | Kiểm thử OS riêng, firewall, route và cấu hình dịch vụ | Virtualization, hypervisor và host có thể ảnh hưởng hiệu năng. |
| Hai máy vật lý | Máy A ↔ switch/router ↔ Máy B | Kiểm thử NIC, driver, offload, dây/cáp và thiết bị mạng thật | Cần quản lý thiết bị, cổng switch và rủi ro ảnh hưởng mạng hiện hữu. |
| Lab có router/middlebox | Client ↔ Router/NAT/Firewall ↔ Server | Kiểm thử routing, NAT, ACL, MTU và stateful inspection | Cần thêm cấu hình, điểm capture và quản lý trạng thái thiết bị. |

Chọn mô hình nhỏ nhất vẫn tái hiện được hiện tượng. Không cần dựng router nếu chỉ kiểm tra `read()`/`write()`; nhưng loopback không thể chứng minh một firewall giữa hai host cho phép traffic.

## 3. Sơ đồ logic và kế hoạch địa chỉ

Trước khi tạo lab, ghi rõ các thành phần:

| Thành phần | Ví dụ trong lab | Vai trò |
|---|---|---|
| Client namespace | `ns-client` | Phát TCP/UDP traffic. |
| Server namespace | `ns-server` | Nhận và phản hồi traffic. |
| Client interface | `veth-c` | Interface phía sender. |
| Server interface | `veth-s` | Interface phía receiver. |
| Client IP | `192.0.2.10/24` | Địa chỉ nguồn của client. |
| Server IP | `192.0.2.20/24` | Địa chỉ đích của client. |
| TCP test port | `5201` | Port thử nghiệm của iperf3 TCP. |
| UDP test port | `5201` | Port thử nghiệm của iperf3 UDP. |

Các địa chỉ `192.0.2.0/24` thuộc dải dành cho tài liệu và ví dụ. Trong lab riêng, có thể dùng dải private RFC 1918 khác nếu không xung đột với route đang có. Không dùng địa chỉ ví dụ này làm địa chỉ server Internet.

~~~mermaid
flowchart LR
    subgraph C[Network namespace: ns-client]
        C1[Client process]
        C2[veth-c<br/>192.0.2.10/24]
        C1 --> C2
    end
    subgraph S[Network namespace: ns-server]
        S2[veth-s<br/>192.0.2.20/24]
        S1[Server process]
        S2 --> S1
    end
    C2 <-->|Virtual Ethernet pair| S2
~~~

Hai interface veth được nối trực tiếp nên hai địa chỉ cùng subnet có thể liên lạc mà không cần default gateway. Nếu mục tiêu là kiểm tra routing giữa hai subnet, cần thêm router namespace hoặc VM có interface ở cả hai mạng; không thêm gateway giả vào sơ đồ direct-link.

## 4. Tạo lab hai endpoint bằng Linux network namespace

Network namespace cung cấp stack mạng riêng trên cùng Linux kernel. Mỗi namespace có interface, địa chỉ, route, socket và bảng firewall riêng. Cặp `veth` hoạt động như một dây Ethernet ảo nối hai namespace.

Các lệnh sau tạo lab mới với tên namespace và interface riêng. Chạy trong môi trường Linux thử nghiệm có quyền quản trị:

~~~bash
sudo ip netns add ns-client
sudo ip netns add ns-server

sudo ip link add veth-c type veth peer name veth-s
sudo ip link set veth-c netns ns-client
sudo ip link set veth-s netns ns-server

sudo ip -n ns-client link set lo up
sudo ip -n ns-server link set lo up

sudo ip -n ns-client addr add 192.0.2.10/24 dev veth-c
sudo ip -n ns-server addr add 192.0.2.20/24 dev veth-s

sudo ip -n ns-client link set veth-c up
sudo ip -n ns-server link set veth-s up
~~~

Kiểm tra cấu hình:

~~~bash
sudo ip -n ns-client addr show
sudo ip -n ns-server addr show
sudo ip -n ns-client route show
sudo ip -n ns-server route show
sudo ip netns exec ns-client ip route get 192.0.2.20
~~~

Từ client, kiểm tra IP reachability:

~~~bash
sudo ip netns exec ns-client ping -c 4 192.0.2.20
~~~

Nếu ping thất bại, kiểm tra interface state, địa chỉ, prefix, firewall và route trước khi chạy TCP/UDP benchmark. ICMP có thể bị chặn riêng; ping thất bại không tự chứng minh TCP/UDP cũng thất bại. Trong lab direct-link này, route đến `192.0.2.20` phải đi qua `veth-c`.

### Dọn lab sau khi hoàn tất

Khi không còn process hoặc capture cần dùng, xóa hai namespace:

~~~bash
sudo ip netns del ns-client
sudo ip netns del ns-server
~~~

Các veth thuộc namespace sẽ được giải phóng cùng namespace. Chỉ chạy lệnh dọn với đúng tên namespace của lab; không xóa namespace hoặc interface đang phục vụ workload khác.

## 5. Kiểm tra TCP và UDP bằng iperf3

`iperf3` tạo traffic đo throughput TCP hoặc UDP giữa hai endpoint. Nó hữu ích để kiểm tra đường truyền độc lập với logic của ứng dụng cụ thể.

Mở server iperf3 trong terminal thứ nhất:

~~~bash
sudo ip netns exec ns-server iperf3 -s -B 192.0.2.20 -p 5201
~~~

Trong terminal thứ hai, chạy TCP từ client:

~~~bash
sudo ip netns exec ns-client iperf3 -c 192.0.2.20 -p 5201 -t 10
~~~

Thử nhiều luồng TCP song song:

~~~bash
sudo ip netns exec ns-client iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 4
~~~

Thử UDP với bitrate mục tiêu và datagram payload 1.200 byte:

~~~bash
sudo ip netns exec ns-client iperf3 -c 192.0.2.20 -p 5201 -u -b 5M -l 1200 -t 10
~~~

Với UDP, server và client iperf3 phải dùng cùng port; server iperf3 có thể nhận test UDP trên listener đã chạy. Kiểm tra output phía client và server để xem bitrate, jitter và datagram loss. `-b 5M` là bitrate mục tiêu minh họa, không phải giá trị phù hợp cho mọi link. Nếu server chỉ chạy một phiên test tại một thời điểm, chạy từng bài test tuần tự để output không bị trộn.

iperf3 đo năng lực của đường truyền và socket trong điều kiện lab. Nó không đo trực tiếp latency của nghiệp vụ, độ đúng framing của protocol riêng hoặc thời gian xử lý bên trong ứng dụng. Với UDP, bitrate gửi đặt cao hơn khả năng nhận có thể tạo loss; điều đó là một kết quả đo cần diễn giải, không nhất thiết là lỗi iperf3.

## 6. Kiểm tra bằng socket tool và ứng dụng mẫu

Sau khi xác nhận đường truyền cơ bản, dùng một công cụ đơn giản để kiểm tra port và chiều dữ liệu:

- `nc`/`ncat` có thể mở TCP listener hoặc gửi dữ liệu đến TCP endpoint.
- `socat` có thể nối socket với terminal, file hoặc process để quan sát byte.
- Một chương trình client/server nhỏ có thể kiểm tra framing, encoding, timeout và cách xử lý EOF.
- Với UDP, công cụ phải gửi và nhận datagram riêng; việc `connect()` trên UDP socket không tạo TCP-style handshake.

Ví dụ TCP listener đơn giản bằng netcat (cú pháp có thể khác giữa các bản netcat):

~~~bash
# Server namespace, terminal thứ nhất
sudo ip netns exec ns-server nc -l 5202

# Client namespace, terminal thứ hai
sudo ip netns exec ns-client nc 192.0.2.20 5202
~~~

Gõ một dòng ở client để xem byte xuất hiện ở server. Một số bản netcat dùng `nc -l -p 5202` thay cho `nc -l 5202`; xem `nc -h` của bản cài đặt. Ví dụ này kiểm tra một luồng TCP đơn giản, chưa kiểm tra giao thức ứng dụng phức tạp.

Với UDP, cú pháp listener/sender khác nhau giữa netcat implementations. Nếu dùng công cụ này, xác minh chế độ UDP và cách bind port trước. iperf3 hoặc một chương trình UDP nhỏ có thể tạo kết quả lặp lại rõ hơn.

## 7. Capture đồng thời ở sender và receiver

Để biết packet có rời client và đến server hay không, capture tại cả hai interface trong cùng một lần test.

Mở capture phía client:

~~~bash
sudo ip netns exec ns-client tcpdump -i veth-c -nn -s 0 \
  'host 192.0.2.20' -w client.pcap
~~~

Mở capture phía server trong terminal khác:

~~~bash
sudo ip netns exec ns-server tcpdump -i veth-s -nn -s 0 \
  'host 192.0.2.10' -w server.pcap
~~~

Sau đó chạy một test TCP hoặc UDP. Dừng hai capture bằng `Ctrl+C` và lưu thống kê cuối của tcpdump, đặc biệt số packet bị drop bởi kernel. Capture filter `host` giữ cả TCP và UDP giữa hai endpoint; nếu chỉ muốn một protocol, thêm `tcp` hoặc `udp` vào filter.

Các câu hỏi cần trả lời:

1. Sender capture có thấy packet rời interface không?
2. Receiver capture có thấy cùng packet không?
3. Với TCP, sequence/ACK có tiến triển và có retransmission không?
4. Với UDP, số datagram gửi và nhận có chênh lệch không?
5. Có packet bị cắt do snap length hoặc capture drops không?
6. Hai capture có cùng timestamp basis và interface đúng không?

Trong lab namespace trên cùng host, hai capture dùng cùng clock host nên việc đối chiếu timestamp đơn giản hơn. Khi hai endpoint ở hai máy riêng, cần đồng bộ thời gian bằng NTP/PTP hoặc đo RTT tại một đầu; không trừ timestamp wall clock giữa hai máy khi chưa biết clock offset.

## 8. Thêm độ trễ, jitter và packet loss có kiểm soát

Linux `tc netem` có thể mô phỏng một số đặc tính của đường truyền trên egress interface. Vì veth chỉ là một liên kết lab, có thể gắn qdisc vào interface namespace để tạo điều kiện thử nghiệm mà không thay đổi NIC production.

Ví dụ thêm độ trễ 50 ms với biến thiên 10 ms và loss ngẫu nhiên 1% theo chiều client → server:

~~~bash
sudo ip netns exec ns-client tc qdisc replace dev veth-c root netem \
  delay 50ms 10ms loss 1%
~~~

Qdisc ở `veth-c` tác động traffic đi ra từ client. Nếu muốn mô phỏng điều kiện tương tự ở chiều server → client, thêm qdisc trên `veth-s`:

~~~bash
sudo ip netns exec ns-server tc qdisc replace dev veth-s root netem \
  delay 50ms 10ms loss 1%
~~~

Thử nghiệm reorder có thể dùng cấu hình riêng, chẳng hạn:

~~~bash
sudo ip netns exec ns-client tc qdisc replace dev veth-c root netem \
  delay 20ms reorder 10% 50%
~~~

Không nên ghép quá nhiều tham số ngay từ lần đầu. Thêm một yếu tố tại một thời điểm, chạy baseline trước, sau đó lặp lại với một thay đổi để biết yếu tố nào làm kết quả khác đi. `netem` mô phỏng xác suất và hàng đợi theo cấu hình; nó không tái tạo đầy đủ hành vi của Internet, radio link hoặc router phần cứng.

Xóa qdisc sau khi kiểm thử:

~~~bash
sudo ip netns exec ns-client tc qdisc del dev veth-c root
sudo ip netns exec ns-server tc qdisc del dev veth-s root
~~~

Nếu qdisc chưa tồn tại, lệnh delete có thể trả lỗi. Kiểm tra bằng `tc qdisc show dev veth-c` hoặc `tc qdisc show dev veth-s`. Luôn xóa impairment trước khi chạy baseline cuối cùng.

## 9. Kiểm tra MTU và kích thước packet

MTU là kích thước tối đa của IP packet mà một interface có thể truyền trên link mà không cần phân mảnh ở lớp IP. Tunnel và encapsulation có thể làm giảm MTU hiệu dụng. Handshake TCP thường dùng packet nhỏ nên có thể thành công dù payload lớn bị lỗi do MTU/PMTUD.

Trong lab, có thể giảm MTU hai đầu để quan sát ảnh hưởng:

~~~bash
sudo ip -n ns-client link set dev veth-c mtu 1400
sudo ip -n ns-server link set dev veth-s mtu 1400
~~~

Kiểm tra MTU:

~~~bash
sudo ip -n ns-client link show veth-c
sudo ip -n ns-server link show veth-s
~~~

Với IPv4, thử ping không phân mảnh với payload ICMP phù hợp. Ví dụ MTU 1400 cần payload 1372 byte vì IPv4 header thường 20 byte và ICMP header 8 byte khi không có IP options:

~~~bash
sudo ip netns exec ns-client ping -M do -s 1372 -c 3 192.0.2.20
~~~

Đây là phép thử IPv4 trong lab đơn giản. IPv6 không dùng cờ DF theo cách này; công cụ và giới hạn payload khác nhau. Ping thành công không chứng minh mọi TCP/UDP payload đều hoạt động, nhưng ping thất bại với thông báo MTU có thể giúp nhận diện giới hạn packet size.

## 10. Ma trận kiểm thử TCP và UDP

Một lab có giá trị cần ma trận kiểm thử thay vì chỉ một lần ping hoặc iperf:

| Bài test | TCP | UDP | Chỉ số cần ghi |
|---|---|---|---|
| Baseline không impairment | Throughput và retransmission | Bitrate nhận, jitter và loss | Throughput, CPU, RTT, packet count |
| Tăng RTT | Throughput khi RTT cao | RTT ứng dụng và jitter | RTT, bytes in flight, bitrate |
| Thêm loss | Retransmission và giảm congestion window | Datagram loss và tác động ứng dụng | Loss, retransmission, throughput |
| Tăng bitrate gửi | TCP tự điều tiết theo congestion/flow control | Quan sát receiver drop khi sender vượt năng lực | Send/receive rate, queue, drop |
| Tăng payload | Framing, segmentation và MSS | Datagram size, fragmentation/truncation | Payload size, packet count, errors |
| Nhiều luồng | Fairness và tổng throughput | Nhiều sender/flow cạnh tranh | Per-flow throughput, latency, CPU |
| Ngắt một đầu | FIN/RST và phục hồi kết nối | Socket/session timeout | Close reason, reconnect, timeout |

Mỗi test chỉ nên thay đổi một biến chính. Ví dụ, khi kiểm tra loss, giữ nguyên RTT, bitrate, payload size và số luồng để có thể so sánh với baseline.

## 11. Ghi nhận kết quả để lặp lại thí nghiệm

Với mỗi lần chạy, lưu một record có cấu trúc:

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã duy nhất cho lần chạy. |
| Ngày giờ | Timestamp UTC và nguồn đồng bộ thời gian. |
| Topology | Namespace/VM/host, sơ đồ interface và đường đi. |
| Endpoint | Source/destination IP, port và protocol. |
| Tool/version | Phiên bản iperf3, tcpdump, kernel, OS hoặc ứng dụng. |
| Network condition | MTU, delay, jitter, loss, reorder, rate limit và hướng áp dụng. |
| Workload | Duration, bitrate, payload size, số luồng và số kết nối. |
| Result | Throughput, packet loss, jitter, RTT, retransmission và CPU. |
| Capture | Tên file pcap, interface, filter và packet drop counters. |
| Notes | Lỗi, thay đổi cấu hình và các yếu tố có thể ảnh hưởng kết quả. |

Giữ file capture gốc bất biến. Nếu cần lọc hoặc chỉnh timestamp, tạo file dẫn xuất và ghi lại lệnh đã dùng. Không chỉ lưu ảnh chụp màn hình kết quả vì khó kiểm tra lại packet và tính toán.

## 12. Diễn giải kết quả đúng phạm vi

Một lab namespace nối trực tiếp bằng veth có thể cho throughput cao và RTT rất thấp vì hai endpoint cùng chạy trên một host. Kết quả này hữu ích để kiểm tra logic TCP/UDP, nhưng không đại diện cho WAN, Wi-Fi, NIC vật lý hoặc đường truyền có router.

Khi so sánh TCP và UDP:

- TCP iperf3 thường cố gắng sử dụng năng lực đường truyền và tự điều chỉnh theo congestion control; kết quả phụ thuộc RTT, loss, window, CPU và số luồng.
- UDP iperf3 phát theo bitrate mục tiêu đã đặt; nếu mục tiêu vượt khả năng đường truyền/receiver, loss có thể tăng.
- UDP loss trong test không tự cho biết packet mất ở router, NIC hay socket queue; cần đối chiếu capture và counters hai đầu.
- Throughput của một test đơn không dự đoán chính xác hiệu năng ứng dụng có TLS, framing, database hoặc xử lý CPU.
- Kết quả phải ghi rõ kích thước payload, thời lượng, số luồng, impairment và điểm đo.

Không kết luận “UDP nhanh hơn TCP” hoặc “TCP chậm hơn UDP” từ hai test có bitrate, workload hoặc tiêu chí khác nhau. Hãy so sánh cùng điều kiện và nêu rõ metric đang đo.

## 13. An toàn và vệ sinh lab

Trước khi bắt đầu:

- Xác nhận tên namespace, interface và IP thuộc lab.
- Không gắn `tc netem`, thay MTU hoặc thay firewall rule vào interface production.
- Không dùng source/destination IP ngoài phạm vi được phép kiểm thử.
- Giới hạn thời gian và bitrate để không gây tải quá mức lên host.
- Không capture payload nhạy cảm; bảo vệ pcap vì file có thể chứa thông tin đăng nhập hoặc dữ liệu cá nhân.
- Dừng listener, client và capture sau test.
- Xóa qdisc impairment và namespace lab khi không còn cần.
- Ghi lại cấu hình đã thay đổi và xác nhận môi trường trở về trạng thái ban đầu.

Nếu dùng VM hoặc máy vật lý trong mạng dùng chung, cần phối hợp với người quản trị để chọn VLAN, port, firewall rule và khung giờ phù hợp. Chỉ chạy test có kiểm soát trên các endpoint được phép.

## 14. Những nhầm lẫn thường gặp

- **“Ping thành công nghĩa là TCP/UDP service hoạt động.”** Ping chỉ kiểm tra ICMP reachability; port và protocol ứng dụng cần test riêng.
- **“TCP connect thành công nghĩa là ứng dụng sẵn sàng.”** Handshake có thể hoàn tất trước khi server accept, đọc hoặc xử lý request.
- **“Một capture ở sender đủ chứng minh receiver đã nhận.”** Cần capture hoặc telemetry tại receiver và kiểm tra capture drops.
- **“Namespace lab giống hai máy vật lý.”** Hai namespace chia sẻ kernel và phần cứng host; offload, scheduler và NIC vật lý khác biệt.
- **“netem mô phỏng chính xác Internet.”** Nó tạo impairment ở một qdisc egress; topology, routing, radio, queueing và hành vi thiết bị thật phức tạp hơn.
- **“UDP loss trong iperf3 luôn là loss trên đường truyền.”** Datagram có thể bị drop ở NIC, kernel receive queue, socket hoặc process nhận.
- **“MTU 1400 chỉ cần đổi ở một đầu.”** Link test nên đặt MTU nhất quán trên hai interface và kiểm tra đường đi; các tunnel/router thực tế có thể có MTU riêng.
- **“Throughput cao nhất là kết quả tốt nhất.”** Ứng dụng có thể ưu tiên latency, jitter, loss, fairness hoặc độ ổn định hơn throughput cực đại.
- **“Có thể để impairment sau khi test.”** Qdisc còn tồn tại sẽ tiếp tục ảnh hưởng traffic đi qua interface đó; cần kiểm tra và dọn.

## Ghi nhớ

Một lab TCP/UDP đáng tin cậy cần hai endpoint, sơ đồ interface/IP/port, đường đi và điểm capture được xác định trước. Chọn loopback để kiểm tra API, network namespace hoặc VM để kiểm tra stack và routing, và máy vật lý khi cần đo NIC/đường truyền thật. Xác nhận địa chỉ, route và reachability trước khi chạy iperf3 hoặc ứng dụng mẫu. Capture đồng thời ở sender và receiver để đối chiếu packet; với hai host riêng, đồng bộ clock trước khi so sánh timestamp. Thêm delay, jitter, loss hoặc MTU change từng yếu tố một trong môi trường cô lập, sau đó dọn qdisc và lab. Ghi đầy đủ topology, tool/version, workload, impairment, metrics và capture để người khác có thể lặp lại. Diễn giải kết quả trong đúng phạm vi của môi trường đã thử nghiệm.
