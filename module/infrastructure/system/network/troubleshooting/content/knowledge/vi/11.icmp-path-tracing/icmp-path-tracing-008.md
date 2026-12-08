# Đối chiếu mất gói tại đích với mất phản hồi ở hop trung gian

Khi chạy traceroute hoặc MTR, kỹ sư thường thấy một router ở giữa đường hiện **90% packet loss** hoặc toàn dấu sao, trong khi các hop phía sau và máy đích vẫn trả lời đều đặn. Một phản ứng dễ gặp là kết luận “router đó làm rớt 90% gói” rồi thay route hoặc mở sự cố với nhà mạng. Nhưng các phép đo ICMP đến **chính router trung gian** không đồng nhất với phép đo những gói mà router **chuyển tiếp** đến máy đích. Router có thể giới hạn ICMP gửi từ control plane, không trả lời probe có TTL hết hạn, hoặc gói phản hồi đi về bằng đường khác; những hành vi đó không nhất thiết làm mất lưu lượng ứng dụng.

Bài thuộc chương **ICMP và đường đi** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn kỹ năng xác định triệu chứng và phạm vi ảnh hưởng, phân biệt **mất gói tại đích** với **mất phản hồi ở hop trung gian**, dùng ping/traceroute/MTR/pathping đúng giới hạn, so sánh ICMP với TCP/TLS/HTTP, kiểm chứng bằng capture, counters và log trước khi đưa ra kết luận về nguyên nhân. Những địa chỉ IP, topology, kết quả đo và timestamp dưới đây đều là **ví dụ minh họa**, không phải kết quả đo một mạng đang vận hành.

## 1. Trước tiên: gói nào được đo là “mất”?

Một phép đo có thể thống kê các loại phản hồi hoàn toàn khác nhau:

| Phép quan sát | Gói gửi và phản hồi điển hình | Điều thực sự đo được | Điều không được suy ra trực tiếp |
| --- | --- | --- | --- |
| ping tới host đích | ICMP Echo Request và Echo Reply (khi được phép) | Tỷ lệ request có Echo Reply quay về trong cửa sổ đo; RTT của các reply | Tỷ lệ mất của mọi TCP/UDP hay lỗi chính xác ở một hop |
| traceroute / tracert | Probe có TTL/Hop Limit tăng dần; router có thể gửi ICMP Time Exceeded | Những hop có gửi được phản hồi TTL-expired và phản hồi quay về nguồn | Từng hop hiển thị dấu sao chắc chắn làm mất lưu lượng chuyển tiếp |
| mtr | Nhiều probe tới đích với TTL tăng dần, báo thống kê theo hop | Mức nhận phản hồi và RTT đối với từng TTL/hop trong khoảng lấy mẫu | “Loss ở hop N” luôn là phần trăm packet ứng dụng bị drop tại router N |
| TCP connect tới dịch vụ | SYN, SYN-ACK/RST hoặc timeout | Cổng/luồng TCP cụ thể có thể thiết lập kết nối hay không | Khả năng ICMP của các router và chất lượng mọi ứng dụng |
| HTTP/TLS từ ứng dụng | DNS, TCP, TLS, request và response | Triệu chứng end-to-end của tác vụ thật | Vị trí gây lỗi nếu chưa có log/capture trung gian |

**Hai phân biệt cốt lõi:**

- **Mất phản hồi của một hop:** probe tới đích với TTL hết hạn tại router đó; router không tạo, không ưu tiên hoặc không gửi lại ICMP Time Exceeded, hay ICMP reply bị mất trên đường về. Router **vẫn có thể chuyển tiếp** các gói đi qua nó.
- **Mất gói end-to-end:** từ góc nhìn nguồn, một tỷ lệ gói thăm dò tới đích không có phản hồi trong thời gian chờ. Điều này có thể liên quan đường đi, đường về, host đích, ICMP policy hoặc lưu lượng nền; chưa đồng nghĩa dữ liệu ứng dụng bị mất cùng tỷ lệ.

Gọi “packet loss” trong báo cáo phải kèm **đích của phép thử, loại probe, số mẫu, chiều, thời gian và chính sách ICMP đã biết**. “Hop 4 mất 80% ICMP Time Exceeded” là phát biểu quan sát cụ thể hơn “đường truyền mất 80% gói”.

## 2. Vì sao một hop có thể không trả lời nhưng vẫn forwarding bình thường?

Trong IPv4, trường **TTL** giảm qua mỗi router. Khi TTL hết hạn trong quá trình chuyển tiếp, router thông thường loại bỏ probe đó và có thể phát **ICMP Time Exceeded** về nguồn. Trong IPv6, trường tương đương là **Hop Limit**, cũng có thể tạo ICMPv6 Time Exceeded. Traceroute khai thác cơ chế này bằng cách gửi probe có TTL/Hop Limit lần lượt là 1, 2, 3...

~~~mermaid
flowchart LR
    S["Nguồn A"] --> R1["Router R1"]
    R1 --> R2["Router R2"]
    R2 --> R3["Router R3"]
    R3 --> D["Đích B"]
    R2 -. "Probe TTL=2 hết hạn:<br/>có thể gửi Time Exceeded" .-> S
    S -. "Probe TTL=4<br/>được chuyển tiếp đến B" .-> D
~~~

Router thường có **data plane/forwarding plane** tối ưu cho việc chuyển tiếp gói thông thường, và **control plane** xử lý một phần lưu lượng gửi **đến chính router** hoặc các ngoại lệ như TTL-expired. Khả năng ưu tiên, rate limit và lọc ICMP của hai đường xử lý này có thể khác nhau.

Các nguyên nhân phổ biến khiến hop không phản hồi:

1. **ICMP rate limiting hoặc control-plane policing (CoPP):** router giới hạn số ICMP Time Exceeded/Echo Reply mà nó tự phát. Lưu lượng forwarding đi qua có thể không bị ảnh hưởng tương ứng.
2. **ACL/firewall:** thiết bị hoặc đường quay về không cho phép loại ICMP cần thiết, dù dữ liệu TCP/UDP tới đích vẫn được phép.
3. **Lệch đường trả lời:** ICMP do router phát có thể sử dụng địa chỉ nguồn hoặc đường về khác gói ứng dụng; phản hồi bị định tuyến/lọc ở đoạn khác.
4. **Ưu tiên xử lý thấp:** khi CPU/control plane bận, router ưu tiên chuyển tiếp và làm chậm/bỏ các probe chẩn đoán.
5. **MPLS, tunnel, NAT, cấu hình che hop:** một số thành phần không hiển thị mọi thiết bị bên trong theo cách traceroute thông thường.
6. **ECMP/load balancing:** các probe có cổng, protocol, flow hash khác nhau có thể đi qua các nhánh khác; một dòng traceroute không nhất thiết biểu diễn một đường duy nhất của ứng dụng.

Một router không gửi ICMP Time Exceeded còn có thể không hiện trong traceroute, nhưng nếu **các hop sau hoặc đích vẫn trả lời**, đó là bằng chứng rằng một số probe TTL lớn hơn đã được chuyển tiếp qua khu vực liên quan. Nó **không** chứng minh router hoàn toàn không có drop đối với mọi luồng/tải.

## 3. Đọc dấu sao và bảng loss mà không kết luận nhầm

Ví dụ MTR **minh họa** với 100 probe mỗi hop trong một đợt kiểm tra:

~~~text
Host                  Loss%   Snt   Last   Avg   Best   Wrst  StDev
1. 192.0.2.1           0.0%   100    1.0   1.2    0.7    4.0   0.5
2. 198.51.100.1       75.0%   100    8.0   7.1    5.0   10.0   1.5
3. 198.51.100.9        0.0%   100   13.0  12.5   10.2   20.0   1.9
4. 203.0.113.80        0.0%   100   16.0  16.4   13.0   25.0   2.1
~~~

**Kết luận được hỗ trợ:** hop 2 chỉ trả lời khoảng 25% probe gửi theo cách MTR sử dụng, trong khi hop 3 và đích vẫn trả lời đầy đủ trong mẫu này. Mẫu hình phù hợp với **giới hạn/đánh rơi ICMP phản hồi của hop 2** hoặc đường quay về của những phản hồi ấy. **Không có bằng chứng từ bảng này rằng 75% gói tới đích bị mất tại hop 2.**

Ví dụ thứ hai, cũng **chỉ minh họa**:

~~~text
Host                  Loss%   Snt   Last   Avg   Best   Wrst  StDev
1. 192.0.2.1           0.0%   100    1.0   1.1    0.7    3.0   0.4
2. 198.51.100.1        0.0%   100    7.0   7.2    5.0   11.0   1.0
3. 198.51.100.9        9.0%   100   13.0  13.0   10.0   28.0   3.0
4. 203.0.113.80       10.0%   100   17.0  18.1   13.0   45.0   6.2
~~~

**Kết luận được hỗ trợ:** trong cửa sổ đo, có tỷ lệ probe tới đích không nhận phản hồi; hop 3 cũng có mất phản hồi tương tự. Khu vực trước/sau hop 3 là một **ứng viên cần điều tra**. Tuy nhiên, vì mỗi TTL/hop nhận probe và phản hồi riêng, dữ liệu chưa đủ để khẳng định “router 3 làm mất 9% gói forwarding”. Cần đối chiếu counters, capture, giao thức ứng dụng, tải và đường về.

### Quy tắc đọc nhanh nhưng không tuyệt đối

| Mẫu hình | Nhận định ban đầu | Bước tiếp theo |
| --- | --- | --- |
| Một hop 80–100% loss; các hop sau/đích gần 0% | Rất có thể mất **phản hồi chẩn đoán riêng** của hop đó | Đo tới đích bằng giao thức ứng dụng; tìm CoPP/rate limit, không vội gán forwarding loss |
| Một hop hiện dấu sao; đích vẫn trả lời | Hop không phản hồi traceroute, nhưng đường đi tới đích vẫn có thể hoạt động | Xem traceroute loại TCP/ICMP, kết quả TCP connect, policy ICMP |
| Loss xuất hiện từ một khu vực và tiếp tục đến đích | Có vấn đề end-to-end trong mẫu; có thể liên quan đoạn mạng từ khu vực ấy hoặc đường quay về | So nhiều nguồn/đích, capture/counters hai phía và policy |
| Đích không trả ping, nhưng HTTPS hoạt động | Host/network có thể chặn ICMP Echo nhưng cho TCP/HTTPS | Đánh giá TCP/TLS/HTTP theo ứng dụng; không gọi đó là mất mạng |
| Hop trung gian có RTT cao nhưng các hop sau thấp | Hop có thể trả lời ICMP chậm/ưu tiên thấp | Không quy RTT cao đó thành độ trễ forwarding qua hop |
| RTT/loss ở đích tăng đúng giờ cao điểm cùng TCP retrans | Có triệu chứng end-to-end đáng điều tra | Đối chiếu tải, queue drops, interface errors và capture theo thời gian |

**Không “trừ phần trăm mất gói” giữa các hop** để tính tỷ lệ drop của từng router. Các phép đo theo TTL không phải một chuỗi packet duy nhất được ghi ở từng điểm; số mẫu có thể khác, kết quả phụ thuộc đường về, ICMP policy và ECMP.

## 4. Thiết kế phép đo có thể so sánh

Trước khi chạy công cụ, lập hồ sơ thử:

| Điều kiện | Ví dụ cần ghi | Ý nghĩa |
| --- | --- | --- |
| Nguồn | Client 192.0.2.10, interface eth0, VLAN 120, VPN tắt | Phân biệt từng mạng và route |
| Đích | Server 203.0.113.80, TCP 443 | Liên hệ tới tác vụ ứng dụng |
| Mục tiêu | So mất phản hồi hop với lỗi TCP/HTTPS tới đích | Tránh kiểm tra không có câu hỏi |
| Thời gian | 10:00–10:10 UTC+7, có tải nền cao | Khớp log và counter |
| Giao thức probe | ICMP Echo, UDP traceroute, TCP SYN 443 | Các probe có thể đi đường/chịu policy khác |
| Số mẫu, nhịp probe | Ping 50 gói, MTR 100 chu kỳ ở nhịp được phép | Mẫu ngắn dễ gây nhiễu |
| Địa chỉ nguồn/interface | IP nguồn, lựa chọn route hoặc interface | Quan trọng với host đa NIC/VPN |
| Kết quả ứng dụng | DNS IP, TCP connect, TLS handshake, HTTP response | Tách sự cố mạng khỏi ứng dụng |
| Bằng chứng mạng | ARP/ND, route, interface drops, firewall counters, capture | Khoanh vùng cơ chế |

**Nguyên tắc an toàn:** kiểm tra trên các hệ thống và đường đi được phép, dùng lưu lượng thăm dò vừa phải. Việc tăng tần suất probe để “thấy lỗi rõ hơn” có thể kích hoạt ICMP rate-limit, tạo false positive hoặc làm tăng tải. Không dùng ping flood hay phép quét hàng loạt trong mạng sản xuất.

Nên thu **nhiều lần** ở cùng điều kiện và, nếu có thể, so một máy khác trong cùng VLAN hoặc một đích khác có topology tương đương. Một snapshot ngắn không đại diện cho sự cố ngắt quãng theo giờ.

## 5. Các lệnh Linux: từ triệu chứng tới đường đi

Các IP **192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24** dành cho tài liệu. Trong lab, thay bằng nguồn/đích thực sự được cấp quyền. Kiểm tra tùy chọn theo phiên bản công cụ vì nhiều bản Linux không cài sẵn traceroute, mtr hoặc có cú pháp khác.

### Xác minh IP, route và gateway trước

~~~bash
date -Is
ip -br address
ip -4 route get 203.0.113.80
ip -4 route show
ip -4 neigh show
~~~

Nếu **route lookup đã chọn nhầm interface/next hop**, traceroute sẽ đo một đường không mong muốn. Nếu ARP/ND cho gateway không thành công, điều tra cấu hình IP, VLAN, switchport và gateway trước khi quy lỗi cho hop WAN.

### Đo phản hồi tại đích với ping

~~~bash
ping -n -c 50 -i 1 -W 2 203.0.113.80
~~~

Lựa chọn -c 50 giới hạn 50 request; -i 1 gửi khoảng một lần mỗi giây; -W 2 quy định thời gian chờ phản hồi theo cú pháp phổ biến trên Linux iputils. Ghi số sent/received/loss, RTT min/avg/max/mdev và thời điểm. Các tùy chọn này không giống hoàn toàn giữa các hệ điều hành.

Ví dụ:

~~~text
50 packets transmitted, 48 received, 4% packet loss
rtt min/avg/max/mdev = 16.1/21.4/60.2/8.3 ms
~~~

Kết luận phù hợp: **2/50 Echo Request không có Echo Reply được ghi nhận** trong phép đo. Không thể phân biệt chỉ từ đây giữa request mất trên đường đi, response mất trên đường về, host đích không trả kịp hay ICMP bị rate-limit. Cũng không thể khẳng định HTTP mất đúng 4%.

### Quan sát hop bằng traceroute

~~~bash
traceroute -n -q 3 -w 2 203.0.113.80
~~~

Trong nhiều bản traceroute Linux, mặc định dùng **UDP** tới các cổng cao; Windows tracert thường dùng ICMP Echo. Cần ghi **kiểu probe**, vì firewall/NAT/load balancer có thể xử lý từng giao thức và cổng khác nhau. -n tránh reverse-DNS làm kéo dài thời gian hoặc làm sai diễn giải do DNS chậm; -q đặt số probe mỗi TTL trong cú pháp traceroute Linux phổ biến.

Khi được phép kiểm tra HTTPS:

~~~bash
sudo traceroute -n -T -p 443 203.0.113.80
~~~

Lựa chọn -T chọn TCP SYN trong một số bản traceroute Linux và có thể yêu cầu quyền nâng cao; không phải triển khai nào cũng hỗ trợ. TCP traceroute **gần hơn về loại lưu lượng và cổng** của ứng dụng HTTPS, nhưng chưa chắc có cùng 5-tuple, source port, DSCP, NAT state, đường về hay chính sách firewall với ứng dụng thật.

### Thu thống kê theo hop bằng MTR

~~~bash
mtr -n -r -c 100 203.0.113.80
~~~

MTR report mode (-r) với 100 chu kỳ giúp xem loss/RTT qua thời gian thay vì chỉ vài probe ngắn. Tùy phiên bản, MTR dùng ICMP mặc định, có thể hỗ trợ các chế độ UDP/TCP (-u hoặc -T) với quyền phù hợp. Tránh chạy nhiều phiên dày đặc cùng lúc; một số thiết bị có cơ chế bảo vệ ICMP và lưu lượng probe có thể làm méo chính kết quả.

Nếu cần thử loại probe TCP ở cổng 443 và bản MTR hỗ trợ:

~~~bash
sudo mtr -n -r -c 50 -T -P 443 203.0.113.80
~~~

Ghi version, quyền chạy, đích, thời gian và cách tool phân tích loss; không so hai chế độ với nhau rồi suy ra chắc chắn router làm rớt gói chỉ vì chúng khác nhau.

## 6. Các lệnh Windows và những khác biệt cần biết

PowerShell hoặc Command Prompt:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
route print -4
Test-NetConnection -ComputerName 203.0.113.80 -Port 443
ping -n 50 -w 2000 203.0.113.80
tracert -d 203.0.113.80
pathping -n 203.0.113.80
~~~

Trên Windows, ping -n là **số lần gửi**, -w là timeout tính bằng **mili giây**; đây là cú pháp khác Linux. tracert -d bỏ tra tên DNS. pathping thường cần thời gian thu mẫu và trình bày số liệu theo hop; **nó cũng dựa trên phản hồi ICMP**, không khắc phục được giới hạn CoPP hoặc ICMP filter của router. Test-NetConnection tới TCP 443 trả lời câu hỏi cổng cụ thể có thiết lập được kết nối theo phương pháp của công cụ hay không.

Đừng so tỷ lệ loss của pathping và MTR như thể mỗi mẫu đều là cùng packet, cùng loại probe và cùng thời gian. Nếu Windows dùng VPN, nhiều NIC hoặc proxy doanh nghiệp, lưu route thực và interface trước khi kết luận traceroute đo đúng đường ứng dụng.

## 7. RTT của hop không phải độ trễ chuyển tiếp qua hop

Một router tại hop 3 có thể trả lời ICMP Time Exceeded chậm vì nó xử lý gói điều khiển với ưu tiên thấp, trong khi gói tới hop 4 được chuyển tiếp nhanh bằng phần cứng.

Ví dụ:

~~~text
Hop 1:   1 ms
Hop 2:   5 ms
Hop 3: 180 ms
Hop 4:  14 ms
Đích :  17 ms
~~~

Nếu đây là một đường tương đối ổn định, **không thể nói hop 3 thêm 175 ms vào thời gian chuyển tiếp** chỉ từ bảng này. Traceroute đo RTT **tới địa chỉ phản hồi riêng của mỗi hop và quay về**, không đo thời gian từng đoạn như đồng hồ đồng bộ trên một packet duy nhất. Một hop có thể sử dụng địa chỉ nguồn và return path khác so với các hop khác.

Nếu RTT cao **bắt đầu ở một khu vực và tiếp tục xuất hiện ở các hop sau và đích**, đồng thời ứng dụng cũng tăng latency, giả thuyết nghẽn/đường vòng đáng điều tra hơn. Nhưng cần so cùng thời điểm, loại probe, tải nền và routing vì ECMP có thể tạo khác biệt giữa các probe.

### Hiệu ứng ECMP/load balancing

Nhiều router phân phối luồng theo hash của 5-tuple (source IP, destination IP, protocol, source port, destination port) hoặc các trường khác. Traceroute UDP có thể thay đổi cổng đích giữa các probe, khiến mỗi probe đi một nhánh khác; kết quả có thể chứa những hop nhìn như “nhảy tuyến”, “song song” hoặc vòng lặp giả.

Để giảm sai lệch, có thể dùng phương pháp **Paris traceroute** hoặc công cụ giữ các trường flow hash ổn định khi môi trường hỗ trợ; song vẫn phải xác minh tuyến của **luồng ứng dụng thực**. Không vẽ topology duy nhất chỉ dựa vào một output traceroute với các probe khác flow.

## 8. Phân biệt lỗi ICMP với lỗi của ứng dụng

Khi người dùng báo “HTTPS chậm”, ping/traceroute là **công cụ bổ trợ**, không phải kết quả cuối.

### Tách DNS khỏi lưu lượng tới IP

~~~bash
dig api.example.test A
dig api.example.test AAAA
ip route get 203.0.113.80
~~~

Nếu hostname phân giải sai, việc ping một IP khác không chứng minh DNS ứng dụng ổn. Với ứng dụng dual-stack, IPv6 có đường đi riêng; phải kiểm tra A/AAAA và IP được kết nối thực tế. Nếu ứng dụng dùng proxy/DoH, đường phân giải có thể khác lệnh dig ở terminal.

### Kiểm tra TCP/TLS/HTTP

~~~bash
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

Trong lab, để ép thử cùng IP đích nhưng vẫn giữ Host và TLS SNI phù hợp:

~~~bash
curl -v --connect-timeout 5 --max-time 15 \
  --resolve api.example.test:443:203.0.113.80 \
  https://api.example.test/health
~~~

Các lệnh mang tính **mẫu cú pháp**, không phải URL/địa chỉ Internet thực để chạy nguyên xi. Quan sát giai đoạn DNS, TCP connect, TLS handshake, thời gian chờ phản hồi và HTTP status; nếu cần phân tách thời gian bằng curl:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.test/health
~~~

Ghi proxy, cấu hình TLS, cache, load balancer và IP thật mà curl kết nối. **HTTP 500/503 không đồng nghĩa mất gói**, cũng như ping có 5% không chứng minh HTTP sẽ mất 5%. Nếu ứng dụng TCP chậm và capture thấy retransmissions, vẫn cần phân biệt nghẽn đường đi, đường về, host CPU/buffer, packet reordering hoặc middlebox.

## 9. Từ số đo đến vị trí drop: dùng capture, counters và log

Khi số liệu tới đích cho thấy lỗi thật, cần nhiều điểm đo có timestamp.

~~~mermaid
flowchart LR
    C["Client"] --> A["Switch / Gateway A"]
    A --> R["Router / WAN"]
    R --> B["Gateway B / Firewall"]
    B --> S["Server"]
    C -. "Capture 1<br/>gói phát / reply nhận" .-> A
    R -. "Interface errors / queue drops<br/>flow logs" .-> B
    B -. "Capture 2<br/>gói trước server" .-> S
~~~

Một phép bắt ICMP có giới hạn trên Linux:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -c 150 \
  'icmp and host 203.0.113.80'
~~~

Khi truy vết traceroute, nếu cần quan sát cả ICMP Time Exceeded **do router trung gian gửi**, filter chỉ theo host 203.0.113.80 có thể **bỏ sót phản hồi từ IP router**; cần chọn bộ lọc rộng hơn hoặc theo probe/flow một cách có kiểm soát:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -c 150 \
  'icmp or (udp and portrange 33434-33534)'
~~~

Các bộ lọc chỉ minh họa kiểu probe thường gặp, **không chắc khớp mọi triển khai traceroute**, và tcpdump trên client chỉ quan sát những gói client gửi/nhận. Ghi đủ timestamp, ICMP type/code, sequence/identifier nếu có, IP nguồn/đích, TTL và interface. Capture có thể mất gói do SPAN quá tải hoặc buffer capture đầy; “không thấy” chưa chứng minh chắc chắn không có.

### Phương pháp hai đầu: cùng một gói được quan sát ở đâu?

Giả sử A gửi 100 ICMP Echo Request được gắn sequence, trong khi B là máy đích bạn quản trị. So capture đồng bộ thời gian:

| Quan sát | Kết luận được hỗ trợ | Chưa thể kết luận |
| --- | --- | --- |
| A phát request số 40, B không thấy số 40 | Request có thể mất trên đường đi hoặc capture B bỏ sót | Drop tại router cụ thể |
| B thấy request 40 và phát reply 40, A không thấy reply | Có thể mất ở đường về, filter hoặc capture A bỏ sót | Request mất trên chiều đi |
| B thấy request nhưng không phát reply | Host B/policy/CPU có thể không đáp ứng | Toàn bộ WAN đã làm mất request |
| A nhận đủ Echo Reply nhưng TCP vẫn timeout | ICMP Echo đã thông trong mẫu | TCP được phép qua ACL/NAT và ứng dụng có listener |

Chỉ khi ghép được sequence/timestamp giữa nhiều điểm, interface drops hoặc log policy tương ứng mới có cơ sở xác định **đoạn đường** hoặc **cơ chế** gây mất. Khi chỉ có MTR, hãy báo **vùng nghi vấn**, không gọi một hop là root cause.

### Counter và log nào hữu ích?

- **Link/interface:** CRC/FCS, input errors, output drops, queue tail drops, utilization, overruns và hiện tượng flap.
- **Router/switch:** forwarding ASIC drop reasons, CoPP/ICMP policer counters, ACL hit/drop, control-plane CPU.
- **Firewall/NAT:** session state, rule hit/drop, asymmetric routing, zone policy và NAT mapping cho đúng 5-tuple.
- **Host:** TCP retransmissions, socket errors, NIC statistics, CPU, packet capture và application logs.
- **Định tuyến:** route table, ECMP next hops, policy routing, VPN/tunnel state, thay đổi BGP/OSPF hoặc interface.

Counter thường tích lũy từ lúc thiết bị khởi động; cần lấy **hai mẫu theo thời gian** để so tốc độ tăng, đồng thời kiểm tra counter reset/wrap. Tăng ICMP CoPP drops trong lúc chạy MTR **có thể giải thích mất phản hồi hop**, không tự chứng minh gói forwarding bị drop.

## 10. Tình huống A — Hop 2 mất 95%, đích không mất

**Bối cảnh giả định:** ứng dụng tại 203.0.113.80:443 hoạt động bình thường, nhưng một báo cáo MTR cho thấy:

~~~text
Hop 1     192.0.2.1       Loss 0%   Snt 100
Hop 2     198.51.100.1    Loss 95%  Snt 100
Hop 3     198.51.100.9    Loss 0%   Snt 100
Destination 203.0.113.80  Loss 0%   Snt 100
~~~

**Triệu chứng:** một hop chỉ trả lời 5/100 probe; người dùng chưa có lỗi ứng dụng.

**Giả thuyết:** hop 2 áp dụng ICMP Time Exceeded rate-limit/CoPP; ICMP reply từ hop 2 có đường về bị lọc; hoặc MTR probe bị xử lý khác so forwarding. Cần kiểm tra counters của router/ISP nếu có quyền và đối chiếu kết quả TCP/HTTPS tới đích.

**Kết luận hợp lệ:** “Hop 2 mất 95% phản hồi probe trong mẫu; không có mất phản hồi ở đích, nên chưa có bằng chứng 95% dữ liệu ứng dụng bị rớt tại hop 2.” Không mở yêu cầu thay router chỉ từ dòng này.

## 11. Tình huống B — Hop 3 và đích cùng có loss, TCP retrans tăng

**Bối cảnh giả định:** vào giờ cao điểm, người dùng upload qua VPN chậm. MTR thấy hop 1–2 không mất, hop 3 mất ~8%, đích mất ~10%; một TCP flow tới ứng dụng phát sinh retransmissions và throughput giảm.

**Cơ sở để điều tra sâu hơn:** giờ lỗi của ICMP, TCP retrans và tải cao trùng nhau; số đo ở đích thực sự xấu. Nhưng **đừng mặc định hop 3 chính là điểm drop**. Mỗi probe có đường về riêng; ECMP, ICMP rate-limit và host đích có thể làm tỷ lệ khác nhau.

Hướng kiểm chứng:

1. Thu MTR và TCP test từ **cùng nguồn, gần cùng thời gian**, ghi đường VPN, IP nguồn, đích và giao thức.
2. Kiểm tra tải/queue drops trên uplink trước và sau khu vực nghi vấn; nếu cần, đối chứng từ nguồn ở phía bên kia chặng WAN.
3. Capture tại client và server hoặc trước/sau tunnel để xác minh request/response nào thiếu.
4. Kiểm tra MTU/fragmentation, tunnel overhead, QoS/policing, errors/CRC và route hai chiều.
5. Nếu counter queue drop tăng cùng tốc độ retrans và capture xác nhận packet mất qua một chặng, mới có cơ sở chỉ ra cơ chế trực tiếp; nguyên nhân gốc có thể là thiết kế QoS, oversubscription hoặc thay đổi cấu hình, cần xác minh thêm.

## 12. Tình huống C — Traceroute dừng ở firewall, HTTPS vẫn thành công

**Bối cảnh giả định:** traceroute UDP mặc định cho kết quả:

~~~text
1  192.0.2.1         1 ms
2  198.51.100.1      7 ms
3  * * *
4  * * *
5  * * *
~~~

Trong khi đó curl đến ứng dụng HTTPS trả **HTTP 200**, TCP connect và TLS hoàn tất.

**Nhận xét:** traceroute UDP đã không nhận phản hồi cần thiết từ những TTL cao hơn hoặc không nhận được phản hồi đích tương ứng. Firewall có thể lọc UDP probe hoặc ICMP phản hồi, còn TCP 443 được cho phép. Nếu dùng TCP traceroute tới 443, đường hiện ra có thể khác.

**Không kết luận:** “Lưu lượng đến đích đứt ở hop 3”. Phép thử HTTPS cho thấy luồng ứng dụng được thiết lập tại thời điểm kiểm tra. Vẫn có thể có lỗi khác theo thời gian/tải, nhưng không dựa vào traceroute UDP thất bại để chứng minh nó.

## 13. Tình huống D — Đích ping mất gói nhưng TCP 443 không mất kết nối

**Bối cảnh giả định:** ping đến một máy chủ cloud có 40% Echo Reply timeout; các luồng TCP 443 liên tục thiết lập được, download ổn định, log load balancer không ghi lỗi.

**Các khả năng:** hệ thống chủ động giới hạn ICMP Echo tới địa chỉ của nó, firewall cloud rate-limit, đường về của ICMP khác TCP, hoặc máy đích ưu tiên thấp ICMP. Cần kiểm tra cả ứng dụng trên cùng khoảng thời gian đủ dài và thống kê TCP/capture trước khi diễn giải ping.

**Kết luận thích hợp:** “ICMP Echo tới IP này không đáng tin làm proxy duy nhất cho chất lượng HTTPS hiện tại; chưa có bằng chứng ứng dụng mất 40% gói.” Cần dùng health check và SLO tương ứng với giao thức ứng dụng.

## 14. Tình huống E — Đích mất gói chỉ ở một chiều đường truyền

**Bối cảnh giả định:** từ chi nhánh A tới DC, TCP upload bị retransmissions nhiều; download về A tương đối tốt. Ping/MTR A→DC có loss ở đích, còn MTR DC→A khác hẳn về hop và loss.

Hai phép thử **không phải kiểm tra cùng hướng trên từng chặng**: ICMP reply vốn đi đường về, và mạng có thể định tuyến bất đối xứng. Tuy nhiên chênh lệch là manh mối cho giả thuyết QoS/policing upload, route bất đối xứng, vấn đề trên interface phát hoặc nhận.

Kiểm tra counters gửi/nhận trên từng uplink, tunnel, route A→DC và DC→A, TCP SYN/SYN-ACK hoặc data/ACK sequence ở cả hai đầu. Nếu đồng hồ không đồng bộ, cần ghi rõ sai số đồng hồ khi đối chiếu. Chưa thể suy rằng đường về không mất chỉ vì một MTR DC→A có 0% loss.

## 15. Quy trình quyết định trước khi báo lỗi cho một hop

~~~mermaid
flowchart TD
    A["Thấy dấu sao hoặc Loss% tại hop N"] --> B{"Đích có trả probe cùng đợt không?"}
    B -->|Có, gần như đầy đủ| C["Ưu tiên giả thuyết hop hạn chế ICMP reply"]
    B -->|Mất phản hồi tại đích| D["Xác nhận lỗi end-to-end bằng nhiều phép đo"]
    B -->|Đích chặn ICMP| E["Dùng TCP/TLS/HTTP và log ứng dụng"]
    C --> F["Kiểm tra CoPP/ACL/rate-limit, loại probe và đường về"]
    D --> G["So nguồn/đích, tải, đường đi-về, ECMP, capture/counters"]
    E --> H["Đánh giá SLA/SLO theo luồng ứng dụng"]
    F --> I["Ghi kết luận với giới hạn bằng chứng"]
    G --> I
    H --> I
~~~

Khi có dấu hiệu lỗi thật, hãy ghi trong ticket:

1. **Triệu chứng của người dùng:** thao tác cụ thể thất bại, tỷ lệ, thời điểm, phạm vi.
2. **Kết quả end-to-end:** ping tới đích (nếu ICMP được phép), TCP connect, TLS/HTTP, packet loss/retrans của ứng dụng.
3. **Kết quả từng hop:** tool/version, loại probe, TTL, source IP, IP/hostname đích, sample count, RTT/loss và mốc thời gian.
4. **Route hai chiều:** route lookup, gateway, tunnel/VPN, ECMP, traceroute loại probe khác nếu được phép.
5. **Bằng chứng mạng:** counters drops/errors, CoPP, ACL/flow logs, capture nguồn–đích và, nếu có, hai phía chặng nghi vấn.
6. **Kết luận phân cấp:** quan sát; cơ chế trực tiếp đã chứng minh; nguyên nhân gốc chỉ khi có log/cấu hình/lịch sử đủ rõ.
7. **Phương án xử lý:** thay đổi được phê duyệt, rollback và phép thử trước/sau trong điều kiện tương đương.

### Cách ghi một kết luận có trách nhiệm

| Cách ghi dễ gây hiểu sai | Cách ghi dựa trên bằng chứng |
| --- | --- |
| “Router hop 5 mất 90% gói.” | “90/100 TTL-limited probes tại hop 5 không có ICMP reply; đích vẫn 100/100 phản hồi.” |
| “Truy cập đến máy chủ đã bị chặn ở hop 3.” | “Traceroute UDP không có reply từ TTL 3 trở đi; TCP 443 đến đích đã thiết lập và HTTPS trả 200.” |
| “Hop 4 có ping 200 ms nên cộng thêm 200 ms cho mạng.” | “ICMP reply của hop 4 có RTT 200 ms; RTT tới đích khoảng 25 ms trong cùng đợt.” |
| “MTR cho thấy router nhà mạng gây loss.” | “Có loss tới đích và TCP retrans cùng thời điểm; vùng sau hop N cần kiểm tra queue/interface và capture.” |
| “Không ping được IP nghĩa là máy chủ chết.” | “ICMP Echo không có reply; cần kiểm tra TCP/TLS/HTTP, policy ICMP và dịch vụ trên host.” |

## 16. Bài thực hành tự luyện

### Bài 1 — Một hop 100% loss

MTR tới máy chủ B có kết quả: hop 1 loss 0%, hop 2 loss 100%, hop 3 loss 0%, đích loss 0%. Ứng dụng HTTP hoạt động bình thường. Có thể nói router ở hop 2 làm mất toàn bộ traffic không?

**Gợi ý đáp án:** không. Hop 2 không phản hồi probe TTL-expired trong mẫu, nhưng probe TTL lớn hơn và lưu lượng ứng dụng vẫn có thể đi qua. Kiểm tra CoPP/ACL/return path ICMP nếu thực sự cần quan sát hop này; không xem 100% hop loss là 100% forwarding loss.

### Bài 2 — Loss tới đích tăng cùng giờ cao điểm

Ping tới đích gửi 50 gói, nhận 45. MTR hop 4 mất 12%, đích mất 10%; ứng dụng TCP upload xuất hiện retrans và queue drops ở WAN uplink tăng. Hãy nêu một nhận định có thể kiểm chứng và hai phép đo tiếp theo.

**Gợi ý:** có **5/50 Echo Request không nhận reply**, ứng dụng cũng bị ảnh hưởng, nên cần điều tra end-to-end. Phép đo: capture nguồn–đích để xác định request/reply thất lạc; đọc counters queue/drop ở hai phía WAN cùng thời điểm. Chưa đủ chứng cứ kết luận hop 4 là thiết bị duy nhất gây mất.

### Bài 3 — Traceroute UDP thất bại nhưng HTTPS tốt

Traceroute UDP kết thúc bằng nhiều dấu sao, trong khi curl tới cùng dịch vụ trả HTTP 200. Hãy giải thích vì sao kết quả không mâu thuẫn.

**Gợi ý:** loại probe có thể khác: traceroute Linux thường dùng UDP cổng cao, trong khi HTTPS dùng TCP 443. Firewall/ACL có thể lọc probe hoặc ICMP Time Exceeded nhưng cho TCP 443; một số hop còn rate-limit ICMP. Traceroute không thành công không phủ định kết nối HTTPS đã quan sát.

### Bài 4 — RTT trung gian cao, đích thấp

Hop 3 có RTT 250 ms, hop 4 là 20 ms, đích 24 ms. Một người kết luận “hop 3 gây thêm 230 ms độ trễ cho ứng dụng”. Nhận xét?

**Gợi ý:** không đúng từ dữ liệu hiện có. RTT được đo tới các thiết bị khác nhau và trên đường phản hồi khác nhau; router có thể xử lý ICMP Time Exceeded chậm mà vẫn forwarding nhanh. Kiểm tra RTT tới đích và thời gian TCP/ứng dụng theo thời gian, so route/ECMP trước khi nêu nguyên nhân.

### Bài 5 — Hai phía capture chỉ ra chiều mất

Client A gửi ICMP Echo seq 21. Capture server B thấy seq 21 đến và gửi Echo Reply; capture A không thấy Echo Reply. Có thể kết luận request bị drop trước server B không?

**Gợi ý:** không. Request đã tới B. Nếu capture đủ tin cậy, reply có thể mất ở đường về hoặc bị lọc sau khi B gửi. Kiểm tra packet capture ở điểm trung gian, route ngược, ACL, NAT và ICMP policy; cũng xem capture A có bỏ lỡ gói do quá tải không.

### Bài 6 — Mẫu quá nhỏ

Một lần traceroute với ba probe/TTL hiển thị hop 6 mất 1/3 reply. Kỹ sư viết “mạng mất 33% gói” vào báo cáo SLA. Phân tích điểm sai.

**Gợi ý:** ba probe là mẫu nhỏ và nhắm việc lấy phản hồi ICMP từ hop 6, không phải mẫu gói end-to-end của ứng dụng. Phải ghi đúng đơn vị quan sát (1/3 phản hồi hop), đo thêm nhiều mẫu ở đích, cùng giao thức ứng dụng và trong khung thời gian phù hợp; không dùng 33% này làm SLA loss của đường truyền.

### Bài 7 — ECMP và thay đổi đường đi

Traceroute UDP mỗi lần hiển thị các hop thứ ba khác nhau, còn TCP traceroute tới 443 ổn định. Chưa có packet loss tại đích. Có cần sửa routing ngay?

**Gợi ý:** chưa. Flow hashing và ECMP có thể khiến UDP probe có cổng thay đổi đi các nhánh khác, trong khi TCP 443 thuộc một tập hash khác. Ghi rõ 5-tuple, dùng phương pháp giữ flow hash ổn định nếu có và đối chiếu luồng thật; chỉ đề xuất thay đổi khi có bằng chứng lỗi dữ liệu.

## Ghi nhớ

**Mất phản hồi ở hop trung gian không đồng nghĩa mất gói được chuyển tiếp tới đích.** Traceroute/MTR chủ yếu dựa vào các phản hồi điều khiển ICMP mà router có thể lọc, giới hạn hoặc xử lý với ưu tiên thấp; RTT tới từng hop không phải độ trễ riêng của từng liên kết. Ngược lại, mất phản hồi tại đích là triệu chứng end-to-end của **loại probe đã dùng**, chưa tự xác định vị trí drop hoặc tỷ lệ lỗi TCP/HTTP. Quy trình chẩn đoán tốt luôn đối chiếu **đích, giao thức, chiều, thời gian, mẫu đo, route, counters, capture và hành vi ứng dụng**, rồi mới mô tả cơ chế trực tiếp hoặc nguyên nhân gốc với mức chắc chắn phù hợp.
