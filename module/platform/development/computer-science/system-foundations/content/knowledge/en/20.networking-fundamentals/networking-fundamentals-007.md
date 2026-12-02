# Độ trễ truyền, lan truyền, xử lý và xếp hàng

Khi một gói tin đi từ máy khách đến máy chủ, nó không xuất hiện ở đích ngay sau khi ứng dụng gọi hàm gửi dữ liệu. Gói phải được xử lý tại máy gửi, chờ tài nguyên truyền, được đưa lên liên kết vật lý, lan truyền qua môi trường và tiếp tục đi qua các thiết bị trung gian. Ở mỗi router hoặc switch, gói có thể phải chờ trong hàng đợi trước khi được chuyển tiếp.

Để phân tích thời gian đó, mạng máy tính thường chia độ trễ thành bốn thành phần:

- **Transmission delay (độ trễ truyền/serialization):** thời gian cần để đưa tất cả bit của gói lên liên kết.
- **Propagation delay (độ trễ lan truyền):** thời gian tín hiệu đi qua khoảng cách vật lý từ đầu này đến đầu kia của liên kết.
- **Processing delay (độ trễ xử lý):** thời gian thiết bị kiểm tra và quyết định cách xử lý gói.
- **Queueing delay (độ trễ xếp hàng):** thời gian gói chờ trước khi được phục vụ trên tài nguyên mạng.

Bốn thành phần có nguyên nhân và cách giảm khác nhau. Tăng bandwidth có thể giảm transmission delay nhưng không làm tín hiệu lan truyền nhanh hơn trong cáp quang. Thay router nhanh hơn có thể giảm processing delay nhưng không giải quyết hàng đợi bị quá tải. Muốn chẩn đoán đúng, cần biết gói đang tiêu tốn thời gian ở đâu.

## 1. Mô hình thời gian của một gói tin

Xét một gói có kích thước \(L\) bit đi qua một liên kết từ thiết bị A đến thiết bị B. Trong mô hình cơ bản, độ trễ một chiều của gói trên liên kết gồm:

\[
d_{link}=d_{queue}+d_{trans}+d_{prop}+d_{proc}
\]

Trong đó:

- \(d_{queue}\): thời gian chờ trong hàng đợi trước khi được truyền.
- \(d_{trans}\): thời gian serialization để đưa toàn bộ bit lên liên kết.
- \(d_{prop}\): thời gian tín hiệu lan truyền qua liên kết.
- \(d_{proc}\): thời gian thiết bị xử lý gói tại điểm đang xét.

Thứ tự thực tế có thể khác nhau tùy thiết kế thiết bị. Ví dụ, router có thể xử lý header trước khi xếp gói vào output queue; một số thiết bị có nhiều hàng đợi và pipeline phần cứng. Công thức là cách phân rã thời gian để phân tích, không khẳng định mọi thiết bị thực hiện bốn bước theo đúng một chuỗi đơn giản.

~~~mermaid
flowchart LR
    A["Gói đến thiết bị"] --> B["Processing"]
    B --> C["Queueing"]
    C --> D["Transmission"]
    D --> E["Propagation"]
    E --> F["Gói đến hop kế tiếp"]
~~~

Một đường đi qua nhiều hop lặp lại các hoạt động xử lý, chờ, truyền và lan truyền. Vì vậy, độ trễ end-to-end thường là tổng độ trễ trên các hop, cộng thêm thời gian ở host, proxy hoặc ứng dụng nếu phạm vi đo bao gồm chúng.

## 2. Transmission delay – thời gian đưa bit lên đường truyền

Transmission delay, còn gọi là serialization delay, là thời gian cần để đẩy toàn bộ bit của một gói lên liên kết.

\[
d_{trans}=\frac{L}{R}
\]

Trong đó:

- \(L\) là số bit thực sự được truyền trên liên kết.
- \(R\) là tốc độ liên kết tính bằng bit/giây.
- \(d_{trans}\) có đơn vị giây.

Ví dụ, một gói có kích thước 1.500 byte được đưa lên liên kết 100 Mbps. Giả sử 1.500 byte là toàn bộ số byte dùng trong phép tính:

\[
L=1500\times 8=12000\text{ bit}
\]

\[
d_{trans}=\frac{12000}{100\times 10^6}
=0,00012\text{ s}=0,12\text{ ms}
\]

Nếu cùng gói đó đi trên liên kết 10 Mbps:

\[
d_{trans}=\frac{12000}{10\times 10^6}
=0,0012\text{ s}=1,2\text{ ms}
\]

Giảm tốc độ liên kết 10 lần làm transmission delay tăng 10 lần, khi kích thước gói không đổi.

### Những byte nào được tính?

Khi tính serialization delay, \(L\) phải đại diện cho số bit thật sự chiếm thời gian trên liên kết. Tùy điểm đo và công nghệ, kích thước có thể bao gồm:

- Payload của tầng trên.
- Header IP và TCP/UDP.
- Header và trailer của tầng liên kết.
- Các byte phụ trợ hoặc khoảng cách giữa frame theo quy ước của công nghệ truyền.

Nếu đề bài nói “gói IP 1.500 byte”, không tự động cộng Ethernet header. Nếu đo thời gian chiếm dụng Ethernet link, cần tính đúng frame và overhead liên quan theo quy ước đo.

### Transmission delay phụ thuộc những gì?

Với cùng kích thước gói, tốc độ liên kết càng cao thì thời gian serialization càng thấp. Với cùng tốc độ, gói càng lớn thì thời gian serialization càng cao.

| Thay đổi | Ảnh hưởng đến transmission delay |
|---|---|
| Tăng bandwidth \(R\) | Giảm \(L/R\). |
| Tăng kích thước gói \(L\) | Tăng \(L/R\). |
| Chia dữ liệu thành nhiều gói nhỏ | Tổng số bit và overhead có thể tăng; mỗi gói có thời gian serialization ngắn hơn. |
| Dùng nén dữ liệu | Có thể giảm số bit phải truyền, đổi lại cần thời gian CPU để nén/giải nén. |

Tăng bandwidth không nhất thiết làm toàn bộ request nhanh hơn nhiều. Nếu transmission delay chỉ chiếm 0,1 ms trong khi propagation delay là 40 ms, tăng bandwidth gấp đôi chỉ tiết kiệm khoảng 0,05 ms ở thành phần truyền.

## 3. Propagation delay – thời gian tín hiệu đi qua khoảng cách

Propagation delay là thời gian tín hiệu cần để lan truyền từ đầu liên kết đến đầu kia. Nó phụ thuộc khoảng cách và vận tốc lan truyền trong môi trường:

\[
d_{prop}=\frac{D}{V}
\]

Trong đó:

- \(D\) là khoảng cách vật lý.
- \(V\) là vận tốc lan truyền tín hiệu trong môi trường.
- \(d_{prop}\) có đơn vị giây.

Trong cáp quang, vận tốc lan truyền thường xấp xỉ \(2\times 10^8\) mét/giây, khoảng hai phần ba tốc độ ánh sáng trong chân không.

Ví dụ, hai điểm cách nhau 1.000 km qua tuyến cáp quang có chiều dài vật lý đúng 1.000 km:

\[
d_{prop}=\frac{1.000.000}{2\times 10^8}
=0,005\text{ s}=5\text{ ms}
\]

Đây là độ trễ lan truyền một chiều trên tuyến giả định. Tuyến cáp thực tế có thể dài hơn khoảng cách địa lý do phải đi theo hạ tầng và tuyến định tuyến.

### Propagation delay khác transmission delay

Hai khái niệm thường bị nhầm vì đều là thời gian gói đi trên một liên kết:

| Đặc điểm | Transmission delay | Propagation delay |
|---|---|---|
| Câu hỏi | Mất bao lâu để đưa hết bit lên liên kết? | Bit cần bao lâu để đi hết chiều dài liên kết? |
| Công thức | \(L/R\) | \(D/V\) |
| Phụ thuộc | Kích thước gói và bandwidth | Khoảng cách và môi trường |
| Tăng bandwidth | Giảm transmission delay | Không trực tiếp giảm propagation delay |
| Tăng khoảng cách | Không trực tiếp đổi thời gian serialization | Tăng propagation delay |

Hãy hình dung một đoàn xe đi qua trạm thu phí: transmission delay tương tự thời gian để toàn bộ đoàn xe đi qua cổng; propagation delay tương tự thời gian chiếc xe đầu tiên chạy từ cổng đến đích. Đường rộng hơn giúp đoàn xe qua cổng nhanh hơn, nhưng không làm chiều dài con đường ngắn lại.

### Vì sao cáp quang tốc độ cao vẫn có latency?

Cáp quang có bandwidth lớn nhưng tín hiệu vẫn lan truyền với vận tốc hữu hạn. Tuyến liên lục địa dài hàng nghìn kilomet có thể tạo propagation delay hàng chục mili giây cho RTT, ngay cả khi transmission delay của một gói nhỏ chỉ vài micro giây.

Vì vậy, tăng bandwidth phù hợp khi cần truyền nhiều dữ liệu; đặt compute hoặc cache gần người dùng phù hợp hơn khi cần giảm thời gian lan truyền.

## 4. Processing delay – thời gian thiết bị xử lý gói

Processing delay là thời gian thiết bị cần để tiếp nhận và xử lý gói trước khi quyết định chuyển tiếp, loại bỏ hoặc đưa gói vào hàng đợi phù hợp.

Ở router, công việc xử lý có thể gồm:

- Kiểm tra cấu trúc header và độ dài gói.
- Kiểm tra checksum hoặc thông tin xác thực theo công nghệ.
- Tra cứu bảng định tuyến hoặc forwarding table.
- Xác định output interface và next hop.
- Áp dụng ACL, firewall, NAT hoặc policy.
- Phân loại QoS và chọn queue.
- Xử lý encapsulation hoặc decapsulation.

Ở host, processing delay còn có thể xuất hiện khi kernel xử lý packet, copy dữ liệu giữa buffer, đánh thức thread hoặc chuyển dữ liệu lên socket. Nếu đo thời gian phản hồi ứng dụng, thời gian xử lý của server và dependency cũng có thể nằm trong số đo.

### Processing delay có cố định không?

Không. Nó thay đổi theo:

- Loại thiết bị và kiến trúc forwarding.
- Số lượng rule firewall, ACL hoặc NAT.
- Độ lớn bảng tra cứu và cache hit/miss.
- Tính năng mã hóa, giải mã hoặc inspection.
- Tải CPU và contention giữa các tác vụ.
- Kích thước gói và cách thiết bị xử lý theo packet hoặc byte.

Router phần cứng có thể chuyển tiếp gói trong thời gian rất ngắn khi bảng tra cứu nằm trong pipeline. Nếu gói phải đi qua slow path, CPU xử lý control-plane hoặc tính năng inspection phức tạp, processing delay có thể tăng đáng kể.

### Processing delay khác queueing delay

Processing delay là thời gian thiết bị thực hiện công việc trên gói. Queueing delay là thời gian gói chờ đến lượt được xử lý hoặc truyền trên tài nguyên đang bận.

Ví dụ, router cần 20 micro giây để tra cứu và phân loại một gói. Nếu output link đang bận với các gói trước, gói mới có thể chờ thêm 2 mili giây trong output queue. Khi đó:

- Processing delay: 0,02 ms.
- Queueing delay: 2 ms.

Tăng CPU router có thể giảm processing delay, nhưng không tự loại bỏ 2 ms chờ ở output queue nếu nguyên nhân là link đã bão hòa.

## 5. Queueing delay – thời gian chờ trong hàng đợi

Queueing delay là thời gian một gói phải đợi trước khi tài nguyên mạng có thể phục vụ nó. Hàng đợi có thể nằm ở:

- Output queue của switch hoặc router.
- Input queue khi nhiều luồng tranh chấp một cổng ra.
- NIC transmit queue hoặc receive queue.
- Access point Wi-Fi khi các thiết bị tranh chấp airtime.
- Hàng đợi trong kernel, proxy hoặc network appliance.

Nếu gói đến khi tài nguyên đang rảnh, queueing delay có thể gần bằng 0. Nếu nhiều gói cùng đến trong một burst hoặc tốc độ đến trung bình gần bằng tốc độ phục vụ, thời gian chờ có thể tăng mạnh.

### Ví dụ trực quan

Giả sử một output link phục vụ lần lượt các gói. Mỗi gói cần 0,1 ms để truyền. Khi có ba gói đứng trước gói mới (tính cả gói đang được truyền), gói mới có thể phải chờ khoảng 0,3 ms trước khi bắt đầu serialization, chưa tính propagation delay.

~~~mermaid
sequenceDiagram
    participant Q as Output queue
    participant L as Link
    Q->>L: Packet A (0.1 ms)
    Note over Q,L: Packet B và C đang chờ
    Q->>L: Packet B (0.1 ms)
    Q->>L: Packet C (0.1 ms)
    Q->>L: Packet D bắt đầu sau khoảng 0.3 ms chờ
~~~

Đây là ví dụ đơn giản với các gói cùng kích thước và không có thời gian xử lý khác. Trong thực tế, gói có kích thước khác nhau, scheduler có thể chia sẻ link giữa nhiều queue và thời gian phục vụ thay đổi.

### Tải và mức sử dụng tài nguyên

Gọi:

- \(\lambda\): tốc độ gói đến trung bình, đơn vị packet/s.
- \(\mu\): tốc độ phục vụ trung bình, đơn vị packet/s.
- \(\rho=\lambda/\mu\): mức sử dụng của tài nguyên trong mô hình một server.

Khi \(\rho\) thấp, tài nguyên có nhiều khoảng rảnh và hàng đợi thường ngắn. Khi \(\rho\) tiến gần 1, tài nguyên gần như luôn bận; một burst nhỏ cũng có thể tạo hàng đợi đáng kể. Nếu \(\lambda\geq\mu\) trong thời gian dài, hàng đợi lý tưởng không giới hạn sẽ tăng không ổn định.

Trong router thực tế, buffer hữu hạn. Khi đầy, thiết bị có thể drop packet, đánh dấu congestion hoặc áp dụng chính sách quản lý hàng đợi. Vì vậy, tải quá cao vừa làm tăng queueing delay vừa có thể tạo packet loss.

## 6. Mô hình hàng đợi M/M/1

M/M/1 là mô hình lý thuyết đơn giản để hiểu quan hệ giữa tốc độ đến, tốc độ phục vụ và thời gian chờ. Ký hiệu:

- M thứ nhất: thời gian giữa các gói đến được giả định phân bố mũ, tương ứng luồng đến Poisson.
- M thứ hai: thời gian phục vụ được giả định phân bố mũ.
- 1: có một server phục vụ một gói tại một thời điểm.

Mô hình giả định hàng đợi FIFO không giới hạn, tốc độ đến và phục vụ ổn định, và điều kiện hệ thống ổn định \(\lambda<\mu\). Đây là mô hình để suy luận, không phải mô tả chính xác mọi router hoặc Wi-Fi.

Mức sử dụng:

\[
\rho=\frac{\lambda}{\mu},\qquad 0\leq\rho<1
\]

Thời gian phục vụ trung bình:

\[
S=\frac{1}{\mu}
\]

Thời gian trung bình trong toàn hệ thống, gồm chờ và phục vụ:

\[
W=\frac{1}{\mu-\lambda}
\]

Thời gian chờ trung bình trong hàng đợi, chưa gồm thời gian phục vụ:

\[
W_q=\frac{\lambda}{\mu(\mu-\lambda)}
=\frac{\rho}{\mu-\lambda}
\]

### Ví dụ: tài nguyên phục vụ 1.000 packet mỗi giây

Giả sử:

- \(\mu=1000\) packet/s.
- Thời gian phục vụ trung bình \(S=1/1000=0,001\) s = 1 ms.

Khi tốc độ đến là 800 packet/s:

\[
\rho=\frac{800}{1000}=0,8
\]

\[
W=\frac{1}{1000-800}=0,005\text{ s}=5\text{ ms}
\]

\[
W_q=5-1=4\text{ ms}
\]

Khi tốc độ đến tăng lên 950 packet/s:

\[
\rho=\frac{950}{1000}=0,95
\]

\[
W=\frac{1}{1000-950}=0,02\text{ s}=20\text{ ms}
\]

\[
W_q=20-1=19\text{ ms}
\]

Tốc độ đến chỉ tăng từ 800 lên 950 packet/s, nhưng thời gian chờ trung bình trong mô hình tăng từ 4 ms lên 19 ms. Đây là lý do độ trễ có thể tăng rất nhanh khi một liên kết hoặc hàng đợi tiến sát mức bão hòa.

| Tốc độ đến \(\lambda\) | Mức sử dụng \(\rho\) | Thời gian phục vụ \(S\) | Chờ trung bình \(W_q\) | Thời gian trong hệ thống \(W\) |
|---:|---:|---:|---:|---:|
| 500 packet/s | 0,50 | 1 ms | 1 ms | 2 ms |
| 800 packet/s | 0,80 | 1 ms | 4 ms | 5 ms |
| 900 packet/s | 0,90 | 1 ms | 9 ms | 10 ms |
| 950 packet/s | 0,95 | 1 ms | 19 ms | 20 ms |

Các con số là giá trị kỳ vọng theo M/M/1. Hàng đợi mạng thực có buffer hữu hạn, burst, nhiều lớp ưu tiên và kích thước gói khác nhau; không dùng bảng này để dự báo chính xác latency của một router cụ thể.

## 7. Quan hệ giữa queueing delay và kích thước gói

Trong mạng packet-switched, một output link thường phục vụ gói theo thứ tự hoặc theo scheduler. Gói dài chiếm link lâu hơn gói ngắn vì transmission delay \(L/R\) lớn hơn.

Nếu cùng một link 100 Mbps:

| Kích thước gói | Số bit | Transmission delay |
|---:|---:|---:|
| 500 byte | 4.000 bit | 0,04 ms |
| 1.500 byte | 12.000 bit | 0,12 ms |
| 9.000 byte | 72.000 bit | 0,72 ms |

Gói lớn đứng trước có thể làm gói nhỏ phía sau phải chờ lâu hơn. Đây là một dạng head-of-line waiting trong queue FIFO. Scheduler có thể thay đổi thứ tự hoặc chia sẻ tài nguyên theo lớp, nhưng cũng có thể tạo trade-off về fairness và latency.

### FIFO, priority và weighted scheduling

- **FIFO:** phục vụ theo thứ tự đến. Dễ hiểu và công bằng theo thứ tự đến, nhưng gói nhỏ có thể chờ sau gói lớn.
- **Strict priority:** queue ưu tiên cao được phục vụ trước. Độ trễ của lớp ưu tiên có thể thấp, nhưng lớp thấp có nguy cơ starvation nếu tải ưu tiên cao liên tục.
- **Weighted fair queuing (WFQ) hoặc scheduler có trọng số:** chia sẻ năng lực theo trọng số, giúp kiểm soát fairness và giới hạn thời gian chờ giữa các lớp.

QoS không làm tăng bandwidth vật lý. Nó quyết định cách phân phối thời gian phục vụ giữa các luồng.

## 8. Độ trễ trên nhiều hop

Một gói đi qua nhiều router hoặc switch sẽ chịu các thành phần độ trễ ở từng chặng. Với mô hình store-and-forward và phạm vi tính từ khi gói bắt đầu được gửi đến khi bit cuối cùng đến đích:

\[
d_{end-to-end}
=\sum_{i=1}^{H}
(d_{proc,i}+d_{queue,i}+d_{trans,i}+d_{prop,i})
\]

Trong đó \(H\) là số liên kết/hop được mô hình hóa. Cần xác định ranh giới đo để không cộng trùng processing delay của cùng một thiết bị hoặc bỏ sót thời gian xử lý tại host.

### Ví dụ ba hop

Giả sử gói 1.500 byte đi qua ba liên kết 100 Mbps. Transmission delay trên mỗi liên kết là 0,12 ms. Các thành phần còn lại được cho trong bảng:

| Hop | Processing | Queueing | Transmission | Propagation | Tổng |
|---|---:|---:|---:|---:|---:|
| Access switch | 0,02 ms | 0,10 ms | 0,12 ms | 0,01 ms | 0,25 ms |
| Router biên | 0,05 ms | 1,50 ms | 0,12 ms | 0,50 ms | 2,17 ms |
| Router WAN | 0,05 ms | 0,20 ms | 0,12 ms | 4,00 ms | 4,37 ms |
| **Tổng** | **0,12 ms** | **1,80 ms** | **0,36 ms** | **4,51 ms** | **6,79 ms** |

Tổng độ trễ một chiều theo mô hình là:

\[
0,12+1,80+0,36+4,51=6,79\text{ ms}
\]

Trong ví dụ, propagation delay là thành phần lớn nhất, còn router biên tạo queueing delay lớn nhất. Nếu chỉ tăng bandwidth của các liên kết, phần propagation 4,51 ms gần như không đổi. Nếu giảm tải hoặc cải thiện queue management tại router biên, có thể giảm 1,5 ms queueing trong điều kiện tương ứng.

## 9. Store-and-forward và cut-through switching

Các switch có thể dùng cách khác nhau để quyết định thời điểm bắt đầu chuyển tiếp frame.

### Store-and-forward

Switch nhận toàn bộ frame vào buffer, sau đó mới kiểm tra và chuyển tiếp. Cách này cho phép kiểm tra frame đầy đủ, ví dụ kiểm tra FCS trước khi gửi ra cổng tiếp theo.

Đổi lại, switch phải đợi thời gian nhận toàn bộ frame trước khi bắt đầu transmission ở link tiếp theo. Với nhiều hop store-and-forward, serialization delay của một frame có thể được cộng ở từng link.

### Cut-through

Switch bắt đầu chuyển tiếp frame sau khi đã nhận đủ phần header cần thiết để xác định cổng ra. Nó không cần đợi toàn bộ frame đến trước khi bắt đầu truyền ở link tiếp theo.

Cut-through có thể giảm latency chuyển tiếp, đặc biệt với frame lớn và đường đi ngắn. Tuy nhiên:

- Switch có thể chuyển tiếp frame trước khi biết CRC/FCS cuối frame có hợp lệ hay không.
- Nếu cổng ra chậm hơn cổng vào, switch vẫn cần buffer và có thể phải chờ.
- Tính năng, điều kiện kích hoạt và mức giảm latency phụ thuộc thiết bị.

### So sánh

| Đặc điểm | Store-and-forward | Cut-through |
|---|---|---|
| Bắt đầu forward | Sau khi nhận toàn bộ frame | Sau khi nhận đủ header cần thiết |
| Kiểm tra FCS trước forward | Có thể kiểm tra frame đầy đủ | Không thể chờ FCS cuối frame trước khi bắt đầu |
| Latency cho frame lớn | Thường cao hơn | Có thể thấp hơn |
| Buffering | Cần lưu frame trước khi forward | Vẫn cần buffer trong các tình huống tốc độ/cổng không tương thích |
| Đánh đổi | Kiểm tra frame đầy đủ | Giảm thời gian chờ nhưng có thể forward frame lỗi trước khi phát hiện |

## 10. Pipelining: latency của một gói và throughput của nhiều gói

Một nhầm lẫn phổ biến là cho rằng nếu một gói mất 10 ms để đi hết đường, thì cứ 100 gói sẽ mất 1 giây. Điều đó chỉ đúng với mô hình truyền tuần tự không có pipeline và không có chồng lấp.

Trong mạng, các gói khác nhau có thể đồng thời nằm trên các liên kết khác nhau. Khi gói A đang lan truyền trên link 2, gói B có thể đã được truyền trên link 1. Đây là pipelining.

~~~mermaid
sequenceDiagram
    participant H as Host
    participant R as Router
    participant S as Server
    H->>R: Packet 1
    H->>R: Packet 2
    R->>S: Forward packet 1
    H->>R: Packet 3
    R->>S: Forward packet 2
    Note over H,S: Nhiều packet có thể cùng nằm trên các link khác nhau
    R->>S: Forward packet 3
~~~

Với một luồng dài, throughput sau khi pipeline được lấp đầy thường bị giới hạn bởi bottleneck link, congestion control, cửa sổ truyền và tốc độ xử lý. Latency của từng gói vẫn phụ thuộc thời gian đi qua toàn đường.

Do đó:

- **Latency** trả lời một gói hoặc một request cần bao lâu để hoàn tất.
- **Throughput** trả lời trong một đơn vị thời gian có bao nhiêu dữ liệu hoặc gói được chuyển thành công.

Một đường truyền có thể có latency cao nhưng throughput lớn nếu có đủ dữ liệu đang bay trên đường đi và không bị giới hạn bởi cửa sổ hoặc congestion.

## 11. Tính nhanh các thành phần độ trễ

Đoạn mã sau là công cụ tính gần đúng cho một liên kết. Nó tách thời gian serialization và propagation; processing và queueing được truyền vào từ kết quả đo hoặc giả định của bài toán.

~~~python
def link_delay_ms(
    packet_bytes: int,
    rate_mbps: float,
    distance_km: float,
    processing_ms: float = 0.0,
    queueing_ms: float = 0.0,
    propagation_speed_mps: float = 2e8,
) -> dict[str, float]:
    packet_bits = packet_bytes * 8
    rate_bps = rate_mbps * 1_000_000

    transmission_ms = packet_bits / rate_bps * 1000
    distance_m = distance_km * 1000
    propagation_ms = distance_m / propagation_speed_mps * 1000

    total_ms = (
        processing_ms
        + queueing_ms
        + transmission_ms
        + propagation_ms
    )

    return {
        "processing_ms": processing_ms,
        "queueing_ms": queueing_ms,
        "transmission_ms": transmission_ms,
        "propagation_ms": propagation_ms,
        "total_ms": total_ms,
    }


print(link_delay_ms(
    packet_bytes=1500,
    rate_mbps=100,
    distance_km=1000,
    processing_ms=0.05,
    queueing_ms=0.2,
))
~~~

Với tham số trên:

- Transmission delay = 0,12 ms.
- Propagation delay = 5 ms.
- Processing delay = 0,05 ms.
- Queueing delay = 0,2 ms.
- Tổng = 5,37 ms.

Đây là mô hình cho một liên kết giả định. Nếu áp dụng cho nhiều hop, tính riêng từng liên kết và từng thiết bị, rồi cộng theo đúng phạm vi đo. Không cộng một thành phần hai lần nếu điểm bắt đầu/kết thúc đo đã bao gồm nó.

## 12. Cách xác định thành phần đang chi phối

Không nên kết luận nguyên nhân chỉ từ một lần ping. Hãy quan sát hệ thống ở nhiều điều kiện và nhiều điểm đo.

### Dấu hiệu transmission delay đáng kể

- Gói lớn mất nhiều thời gian serialization hơn gói nhỏ trên cùng link.
- Tăng bandwidth làm giảm thời gian truyền của payload lớn.
- Link rate hoặc output capacity thấp hơn rõ rệt so với lượng dữ liệu cần gửi.

Phép đo phù hợp: kiểm tra link speed, kích thước frame, tốc độ output, thời gian chiếm dụng liên kết và throughput.

### Dấu hiệu propagation delay chi phối

- RTT ổn định tương đối dù tải thấp.
- Đường đi vật lý dài hoặc đi qua tuyến WAN/vệ tinh.
- Tăng bandwidth ít làm RTT thay đổi.

Phép đo phù hợp: xác định topology, vị trí endpoint, tuyến cáp và đo RTT ở nhiều thời điểm. Traceroute có thể gợi ý đường đi nhưng không cung cấp chính xác khoảng cách vật lý.

### Dấu hiệu processing delay tăng

- Một thiết bị cụ thể có thời gian xử lý cao.
- CPU, firewall inspection, NAT hoặc packet processing quá tải.
- Gói có thể bị chậm ngay cả khi output queue ngắn.

Phép đo phù hợp: telemetry của thiết bị, CPU utilization, packet processing counters, thời gian xử lý ở proxy/service và so sánh fast path với slow path.

### Dấu hiệu queueing delay tăng

- RTT tăng mạnh khi bắt đầu tải lớn.
- Độ trễ giảm khi ngừng tải.
- Output queue hoặc buffer occupancy tăng.
- Có drop, ECN marking hoặc retransmission cùng thời điểm.

Phép đo phù hợp: queue depth, queueing time, interface utilization, drop counters, ECN marks và latency khi idle so với latency khi tải.

### Bảng chọn hướng điều tra

| Dấu hiệu | Thành phần nghi ngờ | Hướng kiểm tra |
|---|---|---|
| Gói lớn chậm hơn trên link tốc độ thấp | Transmission | Kích thước gói, link rate, bottleneck bandwidth. |
| RTT cao ổn định theo khoảng cách | Propagation | Topology, vị trí, tuyến vật lý, RTT nền. |
| Một router hoặc firewall thêm thời gian | Processing | CPU, fast path, ACL/NAT/inspection. |
| RTT tăng mạnh khi tải tăng | Queueing | Queue depth, buffer, congestion, scheduler. |
| Throughput cao nhưng phản hồi vẫn chậm | Propagation/processing/queueing | Đo từng chặng và thời gian xử lý ứng dụng. |

## 13. Các biện pháp giảm độ trễ theo nguyên nhân

| Thành phần | Biện pháp có thể áp dụng | Giới hạn cần nhớ |
|---|---|---|
| Transmission | Tăng bandwidth, giảm payload, nén, tối ưu packetization | Nén tiêu tốn CPU; bandwidth không rút ngắn propagation. |
| Propagation | Đặt server/cache gần client, chọn tuyến ngắn hơn, edge computing | Bị giới hạn bởi khoảng cách và hạ tầng vật lý. |
| Processing | Tối ưu forwarding path, giảm rule dư thừa, tăng năng lực xử lý | Tăng CPU không giải quyết queue ở link khác. |
| Queueing | Giảm tải, shaping, AQM, QoS, scheduler phù hợp, thêm capacity | Ưu tiên một lớp có thể làm lớp khác chờ lâu hơn. |

### Giảm queueing không đồng nghĩa xóa mọi buffer

Buffer giúp hấp thụ burst ngắn và tránh drop ngay lập tức. Xóa buffer hoàn toàn có thể làm packet loss tăng khi nhiều gói đến đồng thời. Mục tiêu là quản lý hàng đợi ở mức phù hợp, tránh queue kéo dài và đảm bảo chính sách phục vụ hợp lý.

### Cân bằng latency và throughput

Một số kỹ thuật tối ưu throughput có thể làm latency tăng, ví dụ gom nhiều dữ liệu trước khi gửi hoặc giữ gói trong buffer lớn. Ngược lại, giảm batch size có thể cải thiện response time nhưng làm overhead trên mỗi byte tăng.

Hệ thống cần chọn mục tiêu theo loại ứng dụng: thoại/video và game nhạy với latency/jitter; backup và truyền tệp lớn thường ưu tiên throughput; RPC có thể cần cả p95/p99 latency lẫn throughput ổn định.

## 14. Những hiểu lầm thường gặp

- **Transmission và propagation là một:** transmission phụ thuộc số bit và tốc độ liên kết; propagation phụ thuộc khoảng cách và môi trường.
- **Tăng bandwidth làm tín hiệu đi nhanh hơn:** bandwidth giảm serialization time, không đổi vận tốc lan truyền trong cáp.
- **Router xử lý gói là toàn bộ processing delay:** còn có thể có thời gian ở host, NIC, firewall, proxy và ứng dụng tùy phạm vi đo.
- **Queueing delay là thời gian truyền gói:** queueing là thời gian chờ; transmission là thời gian chiếm liên kết để đưa bit lên đường.
- **Queueing luôn cố định:** nó thay đổi theo tải, burst, scheduler và kích thước gói.
- **Router có CPU nhanh thì không thể có queueing delay:** output link vẫn có thể bão hòa dù CPU xử lý rất nhanh.
- **Một gói đi qua nhiều hop thì mọi gói phải chờ hết gói trước:** pipeline cho phép nhiều gói cùng tồn tại trên các link khác nhau.
- **RTT bằng hai lần propagation delay:** RTT còn gồm transmission, queueing, processing và đường về có thể khác đường đi.
- **M/M/1 dự báo chính xác mọi router:** đây là mô hình lý thuyết với giả định cụ thể, hữu ích để hiểu xu hướng.
- **Buffer lớn luôn tốt:** buffer lớn có thể giữ gói quá lâu và làm latency tăng.
- **QoS làm tăng capacity:** QoS phân phối năng lực hiện có theo chính sách.

## 15. Bài tập vận dụng

### Bài 1 – Transmission delay

Một gói có kích thước 2.000 byte được truyền qua liên kết 20 Mbps. Tính transmission delay, bỏ qua overhead ngoài kích thước đã cho.

Gợi ý:

\[
L=2000\times 8=16000\text{ bit}
\]

\[
d_{trans}=\frac{16000}{20\times 10^6}
=0,8\text{ ms}
\]

### Bài 2 – Propagation delay

Hai router cách nhau 600 km theo tuyến cáp quang có vận tốc lan truyền \(2\times10^8\) m/s. Tính propagation delay một chiều:

\[
d_{prop}=\frac{600.000}{2\times10^8}
=0,003\text{ s}=3\text{ ms}
\]

### Bài 3 – Tổng độ trễ một hop

Một gói có:

- Processing delay: 0,04 ms.
- Queueing delay: 0,6 ms.
- Transmission delay: 0,2 ms.
- Propagation delay: 1,5 ms.

Tổng độ trễ:

\[
d=0,04+0,6+0,2+1,5=2,34\text{ ms}
\]

Queueing delay là thành phần lớn nhất trong ví dụ. Tối ưu CPU router chỉ tác động 0,04 ms; giảm hàng đợi có tiềm năng tác động lớn hơn.

### Bài 4 – Hàng đợi M/M/1

Một server phục vụ trung bình 2.000 packet/s. Tốc độ đến là 1.800 packet/s. Tính \(\rho\), \(W\) và \(W_q\):

\[
\rho=\frac{1800}{2000}=0,9
\]

\[
W=\frac{1}{2000-1800}=0,005\text{ s}=5\text{ ms}
\]

\[
W_q=\frac{1800}{2000(2000-1800)}
=0,0045\text{ s}=4,5\text{ ms}
\]

Thời gian phục vụ trung bình là 0,5 ms; thời gian còn lại trong \(W\) là thời gian chờ trung bình.

### Bài 5 – Đọc một đường đi nhiều hop

Một đường đi có ba hop. Processing delay lần lượt là 0,03; 0,04; 0,05 ms. Queueing delay lần lượt là 0,1; 1,2; 0,2 ms. Transmission delay mỗi hop là 0,1 ms. Propagation delay lần lượt là 0,2; 0,8; 2 ms.

Tính tổng theo từng thành phần:

- Processing: \(0,03+0,04+0,05=0,12\) ms.
- Queueing: \(0,1+1,2+0,2=1,5\) ms.
- Transmission: \(3\times0,1=0,3\) ms.
- Propagation: \(0,2+0,8+2=3\) ms.

Tổng:

\[
d_{end-to-end}=0,12+1,5+0,3+3=4,92\text{ ms}
\]

Hop thứ hai là nơi có queueing delay lớn nhất. Hop thứ ba đóng góp propagation delay lớn nhất.

## 16. Quy trình phân tích độ trễ

Khi điều tra một ứng dụng hoặc đường truyền chậm, có thể làm theo trình tự:

1. **Xác định phạm vi:** đo một liên kết, một hop, RTT hay toàn bộ thời gian request.
2. **Xác định đơn vị và kích thước:** bit/byte, packet/frame, ms/s; ghi rõ overhead có được tính hay không.
3. **Đo baseline khi tải thấp:** lấy RTT và thời gian xử lý nền để nhận diện thành phần gần như cố định.
4. **Đo khi có tải:** quan sát queue depth, latency, throughput, drop và ECN.
5. **Tách từng hop:** dùng telemetry hoặc phép đo ở các điểm phù hợp; tránh coi một hop không trả lời traceroute là điểm mất gói.
6. **Tính transmission:** dùng kích thước thực truyền và link rate.
7. **Ước lượng propagation:** dựa trên khoảng cách/tuyến và vận tốc môi trường; kiểm tra với RTT nền.
8. **Đo processing:** kiểm tra thời gian xử lý tại router, firewall, proxy và server.
9. **Tìm hàng đợi:** so sánh latency idle với latency under load và xem queue occupancy.
10. **Thử thay đổi có kiểm soát:** thay một biến, đo lại cùng workload và xác nhận không làm xấu lớp traffic khác.

## 17. Tự kiểm tra mức độ hiểu

1. Transmission delay được tính bằng công thức nào? Các đại lượng có đơn vị gì?
2. Vì sao propagation delay không giảm khi tăng bandwidth?
3. Một frame 1.500 byte đi trên link 100 Mbps cần bao nhiêu thời gian serialization?
4. Một tuyến cáp quang dài 2.000 km có propagation delay một chiều xấp xỉ bao nhiêu nếu tín hiệu lan truyền ở \(2\times10^8\) m/s?
5. Processing delay và queueing delay khác nhau thế nào?
6. Những hàng đợi nào có thể tồn tại từ host đến router?
7. Vì sao queueing delay tăng nhanh khi \(\rho\) tiến gần 1 trong mô hình M/M/1?
8. Điều kiện ổn định của M/M/1 là gì?
9. Vì sao M/M/1 chỉ là mô hình xấp xỉ cho mạng thực?
10. Store-and-forward khác cut-through ở thời điểm bắt đầu chuyển tiếp như thế nào?
11. Pipelining làm thay đổi throughput của nhiều gói ra sao mà không xóa latency của từng gói?
12. Nếu RTT tăng mạnh khi tải tăng, thành phần nào cần được kiểm tra đầu tiên?
13. Nếu RTT cao ổn định dù link bandwidth lớn, cần điều tra yếu tố nào?
14. Vì sao QoS có thể giảm latency cho một lớp nhưng làm lớp khác chờ lâu hơn?

Nếu có thể tính riêng \(L/R\) và \(D/V\), phân biệt thời gian xử lý với thời gian chờ, cộng độ trễ theo hop và giải thích tác động của mức sử dụng hàng đợi, bạn đã có nền tảng để phân tích latency của một đường truyền thực tế.

## Kết luận

Độ trễ của một gói tin hình thành từ nhiều nguồn. Transmission delay là thời gian đưa bit lên liên kết; propagation delay là thời gian tín hiệu đi qua khoảng cách; processing delay là thời gian thiết bị xử lý gói; queueing delay là thời gian chờ tài nguyên. Các thành phần này lặp lại qua nhiều hop và có thể chi phối khác nhau tùy kích thước gói, bandwidth, khoảng cách, năng lực thiết bị và tải mạng.

Muốn giảm latency cần xác định đúng thành phần chi phối. Tăng bandwidth chỉ trực tiếp giảm serialization; đặt dịch vụ gần người dùng giảm propagation; tối ưu forwarding giảm processing; kiểm soát congestion và hàng đợi giảm queueing. Mô hình M/M/1 giúp hiểu vì sao hàng đợi tăng nhanh gần bão hòa, còn store-and-forward, cut-through và pipelining giải thích cách thiết bị chuyển tiếp nhiều gói. Đo lường theo từng hop và trong cả trạng thái idle lẫn under load giúp biến một nhận xét chung như “mạng chậm” thành giả thuyết có thể kiểm chứng.
