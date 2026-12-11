# Zero Window, Window Update và Zero Window Probe

TCP dùng **flow control (điều khiển luồng)** để bảo vệ bên nhận khỏi bị bên gửi đẩy dữ liệu nhanh hơn khả năng tiếp nhận. Receiver quảng bá lượng bộ đệm còn có thể dùng qua trường **Window** trong TCP header. Khi bộ đệm nhận đầy, receiver có thể quảng bá **Zero Window** để yêu cầu sender tạm dừng gửi dữ liệu mới. Khi ứng dụng đọc bớt dữ liệu và có chỗ trống, receiver gửi **Window Update** để thông báo cửa sổ đã mở lại. Nếu thông báo cập nhật bị trì hoãn hoặc mất, sender dùng **Zero Window Probe** để hỏi lại trạng thái cửa sổ.

Ba khái niệm này liên quan chặt chẽ nhưng có vai trò khác nhau: Zero Window biểu thị trạng thái bộ đệm nhận, Window Update thông báo khả năng nhận mới, còn Zero Window Probe giúp kết nối không bị mắc kẹt khi sender chưa biết cửa sổ đã mở hay chưa.

Sau bài học, bạn có thể:

- Giải thích receive window và cách receiver quảng bá nó bằng TCP header.
- Phân biệt Zero Window với congestion window và packet loss.
- Mô tả quá trình cửa sổ đóng lại rồi mở lại bằng Window Update.
- Giải thích persist timer và mục đích của Zero Window Probe.
- Đọc sequence number, ACK và window value trong một ví dụ Zero Window.
- Dùng Wireshark, `tcpdump` và công cụ hệ điều hành để chẩn đoán receiver bị chậm đọc dữ liệu.

## 1. Receive window và flow control

### 1.1. Receiver thông báo còn nhận được bao nhiêu dữ liệu

TCP là giao thức truyền luồng byte. Bên nhận có bộ đệm để giữ dữ liệu đã đến trước khi ứng dụng đọc bằng `recv()` hoặc API tương đương. Receiver quảng bá **receive window (rwnd)** để cho sender biết nó còn có thể nhận thêm bao nhiêu byte.

Trong TCP header, trường Window dài 16 bit. Khi không dùng Window Scale, giá trị này biểu thị số byte receiver sẵn sàng nhận thêm tính từ acknowledgment number hiện tại. Sender dùng thông tin đó để giới hạn lượng dữ liệu chưa được xác nhận mà nó đưa vào luồng.

Ví dụ, nếu receiver gửi:

```text
ACK=5000, Window=4000
```

thì receiver đã nhận liên tục đến byte 4999 và đang quảng bá rằng có thể nhận thêm tối đa khoảng 4.000 byte trong sequence space tiếp theo. Cạnh phải của cửa sổ được quảng bá ở ví dụ đơn giản là `5000 + 4000 = 9000`.

Window là thông tin về khả năng tiếp nhận ở đầu nhận. Nó không phải tốc độ mạng và cũng không phải số byte chắc chắn sẽ được ứng dụng xử lý ngay lập tức.

### 1.2. Vì sao receive window có thể giảm?

Receive window phụ thuộc lượng bộ đệm mà TCP stack có thể dành cho dữ liệu của kết nối. Nếu ứng dụng đọc dữ liệu chậm hơn tốc độ mạng đưa dữ liệu đến, dữ liệu tích tụ trong receive buffer. Khi vùng trống còn lại giảm, receiver quảng bá cửa sổ nhỏ hơn.

Những nguyên nhân thường gặp:

- Ứng dụng nhận dữ liệu chậm hoặc tạm dừng đọc socket.
- Tiến trình bị CPU-bound, bị treo hoặc chờ một tác vụ khác.
- Ứng dụng xử lý dữ liệu tuần tự trong khi sender truyền nhanh.
- Receive buffer nhỏ so với tốc độ và độ trễ của kết nối.
- Máy nhận chịu áp lực bộ nhớ hoặc có nhiều kết nối cùng tiêu thụ bộ đệm.

Khi receive buffer đầy, receiver có thể quảng bá Window bằng 0. Đây là cơ chế bảo vệ receiver, không nhất thiết là lỗi của đường truyền.

### 1.3. Flow control khác congestion control

TCP có hai giới hạn quan trọng đối với dữ liệu đang bay:

- **Receive window (rwnd):** giới hạn do receiver quảng bá để bảo vệ bộ đệm nhận.
- **Congestion window (cwnd):** giới hạn do sender điều chỉnh để tránh làm mạng bị tắc nghẽn.

Sender thường bị giới hạn bởi giá trị nhỏ hơn trong hai giới hạn này, cùng các điều kiện giao thức khác:

\[
FlightSize \leq \min(rwnd, cwnd)
\]

Trong đó `FlightSize` là lượng dữ liệu đã gửi nhưng chưa được xác nhận. Công thức là mô hình khái quát; cách TCP stack lập lịch gửi còn phụ thuộc pacing, recovery và các quy tắc khác.

| Tiêu chí | Flow control | Congestion control |
|---|---|---|
| Bảo vệ ai? | Receiver | Mạng trên đường đi |
| Giới hạn chính | Receive window (rwnd) | Congestion window (cwnd) |
| Tín hiệu | Window được quảng bá trong TCP header | ACK, loss, ECN và thuật toán congestion control |
| Ví dụ vấn đề | Ứng dụng nhận không đọc kịp | Router hoặc liên kết bị quá tải |

Zero Window là trạng thái flow control. Không nên kết luận mạng đang tắc nghẽn chỉ vì receiver quảng bá Window bằng 0.

## 2. Cách đọc trường Window và Window Scale

### 2.1. Trường Window 16 bit

TCP header dành 16 bit cho trường Window. Nếu chỉ dùng giá trị thô, cửa sổ tối đa biểu diễn trực tiếp là 65.535 byte. Trên các kết nối băng thông cao hoặc RTT lớn, giới hạn này có thể quá nhỏ để giữ đủ dữ liệu đang bay trên đường truyền.

TCP Window Scale cho phép hai đầu thương lượng hệ số mở rộng trong SYN. Sau khi thương lượng thành công, giá trị cửa sổ thực tế được tính theo:

\[
rwnd = WindowField \times 2^{shift}
\]

Ví dụ, trường Window có giá trị 20.000 và shift count là 4 thì cửa sổ hiệu dụng là `20.000 × 16 = 320.000 byte`.

Window Scale được trao đổi riêng theo từng hướng. Hệ số mà một đầu quảng bá áp dụng cho trường Window mà chính đầu đó gửi. Trường Window trong SYN và SYN-ACK không được scale; việc diễn giải theo hệ số bắt đầu sau khi bắt tay theo quy tắc TCP.

### 2.2. Window bằng 0 vẫn bằng 0 sau scaling

Nếu WindowField bằng 0, receive window hiệu dụng vẫn là 0 dù kết nối đã thương lượng Window Scale. Phép nhân với hệ số không làm cửa sổ mở lại.

Ví dụ:

| WindowField | Shift | Receive window hiệu dụng |
|---:|---:|---:|
| 10.000 | 3 | 80.000 byte |
| 4.000 | 5 | 128.000 byte |
| 0 | 7 | 0 byte |

Khi đọc Wireshark, cần phân biệt **Window size value** (giá trị thô trong header) với **Calculated window size** (giá trị đã áp dụng Window Scale nếu có). Tên trường hiển thị có thể khác theo phiên bản Wireshark.

## 3. Zero Window: receiver tạm thời không thể nhận thêm

### 3.1. Điều gì xảy ra khi cửa sổ bằng 0?

Khi receive buffer không còn chỗ trống phù hợp, receiver có thể gửi ACK với Window bằng 0. ACK vẫn xác nhận dữ liệu đã nhận liên tục; trường Window chỉ thông báo rằng receiver hiện không thể nhận thêm dữ liệu mới vượt quá cạnh trái của cửa sổ.

Ví dụ:

```text
Receiver -> Sender
ACK=9000, Window=0
```

Điều đó có nghĩa receiver đang chờ byte 9000 theo ACK tích lũy và hiện quảng bá không còn receive window khả dụng. Sender phải dừng việc gửi dữ liệu mới vượt quá cửa sổ đã quảng bá.

### 3.2. Dữ liệu đang trên đường có thể vẫn đến

Zero Window không thể thu hồi những segment đã được sender truyền trước khi nhận ACK đóng cửa sổ. Một lượng dữ liệu đang bay có thể vẫn đến receiver sau khi cửa sổ đã được quảng bá bằng 0. Receiver có thể xử lý những byte nằm trong phạm vi cửa sổ đã cho phép trước đó; dữ liệu vượt giới hạn có thể bị từ chối và dẫn đến ACK lặp hoặc xử lý theo quy tắc TCP.

Vì vậy, sau khi thấy Zero Window, vẫn có thể quan sát một vài segment dữ liệu đến receiver. Điều đó không nhất thiết chứng minh sender bỏ qua flow control; các segment có thể đã được gửi trước khi thông báo Window=0 đến sender.

### 3.3. Zero Window không đóng kết nối

Zero Window không phải FIN, RST hay trạng thái TCP CLOSED. Kết nối vẫn có thể tồn tại và tiếp tục trao đổi dữ liệu theo chiều ngược lại. Ví dụ, server có thể tạm thời không nhận thêm request từ client nhưng vẫn gửi dữ liệu response theo chiều server → client nếu cửa sổ chiều đó còn mở.

Hai hướng TCP có receive window độc lập. Cửa sổ bằng 0 ở chiều A → B không tự động làm chiều B → A bằng 0.

### 3.4. Một ví dụ về nguyên nhân

Giả sử server gửi một luồng dữ liệu lớn cho client. Ứng dụng client đọc socket chậm vì đang ghi dữ liệu xuống đĩa. TCP receive buffer của client dần đầy. Client quảng bá cửa sổ nhỏ hơn, rồi gửi ACK với Window=0.

Server tạm dừng gửi dữ liệu mới. Khi ứng dụng client ghi xong và đọc thêm từ socket, receive buffer có chỗ trống. Client có thể gửi Window Update để server tiếp tục truyền.

Vấn đề nằm ở tốc độ ứng dụng tiêu thụ dữ liệu so với tốc độ TCP nhận dữ liệu. Tăng băng thông mạng hoặc thay đổi congestion control không trực tiếp giải quyết nguyên nhân ứng dụng đọc chậm.

## 4. Window Update: thông báo cửa sổ đã mở lại

### 4.1. Receiver quảng bá vùng trống mới

Khi ứng dụng đọc dữ liệu khỏi receive buffer, TCP stack có thể quảng bá receive window lớn hơn. Một segment có ACK và trường Window mới được gửi về sender; thông báo này thường được gọi là **Window Update**.

Window Update không phải một cờ TCP riêng. Nó là một segment TCP (thường mang ACK) có giá trị Window thể hiện cạnh phải của cửa sổ đã tiến lên so với thông tin trước đó.

Ví dụ:

```text
Receiver -> Sender
ACK=9000, Window=0       (buffer đầy)
ACK=9000, Window=8000    (ứng dụng đã đọc bớt dữ liệu)
```

ACK vẫn là 9000 vì không có byte mới nào được nhận từ sender trong ví dụ; điều thay đổi là receive window đã mở thêm 8.000 byte.

### 4.2. Cạnh phải của cửa sổ

Có thể hình dung cửa sổ nhận bằng hai mốc:

- **Left edge:** byte tiếp theo receiver đang chờ, thường gắn với acknowledgment number.
- **Right edge:** byte cuối cùng nằm trong vùng receiver đã cho phép nhận.

Nếu ACK là 9000 và Window là 8000, cạnh phải theo mô hình đơn giản là 17.000. Nếu Window bằng 0, cạnh phải trùng với left edge. Khi receiver đọc dữ liệu và mở thêm 8.000 byte, cạnh phải tiến đến 17.000.

Việc cửa sổ mở rộng không nhất thiết làm ACK tăng. ACK tiến lên khi nhận thêm dữ liệu liên tục; Window có thể tăng khi ứng dụng giải phóng bộ đệm. Đây là hai thông tin độc lập trong cùng TCP header.

### 4.3. Receiver có thể không quảng bá mọi thay đổi nhỏ

Nếu receiver gửi Window Update cho từng byte trống vừa được giải phóng, số lượng ACK có thể tăng rất nhiều và gây overhead. TCP triển khai các chính sách tránh **Silly Window Syndrome (SWS)**, trong đó receiver có thể trì hoãn cập nhật cửa sổ cho đến khi có đủ không gian trống theo một ngưỡng phù hợp.

Vì vậy, ứng dụng đọc thêm một ít dữ liệu không có nghĩa sender sẽ ngay lập tức nhận được một Window Update. Receiver có thể chờ đến khi vùng trống đủ lớn hoặc đến thời điểm gửi ACK phù hợp.

### 4.4. Window Update có thể bị mất hoặc đến trễ

Nếu Window Update bị mất trên đường về, sender vẫn tin rằng cửa sổ đang bằng 0 hoặc vẫn nhỏ hơn thực tế. Receiver đã có chỗ trống, nhưng sender chưa biết điều đó. Nếu không có cơ chế thăm dò, kết nối có nguy cơ chờ vô thời hạn.

TCP sử dụng persist timer và Zero Window Probe để tránh tình huống này. Sender định kỳ thăm dò peer nhằm lấy lại thông tin cửa sổ hiện tại.

## 5. Zero Window Probe và persist timer

### 5.1. Vì sao cần probe?

Giả sử receiver quảng bá Window=0. Sau đó ứng dụng đọc dữ liệu và receive buffer có chỗ trống, nhưng Window Update bị mất. Sender không nhận được thông báo rằng cửa sổ đã mở, nên tiếp tục dừng dữ liệu mới.

Nếu sender chỉ chờ một Window Update tiếp theo, nhưng receiver không gửi thêm vì cho rằng update trước đã được truyền, hai bên có thể mắc kẹt. **Persist timer** giúp sender định kỳ gửi probe để hỏi receiver về cửa sổ hiện tại.

### 5.2. Probe có mục đích khác retransmission do mất dữ liệu

**Zero Window Probe (ZWP)** là một segment thăm dò được gửi khi peer đã quảng bá receive window bằng 0 và sender cần biết cửa sổ có thay đổi hay không. Probe thường mang một lượng dữ liệu rất nhỏ hoặc kiểm tra vùng sequence gần cạnh cửa sổ; dạng packet cụ thể phụ thuộc TCP stack.

Probe không có nghĩa TCP đã xác định dữ liệu trước đó bị mất. Mục đích chính là kích thích receiver phản hồi ACK kèm giá trị Window hiện tại.

Khi receiver nhận probe, nó phản hồi ACK. Nếu cửa sổ vẫn bằng 0, sender tiếp tục chờ và thăm dò theo persist timer. Nếu cửa sổ đã mở, ACK/Window Update cho biết lượng không gian nhận mới và sender có thể tiếp tục gửi dữ liệu theo các giới hạn flow control và congestion control.

### 5.3. Persist timer tránh kết nối mắc kẹt

Persist timer được quản lý bởi TCP stack ở phía gửi. Khi cửa sổ peer bằng 0, sender không thể tiếp tục truyền dữ liệu mới bình thường, nhưng vẫn cần duy trì khả năng phát hiện khi cửa sổ mở lại.

Các lần probe thường được giãn cách theo timer và có thể dùng backoff để tránh tạo tải quá mức. Thời gian chính xác, cách chọn byte probe và chính sách retry phụ thuộc hệ điều hành/TCP stack. Ứng dụng có thể đặt timeout riêng để quyết định khi nào từ bỏ kết nối, nhưng timeout ứng dụng khác với persist timer của TCP.

### 5.4. Probe không phải keepalive

Zero Window Probe và TCP keepalive đều có thể tạo packet nhỏ trên một kết nối ít hoạt động, nhưng mục tiêu khác nhau:

| Cơ chế | Mục đích | Điều kiện điển hình |
|---|---|---|
| Zero Window Probe | Kiểm tra receive window đã mở lại hay chưa | Peer quảng bá Window=0 và sender đang chờ |
| TCP keepalive | Kiểm tra peer/đường kết nối còn phản hồi khi kết nối rảnh lâu | Kết nối ít hoặc không có dữ liệu trong thời gian dài, nếu keepalive được bật |
| Retransmission | Gửi lại dữ liệu chưa được xác nhận | Có tín hiệu mất hoặc retransmission timer hết hạn |

Không nên nhầm một packet probe trong Wireshark với keepalive hoặc retransmission thông thường. Hãy xem window trước đó, sequence number, payload length, ACK và trạng thái luồng.

## 6. Vòng đời của một Zero Window

### 6.1. Timeline cơ bản

Giả sử client gửi dữ liệu đến server. Receive buffer phía server dần đầy vì ứng dụng server đọc chậm.

```text
Client (sender)                              Server (receiver)
      |                                             |
      |------ Data -------------------------------->| buffer nhận dần đầy
      |<----- ACK, Window=4000 ---------------------| còn 4 KB
      |------ Data -------------------------------->| tiếp tục nhận
      |<----- ACK, Window=0 ------------------------| buffer đầy
      |                                             |
      |  dừng gửi dữ liệu mới                       | ứng dụng đọc bớt
      |                                             |
      |------ Zero Window Probe ------------------>| hỏi cửa sổ hiện tại
      |<----- ACK, Window=0 ------------------------| vẫn chưa có chỗ
      |                                             |
      |  persist timer chờ rồi probe lại            | ứng dụng đọc thêm
      |                                             |
      |------ Zero Window Probe ------------------>| receiver phản hồi
      |<----- ACK, Window=8000 ---------------------| cửa sổ mở lại
      |                                             |
      |------ Data tiếp tục ----------------------->| nhận dữ liệu mới
```

Sơ đồ là ví dụ khái quát. Trong capture thực tế, các ACK có thể được gộp với dữ liệu chiều ngược lại, probe có thể xuất hiện với cách mã hóa khác nhau và số lần probe phụ thuộc timer.

### 6.2. Những gì sender biết và không biết

Khi nhận Window=0, sender biết peer hiện không quảng bá không gian nhận mới. Sender không biết chính xác ứng dụng peer đang làm gì, còn bao lâu mới đọc dữ liệu hoặc vì sao receive buffer đầy.

Khi gửi Zero Window Probe, sender chỉ yêu cầu peer phản hồi trạng thái hiện tại. Probe không cho biết nguyên nhân ứng dụng chậm; muốn xác định nguyên nhân cần quan sát tiến trình, receive buffer, CPU và tốc độ đọc socket ở máy nhận.

### 6.3. Chiều ngược lại vẫn có thể hoạt động

TCP full-duplex có receive window độc lập ở mỗi hướng. Nếu server quảng bá Window=0 cho dữ liệu client → server, server vẫn có thể gửi dữ liệu cho client nếu cửa sổ client → server còn mở. Một ứng dụng có thể bị chặn ở thao tác gửi theo một hướng nhưng vẫn nhận dữ liệu chiều ngược lại.

Điều này hữu ích khi phân tích ứng dụng request/response: đừng giả định một Zero Window làm toàn bộ kết nối ngừng hoạt động.

## 7. Nguyên nhân thường gặp và cách xử lý

### 7.1. Ứng dụng nhận không đọc kịp

Đây là nguyên nhân phổ biến. Một tiến trình có thể:

- Đọc socket theo từng khối lớn nhưng giữa các lần đọc có thời gian chờ dài.
- Chờ ghi dữ liệu xuống đĩa hoặc gọi dịch vụ bên ngoài trước khi đọc tiếp.
- Xử lý đồng bộ khiến luồng nhận bị chặn.
- Dùng event loop nhưng handler xử lý quá lâu, không trả quyền điều khiển để đọc socket.

Hướng xử lý là cải thiện tốc độ tiêu thụ dữ liệu: dùng luồng đọc riêng hoặc I/O bất đồng bộ, giới hạn công việc đồng bộ trong event loop, xử lý theo pipeline và theo dõi độ trễ ghi đĩa/dịch vụ phụ thuộc.

### 7.2. Receive buffer quá nhỏ hoặc cấu hình không phù hợp

Receive buffer nhỏ có thể đầy nhanh khi tốc độ nhận cao hoặc RTT lớn. Tuy nhiên, chỉ tăng buffer không phải lúc nào cũng giải quyết được vấn đề nếu ứng dụng liên tục đọc chậm.

Hãy đo tốc độ ứng dụng tiêu thụ dữ liệu, lượng dữ liệu đang chờ và bộ nhớ sử dụng trước khi thay đổi socket buffer. Việc tăng buffer trên nhiều kết nối có thể làm tăng mức dùng bộ nhớ của máy chủ.

### 7.3. Máy nhận bị thiếu tài nguyên

CPU quá tải, áp lực bộ nhớ, garbage collection kéo dài hoặc I/O chậm đều có thể khiến ứng dụng không đọc socket đủ nhanh. Khi đó, TCP flow control phản ánh đúng tình trạng receiver đang thiếu khả năng tiếp nhận.

Kiểm tra CPU, memory pressure, thread/event loop, disk latency và các tác vụ phụ thuộc ở máy nhận. Chỉ nhìn packet capture không thể xác định chắc chắn tiến trình nào đang làm chậm việc đọc.

### 7.4. Không nhầm Zero Window với lỗi mạng

| Quan sát | Hướng điều tra |
|---|---|
| Receiver liên tục quảng bá Window=0 | Kiểm tra ứng dụng đọc socket, receive buffer và tài nguyên receiver. |
| Window=0 rồi mở lại sau một khoảng thời gian | Kiểm tra chu kỳ xử lý hoặc tác vụ khiến ứng dụng đọc theo đợt. |
| Sender gửi nhiều Zero Window Probe | Kiểm tra Window Update có bị mất/trễ và receiver có tiếp tục bị đầy buffer không. |
| Window mở lại nhưng throughput vẫn thấp | Kiểm tra cwnd, RTT, loss, pacing, CPU và giới hạn ứng dụng. |
| Chỉ một hướng bị Zero Window | Xác định đúng receiver của hướng đó; hướng ngược lại có receive window riêng. |
| Có retransmission cùng lúc với Zero Window | Phân tích riêng loss recovery và flow control; hai hiện tượng có thể đồng thời xảy ra. |

## 8. Chẩn đoán bằng Wireshark và tcpdump

### 8.1. Wireshark: nhận diện Zero Window

Wireshark có các nhãn phân tích TCP hữu ích:

```text
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.analysis.zero_window_probe
```

Các filter này giúp tìm packet được Wireshark phân loại là Zero Window, Window Update hoặc Zero Window Probe. Nhãn là kết quả phân tích dựa trên capture và có thể bị ảnh hưởng nếu capture thiếu packet, bắt đầu giữa luồng hoặc có offload.

Trong packet details, xem:

- Acknowledgment Number: byte tiếp theo receiver đang chờ.
- Window size value: giá trị thô trong TCP header.
- Calculated window size: giá trị sau khi áp dụng Window Scale nếu đã thương lượng.
- TCP payload length và sequence number: dữ liệu nào đang được gửi trong lúc cửa sổ đóng.
- Thời điểm giữa các Zero Window Probe: giúp nhận biết persist probing.

### 8.2. Đọc một chuỗi packet

Ví dụ một luồng hiển thị:

```text
Server -> Client: ACK=12000, Window=0
Client -> Server: Zero Window Probe
Server -> Client: ACK=12000, Window=0
Client -> Server: Zero Window Probe
Server -> Client: ACK=12000, Window=8000
Client -> Server: Data, Seq=12000, Len=4000
```

Diễn giải:

1. Server thông báo hiện không còn receive window.
2. Client tạm dừng dữ liệu mới và gửi probe theo persist timer.
3. Server vẫn báo Window=0 ở lần phản hồi đầu.
4. Sau khi có chỗ trống, server quảng bá Window=8000.
5. Client tiếp tục gửi dữ liệu mới trong giới hạn cửa sổ được mở và congestion window.

Giá trị sequence/ACK cụ thể trong capture phụ thuộc trạng thái luồng; ví dụ chỉ minh họa cách đọc.

### 8.3. Thu capture bằng tcpdump

Trên Linux, có thể thu lưu lượng của một peer:

```bash
sudo tcpdump -ni eth0 -s 0 -w zero-window.pcap 'tcp and host 192.0.2.25'
```

Thay giao diện và địa chỉ bằng môi trường kiểm thử. Mở tệp trong Wireshark, lọc theo TCP stream rồi tìm Zero Window, Window Update và Zero Window Probe.

Nếu có thể, thu đồng thời ở cả sender và receiver. Capture tại receiver cho biết dữ liệu đã đến và ACK/Window Update đã được phát hay chưa; capture tại sender cho biết ACK/Window Update có đến nơi và probe được gửi lúc nào.

### 8.4. Kiểm tra socket trên hệ điều hành

Linux:

```bash
ss -tin
```

`ss -i` có thể hiển thị thông tin TCP nội bộ như RTT, retransmission, cửa sổ gửi hoặc receive-space tùy kernel và iproute2. Không phải phiên bản nào cũng hiển thị trực tiếp mọi giá trị receive window đã quảng bá hoặc trạng thái persist. Dùng kết quả cùng packet capture và số liệu ứng dụng.

Windows:

```powershell
Get-NetTCPConnection
netstat -ano -p tcp
```

Các lệnh này giúp xác định kết nối và PID sở hữu, nhưng không nhất thiết hiển thị đầy đủ trạng thái receive buffer hoặc persist timer. Cần kết hợp công cụ giám sát tiến trình, hiệu năng và packet capture.

## 9. Quy trình điều tra Zero Window

Khi thấy một kết nối bị dừng gửi và Wireshark báo Zero Window, hãy thực hiện theo thứ tự:

1. Xác định TCP stream và hướng nào quảng bá Window=0. Receiver của hướng đó là máy cần điều tra.
2. Ghi lại ACK number, Window size value và Calculated window size; xác minh Window Scale đã được thương lượng chưa.
3. Xem thời điểm cửa sổ bắt đầu bằng 0, thời gian kéo dài và số lần Window Update.
4. Kiểm tra sender có ngừng dữ liệu mới và phát Zero Window Probe theo thời gian hay không.
5. Nếu receiver gửi Window Update, xác định update có đến sender hay không bằng capture ở cả hai phía.
6. Trên receiver, kiểm tra ứng dụng có đọc socket đều đặn không, có bị block hoặc xử lý chậm không.
7. Kiểm tra CPU, memory pressure, receive buffer, disk I/O và các tác vụ phụ thuộc.
8. Sau khi cửa sổ mở lại, đo throughput và xem có còn giới hạn bởi cwnd, RTT, loss hoặc ứng dụng không.
9. Nếu thay đổi socket buffer hoặc logic ứng dụng, đo lại với tải đại diện và theo dõi mức dùng bộ nhớ.

Đừng chỉ tăng send buffer ở sender để xử lý Zero Window. Nút thắt thường nằm ở khả năng nhận/đọc của peer; send buffer lớn hơn có thể chỉ làm dữ liệu chờ lâu hơn ở phía gửi.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Zero Window nghĩa là kết nối TCP đã đóng | Kết nối vẫn có thể tồn tại; receiver chỉ tạm thời không quảng bá chỗ nhận dữ liệu mới. |
| Zero Window là congestion window bằng 0 | Đây là receive window (rwnd), thuộc flow control; cwnd là giới hạn do congestion control. |
| Window Update là một cờ TCP riêng | Nó là segment TCP, thường có ACK, mang giá trị Window mới. |
| ACK phải tăng khi Window mở lại | ACK và Window độc lập; ACK có thể giữ nguyên trong khi Window tăng. |
| Sender phải đóng kết nối khi nhận Window=0 | Sender tạm dừng dữ liệu mới và tiếp tục thăm dò theo persist timer. |
| Zero Window Probe là retransmission do mất dữ liệu | Probe chủ yếu hỏi lại trạng thái cửa sổ; nó không tự chứng minh có data loss. |
| Probe và keepalive giống nhau | Probe kiểm tra cửa sổ nhận; keepalive kiểm tra peer trên kết nối rảnh lâu. |
| Window Scale làm giá trị 0 thành giá trị dương | `0 × 2^shift` vẫn bằng 0. |
| Thấy một segment sau Zero Window nghĩa sender vi phạm flow control | Segment có thể đã được gửi trước khi sender nhận thông báo đóng cửa sổ. |
| Tăng buffer luôn giải quyết Zero Window | Nếu ứng dụng vẫn đọc chậm, buffer lớn hơn chỉ trì hoãn thời điểm cửa sổ đóng lại và tăng dùng bộ nhớ. |

## 11. Tự kiểm tra

**Tình huống 1:** Receiver gửi `ACK=5000, Window=0`. Điều này nói gì về dữ liệu và khả năng nhận tiếp?

**Gợi ý:** Receiver đã nhận liên tục đến byte 4999, đang chờ byte 5000 và hiện quảng bá không có receive window khả dụng cho dữ liệu mới.

**Tình huống 2:** Sau đó receiver gửi `ACK=5000, Window=6000`. Vì sao ACK không đổi nhưng sender có thể tiếp tục gửi?

**Gợi ý:** ACK vẫn chỉ byte tiếp theo đang chờ; Window tăng cho biết receiver đã có thêm chỗ trống. Sender có thể gửi trong cửa sổ mới nếu cwnd và các điều kiện khác cho phép.

**Tình huống 3:** Sender phát Zero Window Probe nhiều lần nhưng receiver vẫn trả Window=0. Cần kiểm tra điều gì?

**Gợi ý:** Kiểm tra ứng dụng receiver có đọc socket hay không, receive buffer có được giải phóng, tiến trình có bị block hoặc thiếu tài nguyên, và persist timer có đang hoạt động.

**Tình huống 4:** Receiver đã mở cửa sổ nhưng sender vẫn dừng. Có thể có nguyên nhân nào khác?

**Gợi ý:** Window Update có thể bị mất hoặc chưa đến sender; sender còn có thể bị giới hạn bởi cwnd, RTO, pacing, dữ liệu chưa được xác nhận hoặc ứng dụng chưa cung cấp dữ liệu mới.

**Tình huống 5:** Một hướng TCP có Zero Window. Hướng còn lại có bắt buộc phải ngừng gửi không?

**Gợi ý:** Không. Mỗi hướng có receive window riêng. Hướng ngược lại vẫn có thể truyền nếu receive window của peer ở hướng đó còn mở.

## Kết luận

Receive window cho sender biết receiver còn có thể tiếp nhận bao nhiêu byte. Khi bộ đệm nhận đầy, receiver quảng bá Zero Window để tạm dừng dữ liệu mới. Khi ứng dụng đọc bớt dữ liệu, receiver gửi Window Update để mở rộng cạnh phải của cửa sổ. Nếu update bị mất hoặc sender chưa biết cửa sổ đã mở, persist timer kích hoạt Zero Window Probe để hỏi lại trạng thái. Zero Window thuộc flow control và khác congestion control, retransmission hay đóng kết nối. Muốn chẩn đoán đúng, hãy xác định hướng quảng bá cửa sổ bằng 0, theo dõi ACK/window value, kiểm tra probe/update ở hai đầu và đo khả năng ứng dụng receiver tiêu thụ dữ liệu.
