# Ranh giới trách nhiệm giữa Netty và mã ứng dụng

Khi xây dựng hệ thống client/server bất đồng bộ, **Netty cung cấp bộ máy vận hành I/O và những thành phần xử lý giao thức có thể cấu hình; mã ứng dụng quyết định giao thức, nghiệp vụ, an toàn dữ liệu và cách hệ thống phản ứng với tải hoặc lỗi**. Ranh giới này rất quan trọng: nếu giao phó cả chính sách cho framework, ứng dụng có thể thiếu kiểm tra đầu vào, không kiểm soát hàng đợi hoặc chặn `EventLoop`; nếu tự làm lại toàn bộ phần hạ tầng, mã nguồn sẽ phức tạp và khó bảo trì.

Bài học thuộc chương **Kiến trúc Netty** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Nó liên kết các khái niệm `EventLoop`, `Channel`, `ChannelPipeline`, handler, codec, `ByteBuf`, reference counting, backpressure, TLS và `EmbeddedChannel` để chỉ ra **thành phần nào cung cấp cơ chế** và **bộ phận nào chịu trách nhiệm định nghĩa chính sách**.

## 1. Phân biệt ba lớp trách nhiệm

Có thể chia hệ thống thành ba lớp logic:

1. **Transport và sự kiện I/O:** mở kết nối, đăng ký socket, theo dõi khả năng đọc/ghi, chuyển byte, phát callback, đóng channel, lập lịch tác vụ.
2. **Giao thức ứng dụng:** chia luồng byte thành thông điệp, giải mã trường dữ liệu, kiểm tra phiên bản và giới hạn, phân biệt request/response, ánh xạ lỗi thành thông điệp giao thức.
3. **Nghiệp vụ và vận hành:** xác thực/phân quyền, gọi dịch vụ, truy cập dữ liệu, quyết định timeout, retry, áp dụng quota, giám sát, lưu dấu xử lý và giải phóng các tài nguyên do ứng dụng tạo.

~~~text
                      CLIENT / SERVER NETTY
┌────────────────────────────────────────────────────────┐
│ MÃ ỨNG DỤNG                                            │
│ Giao thức, schema, quyền truy cập, hành vi nghiệp vụ   │
│ Quota, timeout, backpressure policy, xử lý lỗi         │
├────────────────────────────────────────────────────────┤
│ PIPELINE ĐƯỢC CẤU HÌNH BỞI ỨNG DỤNG                   │
│ SslHandler? → Frame Decoder → Codec → Business Handler │
│           ← Frame Encoder ← Codec ← Response          │
├────────────────────────────────────────────────────────┤
│ HẠ TẦNG NETTY                                          │
│ Bootstrap, Channel, EventLoop, futures, buffer, I/O     │
├────────────────────────────────────────────────────────┤
│ HỆ ĐIỀU HÀNH / MẠNG                                    │
│ Socket, TCP/UDP, kernel send/receive buffers            │
└────────────────────────────────────────────────────────┘
~~~

Ranh giới giữa các lớp **không nhất thiết trùng với ranh giới thư viện**. Ví dụ, `LengthFieldBasedFrameDecoder` là handler của Netty, nhưng **ứng dụng** phải quyết định header dài mấy byte và payload tối đa bao nhiêu. `SslHandler` triển khai cơ chế TLS, nhưng **ứng dụng** phải chọn chứng chỉ và chính sách xác thực peer. Một handler do ứng dụng viết vẫn có thể gọi các API Netty để quản lý luồng dữ liệu.

## 2. Ma trận trách nhiệm: Netty làm gì, ứng dụng làm gì?

| Khía cạnh | Netty cung cấp | Mã ứng dụng phải quyết định |
| --- | --- | --- |
| Tạo kết nối | `Bootstrap`, `ServerBootstrap`, `Channel`, transport TCP/UDP | Endpoint, cấu hình cổng, connect timeout, giới hạn kết nối, có retry hay không |
| Reactor và I/O readiness | `EventLoopGroup`, `EventLoop`, đăng ký/điều phối socket | Số nhóm loop phù hợp, không chặn callback, nơi xử lý tác vụ nặng |
| Gửi/nhận | `channelRead`, `write`/`flush`, outbound buffer, `ChannelFuture` | Khi nào gửi, nội dung bản tin, mục đích `flush` và phản hồi nghiệp vụ |
| Phân chia thông điệp | `ByteToMessageDecoder`, `LengthFieldBasedFrameDecoder`, delimiter decoder | Quy tắc framing, byte order, giới hạn frame, xử lý dữ liệu không hợp lệ |
| Codec | Decoder/encoder và pipeline có thứ tự | Schema, định dạng trường, phiên bản protocol, tương thích nâng cấp |
| Bộ đệm | `ByteBuf`, allocator, pooled/direct buffers, reference counting | Ownership khi giữ/chuyển buffer, giới hạn dữ liệu lưu trong bộ nhớ |
| Bất đồng bộ | `ChannelFuture`, `ChannelPromise`, listener và scheduling | Correlation ID, timeout nghiệp vụ, cancellation, retry/idempotency |
| TLS | `SslContext`, `SslHandler` và TLS handshake/event | Cert/trust, hostname verification cho client, mTLS, xác thực người dùng |
| Áp lực ghi | `isWritable()`, write-buffer watermarks, event thay đổi writable | Pause/resume producer, quota, drop/reject, cơ chế phục hồi |
| Đọc theo nhu cầu | `AUTO_READ`, `read()` | Tạm dừng ở đâu, khi nào nhận tiếp, lượng in-flight hợp lý |
| Timeout/idle | `IdleStateHandler`, timeout handler có thể cấu hình | Timeout nào được chấp nhận, heartbeat, xử lý idle và đóng kết nối |
| Vòng đời | `channelActive`, `channelInactive`, `closeFuture()` | Graceful shutdown, drain request, đóng tài nguyên nghiệp vụ |
| Kiểm thử | `EmbeddedChannel`, handler có thể kết hợp độc lập | Kịch bản hợp lệ/sai, test mạng thực, load test, kiểm tra tính đúng đắn |
| Giám sát | Event hook, future và API lấy trạng thái | Chỉ số cần đo, tracing, alert, dữ liệu nào được phép ghi log |

**Cách đọc bảng:** Netty cung cấp API và những mặc định có giới hạn, không tự đáp ứng toàn bộ yêu cầu của một dịch vụ production. Chẳng hạn `IdleStateHandler` có thể **phát sự kiện idle**, nhưng ứng dụng vẫn phải xử lý event nếu muốn gửi heartbeat hay đóng connection.

## 3. Ranh giới ở vòng đời một kết nối

### 3.1. Khởi tạo, đăng ký và kết thúc Channel

Với TCP server, `ServerBootstrap` thiết lập listening channel và dùng các worker `EventLoop` để quản lý các connection được chấp nhận. Netty giúp đăng ký channel với transport, kích hoạt pipeline và phát sự kiện. Mã ứng dụng phải:

- Chọn transport thích hợp (NIO hoặc native transport nếu được hỗ trợ) và giá trị cấu hình socket.
- Khai báo pipeline cho **từng child channel**, ví dụ codec, authentication handler và business handler.
- Đặt giới hạn kết nối và khả năng phục vụ của hệ thống, quản lý cấu hình khi khởi động.
- Xác định cách đóng kết nối khi idle, lỗi giải mã, yêu cầu vi phạm, mất kết nối hoặc server shutdown.

`channelActive()` nghĩa là channel đã active ở góc độ transport, **không mặc nhiên chứng minh** TLS handshake, authentication hay application handshake đã hoàn tất. Nếu giao thức yêu cầu xác thực trước, cần lưu trạng thái phiên và chỉ cho phép request nghiệp vụ sau khi hoàn thành bước đó.

Khi client mất kết nối, Netty phát `channelInactive()` và hoàn thành `closeFuture()`; nhưng ứng dụng phải hủy tác vụ liên quan, loại bỏ connection khỏi registry hoặc subscription, xử lý request còn treo và đóng tài nguyên do mình sở hữu. Netty không biết một user có thể reconnect và cần khôi phục session theo quy tắc nào.

### 3.2. Kết quả I/O không phải kết quả nghiệp vụ

~~~text
Application      Netty Channel          TCP peer        Business service
     |                 |                    |                  |
     | writeAndFlush() |                    |                  |
     |---------------->|                    |                  |
     | ChannelFuture   |                    |                  |
     |<----------------|                    |                  |
     |                 |---- network I/O -->|                  |
     |                 |                    |---- xử lý ------>|
     |                 |                    |<--- response ----|
     |<------------- application response --------------------|
~~~

`ChannelFuture` thành công cho biết **thao tác bất đồng bộ được Netty hoàn tất ở phạm vi của nó**; nó không chứng minh peer đã giải mã, lưu database hoặc thực hiện công việc nghiệp vụ. Nếu hệ thống cần xác nhận “lệnh đã được áp dụng”, **giao thức** phải có ACK/response riêng, thường gồm request ID để đối chiếu.

Tương tự, Netty **không tự retry** lệnh nghiệp vụ khi đường truyền đứt. Retry không có idempotency key có thể khiến một thao tác được thực hiện hai lần, ngay cả khi người gửi không nhận được response lần đầu.

## 4. Ranh giới ở pipeline: framing, codec và nghiệp vụ

TCP chỉ cung cấp **luồng byte liên tục**, do đó ứng dụng cần quy tắc đóng khung. Netty đưa ra decoder có sẵn; ứng dụng phải chọn, đặt đúng vị trí và cấu hình theo **hợp đồng wire protocol** của cả client lẫn server.

Ví dụ quy định một frame:

~~~text
+-----------------------+-----------------------------+
| 4 byte payload length | N byte UTF-8 payload        |
| big-endian            | 0 <= N <= 64 KiB            |
+-----------------------+-----------------------------+

Frame "PING":
00 00 00 04 50 49 4E 47
|-- length --| |-- PING --|
~~~

Tại ranh giới này:

- **Netty:** `LengthFieldBasedFrameDecoder` tích lũy dữ liệu cho đến khi đủ frame, bỏ header nếu được cấu hình, phát ra một `ByteBuf` cho từng payload; `LengthFieldPrepender` thêm header chiều ghi.
- **Ứng dụng:** xác định 4 byte big-endian, length chỉ tính payload, payload giới hạn 64 KiB, encoding UTF-8, danh sách command hợp lệ, phản hồi cho command sai.
- **Netty:** `ChannelPipeline` chuyển tiếp sự kiện qua các handler theo thứ tự.
- **Ứng dụng:** quyết định thứ tự handler, logic nghiệp vụ và việc kiểm tra payload trước khi xử lý.

Một pipeline minh họa:

~~~text
Inbound (đi từ socket về handler):
TCP bytes → [LengthFieldBasedFrameDecoder] → [StringDecoder] → [CommandHandler]

Outbound (đi từ handler về socket):
CommandHandler → [StringEncoder] → [LengthFieldPrepender] → TCP bytes
~~~

Điều đáng chú ý là **outbound chạy ngược** từ `ctx.writeAndFlush()` tại vị trí handler hiện tại về phía đầu pipeline. Khi cấu hình, hãy đặt `LengthFieldPrepender` **trước** `StringEncoder` trong thứ tự `addLast()` để outbound đi qua `StringEncoder` trước, rồi `LengthFieldPrepender` nhận `ByteBuf`.

### 4.1. Cấu hình pipeline cụ thể bằng Netty 4.x

Đoạn sau là initializer cho một kết nối TCP. Có thể dùng nó trong `ServerBootstrap.childHandler(...)` sau khi đã chọn worker group và channel transport:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ProtocolChannelInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int LENGTH_BYTES = 4;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        // Inbound: TCP stream -> byte payload -> String.
        p.addLast("frameDecoder", new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD_BYTES + LENGTH_BYTES,
                0,              // lengthFieldOffset
                LENGTH_BYTES,   // lengthFieldLength
                0,              // lengthAdjustment
                LENGTH_BYTES)); // initialBytesToStrip

        p.addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8));

        // Outbound chạy ngược từ CommandHandler:
        // StringEncoder -> LengthFieldPrepender -> socket.
        p.addLast("lengthEncoder",
                new LengthFieldPrepender(LENGTH_BYTES));
        p.addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8));

        p.addLast("commandHandler", new CommandHandler());
    }
}
~~~

Netty đã cung cấp cơ chế tích lũy byte, frame decoder và encoder. Nhưng **nếu hai đầu kết nối không cùng một quy ước length field**, kết quả vẫn sai dù tất cả handler đều là class của Netty. Ứng dụng cần đặc tả giao thức và test tương thích client/server.

### 4.2. Handler nghiệp vụ chỉ xử lý một thông điệp đã giải mã

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class CommandHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String command) {

        // Đây là chính sách giao thức của ứng dụng.
        String response;
        if ("PING".equals(command)) {
            response = "PONG";
        } else {
            response = "ERR:UNSUPPORTED_COMMAND";
        }

        // Netty thực hiện mã hóa qua pipeline và gửi bất đồng bộ.
        ctx.writeAndFlush(response).addListener(
                (ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        ctx.close();
                    }
                });
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Ứng dụng thật cần log đúng ngữ cảnh, không làm lộ dữ liệu nhạy cảm.
        ctx.close();
    }
}
~~~

Handler không tự tạo `Selector`, không đọc socket trực tiếp, cũng không phải giữ lại các mảnh TCP chưa đủ frame. Tuy vậy, nó **tự quyết định** command nào hợp lệ, phản hồi nào được phép gửi và đóng kết nối như thế nào khi lỗi. Code minh họa xử lý chuỗi nhỏ và không chặn; một ứng dụng thật phải kiểm tra thêm authentication, rate limit, encoding/schema phù hợp và các nghiệp vụ bất đồng bộ.

**Phân tách trách nhiệm tốt** là để handler thuộc tầng giao thức chuyển thành đối tượng request rõ ràng, tầng nghiệp vụ thực hiện use case, rồi handler hoặc codec chuyển kết quả thành response. Đừng để một handler kiêm mọi việc từ đọc socket đến gọi database đồng bộ và giữ session toàn cục.

## 5. Ai sở hữu ByteBuf và chịu trách nhiệm bộ nhớ?

`ByteBuf` là abstraction dữ liệu nhị phân của Netty, hỗ trợ reader/writer indexes, slicing, buffer trực tiếp và pooling khi cấu hình thích hợp. Nhưng vì nhiều kiểu `ByteBuf` sử dụng **reference counting**, lỗi ownership là một trong những ranh giới thường xuyên bị hiểu sai.

| Tình huống | Trách nhiệm cụ thể |
| --- | --- |
| Netty chuyển `ByteBuf` vào `SimpleChannelInboundHandler<ByteBuf>` | Handler mặc định tự release sau `channelRead0()` nếu không chuyển quyền sở hữu ra nơi khác |
| `ChannelInboundHandlerAdapter.channelRead(ctx, msg)` giữ message và không forward | Ứng dụng phải release nếu tự nhận ownership |
| Handler gọi `ctx.fireChannelRead(msg)` | Ownership được chuyển tiếp tới handler kế tiếp; không release cùng message tại chỗ |
| Ứng dụng cần giữ `ByteBuf` sau callback (async) | `retain()` khi cần và `release()` cân bằng, hoặc copy dữ liệu thành dạng có vòng đời độc lập |
| Ứng dụng gửi `ByteBuf` vào `writeAndFlush(buf)` thành công trong việc chuyển ownership | Netty quản lý vòng đời outbound buffer; không tự release ngay sau lời gọi gửi |
| `EmbeddedChannel.readOutbound()` trả về `ByteBuf` | Test nhận ownership của buffer đã lấy, nên release sau khi assert |

Ví dụ khi tự tiêu thụ buffer trong adapter:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ConsumeBytesHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            ByteBuf bytes = (ByteBuf) msg;
            // Xử lý đồng bộ trong callback, không giữ buffer lại.
            inspect(bytes);
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }

    private void inspect(ByteBuf bytes) {
        // Kiểm tra byte loại bản tin ngay tại readerIndex hiện tại.
        if (!bytes.isReadable()) {
            return;
        }
        int messageType = bytes.getUnsignedByte(bytes.readerIndex());
        if (messageType != 1) {
            throw new IllegalArgumentException("Unsupported message type");
        }
    }
}
~~~

Trong đoạn trên, `finally` bảo đảm release ngay cả khi xử lý phát sinh ngoại lệ. Trường hợp cần forward message sang handler sau thì thay việc tiêu thụ bằng `ctx.fireChannelRead(msg)` và **không** release tại handler này. Ứng dụng phải tuân thủ hợp đồng ownership tại từng ranh giới; Netty không thể tự suy ra rằng bạn đang giữ buffer trong một callback tương lai.

Với dữ liệu đã được `StringDecoder` chuyển thành `String` ở ví dụ pipeline trước, handler nghiệp vụ làm việc với Java string và không tự quản lý reference count của `ByteBuf`. Decoder chịu trách nhiệm xử lý buffer đầu vào theo hợp đồng của nó.

## 6. Ranh giới xử lý bất đồng bộ và EventLoop

Một `Channel` được gắn với một `EventLoop` để thực hiện I/O. Các callback handler thông thường chạy tuần tự trên event loop của channel đó, **trừ khi** pipeline được cấu hình executor khác. Điều này giúp giảm nhu cầu khóa cho trạng thái riêng của một connection, nhưng không làm cho mọi trạng thái chia sẻ giữa nhiều connection tự nhiên trở nên thread-safe.

Ví dụ mô hình dispatch:

~~~text
                 EventLoop thread
                        |
             decode + validate nhanh
                        |
                  giao công việc
                        v
              business executor
                  |          |
              database     CPU task
                  |          |
                  +-----+----+
                        |
                 hoàn tất bất đồng bộ
                        |
                  EventLoop.execute()
                        |
              kiểm tra Channel còn active
                        |
                 writeAndFlush()
~~~

Netty giúp **lập lịch và trả kết quả bất đồng bộ của transport**, nhưng ứng dụng phải thiết kế:

- **Tác vụ nặng:** không chạy truy vấn JDBC đồng bộ, gọi HTTP blocking, `Thread.sleep()` hoặc `Future.sync()` trong `channelRead()`. Dùng API bất đồng bộ hoặc executor có giới hạn phù hợp.
- **Giới hạn concurrency:** số request in-flight và hàng đợi worker có hạn; nếu không, chuyển công việc khỏi EventLoop chỉ dời điểm nghẽn sang nơi khác.
- **Thứ tự response:** request A đến trước B nhưng công việc bất đồng bộ của B xong trước A; Netty không tự đảm bảo response giữ thứ tự nghiệp vụ. Cần correlation ID hoặc hàng đợi thứ tự nếu protocol yêu cầu.
- **Trạng thái phiên:** theo dõi request đang chạy, timeout/cancellation; khi channel đóng, không gửi response vào connection đã mất.
- **Sự cố:** xử lý từ chối đưa tác vụ vào executor và mọi exceptional completion, tránh để lỗi bị bỏ qua.

Dùng `ctx.executor().execute(...)` có thể đưa thao tác cập nhật trạng thái channel về EventLoop nếu callback hoàn tất trên thread khác. Tuy vậy, application vẫn phải cân nhắc lượng tác vụ được xếp hàng và tránh chiếm EventLoop quá lâu.

## 7. Backpressure và giới hạn tài nguyên: cơ chế khác chính sách

Netty có các tín hiệu hỗ trợ kiểm soát lưu lượng, nhưng **không tự biết** khi nào cần từ chối yêu cầu theo SLA hay khả năng xử lý nghiệp vụ của bạn.

| Tín hiệu / công cụ | Netty xử lý | Ứng dụng phải làm |
| --- | --- | --- |
| `Channel.isWritable()` | Báo trạng thái writable liên quan đến watermark outbound buffer và các điều kiện nội bộ | Quyết định ngừng/tái khởi động producer khi không writable |
| `WriteBufferWaterMark` | Phát trạng thái thay đổi khi byte pending vượt qua các ngưỡng cấu hình | Chọn ngưỡng, giới hạn hàng đợi upstream và phản ứng khi không writable |
| `channelWritabilityChanged()` | Phát event khi thay đổi trạng thái writable | Đặt chính sách pause/resume, giảm tốc, ngắt request nếu cần |
| `AUTO_READ` / `ChannelConfig.setAutoRead(false)` | Điều khiển việc Netty chủ động đọc thêm từ channel | Thiết kế thời điểm `read()` hoặc bật auto-read lại, tránh deadlock giao thức |
| Frame decoder có giới hạn | Báo lỗi hoặc từ chối frame quá dài | Cấu hình max frame và chính sách lỗi phù hợp |
| `IdleStateHandler` | Phát idle event theo thời gian cài đặt | Quyết định heartbeat, hủy request hoặc đóng kết nối |
| `SslHandler` | Thực hiện cơ chế TLS được cấu hình | Chọn trust/identity, kiểm soát handshake, chính sách từ chối |

Một writable transition không có nghĩa bên nhận **đã xử lý xong** message; chỉ cho biết Netty cho phép hoặc hạn chế việc xếp thêm dữ liệu outbound theo cơ chế của nó. `AUTO_READ = false` không đồng nghĩa kernel đã ngừng nhận toàn bộ byte trên mạng; buffer hệ điều hành và lượng dữ liệu đang bay vẫn có thể tồn tại.

Ví dụ phản ứng tối thiểu với backpressure:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (ctx.channel().isWritable()) {
        // Ứng dụng có thể tiếp tục producer theo hạn mức đã định.
        resumeProducer(ctx.channel());
    } else {
        // Ứng dụng phải ngừng hoặc giảm việc sinh outbound message.
        pauseProducer(ctx.channel());
    }

    super.channelWritabilityChanged(ctx);
}
~~~

`pauseProducer` và `resumeProducer` là **hàm ứng dụng cần triển khai**. Không có lời gọi Netty nào trong ví dụ tự dừng được message producer nằm trong Kafka consumer, database cursor hay hệ thống queue riêng. Thêm buffer ở tầng ứng dụng cần được tính vào budget bộ nhớ, tránh dồn vô hạn.

## 8. TLS, xác thực và an toàn giao thức

Sử dụng Netty không tự động bật mã hóa. Muốn chạy TLS, ứng dụng phải tạo `SslContext`, thêm `SslHandler` vào pipeline đúng chỗ, cấu hình key/trust và theo dõi kết quả handshake. Với giao thức tùy biến trên TCP, cấu trúc thường là:

~~~text
Inbound: socket bytes -> SslHandler -> frame decoder -> codec -> auth -> handler
Outbound: handler -> codec -> frame encoder -> SslHandler -> socket bytes
~~~

`SslHandler` nhận và tạo dữ liệu TLS, nhưng application chịu trách nhiệm **tin tưởng certificate nào**, có cần mTLS hay không, có xác minh tên host ở client hay không, và danh tính TLS có tương ứng với quyền người dùng/thiết bị không. TLS chỉ bảo vệ đường truyền; payload bên trong vẫn cần kiểm tra schema, giới hạn kích thước và quyền thực thi.

Bảo mật cũng không dừng ở TLS. Ứng dụng cần quy định cách xử lý:

- Header length giả mạo, frame vượt giới hạn hoặc input bất thường.
- Client gửi chậm kéo dài, giữ connection idle hoặc cố tình tạo quá nhiều kết nối.
- Request chưa xác thực, lệnh vượt quyền, payload chứa dữ liệu nhạy cảm.
- Log có password/token/PII, lỗi gây lộ thông tin nội bộ hoặc spam log.

Netty cung cấp các handler/callback cần thiết để xây cơ chế phòng thủ, nhưng **không hiểu mô hình tin cậy của dịch vụ**.

## 9. Kiểm thử trách nhiệm bằng EmbeddedChannel

Một cách tốt để xác định ranh giới là kiểm thử **từng hợp đồng** thay vì chỉ test socket hoạt động. Với `EmbeddedChannel`, đưa các mảnh TCP vào pipeline đã định nghĩa rồi xác nhận response trên dây, kể cả khi frame bị tách qua nhiều lượt đọc.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CommandProtocolTest {
    @Test
    void tachFrameBiChiaNhoVaTraLoiDungWireFormat() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        64 * 1024 + 4, 0, 4, 0, 4),
                new StringDecoder(StandardCharsets.UTF_8),
                new LengthFieldPrepender(4),
                new StringEncoder(StandardCharsets.UTF_8),
                new CommandHandler());

        try {
            // Frame PING = 00 00 00 04 50 49 4E 47
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0}));
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 4, 'P'}));

            assertNull(channel.readOutbound()); // Chưa đủ frame.

            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {'I', 'N', 'G'}));

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(4, response.readInt());
                assertEquals("PONG",
                        response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test kiểm tra **hai hợp đồng đồng thời**: Netty decoder không phát payload khi chưa đủ byte, và handler ứng dụng trả đúng command rồi đi qua các outbound encoder. Nó **không chứng minh** đường truyền thật, socket options, TLS handshake hay tải nhiều kết nối đều đúng. Những phần đó cần integration test với client/server thật, fault injection, kiểm thử hiệu năng và quan sát tài nguyên.

Các test nên được thiết kế theo trách nhiệm:

| Nhóm test | Mục đích |
| --- | --- |
| Unit test nghiệp vụ thuần | Command, permission, rule, idempotency và validation |
| `EmbeddedChannel` | Framing, codec, pipeline order, ownership, event và response |
| Integration test socket thật | Bind/connect, disconnect, TCP half-close, timeout, TLS, transport |
| Load/soak test | Độ trễ, throughput, memory/direct memory, event-loop blocking, backpressure |
| Failure test | Frame quá lớn, payload sai, peer nhận chậm, ghi thất bại, shutdown giữa chừng |

## 10. Tình huống thiết kế: server điều khiển thiết bị

Một dịch vụ nhận trạng thái từ 10.000 thiết bị IoT qua TCP. Mỗi thông điệp có length-prefix 4 byte, tối đa 32 KiB; thiết bị cần xác thực và ghi sự kiện bất đồng bộ vào hệ thống lưu trữ.

**Những thành phần có thể giao cho Netty:** `ServerBootstrap` tạo và quản lý socket, worker `EventLoop` đọc/ghi không chặn, `LengthFieldBasedFrameDecoder` tách frame, codec tạo đối tượng, `ChannelFuture` báo kết quả ghi, event writable hỗ trợ phản ứng với outbound congestion.

**Những việc ứng dụng phải thiết kế:** phân biệt thiết bị bằng danh tính xác thực, giới hạn số kết nối và request in-flight, xử lý schema/version, quy định ACK chỉ được gửi khi nào, giao việc lưu trữ sang executor/API async có giới hạn, ngừng tiếp nhận khi dịch vụ lưu trữ chậm, timeout và dọn trạng thái thiết bị khi `channelInactive`.

Một kịch bản lỗi điển hình: Netty báo `writeAndFlush(ACK)` thành công, nhưng database ghi sự kiện thất bại. Nếu ứng dụng gửi ACK trước khi có kết quả lưu trữ mà giao thức quy định “ACK nghĩa là đã ghi bền vững”, đây là **lỗi logic ứng dụng**, không phải lỗi của Netty. Cần đặt rõ thời điểm ACK, quy tắc retry và idempotency.

### Câu hỏi tự kiểm tra

1. **Netty có bảo đảm một `channelRead` bằng một message TCP không?** Không. TCP là luồng byte; cần framing hợp lệ và giới hạn frame.
2. **Có phải `ChannelFuture.isSuccess()` chứng minh peer đã xử lý nghiệp vụ?** Không. Phải có ACK/response ở tầng ứng dụng nếu cần xác nhận.
3. **Thêm `SslHandler` đã đủ xác thực user chưa?** Không. Nó cung cấp TLS; ứng dụng vẫn phải định nghĩa identity, trust và authorization.
4. **Tại sao không để JDBC đồng bộ chạy trong `channelRead0`?** Vì handler có thể chặn `EventLoop` đang phục vụ nhiều connection.
5. **Ai giải phóng một `ByteBuf` mà handler tự giữ lại để xử lý async?** Ứng dụng, theo hợp đồng reference counting và ownership.
6. **Khi `isWritable()` chuyển thành false, Netty có tự dừng producer nghiệp vụ không?** Không. Ứng dụng phải điều phối pause/resume hoặc hạn chế thêm message.

**Ghi nhớ:** Netty cung cấp **cơ chế I/O, vòng đời channel, luồng sự kiện, pipeline, buffer, codec và API bất đồng bộ**. Mã ứng dụng chịu trách nhiệm về **hợp đồng giao thức, chính sách dữ liệu, an toàn, nghiệp vụ, tải, timeout, retry và tính đúng đắn đầu-cuối**. Khi thiết kế handler, hãy hỏi rõ *ai sở hữu dữ liệu, ai quyết định hành vi và sự kiện nào thực sự xác nhận thành công*.
