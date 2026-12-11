# Persist Timer và tránh bế tắc khi mất cập nhật cửa sổ

TCP dùng **flow control (điều khiển luồng)** để bảo vệ bộ đệm nhận. Receiver quảng bá receive window (`rwnd`) trong TCP header để cho sender biết còn bao nhiêu dữ liệu có thể tiếp nhận. Khi bộ đệm nhận đầy, receiver có thể quảng bá cửa sổ bằng 0 (**zero window**). Sender tạm dừng gửi dữ liệu mới cho đến khi cửa sổ mở lại.

Một vấn đề có thể xảy ra khi receiver đã đọc dữ liệu và gửi thông báo mở cửa sổ, nhưng packet cập nhật đó bị mất. Receiver nghĩ rằng sender đã biết cửa sổ mở; sender vẫn nghĩ cửa sổ bằng 0 và không gửi dữ liệu mới. Nếu không có cơ chế kiểm tra, hai đầu có thể chờ nhau vô thời hạn. TCP dùng **Persist Timer** và **zero-window probe** để phá thế bế tắc này: sender định kỳ gửi một probe nhỏ để buộc receiver phản hồi với ACK và giá trị cửa sổ hiện tại.

## 1. Receive window và lý do receiver quảng bá zero window

TCP cung cấp luồng byte liên tục. Receiver cần có bộ đệm để giữ dữ liệu đã nhận trước khi ứng dụng đọc qua socket. Trường `Window` trong TCP header quảng bá lượng dữ liệu mà receiver sẵn sàng nhận thêm, tính từ byte tiếp theo đang chờ (`RCV.NXT`). Đây là **receive window (`rwnd`)**.

Khi ứng dụng đọc dữ liệu chậm, tạm ngừng đọc hoặc không tiêu thụ dữ liệu, bộ đệm nhận có thể đầy. Receiver lúc đó quảng bá cửa sổ bằng 0 để sender dừng đưa thêm dữ liệu mới vào. Điều này giúp tránh ghi đè dữ liệu hoặc làm tràn bộ đệm nhận.

Ví dụ một máy chủ nhận dữ liệu từ client:

1. Client gửi dữ liệu TCP.
2. Server nhận và ACK dữ liệu; dữ liệu nằm trong receive buffer chờ ứng dụng đọc.
3. Ứng dụng server xử lý chậm nên buffer dần đầy.
4. Server gửi ACK với receive window bằng 0.
5. Client nhận thông báo và ngừng gửi dữ liệu mới theo luồng đó.

```mermaid
sequenceDiagram
    participant C as Client / Sender
    participant S as Server / Receiver
    C->>S: Dữ liệu TCP
    S-->>C: ACK, Window = 4096
    Note over S: Ứng dụng đọc chậm, receive buffer đầy
    S-->>C: ACK, Window = 0
    Note over C: Dừng gửi dữ liệu mới; chờ cửa sổ mở
```

Zero window là tín hiệu flow control. Nó không tự nói rằng mạng đang tắc nghẽn. Receiver có thể đang bận, ứng dụng không đọc socket, buffer được cấu hình nhỏ hoặc máy thiếu tài nguyên. Sender vẫn phải tôn trọng thông báo này dù congestion window (`cwnd`) còn lớn.

## 2. Cửa sổ nhận khác cửa sổ tắc nghẽn

TCP điều tiết lượng dữ liệu đang bay trên mạng dựa trên hai giới hạn chính:

- **Receive window (`rwnd`)** do receiver quảng bá, bảo vệ bộ đệm của receiver.
- **Congestion window (`cwnd`)** do sender quản lý, giới hạn lượng dữ liệu đưa vào mạng để tránh gây tắc nghẽn.

Lượng dữ liệu chưa được ACK mà sender có thể duy trì thường bị giới hạn bởi giá trị nhỏ hơn giữa `rwnd` và `cwnd`, sau khi trừ lượng dữ liệu đang bay (bytes in flight). Có thể hình dung:

```text
sendable window = min(rwnd, cwnd) - bytes_in_flight
```

Nếu `rwnd = 0`, sender không được gửi dữ liệu ứng dụng mới chỉ vì `cwnd` còn chỗ. Ngược lại, nếu `cwnd` nhỏ do mạng tắc nghẽn nhưng `rwnd` lớn, giới hạn gửi đến từ congestion control.

Persist Timer xử lý tình huống cửa sổ nhận bằng 0 và cập nhật cửa sổ có thể bị mất. Nó không thay thế thuật toán congestion control và cũng không làm tăng `cwnd`.

## 3. Window update và nguy cơ bế tắc

Khi ứng dụng receiver đọc dữ liệu khỏi socket, không gian trong receive buffer được giải phóng. Receiver có thể quảng bá một cửa sổ mới lớn hơn 0 bằng một TCP segment có ACK. Thông báo này thường được gọi là **window update**.

Window update có thể là một ACK không mang payload. Nếu packet này bị mất, hai đầu có thể có nhận thức khác nhau:

- Receiver đã giải phóng buffer và tin rằng sender sẽ tiếp tục gửi.
- Sender chưa nhận được thông báo mới nên vẫn ghi nhớ cửa sổ bằng 0 và không gửi dữ liệu mới.

Khi sender không gửi dữ liệu, receiver có thể không có packet nào để ACK. Khi receiver không gửi thêm window update, sender không biết buffer đã trống. Đây là tình huống **zero-window deadlock**.

```mermaid
sequenceDiagram
    participant C as Sender
    participant R as Receiver
    C->>R: Dữ liệu
    R-->>C: ACK, Window = 0
    Note over R: Ứng dụng đọc dữ liệu; buffer có chỗ trống
    R-xC: Window update, Window = 8192 (bị mất)
    Note over C: Vẫn nghĩ Window = 0, không gửi dữ liệu mới
    Note over R: Đang chờ dữ liệu tiếp theo
    Note over C,R: Hai đầu có thể chờ nhau nếu không có persist probing
```

Đây không nhất thiết là lỗi ứng dụng hay lỗi định tuyến. Chỉ một ACK cập nhật cửa sổ bị mất cũng có thể khiến sender và receiver giữ trạng thái khác nhau. TCP cần một cơ chế độc lập để kiểm tra xem cửa sổ đã mở lại hay chưa.

## 4. Persist Timer và zero-window probe

Khi sender nhận quảng bá zero window trong khi vẫn còn dữ liệu cần gửi, TCP có thể khởi động **Persist Timer**. Nếu cửa sổ chưa được cập nhật trước khi timer hết hạn, sender gửi một **zero-window probe** để kích thích receiver trả lời.

Probe thường là một segment TCP rất nhỏ, thường mang một byte dữ liệu hoặc thăm dò tại ranh giới sequence number. Cách mã hóa và lựa chọn byte cụ thể có thể khác giữa các TCP stack. Đây là một cơ chế thăm dò đặc biệt để nhận phản hồi về ACK và receive window; nó không phải một burst dữ liệu ứng dụng thông thường.

Receiver phản hồi probe bằng ACK, trong đó quảng bá ACK number và cửa sổ hiện tại:

- Nếu buffer vẫn đầy, receiver tiếp tục quảng bá `Window = 0`. Sender duy trì trạng thái persist và sẽ thăm dò lại theo lịch của implementation.
- Nếu ứng dụng đã đọc dữ liệu và buffer có chỗ, receiver quảng bá cửa sổ lớn hơn 0. Sender cập nhật `rwnd` và tiếp tục truyền dữ liệu khi các giới hạn khác cho phép.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: ACK nhận Window = 0
    Note over S: Khởi động Persist Timer
    Note over R: Ứng dụng đọc dữ liệu, window mở nhưng update bị mất
    S->>R: Zero-window probe (segment nhỏ)
    R-->>S: ACK, Window = 8192
    Note over S: Cập nhật rwnd; tiếp tục gửi khi cwnd cho phép
    S->>R: Dữ liệu tiếp theo
```

Nếu window update ban đầu không bị mất, sender nhận được nó và có thể tiếp tục ngay; không cần chờ probe. Nếu probe hoặc ACK phản hồi probe cũng bị mất, sender có thể thăm dò lại. Persist Timer vì vậy là cơ chế khôi phục khả năng đồng bộ cửa sổ sau khi một cập nhật bị thất lạc.

## 5. Probe không phải dữ liệu mới thông thường

Khi receiver quảng bá zero window, sender không được tiếp tục gửi một lượng lớn dữ liệu mới vượt quá cửa sổ nhận. Zero-window probe là ngoại lệ nhỏ được dùng để xác nhận trạng thái cửa sổ. Nó giúp receiver có cơ hội gửi ACK mới ngay cả khi sender không thể tiếp tục luồng dữ liệu bình thường.

Probe có thể được xây dựng từ byte đã gửi hoặc dữ liệu tại ranh giới gửi tùy thuật toán và implementation. Do đó, khi đọc capture, không nên giả định mọi probe đều là một byte ứng dụng mới chưa từng gửi. Hãy kiểm tra sequence number, payload length, ACK response và trạng thái cửa sổ trước/sau probe.

Nếu receiver vẫn báo zero window, sender phải tiếp tục tôn trọng giới hạn đó. Probe không cho phép sender bỏ qua flow control. Khi receiver quảng bá cửa sổ dương, sender chỉ được tiếp tục trong phạm vi đồng thời cho phép bởi `rwnd`, `cwnd` và dữ liệu chưa được ACK.

## 6. Persist Timer khác RTO, keepalive và Tail Loss Probe

Các cơ chế này đều có thể gửi packet sau một khoảng chờ, nhưng giải quyết các vấn đề khác nhau:

| Cơ chế | Tình huống kích hoạt | Mục đích |
|---|---|---|
| Persist Timer / zero-window probe | Receiver quảng bá `rwnd = 0`, sender còn dữ liệu cần gửi | Kiểm tra cửa sổ có mở lại hay không và tránh deadlock do mất window update |
| Retransmission Timeout (RTO) | Có dữ liệu đã gửi nhưng chưa được ACK trong thời gian ước lượng | Truyền lại dữ liệu chưa được xác nhận |
| TCP keepalive | Kết nối nhàn rỗi đủ lâu theo cấu hình keepalive | Kiểm tra peer còn phản hồi và phát hiện kết nối chết |
| Tail Loss Probe (TLP) | Có dữ liệu chưa được ACK ở cuối burst, thiếu packet phía sau để tạo Dup ACK | Tạo phản hồi sớm để phát hiện tail loss |

RTO xử lý dữ liệu đã gửi nhưng chưa được xác nhận. Persist xử lý trạng thái không thể gửi thêm vì receiver đã quảng bá cửa sổ bằng 0, đặc biệt khi window update có thể bị mất. Tùy trạng thái kết nối, các bộ định thời có thể cùng tồn tại cho các mục đích khác nhau; không nên xem persist probe là một retransmission timeout thông thường.

Keepalive kiểm tra một kết nối rảnh, kể cả khi không có dữ liệu ứng dụng đang chờ gửi. Persist chỉ cần khi có dữ liệu đang chờ nhưng sender bị chặn bởi zero window. TLP xử lý tail loss trong một đợt truyền; nó không nhằm mở lại receive window.

## 7. Window Scale và cách đọc giá trị cửa sổ

TCP header có trường Window dài 16 bit. Trong handshake, hai đầu có thể thương lượng **Window Scale** để biểu diễn receive window lớn hơn 65.535 byte. Sau khi thương lượng, giá trị cửa sổ thực tế được tính từ trường Window và hệ số scale do chính bên gửi quảng bá.

Window Scale không làm thay đổi ý nghĩa zero window. Khi trường Window có giá trị 0, cửa sổ được quảng bá vẫn là 0 sau scaling. Khi cửa sổ mở lại, receiver quảng bá một giá trị dương; sender diễn giải giá trị đó theo hệ số đã thương lượng.

Ví dụ:

```text
Window Scale của receiver = 7
Trường Window trong ACK = 64
Receive window thực tế = 64 × 2^7 = 8192 byte
```

Nếu ACK mang trường Window bằng 0, sender không được hiểu là có thể gửi 0 × 128 hay một lượng dữ liệu nhỏ khác; receive window vẫn đóng. Khi kiểm tra packet capture, hãy phân biệt giá trị raw trong header với giá trị đã scale mà công cụ hiển thị.

## 8. Tránh Silly Window Syndrome và các cập nhật cửa sổ quá nhỏ

Nếu receiver liên tục quảng bá các khoảng trống rất nhỏ và sender gửi các segment nhỏ tương ứng, hiệu quả sử dụng mạng có thể giảm do tỷ lệ header/overhead cao. Hiện tượng này liên quan đến **Silly Window Syndrome (SWS)**.

TCP có các khuyến nghị và thuật toán để hạn chế việc gửi hoặc quảng bá những cửa sổ quá nhỏ. Sender có thể trì hoãn gửi một lượng dữ liệu rất nhỏ cho đến khi đủ kích thước phù hợp hoặc hết điều kiện trì hoãn. Receiver có thể trì hoãn window update cho đến khi có đủ không gian trống đáng kể. Các chi tiết phụ thuộc thuật toán và cấu hình.

Persist probing vẫn cần thiết khi cửa sổ bằng 0 và update có thể bị mất. Nó không có nghĩa receiver phải quảng bá mọi byte trống ngay lập tức. Một window update hợp lệ có thể mở một cửa sổ dương đủ lớn theo chính sách SWS avoidance.

## 9. Chẩn đoán zero-window deadlock

Khi kết nối TCP đứng lại dù không thấy mất gói rõ ràng, hãy kiểm tra xem receiver có quảng bá zero window hay không. Một quy trình thực tế:

1. **Xác định chiều truyền:** ghi địa chỉ IP, cổng nguồn/đích và xác định máy nào đang gửi dữ liệu, máy nào nhận.
2. **Kiểm tra ACK quảng bá Window = 0:** xem trường Window raw và giá trị đã scale. Xác định thời điểm receiver bắt đầu đóng cửa sổ.
3. **Tìm window update:** kiểm tra receiver có gửi ACK với Window lớn hơn 0 sau khi ứng dụng đọc dữ liệu hay không.
4. **Kiểm tra packet có bị mất:** nếu receiver thấy update đã gửi nhưng sender không thấy, so sánh capture ở hai đầu và xem firewall/NAT/đường truyền.
5. **Tìm zero-window probe:** kiểm tra sender có gửi segment thăm dò sau khoảng chờ không và receiver có trả ACK với window hiện tại không.
6. **Đối chiếu ứng dụng:** kiểm tra receiver có đọc socket, có bị nghẽn xử lý, deadlock ở thread hoặc bị giới hạn buffer hay không.
7. **Phân biệt với RTO:** xem sender đang chờ cửa sổ mở hay đang có dữ liệu đã gửi chưa được ACK. Hai tình huống có dấu hiệu và cơ chế timer khác nhau.

### Wireshark display filter

| Filter | Mục đích |
|---|---|
| `tcp.analysis.zero_window` | Tìm segment được Wireshark nhận diện là quảng bá zero window |
| `tcp.analysis.zero_window_probe` | Tìm probe được Wireshark nhận diện liên quan zero window |
| `tcp.analysis.window_update` | Tìm window update được Wireshark nhận diện |
| `tcp.window_size_value == 0` | Tìm segment có trường Window raw bằng 0 |
| `tcp.stream eq 0` | Giới hạn phân tích vào một TCP stream cụ thể |

Các nhãn `tcp.analysis.*` là kết quả phân tích của Wireshark, không phải cờ riêng trong TCP header. Tên trường có thể thay đổi theo phiên bản; có thể dùng bộ lọc gợi ý của Wireshark để xác nhận. Luôn đối chiếu ACK number, Window field, sequence number và thời gian giữa các packet.

### Bắt gói bằng tcpdump

Trên Linux, có thể bắt toàn bộ TCP stream để xem các window update và probe:

```bash
sudo tcpdump -nn -i any -s 0 -w zero-window.pcap 'host 198.51.100.20 and tcp port 443'
```

Thay địa chỉ và cổng ví dụ bằng endpoint thực tế. Cần bắt cả hai chiều và bắt đầu trước khi kết nối bị đứng. Một capture ở sender có thể cho thấy probe đã rời máy nhưng không chứng minh probe đã đến receiver; capture ở receiver giúp xác nhận packet có tới và ACK phản hồi có được gửi hay không.

### Kiểm tra socket và ứng dụng

Trên Linux, `ss -tin` hiển thị thông tin TCP nội bộ cho socket, có thể gồm RTT, retransmission, congestion window và thông tin bộ nhớ tùy kernel. Dùng `ss -tinp` với quyền phù hợp để liên hệ socket với tiến trình. Trên Windows, `Get-NetTCPConnection` giúp xem endpoint và trạng thái kết nối; packet capture thường cần Wireshark/Npcap hoặc công cụ chẩn đoán phù hợp để đọc advertised window.

Ở phía receiver, kiểm tra ứng dụng có đọc socket thường xuyên không, thread xử lý có bị block không, receive buffer có được cấu hình phù hợp không và máy có thiếu CPU/bộ nhớ không. Một zero window kéo dài có thể phản ánh ứng dụng tiêu thụ dữ liệu chậm hơn tốc độ mạng đưa dữ liệu đến.

## 10. Ví dụ phân tích một sự cố

Một client gửi dữ liệu lớn đến server. Sau một thời gian, server quảng bá `Window = 0`. Client ngừng gửi dữ liệu mới. Ứng dụng server xử lý xong một phần buffer và gửi window update `Window = 8192`, nhưng packet update bị mất trên đường về client.

| Thời điểm | Quan sát | Diễn giải |
|---|---|---|
| T0 | Server ACK với Window = 0 | Client dừng gửi dữ liệu mới |
| T1 | Server đọc buffer và gửi update Window = 8192 | Receiver đã có chỗ trống |
| T2 | Update không đến client | Client vẫn tin rằng window bằng 0 |
| T3 | Persist Timer hết hạn | Client gửi zero-window probe |
| T4 | Server nhận probe và trả ACK Window = 8192 | Client biết cửa sổ đã mở |
| T5 | Client tiếp tục gửi trong giới hạn `rwnd` và `cwnd` | Luồng dữ liệu hoạt động trở lại |

Nếu T4 vẫn quảng bá Window = 0, client tiếp tục persist probing theo lịch của TCP stack. Khi server thực sự giải phóng buffer, một probe sau đó sẽ nhận ACK mang cửa sổ dương. Nếu không có ACK phản hồi, hãy kiểm tra probe có đến server hay không, đường về có bị lọc không và kết nối có gặp lỗi khác hay không.

## 11. Những hiểu lầm cần tránh

**“Zero window nghĩa là mạng đang tắc nghẽn.”** Không đúng. Zero window do receiver quảng bá để bảo vệ receive buffer. Tắc nghẽn mạng được xử lý bởi congestion control và `cwnd`.

**“Sender cứ tiếp tục gửi dữ liệu mới khi window bằng 0.”** Không đúng. Sender phải tôn trọng flow control. Zero-window probe là ngoại lệ nhỏ để kiểm tra cửa sổ, không phải quyền gửi tiếp dữ liệu tùy ý.

**“Persist Timer và RTO là một.”** Không đúng. Persist kiểm tra cửa sổ nhận đã mở lại hay chưa; RTO xử lý dữ liệu đã gửi nhưng chưa được ACK.

**“Keepalive có thể thay thế persist probing.”** Không đúng. Keepalive kiểm tra peer trên kết nối nhàn rỗi; persist probing xử lý dữ liệu đang chờ bị chặn bởi zero window.

**“Window update bị mất sẽ tự được gửi lại ngay.”** Không nhất thiết. Một window update có thể là ACK thuần và không có dữ liệu cần retransmit theo cách thông thường. Persist probe tạo cơ hội để receiver gửi ACK mới với giá trị cửa sổ hiện tại.

**“Có probe nghĩa là receiver đã mở cửa sổ.”** Không đúng. Receiver có thể phản hồi Window = 0 nếu buffer vẫn đầy. Sender chỉ tiếp tục gửi dữ liệu mới khi nhận được cửa sổ dương và còn đủ giới hạn gửi khác.

## 12. Nguyên tắc xử lý và phòng tránh

Khi xây dựng ứng dụng TCP, receiver nên đọc dữ liệu kịp thời, tránh giữ socket trong khi thread xử lý bị block và chọn kích thước buffer phù hợp với tốc độ tiêu thụ. Sender cần tôn trọng receive window, xử lý trạng thái zero window và không tự tạo lưu lượng vượt giới hạn để cố “đánh thức” peer.

Khi vận hành, hãy ghi nhận window update, zero-window probe, ACK response và thời gian giữa các sự kiện. Nếu window update bị mất, Persist Timer giúp kết nối tự đồng bộ lại. Nếu receiver liên tục quảng bá zero window, cần xử lý nguyên nhân thực sự ở ứng dụng hoặc buffer nhận; persist probing chỉ tránh bế tắc do mất cập nhật, không thể tạo thêm dung lượng bộ đệm hay làm ứng dụng đọc nhanh hơn.

Persist Timer là cơ chế an toàn cho flow control TCP: khi sender bị chặn bởi zero window và thông báo mở cửa sổ có thể bị mất, probe nhỏ sẽ kích thích receiver quảng bá lại trạng thái hiện tại. Phân biệt cơ chế này với RTO, keepalive và TLP giúp xác định đúng nguyên nhân một kết nối TCP đang đứng và chọn hướng khắc phục phù hợp.
