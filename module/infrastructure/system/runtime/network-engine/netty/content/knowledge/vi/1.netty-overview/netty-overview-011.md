# Thuật ngữ cốt lõi và lộ trình học Netty

Netty là framework mạng bất đồng bộ cho Java, giúp xây dựng **client/server** xử lý nhiều kết nối mà không phải tự quản lý toàn bộ vòng đời socket, vòng lặp I/O, bộ đệm và giao thức. Khi học Netty, mục tiêu không chỉ là làm cho một máy chủ nhận và gửi dữ liệu; quan trọng hơn là hiểu luồng sự kiện, quyền sở hữu bộ nhớ, giới hạn tài nguyên và cách vận hành kết nối an toàn.

Bài này đặt nền cho module **`RUNTIME_NETWORK_ENGINE_NETTY`**: xây dựng client/server bất đồng bộ bằng Netty; hiểu `EventLoop`, `Channel`, pipeline handler, codec và TCP/UDP; quản lý `ByteBuf` với reference counting; xử lý backpressure, TLS, kiểm thử bằng `EmbeddedChannel` và tránh chặn event loop.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Giải thích vai trò của `Bootstrap`, `EventLoopGroup`, `EventLoop`, `Channel`, `ChannelPipeline` và `ChannelHandler` trong một server Netty.
2. Theo dõi một thông điệp đi từ socket qua inbound handler, được giải mã, xử lý rồi gửi ra bằng outbound handler.
3. Phân biệt **byte**, **khung thông điệp (frame)** và **thông điệp ứng dụng**; biết vì sao TCP cần cơ chế phân khung.
4. Mô tả khi nào phải `release()` một `ByteBuf`, khi nào phải `retain()` và vì sao một thao tác bất đồng bộ cần `ChannelFuture`.
5. Đặt thứ tự học hợp lý: chạy TCP echo → pipeline/codec → bộ nhớ → tải và backpressure → TLS/UDP → kiểm thử và vận hành.

**Kiến thức nên có trước:** Java cơ bản, exception, interface, luồng và executor; socket TCP/UDP; byte, UTF-8 và khái niệm non-blocking I/O. Biết Java NIO (`Selector`, `ByteBuffer`) là lợi thế, chưa cần thành thạo.

## 2. Bản đồ tư duy: từ socket đến handler

Với Java socket truyền thống, ứng dụng thường phải tự tổ chức việc chờ kết nối, đọc/ghi, chuyển byte thành dữ liệu nghiệp vụ và dọn dẹp tài nguyên. Netty tổ chức những trách nhiệm đó thành các thành phần phối hợp:

~~~mermaid
flowchart LR
    Client["Client TCP"] --> Socket["Channel / socket"]
    Loop["EventLoop<br/>xử lý sự kiện I/O"] -. "điều phối" .-> Socket
    Socket --> Frame["Frame decoder<br/>tách thông điệp"]
    Frame --> Decode["Message decoder<br/>byte → đối tượng"]
    Decode --> Logic["Handler nghiệp vụ"]
    Logic -->|"writeAndFlush"| Encode["Message encoder<br/>đối tượng → byte"]
    Encode --> Socket
    Socket --> Client
~~~

Sơ đồ diễn tả **luồng dữ liệu**, không phải một thread riêng cho từng ô. Một `EventLoop` thường phục vụ **nhiều Channel**; các handler trên một Channel thường chạy trong event loop được gán, trừ khi bạn chủ động cấu hình executor khác. Thứ tự handler và điểm bắt đầu ghi quyết định thành phần outbound nào sẽ nhận sự kiện ghi.

Các nhóm trách nhiệm nên nhớ:

| Nhóm | Thành phần chính | Câu hỏi nó trả lời |
| --- | --- | --- |
| Khởi tạo | `ServerBootstrap`, `Bootstrap` | Tạo server/client và đặt cấu hình thế nào? |
| I/O và lịch thực thi | `EventLoopGroup`, `EventLoop` | Ai nhận sự kiện socket và chạy callback? |
| Kết nối | `Channel`, `ChannelOption` | Đang đọc/ghi trên socket nào, với tùy chọn nào? |
| Xử lý | `ChannelPipeline`, `ChannelHandler`, `ChannelHandlerContext` | Dữ liệu đi qua những bước nào? |
| Dữ liệu | `ByteBuf`, decoder, encoder | Byte được lưu, phân khung và chuyển đổi ra sao? |
| Kết quả bất đồng bộ | `ChannelFuture`, listener | Biết lúc nào bind, connect, write hoặc close hoàn tất bằng cách nào? |
| Khả năng chịu tải | `Channel.isWritable()`, `WriteBufferWaterMark` | Khi đầu nhận chậm, phía gửi giảm tốc ra sao? |

## 3. Từ điển thuật ngữ cốt lõi

### 3.1. Nền tảng kết nối và thực thi

| Thuật ngữ | Ý nghĩa thực tế |
| --- | --- |
| **Reactor / event-driven I/O** | Mô hình nhận sự kiện “có thể đọc/ghi”, rồi gọi callback tương ứng; giảm nhu cầu giữ một thread chặn đọc cho mỗi socket. |
| **`EventLoopGroup`** | Nhóm các event loop; được tạo khi khởi động và đóng bằng `shutdownGracefully()`. |
| **`EventLoop`** | Vòng xử lý sự kiện I/O và task. Một Channel được đăng ký vào một EventLoop, và nhiều Channel có thể chia sẻ cùng EventLoop. |
| **Boss / worker group** | Cách bố trí server TCP phổ biến: boss nhận kết nối mới, worker xử lý I/O trên các socket đã được chấp nhận; không phải mô hình bắt buộc cho mọi transport. |
| **`Channel`** | Trừu tượng của một endpoint I/O: ví dụ `NioServerSocketChannel` (socket lắng nghe), `NioSocketChannel` (kết nối TCP), `NioDatagramChannel` (UDP). |
| **`ServerBootstrap` / `Bootstrap`** | Bộ cấu hình và khởi động server/client: chọn group, loại Channel, handler và options; `bind()` hoặc `connect()` trả về future. |
| **`ChannelOption`** | Tùy chọn trên Channel, ví dụ `SO_BACKLOG`, `SO_KEEPALIVE`, `AUTO_READ`, `WRITE_BUFFER_WATER_MARK`; chọn tùy chọn đúng loại Channel. |
| **`ChannelFuture`** | Kết quả *sẽ có* của thao tác I/O (bind, connect, write, close). Dùng `addListener(...)` để quan sát thành công/thất bại; `sync()` là chờ chặn và không dành cho callback event loop. |
| **`ChannelPromise`** | Future có thể được thành phần thực thi thao tác đánh dấu thành công hoặc thất bại, thường gặp khi viết outbound handler riêng. |

### 3.2. Pipeline và luồng sự kiện

| Thuật ngữ | Ý nghĩa thực tế |
| --- | --- |
| **`ChannelPipeline`** | Chuỗi handler gắn với từng Channel; nơi cấu hình các bước phân khung, giải mã, xác thực, xử lý và mã hóa. |
| **`ChannelHandler`** | Thành phần phản ứng với sự kiện hoặc biến đổi thông điệp; có handler inbound, outbound hoặc cả hai. |
| **`ChannelHandlerContext` (ctx)** | Ngữ cảnh của **một handler cụ thể** trong pipeline; cho phép chuyển sự kiện đến handler kế tiếp phù hợp và thực hiện thao tác Channel. |
| **Inbound event** | Sự kiện đi vào: `channelActive()`, `channelRead()`, `channelInactive()`, `exceptionCaught()`... thường lan từ đầu đến cuối pipeline. |
| **Outbound event** | Sự kiện đi ra như `write()`, `flush()`, `connect()`, `close()`; thường được tìm theo chiều ngược lại trong pipeline. |
| **`ChannelInboundHandlerAdapter`** | Handler nền tảng: khi **tiêu thụ** message có reference count, bạn thường tự `release()`; khi chuyển tiếp, dùng `ctx.fireChannelRead(msg)` và giao quyền sở hữu cho bước tiếp. |
| **`SimpleChannelInboundHandler<T>`** | Handler đọc message kiểu `T`; mặc định tự giải phóng message được xử lý sau `channelRead0()`, nên phải `retain()` nếu còn chuyển sở hữu của message đó sang ghi bất đồng bộ. |
| **`ByteToMessageDecoder` / encoder** | Các lớp hỗ trợ chuyển dòng byte thành message hoặc ngược lại; đặt đúng thứ tự để tránh xử lý byte thô ở tầng nghiệp vụ. |

Một phân biệt dễ nhầm: `ctx.writeAndFlush(x)` phát outbound event từ **vị trí handler hiện tại** về phía đầu pipeline, trong khi `channel.writeAndFlush(x)` bắt đầu từ cuối pipeline. Khi tự viết handler, cần biết encoder nằm ở đâu để sự kiện ghi đi qua nó.

### 3.3. Bộ đệm, giao thức và vận hành

| Thuật ngữ | Ý nghĩa thực tế |
| --- | --- |
| **`ByteBuf`** | Bộ đệm byte của Netty với `readerIndex` và `writerIndex` riêng; `readableBytes()` là số byte có thể đọc, không đồng nghĩa `capacity()`. |
| **`ByteBufAllocator`** | Bộ cấp phát bộ đệm (thường truy cập qua `ctx.alloc()`), có thể dùng pooled/direct buffer để giảm chi phí cấp phát trong ứng dụng I/O. |
| **Reference counting** | Cơ chế đếm số lượt sở hữu: `refCnt()`, `retain()`, `release()`; khi bộ đếm về 0, vùng nhớ có thể được trả về bộ cấp phát. |
| **Frame / framing** | Một đơn vị thông điệp ở tầng ứng dụng. TCP là **dòng byte**: một lần đọc có thể nhận nửa frame hoặc nhiều frame; cần delimiter, length field hoặc quy tắc phân khung rõ ràng. |
| **Codec** | Cặp decoder/encoder chuyển giữa byte và đối tượng hoặc định dạng ứng dụng; ví dụ `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`. |
| **Datagram (UDP)** | Gói UDP có ranh giới riêng; Netty dùng `DatagramPacket` và địa chỉ nguồn/đích. UDP không tự đảm bảo thứ tự, giao hàng hay tránh trùng lặp. |
| **Backpressure** | Phản hồi khi đầu nhận/đường truyền chậm hơn tốc độ sinh dữ liệu; theo dõi hàng đợi, `Channel.isWritable()` và điều chỉnh nguồn ghi/đọc. |
| **`WriteBufferWaterMark`** | Hai ngưỡng low/high của hàng đợi outbound; vượt high làm `Channel.isWritable()` chuyển sang false, xuống dưới low thì trở lại true. |
| **TLS / `SslHandler`** | Lớp mã hóa, xác thực và bắt tay TLS cho Channel; thường được thêm gần đầu pipeline để byte vào/ra đi qua TLS trước khi xử lý giao thức ứng dụng. |
| **`EmbeddedChannel`** | Channel chạy trong bộ kiểm thử, cho phép đưa message inbound/outbound và quan sát handler/codec mà không cần mở socket thật. |

**Ba nhầm lẫn cần tránh:**

- `ByteBuf.isWritable()` cho biết bộ đệm **còn chỗ để ghi byte**, còn `Channel.isWritable()` cho biết trạng thái khả năng ghi dựa trên hàng đợi outbound và các điều kiện của Channel. Chúng phục vụ hai mục đích khác nhau.
- `write()` đưa yêu cầu ghi vào đường outbound; `flush()` yêu cầu đẩy các ghi đã chờ. `writeAndFlush()` gộp cả hai, nhưng việc gọi nó **không chứng minh dữ liệu đã tới ứng dụng phía đối diện**.
- `ChannelFuture` hoàn tất thành công nghĩa là thao tác Netty tương ứng hoàn tất theo hợp đồng của thao tác; không tự động có nghĩa đối tác đã xử lý dữ liệu nghiệp vụ. Muốn biết điều đó cần ACK ở tầng giao thức ứng dụng.

## 4. Theo dõi vòng đời một kết nối TCP

1. Tạo boss/worker `EventLoopGroup`, cấu hình `ServerBootstrap` với loại `NioServerSocketChannel`.
2. Gọi `bind(port)` để mở cổng lắng nghe. Future của bind báo thành công hoặc lỗi.
3. Khi có client kết nối, server tạo Channel con; `ChannelInitializer` gắn pipeline cho Channel này.
4. Khi socket hoạt động, Netty gửi `channelActive()`; lúc nhận byte, sự kiện `channelRead()` lan qua các inbound handler.
5. Frame decoder ghép/tách dòng byte; message decoder đổi frame thành dữ liệu tầng ứng dụng; handler nghiệp vụ kiểm tra và xử lý.
6. Khi ghi phản hồi, dữ liệu đi qua outbound handler/encoder, được đưa vào hàng đợi gửi. Listener trên future ghi xử lý lỗi bất đồng bộ.
7. Khi kết nối đóng, `channelInactive()` và các cơ chế dọn dẹp liên quan được kích hoạt; khi dừng server, đóng Channel và `shutdownGracefully()` các group.

Điểm mấu chốt: **callback xử lý trên event loop phải kết thúc nhanh**. Chặn ở `channelRead()` bằng `Thread.sleep()`, truy vấn JDBC đồng bộ, HTTP đồng bộ hoặc `future.sync()` có thể làm chậm **mọi Channel** cùng chia sẻ event loop đó. Công việc chặn hoặc CPU nặng phải chuyển sang executor phù hợp, và khi trả kết quả cần xem lại trạng thái Channel cùng quyền sở hữu dữ liệu.

## 5. Ví dụ đầu tiên: TCP line-echo server

Server sau nhận từng dòng UTF-8 kết thúc bằng newline, rồi gửi lại dòng đó. Dùng các thành phần thuộc Netty 4.x và dependency Netty phù hợp với dự án; ví dụ này tập trung vào tổ chức pipeline.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LineEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap();
            bootstrap.group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    ctx.writeAndFlush(line + "\n");
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx, Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel listening = bootstrap.bind(9000).sync().channel();
            listening.closeFuture().sync(); // Chỉ chờ tại luồng main.
        } finally {
            boss.shutdownGracefully().sync();
            worker.shutdownGracefully().sync();
        }
    }
}
~~~

**Đọc đoạn code theo hướng dữ liệu:**

- `LineBasedFrameDecoder(1024)` chỉ phát ra frame sau khi gặp dấu kết thúc dòng; giới hạn 1.024 byte giúp tránh tích lũy dòng quá lớn. Mặc định delimiter được loại khỏi frame.
- `StringDecoder` chuyển frame byte thành `String`, `StringEncoder` chuyển `String` outbound thành byte UTF-8. Vì vậy handler nghiệp vụ không tự thao tác `ByteBuf`.
- `ctx.writeAndFlush(line + "\n")` tạo phản hồi có dấu xuống dòng; outbound event đi ngược đến `StringEncoder`. Nếu thiếu dấu xuống dòng, client đọc theo dòng có thể tiếp tục chờ.
- `bootstrap.bind(...).sync()` và `closeFuture().sync()` chặn **luồng main để khởi động/duy trì server**; chúng không được gọi từ callback của event loop.
- Đây là ví dụ luyện khái niệm. Ứng dụng thực tế cần logger, quản lý cấu hình/cổng, đóng server có kiểm soát, xử lý lỗi và giới hạn tải thích hợp.

**Bài thực hành ngắn:** dùng công cụ TCP dạng line như `nc`/netcat hoặc client tự viết kết nối tới cổng 9000, gửi `xin chao` kèm newline và quan sát phản hồi. Sau đó gửi một dòng quá 1.024 byte để xem điều gì xảy ra với giới hạn frame.

## 6. ByteBuf: quyền sở hữu quan trọng hơn cú pháp

Một `ByteBuf` có hai mốc chỉ số:

~~~text
0                 readerIndex      writerIndex          capacity
| byte đã đọc | byte còn đọc được | vùng còn có thể ghi |
~~~

Lời gọi `readBytes(...)` thường tăng `readerIndex`; `writeBytes(...)` thường tăng `writerIndex`. Khi có `ByteBuf` được quản lý bằng reference counting, **mỗi quyền sở hữu phải có cách kết thúc rõ ràng**:

| Tình huống | Cách xử lý phù hợp |
| --- | --- |
| Handler nhận message và xử lý xong ngay bằng `ChannelInboundHandlerAdapter` | Chủ động giải phóng message reference-counted, thường qua `ReferenceCountUtil.release(msg)` trong `finally`. |
| Handler chỉ chuyển inbound message cho bước sau | Gọi `ctx.fireChannelRead(msg)`; không đồng thời tự release phần sở hữu đã chuyển giao. |
| `SimpleChannelInboundHandler<ByteBuf>` nhận rồi echo cùng buffer | `retain()` trước khi giao buffer cho outbound write, do handler mặc định tự release sau khi `channelRead0()` kết thúc. |
| Tạo `slice()` hoặc `duplicate()` để giao sang nơi còn sử dụng sau đó | Bản nhìn thường chia sẻ reference count; cân nhắc `retainedSlice()`/`retainedDuplicate()` và trách nhiệm release ở bên nhận. |
| Hoàn tất dùng bộ đệm tự cấp phát qua `ctx.alloc()` | Release trong mọi nhánh, kể cả ngoại lệ; không sử dụng buffer sau khi `refCnt()` về 0. |

Ví dụ nhỏ về chuyển quyền sở hữu khi echo `ByteBuf`:

~~~java
// Trong SimpleChannelInboundHandler<ByteBuf> (mặc định autoRelease = true):
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain()).addListener(future -> {
        if (!future.isSuccess()) {
            future.cause().printStackTrace();
        }
    });
}
~~~

Ở đây `retain()` tăng số tham chiếu cho thao tác ghi; handler tự giải phóng tham chiếu đã nhận. Netty xử lý vòng đời message được giao thành công cho outbound pipeline. Nếu giữ buffer ngoài callback hoặc ghi qua hàng đợi tự quản, phải thiết kế riêng việc chuyển và giải phóng quyền sở hữu. Thiếu `release()` có thể rò rỉ bộ nhớ; release hai lần hoặc truy cập sau release có thể gây `IllegalReferenceCountException`.

**Quy tắc luyện tập:** Với mỗi dòng tạo/nhận `ByteBuf`, tự hỏi “Ai đang sở hữu? Ai nhận tiếp? Ai release? Có ngoại lệ hay tác vụ bất đồng bộ nào làm quyền sở hữu kéo dài không?”. Đây là câu hỏi thường xuyên hơn và quan trọng hơn việc ghi nhớ mọi phương thức của `ByteBuf`.

## 7. Những vấn đề kế tiếp mà lộ trình phải bao phủ

### 7.1. TCP framing và codec

TCP chỉ bảo đảm **dòng byte có thứ tự** trong phạm vi kết nối, không đảm bảo một lần `write()` ứng với một lần `channelRead()`. Ví dụ gửi hai thông điệp `ABC` và `DEF` có thể được nhận thành `AB` + `CDEF` hoặc `ABCDEF`. Vì vậy thiết kế giao thức phải chọn quy tắc phân khung:

- **Theo dòng:** delimiter newline, `LineBasedFrameDecoder`; dễ thử nghiệm, phải giới hạn độ dài và quy ước escaping nếu payload có delimiter.
- **Theo độ dài:** prefix chỉ số byte, `LengthFieldBasedFrameDecoder`; thích hợp giao thức nhị phân, cần kiểm tra max frame và thứ tự byte.
- **Độ dài cố định:** `FixedLengthFrameDecoder`; đơn giản nhưng dễ lãng phí không gian nếu thông điệp thay đổi nhiều.

Hãy phân biệt **frame decoder** (xác định ranh giới thông điệp) và **message decoder** (hiểu nội dung/định dạng), ví dụ frame nhị phân sau đó chuyển thành đối tượng nghiệp vụ.

### 7.2. Backpressure và giới hạn tài nguyên

Một server bất đồng bộ vẫn có thể cạn RAM khi sinh phản hồi nhanh hơn tốc độ client đọc. `Channel.isWritable()` không phải “cho phép ghi mãi”; khi báo false, ứng dụng nên **tạm ngừng hoặc giảm tốc nguồn sinh message**, quản lý hàng đợi có giới hạn và chờ `channelWritabilityChanged()` trước khi tiếp tục. `WriteBufferWaterMark` đánh dấu điểm chuyển trạng thái; một số trường hợp có thể dùng `AUTO_READ` để điều tiết đầu vào, nhưng phải thiết kế cơ chế bật đọc trở lại.

Không nhầm việc phản hồi chậm với lỗi network: xác định xem nghẽn ở CPU, event loop, ứng dụng phía sau, outbound queue hay phía client. Theo dõi số kết nối, lượng byte hàng đợi, latency, lỗi decode, số lần channel không writable và số lần đóng bất thường.

### 7.3. TLS và UDP

Khi cần TLS, đưa `SslHandler` vào pipeline ở vị trí phù hợp, cấu hình `SslContext`, chứng chỉ, xác minh danh tính và xử lý lỗi handshake. TLS mã hóa **kênh truyền**, không thay việc xác thực/phân quyền ở giao thức ứng dụng và không miễn trừ giới hạn kích thước frame.

Với UDP, dùng `Bootstrap` + `NioDatagramChannel`, xử lý `DatagramPacket` có địa chỉ nguồn/đích. Datagram có ranh giới nhưng **có thể mất, đến sai thứ tự hoặc trùng**; ứng dụng phải tự bổ sung cơ chế tin cậy nếu cần. Khi xử lý payload reference-counted, vẫn phải tuân thủ quy tắc giải phóng.

### 7.4. Kiểm thử handler độc lập

`EmbeddedChannel` giúp kiểm tra thứ tự handler, ranh giới frame, kết quả decode/encode và lỗi giải phóng mà không cần chạy server socket. Ví dụ kiểm thử cùng một dòng bị chia làm hai lần nhận (minh họa dùng JUnit 5):

~~~java
@Test
void ghepHaiLanNhanThanhMotDong() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LineBasedFrameDecoder(64),
        new StringDecoder(StandardCharsets.UTF_8));
    try {
        assertFalse(channel.writeInbound(
            Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8)));
        assertTrue(channel.writeInbound(
            Unpooled.copiedBuffer("chao\n", StandardCharsets.UTF_8)));
        assertEquals("xin chao", channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Các lớp `EmbeddedChannel`, `Unpooled`, `LineBasedFrameDecoder`, `StringDecoder` và `StandardCharsets` được import tương ứng; `@Test` cùng `assertFalse/assertTrue/assertEquals` thuộc JUnit 5. Bài test quan trọng vì nó xác nhận **không giả định một lần đọc là một thông điệp**.

## 8. Lộ trình học: 8 chặng có đầu ra kiểm chứng

Đi theo thứ tự dưới đây, chỉ chuyển chặng khi tạo được sản phẩm và giải thích được đường đi dữ liệu. Thời lượng tùy nền tảng Java/NIO; có thể dành 1–3 buổi cho mỗi chặng, chặng kiểm thử và tải thường cần lâu hơn.

| Chặng | Trọng tâm cần hiểu | Bài thực hành | Dấu hiệu đã đạt |
| --- | --- | --- | --- |
| **1. Nền tảng I/O** | TCP stream, UDP datagram, blocking vs non-blocking, selector, executor. | Viết client TCP Java đơn giản hoặc phân tích một TCP echo đã có. | Giải thích được vì sao TCP có hiện tượng gộp/chia lần nhận. |
| **2. Khung Netty** | Bootstrap, boss/worker, EventLoop, Channel, ChannelFuture, shutdown. | Chạy line-echo server và một client Netty. | Chỉ ra được callback chạy ở đâu và cách xử lý bind/connect thất bại. |
| **3. Pipeline và codec** | Inbound/outbound, ctx, framing, decoder/encoder, giới hạn độ dài. | Thêm giao thức length-prefixed cho request/response. | Test được frame bị chia nhỏ, gộp, sai độ dài và vượt giới hạn. |
| **4. Bộ nhớ và ownership** | ByteBuf indices, pooled buffer, refCnt, release/retain, derived buffer. | Viết handler với `ByteBuf`; cố ý tạo leak trong môi trường học rồi sửa. | Không còn double-release hoặc buffer bị giữ sau khi đóng kết nối. |
| **5. Bất đồng bộ và khả năng chịu tải** | Future listener, offload blocking work, timeout, writability, watermarks. | Giới hạn tốc độ phản hồi khi client đọc chậm; thử tải nhiều kết nối. | Hàng đợi không tăng vô hạn, event loop vẫn phản hồi các client khác. |
| **6. Bảo mật kênh truyền** | SslContext/SslHandler, certificate, handshake, limits, logging an toàn. | Bật TLS cho TCP service bằng chứng chỉ thử nghiệm phù hợp. | Phân biệt lỗi handshake và lỗi ứng dụng; từ chối kết nối/cấu hình không hợp lệ. |
| **7. Transport và độ tin cậy** | TCP vs UDP, địa chỉ nguồn/đích, retransmission ở tầng ứng dụng nếu cần. | Xây UDP echo và thử mất/đảo thứ tự gói trong kiểm thử. | Diễn giải được yêu cầu độ tin cậy trước khi chọn transport. |
| **8. Kiểm thử và vận hành** | EmbeddedChannel, test lỗi, leak detection, metrics, graceful shutdown. | Viết bộ test codec/handler và chạy kịch bản quá tải, ngắt kết nối. | Có test edge case, kế hoạch quan sát hệ thống và kịch bản tắt server sạch. |

**Ba dự án nhỏ theo mức độ khó:**

1. **Line chat 1-1:** server TCP truyền chuỗi UTF-8 theo dòng, có giới hạn kích thước và báo lỗi; mục tiêu là nắm startup, pipeline và handler.
2. **Binary request/response:** length-prefix + request ID + timeout + decoder/encoder riêng; mục tiêu là framing, ByteBuf ownership và ChannelFuture.
3. **Dịch vụ chịu tải có TLS:** giới hạn message, channel writability, ứng dụng đọc chậm, unit test bằng EmbeddedChannel và đo latency; mục tiêu là thiết kế sản phẩm gần thực tế.

Để đánh giá đúng năng lực, với mỗi dự án hãy lưu lại **sơ đồ inbound/outbound**, các tình huống lỗi đã thử, ai sở hữu `ByteBuf` ở từng bước và vì sao mã trong callback không chặn event loop.

## 9. Bộ câu hỏi tự kiểm tra

1. Nếu 100 kết nối được đăng ký vào cùng một `EventLoop`, điều gì xảy ra khi một handler `Thread.sleep(5000)`?
2. Client gọi hai lần `writeAndFlush()`, server có chắc nhận hai lần `channelRead()` không? Hãy nêu ít nhất hai cách phân khung.
3. Handler dùng `SimpleChannelInboundHandler<ByteBuf>` và chuyển chính `ByteBuf` sang outbound write; vì sao cần cân nhắc `retain()`?
4. Khi `Channel.isWritable()` là false, vì sao việc tiếp tục tạo và gửi message có thể làm bộ nhớ tăng không giới hạn?
5. Sự khác nhau giữa `ctx.writeAndFlush()` và `channel.writeAndFlush()` ảnh hưởng thế nào đến outbound encoder?
6. Có thể dùng `EmbeddedChannel` để chứng minh “một frame bị chia ở hai lần nhận vẫn giải mã đúng” bằng cách nào?
7. Vì sao UDP có ranh giới datagram nhưng vẫn không thể mặc định phù hợp với tác vụ yêu cầu giao hàng chính xác?

**Tiêu chí tự đánh giá:** nếu giải thích được bằng sơ đồ luồng sự kiện, chạy được echo có giới hạn frame và viết được test cho dữ liệu bị chia nhỏ, bạn đã đủ nền để học sâu về ByteBuf, backpressure và TLS.

## 10. Tài liệu tham khảo chính thức

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): nền tảng Channel, pipeline, EventLoop, handler và echo server.
- [Reference counted objects](https://netty.io/wiki/reference-counted-objects.html): vòng đời ByteBuf, chuyển quyền sở hữu và tránh memory leak.
- [Netty 4.x ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): chỉ số đọc/ghi, slice, retain và release.
- [Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html): future, writability và trạng thái kết nối.
- [EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): cách kiểm thử pipeline.
- [Netty example index](https://netty.io/wiki/index.html): tham khảo các ví dụ Echo, Discard, Telnet, UDP và SecureChat.

*Lưu ý khi áp dụng:* API và dependency cụ thể phải khớp với dòng phiên bản Netty mà dự án sử dụng. Bài này dùng khái niệm và ví dụ của dòng Netty 4.x để xây dựng nền tảng, không ấn định một phiên bản patch cụ thể.
