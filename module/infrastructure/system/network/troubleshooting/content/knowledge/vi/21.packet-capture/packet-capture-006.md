# Thu gói đồng thời ở hai đầu với dấu thời gian có thể đối chiếu

Người dùng báo một API HTTPS thỉnh thoảng treo khi gửi dữ liệu. Kỹ sư máy khách thấy TCP retransmission; kỹ sư máy chủ cho rằng server đã nhận request và gửi phản hồi đúng lúc. Họ đem hai tệp PCAP ra so: client ghi SYN lúc **10:00:00.112**, server ghi cùng SYN lúc **10:00:00.137**. Có thể kết luận độ trễ mạng bằng 25 ms không? **Chưa**: đồng hồ hai máy có thể lệch, timestamp được gắn ở các tầng khác nhau, và hai gói đang so có thể không cùng một lần truyền.

Bài thuộc chương **Bắt gói tin** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là thiết kế **capture đồng thời ở hai đầu**, lưu dấu thời gian có thể đối chiếu, ghép đúng flow qua NAT/proxy, phân biệt packet mất thật với capture thiếu, rồi dùng bằng chứng cùng DNS, IP, routing, TCP, TLS, HTTP/gRPC và log để tìm nguyên nhân thay vì thay cấu hình theo phỏng đoán.

Địa chỉ thuộc **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, hostname **api.example.test**, thời điểm và số liệu trong bài là **ví dụ tài liệu**. Chỉ dùng công cụ trên thiết bị và luồng được cấp quyền; PCAP có thể chứa dữ liệu nhạy cảm.

## 1. Hai điểm quan sát giải quyết câu hỏi gì?

Một capture tại nguồn chứng minh được packet **đã được quan sát tại nguồn**, không tự chứng minh packet qua gateway hay tới đích. Capture tại đích chứng minh packet **đã được ghi ở đích**, không tự chứng minh response quay lại nguồn. Hai capture có thể kiểm tra:

- SYN rời client nhưng có xuất hiện ở server không?
- Server nhận SYN và có phát SYN-ACK, RST hay ICMP liên quan không?
- Data TCP có đến nơi, byte ranges nào được ACK, ACK có quay về không?
- Dữ liệu lớn bị treo vì packet loss, PMTU, TCP flow control hay ứng dụng chậm?
- DNS query/responses, UDP datagrams hoặc TLS handshake đã đi qua hai ranh giới thế nào?
- Lỗi ở đường đi hay ở thiết bị đo, filter, timestamp và offload?

~~~mermaid
flowchart LR
  A["C1: Client<br/>capture + socket log"] --> F["Firewall / NAT / WAN"]
  F --> B["C2: Server<br/>capture + app log"]
  A -. "Flow, clock, PCAP" .-> T["Bảng đối chiếu"]
  B -. "Flow, clock, PCAP" .-> T
~~~

**Hai điểm không luôn xác định hop gây drop.** Nếu C1 có SYN nhưng C2 không có, lỗi có thể ở bất kỳ đoạn nào giữa chúng; cần điểm bắt bổ sung hoặc rule/counter/log mới định vị được. Một packet vắng trong file có thể là **network loss hoặc capture miss**.

## 2. Xác định hai đầu của đúng kết nối

Một connection TCP thường được nhận diện bởi:

\[
(\text{protocol},\ \text{source IP},\ \text{source port},\ \text{destination IP},\ \text{destination port})
\]

Ví dụ không qua proxy:

~~~text
Client A: 10.20.1.10:51432
Server B: 203.0.113.80:443
Protocol: TCP IPv4
FQDN: api.example.test
Test: một GET /health được phê duyệt
~~~

| Có thành phần trung gian | Client capture có thể thấy | Server capture có thể thấy | Cần để ghép |
| --- | --- | --- | --- |
| Router L3 thuần | 10.20.1.10:51432 → B:443 | Cùng IP:port TCP | SYN/SEQ/ACK và timestamp |
| SNAT | 10.20.1.10:51432 → B:443 | 198.51.100.10:42001 → B:443 | NAT translation/session log |
| DNAT | A:51432 → VIP:443 | A:51432 → Real-server:443 | DNAT mapping và rule |
| TLS reverse proxy | A:51432 → edge:443 | Edge:39120 → backend:8443 | **Hai TCP sessions**, proxy log/request ID |
| VPN/overlay | Inner TCP tuple | Inner/outer hoặc tuple NAT khác | Tunnel mapping, interface, encapsulation |
| HTTP CONNECT proxy | A kết nối proxy | Website thấy IP proxy | CONNECT log và tunnel endpoints |

**Không áp dụng TCP sequence numbers của client session cho upstream session của reverse proxy.** TCP/TLS termination tạo một connection khác với port, initial sequence, retry và timing riêng. Phải xác định topology trước khi chọn filter và câu hỏi.

## 3. Ghi bối cảnh để hai phép đo cùng điều kiện

Trước khi bắt, thống nhất:

| Trường | Ví dụ |
| --- | --- |
| Incident | INC-LAB-006 |
| Flow | Client A → api.example.test:443, TCP |
| Địa chỉ thực | DNS A/AAAA và IP đã chọn ở lần thử |
| Route | Source NIC, VLAN/VRF/VPN, gateway, NAT/proxy |
| Thao tác | Một request kiểm thử đã được phê duyệt, gắn request ID |
| Khung giờ | 03:00:00–03:01:00 UTC |
| Capture C1 | Client eth0, trước NAT |
| Capture C2 | Server ens192, sau NAT nếu có |
| Đồng hồ | UTC, NTP/PTP source/offset/uncertainty mỗi host |
| Giới hạn | Filter, snaplen, thời lượng, dung lượng, quyền truy cập |

**Khởi động capture trong cùng giây không bắt buộc.** Quan trọng là **hai khoảng bắt chồng lên nhau** và chứa cùng sự kiện. Một capture 10:00:00–10:01:00, capture kia 10:00:20–10:01:20 vẫn đối chiếu được request lúc 10:00:45 nếu metadata chính xác.

Ghi source/destination **IP thật**: DNS/CDN có nhiều địa chỉ; một phép ping tới IP A và curl kết nối IP B không phải cùng đường. Ở môi trường dual-stack, xác định ứng dụng thực dùng IPv4 hay IPv6. Với L7 proxy, ghi endpoint TCP thật ở mỗi đoạn, không chỉ URL người dùng.

## 4. “Dấu thời gian” có nhiều ý nghĩa khác nhau

| Khái niệm | Nội dung | Cạm bẫy |
| --- | --- | --- |
| UTC reference | Thời gian mong muốn so sánh toàn mạng | Không tự có nếu đồng hồ máy chưa chính xác |
| Wall-clock timestamp | Giá trị thời gian host gắn cho packet | Có thể nhanh/chậm, nhảy khi sync lại |
| Timezone | Cách chuyển từ UTC sang giờ hiển thị | Không phải clock offset vật lý |
| Timestamp resolution | Đơn vị nhỏ nhất PCAP biểu diễn | Nanosecond-resolution **không** có nghĩa accuracy 1 ns |
| Clock offset | Sai khác giữa clock host và UTC gần lúc bắt | Có thể drift trong cửa sổ đo |
| Clock uncertainty | Biên không chắc chắn của offset | Quyết định có đo one-way delay chính xác không |
| Timestamping point | NIC, driver, kernel hay phần mềm | Có queue/batching delay khác nhau |
| Clock step/slew | Đồng hồ nhảy/chỉnh dần khi sync | Offset không còn cố định |

**NTP** có thể đủ cho phân tích trên thang mili giây đến nhiều giây khi offset/uncertainty đã kiểm chứng. Nếu cần đo ở thang microsecond, cân nhắc **PTP hoặc timestamp phần cứng đồng bộ cùng time domain** và đánh giá sai số thực; không lấy việc hai máy báo “synchronized” làm cam kết độ chính xác.

### Quy ước clock offset trong bài

Định nghĩa:

\[
o_i = t_{\text{clock của máy }i} - t_{\text{UTC thật}}
\]

Nếu **o_i dương**, clock chạy nhanh hơn UTC; **o_i âm**, clock chạy chậm hơn UTC. Khi đó:

\[
t_{\text{UTC},i} \approx t_{\text{PCAP},i} - o_i
\]

Giả sử **cùng một SYN** được quan sát:

| Điểm | Timestamp ghi trong PCAP | Offset so UTC | UTC ước lượng |
| --- | --- | --- | --- |
| C1 client | 10:00:00.112 | +12 ms | 10:00:00.100 |
| C2 server | 10:00:00.137 | −8 ms | 10:00:00.145 |

Độ trễ quan sát đã hiệu chỉnh **45 ms**, không phải 25 ms. Nếu offset mỗi máy có độ bất định **±3 ms**, chỉ riêng clock tạo khoảng bất định bảo thủ **±6 ms** cho phép trừ hai timestamp, chưa tính timestamping delay và ghép packet sai.

\[
d_{\text{A→B}} \approx
  (t_{\text{B,PCAP}} - o_{\text{B}}) -
  (t_{\text{A,PCAP}} - o_{\text{A}})
\]

**Không được coi hai giá trị giống TCP SEQ là chắc chắn cùng một lần truyền**, vì TCP retransmission có thể dùng lại sequence/byte range. Ghép flags, TCP options, IP/port, payload length, thời điểm, NAT mapping và bối cảnh retransmission.

## 5. Độ bất định giới hạn kết luận latency

Một file pcapng lưu timestamp 9 chữ số thập phân nhưng offset clock mỗi máy ±5 ms **không thể đo one-way delay 50 µs đáng tin**. Nếu nghi latency một chiều 0,2 ms trong khi độ bất định hai đồng hồ lớn hơn nhiều, so timestamp trực tiếp có thể cho ra latency âm.

Các lựa chọn khi đồng hồ chưa đủ chính xác:

- **RTT tại một sensor:** SYN→SYN-ACK hoặc request→response trên cùng clock, không cần đồng bộ hai máy; nhưng bao gồm cả hai chiều và processing time.
- **Relative timing trong cùng PCAP:** so khoảng thời gian giữa gói cùng clock.
- **TCP sequence và ACK:** xác định byte ranges đi/đến, không đòi one-way timestamp chính xác.
- **NTP/PTP telemetry:** ghi offset/uncertainty trước/sau và hiệu chỉnh có công bố sai số.
- **Hardware capture chung nguồn thời gian:** khi cần phát biểu chính xác về microseconds.

**RTT/2 không tự bằng one-way delay.** Hai chiều có thể khác route, queue, tunnel và policy. Nếu đo SYN→SYN-ACK **40 ms** tại client, chỉ có thể báo đây là **thời gian handshake quan sát ở client**; không gán 20 ms cho mỗi chiều nếu chưa chứng minh giả định đối xứng.

## 6. Linux: ghi trạng thái đồng hồ trước và sau bắt

Các lệnh chỉ đọc trên host được cấp quyền:

~~~bash
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
date -Is
timedatectl status
~~~

Nếu host dùng chrony:

~~~bash
chronyc tracking
chronyc sources -v
~~~

Nếu dùng systemd-timesyncd và bản cài đặt hỗ trợ:

~~~bash
timedatectl timesync-status
~~~

Ghi **NTP/PTP source, trạng thái sync, offset/ước lượng sai số, root delay/dispersion nếu có**, timestamp đo và công cụ. Những trường đó không phải lúc nào cũng là biên sai số tuyệt đối; diễn giải theo implementation.

**Không chạy date -s, chronyc makestep, ntpdate hay đổi timezone giữa capture.** Điều chỉnh giờ có thể làm timeline nhảy, phá tương quan log và gây tác động hệ thống. Nếu đã có clock step trong cửa sổ, ghi sự kiện, chia khoảng phân tích và không dùng một offset cố định cho toàn file.

## 7. Windows: thời gian và công cụ bắt

PowerShell:

~~~powershell
Get-Date -Format o
(Get-Date).ToUniversalTime().ToString("o")
Get-TimeZone
w32tm /query /status
w32tm /query /source
w32tm /query /configuration
~~~

Đây là các thao tác đọc; **không tự dùng w32tm /resync** trong cửa sổ phân tích. Nếu tổ chức cho phép, có thể dùng Wireshark/Npcap hoặc công cụ bắt gói tích hợp theo phiên bản Windows. Ghi OS build, capture driver, interface, timezone, nguồn timestamp và lệnh/bộ lọc đã dùng. Windows PowerShell có thể có alias curl: gọi **curl.exe** khi cần chương trình curl thực.

Một PCAP đọc ở hai timezone khác nhau có thể hiển thị lệch **7 giờ** dù timestamp tuyệt đối trùng. Thống nhất hiển thị **UTC hoặc frame.time_epoch**; timezone chỉ quyết định cách biểu diễn, không sửa clock offset thật.

## 8. Linux: lệnh tcpdump thu đồng thời

Trên client, sau khi đã xác định interface eth0 và đích:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -B 4096 -c 500 \
  -w /secure/incident/inc-006-client.pcap \
  'tcp and host 203.0.113.80 and port 443'
~~~

Trên server, khi **không có NAT**:

~~~bash
sudo tcpdump -i ens192 -nn -s 0 -B 4096 -c 500 \
  -w /secure/incident/inc-006-server.pcap \
  'tcp and host 10.20.1.10 and port 443'
~~~

Đường **/secure/incident/** chỉ là placeholder: cần tạo/quy định trước theo tổ chức, không tự ý ghi ra thư mục public. **-c 500** dừng sau 500 gói bắt được, nên một luồng nhiều packet có thể kết thúc capture sớm; chọn time window/rotation và số lượng theo lưu lượng thực. **-s 0** giữ toàn packet, có thể chứa dữ liệu nhạy cảm; chỉ dùng khi được phép và mục tiêu cần payload.

Nếu server thấy **post-SNAT IP**:

~~~bash
sudo tcpdump -i ens192 -nn -s 128 -c 500 \
  -w /secure/incident/inc-006-server-snat.pcap \
  'tcp and host 198.51.100.10 and port 443'
~~~

Snaplen **128 byte** giúp giảm payload nhưng có thể cắt dữ liệu cần cho một số phân tích, nhất là packet có nhiều extension headers; ghi giới hạn ấy. Cần **khác tên file mỗi lần chạy** nếu tránh overwrite. Muốn kiểm tra ICMP PMTU từ router khác IP server:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -c 600 \
  -w /secure/incident/inc-006-client-icmp.pcap \
  'icmp or icmp6 or (tcp and host 203.0.113.80 and port 443)'
~~~

**Không lọc ICMP chỉ theo source IP của server:** ICMP Fragmentation Needed/Packet Too Big có thể do router trung gian phát. Với IPv6, đổi filter theo IPv6 destination thật. Với HTTP/3 QUIC, phải bắt **UDP 443**, không chỉ TCP.

## 9. BPF capture filter khác Wireshark display filter

| Câu hỏi | Capture filter (tcpdump/libpcap) | Display filter (Wireshark) |
| --- | --- | --- |
| TCP 443 đến một host | tcp and host 203.0.113.80 and port 443 | tcp.port == 443 && ip.addr == 203.0.113.80 |
| SYN chưa có ACK | tcp | tcp.flags.syn == 1 && tcp.flags.ack == 0 |
| TCP RST | tcp | tcp.flags.reset == 1 |
| DNS UDP/TCP/53 | port 53 and (tcp or udp) | dns |
| ICMPv4 frag-needed | icmp | icmp.type == 3 && icmp.code == 4 |
| ICMPv6 Packet Too Big | icmp6 | icmpv6.type == 2 |
| QUIC UDP 443 | udp port 443 | udp.port == 443 |

**tcp.stream == 3 không phải BPF capture filter.** Đây là số stream do Wireshark gán khi phân tích từng file; cùng số stream giữa hai PCAP **không khẳng định cùng connection**.

### Bảy lỗi filter phổ biến

1. Server lọc theo IP client **trước NAT**, nên không thấy luồng sau SNAT.
2. Dùng **dst port 443** nên bỏ qua gói phản hồi **src port 443**.
3. Chỉ bắt IPv4 trong khi DNS/ứng dụng chọn IPv6.
4. Chỉ bắt TCP, trong khi ứng dụng dùng UDP/QUIC hoặc cần ICMP lỗi router.
5. Đo website bên ngoài nhưng ứng dụng thật kết nối tới **HTTP proxy**.
6. Bắt host eth0 nhưng luồng đi qua VPN interface, container namespace hoặc egress NIC khác.
7. Capture trên một L7 proxy nhưng cố ghép một TCP session xuyên proxy như router thuần.

Trước phép thử chính, dùng một request đã được cấp quyền xác nhận filter thấy **hai chiều** của đúng luồng, rồi ghi filter nguyên văn vào biên bản.

## 10. Xem timestamp và TCP fields bằng tshark

Phân tích file đã có, không phát gói mới:

~~~bash
tshark -r /secure/incident/inc-006-client.pcap \
  -T fields -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.flags -e tcp.seq_raw -e tcp.ack_raw
~~~

Các trường raw TCP sequence/ack có thể phụ thuộc bản Wireshark/tshark; khi cần kiểm tra phiên bản và field availability theo tài liệu của công cụ. Với IPv6, thêm ipv6.src/ipv6.dst. **frame.time_epoch** diễn đạt thời gian theo Unix epoch, giúp giảm nhầm timezone, **không tự hiệu chỉnh clock offset**.

Chọn SYN, FIN, RST trong file:

~~~bash
tshark -r /secure/incident/inc-006-client.pcap \
  -Y 'tcp.flags.syn == 1 or tcp.flags.reset == 1 or tcp.flags.fin == 1' \
  -T fields -e frame.time_epoch -e tcp.flags \
  -e tcp.seq_raw -e tcp.ack_raw
~~~

**-Y** là display filter lúc đọc file; bộ lọc capture lúc thu là cú pháp khác. Trong Wireshark có thể chọn hiển thị thời gian UTC/epoch và delta theo packet, nhưng **relative time của hai file có điểm bắt đầu khác nhau** nên không dùng hai relative values để trừ trực tiếp.

## 11. Ghép cùng TCP packet qua hai điểm

Trong đường L3/NAT đơn giản, ưu tiên ghép:

- IP/port sau khi đối chiếu NAT translation, protocol và interface/chiều.
- TCP SYN và **initial sequence number**, flags/options (MSS, Window Scale, SACK, TCP Timestamp).
- Raw **SEQ/ACK**, TCP payload length và byte ranges trong stream.
- Timestamp đã hiệu chỉnh có uncertainty, tránh ghép với retransmission sai.
- IP ID/TTL/Hop Limit và checksum **chỉ là dấu hiệu phụ** vì có thể thay trên đường.

Ví dụ không qua NAT:

~~~text
C1: SYN seq=100000, 10.20.1.10:51432 → 203.0.113.80:443
C2: SYN seq=100000, 10.20.1.10:51432 → 203.0.113.80:443
C2: SYN-ACK seq=800000, ack=100001
C1: SYN-ACK seq=800000, ack=100001
~~~

**Relative TCP sequence number** mà Wireshark hiển thị có thể khác khi một file thiếu SYN; dùng raw sequence hoặc biết base của mỗi hướng. **TCP Timestamp option TSval/TSecr không phải Unix/UTC timestamp**; đó là giá trị tick do TCP stack quản lý, không thể dùng thay NTP/PTP offset.

| Trường | Có thể thay khi đi qua mạng? | Cách dùng |
| --- | --- | --- |
| IP/port | NAT có thể đổi | Cần mapping |
| Ethernet MAC | Đổi qua router | Không dùng làm định danh end-to-end |
| TTL/Hop Limit | Giảm mỗi router | Hỗ trợ nhận diện chặng |
| TCP SEQ/ACK | Thường giữ qua NAT L3/L4 | Tốt để ghép byte ranges, trừ khi proxy/ALG khác |
| MSS option | Có thể bị clamp | So trước/sau tunnel |
| IP checksum | Thay cùng IP/TTL hoặc bị NIC offload | Không tự là lỗi |
| frame.number/tcp.stream | Cục bộ cho từng file | Không dùng làm khóa ghép hai file |

## 12. Ghép UDP, DNS, ICMP và QUIC

UDP không có TCP sequence/ACK. Cần **5-tuple, payload size, transaction/request ID khi có, thời gian và endpoint logs**.

Ví dụ DNS truyền thống:

~~~text
Client: 10.20.1.10:53000 → Resolver 192.0.2.53:53
DNS ID=0x12ab, QNAME=api.example.test, QTYPE=A
Resolver → Client: cùng ID, NOERROR, có answer
~~~

**DNS ID 16 bit có thể trùng**; ghép thêm source port, resolver, QNAME/QTYPE và time window. Với DNS-over-HTTPS/DoT, PCAP có thể không đọc được DNS message; dùng endpoint logs được phép.

Với ICMP Echo, identifier/sequence và payload giúp ghép probe; **ICMP control-plane có thể bị rate-limit**, không coi mất ping là mất gói TCP. Với ICMP lỗi, router có thể trích dẫn original IP packet: đọc quoted header để ghép flow.

Với **QUIC/HTTP/3**, UDP source/destination có thể đổi khi connection migration; QUIC connection ID có thể giúp ghép nếu hiện rõ, còn packet numbers/nhiều nội dung mã hóa; cần endpoint telemetry để phân tích sâu. Không lấy TCP capture làm bằng chứng QUIC không phát request.

## 13. Khi nào capture ở hai đầu không đủ để tính one-way latency?

Một giới hạn quan trọng:

~~~text
Clock C1 uncertainty: ±5 ms
Clock C2 uncertainty: ±5 ms
Chênh timestamp đã hiệu chỉnh: +3 ms
Bound chỉ từ đồng hồ: có thể tới ±10 ms
~~~

**Không thể kết luận true network delay 3 ms** với độ bất định lớn như vậy. Nhưng vẫn có thể dùng **TCP SEQ/ACK** để biết data đã được server nhận chưa; dùng **RTT từ một host** để theo dõi xu hướng và log application để xem thời gian xử lý.

Nếu clock có step giữa capture, phải chia thành nhiều khoảng hoặc thiết kế nguồn timestamp khác. Nếu muốn đo microsecond one-way delay, sử dụng hardware timestamp/PTP theo kiến trúc đã xác minh, không “sửa đẹp” PCAP gốc.

## 14. Bảo mật và chất lượng phép đo trước khi phân tích loss

- **Capture có thể lộ dữ liệu:** payload HTTP không mã hóa, DNS names, IP riêng, cookies, tokens, metadata TLS, địa chỉ người dùng. Dùng quyền tối thiểu, filter và thời lượng giới hạn.
- **PCAP gốc phải giữ nguyên:** thêm checksum/hash theo quy trình nội bộ, lưu người thu, công cụ, ngày giờ, filter và nơi lưu. Dùng bản sao đã ẩn dữ liệu khi chia sẻ.
- **Snaplen quá nhỏ** có thể cắt TCP options, ICMP quotation hoặc gRPC/HTTP headers. **Snaplen 0** bắt toàn packet có thể vượt yêu cầu bảo mật.
- **Capture buffer/kernel drops** phản ánh mất packet trong đường bắt, không mặc nhiên mất packet trên mạng.
- **SPAN/TAP và NIC offload** có thể làm sensor không thấy một chiều hoặc hiển thị segment size khác thực.
- **NTP resync/clock step** thay đổi timeline; ghi lại thay vì âm thầm sửa.
- **Không tự chạy stress test/flood**, reset NIC, clear conntrack, đổi MTU/firewall hoặc time service để “làm capture rõ hơn”.

**Lưu ý:** khi tcpdump kết thúc, các số “packets received by filter” và “packets dropped by kernel” có semantics tùy libpcap/platform. **Dropped-by-kernel=0 không chứng minh mọi packet trên dây đều đã được bắt**; phần cứng, SPAN, sensor và filter còn có thể bỏ sót.

## 15. Phân biệt network loss và capture loss bằng sequence/ACK

Một đoạn TCP có thể được truyền lại khi sender chưa có ACK xác nhận đúng tiến triển. Ví dụ:

~~~text
C1 client: DATA seq=1001 len=1448, UTC 03:00:01.000
C1 client: DATA seq=1001 len=1448, UTC 03:00:02.000 (retransmit)
C2 server: chỉ thấy bản gửi lại, UTC 03:00:02.042
C2 server: ACK=2449, UTC 03:00:02.044
C1 client: nhận ACK=2449, UTC 03:00:02.083
~~~

Nếu hai capture thực sự bao phủ toàn cửa sổ, filter đúng, clock đủ tốt và không có capture miss đáng kể, mẫu này **ủng hộ data bản đầu không tới C2**. Tuy nhiên, một nguyên nhân khác cũng gây retransmission là **ACK của bản đầu bị mất**. Cần xem liệu C2 có nhận bản đầu và gửi ACK sớm hơn hay không trước khi phân loại chiều lỗi.

| Dấu hiệu | Điều có thể suy ra | Phép kiểm bổ sung |
| --- | --- | --- |
| C1 gửi data, C2 không thấy | Nghi data không tới C2 | Capture drops/filter/path, điểm đo giữa hai đầu |
| C2 nhận data và phát ACK, C1 không thấy ACK | Nghi lỗi đường ACK chiều về | Capture gần firewall/return path |
| C2 có đầy đủ data, C1 retransmit vẫn tăng | ACK loss hoặc thông tin ACK chưa đến sender | So ACK byte number, SACK và retrans timing |
| C2 nhận data out-of-order | Có thể reorder hoặc packet mất trước đó | So SACK, C1 sequence và offload |
| C1 thấy RST nhưng C2 không phát RST | Middlebox/proxy có thể tạo reset | Log policy và capture hai phía middlebox |
| C1/C2 PCAP khác số packet | Không đủ tính loss rate | TSO/GRO, filter, capture loss, NAT/proxy |

**Wireshark báo “TCP Retransmission” là kết quả heuristic của analyzer**, không phải flag nằm trong TCP header. Cần so **raw SEQ, data length, cumulative ACK và SACK**. Một duplicate ACK có thể do out-of-order, không nhất thiết tương ứng đúng một packet bị mất.

### TCP receive window là một trường hợp khác

Nếu receiver quảng bá **Window = 0**, sender có thể tạm ngưng gửi data và gửi zero-window probes; luồng treo không nhất thiết có packet loss. Hai PCAP giúp xác nhận server đã ACK dữ liệu và host nhận có cấp thêm receive window không. Đối chiếu application logs, socket buffers và CPU/disk khi cần.

## 16. TCP handshake và reset: phân định hai chiều

| C1 client | C2 server | Cách diễn giải có căn cứ |
| --- | --- | --- |
| SYN gửi nhiều lần | Không thấy SYN | Nghi lỗi giữa C1/C2, phải loại trừ capture miss |
| SYN gửi | Server nhận SYN, không phát SYN-ACK | Kiểm tra server stack/listener/firewall local |
| SYN gửi rồi timeout | Server gửi SYN-ACK đúng phiên | Nghi chiều về, NAT/route/stateful firewall |
| Nhận RST có source IP server | Server không thấy SYN và không phát RST | Có thể middlebox tạo RST |
| Nhận RST | Server có nhận SYN và phát RST | Server port đóng/không có listener là ứng viên |
| TCP established | HTTP vẫn lỗi | Kiểm tra TLS/HTTP, proxy/backend và request logs |

Khi một firewall thực hiện SNAT hoặc DNAT, phải ghép **tuple trước/sau NAT** để tránh kết luận nhầm C2 “không thấy SYN”. Một middlebox có thể tạo RST với source IP tương tự server; muốn xác nhận tác giả cần **capture trực tiếp tại server và firewall log/action**, không chỉ đọc TTL của một RST.

**Lưu ý về SYN retransmission:** một SYN gửi lại có thể giữ cùng initial sequence number, nhưng trường IP ID, TCP timestamp value hoặc thời điểm khác. Ghép packet gốc với bản gửi lại theo toàn bộ bối cảnh, đừng trừ hai timestamp từ hai lần SYN khác nhau và gọi đó là one-way latency.

## 17. NAT và double NAT: ghép gói qua các lần đổi địa chỉ

Ví dụ:

~~~text
Pod: 10.244.2.7:53001 → 203.0.113.80:443
Node SNAT: 10.20.2.10:51020 → 203.0.113.80:443
Gateway SNAT: 198.51.100.10:42020 → 203.0.113.80:443
Server: thấy remote peer 198.51.100.10:42020
~~~

Để nối PCAP tại pod và server, cần biết **cả hai mapping** và đúng thời gian chúng tồn tại. Một nguồn NAT có thể giữ nguyên port, một nguồn khác đổi port; cùng số port giữa hai capture không tự chứng minh cùng flow. Nếu load balancer hoặc proxy terminate TCP, sequence space cũng thay đổi và cần log session ở L7.

Trong Linux gateway, đọc trạng thái conntrack bằng công cụ được cấp quyền và filter có kiểm soát khi hữu ích:

~~~bash
sudo conntrack -L -p tcp \
  --orig-src 10.20.2.10 --orig-dst 203.0.113.80
~~~

Lệnh có thể nặng trên gateway lớn và lộ dữ liệu nhạy cảm; cần kiểm tra hỗ trợ cú pháp theo phiên bản. **Không dump toàn bộ conntrack table** nếu một bảng NAT session log đã đủ. Nếu NAT appliance/cloud, dùng mapping/flow logs mà nhà cung cấp hỗ trợ.

## 18. Proxy HTTP/TLS/gRPC: nối request, không nối packet sai lớp

Một reverse proxy có thể tạo hai phiên:

~~~text
Client 10.20.1.10:51432 → Edge 192.0.2.10:443       (session #1)
Edge 192.0.2.10:39120 → Backend 203.0.113.80:8443  (session #2)
~~~

**Không có một TCP SYN đi xuyên qua proxy từ client đến backend.** Proxy nhận request và tạo/upstream reuse connection độc lập. Để nối C1 và C2:

1. Thu frontend access log gắn **request ID/traceparent**.
2. Thu upstream connect/handshake, queue, retry, timeout và backend ID.
3. Ghi HTTP version, Host/:authority, path trước/sau rewrite, scheme và phương thức.
4. Với gRPC, đọc service/method và **grpc-status trong trailers**, không chỉ HTTP status 200.
5. So timestamps sau khi hiểu log là start/end của request hay thời điểm log được flush.

TLS có thể che nhiều trường HTTP trong PCAP thụ động. **Không tự bật TLS decryption hoặc thu secrets** nếu không được cấp quyền; log/telemetry của endpoint hoặc proxy thường đủ để đối chiếu request. HTTPS 502 do proxy trả trước khi gọi backend không phải bằng chứng “TCP packet mất” trên đường backend.

## 19. ICMP, UDP và QUIC khi so hai đầu

**ICMP error** thường do router trung gian phát nên source IP không phải server. Ví dụ IPv4 **Type 3 Code 4** báo fragmentation needed; IPv6 **Type 2** báo Packet Too Big. Bắt cùng TCP/UDP + ICMP phù hợp, đọc phần **quoted original IP header** để nối flow. Chặn ICMP cần thiết có thể gây Path MTU black hole dù SYN/ACK nhỏ vẫn qua.

**UDP DNS** cần ghép source/destination, port, DNS ID và câu hỏi; query có thể retry cùng ID/khác port. **QUIC** chạy trên UDP, có thể dùng connection ID để nối qua migration nếu nhìn thấy, nhưng packet numbers và nhiều nội dung có thể được mã hóa.

| Loại flow | Khóa ghép hữu ích | Điều cần tránh |
| --- | --- | --- |
| TCP | Tuple + raw SEQ/ACK + flags + options | Dùng tcp.stream giống nhau hai file |
| DNS UDP/53 | Tuple + DNS ID + QNAME/QTYPE + time | Dùng DNS ID 16 bit một mình |
| ICMP Echo | ID/sequence + target + payload/time | Coi ping loss bằng app packet loss |
| ICMP errors | Type/code + quoted original packet | Lọc tất cả ICMP theo IP server |
| QUIC | UDP tuple + connection ID/endpoint logs | Áp TCP MSS/SEQ cho QUIC |
| L7 proxy | Request ID/trace ID + upstream logs | Coi two TCP sessions là một |

## 20. Thêm điểm bắt khi hai đầu chỉ khoanh được “ở giữa”

~~~mermaid
flowchart LR
  C1["C1 Client"] --> S["Switch / gateway"]
  S --> C2["C2 Firewall inside"]
  C2 --> F["Firewall / NAT"]
  F --> C3["C3 Firewall outside"]
  C3 --> W["WAN / tunnel"]
  W --> C4["C4 Server"]
~~~

| Có tại | Vắng tại | Kết luận thận trọng |
| --- | --- | --- |
| C1 | C2 | Điều tra client L2/gateway, SPAN/filter tại C2 |
| C2 | C3 | Điều tra firewall ACL/NAT/route, offload/capture tại C3 |
| C3 | C4 | Điều tra WAN/tunnel/server NIC, return route chưa liên quan tới gói chiều đi |
| C4 server gửi SYN-ACK | C1 không nhận | Điều tra chiều về, state/NAT/HA và capture |
| C4 đã nhận/ACK toàn bộ request | App vẫn trả chậm | Ưu tiên backend/TLS/HTTP/proxy processing và response path |

Nếu C2 thấy SYN, C3 không thấy, **không ngay lập tức kết luận firewall DROP**. C3 có thể đặt sai interface, chỉ một chiều, hoặc hardware offload khiến PCAP thiếu. Cần rule hit/drop counters, session log và mapping cùng timestamp. Khi đủ bằng chứng, có thể báo cơ chế trực tiếp là DROP trên F; nguyên nhân gốc vì sao rule xuất hiện cần change history.

## 21. Tình huống A — SYN thấy ở nguồn nhưng không ở đích

**Bối cảnh:** client A tới server B:443 timeout. C1 thấy SYN và các lần retransmission; C4 không thấy SYN của flow tương ứng.

~~~text
C1: SYN seq=100000 at UTC 03:00:00.100
C1: SYN retransmit at UTC 03:00:01.130
C4: không thấy SYN của tuple đã được kiểm tra
C1/C4: capture drop counters đã ghi, chưa có C2/C3
~~~

**Quan sát:** SYN có tại nguồn, vắng ở capture đích. **Không đủ để gọi chính xác firewall DROP**. Kiểm tra filter, IP/NAT, NIC/span drops, route khác; lấy capture và log gần firewall/WAN. Nếu C2 thấy SYN và firewall F log DROP phù hợp tuple/time trong khi C3 không thấy, lúc đó cơ sở quy cơ chế cho F mạnh hơn.

## 22. Tình huống B — Server có SYN-ACK nhưng client timeout

**Bối cảnh:** C1 có SYN, C4 nhận SYN và phát SYN-ACK; C1 chỉ thấy SYN retransmission.

**Phép đo tiếp:** ghép initial sequence và ACK, xác nhận C4 outgoing capture, so C3→C2→C1 theo chiều về, NAT state/HA failover và firewall action logs. **Không kết luận server không phản hồi** khi PCAP đã cho thấy SYN-ACK được phát. Cũng không coi capture C4 một mình là bằng chứng packet đã rời NIC nếu có offload/capture location khác.

## 23. Tình huống C — Latency âm do clock lệch

**Bối cảnh:** C1 ghi SYN 10:00:00.120; C4 ghi cùng SYN 10:00:00.100. Nếu trừ thẳng, “transit” âm 20 ms.

~~~text
C1 clock offset +30 ms: C1 UTC ≈ 10:00:00.090
C4 clock offset -10 ms: C4 UTC ≈ 10:00:00.110
Ước lượng transit sau hiệu chỉnh ≈ 20 ms
~~~

**Giải thích:** clock offset làm sai thứ tự khi so hai điểm. Cần nguồn time service và uncertainty gần phép đo; không sửa PCAP gốc hoặc tuyên bố 20.000 ms chính xác khi NTP có sai số vài ms.

## 24. Tình huống D — Client retransmit vì ACK thất lạc

**Bối cảnh:** C1 gửi DATA seq=1001 len=1000; C4 nhận data lần đầu và phát ACK=2001; C1 không thấy ACK đầu rồi retransmit. C4 nhận bản lặp.

**Nhận định:** data gốc đã đến server; ứng viên là **ACK loss chiều server→client** hoặc capture client thiếu ACK. So capture đường về, NAT/conntrack và response filtering. Chỉ xem retransmission ở C1 có thể khiến kỹ sư quy sai thành data loss chiều đi.

## 25. Tình huống E — Filter server bỏ sót source đã SNAT

**Bối cảnh:** C1 thấy 10.20.1.10:51432→203.0.113.80:443. C4 filter theo IP 10.20.1.10 và không thấy gì. Nhưng gateway SNAT thành 198.51.100.10:42001, server thực thấy IP này.

**Cơ chế đo sai:** filter C4 không phù hợp đường đã dịch. Ghi NAT session mapping, chỉnh filter của lần thử **được phép**, ghép SYN sequence/options và timestamp. Không gọi “NAT đã làm mất SYN” chỉ từ filter không đúng.

## 26. Tình huống F — Proxy làm hai sequence spaces khác nhau

**Bối cảnh:** C1 thấy client TCP/TLS đến edge, C4 chỉ thấy edge→backend với local port khác và sequence khác. Backend request có HTTP 200 nhưng client báo HTTP 502.

**Điều tra:** reverse proxy có thể terminate TLS, retry một backend khác hoặc trả lỗi khi đọc upstream. Cần frontend/backend logs theo request ID, upstream connect/timing, HTTP status tại từng hop và TCP captures tương ứng. **Không ghép raw SEQ giữa hai TCP sessions.**

## 27. Tình huống G — Capture loss bị hiểu nhầm thành mạng mất 20%

**Bối cảnh:** C1 có 1.000 TCP segments; C4 file chỉ ghi 800. Nhưng tcpdump phía server báo capture drop tăng; server ACK đã xác nhận đủ byte stream.

**Kết luận:** không thể dùng 800/1.000 để báo 20% network loss. Ưu tiên đánh giá sensor, giới hạn filter/snaplen, tăng buffer phù hợp hoặc dùng TAP/counters theo quyền được cấp. PCAP thiếu không chứng minh packet không đến server.

## 28. Tình huống H — Download treo do PMTU black hole

**Bối cảnh:** C1 và C4 đều thấy TCP handshake và request nhỏ. Server phát data segments lớn, client không nhận byte ranges ấy. Router chiều về ghi oversize DF drops, phát ICMPv4 Type 3 Code 4 nhưng firewall chặn.

**Cơ chế có bằng chứng:** packet lớn vượt Path MTU và sender không nhận thông điệp giảm kích thước. Hai đầu capture chỉ cho thấy thiếu data; **router counters/ICMP capture** xác nhận cơ chế PMTUD. Không thay chứng thư TLS, HTTP timeout hay DNS khi triệu chứng thuộc packet size/path.

## 29. Tình huống I — NTP tốt nhưng phép đo yêu cầu microsecond

**Bối cảnh:** cần phát hiện thêm 50 microseconds one-way delay. Hai host đều báo NTP synchronized nhưng offset uncertainty ±2 ms.

**Kết luận:** không thể chứng minh 50 µs khác biệt từ hai software timestamp clocks đó. Cần cùng time domain được kiểm chứng (PTP/hardware timestamp) hoặc sử dụng RTT/relative timing với giới hạn rõ. **Độ phân giải nanosecond của pcapng không tăng accuracy của clock.**

## 30. Những ngộ nhận cần tránh

| Nhận định vội | Cách kiểm chứng |
| --- | --- |
| “Hai máy cùng timezone nên so PCAP được.” | Offset, uncertainty và timestamp source mới là điều kiện |
| “Đã bật NTP tức offset=0.” | Ghi offset và sync quality trước/sau |
| “Timestamp có 9 chữ số nên chính xác nanosecond.” | Tách resolution khỏi accuracy |
| “Một chiều bằng RTT/2.” | Chỉ là giả định đối xứng, cần ghi giới hạn |
| “Không có packet trong file = mạng drop.” | Kiểm tra filter, capture drops, offload và path |
| “Dropped-by-kernel=0 bảo đảm capture đủ.” | Sensor/NIC/SPAN/overlay vẫn có thể thiếu |
| “tcp.stream ở hai PCAP giống số nên cùng flow.” | Stream index là cục bộ từng file |
| “TSval là giờ UTC của TCP.” | TSval/TSecr là tick của TCP stack |
| “Retransmission chứng minh data gốc mất.” | ACK có thể mất; so raw SEQ/ACK tại server |
| “RST mang source server do server tạo.” | Proxy/firewall có thể tạo RST, cần capture server |
| “Packet 64 KB tại host đã đi nguyên trên dây.” | TSO/GSO/GRO và NIC segmentation |
| “TLS encrypted nghĩa là PCAP vô ích.” | TCP, IP, ICMP, timing, seq/ACK vẫn quan sát được |
| “HTTP 200 nghĩa gRPC thành công.” | Xem grpc-status/trailers hoặc endpoint logs |
| “File thiếu gói thì chỉ cần bắt rộng hơn.” | Filter quá rộng có thể gây capture drops và lộ dữ liệu |
| “Chỉnh timestamp PCAP gốc cho khớp.” | Giữ gốc; correction dưới dạng bảng/bản sao dẫn xuất |

## 31. Quy trình chẩn đoán theo thứ tự bằng chứng

~~~mermaid
flowchart TD
  A["Định nghĩa triệu chứng DNS/TCP/TLS/HTTP"] --> B["Xác định đúng flow, NAT/proxy và hai điểm đo"]
  B --> C["Đọc đồng hồ UTC, offset/uncertainty và route"]
  C --> D["Bắt hai đầu trong cửa sổ giao với filter được duyệt"]
  D --> E["Ghi counters, capture quality, logs và request ID"]
  E --> F{"Có cùng flow/packet để ghép?"}
  F -->|Không| G["Kiểm tra NAT, proxy, filter, path, capture miss"]
  F -->|Có| H["Ghép SYN, SEQ/ACK, time correction có sai số"]
  G --> H
  H --> I{"Có định vị chặng lỗi chưa?"}
  I -->|Chưa| J["Bổ sung C2/C3, ACL/NAT counters và endpoint logs"]
  I -->|Có| K["Tách lỗi mạng, clock, capture và ứng dụng"]
  J --> K
  K --> L["Kết luận theo mức chứng cứ, thay đổi được duyệt và đo lại"]
~~~

Checklist:

1. **Xác nhận lỗi:** URL/flow, nguồn, IP đích, protocol, stage DNS/TCP/TLS/HTTP và timestamp.
2. **Chọn điểm:** cùng session L3 hay hai session do proxy terminate; vẽ return path.
3. **Ghi thời gian:** UTC/timezone, clock source, offset/uncertainty, drift/step trước và sau.
4. **Chọn capture:** đúng interface, BPF hai chiều, snaplen, buffer, file path, cửa sổ, quyền.
5. **Thu và lưu chứng cứ:** PCAP, packet/drop counters, tool versions, NAT translation và request logs.
6. **Ghép flow:** tuple, SYN/SEQ/ACK/TCP options hoặc UDP transaction identifiers phù hợp.
7. **So thời gian:** dùng UTC đã hiệu chỉnh **chỉ nếu uncertainty đủ nhỏ**, không thì dùng relative timing/RTT.
8. **Tìm chặng:** nếu thiếu packet, thêm điểm đo, counter, log, loại trừ capture miss.
9. **Đối chiếu ứng dụng:** TLS handshake, HTTP status/Location, gRPC status, backend logs.
10. **Kết luận/khắc phục:** phân biệt cơ chế trực tiếp và nguyên nhân gốc, có phê duyệt/rollback, nghiệm thu từ nguồn từng lỗi.

## 32. Mẫu phiếu đối chiếu hai đầu

~~~text
Incident ID / người điều phối / time window UTC:
Thao tác người dùng, lỗi gốc, tần suất, request ID:
Client FQDN, A/AAAA, source/destination IP:port:
Route hai chiều, VLAN/VPN, NAT/proxy/overlay, capture points:
C1 host/interface/OS/driver và vị trí capture:
C2 host/interface/OS/driver và vị trí capture:
C1 time source, UTC, timezone, clock offset/uncertainty:
C2 time source, UTC, timezone, clock offset/uncertainty:
Clock status/offset trước/sau, event step/slew:
Capture filter, snaplen, buffer, duration và packet count:
Capture drops/NIC offload/SPAN limits mỗi điểm:
NAT mapping hoặc proxy upstream connection/request ID:
TCP initial SEQ, raw SEQ/ACK, flags, payload len:
UDP transaction ID/QUIC ID khi phù hợp:
ICMP errors, TLS handshake, HTTP/gRPC logs:
Packet tương ứng ở cả hai file, time correction và bound:
Những packet thiếu/tái truyền theo chiều, capture confidence:
Counters/policy/conntrack/route ở chặng nghi lỗi:
Giả thuyết, phép đo loại trừ, mức chắc chắn:
Nguyên nhân trực tiếp / root cause nếu đủ bằng chứng:
Nơi lưu PCAP gốc, quyền, checksum và retention:
Change được duyệt, rollback, phép thử trước/sau:
~~~

### Hai mẫu kết luận

**Chưa đủ:**

> “C1 thấy SYN và retransmission đến B:443, C2 không ghi nhận SYN nhưng chưa xác minh SNAT tuple, filter và capture drops. Chưa có căn cứ kết luận firewall DROP. Cần NAT translation log và capture quanh gateway với time window đồng nhất.”

**Đã khoanh cơ chế trực tiếp:**

> “Trong cửa sổ 03:00 UTC, C1 phát SYN seq 100000, firewall inside C2 ghi nhận cùng SYN; firewall outside C3 không thấy gói sau khi ghép NAT mapping và kiểm tra capture quality. F log policy 207 action DROP khớp 5-tuple/timestamp, counter tăng phù hợp; C4 không nhận SYN. Cơ chế trực tiếp là DROP tại F theo rule 207, còn nguyên nhân gốc của policy cần change history.”

## 33. Bài tự luyện có gợi ý đáp án

### Bài 1 — Hiệu chỉnh offset đúng dấu

C1 timestamp 10:00:00.112, clock +12 ms; C2 10:00:00.137, clock −8 ms. Độ trễ quan sát sau hiệu chỉnh?

**Gợi ý:** UTC C1=10:00:00.100, UTC C2=10:00:00.145 → **45 ms**. Nếu mỗi clock có uncertainty ±3 ms, phần sai số clock bảo thủ cho hiệu là ±6 ms, chưa tính capture timing.

### Bài 2 — Độ phân giải khác accuracy

PCAP có 9 chữ số sau dấu thập phân, NTP uncertainty ±5 ms. Có thể báo latency one-way chính xác 1 ns không?

**Gợi ý:** không. File resolution không cải thiện clock accuracy.

### Bài 3 — Port đã SNAT

C1 thấy source 10.20.1.10:51432, C2 thấy 198.51.100.10:42001. Cần gì để xác nhận cùng flow?

**Gợi ý:** NAT mapping đúng thời điểm, 5-tuple trước/sau và TCP SYN/SEQ/options. Filter server theo post-NAT tuple.

### Bài 4 — Reverse proxy

Client và backend có sequence numbers hoàn toàn khác qua một TLS reverse proxy. Có phải TCP packet đã bị hỏng?

**Gợi ý:** không; có thể là hai TCP connections. Dùng proxy request ID/upstream logs và capture từng session.

### Bài 5 — Data mất hay ACK mất?

C1 retransmit data; C2 đã nhận data lần đầu và phát ACK nhưng C1 không nhận ACK. Chiều nào đáng điều tra?

**Gợi ý:** ACK return path hoặc capture miss phía client, không vội kết luận data mất chiều đi.

### Bài 6 — Mốc thời gian bắt không trùng

C1 bắt 10:00–10:01, C2 bắt 10:00:20–10:01:20, request lỗi lúc 10:00:45. Có cần bắt lại chỉ vì start khác không?

**Gợi ý:** không nếu hai file chứa flow trong cửa sổ giao và clock/metadata đủ tin cậy.

### Bài 7 — tcp.stream

Hai Wireshark đều có tcp.stream=3. Chúng có chắc là một connection không?

**Gợi ý:** không. ID thuộc từng file; ghép tuple, TCP sequence và NAT/proxy context.

### Bài 8 — Capture drops

C2 thiếu 20% frame so C1 nhưng kernel capture drops cao, server ACK đủ byte ranges. Có thể báo 20% network loss?

**Gợi ý:** không. Capture thiếu là ứng viên mạnh; đánh giá filter/sensor và counters.

### Bài 9 — RST có source IP server

Client nhận RST với source B, server không ghi RST, firewall log reject tcp-reset. Nên tin ai tạo RST?

**Gợi ý:** bằng chứng ủng hộ firewall/middlebox; source IP của packet không đủ.

### Bài 10 — PMTU ICMP

Chỉ capture TCP host B nhưng nghi PMTU black hole. Thiếu traffic nào?

**Gợi ý:** ICMPv4 Fragmentation Needed và ICMPv6 Packet Too Big từ router có source IP khác B.

### Bài 11 — TSval có phải UTC?

TCP TSval=123456, frame.time_epoch=1796700000. Có thể dùng TSval để biết UTC của packet không?

**Gợi ý:** không. TSval là tick của TCP stack, không phải Unix epoch.

### Bài 12 — Host PCAP ghi packet lớn

PCAP tại máy gửi có TCP segment dài 32 KB dù đường Ethernet MTU 1500. Có thể kết luận gửi nguyên frame 32 KB?

**Gợi ý:** chưa. TSO/GSO/GRO có thể làm packetization khác giữa điểm capture và dây.

### Bài 13 — QUIC qua UDP

Ứng dụng HTTP/3 dùng QUIC/UDP, nhưng chỉ thu TCP port 443 và file trống. Có bằng chứng app không gửi request?

**Gợi ý:** không. Cần filter UDP phù hợp, endpoint logs và nếu thấy được thì connection IDs.

### Bài 14 — Clock step

Trong lúc capture, NTP step clock làm timestamp nhảy. Có nên dùng một offset cố định cho cả 60 giây?

**Gợi ý:** không. Chia khoảng hoặc dùng mô hình offset theo thời gian, ghi uncertainty; nếu không đủ điều kiện thì dùng RTT/SEQ/ACK.

### Bài 15 — Khi nào đủ kết luận firewall DROP?

C1/C2 có SYN; C3/C4 không, firewall F log đúng rule DROP, NAT mapping và counters khớp, capture quality đã kiểm tra. Kết luận ở mức nào?

**Gợi ý:** có bằng chứng cơ chế trực tiếp tại F; root cause vì sao rule áp dụng còn cần chính sách mong muốn và change history.

## Ghi nhớ

**Thu gói đồng thời ở hai đầu chỉ cho phép đối chiếu thời gian đáng tin khi biết đúng cùng flow/packet, clock offset và độ bất định ở mỗi đầu.** Luôn ghi UTC, NTP/PTP status, timezone, timestamp source, interface, filter, snaplen, capture drops và NAT/proxy mapping. Với TCP, so **SYN, raw SEQ/ACK, flags, byte ranges và retransmissions**; không nhầm capture loss với network loss, ACK loss với data loss hay PCAP timestamp resolution với clock accuracy. Nếu proxy terminate TCP, nối hai sessions bằng request ID/log thay vì ép sequence trùng nhau. Giữ file gốc an toàn, thêm điểm đo và counters đúng nơi cần thiết, rồi mới kết luận nguyên nhân và sửa đổi theo phê duyệt có rollback.
