# Liên hệ băng thông, RTT và lượng dữ liệu cần truyền đồng thời

Một đường WAN được nhà cung cấp cam kết **1 Gbit/s** nhưng ứng dụng chuyển một tệp lớn chỉ đạt khoảng **50 Mbit/s**. Kiểm tra `speedtest` trong một mạng nội bộ khác lại cho kết quả cao, router không báo down và đường truyền không có packet loss rõ ràng. Đội vận hành đề nghị tăng băng thông lên 10 Gbit/s. Tuy nhiên, nếu kết nối TCP chỉ duy trì được một lượng nhỏ dữ liệu **đã gửi nhưng chưa được ACK** trong khi RTT là 100 ms, việc tăng capacity chưa chắc cải thiện lưu lượng của một stream.

Vấn đề nằm ở ba biến gắn chặt với nhau: **băng thông khả dụng của đường đi**, **round-trip time (RTT)** và **lượng dữ liệu in-flight**. Muốn tận dụng đường có capacity lớn nhưng RTT dài, sender phải có thể giữ đủ bytes “trên đường” để đường truyền không bị nhàn rỗi trong lúc chờ ACK. Mối quan hệ này được mô tả gần đúng bằng **bandwidth–delay product (BDP)**, nhưng BDP không phải phép đo trực tiếp throughput và cũng **không** phải một cấu hình buffer cần tăng vô hạn.

Bài thuộc chương **Hiệu năng mạng**, trong mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là phân tích vấn đề từ triệu chứng và phạm vi ảnh hưởng qua DNS, IP/routing, TCP, TLS và HTTP; sử dụng phép đo, packet capture và log để khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **link rate, bottleneck capacity, available bandwidth, measured throughput và application goodput**.
2. Giải thích **RTT, minimum/base RTT, queueing delay, one-way delay** và vì sao RTT thay đổi khi có tải.
3. Tính **BDP = bandwidth × RTT** với đơn vị chính xác; liên hệ BDP với bytes/packets in-flight.
4. Hiểu giới hạn gần đúng `Throughput ≤ min(B, W/RTT)` và điều kiện cần có để tận dụng bottleneck.
5. Phân biệt **TCP send window, receive window (rwnd), congestion window (cwnd), flight size, window scaling và SACK**.
6. Nhận diện ảnh hưởng của **slow start, congestion avoidance, packet loss, ECN, receiver backpressure, buffering và bufferbloat**.
7. Hiểu tại sao **một stream, nhiều streams, HTTP/2/gRPC/QUIC** có kết quả khác nhau dù cùng tuyến mạng.
8. Thiết kế phép đo có kiểm soát với `ping`, `ss`, `iperf3`, `tcpdump`/Wireshark, interface counters và HTTP timing.
9. Phân tích tình huống WAN tốc độ cao nhưng throughput thấp, throughput tốt nhưng latency xấu, hoặc kết quả lệch giữa hai chiều.
10. Viết biên bản điều tra dựa trên số liệu, đưa giả thuyết có thể bác bỏ và triển khai thay đổi hẹp với rollback.

Địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` bên dưới là ví dụ tài liệu; chúng **không phải địa chỉ Internet để chạy phép thử thật**. Những lệnh tạo tải chỉ chạy trên endpoint lab/test được phê duyệt với giới hạn tốc độ, thời gian và quyền vận hành.

## 2. Trước khi tính: thống nhất khái niệm

| Thuật ngữ | Đơn vị | Diễn giải | Không nên suy ra |
| --- | --- | --- | --- |
| Link rate | bit/s | Tốc độ danh nghĩa hoặc negotiated rate của một link | End-to-end throughput sẽ bằng link rate |
| Bottleneck capacity (`B`) | bit/s | Capacity của chặng hạn chế tốc độ thấp nhất theo đường đi/chiều đang xét | Luôn là bandwidth còn trống cho riêng flow |
| Available bandwidth | bit/s | Capacity còn lại sau traffic cạnh tranh, policy/shaping và các giới hạn thực tế | Bằng capacity vật lý |
| Network throughput | bit/s hoặc byte/s | Lượng dữ liệu thực chuyển qua điểm đo mỗi khoảng thời gian | Bằng application goodput |
| Goodput | byte/s | Payload hữu ích mà ứng dụng nhận/hoàn tất trong thời gian đo | Bằng wire rate; không tính overhead/retries |
| RTT | ms hoặc s | Thời gian một tín hiệu đi tới peer rồi phản hồi về điểm đo | Chính xác bằng hai lần one-way latency |
| Bytes in flight | byte | Bytes đã gửi nhưng chưa được ACK theo góc nhìn sender/trace | Bằng bytes nằm vật lý trên sợi cáp tại mọi thời điểm |
| `rwnd` | byte | Receiver-advertised window cho dữ liệu chưa được ACK | Là congestion window của sender |
| `cwnd` | byte | Congestion window của sender theo TCP congestion control | Được truyền trực tiếp trong TCP Window field |
| BDP | bit hoặc byte | Tích capacity và RTT của giả thiết đang xét | Cứ cấp đúng BDP buffer là tự đạt băng thông tối đa |

**Hai lưu ý:** Một tốc độ trong hợp đồng ISP thường là link/access plan capacity, còn throughput ứng dụng còn chịu tải chia sẻ, TCP/TLS/IP overhead, shaping, retransmissions, proxy và CPU/ổ đĩa. Đường đi có thể **bất đối xứng**: chiều upload và download có bottleneck/RTT tương tự hoặc khác nhau; không gộp hai chiều thành một con số.

## 3. Đơn vị: bit, byte, MB và MiB phải tách rõ

- `1 byte (B) = 8 bit (b)`.
- `1 Mbit/s = 10^6 bit/s`, `1 Gbit/s = 10^9 bit/s` (đơn vị tốc độ mạng thập phân).
- `1 MB = 10^6 B`; `1 MiB = 2^20 B ≈ 1,048,576 B`.
- `1 ms = 0,001 s`; `80 ms = 0,080 s`.
- Nếu đo 80 MB application payload trong 10 s, goodput là 8 MB/s hay 64 Mbit/s; đây không chắc bằng bytes trên wire vì protocol overhead.

**Ví dụ đổi đơn vị:** Đường truyền `100 Mbit/s` có thể truyền tối đa theo rate danh nghĩa `100/8 = 12,5 MB/s` ở lớp dữ liệu lý tưởng nếu không tính overhead. Không phải 100 MB/s, và cũng không phải 12,5 MiB/s. Giá trị `12,5 MB/s ≈ 11,92 MiB/s`.

Khi ghi ticket, hãy luôn chỉ rõ **bps/Bps**, cơ số và khoảng đo. So `iperf3`, `curl`, cloud dashboards và Wireshark mà không chuẩn hóa đơn vị dễ dẫn tới sai lệch gấp 8 lần hoặc nhầm MB với MiB.

## 4. Tư duy “đường ống” và BDP

### 4.1. Một đường có thể rộng nhưng dài

Hình dung một dòng dữ liệu đi qua nhiều router. Link bottleneck có thể phát bytes nhanh, nhưng ACK từ receiver chỉ quay lại sau một RTT. Nếu sender chỉ gửi một lượng dữ liệu nhỏ rồi chờ xác nhận, link sẽ **nhàn rỗi trong phần còn lại của RTT**.

~~~mermaid
flowchart LR
    S["TCP sender\nGiới hạn bytes in-flight"] -->|"B bottleneck"| P["Đường truyền WAN\nRTT dài"]
    P --> R["TCP receiver\nACK + receive window"]
    R -->|"ACK sau một RTT"| S
~~~

Trong mô hình lý tưởng, lượng dữ liệu cần duy trì để giữ một bottleneck link bận trong **một RTT** là:

\[
\boxed{\mathrm{BDP}_{\mathrm{bits}} = B_{\mathrm{bits/s}} \times RTT_{\mathrm{s}}}
\]

\[
\boxed{\mathrm{BDP}_{\mathrm{bytes}} = \frac{B_{\mathrm{bits/s}}\times RTT_{\mathrm{s}}}{8}}
\]

Các công thức mô tả **một lượng dữ liệu đồng thời trên đường theo giả thiết capacity và RTT nhất định**. Với traffic nhiều flows, phần băng thông của từng flow và RTT đang vận hành có thể thay đổi theo queue. Đây là điểm xuất phát để đánh giá, không tự chứng minh throughput của một app.

### 4.2. Ví dụ 100 Mbit/s với RTT 80 ms

\[
\mathrm{BDP} = \frac{100\,000\,000 \times 0{,}080}{8}
= 1\,000\,000 \ \mathrm{bytes}
= 1\ \mathrm{MB} \approx 0{,}954\ \mathrm{MiB}.
\]

Nếu sender chỉ có thể giữ **64 KiB** chưa được ACK, trong mô hình một stream không bị giới hạn khác:

\[
T_{\text{window}} \approx \frac{65\,536\times 8}{0{,}080}
= 6\,553\,600\ \mathrm{bit/s}
\approx 6{,}55\ \mathrm{Mbit/s}.
\]

Dù bottleneck có thể cho 100 Mbit/s, **window 64 KiB** và RTT 80 ms có thể giới hạn stream chỉ còn xấp xỉ 6,55 Mbit/s. Không phải trường hợp nào cũng đạt đúng con số này: slow start, loss, pacing, CPU, receive window và ứng dụng còn ảnh hưởng.

### 4.3. Ví dụ 1 Gbit/s với RTT 100 ms

\[
\mathrm{BDP}=\frac{1\,000\,000\,000 \times 0{,}100}{8}
=12\,500\,000\ \mathrm{bytes}
=12{,}5\ \mathrm{MB}\approx 11{,}92\ \mathrm{MiB}.
\]

Trong trạng thái ổn định lý tưởng, sender cần có khả năng giữ ở mức xấp xỉ **12,5 MB bytes in-flight** để khai thác toàn bộ 1 Gbit/s với RTT 100 ms. Một TCP socket có effective window 1 MB thì trần ước lượng theo window là:

\[
T_{\text{window}}\approx \frac{1\,000\,000 \times 8}{0{,}100}
=80\ \mathrm{Mbit/s}.
\]

Đổi link thành 10 Gbit/s nhưng **không thay giới hạn window/RTT/CPU/loss** không làm trần 80 Mbit/s biến mất. Đó là lý do cần đo dữ liệu đang in-flight trước khi đề xuất mua thêm capacity.

### 4.4. BDP không bảo đảm có đủ throughput

Một sender có `cwnd` đủ lớn và receiver có `rwnd` đủ lớn cũng chưa chắc đạt capacity nếu:

- Ứng dụng không tạo đủ dữ liệu để gửi hoặc dùng protocol request/response tuần tự;
- CPU, TLS, disk, memory copy, NIC offload hay socket buffers khác là bottleneck;
- Network shaping/policing hoặc traffic chia sẻ làm available bandwidth thấp hơn;
- Packet loss, reordering hoặc ECN làm congestion controller hạ rate;
- RTT tăng vì queueing hoặc path thay đổi;
- Sender có giới hạn pacing, rate limit hoặc TCP implementation khác;
- Server đọc socket chậm, liên tục quảng cáo zero/small receive window.

Do đó phải kiểm tra **điều kiện cần** và **bằng chứng về nút cổ chai**, không coi BDP là một nút “tăng tốc” bằng một lệnh.

## 5. Công thức cửa sổ, RTT và throughput

### 5.1. Giới hạn gần đúng một dòng TCP

Nếu một connection chỉ cho nhiều nhất `W` bytes outstanding và ACK cần thời gian `RTT`:

\[
T_{\text{window, bytes/s}} \lesssim \frac{W}{RTT}
\]

hoặc:

\[
T_{\text{window, bits/s}} \lesssim \frac{8W}{RTT}.
\]

Nếu bottleneck capacity có thể dùng là `B`:

\[
T_{\text{achievable}} \lesssim \min \left(B,\frac{8W}{RTT}\right)
\]

Trong thực tế `W` phải hiểu là lượng sender **thực sự có thể giữ in-flight**, bị ràng buộc bởi **cwnd, receive window, application data và các cơ chế rate/pacing**. Đây là **ước lượng trần đơn giản**, không phải định lý mô tả chính xác mọi TCP/QUIC congestion controller và mọi network topology.

### 5.2. Ví dụ 256 KiB và 80 ms

\[
T_{\max}\approx\frac{262\,144\times8}{0{,}080}
=26\,214\,400\ \mathrm{bit/s}=26{,}2144\ \mathrm{Mbit/s}.
\]

Nếu thiết bị có đường 1 Gbit/s mà single TCP stream đứng ở 25–27 Mbit/s trên RTT gần 80 ms, đây là một **giả thuyết window-limited đáng kiểm tra**. Nó **không tự chứng minh** window limit: còn phải xem `cwnd`, `rwnd`, `bytes_acked`, `bytes_in_flight`, app writes, retransmissions và traffic shaping.

### 5.3. Tăng window có thể cải thiện trần nhưng không chữa packet loss

Nếu tăng effective window từ 256 KiB lên 2 MiB cùng RTT 80 ms:

\[
T_{\max}\approx\frac{2\,097\,152 \times8}{0{,}080}
=209{,}7152\ \mathrm{Mbit/s}.
\]

Đây là trần dựa cửa sổ, chưa vượt bottleneck thực và không bảo đảm TCP đạt tốc độ đó. Nếu actual congestion window bị loss hạ xuống 128 KiB, tăng receiver buffer 2 MiB có thể **không cải thiện throughput** vì nút thắt lúc này là congestion/loss, không phải receive window.

### 5.4. Tại sao giảm RTT giúp các workload nhạy latency?

Nếu giữ window 1 MB mà RTT từ 100 ms xuống 20 ms:

\[
T_{\text{window}}: 80\ \mathrm{Mbit/s} \rightarrow 400\ \mathrm{Mbit/s}.
\]

Thời gian một vòng request/response nối tiếp cũng có thể giảm theo RTT. **Nhưng RTT thấp không tạo thêm capacity**: nếu bottleneck chỉ 50 Mbit/s thì throughput vẫn chịu trần của đường đó. Cần phân biệt **latency optimization** với **capacity upgrade**.

## 6. Bảng BDP để ước tính nhanh

Các giá trị sau dùng đơn vị SI và RTT giả định ổn định:

| Bottleneck `B` | RTT | BDP (bytes) | BDP (xấp xỉ MiB) | Ý nghĩa |
| ---: | ---: | ---: | ---: | --- |
| 10 Mbit/s | 50 ms | 62.500 B | 0,060 MiB | Một flow cần khoảng 61 KiB outstanding |
| 100 Mbit/s | 80 ms | 1.000.000 B | 0,954 MiB | ~1 MB cần in-flight |
| 250 Mbit/s | 40 ms | 1.250.000 B | 1,192 MiB | 1,25 MB cho 250 Mbit/s |
| 1 Gbit/s | 20 ms | 2.500.000 B | 2,384 MiB | Link nhanh, path ngắn |
| 1 Gbit/s | 100 ms | 12.500.000 B | 11,921 MiB | Link nhanh, path xa |
| 10 Gbit/s | 20 ms | 25.000.000 B | 23,842 MiB | Yêu cầu nhiều bytes đồng thời |
| 10 Gbit/s | 100 ms | 125.000.000 B | 119,209 MiB | Không thể giả sử mỗi TCP flow đạt ngay |

Cần chú ý: BDP ở bảng dùng `B` như **bottleneck rate** giả định. Nếu một link 10 Gbit/s nhưng app chỉ được shaping 200 Mbit/s thì BDP của **rate khả dụng cho flow** ở RTT 100 ms chỉ khoảng 2,5 MB, không phải 125 MB. Không lấy port NIC 10 Gbit/s làm tốc độ bottleneck end-to-end mà chưa có bằng chứng.

## 7. “Dữ liệu đang bay” chính xác là gì?

### 7.1. Sent, ACKed và flight size

Trong một chiều TCP, lượng bytes chưa được xác nhận gần đúng bằng:

\[
\mathrm{FlightSize} \approx \mathrm{SND.NXT}-\mathrm{SND.UNA}
\]

sau khi tính sequence arithmetic và không dùng phép trừ thô sai tại wrap. `SND.NXT` là next sequence to send, `SND.UNA` là sequence chưa được acknowledged thấp nhất. Một số bytes trong bộ nhớ ứng dụng hoặc kernel send queue **chưa phát ra** không phải tất cả đều là flight size. Các sequence SYN/FIN cũng dùng sequence space nhưng với mục tiêu throughput tập trung vào bytes data.

**Dữ liệu in-flight** theo ngôn ngữ vận hành thường là bytes đã phát nhưng chưa ACK, bao gồm cả những bytes có thể đã nằm trong buffer receiver nhưng ACK chưa quay về. Nó không đồng nghĩa có đúng từng byte đó đang ở giữa dây cáp tại một thời điểm.

### 7.2. Ba giới hạn đồng thời

~~~mermaid
flowchart TD
    A["Ứng dụng có bytes để gửi"] --> S["TCP sender / pacing"]
    C["Congestion window cwnd"] --> S
    R["Receiver window rwnd"] --> S
    S --> N["Flight size & bytes đã ACK"]
    N --> B["Throughput quan sát được"]
~~~

Khi sender có đủ dữ liệu:

\[
\mathrm{FlightSize} \lesssim \min(\mathrm{cwnd},\mathrm{rwnd}_{\text{khả dụng}})
\]

đó là trực giác hữu ích; **không phải mô hình toàn bộ TCP state machine**. Rwnd có thể phụ thuộc bytes outstanding và receiver advertisement mới nhất; pacing/burst limits cũng ảnh hưởng. Nên dùng kernel telemetry (ví dụ `ss -ti`) và phân tích trace để kiểm tra thay vì tính chính xác cwnd chỉ từ một cột trong Wireshark.

### 7.3. ACK clock và continuous transfer

Khi receiver ACK dữ liệu, sender có thể đưa tiếp dữ liệu mới vào mạng, tạo **ACK clock**. Nếu luôn có khoảng trống vì sender phải chờ toàn bộ một lô nhỏ được ACK rồi mới gửi tiếp, throughput bị giới hạn theo RTT. Một connection giữ nhiều segments outstanding giúp bận đường đi; tuy nhiên gửi burst quá nhanh vào queue có thể tạo drops và tăng RTT. Cần **đủ bytes in-flight nhưng rate/pacing phù hợp**.

## 8. Receive window, congestion window và window scaling

### 8.1. Receive window (rwnd): receiver có đọc kịp không?

TCP receiver quảng cáo cửa sổ nhận qua TCP Window field (có scaling nếu đàm phán). Nếu ứng dụng server đọc socket chậm, receive buffer đầy và receiver giảm advertised window hoặc gửi **Zero Window**, sender phải ngừng/giảm gửi dù WAN có capacity cao.

Quan sát thường gặp:

~~~text
Server -> Client: ACK, advertised window=0
Client -> Server: Zero Window Probe (tùy stack)
Server -> Client: Window Update, window>0
Client -> Server: Data resumed
~~~

Đây là **receiver backpressure**, không đủ bằng chứng link WAN thiếu bandwidth. Phải xem receive queues, application read loop, CPU/disk/DB, TLS processing và socket buffer policy. Chỉ tăng buffer mà application không đọc có thể biến stall sớm thành stall muộn.

### 8.2. Congestion window (cwnd): sender suy đoán mạng có chịu được tải?

Cwnd là giới hạn do congestion control của sender duy trì, dựa trên ACK, loss, ECN và thuật toán. Với CUBIC, BBR hay controller khác, tiến trình tăng/giảm window và pacing có thể khác nhau. Không giả định “mất một gói là cwnd luôn giảm một nửa” trên mọi hệ TCP hiện đại.

Wireshark thường thấy receive window trong header và phân tích **bytes-in-flight**, nhưng **không có TCP field trực tiếp mang cwnd của sender**. `ss -ti` trên Linux có thể hiển thị `cwnd`, `rtt`, `rto`, `mss`, `retrans` và các trường khác tùy kernel/protocol/socket.

### 8.3. Window scaling là lựa chọn được đàm phán khi SYN

TCP Window field gốc có độ rộng 16 bit, giá trị tối đa 65.535. TCP Window Scale option trong SYN/SYN-ACK cho phép biểu diễn receive window lớn hơn khi cả hai đầu hỗ trợ, với shift được áp theo quy tắc của TCP. Vì thế:

~~~text
Raw TCP Window = 32768
Window scale factor = 2^4 = 16
Effective advertised window ≈ 524288 bytes
~~~

Đây là ví dụ minh họa khi scaling áp được. Nếu PCAP bắt đầu giữa stream, không thấy SYN/SYN-ACK thì Wireshark có thể **không biết scaling factor**; không kết luận recv window chỉ 32 KiB từ một raw field đơn lẻ. Window scaling là thông số **receive-window signaling**, không tăng cwnd trực tiếp.

### 8.4. BDP không phải “đặt tcp_rmem bằng BDP là xong”

TCP autotuning có thể tự tăng receive/send buffers theo tải, nhưng giá trị giới hạn kernel, per-socket policy, application `SO_RCVBUF`/`SO_SNDBUF` và memory pressure có thể thay đổi kết quả. Không viết công thức BDP rồi áp một lệnh `sysctl` toàn host trên production: cần xác định **giới hạn nào thật sự bị chạm**, mức dùng bộ nhớ dự kiến, số connections và rủi ro hồi quy. Một hệ có 20.000 sockets đồng thời với buffer lớn có thể gây áp lực RAM nghiêm trọng.



## 9. RTT: độ trễ cơ sở, dưới tải và thời gian xếp hàng

RTT phụ thuộc propagation, packet serialization, queueing, xử lý tại host/thiết bị và cả **đường đi lẫn đường về**. Một nửa RTT không chắc là độ trễ một chiều vì routing bất đối xứng. RTT từ `ping` ICMP, TCP ACK, TLS handshake và HTTP latency **không đồng nhất**: điểm đo, queue, QoS, server processing và protocol khác nhau.

Giả sử:

~~~text
Không tải: min=18 ms, median=20 ms, p95=24 ms
Đang tải: min=19 ms, median=130 ms, p95=430 ms
~~~

Sự tăng lớn trong p95 dưới tải dù min gần cố định gợi ý **queueing/bufferbloat** hoặc thiết bị xử lý chậm, chưa chứng minh route vật lý dài hơn. Ping 10 mẫu không mất gói cũng không loại trừ TCP retransmissions trong workload thật.

### 9.1. Base BDP và loaded BDP

Với bottleneck 100 Mbit/s:

\[
BDP_{20ms} =100\,000\,000\times0{,}020/8=250\,000\ \mathrm{B}.
\]

Khi loaded RTT tăng 120 ms:

\[
BDP_{120ms}=1\,500\,000\ \mathrm{B}.
\]

**Chênh 1,25 MB có thể nằm trong queue**, không phải số bytes “cần nhồi thêm” để cải thiện chất lượng. BDP với base/min RTT là tham chiếu để giữ bottleneck bận mà không cố tạo queue dư. Loaded RTT phản ánh cả queue chờ; tăng in-flight không kiểm soát có thể làm p95 xấu đi.

### 9.2. HTTP latency không phải TCP RTT

`curl time_total` có thể bao gồm DNS, TCP, TLS, server wait, upload/download và các proxy. Không dùng HTTP p95=400 ms làm RTT khi app query DB mất 350 ms. Tách network RTT và application/queue timing bằng đúng chặng đo.

## 10. Queueing delay, bufferbloat và mất cân bằng tốc độ

Nếu FIFO bottleneck phát `B` bit/s, có `Q` bytes đang xếp hàng, delay thêm gần đúng:

\[
D_\mathrm{queue} \approx \frac{8Q}{B}.
\]

Ví dụ queue 1,25 MB ở 100 Mbit/s:

\[
8\times1\,250\,000/100\,000\,000=0{,}1\ s=100\ ms.
\]

Nếu source đẩy 130 Mbit/s vào chặng chỉ có 100 Mbit/s trong 0,5 s, queue có thể tích thêm lý tưởng:

\[
(130-100)\times 10^6\times0{,}5/8=1\,875\,000\ \mathrm{B}.
\]

Số này bỏ qua drops, scheduling, traffic cạnh tranh và ACK clock; không dùng như dự đoán chính xác mọi router. Nhưng nó giải thích tình huống **throughput cao và latency cũng cao** mà không cần packet loss liên tục.

Buffer quá ít có thể drop burst; buffer quá lớn có thể khiến tail latency tăng. AQM/QoS như FQ-CoDel/CoDel/RED/ECN có thể giúp một số môi trường quản lý queue, nhưng phải biết bottleneck thực và đo queue stats/counters; không bật hoặc resize queue trên production chỉ vì một con số BDP.

## 11. Packet loss, SACK và congestion recovery trong đường dài

TCP sender giữ nhiều bytes outstanding; nếu một khoảng sequence bị mất, cumulative ACK dừng ở byte thiếu, SACK có thể báo các khoảng phía sau đã nhận. Sender retransmit/recover và controller thay đổi cwnd/pacing theo ACK, loss, ECN hoặc rate estimation.

- `TCP Retransmission` và `Duplicate ACK` trong Wireshark là heuristics, không tự chứng minh cáp hỏng. So Seq/Ack/SACK tại sender và receiver, kiểm tra capture drops/offload.
- RTT dài khiến vòng phản hồi/recovery dài hơn; throughput có thể thấp dù receiver window lớn vì **cwnd không duy trì gần BDP**.
- Thuật toán CUBIC, BBR và các phiên bản congestion control khác xử lý loss/ECN/rate khác nhau; không áp công thức `MSS/(RTT×√loss)` như định luật cho mọi TCP/QUIC flow.

| Giới hạn | Chỉ báo | Cần điều tra |
| --- | --- | --- |
| Receiver-limited | Advertised window nhỏ, Zero Window kéo dài | Application read, buffers, DB/disk |
| Congestion-limited | cwnd/delivery_rate thấp, retrans, ECN, queue drops | Bottleneck, policing, congestion |
| Application-limited | Không có bytes chờ gửi, CPU/disk/server processing | Pipeline, serialization, request concurrency |
| Shaper/policer | Tốc độ plateau gần đúng policy, qdisc/flow counters | QoS, service cap, traffic class |
| Host resource | CPU/softirq/TLS/IRQ/storage cao | Host profiling và NIC telemetry |

Một stream có thể chuyển giữa các trạng thái theo thời gian; lấy một snapshot không đủ để chẩn đoán sustained throughput.

## 12. Little's Law: request concurrency không phải TCP bytes in-flight

Trong hệ ổn định, với đơn vị và cửa sổ nhất quán:

\[
L=\lambda W.
\]

Ở đây `L` là số requests trung bình đang ở trong hệ thống; `λ` là requests/s; `W` là thời gian một request nằm trong hệ (s).

Ví dụ 500 requests/s với average response time 120 ms:

\[
L=500\times0{,}120=60\ \text{requests đang thực hiện}.
\]

Đây là **application concurrency**, không phải BDP. Không biến 60 requests thành 60 TCP packets khi chưa biết payload và socket mapping.

Một client chỉ gửi request kế tiếp sau khi request trước xong và mỗi request mất 100 ms chỉ đạt xấp xỉ **10 requests/s** trong mô hình tuần tự, dù link 1 Gbit/s. Có thể tối ưu bằng batching/caching/parallel work khi hợp đồng nghiệp vụ cho phép; tuy nhiên tăng concurrency vô hạn có thể quá tải backend, tạo queue và làm p95 xấu đi.

| Vấn đề | Công thức và đơn vị |
| --- | --- |
| Bytes trên đường để không idle bottleneck | `B × RTT / 8` (bytes) |
| Tốc độ bị window `W` giới hạn | `8W/RTT` (bit/s) |
| Requests trung bình in progress | `RPS × response time` (requests) |
| Transfer 1 MB trên 100 Mbit/s lý tưởng | `1\,000\,000×8/100\,000\,000=80 ms` |

Serialization time 80 ms còn thiếu RTT, TLS, server work và overhead. Các thành phần có thể chồng lấp nên không cộng mù quáng biểu đồ timing.

## 13. RTT trong TCP/TLS/HTTP/gRPC

TCP connection mới thông thường cần khoảng 1 RTT cho three-way handshake. TLS 1.3 full handshake thông thường có thể cần 1 RTT TLS tiếp theo (không tính processing, resumption, 0-RTT, TFO và QUIC). HTTP request/response lại có lượt trao đổi, serialization và server processing. Không khẳng định mọi HTTPS connection luôn có đúng “2 RTT” overhead.

Một trang phải chờ **5 API requests tuần tự** mà mỗi lượt cần 1 RTT 100 ms có thể tiêu tốn xấp xỉ 500 ms chỉ cho các vòng phụ thuộc. Mua thêm capacity không xóa các dependency. Giảm round trips, caching, coalescing, colocating backend hoặc song song hóa nghiệp vụ độc lập có thể hợp lý hơn, nhưng phải bảo đảm auth và consistency.

HTTP/2/gRPC cho nhiều logical streams trên **một TCP connection**. Chúng cùng congestion window và receive window của kết nối đó; 100 gRPC RPCs không đồng nghĩa 100 TCP congestion windows. HTTP/3/QUIC trên UDP có flow/congestion control riêng và giảm một số head-of-line blocking giữa streams, nhưng không thoát khỏi bandwidth/RTT/loss/CPU.

- Interactive API: ưu tiên p95/p99, number of round trips, queueing và server work.
- Bulk transfer: quan tâm sustained goodput, bytes-in-flight, cwnd/rwnd, loss và CPU/storage.
- Streaming và gaming: ưu tiên jitter, deadline, loss và stability, không nhất thiết saturate link.

## 14. Single-flow và multi-flow đo điều gì?

Giả sử cùng WAN: một TCP flow đạt 100 Mbit/s, bốn flows đồng thời đạt tổng 380 Mbit/s, link bottleneck khoảng 500 Mbit/s. Điều đó **gợi ý aggregate capacity chưa bị khai thác hết bởi một flow**, nhưng chưa chứng minh single flow bị giới hạn bởi receive window. Có thể còn cwnd growth, policer theo flow, ECMP path hashing, source CPU core, server resource hay application serialization.

Mỗi TCP connection thường có congestion state riêng. N flows có thể tăng tổng in-flight nhưng cũng tranh queue, tạo congestion và ảnh hưởng fairness. Tương tự HTTP/2 100 streams trên một TCP connection **không giống** iperf3 `-P 100` connections. Khi so kết quả ghi:

~~~text
số TCP sockets
số HTTP2/gRPC streams
số app requests concurrent
traffic cap, duration, source/dest/route
CPU / TLS / disk / memory metrics
RTT/cwnd/rwnd/retrans theo từng socket
~~~

Một phép thử nhiều flows đạt capacity không có nghĩa app thật dùng một connection sẽ đạt con số đó.

## 15. Baseline cần đo trước khi tối ưu

~~~text
SERVICE: file-upload-api, workload test đã được phê duyệt
CLIENT / SERVER: OS, CPU, NIC, IP/port, interface, namespace
PATH: client -> ISP/VPN -> edge -> backend, có NAT/proxy?
UTC WINDOW: idle, under-load, post-change
CAPACITY: link plan, bottleneck thực, shaping/QoS, mỗi chiều
RTT: min/median/p95 idle và loaded, sampling đủ
TCP: RTT/RTO/MSS/cwnd/rwnd/in-flight, retrans, ACK, pacing
NETWORK: interface drops, qdisc/queue metrics, ECN, MTU/PMTU
APP: payload hữu ích, goodput, duration, p95/p99, error rate
TEST: source, target/port, duration, concurrency, traffic cap
SECURITY: permission, blast radius, rollback, owner
~~~

Không trộn RTT `ping` tới router văn phòng, speedtest tới máy chủ ISP và tốc độ HTTP qua VPN vào cùng công thức BDP. Với reverse proxy/CDN/LB terminate TCP, phân tích từng **TCP leg** riêng (client→proxy và proxy→origin): mỗi leg có RTT, congestion state, receive window và bottleneck riêng.

## 16. Linux: quan sát route, socket, interface và queue

~~~bash
date -u +%FT%TZ

# Đọc route trong namespace thật của workload.
ip route get 203.0.113.20
ip -6 route get 2001:db8::20

# ICMP RTT tham khảo nếu endpoint cho phép; không thay RTT TCP.
ping -c 10 -i 1 203.0.113.20

# Socket metrics và connection states.
ss -tinm
ss -tan state established

# Read-only counters theo interface thật, thay eth0 cho phù hợp.
ip -s link show dev eth0
tc -s qdisc show dev eth0

# Nếu công cụ có sẵn và được quyền.
sudo ethtool -S eth0
~~~

`ss -tinm` tùy kernel có thể hiện `rtt`, `rto`, `cwnd`, `ssthresh`, `mss`, `delivery_rate`, `pacing_rate`, `retrans`, `bytes_acked`, `rcv_space` và `skmem`. `cwnd` thường được hiển thị theo **số MSS-sized segments**, không phải bytes. Không suy `cwnd` chỉ từ Window field của Wireshark: đó là advertised receive window.

Interface counters có background traffic và offload, nên delta bytes không tự là goodput của đúng socket. `tc -s qdisc` chỉ quan sát Linux-managed queues; queue trong switch/modem/ISP không nằm ở đó. Một snapshot 1 s cũng không mô tả toàn bộ transfer 10 phút: cần số liệu theo **timeline, hướng và 5-tuple**.

## 17. Đo throughput với iperf3 nhưng không gây nghẽn production

**Iperf3 là công cụ tạo tải thực.** Chỉ chạy trên máy test được phép, có owner và rate/time cap. Thử tải trên public IP chưa được ủy quyền, saturate link shared hay scan servers không thuộc phạm vi là không phù hợp. Server phải được dựng trên thiết bị lab/test được phê duyệt và có firewall đúng phạm vi.

~~~bash
# Trên máy nhận test, chỉ khi đã được phê duyệt.
iperf3 -s -B 192.0.2.20 -p 5201

# Trên máy gửi test (thay bằng IP test thật):
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 1 -O 2

# Test chiều ngược server -> client; -R không tự đổi network security policy.
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 1 -O 2 -R

# Nhiều TCP flows chỉ khi owner cho phép và có capacity dư.
iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 4 -O 2

# UDP pacing theo mục tiêu thấp có giới hạn; phải hiểu tác động.
iperf3 -c 192.0.2.20 -p 5201 -u -b 5M -t 10
~~~

Các địa chỉ tài liệu không kết nối được trong Internet thật; thay IP lab. `-O 2` lược bỏ warm-up khỏi khoảng báo cáo theo cách iperf3 triển khai, không khiến TCP “bỏ slow start” về mặt vận hành. TCP `-P 4` là bốn streams/connections, khác HTTP/2 streams. UDP `-b 5M` là target send rate ở công cụ, không chắc nhận đủ 5 Mbit/s; kiểm tra receiver report/loss/jitter.

**Đọc output:** chú ý sender và receiver rate, bytes, retransmission count, test direction, measured interval, CPU utilization và các cảnh báo. TCP retrans count do iperf3 xuất ra có thể phụ thuộc khả năng kernel/API, không tương đương tất cả network packets bị drop. Iperf3 đo transport traffic, không đo full HTTP/TLS/app goodput; nếu app thực có proxy/TLS/DB, phải đo thêm tại tầng ứng dụng.

Nếu target link chỉ 20 Mbit/s đang chạy dịch vụ critical, **không thử mặc định saturate 10 giây**. Chọn lab/reduced rate/cohort; tăng tải từng bước với giám sát và tiêu chí dừng.



## 18. Wireshark: quan sát ACK, in-flight bytes và receive window

### 18.1. Chọn đúng TCP stream và điểm đo

Để suy BDP/flight size từ PCAP, cần đúng 5-tuple, source/destination sau NAT, hai chiều data và ACK, đủ handshake nếu muốn đọc window scaling, và kiểm tra capture drops/offload. Wireshark `tcp.stream` là chỉ số trong một file, không phải ID trên wire. Nếu có proxy terminate TCP thì client→proxy và proxy→origin là **hai TCP legs** có Seq/Ack/cwnd khác nhau.

~~~wireshark
tcp.stream == 7
tcp.stream == 7 && tcp.len > 0
tcp.stream == 7 && tcp.analysis.retransmission
tcp.stream == 7 && tcp.analysis.duplicate_ack
tcp.stream == 7 && tcp.analysis.zero_window
~~~

Đây là **display filters**, không phải capture BPF. Trước khi lọc `tcp.stream == 7` phải chọn flow đúng và xác định index thực trong capture. Với capture filter có thể dùng `tcp and host 198.51.100.20 and port 443` nếu đây là test target đã được phép.

### 18.2. Bytes in-flight bằng data chưa ACK

~~~text
C -> S Seq=1001 Len=1000  (bytes 1001..2000)
C -> S Seq=2001 Len=1000  (bytes 2001..3000)
S -> C Ack=1001           (chưa xác nhận data 1001..3000)
Outstanding data ~2000 bytes
S -> C Ack=3001           (xác nhận liên tục tới byte 3000)
Outstanding data ~0 nếu chưa phát thêm
~~~

Đây là logic đơn giản hóa; ACK có thể bị trễ/mất, SACK có thể xác nhận khoảng không liên tục và capture có thể mất frames. `tcp.analysis.bytes_in_flight` (nếu Wireshark phiên bản đang dùng có) **là ước lượng từ capture**, không phải kernel `cwnd`. Window field trong TCP header là **receiver-advertised window**, không phải sender cwnd.

### 18.3. RTT của ACK và ảnh hưởng capture

`tcp.analysis.ack_rtt` nếu được suy ra từ đúng ACK có thể giúp ước lượng RTT tại một vantage, nhưng retransmission ambiguity, delayed ACK, capture drop, timestamp offset và NIC offload làm sai số tăng. Không từ một frame RTT đo chính xác one-way latency.

Nếu capture thiếu SYN/SYN-ACK, Wireshark có thể không biết window scale. Một raw Window=32768 không thể kết luận effective window đúng 32 KiB. Nếu receiver có `Zero Window`, xem app read queues; không đồng nhất với congestion window thấp do loss.

## 19. Đo application goodput, DNS/TCP/TLS và server time

Dùng HTTP GET read-only hoặc một test object được phê duyệt:

~~~bash
curl --retry 0 --connect-timeout 3 --max-time 30 \
  -sS -o /dev/null \
  -w 'ip=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s downloaded=%{size_download}B speed=%{speed_download}Bps\n' \
  https://files.example.com/test-object
printf 'curl_exit=%s\n' "$?"
~~~

Các trường `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là các **mốc tích lũy**; không cộng chúng để tạo một total khác. `speed_download` theo bytes/s được cURL tính, không là toàn bộ wire rate. `remote_ip` có thể chỉ là CDN/VIP/forward proxy; muốn đo origin thì phải xác minh path.

Ví dụ tải 100 MB data hữu ích trong 12,5 s:

\[
G=\frac{100\,000\,000\times8}{12{,}5}=64\ \mathrm{Mbit/s}.
\]

Đây chỉ là average goodput theo khoảng test, không chứng minh bottleneck capacity=64 Mbit/s nếu setup, server wait hay cache miss chiếm phần lớn thời gian. Cần tách transfer phase và thử object đủ lớn, song song với CPU/proxy/DB telemetry.

Không dùng `-k` để bỏ TLS certificate verification rồi tuyên bố ứng dụng khỏe. `http_code=000` cần stderr/exit code; cURL mặc định có thể trả exit 0 cho HTTP 503 nếu không bật tùy chọn HTTP failure, nên lưu cả HTTP status và request outcome.

## 20. Windows: quan sát adapter và TCP policy bằng lệnh chỉ đọc

~~~powershell
ping -n 10 198.51.100.20
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established
Get-NetAdapterStatistics
netsh interface tcp show global
curl.exe --retry 0 --connect-timeout 3 --max-time 30 -sS -o NUL -w "code=%{http_code} total=%{time_total}s speed=%{speed_download}Bps\n" https://files.example.com/test-object
~~~

`Test-NetConnection` xác minh TCP connection trong phạm vi test, **không đo TLS/HTTP goodput**. `Get-NetAdapterStatistics` cho counters toàn adapter, không riêng ứng dụng. `netsh interface tcp show global` đọc thiết lập, không thay đổi. Dùng `curl.exe` để tránh alias `curl` trong một số PowerShell versions. Đường dẫn sink output `NUL` thuộc Windows; lệnh và counters có thể khác theo build.

Không thay TCP autotuning/receive window trên toàn Windows fleet chỉ vì một `speedtest` thấp.

## 21. Phép thử có kiểm soát: một flow, nhiều flow và mỗi chiều

Trước khi chạy `iperf3` hoặc HTTP load test, cần chốt:

| Biến | Thiết lập cần ghi |
| --- | --- |
| Test source/destination | IP thật, đúng namespace, port, region và route |
| Protocol | TCP iperf3, UDP iperf3 hay HTTPS thực; không gộp |
| Duration / warm-up | Cửa sổ đủ dài nhưng được owner duyệt |
| Parallelism | 1 TCP socket, sau đó 2 hoặc 4 nếu có quyền |
| Direction | Upload client→server và download/reverse riêng |
| Rate cap | Giới hạn không ảnh hưởng khách hàng dùng chung link |
| Metrics | RTT idle/loaded, bytes/time, retrans/queue, CPU/disk |
| Stop criteria | p95/loss/drops vượt ngưỡng, user traffic bị ảnh hưởng |

**Ví dụ dữ liệu giả định:**

~~~text
Test A: 1 TCP connection, 10s -> 95 Mbit/s
Test B: 4 TCP connections, 10s -> 365 Mbit/s aggregate
Test C: HTTPS upload ứng dụng, 1 connection -> 68 Mbit/s
RTT min gần 85 ms, server NIC negotiated 1 Gbit/s
~~~

Điều này cho thấy nhiều flows tận dụng aggregate capacity cao hơn một flow, nhưng **không tự chứng minh** single-flow bị receive-window limit. Có thể còn per-flow policer, cwnd growth, packet loss, TLS CPU, app serialization hoặc disk. Đo `cwnd`, `rwnd`, retrans, CPU và app metrics trước khi sửa.

Nếu link chiều upload và download có QoS hoặc path khác nhau, so `iperf3 -R` với thử nghiệm thông thường trên endpoint lab được phép. Một kết quả iperf3 không đại diện full HTTPS path qua CDN, WAF, TLS và backend.

## 22. Quy trình chẩn đoán 10 bước

1. **Xác định workload:** file transfer lớn hay interactive API? Ghi SLO goodput/latency/p95/p99, số errors và triệu chứng cụ thể.
2. **Khoanh vùng:** client, ISP, region, source/target, chiều upload/download, proxy/VPN/CDN, protocol và UTC.
3. **Kiểm tra DNS/route:** actual A/AAAA destination, path, MTU/tunnel/QoS, NAT/route đi-về và endpoint.
4. **Đo RTT và capacity:** idle min RTT, loaded RTT, bottleneck/shaping rates trên đúng đường; không lấy NIC 10 Gbit/s làm network capacity toàn tuyến.
5. **Tính BDP có đơn vị:** `B×RTT/8`, dùng base RTT và rate có cơ sở; ghi bytes và MiB.
6. **Đọc TCP state theo thời gian:** send app data, `cwnd`, advertised receive window, socket queues, bytes in flight, loss/ECN, pacing, delivery.
7. **Thử single vs parallel có giới hạn:** so một flow và 2/4 flows ở lab, đo reverse, không gây saturation ngoài approval.
8. **Tách app và network:** TLS CPU, app read/write/DB, HTTP timing, receive backpressure, queue/packet drops, proxy separate TCP legs.
9. **Thay đúng một biến khi có thể:** fix loss/route/PMTU/QoS, buffer policy có scope, batching/concurrency hoặc nâng capacity chỉ khi chứng minh.
10. **Canary/rollback và nghiệm thu:** so same-source/same-load goodput, loaded RTT, retrans, CPU/RAM, HTTP/gRPC errors và latency p95/p99.

Một thay đổi có thể cải thiện goodput nhưng làm p99 và queueing xấu hơn. Nghiệm thu phải dựa vào **mục tiêu người dùng**, không chỉ tốc độ trong một bài test.

## 23. Ma trận triệu chứng và giả thuyết

| Triệu chứng | Giả thuyết cần kiểm | Bằng chứng phân biệt |
| --- | --- | --- |
| Link 1 Gbit/s, single TCP ~25 Mbit/s, RTT 80 ms | Effective flight size ~256 KiB | cwnd/rwnd/flight, sender backlog, no-loss evidence |
| 4 TCP flows nhanh hơn một flow nhiều lần | Per-flow limit hoặc cwnd/congestion dynamics | Socket state, flow shaping, CPU, path |
| Loaded RTT 20→300 ms khi traffic tăng | Bufferbloat/queueing | Qdisc/router queues, ECN, ingress/egress rate |
| TCP receive zero-window lâu | App receiver đọc chậm | Socket queues, disk/DB/CPU |
| Data retrans/SACK gaps | Loss/reordering/recovery | PCAP hai phía, NIC/switch drops |
| TCP ACK request nhanh, response chậm | App/backend wait | Traces, DB/worker queue, HTTP TTFB |
| Iperf3 TCP nhanh, HTTPS chậm | TLS/app/proxy/disk hoặc path khác | Cùng endpoint/route, CPU, HTTP timing |
| Một chiều nhanh, chiều ngược chậm | QoS/path/host asymmetry | Reverse test, counters mỗi chiều |
| DNS chậm, transfer khi đã connect nhanh | DNS/cache/DoH/CNAME path | Resolver logs, TTL, reused connections |
| HTTP/2/gRPC timeout dù TCP tốt | L7 stream flow control, backend/timeout | grpc-status, upstream/sidecar logs |
| Tăng gói capacity mà app không nhanh | Bottleneck không phải link rate | Flight/window/loss/CPU/app concurrency |
| Tăng buffer rồi p99 xấu | Queue/backpressure bị đẩy dài hơn | Loaded RTT, queue delay, resource counters |



## 24. Tình huống A — WAN 1 Gbit/s, RTT 100 ms, single TCP chỉ khoảng 40 Mbit/s

**Bối cảnh giả định:** ứng dụng truyền object lớn giữa hai DC. Nhà mạng cung cấp 1 Gbit/s và phép thử aggregate được ước tính gần capacity, nhưng một stream liên tục chỉ đạt 40–45 Mbit/s.

~~~text
WAN bottleneck capacity: ~1 Gbit/s (đã đo cùng path)
Idle/base RTT: 100 ms
Application: streaming data liên tục, không có app pause đáng kể
Single TCP goodput: 42 Mbit/s
Sender cwnd: đủ lớn, theo telemetry
Receiver-advertised window hiệu lực: ~512 KiB
Retransmissions: thấp trong cửa sổ đo
~~~

**Bước tính:**

\[
BDP = 1\,000\,000\,000 \times0{,}100/8
=12\,500\,000\ \mathrm{B}=12{,}5\ \mathrm{MB}.
\]

Window 512 KiB:

\[
T_\mathrm{window}\approx \frac{524\,288\times8}{0{,}100}
=41{,}94304\ \mathrm{Mbit/s}.
\]

Kết quả 42 Mbit/s **phù hợp** với giả thuyết receiver-window-limited. Nhưng phù hợp số học chưa đủ để khẳng định: phải xác minh thật sự socket bị receive-window limit, không phải `cwnd`, shaping hay CPU cũng có giới hạn ở mức tương tự.

**Điều tra:** bắt SYN để đọc Window Scale, kernel socket `rcv_space`/receive queue, application read speed, autotuning/`SO_RCVBUF`, available host memory và thử single-flow dưới tải ổn định. Khi tăng receive window cho **đúng app cohort**, giám sát memory per socket, retrans, p95 và host pressure.

**Khắc phục có kiểm soát:** chỉ khi đã chứng minh receive-window bottleneck, điều chỉnh app/socket/kernel policy có phạm vi, có owner/rollback. Không đặt toàn host buffer 125 MB mỗi socket theo capacity 10 Gbit/s chưa đo. **Xác minh:** flight/throughput tăng, không gây memory exhaustion hoặc latency regression.

## 25. Tình huống B — RTT dài và congestion window không tăng ổn định

**Bối cảnh giả định:** site branch tải file qua path 500 Mbit/s, idle RTT 40 ms. Receive window đủ lớn, nhưng single stream khoảng 60–90 Mbit/s và có cụm TCP retransmissions khi traffic cạnh tranh tăng.

**Bước tính:**

\[
BDP=\frac{500\,000\,000\times0{,}040}{8}
=2\,500\,000\ \mathrm{B}=2{,}5\ \mathrm{MB}.
\]

Giả sử sender cwnd chỉ ổn định quanh 200 KiB trong một pha:

\[
T_{\text{cwnd estimate}}\approx
\frac{204\,800\times8}{0{,}040}=40{,}96\ \mathrm{Mbit/s}.
\]

Đây chỉ là trần cửa sổ tại **một thời điểm**; goodput trung bình 60–90 Mbit/s có thể xuất hiện khi cwnd biến thiên cao hơn vào các pha khác. Không dùng snapshot 200 KiB để giải thích toàn bộ 10 phút nếu chưa lấy timeline.

**Dấu hiệu:** `ss -ti` cho cwnd/delivery_rate biến đổi, receiver window không phải nút thắt, PCAP có SACK gaps/retransmission; router queue drops/policer event khớp thời điểm.

**Kết luận có điều kiện:** có thể là congestion/loss/policer, không nên vội tăng TCP receive buffer. **Xác minh:** điều tra chặng có loss/ECN/policing, đo lại single-flow, loaded RTT, retransmissions và app goodput cùng load; điều chỉnh QoS/routing chỉ khi có chứng cứ.

## 26. Tình huống C — Link 100 Mbit/s đạt đủ throughput nhưng p99 rất xấu

**Bối cảnh giả định:** văn phòng upload backup tốc độ gần 100 Mbit/s, đồng thời họp video bị delay lớn. Không có nhiều retransmission nhưng loaded ping p95 tăng từ 20 lên 250 ms.

Giả sử queue đạt khoảng 2 MB ở chặng 100 Mbit/s:

\[
D_{\mathrm{queue}}\approx\frac{2\,000\,000\times8}{100\,000\,000}
=0{,}16\ \mathrm{s}=160\ \mathrm{ms}.
\]

**Diễn giải:** bottleneck đang đầy và queue dài, throughput không nhất thiết thấp. Nếu chỉ nhìn tốc độ download, dễ tuyên bố “mạng vẫn tốt”; nhưng SLO interactive bị vi phạm. Dữ liệu queue 2 MB trong ví dụ là giả định, cần đo qdisc/router/ISP telemetry hoặc ước lượng qua loaded RTT và path.

**Khắc phục:** xác định bottleneck/traffic classes, cân nhắc shaping sát đúng capacity, fair queuing/AQM hoặc lịch backup nếu phù hợp. Không “tăng TCP buffers để nhanh hơn” khi lỗi chính là queueing delay. **Hậu kiểm:** backup vẫn đạt goodput phù hợp, p95/p99 video/HTTP giảm, queue drop/ECN và fairness được theo dõi.

## 27. Tình huống D — Đường truyền còn trống nhưng ứng dụng không phát đủ dữ liệu

**Bối cảnh giả định:** upload API sử dụng HTTPS, link được đo có khả năng 200 Mbit/s, RTT 15 ms, nhưng app upload chỉ 8 Mbit/s. `iperf3` TCP từ cùng nguồn tới test receiver được phép gần 180 Mbit/s; server app logs cho thấy đọc dữ liệu từ disk/DB chậm và socket send queue thường rỗng.

**Bằng chứng:** sender không luôn có bytes outstanding, CPU/serialization/disk wait cao; network queue/drops và TCP retrans thấp. `iperf3` path có thể không đi cùng TLS proxy; phải xác minh cả route trước khi loại trừ network hoàn toàn.

**Suy luận:** tăng network link rate không cải thiện nếu app chỉ cấp 1 MB/s data. BDP không tạo bytes cho application; `cwnd` lớn nhưng flight size thấp là dấu hiệu sender có thể đang **application-limited**.

**Khắc phục:** profile app producer/streaming, tránh synchronous disk read hoặc DB waits trong upload path khi kiến trúc cho phép; cân nhắc batching có kiểm soát. **Xác minh:** app emits đủ data, goodput và error rate cải thiện trên cùng HTTPS workflow, CPU/RAM và backpressure không tăng nguy hiểm.

## 28. Tình huống E — API nhiều lượt RTT, tăng bandwidth không cải thiện

**Bối cảnh giả định:** một UI cần gọi năm APIs tuần tự để tải màn hình. Mỗi request chỉ vài KiB; đường WAN 500 Mbit/s, RTT 100 ms. Trang mất hơn 0,5 s dù CPU và network utilization đều thấp.

**Mô hình:** mỗi request phụ thuộc response trước, nên **năm lượt network request-response** cần xấp xỉ ít nhất 5×100 ms = 500 ms cho các RTT trong giả thiết. Payload nhỏ nên serialization trên 500 Mbit/s không đáng kể so với RTT.

**Không kết luận:** “server cần thêm 10 Gbit/s”, vì dependency/latency mới là yếu tố chính. Dùng browser waterfall/APM trace/HTTP connection reuse để đo số round trips, server processing và số requests tuần tự thực.

**Hướng cải thiện:** giảm serial dependencies, API aggregation, CDN caching, colocate service hoặc chuyển independent calls sang concurrency giới hạn. Nếu số requests lớn, dùng `L=RPS×response time` để ước tính concurrency cần thiết, nhưng giám sát server queues và p95/p99.

**Hậu kiểm:** end-user page time cải thiện, không gây thêm downstream amplification, auth/tracing và consistency vẫn đúng.

## 29. Tình huống F — Bốn TCP flows nhanh hơn một flow

**Bối cảnh giả định:** iperf3 một flow đạt 90 Mbit/s, `-P 4` đạt 340 Mbit/s trên path có bottleneck đo gần 400 Mbit/s. CPU không saturate rõ ràng.

**Điều đã biết:** aggregate có thể sử dụng nhiều capacity hơn một flow. **Điều chưa rõ:** per-flow policer, cwnd growth, ECMP path hashing, receiver window, TCP algorithm, packet loss, server app concurrency hay NIC path khác.

**Cách kiểm chứng:** đo một flow theo cả hai chiều, `ss -ti`/receiver window, retrans/RTT, route hash, policer/QoS counters; giữ cùng source/dest/vantage. Nếu nhiều flows làm RTT loaded tăng mạnh và đẩy các ứng dụng khác vào queue, tăng parallelism chưa chắc là sửa đúng.

**Quyết định:** không thay app thành “mở 100 TCP sockets” chỉ vì test tổng nhanh; cân nhắc cải thiện chính sách per-flow, congestion/loss hoặc application pipeline với canary.

## 30. Tình huống G — Tốc độ download tốt, upload xấu

**Bối cảnh giả định:** một site dùng Internet 500/50 Mbit/s, tải xuống 450 Mbit/s, upload chỉ 40 Mbit/s; người dùng phàn nàn video call upload/voice kém trong giờ backup.

**Bằng chứng cần:** hợp đồng uplink 50 Mbit/s, reverse iperf3 từ test hosts được phép, interface/qdisc upload utilization, loaded RTT, queue delay, packet drops và upstream policing. Không dùng tốc độ download 450 Mbit/s để kết luận đường upload “đáng ra cũng 450”.

**Suy luận:** có thể uplink bottleneck thực gần 50 Mbit/s, trong khi ứng dụng cạnh tranh tạo queue và tăng latency. Nếu chỉ một client upload chậm hơn nhiều, kiểm tra cwnd/rwnd/CPU/application riêng của flow đó.

**Khắc phục:** lên lịch/throttle backup, QoS/AQM phía egress, capacity planning cho uplink khi đã chứng minh saturation kéo dài; tránh nâng download bandwidth không liên quan. **Xác minh:** p95 latency real-time và upload completion time đạt SLO.

## 31. Tình huống H — VPN/PMTU làm transfer lớn chậm dù ping tốt

**Bối cảnh giả định:** TCP handshake/TLS thường thành công, HTTP GET nhỏ trả 200 nhưng transfer object lớn qua VPN bị treo hoặc retransmissions tăng. VPN/tunnel giảm MTU và ICMP Packet Too Big/Fragmentation Needed trên đường có thể không đến sender theo policy.

**Vì sao ping đánh lừa:** ping ICMP payload nhỏ không đại diện TCP segments lớn/TLS records hoặc tunnel encapsulation. Một host có MSS theo interface local nhưng tunnel thực thêm overhead, tạo PMTU problem ở một chặng.

**Điều tra:** SYN MSS, actual packet sizes và DF/IPv6 PMTU, ICMP/ICMPv6 error messages, retransmission Seq ranges, captures hai đầu tunnel và network policy. Không từ một “ping OK” suy path đủ cho mọi packet sizes.

**Khắc phục:** sửa đúng PMTUD/ICMP policy hoặc MSS clamping/tunnel MTU theo architecture có phê duyệt, không chỉnh mọi host MTU xuống giá trị tùy đoán. **Hậu kiểm:** transfer lớn thành công ổn định, RTT/retrans giảm, traffic khác và security policy không regression.



## 32. Bài tập thực hành có đáp án

### Bài 1 — Đổi bit/s sang byte/s

Đường truyền 100 Mbit/s có rate dữ liệu lý tưởng bao nhiêu MB/s?

**Đáp án:** `100/8=12,5 MB/s` (thập phân) hoặc xấp xỉ 11,92 MiB/s. Đây là rate lý tưởng, chưa trừ overhead/competing traffic.

### Bài 2 — BDP của 100 Mbit/s và 80 ms

Tính bytes in-flight lý tưởng để giữ bottleneck bận.

**Đáp án:** `100.000.000×0,08/8=1.000.000 B` = 1 MB ≈ 0,954 MiB.

### Bài 3 — BDP của 1 Gbit/s và 100 ms

Kết quả theo MB và MiB?

**Đáp án:** `1.000.000.000×0,1/8=12.500.000 B=12,5 MB≈11,92 MiB`. Đây không phải gợi ý tự cấp 12,5 MB buffer cho mọi connection.

### Bài 4 — BDP đường 10 Mbit/s, RTT 50 ms

Có cần hàng chục MB in-flight không?

**Đáp án:** `10.000.000×0,05/8=62.500 B≈61,0 KiB`, không cần hàng chục MB trong mô hình lý tưởng.

### Bài 5 — Window 64 KiB trên RTT 80 ms

Trần throughput gần đúng bao nhiêu Mbit/s?

**Đáp án:** `65.536×8/0,08=6.553.600 bit/s=6,5536 Mbit/s`, giả sử một stream window-limited và có đủ data.

### Bài 6 — Window 256 KiB trên RTT 80 ms

Đáp án chính xác theo số KiB?

**Đáp án:** `262.144×8/0,08=26.214.400 bit/s=26,2144 Mbit/s`. Không phải 256 Mbit/s.

### Bài 7 — Tăng bandwidth nhưng giữ window

Một TCP flow giới hạn bởi window 1 MB với RTT 100 ms đang bị trần 80 Mbit/s. Nâng link 1→10 Gbit/s có tự biến trần này thành 800 Mbit/s?

**Đáp án:** Không. `1.000.000×8/0,1=80 Mbit/s` vẫn vậy nếu W và RTT không đổi, chưa xét giới hạn khác.

### Bài 8 — Giảm RTT

Một window 1 MB, RTT giảm 100 ms xuống 20 ms; window-limited ceiling thay đổi thế nào?

**Đáp án:** Từ `80` lên `400 Mbit/s`. Nhưng nếu bottleneck chỉ 50 Mbit/s, actual throughput vẫn bị giới hạn bởi bottleneck.

### Bài 9 — Raw Window và scaling

Wireshark thấy raw TCP Window 32768, scaling 2^4 đã thương lượng hợp lệ. Effective window?

**Đáp án:** `32768×16=524288 B=512 KiB`. Nếu PCAP thiếu SYN, không chắc biết scaling factor.

### Bài 10 — Cwnd theo MSS

Kernel báo cwnd=100 MSS-sized segments, MSS=1460 B, RTT=50 ms. Ước tính rate nếu cwnd là giới hạn chính?

**Đáp án:** `W≈146.000 B`; `146.000×8/0,05=23.360.000 bit/s=23,36 Mbit/s`. Đây là ước lượng, không tính pacing/retrans/app.

### Bài 11 — Cwnd hay rwnd?

TCP packet gửi từ server chứa `Window=2048`. Đó có phải server sender congestion window không?

**Đáp án:** Không. Window là receive window mà server quảng cáo cho dữ liệu **chiều client→server**, có thể có scaling. Cwnd là state congestion-control bên gửi, cần sender telemetry.

### Bài 12 — ACK và in-flight

Client gửi hai segments `Seq=1001 Len=1000` và `Seq=2001 Len=1000`, ACK mới nhất từ server là 1001. Có bao nhiêu bytes data chưa được ACK trong mô hình đơn giản?

**Đáp án:** Khoảng 2000 B đã gửi chưa được xác nhận; nếu ACK=3001 đến thì đã xác nhận đủ 2000 B.

### Bài 13 — Little's law

Hệ đạt 500 req/s với average latency 120 ms. Số requests trung bình đang xử lý?

**Đáp án:** `500×0,12=60 requests`. Đây không phải 60 TCP packets/bytes.

### Bài 14 — Concurrency cần cho throughput request

Muốn ổn định khoảng 250 req/s với average response 80 ms cần bao nhiêu requests outstanding trung bình theo Little's Law?

**Đáp án:** `L=250×0,08=20 requests`, trong điều kiện hệ ổn định và định nghĩa thời gian/số requests nhất quán.

### Bài 15 — API tuần tự và RTT

UI có năm API calls phụ thuộc nhau; mỗi call cần khoảng một RTT 100 ms và xử lý rất nhỏ. Chi phí network wait ước tính tối thiểu?

**Đáp án:** Khoảng `5×100=500 ms`, chưa tính overhead hay server time. Tăng bandwidth không xóa dependency.

### Bài 16 — Queue delay 1 MB ở 200 Mbit/s

Nếu FIFO queue có 1.000.000 B và drain rate 200 Mbit/s, thời gian queue gần đúng?

**Đáp án:** `1.000.000×8/200.000.000=0,04 s=40 ms`.

### Bài 17 — Queue delay 2 MB ở 100 Mbit/s

Kết quả?

**Đáp án:** `2.000.000×8/100.000.000=0,16 s=160 ms`. Đây là một thành phần latency, không đồng nghĩa network base RTT.

### Bài 18 — Queue tích do arrival > service

Traffic vào 130 Mbit/s, drain 100 Mbit/s trong 0,5 s; nếu chưa drop, queue tăng bao nhiêu?

**Đáp án:** `30.000.000×0,5/8=1.875.000 B=1,875 MB`. Không áp y nguyên khi queue có QoS/drop/flow feedback.

### Bài 19 — Base BDP vs loaded BDP

Bottleneck 100 Mbit/s, RTT idle 20 ms và loaded 120 ms. Có nên ép tăng flight thêm 1,25 MB vì BDP loaded cao hơn?

**Đáp án:** Không mặc định. Chênh có thể do bytes tồn trong queue, tăng thêm chỉ gây bufferbloat. Cần đo congestion/queue và target SLO.

### Bài 20 — Một flow vs nhiều flows

Một TCP flow đạt 90 Mbit/s, bốn flows đạt tổng 350 Mbit/s. Đã chứng minh receive window của single flow quá nhỏ?

**Đáp án:** Chưa. Có thể per-flow QoS, path hash, cwnd/congestion, CPU hoặc application. Đọc cwnd/rwnd/flight/retrans và control tests.

### Bài 21 — HTTP/2 streams có cộng cwnd?

Một HTTP/2 connection có 100 logical streams. Có 100 TCP congestion windows không?

**Đáp án:** Không. Các streams chia sẻ một TCP connection và congestion/receive state ở tầng TCP, còn HTTP/2 có flow control riêng.

### Bài 22 — Receiver Zero Window

TCP receiver liên tục quảng cáo window=0. Nên ưu tiên kiểm tra gì?

**Đáp án:** Socket receive buffers, tốc độ app đọc, CPU/disk/DB/backpressure; không mặc định tăng WAN bandwidth hay kết luận packet loss.

### Bài 23 — TCP retransmission heuristic

Wireshark gắn nhãn retransmission. Có chắc router đã drop data packet không?

**Đáp án:** Không. Có thể loss thật, ACK loss, reordering, capture dropped frames/offload; cần Seq/Ack/SACK và captures/counters ở nhiều vantage.

### Bài 24 — HTTP vs iperf3

Iperf3 TCP cùng region đạt 800 Mbit/s, HTTPS app chỉ 80 Mbit/s. Có đủ chứng minh đường HTTPS tốt?

**Đáp án:** Chưa. Iperf3 có thể không qua TLS/WAF/proxy/cache/DB; cần xem cùng source/route/target, app CPU/storage và HTTP timing.

### Bài 25 — Thử UDP có thể làm gì nguy hiểm?

Vì sao không chạy `iperf3 -u` ở bitrate lớn trên shared production link để “đo max bandwidth”?

**Đáp án:** UDP sender có thể gây queue, drops và ảnh hưởng user traffic, khác TCP congestion control behavior. Chỉ chạy lab với rate cap/stop criteria và receiver permission.

### Bài 26 — Một chiều khác nhau

Upload 40 Mbit/s, download 450 Mbit/s trên gói Internet 500/50. Có nên lấy 450 làm expected upload?

**Đáp án:** Không. Up/down có capacity và QoS khác nhau. Kiểm tra egress shaping/upload link và RTT dưới tải, không gộp hai chiều.

### Bài 27 — File 1 GB và link 200 Mbit/s

Nếu transfer liên tục qua bottleneck 200 Mbit/s, tối thiểu lý tưởng bao lâu chỉ tính serialization của 1 GB (thập phân)?

**Đáp án:** `1.000.000.000×8/200.000.000=40 s`, chưa tính RTT/setup, TCP/IP overhead, loss, app processing.

### Bài 28 — RTT dưới tải nhưng không loss trong ping

Idle RTT 20 ms, loaded p95 300 ms, ping 0% loss trên 10 samples. Có thể khẳng định không có congestion?

**Đáp án:** Không. Queueing/bufferbloat có thể làm delay cao chưa cần drop; ping mẫu nhỏ/cùng QoS không đại diện TCP. Cần queue/ECN/retrans/loaded latency measurements.

### Bài 29 — TTFB và cURL mốc tích lũy

`time_connect=0,030s`, `time_appconnect=0,080s`, `time_starttransfer=0,300s`, `time_total=0,500s`. Có cộng tất cả thành 0,910s không?

**Đáp án:** Không. Các mốc tính từ lúc bắt đầu đã bao hàm phần trước; total là 0,500 s. Phần sau first byte tới hoàn tất khoảng 0,200 s nếu cùng transfer semantics.

### Bài 30 — Kết luận và thay đổi

Một path 1 Gbit/s có RTT cao, chưa có cwnd/rwnd/loss telemetry, ứng dụng chậm. Bạn sẽ tăng mọi TCP buffers lên 100 MB ngay không?

**Đáp án:** Không. Thu baseline, BDP theo đúng bottleneck/RTT, per-socket state, receiver/app/CPU, loss/queue và test có kiểm soát trước. Chỉ điều chỉnh nút thắt đã chứng minh, có owner, canary, rollback và đo p95/memory regression.

## 33. Mẫu biên bản điều tra hiệu năng mạng

~~~text
INCIDENT / WORKLOAD:
Ticket, owner, UTC window và tác động:
Source network/client OS/app, destination hostname/IP:
Path DNS -> IP/routing -> TCP/TLS/HTTP/gRPC:
Business SLO: p95/p99, transfer completion, error rate:
Traffic direction, payload size, request concurrency:
Ứng dụng dùng TCP, HTTP/2/gRPC hay QUIC? Có forward proxy/CDN?

NETWORK PATH:
Cấp link theo hợp đồng, bottleneck/available bandwidth bằng chứng:
WAN/VPN/tunnel, MTU/MSS, QoS/shaping/policer, NAT:
Route đi-về, interface counters, queue drops/ECN:
RTT min/p50/p95 idle; loaded RTT min/p50/p95:
Loss/retrans và method đo (ICMP/TCP/iperf3) có khác nhau?
Address families (IPv4/IPv6), endpoint cache/route selection:

BDP:
Bottleneck B (bit/s) và nguồn số liệu:
RTT lựa chọn (s), minimum/base hay loaded:
BDP = B × RTT / 8 (bytes), đổi MB/MiB rõ:
Nếu W=... bytes, window ceiling=8W/RTT:
Giới hạn khác có thể làm actual thấp hơn:
Không coi BDP là số buffer phải áp toàn host:

TCP / APPLICATION EVIDENCE:
TCP 5-tuple, proxy leg, socket/stream count:
Kernel rtt/rto/cwnd/mss/retrans/pacing_rate/delivery_rate:
Receiver advertised window/window scaling, zero window:
Wireshark Seq/Ack/SACK, estimated flight, capture vantage:
CPU/softirq, memory, TLS, disk/DB, app send/read:
HTTP timing, server wait, gRPC status, cache hit/miss:
Iperf3 single/multi/reverse với permission và cap:
Wire throughput vs application goodput, đơn vị và interval:

HYPOTHESIS / CHANGE:
Nút thắt được chứng minh bằng số liệu nào?
Còn giả thuyết nào thiếu dữ liệu?
Thay đổi nhỏ nhất, blast radius, owner/approval:
Cohort/canary, traffic cap, rollback/stop criteria:
Kết quả mong đợi: goodput, RTT loaded, p95, resource:
Mối nguy memory pressure, queueing, fairness, security:

POST CHANGE:
Cùng nguồn/đích/path/tải và khoảng đo tương đương?
Sustained goodput / p95/p99 / error rate:
RTT idle + loaded, loss/retrans, queue metrics:
TCP cwnd/rwnd/in-flight và app bottleneck còn không?
CPU/RAM/NIC/DB/backpressure regression?
Có đạt business SLO và không ảnh hưởng flows khác?
Lịch theo dõi sau rollout, owner và rollback decision:
~~~

**Ví dụ kết luận tốt:** “Trong cửa sổ 09:00–09:15 UTC, single TCP download giữa site A và site B đạt 42 Mbit/s dù bottleneck đo gần 1 Gbit/s và idle RTT khoảng 100 ms. Base BDP ≈ 12,5 MB; effective receiver window trong SYN-negotiated trace/host telemetry quanh 512 KiB, tương ứng window ceiling ≈ 41,94 Mbit/s. Sender có data liên tục, cwnd cao hơn giới hạn receiver, retransmission thấp; bằng chứng ủng hộ receive-window-limited ở flow đã đo. Cần kiểm tra giới hạn socket/app read và thử điều chỉnh hẹp, theo dõi RAM, app p95 và SLO; chưa kết luận mọi client khác có cùng bottleneck.”

## 34. Checklist nghiệm thu

- [ ] Phân biệt rõ contracted link rate, bottleneck capacity, available bandwidth, throughput và application goodput.
- [ ] Dùng đúng bps/Bps/MB/MiB và RTT ms→s; công thức BDP có đơn vị hợp lệ.
- [ ] BDP tính bằng bottleneck **của đúng đường đi/chiều**, không chỉ port speed của NIC.
- [ ] So base RTT và loaded RTT; không xem queueing delay tăng là lý do nhồi nhiều bytes vô hạn.
- [ ] Đã kiểm tra đủ app data, cwnd, rwnd, Window Scale, flight và loss/retrans trước khi quy window-limited.
- [ ] Không đọc TCP header advertised Window như congestion window, không coi `cwnd=100` là 100 bytes.
- [ ] Đã phân biệt receiver flow control/Zero Window với congestion control và app-limited socket.
- [ ] Có loaded RTT/p95, queue/qdisc/ECN/drops khi nghi bufferbloat, không chỉ một throughput trung bình.
- [ ] Giải thích packet loss bằng Seq/Ack/SACK và capture completeness, không dựa một nhãn Wireshark.
- [ ] Phân biệt TCP bytes in-flight với request concurrency theo Little's Law.
- [ ] Đã tách TCP/TLS/HTTP/gRPC/QUIC, API serial RTT và backend processing.
- [ ] Với HTTP/2/gRPC, không đánh đồng logical streams với nhiều TCP congestion windows.
- [ ] Ghi đúng client/route/IP/namespace/VPN/proxy và nhận diện những TCP legs khác nhau qua LB.
- [ ] Có phép thử single-flow và multi-flow/direction riêng nếu an toàn và được cấp quyền.
- [ ] Không dùng iperf3 UDP/TCP không giới hạn để saturate shared production link.
- [ ] Phân tích HTTP timing dưới cùng URL/method/source/traffic; không cộng các mốc thời gian tích lũy.
- [ ] Đã xét NIC interface/queue counters, CPU, TLS, disk và DB thay vì mặc định mọi chậm là do bandwidth.
- [ ] Khi dùng Windows/Linux tools, chỉ đọc telemetry trước; không tự thay autotuning/socket buffers toàn hệ thống.
- [ ] Đã tính risk RAM theo số TCP sockets nếu có đề xuất tăng buffer limit.
- [ ] Mọi thay đổi có approval, canary, stop criteria, rollback và hậu kiểm traffic class không liên quan.
- [ ] Hậu kiểm so business SLO, p95/p99, goodput, retrans/loaded RTT và fairness cùng mức tải.
- [ ] Báo cáo phân biệt bằng chứng chắc chắn, giả thuyết, giới hạn đo và việc cần theo dõi.

**Nguyên tắc cốt lõi:** **Băng thông là khả năng vận chuyển, RTT là thời gian phản hồi, còn bytes in-flight là lượng dữ liệu duy trì trên đường khi chờ ACK.** BDP liên kết ba đại lượng, giúp phát hiện một stream không tận dụng được đường dài vì window/cwnd hoặc application không đủ dữ liệu. Nhưng gửi thêm bytes quá mức có thể tích queue và làm p95 xấu hơn. Chỉ kết luận sau khi đo **cùng flow, cùng đường, đúng chiều, đúng đơn vị**, phân biệt throughput, app concurrency, TCP flow control và congestion; rồi thay đổi hẹp với kiểm chứng ứng dụng thay vì nâng băng thông hoặc tăng buffer theo phỏng đoán.
