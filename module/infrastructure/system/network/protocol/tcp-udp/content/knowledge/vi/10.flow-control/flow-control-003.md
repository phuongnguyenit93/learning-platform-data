# Send Window và lượng dữ liệu chưa được xác nhận

TCP cho phép bên gửi truyền nhiều byte trước khi phải chờ ACK cho từng byte. Tuy nhiên, lượng dữ liệu được phép đang bay trên mạng có giới hạn. **Send Window** mô tả vùng số thứ tự mà bên gửi có thể sử dụng theo thông tin cửa sổ nhận do peer quảng bá. TCP đồng thời theo dõi byte đã gửi nhưng chưa được xác nhận để biết còn bao nhiêu chỗ trong cửa sổ.

Các biến `SND.UNA`, `SND.NXT` và `SND.WND` giúp mô tả trạng thái gửi. `SND.UNA` là byte đầu tiên chưa được xác nhận; `SND.NXT` là số thứ tự kế tiếp mà bên gửi dự định sử dụng; `SND.WND` là kích thước cửa sổ gửi hiện tại dựa trên quảng bá của bên nhận. Hiệu giữa `SND.NXT` và `SND.UNA` cho biết lượng dữ liệu đang chờ xác nhận (*FlightSize*) trong trường hợp luồng dữ liệu thông thường.

Sau bài học, bạn có thể:

- Giải thích Send Window và các biến `SND.UNA`, `SND.NXT`, `SND.WND`.
- Tính lượng dữ liệu đang chờ ACK và phần cửa sổ còn có thể sử dụng.
- Mô tả cách ACK làm cửa sổ trượt và giải phóng chỗ cho dữ liệu mới.
- Phân biệt receive window (`rwnd`) với congestion window (`cwnd`).
- Tính giới hạn gửi hiệu dụng từ `rwnd`, `cwnd` và FlightSize.
- Giải thích zero window, window update và cơ chế persist probe.
- Quan sát cửa sổ gửi/nhận và dữ liệu chưa xác nhận trong Wireshark cùng công cụ hệ điều hành.

## 1. Vì sao TCP cần Send Window?

TCP cung cấp một luồng byte có thứ tự. Nếu bên gửi phải đợi ACK sau mỗi segment mới được gửi segment tiếp theo, hiệu suất sẽ rất thấp trên đường truyền có độ trễ lớn. TCP cho phép gửi một lượng dữ liệu nhất định mà chưa cần nhận ACK ngay, nhờ cơ chế cửa sổ trượt (*sliding window*).

Send Window giới hạn vùng sequence number mà bên gửi được phép sử dụng. Bên nhận quảng bá lượng bộ đệm mà nó có thể dành cho dữ liệu mới. Khi bên nhận đọc dữ liệu khỏi receive buffer, không gian bộ đệm được giải phóng và nó có thể quảng bá cửa sổ lớn hơn. ACK cũng cho bên gửi biết dữ liệu nào đã được xác nhận để cập nhật ranh giới trái của cửa sổ.

Mục tiêu chính của cửa sổ nhận là **flow control**: ngăn bên gửi đẩy dữ liệu nhanh hơn khả năng tiếp nhận của peer. TCP còn có congestion control để bảo vệ mạng khỏi tắc nghẽn; hai cơ chế có liên quan đến giới hạn gửi nhưng giải quyết hai vấn đề khác nhau.

## 2. Ba biến trạng thái quan trọng ở phía gửi

TCP mô tả trạng thái truyền dữ liệu bằng một số biến. Ba biến cần nắm trước tiên:

| Biến | Ý nghĩa | Cách hiểu |
|---|---|---|
| `SND.UNA` | Send Unacknowledged | Số thứ tự đầu tiên chưa được xác nhận; ranh giới trái của vùng dữ liệu chưa ACK |
| `SND.NXT` | Send Next | Số thứ tự kế tiếp mà bên gửi dự định dùng cho dữ liệu hoặc sequence space tiếp theo |
| `SND.WND` | Send Window | Kích thước cửa sổ gửi hiện tại dựa trên cửa sổ nhận mà peer quảng bá |

Trong một luồng dữ liệu đã thiết lập, nếu tạm bỏ qua SYN/FIN và chỉ xét byte payload, lượng dữ liệu đã gửi nhưng chưa được xác nhận là:

\[
\text{FlightSize} = \text{SND.NXT} - \text{SND.UNA}
\]

Sequence number là số 32 bit nên phép trừ phải được hiểu theo modulo `2^32`. Khi cửa sổ hoạt động nhỏ hơn nửa không gian số thứ tự, hiệu tuần hoàn biểu diễn đúng khoảng byte đang chờ xác nhận.

### Ví dụ trạng thái gửi

Giả sử:

- `SND.UNA = 1000`.
- `SND.NXT = 1600`.
- `SND.WND = 1000` byte.

Khi đó:

\[
\text{FlightSize} = 1600 - 1000 = 600\text{ byte}
\]

Ranh giới phải của Send Window là:

\[
\text{SND.UNA} + \text{SND.WND} = 2000
\]

Vùng cửa sổ hiện tại trải từ 1000 đến trước 2000. Bên gửi đã sử dụng 600 byte đầu tiên trong vùng đó, nên còn 400 byte chỗ trống theo cửa sổ nhận. Nếu congestion window cho phép và ứng dụng có dữ liệu, bên gửi có thể phát thêm tối đa 400 byte trong ví dụ này.

```text
Số thứ tự:  1000                    1600              2000
            |-----------------------|-----------------|
            đã gửi, chưa ACK         còn chỗ trong      ranh giới phải
            FlightSize = 600        Send Window        UNA + WND

SND.UNA = 1000
SND.NXT = 1600
SND.WND = 1000
```

## 3. Ranh giới trái, ranh giới phải và cửa sổ trượt

Send Window thường được mô tả bằng một khoảng sequence number:

\[
[\text{SND.UNA},\; \text{SND.UNA} + \text{SND.WND})
\]

Đây là khoảng nửa mở: ranh giới trái được tính vào cửa sổ, còn ranh giới phải không được tính. Trong khoảng này:

- Các byte trước `SND.UNA` đã được xác nhận.
- Các byte từ `SND.UNA` đến `SND.NXT - 1` đã gửi nhưng chưa được xác nhận.
- Các byte từ `SND.NXT` đến trước ranh giới phải là phần cửa sổ còn có thể sử dụng, nếu các giới hạn gửi khác cho phép.
- Các byte tại hoặc sau ranh giới phải chưa được phép gửi theo cửa sổ hiện tại.

Khi bên gửi nhận ACK mới xác nhận thêm dữ liệu, `SND.UNA` tiến lên. Ranh giới trái được dịch sang phải, giải phóng chỗ cho dữ liệu mới. Đó là lý do gọi là cửa sổ trượt.

### Ví dụ cửa sổ trượt sau ACK

Tiếp tục ví dụ trước. Ban đầu:

- `SND.UNA = 1000`.
- `SND.NXT = 1600`.
- `SND.WND = 1000`.
- FlightSize = 600 byte; còn 400 byte chỗ trống.

Giả sử bên gửi nhận `ACK=1400`, xác nhận thêm 400 byte. Nếu cửa sổ quảng bá vẫn là 1000 byte, trạng thái cập nhật thành:

- `SND.UNA = 1400`.
- `SND.NXT = 1600`.
- `SND.WND = 1000`.
- FlightSize = 200 byte.
- Ranh giới phải mới = 2400.

Lúc này còn 800 byte chỗ trống trước ranh giới phải. Cửa sổ đã trượt thêm 400 byte vì ACK xác nhận dữ liệu cũ, đồng thời vẫn giữ kích thước 1000 byte.

| Thời điểm | `SND.UNA` | `SND.NXT` | `SND.WND` | FlightSize | Chỗ trống theo cửa sổ |
|---|---:|---:|---:|---:|---:|
| Trước ACK | 1000 | 1600 | 1000 | 600 | 400 |
| Sau `ACK=1400` | 1400 | 1600 | 1000 | 200 | 800 |

Chỗ trống tăng 400 byte vì ACK đã xác nhận thêm 400 byte. Bên gửi có thể dùng phần chỗ trống đó để gửi dữ liệu mới, miễn là `cwnd`, dữ liệu ứng dụng và các điều kiện TCP khác cho phép.

## 4. FlightSize: lượng dữ liệu đang chờ xác nhận

**FlightSize** là lượng dữ liệu đã gửi nhưng chưa được cumulative ACK xác nhận. Đây là thước đo quan trọng để biết bao nhiêu dữ liệu đang ở trên đường truyền hoặc đang chờ được xác nhận.

FlightSize thay đổi theo hai sự kiện chính:

- Khi bên gửi phát thêm dữ liệu, `SND.NXT` tiến lên và FlightSize tăng.
- Khi nhận ACK mới tiến lên, `SND.UNA` tiến lên và FlightSize giảm.

Duplicate ACK có cùng ACK number không làm `SND.UNA` tiến lên, nên bản thân duplicate ACK không giảm FlightSize. SACK có thể cho biết một số khối dữ liệu ngoài thứ tự đã đến, nhưng không làm cumulative ACK tiến qua khoảng trống; vì vậy không nên đơn giản coi mọi byte được SACK là đã được cumulative ACK xác nhận.

### Ví dụ theo dõi FlightSize

Giả sử `SND.UNA=5000`, `SND.NXT=9000`, bên gửi đã phát 4.000 byte chưa được xác nhận:

| Sự kiện | `SND.UNA` | `SND.NXT` | FlightSize |
|---|---:|---:|---:|
| Ban đầu | 5000 | 9000 | 4000 byte |
| Gửi thêm 1000 byte | 5000 | 10000 | 5000 byte |
| Nhận `ACK=7000` | 7000 | 10000 | 3000 byte |
| Nhận duplicate `ACK=7000` | 7000 | 10000 | 3000 byte |
| Nhận `ACK=10000` | 10000 | 10000 | 0 byte |

Khi ACK tiến lên, vùng dữ liệu được xác nhận bị loại khỏi FlightSize. Nếu ACK đứng yên, dữ liệu chưa được xác nhận vẫn nằm trong vùng đang bay, dù bên nhận có thể đã giữ một số segment ngoài thứ tự.

## 5. Receive Window (`rwnd`) và Congestion Window (`cwnd`)

Hai giới hạn thường cùng quyết định bên gửi được phép có bao nhiêu dữ liệu chưa xác nhận:

- **Receive Window (`rwnd`):** do bên nhận quảng bá, phản ánh lượng bộ đệm nhận mà nó sẵn sàng dành cho dữ liệu mới. Nó bảo vệ máy nhận khỏi bị bên gửi làm tràn bộ đệm.
- **Congestion Window (`cwnd`):** được bên gửi điều chỉnh bằng thuật toán congestion control, dựa trên tình trạng đường truyền. Nó bảo vệ mạng khỏi lượng dữ liệu quá lớn gây tắc nghẽn.

Giới hạn dữ liệu chưa xác nhận hiệu dụng thường bị ràng buộc bởi giá trị nhỏ hơn giữa `rwnd` và `cwnd`:

\[
\text{Send Limit} = \min(\text{rwnd},\;\text{cwnd})
\]

Lượng dữ liệu mới có thể gửi thêm, trong mô hình đơn giản, là:

\[
\text{New Data Allowed} = \max(0,\;\min(\text{rwnd},\text{cwnd}) - \text{FlightSize})
\]

Công thức này giúp học cách kết hợp flow control và congestion control. TCP stack thực tế còn xét cửa sổ gửi đã cập nhật, sequence space, MSS, ứng dụng có dữ liệu hay không, pacing, trạng thái phục hồi mất gói và các giới hạn triển khai khác.

### Ví dụ: máy nhận là giới hạn chính

Giả sử:

- `rwnd = 12000` byte.
- `cwnd = 20000` byte.
- FlightSize = 9000 byte.

Giới hạn hiệu dụng là 12.000 byte vì receive window nhỏ hơn congestion window. Bên gửi còn có thể phát thêm tối đa 3.000 byte theo mô hình đơn giản. Mạng có thể chịu được nhiều hơn, nhưng bên nhận chỉ quảng bá 12.000 byte.

### Ví dụ: mạng là giới hạn chính

Giả sử:

- `rwnd = 30000` byte.
- `cwnd = 10000` byte.
- FlightSize = 7000 byte.

Giới hạn hiệu dụng là 10.000 byte vì congestion window nhỏ hơn. Bên gửi còn có thể phát thêm tối đa 3.000 byte. Receive buffer còn nhiều chỗ, nhưng congestion control chưa cho phép tăng dữ liệu đang bay vượt giới hạn của mạng.

| Trường hợp | `rwnd` | `cwnd` | FlightSize | Giới hạn hiệu dụng | Có thể gửi thêm |
|---|---:|---:|---:|---:|---:|
| Máy nhận giới hạn | 12.000 | 20.000 | 9.000 | 12.000 | 3.000 |
| Mạng giới hạn | 30.000 | 10.000 | 7.000 | 10.000 | 3.000 |

Đây là cách nhìn theo byte để hiểu hai cơ chế. Đừng dùng `rwnd` và `cwnd` như hai tên gọi của cùng một cửa sổ: một cửa sổ đến từ peer, cửa sổ kia do sender congestion control quản lý.

## 6. Bên nhận quảng bá cửa sổ như thế nào?

TCP header có trường **Window** dài 16 bit. Trong các kết nối không dùng Window Scale, giá trị quảng bá trực tiếp thể hiện số byte receive window mà bên nhận sẵn sàng tiếp nhận tính từ ACK number. Ví dụ, `ACK=5000` cùng window 4000 có thể biểu thị vùng nhận từ byte 5000 đến trước byte 9000.

Trường Window có 16 bit nên giá trị không scale tối đa là 65.535 byte. Để hỗ trợ cửa sổ lớn hơn, hai đầu có thể thương lượng TCP Window Scale trong handshake. Sau khi thương lượng, giá trị cửa sổ trong các segment thông thường được dịch trái theo shift count mà bên gửi quảng bá trong SYN:

\[
\text{Advertised Window} = \text{Window Field} \times 2^{\text{Scale}}
\]

Ví dụ, nếu trường Window bằng 10.000 và scale factor là 4, cửa sổ hiệu dụng là 160.000 byte. Window Scale được thương lượng độc lập cho mỗi chiều; scale mà một đầu quảng bá áp dụng cho trường Window do chính đầu đó gửi. Trường Window trong SYN không được scale.

Khi đọc capture, cần phân biệt giá trị raw 16 bit trong header với giá trị đã scale mà Wireshark hiển thị. Nếu bỏ qua Window Scale, bạn có thể đánh giá sai dung lượng receive buffer được quảng bá.

## 7. Zero Window và Window Update

Nếu receive buffer của bên nhận đầy hoặc gần đầy, nó có thể quảng bá cửa sổ bằng 0. Đây là **zero window**. Bên gửi phải ngừng phát dữ liệu mới theo chiều đó cho đến khi bên nhận thông báo có thêm chỗ. Dữ liệu đã gửi trước đó vẫn có thể được ACK hoặc xử lý; zero window không tự động hủy dữ liệu đang bay.

Khi ứng dụng bên nhận đọc dữ liệu khỏi buffer, không gian được giải phóng. TCP có thể gửi một ACK hoặc segment cập nhật Window để quảng bá giá trị lớn hơn 0. Segment như vậy thường được gọi là **window update**.

```text
Bên gửi                                      Bên nhận
   |                                            |
   |  dữ liệu                                  |
   |------------------------------------------->|
   |                                            | receive buffer đầy
   |  ACK, Window = 0                           |
   |<-------------------------------------------|
   |                                            |
   |  tạm dừng gửi dữ liệu mới                  |
   |                                            | ứng dụng đọc buffer
   |                                            | có thêm chỗ trống
   |  ACK/window update, Window > 0             |
   |<-------------------------------------------|
   |                                            |
   |  tiếp tục gửi theo giới hạn mới            |
   |------------------------------------------->|
```

### Persist timer và zero-window probe

Nếu window update bị mất, bên gửi có thể tiếp tục nghĩ rằng cửa sổ vẫn bằng 0; bên nhận lại nghĩ rằng mình đã quảng bá cửa sổ mới. Nếu không có cơ chế kiểm tra, hai bên có thể mắc kẹt.

TCP dùng **persist timer** để tránh tình trạng này. Khi cửa sổ được quảng bá bằng 0, bên gửi định kỳ gửi một probe nhỏ để kiểm tra xem cửa sổ đã mở lại chưa. Peer phản hồi bằng ACK kèm giá trị Window hiện tại. Khi cửa sổ lớn hơn 0, bên gửi có thể tiếp tục truyền dữ liệu theo giới hạn mới.

Zero-window probe là cơ chế duy trì tiến triển của flow control, không phải Fast Retransmit và cũng không có nghĩa ứng dụng đang gửi một thông điệp nghiệp vụ mới. Khoảng thời gian probe do TCP stack quản lý và có thể khác nhau theo hệ điều hành.

## 8. Send Window và wrap-around

Sequence number TCP dài 32 bit và quay vòng modulo `2^32`. Send Window vì vậy cũng có thể đi qua ranh giới `0xFFFFFFFF`.

Ví dụ:

- `SND.UNA = 0xFFFFFF00`.
- `SND.WND = 512` byte.

Ranh giới phải theo modulo `2^32` là `0x00000100`. Cửa sổ chứa các vị trí từ `0xFFFFFF00` đến `0xFFFFFFFF`, sau đó tiếp tục từ `0x00000000` đến `0x000000FF`.

Không được so sánh ranh giới cửa sổ bằng số nguyên thông thường rồi kết luận `0x00000100` nằm trước `0xFFFFFF00`. Cần dùng phép toán tuần hoàn và quy tắc nửa không gian. TCP giữ kích thước cửa sổ nhỏ hơn nửa sequence space để việc xác định vị trí trong cửa sổ không bị mơ hồ.

## 9. Quan sát Send Window và FlightSize

### Wireshark

Trong packet details, mở phần TCP để xem:

- **Window size value:** giá trị 16 bit trong TCP header.
- **Window size scaling factor:** hệ số scale nếu Window Scale đã được thương lượng.
- **Calculated window size:** cửa sổ hiệu dụng sau scaling, nếu công cụ có hiển thị.
- **Sequence Number / Acknowledgment Number:** xác định vùng byte đã gửi và đã được xác nhận.
- **TCP Segment Len:** số byte payload TCP trong segment.

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp` | Hiển thị các segment TCP |
| `tcp.window_size_value` | Lọc theo trường Window raw trong TCP header |
| `tcp.window_size == 0` | Tìm packet quảng bá cửa sổ hiệu dụng bằng 0, tùy trường được giải mã của phiên bản Wireshark |
| `tcp.analysis.zero_window` | Tìm dấu hiệu zero window ở phía nhận |
| `tcp.analysis.window_update` | Tìm các packet được nhận diện là cập nhật cửa sổ |
| `tcp.analysis.window_full` | Tìm dấu hiệu bên gửi đã sử dụng đầy cửa sổ được quảng bá |
| `tcp.analysis.zero_window_probe` | Tìm zero-window probe mà Wireshark nhận diện |
| `tcp.len > 0` | Chỉ hiển thị segment mang payload |

Để ước lượng FlightSize trong một luồng, theo dõi chiều gửi và hiệu giữa số thứ tự kế tiếp đã phát với ACK cộng dồn mới nhất. Cần tính đúng theo modulo `2^32`, xét payload length và cờ SYN/FIN nếu nằm trong giai đoạn mở/đóng kết nối. Với SACK hoặc dữ liệu ngoài thứ tự, cumulative ACK vẫn là ranh giới trái của vùng chưa được xác nhận liên tục.

### Linux: `ss`

Lệnh sau hiển thị thông tin TCP chi tiết hơn:

```bash
ss -tin
```

Tùy kernel và phiên bản iproute2, output có thể bao gồm RTT, congestion window, bytes đã gửi/được ACK, trạng thái giới hạn bởi receive window hoặc congestion window. Dùng các trường này để phân biệt ứng dụng bị giới hạn bởi peer nhận với bị giới hạn bởi congestion control.

### Windows

Các lệnh như `Get-NetTCPConnection` và `netstat -ano` hữu ích để xác định endpoint, trạng thái và PID sở hữu kết nối. Chúng không phải lúc nào cũng hiển thị đầy đủ `cwnd`, `rwnd` hoặc FlightSize. Khi cần xem window field, scale và ACK cụ thể, packet capture bằng Wireshark thường cung cấp thông tin trực tiếp hơn.

## 10. Ví dụ chẩn đoán

### Trường hợp A: bên gửi không phát thêm dù còn dữ liệu ứng dụng

Capture cho thấy bên nhận quảng bá Window nhỏ và lượng dữ liệu chưa ACK đã gần bằng cửa sổ đó. Bên gửi dừng phát segment mới.

Hướng phân tích:

1. Ghi ACK number và Window đã scale của bên nhận.
2. Tính ranh giới phải của Send Window.
3. Tính FlightSize từ `SND.NXT` và `SND.UNA`.
4. Kiểm tra phần cửa sổ còn trống.
5. Nếu receive window là giới hạn nhỏ nhất, điều tra tốc độ ứng dụng đọc dữ liệu ở bên nhận và receive buffer.

### Trường hợp B: receive window lớn nhưng tốc độ vẫn thấp

Bên nhận quảng bá cửa sổ lớn, nhưng bên gửi vẫn chỉ giữ một lượng dữ liệu nhỏ đang bay. Congestion window có thể nhỏ do RTT, khởi động kết nối, mất gói hoặc phản ứng congestion control.

Hướng phân tích:

- So sánh `rwnd` với ước lượng `cwnd` và FlightSize.
- Kiểm tra retransmission, duplicate ACK và RTO.
- Xem RTT và tốc độ ACK quay về.
- Không kết luận receive buffer là nút thắt chỉ vì tốc độ gửi thấp.

### Trường hợp C: zero window kéo dài

Bên nhận quảng bá Window bằng 0 trong thời gian dài. Bên gửi không phát dữ liệu mới, thỉnh thoảng gửi zero-window probe.

Hướng phân tích:

- Kiểm tra ứng dụng nhận có đang đọc socket không.
- Kiểm tra receive buffer và tình trạng xử lý của tiến trình.
- Xác nhận window update có được phát và đến bên gửi không.
- Kiểm tra persist probe/response để biết hai bên còn trao đổi được không.
- Nếu ứng dụng không thể xử lý dữ liệu, cần điều chỉnh tốc độ đọc hoặc backpressure ở tầng ứng dụng.

## 11. Bài thực hành

1. **Tính FlightSize:** cho `SND.UNA=1000`, `SND.NXT=1600`, `SND.WND=1000`. Tính FlightSize, ranh giới phải và số byte còn trống.
2. **Theo dõi cửa sổ trượt:** nhận `ACK=1400` trong ví dụ trên, giả sử Window không đổi. Tính lại `SND.UNA`, FlightSize, ranh giới phải và phần cửa sổ còn trống.
3. **So sánh `rwnd` và `cwnd`:** dùng `rwnd=12000`, `cwnd=20000`, FlightSize=9000; sau đó đổi thành `rwnd=30000`, `cwnd=10000`, FlightSize=7000. Xác định giới hạn hiệu dụng và lượng có thể gửi thêm.
4. **Quan sát Window Scale:** bắt đầu một kết nối mới và tìm Window Scale option trong SYN/SYN-ACK. So sánh raw Window field với giá trị hiệu dụng đã scale.
5. **Tạo zero window trong lab:** chạy receiver đọc chậm hoặc tạm dừng đọc socket, gửi dữ liệu từ sender và quan sát window giảm về 0. Tiếp tục đọc ở receiver để quan sát window update.
6. **Đối chiếu công cụ:** dùng `ss -tin` trên Linux và Wireshark để so sánh thông tin cửa sổ, ACK, RTT và dấu hiệu giới hạn gửi.

Chỉ thử nghiệm trên máy và mạng bạn kiểm soát. Khi ghi kết quả, nêu rõ chiều truyền, ACK number, Window raw/đã scale, FlightSize và giới hạn nào đang chi phối.

## 12. Những nhầm lẫn thường gặp

- **“Send Window bằng số byte còn trống.”** Không chính xác. Send Window là toàn bộ vùng sequence number được phép; phần còn trống phải trừ lượng dữ liệu đang chờ xác nhận.
- **“FlightSize là lượng dữ liệu trong receive buffer.”** Không. FlightSize là dữ liệu đã gửi nhưng chưa được cumulative ACK xác nhận.
- **“ACK trùng làm FlightSize giảm.”** Không. ACK trùng không tiến `SND.UNA`; chỉ ACK mới xác nhận thêm dữ liệu mới làm FlightSize giảm.
- **“`rwnd` và `cwnd` là cùng một cửa sổ.”** Không. `rwnd` phản ánh khả năng tiếp nhận của peer; `cwnd` phản ánh giới hạn congestion control ở sender.
- **“Cửa sổ lớn bảo đảm tốc độ cao.”** Không. RTT, congestion window, mất gói, ứng dụng, pacing và các giới hạn khác cũng ảnh hưởng thông lượng.
- **“Window field 16 bit luôn là số byte thực tế.”** Không nếu Window Scale đã được thương lượng; cần áp dụng scale factor cho các segment sau handshake.
- **“Zero window nghĩa là kết nối đã đóng.”** Không. Peer vẫn có thể duy trì kết nối và mở lại cửa sổ sau khi ứng dụng đọc buffer.
- **“Zero-window probe là retransmission dữ liệu bị mất.”** Không. Probe kiểm tra cửa sổ đã mở lại chưa; mục đích khác với truyền lại segment mất.
- **“Chỉ xem `netstat` là biết đầy đủ FlightSize và congestion window.”** Không. Công cụ này chủ yếu hiển thị endpoint/trạng thái; cần công cụ TCP diagnostics hoặc packet capture để phân tích sâu hơn.

## 13. Kiểm tra mức độ nắm vững

Trước khi chuyển sang chủ đề điều khiển luồng tiếp theo, hãy tự trả lời:

- [ ] `SND.UNA`, `SND.NXT` và `SND.WND` biểu thị điều gì?
- [ ] Làm thế nào tính FlightSize từ trạng thái gửi?
- [ ] Ranh giới phải của Send Window được tính ra sao?
- [ ] Vì sao ACK tiến lên làm cửa sổ trượt và giải phóng chỗ gửi?
- [ ] Vì sao duplicate ACK không làm giảm FlightSize?
- [ ] `rwnd` bảo vệ thành phần nào và `cwnd` bảo vệ thành phần nào?
- [ ] Làm thế nào tính lượng dữ liệu mới có thể gửi từ `rwnd`, `cwnd` và FlightSize?
- [ ] Window Scale thay đổi cách diễn giải trường Window 16 bit như thế nào?
- [ ] Zero window và window update có ý nghĩa gì?
- [ ] Persist timer giải quyết tình huống nào?
- [ ] Làm thế nào dùng Wireshark và `ss -tin` để xác định giới hạn gửi?

Bạn đã nắm vững chủ đề khi có thể tính chính xác vùng dữ liệu đang chờ ACK, xác định phần cửa sổ còn dùng được, giải thích cửa sổ trượt sau ACK và phân biệt giới hạn do receiver với giới hạn do congestion control.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Send Window | Vùng sequence number mà bên gửi được phép sử dụng theo cửa sổ nhận hiện tại |
| `SND.UNA` | Số thứ tự đầu tiên chưa được xác nhận |
| `SND.NXT` | Số thứ tự kế tiếp mà bên gửi dự định sử dụng |
| `SND.WND` | Kích thước cửa sổ gửi dựa trên quảng bá receive window của peer |
| FlightSize | Lượng dữ liệu đã gửi nhưng chưa được cumulative ACK xác nhận |
| `rwnd` | Receive window do bên nhận quảng bá để kiểm soát luồng |
| `cwnd` | Congestion window do bên gửi congestion control quản lý |
| Sliding window | Cơ chế dịch chuyển cửa sổ khi ACK tiến lên hoặc cửa sổ được cập nhật |
| Window Scale | TCP option mở rộng cách biểu diễn cửa sổ nhận vượt quá 65.535 byte |
| Zero window | Cửa sổ nhận được quảng bá bằng 0, tạm ngăn dữ liệu mới |
| Window update | Segment quảng bá thay đổi giá trị receive window |
| Persist timer | Bộ định thời giúp kiểm tra cửa sổ đã mở lại sau zero window |
