# ACK tích lũy và byte tiếp theo được mong đợi

TCP cung cấp cho ứng dụng một luồng byte có thứ tự. Để giữ đúng thứ tự đó khi dữ liệu được chia thành nhiều segment và truyền qua mạng, TCP đánh số từng byte trong luồng. Bên nhận gửi ACK để cho bên gửi biết byte tiếp theo mà nó đang mong đợi. Cách xác nhận này được gọi là **ACK tích lũy (cumulative acknowledgment)**.

Ví dụ, nếu bên nhận đã nhận liên tục mọi byte từ số thứ tự 1001 đến 1500, ACK tiếp theo thường mang giá trị 1501. Con số 1501 không phải số hiệu của segment; nó chỉ ra byte tiếp theo cần nhận. Nếu một đoạn dữ liệu bị thiếu nhưng các byte phía sau đã đến, ACK tích lũy vẫn giữ nguyên tại vị trí còn thiếu.

Trong module NETWORK_PROTOCOL_TCP_UDP, hiểu ACK tích lũy giúp giải thích cách TCP phát hiện mất dữ liệu, truyền lại segment, xử lý dữ liệu đến sai thứ tự và duy trì luồng byte tin cậy. Sau bài học, bạn có thể đọc sequence number và acknowledgment number, tính byte được xác nhận, nhận biết duplicate ACK, giải thích SACK và phân tích dấu vết gói tin.

## 1. TCP đánh số byte, không đánh số segment

Mỗi chiều truyền của một kết nối TCP có không gian sequence number 32 bit riêng. Khi bắt tay, hai đầu chọn số thứ tự ban đầu (Initial Sequence Number, ISN). Số này không nhất thiết bắt đầu từ 0 hoặc 1; nó được chọn theo cơ chế của hệ điều hành và có thể khác nhau giữa các kết nối.

SYN tiêu thụ một vị trí sequence number. Vì vậy, nếu máy khách gửi SYN với sequence number là 1000, byte dữ liệu đầu tiên của nó thường bắt đầu tại 1001. Máy chủ cũng có ISN riêng cho chiều gửi của máy chủ.

TCP header có hai trường cần phân biệt:

- **Sequence Number:** số thứ tự của byte dữ liệu đầu tiên trong segment theo chiều gửi. Với segment SYN hoặc FIN, cờ điều khiển cũng tiêu thụ một vị trí sequence number.
- **Acknowledgment Number:** khi cờ ACK được bật, trường này cho biết byte tiếp theo mà bên gửi ACK đang mong đợi từ phía kia. Nói cách khác, mọi byte trước số này trong luồng liên tục đã được xác nhận.

Một segment có thể mang dữ liệu và ACK cùng lúc. Vì TCP song công, mỗi đầu vừa gửi sequence number cho chiều của mình, vừa gửi acknowledgment number xác nhận chiều ngược lại.

~~~text
Chiều A -> B: Sequence Number đánh số byte A gửi
Chiều B -> A: Acknowledgment Number của B xác nhận byte A gửi

A gửi: Seq = 1001, Len = 500
       byte 1001 đến 1500

B trả: Ack = 1501
       "Byte tiếp theo tôi mong đợi là 1501"
~~~

Không nên hiểu ACK 1501 là xác nhận một packet cụ thể. Một ACK có thể xác nhận nhiều segment đã đến liên tục, và một segment dữ liệu có thể được xác nhận bởi ACK đến sau đó.

## 2. Tính byte tiếp theo được mong đợi

Với một segment dữ liệu thông thường, nếu segment bắt đầu tại sequence number S và mang L byte dữ liệu, byte tiếp theo sau segment là:

~~~text
Byte tiếp theo = S + L
~~~

Ví dụ:

| Segment | Sequence Number | Độ dài dữ liệu | Khoảng byte được mang | ACK tích lũy sau khi nhận liên tục |
|---|---:|---:|---|---:|
| 1 | 1001 | 500 | 1001–1500 | 1501 |
| 2 | 1501 | 500 | 1501–2000 | 2001 |
| 3 | 2001 | 300 | 2001–2300 | 2301 |

Giả sử bên nhận đã có dữ liệu liên tục đến byte 1500. Khi nhận segment thứ hai đầy đủ, ACK tiến lên 2001. Khi nhận segment thứ ba đầy đủ, ACK tiến lên 2301.

Nếu segment không mang dữ liệu nhưng có SYN hoặc FIN, cờ điều khiển đó tiêu thụ một vị trí sequence number. Do đó:

- SYN có sequence number S được xác nhận bằng ACK S+1.
- FIN có sequence number S được xác nhận bằng ACK S+1.
- Segment không mang dữ liệu và không có SYN/FIN không làm tăng sequence number chỉ vì nó được gửi.

Sequence number là số nguyên 32 bit và quay vòng theo modulo 2^32. Khi phân tích một kết nối dài, không thể so sánh các số sequence như số nguyên thông thường qua điểm wraparound; TCP dùng phép so sánh số thứ tự theo khoảng cách trong không gian tuần hoàn.

## 3. ACK tích lũy xác nhận một dải byte liên tục

ACK tích lũy cho biết toàn bộ byte trước acknowledgment number đã được nhận theo thứ tự liên tục. Đây là điểm cốt lõi giúp TCP giao luồng byte đúng thứ tự cho ứng dụng.

Giả sử máy gửi truyền ba segment:

~~~text
Segment A: Seq 1001, Len 500  -> byte 1001–1500
Segment B: Seq 1501, Len 500  -> byte 1501–2000
Segment C: Seq 2001, Len 500  -> byte 2001–2500
~~~

Nếu cả ba segment đến theo đúng thứ tự, bên nhận có thể xác nhận tích lũy đến byte cuối cùng:

~~~text
ACK = 2501
~~~

ACK 2501 có nghĩa bên nhận đã có đầy đủ byte từ trước đó đến 2500 và đang chờ byte 2501. Nó không có nghĩa bên nhận chỉ vừa xử lý segment C; ACK này bao gồm cả dải dữ liệu liên tục trước đó.

ACK tích lũy có lợi vì bên gửi không cần nhận một ACK riêng cho từng segment. Một ACK tiến lên có thể xác nhận nhiều segment cùng lúc, giảm lượng gói điều khiển và giúp bên gửi biết phạm vi dữ liệu đã được nhận.

ACK cũng có thể được ghép cùng dữ liệu theo chiều ngược lại. Ví dụ, máy chủ đang gửi response có thể đặt acknowledgment number trong segment dữ liệu của nó thay vì luôn phát một ACK-only segment riêng. Cách này thường được gọi là piggybacking.

## 4. Điều gì xảy ra khi dữ liệu đến sai thứ tự?

TCP có thể nhận segment theo thứ tự khác với thứ tự gửi vì các gói đi qua đường mạng khác nhau hoặc bị trì hoãn. Bên nhận có thể lưu dữ liệu đến sớm vào bộ đệm ngoài thứ tự, nhưng luồng byte giao cho ứng dụng vẫn phải liên tục.

Giả sử segment B bị mất, nhưng segment C đến được:

~~~text
Máy gửi                                      Máy nhận
  |                                             |
  | Seq 1001, Len 500                           |
  |-------------------------------------------->|
  |                                             | nhận byte 1001–1500
  | ACK 1501                                    |
  |<--------------------------------------------|
  |                                             |
  | Seq 1501, Len 500 (bị mất)                  |
  |-------------------- X                       |
  |                                             |
  | Seq 2001, Len 500                           |
  |-------------------------------------------->|
  |                                             | dữ liệu đến ngoài thứ tự
  | ACK 1501 (duplicate ACK)                    |
  |<--------------------------------------------|
~~~

Máy nhận vẫn đang thiếu byte 1501. Vì thế, ACK tích lũy tiếp tục là 1501 dù byte 2001–2500 đã đến. Nếu các segment phía sau tiếp tục đến, máy nhận có thể gửi thêm các ACK mang cùng giá trị 1501.

Khi segment chứa byte 1501–2000 được truyền lại và nhận thành công, khoảng trống được lấp. Nếu dữ liệu phía sau đã được giữ trong bộ đệm, ACK có thể nhảy thẳng lên 2501:

~~~text
Máy gửi truyền lại: Seq 1501, Len 500
Máy nhận có liên tục byte 1001–2500
ACK mới: 2501
~~~

Đây là lý do ACK tích lũy có thể không thay đổi trong một khoảng thời gian rồi tăng nhiều byte cùng lúc khi lỗ hổng được lấp đầy.

## 5. Duplicate ACK là gì?

**Duplicate ACK** là ACK lặp lại cùng một acknowledgment number, thường xuất hiện khi bên nhận nhận được dữ liệu mới ở phía sau một khoảng byte đang thiếu. ACK lặp cho bên gửi biết rằng bên nhận vẫn chờ cùng một byte tiếp theo.

Ví dụ, bên nhận đã xác nhận đến 1500 nên ACK là 1501. Sau đó, nó nhận các segment bắt đầu tại 2001, 2501 và 3001 trong khi segment bắt đầu tại 1501 chưa đến. Nó có thể gửi nhiều ACK cùng giá trị 1501:

| Sự kiện tại bên nhận | ACK tích lũy | Ý nghĩa |
|---|---:|---|
| Đã nhận liên tục byte đến 1500 | 1501 | Chờ byte 1501 |
| Nhận byte 2001–2500 ngoài thứ tự | 1501 | Vẫn thiếu byte 1501–2000 |
| Nhận byte 2501–3000 ngoài thứ tự | 1501 | Khoảng trống chưa được lấp |
| Nhận byte 3001–3500 ngoài thứ tự | 1501 | Tiếp tục chờ byte 1501 |
| Nhận lại byte 1501–2000 | 3501 | Dữ liệu liên tục đến byte 3500 |

Trong cơ chế fast retransmit cổ điển, bên gửi thường dùng ba duplicate ACK liên tiếp như một tín hiệu mạnh cho thấy segment bị mất và truyền lại mà không cần chờ hết retransmission timeout. Đây là heuristic của thuật toán TCP, không phải bằng chứng tuyệt đối: segment có thể đến sai thứ tự mà không bị mất, và các thuật toán phục hồi hiện đại có thể sử dụng thêm thông tin khác.

Duplicate ACK có thể xuất hiện do:

- Segment bị mất trên đường truyền.
- Segment đến sai thứ tự do thay đổi độ trễ hoặc đường đi.
- Một số thiết bị mạng làm thay đổi thứ tự gói.
- Bên nhận gửi ACK lặp khi nhận dữ liệu ngoài thứ tự.

Do đó, khi thấy duplicate ACK, hãy kiểm tra cả segment bị thiếu, các segment ngoài thứ tự và các lần retransmission trước khi kết luận có mất gói.

## 6. SACK bổ sung thông tin ngoài ACK tích lũy

ACK tích lũy chỉ chỉ ra byte tiếp theo còn thiếu đầu tiên. Nó không tự mô tả đầy đủ những dải dữ liệu ngoài thứ tự mà bên nhận đã có. TCP có thể dùng **Selective Acknowledgment (SACK)** để thông báo các block byte đã nhận nằm phía sau khoảng trống.

Ví dụ, bên nhận đang chờ byte 1501 nhưng đã nhận byte 2001–3000. ACK tích lũy vẫn là 1501; tùy chọn SACK có thể thông báo rằng block 2001–3001 đã đến:

~~~text
Cumulative ACK = 1501
SACK block      = [2001, 3001)

Ý nghĩa:
- Byte 1501 vẫn là byte tiếp theo được mong đợi.
- Các byte 2001 đến 3000 đã được nhận.
- Khoảng 1501 đến 2000 vẫn còn thiếu.
~~~

Hai đầu thương lượng khả năng dùng SACK trong SYN khi bắt tay TCP. Nếu được hỗ trợ và cho phép, bên nhận có thể đưa một hoặc nhiều block SACK vào TCP options của ACK. SACK không thay thế acknowledgment number tích lũy; nó bổ sung thông tin về các dải đã nhận ngoài thứ tự.

Thông tin này giúp bên gửi chọn retransmission chính xác hơn. Thay vì gửi lại mọi dữ liệu chưa được xác nhận tích lũy, bên gửi có thể tập trung vào các khoảng còn thiếu. SACK đặc biệt hữu ích khi nhiều segment bị mất trong cùng một cửa sổ truyền.

| Cơ chế | Thông tin bên gửi nhận được |
|---|---|
| ACK tích lũy | Byte tiếp theo mà bên nhận đang mong đợi; mọi byte trước đó đã liên tục được nhận |
| Duplicate ACK | ACK tích lũy chưa tiến lên; có thể có dữ liệu ngoài thứ tự hoặc mất gói |
| SACK | Các dải byte ngoài thứ tự đã được bên nhận nhận thành công |

SACK không tự làm dữ liệu đến ứng dụng ngoài thứ tự. TCP vẫn phải lấp các khoảng trống và tái lập luồng byte liên tục trước khi giao phần dữ liệu đó cho ứng dụng.

## 7. ACK không giống cửa sổ nhận và điều khiển tắc nghẽn

TCP header có trường Window bên cạnh Sequence Number và Acknowledgment Number. Ba thông tin này phục vụ các mục đích khác nhau:

- **ACK number:** cho biết byte tiếp theo được mong đợi.
- **Receive Window (rwnd):** quảng bá lượng dữ liệu mà bên nhận hiện có thể tiếp nhận thêm vào bộ đệm.
- **Congestion Window (cwnd):** giới hạn lượng dữ liệu bên gửi được phép đưa vào mạng theo thuật toán kiểm soát tắc nghẽn; đây là trạng thái nội bộ của bên gửi, không phải trường cwnd trong TCP header.

ACK tiến lên cho thấy dữ liệu liên tục đã đến. Window quảng bá cho biết khả năng tiếp nhận hiện tại. Congestion control điều chỉnh tốc độ gửi dựa trên tín hiệu về tình trạng mạng. Không nên đọc ACK number như một phép đo trực tiếp của tốc độ hoặc dung lượng mạng.

Nếu bên nhận quảng bá receive window bằng 0, bên gửi có thể phải tạm dừng gửi dữ liệu thông thường và dùng zero-window probes theo quy tắc TCP để kiểm tra khi nào cửa sổ mở lại. Trạng thái này khác với duplicate ACK do thiếu một khoảng sequence number.

## 8. ACK được gửi khi nào?

TCP không bắt buộc gửi một ACK-only segment cho mỗi segment dữ liệu nhận được. Các triển khai có thể dùng delayed ACK để chờ một khoảng ngắn, hoặc ghép ACK vào segment dữ liệu gửi ngược chiều.

Một số nguyên tắc thường gặp:

- ACK có thể xác nhận nhiều segment đã đến liên tục.
- Khi có dữ liệu ngoài thứ tự, bên nhận thường gửi ACK lặp để báo byte còn thiếu.
- ACK có thể được piggyback cùng dữ liệu theo chiều ngược lại.
- Nếu ACK bị mất nhưng một ACK tích lũy mới hơn đến được, bên gửi vẫn có thể biết rằng dữ liệu trước đó đã được nhận.
- Nếu không có ACK tiến lên trong thời gian cần thiết, bên gửi có thể retransmit theo cơ chế phát hiện mất.

Delayed ACK là một phần tối ưu hiệu năng. Nó không có nghĩa TCP trì hoãn xác nhận vô hạn hoặc bỏ qua việc phát hiện mất dữ liệu. Thời gian và chính sách ACK cụ thể tùy ngăn xếp TCP và điều kiện truyền.

## 9. ACK và retransmission: ví dụ đọc một luồng

Giả sử bên gửi bắt đầu gửi dữ liệu từ sequence number 1001, mỗi segment mang 500 byte. Segment thứ hai bị mất:

~~~text
Client -> Server: Seq=1001 Len=500  (đến)
Server -> Client: Ack=1501

Client -> Server: Seq=1501 Len=500  (mất)
Client -> Server: Seq=2001 Len=500  (đến ngoài thứ tự)
Server -> Client: Ack=1501          (duplicate ACK)

Client -> Server: Seq=2501 Len=500  (đến ngoài thứ tự)
Server -> Client: Ack=1501          (duplicate ACK)

Client -> Server: Seq=3001 Len=500  (đến ngoài thứ tự)
Server -> Client: Ack=1501          (duplicate ACK)

Client -> Server: Seq=1501 Len=500  (retransmission)
Server -> Client: Ack=3501          (ACK tiến lên)
~~~

Khi ACK tiến từ 1501 lên 3501, bên gửi biết dữ liệu liên tục đến byte 3500 đã được nhận. Nếu bên nhận đã buffer các segment ngoài thứ tự, nó có thể giao toàn bộ dải liên tục cho ứng dụng theo đúng thứ tự.

Trong thực tế, các thuật toán phục hồi như Reno, NewReno, SACK-based loss recovery và các biến thể khác xử lý mất nhiều segment theo cách khác nhau. Không phải mọi lần thấy ba duplicate ACK đều dẫn đến cùng một chuỗi retransmission; hãy xem cả SACK, congestion window, retransmission timeout và trạng thái kết nối.

## 10. Đọc sequence và ACK trong Wireshark

Trong Wireshark, chọn một TCP packet và mở phần Transmission Control Protocol để xem:

- Sequence Number (raw hoặc relative).
- Next Sequence Number.
- Acknowledgment Number.
- TCP segment length.
- Window size value.
- TCP options, bao gồm SACK nếu có.

Các display filter hữu ích:

~~~text
# Chỉ xem một TCP stream, thay N bằng số stream
tcp.stream eq N

# Segment mang dữ liệu
tcp.len > 0

# Segment có ACK flag
tcp.flags.ack == 1

# Duplicate ACK được Wireshark nhận diện
tcp.analysis.duplicate_ack

# Retransmission được Wireshark nhận diện
tcp.analysis.retransmission

# Segment đến ngoài thứ tự được Wireshark nhận diện
tcp.analysis.out_of_order
~~~

Khi phân tích:

1. Chọn đúng TCP stream để không trộn dữ liệu của các kết nối khác.
2. Ghi lại sequence number và chiều truyền của segment.
3. Dùng TCP segment length để xác định khoảng byte mà segment mang.
4. Đối chiếu acknowledgment number ở chiều ngược lại.
5. Tìm ACK lặp, segment ngoài thứ tự và retransmission.
6. Kiểm tra SACK blocks nếu có; chúng cho biết dữ liệu nào đã đến dù ACK tích lũy chưa tiến.
7. Xem Window để phân biệt thiếu dữ liệu với receiver window bị thu hẹp hoặc về 0.

Wireshark thường hiển thị relative sequence number để dễ đọc. Có thể chuyển sang raw sequence number trong tùy chọn TCP protocol khi cần đối chiếu với công cụ khác. Hai cách hiển thị biểu diễn cùng một luồng nhưng dùng mốc số khác nhau.

## 11. Bắt gói bằng tcpdump

Trên Linux, có thể bắt một kết nối theo IP và cổng:

~~~bash
# Bắt TCP tới máy chủ và hiển thị sequence/ACK ở dạng tuyệt đối
sudo tcpdump -ni any -S -vv 'host 203.0.113.20 and tcp port 443'
~~~

Tùy chọn -S yêu cầu tcpdump hiển thị sequence number tuyệt đối thay vì dạng tương đối. Dùng -vv để xem thêm thông tin TCP. Nếu chỉ cần phân tích ACK và retransmission, lưu bản bắt gói rồi mở bằng Wireshark:

~~~bash
sudo tcpdump -ni any -s 0 -w tcp-ack-trace.pcap 'host 203.0.113.20 and tcp port 443'
~~~

Một bản bắt gói ở một phía có thể bị ảnh hưởng bởi offload của card mạng, chẳng hạn TSO/GSO/GRO, khiến kích thước hoặc cách chia segment nhìn thấy khác với packet thực tế trên đường truyền. Khi cần xác định chính xác gói nào đi qua dây mạng, hãy cân nhắc bắt ở thiết bị mạng hoặc một điểm quan sát độc lập.

## 12. Những nhầm lẫn thường gặp

- **ACK number không phải số thứ tự segment.** Nó là số byte tiếp theo mà bên nhận đang mong đợi.
- **ACK 1501 xác nhận các byte trước 1501 đã liên tục được nhận.** Nó không chỉ xác nhận một segment.
- **TCP đánh số byte trong luồng.** Một lần write() của ứng dụng không nhất thiết tạo ra một TCP segment duy nhất.
- **Duplicate ACK không luôn chứng minh mất gói.** Dữ liệu đến sai thứ tự cũng có thể tạo ACK lặp.
- **SACK không thay thế ACK tích lũy.** Nó bổ sung các dải byte đã nhận ngoài thứ tự.
- **ACK TCP không chứng minh ứng dụng đã xử lý dữ liệu.** Nó xác nhận byte đã đến ngăn xếp TCP ở đầu nhận.
- **ACK number và Window có ý nghĩa khác nhau.** ACK cho biết byte mong đợi; Window quảng bá khả năng nhận thêm.
- **Sequence number có thể wraparound.** Khi phân tích luồng dài, phải xét không gian 32 bit tuần hoàn.

## Tự kiểm tra

1. Một segment có Seq=5001 và mang 1000 byte dữ liệu. Nếu toàn bộ dữ liệu được nhận liên tục, ACK tiếp theo là bao nhiêu?
2. Bên nhận đang gửi ACK=7001. Nó nhận được segment có Seq=8001 và Len=500, trong khi byte 7001–8000 chưa đến. ACK tích lũy có thay đổi không? Vì sao?
3. Duplicate ACK có thể giúp TCP phát hiện mất dữ liệu như thế nào? Vì sao không thể coi mọi duplicate ACK là bằng chứng chắc chắn về mất gói?
4. ACK tích lũy là 9001 và SACK block là [10001, 11001). Bên nhận đang thiếu dải byte nào?
5. ACK number và receive window trong TCP header cho biết hai thông tin khác nhau nào?

**Gợi ý trả lời:** (1) 6001, vì segment mang các byte 5001–6000. (2) Không; ACK vẫn là 7001 vì đó là byte tiếp theo còn thiếu, dù dữ liệu phía sau có thể được buffer. (3) Nhiều ACK lặp cùng giá trị có thể cho thấy bên nhận liên tục thấy dữ liệu phía sau khoảng trống; nhưng reordering cũng có thể tạo ACK lặp. (4) Bên nhận vẫn thiếu byte 9001–10000; SACK chỉ cho biết byte 10001–11000 đã đến. (5) ACK number cho biết byte tiếp theo được mong đợi; receive window cho biết lượng dữ liệu bên nhận hiện có thể tiếp nhận thêm.
