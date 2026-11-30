# IdleStateHandler và các loại trạng thái nhàn rỗi

> **Chương:** Kết nối và phục hồi  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP; thực hành `ByteBuf`, reference counting, backpressure, TLS và tránh chặn EventLoop.  
> **Trọng tâm:** Dùng `IdleStateHandler` để nhận biết kết nối không có hoạt động đọc, ghi hoặc cả hai; hiểu ba trạng thái `READER_IDLE`, `WRITER_IDLE`, `ALL_IDLE`; từ đó xây dựng heartbeat, timeout và chính sách đóng/phục hồi kết nối có kiểm soát.

## 1. Vì sao kết nối TCP có thể còn mở nhưng không còn hữu ích?

Một client Netty kết nối tới server, đã hoàn tất TCP handshake và có `Channel.isActive() == true`. Điều này **không bảo đảm** ứng dụng ở đầu kia còn khỏe, còn xử lý request hoặc còn nhận được phản hồi. Trong thực tế có thể xảy ra:

- Peer gặp lỗi, tiến trình treo hoặc ngừng xử lý nhưng socket chưa được phát hiện là đóng.
- Một thiết bị mạng/NAT/firewall làm mất trạng thái luồng; client chưa nhận được tín hiệu đóng kết nối.
- Server vẫn kết nối nhưng không gửi dữ liệu trong thời gian dài.
- Client gửi nhiều dữ liệu nhưng không nhận thêm response, do downstream nghẽn hoặc bị ngắt một chiều.
- Đầu nhận đọc chậm, buffer ghi bị tích lũy, hoặc `EventLoop` bị chặn khiến mọi callback đến muộn.

Nếu ứng dụng chỉ kiểm tra `channel.isActive()` hoặc chờ `channelInactive()`, nó có thể giữ tài nguyên rất lâu. `IdleStateHandler` là thành phần của Netty giúp **phát hiện thiếu hoạt động theo thời gian**, để ứng dụng tự quyết định gửi heartbeat, ghi log, đóng Channel hoặc tái kết nối.

**Điểm quan trọng:** `IdleStateHandler` không phải giao thức ping/pong hoàn chỉnh, không tự chứng minh peer còn hoạt động, không tự reconnect và **không tự đóng Channel chỉ vì đã idle**. Nó phát sinh `IdleStateEvent` trên pipeline; logic nghiệp vụ phải xử lý sự kiện.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `READER_IDLE`, `WRITER_IDLE` và `ALL_IDLE`, hiểu chúng đếm thời gian theo hoạt động nào.
2. Cấu hình `IdleStateHandler` trong `ChannelPipeline` và quyết định vị trí trước/sau codec.
3. Nhận `IdleStateEvent` qua `userEventTriggered()`, sử dụng `state()` và `isFirst()`.
4. Tạo heartbeat ứng dụng PING/PONG có deadline, giới hạn frame và xử lý Channel không writable.
5. Phân biệt idle detection với `ReadTimeoutHandler`, `WriteTimeoutHandler`, TCP keepalive, TLS handshake timeout và request deadline.
6. Kiểm thử những kịch bản mất đọc, mất ghi, kết nối nửa mở và tải cao mà không chặn `EventLoop`.

## 2. Ba loại trạng thái nhàn rỗi của `IdleStateHandler`

Netty cung cấp `io.netty.handler.timeout.IdleStateHandler`. Handler này theo dõi thời gian đọc/ghi dựa trên các sự kiện mà nó quan sát trong pipeline và phát sự kiện khi vượt ngưỡng đã cấu hình.

| Trạng thái | Điều kiện khái quát | Ý nghĩa thực tế | Phản ứng thường gặp |
| --- | --- | --- | --- |
| **`IdleState.READER_IDLE`** | Không có hoạt động inbound mà handler quan sát được trong khoảng `readerIdleTime` | Chưa có dữ liệu mới từ peer theo định nghĩa vị trí handler | Cảnh báo, xác định peer im lặng, đóng kênh sau timeout |
| **`IdleState.WRITER_IDLE`** | Không có hoạt động ghi outbound mà handler quan sát được trong khoảng `writerIdleTime` | Ứng dụng chưa ghi gì ra phía peer trong một khoảng thời gian | Gửi heartbeat PING hoặc một bản tin giữ phiên |
| **`IdleState.ALL_IDLE`** | Cả chiều đọc **và** ghi đều không có hoạt động trong khoảng `allIdleTime` | Kết nối hoàn toàn yên lặng theo góc nhìn handler | Log, đánh dấu nhàn rỗi, giảm tài nguyên hoặc đóng kênh theo chính sách |

### 2.1. `READER_IDLE` — không đọc từ peer

Khi không có read activity trong khoảng được cấu hình, Netty phát `IdleStateEvent` với `state() == IdleState.READER_IDLE`. Ví dụ reader timeout 30 giây, không nhận một message nào đi qua handler trong 30 giây thì sự kiện có thể xuất hiện.

**Không nhầm “không có dữ liệu đọc” với “request đã timeout”.** Client gửi một request ở giây 0 và server trả một dòng bất kỳ ở giây 15 thì reader idle timer có thể được đặt lại, nhưng response cho request đó vẫn chưa chắc đã thành công. Với request có deadline nghiệp vụ cần thêm timeout tương ứng.

Vị trí handler cũng thay đổi ý nghĩa đọc:

- **Trước frame decoder:** một chunk TCP mới, kể cả frame chưa đầy đủ, có thể được tính là đọc.
- **Sau frame decoder:** chỉ các frame/message đã đi qua decoder mới được tính là hoạt động đọc theo tầng đó.

Do đó một client cố gửi từng byte rất chậm có thể giữ read activity nếu handler đặt trước decoder, dù ứng dụng chưa nhận được frame hợp lệ. Nếu yêu cầu chống *slowloris* hoặc giới hạn thời gian tạo một frame, cần thêm cơ chế framing deadline/bytes-per-second/connection budget thích hợp.

### 2.2. `WRITER_IDLE` — không ghi ra peer

Khi handler không ghi dữ liệu outbound trong khoảng cấu hình, Netty phát `WRITER_IDLE`. Đây là nơi phù hợp để chủ động gửi một heartbeat nếu giao thức hỗ trợ.

Ví dụ server chưa ghi bất kỳ application response nào trong 10 giây; `WRITER_IDLE` có thể kích hoạt gửi `PING`. Nếu đã có một hoạt động ghi khác, thời gian writer idle được đặt lại và heartbeat thường không cần gửi ngay.

**Ghi vào Netty không đồng nghĩa peer đã xử lý dữ liệu.** `writeAndFlush()` hoặc completion của write future không chứng minh ứng dụng phía bên kia đã nhận và phản hồi. Phải có bản tin xác nhận như `PONG`, `ACK` hoặc cơ chế request-response ở tầng ứng dụng nếu muốn kiểm tra liveness.

### 2.3. `ALL_IDLE` — không đọc và không ghi

`ALL_IDLE` xuất hiện khi cả hai chiều đều im lặng trong khoảng thời gian cấu hình. Đây là tín hiệu hữu ích để nhận biết kết nối không được sử dụng.

Ví dụ một dịch vụ streaming một chiều vẫn thường xuyên ghi dữ liệu cho client: `READER_IDLE` có thể xuất hiện vì client không gửi gì, nhưng `ALL_IDLE` chưa chắc xuất hiện vì chiều ghi vẫn hoạt động. Ngược lại nếu cả hai đầu hoàn toàn yên lặng, `ALL_IDLE` có thể xuất hiện.

**Không suy rằng `ALL_IDLE` phải được phát ngay sau `READER_IDLE` hoặc `WRITER_IDLE`.** Mỗi ngưỡng có logic riêng; ví dụ gửi heartbeat định kỳ ở writer idle sẽ tạo hoạt động ghi và có thể khiến all-idle timer không bao giờ tới ngưỡng.

### 2.4. Ba thời gian này độc lập

Ví dụ cấu hình:

```java
new IdleStateHandler(
        30,  // 30 giây không đọc => READER_IDLE
        10,  // 10 giây không ghi => WRITER_IDLE
        45,  // 45 giây không đọc và không ghi => ALL_IDLE
        TimeUnit.SECONDS);
```

Nếu từ lúc active không có read/write và ứng dụng **không ghi heartbeat**, writer idle có thể xuất hiện quanh mốc 10, 20, 30... giây; reader idle xuất hiện quanh 30, 60... giây; all idle xuất hiện quanh 45, 90... giây. Đây là minh họa xấp xỉ: scheduler của `EventLoop`, thời điểm ghi/đọc và event ordering thực tế có thể làm thời điểm chênh lệch. Nếu phản ứng với writer idle bằng cách ghi `PING`, tình huống không còn là “không đọc/ghi gì”, nên lịch all idle thay đổi.

Đặt một trong các thời gian bằng `0` để **tắt loại phát hiện idle tương ứng**. Ví dụ:

```java
// Theo dõi đọc và ghi, không phát ALL_IDLE.
new IdleStateHandler(30, 10, 0, TimeUnit.SECONDS);
```

Đặt mọi thời gian về 0 thì handler không còn cung cấp ba loại phát hiện idle. Khi cần nhiều loại trạng thái, nên chọn ngưỡng theo hợp đồng giao thức, heartbeat interval, độ trễ mạng và ngân sách timeout thay vì sao chép một bộ số chung cho mọi dịch vụ.

## 3. Sự kiện `IdleStateEvent` được xử lý như thế nào?

`IdleStateHandler` là một `ChannelDuplexHandler` và phát **user event** trên pipeline. Handler đặt **sau** nó trong luồng inbound có thể đón sự kiện bằng `userEventTriggered()`.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;

public final class IdleObserver extends ChannelInboundHandlerAdapter {
    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {
        if (event instanceof IdleStateEvent) {
            IdleStateEvent idle = (IdleStateEvent) event;

            System.out.println(
                    "Channel=" + ctx.channel().id()
                    + ", state=" + idle.state()
                    + ", first=" + idle.isFirst());

            if (idle.state() == IdleState.READER_IDLE) {
                // Chỉ minh họa: quyết định đóng phải theo giao thức.
                ctx.close();
                return;
            }
        }
        // Truyền tiếp các event chưa tiêu thụ cho handler sau.
        super.userEventTriggered(ctx, event);
    }
}
```

### 3.1. `isFirst()` dùng để làm gì?

Trong Netty 4.1.x, một loại idle event có thể được phát **lần đầu** rồi tiếp tục phát khi tình trạng nhàn rỗi kéo dài. `IdleStateEvent.isFirst()` giúp phân biệt sự kiện đầu tiên sau khi bộ đếm trạng thái được đặt lại với các lần tiếp theo.

Có thể sử dụng để:

- Lần đầu writer idle: gửi heartbeat.
- Các lần writer idle tiếp theo: tránh gửi thêm PING nếu bản tin trước chưa nhận PONG.
- Lần đầu reader idle: ghi nhận cảnh báo; các lần tiếp theo: đóng kênh nếu giao thức cho phép.
- Giảm log spam bằng cách log chi tiết sự kiện đầu tiên, chỉ tăng metric ở những lần sau.

Giá trị `isFirst()` không thay thế logic timeout hoặc trạng thái PING/PONG. Khi có hoạt động đọc/ghi thực sự, việc xác lập trạng thái “first” có thể được đặt lại theo loại idle tương ứng.

### 3.2. Event này không phải exception

`IdleStateEvent` đi qua `userEventTriggered()`, không đi qua `exceptionCaught()` như `IOException`. Vì vậy chỉ override `exceptionCaught()` sẽ không biết lúc nào idle.

Ngoài ra, idle event tự nó **không phải `ByteBuf`** và không cần `release()` như dữ liệu inbound reference-counted. Không chặn `EventLoop` bằng `Thread.sleep()` hoặc `Future.sync()` bên trong `userEventTriggered()`; nếu cần đợi, đặt deadline hoặc lên lịch task bất đồng bộ.

## 4. Cấu hình vị trí handler trong Netty pipeline

Trong Netty, vị trí `IdleStateHandler` quyết định loại traffic được quan sát. Cùng một kết nối TCP có thể có nhiều tầng: TLS, framing, decoder, handler nghiệp vụ, encoder.

### 4.1. Đếm hoạt động ở tầng socket hay ở tầng thông điệp?

```text
Socket TCP
    |
    v
SslHandler                    (nếu dùng TLS)
    |
    v
LengthFieldBasedFrameDecoder  (hoặc LineBasedFrameDecoder)
    |
    v
StringDecoder / message codec
    |
    v
IdleStateHandler              <-- theo dõi message đã decode
    |
    v
Application / HeartbeatHandler
```

Nếu đặt `IdleStateHandler` sau decoder như sơ đồ, inbound read activity của nó phản ánh những thông điệp có thể được gửi tới application handler. Một kết nối chỉ gửi vài byte lẻ chưa đủ frame có thể bị coi là reader-idle dù socket vẫn nhận byte.

Nếu đặt trước decoder, hoạt động đọc phản ánh dữ liệu đến ở tầng thấp hơn, hữu ích cho transport-idle nhưng có thể bị giữ sống bởi lưu lượng không tạo được frame hợp lệ. **Hãy ghi rõ định nghĩa “idle” mà hệ thống cần đo.**

### 4.2. Thứ tự outbound

Với outbound, các handler trong Netty được duyệt theo chiều ngược pipeline từ context nơi gọi `writeAndFlush()`. Trong ví dụ:

```text
Inbound:  frameDecoder -> stringDecoder -> stringEncoder
          -> idle -> app

Outbound từ app:
          app -> idle -> stringEncoder -> transport
```

`IdleStateHandler` sẽ thấy hoạt động ghi của application trước khi bytes được mã hóa bởi `StringEncoder`. Nếu muốn theo dõi bytes đã qua một outbound codec cụ thể, phải xem lại vị trí và đường `write()` thực tế, không chỉ thứ tự được khai báo trong pipeline.

### 4.3. TLS không thay thế heartbeat tầng ứng dụng

TLS giúp mã hóa và xác thực peer theo chính sách. Nó không làm `IdleStateHandler` có thể biết ứng dụng phía bên kia còn khỏe. Với `SslHandler`, đặt nó gần đầu pipeline để giải mã TLS records trước khi framing/application logic.

Nếu idle timer được kích hoạt trước khi TLS handshake hoàn tất, có thể nhầm thời gian handshake chậm với application idle. Dùng `SslHandler.setHandshakeTimeoutMillis(...)` hoặc `handshakeFuture()` để quản lý **handshake timeout** riêng; có thể chỉ cho phép heartbeat sau khi handshake thành công hoặc thêm idle handler khi kết nối đã sẵn sàng.

**Không dùng heartbeat để thay thế xác minh chứng chỉ TLS.** Một peer độc hại cũng có thể trả PONG; xác thực danh tính và kiểm tra liveness là hai vấn đề khác nhau.

## 5. Ví dụ Netty 4.1.x: server phát hiện idle và dùng PING/PONG

Ví dụ sử dụng **JDK 17, Netty 4.1.x** với TCP line protocol. Server nhận từng dòng UTF-8, có thể trả `ECHO:<text>` cho thông điệp thông thường. Khi không ghi dữ liệu trong 10 giây, server gửi `PING <sequence>`; client cần trả `PONG <sequence>` đúng số thứ tự trong một thời gian có hạn.

Chính sách demo:

| Tín hiệu | Ngưỡng | Hành động |
| --- | ---: | --- |
| `WRITER_IDLE` | 10 giây | Nếu chưa chờ PONG, gửi một PING có ID |
| PONG deadline | 12 giây sau lúc gửi PING | Không có PONG khớp ID thì đóng kênh |
| `READER_IDLE` | 30 giây | Đóng kênh vì giao thức demo yêu cầu inbound activity định kỳ |
| `ALL_IDLE` | 45 giây | Ghi metric/log; không tự tạo bản tin mới |
| Kích thước frame | 4096 byte | Từ chối frame quá lớn, chống tích lũy vô hạn |
| Outbound không writable | Khi cần PING | Không xếp thêm heartbeat, đóng kênh theo chính sách demo |

Các giá trị trên là giả định minh họa, **không** phải mặc định dùng cho mọi môi trường. Tùy ứng dụng, việc gửi PING có thể được client đảm nhiệm, hoặc dùng application heartbeat interval dài hơn để tiết kiệm pin/băng thông.

### 5.1. Mã server đầy đủ

Tạo `IdleHeartbeatServer.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class IdleHeartbeatServer {
    private static final int PORT = 9008;

    public static void main(String[] args) throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                    .addLast("frame",
                                            new LineBasedFrameDecoder(4096))
                                    .addLast("decoder",
                                            new StringDecoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("encoder",
                                            new StringEncoder(
                                                    StandardCharsets.UTF_8))
                                    // Mỗi Channel có IdleStateHandler riêng.
                                    .addLast("idle", new IdleStateHandler(
                                            true, 30, 10, 45,
                                            TimeUnit.SECONDS))
                                    .addLast("heartbeat",
                                            new HeartbeatHandler());
                        }
                    });

            // sync() ở thread main, KHÔNG gọi trong EventLoop.
            Channel listener = server.bind(PORT).sync().channel();
            System.out.println("Idle heartbeat server listening on :9008");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }

    // Một instance cho mỗi Channel; state thuộc EventLoop của Channel.
    private static final class HeartbeatHandler
            extends SimpleChannelInboundHandler<String> {
        private long nextPingId;
        private long pendingPingId;
        private boolean waitingForPong;
        private ScheduledFuture<?> pongDeadline;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String raw) {
            String line = raw.trim();

            if (line.startsWith("PONG ")) {
                if (waitingForPong
                        && line.equals("PONG " + pendingPingId)) {
                    waitingForPong = false;
                    cancelPongDeadline();
                    System.out.println("PONG verified: " + pendingPingId);
                } else {
                    // PONG lạ không được dùng để xác nhận liveness.
                    System.err.println("Unexpected PONG; closing channel");
                    ctx.close();
                }
                return;
            }

            if (line.startsWith("PING ")) {
                // Hỗ trợ peer chủ động gửi ping.
                ctx.writeAndFlush("PONG " + line.substring(5) + "\n")
                        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            // Nghiệp vụ demo không blocking.
            ctx.writeAndFlush("ECHO:" + line + "\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event) throws Exception {
            if (event instanceof IdleStateEvent) {
                IdleStateEvent idle = (IdleStateEvent) event;

                if (idle.state() == IdleState.WRITER_IDLE) {
                    if (!waitingForPong) {
                        sendPing(ctx);
                    }
                } else if (idle.state() == IdleState.READER_IDLE) {
                    // Chính sách demo: không inbound trong 30 giây
                    // nghĩa là không còn đủ tín hiệu liveness.
                    System.err.println("Reader idle; closing: "
                            + ctx.channel().id());
                    ctx.close();
                } else if (idle.state() == IdleState.ALL_IDLE) {
                    System.out.println(
                            "Both directions idle; first="
                                    + idle.isFirst());
                }
            }
            super.userEventTriggered(ctx, event);
        }

        private void sendPing(ChannelHandlerContext ctx) {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (!ctx.channel().isWritable()) {
                // Không tích lũy các bản tin heartbeat khi peer đọc chậm.
                ctx.close();
                return;
            }

            pendingPingId = ++nextPingId;
            waitingForPong = true;
            final long expected = pendingPingId;

            // Deadline theo ứng dụng, độc lập với reader idle timer.
            // Callback được chạy trên EventLoop của Channel.
            pongDeadline = ctx.executor().schedule(() -> {
                if (ctx.channel().isActive()
                        && waitingForPong
                        && pendingPingId == expected) {
                    System.err.println("PONG timeout: " + expected);
                    ctx.close();
                }
            }, 12, TimeUnit.SECONDS);

            ctx.writeAndFlush("PING " + expected + "\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        private void cancelPongDeadline() {
            if (pongDeadline != null) {
                pongDeadline.cancel(false);
                pongDeadline = null;
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx)
                throws Exception {
            cancelPongDeadline();
            waitingForPong = false;
            super.channelInactive(ctx);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Channel failed: " + cause);
            ctx.close();
        }
    }
}
```

### 5.2. Giải thích chi tiết luồng chạy

1. Mỗi `SocketChannel` có `IdleStateHandler` riêng. Các bộ đếm idle không được chia sẻ giữa clients; không lấy một instance stateful duy nhất rồi gắn cho nhiều channels.
2. `LineBasedFrameDecoder(4096)` giới hạn inbound line. `StringDecoder` tạo `String` nên ứng dụng không giữ `ByteBuf`; handler inbound tự giải phóng message phù hợp hợp đồng của `SimpleChannelInboundHandler`.
3. `IdleStateHandler(true,30,10,45,SECONDS)` dùng tùy chọn `observeOutput=true`. Ở các phiên bản hỗ trợ, handler còn quan sát thay đổi trong outbound buffer để giảm một số idle event gây hiểu lầm khi output vẫn có tiến triển; **không** được dùng tính năng này làm bằng chứng peer đã ACK hay đọc bản tin.
4. Khi writer idle, server chỉ tạo **một** heartbeat đang chờ. Nếu chưa có PONG, các writer-idle events tiếp theo không làm phát thêm PING; nhờ đó không tạo heartbeat storm.
5. Trên cùng `EventLoop`, `pendingPingId`, `waitingForPong` và timer có thể được quản lý mà không dùng blocking lock. Một peer gửi `PONG` sai ID sẽ bị từ chối thay vì vô tình reset trạng thái kiểm tra.
6. Timeout PONG được tạo bằng `ctx.executor().schedule(...)`, không bằng `Thread.sleep()`. Sau deadline, Channel bị đóng nếu chưa có xác nhận đúng.
7. Khi nhận PONG đúng ID, code hủy deadline. Khi Channel đóng, `channelInactive()` cũng hủy timer riêng, tránh tác vụ trì hoãn không còn giá trị.
8. `READER_IDLE` được dùng để đóng những kết nối **không có inbound message hợp lệ** trong 30 giây, theo đúng giả định của giao thức này. Không nên sao chép hành vi đóng đó sang giao thức chỉ gửi dữ liệu một chiều mà không cần client phản hồi.
9. Heartbeat `PING`, `PONG` chỉ là bản tin của **giao thức ứng dụng demo**. Đây không phải TCP keepalive probe và cũng không phải WebSocket Ping/Pong control frame.

### 5.3. Client demo đáp ứng PING

Có thể dùng một TCP client được xây dựng bằng Netty và phản hồi PING, hoặc nhập thủ công bằng trình client TCP dòng. Handler sau minh họa logic cần có ở một Netty client với pipeline `LineBasedFrameDecoder → StringDecoder → StringEncoder → PongHandler`:

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class PongHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        String line = message.trim();
        if (line.startsWith("PING ")) {
            ctx.writeAndFlush("PONG " + line.substring(5) + "\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        } else {
            System.out.println("Server: " + line);
        }
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        cause.printStackTrace();
        ctx.close();
    }
}
```

Một kết nối khỏe, ít traffic nghiệp vụ: sau khoảng 10 giây server phát PING, client trả PONG, reader timer được cập nhật, và vòng tiếp theo tiếp tục. Nếu client cố tình **không** trả PONG, server đóng sau deadline PONG (hoặc theo các điều kiện idle khác).

Đừng dùng `readIdleTime=30s` và `pongTimeout=12s` như những số liệu đủ tốt cho production nếu không có đo đạc RTT, load, GC pauses, mạng di động, độ trễ EventLoop và đặc tính ứng dụng.

## 6. Thời gian idle, heartbeat và timeout không giống nhau

### 6.1. Phân biệt các cơ chế

| Công cụ | Tín hiệu/đơn vị theo dõi | Mục đích | Điều không bảo đảm |
| --- | --- | --- | --- |
| `IdleStateHandler` | Khoảng im lặng đọc, ghi hoặc cả hai | Phát sự kiện để ứng dụng tự xử lý | Không tự đóng kênh, không kiểm chứng PONG |
| `ReadTimeoutHandler` | Không có read activity trong khoảng thời gian | Chủ động báo read timeout, thường dẫn tới đóng kênh | Không biết request nghiệp vụ nào đang chờ |
| `WriteTimeoutHandler` | Một thao tác write không hoàn tất trong deadline | Phát hiện ghi bị trì hoãn/thất bại | Không chứng minh peer đã xử lý nội dung |
| `ChannelOption.SO_KEEPALIVE` | TCP keepalive ở tầng kernel | Hỗ trợ phát hiện một số peer half-open theo cấu hình OS | Thời gian mặc định có thể rất dài; không biết liveness ứng dụng |
| PING/PONG tầng ứng dụng | Request heartbeat và response tương ứng | Kiểm tra peer còn đọc/giải mã/phản hồi theo giao thức | Không thay thế authorization hoặc request deadlines |
| `SslHandler` handshake timeout | Giai đoạn thiết lập TLS | Ngăn handshake kéo dài vô hạn | Không kiểm tra liveness nghiệp vụ sau handshake |
| Request deadline | Một request/RPC cụ thể | Bảo đảm tổng thời gian phục vụ nằm trong ngân sách | Không tự nói toàn bộ kết nối đã chết |

### 6.2. Reader idle không phải “mỗi request phải được trả lời sau N giây”

Ví dụ client gửi request A, nhưng server chỉ gửi thông điệp giữ phiên PONG. Reader idle timer có thể được cập nhật vì inbound vẫn hoạt động, trong khi request A đã chờ quá hạn.

Đối với RPC, cần gắn timeout cho từng request ID, hủy hoặc bỏ qua response muộn, giới hạn số request inflight và retry có kiểm soát. Không lạm dụng reader idle để thay thế lời hứa SLA riêng của mỗi request.

### 6.3. Khi nào có thể đóng ngay? Khi nào cần dung sai?

Một chính sách thường gồm ít nhất hai mức:

- **Phát hiện bất thường:** không có read trong X giây hoặc thiếu ack heartbeat.
- **Kết luận không còn tin cậy:** quá thời gian PONG, quá số heartbeat liên tiếp bị mất, hoặc TCP/transport báo lỗi rõ ràng.

Với mạng có độ trễ biến thiên lớn, chọn ngưỡng cần chừa biên độ; có thể dùng RTT đo được, jitter, tần suất idle, tải EventLoop và kỳ vọng của giao thức. Nếu đóng quá nhạy, người dùng gặp reconnect liên tục; nếu chờ quá lâu, tài nguyên treo và phát hiện sự cố chậm.

Không gửi heartbeat với tần suất cao không cần thiết: mỗi frame và timer đều có chi phí CPU, scheduler, mạng, pin thiết bị và bộ nhớ.

## 7. Phục hồi sau idle: đóng kênh không đồng nghĩa đã hồi phục

Trong hệ thống Netty, **phát hiện idle** và **phục hồi kết nối** là hai tầng thiết kế.

### 7.1. Server-side

Server thường:

1. Gửi heartbeat hoặc xác nhận tình trạng nhàn rỗi theo policy.
2. Hủy request/liveness timer khi hợp lệ hoặc đóng channel nếu quá hạn.
3. Giải phóng state per-channel: pending requests, subscription, retained `ByteBuf`, session, các tài nguyên nghiệp vụ.
4. Cập nhật metrics: idle cause, timeout, close count, inflight tasks.
5. Cho client tạo **kết nối mới**; không “reconnect” chính đối tượng `Channel` đã đóng.

### 7.2. Client-side reconnect an toàn

Client thường nhận `channelInactive()` hoặc connect failure, rồi tạo kết nối mới với **backoff có giới hạn và jitter**. Đừng lặp lại `bootstrap.connect()` trong vòng `while(true)` trên `EventLoop`; nó có thể làm nóng CPU, gây reconnect storm và đè lên server vừa phục hồi.

Ví dụ mô hình trách nhiệm:

```text
Client CONNECTING
     |
     +--> TCP/TLS OK --> ACTIVE (heartbeat / request)
     |                     |
     |                     +--> idle hoặc lỗi --> CLOSED
     |                                            |
     +<----------- schedule retry(backoff+jitter)-+
     |
     +--> TCP/TLS lỗi --> schedule retry(backoff+jitter)

Mỗi lần CONNECT phải tạo Channel, handler và timer mới.
Request retry cần deadline, request ID/idempotency và ngân sách riêng.
```

Có thể dùng `EventLoopGroup.next().schedule(...)` để hẹn một lượt kết nối sau này; task phải kiểm tra client có đang shutdown hay không. Tránh lên lịch trùng nhiều reconnect từ `exceptionCaught`, `channelInactive` và connect-failure listener. Khi stop service, hủy nhiệm vụ reconnect và đóng groups đúng thứ tự.

Nếu kết nối chứa stream, transaction hoặc subscription, reconnect chỉ phục hồi transport. Ứng dụng còn phải quyết định cách khôi phục state, đăng ký lại, đồng bộ offset, deduplicate request và xử lý những bản tin có thể đã được server nhận nhưng client chưa thấy ACK.

### 7.3. Heartbeat không tự đồng bộ dữ liệu sau khi kết nối lại

Một PONG chứng minh peer đã xử lý heartbeat đó trong khung thời gian đã chọn, **không** chứng minh dữ liệu giữa hai phía đã đồng bộ hoặc các transaction trước đã commit. Sau reconnect, phải có protocol khôi phục trạng thái hoặc replay theo offset/version. Tránh tự động gửi lại tác vụ không idempotent (chẳng hạn thanh toán) chỉ vì Channel cũ đã bị đóng.

## 8. Tương tác với backpressure, EventLoop, TLS và ByteBuf

### 8.1. EventLoop lag tạo false timeout

`IdleStateHandler` dùng các scheduled tasks trên executor gắn với pipeline; khi `EventLoop` bị chặn bởi database call, `Thread.sleep()` hoặc xử lý CPU lâu, idle event và callback nhận PONG đều có thể chạy muộn. Điều này làm kết luận timeout không đáng tin và có thể tạo một loạt kết nối bị đóng khi EventLoop phục hồi.

Giải pháp: tách blocking business tasks sang executor có hàng đợi hữu hạn; giữ EventLoop chỉ thực hiện I/O và callback nhanh; đo event-loop lag và độ trễ xử lý. Một timer 10 giây không bảo đảm callback chạy chính xác ở mốc 10 giây nếu loop đang quá tải.

### 8.2. Heartbeat cũng phải tuân theo writability

Khi client không đọc response, `ChannelOutboundBuffer` có thể tích lũy dữ liệu. Nếu thấy `!channel.isWritable()`, đừng tiếp tục enqueue PING không giới hạn. Kết hợp `WriteBufferWaterMark`, kiểm tra `isWritable()` và hạn mức pending writes. Đối với giao thức hỗ trợ multiplexing, tránh để heartbeat chặn vô hạn bởi backlog nghiệp vụ; có thể cần chính sách ưu tiên bản tin kiểm soát nhưng vẫn bounded.

Trong server demo, khi cần gửi PING nhưng Channel không writable, code đóng kênh để tránh tăng bộ đệm. Đây là một lựa chọn nghiêm ngặt; các hệ thống thực tế có thể chọn retry có giới hạn dựa trên mức độ nghiêm trọng của kết nối.

### 8.3. ByteBuf thuộc về ai?

Nếu heartbeat dùng `StringEncoder`, handler chỉ gửi String; Netty encoder tạo và quản lý outbound `ByteBuf`. Nếu tự dựng frame `ByteBuf`, phải tuân thủ quy tắc ownership: sau khi message được bàn giao thành công qua `writeAndFlush()`, **không release lại buffer** ở callback; nếu exception xảy ra trước khi giao message cho Netty, giải phóng đúng phần ownership của ứng dụng.

Trong `channelRead()` nhận inbound `ByteBuf`, `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release. Khi offload nghiệp vụ ra worker khác, dùng copy/`retainedDuplicate()` và release đúng ở nhánh worker, reject, cancel; không để heartbeat/idle callback giữ buffer được auto-release.

### 8.4. TLS và heartbeat

Trên kết nối TLS, `SslHandler` nên được đặt trước decoder và application handlers theo chiều inbound. Nếu muốn đọc/ghi idle được tính theo **application messages**, đặt `IdleStateHandler` sau codec và chỉ chạy protocol heartbeat sau khi `SslHandler.handshakeFuture()` thành công. Khi TLS xác thực thất bại, đóng kênh; **không fallback sang plaintext** để giữ kết nối hoạt động.

TLS session resumption và TCP reconnect là hai việc khác nhau. Một kết nối TCP mới có thể cần TLS handshake mới (có hoặc không resumption); không tái sử dụng `SslHandler` stateful của Channel cũ.

## 9. Kiểm thử ba loại idle và hành vi heartbeat

### 9.1. Ma trận kịch bản

| Tình huống | Kỳ vọng |
| --- | --- |
| Không đọc, không ghi, không tạo heartbeat | Quan sát cả reader/writer/all idle theo các ngưỡng tương ứng |
| Chỉ có inbound messages định kỳ | `READER_IDLE` không phát nếu inbound đến kịp; `WRITER_IDLE` vẫn có thể phát |
| Chỉ có outbound messages định kỳ | `WRITER_IDLE` không phát nếu ghi đúng hạn; `READER_IDLE` vẫn có thể phát |
| Hai chiều có traffic liên tục | Không phát idle trong khoảng kiểm tra nếu activity phù hợp |
| Server gửi PING, client trả PONG đúng ID | Hủy PONG deadline, kết nối không bị đóng do heartbeat |
| Client không trả PONG | Đóng kênh khi PONG deadline hết |
| Client trả PONG sai ID | Không coi là liveness hợp lệ; đóng/kết thúc theo policy |
| Client chỉ gửi từng byte không đủ frame | Khi handler sau decoder, reader idle vẫn có thể xuất hiện |
| Channel outbound trở nên unwritable | Không tích lũy heartbeat vô hạn |
| Client đóng giữa lúc chờ PONG | Hủy timer riêng, dọn session state |
| EventLoop bị chặn | Timer callback có thể muộn; phát hiện qua event-loop lag metric |
| Server shutdown | Không tạo timer/reconnect mới; giải phóng handler state |

### 9.2. Kiểm tra phân biệt `isFirst()`

Với một test chỉ theo dõi writer idle, tắt các ngưỡng khác (`new IdleStateHandler(0, 1, 0, TimeUnit.SECONDS)`). Khi không ghi gì, nhận sự kiện đầu tiên có `isFirst() == true`; những sự kiện lặp lại thường có `false`. Sau một hoạt động ghi hợp lệ đi qua handler, một chu kỳ writer idle mới có thể lại bắt đầu bằng “first”. Cần lưu ý chạy scheduled tasks trên EventLoop và đo thời gian có biên độ phù hợp.

### 9.3. Sử dụng `EmbeddedChannel`

`EmbeddedChannel` cho phép dựng pipeline `IdleStateHandler + handler bắt event` để kiểm tra hành vi khi không có socket thật. Vì idle dựa trên scheduled tasks, bài kiểm thử phải **thực sự kích hoạt các scheduled tasks của EmbeddedChannel** theo thời gian/chức năng mà phiên bản Netty hỗ trợ (ví dụ điều khiển thời gian và gọi `runScheduledPendingTasks()`); chỉ gọi `writeInbound()` một lần rồi lập tức assert timeout sẽ không đủ.

Ngoài unit test, nên có integration test với TCP thật và thời gian idle ngắn, thực hiện ít nhất hai client: một trả PONG đúng và một không trả. Với TLS, bổ sung tình huống handshake thành công, handshake thất bại và application heartbeat chỉ bắt đầu sau handshake.

**Không được giả định mọi bài test heartbeat đều xác thực liveness end-to-end.** Nếu test chỉ inject trực tiếp `IdleStateEvent` thì nó kiểm tra code phản ứng sự kiện, chưa kiểm tra bộ đếm thời gian của `IdleStateHandler` hay hành vi TCP thực tế.

## 10. Quan sát vận hành và lỗi cấu hình thường gặp

### 10.1. Các metric nên có

- `netty.channel.active`: số kết nối đang active, phân theo loại dịch vụ/protocol.
- `netty.idle.reader_events`, `writer_events`, `all_events`: số sự kiện theo trạng thái.
- `netty.heartbeat.ping_sent`, `pong_received`, `pong_timeout`: độ tin cậy liveness.
- `netty.heartbeat.rtt_ms`: thời gian PING → PONG để điều chỉnh ngưỡng.
- `netty.channel.close.reason`: timeout, remote close, TLS failure, protocol violation, overload.
- `netty.channel.unwritable_time_ms`: nhận diện client đọc chậm hoặc write buffer bị đầy.
- `netty.eventloop.lag_ms`, CPU, GC pauses: tìm nguyên nhân timeout không chính xác.
- `netty.client.reconnect_attempts`, `reconnect_backoff_ms`: phát hiện reconnect storm.

Hạn chế cardinality khi gắn nhãn metric; không gắn địa chỉ IP, request ID hoặc Channel ID vô hạn vào histogram. Ghi log các ví dụ có trace ID phù hợp khi cần điều tra, không log dữ liệu nhạy cảm của heartbeat payload.

### 10.2. Bảng xử lý sự cố

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy `IdleStateEvent` | Chưa thêm handler, đặt ngưỡng bằng 0, Channel inactive, hoặc event không được propagate | Kiểm tra pipeline, cấu hình, `userEventTriggered()` |
| `READER_IDLE` dù socket vẫn có byte | Handler đặt sau decoder; byte chưa tạo frame | Xác định định nghĩa read activity, thêm framing deadline |
| `ALL_IDLE` gần như không xuất hiện | Server cứ gửi PING/response làm phát sinh write activity | Không ép all idle phải có; đánh giá lại mục tiêu |
| Kết nối bị đóng quá sớm | Ngưỡng quá thấp, RTT/jitter cao hoặc EventLoop lag | Đo và tăng biên an toàn, tách blocking tasks |
| Nhận `WRITER_IDLE` dù client vẫn gửi dữ liệu | Writer idle chỉ xem chiều **ghi** | Giải thích sự khác nhau giữa reader/writer |
| Bị ping storm hoặc nhiều timers | Không giữ trạng thái PONG pending; mỗi event gửi PING mới | Chỉ một heartbeat pending mỗi Channel |
| Client còn sống nhưng server báo không có PONG | Client không hiểu protocol, packet delay, queue outbound hoặc timeout quá ngắn | Xác minh format và deadline, đo mạng |
| Bật `SO_KEEPALIVE` mà không thấy heartbeat ứng dụng | TCP keepalive không sinh PING/PONG của protocol | Dùng heartbeat nếu cần liveness tầng ứng dụng |
| Reconnect quá dày khi server down | Retry không có backoff hoặc nhiều nơi cùng lên lịch | Exponential backoff có jitter và giới hạn |
| Sau reconnect bị gửi trùng request | Auto-retry thao tác không idempotent | Request IDs, deduplication, reconciliation |

## 11. Bài tập tự thực hành

### Bài 1 — Quan sát từng trạng thái riêng

Tạo ba cấu hình `IdleStateHandler`, lần lượt bật một loại `READER_IDLE`, `WRITER_IDLE`, `ALL_IDLE` và tắt hai loại còn lại. Dùng hai Netty peers gửi dữ liệu theo một chiều rồi đổi chiều. Ghi lại chính xác sự kiện nào xuất hiện và lý do.

### Bài 2 — Chuyển vị trí handler

Trong TCP server có `LineBasedFrameDecoder`, đặt `IdleStateHandler` lần lượt trước và sau decoder. Một client gửi 1 byte mỗi 3 giây nhưng không gửi dấu xuống dòng. Với ngưỡng reader idle 5 giây, giải thích vì sao kết quả hai cách đặt khác nhau; bổ sung giải pháp chống slow-message.

### Bài 3 — Heartbeat mất phản hồi

Sửa server demo để đóng sau **hai lần heartbeat timeout liên tiếp** thay vì một lần, nhưng không để một Channel có hơn một PING đang chờ cùng lúc. Xác định chỗ reset counter, chỗ cancel deadline và thử kịch bản PONG tới sát thời gian deadline.

### Bài 4 — Client phục hồi sau mất kết nối

Thiết kế client Netty reconnect với backoff: thử lại ở các khoảng giả định 1s, 2s, 4s, 8s và giới hạn tối đa, thêm jitter. Khi client dừng, không được tạo thêm Channel mới. Nêu cách tránh retry trùng giữa connect failure và `channelInactive()`.

### Bài 5 — Liveness và request deadline

Một kết nối liên tục nhận PONG nhưng request `getBalance` đã chờ 10 giây. Hãy giải thích vì sao `READER_IDLE` không phát và thiết kế timeout đúng cho request có ID, đồng thời vẫn giữ heartbeat phục vụ phát hiện kết nối chết.

### Câu hỏi tự kiểm tra

1. `WRITER_IDLE` có nghĩa phía bên kia không nhận được dữ liệu không? Vì sao?
2. `ALL_IDLE` có nhất thiết xuất hiện sau `READER_IDLE` không?
3. Khi nào nên dùng `isFirst()`, và vì sao vẫn phải giữ trạng thái heartbeat riêng?
4. `setAutoRead(false)` do backpressure có thể ảnh hưởng tới việc quan sát reader idle như thế nào?
5. Vì sao `SslHandler` và `SO_KEEPALIVE` không thay thế heartbeat nghiệp vụ?
6. Tại sao không được gọi `Thread.sleep()` trong `userEventTriggered()`?

**Kết luận:** `IdleStateHandler` là bộ cảm biến **độ im lặng của Channel theo chiều đọc/ghi**, không phải một cơ chế tự chữa lỗi. Trong Netty, hãy chọn đúng vị trí handler và ngưỡng `READER_IDLE`/`WRITER_IDLE`/`ALL_IDLE`, nhận sự kiện ở `userEventTriggered()`, dùng heartbeat có giới hạn và deadline hợp lý, rồi quản lý đóng kênh, tài nguyên, reconnect và trạng thái nghiệp vụ một cách rõ ràng.

