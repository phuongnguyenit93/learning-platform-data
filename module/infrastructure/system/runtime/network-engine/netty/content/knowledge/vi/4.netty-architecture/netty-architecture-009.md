# Transport, codec và logic giao thức ứng dụng

> **Chương:** Kiến trúc Netty  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty; hiểu EventLoop, Channel, pipeline handler, codec, các transport TCP/UDP, ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel.

Một server có thể kết nối thành công, đọc được byte và vẫn xử lý sai yêu cầu. Nguyên nhân thường là ba trách nhiệm bị trộn lẫn: **transport** chuyển byte qua mạng; **codec** biến byte thành thông điệp có cấu trúc và ngược lại; **logic giao thức ứng dụng** quyết định thông điệp có hợp lệ, có ý nghĩa gì và phải phản hồi như thế nào.

Netty có sẵn những trừu tượng để phân chia ba phần này. Hiểu ranh giới giữa chúng giúp đổi transport, tái sử dụng codec, kiểm thử nghiệp vụ độc lập, giới hạn bộ nhớ và không chặn EventLoop.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò của **transport**, **framing/codec** và **logic giao thức ứng dụng** trong một dịch vụ Netty.
2. Giải thích dữ liệu đi từ socket qua `Channel`, `EventLoop`, `ChannelPipeline`, inbound/outbound handlers rồi trở lại socket.
3. Chọn cách đóng khung thông điệp TCP đúng với giao thức: delimiter, length-prefix, fixed-length hoặc parser có trạng thái.
4. Đặt encoder và decoder đúng chỗ để `ctx.writeAndFlush(...)` tạo ra bytes theo đúng định dạng wire protocol.
5. Xây một TCP server Netty 4.x minh họa giao thức length-prefixed, có tách transport, codec và handler nghiệp vụ.
6. Viết kiểm thử `EmbeddedChannel` cho thông điệp chia mảnh và phản hồi, đồng thời hiểu giới hạn của kiểm thử không có socket thật.
7. Nhận diện các rủi ro: ByteBuf leak, đóng khung sai, handler chặn EventLoop, backpressure thiếu kiểm soát, lỗi TLS và nhầm giữa TCP với UDP.

## 2. Ba lớp xử lý: mỗi lớp trả lời câu hỏi nào?

Xét hệ thống nhận lệnh `PING` từ client và trả `PONG`. Trên mạng, hai bên không truyền trực tiếp đối tượng `String` của Java. Họ phải thống nhất **wire protocol**: một dãy byte theo định dạng đã quy ước.

```mermaid
flowchart LR
    A["Client TCP socket"] --> T["Transport: Channel / EventLoop"]
    T --> F["Framing decoder: byte stream → frame"]
    F --> D["Message decoder: frame → command"]
    D --> B["Logic giao thức: PING → PONG"]
    B --> E["Message encoder: response → bytes"]
    E --> L["Framing encoder: thêm length prefix"]
    L --> T
```

| Lớp | Câu hỏi chính | Thành phần Netty thường dùng | Không nên chịu trách nhiệm |
| --- | --- | --- | --- |
| **Transport** | Byte đến/đi như thế nào, kết nối mở/đóng ra sao? | `NioSocketChannel`, `NioServerSocketChannel`, `DatagramChannel`, `EventLoopGroup`, `ChannelFuture` | Hiểu `PING` là lệnh nghiệp vụ |
| **Codec** | Dãy byte nào là một message hoàn chỉnh; biểu diễn message bằng kiểu gì? | `ByteToMessageDecoder`, `MessageToMessageDecoder`, `MessageToByteEncoder`, `LengthFieldBasedFrameDecoder`, `StringDecoder`, `LengthFieldPrepender` | Gọi database, quyết định quyền truy cập hoặc kết quả nghiệp vụ |
| **Logic giao thức ứng dụng** | Message có hợp lệ, được phép và cần phản hồi gì? | `SimpleChannelInboundHandler<T>`, dịch vụ nghiệp vụ, state machine theo phiên | Tự tách TCP byte stream hoặc gọi API socket thủ công |

Ba lớp là **phân chia trách nhiệm về thiết kế**, không nhất thiết tương ứng ba tiến trình hay ba thread. Một `ChannelPipeline` có thể chứa nhiều handler ở mỗi lớp codec hoặc ứng dụng.

### Hai khái niệm dễ nhầm

- **Codec** (*encoder/decoder*) mô tả cách **biểu diễn và giải mã** dữ liệu. Ví dụ chuyển `String` thành UTF-8 hay thêm trường độ dài.
- **Giao thức ứng dụng** (*application protocol*) quy định **ngữ nghĩa** của message. Ví dụ lệnh `PING` có nghĩa yêu cầu kiểm tra kết nối, phản hồi phải là `PONG`; lệnh không biết phải trả `ERR`.

Một giao thức hoàn chỉnh phải định nghĩa cả **định dạng trên dây** lẫn **ngữ nghĩa**. Tách phần kỹ thuật biểu diễn dữ liệu khỏi xử lý nghiệp vụ giúp thay đổi một phía mà ít ảnh hưởng phía còn lại.

## 3. Transport: Channel, EventLoop và socket

Ở Netty, transport cung cấp cách giao tiếp với hệ điều hành và loại kênh I/O cụ thể:

- `NioServerSocketChannel`: kênh TCP server dùng Java NIO để **lắng nghe và chấp nhận** kết nối.
- `NioSocketChannel`: kênh TCP của **một kết nối** client/server.
- `NioDatagramChannel`: kênh UDP dùng Java NIO, nhận/gửi các datagram có ranh giới.
- Các native transport như epoll hoặc kqueue có thể được dùng khi thư viện, nền tảng và phiên bản Netty tương thích. API khởi tạo kênh và EventLoopGroup phải khớp transport.

**Transport không quyết định giao thức nghiệp vụ.** Một `NioSocketChannel` có thể phục vụ lệnh văn bản, payload nhị phân, JSON hoặc giao thức tùy chỉnh. Ngược lại, cùng một cấu trúc command/response có thể được tái sử dụng trong những transport khác, với điều chỉnh framing/địa chỉ/vòng đời cho phù hợp.

### EventLoop giữ vai trò gì?

Với cấu hình TCP server phổ biến:

1. `ServerBootstrap` tạo server channel và cấu hình một boss `EventLoopGroup` để tiếp nhận kết nối.
2. Mỗi kết nối chấp nhận được đại diện bằng một child `SocketChannel`, thường đăng ký với một worker `EventLoop`.
3. Worker EventLoop theo dõi trạng thái I/O, đọc/ghi qua transport và kích hoạt các sự kiện trong `ChannelPipeline` của child Channel.
4. Một EventLoop thường phục vụ **nhiều Channel**, vì vậy handler phải xử lý ngắn, không chặn bằng `Thread.sleep()`, truy vấn DB blocking hay đợi future với `sync()` trên chính EventLoop.

```text
Boss EventLoop ── accept ──> child SocketChannel A ──┐
                                                   ├─ worker EventLoop #1
                               child SocketChannel B ──┘
                               child SocketChannel C ─── worker EventLoop #2

Mỗi child Channel có ChannelPipeline riêng.
```

Cách bố trí boss/worker không yêu cầu một thread riêng cho mỗi client. Tuy nhiên, trạng thái dùng chung giữa nhiều handler hoặc task chạy ngoài EventLoop vẫn cần thiết kế đồng bộ phù hợp.

### TCP là byte stream, không phải tập message

Giả sử client ghi hai message liên tiếp:

```text
write("PING")
write("ECHO hi")
```

Phía server có thể đọc thành `"PINGECHO hi"` trong một lần, hoặc `"PI"` rồi `"NGECHO hi"`. TCP duy trì thứ tự byte nhưng **không bảo toàn ranh giới các lần write**. Transport không thể biết `PING` kết thúc ở đâu nếu không có **quy tắc framing**.

Vì vậy, **không parse lệnh trong handler ngay từ một `ByteBuf` thô mà giả định mỗi `channelRead` là một lệnh**.

## 4. Codec: từ byte stream đến message hoàn chỉnh

Đối với TCP, quá trình decode thường chia thành hai bước:

1. **Frame decoder** đọc/cộng dồn byte để lấy ra từng **khung thông điệp** có biên xác định.
2. **Message decoder** biến payload của frame thành kiểu dữ liệu mà nghiệp vụ hiểu được (`String`, DTO, object nhị phân...).

Ở chiều gửi, quá trình đảo lại:

1. **Message encoder** biến phản hồi ứng dụng thành bytes payload.
2. **Frame encoder** thêm header/delimiter/chiều dài cho đúng wire protocol.

Các kỹ thuật framing thông dụng:

| Framing | Ý tưởng | Netty handler ví dụ | Giới hạn/điểm cần chú ý |
| --- | --- | --- | --- |
| Ký tự phân cách | Message kết thúc bằng `\n` | `LineBasedFrameDecoder`, `DelimiterBasedFrameDecoder` | Không cho phép delimiter xuất hiện tự do nếu không escape; cần max frame |
| Trường độ dài | Header ghi số byte payload | `LengthFieldBasedFrameDecoder`, `LengthFieldPrepender` | Thống nhất byte order, độ rộng, max length, có tính header hay không |
| Độ dài cố định | Mỗi message có đúng N byte | `FixedLengthFrameDecoder` | Chỉ phù hợp message có kích thước cố định |
| Parser giao thức | Tự đọc header, state machine và body | `ByteToMessageDecoder` tùy chỉnh | Phải xử lý byte chưa đủ, giới hạn bộ nhớ và format lỗi |

### Ví dụ wire protocol dùng length prefix

Ta chọn một giao thức học tập có định dạng:

```text
+------------------------+------------------------------+
| Length (4 byte, uint32)| Payload (Length byte, UTF-8) |
+------------------------+------------------------------+
     network byte order          "PING" / "ECHO hello"
```

Quy ước:

- Trường `Length` dài **4 byte, big-endian**, ghi **số byte của payload**, không bao gồm 4 byte header.
- Payload là chuỗi UTF-8, độ dài từ 0 đến **65.536 byte**.
- Một kết nối TCP có thể mang nhiều frame nối tiếp nhau. Không cần ký tự newline.
- Câu lệnh hợp lệ: `PING` hoặc `ECHO <text>`.
- Phản hồi: `PONG` cho `PING`, `<text>` cho `ECHO <text>`, `ERR unknown_command` khi không nhận ra lệnh.
- Đây là giao thức minh họa, chưa có xác thực, version, request ID hay cơ chế multiplex yêu cầu.

Ví dụ `PING` được mã hóa thành:

```text
Header length=4: 00 00 00 04
Payload "PING":  50 49 4E 47

Wire bytes: 00 00 00 04 50 49 4E 47
```

Giao thức này tạo điều kiện thấy rõ sự khác nhau giữa **frame decoder**, **string decoder** và **handler thực thi lệnh**.

### Decoder xử lý phân mảnh TCP như thế nào?

Nếu bytes đến theo hai lần:

```text
Lần đọc 1: 00 00
Lần đọc 2: 00 04 50 49 4E 47
```

`LengthFieldBasedFrameDecoder` giữ phần header chưa đủ, chờ đủ 4 byte length và 4 byte payload rồi mới phát ra **một `ByteBuf` payload**. `StringDecoder` sau đó tạo một `String` `"PING"`. Business handler không cần tự ghi state machine cho từng mảnh TCP.

Cách dùng:

```java
new LengthFieldBasedFrameDecoder(
    64 * 1024 + 4, // Tổng kích thước frame tối đa: header + payload
    0,             // Length field nằm ở offset 0
    4,             // 4 byte biểu diễn length
    0,             // Length field chỉ tính payload
    4              // Strip 4 byte header khỏi frame đầu ra
);
```

Decoder mặc định dùng byte order big-endian. Nếu client gửi độ dài khác chuẩn hoặc vượt max frame, cần xử lý exception và chính sách đóng kết nối phù hợp. **Một limit cho inbound không tự giới hạn outbound**, và limit của frame không thay thế hạn mức tổng bộ nhớ/kết nối.

### Payload Unicode và giới hạn theo byte

`Length` đếm **byte UTF-8**, không phải số ký tự Java. Một ký tự Unicode có thể chiếm nhiều byte. Nếu tự viết encoder tính `message.length()` thay cho kích thước bytes thì header sẽ sai.

Ở ví dụ dưới, `StringEncoder(StandardCharsets.UTF_8)` tạo bytes, sau đó `LengthFieldPrepender(4)` mới tính số byte và thêm header. Vì vậy length được tính trên payload đã encode. Với giao thức cần **từ chối UTF-8 không hợp lệ**, hãy dùng decoder kiểm tra nghiêm ngặt (ví dụ `CharsetDecoder` với `CodingErrorAction.REPORT`) thay vì mặc định chấp nhận hành vi thay thế ký tự của một số decoder.

## 5. Logic giao thức ứng dụng: quyết định ý nghĩa, không đụng chi tiết socket

Khi đã nhận được message `"PING"`, lớp ứng dụng cần quyết định phản hồi `"PONG"`. Logic này không cần biết rằng byte đến qua socket TCP NIO, epoll hay đã bị chia làm bao nhiêu lần đọc.

Ví dụ quy tắc:

| Request sau khi decode | Xử lý nghiệp vụ | Response trước khi encode |
| --- | --- | --- |
| `PING` | Xác nhận server có thể trả lời | `PONG` |
| `ECHO xin chào` | Trích phần sau `ECHO ` | `xin chào` |
| `ECHO ` | Phản hồi chuỗi rỗng | `""` (frame có payload 0 byte) |
| `UNKNOWN` | Lệnh không hỗ trợ | `ERR unknown_command` |

Ở hệ thống thực, lớp logic còn có thể cần **xác thực, quyền hạn, quản lý session, request ID, timeout, kiểm tra phiên bản và mã lỗi**. Các quy định đó thuộc giao thức ứng dụng hoặc tầng nghiệp vụ; đừng nhét vào frame decoder chỉ biết ranh giới byte.

Nên tách tiếp các trách nhiệm:

- **Transport configuration:** Chọn `ServerBootstrap`, `Channel`, `EventLoopGroup`, socket options.
- **Protocol pipeline:** Tạo các decoder/encoder và handler.
- **Protocol handler:** Kiểm tra lệnh, điều phối gọi service, tạo response.
- **Domain service:** Xử lý dữ liệu và quy tắc nghiệp vụ không phụ thuộc Netty; dùng API async khi có I/O chậm.

Với một giao thức phức tạp, có thể định nghĩa các kiểu như `PingRequest`, `EchoRequest`, `ProtocolResponse` thay cho `String`; codec sẽ chịu trách nhiệm parse/serialize DTO, handler chỉ xử lý kiểu dữ liệu hợp lệ.

## 6. Hướng inbound/outbound trong ChannelPipeline

Thứ tự handler là một phần của thiết kế. Với giao thức length-prefix, pipeline của mỗi TCP child Channel được thêm theo thứ tự:

```text
HEAD
  |
  v
[LengthFieldBasedFrameDecoder]  inbound: TCP bytes → payload ByteBuf
  |
  v
[StringDecoder]                 inbound: payload ByteBuf → String
  |
  v
[LengthFieldPrepender]          outbound: payload ByteBuf → framed ByteBuf
  |
  v
[StringEncoder]                 outbound: String → payload ByteBuf
  |
  v
[ProtocolHandler]               inbound: xử lý String, writeAndFlush(response)
  |
  v
TAIL
```

**Inbound** duyệt từ `HEAD` tới `TAIL`, gọi các inbound handlers phù hợp; **outbound** duyệt từ vị trí phát thao tác về `HEAD`, gọi các outbound handlers phù hợp.

Khi `ProtocolHandler` gọi `ctx.writeAndFlush("PONG")`, sự kiện outbound **bắt đầu từ context của chính handler đó và đi ngược**:

```mermaid
flowchart LR
    B["ProtocolHandler: String PONG"] --> E["StringEncoder: 50 4F 4E 47"]
    E --> L["LengthFieldPrepender: 00 00 00 04 + payload"]
    L --> T["HEAD / transport: ghi bytes TCP"]
```

Đây là lý do `StringEncoder` được thêm **trước** `ProtocolHandler` trong thứ tự khai báo. Nếu đặt StringEncoder ở phía sau ProtocolHandler và dùng `ctx.writeAndFlush(...)` từ ProtocolHandler, thao tác outbound sẽ **không đi qua encoder đó**.

Ngoài ra:

- `ctx.writeAndFlush(...)` tìm outbound handlers bắt đầu từ **phía trước context hiện tại**.
- `ctx.channel().writeAndFlush(...)` bắt đầu từ **TAIL của toàn pipeline**.
- Hãy nhất quán cách bố trí encoder và điểm phát outbound; hiểu rõ trước khi thay đổi thứ tự.
- `ChannelInboundHandler` không tự động nhận outbound `write` và ngược lại. `ChannelDuplexHandler` có thể nhận cả hai hướng.

## 7. Ví dụ hoàn chỉnh: TCP server Netty với 3 lớp trách nhiệm

Ví dụ Java/Netty **4.x** dưới đây triển khai giao thức đã định nghĩa ở mục 4. Có thể đặt toàn bộ vào `LengthPrefixedProtocolServer.java`. Dự án cần dependency Netty 4.x và Java tương thích với phiên bản đang sử dụng.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LengthPrefixedProtocolServer {
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        // 1) TRANSPORT: TCP server và EventLoop.
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ProtocolPipelineInitializer());

            Channel server = bootstrap.bind(PORT).sync().channel();
            System.out.println("Listening on TCP port " + PORT);
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // 2) CODEC: xây pipeline độc lập cho mỗi child SocketChannel.
    private static final class ProtocolPipelineInitializer
            extends ChannelInitializer<SocketChannel> {

        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("frameDecoder",
                    new LengthFieldBasedFrameDecoder(
                        MAX_PAYLOAD_BYTES + 4, 0, 4, 0, 4))
                .addLast("messageDecoder",
                    new StringDecoder(StandardCharsets.UTF_8))
                .addLast("frameEncoder",
                    new LengthFieldPrepender(4))
                .addLast("messageEncoder",
                    new StringEncoder(StandardCharsets.UTF_8))
                .addLast("protocol",
                    new ProtocolHandler());
        }
    }

    // 3) LOGIC GIAO THỨC: chỉ xử lý message hoàn chỉnh.
    public static final class ProtocolHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            final String response;

            if (command.equals("PING")) {
                response = "PONG";
            } else if (command.startsWith("ECHO ")) {
                response = command.substring("ECHO ".length());
            } else {
                response = "ERR unknown_command";
            }

            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Trong sản phẩm thật dùng logger và mã lỗi phù hợp.
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### Đọc code theo trách nhiệm

**Transport:**

- `ServerBootstrap` mở TCP server; boss nhận kết nối, workers phục vụ child channels.
- `NioServerSocketChannel` là server socket; `SocketChannel` trong `ChannelInitializer` đại diện **một kết nối** đến từ client.
- `SO_BACKLOG` liên quan hàng đợi chấp nhận kết nối ở server; `TCP_NODELAY` áp dụng cho các child socket. Chúng là socket options và không quy định message protocol.
- `bind(...).sync()` và `closeFuture().sync()` nằm trong `main`, không nằm trong callback EventLoop. Không gọi `sync()`/`await()` từ handler để chờ thao tác ghi của chính Channel.
- Khối `finally` yêu cầu shutdown nhóm EventLoop khi server kết thúc.

**Codec:**

- `LengthFieldBasedFrameDecoder` ghép các mảnh TCP và loại 4 byte length khỏi frame inbound, trả về payload `ByteBuf`.
- `StringDecoder` chuyển payload `ByteBuf` thành `String` UTF-8.
- `StringEncoder` chuyển response `String` thành bytes UTF-8.
- `LengthFieldPrepender` thêm 4 byte length của **payload đã mã hóa** trước khi ra socket.
- Codec hoàn toàn không biết `PING` có ý nghĩa gì.

**Protocol handler:**

- `SimpleChannelInboundHandler<String>` chỉ nhận những chuỗi đã decode.
- `channelRead0` diễn giải lệnh và tạo response `String`.
- `ctx.writeAndFlush(...)` khởi phát outbound qua hai encoder đặt trước handler.
- `ChannelFutureListener.CLOSE_ON_FAILURE` xử lý trường hợp ghi bị lỗi bằng cách đóng Channel.
- `exceptionCaught` đóng kết nối khi lỗi truyền tới handler. Một ứng dụng production nên phân loại lỗi protocol, I/O, bảo mật, timeout và tạo metric theo chính sách.

**Vì sao cần giới hạn frame?** Vì một client có thể gửi header khai báo payload rất lớn hoặc truyền rất chậm. `MAX_PAYLOAD_BYTES` ngăn tích lũy một frame vượt giới hạn đã định; vẫn cần idle timeout, giới hạn số kết nối, kiểm soát queue, rate limit và nguồn tài nguyên ở các lớp khác. `WriteBufferWaterMark` chỉ tạo tín hiệu writability, chưa tự dừng producer.

### Theo dõi một yêu cầu PING

```text
Client ghi:  00 00 00 04 50 49 4E 47

Kernel TCP receive buffer (server)
        ↓
NioSocketChannel / worker EventLoop đọc byte
        ↓
LengthFieldBasedFrameDecoder → ByteBuf("PING")
        ↓
StringDecoder → String("PING")
        ↓
ProtocolHandler → response String("PONG")
        ↓ (ctx.writeAndFlush)
StringEncoder → ByteBuf(50 4F 4E 47)
        ↓
LengthFieldPrepender → ByteBuf(00 00 00 04 50 4F 4E 47)
        ↓
Netty outbound / kernel TCP send buffer / mạng
        ↓
Client nhận một frame: length 4, payload "PONG"
```

Không được kết luận rằng có đúng một lần `read` phía server hoặc một packet TCP cho toàn bộ frame: đó là chi tiết kernel/transport, không thuộc hợp đồng của giao thức.

### Client tự kiểm thử bằng ngôn ngữ khác

Một client TCP muốn tương tác có thể dùng thuật toán:

```text
send_message(s):
    payload = encode_utf8(s)
    assert len(payload) <= 65536
    send_all(to_uint32_big_endian(len(payload)) + payload)

receive_message():
    header = read_exactly(4)
    length = uint32_big_endian(header)
    assert 0 <= length <= 65536
    payload = read_exactly(length)
    return decode_utf8(payload)
```

Ở đây `send_all` và `read_exactly` là thủ tục phải tự cài đặt bằng cách xử lý partial write/read và EOF; gọi `recv(4)` một lần **không bảo đảm** lấy đủ bốn byte. Bộ kiểm thử nên đóng kết nối và giải phóng tài nguyên đúng cách khi không còn sử dụng.

## 8. Thay thế codec hay transport ảnh hưởng những gì?

### Khi đổi wire protocol sang dòng văn bản

Giả sử muốn client gửi `PING\n` thay vì header 4 byte:

- Ở inbound, thay `LengthFieldBasedFrameDecoder` bằng `LineBasedFrameDecoder(maxLength)`.
- Ở outbound, thay `LengthFieldPrepender` bằng encoder/logic thêm `\n` theo giao thức.
- `StringDecoder` và phần kiểm tra `PING`/`ECHO` có thể gần như giữ nguyên.
- Kiểm thử codec phải được sửa theo ranh giới mới.

**Không được** thay decoder inbound thành `LineBasedFrameDecoder` mà quên thay encoder outbound; hai phía sẽ nói hai định dạng không tương thích.

### Khi đổi TCP NIO sang native epoll/kqueue

Có thể giữ phần lớn `ChannelPipeline`/`ProtocolHandler` nếu transport mới cũng cung cấp **TCP byte stream**. Tuy nhiên, cần cấu hình đúng native `EventLoopGroup`/`ServerSocketChannel` tương ứng, bảo đảm thư viện native có sẵn và đo thực tế trên hệ điều hành đích. Không trộn NIO group với native channel loại không tương thích.

### Khi chuyển sang UDP

UDP có ranh giới **datagram** vốn tồn tại ở transport, thường dùng `DatagramChannel` với `DatagramPacket` và địa chỉ nguồn/đích. Không có accepted child TCP `SocketChannel` cho mỗi client giống TCP, cũng không có TCP byte stream để dùng nguyên xi `LengthFieldBasedFrameDecoder`.

Vẫn có thể tái sử dụng **ngữ nghĩa lệnh** như `PING → PONG`, nhưng:

- Lớp transport cần gửi/nhận datagram và địa chỉ endpoint.
- Codec cần lấy payload từ `DatagramPacket`; có thể không cần length-prefix TCP.
- Giao thức ứng dụng cần xử lý kích thước datagram, mất gói, trùng gói, đảo thứ tự, request ID/timeout/retry nếu yêu cầu tính tin cậy.

**Tái sử dụng nghiệp vụ không đồng nghĩa tái sử dụng nguyên pipeline transport/codec.**

## 9. TLS nằm ở đâu trong kiến trúc?

TLS là **một lớp bảo vệ giao tiếp** nằm giữa transport TCP và codec của giao thức ứng dụng. Với Netty server, `SslHandler` thường được thêm ở đầu pipeline của các child TCP Channel để:

```text
Inbound:
TCP encrypted bytes → SslHandler (giải mã TLS)
                   → Frame decoder → Message decoder → Logic

Outbound:
Logic → Message encoder → Frame encoder
      → SslHandler (mã hóa TLS) → TCP socket
```

`SslHandler` không giải thích `PING` hay `ECHO`. Nó xử lý handshake, mã hóa/giải mã TLS records và trạng thái TLS. Khi triển khai thật cần cấu hình `SslContext`, chứng chỉ/khóa, chính sách xác thực peer khi cần và xử lý handshake thất bại; chỉ thêm handler tên `SslHandler` là chưa đủ.

**Hai giới hạn quan trọng:**

1. Số byte ứng dụng gửi khác với số byte transport gửi, vì TLS thêm overhead và có thể chia record.
2. Không cho phép handler xử lý plaintext như thể handshake đã thành công nếu giao thức yêu cầu chỉ xử lý message sau xác thực. Xử lý lỗi handshake và đóng kết nối đúng chính sách.

Nếu có nhiều giao thức được đàm phán qua TLS, có thể cần ALPN và pipeline điều chỉnh theo kết quả đàm phán. Đây là quyết định ở tầng giao thức, ngoài ví dụ TCP không mã hóa ở trên.

## 10. ByteBuf và quyền sở hữu dữ liệu qua các lớp

`ByteBuf` là kiểu bộ đệm nhị phân quan trọng của Netty, có chỉ số đọc/ghi, hỗ trợ pooled/direct memory và thường dùng **reference counting**. Đúng kiến trúc nghĩa là mỗi tầng phải xác định rõ **khi nào nó còn sở hữu dữ liệu**.

Trong pipeline ví dụ:

1. Transport cung cấp inbound bytes qua `ByteBuf`.
2. `LengthFieldBasedFrameDecoder` tích lũy/tách frame; `StringDecoder` tiêu thụ payload `ByteBuf` và tạo `String`. Codec chịu trách nhiệm giải phóng các buffer mà nó xử lý theo hợp đồng của handler.
3. `ProtocolHandler` chỉ nhận `String`, nên không giữ reference đến ByteBuf inbound.
4. `StringEncoder` tạo outbound buffer và `LengthFieldPrepender` bọc frame; Netty quản lý các buffer đã chuyển cho `write`.

Với handler tự viết, phải tuân thủ các quy tắc:

| Tình huống | Quy tắc ownership |
| --- | --- |
| Handler nhận `ByteBuf` và **tiêu thụ**, không forward | Release khi xử lý xong, ví dụ qua `ReferenceCountUtil.release(msg)` |
| Handler gọi `ctx.fireChannelRead(msg)` | Chuyển tiếp trách nhiệm cho handler sau; không release sớm |
| `SimpleChannelInboundHandler<ByteBuf>` mặc định `autoRelease=true` | Tránh release lần nữa; không giữ buffer sau callback nếu chưa `retain`/copy |
| Giữ buffer để xử lý async | Dùng `retain()` rồi release đúng số lần, hoặc copy sang dữ liệu độc lập |
| Dùng `slice()`/`duplicate()` | Thường chia sẻ backing memory/reference count; không mặc định có ownership độc lập |
| Encoder tạo `ByteBuf` rồi chuyển quyền qua Netty | Không tự release sau khi write nếu Netty đã nhận quyền sở hữu; xử lý riêng đường thất bại trước khi bàn giao |

Ví dụ minh họa handler tự tiêu thụ ByteBuf:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ctx.fireChannelRead(msg);
        return;
    }

    try {
        ByteBuf bytes = (ByteBuf) msg;
        inspect(bytes); // Xử lý tại chỗ, không giữ ByteBuf sau callback.
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
```

Đoạn này cần `import io.netty.buffer.ByteBuf` và `import io.netty.util.ReferenceCountUtil`, cùng một hàm `inspect(ByteBuf)` do ứng dụng định nghĩa. Không tự release trong `SimpleChannelInboundHandler<ByteBuf>` nếu đang dùng cấu hình auto-release mặc định.

**Rò rỉ ByteBuf** có thể khiến direct memory tăng dù Java heap không tăng tương ứng. **Double release** hoặc giữ buffer sau auto-release có thể gây lỗi truy cập tài nguyên đã giải phóng. Phân biệt chính xác ownership giữa decoder và nghiệp vụ đơn giản hóa việc kiểm soát những lỗi này.

## 11. Backpressure: khi codec và logic sản xuất nhiều hơn transport gửi được

Transport có thể ghi chậm vì peer đọc chậm, cửa sổ TCP, mạng nghẽn hoặc socket tạm thời không writable. Nếu handler liên tục tạo response, Netty outbound buffer và queue của ứng dụng có thể tăng.

Những tín hiệu thường dùng:

- `Channel.isWritable()`: trạng thái khả năng ghi của Channel theo cơ chế Netty, bao gồm outbound watermark và các bit writability liên quan; **không phải ACK của peer**.
- `ChannelOption.WRITE_BUFFER_WATER_MARK`: cặp high/low watermark cho pending outbound bytes ở Netty.
- `channelWritabilityChanged(...)`: sự kiện khi trạng thái writable thay đổi.
- `ChannelFuture` của `writeAndFlush(...)`: báo thành công/thất bại của thao tác ghi theo transport, **không bảo đảm ứng dụng peer đã nhận/xử lý**.
- `ChannelOption.AUTO_READ`: điều khiển đọc của Netty khi cần áp dụng chính sách upstream backpressure; phải có cách bật lại.

Ví dụ chiến lược với một producer có khả năng pause/resume:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        producer.resumeLimitedBatch();
    } else {
        producer.pause();
    }
    ctx.fireChannelWritabilityChanged();
}
```

Đây là **mã giả**, `producer` phải được định nghĩa trong ứng dụng. Việc `pause` chỉ thực sự có hiệu quả nếu producer ngừng tạo/gửi dữ liệu. Thêm watermark vào bootstrap **không tự giới hạn** hàng đợi nằm ngoài Netty. Khi writable trở lại, chỉ tạo số byte hữu hạn mỗi lượt để không giữ EventLoop trong một vòng lặp dài.

### Không thực hiện blocking business I/O trên EventLoop

Một handler có thể gọi database, HTTP client, file system hoặc service nghiệp vụ. Nếu lời gọi đó blocking, EventLoop của Netty sẽ bị giữ và ảnh hưởng nhiều Channel.

Hai lựa chọn thường dùng:

1. Ưu tiên client/service bất đồng bộ; xử lý kết quả trong callback có giới hạn tài nguyên.
2. Nếu không có API async, đưa tác vụ blocking sang executor riêng có giới hạn luồng và queue. Điều phối các thao tác trên Channel về EventLoop của nó khi cần đảm bảo trạng thái/ordering.

Ví dụ ý tưởng (không phải chương trình tự chạy):

```java
CompletableFuture
    .supplyAsync(() -> blockingService.process(request), businessExecutor)
    .whenComplete((result, error) -> ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }
        if (error != null) {
            ctx.close();
        } else {
            ctx.writeAndFlush(result);
        }
    }));
```

`blockingService`, `businessExecutor`, `request` và `result` là thành phần ứng dụng phải định nghĩa. Cần tránh queue vô hạn, bảo đảm request/response ordering khi giao thức yêu cầu, và không chuyển ByteBuf được auto-release sang thread khác mà chưa copy/retain đúng cách.

## 12. Kiểm thử riêng codec và logic bằng EmbeddedChannel

`EmbeddedChannel` chạy pipeline trong bộ nhớ để kiểm thử việc ghép frame, decode, logic handler và encode phản hồi **mà không mở socket TCP thật**. Với ví dụ ở mục 7, có thể kiểm tra một frame `PING` bị chia thành hai lần nhận nhưng chỉ tạo **một** phản hồi `PONG`.

Ví dụ Java với Netty 4.x và JUnit Jupiter:

```java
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

class LengthPrefixedProtocolServerTest {
    @Test
    void fragmentedPingBecomesOnePongFrame() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                64 * 1024 + 4, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8),
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8),
            new LengthPrefixedProtocolServer.ProtocolHandler()
        );

        try {
            // Chỉ có 2 byte đầu của length field.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 0}));
            assertNull(ch.readOutbound());

            // 2 byte length còn lại + 4 byte payload "PING".
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 4, 'P', 'I', 'N', 'G'}));

            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(4, response.readInt());
                assertEquals("PONG", response.toString(
                    response.readerIndex(),
                    response.readableBytes(),
                    StandardCharsets.UTF_8));
            } finally {
                response.release();
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Kiểm thử làm rõ ba điểm:

1. Frame decoder không phát message khi header length còn thiếu.
2. Khi đủ bytes, `StringDecoder` và handler nghiệp vụ chạy một lần cho `PING`.
3. Outbound đi qua cả `StringEncoder` và `LengthFieldPrepender`, tạo **header length=4** và payload `PONG`.

**Quản lý ByteBuf trong test:** `writeInbound` bàn giao buffer cho pipeline; khi `readOutbound` trả về `ByteBuf`, test chịu trách nhiệm release buffer này. `finishAndReleaseAll()` dọn dữ liệu còn trong `EmbeddedChannel` sau kiểm thử.

### Nên bổ sung các trường hợp gì?

| Nhóm | Test nên có | Lớp được kiểm tra |
| --- | --- | --- |
| Fragmentation | Header chia 2–3 mảnh; body chia nhiều mảnh | Frame decoder |
| Coalescing | Hai frame nối liền trong một `ByteBuf` | Frame decoder và handler |
| Framing lỗi | Length vượt 64 KiB, header không hợp lệ, EOF giữa frame | Decoder, exception policy |
| Message | `PING`, `ECHO xin chào`, `ECHO `, lệnh không hỗ trợ | Protocol handler |
| Charset | Chuỗi Unicode nhiều byte; UTF-8 không hợp lệ nếu có chính sách từ chối | Message codec |
| Outbound | Đọc 4-byte header và giải mã payload | StringEncoder + LengthFieldPrepender |
| Ownership | Không rò rỉ buffer ở nhánh thành công/thất bại | Decoder/handler |
| Async | Handler gọi service async, client đóng trước khi kết quả về | Protocol handler, lifecycle |

`EmbeddedChannel` **không xác minh** TCP thật sẽ phân mảnh thế nào, khả năng writable của kernel, epoll/kqueue, quá trình TLS handshake ngoài mạng hay backpressure do peer đọc chậm. Những yêu cầu này cần integration test dùng client/server thật.

## 13. Kiểm thử tích hợp và quan sát khi vận hành

Khi chạy server TCP thật, nên kiểm tra ít nhất:

1. **Client tương thích:** gửi request theo đúng length-prefix và đọc response bằng `read_exactly`; xác nhận hai phía thống nhất big-endian, length theo byte và charset.
2. **Đóng kết nối:** client ngắt giữa header/body; server phải dọn session và không giữ tài nguyên mãi.
3. **Malformed frame:** client khai báo length quá giới hạn; server không cấp phát buffer vô hạn và xử lý lỗi theo chính sách.
4. **Slow client:** client đọc chậm; đo pending outbound bytes, `isWritable()`, độ trễ và số kết nối để chắc chắn producer bị giới hạn.
5. **Nhiều client:** không chia sẻ handler có field trạng thái mutable giữa nhiều Channel nếu chưa thiết kế thread-safe.
6. **TLS:** nếu bật TLS, xác nhận handshake, chứng chỉ, pipeline order và phản hồi application frame sau khi đã thiết lập kết nối TLS.
7. **Hiệu năng:** đo throughput, p95/p99 latency, heap/direct memory, queue length, EventLoop task delay và lỗi decode/encode.

Khi quan sát một sự cố, hãy đặt câu hỏi theo từng tầng. Ví dụ:

| Hiện tượng | Nơi cần kiểm tra trước |
| --- | --- |
| Client kết nối không thành công | Transport: listen/bind, socket, port, backlog, firewall/TLS |
| Kết nối thành công nhưng không có message vào handler | Codec: thiếu frame, sai length, thứ tự decoder, charset |
| Lệnh đã decode đúng nhưng phản hồi sai | Logic giao thức: parse, validation, session state, business rules |
| Server ghi String nhưng client thấy lỗi wire format | Outbound encoder: thiếu StringEncoder/LengthFieldPrepender hoặc sai thứ tự |
| RAM/direct memory tăng | ByteBuf ownership, frame limit, queue ứng dụng và outbound backlog |
| Nhiều kết nối cùng chậm | Blocking handler, EventLoop saturation, downstream service, backpressure |
| EmbeddedChannel PASS nhưng client thật thất bại | Khác biệt OS/TCP/TLS/transport, concurrency hoặc socket I/O |

Một lỗi có thể đi qua nhiều tầng: client gửi sai header có thể khiến codec chờ vô hạn, còn nghiệp vụ nhìn thấy “không nhận được lệnh”. Bước chẩn đoán đầu tiên là xác định **byte thực tế có đến Channel hay chưa**, sau đó đến **frame có được hoàn tất không**, cuối cùng đến **logic có xử lý đúng thông điệp không**.

## 14. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Hướng xử lý |
| --- | --- | --- |
| Gọi một `channelRead` là một request TCP | TCP không giữ message boundaries | Chọn framing rõ ràng và decoder có giới hạn |
| Xem `Channel` là lớp nghiệp vụ | Channel biểu diễn I/O transport, không hiểu câu lệnh | Dùng handler/DTO/service riêng |
| Nhét gọi database vào `ByteToMessageDecoder` | Codec lẽ ra chỉ parse và kiểm soát định dạng | Gọi service ở logic handler và dùng async/executor khi cần |
| Đặt `StringEncoder` sau business handler, rồi gọi `ctx.writeAndFlush(String)` | Outbound từ context đi ngược, bỏ qua encoder đặt phía sau | Đặt encoder trước context phát write |
| Dùng `payload.length()` để ghi length | Số ký tự có thể khác số byte UTF-8 | Tính length sau encode |
| Không giới hạn chiều dài frame | Client lỗi/độc hại có thể làm tích lũy bộ nhớ | Max frame, timeout, rate limit, connection limit |
| Xử lý một `ByteBuf` rồi forward sau khi release | ByteBuf có thể không còn hiệu lực | Quy định ownership rõ ràng |
| Dùng chung handler có mutable state mà không đồng bộ | Trộn trạng thái của các kết nối | Instance riêng, channel attributes hoặc đồng bộ phù hợp |
| Tin `writeAndFlush` thành công tức peer đã xử lý | Future ghi không phải ACK tầng ứng dụng | Thiết kế ACK/request ID nếu cần |
| Thấy `isWritable() == false` nhưng vẫn phát vô hạn | Netty watermarks chỉ cung cấp tín hiệu | Pause producer, giới hạn queue và batch |
| Xem `EmbeddedChannel` là test TCP kernel | EmbeddedChannel chỉ chạy logic trong bộ nhớ | Thêm integration test có socket thực |

## 15. Bài tập tự thực hành

### Bài 1 — Vẽ lại đường đi của một message

Với frame `00 00 00 04 50 49 4E 47`, viết rõ giá trị/kiểu dữ liệu ở từng bước:

1. TCP transport đưa dữ liệu lên decoder.
2. `LengthFieldBasedFrameDecoder` lấy được frame gì?
3. `StringDecoder` đưa cho protocol handler đối tượng gì?
4. Protocol handler gửi thông điệp trả lời nào?
5. `StringEncoder` và `LengthFieldPrepender` tạo ra byte sequence gì?

Giải thích vì sao lời giải vẫn đúng nếu TCP chia byte ra ba lần đọc.

### Bài 2 — Đổi protocol mà giữ nghiệp vụ

Thay length-prefix bằng newline-delimited protocol. Chỉ rõ handler/encoder nào cần thay và handler nào có thể giữ. Viết test gửi hai dòng trong cùng một `ByteBuf`. Lưu ý delimiter `\n` phải xuất hiện ở **cả hai hướng** truyền.

### Bài 3 — Bổ sung version và request ID

Thử thiết kế message `REQUEST <id> <command>` và response `RESPONSE <id> <result>`. Nêu rõ:

- Version và request ID được parse tại codec hay protocol handler?
- Khi có nhiều request đang xử lý bất đồng bộ, làm sao ghép phản hồi đúng ID?
- Nếu yêu cầu bảo toàn thứ tự phản hồi, cần thêm cơ chế gì?
- Nếu client gửi frame hợp lệ nhưng command không có quyền thực hiện, tầng nào trả lỗi?

### Câu hỏi ôn tập

1. Transport và codec khác nhau về trách nhiệm nào?
2. Vì sao `LengthFieldBasedFrameDecoder` không nên gọi service nghiệp vụ?
3. Nếu dùng `ctx.writeAndFlush("PONG")` ở handler cuối, vì sao `StringEncoder` phải ở trước nó?
4. Tại sao length prefix phải tính theo byte, không theo Java `String.length()`?
5. Những thành phần nào cần thay khi chuyển từ TCP NIO sang UDP?
6. Vì sao TLS đứng trước application frame decoder ở chiều inbound?
7. `SimpleChannelInboundHandler<ByteBuf>` mặc định làm gì với reference-counted message?
8. Backpressure từ Netty có tự dừng queue của ứng dụng không?
9. Vì sao `EmbeddedChannel` kiểm tra codec tốt nhưng chưa chứng minh network integration tốt?
10. Làm sao phân biệt lỗi transport, framing và business bằng quan sát thực tế?

## 16. Ghi nhớ

**Transport** chuyển byte giữa ứng dụng và mạng qua `Channel`/`EventLoop`. **Codec** tạo ranh giới frame và chuyển đổi byte với thông điệp typed. **Logic giao thức ứng dụng** kiểm tra ngữ nghĩa, quyền hạn, trạng thái và quyết định phản hồi. Netty ghép các trách nhiệm này qua **ChannelPipeline**, nơi inbound và outbound đi theo hai hướng ngược nhau. Thiết kế rõ ba lớp giúp tái sử dụng, kiểm thử độc lập và mở rộng client/server bất đồng bộ; để chạy ổn định còn phải giới hạn frame, bảo vệ ByteBuf ownership, điều tiết backpressure, triển khai TLS đúng thứ tự và tránh chặn EventLoop.

