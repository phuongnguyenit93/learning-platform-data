# Cửa sổ trượt, bộ đệm nhận và điều khiển luồng

## 1. Vì sao TCP cần cửa sổ trượt?

TCP cung cấp một luồng byte tin cậy giữa hai đầu cuối. Ứng dụng có thể ghi dữ liệu vào socket và nhận dữ liệu ở đầu kia theo đúng thứ tự byte, kể cả khi segment bị mất, đến trùng hoặc đến sai thứ tự. Để thực hiện điều đó, TCP phải theo dõi byte nào đã gửi, byte nào đã được xác nhận và bao nhiêu dữ liệu có thể tiếp tục truyền.

Nếu sender chỉ gửi một segment rồi chờ ACK mới gửi segment tiếp theo, đường truyền thường không được sử dụng hết công suất. Trong khi một segment đang đi qua mạng, sender có thể tiếp tục gửi các byte khác nếu receiver còn đủ bộ đệm và mạng còn khả năng tiếp nhận.

**Cửa sổ trượt (sliding window)** cho phép sender có nhiều byte đang trên đường truyền cùng lúc. Khi ACK xác nhận các byte cũ, giới hạn cửa sổ dịch về phía trước và sender có thể gửi thêm byte mới. Cơ chế này giúp tăng thông lượng mà vẫn giới hạn lượng dữ liệu chưa được xác nhận.

**Điều khiển luồng (flow control)** bảo vệ receiver khỏi bị sender gửi nhanh hơn khả năng tiếp nhận và tiêu thụ dữ liệu. Trong TCP, receiver quảng bá lượng bộ đệm nhận còn có thể sử dụng thông qua trường Window trong TCP header. Sender phải tôn trọng giới hạn này.

Chủ đề thuộc chương TCP và UDP của Computer Science System Foundations. Nó kết nối TCP byte stream, sequence number, ACK, socket buffer, điều khiển tắc nghẽn và khác biệt giữa TCP với UDP để giải thích cách dữ liệu đi qua mạng mà không làm tràn bộ đệm ở đầu nhận.

## 2. Sequence number và ACK trong TCP

TCP đánh số theo **byte**, không đánh số theo segment. Mỗi byte trong luồng dữ liệu có một sequence number. Sequence number đầu tiên của một kết nối được chọn từ Initial Sequence Number (ISN) và không nhất thiết bắt đầu từ 0.

Receiver thường gửi ACK tích lũy (cumulative ACK). Giá trị ACK cho biết sequence number của byte tiếp theo mà receiver đang chờ theo thứ tự. Ví dụ:

- **ACK = 1001** nghĩa là receiver đã nhận liên tục mọi byte đến 1000 và đang chờ byte 1001.
- Nếu segment chứa byte 1001–1500 bị mất, receiver có thể tiếp tục nhận và lưu các byte đến sau, nhưng ACK tích lũy vẫn là 1001 cho đến khi khoảng trống được lấp.
- Khi byte 1001–1500 được truyền lại và nhận thành công, ACK có thể nhảy lên 2001 nếu mọi byte tiếp theo đã có sẵn theo thứ tự.

### 2.1. Vì sao ACK tích lũy hữu ích?

ACK tích lũy giúp sender biết một tiền tố liên tục của luồng byte đã được receiver nhận. Sender có thể giải phóng hoặc tái sử dụng phần bộ đệm gửi tương ứng khi dữ liệu đã được xác nhận, tùy cơ chế triển khai.

ACK tích lũy không nói đầy đủ mọi segment ngoài thứ tự đã đến. TCP có thể dùng **Selective Acknowledgment (SACK)** để receiver thông báo thêm các khối byte đã nhận ngoài khoảng liên tục. Sender nhờ đó truyền lại đúng vùng thiếu hiệu quả hơn thay vì gửi lại nhiều dữ liệu đã đến.

### 2.2. ACK và cửa sổ nhận cùng xuất hiện trong TCP header

Một TCP segment có thể mang đồng thời:

- Acknowledgment Number: byte tiếp theo receiver mong đợi.
- Window: lượng dữ liệu receiver hiện có thể tiếp nhận thêm, theo đơn vị byte sau khi áp dụng Window Scale nếu đã thương lượng.

ACK cho biết tiến độ nhận theo thứ tự; Window cho biết giới hạn tiếp nhận còn lại. Hai trường có vai trò khác nhau dù thường được cập nhật cùng nhau.

## 3. Bộ đệm gửi và bộ đệm nhận

TCP dùng bộ đệm ở cả hai đầu kết nối. Cần phân biệt bộ đệm của socket với cửa sổ giao thức.

### 3.1. Send buffer ở phía gửi

Khi ứng dụng gọi hàm send() hoặc write() trên TCP socket, dữ liệu thường được đưa vào send buffer của kernel. TCP có thể chia luồng byte thành các segment và truyền đi theo khả năng của cửa sổ cùng điều kiện mạng.

Send buffer có thể giữ:

- Dữ liệu ứng dụng đã ghi nhưng chưa được truyền.
- Dữ liệu đã truyền nhưng chưa được ACK, cần giữ lại để có thể retransmit.
- Metadata phục vụ quản lý sequence number và truyền lại.

Ứng dụng ghi vào socket thành công không có nghĩa toàn bộ dữ liệu đã đến receiver. Nó thường chỉ có nghĩa kernel đã chấp nhận một lượng dữ liệu vào hàng đợi gửi.

### 3.2. Receive buffer ở phía nhận

Kernel receiver lưu dữ liệu TCP nhận được trong receive buffer của socket cho đến khi ứng dụng gọi hàm recv() hoặc thao tác tương đương để đọc.

Receive buffer có thể chứa:

- Byte đã nhận đúng thứ tự và đang chờ ứng dụng đọc.
- Byte đã nhận ngoài thứ tự, đang chờ khoảng trống trước đó được lấp.
- Trạng thái quản lý luồng byte và metadata liên quan.

Khi ứng dụng đọc dữ liệu, vùng đệm được giải phóng dần. Receiver có thể quảng bá cửa sổ lớn hơn để sender tiếp tục gửi.

### 3.3. Bộ đệm không đồng nghĩa với cửa sổ

Receive buffer là tài nguyên bộ nhớ mà kernel dành cho socket. Receive window là giới hạn giao thức receiver quảng bá cho sender. Trong mô hình đơn giản, cửa sổ quảng bá phản ánh dung lượng nhận còn trống; trong triển khai thực tế, việc tính toán còn phụ thuộc accounting, dữ liệu ngoài thứ tự, chính sách quản lý bộ nhớ và thuật toán TCP của hệ điều hành.

Send buffer cũng không giống send window. Send buffer là nơi kernel giữ dữ liệu; send window là phạm vi sequence number mà sender được phép đưa lên mạng theo giới hạn flow control và congestion control.

~~~mermaid
flowchart LR
    A["Ứng dụng gửi"] --> B["TCP send buffer"]
    B --> C["Cửa sổ gửi và truyền segment"]
    C --> D["Mạng IP"]
    D --> E["TCP receive buffer"]
    E --> F["Ứng dụng nhận"]
    F -->|"recv() giải phóng byte"| E
    E -->|"ACK + advertised window"| C
~~~

## 4. Cách cửa sổ trượt hoạt động

Sender theo dõi các mốc sequence number:

- **SND.UNA**: sequence number nhỏ nhất đã gửi nhưng chưa được ACK.
- **SND.NXT**: sequence number tiếp theo sẽ gửi.
- **SND.WND**: cửa sổ gửi được quảng bá bởi receiver, sau khi tính Window Scale nếu có.

Receiver theo dõi:

- **RCV.NXT**: sequence number tiếp theo đang mong đợi theo thứ tự.
- **RCV.WND**: lượng byte có thể nhận thêm mà receiver quảng bá.

Có thể hình dung cửa sổ nhận bắt đầu tại RCV.NXT và kéo dài RCV.WND byte. Khi receiver nhận liên tục thêm byte, RCV.NXT tiến về phía trước. Khi ứng dụng đọc dữ liệu và buffer có chỗ trống, RCV.WND có thể tăng.

### 4.1. Ví dụ từng bước

Giả sử để minh họa, receiver đang chờ byte 1001 và quảng bá cửa sổ 4000 byte:

~~~text
ACK = 1001
Advertised window = 4000
Phạm vi có thể nhận: byte 1001 đến 5000
~~~

Sender có thể gửi các segment trong phạm vi đó nếu congestion window và các giới hạn khác cũng cho phép. Giả sử receiver nhận liên tục byte 1001–2000:

~~~text
ACK mới = 2001
Phạm vi nhận bắt đầu tại byte 2001
~~~

Nếu dung lượng nhận còn trống vẫn là 4000 byte, cửa sổ mới có thể kết thúc ở byte 6000. Cạnh trái và cạnh phải của cửa sổ cùng dịch về phía trước; vì vậy gọi là cửa sổ trượt.

### 4.2. Cửa sổ gửi nhìn từ sender

Sender có thể phân chia luồng byte thành các vùng:

1. Đã được ACK: có thể loại khỏi vùng cần retransmit.
2. Đã gửi nhưng chưa được ACK: đang bay trên mạng (in flight).
3. Được phép gửi nhưng chưa gửi: nằm trong cửa sổ gửi khả dụng.
4. Chưa được phép gửi: nằm ngoài giới hạn cửa sổ hiện tại.

Mỗi ACK tiến lên có thể mở chỗ cho byte mới. Nếu ACK bị mất, một ACK tích lũy sau đó có thể xác nhận nhiều byte cùng lúc. Nếu dữ liệu bị mất, sender cần retransmit theo cơ chế TCP.

~~~mermaid
flowchart LR
    A["Đã ACK"] --> B["Đã gửi, chờ ACK"]
    B --> C["Được phép gửi tiếp"]
    C --> D["Ngoài cửa sổ hiện tại"]
    B -. "ACK tiến lên" .-> A
    C -. "cửa sổ trượt" .-> B
~~~

## 5. Advertised receive window và flow control

Receiver quảng bá **receive window** (rwnd) trong trường Window của TCP header. Trường này cho sender biết còn bao nhiêu byte receiver sẵn sàng tiếp nhận bắt đầu từ byte tiếp theo đang mong đợi.

Trong mô hình đơn giản:

~~~text
rwnd = dung lượng receive buffer còn có thể dùng
~~~

Sender không được có lượng dữ liệu chưa ACK vượt quá giới hạn receive window. Điều này ngăn sender lấp đầy buffer của receiver nhanh hơn mức receiver có thể hấp thụ.

### 5.1. Ví dụ receiver chậm

Giả sử ứng dụng nhận chỉ đọc 10 KiB mỗi giây trong khi sender có thể truyền 100 KiB mỗi giây. Dữ liệu sẽ tích lũy trong receive buffer.

~~~text
Sender gửi:           100 KiB/s
Ứng dụng nhận đọc:     10 KiB/s
Tốc độ tăng buffer:    xấp xỉ 90 KiB/s
~~~

Khi buffer gần đầy, receiver quảng bá rwnd nhỏ dần. Sender phải giảm lượng byte đang gửi chưa được xác nhận vào phạm vi receiver cho phép. Khi ứng dụng đọc thêm dữ liệu và giải phóng bộ đệm, receiver có thể quảng bá cửa sổ lớn hơn.

Flow control không buộc ứng dụng phải đọc theo một tốc độ cụ thể. Nó cung cấp phản hồi để sender không áp đảo tài nguyên nhận.

### 5.2. Cửa sổ bằng 0

Nếu receive buffer không còn chỗ phù hợp để nhận thêm dữ liệu, receiver có thể quảng bá **zero window** (rwnd bằng 0). Sender dừng truyền dữ liệu mới thông thường vào luồng cho đến khi receiver mở cửa sổ trở lại, nhưng vẫn cần cơ chế thăm dò để tránh bế tắc nếu thông báo mở cửa sổ bị mất.

Zero window là tín hiệu flow control, không nhất thiết là kết nối đã hỏng. Ứng dụng receiver có thể đang bận, bị treo, không đọc socket hoặc buffer bị lấp bởi dữ liệu đã nhận.

## 6. Flow control khác congestion control

TCP có hai giới hạn quan trọng, giải quyết hai vấn đề khác nhau:

- **Receive window (rwnd)**: giới hạn do receiver quảng bá để bảo vệ bộ đệm nhận.
- **Congestion window (cwnd)**: giới hạn do sender duy trì để kiểm soát lượng dữ liệu đang bay trên mạng, tránh làm mạng quá tải.

Lượng dữ liệu chưa ACK (FlightSize) bị giới hạn bởi cả hai. Mô hình đơn giản thường dùng:

~~~text
effective send window = min(rwnd, cwnd)
usable bytes now = max(0, min(rwnd, cwnd) - FlightSize)
~~~

Trong đó:

- rwnd là giới hạn từ receiver.
- cwnd là giới hạn từ thuật toán congestion control.
- FlightSize là lượng byte đã gửi nhưng chưa được xác nhận.

Các chi tiết thực tế còn phụ thuộc sequence number, recovery state, pacing và thuật toán TCP đang dùng, nhưng công thức trên thể hiện hai ràng buộc độc lập.

### 6.1. Ví dụ so sánh

| Tình huống | rwnd | cwnd | Giới hạn chi phối |
|---|---:|---:|---|
| Receiver có buffer nhỏ | 32 KiB | 512 KiB | Flow control |
| Mạng đang tắc nghẽn | 1 MiB | 24 KiB | Congestion control |
| Receiver và mạng đều cho phép nhiều | 1 MiB | 512 KiB | Cửa sổ nhỏ hơn là 512 KiB |
| Receiver quảng bá zero window | 0 | 512 KiB | Flow control dừng dữ liệu mới |

Nếu rwnd lớn nhưng cwnd nhỏ, sender vẫn phải giới hạn dữ liệu vì mạng đang có nguy cơ tắc nghẽn. Nếu cwnd lớn nhưng rwnd nhỏ, sender phải tôn trọng receiver.

### 6.2. Hai cơ chế phản ứng với hai loại áp lực

Flow control quan sát khả năng tiếp nhận của một đầu cuối. Congestion control suy luận khả năng chịu tải của đường mạng dựa trên tín hiệu như mất gói, ACK, RTT và ECN khi được hỗ trợ.

Tăng receive buffer có thể giảm tình trạng receiver thường xuyên quảng bá cửa sổ nhỏ, nhưng không sửa được nghẽn mạng. Tăng congestion window cũng không giúp nếu receiver đã quảng bá zero window.

## 7. ACK, window update và thời điểm cửa sổ trượt

TCP thường mang thông tin cửa sổ trong các segment có ACK. Receiver có thể cập nhật ACK và advertised window khi:

- Nhận được dữ liệu mới.
- Nhận được segment ngoài thứ tự.
- Ứng dụng đọc dữ liệu và giải phóng receive buffer.
- Trạng thái buffer thay đổi khiến cửa sổ có thể mở rộng.

Không phải mọi thay đổi nhỏ của buffer đều tạo một window update riêng. Hệ điều hành có thể trì hoãn hoặc gộp cập nhật để tránh gửi quá nhiều segment nhỏ.

### 7.1. Cửa sổ co lại

Trong TCP, receiver không nên tùy tiện làm cửa sổ đã quảng bá co lại theo cách khiến dữ liệu sender đã gửi nằm ngoài giới hạn mới. TCP có quy tắc xử lý window update và sender cần theo dõi giới hạn đã được quảng bá.

Trong thực tế, receiver thường cố gắng giữ cạnh phải của cửa sổ không lùi. Việc thu hồi cửa sổ đã quảng bá có thể gây phức tạp cho sender và thường được tránh bằng chính sách buffer phù hợp.

### 7.2. Delayed ACK

Receiver có thể trì hoãn ACK trong một khoảng ngắn để gộp xác nhận, thay vì gửi ACK riêng cho từng segment. Điều này giảm số lượng packet nhưng có thể ảnh hưởng độ trễ nếu sender chờ ACK để tiếp tục.

Delayed ACK không có nghĩa receiver không nhận dữ liệu; dữ liệu có thể đã nằm trong receive buffer trong khi ACK chưa được gửi.

### 7.3. Window update không nhất thiết mang dữ liệu ứng dụng

Khi ứng dụng đọc socket và giải phóng buffer, receiver có thể gửi ACK/window update chỉ để thông báo cửa sổ mới. Segment đó có thể không mang payload. Sender dùng thông tin mới để quyết định có thể gửi thêm bao nhiêu byte.

## 8. Zero window và persist timer

Khi receiver quảng bá cửa sổ bằng 0, sender phải dừng gửi dữ liệu mới thông thường. Tuy nhiên, nếu window update tiếp theo bị mất, sender có thể chờ vô thời hạn trong khi receiver đã có chỗ trống. Để tránh bế tắc, TCP sử dụng **persist timer**.

Khi persist timer hết hạn, sender gửi một **zero-window probe** để kiểm tra trạng thái cửa sổ của receiver. Receiver phản hồi bằng ACK và thông tin Window hiện tại. Nếu cửa sổ vẫn bằng 0, sender tiếp tục chờ; nếu cửa sổ đã mở, sender có thể tiếp tục truyền theo các giới hạn hiện hành.

Persist timer khác retransmission timer:

- Retransmission timer theo dõi dữ liệu đã gửi nhưng chưa được ACK.
- Persist timer xử lý tình huống receiver quảng bá zero window và sender cần biết khi nào cửa sổ mở lại.

Probe không phải cách gửi luồng dữ liệu bình thường vượt qua giới hạn receiver. Nó là cơ chế thăm dò nhỏ để giữ cho hai đầu kết nối có cơ hội đồng bộ lại trạng thái cửa sổ.

### 8.1. Ví dụ zero-window

~~~text
1. Receiver buffer gần đầy.
2. Receiver gửi ACK với Window = 0.
3. Sender dừng gửi dữ liệu mới.
4. Ứng dụng receiver đọc dữ liệu, giải phóng buffer.
5. Receiver gửi Window Update, nhưng segment này bị mất.
6. Persist timer phía sender hết hạn.
7. Sender gửi zero-window probe.
8. Receiver trả ACK với Window > 0.
9. Sender tiếp tục truyền trong giới hạn mới.
~~~

Trong packet capture, zero-window kéo dài thường là dấu hiệu ứng dụng nhận đọc dữ liệu quá chậm, bị treo, hoặc receive buffer quá nhỏ so với tốc độ dữ liệu đến. Cần kiểm tra cả phía ứng dụng và cấu hình socket trước khi kết luận mạng bị lỗi.

## 9. Silly Window Syndrome và segment quá nhỏ

**Silly Window Syndrome (SWS)** là tình trạng TCP truyền hoặc quảng bá các lượng dữ liệu rất nhỏ, làm tăng tỷ lệ header so với payload và giảm hiệu quả truyền.

SWS có thể xuất hiện theo hai hướng:

- Receiver quảng bá cửa sổ tăng từng lượng rất nhỏ khi ứng dụng chỉ đọc một vài byte mỗi lần.
- Sender gửi nhiều segment nhỏ khi ứng dụng ghi từng lượng nhỏ, dù có thể gom dữ liệu lại.

Các segment nhỏ làm tăng chi phí xử lý packet, header, interrupt hoặc CPU, trong khi thông lượng hữu ích không tăng tương ứng.

### 9.1. Clark's solution ở phía nhận

Một cách tránh receiver quảng bá những cửa sổ tăng rất nhỏ là **Clark's solution**: receiver trì hoãn việc mở rộng advertised window cho đến khi có đủ dung lượng trống, chẳng hạn đủ một MSS hoặc một phần đáng kể của receive buffer, tùy thuật toán.

Mục tiêu là không thông báo cho sender một cửa sổ nhỏ đến mức chỉ cho phép gửi một vài byte. Khi buffer trống đủ lớn, receiver quảng bá một lần mở rộng hữu ích hơn.

### 9.2. Nagle algorithm ở phía gửi

**Nagle algorithm** giúp giảm segment nhỏ bằng cách:

- Nếu chưa có dữ liệu chưa ACK, sender có thể gửi lượng dữ liệu nhỏ đang có.
- Nếu vẫn còn dữ liệu đã gửi nhưng chưa được ACK, sender gom các lần ghi nhỏ và chờ thêm dữ liệu hoặc ACK trước khi gửi tiếp, theo điều kiện của thuật toán.

Nagle nhằm giảm số lượng segment nhỏ. Nó không phải flow control và không thay thế congestion control.

Nagle có thể tương tác với delayed ACK làm tăng độ trễ cho một số giao thức request-response nhỏ: sender chờ ACK để gửi phần dữ liệu tiếp theo, trong khi receiver trì hoãn ACK để gom xác nhận. Với ứng dụng nhạy độ trễ, cần đo thực tế và có thể dùng TCP_NODELAY để tắt Nagle cho socket phù hợp. Tắt Nagle không có nghĩa nên gửi mọi byte thành một packet riêng; ứng dụng vẫn nên gom dữ liệu hợp lý.

### 9.3. So sánh các cơ chế

| Cơ chế | Phía áp dụng | Mục tiêu |
|---|---|---|
| Clark's solution | Receiver | Tránh quảng bá cửa sổ tăng quá nhỏ |
| Nagle algorithm | Sender | Tránh gửi nhiều segment nhỏ khi còn dữ liệu chưa ACK |
| Delayed ACK | Receiver | Gộp xác nhận, giảm số ACK |
| Flow control | Receiver và sender phối hợp | Không làm tràn receive buffer |
| Congestion control | Sender | Điều tiết tải đưa vào mạng |

## 10. Window Scale và cửa sổ lớn

Trường Window cơ bản trong TCP header có độ rộng 16 bit, nên nếu không có mở rộng, giá trị quảng bá tối đa là 65.535 byte. Với đường truyền tốc độ cao và RTT lớn, giới hạn này có thể quá nhỏ để giữ đủ dữ liệu đang bay trên mạng.

**TCP Window Scale option** cho phép hai đầu thương lượng hệ số dịch cửa sổ trong quá trình bắt tay kết nối:

- Mỗi đầu cuối gửi Window Scale option trong SYN.
- Hệ số dịch mà một đầu gửi áp dụng cho trường Window trong các segment mà chính đầu đó gửi sau khi bắt tay.
- Hệ số dịch có giá trị từ 0 đến 14.
- Window Scale không được áp dụng cho trường Window trong các segment SYN.

Giá trị cửa sổ thực tế được tính bằng cách dịch trái trường Window 16 bit theo số bit đã thương lượng. Với hệ số dịch tối đa 14, cửa sổ có thể xấp xỉ 1 GiB, lớn hơn nhiều so với 65.535 byte.

### 10.1. Ví dụ Window Scale

Giả sử trường Window trong một ACK có giá trị 30.000 và hệ số dịch của phía gửi ACK là 7:

~~~text
Advertised window = 30.000 × 2^7
                  = 3.840.000 byte
~~~

Sender phải diễn giải trường Window theo hệ số đã thương lượng cho hướng quảng bá đó. Hai chiều của kết nối có thể có hệ số dịch khác nhau vì mỗi đầu cuối tự quảng bá cửa sổ nhận của mình.

Window Scale chỉ mở rộng cách biểu diễn receive window. Nó không tự tăng dung lượng bộ đệm, không làm mạng nhanh hơn và không thay thế congestion control. Nếu receive buffer thực tế nhỏ, receiver vẫn quảng bá cửa sổ nhỏ dù đã thương lượng Window Scale.

## 11. Bandwidth-delay product và kích thước cửa sổ

Để sử dụng hết một đường truyền, TCP thường cần có đủ dữ liệu đang bay trong mạng. Đại lượng **Bandwidth-Delay Product (BDP)** ước lượng lượng dữ liệu cần có trên đường truyền:

\[
BDP = Bandwidth \times RTT
\]

Trong đó:

- Bandwidth là tốc độ truyền của đường mạng, tính bằng bit/giây.
- RTT là thời gian khứ hồi, tính bằng giây.
- BDP là lượng dữ liệu, thường đổi sang byte để so sánh với cửa sổ TCP.

Nếu cửa sổ hiệu dụng nhỏ hơn BDP, sender có thể phải chờ ACK trước khi đưa thêm dữ liệu lên mạng, khiến đường truyền không được sử dụng hết công suất.

### 11.1. Ví dụ tính BDP

Giả sử đường truyền có tốc độ 100 Mbit/s và RTT là 80 ms:

~~~text
BDP = 100.000.000 bit/s × 0,08 s
    = 8.000.000 bit
    = 1.000.000 byte
    ≈ 1 MB
~~~

Để giữ đường truyền hoạt động gần công suất tối đa trong điều kiện lý tưởng, cần có khoảng 1 MB dữ liệu đang bay. Nếu cửa sổ hiệu dụng chỉ 64 KiB:

~~~text
Throughput tối đa xấp xỉ
    = 65.536 byte × 8 / 0,08 s
    ≈ 6,55 Mbit/s
~~~

Đây là ước lượng đơn giản, bỏ qua header, mất gói, thời gian xử lý và các giới hạn khác. Nó cho thấy một cửa sổ quá nhỏ có thể giới hạn thông lượng ngay cả khi đường mạng có băng thông cao.

### 11.2. Throughput bị giới hạn bởi cửa sổ nhỏ hơn

Trong mô hình đơn giản, thông lượng tối đa có thể ước lượng:

\[
Throughput \lesssim \frac{\min(rwnd, cwnd)}{RTT}
\]

Đơn vị ở vế phải là byte/giây nếu cửa sổ tính bằng byte. Công thức nhấn mạnh rằng cả flow control và congestion control đều có thể giới hạn lượng dữ liệu đang bay.

Tăng receive window vượt xa BDP không nhất thiết làm kết nối nhanh hơn. Nó chỉ tạo khả năng giữ nhiều dữ liệu hơn; sender vẫn cần congestion control, pacing và đường mạng đủ năng lực.

## 12. Điều chỉnh socket buffer và tự động tối ưu

Hệ điều hành thường cho phép cấu hình send buffer và receive buffer của socket bằng các tùy chọn như SO_SNDBUF và SO_RCVBUF. Ứng dụng hoặc quản trị viên có thể điều chỉnh chúng khi có yêu cầu thông lượng, RTT hoặc mô hình tiêu thụ dữ liệu đặc biệt.

### 12.1. Receive buffer quá nhỏ

Nếu receive buffer quá nhỏ so với tốc độ dữ liệu đến và độ trễ mạng:

- Receiver có thể thường xuyên quảng bá rwnd nhỏ.
- Sender không giữ được đủ dữ liệu đang bay để lấp đầy BDP.
- Thông lượng có thể thấp dù băng thông đường mạng còn dư.
- Receiver có thể quảng bá zero window khi ứng dụng đọc chậm.

### 12.2. Receive buffer quá lớn

Buffer lớn hơn có thể hấp thụ burst dữ liệu, nhưng cũng có chi phí:

- Tiêu thụ nhiều RAM khi có nhiều socket.
- Có thể giữ dữ liệu chờ ứng dụng lâu hơn, làm tăng độ trễ hàng đợi.
- Có thể che giấu việc ứng dụng nhận đang xử lý chậm.
- Không giải quyết tắc nghẽn trên mạng hoặc lỗi ứng dụng.

Mục tiêu không phải đặt buffer lớn nhất có thể mà là đủ để hỗ trợ BDP và burst hợp lý trong giới hạn bộ nhớ của máy.

### 12.3. TCP receive buffer autotuning

Nhiều hệ điều hành hiện đại có cơ chế tự điều chỉnh TCP receive buffer dựa trên điều kiện kết nối và hành vi ứng dụng. Autotuning giúp tránh phải chọn một kích thước cố định phù hợp cho mọi RTT và băng thông.

Tuy nhiên, autotuning vẫn chịu giới hạn hệ thống, cấu hình socket, chính sách quản lý bộ nhớ và hành vi ứng dụng. Khi chẩn đoán, cần kiểm tra giá trị thực tế được hệ điều hành cấp và advertised window trên packet capture, không chỉ nhìn giá trị cấu hình mà ứng dụng yêu cầu.

## 13. UDP không có flow control ở tầng transport

UDP là giao thức datagram không kết nối. Mỗi lần gửi tạo một datagram riêng; UDP không duy trì sequence number, ACK tích lũy, receive window hay cơ chế truyền lại tin cậy như TCP.

Vì vậy, UDP **không cung cấp flow control ở tầng transport**. Sender có thể gửi datagram nhanh hơn khả năng ứng dụng nhận xử lý. Nếu receive queue của socket đầy, datagram mới có thể bị loại bỏ.

### 13.1. So sánh TCP và UDP

| Đặc điểm | TCP | UDP |
|---|---|---|
| Kiểu dữ liệu | Luồng byte | Datagram |
| ACK ở tầng transport | Có | Không |
| Sequence number | Có, đánh số byte | Không có cơ chế thứ tự tương đương |
| Receive window | Có, receiver quảng bá | Không |
| Flow control | Có | Không |
| Congestion control | TCP có cơ chế điều khiển tắc nghẽn | Ứng dụng/giao thức chạy trên UDP phải tự xử lý nếu cần |
| Khi ứng dụng nhận chậm | rwnd có thể giảm về 0 để điều tiết sender | Receive queue có thể đầy và datagram bị drop |

### 13.2. Ứng dụng UDP có thể tự xây dựng backpressure

Nếu ứng dụng dùng UDP nhưng cần tránh làm tràn bộ đệm nhận, nó có thể triển khai giao thức ở tầng ứng dụng:

- Receiver gửi thông báo credit hoặc số lượng datagram/byte còn có thể nhận.
- Sender giới hạn tốc độ gửi theo credit.
- Receiver xác nhận các message quan trọng nếu ứng dụng cần độ tin cậy.
- Hai đầu dùng sequence number ở tầng ứng dụng để phát hiện mất, trùng hoặc sai thứ tự.
- Sender dùng rate limiting, pacing và congestion control phù hợp với đường mạng.

Các cơ chế này là logic của giao thức ứng dụng, không phải bảo đảm sẵn có của UDP.

### 13.3. QUIC chạy trên UDP nhưng có flow control

QUIC sử dụng UDP làm phương tiện truyền datagram, nhưng tự triển khai các chức năng transport như stream, ACK, retransmission, congestion control và flow control ở tầng QUIC. Vì vậy, nói UDP không có flow control không có nghĩa mọi giao thức dùng UDP đều không thể điều tiết luồng; chính giao thức chạy phía trên có thể cung cấp cơ chế đó.

## 14. Quan sát và chẩn đoán cửa sổ TCP

Khi một kết nối chậm, cần xác định giới hạn đến từ receiver, congestion control, mất gói hay ứng dụng. Chỉ nhìn throughput thấp không đủ để kết luận.

### 14.1. Dấu hiệu trong packet capture

Wireshark hoặc công cụ phân tích packet có thể giúp nhận diện:

- **Window size / calculated window size**: cửa sổ receiver quảng bá sau khi áp dụng Window Scale.
- **Zero Window**: receiver báo không còn cửa sổ nhận.
- **Window Update**: receiver thông báo cửa sổ đã mở rộng.
- **Window Full**: sender đã sử dụng hết cửa sổ receiver quảng bá.
- **Duplicate ACK / SACK**: có thể cho thấy segment đến ngoài thứ tự hoặc mất dữ liệu.
- **Retransmission**: sender truyền lại dữ liệu chưa được xác nhận.

Một zero-window kéo dài thường hướng điều tra về ứng dụng nhận hoặc receive buffer. Nhiều retransmission và RTT tăng có thể chỉ ra vấn đề mạng hoặc congestion control; không nên quy mọi hiện tượng cho flow control.

### 14.2. Công cụ hệ thống

Trên Linux, lệnh sau hiển thị thông tin TCP chi tiết cho các socket:

~~~bash
ss -tin
~~~

Tùy phiên bản kernel và iproute2, đầu ra có thể có các trường như RTT, congestion window, số segment retransmit và thông tin receive space. Tên trường và mức chi tiết thay đổi theo nền tảng.

Có thể kết hợp:

- Thống kê socket và trạng thái kết nối.
- Metric ứng dụng về tốc độ gọi recv/send và độ dài hàng đợi.
- CPU, memory pressure và lịch sử GC nếu ứng dụng có runtime quản lý bộ nhớ.
- Packet capture ở hai đầu hoặc tại điểm mạng phù hợp.

### 14.3. Trình tự điều tra

1. Xác định hướng kết nối nào đang chậm và ứng dụng nào là sender/receiver.
2. Kiểm tra advertised window của receiver có thường xuyên nhỏ hoặc bằng 0 không.
3. Kiểm tra ứng dụng nhận có đọc socket đều đặn hay bị chặn ở xử lý phía sau.
4. So sánh rwnd với cwnd và FlightSize nếu có telemetry.
5. Kiểm tra RTT, retransmission, duplicate ACK, SACK và dấu hiệu congestion.
6. Đối chiếu receive buffer thực tế, giới hạn bộ nhớ và BDP.
7. Thử thay đổi buffer hoặc cách đọc theo từng bước rồi đo lại.

## 15. Những lỗi hiểu và thiết kế thường gặp

| Cách hiểu hoặc cách làm sai | Hệ quả | Cách cải thiện |
|---|---|---|
| Đồng nhất receive buffer với receive window | Hiểu sai dung lượng bộ nhớ và giới hạn giao thức | Phân biệt socket buffer với rwnd được quảng bá |
| Nghĩ ACK chỉ xác nhận một segment | Bỏ qua ACK tích lũy và sequence number theo byte | Đọc ACK như byte tiếp theo đang chờ |
| Nghĩ cửa sổ lớn luôn làm mạng nhanh hơn | Có thể tăng RAM và hàng đợi mà không tăng năng lực đường truyền | So sánh cửa sổ hiệu dụng với BDP và cwnd |
| Nhầm flow control với congestion control | Tăng buffer nhưng mạng vẫn nghẽn, hoặc tăng cwnd khi receiver đã đầy | Xác định rwnd và cwnd đang giới hạn |
| Xem zero window là kết nối đã chết | Có thể chẩn đoán sai một receiver đang bận hoặc không đọc socket | Kiểm tra ứng dụng nhận và persist/window update |
| Cho rằng UDP tự điều tiết khi receiver chậm | Datagram có thể bị drop khi queue đầy | Xây dựng backpressure, pacing và congestion control ở tầng ứng dụng |
| Tắt Nagle cho mọi socket | Có thể tăng số segment nhỏ và overhead | Chỉ tắt khi đo thấy lợi ích độ trễ; gom dữ liệu ở ứng dụng |
| Cấu hình SO_RCVBUF mà không đo | Có thể tiêu thụ nhiều RAM hoặc không giải quyết bottleneck | Đo rwnd, BDP, tốc độ đọc và memory pressure |

## 16. Quy trình thiết kế và kiểm tra flow control

Khi thiết kế ứng dụng TCP hoặc UDP, hãy trả lời:

1. Ứng dụng có đọc dữ liệu từ socket liên tục hay có thể bị chặn bởi xử lý khác?
2. Receive buffer cần đủ cho burst và BDP ở RTT mục tiêu hay không?
3. Cửa sổ có thường xuyên về 0 hoặc nhỏ hơn MSS không?
4. Sender bị giới hạn bởi rwnd hay cwnd?
5. Ứng dụng có cần backpressure ở tầng nghiệp vụ không?
6. Nếu dùng UDP, cơ chế nào giới hạn tốc độ và xử lý datagram bị mất?
7. Có cần Window Scale để hỗ trợ cửa sổ lớn không?
8. Có cần SACK hoặc cơ chế phục hồi mất dữ liệu khác?
9. Telemetry nào cho biết receiver chậm, mạng nghẽn hay ứng dụng xử lý chậm?
10. Việc tăng buffer có làm tăng hàng đợi và độ trễ không?

Với TCP, hãy để cơ chế flow control và congestion control cùng hoạt động; đừng xem chúng là một tùy chọn có thể thay thế nhau. Với UDP, nếu tốc độ sender có thể vượt năng lực receiver, giao thức ứng dụng phải có cách điều tiết hoặc chấp nhận chính sách mất datagram rõ ràng.

## 17. Tự kiểm tra

1. TCP đánh số theo byte hay theo segment?
2. ACK tích lũy cho biết điều gì?
3. Send buffer khác send window như thế nào?
4. Receive buffer khác advertised receive window ở điểm nào?
5. Vì sao cửa sổ trượt giúp tăng thông lượng?
6. rwnd và cwnd khác nhau về nguồn gốc và mục tiêu ra sao?
7. Sender có thể gửi bao nhiêu byte mới khi đã có FlightSize?
8. Zero window có nghĩa kết nối đã hỏng không?
9. Persist timer giải quyết tình huống nào?
10. Clark's solution và Nagle algorithm xử lý SWS ở phía nào?
11. Window Scale được thương lượng khi nào và mở rộng điều gì?
12. BDP giúp chọn kích thước cửa sổ như thế nào?
13. Vì sao receive buffer quá lớn không tự động làm throughput tăng?
14. UDP xử lý thế nào khi ứng dụng nhận chậm?
15. QUIC có flow control dù chạy trên UDP bằng cách nào?

**Gợi ý trả lời:** TCP đánh số byte; ACK là byte tiếp theo được mong đợi; send buffer lưu dữ liệu chờ gửi hoặc chờ ACK còn send window là giới hạn sequence number được phép gửi; receive buffer là bộ nhớ kernel còn rwnd là giới hạn giao thức quảng bá; cửa sổ trượt cho phép nhiều byte đang bay; rwnd bảo vệ receiver còn cwnd bảo vệ mạng; lượng mới bị giới hạn bởi cửa sổ hiệu dụng trừ FlightSize; zero window không nhất thiết là lỗi kết nối; persist timer thăm dò khi cửa sổ bằng 0; Clark's solution ở receiver và Nagle ở sender; Window Scale được thương lượng trong SYN để mở rộng trường Window 16 bit; BDP ước lượng lượng dữ liệu cần đang bay; buffer quá lớn tốn RAM và có thể tăng độ trễ; UDP có thể drop datagram khi receive queue đầy; QUIC tự triển khai ACK, flow control và congestion control phía trên UDP.

## 18. Kết luận

Cửa sổ trượt cho phép TCP truyền nhiều byte trước khi nhận ACK, trong khi sequence number và ACK tích lũy duy trì thứ tự của luồng byte. Receive buffer lưu dữ liệu ở kernel; advertised receive window (rwnd) thông báo lượng dữ liệu receiver còn có thể tiếp nhận. Sender đồng thời phải tôn trọng congestion window (cwnd), nên lượng dữ liệu đang bay bị giới hạn bởi cửa sổ nhỏ hơn. Zero window, persist timer, Window Scale và các kỹ thuật tránh segment nhỏ giúp TCP hoạt động hiệu quả trong nhiều điều kiện khác nhau. UDP không có flow control ở tầng transport, vì vậy ứng dụng dùng UDP phải tự xây dựng backpressure hoặc điều tiết tốc độ khi cần bảo vệ receiver. Thiết kế đúng cần xem xét buffer, BDP, RTT, tốc độ ứng dụng và tín hiệu congestion cùng nhau.
