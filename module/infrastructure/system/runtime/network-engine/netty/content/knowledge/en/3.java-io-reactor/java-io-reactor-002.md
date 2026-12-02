# Non-blocking I/O với Channel, Selector và SelectionKey

> **Chương: Java I/O và Reactor**  
> **Phạm vi:** Java NIO ở tầng thấp và cách các khái niệm này dẫn tới mô hình Reactor/EventLoop trong Netty. Bài học thuộc module `RUNTIME_NETWORK_ENGINE_NETTY`, phục vụ mục tiêu xây dựng client/server mạng bất đồng bộ, hiểu vòng lặp sự kiện, quản lý bộ đệm và tránh chặn luồng I/O.

## 1. Vì sao cần non-blocking I/O?

Giả sử một server TCP duy trì nhiều kết nối đồng thời. Với thiết kế đơn giản theo kiểu **mỗi kết nối một luồng**, một luồng gọi `InputStream.read()` có thể chờ rất lâu cho đến khi dữ liệu đến. Cách này dễ viết và phù hợp trong nhiều hệ thống, nhưng khi số kết nối lớn, việc quản lý luồng, stack và chuyển ngữ cảnh có thể trở thành một phần chi phí đáng kể.

**Non-blocking I/O** cho phép chương trình yêu cầu thao tác đọc/ghi trên một channel và nhận kết quả ngay tại thời điểm gọi:

- `read() > 0`: đã đọc được một số byte;
- `read() == 0`: hiện chưa có byte để đọc từ channel non-blocking;
- `read() == -1`: peer đã kết thúc phía gửi, tức luồng đầu vào đã tới EOF;
- `write()` có thể ghi **ít hơn** số byte có trong buffer, thậm chí ghi 0 byte nếu hiện không thể nhận thêm dữ liệu.

Một vấn đề xuất hiện: nếu cứ lặp `read()` khi kết quả bằng 0, CPU sẽ bị tiêu hao cho **busy polling**. Java NIO giải quyết bằng **`Selector`**, cho phép một luồng chờ thông báo rằng một hoặc nhiều channel có khả năng thực hiện các thao tác I/O đã quan tâm.

Điều này tạo nền tảng cho **Reactor pattern**:

1. Đăng ký các channel và loại sự kiện cần theo dõi.
2. Chờ selector báo channel nào sẵn sàng.
3. Lấy sự kiện và chuyển cho logic xử lý tương ứng.
4. Cập nhật nhu cầu đọc/ghi rồi quay lại chờ.

**Phân biệt quan trọng:** socket được cấu hình **non-blocking**; lời gọi `selector.select()` **có thể chặn luồng** trong lúc không có sự kiện. Việc chờ có mục đích này không mâu thuẫn với thiết kế non-blocking I/O: luồng không bị giữ trong một thao tác `read()` riêng của một kết nối, mà có thể phục vụ nhiều kết nối sau mỗi lần `select()` trở về.

## 2. Bộ ba Channel – Selector – SelectionKey

### 2.1. Channel: đối tượng biểu diễn kênh I/O

`Channel` là giao diện tổng quát trong Java NIO. Với xử lý mạng có thể đăng ký selector, các lớp quen thuộc gồm:

| Lớp | Vai trò | Thao tác chính |
|---|---|---|
| `ServerSocketChannel` | Lắng nghe kết nối TCP mới | `bind()`, `accept()` |
| `SocketChannel` | Kết nối TCP đã hình thành hoặc đang kết nối | `connect()`, `finishConnect()`, `read()`, `write()` |
| `DatagramChannel` | Gửi/nhận datagram UDP | `send()`, `receive()`, `read()/write()` khi đã connect |
| `SelectableChannel` | Lớp cha hỗ trợ đăng ký với selector | `configureBlocking(false)`, `register()` |

Mỗi `SocketChannel` đại diện một kết nối cụ thể. Một `ServerSocketChannel` chỉ dùng để **nhận kết nối mới**, không đọc payload TCP của các client đã accept.

Trước khi đăng ký selector, channel phải chuyển sang chế độ non-blocking:

~~~java
ServerSocketChannel server = ServerSocketChannel.open();
server.configureBlocking(false);
server.bind(new InetSocketAddress("127.0.0.1", 9000));
~~~

Nếu đăng ký một channel vẫn đang ở blocking mode vào selector, Java sẽ ném `IllegalBlockingModeException`.

**Chú ý:** `FileChannel` không phải `SelectableChannel`; không thể dùng `FileChannel.register(selector, ...)` để đợi file trên đĩa theo cơ chế này.

### 2.2. Selector: bộ gom sự kiện I/O

`Selector` là một đối tượng quản lý tập các channel đã đăng ký, cung cấp các phương thức:

- `select()`: chờ đến khi có ít nhất một channel sẵn sàng, selector được đánh thức hoặc một điều kiện tương ứng khiến lời gọi trở về;
- `select(timeout)`: chờ tối đa khoảng thời gian được chỉ định;
- `selectNow()`: kiểm tra ngay mà không đợi;
- `selectedKeys()`: tập các khóa đã được chọn;
- `keys()`: tập các khóa đang đăng ký;
- `wakeup()`: đánh thức một lời gọi chọn đang chờ hoặc làm lời gọi chọn tiếp theo trở về ngay theo quy tắc API.

Thông thường ta có **một vòng lặp duy nhất** chịu trách nhiệm gọi `select()` và xử lý tập khóa đã chọn. Số channel được selector quản lý không đồng nghĩa với số luồng Java phải tạo. Mỗi channel được đăng ký một lần với một selector cụ thể trong một phiên đăng ký; nếu đổi selector phải quản lý lại quá trình đăng ký và vòng đời.

### 2.3. SelectionKey: liên kết giữa channel và selector

Khi gọi:

~~~java
SelectionKey key = channel.register(
    selector,
    SelectionKey.OP_READ,
    connectionState
);
~~~

`register()` trả về `SelectionKey` biểu diễn quan hệ đăng ký giữa channel và selector. Có thể hình dung key là một **phiếu đăng ký** chứa:

- `key.channel()`: channel nào được theo dõi;
- `key.selector()`: selector sở hữu đăng ký;
- `key.interestOps()`: những loại thao tác ứng dụng **muốn được báo**;
- `key.readyOps()`: những loại thao tác selector **vừa báo có khả năng thực hiện**;
- `key.attachment()`: trạng thái tùy ý của kết nối do ứng dụng gắn vào;
- `key.isValid()` và `key.cancel()`: kiểm tra/hủy đăng ký.

#### Bốn loại thao tác thường gặp

| Cờ | Đăng ký cho | Ý nghĩa |
|---|---|---|
| `OP_ACCEPT` | `ServerSocketChannel` | Có thể nhận kết nối mới |
| `OP_CONNECT` | `SocketChannel` đang kết nối | Có thể hoàn tất quá trình connect bằng `finishConnect()` |
| `OP_READ` | `SocketChannel`/`DatagramChannel` | Có thể đọc hoặc phát hiện các trạng thái liên quan như EOF/lỗi |
| `OP_WRITE` | `SocketChannel`/`DatagramChannel` | Hiện có khả năng ghi một lượng dữ liệu; không có nghĩa sẽ ghi hết |

Các cờ là **bit mask**, có thể kết hợp:

~~~java
key.interestOps(SelectionKey.OP_READ | SelectionKey.OP_WRITE);
~~~

Tuy nhiên, không phải channel nào cũng hỗ trợ mọi cờ. `validOps()` cho biết các thao tác hợp lệ cho loại channel. Ví dụ, `OP_ACCEPT` không dùng cho `SocketChannel` đã kết nối.

### 2.4. Interest khác readiness

Giả sử `interestOps = OP_READ`. Có byte đến socket, selector đưa key vào tập `selectedKeys` và `key.isReadable()` trả về `true`. Đây là thông báo **readiness**, không phải thông báo rằng ứng dụng đã được trao một message hoàn chỉnh.

- Socket có thể đọc được **một phần** dữ liệu.
- Một kết quả chọn có thể bị ảnh hưởng bởi EOF/lỗi; thao tác I/O vẫn cần xử lý kết quả hoặc exception.
- Tình trạng sẵn sàng có thể thay đổi giữa lúc kiểm tra và lúc gọi I/O.
- `OP_WRITE` thường có thể sẵn sàng khi send buffer còn chỗ. Luôn quan tâm `OP_WRITE`, dù không có gì để gửi, dễ gây vòng lặp đánh thức liên tục.

Vì vậy, quy tắc thực hành là **chỉ bật `OP_WRITE` khi thật sự có dữ liệu đang chờ gửi**, rồi tắt cờ này sau khi gửi hết.

## 3. Dòng đời một server TCP non-blocking

Sơ đồ tổng quát:

~~~mermaid
flowchart TD
    A["Mở Selector"] --> B["Mở ServerSocketChannel"]
    B --> C["configureBlocking(false), bind"]
    C --> D["register(OP_ACCEPT)"]
    D --> E["selector.select()"]
    E --> F["Duyệt selectedKeys và remove từng key"]
    F --> G{"Key sẵn sàng cho thao tác nào?"}
    G -->|ACCEPT| H["accept client, cấu hình non-blocking, register OP_READ"]
    G -->|READ| I["Đọc vào ByteBuffer, xử lý EOF và kết quả 0"]
    G -->|WRITE| J["Ghi phần còn chờ; cập nhật interestOps"]
    H --> K["Đóng hoặc hủy key khi cần"]
    I --> K
    J --> K
    K --> E
~~~

Các bước cơ bản:

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {

    server.configureBlocking(false);
    server.bind(new InetSocketAddress("127.0.0.1", 9000));
    server.register(selector, SelectionKey.OP_ACCEPT);

    while (!Thread.currentThread().isInterrupted()) {
        selector.select();

        Iterator<SelectionKey> iterator =
            selector.selectedKeys().iterator();

        while (iterator.hasNext()) {
            SelectionKey key = iterator.next();
            iterator.remove(); // Bắt buộc xử lý tập selectedKeys đúng cách.

            if (!key.isValid()) {
                continue;
            }

            if (key.isAcceptable()) {
                // Nhận kết nối mới.
            }
            if (key.isReadable()) {
                // Đọc dữ liệu hoặc EOF.
            }
            if (key.isValid() && key.isWritable()) {
                // Gửi tiếp các byte còn lại.
            }
        }
    }
}
~~~

**Vì sao phải gọi `iterator.remove()`?** `selectedKeys()` là tập do ứng dụng tiêu thụ. Selector không tự xóa mọi khóa đã xử lý khỏi tập này. Nếu bỏ quên việc remove, mã có thể lặp xử lý một key cũ hoặc hiểu sai danh sách sự kiện trong các vòng tiếp theo.

**Vì sao kiểm tra `isValid()` trước khi xử lý tiếp?** Trong quá trình đọc, một channel có thể bị đóng hoặc key bị cancel. Gọi những phép kiểm tra hoặc cập nhật khác trên key không hợp lệ có thể gây `CancelledKeyException`.

## 4. ByteBuffer và ý nghĩa của đọc/ghi một phần

### 4.1. Position, limit, capacity

Phần lớn ví dụ Java NIO kết hợp `SocketChannel` với `ByteBuffer`. Ba thông số cần hiểu:

- `capacity`: sức chứa tối đa của buffer;
- `position`: vị trí đọc/ghi tiếp theo;
- `limit`: mốc không được vượt qua trong chế độ hiện tại.

Khi vừa tạo `ByteBuffer.allocate(8)`, ta có `position = 0`, `limit = 8`. Sau khi đọc từ socket vào buffer, position tiến lên. Để ứng dụng đọc ra những byte vừa nhận, gọi `flip()`. Sau khi xử lý, dùng `compact()` giữ dữ liệu chưa xử lý và tạo khoảng trống để đọc tiếp.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

// Chế độ ghi: position = 0, limit = capacity.
int count = socketChannel.read(buffer); // Giả sử count = 5.

// Chuyển sang chế độ đọc: position = 0, limit = 5.
buffer.flip();

while (buffer.hasRemaining()) {
    byte value = buffer.get();
    // Tiêu thụ byte.
}

// Giữ phần chưa tiêu thụ (nếu có), trở về chế độ ghi.
buffer.compact();
~~~

`clear()` đặt lại position/limit để ghi đè dữ liệu cũ; nó **không xóa byte khỏi vùng nhớ** và sẽ làm mất khả năng theo dõi phần dữ liệu chưa xử lý nếu gọi sai thời điểm. `compact()` giữ lại phần chưa đọc, phù hợp cho giao thức có frame chưa đầy đủ.

### 4.2. TCP là luồng byte, không phải luồng message

Nếu client gọi `write()` một lần với 100 byte, server có thể thấy 40 byte trong lần `read()` thứ nhất và 60 byte ở lần sau. Ngược lại, hai lần `write()` nhỏ của client có thể cùng xuất hiện trong một lần đọc phía server.

Bởi vậy, với protocol dạng message cần xác định **framing**:

- Header chứa độ dài: 4 byte độ dài + payload;
- Ký tự phân cách: ví dụ xuống dòng cho giao thức text đơn giản;
- Độ dài cố định: mỗi message có số byte định sẵn.

Không được giả định `read()` trả về đúng một yêu cầu. Khi parse header/payload, phải có giới hạn độ dài và xử lý trường hợp mới nhận **một phần header** hoặc **một phần payload**.

### 4.3. Ghi từng phần là bình thường

Ví dụ muốn gửi 8 KiB nhưng kernel hiện chỉ nhận thêm 2 KiB:

~~~java
ByteBuffer outgoing = ...; // Đã flip, sẵn sàng để đọc ra.
int sent = socketChannel.write(outgoing);

// Nếu outgoing.hasRemaining() == true:
//   dữ liệu chưa được gửi hết;
//   giữ buffer, bật OP_WRITE, gửi tiếp khi sẵn sàng.
~~~

Không được `clear()` hoặc giải phóng buffer khi còn byte chưa gửi. Không được chờ đợi chủ động bằng vòng lặp vô hạn gọi `write()` đến khi hết nếu socket đang không writable.

## 5. Ví dụ hoàn chỉnh: TCP echo server với Selector

Ví dụ thực hành dưới đây sử dụng Java NIO thuần để echo **luồng byte**. Server nhận byte nào thì cố gắng gửi lại byte đó, không tự phân định ranh giới bản tin. Mục đích là quan sát `OP_ACCEPT`, `OP_READ`, `OP_WRITE`, partial write và backpressure cơ bản.

Mỗi client có một buffer tối đa **8 KiB** chứa những byte đã nhận nhưng chưa gửi lại hết. Khi buffer đầy, server tạm tắt `OP_READ` của client đó; khi ghi được và buffer có chỗ trống, server bật đọc trở lại. Đây là cơ chế điều tiết đọc/ghi tối giản để tránh tạo một hàng đợi phản hồi vô hạn trong mã ví dụ.

Lưu thành `NioEchoServer.java`:

~~~java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.util.ArrayList;
import java.util.Iterator;

public final class NioEchoServer {
    private static final int PORT = 9000;
    private static final int BUFFER_SIZE = 8 * 1024;

    private static final class ClientState {
        // Luôn giữ ở chế độ ghi, trừ lúc onWritable() tạm flip.
        final ByteBuffer pendingEcho = ByteBuffer.allocate(BUFFER_SIZE);
        boolean inputClosed;
    }

    public static void main(String[] args) throws IOException {
        try (Selector selector = Selector.open();
             ServerSocketChannel server = ServerSocketChannel.open()) {

            server.configureBlocking(false);
            server.bind(new InetSocketAddress("127.0.0.1", PORT));
            server.register(selector, SelectionKey.OP_ACCEPT);
            System.out.println("Echo server: 127.0.0.1:" + PORT);

            try {
                while (!Thread.currentThread().isInterrupted()) {
                    selector.select();

                    Iterator<SelectionKey> it =
                        selector.selectedKeys().iterator();

                    while (it.hasNext()) {
                        SelectionKey key = it.next();
                        it.remove();

                        if (!key.isValid()) {
                            continue;
                        }

                        try {
                            if (key.isAcceptable()) {
                                onAccept(selector, key);
                            } else {
                                if (key.isReadable()) {
                                    onReadable(key);
                                }
                                if (key.isValid() && key.isWritable()) {
                                    onWritable(key);
                                }
                            }
                        } catch (IOException error) {
                            if (key.channel() instanceof ServerSocketChannel) {
                                throw error; // Lỗi listener: không âm thầm bỏ qua.
                            }
                            closeKey(key); // Lỗi riêng client: đóng kết nối.
                        }
                    }
                }
            } finally {
                // Đóng cả client channels, không chỉ selector và listener.
                for (SelectionKey key : new ArrayList<>(selector.keys())) {
                    closeKey(key);
                }
            }
        }
    }

    private static void onAccept(Selector selector, SelectionKey key)
            throws IOException {
        ServerSocketChannel listener = (ServerSocketChannel) key.channel();
        SocketChannel client;

        // accept() có thể trả về null nếu không còn connection chờ.
        while ((client = listener.accept()) != null) {
            try {
                client.configureBlocking(false);
                client.register(
                    selector,
                    SelectionKey.OP_READ,
                    new ClientState()
                );
            } catch (IOException error) {
                client.close();
                throw error;
            }
        }
    }

    private static void onReadable(SelectionKey key) throws IOException {
        SocketChannel client = (SocketChannel) key.channel();
        ClientState state = (ClientState) key.attachment();

        // pendingEcho đang ở write mode, position = số byte chờ echo.
        int received = client.read(state.pendingEcho);

        if (received == -1) {
            // Peer đóng phía gửi; vẫn cố flush byte đã nhận.
            state.inputClosed = true;
        }

        updateInterest(key, state);
    }

    private static void onWritable(SelectionKey key) throws IOException {
        SocketChannel client = (SocketChannel) key.channel();
        ClientState state = (ClientState) key.attachment();

        state.pendingEcho.flip();
        client.write(state.pendingEcho); // Có thể chỉ ghi một phần.
        state.pendingEcho.compact();     // Giữ phần chưa gửi.

        updateInterest(key, state);
    }

    private static void updateInterest(
            SelectionKey key, ClientState state) {

        if (state.inputClosed && state.pendingEcho.position() == 0) {
            closeKey(key);
            return;
        }

        int interest = 0;

        // Chỉ tiếp tục đọc nếu còn chỗ chứa byte chờ phản hồi.
        if (!state.inputClosed && state.pendingEcho.hasRemaining()) {
            interest |= SelectionKey.OP_READ;
        }

        // Chỉ yêu cầu thông báo WRITE khi thật sự còn byte chờ.
        if (state.pendingEcho.position() > 0) {
            interest |= SelectionKey.OP_WRITE;
        }

        key.interestOps(interest);
    }

    private static void closeKey(SelectionKey key) {
        key.cancel();
        try {
            key.channel().close();
        } catch (IOException ignored) {
            // Bản demo bỏ qua lỗi khi cleanup.
        }
    }
}
~~~

Đặc điểm quan trọng của ví dụ:

1. **Một thread xử lý nhiều client:** chương trình chỉ có một vòng lặp selector; việc gọi `accept`, `read`, `write` diễn ra ngắn gọn trong vòng lặp.
2. **`OP_WRITE` bật có điều kiện:** sau mỗi lần đọc, nếu buffer có dữ liệu chờ, mới bật `OP_WRITE`; khi đã ghi hết, tắt cờ này.
3. **`OP_READ` phản ánh chỗ trống:** lúc `pendingEcho` đầy, server tắt đọc. Sau khi đã gửi được một phần, `compact()` tạo chỗ trống và bật lại đọc.
4. **EOF được xử lý riêng:** khi peer đóng nửa kết nối gửi (`read == -1`), server vẫn gửi nốt byte đã nhận rồi đóng socket.
5. **Không tạo buffer vô hạn:** mỗi kết nối sử dụng buffer có kích thước cố định. Đổi lại, đây chỉ là echo streaming; giao thức nghiệp vụ phức tạp có thể cần chính sách queue, timeout và giới hạn cấp hệ thống.
6. **Tác vụ rất ngắn trên event loop:** đoạn code không gọi database, HTTP đồng bộ hoặc `Thread.sleep()` trong handler.

Các giới hạn cố ý của bản demo: chưa có TLS, giới hạn số client, timeout kết nối, đo metrics, xử lý exception phân loại chi tiết hoặc dừng server bằng API quản trị. Trong hệ thống thực tế còn phải cân nhắc fairness: vòng `accept()` không giới hạn số client mỗi lượt có thể giữ CPU quá lâu nếu kết nối đến liên tục.

### 5.1. Chạy và thử trên localhost

Dùng JDK 17+:

~~~bash
javac NioEchoServer.java
java NioEchoServer
~~~

Mở terminal thứ hai, có thể dùng một TCP client hoặc thử chương trình Java sau (lưu thành `EchoClient.java`):

~~~java
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class EchoClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            byte[] request = "xin chao Netty".getBytes(StandardCharsets.UTF_8);
            socket.getOutputStream().write(request);
            socket.shutdownOutput(); // Thông báo đã gửi xong.

            byte[] response = socket.getInputStream().readAllBytes();
            System.out.println(new String(response, StandardCharsets.UTF_8));
        }
    }
}
~~~

Kết quả mong đợi: `xin chao Netty`. Client này **cố tình dùng blocking Socket** để đơn giản hóa việc thử server; điều đó không làm server mất tính non-blocking. Server demo chỉ bind vào `127.0.0.1`, vì thế không nhận kết nối từ host khác.

### 5.2. Vì sao không bật OP_WRITE từ đầu?

Giả sử một client vừa kết nối, chưa có byte phản hồi. Nếu đăng ký:

~~~java
client.register(selector,
    SelectionKey.OP_READ | SelectionKey.OP_WRITE);
~~~

Socket thường có không gian trong send buffer, nên selector có thể liên tục báo `isWritable() == true` dù ứng dụng không có dữ liệu để gửi. Kết quả là event loop chạy nhiều vòng vô ích, làm tăng CPU. Trong echo server trên, ứng dụng chỉ bật `OP_WRITE` khi `pendingEcho.position() > 0`, loại bỏ vòng lặp không cần thiết.

### 5.3. Vì sao ByteBuffer chỉ flip trong onWritable?

`pendingEcho` được giữ **ở write mode** khi nghỉ giữa các sự kiện. Khi socket báo có thể ghi, server chuyển buffer sang read mode bằng `flip()`, gọi `write()` rồi `compact()`. Cách này duy trì bất biến dễ kiểm tra:

> Sau mỗi callback, `pendingEcho.position()` bằng số byte đã nhận nhưng chưa echo xong.

Nếu quên `compact()` và gọi `clear()` sau một lần ghi thiếu, phần byte còn lại sẽ bị mất. Nếu quên `flip()`, `write()` có thể cố gửi vùng trống thay vì dữ liệu vừa nhận.

## 6. Non-blocking connect ở phía client

Khi client tự dùng `SocketChannel` ở chế độ non-blocking, quá trình `connect()` có thể chưa hoàn tất ngay:

~~~java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);

boolean connected = channel.connect(
    new InetSocketAddress("127.0.0.1", 9000)
);

int initialInterest = connected
    ? SelectionKey.OP_READ
    : SelectionKey.OP_CONNECT;

SelectionKey key = channel.register(selector, initialInterest);

// Trong event loop:
if (key.isConnectable()) {
    SocketChannel client = (SocketChannel) key.channel();
    if (client.finishConnect()) {
        key.interestOps(SelectionKey.OP_READ);
    }
}
~~~

`OP_CONNECT` **không bảo đảm** kết nối thành công; `finishConnect()` có thể ném `IOException` nếu kết nối bị từ chối hoặc xảy ra lỗi. Hãy đóng channel và hủy key đúng cách khi thất bại. Với client gửi dữ liệu, cũng phải quản lý partial write và `OP_WRITE` tương tự server.

Đoạn trên minh họa phần đăng ký và hoàn tất kết nối; nó giả định `selector` và vòng lặp đã được tạo, chưa bao gồm timeout hay mã gửi/nhận dữ liệu đầy đủ.

## 7. Đọc TCP protocol có độ dài frame

Echo server có thể phản hồi byte ngay, nhưng một protocol nghiệp vụ cần xác định khi nào **một bản tin đã đủ**. Giả sử giao thức dùng:

~~~text
[4 byte chiều dài payload - big-endian][payload có đúng N byte]
~~~

Trạng thái ban đầu của parser phải giữ được byte dở dang giữa nhiều lần đọc. Mã minh họa dưới đây giả định `buffer` đã nhận thêm dữ liệu và đang ở write mode:

~~~java
buffer.flip(); // Chuyển sang đọc những byte vừa nhận.

while (buffer.remaining() >= Integer.BYTES) {
    buffer.mark();           // Vị trí bắt đầu header.
    int length = buffer.getInt();

    if (length < 0 || length > MAX_FRAME_BYTES) {
        throw new IllegalArgumentException("Invalid frame length");
    }

    if (buffer.remaining() < length) {
        buffer.reset();       // Chưa đủ payload; giữ cả header.
        break;
    }

    byte[] payload = new byte[length];
    buffer.get(payload);

    // Xử lý trọn vẹn một message; không làm việc blocking tại đây.
    handleFrame(payload);
}

buffer.compact(); // Giữ header/payload chưa hoàn chỉnh để đọc tiếp.
~~~

Cần bố trí `buffer` đủ sức chứa frame lớn nhất cộng kích thước header, hoặc triển khai cơ chế tích lũy dữ liệu có giới hạn rõ ràng. Trong ví dụ thực tế, nên giới hạn tổng số frame đang chờ, tổng bộ nhớ trên mỗi kết nối và độ phức tạp của parser.

**Lưu ý an toàn:** kiểm tra `length` *trước khi* cấp phát `new byte[length]`; không được tin trường length do client cung cấp. Parser phải xử lý trường hợp 2 byte đầu header đến trước, 2 byte sau đến sau, và nhiều frame đến trong một lần đọc.

Trong Netty, những công việc tương tự thường được đóng gói bằng `LengthFieldBasedFrameDecoder` và các handler trong `ChannelPipeline`.

## 8. Reactor pattern: từ Java NIO sang Netty EventLoop

Java NIO cung cấp cơ chế; Reactor là cách **tổ chức hệ thống** dựa trên cơ chế đó.

~~~mermaid
flowchart LR
    A["Nhiều SocketChannel"] --> B["Selector / demultiplexer"]
    B --> C["Vòng lặp Reactor"]
    C --> D["Accept handler"]
    C --> E["Read / decode handler"]
    C --> F["Write / flush handler"]
    E --> G["Xử lý nghiệp vụ ngắn"]
    G --> F
    G --> H["Worker pool cho tác vụ chặn/nặng"]
    H --> I["Đưa kết quả trở lại vòng lặp"]
    I --> F
~~~

Một vòng Reactor điển hình sẽ có:

- **Demultiplexer:** `Selector` cho biết channel nào có sự kiện.
- **Event loop:** luồng lặp nhận và phân phối các sự kiện.
- **Handler:** mã xử lý accept, decode, read, write, exception.
- **Connection state:** dữ liệu riêng của từng kết nối (ví dụ buffer, parser, thời gian truy cập gần nhất).
- **Task queue:** hàng đợi công việc cần chạy trên event loop khi kết quả từ thread khác được chuyển về.

### 8.1. Mô hình một hoặc nhiều Reactor

| Cách tổ chức | Ưu điểm | Giới hạn |
|---|---|---|
| Một selector và một event-loop thread | Dễ hiểu, ít đồng bộ hóa | Một callback chậm gây ảnh hưởng tất cả kết nối cùng loop |
| Một acceptor, nhiều event loop phục vụ kết nối | Phân bổ nhiều kết nối trên nhiều CPU | Thêm routing và quản lý nhóm loop |
| Event loop kết hợp worker pool | Tách xử lý nặng/đồng bộ khỏi I/O | Cần queue giới hạn, timeout, thứ tự kết quả và chiến lược lỗi |

Netty cụ thể hóa các cấu trúc này bằng `EventLoopGroup`, `EventLoop`, `Channel`, `ChannelPipeline`, `ChannelHandler`, `ByteBuf` và các future/promise cho thao tác bất đồng bộ. Với NIO transport, Netty dùng cơ chế tương tự selector ở tầng dưới; với native transport (ví dụ epoll hoặc kqueue), việc triển khai demultiplexing có thể khác, trong khi mô hình lập trình vẫn gần nhau.

### 8.2. Tại sao không được chặn EventLoop?

Một event loop thường phục vụ **nhiều kết nối**. Nếu handler gọi JDBC đồng bộ, `Thread.sleep(5000)` hoặc chờ một tương lai bằng `Future.get()` thì vòng lặp có thể tạm ngừng xử lý những channel khác cùng luồng.

Cách làm là đưa công việc có khả năng chặn sang executor/worker phù hợp và giới hạn số tác vụ được đưa vào. Khi kết quả hoàn thành, lên lịch cập nhật trạng thái kết nối trên event loop; cần quy ước rõ **thread ownership** và thứ tự phản hồi.

Ví dụ ý tưởng:

~~~java
// Pseudocode: worker không sửa trực tiếp trạng thái kết nối.
// Tại worker pool:
Result result = doBlockingWork(input);
eventLoop.execute(() -> sendResponse(channel, result));
~~~

Trong Java NIO thuần không có sẵn `eventLoop.execute()`; ứng dụng phải xây queue chạy trên luồng selector. Netty đã cung cấp API lịch tác vụ trên `EventLoop`.

### 8.3. Đánh thức selector khi có công việc từ thread khác

Giả sử một worker tính toán xong và cần đổi `interestOps`. Không nên để worker sửa đồng thời mọi buffer/trạng thái mà vòng lặp selector đang sử dụng. Có thể chuyển tác vụ sang hàng đợi thread-safe:

~~~java
ConcurrentLinkedQueue<Runnable> pendingTasks =
    new ConcurrentLinkedQueue<>();

// Worker thread:
pendingTasks.offer(() -> {
    if (key.isValid()) {
        key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
    }
});
selector.wakeup(); // Nhắc event loop xử lý pendingTasks.

// Bên trong event loop, sau khi select() trở về:
Runnable task;
while ((task = pendingTasks.poll()) != null) {
    task.run();
}
~~~

Đây là đoạn **minh họa cơ chế**, yêu cầu thêm các import `java.util.concurrent.ConcurrentLinkedQueue` và `java.nio.channels.SelectionKey`, đồng thời logic trong task phải tuân thủ hợp đồng sở hữu buffer, đóng kết nối và xử lý lỗi. `wakeup()` chỉ đánh thức selector; nó **không tự chạy** task. Trong ứng dụng thực, nên đặt queue processing ở vị trí cố định của vòng lặp và giới hạn công việc mỗi lượt để duy trì fairness.

## 9. Backpressure, tài nguyên và lỗi dễ mắc

### 9.1. Backpressure ở cả hai hướng

Khi nguồn dữ liệu nhanh hơn đích nhận, dữ liệu phải chờ ở đâu đó: kernel buffers, application buffers hoặc hàng đợi nghiệp vụ. Không kiểm soát sẽ khiến bộ nhớ và độ trễ tăng.

Một chiến lược non-blocking tối thiểu:

1. Giới hạn số byte đang chờ ghi cho mỗi kết nối và giới hạn tổng cho server.
2. Chỉ bật `OP_WRITE` khi còn byte phải gửi; không busy-spin nếu `write()` trả 0.
3. Tạm dừng `OP_READ` khi buffer/queue đầu ra đầy, bật lại khi có khả năng nhận thêm.
4. Với queue nghiệp vụ đã đầy, từ chối yêu cầu hoặc đóng kết nối theo chính sách đã công bố.
5. Theo dõi tình trạng queue, write-zero, thời gian kết nối không tiến triển và các lần từ chối.

**Điều tiết đọc không giải quyết mọi dạng quá tải**: kernel vẫn có buffering, client có thể gửi thêm, nghiệp vụ có thể tiếp tục tạo kết quả và nhiều kết nối có thể cùng tích tụ dữ liệu. Cần giới hạn cấp hệ thống và giám sát theo tải thực.

### 9.2. Không nhầm readiness với completion

Java NIO `Selector` theo dõi **I/O readiness**: có khả năng đọc/ghi. Điều này khác với mô hình **completion notification** thường liên quan tới AsynchronousChannelGroup và `AsynchronousSocketChannel`. Trong mô hình readiness, ứng dụng tự gọi `read()/write()` sau khi được báo; trong mô hình completion, ứng dụng nhận thông báo khi một thao tác đã hoàn thành.

Tên gọi "bất đồng bộ" của hệ thống không cho phép bỏ qua việc xử lý `0`, partial write, EOF, exception hoặc thứ tự sự kiện.

### 9.3. Vòng đời key, channel và selector

- Khi một client thất bại: `key.cancel()`, đóng `SocketChannel`, giải phóng các buffer/trạng thái liên quan.
- `key.cancel()` hủy đăng ký, nhưng không thay thế việc **đóng socket**.
- Khi dừng server: dừng nhận kết nối mới, xử lý hoặc hủy công việc đang chờ theo chính sách, đóng các client channel và sau đó đóng listener/selector.
- Nên lưu số lượng kết nối đang mở để phát hiện resource leak; không mặc định đóng `Selector` sẽ tự đóng tất cả socket đã đăng ký.

### 9.4. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| CPU cao khi server rảnh | Bật `OP_WRITE` vĩnh viễn; vòng lặp tự polling `read() == 0` | Chỉ quan tâm WRITE khi có byte chờ; dùng `select()` |
| Mất byte hoặc echo thiếu | Ghi một lần rồi `clear()` dù buffer còn dữ liệu | Kiểm tra `hasRemaining()`, giữ dữ liệu và đăng ký WRITE |
| Parse sai hoặc ghép lẫn message | Giả định TCP giữ ranh giới `write()` | Dùng length-prefix/delimiter và parser tích lũy |
| Không có sự kiện mới dù socket mở | Không đăng ký đúng interest hoặc key không hợp lệ | Kiểm tra `interestOps`, `validOps`, `isValid` |
| Không đăng ký được channel | Chưa `configureBlocking(false)` | Chuyển channel sang non-blocking trước `register` |
| Loop bị đứng khi một client gửi yêu cầu | Callback thực hiện JDBC/HTTP blocking | Offload, đặt timeout và queue giới hạn |
| RAM tăng theo số client chậm | Hàng đợi write không giới hạn | Giới hạn bộ nhớ, tạm dừng read, áp dụng quá tải |
| Exception khi chuyển luồng xử lý | Đụng trạng thái của channel không đồng bộ | Serialize tác vụ qua event loop, dùng `wakeup()` |
| Socket nhiều nhưng không còn sử dụng | Quên đóng socket sau `cancel()` hoặc lỗi | Cleanup tài nguyên trong mọi đường kết thúc |

## 10. Selector có phải luôn tốt hơn blocking I/O?

Không. Với ít kết nối và xử lý đơn giản, thiết kế blocking hoặc virtual threads (Java 21+) có thể dễ lập trình và bảo trì hơn. `Selector` phù hợp khi cần **một số nhỏ luồng quản lý nhiều kết nối**, điều khiển readiness và quản lý buffer rõ ràng. Đổi lại, lập trình viên phải tự duy trì state machine, framing, hàng đợi ghi, timeout và vòng đời kết nối.

Một ứng dụng HTTP chuẩn thường nên bắt đầu từ framework hoặc client thư viện cấp cao. Một gateway có giao thức TCP/UDP tùy biến, nhiều kết nối dài và codec riêng có thể hưởng lợi từ Netty, vốn che bớt nhiều mã cơ sở về selector và cung cấp pipeline handler, buffer management và transport phù hợp.

**Đừng suy luận rằng ứng dụng dùng Selector sẽ nhanh hơn mọi phương án khác.** Phải so sánh cùng khối lượng xử lý và đo p95/p99 latency, throughput, CPU, memory, số kết nối ổn định và hành vi dưới tải cao.

## 11. Thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Nhận diện interest và readiness

Một `SocketChannel` đăng ký `OP_READ`. Selector trả về key với `isReadable() == true`, nhưng `read()` trả 0. Hãy giải thích vì sao không được quay vòng liên tục gọi `read()`; vòng lặp nên làm gì tiếp theo? Nếu `read() == -1` thì khác gì?

**Gợi ý:** readiness không phải bảo đảm có một message đầy đủ. Kết thúc hoặc chuyển xử lý trạng thái, giữ interest phù hợp, rồi tiếp tục vòng `select()`; EOF phải được quản lý theo chính sách đóng hoặc half-close.

### Bài tập 2 — Thử partial write và backpressure

Từ echo server, tạo nhiều client gửi dữ liệu lớn trong khi đọc phản hồi rất chậm. Theo dõi `pendingEcho.position()`, số lần `write() == 0` và sự thay đổi của `interestOps`. Giải thích vì sao khi buffer đầy phải tắt `OP_READ` và khi buffer đã trống phải tắt `OP_WRITE`.

**Kỳ vọng:** buffer không vượt quá 8 KiB mỗi kết nối ở tầng ứng dụng; dù vậy, tổng bộ nhớ server vẫn cần tính thêm kernel buffers và trạng thái của các kết nối.

### Bài tập 3 — Framing length-prefix

Thiết kế một decoder có giới hạn tối đa 64 KiB payload. Client gửi header 4 byte thành hai đợt (2 + 2), rồi payload thành ba đợt. Hãy mô tả vị trí `position/limit` sau mỗi lần `flip/compact`, chỉ phát message khi payload đã đủ, và từ chối length âm hoặc quá giới hạn.

### Bài tập 4 — Đối chiếu Java NIO và Netty

Điền bảng theo hiểu biết của bạn:

| Trách nhiệm | Java NIO thuần | Netty |
|---|---|---|
| Đợi sự kiện I/O | `Selector` và `select()` | `EventLoop`/transport implementation |
| Quản lý kết nối TCP | `SocketChannel` + `SelectionKey` | `Channel` |
| Đọc/ghi và quản lý buffer | `ByteBuffer` | `ByteBuf` (có thể dùng reference counting) |
| Tách frame, codec | Tự triển khai parser/encoder | Codec handlers trong `ChannelPipeline` |
| Chạy handler tuần tự theo luồng I/O | Tự xây vòng lặp Reactor | `EventLoop` và handler callbacks |
| Kiểm thử pipeline | Tự tạo harness/test socket | `EmbeddedChannel` cho nhiều handler test |

Khi làm với Netty, hãy nhớ: nhận thông báo `channelRead`, ghi bằng `writeAndFlush`, quản lý `ByteBuf`/reference counting, và tránh chặn event loop là các phần tiếp theo của những nguyên tắc non-blocking I/O vừa học.

## 12. Tổng kết kiến thức cần nắm

- `Channel` đại diện kênh I/O; `Selector` tập hợp sự kiện; `SelectionKey` giữ đăng ký, interest và readiness.
- Non-blocking socket có thể đọc 0 byte, đọc EOF hoặc ghi một phần; chương trình phải xử lý các kết quả này.
- `OP_WRITE` chỉ nên bật khi có dữ liệu chờ; `selectedKeys` cần được tiêu thụ đúng; `interestOps` điều khiển sự kiện mà vòng lặp muốn nhận.
- `ByteBuffer.flip()` giúp đọc dữ liệu đã nhận; `compact()` giữ phần chưa xử lý. TCP cần framing nếu ứng dụng xử lý message.
- Reactor tách phần chờ I/O khỏi logic handler, là nền tảng để hiểu `EventLoop`, `Channel`, codec và pipeline của Netty.
- Ứng dụng cần quản lý backpressure, giới hạn tài nguyên, timeout, lỗi và tránh tác vụ blocking ngay trong event loop.

Khi nắm vững ba lớp **Channel – Selector – SelectionKey**, bạn sẽ hiểu vì sao Netty tổ chức hoạt động quanh EventLoop và ChannelPipeline, cũng như những vấn đề Netty hỗ trợ giải quyết thay cho việc tự viết một Reactor từ đầu.
