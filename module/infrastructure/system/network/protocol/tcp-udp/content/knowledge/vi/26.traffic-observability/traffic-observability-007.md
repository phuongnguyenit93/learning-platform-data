# Phân tích receive window, zero window và RTT

TCP dùng **receive window** để receiver báo cho sender biết nó còn có thể nhận bao nhiêu byte mà chưa làm tràn receive buffer. Nếu ứng dụng phía nhận đọc socket chậm, buffer có thể đầy và receiver quảng bá cửa sổ bằng 0 (**zero window**). Sender phải tạm dừng gửi dữ liệu mới cho đến khi receiver thông báo có chỗ trở lại. Cùng lúc đó, **round-trip time (RTT)** cho biết thời gian một segment đi đến peer và ACK tương ứng quay về; RTT biến động ảnh hưởng đến timeout và khả năng truyền dữ liệu.

Khi phân tích TCP chậm, cần phân biệt giới hạn do receiver (`rwnd`), giới hạn do mạng (`cwnd`/congestion control), và độ trễ trên đường đi (RTT). Một kết nối có RTT thấp vẫn có thể chậm vì zero window; một receiver có cửa sổ lớn vẫn có thể bị giới hạn bởi congestion window hoặc packet loss.

## 1. Receive window là gì?

TCP là byte stream tin cậy. Receiver có receive buffer để giữ byte đã đến TCP stack nhưng ứng dụng chưa đọc. Trong mỗi TCP segment, receiver quảng bá một giá trị **Window** để cho sender biết giới hạn dữ liệu chưa được xác nhận mà nó có thể nhận thêm.

Receive window thường được ký hiệu là `rwnd` (receiver window). Nó là cơ chế **flow control**, nhằm bảo vệ bộ đệm của receiver. Khi ứng dụng đọc dữ liệu khỏi socket, receive buffer có thêm chỗ và TCP stack có thể quảng bá một cửa sổ lớn hơn trong ACK tiếp theo hoặc một window update.

Ví dụ:

```text
Receiver receive buffer: 64 KiB
Byte đang chờ ứng dụng đọc: 48 KiB
Dung lượng còn trống xấp xỉ: 16 KiB

Receiver quảng bá rwnd khoảng 16 KiB
Sender giới hạn dữ liệu outstanding theo cửa sổ được quảng bá
```

Các con số trên chỉ minh họa. Receive window thực tế còn phụ thuộc cách hệ điều hành quản lý buffer, autotuning, memory pressure, TCP options và trạng thái connection.

## 2. TCP giới hạn dữ liệu đang bay như thế nào?

Sender phải tôn trọng ít nhất hai giới hạn quan trọng:

- **Receive window (`rwnd`):** giới hạn do receiver quảng bá để bảo vệ receive buffer.
- **Congestion window (`cwnd`):** giới hạn do sender duy trì để kiểm soát lượng dữ liệu đưa vào mạng.

Lượng dữ liệu đã gửi nhưng chưa được ACK (flight size) không được vượt quá giới hạn hiệu lực của cả hai cửa sổ. Mô hình đơn giản:

\[
\text{FlightSize} \leq \min(rwnd, cwnd)
\]

Vì vậy, throughput của một TCP flow có thể bị giới hạn bởi receiver hoặc bởi mạng. Nếu `rwnd` nhỏ hơn `cwnd`, flow có thể bị receiver-window-limited. Nếu `cwnd` nhỏ hơn `rwnd`, flow có thể bị congestion-window-limited.

| Quan sát | Diễn giải có thể có |
| --- | --- |
| `rwnd` nhỏ, `cwnd` lớn | Receiver hoặc receive buffer giới hạn tốc độ |
| `rwnd` lớn, `cwnd` nhỏ | Congestion control đang giới hạn dữ liệu outstanding |
| Cả hai đều lớn nhưng throughput thấp | Có thể do RTT, loss, application pacing, CPU, disk hoặc bottleneck khác |
| `rwnd = 0` | Receiver hiện không quảng bá thêm chỗ nhận dữ liệu mới |

Không nên kết luận nguyên nhân chỉ từ một giá trị cửa sổ. Cần xem diễn biến theo thời gian và đối chiếu với packet loss, RTT, tốc độ ứng dụng đọc/ghi và trạng thái endpoint.

## 3. Window field và TCP Window Scale

TCP header có trường Window dài 16 bit. Nếu chỉ dùng giá trị thô này, cửa sổ quảng bá tối đa là 65.535 byte. Với kết nối có bandwidth-delay product lớn, giới hạn đó có thể không đủ để giữ đường truyền bận.

TCP Window Scale option (RFC 7323) cho phép hai đầu thương lượng hệ số scale trong SYN và SYN-ACK. Sau khi thương lượng, giá trị cửa sổ quảng bá trong segment thông thường được diễn giải bằng cách dịch trái giá trị 16-bit theo số bit scale của phía quảng bá:

\[
\text{Effective Window} = \text{Window Field} \times 2^{\text{Scale}}
\]

Ví dụ, nếu Window field là `16.000` và scale là `4`, cửa sổ hiệu lực là `16.000 × 16 = 256.000` byte. Đây là cách diễn giải sau khi scale option được thương lượng; không áp dụng scale cho chính các SYN segment theo cách tính cửa sổ dữ liệu thông thường.

Mỗi đầu thông báo hệ số scale mà nó sẽ dùng khi quảng bá receive window của chính mình. Hai hướng của kết nối có thể có scale factor khác nhau. Nếu Window Scale không được thương lượng trong handshake, không thể diễn giải Window field bằng hệ số scale như trên.

## 4. Zero window xảy ra khi nào?

Zero window xuất hiện khi receiver quảng bá `rwnd = 0`. Tình huống thường gặp là TCP receive buffer đã đầy hoặc hệ điều hành tạm thời không thể cấp thêm receive memory. Nguyên nhân gốc thường nằm ở việc ứng dụng đọc socket không đủ nhanh:

- Event loop bị block bởi công việc CPU hoặc I/O khác.
- Worker pool hết worker hoặc xử lý request quá lâu.
- Ứng dụng đọc socket theo batch quá thưa.
- Parser hoặc downstream queue bị nghẽn khiến read loop ngừng đọc.
- Process bị pause, thiếu CPU hoặc chịu áp lực bộ nhớ.

Khi receiver quảng bá zero window, sender phải ngừng gửi thêm byte dữ liệu mới vượt quá cửa sổ. Những byte đã nằm trong mạng hoặc đã được receiver chấp nhận trước đó vẫn có thể đang được xử lý; zero window không có nghĩa kết nối đã đóng.

```mermaid
sequenceDiagram
    participant S as TCP sender
    participant R as TCP receiver
    participant A as Ứng dụng nhận
    S->>R: Data segments
    R->>A: Byte được đưa vào receive buffer
    Note over A: Ứng dụng đọc chậm; buffer đầy
    R-->>S: ACK, advertised window = 0
    Note over S: Dừng gửi dữ liệu mới
    A->>R: Đọc byte khỏi socket buffer
    R-->>S: Window update, window > 0
    S->>R: Tiếp tục gửi dữ liệu
```

Zero window là tín hiệu flow control từ receiver. Nó không tự nói rằng mạng đang congestion; mạng có thể hoàn toàn khỏe trong khi ứng dụng nhận không tiêu thụ dữ liệu kịp.

## 5. Persist timer và zero-window probe

Nếu receiver quảng bá zero window, sender dừng gửi dữ liệu mới. Nhưng một window update từ receiver có thể bị mất. Nếu cả hai đầu chỉ chờ nhau, sender có thể không biết khi nào cửa sổ mở lại.

TCP dùng cơ chế persist để tránh tình trạng này. Sender định kỳ gửi **zero-window probe** khi cửa sổ vẫn bằng 0. Probe giúp eliciting ACK để receiver quảng bá lại trạng thái window hiện tại. Khi receiver đã có chỗ, ACK có thể mang window lớn hơn 0 và sender tiếp tục truyền.

Persist probe khác với retransmission thông thường và TCP keepalive:

| Cơ chế | Mục tiêu |
| --- | --- |
| Zero-window/persist probe | Kiểm tra receiver có mở lại receive window hay chưa |
| Retransmission | Gửi lại dữ liệu bị mất hoặc chưa được ACK theo cơ chế TCP |
| TCP keepalive | Kiểm tra peer còn phản hồi trên kết nối idle sau khoảng thời gian keepalive đã cấu hình |

Không nên kết luận có packet loss chỉ vì thấy zero-window probe. Nó có thể là hành vi TCP bình thường khi receiver quảng bá cửa sổ bằng 0. Cần kiểm tra xem window update có xuất hiện sau khi ứng dụng đọc dữ liệu hay không.

## 6. Phân biệt zero window với congestion

Zero window và congestion đều có thể làm throughput giảm, nhưng nguyên nhân khác nhau:

| Dấu hiệu | Receiver flow control | Network congestion |
| --- | --- | --- |
| Giới hạn chính | `rwnd` | `cwnd` và thuật toán congestion control |
| Tín hiệu rõ | Advertised window giảm về 0 | Packet loss, ECN hoặc congestion signals tùy thuật toán |
| Nguyên nhân thường gặp | Ứng dụng peer đọc chậm, receive buffer đầy | Queue router đầy, đường truyền quá tải hoặc loss trên path |
| Sender phản ứng | Tạm dừng dữ liệu mới cho đến window update | Điều chỉnh tốc độ/congestion window theo thuật toán |
| Hướng kiểm tra | Receive queue, ứng dụng đọc socket, CPU/worker | RTT, retransmission, ECN, loss và interface queue drops |

Hai tình trạng có thể cùng xuất hiện. Ví dụ, receiver đọc chậm làm `rwnd` giảm trong khi uplink cũng đang mất packet. Cần phân tích cả window và congestion signals.

## 7. RTT là gì?

**Round-trip time (RTT)** là khoảng thời gian từ lúc một packet/segment được gửi đến khi phản hồi tương ứng quay về. Trong TCP, RTT sample thường được lấy bằng cách đo thời gian từ lúc sender gửi một segment đến khi nhận ACK xác nhận dữ liệu đó.

RTT phản ánh tổng thời gian của đường đi và đường về, bao gồm propagation delay, serialization delay, queueing delay và thời gian xử lý liên quan đến phản hồi TCP. RTT không giống thời gian xử lý nghiệp vụ của ứng dụng server: TCP ACK thường được kernel gửi mà không cần ứng dụng hoàn tất request.

Ví dụ:

```text
10:00:00.000  Sender gửi segment có dữ liệu
10:00:00.042  Sender nhận ACK xác nhận byte tương ứng

RTT sample xấp xỉ 42 ms
```

Đây là ví dụ đơn giản. Khi packet bị retransmit, việc gắn ACK với lần gửi đầu hay lần gửi lại có thể mơ hồ; TCP dùng quy tắc đo RTT để tránh lấy sample không đáng tin trong tình huống đó.

## 8. RTT, SRTT, RTTVAR và RTO

RTT thay đổi theo thời gian. TCP không nên dùng một sample duy nhất làm timeout cố định. TCP ước lượng RTT đã làm mượt (**SRTT**) và độ biến thiên RTT (**RTTVAR**) để tính retransmission timeout (**RTO**).

Khái niệm:

- **RTT sample:** một phép đo round trip cụ thể.
- **SRTT:** ước lượng RTT trung bình có làm mượt, phản ánh xu hướng gần đây.
- **RTTVAR:** ước lượng độ dao động của RTT sample quanh SRTT.
- **RTO:** thời gian sender chờ ACK trước khi retransmit dữ liệu chưa được xác nhận, theo thuật toán và giới hạn của TCP.

RFC 6298 mô tả thuật toán tính RTO dựa trên SRTT và RTTVAR. Khi chưa có đủ sample, TCP dùng giá trị khởi tạo; sau đó cập nhật estimate và áp dụng giới hạn tối thiểu/tối đa theo đặc tả. Khi retransmission timeout xảy ra, TCP thường áp dụng exponential backoff để tránh tạo thêm tải trên đường truyền đang có vấn đề.

Không nên đồng nhất RTT với RTO. RTT là phép đo/ước lượng độ trễ; RTO là timeout được tính từ ước lượng và độ biến thiên, có thể lớn hơn nhiều so với một RTT sample.

## 9. RTT khác latency của request ứng dụng

Một HTTP request có thể mất 200 ms trong khi TCP RTT chỉ 20 ms. Phần chênh lệch có thể đến từ server queue, xử lý ứng dụng, truy vấn database, gọi service khác hoặc truyền response lớn.

| Chỉ số | Đo điều gì? | Nguồn quan sát |
| --- | --- | --- |
| TCP RTT | Thời gian segment và ACK đi-về | TCP stack, packet capture, `ss -ti` |
| Application request latency | Thời gian từ request đến response ở giao thức ứng dụng | Client/server tracing và logs |
| TTFB | Thời gian từ lúc client bắt đầu request đến byte response đầu tiên | Browser/client instrumentation |
| Queueing delay | Thời gian dữ liệu chờ trong queue | Application metrics, qdisc/interface metrics, telemetry |

Nếu RTT thấp nhưng request latency cao, hãy điều tra server/application queue và dependency. Nếu RTT cao hoặc biến động mạnh, kiểm tra route, queueing trên path, wireless/mobile link, loss và congestion.

## 10. Bandwidth-delay product và cửa sổ TCP

Trên đường truyền có bandwidth cao và RTT lớn, sender cần nhiều byte outstanding để giữ link bận. Số byte có thể đang truyền trên đường đi được ước lượng bằng **bandwidth-delay product (BDP)**:

\[
\text{BDP} = \text{Bandwidth} \times \text{RTT}
\]

Ví dụ, đường truyền 100 Mbit/s với RTT 80 ms có BDP:

\[
100\times10^6\ \text{bit/s} \times 0.08\ \text{s} = 8\times10^6\ \text{bit}
\]

Tương đương khoảng 1 MB dữ liệu đang bay (theo đơn vị thập phân). Nếu cửa sổ hiệu lực nhỏ hơn nhiều so với BDP, sender có thể không có đủ dữ liệu outstanding để lấp đầy đường truyền.

Throughput giới hạn bởi cửa sổ có thể ước lượng đơn giản:

\[
\text{Throughput} \lesssim \frac{\min(rwnd,cwnd)}{RTT}
\]

Đây là mô hình gần đúng cho một flow trong điều kiện đơn giản; throughput thực tế còn phụ thuộc loss, protocol overhead, pacing, CPU, ứng dụng và nhiều yếu tố khác. Window scaling giúp TCP sử dụng receive window lớn hơn 65.535 byte khi hai đầu thương lượng option phù hợp.

## 11. Đọc receive window trong Wireshark

Trong packet details, mở **Transmission Control Protocol** và kiểm tra:

- `Window`: giá trị window field được quảng bá trong segment.
- `Window size value`: giá trị 16-bit thô.
- `Calculated window size`: giá trị đã áp dụng Window Scale nếu scale option được thương lượng.
- `Window scale`: hệ số scale được quảng bá trong SYN/SYN-ACK.
- `Acknowledgment Number`: byte kế tiếp mà sender của ACK mong đợi nhận.

Wireshark display filter thường hữu ích:

```text
# Packet quảng bá zero window
tcp.analysis.zero_window

# Zero-window probe
tcp.analysis.zero_window_probe

# Window update
tcp.analysis.window_update

# TCP retransmission
tcp.analysis.retransmission

# Duplicate ACK
tcp.analysis.duplicate_ack

# Một TCP stream cụ thể
tcp.stream eq 0
```

Tên analysis field có thể phụ thuộc phiên bản Wireshark. Nếu filter không được nhận diện, chọn packet rồi kiểm tra TCP analysis flags và trường Window trong packet details.

### Trình tự phân tích zero window

1. Lọc `tcp.stream eq N` để chỉ xem connection cần điều tra.
2. Tìm packet từ receiver có advertised window bằng 0.
3. Xem trước đó receive window giảm như thế nào và data rate của sender.
4. Tìm `ZeroWindowProbe` từ sender và ACK/window update từ receiver.
5. Xác định receiver có mở lại window hay duy trì zero window trong thời gian dài.
6. Đối chiếu timestamp với log ứng dụng và trạng thái CPU/worker phía nhận.

Một capture ở sender có thể thấy ACK từ receiver nhưng không cho biết ứng dụng receiver có đang xử lý request hay không. Cần telemetry phía server để xác định read loop và worker.

## 12. Đo RTT bằng packet capture

Trong một TCP stream, có thể ước lượng RTT bằng thời gian từ segment mang dữ liệu đến ACK xác nhận byte tương ứng. Wireshark thường hiển thị TCP analysis và có thể cung cấp ACK RTT trong packet details khi có thể xác định quan hệ segment/ACK.

Khi tự đo từ capture, cần cẩn thận:

- Đối chiếu đúng sequence range với ACK number xác nhận byte kế tiếp.
- ACK có thể xác nhận nhiều segment cùng lúc (cumulative ACK).
- Delayed ACK có thể làm sample lớn hơn thời gian truyền một chiều.
- Retransmission làm mơ hồ ACK đang xác nhận lần gửi nào; không lấy sample tùy tiện.
- Capture offload (TSO/GSO/GRO/LRO) có thể làm packet trên host capture khác hình dạng packet thực tế trên wire.
- Capture clock và điểm bắt gói ảnh hưởng phép đo; capture hai máy cần đồng bộ thời gian nếu so timestamp giữa hai host.

RTT từ capture là chỉ báo của transport path, không thay thế distributed tracing để đo thời gian nghiệp vụ.

## 13. Quan sát TCP RTT và window trên Linux

Lệnh `ss -ti` hiển thị thông tin TCP nội bộ mà kernel cung cấp cho socket:

```bash
# Xem thông tin chi tiết các TCP socket
ss -ti

# Lọc theo endpoint/port khi cần (cú pháp filter tùy phiên bản iproute2)
ss -tin '( dport = :443 )'

# Xem thống kê TCP tổng hợp
nstat -az | grep '^Tcp'
```

Tùy kernel và iproute2, output có thể chứa các trường như `rtt`, `rto`, `cwnd`, `mss`, `unacked`, `retrans`, `delivery_rate`, `rwnd_limited` hoặc `sndbuf_limited`. Không phải phiên bản nào cũng hiển thị tất cả trường. Các trường này thường mô tả trạng thái phía local của socket; chúng không thay thế capture/telemetry ở peer.

Trong ứng dụng Linux, `TCP_INFO` qua `getsockopt()` có thể cung cấp cấu trúc thông tin TCP như RTT ước lượng, RTO, retransmission và congestion state. Cấu trúc và field có thể thay đổi theo kernel; code cần kiểm tra độ dài và phiên bản struct phù hợp.

## 14. Phân biệt các nguyên nhân thường gặp

| Dấu hiệu | Khả năng | Hướng kiểm tra |
| --- | --- | --- |
| Receiver quảng bá zero window lâu | Ứng dụng nhận không đọc socket hoặc buffer bị giữ đầy | Read loop, worker pool, downstream queue, CPU và memory |
| Window giảm rồi mở lại theo chu kỳ | Receiver đọc theo batch hoặc ứng dụng có xử lý theo đợt | Correlate window update với lịch xử lý và queue depth |
| RTT tăng đồng thời retransmission tăng | Congestion, loss hoặc route/path thay đổi | Interface drops, queue, route, ECN và packet capture hai đầu |
| RTT ổn định thấp nhưng request chậm | Thời gian xử lý ứng dụng hoặc queue phía server | Distributed tracing, server logs, database/dependency latency |
| `rwnd` lớn nhưng throughput vẫn thấp | `cwnd`, pacing, loss, CPU hoặc ứng dụng giới hạn tốc độ | `ss -ti`, retransmission, delivery rate và app metrics |
| Zero-window probe xuất hiện | Sender đang kiểm tra receiver window bằng persist mechanism | Tìm window update và xem receiver có tiếp tục đọc không |
| Window field nhỏ nhưng calculated window lớn | Window Scale đã được thương lượng | Kiểm tra SYN/SYN-ACK và scale factor hai hướng |

## 15. Quy trình điều tra một kết nối TCP chậm

1. Xác định đúng 5-tuple và TCP stream; ghi nhận thời điểm bắt đầu triệu chứng.
2. Đo RTT theo thời gian, không chỉ lấy một sample; so sánh với baseline.
3. Quan sát advertised receive window và xác định có zero window hoặc window update lặp lại không.
4. Kiểm tra Window Scale đã được thương lượng chưa; đọc calculated window thay vì chỉ nhìn raw 16-bit field.
5. Kiểm tra retransmission, duplicate ACK, SACK và dấu hiệu congestion.
6. Dùng `ss -ti` hoặc `TCP_INFO` để xem RTT/RTO/cwnd và giới hạn socket phía local.
7. Kiểm tra ứng dụng receiver có đọc socket đều đặn không; xem event loop, worker, queue và downstream dependency.
8. Đối chiếu TCP RTT với application latency để xác định thời gian mất ở mạng hay trong xử lý ứng dụng.
9. Thử thay đổi có kiểm soát và đo lại; không tăng receive buffer hoặc thay timer chỉ dựa trên một packet.

## 16. Những điểm cần nhớ

- Receive window (`rwnd`) do receiver quảng bá để bảo vệ receive buffer; nó là flow control.
- Congestion window (`cwnd`) do sender quản lý để kiểm soát tải lên mạng; nó khác `rwnd`.
- Flight size bị giới hạn bởi cả hai cửa sổ; cửa sổ hiệu lực thường là giới hạn nhỏ hơn.
- Window Scale được thương lượng trong handshake để diễn giải receive window lớn hơn giá trị 16-bit thô.
- Zero window thường chỉ ra receiver không còn chỗ nhận dữ liệu mới; persist probe giúp phát hiện window update bị mất.
- Zero-window probe khác retransmission và TCP keepalive.
- RTT đo thời gian transport đi-về; nó không đồng nghĩa với thời gian xử lý request của ứng dụng.
- SRTT và RTTVAR được dùng để tính RTO; RTT sample và RTO là hai khái niệm khác nhau.
- BDP giúp ước lượng lượng dữ liệu cần outstanding để tận dụng đường truyền có bandwidth và RTT nhất định.
- Dùng Wireshark, `ss -ti`, `TCP_INFO` và application tracing cùng nhau để phân biệt receiver-limited, congestion-limited và application-limited.
