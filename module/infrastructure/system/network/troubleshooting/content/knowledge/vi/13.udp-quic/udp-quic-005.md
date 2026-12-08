# Phân tích mất gói, jitter và thứ tự dữ liệu trong ứng dụng dùng UDP

## Mục tiêu bài học

Trong chương **UDP và QUIC** thuộc mô-đun **NETWORK_TROUBLESHOOTING**, các sự cố thoại, video trực tuyến, game, DNS, truyền dữ liệu telemetry hoặc HTTP/3 thường được mô tả bằng những từ như “mất gói”, “jitter cao”, “giật hình” và “gói đến sai thứ tự”. Những khái niệm đó **có liên quan nhưng không đồng nghĩa**. Một gói có thể đến trễ và trở nên vô ích với ứng dụng thời gian thực dù không bị mất trên mạng; các gói có thể đến đảo thứ tự nhưng được sắp lại; và ứng dụng chạy trên UDP có thể có cơ chế xác nhận, truyền lại riêng, như QUIC.

Bài học này hướng dẫn quan sát ở đúng lớp giao thức và đúng điểm đo, đối chiếu **packet capture, bộ đếm giao diện, log ứng dụng và số liệu từ bên nhận** để khoanh vùng nguyên nhân. Mục tiêu là chẩn đoán từ bằng chứng thay vì tăng buffer, đổi QoS, mở firewall hoặc chuyển giao thức theo phỏng đoán.

Sau bài học, bạn có thể:

- Phân biệt **packet loss**, **jitter**, **packet reordering**, **duplicate packet** và **late arrival** trong một luồng UDP.
- Giải thích vì sao UDP **không cung cấp cơ chế đảm bảo truyền tin, thứ tự hay retransmission** ở tầng vận chuyển, nhưng ứng dụng bên trên có thể thực hiện những chức năng đó.
- Phân tích chuỗi **RTP sequence number**, timestamp, SSRC, RTCP report, jitter buffer và dữ liệu mất/đến muộn của cuộc gọi thời gian thực.
- So sánh ứng dụng UDP thuần với **QUIC**: packet number, ACK ranges, loss detection, PTO, stream tin cậy và QUIC DATAGRAM.
- Thu bằng chứng trên Linux/Windows bằng lệnh chỉ đọc, capture giới hạn và phép đo chủ động có kiểm soát.
- Phân biệt lỗi vô tuyến, mạng IP, firewall/NAT, queue, host receive buffer và tầng ứng dụng.
- Lập bảng quan sát, giả thuyết có thể bác bỏ và kế hoạch kiểm chứng trước thay đổi cấu hình.

> **Nguyên tắc:** “không thấy gói trong một bản pcap” chưa đủ kết luận gói đã mất trên đường; “gói đến sai thứ tự” chưa phải lỗi mất dữ liệu; và “jitter cao” không đồng nghĩa luôn có packet loss. Cần biết số đo được tính ở bên nào, trong khoảng thời gian nào và theo đơn vị nào.

## 1. Một datagram UDP đi qua những đâu?

UDP vận chuyển **datagram** giữa các endpoint được xác định bởi IP và port. Header UDP thông thường có source port, destination port, length và checksum; **không có sequence number, ACK hay cửa sổ trượt như TCP**. Trên IPv4, checksum UDP có những quy tắc riêng, còn IPv6 thường yêu cầu checksum UDP trong các trường hợp thông thường. Tuy nhiên checksum chỉ giúp phát hiện một số lỗi dữ liệu, **không cho biết datagram nào trong một chuỗi ứng dụng đã mất**.

~~~text
Ứng dụng gửi
   |
   | frame / message / RTP / QUIC ...
   v
Socket UDP tại máy gửi
   |
   | datagram IP:UDP
   v
NIC / Wi-Fi / Switch / Router / NAT / Firewall / WAN
   |
   | có thể xếp hàng, bỏ gói, đổi thứ tự,
   | phân mảnh IP hoặc lọc UDP
   v
NIC + bộ đệm UDP của máy nhận
   |
   | datagram tới socket; có thể bị drop tại host
   v
Ứng dụng nhận
   |
   +-- nhận biết sequence/timestamp?
   +-- jitter buffer và deadline?
   +-- mã phục hồi mất gói / FEC?
   +-- giải mã, hiển thị, log hoặc đáp ứng?
~~~

Đường thực có thể chứa VPN, overlay, load balancer, proxy, NAT, Wi-Fi hoặc nhiều lớp truyền dẫn. Không nên giả định **mọi gói ứng dụng cùng IP/port luôn đi cùng tuyến vật lý**, nhất là khi có ECMP, đường dự phòng, kết nối di động hoặc QUIC connection migration.

### 1.1. Vì sao UDP không tự xác nhận mất gói?

Nếu gửi 100 UDP datagram, tầng UDP **không hứa** bên nhận sẽ thấy đủ 100, theo đúng thứ tự, hoặc chỉ mỗi gói một lần. Vì vậy:

- Chỉ dựa vào UDP header, bạn **không thể** suy ra “thiếu datagram số 37” vì UDP không có số thứ tự chung.
- Muốn phát hiện thiếu/gói trùng, ứng dụng hoặc giao thức trên UDP cần một **định danh, sequence hoặc transaction ID** phù hợp.
- Nếu ứng dụng dùng mã phục hồi FEC hoặc gửi bản sao, mức mất datagram ở mạng có thể khác mức dữ liệu cuối cùng bị thiếu sau phục hồi.
- Nếu ứng dụng không log sequence/timing, một pcap ở **cả hai đầu** với đặc trưng gói đủ để đối chiếu vẫn có thể xác định gói cụ thể đã đi và đến; một pcap đơn lẻ thường không đủ.

Ví dụ DNS thường dùng UDP, nhưng có **transaction ID** trong bản tin DNS để ghép query và response; đó **không phải** số thứ tự của một dòng datagram media. Một DNS query không nhận response còn có thể do resolver không trả lời, firewall, gói query bị mất, response bị mất hoặc timeout ở application.

### 1.2. Bộ chỉ số theo lớp

| Lớp | Bằng chứng có thể lấy | Điều không được suy diễn |
| --- | --- | --- |
| L1/L2: cáp, Wi-Fi | CRC/FCS, link flap, radio retry, RSSI/SNR, airtime | Retry Wi-Fi = số UDP packet bị mất |
| IP/UDP | Datagram tại capture, IP fragment, ICMP lỗi, UDP receive errors | UDP header tự có sequence/loss rate |
| RTP/media | SSRC, sequence, timestamp, RTCP loss/jitter, jitter buffer | RTP loss = mọi dữ liệu media người xem bị mất |
| QUIC | Packet number, ACK, loss/PTO, RTT, stream/datagram metrics | Một QUIC packet bị mất làm mất cùng số byte ứng dụng |
| Ứng dụng | Trễ cuối cùng, dropped video frames, audio concealment, game update missing | Tất cả trễ là do mạng thay vì decode/render/CPU |

**Luôn ghi nguồn đo**: “server báo 3% packet mất theo RTP sequence”, “client báo late frame trong jitter buffer” và “router báo 1.000 queue drops” là ba câu khác nhau.

## 2. Phân biệt mất gói, jitter, sai thứ tự và đến muộn

### 2.1. Packet loss

Một datagram được gọi là **mất theo một phép đo** khi gói đã được phát ở điểm gửi nhưng không xuất hiện ở điểm nhận trong khoảng quan sát đủ và được xác định phù hợp. Đối với ứng dụng có sequence, bên nhận có thể thấy **khoảng trống sequence**. Tuy nhiên khoảng trống còn có thể được lấp bởi gói đến muộn, vì vậy trong thời gian ngắn **không đồng nhất khoảng trống tạm thời với mất cuối cùng**.

Ví dụ:

~~~text
Phía gửi:  100 101 102 103 104 105
Phía nhận: 100 101 103 104 105

Có khoảng trống 102 tại thời điểm đo.
Nếu hết cửa sổ chờ và không thấy 102: receiver có thể kết luận 102 bị thiếu.
Nếu 102 tới sau 103: đó là reordering/delay, chưa nhất thiết là loss.
~~~

Khi báo tỷ lệ mất, cần nêu **mẫu số, cách tính và khoảng thời gian**. “3 gói thiếu trên 100 gói kỳ vọng trong cửa sổ 10 giây” có ý nghĩa hơn “loss 3%” không có nguồn.

### 2.2. Jitter

**Jitter** mô tả sự **biến thiên trễ** giữa các gói, không phải đơn giản là độ trễ cao. Một đường có độ trễ đều đặn 80 ms có thể có jitter thấp; đường có độ trễ thay đổi 10 → 120 → 20 ms có thể gây giật cuộc gọi dù RTT trung bình không quá cao.

Phải xác định đang nói về loại jitter nào:

- **One-way delay variation:** biến thiên thời gian truyền một chiều giữa các gói. Đo độ trễ một chiều tuyệt đối cần đồng bộ đồng hồ ở hai đầu; đo khoảng cách giữa các lần đến so với khoảng cách gửi có thể dùng timestamp/sequence và cùng đơn vị đồng hồ phù hợp.
- **RTP interarrival jitter:** chỉ số ước lượng từ chênh lệch khoảng cách thời gian nhận và timestamp phát theo định nghĩa RTP; **không đơn giản bằng độ lệch chuẩn của RTT ping**.
- **RTT variation:** biến thiên thời gian đi-về của phép đo ICMP/TCP/QUIC. Đây là chỉ số liên quan nhưng không thay thế trực tiếp cho one-way RTP jitter.
- **Application jitter buffer delay:** thời gian phát chậm/đệm thêm để làm mượt biến thiên đến, có thể làm tăng latency tổng.

Nếu công cụ báo “jitter=10”, cần hỏi **10 ms hay 10 đơn vị timestamp?**, từ RTP, iperf hay RTCP, đo tại bên nhận hay bên gửi, và trong cửa sổ nào.

### 2.3. Packet reordering

**Reordering** là khi gói đến bên nhận theo thứ tự khác thứ tự gửi. Ví dụ:

~~~text
Sender:    200 201 202 203 204
Receiver:  200 202 201 203 204
~~~

Nếu receiver có thể sắp lại 201 và 202 trước deadline, **dữ liệu ứng dụng có thể không bị mất**. Nhưng nếu deadline đã qua khi 201 đến, media real-time có thể bỏ 201 để tiếp tục phát 202; người dùng vẫn nghe/nhìn lỗi dù packet 201 có đến.

Reordering có thể phát sinh từ multipath, queue, xử lý song song, hệ thống đo thiếu gói, retransmission ở lớp thấp hoặc ứng dụng phát gói theo lịch khác dự đoán. **Không khẳng định ECMP là nguyên nhân** chỉ vì thấy hai số sequence đổi chỗ; cần đo cùng luồng và đường đi.

### 2.4. Late arrival và duplicate

- **Late arrival:** gói đến **sau hạn hữu ích của ứng dụng**, ví dụ sau thời điểm phát khung thoại. Có thể được ghi thành “late discard” thay vì network loss.
- **Duplicate:** cùng một đơn vị dữ liệu/sequence xuất hiện nhiều lần ở điểm nhận. Nguồn có thể chủ động phát lại, tầng trên tái gửi, FEC/duplication hoặc capture lặp; **không phải mọi packet trùng bytes đều là lỗi mạng**.

Ví dụ:

| Gói | Thời điểm dự kiến phát media | Tới receiver | Kết quả ứng dụng |
| --- | ---: | ---: | --- |
| 10 | 100 ms | 80 ms | Kịp |
| 11 | 120 ms | 108 ms | Kịp |
| 12 | 140 ms | 165 ms | Đến muộn, có thể bị bỏ |
| 13 | 160 ms | 145 ms | Kịp nhưng đến trước 12 |
| 14 | 180 ms | Không quan sát thấy trong cửa sổ | Thiếu theo cửa sổ đo |

Đây là **dữ liệu minh họa**. Gói 12 không mất trên wire nhưng có thể mất về mặt phát media; gói 13 đến đảo trước 12. Với gói 14, chưa đủ xác nhận loss vĩnh viễn nếu cửa sổ quan sát còn mở.

## 3. Jitter buffer và trải nghiệm thời gian thực

Một **jitter buffer** giữ gói đến sớm trong thời gian ngắn để sắp thứ tự và phát theo nhịp, đổi lại thêm độ trễ. Độ dài buffer cố định hoặc thích ứng tùy hệ thống.

~~~text
Sender                Network (trễ biến thiên)      Receiver
RTP 1  ------ 20 ms -------------------------------> [1]
RTP 2  ------ 45 ms ----------------------------------> [2]
RTP 3  ------ 90 ms ----------------------------------------> [3] (late?)
RTP 4  ------ 25 ms -------------------------------> [4]
                                                        |
                                             jitter buffer / playout
                                                        |
                                             Phát theo timestamp/deadline
~~~

Nếu tăng jitter buffer:

- **Có thể giảm số frame bị bỏ do trễ** khi dao động đường truyền vừa phải.
- **Có thể làm tăng end-to-end latency**, gây khó chịu ở hội thoại tương tác/game.
- Không sửa được mất gói nặng, lỗi codec, CPU không theo kịp, NAT mapping hết hạn hay congestion dài.

Vì thế, đừng “cứ tăng buffer” khi nghe tiếng bị giật. Trước tiên xem **packet arrival, jitter, fraction lost, late discards, concealment và playout delay**; biết đó là chỉ số của receiver hay gateway trung gian.

### 3.1. Network loss khác application loss

Ví dụ trong 1.000 gói RTP có sequence hợp lệ:

- Receiver nhìn thấy 980 gói trước khi cửa sổ thống kê đóng.
- Trong số đó, 20 gói đến quá muộn để phát.
- 20 gói khác không đến trong cửa sổ.

Có thể nói **20 gói thiếu theo sequence trong cửa sổ**, **20 gói nhận nhưng bỏ vì trễ** và **40 gói không được sử dụng để phát**, nếu hệ thống xác nhận các tập gói không chồng nhau. Không gộp tất cả thành “network loss 4%” vì 20 gói tới muộn vẫn đến mạng receiver; các cơ chế FEC/concealment có thể làm trải nghiệm khác.

## 4. Phân tích RTP: sequence, timestamp, SSRC và RTCP

**RTP (Real-time Transport Protocol)** thường chạy trên UDP cho media. RTP có trường **sequence number**, **timestamp** và **SSRC** (Synchronization Source). Chúng giúp nhận ra mất, trùng, reordering và thời gian phát dự kiến, nhưng phải hiểu đúng vai trò:

| Trường | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- |
| RTP sequence number | Tăng theo mỗi RTP packet của một nguồn; trường thường có 16 bit và **quay vòng** | Coi rollover 65535 → 0 là mất 65.535 gói |
| RTP timestamp | Liên hệ thời gian lấy mẫu/nhịp media, theo **clock rate của payload type** | Coi hiệu timestamp luôn bằng số mili giây hoặc số packet |
| SSRC | Phân biệt nguồn đồng bộ trong phiên RTP | Gộp sequence từ hai SSRC thành một chuỗi |
| Payload type | Chỉ cách diễn giải media theo profile/negotiation | Giả định mọi payload type dùng cùng clock rate |
| RTCP Receiver Report | Có thể cung cấp fraction lost, cumulative packets lost, interarrival jitter và số liệu khác | Coi một report tổng hợp là packet-level trace thời gian thực |

RTP sequence 16 bit cần xử lý **rollover, restart, nguồn SSRC đổi và gói đến muộn** khi tính expected/received. Một phần mềm báo loss theo RTP có thể áp cửa sổ và thuật toán riêng; kiểm tra tài liệu công cụ trước khi so hai sản phẩm.

### 4.1. Ví dụ phân biệt loss và reordering bằng RTP

~~~text
SSRC=0x11223344 không đổi trong ví dụ này.
Thời điểm tới    RTP Seq    Trạng thái tạm
00.000 s         1000       bắt đầu
00.020 s         1001       đúng thứ tự
00.041 s         1003       đang thiếu 1002
00.052 s         1002       đến muộn hơn 1003
00.060 s         1004       đã đủ từ 1000 đến 1004
~~~

Nếu cửa sổ playout cho 1002 vẫn mở khi nó đến lúc 0,052 s, receiver có thể sắp lại và không bỏ media. Nếu deadline của 1002 đã qua, receiver có thể báo **late discard** dù sequence không thiếu cuối cùng. **Một khoảng trống tạm thời ở 1002 không đủ ghi network loss.**

### 4.2. Công thức interarrival jitter của RTP

Với hai packet `i`, `j` cùng nguồn, RTP dùng biến thiên thời gian chuyển theo đơn vị timestamp:

~~~text
S_i, S_j : RTP timestamp của packet i và j
R_i, R_j : thời điểm đến receiver, quy đổi sang cùng đơn vị clock RTP

D(i,j) = (R_j - R_i) - (S_j - S_i)

J <- J + (|D(i,j)| - J) / 16
~~~

Đây là dạng bộ lọc làm mượt theo định nghĩa interarrival jitter RTP. **J thường báo ở đơn vị timestamp**, muốn đổi sang giây/mili giây phải biết clock rate thật. Ví dụ clock RTP 90.000 Hz cho một luồng video phù hợp: `J=900` đơn vị timestamp tương đương xấp xỉ **10 ms**, *nếu* clock rate thực đúng 90 kHz. Đừng mặc định mọi luồng audio dùng 90 kHz.

Công thức dùng **hiệu thời điểm đến giữa các packet** và hiệu RTP timestamp, nên không yêu cầu biết chênh lệch đồng hồ tuyệt đối giữa sender/receiver giống phép đo one-way absolute delay. Tuy vậy, clock rate và dữ liệu lấy mẫu phải phù hợp; packet capture ở một điểm trung gian cho jitter của **điểm đó**, không nhất thiết là jitter receiver cuối.

### 4.3. RTCP report không thay thế pcap

RTCP report cho góc nhìn **của bên nhận** và thường là thống kê trong khoảng. Sự cố phát sinh sau điểm receiver report, decoder/playout hoặc network downstream có thể không xuất hiện đầy đủ trong report. Với một cuộc gọi có nhiều hop media relay/SFU, cần biết report đo giữa **hai endpoint nào**, SSRC nào và khoảng thời gian nào.

Nếu RTCP cho thấy fraction lost tăng, hãy so RTP packet-level, receiver jitter buffer, SSRC changes, thời điểm roaming và uplink media server. Không kết luận “mạng Internet mất 5%” nếu report chỉ đo một chặng hoặc bao gồm chính sách phát bỏ gói ứng dụng.

## 5. Mất gói UDP ở đâu? Tách các điểm có thể drop

Một UDP datagram có thể biến mất ở nhiều tầng:

| Đoạn hoặc thành phần | Dấu hiệu điển hình | Phép kiểm tra ít tác động |
| --- | --- | --- |
| Wi-Fi/radio | SNR thấp, radio retry cao, roaming, airtime bận | AP/client stats, RSSI/SNR, link logs |
| NIC/cáp/switch | CRC/FCS, link flap, interface RX/TX drops | Counter và log cùng khoảng thời gian |
| Router/queue/QoS | Drop counter tăng, tail drop, queue delay lớn | Queue/ACL/QoS counters, telemetry |
| Firewall/NAT | UDP policy drop, mapping timeout, ICMP unreachable | Firewall logs, NAT table theo flow, capture hai đầu |
| IP fragmentation/PMTU | Gói nhỏ được, payload lớn mất, reassembly errors | MTU, ICMP Fragmentation Needed/Packet Too Big, capture |
| Host kernel/socket | UDP receive buffer overflow, checksum errors, socket queue đầy | OS UDP counters, socket memory, CPU và ứng dụng đọc |
| Ứng dụng | Mã sequence sai, xử lý chậm, deadline/late discard, decoder lỗi | Receiver log, timestamp, queue, dropped frames |
| Capture tool | SPAN quá tải, kernel pcap drop, filter sai | Capture stats, điểm bắt khác, offload |

### 5.1. UDP socket receive buffer và ứng dụng đọc chậm

Giả sử datagram **đã vào NIC của receiver**, nhưng ứng dụng không đọc đủ nhanh khỏi socket. Kernel có thể bỏ datagram vì socket buffer đầy. Khi đó:

- Capture gần NIC có thể **thấy packet đến**.
- Ứng dụng vẫn báo **missing sequence**, vì gói không tới tiến trình qua socket.
- Một số bộ đếm Linux như `UdpRcvbufErrors` có thể tăng.

Đây không phải bằng chứng router đã làm mất gói. Cần so **NIC, UDP counters, socket queue và log ứng dụng**, xác minh số liệu tăng đúng thời gian và load; counter kernel nhiều khi là **toàn máy**, không tự chỉ định một socket.

### 5.2. Firewall/NAT và tính “không kết nối” của UDP

UDP không có handshake TCP ba bước. Một firewall/NAT thường duy trì trạng thái tạm thời theo flow khi thấy datagram đi qua, và **mapping có thể hết hạn khi không có lưu lượng**. Với ứng dụng game/voice/QUIC, chiều trả về có thể bị drop sau idle nếu mapping hết hạn.

Để kiểm tra:

1. Ghi source/destination IP:port **trước và sau NAT** nếu có.
2. Xem thời gian idle, NAT mapping timeout và log drop tương ứng flow.
3. So packet gửi từ client với packet đến server, rồi server trả và client nhận.
4. Đừng tự mở UDP/443 hoặc dải port lớn trên firewall; điều chỉnh policy/keepalive chỉ khi đã xác minh thiết kế và tác động.

**UDP port không phản hồi không chắc là “đóng”.** Gửi một UDP datagram tùy ý rồi không thấy response có thể hoàn toàn bình thường nếu dịch vụ yêu cầu định dạng message hợp lệ, hoặc firewall/ứng dụng chủ động im lặng.

### 5.3. Fragmentation và PMTU

Một UDP datagram lớn có thể bị **phân mảnh IP** trên một số đường IPv4 (tùy cờ DF, thiết bị và MTU), hoặc gây lỗi khi không thể đi qua PMTU. Với IPv6, router không phân mảnh gói trong quá trình forwarding; cơ chế Path MTU Discovery và xử lý ở endpoint khác IPv4. Mất một fragment có thể làm **cả datagram không được tái lắp**, tạo cảm giác packet loss dù phần lớn fragment đã tới.

Dấu hiệu:

- Datagram nhỏ đi được; datagram lớn không có phản hồi.
- Log/capture có ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big nếu được phép đi qua.
- Bộ đếm IP reassembly failures, fragment drops hoặc capture các fragment liên quan.
- Các gói IP fragment chịu lọc khác nhau qua firewall/NAT.

Không tự giảm MTU toàn tuyến hoặc chặn toàn ICMP để “bảo mật” trước khi phân tích. Một số ICMP Error cần thiết cho PMTU; chặn chúng có thể làm các luồng dữ liệu lớn bị kẹt.

## 6. Đọc QUIC đúng bản chất: UDP nhưng có độ tin cậy ở lớp trên

**QUIC** hoạt động trên UDP, nhưng không phải “UDP thuần không ACK”. QUIC có **packet number, ACK frames, loss detection, RTT estimation, congestion control, retransmission ở cấp thông tin truyền và các stream**. HTTP/3 thường dùng QUIC, nhưng không thể suy mọi UDP/443 đều là HTTP/3; có thể là ứng dụng QUIC khác hoặc một giao thức sử dụng UDP/443.

~~~text
HTTP/3 hoặc ứng dụng QUIC
   |
   +-- QUIC streams (truyền byte tin cậy, có thứ tự trong từng stream)
   +-- QUIC DATAGRAM (nếu hỗ trợ: payload không bảo đảm retransmit)
   |
   v
QUIC transport: packet number, ACK, loss recovery, crypto
   |
   v
UDP / IP / NIC / mạng
~~~

### 6.1. Packet number của QUIC khác sequence của RTP

- QUIC đánh số packet trong từng **packet number space** theo quy tắc của giao thức, ví dụ Initial, Handshake và Application Data ở QUIC v1.
- Packet number thường **tăng, không được tái sử dụng trong cùng không gian đánh số**. Khi thông tin cần gửi lại, QUIC tạo packet **mới với packet number mới**, không đơn giản gửi “bản sao cùng packet number”.
- ACK frame có thể chứa **ranges** để xác nhận các packet đã nhận, giúp phát hiện packet gaps.
- Packet chưa được ACK đúng lúc có thể được **đánh dấu lost** bởi thuật toán dựa trên packet threshold/time threshold; **PTO (Probe Timeout)** là cơ chế phát probe khi thiếu tiến triển, không đồng nghĩa nhất định packet gốc đã mất.

Ví dụ minh họa:

~~~text
Sender QUIC                Receiver QUIC
PN=100  -----------------> nhận
PN=101  ------X           (không nhận trước deadline)
PN=102  -----------------> nhận
        <---------------- ACK ranges cho 100 và 102
PN=103  -----------------> mang lại thông tin cần thiết từ PN 101
        <---------------- ACK cho 103
~~~

Không diễn giải `PN=103` là bản sao byte-for-byte của `PN=101`. QUIC phục hồi **thông tin của frame cần xác nhận**, còn ACK/PADDING/DATAGRAM và các frame khác có quy tắc riêng. QUIC không gửi lại một QUIC packet với cùng packet number như TCP retransmit sequence byte.

### 6.2. QUIC streams và thứ tự

QUIC stream cung cấp **dòng byte tin cậy, có thứ tự trong phạm vi từng stream**. Hai stream có thể độc lập về thứ tự phân phối dữ liệu ứng dụng; việc mất một QUIC packet chứa dữ liệu Stream A **không nhất thiết chặn phân phối Stream B**, khác kiểu head-of-line blocking giữa các byte trên cùng một TCP connection. Tuy nhiên chúng vẫn chia sẻ congestion control, đường mạng và tài nguyên; mất gói nặng có thể làm hiệu năng của nhiều stream giảm.

**HTTP/3** dùng các QUIC streams cho yêu cầu/phản hồi và các control streams theo quy tắc của nó. Nếu video/audio dùng QUIC DATAGRAM hoặc WebTransport, các thông số tin cậy/loss ở tầng ứng dụng lại khác HTTP response trên một reliable stream.

### 6.3. QUIC DATAGRAM không được bảo đảm truyền lại

Phần mở rộng QUIC DATAGRAM, khi được hai đầu hỗ trợ, cho phép chuyển datagram ứng dụng **không được QUIC tự retransmit như dữ liệu stream đáng tin cậy**. Datagram frame có thể nằm trong packet QUIC có ACK, nhưng **ACK của packet không biến DATAGRAM frame thành giao thức giao dữ liệu tin cậy ở tầng ứng dụng**.

Do đó:

| Kiểu payload | Nếu packet chứa payload bị mất | Tác động cần xem |
| --- | --- | --- |
| QUIC STREAM | Dữ liệu stream chưa được xác nhận có thể được phát lại trong packet QUIC mới theo cơ chế loss recovery | Trễ nhận byte của stream, throughput, stream deadline nếu ứng dụng đặt |
| QUIC DATAGRAM | QUIC không mặc định phát lại DATAGRAM frame đã mất | Ứng dụng tự quyết định bỏ, FEC hoặc cơ chế phục hồi riêng |
| RTP trên UDP | UDP không tự phát lại RTP; ứng dụng có thể dùng NACK/RTX/FEC theo profile | Late packet, jitter buffer, media concealment |
| UDP thông điệp tùy biến | Tùy thiết kế ứng dụng có sequence/ACK/retry hay không | Cần đọc protocol và log thực tế |

Không lấy `QUIC lost packets = X` rồi suy “X HTTP requests đã bị mất”. Một request HTTP/3 có thể nằm trong stream đã phục hồi được dữ liệu, nhưng latency tăng hoặc deadline ứng dụng đã hết.

### 6.4. QUIC mã hóa: packet capture thấy gì?

QUIC mã hóa phần lớn thông tin transport và application; một pcap thông thường có thể nhận dạng **UDP 5-tuple, chiều dài, thời gian, một số header field và loại packet tùy QUIC version/khả năng dissector**, nhưng thường **không đọc được ACK ranges, STREAM frame hoặc DATAGRAM payload** nếu thiếu khả năng giải mã phù hợp.

- Không mặc định Wireshark sẽ hiển thị đầy đủ **QUIC packet number** hoặc ACK của dữ liệu mã hóa chỉ từ UDP capture.
- Khi được phép và có cơ chế xuất khóa/telemetry phù hợp, có thể phân tích QUIC chi tiết hơn; việc thu key log **rất nhạy cảm**, phải theo quy trình bảo mật, không tải lên kênh công cộng.
- Ưu tiên **qlog, QUIC transport metrics và log client/server** được cấp quyền, nếu hệ thống có hỗ trợ, để phân tích packet loss, PTO, RTT, stream/dgram.
- QUIC có thể dùng Connection ID để duy trì liên kết qua một số thay đổi địa chỉ/port (connection migration); không ghép luồng chỉ bằng 5-tuple khi đã có migration.
- **Spin bit** (nếu hiện diện và được bật) chỉ hỗ trợ ước lượng RTT thô trong một số trường hợp, không bảo đảm luôn có hay cho biết trực tiếp jitter/media loss.

**Không nhầm** TLS trên TCP với TLS tích hợp trong QUIC: lệnh dùng cho TLS-over-TCP không đủ để kiểm tra handshake QUIC/HTTP/3. QUIC dùng TLS 1.3 handshake qua các QUIC crypto frames, không phải một TCP stream TCP/443.

## 7. Từ mất gói đến trải nghiệm: RTP so với QUIC

| Câu hỏi | RTP/UDP thời gian thực | QUIC/HTTP/3 hoặc QUIC app |
| --- | --- | --- |
| Phát hiện thiếu dữ liệu bằng gì? | RTP sequence/SSRC, receiver stats, RTCP | QUIC packet number/ACK ranges; stream offset và app metrics |
| Có tự truyền lại không? | Không ở UDP; RTP profile/app có thể dùng NACK/RTX/FEC | QUIC recovery cho dữ liệu tin cậy; DATAGRAM không mặc định |
| Nếu dữ liệu đến muộn? | Jitter buffer có thể bỏ frame đã qua playout deadline | Stream có thể vẫn giao đủ byte nhưng vượt deadline; DATAGRAM tùy ứng dụng |
| Đo jitter bằng gì? | RTP interarrival jitter, playout stats và timing | QUIC RTT/RTT variation, app-specific arrival timing; không có một “RTP jitter” chung cho mọi QUIC |
| Gói sai thứ tự? | Receiver sắp theo RTP sequence/timestamp | QUIC xử lý packet reordering và sắp byte theo stream offset; DATAGRAM app tự xử lý |
| Capture đủ để xem không? | RTP không mã hóa có thể dễ đọc; SRTP payload mã hóa nhưng một số metadata vẫn hiện tùy định dạng | Nhiều transport frames mã hóa, cần log/khóa được phép để xem chi tiết |
| Triệu chứng cuối | Giật audio/video, concealment, freeze, trễ thoại | HTTP/3 slow/timeout, stream stalls, real-time app datagram loss |

**Đừng trộn đơn vị**: RTP jitter tính theo timestamp clock, QUIC RTT variance tính theo thời gian, iperf UDP jitter theo cách đo riêng. Không thể so “jitter RTP=900” với “QUIC RTT var=20 ms” khi chưa chuẩn hóa cả định nghĩa và đơn vị.

## 8. Các phép đo an toàn trên Linux

Các IP thuộc dải tài liệu, ví dụ `192.0.2.20`, **không phải đích hoạt động thật**. Khi áp dụng cần dùng IP/port của endpoint mà bạn được phép điều tra, đúng interface, container/VM và đường mạng của ứng dụng.

### 8.1. Đọc route, interface và UDP socket

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Xác nhận interface thực và route sẽ chọn đến peer.
ip -br link
ip route get 192.0.2.20

# Bộ đếm tổng giao diện; chỉ để phát hiện mức tăng theo thời gian.
ip -s link show dev enp3s0

# Socket UDP đang mở (các tùy chọn/chi tiết tùy phiên bản iproute2).
ss -uan

# Bộ đếm UDP/IP tổng hợp, khi tiện ích netstat/nstat có sẵn:
netstat -su
nstat -az | grep -E 'UdpInErrors|UdpRcvbufErrors|UdpInCsumErrors|IpReasmFails'
~~~

**Giới hạn:** `netstat`, `nstat`, `ss` không nhất thiết đều được cài; tên counter phụ thuộc kernel. `UdpRcvbufErrors` hoặc `IpReasmFails` tăng là dấu hiệu cần điều tra, **không tự chứng minh** lỗi thuộc flow UDP cụ thể nếu counter là tổng máy. Đọc hai thời điểm và gắn với đúng tải.

Nếu NIC có CRC/FCS lỗi tăng, hãy điều tra link vật lý; nếu Wi-Fi radio retries tăng, hãy xem RSSI/SNR, channel utilization, roaming. Không đồng nhất counter ở các lớp.

### 8.2. Capture ngắn theo đúng flow

Ví dụ ứng dụng QUIC/HTTP/3 dùng UDP port 443 của đích `192.0.2.20`:

~~~bash
# Quan sát tối đa 15 giây hoặc 250 packet, giới hạn điểm đo.
# Thay enp3s0, IP, port bằng giá trị được xác minh.
sudo timeout 15 tcpdump -ni enp3s0 -c 250 -s 128 \
  'udp and host 192.0.2.20 and port 443'
~~~

Nếu một ứng dụng RTP dùng UDP port khác, **không mặc định** media đi cổng 443; thay filter bằng **cổng được signaling/log xác nhận**. RTP có thể sử dụng các port động, đi qua TURN/SFU/relay hoặc được ghép theo cơ chế riêng; phải xác minh thực tế thay vì quét mọi port.

`-s 128` giảm payload ghi lại nhưng không bảo đảm loại bỏ metadata/dữ liệu nhạy cảm. Capture UDP có thể chứa hostname, media header và các bit payload. Không lưu/đăng pcap có thông tin khách hàng ngoài nơi được cấp quyền.

**Khi kết thúc capture**, kiểm tra thống kê packet bị drop bởi công cụ/kernel (nếu có) và tính đúng interface; nếu trace thiếu packet, chưa thể xác định đó là network loss.

### 8.3. Sử dụng Wireshark đúng giới hạn

Các display filter tham khảo:

~~~text
udp
ip.addr == 192.0.2.20 && udp.port == 443
rtp
rtcp
quic
~~~

Các filter này chỉ hữu ích khi dissector nhận dạng được giao thức. Một UDP datagram bất kỳ không tự được nhận dạng là RTP; cần port mapping, signaling hoặc Decode As đúng điều kiện. Các luồng **SRTP** có thể giấu nội dung media; QUIC bị mã hóa nên nhiều trường loss/ACK không có sẵn trên pcap trần.

Với RTP, nếu công cụ hỗ trợ, dùng **Telephony → RTP → RTP Streams / Stream Analysis** để xem sequence gaps, jitter, loss, duplicates và clock. Ghi rõ SSRC, payload clock rate, khoảng đo, số packet và điểm capture. Đối chiếu kết quả với receiver app/RTCP, không kết luận chỉ từ một màn hình thống kê.

Với QUIC, ưu tiên qlog hoặc telemetry bên nhận/bên gửi để có packet number, ACK/loss, PTO, congestion và stream events. Lưu ý khả năng hỗ trợ giải mã QUIC khác nhau giữa phiên bản Wireshark.

## 9. Công cụ và phép đo trên Windows

Trên Windows PowerShell:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Giao diện, trạng thái adapter và tốc độ liên kết.
Get-NetAdapter | Select-Object Name, Status, LinkSpeed

# Bộ đếm giao diện, thay "Ethernet" bằng tên adapter thực.
Get-NetAdapterStatistics -Name "Ethernet"

# UDP endpoint đang được hệ điều hành báo cáo.
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Thống kê UDP toàn host.
netstat -s -p udp

# Route và địa chỉ để xác định đường đến endpoint.
Get-NetIPConfiguration
route print
~~~

`Get-NetUDPEndpoint` thể hiện UDP socket local, nhưng không chứng minh peer/flow cụ thể đã nhận đủ datagram. `netstat -s -p udp` là chỉ số tổng, chịu ảnh hưởng nhiều ứng dụng. Nếu cần packet capture bằng công cụ được tổ chức cho phép, giới hạn adapter/filter/thời gian và bảo vệ file trace; bật trace toàn hệ thống hoặc thay driver NIC là hành động cần phê duyệt, không phải phép đo ban đầu.

**Không dùng `ping` một mình để chẩn đoán UDP application:** ping thường là ICMP Echo, có thể bị rate-limit/chặn khác với UDP port thật. Tương tự, TCP port 443 hoạt động không chứng minh UDP/443 hoặc QUIC hoạt động.

## 10. Phép đo chủ động: khi nào được dùng iperf3 UDP?

Nếu có **máy kiểm thử chủ động ở hai đầu** và quyền tạo lưu lượng, `iperf3` có thể đo UDP throughput, loss và jitter của **luồng thử**. Đây không phải bài test thụ động; nó tạo traffic, có thể làm mạng đang nghẽn tệ thêm.

Ví dụ **chỉ dành cho lab hoặc cửa sổ kiểm tra đã được phê duyệt**, server `192.0.2.20` đã chạy iperf3 với port điều khiển/kiểm thử được phép:

~~~bash
# Chỉ minh họa: 10 giây UDP với tốc độ mục tiêu thấp 1 Mbit/s.
# Bắt buộc xác nhận server, quyền, port và tải nền trước khi chạy.
iperf3 -c 192.0.2.20 -u -b 1M -t 10 --get-server-output
~~~

**Lưu ý:** iperf3 có cơ chế điều khiển phiên/định dạng payload và số liệu riêng; test UDP vẫn có traffic điều khiển, không đại diện hoàn toàn RTP/QUIC. Kết quả jitter/loss áp dụng cho **đường, hướng, tốc độ, packet size và thời điểm test**. Đừng so loss của iperf3 với loss RTP ở một port, DSCP, kích thước hay thời điểm khác rồi kết luận ứng dụng phát sai số liệu.

Trước test cần quy định:

1. Endpoint kiểm thử đã được cấp phép, IP/port, VLAN/VPN/NAT thật.
2. Chiều test **A → B**, có cần test chiều ngược riêng không.
3. Target bitrate, payload size, thời lượng, thời điểm, số lần thử tối đa.
4. Tiêu chí dừng khi packet loss/latency hoặc tài nguyên tăng.
5. Cách so với traffic thật và giới hạn của kết quả.

**Không phát thử traffic liên tục, không quét port UDP hàng loạt và không dùng công cụ tạo lũ gói** trong sự cố thực mà chưa có kế hoạch.

## 11. Kiểm tra HTTP/3/QUIC thay vì suy từ UDP/443

Một máy chủ có thể hỗ trợ HTTPS qua **TCP/TLS/HTTP/2** và đồng thời hoặc không hỗ trợ **QUIC/HTTP/3**. Nếu trình duyệt fallback sang HTTP/2, việc website mở được không chứng minh QUIC đang hoạt động.

Với bản cURL có hỗ trợ HTTP/3 (kiểm tra tính năng trước), có thể thử một request an toàn:

~~~bash
# Xem bản build có hỗ trợ HTTP/3 hay không.
curl -V

# Ví dụ một GET chẩn đoán; chỉ áp dụng trên endpoint được phép.
# --http3-only yêu cầu HTTP/3, không fallback như thử mode tùy phiên bản.
curl --http3-only --silent --show-error \
  --output /dev/null --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http_version=%{http_version} code=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

Nếu cURL **không hỗ trợ `--http3-only`**, lỗi sử dụng tùy chọn **không phải** chứng cứ QUIC server thất bại. Nếu UDP/443 không thông nhưng TCP/443 HTTPS thành công, cần kiểm tra đường UDP, server QUIC listener, Alt-Svc, firewall/NAT, phiên bản client và log QUIC. Ngược lại, một lỗi HTTP/3 còn có thể do TLS/QUIC handshake/ALPN hoặc ứng dụng chứ không chỉ packet loss.

So cùng hostname/IP, thời điểm, HTTP status và routing; **không chạy `--insecure`** để bỏ qua lỗi chứng chỉ. Khi DNS trả nhiều IP, ghi IP cURL thực kết nối vì HTTP/3 và HTTP/2 có thể được chọn tới endpoint khác.

## 12. Quy trình phân tích một sự cố UDP theo bằng chứng

### Bước 1 — Định nghĩa triệu chứng ứng dụng

Ghi chính xác **dịch vụ**, endpoint, source/destination IP:port, mạng/VLAN/VPN, giao thức trên UDP (RTP, QUIC, DNS, game protocol...), phương thức bảo mật, điểm đo và thời gian UTC. Phân biệt người dùng báo **mất tiếng**, **trễ**, **vỡ hình** hay **mất kết nối**.

### Bước 2 — Thu số liệu gốc ở bên nhận

Ưu tiên receiver logs: RTP sequence gaps, SSRC, fraction lost, jitter, late arrivals, buffer drops; hoặc QUIC qlog/metrics: packet loss, RTT, PTO, ACK, stream stalls, DATAGRAM drops. Nếu ứng dụng không có sequence, xác định cần công cụ/capture nào để đối chiếu gói cụ thể; không bịa tỷ lệ loss từ UDP bytes counter.

### Bước 3 — Xác minh loại metric và cửa sổ

Ghi **đơn vị, mẫu số, cửa sổ thời gian và bên tính**. RTP J có thể dùng timestamp units; ping là RTT; Wi-Fi retries là retry lớp 2; QUIC lost packet là kết quả thuật toán loss recovery. Không xếp các giá trị lên cùng một trục nếu chưa chuẩn hóa hợp lý.

### Bước 4 — Đọc route, interface và các bộ đếm có sẵn

Đọc NIC RX/TX errors, drop counters, UDP RcvbufErrors, AP radio/SNR, router queue/QoS, firewall/NAT log, trạng thái CPU/ứng dụng. So **mức tăng theo cùng khoảng thời gian**, không lấy counter tồn lưu từ nhiều tuần để chứng minh lỗi hiện tại.

### Bước 5 — Capture ngắn và đối chiếu hai đầu nếu cần

Nếu nghi network packet loss, capture tại sender và receiver trong một cửa sổ nhỏ; ghi filter, timestamp, packet capture drops, NAT translation và offload. Đối chiếu datagram hoặc RTP sequence tương ứng. Nếu sender thấy gói nhưng receiver capture không thấy, cần đánh giá đầy đủ capture và đoạn mạng giữa; nếu receiver capture thấy mà ứng dụng không có, nghi kernel socket/app drop.

### Bước 6 — Phân biệt loss với reordering/late arrival

Một khoảng trống sequence tạm thời có thể được lấp. Theo dõi **thời điểm gói bù đến** so với playout/application deadline. Với QUIC, đọc ACK/loss trong qlog và phân biệt dữ liệu reliable stream với DATAGRAM; nhãn “lost packet” của QUIC không đồng nghĩa ứng dụng mất byte.

### Bước 7 — Chọn phép thử phân biệt ít tác động

Ví dụ muốn phân biệt **radio yếu** với **server receive buffer quá nhỏ**:

- So radio retry/SNR/airtime tại điểm yếu và điểm đối chứng.
- So pcap receiver thấy các datagram đến không, và UDP RcvbufErrors/socket queue cùng thời điểm.
- Nếu packet đã đến NIC nhưng kernel bỏ do receive buffer, đổi kênh Wi-Fi chưa phải giải pháp có căn cứ.
- Nếu mất trên đường radio với RSSI/SNR xấu và AP counters tăng, ưu tiên kiểm tra phủ sóng/nhiễu/backhaul, vẫn cần bằng chứng đối chứng.

### Bước 8 — Nếu cần thay đổi, chỉ sửa theo giả thuyết đã kiểm tra

Trước khi đổi QoS/DSCP, MTU, UDP buffer, NAT timeout, AP channel, jitter buffer hoặc QUIC configuration, ghi cấu hình cũ, phạm vi, tiêu chí thành công, điều kiện rollback và người phê duyệt. Thay từng biến nếu có thể, so cùng một luồng/endpoint và đo lại **trước–sau** trong điều kiện tương đương.

## 13. Tình huống thực hành: phân biệt các nguyên nhân

### Tình huống A — Video giật, receiver mất sequence hay chỉ chậm?

Receiver báo:

~~~text
RTP SSRC=0x11223344, seq theo thứ tự tới:
2000, 2001, 2003, 2004, 2002, 2005

Gói 2002 đến 48 ms sau 2003
Playout deadline của 2002 đã qua trước lúc nhận
~~~

**Quan sát:** 2002 tới **đảo thứ tự và muộn**, nhưng có đến receiver. **Kết luận đúng mức:** late discard có thể giải thích một frame không được phát; không được ghi 2002 là network packet loss nếu đã thấy gói ở receiver. Phép thử tiếp: xem jitter buffer, transit delay variation, Wi-Fi/queue và timestamp; cân nhắc buffer thích ứng khi có bằng chứng, chú ý latency hội thoại.

### Tình huống B — Không thấy packet trong ứng dụng nhưng capture receiver có đủ

~~~text
Capture trên NIC receiver: thấy RTP seq 5000..5999
Ứng dụng báo thiếu 3% các seq trong khoảng đó
UdpRcvbufErrors trên receiver tăng trong cùng thời gian
CPU ứng dụng/receive queue cao
~~~

**Diễn giải:** có dấu hiệu gói **đến host nhưng bị mất ở đoạn kernel/socket/app**. Cần xác minh capture đầy đủ và chính xác cùng flow; xem socket buffer, CPU, scheduler, ứng dụng đọc dữ liệu và log. **Không kết luận** router đang làm mất 3% chỉ từ chỉ số ứng dụng.

### Tình huống C — Wi-Fi yếu và RTP loss tăng

Cuộc gọi qua Wi-Fi có RSSI giảm khi người dùng đi vào phòng họp, retry radio tăng, media jitter và late discards tăng; cùng thiết bị gần AP hoạt động ổn.

**Giả thuyết:** biến động tín hiệu vô tuyến/airtime có thể tạo chậm hoặc mất frame dẫn đến late media. **Đối chứng:** theo dõi cùng BSSID/kênh, SNR, airtime, backhaul, receiver sequence và timestamp; phân biệt Wi-Fi layer-2 retry với RTP packet loss. Chưa vội tăng công suất phát hoặc chuyển cả mạng xuống 2,4 GHz.

### Tình huống D — QUIC phát hiện lost packet nhưng HTTP/3 vẫn trả đủ nội dung

QUIC qlog từ client ghi một số packet được đánh dấu lost, ACK ranges xác nhận các packet khác, transport phục hồi thông tin stream trong các packet mới; HTTP/3 response hoàn tất, nhưng tổng thời gian tăng.

**Diễn giải:** **recovery thành công** cho dữ liệu stream, trong khi mất/chậm packet có thể góp phần tăng latency. Không ghi “HTTP response bị mất” chỉ vì QUIC mất packet. Phép thử: phân tích RTT/PTO/congestion và timeline của stream, server processing time và request ID; xác định phần trễ thuộc network hay backend.

### Tình huống E — UDP/443 không hoạt động sau thời gian idle

Ứng dụng QUIC kết nối được khi mới mở, nhưng sau một khoảng không hoạt động thì packet chiều về không đến client. Firewall/NAT log cho thấy mapping UDP hết hạn.

**Giả thuyết ưu tiên:** UDP mapping idle timeout hoặc đường return policy. **Bước tiếp:** đối chiếu NAT flow trước/sau idle, 5-tuple, Connection ID/migration, QUIC transport log và policy; chỉ điều chỉnh keepalive/NAT timeout theo yêu cầu hệ thống, giới hạn tài nguyên và kế hoạch rollback. Không mở toàn bộ UDP/443 chỉ vì một flow có triệu chứng.

### Tình huống F — Gói nhỏ thành công, gói lớn mất

Telemetry UDP với payload nhỏ đi qua WAN, nhưng datagram lớn biến mất; packet capture có fragments hoặc router báo PMTU, receiver ghi reassembly failure.

**Giả thuyết:** phân mảnh/PMTU/ACL đối với fragment hoặc gói lớn. **Bằng chứng tiếp:** kích thước IP packet thực, DF/MTU, ICMP Fragmentation Needed/Packet Too Big, fragment loss, reassembly counters và tunnel overhead. Đừng tự giảm MTU trên mọi interface khi chưa biết điểm giới hạn.

### Tình huống G — QUIC DATAGRAM mất nhưng stream vẫn khỏe

Một ứng dụng WebTransport/QUIC phát dữ liệu điều khiển trên reliable stream và sự kiện thời gian thực trên DATAGRAM. Stream đến đủ theo thứ tự, nhưng application thấy thiếu vài DATAGRAM.

**Kết luận:** mất/chậm DATAGRAM không trái với việc stream tin cậy vẫn hoàn tất, vì hai kiểu payload có cơ chế delivery khác nhau. Cần đọc application datagram IDs/deadline, QUIC metrics và receiver logs; không dùng tỷ lệ ACK của stream để suy số DATAGRAM đã được ứng dụng nhận.

### Tình huống H — iperf3 báo jitter thấp nhưng cuộc gọi vẫn giật

Một phép thử UDP iperf3 chạy trong phòng server cho jitter thấp, còn người dùng Wi-Fi tại phòng họp báo RTP jitter/late discard cao vào giờ họp.

**Giới hạn:** hai phép đo khác vị trí, port, packet size, thời điểm, loại giao thức và airtime. Chưa có mâu thuẫn. Đo ở **đúng thiết bị/đường người dùng** với log RTP receiver, radio stats và phép thử ngắn có kiểm soát; không lấy iperf lab làm bằng chứng mạng Wi-Fi của người dùng không lỗi.

## 14. Mẫu biên bản chứng cứ UDP/QUIC

~~~text
Incident ID / người ghi:
Thời gian UTC và thời hạn ảnh hưởng:
Ứng dụng / triệu chứng / thông báo lỗi nguyên văn:
Protocol trên UDP: RTP / SRTP / QUIC STREAM / QUIC DATAGRAM / DNS / custom:
Client/source IP:port, server/destination IP:port, IPv4/IPv6:
VLAN, Wi-Fi BSSID, VPN, NAT, overlay, proxy/relay:
Điểm đo sender / receiver / gateway và thời gian đồng hồ:
Flow identifier: RTP SSRC, RTP seq / QUIC CID, stream ID hoặc app ID:
Đơn vị metric, cách tính loss, jitter, late drop, cửa sổ:
Số packet kỳ vọng / nhận / thiếu / trùng / đến muộn / reordering:
RTP clock rate / RTCP report / jitter buffer stats nếu có:
QUIC RTT, ACK ranges, loss, PTO, stream/dgram metrics nếu có:
NIC errors/drops, kernel UDP receive errors, CPU/socket buffer:
Wi-Fi RSSI/SNR/airtime/retry, network queue/ACL/NAT log:
MTU/fragment/reassembly và ICMP Error nếu có:
Capture ở hai đầu: filter, số gói, drop stats, đồng hồ:
Quan sát E1/E2/E3, nguồn và thời điểm:
Giả thuyết H1/H2, điều phản bác, mức chắc chắn:
Phép thử tiếp theo ít tác động, giới hạn và người cho phép:
Thay đổi đã làm, cấu hình cũ, cách rollback:
Kết quả đo lại trong điều kiện tương đương:
Kết luận có phạm vi và bước tiếp theo:
~~~

Một báo cáo thận trọng nên viết:

> Trong khoảng 02:10–02:12 UTC, receiver cuộc gọi A ghi nhận 12 khoảng trống sequence RTP trên 1.200 packet kỳ vọng; 5 packet của các khoảng đó đến muộn và bị jitter buffer bỏ trước khi phát. Capture tại client và receiver còn thiếu đủ chứng cứ cho 7 packet còn lại. Dữ kiện cho thấy tác động media do gói thiếu/đến muộn tại receiver, nhưng chưa xác định được điểm rơi trên mạng hay tại host. Cần đối chiếu hai đầu với cùng SSRC và kiểm tra UDP receive buffer cùng RF stats.

Báo cáo này **không gán 12/1.200 = 1% hoàn toàn là network loss** khi đã biết có gói đến muộn và còn thiếu chứng cứ hai phía.

## 15. Bài tập thực hành và đáp án

### Bài 1 — UDP header có sequence number không?

Một ứng dụng gửi 100 UDP datagram, receiver nhận 96. Có thể lấy trực tiếp UDP header để biết bốn datagram nào thiếu không?

**Đáp án:** không. UDP không có trường sequence number chung. Cần định danh của giao thức ứng dụng như RTP sequence, custom message ID, QUIC packet number trong điều kiện đọc được, hoặc capture hai đầu để đối chiếu.

### Bài 2 — Reordering hay loss?

Sender gửi RTP sequence 101, 102, 103; receiver thấy 101, 103, 102 trong thời hạn có thể sắp lại. Bạn nên báo gì?

**Đáp án:** có **reordering**, nhưng chưa có bằng chứng network loss vì cả ba gói đã đến. Nếu 102 quá hạn playout, có thể thêm **late discard** ở tầng ứng dụng; hai metric phải tách.

### Bài 3 — Jitter và RTT trung bình

Đường A có RTT đều 80 ms; đường B có RTT biến động 15, 100, 25, 120 ms. Có thể khẳng định đường A có jitter kém hơn vì RTT trung bình cao hơn đường B không?

**Đáp án:** không. Jitter liên quan **biến thiên trễ**, không chỉ mức trễ trung bình. Cũng không được lấy biến thiên RTT thay trực tiếp cho RTP interarrival jitter một chiều nếu khác phép đo.

### Bài 4 — Đổi clock rate RTP

RTCP báo RTP interarrival jitter là 900 đơn vị timestamp. Nếu đúng payload có clock rate 90.000 Hz, giá trị gần đúng theo mili giây?

**Đáp án:** `900 / 90000 = 0,01 s`, tức **10 ms**. Nếu payload có clock rate khác, phép đổi cũng khác; không giả định mọi RTP stream dùng 90 kHz.

### Bài 5 — QUIC lost packet có bằng stream mất dữ liệu?

QUIC client đánh dấu PN=201 bị mất, sau đó gửi PN=205 mang thông tin stream cần phục hồi và server xác nhận. HTTP/3 response hoàn tất.

**Đáp án:** không. QUIC có thể chuyển lại thông tin stream trong packet mang **packet number mới**; dữ liệu ứng dụng vẫn hoàn tất dù latency tăng. Phân biệt packet loss của QUIC với mất byte cuối cùng ở HTTP.

### Bài 6 — QUIC DATAGRAM có tự truyền lại?

Một packet chứa QUIC DATAGRAM frame mất. Có mặc định QUIC tự retransmit frame đó như STREAM data không?

**Đáp án:** **không**. QUIC DATAGRAM không được cung cấp retransmission tin cậy mặc định; ứng dụng có thể có cơ chế riêng nếu cần. ACK của packet không đảm bảo ứng dụng nhận DATAGRAM theo đúng deadline.

### Bài 7 — App báo loss nhưng host capture có gói

Receiver NIC capture thấy đủ packet tương ứng, nhưng UDP RcvbufErrors tăng, ứng dụng báo thiếu sequence. Bạn ưu tiên kiểm tra gì?

**Đáp án:** khả năng **drop tại socket/kernel** do receive buffer hoặc tiến trình không đọc kịp, cùng với chất lượng capture và CPU. Chưa có bằng chứng router làm mất gói.

### Bài 8 — Ping được, UDP app timeout

ICMP ping tới server thành công nhưng ứng dụng UDP/5000 timeout. Có đủ chứng minh UDP/5000 được mạng cho phép không?

**Đáp án:** không. ICMP Echo và UDP/5000 chịu chính sách và logic ứng dụng khác nhau. Kiểm tra đúng UDP message hợp lệ, server listener, firewall/NAT, log và packet capture của flow.

### Bài 9 — Đổi jitter buffer

Cuộc gọi có nhiều late discards; đồng nghiệp đề xuất tăng jitter buffer trên tất cả thiết bị. Có nên thực hiện ngay?

**Đáp án:** chưa. Cần đánh giá phân bố arrival delay, playout deadline, jitter, RTT, mất gói, CPU và yêu cầu latency. Buffer lớn hơn có thể giảm late discard nhưng tăng độ trễ hội thoại; nếu cần thử, canary có tiêu chí, giới hạn và rollback.

### Bài 10 — Packet lớn mất, nhỏ đi được

Ứng dụng gửi UDP 200 byte ổn nhưng datagram 2.000 byte lỗi qua tunnel. Bạn đặt giả thuyết nào trước?

**Đáp án:** kiểm tra **effective path MTU, IP fragmentation/reassembly, ICMP Fragmentation Needed hoặc Packet Too Big**, đồng thời lưu counter/drop ở tunnel/firewall. Không mặc định mọi UDP bị chặn.

## 16. Checklist khoanh vùng UDP và QUIC

- [ ] Đã ghi **đúng flow UDP, endpoint, IP:port, thời gian UTC, mạng/VLAN/VPN/NAT** và giao thức ứng dụng.
- [ ] Đã phân biệt **packet loss, reordering, duplicates, late arrival, jitter và application discard**.
- [ ] Không tìm sequence trong UDP header; dùng RTP/application IDs, QUIC metrics hoặc capture hai đầu.
- [ ] Khi đo RTP, đã xem **SSRC, sequence rollover, timestamp clock rate, RTCP và jitter buffer**.
- [ ] Đã ghi đơn vị jitter, tỷ lệ mất và mẫu số/chiều đo; không trộn RTP jitter với RTT variation hoặc iperf jitter.
- [ ] Đã hiểu QUIC có **ACK/loss recovery/streams**, còn QUIC DATAGRAM không mặc định retransmit.
- [ ] Đã phân biệt QUIC **packet number mới** khi phục hồi dữ liệu, không gọi đó là gửi lại packet số cũ.
- [ ] Đã xét mã hóa QUIC/SRTP và giới hạn pcap; ưu tiên qlog/receiver metrics khi cần.
- [ ] Đã đọc NIC/radio/queue/firewall/NAT/socket buffer và xem **mức tăng** counter trong khoảng sự cố.
- [ ] Đã kiểm tra packet lớn/MTU, fragmentation/reassembly và ICMP Error khi có dấu hiệu.
- [ ] Nếu cần định vị loss, đã đối chiếu capture sender/receiver, đồng hồ và packet capture drop stats.
- [ ] Đã chọn phép đo **ít tác động**, tránh test UDP liên tục trên production, bảo vệ dữ liệu nhạy cảm.
- [ ] Đã tách lỗi UDP transport khỏi lỗi DNS, IP routing, TLS/HTTP và backend.
- [ ] Kết luận nêu rõ bằng chứng và giới hạn, giữ cấu hình cũ/rollback nếu phải thay đổi.

**Kết luận bài học:** trong ứng dụng dùng UDP, việc một packet không tới, tới trễ, tới sai thứ tự hoặc bị ứng dụng bỏ đều có thể gây triệu chứng tương tự nhưng cần cách xử lý khác nhau. RTP cho phép quan sát sequence và jitter ở tầng media, còn QUIC bổ sung cơ chế xác nhận, phát hiện mất gói và phục hồi dữ liệu tin cậy trong packet mới. Để khoanh vùng có căn cứ, hãy đo **đúng receiver, đúng flow, đúng đơn vị và đúng khoảng thời gian**, đối chiếu gói tin với log/network counters, sau đó mới quyết định thay đổi buffer, QoS, NAT, MTU hay cấu hình ứng dụng.

