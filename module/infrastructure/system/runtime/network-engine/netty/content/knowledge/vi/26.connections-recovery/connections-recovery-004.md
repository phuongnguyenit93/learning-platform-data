# Phát hiện kết nối nửa mở và mất mạng

## 1. Vì sao kết nối TCP có thể trông như còn sống?

Trong ứng dụng Netty chạy lâu, đặc biệt là TCP client/server, gateway, thiết bị IoT hoặc kết nối di động, có thể xảy ra tình huống **một đầu vẫn giữ `Channel` ở trạng thái active trong khi đường truyền hoặc đầu bên kia đã không còn hoạt động**. Ví dụ:

- Laptop mất Wi-Fi, điện thoại chuyển từ Wi-Fi sang 4G hoặc router mất điện mà không gửi được tín hiệu đóng TCP.
- NAT/firewall xóa ánh xạ cho kết nối không hoạt động; hai tiến trình vẫn giữ trạng thái TCP cũ.
- Máy chủ bị mất mạng đột ngột; phía client không nhận được gói `FIN` hay `RST`.
- Ứng dụng phía xa treo, ngừng trả lời nhưng TCP stack tại máy vẫn còn hoạt động.

Khi một phía còn tin kết nối tồn tại nhưng phía còn lại đã mất trạng thái, đó là hiện tượng thường gọi là **kết nối nửa mở (half-open/stale TCP connection)** trong ngữ cảnh phát hiện mất kết nối. Cần phân biệt với **TCP half-close**, trạng thái *hợp lệ* khi một bên đã đóng riêng chiều gửi bằng `FIN` nhưng vẫn có thể nhận dữ liệu chiều còn lại. Netty có tùy chọn `ChannelOption.ALLOW_HALF_CLOSURE` cho những giao thức thật sự cần xử lý half-close.

Một lệnh:

```java
channel.isActive()
```

chỉ cho biết trạng thái mà **Netty và hệ điều hành phía cục bộ đang quan sát**. Nó không phải phép kiểm tra đầu bên kia vừa phản hồi. Tương tự, một `ChannelFuture` ghi thành công chỉ có thể xác nhận hoạt động ghi đã được Netty/transport xử lý theo ngữ nghĩa của thao tác; **không chứng minh rằng ứng dụng phía xa đã nhận và xử lý thông điệp**.

### Cách nhận biết các tình huống

| Hiện tượng | Tín hiệu Netty thường thấy | Có đủ để kết luận phía xa còn hoạt động không? |
| --- | --- | --- |
| Peer đóng TCP bình thường bằng `FIN` | `channelInactive()`; với chế độ half-closure có thể có sự kiện input shutdown | Phát hiện được thay đổi trạng thái khi gói đến |
| Peer gửi `RST` hoặc local socket gặp lỗi | `exceptionCaught()` và/hoặc `channelInactive()` tùy tình huống | Cho biết kết nối đã hỏng; không phải phát hiện chủ động |
| Mất mạng âm thầm, thiết bị tắt nguồn, NAT hết hạn | Có thể chưa phát sinh sự kiện nào trong thời gian dài | **Không**; cần timeout hoặc trao đổi kiểm tra |
| Không có dữ liệu ứng dụng | `IdleStateEvent` nếu dùng `IdleStateHandler` | Chỉ cho biết không có hoạt động trong khoảng đo, chưa chắc mạng hỏng |
| Gửi heartbeat và nhận đúng phản hồi đúng hạn | Ứng dụng tự xác nhận `PING/PONG` | Xác nhận peer đã xử lý heartbeat ở thời điểm gần đó |

Để phát hiện sớm một kết nối nửa mở, ứng dụng thường phối hợp **idle detection + heartbeat có xác nhận + timeout + reconnect có kiểm soát**.

## 2. Ba mức độ “còn sống” cần phân biệt

1. **Trạng thái TCP cục bộ:** socket chưa bị đóng, `Channel.isActive()` có thể vẫn là `true`.
2. **Khả năng trao đổi dữ liệu:** gửi một yêu cầu kiểm tra và nhận lại phản hồi hợp lệ trong thời hạn chấp nhận được.
3. **Khả năng đáp ứng nghiệp vụ:** đối tác xử lý được yêu cầu thật, truy cập được database hoặc các dependency cần thiết.

Heartbeat chứng minh mức thứ hai ở thời điểm nhận được phản hồi. Nó **không chứng minh** toàn bộ hệ thống nghiệp vụ khỏe mạnh. Ví dụ, EventLoop của server có thể phản hồi `PONG` nhanh trong khi một worker truy cập database bị treo. Nếu SLA cần độ sẵn sàng của nghiệp vụ, phải bổ sung timeout và health check ở tầng nghiệp vụ.

## 3. Các cơ chế timeout của TCP và Netty

| Cơ chế | Mục đích | Giới hạn cần nhớ |
| --- | --- | --- |
| `ChannelOption.SO_KEEPALIVE` | Bật TCP keepalive do kernel quản lý | Chu kỳ mặc định của hệ điều hành có thể rất dài; không thay thế heartbeat ứng dụng |
| `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Giới hạn thời gian **thiết lập** kết nối TCP | Không phát hiện mất mạng sau khi kết nối thành công |
| `IdleStateHandler` | Phát sự kiện khi không có inbound, outbound hoặc cả hai trong một thời gian | Chỉ phát sự kiện; mặc định **không tự đóng** channel |
| `ReadTimeoutHandler` | Phát hiện thời gian dài không có dữ liệu đọc và đóng kết nối | Phù hợp khi giao thức cam kết luôn có dữ liệu inbound định kỳ |
| `WriteTimeoutHandler` | Giới hạn thời gian thao tác ghi không hoàn tất | Không xác nhận peer đã đọc hoặc trả lời |
| Timeout của request/heartbeat | Đòi phản hồi khớp request ID/nonce trước deadline | Cần tự định nghĩa và xử lý trong giao thức |
| Timeout TCP retransmission do OS | Phát hiện một số lỗi gửi không được ACK sau nhiều lần thử | Thời điểm phụ thuộc OS/network, không kiểm soát chính xác bằng `isActive()` |

`IdleStateHandler` nhận các tham số thời gian reader, writer và all idle:

```java
pipeline.addLast("idle",
    new IdleStateHandler(45, 15, 0, TimeUnit.SECONDS));
```

Trong ví dụ này:

- `READER_IDLE`: 45 giây không có dữ liệu được chuyển tới handler; ứng dụng có thể coi kết nối đã quá lâu không được xác minh.
- `WRITER_IDLE`: 15 giây không có thao tác ghi quan sát được; ứng dụng có thể phát `PING`.
- `ALL_IDLE`: đặt `0` nên không theo dõi loại sự kiện này.

Thời gian được tính trên **luồng sự kiện mà `IdleStateHandler` thực sự quan sát**. Nếu đặt nó sau bộ giải mã frame, nó theo dõi thông điệp đã giải mã; nếu đặt trước, các byte của frame chưa đầy đủ cũng có thể làm mới hoạt động đọc. Ngoài ra, `IdleStateEvent` là sự kiện có thể xuất hiện lặp lại khi tiếp tục idle; hãy thiết kế logic idempotent.

```mermaid
sequenceDiagram
    participant C as Netty client
    participant N as Mạng / NAT
    participant S as Netty server
    C->>N: TCP đã ESTABLISHED
    N->>S: Dữ liệu trao đổi bình thường
    Note over N,S: Đường truyền bị cắt âm thầm
    Note over C: Channel có thể vẫn isActive() == true
    C->>N: PING id=42
    Note over C: Không nhận PONG id=42 trước deadline
    C->>C: close() và channelInactive()
    C->>C: Backoff + jitter rồi connect lại
```

## 4. Thiết kế heartbeat đúng cách

Ví dụ giao thức kiểm tra đơn giản trên TCP:

```text
PING 42\n
PONG 42\n
```

Trong giao thức này, mỗi bản tin là một dòng UTF-8 kết thúc bằng ký tự xuống dòng. Số `42` là **ID của lần kiểm tra**; một `PONG` đúng ID mới được tính là xác nhận cho `PING` đang chờ.

Các quyết định thiết kế:

1. Khi không ghi trong khoảng 15 giây, gửi **tối đa một `PING` đang chờ**. Không phát thêm một loạt PING khi PONG chưa về.
2. Đặt deadline 10 giây tính từ lúc phát PING; nếu không nhận PONG đúng ID, đóng kết nối và kích hoạt quy trình reconnect.
3. Nếu không nhận thông điệp đã giải mã trong 45 giây, đóng kết nối ngay cả khi ứng dụng liên tục phát dữ liệu outbound và `WRITER_IDLE` không xuất hiện.
4. Nếu peer gửi `PING`, trả lại `PONG` với đúng ID. Hai phía phải thống nhất giao thức; chỉ client triển khai PING mà server không hiểu thì sẽ tự tạo timeout.
5. Dùng deadline riêng cho **phản hồi hợp lệ**: chỉ dựa trên reader idle sẽ dễ bị kéo dài thời gian bởi dữ liệu không liên quan, heartbeat sai ID hoặc traffic nền.

Các con số 15/10/45 giây là **giá trị minh họa**. Hệ thống thật cần chọn theo RTT p95/p99, độ trễ GC/CPU, hành vi NAT, pin thiết bị, tần suất traffic và SLA. Timeout quá ngắn dễ đóng nhầm kết nối trong lúc nghẽn mạng.

## 5. Ví dụ Netty 4.1: client phát hiện mất mạng và kết nối lại

Ví dụ dưới đây dùng `NioSocketChannel`, `IdleStateHandler` và heartbeat `PING/PONG`; khi heartbeat hết hạn hoặc socket đóng, client thử kết nối lại bằng exponential backoff có jitter. Nó dùng một `EventLoopGroup` và một `Bootstrap` dùng lại qua nhiều lần kết nối.

**Yêu cầu với server:** Server phải hỗ trợ giao thức dạng dòng và phản hồi `PING n` bằng `PONG n`. Nếu hệ thống của bạn dùng length-field, protobuf, MQTT hoặc WebSocket, hãy giữ nguyên nguyên lý nhưng thay frame decoder và kiểu thông điệp tương ứng.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RecoveringClient {
    private final EventLoopGroup ioGroup = new NioEventLoopGroup(1);
    private final Bootstrap bootstrap = new Bootstrap();
    private final AtomicBoolean running = new AtomicBoolean(true);
    private final String host;
    private final int port;
    private int failedAttempts; // chỉ cập nhật trong callback của EventLoop
    private volatile Channel currentChannel;
    private volatile ScheduledFuture<?> reconnectTimer;

    public RecoveringClient(String host, int port) {
        this.host = host;
        this.port = port;

        bootstrap.group(ioGroup)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
            .option(ChannelOption.SO_KEEPALIVE, true)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast("frame",
                        new LineBasedFrameDecoder(1024));
                    ch.pipeline().addLast("decode",
                        new StringDecoder(StandardCharsets.UTF_8));

                    // Reader idle dựa trên dòng đã giải mã.
                    ch.pipeline().addLast("idle",
                        new IdleStateHandler(45, 15, 0, TimeUnit.SECONDS));

                    // Khi ghi String, encoder thêm byte UTF-8;
                    // các lời gọi bên dưới đã tự thêm ký tự '\n'.
                    ch.pipeline().addLast("encode",
                        new StringEncoder(StandardCharsets.UTF_8));
                    ch.pipeline().addLast("heartbeat", new HeartbeatHandler());
                    ch.pipeline().addLast("application",
                        new SimpleChannelInboundHandler<String>() {
                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx, String msg) {
                                System.out.println("Application data: " + msg);
                            }
                        });
                }
            });
    }

    public void start() {
        connect();
    }

    private void connect() {
        if (!running.get()) {
            return;
        }

        bootstrap.connect(host, port).addListener(
            (ChannelFutureListener) future -> {
                if (!running.get()) {
                    if (future.isSuccess()) {
                        future.channel().close();
                    }
                    return;
                }

                if (future.isSuccess()) {
                    currentChannel = future.channel();
                    failedAttempts = 0;
                    System.out.println("Connected: " + currentChannel.remoteAddress());

                    // Đăng ký đúng một nơi lập lịch reconnect khi channel đóng.
                    future.channel().closeFuture().addListener(
                        (ChannelFutureListener) closed -> {
                            currentChannel = null;
                            scheduleReconnect();
                        });
                } else {
                    System.err.println("Connect failed: " + future.cause());
                    scheduleReconnect();
                }
            });
    }

    private void scheduleReconnect() {
        if (!running.get() || ioGroup.isShuttingDown()) {
            return;
        }

        // 1 s, 2 s, 4 s, ... tối đa 30 s; jitter 50–100%.
        int step = Math.min(failedAttempts, 5);
        failedAttempts = Math.min(failedAttempts + 1, 5);
        long baseMs = Math.min(30_000L, 1_000L << step);
        long delayMs = ThreadLocalRandom.current()
            .nextLong(baseMs / 2, baseMs + 1);

        System.out.println("Reconnect after " + delayMs + " ms");
        reconnectTimer = ioGroup.next().schedule(
            this::connect, delayMs, TimeUnit.MILLISECONDS);
    }

    public void stop() {
        running.set(false); // ngăn mọi lần reconnect mới
        ScheduledFuture<?> timer = reconnectTimer;
        if (timer != null) {
            timer.cancel(false);
        }
        Channel ch = currentChannel;
        if (ch != null) {
            ch.close();
        }
        // Chỉ gọi stop() từ luồng quản lý/main, không block EventLoop.
        ioGroup.shutdownGracefully().syncUninterruptibly();
    }

    public static void main(String[] args) throws IOException {
        RecoveringClient client = new RecoveringClient("127.0.0.1", 9000);
        try {
            client.start();
            System.out.println("Press Enter to stop.");
            System.in.read(); // chặn main thread, không chặn EventLoop
        } finally {
            client.stop();
        }
    }

    private static final class HeartbeatHandler
            extends ChannelInboundHandlerAdapter {
        private long nextId;
        private long waitingForId = -1;
        private ScheduledFuture<?> pongDeadline;

        @Override
        public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof IdleStateEvent) {
                IdleState state = ((IdleStateEvent) evt).state();
                if (state == IdleState.WRITER_IDLE) {
                    if (waitingForId == -1) {
                        sendPing(ctx);
                    }
                    return;
                }
                if (state == IdleState.READER_IDLE) {
                    System.err.println("No inbound frames for 45 s");
                    ctx.close();
                    return;
                }
            }
            ctx.fireUserEventTriggered(evt);
        }

        private void sendPing(ChannelHandlerContext ctx) {
            final long id = ++nextId;
            waitingForId = id;
            pongDeadline = ctx.executor().schedule(() -> {
                if (waitingForId == id) {
                    System.err.println("PONG timeout for id=" + id);
                    ctx.close();
                }
            }, 10, TimeUnit.SECONDS);

            // Ghi thành công chưa chứng minh peer đã nhận; phải chờ PONG.
            ctx.writeAndFlush("PING " + id + "\n")
                .addListener((ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        future.channel().close();
                    }
                });
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (!(msg instanceof String)) {
                ctx.fireChannelRead(msg);
                return;
            }

            String line = (String) msg;
            if (line.startsWith("PING ")) {
                String id = line.substring(5);
                if (!id.matches("[0-9]{1,18}")) {
                    ctx.close();
                    return;
                }
                ctx.writeAndFlush("PONG " + id + "\n");
                return;
            }
            if (line.startsWith("PONG ")) {
                String id = line.substring(5);
                if (waitingForId != -1
                        && id.equals(Long.toString(waitingForId))) {
                    waitingForId = -1;
                    if (pongDeadline != null) {
                        pongDeadline.cancel(false);
                        pongDeadline = null;
                    }
                }
                // PONG sai ID không xác nhận heartbeat đang chờ.
                return;
            }

            // Thông điệp nghiệp vụ chuyển sang handler kế tiếp.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (pongDeadline != null) {
                pongDeadline.cancel(false);
                pongDeadline = null;
            }
            waitingForId = -1;
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Channel error: " + cause);
            ctx.close();
        }
    }
}
```

Các chi tiết then chốt của ví dụ:

- **Handler theo từng kết nối:** Mỗi lần tạo channel mới, `ChannelInitializer` tạo một `HeartbeatHandler` mới. `waitingForId` và `pongDeadline` là trạng thái riêng của kết nối, tránh lẫn PONG của kết nối cũ với kết nối mới.
- **Đồng bộ trên executor:** `userEventTriggered()`, `channelRead()`, deadline và listener ghi của handler đều được điều phối theo executor của channel trong cấu hình này. Không tạo `Thread.sleep()` trên EventLoop.
- **Thứ tự encoder:** `ctx.writeAndFlush("PING ...\n")` từ `HeartbeatHandler` đi ngược outbound qua `StringEncoder` rồi `IdleStateHandler` trước khi ghi socket. `LineBasedFrameDecoder` chỉ xử lý inbound và loại dấu xuống dòng.
- **Đóng có ý nghĩa:** Timer timeout gọi `ctx.close()`; `closeFuture` của channel sau đó là nơi lên lịch reconnect. Logic heartbeat **không** tự gọi `connect()` nên tránh thử kết nối trùng lặp.
- **Jitter:** Nhiều client có thể mất kết nối cùng lúc. Backoff ngẫu nhiên giảm nguy cơ tất cả reconnect đồng thời gây tăng tải đột biến.
- **Dừng có chủ đích:** `stop()` đặt cờ `running=false` trước khi đóng channel; callback đóng channel sẽ không khởi động kết nối mới.

Đoạn code là ví dụ kết nối tối giản, chưa bao gồm xác thực, TLS, lưu trạng thái phiên, hàng đợi gửi dữ liệu khi offline hay cơ chế bảo đảm giao nhận. Phần này phải được thiết kế theo giao thức ứng dụng.

## 6. Luồng xử lý khi xảy ra lỗi

```mermaid
flowchart TD
    A["TCP connect thành công"] --> B["Theo dõi idle + đọc frame"]
    B --> C{"Nhận FIN/RST<br/>hoặc socket lỗi?"}
    C -->|Có| G["Đóng / channelInactive"]
    C -->|Không| D{"15 s không ghi?"}
    D -->|Có| E["Gửi PING kèm ID;<br/>đặt deadline 10 s"]
    D -->|Không| B
    E --> F{"PONG đúng ID<br/>trước deadline?"}
    F -->|Có| B
    F -->|Không| G
    B --> H{"45 s không có<br/>frame inbound?"}
    H -->|Có| G
    G --> I{"Ứng dụng còn chạy?"}
    I -->|Có| J["Backoff + jitter"] --> K["connect lại"] --> A
    I -->|Không| L["Shutdown EventLoopGroup"]
```

Với thời gian thực tế, những đường kiểm tra hoạt động song song; sơ đồ thể hiện các nhánh quyết định chứ không phải thứ tự chạy tuần tự cố định. Một lỗi ghi có thể dẫn tới đóng kết nối ngay, trước khi deadline PONG hết hạn.

## 7. Phục hồi sau khi phát hiện mất kết nối

**Kết nối TCP mới không tiếp tục phiên TCP cũ.** Khi reconnect, phải xét lại những trạng thái phụ thuộc phiên:

| Vấn đề | Quy tắc xử lý |
| --- | --- |
| Socket cũ bị đóng | Không ghi tiếp vào channel cũ; mọi lệnh gửi cần kiểm tra channel hiện hành |
| Xác thực/TLS | Thực hiện lại handshake và xác thực phù hợp; không gửi dữ liệu nhạy cảm trước khi hoàn tất |
| Request chưa có phản hồi | Không tự khẳng định đã thất bại hay thành công: peer có thể đã xử lý nhưng ACK/response thất lạc |
| Retry nghiệp vụ | Dùng request ID hoặc idempotency key; giới hạn số lần retry và tránh tạo giao dịch trùng |
| Subscription hoặc stream | Thiết lập lại subscription và cursor/offset khi giao thức cho phép |
| Hàng đợi khi offline | Dùng giới hạn dung lượng và thời hạn lưu; tránh đệm vô hạn trong RAM |
| Tải reconnect | Backoff, jitter, giới hạn đồng thời; không lặp `connect().sync()` trên EventLoop |

Đặc biệt với thanh toán, đặt hàng hay tác vụ tạo tài nguyên, **mất kết nối không cho biết request trước đó có được xử lý hay chưa**. Ví dụ sau `POST/CREATE`, peer có thể đã ghi database rồi mới đứt mạng. Retry nên dựa trên khóa idempotency và tra cứu trạng thái giao dịch, không gửi lại vô điều kiện.

Ứng dụng cũng cần phân biệt lỗi tạm thời (mất mạng, restart server) và lỗi cần can thiệp (sai thông tin xác thực, cấu hình TLS sai, protocol version không tương thích). Chính sách reconnect nên dừng hoặc kéo dài chu kỳ đối với lỗi không thể tự phục hồi.

## 8. Thận trọng với false positive và tài nguyên

Heartbeat là phép kiểm tra dựa trên deadline, nên sẽ có đánh đổi giữa **thời gian phát hiện** và **độ nhạy với lỗi tạm thời**:

- Nếu EventLoop bị chặn bởi JDBC đồng bộ, `Thread.sleep()` hoặc CPU nặng, cả heartbeat lẫn timer có thể trễ. Trước khi đổ lỗi cho mạng, đo event-loop lag và di chuyển công việc chặn sang executor thích hợp.
- GC pause, packet loss, mạng di động biến động hoặc server quá tải có thể khiến PONG đến trễ. Quan sát RTT và tỷ lệ timeout trước khi giảm timeout.
- Khi `AUTO_READ` bị tắt để áp dụng backpressure, handler có thể không thấy PONG dù byte đã đến socket; thiết kế heartbeat và điều tiết đọc phải thống nhất.
- Dữ liệu bất kỳ không được coi như PONG hợp lệ. Chỉ phản hồi đúng ID, đúng kênh và đúng ngữ nghĩa giao thức mới xác nhận được sức khỏe kết nối. Với kết nối không tin cậy, heartbeat phải nằm trong lớp giao thức đã xác thực.
- Không phát PING không giới hạn: nhiều timeout và future tích tụ có thể tăng bộ nhớ. Hủy deadline khi nhận PONG, khi channel đóng và khi ứng dụng shutdown.
- Nếu có TLS, đặt `SslHandler` đúng vị trí trong pipeline để heartbeat cũng được mã hóa; TLS tự nó không tạo heartbeat ứng dụng. Khi dùng WebSocket, hãy cân nhắc `PingWebSocketFrame/PongWebSocketFrame` của giao thức thay cho bản tin text tùy biến.

Chỉ nên điều chỉnh keepalive ở OS hoặc các tùy chọn socket nâng cao khi nắm được nền tảng triển khai, quyền cấu hình và yêu cầu vận hành. Kernel keepalive hữu ích như một lớp bổ sung, nhưng thường không đáp ứng SLA phát hiện ở mức vài giây.

## 9. Kiểm thử theo kịch bản

Một phép kiểm thử tốt cần kiểm tra riêng **đóng TCP rõ ràng**, **mất gói âm thầm**, và **không phản hồi ở tầng ứng dụng**:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Server đóng socket bình thường | Client nhận `channelInactive()` và lên lịch reconnect |
| Server không lắng nghe cổng | Connect fail sau lỗi/timeout; lịch retry có backoff và jitter, không busy-loop |
| Mạng blackhole (drop gói, không gửi RST) | `isActive()` có thể vẫn true một thời gian; heartbeat hết deadline rồi đóng |
| Server nhận PING nhưng không gửi PONG | Không coi write thành công là liveness; timeout đóng kết nối |
| Server trả PONG sai ID | Không xóa deadline của PING đang chờ |
| PONG đúng ID đến trước deadline | Hủy timer, giữ kết nối và tiếp tục theo dõi |
| 100 client cùng mất kết nối | Thời điểm reconnect phân tán, không thành đợt đồng loạt |
| Gọi `stop()` khi đang đợi retry | Hủy retry, đóng channel và giải phóng EventLoopGroup |

`EmbeddedChannel` hữu ích khi kiểm tra logic phân loại `IdleStateEvent`, xử lý `PING/PONG` và truyền tiếp thông điệp. Có thể kích hoạt trực tiếp một sự kiện trong bài test:

```java
// channel là EmbeddedChannel được cấu hình handler phù hợp.
channel.pipeline().fireUserEventTriggered(IdleStateEvent.WRITER_IDLE_STATE_EVENT);
channel.runPendingTasks();
```

Đoạn kiểm thử trên chỉ minh họa cách **kích hoạt sự kiện**, không tự chứng minh timeout 15 giây hay sự cố mạng thực. Để kiểm tra timer, dùng cơ chế điều khiển thời gian phù hợp hoặc test tích hợp có timeout xác định; để kiểm tra blackhole/NAT cần môi trường tích hợp với mạng có kiểm soát. Không dùng `Thread.sleep()` tùy tiện trong EventLoop để mô phỏng nghẽn.

Các metric có ích để chẩn đoán: số channel active, `channelInactive` theo nguyên nhân quan sát được, số PING đã phát, tỷ lệ PONG đúng hạn, heartbeat RTT p95/p99, số timeout, số lần reconnect, thời gian offline, số request chưa xác nhận, event-loop lag và kích thước hàng đợi outbound. Ghi log có correlation ID nhưng tránh đưa token, dữ liệu nhạy cảm vào log.

## 10. Câu hỏi tự đánh giá

1. Tại sao `Channel.isActive() == true` không chứng minh đầu bên kia vẫn còn hoạt động?
2. Phân biệt kết nối TCP nửa mở do mất mạng với TCP half-close chủ động bằng `FIN`.
3. `IdleStateHandler` khác `ReadTimeoutHandler` thế nào? Cơ chế nào tự đóng socket?
4. Vì sao phải đợi `PONG` đúng ID dù `writeAndFlush()` trả về thành công?
5. Nếu thiết bị chuyển mạng liên tục, nên thiết kế retry và giới hạn hàng đợi offline ra sao?
6. Sau reconnect, vì sao một lệnh tạo đơn hàng chưa có response không thể retry mù quáng?

**Ghi nhớ:** Netty xử lý sự kiện kết nối cục bộ rất hiệu quả, nhưng khi mạng bị ngắt âm thầm, ứng dụng phải **chủ động xác minh liveness bằng heartbeat có phản hồi và timeout**. Một khi xác định kết nối không còn dùng được, hãy đóng channel, phục hồi bằng retry có backoff và khôi phục trạng thái nghiệp vụ theo quy tắc giao nhận rõ ràng.
