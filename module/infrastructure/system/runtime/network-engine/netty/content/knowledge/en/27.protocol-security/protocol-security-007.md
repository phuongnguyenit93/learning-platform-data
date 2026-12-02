# Slow client, slow request và thời hạn hoàn tất thông điệp

## 1. Vấn đề: kết nối vẫn hoạt động nhưng thông điệp không bao giờ hoàn tất

Một TCP server viết bằng Netty thường chấp nhận nhiều `Channel` trên số lượng `EventLoop` giới hạn. TCP là luồng byte: một lời gọi `channelRead()` có thể mang một phần thông điệp, nhiều thông điệp hoặc phần cuối của thông điệp trước. Vì thế, decoder phải lưu phần dữ liệu chưa hoàn tất cho đến khi đọc đủ một frame.

Một **slow client** có thể đọc phản hồi rất chậm, làm dữ liệu outbound tích tụ; hoặc gửi dữ liệu quá chậm. Một **slow request** là yêu cầu được bắt đầu nhưng kéo dài bất thường trong một giai đoạn, chẳng hạn từ lúc nhận byte đầu tiên đến khi đủ phần header/body, hoặc trong lúc chờ tác vụ nghiệp vụ. Ở tầng HTTP, cách gửi header nhỏ giọt để giữ nhiều kết nối mở thường được gọi là *Slowloris*. Vấn đề tương tự xảy ra với giao thức TCP tùy biến: client khai báo payload dài 16 KiB rồi gửi từng byte cách nhau vài giây.

Ví dụ, giao thức TCP có 4 byte độ dài big-endian và payload:

```text
00 00 40 00    # khai báo 16.384 byte
50             # byte đầu payload ('P')
...            # chờ rất lâu mới gửi byte tiếp theo
```

Nếu server chỉ kiểm tra `Channel.isActive()` hoặc thời gian **không có byte mới**, client vẫn có thể giữ kết nối bằng cách gửi một byte trước mỗi lần hết hạn idle. `ByteToMessageDecoder` sẽ tiếp tục giữ dữ liệu đang chờ; nhiều kết nối kiểu này có thể tiêu tốn bộ nhớ, file descriptor, trạng thái phiên và thời gian xử lý.

Mục tiêu của bài học thuộc chương **Bảo vệ giao thức** là đặt giới hạn cả về **kích thước**, **thời gian hoàn tất**, **tốc độ/khối lượng công việc** và **bộ nhớ outbound**, đồng thời không chặn EventLoop và không đóng nhầm những client chậm hợp lệ.

## 2. Phân biệt bốn loại thời hạn

| Giới hạn | Bắt đầu đo | Điều kiện hết hạn | Bảo vệ điều gì? |
| --- | --- | --- | --- |
| **Idle/gap timeout** | Từ lần đọc/ghi gần nhất | Không có hoạt động trong N giây | Kết nối ngừng hoạt động hoàn toàn |
| **Absolute message deadline** | Từ **byte đầu tiên của một frame** | Frame chưa hoàn tất sau N giây, dù vẫn có byte mới | Client gửi nhỏ giọt để giữ frame dang dở |
| **Request processing timeout** | Khi nhận đủ request và chuyển sang nghiệp vụ | Xử lý/chờ dependency quá lâu | Worker, DB pool, memory và request đang chờ |
| **Write/response timeout** | Khi bắt đầu ghi phản hồi | Thao tác ghi không hoàn tất trong thời hạn | Output backlog và thao tác ghi bị kẹt |

Một số giao thức cần thêm **first-byte deadline** từ lúc kết nối hoặc TLS handshake kết thúc đến byte ứng dụng đầu tiên. Absolute message deadline bắt đầu ở byte đầu của frame nên **không** tự phát hiện client giữ socket nhưng chưa gửi byte nào.

Hãy hình dung ba trường hợp:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty server
    Note over C,S: A. Client ngừng gửi
    C->>S: 2 byte header
    Note over S: 10 s không có byte mới → idle timeout
    Note over C,S: B. Client nhỏ giọt
    C->>S: 2 byte header
    loop Mỗi 4 giây
        C->>S: 1 byte tiếp theo
    end
    Note over S: Idle 10 s không hết hạn; deadline 5 s phải đóng frame dở
    Note over C,S: C. Client gửi đủ frame
    C->>S: 4 byte length + payload
    S-->>C: Phản hồi
```

**Điểm phân biệt quan trọng:** `IdleStateHandler` và `ReadTimeoutHandler` hữu ích để tìm khoảng thời gian không có hoạt động đọc, nhưng nếu đặt **trước decoder**, byte nhỏ giọt có thể liên tục làm mới đồng hồ. Đặt chúng **sau decoder** sẽ đo hoạt động của những frame đã hoàn chỉnh, song đó vẫn là **thời gian từ lần đọc hoàn chỉnh cuối**, chưa phải một deadline riêng cho **mỗi frame đang được ghép**. Một frame mới bắt đầu ngay sau một frame cũ, rồi kéo dài, có thể bị timeout ở thời điểm không tương ứng với thời hạn từ byte đầu của chính frame mới. Muốn bảo đảm ngữ nghĩa chặt chẽ, hãy quản lý deadline ở nơi biết trạng thái ghép frame.

## 3. Những công cụ Netty bảo vệ từng lớp

| Công cụ | Công dụng chính | Không tự giải quyết |
| --- | --- | --- |
| `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Timeout bắt tay TCP của client | Request chậm sau khi connect |
| `SslHandler.setHandshakeTimeoutMillis(...)` | Deadline thực hiện TLS handshake | Deadline hoàn tất request ứng dụng |
| `IdleStateHandler` | Phát `IdleStateEvent` khi reader/writer/all idle | Tự quyết định đóng hoặc quota; không bảo đảm absolute deadline |
| `ReadTimeoutHandler` | Ném `ReadTimeoutException` và đóng channel khi không có read đủ lâu | Byte nhỏ giọt nếu timer được làm mới bởi từng chunk |
| `LengthFieldBasedFrameDecoder(maxFrameLength, ...)` | Cắt frame theo length field và giới hạn tổng chiều dài frame | Thời gian phải chờ đủ frame |
| `DelimiterBasedFrameDecoder`, `LineBasedFrameDecoder` | Giới hạn kích thước thông điệp theo delimiter | Thời gian chờ dấu kết thúc |
| `HttpServerCodec` / `HttpObjectAggregator` | Giới hạn header/chunk/body HTTP theo cấu hình | Slow HTTP request theo thời gian trên mọi pha |
| `WriteTimeoutHandler` | Timeout cho thao tác ghi chưa hoàn tất | Peer ứng dụng đã **đọc** dữ liệu hay chưa |
| `WriteBufferWaterMark` và `Channel.isWritable()` | Quan sát áp lực buffer ghi của channel | Tổng tài nguyên server hoặc hàng đợi do ứng dụng tự tạo |

Không có một handler mặc định duy nhất bảo vệ trọn vẹn mọi dạng slow client. Từng cơ chế cần được đặt đúng vị trí và phối hợp với quota, giới hạn kết nối, deadline nghiệp vụ, chính sách từ chối.

## 4. Thiết kế chính sách cho một giao thức TCP

Giả sử server nhận thông điệp có cấu trúc:

```text
 +-------------------+---------------------------+
 | length: uint32 BE | payload: length byte      |
 +-------------------+---------------------------+
```

Chọn chính sách minh họa:

- **Payload tối đa:** 16 KiB mỗi frame, không chấp nhận độ dài bằng 0.
- **Inactivity đọc:** đóng nếu 10 giây không có byte nào tới vị trí `IdleStateHandler`.
- **Hoàn tất frame:** từ byte đầu tiên của cả header 4 byte đến byte cuối payload không quá 5 giây.
- **Phản hồi outbound:** thao tác ghi không được treo quá 5 giây; buffer ghi dùng mốc low/high 32/64 KiB.
- **Tải nghiệp vụ:** xử lý nhẹ ở EventLoop; nếu có JDBC/HTTP đồng bộ, chuyển qua executor giới hạn đồng thời, áp dụng deadline và quota riêng.

Các con số này chỉ dùng cho bài tập. Ở sản phẩm thực, cần đo RTT, phân bố kích thước request, điều kiện di động và độ trễ p99 để chọn ngưỡng. Deadline cố định 5 giây cho frame 16 KiB ngầm yêu cầu tốc độ truyền trung bình đủ lớn; mạng chậm hợp lệ có thể cần deadline theo kích thước hoặc theo loại request.

## 5. Ví dụ Netty 4.1: decoder có thời hạn tuyệt đối

`LengthFieldBasedFrameDecoder` giải quyết giới hạn kích thước nhưng không có sẵn deadline “từ byte đầu của frame này đến byte cuối”. Để minh họa chính xác phạm vi đo, ví dụ sau xây dựng một `ByteToMessageDecoder` nhỏ:

1. Ngay khi decoder thấy byte đầu tiên của frame, ghi thời điểm bắt đầu và lên lịch đóng nếu quá hạn.
2. Nếu chưa đủ 4 byte header hoặc chưa đủ payload, giữ trạng thái ghép và trả về.
3. Nếu có thêm byte sau đó, **không đặt lại** thời điểm bắt đầu; trước khi giải mã tiếp, kiểm tra cả deadline theo đồng hồ monotonic.
4. Khi đủ frame, phát `ByteBuf` ra pipeline và hủy timer; nếu buffer chứa frame tiếp theo, Netty gọi `decode()` tiếp để mở deadline độc lập.
5. Khi channel đóng hoặc handler bị gỡ, hủy timer còn lại.

Ví dụ là một TCP server tối giản, dùng UTF-8 cho phần payload và trả phản hồi theo cùng cấu trúc. Mã dùng API Netty 4.1:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;
import io.netty.handler.timeout.WriteTimeoutHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class SlowClientProtectedServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();

                        // Theo dõi byte tới trước khi chuyển vào decoder.
                        p.addLast("readIdle",
                            new IdleStateHandler(10, 0, 0, TimeUnit.SECONDS));
                        p.addLast("frame", new DeadlineFrameDecoder());

                        // Handler outbound phải nằm trước business handler
                        // để quan sát ctx.writeAndFlush(...) từ business.
                        p.addLast("writeTimeout",
                            new WriteTimeoutHandler(5, TimeUnit.SECONDS));
                        p.addLast("guard", new GuardHandler());
                        p.addLast("service", new ReplyHandler());
                    }
                });

            Channel listening = server.bind(9000).sync().channel();
            System.out.println("Listening on 9000");
            listening.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class DeadlineFrameDecoder
            extends ByteToMessageDecoder {
        private static final int MAX_PAYLOAD = 16 * 1024;
        private static final long MAX_NANOS =
            TimeUnit.SECONDS.toNanos(5);

        // Tất cả state này thuộc EventLoop của channel.
        private int payloadLength = -1; // -1 nghĩa là đang đợi header.
        private boolean assembling;
        private long startedNanos;
        private ScheduledFuture<?> deadline;

        @Override
        protected void decode(
                ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
            if (!in.isReadable()) {
                return;
            }

            if (!assembling) {
                assembling = true;
                startedNanos = System.nanoTime();
                deadline = ctx.executor().schedule(() -> {
                    if (assembling) {
                        // Kể cả khi không có byte mới, deadline vẫn kích hoạt.
                        ctx.close();
                    }
                }, 5, TimeUnit.SECONDS);
            }

            // Không phụ thuộc việc timer có bị trễ bởi EventLoop hay không.
            if (System.nanoTime() - startedNanos >= MAX_NANOS) {
                ctx.close();
                return;
            }

            if (payloadLength == -1) {
                if (in.readableBytes() < 4) {
                    return; // Header chưa đủ.
                }

                long rawLength = in.getUnsignedInt(in.readerIndex());
                if (rawLength == 0) {
                    throw new CorruptedFrameException("Zero-length frame");
                }
                if (rawLength > MAX_PAYLOAD) {
                    throw new TooLongFrameException(
                        "Frame payload too large: " + rawLength);
                }

                in.skipBytes(4);
                payloadLength = (int) rawLength;
            }

            if (in.readableBytes() < payloadLength) {
                return; // Trickle bytes không reset deadline.
            }

            // readRetainedSlice() chuyển quyền sở hữu frame cho handler sau.
            out.add(in.readRetainedSlice(payloadLength));
            payloadLength = -1;
            cancelDeadline(); // Frame hoàn tất, không giữ timer cũ.
        }

        private void cancelDeadline() {
            assembling = false;
            startedNanos = 0;
            if (deadline != null) {
                deadline.cancel(false);
                deadline = null;
            }
        }

        @Override
        protected void decodeLast(
                ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
            // Kết nối đóng giữa frame: loại bỏ phần byte dở ở cumulation.
            cancelDeadline();
        }

        @Override
        protected void handlerRemoved0(ChannelHandlerContext ctx) {
            cancelDeadline();
        }
    }

    private static final class GuardHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof IdleStateEvent
                    && ((IdleStateEvent) evt).state() == IdleState.READER_IDLE) {
                System.err.println("Reader idle > 10 seconds");
                ctx.close();
                return;
            }
            ctx.fireUserEventTriggered(evt);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            // Ứng dụng thực tế phân loại và đếm vi phạm, tránh log flood.
            System.err.println("Protocol/transport error: " + cause);
            ctx.close();
        }
    }

    private static final class ReplyHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
            if (!ctx.channel().isWritable()) {
                // Chính sách demo: đóng client không theo kịp đầu ra.
                ctx.close();
                return;
            }

            String request = frame.toString(StandardCharsets.UTF_8);
            String response = "PING".equals(request) ? "PONG" : "ERR";
            byte[] body = response.getBytes(StandardCharsets.UTF_8);

            ByteBuf outbound = ctx.alloc().buffer(4 + body.length);
            outbound.writeInt(body.length);
            outbound.writeBytes(body);
            ctx.writeAndFlush(outbound)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }
}
```

### Đọc kỹ những lựa chọn trong ví dụ

**Deadline bắt đầu lúc nào?** Sau khi có byte đầu tiên của frame ở vị trí decoder. Nó bao gồm cả thời gian chờ header 4 byte và phần payload. Nếu client gửi đủ nhiều frame trong một lần đọc TCP, decoder bắt đầu/kết thúc một deadline cho từng frame liên tiếp; một frame hoàn chỉnh ngay lập tức không bị mất thêm 5 giây.

**Tại sao vừa cần timer vừa cần `System.nanoTime()`?** Timer đóng phiên ngay cả khi không có byte tiếp theo. Kiểm tra elapsed time ở mỗi lần `decode()` giúp không chấp nhận frame đã quá hạn chỉ vì EventLoop xử lý timer muộn. `System.nanoTime()` dùng để đo khoảng thời gian trôi, không dùng đồng hồ lịch `currentTimeMillis()` vốn có thể bị chỉnh.

**Tại sao phải hủy timer?** Mỗi `ScheduledFuture` đang chờ giữ callback và có thể giữ tham chiếu đến context/channel. Decoder giải phóng handle khi frame hoàn tất hoặc bị gỡ/đóng. Khi server đã biết kết nối không thể phục hồi trong phiên đó, nó không tiếp tục chờ bytes.

**Ai sở hữu `ByteBuf`?** `readRetainedSlice()` tạo một view có tăng reference count cho frame chuyển tiếp. `SimpleChannelInboundHandler<ByteBuf>` tự giải phóng reference đó sau `channelRead0()` theo mặc định. Nếu đưa frame vào tác vụ async, phải `retain()` thêm trước khi callback trả về và `release()` đúng số lần tương ứng, hoặc sao chép dữ liệu sang DTO. Không giữ buffer cumulation của decoder ở một thread khác.

**Tại sao decoder không dùng `LengthFieldBasedFrameDecoder`?** Vì bài tập cần biết *thời điểm byte đầu của từng frame* và trạng thái đang ghép frame để đặt deadline. Trong hệ thống sản xuất có thể đóng gói policy thành decoder chuyên dụng hoặc một state machine đặt cạnh codec hiện có, nhưng phải bảo đảm đúng thứ tự nhận byte và không đánh mất trường hợp frame còn dở.

**Giới hạn ví dụ:** Đoạn code xử lý nghiệp vụ rất nhẹ để giữ EventLoop thông thoáng. Nó chưa có limit số kết nối toàn server, quota theo IP, xác thực/TLS, request concurrency, metric chi tiết, graceful drain hay chính sách retry. Phần này cần bổ sung theo môi trường triển khai.

## 6. Chống slow request ở các giai đoạn khác

Absolute deadline hoàn tất frame chỉ là một lớp. Cần nhìn toàn bộ vòng đời request:

```mermaid
flowchart LR
    A["Accept TCP"] --> B["TLS handshake<br/>timeout"]
    B --> C["Đợi byte đầu<br/>first-byte timeout"]
    C --> D["Đọc header/body<br/>size + total deadline"]
    D --> E["Xử lý nghiệp vụ<br/>timeout + quota"]
    E --> F["Ghi response<br/>watermark + timeout"]
    F --> G["Giữ hoặc đóng phiên<br/>idle/keepalive"]
```

| Giai đoạn | Rủi ro | Cách giới hạn |
| --- | --- | --- |
| Accept/handshake | Client mở nhiều kết nối rồi không hoàn tất TLS | Giới hạn connection, handshake timeout, quota trước xác thực |
| Chờ byte đầu | Client giữ socket im lặng | Reader idle/first-byte deadline từ mốc phiên sẵn sàng |
| Header | Gửi header từng byte, quá nhiều field | Total header deadline, max header size, max field count |
| Body/frame | Khai báo length hợp lệ rồi nhỏ giọt vô hạn | Max length + deadline tính từ byte đầu + tùy chọn min throughput |
| Nghiệp vụ | Query DB hoặc gọi API bên ngoài treo | Deadline thực thi, pool/bulkhead, giới hạn số request in-flight |
| Response | Client không đọc hoặc đọc rất chậm | Watermark, outbound quota, write timeout, đóng kết nối quá tải |
| Keep-alive | Kết nối rỗi lâu không có yêu cầu | Idle timeout và giới hạn kết nối đồng thời |

Với HTTP, **kích thước header/body** và **thời gian hoàn tất header/body** là hai cấu hình khác nhau. `HttpServerCodec` hay `HttpObjectAggregator` có thể áp giới hạn về kích thước, nhưng một request không hoàn tất trong thời gian cho phép vẫn cần policy timeout. Với HTTP chunked, WebSocket fragmented message hoặc stream đa luồng như HTTP/2, cần áp deadline/quota ở đúng **đơn vị thông điệp hoặc stream**, không giả định mỗi `channelRead()` ứng với một yêu cầu hoàn chỉnh. Những thời hạn cấp stream phải độc lập với timeout kết nối nếu nhiều stream cùng chia sẻ một socket.

Nếu server có thể chủ động tạm dừng `AUTO_READ` để áp dụng backpressure, deadline cho một frame chưa hoàn tất cần phản ánh chính sách rõ ràng: tiếp tục tính và có thể đóng, hoặc tạm dừng khi **chính server** là bên ngừng đọc. Nếu không phân biệt, một client hợp lệ có thể bị đóng vì server tự tạo khoảng chậm.

## 7. Slow client ở chiều đọc response và backpressure

Slow client không chỉ là bên gửi request nhỏ giọt. Một client nhận dữ liệu rất chậm có thể khiến server phải giữ nhiều dữ liệu ghi trong bộ nhớ. Một `ChannelFuture` ghi thành công chỉ xác nhận thao tác ghi ở tầng Netty/transport theo ngữ nghĩa tương ứng; nó **không chứng minh client đã đọc hoặc xử lý phản hồi**.

Ví dụ server muốn đẩy 10.000 sự kiện mỗi giây đến một client chỉ đọc được 100 sự kiện mỗi giây. Nếu ứng dụng cứ gọi `writeAndFlush()` cho mọi sự kiện và lưu thêm trong queue riêng, memory có thể tăng dù pipeline giải mã request đã được bảo vệ.

Các cơ chế nên phối hợp:

1. Cấu hình `WriteBufferWaterMark(low, high)` và quan sát `channel.isWritable()`/`channelWritabilityChanged()`. Mốc này chỉ phản ánh byte pending trong bộ đệm ghi của Netty; không áp trần cho mọi queue của ứng dụng.
2. Giới hạn **số message/byte đang chờ** theo channel và toàn server. Khi quá hạn mức, chọn chính sách: tạm ngừng nguồn tạo dữ liệu, giảm tốc, bỏ bản tin không quan trọng hoặc đóng kết nối chậm.
3. Tôn trọng `WriteTimeoutHandler` nhưng không nhầm write timeout với timeout nhận ACK nghiệp vụ. Một lượng nhỏ dữ liệu có thể được ghi vào socket buffer thành công ngay cả khi client ngừng đọc; tình trạng này chỉ lộ ra khi buffer đầy hoặc giao thức thiếu ACK.
4. Theo dõi `pending outbound bytes`, số message chờ, write latency, p95/p99 và thời gian channel ở trạng thái `!isWritable()`. Đặt ngưỡng đóng lâu dài nếu đáp ứng SLA đòi hỏi.
5. Không dùng `Thread.sleep()`, `Future.sync()`, `CompletableFuture.join()` hoặc JDBC chặn trên EventLoop để “đợi client đọc”; việc đó sẽ làm nghẽn cả những channel dùng chung EventLoop.

Trong ví dụ Java, `ReplyHandler` đóng kết nối ngay khi `!isWritable()` vì đây là chính sách từ chối đơn giản, phù hợp cho minh họa. Hệ thống thực có thể duy trì trạng thái quá tải với deadline cho phép hồi phục, nhưng vẫn cần quota cứng để không tích lũy dữ liệu vô hạn.

## 8. Vì sao chỉ tăng timeout hoặc số kết nối không giải quyết được vấn đề?

Giả sử mỗi channel được phép giữ tối đa 16 KiB payload chưa hoàn tất. Với 10.000 channel cùng dở một frame, riêng bộ nhớ payload có thể xấp xỉ 156 MiB (khoảng 164 MB theo đơn vị thập phân), **chưa tính** buffer nội bộ, header, metadata channel, socket, timer và các queue khác. Tăng timeout từ 5 lên 60 giây làm khoảng thời gian tài nguyên bị giữ tăng lên. Tăng `maxConnections` mà không có quota và deadline còn khuếch đại rủi ro.

Một chính sách bảo vệ thực tế cần có nhiều giới hạn độc lập:

- **Per-frame:** tối đa byte và thời gian hoàn tất.
- **Per-channel:** số request đang xử lý, byte chưa giải mã, byte chờ ghi, trạng thái idle và ngân sách tài nguyên.
- **Per-client/per-IP/per-identity:** giới hạn kết nối, tần suất request, concurrency và quota sau xác thực; với proxy/CDN phải xác định nguồn đáng tin cậy trước khi dựa vào header địa chỉ client.
- **Toàn server:** giới hạn socket/file descriptor, heap và direct memory, thread/queue, CPU, pool kết nối database, tỷ lệ lỗi và chính sách shedding.
- **Theo ưu tiên:** có thể dùng các mức deadline khác nhau cho yêu cầu lớn, kết nối di động hoặc giao thức truyền file, nhưng luôn có một mức trần hợp lý.

Không nên xử lý quá tải bằng cách cấp một `EventExecutorGroup` mới cho mỗi channel hoặc tạo thread cho mỗi client. Các tác vụ nghiệp vụ nặng cần executor chung có giới hạn, hàng đợi có ngưỡng, timeout và cơ chế từ chối rõ ràng.

## 9. Tình huống kiểm thử cần chứng minh

| Thử nghiệm | Hành vi mong đợi |
| --- | --- |
| Gửi cả header và payload dưới 5 giây | Decoder phát đúng một frame, trả lời hợp lệ |
| Chia frame thành nhiều TCP packet nhưng tổng dưới 5 giây | Vẫn xử lý đúng; không nhầm TCP packet với frame |
| Gửi 1–2 byte đầu rồi ngừng hẳn | Đóng vì absolute deadline 5 giây, ngay cả khi idle 10 giây chưa tới |
| Gửi mỗi 4 giây một byte | Vẫn đóng quanh deadline 5 giây từ byte đầu; không bị reset |
| Header khai báo payload 16 KiB nhưng không gửi hết | Không giữ channel vô hạn; deadline đóng |
| Khai báo payload lớn hơn 16 KiB | Từ chối sớm bằng lỗi khung quá dài và đóng |
| Gửi nhiều frame hoàn chỉnh trong một lần TCP read | Decoder phát nhiều frame; mỗi frame có vòng đời riêng |
| Đóng socket khi còn frame dở | Hủy timer, giải phóng cumulation, không phát frame thiếu |
| Client không gửi byte nào sau khi connect | First-byte/reader idle chính sách sẽ đóng |
| Client đọc phản hồi quá chậm | Outbound quota/watermark hoặc write deadline kích hoạt theo policy |
| Server cố ý tạm `AUTO_READ` | Kiểm tra có đóng nhầm client hợp lệ hay không |
| Nhiều kết nối chậm đồng thời | Không vượt giới hạn connection/memory; event-loop lag và reject rate trong ngưỡng |

`EmbeddedChannel` rất hữu ích để kiểm thử decoder với byte rời, frame sai chiều dài, frame gộp, và việc đóng khi chưa đủ dữ liệu. Ví dụ khởi tạo:

```java
EmbeddedChannel ch = new EmbeddedChannel(new DeadlineFrameDecoder());

ByteBuf partial = Unpooled.buffer();
partial.writeInt(4);
partial.writeByte('P'); // Còn thiếu 3 byte payload.
ch.writeInbound(partial);

// Chưa đủ frame để đọc:
assert ch.readInbound() == null;
ch.finishAndReleaseAll();
```

Đoạn này là **phác thảo một phép kiểm thử** đặt trong cùng phạm vi truy cập của decoder (ví dụ class test lồng trong lớp chứa decoder) và cần import `EmbeddedChannel`, `Unpooled`. Nó xác minh ghép frame và cleanup, không xác nhận thời hạn 5 giây. `runPendingTasks()` hoặc `runScheduledPendingTasks()` không tự làm đồng hồ trôi đi 5 giây; test deadline phải dùng clock/scheduler có thể điều khiển hoặc bài test tích hợp có timeout hữu hạn. Với nhiều client, dùng test tích hợp/load test để đo memory, pending bytes và event-loop lag.

Khi vận hành, nên có metric rõ nguồn: số partial frame theo channel, tuổi frame chưa hoàn tất, số lỗi frame quá dài, tổng số deadline exceeded, connection mở theo IP/identity, read/write idle, `channel.isWritable()`, pending outbound bytes, number of in-flight requests, thời gian xử lý nghiệp vụ và error budget. Tránh log toàn bộ payload hoặc ghi một stack trace cho từng byte độc hại, vì chính logging có thể trở thành nút nghẽn.

## 10. Các lỗi thiết kế thường gặp

| Cách làm | Vấn đề | Hướng sửa |
| --- | --- | --- |
| Chỉ dùng `IdleStateHandler(10, 0, 0)` | Một byte mỗi vài giây liên tục reset idle | Thêm **absolute per-frame deadline** |
| Chỉ dùng `LengthFieldBasedFrameDecoder` | Frame có kích thước hợp lệ vẫn có thể chờ vô hạn | Theo dõi thời gian từ byte đầu tới frame hoàn chỉnh |
| Reset deadline mỗi lần `channelRead()` | Client nhỏ giọt kéo dài vô hạn | Deadline không đổi trong suốt frame đang ghép |
| Hẹn timer nhưng không hủy lúc frame hoàn tất | Timer cũ đóng nhầm channel hoặc giữ context | Hủy timer trong tất cả đường hoàn tất/đóng |
| Áp timeout request ngay từ connect cho mọi giao thức | Có thể đóng client ở pha TLS/handshake hợp lệ | Chọn mốc bắt đầu theo pha giao thức |
| Coi write future thành công là peer đã nhận | Không phát hiện client không đọc application data | Theo dõi backpressure và ACK nghiệp vụ nếu cần |
| Chỉ giới hạn buffer Netty, để queue riêng tăng | Vẫn có thể hết bộ nhớ | Quota tổng cho tất cả queue ứng dụng |
| Cập nhật trạng thái decoder từ thread ngoài | Race giữa timer, decode và close | Tuần tự hóa trên `ctx.executor()` |
| Chặn EventLoop để chờ tốc độ mạng | Làm mọi channel trên EventLoop chậm theo | Timer bất đồng bộ, giới hạn queue, drop/close |

## 11. Câu hỏi tự đánh giá

1. Vì sao một client gửi mỗi 4 giây một byte có thể vượt qua reader idle 10 giây nhưng không được vượt qua deadline hoàn tất frame 5 giây?
2. `ReadTimeoutHandler` và absolute message deadline khác nhau về mốc bắt đầu và điều kiện reset như thế nào?
3. Tại sao decoder phải đặt giới hạn kích thước **và** deadline? Chỉ một trong hai sẽ để lại rủi ro gì?
4. Thời điểm nào cần hủy `ScheduledFuture` của một frame? Vì sao hủy lúc channel đóng vẫn là cần thiết?
5. `Channel.isWritable() == true` có bảo đảm client đọc đủ dữ liệu không? Cần giới hạn thêm điều gì?
6. Với HTTP chunked hoặc HTTP/2 nhiều stream, nên áp deadline theo connection, theo request, theo stream hay kết hợp? Vì sao?
7. Nếu `AUTO_READ` bị tắt do server quá tải, điều gì cần thay đổi trong chính sách deadline để tránh false positive?

**Ghi nhớ:** Bảo vệ giao thức Netty trước slow client và slow request đòi hỏi giới hạn **byte, thời gian hoàn tất thông điệp, concurrency và dữ liệu outbound**. Idle timeout phát hiện khoảng im lặng; absolute deadline ngăn một frame bị kéo dài bằng byte nhỏ giọt; backpressure và quota ngăn client đọc chậm làm đầy bộ nhớ. Mọi cơ chế cần được triển khai không chặn EventLoop và được kiểm chứng bằng các kịch bản mạng chậm có kiểm soát.
