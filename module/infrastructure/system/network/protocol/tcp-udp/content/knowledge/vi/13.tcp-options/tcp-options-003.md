# SACK Permitted và các khối SACK

TCP dùng **Acknowledgment Number (ACK)** cộng dồn để báo byte tiếp theo mà bên nhận đang chờ. Cách này hoạt động tốt khi segment đến đúng thứ tự. Nhưng nếu một segment bị mất hoặc đến chậm, các segment phía sau vẫn có thể đến máy nhận trước. Receiver có thể giữ những byte đã đến ngoài thứ tự, trong khi ACK cộng dồn vẫn đứng ở vị trí đầu tiên còn thiếu. Nếu chỉ nhìn ACK cộng dồn, sender khó biết những vùng dữ liệu phía sau nào đã được nhận.

**Selective Acknowledgment (SACK)** bổ sung thông tin về các vùng byte đã nhận ngoài thứ tự. Hai đầu TCP thương lượng khả năng dùng SACK bằng tùy chọn **SACK Permitted** trong quá trình bắt tay. Sau khi thương lượng thành công, receiver có thể đưa một hoặc nhiều **SACK block** vào TCP options của các segment ACK để chỉ rõ những khoảng sequence space đã nhận.

SACK giúp sender chọn dữ liệu cần truyền lại chính xác hơn, đặc biệt khi nhiều segment bị mất trong cùng một cửa sổ truyền. Tuy nhiên, SACK không thay thế ACK cộng dồn và không làm thay đổi bản chất TCP là luồng byte có thứ tự. Dữ liệu phía sau khoảng trống vẫn chưa thể được giao vượt qua khoảng trống cho ứng dụng.

## 1. Vấn đề của ACK cộng dồn

TCP đánh số từng byte trong luồng bằng Sequence Number. Acknowledgment Number thường biểu thị số thứ tự của byte tiếp theo mà receiver đang chờ. Vì vậy, một ACK xác nhận liên tục tất cả byte trước giá trị đó.

Giả sử sender gửi ba vùng dữ liệu:

| Segment | Khoảng sequence number | Kết quả |
|---|---|---|
| A | [1000, 1500) | Đã đến receiver |
| B | [1500, 2000) | Bị mất trên đường truyền |
| C | [2000, 2500) | Đã đến receiver |

Receiver đã có A và C, nhưng chưa có B. ACK cộng dồn vẫn là 1500 vì byte đầu tiên còn thiếu nằm tại vị trí đó. ACK không thể nhảy lên 2500 chỉ vì C đã đến.

~~~text
Sequence space:
1000          1500          2000          2500
 |---- A -----|---- B -----|---- C -----|
      nhận được    thiếu         nhận được

Cumulative ACK = 1500
~~~

Nếu sender chỉ nhận ACK cộng dồn, nó biết dữ liệu từ byte 1500 trở đi chưa được xác nhận liên tục. Nó chưa biết chắc receiver đã có C hay chưa. Duplicate ACK cho thấy có khoảng trống, nhưng không mô tả đầy đủ những vùng byte đã đến phía sau khoảng trống.

SACK bổ sung bản đồ các vùng đã nhận để sender có thêm thông tin khi phục hồi mất gói.

## 2. SACK Permitted là tùy chọn thương lượng trong handshake

Hai đầu TCP phải thương lượng khả năng dùng SACK khi thiết lập kết nối. Tùy chọn **SACK Permitted** được gửi trong SYN:

- Client có thể gửi SACK Permitted trong SYN đầu tiên.
- Server có thể gửi SACK Permitted trong SYN-ACK để thông báo chiều kết nối mà nó có thể nhận SACK.
- Chỉ khi cả hai đầu đều quảng bá tùy chọn này trong SYN tương ứng thì SACK mới được dùng trên kết nối.

SACK Permitted có cấu trúc hai byte:

| Trường | Giá trị | Ý nghĩa |
|---|---:|---|
| Kind | 4 | Nhận diện tùy chọn SACK Permitted |
| Length | 2 | Tổng độ dài tùy chọn là hai byte |

~~~text
SACK Permitted option:
+----------+----------+
| Kind = 4 | Len = 2  |
+----------+----------+
   1 byte     1 byte
~~~

SACK Permitted chỉ xuất hiện trong SYN hoặc SYN-ACK. Nó không chứa sequence number và không báo dữ liệu đã nhận. Nó chỉ cho biết đầu gửi tùy chọn hỗ trợ việc nhận và xử lý SACK block sau khi kết nối được thiết lập.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + SACK Permitted
    S-->>C: SYN-ACK + SACK Permitted
    C->>S: ACK
    Note over C,S: Hai đầu đã thương lượng SACK
    S-->>C: ACK có thể mang SACK block
    C->>S: ACK có thể mang SACK block
~~~

Nếu một đầu không gửi SACK Permitted trong SYN của mình, kết nối không dùng SACK theo cơ chế này. Không thể bật SACK giữa chừng cho một kết nối đã thiết lập bằng cách thêm tùy chọn vào một ACK bất kỳ; cần thiết lập kết nối mới để thương lượng lại.

## 3. SACK block mô tả vùng byte nào?

Sau khi SACK được thương lượng, receiver có thể gửi tùy chọn SACK trong các segment ACK. Mỗi **SACK block** mô tả một vùng sequence space liên tục mà receiver đã nhận.

Một block có hai giá trị 32 bit:

- **Left Edge:** Sequence Number của byte đầu tiên trong vùng đã nhận.
- **Right Edge:** Sequence Number của byte ngay sau byte cuối cùng trong vùng đã nhận.

Vì vậy, block biểu diễn một khoảng nửa mở **[Left Edge, Right Edge)**. Độ dài vùng dữ liệu là hiệu giữa Right Edge và Left Edge theo quy tắc sequence number modulo của TCP.

~~~text
Một SACK block:

Left Edge                         Right Edge
    |                                  |
    v                                  v
    [----------------------------------)
       các byte liên tục đã nhận
~~~

Ví dụ, SACK block [2000, 2500) cho biết receiver đã nhận các byte từ 2000 đến 2499. Byte 2500 nằm ngoài block và là ranh giới ngay sau vùng dữ liệu đã nhận.

SACK block thường mô tả dữ liệu đã đến nhưng chưa thể được xác nhận cộng dồn vì còn khoảng trống trước đó. Block không phải độ dài segment, không phải số thứ tự packet và cũng không phải một thông điệp ứng dụng.

## 4. Cấu trúc tùy chọn SACK

Tùy chọn SACK có:

- Kind = 5.
- Length: tổng số byte của tùy chọn.
- Một hoặc nhiều cặp Left Edge/Right Edge, mỗi cặp dài 8 byte.

Độ dài tùy chọn được tính theo công thức:

\[
Length = 2 + 8n
\]

Trong đó **n** là số SACK block được đưa vào tùy chọn. Mỗi block gồm hai trường 32 bit.

~~~text
SACK option với 2 block:

+----------+----------+------------------+------------------+
| Kind = 5 | Length   | SACK block 1     | SACK block 2     |
+----------+----------+------------------+------------------+
   1 byte    1 byte       8 byte             8 byte

Length = 2 + 8 * 2 = 18 byte
~~~

Ví dụ một tùy chọn SACK có hai block:

~~~text
Kind   = 5
Length = 18

Block 1:
  Left Edge  = 2000
  Right Edge = 2500

Block 2:
  Left Edge  = 3000
  Right Edge = 3500
~~~

Tùy chọn SACK có thể mang nhiều block, nhưng TCP header chỉ có tối đa 40 byte dành cho toàn bộ TCP options. Nếu không có tùy chọn nào khác chiếm chỗ, tối đa có thể chứa bốn SACK block trong một tùy chọn SACK: 2 + 8 * 4 = 34 byte. Nếu cùng có TCP Timestamp hoặc tùy chọn khác, số block có thể mang trong một segment sẽ ít hơn. Padding và căn chỉnh header cũng cần được tính đến.

Do giới hạn không gian tùy chọn, một ACK không nhất thiết liệt kê mọi vùng receiver đã giữ. Sender cần kết hợp các SACK block qua nhiều ACK và duy trì thông tin trạng thái phục hồi.

## 5. Ví dụ receiver báo nhiều vùng đã nhận

Giả sử receiver đang chờ byte 1500. Trong lúc đó, các segment chứa các vùng sau đã đến:

- [2000, 2500)
- [3000, 3500)

Receiver có thể gửi:

~~~text
Cumulative ACK = 1500
SACK block 1   = [3000, 3500)
SACK block 2   = [2000, 2500)
~~~

ACK cộng dồn vẫn là 1500 vì khoảng [1500, 2000) còn thiếu. Các SACK block bổ sung cho sender biết hai vùng phía sau đã đến và đang được receiver giữ.

Theo khuyến nghị của đặc tả SACK, block chứa segment vừa kích hoạt ACK nên được đặt đầu tiên trong tùy chọn. Các block còn lại báo những vùng đã nhận trước đó; sender không nên dựa vào thứ tự của các block còn lại để suy ra thứ tự truyền ban đầu.

~~~mermaid
flowchart TD
    A["Receiver đang chờ byte 1500"] --> B["Nhận vùng 3000-3500"]
    B --> C["Nhận vùng 2000-2500"]
    C --> D["Giữ dữ liệu ngoài thứ tự"]
    D --> E["Gửi cumulative ACK = 1500"]
    E --> F["Đính kèm SACK blocks cho vùng đã nhận"]
    F --> G["Sender biết các khoảng còn thiếu"]
~~~

SACK không cho phép receiver giao vùng 2000–2500 cho ứng dụng trước vùng 1500–2000. TCP vẫn phải giao luồng byte theo thứ tự. SACK chỉ giúp sender biết phần nào đã đến để chọn dữ liệu cần truyền lại.

## 6. Sender sử dụng SACK như thế nào?

Sender duy trì thông tin về các byte đã gửi, đã được xác nhận và đã được receiver báo nhận qua SACK. Một cách biểu diễn thường gặp là **SACK scoreboard**: cấu trúc theo dõi các khoảng sequence space đã được báo nhận và các khoảng còn thiếu.

Quy trình khái quát:

1. Sender phát nhiều segment trong giới hạn cửa sổ gửi.
2. Receiver nhận một số segment ngoài thứ tự, lưu dữ liệu và gửi ACK cộng dồn cùng SACK block.
3. Sender cập nhật scoreboard để đánh dấu các vùng đã được SACK.
4. Sender xác định khoảng trống chưa được xác nhận và lựa chọn segment cần truyền lại.
5. Khi receiver nhận dữ liệu thiếu, ACK cộng dồn tiến lên qua những vùng liên tục đã có.
6. Sender chỉ có thể loại bỏ dữ liệu khỏi retransmission buffer khi dữ liệu được xác nhận cộng dồn theo quy tắc TCP.

SACK-based loss recovery có thể ước lượng lượng dữ liệu còn đang lưu thông bằng biến **Pipe**. Pipe giúp sender quyết định còn bao nhiêu dữ liệu có thể được gửi trong lúc phục hồi, thay vì chỉ dựa vào số byte chưa được ACK cộng dồn.

Không phải cứ thấy một vùng không xuất hiện trong SACK block là chắc chắn vùng đó đã mất. Receiver có thể chỉ có chỗ để báo một số block trong giới hạn TCP options; block cũ có thể bị lược khỏi ACK mới. Sender cần kết hợp ACK, các SACK block trước đó, thời gian truyền và thuật toán phục hồi.

## 7. SACK giúp xử lý nhiều segment bị mất

Nếu chỉ có ACK cộng dồn, nhiều segment bị mất trong cùng một cửa sổ có thể khó phục hồi hiệu quả. SACK giúp receiver báo các vùng đã nhận dù ACK cộng dồn chưa thể tiến qua khoảng trống.

Ví dụ sender gửi năm vùng dữ liệu:

| Vùng | Khoảng byte | Trạng thái tại receiver |
|---|---|---|
| A | [1000, 1500) | Đã nhận |
| B | [1500, 2000) | Bị mất |
| C | [2000, 2500) | Đã nhận |
| D | [2500, 3000) | Bị mất |
| E | [3000, 3500) | Đã nhận |

Receiver có thể quảng bá:

~~~text
Cumulative ACK = 1500
SACK block      = [3000, 3500)
SACK block      = [2000, 2500)
~~~

Sender biết B và D vẫn là các vùng cần xử lý, trong khi C và E đã đến. Nó có thể ưu tiên truyền lại B rồi D theo thuật toán phục hồi. Khi B đến, ACK cộng dồn có thể tiến đến 2500 nhưng vẫn dừng trước D. Khi D đến, ACK có thể tiến tiếp qua E đến 3500.

~~~text
Ban đầu:
1000 [ A ] 1500 [ B thiếu ] 2000 [ C ] 2500 [ D thiếu ] 3000 [ E ] 3500

Receiver báo:
ACK = 1500
SACK = [2000,2500), [3000,3500)

Sau khi B được truyền lại:
ACK = 2500
SACK có thể tiếp tục báo [3000,3500)

Sau khi D được truyền lại:
ACK = 3500
~~~

SACK giúp sender không phải truyền lại mù toàn bộ dữ liệu phía sau ACK cộng dồn. Nó giảm truyền lại không cần thiết và hỗ trợ phục hồi nhiều mất mát trong cùng một flight.

## 8. SACK không thay thế ACK cộng dồn

Đây là điểm quan trọng nhất khi đọc packet capture:

- ACK cộng dồn xác nhận mọi byte liên tục trước Acknowledgment Number.
- SACK block báo những vùng byte đã nhận ngoài điểm ACK cộng dồn.
- SACK block không làm ACK cộng dồn nhảy qua một khoảng trống.
- Sender vẫn phải giữ dữ liệu cần thiết trong retransmission buffer cho đến khi được ACK cộng dồn.

Ví dụ, ACK bằng 1500 cùng SACK block [2000, 2500) không có nghĩa toàn bộ dữ liệu đến byte 2500 đã được xác nhận. Nó chỉ có nghĩa receiver đã có vùng 2000–2499, trong khi vùng 1500–1999 vẫn thiếu.

SACK cũng không làm TCP mất tính thứ tự. Ứng dụng vẫn đọc luồng byte theo đúng sequence space. Nếu dữ liệu phía sau khoảng trống đã đến, nó phải được giữ lại cho đến khi khoảng trống được lấp đầy.

## 9. SACK reneging và vì sao sender vẫn phải giữ dữ liệu

Trong một số tình huống thiếu bộ nhớ, receiver có thể loại bỏ dữ liệu ngoài thứ tự đã báo trước đó bằng SACK nhưng chưa được ACK cộng dồn. Hiện tượng này gọi là **SACK reneging**.

Ví dụ:

1. Receiver nhận vùng [2000, 2500) ngoài thứ tự và báo vùng đó trong SACK block.
2. Sender đánh dấu vùng này đã được receiver báo nhận.
3. Receiver gặp áp lực bộ nhớ và loại bỏ vùng dữ liệu chưa thể giao liên tục.
4. Sau đó, receiver vẫn cần dữ liệu đó được truyền lại để lấp khoảng trống.

Vì SACK block không phải ACK cộng dồn, sender không được xóa bản sao dữ liệu tương ứng khỏi retransmission buffer chỉ dựa trên SACK. Dữ liệu chỉ được loại bỏ an toàn khỏi hàng đợi truyền lại khi đã được xác nhận cộng dồn.

SACK reneging không phải hành vi mong muốn trong điều kiện bình thường, nhưng đặc tả TCP yêu cầu sender phải có khả năng xử lý. Đây là lý do SACK được xem là thông tin bổ sung về dữ liệu đã nhận, không phải xác nhận cuối cùng tương đương ACK cộng dồn.

## 10. SACK và Duplicate ACK có quan hệ thế nào?

Khi receiver nhận segment ngoài thứ tự, nó thường gửi ACK với cùng Acknowledgment Number như trước. Đây là duplicate ACK nếu thỏa các điều kiện nhận diện tương ứng. ACK đó có thể chứa SACK block mới để cung cấp thêm thông tin về vùng dữ liệu vừa đến.

Vì vậy:

- Duplicate ACK báo rằng điểm byte liên tục tiếp theo vẫn chưa thay đổi.
- SACK block báo vùng byte khác đã được nhận.
- Nhiều duplicate ACK có thể kích hoạt Fast Retransmit trong các thuật toán cổ điển.
- SACK giúp sender biết những vùng nào không cần truyền lại, đồng thời xác định nhiều khoảng thiếu.

Không phải mọi ACK lặp đều có cùng nội dung SACK. Khi các segment mới đến, receiver có thể cập nhật các block, gộp những vùng liền kề hoặc bỏ block cũ do giới hạn không gian tùy chọn.

## 11. SACK và DSACK

**DSACK (Duplicate SACK)** là phần mở rộng của SACK, được mô tả trong RFC 2883. DSACK cho phép receiver dùng SACK block để báo rằng nó đã nhận một segment hoặc một phần sequence space trùng lặp.

Thông tin DSACK có thể giúp sender và công cụ chẩn đoán nhận ra một segment đã được truyền lại dù bản gốc thực tế đã đến, hoặc phát hiện dữ liệu bị lặp do mạng đảo thứ tự hay do sender retransmit quá sớm.

DSACK không thay đổi nguyên tắc ACK cộng dồn và không phải một cơ chế truyền dữ liệu mới. Nó là cách báo thêm thông tin về dữ liệu trùng lặp trong các tùy chọn TCP.

Khi phân tích capture, nếu thấy SACK block nằm dưới hoặc chồng lấn vùng ACK cộng dồn theo quy tắc DSACK, hãy kiểm tra xem receiver đang báo một segment trùng hay không. Không nên nhầm DSACK với block SACK thông thường chỉ báo dữ liệu ngoài thứ tự.

## 12. Giới hạn không gian TCP options

TCP header có độ dài tối đa 60 byte. Header cơ bản chiếm ít nhất 20 byte, nên tối đa 40 byte dành cho options và padding.

SACK block tiêu thụ không gian nhanh:

| Số SACK block | Độ dài tùy chọn SACK |
|---:|---:|
| 1 | 10 byte |
| 2 | 18 byte |
| 3 | 26 byte |
| 4 | 34 byte |

Nếu TCP Timestamp chiếm 10 byte, tổng không gian còn lại cho SACK và các tùy chọn khác sẽ giảm. Trong trường hợp có timestamp, một tùy chọn SACK thường có thể mang tối đa ba block trong giới hạn 40 byte, còn phụ thuộc các tùy chọn khác và padding.

Receiver phải lựa chọn block nào hữu ích nhất để đưa vào ACK hiện tại. Vì vậy, một packet chỉ hiển thị một vài SACK block không có nghĩa receiver chỉ có đúng từng đó vùng dữ liệu ngoài thứ tự.

## 13. Đọc SACK trong Wireshark

Khi phân tích SACK, nên bắt đầu từ handshake để xác nhận hai đầu đã thương lượng SACK Permitted. Sau đó, theo dõi các ACK có SACK block.

Một số display filter hữu ích:

~~~text
tcp.options.sack_perm
tcp.options.sack
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
~~~

Tên trường filter có thể thay đổi theo phiên bản Wireshark. Có thể chọn packet rồi mở phần TCP Options để kiểm tra trực tiếp:

1. Trong SYN và SYN-ACK, tìm tùy chọn SACK Permitted.
2. Trong các ACK sau handshake, mở tùy chọn SACK và đọc Left Edge/Right Edge của từng block.
3. Đối chiếu cumulative ACK với các SACK block để xác định khoảng trống.
4. Theo dõi sender retransmit những vùng nào sau khi nhận SACK.
5. Kiểm tra ACK cộng dồn có tiến lên sau khi vùng thiếu được lấp hay không.
6. Nếu thấy dữ liệu được truyền lại dù trước đó đã có SACK block, xem xét khả năng reneging hoặc cách sender xử lý scoreboard.

Ví dụ capture minh họa:

~~~text
SYN:
  SACK Permitted: Yes

SYN-ACK:
  SACK Permitted: Yes

ACK:
  Acknowledgment Number: 1500
  SACK block: [2000, 2500)
  SACK block: [3000, 3500)
~~~

Trong ví dụ, hai đầu đã cho phép SACK. Receiver đang chờ byte 1500 nhưng đã nhận hai vùng phía sau. Sender có thể dùng thông tin này để phục hồi các khoảng thiếu.

Packet capture ở một đầu có thể không thấy đầy đủ segment do điểm bắt gói, offload hoặc mất packet ngay tại vị trí capture. Khi cần kết luận về mất gói, nên đối chiếu capture ở hai đầu cùng log và bộ đếm TCP của hệ điều hành.

## 14. Quan sát và kiểm tra trên Linux

Có thể xem thông tin TCP socket trên Linux:

~~~bash
ss -ti
~~~

Tùy kernel và iproute2, kết quả có thể hiển thị RTT, retransmission, congestion window và một số trạng thái phục hồi. ss không nhất thiết trình bày toàn bộ SACK scoreboard theo cách dễ đọc; packet capture thường hữu ích hơn để xem các SACK block cụ thể.

Bắt TCP traffic:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/tcp-sack.pcap 'tcp'
~~~

Thay eth0 bằng giao diện phù hợp. Mở tệp PCAP trong Wireshark và lọc các packet có tùy chọn SACK. Nếu muốn đánh giá hiệu quả phục hồi, hãy ghi nhận:

- Có thương lượng SACK Permitted trong handshake hay không.
- ACK cộng dồn đứng ở sequence number nào.
- Receiver quảng bá những SACK block nào.
- Sender retransmit vùng byte nào.
- Thời điểm ACK cộng dồn tiến lên sau khi khoảng trống được lấp.
- Số lần retransmission và thời gian phục hồi.

## 15. Tình huống thực tế

### Tải tệp qua đường WAN có RTT cao

Một máy khách tải tệp lớn qua đường WAN. Một vài segment bị mất, nhưng các segment phía sau vẫn đến receiver. Receiver gửi ACK cộng dồn ở byte đầu tiên còn thiếu và đính kèm nhiều SACK block cho các vùng đã nhận. Sender biết những vùng nào không cần truyền lại, tập trung gửi phần thiếu và tránh gửi lại cả một dải dữ liệu đã đến.

### Nhiều segment mất trong cùng một flight

Một burst dữ liệu có hai khoảng bị mất. ACK cộng dồn dừng tại khoảng trống đầu tiên, nhưng SACK block báo các vùng sau đã đến. SACK-based recovery dùng scoreboard để nhận diện nhiều vùng thiếu và phục hồi chúng trong cùng giai đoạn, thường hiệu quả hơn việc chỉ dựa vào ACK cộng dồn.

### Không thấy SACK block dù capture có duplicate ACK

Có thể kết nối không thương lượng SACK Permitted, hoặc capture bắt đầu sau handshake và không có thông tin đầy đủ. Cũng có thể ACK hiện tại không có block mới để báo, hoặc receiver phải chọn một số block do giới hạn TCP options. Hãy kiểm tra SYN/SYN-ACK và toàn bộ chuỗi ACK trước khi kết luận SACK không được hỗ trợ.

### Sender retransmit vùng đã được SACK

SACK block là thông tin receiver đã nhận, nhưng chưa phải xác nhận cộng dồn cuối cùng. Receiver có thể reneging trong tình huống áp lực bộ nhớ; sender cũng phải tuân theo thuật toán phục hồi và giữ dữ liệu đến khi ACK cộng dồn xác nhận. Hãy đối chiếu chuỗi SACK block, ACK, retransmission và bộ nhớ receiver.

## 16. Những hiểu lầm thường gặp

- **SACK Permitted xác nhận dữ liệu đã nhận:** không đúng. Nó chỉ thương lượng khả năng sử dụng SACK trong kết nối.
- **Chỉ cần một đầu gửi SACK Permitted:** không đúng. Hai đầu phải quảng bá tùy chọn trong SYN tương ứng.
- **SACK block thay thế ACK cộng dồn:** không đúng. ACK cộng dồn vẫn xác định byte liên tục tiếp theo đang được chờ.
- **Một SACK block là một TCP segment:** không đúng. Block mô tả một khoảng sequence space liên tục; nó có thể bao gồm dữ liệu từ nhiều segment.
- **Không thấy block trong ACK mới nghĩa là dữ liệu trước đó đã mất:** không đúng. Không gian TCP options có hạn nên receiver có thể không lặp lại mọi block.
- **Sender có thể xóa dữ liệu khỏi retransmission buffer ngay khi được SACK:** không đúng. Sender phải giữ dữ liệu cho đến khi được ACK cộng dồn.
- **SACK bảo đảm receiver không bao giờ bỏ dữ liệu đã báo:** không đúng. SACK reneging có thể xảy ra; sender cần có khả năng truyền lại dữ liệu đó.
- **SACK làm ứng dụng đọc dữ liệu ngoài thứ tự:** không đúng. TCP vẫn giao luồng byte theo thứ tự.
- **SACK Permitted có thể được bật giữa kết nối:** không đúng. Việc thương lượng diễn ra trong SYN và SYN-ACK.

## 17. Ghi nhớ

- SACK Permitted là tùy chọn Kind 4, Length 2, được thương lượng trong SYN và SYN-ACK.
- Chỉ khi hai đầu cùng quảng bá SACK Permitted thì kết nối mới có thể sử dụng SACK block.
- SACK option có Kind 5, Length và một hoặc nhiều cặp Left Edge/Right Edge; mỗi block dài 8 byte.
- SACK block biểu diễn khoảng byte liên tục đã nhận theo dạng [Left Edge, Right Edge).
- ACK cộng dồn vẫn báo byte tiếp theo đang được chờ; SACK bổ sung những vùng đã nhận ngoài điểm đó.
- TCP options tối đa 40 byte, nên số SACK block trong một ACK bị giới hạn và có thể giảm khi dùng Timestamp.
- Sender dùng SACK scoreboard để xác định vùng đã nhận và vùng cần truyền lại; Pipe hỗ trợ ước lượng dữ liệu còn đang bay trong recovery.
- SACK không thay thế ACK cộng dồn và sender vẫn phải giữ dữ liệu cho đến khi được ACK cộng dồn.
- SACK reneging là khả năng receiver loại bỏ dữ liệu đã báo SACK nhưng chưa được ACK cộng dồn; sender phải có thể truyền lại.
- DSACK mở rộng SACK để báo dữ liệu trùng lặp, hữu ích khi phân tích retransmission và đảo thứ tự.

Khi đọc một TCP capture có mất gói, hãy kiểm tra SACK Permitted ở handshake, cumulative ACK và các SACK block trong ACK sau đó. Việc đọc đúng hai loại xác nhận này giúp xác định byte nào còn thiếu, byte nào đã đến và vì sao sender có thể phục hồi nhiều khoảng mất mà không phải truyền lại toàn bộ dữ liệu phía sau khoảng trống.
