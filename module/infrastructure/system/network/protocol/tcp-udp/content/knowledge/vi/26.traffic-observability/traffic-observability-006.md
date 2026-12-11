# Nhận diện retransmission, out-of-order và duplicate ACK

TCP đánh số byte trong luồng dữ liệu bằng sequence number và dùng ACK để báo byte tiếp theo mà bên nhận đang chờ. Khi các segment tới sai thứ tự, bên nhận có thể giữ dữ liệu phía sau trong bộ đệm và gửi lại ACK cho byte còn thiếu. Khi dữ liệu bị mất, TCP có thể truyền lại phần byte chưa được xác nhận. Những dấu hiệu này thường xuất hiện cùng nhau trong packet capture, nhưng chúng không đồng nghĩa với nhau.

**Retransmission** là việc gửi lại dữ liệu TCP đã gửi trước đó vì bên gửi cho rằng dữ liệu chưa được xác nhận hoặc đã bị mất. **Out-of-order** mô tả segment đến không theo thứ tự sequence number. **Duplicate ACK** là ACK lặp lại cùng một số ACK tích lũy, thường cho thấy bên nhận vẫn đang chờ một khoảng byte bị thiếu. Một lần out-of-order có thể tạo duplicate ACK và dẫn tới fast retransmit, nhưng cũng có thể chỉ là hiện tượng sắp xếp lại gói trên đường truyền.

Bài học này giúp đọc sequence number, ACK number và SACK để phân biệt mất gói với reordering; hiểu fast retransmit và retransmission timeout; đồng thời dùng Wireshark, tcpdump và số liệu socket để xác định vấn đề nằm ở sender, receiver hay mạng trung gian.

## Mục tiêu

Sau bài học, bạn có thể:

- Diễn giải sequence number và cumulative ACK theo byte của TCP.
- Nhận diện segment out-of-order và khoảng sequence bị thiếu.
- Giải thích duplicate ACK và lý do ACK number có thể lặp lại.
- Phân biệt fast retransmit, retransmission do RTO và retransmission có thể là spurious.
- Hiểu vai trò của SACK trong việc báo các khối dữ liệu đã nhận ngoài thứ tự.
- Dùng Wireshark display filter và TCP Stream Graph để phân tích một luồng.
- Bắt gói bằng tcpdump và đối chiếu capture ở hai đầu kết nối.
- Tránh kết luận mất gói chỉ từ một cảnh báo của packet analyzer.

## 1. Sequence number và ACK number

TCP là byte stream. Sequence number xác định vị trí byte đầu tiên trong payload của một segment. ACK number theo cơ chế cumulative ACK thường chỉ ra số thứ tự của byte tiếp theo mà bên nhận đang chờ.

Giả sử một kết nối có byte đầu tiên trong ví dụ được đánh số 1000:

| Segment | Sequence number | Payload length | Byte được mang |
|---|---:|---:|---|
| A | 1000 | 500 | 1000–1499 |
| B | 1500 | 500 | 1500–1999 |
| C | 2000 | 500 | 2000–2499 |

Nếu bên nhận đã nhận liên tục byte 1000 đến 1499, ACK number là 1500. Điều này có nghĩa bên nhận đang chờ byte 1500 tiếp theo. ACK 1500 không có nghĩa “đã nhận byte 1500”; nó xác nhận mọi byte trước 1500 trong luồng đã được nhận liên tục.

Nếu segment B bị mất nhưng C đến trước, bên nhận có thể lưu byte 2000–2499 trong receive buffer. Tuy vậy, cumulative ACK vẫn là 1500 vì byte 1500–1999 còn thiếu.

~~~text
Byte sequence:
1000                 1500                 2000                 2500
 |--------------------|--------------------|--------------------|
       segment A            segment B            segment C

Bên nhận:
[ A: đã nhận ]        [ B: thiếu ]         [ C: đã nhận, giữ buffer ]
                       ^
                       |
                  ACK = 1500
                  byte tiếp theo đang chờ
~~~

TCP có thể gửi ACK lặp lại cùng số ACK khi tiếp tục nhận dữ liệu nằm phía sau khoảng trống. Khi segment chứa byte còn thiếu tới nơi, receiver có thể gửi ACK tiến lên để xác nhận cả khoảng byte liên tục đã có.

## 2. Out-of-order là gì?

Một segment được xem là out-of-order khi nó đến receiver sau một segment có sequence number lớn hơn, hoặc đến trước phần byte đứng trước nó trong luồng. Thứ tự đến tại một điểm capture có thể khác thứ tự gửi.

Các nguyên nhân có thể gồm:

- Một đường truyền có độ trễ khác với đường truyền khác, khiến các gói vượt nhau.
- Multipath routing hoặc thiết bị mạng phân phối gói qua các đường khác nhau.
- Một số segment bị queue lâu hơn ở router, switch, Wi-Fi hoặc thiết bị trung gian.
- Một segment bị mất, còn các segment phía sau vẫn đến; receiver quan sát thấy khoảng trống.
- Packet capture ghi nhận gói không đầy đủ hoặc không đúng thứ tự do điểm bắt, buffer capture hay xử lý offload.

Out-of-order không tự động chứng minh packet loss. Nếu segment bị trễ cuối cùng vẫn đến trước khi TCP cần retransmit, receiver có thể sắp xếp lại dữ liệu mà không cần truyền lại. Trong một số tình huống, việc sắp xếp lại vẫn làm tăng latency vì ứng dụng chờ byte còn thiếu.

### Ví dụ reordering không có mất gói

~~~text
Thứ tự sender gửi:     A(seq=1000) -> B(seq=1500) -> C(seq=2000)
Thứ tự receiver thấy:  A(seq=1000) -> C(seq=2000) -> B(seq=1500)

Sau A: ACK=1500
Sau C: ACK=1500, C được giữ trong buffer
Sau B: ACK=2500, byte stream đã liên tục
~~~

Trong ví dụ này, B chỉ bị trễ. Khi B đến, receiver có đủ A, B và C; không cần retransmission. Packet analyzer có thể đánh dấu C là out-of-order và hiển thị duplicate ACK, nhưng đó chưa phải bằng chứng rằng B bị mất.

## 3. Duplicate ACK có ý nghĩa gì?

Duplicate ACK là ACK lặp lại cùng cumulative ACK number mà receiver đã gửi trước đó. Nó thường xuất hiện khi receiver nhận segment mới nằm phía sau một khoảng byte chưa có.

Trong ví dụ trước, receiver đã nhận A và đang chờ byte 1500. Khi C tới, receiver vẫn gửi ACK 1500 vì B chưa tới. Nếu các segment tiếp theo cũng chứa byte phía sau khoảng thiếu, receiver có thể tiếp tục gửi ACK 1500.

~~~text
Sender                                  Receiver
  |                                        |
  |------ A: seq=1000, len=500 ----------->|
  |<---------------- ACK=1500 -------------|
  |                                        |
  |------ B: seq=1500, len=500 ----X        | B mất hoặc bị trễ
  |                                        |
  |------ C: seq=2000, len=500 ----------->|
  |<---------------- ACK=1500 -------------| duplicate ACK
  |                                        |
  |------ D: seq=2500, len=500 ----------->|
  |<---------------- ACK=1500 -------------| duplicate ACK
  |                                        |
  |------ E: seq=3000, len=500 ----------->|
  |<---------------- ACK=1500 -------------| duplicate ACK
  |                                        |
  |------ retransmit B ------------------->|
  |<---------------- ACK=3500 -------------| cumulative ACK tiến lên
~~~

Sơ đồ minh họa trường hợp classic fast retransmit với đủ duplicate ACK. Số lượng ACK thực tế và thời điểm retransmission còn phụ thuộc TCP implementation, SACK, thuật toán phát hiện mất gói, pacing và các tín hiệu khác.

Không phải mọi ACK có cùng số đều chắc chắn là duplicate ACK theo định nghĩa của TCP. Việc nhận diện còn xét các điều kiện như payload ACK, SYN/FIN và advertised window. Packet analyzer áp dụng quy tắc riêng để gắn nhãn; hãy xem packet details và các gói lân cận trước khi kết luận.

## 4. Fast retransmit và retransmission timeout

TCP có nhiều cách phát hiện dữ liệu có thể đã mất. Hai cơ chế nền tảng thường gặp là fast retransmit và retransmission timeout (RTO).

### Fast retransmit

Trong thuật toán TCP cổ điển, khi sender nhận đủ ba duplicate ACK cho cùng một khoảng byte, nó có thể suy ra một segment bị mất và retransmit sớm mà không chờ RTO. Ba duplicate ACK cho thấy receiver vẫn nhận được dữ liệu phía sau khoảng thiếu, nên đường truyền vẫn đang chuyển một số segment.

Fast retransmit giảm thời gian chờ khi có đủ segment phía sau để tạo duplicate ACK. Tuy nhiên, nếu mất gói ở cuối một burst và không còn segment phía sau, sender có thể không nhận đủ duplicate ACK. Khi đó, TCP có thể phải dựa vào RTO hoặc cơ chế phát hiện mất gói khác.

Các thuật toán TCP hiện đại có thể dùng thêm SACK, TCP timestamps và cơ chế phát hiện mất dựa trên thời gian như RACK. Vì vậy, “luôn retransmit sau đúng ba duplicate ACK” không phải quy tắc tuyệt đối cho mọi hệ điều hành và mọi kết nối.

### Retransmission timeout (RTO)

Sender theo dõi RTT để ước lượng thời gian chờ ACK. RTO được tính từ ước lượng RTT và độ biến thiên RTT; nó không phải một hằng số chung cho mọi kết nối.

Khi RTO hết hạn mà dữ liệu vẫn chưa được xác nhận, sender retransmit dữ liệu chưa ACK và thường áp dụng exponential backoff cho các lần timeout tiếp theo. Cơ chế này tránh gửi lại quá dồn dập khi mạng có dấu hiệu tắc nghẽn hoặc mất liên lạc.

So sánh:

| Cơ chế | Tín hiệu chính | Đặc điểm |
|---|---|---|
| Fast retransmit cổ điển | Đủ duplicate ACK | Có thể retransmit trước khi RTO hết hạn |
| RTO retransmission | Hết bộ định thời chờ ACK | Có thể gây chờ lâu hơn; RTO thay đổi theo RTT và variance |
| RACK hoặc cơ chế hiện đại khác | Thời gian, ACK/SACK và trạng thái truyền | Phát hiện mất gói không chỉ dựa trên số duplicate ACK |

Một retransmission có thể làm tăng latency của luồng TCP. Nếu segment chứa byte đầu của một khoảng dữ liệu bị mất, receiver không thể giao byte phía sau lên ứng dụng theo thứ tự cho đến khi khoảng trống được lấp đầy.

## 5. SACK giúp nhìn thấy dữ liệu ngoài thứ tự

Cumulative ACK chỉ báo byte liên tục tiếp theo mà receiver đang chờ. Nó không cho biết đầy đủ những khoảng byte phía sau đã tới. **Selective Acknowledgment (SACK)** mở rộng thông tin ACK bằng cách báo các khối sequence number đã nhận ngoài khoảng liên tục.

Ví dụ receiver đã nhận:

- Byte 1000–1499.
- Byte 2000–2499.
- Byte 2500–2999.

Nhưng byte 1500–1999 còn thiếu. Cumulative ACK vẫn là 1500; SACK có thể báo rằng các khối 2000–2999 đã được nhận.

~~~text
Cumulative ACK = 1500

SACK blocks:
[2000 ---------------- 3000)  đã nhận
[1500 ---------------- 2000)  còn thiếu
~~~

SACK giúp sender biết dữ liệu nào đã tới và tập trung retransmit khoảng còn thiếu thay vì gửi lại mọi dữ liệu sau ACK. Hai đầu thương lượng khả năng SACK trong SYN/SYN-ACK; sender chỉ dùng SACK khi peer hỗ trợ.

SACK không thay thế cumulative ACK và không xác nhận ứng dụng đã đọc dữ liệu. Nó chỉ cung cấp thêm thông tin về các khối byte đã tới TCP receiver.

## 6. Retransmission không phải lúc nào cũng do mạng làm mất gói

Khi một segment được gửi lại, sender tin rằng dữ liệu trước đó chưa được xác nhận đúng hạn hoặc đã bị phát hiện mất. Tuy nhiên, segment đầu có thể đã tới receiver nhưng ACK bị mất hoặc bị trễ; hoặc packet chỉ bị reorder mạnh. Vì vậy, retransmission không tự chứng minh router hay link đã drop gói.

Một số trường hợp:

- **Loss thực sự:** segment hoặc ACK bị loại bỏ trên đường truyền.
- **ACK loss:** receiver đã nhận segment, nhưng ACK phản hồi không tới sender.
- **Reordering:** segment ban đầu đến muộn sau khi sender đã retransmit.
- **Capture artifact:** packet capture bỏ sót gói hoặc quan sát không đầy đủ do buffer/offload.
- **Spurious retransmission:** sender retransmit nhưng dữ liệu gốc thực tế đã tới hoặc đang trên đường tới receiver.

Một retransmission spurious vẫn có thể làm tăng tải và ảnh hưởng congestion control, dù dữ liệu cuối cùng được nhận đầy đủ. Một số TCP implementation có thể dùng DSACK hoặc timestamp để phát hiện một số retransmission không cần thiết và điều chỉnh hành vi.

### Phân biệt loss và reordering bằng hai điểm capture

Nếu có thể bắt gói ở cả sender và receiver:

- Sender capture có segment gốc nhưng receiver capture không thấy segment đó: có thể mất ở đoạn giữa hoặc capture receiver không ghi được gói.
- Receiver capture thấy segment gốc đến muộn sau khi sender đã retransmit: bằng chứng mạnh cho reordering hoặc retransmission spurious.
- Receiver thấy segment nhưng sender không thấy ACK tương ứng: kiểm tra đường ACK ngược, capture sender và firewall.
- Chỉ một capture hiển thị khoảng trống: chưa đủ để xác định gói mất ở đâu.

Capture hai đầu vẫn cần đồng bộ thời gian đủ tốt và cần xét packet offload. Khi đồng hồ không đồng bộ, so sánh timestamp tuyệt đối có thể gây hiểu nhầm; sequence number và ACK progression thường hữu ích hơn.

## 7. Đọc một ví dụ packet trace

Giả sử Wireshark hiển thị các dòng sau. Sequence number đã được quy đổi thành giá trị tương đối để dễ đọc:

| Thứ tự | Hướng | Seq | Len | Ack | Diễn giải |
|---:|---|---:|---:|---:|---|
| 1 | Client → Server | 1000 | 500 | — | Gửi byte 1000–1499 |
| 2 | Server → Client | — | 0 | 1500 | Xác nhận A |
| 3 | Client → Server | 1500 | 500 | — | Segment B |
| 4 | Client → Server | 2000 | 500 | — | Segment C |
| 5 | Server → Client | — | 0 | 1500 | Receiver vẫn chờ byte 1500 |
| 6 | Client → Server | 2500 | 500 | — | Segment D |
| 7 | Server → Client | — | 0 | 1500 | Duplicate ACK tiếp theo |
| 8 | Client → Server | 1500 | 500 | — | Retransmission của khoảng B |
| 9 | Server → Client | — | 0 | 3000 | ACK tiến lên sau khi có dữ liệu liên tục |

Có một điểm cần xác minh: dòng 3 có thể đã bị mất, bị trì hoãn hoặc bị capture bỏ sót. Chỉ từ trace một phía, ta chưa thể khẳng định nguyên nhân. Nếu dòng 8 xuất hiện sau đủ duplicate ACK, có thể là fast retransmit; nếu xuất hiện sau một khoảng chờ dài mà không có đủ duplicate ACK, có thể là RTO retransmission.

ACK ở dòng 9 là 3000 vì receiver đã có byte liên tục từ 1000 đến 2999. Nếu dữ liệu từ 3000 trở đi chưa đến, nó sẽ tiếp tục chờ byte 3000.

## 8. Phân tích trong Wireshark

Bắt gói trên interface phù hợp và lưu capture để có thể kiểm tra lại:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w tcp-recovery.pcap \
  'host 192.0.2.20 and tcp port 443'
~~~

Thay interface, địa chỉ host và port theo kết nối cần điều tra. Nếu capture ở endpoint, lưu ý checksum offload và segmentation offload có thể làm packet analyzer hiển thị segment lớn hoặc checksum chưa được phần cứng tính xong tại thời điểm capture.

Mở file capture trong Wireshark, tìm TCP stream liên quan rồi dùng các display filter:

| Display filter | Ý nghĩa |
|---|---|
| tcp.stream == 4 | Chỉ xem một TCP stream cụ thể; thay 4 bằng stream index. |
| tcp.analysis.retransmission | Segment được Wireshark nhận diện là retransmission. |
| tcp.analysis.fast_retransmission | Retransmission được nhận diện là fast retransmission. |
| tcp.analysis.spurious_retransmission | Retransmission có thể là không cần thiết theo phân tích của Wireshark. |
| tcp.analysis.out_of_order | Segment được nhận diện là đến sai thứ tự. |
| tcp.analysis.duplicate_ack | ACK được nhận diện là duplicate ACK. |
| tcp.analysis.lost_segment | Wireshark suy ra có khoảng segment bị thiếu trong capture. |
| tcp.options.sack | Hiển thị gói có SACK option khi trường này được giải mã. |

Tên field và cách phân tích có thể thay đổi giữa phiên bản Wireshark. Nếu filter không được nhận diện, kiểm tra autocomplete hoặc danh sách field của phiên bản đang dùng.

### Kiểm tra packet details

Chọn một segment và mở Transmission Control Protocol. Tập trung vào:

- Sequence number và sequence number range.
- Acknowledgment number.
- TCP segment length.
- Flags, đặc biệt ACK, SYN, FIN và RST.
- Window size và window scaling.
- SACK blocks nếu có.
- TCP timestamps nếu được thương lượng.

Dùng Analyze → Follow → TCP Stream để xác định hai endpoint và nội dung ứng dụng khi không bị mã hóa. Dùng Statistics → TCP Stream Graphs, đặc biệt Time-Sequence (tcptrace), để quan sát sequence number theo thời gian. Một khoảng trống hoặc điểm retransmission trên biểu đồ giúp xác định vị trí cần kiểm tra sâu hơn.

### Đọc ACK progression

Một cách thực hành là lập bảng theo thứ tự thời gian:

1. Ghi sequence range của từng segment gửi.
2. Ghi ACK number từ phía nhận.
3. Đánh dấu lần đầu ACK ngừng tiến lên.
4. Tìm segment có sequence range lấp khoảng trống.
5. Kiểm tra SACK blocks để biết dữ liệu phía sau đã tới hay chưa.
6. Xác định sender retransmit trước hay sau khi nhận đủ duplicate ACK hoặc sau RTO.
7. Kiểm tra ACK sau retransmission có tiến lên hay không.

Không chỉ đếm số packet được gắn nhãn. Hãy đối chiếu byte range và ACK number; TCP có thể retransmit cùng byte range với kích thước segment khác.

## 9. Dùng tcpdump và số liệu socket để đối chiếu

Có thể hiển thị TCP sequence number tuyệt đối bằng tùy chọn -S khi đọc output dạng text:

~~~bash
sudo tcpdump -ni eth0 -nn -tttt -S -vv \
  'host 192.0.2.20 and tcp port 443'
~~~

Có thể ghi pcap rồi phân tích bằng Wireshark hoặc tshark:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w tcp-recovery.pcap \
  'host 192.0.2.20 and tcp port 443'
~~~

Lọc các dấu hiệu TCP trong tshark:

~~~bash
tshark -r tcp-recovery.pcap \
  -Y 'tcp.analysis.retransmission || tcp.analysis.out_of_order || tcp.analysis.duplicate_ack'
~~~

Trên Linux, lệnh sau có thể cung cấp thông tin TCP của socket đang hoạt động:

~~~bash
ss -ti
~~~

Tùy kernel và phiên bản iproute2, output có thể gồm RTT, RTO, congestion window, số lần retransmission hoặc thông tin pacing. Đây là số liệu trạng thái socket tại thời điểm truy vấn, không thay thế packet capture lịch sử.

## 10. Cách khoanh vùng nguyên nhân

Khi thấy retransmission hoặc duplicate ACK, hãy kiểm tra theo thứ tự:

### Bước 1: Xác định đúng luồng

Ghi lại địa chỉ IP, port, protocol và TCP stream. Đảm bảo không trộn gói của kết nối khác hoặc kết nối mới dùng lại cùng port sau một khoảng thời gian.

### Bước 2: Xác định khoảng byte bị nghi ngờ

Dựa trên sequence number và payload length để xác định byte range chưa được ACK. Không dựa riêng vào packet number của Wireshark vì packet number là thứ tự capture, không phải sequence number TCP.

### Bước 3: Xem ACK và SACK

Nếu ACK lặp lại cùng giá trị và SACK cho thấy các khối phía sau đã đến, có thể receiver đang chờ một khoảng byte bị thiếu. Nếu ACK không tiến lên nhưng không có segment mới, có thể sender không còn dữ liệu phía sau để tạo duplicate ACK.

### Bước 4: Phân biệt fast retransmit và RTO

So sánh thời điểm retransmission với duplicate ACK, RTT và RTO. Đủ duplicate ACK có thể gợi ý fast retransmit; khoảng chờ dài hơn và không có tín hiệu duplicate ACK có thể gợi ý RTO. Thuật toán hiện đại có thể dùng các tín hiệu khác, vì vậy đây là phân loại dựa trên trace chứ không phải bằng chứng tuyệt đối về thuật toán bên trong.

### Bước 5: Đối chiếu hai phía

Bắt gói ở sender và receiver nếu có thể. Xác định segment có rời sender, có tới receiver, ACK có quay lại sender và retransmission có tới receiver hay không. Kiểm tra đường đi và đường về riêng biệt vì routing có thể bất đối xứng.

### Bước 6: Kiểm tra tải và thiết bị

Xem interface error/drop counters, Wi-Fi retry, queue congestion, CPU load, firewall counters, NAT state và capture drop counters. Nếu chỉ một ứng dụng gặp vấn đề, kiểm tra socket buffer, receive window, ứng dụng đọc chậm và giới hạn tài nguyên.

## 11. Các trường hợp dễ gây kết luận sai

### Capture bắt đầu giữa kết nối

Nếu capture bắt đầu sau khi luồng đã có dữ liệu, Wireshark có thể không thấy segment trước đó. Một segment đầu tiên xuất hiện có sequence number lớn có thể bị hiểu là thiếu dữ liệu dù capture chỉ bắt đầu muộn.

### Capture drop packet

Nếu máy bắt gói không xử lý kịp tốc độ, packet capture có thể bỏ gói. Wireshark sẽ thấy khoảng trống trong trace và có thể gắn nhãn lost segment hoặc retransmission dù mạng thật không mất gói. Kiểm tra capture drop statistics và tăng buffer khi cần.

### TCP offload

TSO/GSO ở sender có thể khiến capture trên host thấy một buffer lớn trước khi NIC chia thành segment. GRO/LRO ở receiver có thể gộp nhiều segment thành một đơn vị lớn. Checksum offload cũng có thể khiến checksum trong capture trước NIC trông chưa hợp lệ. Đối chiếu capture ngoài NIC hoặc tạm tắt offload trong môi trường kiểm thử có kiểm soát nếu cần xác minh.

### Reordering trên đường truyền

Một segment đến muộn có thể làm phát sinh duplicate ACK và fast retransmit trước khi segment gốc tới. Khi segment gốc xuất hiện sau retransmission, trace có thể có hai bản của cùng byte range. Điều đó không nhất thiết có nghĩa receiver đã nhận dữ liệu hai lần ở tầng ứng dụng; TCP loại bỏ phần byte trùng theo sequence number.

### ACK compression hoặc delayed ACK

ACK có thể bị trì hoãn hoặc đến thành cụm do receiver, mạng hoặc thiết bị trung gian. Thời điểm ACK quan sát được không phải lúc nào cũng phản ánh chính xác thời điểm receiver nhận segment. Phân tích cần xét cả hai hướng và trạng thái TCP.

## 12. Retransmission ảnh hưởng hiệu năng như thế nào?

Mất gói và retransmission có thể làm tăng thời gian hoàn tất request, giảm throughput và thay đổi congestion window. Khi TCP phát hiện congestion, nó có thể giảm tốc độ gửi để tránh làm mạng quá tải.

Một số tác động:

- **Latency:** receiver có thể phải chờ khoảng byte bị thiếu trước khi giao dữ liệu theo thứ tự.
- **Throughput:** dữ liệu retransmit tiêu tốn băng thông; congestion control có thể giảm cửa sổ gửi.
- **CPU:** packet processing, checksum và retransmission tăng tải ở endpoint hoặc thiết bị trung gian.
- **Buffering:** dữ liệu đến sai thứ tự phải được giữ trong receive buffer.
- **Timeout:** nếu ACK không tới và không có đủ tín hiệu fast recovery, sender có thể chờ RTO.

Không phải mọi retransmission đều có cùng mức tác động. Một lần retransmission trong kết nối có RTT thấp có thể chỉ gây chậm ngắn; mất liên tiếp hoặc RTO trên đường có RTT cao có thể làm request vượt deadline. Cần đo latency và throughput thực tế thay vì suy ra từ số retransmission đơn lẻ.

## 13. Bảng dấu hiệu và hướng kiểm tra

| Dấu hiệu | Có thể chỉ ra | Cần xác minh |
|---|---|---|
| ACK number lặp lại | Receiver đang chờ byte còn thiếu hoặc có reordering | Segment sequence range, SACK và packet đến sau |
| Segment out-of-order | Gói đến không đúng thứ tự | Capture hai đầu, đường đi, multipath và capture drops |
| Fast retransmission | Sender suy ra segment có thể bị mất từ duplicate ACK/SACK | ACK count, SACK blocks và thuật toán TCP |
| Retransmission sau khoảng chờ dài | Có thể là RTO | RTT/RTO, ACK loss và capture hai chiều |
| Spurious retransmission | Segment gốc có thể đã đến muộn hoặc ACK bị trễ | DSACK/timestamp nếu có và capture ở receiver |
| ACK tiến lên sau retransmission | Khoảng byte thiếu đã được lấp và cumulative ACK tăng | Xem receiver có nhận đủ dữ liệu hay chưa |
| Duplicate ACK kèm SACK | Dữ liệu phía sau khoảng trống đã tới | Xác định byte range bị thiếu |
| Retransmission tăng dưới tải | Có thể do congestion, queue drop hoặc host quá tải | Interface counters, queue, CPU và network metrics |

## 14. Những nhầm lẫn thường gặp

- **Out-of-order nghĩa là packet đã bị mất.** Sai; segment có thể chỉ đến trễ và cuối cùng vẫn tới.
- **Duplicate ACK là ACK lỗi hoặc ACK bị gửi trùng vô nghĩa.** Sai; nó có thể báo receiver vẫn đang chờ một khoảng byte cụ thể.
- **Ba duplicate ACK luôn là điều kiện duy nhất để retransmit.** Sai; đây là quy tắc fast retransmit cổ điển, các TCP stack hiện đại có thể dùng SACK và thuật toán phát hiện mất khác.
- **Retransmission chứng minh router đã drop packet.** Sai; ACK có thể mất, segment có thể reorder hoặc capture có thể bỏ gói.
- **ACK 1500 xác nhận byte 1500 đã nhận.** Sai; cumulative ACK 1500 nói byte tiếp theo receiver đang chờ là 1500.
- **SACK thay thế cumulative ACK.** Sai; SACK bổ sung thông tin về các khối đã nhận ngoài khoảng liên tục.
- **Wireshark gắn nhãn retransmission là bằng chứng tuyệt đối.** Sai; nhãn được suy ra từ capture và có thể bị ảnh hưởng bởi capture loss, offload hoặc điểm quan sát.
- **TCP retransmission làm ứng dụng nhận byte trùng.** Thông thường không; TCP loại bỏ byte trùng theo sequence number trước khi cung cấp stream cho ứng dụng.
- **Một capture phía client đủ để xác định chính xác nơi mất gói.** Sai; cần đối chiếu capture hai đầu, counter và trạng thái thiết bị trung gian.

## Kết luận

Sequence number cho biết vị trí byte trong TCP stream; cumulative ACK chỉ ra byte tiếp theo receiver đang chờ. Out-of-order mô tả thứ tự đến, duplicate ACK cho biết ACK tích lũy chưa tiến lên, còn retransmission là hành động sender gửi lại dữ liệu đã truyền. Các dấu hiệu có liên quan nhưng không chứng minh cùng một nguyên nhân: reordering có thể tạo duplicate ACK, ACK loss có thể dẫn tới retransmission và capture thiếu gói có thể tạo cảnh báo giả. Hãy đọc sequence range cùng ACK/SACK, phân biệt fast retransmit với RTO, bắt gói ở hai đầu và đối chiếu số liệu socket/interface trước khi kết luận.
