# Đo mất gói, jitter và tác động theo loại ứng dụng

Người dùng phản ánh cuộc họp video “đứng hình từng đợt”, trong khi một bài kiểm tra tốc độ tải xuống vẫn đạt vài trăm Mb/s. Kỹ sư chạy `ping` 10 lần, nhận đủ 10 replies, rồi kết luận mạng không có lỗi. Trong một ca khác, `mtr` hiển thị 60% “loss” ở một router trung gian nhưng hop đích không mất packet; nhóm vận hành lại chuẩn bị thay router đó. **Cả hai kết luận đều chưa đủ bằng chứng:** throughput, packet loss, jitter, latency, retransmission, tỷ lệ request lỗi và hành vi của mỗi ứng dụng là những góc nhìn khác nhau.

Bài học thuộc chương **Hiệu năng mạng** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là đo và giải thích **mất gói (packet loss)**, **độ biến thiên trễ (jitter/packet delay variation)** và **tác động theo loại ứng dụng**, đồng thời kết nối chúng với quy trình chẩn đoán từ DNS, IP/routing, TCP/UDP/QUIC, TLS tới HTTP và log ứng dụng. Ta sẽ xác định phạm vi và điểm đo, so sánh hai chiều truyền, thu packet/metric, khoanh ranh giới có vấn đề và **không thay đổi cấu hình theo phỏng đoán**.

> **Môi trường và an toàn:** mọi địa chỉ `192.0.2.10`, `198.51.100.20`, `203.0.113.10`, `2001:db8::/32` bên dưới chỉ dành cho tài liệu. Tên `voice.demo.example` hoặc `api.demo.example` là hostname ví dụ, không bảo đảm tồn tại. Chỉ thử trên endpoint và tuyến được cấp phép. Test tải/UDP có thể chiếm băng thông, làm gián đoạn lưu lượng sản xuất; ưu tiên đo thụ động và thử chủ động ở mức tải nhỏ với giới hạn lưu lượng, thời gian, điểm đến và sự chấp thuận thích hợp.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **packet loss**, **reordering**, **duplication**, **corruption**, **delay**, **RTT**, **one-way delay**, **jitter**, **throughput** và **application error rate**.
2. Tính tỷ lệ mất gói cho một cửa sổ có số packet gửi/nhận tương ứng, giải thích **cỡ mẫu, khoảng đo, sai số, directionality và loss bursts**.
3. Phân biệt **RTT variation trong ping** với **IP packet delay variation (IPDV/PDV)** và **RTP interarrival jitter**; tránh so trực tiếp các giá trị khác định nghĩa.
4. Thiết kế phép thử cho **đúng protocol, packet size, bitrate, direction, QoS class, interface, path, workload và thời điểm** của ứng dụng thực.
5. Sử dụng các công cụ thông dụng như `ping`, `mtr`/`traceroute`, `iperf3`, `tcpdump`, Wireshark/TShark, RTP/RTCP, WebRTC stats, TCP/QUIC metrics và log HTTP/gRPC theo quyền.
6. Giải thích ảnh hưởng của loss/jitter đến **VoIP/RTP, họp video, livestream, game thời gian thực, truyền file TCP, HTTP/API, gRPC streaming và QUIC**.
7. Phân biệt loss trên đường, thiếu ACK, local capture drops, ICMP rate limiting, TCP retransmission, bufferbloat, MTU/PMTUD và application stall.
8. Dựng timeline đối chứng giữa trải nghiệm người dùng và network/host/application metrics; biết khi nào dữ liệu chỉ hỗ trợ giả thuyết chứ chưa đủ khẳng định nguyên nhân.
9. Lập báo cáo có ranh giới vấn đề, mức tin cậy, chủ sở hữu và phép kiểm chứng sau điều chỉnh được phê duyệt.

## 2. Không có một con số “mạng tốt” cho mọi ứng dụng

Một đường truyền có throughput cao nhưng **jitter lớn** có thể vẫn tốt khi tải một file được đệm và xác nhận bằng TCP, nhưng làm giọng nói thời gian thực giật hoặc tăng độ trễ thoại. Một đường có loss 0,1% trong vài giờ có thể ít đáng chú ý với tải web, nhưng một **burst 15 gói liên tiếp** đúng lúc video call có thể gây đóng băng hình. Ngược lại, một router không trả lời ping đúng hạn có thể báo “loss” ở hop trung gian mà vẫn forward packet bình thường.

| Chỉ số | Đo cái gì? | Không tự chứng minh |
| --- | --- | --- |
| **Loss ratio** | Phần packet dự kiến không tới receiver trong cửa sổ/định nghĩa đo | Vị trí chính xác packet biến mất; app hỏng |
| **RTT** | Thời gian đi-về của một phép thử/ACK | One-way delay; server processing time |
| **Jitter/PDV** | Độ biến thiên **độ trễ packet** theo định nghĩa cụ thể | Trung bình latency; tỷ lệ packet mất |
| **Throughput/goodput** | Tốc độ chuyển bits/bytes hoặc dữ liệu hữu ích thành công | Realtime quality hay network không có queue |
| **Reordering** | Packet đến sai thứ tự gửi | Packet mất vĩnh viễn; ứng dụng nhất định lỗi |
| **TCP retransmissions** | Sender gửi lại TCP byte ranges | Segment gốc chắc chắn bị mất trên wire |
| **HTTP/gRPC error/latency** | Kết quả và thời gian của một giao dịch ứng dụng | Network là nguyên nhân duy nhất |
| **RTP/RTCP reports** | Nhận biết gap, jitter, fraction/cumulative loss theo RTP | Hoàn toàn giống loss trên IP link; end-to-end audio quality tuyệt đối |
| **WebRTC freeze/glitches** | Chất lượng tại media/application pipeline | Do packet loss, không phải decode/CPU/frame pacing |

**Nguyên tắc:** bắt đầu từ SLO/triệu chứng thật, sau đó lựa chọn metric phù hợp với loại ứng dụng. Không áp một ngưỡng jitter/loss cố định cho tất cả mạng, codecs, playback buffers hoặc thiết bị.

## 3. Thuật ngữ nền tảng: trễ, mất gói và tính liên tục

### 3.1. Packet loss

Một packet được coi là mất trong **phép đo đang xét** khi đã được sender gửi và **receiver không ghi nhận nó** trong giới hạn thời gian/cửa sổ đã định. Đây là định nghĩa cần gắn với:

- **Điểm gửi và điểm nhận:** app socket, NIC egress, router queue, capture tại WAN, receiver NIC hoặc app decoder có thể cho kết quả khác nhau.
- **Protocol:** ICMP Echo Reply, UDP datagram có sequence test, RTP packet sequence, TCP byte stream/ACK, QUIC packet numbers.
- **Chiều truyền:** client→server và server→client có thể đi những tuyến, chính sách và tải khác nhau.
- **Hạn chót:** packet tới **quá trễ** có thể được mạng nhận nhưng RTP jitter buffer/ứng dụng coi là không dùng được.
- **Khả năng quan sát:** packet không có trong pcap có thể do capture/filter/offload/dropped capture, không phải mất trên đường.

Mất packet có thể xảy ra do **queue overflow dưới congestion**, tín hiệu radio Wi-Fi yếu/interference, lỗi interface, firmware/driver, policing, policy drops, NAT/conntrack, ECMP path, PMTU hoặc thiết bị/OS không xử lý kịp. Không gán nguyên nhân chỉ từ con số loss%.

### 3.2. Latency và RTT

**One-way delay** từ A→B là khoảng thời gian một packet mất để đi từ điểm phát A đến điểm nhận B. Nó bao gồm propagation, serialization, queueing, processing và có thể một số delay scheduling do định nghĩa điểm đo. Khi đo bằng hai đồng hồ độc lập cần **đồng bộ thời gian và sai số clock**.

**Round-trip time (RTT)** là khoảng thời gian từ A phát probe/segment đến khi A nhận phản hồi tương ứng. `ping` thường đo ICMP Echo Request→Reply, không phải “thời gian request HTTP” và **không xác định delay một chiều** nếu tuyến hai chiều bất đối xứng.

Ví dụ một RTT 80 ms có thể gồm 20 ms chiều đi + 60 ms chiều về; **không tự chia đôi** thành 40 ms/chiều trong báo cáo chẩn đoán nếu chưa biết hai đường có đối xứng hay không.

### 3.3. Packet delay variation (jitter)

“Jitter” được dùng phổ biến nhưng có **nhiều cách định nghĩa**:

- **IPDV (IP Packet Delay Variation):** chênh lệch one-way delay giữa hai packet được chọn, chẳng hạn packet liên tiếp; có thể **âm, dương hoặc bằng 0** theo thứ tự lấy hiệu.
- **PDV:** biến thiên độ trễ so với một tham chiếu (chẳng hạn minimum delay quan sát được) tùy định nghĩa đo/chuẩn.
- **RTP interarrival jitter:** ước lượng trơn (smoothed) độ biến thiên thời gian đến so với timestamp gửi của các RTP packets, theo RFC 3550; có đơn vị **RTP timestamp ticks**, cần đổi sang giây/ms theo clock rate.
- **Ping RTT variation:** độ biến thiên của các RTT probe (range, stddev/mdev, interquartile range hoặc chênh liên tiếp); là một proxy về tính ổn định thời gian đi-về, **không tự là one-way/RTP jitter**.

Nếu hai dashboard đều ghi “jitter=12 ms” nhưng một đo **p95 RTT deviation** còn một đo **RTP RFC 3550**, không được so trực tiếp hay gộp thành một số SLA.

### 3.4. Reordering, duplication và corruption

- **Reordering:** packet số 103 đến trước packet 102; packet 102 có thể vẫn tới sau. Nếu đếm gap ngay khi thấy 103 rồi khẳng định mất 102, sẽ báo loss giả.
- **Duplication:** một packet được nhận hai lần, có thể do retransmission, path duplication hoặc capture hai lần; không được tính hai lần vào **unique packets delivered**.
- **Corruption:** dữ liệu không vượt được kiểm tra tính toàn vẹn tại layer nào đó; thường bị drop ở L2/IP/TCP/UDP/ứng dụng. Cần counters/checksum evidence, không suy từ một TCP checksum “incorrect” trên host capture do checksum offload.
- **Late arrival:** packet hợp lệ đến sau playback deadline; trong media, packet này có thể bị coi là **effective loss** bởi jitter buffer.

## 4. Toán học cơ bản: đo loss đúng mẫu

Với một luồng test có packet sequence duy nhất và cửa sổ kết thúc rõ:

\[
\text{Loss rate}=\frac{N_{\text{sent}}-N_{\text{unique received}}}{N_{\text{sent}}}\times100\%.
\]

Ví dụ gửi **10.000 UDP datagrams** được đánh sequence, receiver ghi nhận **9.930 sequence numbers duy nhất**, sau khi chờ đủ thời gian nhận gói trễ và loại duplicates:

\[
N_{\text{lost}}=10\,000-9\,930=70;\qquad
\text{Loss}=70/10\,000\times100\%=0{,}7\%.
\]

Đây là **loss của UDP probe từ sender tới receiver trong đúng cửa sổ đó**, không tự là loss chiều về, không tự là ICMP loss hay loss trên tất cả ứng dụng.

### 4.1. Vì sao không tính bằng số packet Wireshark thấy đơn giản?

Capture tại sender có thể bao gồm **retransmissions** hoặc packets trùng do interface/veth; capture receiver có thể thiếu packet vì dropped capture. Với TCP, “số TCP segments không có ở receiver” không tự tương đương packet loss: TCP retransmit cùng **byte sequence** trong segment có kích thước khác, TSO/GRO thay segment boundaries và ACK có thể xác nhận nhiều segments. Với UDP test, nên dùng **sequence field của tool/app** để tính unique datagrams.

### 4.2. 0/10 khác 0/10.000

Nếu chỉ ping 10 lần và nhận cả 10, tỷ lệ loss quan sát được là **0% trong 10 thử nghiệm**, không có nghĩa tỷ lệ loss thật luôn bằng 0. Nếu giả định các lần thử độc lập, giống phân phối Bernoulli, quy tắc ước lượng thô “rule of three” cho 0 failures là **cận trên một phía khoảng 95% \(\approx 3/n\)**:

| Số phép thử không mất | Cận trên ước lượng thô cho tỷ lệ loss một phía 95%, nếu độc lập |
| ---: | ---: |
| 10 | Khoảng 30% (xấp xỉ thô, kém chính xác ở n nhỏ) |
| 100 | Khoảng 3% |
| 1.000 | Khoảng 0,3% |
| 10.000 | Khoảng 0,03% |

Với n nhỏ nên dùng **khoảng tin cậy nhị thức chính xác** thay vì tin quy tắc gần đúng. Trong mạng thực, loss thường **có tương quan theo bursts**, các probe không độc lập; cận trên dựa giả định Bernoulli có thể gây hiểu lầm. Cách hữu ích hơn là thu đủ **thời gian và giờ cao điểm**, nêu rõ điều kiện và nhìn cả cấu trúc burst.

### 4.3. Phân biệt loss ratio với loss bursts

Hai luồng đều mất 10/1.000 packet (1%), nhưng:

```text
Luồng A:
  ... x ... x ... x ... x ... x ... (mười loss rải rác)

Luồng B:
  ... xxxxxxxxxx ...              (một burst 10 packet liên tiếp)
```

RTP audio với gói mỗi 20 ms sẽ mất **khoảng 200 ms dữ liệu liên tiếp** trong burst 10 packet (nếu mỗi packet đúng 20 ms payload và không có cơ chế phục hồi), thường cảm nhận nặng hơn 10 packet rải rác mà PLC/FEC che được một phần. **Số 200 ms là ví dụ**, không áp cho mọi codec/packetization interval. Cần báo **maximum consecutive loss**, burst durations và thời điểm so với ứng dụng, không chỉ average loss.

### 4.4. Sliding windows và percentiles

Loss 0,1% trên một ngày có thể che một cửa sổ 10 giây gần như không hoạt động. Báo cáo:

1. Tổng packets/samples, chiều, protocol, kích thước, tốc độ gửi.
2. Interval duration (ví dụ 1 giây/10 giây/1 phút), số lost theo **mỗi window**.
3. Số burst, burst length lớn nhất, p95/p99 interval loss nếu có đủ windows.
4. Tỷ lệ late/reordered/duplicate riêng.
5. Ứng dụng nào trùng đúng thời điểm (RTP jitter buffer discard, WebRTC freeze, TCP RTO, HTTP timeout).

**Percentile của tỷ lệ loss theo window** khác **tỷ lệ loss trung bình gộp packets**. Nếu các windows có số packet rất khác nhau, không tính mean không trọng số của window loss rồi gọi là total packet loss.

## 5. Jitter theo time series: ví dụ số học

### 5.1. One-way IPDV với các packet có send spacing đều

Giả sử sender phát 5 packet theo khoảng 20 ms, các one-way delays khi nhận đo được (đồng hồ đã được hiệu chuẩn trong ví dụ):

| Packet | Send time (ms) | Receive time (ms) | One-way delay (ms) |
| ---: | ---: | ---: | ---: |
| 1 | 0 | 40 | 40 |
| 2 | 20 | 62 | 42 |
| 3 | 40 | 78 | 38 |
| 4 | 60 | 109 | 49 |
| 5 | 80 | 123 | 43 |

Chênh **delay liên tiếp** \(d_i-d_{i-1}\) lần lượt là **+2, −4, +11, −6 ms**. Đây là chuỗi IPDV có dấu với cách chọn hai packet liên tiếp. Lấy trị tuyệt đối cho **2, 4, 11, 6 ms**; **trung bình trị tuyệt đối** là \((2+4+11+6)/4=5{,}75\) ms.

**Cần ghi rõ cách định nghĩa:** “mean absolute adjacent IPDV = 5,75 ms trong 5 packets mô phỏng” khác với “RTP interarrival jitter = 5,75 ms”, khác với sample stddev của delays và khác với p95 RTT. Mẫu 5 packet chỉ để học, không đủ thống kê production.

### 5.2. RTP interarrival jitter (theo RFC 3550)

RTP sử dụng timestamp của media clock và arrival time chuyển về cùng clock unit. Với hai packets \(i,j\), ký hiệu \(S\) là timestamp RTP tại sender, \(R\) là arrival timestamp tại receiver cùng đơn vị:

\[
D(i,j)=(R_j-R_i)-(S_j-S_i).
\]

Receiver cập nhật giá trị jitter ước lượng (bản tóm tắt dạng thuật toán trong RFC 3550):

\[
J\leftarrow J+\frac{|D(i-1,i)|-J}{16}.
\]

Đây là phép làm trơn sự khác biệt giữa các **interarrival spacing** và send-time spacing; **không phải trung bình số học đơn giản**. RTP jitter trong RTCP Receiver Report thường được ghi bằng **RTP timestamp units**, ví dụ với audio clock rate 48.000 Hz, một giá trị J=480 ticks tương ứng **10 ms** khi quy đổi \(480/48\,000\times 1000\). Codec/clock rate có thể khác; không luôn chia cho 48.000.

**Lưu ý quan trọng:** nếu packet mất, đảo thứ tự hoặc gửi không đều, thuật toán/receiver stats phải theo cách xử lý RTP hợp lệ; RTP timestamp không luôn bằng thời gian tường tuyệt đối. Không đọc trường jitter của RTCP bằng “ms” nếu chưa biết clock rate và định nghĩa tool.

### 5.3. Ping RTT variation không phải jitter RTP

Ví dụ 5 RTT ping: **20, 22, 19, 75, 21 ms**. Average RTT là \(157/5=31{,}4\) ms nhưng spike 75 ms là điều đáng chú ý. Range là \(75-19=56\) ms. Một số `ping` triển khai báo `mdev`/stddev của RTT với cách tính cụ thể; Windows thường chỉ cho min/max/avg trong summary, không có cùng trường mdev.

Các số này mô tả **RTT của ICMP probes**. Chúng không xác định chiều nào biến thiên và không phải RTP jitter của UDP media stream, đặc biệt nếu ICMP bị rate limit hoặc media được ưu tiên DSCP khác.

## 6. Cần đo theo chiều, theo điểm, theo thời gian

Một ứng dụng realtime có thể gửi media audio/video **uplink** từ client tới SFU/edge và nhận nhiều streams **downlink**. Wi-Fi uplink có contention, ISP downlink có shaper, hoặc route return bất đối xứng; một phép đo ping client→gateway không đủ mô tả.

```mermaid
flowchart LR
    C["Client / endpoint"] --> W["Wi-Fi / LAN"]
    W --> R["CPE / VPN / NAT"]
    R --> I["ISP / WAN"]
    I --> E["Edge / SFU / API"]
    E -. "Return path may differ" .-> I
    I -.-> R
    R -.-> W
    W -.-> C
```

| Điểm đo | Bạn biết chắc điều gì? | Không suy quá mức |
| --- | --- | --- |
| Client sender app log | App đã enqueue / gửi bao nhiêu messages (tùy API) | NIC chắc chắn đã đưa từng packet lên wire |
| Client NIC egress pcap | Packet có mặt ở điểm bắt trước/sau OS stack theo setup | Packet đã qua router tiếp theo |
| AP/router ingress | Thiết bị đó nhận frame/packet | ISP đã nhận |
| WAN egress NAT/VPN | Packet đã tới chặng WAN được quan sát | Remote endpoint thực đã nhận |
| Remote NIC ingress pcap | Packet đã tới server interface capture | Application đã đọc/giải mã đúng |
| Receiver app/RTP stats | App nhận usable media/messages theo định nghĩa | Phân biệt loss trên wire và late discard nếu không có chi tiết |
| Server response egress | Phản hồi đã được phát tại điểm đó | Client đã nhận phản hồi |

**Nguyên tắc khoanh vùng:** tìm điểm cuối **chắc chắn có packet** và điểm tiếp theo **không có packet sau khi đã xác minh filter/capture coverage**, thay vì gọi loss% ở một công cụ là root cause.

### 6.1. Thời gian phải cùng sự kiện

Ghi timestamp ISO 8601 có timezone và các mốc **call started, user hears glitch, RTP lost packets, jitter-buffer drops, Wi-Fi retries, interface queue drops, WAN utilization, TCP RTO, API error**. Cần đồng bộ clock để ghép các thiết bị. Nếu clocks lệch 2 giây, một spike 300 ms dễ bị ghép nhầm với event không liên quan.

### 6.2. Một snapshot tốt không chứng minh ngày hôm đó không mất gói

Nếu cuộc gọi lỗi lúc 09:05 nhưng `ping` được chạy lúc 11:00, kết quả 0 loss/100 pings chỉ áp cho **điều kiện lúc 11:00**, không phủ định sự cố 09:05. Đặt active probes có quyền theo khung giờ xảy ra lỗi hoặc tận dụng passive telemetry đã có: RTCP XR, WebRTC getStats, WAN queue counters, TCP/QUIC endpoint logs.

## 7. Thiết kế phép đo: bốn trục không thể bỏ

### 7.1. Chọn đúng protocol

- **ICMP ping:** tốt cho reachability/RTT probe và loss cơ bản, nhưng ICMP có thể bị firewall/rate limit, xử lý khác traffic ứng dụng.
- **UDP probes/iperf3 UDP:** hữu ích cho one-way UDP datagram loss/jitter tới server test, nhưng không mặc định dùng cùng QoS/path với RTP/QUIC.
- **RTP/RTCP/WebRTC metrics:** gần sát trải nghiệm thoại/hình; thể hiện jitter, lost packets, jitter buffer, concealed samples, freezes tùy API.
- **TCP transfer/metrics:** đo retransmissions, RTT, RTO, receive window, cwnd/goodput; TCP bù packet loss bằng retransmission nên app không nhất thiết thấy “packet lost”.
- **QUIC/HTTP/3:** recovery và ACK/loss ở transport QUIC được mã hóa; cần qlog/endpoint metrics, không dùng TCP retransmission filters.
- **HTTP/gRPC client metrics:** request/stream latency, deadlines, retry attempts, status; có thể lỗi do DNS/TLS/app, không phải packet loss.

### 7.2. Chọn packet size, send rate và payload pattern

Gói 64 byte được ping mỗi 1 giây **không đại diện** cho video UDP packets ~1.200 byte ở vài trăm packet/giây hoặc HTTP response lớn. Packet size ảnh hưởng serialization/PMTU, queue behavior, Wi-Fi airtime. Burstiness và bitrate cũng ảnh hưởng congestion: một luồng 2 Mbps gửi đều có thể khác một luồng đạt 2 Mbps trung bình nhưng phun bursts 20 Mbps.

Để so công bằng, ghi **IPv4/IPv6, size lớp nào (IP packet/UDP payload/RTP payload), DF/PMTU, DSCP/ECN, send interval/bitrate**, và overhead encapsulation (VPN/VXLAN) khi cần.

### 7.3. Chọn đúng đường truyền và endpoint

Đo tới router LAN kiểm một đoạn, không kiểm ISP/edge. Đo tới public test server ở region khác có thể đi qua đường không giống service thật. Nếu traffic qua split tunnel/proxy/VPN, **ICMP probe có thể bypass VPN** trong khi voice/app đi tunnel, hoặc ngược lại. Cần đọc source interface, route, DNS selected IP, NAT egress, proxy path, target region và ứng dụng có nhiều media relays hay không.

### 7.4. Chọn thời gian và cỡ mẫu

Một test 5 giây có thể bỏ qua periodic Wi-Fi power-save hoặc peak-hour queues. Một test hàng giờ có thể làm average che bursts. Thiết kế gồm **short windows** (1–10 s tùy cadence), **long trend** (5–60 phút tùy triệu chứng), so baseline vs incident, và lượng packets phù hợp. Không có ngưỡng thống kê tuyệt đối nếu chưa biết distribution, packet spacing và SLA.

## 8. Ping: cách đo hữu ích và giới hạn

### 8.1. Linux/macOS ví dụ read-only traffic nhỏ

```bash
# ICMP Echo đến endpoint lab được phép; 100 probes, cách 0.2 s
ping -c 100 -i 0.2 198.51.100.20

# Chọn IPv6 khi endpoint test được phép có IPv6 thật
ping -6 -c 100 -i 0.2 2001:db8::20

# Nếu route/source quan trọng: xem source/egress, không gửi packet
ip route get 198.51.100.20
ip -6 route get 2001:db8::20
```

Địa chỉ ví dụ chỉ là TEST-NET; hãy **thay bằng endpoint có quyền** trước khi chạy. Flag `-c` và `-i` là kiểu Linux thường dùng; macOS/BSD có khác biệt cú pháp và quyền đối với interval. Một số mạng hạn chế ICMP, nên **loss ICMP không đủ chứng minh media/app loss**. `ping` còn có thể bị lên lịch chậm bởi OS/VM, nhất là test interval quá ngắn.

### 8.2. Windows ví dụ

```powershell
# 50 probes ICMP Echo, chỉ khi có quyền với target
ping -n 50 198.51.100.20

# Kiểm IPv6 nếu endpoint test thật đã thay địa chỉ ví dụ
ping -6 -n 50 2001:db8::20

# TCP connect là phép thử riêng, không tự đo packet loss
Test-NetConnection api.demo.example -Port 443 -InformationLevel Detailed
```

Windows `ping -n` quy định số Echo Requests; summary thường hiển thị sent/received/lost và RTT min/max/average. `Test-NetConnection` thành công chỉ xác nhận TCP connect tại thời điểm đó, không cung cấp “loss rate TCP/443” và không chứng minh TLS/HTTP thành công.

### 8.3. Đọc đúng kết quả 100 probes

Giả định summary:

```text
100 packets transmitted, 98 received, 2% packet loss
rtt min/avg/max/mdev = 18.0/25.0/110.0/15.0 ms
```

Ta chỉ biết **2/100 Echo Replies không nhận trong phép thử đó** và RTT nhận được biến thiên. Không biết request Echo hay Echo Reply bị mất; cũng không biết peak 110 ms là do queue uplink hay downlink. ICMP rate limiting, host scheduling, middlebox hoặc remote ICMP control plane cũng có thể ảnh hưởng.

**Không đồng nhất `mdev=15 ms` với “RTP jitter=15 ms”**. Đó là metric variation của các RTT samples trong công cụ cụ thể.

### 8.4. Ping lớn có thể giúp phát hiện MTU nhưng cần kiểm

Nếu gói nhỏ tốt, gói lớn thất bại, nghĩ tới MTU/PMTUD, packet fragmentation policy hoặc tunnel overhead. Không phát payload lớn/DF aggressive vào production mà không có quyền. Các flag size/DF **khác giữa Linux/Windows/IPv4/IPv6**; trước khi dùng, xác minh payload và tổng IP packet size, ICMP Fragmentation Needed/IPv6 Packet Too Big và remote policy. **Packet loss lớn chỉ với một size** không tự là general congestion loss.

## 9. MTR, traceroute và bẫy ICMP rate limiting

`mtr`/`traceroute` gửi probes có TTL/Hop Limit được kiểm soát để nhận ICMP Time Exceeded từ routers. Các kết quả này cho biết **router trả lời control-plane probes như thế nào**, không nhất thiết forward data-plane ra sao.

### 9.1. Ví dụ trên Linux

```bash
# Report 100 rounds; cần mtr được cài và target được phép
mtr -r -c 100 198.51.100.20

# TCP SYN probes đến cổng dịch vụ, nếu bản mtr hỗ trợ
mtr --tcp -P 443 -r -c 100 198.51.100.20

# traceroute bằng ICMP hoặc TCP tùy phiên bản, không bảo đảm toàn hệ
traceroute -I 198.51.100.20
traceroute -T -p 443 198.51.100.20
```

`--tcp` hoặc `-T` kiểm phương thức khác ICMP/UDP, nhưng **TCP traceroute không thay thế thử ứng dụng thực** (TLS, HTTP, proxy routing). Với VPN/overlay, nhiều hops có thể ẩn hoặc phản hồi từ địa chỉ ngoài tunnel.

### 9.2. Khi hop 4 “loss 60%” nhưng đích 0%

```text
Hop 1:  0% loss   2 ms
Hop 2:  0% loss   5 ms
Hop 3: 60% loss  7 ms   <-- router rate-limits TTL-expired replies
Hop 4:  0% loss  9 ms
Dest:   0% loss 12 ms
```

**Không kết luận hop 3 drop 60% transit packets**: router có thể ưu tiên forwarding mà giới hạn ICMP TTL-expired trả về CPU; các hops sau và đích vẫn trả lời đủ probe. Nếu mất gói **bắt đầu từ hop 3 và tiếp tục qua các hops kế tiếp/đích** trong cùng test, đó mới là dấu hiệu cần điều tra đoạn đó, vẫn phải xét load balancing/return paths, ICMP priorities và packet sampling.

### 9.3. ICMP loss đích cũng cần đối chứng

Nếu đích ping loss 10% nhưng ứng dụng UDP/TCP thực và logs không có loss/timeout, có thể target rate-limit ICMP Echo. Ngược lại TCP retransmission tăng cùng lúc RTP jitter buffer discard có thể cho thấy vấn đề đa protocol. Dùng **nhiều nguồn độc lập**: app metric, server capture, interface counters, active probes đến endpoints được phép.

## 10. iPerf3 UDP: loss, jitter và giới hạn phép thử

`iperf3` có thể gửi UDP datagrams có thông tin sequence/timing để receiver báo **lost/total datagrams** và **jitter** theo cơ chế của công cụ. **UDP test chủ động có thể tạo congestion**; không chạy trực tiếp mức cao trên đường sản xuất nếu chưa có quyền và traffic budget.

### 10.1. Thiết lập trong lab

Trên máy server được cấp quyền (port mặc định iperf3 là TCP/UDP 5201 theo mode):

```bash
# Chỉ trong lab / máy chủ test được quản trị cho phép
iperf3 -s -p 5201
```

Trên client:

```bash
# Gửi UDP 2 Mbit/s trong 20 giây, payload 1200 bytes
iperf3 -c 198.51.100.20 -u -b 2M -l 1200 -t 20 -i 1 -p 5201

# Báo JSON nếu muốn thu số liệu tự động trong phạm vi test được phép
iperf3 -c 198.51.100.20 -u -b 2M -l 1200 -t 20 -i 1 -J

# Đảo chiều data (server gửi UDP tới client), chỉ khi đã kiểm firewall/route
iperf3 -c 198.51.100.20 -u -b 2M -l 1200 -t 20 -R
```

Địa chỉ trên là tài liệu, phải thay server lab thật; server/client version và feature support có thể ảnh hưởng output. Một phiên `iperf3` có **control connection TCP** để điều phối test, dù data stream dùng UDP. Nếu firewall chặn TCP control hoặc UDP data/reverse, kết quả có thể không đại diện như mong muốn.

### 10.2. Đọc sender khác receiver

Sender ghi “đã gửi N datagrams” không đồng nghĩa receiver nhận N. Dữ liệu loss/jitter thường cần xem **receiver report**, không chỉ sender throughput. Ví dụ báo cáo giả định:

```text
Receiver:
  Transfer 4.8 MBytes
  Bitrate 2.0 Mbits/sec
  Jitter 6.3 ms
  Lost/Total Datagrams 45/4200 (1.1%)
```

**Không tự tin tính loss 1,1% này giống loss RTP/QUIC:** nó là loss của **iperf3 UDP test** tại data rate/packet size/đường đi/giờ đo đó. Một bitrate 2 Mbps có thể không tạo queue như video 12 Mbps hoặc nhiều clients đồng thời; **không nên tăng `-b` cho đến khi link nghẽn** trên production chỉ để tìm điểm đứt.

### 10.3. Từng bước tăng tải để tránh gây sự cố

Trong lab hoặc maintenance window có quyền, thử lần lượt một số mức **dưới traffic budget đã thống nhất**, mỗi mức có warmup, duration, receiver loss/jitter và utilization counters. Ví dụ 0,5→1→2 Mbps trên một link lab đủ rộng. Nếu metrics xấu nhanh theo rate, nghi queue/congestion/shaping; nhưng test đang thay workload, cần phân biệt với tải thực tế, Wi-Fi interference và CPU saturation.

**Không chạy `iperf3 -P` nhiều streams hoặc `-b 0` không giới hạn** trên production thiếu phê duyệt; một test bandwidth có thể chính là nguồn gây packet loss và jitter cho người khác.

### 10.4. UDP reverse không hẳn là đường đi đảo hoàn toàn

`-R` đổi hướng **data stream** giữa server và client, nhưng route, NAT mapping, DSCP, firewall state và network load có thể khác; cần biết phép thử đang đo **server→client** ở interface nào. Nếu server behind NAT, reverse UDP có thể bị chặn vì return mapping/policy chứ không phải physical loss. Ghi rõ ACL và pcap hai phía khi test không nhận packet.

## 11. TCP tải dữ liệu: không quan sát loss như UDP media

TCP chuyển **byte stream đáng tin cậy theo thứ tự** bằng ACK, retransmission, congestion control và receive window. Ứng dụng tải file có thể hoàn tất toàn bộ nội dung dù mạng làm rơi một số TCP segments, nhưng mất gói tăng **RTT-effective, RTO, recovery, congestion window reduction và completion time**.

### 11.1. Vì sao tốc độ không đủ kết luận không loss?

Giả sử đường 1 Gbit/s, một TCP flow vẫn đạt 200 Mbit/s nhưng retransmission tăng; đó có thể là congestion, loss wireless hoặc endpoint receive window limitation. Ngược lại một TCP flow chỉ đạt 40 Mbit/s trên đường 1 Gbit/s **không chắc do packet loss**: có thể server disk, CPU, application pacing, RTT/cwnd, single-stream limits, TLS proxy, rate limiting hoặc path MTU.

### 11.2. Lệnh Linux chỉ đọc

```bash
# Đọc TCP sockets và stack metrics (tùy kernel)
ss -tin

# Các TCP counters, chỉ là chỉ báo tổng thể
netstat -s -t 2>/dev/null

# NIC counters: drops/errors/overruns, theo thiết bị/driver
ip -s link show

# Đọc queue discipline stats nếu có quyền, không sửa
tc -s qdisc show dev eth0
```

**Lưu ý:** `netstat -s -t` có thể có khác biệt options và `netstat` có thể chưa cài; `nstat` hoặc `/proc/net/netstat` là nguồn khác nếu được phép, nhưng chỉ đọc đúng nền tảng. Aggregate kernel counters cho **tất cả flows** không chứng minh connection cụ thể bị mất gói; ghép `ss` theo socket, pcap TCP stream và thời điểm ứng dụng lỗi.

### 11.3. TCP reordering và retransmission trong Wireshark

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.analysis.ack_rtt
```

Đây là **heuristics dựa trên capture**, không phải log chắc chắn packet bị drop tại thiết bị nào. TCP sender retransmit có thể do data mất hoặc ACK chiều về mất; **server capture + client capture** có thể phân biệt. TCP ACK của request bytes cũng không chứng minh ứng dụng đã gửi HTTP response.

## 12. RTP/RTCP: đo gần với chất lượng thoại/video

Giao thức **RTP** thường chở media real-time qua UDP; **RTCP** hỗ trợ receiver reports và điều khiển/feedback tùy profile. Một RTP packet thường có **sequence number, timestamp, SSRC** dùng để theo dõi đúng media stream, nhưng RTP có thể được **SRTP mã hóa payload** và media có thể đi qua relay/SFU.

### 12.1. Tối thiểu cần ghi theo stream

| Field/metric | Ý nghĩa |
| --- | --- |
| **SSRC** | Nhận diện RTP source trong phạm vi session |
| **RTP sequence number** | Xác định unique packets, gaps, reorder và duplicates |
| **RTP timestamp** | Thời gian media theo clock rate, không luôn là wall clock |
| **Arrival timestamp** | Thời điểm receiver nhận packet, gắn với clock |
| **RTCP fraction lost/cumulative lost** | Receiver-reported loss theo reporting intervals/sequence tracking |
| **RTCP interarrival jitter** | Ước lượng biến thiên arrival spacing, theo timestamp units |
| **Jitter-buffer delay/discard** | Độ trễ đệm và packet bị loại do tới muộn |
| **Concealed samples / PLC / FEC recovered** | Media được che/phục hồi ở decoder |
| **Audio interruption/video freezes** | Trải nghiệm đầu ra sau decoder/render |

**Receiver report** là đo từ quan điểm receiver; nếu report chưa tới sender do RTCP bị chặn hoặc sampling, một dashboard sender có thể thiếu số liệu. Không coi “loss=0” ở sender là media receiver không có lost/late frames.

### 12.2. Jitter buffer: đổi delay để đổi mức mất hiệu dụng

```mermaid
flowchart LR
    A["RTP packets đến không đều"] --> B["Jitter buffer"]
    B --> C["Decoder / playback"]
    B --> D["Packets too late → discard"]
    C --> E["Audio/video output"]
    D --> F["PLC/FEC/quality degradation"]
```

Jitter buffer lưu gói đến sớm/đúng giờ để đưa frames vào decoder với timing ổn định. Nếu tăng buffer, ứng dụng có thể che jitter tốt hơn nhưng làm **tăng playback latency**; buffer thấp giảm delay nhưng dễ bỏ packets đến muộn. Ứng dụng thường điều chỉnh buffer theo điều kiện; “jitter=20 ms” chưa đủ suy có nghe rõ hay không nếu không biết packetization, codec, FEC/PLC và buffering.

### 12.3. Late discard khác network loss

Ví dụ gửi 1.000 RTP packets, receiver NIC nhận 995 nhưng 25 đến sau deadline decoder; **IP-level missing=5** (0,5%), còn **usable media packets chỉ 970** nếu toàn bộ 25 bị discard riêng và không có recovery, tức 30 không dùng (3%). Trong thực tế phải kiểm accounting tránh đếm chồng (một packet lost không đồng thời là late arrived) và FEC/PLC có thể phục hồi cảm nhận dù packets mất; vì vậy **loss và chất lượng đầu ra không cùng định nghĩa**.

## 13. WebRTC: sender, receiver, transport và media stats

WebRTC browsers/SDKs thường có stats theo **RTP inbound/outbound, remote-inbound, candidate pair, jitter buffer, frames decoded/frozen và RTT**. Tên field, semantics và availability phụ thuộc WebRTC API/implementation; cần biết ứng dụng thu ở **local endpoint hay SFU/remote**.

### 13.1. Các nhóm metric nên tìm

- **Outbound RTP:** packetsSent, bytesSent, framesEncoded, qualityLimitationReason, retransmissions/FEC tùy implementation.
- **Inbound RTP:** packetsReceived, packetsLost, jitter, jitterBufferDelay, jitterBufferEmittedCount, framesDecoded, freezeCount/totalFreezesDuration hoặc video freeze metrics (nếu có).
- **Remote inbound RTP:** receiver reports về stream mà local endpoint đã gửi (cần phân biệt remote estimate và local counters).
- **Transport/candidate pair:** currentRoundTripTime, availableOutgoingBitrate, local/remote candidate addresses/relay path khi được phép.
- **Media processing:** decode time, CPU usage, frame drops, audio concealed samples; không gán mọi freeze cho network.

Một browser có inbound `jitter=0.020` giây theo WebRTC stats là **20 ms** nếu field dùng đơn vị giây theo spec/implementation; **RTCP jitter field theo ticks** có đơn vị khác. Luôn đọc API/schema/version và thời gian lấy mẫu.

### 13.2. Khi video freezes nhưng RTP packet loss thấp

Có thể do **CPU decode overload, encoder bitrate changes, keyframe request/delay, WebRTC jitter buffer starvation hoặc render scheduling**, không chỉ packet loss. So packetsLost/jitter/jitterBufferDelay/frameDecode/droppedFrames và app logs trong **cùng 5–10 giây xảy ra freeze**. Nếu loss bắt đầu ở receiver cùng lúc Wi-Fi retries và WAN queue drops tăng, có bằng chứng network mạnh hơn.

## 14. VoIP/thoại tương tác: jitter có thể quan trọng hơn throughput

Một cuộc gọi âm thanh có bitrate thấp, nhưng các packets media phải đến **đúng hạn**. Với payload audio tương ứng 20 ms mỗi RTP packet trong ví dụ, nếu packet liên tiếp đến cách nhau 20, 20, 60, 5, 15 ms thay vì ổn định, jitter buffer phải điều chỉnh; một số packet tới muộn sẽ bị bỏ dù không mất trên IP network.

### 14.1. Các dấu hiệu và nguyên nhân cần tách

| Người dùng nghe thấy | Chỉ số nên kiểm | Những giả thuyết cạnh tranh |
| --- | --- | --- |
| Âm thanh vỡ, mất âm tiết | RTP lost/late, concealed samples, PLC, packet-loss bursts | Uplink radio, congested WAN, codec/encoder, CPU |
| Tiếng nói bị kéo dài/khựng | Interarrival jitter, jitterBufferDelay, late discard | Queueing, Wi-Fi power-save, DSP scheduling |
| Nói chuyện bị đè lên nhau | One-way audio latency, jitter-buffer latency | WAN distance, VPN, buffer quá lớn, app audio pipeline |
| Chỉ một phía không nghe | Media RTP directions, ICE path, NAT, firewall | One-way UDP blocked, microphone/device state |
| Mic/cam chập chờn khi roam Wi-Fi | AP reassociation, RSSI/SNR, retransmit, RTP gaps | L2 roaming, DHCP/route changes, endpoint CPU |

Một **mức jitter buffer lớn** có thể giúp giữ âm thanh mượt hơn nhưng tăng **mouth-to-ear delay**. Không có cách xử lý duy nhất “tăng jitter buffer” luôn đúng: nhiều cuộc gọi ưu tiên tương tác độ trễ thấp, một số media có thể chấp nhận delay hơn.

### 14.2. One-way audio không nhất thiết là loss

Nếu client→server RTP đầy đủ nhưng server→client không tới, kiểm return UDP mapping, firewall direction, SFU relay, Wi-Fi downlink và receiver stats. Nếu cả hai RTP directions đến receiver NIC nhưng một bên không phát tiếng, cần kiểm microphone/speaker, audio pipeline, codec negotiation, permissions và app logs. **Không khẳng định network loss chỉ từ biểu hiện một chiều không nghe**.

## 15. Video call/họp trực tuyến: packet loss, bitrate và frame dependencies

Video có các frame phụ thuộc lẫn nhau. Mất packet ở một **keyframe hoặc frame quan trọng** có thể ảnh hưởng nhiều frames theo sau, trong khi mất packet ở frame có khả năng conceal tốt có thể ít rõ rệt. Các ứng dụng có thể dùng retransmission, FEC, NACK/PLI, thay đổi bitrate và resolution để thích nghi.

### 15.1. Cần phân biệt transport loss với visual freeze

```mermaid
flowchart LR
    U["UDP/RTP path: loss/jitter/RTT"] --> B["Jitter/reorder buffer"]
    B --> D["Video decoder"]
    D --> R["Renderer"]
    U --> Q["Congestion controller / bitrate adaptation"]
    Q --> E["Encoder settings"]
    E --> U
    D --> F["Freeze / dropped frames metrics"]
    R --> F
```

Một freeze có thể do mất RTP packets, jitter-buffer underflow, chờ keyframe, decoder CPU overload, video frame timing hoặc trình duyệt render bị chặn. Hãy so cùng **time window** giữa packetsLost, jitter, RTT, NACK/PLI, framesDecoded, freeze duration, CPU/GPU và bitrate.

### 15.2. NACK/FEC có thể che packet loss nhưng tăng delay

Nếu retransmission/NACK lấy lại packet trước deadline, người dùng có thể không thấy hình vỡ, đổi lại thêm thời gian chờ. Nếu packet đến quá muộn, retransmission **vẫn có thể là byte hợp lệ trên mạng** nhưng không hữu ích cho frame đã bỏ. FEC giúp khôi phục một số loss patterns nhưng tăng overhead; không mặc định rằng “1% loss” luôn gây “1% frames mất”.

### 15.3. SFU và đường đi qua nhiều relay

Trong hội nghị nhóm, client có thể gửi một upstream stream tới SFU và nhận nhiều downstream streams từ các participants. “Uplink tốt” không đảm bảo mọi downlink tốt; SFU có thể chọn simulcast/SVC layer khác theo bandwidth estimate. So per-SSRC/stats từng chiều và đúng SFU region/relay, không gộp tất cả participants thành một “jitter tổng”.

## 16. Livestream, HLS/DASH và video playback có buffer

Video **được đệm** có đặc tính khác với gọi video thời gian thực. Với streaming theo segments (HLS/DASH), player có thể tải segments bằng HTTPS/TCP hoặc QUIC, sử dụng Adaptive Bitrate (ABR), lưu trước vài giây tới hàng chục giây tùy thiết kế.

| Tình huống | Điều người xem thấy | Ý nghĩa của loss/jitter |
| --- | --- | --- |
| Loss nhỏ nhưng throughput vẫn lớn hơn bitrate video | Thường xem bình thường do buffer và TCP/QUIC recovery | Không đồng nghĩa không có loss |
| Queue spikes, segment download p95 tăng | Player có thể giảm độ phân giải | Network latency/throughput variation, server/CDN cũng có thể liên quan |
| Bursts dài gây buffer depletion | Rebuffer/spinner/đứng hình | Cần xem segment download time, buffer length, ABR |
| CDN 5xx hoặc auth token expire | Playback error dù packet loss thấp | HTTP/CDN/app cause |
| Live low-latency mode buffer ngắn | Nhạy hơn với jitter/loss | Tradeoff low latency vs resilience |

**Không mặc định mọi video stream dùng RTP/UDP**: WebRTC call, RTP multicast, HLS/DASH over HTTP và low-latency live protocols có cơ chế khác nhau. Đọc protocol thực, endpoint/CDN, buffering level và QoE metrics như rebuffer ratio, dropped frames, bitrate switches.

### 16.1. Một ví dụ cùng 1% loss nhưng tác động khác

- Một file video VOD được HTTP tải xong trước lúc playback: TCP recovery che packet loss, người xem không thấy lỗi.
- Một livestream độ trễ thấp với buffer 300 ms: burst loss/reordering kéo dài 500 ms có thể làm lỡ deadline nhiều video frames.
- Một video call đang gửi video RTP: mất packet đúng keyframe và PLI chậm có thể gây freeze lớn hơn 500 ms.

Các giá trị buffer và duration ở trên chỉ minh họa, không là SLO khuyến nghị chung.

## 17. Game thời gian thực và điều khiển từ xa

Nhiều game action hoặc hệ thống điều khiển real-time dùng UDP hoặc transport riêng với state updates, input commands, prediction/interpolation và deadlines. **Packet đến trễ** có thể kém hữu ích gần như packet mất vì trạng thái trò chơi đã chuyển tiếp.

### 17.1. Một flow có thể bỏ update cũ mà vẫn đúng thiết kế

Ví dụ sender gửi sequence updates 101,102,103,104 mỗi 16 ms; receiver nhận 101,103,104 rồi 102 đến sau 104. Game có thể **bỏ update 102 đã lỗi thời** thay vì đợi và làm mọi người thấy lag; đây là application-level discard do reordering, không nhất thiết “packet 102 mất khỏi mạng”.

Những metrics có ích:

- RTT đến game server, **p95/p99 variation** và spikes, không chỉ mean.
- UDP packet sequence gaps, late/reordered/discarded updates.
- Input-to-action latency, frame time/CPU/GPU scheduling và server tick rate.
- Connection region, server load, queueing/Wi-Fi airtime, VPN/route selection.
- Voice chat (nếu trong game) **có thể dùng transport/relay khác** gameplay traffic.

**Tác động của jitter:** làm client interpolation buffer khó giữ mượt; tăng buffer có thể giảm giật nhưng tăng input latency. Không dùng loss ping tới gateway làm proxy chắc chắn cho UDP game traffic tới server region khác.

## 18. TCP tải file, backup và đồng bộ dữ liệu

Đối với dữ liệu có thể chờ và retransmit, **completion time và integrity** thường quan trọng hơn việc mọi packet đến đúng lần đầu. TCP hoặc QUIC reliable streams có thể đảm bảo byte-level delivery nếu transfer thành công, nhưng loss kéo dài làm throughput giảm hoặc session timeout.

### 18.1. Vì sao cùng loss% mà throughput khác

TCP throughput chịu ảnh hưởng **RTT, congestion-control algorithm, path capacity, receive window, pacing, number of flows, loss pattern** và khả năng ứng dụng đọc/ghi. Loss theo burst kèm RTO có thể làm flow dừng lâu; loss lẻ tẻ với SACK/modern recovery có thể được khắc phục nhanh hơn.

Tránh suy một công thức đơn giản “1% loss → throughput còn X Mbps” mà không biết TCP variant, RTT, bottleneck bandwidth, queueing và sender/receiver windows. Những công thức lý thuyết throughput TCP với xác suất loss chỉ là **mô hình có giả định**, không thể dùng làm số đo năng lực link thực.

### 18.2. Phép kiểm công bằng

Ghi file size, transfer duration, byte-level success/hash, TCP retransmission/cwnd/RTT, server disk I/O, CPU, flow count, TLS overhead và rate limits. Một ứng dụng backup có thể **bị giới hạn bởi ổ đĩa** dù mạng ổn, hoặc đạt throughput cao bằng nhiều flows nhưng gây queueing/jitter cho VoIP trên cùng link.

## 19. HTTP/API ngắn, DNS/TLS và độ nhạy theo deadline

API giao dịch thường truyền ít bytes nhưng yêu cầu hoàn thành dưới một **deadline**, ví dụ một request có timeout client 500 ms (chỉ là ví dụ). Một burst packet loss trong TCP SYN, TLS handshake hoặc segment chứa request/response nhỏ có thể khiến TCP/QUIC recovery chiếm tỷ trọng lớn trong request latency.

### 19.1. Tách các pha của một giao dịch

```text
DNS name resolution
  → TCP SYN/SYN-ACK/ACK (hoặc QUIC handshake)
  → TLS handshake (nếu có)
  → HTTP request bytes
  → server queue / application processing
  → HTTP response bytes
  → client decode / business result
```

Nếu TCP SYN bị drop rồi retransmit, client thấy **connect time tăng**. Nếu TCP established nhanh nhưng HTTP response chậm do DB, không được gọi đó là “network RTT 1 giây”. Nếu HTTP đã trả 503 từ gateway với request ID, phải xem proxy/backend, không suy từ ICMP jitter.

### 19.2. Lệnh curl giới hạn thời gian

```bash
# GET an toàn trên endpoint được cấp phép; hostname chỉ minh họa
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} code=%{http_code} ver=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

Các giá trị `time_*` là **mốc tích lũy từ đầu transfer**. Không cộng chúng thành total, và đừng lấy `time_starttransfer - time_connect` làm server processing nếu có TLS, proxy hoặc queue. Với connection reuse, DNS/TCP/TLS phases có thể bị bỏ qua/0. `http_code=000` thường là **chưa nhận HTTP status**, cần đọc curl exit code và stderr.

### 19.3. p99 latency và loss bursts

Một API có 99% requests 50 ms, 1% requests 2 s sẽ có average không quá nổi bật nhưng **tail latency** gây trải nghiệm xấu. Tính p95/p99 theo **đủ số requests trong cùng thời gian/route/method**, lưu sample count và semantics. Một p99 trên 20 requests gần như không ổn định về mặt thống kê; cần đủ số sự kiện và so baseline, không chỉ nhìn một điểm dashboard.

## 20. gRPC unary vs streaming

**gRPC unary** có một request/response logic, thường chạy HTTP/2/TCP. **gRPC streaming** có thể giữ một HTTP/2 stream nhiều phút/giờ, nhạy với packet loss/flow-control stalls, proxy idle timeout và deadline.

| Tình huống | Gợi ý chẩn đoán |
| --- | --- |
| Unary p99 tăng, connect/tls tốt | App handler, upstream retries, TCP retransmission, queue |
| Streaming chập chờn nhưng unary mới khỏe | Long-lived TCP state/conntrack/proxy idle timeout, HTTP/2 stream flow control |
| HTTP/2 `:status=200` nhưng RPC fail | Xem **`grpc-status`** trailers và deadline/cancel |
| Client retry sau deadline | Kiểm idempotency và retry count, không kết luận “mạng không gửi ACK” |
| Một stream chậm, streams khác trong same TCP connection cũng chậm | TCP-level loss/head-of-line có thể ảnh hưởng connection |
| Một stream HTTP/2 bị `RST_STREAM`, others khỏe | Stream-level cancellation/error, không tự là TCP RST |

**Không lấy TCP ACK làm xác nhận RPC thành công**. Ghép request ID/trace ID, gRPC method/status/deadline, HTTP/2 stream ID, TCP socket/source và metrics hai phía. Với server stream, phải tách **latency message đầu, khoảng cách giữa messages và completion status**.

### 20.1. Retries có thể tăng tải dưới packet loss

Khi một số RPC timeout, clients có thể retry, tăng concurrent requests, đẩy queue và gây thêm latency/loss. Nếu không có idempotency hoặc retry budget, việc “tăng retry” có thể làm tình hình xấu hơn hoặc tạo side effects. Trước khi đổi retry policy, xác định upstream error, request IDs, attempt count và impact on bottleneck.

## 21. QUIC/HTTP/3: loss recovery khác TCP

QUIC chạy trên UDP, có cơ chế ACK/loss/PTO và congestion control, trong khi HTTP/3 streams có thể hoạt động song song. QUIC có thể tránh **transport-level head-of-line blocking giữa streams** do TCP byte-stream ordering, nhưng **không loại bỏ ảnh hưởng congestion/loss lên bandwidth, RTT hoặc ứng dụng**.

### 21.1. Không suy QUIC loss từ TCP filters

`tcp.analysis.retransmission` và `tcp.stream` không áp dụng cho QUIC/UDP. Nội dung ACK frames, packet numbers và HTTP/3 streams của 1-RTT QUIC được bảo vệ; pcap thụ động thường chỉ thấy IP/UDP, QUIC header metadata trong giới hạn và packet timings/sizes. Muốn biết packet lost/ACK/PTO, dùng **qlog hoặc QUIC endpoint metrics** và đối chiếu UDP packet capture ở các chặng.

### 21.2. Packet loss không tự bằng HTTP/3 request failure

Một QUIC connection có thể phục hồi packet loss ở transport và request vẫn thành công với latency tăng; video/audio trên WebTransport hoặc ứng dụng realtime khác có thể chọn delivery semantics/expiry khác. Với HTTP/3, xác nhận **actual HTTP version** và endpoint logs, tránh trường hợp browser fallback HTTP/2/TCP nhưng dashboard gán nhãn “QUIC khỏe”.

### 21.3. UDP/QUIC NAT rebinding và PMTU

UDP source port có thể đổi khi NAT mapping thay; QUIC hỗ trợ connection migration/rebinding trong những điều kiện nhất định, nhưng path validation/policy có thể gây delay hoặc thất bại. Một số VPN/tunnel có MTU nhỏ và chặn ICMP Packet Too Big; request nhỏ khỏe, response lớn fail không nhất thiết vì packet loss ngẫu nhiên. Kiểm UDP source/dest tuples trước/sau, path changes, qlog, ICMP, tunnel overhead và server.

## 22. QoS, DSCP, ECN, policing và hàng đợi

### 22.1. DSCP không là cam kết end-to-end

DSCP là trường đánh dấu lớp dịch vụ trong IP header. Thiết bị có thể dùng nó để phân loại queue, ưu tiên hoặc shaping; middleboxes/ISP/VPN có thể **remark, bleach, tunnel-map hoặc bỏ qua** DSCP. Vì vậy “client set DSCP EF” không chứng minh tất cả hops ưu tiên voice. Cần so **DSCP tại client NIC, router ingress/egress và WAN/tunnel**, đọc thiết kế QoS/class-map và counter thực.

### 22.2. Policing, shaping và bufferbloat khác nhau

| Cơ chế | Đặc trưng | Chỉ số nên đối chiếu |
| --- | --- | --- |
| **Policing** | Drop/remark traffic vượt policy rate/burst | Class drops/violations, rate, matched DSCP |
| **Shaping** | Hoãn packets trong queue để đạt tốc độ mục tiêu | Queue depth/delay, backlog, shaper rate |
| **Tail drop/queue overflow** | Queue đầy làm rơi packets | Interface/qdisc drop counters, burst utilization |
| **AQM (ví dụ CoDel/PIE)** | Chủ động drop/mark để kiểm soát queue delay | ECN marks/drops, latency trends, qdisc config |
| **ECN** | Các packets ECN-capable có thể được đánh dấu congestion thay vì drop | IP ECN bits, TCP/QUIC endpoint ECN counters |
| **Priority scheduling** | Một traffic class được phục vụ ưu tiên hơn | Class-based queue/drops, fairness và starvation |

**Bufferbloat:** khi một queue quá dài, latency và jitter tăng mạnh **ngay cả khi loss thấp**, nhất là dưới tải upload/download. Nếu ping idle 10 ms nhưng ping khi upload bão hòa thành 300 ms, nghi queueing/host/CPE shaping, nhưng cần kiểm đường/traffic class và endpoint scheduling trước khi quy trách nhiệm cho router.

### 22.3. Đo RTT dưới tải: tách tác động test

Trong lab có quyền, giữ một low-rate RTT probe đồng thời tăng load có kiểm soát. Ghi baseline idle, RTT p50/p95/p99 dưới load, packet loss, queue depth, utilization và TCP throughput. **Không làm bão hòa đường của tổ chức chỉ để xem jitter**; đo bằng traffic đã có hoặc môi trường staging là ưu tiên.

## 23. Wi-Fi: RSSI khỏe vẫn có thể nhiều retries và jitter

Wi-Fi sử dụng môi trường vô tuyến chia sẻ, contention, airtime, retransmissions ở 802.11 MAC layer, roaming và power-save. Một client có RSSI tốt vẫn có **channel congestion, hidden nodes, interference, low MCS/rate adaptation, roaming hoặc AP buffer queues** làm delay variation tăng.

### 23.1. Thu các nhóm metric cùng cửa sổ

- RSSI/SNR và **thay đổi theo thời gian** khi glitch, không chỉ một screenshot.
- Channel/band/width, channel utilization, airtime occupancy, AP/client count.
- Retries, failed frames, PHY rate/MCS, roaming/reassociation events.
- Wi-Fi driver/OS power saving, latency/packet scheduling.
- AP uplink counters, VLAN/tunnel route, wired WAN utilization.
- RTP/WebRTC/audio concealment và timestamps của người dùng.

**802.11 MAC retransmission** khác **TCP retransmission** và khác **RTP packet loss**. Một Wi-Fi frame có thể được phát lại ở L2 thành công, làm IP packet tới trễ nhưng không mất ở layer IP; RTP có thể bỏ muộn. Cần đọc từng lớp trước khi gọi “packet loss 10%”.

### 23.2. So có dây và không dây đúng cách

Thử cùng laptop/site/remote endpoint qua Ethernet **được cấp phép**, cùng protocol, bitrate, IP family, time window hoặc so song song nếu phù hợp. Nếu Wi-Fi lỗi còn Ethernet tốt, có bằng chứng nghi đoạn vô tuyến/AP; nhưng hai paths có thể đi VLAN, firewall, DNS/proxy hay WAN khác. Xác minh route/SSID/egress để tránh false conclusion.

## 24. Interface errors, drops, CPU và host bottleneck

Một số drops xảy ra **ngay tại host**, không phải trên đường WAN:

- NIC RX ring overflow, queue drops, driver errors, checksum/frame errors.
- CPU softirq overload khiến kernel/app không đọc packet kịp.
- VM vNIC scheduler pause, noisy neighbor, vSwitch queue congestion.
- Host firewall/NAT conntrack drops hoặc eBPF policy.
- Application receive queue đầy, UDP socket receive-buffer overflow.
- Capture tool drop vì không đọc kịp.

### 24.1. Linux read-only counter examples

```bash
# Các counters interface; địa chỉ/driver thực tùy máy
ip -s link show dev eth0

# Extended NIC counters nếu ethtool và quyền có sẵn
sudo ethtool -S eth0

# qdisc queue/drops, không sửa
tc -s qdisc show dev eth0

# Socket state, TCP RTT/RTO/cwnd/wmem/rmem tùy kernel
ss -tin
ss -uan

# Kernel protocol counters (đọc tổng thể, không phải theo 1 flow)
netstat -s 2>/dev/null
```

**Counter là tổng của nhiều flows/interfaces** và tên driver khác nhau; tăng `rx_dropped` không tự là mất RTP packet cụ thể. Chụp **counter trước và sau đúng incident window**, đối chiếu app/socket/pcap theo thời gian và đúng interface. Nếu `tcpdump` báo dropped by kernel, đó là **capture loss**, không nhất thiết loss của traffic đang chạy.

### 24.2. Windows hướng đọc host

```powershell
# Interface statistics read-only
Get-NetAdapterStatistics

# TCP connections + PID; không đo loss rate qua một dòng socket
Get-NetTCPConnection |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

# Ping là probe ICMP, không là UDP/RTP loss
ping -n 50 198.51.100.20
```

Trong Windows, NIC counters, perf counters và ETW/network traces cần kiểm đúng adapter và quyền; một counter aggregate không cho biết traffic app nào bị drop. Không disable NIC/offload/firewall trong lúc incident nếu chưa có phê duyệt và rollback.

## 25. MTU/PMTUD: failure theo packet size không giống loss ngẫu nhiên

Một VPN thêm encapsulation overhead có thể khiến **IP packet lớn vượt MTU của đường**. Với IPv4 DF set, router có thể gửi **ICMP Destination Unreachable: Fragmentation Needed (Type 3/Code 4)**; với IPv6 router gửi **ICMPv6 Packet Too Big (Type 2/Code 0)**. Nếu ICMP error bị firewall chặn, sender không biết MTU nhỏ hơn và các packets lớn có thể bị drop lặp lại (*PMTU black hole*).

### 25.1. Dấu hiệu điển hình

| Điều thấy | Giả thuyết |
| --- | --- |
| Ping nhỏ ổn, ping lớn với DF thất bại | PMTU, firewall/ICMP policy, fragmentation, chứ chưa chắc congestion |
| TCP SYN/TLS small records ổn, HTTP response lớn treo | PMTUD, MSS, VPN overhead hoặc app stall |
| UDP 1.200 bytes ổn, UDP lớn hơn lỗi | Tunnel MTU/fragmentation policy, receiver buffer |
| IPv6 một số endpoints fail, IPv4 tốt | IPv6 route/PTB/firewall/PMTU khác |
| Packet drops chỉ trên một path/VPN | Encapsulation overhead hoặc policy theo site |

**Không suy “giảm MTU đến 1.200 luôn đúng”**: cần biết link MTU, IPv6 minimum MTU, tunneling protocol, TCP MSS và ứng dụng. Thay MTU/MSS có thể ảnh hưởng cả host/subnet; chỉ đội sở hữu triển khai theo thiết kế, kiểm lại **gói nhỏ và lớn**.

### 25.2. Fragmentation khác loss theo burst

Fragmented IP packet có thể bị mất nếu một fragment bị drop; receiver không thể reassemble whole packet. Không thể lấy một TCP checksum “bad” ở host capture làm bằng chứng PMTU black hole. Cần ICMP quoted original packet, size/DF, route/tunnel metadata và packet capture hai mặt gateway.


## 26. Packet capture: xác minh mất gói và khoảng thiếu bằng chứng

Một pcap chỉ hiển thị **gói đã được công cụ bắt tại một điểm**. Nếu một packet không xuất hiện, nó có thể bị mất trên đường, đi interface khác, bị filter loại, bị offload/gộp, hoặc packet capture bị drop. Muốn xác định **rơi ở đoạn nào**, cần ghép cùng packet/byte range/sequence tại **hai điểm** và so thêm counters/logs.

### 26.1. Bắt tại client và server được cấp quyền

```bash
# Client, giới hạn một peer và TCP/UDP/ICMP
sudo tcpdump -i eth0 -nn -s 0 -w client-path.pcap \
  'host 198.51.100.20 and (tcp or udp or icmp)'

# Server/edge, có thể thấy source đã NAT thành public IP
sudo tcpdump -i eth0 -nn -s 0 -w server-path.pcap \
  'host 203.0.113.10 and (tcp or udp or icmp)'

# IPv6: xem cả TCP/UDP và ICMPv6 PTB khi cần
sudo tcpdump -i eth0 -nn -s 0 -w ipv6-path.pcap \
  'ip6 and (tcp or udp or icmp6)'
```

Đây là **capture filters BPF**, cần thay địa chỉ TEST-NET và interface bằng điểm đo có quyền. Nếu có proxy TCP, capture backend sẽ thấy proxy IP/port chứ không phải client. Nếu tunnel có outer/inner headers, cần kiểm vị trí trước/sau encapsulation. `-s 0` thu toàn bộ payload, có thể chứa secrets/PII; giới hạn capture window, retention và quyền truy cập.

### 26.2. Wireshark display filters

```text
# Chọn một biểu thức riêng trong Wireshark
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.analysis.ack_rtt
tcp.stream == 7
udp
rtp
rtcp
quic
icmp
icmpv6
ip.dsfield.dscp
```

`rtp`/`rtcp` phụ thuộc dissector nhận diện RTP, SRTP có thể mã hóa media; `quic` không mở được QUIC ACK/loss 1-RTT nếu chưa giải mã được phép. `tcp.stream == 7` chỉ là index **trong một capture**, không thể so trực tiếp index giữa client và server pcaps.

### 26.3. TShark đọc retransmission offline

```bash
tshark -r client-path.pcap \
  -Y 'tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.out_of_order || tcp.analysis.duplicate_ack)' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e tcp.seq -e tcp.ack -e tcp.len
```

`tcp.analysis.*` là **heuristic từ packet đã bắt**, không xác nhận vị trí loss. Với TCP, ghép **byte sequence + ACK cả hai chiều**; với UDP phải có sequence của RTP/tool/app vì UDP header **không chứa số thứ tự phổ quát**. Nếu pcap thiếu packets, so capture drop counters, snaplen, offload TSO/GSO/GRO và clock offset.

### 26.4. Ghép theo đúng lớp khi có NAT/proxy

- NAT thuần đổi source/destination IP/port nhưng TCP byte sequence thường tương ứng giữa hai phía (chú ý SYN/SEQ, timestamps, offload); dùng NAT original/reply tuple và capture hai chặng.
- TCP/L7 proxy **terminate connection** rồi tạo upstream socket mới: SEQ/ACK không cần khớp, phải dùng request ID/trace/proxy logs.
- RTP sử dụng SSRC+RTP sequence và timestamps; media có thể đi qua SFU, so per-stream và per-direction.
- QUIC CID/packet numbers và ACK tracking cần endpoint qlog nếu pcap mã hóa; **không** lấy UDP packet length làm chắc chắn loss.

## 27. Quy trình chẩn đoán theo ranh giới

```mermaid
flowchart TD
    A["Ứng dụng giật/treo/chậm"] --> B["Chốt user, thời gian, protocol, peer, chiều"]
    B --> C{"App/media metrics bất thường?"}
    C -->|Chưa| D["Đối chiếu DNS/TLS/CPU/decoder/backend"]
    C -->|Có| E["Chọn phép đo cùng route, rate, size, DSCP, thời điểm"]
    E --> F{"Sender phát packets/bytes?"}
    F -->|Chưa rõ| G["App logs, socket, sender NIC capture"]
    F -->|Có| H{"Receiver NIC nhận packet/sequence?"}
    H -->|Có| I["Jitter buffer/late discard, app, decode, ACK/response"]
    H -->|Không| J["So client, AP, router, WAN, remote capture"]
    J --> K{"Có queue drops/policy/route/MTU evidence?"}
    K -->|Có| L["Xác định ranh giới/owner; thay đổi có rollback"]
    K -->|Chưa| M["Kiểm capture coverage, NAT/proxy, clocks, alternate paths"]
    D --> N["Báo cáo mức chắc chắn và đo lại"]
    G --> N
    I --> N
    L --> N
    M --> N
```

**Các bước có thể lặp lại:**

1. Ghi **triệu chứng ứng dụng**: audio glitch, video freeze, game RTT spike, HTTP p99 hoặc RPC deadline; chọn service, user/site, IPv4/IPv6, VPN/proxy, mốc thời gian.
2. Ghi **đường đi thực**: DNS/peer IP, source interface, Wi-Fi AP, NAT/CPE, VPN/ISP, CDN/SFU/backend, cả chiều về.
3. Chọn metric **đúng transport/application**: RTP/RTCP, WebRTC, UDP sequence, TCP retransmission/RTT/window, QUIC qlog, HTTP/gRPC request status.
4. Đo trong **cửa sổ xảy ra lỗi**, gồm sample count, packet size, rate, send interval, direction, DSCP và capture coverage.
5. Tách **mất gói thật, reorder, late discard, packet được retransmit, ACK loss và capture loss**.
6. So các điểm đo liền kề (client→AP→gateway→WAN→server) và return path để xác định ranh giới đầu không thấy packet.
7. Đọc **counters và logs**: Wi-Fi retries, qdisc drops, policing/ECN, host NIC/UDP socket receive buffers, NAT, ICMP PMTU, application CPU/decoder.
8. Kiểm các giả thuyết cạnh tranh: DNS/TLS, backend overload, WAF/ACL, app retries, source IP/route hoặc codec/renderer.
9. Viết kết luận **có điều kiện**, nêu đâu là quan sát, đâu là giả thuyết và dữ liệu còn thiếu.
10. Chỉ người có quyền mới thực hiện thay đổi với rollback; **đo lại đúng workload và thời điểm** trước khi tuyên bố khắc phục.

### 27.1. Ma trận triệu chứng và phép kiểm

| Triệu chứng | Nguồn nên đối chiếu | Không suy từ một metric |
| --- | --- | --- |
| Audio vỡ 200 ms | RTP burst gaps, late discards, jitter-buffer, concealed samples | Ping gateway 0% loss là đủ |
| Video freezes ở một participant | Per-SSRC/WebRTC, SFU, PLI/keyframes, decode CPU | Loss trung bình toàn cuộc họp |
| Game spike p99 RTT | UDP update sequence/deadline, route, CPU frame time | Ping avg |
| Backup chậm | TCP cwnd/retrans, disk I/O, receive window, shaping | Link speed danh nghĩa |
| API p99 cao | TCP SYN/RTO, curl phases, app spans, proxy upstream retries | Throughput |
| HTTP/3 timeout, HTTP/2 tốt | UDP/QUIC qlog, NAT, PMTU, fallback | TCP ACK |
| RTT cao dưới upload, loss thấp | Queue depth, shaper, WAN utilization, app jitter | Chỉ loss% |
| RTP nhận đủ nhưng audio lỗi | Late discards, PLC, CPU/audio pipeline | NIC packetsReceived |
| Ping hop giữa mất 60%, dest 0% | ICMP rate-limit, app flow, router counters | Hop control-plane loss |
| Packets lớn fail qua VPN | PMTU, ICMP PTB, MSS, encapsulation | Mở thêm cổng tạm thời |

## 28. Tình huống A — MTR báo 60% loss ở router nhưng đích 0%

**Bằng chứng giả định:** `mtr` 100 rounds có hop 3 mất 60% replies, các hop sau và đích 0%; API traffic bình thường, remote service logs không có timeout trùng kỳ đo.

**Nhận định:** dấu hiệu phù hợp **ICMP Time Exceeded rate limiting ở router trung gian**, không chứng minh 60% transit packet loss. Nếu router thực sự làm rớt 60% forwarding traffic cùng path, thường sẽ thấy tác động ở hops downstream/đích, nhưng ECMP và ICMP return paths có thể làm hình phức tạp.

**Đo tiếp:** ping/probe tới endpoint thực đúng protocol, mtr TCP khi được phép, interface counters và app metrics. Không thay router chỉ vì một dòng MTR.

## 29. Tình huống B — Ping 0% nhưng thoại bị đứt đoạn

**Dữ kiện:** 20 ICMP Echo probes đến gateway LAN không mất; WebRTC receiver trong 5 giây có RTP sequence gaps, jitter-buffer late discards và concealed audio samples tăng.

**Nhận định:** phép đo ICMP quá ít, khác đích và khác protocol với media. Cần xác minh RTP packets thật mất hay **tới muộn sau playback deadline**, và link nào của media path gặp vấn đề. Không suy từ RTP gap tức thì rằng packet đã mất vĩnh viễn nếu vẫn có reorder.

**Đo tiếp:** RTCP reports, sender packetsSent, receiver packetsReceived/lost, RTP sequence/SSRC, Wi-Fi retries, WAN drops và participant/SFU region. Nếu receiver NIC nhận đầy đủ nhưng decoder bỏ nhiều packets, ưu tiên jitter buffer/CPU hơn WAN packet loss.

## 30. Tình huống C — 1% loss trung bình nhưng một burst phá âm thanh

**Dữ kiện:** Gửi 1.000 RTP packets, receiver thiếu 10; tất cả 10 packets liên tiếp đúng lúc audio glitch. Packetization interval giả định 20 ms/packet.

**Nhận định:** loss 1% **theo tổng** che một burst có thể tương ứng **200 ms audio** nếu không FEC/PLC recovery. 10 packets mất rải rác có thể tác động khác hẳn. Không khẳng định âm thanh im lặng đúng 200 ms nếu codec/PLC đổi timeline.

**Đo tiếp:** max consecutive loss, burst length, RTP timestamp/sequence, PLC/FEC recovered, jitter buffer late discard, Wi-Fi/queue counters theo cùng window.

## 31. Tình huống D — Bufferbloat khi backup upload

**Dữ kiện:** Ping idle p50=12 ms/p95=20 ms; khi upload backup đẩy uplink gần đầy, p50=180 ms/p95=450 ms mà loss chỉ 0/100 probes. VoIP bị delay; CPE qdisc backlog tăng.

**Nhận định:** phù hợp **queueing delay dưới tải**, không cần loss cao. Đây có thể là bufferbloat/shaper queue hoặc traffic classification khiến thoại chờ backup.

**Đo tiếp:** class-based qdisc counters, real link rate, DSCP ingress/egress, utilization, RTT time series, RTP jitterBufferDelay. Không dùng bài test bão hòa thêm trên production; điều chỉnh queue/QoS chỉ khi có phê duyệt.

## 32. Tình huống E — Wi-Fi retries cao, IP loss thấp

**Dữ kiện:** Khi thiết bị di chuyển giữa APs, L2 802.11 retries tăng mạnh, client roaming, RTP packets nhiều gói vẫn đến nhưng interarrival spacing dao động và jitter buffer bỏ packets muộn. Wired client trên site không lỗi.

**Nhận định:** **MAC-layer retransmission làm IP packet đến muộn** có thể gây audio glitch dù IP loss thấp. Không đọc “L2 retry 15%” thành “IP packet loss 15%”.

**Đo tiếp:** RSSI/SNR, AP channel/airtime, MCS, retries, roam events, receiver RTP late/discard và route/VLAN comparability với wired client.

## 33. Tình huống F — TCP retransmit vì ACK chiều về thiếu

**Dữ kiện:** Client gửi TCP `SEQ=1001 Len=1000` và retransmit. Server pcap cho thấy nhận dữ liệu lần đầu, gửi ACK=2001, nhưng client không thấy ACK trong pcap của nó.

**Nhận định:** **data đã đến server**, còn ACK có thể bị mất trên reverse path hoặc capture client bỏ ACK; không được nói “request chưa đến server”. Cần kiểm NAT/firewall state, return route và capture coverage.

**Đo tiếp:** ACK ở server WAN egress, NAT WAN/LAN, client NIC ingress; TCP time/SEQ/ACK, capture dropped packets, route asymmetry.

## 34. Tình huống G — UDP loss tăng khi test vượt shaper

**Dữ kiện lab:** UDP test cùng packet size 1.200 bytes: `-b 0.5M` nhận 0% loss; `-b 2M` loss 0,3%; `-b 8M` loss 12%; đường có shaper 5 Mbps và drop counters tăng ở mức 8 Mbps.

**Nhận định:** offered load 8 Mbps vượt tốc độ shaping 5 Mbps, có bằng chứng queue/policing drops trong lab; không tự quy đó là lỗi dây mạng hoặc thiết bị vật lý. Cần so profile class/policer, bursts và competing traffic.

**Đo tiếp:** per-class drops, queue depth, sender/receiver iperf3 reports và baseline app; test progressive trong traffic budget cho phép, không tăng `-b` trên production để cố gây lỗi.

## 35. Tình huống H — Gói nhỏ tốt, response lớn treo qua VPN

**Dữ kiện:** HTTPS TCP/443 handshake thành công; GET nhỏ trả 200; download response lớn treo, server retransmit những byte ranges tương ứng với segments lớn. Router tunnel ghi **ICMPv6 Packet Too Big** hoặc IPv4 **Fragmentation Needed**, nhưng một firewall chiều về drop ICMP error.

**Nhận định:** dấu hiệu phù hợp **PMTU black hole** liên quan tunnel overhead và ICMP policy, không phải loss ngẫu nhiên trên mọi packet hoặc HTTP app tự lỗi. Không kết luận chỉ từ “ping payload 1400 fail”: cần tính overhead IP/UDP/ICMP và DF/MTU theo protocol.

**Đo tiếp:** TCP MSS trong SYN, route MTU, tunnel encapsulation, sizes thực, ICMP Type/Code, quoted original packet và pcap hai đầu. Chỉ chủ sở hữu được phép điều chỉnh tunnel MTU/MSS/ICMP policy; kiểm lại gói nhỏ/lớn và app sau đó.

## 36. Tình huống I — Video freeze nhưng RTP loss thấp

**Dữ kiện:** WebRTC inbound packetsLost gần 0, jitter thấp trong cửa sổ, nhưng framesDecoded giảm và totalFreezesDuration tăng. Client CPU lên 100%, browser log ghi decoder overload; SFU sender report có packetsSent bình thường.

**Nhận định:** nghi **decode/render/CPU bottleneck**, không tự gọi network packet loss. Một luồng video có thể “freeze” do receiver không giải mã kịp dù RTP media tới đủ, hoặc thiếu keyframe dù packet loss counters tạm thời thấp. Cần timestamp đồng bộ để biết CPU spike có trùng freeze.

**Đo tiếp:** framesReceived/Decoded/Dropped, average decode time, GPU/CPU, keyframe/PLI, jitterBufferDelay, packet arrival, SFU metrics. Đừng thay ISP/Wi-Fi chỉ vì user nói “mạng giật”.

## 37. Tình huống J — Game RTT spike vì UDP update đến muộn

**Dữ kiện:** Game gửi UDP update mỗi 16 ms. Receiver nhận sequence 1101,1103,1104 rồi 1102 đến sau 70 ms; app bỏ update 1102 vì state đã mới hơn. Ping average 25 ms nhưng p99 RTT 160 ms vào lúc AP airtime cao.

**Nhận định:** **reordering và jitter/latency tail** khiến game bỏ một update tới trễ; packet 1102 không mất vĩnh viễn trên IP path. Hãy tách **IP loss**, **late/obsolete update discard** và **render stutter**. Ở game, tăng buffer có thể làm chuyển động mượt hơn nhưng tăng input latency.

**Đo tiếp:** per-update sequence/arrival times, local frame time, server tick, WAN/Wi-Fi queue, game server region, DSCP nếu có; so wired/Wi-Fi khi route tương đương. Không dùng một loss% từ ping gateway để mô tả game UDP.

## 38. Tình huống K — API p99 cao nhưng mạng TCP không mất gói

**Dữ kiện:** Client HTTP GET có p99=1,8 giây, TCP handshake p95=25 ms, retransmissions không tăng và RTT ổn định. Proxy access log theo request ID ghi upstream queue 700 ms, backend span DB query 900 ms; server HTTP response 200 đến client đầy đủ.

**Nhận định:** chưa có bằng chứng network packet loss là nguyên nhân của p99 cao; metrics gợi ý **proxy/backend queue và database latency**. TCP ACK request sớm không chứng minh handler chạy xong, nhưng backend spans đã cung cấp manh mối cụ thể hơn.

**Đo tiếp:** sample count p99, per-method/request ID, upstream wait/attempt, backend CPU/DB metrics và time window. Không thay QoS/router hoặc tăng retry nếu queue server đang quá tải.

## 39. Tình huống L — HTTP/3 chỉ lỗi trên một site, HTTP/2 hoạt động

**Dữ kiện:** Client tại site A truy cập endpoint HTTP/3-only qua UDP/443 thường xuyên timeout; HTTP/2/TCP/443 qua cùng hostname tốt. Site B dùng HTTP/3 bình thường. Router site A có NAT/UDP idle mapping ngắn và một VPN overhead khác; không có QUIC qlog sẵn trong pcap.

**Nhận định:** khác biệt giữa **UDP/QUIC path** và **TCP path** là có thật theo đối chứng, nhưng chưa thể nói packet nào mất chỉ từ UDP/443 timing. Có thể là UDP firewall/NAT/PMTU, QUIC path validation hoặc endpoint policy; fallback HTTP/2 che lỗi QUIC.

**Đo tiếp:** xác minh client HTTP version, UDP 5-tuples trước/sau NAT, pcap hai mặt VPN, ICMP PTB, qlog/QUIC endpoint loss/ACK/PTO metrics và application status. Không áp Wireshark TCP retransmission filters lên QUIC.

## 40. Tình huống M — Receiver UDP socket drop, mạng WAN vẫn chuyển đủ gói

**Dữ kiện:** Lab UDP probe sender phát sequence 1..10.000. NIC capture receiver thấy đủ các unique UDP packets, nhưng ứng dụng chỉ đọc được 9.500 trong cùng cửa sổ; OS UDP receive-buffer overflow counter tăng và CPU receiver quá tải.

**Nhận định:** từ góc nhìn **ứng dụng**, 5% datagrams không tới xử lý; nhưng bằng chứng cho thấy packets có mặt ở receiver NIC, nên không được gọi “5% WAN packet loss”. Loss xảy ra có thể ở **socket receive queue/OS scheduling** hoặc capture/application measurement path; cần biết chính xác điểm capture trước hay sau firewall/stack.

**Đo tiếp:** UDP socket drops/receive buffer counters, process read rate, CPU/softirq, NIC RX drops, capture drops và app sequence logs. Chỉ tăng buffer/tuning sau khi xác định receiver workload và được chủ sở hữu đồng ý; đồng thời kiểm ứng dụng có xử lý đủ datagrams theo deadline hay không.

### 40.1. Tóm lược các tình huống A–M

| Nhóm | Quan sát cốt lõi | Điều không được kết luận |
| --- | --- | --- |
| A | ICMP hop loss nhưng dest khỏe | Router transit drop 60% |
| B–C | RTP late/loss và bursts trong audio | Ping 0% chứng minh media khỏe |
| D | RTT variation tăng dưới tải, loss thấp | Bufferbloat phải có loss |
| E | Wi-Fi retries và late media | MAC retries = IP loss |
| F | TCP data đến server, ACK chiều về thiếu | Request data chắc chắn mất |
| G | UDP offered load vượt shaper | Hỏng link vật lý |
| H | Payload lớn fail, ICMP PTB bị chặn | Mọi packets bị congestion loss |
| I | Video freeze với decoder overload | Mọi freeze là network |
| J | Game reordering/late update | Packet đến muộn là packet mất vĩnh viễn |
| K | API p99 theo backend spans | Network RTT giải thích toàn bộ |
| L | HTTP/3 UDP khác HTTP/2 TCP | TCP success chứng minh QUIC tốt |
| M | Receiver UDP socket drops | WAN mất từng datagram |


## 41. Thực hành tổng hợp: đo loss, jitter và chất lượng ba ứng dụng

### 41.1. Mục tiêu và topology của lab

Một site thử nghiệm có client **C**, Wi-Fi AP/switch, router/VPN gateway **G**, WAN và server test **S**, thêm một service audio/RTP/WebRTC **M**. Người học có quyền đọc metrics và bắt gói ở C, G và S; tạo **traffic chủ động nhỏ** trong lab với bitrate được duyệt. Mọi IP/hostname trong bài là tài liệu, phải thay địa chỉ test thật đã được cấp phép.

```mermaid
flowchart LR
    C["Client C<br/>Wi-Fi / Ethernet"] --> A["AP/Switch"]
    A --> G["Gateway/VPN G<br/>NAT + queue"]
    G --> W["WAN"]
    W --> S["iPerf3 server / HTTP API"]
    W --> M["RTP/WebRTC relay"]
```

**Ba mục tiêu độc lập:** (1) đo baseline latency/ICMP, (2) đo UDP probe loss/jitter ở tải phù hợp mà không bão hòa, (3) thu media/application stats để biết loss/jitter có ảnh hưởng người dùng hay không.

**Không thực hiện các phép thử có nguy cơ tạo tải lớn trên mạng thật.** Kể cả trong lab, thống nhất bitrate budget, thời lượng, lịch và endpoint; không tự động lặp test vô hạn.

### 41.2. Bước 1 — Ghi context của đường đi

```text
Client interface, Wi-Fi AP/channel or Ethernet VLAN:
Client IPv4/IPv6 source and peer destination:
DNS answer and actual IP/region of server/SFU:
VPN/NAT and egress interface/public IP if present:
Route (client→server), reverse path if available:
Test start/end timestamps and time zone:
Clock sync/offset, protocol, DSCP/ECN:
Offered packet size, bitrate, interval, target host:
CPU/OS/network stats collection permissions:
```

Có thể sử dụng `ip route get`/`ip -6 route get` và `ss -tin` trên Linux, hoặc `Get-NetTCPConnection`/`Test-NetConnection` trên Windows; các lệnh này hỗ trợ thấy route/socket nhưng **không tự đo packet loss end-to-end**.

### 41.3. Bước 2 — Baseline không bão hòa

Thực hiện một loạt ICMP Echo tới **endpoint được phép**, một loạt test HTTP GET read-only, và ghi đồng thời CPU, link utilization, Wi-Fi/queue counters. Không suy ping RTT là RTP jitter; mục tiêu là baseline và dấu hiệu spikes.

```bash
# Thay IP TEST-NET bằng server test thật
ping -c 100 -i 0.2 198.51.100.20

# GET tới endpoint an toàn, thu các mốc DNS/TCP/TLS/HTTP
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'code=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

Nếu HTTP GET sai status, kiểm DNS/peer, server logs và TLS/HTTP policy trước khi quy packet loss. Nếu ping ICMP loss nhưng application vẫn thành công, đối chứng ICMP rate limiting/priority.

### 41.4. Bước 3 — iPerf3 UDP theo traffic budget

Trong lab, giả sử được phép tối đa 2 Mbps UDP test tới server:

```bash
# Server lab có quyền
iperf3 -s -p 5201

# Client: 1 Mbit/s trong 30s, datagram UDP payload 1200 bytes
iperf3 -c 198.51.100.20 -u -b 1M -l 1200 -t 30 -i 1 -p 5201

# Khi được phép đo chiều server→client
iperf3 -c 198.51.100.20 -u -b 1M -l 1200 -t 30 -R -p 5201
```

Ghi **sender và receiver reports**, đặc biệt total/lost datagrams, jitter, bitrate thực, out-of-order khi có và từng interval. Chạy nhiều mức chỉ khi được phê duyệt. Reverse `-R` dùng cùng control infrastructure nhưng thay chiều data; firewall/NAT/route có thể khiến reverse test thất bại dù forward tốt. Khi test fail ngay, phân biệt thiếu TCP control connection với UDP data/reply blocked.

### 41.5. Bước 4 — Ví dụ tính loss từ số liệu receiver

Giả định output đã được làm sạch:
 
| Thuộc tính | Client→Server | Server→Client |
| --- | ---: | ---: |
| Datagrams đã gửi (unique) | 5.000 | 5.000 |
| Datagrams nhận duy nhất, trong cửa sổ | 4.960 | 4.900 |
| Datagrams mất theo cửa sổ | 40 | 100 |
| Loss ratio | 0,8% | 2,0% |
| Jitter công cụ báo | 4,5 ms | 13,2 ms |
| Late/delayed packets được đếm **riêng** ở app | 12 | 36 |
| Receiver duplicate packets (đếm riêng) | 8 | 5 |

Kiểm tính toán:
 
\[
L_{\rightarrow}=\frac{5\,000-4\,960}{5\,000}\times100\%=0{,}8\%,\qquad
L_{\leftarrow}=\frac{5\,000-4\,900}{5\,000}\times100\%=2{,}0\%.
\]

Diễn giải: **loss C→S = 0,8%** và **loss S→C = 2,0%**. Các hàng late/duplicate **không cộng thêm** vào lost khi định nghĩa “unique packets received” đã thống nhất; nếu packet đến sau cửa sổ chờ, phải nêu cách tool phân loại. Không suy jitter 13,2 ms là RTP jitter của thoại nếu số đo từ iperf3.
 
**Nhận định:** trong lab giả định, chiều S→C có loss và jitter cao hơn C→S **với cùng offered rate/payload**. Điều này chỉ khoanh **bất đối xứng điều kiện đo**, chưa chỉ ra hop nào. So NAT return mapping, WAN direction queues, Wi-Fi downlink, CPU receiver và captures.

### 41.6. Bước 5 — RTP/WebRTC media và trải nghiệm thực tế

Trong một cuộc gọi test tự nguyện/được cấp phép, thu cùng 30–60 giây:

- RTP SSRC, packet counts, lost/late/duplicate/reordered theo receiver.
- RTCP reported jitter và **clock rate** để đổi ticks→ms nếu cần.
- WebRTC inbound/outbound/remote-inbound stats (đúng endpoint), jitterBufferDelay/discard, concealed samples.
- Video freezes/framesDecoded, codec/FEC/NACK và CPU.
- SSID/AP channel/airtime/retries, gateway queue drops, WAN utilization.
- User-observed timestamp cho audio glitch/video freeze.

Không gửi nguyên SRTP keys, audio/video nội dung, headers mang bí mật hoặc identifiable data lên ticket. Dùng summary/packet metadata được phép; nếu media mã hóa, phần không đọc được là giới hạn của phép đo.

### 41.7. Bước 6 — Kết luận theo mức chắc chắn

Ví dụ:

> “Trong 30 giây lab, iPerf3 UDP 1 Mbps/1.200-byte datagram tới S báo receiver loss 0,8% chiều C→S và 2,0% chiều S→C, cùng jitter nhận báo 4,5/13,2 ms theo định nghĩa iperf3. WebRTC receiver tại C đồng thời ghi RTP late discards tăng và audio interruptions; AP Wi-Fi downlink retries tăng trong cùng window. Dữ kiện hỗ trợ vấn đề trên chiều về/site downlink, nhưng chưa chứng minh rơi packet ở AP hay WAN; cần capture trước/sau AP/gateway và receiver socket counters.”

Không viết “ISP mất 2% packets” nếu chỉ có một receiver report, cũng không viết “mạng tốt vì ping 0%” khi app/media stats bất thường.

## 42. Bài tập có lời giải

### Bài 1 — Tính tỷ lệ mất gói

Sender gửi 8.000 unique UDP datagrams, receiver nhận 7.936 unique trước deadline. **Đáp án:** mất 64; `64/8000×100 = 0,8%` trong cửa sổ đó. Không tự gán cho chiều về.

### Bài 2 — Zero loss trong 10 pings chứng minh gì?

Cả 10 Echo Replies đều nhận. **Đáp án:** 0/10 loss **quan sát**, không chứng minh đường không bao giờ mất. Cỡ mẫu nhỏ và ICMP khác transport app; cần sample/time/protocol phù hợp.

### Bài 3 — Loss theo burst hay rải rác

Hai RTP streams mất 20/2.000 packets; A rải đều, B mất 20 packets liên tiếp. **Đáp án:** cùng 1% tổng loss, **B có thể tệ hơn** do burst theo playback deadline; cần max consecutive loss, jitter buffer và codec/PLC.

### Bài 4 — RTT 60 ms cho one-way bao nhiêu?

Một ICMP probe RTT=60 ms, hai đường không biết đối xứng. **Đáp án:** không thể suy chính xác 30 ms mỗi chiều; cần đo one-way với clock sync/endpoint support hoặc phân tích định nghĩa, return path.

### Bài 5 — IPDV có dấu

Delays liên tiếp 30, 36, 31, 45 ms. **Đáp án:** IPDV liên tiếp +6, −5, +14 ms; mean absolute adjacent variation = `(6+5+14)/3 = 8,33 ms`. Đây không phải RTP jitter mặc định.

### Bài 6 — RTCP jitter RTP ticks

Jitter trong RTCP là 960 ticks, RTP clock rate 48 kHz. **Đáp án:** `960/48000×1000 = 20 ms`. Không áp 48 kHz cho codec/stream không có clock rate ấy.

### Bài 7 — Ping mdev là gì?

Linux ping RTT avg=30 ms, mdev=12 ms. Có thể báo RTP jitter=12 ms không? **Đáp án:** không; mdev phản ánh variation của RTT ICMP theo công cụ, khác RTP interarrival jitter.

### Bài 8 — MTR hop giữa loss 70%, đích 0%

**Đáp án:** nghi hop rate-limit ICMP TTL-expired/control-plane; không tự suy 70% transit loss. Kiểm downstream/destination và application protocol.

### Bài 9 — iPerf3 sender loss hay receiver loss?

Sender ghi đã gửi đủ 10.000 UDP datagrams, receiver chỉ có 9.900 unique. **Đáp án:** receiver-side loss **1%** theo window/definition nếu capture/tool đủ chính xác. Sender throughput không nói packets đã đến.

### Bài 10 — Hai chiều loss khác nhau

UDP C→S 0,2%, S→C 4%. **Đáp án:** loss bất đối xứng theo test; không kết luận uplink tốt/downlink hỏng vật lý nếu đường về qua NAT/VPN/ACL khác; thu counters/capture hai chiều.

### Bài 11 — Throughput cao, audio glitch

File download đạt 300 Mbps nhưng WebRTC lost burst/jitter buffer discard cao. **Đáp án:** file TCP có buffering/recovery và đo đường khác; không chứng minh voice quality. Kiểm RTP/RTCP, QoS, route/DSCP và app stats.

### Bài 12 — Packet đến trễ là loss?

RTP packet đến receiver NIC, nhưng decoder bỏ vì đã qua deadline. **Đáp án:** không phải transit IP loss nếu NIC đã nhận, nhưng là **effective media loss/late discard**. Báo riêng network missing và app discard để tránh double count.

### Bài 13 — Wi-Fi retry 15% nghĩa 15% IP loss?

**Đáp án:** không. L2 MAC retries có thể phát lại thành công, gây jitter nhưng không mất packet ở IP. Kiểm receiver RTP/UDP sequence và late discard.

### Bài 14 — TCP retransmission nói packet đi mất?

Client gửi lại byte range nhưng server đã nhận bản gốc và ACK, client không thấy ACK. **Đáp án:** nghi ACK chiều về mất hoặc capture thiếu; không quy data segment mất ở chiều đi.

### Bài 15 — Zero window hay congestion?

Server quảng bá receive window=0, client tạm dừng gửi body lớn. **Đáp án:** nghi receiver flow control/backpressure, không nhất thiết packet loss. Kiểm app read rate, buffer, window scale và CPU.

### Bài 16 — RTT spike dưới upload, loss thấp

RTT idle 10 ms, khi upload gần đầy 250 ms, packet loss=0 trong 100 samples. **Đáp án:** nghi queueing/bufferbloat/shaper, cần kiểm qdisc backlog, WAN utilization, DSCP và media jitter; không đợi có loss mới chẩn đoán.

### Bài 17 — QUIC packet loss đo bằng gì?

`tcp.analysis.retransmission` không hiện nhưng HTTP/3 chậm. **Đáp án:** TCP filter không áp dụng QUIC; cần qlog/endpoint QUIC loss/ACK/PTO metrics, UDP path và app HTTP version thực.

### Bài 18 — API p99 tăng nhưng không có retransmissions

Proxy trace ghi DB query 1 giây cho request chậm, TCP RTT vẫn 20 ms. **Đáp án:** app/backend latency có bằng chứng mạnh hơn network; không khẳng định network loss. Kiểm spans/request ID và sample counts.

### Bài 19 — MTU hay congestion loss?

TCP handshake/GET nhỏ tốt, response lớn qua tunnel timeout; ICMP PTB bị chặn. **Đáp án:** nghi PMTU black hole, không mặc định generic packet loss. Xác minh MSS/tunnel MTU, packet size và ICMP.

### Bài 20 — UDP 1% loss nhưng player không rebuffer

HLS/DASH player có buffer 20 giây và segment download ổn định. **Đáp án:** có thể buffer/TCP/QUIC recovery che tác động; theo dõi segment download times, rebuffer ratio, ABR, không kết luận loss vô hại với realtime media khác.

### Bài 21 — 100% UDP app loss nhưng NIC capture thấy đủ packets

**Đáp án:** kiểm UDP socket receive queue, process read/CPU, firewall hook/capture point, app parsing/sequence; chưa có bằng chứng WAN drop. Phân biệt NIC packet received và application message delivered.

### Bài 22 — Chọn đúng phép thử

User video call lỗi qua VPN, ping gateway LAN tốt, public speed test tốt. **Đáp án:** kiểm WebRTC media path thật, VPN/source/relay region, RTP/RTCP and jitter buffer, Wi-Fi/AP/route; probe cùng protocol/size/rate/class và thời điểm theo quyền.

### Bài 23 — p99 của 20 samples có đáng tin?

**Đáp án:** p99 trên chỉ 20 requests rất nhạy với một outlier và cách percentile interpolation. Báo sample count, cửa sổ, method/route, so trend/baseline; không dùng làm chứng cứ chắc chắn về SLO hệ thống.

### Bài 24 — DSCP đã set có chắc ưu tiên?

Client đánh dấu DSCP EF nhưng ISP/VPN có thể remark/ignore. **Đáp án:** không. Kiểm DSCP ingress/egress từng ranh giới, QoS mapping, queue counters và app media quality; không chỉ đọc field ở client.

### Bài 25 — Một line “packet dropped” trong tcpdump

tcpdump báo 100 packets dropped by kernel, app vẫn hoạt động. **Đáp án:** đây là **capture loss của công cụ/kernel capture path**, không tự là transit packet loss. Cần capture statistics/tuning/điểm đo khác và app sequence counters.

## 43. Mẫu báo cáo kỹ thuật và cách diễn đạt kết luận

```text
Incident ID / timestamp ISO 8601 + timezone:
Người dùng/ứng dụng/triệu chứng và điểm bắt đầu:
Nguồn/destination/site/region/IPv4 or IPv6/VPN path:
Mô hình traffic: VoIP RTP, WebRTC, game UDP, TCP transfer,
  HTTP/2-gRPC, QUIC-HTTP/3, HLS/DASH, v.v.:
Định nghĩa metric: one-way loss / ICMP echo loss /
  RTP receiver loss / TCP retransmission / UDP app loss:
Hướng đo client→server hoặc server→client:
Send rate, packet size (IP vs UDP payload), DSCP/ECN:
Sampling duration, number packets, interval length:
N sent / N unique received / late / duplicate / reordered:
Loss ratio theo window và max consecutive lost:
Jitter definition (IPDV, RTP RFC3550, iperf3, RTT mdev):
Clock sync/offset, one-way vs RTT methodology:
p50/p95/p99 và sample counts, baseline vs incident:
Active probes/tool versions và quyền/traffic budget:
Client/server RTP/RTCP/WebRTC/QUIC/TCP counters:
NIC/AP Wi-Fi/MAC retries/CPU/socket drops/queue utilization:
NAT/route/firewall/VPN/PMTU/ICMP metadata:
Pcap points/filter, capture drops, offload, trace IDs:
HTTP/gRPC/voice/video QoE and error/latency metrics:
Ranh giới cuối packet được xác nhận thấy:
Ranh giới đầu packet không thấy (sau kiểm capture coverage):
Giả thuyết được hỗ trợ và những giả thuyết còn mở:
Owner/quyền thay đổi, kế hoạch rollback và xác minh:
Post-change cùng direction/protocol/size/window/app result:
```

### 43.1. Ví dụ kết luận có bằng chứng

> “Từ 10:05:00 đến 10:05:30 theo đồng hồ đã đồng bộ, receiver iPerf3 UDP 1 Mbps/1.200-byte datagrams tại site A ghi mất 2% ở chiều server→client, trong khi chiều client→server cùng điều kiện mất 0,2%. WebRTC receiver tại client cùng thời điểm tăng RTP late discards và audio interruptions; AP downlink queue/retry counters tăng nhưng chưa có pcap đủ ở cả hai phía AP. Hiện bằng chứng hỗ trợ bất thường trên đường xuống site A; chưa đủ để kết luận packet bị ISP đánh rơi. Cần so packet sequence và counters tại AP/WAN/client trước khi thay chính sách.”

### 43.2. Ví dụ chưa đủ cơ sở

> “Ping 10 lần không mất, vậy network không có lỗi. Jitter ping 15 ms nên mạng đáp ứng mọi cuộc họp. MTR hop 3 mất 60% nên phải thay router.”

Cách nói trên nhầm **giao thức/cỡ mẫu/định nghĩa jitter**, bỏ qua **mức ứng dụng và chiều đi-về**, và suy root cause từ ICMP control-plane.

## 44. Checklist bàn giao và kết luận

Một cuộc điều tra **mất gói, jitter và tác động theo loại ứng dụng** đủ chất lượng khi:

1. **Đúng vấn đề:** chỉ rõ loại ứng dụng, triệu chứng, user/site, thời điểm, transport, IPv4/IPv6, VPN/peer thực và SLO/QoE cần bảo vệ.
2. **Đúng metric:** phân biệt loss trên UDP/RTP/ICMP, TCP retransmissions, QUIC loss endpoint, late media discard, RTT variation, IPDV/PDV và RTP interarrival jitter.
3. **Đúng đơn vị/định nghĩa:** số packets gửi/nhận unique; timestamp clocks, RTT vs one-way, RTP ticks vs milliseconds, bitrate và packet size.
4. **Đúng cỡ mẫu:** ghi N, duration, interval, burst lengths và percentiles cùng sample count; 0/10 probes không chứng minh 0% loss dài hạn.
5. **Đúng hai chiều:** client→server và server→client, source interface/route, NAT/VPN/firewall/DSCP; không tự chia RTT cho hai chiều.
6. **Đúng điểm đo:** sender/receiver app, NIC, AP, gateway, WAN, backend; xác nhận capture coverage/clock/offload trước khi tuyên bố ranh giới drop.
7. **Đúng loại ứng dụng:** RTP/VoIP chú ý deadlines/buffer; video call chú ý decode/SFU; game chú ý jitter tails; TCP chú ý recovery/goodput; HTTP/gRPC chú ý request phases/deadlines; QUIC dùng qlog.
8. **Đã loại giả thuyết cạnh tranh:** ICMP rate limiting, Wi-Fi MAC retry, host socket buffer overflow, CPU/decoder, queueing, PMTU, DNS/TLS, backend latency và proxy retry.
9. **An toàn:** ưu tiên passive metrics, chỉ active probes/iperf3 ở bitrate và window được phê duyệt, không bão hòa link production, không thay QoS/MTU/firewall ngẫu nhiên.
10. **Đo lại được:** cùng protocol, rate/size, chiều, endpoint, window và app metrics sau xử lý có owner, rollback và điều kiện kiểm chứng.

**Kết luận cốt lõi:** **packet loss chỉ có ý nghĩa khi biết packet nào, ở đâu, theo chiều nào và trong cửa sổ nào; jitter chỉ có ý nghĩa khi định nghĩa đúng metric và đơn vị; tác động đến ứng dụng phụ thuộc deadlines, buffering, recovery và loại traffic.** Khi cùng một đường có thể vừa tải file tốt, vừa làm thoại giật hoặc API p99 tăng vì backend, chẩn đoán đúng phải ghép **thời gian, packet sequence/ACK, app metric và log ở nhiều điểm** thay vì áp một con số ping/throughput làm phán quyết cho toàn mạng.