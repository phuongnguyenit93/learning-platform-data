# Chẩn đoán một phiên truyền lỗi từ PCAP và log

Khi một phiên TCP/UDP bị chậm, mất dữ liệu hoặc ngắt bất ngờ, cần ghép ba nguồn bằng chứng: **packet capture (PCAP)** cho biết packet xuất hiện ở điểm quan sát nào, **log ứng dụng** cho biết request/session đang làm gì, và **counter hệ điều hành** cho biết host có drop hoặc thiếu tài nguyên hay không. Một PCAP riêng lẻ thường không đủ để kết luận nguyên nhân, vì packet có thể bị mất trước điểm capture, sau điểm capture hoặc ngay trong hàng đợi socket của host.

Bài thực hành này dùng một quy trình có thể lặp lại để xác định đúng flow, dựng timeline, đọc handshake/ACK/retransmission hoặc UDP sequence, đối chiếu với log và viết kết luận có bằng chứng. Các địa chỉ, port, timestamp và log minh họa đều là dữ liệu giả lập dành cho bài học.

Sau bài học, bạn có thể:

- Bảo toàn PCAP/log và ghi rõ điểm capture, thời gian, timezone cùng sai lệch clock.
- Xác định flow bằng protocol, source/destination IP và port; theo dấu thay đổi tuple qua NAT/proxy.
- Dùng Wireshark, `tshark` và `tcpdump` để lọc, dựng timeline và trích xuất trường cần thiết.
- Đọc TCP handshake, sequence/ACK, retransmission, duplicate ACK, zero window, FIN và RST.
- Phân tích UDP bằng sequence number ở tầng ứng dụng, packet timing, ICMP và counter drop.
- Ghép packet với connection ID, request ID và timestamp trong log.
- Phân biệt lỗi mạng, lỗi host/socket queue, lỗi ứng dụng và giới hạn của dữ liệu capture.
- Viết báo cáo sự cố có giả thuyết, bằng chứng, mức độ chắc chắn và bước xác minh tiếp theo.

## 1. Mục tiêu và nguyên tắc điều tra

### 1.1. PCAP trả lời được điều gì?

PCAP ghi lại packet mà capture mechanism quan sát được tại một interface hoặc điểm mạng. Nó có thể cho biết:

- Packet nào xuất hiện, theo thứ tự quan sát nào và vào thời điểm nào.
- Địa chỉ, port, protocol, kích thước và một phần hoặc toàn bộ payload nếu không mã hóa.
- TCP handshake, ACK, retransmission, FIN/RST và advertised window.
- UDP datagram size, tần suất, khoảng cách thời gian và ICMP liên quan.
- Packet có xuất hiện ở điểm A nhưng không thấy ở điểm B hay không, nếu capture đủ đồng bộ và đầy đủ.

PCAP không tự cho biết ứng dụng đã xử lý request hay chưa. TCP ACK xác nhận byte đã được TCP stack phía nhận tiếp nhận theo cơ chế TCP; nó không xác nhận business logic đã chạy hoặc response đã được commit. Với UDP, việc thấy datagram trên NIC cũng không chứng minh ứng dụng đã đọc nó.

### 1.2. Log trả lời điều gì?

Log ứng dụng có thể cho biết:

- Request/session bắt đầu và kết thúc lúc nào.
- Connection ID, request ID, stream ID hoặc correlation ID.
- Lỗi `connect`, timeout, parse, authentication, cancellation hoặc business logic.
- Thời gian chờ queue, thời gian xử lý và thời điểm gửi response.
- Peer address mà ứng dụng nhìn thấy sau NAT/proxy.

Log chỉ hữu ích khi có timestamp đáng tin cậy và khóa tương quan đủ rõ. Một dòng “request timeout” không chỉ ra packet bị mất ở đâu; cần liên hệ với flow và timeline PCAP.

### 1.3. Counter host giúp xác định drop trong máy

Counter NIC, kernel và socket có thể chỉ ra packet bị drop trước khi đến ứng dụng hoặc lỗi tài nguyên:

- Interface/NIC RX/TX errors và drops.
- UDP receive buffer errors.
- TCP retransmission, listen drops/overflows.
- Socket memory/queue và trạng thái TCP.
- CPU/softirq, queue backlog và file descriptor.
- Capture tool/kernel drop count của chính phiên thu PCAP.

Counter thường là số tích lũy. Ghi giá trị đầu/cuối rồi tính delta trong đúng cửa sổ sự cố. Không suy luận từ một giá trị tích lũy lớn mà không biết nó tăng trong thời gian nào.

### 1.4. Không kết luận vượt quá điểm quan sát

Nếu PCAP tại client có packet gửi đi nhưng PCAP tại server không thấy packet, có thể packet đã bị mất trên đường giữa hai điểm; cũng có thể capture server sai interface, sai filter hoặc tự drop. Nếu PCAP tại server thấy packet nhưng ứng dụng không log nhận, cần điều tra các bước sau capture: NIC/driver, network stack, firewall, socket queue, truncation và reader của ứng dụng.

Một kết luận tốt mô tả rõ “không thấy packet tại điểm capture X trong khoảng Y” thay vì khẳng định “packet chắc chắn bị router Z drop” khi chưa có capture/counter chứng minh.

## 2. Chuẩn bị và bảo toàn bằng chứng

### 2.1. Xác định phạm vi sự cố

Trước khi mở Wireshark, ghi lại:

- Dịch vụ và endpoint bị ảnh hưởng.
- Giao thức TCP hay UDP; port ứng dụng dự kiến.
- Thời gian bắt đầu/kết thúc và timezone.
- Client, server, proxy, NAT, load balancer hoặc gateway nằm trên đường đi.
- Triệu chứng cụ thể: connect timeout, request timeout, response chậm, mất datagram, disconnect hoặc reset.
- Một request/session thành công để làm baseline so sánh nếu có.

Thu hẹp một phiên cụ thể bằng timestamp, connection ID hoặc request ID trước khi phân tích toàn bộ file capture.

### 2.2. Bảo toàn file gốc

Giữ file PCAP và log gốc ở dạng chỉ đọc, tạo bản làm việc riêng và ghi hash để phát hiện thay đổi:

```bash
sha256sum incident.pcap
sha256sum application.log
```

Trên Windows PowerShell:

```powershell
Get-FileHash .\incident.pcap -Algorithm SHA256
Get-FileHash .\application.log -Algorithm SHA256
```

Ghi hash, tên file, kích thước, thời gian thu, máy thu và interface vào hồ sơ sự cố. Nếu PCAP chứa payload nhạy cảm, chỉ chia sẻ theo chính sách bảo mật và giới hạn quyền truy cập.

### 2.3. Ghi điểm capture và giới hạn capture

Mỗi file cần có metadata:

| Trường | Ví dụ |
|---|---|
| Capture point | Client host `eth0` |
| Direction | Ingress và egress |
| Interface | `eth0` |
| Capture filter | `host 198.51.100.40 and tcp port 443` |
| Snap length | Full packet hoặc giới hạn đã chọn |
| Start/end | UTC timestamp |
| Capture drops | Giá trị công cụ báo khi kết thúc |
| Offload | TSO/GSO/GRO/checksum offload nếu biết |

Nếu có thể, thu ở cả hai đầu client/server và tại proxy/gateway liên quan. Một capture trên một host không đủ để định vị chính xác mọi điểm mất packet.

### 2.4. Đồng bộ thời gian

Đối chiếu log và PCAP cần biết clock của các máy lệch nhau bao nhiêu. Ghi timezone, NTP/PTP status và clock offset ước lượng. Nếu không thể đồng bộ, ưu tiên correlation ID, TCP sequence/ACK và thứ tự sự kiện trong cùng một máy; không trừ trực tiếp timestamp hai host rồi gọi đó là one-way latency.

PCAP timestamp thường được lưu theo epoch và hiển thị theo timezone của công cụ. Chọn một timezone thống nhất, thường là UTC, trước khi ghép timeline.

## 3. Thu PCAP có kiểm soát

### 3.1. Capture bằng tcpdump

Thu một flow TCP đến server minh họa:

```bash
sudo tcpdump -ni eth0 -s 0 -w tcp-session.pcap \
  'host 198.51.100.40 and tcp port 443'
```

Thu UDP đến port ứng dụng:

```bash
sudo tcpdump -ni eth0 -s 0 -w udp-session.pcap \
  'host 198.51.100.40 and udp port 5004'
```

`-n` tránh reverse DNS, `-i` chọn interface, `-s 0` yêu cầu snap length đầy đủ theo khả năng công cụ và `-w` ghi PCAP. Thay interface, địa chỉ và port bằng thông tin của môi trường được phép kiểm tra.

### 3.2. Capture ring buffer khi file lớn

Với phiên dài, dùng file ring để giới hạn dung lượng và giữ các đoạn gần sự cố:

```bash
sudo tcpdump -ni eth0 -s 0 -G 300 -W 12 \
  -w 'capture-%Y%m%d-%H%M%S.pcap' \
  'host 198.51.100.40 and tcp port 443'
```

Ví dụ này tạo file theo chu kỳ 5 phút và giữ tối đa 12 file theo cơ chế tcpdump. Kiểm tra `tcpdump --help`/man page của phiên bản đang dùng trước khi áp dụng, vì hành vi đặt tên và ghi đè phụ thuộc tùy chọn. Ring buffer có thể ghi đè file cũ; cần đảm bảo dung lượng và thời gian giữ phù hợp.

### 3.3. Capture trên Windows

Có thể dùng Wireshark/Npcap hoặc Packet Monitor (`pktmon`) tùy quyền và phiên bản Windows. Ghi lại interface/component được capture và kiểm tra capture drop. Khi cần so sánh hai host, đồng bộ clock và xác định chính xác điểm capture trên mỗi máy.

### 3.4. Capture drop và truncation

Khi kết thúc tcpdump, xem thống kê packet captured, received by filter và dropped by kernel. Nếu capture process không theo kịp PPS, file có thể thiếu packet dù mạng không drop. Snap length quá ngắn có thể cắt payload, khiến dissector không nhận diện được message đầy đủ.

Checksum “incorrect” trong capture host cũng có thể do checksum offload: packet được capture trước khi NIC tính checksum cuối cùng. Kiểm tra offload và điểm capture trước khi kết luận packet bị lỗi checksum trên dây.

## 4. Bước 1: xác định đúng flow

### 4.1. Dùng 5-tuple

Một flow thường được nhận diện bằng:

```text
protocol, source IP, source port, destination IP, destination port
```

Ví dụ TCP:

```text
TCP 10.20.1.25:51432 -> 198.51.100.40:443
```

Ví dụ UDP:

```text
UDP 10.20.1.25:53000 -> 198.51.100.60:5004
```

Port nguồn ephemeral có thể thay đổi giữa các lần kết nối. Không tìm chỉ theo destination port nếu PCAP chứa nhiều client/session.

### 4.2. NAT và proxy làm tuple thay đổi

Nếu client đi qua NAT, server có thể thấy public source IP/port khác tuple tại client. Proxy TCP có thể kết thúc một connection rồi mở connection thứ hai đến backend; hai đoạn có sequence number và port độc lập.

Ví dụ:

```text
Client -> NAT:       10.20.1.25:51432 -> 198.51.100.40:443
NAT -> Server:       203.0.113.15:62010 -> 198.51.100.40:443
```

Không mong đợi sequence number hoặc timestamp packet giống hệt qua một proxy kết thúc TCP. Hãy dùng proxy request ID, trace ID hoặc log upstream/downstream để nối hai connection.

### 4.3. Wireshark filter cơ bản

```text
ip.addr == 198.51.100.40 && tcp.port == 443
tcp.stream eq 7
ip.addr == 198.51.100.60 && udp.port == 5004
```

`tcp.stream eq 7` chọn một TCP stream theo số Wireshark gán trong file hiện tại; số này không phải connection ID toàn cục và có thể khác trong file khác. Với IPv6, dùng `ipv6.addr` hoặc lọc theo `tcp.port`/`udp.port`.

### 4.4. Tìm flow bằng tshark

Liệt kê một số trường cơ bản:

```bash
tshark -r tcp-session.pcap \
  -T fields \
  -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags -e tcp.len
```

Đối với PCAP IPv6, bổ sung `ipv6.src` và `ipv6.dst`. Nếu trường không tồn tại trong packet, output có thể để trống; điều đó không có nghĩa packet không có địa chỉ IP ở một họ khác.

## 5. Bước 2: dựng timeline và ghép log

### 5.1. Timeline tối thiểu

Tạo bảng theo thứ tự thời gian:

| Thời điểm | Nguồn | Sự kiện | Ý nghĩa |
|---|---|---|---|
| 10:15:00.100 UTC | Client PCAP | SYN | Client bắt đầu mở TCP connection. |
| 10:15:00.120 UTC | Server PCAP | SYN-ACK | Server nhận SYN và phản hồi. |
| 10:15:00.121 UTC | Client PCAP | ACK | TCP handshake hoàn tất ở client. |
| 10:15:00.130 UTC | Client log | request_id=`r-42` sent | Ứng dụng ghi nhận gửi request. |
| 10:15:00.145 UTC | Server log | request_id=`r-42` accepted | Ứng dụng server nhận request. |
| 10:15:05.130 UTC | Client log | request timeout | Caller hết deadline chờ response. |

Đây là dữ liệu minh họa. Khi phân tích thật, dùng timestamp gốc và ghi rõ sai số clock.

### 5.2. Khóa tương quan ưu tiên

Ghép theo thứ tự ưu tiên:

1. Request ID/trace ID/session ID được log ở cả hai phía.
2. Connection ID cộng với 5-tuple và khoảng thời gian.
3. UDP stream ID/sequence number ở payload.
4. Timestamp gần nhau, nhưng chỉ khi đã đánh giá clock offset.

Không ghép hai dòng log chỉ vì chúng xảy ra trong cùng một giây. Nhiều request có thể chạy đồng thời trên cùng connection.

### 5.3. Chuẩn hóa timestamp

Nếu log có timestamp local timezone, chuyển về UTC trước khi ghép với PCAP. Ghi độ chính xác timestamp (millisecond, microsecond hay nanosecond). Một log chỉ có độ chính xác một giây không thể dùng để khẳng định thứ tự hai packet cách nhau vài millisecond.

### 5.4. Phân biệt thời gian mạng và thời gian ứng dụng

Tách các mốc:

- `connect_start` và `connect_complete`.
- `request_enqueue`, `request_write_start`, `request_write_complete`.
- `server_socket_read`, `request_parse_complete`, `handler_start`.
- `handler_complete`, `response_enqueue`, `response_write_complete`.
- `client_response_read` và `request_done`.

Nếu PCAP cho thấy byte đã đến host server sớm nhưng `handler_start` xuất hiện muộn, thời gian chờ có thể nằm trong socket reader, parser, queue hoặc scheduler. Nếu server gửi response sớm nhưng client PCAP không thấy, điều tra đường về hoặc điểm capture.

## 6. Bước 3: đọc TCP handshake và kết thúc kết nối

### 6.1. Three-way handshake

Trong Wireshark, lọc:

```text
tcp.flags.syn == 1
```

Một handshake thông thường có SYN, SYN-ACK rồi ACK. Kiểm tra:

- SYN có rời client không?
- SYN có đến server capture không?
- Server có gửi SYN-ACK không?
- SYN-ACK có quay lại client không?
- Client có gửi ACK cuối không?
- Có retransmission hoặc RST trong quá trình thiết lập không?

Nếu chỉ có capture một đầu, diễn giải phải giới hạn ở đầu đó. Ví dụ, client gửi SYN nhiều lần nhưng không thấy SYN-ACK tại client không chứng minh server không nhận SYN; packet có thể bị chặn hoặc mất ở chiều về.

### 6.2. SYN lặp lại không có SYN-ACK

Các khả năng cần kiểm tra:

- Server không lắng nghe port hoặc địa chỉ đích không đúng.
- Firewall/security group/NAT không cho SYN đến hoặc SYN-ACK quay về.
- Route bất đối xứng hoặc return path lỗi.
- Server/NIC/CPU quá tải, SYN queue chịu áp lực.
- Capture ở một đầu thiếu packet hoặc sai interface/filter.

Đối chiếu server listener (`ss -lnt`), SYN_RECV, firewall counters, NIC drops và capture cả hai đầu. Không kết luận “port đóng” chỉ từ SYN timeout; port đóng có thể tạo RST tùy firewall/stack.

### 6.3. FIN và RST

Filter:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
```

FIN là đóng graceful một chiều; RST reset connection. RST có thể xuất hiện do ứng dụng abort, socket không còn hợp lệ, firewall/proxy hoặc stack từ chối segment. Cần xác định packet RST phát ra ở điểm nào và ngay trước đó có sự kiện nào trong log.

FIN từ peer nhưng ứng dụng local vẫn giữ socket có thể dẫn đến `CLOSE_WAIT`. TIME_WAIT sau active close thường là trạng thái bình thường; không coi mọi TIME_WAIT là leak.

## 7. Bước 4: phân tích sequence, ACK và retransmission

### 7.1. Sequence và ACK number

TCP sequence number đánh số byte trong stream. ACK number thường chỉ byte tiếp theo mà bên nhận mong đợi. Nếu receiver ACK `Ack=5001`, điều đó thường nghĩa là đã nhận liên tục đến byte 5000 theo stream đó.

ACK là xác nhận ở tầng TCP. Nó không xác nhận ứng dụng đã parse message, ghi database hay hoàn tất request. Ghép ACK với log ứng dụng để biết byte đã tới transport stack nhưng xử lý nghiệp vụ còn ở bước nào.

### 7.2. Retransmission

Filter Wireshark:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
```

Retransmission cho biết sender gửi lại dữ liệu mà TCP cho rằng chưa được xác nhận đúng hạn hoặc đã phát hiện loss theo thuật toán. Nó có thể liên quan packet loss, congestion, ACK loss, reordering hoặc capture không đầy đủ.

Một nhãn retransmission do Wireshark suy luận không tự chứng minh packet bị drop tại router. Xem sequence range, ACK sau đó, duplicate ACK, SACK và capture tại đầu kia.

### 7.3. Duplicate ACK và SACK

Duplicate ACK có thể xuất hiện khi receiver nhận segment sau một khoảng byte còn thiếu. SACK (Selective Acknowledgment) có thể cho sender biết các block byte đã nhận ngoài vùng liên tục. Đây là bằng chứng hữu ích về gap/reordering nhưng vẫn cần capture hai đầu để định vị.

Nếu receiver thấy segment sau nhưng không thấy segment trước trong cùng stream, có thể có gap tại đường truyền hoặc capture. Nếu server PCAP có đủ segment nhưng client PCAP thiếu, điều tra chiều về/capture client; nếu server PCAP cũng thiếu, điều tra trước server capture.

### 7.4. Zero window và window update

Filter:

```text
tcp.window_size == 0
```

Zero Window cho biết receiver quảng bá không còn receive window khả dụng tại thời điểm đó. Sender có thể tạm ngừng gửi payload và thăm dò window theo cơ chế TCP. Nguyên nhân có thể là ứng dụng đọc chậm, socket receive buffer đầy hoặc host receiver thiếu năng lực xử lý.

Tìm Window Update sau đó để xem receiver có mở lại cửa sổ không. Đối chiếu với log reader, queue depth, CPU và socket memory. Không nhầm zero window với congestion window: receive window là flow control phía nhận; cwnd là giới hạn congestion control phía gửi.

### 7.5. RTT và thời gian chờ

Wireshark có thể ước lượng TCP RTT từ các cặp segment/ACK. RTT cao có thể làm tăng thời gian request/response và ảnh hưởng throughput. Tuy nhiên, RTT đo từ capture một đầu bao gồm cả thời gian queue/stack theo điểm quan sát; nó không nhất thiết bằng propagation delay thuần của đường truyền.

So sánh RTT theo thời gian với latency log ứng dụng. Nếu RTT ổn định nhưng request latency tăng, điều tra server queue/handler. Nếu RTT tăng đồng thời retransmission và queueing, điều tra congestion, loss hoặc đường truyền.

## 8. Bước 5: phân tích UDP khi không có ACK transport

### 8.1. Dùng sequence number ở tầng ứng dụng

UDP header không có sequence number, ACK hoặc retransmission. Nếu ứng dụng cần biết datagram nào bị thiếu, payload cần có stream/session ID và sequence number. Với RTP, có sequence number và timestamp theo RTP; với protocol riêng, cần quy định format rõ ràng.

Không thể nhìn hai datagram UDP liên tiếp trong PCAP rồi khẳng định có mất gói chỉ vì payload khác nhau. Phải biết packet rate dự kiến, sequence space hoặc lịch gửi.

### 8.2. Đọc gap và reordering

Ví dụ sender gửi sequence `700, 701, 702, 703, 704`; receiver log thấy `700, 701, 704, 702, 703`.

- Nếu tất cả sequence xuất hiện trong reorder window, không có loss cuối cùng; có reordering.
- Nếu `702` và `703` không đến trước deadline, ứng dụng có thể đánh dấu late/missing dù packet đến sau đó.
- Nếu sequence thiếu sau timeout đo, tính loss theo chính sách cửa sổ đã định.

Ghi riêng duplicate, reorder, late arrival và loss cuối cùng. Một tỷ lệ loss duy nhất có thể che giấu burst loss hoặc packet đến quá deadline.

### 8.3. So sánh capture và application counter

Nếu PCAP tại receiver thấy datagram nhưng ứng dụng không ghi sequence đó, packet có thể bị drop sau điểm capture hoặc bị ứng dụng loại bỏ:

- NIC/driver hoặc network stack drop sau capture hook.
- Firewall/filter socket.
- UDP receive queue/socket buffer overflow.
- Buffer ứng dụng quá nhỏ làm truncation.
- Reader/worker chậm hoặc parser từ chối message.
- Capture timestamp/file bị mất hoặc filter không đồng nhất.

Kiểm tra `UdpRcvbufErrors`, NIC RX drop, capture drop, kích thước buffer nhận và log parse error. Không quy mọi sequence gap cho mạng.

### 8.4. ICMP và lỗi đường đi

Lọc:

```text
icmp
icmpv6
```

ICMP Destination Unreachable, Port Unreachable hoặc Fragmentation Needed (IPv4) có thể giải thích một số lỗi UDP. ICMPv6 Packet Too Big có thể báo giới hạn Path MTU. Firewall có thể lọc ICMP, vì vậy không thấy ICMP không chứng minh không có vấn đề MTU.

UDP datagram quá lớn có thể bị IP fragmentation; nếu một fragment bị mất, toàn datagram có thể không được giao. Ưu tiên payload phù hợp PMTU và kiểm tra fragmentation/ICMP trong PCAP.

## 9. Dùng Wireshark để dựng phiên

### 9.1. Mở file và kiểm tra metadata

Mở bản làm việc PCAP trong Wireshark. Trước khi lọc, kiểm tra:

- Interface/điểm capture và khoảng thời gian file bao phủ.
- Capture comments hoặc metadata do người thu cung cấp.
- Packet count, packet length và capture drop nếu có.
- Có nhiều interface/encapsulation/VLAN/tunnel hay không.
- Protocol hierarchy có đúng loại traffic cần tìm không.

Nếu PCAP bắt đầu giữa phiên, có thể không thấy SYN hoặc các packet trước đó. Không diễn giải thiếu handshake như lỗi nếu file không bao phủ thời điểm thiết lập.

### 9.2. Follow TCP Stream

Chọn một packet thuộc flow rồi dùng **Follow → TCP Stream** để xem byte stream tái lắp ráp. Tính năng này hữu ích với protocol plaintext. Nếu payload mã hóa TLS, bạn chỉ thấy TLS records/metadata trừ khi có key log hợp lệ và được phép giải mã.

Follow Stream giúp xem dữ liệu theo luồng, nhưng không thay thế phân tích timing. Quay lại packet list để xem sequence, ACK, retransmission và khoảng trễ.

### 9.3. Expert Information

Wireshark Expert Information có thể nhóm cảnh báo như retransmission, duplicate ACK, malformed packet, reset hoặc protocol warning. Đây là gợi ý tự động, không phải kết luận nguyên nhân. Mở packet gốc và xác minh trường header, sequence range và capture context.

### 9.4. I/O Graphs

I/O Graphs giúp vẽ packet/byte theo interval. Dùng display filter cho một flow rồi so sánh:

- Packets per second.
- Bytes/bits per second.
- Burst và khoảng im lặng.
- Thời điểm retransmission hoặc UDP sequence gap.

Đặt interval đủ nhỏ để thấy sự kiện nhưng không quá nhỏ so với độ chính xác timestamp. Graph theo toàn file có thể gộp nhiều flow không liên quan.

## 10. Trích xuất bằng tshark

### 10.1. Liệt kê TCP packet theo thời gian

```bash
tshark -r tcp-session.pcap \
  -Y 'tcp' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len -e tcp.flags
```

Các trường này giúp dựng timeline packet/sequence. Với IPv6, dùng `ipv6.src` và `ipv6.dst`. `tcp.seq`/`tcp.ack` có thể được Wireshark hiển thị dạng relative sequence number; ghi rõ chế độ relative/absolute khi so sánh giữa công cụ.

### 10.2. Chỉ xem retransmission và duplicate ACK

```bash
tshark -r tcp-session.pcap \
  -Y 'tcp.analysis.retransmission || tcp.analysis.duplicate_ack' \
  -T fields \
  -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.seq -e tcp.ack -e tcp.analysis.flags
```

Nếu output rỗng, điều đó chỉ có nghĩa Wireshark không gắn các analysis flag đó trong capture đã đọc; không chứng minh đường truyền không có loss. Capture có thể thiếu phần đầu, packet có thể bị drop tại điểm capture hoặc heuristic không nhận diện được.

### 10.3. Trích xuất UDP timing và length

```bash
tshark -r udp-session.pcap \
  -Y 'udp' \
  -T fields \
  -e frame.time_epoch -e ip.src -e udp.srcport \
  -e ip.dst -e udp.dstport -e udp.length -e frame.len
```

`udp.length` gồm 8 byte UDP header và payload. `frame.len` là chiều dài frame được capture theo cách link-layer của file; không phải mọi capture đều có cùng encapsulation.

### 10.4. Xuất CSV cho phân tích

Có thể xuất fields bằng `-E header=y -E separator=,` hoặc delimiter phù hợp. Nếu payload chứa dấu phân cách, chọn output quoting/encoding đúng và kiểm tra CSV trước khi phân tích. Không sửa PCAP gốc; xuất dữ liệu dẫn xuất sang file làm việc có metadata.

## 11. Lab A: TCP handshake hoàn tất nhưng request timeout

### 11.1. Triệu chứng

Client báo request timeout đến API server. Kết nối TCP được tạo thành công; không có thông báo connect failure. Mục tiêu là xác định thời gian chậm nằm ở transport, socket reader, server queue hay handler.

### 11.2. Flow và log giả lập

Flow tại client:

```text
TCP 10.20.1.25:51432 -> 198.51.100.40:443
```

Log client:

```text
2026-05-14T10:15:00.100Z INFO conn_id=c-81 connect_start peer=198.51.100.40:443
2026-05-14T10:15:00.122Z INFO conn_id=c-81 connect_complete duration_ms=22
2026-05-14T10:15:00.130Z INFO conn_id=c-81 request_id=r-42 write_complete bytes=640
2026-05-14T10:15:05.130Z WARN conn_id=c-81 request_id=r-42 timeout_ms=5000
```

Log server:

```text
2026-05-14T10:15:00.146Z INFO conn_id=s-991 peer=203.0.113.15:62010 request_id=r-42 read_complete bytes=640
2026-05-14T10:15:00.147Z INFO conn_id=s-991 request_id=r-42 queued worker_queue_depth=184
2026-05-14T10:15:05.400Z INFO conn_id=s-991 request_id=r-42 handler_start
2026-05-14T10:15:05.430Z INFO conn_id=s-991 request_id=r-42 handler_complete
2026-05-14T10:15:05.431Z INFO conn_id=s-991 request_id=r-42 response_write_complete bytes=128
```

Các dòng trên là dữ liệu minh họa. `r-42` là correlation ID dùng để nối log qua proxy; `conn_id` khác nhau vì proxy/NAT có thể tạo một connection khác ở phía server.

### 11.3. Packet timeline giả lập

| Thời điểm UTC | Packet/sự kiện | Diễn giải |
|---|---|---|
| 10:15:00.100 | Client → Server: SYN | Bắt đầu connection. |
| 10:15:00.111 | Server → Client: SYN-ACK | Server phản hồi handshake. |
| 10:15:00.122 | Client → Server: ACK | Handshake hoàn tất. |
| 10:15:00.130 | Client → Server: TCP payload 640 B | Request bytes được gửi. |
| 10:15:00.143 | Server → Client: ACK | TCP stack server xác nhận byte đã nhận. |
| 10:15:00.146 | Server application log: read complete | Reader ứng dụng nhận đủ request. |
| 10:15:05.130 | Client application log: timeout | Caller hết deadline 5 giây. |
| 10:15:05.431 | Server → Client: TCP payload 128 B | Response được gửi sau deadline client. |

### 11.4. Cách phân tích

1. Lọc đúng TCP stream bằng 5-tuple và xác minh handshake hoàn tất.
2. Kiểm tra request payload có được TCP ACK hay không. Trong ví dụ, server ACK byte trước khi ứng dụng log read complete.
3. Tìm retransmission, duplicate ACK, zero window hoặc RTT spike trong khoảng request/response.
4. Ghép `request_id=r-42` giữa log client và server.
5. So sánh thời điểm server `read_complete`, `queued` và `handler_start`.
6. Tính thời gian chờ queue: khoảng từ `queued` đến `handler_start` gần 5,25 giây trong ví dụ.
7. Xác minh response packet rời server sau khi client đã timeout.

### 11.5. Kết luận có thể rút ra

Trong dữ liệu minh họa, handshake hoàn tất nhanh, request bytes được ACK và server application log xác nhận đọc đủ. Không có bằng chứng trực tiếp rằng request bị mất trên đường truyền. Khoảng trễ chính nằm giữa enqueue và handler start; server gửi response sau deadline client.

Kết luận phù hợp là **server-side worker queue/processing delay** là nguyên nhân trực tiếp được bằng chứng hỗ trợ. Bước tiếp theo là điều tra worker capacity, queue policy, CPU và downstream dependency. Không kết luận “mạng hoàn toàn không có vấn đề” chỉ từ một flow; chỉ nói PCAP này không cho thấy retransmission/transport gap giải thích timeout.

## 12. Lab B: TCP retransmission hoặc zero window

### 12.1. Triệu chứng

Client truyền file chậm, throughput giảm và latency tăng. PCAP có nhiều packet được Wireshark đánh dấu retransmission.

### 12.2. Các bước kiểm tra

1. Chọn TCP stream và hiển thị `tcp.analysis.retransmission` cùng `tcp.analysis.duplicate_ack`.
2. Xem sequence range bị gửi lại và ACK/SACK của receiver.
3. Nếu có capture cả hai đầu, xác định segment gốc có xuất hiện tại sender và receiver hay không.
4. Kiểm tra duplicate ACK, SACK block và thời điểm retransmission.
5. Kiểm tra RTT, advertised receive window và zero-window event.
6. Đối chiếu NIC/interface drops, congestion metrics, CPU/softirq và route.

### 12.3. Các mẫu diễn giải

| Bằng chứng | Giả thuyết | Xác minh tiếp |
|---|---|---|
| Sender capture có segment; receiver capture không thấy; sender retransmit | Segment có thể bị mất giữa hai điểm capture | Capture ở hop trung gian, kiểm tra interface/switch/router counters. |
| Receiver thấy segment sau nhưng thiếu một sequence range; gửi duplicate ACK/SACK | Gap hoặc reordering trên đường đến receiver | So sánh capture hai đầu và thời điểm segment bị thiếu đến muộn. |
| Receiver quảng bá zero window; sender ngừng gửi payload | Receive buffer phía nhận không còn chỗ | Kiểm tra ứng dụng đọc chậm, socket receive queue và window update. |
| RTT tăng cùng queue depth và retransmission | Congestion/queueing có thể đang xảy ra | Kiểm tra qdisc, interface utilization, path và traffic cạnh tranh. |
| Chỉ capture một đầu cho thấy retransmission | Có dấu hiệu TCP đang gửi lại dữ liệu | Chưa đủ để định vị điểm drop; cần capture đầu kia/counter. |

### 12.4. Tránh kết luận sai

Retransmission có thể do loss, ACK loss hoặc reordering. Wireshark analysis flags là heuristic dựa trên packet capture. Nếu capture bắt đầu giữa phiên, mất packet trong capture buffer hoặc có packet offload/coalescing, analysis có thể không đầy đủ.

Zero window chỉ nói receiver không quảng bá thêm receive space tại thời điểm đó. Điều tra ứng dụng đọc socket và queue; đừng nhầm nó với congestion window của sender.

## 13. Lab C: UDP sequence gap và jitter

### 13.1. Triệu chứng

Ứng dụng telemetry nhận UDP không đều. Dashboard báo loss 2% và jitter tăng, nhưng PCAP tại receiver có vẻ chứa nhiều datagram hơn số ứng dụng ghi nhận.

### 13.2. Log giả lập

```text
2026-05-14T11:00:00.000Z INFO stream=cam-7 seq=700 received
2026-05-14T11:00:00.020Z INFO stream=cam-7 seq=701 received
2026-05-14T11:00:00.040Z WARN stream=cam-7 seq=704 gap_before=702-703
2026-05-14T11:00:00.041Z INFO stream=cam-7 seq=702 received late=true
2026-05-14T11:00:00.043Z INFO stream=cam-7 seq=703 received late=true
2026-05-14T11:00:00.060Z INFO stream=cam-7 seq=705 received
```

Log minh họa cho thấy sequence 702 và 703 đến sau 704. Nếu ứng dụng đã đánh dấu missing trước khi hết reorder window, loss dashboard có thể cao hơn loss cuối cùng.

### 13.3. Quy trình phân tích

1. Lọc đúng UDP flow theo 5-tuple và stream ID trong payload.
2. Kiểm tra packet rate, datagram length và interarrival time trong PCAP.
3. So sánh sequence number trong PCAP với application receive log.
4. Xác định receiver có nhận 702/703 sau thời điểm deadline hay không.
5. Đọc `UdpRcvbufErrors`, NIC RX drops và socket receive queue trong cùng interval.
6. Kiểm tra capture drop để bảo đảm pcap không tự bỏ packet.
7. Tính loss theo reorder window và báo late arrival riêng.
8. So sánh jitter estimate của công cụ với cách tính ứng dụng.

### 13.4. Kết luận có thể rút ra

Nếu PCAP receiver có datagram 702/703 và ứng dụng log chúng là late, packet đã đến điểm capture nhưng đến sau thứ tự mong đợi. Nguyên nhân có thể là reordering hoặc queueing; không nên tính chúng là network loss vĩnh viễn nếu chính sách reorder window còn cho phép.

Nếu PCAP có datagram nhưng ứng dụng không log, kiểm tra socket queue, truncation, parser và worker. Nếu PCAP receiver không có datagram nhưng sender PCAP có, tiếp tục khoanh vùng đường truyền hoặc capture loss. Sequence gap đơn lẻ không đủ xác định vị trí drop.

## 14. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Bằng chứng cần tìm trong PCAP | Log/counter cần đối chiếu |
|---|---|---|
| TCP connect timeout | SYN lặp lại, thiếu SYN-ACK hoặc ACK cuối | Listener, firewall, SYN_RECV, route và NIC drops. |
| TCP request timeout sau connect | Request bytes, ACK, retransmission, zero window, response timing | Request ID, queue wait, handler start/end, downstream latency. |
| TCP throughput thấp | Retransmission, duplicate ACK, RTT, window, pacing | CPU, cwnd/rwnd, NIC queue, qdisc và socket metrics. |
| TCP reset bất ngờ | RST direction, packet ngay trước reset | Application close/error, proxy timeout, firewall log. |
| TCP đóng chậm | FIN/ACK sequence, FIN retransmission | Shutdown path, peer half-close, CLOSE_WAIT/FIN_WAIT_2. |
| UDP loss | Sequence gap nếu payload có sequence; capture ở hai đầu | UDP receive errors, NIC drops, application counter và capture drops. |
| UDP jitter cao | Interarrival variation, burst và queueing | Sender pacing, receiver scheduling, CPU/queue depth. |
| UDP packet lớn không đến | Fragmentation, ICMP Packet Too Big/Fragmentation Needed | PMTU, tunnel MTU, firewall ICMP policy và datagram size. |
| PCAP và log không khớp | Timestamp, tuple và capture point | Clock offset, NAT/proxy mapping, request/stream ID. |

## 15. Checklist điều tra từ đầu đến cuối

### 15.1. Bảo toàn và xác định phạm vi

- [ ] Giữ PCAP/log gốc và ghi SHA-256.
- [ ] Ghi capture point, interface, direction, filter và thời gian thu.
- [ ] Ghi timezone, clock offset và độ chính xác timestamp.
- [ ] Xác định protocol, 5-tuple, request/session ID và triệu chứng.
- [ ] Kiểm tra capture drops, snap length và offload.

### 15.2. Phân tích packet

- [ ] Lọc đúng flow; tách connection riêng nếu có proxy.
- [ ] Dựng timeline handshake, payload, ACK và close.
- [ ] Với TCP, kiểm tra retransmission, duplicate ACK, SACK, zero window, FIN/RST.
- [ ] Với UDP, kiểm tra sequence, reorder, duplicate, late arrival, packet size và ICMP.
- [ ] So sánh capture ở hai đầu nếu cần định vị đoạn mất.

### 15.3. Ghép log và counter

- [ ] Ghép bằng request ID/trace ID/connection ID trước timestamp gần đúng.
- [ ] Đối chiếu thời điểm socket read, enqueue, handler và response.
- [ ] Đọc NIC, interface, TCP/UDP MIB và socket queue counters.
- [ ] Tính delta trong đúng cửa sổ sự cố.
- [ ] Kiểm tra CPU, worker queue, memory và file descriptor.

### 15.4. Kết luận và xác minh

- [ ] Ghi điều đã quan sát trực tiếp.
- [ ] Phân biệt sự kiện được chứng minh với giả thuyết.
- [ ] Nêu các giới hạn của PCAP/log và điểm capture.
- [ ] Chọn một bước xác minh tiếp theo có khả năng phân biệt các giả thuyết.
- [ ] Sau thay đổi, lặp lại cùng workload và so sánh cùng metric.

## 16. Mẫu báo cáo sự cố

```text
Incident:
  Service / environment:
  Start and end time (UTC):
  User-visible symptom:

Flow:
  Protocol:
  Source tuple at client:
  Tuple observed at server (after NAT/proxy):
  Connection / request / stream ID:

Evidence:
  PCAP files and SHA-256:
  Capture points / interfaces / filters:
  Capture drops / snap length / offload notes:
  Relevant packet numbers and timestamps:
  Relevant application log lines:
  Relevant counter deltas:

Timeline:
  Event 1:
  Event 2:
  Event 3:

Finding:
  Directly observed:
  Most likely cause:
  Confidence and remaining uncertainty:

Next verification:
  Action:
  Expected evidence:
  Success/failure criterion:
```

Mẫu này tách bằng chứng khỏi suy luận. Nếu chưa đủ dữ liệu để xác định nguyên nhân gốc, ghi rõ “chưa xác định” và đề xuất capture/counter bổ sung thay vì đoán.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| TCP ACK nghĩa ứng dụng đã xử lý request | ACK xác nhận byte ở TCP stack; ứng dụng có thể chưa đọc hoặc chưa xử lý. |
| Wireshark báo retransmission nghĩa router chắc chắn drop packet | Có thể là loss, ACK loss, reordering hoặc capture thiếu; cần đối chiếu hai đầu. |
| Không thấy SYN trong PCAP nghĩa connection không có handshake | File có thể bắt đầu giữa phiên hoặc filter loại SYN. |
| Client gửi SYN nhưng không thấy SYN-ACK nghĩa server không nhận SYN | Chỉ chứng minh client capture không thấy response; cần server-side capture/counter. |
| UDP packet gap luôn là network loss | Cần sequence number, reorder window và kiểm tra capture/socket/application drop. |
| UDP không có ACK nên không thể đo loss | Có thể thêm sequence number ở ứng dụng hoặc dùng RTP/RTCP/iperf3. |
| PCAP receiver thấy packet nghĩa ứng dụng đã nhận | Packet có thể bị drop sau capture hook, ở socket queue hoặc parser. |
| Capture drop không ảnh hưởng kết luận | Capture process/kernel có thể tự mất packet; cần kiểm tra drop statistics. |
| Timestamp PCAP và log luôn so sánh trực tiếp được | Cần timezone, clock offset và độ chính xác timestamp. |
| Tuple giống nhau ở hai phía NAT/proxy | NAT đổi source tuple; proxy TCP có thể tạo hai connection độc lập. |
| Zero window và congestion window là một | Zero window là flow control phía nhận; cwnd là congestion control phía gửi. |
| RST luôn do ứng dụng chủ động đóng | Firewall, proxy hoặc TCP stack cũng có thể phát RST; xác định điểm phát và log liên quan. |

## 18. Tự kiểm tra

**Tình huống 1:** Client PCAP có SYN và retransmission nhưng không có SYN-ACK. Bạn có thể kết luận server down không?

**Gợi ý:** Chưa. Kiểm tra capture server, listener, firewall, route chiều về, NAT và capture drops. PCAP client chỉ cho biết SYN-ACK không xuất hiện tại điểm quan sát client.

**Tình huống 2:** TCP request payload được ACK ngay, nhưng response đến sau 5 giây. Server log cho thấy request nằm trong worker queue 4,8 giây. Điểm nghẽn có khả năng nằm ở đâu?

**Gợi ý:** Ở server-side queue/worker scheduling hoặc năng lực xử lý sau khi TCP stack đã nhận dữ liệu. ACK không chứng minh handler đã chạy.

**Tình huống 3:** Wireshark đánh dấu retransmission nhưng receiver-side PCAP có segment gốc. Có thể xảy ra điều gì?

**Gợi ý:** ACK có thể bị mất hoặc đến trễ, packet có thể bị reorder, hoặc capture không đồng bộ/đầy đủ. So sánh sequence/ACK hai đầu và timestamp.

**Tình huống 4:** UDP sender capture có sequence 900–910; receiver capture có đủ 900–910 nhưng application log thiếu 905. Nên kiểm tra gì?

**Gợi ý:** Drop sau điểm capture, UDP socket receive buffer, NIC/kernel counters, truncation, parser/filter và tốc độ reader. Không quy ngay cho mạng.

**Tình huống 5:** UDP receiver thấy sequence 100, 102, 101, 103. Đây là loss hay reorder?

**Gợi ý:** Reordering; mọi sequence đều có mặt. Chỉ tính late/loss theo deadline hoặc reorder window của ứng dụng.

**Tình huống 6:** PCAP server ghi nhận source port khác PCAP client. Có phải hai file thuộc hai flow khác nhau?

**Gợi ý:** Có thể là cùng flow qua NAT/PAT hoặc proxy. Đối chiếu mapping log, thời gian, destination tuple và request/trace ID.

**Tình huống 7:** Capture báo dropped by kernel trong lúc UDP PPS cao. Có thể dùng pcap đó để tính loss end-to-end chính xác không?

**Gợi ý:** Không nếu chưa định lượng capture loss. Bổ sung application sequence counters, NIC/socket counters hoặc capture ở điểm có đủ năng lực.

## Kết luận

Chẩn đoán một phiên truyền lỗi cần ghép PCAP, log ứng dụng và counter host theo cùng flow và timeline. Với TCP, đọc handshake, sequence/ACK, retransmission, window và FIN/RST để xác định giai đoạn kết nối; với UDP, dùng sequence ở tầng ứng dụng, timing, ICMP và socket/NIC counters để phân biệt loss, reorder và late arrival. Luôn ghi rõ điểm capture, clock offset, NAT/proxy tuple và capture drop. Một packet xuất hiện ở PCAP không chứng minh ứng dụng đã xử lý nó, và một packet không xuất hiện trong file không tự chứng minh mạng đã drop nó. Báo cáo tốt chỉ kết luận điều mà bằng chứng hỗ trợ, nêu rõ phần chưa chắc chắn và đề xuất phép đo tiếp theo có thể xác minh nguyên nhân.
