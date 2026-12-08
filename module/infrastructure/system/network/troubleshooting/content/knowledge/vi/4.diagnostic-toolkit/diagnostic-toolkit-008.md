# Dùng iperf3 để đo thông lượng trong điều kiện thử nghiệm được xác định

Khi người dùng báo “tải tệp rất chậm” hoặc “đường truyền 1 Gbit/s chỉ đạt vài trăm Mbit/s”, kỹ sư mạng cần định lượng hiện tượng trước khi sửa cấu hình. **iperf3** tạo lưu lượng thử giữa hai thiết bị để đo thông lượng và một số đặc tính truyền dữ liệu. Số đo chỉ có ý nghĩa khi ghi rõ **hai đầu đo, đường đi, giao thức, chiều truyền, thời lượng, số luồng và tải nền**. Một kết quả iperf3 cao không chứng minh toàn bộ ứng dụng nhanh; một kết quả thấp chưa chứng minh router hay firewall hỏng.

Bài học thuộc chương **Bộ công cụ** của module **NETWORK_TROUBLESHOOTING**. Người học sẽ lập kế hoạch đo có thể lặp lại, thực hành TCP/UDP hai chiều, đọc chỉ số receiver/sender, retransmissions, loss, jitter, khoanh vùng vấn đề cùng DNS/IP/routing, packet capture và log. Mục đích là xây dựng bằng chứng kỹ thuật thay vì thay đổi cấu hình theo phỏng đoán.

## 1. iperf3 là gì? Những gì con số đo đại diện

iperf3 vận hành theo mô hình **client–server**. Máy server nhận phiên điều khiển; máy client chủ động kết nối và bắt đầu phép thử. Mặc định phép thử dùng **TCP, dữ liệu client → server**. Có thể đảo chiều dữ liệu bằng tùy chọn -R hoặc dùng **UDP** với tốc độ phát đã định. Server iperf3 không đồng nghĩa với máy chủ của ứng dụng cần điều tra.

| Chỉ số | Cách đọc | Giới hạn khi kết luận |
| --- | --- | --- |
| Throughput / Bitrate | Lượng dữ liệu iperf3 truyền mỗi đơn vị thời gian, thường Mbits/sec hoặc Gbits/sec | Không đồng nhất với tốc độ tải web, tốc độ đĩa hoặc tốc độ danh định nhà mạng |
| Link rate | Tốc độ một kết nối vật lý đã thương lượng, ví dụ 1 Gbit/s | Thông lượng ứng dụng thấp hơn vì overhead và điều kiện mạng |
| TCP Retr | Số segment truyền lại được TCP phía gửi báo cáo | Không cho biết chính xác gói bị mất ở hop nào; reordering cũng có thể liên quan |
| UDP loss | Datagram bị thiếu tại receiver trong quá trình thử | Phải đọc thống kê **receiver**, không chỉ bitrate sender |
| UDP jitter | Mức biến thiên thời gian đến giữa các datagram theo phép đo | Không thay thế RTT, one-way delay hoặc chất lượng cuộc gọi thực |
| Direction | Hướng phát dữ liệu: mặc định client → server; -R server → client | Chiều đi và chiều về có thể khác routing, shaping, congestion và policy |

Thông lượng ứng dụng chịu giới hạn bởi đường truyền yếu nhất, RTT, congestion window, TCP congestion control, MTU/MSS, tunnel, QoS, NAT, CPU, NIC, driver và lưu lượng cạnh tranh. Vì vậy **chỉ so sánh các phép thử tương đương**. Chẳng hạn, một đường Ethernet 1 Gbit/s thường không thể đạt thông lượng ứng dụng đúng 1.000 Mbit/s do overhead; cũng không có một ngưỡng tuyệt đối đúng cho mọi MTU, VLAN hay VPN.

### Minh họa ranh giới phép đo

~~~mermaid
flowchart LR
    A["Máy client 10.30.0.10<br/>VLAN người dùng"] --> B["Switch A"]
    B --> C["Router / Firewall"]
    C --> D["Switch B"]
    D --> E["Server iperf3<br/>10.30.0.20"]
    A -. "TCP/UDP mặc định" .-> E
    E -. "-R đảo chiều dữ liệu" .-> A
~~~

Nếu chạy hai máy cùng VLAN, lưu lượng **có thể không qua router/firewall** đang nghi vấn. Muốn điều tra chặng WAN chi nhánh, đặt hai đầu đo sao cho đường đi thực sự qua chặng ấy, sau đó so sánh với nguồn khác tới cùng đích.

## 2. Mẫu hồ sơ thử nghiệm: xác định điều kiện trước khi đo

Trước khi chạy iperf3, ghi thông tin dưới đây vào ticket. Các địa chỉ chỉ dùng minh họa trong phòng lab được cấp phép.

| Trường | Ví dụ | Vai trò |
| --- | --- | --- |
| Câu hỏi | Xác minh thông lượng giữa VLAN 30 và VLAN 40 | Có mục tiêu rõ ràng |
| Nguồn client | 10.30.0.10, Linux, NIC 1 Gbit/s | Đầu gửi mặc định |
| Đích server | 10.30.0.20, Linux, NIC 1 Gbit/s | Đầu nhận mặc định |
| Topology | VLAN 30 → router/firewall → VLAN 40 | Xác định chặng được kiểm tra |
| Giao thức | TCP trước, UDP khi cần đo loss/jitter | Tránh lẫn ý nghĩa chỉ số |
| Chiều | Client → server, sau đó server → client | Phát hiện bất đối xứng |
| Thời lượng | 30 giây, thống kê mỗi 5 giây | Giảm ảnh hưởng dao động tức thời |
| TCP streams | 1 để lập baseline; thử 4 để đối chứng | Đo đơn luồng và tổng nhiều luồng |
| UDP bitrate | Bắt đầu mức thấp được phê duyệt | Không gây nghẽn không cần thiết |
| Điều kiện nền | Giờ đo, VPN, QoS, NAT, link speed, tải CPU | Giải thích vì sao các lần đo khác nhau |
| Lưu kết quả | Lệnh nguyên văn, timestamp, output/JSON, log | Có thể tái hiện và kiểm chứng |

**Nguyên tắc thử nghiệm:** thay **một biến tại một thời điểm**. Nếu cùng lúc đổi server, giao thức, số luồng và mạng Wi-Fi, thay đổi thông lượng không chỉ ra được nguyên nhân. Chạy trong khung giờ và mức tải được cho phép: TCP mặc định có thể cố dùng hết dung lượng khả dụng; UDP tốc độ cao có thể gây mất gói cho dịch vụ đang dùng mạng. Giới hạn nguồn được phép truy cập server iperf3, không mở dịch vụ thử nghiệm công khai trên Internet.

## 3. Chuẩn bị và xác minh kết nối điều khiển

Máy client mẫu có IP **10.30.0.10**; máy server có IP **10.30.0.20**. Cài iperf3 từ nguồn phần mềm được tổ chức chấp thuận trên cả hai đầu. Kiểm tra phiên bản vì một số tùy chọn và định dạng thống kê có thể khác theo phiên bản.

~~~bash
iperf3 --version
iperf3 --help
~~~

Trên Linux client, xác định route và địa chỉ nguồn dự kiến:

~~~bash
date -Is
ip address show
ip route get 10.30.0.20
~~~

Trên Windows PowerShell, có thể kiểm tra đường đi và cổng:

~~~powershell
Get-Date -Format o
ipconfig /all
route print
Test-NetConnection 10.30.0.20 -Port 5201
~~~

Lệnh kiểm tra TCP cổng 5201 chỉ có thể thành công **sau khi** server lắng nghe và chính sách mạng cho phép. Khi lập baseline có thể dùng IP để tách bài toán DNS khỏi thông lượng; nếu bài toán gốc liên quan hostname, vẫn phải kiểm tra phân giải DNS thành IP nào, từ resolver nào và vào thời điểm nào.

### Khởi chạy server

Trên **10.30.0.20**, mở terminal và chạy:

~~~bash
iperf3 --server --bind 10.30.0.20 --port 5201
~~~

Tùy chọn --bind chọn địa chỉ server thực sự sở hữu; --port chỉ cổng lắng nghe. iperf3 mặc định dùng **cổng TCP 5201** để điều khiển; khi đo UDP, ngoài kênh TCP điều khiển còn cần chính sách cho phép dữ liệu **UDP** qua cổng thử nghiệm (thường cùng số cổng 5201).

Kiểm tra listener trên Linux:

~~~bash
ss -ltn | grep ':5201'
~~~

Nếu client không kết nối được, kiểm tra IP, route hai chiều, cổng server, địa chỉ --bind, host firewall, ACL, NAT và log. “Connection refused” thường khác “timeout”: refusal có thể do đầu đích hoặc thiết bị trung gian chủ động từ chối, còn timeout cho thấy client không nhận phản hồi đúng hạn. **Cả hai chưa phải số đo thông lượng.**

## 4. TCP một luồng: phép đo baseline

Từ client **10.30.0.10** chạy:

~~~bash
iperf3 --client 10.30.0.20 --port 5201 \
  --time 30 --interval 5 --omit 3
~~~

| Tùy chọn | Ý nghĩa |
| --- | --- |
| -c, --client | Địa chỉ server thử nghiệm |
| -p, --port | Cổng điều khiển server |
| -t, --time | Thời gian phép thử theo giây |
| -i, --interval | Khoảng cách xuất số đo |
| -O, --omit | Bỏ qua phần thống kê đầu phiên để giảm ảnh hưởng TCP slow start |

Kết quả **minh họa** (không phải kết quả thực tế của hệ thống nào):

~~~text
[ ID] Interval           Transfer       Bitrate          Retr
[  5]   3.00-33.00 sec    3.28 GBytes    939 Mbits/sec       2   sender
[  5]   3.00-33.00 sec    3.27 GBytes    936 Mbits/sec           receiver
~~~

Đọc **Bitrate** theo đơn vị bit/giây, không nhầm với byte/giây: 800 Mbit/s tương đương 100 MB/s trước overhead và giới hạn ứng dụng. **Transfer** là tổng dữ liệu do iperf3 báo cáo trong khoảng; **Retr** phía gửi là tín hiệu kiểm tra thêm tình trạng truyền lại. So sánh cả dòng sender và receiver, chú ý phần thời gian đã bỏ qua và phiên bản công cụ.

Không kết luận “mạng bị rớt gói tại router” chỉ vì Retr khác 0. Cần đối chiếu capture, TCP statistics, interface errors/discards, RTT, CPU và lưu lượng nền. iperf3 sinh dữ liệu trong bộ nhớ, nên không dùng kết quả này để đánh giá trực tiếp tốc độ ổ đĩa.

### Thử chiều server → client

Vẫn thực thi từ client, thêm tùy chọn **-R**:

~~~bash
iperf3 -c 10.30.0.20 -R -t 30 -i 5 -O 3
~~~

Server sẽ **phát dữ liệu** về client. Nếu chiều client→server đạt 900 Mbit/s nhưng chiều ngược chỉ 200 Mbit/s, có thể tồn tại khác biệt về route, policy, policing/shaping, congestion hoặc CPU đầu nhận. Phải kiểm tra các tín hiệu liên quan trước khi sửa firewall.

### Một luồng so với nhiều luồng

~~~bash
iperf3 -c 10.30.0.20 -P 4 -t 30 -i 5 -O 3
~~~

**-P 4** tạo bốn luồng song song. Đường WAN có RTT cao đôi khi cho tổng bốn luồng vượt xa một luồng vì mỗi kết nối chịu giới hạn cửa sổ TCP hoặc chính sách riêng. Nhưng nếu ứng dụng thực tế chỉ mở một kết nối, tổng thông lượng bốn luồng **không đại diện** cho trải nghiệm ứng dụng đó.

Ghi ba cấu hình riêng biệt để so sánh:

~~~text
T1: TCP, client -> server, P=1, t=30s, omit=3s
T2: TCP, client -> server, P=4, t=30s, omit=3s
T3: TCP, server -> client (-R), P=1, t=30s, omit=3s
~~~

## 5. UDP: bitrate mục tiêu, mất gói và jitter

TCP dùng cơ chế phản hồi và điều tiết tốc độ; với UDP, iperf3 phát theo **bitrate mục tiêu**. Nếu đặt tốc độ cao hơn khả năng đường đi hoặc đầu nhận, gói có thể bị drop. Do đó đánh giá UDP phải xem **kết quả receiver**, không lấy dòng sender làm khả năng truyền thành công.

Thí nghiệm giới hạn **20 Mbit/s** với datagram payload 1200 byte:

~~~bash
iperf3 -c 10.30.0.20 --udp --bitrate 20M \
  --length 1200 --time 30 --interval 5
~~~

| Tùy chọn | Ý nghĩa |
| --- | --- |
| -u, --udp | Phép đo dữ liệu UDP |
| -b, --bitrate | Mục tiêu phát, ở đây 20 Mbit/s |
| -l, --length | Kích thước block/datagram do công cụ gửi |
| -t, -i | Thời gian và chu kỳ xuất số đo |

Kích thước 1200 byte là một **lựa chọn thử nghiệm**, không phải khẳng định path MTU nào cũng chứa được. Header IP/UDP, VLAN, VPN và tunnel làm thay đổi kích thước trên đường truyền; nếu nghi fragmentation phải đo path MTU và thử kích thước khác trong phép đo riêng.

Ví dụ kết quả **minh họa**:

~~~text
[ ID] Interval          Transfer     Bitrate         Jitter    Lost/Total Datagrams
[  5]  0.00-30.00 sec    71.5 MBytes  20.0 Mbits/sec   0.000 ms  0/62500 (0%) sender
[  5]  0.00-30.00 sec    70.8 MBytes  19.8 Mbits/sec   1.800 ms  580/62500 (0.93%) receiver
~~~

Ở ví dụ, sender đạt **20 Mbit/s**, nhưng receiver chỉ nhận **19,8 Mbit/s** và báo loss. Giá trị jitter đo sự biến thiên thời gian đến giữa các datagram, **không phải ping latency**. Các số chỉ minh họa cách đọc, không phải chuẩn để kết luận mạng nào đạt hoặc không đạt.

Lập một dãy **mức tải tăng dần được cấp phép**, chẳng hạn 5 → 10 → 20 → 40 Mbit/s, giữ nguyên thời lượng và kích thước datagram. Ghi bitrate sender/receiver, lost_percent, jitter, CPU và counters của NIC, router, queue. Nếu thấy loss tăng mạnh khi tăng mức tải, chưa thể biết drop tại switch, firewall, tunnel hay máy nhận. Phải kiểm chứng ở nhiều điểm đo.

Chỉ số UDP không thay thế phép đo RTT, one-way delay với đồng bộ thời gian hoặc đánh giá trực tiếp thoại/video theo codec, jitter buffer và traffic thực.

## 6. Lưu bằng chứng và làm báo cáo có thể kiểm tra

iperf3 hỗ trợ **-J** để xuất JSON. Dùng tên file gắn với chiều truyền và cấu hình:

~~~bash
iperf3 -c 10.30.0.20 -t 30 -i 5 -O 3 -J \
  > tcp-client-to-server-baseline.json

iperf3 -c 10.30.0.20 -R -t 30 -i 5 -O 3 -J \
  > tcp-server-to-client-baseline.json

iperf3 -c 10.30.0.20 -u -b 20M -l 1200 -t 30 -J \
  > udp-20m-baseline.json
~~~

JSON thường có các nhóm thông tin **start**, **intervals** và **end**. TCP cần đọc bitrate receiver/sender, retransmissions nếu được cung cấp; UDP cần đọc phần receiver, lost_percent, jitter_ms và số datagram. Cấu trúc các trường con có thể thay đổi theo phiên bản/cấu hình; kiểm tra file thực trước khi tự động trích xuất.

Mẫu biên bản:

~~~text
Mã sự cố / phép đo:
Mục tiêu chẩn đoán, triệu chứng hiện tại:
Thời gian bắt đầu/kết thúc và múi giờ:
Client: IP, OS, version iperf3, NIC speed, CPU:
Server: IP, OS, version iperf3, NIC speed, CPU:
Đường đi, VLAN/VPN/NAT, QoS, MTU, tải nền:
Lệnh đã dùng nguyên văn:
Giao thức, hướng, cổng, số luồng, thời gian, bitrate UDP:
Sender/receiver throughput:
TCP Retr hoặc UDP loss/jitter:
Counters giao diện / packet capture / log liên quan:
File stdout hoặc JSON được lưu:
Kết luận đã được chứng minh:
Giả thuyết chưa kiểm chứng và phép thử tiếp theo:
~~~

Nên đo lặp lại vài lần dưới điều kiện tương đương, lưu cả biến thiên thay vì chọn số cao nhất. Nếu cần khẳng định kết quả đã cải thiện sau thay đổi, đo lại **cùng hai host, cùng chiều, giao thức, tham số, khung giờ tương đương** và xác minh trên ứng dụng thật.

## 7. Ba tình huống điều tra có đối chứng

### Tình huống A — Chi nhánh A upload chậm, B bình thường

**Triệu chứng giả định:** từ 14:00, người dùng chi nhánh A upload dữ liệu chậm; B không phản ánh lỗi. Kỹ sư đặt một server iperf3 tại trung tâm dữ liệu, thử TCP P=1, t=30 giây với hai máy nguồn.

| Phép đo minh họa | Chiều | Receiver bitrate | Retr phía gửi |
| --- | --- | ---: | ---: |
| A1 | Chi nhánh A → DC | 78 Mbit/s | 30 |
| B1 | Chi nhánh B → DC | 510 Mbit/s | 0 |
| A2 | DC → A qua -R | 430 Mbit/s | 1 |

**Điều có thể nói:** chiều A→DC thấp hơn chiều DC→A và nguồn B→DC trong điều kiện đo. **Chưa thể nói:** WAN A hỏng hoặc firewall A là nguyên nhân gốc. Có thể chi nhánh A dùng hợp đồng upload 100 Mbit/s, nguồn A đang CPU cao, có policing theo chiều, hoặc lưu lượng nền chiếm đường truyền.

**Điều tra tiếp:** ghi link speed, giới hạn được cấp, CPU, routing chiều đi/về; xem interface discard, queue drop, shaping counters và flow log trên chặng A. Nếu có thể đặt thêm điểm đo trước/sau chặng nghi vấn, giữ cùng tham số để xác định ranh giới giảm thông lượng. Lặp phép thử lúc ít tải và đông tải, đối chiếu timestamp.

### Tình huống B — TCP một luồng thấp, nhiều luồng cao

**Giả định:** với RTT cao qua WAN, cùng cặp máy đo được:

| Phép đo | Receiver bitrate |
| --- | ---: |
| TCP P=1 | 85 Mbit/s |
| TCP P=4 | 310 Mbit/s |
| UDP target=100M | 99 Mbit/s; 0,1% loss |

**Diễn giải đúng:** nhiều kết nối TCP đạt tổng bitrate tốt hơn một kết nối trong phép thử này. Cần kiểm tra RTT, BDP/cửa sổ TCP, congestion control, socket buffers, CPU, reordering và giới hạn theo flow. Không dùng phép thử UDP 100M để khẳng định TCP P=1 phải đạt 100M. Nếu ứng dụng chỉ một luồng, không lấy P=4 làm chỉ tiêu năng lực của ứng dụng.

### Tình huống C — UDP gửi đủ nhưng mất gói khi tăng tải

**Giả định:** ở UDP 5M không mất gói; 20M mất 0,2%; 40M mất 8% tại receiver. Kỹ sư chỉ ghi “đường truyền chậm ở mức 40M” là chưa đủ.

**Phân tích:** hiện tượng loss tăng cùng offered load gợi ý nghẽn hàng đợi, policing, buffer/drop tại host hay hạn chế của đường đi. Thu thập queue counters, interface drops, tải nền, CPU, thông số VPN và capture tại điểm nguồn–đích. Dừng tăng bitrate khi đạt giới hạn thử nghiệm. Chỉ khi có bằng chứng từ điểm drop cụ thể mới xác định được nguyên nhân trực tiếp; cần tiếp tục truy ngược cấu hình hoặc thay đổi vận hành để tìm nguyên nhân gốc.

## 8. Xử lý lỗi khi chạy iperf3

| Triệu chứng | Khả năng cần phân biệt | Phép thử tiếp theo |
| --- | --- | --- |
| Client không kết nối được server | Sai đích/cổng, server chưa chạy, route/ACL/NAT | Kiểm tra listener, bảng route, TCP 5201 và flow log |
| Connection refused | Đích hoặc thiết bị trung gian chủ động từ chối | Kiểm tra tiến trình lắng nghe, địa chỉ --bind, cấu hình firewall |
| TCP bitrate thấp, Retr tăng | Congestion, loss, reordering, host bottleneck | Kiểm tra interface drops, RTT, CPU và capture tại nhiều điểm |
| TCP đi và về chênh lệch lớn | Routing, QoS/shaping, policy theo chiều, CPU | Dùng -R rồi đối chiếu tuyến đường/counters hai chiều |
| P=4 cao hơn P=1 | Giới hạn từng kết nối, RTT/cwnd, xử lý host | Đo RTT, buffer/cwnd/CPU; so với cách ứng dụng dùng TCP |
| UDP sender đạt mục tiêu nhưng receiver mất nhiều gói | Offered load quá cao, queue drop hoặc hạn chế host | Giảm -b, đối chiếu loss/jitter/counters và tải nền |
| iperf3 tốt, HTTPS ứng dụng vẫn chậm | DNS, TLS, proxy, HTTP, ứng dụng/DB | curl timings, request ID, log proxy và ứng dụng |

**Ghi nhớ:** traceroute/tracert có thể gợi ý các hop nhưng một hop không trả ICMP không chứng minh hop đó làm mất gói ứng dụng. Capture SYN/SYN-ACK, kiểm tra counters và flow log theo đúng thời gian đo mới giúp xác minh cơ chế, không chỉ suy đoán.

## 9. Quy trình chẩn đoán được khuyến nghị

1. **Xác định triệu chứng và phạm vi:** ai gặp, từ nguồn nào tới đích nào, thời điểm, tình trạng gián đoạn hay liên tục, kỳ vọng căn cứ vào đâu.
2. **Thiết kế phép đo:** cặp host và đường đi phải phủ chặng cần kiểm tra; chọn TCP/UDP, hướng, t, P, -b và thời gian theo ngưỡng cho phép.
3. **Xác minh khả năng kết nối:** version, listener, route, TCP điều khiển và UDP data path; lỗi kết nối phải được giải quyết/truy vết trước khi đo throughput.
4. **Lấy baseline đối chứng:** TCP một luồng hai chiều, thử nhiều luồng nếu cần, UDP từng mức tải chỉ khi thích hợp; ghi thời gian, tải nền, CPU, counter.
5. **Khoanh vùng:** giữ nguyên biến khác, thay một yếu tố; phối hợp sender/receiver, Retr/loss/jitter, packet capture, routing, QoS, firewall log và trạng thái host.
6. **Kết luận có giới hạn và kiểm tra sau sửa:** phát biểu điều quan sát được, nguyên nhân trực tiếp đã chứng minh, giả thuyết gốc còn mở; sau biện pháp xử lý đã được phê duyệt hãy đo lại và thử thao tác ứng dụng thực.

Ví dụ, iperf3 thấp đồng thời CPU firewall cao là **tương quan**. Để kết luận CPU firewall gây nghẽn cần thêm flow/queue counters, capture hoặc đối chứng tuyến khác. Việc khởi động lại firewall làm tốc độ tăng cũng **chưa tự động chứng minh** đó là nguyên nhân gốc.

## 10. Bài thực hành và gợi ý đáp án

**Bài 1 — Lập kế hoạch đo.** Có hai chi nhánh A/B, cùng truy cập trung tâm dữ liệu. Chỉ A báo upload chậm. Hãy thiết kế ba phép đo phân biệt lỗi nguồn, WAN chiều upload và đích.

*Gợi ý:* A→DC với TCP P=1 t=30; B→cùng DC cùng tham số; DC→A bằng -R. Nếu chênh lệch, thêm host thứ hai tại A, giữ tham số và đối chiếu CPU/counters, route, shaping. Ghi thời gian và tải nền.

**Bài 2 — Đọc UDP.** Kỹ sư dùng lệnh sau; sender báo 80 Mbit/s, receiver 71 Mbit/s, loss 11%, jitter tăng ở 10 giây cuối.

~~~bash
iperf3 -c 10.30.0.20 -u -b 80M -l 1200 -t 30
~~~

*Gợi ý:* 80 Mbit/s là mức phát, không phải thông lượng nhận. Trong phép đo receiver chỉ nhận khoảng 71 Mbit/s và mất nhiều datagram. Giảm -b, đo nhiều bậc tải, kiểm tra CPU/queue/interface drops, chưa đủ cơ sở quy lỗi cho thiết bị nào.

**Bài 3 — TCP tốt nhưng ứng dụng chậm.** iperf3 báo 930 Mbit/s, nhưng ứng dụng HTTPS tải tệp chỉ đạt 15 MB/s. Có thể kết luận “mạng hoàn toàn bình thường” không?

*Gợi ý:* không. Hai phép đo có thể khác đường đi, nguồn đích, số luồng, HTTP/TLS, server logic hoặc dung lượng đĩa. Dùng curl để đo thời gian DNS/connect/TLS/TTFB và tải, đối chiếu log theo request ID và xác minh có cùng tuyến đường/thời điểm không.

**Bài 4 — Phân biệt bằng chứng và giả thuyết.** TCP P=1 đo 100 Mbit/s, TCP P=4 đo tổng 380 Mbit/s, RTT 80 ms, Retr=0. Nêu một kết luận chắc chắn và hai giả thuyết cần kiểm tra.

*Gợi ý:* nhiều luồng đạt tổng cao hơn một luồng **trong điều kiện đo này**. Có thể cửa sổ TCP/BDP hạn chế từng flow hoặc cấu hình socket/CPU của host tạo bottleneck. Đo tiếp cwnd, RTT, buffers và CPU khi chạy lại một luồng. Retr=0 không chứng minh mạng tuyệt đối không có loss.

## Tổng kết

**iperf3 trả lời câu hỏi: hai máy truyền dữ liệu nhanh đến đâu với giao thức, hướng và mức tải xác định?** Một báo cáo hữu ích phải thể hiện máy nguồn–đích, đường đi, phiên bản, lệnh chạy, thời gian, tốc độ sender/receiver và chỉ số bổ sung như TCP Retr hoặc UDP loss/jitter. Chỉ khi có phép thử đối chứng, trạng thái hệ thống và log/capture mới có cơ sở khoanh vùng nguyên nhân. Đo lặp lại trong điều kiện tương đương và xác minh ứng dụng thực giúp chuyển số đo thành bằng chứng chẩn đoán đáng tin cậy.
