# Partial read, partial write và trách nhiệm theo dõi trạng thái

## 1. Vì sao một lần đọc hoặc ghi chưa chắc đã xong?

Trong Java I/O, đặc biệt khi xây dựng server theo mô hình **Reactor** với `Selector` và `SocketChannel` ở chế độ non-blocking, thao tác đọc/ghi thường chỉ thực hiện **một phần** công việc đang mong muốn. Điều này đúng ngay cả khi hệ thống mạng hoàn toàn bình thường.

Ví dụ, ứng dụng cần gửi một frame có độ dài **12 byte** trên TCP. Một chuỗi kết quả có thể xảy ra:

```text
Ứng dụng có 12 byte cần gửi
  write(buffer) -> 5     còn 7 byte
  write(buffer) -> 0     chưa gửi thêm byte nào
  [socket sẵn sàng ghi ở thời điểm sau]
  write(buffer) -> 7     hết byte chờ ghi phía ứng dụng

Phía nhận, cùng 12 byte ấy có thể xuất hiện:
  read(buffer) -> 2
  read(buffer) -> 8
  read(buffer) -> 2
```

Số byte một lần `write()` phía gửi hoàn tất **không buộc** phải bằng số byte một lần `read()` phía nhận lấy được. TCP cung cấp một **dòng byte có thứ tự**, không giữ ranh giới của lời gọi gửi hay ranh giới bản tin. Hệ điều hành có thể chỉ cho phép ghi một phần vì vùng đệm gửi còn ít chỗ; bên nhận có thể đọc khi mới có một phần dữ liệu.

Trong học phần `RUNTIME_NETWORK_ENGINE_NETTY`, hiểu hai loại tiến độ này giúp thiết kế client/server bất đồng bộ, dùng `EventLoop` và `Channel` đúng cách, tổ chức pipeline/codec trên TCP, quản lý `ByteBuf` và backpressure, tránh làm nghẽn event loop. Kiến thức này cũng giúp hiểu tại sao Netty phải quản lý các hàng đợi dữ liệu ghi và decoder phải tích lũy dữ liệu chưa đủ.

**Mục tiêu của bài:** phân biệt partial read và partial write; hiểu kết quả trả về của Java NIO; xác định trạng thái cần lưu qua nhiều sự kiện; xử lý `OP_READ`/`OP_WRITE` trong Reactor; nhận biết Netty làm giúp phần nào và ứng dụng vẫn phải chịu trách nhiệm gì.

## 2. Bản chất của partial read

### 2.1. Một lần đọc nhận được gì?

`SocketChannel.read(ByteBuffer dst)` đọc một lượng byte từ socket vào phần còn trống của buffer và trả về một số nguyên:

| Giá trị trả về | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `n > 0` | Có đúng `n` byte được đặt vào buffer; vị trí `position` tăng tương ứng | Phân tích số byte đã nhận; giữ phần còn thiếu của frame |
| `n == 0` | Lần gọi này không chuyển thêm byte nào | Với non-blocking channel, dừng vòng đọc hiện tại và chờ sự kiện mới; **không suy ra EOF** |
| `n == -1` | Phía đối tác đã kết thúc luồng nhập của socket này (end-of-stream) | Thực hiện chính sách EOF/half-close, xử lý frame còn dở và dọn tài nguyên theo giao thức |

Kết quả đọc còn chịu giới hạn của `dst.remaining()`: nếu buffer chỉ còn chỗ cho 3 byte, một lần `read(dst)` không thể đặt vào đó 10 byte.

Giả sử giao thức quy định `[4 byte length][payload]`. Một lần đọc trả về đúng 2 byte đầu tiên của header. Việc trả kết quả này **không có nghĩa** bản tin dài 2 byte. Ứng dụng phải giữ 2 byte và chờ nhận đủ 4 byte header, rồi tiếp tục nhận đúng số byte payload.

### 2.2. Partial read có hai cấp độ

- **Cấp socket/buffer:** một lần `read` không lấp đầy `ByteBuffer` mong muốn. Bộ nhớ đệm còn thiếu byte, dù có thể socket vẫn đang hoạt động tốt.
- **Cấp giao thức:** dữ liệu đã đọc có thể chứa chưa trọn một frame, đúng một frame, hoặc nhiều frame cộng thêm đầu frame kế tiếp.

Ví dụ `read() -> 50` không nói được có bao nhiêu message. Nếu ba message có độ dài 10, 20 và 20 byte, 50 byte có thể tạo đúng ba message; nếu message tiếp theo dài 100 byte, 50 byte chỉ là phần đầu.

**Nguyên tắc:** chỉ xử lý nghiệp vụ khi một frame được xác định là hoàn chỉnh theo **quy tắc framing**. Không sử dụng số lần `read()` hay thời điểm `channelReadComplete` làm dấu kết thúc thông điệp.

### 2.3. ByteBuffer: vị trí đọc/ghi phải được chuyển đúng

`ByteBuffer` sử dụng ba thuộc tính quan trọng: `capacity` (dung lượng), `limit` (giới hạn vùng được thao tác) và `position` (vị trí hiện tại). Vòng xử lý NIO điển hình:

```java
int n = channel.read(buffer); // Ghi byte nhận vào vùng từ position tới limit
if (n > 0) {
    buffer.flip();             // Chuyển sang chế độ đọc byte vừa nhận
    parseAvailableBytes(buffer);
    buffer.compact();          // Giữ byte chưa tiêu thụ, chuẩn bị nhận tiếp
} else if (n == -1) {
    handleEndOfStream(channel);
}
// n == 0: để Reactor chờ sự kiện đọc tiếp theo.
```

Đây là **khung minh họa**, phụ thuộc cách `parseAvailableBytes` quản lý phần chưa đủ:

- `flip()` đặt `limit` tại vị trí vừa ghi và đưa `position` về 0.
- Parser chỉ được tiêu thụ những byte thuộc message hoàn chỉnh; khi thiếu byte, phải giữ lại phần chưa hoàn chỉnh hoặc lưu trạng thái tương đương.
- `compact()` dồn byte chưa đọc về đầu buffer, đưa buffer về chế độ ghi mà **không xóa phần byte còn thiếu**.
- Gọi `clear()` ngay sau khi parse chưa xong sẽ làm mất dữ liệu còn dở. Không `flip()`/`compact()` đúng cách cũng dễ gây đọc rác hoặc bỏ qua byte.

Với frame có thể lớn hơn kích thước buffer cố định, ứng dụng cần bộ tích lũy hoặc state machine; không thể dựa vào một `ByteBuffer.allocate(1024)` để chứa mọi frame tùy ý.

## 3. Bản chất của partial write

### 3.1. Một lần ghi có thể chuyển ít hơn số byte cần gửi

Đối với `SocketChannel.write(ByteBuffer src)`, số byte trả về cho biết **bao nhiêu byte đã được channel chấp nhận trong lần ghi đó**:

| Kết quả | Diễn giải | Trạng thái cần làm |
| --- | --- | --- |
| `n > 0` nhưng `src.hasRemaining() == true` | Mới ghi được một phần buffer | **Giữ lại đúng buffer và vị trí của nó**, chờ ghi tiếp |
| `n == 0` | Chưa thể ghi thêm trong lần này, thường do không sẵn chỗ ở đường gửi non-blocking | Giữ dữ liệu pending; đăng ký quan tâm `OP_WRITE` rồi trả quyền cho Reactor |
| `src.hasRemaining() == false` | Mọi byte trong buffer này đã đi qua lời gọi ghi | Lấy buffer tiếp theo trong queue nếu có |
| Phát sinh lỗi I/O | Kết nối hoặc tài nguyên gặp lỗi | Hủy/hoàn tất thao tác pending theo chính sách, đóng hoặc báo lỗi |

Sau khi `channel.write(buffer)` ghi thành công một phần, `ByteBuffer.position()` **đã tiến lên**. Lần sau gọi lại với **cùng buffer** sẽ tiếp tục ở byte còn thiếu. Nếu ứng dụng tạo lại buffer từ đầu cho mỗi lần gọi, dữ liệu có thể bị gửi lặp. Nếu vội bỏ buffer khi `write()` trả về số dương nhưng chưa hết, dữ liệu bị mất.

Ví dụ cụ thể:

```text
ByteBuffer chứa ABCDEFGHI
position = 0, limit = 9

write -> 4
position = 4, remaining = 5
Các byte còn phải ghi: EFGHI

write -> 0
position = 4, remaining = 5
Không được bỏ buffer, không tạo lại "ABCDEFGHI".

write -> 5
position = 9, remaining = 0
Có thể bỏ buffer khỏi hàng đợi ghi.
```

**Ghi xong phía local** chưa phải bằng chứng phía client đã giải mã hoặc xử lý dữ liệu. TCP có send buffer ở kernel, dữ liệu còn phải đi qua mạng. Nếu nghiệp vụ cần xác nhận, hãy định nghĩa ACK tại tầng ứng dụng.

### 3.2. Vì sao không nên ghi trong vòng lặp vô hạn?

Mã như sau là một lỗi thường gặp trong non-blocking mode:

```java
// CÁCH LÀM SAI: có thể quay vòng CPU nếu write() luôn trả về 0.
while (buffer.hasRemaining()) {
    socketChannel.write(buffer);
}
```

Nếu socket đang không chấp nhận thêm byte, `write()` có thể trả về 0 liên tục. Vòng lặp sẽ đốt CPU và chặn xử lý I/O của các kết nối khác trên cùng Reactor.

Cách đúng là **lưu tiến độ rồi trả quyền điều khiển**: queue giữ buffer còn byte, Selector được cấu hình theo dõi khả năng ghi, và handler tiếp tục khi sự kiện phù hợp xuất hiện.

## 4. Reactor quản lý tiến độ bằng state machine

Mô hình Reactor thường dùng một `Selector` theo dõi nhiều `SelectableChannel`. Khi một channel báo sẵn sàng đọc, Reactor gọi handler tương ứng. Khi có dữ liệu cần gửi và socket sẵn sàng ghi, Reactor gọi handler ghi.

```mermaid
flowchart TB
    S["Selector.select()"]
    E{"Selected key"}
    R["OP_READ<br/>đọc byte sẵn có"]
    RA{"Frame đã đủ?"}
    B["Giữ parser state<br/>chờ OP_READ tiếp"]
    H["Xử lý frame hoàn chỉnh<br/>tạo response"]
    Q["Đưa ByteBuffer response<br/>vào outbound queue"]
    W["Bật OP_WRITE<br/>khi có byte pending"]
    WR["OP_WRITE: ghi buffer đầu queue"]
    WW{"Còn byte pending?"}
    K["Giữ position/queue<br/>chờ OP_WRITE tiếp"]
    X["Tắt OP_WRITE khi queue rỗng"]
    S --> E
    E -->|readable| R
    R --> RA
    RA -->|chưa đủ| B
    RA -->|đủ| H
    H --> Q
    Q --> W
    E -->|writable| WR
    WR --> WW
    WW -->|có| K
    WW -->|hết| X
    B --> S
    W --> S
    K --> S
    X --> S
```

Một channel duy trì **trạng thái qua nhiều lần callback**. Không thể đặt toàn bộ state trong biến cục bộ của một lần xử lý `isReadable()` rồi kỳ vọng nó còn ở lần gọi tiếp theo.

### Bảng trạng thái của một kết nối

| Trạng thái cần giữ | Ý nghĩa | Khi thay đổi |
| --- | --- | --- |
| `headerBuffer` / chỉ số đọc header | Đã nhận bao nhiêu byte phần đầu frame | Mỗi lần đọc một phần header |
| `payloadBuffer` / số byte payload còn thiếu | Đang nhận message nào, đã có bao nhiêu byte | Sau khi đủ header và khi nhận payload |
| `outboundQueue` | Các buffer có byte chưa được channel ghi hết | Khi sinh response, ghi một phần hoặc ghi hết |
| `ByteBuffer.position()/limit()` | Địa chỉ byte tiếp theo của thao tác đọc/ghi | Theo kết quả `read/write` và thao tác `flip/compact` |
| `SelectionKey.interestOps()` | Reactor quan tâm đọc/ghi ở thời điểm nào | Khi queue ghi chuyển giữa rỗng và có dữ liệu |
| Trạng thái đóng, EOF, timeout | Kết nối còn hợp lệ, có message dở hay không | Khi đối tác đóng, lỗi I/O, hết hạn hoặc chủ động đóng |

Trạng thái có thể được gắn vào `SelectionKey.attach(connectionState)`, hoặc vào cấu trúc quản lý kết nối khác. Trên mô hình single-thread Reactor, handler đọc và handler ghi cùng một channel thường chạy tuần tự trên **một luồng selector**; nếu đưa state sang thread pool khác, cần đảm bảo đồng bộ hóa và thực hiện thay đổi `interestOps`/queue an toàn.

## 5. Đúng cách với OP_READ và OP_WRITE

### 5.1. `OP_READ`: một sự kiện không bảo đảm một message

Một `SelectionKey` có `isReadable() == true` báo channel có khả năng đọc hoặc có điều kiện cần xử lý, không báo một frame ứng dụng đã hoàn chỉnh. Handler nên đọc các byte hiện có và đưa chúng vào parser trạng thái. Nếu `read()` trả về 0, hoặc đã xử lý đủ lượng công việc cho lượt đó, hãy trả quyền cho Reactor.

### 5.2. `OP_WRITE`: chỉ đăng ký khi thật sự còn pending data

Khả năng ghi của TCP socket thường sẵn có trong phần lớn thời gian. Nếu luôn giữ `SelectionKey.OP_WRITE` trong tập sự kiện quan tâm dù queue ghi rỗng, `Selector.select()` có thể thức dậy liên tục và gây vòng lặp CPU vô ích.

Quy tắc quản lý đúng:

1. Ban đầu chủ yếu quan tâm `OP_READ`; không cần `OP_WRITE` khi không có dữ liệu chờ gửi.
2. Khi thêm một buffer vào queue ghi, bật `OP_WRITE` để có cơ hội hoàn thành thao tác gửi.
3. Trong `isWritable()`, ghi từ buffer **đầu queue**, giữ `position` sau partial write.
4. Nếu còn byte pending thì giữ quan tâm `OP_WRITE`; nếu queue rỗng thì xóa `OP_WRITE` khỏi interest set.
5. Nếu một callback xử lý quá nhiều dữ liệu, giới hạn số thao tác để các channel khác có cơ hội chạy.

**Chú ý:** `OP_WRITE` là thông báo sẵn sàng, không phải thông báo “toàn bộ hàng đợi của ứng dụng đã gửi xong”. Handler vẫn phải kiểm tra kết quả `write()`.

## 6. Ví dụ Java NIO: một state cho cả đọc và ghi

Ví dụ dưới đây minh họa lõi xử lý I/O của một Reactor dùng `Selector`. Giao thức là TCP có frame `[4 byte length big-endian][payload]`, không cho payload rỗng và giới hạn payload tối đa 4096 byte. Server trả lại payload dưới dạng frame cùng định dạng.

**Ý tưởng:** nhận header từng phần, nhận payload từng phần, chỉ phát response khi đủ frame; giữ queue chứa các `ByteBuffer` chờ ghi cho tới khi buffer nào cũng hết byte.

```java
import java.io.IOException;
import java.net.SocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.SocketChannel;
import java.util.ArrayDeque;
import java.util.Deque;

public final class FramedNioHandler {
    private static final int MAX_PAYLOAD = 4096;
    private static final int MAX_PENDING_RESPONSES = 64;
    private static final int MAX_FRAMES_PER_READ_EVENT = 64;
    private static final int MAX_BUFFERS_PER_WRITE_EVENT = 64;

    static final class ConnectionState {
        final ByteBuffer header = ByteBuffer.allocate(4);
        ByteBuffer payload; // null nghĩa là đang nhận header.
        final Deque<ByteBuffer> pendingWrites = new ArrayDeque<>();
    }

    // Sau khi accept: đảm bảo channel non-blocking, gắn state theo kết nối.
    public static void registerClient(
            SocketChannel client, Selector selector) throws IOException {
        client.configureBlocking(false);
        client.register(
            selector,
            SelectionKey.OP_READ,
            new ConnectionState()
        );
    }

    // Chỉ gọi khi key.isReadable(), trong luồng Reactor quản lý key.
    public static void onReadable(SelectionKey key) throws IOException {
        SocketChannel ch = (SocketChannel) key.channel();
        ConnectionState state = (ConnectionState) key.attachment();
        int frames = 0;

        while (frames < MAX_FRAMES_PER_READ_EVENT) {
            ByteBuffer target =
                state.payload == null ? state.header : state.payload;

            int n = ch.read(target);

            if (n == -1) {
                // Ví dụ này đóng cả kết nối khi nhận EOF.
                close(key);
                return;
            }
            if (n == 0) {
                // Hết dữ liệu hiện có; chờ OP_READ tương lai.
                return;
            }
            if (target.hasRemaining()) {
                continue; // Còn thiếu header hoặc payload.
            }

            if (state.payload == null) {
                state.header.flip();
                int payloadLength = state.header.getInt();
                state.header.clear();

                if (payloadLength <= 0 || payloadLength > MAX_PAYLOAD) {
                    close(key); // Từ chối frame không hợp lệ.
                    return;
                }

                state.payload = ByteBuffer.allocate(payloadLength);
                continue;
            }

            // Đã nhận trọn payload, có thể xử lý frame.
            state.payload.flip();
            int length = state.payload.remaining();
            ByteBuffer response = ByteBuffer.allocate(4 + length);
            response.putInt(length);
            response.put(state.payload);
            response.flip();
            state.payload = null; // Bắt đầu nhận header tiếp theo.

            if (state.pendingWrites.size() >= MAX_PENDING_RESPONSES) {
                close(key); // Chính sách minh họa: đóng client quá tải.
                return;
            }
            state.pendingWrites.addLast(response);
            key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
            frames++;
        }
        // Giới hạn số frame mỗi lượt để tránh một client chiếm hết Reactor.
    }

    // Chỉ gọi khi key.isWritable(), trong cùng luồng Reactor.
    public static void onWritable(SelectionKey key) throws IOException {
        SocketChannel ch = (SocketChannel) key.channel();
        ConnectionState state = (ConnectionState) key.attachment();
        int completedBuffers = 0;

        while (!state.pendingWrites.isEmpty()
                && completedBuffers < MAX_BUFFERS_PER_WRITE_EVENT) {
            ByteBuffer head = state.pendingWrites.peekFirst();
            ch.write(head); // Có thể chỉ ghi một phần hoặc trả về 0.

            if (head.hasRemaining()) {
                break; // Giữ ByteBuffer.position() cho lượt sau.
            }

            state.pendingWrites.removeFirst();
            completedBuffers++;
        }

        if (state.pendingWrites.isEmpty()) {
            // Không để OP_WRITE bật liên tục khi không có dữ liệu chờ.
            key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
        }
    }

    public static void close(SelectionKey key) throws IOException {
        key.cancel();
        key.channel().close();
    }

    private FramedNioHandler() { }
}
```

Các hàm này là **thành phần của Reactor**, chưa phải chương trình server có vòng `accept/select` hoàn chỉnh. Một Reactor có thể tích hợp như sau:

```java
selector.select();
for (SelectionKey key : selector.selectedKeys()) {
    if (!key.isValid()) continue;
    // Mã định tuyến sự kiện rút gọn; production cần xử lý ngoại lệ,
    // đóng key lỗi và loại key đã xử lý khỏi selected-key set.
    if (key.isReadable()) {
        FramedNioHandler.onReadable(key);
    }
    if (key.isValid() && key.isWritable()) {
        FramedNioHandler.onWritable(key);
    }
}
// Trong vòng lặp thực tế, dùng Iterator.remove() khi duyệt
// selectedKeys, và xử lý OP_ACCEPT trên server channel.
```

Cần hiểu rõ phạm vi của ví dụ:

- `ConnectionState` là trạng thái **riêng cho từng socket**, không dùng chung giữa nhiều client.
- `header` và `payload` giữ `position` khi đọc thiếu, nên lần `read()` sau tiếp tục chính xác vị trí còn thiếu.
- `pendingWrites` giữ các buffer response và vị trí ghi. Partial write không làm mất hay gửi lại byte đã ghi.
- `MAX_PENDING_RESPONSES` là chính sách giới hạn hàng đợi tối thiểu, tránh giữ vô hạn response; ứng dụng thật nên tính thêm **số byte pending**, quota bộ nhớ và cách phản hồi quá tải.
- `MAX_FRAMES_PER_READ_EVENT` và `MAX_BUFFERS_PER_WRITE_EVENT` giúp hạn chế lượng công việc ở một callback. Cần điều chỉnh theo tải thực tế và bảo đảm Reactor tiếp tục xử lý sự kiện khi còn việc.
- Mẫu trên đóng kết nối khi `read() == -1` và **không cố gửi nốt các response còn pending**. Nếu giao thức yêu cầu hỗ trợ TCP half-close hoặc drain queue trước khi đóng, phải thiết kế trạng thái đóng phù hợp.
- Đăng ký `interestOps` được giả định diễn ra trong **chính luồng Selector**. Nếu thread khác thêm dữ liệu vào queue, cần cơ chế giao việc an toàn cho luồng Reactor, `selector.wakeup()` khi thích hợp và quản lý đồng thời rõ ràng.

### Phần nào dễ sai trong ví dụ?

Sai lầm lớn nhất thường là xóa `state.payload` khi chưa đủ dữ liệu, gọi `ByteBuffer.clear()` lên buffer đang ghi dở, hoặc bật `OP_WRITE` vô hạn. Nếu có các lỗi này, khi tải nhẹ hệ thống có thể vẫn hoạt động; khi có nhiều client, lượng byte đọc/ghi không đều khiến mất dữ liệu hoặc CPU tăng đột biến.

## 7. Netty quản lý partial read và partial write ra sao?

Java NIO yêu cầu lập trình viên tổ chức trực tiếp vòng `Selector`, tiến độ buffer và danh sách pending writes. Netty trừu tượng hóa phần lớn việc đó thành `Channel`, `EventLoop` và `ChannelPipeline`.

| Vấn đề | Với Java NIO thuần | Với Netty |
| --- | --- | --- |
| Theo dõi sẵn sàng I/O | Tự quản lý `Selector` và `SelectionKey` | `EventLoop`/transport quản lý đăng ký và dispatch |
| Dữ liệu vào chưa đủ frame | Tự giữ buffer và trạng thái parser | `ByteToMessageDecoder` và các framing decoder tích lũy byte |
| Dữ liệu vào có nhiều frame | Tự lặp parser trên byte có sẵn | Decoder có thể phát nhiều message qua pipeline |
| Ghi không hết | Tự giữ `ByteBuffer` và bật/tắt `OP_WRITE` | Netty quản lý pending outbound buffer và cơ chế hoàn tất ghi |
| Quan sát ghi thành công/thất bại | Tự theo dõi queue và ngoại lệ I/O | `ChannelFuture`/`ChannelPromise` và listener |
| Phía nhận chậm | Tự giới hạn queue và tốc độ tạo dữ liệu | `isWritable()`, write buffer watermarks và điều tiết ở tầng ứng dụng |
| Sở hữu vùng nhớ | ByteBuffer/GC và native memory tùy kiểu | `ByteBuf`, allocator, reference counting theo quyền sở hữu |

**Lưu ý quan trọng:** Netty xử lý partial writes ở tầng transport nhưng **không tự áp đặt giới hạn nghiệp vụ**. Nếu ứng dụng cứ tạo response nhanh hơn khả năng bên nhận, hàng đợi vẫn có thể tăng; cần có chiến lược backpressure.

### 7.1. Netty inbound: decoder là state machine

Ví dụ giao thức frame có 4 byte length và payload:

```java
pipeline.addLast(
    new LengthFieldBasedFrameDecoder(
        4100, // Max frame: 4 byte header + tối đa 4096 byte payload.
        0,    // Offset của trường length.
        4,    // Kích thước trường length.
        0,    // Length là độ dài payload.
        4     // Bỏ 4 byte header ở đầu frame chuyển lên handler.
    ),
    new BusinessHandler()
);
```

Nếu header tới thành hai lần đọc `2 + 2` byte, decoder giữ phần đầu. Nếu payload 100 byte tới thành `30 + 70` byte, decoder chờ đủ 100 byte rồi mới phát frame. Nếu một lượt đọc chứa hai frame, decoder có thể phát cả hai. `BusinessHandler` nhận **đơn vị message đã hoàn chỉnh** theo giao thức, chứ không nhận “mỗi lần đọc là một message”.

Khi tự viết `ByteToMessageDecoder`, phải đảm bảo đọc thiếu thì giữ đủ trạng thái, không ăn mất header, kiểm tra độ dài và không giữ buffer vô hạn. Decoder có trạng thái tích lũy thường là **mỗi channel một instance**, không đánh dấu dùng chung tuỳ tiện.

### 7.2. Netty outbound: ghi là lời hứa hoàn tất trong tương lai

Ví dụ server nhận một payload rồi echo lại theo cùng định dạng. `LengthFieldPrepender` tự thêm trường length vào dữ liệu outbound:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.LengthFieldPrepender;

public final class EchoFrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        // Inbound handler này tự release 'frame' khi callback kết thúc.
        // Cần giữ một reference cho response bất đồng bộ.
        ByteBuf response = frame.retainedDuplicate();

        ChannelFuture writeFuture = ctx.writeAndFlush(response);
        writeFuture.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}

// Khi lắp pipeline, LengthFieldPrepender đứng TRƯỚC EchoFrameHandler:
// pipeline.addLast(
//     new LengthFieldBasedFrameDecoder(4100, 0, 4, 0, 4),
//     new LengthFieldPrepender(4),
//     new EchoFrameHandler()
// );
```

Trong ví dụ này, handler không phải tự gọi `SocketChannel.write()` nhiều lần hoặc tự bật `OP_WRITE`. Netty giữ và ghi tiếp những byte chưa đi hết trong pending outbound buffer cho đến khi lời ghi hoàn tất hoặc thất bại. `ChannelFuture` cho phép theo dõi kết quả **ở phía channel local**.

Việc dùng `retainedDuplicate()` là có chủ đích: `SimpleChannelInboundHandler<ByteBuf>` giải phóng message inbound sau callback. Response được retain để tiếp tục tồn tại trong lúc Netty ghi và sẽ được giải phóng khi hoàn tất theo quy ước ownership của đường outbound.

**Phân biệt:**
- `write(msg)` ghi dữ liệu vào đường outbound nhưng chưa yêu cầu đẩy ngay nếu chưa `flush()`.
- `writeAndFlush(msg)` vừa gửi sự kiện ghi vừa yêu cầu flush.
- Cả hai hoạt động theo mô hình bất đồng bộ; `ChannelFuture` **không phải** biên nhận rằng ứng dụng phía nhận đã xử lý dữ liệu.
- Không gọi `future.sync()` hoặc `future.await()` ngay trong callback của event loop, vì có thể làm nghẽn hoặc gây deadlock.

## 8. Backpressure: quản lý lượng dữ liệu chưa gửi

Partial write không chỉ liên quan đến tính đúng đắn từng byte. Nó còn chỉ ra một tình huống vận hành: **client đọc chậm hơn tốc độ server tạo dữ liệu**.

```text
Nguồn tạo response -> Queue ứng dụng -> Pending outbound buffer Netty
                                                 |
                                         isWritable / watermarks
                                                 |
                                            Socket send buffer
                                                 |
                                             Mạng / client
```

Nếu không kiểm soát, byte pending có thể tăng dù code luôn gọi `writeAndFlush()` thành công về mặt lập lịch.

Netty cung cấp `Channel.isWritable()` và sự kiện `channelWritabilityChanged()`. Tín hiệu writability chịu ảnh hưởng của các ngưỡng ghi chờ trong Netty (và có thể chịu thêm cấu hình phù hợp). Một chính sách ứng dụng thường là:

1. Khi `isWritable() == false`, **tạm dừng tạo thêm phản hồi**, hoặc đưa vào queue giới hạn với chính sách từ chối/quá tải rõ ràng.
2. Khi có `channelWritabilityChanged()` và channel writable trở lại, tiếp tục sản xuất theo nhịp có kiểm soát.
3. Đặt giới hạn về số message, số byte pending, thời gian tồn tại queue và số kết nối; không chỉ dựa trên một ngưỡng watermark.
4. Với nguồn dữ liệu inbound tạo áp lực xuống downstream, có thể cân nhắc cơ chế điều khiển đọc như `AUTO_READ`, nhưng phải đánh giá tác động đến protocol và buffer phía kernel.

Ví dụ cấu hình:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Khi byte ghi chờ vượt mốc cao, `isWritable()` có thể trở thành false; khi giảm xuống dưới mốc thấp, nó có thể trở lại true. **Watermark không tự làm nguồn nghiệp vụ dừng phát dữ liệu.** Đó là trách nhiệm của application handler hoặc hệ thống sản xuất dữ liệu.

**Đừng nhầm** Netty outbound buffer với `SO_SNDBUF` của kernel TCP socket. Một tầng chứa byte phía thư viện, tầng kia do kernel quản lý; không có một con số duy nhất mô tả mọi byte đang chờ trên toàn tuyến.

## 9. EOF, timeout và trạng thái đóng

Partial read/write dễ dẫn tới các trạng thái biên cần chủ động thiết kế:

| Tình huống | Điều cần quyết định |
| --- | --- |
| EOF khi đang đọc dở header | Giao thức có cho phép frame thiếu không? Thường phải báo lỗi frame không hoàn chỉnh và đóng |
| EOF khi payload mới đủ một phần | Có cần log số byte thiếu? Dọn tài nguyên và không gọi nghiệp vụ với frame sai |
| Đối tác half-close luồng gửi nhưng vẫn nhận phản hồi | Có cần hỗ trợ drain response và half-close không, hay đóng toàn bộ socket? |
| Đang ghi dở thì xảy ra lỗi | Báo thất bại cho request liên quan; xử lý retry/idempotency ở tầng nghiệp vụ |
| Gửi frame quá lớn / length không hợp lệ | Từ chối sớm, không cấp phát dựa trên length không được kiểm tra |
| Client gửi từng byte rất chậm | Áp dụng frame-read timeout, giới hạn bộ nhớ và chính sách ngắt kết nối |
| Đóng channel khi còn pending writes | Xác định có cần flush/drain trước khi đóng; không mặc định dữ liệu chắc chắn đã được giao |

TCP cho phép **half-close** tại mức giao thức: phía gửi có thể đóng chiều gửi mà vẫn nhận dữ liệu. Java NIO có API cho các hướng đóng tương ứng; Netty cần lựa chọn cấu hình và handler phù hợp nếu muốn hỗ trợ hành vi này. Trong các server đơn giản, chính sách đóng toàn bộ socket khi nhận EOF là một lựa chọn thực dụng; cần ghi rõ tác động với response đang chờ.

## 10. Ảnh hưởng của TLS, UDP và thread model

### TCP với TLS

Khi bật TLS qua `SslHandler`, ciphertext nhận từ socket có thể đến thành nhiều phần; TLS engine phải lắp đủ TLS record mới giải mã được. Nhưng **TLS record không phải message ứng dụng**. Sau khi giải mã, tầng framing TCP vẫn cần xác định message nghiệp vụ.

Tương tự, một lần ghi ứng dụng có thể được TLS engine mã hóa thành các record khác nhau; cuối cùng Netty/socket vẫn phải xử lý partial writes nếu có. Không thể coi ranh giới giữa các `writeAndFlush()` là ranh giới byte server nhận được.

### UDP

UDP giữ ranh giới datagram, nên không có cùng loại partial read trên **byte stream** như TCP. Tuy nhiên, `DatagramPacket` có giới hạn kích thước; datagram có thể mất, trùng, sai thứ tự, hoặc bị cắt khi receiving buffer/API không đủ chỗ tùy hệ điều hành. Nghiệp vụ dùng UDP phải xử lý các ràng buộc đó theo thiết kế protocol.

### Event loop và thread pool

Một event loop có thể điều phối nhiều channel. Vì vậy, mã ứng dụng không được chờ vòng lặp `read/write` đến khi “đủ byte” trong callback, cũng không được dùng `Thread.sleep()` hay I/O blocking để đợi kết quả gửi.

Nếu cần truy vấn database đồng bộ, xử lý nặng CPU hoặc gọi dịch vụ chậm, hãy chuyển sang executor phù hợp hoặc cơ chế bất đồng bộ; điều phối kết quả về pipeline đúng cách. Như vậy, khi một kết nối chờ phần còn lại của frame hoặc chờ socket sẵn sàng ghi, các kết nối khác vẫn có cơ hội tiến triển.

## 11. Kiểm thử tiến độ và các trạng thái biên

Khi kiểm thử, nên **cố ý** đưa hệ thống vào tình huống partial read/write. Trên loopback, `write()` thường chuyển hết byte rất nhanh, nên chỉ chạy thử thủ công có thể không bộc lộ lỗi.

### Bảng kiểm thử

| Đầu vào/tình huống | Kết quả mong muốn |
| --- | --- |
| Header 4 byte đến qua hai lượt `1 + 3` | Chưa phát message ở lượt đầu; sau đủ header mới chờ/đọc payload |
| Payload 100 byte đến qua `10 + 20 + 70` | Chỉ phát một message sau khi đủ 100 byte |
| Hai frame trong cùng một lượt read | Phát hai message theo đúng thứ tự |
| Frame hoàn chỉnh + header dở của frame tiếp theo | Phát frame đầu; giữ header dở |
| Writer trả về 5 rồi 0 rồi 7 với buffer 12 byte | Gửi đúng 12 byte, không bỏ sót hay lặp |
| Writer gửi xong một buffer rồi còn buffer thứ hai | Gửi theo thứ tự queue và giữ `OP_WRITE` nếu còn pending |
| Queue rỗng nhưng `OP_WRITE` vẫn bật | Bài kiểm thử/giám sát phải phát hiện vòng lặp wakeup quá mức |
| Read trả về 0 | Không đóng kết nối; không đánh dấu frame hoàn chỉnh |
| Read trả về -1 giữa payload | Xử lý EOF theo chính sách; không phát frame thiếu |
| Client không nhận phản hồi | Pending byte/queue không vượt quota hoặc bị điều tiết đúng chính sách |

### Ví dụ kiểm thử decoder Netty với EmbeddedChannel

`EmbeddedChannel` đưa byte vào pipeline trực tiếp, không cần socket. Kiểm thử dưới đây tách header và payload của một frame theo hai lần gọi `writeInbound()`.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PartialReadDecoderTest {
    @Test
    void waitsForCompleteFrame() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(4100, 0, 4, 0, 4)
        );

        try {
            // Header "length = 3" mới có 2 byte.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0})
            ));
            // Header đã đủ và payload mới có byte 'c'.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 3, 0x63})
            ));
            // Hoàn tất payload "cat".
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0x61, 0x74})
            ));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals("cat", frame.toString(StandardCharsets.UTF_8));
                assertNull(channel.readInbound());
            } finally {
                if (frame != null) frame.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test này xác minh hành vi **partial read + framing**; `EmbeddedChannel` không tạo kernel send buffer hay ép `SocketChannel.write()` trả về 0. Để xác minh partial write của một Reactor NIO tự viết, nên **tách một lớp writer có thể giả lập kết quả ghi** (5, 0, 7 byte) hoặc dùng socket tích hợp cùng các giới hạn queue; kiểm tra chính xác vị trí ByteBuffer, số byte gửi và trạng thái `OP_WRITE` sau mỗi lần.

Với Netty, cần kiểm tra thêm `ChannelFuture` thành công/thất bại, đóng channel khi đang pending, `ByteBuf` retain/release và hành vi ứng dụng khi `isWritable()` đổi trạng thái. Vẫn cần kiểm thử tích hợp qua TCP thật và đo độ trễ event loop khi có tải.

## 12. Các lỗi thực tế và cách chẩn đoán

**Lỗi 1: Gửi thiếu dữ liệu.** Ứng dụng bỏ `ByteBuffer` ngay sau khi `write()` trả về một số dương. Hãy kiểm tra `remaining()` sau ghi, lưu buffer trong queue và tiếp tục đến khi hết.

**Lỗi 2: Gửi dữ liệu lặp.** Ứng dụng tạo lại cùng `ByteBuffer.wrap(payload)` sau mỗi lần partial write. Hãy giữ `position` đã tiến lên hoặc một offset tương đương.

**Lỗi 3: Mất phần đầu frame.** Parser đọc header nhưng khi payload chưa đủ lại `clear()` buffer mà không lưu state. Hãy dùng parser state machine hoặc framing decoder chuẩn.

**Lỗi 4: CPU tăng, rất ít throughput.** Handler giữ `OP_WRITE` dù queue rỗng hoặc gọi `write()` liên tục khi trả về 0. Hãy tắt `OP_WRITE` khi hết pending và chờ tín hiệu readiness.

**Lỗi 5: OutOfMemory khi client chậm.** Message được sinh nhanh hơn khả năng ghi, `pendingWrites` hoặc Netty outbound queue tăng không giới hạn. Hãy giới hạn số byte/message, áp dụng backpressure và chính sách đóng/từ chối.

**Lỗi 6: Handler Netty gặp `IllegalReferenceCountException`.** Ứng dụng giữ `ByteBuf` sau khi handler đã release mà không retain, hoặc release quá sớm. Hãy xác định rõ ownership của inbound và outbound buffer, cân bằng `retain()/release()`.

**Lỗi 7: `ChannelFuture` ghi thành công nhưng nghiệp vụ vẫn thất bại.** Success của lời ghi local không đồng nghĩa đã xử lý bên kia. Nếu cần, bổ sung request ID, ACK ứng dụng, timeout và retry idempotent.

Khi điều tra, log theo connection ID, số byte còn thiếu của frame, `ByteBuffer.position()/remaining()` hoặc `ByteBuf.readerIndex()/readableBytes()`, số byte outbound pending, trạng thái `isWritable()` và thời gian handler chiếm event loop. Tránh log payload nhạy cảm không cần thiết.

## 13. Bài tập tư duy và thực hành

1. Một frame có 4 byte length và 500 byte payload. Lần đọc đầu có 3 byte, lần hai có 40 byte, lần ba có 461 byte. Decoder cần giữ trạng thái gì sau từng lần và khi nào được xử lý nghiệp vụ?
2. `ByteBuffer` có `position=4`, `limit=12`. `write()` trả về 3 rồi 0. Position/remaining sau mỗi lần là bao nhiêu? Có được loại buffer khỏi queue chưa?
3. Vì sao `SelectionKey.isWritable()` thường có thể là true khi ứng dụng không có dữ liệu cần ghi? Tại sao luôn bật `OP_WRITE` gây tốn CPU?
4. Một kết nối bị EOF khi hàng đợi ghi còn hai response. Hãy đề xuất chính sách cho server chat và cho một RPC server yêu cầu response hoàn chỉnh.
5. Với Netty, khác biệt giữa `ctx.write(msg)`, `ctx.flush()`, `ctx.writeAndFlush(msg)` và `ChannelFuture` là gì? Các lệnh nào chỉ xử lý local I/O?
6. Vì sao `ByteToMessageDecoder` có thể cần giữ dữ liệu từ nhiều `channelRead()`, còn outbound transport của Netty cần giữ byte từ nhiều lần partial write?
7. Giả sử `isWritable()` chuyển sang false do pending writes lớn; nếu producer vẫn sinh 10.000 message/giây thì hệ thống có thể gặp vấn đề gì và nên giới hạn ở tầng nào?

**Bài thực hành:** cài một Reactor NIO có `ConnectionState` như ví dụ, tự tạo một interface writer để điều khiển các lần ghi giả lập `5 → 0 → 7`, rồi kiểm tra dữ liệu đầu ra byte-for-byte và số lần bật/tắt `OP_WRITE`. Trong Netty, tạo `EmbeddedChannel` có decoder length-prefix và handler echo, gửi frame qua nhiều phần; thêm kiểm thử vượt giới hạn frame và rò rỉ `ByteBuf`.

## 14. Ghi nhớ

**Partial read** yêu cầu giữ tiến độ giải mã qua nhiều lần nhận byte; **partial write** yêu cầu giữ tiến độ gửi qua nhiều lần socket chấp nhận byte. Trong Java NIO, ứng dụng tự quản lý buffer, per-connection state, pending write queue và `OP_WRITE`. Trong Netty, `EventLoop`, decoder, `ChannelOutboundBuffer` và `ChannelFuture` giảm công việc tầng thấp, nhưng ứng dụng vẫn chịu trách nhiệm về framing, giới hạn hàng đợi, ownership của `ByteBuf`, backpressure, timeout và tính đúng đắn của nghiệp vụ. Bất kỳ lúc nào chưa thể tiếp tục I/O, hãy **lưu trạng thái và trả quyền điều khiển cho Reactor**, thay vì chặn event loop để chờ.
