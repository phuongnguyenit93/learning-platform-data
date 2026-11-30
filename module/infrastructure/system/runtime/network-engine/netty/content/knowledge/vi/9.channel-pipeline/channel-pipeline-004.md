# Vị trí codec, handler giao thức và handler nghiệp vụ

Trong Netty, `ChannelPipeline` không chỉ là một danh sách handler “chạy lần lượt”. Nó là đường truyền sự kiện **hai chiều**: sự kiện **inbound** thường đi từ đầu đến cuối pipeline, trong khi sự kiện **outbound** thường đi theo chiều ngược lại. Vì vậy, vị trí của **frame decoder**, **message decoder**, **handler giao thức**, **handler nghiệp vụ** và **encoder** quyết định kiểu dữ liệu mà mỗi handler nhìn thấy, cách phản hồi được mã hóa và nơi lỗi được phát hiện.

Bài thuộc chương **Pipeline** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module hướng đến xây dựng client/server mạng bất đồng bộ bằng Netty; hiểu `EventLoop`, `Channel`, codec và transport TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Trong bài này, ta sẽ tập trung vào câu hỏi: **Đặt handler nào ở đâu để từng tầng chỉ xử lý đúng trách nhiệm của mình?**

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **frame decoder**, **message decoder**, **handler giao thức**, **handler nghiệp vụ**, **response encoder** và **frame encoder**.
2. Chỉ ra đường inbound/outbound trên một `ChannelPipeline`, kể cả trường hợp handler không tham gia một chiều sự kiện.
3. Giải thích vì sao `ctx.writeAndFlush(msg)` và `channel.writeAndFlush(msg)` có thể đi qua những outbound handler khác nhau.
4. Sắp đúng thứ tự pipeline cho giao thức TCP có **4-byte length prefix** và payload UTF-8.
5. Thiết kế protocol handler chỉ xác minh/lắp ráp lệnh, còn business handler thực hiện nghiệp vụ.
6. Thêm TLS, kiểm tra lỗi, kiểm soát giới hạn frame và quản lý bộ nhớ mà không trộn lẫn trách nhiệm.
7. Viết `EmbeddedChannel` test xác nhận dữ liệu chia/gộp frame, câu trả lời đã được encode và từng handler thấy đúng kiểu message.

**Nền tảng cần biết:** Java, TCP stream, `ByteBuf`, `ChannelInitializer`, `ChannelInboundHandler`, `ChannelOutboundHandler` và `EventLoop`. Bài minh họa bằng API Netty 4.x.

## 2. Đầu tiên: phân biệt các tầng dữ liệu

Hãy tưởng tượng server nhận một lệnh:

~~~text
PING
~~~

Đây mới là **nội dung nghiệp vụ**. Trên dây TCP, giao thức ví dụ của ta quy định:

~~~text
[4 byte unsigned payload length, big-endian][payload UTF-8]

PING = 4 byte payload
00 00 00 04 | 50 49 4E 47
    length   |  P  I  N  G
~~~

Để biến bytes thành hành động, pipeline phải đi qua các tầng:

| Tầng | Đầu vào | Đầu ra | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| **Transport** | Dữ liệu TCP từ socket | `ByteBuf` đọc được trong đợt I/O | Đã có những byte nào? |
| **Framing decoder** | Dòng byte chưa có ranh giới request | `ByteBuf` chứa **một frame/payload hoàn chỉnh** | Đã đủ byte theo định dạng khung chưa? |
| **Message decoder** | Frame byte | `String` hoặc đối tượng dữ liệu cú pháp | Bytes đó biểu diễn giá trị gì? |
| **Protocol handler** | Message đã decode | Lệnh/request hợp lệ theo giao thức | Đây có phải lệnh hỗ trợ? Phải phản hồi lỗi giao thức không? |
| **Business handler** | Request có cấu trúc | Kết quả nghiệp vụ, ví dụ `Reply` | Yêu cầu này cần được thực hiện như thế nào? |
| **Response encoder** | `Reply` | Chuỗi/đối tượng thông điệp gửi | Kết quả được biểu diễn ra sao trong protocol? |
| **Message encoder** | Chuỗi hoặc giá trị đã định dạng | `ByteBuf` UTF-8 | Chuyển giá trị thành những byte nào? |
| **Frame encoder** | Payload bytes | `ByteBuf` có prefix/định dạng frame | Đầu nhận sẽ biết ranh giới thông điệp thế nào? |

**Lưu ý về tên:** Netty cung cấp các lớp có sẵn như `LengthFieldBasedFrameDecoder`, `StringDecoder`, `StringEncoder` và `LengthFieldPrepender`. “Protocol handler” hay “business handler” thường là **vai trò kiến trúc** do dự án tự triển khai, không phải tên một lớp Netty bắt buộc.

### 2.1. Vì sao TCP bắt buộc phải xét framing?

TCP chỉ truyền **dòng byte có thứ tự**, không giữ ranh giới `write()` của ứng dụng. Một frame có thể đến trong nhiều `channelRead` thô; một lần đọc cũng có thể chứa nhiều frame.

~~~text
Server cần 8 byte: 00 00 00 04 50 49 4E 47

Cách A: read #1 = 00 00
        read #2 = 00 04 50
        read #3 = 49 4E 47

Cách B: read #1 = 00 00 00 04 50 49 4E 47

Cách C: read #1 = [toàn frame PING][toàn frame tiếp theo]
~~~

Nếu business handler nhận `ByteBuf` thô rồi tự chuyển ngay thành `String`, request có thể bị thiếu hoặc dính nhau. **Frame decoder phải đứng trước bước giải mã message nghiệp vụ** và chịu trách nhiệm chờ đủ byte.

## 3. Inbound và outbound đi theo chiều nào?

Một pipeline đơn giản có thứ tự đăng ký:

~~~text
HEAD
  |
  +-- frameDecoder          (inbound)
  +-- textDecoder           (inbound)
  +-- frameEncoder          (outbound)
  +-- textEncoder           (outbound)
  +-- replyEncoder          (outbound)
  +-- protocol              (inbound)
  +-- business              (inbound)
  +-- errorBoundary         (exception inbound)
  |
TAIL
~~~

### 3.1. Chiều nhận: từ HEAD đến TAIL

~~~mermaid
flowchart LR
    Socket["Socket TCP"] --> Head["HEAD"]
    Head --> Frame["LengthFieldBasedFrameDecoder<br/>ByteBuf → frame ByteBuf"]
    Frame --> Text["StringDecoder<br/>frame ByteBuf → String"]
    Text --> Protocol["ProtocolHandler<br/>String → Request"]
    Protocol --> Business["BusinessHandler<br/>Request → Reply"]
~~~

Inbound chỉ đi qua những handler phù hợp với **inbound event**. `LengthFieldPrepender`, `StringEncoder` và `ReplyEncoder` là outbound handler nên không tự xử lý sự kiện `channelRead` dù nằm ở giữa danh sách.

### 3.2. Chiều gửi: từ vị trí phát write về HEAD

~~~mermaid
flowchart RL
    Business["BusinessHandler<br/>ctx.writeAndFlush(Reply)"] --> ReplyEnc["ReplyEncoder<br/>Reply → String"]
    ReplyEnc --> TextEnc["StringEncoder<br/>String → ByteBuf"]
    TextEnc --> Prefix["LengthFieldPrepender<br/>ByteBuf → prefixed ByteBuf"]
    Prefix --> Head["HEAD / transport write"]
    Head --> Client["TCP client"]
~~~

**Điểm dễ nhầm:** Danh sách đăng ký `frameEncoder → textEncoder → replyEncoder` chính là để khi **đi ngược**, dữ liệu đi qua `replyEncoder → textEncoder → frameEncoder`. Nếu đặt `LengthFieldPrepender` sau `StringEncoder` rồi gọi `ctx.writeAndFlush` từ cuối, có nguy cơ chạy prepend **trước** khi String được đổi thành ByteBuf, gây sai kiểu hoặc bỏ qua encoder theo cách bố trí.

Thứ tự không đơn giản là “decode đầu, encode cuối”. Cần thiết kế dựa trên **chiều sự kiện** và **kiểu đầu vào/đầu ra của mỗi bước**.

### 3.3. ctx.writeAndFlush khác Channel.writeAndFlush ra sao?

- `ctx.writeAndFlush(msg)`: outbound event bắt đầu **từ `ChannelHandlerContext` của handler hiện tại** và tìm outbound handler phù hợp về phía **HEAD**. Những outbound handler nằm **sau** context đó về phía TAIL có thể không nhận message này.
- `ctx.channel().writeAndFlush(msg)` (hoặc `channel.writeAndFlush(msg)`): bắt đầu outbound từ **TAIL** của pipeline và đi về HEAD, nên có thể đi qua nhiều outbound handler hơn.
- `ctx.fireChannelRead(msg)`: phát inbound event **sau** context hiện tại về phía TAIL; không gửi ngược về HEAD.
- `ctx.pipeline().fireChannelRead(msg)`: phát inbound bắt đầu theo đường pipeline từ HEAD. Đây không phải thao tác thay thế tùy tiện cho `ctx.fireChannelRead` trong handler trung gian.

Ví dụ một encoder `AuditOutboundHandler` đặt **sau business handler**: write từ `ctx` của business có thể bỏ qua audit handler, trong khi write qua `channel` từ TAIL có thể đi qua nó. Vì vậy nếu ghi log outbound, áp hạn mức hoặc mã hóa là bắt buộc, hãy kiểm tra **tất cả vị trí phát write** có đi qua handler quan trọng ấy.

## 4. Các loại handler và ranh giới trách nhiệm

Một pipeline dễ kiểm thử nên có **hợp đồng dữ liệu** rõ cho từng lớp:

| Vai trò | Trách nhiệm nên có | Không nên biến thành |
| --- | --- | --- |
| **Frame decoder** | Tách frame và giới hạn max length | Truy vấn database, xác thực tài khoản |
| **Message decoder** | Parse format/charset/schema cơ bản | Thực hiện giao dịch nghiệp vụ |
| **Protocol handler** | Version, command, request ID, lệnh không hợp lệ, quy tắc phiên, xác thực tầng giao thức khi phù hợp | Lớp chứa toàn bộ nghiệp vụ sản phẩm |
| **Business handler** | Xử lý request hợp lệ, gọi service, tạo reply, phối hợp timeout/ACK ứng dụng | Lớp tự chia TCP bytes hoặc tự giải mã TLS |
| **Response/message encoder** | Chuyển kết quả thành format bên gửi hiểu | Thao tác DB hay thay đổi state không liên quan serialization |
| **Frame encoder** | Tạo delimiter/length prefix | Gắn meaning nghiệp vụ tùy tiện |
| **Error boundary** | Quan sát lỗi, đóng Channel/phản hồi theo policy, cleanup | Cố nuốt mọi lỗi rồi tiếp tục với state hỏng |

Phân tách này giúp thay protocol mà giữ business logic, tái sử dụng codec trong test và dễ giới hạn nguồn gây lỗi. Ví dụ đổi format từ dòng văn bản sang protobuf thường ảnh hưởng decoder/encoder và một phần protocol mapping, không nhất thiết phải viết lại toàn bộ service nghiệp vụ.

### 4.1. Protocol handler nên làm gì?

Ví dụ protocol chỉ hỗ trợ hai lệnh:

- `PING` → cần phản hồi `PONG`.
- `ECHO hello` → cần phản hồi `OK:hello`.

Protocol handler xác minh chuỗi có thuộc tập lệnh cho phép, lấy phần payload và tạo đối tượng `Request`. Nếu gặp `DELETE EVERYTHING`, nó phát lỗi `ERR unsupported-command` thay vì gửi một `String` không rõ nghĩa xuống business handler.

Tuy nhiên **format hợp lệ chưa có nghĩa được phép**: nếu hệ thống yêu cầu identity, role, hạn mức hoặc chính sách bảo mật, đặt các bước này ở protocol/security handler phù hợp, trước khi cho yêu cầu tới business. Đừng coi `StringDecoder` đã giải mã là “request được tin tưởng”.

### 4.2. Business handler nên nhận gì?

Business handler nên nhận **request có cấu trúc** và trả về **reply có cấu trúc**, không cần biết 4-byte prefix hoặc cách mã hóa UTF-8. Nó có thể biết request ID, trạng thái phiên, ngữ cảnh xác thực và lời gọi service, nhưng không nên tự tìm newline trong TCP bytes.

Khi nghiệp vụ là blocking JDBC/HTTP hoặc tính toán CPU nặng, **không chạy trực tiếp lâu trên `EventLoop`**. Một worker EventLoop có thể phục vụ nhiều Channel; callback lâu khiến các Channel khác chờ. Hãy dùng API bất đồng bộ thực sự hoặc executor có queue và concurrency giới hạn, kèm chính sách timeout, hủy, thứ tự phản hồi và ownership dữ liệu.

## 5. Ví dụ hoàn chỉnh: server TCP có ranh giới protocol và business rõ ràng

Ta dùng giao thức `[4-byte length][UTF-8 command]`. Mỗi frame có tối đa 4.096 byte **bao gồm** prefix. Server đọc `PING` hoặc `ECHO <text>`, phản hồi bằng cùng cấu trúc length-prefix.

### 5.1. Sơ đồ pipeline được chọn

~~~text
TCP inbound:
  transport -> (TLS nếu có) -> LengthFieldBasedFrameDecoder
            -> StringDecoder -> ProtocolHandler -> BusinessHandler

TCP outbound từ BusinessHandler:
  ReplyEncoder -> StringEncoder -> LengthFieldPrepender
               -> (TLS nếu có) -> transport

Thứ tự addLast(...) trên pipeline:
  frameDecoder, textDecoder, lengthPrepender, textEncoder,
  replyEncoder, protocol, business, errorBoundary
~~~

Trong cách tổ chức trên, `ProtocolHandler` chỉ nhận `String` và phát `Request`; `BusinessHandler` chỉ nhận `Request` rồi gửi `Reply`. `ReplyEncoder` tạo String theo giao thức; `StringEncoder` tạo UTF-8 ByteBuf; `LengthFieldPrepender` chèn prefix trước khi ghi.

### 5.2. Mã Java server

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class CommandProtocolServer {
    private static final int MAX_FRAME_LENGTH = 4096;

    // Đối tượng không phụ thuộc cách encode TCP/UTF-8.
    static final class Request {
        final String command;
        final String argument;

        Request(String command, String argument) {
            this.command = command;
            this.argument = argument;
        }
    }

    static final class Reply {
        final String text;

        Reply(String text) {
            this.text = text;
        }
    }

    // Inbound: String -> Request (hoặc tạo Reply cho lỗi giao thức).
    static final class ProtocolHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String text) {
            if ("PING".equals(text)) {
                ctx.fireChannelRead(new Request("PING", ""));
            } else if (text.startsWith("ECHO ")) {
                ctx.fireChannelRead(
                    new Request("ECHO", text.substring(5)));
            } else {
                ctx.writeAndFlush(new Reply("ERR unsupported-command"))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }
    }

    // Inbound: Request -> Reply. Không cần biết length prefix.
    static final class BusinessHandler
            extends SimpleChannelInboundHandler<Request> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, Request request) {
            String result;
            switch (request.command) {
                case "PING":
                    result = "PONG";
                    break;
                case "ECHO":
                    result = "OK:" + request.argument;
                    break;
                default:
                    result = "ERR internal-routing";
            }

            ctx.writeAndFlush(new Reply(result))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }

    // Outbound: Reply -> String. Netty chuyển tiếp String cho encoder trước.
    static final class ReplyEncoder
            extends MessageToMessageEncoder<Reply> {
        @Override
        protected void encode(
                ChannelHandlerContext ctx,
                Reply reply,
                List<Object> out) {
            out.add(reply.text);
        }
    }

    // Điểm kết thúc đường exception inbound.
    static final class ErrorBoundary extends ChannelInboundHandlerAdapter {
        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Demo: production phải log/classify có kiểm soát,
            // có policy riêng cho TooLongFrameException, timeout...
            cause.printStackTrace();
            ctx.close();
        }
    }

    // Dùng chung phương thức cấu hình cho server và unit test.
    static void installPlaintextPipeline(Channel ch) {
        ChannelPipeline pipeline = ch.pipeline();

        pipeline.addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                    MAX_FRAME_LENGTH, 0, 4, 0, 4))
            .addLast("textDecoder",
                new StringDecoder(StandardCharsets.UTF_8))

            // Thứ tự addLast cho outbound là NGƯỢC thứ tự xử lý.
            .addLast("lengthPrepender",
                new LengthFieldPrepender(4))
            .addLast("textEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("replyEncoder", new ReplyEncoder())

            .addLast("protocol", new ProtocolHandler())
            .addLast("business", new BusinessHandler())
            .addLast("errorBoundary", new ErrorBoundary());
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
                        installPlaintextPipeline(ch);
                    }
                });

            // Chặn thread main để chờ bind; không chặn callback I/O.
            Channel listening = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel();

            System.out.println("Command TCP server at 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Ý nghĩa của các lớp và vị trí:**

1. `LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4)` đọc 4 byte length từ offset 0; giá trị length là số byte payload; `lengthAdjustment=0` và `initialBytesToStrip=4` loại prefix khỏi frame phát xuống dưới. Giới hạn **4096 áp dụng cho toàn frame**, tức prefix cộng payload.
2. `StringDecoder` chuyển payload ByteBuf thành UTF-8 String. Đây là bước giải mã cú pháp/charset, **không chứng minh request hợp lệ hay người gửi có quyền**.
3. `ProtocolHandler` nhận String, định tuyến lệnh hợp lệ thành `Request` qua `ctx.fireChannelRead(...)`. Lệnh không hỗ trợ tạo `Reply` lỗi qua đường outbound mà không cho business xử lý.
4. `BusinessHandler` nhận `Request` (Java object thông thường), trả `Reply`. Nó không phải nhớ vị trí prefix hoặc quản lý `readerIndex`.
5. Khi `BusinessHandler` gọi `ctx.writeAndFlush(new Reply(...))`, outbound đi ngược: `ReplyEncoder` → `StringEncoder` → `LengthFieldPrepender` → socket.
6. `ErrorBoundary` đặt sau business để xử lý những exception được chuyển tiếp theo đường inbound; vì chỉ là inbound handler, nó không làm thay đổi đường outbound của business.
7. `ServerBootstrap.childHandler(...)` bảo đảm mỗi accepted TCP Channel có pipeline riêng. Các decoder/handler có trạng thái được tạo bằng `new` cho từng Channel, không dùng chung trái phép.

### 5.3. Tại sao code không dùng netcat trực tiếp?

Lệnh `PING` của giao thức **không chỉ là bốn ký tự in ra terminal**. Trên wire phải có prefix:

~~~text
00 00 00 04  50 49 4E 47    --> request PING
00 00 00 04  50 4F 4E 47    <-- reply PONG
~~~

Một `nc` thông thường nhập `PING` và Enter sẽ gửi byte văn bản cùng newline, **không tự thêm 4-byte prefix**, vì vậy server không nhận một frame hợp lệ. Hãy dùng client Netty có `LengthFieldPrepender` hoặc kiểm thử `EmbeddedChannel` ở mục 9.

**Một điểm triển khai:** `StringDecoder` thường chuyển chuỗi byte theo charset được cung cấp; nếu giao thức đòi hỏi **từ chối UTF-8 không hợp lệ một cách nghiêm ngặt**, bổ sung bước decode/validation có chính sách rõ ràng thay vì mặc định rằng nhận được String đồng nghĩa dữ liệu byte ban đầu hợp lệ.

## 6. Một client Netty phải đặt codec theo chiều ngược ra sao?

Client cùng protocol có thể dùng `Bootstrap` và `NioSocketChannel`. Vì outbound được phát qua `channel.writeAndFlush("PING")` từ TAIL, một pipeline tối thiểu như sau là đủ:

~~~java
// Trong ChannelInitializer<SocketChannel> của Netty client:
ch.pipeline()
    // Response inbound: frame -> String.
    .addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4))
    .addLast("textDecoder",
        new StringDecoder(StandardCharsets.UTF_8))

    // Request outbound: String -> ByteBuf -> length-prefixed ByteBuf.
    .addLast("lengthPrepender", new LengthFieldPrepender(4))
    .addLast("textEncoder",
        new StringEncoder(StandardCharsets.UTF_8))

    .addLast("replies", new SimpleChannelInboundHandler<String>() {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String reply) {
            System.out.println("Received reply: " + reply);
        }
    });
~~~

Sau khi kết nối thành công, client có thể gọi `channel.writeAndFlush("PING")` hoặc `channel.writeAndFlush("ECHO hello")`. Không cần `ReplyEncoder` ở client vì client gửi `String` trực tiếp; cũng không cần server-side `ProtocolHandler` nếu phía client chỉ đọc String phản hồi.

Khi ghép vào ứng dụng thật, phải thêm khởi tạo/đóng `EventLoopGroup`, `connect()` future listener, timeout, xử lý exception và cleanup. `System.out` trong handler chỉ dùng minh họa; logging đồng bộ thường xuyên có thể chặn EventLoop.

## 7. Lỗi vị trí điển hình: đọc theo kiểu dữ liệu

Giả sử ta xáo thứ tự:

~~~text
Sai #1:
  textDecoder -> frameDecoder -> business

Sai #2:
  lengthPrepender -> replyEncoder -> textEncoder -> business

Sai #3:
  frameDecoder -> textDecoder -> business -> replyEncoder
                               ctx.writeAndFlush(Reply)
~~~

### 7.1. Sai #1: message decoder trước frame decoder

`StringDecoder` có thể đổi từng `ByteBuf` thô thành String trước khi phân khung. Khi TCP chia một frame thành nhiều phần, decoder sẽ phá ranh giới dự kiến, khiến các bước sau không còn nhìn thấy layout `[length][payload]` đúng như thiết kế. Với giao thức length-prefixed, **frame decoder phải nhìn thấy bytes gốc trước**.

### 7.2. Sai #2: encoder đi ngược sai thứ tự kiểu

Nếu outbound bắt đầu từ business và đi về HEAD, chuỗi `lengthPrepender → replyEncoder → textEncoder` (theo thứ tự addLast) được đi ngược thành:

~~~text
Business -> textEncoder -> replyEncoder -> lengthPrepender
              ^              ^
       gặp Reply, nhưng   chưa kịp đổi
       đòi String        Reply thành String
~~~

`StringEncoder` không phải encoder cho `Reply`, nên không xử lý `Reply`. `ReplyEncoder` có thể phát String sau khi vị trí `StringEncoder` đã bị vượt qua; dữ liệu sẽ không được đổi đúng thành ByteBuf. Kết quả có thể là exception, sai định dạng outbound hoặc write thất bại. Giải pháp: **đặt các encoder sao cho outbound đi qua chúng theo đúng chuỗi chuyển kiểu**.

### 7.3. Sai #3: ctx.write bỏ qua encoder phía TAIL

Khi `ReplyEncoder` nằm sau business handler, `ctx.writeAndFlush(reply)` của business **bắt đầu từ context của business** và đi ngược về HEAD, nên có thể không đi qua ReplyEncoder. Thay vì thử đổi sang `channel.writeAndFlush` để “chữa cháy” mà không hiểu tác động tới các handler khác, nên **bố trí encoder bắt buộc trước vị trí phát write**.

### 7.4. Bảng kiểm tra nhanh kiểu dữ liệu

| Handler | Đầu vào hợp lệ | Nếu nhận sai kiểu |
| --- | --- | --- |
| `LengthFieldBasedFrameDecoder` | `ByteBuf` có length header và payload | Không thể dùng String làm frame bytes |
| `StringDecoder` | `ByteBuf` chứa bytes cần decode | Không tự xử lý `Request` object |
| `ProtocolHandler` của ví dụ | `String` đã decode | Không nhận byte thô; lỗi framing chưa được giải |
| `BusinessHandler` của ví dụ | `Request` | Không tự parse String hay ByteBuf |
| `ReplyEncoder` | `Reply` | Không có trách nhiệm đổi String thành bytes |
| `StringEncoder` | `CharSequence/String` | Không tự encode Reply object tùy ý |
| `LengthFieldPrepender` | `ByteBuf` payload | Không tự giải thích request nghiệp vụ |

**Khi debug outbound:** log kiểu của message *trước và sau* một outbound handler và vị trí của handler trên pipeline. Hạn chế log nội dung nhạy cảm, không làm log đồng bộ quá nhiều trên EventLoop.

## 8. TLS và xử lý bảo mật nên đặt ở đâu?

Với TCP qua TLS, pipeline thường có `SslHandler` **gần HEAD**, để dữ liệu từ socket được giải mã trước khi các decoder ứng dụng xử lý, và chiều outbound đi qua mã hóa TLS cuối cùng trước khi ra socket:

~~~text
               inbound:
socket -> SslHandler -> frameDecoder -> textDecoder
                     -> protocol/auth -> business

               outbound:
business -> replyEncoder -> textEncoder -> lengthPrepender
         -> SslHandler -> socket
~~~

Trong `ChannelInitializer`, trước khi gọi `installPlaintextPipeline(ch)`, có thể cài:

~~~java
// sslContext là SslContext cho server đã cấu hình cert/key phù hợp.
ch.pipeline().addLast("tls", sslContext.newHandler(ch.alloc()));
installPlaintextPipeline(ch);
~~~

Cần chú ý:

- `channelActive()` của TCP **không có nghĩa TLS handshake đã hoàn tất**. Theo dõi `SslHandler.handshakeFuture()` hoặc sự kiện handshake phù hợp, áp timeout.
- `SslHandler` giải mã ciphertext; frame decoder tiếp theo đọc **plaintext byte stream**. Không đặt frame decoder ứng dụng trước `SslHandler` nếu protocol thiết kế trên plaintext.
- TLS xác thực và bảo vệ kênh truyền theo cấu hình, **không thay thế** authorization và validation nghiệp vụ.
- Không dùng cùng `SslHandler` của TLS stream trực tiếp như một implementation DTLS cho UDP; UDP cần cách bảo vệ datagram riêng.
- Chứng chỉ, trust anchors, phiên bản TLS và chính sách xác thực phải được cấu hình theo môi trường thực, không bỏ xác minh peer tùy tiện.

## 9. Kiểm thử pipeline không cần socket bằng EmbeddedChannel

`EmbeddedChannel` cho phép tạo pipeline giống server, đưa `ByteBuf` inbound qua decoder rồi quan sát dữ liệu outbound. Đây là cách nhanh để kiểm tra **vị trí handler, đúng kiểu, framing chia/gộp và kết quả đã mã hóa**.

Ví dụ JUnit 5 dưới đây dùng `CommandProtocolServer.installPlaintextPipeline(...)` trong cùng package với server ở mục 5. Mỗi test tạo một pipeline mới để các decoder có trạng thái tích lũy byte riêng.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CommandPipelineTest {

    private static EmbeddedChannel newChannel() {
        return new EmbeddedChannel(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel ch) {
                CommandProtocolServer.installPlaintextPipeline(ch);
            }
        });
    }

    private static ByteBuf wire(String payload) {
        byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);
        return Unpooled.buffer(4 + bytes.length)
            .writeInt(bytes.length)   // 4-byte big-endian length
            .writeBytes(bytes);
    }

    private static String readFramedReply(EmbeddedChannel ch) {
        ByteBuf buf = ch.readOutbound();
        assertNotNull(buf);
        try {
            int length = buf.readInt();
            assertEquals(length, buf.readableBytes());
            return buf.toString(StandardCharsets.UTF_8);
        } finally {
            buf.release();             // Test nhận ownership outbound.
        }
    }

    @Test
    void partialFrameWaitsUntilAllBytesArrive() {
        EmbeddedChannel ch = newChannel();
        try {
            // Prefix = 4; chia làm hai lần đưa vào inbound pipeline.
            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 0})));
            assertNull(ch.readOutbound());

            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{
                    0, 4, 'P', 'I', 'N', 'G'
                })));
            assertEquals("PONG", readFramedReply(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneReadYieldTwoBusinessResponses() {
        EmbeddedChannel ch = newChannel();
        try {
            ByteBuf combined = Unpooled.wrappedBuffer(
                wire("PING"), wire("ECHO hi"));
            assertFalse(ch.writeInbound(combined));

            assertEquals("PONG", readFramedReply(ch));
            assertEquals("OK:hi", readFramedReply(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unsupportedCommandIsStoppedAtProtocolLayer() {
        EmbeddedChannel ch = newChannel();
        try {
            assertFalse(ch.writeInbound(wire("UNKNOWN")));
            assertEquals(
                "ERR unsupported-command", readFramedReply(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Vì sao các assertion có ý nghĩa?**

- `writeInbound(...)` trả `false` vì không còn message trong **inbound queue của EmbeddedChannel**: các business/protocol handler đã tiêu thụ message hoặc decoder đang tích lũy frame. Điều đó **không có nghĩa outbound không được tạo**.
- Đợt đầu chỉ có 2 byte length prefix, chưa đủ header. Decoder phải chờ tiếp và **không phát Request**.
- Đợt tiếp theo đủ 4 byte header và `PING`, protocol handler phát Request, business tạo Reply, encoder biến thành `[length=4][PONG]`.
- Test gộp hai frame xác nhận một `ByteBuf` inbound có thể dẫn đến **hai response**.
- Test lệnh không hỗ trợ xác nhận việc chặn được quyết định ở **tầng giao thức**, không phải parser byte hay nghiệp vụ.
- Hàm `readFramedReply` phải `release()` outbound ByteBuf do test đọc ra; `finishAndReleaseAll()` dọn các message còn nằm trong Channel khi kết thúc.

**Phân biệt kiểm thử:** `EmbeddedChannel` xác minh logic handler và pipeline, không tự chứng minh TCP server thật bind được, boss/worker phân chia thread thế nào, TLS handshake qua mạng hay client chậm tác động đến socket thực. Những phần này cần integration test và đo đạc trên transport thích hợp.

### 9.1. Bài test khi đổi thứ tự encoder

Hãy cố tình đảo `replyEncoder` với `textEncoder` và chạy bộ test. Dự kiến dữ liệu outbound không còn qua chuỗi kiểu `Reply → String → ByteBuf → prefixed ByteBuf` như mong muốn; test sẽ phát hiện không có ByteBuf đúng cấu trúc hoặc lỗi write. Sau đó đưa thứ tự về đúng và bổ sung test làm regression guard.

Đây là cách dùng `EmbeddedChannel` **để chứng minh** thứ tự handler có ảnh hưởng, thay vì chỉ tranh luận dựa vào sơ đồ.

## 10. ByteBuf ownership đi qua những lớp nào?

Một pipeline có nhiều handler thì quyền sở hữu message phải rõ ở **từng bước chuyển**.

| Trường hợp | Quy tắc |
| --- | --- |
| `ChannelInboundHandlerAdapter` chỉ quan sát rồi chuyển tiếp `ByteBuf` | Gọi `ctx.fireChannelRead(msg)`; không release cùng ownership đã chuyển |
| Handler nhận `ByteBuf` và tiêu thụ hẳn | `ReferenceCountUtil.release(msg)` trong mọi nhánh hoàn tất, kể cả ngoại lệ |
| `ByteToMessageDecoder` tích lũy frame | Để decoder quản lý cumulation và phát frame; không lấy buffer nội bộ rồi tự release |
| `SimpleChannelInboundHandler<ByteBuf>` | Mặc định auto-release message được xử lý sau `channelRead0` |
| Handler gửi chính `ByteBuf` đang auto-release | Thường `msg.retain()` trước khi chuyển quyền sở hữu cho outbound write |
| `MessageToMessageDecoder/Encoder` | Có cơ chế auto-release message đầu vào của lớp; khi tạo output phải chuyển ownership đúng hợp đồng |
| Handler đưa `ByteBuf` sang executor/task async | Dùng copy có giới hạn hoặc retain/release rõ trách nhiệm và thời điểm |
| Output là `String`/`Request`/`Reply` POJO | Không thuộc reference-counting chỉ vì đi qua pipeline; vẫn quản lý lifetime và queue phù hợp |

Trong ví dụ `CommandProtocolServer`, `LengthFieldBasedFrameDecoder` và `StringDecoder` thực hiện phần quản lý ByteBuf phù hợp với lớp hỗ trợ của Netty, còn `ProtocolHandler`/`BusinessHandler` chỉ dùng Java object. Điều này giảm đáng kể nguy cơ business code truy cập buffer đã release.

**Một lỗi điển hình:**

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    // SAI: đã bàn giao msg rồi vẫn tự release!
    ReferenceCountUtil.release(msg);
}
~~~

Bên nhận có thể sử dụng đối tượng đã bị giải phóng. Nếu muốn vừa ghi audit vừa forward, nên chỉ đọc những thông tin cần thiết **trong callback** hoặc tạo một bản sao có ownership rõ ràng, không giữ trực tiếp buffer mà không retain.

## 11. Handler giao thức và nghiệp vụ khi xử lý lỗi

Lỗi phát sinh ở những tầng khác nhau nên có phản ứng phù hợp:

| Nguồn lỗi | Ví dụ | Chính sách thường cân nhắc |
| --- | --- | --- |
| **Framing** | Prefix không hợp lệ, frame quá dài, thiếu byte khi đóng | Giới hạn frame, đóng kết nối hoặc trả lỗi nếu còn giao thức an toàn để trả |
| **Message decode** | Dữ liệu UTF-8/syntax không hợp lệ | Từ chối message, nêu lỗi giao thức hoặc đóng kết nối |
| **Protocol** | Lệnh không được hỗ trợ, version sai, thiếu request ID | Reply lỗi theo protocol; không đưa request xuống business |
| **Authentication/authorization** | Token hết hạn, không có quyền, vượt quota | Trả lỗi có kiểm soát, giới hạn thử lại, không leak dữ liệu |
| **Business** | Dịch vụ phụ thuộc timeout, object không tồn tại | Kết quả nghiệp vụ có cấu trúc và deadline |
| **Outbound encode** | Reply không serialize được, kiểu message không khớp | Ghi log lỗi, thất bại future, đóng Channel nếu không thể khôi phục |
| **Transport** | Client đóng socket, write fail | Release tài nguyên và hủy công việc liên quan |

Lỗi do `LengthFieldBasedFrameDecoder` có thể khiến decoder không còn đồng bộ với stream nếu tiếp tục đọc tùy tiện; không nên biến mọi lỗi thành `"ERR"` rồi giữ kết nối sống mãi. Ngược lại, command không hỗ trợ nhưng frame hợp lệ có thể trả một lỗi protocol có cấu trúc mà không cần đóng.

Trong ví dụ, `ErrorBoundary` đóng Channel khi một exception được chuyển đến. Đây là **chính sách tối giản cho bài học**, không phải chuẩn duy nhất cho mọi ứng dụng. Trong production, phân loại lỗi, hạn chế thông tin nhạy cảm trong log, đặt metrics và kiểm tra những write đang chờ.

## 12. Backpressure và không chặn EventLoop

Một pipeline đặt đúng codec vẫn có thể quá tải: có thể có nhiều frame được giải mã và business handler sinh response nhanh hơn client đọc. Một `EventLoop` thường phục vụ **nhiều Channel**; một callback chặn có thể làm các Channel khác chậm.

### 12.1. Giới hạn ở từng tầng

- **Frame decoder:** max frame length 4096 trong ví dụ, bảo vệ khỏi length prefix quá lớn.
- **Protocol handler:** giới hạn số command, session state, request ID, tỷ lệ lệnh lỗi.
- **Business handler:** giới hạn số request đang xử lý, timeout, queue, concurrency và hủy.
- **Outbound:** theo dõi `Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark` và hạn mức hàng đợi ứng dụng.
- **TLS:** cấu hình timeout handshake, phiên bản protocol, chứng chỉ và các hạn mức phía bảo mật.
- **EventLoop:** tránh `Thread.sleep()`, `Future.get()`, JDBC/HTTP đồng bộ, blocking logging hoặc CPU loop nặng trong callback.

**Cảnh báo:** `Channel.isWritable()` liên quan đến trạng thái khả năng ghi của Channel và hàng đợi outbound, không phải cùng API với `ByteBuf.isWritable()`. `writeAndFlush()` trả `ChannelFuture` phản ánh kết quả thao tác ghi của Netty, **không phải** bằng chứng client đã xử lý reply nghiệp vụ.

Nếu muốn tạm dừng inbound bằng `AUTO_READ=false`, phải có chính sách `read()`/resume dựa trên sức chứa thực và tránh kẹt với frame chưa đủ byte. Nếu offload business sang executor, giới hạn queue và bảo đảm `ByteBuf` ownership/correlation ID khi kết quả về không theo thứ tự request.

### 12.2. Handler có state và @Sharable

Pipeline thuộc về **từng Channel**, nhưng một handler có thể được dùng chung giữa nhiều pipeline **chỉ khi được thiết kế an toàn**. Các decoder có state tích lũy byte và business handler giữ trạng thái phiên thường cần **instance riêng cho từng Channel**. Không đánh dấu `@Sharable` cho một handler chỉ để Netty cho phép gắn lại nếu field trong handler chứa state không được phân tách theo Channel.

Trong ví dụ `installPlaintextPipeline(ch)`, mỗi lần gọi đều tạo mới `LengthFieldBasedFrameDecoder`, `StringDecoder`, `ReplyEncoder`, `ProtocolHandler`, `BusinessHandler` và `ErrorBoundary`. Vì vậy mỗi kết nối có đường xử lý và state riêng.

## 13. TCP, UDP và Unix domain socket: điểm giống và khác

Thứ tự trách nhiệm **codec → protocol → business** có thể áp dụng cho nhiều transport, nhưng lớp framing và message đầu vào khác nhau:

| Transport | Message thô inbound | Có cần stream framing? | Cách tổ chức thường gặp |
| --- | --- | --- | --- |
| **TCP** | `ByteBuf` dòng byte | **Có** nếu ứng dụng có ranh giới request | `ServerBootstrap`, child `NioSocketChannel`, frame decoder trong child pipeline |
| **UDP** | `DatagramPacket` chứa `ByteBuf` + địa chỉ sender/recipient | **Không theo kiểu TCP stream**; datagram đã giữ ranh giới gói | `Bootstrap` + `NioDatagramChannel`; protocol handler xử lý từng datagram |
| **Unix domain stream** | `ByteBuf` dòng byte cục bộ | **Có** khi giao thức cần frame | Channel UDS stream phù hợp platform, pipeline tương tự TCP stream |

Với UDP, không nên chỉ sao chép `LengthFieldBasedFrameDecoder` vào pipeline rồi kỳ vọng nó tự xử lý `DatagramPacket` như một `ByteBuf` TCP. Cần decoder hoặc adapter phù hợp với `DatagramPacket` và quy tắc giao thức datagram, đặc biệt nếu ứng dụng dùng nhiều packet cho một giao dịch.

Trong hệ thống có TLS qua TCP, `SslHandler` nên đứng trước codec plaintext như đã mô tả. Bảo mật datagram (ví dụ DTLS) **không đồng nhất** với stream TLS.

## 14. Checklist review thứ tự handler

- [ ] Ghi rõ pipeline đang gắn với server Channel, accepted child Channel hay datagram Channel.
- [ ] Có sơ đồ inbound và outbound, không chỉ một danh sách handler theo `addLast`.
- [ ] TCP stream có frame decoder trước message decoder, và max frame được giới hạn.
- [ ] Protocol handler chỉ nhận message đúng kiểu; request không hợp lệ không tới business.
- [ ] Business handler nhận dữ liệu có cấu trúc, không phụ thuộc readerIndex hoặc prefix byte.
- [ ] Mọi write từ business/protocol đều đi qua các outbound encoder bắt buộc.
- [ ] Thứ tự encode khi đi ngược là `Reply → String → ByteBuf → prefixed ByteBuf`.
- [ ] Nếu có TLS, `SslHandler` giải mã trước frame decoder và mã hóa cuối đường outbound.
- [ ] Lỗi framing/decode/protocol/business được phân loại; exception không bị nuốt âm thầm.
- [ ] Handler có state riêng tạo instance theo Channel; `@Sharable` chỉ dùng khi an toàn.
- [ ] Quyền sở hữu `ByteBuf`/`DatagramPacket` được chuyển và release đúng hợp đồng.
- [ ] Callback I/O không chặn EventLoop; executor có giới hạn và chính sách overload.
- [ ] Có backpressure, giới hạn frame, giới hạn outstanding request và timeout.
- [ ] `EmbeddedChannel` test được split/coalesced frames, command lỗi và outbound wire format.
- [ ] Integration test xác minh kết nối thật, TLS, slow consumer và shutdown có kiểm soát.

## 15. Bài tập tự thực hành

**Bài A — vẽ hai chiều.** Từ danh sách `frameDecoder, textDecoder, lengthPrepender, textEncoder, replyEncoder, protocol, business`, hãy vẽ inbound từ socket và outbound từ `ctx` của business. Đánh dấu những handler bị bỏ qua ở mỗi chiều. Nếu đưa `replyEncoder` ra sau business, điều gì xảy ra?

**Bài B — thay protocol.** Bổ sung lệnh `UPPER <text>`. Chỉ thay `ProtocolHandler` để tạo Request có command mới và `BusinessHandler` để xử lý nội dung; giữ nguyên frame decoder, message decoder và response encoder. Viết test cho `UPPER tiếng việt` để kiểm chứng length prefix tính theo **byte UTF-8**.

**Bài C — lệnh sai.** Gửi `DELETE ALL`. Giải thích tại sao `ProtocolHandler` phải chặn lệnh và không cho business chạy. Test wire output chứa `ERR unsupported-command` đúng length prefix.

**Bài D — thử đảo encoder.** Thay thứ tự `replyEncoder` và `textEncoder`. Dùng `EmbeddedChannel` xác minh phản hồi không còn có kiểu wire như mong đợi. Khôi phục thứ tự và bổ sung test chống hồi quy.

**Bài E — tách business async.** Thay `PING` bằng lệnh gọi database giả lập chậm. Thiết kế execution boundary dùng API async hoặc executor bounded; mô tả timeout, cancellation, thứ tự phản hồi, `Channel.isWritable()` và ownership của message.

**Bài F — thêm TLS.** Đặt `SslHandler` vào pipeline. Giải thích inbound byte mã hóa được chuyển thành plaintext trước bước nào; outbound được mã hóa sau bước nào. Tại sao `channelActive()` chưa chứng minh TLS handshake hoàn thành?

Tự đánh giá nhanh:

1. Vì sao `StringEncoder` không thể tự mã hóa một `Reply` class tùy ý?
2. `ctx.writeAndFlush` bắt đầu từ đâu so với `channel.writeAndFlush`?
3. Khi có hai frame trong một `ByteBuf` TCP, protocol handler nhận mấy String?
4. Thứ tự đúng giữa `LengthFieldPrepender` và `StringEncoder` trong **danh sách addLast** là gì khi outbound đi từ business về HEAD?
5. Ai quyết định request có quyền thực hiện giao dịch: frame decoder hay handler phía sau?
6. Làm sao phát hiện encoder bị bỏ qua mà không phải mở socket thật?
7. Handler có `ByteBuf` trong field dùng chung giữa nhiều Channel có những rủi ro gì?

**Tiêu chí hoàn thành:** Bạn giải thích được từng mũi tên trong hai chiều pipeline, tự lắp chuỗi codec/protocol/business của ví dụ, viết test kiểm tra frame đầu vào và cấu trúc byte đầu ra, đồng thời biết đặt bảo mật, giới hạn tải và xử lý lỗi ở đúng ranh giới.

## 16. Tài liệu tham khảo chính thức

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — cấu trúc pipeline, handler và client/server.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — chiều inbound/outbound và thứ tự propagation.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — điểm bắt đầu của `ctx.write` và `ctx.fireChannelRead`.
- [`LengthFieldBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — đọc length prefix và giới hạn frame.
- [`LengthFieldPrepender` API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html) — thêm length prefix ở chiều outbound.
- [`StringDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringDecoder.html) và [`StringEncoder` API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringEncoder.html) — chuyển UTF-8.
- [`MessageToMessageEncoder` API](https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html) — chuyển kiểu message outbound.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử handler/pipeline.
- [Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — quyền sở hữu `ByteBuf`.

*Lưu ý phiên bản:* Nội dung và mã ví dụ dựa trên API Netty 4.x. Cấu hình và hành vi cụ thể cần đối chiếu dependency Netty của dự án; các bài test trong tài liệu minh họa logic, chưa thay thế vòng Content QA chuyên sâu hoặc kiểm thử tích hợp trên transport thật.
