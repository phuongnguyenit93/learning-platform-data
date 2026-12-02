# Giữ handler nhỏ và tránh Pipeline phụ thuộc vòng

Trong Netty, một `ChannelPipeline` có thể chứa hàng chục `ChannelHandler`: tách frame, giải mã, xác thực, xử lý lệnh, tạo phản hồi, ghi log và bắt lỗi. Cách tổ chức này mạnh vì mỗi handler giải quyết một bước của luồng dữ liệu. Tuy nhiên, nếu một handler vừa đọc `ByteBuf`, vừa gọi database, tự tìm handler khác bằng `pipeline.get(...)`, tự thêm/xóa handler tùy tiện và gọi ngược lại handler trước đó, pipeline có thể trở thành mạng lưới phụ thuộc vòng khó kiểm thử và dễ phát sinh lỗi vòng đời.

**Nguyên tắc:** Mỗi handler nên có **một trách nhiệm rõ ràng**, nhận đầu vào qua **hợp đồng kiểu dữ liệu/sự kiện**, tạo đầu ra cho handler tiếp theo hoặc ghi phản hồi bất đồng bộ. Sự phụ thuộc cần đi **một chiều** từ xử lý I/O → giao thức → nghiệp vụ, không biến hai handler thành các đối tượng gọi qua lại.

Bài thuộc chương **Thiết kế Handler** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Ngoài thiết kế cấu trúc, ta sẽ liên hệ đến `EventLoop`, `Channel`, pipeline inbound/outbound, codec, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel` để thấy thiết kế handler nhỏ tác động trực tiếp đến khả năng vận hành như thế nào.

## 1. Handler nhỏ là gì?

Một handler nhỏ **không được đo bằng số dòng tuyệt đối**. Nó nhỏ khi có phạm vi trách nhiệm tập trung, đầu vào/đầu ra có hợp đồng rõ và có thể được kiểm thử độc lập hoặc trong pipeline tối giản.

Ví dụ một TCP server nhận lệnh theo dòng:

| Handler | Một trách nhiệm chính | Đầu vào → đầu ra |
| --- | --- | --- |
| `LineBasedFrameDecoder` | Xác định ranh giới của frame TCP và giới hạn kích thước | Byte stream → một `ByteBuf` mỗi dòng |
| `StringDecoder` | Chuyển frame UTF-8 thành chuỗi | `ByteBuf` → `String` |
| `CommandDecoder` do ứng dụng viết | Parse cú pháp lệnh | `String` → `Command` |
| `AuthorizationHandler` nếu cần | Kiểm tra quyền thực hiện lệnh | `Command` → `AuthorizedCommand` hoặc lỗi |
| `BusinessHandler` | Áp dụng quy tắc lệnh và tạo kết quả | `Command` → `Reply` |
| `ReplyEncoder` | Định dạng response theo protocol | `Reply` → `String` |
| `StringEncoder` | Mã hóa response thành byte | `String` → `ByteBuf` |
| `ErrorHandler` | Phân loại lỗi chưa xử lý và quyết định phản hồi/đóng | Throwable → hành động |

Đừng để `BusinessHandler` tự parse TCP stream, tự kiểm soát reference count của một frame decoder và tự tạo TLS handshake. Mỗi trách nhiệm phụ làm tăng số lý do phải sửa handler khi giao thức hoặc yêu cầu vận hành thay đổi.

### Cách nhận diện handler đang quá tải

- Class phải biết cả định dạng byte, thông tin phiên, truy cập cơ sở dữ liệu, TLS và chính sách đóng connection.
- `channelRead()` chứa nhiều nhánh theo giai đoạn lifecycle, tự duy trì buffer dở dang dù pipeline đã có decoder.
- Unit test bắt buộc dựng toàn bộ server và kết nối TCP chỉ để xác nhận cách parse một lệnh.
- Một thay đổi nhỏ như thêm trường trong response buộc chỉnh đồng thời parser, authentication và chiến lược retry trong cùng class.
- Handler tìm và gọi public method của handler khác bằng `ctx.pipeline().get(...)` hoặc giữ reference trực tiếp đến nhau.
- Handler sử dụng `Thread.sleep()`, `Future.sync()` hoặc JDBC đồng bộ trên `EventLoop`.

**Không cần tách mọi dòng thành một handler riêng.** Một số logic kiểm tra nhỏ, có liên quan mật thiết và cùng vòng đời vẫn nên nằm chung một handler. Mục tiêu là giảm coupling, không tối đa hóa số lượng class.

## 2. Pipeline là luồng sự kiện, không phải đồ thị lời gọi đối tượng tùy ý

Về mặt cấu trúc, `ChannelPipeline` là chuỗi handler có thứ tự. Event truyền qua những handler phù hợp:

~~~text
TCP bytes
    │
    ▼
[FrameDecoder] → [StringDecoder] → [CommandDecoder] → [BusinessHandler]
                                                            │
                                                      tạo Reply
                                                            │
                                                            ▼
TCP bytes    ← [StringEncoder] ← [ReplyEncoder] ← writeAndFlush(Reply)

Một nhánh lỗi:
điểm phát sinh lỗi ──exceptionCaught/fireExceptionCaught──► [ErrorHandler]
~~~

- **Inbound** như `channelRead` di chuyển từ **head → tail** qua các inbound handler.
- **Outbound** từ `ctx.writeAndFlush(...)` di chuyển **ngược về head** từ vị trí context đã gọi, qua các outbound handler ở phía trước.
- **Exception event** thông thường di chuyển về phía **tail** từ điểm sự kiện được phát. Vì vậy error handler dùng làm fallback nên đặt sau các bước có thể phát lỗi mà nó cần quan sát.
- Handler có quyền **consume**, **forward**, **transform** hoặc **fail** message, nhưng mỗi hành vi phải có hợp đồng ownership và hướng truyền rõ ràng.

Một điều quan trọng: **pipeline có thứ tự tuyến tính không có nghĩa logic bên trong không thể phụ thuộc vòng**. Vòng có thể xuất hiện khi handler A gọi trực tiếp B, B gọi lại A; khi A nhận sự kiện rồi phát lại từ đầu pipeline; hoặc khi business service giữ reference đến handler làm phát sinh callback ngược không kiểm soát.

### Hai cách gọi sự kiện dễ gây nhầm

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Đúng khi handler này chỉ quan sát và nhường quyền xử lý cho
    // handler inbound tiếp theo sau context hiện tại.
    ctx.fireChannelRead(msg);

    // KHÔNG gọi thêm ctx.pipeline().fireChannelRead(msg) ở đây:
    // nó khởi phát một luồng inbound mới từ đầu pipeline, dễ
    // tạo xử lý lặp hoặc đệ quy nếu làm không có chủ đích.
}
~~~

`ctx.fireChannelRead(msg)` bắt đầu từ **handler kế tiếp** sau context. `ctx.pipeline().fireChannelRead(msg)` bắt đầu từ đầu pipeline. Nếu gọi lại từ một handler đã được sự kiện đi qua, các handler phía trước có thể nhận lại chính message đó và phát tiếp lần nữa. Với `ByteBuf`, luồng chuyển ownership không rõ còn làm tăng nguy cơ double-release hoặc leak.

**Nguyên tắc:** forward một message tối đa theo con đường đã định nghĩa. Nếu cần gửi một event mới sau khi business hoàn tất, hãy tạo **event hoặc message mới** có kiểu rõ ràng, không “đẩy lại” chính buffer đầu vào để tái sử dụng một handler cũ.

## 3. Thế nào là Pipeline phụ thuộc vòng?

Xét một hệ thống có ba handler: `AuthenticationHandler`, `CommandHandler` và `ResponseHandler`. Một thiết kế có vấn đề:

~~~text
AuthenticationHandler
       │ gọi commandHandler.handle(...)
       ▼
CommandHandler
       │ gọi authHandler.refreshSession(...)
       ▼
AuthenticationHandler
       │ gọi responseHandler.send(...)
       ▼
ResponseHandler
       │ gọi commandHandler.onSent(...)
       └───────────────────────────────► CommandHandler

Phụ thuộc đối tượng: Auth → Command → Auth; Command → Response → Command.
~~~

Vòng phụ thuộc kiểu này tạo ra các hậu quả:

1. **Khó biết điểm vào hợp lệ:** message đến từ `channelRead()` hay từ lời gọi trực tiếp? Những invariant của pipeline có được giữ không?
2. **Dễ re-entrant:** cùng trạng thái phiên bị sửa lần thứ hai trước khi callback thứ nhất kết thúc.
3. **Khó thay thế handler:** khi cần đổi codec, sửa authentication hoặc gỡ handler khỏi pipeline, phải phối hợp nhiều reference chéo.
4. **Khó viết test:** test parser phải khởi tạo business handler và response handler dù không liên quan đến cú pháp.
5. **Dễ sai thread ownership:** handler ở EventLoop khác hoặc callback async từ thread ngoài sửa trực tiếp trạng thái của handler hiện tại.
6. **Dễ kẹt/error loop:** một lỗi ghi được đưa về handler xử lý lệnh, nơi nó cố ghi lỗi lần nữa, gây phản hồi vô hạn hoặc đóng kênh không đúng.

Để khắc phục, chọn luồng phụ thuộc **một chiều**:

~~~text
ChannelPipeline
   │
   ▼
FrameDecoder ──► CommandDecoder ──► Authorization ──► BusinessHandler
                                                           │
                                                           ▼
                                                   ApplicationService
                                                           │
                                                    trả kết quả DTO
                                                           │
                                                           ▼
                                                     ReplyEncoder
                                                           │
                                                           ▼
                                                    Netty outbound

ErrorHandler: nhận event lỗi từ các bước, chọn response/close.
Metrics: chỉ quan sát, không trực tiếp điều khiển nghiệp vụ.
~~~

Các lớp thuần nghiệp vụ không nên phụ thuộc vào `ChannelHandlerContext` hoặc gọi `pipeline.get(...)`. Chúng nhận yêu cầu được chuẩn hóa và trả kết quả nghiệp vụ; lớp giao tiếp mạng chịu trách nhiệm chuyển kết quả đó ra channel. Nhờ đó cùng nghiệp vụ có thể được kiểm thử mà không cần socket.

### Phụ thuộc vào service khác với phụ thuộc vào handler khác

~~~java
// Tốt: handler chỉ biết một interface nghiệp vụ.
// Service không giữ reference đến ChannelHandlerContext/handler.
final class CommandHandler extends SimpleChannelInboundHandler<Command> {
    private final CommandService service;

    CommandHandler(CommandService service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Command command) {
        // Ví dụ khái niệm: giả định hàm xử lý rất nhanh,
        // không chặn EventLoop.
        Reply reply = service.handle(command);
        ctx.writeAndFlush(reply);
    }
}
~~~

Đây là **đoạn minh họa thiết kế**, chưa có khai báo `Command`, `Reply` và `CommandService`. Với service truy vấn DB hoặc HTTP blocking, không gọi `service.handle` đồng bộ trong EventLoop; dùng API async hoặc executor giới hạn, sau đó viết response qua callback phù hợp. Ý chính là **dependency injection vào business service**, không cho service tìm/cấu hình lại pipeline.

## 4. Quy tắc thiết kế hợp đồng giữa các handler

Mỗi handler nên trả lời được các câu hỏi sau:

| Câu hỏi | Hợp đồng rõ ràng |
| --- | --- |
| Nhận kiểu dữ liệu nào? | `ByteBuf`, `String`, `Command` hay user event cụ thể |
| Tạo kiểu dữ liệu gì? | Frame, command đã parse, response DTO hoặc outbound byte |
| Khi nào forward? | Khi xử lý xong phần trách nhiệm và chuyển ownership tới bước sau |
| Khi nào consume? | Khi bản tin đã hoàn toàn thuộc trách nhiệm handler và không cần chuyển tiếp |
| Nếu đầu vào sai? | Ném lỗi có kiểu hoặc phát response/close theo chính sách, không gửi dữ liệu lỗi lại từ đầu |
| Ai giải phóng buffer? | Có quy ước `retain/release`, auto-release hoặc chuyển ownership rõ ràng |
| Handler có state riêng không? | State theo connection thuộc instance/`Channel.attr`; state chia sẻ cần thread-safe |
| Có được chặn thread không? | Không chặn `EventLoop`; offload khi cần |
| Ai quyết định response cuối cùng? | Business handler hoặc error responder theo hợp đồng, tránh hai nơi cùng gửi |

Để tránh kiểu “message gì cũng đi qua `Object` rồi cast liên tục”, có thể định nghĩa các kiểu nhỏ và bất biến:

~~~java
// Java 17+; các record là đối tượng ứng dụng thuần.
// Không chứa ByteBuf hoặc ChannelHandlerContext.
enum Verb { PING, ECHO, QUIT }

record Command(Verb verb, String argument) {}

record Reply(String text) {}
~~~

Một decoder tạo `Command`, business handler nhận `Command`, encoder chỉ nhận `Reply`. Nhờ kiểu dữ liệu được xác định tại ranh giới, không cần handler nghiệp vụ đoán “đây là chuỗi thô hay đã qua parse?”.

Nếu cần kiểm tra authentication, hãy dùng kiểu `AuthenticatedCommand` có thông tin danh tính đã được xác minh hoặc một hợp đồng trạng thái rõ ràng. Tránh việc `CommandHandler` trực tiếp gọi `authHandler.isLoggedIn()` khi `AuthenticationHandler` lại giữ reference đến `CommandHandler`.

## 5. Ví dụ Netty 4.x: nhiều handler nhỏ, không phụ thuộc vòng

Ta xây một server TCP minh họa giao thức:

- Mỗi request là **một dòng UTF-8**, kết thúc bằng `\n` và dài tối đa 1.024 byte.
- `PING` → `PONG\n`.
- `ECHO hello` → `hello\n`.
- `QUIT` → `BYE\n`, sau đó đóng connection.
- Lệnh không hợp lệ → `ERR:BAD_COMMAND\n` nhưng có thể tiếp tục cùng connection.
- Frame quá dài → `ERR:TOO_LONG\n` rồi đóng, tránh tiếp tục dựa vào framing bất thường.

Các handler được phân chia:

~~~text
Inbound:
bytes → LineBasedFrameDecoder → StringDecoder → CommandDecoder
                                                → BusinessHandler

Outbound từ BusinessHandler hoặc ErrorHandler:
Reply → ReplyEncoder → StringEncoder → bytes

Nhánh lỗi:
decoder/business → ErrorHandler (phản hồi/đóng)
~~~

Trong `addLast`, **`StringEncoder` phải đứng trước `ReplyEncoder`**: outbound từ handler nghiệp vụ đi ngược về head, qua `ReplyEncoder` trước để đổi `Reply` thành `String`, rồi qua `StringEncoder` để đổi `String` thành `ByteBuf`.

### 5.1. Server và các kiểu dữ liệu

Ví dụ dùng **Java 17+** (với `record` và switch expression) cùng Netty 4.x. Đặt mã sau trong một file Java `SmallHandlerServer.java` khi thực hành; các handler là static nested class để demo gọn, nhưng vẫn có trách nhiệm tách biệt.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class SmallHandlerServer {
    static final int MAX_LINE_BYTES = 1024;

    enum Verb { PING, ECHO, QUIT }
    record Command(Verb verb, String argument) {}
    record Reply(String text) {}

    private SmallHandlerServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installPipeline(ch.pipeline());
                    }
                })
                .bind("127.0.0.1", 9000)
                .sync()  // Main thread, không gọi trong EventLoop handler.
                .channel();

            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    static void installPipeline(ChannelPipeline p) {
        p.addLast("frame",
                new LineBasedFrameDecoder(
                        MAX_LINE_BYTES, true, true));
        p.addLast("textIn",
                new StringDecoder(StandardCharsets.UTF_8));

        // Outbound đi ngược nên ReplyEncoder -> StringEncoder.
        p.addLast("textOut",
                new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("replyOut", new ReplyEncoder());

        // Inbound parse rồi mới xử lý nghiệp vụ.
        p.addLast("parse", new CommandDecoder());
        p.addLast("business", new BusinessHandler());

        // Fallback cho exception từ decoder và business handler.
        p.addLast("errors", new ErrorHandler());
    }

    static final class BadCommandException extends DecoderException {
        BadCommandException() {
            // Không nhúng payload của user vào exception message.
            super("invalid command");
        }
    }

    // Chỉ parse cú pháp; không gọi database, không gửi response.
    static final class CommandDecoder
            extends MessageToMessageDecoder<String> {

        @Override
        protected void decode(ChannelHandlerContext ctx,
                String line, List<Object> out) {

            if ("PING".equals(line)) {
                out.add(new Command(Verb.PING, ""));
            } else if ("QUIT".equals(line)) {
                out.add(new Command(Verb.QUIT, ""));
            } else if (line.startsWith("ECHO ")) {
                out.add(new Command(Verb.ECHO, line.substring(5)));
            } else {
                throw new BadCommandException();
            }
        }
    }

    // Chỉ thực thi lệnh nhỏ, tạo Reply; không biết codec hay socket.
    static final class BusinessHandler
            extends SimpleChannelInboundHandler<Command> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, Command command) {

            Reply response = switch (command.verb()) {
                case PING -> new Reply("PONG");
                case ECHO -> new Reply(command.argument());
                case QUIT -> new Reply("BYE");
            };

            if (command.verb() == Verb.QUIT) {
                ctx.writeAndFlush(response)
                        .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.writeAndFlush(response)
                        .addListener(
                                ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }
    }

    // Chỉ định dạng reply theo protocol dòng.
    static final class ReplyEncoder
            extends MessageToMessageEncoder<Reply> {

        @Override
        protected void encode(ChannelHandlerContext ctx,
                Reply reply, List<Object> out) {
            out.add(reply.text() + "\n");
        }
    }

    // Chỉ xử lý lỗi chưa được tiêu thụ; không gọi ngược handler khác.
    static final class ErrorHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            if (hasCause(cause, TooLongFrameException.class)) {
                ctx.writeAndFlush(new Reply("ERR:TOO_LONG"))
                        .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            if (hasCause(cause, BadCommandException.class)) {
                ctx.writeAndFlush(new Reply("ERR:BAD_COMMAND"))
                        .addListener(
                                ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            // Lỗi không xác định: đóng, không lộ thông tin nội bộ.
            ctx.close();
        }

        private static boolean hasCause(Throwable error,
                Class<? extends Throwable> type) {
            Throwable current = error;
            for (int i = 0; current != null && i < 16; i++) {
                if (type.isInstance(current)) {
                    return true;
                }
                current = current.getCause();
            }
            return false;
        }
    }
}
~~~

### 5.2. Ranh giới trách nhiệm trong ví dụ

1. **`LineBasedFrameDecoder`:** chỉ biết giới hạn frame và ký tự xuống dòng. TCP có thể giao nửa dòng hoặc nhiều dòng trong cùng một lượt đọc; decoder xử lý việc đó.
2. **`StringDecoder`:** chỉ biến `ByteBuf` thành chuỗi UTF-8. Với giao thức yêu cầu từ chối nghiêm ngặt byte UTF-8 không hợp lệ, cần thêm validation; decoder chuỗi mặc định không thay thế hợp đồng dữ liệu.
3. **`CommandDecoder`:** chỉ phân tích lệnh. Không dùng `ctx.pipeline().get("business")` rồi gọi phương thức của business handler.
4. **`BusinessHandler`:** nhận `Command` đã parse, quyết định `Reply` hoặc đóng sau `QUIT`. Không biết byte-level framing.
5. **`ReplyEncoder`:** chỉ định dạng response; nó không chứa nhánh nghiệp vụ `PING` hay `ECHO`.
6. **`ErrorHandler`:** nhận lỗi từ upstream và quyết định response/close. Nó không ném message ngược về `CommandDecoder` để parse lại.
7. **`StringEncoder`:** chuyển `String` outbound thành byte cho socket; encoder được bố trí theo chiều outbound đúng.
8. **`ServerBootstrap`:** tạo listening channel, child channel và `EventLoop`; không gắn business state vào server bootstrap.

Tất cả các handler trong ví dụ đều nhận message theo **hướng pipeline định trước**; không handler nào cầm reference đến một handler khác. `Reply` chỉ là dữ liệu trung gian, không phải một “lệnh gọi ngược” vào tầng parser.

**Điểm cần giới hạn khi triển khai:** logic ví dụ rất nhanh và không thực hiện I/O chặn. Không nên sửa `BusinessHandler` thành một nơi gọi JDBC đồng bộ rồi cho rằng pipeline vẫn đủ nhanh. Khi nghiệp vụ thực sự chậm, cần thay bằng service bất đồng bộ/executor giới hạn và cơ chế kiểm soát request đang xử lý.

## 6. Vì sao typed messages dễ bảo trì hơn chia sẻ String/ByteBuf tùy ý?

Nếu mọi handler đều nhận `Object`, mỗi bước phải tự đoán kiểu của message. Một handler có thể ngầm kỳ vọng `String` đã có tiền tố lệnh, handler khác lại kỳ vọng nó là response hoặc thông điệp đã xác thực. Khi thêm một handler mới, những kỳ vọng ngầm này tạo ra coupling khó nhận ra.

Kiểu DTO bất biến giúp nói rõ ranh giới:

~~~text
Network byte stream
       |
       v
  Frame / String
       |
       v
  Command {verb, argument}
       |
       v
  Business result: Reply {text}
       |
       v
  Encoded bytes
~~~

**Không đặt `ChannelHandlerContext` trong DTO** để business layer gọi lại pipeline. Nếu nghiệp vụ cần request ID, tenant ID hay thông tin xác thực, hãy đưa vào dữ liệu đã kiểm tra theo hợp đồng và trả kết quả qua một adapter của tầng giao tiếp.

Một `Reply` của ví dụ chỉ có `text` để dễ học. Trong giao thức lớn hơn, response có thể gồm `requestId`, `statusCode` và `payload`; encoder phải chịu trách nhiệm duy nhất về định dạng wire protocol, còn business service quyết định giá trị nghiệp vụ. Không nhất thiết mọi endpoint dùng chung một encoder nếu wire protocol khác nhau.

## 7. Chia sẻ trạng thái giữa handler mà không tạo vòng phụ thuộc

Trong thực tế, nhiều handler cần biết một số trạng thái của cùng connection: đã xác thực hay chưa, phiên thuộc tenant nào, số request đang chạy. Có ba cách phổ biến:

| Cách trao đổi | Khi phù hợp | Rủi ro cần tránh |
| --- | --- | --- |
| **Message có kiểu rõ ràng** (ví dụ `AuthenticatedCommand`) | Từng request cần metadata/permission được xác định trong pipeline | Không để handler sau nhận raw request bỏ qua authorization |
| **`AttributeKey` trên `Channel`** | Trạng thái theo connection như session ID hoặc phase handshake | Key khó tìm, lifecycle không rõ hoặc thay đổi từ thread ngoài EventLoop |
| **Service/registry có API độc lập** | State dùng chung nhiều connection như quyền của user, quota, room membership | Không để service gọi trực tiếp vào handler theo vòng, tránh shared mutable state không đồng bộ |

Ví dụ lưu state theo Channel bằng `AttributeKey`:

~~~java
import io.netty.util.AttributeKey;
import io.netty.channel.Channel;

final class SessionAttributes {
    static final AttributeKey<Boolean> READY =
            AttributeKey.valueOf("protocol.ready");

    static void markReady(Channel channel) {
        channel.attr(READY).set(Boolean.TRUE);
    }

    static boolean isReady(Channel channel) {
        return Boolean.TRUE.equals(channel.attr(READY).get());
    }
}
~~~

`AttributeKey` tạo hợp đồng trạng thái nhẹ, nhưng **không tự làm mọi truy cập thread-safe ở mức nghiệp vụ**. Một `Channel` có thể được truy cập từ các executor khác; các thao tác gồm nhiều bước vẫn cần phối hợp. Tránh lạm dụng hàng chục attribute tùy tiện thay vì mô hình session rõ ràng.

Nếu `AuthenticationHandler` đặt attribute đã xác thực, `BusinessHandler` phải dựa trên một hợp đồng kiểm soát phù hợp (hoặc nhận `AuthenticatedCommand`). Không tạo vòng `BusinessHandler → AuthenticationHandler → BusinessHandler` chỉ để hỏi trạng thái hay gia hạn phiên.

### `@Sharable` và vòng đời handler

- Với **state riêng từng connection**, tạo handler mới trong `ChannelInitializer.initChannel(...)` cho mỗi child channel.
- Chỉ đánh dấu `@ChannelHandler.Sharable` khi handler thực sự có thể được dùng đồng thời ở nhiều pipeline và toàn bộ state chia sẻ được thiết kế thread-safe.
- `ByteToMessageDecoder` và những decoder tích lũy byte dở dang thông thường cần instance riêng mỗi channel; không dùng chung một instance stateful tùy tiện.
- Một handler stateless có thể tái sử dụng qua nhiều channel nếu đáp ứng điều kiện sharable, nhưng **không phải** mọi class chỉ có vài dòng là tự động thread-safe.
- Tránh lưu `ChannelHandlerContext` của connection A vào field singleton để các connection khác dùng lại; điều đó biến context per-channel thành phụ thuộc toàn cục nguy hiểm.

## 8. Error handling: nhánh lỗi cũng cần một hướng truyền nhất quán

Thiết kế handler nhỏ phải bao gồm đường đi lỗi. Một error handler đặt cuối pipeline chỉ nhận những lỗi được forward tới nó theo cơ chế `exceptionCaught`, không giống một khối `try/catch` bao toàn bộ hệ thống.

~~~text
FrameDecoder ─┐
StringDecoder ┤
CommandDecoder├── exception event ───► ErrorHandler
Business      ┘                         |
                                        ├── protocol error → Reply
                                        └── unexpected I/O → close()
~~~

Trong ví dụ `SmallHandlerServer`, `BadCommandException` được phân loại thành lỗi đầu vào có thể trả phản hồi. `TooLongFrameException` từ decoder được phân loại riêng và đóng sau khi ghi lỗi. Các lỗi không nhận diện được chỉ đóng; không trả nguyên `cause.toString()` cho client.

Nếu thêm một handler `ErrorMetricsHandler` chỉ quan sát exception, handler đó nên tăng counter rồi gọi `ctx.fireExceptionCaught(cause)` để fallback kế tiếp thực sự nhận được lỗi. Nếu một handler đã xử lý và **không forward**, không nên có handler khác trả phản hồi thứ hai cho cùng lỗi.

Lỗi **outbound write** cần được theo dõi qua `ChannelFuture`/listener, vì không phải mọi write failure đều tự biến thành inbound `exceptionCaught`. Ví dụ `ChannelFutureListener.CLOSE_ON_FAILURE` trong mã chủ động đóng channel khi thao tác ghi thất bại. Thành công của write future chỉ nói về thao tác của Netty, **không chứng minh peer đã xử lý response nghiệp vụ**.

Một chu trình lỗi cần tránh:

~~~text
BusinessHandler ném lỗi
   → ErrorHandler cố ghi ERR
   → write thất bại
   → callback lại ném event vào BusinessHandler
   → ErrorHandler lại cố ghi ERR ...
~~~

Hãy quy định trường hợp phản hồi lỗi **chỉ thử ghi một lần**; nếu write thất bại thì đóng channel hoặc dọn trạng thái, không gọi lại parser/business và không tạo vòng gửi lỗi.

## 9. ByteBuf ownership là một phần hợp đồng handler

Tách handler thành các trách nhiệm nhỏ giúp kiểm soát `ByteBuf` rõ hơn, nhưng **không tự động ngăn memory leak**. Mỗi bước cần biết ai nhận và ai chuyển quyền sở hữu dữ liệu:

| Handler / hành vi | Quy tắc ownership |
| --- | --- |
| `SimpleChannelInboundHandler<ByteBuf>` | Mặc định auto-release message sau `channelRead0`; nếu dùng dữ liệu async phải retain/copy trước khi callback kết thúc |
| `ChannelInboundHandlerAdapter.channelRead` nhận `ByteBuf` và tiêu thụ | Phải release khi xong, kể cả nhánh exception |
| Handler gọi `ctx.fireChannelRead(msg)` | Chuyển ownership message sang bước sau, không release cùng message ngay tại đây |
| `ByteToMessageDecoder` / `MessageToMessageDecoder` | Tuân thủ hợp đồng giải phóng/forward của decoder, tránh release lại đầu vào đã giao cho Netty |
| Handler gọi `ctx.writeAndFlush(ByteBuf)` | Ownership outbound chuyển sang Netty; không release thêm ngay sau lời gọi |
| Test lấy `ByteBuf` bằng `EmbeddedChannel.readOutbound()` | Test phải release buffer sau assert |

Ví dụ adapter chỉ quan sát một `ByteBuf` rồi forward:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Không đọc/xử lý/giữ buffer bất đồng bộ ở đây.
    // Ownership chuyển tiếp cho handler inbound sau.
    ctx.fireChannelRead(msg);
}
~~~

Nếu muốn đọc nội dung rồi **giữ** buffer để xử lý ở executor khác, cần bảo đảm `retain()`/`release()` cân bằng hoặc copy thành dữ liệu độc lập. Đừng dùng “giữ reference trong field của handler” làm hình thức tái sử dụng buffer vì vòng đời callback/Channel có thể kết thúc trước khi tác vụ hoàn tất.

Trong ví dụ `SmallHandlerServer`, `StringDecoder` xử lý việc chuyển và giải phóng buffer đầu vào; `CommandDecoder` nhận `String`, `BusinessHandler` nhận `Command`, `ReplyEncoder` tạo `String` và `StringEncoder` tạo `ByteBuf` outbound. Nhờ đó phần nghiệp vụ không cần giữ reference đến raw network buffer.

## 10. Không chặn EventLoop và không biến async callback thành phụ thuộc vòng

Một `EventLoop` có thể phục vụ nhiều `Channel`. Nếu business handler chạy database query đồng bộ hoặc làm phép tính CPU rất dài, các Channel chia sẻ EventLoop phải đợi. Tách trách nhiệm không chỉ là tách class; cần **tách nơi thực thi công việc nặng**.

~~~text
                       EventLoop thread
                     decode / validate nhanh
                              │
                              ▼
                       Business adapter
                              │
                  submit việc có giới hạn
                              ▼
                    business executor
                      /           \
                  DB I/O        CPU task
                      \           /
                       └─────┬───┘
                             ▼
                      completion result
                             │
                             ▼
                 channel.eventLoop().execute(...)
                             │
                if active → writeAndFlush(Reply)
~~~

Mẫu khái niệm:

~~~java
// Giả định future do API nghiệp vụ bất đồng bộ trả về.
// Khi completion chạy ở thread khác, đưa bước cập nhật
// state theo connection về đúng EventLoop.
businessService.executeAsync(command)
        .whenComplete((reply, error) -> {
            ctx.channel().eventLoop().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return;
                }

                if (error != null) {
                    ctx.close(); // Hoặc phân loại lỗi tại adapter.
                    return;
                }

                ctx.writeAndFlush(reply);
            });
        });
~~~

`businessService` ở đây là abstraction ứng dụng, không phải Netty API. **`EventLoop.execute(...)` không offload công việc nặng**: code trong lambda vẫn chạy trên EventLoop khi tới lượt. Phải thực sự đưa tác vụ blocking sang executor có giới hạn, kiểm soát tối đa in-flight và lỗi từ chối hàng đợi.

Nếu kết quả bất đồng bộ của request B đến trước A, Netty không tự đảm bảo response vẫn giữ thứ tự nghiệp vụ. Khi cần, bổ sung request ID/correlation và giao thức có thể đối chiếu, hoặc bộ điều phối ordering có giới hạn. Đừng cho handler A giữ reference đến handler B để B gọi ngược “trả xong” nhằm ép thứ tự.

### Backpressure liên quan gì đến handler nhỏ?

Một handler chuyên biệt theo dõi `channelWritabilityChanged()` có thể thông báo policy/producer khi `channel.isWritable()` đổi trạng thái. Tuy nhiên `WriteBufferWaterMark` chỉ cung cấp tín hiệu của outbound buffer, không tự dừng Kafka consumer, service async hay queue tầng ứng dụng. Nếu phối hợp backpressure bằng callback, hãy dùng **interface producer/policy một chiều**, không để producer giữ `ctx` rồi tự add/remove handler bất kỳ.

Một handler hoặc service chỉ chuyên về admission control có thể giữ giới hạn số request đang xử lý per-channel và trả `ERR:BUSY`/tạm dừng đọc khi vượt ngưỡng. Cần thiết kế đường khôi phục `AUTO_READ` hoặc `read()` nếu có tạm dừng, không tạo trạng thái bế tắc vì các bước đợi nhau.

## 11. Kiểm thử EmbeddedChannel chứng minh điều gì?

`EmbeddedChannel` cho phép ghép pipeline chính xác như server thật rồi kiểm tra **từng ranh giới**: frame phân mảnh, parse command, response encoder, lỗi giao thức, và đóng sau lệnh `QUIT`. Test không phải mở cổng TCP và không phải tạo `NioEventLoopGroup`.

Ví dụ JUnit 5 dùng lại method `SmallHandlerServer.installPipeline`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class SmallHandlerServerTest {

    @Test
    void inputBiChiaNhoVaLenhSaiDuocXuLyKhongDongChannel() {
        EmbeddedChannel ch = new EmbeddedChannel();
        SmallHandlerServer.installPipeline(ch.pipeline());

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // Chưa đủ delimiter.

            ch.writeInbound(Unpooled.copiedBuffer(
                    "NG\nECHO hello\nBAD\n", StandardCharsets.UTF_8));

            assertEquals("PONG\n", takeOutbound(ch));
            assertEquals("hello\n", takeOutbound(ch));
            assertEquals("ERR:BAD_COMMAND\n", takeOutbound(ch));
            assertTrue(ch.isOpen());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void quitGuiByeRoiDong() {
        EmbeddedChannel ch = new EmbeddedChannel();
        SmallHandlerServer.installPipeline(ch.pipeline());

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "QUIT\n", StandardCharsets.UTF_8));

            assertEquals("BYE\n", takeOutbound(ch));
            assertFalse(ch.isOpen());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void frameQuaDaiDuocTuChoi() {
        EmbeddedChannel ch = new EmbeddedChannel();
        SmallHandlerServer.installPipeline(ch.pipeline());

        try {
            String malformed = "x".repeat(1025) + "\n";
            ch.writeInbound(Unpooled.copiedBuffer(
                    malformed, StandardCharsets.UTF_8));

            assertEquals("ERR:TOO_LONG\n", takeOutbound(ch));
            assertFalse(ch.isOpen());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static String takeOutbound(EmbeddedChannel ch) {
        ByteBuf out = ch.readOutbound();
        assertNotNull(out);
        try {
            return out.toString(StandardCharsets.UTF_8);
        } finally {
            out.release(); // Test nhận ownership từ readOutbound().
        }
    }
}
~~~

Những test này không chứng minh TCP socket options, TLS handshake hoặc hiệu năng dưới tải. Muốn xác minh thread-affinity và tác động của handler chặn, cần integration test với connection thật và giám sát `EventLoop`. Muốn đánh giá backpressure, thử peer nhận chậm, giới hạn queue và đo pending outbound bytes.

### Bộ test nên có theo từng trách nhiệm

| Hợp đồng | Test ngắn gọn |
| --- | --- |
| Framing | Cùng thông điệp đến trong nhiều mảnh; nhiều thông điệp trong một lần đọc; frame quá dài |
| Parsing | `PING`, `ECHO`, `QUIT` và lệnh không hợp lệ |
| Business | Đầu vào `Command` → `Reply`, không cần Netty nếu nghiệp vụ thuần |
| Outbound | `Reply` qua `ReplyEncoder` rồi `StringEncoder` thành byte đúng |
| Lỗi | Không xử lý lỗi cùng một lần hai nơi; ghi lỗi thất bại thì close |
| Lifecycle | `QUIT`, `channelInactive`, cleanup state và late async completion |
| Memory | `ByteBuf` được release khi test nhận ownership, không leak/double-release |
| Cấu trúc | Handler được khai báo một lần theo thứ tự; không `pipeline.get(...)` tạo dependency chéo |
| Concurrency | State theo connection không bị truy cập rối từ thread ngoài EventLoop |
| Security | TLS trước decoder, authentication trước business, quota input |

## 12. Những anti-pattern dễ tạo vòng phụ thuộc

| Anti-pattern | Hậu quả | Thiết kế thay thế |
| --- | --- | --- |
| `handlerA` giữ field `handlerB`, `handlerB` giữ field `handlerA` | Vòng gọi trực tiếp, khó mock và thay thế | DTO/service interface độc lập, truyền event một chiều |
| Handler parse gọi `ctx.pipeline().get("business")` rồi gọi method riêng | Bỏ qua pipeline flow, phụ thuộc tên handler | `out.add(command)` hoặc `ctx.fireChannelRead(command)` đúng ownership |
| Handler ở giữa gọi `pipeline.fireChannelRead(msg)` lại từ đầu | Xử lý trùng/đệ quy, sai reference count | `ctx.fireChannelRead(msg)` để đi tiếp |
| Mọi handler vừa parse, vừa encode, vừa database, vừa catch exception | Class nhiều lý do thay đổi, test phức tạp | Tách framing, codec, business adapter, error handler |
| `ErrorHandler` gửi lỗi và phát lại lỗi cho `BusinessHandler` | Vòng lỗi, có thể ghi vô hạn | Phân loại một lần; lỗi ghi thì close |
| Thêm/xóa handler trong mọi `channelRead` để “đổi pha” | Logic lệ thuộc trạng thái pipeline, khó debug | State machine rõ ràng; chỉ đổi pipeline có kiểm soát ở ranh giới giao thức |
| Dùng một handler stateful singleton cho mọi child channel | Rò trạng thái phiên/cạnh tranh dữ liệu | Instance mới mỗi child, hoặc `@Sharable` thật sự thread-safe |
| Handler đặt JDBC blocking vào `EventLoop.execute(...)` | Vẫn chặn EventLoop, các channel khác chậm | Offload thực sự sang executor có giới hạn |
| Handler giữ `ByteBuf` rồi chờ callback khác mà không retain | Use-after-release hoặc leak | Copy/retain rồi release đúng thời điểm |
| Service biết `ChannelHandlerContext` và tự sửa pipeline | Đảo ngược dependency, khó kiểm thử nghiệp vụ | Service trả kết quả DTO, adapter gửi outbound |
| Dùng hàng đợi vô hạn giữa handler và service | Bộ nhớ tăng khi tải cao | Bounded queue, giới hạn in-flight và chính sách reject/backpressure |

### Thay đổi pipeline động có phải lúc nào cũng xấu?

Không. Có giao thức cần thêm/gỡ handler đúng thời điểm: sau handshake, sau khi phát hiện protocol hoặc khi nâng cấp TLS. Netty hỗ trợ `pipeline.addBefore/addAfter/remove/replace`. Vấn đề là **ai điều phối, khi nào được phép và trạng thái message dở dang ra sao**.

Một chiến lược tốt là:

1. Định nghĩa các **phase** rõ ràng của protocol, ví dụ `HANDSHAKE → AUTHENTICATED → ACTIVE → CLOSING`.
2. Một thành phần sở hữu việc chuyển phase, không để hai handler đồng thời “sửa” pipeline của nhau.
3. Đưa thay đổi trạng thái theo connection về EventLoop tương ứng hoặc cơ chế concurrency đã được thiết kế.
4. Đảm bảo decoder không còn `ByteBuf` dở dang khi thay framing hoặc biết cách chuyển phần dữ liệu còn lại an toàn.
5. Viết test thứ tự event trước/sau chuyển phase, các lỗi đến muộn và connection đóng giữa transition.

Pipeline động có kỷ luật khác với việc handler A tự phát hiện B rồi gọi B đổi lại cấu hình của A, tạo một vòng phụ thuộc không được tài liệu hóa.

## 13. Tình huống thiết kế: server nhiều giao thức

Một gateway IoT dùng Netty nhận dữ liệu thiết bị qua TCP. Thiết bị gửi frame nhị phân, có authentication, một số lệnh cần ghi xuống storage và server có thể gửi notification ngược lại qua cùng connection.

Một thiết kế handler nhỏ có thể có:

~~~text
TCP byte stream
   │
   ▼
SslHandler (nếu bật TLS)
   │
   ▼
LengthFieldBasedFrameDecoder
   │
   ▼
MessageDecoder (ByteBuf → Request)
   │
   ▼
AuthenticationHandler (Request → AuthorizedRequest)
   │
   ▼
RequestRouter / BusinessAdapter (AuthorizedRequest → async service)
   │
   └──────── completion Result ───────► ResponseEncoder → TLS → socket

Lỗi từ các bước ───► ErrorMetrics (forward) ───► ErrorResponder
~~~

- Codec chỉ biết wire format và giới hạn byte, không truy cập database.
- Authentication quyết định một request đã được xác thực; không cần gọi ngược vào router.
- Business service không được biết một `SslHandler` hay `ChannelPipeline` cụ thể nào.
- Tác vụ lưu storage chạy bất đồng bộ hoặc trên executor có giới hạn; response được gửi khi có kết quả theo đúng hợp đồng nghiệp vụ.
- Backpressure và timeout đặt tại ranh giới phù hợp; không tạo queue vô hạn chỉ vì mỗi handler đã “nhỏ”.
- Error responder chỉ trả mã lỗi công khai; TLS/transport failure có đường đóng riêng.
- `EmbeddedChannel` kiểm thử pipeline/codec; integration test kiểm thử TLS/TCP và tải thực tế.

### Câu hỏi tự kiểm tra

1. **Hai handler nhỏ gọi trực tiếp phương thức của nhau có đảm bảo không phụ thuộc vòng không?** Không. Kích thước class không quyết định coupling; phải xét chiều phụ thuộc và đường chuyển event.
2. **Vì sao không gọi `pipeline.fireChannelRead(msg)` từ handler đang xử lý message đó?** Nó khởi phát lại từ đầu, có thể gây xử lý trùng/đệ quy. Nếu chỉ muốn chuyển tiếp, dùng `ctx.fireChannelRead(msg)` và quản lý ownership.
3. **Tại sao `ReplyEncoder` đứng sau `StringEncoder` trong thứ tự `addLast` của ví dụ?** Vì outbound từ `BusinessHandler` đi ngược: phải chuyển `Reply` thành `String` rồi mới mã hóa UTF-8 thành byte.
4. **Business service có nên giữ `ChannelHandlerContext` để tự ghi response về sau?** Thường không. Để service trả kết quả, adapter ở tầng Netty quản lý Channel/lifecycle/response.
5. **Nếu handler chứa state từng client, có nên gắn `@Sharable` không?** Không, trừ khi state và concurrency được thiết kế rõ để chia sẻ an toàn; mặc định dùng instance mới cho từng child.
6. **Đưa JDBC blocking vào `EventLoop.execute(...)` có giúp tránh chặn không?** Không. Task vẫn chạy trên EventLoop.
7. **Khi `BusinessHandler` nhận `Command` thay vì `ByteBuf`, có phải không còn vấn đề reference counting ở toàn hệ thống?** Không. Decoder/encoder và các handler xử lý raw bytes vẫn cần ownership đúng; chỉ là lớp business được cách ly khỏi chi tiết đó.
8. **`ChannelFuture` ghi thành công có nghĩa client đã thực thi nghiệp vụ?** Không. Cần response/ACK ứng dụng nếu hợp đồng yêu cầu xác nhận.
9. **Một pipeline có 15 handler có nhất thiết là thiết kế tệ?** Không. Cần đánh giá trách nhiệm, dependency, khả năng test và overhead thực tế, không chỉ đếm số class.

**Ghi nhớ:** Hãy thiết kế `ChannelPipeline` như **chuỗi chuyển đổi và xử lý sự kiện một chiều** với handler có hợp đồng đầu vào/đầu ra, ownership và chính sách lỗi rõ ràng. Tránh handler tìm và gọi trực tiếp lẫn nhau, tránh phát lại inbound từ đầu pipeline, không biến business service thành nơi thao tác socket. Kết hợp handler nhỏ với non-blocking `EventLoop`, quản lý `ByteBuf`, backpressure và kiểm thử `EmbeddedChannel` để hệ thống Netty dễ mở rộng mà không mắc vòng phụ thuộc khó kiểm soát.
