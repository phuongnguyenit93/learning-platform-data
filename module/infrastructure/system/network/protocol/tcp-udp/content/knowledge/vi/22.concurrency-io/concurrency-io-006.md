# Hàng đợi ghi, backpressure và bên nhận chậm

Khi ứng dụng gửi dữ liệu qua TCP, lời gọi `send()` thành công không có nghĩa toàn bộ dữ liệu đã đến hoặc được ứng dụng peer xử lý. Byte có thể đang nằm trong hàng đợi của ứng dụng, send buffer của kernel hoặc receive buffer phía bên kia. Nếu bên nhận đọc chậm, các buffer dần đầy; sender cuối cùng phải chờ, ghi từng phần hoặc tạm dừng tạo thêm dữ liệu.

Đó là **backpressure**: tín hiệu hoặc giới hạn khiến thành phần tạo dữ liệu giảm tốc độ khi thành phần phía sau không theo kịp. Thiết kế đúng cần giới hạn hàng đợi, xử lý partial write và quyết định rõ khi quá tải nên chờ, từ chối, bỏ hay gộp dữ liệu. Nếu chỉ tiếp tục thêm byte vào queue, một peer chậm có thể khiến bộ nhớ tăng đến khi tiến trình hoặc máy chủ cạn tài nguyên.

## 1. Ba hàng đợi cần phân biệt

Một kết nối TCP thường có nhiều vùng đệm ở các lớp khác nhau:

| Vị trí | Nội dung | Ai quản lý? | Khi đầy sẽ có tác động gì? |
| --- | --- | --- | --- |
| Application output queue | Message đã tạo nhưng ứng dụng chưa ghi hết vào socket | Ứng dụng | Ứng dụng phải dừng tạo thêm, chờ, từ chối hoặc loại dữ liệu theo policy |
| TCP send buffer | Byte ứng dụng đã giao cho kernel nhưng chưa được xác nhận hoàn toàn/giải phóng theo TCP | Kernel | `send()` có thể block hoặc non-blocking `send()` trả `EAGAIN`; writable readiness giảm |
| TCP receive buffer ở peer | Byte đã đến TCP stack peer nhưng ứng dụng peer chưa đọc | Kernel phía nhận | Receive window có thể thu nhỏ hoặc về 0, khiến sender giảm/ngừng gửi dữ liệu mới |

Các hàng đợi này liên quan nhưng không phải một buffer duy nhất. Một ứng dụng có thể giữ hàng megabyte trong output queue dù kernel send buffer chưa đầy. Ngược lại, kernel có thể đã nhận nhiều byte từ ứng dụng nhưng peer chưa đọc chúng.

```mermaid
flowchart LR
    A[Producer / ứng dụng] --> B[Application output queue]
    B -->|send / partial write| C[TCP send buffer]
    C --> D[Mạng]
    D --> E[TCP receive buffer phía peer]
    E --> F[Ứng dụng peer đọc dữ liệu]
    F -. đọc chậm .-> E
    E -. receive window giảm .-> D
    D -. backpressure TCP .-> C
```

## 2. Vì sao bên nhận chậm làm bên gửi phải chờ?

TCP có flow control để receiver không bị tràn receive buffer. Receiver quảng bá **receive window (rwnd)** trong TCP header để cho sender biết còn có thể gửi bao nhiêu byte mà chưa vượt lượng dữ liệu receiver sẵn sàng nhận.

Nếu ứng dụng peer đọc chậm, receive buffer tích lũy dữ liệu. Kernel peer sẽ quảng bá cửa sổ nhỏ dần. Khi buffer đầy, peer có thể quảng bá zero window (`rwnd = 0`). Sender phải ngừng gửi dữ liệu mới cho đến khi nhận được window update báo rằng receiver đã có chỗ trở lại. TCP có persist mechanism để kiểm tra khi cửa sổ bằng 0 và tránh tình trạng hai đầu chờ nhau vô hạn nếu window update bị mất.

Điều này tạo backpressure ở tầng TCP, nhưng nó không nhất thiết dừng producer ngay lập tức. Dữ liệu vẫn có thể được thêm vào application output queue trước khi kernel send buffer đầy và receive window phản ánh tình trạng chậm ở peer.

## 3. Flow control khác congestion control

Hai cơ chế đều có thể giới hạn lượng dữ liệu sender được phép đưa lên mạng, nhưng bảo vệ những thứ khác nhau:

| Cơ chế | Bảo vệ | Tín hiệu/giới hạn chính |
| --- | --- | --- |
| Flow control | Receive buffer của peer | Receive window (`rwnd`) do receiver quảng bá |
| Congestion control | Mạng và các router trên đường đi | Congestion window (`cwnd`), loss/ECN và ước lượng đường truyền |

Trong TCP, lượng dữ liệu outstanding thường bị giới hạn bởi giá trị nhỏ hơn giữa `rwnd` và `cwnd` (cùng các giới hạn khác của sender). Receiver đọc chậm làm `rwnd` giảm; mạng tắc nghẽn làm `cwnd` giảm. Cả hai có thể xảy ra cùng lúc.

Tăng send buffer không làm receiver đọc nhanh hơn và cũng không làm tăng năng lực mạng. Nó chỉ cho phép kernel giữ thêm byte trước khi ứng dụng cảm nhận backpressure; nếu tăng không kiểm soát, bộ nhớ bị chiếm lâu hơn và thời gian chờ có thể dài hơn.

## 4. Partial write và writable readiness

Với TCP, `send()` có thể chỉ chấp nhận một phần buffer. Ví dụ ứng dụng yêu cầu gửi 8.000 byte nhưng lời gọi trả về `2.500`; 5.500 byte còn lại vẫn thuộc trách nhiệm của ứng dụng.

Trong blocking mode, `send()` có thể chờ khi send buffer không còn chỗ. Trong non-blocking mode, nó có thể trả số byte đã ghi một phần; nếu hiện tại không ghi được byte nào, API thường báo `EAGAIN`/`EWOULDBLOCK`.

Event loop cần giữ phần chưa gửi trong output queue và đăng ký writable interest khi còn dữ liệu. Khi socket báo writable, ứng dụng gọi `send()` tiếp và chỉ xóa đúng số byte mà API đã chấp nhận.

```text
output = [A B C D E F G H]

send(output) -> 3 bytes accepted
queue after write: [D E F G H]

send(remaining) -> EAGAIN
keep [D E F G H] in queue and wait for writable event

next writable event:
send(remaining) -> 5 bytes accepted
queue becomes empty
```

Writable readiness không đảm bảo toàn bộ queue có thể ghi hết. Nó chỉ cho biết socket có khả năng chấp nhận một lượng dữ liệu tại thời điểm kiểm tra. Event loop phải tiếp tục xử lý partial write và có thể gặp `EAGAIN` trở lại.

## 5. Không đăng ký writable khi không có gì để gửi

Nhiều socket TCP gần như luôn writable khi send buffer còn chỗ. Nếu event loop luôn đăng ký `EVENT_WRITE`, selector có thể liên tục đánh thức ứng dụng dù output queue rỗng, gây busy loop và tiêu tốn CPU.

Quy tắc thường dùng:

- Output queue rỗng: chỉ theo dõi `EVENT_READ` (và các sự kiện cần thiết khác).
- Output queue có dữ liệu: theo dõi `EVENT_WRITE` để gửi phần còn lại.
- Gửi hết queue: bỏ `EVENT_WRITE` cho đến khi có dữ liệu mới.
- Gặp `EAGAIN`: giữ queue và đợi writable event tiếp theo.

Nếu một connection vừa đọc vừa ghi, event mask phải giữ cả hai quyền quan tâm khi cần. Việc tạm dừng đọc do queue đầu ra quá lớn cũng phải được phối hợp với trạng thái đăng ký selector.

## 6. Giới hạn application queue bằng high/low watermarks

Một output queue không nên tăng vô hạn. Ứng dụng thường đặt hai ngưỡng:

- **High watermark:** khi queue đạt ngưỡng này, tạm dừng producer hoặc tạm ngừng đọc request mới từ peer.
- **Low watermark:** khi queue giảm xuống dưới ngưỡng này, cho phép producer tiếp tục hoặc bật đọc trở lại.

Ví dụ, high watermark là 1 MiB và low watermark là 512 KiB. Khi queue vượt 1 MiB, server ngừng nhận thêm công việc cho connection đó. Sau khi gửi bớt và queue xuống dưới 512 KiB, server tiếp tục đọc/nhận công việc.

Khoảng cách giữa hai ngưỡng tạo hysteresis, tránh bật/tắt liên tục khi queue dao động quanh một giá trị duy nhất.

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Paused: queue >= high watermark
    Paused --> Normal: queue <= low watermark
    Normal: Producer / read interest enabled
    Paused: Pause producer or socket reads
```

Watermark là chính sách của ứng dụng, không phải TCP option. Nó kiểm soát tốc độ tạo thêm công việc trước khi bộ nhớ tăng quá mức.

## 7. Bounded queue và chính sách khi quá tải

High/low watermark giúp điều tiết, nhưng ứng dụng vẫn cần một giới hạn cứng. Nếu producer không thể dừng hoặc queue tiếp tục tăng vì nhiều request đồng thời, cần quy định điều gì xảy ra khi chạm giới hạn.

| Chính sách | Hành vi | Phù hợp với |
| --- | --- | --- |
| Block producer | Producer chờ queue có chỗ | Pipeline nội bộ có thể truyền backpressure ngược |
| Reject | Trả lỗi hoặc từ chối công việc mới | API có thể báo quá tải để client retry sau |
| Drop newest | Bỏ message mới khi queue đầy | Dữ liệu phụ, không thể giữ thêm |
| Drop oldest | Bỏ dữ liệu cũ để giữ dữ liệu mới | Telemetry/state update kiểu latest-wins |
| Coalesce | Gộp nhiều update thành trạng thái mới nhất | Cập nhật trạng thái thường xuyên, ví dụ vị trí hoặc progress |
| Disconnect slow peer | Đóng connection vượt giới hạn hoặc quá deadline | Peer chiếm tài nguyên quá lâu hoặc không còn đáp ứng SLA |

Không có policy đúng cho mọi loại dữ liệu. Không nên drop tùy tiện các byte đã thuộc một TCP stream đang gửi dở, vì làm vậy sẽ phá hỏng message framing và nội dung giao thức. Nếu cần bỏ dữ liệu, hãy loại bỏ message hoàn chỉnh trong application queue trước khi serialize/gửi, hoặc đóng connection theo một quy tắc rõ ràng.

## 8. Tính giới hạn bộ nhớ theo số kết nối

Một giới hạn queue cho mỗi connection có thể vẫn tạo tổng bộ nhớ lớn nếu server có hàng nghìn connection. Cần tính cả giới hạn từng connection và ngân sách toàn tiến trình.

Ví dụ:

- 2.000 connection đang hoạt động.
- Mỗi connection được phép giữ tối đa 256 KiB output queue.
- Tổng dung lượng lý thuyết nếu tất cả cùng đầy: `2.000 × 256 KiB = 500 MiB`.

Đây mới chỉ là application output queue; chưa tính kernel socket buffers, object overhead, input buffers, TLS buffers và dữ liệu nghiệp vụ. Vì vậy, giới hạn thực tế phải thấp hơn ngân sách bộ nhớ dành cho service và cần có global cap.

Một thiết kế thường có:

1. Per-connection high/low watermark.
2. Per-connection hard queue limit.
3. Global queued-bytes limit.
4. Giới hạn số message đang chờ và kích thước message tối đa.
5. Timeout cho thời gian queue tồn tại hoặc thời gian peer không tiến triển.

## 9. Ví dụ event loop quản lý output queue

Ví dụ Python dưới đây minh họa các nguyên tắc cốt lõi cho một connection đã được đăng ký với `selectors`: lưu output queue, gửi một phần, chờ writable và chỉ bật `EVENT_WRITE` khi còn byte cần gửi. Phần quản lý listener, framing và cleanup được rút gọn để tập trung vào backpressure.

```python
import selectors
import socket

selector = selectors.DefaultSelector()
HIGH_WATER = 1 * 1024 * 1024
LOW_WATER = 512 * 1024
MAX_QUEUE = 2 * 1024 * 1024

class Client:
    def __init__(self, sock):
        self.sock = sock
        self.outgoing = bytearray()
        self.read_paused = False
        self.registered = False

def update_interest(client):
    events = 0
    if not client.read_paused:
        events |= selectors.EVENT_READ
    if client.outgoing:
        events |= selectors.EVENT_WRITE

    if events and client.registered:
        selector.modify(client.sock, events, data=client)
    elif events:
        selector.register(client.sock, events, data=client)
        client.registered = True
    elif client.registered:
        selector.unregister(client.sock)
        client.registered = False

def register_client(sock):
    client = Client(sock)
    selector.register(sock, selectors.EVENT_READ, data=client)
    client.registered = True
    return client

def queue_bytes(client, payload):
    if len(client.outgoing) + len(payload) > MAX_QUEUE:
        raise BufferError("connection output queue is full")

    client.outgoing.extend(payload)
    if len(client.outgoing) >= HIGH_WATER:
        client.read_paused = True
    update_interest(client)

def on_writable(client):
    if not client.outgoing:
        update_interest(client)
        return

    try:
        sent = client.sock.send(client.outgoing)
    except BlockingIOError:
        return  # Giữ queue, chờ writable event tiếp theo.

    if sent <= 0:
        raise ConnectionError("socket closed while sending")

    del client.outgoing[:sent]

    if client.read_paused and len(client.outgoing) <= LOW_WATER:
        client.read_paused = False

    update_interest(client)
```

Đoạn mã minh họa cần được tích hợp với event loop đầy đủ: socket phải ở non-blocking mode, `register_client()` đăng ký socket lần đầu, và lỗi `OSError` cần được xử lý để unregister/close connection. `update_interest()` theo dõi trạng thái registration để có thể tạm unregister khi cả đọc lẫn ghi đều bị pause, rồi register lại khi queue có dữ liệu hoặc đọc được bật lại. Hàm `queue_bytes()` minh họa hard limit bằng cách từ chối thêm dữ liệu; caller cần bắt `BufferError` và áp dụng overload policy.

Một event handler thường gọi `on_writable()` khi có `EVENT_WRITE`, và gọi `queue_bytes()` khi xử lý xong request cần phản hồi. Nếu output queue xuống dưới low watermark, server có thể bật đọc lại và tiếp tục xử lý request mới.

## 10. Bên nhận chậm và zero window

Khi ứng dụng peer không đọc socket, receive buffer dần đầy. Receiver quảng bá receive window nhỏ hơn; cuối cùng có thể quảng bá zero window. Sender không thể tiếp tục gửi byte mới vượt giới hạn flow control.

Trong Wireshark, một số dấu hiệu có thể gặp:

- TCP Window Size Value giảm dần.
- Window Size bằng 0 hoặc Wireshark gắn nhãn `TCP ZeroWindow`.
- Sau đó xuất hiện `TCP ZeroWindowProbe` hoặc `TCP ZeroWindowProbeAck` khi sender kiểm tra cửa sổ.
- Khi ứng dụng peer đọc dữ liệu, receiver gửi window update với giá trị lớn hơn 0.

Zero window cho biết receiver không có chỗ nhận thêm byte vào thời điểm đó; nó không tự chứng minh mạng bị nghẽn. Cần kiểm tra ứng dụng peer có bị treo, xử lý chậm, bị block bởi công việc khác hoặc không đọc socket hay không.

## 11. Vì sao tăng socket buffer không phải giải pháp hoàn chỉnh?

Tăng `SO_SNDBUF` hoặc `SO_RCVBUF` có thể hấp thụ burst dữ liệu lớn hơn, nhưng không làm tăng tốc độ xử lý lâu dài của receiver. Nếu tốc độ tạo dữ liệu lớn hơn tốc độ tiêu thụ trong thời gian dài, mọi buffer hữu hạn cuối cùng cũng đầy.

Ví dụ, producer tạo 10 MiB/s trong khi peer chỉ đọc 4 MiB/s. Chênh lệch 6 MiB/s tiếp tục tích lũy. Tăng buffer thêm 60 MiB chỉ trì hoãn thời điểm chạm giới hạn khoảng 10 giây; sau đó backpressure vẫn xảy ra.

Giải pháp bền vững thường là:

- Giảm tốc độ producer hoặc điều tiết tốc độ đọc request.
- Tăng năng lực xử lý phía receiver nếu bottleneck nằm ở ứng dụng.
- Dùng bounded queue và overload policy.
- Coalesce/drop message có thể thay thế nếu semantics cho phép.
- Giới hạn thời gian giữ dữ liệu và ngắt slow peer khi cần.

## 12. Backpressure trong UDP khác TCP

UDP không có receive window, ACK vận chuyển hoặc flow control đầu-cuối tương đương TCP. Nếu receiver đọc UDP socket chậm, kernel receive queue có thể đầy và datagram mới bị drop. Sender không tự biết receiver đang quá tải trừ khi giao thức ứng dụng có phản hồi hoặc telemetry riêng.

Ứng dụng UDP cần tự quản lý:

- Giới hạn tốc độ gửi (pacing/rate limit).
- Kích thước queue và chính sách drop/coalesce.
- Feedback từ receiver nếu cần điều chỉnh tốc độ.
- Congestion control phù hợp khi gửi qua mạng dùng chung.
- Thống kê datagram drop, queue overflow và deadline miss.

Với UDP state update, drop dữ liệu cũ và giữ bản mới nhất có thể hợp lý. Với telemetry cần đầy đủ, ứng dụng có thể batch và xác nhận theo lô. Với dữ liệu quan trọng, cần giao thức ACK/retry có giới hạn và congestion response.

## 13. Quan sát queue và backpressure

Để xác định bottleneck nằm ở producer, socket hay receiver, hãy kết hợp số liệu ứng dụng với công cụ hệ điều hành và packet capture.

**Số liệu ứng dụng nên ghi:**

- Số byte và số message trong output queue theo connection.
- Thời gian queue tồn tại lâu nhất và tuổi message cũ nhất.
- Số lần chạm high watermark, hard limit và số request bị reject/drop/coalesce.
- Số lần `send()` partial hoặc trả `EAGAIN`.
- Thời gian từ lúc queue message đến lúc gửi hết.
- Số connection có peer không đọc hoặc không tiến triển.

Trên Linux:

```bash
# Xem TCP socket và tiến trình sở hữu
ss -tnp

# Xem thông tin TCP timer và socket
ss -tino

# Bắt lưu lượng của một connection theo cổng
sudo tcpdump -nn -i any 'tcp port 9000' -w slow-receiver.pcap
```

Wireshark filter hữu ích:

```text
# Zero window từ receiver
tcp.analysis.zero_window

# Window update
tcp.analysis.window_update

# TCP retransmission
tcp.analysis.retransmission

# Một TCP stream cụ thể
tcp.stream eq 0
```

Tên filter phụ thuộc phiên bản Wireshark. Có thể chọn packet rồi xem TCP Window Size Value trong TCP header. Nếu cần biết ứng dụng có thật sự đọc socket không, packet capture chưa đủ; hãy xem log, thread/event loop, CPU profile và tracing syscall phía peer.

## 14. Các dấu hiệu và hướng xử lý

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Application output queue tăng liên tục | Producer nhanh hơn sender/peer; queue không có giới hạn | Đặt hard cap, high/low watermark và overload policy |
| `send()` thường partial hoặc `EAGAIN` | Kernel send buffer không còn chỗ hoặc peer/network đang chậm | Chờ writable, giữ phần còn lại và kiểm tra rwnd/cwnd |
| Receiver quảng bá zero window | Ứng dụng peer không đọc hoặc receive buffer đầy | Kiểm tra read loop, worker pool và xử lý request phía peer |
| TCP retransmission tăng nhưng receive window còn lớn | Có thể là congestion hoặc packet loss trên đường truyền | Kiểm tra RTT, loss, ECN, route và congestion control |
| CPU cao dù không có dữ liệu để gửi | Event loop luôn đăng ký writable | Chỉ bật writable interest khi output queue không rỗng |
| Bộ nhớ tăng theo số slow connection | Queue không giới hạn hoặc thiếu global cap | Giới hạn từng connection và tổng queued bytes |
| Client bị timeout dù server đã gửi | Dữ liệu có thể đang trong buffer hoặc ACK/response bị trễ | Phân biệt TCP ACK với application response; đo thời gian queue và xử lý |
| UDP receiver bỏ datagram | Receive queue đầy hoặc ứng dụng không đọc kịp | Theo dõi drop counters, giảm rate, pacing và coalesce |

## 15. Những điểm cần nhớ

- Tách application output queue, TCP send buffer và TCP receive buffer; chúng nằm ở các lớp khác nhau.
- Receiver đọc chậm làm receive window giảm; zero window khiến sender dừng gửi byte mới cho đến khi có window update.
- Flow control bảo vệ receiver; congestion control bảo vệ mạng.
- TCP `send()` có thể ghi một phần; giữ byte còn lại và chỉ xóa đúng số byte đã được chấp nhận.
- Non-blocking `EAGAIN` là tín hiệu chờ writable, không phải lý do busy-loop.
- Chỉ đăng ký writable interest khi còn dữ liệu trong output queue.
- Dùng high/low watermarks, per-connection hard limit và global memory cap.
- Chọn block, reject, drop, coalesce hoặc disconnect theo semantics của message; không bỏ tùy tiện byte giữa một TCP stream.
- Tăng socket buffer chỉ hấp thụ burst; nó không sửa được tình trạng producer lâu dài nhanh hơn consumer.
- UDP không có flow control đầu-cuối; ứng dụng phải tự điều tiết, phản hồi quá tải và theo dõi datagram drop.
- Kết hợp queue metrics, `ss`, Wireshark và log phía peer để xác định nơi backpressure bắt đầu.
