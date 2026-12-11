# UDP Flood, phản xạ và khuếch đại lưu lượng

UDP là giao thức datagram không thiết lập handshake và không tự xác thực địa chỉ nguồn. Đặc tính này hữu ích cho DNS, thoại thời gian thực, telemetry và nhiều dịch vụ khác, nhưng cũng khiến UDP thường xuất hiện trong các cuộc tấn công từ chối dịch vụ phân tán (DDoS). Kẻ tấn công có thể gửi lượng lớn datagram trực tiếp đến nạn nhân, hoặc giả mạo địa chỉ nguồn để bên thứ ba gửi phản hồi về nạn nhân. Trường hợp thứ hai được gọi là **UDP reflection**; nếu phản hồi lớn hơn yêu cầu ban đầu, nó còn tạo ra **amplification** (khuếch đại lưu lượng).

Để phòng thủ, cần phân biệt ba vấn đề: lưu lượng đến quá lớn làm nghẽn đường truyền, tốc độ packet quá cao làm quá tải thiết bị xử lý packet, và số lượng flow lớn làm cạn tài nguyên state/conntrack. Một biện pháp giới hạn tốc độ ở máy chủ có thể bảo vệ ứng dụng nhưng không cứu được đường truyền đã bão hòa trước khi traffic đến máy. Phòng thủ hiệu quả thường kết hợp hardening dịch vụ UDP, lọc nguồn giả mạo, giám sát và phối hợp với ISP hoặc nhà cung cấp dịch vụ chống DDoS.

## 1. UDP và bề mặt rủi ro

UDP gửi datagram độc lập. Không có TCP three-way handshake, không có ACK vận chuyển và không có retransmission tự động. UDP header chứa cổng nguồn, cổng đích, độ dài và checksum; bản thân UDP không chứng minh địa chỉ IP nguồn trong packet thực sự thuộc về sender.

Nếu mạng cho phép packet có source IP giả mạo đi ra Internet, một sender có thể khiến phản hồi UDP được gửi đến một địa chỉ khác. Đây là nền tảng của reflection. Một dịch vụ UDP công khai có thể trở thành reflector nếu nó nhận yêu cầu từ bất kỳ nguồn nào và gửi phản hồi đến địa chỉ nguồn trong packet.

UDP không phải giao thức không an toàn theo mặc định. Rủi ro phụ thuộc vào cách dịch vụ được triển khai, khả năng giả mạo source address trên các mạng gửi traffic, cấu hình firewall/NAT và mức độ kiểm soát lưu lượng ở các điểm trung gian.

## 2. UDP Flood trực tiếp

Trong một UDP flood trực tiếp, hệ thống đích nhận số lượng lớn datagram UDP. Traffic có thể đến từ một nguồn, nhiều địa chỉ nguồn hoặc một tập thiết bị bị kiểm soát. Mục tiêu là tiêu thụ băng thông, năng lực xử lý packet, CPU, socket receive queue hoặc tài nguyên stateful middlebox.

```mermaid
flowchart LR
    A[Nhiều nguồn gửi datagram UDP] --> B[Đường truyền / Router]
    B --> C[Firewall / Load balancer]
    C --> D[Máy chủ đích]
    D --> E[Ứng dụng UDP]
    B -. quá tải .-> F[Packet loss và latency tăng]
    C -. quá tải .-> G[Conntrack / CPU / queue cạn]
```

Một flood có thể gây tác động ở nhiều lớp:

- **Link saturation:** tổng bit/s vượt băng thông của uplink; traffic hợp lệ bị chậm hoặc mất trước khi đến firewall/server.
- **Packet-rate exhaustion:** packet/s quá cao làm router, firewall hoặc kernel tốn CPU xử lý header và lookup dù tổng bit/s chưa đạt mức tối đa.
- **State exhaustion:** thiết bị stateful phải tạo hoặc tra cứu quá nhiều UDP conntrack entries, làm cạn bảng hoặc bộ nhớ.
- **Socket/application overload:** receive queue đầy, worker không đọc kịp, parser và logging bị quá tải.

Bit rate và packet rate là hai chỉ số khác nhau. Packet nhỏ có thể tạo packet/s rất cao với tổng băng thông thấp hơn một luồng packet lớn. Vì vậy, chỉ theo dõi Mbps/Gbps là chưa đủ.

## 3. UDP reflection là gì?

Reflection xảy ra khi bên gửi giả mạo source IP thành địa chỉ của nạn nhân rồi gửi yêu cầu UDP đến một dịch vụ bên thứ ba. Dịch vụ phản hồi về source address mà nó nhìn thấy, tức địa chỉ nạn nhân bị giả mạo.

```mermaid
sequenceDiagram
    participant A as Sender giả mạo
    participant R as Dịch vụ UDP reflector
    participant V as Nạn nhân
    A->>R: UDP request với source IP giả là V
    Note over R: Reflector nhìn thấy V là địa chỉ nguồn
    R-->>V: UDP response gửi đến V
```

Reflector không nhất thiết biết mình đang tham gia tấn công. Nó xử lý request như một client bình thường và gửi response đến địa chỉ nguồn trong packet. Nếu source address validation ở mạng gửi được triển khai đúng, packet giả mạo có thể bị chặn trước khi rời mạng của sender.

Reflection không đồng nghĩa amplification. Reflection chỉ mô tả việc dùng bên thứ ba để gửi phản hồi đến mục tiêu. Nếu response có kích thước tương đương hoặc nhỏ hơn request, vẫn là reflection nhưng không có khuếch đại dung lượng.

## 4. Amplification: vì sao phản hồi có thể lớn hơn yêu cầu?

Một số giao thức UDP có phản hồi chứa nhiều dữ liệu hơn request. Khi reflector trả response lớn hơn nhiều so với yêu cầu, một lượng request nhỏ có thể tạo ra lượng traffic lớn hơn hướng đến nạn nhân.

Tỷ lệ khuếch đại dung lượng có thể biểu diễn khái quát:

\[
\text{Amplification ratio} = \frac{\text{Bytes phản hồi}}{\text{Bytes yêu cầu}}
\]

Đây là tỷ lệ mô tả sự chênh lệch kích thước, không phải chỉ số đầy đủ về mức độ tấn công. Tổng traffic còn phụ thuộc số request, số reflector, packet rate, overhead mạng và khả năng lọc.

Một số dịch vụ UDP từng bị lạm dụng làm reflector khi để lộ ra Internet với cấu hình quá rộng, chẳng hạn DNS resolver mở, dịch vụ đồng bộ thời gian, discovery hoặc dịch vụ cache/management không được giới hạn. Rủi ro cụ thể phụ thuộc phiên bản, cấu hình và hành vi phản hồi của từng dịch vụ. Không nên xem mọi server DNS/NTP/UDP công khai đều là reflector; điều quan trọng là kiểm tra nó có phản hồi cho nguồn không được phép và có thể tạo traffic không cân xứng hay không.

## 5. Reflection và amplification khác nhau thế nào?

| Đặc điểm | UDP flood trực tiếp | UDP reflection | UDP amplification |
| --- | --- | --- | --- |
| Nguồn traffic đến mục tiêu | Sender/bot gửi trực tiếp | Dịch vụ bên thứ ba gửi phản hồi | Reflector gửi response lớn hơn request |
| Source IP giả mạo | Có thể có hoặc không | Thường là thành phần cốt lõi của reflection cổ điển | Thường được dùng để hướng response đến nạn nhân |
| Vai trò bên thứ ba | Không bắt buộc | Có | Có |
| Mục tiêu gây quá tải | Băng thông, packet processing, state hoặc ứng dụng | Tương tự, thông qua traffic phản hồi | Tăng dung lượng traffic hướng đến nạn nhân |
| Điểm phòng thủ quan trọng | Lọc/rate-limit và DDoS mitigation | Ngăn source spoofing, harden reflector | Cả source validation lẫn giảm response bất cân xứng |

Trong thực tế, một chiến dịch DDoS có thể kết hợp nhiều kiểu traffic. Phân loại giúp chọn biện pháp phù hợp nhưng không nên trì hoãn việc giảm tác động trong lúc chờ xác định chính xác kỹ thuật.

## 6. Vì sao giả mạo source IP có thể xảy ra?

Địa chỉ IP nguồn trong header không phải bằng chứng mật mã về danh tính sender. Router thường chuyển tiếp dựa trên địa chỉ đích; nếu mạng nguồn không lọc packet có source address không hợp lệ, packet giả mạo có thể đi ra ngoài.

**Ingress filtering** và **egress filtering** kiểm tra source address ở ranh giới mạng:

- Ingress filtering kiểm tra traffic đi vào một mạng từ phía ngoài có source address hợp lý với hướng nhận hay không.
- Egress filtering kiểm tra traffic đi ra có source address thuộc dải mà mạng đó được phép sử dụng hay không.
- BCP 38 và BCP 84 mô tả các thực hành kiểm soát source address nhằm giảm khả năng giả mạo địa chỉ.

Lọc nguồn cần được thiết kế phù hợp với multi-homing và asymmetric routing. Một rule strict áp dụng sai có thể drop traffic hợp lệ; mục tiêu là ngăn source prefix không thể xuất phát từ interface/khách hàng tương ứng mà vẫn cho phép các tuyến hợp lệ.

## 7. Dấu hiệu nhận biết UDP flood và reflection

Không có một chỉ số đơn lẻ đủ để kết luận DDoS. Hãy so sánh với baseline bình thường và kết hợp bit rate, packet rate, flow cardinality, phân bố nguồn/đích, cổng và phản hồi ứng dụng.

| Dấu hiệu | Có thể chỉ ra | Cần xác minh |
| --- | --- | --- |
| UDP bit/s tăng đột biến | Volumetric flood hoặc tải hợp lệ bất thường | Interface, destination IP/port, baseline theo thời gian |
| Packet/s tăng mạnh nhưng payload nhỏ | Packet-processing pressure | PPS theo interface/protocol, CPU softirq, firewall CPU |
| Nhiều response UDP từ nhiều dịch vụ không liên quan | Có thể là reflection | Source port/service pattern, flow logs và payload protocol nếu có thể giải mã |
| Nhiều packet có cùng destination nhưng nguồn phân tán | Flood phân tán hoặc reflector set | ASN/region, source diversity, ingress interface và tính hợp lệ |
| Conntrack count tăng nhanh | State exhaustion hoặc flow churn | TCP/UDP state, timeout, insert failure và table occupancy |
| Server không thấy traffic tương ứng với báo cáo từ upstream | Uplink hoặc thiết bị trước server có thể đang drop | NetFlow/IPFIX của ISP, counters trên router và capture ở nhiều điểm |
| Client hợp lệ timeout trong khi uplink đầy | Congestion do traffic tấn công hoặc burst lớn | Loss, latency, queue drops và lưu lượng theo destination |

Reflection có thể làm nạn nhân nhận response mà không có request tương ứng trong log ứng dụng. Tuy nhiên, ứng dụng có thể không log request ở cùng tầng hoặc packet capture có thể bắt đầu sau điểm mất traffic. Hãy đối chiếu flow telemetry và capture tại biên mạng trước khi kết luận.

## 8. Phân biệt băng thông, PPS, conntrack và ứng dụng

Một quy trình chẩn đoán cần tìm đúng tài nguyên đang cạn:

| Lớp | Chỉ số cần theo dõi | Tác động thường thấy |
| --- | --- | --- |
| Uplink/interface | bit/s, packet/s, drops, errors | Link saturation, packet loss trước server |
| Router/firewall | CPU, PPS, queue drops, ACL counters | Chuyển tiếp hoặc lọc packet chậm |
| Conntrack/NAT | entries hiện tại/tối đa, insert failure, drop | Flow mới timeout hoặc bị loại |
| Kernel/socket | UDP receive errors, buffer drops, socket queue | Datagram đến host nhưng ứng dụng không đọc kịp |
| Application | request rate, worker queue, latency, error rate | Dịch vụ phản hồi chậm hoặc từ chối request |

Trên Linux, có thể quan sát một số thông tin phòng thủ:

```bash
# Tổng quan socket và UDP
ss -s
ss -u -a -n

# Thống kê giao thức/kernel
nstat -az | grep -E 'Udp|IpInDiscards|IpInReceives'

# Thống kê interface, packet và drop
ip -s link

# Conntrack occupancy nếu netfilter conntrack được dùng
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

Tên counter và mức chi tiết phụ thuộc kernel, driver và cấu hình. Lấy mẫu theo thời gian để thấy tốc độ tăng và thời điểm bắt đầu lỗi; một snapshot đơn lẻ có thể bỏ lỡ burst ngắn.

## 9. Packet capture và flow telemetry

Packet capture giúp xác định giao thức, địa chỉ, port, kích thước và nhịp traffic tại điểm bắt gói. Nhưng khi uplink đã bão hòa, capture trên server có thể chỉ thấy phần traffic còn đến được host. Khi đó, dữ liệu từ router biên, ISP hoặc dịch vụ scrubbing có giá trị hơn.

Filter Wireshark hữu ích cho điều tra UDP:

```text
# UDP traffic
udp

# UDP đến một dịch vụ cụ thể
udp.dstport == 9000

# Một địa chỉ đích
ip.dst == 198.51.100.20
```

Capture có giới hạn và bảo vệ dữ liệu nhạy cảm. Không nên lưu payload rộng hơn mức cần thiết; ưu tiên metadata flow khi có thể.

Với lưu lượng lớn, **NetFlow**, **IPFIX** hoặc **sFlow** thường hữu ích để tổng hợp flow/traffic mà không cần lưu toàn bộ packet. Các trường nên theo dõi gồm protocol, source/destination IP, source/destination port, bytes, packets, start/end time, ingress/egress interface và sampling rate. Ghi rõ sampling vì số liệu ước lượng từ sampled flow không tương đương đếm packet đầy đủ.

## 10. Phòng thủ tại mạng nguồn: ngăn source spoofing

Biện pháp có tác động rộng nhất với reflection là giảm khả năng gửi packet có source IP giả mạo:

- Triển khai source address validation tại ranh giới mạng khách hàng/ISP.
- Áp dụng ingress/egress filtering phù hợp với prefix được phép trên từng interface.
- Dùng uRPF strict hoặc loose khi phù hợp với topology; với mạng bất đối xứng/multi-homed, đánh giá kỹ trước khi bật strict.
- Kiểm tra anti-spoofing trên cloud network, VPN, container overlay và các điểm peering.
- Theo dõi packet bị drop bởi source validation để phát hiện rule cấu hình sai.

Một server nạn nhân thường không thể tự ngăn request giả mạo đã đi qua nhiều mạng khác nhau. Source validation cần được triển khai càng gần mạng phát traffic càng tốt, thường bởi ISP, hosting provider hoặc tổ chức quản lý mạng nguồn.

## 11. Hardening dịch vụ UDP có thể trở thành reflector

Quản trị viên cần rà soát dịch vụ UDP đang lắng nghe và chỉ công khai những dịch vụ thực sự cần thiết.

- Không vận hành open resolver DNS nếu không có chủ đích; giới hạn recursion cho mạng/client được phép.
- Với DNS authoritative, dùng Response Rate Limiting (RRL) hoặc cơ chế tương đương khi phù hợp để giảm response bất thường.
- Giới hạn NTP query/control chỉ cho các peer cần thiết; tắt chức năng quản trị không cần thiết và cập nhật phiên bản.
- Không để dịch vụ discovery, management hoặc cache UDP tiếp cận trực tiếp từ Internet nếu chúng chỉ dành cho mạng nội bộ.
- Dùng ACL theo source/destination, interface và service; đóng listener không dùng.
- Giới hạn kích thước response và số lượng response theo policy của giao thức.
- Theo dõi response/request ratio, packet rate và các mẫu truy vấn bất thường.

Không nên chặn toàn bộ UDP một cách mặc định. DNS, NTP, VPN, QUIC, thoại và nhiều dịch vụ thiết yếu có thể dùng UDP. Hãy áp dụng policy theo dịch vụ và nhu cầu thực tế.

## 12. Rate limiting và response control

Rate limiting giúp hạn chế tài nguyên mà một dịch vụ sử dụng để phản hồi. Có thể áp dụng ở nhiều cấp:

- Per-client hoặc per-prefix limit cho dịch vụ có danh tính nguồn đáng tin cậy.
- Global response budget để bảo vệ CPU/băng thông của dịch vụ.
- Response Rate Limiting ở DNS authoritative để giảm phản hồi lặp bất thường.
- Giới hạn kích thước response, số record hoặc mức độ chi tiết.
- Challenge/cookie hoặc xác thực nguồn trước khi gửi response lớn, nếu giao thức hỗ trợ.
- Ưu tiên request hợp lệ và giới hạn queue khi hệ thống quá tải.

Rate limit chỉ theo source IP có thể kém hiệu quả khi source bị giả mạo hoặc có nhiều client sau NAT dùng chung IP. Ngược lại, limit quá chặt theo IP có thể chặn nhầm nhiều người dùng hợp lệ. Kết hợp prefix, danh tính ứng dụng, request type, global budget và anomaly detection khi có thể.

## 13. Phòng thủ tại nạn nhân và upstream

Nếu traffic đã làm bão hòa đường truyền đến tổ chức, firewall tại server không thể phục hồi băng thông đã bị chiếm trước khi packet đến firewall. Cần xử lý ở upstream:

1. Liên hệ ISP/hosting provider hoặc bật dịch vụ DDoS protection đã được chuẩn bị.
2. Cung cấp destination IP/prefix, protocol, port, thời gian bắt đầu, bit rate/PPS và flow evidence.
3. Yêu cầu lọc hoặc scrubbing tại mạng biên upstream; tránh tự chặn rộng khi chưa xác định traffic hợp lệ.
4. Dùng Anycast hoặc phân tán dịch vụ khi kiến trúc và nhà cung cấp hỗ trợ.
5. Dùng ACL/RTBH/Flowspec chỉ theo quy trình được ISP và tổ chức phê duyệt, vì route blackhole có thể làm mất toàn bộ traffic đến địa chỉ bị áp dụng.
6. Sau khi giảm tải, kiểm tra dịch vụ UDP, conntrack, socket queue và ứng dụng để xác nhận hệ thống đã phục hồi.

**RTBH (Remote Triggered Black Hole)** có thể bảo vệ phần còn lại của mạng bằng cách loại bỏ traffic đến một đích bị tấn công, nhưng cũng làm đích đó không thể truy cập. Đây là biện pháp cuối cùng khi ưu tiên bảo vệ hạ tầng rộng hơn tính sẵn sàng của một dịch vụ.

## 14. Ứng phó khi đang có sự cố

Một runbook ngắn nên phân công rõ người theo dõi mạng, người vận hành dịch vụ và người liên hệ upstream.

1. Xác nhận phạm vi: một IP/port hay nhiều dịch vụ; xác định thời điểm và người dùng bị ảnh hưởng.
2. Ghi lại baseline và hiện trạng bit/s, PPS, drops, CPU, conntrack, UDP socket drops và latency.
3. Xác định traffic trực tiếp hay có dấu hiệu reflection; không cần biết chính xác nguồn tấn công mới bắt đầu giảm tác động.
4. Bật policy mitigation đã được kiểm thử: ACL hẹp, rate limit, response limiting hoặc scrubbing upstream.
5. Bảo vệ dịch vụ thiết yếu và tránh chặn nhầm DNS/NTP/VPN/QUIC hợp lệ.
6. Theo dõi tác động của từng thay đổi, rollback nếu làm gián đoạn traffic hợp lệ.
7. Lưu flow records, packet samples và log trong phạm vi cần thiết để điều tra sau sự cố.
8. Sau sự cố, rà soát dịch vụ UDP công khai, source validation, rate limits, capacity và quy trình phối hợp ISP.

## 15. Các hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| UDP không có handshake nên mọi UDP đều nguy hiểm | Rủi ro phụ thuộc dịch vụ, xác thực, source validation và policy; nhiều ứng dụng UDP hoàn toàn hợp lệ |
| Reflection và amplification là một khái niệm | Reflection dùng bên thứ ba gửi response; amplification là response lớn hơn request |
| Chặn UDP tại server sẽ giải quyết volumetric DDoS | Nếu uplink đã bão hòa, traffic bị chặn vẫn chiếm băng thông trước server |
| Chỉ cần rate limit theo source IP | Source IP có thể bị giả mạo hoặc nhiều người dùng chia sẻ IP; cần nhiều tín hiệu và kiểm soát upstream |
| Tắt toàn bộ UDP là cách phòng thủ tốt nhất | Có thể làm hỏng DNS, NTP, VPN, QUIC, thoại và các dịch vụ cần thiết |
| Thêm conntrack capacity giải quyết mọi UDP flood | Không xử lý được link saturation hoặc packet-rate exhaustion ở thiết bị khác |
| Mọi traffic UDP từ nhiều nguồn đều là reflection | Cần đối chiếu request/response, flow direction, baseline và đặc tính dịch vụ trước khi kết luận |

## 16. Những điểm cần nhớ

- UDP flood có thể nhắm vào băng thông, packet processing, conntrack hoặc ứng dụng.
- Reflection dùng dịch vụ bên thứ ba gửi phản hồi đến địa chỉ nguồn trong request; amplification xảy ra khi response lớn hơn request.
- UDP không xác thực source IP ở tầng transport; source address validation giúp giảm khả năng giả mạo.
- BCP 38/84, ingress/egress filtering và uRPF phù hợp có thể ngăn packet giả mạo rời mạng nguồn.
- Hardening DNS, NTP và các dịch vụ UDP công khai giúp giảm reflector có thể bị lạm dụng.
- Rate limiting và response limiting bảo vệ dịch vụ, nhưng cần tránh chặn nhầm client hợp lệ.
- Giám sát cả bit/s, packet/s, flow count, conntrack, socket drops và latency.
- Khi uplink đã bão hòa, cần ISP hoặc upstream scrubbing; firewall tại server không thể lấy lại băng thông đã mất.
- Anycast, ACL, FlowSpec và RTBH có trade-off về phạm vi và khả năng truy cập; áp dụng theo runbook đã phê duyệt.
- Lưu flow evidence và packet samples cần thiết, sau đó rà soát source validation, dịch vụ UDP mở và capacity.
