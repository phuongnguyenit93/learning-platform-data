# Keepalive TCP khác heartbeat của ứng dụng

Một kết nối TCP có thể ở trạng thái `ESTABLISHED` trong thời gian dài mà không trao đổi dữ liệu. Nếu peer bị tắt đột ngột, mất mạng hoặc biến mất sau NAT, endpoint còn lại có thể vẫn giữ socket ở trạng thái `ESTABLISHED` vì chưa có packet nào buộc TCP phát hiện sự cố. Hai cơ chế thường được dùng để kiểm tra kết nối là **TCP keepalive** và **application heartbeat**.

TCP keepalive hoạt động trong ngăn xếp TCP của hệ điều hành: sau một khoảng idle, kernel gửi probe và chờ TCP peer phản hồi. Application heartbeat là thông điệp do chính ứng dụng định nghĩa, chẳng hạn `PING`/`PONG`, để kiểm tra peer ở tầng ứng dụng. Cả hai đều giúp phát hiện một số dạng mất kết nối, nhưng kiểm tra những điều khác nhau.

## 1. Hai cơ chế hoạt động ở hai tầng khác nhau

| Tiêu chí | TCP keepalive | Application heartbeat |
| --- | --- | --- |
| Tầng hoạt động | TCP trong kernel/hệ điều hành | Giao thức và logic ứng dụng |
| Dữ liệu gửi | Probe TCP, không phải message nghiệp vụ | Thông điệp ứng dụng như `PING` và `PONG` |
| Ai phản hồi? | TCP stack của peer thường tự trả ACK | Tiến trình ứng dụng phía peer phải xử lý và trả lời |
| Phát hiện tốt | Peer/network path không còn phản hồi ở tầng TCP | Ứng dụng không phản hồi heartbeat theo giao thức |
| Không chứng minh được | Ứng dụng peer còn khỏe hoặc xử lý request được | Mọi thành phần phụ thuộc đều khỏe, trừ khi heartbeat chủ động kiểm tra chúng |
| Cấu hình | `SO_KEEPALIVE` và các timer của hệ điều hành | Chu kỳ gửi, timeout, nội dung và chính sách retry do ứng dụng thiết kế |

Điểm khác biệt quan trọng: TCP keepalive có thể nhận được ACK từ kernel của máy peer ngay cả khi tiến trình ứng dụng trên máy đó đang treo hoặc không đọc socket. Application heartbeat chỉ có ý nghĩa kiểm tra sức khỏe ứng dụng nếu thông điệp được xử lý trên đúng đường thực thi mà ta muốn kiểm tra.

## 2. TCP keepalive hoạt động như thế nào?

TCP keepalive là một cơ chế tùy chọn. Ứng dụng thường bật nó bằng `SO_KEEPALIVE`. Khi kết nối không có hoạt động trong khoảng thời gian idle được cấu hình, TCP stack gửi một probe để xác định peer còn phản hồi ở tầng TCP hay không.

Quy trình khái quát:

1. Socket TCP đã kết nối và không có dữ liệu được trao đổi trong thời gian cấu hình.
2. Khi idle timer hết hạn, kernel gửi keepalive probe.
3. Nếu peer TCP stack còn nhận được probe, nó thường trả ACK.
4. Nếu không có phản hồi, sender đợi khoảng `keepalive interval` rồi thử lại.
5. Sau số lần probe không được xác nhận đã cấu hình, kernel xem peer không còn phản hồi và thông báo lỗi cho socket/ứng dụng.

```mermaid
sequenceDiagram
    participant A as Ứng dụng A / TCP stack
    participant B as TCP stack B
    Note over A,B: Kết nối ESTABLISHED nhưng idle
    A->>B: TCP keepalive probe
    B-->>A: TCP ACK
    Note over A,B: Peer còn phản hồi ở tầng TCP
    Note over A,B: Nếu không có ACK, A chờ interval và probe lại
```

Keepalive probe không mang thông điệp ứng dụng như một HTTP request hoặc lệnh nghiệp vụ. Theo cách triển khai TCP phổ biến, probe có thể là segment rỗng với sequence number được chọn để peer phản hồi ACK; nó được TCP stack xử lý mà không cần ứng dụng đọc một message.

Nếu kết nối đang có dữ liệu trao đổi, timer idle thường được đặt lại theo hoạt động TCP. Vì vậy keepalive chủ yếu hữu ích cho kết nối nhàn rỗi. Nó không phải cơ chế kiểm tra từng request và không thay thế timeout cho dữ liệu đang chờ ACK.

## 3. Các timer của TCP keepalive

Ba tham số thường gặp là:

| Tham số | Ý nghĩa |
| --- | --- |
| Idle time (`TCP_KEEPIDLE`) | Thời gian kết nối phải không hoạt động trước khi gửi probe đầu tiên |
| Probe interval (`TCP_KEEPINTVL`) | Khoảng chờ giữa các probe khi chưa nhận phản hồi |
| Probe count (`TCP_KEEPCNT`) | Số probe không được xác nhận trước khi TCP kết luận peer không phản hồi |

Ví dụ minh họa: idle `60 giây`, interval `10 giây`, count `5`. Sau khi kết nối idle đủ 60 giây, kernel bắt đầu gửi probe; nếu không có phản hồi, nó tiếp tục thử theo interval và cuối cùng báo lỗi khi vượt số lần thử. Thời điểm báo lỗi thực tế còn phụ thuộc cách kernel lên lịch timer và định nghĩa đếm lần probe.

Giá trị mặc định khác nhau giữa hệ điều hành và phiên bản. Không nên giả định Linux, Windows, macOS và các thiết bị mạng dùng cùng idle time, interval hoặc count. Cần kiểm tra cấu hình thực tế của máy và socket.

### Bật keepalive trên socket

Trong Python, có thể bật TCP keepalive bằng `SO_KEEPALIVE`:

```python
import socket

sock = socket.create_connection(("service.example", 9000), timeout=5)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
```

Đoạn mã này bật keepalive cho socket. Nó không tự đặt chu kỳ probe giống nhau trên mọi nền tảng. Muốn cấu hình timer riêng, cần dùng các socket option mà hệ điều hành hỗ trợ.

Ví dụ trên Linux, có thể đặt các tham số cho từng socket:

```python
import socket

sock = socket.create_connection(("service.example", 9000), timeout=5)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 60)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 10)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 5)
```

Các hằng `TCP_KEEPIDLE`, `TCP_KEEPINTVL` và `TCP_KEEPCNT` trong ví dụ là các option phổ biến trên Linux; khả năng có mặt và tên option có thể khác trên nền tảng khác. Cần kiểm tra tài liệu hệ điều hành trước khi dùng trong ứng dụng đa nền tảng.

## 4. Application heartbeat hoạt động như thế nào?

Application heartbeat là thông điệp thuộc giao thức ứng dụng. Một bên định kỳ gửi `PING` hoặc thông điệp tương đương; peer phải xử lý thông điệp và trả `PONG` hoặc phản hồi có ý nghĩa tương ứng.

Một chu kỳ thường có các bước:

1. Ứng dụng gửi heartbeat kèm ID hoặc timestamp.
2. Peer nhận và xử lý heartbeat theo logic ứng dụng.
3. Peer gửi phản hồi chứa ID tương ứng.
4. Bên gửi đo thời gian phản hồi và đặt lại deadline.
5. Nếu quá timeout mà không có phản hồi hợp lệ, ứng dụng đánh dấu peer là nghi ngờ không khỏe và áp dụng chính sách retry, reconnect hoặc chuyển node.

```mermaid
sequenceDiagram
    participant A as Ứng dụng A
    participant B as Ứng dụng B
    A->>B: PING id=42
    Note over B: Ứng dụng nhận và xử lý PING
    B-->>A: PONG id=42
    Note over A: Xác nhận heartbeat và đặt deadline mới
    A->>B: PING id=43
    B--xA: Không có PONG trước deadline
    Note over A: Đánh dấu peer là nghi ngờ không phản hồi
```

Heartbeat có thể kiểm tra khả năng xử lý của một phần ứng dụng, nhưng điều đó phụ thuộc cách thiết kế handler. Nếu heartbeat được trả lời bởi một thread riêng trong khi worker xử lý request chính bị treo, heartbeat vẫn thành công dù dịch vụ nghiệp vụ không hoạt động. Muốn kiểm tra sâu hơn, heartbeat cần đi qua các thành phần cần giám sát, chẳng hạn event loop, hàng đợi công việc hoặc dependency quan trọng.

### Ví dụ thông điệp heartbeat

Một giao thức văn bản có thể định nghĩa:

```json
{"type":"ping","id":"42","sent_at":"2026-12-11T10:00:00Z"}
{"type":"pong","id":"42"}
```

Đây chỉ là ví dụ định dạng. Giao thức thực tế phải quy định framing trên TCP, encoding, ID duy nhất, timeout, cách xử lý heartbeat trùng và cách phản hồi khi peer đang bận.

## 5. Heartbeat khác TCP keepalive ở điều gì?

Hai cơ chế có thể cùng tồn tại trên một socket TCP:

| Tình huống | TCP keepalive | Application heartbeat |
| --- | --- | --- |
| Máy peer tắt hoặc đường truyền bị đứt | Có thể phát hiện sau các lần probe không được ACK | Có thể phát hiện khi PING không có PONG |
| Kernel peer còn chạy nhưng ứng dụng bị treo | Có thể vẫn nhận ACK thành công | Có thể timeout nếu handler heartbeat bị treo cùng ứng dụng |
| Ứng dụng không xử lý request nhưng heartbeat handler vẫn chạy | Vẫn thành công | Cũng có thể thành công; cần thiết kế health check sâu hơn |
| Kết nối idle qua NAT/firewall | Probe có thể giữ trạng thái mapping nếu thiết bị cho phép | Message định kỳ cũng tạo traffic và có thể giữ mapping |
| Cần đo thời gian xử lý nghiệp vụ | Không phù hợp | Có thể phù hợp nếu heartbeat đi qua đúng đường xử lý cần đo |
| Cần kiểm tra một kết nối TCP nhàn rỗi | Phù hợp | Có thể dùng, nhưng tạo thêm logic giao thức |

TCP keepalive trả lời câu hỏi gần với: “TCP peer còn phản hồi trên đường kết nối này không?” Application heartbeat trả lời câu hỏi do ứng dụng định nghĩa, ví dụ: “Dịch vụ còn nhận và xử lý được thông điệp ping của giao thức không?”

## 6. Keepalive không giống ICMP ping, persist probe hay TCP_USER_TIMEOUT

Các cơ chế dưới đây có tên hoặc mục tiêu gần nhau nhưng khác nhau:

| Cơ chế | Mục tiêu |
| --- | --- |
| ICMP Echo (`ping`) | Kiểm tra khả năng phản hồi ICMP của một địa chỉ IP; không kiểm tra trực tiếp socket TCP hoặc ứng dụng |
| TCP keepalive | Kiểm tra peer còn phản hồi ở tầng TCP trên một kết nối idle |
| Application heartbeat | Kiểm tra phản hồi theo giao thức và logic ứng dụng |
| Zero-window/persist probe | Kiểm tra khi receiver quảng bá cửa sổ TCP bằng 0 để sender biết khi nào có thể gửi tiếp |
| `TCP_USER_TIMEOUT` | Giới hạn thời gian dữ liệu đã gửi nhưng chưa được ACK hoặc dữ liệu bị chặn bởi zero window có thể tồn tại trước khi kết nối bị đóng; không phải probe idle peer |

Không dùng các cơ chế này thay thế lẫn nhau. Ví dụ, ICMP ping thành công không chứng minh cổng TCP đang lắng nghe; TCP keepalive ACK thành công không chứng minh tiến trình ứng dụng đang xử lý request; application heartbeat thành công không nhất thiết chứng minh mọi dependency phía sau đều khỏe.

## 7. Chọn chu kỳ và timeout heartbeat

Chu kỳ heartbeat là một đánh đổi giữa tốc độ phát hiện lỗi và chi phí traffic/tài nguyên. Gửi quá thường xuyên có thể tạo tải không cần thiết; gửi quá thưa khiến phát hiện lỗi chậm.

Khi thiết kế, cần xác định:

- **Interval:** khoảng thời gian giữa hai heartbeat khi kết nối hoạt động bình thường.
- **Response timeout:** thời gian tối đa chờ PONG cho một heartbeat cụ thể.
- **Miss threshold:** số lần liên tiếp không nhận phản hồi trước khi đánh dấu peer là không khỏe.
- **Jitter:** độ dao động có chủ đích giữa các lần gửi để nhiều client không đồng loạt tạo tải.
- **Reconnect/backoff:** cách thử kết nối lại sau khi phát hiện lỗi, tránh reconnect storm.
- **Clock/deadline:** dùng monotonic clock để đo thời gian chờ, tránh thay đổi đồng hồ hệ thống làm sai timeout.

Ví dụ minh họa: gửi heartbeat mỗi 20 giây, chờ PONG tối đa 5 giây và đánh dấu peer là nghi ngờ sau 3 lần liên tiếp không phản hồi. Đây không phải bộ giá trị mặc định cho mọi ứng dụng. Hãy điều chỉnh theo RTT, độ trễ xử lý, SLA và chi phí false positive.

Một timeout không chứng minh peer chắc chắn đã chết. Nó chỉ cho biết ứng dụng không nhận được phản hồi trong deadline đã đặt. Mạng có thể đang chậm, server quá tải hoặc response bị mất. Hệ thống phân tán thường dùng trạng thái “suspect” trước khi loại node khỏi cụm để tránh loại nhầm một peer chỉ bị chậm tạm thời.

## 8. NAT, firewall và kết nối idle

NAT và firewall stateful có thể xóa trạng thái của một kết nối nếu không thấy traffic trong khoảng idle timeout. Khi ứng dụng gửi dữ liệu trở lại sau thời gian dài, packet có thể bị drop vì mapping hoặc state đã hết hạn, dù hai endpoint vẫn hiển thị socket cục bộ là `ESTABLISHED`.

TCP keepalive hoặc application heartbeat có thể tạo traffic định kỳ để giữ state, nếu chu kỳ gửi ngắn hơn idle timeout của thiết bị trung gian và thiết bị cho phép loại traffic đó. Tuy nhiên:

- Idle timeout khác nhau giữa NAT, firewall, load balancer và nhà cung cấp mạng.
- Một số thiết bị không tính keepalive probe như traffic duy trì state hoặc có chính sách lọc riêng.
- Heartbeat quá dày làm tăng traffic và tiêu thụ pin trên thiết bị di động.
- Không nên dựa vào keepalive để thay thế reconnect/resilience; kết nối vẫn có thể bị reset khi route hoặc thiết bị thay đổi.

Khi thiết kế, cần đặt interval dựa trên timeout thực tế của đường đi và vẫn xử lý được lỗi socket, EOF, RST hoặc timeout ở tầng ứng dụng.

## 9. Phát hiện lỗi và xử lý sau timeout

Khi keepalive thất bại, kernel thường báo lỗi cho ứng dụng ở thao tác I/O tiếp theo hoặc qua cơ chế thông báo socket. Khi application heartbeat thất bại, chính logic ứng dụng quyết định hành động tiếp theo.

Một trình tự xử lý thận trọng:

1. Ghi nhận thời điểm heartbeat cuối cùng thành công và ID của heartbeat đang chờ.
2. Khi timeout, chuyển peer sang trạng thái `suspect` thay vì ngay lập tức kết luận peer đã chết.
3. Có thể gửi lại theo chính sách giới hạn và kiểm tra thêm trạng thái kết nối.
4. Nếu tiếp tục thất bại, ngừng gửi request mới qua kết nối đó và thử reconnect theo exponential backoff có jitter.
5. Nếu request nghiệp vụ đang thực hiện dở, xác định nó đã được peer xử lý hay chưa trước khi gửi lại; dùng request ID hoặc idempotency key nếu cần tránh thao tác trùng.
6. Ghi log nguyên nhân, timeout, RTT, socket error và endpoint để hỗ trợ chẩn đoán.

Không nên coi việc reconnect thành công là bằng chứng request trước đó chưa được xử lý. Kết nối có thể mất sau khi server đã thực hiện nghiệp vụ nhưng trước khi client nhận response.

## 10. Quan sát TCP keepalive và heartbeat khi chẩn đoán

Trên Linux, `ss` có thể hiển thị socket và một số timer TCP:

```bash
# Xem kết nối TCP và timer
ss -tino

# Xem các socket đang kết nối cùng tiến trình sở hữu
ss -tnp

# Bắt traffic của kết nối cần kiểm tra
sudo tcpdump -nn -i any 'tcp port 9000' -w keepalive-check.pcap
```

Trong Wireshark, lọc theo stream và xem các packet khi kết nối idle:

```text
# Chọn một TCP stream
tcp.stream eq 0

# Xem các packet ACK-only, thường cần kết hợp xem sequence number
tcp.len == 0 && tcp.flags.ack == 1
```

Không phải mọi ACK-only segment đều là keepalive probe. Hãy xem sequence number, khoảng idle trước packet, phản hồi từ peer và cấu hình socket. Một số Wireshark có thể gắn nhãn `TCP Keep-Alive` hoặc `TCP Keep-Alive ACK`; nhãn này là phân tích của công cụ dựa trên đặc điểm packet.

Đối với application heartbeat, packet capture có thể cho thấy payload `PING`/`PONG` nếu không mã hóa. Nếu dùng TLS, nội dung heartbeat có thể bị mã hóa; cần log hoặc telemetry ở ứng dụng để biết ID, thời gian gửi và thời gian phản hồi.

## 11. Các dấu hiệu thường gặp

| Dấu hiệu | Khả năng | Hướng kiểm tra |
| --- | --- | --- |
| TCP keepalive ACK thành công nhưng request không có response | Kernel peer còn hoạt động nhưng ứng dụng hoặc worker không xử lý request | Log ứng dụng, thread/event loop, queue và dependency |
| Keepalive probe không được ACK | Peer, route, NAT hoặc firewall không phản hồi | Capture hai đầu, socket error và trạng thái mạng |
| Heartbeat timeout nhưng socket vẫn `ESTABLISHED` | TCP chưa phát hiện lỗi; ứng dụng không nhận PONG đúng hạn | RTT, server load, event loop, heartbeat handler và timeout policy |
| Heartbeat thành công nhưng request nghiệp vụ treo | Handler heartbeat không đi qua cùng đường xử lý hoặc dependency | Thiết kế health check sâu hơn và theo dõi request thật |
| Kết nối idle mất sau một khoảng cố định | NAT/firewall/load balancer có idle timeout | Đối chiếu thời gian idle, chính sách thiết bị và interval keepalive |
| Nhiều client reconnect cùng lúc | Timeout đồng loạt hoặc reconnect storm | Thêm jitter, exponential backoff và giới hạn reconnect |

## 12. Những điểm cần nhớ

- TCP keepalive là probe ở tầng TCP do kernel quản lý; application heartbeat là message do ứng dụng định nghĩa.
- Keepalive thường chỉ bắt đầu sau một khoảng idle; probe được TCP stack peer ACK mà không cần ứng dụng xử lý message.
- Keepalive có thể phát hiện một số kết nối half-open, nhưng không chứng minh ứng dụng peer khỏe.
- Application heartbeat có thể kiểm tra khả năng xử lý ở tầng ứng dụng nếu handler đi qua đúng thành phần cần giám sát.
- `SO_KEEPALIVE` bật tính năng; idle time, interval và probe count phụ thuộc hệ điều hành và cấu hình.
- ICMP ping, TCP keepalive, zero-window probe và `TCP_USER_TIMEOUT` giải quyết các vấn đề khác nhau.
- Keepalive/heartbeat có thể giúp duy trì NAT/firewall mapping nhưng không thay thế reconnect và xử lý lỗi.
- Timeout chỉ cho biết không nhận được phản hồi trong deadline; cần cân nhắc độ trễ, tải và false positive trước khi loại peer.
- Khi chẩn đoán, kết hợp socket timer, packet capture, log heartbeat, RTT và trạng thái ứng dụng.
