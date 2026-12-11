# Phân biệt mất đoạn dữ liệu với mất ACK

TCP truyền dữ liệu theo luồng byte và dùng ACK để xác nhận những byte đã được nhận liên tục. Trên đường truyền, cả **TCP segment mang dữ liệu** lẫn **segment ACK** đều có thể bị mất. Hai tình huống này nhìn qua có vẻ giống nhau vì sender có thể phải truyền lại, nhưng cơ chế và dấu hiệu quan sát khác nhau.

Khi mất đoạn dữ liệu, receiver chưa có một vùng byte cần thiết nên ACK tích lũy thường đứng lại ở sequence number đầu tiên còn thiếu. Khi mất ACK, dữ liệu có thể đã đến receiver đầy đủ; sender chỉ chưa nhận được xác nhận. Nếu sender truyền lại, receiver nhận ra vùng byte đó đã có, loại bỏ phần trùng và gửi lại ACK. Phân biệt hai trường hợp giúp đọc packet capture chính xác, tránh kết luận nhầm nguyên nhân từ một lần retransmission.

Sau bài học, bạn có thể:

- Phân biệt segment dữ liệu bị mất với ACK bị mất dựa trên sequence number và acknowledgment number.
- Mô tả phản ứng của receiver khi nhận dữ liệu thiếu, dữ liệu ngoài thứ tự hoặc dữ liệu trùng lặp.
- Giải thích cumulative ACK, duplicate ACK, retransmission timeout và fast retransmit trong hai tình huống.
- Hiểu vì sao mất ACK không nhất thiết dẫn đến truyền lại dữ liệu.
- Dùng Wireshark hoặc `tcpdump` để đối chiếu hai chiều của một TCP stream.
- Nhận biết giới hạn của packet capture khi chỉ quan sát một điểm trên đường truyền.

## 1. Hai loại segment có thể bị mất

### 1.1. Segment dữ liệu bị mất

Một TCP segment dữ liệu mang một vùng byte của luồng. Sequence number xác định byte đầu tiên, còn độ dài payload xác định số byte mà segment chiếm dụng. Nếu segment bị mất trước khi đến receiver, receiver không thể giao vùng byte đó lên luồng dữ liệu liên tục.

Ví dụ, sender gửi ba segment:

```text
Seq=1000, Len=500   bytes 1000-1499
Seq=1500, Len=500   bytes 1500-1999
Seq=2000, Len=500   bytes 2000-2499
```

Nếu segment thứ hai bị mất nhưng segment thứ ba đến nơi, receiver có byte 1000–1499 và 2000–2499, nhưng còn thiếu 1500–1999. ACK tích lũy vẫn là `1500`, tức byte tiếp theo đang chờ.

### 1.2. ACK bị mất

ACK là thông tin điều khiển cho biết receiver đã nhận liên tục đến đâu. ACK có thể được gửi riêng hoặc gộp với dữ liệu chiều ngược lại. Nếu ACK bị mất, điều đó không đồng nghĩa với việc dữ liệu đã bị mất.

Ví dụ, sender gửi `Seq=1000, Len=500`. Receiver nhận đủ và tạo ACK `1500`, nhưng ACK không đến sender. Receiver đã có dữ liệu; chỉ có thông tin xác nhận bị mất trên đường về.

Nếu sender chưa nhận được ACK thay thế, nó có thể hết RTO và truyền lại cùng vùng byte `1000–1499`. Receiver nhận ra đây là dữ liệu trùng lặp, không giao byte lần thứ hai cho ứng dụng và gửi lại ACK `1500`.

### 1.3. So sánh ở mức khái quát

| Nội dung | Mất segment dữ liệu | Mất ACK |
|---|---|---|
| Điều gì bị mất trên đường truyền? | Vùng byte chưa đến receiver | Thông tin xác nhận không đến sender |
| Receiver đã có dữ liệu tương ứng? | Chưa có vùng bị mất; có thể đã có các vùng phía sau | Thường đã nhận đủ vùng byte được ACK xác nhận |
| ACK tích lũy | Dừng tại byte đầu tiên còn thiếu | Receiver đã phát ACK tiến lên, nhưng sender chưa thấy ACK đó |
| Sender có thể retransmit? | Có, sau tín hiệu mất hoặc RTO | Có thể, nếu ACK thay thế không đến trước RTO |
| Receiver xử lý khi retransmission đến | Nhận vùng byte còn thiếu và tiếp tục ghép luồng | Nhận diện dữ liệu trùng, bỏ phần trùng và ACK lại |

Điểm phân biệt quan trọng nằm ở trạng thái dữ liệu tại receiver, không chỉ ở việc sender có retransmit hay không.

## 2. Khi segment dữ liệu bị mất

### 2.1. Ví dụ mất một segment ở giữa luồng

Giả sử sender gửi dữ liệu theo thứ tự sau:

```text
Sender -> Receiver
  Seq=1000, Len=500   (byte 1000-1499)
  Seq=1500, Len=500   (byte 1500-1999)  <-- bị mất
  Seq=2000, Len=500   (byte 2000-2499)
```

Receiver nhận segment đầu tiên và gửi `ACK=1500`. Segment thứ hai không đến. Khi segment thứ ba đến, receiver có thể lưu dữ liệu ngoài thứ tự trong buffer nhưng chưa thể đưa luồng liên tục vượt qua khoảng trống. ACK tích lũy tiếp tục là `1500`.

```text
Sender                                      Receiver
  |                                             |
  |---- Seq=1000, Len=500 --------------------->|
  |<--- ACK=1500 -------------------------------|
  |                                             |
  |---- Seq=1500, Len=500 ----X  (mất)          |
  |                                             |
  |---- Seq=2000, Len=500 --------------------->| lưu ngoài thứ tự
  |<--- ACK=1500 -------------------------------| vẫn thiếu byte 1500
  |                                             |
```

### 2.2. Duplicate ACK báo khoảng trống

Khi receiver nhận segment có sequence number cao hơn byte tiếp theo đang chờ, receiver có thể gửi lại ACK với cùng giá trị. Các ACK lặp này là **duplicate ACK**.

Sender có thể dùng duplicate ACK như một dấu hiệu cho thấy một vùng dữ liệu ở giữa đã bị mất. Trong thuật toán fast retransmit cổ điển, sau khi nhận đủ một số duplicate ACK liên tiếp (thường là ba), sender có thể retransmit vùng đang bị nghi ngờ mất mà không cần đợi RTO.

Không nên coi một duplicate ACK đơn lẻ là bằng chứng chắc chắn của mất dữ liệu. Segment có thể chỉ đến sai thứ tự, hoặc packet capture có thể không ghi nhận đầy đủ một số segment. Các thuật toán phục hồi hiện đại có thể dùng thêm SACK, RACK, thời gian đến và các tín hiệu khác.

### 2.3. Sender truyền lại vùng byte bị thiếu

Khi phát hiện mất dữ liệu qua fast retransmit hoặc RTO, sender gửi lại vùng byte bị thiếu với sequence number tương ứng. Ví dụ:

```text
Sender -> Receiver: Seq=1500, Len=500  (retransmission)
```

Nếu receiver đã lưu byte 2000–2499 ngoài thứ tự, sau khi nhận được byte 1500–1999, nó có thể ghép các vùng thành luồng liên tục và gửi ACK tiến đến `2500`.

Nếu SACK đã được thương lượng, receiver có thể báo trước rằng vùng 2000–2499 đã đến dù ACK tích lũy vẫn là 1500. Điều này giúp sender tập trung truyền lại vùng thiếu.

### 2.4. Receiver không giao dữ liệu sai thứ tự cho ứng dụng

TCP đảm bảo luồng byte được giao cho ứng dụng theo thứ tự. Dữ liệu đến sau khoảng trống có thể được giữ trong buffer nhưng chưa được giao vượt qua byte đang thiếu. Khi khoảng trống được lấp đầy, TCP có thể đưa cả vùng liên tục lên luồng nhận.

Vì vậy, ứng dụng thường không nhìn thấy “segment thứ ba đến trước segment thứ hai”. Nó chỉ thấy byte stream theo đúng thứ tự, hoặc phải chờ cho đến khi vùng còn thiếu được phục hồi.

## 3. Khi ACK bị mất

### 3.1. Dữ liệu đã đến, ACK không đến

Giả sử sender gửi một segment:

```text
Sender -> Receiver: Seq=1000, Len=500
Receiver -> Sender: ACK=1500   (ACK bị mất trên đường về)
```

Receiver đã nhận byte 1000–1499 và có thể giao chúng cho ứng dụng theo thứ tự. Sender chưa nhận được `ACK=1500`, vì vậy trạng thái xác nhận tại sender vẫn chưa tiến lên.

Nếu sender tiếp tục gửi thêm dữ liệu và receiver nhận được, ACK tích lũy tiếp theo có thể xác nhận cả vùng trước đó. Khi đó sender có thể không cần retransmit segment ban đầu.

### 3.2. ACK tiếp theo có thể bao phủ ACK đã mất

ACK TCP thường là cumulative. Giả sử ACK `1500` bị mất, nhưng sender gửi tiếp vùng byte 1500–1999 và receiver nhận được. Receiver có thể gửi `ACK=2000`. Khi sender nhận `ACK=2000`, ACK này xác nhận liên tục cả byte 1000–1999; sender không cần một ACK riêng cho vùng 1000–1499 nữa.

```text
Sender                                      Receiver
  |                                             |
  |---- Seq=1000, Len=500 --------------------->|
  |<--- ACK=1500 -----------X (ACK mất)         |
  |                                             |
  |---- Seq=1500, Len=500 --------------------->|
  |<--- ACK=2000 -------------------------------|
  |                                             |
  |  ACK=2000 xác nhận cả byte 1000-1999        |
```

Đây là lý do mất một ACK không nhất thiết làm giảm thông lượng hoặc kích hoạt retransmission. Nếu ACK tiến lên khác đến sender kịp thời, thông tin xác nhận đã mất được thay thế.

### 3.3. Nếu không có ACK thay thế

Nếu sender không gửi thêm dữ liệu và ACK duy nhất bị mất, sender có thể không nhận được bất kỳ ACK tiến lên nào cho vùng dữ liệu đang chờ. Khi bộ định thời retransmission hết hạn, sender có thể gửi lại vùng byte chưa được xác nhận.

Receiver đã có vùng byte đó nên nhận diện đây là duplicate data. TCP không giao lại các byte trùng cho ứng dụng; receiver thường gửi ACK hiện tại để thông báo lại rằng vùng dữ liệu đã được nhận.

```text
Sender                                      Receiver
  |                                             |
  |---- Seq=1000, Len=500 --------------------->| nhận đủ byte 1000-1499
  |<--- ACK=1500 -----------X (ACK mất)         |
  |                                             |
  |       ... chờ RTO ...                       |
  |                                             |
  |---- Seq=1000, Len=500 --------------------->| duplicate data
  |<--- ACK=1500 -------------------------------| ACK lại
  |                                             |
```

Sender nhận ACK `1500` và đánh dấu vùng byte đó đã được xác nhận. Retransmission trong trường hợp này là dư thừa về mặt dữ liệu ứng dụng, nhưng nó giúp khôi phục trạng thái xác nhận khi ACK ban đầu bị mất.

### 3.4. ACK không được ACK như dữ liệu thông thường

Một ACK thuần túy không mang payload, SYN hoặc FIN thường không tiêu thụ sequence number. TCP không gửi một ACK khác chỉ để xác nhận ACK thuần túy đó. Nếu ACK bị mất, sender có thể nhận một ACK cumulative mới từ dữ liệu tiếp theo, hoặc retransmit dữ liệu chưa được xác nhận khi RTO hết hạn.

Nếu ACK được piggyback trên một segment có dữ liệu chiều ngược lại, segment đó vẫn có sequence number và payload riêng. Việc mất segment piggyback có thể đồng thời làm mất cả dữ liệu của chiều đó và thông tin ACK đang mang theo. Khi phân tích, cần xem cả hai hướng và payload, không giả định mọi ACK đều là packet ACK riêng.

## 4. So sánh hai tình huống bằng sequence và ACK

### 4.1. Cùng một retransmission có thể có hai nguyên nhân khác nhau

Giả sử capture tại sender cho thấy:

```text
Seq=1000, Len=500
... chờ một khoảng thời gian ...
Seq=1000, Len=500   (retransmission)
```

Chỉ từ hai packet này chưa thể biết chắc segment đầu bị mất hay ACK trả về bị mất. Có ít nhất hai kịch bản:

- **Kịch bản A:** segment đầu không đến receiver; receiver không thể ACK vùng byte đó. Sender retransmit và lần này segment đến.
- **Kịch bản B:** segment đầu đã đến receiver; ACK bị mất; sender retransmit do hết RTO. Receiver bỏ duplicate data và ACK lại.

Để phân biệt, cần quan sát phía nhận hoặc capture ở cả hai chiều trên các điểm phù hợp.

### 4.2. Dấu hiệu nếu capture được cả hai hướng tại receiver

| Quan sát ở phía receiver | Khả năng cao |
|---|---|
| Không thấy lần gửi đầu; sau đó thấy retransmission và ACK tiến lên | Segment dữ liệu ban đầu có thể đã mất trước điểm capture/receiver. |
| Thấy lần gửi đầu, gửi ACK; sau đó thấy cùng vùng byte đến lần nữa và ACK lại | ACK đầu tiên có thể đã mất trên đường về sender. |
| Thấy segment đầu và các segment sau nhưng ACK tích lũy đứng ở một sequence number; có SACK block phía sau | Có khoảng trống dữ liệu, nghiêng về mất segment hoặc đến sai thứ tự. |
| Thấy ACK tiến lên nhưng sender vẫn retransmit vùng đã được ACK | Có thể là retransmission spurious, capture không đồng bộ, ACK đến sender quá muộn hoặc trạng thái quan sát không đầy đủ. |

“Không thấy” một packet trong capture không tự động chứng minh packet bị mất trên mạng. Packet có thể không được capture do sai giao diện, filter, capture drop, offload hoặc do nó đi qua một đường khác.

### 4.3. Tín hiệu ở phía sender

Sender thường chỉ biết byte nào đã được xác nhận. Nếu ACK không đến, sender không thể trực tiếp biết receiver đã nhận dữ liệu hay chưa. Sender có thể suy luận mất dữ liệu từ duplicate ACK, SACK hoặc timeout, nhưng việc ACK bị mất và việc dữ liệu bị mất đều có thể khiến sender không thấy ACK tiến lên.

Đây là đặc tính quan trọng của giao thức: sender không thể phân biệt hoàn hảo mọi trường hợp chỉ dựa trên việc chưa nhận ACK. TCP ưu tiên phục hồi tin cậy; trong một số trường hợp, nó chấp nhận retransmission dư thừa để bảo đảm dữ liệu cuối cùng được xác nhận.

## 5. RTO, fast retransmit và delayed ACK

### 5.1. Retransmission Timeout (RTO)

RTO là bộ định thời cho dữ liệu chưa được xác nhận. TCP ước lượng RTT và độ biến thiên RTT để tính thời gian chờ phù hợp. Nếu không nhận được ACK tiến lên trước khi RTO hết hạn, sender có thể retransmit dữ liệu chưa được xác nhận.

RTO không chứng minh segment dữ liệu đã mất. RTO có thể xảy ra vì:

- Segment dữ liệu bị mất.
- ACK bị mất.
- ACK hoặc dữ liệu bị trễ lâu do hàng đợi, định tuyến hoặc tải mạng.
- Receiver hoặc sender bị chậm xử lý.
- Packet capture thiếu một phần luồng khiến người phân tích không thấy ACK đã đến.

TCP thường tăng thời gian chờ sau các lần timeout liên tiếp (exponential backoff) để tránh tiếp tục gây tải lên đường truyền đang có vấn đề. Cách tính RTO cụ thể phụ thuộc thuật toán và tiêu chuẩn TCP được triển khai.

### 5.2. Fast retransmit

Fast retransmit cổ điển dùng một chuỗi duplicate ACK làm dấu hiệu rằng receiver nhận được dữ liệu phía sau nhưng vẫn thiếu một vùng byte. Khi đạt ngưỡng thường dùng là ba duplicate ACK, sender có thể truyền lại segment bị nghi ngờ mất trước khi RTO hết hạn.

Mất ACK đơn lẻ thường không tạo ra chuỗi duplicate ACK tại sender vì duplicate ACK được gửi từ receiver về sender khi receiver nhận thêm dữ liệu ngoài thứ tự. Tuy nhiên, nếu có nhiều ACK hoặc dữ liệu bị mất/đảo thứ tự, cần đọc toàn bộ luồng thay vì áp dụng một quy tắc đơn giản.

Các thuật toán loss recovery mới hơn có thể dùng SACK, RACK hoặc thông tin thời gian để phát hiện mất dữ liệu. Vì vậy, “ba duplicate ACK” là mô hình kinh điển hữu ích để học, không phải quy tắc duy nhất của mọi TCP stack hiện đại.

### 5.3. Delayed ACK và ACK bị trễ

Receiver có thể trì hoãn một ACK ngắn để gộp xác nhận nhiều segment hoặc piggyback ACK lên dữ liệu chiều ngược lại. Delayed ACK không đồng nghĩa ACK bị mất.

Nếu người phân tích chỉ quan sát một khoảng im lặng ngắn sau khi dữ liệu đến, chưa đủ để kết luận ACK bị mất. Cần xét thời gian thực tế, quy tắc delayed ACK của hệ điều hành, dữ liệu chiều ngược lại và RTO của sender.

## 6. Tác động đến ứng dụng và hiệu năng

### 6.1. Mất segment dữ liệu

Khi segment dữ liệu mất, receiver không thể cung cấp luồng byte liên tục vượt qua khoảng trống. Ứng dụng đọc TCP stream có thể phải chờ cho đến khi vùng thiếu được retransmit. Nếu có nhiều segment phía sau đã đến, chúng có thể chiếm bộ đệm ngoài thứ tự.

Mất dữ liệu cũng có thể kích hoạt cơ chế congestion control. TCP thường giảm tốc độ gửi khi suy luận mạng đang tắc nghẽn, vì retransmission thêm tải có thể làm tình trạng xấu hơn.

### 6.2. Mất ACK

Mất ACK không làm receiver mất dữ liệu đã nhận. Ứng dụng receiver có thể đã đọc byte đó; sender chỉ chưa biết việc nhận đã hoàn tất. Nếu ACK sau đó tiến lên, kết nối tiếp tục bình thường. Nếu không có ACK thay thế, sender có thể retransmit dư thừa sau RTO.

Retransmission dư thừa tiêu thụ băng thông và có thể làm sender tạm thời giảm tốc độ tùy thuật toán phát hiện mất. Tuy nhiên, receiver loại bỏ byte trùng nên ứng dụng không nhận dữ liệu hai lần qua một TCP stream bình thường.

### 6.3. Mất ACK có thể làm giảm hiệu quả ACK clock

ACK giúp sender biết dữ liệu đã rời khỏi vùng chưa được xác nhận và điều chỉnh việc gửi tiếp. Nếu ACK bị mất hoặc bị trì hoãn, sender có thể nhận ít tín hiệu hơn để tiếp tục gửi, làm giảm hiệu quả của ACK clock. Tác động phụ thuộc số ACK mất, lượng dữ liệu đang bay, cửa sổ gửi và thuật toán congestion control.

Không nên đánh đồng mất ACK với mất dữ liệu về mặt receiver, nhưng cả hai đều có thể làm thông lượng quan sát ở sender giảm trong một số tình huống.

## 7. Chẩn đoán bằng Wireshark và tcpdump

### 7.1. Capture ở đâu?

Để phân biệt mất dữ liệu với mất ACK, vị trí capture rất quan trọng. Tốt nhất thu đồng thời ở sender và receiver, hoặc thu ở cả hai phía của đoạn mạng nghi ngờ. Đồng bộ thời gian giữa các máy giúp so sánh thời điểm, nhưng vẫn cần chú ý độ lệch đồng hồ và đường đi không đối xứng.

Nếu chỉ capture tại sender, bạn có thể thấy segment được gửi và retransmit nhưng không biết receiver đã nhận lần đầu hay chưa. Nếu chỉ capture tại receiver, bạn có thể thấy dữ liệu lặp và ACK được phát nhưng không biết ACK có đến sender hay không.

### 7.2. Các trường cần theo dõi

- **Sequence Number:** xác định vùng byte mà segment dữ liệu chiếm dụng.
- **TCP Segment Len:** số byte payload TCP trong segment.
- **Acknowledgment Number:** byte tiếp theo mà bên gửi ACK đang chờ từ peer.
- **SACK blocks:** các vùng byte ngoài thứ tự đã nhận, nếu SACK được thương lượng.
- **Time delta:** khoảng thời gian giữa lần gửi đầu, ACK và retransmission.
- **TCP analysis flags:** nhãn như retransmission, fast retransmission, duplicate ACK hoặc out-of-order do Wireshark suy luận.

### 7.3. Display filter hữu ích

```text
tcp.stream eq 0
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.ack_lost_segment
tcp.analysis.out_of_order
tcp.flags.ack == 1
```

Thay `0` bằng số stream thực tế. Tên filter và nhãn phân tích có thể khác theo phiên bản Wireshark. `tcp.analysis.ack_lost_segment` là một heuristic phân tích, không phải bằng chứng tuyệt đối rằng ACK đã mất trên mạng.

### 7.4. Quy trình kiểm tra một retransmission

1. Chọn đúng TCP stream và xác định chiều sender → receiver.
2. Ghi lại sequence number và payload length của segment được retransmit.
3. Tìm lần gửi đầu tiên có cùng vùng sequence number trong capture.
4. Kiểm tra receiver có nhận lần đầu hay không, nếu có capture phía receiver.
5. Quan sát ACK từ receiver: ACK có đứng ở byte đầu tiên còn thiếu, hay đã tiến qua vùng dữ liệu?
6. Nếu ACK ban đầu đã được phát, kiểm tra capture phía sender xem ACK có đến không.
7. Đo khoảng thời gian giữa lần gửi đầu và retransmission để xác định có khả năng là RTO hay fast retransmit.
8. Kiểm tra duplicate ACK, SACK, out-of-order, capture drops và offload của NIC.
9. Chỉ kết luận mất dữ liệu hoặc mất ACK khi có đủ bằng chứng ở các hướng liên quan.

### 7.5. Ví dụ đọc dấu hiệu

| Dấu hiệu trong capture | Diễn giải cần cân nhắc |
|---|---|
| Receiver nhận `Seq=1000`, sau đó ACK `1500`; sender không thấy ACK và retransmit `Seq=1000` sau RTO | Có thể ACK bị mất trên đường về. Xác minh bằng capture gần receiver và sender. |
| Receiver không thấy `Seq=1500`; thấy `Seq=2000`, gửi nhiều ACK `1500`; sau đó nhận retransmission `Seq=1500` | Có khả năng segment dữ liệu `1500–1999` bị mất hoặc đến trễ. |
| Sender nhận ACK tiến lên `2000` nhưng sau đó vẫn retransmit `Seq=1000` | Có thể retransmission spurious, capture không đầy đủ hoặc ACK đến sau khi timer/hành động retransmit đã kích hoạt. |
| Chỉ thấy một ACK trễ nhưng không có retransmission | Có thể delayed ACK, piggyback ACK hoặc độ trễ đường về; chưa đủ để kết luận mất ACK. |

## 8. Ví dụ thực hành với hai kịch bản

### 8.1. Kịch bản A: mất segment dữ liệu

Giả sử sender phát:

```text
Seq=4000, Len=400   (4000-4399)
Seq=4400, Len=400   (4400-4799)  <-- mất
Seq=4800, Len=400   (4800-5199)
```

Receiver nhận segment đầu và gửi `ACK=4400`. Khi segment thứ ba đến, receiver vẫn gửi `ACK=4400` vì vùng 4400–4799 còn thiếu. Sender nhận các duplicate ACK hoặc hết RTO, retransmit `Seq=4400, Len=400`. Khi nhận đủ vùng thiếu, receiver có thể ACK `5200`.

Điều cần chú ý: ACK dừng ở 4400 vì receiver chưa có byte 4400, không phải vì nó chưa nhận packet mang số thứ tự 2.

### 8.2. Kịch bản B: mất ACK

Sender phát `Seq=4000, Len=400`. Receiver nhận đủ byte 4000–4399 và gửi `ACK=4400`, nhưng ACK bị mất. Nếu không có dữ liệu tiếp theo để tạo ACK cumulative mới, sender có thể hết RTO và retransmit `Seq=4000, Len=400`.

Receiver thấy vùng 4000–4399 đã có nên không giao lại dữ liệu cho ứng dụng. Nó gửi lại `ACK=4400`. Sender nhận ACK này và đánh dấu vùng dữ liệu đã được xác nhận.

Điều cần chú ý: receiver đã nhận byte trước khi retransmission đến. Lần gửi lại chỉ giúp sender nhận được xác nhận, không bổ sung byte mới vào luồng ứng dụng.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có retransmission nghĩa là segment dữ liệu đầu tiên chắc chắn bị mất | ACK có thể bị mất hoặc bị trễ; sender có thể retransmit dù receiver đã có dữ liệu. |
| ACK không đến nghĩa là receiver chưa nhận dữ liệu | Receiver có thể đã nhận và xử lý byte; chỉ có ACK trên đường về bị mất. |
| Duplicate ACK luôn chứng minh mất segment | Dữ liệu có thể đến sai thứ tự; cần xét SACK, sequence range và capture ở nhiều điểm. |
| Mỗi ACK bị mất đều gây retransmission | ACK cumulative tiếp theo có thể xác nhận luôn các byte trước đó. |
| Receiver giao duplicate data cho ứng dụng hai lần | TCP loại bỏ dữ liệu trùng trong luồng và giữ tính duy nhất/thứ tự byte cho ứng dụng. |
| ACK thuần túy được một ACK khác xác nhận | ACK thuần túy thường không tiêu thụ sequence number và không được ACK riêng. |
| RTO chứng minh mạng đã mất packet | RTO cũng có thể do độ trễ cao, ACK bị mất hoặc sender/receiver xử lý chậm. |
| Một capture không thấy segment nghĩa là segment đã mất trên mạng | Có thể capture drop, sai giao diện, offload hoặc đường đi không được quan sát. |

## 10. Tự kiểm tra

**Tình huống 1:** Sender gửi `Seq=1000, Len=500`. Receiver nhận dữ liệu và gửi `ACK=1500`, nhưng ACK bị mất. Sender retransmit cùng vùng byte. Receiver cần làm gì?

**Gợi ý:** Receiver nhận diện vùng 1000–1499 là dữ liệu trùng, không giao lại cho ứng dụng và gửi lại ACK hiện tại `1500`.

**Tình huống 2:** Sender gửi ba segment liên tục; segment thứ hai bị mất nhưng segment thứ ba đến receiver. ACK tích lũy thường có giá trị nào nếu segment đầu đã được nhận?

**Gợi ý:** ACK dừng ở sequence number đầu tiên của vùng bị thiếu, tức sequence number của segment thứ hai.

**Tình huống 3:** Một ACK bị mất nhưng sender gửi tiếp dữ liệu và nhận được `ACK=3000`. Vì sao sender có thể không cần retransmit segment trước đó?

**Gợi ý:** ACK cumulative `3000` xác nhận mọi byte liên tục trước 3000, bao gồm vùng đã được ACK trong ACK bị mất.

**Tình huống 4:** Capture tại sender cho thấy retransmission sau RTO. Có thể kết luận segment đầu tiên đã bị mất không?

**Gợi ý:** Chưa thể. ACK có thể bị mất hoặc trễ. Cần capture tại receiver để xác định lần gửi đầu đã đến hay chưa và kiểm tra ACK có được phát/truyền về hay không.

**Tình huống 5:** Receiver gửi nhiều duplicate ACK cùng giá trị. Những khả năng nào cần được xem xét?

**Gợi ý:** Có thể một vùng dữ liệu bị mất, hoặc các segment đến sai thứ tự. Kiểm tra SACK block, sequence number, thời gian và capture ở hai đầu trước khi kết luận.

## Kết luận

Mất segment dữ liệu tạo ra khoảng trống byte ở receiver; ACK tích lũy dừng tại byte đầu tiên còn thiếu và sender cần phục hồi vùng đó. Mất ACK xảy ra sau khi dữ liệu có thể đã đến đầy đủ; sender chưa biết điều này và có thể retransmit khi không nhận được ACK thay thế trước RTO. Receiver loại bỏ dữ liệu trùng và ACK lại, giữ cho ứng dụng chỉ thấy luồng byte đúng thứ tự. Muốn phân biệt chính xác hai tình huống, hãy đối chiếu sequence number, ACK, SACK, thời gian retransmission và capture ở cả hai hướng thay vì suy luận chỉ từ một packet retransmission.
