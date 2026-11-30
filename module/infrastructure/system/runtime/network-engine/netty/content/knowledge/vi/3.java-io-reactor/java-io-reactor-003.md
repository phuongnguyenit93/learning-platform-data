# Read, write, accept và connect trong vòng lặp chọn sự kiện

> **Chương:** Java I/O và Reactor  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY`

Khi xây dựng client/server bất đồng bộ với Netty, ta thường viết `channelRead(...)`, `connect(...)` hoặc `writeAndFlush(...)` mà ít nhìn thấy các thao tác I/O của Java bên dưới. Để hiểu vì sao **một EventLoop có thể phục vụ nhiều Channel**, cần nắm bốn nhóm sự kiện cốt lõi của `java.nio.channels.Selector`: **accept, connect, read, write**.

Trong Java NIO, chúng lần lượt tương ứng với `SelectionKey.OP_ACCEPT`, `OP_CONNECT`, `OP_READ` và `OP_WRITE`. Selector thông báo **readiness** (kênh có vẻ sẵn sàng thao tác), còn ứng dụng vẫn phải gọi I/O không chặn, xử lý kết quả và quản lý trạng thái kết nối. Mô hình này là nền tảng trực quan để tìm hiểu Reactor, pipeline handler, quản lý bộ đệm, backpressure và nguyên tắc không chặn EventLoop trong Netty.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vòng lặp `select → lấy ready keys → xử lý sự kiện → cập nhật interestOps`.
2. Phân biệt **interest set** (muốn theo dõi) và **ready set** (đã được báo sẵn sàng).
3. Xử lý `OP_ACCEPT` bằng `ServerSocketChannel.accept()` và `OP_CONNECT` bằng `SocketChannel.finishConnect()`.
4. Viết logic `OP_READ` và `OP_WRITE` đúng khi dữ liệu có thể được đọc/ghi **một phần**, kể cả `read() == 0`, `read() == -1` và `write() == 0`.
5. Tránh bận CPU vì đăng ký `OP_WRITE` liên tục, thực hiện backpressure bằng cách thay đổi `interestOps`.
6. Giải thích Netty ánh xạ các sự kiện này thành `Channel`, `EventLoop`, `ChannelPipeline` và `ChannelFuture`.

## 2. Mô hình Reactor: đăng ký quan tâm trước, xử lý sau

**Blocking I/O** thường khiến một luồng phải chờ ở `accept()`, `read()` hoặc `connect()`. Nếu áp dụng một luồng cho mỗi kết nối, số lượng luồng và chi phí context switching có thể tăng mạnh khi có nhiều kết nối chờ rỗi.

Với **non-blocking I/O**, ta chuyển các channel sang `configureBlocking(false)`, đăng ký chúng với `Selector` rồi dùng một luồng điều phối nhiều kết nối. `select()` có thể chờ trong nhân hệ điều hành cho đến khi một số channel có sự kiện; chính các lời gọi `accept/read/write/finishConnect` trên channel đã cấu hình mới là các thao tác **không chặn**.

~~~mermaid
flowchart TD
    A["Selector: select()"] --> B["Lấy selectedKeys"]
    B --> C{"Sự kiện sẵn sàng?"}
    C -->|OP_ACCEPT| D["accept(): tạo SocketChannel mới"]
    C -->|OP_CONNECT| E["finishConnect(): hoàn tất hoặc báo lỗi"]
    C -->|OP_READ| F["read(): lấy dữ liệu, xử lý EOF"]
    C -->|OP_WRITE| G["write(): gửi phần dữ liệu còn tồn"]
    D --> H["Đăng ký/điều chỉnh interestOps"]
    E --> H
    F --> H
    G --> H
    H --> I["Xóa key khỏi selectedKeys của vòng hiện tại"]
    I --> A
~~~

Ví dụ luồng của một TCP echo server:

1. `ServerSocketChannel` được đăng ký `OP_ACCEPT`.
2. Có client kết nối: server gọi `accept()` và đăng ký `SocketChannel` mới với `OP_READ`.
3. Client gửi byte: selector báo `OP_READ`, server `read()` rồi đưa byte vào hàng đợi gửi.
4. Server bật `OP_WRITE` để gửi các byte còn tồn. Nếu `write()` chỉ gửi được một phần, giữ phần còn lại trong hàng đợi.
5. Hàng đợi rỗng: server **gỡ `OP_WRITE`**, tiếp tục đợi dữ liệu tới hoặc kết nối mới.

Không có bước nào bảo đảm một lần `read()` trả về đúng một thông điệp TCP. TCP là **luồng byte**, nên ứng dụng cần framing/codec nếu muốn phân biệt các message.

## 3. Bốn sự kiện và channel tương ứng

| Sự kiện | Channel dùng được | Thao tác ứng dụng | Điều cần nhớ |
| --- | --- | --- | --- |
| `OP_ACCEPT` | `ServerSocketChannel` | `accept()` trả về `SocketChannel` mới hoặc `null` khi không còn kết nối chờ. | Chỉ dành cho **listening socket**; client đã chấp nhận cần được đăng ký riêng. |
| `OP_CONNECT` | `SocketChannel` đang kết nối không chặn | `finishConnect()` để hoàn tất bắt tay TCP hoặc nhận lỗi kết nối. | `isConnectable()` có thể có nghĩa **kết nối thành công hoặc thất bại**; phải kiểm tra `finishConnect()`. |
| `OP_READ` | `SocketChannel`, `DatagramChannel`, ... | `read()` hoặc `receive()` tùy channel. | Có thể đọc được 0 byte; với **TCP**, `read() == -1` là EOF. |
| `OP_WRITE` | `SocketChannel`, `DatagramChannel`, ... | `write()` hoặc `send()` tùy channel. | Thường sẵn sàng phần lớn thời gian; chỉ đăng ký khi còn dữ liệu cần gửi. |

**Không phải channel nào cũng hỗ trợ cả bốn cờ.** Ví dụ, `ServerSocketChannel.validOps()` chỉ hỗ trợ `OP_ACCEPT`; `SocketChannel` hỗ trợ `OP_CONNECT | OP_READ | OP_WRITE`. `DatagramChannel` dùng các sự kiện đọc/ghi cho UDP nhưng không có bắt tay `accept/connect` của TCP. Phương thức `DatagramChannel.connect(...)` chỉ gắn địa chỉ peer mặc định và lọc datagram, khác với quá trình thiết lập kết nối TCP.

### Interest set và ready set

Sau khi đăng ký:

~~~java
SelectionKey key = channel.register(selector, SelectionKey.OP_READ);

int interests = key.interestOps(); // Ta muốn selector theo dõi những gì
int ready = key.readyOps();        // Selector vừa phát hiện sự kiện nào

if (key.isReadable()) {
    // Thử đọc không chặn; chưa chắc đọc được số byte > 0.
}
~~~

- `interestOps()` là bitmask có thể thay đổi: `key.interestOps(key.interestOps() | SelectionKey.OP_WRITE)` bật quan tâm ghi; `& ~SelectionKey.OP_WRITE` tắt nó.
- `readyOps()` do selector cập nhật sau một lượt chọn; không sửa trực tiếp được. `key.isReadable()` kiểm tra cờ `OP_READ` bên trong ready set.
- `select()` và `select(timeout)` thực hiện phép chọn và có thể chặn **luồng vòng lặp** trong lúc không có công việc. `selectNow()` không chặn; dùng `selectNow()` liên tục không có công việc có thể gây busy loop.
- `selectedKeys()` là tập các key sẵn sàng; khi dùng dạng `select()` truyền thống phải **xóa từng key đã xử lý** qua `iterator.remove()`. Nếu không, cùng key có thể bị xử lý lại trong lượt sau dù chưa có sự kiện mới.
- Cờ readiness chỉ là **gợi ý** về khả năng không chặn tại thời điểm thông báo. Tình trạng socket có thể thay đổi trước lúc thao tác, vì vậy luôn xử lý 0 byte, partial write và ngoại lệ.

**Điểm dễ nhầm:** `OP_WRITE` không phải thông báo rằng dữ liệu **đã gửi xong**. Nó có nghĩa rằng socket có thể chấp nhận thêm dữ liệu **tại thời điểm kiểm tra**. Hoàn tất một lần gọi `write()` không đồng nghĩa peer đã nhận hoặc xử lý dữ liệu; muốn xác nhận mức ứng dụng phải có giao thức ACK riêng.

## 4. Vòng lặp chọn sự kiện: thứ tự và trạng thái

Với một luồng EventLoop sở hữu selector, mã khung thường như sau:

~~~java
while (running) {
    selector.select(); // Chờ đến khi sẵn sàng, bị wakeup hoặc gặp tình huống khác.

    Iterator<SelectionKey> it = selector.selectedKeys().iterator();
    while (it.hasNext()) {
        SelectionKey key = it.next();
        it.remove(); // Gỡ khỏi selected set của vòng này.

        if (!key.isValid()) {
            continue; // Channel đã đóng hoặc key bị hủy.
        }

        try {
            if (key.isAcceptable()) {
                onAccept(key);
            }
            if (key.isValid() && key.isConnectable()) {
                onConnect(key);
            }
            if (key.isValid() && key.isReadable()) {
                onRead(key);
            }
            if (key.isValid() && key.isWritable()) {
                onWrite(key);
            }
        } catch (IOException e) {
            closeConnection(key, e);
        }
    }
}
~~~

Đây là **mã khung minh họa**, các hàm `onAccept/onConnect/onRead/onWrite` do ứng dụng cài đặt. Phải kiểm tra `key.isValid()` sau mỗi handler vì một handler có thể đóng channel hoặc hủy key. `IOException` của một client thường chỉ nên đóng **client đó**; khi lỗi ở listening socket hoặc selector cần có chính sách khởi động lại/dừng dịch vụ riêng.

Trong thiết kế nhiều luồng, mỗi `Selector`/`EventLoop` nên có **một luồng chủ quản** xử lý thao tác I/O và trạng thái kết nối. Các luồng khác gửi nhiệm vụ qua queue rồi gọi `selector.wakeup()` để chủ quản cập nhật `interestOps`, đăng ký channel hoặc gửi dữ liệu. Tuy `SelectionKey` có các phương thức đồng bộ hóa thích hợp cho nhiều luồng, sửa state ứng dụng và I/O xen kẽ vẫn dễ gây race; một luồng chủ quản làm mô hình đơn giản hơn.

## 5. Accept: nhận kết nối và đăng ký channel con

Thiết lập listening socket bằng Java NIO:

~~~java
Selector selector = Selector.open();
ServerSocketChannel server = ServerSocketChannel.open();
server.configureBlocking(false);
server.bind(new InetSocketAddress("127.0.0.1", 9000));
server.register(selector, SelectionKey.OP_ACCEPT);
~~~

Khi `OP_ACCEPT` sẵn sàng:

~~~java
ServerSocketChannel server = (ServerSocketChannel) key.channel();
SocketChannel client;

while ((client = server.accept()) != null) {
    client.configureBlocking(false);
    client.register(selector, SelectionKey.OP_READ, new ConnectionState());
}
~~~

Vì channel không chặn, `accept()` có thể trả `null` ngay cả khi trước đó selector báo có kết nối. Vòng lặp tiếp tục `accept()` cho đến `null` giúp xử lý các kết nối đang nằm trong hàng đợi của socket. Khi có tải lớn, ứng dụng production có thể giới hạn số kết nối xử lý mỗi lượt để tránh làm một nhóm client chiếm độc quyền EventLoop.

`ConnectionState` ở ví dụ là trạng thái riêng cho mỗi client (bộ đệm nhận, hàng đợi gửi, số byte tồn, trạng thái đóng...). Dùng `key.attach(state)` / `key.attachment()` để gắn trạng thái đó với key; tuyệt đối không dùng một bộ đệm đang thay đổi cho nhiều kết nối mà không có quy tắc sở hữu rõ ràng.

Với Netty, phần này tương ứng với `ServerBootstrap.bind(...)`, chấp nhận một child `Channel` mới và cấu hình `ChannelPipeline` thông qua `childHandler(...)`. Worker EventLoop sẽ quản lý I/O tiếp theo của child Channel; một EventLoop thường xử lý nhiều Channel.

## 6. Connect: kết nối TCP bất đồng bộ qua finishConnect()

Một TCP client mới tạo `SocketChannel` không chặn:

~~~java
SocketChannel client = SocketChannel.open();
client.configureBlocking(false);

boolean connected = client.connect(new InetSocketAddress("127.0.0.1", 9000));
SelectionKey key = client.register(
    selector,
    connected ? SelectionKey.OP_WRITE : SelectionKey.OP_CONNECT,
    clientState
);
~~~

`connect(...)` có hai kết quả bình thường:

- Trả `true`: đã kết nối **ngay**. Không cần đợi `OP_CONNECT`; chuyển sang quan tâm đọc hoặc ghi theo logic ứng dụng.
- Trả `false`: kết nối còn **đang diễn ra**. Đăng ký `OP_CONNECT` và chờ vòng lặp báo có thể hoàn tất.

Trong handler:

~~~java
if (key.isConnectable()) {
    SocketChannel ch = (SocketChannel) key.channel();
    if (ch.finishConnect()) {
        // Đã kết nối: không cần tiếp tục quan tâm OP_CONNECT.
        // OP_WRITE chỉ cần khi client thực sự có dữ liệu đang chờ gửi.
        key.interestOps(SelectionKey.OP_READ);
        onConnected(ch, key);
    }
    // Nếu vẫn false, tiếp tục theo dõi OP_CONNECT.
}
~~~

`finishConnect()` có thể ném `IOException` khi kết nối thất bại, chẳng hạn bị từ chối. Mặc dù `isConnectable()` là `true`, kết nối **chưa chắc thành công**. Dự án thực tế cần timeout kết nối, chính sách retry có giới hạn, đóng socket cũ khi thất bại và xử lý DNS rõ ràng; chỉ có `OP_CONNECT` không tự tạo timeout.

Trong Netty, `Bootstrap.connect(...)` trả về `ChannelFuture`; listener của future được gọi khi thao tác kết nối thành công hoặc thất bại. `channelActive(...)` là điểm hữu ích để xử lý Channel đã hoạt động; ứng dụng không phải tự gọi `finishConnect()`.

## 7. Read: dữ liệu đến không tương đương một thông điệp

Với `SocketChannel` không chặn:

~~~java
int n = socket.read(readBuffer);
if (n > 0) {
    readBuffer.flip();          // Đổi từ chế độ ghi sang đọc.
    consumeAvailableBytes(readBuffer);
    readBuffer.compact();       // Giữ phần chưa xử lý, chuẩn bị nhận thêm.
} else if (n == 0) {
    // Chưa đọc được byte nào. Giữ OP_READ, chờ lần select sau.
} else {
    // n == -1: peer đóng hướng gửi TCP; đọc đã đến EOF.
    // Đóng hoặc flush các phản hồi đang chờ theo giao thức ứng dụng.
}
~~~

Đoạn trên minh họa **kỹ thuật giữ dữ liệu còn dư**; `consumeAvailableBytes` là phần xử lý giao thức do người học viết và phải đưa `position` đến cuối phần đã tiêu thụ. Nếu chỉ xử lý một phần, `compact()` sẽ bảo toàn phần byte chưa xử lý để ghép với lần đọc tiếp theo. `clear()` sau một lần đọc có thể làm mất frame chưa hoàn chỉnh.

**Ví dụ TCP fragmentation:**

Giả sử ứng dụng nhận hai message có dấu xuống dòng: `ABC\n` và `XYZ\n`. TCP có thể chuyển chúng thành `"AB"`, `"C\nXY"`, `"Z\n"` trong ba lần `read()`, hoặc cả hai trong một lần. Decoder phải giữ `"AB"`, ghép thêm `"C\n"` để tạo message đầu, rồi giữ `"XY"` cho lần sau. Vì thế, các codec Netty như `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` giải quyết tầng **framing**, không dựa vào số lần socket read.

`read() == -1` chỉ có ý nghĩa EOF đối với byte stream TCP. Đối với UDP, datagram là các gói riêng và không có EOF giống TCP; xử lý `DatagramChannel.receive()`/`DatagramPacket` theo semantics gói tin.

**Tránh vòng lặp đọc bất tận:** đọc nhiều lần trong một lượt có thể giảm overhead nhưng một kết nối liên tục gửi dữ liệu sẽ chiếm EventLoop. Có thể đặt giới hạn số lần đọc, số byte đọc hoặc thời gian xử lý mỗi lượt, sau đó để selector chọn lại khi còn dữ liệu.

## 8. Write: ghi từng phần, hàng đợi gửi và OP_WRITE

Khi gửi một `ByteBuffer` chứa 10 KB, `SocketChannel.write(buffer)` **không bảo đảm** ghi đủ 10 KB trong một lượt. Nó có thể trả 0 (kernel send buffer chưa nhận thêm) hoặc một số nhỏ hơn `buffer.remaining()`. `ByteBuffer.position()` tăng theo số byte đã ghi; buffer còn lại phải giữ nguyên cho lượt ghi tiếp theo.

~~~java
Deque<ByteBuffer> outbound = new ArrayDeque<>();

// Gọi khi ứng dụng muốn gửi; buffer đã flip và sẵn sàng đọc.
outbound.addLast(ByteBuffer.wrap("pong\n".getBytes(StandardCharsets.UTF_8)));
key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);

// Gọi khi selector báo OP_WRITE.
while (!outbound.isEmpty()) {
    ByteBuffer current = outbound.peekFirst();
    int written = socket.write(current);

    if (current.hasRemaining()) {
        // Ghi từng phần hoặc written == 0; giữ buffer và OP_WRITE.
        break;
    }
    outbound.removeFirst();
}
if (outbound.isEmpty()) {
    key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
}
~~~

**Lưu ý:** Mã trên mô tả một handler tối giản. Trong ứng dụng đa luồng, chỉ luồng sở hữu channel được thay đổi `outbound` và `interestOps`; các luồng khác gửi yêu cầu qua queue của EventLoop. Các thành phần Java như `ArrayDeque` không thread-safe.

### Vì sao phải gỡ OP_WRITE khi hết dữ liệu?

Socket thường **ghi được ngay** khi send buffer còn chỗ. Nếu đăng ký `OP_WRITE` thường trực, selector có thể liên tục trả cùng key sẵn sàng và EventLoop chạy dày đặc ngay khi không có payload để gửi. Điều này gây tăng CPU, giảm công bằng giữa các kết nối và làm khó phát hiện nút thắt thật sự.

~~~text
Không có outbound data: interestOps = OP_READ
Có outbound data:       interestOps = OP_READ | OP_WRITE
Write bị nghẽn:         giữ OP_WRITE + buffer còn lại
Gửi hết:                bỏ OP_WRITE, còn OP_READ
~~~

Trong ứng dụng production, cần giới hạn cả **số buffer pending**, **tổng số byte pending** và **thời gian xử lý write mỗi lượt**. Việc kernel chấp nhận byte chưa có nghĩa ứng dụng bên kia đã xử lý nó.

## 9. Ví dụ hoàn chỉnh: TCP echo server với một Selector

Ví dụ Java 17 dưới đây triển khai server TCP trên `127.0.0.1:9000`. Nó dùng **một luồng** cho selector, lặp `accept`, đọc theo khối byte, gửi lại đúng chuỗi byte đã nhận, xử lý write từng phần và áp dụng backpressure đơn giản theo từng client.

**Giới hạn ví dụ:** Đây là echo **byte stream** để minh họa Reactor, không phải decoder thông điệp hay server Internet production. Mỗi client có tối đa khoảng ngưỡng high watermark cộng phần dữ liệu đang đọc trong outbound queue; triển khai thực tế còn cần giới hạn số kết nối, timeout, giám sát và giới hạn tổng bộ nhớ trên toàn server.

~~~java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;

public final class SelectorEchoServer {
    private static final int HIGH = 256 * 1024;
    private static final int LOW  = 128 * 1024;
    private static final int READS_PER_TICK = 16;
    private static final int WRITES_PER_TICK = 16;

    private static final class Peer {
        final ByteBuffer inbound = ByteBuffer.allocate(8192);
        final Deque<ByteBuffer> outbound = new ArrayDeque<>();
        int pendingBytes;
        boolean readEof;
    }

    public static void main(String[] args) throws IOException {
        try (Selector selector = Selector.open();
             ServerSocketChannel listener = ServerSocketChannel.open()) {
            listener.configureBlocking(false);
            listener.bind(new InetSocketAddress("127.0.0.1", 9000));
            listener.register(selector, SelectionKey.OP_ACCEPT);
            System.out.println("Echo NIO đang nghe tại 127.0.0.1:9000");

            while (!Thread.currentThread().isInterrupted()) {
                selector.select(); // Có thể thức dậy mà không có ready key.
                Iterator<SelectionKey> it = selector.selectedKeys().iterator();
                while (it.hasNext()) {
                    SelectionKey key = it.next();
                    it.remove();
                    if (!key.isValid()) continue;
                    try {
                        if (key.isAcceptable()) onAccept(selector, key);
                        if (key.isValid() && key.isReadable()) onRead(key);
                        if (key.isValid() && key.isWritable()) onWrite(key);
                    } catch (IOException e) {
                        System.err.println("I/O error: " + e);
                        close(key);
                    }
                }
            }
        }
    }

    private static void onAccept(Selector selector, SelectionKey key)
            throws IOException {
        ServerSocketChannel listener = (ServerSocketChannel) key.channel();
        SocketChannel client;
        int accepted = 0;
        while (accepted < 32 && (client = listener.accept()) != null) {
            client.configureBlocking(false);
            client.register(selector, SelectionKey.OP_READ, new Peer());
            accepted++;
        }
    }

    private static void onRead(SelectionKey key) throws IOException {
        SocketChannel client = (SocketChannel) key.channel();
        Peer peer = (Peer) key.attachment();

        for (int i = 0; i < READS_PER_TICK; i++) {
            peer.inbound.clear();
            int n = client.read(peer.inbound);
            if (n == -1) {
                // Peer đã kết thúc hướng gửi. Phát hết outbound rồi đóng.
                peer.readEof = true;
                int ops = key.interestOps() & ~SelectionKey.OP_READ;
                if (!peer.outbound.isEmpty()) ops |= SelectionKey.OP_WRITE;
                key.interestOps(ops);
                if (peer.outbound.isEmpty()) close(key);
                return;
            }
            if (n == 0) break;

            peer.inbound.flip();
            byte[] bytes = new byte[peer.inbound.remaining()];
            peer.inbound.get(bytes); // Sao chép vì inbound sẽ được tái sử dụng.
            peer.outbound.addLast(ByteBuffer.wrap(bytes));
            peer.pendingBytes += bytes.length;

            if (peer.pendingBytes >= HIGH) {
                // Outbound lớn: tạm dừng đọc để giảm áp lực bộ nhớ.
                key.interestOps((key.interestOps() & ~SelectionKey.OP_READ)
                        | SelectionKey.OP_WRITE);
                return;
            }
        }

        if (!peer.outbound.isEmpty()) {
            key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
        }
    }

    private static void onWrite(SelectionKey key) throws IOException {
        SocketChannel client = (SocketChannel) key.channel();
        Peer peer = (Peer) key.attachment();

        for (int i = 0; i < WRITES_PER_TICK && !peer.outbound.isEmpty(); i++) {
            ByteBuffer current = peer.outbound.peekFirst();
            int written = client.write(current);
            peer.pendingBytes -= written;

            if (current.hasRemaining()) break; // Partial/zero write.
            peer.outbound.removeFirst();
        }

        if (peer.pendingBytes <= LOW && !peer.readEof) {
            key.interestOps(key.interestOps() | SelectionKey.OP_READ);
        }
        if (peer.outbound.isEmpty()) {
            key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
            if (peer.readEof) close(key);
        }
    }

    private static void close(SelectionKey key) {
        key.cancel();
        try {
            key.channel().close();
        } catch (IOException e) {
            System.err.println("Close error: " + e);
        }
    }
}
~~~

**Chạy và thử bằng một TCP client:**

~~~bash
javac SelectorEchoServer.java
java SelectorEchoServer

# Ở terminal khác (máy có netcat):
printf 'hello Netty\n' | nc 127.0.0.1 9000
~~~

Một số phiên bản `nc` sẽ chờ kết nối đóng; dùng tùy chọn đóng sau EOF thích hợp với bản netcat đang có (ví dụ `-N` trên một số hệ thống). Ngoài `nc`, có thể dùng một client TCP tự viết. Thử gửi payload dài và đọc chậm để quan sát `pendingBytes`, tạm dừng đọc ở HIGH rồi bật lại ở LOW.

### Phân tích các quyết định trong ví dụ

| Chi tiết | Mục đích |
| --- | --- |
| `listener.configureBlocking(false)` | Bảo đảm `accept()` không giữ luồng chờ một client. |
| `client.configureBlocking(false)` | `read()`/`write()` không chặn khi chưa có đủ byte hoặc send buffer đầy. |
| `listener.register(selector, OP_ACCEPT)` | Chỉ listening channel nhận sự kiện chấp nhận kết nối. |
| `client.register(selector, OP_READ, new Peer())` | Mỗi client có key và trạng thái riêng. |
| `it.remove()` | Đánh dấu ready key đã xử lý cho lượt select hiện tại. |
| `READS_PER_TICK`, `WRITES_PER_TICK` | Giới hạn thời lượng xử lý một client trong một lượt để tăng công bằng. |
| Sao chép byte sau `flip()` | Tránh dùng lại `ByteBuffer` trong khi outbound còn giữ dữ liệu cũ. |
| `HIGH/LOW` | Ngắt `OP_READ` khi outbound quá lớn, bật lại sau khi gửi bớt: một hình thức backpressure. |
| `readEof` | Khi peer half-close, vẫn gửi hết dữ liệu đang chờ rồi mới đóng. |
| Gỡ `OP_WRITE` khi outbound rỗng | Tránh selector báo ghi liên tục, gây busy loop. |

Echo server này **không cần `OP_CONNECT`** vì nó không khởi tạo kết nối ra ngoài. `OP_CONNECT` thuộc phía TCP client, đã được minh họa ở phần 6. Cùng một chương trình đóng cả vai trò server và client, ví dụ proxy/gateway, sẽ xử lý cả bốn loại readiness.

## 10. Backpressure: bên nhận chậm ảnh hưởng bên gửi như thế nào?

Giả sử socket client nhận chậm, send buffer của server sẽ dần đầy. Server không thể tiếp tục ghi toàn bộ payload; `write()` bắt đầu gửi ít byte hoặc trả 0. Nếu ứng dụng vẫn tiếp tục đọc và tạo phản hồi nhanh hơn tốc độ gửi ra, **outbound queue tăng liên tục** dẫn đến tiêu thụ bộ nhớ lớn.

~~~mermaid
flowchart LR
    A["TCP peer gửi nhanh"] --> B["OP_READ / đọc dữ liệu"]
    B --> C["Tạo phản hồi"]
    C --> D["Outbound queue"]
    D --> E["OP_WRITE / write()"]
    E --> F["Peer nhận chậm"]
    D --> G{"Queue vượt HIGH?"}
    G -->|Có| H["Tạm bỏ OP_READ"]
    E --> I{"Queue giảm dưới LOW?"}
    I -->|Có| J["Bật lại OP_READ"]
~~~

Cơ chế watermarks là **điều tiết đọc** đơn giản:

- Khi hàng đợi phản hồi vượt `HIGH`, bỏ `OP_READ` để tạm thời không nhận thêm byte từ socket này.
- Khi gửi bớt xuống `LOW`, bật lại `OP_READ`.
- Luôn giữ `OP_WRITE` khi vẫn còn outbound đang chờ, và gỡ khi hết.
- Có thêm giới hạn tuyệt đối về số byte chờ, thời gian kết nối và chính sách đóng client nếu tải vượt năng lực.

Với Netty, người viết ứng dụng không phải trực tiếp bật `OP_WRITE`: Netty quản lý khả năng ghi vào transport và outbound buffer. Tuy nhiên, **`Channel.isWritable()` và `channelWritabilityChanged(...)`** cho phép quan sát write-buffer watermarks; `ChannelOption.AUTO_READ` hoặc `ctx.read()` cho phép điều tiết phía đọc. Đây là backpressure ở tầng vận hành I/O; nếu ứng dụng có queue nghiệp vụ riêng cũng phải đo và giới hạn queue đó.

## 11. Từ Java NIO Selector sang Netty EventLoop

Netty ẩn `SelectionKey` và triển khai I/O dispatcher cho các transport như Java NIO, Linux epoll hoặc io_uring. EventLoop của một Channel chịu trách nhiệm điều phối I/O và chạy các callback liên quan đến Channel; một EventLoop thường có thể quản lý nhiều Channel. Pipeline đảm nhiệm xử lý dữ liệu và sự kiện ở tầng ứng dụng.

| Java NIO / Reactor thấp tầng | Tương ứng khi dùng Netty |
| --- | --- |
| `Selector` + vòng lặp `select()` | `EventLoop` cùng transport/I/O implementation. |
| `ServerSocketChannel.accept()` | `ServerBootstrap.bind()`, chấp nhận child `Channel` và chạy `childHandler`. |
| `SocketChannel.connect()/finishConnect()` | `Bootstrap.connect()` trả `ChannelFuture`; `channelActive` khi Channel hoạt động. |
| `SelectionKey.OP_READ` và `SocketChannel.read()` | Inbound transport đọc và kích hoạt `channelRead(...)` / `channelReadComplete(...)`. |
| Outbound queue + `OP_WRITE` + partial write | `ctx.write(...)`, `flush()`, `writeAndFlush(...)` và outbound buffer do Netty quản lý. |
| `interestOps` cho read throttle | `AUTO_READ`, `ctx.read()`, cùng quản trị lượng dữ liệu chờ xử lý. |
| `ByteBuffer` | `ByteBuf` với `readerIndex/writerIndex`, allocator và reference counting. |
| `key.attachment()` | `ChannelHandlerContext`, `Channel.attr(...)` hoặc state thuộc handler theo từng Channel. |
| `key.cancel()` / `channel.close()` | `ctx.close()` / `ChannelFuture` của thao tác đóng. |

### Ví dụ echo handler Netty 4.2

Đoạn sau minh họa **cách ánh xạ OP_READ sang callback Netty**. Giả định đã cấu hình server bằng `ServerBootstrap`, group/channels tương thích và child pipeline có handler này.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class EchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf data) {
        // SimpleChannelInboundHandler auto-release message sau callback.
        // retain() giữ thêm 1 reference khi chuyển ownership sang outbound.
        ctx.writeAndFlush(data.retain());
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (!ctx.channel().isWritable()) {
            // Tạm dừng phát thêm dữ liệu từ nguồn upstream nếu có.
        } else {
            // Nguồn upstream có thể tiếp tục khi lượng dữ liệu chờ đã giảm.
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        cause.printStackTrace();
        ctx.close();
    }
}
~~~

**Vì sao phải `retain()`?** `SimpleChannelInboundHandler<ByteBuf>` tự release message inbound sau `channelRead0`; trong khi `writeAndFlush` cần tiếp tục sở hữu dữ liệu cho đến khi quá trình outbound sử dụng xong. `retain()` tăng reference count để message không bị giải phóng sớm. Nếu dùng `ChannelInboundHandlerAdapter` và trực tiếp chuyển message sang `writeAndFlush`, cơ chế tự release khác; không copy-paste `retain`/`release` tùy tiện vì dễ gây leak hoặc `IllegalReferenceCountException`.

**Netty không biến callback thành tác vụ dài vô hạn.** Nếu `channelRead` chạy tính toán nặng, gọi JDBC blocking, `Thread.sleep` hoặc chờ `Future.get()`, chính EventLoop phục vụ nhiều Channel bị giữ lại. Cần tách công việc blocking sang executor thích hợp, rồi phản hồi về Channel qua cơ chế an toàn luồng. Kết hợp `EmbeddedChannel` để kiểm thử thứ tự handler, encoder/decoder và giải phóng `ByteBuf` mà không cần bind socket.

## 12. Các lỗi điển hình khi cài đặt vòng lặp chọn sự kiện

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| CPU gần 100% dù không có traffic | Giữ `OP_WRITE` khi outbound rỗng; gọi `selectNow()` liên tục. | Gỡ `OP_WRITE` khi không còn dữ liệu; dùng `select()` hoặc chiến lược điều phối hợp lý. |
| Selector báo ready nhưng `read() == 0` | Readiness là gợi ý; trạng thái socket thay đổi. | Giữ kết nối, đợi lần chọn tiếp; không tự suy ra EOF. |
| Client chỉ nhận phần đầu phản hồi | Ứng dụng bỏ qua partial write. | Giữ buffer với `hasRemaining()`, đăng ký `OP_WRITE` cho phần còn lại. |
| Kết nối client treo/`NotYetConnectedException` | Bỏ qua `finishConnect()` sau `connect()==false`. | Đăng ký `OP_CONNECT`, hoàn tất bằng `finishConnect()`, quản lý timeout. |
| Đọc lỗi hoặc thông điệp ghép/tách | Tưởng mỗi `read()` là một message. | Dùng framing/codec: delimiter, fixed-length hoặc length field. |
| Kết nối mới không nhận dữ liệu | Đăng ký child socket sai hoặc chưa `configureBlocking(false)`. | Mỗi socket con phải non-blocking và đăng ký interest set hợp lệ. |
| `CancelledKeyException` | Handler đã đóng key nhưng code còn kiểm tra readiness. | Kiểm tra `isValid()` sau handler có thể đóng kết nối. |
| Bị trùng xử lý sự kiện cũ | Không `iterator.remove()` khỏi `selectedKeys()`. | Gỡ key ngay khi lấy ra xử lý. |
| Outbound queue tăng đến hết bộ nhớ | Bên nhận chậm, thiếu watermarks và giới hạn pending. | Giảm/tạm dừng đọc, bound queue, áp dụng timeout hoặc đóng kết nối quá tải. |
| Latency của mọi client tăng vì một client | Callback xử lý công việc nặng hoặc vòng lặp không có quota. | Giới hạn thời gian/byte mỗi lượt; đẩy blocking work sang executor khác. |
| Leak/exception `ByteBuf` trong Netty | Sai reference counting khi chuyền message giữa handler. | Xác định quyền sở hữu; dùng `retain()` và `release()` theo hợp đồng của handler. |

## 13. Tự kiểm tra qua các kịch bản

**Kịch bản A: client kết nối lần đầu.** `SocketChannel.connect(...)` trả `false`. Một lát sau key có `OP_CONNECT`, nhưng `finishConnect()` ném `ConnectException`. Hỏi: đã kết nối thành công chưa? Trả lời: **chưa**; readiness của `OP_CONNECT` cũng báo được trường hợp kết nối thất bại. Phải đóng channel, báo lỗi theo cơ chế ứng dụng và cân nhắc retry theo chính sách.

**Kịch bản B: 12 KB chờ gửi.** `write()` gửi 4 KB, sau đó trả 0. Hỏi: có được gọi `clear()` trên buffer còn 8 KB không? **Không**. Giữ `position/limit`, tiếp tục quan tâm `OP_WRITE` và chỉ bỏ buffer khi `hasRemaining()==false`.

**Kịch bản C: client đóng hướng gửi nhưng server vẫn còn phản hồi.** `read() == -1`. Hỏi: có phải đóng ngay và vứt outbound? Phụ thuộc giao thức; với echo ở bài này, server tắt `OP_READ`, **flush queue trước** rồi mới đóng. Nếu cần TCP half-close lâu hơn, phải mô hình hóa riêng trạng thái đọc/ghi.

**Kịch bản D: selector liên tục báo `OP_WRITE` cho 10.000 client rảnh.** Hỏi: sửa ở đâu? Gỡ `OP_WRITE` khỏi `interestOps` khi queue từng client rỗng; chỉ bật lúc có dữ liệu chờ.

**Bài tập thực hành:**

1. Chạy `SelectorEchoServer` với hai TCP client, gửi byte xen kẽ. Ghi lại thứ tự `OP_ACCEPT` và `OP_READ`; giải thích vì sao lượt `select()` không đại diện cho một message.
2. Bổ sung một counter `totalBytesRead`, `totalBytesWritten` và biểu đồ `pendingBytes` mỗi client. Kiểm tra số byte đọc bằng số byte được echo sau khi client đóng đúng trình tự.
3. Thay echo raw byte bằng giao thức mỗi dòng kết thúc `\n`. Sử dụng bộ đệm giữ phần dư và đặt giới hạn chiều dài dòng để không nhận message vô hạn.
4. Viết TCP client dùng `OP_CONNECT`, gửi nhiều frame bằng outbound queue, xử lý mọi partial write và timeout kết nối.
5. Ánh xạ từng sự kiện trong bài sang callback Netty; kiểm thử pipeline bằng `EmbeddedChannel` và mô tả khi nào phải giải phóng `ByteBuf`.

### Câu hỏi đánh giá nhanh

1. **`OP_READ` có bảo đảm `read() > 0` không?** Không; kết quả 0 là hợp lệ khi channel không chặn, và -1 có thể báo EOF.
2. **`OP_CONNECT` có bảo đảm thành công không?** Không; phải gọi `finishConnect()` để xác nhận kết nối hoặc nhận lỗi.
3. **Khi nào nên bật `OP_WRITE`?** Khi hàng đợi có dữ liệu chưa gửi hết; tắt sau khi queue rỗng.
4. **Vì sao phải xử lý partial write?** Vì số byte socket chấp nhận có thể ít hơn số byte yêu cầu; bỏ phần dư sẽ mất dữ liệu.
5. **Netty có loại bỏ yêu cầu backpressure và tránh blocking không?** Không; Netty quản lý transport nhưng handler vẫn phải tuân thủ giới hạn tài nguyên và không chặn EventLoop.

## 14. Tài liệu tham khảo

- [Java SE 21 — `Selector`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/Selector.html): selection, ready keys, wakeup và vòng chọn.
- [Java SE 21 — `SelectionKey`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/SelectionKey.html): `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, `OP_WRITE`; interest set và ready set.
- [Java SE 21 — `SocketChannel`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/SocketChannel.html): `connect()`, `finishConnect()`, non-blocking `read/write` và partial write.
- [Netty 4.2 — `EventLoop`](https://netty.io/4.2/api/io/netty/channel/EventLoop.html) và [`ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): mapping từ I/O đến các handler.
- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html), [`ChannelConfig`](https://netty.io/4.2/api/io/netty/channel/ChannelConfig.html) và [`WriteBufferWaterMark`](https://netty.io/4.2/api/io/netty/channel/WriteBufferWaterMark.html): callback và điều tiết đọc/ghi.

Điểm quan trọng khi chuyển từ Java NIO sang Netty là hiểu **cơ chế bên dưới**: selector phát hiện readiness, EventLoop điều phối I/O, pipeline xử lý dữ liệu, và trạng thái gửi/nhận vẫn phải được kiểm soát. Nhờ vậy ta có thể giải thích nguyên nhân của lỗi treo, mất byte, CPU cao và memory pressure thay vì chỉ nhìn vào các callback của handler.
