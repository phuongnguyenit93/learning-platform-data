# RTT mẫu, SRTT và độ biến thiên RTT

TCP cần ước lượng thời gian một segment đi đến đầu kia và ACK quay trở lại để đặt **Retransmission Timeout (RTO)** hợp lý. Nếu timeout quá ngắn, sender có thể truyền lại khi packet gốc chỉ đang bị trễ; nếu quá dài, phục hồi mất gói sẽ chậm. TCP vì vậy đo các mẫu **Round-Trip Time (RTT)**, làm mượt chúng thành **Smoothed RTT (SRTT)** và theo dõi độ biến thiên bằng **RTT Variation (RTTVAR)**.

RTT mẫu là một phép đo riêng lẻ; SRTT là ước lượng đã làm mượt từ nhiều mẫu; RTTVAR biểu thị mức dao động của các mẫu quanh ước lượng. Ba khái niệm này liên hệ với nhau nhưng không đồng nghĩa. Hiểu cách đo và cập nhật chúng giúp giải thích RTO, retransmission, độ trễ ACK và hành vi TCP khi mạng có jitter.

## 1. RTT là gì?

**Round-Trip Time (RTT)** là thời gian từ lúc một đầu gửi dữ liệu đến lúc nhận được phản hồi tương ứng từ đầu kia. Với TCP, một mẫu RTT thường được lấy bằng cách đo thời gian từ khi sender truyền một segment đến khi sender nhận ACK xác nhận dữ liệu trong segment đó.

```mermaid
sequenceDiagram
    participant S as TCP sender
    participant R as TCP receiver
    S->>R: Segment có sequence number X
    Note over S: Bắt đầu đo thời gian
    R-->>S: ACK xác nhận dữ liệu (ACK number = X + payload length)
    Note over S: Kết thúc đo; RTT sample = thời gian đã trôi qua
```

RTT bao gồm nhiều thành phần:

- Thời gian truyền và lan truyền trên đường đi từ sender đến receiver.
- Thời gian xử lý packet tại receiver và hệ điều hành.
- Thời gian chờ ACK, bao gồm delayed ACK nếu receiver trì hoãn ACK theo chính sách TCP.
- Thời gian truyền và lan truyền trên đường về của ACK.
- Ảnh hưởng của hàng đợi, scheduling, đường đi bất đối xứng và các thiết bị trung gian.

Vì vậy, RTT không chỉ là thời gian lan truyền vật lý của đường truyền. Nó cũng không bằng một chiều latency; trong mạng bất đối xứng, hai chiều có độ trễ khác nhau. TCP đo thời gian khứ hồi mà sender quan sát được.

## 2. RTT sample được lấy như thế nào?

Sender ghi nhận thời điểm gửi một segment và thời điểm nhận ACK xác nhận byte tương ứng. Hiệu hai thời điểm tạo thành một mẫu RTT `R`:

```text
R = thời điểm nhận ACK - thời điểm gửi segment
```

Ví dụ, sender gửi segment lúc 10:00:00.000 và nhận ACK xác nhận segment đó lúc 10:00:00.080. RTT sample là 80 ms.

Không phải mọi ACK đều tạo ra một mẫu RTT rõ ràng. TCP dùng cumulative ACK: một ACK có thể xác nhận nhiều segment cùng lúc. Nếu nhiều segment đang bay trên mạng, sender cần biết ACK đó gắn với lần gửi nào để đo chính xác. Delayed ACK, ACK gộp hoặc packet reordering cũng có thể khiến việc chọn mẫu cần thận trọng.

### Vì sao ACK có thể xác nhận nhiều segment?

TCP ACK number báo byte kế tiếp receiver đang chờ. Nếu receiver nhận liên tục nhiều segment trước khi gửi ACK, một ACK có thể xác nhận toàn bộ dải byte liên tục đó. Khi đó, chỉ nhìn ACK number chưa chắc xác định được chính xác segment nào đã tạo ra thời gian khứ hồi đang đo.

TCP Timestamp option có thể cung cấp thêm thông tin để đo RTT, nhưng nếu không có thông tin phân biệt lần gửi thì sender cần tránh lấy mẫu từ các segment đã retransmit.

## 3. SRTT: làm mượt các mẫu RTT

RTT thay đổi theo thời gian do hàng đợi mạng, tải hệ thống, định tuyến, scheduling và delayed ACK. Nếu RTO được đặt theo đúng một mẫu RTT gần nhất, một mẫu bất thường có thể khiến timeout thay đổi quá mạnh.

**Smoothed RTT (SRTT)** là ước lượng RTT được làm mượt theo thời gian. Thay vì thay thế hoàn toàn giá trị cũ bằng mẫu mới, thuật toán giữ phần lớn ước lượng trước và chỉ đưa một phần mẫu mới vào. Cách này làm SRTT ổn định hơn trước dao động ngắn.

Theo thuật toán RTT estimator trong RFC 6298, với mẫu RTT đầu tiên `R`:

```text
SRTT   = R
RTTVAR = R / 2
```

Với mỗi mẫu RTT tiếp theo, cập nhật SRTT bằng trung bình mũ có trọng số:

```text
SRTT = (1 - alpha) × SRTT_old + alpha × R
```

Trong đó `alpha = 1/8`. Nghĩa là SRTT giữ 7/8 giá trị cũ và nhận 1/8 mẫu mới. Đây là bộ lọc làm mượt; mẫu mới có ảnh hưởng nhưng không khiến ước lượng nhảy hoàn toàn theo một lần đo.

## 4. RTTVAR: theo dõi độ biến thiên RTT

SRTT cho biết RTT trung bình đã làm mượt, nhưng chỉ biết trung bình chưa đủ để đặt timeout. Hai đường truyền có cùng SRTT 100 ms có thể rất khác nhau: một đường ổn định quanh 100 ms, đường còn lại dao động mạnh giữa 40 ms và 180 ms.

**RTT Variation (RTTVAR)** theo dõi mức chênh lệch giữa các mẫu RTT và SRTT hiện tại. Trong RFC 6298, RTTVAR được cập nhật bằng trung bình mũ có trọng số của sai lệch tuyệt đối:

```text
RTTVAR = (1 - beta) × RTTVAR_old
         + beta × |SRTT_old - R|
```

Trong đó `beta = 1/4`. RTTVAR lớn cho biết mẫu RTT dao động mạnh hơn; RTTVAR nhỏ cho biết RTT tương đối ổn định. RTTVAR không phải độ lệch chuẩn thống kê và cũng không phải một phép đo jitter theo cách mà mọi công cụ giám sát định nghĩa; đây là biến trạng thái trong RTT estimator của TCP.

**Thứ tự cập nhật rất quan trọng:** tính RTTVAR bằng `SRTT_old` trước, sau đó mới cập nhật SRTT bằng mẫu mới. Nếu dùng SRTT vừa cập nhật để tính sai lệch, kết quả sẽ khác thuật toán RFC 6298.

## 5. Ví dụ tính SRTT và RTTVAR từng bước

Giả sử một kết nối nhận được ba mẫu RTT lần lượt là 100 ms, 120 ms và 90 ms. Dùng `alpha = 1/8`, `beta = 1/4`.

### Mẫu đầu tiên: R = 100 ms

```text
SRTT   = 100 ms
RTTVAR = 100 / 2 = 50 ms
```

Đây là cách khởi tạo estimator khi có mẫu đầu tiên.

### Mẫu thứ hai: R = 120 ms

Tính sai lệch với SRTT cũ là 100 ms:

```text
|SRTT_old - R| = |100 - 120| = 20 ms

RTTVAR = 3/4 × 50 + 1/4 × 20
       = 37.5 + 5
       = 42.5 ms

SRTT   = 7/8 × 100 + 1/8 × 120
       = 87.5 + 15
       = 102.5 ms
```

### Mẫu thứ ba: R = 90 ms

Lần này phải dùng SRTT cũ là 102.5 ms để cập nhật RTTVAR:

```text
|SRTT_old - R| = |102.5 - 90| = 12.5 ms

RTTVAR = 3/4 × 42.5 + 1/4 × 12.5
       = 31.875 + 3.125
       = 35 ms

SRTT   = 7/8 × 102.5 + 1/8 × 90
       = 89.6875 + 11.25
       = 100.9375 ms
```

| Mẫu | RTT sample | SRTT sau cập nhật | RTTVAR sau cập nhật |
|---|---:|---:|---:|
| Khởi tạo | 100 ms | 100 ms | 50 ms |
| Mẫu 2 | 120 ms | 102.5 ms | 42.5 ms |
| Mẫu 3 | 90 ms | 100.94 ms | 35 ms |

SRTT vẫn ở gần 100 ms dù mẫu thứ hai tăng lên 120 ms. RTTVAR giảm dần khi các mẫu mới gần với ước lượng hơn. Nếu các mẫu tiếp theo dao động mạnh, RTTVAR sẽ tăng và làm RTO thận trọng hơn.

## 6. Từ SRTT và RTTVAR đến RTO

SRTT và RTTVAR được dùng để tính **Retransmission Timeout (RTO)**. Công thức theo RFC 6298:

```text
RTO = SRTT + max(G, K × RTTVAR)
```

Trong đó:

- `G` là độ phân giải của đồng hồ timer.
- `K = 4` là hệ số nhân độ biến thiên RTT.
- `SRTT` là ước lượng RTT đã làm mượt.
- `RTTVAR` là ước lượng độ biến thiên RTT.

Với ví dụ trên, bỏ qua `G`:

```text
RTO_raw = 100.9375 + 4 × 35
        = 240.9375 ms
```

Đây là kết quả thô từ công thức. RFC 6298 quy định RTO tính được nhỏ hơn một giây nên được làm tròn lên một giây theo khuyến nghị chuẩn; implementation có thể áp dụng giới hạn hoặc chính sách cụ thể khác trong phạm vi tiêu chuẩn cho phép. Do đó, không nên lấy kết quả thô 241 ms làm timeout thực tế chắc chắn của mọi hệ điều hành.

RTTVAR giúp RTO có khoảng đệm phù hợp với dao động. Nếu RTT ổn định, RTTVAR nhỏ và RTO gần SRTT hơn. Nếu RTT biến động lớn, RTTVAR tăng và RTO được mở rộng để giảm retransmission giả do packet chỉ bị trễ.

## 7. Vì sao không lấy mẫu RTT từ segment đã retransmit?

Giả sử sender gửi một segment, không nhận ACK đúng hạn nên truyền lại segment đó. Sau đó sender nhận một ACK xác nhận dữ liệu. ACK này có thể được tạo ra bởi:

- Lần gửi đầu tiên đã đến receiver nhưng ACK bị trễ.
- Lần gửi đầu tiên bị mất, còn lần retransmission mới đến receiver.

Nếu sender không thể biết ACK xác nhận lần gửi nào, thời gian từ một trong hai lần gửi đến ACK không phải một RTT sample đáng tin cậy. Lấy mẫu sai có thể làm SRTT và RTTVAR bị lệch.

**Karn's Algorithm** giải quyết vấn đề này bằng cách không lấy RTT sample từ các segment đã retransmit khi không thể xác định ACK thuộc lần truyền nào. Sender tiếp tục dùng estimator trước đó và áp dụng exponential backoff cho RTO khi timeout lặp lại.

Ví dụ:

```text
t0: Gửi segment X lần đầu
t1: RTO hết hạn
t2: Retransmit segment X
t3: Nhận ACK xác nhận X

Không biết ACK được tạo bởi lần gửi ở t0 hay t2.
Không dùng (t3 - t0) hoặc (t3 - t2) làm RTT sample thông thường.
```

Karn's Algorithm tránh đưa một phép đo mơ hồ vào estimator. Đây là lý do retransmission cần được xem xét riêng khi phân tích RTT trong packet capture.

## 8. TCP Timestamp có thể hỗ trợ đo RTT

TCP Timestamp option gồm `TSval` do sender gửi và `TSecr` echo lại timestamp mà đầu kia đã nhận. Khi Timestamp được thương lượng trong handshake, các segment TCP sau đó thường mang timestamp option.

Timestamp có thể giúp sender liên hệ ACK với một lần truyền cụ thể hơn, giảm sự mơ hồ khi có retransmission. Tuy nhiên, `TSval` không phải giờ lịch hoặc thời gian UTC; nó là bộ đếm timestamp của TCP. Timestamp cũng không thay đổi nguyên tắc rằng RTT là thời gian khứ hồi quan sát được và cần được diễn giải theo ACK tương ứng.

Không phải mọi kết nối TCP đều bật Timestamp. Nếu không có timestamp hoặc cơ chế phân biệt tương đương, sender cần tuân theo Karn's Algorithm khi ACK sau retransmission mơ hồ.

## 9. Các yếu tố làm RTT sample thay đổi

RTT sample không phải hằng số. Những nguyên nhân thường gặp gồm:

- **Queueing delay:** router, switch, modem hoặc NIC có hàng đợi tăng khi lưu lượng lớn.
- **Đường đi thay đổi:** định tuyến hoặc load balancing có thể đưa packet qua tuyến có độ trễ khác.
- **Đường truyền bất đối xứng:** chiều đi và chiều về có độ trễ khác nhau.
- **Delayed ACK:** receiver chờ một khoảng ngắn hoặc chờ thêm dữ liệu trước khi ACK, làm mẫu RTT tăng.
- **ACK compression:** ACK có thể bị dồn lại khi đi qua hàng đợi hoặc thiết bị trung gian, khiến thời điểm ACK đến sender không phản ánh đều đặn thời điểm dữ liệu được nhận.
- **Scheduling và tải máy:** CPU bận, virtual machine scheduling hoặc ứng dụng xử lý chậm có thể ảnh hưởng thời điểm ACK được tạo hoặc gửi.
- **Packet loss và retransmission:** mất packet làm ACK chậm hoặc không đến; mẫu RTT có thể không hợp lệ nếu liên quan segment đã retransmit.

RTT tăng không nhất thiết chứng minh băng thông giảm. RTT phản ánh độ trễ khứ hồi; throughput còn phụ thuộc băng thông, cửa sổ TCP, mất gói, congestion control và khả năng xử lý của ứng dụng.

## 10. RTT, SRTT, RTTVAR và jitter khác nhau thế nào?

| Khái niệm | Ý nghĩa | Cách sử dụng |
|---|---|---|
| RTT sample | Một lần đo thời gian khứ hồi | Đầu vào cho estimator |
| SRTT | RTT đã làm mượt qua nhiều mẫu | Đại diện độ trễ khứ hồi ước lượng |
| RTTVAR | Mức biến thiên được làm mượt quanh SRTT | Tạo khoảng đệm khi tính RTO |
| RTO | Timeout chờ ACK trước khi retransmit | Bộ định thời phục hồi mất dữ liệu |
| Jitter | Khái niệm độ biến thiên độ trễ, cách tính tùy hệ thống/ứng dụng | Đánh giá độ ổn định thời gian đến của packet |

RTTVAR có liên hệ với jitter nhưng không nên gọi hai đại lượng là một. RTTVAR là biến cụ thể trong thuật toán TCP RTT estimator; công cụ đo VoIP, RTP hoặc giám sát mạng có thể định nghĩa jitter theo công thức và mẫu khác.

UDP thuần không có cơ chế ACK và RTT estimator chuẩn như TCP. Nếu ứng dụng chạy trên UDP cần biết RTT, nó phải tự đo bằng request/response hoặc dùng giao thức cấp cao có cơ chế riêng. Ví dụ, QUIC chạy trên UDP nhưng tự triển khai đo RTT và quản lý retransmission ở tầng giao thức của QUIC.

## 11. Quan sát RTT trong Wireshark và trên hệ điều hành

### Wireshark

Trong Wireshark, chọn một TCP stream và kiểm tra segment dữ liệu cùng ACK xác nhận byte tương ứng. Các display filter thường hữu ích:

| Display filter | Mục đích |
|---|---|
| `tcp.analysis.ack_rtt` | Tìm packet có giá trị RTT được Wireshark suy ra từ ACK |
| `tcp.options.timestamp.tsval` | Tìm segment có Timestamp Value |
| `tcp.analysis.retransmission` | Tìm segment được nhận diện là truyền lại |
| `tcp.stream eq 0` | Giới hạn vào một TCP stream cụ thể |

Trường `tcp.analysis.ack_rtt` là phép phân tích của Wireshark, không phải một trường truyền trên dây. Giá trị phụ thuộc packet capture có đủ packet và Wireshark có thể ghép đúng segment với ACK hay không. Capture chỉ ở một phía, mất packet trong lúc ghi hoặc offload có thể làm kết quả thiếu hay sai lệch.

### Linux

Trên Linux, `ss -ti` có thể hiển thị các thông tin TCP nội bộ như RTT, RTT variance, RTO, retransmission và congestion window tùy kernel:

```bash
ss -ti
```

Để lọc theo endpoint, có thể dùng tùy chọn lọc của `ss` phù hợp với phiên bản đang chạy. Cần lưu ý số liệu trong `ss` phản ánh trạng thái socket tại thời điểm đọc; nó có thể khác mẫu RTT suy ra từ một packet capture ngắn.

### Windows

Trên Windows, `Get-NetTCPConnection` cho biết endpoint và trạng thái kết nối, nhưng không cung cấp đầy đủ RTT estimator cho mọi phiên bản. Có thể dùng packet capture với Wireshark/Npcap hoặc công cụ giám sát TCP phù hợp để đo RTT theo từng stream. Các bộ đếm hệ thống giúp cung cấp bối cảnh nhưng không thay thế phân tích segment/ACK.

## 12. Quy trình chẩn đoán RTT bất thường

Khi ứng dụng phản hồi chậm hoặc retransmission xảy ra nhiều, hãy làm theo các bước:

1. **Chọn đúng TCP stream:** ghi địa chỉ IP, cổng nguồn/đích và chiều truyền đang được phân tích.
2. **Lấy RTT sample:** xác định thời điểm segment được gửi và ACK xác nhận byte tương ứng đến sender.
3. **Kiểm tra tính hợp lệ của mẫu:** nếu segment đã retransmit và không thể phân biệt ACK thuộc lần gửi nào, không dùng mẫu đó như RTT thông thường.
4. **So sánh nhiều mẫu:** xem SRTT và RTTVAR thay đổi theo thời gian; một mẫu đơn lẻ không đủ kết luận đường truyền bất ổn.
5. **Kiểm tra ACK behavior:** xem delayed ACK, ACK gộp, ACK compression hoặc reordering có ảnh hưởng thời điểm đo không.
6. **Đối chiếu RTO và retransmission:** nếu RTO thường xuyên hết hạn, kiểm tra SRTT/RTTVAR, loss, ACK path và timeout backoff.
7. **So sánh hai đầu:** nếu có thể, bắt gói ở sender và receiver để xác định độ trễ nằm ở chiều đi, chiều về hay xử lý tại endpoint.
8. **Đối chiếu ứng dụng và hệ thống:** xem CPU, scheduling, buffer, queueing, VPN/tunnel và tải mạng trong cùng khoảng thời gian.

Không nên kết luận rằng RTT cao chắc chắn do ISP hoặc router. ACK có thể bị trì hoãn tại receiver, đường về có thể khác đường đi, hoặc máy chủ có thể bị quá tải. Bắt gói tại hai đầu và so sánh timestamp giúp khoanh vùng tốt hơn.

## 13. Những hiểu lầm cần tránh

**“RTT sample là độ trễ một chiều.”** Không đúng. RTT đo từ lúc gửi đến khi ACK quay về sender; nó gồm cả hai chiều và thời gian xử lý.

**“SRTT bằng mẫu RTT gần nhất.”** Không đúng. SRTT là ước lượng làm mượt, giữ ảnh hưởng của các mẫu trước đó.

**“RTTVAR là jitter của mọi ứng dụng.”** Không đúng. RTTVAR là biến trong thuật toán TCP RTT estimator; các hệ thống khác có thể định nghĩa jitter khác.

**“RTT càng thấp thì throughput luôn càng cao.”** Không đúng. Throughput còn phụ thuộc băng thông, congestion window, receive window, mất gói và khả năng xử lý.

**“Có ACK nghĩa là luôn đo được RTT chính xác.”** Không đúng. ACK tích lũy có thể xác nhận nhiều segment; sau retransmission, ACK có thể mơ hồ về lần gửi được xác nhận.

**“TCP Timestamp là thời gian UTC.”** Không đúng. TSval là bộ đếm timestamp của TCP, không phải đồng hồ lịch.

## 14. Cách diễn giải khi vận hành

Khi đọc số liệu TCP, hãy tách biệt mẫu RTT đơn lẻ, SRTT, RTTVAR và RTO. RTT sample cho biết một lần trao đổi mất bao lâu; SRTT cho biết độ trễ khứ hồi ước lượng; RTTVAR cho biết độ dao động của các mẫu; RTO kết hợp SRTT và RTTVAR để quyết định khi nào cần retransmit.

Nếu SRTT tăng, hãy kiểm tra độ trễ khứ hồi thực tế và hàng đợi trên đường truyền. Nếu RTTVAR tăng mạnh, RTT đang biến động và RTO có thể mở rộng để tránh retransmission quá sớm. Nếu RTO hết hạn thường xuyên, kiểm tra mất gói, ACK path, packet reordering và cách estimator lấy mẫu. Với segment retransmit, tuân thủ Karn's Algorithm hoặc dùng timestamp khi có thể phân biệt lần truyền.

TCP không đặt timeout dựa trên một con số RTT cố định. Nó liên tục học từ các mẫu RTT hợp lệ, làm mượt độ trễ và độ biến thiên, rồi dùng ước lượng đó để điều chỉnh RTO. Nắm rõ mối quan hệ giữa RTT sample, SRTT và RTTVAR là nền tảng để hiểu retransmission và chẩn đoán độ trễ trong kết nối TCP.
