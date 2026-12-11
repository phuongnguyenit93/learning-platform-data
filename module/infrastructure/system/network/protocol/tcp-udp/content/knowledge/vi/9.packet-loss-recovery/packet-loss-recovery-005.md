# Phục hồi nhiều đoạn mất bằng SACK

Trong một kết nối TCP, nhiều segment có thể đang trên đường truyền cùng lúc. Nếu một segment bị mất, ACK tích lũy và duplicate ACK thường cung cấp tín hiệu để bên gửi truyền lại. Nhưng nếu nhiều segment trong cùng một cửa sổ truyền bị mất, ACK tích lũy đơn thuần không mô tả được những đoạn dữ liệu phía sau đã đến thành công. Bên gửi có thể phải truyền lại nhiều lần hoặc chờ timeout nếu không biết phần nào còn thiếu.

**Selective Acknowledgment (SACK)** bổ sung thông tin này. Bên nhận vẫn gửi ACK tích lũy cho byte tiếp theo còn thiếu, đồng thời đưa các dải byte đã nhận ngoài thứ tự vào TCP options. Bên gửi dùng các dải SACK để theo dõi dữ liệu đã đến và tập trung truyền lại những khoảng còn thiếu. Cơ chế này đặc biệt hữu ích khi nhiều segment bị mất trong cùng một cửa sổ.

Trong module NETWORK_PROTOCOL_TCP_UDP, SACK kết nối các khái niệm sequence number, cumulative ACK, duplicate ACK, retransmission và congestion control. Sau bài học, bạn có thể giải thích cách thương lượng SACK, đọc SACK block, theo dõi scoreboard ở phía gửi, mô phỏng phục hồi nhiều lỗ hổng dữ liệu và phân tích trace bằng Wireshark.

## 1. Vì sao ACK tích lũy gặp khó khi mất nhiều segment?

TCP đánh số từng byte trong luồng. ACK tích lũy cho biết byte tiếp theo mà bên nhận đang mong đợi. Nếu bên nhận đã nhận liên tục byte đến 1500, ACK là 1501. Nếu byte 1501–2000 bị mất nhưng các byte phía sau đã đến, ACK vẫn là 1501.

Giả sử máy gửi truyền năm segment, mỗi segment mang 500 byte:

| Segment | Sequence Number | Byte dữ liệu | Kết quả tại bên nhận |
|---|---:|---|---|
| A | 1001 | 1001–1500 | Đến |
| B | 1501 | 1501–2000 | Mất |
| C | 2001 | 2001–2500 | Đến ngoài thứ tự |
| D | 2501 | 2501–3000 | Mất |
| E | 3001 | 3001–3500 | Đến ngoài thứ tự |

Vì B bị mất, bên nhận chưa thể xác nhận liên tục qua byte 1500. ACK tích lũy vẫn là 1501 dù C và E đã đến. Nếu chỉ nhìn ACK number, bên gửi biết có một khoảng trống bắt đầu ở 1501, nhưng không biết chắc các đoạn phía sau nào đã được nhận.

Với ACK tích lũy không có SACK, bên gửi có thể phải dựa vào duplicate ACK, timeout và các thuật toán phục hồi để suy luận. Khi nhiều đoạn bị mất, việc suy luận này khó hơn: một lần retransmission có thể chỉ lấp được một lỗ hổng, ACK vẫn không tiến lên vì còn lỗ hổng tiếp theo.

## 2. SACK bổ sung thông tin gì?

SACK giữ nguyên ý nghĩa của acknowledgment number. Nó không thay thế ACK tích lũy; nó thêm các block mô tả những khoảng byte đã được nhận thành công ngoài khoảng liên tục đã xác nhận.

Ví dụ, bên nhận đang chờ byte 1501 nhưng đã nhận được byte 2001–2500 và 3001–3500:

~~~text
Cumulative ACK = 1501

SACK block 1 = [3001, 3501)
SACK block 2 = [2001, 2501)
~~~

Các khoảng được viết theo dạng nửa mở [đầu, cuối): bao gồm byte đầu, không bao gồm byte cuối. Vì vậy [2001, 2501) mô tả byte 2001 đến 2500.

Ý nghĩa:

- Bên nhận vẫn thiếu byte 1501 trở đi; ACK tích lũy tiếp tục là 1501.
- Block [2001, 2501) cho biết byte 2001–2500 đã đến.
- Block [3001, 3501) cho biết byte 3001–3500 đã đến.
- Các khoảng chưa được báo nhận giữa ACK tích lũy và các SACK block là ứng viên cần phục hồi.

SACK cho phép bên gửi tránh truyền lại mù quáng những segment mà bên nhận đã có. Bên gửi có thể ưu tiên lấp các khoảng trống và giữ các dữ liệu đã được báo nhận trong bộ nhớ cho đến khi chúng được xác nhận tích lũy.

## 3. Hai đầu thương lượng khả năng SACK

SACK là TCP option, nên hai đầu phải thương lượng khả năng sử dụng trong lúc bắt tay:

- Một đầu có thể gửi tùy chọn SACK-Permitted trong SYN để thông báo rằng nó có thể nhận và xử lý SACK.
- Đầu kia cũng cần cho phép SACK trong SYN của nó.
- Khi cả hai đầu cho phép, bên nhận dữ liệu có thể gửi SACK option trong các ACK để báo các block đã nhận.

SACK-Permitted chỉ xuất hiện trong SYN; SACK block xuất hiện trong các segment ACK sau khi khả năng đã được thương lượng. Nếu một đầu không hỗ trợ hoặc không cho phép SACK, kết nối vẫn có thể hoạt động bằng ACK tích lũy và các cơ chế phục hồi TCP khác.

TCP options có giới hạn không gian trong header. Một SACK option có thể chứa nhiều block, nhưng số block tối đa trong một segment phụ thuộc độ dài TCP header còn trống và các option khác. Vì vậy, một ACK không nhất thiết mô tả mọi khoảng đã nhận ngoài thứ tự; các ACK tiếp theo có thể cập nhật những block được báo.

## 4. Sender scoreboard theo dõi dữ liệu đã nhận

Khi nhận SACK block, bên gửi ghi nhận các dải byte đã được bên nhận báo nhận. Tập thông tin này thường được gọi là **SACK scoreboard**. Scoreboard giúp bên gửi phân biệt:

- Dữ liệu đã được xác nhận tích lũy.
- Dữ liệu đã được SACK báo nhận nhưng còn nằm sau một khoảng trống.
- Dữ liệu đã gửi nhưng chưa có xác nhận.
- Những khoảng dữ liệu có khả năng bị mất và cần truyền lại.

Ví dụ với luồng byte ở trên:

~~~text
Byte range: 1001      1501      2001      2501      3001      3501
            |----------|----------|----------|----------|----------|
Data:       [   A    ] [   B    ] [   C    ] [   D    ] [   E    ]
Receiver:      got       LOST       got        LOST       got

Cumulative ACK = 1501
SACK blocks     = [2001,2501), [3001,3501)
~~~

Ở phía gửi, scoreboard có thể biểu diễn:

| Dải byte | Trạng thái theo thông tin hiện có |
|---|---|
| 1001–1500 | Đã được ACK tích lũy |
| 1501–2000 | Chưa được xác nhận; là khoảng trống đầu tiên |
| 2001–2500 | Đã được SACK báo nhận |
| 2501–3000 | Chưa được xác nhận; là khoảng trống tiếp theo |
| 3001–3500 | Đã được SACK báo nhận |

Từ thông tin này, bên gửi có thể lên kế hoạch truyền lại B và D. Nếu chỉ có ACK tích lũy, bên gửi không nhận được bức tranh rõ ràng về C và E.

Scoreboard là trạng thái nội bộ của TCP ở bên gửi, không phải một trường đơn lẻ trong TCP header. Cách triển khai và quy tắc đánh dấu một segment là mất phụ thuộc thuật toán phục hồi được sử dụng.

## 5. Phục hồi khi có nhiều khoảng trống

Hãy xem một trace đơn giản trong đó B và D bị mất, còn C và E đến được:

~~~text
Sender                                          Receiver
  |                                                |
  | Seq=1001 Len=500 (A)                            |
  |----------------------------------------------->|
  | Ack=1501                                       |
  |<-----------------------------------------------|
  |                                                |
  | Seq=1501 Len=500 (B)                            |
  |---------------------- X                         |
  |                                                |
  | Seq=2001 Len=500 (C)                            |
  |----------------------------------------------->|
  | Ack=1501, SACK=[2001,2501)                      |
  |<-----------------------------------------------|
  |                                                |
  | Seq=2501 Len=500 (D)                            |
  |---------------------- X                         |
  |                                                |
  | Seq=3001 Len=500 (E)                            |
  |----------------------------------------------->|
  | Ack=1501, SACK=[3001,3501), [2001,2501)         |
  |<-----------------------------------------------|
~~~

Bên gửi biết rằng C và E đã đến. Nó không cần truyền lại các byte thuộc C và E chỉ vì ACK tích lũy vẫn là 1501. Các thuật toán SACK-based loss recovery dùng scoreboard cùng các quy tắc phát hiện mất để xác định khoảng cần retransmit.

Một trình tự khái quát:

1. Bên nhận phát ACK tích lũy và SACK block khi có dữ liệu ngoài thứ tự.
2. Bên gửi cập nhật scoreboard bằng các block đã nhận.
3. Bên gửi xác định khoảng chưa được xác nhận có khả năng bị mất.
4. Bên gửi truyền lại những byte còn thiếu, đồng thời tiếp tục tuân thủ giới hạn cửa sổ nhận và congestion control.
5. Khi khoảng trống đầu tiên được lấp, ACK tích lũy có thể tiến qua dữ liệu đã được SACK báo trước đó.
6. Nếu vẫn còn khoảng trống tiếp theo, ACK tích lũy dừng ở đó cho đến khi khoảng này được lấp.

SACK giúp phục hồi nhiều mất mát hiệu quả hơn, nhưng không có nghĩa bên gửi lập tức biết chính xác mọi gói bị mất ngay khi nhận một ACK. Việc phân biệt mất gói với dữ liệu đến trễ hoặc ngoài thứ tự vẫn cần thuật toán và thời gian quan sát.

## 6. ACK tiến lên như thế nào sau retransmission?

Tiếp tục ví dụ B và D bị mất. Khi bên gửi truyền lại B và bên nhận nhận được byte 1501–2000, khoảng trống đầu tiên được lấp. Vì C đã có sẵn, ACK tích lũy có thể nhảy từ 1501 lên 2501. Nhưng D vẫn còn thiếu:

~~~text
Trước khi retransmit B:
ACK = 1501
SACK = [2001,2501), [3001,3501)

Sau khi B đến:
ACK = 2501
SACK = [3001,3501)

Sau khi D được retransmit và đến:
ACK = 3501
~~~

ACK mới xác nhận một dải byte liên tục lớn hơn. SACK block cho E không còn cần thiết sau khi ACK tích lũy đã đi qua E. Các block SACK được cập nhật theo trạng thái dữ liệu mà bên nhận đang giữ.

Lưu ý rằng ACK có thể tiến theo cách khác nếu một segment đến muộn, một khoảng dữ liệu khác bị mất hoặc bên nhận không còn giữ dữ liệu đã SACK. Ví dụ trên là mô hình để hiểu scoreboard, không phải cam kết rằng mọi TCP implementation sẽ phát đúng số lượng ACK hoặc retransmission như sơ đồ.

## 7. SACK-based loss recovery và fast retransmit

Fast retransmit cổ điển dùng một số lượng duplicate ACK nhất định (thường là ba) làm tín hiệu để truyền lại segment bị nghi ngờ mất. SACK-based loss recovery bổ sung thông tin chi tiết về các dải đã nhận, giúp bên gửi xử lý trường hợp mất nhiều segment trong một cửa sổ.

Một thuật toán phục hồi có thể sử dụng:

- Cumulative ACK để biết ranh giới liên tục đã được xác nhận.
- SACK scoreboard để biết các block đã đến ngoài thứ tự.
- Duplicate ACK và sự thay đổi SACK block để nhận diện tiến triển.
- Retransmission timer để xử lý trường hợp không có đủ ACK hoặc tín hiệu mất.
- Ước lượng lượng dữ liệu còn nằm trên mạng (ví dụ biến thể pipe) để quyết định có thể gửi thêm dữ liệu hoặc retransmit mà không vượt giới hạn.

RFC 6675 mô tả một thuật toán SACK-based loss recovery cho TCP. Các hệ điều hành có thể triển khai thuật toán này hoặc biến thể khác; không nên giả định mọi hệ thống dùng một ngưỡng duplicate ACK hay thứ tự retransmission giống nhau.

Khi phát hiện mất gói, TCP cũng phải điều chỉnh congestion control. Retransmission không phải là giấy phép gửi thêm dữ liệu không giới hạn: mất gói thường là dấu hiệu tắc nghẽn, nên bên gửi cần tuân thủ quy tắc giảm tốc độ/cửa sổ tắc nghẽn của thuật toán đang dùng.

## 8. Retransmission timeout vẫn cần thiết

SACK không loại bỏ retransmission timeout (RTO). Có những trường hợp bên gửi không nhận được đủ duplicate ACK hoặc SACK để phát hiện mất trước khi timer hết hạn:

- Mất nhiều segment đến mức không còn segment phía sau để tạo ACK lặp.
- ACK phản hồi cũng bị mất.
- Cửa sổ truyền nhỏ, chỉ có ít segment đang bay trên mạng.
- Đường truyền bị gián đoạn trong thời gian dài.
- Một số thiết bị trung gian làm rơi hoặc trì hoãn các gói điều khiển.

Khi RTO hết hạn, TCP truyền lại dữ liệu chưa được xác nhận theo quy tắc retransmission timeout và thường giảm tốc độ gửi để phản ứng với khả năng tắc nghẽn. Sau đó, ACK/SACK mới giúp bên gửi tiếp tục cập nhật trạng thái.

SACK hỗ trợ phục hồi nhanh và chọn lọc; RTO vẫn là cơ chế dự phòng quan trọng khi không có đủ thông tin phản hồi.

## 9. SACK reneging: vì sao bên gửi vẫn phải giữ dữ liệu?

Một điểm tinh tế là SACK block không tương đương với ACK tích lũy cuối cùng. Bên nhận có thể tạm thời báo rằng nó đã nhận một block ngoài thứ tự, nhưng trong một số tình huống thiếu bộ nhớ, nó có thể loại bỏ dữ liệu đã buffer trước khi khoảng trống được lấp. Hành vi này gọi là **SACK reneging**.

Vì khả năng reneging, bên gửi không được xóa bản sao dữ liệu chỉ vì một SACK block đã báo nhận. Dữ liệu chỉ được xem là đã xác nhận chắc chắn khi cumulative ACK tiến qua nó. Nếu sau đó bên nhận không còn block đã báo trước đó, bên gửi vẫn cần có khả năng truyền lại dữ liệu tương ứng.

Điều này giải thích vì sao scoreboard phải phân biệt SACKed data với cumulatively acknowledged data. Hai trạng thái này có ý nghĩa khác nhau:

| Trạng thái | Ý nghĩa đối với bên gửi |
|---|---|
| Cumulative ACK đã vượt qua byte | Byte đã được xác nhận liên tục; có thể giải phóng bản sao retransmission tương ứng |
| Chỉ có SACK block bao phủ byte | Bên nhận đã báo có byte đó, nhưng bên gửi vẫn phải giữ khả năng truyền lại cho đến khi ACK tích lũy vượt qua |

## 10. Duplicate SACK (D-SACK)

**D-SACK (Duplicate SACK)** là phần mở rộng của SACK giúp bên nhận báo rằng nó đã nhận dữ liệu trùng lặp. Ví dụ, bên gửi retransmit một segment vì nghĩ rằng segment ban đầu bị mất, nhưng thực tế segment ban đầu chỉ đến trễ. Bên nhận có thể nhận cả bản gốc lẫn bản retransmission; D-SACK giúp thông báo vùng byte bị nhận trùng.

D-SACK có thể giúp chẩn đoán:

- Retransmission xảy ra do mất dữ liệu thật hay do ACK bị mất.
- Segment đến sai thứ tự hoặc bị trì hoãn.
- RTO quá ngắn so với độ trễ thực tế.
- Mạng có hiện tượng duplicate packet hoặc thay đổi đường đi.

D-SACK không thay thế SACK thông thường. Nó bổ sung thông tin về dữ liệu trùng để bên gửi có thể đánh giá lại lý do retransmission. Việc hỗ trợ D-SACK phụ thuộc khả năng TCP và triển khai của hai đầu.

## 11. Phân biệt mất data segment với mất ACK

Một retransmission không tự động chứng minh segment dữ liệu ban đầu đã mất. Có ít nhất hai trường hợp:

**Trường hợp A — data segment bị mất:** bên nhận không có dải byte đó, nhưng các segment phía sau có thể đến. ACK tích lũy dừng tại khoảng trống và SACK báo các block phía sau.

**Trường hợp B — ACK bị mất:** bên nhận đã nhận dữ liệu và gửi ACK, nhưng ACK không đến được bên gửi. Bên gửi có thể retransmit dữ liệu vì chưa thấy xác nhận. Bên nhận có thể nhận lại byte trùng và dùng ACK/D-SACK để báo tình trạng.

| Quan sát | Data segment bị mất | ACK bị mất |
|---|---|---|
| Bên nhận có byte gốc? | Không, nếu segment thực sự mất | Có |
| ACK tích lũy ở bên nhận | Dừng trước khoảng trống | Có thể đã tiến qua dữ liệu |
| Bên gửi retransmit | Có thể retransmit khoảng thiếu | Có thể retransmit vì không nhận ACK |
| D-SACK | Không nhất thiết xuất hiện | Có thể xuất hiện khi bản retransmission đến trùng với bản gốc đã nhận |
| Cần kiểm tra | Segment đi và SACK/ACK quay về | ACK đi chiều ngược lại và dữ liệu retransmission |

Để phân biệt, cần quan sát cả hai chiều của luồng và tốt nhất bắt gói ở cả hai đầu. Bản bắt ở máy gửi cho biết segment/ACK nào đã rời máy; bản bắt ở máy nhận cho biết gói nào thực sự đến. Chỉ nhìn một phía thường không đủ để xác định vị trí mất gói.

## 12. Phân tích SACK trong Wireshark

Trong Wireshark, chọn một TCP stream và mở phần Transmission Control Protocol. Kiểm tra:

- Acknowledgment Number: byte tiếp theo được mong đợi.
- TCP Options: có SACK-Permitted trong SYN hay không.
- SACK blocks: các khoảng byte đã được báo nhận ngoài thứ tự.
- Duplicate ACK, retransmission và out-of-order annotations.
- Window size và thời điểm các ACK được phát.

Các display filter hữu ích:

~~~text
# Chỉ xem một TCP stream; thay N bằng số stream
tcp.stream eq N

# Segment có dữ liệu
tcp.len > 0

# ACK lặp được Wireshark nhận diện
tcp.analysis.duplicate_ack

# Retransmission được Wireshark nhận diện
tcp.analysis.retransmission

# Segment đến ngoài thứ tự
tcp.analysis.out_of_order

# TCP segment có SACK option
tcp.options.sack

# SYN chứa SACK-Permitted option
tcp.options.sack_perm
~~~

Tên filter field có thể khác theo phiên bản Wireshark. Nếu một filter không được nhận diện, mở TCP Options trong packet details hoặc dùng autocomplete của Wireshark để tìm trường tương ứng.

Quy trình phân tích:

1. Lọc một stream và xác định chiều dữ liệu.
2. Ghi lại sequence number, TCP segment length và khoảng byte của từng segment.
3. Tìm ACK đầu tiên không tiến lên và các duplicate ACK tiếp theo.
4. Mở TCP options của ACK để ghi lại SACK blocks.
5. So sánh các block qua từng ACK để biết receiver đã nhận thêm dải nào.
6. Tìm retransmission và xác định nó lấp khoảng trống nào.
7. Kiểm tra ACK tích lũy có tiến qua các block đã SACK hay không.
8. Nếu có D-SACK, xem liệu retransmission có đến trùng với dữ liệu đã nhận trước đó.

Wireshark có thể đánh dấu retransmission hoặc out-of-order dựa trên heuristic. Khi phân tích một kết nối thực tế, hãy kiểm tra sequence range và các packet lân cận thay vì chỉ dựa vào nhãn do công cụ tự suy luận.

## 13. Ví dụ chẩn đoán nhiều segment bị mất

Một file transfer TCP chậm bất thường. Trong trace, máy gửi phát liên tục các segment, còn máy nhận trả về ACK không tiến lên cùng nhiều SACK block.

Giả sử trace cho thấy:

~~~text
Receiver -> Sender:
Ack = 5001
SACK = [6001,7001)

Receiver -> Sender:
Ack = 5001
SACK = [8001,9001), [6001,7001)

Receiver -> Sender:
Ack = 5001
SACK = [10001,11001), [8001,9001), [6001,7001)
~~~

Có thể diễn giải:

- Byte 5001 là byte tiếp theo còn thiếu.
- Các block 6001–7000, 8001–9000 và 10001–11000 đã được nhận.
- Những khoảng giữa các block chưa được báo nhận; chúng là ứng viên cần điều tra.
- Bên gửi có thể dùng scoreboard để retransmit các khoảng còn thiếu thay vì gửi lại toàn bộ dữ liệu sau byte 5001.

Các bước tiếp theo:

1. Kiểm tra segment có sequence range bao phủ các khoảng còn thiếu có rời máy gửi hay không.
2. Xem retransmission có đến máy nhận không.
3. Kiểm tra ACK/SACK tiếp theo có thay đổi hay không.
4. Đối chiếu packet capture ở hai đầu để xác định mất gói trên chiều dữ liệu hay chiều ACK.
5. Kiểm tra retransmission timeout, congestion window và dấu hiệu tắc nghẽn.

Nếu SACK block liên tục xuất hiện nhưng ACK tích lũy không tiến, có thể còn một lỗ hổng chưa được lấp. Nếu ACK tiến lên sau retransmission, phục hồi đang có tiến triển. Nếu retransmission tiếp tục nhưng không có ACK/SACK mới, hãy kiểm tra đường truyền, peer và khả năng packet/ACK bị lọc.

## 14. Những nhầm lẫn thường gặp

- **SACK không thay thế cumulative ACK.** ACK tích lũy vẫn xác định byte tiếp theo còn thiếu đầu tiên.
- **SACK block mô tả dữ liệu đã nhận, không phải dữ liệu bị mất.** Bên gửi suy ra khoảng trống từ các vùng chưa được xác nhận.
- **SACKed không giống cumulatively acknowledged.** Bên gửi vẫn phải giữ dữ liệu SACKed cho đến khi ACK tích lũy vượt qua.
- **SACK không loại bỏ RTO.** Khi không có đủ tín hiệu phản hồi, TCP vẫn cần retransmission timeout.
- **Nhiều duplicate ACK không tự xác định mọi segment mất.** Cần kết hợp scoreboard, SACK blocks và thuật toán loss recovery.
- **Retransmission không chứng minh data segment ban đầu đã mất.** ACK có thể bị mất hoặc bị trì hoãn.
- **SACK không làm ứng dụng nhận dữ liệu ngoài thứ tự.** TCP chỉ giao luồng byte liên tục theo đúng thứ tự.
- **Congestion control vẫn áp dụng trong SACK recovery.** Việc retransmit phải tuân thủ giới hạn cửa sổ và phản ứng với tắc nghẽn.

## Tự kiểm tra

1. ACK tích lũy là 4001, SACK block là [5001, 6001). Bên nhận đang chờ byte nào, và những byte nào đã được báo nhận?
2. Hai segment bị mất trong cùng một cửa sổ. Vì sao SACK giúp bên gửi phục hồi hiệu quả hơn ACK tích lũy đơn thuần?
3. SACK block đã báo nhận một dải byte. Bên gửi có thể xóa ngay bản sao dữ liệu đó khỏi bộ đệm retransmission không? Vì sao?
4. Bên gửi retransmit một segment, sau đó nhận D-SACK cho đúng dải byte đó. Điều này có thể gợi ý điều gì?
5. SACK có loại bỏ nhu cầu retransmission timeout không? Giải thích.

**Gợi ý trả lời:** (1) Byte tiếp theo được mong đợi là 4001; byte 5001–6000 đã được nhận, còn khoảng 4001–5000 vẫn là lỗ hổng đầu tiên. (2) SACK cho biết các dải phía sau đã đến, giúp scoreboard xác định nhiều khoảng còn thiếu và tránh retransmit dữ liệu đã được nhận. (3) Không; dữ liệu chỉ được xác nhận chắc chắn khi cumulative ACK tiến qua nó vì bên nhận có thể reneging. (4) Bản gốc có thể đã đến nhưng ACK bị mất/trễ, khiến bên gửi retransmit và bên nhận nhận dữ liệu trùng. (5) Không; RTO vẫn cần khi không có đủ ACK/SACK để phát hiện mất hoặc khi đường truyền im lặng.
