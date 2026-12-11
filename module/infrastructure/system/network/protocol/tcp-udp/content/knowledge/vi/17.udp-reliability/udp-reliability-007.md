# Kiểm soát tốc độ gửi và phản ứng với tắc nghẽn

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao UDP không tự điều chỉnh tốc độ gửi khi mạng bị tắc nghẽn.
- Phân biệt congestion control với flow control và giới hạn xử lý của ứng dụng nhận.
- Ước lượng bitrate, packet rate và lượng dữ liệu cần truyền theo thời gian.
- Thiết kế vòng phản hồi ở tầng ứng dụng để giảm tốc khi phát hiện mất gói, độ trễ tăng hoặc ECN báo tắc nghẽn.
- Dùng pacing và rate limit để tránh burst quá lớn, đồng thời hiểu vì sao token bucket đơn thuần chưa phải congestion control thích ứng.
- Nhận biết thách thức khi điều tiết UDP unicast, multicast và lưu lượng thời gian thực.
- Đo và chẩn đoán hành vi gửi bằng packet capture, socket metrics và thống kê ứng dụng.

## 1. UDP không tự kiểm soát tắc nghẽn

UDP cung cấp dịch vụ datagram đơn giản. Nó không có congestion window, ACK tích lũy, retransmission hay thuật toán tự giảm tốc khi phát hiện mạng bị quá tải. Một ứng dụng có thể gửi datagram theo tốc độ mà nó tạo ra, miễn là hệ điều hành chấp nhận dữ liệu vào socket và các giới hạn cục bộ cho phép.

Điều đó không có nghĩa ứng dụng UDP được phép gửi không giới hạn. Khi nhiều luồng cùng đẩy dữ liệu nhanh hơn khả năng chuyển tiếp của router hoặc liên kết, hàng đợi mạng tăng, độ trễ tăng và packet bị loại bỏ. Nếu các sender tiếp tục phát ở tốc độ cũ, chúng có thể làm tình trạng tắc nghẽn nặng hơn, ảnh hưởng cả lưu lượng khác trên đường truyền.

Vì UDP không cung cấp congestion control ở tầng giao thức, ứng dụng dùng UDP trên mạng IP cần tự triển khai cơ chế điều tiết phù hợp hoặc dùng một transport/protocol phía trên đã có congestion control. Đây là yêu cầu quan trọng khi gửi qua Internet, kể cả khi ứng dụng chấp nhận mất datagram.

~~~mermaid
flowchart TD
    A[Ứng dụng tạo datagram] --> B[UDP gửi theo tốc độ ứng dụng yêu cầu]
    B --> C[Hàng đợi tại router / bottleneck]
    C --> D{Tốc độ đến có vượt khả năng phục vụ?}
    D -->|Không| E[Datagram được chuyển tiếp]
    D -->|Có| F[Queue tăng, RTT tăng hoặc packet bị drop]
    F --> G[Ứng dụng nhận feedback]
    G --> H[Giảm bitrate / packet rate và pace đều hơn]
    H --> B
~~~

Điều tiết ở tầng ứng dụng cần một vòng phản hồi. Chỉ đặt một giới hạn tốc độ cố định có thể giúp tránh gửi quá nhanh trong điều kiện bình thường, nhưng không tự thích nghi khi băng thông khả dụng thay đổi hoặc có lưu lượng cạnh tranh.

## 2. Phân biệt congestion control, flow control và rate limiting

Ba khái niệm này có liên quan nhưng giải quyết các giới hạn khác nhau:

| Cơ chế | Bảo vệ điều gì? | Tín hiệu hoặc giới hạn thường dùng |
|---|---|---|
| Congestion control | Mạng trên đường truyền, đặc biệt bottleneck và hàng đợi router | Packet loss, RTT/queueing delay, ECN, delivery rate hoặc feedback từ receiver |
| Flow control / receiver backpressure | Khả năng tiếp nhận và xử lý của ứng dụng nhận | Buffer còn trống, queue depth, tốc độ xử lý, thông điệp tạm dừng hoặc giới hạn từ receiver |
| Rate limiting | Giới hạn tốc độ phát theo một chính sách đã định | Số byte hoặc packet trong một khoảng thời gian, token bucket hoặc quota |

Với TCP, flow control được hỗ trợ bằng Receive Window và congestion control bằng congestion window. UDP không có hai cửa sổ này ở tầng UDP. Nếu ứng dụng UDP cần giới hạn receiver, nó phải thiết kế thông điệp phản hồi hoặc chính sách riêng. Nếu cần bảo vệ mạng, ứng dụng cần congestion control thích ứng với đường truyền.

Một receiver chậm không nhất thiết đồng nghĩa mạng đang tắc nghẽn. Ngược lại, packet loss trên đường đi không nhất thiết có nghĩa ứng dụng receiver đang quá tải. Khi chẩn đoán, cần thu thập cả số liệu ứng dụng và số liệu đường truyền.

## 3. Đo tốc độ: bitrate, packet rate và burst

Điều tiết UDP cần theo dõi ít nhất hai đại lượng:

- **Bitrate:** lượng dữ liệu truyền trong một giây, thường tính bằng bit/s hoặc byte/s.
- **Packet rate:** số datagram truyền trong một giây, thường tính bằng packet/s.

Hai luồng có cùng bitrate nhưng kích thước datagram khác nhau có thể tạo packet rate và overhead xử lý rất khác nhau. Ngoài payload, mỗi datagram còn có UDP header, IP header và overhead của tầng liên kết. Khi so sánh với giới hạn đường truyền, cần phân biệt bitrate payload với tốc độ trên dây (wire rate).

Ví dụ, ứng dụng gửi payload UDP 1.200 byte với tốc độ 20 Mbit/s:

`packet rate = 20.000.000 bit/s ÷ (1.200 byte × 8 bit/byte)`

`packet rate ≈ 2.083 datagram/s`

Khoảng cách trung bình giữa các datagram nếu phát đều là khoảng 0,48 ms. Wire rate sẽ cao hơn 20 Mbit/s vì còn header và overhead khác.

### Burst và pacing

Nếu ứng dụng gửi 100 datagram liên tiếp rồi chờ một khoảng dài, bitrate trung bình trong một giây có thể nằm trong giới hạn nhưng trong một khoảng rất ngắn nó tạo burst lớn. Burst có thể làm đầy hàng đợi router hoặc NIC và gây mất packet.

**Pacing** là phân bố datagram theo thời gian để tốc độ phát gần với bitrate mục tiêu. Với ví dụ 2.083 datagram/s, sender có thể lên lịch phát xấp xỉ một datagram mỗi 0,48 ms thay vì gửi hàng trăm datagram cùng lúc. Pacing không tự quyết định bitrate phù hợp; nó chỉ làm nhịp gửi đều hơn ở mức tốc độ đã chọn.

~~~mermaid
flowchart LR
    A[Rate mục tiêu] --> B[Pacer / bộ lập lịch]
    B --> C[Datagram 1]
    B --> D[Datagram 2]
    B --> E[Datagram 3]
    B --> F[Datagram tiếp theo]
    C --> G[Phát đều theo thời gian]
    D --> G
    E --> G
    F --> G
~~~

## 4. Token bucket: giới hạn tốc độ và burst

Token bucket là một thuật toán rate limiting thường dùng. Bucket tích lũy token theo tốc độ cấu hình đến một dung lượng tối đa. Muốn gửi một datagram, sender phải có đủ token tương ứng với số byte cần gửi. Nếu bucket không đủ token, ứng dụng chờ hoặc áp dụng chính sách bỏ dữ liệu.

Hai tham số chính:

- **Refill rate:** tốc độ thêm token, ví dụ 2 MB/s.
- **Bucket capacity:** số token tối đa có thể tích lũy, ví dụ 64 KB; nó quyết định burst lớn nhất có thể gửi sau thời gian chờ.

Token bucket kiểm soát tốc độ trung bình và giới hạn burst trong một khoảng thời gian. Nó không đo tình trạng mạng, không nhận biết loss/RTT và không tự giảm tốc khi bottleneck thay đổi. Vì vậy, token bucket là công cụ pacing/rate limiting, không phải một thuật toán congestion control hoàn chỉnh.

Ví dụ minh họa bằng Python cho bộ giới hạn token bucket theo byte:

~~~python
import asyncio
import time

class TokenBucket:
    def __init__(self, rate_bytes_per_sec, capacity_bytes):
        self.rate = float(rate_bytes_per_sec)
        self.capacity = float(capacity_bytes)
        self.tokens = self.capacity
        self.updated = time.monotonic()

    async def consume(self, amount):
        while True:
            now = time.monotonic()
            elapsed = now - self.updated
            self.updated = now
            self.tokens = min(
                self.capacity,
                self.tokens + elapsed * self.rate,
            )

            if self.tokens >= amount:
                self.tokens -= amount
                return

            wait_seconds = (amount - self.tokens) / self.rate
            await asyncio.sleep(wait_seconds)

async def send_datagram(sock, payload, destination, bucket):
    await bucket.consume(len(payload))
    sock.sendto(payload, destination)
~~~

Đây là ví dụ rate limiter tối giản, không phải sender production hoàn chỉnh. Cần kiểm tra `rate_bytes_per_sec` lớn hơn 0, giới hạn kích thước payload, xử lý lỗi socket, cancellation và đồng bộ nếu nhiều coroutine cùng dùng bucket. Nó tính token theo byte payload; nếu cần giới hạn wire rate, phải tính thêm overhead phù hợp. Để thích nghi với congestion, ứng dụng cần điều chỉnh refill rate theo feedback thay vì giữ nguyên một con số.

## 5. Vòng phản hồi congestion control ở tầng ứng dụng

Một thiết kế congestion control cho UDP thường có các thành phần:

1. **Sender:** gửi datagram với bitrate và packet rate hiện tại, có pacing.
2. **Receiver hoặc điểm đo:** ghi nhận sequence number, thời điểm nhận, packet loss, jitter, RTT nếu có thể đo và ECN nếu mạng hỗ trợ.
3. **Feedback:** gửi báo cáo định kỳ hoặc khi có thay đổi đáng kể về chất lượng đường truyền.
4. **Controller:** ước lượng tình trạng bottleneck và quyết định tăng, giữ hoặc giảm tốc độ.
5. **Pacer:** áp dụng tốc độ mới để phát datagram đều theo thời gian.

~~~mermaid
sequenceDiagram
    participant S as UDP sender
    participant N as IP network
    participant R as Receiver
    S->>N: Datagrams theo bitrate hiện tại
    N->>R: Datagrams đến (có thể mất / trễ)
    R-->>S: Feedback: loss, delay, ECN, receive rate
    Note over S: Cập nhật ước lượng congestion
    S->>S: Điều chỉnh bitrate và pacing
    S->>N: Datagrams theo tốc độ mới
~~~

Feedback không nhất thiết phải là ACK cho từng datagram. Báo cáo theo khoảng thời gian giúp giảm overhead và tránh tạo quá nhiều gói điều khiển. Nhưng khoảng báo cáo phải đủ nhanh để phản ứng với thay đổi, đồng thời tránh dao động do đo lường nhiễu.

### Những tín hiệu có thể dùng

- **Packet loss:** sender hoặc receiver phát hiện khoảng sequence number bị thiếu, hoặc receiver báo số datagram mất trong một cửa sổ đo.
- **RTT và queueing delay:** độ trễ tăng so với mức nền có thể cho thấy hàng đợi đang tích lũy.
- **Jitter:** biến động thời gian đến hữu ích với luồng media thời gian thực; jitter tăng có thể là dấu hiệu hàng đợi hoặc đường truyền thay đổi.
- **ECN:** nếu các thiết bị và endpoint hỗ trợ, mạng có thể đánh dấu packet thay vì loại bỏ; receiver có thể phản hồi dấu hiệu congestion.
- **Receiver capacity:** queue depth, buffer drop và tốc độ xử lý cho biết ứng dụng nhận có đang bị quá tải hay không.

Không một tín hiệu riêng lẻ nào đủ cho mọi mạng. Ví dụ, loss trên Wi-Fi có thể do lỗi vô tuyến, nhưng sender qua Internet thường nên phản ứng thận trọng với loss nếu không có cơ chế đáng tin cậy để xác định nguyên nhân khác.

## 6. Cách điều chỉnh tốc độ khi phát hiện tắc nghẽn

Một nguyên tắc phổ biến là **giảm nhanh khi có dấu hiệu tắc nghẽn và tăng từ từ khi đường truyền ổn định**. AIMD (Additive Increase, Multiplicative Decrease) là một mô hình cơ bản:

- Khi có tín hiệu congestion, giảm tốc độ theo một hệ số nhỏ hơn 1, ví dụ nhân bitrate hiện tại với 0,7.
- Khi không có congestion trong một khoảng quan sát đủ dài, tăng bitrate từng bước nhỏ.
- Giới hạn tốc độ tối thiểu và tối đa theo ứng dụng, đường truyền và chính sách vận hành.
- Dùng pacing để áp dụng tốc độ mới đều đặn.

Ví dụ minh họa, nếu sender đang ở 10 Mbit/s và phát hiện congestion, giảm còn 7 Mbit/s. Sau một giai đoạn ổn định, sender có thể tăng từng bước 0,2 Mbit/s cho đến khi có tín hiệu mới hoặc chạm giới hạn. Các con số này chỉ minh họa ý tưởng; không phải thông số khuyến nghị chung cho mọi ứng dụng.

Controller thực tế cần tính đến RTT, độ trễ feedback, mức độ tin cậy của phép đo và số luồng cạnh tranh. Nếu feedback đến trễ, sender có thể tiếp tục gửi quá nhanh trong lúc mạng đã tắc nghẽn. Nếu tăng quá mạnh, sender có thể lặp lại chu kỳ quá tải.

### Pseudocode cho vòng điều khiển

~~~text
initialize target_rate to a conservative value
initialize pacer with target_rate

periodically:
    feedback = collect_receiver_and_network_feedback()

    if feedback indicates congestion:
        target_rate = max(min_rate, target_rate * decrease_factor)
    else if path has been stable for the observation interval:
        target_rate = min(max_rate, target_rate + additive_step)

    update_pacer(target_rate)
~~~

Đoạn giả mã mô tả cấu trúc, chưa phải thuật toán chuẩn có thể triển khai trực tiếp. Một ứng dụng cần định nghĩa chính xác cách đo loss, delay, ECN, thời gian ổn định, xử lý feedback cũ và hành vi khi không nhận được feedback.

## 7. Feedback và phát hiện mất datagram

UDP không có sequence number trong header. Nếu ứng dụng cần phát hiện mất, trùng hoặc sai thứ tự, nó có thể thêm sequence number và timestamp vào payload của giao thức ứng dụng.

Ví dụ, mỗi bản tin có:

| Trường ứng dụng | Mục đích |
|---|---|
| Stream ID | Phân biệt luồng hoặc phiên gửi. |
| Sequence Number | Phát hiện khoảng số bị thiếu, trùng hoặc đến sai thứ tự. |
| Send Timestamp | Hỗ trợ ước lượng độ trễ và jitter khi đồng hồ được đồng bộ/diễn giải phù hợp. |
| Payload Length / Type | Giúp receiver phân tích định dạng và loại bản tin. |

Nếu receiver thấy sequence number 100, 101, 103, nó có thể ghi nhận bản tin 102 chưa đến tại thời điểm đó. Nhưng không nên lập tức kết luận 102 bị mất vĩnh viễn: packet có thể đến trễ hoặc bị reorder. Giao thức cần một khoảng chờ hoặc quy tắc xác định khi nào báo loss.

Feedback có thể chứa thống kê theo khoảng:

- Số datagram nhận được và số sequence number bị thiếu.
- Tỷ lệ mất trong cửa sổ gần nhất.
- Jitter hoặc độ trễ đến.
- ECN marks nếu được quan sát.
- Queue overflow hoặc số datagram bị drop ở receiver.

Với ứng dụng thời gian thực, không phải lúc nào retransmission cũng hữu ích. Một frame video đã quá hạn hoặc một cập nhật trạng thái cũ có thể bị bỏ qua; ứng dụng có thể giảm bitrate, dùng FEC hoặc yêu cầu keyframe mới tùy giao thức.

## 8. Unicast và multicast có thách thức feedback khác nhau

### UDP unicast

Với unicast, sender thường có thể nhận feedback trực tiếp từ receiver. Điều này giúp ước lượng chất lượng đường đi của một luồng. Tuy nhiên, một receiver không nhất thiết phản ánh tình trạng của các luồng khác cùng chia sẻ bottleneck.

Nếu một sender phát đến nhiều receiver bằng nhiều luồng unicast riêng, mỗi luồng có thể cần điều tiết theo feedback của chính nó. Không nên giả định một tốc độ cố định phù hợp với mọi đường đi.

### UDP multicast và broadcast

Với multicast, một sender có thể phục vụ nhiều receiver có đường đi và năng lực khác nhau. Nếu tất cả receiver gửi ACK hoặc feedback cùng lúc, sender có thể bị **feedback implosion**: lượng phản hồi lớn làm chính kênh điều khiển quá tải.

Các thiết kế thường dùng một số kỹ thuật:

- Receiver gửi báo cáo theo thời điểm ngẫu nhiên để giảm khả năng nhiều phản hồi trùng lúc.
- Receiver có thể bỏ qua feedback nếu đã nghe thấy báo cáo tương đương từ receiver khác trong cùng phạm vi.
- Dùng thống kê tổng hợp thay vì ACK từng datagram.
- Phân nhóm receiver theo chất lượng đường đi hoặc dùng nhiều lớp bitrate để receiver chọn mức phù hợp.
- Với dữ liệu cần phục hồi, dùng NACK có suppression hoặc kênh unicast riêng thay vì mọi receiver yêu cầu lại cùng lúc.

Một sender multicast thường cần chính sách rate phù hợp với receiver yếu hoặc thiết kế nhiều lớp để tránh một receiver có đường truyền chậm làm giảm trải nghiệm của tất cả. Việc chọn chính sách phụ thuộc ứng dụng, chẳng hạn live media, telemetry hay discovery.

## 9. Giao thức UDP-based đã có congestion control

Không phải ứng dụng nào dùng UDP cũng phải tự viết toàn bộ transport từ đầu. Một số giao thức xây dựng cơ chế điều khiển ở tầng trên:

- **QUIC:** chạy trên UDP nhưng cung cấp congestion control, pacing, flow control và độ tin cậy cho các stream. QUIC DATAGRAM extension cung cấp dữ liệu không tin cậy ở mức ứng dụng nhưng vẫn chia sẻ cơ chế congestion control của kết nối QUIC.
- **RTP/RTCP:** RTP mang media thời gian thực; RTCP cung cấp báo cáo về chất lượng nhận và thông tin điều khiển. Bản thân RTP không tự cung cấp một thuật toán congestion control chung cho mọi ứng dụng; hệ thống cần cơ chế thích ứng phù hợp.
- **WebRTC:** dùng các cơ chế phản hồi và thuật toán điều chỉnh bitrate cho media thời gian thực; chi tiết phụ thuộc profile, trình duyệt và triển khai.

Nếu ứng dụng cần luồng byte tin cậy, có thứ tự và congestion control, QUIC stream hoặc TCP có thể phù hợp hơn raw UDP. Nếu cần datagram có độ trễ thấp, có thể dùng UDP nhưng phải có chính sách congestion control ở tầng ứng dụng hoặc chọn một transport phù hợp đã cung cấp cơ chế đó.

## 10. Ví dụ thiết kế sender UDP thích ứng

Giả sử một ứng dụng gửi telemetry đến một collector qua UDP. Một thiết kế đơn giản có thể:

1. Gửi datagram chứa sequence number và timestamp.
2. Receiver thống kê số datagram nhận, khoảng sequence number bị thiếu và queue overflow.
3. Cứ sau một khoảng báo cáo, receiver gửi feedback unicast về sender.
4. Sender tính tỷ lệ loss trong cửa sổ đo và theo dõi RTT/jitter.
5. Nếu loss hoặc delay tăng vượt ngưỡng đã hiệu chỉnh, sender giảm bitrate theo hệ số multiplicative decrease.
6. Nếu đường truyền ổn định qua nhiều chu kỳ, sender tăng bitrate từng bước nhỏ.
7. Pacer dàn đều datagram theo bitrate mới; sender giữ giới hạn burst để không tạo hàng đợi đột ngột.
8. Nếu không nhận feedback trong thời gian quy định, sender giảm tốc hoặc chuyển sang chế độ an toàn thay vì tiếp tục tăng tốc.

~~~mermaid
flowchart TD
    A[Sender phát datagram có sequence number] --> B[Receiver thu thập loss, delay, jitter, queue drop]
    B --> C[Receiver gửi feedback định kỳ]
    C --> D[Sender cập nhật congestion estimate]
    D --> E{Có tín hiệu congestion?}
    E -->|Có| F[Giảm target bitrate]
    E -->|Không, ổn định| G[Tăng target bitrate từ từ]
    F --> H[Cập nhật pacer]
    G --> H
    H --> A
~~~

Đây là kiến trúc minh họa, không phải thuật toán hoàn chỉnh hoặc một chuẩn giao thức. Khi triển khai thật, cần đặc tả cách tính loss, cửa sổ thời gian, feedback timeout, xác thực feedback, chống giả mạo, giới hạn tốc độ, fairness và cách khôi phục khi đường truyền thay đổi.

## 11. Chẩn đoán tốc độ gửi và tắc nghẽn

Khi ứng dụng UDP làm tăng packet loss hoặc độ trễ cho các dịch vụ khác, hãy đo đồng thời phía gửi, phía nhận và mạng.

### Chỉ số phía sender

- Bitrate payload và ước lượng wire rate.
- Packet rate và kích thước datagram.
- Burst size, pacing interval và độ trễ của pacer.
- Số datagram gửi, số lỗi socket và thời điểm feedback đến.
- Target bitrate hiện tại và lịch sử thay đổi theo congestion signal.

### Chỉ số phía receiver

- Số datagram nhận và sequence number bị thiếu/trùng/sai thứ tự.
- Receive queue depth, socket drop và queue overflow.
- Inter-arrival time, jitter và RTT nếu giao thức có thể đo.
- Tỷ lệ xử lý thành công của ứng dụng.

### Quan sát packet và hệ điều hành

Trên Linux, có thể xem thống kê UDP và socket bằng:

~~~bash
ss -u -a -m
netstat -su
~~~

Đầu ra tùy kernel và phiên bản công cụ; tìm các bộ đếm receive errors, buffer errors, packet receive errors hoặc socket memory. Bộ đếm tăng có thể cho thấy host không xử lý kịp, nhưng cần đối chiếu với capture và metrics ứng dụng.

Trong Wireshark, các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `udp` | Hiển thị datagram UDP. |
| `udp.port == 5000` | Lọc lưu lượng có cổng UDP 5000. |
| `ip.flags.mf == 1 || ip.frag_offset > 0` | Tìm một số fragment IPv4. |
| `icmp.type == 3` | Tìm ICMPv4 Destination Unreachable, có thể gồm lỗi liên quan đến UDP. |
| `icmpv6.type == 1` | Tìm ICMPv6 Destination Unreachable. |

Wireshark không thể suy ra packet loss chỉ từ một capture ở một đầu. Muốn phát hiện loss, cần sequence number ở tầng ứng dụng hoặc đối chiếu capture tại sender/receiver. RTT và jitter cũng cần timestamp phù hợp; sai lệch đồng hồ giữa hai máy có thể làm phép đo one-way delay không chính xác.

Quy trình khoanh vùng:

1. Xác định sender đang phát bao nhiêu bit/s, packet/s và burst lớn nhất.
2. Kiểm tra receiver có drop do socket buffer hoặc worker quá tải không.
3. So sánh packet capture hai đầu hoặc dùng sequence number để ước lượng loss.
4. Đo RTT/jitter theo thời gian để phát hiện queueing delay.
5. Kiểm tra ECN nếu toàn bộ đường truyền hỗ trợ và ứng dụng có thể quan sát feedback.
6. Đối chiếu với lưu lượng cạnh tranh và tốc độ của các luồng TCP khác trên cùng bottleneck.
7. Kiểm tra sender có giảm tốc khi nhận feedback congestion hay không; nếu không, xem lại controller và pacer.

## 12. Những nhầm lẫn thường gặp

- **“UDP nhanh nên không cần congestion control.”** UDP có overhead giao thức thấp, nhưng tốc độ gửi quá cao vẫn làm đầy hàng đợi, mất packet và ảnh hưởng các luồng khác.
- **“Token bucket là congestion control.”** Token bucket giới hạn tốc độ/burst; nó không tự đo congestion hay thích nghi với thay đổi của mạng.
- **“Packet loss luôn do receiver yếu.”** Loss có thể xảy ra ở router, liên kết vô tuyến, NIC, socket buffer hoặc do capture bỏ lỡ packet; cần xác định điểm mất.
- **“Receiver gửi ACK cho mọi datagram là tốt nhất.”** Feedback quá dày có thể tạo overhead và feedback implosion, đặc biệt với multicast.
- **“Bitrate trung bình thấp bảo đảm không tạo burst.”** Sender có thể phát nhiều datagram cùng lúc rồi im lặng; cần đo packet timing và pacing.
- **“Nếu receiver không báo mất thì mạng không tắc nghẽn.”** Độ trễ và hàng đợi có thể tăng trước khi packet bị mất; cần theo dõi delay/ECN nếu có.
- **“QUIC chỉ là UDP.”** QUIC chạy trên UDP nhưng tự cung cấp cơ chế transport như congestion control và flow control; raw UDP không có các cơ chế đó.

## Ghi nhớ

UDP không tự điều chỉnh tốc độ khi mạng tắc nghẽn. Ứng dụng cần điều tiết bitrate và packet rate, dùng pacing để tránh burst, thu thập feedback về loss, delay, jitter, ECN và khả năng xử lý của receiver, rồi tăng/giảm tốc độ theo một thuật toán thích ứng. Token bucket giúp giới hạn tốc độ trung bình và burst nhưng không thay thế congestion control. Với multicast, cần hạn chế feedback implosion bằng báo cáo ngẫu nhiên, suppression hoặc thống kê tổng hợp. Khi triển khai qua Internet, hãy dùng một giao thức UDP-based đã có congestion control như QUIC hoặc thiết kế vòng điều khiển phù hợp; không gửi datagram ở tốc độ cố định bất kể tình trạng mạng.
