# RTT, thời gian chờ truyền lại và bộ định thời

Khi gửi dữ liệu qua mạng, bên gửi không thể giả định mọi gói tin sẽ tới nơi ngay lập tức. Gói tin có thể bị trễ do hàng đợi, mất trên đường truyền hoặc bị ACK quay về chậm. TCP cần quyết định khi nào nên gửi lại dữ liệu chưa được xác nhận. Nếu chờ quá lâu, kết nối phục hồi chậm; nếu chờ quá ngắn, TCP có thể truyền lại một segment vốn vẫn đang trên đường tới đích, làm tăng tải mạng.

Ba khái niệm liên quan chặt chẽ là **RTT (Round-Trip Time)**, **RTO (Retransmission Timeout)** và **timer (bộ định thời)**. RTT là thời gian đo được từ lúc gửi một segment tới lúc nhận ACK tương ứng. RTO là khoảng thời gian TCP ước lượng nên chờ trước khi coi segment chưa được xác nhận có khả năng đã mất và truyền lại. Timer là cơ chế theo dõi khoảng chờ đó trong ngăn xếp TCP.

TCP không đơn giản lấy RTT gần nhất làm RTO. Theo cách ước lượng trong RFC 6298, TCP duy trì RTT trung bình làm mượt (SRTT) và độ biến thiên RTT (RTTVAR), rồi tính RTO từ cả hai. Khi timeout xảy ra, TCP tăng gấp đôi RTO (exponential backoff) để giảm tốc độ retransmission trong điều kiện mạng có thể đang tắc nghẽn.

Bài này thuộc chương **TCP và UDP** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ đo RTT, tính SRTT/RTTVAR/RTO, theo dõi vòng đời retransmission timer, hiểu Karn's algorithm và exponential backoff, phân biệt RTO với fast retransmit và các timer TCP khác, rồi quan sát trạng thái kết nối bằng công cụ Linux.

## 1. RTT, RTO và timer khác nhau thế nào?

| Khái niệm | Ý nghĩa | Trả lời câu hỏi |
|---|---|---|
| RTT | Thời gian khứ hồi đo từ sender tới ACK quay lại | Một lần gửi và xác nhận mất bao lâu? |
| SRTT | Ước lượng RTT trung bình có làm mượt | RTT gần đây thường ở mức nào? |
| RTTVAR | Ước lượng độ dao động của RTT | RTT thay đổi nhiều hay ít? |
| RTO | Khoảng chờ trước khi retransmit | Chờ bao lâu mà chưa có ACK thì xử lý như mất gói? |
| Retransmission timer | Timer theo dõi dữ liệu TCP chưa được ACK | Khi nào timer hết hạn? |

RTT là số đo; RTO là quyết định timeout dựa trên số đo và độ biến thiên. RTO thường lớn hơn RTT vì phải chừa khoảng an toàn cho dao động và độ trễ bất thường.

Ví dụ, nếu RTT đo được gần 100 ms, RTO không nhất thiết bằng 100 ms. Nếu RTT dao động mạnh hoặc timer có độ phân giải thô, RTO có thể lớn hơn đáng kể. Mục tiêu là cân bằng giữa phục hồi mất gói và tránh retransmit quá sớm.

## 2. Một lần đo RTT diễn ra như thế nào?

TCP sender gửi segment chứa dữ liệu mới và ghi nhận thời điểm gửi. Khi nhận ACK xác nhận byte tương ứng, sender có thể tính một RTT sample từ chênh lệch thời gian.

~~~mermaid
sequenceDiagram
    participant A as TCP sender
    participant N as Mạng
    participant B as TCP receiver
    A->>N: Segment chứa dữ liệu
    N->>B: Chuyển segment
    B->>N: ACK xác nhận byte
    N->>A: Chuyển ACK
    Note over A: RTT sample = thời điểm nhận ACK - thời điểm gửi
~~~

RTT sample được đo ở sender. Nó bao gồm nhiều thành phần: thời gian truyền trên đường đi, thời gian xếp hàng ở router/switch, thời gian xử lý ở receiver, thời gian ACK quay về và các yếu tố khác. RTT không nhất thiết bằng hai lần one-way delay vì đường đi và tải hai chiều có thể không đối xứng.

## 3. Điều gì làm RTT thay đổi?

RTT không phải hằng số. Các nguyên nhân phổ biến:

- Khoảng cách địa lý và số hop trên đường truyền.
- Tốc độ truyền và kích thước segment.
- Queueing delay tại router, switch, modem hoặc thiết bị đầu cuối.
- Mức tải của đường truyền và các luồng cạnh tranh.
- Scheduling delay trong hệ điều hành và thời gian xử lý ở endpoint.
- Delayed ACK ở TCP receiver.
- Wi-Fi retransmission hoặc các tầng liên kết phải truyền lại frame.
- Route thay đổi hoặc đường đi bất đối xứng.

Một kết nối LAN nhàn rỗi có thể có RTT ổn định thấp. Khi đường truyền bận, queueing delay có thể làm RTT tăng và dao động. TCP phải thích nghi với thay đổi đó thay vì dùng một timeout cố định cho mọi mạng.

## 4. Vì sao không dùng RTT sample gần nhất làm RTO?

Giả sử RTT gần đây lần lượt là 40 ms, 45 ms, 42 ms, 180 ms rồi 43 ms. Nếu RTO luôn bằng sample mới nhất, sau sample 180 ms timeout có thể bị đặt quá dài; sau sample 43 ms timeout có thể lại quá ngắn nếu đường truyền vẫn còn biến động.

Một RTT sample đơn lẻ cũng có thể bị ảnh hưởng bởi:

- Một hàng đợi mạng tạm thời.
- ACK bị trì hoãn.
- CPU receiver bị bận.
- Route vừa thay đổi.
- Nhiễu đo hoặc độ phân giải timer.

TCP dùng bộ lọc làm mượt để phản ánh xu hướng RTT, đồng thời theo dõi độ biến thiên. RTO vì vậy không phản ứng quá mạnh với một sample đơn lẻ nhưng vẫn tăng khi RTT biến động.

## 5. SRTT — RTT trung bình có làm mượt

**SRTT (Smoothed Round-Trip Time)** là ước lượng RTT được cập nhật từ các sample mới. Nó dùng trung bình mũ có trọng số (exponential weighted moving average), trong đó sample mới có ảnh hưởng nhưng lịch sử vẫn được giữ lại.

Khi đã có một SRTT trước đó:

\[
SRTT_{\text{new}}=(1-\alpha)\times SRTT_{\text{old}}+\alpha\times R
\]

Trong đó:

- \(R\) là RTT sample mới.
- \(\alpha\) là hệ số làm mượt; RFC 6298 dùng \(\alpha=1/8\).
- SRTT cũ có trọng số \(7/8\), sample mới có trọng số \(1/8\).

Do đó SRTT không nhảy ngay tới sample mới. Nếu RTT tăng đột ngột, SRTT tăng dần; nếu RTT giảm, SRTT cũng giảm dần.

## 6. RTTVAR — độ biến thiên RTT

**RTTVAR (RTT Variation)** ước lượng mức khác biệt giữa RTT sample mới và SRTT. Giá trị càng lớn thì RTT càng dao động và RTO cần có thêm khoảng dự phòng.

Với sample mới \(R\), công thức cập nhật:

\[
RTTVAR_{\text{new}}=(1-\beta)\times RTTVAR_{\text{old}}+
\beta\times |SRTT_{\text{old}}-R|
\]

RFC 6298 dùng \(\beta=1/4\). Lưu ý RTTVAR được cập nhật bằng **SRTT cũ**, trước khi cập nhật SRTT với sample mới. Nếu dùng SRTT mới trong trị tuyệt đối, kết quả sẽ khác.

RTTVAR không phải phương sai thống kê theo định nghĩa chia cho số mẫu; đây là bộ ước lượng độ biến thiên dùng trong thuật toán RTO.

## 7. Công thức tính RTO theo RFC 6298

Sau khi có SRTT và RTTVAR:

\[
\boxed{RTO=SRTT+\max(G,4\times RTTVAR)}
\]

Trong đó \(G\) là độ phân giải của clock/timer được dùng để đo và kích hoạt timeout. Thành phần \(4\times RTTVAR\) tạo khoảng dự phòng theo độ dao động; \(\max(G,\ldots)\) bảo đảm phần dự phòng không nhỏ hơn độ phân giải timer.

Nếu RTT rất ổn định, RTTVAR nhỏ và phần dự phòng có thể do G chi phối. Nếu RTT dao động mạnh, RTTVAR lớn làm RTO tăng.

~~~mermaid
flowchart TD
    SAMPLE["RTT sample mới"] --> SR["Cập nhật SRTT"]
    SAMPLE --> VAR["Cập nhật RTTVAR bằng SRTT cũ"]
    SR --> RTO["RTO = SRTT + max(G, 4 × RTTVAR)"]
    VAR --> RTO
    RTO --> FLOOR["Áp dụng giới hạn tối thiểu theo RFC"]
    FLOOR --> TIMER["Khởi động / đặt lại retransmission timer"]
~~~

## 8. Khởi tạo bộ ước lượng với RTT sample đầu tiên

Khi chưa có RTT sample trước đó, TCP khởi tạo:

\[
SRTT=R
\]

\[
RTTVAR=R/2
\]

Sau đó:

\[
RTO=SRTT+\max(G,4\times RTTVAR)
\]

Ví dụ sample đầu tiên là 600 ms:

\[
SRTT=600\text{ ms},\quad RTTVAR=300\text{ ms}
\]

Nếu \(G=1\) ms:

\[
RTO=600+\max(1,1200)=1800\text{ ms}
\]

RTO ban đầu của một kết nối trước khi có RTT sample được RFC 6298 khuyến nghị đặt là 1 giây. Sau khi có sample, RTO được tính từ bộ ước lượng và các giới hạn áp dụng.

## 9. Ví dụ cập nhật SRTT, RTTVAR và RTO

Giả sử RTT sample đầu tiên là 600 ms, sample thứ hai là 700 ms. Dùng \(\alpha=1/8\), \(\beta=1/4\), \(G=1\) ms.

**Sau sample thứ nhất:**

\[
SRTT_1=600\text{ ms}
\]

\[
RTTVAR_1=600/2=300\text{ ms}
\]

\[
RTO_1=600+\max(1,4\times300)=1800\text{ ms}
\]

**Sau sample thứ hai \(R=700\) ms:**

Trước tiên cập nhật RTTVAR bằng SRTT cũ:

\[
RTTVAR_2=0.75\times300+0.25\times|600-700|
=250\text{ ms}
\]

Sau đó cập nhật SRTT:

\[
SRTT_2=0.875\times600+0.125\times700
=612.5\text{ ms}
\]

RTO mới:

\[
RTO_2=612.5+\max(1,4\times250)
=1612.5\text{ ms}
\]

RTT sample tăng từ 600 lên 700 ms, nhưng SRTT chỉ tăng lên 612.5 ms. RTTVAR giảm từ 300 xuống 250 ms vì sample mới không cách SRTT cũ quá xa. RTO phản ánh cả mức RTT lẫn độ biến thiên.

## 10. Giới hạn tối thiểu và tối đa của RTO

RFC 6298 đưa ra các khuyến nghị để tránh RTO quá nhỏ hoặc quá lớn:

- Trước khi có RTT sample, initial RTO được khuyến nghị đặt ở 1 giây.
- Khi tính RTO, nếu kết quả nhỏ hơn 1 giây thì SHOULD làm tròn lên 1 giây.
- TCP có thể áp dụng giới hạn trên; RFC khuyến nghị giá trị tối đa không nên lớn hơn 60 giây.

Các giới hạn này là hướng dẫn cho TCP RTO theo RFC 6298; hệ điều hành và phiên bản TCP có thể có chi tiết triển khai hoặc cơ chế bổ sung. Không nên suy ra RTO của mọi socket luôn chính xác bằng 1 giây: RTO có thể lớn hơn 1 giây khi RTT và RTTVAR đủ lớn, hoặc đã được backoff sau timeout.

## 11. Retransmission timer theo dõi dữ liệu nào?

TCP cung cấp luồng byte tin cậy. Sender lưu dữ liệu đã gửi nhưng chưa được ACK trong vùng lưu trữ retransmission. Timer TCP thường theo dõi phần dữ liệu cũ nhất còn outstanding, tức byte/segment đầu tiên chưa được xác nhận.

~~~mermaid
flowchart LR
    APP["Ứng dụng gửi byte"] --> SEND["TCP gửi segment"]
    SEND --> FLIGHT["Dữ liệu đang outstanding"]
    FLIGHT --> ACK{"ACK mới xác nhận dữ liệu?"}
    ACK -->|"Có, còn dữ liệu chưa ACK"| RESTART["Đặt lại timer cho dữ liệu cũ nhất còn lại"]
    ACK -->|"Đã ACK hết"| STOP["Dừng retransmission timer"]
    ACK -->|"Không có ACK trước hạn"| EXPIRE["RTO hết hạn"]
    EXPIRE --> RETX["Truyền lại segment cũ nhất chưa ACK"]
~~~

TCP dùng ACK tích lũy (cumulative ACK): ACK number thường chỉ byte kế tiếp mà receiver mong đợi. Khi ACK tiến lên, một dải byte đã được xác nhận và không cần retransmit nữa. Nếu vẫn còn dữ liệu outstanding, timer tiếp tục theo dõi phần chưa được ACK.

## 12. Vòng đời retransmission timer

Theo mô hình timer trong RFC 6298, có thể tóm tắt:

1. Khi sender gửi dữ liệu mới và retransmission timer chưa chạy, khởi động timer cho dữ liệu outstanding.
2. Khi nhận ACK xác nhận dữ liệu mới, nếu không còn dữ liệu outstanding thì dừng timer.
3. Nếu vẫn còn dữ liệu outstanding, đặt lại timer để theo dõi phần dữ liệu cũ nhất chưa được xác nhận.
4. Nếu timer hết hạn, truyền lại segment cũ nhất chưa được ACK.
5. Sau timeout, tăng RTO theo exponential backoff và khởi động lại timer.

ACK trùng lặp không xác nhận byte mới nên không được xem giống ACK tiến lên. Các cơ chế fast retransmit có thể xử lý mất gói trước khi RTO hết hạn.

## 13. Khi RTO hết hạn, TCP làm gì?

Khi retransmission timer hết hạn:

- Sender coi segment cũ nhất chưa được xác nhận có khả năng đã mất.
- Sender truyền lại dữ liệu tương ứng.
- RTO được nhân đôi để lần chờ tiếp theo dài hơn.
- Timer được khởi động lại cho dữ liệu outstanding.
- TCP áp dụng phản ứng congestion control phù hợp với timeout.

Timeout không chứng minh chắc chắn segment đã mất. ACK có thể chỉ bị trễ hoặc bị mất trên đường về. TCP chọn retransmit vì đã chờ lâu hơn mức dự kiến có thể chấp nhận.

## 14. Exponential backoff

Nếu retransmit mà vẫn không nhận ACK, việc retransmit liên tục với cùng một khoảng chờ có thể làm mạng đang tắc nghẽn nặng hơn. TCP vì vậy tăng gấp đôi RTO sau mỗi lần timeout:

\[
RTO_{\text{next}}=\min(2\times RTO_{\text{current}},RTO_{\max})
\]

Ví dụ với RTO ban đầu 1 giây và giả sử giới hạn trên 60 giây:

| Lần chờ | RTO |
|---|---:|
| Lần đầu | 1 giây |
| Timeout thứ nhất | 2 giây |
| Timeout thứ hai | 4 giây |
| Timeout thứ ba | 8 giây |
| Timeout thứ tư | 16 giây |
| Timeout thứ năm | 32 giây |
| Lần tiếp theo | 60 giây nếu áp dụng trần 60 giây |

~~~mermaid
flowchart TD
    T1["RTO = 1 s"] -->|"Timeout"| T2["RTO = 2 s"]
    T2 -->|"Timeout"| T3["RTO = 4 s"]
    T3 -->|"Timeout"| T4["RTO = 8 s"]
    T4 -->|"Timeout"| T5["RTO = 16 s"]
    T5 -->|"Timeout"| T6["RTO tiếp tục tăng tới giới hạn"]
~~~

Exponential backoff làm giảm tần suất gửi lại khi đường truyền không phản hồi. Khi có RTT sample mới hợp lệ, TCP có thể tính lại RTO từ SRTT và RTTVAR; không nên lập tức xóa tác động backoff chỉ vì nhận một ACK không thể dùng làm RTT sample.

## 15. Karn's algorithm và RTT sample mơ hồ

Giả sử sender gửi segment X, không nhận ACK trước RTO và truyền lại X. Sau đó ACK cho X tới. ACK này có thể là phản hồi của:

- Bản gửi đầu tiên bị trễ.
- Bản retransmission vừa tới nơi.

Sender không biết ACK thuộc lần gửi nào. Nếu lấy thời gian từ lần gửi đầu hoặc lần gửi lại làm RTT sample, phép đo có thể sai.

**Karn's algorithm** quy định không lấy RTT sample từ segment đã retransmit khi không thể xác định ACK thuộc bản gửi nào. Điều này tránh làm sai SRTT và RTO.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment X lần 1
    Note over S: Không nhận ACK trước RTO
    S->>R: Retransmit X lần 2
    R-->>S: ACK cho X
    Note over S: Không biết ACK xác nhận lần 1 hay lần 2
    Note over S: Bỏ qua RTT sample mơ hồ theo Karn
~~~

Karn's algorithm đặc biệt quan trọng sau retransmission timeout. Nếu sample mơ hồ được đưa vào bộ ước lượng, RTO có thể bị tính sai và tạo thêm retransmission không cần thiết.

## 16. TCP timestamps và đo RTT sau retransmission

TCP Timestamp option (được mô tả trong RFC 7323) có thể giúp xác định ACK tương ứng với lần truyền nào thông qua timestamp được echo lại. Khi thông tin timestamp đủ để loại bỏ sự mơ hồ, sender có thể lấy RTT sample ngay cả khi segment đã được retransmit.

Không phải mọi kết nối TCP đều bật timestamps. Nếu không có thông tin phân biệt lần truyền, vẫn phải tuân theo nguyên tắc Karn và bỏ sample mơ hồ.

Timestamp TCP còn có mục đích hỗ trợ PAWS (Protection Against Wrapped Sequence numbers); việc đo RTT là một ứng dụng khác của timestamp option.

## 17. RTO và fast retransmit khác nhau

TCP có thể phát hiện mất segment trước khi retransmission timer hết hạn:

- **Fast retransmit:** sender nhận đủ duplicate ACK cho thấy receiver đang thiếu một đoạn byte nhưng vẫn nhận được dữ liệu phía sau. Cách triển khai truyền thống thường dùng ngưỡng ba duplicate ACK.
- **RTO retransmission:** timer hết hạn vì không nhận được ACK tiến lên trong khoảng chờ.

| Tiêu chí | Fast retransmit | RTO |
|---|---|---|
| Tín hiệu | Duplicate ACK hoặc thông tin SACK/loss detection | Timer hết hạn |
| Thời điểm | Có thể sớm hơn RTO | Sau khi hết khoảng chờ |
| Phản ứng | Retransmit segment bị nghi mất và xử lý congestion recovery | Retransmit dữ liệu cũ nhất chưa ACK và backoff RTO |
| Điểm yếu | Có thể bị ảnh hưởng bởi packet reordering | Phục hồi chậm nếu RTO dài |

~~~mermaid
flowchart TD
    LOSS["Có segment bị mất"] --> DUP["Các segment sau tới receiver"]
    DUP --> ACKS["Receiver gửi duplicate ACK / SACK"]
    ACKS --> FAST{"Đủ tín hiệu phát hiện sớm?"}
    FAST -->|"Có"| FR["Fast retransmit"]
    FAST -->|"Không"| TIMER["Chờ retransmission timer"]
    TIMER --> RTO["RTO hết hạn và retransmit"]
~~~

Fast retransmit và RTO bổ sung cho nhau. Nếu mất nhiều segment hoặc không có đủ dữ liệu phía sau để tạo duplicate ACK, RTO vẫn là cơ chế phục hồi dự phòng.

## 18. Packet reordering có thể gây retransmission giả

Mạng có thể làm các segment tới receiver không đúng thứ tự gửi. Receiver nhận segment phía sau nhưng vẫn chờ byte bị thiếu nên gửi duplicate ACK. Sender có thể nhầm reordering với loss và retransmit sớm.

Các cơ chế như SACK (Selective Acknowledgment) giúp receiver báo rõ các block dữ liệu đã nhận ngoài thứ tự. TCP loss recovery có thể dùng SACK để quyết định segment nào cần retransmit. Tuy vậy, reordering vẫn là thách thức cho việc phát hiện loss.

RTO được tính đủ thận trọng để tránh quá nhạy với một khoảng trễ ngắn, nhưng RTO quá dài sẽ làm phục hồi chậm khi thực sự mất gói.

## 19. Delayed ACK ảnh hưởng RTT như thế nào?

TCP receiver có thể trì hoãn ACK trong một khoảng ngắn để giảm số lượng ACK hoặc kết hợp ACK với dữ liệu gửi ngược chiều. Delayed ACK làm RTT sample ở sender bao gồm cả thời gian receiver chờ trước khi gửi ACK.

Delayed ACK không đồng nghĩa ACK bị mất. Sender phải tính đến hành vi này trong bộ ước lượng RTT. Một số tương tác giữa delayed ACK và thuật toán gửi dữ liệu có thể làm tăng latency, đặc biệt với workload gửi ít dữ liệu hoặc request/response nhỏ.

## 20. RTO và congestion control

Timeout là tín hiệu mạnh cho thấy mạng có thể đang tắc nghẽn hoặc mất kết nối. Nếu sender cứ retransmit với tốc độ cũ, nó có thể làm queue và loss tăng thêm.

Vì vậy TCP kết hợp RTO với congestion control:

- Giảm tốc độ gửi hoặc cửa sổ tắc nghẽn theo thuật toán đang dùng.
- Retransmit dữ liệu chưa được xác nhận.
- Dùng exponential backoff cho timer.
- Tăng tốc trở lại thận trọng khi ACK mới cho thấy dữ liệu đã đi qua mạng.

RTO không chỉ là “đồng hồ để thử lại”. Nó là một phần của cơ chế tin cậy và kiểm soát tải mạng. Cách cập nhật congestion window cụ thể phụ thuộc thuật toán TCP và phiên bản hệ điều hành; không nên áp dụng một con số cố định cho mọi triển khai hiện đại.

## 21. Phân biệt retransmission timer với các TCP timer khác

TCP có nhiều timer phục vụ mục đích khác nhau:

| Timer | Mục đích |
|---|---|
| Retransmission timer (RTO) | Phát hiện dữ liệu đã gửi nhưng chưa được ACK |
| Persist timer / zero-window probing | Thăm dò khi receiver quảng bá receive window bằng 0 |
| Keepalive timer | Kiểm tra peer trên kết nối idle nếu ứng dụng bật keepalive |
| TIME-WAIT timer | Giữ trạng thái TIME-WAIT để xử lý segment cũ và đóng kết nối an toàn |
| Delayed ACK timer | Giới hạn thời gian receiver trì hoãn ACK |

Không dùng RTO để giải thích mọi lần socket chờ. Ví dụ receiver quảng bá cửa sổ bằng 0 thì sender không thể gửi thêm dữ liệu mới dù mạng vẫn hoạt động; persist mechanism thăm dò việc cửa sổ mở lại. Đây không phải mất ACK của segment đang outstanding.

## 22. Socket timeout và application deadline không phải TCP RTO

Ứng dụng có thể đặt timeout cho thao tác đọc/ghi socket hoặc đặt deadline cho toàn bộ request. Những giá trị này có mục đích khác RTO:

- TCP RTO điều khiển thời điểm retransmit dữ liệu ở tầng TCP.
- SO_RCVTIMEO/SO_SNDTIMEO có thể giới hạn thời gian một số lời gọi socket blocking chờ I/O.
- poll/select/epoll timeout giới hạn thời gian chờ sự kiện.
- Application deadline giới hạn tổng thời gian ứng dụng cho phép một request hoàn tất.

Một request có thể hết deadline ứng dụng dù TCP chưa retransmit lần nào. Ngược lại, TCP có thể retransmit vài lần trong khi ứng dụng vẫn đang chờ. Ứng dụng nên truyền deadline xuyên suốt các tầng và tránh để mỗi lần retry tự đặt lại timeout toàn phần.

## 23. Bộ định thời trong hệ điều hành

Timer là cơ chế yêu cầu kernel đánh thức hoặc chạy một hành động khi một khoảng thời gian hoặc deadline tới hạn. Trong thực tế, timer thường không bảo đảm callback chạy đúng tuyệt đối tại thời điểm đặt:

- Clock có độ phân giải hữu hạn.
- Kernel có thể gom timer để tiết kiệm năng lượng.
- CPU có thể đang bận hoặc hệ thống chịu tải cao.
- Scheduler có thể chỉ chạy thread sau thời điểm timer hết hạn.
- Timer interrupt và xử lý softirq có thể bị trễ.

Do đó, timeout là ngưỡng thời gian để xử lý, không phải cam kết thời gian thực cứng. Một timer đặt 100 ms có thể được xử lý muộn hơn 100 ms nếu hệ thống bận.

## 24. Monotonic clock và wall clock

Khi đo thời gian trôi qua hoặc tính deadline, nên dùng clock monotonic. Wall clock có thể thay đổi do đồng bộ NTP, người dùng chỉnh giờ hoặc điều chỉnh timezone.

| Loại clock | Đặc điểm | Dùng khi |
|---|---|---|
| Wall clock / realtime | Biểu diễn ngày giờ lịch; có thể nhảy | Ghi timestamp sự kiện |
| Monotonic clock | Tăng đơn điệu, không lùi do chỉnh giờ lịch | Đo duration, timeout và deadline |
| CPU time clock | Đo thời gian CPU của process/thread | Phân tích thời gian CPU tiêu thụ |

Với timeout 5 giây, hãy tính deadline tuyệt đối bằng monotonic clock rồi mỗi lần thức dậy tính thời gian còn lại. Cách này tránh việc mỗi lần EINTR hoặc event loop wakeup lại bắt đầu một timeout 5 giây mới, khiến tổng thời gian chờ vượt dự kiến.

## 25. Timer granularity và scheduling jitter

Timer granularity là độ phân giải thời gian mà hệ thống dùng để quản lý timeout. Một hệ thống có high-resolution timer có thể quản lý deadline nhỏ hơn một tick truyền thống, nhưng thời điểm thực thi vẫn chịu scheduling jitter.

Các yếu tố:

- Kernel configuration và timer implementation.
- Tần suất timer interrupt hoặc cách dùng high-resolution timer.
- CPU idle state và thời gian đánh thức CPU.
- Tải hệ thống, interrupt và softirq.
- Cách runtime hoặc event loop gom nhiều timer.

Độ phân giải cao không đồng nghĩa callback luôn chạy đúng hạn. Trong đo lường mạng, cần phân biệt RTT thực tế, độ trễ xử lý ACK và sai số do clock/timer ở endpoint.

## 26. Timer bị hủy và race giữa ACK với timeout

Có thể ACK tới gần như cùng lúc retransmission timer hết hạn. Kernel phải phối hợp xử lý ACK và timer sao cho không retransmit dữ liệu đã được xác nhận hoặc làm hỏng trạng thái retransmission.

Ở mức khái niệm:

1. ACK tiến lên và xác nhận dữ liệu outstanding.
2. Kernel cập nhật send state và điều chỉnh/hủy timer tương ứng.
3. Nếu timeout callback cũng đang được xử lý, kernel phải kiểm tra lại trạng thái dữ liệu outstanding trước khi retransmit.

Timer không nên được hiểu là một thread độc lập tự gửi lại dữ liệu mà không kiểm tra trạng thái kết nối. Việc xử lý timer và ACK được đồng bộ trong TCP stack.

## 27. UDP không có retransmission timer tích hợp

UDP cung cấp datagram không kết nối, không đảm bảo giao nhận, thứ tự hoặc loại bỏ trùng lặp. UDP không có ACK và RTO ở tầng giao thức cơ bản.

Nếu ứng dụng cần độ tin cậy trên UDP, ứng dụng hoặc giao thức tầng trên phải thiết kế:

- Sequence number hoặc request ID.
- ACK hoặc phản hồi xác nhận.
- Timeout chờ phản hồi.
- Quy tắc retransmission.
- Exponential backoff và jitter.
- Giới hạn số lần thử và deadline tổng.
- Phát hiện duplicate để không thực hiện side effect hai lần.
- Congestion control phù hợp với đường truyền.

~~~mermaid
sequenceDiagram
    participant A as UDP application A
    participant N as IP network
    participant B as UDP application B
    A->>N: Datagram + request ID
    N->>B: Datagram
    B->>N: ACK / response
    N--xA: ACK bị mất
    Note over A: Timeout ở tầng ứng dụng
    A->>N: Retransmit cùng request ID
    N->>B: Datagram lặp
    Note over B: Kiểm tra request ID để tránh xử lý side effect lần hai
    B->>N: Gửi lại response
~~~

Nếu ứng dụng chỉ gửi UDP một chiều và không có phản hồi, nó không có RTT sample kiểu ACK để tính RTO. Khi đó timeout chỉ có ý nghĩa nếu giao thức ứng dụng định nghĩa sự kiện phản hồi cần chờ.

## 28. Thiết kế retry trên UDP và ở tầng ứng dụng

Một chiến lược retry cần xác định:

1. Timeout ban đầu.
2. Hệ số backoff, thường tăng theo lũy thừa.
3. Jitter ngẫu nhiên để nhiều client không retry đồng loạt.
4. Số lần retry tối đa hoặc deadline tổng.
5. Request ID ổn định để server nhận biết bản gửi lặp.
6. Cách xử lý response đến muộn sau khi client đã timeout.
7. Congestion control và giới hạn tốc độ gửi.

Ví dụ một chính sách minh họa:

~~~text
timeout = 500 ms
for attempt in 1..4:
    send(request_id, payload)
    wait for response until deadline
    if response arrives:
        return success
    timeout = min(timeout * 2, 4000 ms)
    add random jitter
return timeout_error
~~~

Không sao chép nguyên xi RTO TCP cho mọi ứng dụng UDP. Ứng dụng cần chọn timeout phù hợp với SLA, RTT dự kiến, mức biến thiên, tải server và tính chất thao tác.

## 29. Idempotency và duplicate request

Khi client timeout, nó không biết server chưa nhận request, đã nhận nhưng chưa xử lý, hay đã xử lý xong nhưng response bị mất. Gửi lại request có thể tạo side effect trùng lặp.

Các cách giảm rủi ro:

- Dùng request ID duy nhất và lưu kết quả xử lý theo ID.
- Thiết kế thao tác idempotent nếu có thể.
- Server kiểm tra ID trùng trước khi thực hiện side effect.
- Có thời hạn lưu deduplication record phù hợp.
- Xác định rõ client xử lý response đến muộn như thế nào.

Timeout không đồng nghĩa thao tác phía server đã thất bại. Đây là điểm quan trọng trong thanh toán, tạo đơn hàng, gửi email hoặc cập nhật dữ liệu.

## 30. QUIC và PTO không phải TCP RTO

QUIC chạy trên UDP nhưng tự cung cấp ACK, loss detection và congestion control ở tầng giao thức. QUIC dùng các khái niệm như RTT estimator và Probe Timeout (PTO). PTO được dùng để gửi probe khi chưa nhận ACK trong thời gian dự kiến; nó có quy tắc riêng, không nên gọi đơn giản là TCP RTO.

Ví dụ này cho thấy UDP không có reliability tích hợp, nhưng giao thức chạy trên UDP có thể tự xây dựng reliability. Cần phân biệt:

- UDP datagram cơ bản: không có ACK/retransmission.
- TCP: ACK, retransmission timer và RTO theo TCP.
- QUIC: ACK, loss detection và PTO theo QUIC.
- Ứng dụng tự xây trên UDP: timeout/retry do ứng dụng định nghĩa.

## 31. Quan sát RTT và RTO trên Linux

Trên Linux, lệnh ss có thể hiển thị thông tin TCP nội bộ cho kết nối đang hoạt động:

~~~bash
ss -ti
ss -tin dst 192.0.2.10
~~~

Tùy phiên bản kernel và iproute2, phần thông tin TCP có thể hiển thị:

- rtt: RTT ước lượng hiện tại và độ biến thiên.
- rto: retransmission timeout hiện tại.
- retrans: số lần retransmission hoặc trạng thái retransmission được báo.
- cwnd: congestion window.
- pacing_rate hoặc delivery_rate trên các kernel hỗ trợ.

Địa chỉ 192.0.2.10 là địa chỉ tài liệu minh họa; thay bằng peer thực tế. Một số trường chỉ xuất hiện khi có kết nối phù hợp hoặc khi kernel cung cấp thông tin đó.

Có thể quan sát gói tin:

~~~bash
sudo tcpdump -i any -nn 'tcp port 443'
~~~

Trong capture, xem sequence number, ACK number, thời điểm gửi lại cùng segment và khoảng thời gian giữa các lần gửi. Capture packet cho thấy hành vi trên đường truyền; nó không nhất thiết giải thích đầy đủ nội bộ SRTT/RTTVAR của kernel.

Các bộ đếm hệ thống có thể xem bằng:

~~~bash
nstat -az | grep -i retrans
~~~

Đây là bộ đếm tổng hợp ở mức hệ thống và tên trường phụ thuộc kernel. Không dùng một counter tổng để kết luận một kết nối cụ thể đang retransmit.

## 32. Bài thực hành quan sát retransmission

Trên một máy Linux trong môi trường lab:

1. Tạo một TCP transfer đủ dài giữa hai tiến trình hoặc hai máy.
2. Dùng ss -ti để quan sát RTT, RTO và retransmission state khi kết nối đang hoạt động.
3. Dùng tcpdump để xem sequence/ACK và thời điểm retransmit.
4. So sánh khi mạng nhàn rỗi và khi tạo tải nền có kiểm soát.
5. Ghi nhận RTT sample quan sát được, RTO hiển thị và số retransmission.
6. Giải thích vì sao RTO không nhất thiết bằng RTT và vì sao một timeout có thể làm RTO tăng.

Nếu muốn mô phỏng delay/loss bằng netem, hãy dùng network namespace và interface ảo dành riêng cho bài lab. Không áp dụng qdisc lên interface mạng đang dùng để làm việc hoặc truy cập từ xa; thay đổi trên interface thật có thể làm mất kết nối.

### Câu hỏi phân tích

1. Vì sao một RTT sample không đủ để chọn RTO ổn định?
2. Vì sao RTTVAR được cập nhật bằng SRTT cũ trước khi cập nhật SRTT?
3. Khi retransmission xảy ra, vì sao Karn's algorithm bỏ RTT sample?
4. Vì sao exponential backoff giúp mạng phục hồi khi tắc nghẽn?
5. Fast retransmit khác RTO retransmission ở tín hiệu phát hiện như thế nào?
6. Vì sao delayed ACK có thể làm RTT sample lớn hơn?
7. Vì sao application deadline có thể hết trước TCP RTO?
8. UDP cần thành phần nào nếu ứng dụng muốn retry tin cậy?

## 33. Những nhầm lẫn thường gặp

1. **RTT bằng one-way delay nhân hai:** đường đi và tải hai chiều có thể không đối xứng.
2. **RTO bằng RTT gần nhất:** RTO còn phụ thuộc SRTT, RTTVAR, độ phân giải timer và giới hạn.
3. **RTTVAR là phương sai thống kê chuẩn:** đây là bộ ước lượng độ biến thiên dùng trong thuật toán RTO.
4. **RTTVAR dùng SRTT mới:** công thức cập nhật dùng SRTT cũ trước khi cập nhật SRTT.
5. **RTO luôn bằng 1 giây:** 1 giây là initial/minimum được RFC khuyến nghị; RTO thực tế có thể lớn hơn.
6. **ACK tới sau retransmission luôn cho RTT sample hợp lệ:** ACK có thể thuộc bản gửi đầu hoặc bản retransmission.
7. **Mọi retransmission đều do RTO:** fast retransmit và các cơ chế loss detection có thể retransmit trước timeout.
8. **Timeout chứng minh gói đã mất:** ACK có thể chỉ bị trễ hoặc bị mất.
9. **RTO chỉ điều khiển độ tin cậy:** timeout còn kích hoạt phản ứng congestion control.
10. **Persist timer giống RTO:** persist xử lý zero receive window, không phải dữ liệu outstanding thiếu ACK.
11. **Socket timeout là TCP RTO:** timeout ở API socket và deadline ứng dụng là lớp khác.
12. **UDP tự retransmit khi mất datagram:** UDP cơ bản không có ACK hay retransmission.
13. **Retry request luôn an toàn:** server có thể đã thực hiện side effect dù response bị mất.
14. **Timer hết hạn nghĩa callback chạy đúng tức thì:** scheduler và tải hệ thống có thể làm xử lý trễ.

## 34. Bài tập tự kiểm tra

**Bài 1.** RTT sample đầu tiên là 200 ms. Tính SRTT và RTTVAR khởi tạo.

**Bài 2.** Với SRTT cũ 200 ms, RTTVAR cũ 100 ms và sample mới 300 ms, tính RTTVAR mới, SRTT mới và RTO thô. Dùng \(\alpha=1/8\), \(\beta=1/4\), \(G=1\) ms.

**Bài 3.** Một kết nối có RTO hiện tại 1 giây. Nếu xảy ra ba lần timeout liên tiếp và giới hạn trên chưa chạm, các RTO tiếp theo là bao nhiêu?

**Bài 4.** Sender gửi một segment, retransmit sau timeout, rồi nhận ACK. Vì sao không thể mặc định lấy thời gian từ lần retransmit tới ACK làm RTT sample?

**Bài 5.** Ứng dụng UDP gửi lệnh tạo đơn hàng nhưng response bị mất. Vì sao retry có thể tạo đơn trùng và cần thiết kế gì để tránh?

### Đáp án gợi ý

1. \(SRTT=200\) ms; \(RTTVAR=100\) ms.
2. \(RTTVAR=0.75\times100+0.25\times|200-300|=100\) ms. \(SRTT=0.875\times200+0.125\times300=212.5\) ms. RTO thô \(=212.5+\max(1,400)=612.5\) ms; theo khuyến nghị minimum 1 giây của RFC 6298, RTO được làm tròn lên 1 giây.
3. 2 giây, 4 giây, 8 giây.
4. ACK có thể xác nhận bản gửi đầu tiên hoặc bản retransmission; nếu không phân biệt được, sample mơ hồ và vi phạm Karn's algorithm.
5. Server có thể đã tạo đơn nhưng response bị mất. Dùng request ID ổn định, deduplication và thao tác idempotent để retry không lặp side effect.

### Tài liệu chuẩn để đọc thêm

- RFC 6298 — Computing TCP's Retransmission Timer: quy tắc ước lượng SRTT, RTTVAR, RTO, timer và backoff.
- RFC 5681 — TCP Congestion Control: phản ứng congestion control khi phát hiện mất dữ liệu.
- RFC 7323 — TCP Extensions for High Performance: TCP timestamps, window scaling và PAWS.
- RFC 9002 — QUIC Loss Detection and Congestion Control: RTT estimator và Probe Timeout của QUIC.

## 35. Ghi nhớ

RTT là thời gian từ lúc sender gửi segment tới khi nhận ACK tương ứng. TCP dùng SRTT để làm mượt RTT và RTTVAR để ước lượng độ biến thiên. Theo RFC 6298:

\[
RTO=SRTT+\max(G,4\times RTTVAR)
\]

Với sample đầu tiên, \(SRTT=R\) và \(RTTVAR=R/2\). Các sample tiếp theo cập nhật RTTVAR bằng SRTT cũ rồi cập nhật SRTT. RTO có mức initial/minimum được RFC khuyến nghị, và tăng gấp đôi sau mỗi retransmission timeout. Karn's algorithm bỏ RTT sample mơ hồ sau retransmission; TCP timestamps có thể giúp phân biệt lần gửi.

RTO là một cơ chế phục hồi khi không có ACK đúng hạn; fast retransmit có thể phát hiện loss sớm hơn. Timeout còn kích hoạt congestion response. Persist, keepalive, TIME-WAIT, socket timeout và application deadline là các cơ chế thời gian khác. UDP cơ bản không có RTO; ứng dụng hoặc giao thức tầng trên phải tự thiết kế ACK, timeout, retry, backoff, deduplication và congestion control.

**Hãy phân biệt số đo RTT với quyết định RTO, hiểu cách timer thay đổi sau ACK và timeout, rồi quan sát cả trạng thái TCP lẫn deadline ứng dụng khi phân tích sự cố mạng.**
