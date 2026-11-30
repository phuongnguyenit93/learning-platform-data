# Batching, flush và số lần gọi hệ thống trong Netty

## 1. Bài toán hiệu năng

Một server Netty nhận nhiều frame TCP nhỏ và trả response cho từng frame. Nếu handler gọi `writeAndFlush()` sau mỗi response, ứng dụng có thể tạo hàng nghìn yêu cầu flush mỗi giây. Với những message vài chục byte, chi phí xử lý pipeline, quản lý bộ đệm và thử ghi xuống socket đôi khi chiếm tỷ trọng lớn hơn chi phí payload. Giải pháp **batching** cho phép gom nhiều lần `write()` trước khi `flush()` để giảm overhead, song phải kiểm soát độ trễ, bộ nhớ và backpressure.

Đây là chủ đề **Hiệu năng** trong module `RUNTIME_NETWORK_ENGINE_NETTY`: lập trình client/server mạng bất đồng bộ với Netty, sử dụng `EventLoop`, `Channel`, pipeline handler, codec, `ByteBuf`, transport TCP/UDP, backpressure và kiểm thử `EmbeddedChannel`. Kiến thức này hữu ích khi xây dựng gateway, hệ thống push message, broker, telemetry collector và dịch vụ RPC.

Mục tiêu của bài học:

- Phân biệt `write`, `flush`, `writeAndFlush` và thời điểm `ChannelFuture` hoàn thành.
- Hiểu tại sao batching *có thể* giảm syscall, nhưng không đồng nghĩa một flush là một syscall hay một TCP packet.
- Chọn giới hạn batch theo số message, số byte và thời gian tối đa, đồng thời giữ latency trong SLA.
- Tạo handler flush tự động theo ngưỡng và timeout, bảo đảm không giữ mãi message chưa gửi.
- Kiểm thử hành vi bằng `EmbeddedChannel` và đo hiệu năng thực tế trên transport mục tiêu.

## 2. Write, flush và outbound buffer

| Thao tác | Điều Netty thực hiện | Điều cần nhớ |
| --- | --- | --- |
| `ctx.write(msg)` | Chuyển `msg` qua outbound pipeline và xếp dữ liệu chờ được flush | Chưa yêu cầu Netty đẩy ngay ra transport |
| `ctx.flush()` | Đánh dấu dữ liệu chờ là flushable và yêu cầu transport thử ghi | Có thể không sinh syscall hoặc sinh nhiều syscall tùy điều kiện |
| `ctx.writeAndFlush(msg)` | Kết hợp hai bước trên | Đơn giản với phản hồi cần gửi ngay; gọi quá nhiều có thể tăng overhead |

Trong Netty, các outbound handler được gọi theo chiều về phía đầu pipeline. `ctx.write(msg)` bắt đầu tại context hiện tại, còn `channel.write(msg)` bắt đầu từ cuối pipeline. Nếu có encoder hoặc `SslHandler`, vị trí handler có thể thay đổi điều gì được batch và khi nào nó được chuyển đổi sang byte.

~~~text
Ứng dụng / business handler
       | write(A), write(B), write(C)
       v
Outbound handlers / encoder
       |
       v
ChannelOutboundBuffer
   unflushed entries
       |   flush()
       v
   flushed entries
       |   Netty thử write / writev / send...
       v
Kernel socket send buffer -> đường truyền -> peer
~~~

Một lần `flush()` không đồng nghĩa bytes đã đến ứng dụng đầu nhận. Khi `ChannelFuture` của một lệnh ghi thành công, đó là kết quả thao tác outbound mà Netty thực hiện; ứng dụng phía đối diện có thể vẫn chưa nhận hoặc chưa xử lý dữ liệu. Nếu cần bảo đảm xử lý nghiệp vụ, giao thức phải có phản hồi ACK riêng hoặc cơ chế xác nhận tương đương.

**TCP là luồng byte, không có biên giới message.** Gọi `write(A)` và `write(B)` rồi một `flush` không khiến phía nhận luôn đọc được hai frame riêng. Có thể đọc một lần ra AB, hoặc A/B bị chia thành nhiều lần đọc. Dùng codec như `LengthFieldPrepender` và `LengthFieldBasedFrameDecoder` để xác định ranh giới frame. Với UDP, mỗi `DatagramPacket` vẫn là một datagram riêng; flush nhiều datagram không có nghĩa các datagram tự nhập thành một.

## 3. Quan hệ giữa batching và số syscall

Một lượt ghi dữ liệu có thể tốn chi phí đi qua outbound pipeline, tạo hoặc xử lý task trên `EventLoop`, kiểm tra socket, copy dữ liệu, cập nhật kernel buffer và thực hiện syscall. Netty có thể tận dụng **gathering write** để gửi nhiều buffer qua một syscall như `writev` trên một số transport; số buffer và byte thực ghi vẫn chịu giới hạn hệ điều hành, kích thước send buffer và khả năng peer nhận dữ liệu.

Do đó, **số lần `flush` không bằng số syscall**:

- Một flush có thể gửi nhiều buffer trong một syscall.
- Một flush có thể cần nhiều syscall khi dữ liệu lớn hoặc socket chỉ ghi một phần.
- Một flush có thể chưa ghi được byte nào nếu socket đang nghẽn.
- Netty có thể gộp một số thao tác khi chạy chung vòng EventLoop; TLS và codec còn thay đổi kích thước/nhóm buffer.

Ví dụ tính toán với một kết nối phát đều 10.000 message/giây, mỗi message 100 byte:

| Chiến lược | Yêu cầu flush ước tính/giây | Đổi lại |
| --- | ---: | --- |
| `writeAndFlush` mỗi message | 10.000 | Không chủ động chờ gom batch |
| Flush khi đủ 20 message | 500 | Message đầu phải chờ khoảng 2 ms nếu tốc độ phát đều |
| Flush khi đủ 20 message **hoặc** sau 5 ms | Khoảng 500 trong giả định trên | Có deadline cho các giai đoạn lưu lượng thưa |

Các số 10.000/500 ở trên là **ước lượng lời gọi flush**, không phải kết quả syscall hay packet thực tế. Nếu tốc độ giảm còn 100 message/giây, batch 20 message có thể khiến message đầu chờ gần 200 ms. Vì vậy một giới hạn thời gian thường quan trọng không kém giới hạn số lượng.

Batching có thể tăng throughput và giảm CPU nhưng cũng kéo dài thời gian giữ `ByteBuf` trong outbound buffer, làm tăng latency p95/p99 và nguy cơ hàng đợi lớn nếu producer ghi nhanh hơn network.

## 4. Cách đơn giản: flush sau một vòng đọc

Trong một dịch vụ TCP echo, ta có thể ghi response cho mỗi frame được nhận nhưng chỉ flush khi Netty kết thúc vòng đọc inbound (`channelReadComplete`):

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class FlushOnReadCompleteEcho
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Chuyển quyền sở hữu message sang outbound write.
        ctx.write(msg);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        ctx.flush();
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

Netty có thể gọi `channelRead` nhiều lần trước một lần `channelReadComplete`. Nếu nhận được N message trong cùng vòng đọc, đoạn mã trên tạo N lần `write` và một lần `flush`. Khi chuyển một `ByteBuf` inbound sang outbound bằng `ctx.write(msg)`, không `release` lại buffer ngay trong handler; trách nhiệm quản lý reference count chuyển cho outbound pipeline.

`channelReadComplete` là ranh giới của một vòng đọc, **không** nhất thiết là ranh giới yêu cầu nghiệp vụ. Cách này thích hợp để minh họa và tối ưu echo, nhưng không xử lý được trường hợp server chủ động push dữ liệu khi không có inbound read. Với HTTP, phải bảo đảm xử lý đúng request/response và codec; không áp dụng echo thô cho message HTTP.

## 5. Handler batching theo số lượng, deadline và yêu cầu flush

Khi ứng dụng gửi dữ liệu liên tục mà không có `channelReadComplete`, một outbound handler có thể quyết định lúc flush. Bản triển khai minh họa dưới đây dùng **một instance cho mỗi Channel**, lưu trạng thái trên `EventLoop` của channel đó và flush khi:

1. Đã có `maxMessages` lần ghi chưa flush.
2. Đã qua `maxDelayMillis` kể từ message đầu tiên của batch.
3. `Channel.isWritable()` trả về false, để đẩy dữ liệu chờ xuống transport và đồng thời yêu cầu producer xử lý backpressure.
4. Một handler hoặc caller khác gọi `flush()` tường minh.

Ví dụ Netty 4.1.x với Java 17:

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class BatchingFlushHandler extends ChannelDuplexHandler {

    private final int maxMessages;
    private final long maxDelayMillis;
    private int pendingMessages;
    private ScheduledFuture<?> flushTask;

    public BatchingFlushHandler(int maxMessages, long maxDelayMillis) {
        if (maxMessages < 1 || maxDelayMillis < 1) {
            throw new IllegalArgumentException("limits must be positive");
        }
        this.maxMessages = maxMessages;
        this.maxDelayMillis = maxDelayMillis;
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        // Giữ promise của caller; pipeline nhận quyền sở hữu msg.
        ctx.write(msg, promise);
        pendingMessages++;

        if (pendingMessages >= maxMessages || !ctx.channel().isWritable()) {
            flushNow(ctx);
        } else if (flushTask == null) {
            // Deadline bắt đầu khi batch nhận message đầu tiên.
            flushTask = ctx.executor().schedule(() -> {
                flushTask = null;
                if (pendingMessages > 0 && ctx.channel().isActive()) {
                    flushNow(ctx);
                }
            }, maxDelayMillis, TimeUnit.MILLISECONDS);
        }
    }

    @Override
    public void flush(ChannelHandlerContext ctx) throws Exception {
        // Yêu cầu flush tường minh luôn được đáp ứng.
        flushNow(ctx);
    }

    private void flushNow(ChannelHandlerContext ctx) {
        cancelTimer();
        pendingMessages = 0;
        ctx.flush();
    }

    private void cancelTimer() {
        ScheduledFuture<?> old = flushTask;
        flushTask = null;
        if (old != null) {
            old.cancel(false);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cancelTimer();
        pendingMessages = 0;
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        // Nếu gỡ handler lúc channel còn active, flush nốt phần chờ.
        if (pendingMessages > 0 && ctx.channel().isActive()) {
            flushNow(ctx);
        } else {
            cancelTimer();
            pendingMessages = 0;
        }
        super.handlerRemoved(ctx);
    }
}
~~~

Trong pipeline TCP có length prefix, có thể đặt handler ngay trước business handler theo chiều inbound:

~~~java
// Trích đoạn trong ChannelInitializer<SocketChannel>.initChannel:
ch.pipeline()
    .addLast("frameDecoder",
        new io.netty.handler.codec.LengthFieldBasedFrameDecoder(
            64 * 1024, 0, 4, 0, 4))
    .addLast("frameEncoder",
        new io.netty.handler.codec.LengthFieldPrepender(4))
    .addLast("batchFlush", new BatchingFlushHandler(32, 2))
    .addLast("business", new BusinessHandler());
~~~

`BusinessHandler` là handler nghiệp vụ do ứng dụng định nghĩa. Khi nó gọi `ctx.write(response)`, sự kiện outbound đi ngược qua `batchFlush` rồi tới `frameEncoder`. Handler ở trên đếm message **trước khi encoder chuyển thành byte**; nếu muốn giới hạn chính xác tổng byte outbound, cần tính trên đối tượng đã mã hóa hoặc có cơ chế dự toán frame riêng. Khi business handler gọi `ctx.writeAndFlush(response)` thì `flush()` tường minh sẽ đi qua batching handler ngay, vì vậy dữ liệu **không tiếp tục bị trì hoãn**.

`ctx.executor().schedule(...)` chỉ là lập lịch trên EventLoop. Task có thể chạy trễ nếu EventLoop quá tải hoặc bị blocking; `maxDelayMillis` là thời gian chờ mục tiêu, không phải đảm bảo thời gian thực. Không dùng `Thread.sleep()` để gom message trên EventLoop. Mỗi channel phải có handler riêng vì `pendingMessages` và `flushTask` là trạng thái riêng của kết nối; không đánh dấu handler này `@Sharable`.

Handler không lưu danh sách `ByteBuf` riêng mà chuyển `msg` xuống pipeline qua `ctx.write`; không được tự `release()` lần nữa. Nếu socket đóng trước khi ghi xong, pending promises có thể bị fail. Trong ứng dụng production, cần thêm giới hạn **số byte đang chờ**, kích thước frame tối đa, thời hạn nghiệp vụ và cơ chế dừng producer. Chỉ đếm số message không đủ an toàn nếu mỗi message có thể rất lớn.

## 6. Batching phải phối hợp với backpressure

Gom batch không giải quyết được vấn đề producer ghi nhanh hơn socket có thể gửi. `Channel.isWritable()` thể hiện trạng thái writability dựa vào dung lượng dữ liệu outbound đang chờ và watermarks. Khi writable chuyển thành false, producer nên giảm hoặc tạm dừng gửi; tiếp tục tạo thêm hàng triệu message sẽ khiến bộ nhớ phình to dù handler có flush bao nhiêu lần.

Ví dụ đặt watermark ở `ServerBootstrap`:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
~~~

Giá trị thứ nhất là **low watermark**, thứ hai là **high watermark**. Có thể theo dõi `channelWritabilityChanged` để thông báo cho producer dừng khi `!channel.isWritable()` và tiếp tục khi writable trở lại; tùy mô hình, điều chỉnh `AUTO_READ` để giảm lượng inbound đang tạo response. Cần hiểu rằng buffer outbound ở mức cao không phải một giới hạn cứng về bộ nhớ; ứng dụng vẫn phải tự giới hạn lượng công việc đang chờ, các queue bên ngoài Netty và lượng dữ liệu chưa được xử lý.

Những dữ liệu có yêu cầu latency chặt như heartbeat, thông báo lỗi, response RPC khẩn hoặc bản tin cuối cùng của một transaction nên được flush ngay hoặc chạy qua cơ chế ưu tiên. Khi gửi rồi đóng kết nối, hãy đóng sau khi thao tác `writeAndFlush()` hoàn tất:

~~~java
import io.netty.channel.ChannelFutureListener;

// response đã được ứng dụng tạo và chuyển quyền sở hữu cho outbound:
ctx.writeAndFlush(response)
   .addListener(ChannelFutureListener.CLOSE);
~~~

Không đóng channel trước khi flush phần cuối của dữ liệu. Tuy nhiên, một `ChannelFuture` thành công không có nghĩa peer đã giải mã hay xử lý message; muốn xác nhận nghiệp vụ cần ACK ở cấp giao thức, retry/idempotency hoặc tín hiệu ứng dụng.

## 7. Batching, Nagle, TCP_NODELAY, TLS và UDP

| Cơ chế | Tầng | Tác dụng | Giới hạn |
| --- | --- | --- | --- |
| Netty `write/flush` batching | Ứng dụng/pipeline | Gom thao tác outbound và kiểm soát thời điểm thử ghi | Không quyết định chính xác syscall hay TCP packet |
| TCP Nagle | TCP stack | Có thể trì hoãn một số gói nhỏ khi còn dữ liệu chưa ACK | Không thay thế deadline ứng dụng |
| `TCP_NODELAY=true` | Socket TCP | Tắt Nagle để giảm một nguồn trì hoãn gói nhỏ | Không khiến mỗi `write` thành một packet |
| Gathering write (`writev` khi có hỗ trợ) | Transport/syscall | Có thể gửi nhiều buffer trong một syscall | Có giới hạn iovec, byte, socket và partial write |
| `SslHandler` / TLS record | TLS | Mã hóa, đóng khung trước khi ghi ra socket | Không giữ quan hệ 1–1 giữa write, flush và TLS record |

Một ứng dụng latency thấp có thể bật `TCP_NODELAY`, nhưng batching vẫn có ý nghĩa để giảm overhead ngay cả khi Nagle bị vô hiệu hóa. Ngược lại, bật Nagle không thay thế được việc giới hạn độ trễ theo deadline của ứng dụng.

Với TCP, kích thước send buffer, độ nghẽn mạng và cách Netty vận hành trên NIO/epoll/kqueue ảnh hưởng kết quả. Với TLS, một batch Java không nhất thiết tương đương một TLS record; cần đo cấu hình thật. Với UDP, mỗi `DatagramPacket` vẫn giữ ranh giới datagram, đồng thời phải chú ý MTU và nguy cơ fragmentation; không giả định flush nhiều datagram sẽ gộp chúng thành một datagram duy nhất.

## 8. Kiểm thử hành vi với EmbeddedChannel

`EmbeddedChannel` mô phỏng đường đi của Netty pipeline và cho phép lấy các message outbound mà không cần mở socket thật. Bài kiểm thử sau xác minh hai trường hợp: các message chờ cho đến `flush` tường minh và handler tự flush khi đủ ba message.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BatchingFlushHandlerTest {

    private static ByteBuf bytes(String data) {
        return Unpooled.copiedBuffer(data, StandardCharsets.UTF_8);
    }

    @Test
    void explicitFlushSendsPendingMessages() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BatchingFlushHandler(3, 1000));
        try {
            ChannelFuture first = channel.write(bytes("A"));
            ChannelFuture second = channel.write(bytes("B"));

            assertFalse(first.isDone());
            assertFalse(second.isDone());
            assertNull(channel.readOutbound());

            channel.flush();

            assertTrue(first.isSuccess());
            assertTrue(second.isSuccess());
            ByteBuf a = channel.readOutbound();
            ByteBuf b = channel.readOutbound();
            assertNotNull(a);
            assertNotNull(b);
            try {
                assertEquals("A", a.toString(StandardCharsets.UTF_8));
                assertEquals("B", b.toString(StandardCharsets.UTF_8));
            } finally {
                a.release();
                b.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void thresholdFlushesWithoutCallerFlush() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BatchingFlushHandler(3, 1000));
        try {
            channel.write(bytes("1"));
            channel.write(bytes("2"));
            assertNull(channel.readOutbound());

            channel.write(bytes("3"));  // Đủ 3 -> tự flush.

            for (String expected : new String[]{"1", "2", "3"}) {
                ByteBuf outbound = channel.readOutbound();
                assertNotNull(outbound);
                try {
                    assertEquals(expected,
                        outbound.toString(StandardCharsets.UTF_8));
                } finally {
                    outbound.release();
                }
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Để kiểm tra timeout, dùng API điều khiển thời gian/scheduled tasks được phiên bản `EmbeddedChannel` hỗ trợ hoặc một bài kiểm thử tích hợp với thời gian được kiểm soát. Tránh dùng `Thread.sleep()` rồi khẳng định scheduler luôn chạy chính xác đến từng mili giây. Nên bổ sung tình huống đóng channel khi còn message chờ, gỡ handler lúc còn pending, write failure và callback hoàn tất khác thứ tự.

`EmbeddedChannel` giúp xác nhận hành vi batching và thứ tự message trong pipeline, **không** mô phỏng đầy đủ kernel socket buffer, TCP packetization, TLS record, syscall thật hay độ nghẽn mạng. Muốn xác minh lợi ích hiệu năng cần đo trên transport thực.

## 9. Đo lường hiệu năng và chọn tham số

Tạo một baseline với cùng phần cứng, JVM, phiên bản Netty, transport, số kết nối, kích thước message, cấu hình TLS, `TCP_NODELAY`, workload và tổng thời gian đo. Chạy warm-up trước khi lấy số liệu, thay một biến mỗi lần và lặp lại phép đo để tránh ngộ nhận do nhiễu. Không bật debug log cho mọi message trong vòng đo vì logging có thể chiếm phần lớn CPU.

| Chỉ số | Mục đích |
| --- | --- |
| Throughput (message/s, byte/s), CPU/EventLoop | Xác định batching có giúp tăng tải hoặc giảm CPU không |
| p50, p95, p99 end-to-end latency | Kiểm tra chi phí chờ batch có vượt SLA không |
| Thời gian từ `write` đến write completion, thời gian chờ flush | Tách latency do batching khỏi latency network/peer |
| Số flush/s, số syscall `write`/`writev`/`sendmsg`/s, byte/syscall | Kiểm chứng giả thuyết giảm overhead I/O |
| Pending outbound bytes, `isWritable`, direct memory | Phát hiện hàng đợi, mất cân bằng producer/consumer và nguy cơ OOM |
| Write errors, disconnect, event-loop lag | Xem cải thiện throughput có làm hệ thống kém ổn định không |

Có thể dùng JFR hoặc async-profiler để phân tích CPU, allocation và thời gian EventLoop; dùng load generator độc lập cho latency; dùng eBPF hoặc công cụ truy syscall trên Linux trong phòng thử nghiệm. Tracing syscall cũng tạo overhead, nên không suy diễn từ một lần đo. Số syscall phụ thuộc hệ điều hành và loại Netty transport (NIO, epoll, kqueue và các biến thể khác).

Ma trận thử nghiệm ban đầu:

| Loại workload | Cấu hình để bắt đầu thử | Theo dõi sát |
| --- | --- | --- |
| RPC latency thấp | `writeAndFlush` hoặc batch với deadline rất ngắn | p99, timeout, SLA |
| Stream nhiều message nhỏ | `maxMessages=16–64`, deadline 1–5 ms | Throughput, CPU, pending bytes, p95/p99 |
| Message lớn hoặc biến thiên mạnh | Thêm byte cap và frame cap bên cạnh message cap | Direct memory, partial write, writability |
| Traffic thất thường, dễ idle | Flush theo deadline tính từ message đầu tiên | Message bị kẹt trong outbound buffer |
| Socket nghẽn | Tạm dừng hoặc giảm producer | Hàng đợi, memory, thời gian unwritable |

Đây là **giá trị tham khảo để thử**, không phải thông số tối ưu cố định. Ví dụ một batch 32 message có thể nhỏ khi mỗi message 40 byte nhưng rất lớn khi mỗi message 1 MiB. Khi yêu cầu latency chặt, deadline và chính sách flush ưu tiên quan trọng hơn giảm số lần flush tối đa.

## 10. Các lỗi vận hành hay gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Server gọi `write` nhưng client không nhận được response | Thiếu flush hoặc chưa đạt ngưỡng message | Đảm bảo luôn có deadline, flush cuối transaction và test bằng `EmbeddedChannel` |
| Throughput tăng, p99 tăng mạnh | Batch quá lớn hoặc flush timer quá dài | Giảm batch/deadline, ưu tiên flush response quan trọng |
| Direct memory tăng liên tục | Producer gửi nhanh hơn transport; thiếu giới hạn byte/queue | Giới hạn input, giảm producer khi unwritable, theo dõi pending bytes |
| Số syscall không giảm đúng tỉ lệ flush | Netty hoặc kernel đã coalesce, TLS, partial write | Đo syscall thực và xét loại transport |
| `IllegalReferenceCountException` | `ByteBuf` được release quá sớm hoặc nhiều lần | Làm rõ ownership khi `write`, ghi chú đường lỗi và callback |
| Đã flush nhưng peer vẫn chưa xử lý | Kernel/network còn dữ liệu, hoặc chưa đủ frame | Kiểm tra decoder, future, timeout và ACK nghiệp vụ |
| Timer thường chạy trễ | EventLoop bị blocking hoặc quá tải | Profile handlers, tránh blocking I/O, tăng năng lực xử lý hoặc giảm tải |
| Đóng channel làm mất bản tin cuối | Gọi `close` khi message còn unflushed | Dùng `writeAndFlush(...).addListener(CLOSE)` và xử lý failure |

Cần nhớ rằng đôi khi **không batching** mới là lựa chọn phù hợp, chẳng hạn mỗi connection chỉ gửi một message nhỏ và phản hồi phải được chuyển ngay. Tối ưu nên xuất phát từ profiler, kết quả tải và yêu cầu nghiệp vụ.

## 11. Bài tập thực hành

1. Tạo server TCP có `LengthFieldBasedFrameDecoder` và echo handler mục 4. Gửi liên tục 1.000 frame nhỏ trong một connection; đếm số lần gọi flush khi sử dụng `writeAndFlush` từng frame và khi flush tại `channelReadComplete`.
2. Mở rộng `BatchingFlushHandler` thành handler giới hạn đồng thời số message, tổng byte 64 KiB và deadline 2 ms. Với message không phải `ByteBuf`, mô tả cách xác định kích thước đã mã hóa trước khi cộng vào byte cap.
3. So sánh ba cấu hình trên workload giống nhau: flush mỗi message, batch 16/2 ms, batch 64/5 ms. Báo cáo throughput, p95/p99, CPU, direct memory, số syscall và giải thích lựa chọn cuối cùng.
4. Bổ sung cơ chế backpressure: khi `channel.isWritable()` chuyển sang false thì dừng producer ở đâu, khi nào cho phép phát lại và làm sao ngăn queue ngoài Netty phình to.

**Ghi nhớ:** `write` đưa message vào luồng outbound; `flush` yêu cầu Netty thử chuyển dữ liệu chờ ra transport. Batching có thể giảm chi phí quản lý nhiều bản tin nhỏ nhưng đánh đổi thời gian chờ và bộ nhớ. Thiết kế tốt cần kết hợp **ngưỡng message/byte, deadline, backpressure, kiểm thử và đo lường**; tuyệt đối không mặc định một lần flush tương đương một syscall.
