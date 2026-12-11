# Selector, SelectionKey và trạng thái đọc/ghi

Java NIO `Selector` cho phép một thread theo dõi nhiều channel non-blocking và xử lý channel nào đang sẵn sàng cho thao tác I/O. Mỗi channel đăng ký với selector tạo ra một `SelectionKey`. Key lưu tập thao tác mà ứng dụng muốn theo dõi (`interestOps`), tập thao tác hiện sẵn sàng (`readyOps`) và attachment để gắn trạng thái riêng của kết nối.

Selector giúp tổ chức event loop cho nhiều TCP connection mà không cần một thread blocking riêng cho từng connection. Tuy nhiên, readiness không có nghĩa một lần đọc hoặc ghi sẽ hoàn tất toàn bộ dữ liệu. `SocketChannel.read()` và `write()` vẫn có thể xử lý một phần, trả về 0 hoặc báo EOF. Ứng dụng phải quản lý buffer, hàng đợi output và cập nhật interest ops theo trạng thái thực tế.

Sau bài học, bạn có thể:

- Giải thích vai trò của `Selector`, `SelectableChannel` và `SelectionKey`.
- Phân biệt `interestOps` với `readyOps`.
- Đăng ký và xử lý `OP_ACCEPT`, `OP_CONNECT`, `OP_READ` và `OP_WRITE`.
- Duyệt selected-key set đúng cách và loại key đã xử lý.
- Quản lý `ByteBuffer` khi đọc/ghi một phần.
- Chỉ bật `OP_WRITE` khi còn dữ liệu cần gửi.
- Dùng attachment lưu trạng thái từng connection.
- Hủy key, đóng channel và đánh thức selector an toàn khi shutdown hoặc cập nhật từ thread khác.

## 1. Selector giải quyết bài toán nào?

Với blocking I/O, một thread thường chờ trên một socket. Khi có nhiều connection đồng thời, server có thể cần nhiều thread, stack memory và cơ chế điều phối. Java NIO cung cấp channel non-blocking và selector để một thread có thể chờ sự kiện trên nhiều channel.

Selector không tự đọc, ghi hay xử lý protocol. Nó chỉ thông báo channel nào có khả năng thực hiện một số thao tác mà không phải chờ blocking lâu. Event loop lấy key sẵn sàng, gọi thao tác I/O tương ứng, cập nhật trạng thái buffer và tiếp tục.

```text
                 +----------------------+
                 |       Selector       |
                 | chờ readiness events |
                 +----------+-----------+
                            |
             +--------------+--------------+
             |              |              |
             v              v              v
        ServerSocket     SocketChannel  SocketChannel
         OP_ACCEPT       OP_READ/WRITE   OP_READ/WRITE
             |              |              |
             +--------------+--------------+
                            |
                            v
                    Event loop thread
              đọc/ghi, parse, cập nhật key
```

Selector phù hợp với workload có nhiều kết nối I/O-bound và thời gian xử lý mỗi event ngắn. Nếu mỗi event thực hiện CPU work nặng, gọi database blocking hoặc xử lý lâu, event loop có thể bị chặn và làm chậm mọi connection khác. Khi đó cần chuyển công việc nặng sang worker pool có giới hạn.

## 2. Các thành phần chính của Java NIO

| Thành phần | Vai trò |
|---|---|
| `Selector` | Theo dõi readiness của nhiều selectable channel |
| `SelectableChannel` | Channel có thể đăng ký với selector; ví dụ `SocketChannel`, `ServerSocketChannel`, `DatagramChannel` |
| `SelectionKey` | Đại diện cho đăng ký channel với selector và lưu interest/readiness state |
| `interestOps` | Những thao tác ứng dụng muốn được thông báo khi channel sẵn sàng |
| `readyOps` | Những thao tác selector báo hiện sẵn sàng ở lần select gần nhất |
| `selectedKeys()` | Tập key đã được phát hiện sẵn sàng và chờ ứng dụng xử lý |
| `attachment` | Đối tượng ứng dụng gắn với key để lưu buffer, queue và state |
| `ByteBuffer` | Vùng byte dùng để đọc từ hoặc ghi ra channel |

Các channel cần được cấu hình non-blocking trước khi đăng ký với selector:

```java
Selector selector = Selector.open();
ServerSocketChannel server = ServerSocketChannel.open();

server.configureBlocking(false);
server.bind(new InetSocketAddress("0.0.0.0", 9000));
server.register(selector, SelectionKey.OP_ACCEPT);
```

Một selectable channel ở chế độ blocking không thể được đăng ký với selector. Hãy cấu hình `configureBlocking(false)` trước `register()`.

## 3. interestOps và readyOps khác nhau thế nào?

`interestOps` là yêu cầu của ứng dụng: những sự kiện mà ứng dụng muốn selector theo dõi. `readyOps` là kết quả readiness mà selector quan sát được tại thời điểm chọn key.

Ví dụ:

- `interestOps = OP_READ`: ứng dụng muốn biết khi có thể đọc.
- `readyOps` có `OP_READ`: channel hiện có thể đọc mà không phải chờ blocking.
- `interestOps = OP_READ | OP_WRITE`: ứng dụng muốn theo dõi cả đọc và ghi.
- `readyOps` có `OP_WRITE`: channel hiện có khả năng chấp nhận một lượng dữ liệu ghi.

Hai tập này không nhất thiết giống nhau. Một key có thể đăng ký đọc và ghi nhưng tại một lần select chỉ sẵn sàng đọc. Readiness cũng chỉ là thông tin tại một thời điểm; trạng thái có thể thay đổi trước khi ứng dụng gọi I/O. Vì thế, code vẫn phải xử lý kết quả `read()`/`write()` thực tế và các exception.

Các hằng số thường dùng:

| Hằng số | Ý nghĩa | Channel thường dùng |
|---|---|---|
| `OP_ACCEPT` | Có thể chấp nhận kết nối mới | `ServerSocketChannel` |
| `OP_CONNECT` | Kết nối non-blocking có thể hoàn tất | `SocketChannel` phía client |
| `OP_READ` | Có dữ liệu để đọc hoặc có thể đọc trạng thái EOF | `SocketChannel`, `DatagramChannel` |
| `OP_WRITE` | Có thể ghi thêm dữ liệu | `SocketChannel`, `DatagramChannel` |

Không phải mọi channel hỗ trợ mọi operation. Gọi `register()` hoặc `interestOps()` với operation không được channel hỗ trợ có thể gây `IllegalArgumentException`.

## 4. Đăng ký channel và nhận SelectionKey

Khi gọi `register()`, selector trả về `SelectionKey`. Key là đối tượng ứng dụng dùng để cập nhật interest ops, đọc readiness và truy cập attachment.

```java
SocketChannel client = SocketChannel.open();
client.configureBlocking(false);

SelectionKey key = client.register(
    selector,
    SelectionKey.OP_READ
);
```

Ví dụ trên giả định channel đã được kết nối hoặc đã được accept. Với client đang kết nối non-blocking, ban đầu thường đăng ký `OP_CONNECT`; sau khi `finishConnect()` thành công, chuyển sang `OP_READ` và chỉ thêm `OP_WRITE` khi có output đang chờ.

Một channel có thể đăng ký với nhiều selector, nhưng mỗi registration có key riêng. Trong một event loop, thông thường một channel được quản lý bởi một selector để đơn giản hóa quyền sở hữu và cập nhật state.

## 5. SelectionKey và attachment

Attachment là đối tượng tùy ý mà ứng dụng gắn với key. Nó thường chứa state riêng của connection:

- Buffer nhận đang được lấp đầy.
- Queue các buffer output đang chờ gửi.
- Trạng thái protocol/framing.
- Thời điểm hoạt động cuối cùng hoặc deadline.
- Metadata như user/session ID đã được xác thực.

Ví dụ:

```java
final class ConnectionState {
    final ByteBuffer readBuffer = ByteBuffer.allocate(16 * 1024);
    final Deque<ByteBuffer> outbound = new ArrayDeque<>();
    boolean closing;
}

ConnectionState state = new ConnectionState();
SelectionKey key = client.register(
    selector,
    SelectionKey.OP_READ,
    state
);
```

Trong event loop, lấy state bằng `key.attachment()`:

```java
ConnectionState state = (ConnectionState) key.attachment();
```

Attachment gắn với registration, không tự đồng bộ thread-safe. Nếu nhiều thread cùng truy cập hoặc thay đổi state, cần quy định quyền sở hữu, dùng queue/atomic/synchronization phù hợp. Một thiết kế phổ biến là chỉ selector thread thay đổi channel, key và connection state; worker gửi command về event loop qua queue rồi gọi `selector.wakeup()`.

## 6. selectedKeys(): xử lý và loại bỏ key đã chọn

Sau `selector.select()`, các key sẵn sàng được thêm vào selected-key set. Ứng dụng phải duyệt tập này và loại key đã xử lý khỏi set. Nếu không remove, key cũ có thể tiếp tục xuất hiện trong những vòng lặp sau dù không phải event mới.

Mẫu duyệt chuẩn:

```java
int readyCount = selector.select();
if (readyCount == 0) {
    continue;
}

Iterator<SelectionKey> iterator = selector.selectedKeys().iterator();
while (iterator.hasNext()) {
    SelectionKey key = iterator.next();
    iterator.remove();

    if (!key.isValid()) {
        continue;
    }

    // Kiểm tra readiness và xử lý channel.
}
```

Hãy gọi `iterator.remove()` ngay khi lấy key để event loop không xử lý lặp lại key cũ. Không sửa selected-key set bằng cách thêm/xóa tùy ý trong lúc đang duyệt ngoài iterator đang dùng.

Các phương thức select:

- `select()`: chờ cho đến khi có key sẵn sàng, selector bị wakeup, thread bị interrupt hoặc selector đóng.
- `select(timeout)`: chờ tối đa khoảng thời gian chỉ định; kết quả có thể là 0 nếu hết thời gian mà không có key sẵn sàng.
- `selectNow()`: kiểm tra ngay, không chờ.

Giá trị trả về là số key có tập `readyOps` được cập nhật bởi lần selection đó; nó không phải số byte đã đọc hoặc số connection đang mở. Selected-key set giữ các key đã được chọn cho đến khi ứng dụng remove chúng. Không dùng `selectNow()` trong vòng lặp quay liên tục mà không có công việc khác hoặc cơ chế chờ, vì có thể gây busy-spin và tiêu thụ CPU.

## 7. OP_ACCEPT: nhận kết nối mới

`ServerSocketChannel` đăng ký `OP_ACCEPT`. Khi key báo acceptable, server gọi `accept()` để lấy `SocketChannel` mới. Vì channel non-blocking, `accept()` có thể trả `null` nếu không còn kết nối chờ tại thời điểm gọi.

Ví dụ:

```java
private static void acceptConnections(
        ServerSocketChannel server,
        Selector selector) throws IOException {

    SocketChannel client;
    while ((client = server.accept()) != null) {
        client.configureBlocking(false);
        client.setOption(StandardSocketOptions.TCP_NODELAY, true);

        ConnectionState state = new ConnectionState();
        client.register(selector, SelectionKey.OP_READ, state);
    }
}
```

Vòng lặp accept đến khi trả `null` giúp lấy hết các kết nối đang chờ mà không phải đợi một vòng select khác cho từng kết nối. Tùy tải, có thể giới hạn số lần accept trong một lượt để event loop không bị một burst kết nối chiếm toàn bộ thời gian.

Nếu cấu hình channel hoặc đăng ký key thất bại, cần đóng client channel vừa accept để tránh rò rỉ file descriptor/socket. Không để exception của một client làm dừng toàn bộ server.

## 8. OP_CONNECT: hoàn tất kết nối non-blocking

Client TCP non-blocking gọi `connect()`:

```java
SocketChannel client = SocketChannel.open();
client.configureBlocking(false);

boolean connected = client.connect(
    new InetSocketAddress("198.51.100.25", 9000)
);

if (connected) {
    client.register(selector, SelectionKey.OP_READ, new ConnectionState());
} else {
    client.register(selector, SelectionKey.OP_CONNECT, new ConnectionState());
}
```

Nếu `connect()` trả `false`, kết nối đang được tiến hành. Khi key báo `isConnectable()`, gọi `finishConnect()`:

```java
if (key.isConnectable()) {
    SocketChannel channel = (SocketChannel) key.channel();
    if (channel.finishConnect()) {
        key.interestOps(SelectionKey.OP_READ);
    }
}
```

`finishConnect()` có thể ném `IOException` nếu kết nối thất bại. Nếu kết nối thành công, bỏ `OP_CONNECT`; nếu tiếp tục quan tâm `OP_CONNECT`, event loop có thể xử lý lại một trạng thái không còn cần thiết. Thêm `OP_WRITE` chỉ khi có dữ liệu cần gửi.

## 9. OP_READ: đọc dữ liệu từ SocketChannel

Khi key báo readable, gọi `SocketChannel.read(ByteBuffer)`. Kết quả:

- Số dương: số byte vừa đọc vào buffer.
- `0`: hiện không đọc được byte nào; không đồng nghĩa EOF.
- `-1`: peer đã đóng hướng gửi và stream đã đến EOF.

Ví dụ đọc cơ bản:

```java
int bytesRead = channel.read(state.readBuffer);

if (bytesRead > 0) {
    state.readBuffer.flip();
    processAvailableFrames(state.readBuffer);
    state.readBuffer.compact();
} else if (bytesRead == -1) {
    closeConnection(key);
}
```

`flip()` chuyển buffer từ chế độ ghi sang chế độ đọc: limit được đặt bằng position hiện tại và position về 0. Parser đọc các byte hiện có. `compact()` giữ lại phần byte chưa được parse ở đầu buffer và đưa position về ngay sau phần còn lại để lần `read()` tiếp tục ghi thêm.

Nếu parser không giữ lại dữ liệu frame chưa hoàn chỉnh, nó có thể làm mất byte khi `compact()` hoặc parse sai khi header/payload bị chia qua nhiều lần đọc. Parser cần quản lý framing và giới hạn kích thước trước khi cấp phát.

## 10. ByteBuffer: flip, compact và clear

`ByteBuffer` có ba trạng thái thường dùng:

| Phương thức | Tác dụng | Khi dùng |
|---|---|---|
| `clear()` | Đặt position về 0, limit về capacity; dữ liệu cũ không bị xóa | Chuẩn bị buffer để ghi mới từ đầu |
| `flip()` | Đặt limit bằng position hiện tại, position về 0 | Chuyển từ ghi sang đọc |
| `compact()` | Dồn phần còn lại về đầu, position sau phần còn lại, limit về capacity | Giữ byte chưa xử lý rồi tiếp tục đọc thêm |

Ví dụ chu kỳ nhận:

```text
Buffer rỗng / write mode
    read() ghi byte vào
           |
           v
         flip()
           |
           v
      parser đọc byte
           |
           v
        compact()
           |
           v
  byte dư ở đầu, sẵn sàng read() tiếp
```

Không gọi `clear()` sau khi parser mới đọc được một phần frame nếu phần còn lại vẫn cần giữ. `clear()` không xóa dữ liệu vật lý nhưng làm buffer coi toàn bộ capacity là vùng có thể ghi, khiến byte chưa xử lý bị ghi đè ở lần đọc sau.

Nếu buffer đầy mà parser vẫn không thể tiêu thụ byte nào, có thể frame vượt giới hạn hoặc parser không tiến triển. Cần phát hiện trường hợp này và từ chối kết nối thay vì lặp read/write vô hạn.

## 11. OP_WRITE: ghi dữ liệu và xử lý partial write

Khi key báo writable, `SocketChannel.write(ByteBuffer)` ghi tối đa số byte channel có thể chấp nhận tại thời điểm đó. Kết quả có thể nhỏ hơn `buffer.remaining()` hoặc bằng 0. Buffer position được tăng theo số byte đã ghi.

Ví dụ ghi một phần:

```java
ByteBuffer output = ByteBuffer.wrap(payload);
int written = channel.write(output);

if (output.hasRemaining()) {
    // Còn byte chưa ghi; giữ buffer để ghi tiếp ở event OP_WRITE sau.
}
```

Không bỏ buffer khi `hasRemaining()` còn true. Nếu bỏ, phần dữ liệu chưa ghi sẽ mất. Cũng không gọi `flip()` lại trên buffer đã ở read mode sau mỗi lần write; `write()` tự cập nhật position.

Với queue output, mỗi buffer được giữ cho đến khi ghi hết:

```java
while (!state.outbound.isEmpty()) {
    ByteBuffer head = state.outbound.peek();
    channel.write(head);

    if (head.hasRemaining()) {
        break; // Socket tạm thời không nhận thêm byte.
    }

    state.outbound.remove();
}
```

Nếu queue còn dữ liệu, key cần quan tâm `OP_WRITE`. Khi queue rỗng, bỏ `OP_WRITE` để selector không liên tục đánh thức event loop chỉ vì socket thường xuyên writable.

## 12. Vì sao không nên luôn bật OP_WRITE?

Socket TCP thường sẵn sàng ghi trong phần lớn thời gian vì send buffer kernel còn chỗ. Nếu mọi connection luôn đăng ký `OP_WRITE`, selector có thể trả về ngay ở hầu hết vòng lặp dù ứng dụng không có dữ liệu để gửi. Điều này gây busy-loop, tiêu thụ CPU và làm giảm thời gian dành cho read/accept.

Quy tắc thực tế:

- Khi không có output: chỉ quan tâm `OP_READ` (và operation cần thiết khác).
- Khi queue output chuyển từ rỗng sang có dữ liệu: thêm `OP_WRITE`.
- Khi tất cả buffer đã ghi hết: bỏ `OP_WRITE`.
- Nếu write trả 0 hoặc buffer còn dữ liệu: giữ `OP_WRITE` và chờ readiness tiếp theo.

Hàm cập nhật interest ops có thể dùng bitmask:

```java
private static void updateWriteInterest(SelectionKey key, boolean pending) {
    if (!key.isValid()) {
        return;
    }

    int ops = key.interestOps();
    if (pending) {
        ops |= SelectionKey.OP_WRITE;
    } else {
        ops &= ~SelectionKey.OP_WRITE;
    }
    key.interestOps(ops);
}
```

Phải giữ nguyên các interest bit khác như `OP_READ`; không gán `interestOps(OP_WRITE)` nếu channel vẫn cần nhận dữ liệu. Khi channel chưa kết nối, cũng không đăng ký `OP_WRITE` như thể connection đã sẵn sàng.

## 13. State machine cho một TCP connection

Một connection thường trải qua các trạng thái:

```text
CONNECTING
    | OP_CONNECT + finishConnect thành công
    v
OPEN (OP_READ)
    | ứng dụng có output
    v
WRITING (OP_READ | OP_WRITE)
    | output queue rỗng
    v
OPEN (OP_READ)
    | EOF / lỗi / shutdown
    v
CLOSING -> CLOSED
```

Trong thực tế, connection có thể vừa đọc vừa ghi; `OP_READ` và `OP_WRITE` có thể cùng sẵn sàng. State machine phải hỗ trợ hai chiều độc lập, thay vì giả định mỗi connection chỉ ở một trạng thái đọc hoặc ghi tại một thời điểm.

Attachment thường giữ:

```java
final class ConnectionState {
    final ByteBuffer readBuffer = ByteBuffer.allocate(16 * 1024);
    final Deque<ByteBuffer> outbound = new ArrayDeque<>();
    boolean closeAfterWrite;
    boolean closed;
}
```

`closeAfterWrite` hữu ích khi server muốn gửi response cuối cùng rồi mới đóng socket. Khi EOF xảy ra ở chiều đọc, ứng dụng có thể vẫn còn dữ liệu cần gửi ở chiều ghi; quyết định đóng ngay hay drain output phụ thuộc protocol. TCP hỗ trợ half-close, vì vậy EOF từ peer không nhất thiết có nghĩa chiều gửi của local socket không còn dùng được.

## 14. Event loop tổng quát

Một event loop cơ bản xử lý từng loại readiness:

```java
while (running) {
    selector.select();

    Iterator<SelectionKey> iterator = selector.selectedKeys().iterator();
    while (iterator.hasNext()) {
        SelectionKey key = iterator.next();
        iterator.remove();

        if (!key.isValid()) {
            continue;
        }

        try {
            if (key.isAcceptable()) {
                acceptConnections((ServerSocketChannel) key.channel(), selector);
            }

            if (key.isValid() && key.isConnectable()) {
                finishConnection(key);
            }

            if (key.isValid() && key.isReadable()) {
                readFromChannel(key);
            }

            if (key.isValid() && key.isWritable()) {
                writeToChannel(key);
            }
        } catch (IOException | CancelledKeyException ex) {
            closeConnectionSafely(key, ex);
        }
    }
}
```

Đây là skeleton: các helper phải cập nhật interest ops, buffer và trạng thái connection như các phần trước. Kiểm tra `key.isValid()` giữa các bước vì xử lý read hoặc connect có thể hủy key/đóng channel trước khi tới bước tiếp theo. Với server channel, xử lý `OP_ACCEPT`; với socket client, xử lý `OP_CONNECT`, `OP_READ` và `OP_WRITE` tùy state.

Không nên bắt mọi `Exception` rồi bỏ qua. Lỗi I/O cần được ghi nhận và đóng đúng connection; lỗi lập trình hoặc invariant bị vi phạm cần được phát hiện thay vì bị che giấu.

## 15. Hủy key và đóng channel

Khi connection kết thúc, gọi `key.cancel()` để hủy registration và đóng channel để giải phóng tài nguyên:

```java
private static void closeConnection(SelectionKey key) {
    key.cancel();
    try {
        key.channel().close();
    } catch (IOException ignored) {
        // Ghi log/metric nếu cần; channel vẫn được coi là đang đóng.
    }
}
```

Sau `cancel()`, key không còn hợp lệ. Việc loại registration khỏi selector có thể được xử lý trong lần select tiếp theo. Đừng tiếp tục gọi `interestOps()` hoặc I/O trên key/channel đã đóng.

Đóng channel thường làm key liên quan mất hiệu lực. Dù vậy, event loop vẫn cần kiểm tra `isValid()` và xử lý `CancelledKeyException` ở những race condition có thể xảy ra.

## 16. Cập nhật interestOps từ thread khác

Trong nhiều server, worker thread xử lý request rồi tạo response. Worker cần yêu cầu event loop thêm dữ liệu vào output queue và bật `OP_WRITE`. Không nên để nhiều thread tùy ý sửa channel, key và buffer cùng lúc vì dễ tạo race condition.

Một mô hình an toàn hơn:

1. Worker tạo response hoàn chỉnh.
2. Worker đưa command `(connection, response)` vào concurrent task queue.
3. Worker gọi `selector.wakeup()` để đánh thức thread đang select.
4. Event loop lấy command, thêm buffer vào output queue và cập nhật `interestOps`.
5. Event loop tiếp tục xử lý `OP_WRITE` khi channel sẵn sàng.

Ví dụ ý tưởng:

```java
ConcurrentLinkedQueue<Runnable> tasks = new ConcurrentLinkedQueue<>();

void submitToEventLoop(Runnable task) {
    tasks.add(task);
    selector.wakeup();
}

// Trong event loop, sau select():
Runnable task;
while ((task = tasks.poll()) != null) {
    task.run();
}
```

Task chạy trên event loop thread mới được phép thay đổi `interestOps` và state thuộc connection. `wakeup()` làm selector hiện đang block trở về; nếu gọi trước khi select, lần select tiếp theo cũng được đánh thức ngay. Không dùng wakeup như một hàng đợi message; command queue vẫn cần lưu công việc thực tế.

## 17. Đọc frame và giữ byte chưa hoàn chỉnh

Với length-prefixed protocol, `OP_READ` có thể báo readable khi chỉ mới có một phần header hoặc payload. Parser phải giữ byte chưa đủ để hoàn thành frame.

Quy trình thường dùng:

1. Buffer ở write mode; gọi `channel.read(readBuffer)`.
2. Nếu kết quả `-1`, xử lý EOF.
3. Gọi `flip()` để parser đọc các byte hiện có.
4. Trong khi có đủ header, đọc length và kiểm tra min/max trước khi cấp phát.
5. Nếu chưa đủ payload, dừng parse và giữ byte còn lại.
6. Gọi `compact()` để dồn byte chưa xử lý về đầu buffer.
7. Lần `OP_READ` sau tiếp tục ghi thêm vào phần trống.

Nếu buffer không đủ chứa một frame tối đa, có thể dùng một trong hai cách:

- Đặt buffer lớn đủ cho giới hạn frame, nếu giới hạn đó nhỏ và có thể nhân rộng theo số connection.
- Dùng parser incremental với buffer nhỏ và vùng payload riêng có giới hạn, chỉ cấp phát sau khi length đã được xác minh.

Không cấp phát payload theo length chưa kiểm tra. Cũng cần đặt giới hạn số frame parse trong một lượt read để một connection gửi nhiều frame liên tiếp không chiếm event loop quá lâu.

## 18. Backpressure và giới hạn output queue

Nếu peer đọc chậm, `SocketChannel.write()` có thể ghi ít byte hoặc 0; output queue tăng lên. Nếu server tiếp tục nhận request và tạo response mà không giới hạn queue, bộ nhớ có thể tăng không giới hạn.

Các biện pháp:

- Giới hạn số byte output pending cho mỗi connection.
- Giới hạn tổng output pending toàn server.
- Tạm dừng `OP_READ` hoặc từ chối request mới khi queue vượt high-water mark.
- Tiếp tục đọc khi queue giảm dưới low-water mark.
- Đặt deadline cho response và đóng connection chậm nếu cần.
- Không giữ nhiều bản sao của cùng payload trong queue.

High/low watermarks tránh bật/tắt `OP_READ` liên tục khi queue dao động quanh một ngưỡng. Ví dụ, tạm dừng đọc khi output pending vượt 1 MiB và chỉ bật lại khi giảm dưới 512 KiB. Các giá trị chỉ minh họa; cần dựa trên memory budget, số connection và kích thước response thực tế.

## 19. Chẩn đoán selector và trạng thái đọc/ghi

Khi connection bị treo hoặc CPU tăng bất thường, cần xem cả state của key và buffer:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| CPU cao, event loop quay liên tục | `OP_WRITE` luôn bật dù không có output; hoặc dùng `selectNow()` busy-spin | Log `interestOps`, output queue và thời gian select |
| Client gửi được nhưng không nhận response | Output queue không được drain hoặc `OP_WRITE` chưa bật | Kiểm tra queue, `readyOps`, write return và key validity |
| Response bị thiếu phần cuối | Code bỏ buffer khi `write()` chỉ ghi một phần | Kiểm tra `ByteBuffer.hasRemaining()` và queue removal |
| Parser đọc sai frame ngẫu nhiên | Sai flip/compact/clear hoặc giả định recv một lần đủ frame | Trace buffer position/limit và framing parser |
| Connection không được accept | Server channel chưa non-blocking/đăng ký sai hoặc không xử lý `OP_ACCEPT` | Kiểm tra bind/listen, interest ops và selected keys |
| Client connect mãi không xong | Không xử lý `OP_CONNECT` hoặc không gọi `finishConnect()` | Kiểm tra connect state và exception từ finishConnect |
| Key xuất hiện lặp lại | Không remove khỏi selected-key set | Xác minh `iterator.remove()` trong vòng duyệt |
| `CancelledKeyException` | Key đã cancel/đóng nhưng code vẫn cập nhật hoặc truy cập | Kiểm tra `isValid()` và thứ tự close/cancel |
| Memory tăng theo connection | Read/write buffer hoặc output queue không có quota | Theo dõi pending bytes và số connection |

Log hữu ích ở mức connection/event:

- Channel ID và peer address.
- `interestOps` trước/sau cập nhật.
- `readyOps` của lần select.
- Số byte đọc/ghi và buffer remaining.
- Output queue pending bytes.
- Lý do cancel/close và exception.
- Thời gian xử lý mỗi event và số event trong mỗi vòng select.

Không log payload nhạy cảm mặc định. Dùng sampling để tránh log quá nhiều khi có nhiều connection.

## 20. Quan sát packet bằng Wireshark và tcpdump

Selector là cơ chế ở user space, vì vậy packet capture không hiển thị trực tiếp `SelectionKey` hoặc `interestOps`. Tuy nhiên, capture giúp xác định channel đang chờ dữ liệu mạng, peer có gửi response hay TCP đang bị flow control/retransmission.

Wireshark display filter hữu ích:

```text
tcp.stream == 0
tcp.analysis.retransmission
tcp.analysis.zero_window
tcp.flags.fin == 1
tcp.flags.reset == 1
```

Trên Linux:

```bash
sudo tcpdump -nn -i any 'tcp port 9000' -s 0 -w selector-server.pcap
ss -tin
```

Nếu capture cho thấy peer đã gửi dữ liệu nhưng ứng dụng không xử lý, kiểm tra event loop, `OP_READ`, buffer capacity và thread có bị block không. Nếu server đã ghi response vào socket nhưng client không nhận đủ, kiểm tra partial write, retransmission, peer receive window và việc server có giữ buffer output cho đến khi ghi hết không.

## 21. Những nhầm lẫn thường gặp

- **“interestOps là những event vừa xảy ra.”** Đây là những event ứng dụng muốn theo dõi; `readyOps` mới biểu diễn readiness được selector quan sát.
- **“OP_READ nghĩa là có thể đọc đủ một message.”** Có thể chỉ đọc được một phần header/payload; parser phải giữ phần còn lại.
- **“OP_WRITE nghĩa là toàn bộ response sẽ được ghi.”** `write()` có thể ghi một phần hoặc 0 byte.
- **“Nên luôn đăng ký OP_WRITE.”** Socket thường writable, làm event loop thức dậy liên tục; chỉ bật khi có output pending.
- **“selectedKeys tự được xóa sau khi xử lý.”** Ứng dụng phải remove key khỏi selected-key set khi duyệt.
- **“select() trả số byte sẵn sàng.”** Nó trả số key có tập `readyOps` được cập nhật trong lần selection đó.
- **“read() trả 0 là peer đã đóng.”** Với non-blocking channel, 0 nghĩa hiện không đọc được byte; `-1` mới là EOF.
- **“clear() giữ dữ liệu chưa parse.”** `clear()` bỏ trạng thái byte còn lại; dùng `compact()` để giữ phần chưa xử lý.
- **“Attachment tự thread-safe.”** Attachment là state do ứng dụng quản lý; cần quy định quyền sở hữu và đồng bộ.
- **“Worker thread có thể sửa key bất kỳ lúc nào.”** Nên gửi command về event loop và dùng `wakeup()` để cập nhật state có kiểm soát.

## 22. Ghi nhớ

`Selector` chờ readiness của nhiều non-blocking channel; `SelectionKey` lưu channel, `interestOps`, `readyOps` và attachment. `OP_ACCEPT` nhận connection mới, `OP_CONNECT` hoàn tất kết nối, `OP_READ` đọc byte và `OP_WRITE` gửi byte đang chờ. Readiness không bảo đảm thao tác hoàn tất toàn bộ dữ liệu: TCP read/write vẫn có thể partial, read có thể trả 0 hoặc -1, và buffer phải được giữ đúng trạng thái.

Event loop cần remove key khỏi selected-key set sau khi xử lý, kiểm tra key còn valid, cập nhật interest ops theo output queue và chỉ bật `OP_WRITE` khi còn dữ liệu. Dùng `flip()` để đọc, `compact()` để giữ byte chưa parse và tránh `clear()` khi còn dữ liệu. Giữ một thread sở hữu selector/key/channel, chuyển command từ worker qua queue và gọi `wakeup()` để đánh thức event loop. Cuối cùng, giới hạn buffer/queue và đặt backpressure để một peer chậm không làm cạn tài nguyên toàn server.
