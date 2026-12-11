# Gói nhỏ, batching và đánh đổi độ trễ–thông lượng

Gửi nhiều mẩu dữ liệu rất nhỏ có thể làm tăng chi phí xử lý ở cả ứng dụng, kernel và thiết bị mạng. Mỗi lần gọi socket có overhead chuyển user/kernel mode; mỗi packet có header và cần được phân loại, lập lịch, kiểm tra và xử lý. Vì vậy, gom dữ liệu thành batch thường cải thiện throughput và giảm CPU trên mỗi byte. Đổi lại, ứng dụng có thể phải chờ thêm dữ liệu trước khi gửi, làm tăng latency.

Không có một kích thước batch tối ưu cho mọi workload. Ứng dụng tương tác cần phản hồi nhanh có thể ưu tiên gửi ngay từng thông điệp nhỏ; truyền telemetry hoặc log có thể gom nhiều record; hệ thống tải cao cần cân bằng packet rate, syscall rate, CPU, queueing delay và giới hạn MTU. TCP và UDP cũng có semantics khác nhau: TCP là byte stream nên có thể gom byte mà không giữ ranh giới lần ghi; UDP giữ ranh giới datagram nên việc gộp nhiều message vào một datagram phải có framing ở tầng ứng dụng.

Sau bài học, bạn có thể:

- Giải thích chi phí của packet nhỏ và nhiều lần gọi socket.
- Phân biệt batching ở tầng ứng dụng, gom syscall và packet coalescing trong kernel/NIC.
- Phân tích Nagle, Delayed ACK và `TCP_NODELAY` trong workload tương tác.
- Chọn batch size và flush policy theo cả latency lẫn throughput.
- Thiết kế batching cho TCP byte stream và UDP datagram mà không phá semantics.
- Hiểu vai trò của MTU, MSS, GSO/GRO và giới hạn fragmentation.
- Đặt queue có giới hạn và backpressure khi batch chờ gửi.
- Đo goodput, packet rate, syscall rate, CPU và latency percentiles để đánh giá thay đổi.

## 1. Vì sao nhiều packet nhỏ tốn kém?

Mỗi packet phải đi qua nhiều bước: ứng dụng tạo dữ liệu, gọi socket API, kernel xử lý protocol, lập lịch gửi, driver đưa packet đến NIC và thiết bị phát lên đường truyền. Ở phía nhận, NIC/driver và kernel xử lý packet trước khi dữ liệu đến socket và ứng dụng.

Với cùng một lượng payload, nhiều packet nhỏ thường cần:

- Nhiều lần gọi `send()`, `sendto()` hoặc hàm tương đương.
- Nhiều lần đi qua ranh giới user/kernel nếu ứng dụng không dùng API batching.
- Nhiều header IP/transport và metadata packet hơn.
- Nhiều lần xử lý routing, firewall, queueing và packet bookkeeping.
- Nhiều ACK hoặc công việc quản lý trạng thái hơn tùy transport.
- Nhiều lần đánh thức thread hoặc event loop nếu ứng dụng xử lý từng packet riêng.

Ví dụ, gửi 100 record 20 byte thành 100 lần gọi socket có thể tạo ra nhiều packet nhỏ. Nếu ứng dụng gom 100 record thành một frame 2.000 byte rồi gửi qua TCP, số lần gọi giảm và TCP có cơ hội phân đoạn dữ liệu hiệu quả hơn theo MSS và trạng thái đường truyền.

Tuy nhiên, overhead không chỉ nằm ở header. Một packet nhỏ có thể chiếm gần như cùng một đơn vị công việc trong kernel/NIC như packet lớn hơn. Vì thế packet rate (packet/second) đôi khi là giới hạn trước khi băng thông byte/second đạt tối đa.

## 2. Phân biệt các loại batching và coalescing

Từ “batching” thường được dùng cho nhiều cơ chế khác nhau. Cần xác định chính xác tầng đang gom dữ liệu:

| Cơ chế | Gom thứ gì? | Ví dụ | Tác động chính |
|---|---|---|---|
| Application batching | Nhiều record/message thành một frame hoặc datagram lớn hơn | Gom 50 telemetry sample trước khi gửi | Giảm số lần gửi ở tầng ứng dụng; có thể tăng thời gian chờ và thay đổi framing |
| Gather I/O | Nhiều vùng nhớ thành một lần gọi ghi | `writev()` hoặc Java gathering write | Giảm syscall/copy; không tự tạo ranh giới message mới |
| Multi-message syscall | Nhiều datagram trong một lần gọi hệ thống | Linux `sendmmsg()` / `recvmmsg()` | Giảm số syscall trên mỗi datagram; số datagram không đổi |
| TCP coalescing | Kernel gom byte trước khi tạo segment | Nagle, TCP_CORK hoặc buffering | Giảm segment nhỏ; có thể trì hoãn dữ liệu |
| NIC/kernel offload | Gom hoặc phân đoạn ở tầng thấp | GSO, TSO, GRO, LRO | Giảm chi phí CPU; hình dạng packet trong capture có thể khác trên dây |

Các cơ chế này không thay thế lẫn nhau. Ví dụ, `writev()` gửi nhiều buffer trong một syscall nhưng TCP vẫn truyền byte stream; nó không đảm bảo receiver nhận được một lần đọc tương ứng. `sendmmsg()` gửi nhiều UDP datagram trong một syscall nhưng mỗi datagram vẫn có ranh giới riêng.

## 3. Throughput, goodput và latency

Khi tối ưu hiệu năng, cần phân biệt các đại lượng:

- **Throughput:** lượng dữ liệu được truyền hoặc xử lý trong một đơn vị thời gian, thường tính bằng bit/s hoặc byte/s.
- **Goodput:** lượng payload hữu ích của ứng dụng đến đích trong một đơn vị thời gian, loại trừ header, retransmission và dữ liệu không dùng được.
- **Latency:** thời gian từ sự kiện gửi đến khi nhận được phản hồi hoặc dữ liệu đến điểm đích được đo.
- **Packet rate:** số packet mỗi giây.
- **Syscall rate:** số lần gọi socket/system call mỗi giây.
- **Queueing delay:** thời gian dữ liệu nằm chờ trong buffer ứng dụng, kernel hoặc thiết bị.

Batching có thể tăng throughput và goodput nhờ giảm overhead, nhưng cũng có thể tăng latency do dữ liệu đầu tiên phải chờ batch đầy hoặc timer flush. Một hệ thống đạt throughput cao hơn nhưng p99 latency tăng mạnh có thể không phù hợp với ứng dụng tương tác.

Đừng chỉ nhìn trung bình. Hãy đo p50, p95, p99 và nếu cần p99.9, vì các batch lớn, queue burst hoặc pause của worker có thể chỉ ảnh hưởng một phần nhỏ request nhưng làm tail latency tăng đáng kể.

## 4. Kích thước packet, MTU và MSS

MTU là kích thước tối đa của packet lớp mạng có thể mang trên một liên kết. MSS là lượng payload TCP tối đa trong một segment, không tính IP/TCP header cơ bản. Kích thước payload ứng dụng cần trừ các header và overhead của giao thức.

Với Ethernet MTU IP thường là 1500 byte, TCP/IPv4 không có IP/TCP options có MSS phổ biến 1460 byte (1500 - 20 byte IPv4 - 20 byte TCP). Với TCP/IPv6 base header và TCP header cơ bản, MSS thường là 1440 byte (1500 - 40 - 20). TCP options, tunnel, VPN và Path MTU nhỏ hơn có thể làm lượng dữ liệu thực tế mỗi segment giảm.

UDP không có MSS. Một UDP datagram được mang trong IP packet; nếu datagram vượt Path MTU, IP có thể phân mảnh hoặc packet có thể bị drop theo chính sách mạng. Với IPv6, router không phân mảnh packet thay cho sender. Vì vậy, không nên gom UDP message thành datagram rất lớn chỉ để giảm packet rate.

Nguyên tắc:

- Với TCP, để TCP stack phân đoạn byte stream theo MSS/Path MTU; application batching có thể gom record nhưng không cần tự tạo TCP segment.
- Với UDP, giữ datagram trong kích thước phù hợp Path MTU và tránh IP fragmentation.
- Nếu cần gửi nhiều UDP message, có thể batch syscall mà vẫn giữ từng datagram riêng.
- Khi dùng tunnel hoặc overlay, đo/ước lượng MTU thực tế vì encapsulation làm giảm payload khả dụng.

## 5. Batching ở tầng ứng dụng

Application batching gom nhiều đơn vị công việc thành một lần gửi. Ví dụ, một cảm biến tạo sample mỗi 10 ms. Thay vì gửi từng sample, ứng dụng có thể gom 5 sample và gửi mỗi 50 ms.

Ưu điểm:

- Giảm số lần gọi socket và số message.
- Giảm header overhead trên mỗi record hữu ích.
- Có thể tăng throughput và giảm CPU khi packet rate là nút thắt.
- Cho phép nén hoặc mã hóa một nhóm record hiệu quả hơn nếu giao thức hỗ trợ.

Đánh đổi:

- Record đầu tiên trong batch phải chờ record tiếp theo.
- Batch lớn làm tăng thời gian xử lý và bộ nhớ đang chờ gửi.
- Nếu một batch bị mất hoặc lỗi, có thể ảnh hưởng nhiều record cùng lúc.
- Một batch lớn có thể vượt MTU nếu gửi bằng UDP.
- Việc gom nhiều request vào một frame TCP đòi hỏi framing và cách ghép response rõ ràng.

### 5.1. Chọn batch theo ba điều kiện flush

Một policy thực tế thường flush khi điều kiện đầu tiên xảy ra:

1. Đạt số record tối đa.
2. Đạt giới hạn byte tối đa.
3. Hết thời gian chờ tối đa kể từ record đầu tiên trong batch.

Ví dụ, flush khi có 32 record, hoặc 16 KiB, hoặc đã chờ 5 ms. Các con số này chỉ minh họa. Batch policy cần dựa trên latency budget, kích thước record, tốc độ đến và năng lực xử lý.

```text
Record đến
    |
    v
Thêm vào batch
    |
    +--> đủ số record? ---------+
    |                           |
    +--> đủ byte? --------------+--> Flush batch
    |                           |
    +--> hết max-wait? ---------+
    |
    +--> chưa đủ: tiếp tục chờ
```

Không đặt timer mới sau mỗi record nếu mục tiêu là giới hạn thời gian chờ của record đầu tiên. Nếu timer được reset liên tục khi có traffic, batch có thể bị trì hoãn vô hạn trong một luồng dữ liệu nhỏ giọt.

## 6. TCP: gom byte nhưng giữ framing ứng dụng

TCP truyền byte stream. Nếu ứng dụng tạo nhiều record, nó có thể encode các record vào một buffer chung rồi gọi `sendall()` một lần. Receiver vẫn cần biết ranh giới từng record thông qua length prefix, delimiter hoặc framing khác.

Ví dụ Python gom các record thành frame length-prefixed:

```python
import struct

MAX_RECORD = 64 * 1024


def encode_record(payload: bytes) -> bytes:
    if not 1 <= len(payload) <= MAX_RECORD:
        raise ValueError("record size outside protocol limits")
    return struct.pack("!I", len(payload)) + payload


def send_batch(sock, records):
    batch = bytearray()
    for record in records:
        batch.extend(encode_record(record))
    if batch:
        sock.sendall(batch)
```

Lời gọi `sendall()` giảm số lần gọi ở tầng ứng dụng, nhưng không đảm bảo một TCP segment hoặc một lần `recv()` ở phía nhận. TCP có thể chia/gộp dữ liệu theo buffer, MSS, congestion window và trạng thái đường truyền.

Nếu giao thức cần phản hồi cho từng request riêng, phải có request ID và cách ghép response. Batching nhiều request vào một stream không làm chúng tự động trở thành một giao dịch nguyên tử.

## 7. TCP writev/gathering write

Nếu dữ liệu đã nằm trong nhiều buffer, có thể dùng gather I/O để gửi nhiều vùng nhớ trong một lần syscall mà không cần ghép tất cả vào một buffer mới.

Trên POSIX, `writev()` nhận một mảng `iovec`. Java NIO hỗ trợ gathering write với `SocketChannel.write(ByteBuffer[])`:

```java
ByteBuffer[] parts = {
    ByteBuffer.wrap(headerBytes),
    ByteBuffer.wrap(metadataBytes),
    ByteBuffer.wrap(payloadBytes)
};

long written = socketChannel.write(parts);
```

Gathering write có thể ghi một phần. Mỗi buffer có position riêng; ứng dụng phải giữ lại các buffer còn `hasRemaining()` và tiếp tục ghi khi channel writable. Không được bỏ phần chưa ghi chỉ vì lời gọi đã trả về số byte dương.

Gather I/O giảm số lần gọi và có thể tránh một bước copy ứng dụng, nhưng không bảo đảm zero-copy toàn bộ đường đi. Kernel và NIC vẫn có thể copy, gom hoặc phân đoạn dữ liệu tùy nền tảng.

## 8. Nagle, Delayed ACK và TCP_NODELAY

TCP có thể hạn chế segment nhỏ liên tiếp bằng Nagle's algorithm. Khi còn dữ liệu đã gửi nhưng chưa được ACK, sender có thể giữ dữ liệu nhỏ mới trong buffer cho đến khi ACK về hoặc có đủ dữ liệu để tạo segment lớn hơn.

Receiver có thể dùng Delayed ACK để trì hoãn ACK trong thời gian ngắn, nhằm xác nhận nhiều segment cùng lúc hoặc ghép ACK với dữ liệu gửi ngược chiều. Trong một số mẫu request/response nhỏ, sender chờ ACK do Nagle trong khi receiver chờ thêm dữ liệu trước khi ACK; tương tác này có thể tạo khoảng trễ rõ rệt.

`TCP_NODELAY` tắt Nagle trên socket, cho phép phát dữ liệu nhỏ sớm hơn nếu các giới hạn TCP khác cho phép. Nó có thể giảm latency cho ứng dụng tương tác nhưng làm tăng số segment nhỏ, packet rate, header overhead và CPU.

| Lựa chọn | Lợi ích | Đánh đổi |
|---|---|---|
| Giữ Nagle | Có thể giảm segment nhỏ và packet rate | Một số mẫu gửi nhỏ phụ thuộc ACK có thể bị trì hoãn |
| Bật `TCP_NODELAY` | Giảm chờ do Nagle cho dữ liệu nhỏ | Có thể tăng packet rate và overhead |
| Application batching | Chủ động gom nhiều record trước khi ghi | Record đầu tiên phải chờ batch hoặc timer |
| TCP_CORK trên Linux | Gom header/payload thành nhóm có chủ đích | Phải bỏ cork đúng lúc; giữ quá lâu làm tăng latency |

Không nên bật `TCP_NODELAY` trên mọi socket theo mặc định. Hãy đo workload thật và chỉ thay đổi nơi latency có giá trị cao hơn chi phí packet bổ sung.

## 9. UDP: batching message khác batching syscall

UDP giữ ranh giới datagram. Có hai cách gom thường bị nhầm:

- **Gom message ở tầng ứng dụng:** đặt nhiều record vào payload của một datagram. Receiver nhận một datagram lớn và phải parse các record bên trong. Cách này giảm số datagram nhưng thay đổi framing và tăng tác động khi datagram bị mất.
- **Gom syscall:** gửi nhiều datagram độc lập trong một lần gọi API như Linux `sendmmsg()`. Mỗi datagram vẫn có header UDP và ranh giới riêng, nhưng ứng dụng giảm số lần chuyển user/kernel mode.

Với dữ liệu cần xử lý độc lập, syscall batching thường giữ semantics tốt hơn. Với telemetry có thể gom mẫu theo message, application batching có thể giảm packet rate nhưng phải cân nhắc kích thước datagram và latency.

### 9.1. sendmmsg và recvmmsg trên Linux

Linux cung cấp `sendmmsg()` và `recvmmsg()` để gửi/nhận nhiều message UDP trong một syscall. Mỗi phần tử message vẫn là một datagram độc lập. Các API này không phải POSIX portable và không có sẵn như API chuẩn trong Python `socket` ở mọi nền tảng.

Pseudo-code mô tả cách gửi một batch datagram:

```c
struct mmsghdr messages[BATCH_SIZE];
struct iovec payloads[BATCH_SIZE];

/* Khởi tạo mỗi messages[i] với iovec, địa chỉ đích và độ dài riêng. */
int sent = sendmmsg(fd, messages, BATCH_SIZE, 0);

/* sent là số datagram đã gửi; nếu nhỏ hơn BATCH_SIZE,
   xử lý các phần tử còn lại theo chính sách retry/error. */
```

Đây là khung minh họa, không phải chương trình hoàn chỉnh: cần zero-initialize cấu trúc, cấp phát và gắn `msg_name`, `msg_namelen`, `msg_iov`, `msg_iovlen`, `msg_len` đúng cách, đồng thời xử lý errno và partial batch. `sendmmsg()` có thể gửi ít datagram hơn số yêu cầu; ứng dụng phải giữ lại phần chưa gửi.

`recvmmsg()` có thể nhận nhiều datagram vào một mảng message, giảm syscall khi packet rate cao. Cần giới hạn số message mỗi batch và kiểm tra buffer từng datagram để tránh truncation. Không nên để một batch quá lớn làm tăng thời gian xử lý các socket hoặc tác vụ khác.

## 10. GSO, GRO, TSO và LRO

Kernel và NIC có thể hỗ trợ offload để giảm chi phí xử lý packet:

- **TSO (TCP Segmentation Offload):** NIC phân đoạn một vùng dữ liệu TCP lớn thành các segment phù hợp MTU.
- **GSO (Generic Segmentation Offload):** kernel giữ một packet lớn ở dạng tổng quát và phân đoạn ở điểm thích hợp.
- **GRO (Generic Receive Offload):** kernel gom các packet nhận liên tiếp thành đơn vị lớn hơn để giảm chi phí xử lý stack.
- **LRO (Large Receive Offload):** cơ chế gom packet ở phía nhận, thường do NIC/driver thực hiện.
- **UDP GSO/GRO:** một số kernel/NIC hỗ trợ offload tương tự cho UDP, với giới hạn và cấu hình phụ thuộc nền tảng.

Offload có thể làm packet capture trên host hiển thị một đơn vị lớn hơn packet thực sự xuất hiện trên dây hoặc báo checksum chưa hoàn tất ở điểm capture. Khi phân tích packet size, cần biết capture diễn ra trước hay sau offload và so sánh với capture ngoài host nếu cần.

Offload giảm overhead xử lý; nó không thay đổi semantics ứng dụng. UDP datagram vẫn phải được phân định đúng, TCP vẫn là byte stream, và ứng dụng vẫn cần framing/size limit.

## 11. Flush policy: giới hạn cả byte lẫn thời gian

Một batch chỉ có giới hạn số record có thể không phù hợp khi kích thước record thay đổi. Ngược lại, chỉ giới hạn byte có thể làm record đầu tiên chờ quá lâu khi traffic thưa. Một policy cân bằng nên có ít nhất:

- `max_items`: số record tối đa.
- `max_bytes`: tổng byte tối đa trong batch.
- `max_wait`: thời gian tối đa record đầu tiên được chờ.
- `max_queue_bytes`: tổng dữ liệu chờ gửi trong ứng dụng.
- `deadline`: thời điểm muộn nhất mà dữ liệu còn giá trị để gửi.

Khi một trong ba ngưỡng batch đầu tiên đạt, flush ngay. Nếu queue vượt giới hạn, áp dụng backpressure hoặc drop theo policy thay vì tiếp tục cấp phát.

### 11.1. Ví dụ batcher đơn giản bằng Python

```python
import time


class Batcher:
    def __init__(self, max_items, max_bytes, max_wait):
        self.max_items = max_items
        self.max_bytes = max_bytes
        self.max_wait = max_wait
        self.items = []
        self.byte_count = 0
        self.started_at = None

    def add(self, payload):
        now = time.monotonic()
        if self.started_at is None:
            self.started_at = now

        if len(payload) > self.max_bytes:
            raise ValueError("single item exceeds batch byte limit")

        ready = self.items and (
            len(self.items) >= self.max_items
            or self.byte_count + len(payload) > self.max_bytes
        )
        flushed = self.take() if ready else None

        if not self.items:
            self.started_at = now
        self.items.append(payload)
        self.byte_count += len(payload)

        if len(self.items) >= self.max_items or self.byte_count >= self.max_bytes:
            current = self.take()
            return [flushed, current] if flushed else [current]
        return [flushed] if flushed else []

    def due(self, now=None):
        now = time.monotonic() if now is None else now
        return bool(self.items) and now - self.started_at >= self.max_wait

    def take(self):
        if not self.items:
            return None
        batch = self.items
        self.items = []
        self.byte_count = 0
        self.started_at = None
        return batch
```

Đây là logic gom record tối giản. Event loop hoặc scheduler phải gọi `due()` định kỳ và `take()` khi timer đến hạn; nếu không có record mới, không có lời gọi `add()` nào để tự kích hoạt flush theo thời gian. Production cần giới hạn queue tổng thể, đồng bộ nếu nhiều thread thêm record và quy định cách xử lý record đã quá deadline.

## 12. Queueing delay và backpressure

Batching làm dữ liệu chờ trong queue lâu hơn. Nếu tốc độ đến trung bình cao hơn tốc độ gửi/tiêu thụ, queue sẽ tăng cho đến khi cạn bộ nhớ hoặc gây latency rất lớn.

Một mô hình đơn giản:

```text
Producer --> bounded queue --> batcher --> socket send --> network
                 |                |
                 |                +--> flush theo max_items/max_bytes/max_wait
                 |
                 +--> full: block có deadline, reject hoặc drop theo policy
```

Các biện pháp:

- Giới hạn queue theo byte, không chỉ theo số item.
- Đặt high/low watermarks để producer giảm tốc hoặc tạm dừng.
- Không giữ nhiều bản sao của payload khi chuyển qua queue.
- Drop dữ liệu cũ hoặc dữ liệu ít quan trọng nếu semantics cho phép.
- Không retry vô hạn khi socket đang nghẽn.
- Ghi metric queue depth, oldest-item age và dropped items.

Với TCP, nếu ứng dụng không đọc hoặc không gửi kịp, buffer socket và TCP flow/congestion control sẽ tác động đến tốc độ truyền. Với UDP, receiver queue đầy có thể làm datagram bị drop; UDP không có receive window để yêu cầu sender dừng. Vì vậy, UDP workload cần rate control hoặc feedback ở tầng ứng dụng nếu yêu cầu vận hành ổn định.

## 13. Đánh đổi latency–throughput theo loại workload

| Workload | Cách batching thường phù hợp | Rủi ro cần theo dõi |
|---|---|---|
| RPC tương tác | Batch nhỏ, max-wait rất ngắn hoặc gửi ngay; cân nhắc `TCP_NODELAY` | Tail latency do chờ batch hoặc Nagle/Delayed ACK |
| Telemetry định kỳ | Gom nhiều sample theo byte/count và chu kỳ ngắn | Sample cũ, datagram quá lớn, mất cả nhóm khi một datagram mất |
| Log/metrics pipeline | Batch lớn hơn, nén theo batch và flush theo timer | Queue growth, memory và thời gian flush |
| Bulk transfer | Buffer lớn, gather I/O và TCP segmentation/offload | Throughput, CPU, retransmission và fairness |
| Game/real-time media | Datagrams nhỏ theo deadline, batching syscall có kiểm soát | Jitter, packet loss và dữ liệu đến sau deadline |
| Database protocol | Batch theo transaction/protocol semantics | Thay đổi latency và tính nguyên tử nếu ghép sai |

Không áp dụng một batch size toàn cục cho mọi message. Một ứng dụng có thể cần nhiều policy: đường điều khiển ưu tiên latency, đường telemetry ưu tiên throughput, và đường bulk transfer ưu tiên hiệu quả byte.

## 14. Benchmark đúng cách

Để đánh giá batching, so sánh các cấu hình dưới cùng điều kiện:

1. **Định nghĩa payload hữu ích:** xác định byte ứng dụng thực sự cần chuyển và semantics của mỗi message.
2. **Chọn baseline:** gửi ngay từng message, không batching.
3. **Thử nhiều batch size:** thay đổi max items, max bytes và max wait từng bước.
4. **Giữ cùng tải đầu vào:** packet/record rate, payload size distribution và concurrency.
5. **Warm-up:** cho JVM/runtime, connection pool và cache đạt trạng thái ổn định trước khi đo.
6. **Đo nhiều lần:** lặp lại và so sánh median/percentile, không chọn một lượt may mắn.
7. **Đo cả hai đầu:** ghi thời điểm enqueue, flush, send, receive và xử lý xong.
8. **Theo dõi CPU và packet rate:** throughput cao hơn có thể đổi bằng CPU hoặc packet overhead.
9. **Kiểm tra loss/retransmission:** UDP drop, TCP retransmission, socket drops và queue overflow.
10. **Kiểm tra tail latency:** p95/p99/p99.9 và số request vượt deadline.

Metric nên thu thập:

| Metric | Câu hỏi trả lời |
|---|---|
| Goodput | Bao nhiêu byte payload hữu ích đến được peer mỗi giây? |
| p50/p95/p99 latency | Phần lớn message và tail latency thay đổi thế nào? |
| Packet/s | Batch có giảm packet rate hay chỉ đổi kích thước packet? |
| Syscall/s | Số lần gọi socket có giảm không? |
| CPU/user/kernel | Có giảm chi phí xử lý hay chuyển bottleneck sang nơi khác? |
| Queue depth/oldest age | Dữ liệu chờ gửi có tích tụ không? |
| Retransmission/drop | Đường truyền hoặc receiver có mất dữ liệu nhiều hơn không? |
| Deadline misses | Message đến sau khi không còn giá trị hay không? |

Không dùng loopback làm đại diện duy nhất cho mạng thật. Loopback không có cùng MTU, NIC, switch, latency, loss và offload như đường mạng thực. Hãy đo cả môi trường gần production và lab có điều kiện mạng kiểm soát.

## 15. Ví dụ đo latency của batch

Đối với batcher, ghi lại timestamp khi record đầu tiên vào batch và khi batch được flush. Thời gian chờ batching là:

\[
T_{batch\ wait} = T_{flush} - T_{first\ enqueue}
\]

Độ trễ đầu-cuối cần đo riêng:

\[
T_{e2e} = T_{receiver\ processed} - T_{producer\ created}
\]

Không lấy thời gian `send()` trả về làm thời điểm peer đã nhận. Với TCP, `send()`/`sendall()` chỉ cho biết dữ liệu đã được chấp nhận cục bộ theo API; cần ACK ở tầng transport hoặc response ứng dụng nếu muốn đo mốc xa hơn. Với UDP, không có ACK mặc định nên cần sequence ID/timestamp và phản hồi ứng dụng nếu muốn xác nhận đến nơi.

Đồng hồ hai máy có thể lệch nhau. Để đo one-way latency chính xác, cần đồng bộ clock phù hợp hoặc dùng cơ chế đo chuyên dụng. Nếu không, đo round-trip time bằng timestamp cùng một máy thường ít bị ảnh hưởng bởi lệch đồng hồ giữa hai host.

## 16. Công cụ quan sát packet và syscall

Wireshark giúp xem kích thước packet, số segment, retransmission, ACK và thời điểm đến. Các filter tham khảo:

```text
tcp.stream == 0
tcp.len > 0
tcp.analysis.retransmission
udp.port == 9000
udp.length > 8
```

Trên Linux, tcpdump có thể lưu capture:

```bash
sudo tcpdump -nn -i any '(tcp port 9000 or udp port 9000)' -s 0 -w batching.pcap
```

Để kiểm tra syscall rate và thời gian trong kernel, có thể dùng `strace -c` trong môi trường thử nghiệm hoặc tracing phù hợp như eBPF/perf. Để xem trạng thái TCP:

```bash
ss -tin
nstat -az
```

Lưu ý: TSO/GSO/GRO và checksum offload có thể làm packet capture trên host khác với packet thực tế trên dây. Nếu số packet trong capture không khớp kỳ vọng, kiểm tra vị trí capture và trạng thái offload trước khi kết luận batching không hoạt động.

## 17. Các lỗi thiết kế khi tối ưu batching

- **Batch không có max-wait:** record thưa có thể bị giữ vô hạn hoặc lâu hơn latency budget.
- **Chỉ giới hạn item count:** record có kích thước khác nhau có thể làm batch vượt byte budget.
- **Chỉ giới hạn byte:** batch có thể chứa quá nhiều item nhỏ, gây chi phí parse và object cao.
- **Queue vô hạn:** producer nhanh hơn consumer làm RAM tăng không giới hạn.
- **Gộp UDP quá lớn:** có thể gây IP fragmentation và mất toàn bộ datagram khi thiếu một fragment.
- **Bỏ phần TCP chưa ghi:** partial write làm mất byte cuối của frame.
- **Giả định TCP giữ message boundary:** receiver có thể đọc một phần hoặc nhiều frame cùng lúc.
- **Bật `TCP_NODELAY` toàn cục:** packet rate có thể tăng mạnh mà latency không cải thiện nếu bottleneck ở ứng dụng.
- **Luôn bật `OP_WRITE`:** event loop có thể busy-loop vì socket thường writable.
- **Đo throughput mà bỏ latency:** batch lớn có thể làm p99 không đáp ứng yêu cầu.
- **Đo trên một máy duy nhất:** loopback không phản ánh MTU, NIC, switch, congestion hoặc packet loss thực tế.

## 18. Quy trình tối ưu có kiểm soát

Khi packet rate hoặc CPU quá cao:

1. Đo baseline: goodput, p50/p95/p99 latency, packet/s, syscall/s và CPU.
2. Xác định bottleneck là syscall, packet processing, ứng dụng, network bandwidth hay downstream.
3. Nếu TCP có nhiều lần ghi nhỏ, thử application batching hoặc gather write.
4. Nếu workload tương tác nhạy latency, kiểm tra Nagle/Delayed ACK và đo thử `TCP_NODELAY` trên socket cụ thể.
5. Nếu UDP packet rate cao, cân nhắc `sendmmsg()`/`recvmmsg()` để batch syscall mà vẫn giữ datagram riêng.
6. Đặt max-items, max-bytes, max-wait và queue quota.
7. Kiểm tra Path MTU để tránh datagram UDP bị phân mảnh.
8. Chạy benchmark lặp lại dưới tải giống nhau.
9. So sánh latency percentiles, goodput, CPU, packet rate, drop và retransmission.
10. Giữ thay đổi chỉ khi cải thiện metric mục tiêu mà không vượt các giới hạn còn lại.

## 19. Những nhầm lẫn thường gặp

- **“Batch càng lớn càng nhanh.”** Batch lớn có thể tăng throughput nhưng tăng latency, memory và tail delay.
- **“Một syscall batch UDP tạo một datagram.”** `sendmmsg()` gửi nhiều datagram riêng trong một syscall.
- **“writev() tạo nhiều TCP message.”** Nó gom nhiều vùng nhớ thành byte stream; ứng dụng vẫn cần framing.
- **“TCP_NODELAY tắt mọi buffering.”** Nó tắt Nagle; các buffer ứng dụng, kernel, TLS và NIC vẫn có thể tồn tại.
- **“UDP datagram lớn luôn hiệu quả hơn.”** Datagam quá lớn có thể bị IP fragmentation hoặc bị drop.
- **“send() trả về nghĩa peer đã nhận.”** Giá trị trả về không phải xác nhận từ peer hoặc ứng dụng.
- **“Throughput cao chứng minh ứng dụng nhanh hơn.”** Goodput và latency percentiles có thể xấu đi dù throughput tăng.
- **“Packet capture trên host luôn hiển thị đúng packet trên dây.”** Offload có thể làm hình dạng packet ở điểm capture khác thực tế trên liên kết.
- **“Timeout flush có thể reset sau mỗi record.”** Reset liên tục có thể làm record đầu tiên chờ lâu hơn max-wait dự kiến.
- **“Queue vô hạn giúp batcher không mất dữ liệu.”** Nó có thể làm tiến trình cạn RAM; cần quota và backpressure.

## 20. Ghi nhớ

Packet nhỏ và nhiều lần gọi socket có thể làm tăng syscall rate, packet rate, header overhead và CPU. Batching giảm chi phí trên mỗi record nhưng tạo queueing delay. Với TCP, gom byte hoặc dùng gather write không thay đổi bản chất byte stream; cần framing và phải xử lý partial write. Nagle, Delayed ACK, `TCP_NODELAY` và TCP_CORK ảnh hưởng thời điểm phát segment nhỏ. Với UDP, gom nhiều record vào một datagram khác với batch syscall như `sendmmsg()`; datagram vẫn cần phù hợp Path MTU để tránh fragmentation.

Hãy đặt batch policy theo max-items, max-bytes và max-wait, giới hạn queue và áp dụng backpressure. Đánh giá bằng goodput, p50/p95/p99 latency, packet/s, syscall/s, CPU, queue age, retransmission và drop. Chọn cấu hình theo workload thực tế: tối ưu throughput không được làm vượt latency budget hoặc khiến tài nguyên tăng không kiểm soát.
