# Băng thông, thông lượng, độ trễ, jitter và mất gói

Khi gọi video bị giật, tải một tệp mất quá lâu hoặc một trò chơi trực tuyến phản hồi chậm, nguyên nhân thường được mô tả chung là “mạng yếu”. Nhưng các hiện tượng này có thể xuất phát từ những vấn đề khác nhau: đường truyền không đủ dung lượng, hàng đợi mạng quá dài, gói tin bị mất, thời gian truyền thay đổi thất thường hoặc máy chủ xử lý chậm.

Để chẩn đoán đúng, cần phân biệt năm khái niệm:

- **Bandwidth (băng thông):** tốc độ dữ liệu tối đa mà một liên kết hoặc đường truyền có thể mang theo trong điều kiện xác định.
- **Throughput (thông lượng):** tốc độ dữ liệu thực tế được truyền qua một điểm hoặc một đường truyền trong khoảng thời gian đo.
- **Latency (độ trễ):** thời gian cần để dữ liệu đi từ nguồn đến đích; thường phải nói rõ là một chiều hay khứ hồi.
- **Jitter:** mức biến thiên thời gian đến hoặc độ trễ giữa các gói tin.
- **Packet loss (mất gói):** tỷ lệ gói được gửi nhưng không đến nơi hoặc không được nhận hợp lệ trong khoảng đo.

Các chỉ số liên quan nhưng không thay thế nhau. Một kết nối có bandwidth cao vẫn có thể có latency lớn; throughput cao không bảo đảm jitter thấp; packet loss nhỏ vẫn có thể gây ảnh hưởng rõ rệt đến thoại hoặc truyền dữ liệu TCP. Bài này giải thích cách đo, cách tính và cách liên hệ các chỉ số với hành vi của ứng dụng.

## 1. Băng thông (bandwidth)

Bandwidth mô tả năng lực truyền dữ liệu của một liên kết. Trong mạng máy tính, nó thường được biểu diễn bằng bit trên giây:

- bps: bit per second.
- Kbps: kilobit trên giây.
- Mbps: megabit trên giây.
- Gbps: gigabit trên giây.

Trong hệ SI dùng cho tốc độ mạng, 1 Mbps thường được hiểu là 1.000.000 bit/giây và 1 Gbps là 1.000.000.000 bit/giây. Cần phân biệt bit với byte: 1 byte = 8 bit. Vì vậy, đường truyền 100 Mbps có tốc độ lý thuyết tương đương 12,5 MB/s trước khi tính overhead giao thức và các giới hạn khác.

### Bandwidth của một liên kết và của cả đường đi

Một đường truyền end-to-end thường đi qua nhiều liên kết và thiết bị. Nếu các liên kết nối tiếp có dung lượng lần lượt là 1 Gbps, 500 Mbps và 100 Mbps, năng lực truyền end-to-end không thể vượt quá nút thắt 100 Mbps trong điều kiện các luồng cùng chia sẻ đường đi đó.

~~~mermaid
flowchart LR
    A["Client"] -->|"1 Gbps"| R1["Router A"]
    R1 -->|"500 Mbps"| R2["Router B"]
    R2 -->|"100 Mbps"| S["Server"]
    S -.-> N["Bottleneck: 100 Mbps"]
~~~

Đối với một đường đi đơn giản gồm các liên kết nối tiếp, bandwidth khả dụng thường bị giới hạn bởi liên kết có năng lực nhỏ nhất. Trong mạng thực tế, nhiều luồng cùng chia sẻ liên kết, định tuyến có thể thay đổi, và chính sách QoS có thể phân chia năng lực; vì vậy bandwidth danh nghĩa của từng cổng không phải lúc nào cũng là bandwidth dành riêng cho một ứng dụng.

### Bandwidth danh nghĩa và tốc độ hữu ích

Nhà cung cấp có thể quảng cáo tốc độ cổng hoặc gói truy cập là 1 Gbps. Con số đó thường mô tả tốc độ đường truyền ở một ranh giới cụ thể. Ứng dụng còn chịu ảnh hưởng của:

- Overhead Ethernet, IP, TCP/UDP, TLS và giao thức ứng dụng.
- Dung lượng của các liên kết trung gian.
- Lưu lượng của người dùng khác.
- Khả năng xử lý của CPU, NIC, router và máy chủ.
- Giới hạn cửa sổ TCP, congestion control và tốc độ đọc/ghi lưu trữ.
- Chất lượng tín hiệu và retransmission trên đường truyền.

Do đó, không nên lấy bandwidth được quảng cáo làm tốc độ tải tệp chắc chắn nhận được.

### Bit, byte và cách đọc tốc độ

| Đơn vị | Ý nghĩa |
|---|---|
| 1 bit | Một chữ số nhị phân. |
| 1 byte (B) | 8 bit. |
| 1 Mbps | 1.000.000 bit/giây. |
| 1 MB/s | 1.000.000 byte/giây, tương đương 8 Mbps. |
| 1 MiB/s | 1.048.576 byte/giây. |

Ví dụ, tốc độ tải 80 Mbps tương đương khoảng 10 MB/s theo đơn vị thập phân, chưa trừ overhead. Ứng dụng hiển thị MB/s còn công cụ mạng thường hiển thị Mbps; nhầm bit và byte sẽ làm kết quả lệch hệ số 8.

## 2. Throughput và goodput

**Throughput** là lượng dữ liệu thực tế đi qua một điểm đo trong một đơn vị thời gian. Một cách tính cơ bản:

\[
\text{Throughput} =
\frac{\text{tổng số bit truyền trong khoảng đo}}{\text{thời gian đo}}
\]

Ví dụ, một kết nối truyền 60 MB trong 8 giây. Theo đơn vị thập phân:

\[
\text{Throughput} =
\frac{60 \times 8 \text{ Mbit}}{8 \text{ s}}
= 60 \text{ Mbps}
\]

Throughput phụ thuộc vào vị trí đặt điểm đo và loại byte được đếm. Công cụ đo ở tầng Ethernet, IP, TCP và ứng dụng có thể cho kết quả khác nhau vì mỗi tầng tính những phần overhead khác nhau.

### Goodput – dữ liệu hữu ích đến ứng dụng

Goodput là tốc độ dữ liệu hữu ích mà ứng dụng nhận được, thường không tính header giao thức, dữ liệu retransmission và các byte không đóng góp vào nội dung ứng dụng.

Ví dụ, một tệp 100 MB được tải hoàn chỉnh trong 10 giây:

\[
\text{Goodput} =
\frac{100 \text{ MB} \times 8}{10 \text{ s}}
= 80 \text{ Mbps}
\]

Nếu bộ đếm ở tầng mạng cho thấy throughput 92 Mbps, phần chênh lệch có thể đến từ header, xác nhận, retransmission hoặc dữ liệu điều khiển. Con số cụ thể phụ thuộc cách công cụ đo và cách định nghĩa goodput.

### Throughput thay đổi theo thời gian

Thông lượng không nhất thiết ổn định. Một phép đo trong 1 giây có thể khác phép đo trong 1 phút vì:

- TCP đang tăng congestion window sau khi kết nối bắt đầu.
- Ứng dụng có các đợt đọc/ghi dữ liệu không liên tục.
- Hàng đợi router thay đổi theo tải.
- Một luồng khác bắt đầu hoặc kết thúc việc truyền.
- Wi-Fi thay đổi tốc độ điều chế theo chất lượng tín hiệu.
- Máy chủ hoặc thiết bị lưu trữ không cung cấp dữ liệu đủ nhanh.

Vì vậy, báo cáo throughput nên kèm thời gian đo, kích thước dữ liệu, số luồng, giao thức, điểm đo và điều kiện tải.

### Throughput và goodput khác nhau ở đâu?

| Chỉ số | Dữ liệu được tính | Mục đích |
|---|---|---|
| Link rate | Tốc độ tín hiệu hoặc tốc độ liên kết danh nghĩa | Mô tả năng lực lớp liên kết. |
| Network throughput | Byte/bit quan sát tại điểm đo mạng | Đo tốc độ truyền qua giao diện hoặc đường đi. |
| Transport throughput | Dữ liệu quan sát ở TCP/UDP | Đánh giá thông lượng tầng vận chuyển. |
| Application goodput | Nội dung ứng dụng hữu ích nhận được | Đánh giá tốc độ mà người dùng thực sự nhận. |

Không có một quy ước duy nhất cho mọi công cụ. Khi so sánh số liệu, cần đọc tài liệu để biết công cụ đếm header, retransmission và dữ liệu trùng như thế nào.

## 3. Độ trễ (latency)

Latency là khoảng thời gian dữ liệu cần để đi qua hệ thống. Với một gói tin, độ trễ một chiều là thời gian từ khi gói được gửi tại nguồn đến khi được nhận tại đích. Độ trễ khứ hồi (Round-Trip Time – RTT) là thời gian từ khi gửi một thông điệp đến khi nhận được phản hồi tương ứng.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request / probe
    Note over C,S: One-way delay
    S-->>C: Response
    Note over C,S: RTT = request path + response path + processing
~~~

RTT không nhất thiết bằng hai lần latency một chiều. Đường đi và đường về có thể khác nhau; thời gian máy chủ xử lý cũng có thể nằm trong RTT nếu phép đo chờ phản hồi từ ứng dụng.

### Các thành phần của độ trễ

Độ trễ trên một đường truyền thường gồm bốn thành phần chính:

1. **Processing delay:** thời gian thiết bị kiểm tra header, tra bảng định tuyến, áp dụng chính sách và xử lý gói.
2. **Queueing delay:** thời gian gói phải chờ trong hàng đợi trước khi được truyền.
3. **Transmission delay:** thời gian đẩy toàn bộ bit của gói lên liên kết.
4. **Propagation delay:** thời gian tín hiệu lan truyền qua môi trường vật lý.

~~~mermaid
flowchart LR
    A["Packet arrives"] --> B["Processing"]
    B --> C["Queueing"]
    C --> D["Transmission"]
    D --> E["Propagation"]
    E --> F["Next hop"]
~~~

Với đường đi qua nhiều hop, các thành phần được cộng dồn theo từng hop. Một số thành phần có thể chồng lấp giữa các gói nhờ pipeline, nhưng thời gian hoàn tất của một gói vẫn phụ thuộc vào đường đi và cơ chế chuyển tiếp.

### Transmission delay

Transmission delay là thời gian cần để đưa toàn bộ gói có kích thước \(L\) bit lên liên kết có tốc độ \(R\) bit/giây:

\[
d_{trans} = \frac{L}{R}
\]

Ví dụ, truyền một gói có kích thước 1.500 byte trên liên kết 100 Mbps (giả sử 1.500 byte là toàn bộ số bit được tính trong phép chia và bỏ qua overhead khác):

\[
d_{trans} =
\frac{1500 \times 8}{100 \times 10^6}
= 0,00012 \text{ s}
= 0,12 \text{ ms}
\]

Kích thước gói và tốc độ liên kết quyết định thời gian serialization. Tăng bandwidth làm giảm transmission delay, nhưng không làm tín hiệu truyền nhanh hơn trong cáp quang.

### Propagation delay

Propagation delay phụ thuộc khoảng cách và tốc độ lan truyền tín hiệu trong môi trường:

\[
d_{prop} = \frac{\text{khoảng cách}}{\text{tốc độ lan truyền}}
\]

Trong cáp quang, tốc độ lan truyền thường vào khoảng 200.000 km/s, thấp hơn tốc độ ánh sáng trong chân không. Với khoảng cách 2.000 km, propagation delay một chiều xấp xỉ:

\[
d_{prop} =
\frac{2000}{200000} \text{ s}
= 0,01 \text{ s}
= 10 \text{ ms}
\]

Ngay cả khi bandwidth rất cao, tín hiệu vẫn cần thời gian vật lý để đi qua khoảng cách. Đây là lý do kết nối xuyên lục địa có thể có RTT lớn dù đường truyền có dung lượng hàng chục Gbps.

### Queueing delay

Queueing delay xuất hiện khi gói đến thiết bị nhanh hơn khả năng thiết bị có thể truyền tiếp. Gói phải đợi các gói đứng trước trong buffer.

Queueing delay biến động theo tải. Khi đường truyền gần bão hòa, hàng đợi có thể tăng nhanh và độ trễ tăng mạnh. Nếu buffer quá lớn, gói có thể không bị mất nhưng phải chờ lâu; hiện tượng này có thể tạo bufferbloat.

### Processing delay

Router, firewall, NAT, load balancer hoặc máy chủ cần thời gian để xử lý gói. Thiết bị chuyên dụng thường xử lý nhanh, nhưng các chức năng phức tạp, bảng trạng thái lớn hoặc CPU quá tải có thể làm processing delay tăng.

### Tổng độ trễ trên đường đi

Một mô hình đơn giản:

\[
d_{total} =
\sum_{h=1}^{H}
(d_{proc,h}+d_{queue,h}+d_{trans,h}+d_{prop,h})
\]

Trong đó H là số hop. Công thức là mô hình phân rã để phân tích; phép đo thực tế có thể bao gồm thêm thời gian xử lý ứng dụng, DNS, thiết lập TCP/TLS và các hàng đợi ở host.

## 4. RTT, latency ứng dụng và độ trễ đuôi

Ping thường đo RTT đến một đích bằng ICMP Echo, nhưng RTT của ping không nhất thiết giống thời gian một request HTTP hoặc RPC hoàn tất.

Một request ứng dụng có thể gồm:

- DNS lookup.
- Thiết lập TCP connection hoặc tái sử dụng connection hiện có.
- TLS handshake nếu cần.
- Truyền request.
- Thời gian xử lý tại server.
- Truy vấn database hoặc gọi service phụ thuộc.
- Truyền response về client.

Nếu connection đã được tái sử dụng, DNS/TCP/TLS có thể không xuất hiện trong mỗi request. Vì vậy, cần đo đúng phần đang gây chậm.

### Trung bình và percentile

Latency thường được báo cáo bằng p50, p95 và p99:

- p50: một nửa số phép đo có latency thấp hơn hoặc bằng giá trị này.
- p95: 95% số phép đo thấp hơn hoặc bằng giá trị này.
- p99: 99% số phép đo thấp hơn hoặc bằng giá trị này.

Trung bình có thể che khuất một nhóm request rất chậm. Ví dụ, 99 request mất 10 ms và một request mất 2 giây tạo trung bình khoảng 29,9 ms. Với mẫu nhỏ như vậy, p99 phụ thuộc cách ước lượng percentile; theo nearest-rank, p99 là giá trị quan sát thứ 99 (10 ms), còn giá trị cực đại là 2 giây. Vì cách tính percentile tại ranh giới khác nhau, hãy giữ cùng phương pháp khi so sánh và xem thêm maximum để không bỏ sót ngoại lệ.

### Latency và tải

Khi tải tăng, queueing delay thường là thành phần tăng nhanh nhất. Một hệ thống có thể có latency thấp khi chỉ có một client nhưng latency tăng mạnh khi nhiều client cùng gửi dữ liệu. Vì vậy, cần đo latency ở nhiều mức tải và ghi nhận p95/p99, không chỉ đo một request đơn lẻ.

## 5. Bandwidth-Delay Product (BDP)

Bandwidth-Delay Product mô tả lượng dữ liệu có thể đang “trên đường” trong một đường truyền có bandwidth \(B\) và RTT \(T\):

\[
BDP = B \times RTT
\]

Nếu bandwidth tính bằng bit/giây và RTT tính bằng giây, BDP có đơn vị bit. Chia cho 8 để đổi sang byte.

Ví dụ, một đường truyền có bandwidth 100 Mbps và RTT 40 ms:

\[
BDP = 100 \times 10^6 \times 0,04
= 4 \times 10^6 \text{ bit}
= 500.000 \text{ byte}
\]

Để giữ đường truyền bận liên tục trong điều kiện lý tưởng, hệ thống cần có đủ dữ liệu đang bay trên đường đi, xấp xỉ 500 KB trong ví dụ này.

### Vì sao BDP quan trọng với TCP?

TCP điều khiển lượng dữ liệu chưa được xác nhận đang lưu hành thông qua congestion window và receive window. Nếu cửa sổ hiệu dụng nhỏ hơn BDP, sender có thể phải chờ ACK trước khi gửi thêm dữ liệu, làm đường truyền không được sử dụng hết.

Một mô hình gần đúng cho giới hạn do cửa sổ:

\[
\text{Throughput} \lesssim
\frac{\min(cwnd,rwnd)}{RTT}
\]

Trong đó cwnd và rwnd được tính bằng byte; công thức bỏ qua overhead, loss, pacing và các yếu tố khác. Congestion window bị giới hạn bởi thuật toán congestion control; receive window phản ánh khả năng nhận của phía bên kia.

BDP giúp giải thích vì sao kết nối đường dài tốc độ cao cần cửa sổ đủ lớn và cơ chế TCP window scaling. Tăng cửa sổ vô hạn không phải giải pháp: nếu mạng không có năng lực hoặc đang tắc nghẽn, gửi nhiều dữ liệu hơn có thể làm hàng đợi và mất gói tăng.

## 6. Jitter – biến thiên độ trễ

Jitter mô tả độ biến thiên thời gian truyền hoặc thời gian đến giữa các gói. Hai luồng có cùng latency trung bình vẫn có thể có jitter khác nhau:

- Luồng A: các gói đến sau khoảng 20 ms, 20 ms, 20 ms, 20 ms.
- Luồng B: các gói đến sau khoảng 5 ms, 35 ms, 12 ms, 28 ms.

Nếu chỉ nhìn trung bình, hai luồng có thể tương tự; nhưng luồng B có thời gian đến không đều hơn. Với thoại và video thời gian thực, jitter cao làm bộ phát lại khó duy trì nhịp phát ổn định.

### Jitter không phải một công thức duy nhất

Trong thực tế, thuật ngữ jitter có thể chỉ:

- Biến thiên giữa các khoảng thời gian đến liên tiếp.
- Độ biến thiên của one-way delay.
- Độ biến thiên của inter-packet delay.
- Một ước lượng jitter theo giao thức RTP.

Do đó, khi báo cáo jitter cần ghi rõ cách tính, đơn vị, cửa sổ đo và điểm quan sát. Không nên so sánh hai con số jitter nếu công cụ dùng định nghĩa khác nhau.

### Interarrival variation trong RTP

RTP định nghĩa một ước lượng interarrival jitter dựa trên biến thiên transit time của các gói liên tiếp. Nếu \(S_i\) là timestamp RTP của gói i và \(R_i\) là thời điểm nhận được quy đổi sang cùng đơn vị đồng hồ RTP, transit time là:

\[
T_i = R_i - S_i
\]

Độ chênh transit giữa hai gói liên tiếp:

\[
D(i-1,i) = |T_i - T_{i-1}|
\]

Ước lượng jitter được làm mượt theo thời gian, thường theo dạng:

\[
J_i = J_{i-1} + \frac{D(i-1,i)-J_{i-1}}{16}
\]

Đây là cách ước lượng theo RTP, không đồng nhất với mọi định nghĩa jitter trong công cụ đo mạng. Đồng hồ thời gian thực của sender và receiver không cần đồng bộ tuyệt đối để tính biến thiên này: độ lệch clock cố định triệt tiêu khi lấy hiệu transit liên tiếp. Tuy nhiên, timestamp RTP và thời điểm nhận phải được quy đổi đúng cùng thang thời gian; sai lệch tốc độ clock, cách lấy mẫu và thứ tự gói vẫn ảnh hưởng kết quả.

### Jitter buffer

Ứng dụng thoại/video có thể dùng jitter buffer để giữ gói đến sớm và phát lại theo nhịp đều hơn. Buffer lớn giúp hấp thụ biến thiên nhưng làm tăng latency. Buffer nhỏ giảm độ trễ nhưng dễ bị underrun khi gói đến muộn.

Ứng dụng phải cân bằng:

- Độ trễ chấp nhận được.
- Mức jitter của mạng.
- Khả năng che giấu mất gói.
- Tốc độ phát lại và đồng bộ âm thanh/video.

Jitter buffer không sửa được mạng; nó đổi một phần latency để giảm tác động của biến thiên thời gian đến.

## 7. Packet loss – mất gói

Packet loss xảy ra khi gói được gửi nhưng không đến đích hoặc không được nhận hợp lệ. Tỷ lệ mất gói trong một khoảng đo có thể tính:

\[
\text{Loss rate} =
\frac{\text{số gói bị mất}}{\text{số gói đã gửi}}
\times 100\%
\]

Ví dụ, gửi 10.000 gói và nhận thiếu 20 gói:

\[
\text{Loss rate} =
\frac{20}{10000}\times 100\%
= 0,2\%
\]

Phải xác định cách đếm gói bị mất. Gói đến trễ sau timeout, gói bị trùng và gói đến sai thứ tự có thể được phân loại khác nhau bởi từng công cụ.

### Nguyên nhân mất gói

- **Congestion:** hàng đợi đầy, thiết bị phải drop gói.
- **Lỗi vật lý:** nhiễu, suy hao, cáp hoặc đầu nối lỗi, tín hiệu vô tuyến yếu.
- **Buffer overflow:** buffer ở NIC, switch, router hoặc host không đủ.
- **Policing:** thiết bị loại gói vượt mức lưu lượng đã cam kết.
- **Routing hoặc cấu hình sai:** gói đi vào đường không hợp lệ hoặc bị firewall chặn.
- **Host overload:** kernel hoặc ứng dụng không xử lý kịp, làm rơi gói ở receive queue.
- **Wireless interference:** va chạm, nhiễu kênh, chuyển vùng hoặc retransmission ở lớp liên kết.

Mất gói tại một điểm không nhất thiết có cùng nguyên nhân với mất gói tại điểm khác. Cần xác định vị trí drop trước khi thay đổi cấu hình.

### TCP phản ứng với packet loss

TCP cung cấp luồng byte tin cậy. Khi phát hiện mất dữ liệu, TCP có thể retransmit segment. Congestion control thường điều chỉnh tốc độ gửi hoặc congestion window để phản ứng với dấu hiệu tắc nghẽn. Vì vậy, packet loss có thể làm:

- Tăng thời gian hoàn tất do retransmission.
- Giảm throughput do congestion window giảm.
- Tăng latency do phải đợi phát hiện và truyền lại.
- Làm các byte phía sau bị giữ lại ở tầng ứng dụng do TCP giữ thứ tự luồng byte.

TCP che giấu nhiều mất gói đối với ứng dụng, nhưng chi phí vẫn thể hiện qua độ trễ và throughput. Không nên hiểu “ứng dụng không báo lỗi” là mạng không mất gói.

### UDP và packet loss

UDP không tự truyền lại hoặc đảm bảo thứ tự gói. Nếu một datagram bị mất, ứng dụng có thể không nhận được nó. Ứng dụng thời gian thực đôi khi chấp nhận mất một lượng nhỏ để giữ latency thấp; ứng dụng khác có thể tự triển khai retransmission, FEC hoặc cơ chế sửa lỗi.

Không phải mọi ứng dụng UDP đều chấp nhận mất gói. Ví dụ, giao thức truyền tệp trên UDP vẫn cần cơ chế reliability ở tầng ứng dụng nếu muốn dữ liệu đầy đủ.

### Mất gói và reordering

**Packet reordering** là gói đến sai thứ tự gửi. Nó không nhất thiết là mất gói: gói đến muộn có thể vẫn xuất hiện sau đó. TCP có thể thấy segment đến không đúng thứ tự và phải chờ hoặc xử lý duplicate ACK/SACK; ứng dụng UDP cần sequence number nếu muốn phát hiện thứ tự.

Không nên cộng mọi gói đến sai thứ tự vào packet loss nếu công cụ vẫn ghi nhận chúng đã đến.

## 8. Quan hệ giữa latency, jitter, loss và throughput

Các chỉ số có thể ảnh hưởng lẫn nhau:

- Queueing delay tăng khi liên kết tắc nghẽn; queue dài cũng làm latency và jitter tăng.
- Buffer đầy có thể gây packet loss.
- TCP retransmission sau loss làm throughput hữu ích giảm và latency tăng.
- RTT lớn có thể giới hạn throughput nếu cửa sổ dữ liệu không đủ lớn.
- Jitter cao ảnh hưởng ứng dụng thời gian thực dù throughput trung bình vẫn đủ.
- Loss thấp nhưng xảy ra theo cụm (burst loss) có thể gây hại hơn cùng tỷ lệ loss phân bố đều.

~~~mermaid
flowchart TD
    A["Tải mạng tăng"] --> B["Hàng đợi tăng"]
    B --> C["Queueing delay / jitter tăng"]
    B --> D["Buffer đầy"]
    D --> E["Packet loss"]
    E --> F["TCP retransmission / giảm congestion window"]
    F --> G["Goodput giảm, latency tăng"]
~~~

### Các kiểu triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Chỉ số cần kiểm tra |
|---|---|---|
| Tải tệp chậm nhưng ping ổn định | Throughput thấp, cửa sổ TCP nhỏ, server hoặc storage chậm | Goodput, throughput, RTT, TCP retransmission |
| Ping tăng mạnh khi tải lớn | Queueing delay hoặc bufferbloat | RTT khi idle và khi tải, queue length |
| Thoại bị méo hoặc ngắt quãng | Jitter hoặc burst loss | Jitter, packet loss theo thời gian |
| RTT cao ổn định | Khoảng cách, đường đi dài, processing delay | RTT theo hop, one-way delay nếu đồng hồ đồng bộ |
| Throughput dao động | Congestion, Wi-Fi rate adaptation, competing flows | Throughput theo cửa sổ, loss, retransmission, signal quality |
| Chỉ một ứng dụng chậm | DNS, TLS, server, database hoặc logic ứng dụng | Tracing theo request, thời gian xử lý từng chặng |

Một triệu chứng không đủ để kết luận nguyên nhân. Cần đo nhiều lớp và so sánh với baseline.

## 9. Congestion, hàng đợi và bufferbloat

Congestion xảy ra khi lưu lượng đến một tài nguyên mạng vượt quá khả năng phục vụ trong một khoảng thời gian. Router hoặc switch phải xếp gói vào hàng đợi; khi buffer đầy, gói mới có thể bị loại.

### Drop-tail queue

Một hàng đợi drop-tail thường giữ gói cho đến khi buffer đầy rồi loại các gói đến sau. Cách này đơn giản nhưng có thể gây:

- Queueing delay lớn khi buffer dài.
- Nhiều luồng cùng giảm tốc khi xảy ra mất gói.
- Hiện tượng global synchronization trong một số điều kiện TCP.
- Burst loss khi hàng đợi tràn.

### Bufferbloat

Bufferbloat xảy ra khi buffer quá lớn và hàng đợi giữ nhiều gói trong thời gian dài. Gói không bị mất ngay, nhưng latency tăng mạnh dưới tải. Người dùng có thể thấy tải tệp vẫn nhanh nhưng cuộc gọi, game hoặc SSH bị trễ.

### Active Queue Management (AQM)

AQM như RED hoặc các cơ chế hiện đại như CoDel/PIE cố gắng quản lý hàng đợi trước khi buffer đầy, bằng cách đánh dấu hoặc loại gói theo chính sách. Mục tiêu là giữ queueing delay trong giới hạn và báo hiệu congestion sớm hơn.

ECN (Explicit Congestion Notification) có thể cho phép thiết bị đánh dấu congestion thay vì drop gói, nếu các thành phần trên đường đi hỗ trợ và được cấu hình tương thích. ECN không loại bỏ congestion; nó cung cấp tín hiệu để sender điều chỉnh.

### Traffic shaping và policing

- **Shaping:** làm mượt lưu lượng bằng cách xếp hàng và phát theo tốc độ định trước.
- **Policing:** kiểm tra lưu lượng theo chính sách và có thể drop hoặc mark gói vượt ngưỡng.

Shaping thường đổi burst thành queueing delay; policing có thể làm tăng loss nếu nguồn gửi vượt mức. Hai cơ chế phục vụ mục đích quản lý tài nguyên khác nhau.

## 10. TCP, cửa sổ và giới hạn thông lượng

Throughput của TCP bị ảnh hưởng bởi nhiều giới hạn:

- Bandwidth của bottleneck.
- RTT.
- Congestion window (cwnd).
- Receive window (rwnd).
- Packet loss và congestion control.
- CPU, socket buffer và tốc độ đọc/ghi của ứng dụng.

Trong một mô hình gần đúng, throughput bị giới hạn bởi:

\[
\text{TCP throughput} \lesssim
\min\left(
\text{bottleneck bandwidth},
\frac{\text{effective window}}{RTT}
\right)
\]

Effective window thường không vượt quá giá trị nhỏ hơn giữa cwnd và rwnd. Công thức không tính mọi chi phí giao thức và không mô tả đầy đủ các thuật toán congestion control hiện đại, nhưng hữu ích để hiểu quan hệ giữa RTT, cửa sổ và tốc độ.

### Ví dụ cửa sổ quá nhỏ

Giả sử RTT là 100 ms và cửa sổ hiệu dụng chỉ 64 KiB:

\[
\text{Throughput} \lesssim
\frac{65536 \times 8}{0,1}
\approx 5,24 \text{ Mbps}
\]

Dù bottleneck link có thể là 1 Gbps, cửa sổ nhỏ giới hạn tốc độ ở khoảng 5,24 Mbps theo mô hình này. Để tận dụng đường truyền, cửa sổ cần đủ lớn so với BDP.

### Congestion control

TCP congestion control điều chỉnh lượng dữ liệu đang bay dựa trên tín hiệu từ mạng. Các thuật toán có thể dùng loss, RTT, ECN hoặc kết hợp các tín hiệu khác. Khi congestion được phát hiện, sender thường giảm tốc độ để tránh làm mạng quá tải.

Không nên tăng buffer hoặc tắt congestion control để “tăng tốc” một cách mù quáng. Điều đó có thể đẩy queueing delay và loss sang các luồng khác.

## 11. MTU, packet size và phân mảnh

MTU (Maximum Transmission Unit) là kích thước payload tối đa của một frame hoặc packet theo công nghệ và lớp mạng cụ thể. Ethernet thông thường có MTU IP 1500 byte, nhưng một số đường truyền hỗ trợ jumbo frame hoặc có MTU thấp hơn do encapsulation.

Nếu packet vượt MTU của một liên kết:

- IPv4 có thể phân mảnh nếu cho phép và các thiết bị xử lý phân mảnh.
- IPv6 router không phân mảnh packet; nguồn có thể cần Path MTU Discovery.
- Nếu ICMP cần thiết bị chặn, PMTUD có thể gặp black hole: kết nối bắt đầu được nhưng truyền dữ liệu lớn bị treo hoặc thất bại.

Packet quá nhỏ làm tăng tỷ lệ overhead header trên dữ liệu hữu ích. Packet quá lớn có thể làm tăng chi phí khi mất một packet, gặp giới hạn MTU hoặc phải phân mảnh. Kích thước phù hợp phụ thuộc giao thức, đường truyền và ứng dụng.

### Serialization và packet size

Với cùng bandwidth, packet lớn cần thời gian transmission delay dài hơn một packet nhỏ. Nhưng packet lớn có thể giảm overhead trên mỗi byte dữ liệu. Đây là một đánh đổi giữa hiệu quả truyền, latency và khả năng tương thích MTU.

## 12. Wi-Fi và môi trường truyền dẫn

Wi-Fi chia sẻ môi trường vô tuyến. Link rate mà thiết bị hiển thị không phải throughput ứng dụng chắc chắn đạt được.

Throughput Wi-Fi chịu ảnh hưởng bởi:

- Khoảng cách và suy hao tín hiệu.
- Nhiễu từ mạng khác hoặc thiết bị điện tử.
- Số client cùng tranh chấp airtime.
- Kênh, độ rộng kênh và băng tần.
- MIMO, modulation/coding rate và khả năng của client/AP.
- Retransmission ở lớp MAC.
- Roaming giữa các access point.

Một client có signal strength tốt vẫn có thể bị chậm nếu kênh đông. Trong Wi-Fi, airtime là tài nguyên chia sẻ quan trọng; một client ở link rate thấp có thể chiếm nhiều airtime hơn để truyền cùng lượng dữ liệu.

Khi điều tra Wi-Fi, cần đo cả signal quality, retry rate, channel utilization, link rate và application throughput. Chỉ nhìn số vạch sóng không đủ.

## 13. QoS và ưu tiên lưu lượng

Quality of Service (QoS) là tập cơ chế phân loại, đánh dấu, xếp hàng và điều tiết lưu lượng để đáp ứng mục tiêu khác nhau. Ví dụ, thoại thời gian thực thường nhạy với latency/jitter hơn tải tệp nền.

Một pipeline QoS khái quát:

1. Phân loại packet theo ứng dụng, cổng, địa chỉ hoặc policy.
2. Gắn nhãn như DSCP nếu được phép.
3. Đưa packet vào hàng đợi phù hợp.
4. Scheduler quyết định hàng đợi nào được phát trước hoặc nhận trọng số.
5. Shaping/policing giới hạn tốc độ theo chính sách.

QoS không tạo thêm bandwidth vật lý. Nó phân phối năng lực hiện có theo mục tiêu. Ưu tiên quá mức cho một lớp có thể làm lớp khác đói tài nguyên; chính sách cần có giới hạn và fairness.

DSCP marking chỉ có tác dụng end-to-end nếu các thiết bị trên đường đi giữ và thực thi chính sách tương ứng. Một số mạng có thể xóa hoặc ghi đè DSCP; không nên giả định đánh dấu ở client sẽ được ưu tiên trên Internet công cộng.

## 14. Đo lường bằng công cụ mạng

Không có một công cụ duy nhất đo đầy đủ bandwidth, throughput, latency, jitter và loss. Cần chọn công cụ theo câu hỏi.

### Ping

Ping gửi ICMP Echo Request và đo thời gian đến khi nhận Echo Reply. Nó hữu ích để:

- Kiểm tra khả năng liên lạc IP.
- Quan sát RTT theo thời gian.
- Nhận biết packet loss ở phép đo ICMP.

Ping không đo trực tiếp throughput ứng dụng. Một số thiết bị ưu tiên thấp hoặc chặn ICMP, nên mất phản hồi ping không nhất thiết chứng minh dịch vụ TCP/UDP không hoạt động.

Ví dụ trên Linux/macOS:

~~~bash
ping -c 20 example.com
~~~

Trên Windows:

~~~powershell
ping -n 20 example.com
~~~

### Traceroute / tracert

Traceroute quan sát các hop trên đường đi bằng cách tăng TTL hoặc Hop Limit. Nó có thể giúp tìm nơi latency tăng hoặc đường đi thay đổi.

Ví dụ:

~~~bash
traceroute example.com
~~~

Trên Windows:

~~~powershell
tracert example.com
~~~

Một hop không trả lời không nhất thiết là điểm mất gói cho traffic chuyển tiếp; router có thể giới hạn hoặc không trả lời probe ICMP. So sánh nhiều phép đo và kiểm tra hop tiếp theo trước khi kết luận.

### iperf3

iperf3 đo throughput giữa hai endpoint do người kiểm thử kiểm soát. Một máy chạy server:

~~~bash
iperf3 -s
~~~

Máy client đo TCP:

~~~bash
iperf3 -c 192.0.2.10 -t 30
~~~

Đo UDP với tốc độ gửi mục tiêu:

~~~bash
iperf3 -c 192.0.2.10 -u -b 50M -t 30
~~~

UDP test có thể báo throughput, jitter và loss theo cách công cụ triển khai. Tốc độ gửi quá cao có thể tự tạo congestion; bắt đầu với mức vừa phải và tăng dần. Cần đảm bảo hai endpoint không bị giới hạn bởi CPU, NIC hoặc firewall.

### Công cụ ở tầng ứng dụng

Đối với HTTP hoặc RPC, nên đo:

- DNS lookup time.
- TCP connect time.
- TLS handshake time.
- Time to first byte (TTFB).
- Thời gian nhận toàn bộ response.
- Kích thước payload và goodput.
- Số lần retry và lỗi timeout.

Distributed tracing giúp phân tách thời gian ở client, proxy, service và database. Nếu RTT thấp nhưng TTFB cao, nguyên nhân có thể nằm ở xử lý server hoặc dependency thay vì đường truyền.

### Packet capture

Wireshark hoặc tcpdump có thể giúp quan sát retransmission, duplicate ACK, out-of-order segment, handshake và thời gian giữa các packet. Packet capture cần được đặt đúng điểm và đồng bộ đồng hồ nếu so sánh hai đầu.

Không nên chia sẻ capture chứa payload hoặc thông tin nhạy cảm khi chưa lọc và kiểm soát quyền truy cập.

## 15. Ví dụ điều tra một kết nối chậm

Một người dùng báo tải tệp từ server mất lâu. Gói Internet ghi bandwidth 500 Mbps, nhưng trình duyệt chỉ tải khoảng 8 MB/s.

Quy trình điều tra:

1. Xác nhận đơn vị: 8 MB/s tương đương khoảng 64 Mbps, không phải 8 Mbps.
2. Đo throughput giữa client và server bằng iperf3 để tách giới hạn ứng dụng khỏi giới hạn đường truyền.
3. Đo RTT khi mạng rảnh và khi đang tải để phát hiện queueing delay/bufferbloat.
4. Kiểm tra retransmission và packet loss ở TCP.
5. Kiểm tra cửa sổ TCP, RTT và BDP để xem window có giới hạn throughput không.
6. Kiểm tra CPU, disk read và giới hạn tốc độ của server.
7. So sánh kết quả qua một đường mạng khác để xác định bottleneck thuộc LAN, ISP hay server.

Kết quả giả định:

| Phép đo | Kết quả |
|---|---:|
| Bandwidth gói truy cập | 500 Mbps |
| RTT khi rảnh | 18 ms |
| RTT khi tải | 220 ms |
| iperf3 TCP | 70 Mbps |
| Browser goodput | 64 Mbps |
| TCP retransmission | Tăng khi tải |

RTT tăng mạnh khi tải gợi ý queueing delay. Throughput iperf3 và goodput trình duyệt gần nhau nên server có thể không phải giới hạn chính. Cần kiểm tra router/buffer và loss trên đường đi. Đây mới là giả thuyết có bằng chứng, chưa phải kết luận cuối cùng.

## 16. Những hiểu lầm thường gặp

- **Bandwidth bằng throughput:** bandwidth là năng lực hoặc giới hạn của đường truyền; throughput là tốc độ đo được.
- **Throughput bằng goodput:** throughput có thể tính cả overhead và retransmission; goodput tập trung vào dữ liệu hữu ích của ứng dụng.
- **Mbps bằng MB/s:** byte có 8 bit; phải đổi đơn vị trước khi so sánh.
- **Bandwidth cao đồng nghĩa latency thấp:** bandwidth ảnh hưởng transmission delay và năng lực tải, còn propagation delay phụ thuộc khoảng cách và môi trường.
- **RTT bằng hai lần latency một chiều:** đường đi có thể bất đối xứng và server có thể xử lý trước khi trả lời.
- **Jitter là packet loss:** jitter là biến thiên thời gian; loss là gói không được nhận.
- **Ping đo tốc độ Internet:** ping chủ yếu đo RTT và loss của ICMP probe, không đo throughput ứng dụng.
- **Mất phản hồi traceroute chứng minh hop đó làm rơi traffic:** router có thể không trả lời probe nhưng vẫn chuyển tiếp packet.
- **TCP không mất gói vì có retransmission:** retransmission che giấu một phần loss nhưng làm tăng latency và giảm throughput.
- **Buffer càng lớn càng tốt:** buffer lớn có thể giữ gói quá lâu và tạo bufferbloat.
- **QoS tạo thêm bandwidth:** QoS ưu tiên và phân phối tài nguyên hiện có.
- **Wi-Fi link rate là tốc độ tải tệp:** throughput thực còn phụ thuộc airtime, contention, retry và overhead.
- **Một phép đo duy nhất đủ kết luận:** cần nhiều phép đo, nhiều thời điểm và điểm đo phù hợp.

## 17. Quy trình đánh giá chất lượng mạng

Khi đánh giá một kết nối hoặc ứng dụng, có thể làm theo trình tự:

1. **Xác định mục tiêu:** tải tệp, thoại/video, game, RPC hay đồng bộ dữ liệu?
2. **Xác định điểm đo:** client, gateway, server, NIC hay giữa hai service?
3. **Ghi rõ đơn vị:** bit/s hay byte/s; ms hay s; tỷ lệ phần trăm hay số gói.
4. **Đo baseline:** throughput, RTT, jitter và loss khi tải thấp.
5. **Đo khi có tải:** quan sát queueing delay, p95/p99, retransmission và throughput.
6. **Phân tách các tầng:** link, IP, TCP/UDP và ứng dụng.
7. **Tìm bottleneck:** liên kết yếu nhất, cửa sổ TCP, CPU, storage, queue hoặc Wi-Fi airtime.
8. **Thử một thay đổi có kiểm soát:** thay đổi một biến, đo lại cùng workload.
9. **Kiểm tra tác động phụ:** cải thiện throughput có làm latency/jitter tăng hoặc lớp lưu lượng khác bị đói không?
10. **Lưu kết quả:** thời điểm, topology, phiên bản, cấu hình, số luồng, kích thước payload và phương pháp đo.

### Chọn chỉ số theo loại ứng dụng

| Ứng dụng | Chỉ số thường quan trọng | Lý do |
|---|---|---|
| Tải tệp / backup | Goodput, throughput, loss, retransmission | Cần chuyển nhiều dữ liệu chính xác. |
| VoIP / video call | Latency, jitter, burst loss | Tương tác thời gian thực nhạy với gói đến muộn. |
| Online game | RTT, jitter, loss | Phản hồi nhanh và đều quan trọng hơn throughput rất lớn. |
| Video streaming | Throughput ổn định, loss, latency khởi phát | Cần đủ dữ liệu để duy trì buffer phát. |
| RPC giữa service | p95/p99 latency, loss, connection setup, timeout | Nhiều lời gọi nối tiếp có thể khuếch đại độ trễ. |
| Replication | Throughput, RTT, loss, backlog/lag | Cần truyền dữ liệu liên tục và bắt kịp nguồn. |

## 18. Tự kiểm tra mức độ hiểu

1. Bandwidth khác throughput và goodput như thế nào?
2. Vì sao đường truyền 100 Mbps không bảo đảm ứng dụng tải được 12,5 MB/s?
3. Một gói 1.500 byte được truyền trên liên kết 100 Mbps mất bao lâu để serialization?
4. Propagation delay phụ thuộc những yếu tố nào?
5. Phân biệt one-way latency với RTT.
6. Queueing delay tăng thế nào khi liên kết gần bão hòa?
7. BDP của kết nối 100 Mbps, RTT 40 ms là bao nhiêu bit và byte?
8. Vì sao cửa sổ TCP nhỏ có thể giới hạn throughput trên đường truyền tốc độ cao?
9. Jitter khác latency trung bình ở điểm nào?
10. Jitter buffer giảm tác động của jitter bằng cách nào và phải đánh đổi điều gì?
11. Packet loss có thể đến từ những tầng hoặc thiết bị nào?
12. TCP xử lý mất gói ra sao và vì sao retransmission vẫn ảnh hưởng ứng dụng?
13. Packet reordering khác packet loss như thế nào?
14. Bufferbloat tạo ra triệu chứng gì khi tải mạng tăng?
15. Shaping khác policing ở cách xử lý lưu lượng vượt ngưỡng ra sao?
16. Vì sao QoS không thể tạo thêm bandwidth vật lý?
17. Ping và iperf3 đo những khía cạnh khác nhau nào?
18. Khi RTT thấp nhưng TTFB cao, cần điều tra những thành phần nào?

Nếu có thể phân biệt năm chỉ số, tính được transmission delay và BDP, giải thích TCP phản ứng với loss, và chọn công cụ đo theo triệu chứng, bạn đã có nền tảng để đánh giá hiệu năng mạng thay vì chỉ dựa vào một con số tốc độ.

## Kết luận

Băng thông mô tả năng lực truyền, throughput đo tốc độ dữ liệu thực tế đi qua điểm đo, còn goodput đo phần dữ liệu hữu ích ứng dụng nhận được. Latency phản ánh thời gian truyền và xử lý; jitter phản ánh mức biến thiên thời gian đến; packet loss phản ánh độ tin cậy của việc chuyển gói. Các chỉ số tương tác qua queueing, congestion control, retransmission, cửa sổ TCP và đặc tính của môi trường truyền dẫn.

Muốn chẩn đoán mạng cần xác định đúng điểm đo, đơn vị và loại traffic; đo cả khi rảnh lẫn khi tải; phân tách các tầng; và theo dõi phân vị đuôi thay vì chỉ nhìn trung bình. Ping, traceroute, iperf3, packet capture và tracing ứng dụng bổ sung cho nhau. Không có một phép đo riêng lẻ nào đủ để kết luận toàn bộ chất lượng mạng.
