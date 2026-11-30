# Kiểm thử rò rỉ tài nguyên sau nhiều chu kỳ kết nối

Trong một ứng dụng Netty, một kết nối TCP hoạt động đúng trong vài giây chưa chứng minh rằng vòng đời tài nguyên đã được quản lý đúng. Lỗi thường chỉ lộ ra sau hàng trăm hoặc hàng nghìn lần kết nối rồi đóng: số channel đang mở tăng dần, bộ nhớ direct tăng không ổn định, thread EventLoop còn tồn tại sau khi ứng dụng dừng, hoặc một số ByteBuf vẫn còn reference chưa được giải phóng.

Bài học này xây dựng cách kiểm thử những lỗi đó trong client/server Netty. Ta kết hợp kiểm thử handler bằng `EmbeddedChannel`, kiểm thử tích hợp TCP trên loopback, kiểm tra reference count, theo dõi channel đang hoạt động và dùng `ResourceLeakDetector` để hỗ trợ chẩn đoán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt rò rỉ ByteBuf, Channel, EventLoop và bộ nhớ được allocator giữ lại để tái sử dụng.
- Viết kiểm thử xác định quyền sở hữu ByteBuf bằng `refCnt()` và `release()`.
- Lặp lại chu kỳ connect, trao đổi dữ liệu và close để phát hiện tài nguyên còn sót.
- Đóng server, channel và EventLoopGroup an toàn ngay cả khi kiểm thử thất bại.
- Diễn giải đúng cảnh báo của `ResourceLeakDetector` và số liệu bộ nhớ của pooled allocator.

## 1. Rò rỉ tài nguyên trong Netty là gì?

Netty xử lý I/O bất đồng bộ. Một kết nối thường đi qua nhiều đối tượng có vòng đời riêng: `Channel`, pipeline handler, `ByteBuf`, tác vụ được lên lịch trên EventLoop và các tài nguyên do transport quản lý. Nếu một đối tượng không được giải phóng hoặc đóng đúng lúc, ứng dụng có thể tiếp tục hoạt động trong thời gian ngắn nhưng suy giảm sau nhiều chu kỳ.

| Tài nguyên | Nguyên nhân thường gặp | Dấu hiệu cần kiểm tra |
|---|---|---|
| `ByteBuf` | Gọi `retain()` hoặc `retainedDuplicate()` nhưng không có lần `release()` tương ứng; handler giữ buffer sau khi callback kết thúc | `refCnt()` còn lớn hơn 0 sau khi quyền sở hữu đã kết thúc; leak detector báo buffer bị bỏ quên |
| `Channel` | Không đóng channel ở nhánh thành công hoặc lỗi; chỉ đóng client mà quên channel con phía server | Số channel đang hoạt động không trở về mức nền sau khi client ngắt kết nối |
| `EventLoopGroup` | Tạo group mới cho từng kết nối; quên gọi `shutdownGracefully()` khi dừng dịch vụ hoặc kết thúc test | Thread I/O còn tồn tại, tiến trình test không kết thúc |
| Tác vụ định kỳ hoặc trì hoãn | Không hủy `ScheduledFuture`; tác vụ giữ tham chiếu đến handler, channel hoặc đối tượng ứng dụng | Tác vụ tiếp tục chạy sau khi channel đã đóng |
| Socket và tài nguyên TLS | Không đóng channel hoặc không hoàn tất quy trình đóng phù hợp | File descriptor tăng, kết nối còn tồn tại hoặc tài nguyên native chưa được thu hồi |

Không nên kết luận có rò rỉ chỉ vì bộ nhớ direct chưa giảm ngay sau khi đóng channel. `PooledByteBufAllocator` có thể giữ các vùng nhớ trong arena hoặc cache để tái sử dụng. Bộ nhớ đã được trả về pool không nhất thiết được trả ngay cho hệ điều hành. Vì vậy, cần phân biệt:

- **Buffer còn được tham chiếu:** có thể kiểm tra trực tiếp bằng reference count trong một test kiểm soát được quyền sở hữu.
- **Channel chưa đóng:** có thể theo dõi qua tập channel đang hoạt động và `closeFuture()`.
- **Bộ nhớ allocator đang giữ:** cần quan sát xu hướng sau khi chạy đủ lâu; một giá trị khác 0 không tự chứng minh có leak.
- **Bộ nhớ đã mất tham chiếu nhưng chưa được phát hiện:** leak detector có thể báo sau khi đối tượng được garbage collector xử lý, nên cảnh báo không nhất thiết xuất hiện ngay tại dòng code gây lỗi.

## 2. Nguyên tắc thiết kế kiểm thử nhiều chu kỳ

Một test tốt mô phỏng đầy đủ vòng đời của tài nguyên:

1. Khởi tạo EventLoopGroup và server.
2. Mở một kết nối client.
3. Gửi dữ liệu và xác nhận phản hồi.
4. Đóng client, chờ channel phía server nhận biết việc đóng kết nối.
5. Lặp lại đủ nhiều lần để lỗi tích lũy có cơ hội xuất hiện.
6. Xác nhận không còn channel con hoạt động.
7. Đóng server và kết thúc toàn bộ EventLoopGroup.

Các nguyên tắc sau giúp kết quả đáng tin cậy:

- **Tái sử dụng EventLoopGroup trong vòng lặp.** Một group thường phục vụ nhiều channel. Tạo một group mới cho mỗi client làm bài test tự tạo ra nhiều thread và khiến việc đo leak sai lệch.
- **Chờ sự kiện bất đồng bộ có giới hạn thời gian.** Dùng `sync()`, `get(timeout, unit)` hoặc chờ một điều kiện có deadline. Không dựa vào một khoảng `sleep` cố định rồi giả định mọi channel đã đóng.
- **Đếm tài nguyên ở đúng phía.** Đóng client không có nghĩa channel con phía server đã được đóng và xử lý xong ngay tại thời điểm đó.
- **Dọn dẹp trong `finally`.** Khi assertion hoặc thao tác I/O thất bại, server, channel con và EventLoopGroup vẫn phải được đóng.
- **Không chặn EventLoop.** Các thao tác chờ trong test được thực hiện từ thread kiểm thử. Handler chạy trên EventLoop không nên gọi `sleep()`, chờ future đồng bộ hoặc thực hiện I/O blocking.

## 3. Kiểm thử quyền sở hữu ByteBuf bằng EmbeddedChannel

`EmbeddedChannel` cho phép chạy pipeline trong bộ nhớ mà không cần mở socket thật. Đây là cách phù hợp để kiểm tra handler có giữ hoặc giải phóng ByteBuf đúng quy tắc hay không.

Giả sử handler nhận một buffer, chuyển tiếp một bản sao có reference được giữ lại, rồi để `SimpleChannelInboundHandler` tự giải phóng message đầu vào:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class RetainedForwardingHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Bản chuyển tiếp có thêm một reference.
        // SimpleChannelInboundHandler sẽ release msg sau callback.
        ctx.fireChannelRead(msg.retainedDuplicate());
    }
}
```

Test sau lặp lại handler nhiều lần và xác nhận reference cuối cùng được giải phóng:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RetainedForwardingHandlerTest {

    @Test
    void releasesRetainedBuffersAcrossManyMessages() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new RetainedForwardingHandler());

        try {
            for (int i = 0; i < 1_000; i++) {
                ByteBuf source =
                        Unpooled.buffer(Integer.BYTES).writeInt(i);

                channel.writeInbound(source);
                ByteBuf forwarded = channel.readInbound();

                try {
                    assertNotNull(forwarded);
                    assertEquals(1, forwarded.refCnt());
                    assertEquals(i, forwarded.readInt());
                } finally {
                    // readInbound() chuyển quyền sở hữu buffer cho test.
                    // Test phải release buffer sau khi dùng xong.
                    if (forwarded != null && forwarded.refCnt() > 0) {
                        forwarded.release();
                    }
                }

                // source và forwarded chia sẻ vùng nhớ.
                // Sau khi handler release message đầu vào và test release
                // bản chuyển tiếp, reference count phải về 0.
                assertEquals(0, source.refCnt());
            }
        } finally {
            // Thu hồi mọi message còn nằm trong inbound/outbound queue.
            channel.finishAndReleaseAll();
        }
    }
}
```

Điểm cần hiểu trong test:

- `retainedDuplicate()` tạo view có reader/writer index độc lập và tăng reference count của vùng nhớ dùng chung.
- `SimpleChannelInboundHandler` tự release message đầu vào sau khi `channelRead0()` hoàn tất.
- Khi gọi `readInbound()`, test lấy message ra khỏi queue và chịu trách nhiệm release message đó.
- `finishAndReleaseAll()` dọn những message còn nằm trong channel khi test kết thúc.

Nếu handler kế thừa `ChannelInboundHandlerAdapter`, Netty không tự release message đầu vào cho handler đó. Handler phải tuân thủ quy tắc ownership của pipeline: khi chuyển tiếp message nguyên trạng thì chuyển quyền sở hữu cho handler kế tiếp; khi giữ thêm một tham chiếu thì phải có lần release tương ứng. Không thêm `release()` một cách máy móc vì có thể giải phóng buffer trước khi handler tiếp theo sử dụng.

## 4. Kiểm thử tích hợp nhiều chu kỳ TCP

Kiểm thử handler không thể phát hiện mọi lỗi trong quá trình tạo và đóng socket. Ta cần một test loopback để chạy client và server Netty thật trong cùng tiến trình. Test dưới đây thực hiện 300 chu kỳ kết nối, gửi một số nguyên, nhận echo rồi đóng client.

Ví dụ sử dụng JUnit 5 và Netty 4.1. `FixedLengthFrameDecoder` được đặt ở hai phía để test không phụ thuộc vào giả định sai rằng một lần ghi TCP luôn tương ứng với một lần đọc TCP. TCP là luồng byte; dữ liệu có thể được chia hoặc gộp giữa các lần đọc.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.FixedLengthFrameDecoder;
import org.junit.jupiter.api.Test;

import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class RepeatedConnectionResourceTest {

    @Test
    void releasesConnectionResourcesAfterManyCycles() throws Exception {
        int cycles = 300;

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        Set<Channel> serverChildren = ConcurrentHashMap.newKeySet();
        Channel server = null;

        try {
            server = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            serverChildren.add(ch);
                            ch.closeFuture().addListener(
                                    future -> serverChildren.remove(ch));

                            ch.pipeline()
                                    .addLast(new FixedLengthFrameDecoder(
                                            Integer.BYTES))
                                    .addLast(new SimpleChannelInboundHandler<ByteBuf>() {
                                        @Override
                                        protected void channelRead0(
                                                ChannelHandlerContext ctx,
                                                ByteBuf msg) {
                                            // Giữ reference cho message outbound.
                                            // Handler tự release message inbound
                                            // khi callback kết thúc.
                                            ctx.writeAndFlush(
                                                    msg.retainedDuplicate());
                                        }
                                    });
                        }
                    })
                    .bind(new InetSocketAddress(
                            InetAddress.getLoopbackAddress(), 0))
                    .sync()
                    .channel();

            InetSocketAddress address =
                    (InetSocketAddress) server.localAddress();

            for (int i = 0; i < cycles; i++) {
                CompletableFuture<Integer> response =
                        new CompletableFuture<>();

                Channel client = new Bootstrap()
                        .group(clients)
                        .channel(NioSocketChannel.class)
                        .option(
                                io.netty.channel.ChannelOption.CONNECT_TIMEOUT_MILLIS,
                                3_000)
                        .handler(new ChannelInitializer<SocketChannel>() {
                            @Override
                            protected void initChannel(SocketChannel ch) {
                                ch.pipeline()
                                        .addLast(new FixedLengthFrameDecoder(
                                                Integer.BYTES))
                                        .addLast(new SimpleChannelInboundHandler<ByteBuf>() {
                                            @Override
                                            protected void channelRead0(
                                                    ChannelHandlerContext ctx,
                                                    ByteBuf msg) {
                                                response.complete(msg.readInt());
                                            }

                                            @Override
                                            public void exceptionCaught(
                                                    ChannelHandlerContext ctx,
                                                    Throwable cause) {
                                                response.completeExceptionally(cause);
                                                ctx.close();
                                            }
                                        });
                            }
                        })
                        .connect(address)
                        .sync()
                        .channel();

                try {
                    // Sau writeAndFlush, pipeline/transport chịu trách nhiệm
                    // với ByteBuf outbound.
                    client.writeAndFlush(Unpooled.copyInt(i)).sync();

                    assertEquals(
                            i,
                            response.get(5, TimeUnit.SECONDS).intValue());
                } finally {
                    client.close().sync();
                }
            }

            // Client đã đóng hết; chờ các channel con phía server xử lý close.
            assertTrue(
                    awaitEmpty(serverChildren, Duration.ofSeconds(5)),
                    "Server vẫn còn channel con hoạt động: "
                            + serverChildren.size());
        } finally {
            if (server != null) {
                server.close().syncUninterruptibly();
            }

            // Đóng các channel con còn sót nếu test thất bại giữa chừng.
            for (Channel child : serverChildren) {
                child.close().syncUninterruptibly();
            }

            clients.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                    .syncUninterruptibly();
            workers.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                    .syncUninterruptibly();
            boss.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                    .syncUninterruptibly();
        }
    }

    private static boolean awaitEmpty(
            Set<Channel> channels,
            Duration timeout) throws InterruptedException {

        long deadline = System.nanoTime() + timeout.toNanos();

        while (!channels.isEmpty() && System.nanoTime() < deadline) {
            // Đây là thread kiểm thử, không phải EventLoop.
            Thread.sleep(10);
        }

        return channels.isEmpty();
    }
}
```

Test trên kiểm tra một số thuộc tính quan trọng:

- Mỗi kết nối phải trao đổi dữ liệu thành công trước khi đóng.
- Client channel được đóng trong `finally` của từng chu kỳ.
- Server thêm channel con vào tập theo dõi khi khởi tạo và loại bỏ nó khi `closeFuture()` hoàn tất.
- Sau vòng lặp, test chờ có giới hạn thời gian để tập channel con trở về rỗng.
- Dù test thành công hay thất bại, server và các EventLoopGroup đều được đóng.

Trong ứng dụng thật, có thể dùng một `ChannelGroup` để quản lý các channel liên quan. Test dùng `Set<Channel>` để làm rõ việc theo dõi channel con và điều kiện cần xác minh. Nếu hệ thống có nhiều loại channel hoặc nhiều listener đóng kết nối, hãy theo dõi đúng phạm vi mà ứng dụng sở hữu.

## 5. Dùng ResourceLeakDetector đúng cách

Netty cung cấp `ResourceLeakDetector` để phát hiện một số đối tượng reference-counted đã bị garbage collector thu hồi trong khi reference count chưa được giải phóng đúng cách.

Có thể bật chế độ kiểm tra nghiêm ngặt cho một lần chạy test chuyên biệt bằng JVM system property:

```text
-Dio.netty.leakDetection.level=paranoid
```

Các mức thường dùng:

| Mức | Cách hoạt động | Khi nên dùng |
|---|---|---|
| `DISABLED` | Tắt leak detection | Chỉ dùng khi có lý do vận hành rõ ràng |
| `SIMPLE` | Lấy mẫu một phần allocation, chi phí thấp | Chạy ứng dụng thông thường |
| `ADVANCED` | Lấy mẫu và lưu thêm thông tin truy vết gần thời điểm truy cập | Điều tra trong môi trường test hoặc staging |
| `PARANOID` | Kiểm tra mọi allocation thuộc phạm vi detector | Chạy một nhóm test điều tra riêng, chấp nhận chi phí cao |

Leak detector là công cụ chẩn đoán, không phải assertion đồng bộ cho từng chu kỳ. Cảnh báo có thể xuất hiện muộn vì việc phát hiện phụ thuộc vào garbage collection. Một buffer còn được giữ trong collection hoặc field của đối tượng vẫn có thể chưa được thu hồi để detector báo cáo. Vì vậy:

- Dùng `refCnt()` để xác minh ownership trong các test có thể kiểm soát.
- Dùng leak detector để tìm allocation site và dấu vết truy cập khi buffer bị bỏ quên.
- Đọc log sau khi test chạy; không xem việc chưa có log ngay sau một vòng lặp là bằng chứng tuyệt đối rằng không có leak.
- Không bật `PARANOID` mặc định cho toàn bộ production workload vì chi phí có thể đáng kể.
- Vì mức detector là cấu hình toàn cục, tránh thay đổi qua lại trong các test chạy song song. Tốt nhất cấu hình JVM trước khi test suite khởi động.

## 6. Theo dõi bộ nhớ, channel và thread

Reference count chỉ trả lời câu hỏi về một buffer cụ thể. Một bài kiểm thử nhiều chu kỳ nên theo dõi thêm những chỉ số ở cấp ứng dụng.

### Channel đang hoạt động

Ghi nhận số channel đang hoạt động trước và sau mỗi batch. Với server TCP, cần đếm channel con đã accept, không chỉ listening channel. Sau khi tất cả client đóng kết nối và server xử lý xong sự kiện đóng, số channel con cần trở về mức nền.

### EventLoop và thread

Một EventLoopGroup nên có vòng đời rõ ràng. Khi thành phần sở hữu group dừng, gọi `shutdownGracefully()` và chờ future hoàn tất. Nếu test tạo group mới cho mỗi chu kỳ, thread tăng lên là hệ quả của chính test chứ không phải bằng chứng về lỗi trong server.

Không nên shutdown group dùng chung sau mỗi client. Group thường sống lâu hơn từng channel và chỉ kết thúc khi thành phần sở hữu nó dừng hoạt động.

### Bộ nhớ heap và direct

Nếu ứng dụng dùng `PooledByteBufAllocator`, có thể quan sát metric của allocator, ví dụ `PooledByteBufAllocator.DEFAULT.metric().usedDirectMemory()`. Hãy kiểm tra allocator mà channel thực sự sử dụng; ứng dụng có thể cấu hình allocator riêng thay vì dùng singleton mặc định.

Không đặt assertion rằng `usedDirectMemory()` phải bằng 0 sau khi đóng toàn bộ kết nối. Pool có thể tiếp tục giữ chunk đã cấp phát. Một cách đánh giá hữu ích hơn là:

1. Chạy một batch khởi động để allocator và cache ổn định.
2. Ghi lại số liệu sau mỗi batch có cùng số chu kỳ.
3. So sánh xu hướng qua nhiều batch.
4. Điều tra nếu bộ nhớ tiếp tục tăng đều, số channel hoặc thread không trở về mức nền, hoặc xuất hiện cảnh báo leak tương ứng.

Số liệu allocator cần được đọc cùng với reference count, channel count và log. Không dùng riêng một con số bộ nhớ để kết luận có hoặc không có leak.

### Socket và file descriptor

Trong môi trường CI hoặc staging, theo dõi số socket/file descriptor của tiến trình trước và sau bài test. Trên hệ điều hành hỗ trợ, có thể quan sát qua công cụ quản trị tiến trình hoặc metric của hệ điều hành. Chỉ so sánh sau khi các thao tác close đã hoàn tất; số liệu lấy ngay sau khi gửi yêu cầu đóng có thể phản ánh trạng thái chuyển tiếp.

## 7. Các lỗi thường làm test sai lệch

**Chỉ kiểm tra một kết nối.** Một kết nối thành công chứng minh luồng xử lý cơ bản hoạt động, nhưng không cho thấy tài nguyên có tích lũy qua nhiều lần lặp hay không. Hãy chạy nhiều chu kỳ và quan sát xu hướng.

**Chỉ đóng client.** Channel con phía server đóng bất đồng bộ. Theo dõi `closeFuture()` của channel con và chờ có deadline trước khi kết luận.

**Quên giải phóng message lấy ra từ EmbeddedChannel.** Sau `readInbound()` hoặc `readOutbound()`, test sở hữu message và phải release nó. `finishAndReleaseAll()` chỉ dọn những message còn nằm trong queue của channel.

**Release buffer hai lần.** Khi một handler đã chuyển quyền sở hữu message cho handler khác, không release thêm nếu không còn giữ reference riêng. Gọi `release()` sai thời điểm có thể tạo lỗi `IllegalReferenceCountException`.

**Giữ message qua callback mà không retain.** `SimpleChannelInboundHandler` tự release message sau callback. Nếu cần dùng message sau thời điểm đó, phải giữ reference phù hợp hoặc sao chép dữ liệu cần thiết trước khi callback kết thúc.

**Dùng số liệu pooled memory như số byte còn sống.** Allocator giữ bộ nhớ để tái sử dụng; giá trị metric khác 0 không đồng nghĩa buffer vẫn bị giữ sai cách.

**Tạo EventLoopGroup cho từng kết nối.** Điều này làm tăng thread, gây tốn tài nguyên và khiến test đo sai vòng đời thực tế. Hãy dùng group dùng chung cho nhiều channel rồi shutdown ở cuối vòng đời thành phần.

**Chặn EventLoop để chờ test.** Chờ đồng bộ trong handler có thể làm ngừng xử lý I/O và khiến chính test tạo ra timeout. Chỉ chờ từ thread kiểm thử hoặc thread điều phối riêng.

## 8. Quy trình đưa kiểm thử vào CI

Có thể chia kiểm thử thành ba lớp với chi phí tăng dần:

| Lớp | Nội dung | Thời điểm chạy |
|---|---|---|
| Handler test | `EmbeddedChannel`, reference count, release message | Mỗi lần chạy test và mỗi pull request |
| Integration test | Server/client loopback, vài trăm đến vài nghìn chu kỳ, xác nhận channel đóng | Mỗi pull request hoặc pipeline CI |
| Soak test | Nhiều batch dài, theo dõi channel, thread, allocator metric và file descriptor | Lịch định kỳ hoặc trước khi phát hành |

Luồng tổng quát:

```mermaid
flowchart TD
    A["Khởi tạo EventLoopGroup và server"] --> B["Mở client và trao đổi dữ liệu"]
    B --> C["Đóng client"]
    C --> D["Chờ channel con phía server đóng"]
    D --> E{"Còn chu kỳ cần chạy?"}
    E -- "Có" --> B
    E -- "Không" --> F["Xác nhận channel trở về mức nền"]
    F --> G["Đóng server và shutdown EventLoopGroup"]
    G --> H["Đọc leak log và đối chiếu metric"]
```

Khi một test thất bại, hãy xác định loại tài nguyên trước khi sửa:

- Nếu `refCnt()` còn dương, lần theo các thao tác `retain()`, `retainedDuplicate()`, `readInbound()` và nơi chuyển quyền sở hữu.
- Nếu channel con còn hoạt động, lần theo nhánh đóng kết nối, listener và xử lý exception ở cả client lẫn server.
- Nếu thread còn tồn tại, xác định thành phần tạo EventLoopGroup và nơi gọi `shutdownGracefully()`.
- Nếu direct memory tăng, đối chiếu allocator metric với channel count, reference count và leak log qua nhiều batch.

## 9. Bài tập thực hành

1. Thay `retainedDuplicate()` trong `RetainedForwardingHandler` bằng cách chuyển tiếp message mà không giữ thêm reference. Phân tích vì sao cách đó không an toàn với `SimpleChannelInboundHandler`.
2. Tạo một handler cố ý gọi `retain()` nhưng bỏ qua `release()`. Chạy test với leak detection ở mức `PARANOID`, quan sát log và giải thích vì sao cảnh báo có thể xuất hiện trễ.
3. Tăng số chu kỳ TCP từ 300 lên 2.000. Ghi nhận số channel con sau mỗi batch và xác nhận chúng trở về rỗng.
4. Tạm bỏ `client.close().sync()` trong test, quan sát điều kiện `awaitEmpty()` và giải thích vì sao server vẫn còn channel con.
5. Thêm một nhánh xử lý exception trong client handler. Đảm bảo future được hoàn tất lỗi, channel được đóng và EventLoopGroup vẫn được shutdown nếu test thất bại.

## 10. Tiêu chí hoàn thành

Bạn hoàn thành bài thực hành khi có thể chứng minh bằng test rằng:

- Handler không để sót reference của ByteBuf sau mỗi lần xử lý.
- Nhiều chu kỳ TCP liên tiếp vẫn gửi và nhận dữ liệu chính xác.
- Channel con phía server được đóng sau khi client kết thúc.
- Server và các EventLoopGroup được shutdown kể cả khi assertion thất bại.
- Leak detector không phát hiện buffer bị bỏ quên trong lần chạy điều tra.
- Metric bộ nhớ được diễn giải theo cơ chế pooling, không bị nhầm với số lượng buffer còn sống.

Một kiểm thử nhiều chu kỳ đáng tin cậy kết hợp xác nhận ownership ở cấp ByteBuf, trạng thái channel ở cấp kết nối và vòng đời EventLoop ở cấp ứng dụng. Ba lớp bằng chứng này giúp tìm lỗi tích lũy mà một test kết nối đơn lẻ thường bỏ sót.

