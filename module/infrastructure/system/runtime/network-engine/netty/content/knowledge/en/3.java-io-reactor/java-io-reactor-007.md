# Reactor và Proactor khác nhau ở cơ chế thông báo

> **Chương:** Java I/O và Reactor  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline/handler, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Khi xây dựng server có hàng nghìn kết nối, ta cần biết **khi nào socket có thể đọc/ghi** và **khi nào một thao tác đọc/ghi đã hoàn thành**. Hai câu hỏi này dẫn đến hai mô hình xử lý sự kiện quan trọng: **Reactor** và **Proactor**. Điểm khác biệt nền tảng của chúng là **nội dung của thông báo nhận được từ cơ chế I/O**, qua đó quyết định ai chủ động thực hiện thao tác I/O.

Trong phạm vi Netty và Java, hiểu đúng điểm này giúp bạn chọn API hợp lý, tổ chức EventLoop và pipeline, xử lý đọc/ghi một phần, kiểm soát backpressure và tránh làm chặn các luồng phục vụ nhiều kết nối.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **readiness notification** (thông báo sẵn sàng) trong Reactor và **completion notification** (thông báo hoàn tất thao tác) trong Proactor.
2. Vẽ đúng thời điểm ứng dụng gọi `read`/`write` trong từng mô hình và xác định ai đang quản lý thao tác I/O.
3. Liên hệ **Java NIO `Selector`**, `SelectionKey` và non-blocking `SocketChannel` với mô hình Reactor.
4. Liên hệ API **Java NIO.2 `AsynchronousSocketChannel`**, `CompletionHandler` với phong cách Proactor, đồng thời phân biệt API bất đồng bộ với cách triển khai thật của provider/OS.
5. Giải thích vai trò của Netty `EventLoop`, `Channel` và `ChannelPipeline` trong kiến trúc định hướng Reactor.
6. Xử lý đúng partial read/write, trạng thái buffer, luồng callback, backpressure và vòng đời tài nguyên.
7. Chọn cách kiểm thử để xác minh logic pipeline và hành vi I/O thực tế.

## 2. Bối cảnh: vì sao không chờ một thread cho mỗi socket?

Trong mô hình blocking đơn giản, mã như sau có thể dừng chờ dữ liệu từ một kết nối:

```java
Socket socket = serverSocket.accept();  // Chờ client.
InputStream input = socket.getInputStream();
int n = input.read(bytes);               // Có thể chờ byte được gửi tới.
```

Nếu cần phục vụ rất nhiều kết nối ít gửi dữ liệu, mỗi thread chờ `read` có thể làm tăng tài nguyên và chi phí điều phối. Mục tiêu của I/O event-driven là **tách việc chờ diễn biến của socket ra khỏi công việc xử lý nghiệp vụ**.

Có ít nhất hai cách tiếp cận:

- **Reactor:** Ứng dụng đăng ký quan tâm đến trạng thái sẵn sàng của socket. Hệ thống thông báo “có thể thử đọc/ghi”; handler của ứng dụng **thực hiện lệnh đọc/ghi**.
- **Proactor:** Ứng dụng **khởi phát một thao tác I/O bất đồng bộ** trước. Khi thao tác đó hoàn tất, hệ thống thông báo kết quả để ứng dụng xử lý.

Cả hai có thể tránh mô hình mỗi kết nối một thread. Chúng không mặc nhiên bảo đảm mọi thao tác là non-blocking ở toàn bộ tầng ứng dụng: callback vẫn có thể chứa mã blocking, và một API async có thể được provider triển khai bằng thread pool.

## 3. Reactor: thông báo “I/O đã sẵn sàng”

**Reactor** dựa trên readiness events. Ứng dụng theo dõi nhiều nguồn I/O thông qua một bộ phân phối sự kiện, ví dụ Java NIO `Selector`. Khi hệ thống nhận thấy socket có khả năng đọc, ghi, nhận kết nối hoặc hoàn tất kết nối, ứng dụng được đánh thức và thực hiện bước tiếp theo.

```mermaid
sequenceDiagram
    participant App as Ứng dụng / EventLoop
    participant Poller as Selector / epoll / kqueue
    participant OS as Kernel TCP socket
    App->>Poller: Đăng ký quan tâm OP_READ
    App->>Poller: select() chờ sự kiện
    OS-->>Poller: Socket có dữ liệu để đọc
    Poller-->>App: READ_READY
    App->>OS: read(buffer) trên socket non-blocking
    OS-->>App: n byte, 0 hoặc -1
    App->>App: Giải mã, xử lý; tiếp tục theo dõi
```

### Ba điểm quan trọng

1. **Thông báo chỉ nói về khả năng thực hiện I/O ở thời điểm được quan sát.** Nó không nói rằng ứng dụng đã đọc dữ liệu.
2. **Ứng dụng/transport chủ động gọi I/O sau thông báo.** Với Java NIO, ta gọi `SocketChannel.read(ByteBuffer)` hoặc `write(ByteBuffer)`.
3. **Lệnh I/O phải phù hợp chế độ non-blocking.** Thao tác có thể trả về `0` khi chưa chuyển được byte nào; `read` trả `-1` khi đạt EOF. Một lần gọi không nhất thiết đọc/ghi toàn bộ thông điệp.

Ví dụ sự kiện liên quan Java NIO:

| `SelectionKey` | Nội dung sẵn sàng | Việc ứng dụng thường làm |
| --- | --- | --- |
| `OP_ACCEPT` | Server socket có kết nối đang chờ nhận | `ServerSocketChannel.accept()` |
| `OP_CONNECT` | Kết nối non-blocking có thể được hoàn tất | `SocketChannel.finishConnect()` |
| `OP_READ` | Có thể thử đọc / có trạng thái đọc cần xử lý | `SocketChannel.read(...)`, giải mã frame |
| `OP_WRITE` | Có thể thử ghi thêm vào socket | `SocketChannel.write(...)` với byte còn pending |

**Lưu ý:** `OP_WRITE` thường xuyên sẵn sàng khi socket còn dung lượng gửi. Nếu luôn đăng ký quan tâm đến `OP_WRITE` dù ứng dụng không có dữ liệu pending, event loop có thể bị đánh thức liên tục và tiêu tốn CPU. Chỉ kích hoạt quan tâm `OP_WRITE` khi còn dữ liệu chờ ghi, rồi tắt khi đã xong.

### Mức sẵn sàng không đồng nghĩa ranh giới thông điệp

TCP truyền **luồng byte**. Một lệnh gửi `"HELLO\n"` có thể được đọc thành `"HE"` và `"LLO\n"`; hai lần gửi cũng có thể xuất hiện trong một lần đọc. Reactor chỉ báo có khả năng đọc, không tự tách message. Vì vậy, ở Netty cần framing decoder như `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder`.

### Readiness kiểu level-triggered và edge-triggered

Một số cơ chế poller như Linux `epoll` hỗ trợ cách thông báo:

- **Level-triggered:** Khi điều kiện sẵn sàng vẫn đúng, poller có thể tiếp tục thông báo qua các vòng đợi tiếp theo.
- **Edge-triggered:** Poller báo khi trạng thái thay đổi liên quan đến sẵn sàng; để không bỏ lỡ dữ liệu còn tồn đọng, code non-blocking thường **đọc/ghi cho đến khi thao tác trả “would block”** (ví dụ `EAGAIN`), sau đó chờ sự kiện mới.

Đây là **hai cách kích hoạt readiness**, không biến Reactor thành Proactor. Java NIO `Selector` cung cấp API readiness thống nhất; cách Netty dùng epoll/kqueue nội bộ phụ thuộc transport và phiên bản. Ứng dụng Netty không nên tự suy luận rằng mỗi `channelRead` ứng với một kernel notification.

## 4. Proactor: thông báo “thao tác I/O đã hoàn thành”

Với **Proactor**, ứng dụng đăng ký *một thao tác cụ thể* như “đọc dữ liệu vào buffer này” hoặc “ghi các byte này”, sau đó hệ thống I/O/provider thực thi thao tác bất đồng bộ và gọi callback hoặc hoàn tất future khi có kết quả.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant API as Async I/O API / provider
    participant OS as Kernel / I/O subsystem
    App->>API: read(buffer, CompletionHandler)
    API->>OS: Khởi phát thao tác đọc
    Note over App,OS: Ứng dụng tiếp tục công việc khác
    OS-->>API: Thao tác đọc hoàn tất
    API-->>App: completed(n byte, buffer)
    App->>App: Lấy dữ liệu đã được chuyển, xử lý
    App->>API: Đăng ký lần đọc tiếp theo
```

Điểm mấu chốt:

1. **Yêu cầu đọc/ghi được gửi đi trước thông báo.** Callback hoàn tất gắn với một thao tác I/O đã được khởi phát.
2. **Callback báo kết quả của thao tác**, ví dụ số byte đã chuyển, EOF hoặc lỗi; ứng dụng không cần phát lệnh đọc *cho cùng thao tác đã hoàn thành*.
3. **Ứng dụng vẫn phải quyết định thao tác kế tiếp**, chẳng hạn đọc thêm sau một callback, gửi phản hồi hoặc đóng kết nối.
4. **Hoàn tất một thao tác đọc/ghi không có nghĩa hoàn tất một thông điệp ứng dụng.** Một lần đọc có thể ít hơn khung dữ liệu cần thiết; một lần ghi có thể chuyển ít hơn số byte được yêu cầu.
5. **Completion không đồng nghĩa đối tác đã xử lý dữ liệu.** Một callback ghi thành công ở phía gửi không thay thế ACK ở tầng nghiệp vụ.

Trên một số nền tảng, cơ chế I/O completion thực sự được hỗ trợ bởi hệ điều hành, chẳng hạn Windows I/O Completion Ports (IOCP). Các API như Java NIO.2 cung cấp **hợp đồng completion** cho chương trình; **cách provider thực hiện bên dưới có thể khác nhau**: native completion, readiness kết hợp worker hoặc thread pool. Vì vậy không nên suy ra mọi API có `CompletionHandler` đều do kernel trực tiếp thực hiện toàn bộ I/O bất đồng bộ.

## 5. Đối chiếu hai mô hình qua một sự kiện đọc

Giả sử client gửi `PING\n` đến server:

| Câu hỏi | Reactor | Proactor |
| --- | --- | --- |
| Ứng dụng bắt đầu bằng việc gì? | Đăng ký quan tâm **khả năng đọc** | Gửi trước **yêu cầu đọc vào buffer** |
| Điều gì được thông báo? | “Socket có thể đọc” | “Thao tác đọc đã hoàn tất” |
| Sau thông báo, ai gọi lệnh đọc của thao tác này? | Handler/transport phía ứng dụng gọi `read` | Không cần gọi lại cho **thao tác vừa hoàn tất**; dữ liệu/kết quả đã có |
| Dữ liệu nằm trong buffer ứng dụng khi callback chạy? | Phải đọc vào buffer sau thông báo | Thường đã được chuyển vào buffer được chỉ định trong yêu cầu async read |
| Số byte có thể là một phần? | Có | Có |
| Cần tạo request đọc tiếp? | Tiếp tục quan tâm readiness / đọc khi sẵn sàng | Thường phải khởi phát async read tiếp theo |
| Ví dụ API | Java NIO `Selector` + non-blocking `SocketChannel` | Java NIO.2 `AsynchronousSocketChannel` + `CompletionHandler` |
| Phần mềm ứng dụng có thể blocking trong callback? | Có thể, và gây hại | Có thể, và gây hại cho thread completion/worker |
| Kết quả ghi có chứng minh peer xử lý xong? | Không | Không |

Hai mô hình thường được mô tả ngắn gọn:

```text
Reactor:
    Quan tâm READ_READY → nhận sự kiện → tự gọi read() → xử lý dữ liệu

Proactor:
    Khởi phát async read(buffer) → nhận READ_COMPLETED → xử lý dữ liệu
```

Đây là **khác biệt về giao diện điều phối I/O**. Trong hệ thống thực tế, các thành phần có thể pha trộn nhiều cơ chế; không nên dán nhãn cả hệ thống chỉ dựa vào việc có một callback hay một future.

## 6. Ví dụ Java NIO Selector: đọc khi có readiness

Ví dụ sau xây một server quan sát số byte nhận được bằng Java NIO. Nó **chỉ minh họa cơ chế Reactor**; byte được đọc rồi bỏ qua, chưa có giao thức/framing hoặc phản hồi cho client.

Đây là **toàn bộ ví dụ có thể biên dịch**, sử dụng `java.util.Iterator` để duyệt các sự kiện được chọn:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.util.Iterator;

public final class ReactorReadServer {
    public static void main(String[] args) throws IOException {
        try (Selector selector = Selector.open();
             ServerSocketChannel server = ServerSocketChannel.open()) {

            server.configureBlocking(false);
            server.bind(new InetSocketAddress(9000));
            server.register(selector, SelectionKey.OP_ACCEPT);

            while (true) {
                selector.select(); // Chờ readiness, không spin liên tục.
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
                            SocketChannel client = server.accept();
                            if (client != null) {
                                client.configureBlocking(false);
                                client.register(
                                    selector,
                                    SelectionKey.OP_READ,
                                    ByteBuffer.allocate(4096)
                                );
                            }
                        } else if (key.isReadable()) {
                            SocketChannel client = (SocketChannel) key.channel();
                            ByteBuffer buffer = (ByteBuffer) key.attachment();

                            buffer.clear();
                            int n = client.read(buffer); // I/O thật sau readiness.

                            if (n == -1) {
                                key.cancel();
                                client.close();
                            } else if (n > 0) {
                                System.out.println("Read " + n + " bytes");
                            }
                            // n == 0: chưa có byte đọc được, chờ lượt sau.
                        }
                    } catch (IOException error) {
                        key.cancel();
                        key.channel().close();
                    }
                }
            }
        }
    }
}
```

**Điểm quan sát:** `selector.select()` trả về các selection keys có sự kiện. **Chỉ sau đó** code mới gọi `client.read(buffer)`. Mặc dù socket đã được đánh dấu readable, `read` vẫn có thể trả `0`; khi EOF, nó trả `-1`. Ở đây mỗi lần nhận một khối byte sẽ in số byte và bỏ nội dung đi. Muốn giải mã thông điệp, bạn phải **lưu dữ liệu tích lũy giữa các lần đọc** và xử lý ranh giới frame; không thể `clear()` rồi vứt dữ liệu chưa đủ frame như ví dụ quan sát này.

Để xây server hai chiều, cần thêm logic ghi:

- Dùng `ByteBuffer` outbound giữ những byte chưa ghi hết.
- Khi `SocketChannel.write(buffer)` chỉ tiêu thụ một phần, giữ nguyên `position` của buffer.
- Bật `OP_WRITE` khi còn byte pending; tắt `OP_WRITE` khi hàng đợi đã rỗng.
- Không dùng `while` bận chờ ghi thành công trong một handler readiness.

Trong Java NIO, `Selector` có thể phục vụ nhiều `SocketChannel` trong một thread. Nếu xử lý nghiệp vụ ngay trên thread đó quá lâu, các kết nối khác cùng chịu độ trễ.

## 7. Ví dụ Java NIO.2: nhận completion sau khi đã yêu cầu đọc

API Java NIO.2 cho phép khởi phát đọc bằng `AsynchronousSocketChannel.read` và nhận kết quả qua `CompletionHandler`. Đoạn minh họa dưới đây sử dụng một TCP server lắng nghe cổng 9001; mỗi kết nối đăng ký một lần đọc rồi tiếp tục đăng ký lần tiếp theo sau callback hoàn tất. Không xây framing hoặc phản hồi nhằm giữ trọng tâm vào completion.

```java
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.CompletionHandler;
import java.io.IOException;
import java.util.concurrent.CountDownLatch;

public final class CompletionReadServer {
    public static void main(String[] args) throws Exception {
        AsynchronousServerSocketChannel server =
            AsynchronousServerSocketChannel.open()
                .bind(new InetSocketAddress(9001));

        System.out.println("Listening on :9001");
        acceptNext(server);

        // Chỉ giữ thread main tồn tại; không chạy trong completion callback.
        new CountDownLatch(1).await();
    }

    private static void acceptNext(AsynchronousServerSocketChannel server) {
        server.accept(null,
            new CompletionHandler<AsynchronousSocketChannel, Void>() {
                @Override
                public void completed(AsynchronousSocketChannel client,
                                      Void ignored) {
                    acceptNext(server); // Tiếp tục chấp nhận kết nối khác.
                    readNext(client, ByteBuffer.allocate(4096));
                }

                @Override
                public void failed(Throwable error, Void ignored) {
                    // Ví dụ tối giản: quan sát lỗi; hệ thống thật cần
                    // retry có giới hạn, shutdown/giải phóng tài nguyên.
                    error.printStackTrace();
                }
            });
    }

    private static void readNext(AsynchronousSocketChannel client,
                                 ByteBuffer buffer) {
        buffer.clear();
        client.read(buffer, buffer,
            new CompletionHandler<Integer, ByteBuffer>() {
                @Override
                public void completed(Integer n, ByteBuffer buf) {
                    if (n == -1) {
                        closeQuietly(client);
                        return;
                    }

                    if (n > 0) {
                        buf.flip();
                        System.out.println("Read " + n + " bytes");
                        // Ở đây chỉ quan sát, chưa parse hoặc lưu byte.
                    }

                    // Thao tác cũ đã hoàn tất: đăng ký async read tiếp.
                    readNext(client, buf);
                }

                @Override
                public void failed(Throwable error, ByteBuffer buf) {
                    error.printStackTrace();
                    closeQuietly(client);
                }
            });
    }

    private static void closeQuietly(AsynchronousSocketChannel client) {
        try {
            client.close();
        } catch (IOException ignored) {
            // Không còn cách khôi phục kết nối đang đóng.
        }
    }
}
```

Ở mô hình này, **`client.read(buffer, buffer, handler)` được gọi trước** khi callback `completed` được kích hoạt. Khi callback nhận số byte `n > 0`, chúng đã được đưa vào buffer của thao tác vừa hoàn thành, nên không cần gọi một lệnh đọc bổ sung cho đúng phần byte đó. Việc gọi `readNext` là **khởi phát lần đọc kế tiếp**, không phải đọc lại dữ liệu của completion cũ.

**Giới hạn của ví dụ:** Đây là code quan sát/phòng thí nghiệm, không phải server production. Nó không giới hạn số kết nối, không xử lý framing, không có timeout/idling policy, retry accept an toàn, cơ chế dừng server hoặc tách logging blocking khỏi callback. Một provider có thể chạy callback trên một pool thread và có cách triển khai I/O khác nhau theo hệ điều hành; ví dụ chỉ chứng minh **giao diện completion của Java NIO.2**.

### An toàn buffer khi dùng completion

Trong thời gian một asynchronous read chưa hoàn tất:

- **Không sửa hoặc tái sử dụng** `ByteBuffer` của thao tác từ thread khác.
- Chỉ đọc dữ liệu từ buffer sau khi callback/future báo hoàn tất (và thực hiện `flip()`/`compact()` theo cách xử lý).
- Với TCP, nhiều callback có thể chứa các phần của cùng một frame, nên phải giữ vùng tích lũy hoặc decoder.
- Tránh khởi phát các thao tác read chồng chéo không được API cho phép; `AsynchronousSocketChannel` có thể báo `ReadPendingException` nếu đã có một read đang chờ. Tương tự với write đang chờ có `WritePendingException`.
- Callback completion có thể đến từ thread do provider quản lý; nếu nhiều callback/task chia sẻ trạng thái phiên, cần xác định chính sách đồng bộ và vòng đời object.

Một lần `read` hoàn thành với `n` byte không đồng nghĩa đã đọc xong yêu cầu HTTP, dòng dữ liệu hay message dài. Async write cũng có thể hoàn tất với ít byte hơn còn lại trong buffer: phải kiểm tra `hasRemaining()` và khởi phát phần ghi tiếp theo.

## 8. Netty áp dụng Reactor như thế nào?

Trong cách triển khai Netty 4.x quen thuộc với NIO, epoll hoặc kqueue, mô hình tổng thể thường được mô tả là **Reactor**:

```mermaid
flowchart LR
    C["TCP clients"] --> K["Kernel socket readiness"]
    K --> E["Netty EventLoop"]
    E --> CH["Channel read/write"]
    CH --> P["ChannelPipeline"]
    P --> D["Frame / message decoder"]
    D --> H["Application handler"]
    H --> O["Outbound handlers"]
    O --> CH
```

- `ServerBootstrap` cấu hình server channel lắng nghe; boss EventLoop thường xử lý việc nhận kết nối.
- Worker `EventLoop` gắn với các child `SocketChannel` và xử lý sự kiện đọc/ghi của nhiều kết nối.
- Netty transport dùng readiness để thực hiện I/O non-blocking; sau khi đọc bytes, nó chuyển chúng qua `ChannelPipeline` thành các sự kiện/message.
- `ChannelInboundHandler` và `ChannelOutboundHandler` xử lý các tầng giao thức, codec và nghiệp vụ.
- API như `channel.writeAndFlush(...)` trả về `ChannelFuture` để theo dõi quá trình ghi bất đồng bộ trong Netty.

**Có future/callback không tự biến Netty thành Proactor.** `ChannelFutureListener` là một cách quan sát hoàn thành thao tác Netty; cơ chế thúc đẩy I/O của transport Netty NIO vẫn dựa trên readiness. Khác biệt chính là **OS/API thông báo điều kiện sẵn sàng hay thông báo kết quả của I/O đã khởi phát**.

### Ví dụ pipeline Netty trong mô hình Reactor

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class DemoInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast(new LineBasedFrameDecoder(8192))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String line) {
                    // Khi transport đã đọc bytes và decoder tạo message,
                    // handler chỉ xử lý nghiệp vụ, không tự gọi socket.read().
                    ctx.writeAndFlush("ACK: " + line + "\n");
                }

                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    cause.printStackTrace();
                    ctx.close();
                }
            });
    }
}
```

Điểm khác ví dụ `Selector` thuần Java: code ứng dụng Netty **không trực tiếp** kiểm tra `SelectionKey.OP_READ` hay gọi `SocketChannel.read(ByteBuffer)` của JDK. Netty che các chi tiết đó bằng Channel, EventLoop và callback handler. Tuy nhiên, về cơ chế transport, mô hình Netty NIO/epoll/kqueue vẫn chủ yếu là **readiness → Netty đọc/ghi → pipeline callback**.

Ở đường gửi, `ctx.writeAndFlush(...)` đi ngược qua các handler outbound để mã hóa `String` trước khi transport gửi bytes. Việc hoàn thành future không chứng minh client đã xử lý `ACK`; nếu giao thức yêu cầu bảo đảm nghiệp vụ, cần một phản hồi xác nhận riêng.

### Một EventLoop có thể phục vụ nhiều Channel

```text
Worker EventLoop #1
  ├─ Channel A: socket ready → read → decode → handler
  ├─ Channel B: pending write → retry khi ready
  ├─ Channel C: chạy task được schedule
  └─ Chờ/nhận các readiness events mới
```

Netty giúp giảm số lượng thread so với mô hình thread-per-connection, nhưng không miễn phí CPU: nếu một handler dùng `Thread.sleep()`, truy vấn database đồng bộ hoặc xử lý tính toán quá nặng trên EventLoop, các Channel cùng EventLoop sẽ chậm theo. Khi cần công việc blocking, dùng executor ngoài EventLoop, sau đó điều phối kết quả về Channel/EventLoop phù hợp.

## 9. Readiness và completion khi đọc/ghi một phần

Hai mô hình khác nhau về thông báo, nhưng **đều phải xử lý partial I/O**.

### Ví dụ partial write

Giả sử có 10 KiB dữ liệu cần gửi:

- **Reactor:** Socket writable, ứng dụng `write(buffer)` nhưng kernel nhận 4 KiB. `ByteBuffer` còn 6 KiB. Ứng dụng giữ phần còn lại, tiếp tục khi có điều kiện ghi. Không được reset `position` để ghi lại 4 KiB đã gửi.
- **Proactor:** Ứng dụng yêu cầu async write 10 KiB. Completion báo đã chuyển 4 KiB. Ứng dụng kiểm tra `buffer.hasRemaining()` và khởi phát async write tiếp cho 6 KiB còn lại.

Tương tự, đối với read:

- Một readiness event có thể dẫn đến `read` trả `0`, một số byte, hoặc `-1` nếu EOF.
- Một completion callback có thể báo một số byte nhỏ hơn độ dài message dự kiến, lỗi, hoặc EOF; buffer và decoder vẫn phải ghép đủ frame.

**Không có mô hình nào tự sửa lỗi protocol framing**. Với TCP, hệ thống phải biết ranh giới message thông qua delimiter, length prefix, fixed length hoặc parser có trạng thái.

### Tại sao gọi `read` nhiều lần không phải busy wait?

Trong Reactor, vòng đọc non-blocking có thể tiếp tục chừng nào thao tác vẫn trả bytes. Khi `read` trả `0`/would-block, phải quay về chờ readiness thay vì lặp liên tục. Trong Proactor, callback thường khởi phát một async read mới; thao tác mới được provider hoàn tất khi có kết quả, không đồng nghĩa callback tự ngủ chờ trong một vòng `while`.

Tránh “đọc đến đủ message” bằng vòng `while` trên EventLoop nếu mỗi bước có thể chặn; nên dùng decoder tích lũy dữ liệu và trả quyền cho hệ thống điều phối I/O.

## 10. Đâu là lựa chọn phù hợp?

Không có câu trả lời “Proactor luôn nhanh hơn” hay “Reactor luôn dễ hơn” cho mọi hệ thống. Hai mô hình đều có thể mở rộng tốt nếu thiết kế, runtime, kernel và ứng dụng phù hợp.

| Tiêu chí lựa chọn | Reactor / readiness | Proactor / completion |
| --- | --- | --- |
| API thân thuộc trong Java | `Selector`, `SocketChannel` non-blocking | `AsynchronousSocketChannel`, `CompletionHandler` |
| Quy trình quan sát | Chờ socket ready, tự gọi read/write | Gửi request async, chờ kết quả completion |
| Xử lý nhiều socket | Một hoặc nhiều event loop multiplex nhiều Channel | Provider/completion executor phục vụ nhiều request async |
| Quản lý partial I/O | Theo dõi byte chưa đọc/ghi và quan tâm readiness | Theo dõi kết quả từng operation và khởi phát operation tiếp |
| Kiểm soát threading | Thường rõ luồng chạy event loop/handler | Phải hiểu executor/provider gọi completion callbacks |
| Điểm dễ mắc lỗi | OP_WRITE gây spin, đọc không hết trong edge trigger, block EventLoop | Ghi/đọc chồng pending, buffer bị thay đổi trước completion, block callback |
| Tích hợp trong Netty 4.x truyền thống | Tương thích trực tiếp với thiết kế Channel/EventLoop của NIO/epoll/kqueue | Cần xem API/transport cụ thể; callback hoặc future không đủ để kết luận là Proactor |

Trong học tập module Netty, cách tiếp cận hữu ích là:

1. Hiểu `Selector`/readiness để biết Netty nhận những tín hiệu nào từ OS.
2. Hiểu completion để đọc đúng tài liệu Java NIO.2 và không nhầm ý nghĩa future.
3. Làm chủ Netty `ChannelPipeline`, `ByteBuf`, codec, TLS và backpressure trước khi tối ưu số EventLoop hoặc transport.
4. Chọn cơ chế thông qua khả năng của thư viện và transport thực tế, **đo hiệu năng** thay vì suy từ tên mô hình.

## 11. Ảnh hưởng đến ByteBuf, backpressure và TLS

### ByteBuf và reference counting

Với Netty, dữ liệu inbound thường đi qua `ByteBuf` có **reference counting**. Nếu handler giữ buffer để xử lý bất đồng bộ, phải xác định ai có trách nhiệm `retain()`/`release()` hoặc copy sang dữ liệu độc lập. `SimpleChannelInboundHandler` mặc định tự release những message reference-counted mà nó tiêu thụ sau callback; không được giữ một `ByteBuf` này mà không quản lý vòng đời.

Ở Java NIO.2, `ByteBuffer` không dùng reference counting kiểu Netty nhưng có ràng buộc tương tự về **vòng đời vùng nhớ**: không tái sử dụng, `clear()` hoặc thay đổi contents của buffer trong khi operation async vẫn pending.

### Backpressure

Reactor và Proactor cùng gặp tình huống producer phát dữ liệu nhanh hơn peer tiêu thụ. Hàng đợi ứng dụng, hàng đợi outbound của Netty và kernel send buffer có thể tích tụ.

- Trong Netty, `Channel.isWritable()` và `channelWritabilityChanged` thường được dùng để tạm dừng/tiếp tục nguồn tạo dữ liệu theo `WRITE_BUFFER_WATER_MARK`.
- Trong mô hình Proactor, ứng dụng vẫn cần giới hạn số operation đang chờ, số byte pending, tốc độ tạo dữ liệu và thời điểm khởi phát write tiếp.
- Tín hiệu completion không có nghĩa “gửi bao nhiêu cũng được”; cần giới hạn cả bộ đệm và số thao tác bất đồng bộ để tránh quá tải bộ nhớ.
- Không dùng `ChannelFuture` hoàn thành hay async write completion như xác nhận rằng peer đã xử lý dữ liệu.

### TLS và UDP

Với TLS, `SslHandler` thêm bước giải mã/mã hóa TLS vào pipeline của Netty. Handshake và record processing là các trạng thái bất đồng bộ ở tầng ứng dụng/giao thức; chúng **không tự quyết định Reactor hay Proactor** ở tầng transport.

Với UDP, readiness cũng có thể thông báo datagram socket có dữ liệu, còn API completion có thể báo một thao tác nhận datagram đã hoàn tất. **UDP giữ ranh giới datagram**, khác TCP byte stream, nhưng sự phân biệt “ready” và “completed” vẫn áp dụng. UDP không có flow control và ACK kiểu TCP; giao thức ứng dụng phải xử lý khả năng mất/trùng/đảo thứ tự gói nếu cần độ tin cậy.

## 12. Kiểm thử và quan sát thực tế

### EmbeddedChannel kiểm tra gì?

`EmbeddedChannel` phù hợp để kiểm tra một `ChannelPipeline`/handler/codec mà **không mở socket mạng**. Ví dụ, nó kiểm tra rằng hai mảnh `"PI"` và `"NG\n"` đi qua `LineBasedFrameDecoder` thành đúng một message `"PING"`.

Nó **không mô phỏng trung thực** việc `Selector` báo `OP_READ`, cách kernel đánh dấu socket writable, cơ chế completion của Java NIO.2, congestion control, RTT hoặc buffer kernel. Vì thế một test `EmbeddedChannel` xanh chưa chứng minh Reactor/Proactor transport hoạt động đúng trong môi trường thật.

### Bài thực hành A — Quan sát Selector

Dùng `ReactorReadServer` ở cổng 9000. Gửi dữ liệu từ TCP client theo hai lần:

```text
Lần 1: PI
Lần 2: NG\n
```

Tìm hiểu vì sao số byte in trong terminal có thể chia/gộp khác với số lần gửi. Mở rộng code để tích lũy byte đến `\n`, tách frame và xử lý `PING`. Sau đó thêm queue phản hồi và `OP_WRITE`; so sánh CPU khi `OP_WRITE` luôn bật với trường hợp chỉ bật khi có byte pending.

### Bài thực hành B — Quan sát completion

Dùng `CompletionReadServer` ở cổng 9001. Đặt breakpoint tại:

```java
client.read(buffer, buffer, completionHandler);
```

và trong `completed(Integer n, ByteBuffer buf)`. Xác định hai mốc:

1. **Khởi phát đọc:** thao tác đã được yêu cầu, chưa chắc có byte.
2. **Hoàn tất đọc:** callback nhận số byte đã chuyển vào buffer.

Mở rộng ví dụ với protocol mỗi dòng kết thúc `\n`. Lưu byte tích lũy qua nhiều callback và bảo đảm không dùng lại buffer đang pending. Kiểm thử thêm client ngắt kết nối đột ngột.

### Bài thực hành C — Quan sát Netty EventLoop

Tạo TCP Netty server có pipeline: `LineBasedFrameDecoder → StringDecoder → StringEncoder → business handler` (với `ctx.writeAndFlush(...)` tại business handler, outbound sẽ đi ngược về `StringEncoder` đứng phía trước). Ghi nhận `Thread.currentThread().getName()` ở `channelActive` và `channelRead0` trong môi trường thử nghiệm. Gửi dữ liệu từ nhiều kết nối và trả lời:

- Có phải mỗi kết nối có một thread riêng?
- Vì sao handler không gọi trực tiếp `SocketChannel.read(ByteBuffer)` của JDK?
- Khi handler có thao tác blocking, tại sao những Channel dùng chung EventLoop có thể bị chậm?
- Vì sao `ChannelFutureListener` không chứng minh transport đang dùng Proactor?

### Câu hỏi tự kiểm tra

1. Một socket được báo **READ_READY**. Đã có byte trong `ByteBuffer` ứng dụng chưa? Ai thực hiện bước tiếp theo?
2. Một callback nhận **READ_COMPLETED(128)**. “128” chứng minh được điều gì và chưa chứng minh được điều gì?
3. Trong Reactor, vì sao chỉ đăng ký `OP_WRITE` khi có dữ liệu pending?
4. Nếu async write yêu cầu 4096 byte nhưng callback trả 1024, cần làm gì?
5. Java NIO.2 `CompletionHandler` có bảo đảm kernel trực tiếp gọi callback qua native completion queue không?
6. Netty dùng `ChannelFuture`/listener, vậy tại sao vẫn có thể được mô tả là kiến trúc Reactor?
7. Khi TCP trả về một phần message, hai mô hình cần xử lý framing khác nhau về nguyên tắc không?
8. Một handler Netty đang giữ `ByteBuf` để chuyển sang executor khác: điều gì có thể gây lỗi use-after-release?

## 13. Tổng kết kiến thức

**Reactor thông báo “I/O sẵn sàng” rồi ứng dụng thực hiện I/O. Proactor nhận yêu cầu I/O trước và thông báo “I/O hoàn tất” sau.** Khác biệt nằm ở **thời điểm và ý nghĩa của thông báo**, không nằm ở việc cả hai đều có callback, future hay dùng thread pool. Java NIO `Selector` thể hiện cách làm theo readiness; Java NIO.2 `AsynchronousSocketChannel` thể hiện giao diện completion; Netty 4.x với NIO/epoll/kqueue thường tổ chức I/O theo Reactor thông qua `EventLoop` và `ChannelPipeline`. Dù mô hình nào, ứng dụng vẫn phải xử lý partial I/O, ranh giới thông điệp, backpressure, lifetime của buffer và giới hạn công việc chạy trong callback.

