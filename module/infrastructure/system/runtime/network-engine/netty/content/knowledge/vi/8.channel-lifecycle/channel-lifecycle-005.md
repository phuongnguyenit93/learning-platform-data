# channelRead và channelReadComplete

Khi Netty nhận dữ liệu từ socket, hai callback thường xuất hiện cạnh nhau trong một `ChannelInboundHandler`: **`channelRead(ctx, msg)`** và **`channelReadComplete(ctx)`**. Chúng xử lý hai việc khác nhau. `channelRead` thông báo **một message đã được chuyển đến handler**, còn `channelReadComplete` thông báo **một đợt đọc I/O hiện tại đã kết thúc**. Điều quan trọng nhất là: **kết thúc đợt đọc không đồng nghĩa đã nhận đủ một request hay một frame TCP**.

Bài thuộc chương **Channel và vòng đời** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Phân biệt rõ hai callback này sẽ giúp xây dựng client/server mạng bất đồng bộ, hiểu cách `EventLoop` đưa dữ liệu qua `ChannelPipeline` và codec TCP/UDP, thiết kế flush/backpressure, quản lý vòng đời `ByteBuf` và reference counting, xử lý TLS và kiểm thử đúng bằng `EmbeddedChannel`. Những callback này phải kết thúc nhanh để không chặn các Channel cùng EventLoop.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả hợp đồng của `channelRead` và `channelReadComplete` và giải thích vì sao **một đợt đọc**, **một lần gọi `channelRead`**, **một frame** và **một request nghiệp vụ** là những khái niệm khác nhau.
2. Theo dõi cách Netty chuyển dữ liệu từ socket qua frame decoder, message decoder và business handler.
3. Biết lúc nào cần gọi `ctx.fireChannelRead(msg)` và `ctx.fireChannelReadComplete()` để chuyển tiếp sự kiện trong pipeline.
4. Dùng `ctx.write(...)` trong `channelRead` và `ctx.flush()` tại `channelReadComplete` khi muốn gom phản hồi của một đợt đọc.
5. Hiểu mối liên hệ giữa `AUTO_READ`, `ctx.read()`, `channelReadComplete` và việc điều tiết tải.
6. Kiểm thử frame bị chia/gộp, số callback và outbound message bằng `EmbeddedChannel`.
7. Nhận diện lỗi thường gặp: chờ đủ request ngay trong callback, release nhầm `ByteBuf`, coi `channelReadComplete` là EOF, flush không đúng thời điểm và chặn EventLoop.

**Kiến thức nền:** Java thread/executor, TCP là dòng byte, Netty `Channel`, `EventLoop`, `ChannelPipeline` và khái niệm inbound/outbound handler. Ví dụ sử dụng các API thuộc dòng Netty 4.x.

## 2. Hai callback có ý nghĩa gì?

Trong Netty, `ChannelInboundHandler` định nghĩa các phương thức nhận sự kiện inbound. Hai phương thức trọng tâm có dạng:

~~~java
void channelRead(ChannelHandlerContext ctx, Object msg) throws Exception;

void channelReadComplete(ChannelHandlerContext ctx) throws Exception;
~~~

| Đặc điểm | `channelRead(ctx, msg)` | `channelReadComplete(ctx)` |
| --- | --- | --- |
| Điều được thông báo | Một **message** đã được đưa tới vị trí handler này | **Đợt đọc hiện tại** của Channel đã kết thúc ở vị trí xử lý sự kiện |
| Có đối số chứa dữ liệu? | Có: `msg` | Không |
| Có thể được gọi bao nhiêu lần? | 0, 1 hoặc nhiều lần tùy dữ liệu và handler trước đó | Thường là một sự kiện hoàn tất sau một đợt đọc; không gắn 1:1 với một request |
| Message trong handler là gì? | Có thể là `ByteBuf` thô, frame, `String`, đối tượng nghiệp vụ, `DatagramPacket`... | Không mang message; chỉ báo một mốc trong luồng inbound |
| Bảo đảm đủ một request TCP? | **Không**, trừ khi handler trước đã bảo đảm framing | **Không** |
| Bảo đảm peer đã đóng? | **Không** | **Không**, sự kiện đóng được phản ánh qua trạng thái/vòng đời khác |
| Thường được dùng để | Quan sát, xử lý hoặc chuyển tiếp message | Gom flush, cập nhật số liệu theo đợt, điều phối một lần `read()` tiếp theo khi ở chế độ đọc thủ công |
| Cần chuyển tiếp khi dùng adapter? | `ctx.fireChannelRead(msg)` nếu còn handler phải nhận message | `ctx.fireChannelReadComplete()` nếu còn handler phải nhận sự kiện hoàn tất |

Một `ChannelInboundHandlerAdapter` mặc định chuyển tiếp những callback này, còn khi bạn **override** chúng, bạn phải quyết định rõ ràng cách chuyển tiếp. Chuyển message cho handler sau thường đồng nghĩa bàn giao quyền sở hữu của message reference-counted; không đồng thời release cùng tham chiếu đó.

### 2.1. “Message” không có nghĩa là “request”

Hãy xem pipeline sau:

~~~text
Socket TCP
    |
    v
RawByteObserver          -> channelRead(msg = ByteBuf thô)
    |
    v
LineBasedFrameDecoder    -> ghép byte tới newline
    |
    v
StringDecoder            -> channelRead(msg = ByteBuf đã phân khung)
    |
    v
BusinessHandler          -> channelRead(msg = String hoàn chỉnh)
~~~

Cùng một sự kiện I/O ở socket, mỗi tầng có thể **nhìn thấy kiểu và số message khác nhau**:

- `RawByteObserver` nhận những `ByteBuf` do transport phát ra, chưa chắc chứa trọn một dòng.
- `LineBasedFrameDecoder` có thể giữ byte trong bộ đệm tích lũy, **không phát message mới** nếu chưa gặp newline; hoặc phát nhiều frame khi đủ dữ liệu.
- `StringDecoder` chuyển từng frame thành `String`.
- Business handler chỉ nhận String theo ranh giới do decoder xác định. Nó vẫn phải validate nội dung nghiệp vụ, quyền truy cập và kích thước cho phép.

Vì vậy, khi hỏi “`channelRead` chạy bao nhiêu lần?”, hãy nói rõ **ở handler nào và đang xét kiểu message nào**.

## 3. Đợt đọc I/O (read cycle) khác request TCP ra sao?

Trong Java NIO, `Selector` phát tín hiệu khi socket có khả năng đọc. `EventLoop` của Netty điều phối việc đọc dữ liệu và phát sự kiện inbound vào pipeline. Trong một lượt xử lý đọc, Netty có thể đọc một hoặc nhiều phần byte và phát nhiều `channelRead`, sau đó phát `channelReadComplete` để báo đợt đọc kết thúc.

~~~mermaid
sequenceDiagram
    autonumber
    participant OS as Kernel / TCP socket
    participant Loop as Netty EventLoop
    participant Frame as Frame decoder
    participant App as Business handler
    OS-->>Loop: Socket readable
    Loop->>Frame: channelRead(ByteBuf #1: "HE")
    Note over Frame: Chưa có newline,<br/>tích lũy byte
    Loop->>Frame: channelRead(ByteBuf #2: "LLO\n")
    Frame->>App: channelRead(String "HELLO")
    Loop->>Frame: channelReadComplete()
    Frame->>App: channelReadComplete()
    Note over App: Complete của đợt đọc,<br/>không phải kết thúc TCP stream
~~~

Đây là **một kịch bản minh họa**, không phải cam kết rằng Netty sẽ chia byte thành đúng hai phần hay đúng một đợt. Kernel, transport, kích thước receive buffer, `RecvByteBufAllocator`, cấu hình đọc và cách decoder phát message đều có thể làm số lần gọi khác đi.

### 3.1. Bốn mốc không đồng nhất

| Mốc | Ví dụ | Có thể kết luận gì? |
| --- | --- | --- |
| **I/O readiness** | Selector báo socket có thể đọc | Có thể thử đọc; chưa biết đã đủ frame hay chưa |
| **Netty `channelRead` tại handler thô** | Nhận `ByteBuf` chứa `"HEL"` | Có byte; chưa biết message ứng dụng đã đủ hay chưa |
| **`channelReadComplete`** | Đợt đọc được đánh dấu hoàn tất | Hiện tại không có thêm message được phát trong đợt đó; kết nối vẫn có thể tiếp tục đọc |
| **Frame decoder phát message** | Nhận đủ `"HELLO\n"` | Đã đủ một frame theo giao thức; việc validate nghiệp vụ còn ở bước sau |

Không có quan hệ 1:1 giữa các mốc. Một đợt đọc có thể:

- Phát **0 message nghiệp vụ**: chỉ nhận một phần frame.
- Phát **1 message nghiệp vụ**: đủ một frame.
- Phát **nhiều message nghiệp vụ**: bộ đệm chứa nhiều frame.
- Hoàn tất khi kết nối **vẫn đang mở**, sẽ tiếp tục đọc trong các đợt sau.

### 3.2. Minh họa: một request trải qua nhiều readComplete

Giao thức kết thúc bằng newline; client gửi `HELLO\n` theo từng phần:

| Đợt | Byte mới đến | Decoder đang tích lũy | `channelRead` tại business handler | `channelReadComplete` |
| --- | --- | --- | --- | --- |
| 1 | `"HE"` | `"HE"` | Không | Có thể có sau đợt đọc 1 |
| 2 | `"LL"` | `"HELL"` | Không | Có thể có sau đợt đọc 2 |
| 3 | `"O\n"` | Đủ dòng | `"HELLO"` (1 lần) | Có thể có sau đợt đọc 3 |

Nếu backend gắn nhầm “mỗi `channelReadComplete` = một request” thì sẽ xử lý ba lần, trong đó hai lần dữ liệu chưa hoàn chỉnh. Cách đúng là **để frame decoder quyết định thời điểm đủ thông điệp**, còn `channelReadComplete` dùng cho công việc gắn với ranh giới đọc I/O.

### 3.3. Minh họa ngược lại: nhiều request trong một đợt

Nếu một `ByteBuf` chứa `"ONE\nTWO\n"`, `LineBasedFrameDecoder` có thể phát hai `String` ở handler nghiệp vụ:

~~~text
Transport:          channelRead(ByteBuf("ONE\nTWO\n"))
Frame decoder:      channelRead(String("ONE"))
                    channelRead(String("TWO"))
Read cycle end:     channelReadComplete()
~~~

Số callback thô, số message đã decode và số `channelReadComplete` không cần bằng nhau. Đừng dùng số sự kiện `channelReadComplete` để thống kê request; đếm **message hoàn chỉnh tại tầng nghiệp vụ**.

## 4. Quan hệ với vòng đời Channel

`channelRead` và `channelReadComplete` nằm trong nhóm inbound events, song cần phân biệt với các sự kiện vòng đời:

| Sự kiện | Ý nghĩa |
| --- | --- |
| `channelRegistered` | Channel đã được đăng ký với một `EventLoop` |
| `channelActive` | Channel trở thành active theo transport |
| `channelRead` | Nhận một message tại vị trí handler |
| `channelReadComplete` | Kết thúc một đợt đọc; kết nối chưa chắc đóng |
| `userEventTriggered` | Nhận sự kiện do handler/ứng dụng phát, ví dụ idle event |
| `exceptionCaught` | Một exception được chuyển qua pipeline |
| `channelInactive` | Channel không còn active |
| `channelUnregistered` | Channel được gỡ đăng ký khỏi EventLoop |

**EOF** hoặc đóng kết nối không được biểu diễn bằng việc tự suy đoán từ `channelReadComplete`. Khi peer đóng chiều ghi của TCP, xử lý half-close/full-close phụ thuộc cấu hình Channel và transport; với chế độ đóng thông thường, ứng dụng quan sát `channelInactive` khi Channel không còn active. Nếu dùng half-closure, Netty có những sự kiện trạng thái riêng như `ChannelInputShutdownEvent`, tùy API/cấu hình. Không gắn logic “đã hết request/đóng luồng” vào `channelReadComplete`.

**Bắt tay TLS** cũng là một quá trình riêng: TCP `channelActive` và `channelReadComplete` không chứng minh `SslHandler.handshakeFuture()` đã thành công, không chứng minh đã có plaintext hoàn chỉnh và càng không chứng minh đã xử lý xong request nghiệp vụ.

## 5. Chuyển tiếp hai sự kiện đúng cách trong pipeline

Khi viết `ChannelInboundHandlerAdapter`, callback bạn override có thể ngăn handler sau nhận được sự kiện nếu không chuyển tiếp.

### 5.1. Handler quan sát byte nhưng không giữ chúng

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ReadCycleTrace extends ChannelInboundHandlerAdapter {
    // Instance riêng cho từng Channel: giữ số liệu theo đợt đọc.
    private int rawMessagesInCycle;
    private int rawBytesInCycle;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        rawMessagesInCycle++;

        if (msg instanceof ByteBuf) {
            rawBytesInCycle += ((ByteBuf) msg).readableBytes();
        }

        // Bàn giao message cho handler tiếp theo.
        ctx.fireChannelRead(msg);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        System.out.printf(
            "channel=%s thread=%s rawMessages=%d rawBytes=%d%n",
            ctx.channel().id().asShortText(),
            Thread.currentThread().getName(),
            rawMessagesInCycle,
            rawBytesInCycle
        );

        rawMessagesInCycle = 0;
        rawBytesInCycle = 0;

        // Cho các handler phía sau biết đã kết thúc đợt đọc.
        ctx.fireChannelReadComplete();
    }
}
~~~

Handler này được đặt **trước frame decoder**, nên `rawMessagesInCycle` đếm `ByteBuf` thô của transport. Nó không đo số request. Nếu đặt sau decoder, cùng tên field sẽ đo một loại message khác, nên phải đổi tên metric cho đúng ý nghĩa.

Code `ctx.fireChannelRead(msg)` **chuyển quyền sở hữu** reference-counted message cho tầng sau; không thêm `msg.release()` sau lệnh đó. Nếu handler tiêu thụ hoàn toàn một `ByteBuf` mà không forward, nó phải giải phóng tham chiếu đúng cách, thường bằng `ReferenceCountUtil.release(msg)` trong `finally`. Các handler nhận `String` không cần release String theo kiểu ByteBuf.

**Lưu ý hiệu năng:** `System.out.printf()` là logging đồng bộ, chỉ phù hợp demo. Trong môi trường tải cao nó có thể chặn EventLoop và làm các Channel khác cùng worker chậm. Tăng metric bằng cơ chế nhẹ và điều chỉnh tần suất log.

### 5.2. Điều gì xảy ra nếu quên fireChannelReadComplete?

Giả sử một handler phía đầu pipeline override `channelReadComplete` nhưng không gọi `ctx.fireChannelReadComplete()`. Những handler phía sau **không nhìn thấy sự kiện hoàn tất** qua đường đó. Hậu quả có thể gồm:

- Business handler dùng `channelReadComplete` để `flush()` các write đã gom nên không flush, phản hồi bị chờ.
- Handler đếm số liệu theo lượt đọc không reset bộ đếm.
- Handler dùng manual read không được kích hoạt để tiếp tục đọc.
- Các handler theo dõi lifecycle/telemetry khó quan sát tiến trình đọc.

Bạn chỉ nên dừng sự kiện một cách chủ động nếu giao thức và các handler sau đã được thiết kế rõ ràng cho việc đó. Với handler quan sát hoặc xử lý thông thường, hãy **forward**.

### 5.3. Vì sao không forward rồi release?

Ví dụ sau sai:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    // Sai: tầng sau có thể đang dùng cùng reference-counted message.
    ReferenceCountUtil.release(msg);
}
~~~

Forward và release cùng một quyền sở hữu có thể gây `IllegalReferenceCountException` hoặc dữ liệu không hợp lệ ở decoder. Nếu cần dùng message ở một task bất đồng bộ ngoài callback, hãy xác định rõ ai sở hữu; có thể **copy có giới hạn** hoặc sử dụng `retain()` trước khi chuyển ownership bổ sung, rồi release tương ứng khi task kết thúc. Đừng dùng `channelReadComplete` như lý do để release các buffer bạn không sở hữu.

## 6. Gom write trong channelRead, flush khi channelReadComplete

Một ứng dụng có thể cần tạo nhiều phản hồi trong cùng đợt đọc. Gọi `ctx.writeAndFlush(...)` cho từng message có thể tạo nhiều flush riêng. Một lựa chọn là:

1. Trong mỗi `channelRead` đã decode, **`ctx.write(reply)`** để đưa phản hồi vào outbound pipeline nhưng chưa yêu cầu flush.
2. Khi nhận `channelReadComplete`, **`ctx.flush()`** để gửi những write còn đang chờ từ vị trí context đó.
3. Chuyển tiếp `channelReadComplete` nếu handler sau vẫn cần sự kiện.

~~~mermaid
sequenceDiagram
    participant Transport as Transport
    participant Decoder as Decoder
    participant Handler as Business handler
    participant Encoder as StringEncoder
    Transport->>Decoder: ByteBuf("A\nB\n")
    Decoder->>Handler: channelRead("A")
    Handler->>Encoder: ctx.write("ACK:A\n")
    Decoder->>Handler: channelRead("B")
    Handler->>Encoder: ctx.write("ACK:B\n")
    Transport->>Decoder: channelReadComplete()
    Decoder->>Handler: channelReadComplete()
    Handler->>Encoder: ctx.flush()
    Note over Encoder: Gửi phần write đang chờ<br/>theo đường outbound
~~~

**Phân biệt `write`, `flush` và `writeAndFlush`:**

| API | Ý nghĩa |
| --- | --- |
| `ctx.write(msg)` | Đưa message qua outbound handlers và xếp yêu cầu ghi; không tự yêu cầu flush ngay |
| `ctx.flush()` | Yêu cầu flush các write đã chờ trên đường outbound tương ứng |
| `ctx.writeAndFlush(msg)` | Tương đương yêu cầu write rồi flush từ cùng context |
| `ChannelFuture` của write | Theo dõi kết quả thao tác ghi; một write chưa flush có thể chưa hoàn tất, và success không phải ACK nghiệp vụ |

Việc **flush một lần** không bảo đảm đúng một syscall hoặc một packet TCP; Netty, kernel và TCP quyết định cách chia/gộp byte khi gửi. Mục đích chính là giảm các lần gọi flush không cần thiết, đồng thời bảo đảm write của đợt đọc có điểm được đẩy đi.

**Giới hạn quan trọng:** Nếu ứng dụng ghi phản hồi **ngoài đợt đọc**, ví dụ callback của database hoàn tất sau đó một giây, `channelReadComplete` có thể đã xảy ra từ lâu. Trong trường hợp ấy, hãy gọi `writeAndFlush()` tại lúc kết quả sẵn sàng, hoặc thiết kế cơ chế flush khác rõ ràng; **không đợi một readComplete tương lai để gửi kết quả**.

### 6.1. Business handler gom phản hồi theo đợt

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class BatchReplyHandler extends SimpleChannelInboundHandler<String> {
    private int messagesInCycle;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        messagesInCycle++;

        ctx.write("ACK:" + request + "\n")
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        if (messagesInCycle > 0) {
            // Các phản hồi đã được write trong đợt đọc này.
            ctx.flush();
        }

        messagesInCycle = 0;
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Demo: log có kiểm soát ở production.
        cause.printStackTrace();
        ctx.close();
    }
}
~~~

`SimpleChannelInboundHandler<String>` tiêu thụ các String đã decode. Nó mặc định hỗ trợ auto-release cho message mà nó xử lý; String không phải một `ReferenceCounted` object nên không có bộ đếm tham chiếu cần release. Nếu đổi thành `SimpleChannelInboundHandler<ByteBuf>` để echo chính buffer, phải xem lại `retain()` và ownership khi ghi outbound.

**Giới hạn của cách gom này:** Khi xử lý error/close/timeout trước khi tới sự kiện flush, write có thể chưa được gửi. Cần chính sách cho trường hợp close sớm hoặc event bị dừng. Không giữ hàng đợi vô hạn; kiểm soát kích thước phản hồi và backpressure.

## 7. Ví dụ hoàn chỉnh: TCP line server quan sát hai callback

Server minh họa dưới đây:

- Lắng nghe `127.0.0.1:9000`.
- Tạo pipeline riêng cho mỗi kết nối bằng `ChannelInitializer`.
- Quan sát `channelRead` thô và `channelReadComplete` bằng `ReadCycleTrace`.
- Tách frame theo newline, decode UTF-8 và xử lý String.
- Gọi `write` trong business handler, rồi `flush` khi `channelReadComplete` tới.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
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

public final class ReadCallbacksEchoServer {

    private static final class CycleTrace
            extends ChannelInboundHandlerAdapter {
        private int readEvents;
        private int byteCount;

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            readEvents++;
            if (msg instanceof ByteBuf) {
                byteCount += ((ByteBuf) msg).readableBytes();
            }
            ctx.fireChannelRead(msg); // Không release phần sở hữu đã chuyển.
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            System.out.printf("channel=%s reads=%d bytes=%d thread=%s%n",
                ctx.channel().id().asShortText(),
                readEvents,
                byteCount,
                Thread.currentThread().getName());

            readEvents = 0;
            byteCount = 0;
            ctx.fireChannelReadComplete();
        }
    }

    private static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        private int messageCount;

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            messageCount++;
            ctx.write("ACK:" + line + "\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            if (messageCount > 0) {
                ctx.flush();
            }
            messageCount = 0;
            ctx.fireChannelReadComplete();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace(); // Demo only.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("cycleTrace", new CycleTrace())
                            .addLast("frame", new LineBasedFrameDecoder(1024))
                            .addLast("decode", new StringDecoder(
                                StandardCharsets.UTF_8))
                            .addLast("encode", new StringEncoder(
                                StandardCharsets.UTF_8))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel(); // Chặn main để đợi bind; không chặn I/O.
            System.out.println("Listening at 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.1. Tại sao thứ tự handler như vậy?

| Vị trí | Handler | Điều nó thấy hoặc thực hiện |
| --- | --- | --- |
| 1 | `CycleTrace` | Đọc `ByteBuf` do transport phát ra, quan sát read cycle |
| 2 | `LineBasedFrameDecoder` | Ghép byte cho đến khi đủ dòng (tối đa 1.024 byte frame) |
| 3 | `StringDecoder` | Chuyển frame `ByteBuf` thành `String` |
| 4 | `StringEncoder` | Outbound handler mã hóa phản hồi String thành byte; inbound đi qua vị trí này mà không bị xử lý |
| 5 | `ReplyHandler` | Nhận String hoàn chỉnh, gọi `ctx.write` rồi `ctx.flush` ở cuối đợt |

`ReplyHandler` viết từ context của chính nó; outbound sự kiện đi ngược về head nên sẽ **đi qua `StringEncoder` nằm phía trước handler**. `channel.writeAndFlush(...)` nếu gọi trực tiếp từ Channel lại bắt đầu từ cuối pipeline. Điểm xuất phát outbound là một phần quan trọng khi sắp xếp handler.

### 7.2. Quan sát bằng hai TCP client

Trong môi trường đã có Netty dependency, chạy server. Dùng client TCP hỗ trợ gửi dòng, ví dụ `nc 127.0.0.1 9000` nếu hệ điều hành có netcat.

Nhập:

~~~text
PING
ACK:PING
HELLO
ACK:HELLO
~~~

Đây là **phiên tương tác minh họa**, không phải output đã chạy đo thực tế. Hãy lưu ý `CycleTrace` có thể ghi một hoặc nhiều read events cho các dòng này tùy kernel và cách bạn nhập; không được kỳ vọng hai dòng luôn tương ứng đúng hai `channelReadComplete`.

Để quan sát sự phân mảnh, dùng client tự viết gửi `"HE"`, đợi một khoảng, rồi gửi `"LLO\n"`. Handler nghiệp vụ chỉ trả `ACK:HELLO` khi frame đủ. EventLoop vẫn có thể phát `channelReadComplete` sau phần `"HE"`, nhưng decoder chưa phát String.

**Không áp đặt thời gian:** TCP có thể gộp hai phần nếu chúng đến gần nhau. Muốn tái hiện tình huống chia/gộp một cách xác định, dùng `EmbeddedChannel` ở phần kiểm thử.

## 8. channelReadComplete và chế độ đọc thủ công

Netty thường bật **`AUTO_READ`**, nghĩa là Channel tự tiếp tục đọc theo cơ chế transport. Nếu tắt `AUTO_READ`, ứng dụng có thể yêu cầu một đợt đọc bằng `ctx.read()` / `channel.read()`. Khi kết thúc đợt đó, `channelReadComplete` là một vị trí hữu ích để quyết định có yêu cầu đọc tiếp hay tạm dừng.

~~~mermaid
flowchart TD
    Start["AUTO_READ = false"] --> Read["Application gọi ctx.read()"]
    Read --> IO["Netty thực hiện một đợt đọc I/O"]
    IO --> Messages["0..N channelRead(...)"]
    Messages --> Complete["channelReadComplete()"]
    Complete --> Allowed{"Còn ngân sách xử lý / đọc tiếp?"}
    Allowed -->|"Có"| Read
    Allowed -->|"Chưa"| Pause["Không gọi read()<br/>chờ điều kiện resume"]
    Pause --> Resume["Backend xong hoặc queue giảm"]
    Resume --> Read
~~~

**Không nhầm `ctx.read()` với “đọc đúng một byte” hoặc “đọc đúng một request”.** Nó yêu cầu Netty khởi động một lượt đọc theo semantics của transport; số message được phát có thể khác nhau. `channelReadComplete` cũng không có nghĩa mọi peer sẽ “gửi xong request” tại thời điểm đó.

### 8.1. Ví dụ ReadController (khung minh họa)

Nếu muốn tự điều tiết số lần đọc, có thể cấu hình `AUTO_READ` cho child Channel:

~~~java
bootstrap.childOption(ChannelOption.AUTO_READ, false);

// Handler ở đầu pipeline của child Channel.
final class ReadController extends ChannelInboundHandlerAdapter {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        ctx.fireChannelActive();
        ctx.read(); // Bắt đầu lượt đọc đầu tiên.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        ctx.fireChannelReadComplete();

        // canReadMore() do ứng dụng định nghĩa theo pending requests,
        // queue có giới hạn, tài nguyên sẵn có và chính sách overload.
        if (canReadMore(ctx)) {
            ctx.read(); // Yêu cầu lượt đọc tiếp, không chặn thread.
        }
    }
}
~~~

Đoạn code này là **mẫu vị trí callback**, chưa phải class chạy độc lập: `canReadMore(ctx)` là hàm chính sách phải triển khai, có thể dựa vào số request đang xử lý. Chỉ bật lại đọc khi policy cho phép; nếu tạm dừng, cần cơ chế **resume bằng một lệnh `read()` sau này** (khi backend xong, queue giảm hoặc Channel writable trở lại), nếu không kết nối có thể đứng mãi.

**Điểm phân biệt backpressure:** `Channel.isWritable()` thường phản ánh khả năng ghi và mức hàng đợi outbound; nó không phải điều kiện đầy đủ để quyết định lượng công việc inbound. Khi dùng `AUTO_READ=false`, hãy cân nhắc cả số request đang chờ và năng lực xử lý nghiệp vụ. Không thể thay thế chính sách điều tiết bằng vòng `while(!isWritable())` trong EventLoop.

### 8.2. Đọc thủ công và decoder

Khi TCP frame chưa đủ, `LineBasedFrameDecoder` có thể giữ byte mà chưa phát business message, rồi `channelReadComplete` vẫn được gửi. Nếu bạn quyết định **chỉ gọi `ctx.read()` tiếp khi đã xử lý xong một business message**, kết nối có thể bị kẹt vì decoder không bao giờ nhận phần byte cuối để hoàn tất message. Chính sách manual read cần tính cả tình huống **chưa đủ frame**, timeout, client gửi chậm và số byte tích lũy. Đó là một lý do nên bắt đầu bằng `AUTO_READ` mặc định, chỉ bật manual read sau khi đã có cơ chế resume và quan sát.

## 9. ByteBuf ownership và xử lý lỗi ở hai callback

### 9.1. Khi nhận ByteBuf

Với `ChannelInboundHandlerAdapter`, bạn chịu trách nhiệm về message nếu tiêu thụ nó. Hai lựa chọn cơ bản:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Lựa chọn 1: chuyển tiếp sang handler khác.
    ctx.fireChannelRead(msg); // Không release cùng ownership đã chuyển.
}
~~~

Hoặc:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Lựa chọn 2: tiêu thụ message tại đây, không chuyển tiếp.
    try {
        consumeMessage(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

Ở lựa chọn thứ hai, `consumeMessage` là hàm ứng dụng tự định nghĩa. Import `io.netty.util.ReferenceCountUtil` và xử lý cả lỗi/đóng Channel phù hợp. Nếu là `SimpleChannelInboundHandler<ByteBuf>`, mặc định handler tự auto-release sau `channelRead0()`; không tự gọi `release()` lần nữa trừ khi bạn chủ động thay đổi cơ chế sở hữu.

### 9.2. channelReadComplete không mang buffer

Không có đối số `msg` ở `channelReadComplete`. Vì thế **không dùng callback này để “release buffer cuối cùng Netty vừa đọc”** nếu bạn không tự sở hữu một tham chiếu rõ ràng. Trường hợp decoder tích lũy partial frame, byte tích lũy thuộc vòng đời decoder; việc bạn thấy một `channelReadComplete` không cho phép truy cập hoặc giải phóng nó tùy tiện.

Nếu cần giữ `ByteBuf` trong một field của handler hoặc chuyển qua executor để xử lý sau callback, thiết kế quyền sở hữu và đường `release()` khi hoàn tất, hủy, timeout, ngoại lệ hoặc Channel đóng. Một `ChannelHandler` có state cho từng kết nối nên được tạo riêng trong `ChannelInitializer`, tránh share không an toàn giữa nhiều Channel.

### 9.3. Khi có exception trước readComplete

Nếu handler ném exception giữa đợt xử lý, hoặc Channel đóng, ứng dụng phải có cơ chế xử lý write/flush, lỗi và cleanup phù hợp; **đừng dựa tuyệt đối vào giả định một callback thành công luôn chắc chắn được theo sau bởi `channelReadComplete` đúng như mình mong đợi**. Gửi phản hồi lỗi hoặc đóng kết nối là một chính sách nghiệp vụ riêng; các write chưa flush có thể chưa được chuyển đi.

Một handler có thể dùng `exceptionCaught` để ghi nhận lỗi, hủy tác vụ còn lại và đóng Channel khi thích hợp. Với `ChannelFuture`, dùng listener để theo dõi kết quả bất đồng bộ; **không gọi `future.sync()` trong EventLoop** để chờ phản hồi.

## 10. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép phát sự kiện inbound vào pipeline bằng `writeInbound(...)` và quan sát outbound bằng `readOutbound()` mà không cần socket thật. Đây là cách kiểm tra rõ ràng:

- Một message chia làm nhiều lần `writeInbound` có thể tạo nhiều sự kiện `channelReadComplete` nhưng **chỉ một** business message khi đủ frame.
- Hai frame được truyền trong **một lần `writeInbound` có nhiều input** có thể tạo hai business message và một sự kiện readComplete do API mô phỏng.
- Handler gom write và flush tại readComplete có thực sự tạo đúng phản hồi đã mã hóa hay không.

Lưu ý: số readComplete trong `EmbeddedChannel` phản ánh **cách test phát sự kiện**, không đại diện cho số lần đọc của kernel hoặc số packet TCP thực tế.

### 10.1. Test callback và flush với JUnit 5

Ví dụ hoàn chỉnh dưới đây dùng một business handler đếm số message và số lượt `channelReadComplete`. Mỗi `writeInbound(...)` của `EmbeddedChannel` mô phỏng một đợt event (các đối số được truyền qua pipeline trước khi phát readComplete).

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReadCallbacksTest {

    static final class CountingHandler
            extends SimpleChannelInboundHandler<String> {
        int messages;
        int completedReadCycles;
        int messagesInCycle;

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String msg) {
            messages++;
            messagesInCycle++;
            ctx.write("ACK:" + msg + "\n");
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            completedReadCycles++;
            if (messagesInCycle > 0) {
                ctx.flush();
            }
            messagesInCycle = 0;
            ctx.fireChannelReadComplete();
        }
    }

    static EmbeddedChannel newChannel(CountingHandler handler) {
        return new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            handler
        );
    }

    static ByteBuf bytes(String value) {
        return Unpooled.copiedBuffer(value, StandardCharsets.UTF_8);
    }

    @Test
    void partialFrameCanHaveReadCompleteWithoutBusinessMessage() {
        CountingHandler h = new CountingHandler();
        EmbeddedChannel ch = newChannel(h);

        try {
            assertFalse(ch.writeInbound(bytes("HE")));
            assertEquals(0, h.messages);
            assertEquals(1, h.completedReadCycles);
            assertNull(ch.readOutbound());

            assertFalse(ch.writeInbound(bytes("LLO\n")));
            assertEquals(1, h.messages);
            assertEquals(2, h.completedReadCycles);

            ByteBuf reply = ch.readOutbound();
            assertNotNull(reply);
            try {
                assertEquals("ACK:HELLO\n",
                    reply.toString(StandardCharsets.UTF_8));
            } finally {
                reply.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesCanBeProcessedInOneSimulatedReadCycle() {
        CountingHandler h = new CountingHandler();
        EmbeddedChannel ch = newChannel(h);

        try {
            assertFalse(ch.writeInbound(bytes("ONE\n"), bytes("TWO\n")));
            assertEquals(2, h.messages);
            assertEquals(1, h.completedReadCycles);

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals("ACK:ONE\n",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("ACK:TWO\n",
                    second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Giải thích các assertion:**

- `writeInbound(...)` trả `false` ở đây vì không còn message nào nằm trong **inbound queue của EmbeddedChannel**: `CountingHandler` đã tiêu thụ toàn bộ String. Giá trị `false` **không có nghĩa không tạo outbound reply**.
- Sau `bytes("HE")`, decoder giữ partial frame và business handler chưa nhận String. Tuy nhiên `completedReadCycles` tăng theo sự kiện hoàn tất do test phát.
- Sau `bytes("LLO\n")`, decoder phát một String và handler ghi phản hồi; `channelReadComplete` gọi flush để xuất outbound.
- Khi truyền hai `ByteBuf` trong **cùng một lời gọi** `writeInbound`, test mô phỏng việc phát hai message thô trước một readComplete; business handler nhận hai String.
- `readOutbound()` trả các `ByteBuf` do encoder tạo. Test là bên nhận ownership và phải `release()` chúng. `finishAndReleaseAll()` giải phóng message còn giữ lại trong Channel giả lập.

Trong dự án thật, cần cấu hình Netty và JUnit 5 tương thích. Đoạn test minh họa hợp đồng pipeline; không phải phép đo thời gian của I/O thực.

### 10.2. Các test mở rộng

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Không có newline qua nhiều `writeInbound` | Có thể nhận readComplete nhưng chưa có business message |
| Hai dòng cùng một buffer `"A\nB\n"` | Có hai business message, không coi một read là một request |
| Một dòng dài hơn `maxFrameLength` | Decoder báo lỗi hoặc xử lý theo chính sách, không tích lũy vô hạn |
| Business handler quên `fireChannelReadComplete` | Handler sau không thấy readComplete; nếu phụ thuộc vào nó, flush/read bị ảnh hưởng |
| `AUTO_READ=false` | Không có bước đọc tiếp nếu không gọi read; cần test resume cho trường hợp frame thiếu |
| Handler chuyển tiếp ByteBuf | Không release lại phần ownership đã forward |
| Echo ByteBuf trong `SimpleChannelInboundHandler<ByteBuf>` | Retain khi giao thêm ownership cho outbound; không double-release |
| Backend hoàn tất sau readComplete | Reply được flush bằng callback kết quả, không chờ đợt đọc mới |
| Client đóng trong lúc task async đang chạy | Không ghi vào Channel đã đóng, không rò rỉ buffer |
| Backpressure | Queue và producer giảm tải khi `Channel.isWritable()==false` |

Để chứng minh cách Netty phân chia một **read cycle thật trên NIO transport**, cần integration test bằng socket thật, quan sát log của handler trước/ sau decoder và xác nhận dưới nhiều cách chia byte. `EmbeddedChannel` chỉ kiểm tra sự kiện mà test chủ động phát.

## 11. channelReadComplete, UDP và TLS: những bối cảnh dễ nhầm

### 11.1. UDP datagram

UDP **giữ ranh giới datagram**. `NioDatagramChannel` có thể nhận các `DatagramPacket`, mỗi packet chứa nội dung `ByteBuf` và địa chỉ người gửi/nhận. Với một đợt đọc, Netty có thể chuyển một hoặc nhiều datagram qua handler, sau đó phát `channelReadComplete`.

Đừng suy ra `channelReadComplete` nghĩa là “đã nhận xong phiên UDP của peer”: UDP không có phiên kết nối như TCP và một giao dịch ứng dụng có thể cần nhiều datagram. Ngoài ra, `DatagramPacket` là reference-counted; `SimpleChannelInboundHandler<DatagramPacket>` thường auto-release packet sau callback, còn handler forward phải bàn giao ownership đúng cách.

### 11.2. TCP có TLS

Với pipeline có `SslHandler`, byte thô có thể là **TLS ciphertext**. `SslHandler` giải mã và phát plaintext xuống các handler sau, sau đó frame decoder mới xác định message ứng dụng. Một `channelReadComplete` phía sau TLS vẫn **không chứng minh** đã hoàn thành TLS handshake hay request nghiệp vụ.

Để kiểm tra TLS sẵn sàng, dùng `SslHandler.handshakeFuture()` hoặc sự kiện handshake tương ứng. Không lấy `channelReadComplete` làm dấu xác nhận bảo mật hoặc authentication.

### 11.3. Channel vừa active hoặc vừa inactive

Một Channel có thể nhận `channelActive` trước khi bất kỳ request nào đến. Một read cycle có thể có rất ít byte, thậm chí không tạo message ở handler nghiệp vụ. Khi Channel inactive, phần frame chưa hoàn chỉnh có thể được xử lý theo logic decoder và chính sách protocol; không được dùng “đã có readComplete” làm bằng chứng frame hợp lệ.

## 12. Những lỗi thường gặp khi dùng hai callback

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| Request TCP bị mất một phần | Mỗi `channelRead` bị coi là nguyên request | Có framing decoder trước business handler |
| Một request bị xử lý nhiều lần | `channelReadComplete` được hiểu như kết thúc request | Đếm message đã decode, không đếm read cycles |
| Client không thấy phản hồi dù `ctx.write` đã được gọi | Quên flush hoặc chặn `fireChannelReadComplete` trên đường pipeline | Flush đúng đường outbound; forward readComplete khi cần |
| Một callback ghi sau backend xong nhưng reply không gửi | Chỉ flush trong readComplete đã xảy ra từ trước | Dùng `writeAndFlush` khi kết quả async hoàn tất |
| `IllegalReferenceCountException` | Forward rồi release, hoặc dùng buffer sau auto-release | Xác định ownership; retain/release đúng nhánh |
| CPU cao trong lúc chờ đủ frame | Spin trong `channelRead` thay vì đợi sự kiện tiếp theo | Decoder tích lũy byte và callback trả về EventLoop |
| Client khác chậm dù request rất nhỏ | Handler gọi DB sync, `sleep` hoặc logger chặn | Offload có giới hạn, API async và đo EventLoop lag |
| `AUTO_READ=false` làm connection đứng im | Không gọi `read()` lần đầu hoặc sau khi tạm dừng | Có chính sách read/resume tại những thời điểm thích hợp |
| Một handler “không nhận readComplete” | Handler trước override nhưng không forward | Kiểm tra `ctx.fireChannelReadComplete()` |
| Phần read cycle log không khớp số message | Đếm ở hai vị trí pipeline khác nhau | Gắn metric với kiểu message và vị trí handler |
| Timeout bất thường khi đọc request | Đợi request hoàn chỉnh trong EventLoop hoặc client gửi chậm | Frame decoder, read timeout, giới hạn frame và thời gian |
| `channelReadComplete` đến nhưng TLS vẫn chưa hợp lệ | Nhầm ranh giới I/O và trạng thái handshake | Theo dõi `SslHandler.handshakeFuture()` |

## 13. Quan sát để gỡ lỗi và tối ưu

Cùng một Channel, nên đo các con số **theo vị trí pipeline**, ví dụ:

- `rawReadEvents` / `rawBytes`: ở handler quan sát **trước frame decoder**.
- `framesDecoded`: sau frame decoder.
- `businessMessages`: trong business handler.
- `readCycles`: từ `channelReadComplete` ở vị trí tương ứng.
- `outboundQueuedBytes`, `Channel.isWritable()`: áp lực khi ghi.
- `eventLoopLag`, `handlerDuration`: thời gian chờ được chạy và thời gian callback giữ thread.
- `invalidFrames`, `idleTimeouts`, `closedChannels`: lỗi và vòng đời.

Số `readCycles` **không phải** số request hoặc packet TCP. Số `rawBytes` ở trước `SslHandler` cũng không bằng số byte plaintext được xử lý. Trong ứng dụng thực, log nên chứa Channel ID và tên handler khi cần, nhưng tránh ghi log đồng bộ cho từng byte trên EventLoop.

### 13.1. Backpressure không nằm trong tên callback

`channelReadComplete` có thể là một **điểm quyết định** việc đọc tiếp khi dùng `AUTO_READ=false`, còn `channelWritabilityChanged()` là một **tín hiệu quan trọng** về trạng thái outbound queue. Hai cơ chế bổ trợ nhau:

~~~text
              inbound                         business                outbound
TCP bytes -> frame decoder -> request queue có giới hạn -> handler -> write/flush
                                  ^                                |
                                  |                                v
                           pause/resume read            Channel.isWritable()
                                  ^                                |
                                  +----------- policy -------------+
~~~

Không có một callback nào tự động bảo đảm toàn bộ queue được giới hạn. Ứng dụng phải thiết kế nguồn sinh công việc, budget theo Channel, timeout, cách tạm dừng và cơ chế tiếp tục.

## 14. Bài tập thực hành và câu hỏi tự đánh giá

**Bài A — Vẽ lại đợt đọc.** Một client gửi `"AB"`, rồi `"CD\nEF\n"` trên TCP. Vẽ các sự kiện ở handler trước frame decoder và handler sau `StringDecoder`. Kể hai khả năng hợp lệ về số lần read cycle. Vì sao không thể đoán chính xác từ số lần `write` của client?

**Bài B — Gom phản hồi.** Viết `SimpleChannelInboundHandler<String>` dùng `ctx.write` khi nhận String và `ctx.flush` ở `channelReadComplete`. Dùng `EmbeddedChannel` gửi hai dòng cùng một lần `writeInbound`; kiểm tra hai phản hồi và chỉ một readComplete được mô phỏng trong lượt gọi ấy.

**Bài C — Bỏ sự kiện.** Chèn một `ChannelInboundHandlerAdapter` override `channelReadComplete` nhưng bỏ `fireChannelReadComplete`. Đặt một handler đếm readComplete ngay sau đó. Quan sát điều gì xảy ra rồi sửa. Giải thích vì sao phản hồi có thể bị giữ nếu handler cuối chỉ flush ở readComplete.

**Bài D — Điều khiển đọc.** Tắt `AUTO_READ`, gọi `ctx.read()` khi active, rồi chỉ đọc tiếp nếu còn dung lượng xử lý. Khi decoder mới nhận prefix chưa đủ frame, điều kiện nào sẽ kích hoạt read tiếp? Khi queue tạm đầy, ai và khi nào gọi read để resume?

**Bài E — Callback bất đồng bộ.** Handler nhận request và gửi truy vấn database async. ReadComplete diễn ra trước khi database trả lời. Chỉ ra vì sao phải `writeAndFlush` lúc callback kết quả hoàn tất hoặc dùng cơ chế flush độc lập, thay vì đợi readComplete tiếp theo.

**Bài F — Theo dấu ownership.** Đặt handler quan sát `ByteBuf` trước decoder, handler xử lý String sau decoder, và handler trả phản hồi. Ghi ai sở hữu `ByteBuf` trước/sau `fireChannelRead(msg)`, vì sao `SimpleChannelInboundHandler<ByteBuf>` auto-release có thể gây lỗi khi echo mà không retain.

Tự trả lời:

1. `channelReadComplete` có phải EOF hoặc kết thúc request TCP không?
2. Có thể nhận nhiều `channelRead` nhưng một `channelReadComplete` không?
3. Có thể có `channelReadComplete` ở business handler khi chưa có business message không?
4. Quên `fireChannelReadComplete` gây ảnh hưởng gì nếu handler sau flush ở callback ấy?
5. Khác biệt giữa `ctx.write` và `ctx.writeAndFlush` về thời điểm ghi là gì?
6. Vì sao `AUTO_READ=false` phải có lối resume khi frame chưa đủ?
7. `ByteBuf.isReadable()` và “frame đã đủ” có tương đương không?
8. Kết quả `ChannelFuture` ghi thành công chứng minh được điều gì, và chưa chứng minh client đã làm gì?
9. `EmbeddedChannel` mô phỏng được gì và không thay thế được loại kiểm thử nào?
10. Tại sao một callback `channelRead` chạy lâu có thể làm Channel khác bị chậm?

**Tiêu chí đạt:** Bạn dựng được pipeline có framing, chứng minh bằng test rằng partial frame và readComplete có thể cùng xuất hiện, viết được handler forward đúng sự kiện, flush đúng thời điểm và thiết kế manual read không làm kẹt kết nối.

## 15. Tài liệu tham khảo chính thức

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — tổng quan EventLoop, Channel và pipeline.
- [`ChannelInboundHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html) — hợp đồng `channelRead`, `channelReadComplete` và callback vòng đời.
- [`ChannelInboundHandlerAdapter` API](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html) — cơ chế chuyển tiếp inbound events.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — `fireChannelRead`, `fireChannelReadComplete`, `write`, `flush`, `read`.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — thứ tự và chiều lan truyền inbound/outbound.
- [`ByteToMessageDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — tích lũy byte và phát frame khi đủ.
- [`LineBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — phân khung theo dòng với giới hạn kích thước.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit test pipeline và sự kiện giả lập.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — `ByteBuf` ownership, retain/release.

*Lưu ý phạm vi:* Bài minh họa các API thuộc dòng Netty 4.x. Thứ tự, số lượng sự kiện đọc thực tế chịu tác động của transport, read allocator, pipeline và phiên bản Netty; không nên đặt logic nghiệp vụ dựa vào một giả định về ranh giới `channelReadComplete` hay số gói TCP. Vòng Content QA chuyên sâu và kiểm chứng tích hợp sẽ thuộc bước đánh giá tiếp theo của quy trình.
