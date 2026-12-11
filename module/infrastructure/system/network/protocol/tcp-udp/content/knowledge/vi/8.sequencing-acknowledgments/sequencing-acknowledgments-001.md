# Số thứ tự đếm byte thay vì đếm gói

TCP cung cấp cho ứng dụng một luồng byte có thứ tự. Để duy trì thứ tự đó khi dữ liệu bị chia thành nhiều segment, đến không đúng thứ tự hoặc phải truyền lại, TCP dùng **sequence number** và **acknowledgment number**. Hai trường này mô tả vị trí byte trong luồng dữ liệu, không đánh số từng packet hay từng lần gọi `send()`.

Đây là khác biệt cốt lõi khi đọc packet capture. Một segment có thể mang hàng trăm hoặc hàng nghìn byte; segment kế tiếp tiếp tục từ byte sau cùng. Nếu một segment bị mất, TCP có thể truyền lại đúng vùng byte đó. ACK thường xác nhận byte tiếp theo mà bên nhận đang chờ, vì vậy một ACK có thể xác nhận nhiều segment liên tiếp chỉ bằng một con số.

Sau bài học, bạn có thể:

- Giải thích sequence number biểu thị byte đầu tiên của dữ liệu trong TCP segment.
- Tính vùng sequence number mà một segment chiếm dụng dựa trên payload length.
- Giải thích vì sao SYN và FIN cũng tiêu thụ sequence number.
- Đọc cumulative ACK và xác định byte tiếp theo bên nhận đang chờ.
- Phân tích dữ liệu đến sai thứ tự, duplicate ACK và retransmission.
- Hiểu vì sao ranh giới packet không trùng với ranh giới thông điệp hoặc lần gọi `send()` của ứng dụng.

## 1. TCP truyền luồng byte

### 1.1. Ứng dụng nhìn thấy byte stream

TCP là giao thức hướng kết nối, cung cấp luồng byte đáng tin cậy và có thứ tự. Ứng dụng gửi một chuỗi byte; TCP có quyền chia chuỗi đó thành nhiều segment phù hợp với MSS, PMTU, cửa sổ gửi và điều kiện mạng.

Ví dụ, ứng dụng gọi `send()` ba lần:

```text
send("HELLO")
send("WORLD")
send("12345")
```

Ứng dụng phía nhận nhìn thấy chuỗi byte theo đúng thứ tự:

```text
HELLOWORLD12345
```

Nhưng TCP không cam kết mỗi lần `send()` tạo đúng một segment, cũng không cam kết mỗi lần `recv()` trả về dữ liệu của đúng một lần `send()`. TCP có thể gộp dữ liệu của nhiều lần ghi, chia một lần ghi thành nhiều segment hoặc trả về một phần dữ liệu tùy thời điểm và bộ đệm.

Vì vậy, nếu ứng dụng cần ranh giới thông điệp, ứng dụng phải tự định nghĩa framing, chẳng hạn trường độ dài, delimiter hoặc định dạng cố định. Sequence number giúp TCP khôi phục thứ tự byte; nó không đánh dấu ranh giới message của ứng dụng.

### 1.2. Packet, segment và byte stream là các khái niệm khác nhau

Trong một đường truyền thông thường:

1. Ứng dụng tạo dữ liệu byte.
2. TCP chọn một phần byte để đặt vào TCP segment.
3. IP đóng gói segment vào IP packet.
4. Ethernet hoặc công nghệ liên kết khác đóng gói packet vào frame để truyền trên một chặng.

Một TCP segment thường nằm trong một IP packet, nhưng cách capture hiển thị có thể chịu ảnh hưởng của phân mảnh IP, tunnel và offload của NIC. Dù nhìn ở lớp nào, sequence number TCP vẫn chỉ vị trí byte trong luồng TCP.

Không có trường “packet number” trong TCP header để đánh số mỗi segment theo thứ tự 1, 2, 3. TCP dùng số thứ tự byte để xác định vùng dữ liệu và phát hiện phần còn thiếu.

## 2. Sequence number đánh số byte

### 2.1. Sequence number chỉ byte đầu tiên của payload

Trường **Sequence Number** trong TCP header dài 32 bit. Khi một segment mang dữ liệu, giá trị này xác định số thứ tự của byte đầu tiên trong phần dữ liệu TCP của segment đó.

Giả sử một kết nối đã đồng bộ và byte stream đang có sequence number như sau:

```text
Segment A: Seq=1000, Len=500
Segment B: Seq=1500, Len=300
Segment C: Seq=1800, Len=200
```

Diễn giải:

- Segment A mang các byte có số thứ tự từ 1000 đến 1499.
- Segment B mang các byte từ 1500 đến 1799.
- Segment C mang các byte từ 1800 đến 1999.

Segment B bắt đầu tại 1500 vì segment A đã chiếm 500 byte bắt đầu từ 1000. Segment C bắt đầu tại 1800 vì segment B kết thúc ở byte 1799.

Quy tắc tính đơn giản:

\[
Seq_{next} = Seq_{current} + PayloadLength
\]

Đối với segment chỉ mang dữ liệu, sequence number kế tiếp bằng sequence number hiện tại cộng số byte payload. Khi xét toàn bộ TCP control flags, cần cộng thêm một đơn vị nếu segment có SYN hoặc FIN vì mỗi cờ này tiêu thụ một vị trí trong sequence space.

### 2.2. Một segment có thể mang nhiều byte

Sequence number không tăng một đơn vị sau mỗi packet. Nó tăng theo số byte dữ liệu được tiêu thụ trong luồng.

Ví dụ:

| Segment | Sequence number | Payload length | Byte được mang | Sequence kế tiếp |
|---|---:|---:|---|---:|
| A | 10.000 | 1.000 | 10.000–10.999 | 11.000 |
| B | 11.000 | 1.000 | 11.000–11.999 | 12.000 |
| C | 12.000 | 400 | 12.000–12.399 | 12.400 |

Chỉ có ba segment trong ví dụ, nhưng TCP đã đánh số 2.400 byte dữ liệu. Nếu segment B bị mất, TCP không cần “đợi packet số 2”; nó cần phục hồi vùng byte 11.000–11.999.

### 2.3. Sequence number có độ rộng 32 bit

TCP dùng không gian sequence number 32 bit, từ `0` đến `2^32 - 1`. Sau giá trị lớn nhất, số thứ tự quay vòng về 0 theo phép toán modulo `2^32`.

Do đó, khi tính vùng byte gần điểm quay vòng, không thể dùng phép cộng số nguyên không giới hạn mà bỏ qua modulo. Ví dụ, nếu sequence number bắt đầu gần `0xFFFFFFFF`, segment tiếp theo có thể tiếp tục ở một giá trị nhỏ sau khi quay vòng.

TCP stack dùng phép so sánh sequence number theo quy tắc modulo và giới hạn cửa sổ để phân biệt dữ liệu mới với dữ liệu cũ. Ứng dụng không cần tự xử lý phép quay vòng này khi dùng socket thông thường; nó là chi tiết của TCP protocol.

## 3. ISN và sequence number trong bắt tay TCP

### 3.1. Initial Sequence Number

Khi mở một kết nối TCP, mỗi đầu chọn một **Initial Sequence Number (ISN)** riêng. ISN là điểm bắt đầu của sequence space cho chiều dữ liệu do đầu đó gửi.

Giả sử:

- Client chọn ISN là 1000.
- Server chọn ISN là 7000.

Trong three-way handshake:

```text
Client                                             Server
  |                                                  |
  |---- SYN, Seq=1000 ------------------------------->|
  |                                                  |
  |<--- SYN+ACK, Seq=7000, Ack=1001 -----------------|
  |                                                  |
  |---- ACK, Seq=1001, Ack=7001 --------------------->|
  |                                                  |
  |<=========== kết nối đã thiết lập ===============>|
```

SYN tiêu thụ một sequence number dù không mang payload ứng dụng. Vì thế, sau khi client gửi SYN với `Seq=1000`, byte dữ liệu đầu tiên từ client thường bắt đầu ở sequence number `1001`. Tương tự, server xác nhận SYN của client bằng `Ack=1001` và byte dữ liệu đầu tiên từ server bắt đầu ở `7001`.

### 3.2. Vì sao mỗi chiều có sequence space riêng?

TCP là full-duplex. Client và server gửi dữ liệu độc lập nên mỗi hướng có sequence number riêng:

- Client → Server: sequence number do client chọn và tăng theo byte client gửi.
- Server → Client: sequence number do server chọn và tăng theo byte server gửi.

ACK trong một chiều xác nhận dữ liệu nhận từ chiều ngược lại. Ví dụ, `Ack=1501` trong segment server → client xác nhận rằng server đã nhận liên tục mọi byte từ client cho đến byte 1500 và đang chờ byte 1501.

Không nên so sánh sequence number của hai hướng như thể chúng nằm trong cùng một bộ đếm. ISN của hai đầu được chọn độc lập.

### 3.3. ISN không nhất thiết bắt đầu từ 0

ISN thường không bằng 0. Hệ điều hành chọn ISN theo cơ chế nhằm giảm khả năng nhầm segment cũ từ kết nối trước với segment của kết nối mới và hạn chế một số kiểu giả mạo sequence number. Giá trị có thể thay đổi giữa các kết nối và phụ thuộc TCP stack.

Khi đọc Wireshark, có thể thấy sequence number tương đối bắt đầu từ 0 hoặc 1 nếu bật chế độ relative sequence number. Đây là cách Wireshark trình bày để dễ đọc; giá trị trên dây là số 32 bit thực tế được mang trong header.

## 4. SYN và FIN cũng tiêu thụ sequence number

### 4.1. SYN chiếm một vị trí

SYN dùng để đồng bộ sequence number ban đầu. Dù SYN thường không mang dữ liệu ứng dụng, nó tiêu thụ một sequence number.

Nếu client gửi `SYN, Seq=5000`, server phản hồi `Ack=5001`. Byte dữ liệu đầu tiên của client, nếu gửi sau handshake, bắt đầu từ `5001`.

### 4.2. FIN cũng chiếm một vị trí

FIN báo kết thúc chiều gửi và cũng tiêu thụ một sequence number. Giả sử một kết nối có byte dữ liệu cuối cùng là 8999. Nếu bên gửi đã truyền 9.000 byte bắt đầu từ sequence number 0 theo ví dụ đơn giản, sequence number kế tiếp là 9000. FIN được gửi với `Seq=9000`, và peer xác nhận bằng `Ack=9001`.

FIN không mang byte payload ứng dụng, nhưng nó chiếm một vị trí trong sequence space để receiver có thể xác nhận việc kết thúc luồng một cách tin cậy.

### 4.3. Công thức tính sequence space đã sử dụng

Với một segment bất kỳ, sequence space tiêu thụ có thể tính như sau:

\[
Consumed = PayloadLength + SYN + FIN
\]

Trong công thức này, `SYN` bằng 1 nếu cờ SYN được đặt, ngược lại bằng 0; `FIN` cũng tương tự. RST, ACK, PSH và URG không tự tiêu thụ sequence number.

Ví dụ:

| Segment | Seq | SYN | FIN | Payload | Sequence space tiêu thụ | Seq kế tiếp |
|---|---:|---:|---:|---:|---:|---:|
| SYN | 1000 | 1 | 0 | 0 | 1 | 1001 |
| Data | 1001 | 0 | 0 | 500 | 500 | 1501 |
| Data + FIN | 1501 | 0 | 1 | 200 | 201 | 1702 |

Ví dụ cuối cho thấy FIN được đặt sau 200 byte dữ liệu trong cùng sequence space. ACK tương ứng cần xác nhận đến sequence number tiếp theo là 1702.

## 5. ACK xác nhận byte kế tiếp cần nhận

### 5.1. Cumulative acknowledgment

Trường **Acknowledgment Number** dài 32 bit. Khi cờ ACK được bật, giá trị này thường biểu thị **sequence number của byte tiếp theo mà bên nhận mong đợi**. Nói cách khác, ACK xác nhận liên tục tất cả byte đứng trước giá trị đó trong sequence space.

Ví dụ, server gửi `Ack=2500` cho client. Điều đó có nghĩa server đã nhận liên tục dữ liệu đến byte 2499 và đang chờ byte 2500 tiếp theo.

ACK là cumulative: một ACK tiến lên có thể xác nhận nhiều byte hoặc nhiều segment trước đó. Nó không phải mã số của packet cuối cùng nhận được.

### 5.2. Ví dụ ACK theo từng segment

Giả sử client gửi ba segment liên tục:

```text
Client -> Server
  Seq=1000, Len=500   (byte 1000-1499)
  Seq=1500, Len=500   (byte 1500-1999)
  Seq=2000, Len=300   (byte 2000-2299)
```

Nếu server nhận đủ và đúng thứ tự, ACK có thể tiến như sau:

| Dữ liệu đã nhận liên tục | ACK tiếp theo |
|---|---:|
| Đến byte 1499 | 1500 |
| Đến byte 1999 | 2000 |
| Đến byte 2299 | 2300 |

Server có thể gửi một ACK cho mỗi segment, hoặc gộp việc xác nhận tùy thuật toán delayed ACK và điều kiện mạng. Vì thế không phải cứ ba segment thì chắc chắn có đúng ba packet ACK.

### 5.3. ACK có thể được piggyback

Vì TCP truyền hai chiều, một segment đang mang dữ liệu từ server đến client cũng có thể mang ACK xác nhận dữ liệu client đã gửi. Cách này gọi là **piggyback ACK**.

Ví dụ, client gửi request; server gửi response và đồng thời đặt ACK để xác nhận byte request đã nhận. Nhờ đó, server không nhất thiết phải gửi một segment ACK riêng cho mọi dữ liệu nhận được.

ACK có thể được gửi riêng khi không có dữ liệu ngược chiều cần truyền, hoặc được gộp với dữ liệu chiều ngược lại. Điều này làm số packet ACK quan sát được không nhất thiết bằng số segment dữ liệu.

## 6. Khi dữ liệu đến sai thứ tự

### 6.1. Receiver giữ dữ liệu ngoài thứ tự

IP có thể chuyển packet qua các tuyến khác nhau hoặc chịu thời gian xử lý khác nhau, khiến TCP segment đến đích không đúng thứ tự gửi. TCP receiver có thể lưu các byte đến sau vào buffer ngoài thứ tự trong khi chờ vùng byte còn thiếu.

Giả sử client gửi:

```text
Seq=1000, Len=500  -> byte 1000-1499
Seq=1500, Len=500  -> byte 1500-1999
Seq=2000, Len=500  -> byte 2000-2499
```

Nhưng segment thứ hai bị mất; receiver nhận segment thứ nhất và thứ ba. Receiver đã có byte 1000–1499 và 2000–2499, nhưng vẫn thiếu byte 1500–1999. Vì vậy, ACK tích lũy tiếp tục là `1500`.

### 6.2. Duplicate ACK

Nếu receiver tiếp tục nhận segment có sequence number lớn hơn byte đang chờ, nó có thể gửi lại ACK với cùng giá trị. ACK lặp này thường được gọi là **duplicate ACK**.

Ví dụ:

```text
Client -> Server: Seq=1000, Len=500
Server -> Client: Ack=1500

Client -> Server: Seq=2000, Len=500   (vùng 1500-1999 chưa đến)
Server -> Client: Ack=1500            (duplicate ACK)

Client -> Server: Seq=2500, Len=500
Server -> Client: Ack=1500            (duplicate ACK tiếp theo)
```

Duplicate ACK cho sender biết receiver vẫn đang chờ cùng một byte đầu tiên. Đây có thể là dấu hiệu mất segment hoặc đến sai thứ tự; không phải mọi duplicate ACK đều chứng minh packet đã mất vì segment có thể chỉ bị đảo thứ tự.

### 6.3. Khi vùng bị thiếu đến nơi

Khi receiver cuối cùng nhận được byte 1500–1999, nó có thể ghép vùng đó với dữ liệu ngoài thứ tự đã lưu. Nếu đã có liên tục byte đến 2499, ACK tích lũy có thể nhảy thẳng lên `2500`.

Điểm quan trọng là ACK xác nhận byte liên tục từ đầu vùng chưa được xác nhận. Khi khoảng trống được lấp đầy, một ACK mới có thể xác nhận nhiều segment đã đến trước đó.

### 6.4. SACK bổ sung thông tin ngoài thứ tự

Nếu hai đầu đã thương lượng SACK, receiver có thể gửi các SACK block để chỉ ra vùng byte ngoài thứ tự đã nhận. Trong ví dụ trên, ACK tích lũy vẫn là `1500`, nhưng SACK có thể báo vùng `2000–2499` đã đến.

SACK giúp sender xác định chính xác vùng còn thiếu và tránh truyền lại không cần thiết các vùng đã được receiver lưu. Tuy nhiên, ACK tích lũy vẫn là mốc byte tiếp theo đang chờ; SACK không thay thế ý nghĩa đó.

## 7. Retransmission dùng lại sequence number của byte

### 7.1. Truyền lại vùng byte bị mất

Nếu sender nhận đủ tín hiệu mất dữ liệu hoặc hết thời gian chờ ACK, TCP có thể truyền lại dữ liệu. Segment truyền lại mang sequence number tương ứng với vùng byte cần phục hồi.

Ví dụ, segment ban đầu `Seq=1500, Len=500` bị mất. Khi truyền lại, sender có thể gửi lại vùng `1500–1999`. Nó không cấp một sequence number mới cho bản sao, vì đây vẫn là cùng các byte trong luồng.

Đó là lý do packet capture có thể hiển thị hai segment có cùng sequence number và payload length. Một segment là lần gửi ban đầu, segment kia là retransmission.

### 7.2. Retransmission timeout và fast retransmit

TCP có nhiều cách phát hiện mất dữ liệu:

- **Retransmission Timeout (RTO):** nếu ACK không đến trong khoảng thời gian được tính toán, sender truyền lại dữ liệu chưa được xác nhận.
- **Fast retransmit:** nhiều duplicate ACK liên tiếp có thể gợi ý một vùng bị mất; sender có thể truyền lại trước khi RTO hết hạn.
- **SACK-based recovery:** khi có SACK, sender dùng thông tin block đã nhận để xác định vùng thiếu và lập kế hoạch truyền lại hiệu quả hơn.

Chi tiết thuật toán phụ thuộc TCP congestion control và loss recovery được triển khai. Không nên chỉ nhìn một duplicate ACK rồi kết luận chắc chắn có retransmission; cần xem sequence range, ACK tiếp theo và thời gian giữa các packet.

### 7.3. ACK sau retransmission

Khi receiver nhận lại đúng vùng byte bị thiếu, ACK tích lũy có thể tiến qua cả vùng đó và các byte ngoài thứ tự đã lưu trước đó.

Ví dụ, receiver đã có byte 2000–2499 nhưng còn thiếu 1500–1999. Khi retransmission của vùng 1500–1999 đến, ACK có thể nhảy từ 1500 lên 2500. Một ACK duy nhất đã xác nhận 1.000 byte liên tục, dù dữ liệu đến trong nhiều segment và nhiều thời điểm.

## 8. Sequence number, ACK và kích thước dữ liệu

### 8.1. MSS không phải số packet

MSS là lượng dữ liệu TCP tối đa mà peer quảng bá có thể nhận trong một segment theo điều kiện cơ bản. Sender còn phải xét PMTU, IP/TCP options và các giới hạn khác. Một ứng dụng gửi một buffer 10.000 byte có thể được TCP chia thành nhiều segment, thường có payload không vượt MSS hiệu dụng.

Ví dụ, nếu MSS là 1460 byte, một luồng 4.000 byte có thể được chia thành các segment payload 1460, 1460 và 1080 byte. Sequence number sẽ tăng theo lượng payload:

| Segment | Payload | Sequence number |
|---|---:|---:|
| 1 | 1460 | 10000 |
| 2 | 1460 | 11460 |
| 3 | 1080 | 12920 |

Đây là ví dụ chia dữ liệu minh họa; cách phân đoạn thực tế còn phụ thuộc MSS/PMTU, congestion window, receive window, delayed ACK, offload và lịch gửi.

### 8.2. Packet capture có thể hiển thị segment lớn bất thường

Các tính năng offload như TSO (TCP Segmentation Offload) ở phía gửi hoặc GRO/LRO ở phía nhận có thể khiến packet capture trên host hiển thị một đơn vị dữ liệu lớn hơn segment thực sự xuất hiện trên dây. NIC hoặc kernel có thể thực hiện chia/gộp ở thời điểm khác với điểm capture.

Khi phân tích sequence number và payload length, cần biết capture được lấy ở đâu. Nếu nghi ngờ offload làm kết quả khó đọc, có thể capture tại thiết bị mạng bên ngoài hoặc kiểm tra trạng thái offload của NIC trong môi trường kiểm thử.

### 8.3. ACK không phải xác nhận ứng dụng đã xử lý dữ liệu

ACK TCP cho biết TCP receiver đã nhận liên tục byte tương ứng vào ngăn xếp/buffer theo quy tắc TCP. Nó không chứng minh ứng dụng đích đã đọc, ghi xuống đĩa hoặc xử lý nghiệp vụ thành công.

Nếu ứng dụng cần xác nhận xử lý ở tầng nghiệp vụ, nó phải gửi response hoặc acknowledgment riêng ở tầng ứng dụng. Không nên dùng ACK TCP thay cho xác nhận giao dịch hoặc xác nhận lưu trữ bền vững.

## 9. Đọc sequence và ACK trong Wireshark

### 9.1. Các trường cần quan sát

Chọn một TCP segment trong Wireshark và xem các trường:

- **Sequence Number:** byte đầu tiên của payload trong segment; nếu segment có SYN/FIN, cờ đó cũng tiêu thụ sequence space.
- **Acknowledgment Number:** byte tiếp theo mà bên gửi ACK đang mong đợi từ peer, khi cờ ACK được bật.
- **TCP Segment Len:** số byte payload TCP được giải mã trong segment.
- **Next Sequence Number:** sequence number sau khi tính payload và SYN/FIN.
- **Duplicate ACK / Retransmission / Out-of-Order:** nhãn phân tích do Wireshark suy ra từ các packet quan sát được.

Wireshark thường bật relative sequence number để dễ đọc. Có thể tắt trong TCP protocol preferences nếu cần xem giá trị 32 bit trên dây. Nhãn retransmission hoặc out-of-order là phân tích heuristic dựa trên capture; capture thiếu packet hoặc đặt sai điểm quan sát có thể khiến nhãn không phản ánh chính xác nguyên nhân mạng.

### 9.2. Display filter hữu ích

```text
tcp
tcp.stream eq 0
tcp.seq == 1000
tcp.ack == 1500
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
```

Thay số stream và sequence/ACK bằng giá trị thực tế. Tên trường hoặc khả năng phân tích có thể thay đổi theo phiên bản Wireshark.

### 9.3. Quy trình phân tích một khoảng trống dữ liệu

1. Chọn đúng TCP stream để chỉ xem một kết nối.
2. Xác định hướng gửi và sequence number đầu tiên của dữ liệu.
3. Ghi lại payload length của các segment liên tiếp.
4. Tìm khoảng sequence number bị thiếu hoặc segment có cùng vùng byte được gửi lại.
5. Xem ACK có giữ nguyên ở byte đầu tiên còn thiếu hay không.
6. Nếu SACK được dùng, đọc các block để biết vùng ngoài thứ tự đã đến.
7. Kiểm tra thời gian retransmission, RTO/duplicate ACK và các packet bị capture thiếu.
8. So sánh capture ở hai đầu nếu cần xác định packet mất trên đường đi hay chỉ mất tại điểm capture.

Không nên suy luận mất packet chỉ từ việc sequence number không liên tục trong một capture đơn lẻ. Packet có thể chưa được capture, đã được gộp/tách bởi offload, hoặc được quan sát trên một giao diện không thấy mọi đường đi.

## 10. Ví dụ tổng hợp

Giả sử client có ISN 5000 và gửi 1.200 byte dữ liệu sau handshake. Server có ISN 9000. Phân đoạn được minh họa như sau:

```text
Client -> Server
  SYN       Seq=5000
  Data #1   Seq=5001, Len=500     bytes 5001-5500
  Data #2   Seq=5501, Len=500     bytes 5501-6000
  Data #3   Seq=6001, Len=200     bytes 6001-6200

Server -> Client
  SYN+ACK   Seq=9000, Ack=5001
  ACK       Seq=9001, Ack=5501
  ACK       Seq=9001, Ack=6201
```

Giả sử Data #2 bị mất nhưng Data #3 đến được server. Server có thể tiếp tục gửi `Ack=5501` vì byte tiếp theo đang chờ là 5501; nếu SACK đã được thương lượng, server có thể báo thêm vùng 6001–6200 đã nhận. Khi Data #2 được truyền lại, server có thể ghép dữ liệu và ACK tiến đến 6201.

Sau đó server gửi 300 byte response bắt đầu ở sequence 9001. Byte cuối cùng là 9300, nên ACK từ client cho chiều server → client có thể là `Ack=9301` sau khi nhận liên tục toàn bộ response.

Các con số trong ví dụ giả định không có dữ liệu khác và chưa tính FIN. Khi server kết thúc chiều gửi, FIN có thể dùng `Seq=9301`; client xác nhận bằng `Ack=9302`. Ví dụ này cho thấy sequence number tăng theo byte payload, còn SYN và FIN mỗi cờ tiêu thụ thêm một vị trí.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Sequence number là số thứ tự packet | Nó xác định vị trí byte đầu tiên trong TCP stream, không đếm packet. |
| Mỗi lần `send()` tạo một TCP segment | TCP có thể chia hoặc gộp dữ liệu; ranh giới lời gọi API không được bảo toàn. |
| ACK=2000 nghĩa là đã nhận packet số 2000 | ACK=2000 nghĩa là đang chờ byte có sequence number 2000; mọi byte trước đó đã được xác nhận liên tục. |
| Segment dài 500 byte làm sequence tăng 1 | Sequence space tăng 500 cho payload, cộng thêm 1 nếu segment có SYN hoặc FIN. |
| SYN và FIN không ảnh hưởng sequence number vì không mang payload | Mỗi cờ SYN/FIN tiêu thụ một sequence number. |
| Duplicate ACK luôn chứng minh packet bị mất | Nó có thể do mất dữ liệu hoặc do dữ liệu đến sai thứ tự; cần xem thêm SACK và packet tiếp theo. |
| Retransmission nhận sequence number mới | Retransmission dùng lại sequence number của vùng byte được gửi lại. |
| ACK TCP nghĩa là ứng dụng đã xử lý dữ liệu | ACK xác nhận TCP receiver đã nhận byte; ứng dụng có thể chưa đọc hoặc xử lý chúng. |
| Wireshark hiển thị sequence bắt đầu từ 0 nghĩa là packet trên dây có Seq=0 | Có thể Wireshark đang hiển thị relative sequence number; cần kiểm tra tùy chọn giải mã. |

## 12. Tự kiểm tra

**Tình huống 1:** Một segment có `Seq=3000` và payload dài 700 byte. Segment kế tiếp theo đúng thứ tự sẽ bắt đầu ở sequence number nào?

**Gợi ý:** Segment chiếm byte 3000–3699. Sequence number tiếp theo là `3000 + 700 = 3700`.

**Tình huống 2:** Server gửi `Ack=8001`. Điều đó có nghĩa gì?

**Gợi ý:** Server đã nhận liên tục các byte đến 8000 từ peer và đang chờ byte 8001. ACK không phải số thứ tự packet.

**Tình huống 3:** Client gửi SYN với `Seq=12000`. Byte dữ liệu đầu tiên sau handshake có sequence number nào?

**Gợi ý:** SYN tiêu thụ một sequence number nên byte đầu tiên thường bắt đầu tại 12001.

**Tình huống 4:** Receiver nhận `Seq=5000, Len=400`, sau đó nhận `Seq=4800, Len=200`. Nếu vùng byte trước đó chưa được xác nhận và hai vùng liền kề, ACK tích lũy có thể tiến đến đâu?

**Gợi ý:** Segment thứ hai lấp vùng 4800–4999, còn segment đầu chứa 5000–5399. Khi cả hai đã có liên tục, ACK có thể tiến đến 5400.

**Tình huống 5:** Wireshark cho thấy hai segment có cùng `Seq=10000` và cùng payload length. Đây có thể là hiện tượng gì?

**Gợi ý:** Có thể là retransmission của cùng vùng byte. Kiểm tra thời gian giữa hai lần gửi, ACK, duplicate ACK và nhãn phân tích của Wireshark.

## Kết luận

TCP đánh số byte trong luồng dữ liệu thay vì đánh số packet. Sequence number của một segment xác định byte đầu tiên; payload length quyết định vùng byte mà segment chiếm dụng. SYN và FIN mỗi cờ tiêu thụ một sequence number. ACK tích lũy chỉ ra byte tiếp theo mà receiver đang chờ, vì vậy một ACK có thể xác nhận nhiều segment liên tiếp. Khi dữ liệu mất hoặc đến sai thứ tự, duplicate ACK, SACK và retransmission giúp TCP khôi phục đúng vùng byte. Nắm được cách đếm này là nền tảng để đọc TCP stream và chẩn đoán mất gói, đảo thứ tự hoặc truyền lại bằng Wireshark.
