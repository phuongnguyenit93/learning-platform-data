# Jitter Buffer, thời hạn phát và loại dữ liệu quá muộn

UDP gửi các datagram độc lập và không tự bảo đảm thứ tự đến. Trong ứng dụng thời gian thực như thoại, hội nghị video và trò chơi trực tuyến, packet có thể đến sớm, đến muộn, đến sai thứ tự hoặc bị mất. Nếu ứng dụng phát ngay khi nhận từng packet, âm thanh và hình ảnh có thể bị giật, khoảng lặng hoặc đảo thứ tự.

**Jitter buffer** là vùng đệm tạm thời dùng để hấp thụ biến động thời gian đến của packet. Ứng dụng giữ packet trong một khoảng thời gian ngắn, sắp xếp theo sequence number hoặc timestamp, rồi phát dữ liệu theo lịch. Tuy nhiên, buffer càng lớn thì độ trễ đầu-cuối càng tăng. Vì vậy, hệ thống cần chọn thời hạn phát (playout deadline) và loại bỏ dữ liệu đã quá muộn thay vì chờ vô hạn.

Trong module NETWORK_PROTOCOL_TCP_UDP, UDP phù hợp với dữ liệu có yêu cầu độ trễ thấp khi ứng dụng tự quyết định cách xử lý mất gói, đảo thứ tự và dữ liệu đến trễ. Bài học này giải thích jitter buffer, fixed/adaptive playout delay, deadline, packet discard, xử lý đồng hồ và các đánh đổi giữa độ mượt với độ trễ.

## 1. Jitter là gì?

**Jitter** là sự biến động về thời gian đến hoặc độ trễ của các packet liên tiếp. Hai packet được gửi cách nhau một khoảng đều đặn có thể đến receiver với khoảng cách khác nhau do hàng đợi, định tuyến, Wi-Fi retransmission, scheduling và tải hệ thống.

Ví dụ, ứng dụng gửi một packet thoại mỗi 20 ms. Nếu các packet đến cách nhau lần lượt 18 ms, 27 ms, 12 ms và 23 ms, receiver không thể giả định rằng nhịp đến luôn đều 20 ms. Một packet có thể đến sớm, packet kế tiếp bị trì hoãn, rồi nhiều packet đến sát nhau.

~~~text
Nhịp gửi:
P1 ------20ms------ P2 ------20ms------ P3 ------20ms------ P4

Nhịp đến:
P1 ---18ms--- P2 --------27ms-------- P3 --12ms-- P4
~~~

Jitter không đồng nghĩa với packet loss. Packet bị trì hoãn có thể vẫn đến, chỉ là đến sau thời điểm ứng dụng muốn phát. Ngược lại, packet bị mất hoàn toàn sẽ không đến dù receiver chờ bao lâu.

Các nguyên nhân phổ biến:

- Hàng đợi mạng tăng giảm theo tải.
- Các packet đi qua những đường khác nhau hoặc gặp thời gian xử lý khác nhau.
- Wi-Fi hoặc mạng di động truyền lại frame ở tầng liên kết.
- Router, firewall hoặc thiết bị tunnel xử lý packet theo lô.
- CPU bận, scheduler trì hoãn thread nhận hoặc thread phát.
- Packet batching, interrupt moderation hoặc cơ chế offload làm thời điểm giao packet lên ứng dụng không đều.

Khi đo jitter, cần xác định đang đo biến động độ trễ mạng, biến động thời gian đến tại socket hay biến động lịch phát của ứng dụng. Ba đại lượng có liên quan nhưng không hoàn toàn giống nhau.

## 2. Vì sao ứng dụng thời gian thực cần jitter buffer?

Ứng dụng thời gian thực thường có lịch phát đều. Chẳng hạn codec thoại tạo một frame âm thanh cho mỗi khoảng 20 ms. Receiver cần đưa các frame đó đến bộ giải mã theo thứ tự và đúng nhịp.

Nếu phát ngay khi packet đến:

- Packet đến sớm có thể được phát sớm hơn lịch.
- Packet đến muộn có thể làm gián đoạn âm thanh.
- Packet đến sai thứ tự có thể làm dữ liệu bị phát đảo thứ tự.
- Một packet đến sau khi frame tương ứng đã được phát thì không còn hữu ích cho thời điểm đó.

Jitter buffer tách nhịp đến của mạng khỏi nhịp tiêu thụ của ứng dụng:

1. Nhận packet và kiểm tra sequence number, timestamp.
2. Đặt packet vào buffer theo vị trí thời gian hoặc thứ tự.
3. Chọn thời điểm bắt đầu phát (playout time).
4. Đến từng mốc phát, lấy packet đúng thứ tự nếu có.
5. Nếu packet chưa đến khi hết deadline, áp dụng chính sách mất hoặc trễ: concealment, bỏ frame, nội suy hay dùng dữ liệu dự phòng.

~~~mermaid
flowchart LR
    A["UDP packets đến<br/>không đều, có thể đảo thứ tự"] --> B["Kiểm tra sequence/timestamp"]
    B --> C["Jitter buffer"]
    C --> D{"Đến playout deadline?"}
    D -->|Packet có sẵn| E["Sắp xếp và phát đúng nhịp"]
    D -->|Packet thiếu hoặc quá muộn| F["Conceal / bỏ frame / dùng FEC"]
    E --> G["Decoder / renderer"]
    F --> G
~~~

Jitter buffer không làm packet đến nhanh hơn và không khôi phục mọi packet đã mất. Nó tạo khoảng thời gian để packet đến muộn vừa phải vẫn có thể được dùng, đổi lại làm tăng độ trễ.

## 3. Arrival time, media timestamp và playout time

Khi thiết kế jitter buffer, cần phân biệt ba thời điểm:

- **Arrival time:** thời điểm packet đến receiver hoặc được ứng dụng nhận từ socket.
- **Media timestamp:** vị trí thời gian của mẫu âm thanh, frame video hoặc đơn vị dữ liệu trong đồng hồ media của nguồn gửi.
- **Playout time:** thời điểm receiver dự định phát dữ liệu cho loa, màn hình hoặc logic trò chơi.

Arrival time phản ánh mạng và scheduling. Media timestamp phản ánh nhịp tạo nội dung ở sender. Playout time là lịch tiêu thụ do receiver chọn.

Ví dụ, sender tạo frame âm thanh tại các timestamp 0, 20, 40, 60 ms. Packet chứa timestamp 40 ms có thể đến trước packet timestamp 20 ms. Receiver dùng timestamp để đặt chúng đúng vị trí trong buffer, rồi phát lần lượt theo timeline.

~~~text
Media timeline:
Timestamp:   0       20       40       60 ms
             |--------|--------|--------|

Arrival:
Packet 0     đến 35 ms
Packet 40    đến 55 ms
Packet 20    đến 62 ms  (đến sai thứ tự)
Packet 60    đến 78 ms

Playout:
Frame 0     phát 80 ms
Frame 20    phát 100 ms
Frame 40    phát 120 ms
Frame 60    phát 140 ms
~~~

Trong ví dụ, receiver có thể sắp xếp packet 20 đến muộn trước khi phát frame 20. Nếu packet 20 đến sau playout time 100 ms, nó đã quá muộn cho lịch phát hiện tại và thường bị loại bỏ.

## 4. Playout deadline là gì?

**Playout deadline** là thời điểm cuối cùng mà packet hoặc frame cần có mặt để được đưa vào lần phát tương ứng. Khi deadline đã qua, chờ packet thêm thường chỉ làm tăng độ trễ mà không còn cải thiện nội dung đang phát.

Giả sử một frame được lên lịch phát tại thời điểm 500 ms:

- Packet đến lúc 470 ms: có thể được giữ và phát đúng lịch.
- Packet đến lúc 495 ms: vẫn kịp nếu decoder và renderer có đủ thời gian xử lý.
- Packet đến lúc 507 ms: đã trễ so với deadline 500 ms; receiver thường bỏ frame đó hoặc dùng cơ chế concealment.

Deadline thực tế có thể sớm hơn thời điểm phát vật lý để dành thời gian cho giải mã, đồng bộ audio/video và đưa dữ liệu vào thiết bị đầu ra. Vì vậy, ứng dụng nên định nghĩa deadline ở một điểm rõ ràng trong pipeline.

Một packet trễ không phải lúc nào cũng vô ích. Nếu ứng dụng có thể phát lại, lưu trữ hoặc dùng packet cho phân tích sau phiên, dữ liệu đó vẫn có giá trị. Nhưng với media tương tác trực tiếp, giá trị của packet giảm nhanh sau thời điểm phát.

## 5. Fixed jitter buffer

**Fixed jitter buffer** dùng một khoảng đệm gần như cố định. Receiver chọn độ trễ mục tiêu, ví dụ 60 ms, rồi phát dữ liệu sau khoảng thời gian đó so với timeline media.

Ưu điểm:

- Hành vi dễ dự đoán.
- Dễ triển khai và kiểm thử.
- Độ trễ ít dao động khi điều kiện mạng ổn định.
- Phù hợp với môi trường có jitter tương đối ổn định và yêu cầu latency rõ ràng.

Nhược điểm:

- Buffer nhỏ có thể không hấp thụ được các đợt jitter lớn.
- Buffer lớn làm tăng độ trễ ngay cả khi mạng đang tốt.
- Điều kiện mạng thay đổi có thể khiến cấu hình ban đầu không còn phù hợp.
- Một giá trị cố định khó tối ưu đồng thời cho mọi người dùng và mọi tuyến mạng.

Fixed buffer phù hợp với thiết bị hoặc mạng được kiểm soát, nơi độ trễ và jitter có thể dự đoán. Trong mạng di động hoặc Wi-Fi biến động mạnh, adaptive jitter buffer thường linh hoạt hơn.

## 6. Adaptive jitter buffer

**Adaptive jitter buffer** thay đổi độ trễ đệm dựa trên quan sát thời gian đến của packet, mức jitter, packet trễ và tỷ lệ late loss. Khi mạng bất ổn, buffer có thể tăng để cho packet thêm thời gian đến. Khi mạng ổn định, buffer có thể giảm để hạ độ trễ.

Một thiết kế thường theo dõi:

- Thời gian đến của từng packet.
- Chênh lệch giữa khoảng cách timestamp và khoảng cách arrival.
- Phân vị độ trễ hoặc jitter trong một cửa sổ gần đây.
- Số packet đến sau deadline.
- Số packet bị mất thực sự.
- Mức trễ hiện tại của playout so với timeline media.

Adaptive buffer cần tránh phản ứng quá mạnh với một packet bất thường. Nếu tăng buffer ngay sau một outlier, độ trễ có thể tăng đáng kể và kéo dài. Nếu giảm quá nhanh sau vài packet tốt, packet tiếp theo đến muộn có thể lại bị loại.

### Tăng buffer khi nào?

- Nhiều packet liên tiếp đến sau lịch dự kiến.
- Late-loss rate tăng.
- RTT hoặc biến động đường truyền tăng kéo dài.
- Mạng chuyển sang Wi-Fi hoặc cellular có jitter cao hơn.

### Giảm buffer khi nào?

- Packet đến ổn định trong một khoảng đủ dài.
- Buffer thường xuyên có nhiều dữ liệu dư trước deadline.
- Ứng dụng cần giảm latency và có thể chấp nhận mức late loss tăng nhẹ.

Adaptive jitter buffer thường có giới hạn min/max. Nếu không giới hạn, buffer có thể tích lũy độ trễ quá lớn sau một đợt mạng xấu.

## 7. Ví dụ chọn độ trễ buffer

Giả sử ứng dụng thoại phát frame mỗi 20 ms. Đo tại receiver cho thấy độ trễ một chiều ước tính thường quanh 35 ms, nhưng đôi khi tăng thêm 25 ms do jitter. Receiver muốn cho phép packet có thể đến chậm hơn khoảng 20 ms so với mức thông thường.

Một mục tiêu playout delay có thể được đặt ở khoảng 55–60 ms tính từ thời điểm tạo frame tại sender, nếu pipeline xử lý và đồng hồ được đồng bộ đủ tốt. Mức này là ví dụ minh họa; ứng dụng cần đo phân bố thực tế, không thể suy ra một giá trị tối ưu chỉ từ một vài mẫu.

| Mục tiêu buffer | Khả năng chịu jitter | Tác động đến độ trễ |
|---:|---|---|
| 20 ms | Thấp | Độ trễ nhỏ, dễ late loss |
| 40 ms | Trung bình | Có thêm thời gian cho packet đến muộn |
| 60 ms | Cao hơn | Mượt hơn khi jitter vừa phải, latency tăng |
| 100 ms | Cao hơn nữa | Hấp thụ được nhiều biến động, nhưng hội thoại kém tự nhiên hơn |

Đối với cuộc gọi hai chiều, mỗi phía đều có buffer riêng. Độ trễ tương tác tổng thể còn gồm capture, encode, mạng đi, jitter buffer, decode, thiết bị phát và mạng về. Tăng buffer 40 ms ở mỗi phía có thể làm cuộc hội thoại cảm nhận chậm hơn đáng kể.

## 8. Phân biệt packet loss và late loss

Hai loại này có biểu hiện khác nhau:

- **Network loss:** packet không đến receiver.
- **Late loss:** packet có đến nhưng đến sau playout deadline nên ứng dụng không dùng được cho lần phát dự kiến.

Từ góc nhìn người nghe, cả hai đều có thể tạo ra frame thiếu. Nhưng cách chẩn đoán và tối ưu khác nhau.

| Dấu hiệu | Network loss | Late loss |
|---|---|---|
| Packet có xuất hiện ở receiver? | Không | Có, nhưng đến muộn |
| Tăng jitter buffer có thể giúp? | Không khôi phục packet đã mất | Có thể giúp nếu packet đến trong buffer mới |
| Nguyên nhân thường gặp | Drop, lỗi đường truyền, queue overflow | Jitter, retransmission tầng liên kết, scheduling |
| Chỉ số nên theo dõi | Sequence gap, packet loss rate | Late packet count, late-loss rate, arrival delay |
| Biện pháp | FEC, redundancy, network repair hoặc concealment | Adaptive buffer, deadline và scheduler |

Một packet có thể bị coi là mất theo deadline của ứng dụng dù vẫn xuất hiện trong packet capture sau đó. Vì vậy, báo cáo chất lượng media nên tách network loss khỏi late loss.

## 9. Xử lý packet đến sai thứ tự

UDP không tự sắp xếp lại datagram. Ứng dụng thường dùng sequence number ở tầng giao thức media để phát hiện thứ tự:

1. Nhận packet và đọc sequence number.
2. So sánh với packet tiếp theo đang chờ phát.
3. Nếu packet đến trước, lưu vào buffer.
4. Nếu packet đến sau, giữ lại và chờ khoảng trống nếu còn thời gian.
5. Nếu packet lấp khoảng trống trước deadline, tiếp tục phát theo thứ tự.
6. Nếu deadline qua mà khoảng trống vẫn còn, đánh dấu packet thiếu và tiến timeline theo chính sách.

Ví dụ packet sequence 101, 103, 102 đến theo thứ tự đó. Receiver giữ 103 trong buffer trong lúc chờ 102. Nếu 102 đến trước deadline, ứng dụng phát 101, 102, 103. Nếu 102 đến sau deadline, ứng dụng có thể bỏ 102 và phát 103 theo timeline hoặc áp dụng concealment.

Sequence number có thể quay vòng, nên phép so sánh phải tuân theo kích thước trường và cửa sổ hợp lệ. Không nên so sánh sequence number như số nguyên không giới hạn nếu giao thức dùng trường hữu hạn.

## 10. Loại dữ liệu quá muộn

Khi packet đến sau deadline, receiver cần quyết định có bỏ packet hay vẫn giữ để xử lý ngoài luồng phát. Đối với media tương tác, bỏ packet trễ thường tốt hơn tăng độ trễ vô hạn.

Các chính sách thường gặp:

- **Drop immediately:** loại packet ngay khi biết deadline đã qua.
- **Drop on playout:** giữ packet đến mốc phát, nếu chưa có thì đánh dấu mất; packet đến sau bị bỏ.
- **Late repair window:** giữ thêm một khoảng rất ngắn nếu ứng dụng có thể dùng packet cho sửa lỗi hoặc ghi log, nhưng không trì hoãn playout.
- **Decode with concealment:** bỏ packet trễ khỏi timeline và tạo dữ liệu thay thế từ frame trước/sau.
- **Skip to live edge:** nếu buffer tích lũy quá nhiều, bỏ một phần dữ liệu cũ để trở lại gần thời gian thực.

Không có chính sách nào phù hợp mọi loại dữ liệu. Frame âm thanh trễ có thể không còn hữu ích vì phát nó sẽ làm cuộc gọi chậm hơn. Một frame video keyframe có thể có giá trị cao hơn nhiều packet delta, nhưng nếu đến quá muộn so với timeline thì cũng có thể bị bỏ để tránh tăng latency.

## 11. Packet Loss Concealment (PLC)

**Packet Loss Concealment (PLC)** là cách receiver tạo đầu ra thay thế khi một frame media bị mất hoặc quá muộn. Với âm thanh, codec hoặc ứng dụng có thể:

- Lặp lại một phần waveform hoặc frame trước đó.
- Nội suy dựa trên tín hiệu lân cận.
- Tạo noise hoặc tín hiệu suy giảm có kiểm soát.
- Dùng mô hình codec để dự đoán nội dung bị thiếu.

PLC không phục hồi chính xác dữ liệu gốc. Nó chỉ làm giảm cảm nhận gián đoạn. Nếu mất nhiều frame liên tiếp, chất lượng concealment thường giảm.

Với video, ứng dụng có thể giữ frame trước, che vùng bị thiếu, dùng frame tiếp theo hoặc chờ keyframe mới. Với trò chơi, ứng dụng có thể nội suy vị trí trong thời gian ngắn, nhưng cần tránh dự đoán quá xa vì trạng thái mô phỏng có thể sai.

## 12. Forward Error Correction và retransmission có deadline

Một số ứng dụng thêm **Forward Error Correction (FEC)** hoặc redundancy để phục hồi khi mất packet:

- FEC gửi dữ liệu dư có thể tái tạo một số packet bị mất mà không cần chờ round trip.
- Redundancy lặp một phần thông tin quan trọng trong packet kế tiếp.
- NACK/RTX yêu cầu gửi lại packet thiếu, nếu còn đủ thời gian trước deadline.

Với media tương tác, retransmission chỉ hữu ích nếu packet gửi lại có thể đến trước playout deadline. Nếu RTT và thời gian xử lý dài hơn thời gian còn lại, retransmission làm tăng lưu lượng mà không cải thiện lần phát hiện tại.

| Cơ chế | Ưu điểm | Đánh đổi |
|---|---|---|
| PLC | Không cần chờ mạng | Chất lượng chỉ là ước lượng |
| FEC | Phục hồi nhanh mà không cần round trip | Tăng overhead và băng thông |
| Redundancy | Đơn giản, có thể phục hồi mất đơn lẻ | Gửi lặp dữ liệu |
| NACK + retransmission | Có thể lấy lại dữ liệu chính xác | Chỉ hiệu quả khi còn đủ thời gian; tăng RTT và tải |
| Tăng jitter buffer | Chờ được packet đến muộn | Tăng latency |

Một hệ thống có thể kết hợp các cơ chế: buffer hấp thụ jitter nhỏ, FEC xử lý một số mất gói, NACK chỉ dùng khi còn đủ deadline và PLC xử lý phần không thể phục hồi.

## 13. RTP, sequence number và timestamp

Trong nhiều ứng dụng media trên UDP, **RTP (Real-time Transport Protocol)** cung cấp sequence number và timestamp để receiver sắp xếp packet và khôi phục nhịp media.

Các trường quan trọng:

- **Sequence Number:** tăng theo packet RTP, giúp phát hiện mất và đảo thứ tự.
- **Timestamp:** chỉ vị trí thời gian của mẫu media đầu tiên trong packet theo clock rate của payload.
- **SSRC:** định danh nguồn đồng bộ trong phiên RTP.
- **Payload Type:** cho biết định dạng payload theo cấu hình phiên.

Sequence number dùng để nhận diện thứ tự packet; timestamp dùng để xác định vị trí media trong timeline. Một packet RTP có thể mang nhiều mẫu âm thanh hoặc một phần frame video, nên timestamp không nhất thiết tăng đúng một đơn vị cho mỗi packet.

RTP không tự cung cấp bảo đảm giao nhận tin cậy, không tự sửa mọi mất gói và không tự quyết định jitter buffer. Ứng dụng hoặc media framework dùng các trường RTP cùng RTCP và chính sách playout để quản lý thời gian.

## 14. RTCP và ước lượng jitter

**RTCP (RTP Control Protocol)** đi kèm RTP trong nhiều hệ thống để báo cáo chất lượng và thông tin phiên. Receiver report có thể bao gồm fraction lost, cumulative packets lost, extended highest sequence number, interarrival jitter và thông tin timing.

Ước lượng interarrival jitter trong RTP được tính từ sự khác biệt giữa khoảng cách đến của packet và khoảng cách timestamp tương ứng, quy đổi về đơn vị timestamp của RTP. Một bộ ước lượng phổ biến cập nhật theo trung bình trượt để phản ứng dần với thay đổi thay vì thay đổi tức thời theo từng packet.

RTCP jitter là chỉ số biến động thời gian đến theo định nghĩa RTP. Nó không trực tiếp bằng kích thước jitter buffer tối ưu và cũng không phải one-way latency. Ứng dụng cần kết hợp jitter, RTT, late loss, playout delay và yêu cầu tương tác để chọn buffer.

## 15. Đồng hồ sender và receiver có thể lệch nhau

Sender và receiver có thể dùng đồng hồ phần cứng hoặc clock domain khác nhau. Ngay cả khi mạng không có jitter, tốc độ đồng hồ media ở hai đầu có thể lệch nhẹ. Nếu receiver phát đúng một frame mỗi 20 ms nhưng sender tạo frame nhanh hơn một chút, buffer có thể dần đầy; nếu sender chậm hơn, buffer có thể cạn.

Hiện tượng này gọi là **clock drift**. Jitter buffer dài hạn cần theo dõi xu hướng occupancy và có thể điều chỉnh tốc độ tiêu thụ, resampling hoặc tốc độ phát rất nhỏ để đồng bộ.

Một số cách xử lý:

- Dùng timestamp và clock mapping thay vì chỉ dựa vào thời điểm packet đến.
- Ước lượng tốc độ đồng hồ tương đối theo thời gian.
- Điều chỉnh audio resampling để bù lệch clock.
- Thay đổi playout delay từ từ để tránh nghe thấy thay đổi đột ngột.
- Đồng bộ audio/video với một clock chung ở receiver.

Không nên nhầm clock drift với jitter ngắn hạn. Jitter là biến động packet đến; clock drift là sai lệch tốc độ giữa các clock tích lũy theo thời gian.

## 16. Tách audio và video trong cùng phiên

Audio và video có yêu cầu playout khác nhau. Âm thanh thường nhạy với gián đoạn và cần nhịp phát đều; video có thể chấp nhận giữ frame hoặc bỏ frame để đồng bộ với audio.

Receiver có thể dùng timestamp và cơ chế đồng bộ để:

- Chọn một playout timeline chung.
- Giữ audio làm mốc đồng bộ trong cuộc gọi.
- Bỏ frame video quá muộn để không làm tăng latency.
- Không phát audio quá xa trước hoặc sau video.
- Xử lý keyframe và frame phụ thuộc theo cấu trúc codec.

Nếu một frame video phụ thuộc vào frame trước đã bị mất, chỉ bỏ packet trễ có thể khiến nhiều frame tiếp theo không giải mã được. Decoder có thể cần chờ keyframe hoặc yêu cầu refresh frame tùy giao thức.

## 17. Pseudocode cho jitter buffer có deadline

Ví dụ sau mô tả một buffer đơn giản dùng sequence number và deadline. Đây là pseudocode để giải thích nguyên lý, không phải implementation hoàn chỉnh cho RTP hay một codec cụ thể.

~~~text
on_packet(packet, arrival_time):
    if packet.sequence < next_sequence:
        drop(packet)                 # đã quá vị trí phát
        late_count += 1
        return

    if packet.sequence already buffered:
        drop(packet)                 # duplicate
        duplicate_count += 1
        return

    buffer[packet.sequence] = packet
    record_arrival(packet.sequence, arrival_time)

on_playout_tick(playout_time):
    if next_sequence exists in buffer:
        packet = buffer.remove(next_sequence)
        decode_and_play(packet)
    else:
        conceal_missing_frame()
        loss_or_late_count += 1

    next_sequence += 1

    discard buffered packets whose deadlines have expired
~~~

Một implementation thực tế cần dùng sequence number modulo, timestamp, giới hạn kích thước buffer, xử lý packet trùng, nhiều nguồn media, clock drift, codec frame dependency và đồng bộ audio/video. Việc xóa packet phải an toàn khi thread nhận và thread playout chạy đồng thời.

## 18. Đo chất lượng jitter buffer

Để biết buffer có phù hợp hay không, nên theo dõi các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Network packet loss rate | Tỷ lệ packet không đến receiver |
| Late packet rate | Tỷ lệ packet đến sau playout deadline |
| Reorder rate | Tỷ lệ packet đến sai thứ tự |
| Jitter estimate | Mức biến động thời gian đến |
| Current/target playout delay | Độ trễ buffer đang dùng và mục tiêu |
| Buffer occupancy | Số packet hoặc thời lượng media đang được giữ |
| Concealment rate | Tỷ lệ frame cần PLC hoặc dữ liệu thay thế |
| Retransmission/FEC recovery rate | Tỷ lệ dữ liệu được phục hồi bằng cơ chế sửa lỗi |
| End-to-end latency | Thời gian từ tạo nội dung đến phát ở receiver |

Chỉ số trung bình có thể che khuất trải nghiệm xấu. Nên quan sát phân vị như p50, p95 và p99 của arrival delay và playout delay, đồng thời phân nhóm theo mạng Wi-Fi, cellular, khu vực và thiết bị.

Nếu network loss thấp nhưng late loss cao, tăng buffer hoặc cải thiện scheduling có thể hữu ích. Nếu network loss cao và packet không bao giờ đến, tăng buffer chỉ làm tăng latency; cần xem FEC, đường truyền hoặc chính sách mạng.

## 19. Tình huống thực tế

### Cuộc gọi thoại qua Wi-Fi

Ứng dụng gửi frame thoại mỗi 20 ms. Một vài packet bị trì hoãn do Wi-Fi retransmission. Jitter buffer giữ packet đến muộn trong giới hạn, sắp xếp theo RTP sequence number và phát đúng timestamp. Nếu packet vượt deadline, codec dùng PLC để giảm khoảng lặng. Adaptive buffer có thể tăng nhẹ nếu late loss kéo dài.

### Hội nghị video qua mạng di động

Mạng di động có biến động độ trễ theo tải và chuyển cell. Receiver tăng target playout delay trong giai đoạn jitter cao, nhưng giới hạn mức tối đa để cuộc gọi không bị trễ quá nhiều. Frame video đến sau deadline bị bỏ; audio tiếp tục phát với PLC và đồng bộ timeline.

### Game thời gian thực

Trạng thái vị trí người chơi được gửi bằng UDP. Receiver giữ một buffer ngắn để nội suy giữa các snapshot. Snapshot quá cũ bị bỏ vì trạng thái mới hơn đã đến. Nếu chờ mọi snapshot bị mất, trò chơi sẽ phản hồi chậm và cảm giác điều khiển kém.

### Streaming có thể đệm lâu hơn

Một ứng dụng video theo yêu cầu có thể dùng buffer vài giây vì ưu tiên phát liên tục hơn tương tác tức thời. Khi đó, packet đến muộn vẫn có thể được dùng trước khi buffer cạn. Cùng kỹ thuật buffer nhưng mục tiêu khác với cuộc gọi thoại: streaming chấp nhận latency lớn hơn để giảm gián đoạn.

## 20. Những hiểu lầm thường gặp

- **Jitter nghĩa là packet loss:** không đúng. Jitter là biến động thời gian; packet có thể đến muộn mà không bị mất.
- **Tăng jitter buffer luôn cải thiện chất lượng:** không đúng. Buffer lớn giảm late loss nhưng tăng độ trễ đầu-cuối.
- **Packet đến muộn luôn phải phát:** không đúng. Sau playout deadline, phát packet cũ có thể làm nội dung trễ hơn dữ liệu hiện tại.
- **UDP tự sắp xếp packet theo sequence number:** không đúng. Ứng dụng hoặc giao thức media như RTP phải thực hiện việc này.
- **RTCP jitter chính là one-way latency:** không đúng. Đây là ước lượng biến động interarrival theo clock RTP.
- **Packet capture không thấy packet nghĩa là ứng dụng chưa nhận:** có thể còn do điểm capture, offload hoặc packet bị mất trước vị trí quan sát; cần đối chiếu endpoint.
- **FEC và retransmission luôn tốt hơn PLC:** không đúng. FEC tốn băng thông; retransmission có thể đến sau deadline; PLC có thể phù hợp hơn khi cần latency thấp.
- **Một buffer cố định phù hợp mọi mạng:** không đúng. Jitter thay đổi theo tuyến, thiết bị và thời điểm; adaptive buffer có thể phù hợp hơn nếu được giới hạn và điều chỉnh ổn định.
- **Clock drift là jitter:** không đúng. Jitter là biến động ngắn hạn của thời gian đến; clock drift là sai lệch tốc độ đồng hồ tích lũy.

## 21. Ghi nhớ

- Jitter là biến động thời gian đến; packet loss là packet không đến. Late loss là packet đến sau playout deadline.
- Jitter buffer hấp thụ biến động và sắp xếp packet, nhưng làm tăng độ trễ.
- Arrival time, media timestamp và playout time là ba mốc khác nhau cần được quản lý rõ.
- Fixed buffer dễ dự đoán; adaptive buffer thay đổi theo jitter và late-loss rate nhưng cần giới hạn min/max và tránh dao động mạnh.
- Playout deadline xác định thời điểm cuối cùng packet còn hữu ích cho lần phát tương ứng.
- Packet quá muộn thường được bỏ hoặc dùng cho mục đích phụ; PLC có thể che giấu frame thiếu.
- FEC, redundancy và retransmission có thể phục hồi dữ liệu, nhưng retransmission chỉ hữu ích nếu còn kịp deadline.
- RTP sequence number hỗ trợ phát hiện mất/đảo thứ tự; RTP timestamp định vị dữ liệu trên media timeline.
- RTCP interarrival jitter là chỉ số biến động thời gian đến, không phải độ trễ một chiều hay kích thước buffer tối ưu.
- Clock drift cần được xử lý riêng bằng clock mapping, resampling hoặc điều chỉnh playout.
- Theo dõi riêng network loss, late loss, reorder, buffer occupancy, concealment và end-to-end latency để tìm đúng nguyên nhân.

Khi thiết kế truyền media qua UDP, hãy xác định độ trễ tối đa mà người dùng chấp nhận, đo phân bố thời gian đến và đặt playout deadline phù hợp. Jitter buffer nên đủ lớn để hấp thụ biến động thường gặp nhưng vẫn bỏ dữ liệu đã quá muộn, nhờ đó giữ nhịp phát ổn định mà không làm tương tác chậm đi quá mức.
