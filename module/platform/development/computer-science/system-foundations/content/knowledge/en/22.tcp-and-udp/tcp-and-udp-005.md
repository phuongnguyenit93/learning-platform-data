# Số thứ tự, ACK, phát hiện mất gói và truyền lại

TCP cung cấp một luồng byte tin cậy giữa hai đầu kết nối. Ứng dụng có thể gửi dữ liệu thành nhiều lần ghi, nhưng TCP đánh số byte, chia dữ liệu thành các segment và phối hợp với đầu nhận để phát hiện phần dữ liệu chưa tới. Nếu segment bị mất hoặc hỏng, TCP có thể truyền lại phần byte còn thiếu; nếu segment tới sai thứ tự, TCP có thể giữ dữ liệu đó trong bộ đệm cho tới khi khoảng trống được lấp đầy.

Cơ chế này dựa trên **sequence number**, **acknowledgment number (ACK)**, bộ đệm nhận, bộ định thời truyền lại và các thuật toán phát hiện mất gói. Hiểu đúng các trường này giúp đọc packet capture, giải thích duplicate ACK, phân biệt timeout với fast retransmit và nhận diện vì sao một kết nối TCP có thể chậm dù đường truyền vẫn hoạt động.

Bài này thuộc chương **TCP và UDP** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ theo dõi số thứ tự theo byte, ACK tích lũy, SACK, retransmission timeout (RTO), RTT estimation, cửa sổ nhận và cửa sổ tắc nghẽn; sau đó phân tích một trace mất segment và quan sát kết nối bằng tcpdump hoặc Wireshark.

## 1. TCP cung cấp luồng byte có thứ tự

TCP không bảo toàn ranh giới giữa các lần gọi send hoặc write của ứng dụng. Nếu ứng dụng gửi hai lần, một lần 4 byte và một lần 6 byte, đầu nhận có thể đọc 10 byte trong một lần hoặc nhận thành nhiều lần đọc nhỏ hơn. TCP chỉ đảm bảo thứ tự byte trong luồng, không đảm bảo mỗi lần gửi tương ứng một segment hay một lần đọc.

Ví dụ ứng dụng gửi chuỗi:

~~~text
HELLO_WORLD
~~~

TCP có thể chia luồng thành các segment chứa những khoảng byte khác nhau. Mỗi segment mang sequence number để đầu nhận biết byte đầu tiên trong payload của segment đó. ACK cho biết byte tiếp theo mà đầu nhận đang mong đợi.

~~~mermaid
flowchart LR
    APP["Byte stream từ ứng dụng"] --> TCP["TCP chia thành các segment"]
    TCP --> NET["Mạng IP"]
    NET --> RX["TCP nhận, sắp xếp và kiểm tra"]
    RX --> STREAM["Byte stream đúng thứ tự"]
    STREAM --> APP2["Ứng dụng nhận dữ liệu"]
~~~

IP có thể làm mất, lặp hoặc đảo thứ tự datagram. TCP dùng sequence number và ACK để khôi phục luồng byte đúng thứ tự cho ứng dụng, miễn là kết nối còn có thể tiếp tục và việc truyền lại thành công.

## 2. Sequence number đánh số byte, không đánh số segment

Trường Sequence Number trong TCP header có độ dài 32 bit. Nó biểu diễn số thứ tự của **byte đầu tiên trong payload** của segment. Vì vậy:

- Nếu segment có payload dài 500 byte và sequence number là 1000, segment mang các byte có số thứ tự từ 1000 tới 1499.
- Byte kế tiếp có số thứ tự 1500.
- Segment tiếp theo nếu mang dữ liệu liên tục có thể bắt đầu ở sequence number 1500.

~~~mermaid
flowchart LR
    A["Segment 1<br/>SEQ = 1000<br/>500 byte"] --> B["Segment 2<br/>SEQ = 1500<br/>500 byte"]
    B --> C["Segment 3<br/>SEQ = 2000<br/>500 byte"]
~~~

Sequence number là số 32 bit nên không gian số thứ tự quay vòng theo modulo \(2^{32}\). TCP có các quy tắc so sánh số thứ tự theo modulo và giới hạn cửa sổ để phân biệt dữ liệu mới với dữ liệu cũ. Không nên so sánh sequence number như số nguyên không dấu thông thường trong mọi trường hợp gần điểm wrap-around.

### SYN và FIN cũng chiếm một vị trí sequence number

SYN và FIN không mang byte dữ liệu ứng dụng, nhưng mỗi cờ chiếm một đơn vị trong không gian sequence number:

- SYN tiêu thụ một số thứ tự khi mở kết nối.
- FIN tiêu thụ một số thứ tự khi đóng một nửa kết nối.
- Segment có payload dài N byte tiêu thụ N số thứ tự.
- ACK thuần không có SYN, FIN hoặc payload không làm tăng sequence number.

Vì vậy, sau khi gửi SYN với sequence number \(x\), byte dữ liệu đầu tiên thường bắt đầu ở \(x+1\). Tương tự, FIN được xác nhận bằng ACK có giá trị sequence number của FIN cộng một.

## 3. Initial Sequence Number và bắt tay ba bước

Mỗi đầu TCP chọn một **Initial Sequence Number (ISN)** cho chiều gửi của mình. ISN không nhất thiết bắt đầu từ 0; việc chọn ISN khó đoán giúp giảm rủi ro một segment cũ từ kết nối trước bị nhầm là dữ liệu của kết nối mới.

Ví dụ minh họa:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, SEQ=1000
    S-->>C: SYN+ACK, SEQ=7000, ACK=1001
    C->>S: ACK, SEQ=1001, ACK=7001
    Note over C,S: Hai chiều đã đồng bộ số thứ tự ban đầu
~~~

Diễn giải:

1. Client gửi SYN với ISN bằng 1000. SYN tiêu thụ một số thứ tự.
2. Server xác nhận SYN của client bằng ACK=1001, đồng thời gửi SYN của mình với ISN=7000.
3. Client xác nhận SYN của server bằng ACK=7001.
4. Byte dữ liệu đầu tiên client gửi có thể bắt đầu tại SEQ=1001; byte dữ liệu đầu tiên server gửi có thể bắt đầu tại SEQ=7001.

Sequence number và ACK number thuộc hai chiều độc lập. Trong một segment đi từ client tới server, SEQ mô tả byte trong chiều client gửi; ACK mô tả byte tiếp theo mà client mong đợi từ server.

## 4. ACK number là byte tiếp theo đang được mong đợi

TCP dùng **cumulative acknowledgment (ACK tích lũy)**. ACK number \(N\) có nghĩa đầu nhận đã nhận liên tục mọi byte trước \(N\) trong chiều dữ liệu tương ứng và đang mong đợi byte có sequence number \(N\).

Ví dụ:

- Nhận đầy đủ byte 1000 tới 1499.
- ACK gửi về có giá trị 1500.
- Nhận tiếp byte 1500 tới 1999.
- ACK tiếp theo có giá trị 2000.

~~~mermaid
sequenceDiagram
    participant A as Sender
    participant B as Receiver
    A->>B: DATA SEQ=1000, LEN=500
    B-->>A: ACK=1500
    A->>B: DATA SEQ=1500, LEN=500
    B-->>A: ACK=2000
~~~

ACK=2000 không chỉ xác nhận segment cuối cùng; nó xác nhận toàn bộ byte liên tục trước 2000 trong chiều đó. ACK tích lũy giúp sender biết một prefix liên tục của luồng đã được nhận.

ACK không nhất thiết được gửi ngay sau từng segment. TCP có thể trì hoãn ACK trong một khoảng ngắn, gộp xác nhận cho nhiều segment hoặc mang ACK trong segment dữ liệu đi chiều ngược lại (*piggybacking*). Các quy tắc ACK cụ thể còn phụ thuộc triển khai và tình trạng mạng.

## 5. Nhận dữ liệu sai thứ tự

Giả sử receiver đang mong đợi byte 1500. Nó nhận được segment bắt đầu tại 2000 trước khi segment chứa byte 1500 tới:

- Receiver biết đang thiếu khoảng byte 1500–1999.
- Dữ liệu từ 2000 trở đi có thể được giữ trong bộ đệm out-of-order.
- ACK tích lũy vẫn là 1500 vì prefix liên tục chưa được nối tiếp.
- Khi khoảng trống 1500–1999 tới, receiver có thể ghép dữ liệu đã đệm và tăng ACK vượt qua toàn bộ vùng liên tục đã nhận.

~~~mermaid
flowchart TD
    WANT["Receiver đang chờ byte 1500"] --> ARRIVE["Nhận segment SEQ=2000"]
    ARRIVE --> GAP["Phát hiện gap 1500-1999"]
    GAP --> BUFFER["Giữ dữ liệu 2000 trở đi trong buffer"]
    BUFFER --> DUP["Gửi ACK tích lũy = 1500"]
    DUP --> FILL["Segment 1500-1999 tới"]
    FILL --> MERGE["Ghép gap với dữ liệu đã đệm"]
    MERGE --> ADVANCE["ACK tiến tới byte tiếp theo chưa nhận"]
~~~

TCP không giao byte sai thứ tự cho ứng dụng như thể luồng đã hoàn chỉnh. Dữ liệu out-of-order được giữ lại cho tới khi có thể tạo thành luồng byte liên tục. Nếu bộ đệm hạn chế hoặc ứng dụng không đọc đủ nhanh, receiver có thể phải giảm cửa sổ nhận.

## 6. Duplicate ACK là gì?

Một **duplicate ACK** là ACK lặp lại cùng giá trị ACK number, thường cho thấy receiver vẫn đang chờ cùng một byte đầu tiên. Một nguyên nhân thường gặp là receiver nhận được các segment phía sau một khoảng trống.

Ví dụ receiver mong đợi byte 1500:

| Sự kiện | Dữ liệu nhận | ACK tích lũy |
|---|---|---:|
| 1 | Byte 1000–1499 | 1500 |
| 2 | Segment 1500–1999 bị mất | Không có dữ liệu mới tới |
| 3 | Byte 2000–2499 đến trước | 1500 |
| 4 | Byte 2500–2999 đến trước | 1500 |
| 5 | Byte 3000–3499 đến trước | 1500 |

Các ACK có giá trị 1500 lặp lại báo cho sender biết receiver đã thấy dữ liệu sau khoảng trống nhưng vẫn chưa thể xác nhận vượt qua byte 1499.

Duplicate ACK không chứng minh chắc chắn segment đã mất. Segment có thể chỉ bị trễ hoặc đảo thứ tự trên mạng. TCP cần cân bằng giữa phát hiện mất nhanh và tránh truyền lại không cần thiết.

## 7. Fast retransmit — truyền lại nhanh

Trong thuật toán TCP truyền thống, khi sender nhận **ba duplicate ACK** cho cùng một ACK number, nó thường suy luận segment chứa byte còn thiếu có khả năng đã bị mất và thực hiện **fast retransmit** mà không đợi RTO hết hạn.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: SEQ=1000, LEN=500
    R-->>S: ACK=1500
    S-xR: SEQ=1500, LEN=500 (bị mất)
    S->>R: SEQ=2000, LEN=500
    R-->>S: Duplicate ACK=1500 #1
    S->>R: SEQ=2500, LEN=500
    R-->>S: Duplicate ACK=1500 #2
    S->>R: SEQ=3000, LEN=500
    R-->>S: Duplicate ACK=1500 #3
    S->>R: Retransmit SEQ=1500, LEN=500
    R-->>S: ACK=3500
~~~

Trong ví dụ, receiver đã đệm các byte 2000–3499. Khi segment 1500–1999 được truyền lại và nhận thành công, prefix liên tục trở thành 1000–3499, nên ACK có thể tiến tới 3500.

Fast retransmit giảm thời gian chờ so với việc chỉ phát hiện mất bằng timeout. Tuy nhiên, quy tắc ba duplicate ACK là mô tả kinh điển của Reno/NewReno; các TCP stack hiện đại có thể kết hợp SACK, RACK, đo thời gian và thuật toán khác để nhận diện mất gói chính xác hơn.

## 8. Selective Acknowledgment (SACK)

ACK tích lũy chỉ cho biết prefix liên tục đã nhận. Nó không mô tả đầy đủ các vùng dữ liệu phía sau đã tới. **SACK** là TCP option cho phép receiver báo các block byte đã nhận ngoài vùng liên tục.

Ví dụ receiver đang thiếu byte 1500–1999 nhưng đã nhận byte 2000–3499:

~~~text
Cumulative ACK = 1500
SACK block = [2000, 3500)
~~~

Biên trái 2000 là byte đầu tiên trong block đã nhận; biên phải 3500 là byte ngay sau block đó. Sender có thể dùng thông tin SACK để biết chính xác vùng nào đã đến và vùng nào cần truyền lại, tránh gửi lại những block đã được receiver lưu.

SACK thường được thương lượng bằng TCP option SACK-Permitted trong bắt tay. Khi được cho phép, receiver có thể gửi SACK option trong các ACK sau đó. SACK không thay thế ACK tích lũy; nó bổ sung thông tin về dữ liệu đã nhận ngoài prefix liên tục.

SACK cải thiện hiệu quả khi nhiều segment bị mất trong cùng một cửa sổ dữ liệu. Sender vẫn cần quản lý dữ liệu chưa được xác nhận, retransmission và trạng thái congestion control.

## 9. Retransmission timeout (RTO)

Nếu sender không nhận được ACK tiến triển trong khoảng thời gian chờ, bộ định thời truyền lại có thể hết hạn. Sender thực hiện **retransmission timeout (RTO)** và truyền lại dữ liệu chưa được xác nhận theo thuật toán TCP.

RTO là cơ chế phát hiện mất dựa trên thời gian. Nó quan trọng khi:

- Segment cuối cùng của một burst bị mất nên không có segment phía sau để tạo duplicate ACK.
- Mất nhiều segment khiến duplicate ACK không đủ để kích hoạt fast retransmit.
- ACK phản hồi bị mất hoặc đường truyền tạm thời ngừng tiến triển.

Khi timeout xảy ra, sender thường retransmit dữ liệu chưa được xác nhận và áp dụng backoff để không tiếp tục bơm tải vào đường truyền đang có vấn đề.

~~~mermaid
flowchart TD
    SEND["Gửi segment chưa được ACK"] --> TIMER["Khởi động / theo dõi RTO"]
    TIMER --> ACK{"ACK tiến triển trước timeout?"}
    ACK -->|"Có"| UPDATE["Cập nhật trạng thái, tiếp tục gửi"]
    ACK -->|"Không"| EXPIRE["RTO hết hạn"]
    EXPIRE --> RETX["Truyền lại dữ liệu chưa xác nhận"]
    RETX --> BACKOFF["Tăng thời gian chờ theo exponential backoff"]
    BACKOFF --> TIMER
~~~

Không nên nhầm RTO với thời gian round-trip cố định. RTO được tính từ ước lượng RTT và độ biến động của RTT, có giới hạn và quy tắc điều chỉnh để tránh retransmit quá sớm hoặc chờ quá lâu.

## 10. Ước lượng RTT và tính RTO

**RTT (Round-Trip Time)** là thời gian từ khi sender truyền một segment tới khi nhận được ACK tương ứng. RTT thay đổi theo độ trễ mạng, hàng đợi router, đường đi, tải hệ thống và nhiều yếu tố khác.

TCP duy trì các ước lượng:

- **SRTT:** RTT trung bình được làm mượt.
- **RTTVAR:** độ biến động ước lượng của RTT.
- **RTO:** thời gian chờ trước khi coi dữ liệu chưa được xác nhận là có khả năng mất.

Một dạng công thức được mô tả trong RFC 6298:

\[
RTO=SRTT+\max(G,4\times RTTVAR)
\]

Trong đó \(G\) là độ phân giải đồng hồ của bộ định thời. Khi có mẫu RTT mới, SRTT và RTTVAR được cập nhật theo trọng số để không phản ứng quá mạnh với một mẫu đơn lẻ. Các giá trị khởi tạo, giới hạn tối thiểu và quy tắc backoff được xác định trong chuẩn và có thể có khác biệt triển khai.

### Vì sao dùng trung bình làm mượt?

Nếu RTT đo được lần lượt là 40 ms, 42 ms, 45 ms rồi đột ngột 110 ms, dùng đúng mẫu cuối làm timeout sẽ khiến RTO thay đổi quá mạnh. SRTT và RTTVAR kết hợp lịch sử gần đây để phản ánh xu hướng và độ dao động.

### Karn's algorithm

Khi một segment được truyền lại, sender có thể không biết ACK nhận được xác nhận bản gốc hay bản truyền lại. Vì vậy, thuật toán Karn tránh lấy mẫu RTT từ segment đã retransmit trong trường hợp không thể xác định ACK tương ứng. Nếu dùng timestamp option theo cách phù hợp, TCP có thể có thêm thông tin để phân biệt mẫu RTT.

## 11. Exponential backoff

Nếu một lần retransmission timeout lại không nhận được ACK tiến triển, sender không nên retransmit liên tục theo cùng khoảng chờ ngắn. TCP áp dụng **exponential backoff**, thường tăng gấp đôi RTO sau mỗi timeout liên tiếp cho cùng dữ liệu, cho tới giới hạn được triển khai.

Ví dụ minh họa nếu RTO ban đầu là 1 giây:

| Lần chờ | RTO minh họa |
|---:|---:|
| 1 | 1 s |
| 2 | 2 s |
| 3 | 4 s |
| 4 | 8 s |
| 5 | 16 s |

Đây là ví dụ số học để hiểu backoff, không phải khẳng định mọi kết nối luôn dùng RTO ban đầu 1 giây hoặc không có giới hạn khác. Mục đích là giảm tốc độ retransmit khi đường truyền chưa phục hồi, tránh làm tình trạng nghẽn tệ hơn.

## 12. RACK và phát hiện mất dựa trên thời gian

Ba duplicate ACK là tín hiệu hữu ích nhưng có thể bị trì hoãn bởi packet reordering hoặc không xuất hiện khi mất gói ở cuối burst. Một số TCP stack hiện đại dùng **RACK (Recent ACKnowledgment)** để suy luận mất gói từ thời điểm gửi và thời điểm nhận ACK của các dữ liệu được gửi sau.

Ý tưởng khái quát:

1. Sender ghi nhận thời điểm gửi các segment.
2. Khi nhận ACK cho dữ liệu gửi sau, sender biết dữ liệu đó đã vượt qua mạng và tới receiver.
3. Nếu segment cũ hơn vẫn chưa được ACK sau một ngưỡng thời gian phù hợp, nó có thể được coi là mất.
4. Sender retransmit vùng dữ liệu được xác định là mất.

RACK có thể phát hiện mất mà không phụ thuộc cứng vào đúng ba duplicate ACK. Một số triển khai kết hợp RACK với Tail Loss Probe (TLP) để thăm dò khi phần cuối của một burst có thể bị mất và chưa có ACK mới.

Các thuật toán phát hiện mất hiện đại thay đổi theo hệ điều hành và cấu hình. Khi đọc packet trace, không nên kết luận mọi retransmission đều phải được kích hoạt bởi ba duplicate ACK.

## 13. Receive window và flow control

TCP receiver quảng bá **receive window (rwnd)** để cho sender biết lượng dữ liệu chưa được xác nhận mà receiver còn có thể tiếp nhận. Cơ chế này bảo vệ bộ đệm nhận và ngăn sender gửi nhiều dữ liệu hơn khả năng receiver xử lý.

Nếu ứng dụng ở receiver đọc socket chậm, receive buffer có thể đầy. Receiver giảm cửa sổ quảng bá, thậm chí có thể quảng bá cửa sổ bằng 0. Sender phải tạm dừng gửi dữ liệu mới hoặc sử dụng cơ chế persist/probe theo quy tắc TCP để kiểm tra khi cửa sổ mở lại.

Window field trong TCP header có 16 bit. TCP Window Scale option cho phép biểu diễn cửa sổ hiệu dụng lớn hơn 65.535 byte bằng hệ số dịch được thương lượng trong bắt tay.

## 14. Congestion window và giới hạn lượng dữ liệu đang bay

Sender còn duy trì **congestion window (cwnd)** để điều chỉnh lượng dữ liệu chưa được xác nhận đang nằm trên mạng. cwnd thuộc cơ chế congestion control, giúp tránh làm quá tải mạng.

Lượng dữ liệu đang truyền nhưng chưa được ACK thường được gọi là **bytes in flight**. Trong mô hình đơn giản, sender bị giới hạn bởi giá trị nhỏ hơn giữa receive window và congestion window:

\[
\text{Bytes in flight}\leq\min(rwnd,cwnd)
\]

Giới hạn thực tế còn phụ thuộc dữ liệu chưa xác nhận, giới hạn gửi của ứng dụng, pacing, thuật toán congestion control và các quy tắc khác.

Phân biệt:

| Cơ chế | Bảo vệ ai / điều gì? | Tín hiệu chính |
|---|---|---|
| Flow control | Receiver và bộ đệm nhận | rwnd |
| Congestion control | Mạng và đường truyền | cwnd, loss, RTT/ECN tùy thuật toán |
| Retransmission | Tính tin cậy của luồng byte | ACK, duplicate ACK, SACK, RTO hoặc tín hiệu phát hiện mất khác |

Một receiver có thể còn nhiều buffer nhưng mạng đang nghẽn, khiến cwnd nhỏ. Ngược lại, mạng có thể còn năng lực nhưng receiver quảng bá rwnd nhỏ vì ứng dụng đọc chậm.

## 15. Fast recovery và congestion control

Mất gói thường là dấu hiệu có thể có tắc nghẽn, đặc biệt trong mạng IP truyền thống. Khi phát hiện mất, TCP không chỉ retransmit dữ liệu mà còn điều chỉnh tốc độ gửi theo thuật toán congestion control.

Trong mô hình Reno cổ điển:

- Slow start tăng cwnd nhanh khi khởi đầu hoặc sau một số sự kiện.
- Congestion avoidance tăng cwnd chậm hơn khi mạng đang hoạt động ổn định.
- Fast retransmit phản ứng với duplicate ACK.
- Fast recovery điều chỉnh cwnd để giảm tải nhưng tránh quay về khởi đầu hoàn toàn trong một số trường hợp.

Các thuật toán hiện đại như CUBIC hoặc BBR có cách điều khiển khác nhau. Vì vậy, không nên suy luận một giá trị cwnd cụ thể chỉ từ số duplicate ACK; cần biết thuật toán và trạng thái kết nối.

ECN (Explicit Congestion Notification) là một tín hiệu tắc nghẽn khác. Khi được hỗ trợ và thương lượng, mạng có thể đánh dấu gói thay vì chỉ báo tắc nghẽn qua mất gói; TCP receiver phản hồi bằng ECN-Echo và sender điều chỉnh theo quy tắc.

## 16. Phân biệt ACK, retransmission và dữ liệu ứng dụng

ACK là xác nhận ở tầng TCP rằng byte đã được TCP receiver nhận liên tục tới một vị trí nhất định. Nó **không đồng nghĩa**:

- Ứng dụng server đã đọc dữ liệu từ socket.
- Ứng dụng đã xử lý yêu cầu.
- Cơ sở dữ liệu đã commit giao dịch.
- Dữ liệu đã được ghi bền vững xuống đĩa.
- Người dùng cuối đã nhìn thấy kết quả.

Nếu ứng dụng cần biết giao dịch đã được xử lý, cần response hoặc acknowledgment ở tầng ứng dụng. Ví dụ, HTTP response 200 hoặc một message xác nhận trong giao thức nghiệp vụ có ý nghĩa khác ACK của TCP.

Retransmission cũng không có nghĩa ứng dụng nhận byte hai lần. TCP dùng sequence number để loại dữ liệu trùng và chỉ đưa luồng byte đúng thứ tự lên ứng dụng. Một segment gốc có thể đã tới nhưng ACK bị mất; sender retransmit và receiver nhận ra vùng byte đó đã có.

## 17. UDP khác TCP ở xác nhận và truyền lại

UDP cơ bản không có sequence number, ACK tích lũy, retransmission timer hay cơ chế truyền lại trong giao thức. UDP gửi datagram và không bảo đảm datagram tới nơi, tới đúng thứ tự hoặc chỉ xuất hiện một lần.

| Đặc điểm | TCP | UDP cơ bản |
|---|---|---|
| Sequence number | Có, đánh số byte trong luồng | Không có trong header UDP |
| ACK | Có, xác nhận byte đã nhận | Không có cơ chế ACK chuẩn trong UDP |
| Retransmission | TCP stack tự xử lý theo cơ chế tin cậy | Ứng dụng hoặc giao thức phía trên tự thiết kế nếu cần |
| Thứ tự dữ liệu | Cung cấp byte stream có thứ tự | Datagram có thể tới sai thứ tự |
| Duplicate suppression | TCP loại byte trùng theo sequence space | Ứng dụng tự xử lý nếu cần |
| Ranh giới thông điệp | Không bảo toàn ranh giới write/send | Giữ ranh giới datagram |

Ứng dụng dùng UDP có thể tự xây dựng ACK, sequence number, timeout và retransmission nếu yêu cầu. QUIC là ví dụ về giao thức truyền tải chạy trên UDP nhưng tự cung cấp stream tin cậy, ACK và truyền lại ở tầng QUIC; không nên nhầm tính năng của QUIC với UDP cơ bản.

## 18. Đọc một trace mất segment

Giả sử sau bắt tay, client đang gửi dữ liệu với sequence number đầu tiên là 1001. Mỗi segment trong ví dụ mang 500 byte:

| Thứ tự | Segment gửi | Kết quả tại mạng/receiver | ACK receiver |
|---:|---|---|---:|
| 1 | SEQ=1001, LEN=500 | Nhận byte 1001–1500 | 1501 |
| 2 | SEQ=1501, LEN=500 | Bị mất | Chưa có dữ liệu mới |
| 3 | SEQ=2001, LEN=500 | Tới ngoài thứ tự, được đệm | 1501 |
| 4 | SEQ=2501, LEN=500 | Tới ngoài thứ tự, được đệm | 1501 |
| 5 | SEQ=3001, LEN=500 | Tới ngoài thứ tự, được đệm | 1501 |
| 6 | Retransmit SEQ=1501, LEN=500 | Lấp khoảng trống | 3501 |

Ở bước 3–5, ACK=1501 lặp lại vì receiver vẫn thiếu byte bắt đầu tại 1501. Sender nhận ba duplicate ACK và có thể fast retransmit segment bị mất. Khi byte 1501–2000 tới, receiver đã có sẵn byte 2001–3500 nên ACK tích lũy tiến tới 3501.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: SEQ 1001 LEN 500
    R-->>S: ACK 1501
    S-xR: SEQ 1501 LEN 500 (lost)
    S->>R: SEQ 2001 LEN 500
    R-->>S: ACK 1501 (duplicate 1)
    S->>R: SEQ 2501 LEN 500
    R-->>S: ACK 1501 (duplicate 2)
    S->>R: SEQ 3001 LEN 500
    R-->>S: ACK 1501 (duplicate 3)
    S->>R: Retransmit SEQ 1501 LEN 500
    R-->>S: ACK 3501
~~~

Nếu không có đủ segment phía sau để tạo duplicate ACK, sender có thể phải dựa vào RTO, TLP hoặc thuật toán phát hiện mất khác. Nếu ACK của dữ liệu gốc bị mất, retransmission có thể xảy ra dù receiver đã nhận byte.

## 19. Quan sát sequence number và ACK bằng tcpdump

Trên Linux, tcpdump có thể quan sát header TCP của một kết nối. Ví dụ tạo lưu lượng HTTPS:

~~~bash
curl -I https://example.com/
~~~

Trong terminal khác, quan sát TCP port 443:

~~~bash
sudo tcpdump -nn -i any -S 'tcp port 443'
~~~

Ý nghĩa:

- -nn: không phân giải địa chỉ và port thành tên.
- -i any: nghe trên các interface mà hệ thống hỗ trợ.
- -S: hiển thị sequence number tuyệt đối thay vì số tương đối đã được tcpdump quy đổi.
- tcp port 443: lọc lưu lượng TCP có port nguồn hoặc đích là 443.

Nếu không có quyền sudo hoặc tcpdump chưa được cài, dùng Wireshark với capture interface phù hợp. HTTPS mã hóa payload nhưng sequence number, ACK number, TCP flags, window và một số option vẫn quan sát được trong packet header.

### Dùng Wireshark

1. Bắt đầu capture trên interface đang có lưu lượng.
2. Truy cập một website hoặc gọi API để tạo kết nối TCP.
3. Dùng display filter tcp để lọc packet TCP.
4. Chọn một packet, mở Transmission Control Protocol trong Packet Details.
5. Quan sát Sequence Number, Acknowledgment Number, Flags, Window và TCP options.
6. Dùng Follow TCP Stream để xem luồng dữ liệu đã được tái lắp ở mức ứng dụng khi nội dung không bị mã hóa hoặc khi Wireshark có khóa giải mã phù hợp.
7. Tìm các packet được đánh dấu Retransmission, Fast Retransmission, Duplicate ACK hoặc Out-of-Order nếu Wireshark nhận diện được.

Tên nhãn phân tích của Wireshark là heuristic dựa trên trace mà nó quan sát được. Một packet bị đánh dấu retransmission có thể là retransmission thật, nhưng packet reordering hoặc capture thiếu gói cũng có thể làm phân tích không chính xác.

## 20. Những nhầm lẫn thường gặp

1. **Cho rằng sequence number đánh số segment:** TCP đánh số byte; segment chỉ mang một khoảng byte.
2. **Cho rằng ACK=N xác nhận byte N:** ACK=N xác nhận prefix liên tục tới N-1 và đang mong đợi byte N.
3. **Cho rằng mỗi segment phải có một ACK riêng:** TCP có thể delayed ACK hoặc gộp ACK.
4. **Cho rằng duplicate ACK chứng minh chắc chắn mất gói:** dữ liệu có thể bị đảo thứ tự hoặc ACK bị lặp vì nguyên nhân khác.
5. **Cho rằng ba duplicate ACK là cách duy nhất phát hiện mất:** RTO, SACK, RACK và các cơ chế khác cũng tham gia.
6. **Cho rằng SACK thay thế cumulative ACK:** SACK bổ sung các block đã nhận; ACK tích lũy vẫn giữ vai trò xác nhận prefix liên tục.
7. **Cho rằng retransmission luôn có nghĩa bản gốc chưa tới:** ACK có thể bị mất hoặc trễ.
8. **Cho rằng TCP ACK nghĩa ứng dụng đã xử lý dữ liệu:** ACK xác nhận ở tầng TCP receiver.
9. **Đồng nhất receive window với congestion window:** rwnd bảo vệ receiver; cwnd điều khiển tải trên mạng.
10. **Cho rằng RTO là một hằng số cố định:** RTO được ước lượng từ RTT, độ biến động và quy tắc backoff.
11. **Cho rằng UDP tự truyền lại datagram:** UDP cơ bản không có ACK và retransmission.
12. **Cho rằng TCP retransmission làm ứng dụng nhận byte trùng:** TCP loại vùng byte trùng theo sequence number trước khi giao stream.

## 21. Ghi nhớ

TCP đánh số từng byte trong luồng bằng sequence number 32 bit. SYN và FIN mỗi cờ tiêu thụ một số thứ tự; payload dài N byte tiêu thụ N số thứ tự. ACK number là byte tiếp theo receiver đang mong đợi, vì vậy ACK tích lũy xác nhận toàn bộ prefix liên tục trước giá trị đó.

Khi nhận dữ liệu ngoài thứ tự, receiver có thể đệm và gửi duplicate ACK. Sender có thể dùng ba duplicate ACK để fast retransmit theo thuật toán cổ điển, dùng SACK để biết các block đã tới, hoặc dùng RTO và các cơ chế hiện đại như RACK/TLP để phát hiện mất. RTO dựa trên ước lượng RTT và backoff; receive window bảo vệ bộ đệm receiver, còn congestion window điều chỉnh lượng dữ liệu đưa vào mạng.

ACK TCP chỉ xác nhận byte đã tới TCP receiver, không xác nhận ứng dụng đã xử lý hoặc lưu bền vững. UDP cơ bản không cung cấp sequence number, ACK hay retransmission. **Khi phân tích kết nối, hãy đọc SEQ, ACK, độ dài payload, cửa sổ và thời điểm packet cùng nhau để xác định dữ liệu nào đã tới, khoảng nào còn thiếu và cơ chế nào có thể kích hoạt truyền lại.**
