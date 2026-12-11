# Đo thông lượng hữu ích thay vì chỉ đếm byte trên đường truyền

Khi đánh giá hiệu năng mạng, cần phân biệt **bandwidth**, **throughput** và **goodput**. Bandwidth mô tả năng lực truyền tối đa hoặc danh định của một đường truyền; throughput là tốc độ dữ liệu quan sát được tại một lớp và một điểm đo; goodput là tốc độ dữ liệu hữu ích thực sự được ứng dụng nhận và có thể sử dụng. Một interface có thể báo hàng trăm megabit mỗi giây nhưng ứng dụng vẫn nhận được ít dữ liệu hữu ích hơn do header, ACK, retransmission, packet loss, dữ liệu trùng hoặc thời gian xử lý.

Đếm byte trên interface chỉ trả lời câu hỏi “đã có bao nhiêu byte đi qua điểm đo theo cách bộ đếm đó định nghĩa?”. Nó không tự trả lời “ứng dụng nhận được bao nhiêu dữ liệu mới, hợp lệ trong mỗi giây?”. Muốn đánh giá TCP hoặc UDP đúng mục tiêu, cần xác định rõ lớp đo, điểm bắt đầu/kết thúc, chiều truyền, loại byte được tính và khoảng thời gian đo.

## 1. Phân biệt bandwidth, throughput và goodput

Ba khái niệm liên quan nhưng không thay thế cho nhau:

- **Bandwidth (băng thông):** năng lực hoặc tốc độ danh định của liên kết, thường được ghi bằng bit/s như 100 Mb/s hoặc 1 Gb/s. Đây là giới hạn lý thuyết hoặc cấu hình của đường truyền, không phải cam kết ứng dụng luôn đạt được.
- **Throughput (thông lượng):** tốc độ dữ liệu quan sát được trong một khoảng thời gian tại một lớp cụ thể. Có thể đo ở Ethernet, IP, TCP/UDP hoặc ứng dụng; mỗi lớp tính các byte khác nhau.
- **Goodput (thông lượng hữu ích):** tốc độ payload mới, hợp lệ mà ứng dụng nhận được và có thể sử dụng, loại trừ overhead vận chuyển và dữ liệu phải gửi lại hoặc bị trùng.

Một định nghĩa thực dụng:

```text
goodput (bit/s) =
    unique useful application payload bytes received
    * 8
    / measurement interval (seconds)
```

Đơn vị cần ghi rõ. `Mb/s` thường là megabit mỗi giây (10⁶ bit/s), còn `MB/s` là megabyte mỗi giây (10⁶ byte/s). Một byte bằng 8 bit; 100 MB/s tương đương 800 Mb/s. Các công cụ có thể dùng tiền tố thập phân hoặc nhị phân như MiB/s; hãy kiểm tra đơn vị trước khi so sánh.

### Ví dụ

Giả sử ứng dụng nhận và xác minh được 1.000.000.000 byte payload mới trong 10 giây:

```text
goodput = 1,000,000,000 * 8 / 10
        = 800,000,000 bit/s
        = 800 Mb/s
```

Trong cùng khoảng thời gian, bộ đếm ở một điểm mạng ghi nhận 1.050.000.000 byte theo chiều truyền. Tốc độ tại điểm đo đó là 840 Mb/s. Phần chênh lệch có thể đến từ header, retransmission, dữ liệu trùng hoặc khác biệt về phạm vi byte mà bộ đếm tính. ACK thường đi theo chiều ngược lại; chúng chỉ nằm trong mẫu số nếu phép đo gộp cả hai chiều. Đây là ví dụ minh họa; muốn quy nguyên nhân phải đối chiếu capture và bộ đếm ở đúng các điểm.

## 2. Xác định lớp đang đo

Một packet đi qua nhiều lớp. Mỗi lớp có thể cộng thêm header hoặc metadata, nên số byte đo ở các điểm khác nhau không giống nhau.

| Lớp/điểm đo | Có thể bao gồm | Không tự cho biết |
|---|---|---|
| Ứng dụng | Payload nghiệp vụ, framing của ứng dụng, dữ liệu đã giải mã hoặc xác minh | Header TCP/IP/Ethernet và dữ liệu đã bị mất trước khi đến ứng dụng |
| TCP/UDP | Transport header và payload ở tầng vận chuyển | Toàn bộ overhead IP/Ethernet trên đường truyền |
| IP | IP header và IP payload | Ethernet framing và các chi phí vật lý ở liên kết |
| Ethernet/NIC | Byte frame hoặc bộ đếm interface theo định nghĩa driver | Số byte payload mới ứng dụng đã nhận |
| Đường truyền vật lý | Có thể tính cả framing, preamble, inter-frame gap và các chi phí mã hóa tùy cách đo | Kết quả nghiệp vụ hoặc dữ liệu duy nhất ở ứng dụng |

Ví dụ, TCP payload được đóng trong TCP segment; TCP header được đóng trong IP packet; IP packet lại nằm trong Ethernet frame. Bộ đếm NIC có thể loại trừ FCS, preamble hoặc inter-frame gap tùy phần cứng và driver. Vì vậy, không nên lấy một interface counter rồi gọi đó là goodput của ứng dụng.

Khi viết báo cáo, hãy ghi rõ “throughput L3 tại interface X”, “TCP payload rate tại receiver” hay “goodput ứng dụng tại service Y”. Cách gọi có lớp và điểm đo giúp người khác lặp lại phép đo và hiểu đúng con số.

## 3. Byte nào được tính là hữu ích?

Goodput phụ thuộc mục tiêu ứng dụng. Cần định nghĩa payload hữu ích trước khi đo:

- Với truyền file, thường tính số byte file mới đã nhận và kiểm tra toàn vẹn thành công.
- Với HTTP, có thể tính response body hoặc số byte nội dung nghiệp vụ; cần nói rõ có tính compression, framing và metadata hay không.
- Với RPC, có thể tính payload request/response hoặc số operation hoàn tất mỗi giây. Đếm byte không phản ánh hết giá trị nếu kích thước operation khác nhau.
- Với media, có thể tính payload media được giải mã và phát đúng deadline; byte đến quá muộn có thể không còn hữu ích.
- Với telemetry, có thể tính số mẫu mới hợp lệ hoặc số byte payload duy nhất sau khi loại bản trùng.

Đối với TCP, ứng dụng receiver có thể đếm byte mới đọc từ stream. TCP đã xử lý retransmission và loại segment trùng ở tầng vận chuyển, vì vậy ứng dụng không nhìn thấy mỗi lần gửi lại như một bản payload mới. Nếu đo ở NIC hoặc packet capture, retransmission vẫn chiếm băng thông trên đường truyền nhưng không làm tăng số byte mới mà ứng dụng nhận. Tuy nhiên, nếu ứng dụng gửi lại cùng một request ở tầng ứng dụng sau timeout, server vẫn có thể nhận hai request logic; cần Request ID/deduplication để không tính hoặc xử lý tác vụ đó hai lần.

Đối với UDP, receiver nên dùng Message ID hoặc Sequence Number ở payload nếu cần loại duplicate và nhận diện loss/reordering. UDP không tự loại datagram trùng ở tầng vận chuyển. Nếu chỉ cộng Length của mọi datagram nhận được, cùng một thông điệp được gửi hai lần có thể bị tính hai lần dù ứng dụng chỉ nên xử lý một lần.

## 4. Overhead và retransmission làm giảm goodput

Một phần năng lực đường truyền được dùng cho thông tin điều khiển và header thay vì payload ứng dụng:

- Ethernet header, VLAN tag và trailer/FCS tùy điểm đo.
- IP header và IPv6 extension headers nếu có.
- TCP hoặc UDP header.
- TCP ACK ở chiều ngược lại và các packet điều khiển.
- Retransmission khi TCP phải gửi lại dữ liệu chưa được xác nhận.
- UDP application-level ACK/retry nếu ứng dụng tự bổ sung.
- Tunnel, VPN, encapsulation, TLS record và framing của giao thức ứng dụng.

Tỷ lệ payload trên tổng byte tại một điểm đo có thể được ước lượng:

```text
payload efficiency =
    useful application payload bits
    / measured network bits
    * 100%
```

Chỉ số này có ý nghĩa khi tử số và mẫu số cùng chiều, cùng khoảng thời gian và có ranh giới đo rõ ràng. Nếu mẫu số tính cả ACK ở chiều ngược lại còn tử số chỉ tính payload một chiều, tỷ lệ sẽ không còn là phép so sánh cùng phạm vi.

### Ví dụ về header

Với IPv4 và TCP không có options, một packet có thể chứa 20 byte IPv4 header và tối thiểu 20 byte TCP header trước payload. Với IPv6 header cơ bản và TCP header cơ bản, phần header là 40 + 20 byte. UDP header cố định 8 byte, nhưng IP header và các encapsulation khác vẫn tồn tại.

Đây chỉ là overhead ở một số lớp; Ethernet framing, VLAN, tunnel, TLS, TCP options và các packet điều khiển có thể làm tổng overhead lớn hơn. Với payload rất nhỏ, tỷ lệ header/payload thường cao hơn; gộp các bản ghi ứng dụng hợp lý có thể giảm overhead, nhưng phải cân nhắc latency và kích thước message.

### Retransmission

TCP retransmission tiêu thụ thêm byte trên đường truyền nhưng không làm tăng goodput nếu payload đó đã được nhận thành công ở lần trước. Loss còn có thể làm giảm tốc độ gửi do congestion control hạ congestion window. Một packet capture có thể cho thấy retransmission; receiver application counter thường chỉ đếm byte stream mới được giao.

UDP không tự retransmit. Nếu ứng dụng tự retry datagram, các lần gửi lại làm tăng throughput trên mạng nhưng chỉ lần nhận hợp lệ đầu tiên nên được tính là payload hữu ích cho một operation. Nếu ứng dụng không retry, loss làm giảm số byte hữu ích receiver nhận được.

## 5. TCP: đo payload mới và hiểu giới hạn cửa sổ

TCP throughput chịu ảnh hưởng bởi RTT, congestion window (`cwnd`), receive window (`rwnd`), loss, CPU, socket buffer và tốc độ ứng dụng đọc/ghi. Lượng dữ liệu chưa được ACK đang truyền thường bị giới hạn bởi cửa sổ nhỏ hơn giữa `cwnd` và `rwnd`.

Một khái niệm quan trọng là **Bandwidth-Delay Product (BDP)**, lượng dữ liệu cần đang “trên đường” để lấp đầy một liên kết với RTT nhất định:

```text
BDP (bytes) = bottleneck bandwidth (bits/s) * RTT (seconds) / 8
```

Ví dụ, đường truyền có bottleneck 1 Gb/s và RTT 20 ms:

```text
BDP = 1,000,000,000 * 0.020 / 8
    = 2,500,000 bytes
    ≈ 2.5 MB (thập phân)
```

Để giữ đường truyền bận liên tục trong điều kiện lý tưởng, lượng dữ liệu có thể outstanding cần xấp xỉ BDP hoặc lớn hơn. Nếu cửa sổ hiệu dụng nhỏ hơn nhiều, sender có thể phải chờ ACK trước khi gửi thêm dữ liệu, làm throughput thấp hơn năng lực đường truyền.

Trong thực tế, TCP còn bị giới hạn bởi congestion control, receive window, pacing, packet loss, CPU và ứng dụng. BDP là công cụ suy luận về cửa sổ cần thiết, không phải lời hứa rằng chỉ tăng buffer sẽ đạt tốc độ đó.

### Đọc TCP state

Trên Linux, `ss -ti` có thể hiển thị một số thông tin theo kết nối như RTT, congestion window, retransmission và delivery rate tùy kernel. Những trường này giúp xác định liệu luồng bị giới hạn bởi cửa sổ, loss hay độ trễ. Ví dụ:

```bash
ss -ti dst 192.0.2.20
```

Kết quả phụ thuộc phiên bản kernel và quyền quan sát. `delivery_rate` là ước lượng của TCP stack, không nhất thiết bằng goodput nghiệp vụ; hãy đối chiếu với số byte receiver application đã xử lý.

## 6. UDP: phân biệt tốc độ gửi với tốc độ nhận hữu ích

Với UDP, sender có thể phát datagram theo bitrate đã cấu hình mà không có congestion control hoặc flow control tích hợp trong UDP cơ bản. Điều đó khiến hai số đo quan trọng khác nhau:

- **Offered/send rate:** tốc độ sender cố gắng đưa datagram vào mạng.
- **Receive rate/goodput:** tốc độ payload mới, hợp lệ mà receiver thực sự nhận và chấp nhận.

Nếu sender phát 50 Mb/s nhưng receiver báo mất 5% datagram, payload hữu ích nhận được sẽ thấp hơn tốc độ gửi, chưa kể datagram trùng, lỗi ứng dụng hoặc overhead. Cần đo ở receiver và dùng sequence ID để nhận diện datagram thiếu, trùng và đến sai thứ tự.

Không nên tăng UDP send rate chỉ để làm con số throughput cao hơn. Nếu đường truyền hoặc receiver đã quá tải, tăng bitrate có thể làm loss và jitter xấu hơn. Ứng dụng UDP trên mạng chia sẻ cần rate control hoặc congestion control phù hợp với giao thức và môi trường.

## 7. Công cụ đo thực tế

### iperf3 cho throughput TCP

Chạy server tại máy nhận:

```bash
iperf3 -s
```

Chạy client:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3
```

Lệnh trên đo một luồng TCP trong 30 giây và bỏ qua 3 giây đầu để giảm ảnh hưởng khởi động trong kết quả. Thay địa chỉ bằng server thử nghiệm. Để đo chiều ngược lại:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -R
```

Để so sánh một luồng với nhiều luồng song song:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -P 4
```

`-P 4` tạo bốn luồng song song. Nhiều luồng có thể đạt throughput tổng cao hơn một luồng khi một TCP flow bị giới hạn bởi RTT, congestion window hoặc CPU; nhưng kết quả đó không chứng minh một kết nối đơn lẻ có thể đạt cùng tốc độ. Báo cáo cả single-stream và parallel-stream nếu ứng dụng thực tế dùng cả hai kiểu.

iperf3 đo dữ liệu ở cấp ứng dụng/socket và báo tốc độ truyền theo cách công cụ định nghĩa; nó không cộng đầy đủ mọi byte Ethernet trên dây. Kết quả TCP cũng không thay thế goodput của nghiệp vụ vì workload thử nghiệm không nhất thiết có framing, mã hóa, xử lý hay xác minh giống ứng dụng thật.

### iperf3 cho UDP

Chạy server:

```bash
iperf3 -s
```

Chạy UDP client với bitrate mục tiêu:

```bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30
```

Trong ví dụ, `-b 20M` đặt bitrate mục tiêu 20 Mb/s và `-l 1200` đặt kích thước datagram thử nghiệm 1.200 byte theo cách iperf3 định nghĩa. Hãy tăng bitrate từng bước và theo dõi kết quả phía receiver, đặc biệt datagram loss và jitter. Không dùng một bitrate cao tùy ý rồi coi tốc độ sender phát ra là goodput.

iperf3 UDP hữu ích để kiểm tra khả năng nhận tải datagram và loss trên đường đi. Nếu cần goodput ứng dụng thực, hãy dùng receiver đếm payload duy nhất sau khi kiểm tra định dạng, checksum ứng dụng nếu có và xử lý duplicate.

### Đo ở ứng dụng

Với ứng dụng thật, ghi nhận:

- Số byte payload mới được receiver chấp nhận.
- Số message/operation hoàn tất và số byte mỗi operation.
- Số message bị loại do lỗi, trùng, quá hạn hoặc không hợp lệ.
- Thời điểm bắt đầu/kết thúc cùng deadline.
- Thời gian xử lý và số request đang chờ.

Với truyền file, so sánh kích thước file đầu vào với số byte file đầu ra đã nhận và xác minh checksum/hash sau truyền. Với RPC, có thể báo cả goodput byte/s lẫn operation/s vì một operation nhỏ và một operation lớn có giá trị khác nhau.

## 8. Packet capture và interface counters

Packet capture giúp giải thích khoảng cách giữa throughput mạng và goodput:

| Công cụ | Có thể giúp xác định |
|---|---|
| Wireshark | TCP retransmission, duplicate ACK, TCP window, packet size, UDP datagram, IP fragmentation |
| tcpdump | Lưu capture tại endpoint hoặc interface để so sánh hai phía |
| `ip -s link` | Bộ đếm RX/TX bytes, packets, errors và drops của interface trên Linux |
| `ethtool -S` | Bộ đếm chi tiết của NIC/driver; tên trường tùy thiết bị |
| `sar -n DEV 1` | Xu hướng tốc độ RX/TX theo thời gian trên Linux |
| `nstat` / `netstat -s` | Một số bộ đếm TCP/UDP và lỗi ở cấp hệ thống |
| `Get-NetAdapterStatistics` | Thống kê interface trên Windows |

Một số lệnh Linux:

```bash
ip -s link show dev eth0
sar -n DEV 1
nstat -az
```

Display filter Wireshark hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp` | Hiển thị TCP |
| `udp` | Hiển thị UDP |
| `tcp.analysis.retransmission` | Tìm retransmission TCP được Wireshark nhận diện |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK |
| `tcp.window_size` | Kiểm tra trường/cửa sổ TCP được giải mã |
| `udp.port == 5000` | Lọc UDP có một đầu dùng port 5000 |
| `ip.flags.mf == 1 || ip.frag_offset > 0` | Tìm IPv4 fragment |

Capture trên host có thể bị ảnh hưởng bởi checksum offload, TSO, GSO hoặc GRO. Packet gửi ra có thể được NIC phân đoạn sau điểm capture; packet nhận có thể được GRO gộp trước khi công cụ nhìn thấy. Vì vậy, kích thước packet và checksum trong capture tại endpoint đôi khi khác với frame thực tế trên dây. Khi cần xác minh wire rate hoặc lỗi vật lý, so sánh capture ở nhiều điểm hoặc dùng thiết bị đo phù hợp.

Interface counters cũng có ngữ nghĩa riêng theo driver. Một số bộ đếm không tính FCS, preamble hoặc inter-frame gap; không cộng trừ các bộ đếm khác lớp mà không hiểu phạm vi của chúng.

## 9. Phương pháp benchmark có thể lặp lại

Một phép đo chỉ có ý nghĩa khi điều kiện và phạm vi được ghi lại. Quy trình thực tế:

1. Xác định câu hỏi: đo line rate, L3 throughput, TCP payload rate, UDP receive rate hay application goodput.
2. Chọn điểm đo sender/receiver và chiều truyền; ghi rõ interface, địa chỉ, port và route.
3. Ghi cấu hình đường truyền: tốc độ NIC, MTU, VLAN/tunnel, RTT, loại mạng và thiết bị trung gian.
4. Xác định workload: kích thước payload, số kết nối/stream, tỷ lệ đọc/ghi, thời gian chạy và mức concurrency.
5. Chạy warm-up trước khi lấy mẫu để tránh giai đoạn khởi tạo làm lệch kết quả.
6. Đo trong khoảng steady-state đủ dài, lặp lại nhiều lần và ghi cả kết quả từng lần.
7. Theo dõi CPU, memory, socket queue, retransmission, loss, jitter và interface drops trong cùng thời gian.
8. Đo ở receiver application để tính số byte/message hữu ích thực sự được chấp nhận.
9. Báo median và phân bố (p50/p95/p99 nếu phù hợp), không chỉ chọn lần chạy cao nhất.
10. Ghi lại phiên bản công cụ, hệ điều hành, kernel, cấu hình và mọi thay đổi giữa các lần thử.

### Kiểm soát các yếu tố gây nhiễu

- Tránh chạy workload cạnh tranh không được ghi nhận trên cùng đường truyền; nếu có cross-traffic, đo và báo nó.
- Kiểm tra CPU sender và receiver để tránh benchmark bị giới hạn bởi mã hóa, copy hoặc xử lý dữ liệu.
- Thử payload nhỏ và lớn vì tỷ lệ header/payload khác nhau.
- Đo single flow và multi-flow riêng.
- Đo cả hai chiều; Ethernet full-duplex có thể có năng lực độc lập mỗi chiều nhưng bottleneck thực tế có thể bất đối xứng.
- Không bỏ qua loss/jitter chỉ vì throughput trung bình cao.
- Dùng cùng ranh giới đo khi so sánh trước/sau tối ưu.

## 10. Throughput cao không đảm bảo latency tốt

Throughput đo lượng dữ liệu trong một khoảng thời gian; latency đo thời gian một thông điệp hoặc operation đi từ điểm bắt đầu đến điểm kết thúc. Một hệ thống có thể đạt throughput cao nhờ queue dài nhưng khiến request phải chờ lâu.

Ví dụ, batch lớn có thể tăng số byte/s vì giảm số lần gọi và overhead, nhưng làm message nhỏ chờ lâu hơn trước khi được gửi. Tương tự, buffer quá lớn có thể giữ nhiều dữ liệu trong hàng đợi và làm tăng bufferbloat. Khi ứng dụng tương tác, cần đo cả goodput và latency p95/p99.

Các chỉ số nên xem cùng nhau:

| Chỉ số | Trả lời câu hỏi |
|---|---|
| Bandwidth/link rate | Đường truyền được cấu hình hoặc có năng lực danh định bao nhiêu? |
| Throughput theo lớp | Bao nhiêu bit/byte đi qua điểm đo mỗi giây? |
| Goodput | Bao nhiêu payload mới, hữu ích được ứng dụng nhận mỗi giây? |
| RTT | Một lượt đi-về giữa hai endpoint mất bao lâu? |
| Latency p95/p99 | Các request chậm ở phần đuôi phân bố mất bao lâu? |
| Loss/retransmission | Bao nhiêu packet/segment bị mất hoặc phải gửi lại? |
| Jitter | Độ trễ thay đổi ra sao giữa các datagram/media packet? |
| Queue depth | Dữ liệu đang chờ ở socket, worker hoặc thiết bị mạng là bao nhiêu? |

## 11. Đọc một kết quả đo mẫu

Giả sử một phép thử 30 giây cho kết quả:

| Chỉ số | Kết quả |
|---|---:|
| Link rate danh định | 1 Gb/s |
| TCP throughput một luồng tại công cụ | 620 Mb/s |
| TCP throughput bốn luồng | 910 Mb/s |
| Application goodput khi chạy workload thật | 560 Mb/s |
| RTT trung vị | 18 ms |
| Retransmission trong capture | Có, tập trung theo burst |

Có thể rút ra:

- Bốn luồng đạt tổng throughput cao hơn một luồng, nhưng điều đó không có nghĩa một kết nối đơn lẻ đạt 910 Mb/s.
- Goodput workload thật thấp hơn kết quả iperf3; cần kiểm tra framing, xử lý ứng dụng, mã hóa, kích thước request, concurrency và queue.
- Retransmission theo burst có thể làm TCP giảm tốc độ gửi; đối chiếu thời điểm loss với throughput và RTT.
- Link rate 1 Gb/s là giới hạn danh định của interface, không phải mức goodput phải đạt.

Không thể kết luận nguyên nhân chỉ từ bảng này. Cần thêm CPU, socket window, `cwnd`/`rwnd`, interface drops, packet size và capture ở hai đầu. Ví dụ cho thấy vì sao một con số throughput đơn lẻ không đủ để đánh giá trải nghiệm ứng dụng.

## 12. Những hiểu lầm cần tránh

**“Interface báo 900 Mb/s nghĩa là ứng dụng nhận 900 Mb/s dữ liệu hữu ích.”** Không đúng. Bộ đếm có thể bao gồm header, retransmission và traffic không thuộc payload nghiệp vụ.

**“TCP ACK làm tăng goodput.”** ACK hỗ trợ độ tin cậy và điều khiển luồng, nhưng bản thân ACK không phải payload ứng dụng mới.

**“TCP retransmission là dữ liệu hữu ích được truyền thêm.”** Không đúng. Retransmission tiêu thụ tài nguyên đường truyền nhưng thường không làm tăng số byte mới mà receiver application nhận.

**“UDP send rate là UDP goodput.”** Không đúng. Sender có thể phát nhanh hơn tốc độ receiver nhận; cần đo phía nhận, loss và duplicate.

**“Kết quả iperf3 chính là hiệu năng ứng dụng.”** Không đúng. iperf3 cô lập một phần đường truyền và socket; workload thật còn có framing, mã hóa, xử lý, database và logic nghiệp vụ.

**“Throughput cao đồng nghĩa request phản hồi nhanh.”** Không đúng. Queue dài hoặc batch lớn có thể tăng throughput nhưng làm latency và tail latency xấu đi.

**“Một lần benchmark đủ để kết luận.”** Không đúng. Kết quả phụ thuộc cross-traffic, CPU, RTT, congestion, thời gian warm-up và trạng thái mạng. Cần lặp lại và ghi điều kiện.

## 13. Quy trình chẩn đoán goodput thấp

Khi throughput ở interface cao nhưng ứng dụng nhận ít dữ liệu hữu ích, hãy kiểm tra theo lớp:

1. Xác nhận định nghĩa goodput: byte payload nào được tính, có loại message trùng, lỗi hoặc quá hạn không?
2. So sánh sender application bytes với receiver application bytes trong cùng khoảng thời gian.
3. Đối chiếu TCP/UDP socket counters và packet capture để tìm retransmission, loss, duplicate, reordering hoặc datagram truncation.
4. Kiểm tra IP fragmentation, MTU, tunnel overhead và packet size.
5. Với TCP, kiểm tra RTT, `cwnd`, `rwnd`, delivery rate, socket buffers và tốc độ đọc/ghi của ứng dụng.
6. Với UDP, so sánh offered rate và receive rate; kiểm tra sequence gap, duplicate, jitter và receiver queue.
7. Kiểm tra CPU, memory copy, encryption/compression, thread/worker saturation và downstream latency.
8. Kiểm tra NIC/interface drops, queue drops, driver counters và cross-traffic.
9. Chạy lại benchmark với cùng điểm đo và workload sau mỗi thay đổi.

Goodput là chỉ số gần với giá trị người dùng nhận được nhất khi mục tiêu là truyền payload. Throughput ở các lớp thấp hơn vẫn cần thiết để tìm overhead và bottleneck, nhưng phải đặt cạnh số byte hoặc operation thực sự được ứng dụng chấp nhận. Một báo cáo hiệu năng tốt luôn nêu rõ lớp đo, chiều truyền, thời gian, workload, loss/retransmission và latency, để con số có thể giải thích và tái lập.
