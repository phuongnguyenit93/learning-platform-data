# StringEncoder, StringDecoder và chọn charset tường minh

> **Chương: Codec và định khung**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `ChannelPipeline`, handler, codec và transport TCP/UDP; thực hành quản lý `ByteBuf`, reference counting, backpressure, TLS và `EmbeddedChannel`.  
> Bài này giải thích vai trò của `StringEncoder`/`StringDecoder`, cách chọn charset thành một phần của protocol, cách kết hợp chúng với framing và cách kiểm thử dữ liệu văn bản Unicode qua pipeline.

## 1. Vì sao cần chọn charset rõ ràng?

Một `String` trong Java là chuỗi ký tự được biểu diễn bằng UTF-16 code units. Mạng lại truyền **bytes**. Khi gửi một chuỗi, ứng dụng phải mã hóa ký tự thành byte; khi nhận, ứng dụng phải giải mã byte thành ký tự theo **cùng một charset**.

Ví dụ chuỗi:

~~~text
Xin chào, tiếng Việt! 🙂
~~~

có thể được mã hóa thành các dãy byte khác nhau tùy charset. Nếu client encode bằng UTF-8 nhưng server decode bằng một charset khác, chuỗi nhận được có thể bị sai dấu, xuất hiện ký tự thay thế hoặc trở thành mojibake.

Charset vì vậy là một phần của **hợp đồng giao thức**, không phải chi tiết tùy chọn của máy đang chạy.

Các nguyên tắc cần giữ:

- Chọn charset cụ thể, thường là `StandardCharsets.UTF_8` cho protocol mới.
- Dùng cùng charset ở cả chiều encode và decode.
- Không dựa vào charset mặc định của máy/OS.
- Định nghĩa framing riêng: charset chỉ chuyển bytes ↔ text, không tự tách message.
- Xác định chính sách với byte sequence không hợp lệ nếu protocol yêu cầu kiểm tra nghiêm ngặt.

## 2. StringEncoder và StringDecoder làm gì?

Netty cung cấp hai codec trong package `io.netty.handler.codec.string`:

| Codec | Hướng | Input | Output | Trách nhiệm |
|---|---|---|---|---|
| `StringEncoder` | Outbound | `CharSequence` (ví dụ `String`) | `ByteBuf` | Encode ký tự thành bytes theo charset |
| `StringDecoder` | Inbound | `ByteBuf` | `String` | Decode bytes thành ký tự theo charset |

### 2.1. StringEncoder

Ví dụ:

~~~java
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

pipeline.addLast(
    "stringEncoder",
    new StringEncoder(StandardCharsets.UTF_8)
);
~~~

Khi outbound pipeline nhận một `String`, `StringEncoder` mã hóa nội dung thành `ByteBuf` UTF-8. Nó **không tự thêm**:

- Header độ dài;
- Delimiter như `\n` hoặc `\r\n`;
- Magic bytes, version hay checksum;
- Một TCP packet riêng cho chuỗi.

Nếu protocol yêu cầu length-prefix, cần một framing encoder như `LengthFieldPrepender`. Nếu protocol là dòng, ứng dụng phải thêm delimiter hoặc dùng một encoder delimiter phù hợp.

### 2.2. StringDecoder

~~~java
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

pipeline.addLast(
    "stringDecoder",
    new StringDecoder(StandardCharsets.UTF_8)
);
~~~

`StringDecoder` nhận một `ByteBuf` từ inbound pipeline và tạo một `String` bằng charset đã chọn.

Nó **không phải framing decoder**. Nếu đưa một buffer chứa hai message text nối liền vào `StringDecoder`, kết quả thường là một `String` chứa toàn bộ bytes đó. Nếu đưa một phần đầu message vào, nó không biết phần còn lại sẽ đến trong lần read tiếp theo.

### 2.3. Dùng constructor có charset tường minh

Nên viết:

~~~java
new StringEncoder(StandardCharsets.UTF_8);
new StringDecoder(StandardCharsets.UTF_8);
~~~

Cách này làm rõ protocol ngay tại nơi cấu hình pipeline. Không nên dựa vào constructor mặc định dù một phiên bản Netty có thể cung cấp default charset; khai báo tường minh giúp code review dễ nhận ra charset client/server phải thống nhất.

## 3. Charset phổ biến và cách chọn

| Charset | Đặc điểm | Khuyến nghị |
|---|---|---|
| `UTF-8` | Unicode, độ dài biến thiên từ 1 đến 4 byte cho mỗi code point | Lựa chọn mặc định tốt cho protocol mới |
| `UTF-16BE` | Unicode, byte order big-endian, thường nhiều byte hơn UTF-8 với văn bản Latin | Chỉ dùng nếu protocol quy định rõ |
| `UTF-16LE` | Unicode, little-endian | Chỉ dùng nếu protocol quy định rõ |
| `ISO-8859-1` | Một byte cho mỗi ký tự trong tập Latin-1 | Chỉ dùng cho hệ thống legacy có hợp đồng rõ |
| Charset mặc định của JVM | Phụ thuộc môi trường/runtime configuration | Không dùng làm wire format |

### 3.1. UTF-8 phù hợp với protocol mới

UTF-8 hỗ trợ tiếng Việt, tiếng Anh, emoji và nhiều hệ chữ. Nó tương thích với ASCII cho các ký tự ASCII thông thường: byte của `A` là `0x41` trong cả ASCII và UTF-8.

Nhưng không phải mọi ký tự đều chiếm một byte. Ví dụ, chữ tiếng Việt có dấu và emoji thường cần nhiều byte. Vì vậy, không được tính kích thước payload UTF-8 bằng `String.length()`.

### 3.2. Đừng dùng Charset.defaultCharset()

Code không nên viết:

~~~java
byte[] bytes = text.getBytes();
String decoded = new String(bytes);
~~~

Hai lời gọi trên dùng charset mặc định của JVM. Hai máy chạy cấu hình khác nhau có thể tạo kết quả khác nhau dù cùng source code.

Hãy viết:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
~~~

Tương tự, với Netty hãy truyền cùng charset cho `StringEncoder` và `StringDecoder`.

### 3.3. Charset không tự chuẩn hóa Unicode

Hai chuỗi có thể hiển thị giống nhau nhưng có biểu diễn Unicode khác nhau (ví dụ ký tự dựng sẵn so với ký tự gốc cộng dấu kết hợp). UTF-8 encode/decode không tự biến chúng thành cùng dạng chuẩn.

Nếu protocol yêu cầu so sánh hoặc ký số text theo một dạng canonical, hãy định nghĩa Unicode normalization (ví dụ NFC) riêng trong tầng ứng dụng. Không coi chọn UTF-8 là đã giải quyết normalization, case folding hay quy tắc so sánh.

## 4. Độ dài String khác độ dài bytes

Đây là lỗi thường gặp khi dùng length-prefix:

~~~java
String text = "Tiếng Việt 🙂";

int wrongLength = text.length();
int actualBytes = text.getBytes(StandardCharsets.UTF_8).length;
~~~

`String.length()` đếm UTF-16 code units, không đếm số byte UTF-8. Một ký tự ngoài BMP như emoji có thể chiếm hai UTF-16 code units và bốn byte UTF-8. Ký tự có dấu tiếng Việt cũng có thể cần nhiều byte.

Nếu protocol định nghĩa length theo **số byte payload**, hãy tính sau khi encode:

~~~java
byte[] payload = text.getBytes(StandardCharsets.UTF_8);
int payloadLength = payload.length;
~~~

Trong pipeline Netty, đặt `StringEncoder` trước `LengthFieldPrepender` ở chiều outbound để prepender đo kích thước `ByteBuf` đã encode, tức là số byte thật.

### 4.1. Độ dài byte là điều wire protocol cần

| Đại lượng | Đơn vị | Dùng để |
|---|---|---|
| `String.length()` | UTF-16 code units | Một số thao tác Java trên String |
| `codePointCount(...)` | Unicode code points | Đếm code point |
| `getBytes(UTF_8).length` | Bytes | Length field của wire protocol |
| `ByteBuf.readableBytes()` | Bytes | Số byte payload hiện có |

Đừng ghi `String.length()` vào header nếu header quy định payload length tính bằng byte. Nếu server cấp phát/đọc theo số sai, frame tiếp theo có thể bị lệch.

## 5. String codec không thay thế framing

TCP là byte stream. Một `channelRead` có thể chứa:

- Một phần UTF-8 sequence;
- Một phần của message;
- Nhiều message text ghép liền;
- Một message đầy đủ và một phần message kế tiếp.

`StringDecoder` chỉ giải mã **ByteBuf mà nó nhận**. Nó không biết đâu là ranh giới của message ứng dụng.

### 5.1. Pipeline sai: decode text trước khi tách frame

~~~text
TCP ByteBuf
    ↓
StringDecoder(UTF_8)
    ↓
Business
~~~

Giả sử protocol dùng `[4-byte length][UTF-8 payload]`. Nếu StringDecoder đứng ngay sau TCP, nó sẽ giải mã cả bốn byte header thành ký tự cùng payload; business nhận dữ liệu có header nhị phân lẫn text. Nếu TCP chia một ký tự UTF-8 qua hai lần nhận, giải mã từng chunk độc lập còn có thể tạo ký tự thay thế.

### 5.2. Pipeline đúng: framing trước, StringDecoder sau

~~~text
TCP bytes
   ↓
LengthFieldBasedFrameDecoder
   ↓
ByteBuf chỉ chứa một payload hoàn chỉnh
   ↓
StringDecoder(UTF_8)
   ↓
Một String cho mỗi frame
   ↓
Business
~~~

Ví dụ:

~~~java
pipeline.addLast(
    "frameIn",
    new LengthFieldBasedFrameDecoder(
        MAX_FRAME_BYTES + 4,
        0,
        4,
        0,
        4
    )
);
pipeline.addLast(
    "stringIn",
    new StringDecoder(StandardCharsets.UTF_8)
);
pipeline.addLast("business", new TextHandler());
~~~

`LengthFieldBasedFrameDecoder` chịu trách nhiệm tích lũy và tách frame. `StringDecoder` chỉ nhận payload đã đầy đủ.

### 5.3. Tại sao đặc biệt quan trọng với UTF-8?

Một code point UTF-8 có thể trải trên nhiều byte. Nếu một lần đọc kết thúc giữa sequence, ví dụ mới có byte đầu của một ký tự nhiều byte, decoder text chạy trực tiếp trên từng chunk không có đủ dữ liệu để giải mã ký tự đó.

Framing decoder giữ bytes cho tới khi payload frame đầy đủ. Sau đó StringDecoder nhận toàn bộ payload, nên ranh giới chunk của TCP không còn ảnh hưởng tới việc giải mã từng frame.

Điều này giả định protocol quy định mỗi frame chứa một đơn vị text hợp lệ. Nếu protocol cho phép một text stream không có frame và cần duy trì decoder state qua chunks, hãy dùng một decoder streaming có state (ví dụ `CharsetDecoder` được quản lý xuyên các chunk), không tạo một String độc lập cho mỗi lần `channelRead`.

## 6. Cấu hình pipeline hai chiều đúng thứ tự

Ví dụ protocol:

~~~text
Inbound:
[4-byte big-endian payload length][UTF-8 bytes]

Outbound:
[4-byte big-endian payload length][UTF-8 bytes]
~~~

Pipeline:

~~~java
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

static void configureTextProtocol(
        ChannelPipeline pipeline,
        int maxPayloadBytes) {

    pipeline.addLast(
        "frameIn",
        new LengthFieldBasedFrameDecoder(
            maxPayloadBytes + 4, 0, 4, 0, 4
        )
    );

    pipeline.addLast(
        "textIn",
        new StringDecoder(StandardCharsets.UTF_8)
    );

    // Outbound đi từ business về head:
    // StringEncoder trước, LengthFieldPrepender sau.
    pipeline.addLast(
        "frameOut",
        new LengthFieldPrepender(4)
    );

    pipeline.addLast(
        "textOut",
        new StringEncoder(StandardCharsets.UTF_8)
    );
}
~~~

Thứ tự đăng ký handler cần hiểu theo **hai chiều**.

### 6.1. Inbound đi từ head về tail

~~~text
Socket
  → frameIn
  → textIn
  → business
~~~

- `frameIn` tách bytes thành frame.
- `textIn` chuyển từng payload `ByteBuf` thành `String`.
- Business nhận từng String.

### 6.2. Outbound đi từ tail về head

~~~text
Business
  → textOut
  → frameOut
  → Socket
~~~

Khi business handler gọi `ctx.writeAndFlush("Xin chào")`, outbound event đi ngược pipeline:

1. `StringEncoder` mã hóa String thành UTF-8 ByteBuf;
2. `LengthFieldPrepender` thêm length field 4 byte dựa trên số byte payload;
3. Transport ghi chuỗi bytes.

Vì outbound đi ngược, `frameOut` được thêm trước `textOut` trong danh sách pipeline. Nếu đảo hai handler, prepender có thể gặp `String` thay vì ByteBuf và không thực hiện đúng việc đóng khung.

### 6.3. writeAndFlush từ handler context có phạm vi nào?

`ctx.writeAndFlush(msg)` đi outbound từ context hiện tại về phía head; các outbound handler nằm **trước** context mới được đi qua. Vì vậy, encoder thường phải được thêm trước business handler. Nếu gọi `channel.writeAndFlush(msg)`, sự kiện bắt đầu từ tail và có đường đi khác; hãy thiết kế/test đúng cách gọi thực tế của ứng dụng.

## 7. StringEncoder không thêm delimiter

Nếu protocol là line-based, `StringEncoder` chỉ encode ký tự. Nó không tự nối `\n` hay `\r\n`.

Ví dụ handler cần chủ động tạo delimiter:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {
    String response = "ACK:" + request + "\r\n";
    ctx.writeAndFlush(response);
}
~~~

Pipeline inbound có thể dùng:

~~~java
pipeline.addLast(
    "lineFrame",
    new LineBasedFrameDecoder(4096)
);
pipeline.addLast(
    "stringIn",
    new StringDecoder(StandardCharsets.UTF_8)
);
pipeline.addLast(
    "stringOut",
    new StringEncoder(StandardCharsets.UTF_8)
);
pipeline.addLast("business", new LineBusinessHandler());
~~~

`LineBasedFrameDecoder` nhận các frame kết thúc bằng LF và theo cấu hình mặc định loại delimiter khỏi output; nó cũng xử lý CRLF. Outbound phải thêm delimiter đúng quy ước. Nếu delimiter có thể xuất hiện trong payload, cần escape hoặc chọn length-prefix/binary framing.

### 7.1. Không trộn line protocol và length-prefix

Một protocol nên định nghĩa rõ cách framing. Không gửi length-prefix nhưng lại dùng LineBasedFrameDecoder, hoặc vừa thêm newline vừa giả định newline là một phần của payload nếu peer không cùng quy ước.

## 8. Ví dụ Java: TCP server UTF-8 có length-prefix

Ví dụ dùng Netty 4.1.x và Java 11+. Server bind loopback `127.0.0.1:9000`, nhận mỗi frame UTF-8 thành một String, phản hồi `"ACK:"` cộng nội dung. Cùng charset được dùng ở cả inbound và outbound.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class Utf8TextServer {
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 16 * 1024;

    private static final class TextHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            String response = "ACK:" + request;

            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: metrics/log có kiểm soát, không log payload.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD_BYTES + 4,
                                    0, 4, 0, 4))
                            .addLast("textIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            .addLast("textOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new TextHandler());
                    }
                });

            Channel listener = bootstrap.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println("Listening: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 8.1. Luồng một request

Giả sử client gửi chuỗi `"Tiếng Việt 🙂"`:

1. Client encode chuỗi thành UTF-8 bytes.
2. Client thêm header length bằng **số byte UTF-8**, không phải `String.length()`.
3. TCP chuyển bytes; server có thể nhận một hoặc nhiều chunks.
4. `LengthFieldBasedFrameDecoder` tích lũy đủ payload và bỏ header.
5. `StringDecoder(UTF_8)` tạo String.
6. `TextHandler` tạo response String.
7. `StringEncoder(UTF_8)` tạo bytes UTF-8.
8. `LengthFieldPrepender(4)` thêm length tính theo byte.
9. Transport ghi outbound bytes.

### 8.2. Bảo vệ kích thước và EventLoop

`MAX_PAYLOAD_BYTES` là giới hạn byte của protocol. Một String có số ký tự nhỏ vẫn có thể chiếm nhiều byte sau UTF-8 encode. Không chỉ kiểm tra `request.length()` khi xác thực kích thước outbound; hãy kiểm tra số byte theo charset hoặc để framing layer giới hạn sau encode.

`StringEncoder` thực hiện encoding trong outbound pipeline. Với chuỗi cực lớn hoặc công việc chuẩn bị payload nặng, hãy giới hạn kích thước và tránh thực hiện xử lý CPU/blocking kéo dài trên EventLoop. Không dùng `Thread.sleep` hoặc chờ Future đồng bộ trong handler.

### 8.3. Charset ở client phải trùng server

Client encode bằng UTF-8 nhưng server decode bằng ISO-8859-1 vẫn có thể tạo String mà không ném exception, song nội dung sai. Sai charset không nhất thiết tạo lỗi transport; nó có thể là lỗi **ngữ nghĩa giao thức**.

## 9. Strict decoding khi cần từ chối byte sequence sai

`StringDecoder` thuận tiện cho các protocol text thông thường. Tuy nhiên, một số giao thức cần chính sách nghiêm ngặt: byte sequence không hợp lệ phải làm frame thất bại, không được thay bằng ký tự replacement.

Khi cần điều khiển `CodingErrorAction`, có thể viết decoder tùy chỉnh dùng `CharsetDecoder`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.DecoderException;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class StrictUtf8Decoder
        extends MessageToMessageDecoder<ByteBuf> {

    // CharsetDecoder có state và không thread-safe.
    // Tạo handler riêng cho mỗi Channel; không @Sharable.
    private final java.nio.charset.CharsetDecoder decoder =
        StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf msg,
            List<Object> out) throws Exception {

        ByteBuffer nio = msg.nioBuffer(
            msg.readerIndex(), msg.readableBytes()
        );

        try {
            decoder.reset();
            String value = decoder.decode(nio).toString();
            out.add(value);
        } catch (CharacterCodingException malformed) {
            throw new DecoderException(
                "Invalid UTF-8 payload", malformed
            );
        }
        // MessageToMessageDecoder quản lý release input ByteBuf.
    }
}
~~~

Đây là ví dụ decoder cho một frame text hoàn chỉnh. `ByteBuf.nioBuffer(index,length)` cung cấp view NIO cho vùng dữ liệu; implementation có thể phải tạo view phù hợp với cấu trúc buffer. `CharsetDecoder` được reset cho từng frame nhưng vẫn không được chia sẻ đồng thời giữa các Channel.

### 9.1. Khi nào cần strict decoding?

- Protocol yêu cầu từ chối text malformed thay vì thay ký tự;
- Nội dung được dùng trong chữ ký, canonicalization hoặc định danh;
- Dữ liệu có thể bị lợi dụng để vượt qua validation giữa các hệ thống;
- Cần thống nhất hành vi giữa các ngôn ngữ/runtime khác nhau.

Không phải mọi protocol đều cần tự viết strict decoder. Với giao thức nội bộ thông thường, `StringDecoder(StandardCharsets.UTF_8)` thường đơn giản và đủ; hãy xác định rõ malformed input policy trong đặc tả.

### 9.2. Validation charset không thay thế validation nghiệp vụ

UTF-8 hợp lệ không đồng nghĩa chuỗi hợp lệ. Ứng dụng vẫn cần kiểm tra độ dài, format, ký tự điều khiển, schema, quyền truy cập và các quy tắc domain. Không dùng “decode thành String thành công” làm validation duy nhất.

## 10. Byte order của length field và charset là hai việc khác nhau

Một frame có thể dùng:

~~~text
[4 byte length, big-endian][UTF-8 payload]
~~~

Hai lựa chọn độc lập:

- **Byte order** quy định cách biểu diễn số length trong header;
- **Charset** quy định cách biểu diễn ký tự trong payload.

`LengthFieldPrepender(4)` và cấu hình mặc định tương ứng của `LengthFieldBasedFrameDecoder` thường dùng big-endian. Charset UTF-8 không nói gì về byte order của header.

Ví dụ length=5 trong big-endian:

~~~text
00 00 00 05
~~~

Nếu peer gửi little-endian `05 00 00 00` nhưng server đọc big-endian, length sẽ khác hoàn toàn. Đừng cố đổi charset để sửa lỗi header byte order.

### 10.1. Length phải đếm bytes đã encode

Một cách thủ công rõ ràng:

~~~java
byte[] payload = text.getBytes(StandardCharsets.UTF_8);

ByteBuf frame = ctx.alloc().buffer(4 + payload.length);
frame.writeInt(payload.length);
frame.writeBytes(payload);

ctx.writeAndFlush(frame);
~~~

Sau `writeAndFlush(frame)`, outbound pipeline nhận ownership của `frame`; caller không được release hoặc sửa frame sau đó. Trong pipeline dùng StringEncoder + LengthFieldPrepender, các handler thực hiện các bước này cho ứng dụng.

## 11. Kiểm thử StringEncoder và StringDecoder với EmbeddedChannel

`EmbeddedChannel` giúp kiểm thử codec mà không mở socket thật. Các ví dụ dùng JUnit 5 và Netty 4.1.x.

### 11.1. Test encode/decode UTF-8 riêng biệt

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class StringCodecTest {
    @Test
    void encodesAndDecodesVietnameseAndSupplementaryCharacters() {
        String original = "Tiếng Việt 🙂";

        EmbeddedChannel encoder = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8)
        );

        EmbeddedChannel decoder = new EmbeddedChannel(
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            assertTrue(encoder.writeOutbound(original));

            ByteBuf encoded = encoder.readOutbound();
            byte[] bytes;
            try {
                bytes = new byte[encoded.readableBytes()];
                encoded.readBytes(bytes);
            } finally {
                encoded.release();
            }

            assertArrayEquals(
                original.getBytes(StandardCharsets.UTF_8), bytes
            );

            assertTrue(decoder.writeInbound(
                Unpooled.wrappedBuffer(bytes)
            ));

            assertEquals(original, decoder.readInbound());
            assertNull(decoder.readInbound());
        } finally {
            encoder.finishAndReleaseAll();
            decoder.finishAndReleaseAll();
        }
    }
}
~~~

Test xác minh nội dung Unicode và bytes thực tế theo UTF-8. `readOutbound()` trả `ByteBuf` cho test, vì vậy test release sau khi lấy bytes. `writeInbound()` chuyển ownership của buffer vào decoder pipeline.

### 11.2. Test pipeline có length-prefix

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

final class Utf8LengthPrefixedCodecTest {
    @Test
    void roundTripsUtf8PayloadWithByteLengthHeader() {
        int maxPayload = 4096;
        EmbeddedChannel outbound = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8)
        );

        EmbeddedChannel inbound = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                maxPayload + 4, 0, 4, 0, 4
            ),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        ByteBuf wire = Unpooled.buffer();

        try {
            String expected = "Xin chào, Netty 🙂";
            byte[] payload = expected.getBytes(StandardCharsets.UTF_8);

            assertTrue(outbound.writeOutbound(expected));

            ByteBuf part;
            while ((part = outbound.readOutbound()) != null) {
                try {
                    wire.writeBytes(
                        part, part.readerIndex(), part.readableBytes()
                    );
                } finally {
                    part.release();
                }
            }

            assertEquals(payload.length, wire.getInt(0));

            // Bàn giao bytes đã đóng khung cho inbound pipeline.
            assertTrue(inbound.writeInbound(wire));
            assertEquals(expected, inbound.readInbound());
            assertNull(inbound.readInbound());
        } finally {
            // wire đã được chuyển vào inbound pipeline; không release lại.
            outbound.finishAndReleaseAll();
            inbound.finishAndReleaseAll();
        }
    }
}
~~~

Test đọc length header bằng `getInt(0)` mà không thay đổi readerIndex, xác minh nó bằng số byte UTF-8. Header length được tính trên ByteBuf đã encode, không dựa vào số ký tự Java.

### 11.3. Test framing trước decoder khi UTF-8 sequence bị chia giữa TCP chunks

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class Utf8FragmentedPayloadTest {
    @Test
    void waitsForCompleteFrameBeforeDecodingUtf8() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                4096 + 4, 0, 4, 0, 4
            ),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            byte[] payload =
                "🙂".getBytes(StandardCharsets.UTF_8);

            // Header length=4, mới có 2/4 bytes của UTF-8 sequence.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {
                    0, 0, 0, 4, payload[0], payload[1]
                })
            ));
            assertNull(channel.readInbound());

            // Hai bytes còn lại hoàn tất payload.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {payload[2], payload[3]}
                )
            ));

            assertEquals("🙂", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Điểm quan trọng: StringDecoder chỉ chạy sau khi framing decoder đã có **đủ payload bytes**. TCP có thể chia giữa bất kỳ byte nào của ký tự UTF-8; cumulation giữ phần bytes chưa đủ.

### 11.4. Test StringDecoder không tự tách hai message

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class StringDecoderIsNotFramerTest {
    @Test
    void oneByteBufBecomesOneStringWithoutFraming() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            assertTrue(channel.writeInbound(
                Unpooled.copiedBuffer(
                    "firstsecond", StandardCharsets.UTF_8
                )
            ));

            // Không có framing decoder nên đây vẫn là một String.
            assertEquals("firstsecond", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này cố ý không có frame decoder. Nó chứng minh `StringDecoder` không thể tự suy ra ranh giới message từ nội dung text.

## 12. Charset mismatch và lỗi Unicode thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Tiếng Việt bị sai dấu | Encoder/decoder khác charset | Thống nhất UTF-8 hai đầu |
| Dữ liệu đúng trên máy dev, sai trên server | Dùng charset mặc định JVM | Dùng `StandardCharsets.UTF_8` tường minh |
| Length header quá ngắn | Dùng `String.length()` | Tính số byte sau encode |
| Emoji thành dấu hỏi | Charset không biểu diễn được ký tự hoặc chuyển đổi đã thay thế | Dùng UTF-8 và kiểm tra dữ liệu gốc |
| Một ký tự bị hỏng khi TCP chia chunk | Decode từng chunk trước framing | Cumulate/framing trước StringDecoder |
| Hai message thành một String | Không có framing | Thêm length-prefix/delimiter/fixed-length |
| String có ký tự header lạ | StringDecoder đứng trước frame decoder | Đổi thứ tự pipeline |
| Thiếu newline ở response | Nghĩ StringEncoder tự thêm delimiter | Nối delimiter trong protocol encoder/handler |
| Chữ nhìn giống nhau nhưng so sánh khác | Unicode normalization khác nhau | Định nghĩa normalization ở tầng nghiệp vụ |
| Malformed UTF-8 được thay bằng ký tự lạ | Decoder policy không strict | Dùng CharsetDecoder với REPORT nếu protocol yêu cầu |

### 12.1. Ký tự thay thế không phải lúc nào cũng báo exception

Một API giải mã text có thể dùng hành vi thay thế cho input malformed. Do đó, “decode không ném exception” không đồng nghĩa payload đúng UTF-8 theo quy tắc mà protocol mong đợi. Nếu validation strict là yêu cầu bảo mật/nghiệp vụ, hãy kiểm tra bằng decoder có `CodingErrorAction.REPORT`.

### 12.2. Không normalize tùy tiện ở transport layer

Transport codec nên encode/decode theo charset. Quy tắc trim whitespace, lowercase, Unicode NFC/NFKC hoặc chuẩn hóa identifier thuộc tầng protocol/application và phải được quy định rõ. Thay đổi chuỗi âm thầm trong StringEncoder/StringDecoder có thể làm hỏng chữ ký, hash, so sánh hoặc dữ liệu gốc.

## 13. Hiệu năng, bộ nhớ và an toàn trên EventLoop

`StringEncoder` thường phải tạo bytes cho chuỗi outbound; `StringDecoder` tạo String inbound. Điều này tiện lợi nhưng không phải zero-copy. Với payload lớn hoặc số lượng message rất cao, cần cân nhắc:

- Giới hạn max frame bytes và kích thước String;
- Không tạo nhiều bản copy không cần thiết;
- Không giữ ByteBuf/retained slice lâu trong queue;
- Offload công việc blocking/nặng sang executor có giới hạn;
- Giữ callback trên EventLoop ngắn;
- Áp dụng watermarks và kiểm soát producer khi Channel không writable.

### 13.1. Đừng tính byte length bằng cách encode nhiều lần

Nếu cần length và sau đó cần gửi cùng bytes, có thể encode một lần rồi dùng buffer đó để thêm header, hoặc dùng `LengthFieldPrepender` sau `StringEncoder`. Tránh gọi `text.getBytes(UTF_8)` nhiều lần chỉ để tính size rồi lại encode lần nữa nếu không cần.

### 13.2. Giới hạn outbound cũng quan trọng

Một String dài nhiều megabyte có thể khiến encoder tạo ByteBuf lớn. Max inbound frame không tự giới hạn outbound String. Validate payload theo byte length hoặc có giới hạn domain trước khi write; nếu Channel không writable, áp dụng queue có giới hạn hoặc từ chối/defer theo protocol.

### 13.3. String immutable nhưng ByteBuf không mặc nhiên immutable

Sau khi `StringEncoder` tạo ByteBuf và pipeline nhận ownership, caller không thao tác lên buffer đó. Ở tầng business, String là immutable; nếu chuyển String sang worker, không có reference-counted buffer inbound bị giữ lại. Tuy nhiên, queue chứa String lớn vẫn tiêu thụ heap và cần giới hạn.

## 14. TLS và thứ tự codec

Khi TLS được dùng, `SslHandler` giải mã dữ liệu trước khi application framing chạy. Một pipeline điển hình:

~~~text
Inbound:
TCP → SslHandler → LengthFieldBasedFrameDecoder
    → StringDecoder(UTF-8) → Business

Outbound:
Business → StringEncoder(UTF-8) → LengthFieldPrepender
    → SslHandler → TCP
~~~

Trong danh sách handler, `SslHandler` thường được thêm gần head, trước framing/text codecs. Outbound đi ngược pipeline nên bytes đã được encode và đóng khung sẽ qua `SslHandler` để mã hóa.

TLS record boundary không phải application message boundary. Dù TLS handshake thành công, vẫn cần length-prefix hoặc delimiter để tách các String. Chỉ xử lý thông tin nhạy cảm sau khi handshake và xác thực peer hoàn tất theo chính sách ứng dụng.

## 15. Những hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế |
|---|---|
| StringEncoder tự thêm length | Nó encode CharSequence thành ByteBuf; cần framing encoder riêng |
| StringDecoder tự tách TCP messages | Nó decode một ByteBuf thành String; không định khung |
| String.length() là payload byte length | Đếm UTF-16 code units |
| UTF-8 mọi ký tự đều một byte | Ký tự Unicode có thể cần 1–4 bytes |
| Cùng charset name là đủ cho toàn protocol | Còn framing, byte order, malformed policy, normalization |
| Charset default giống nhau trên mọi máy | Không nên giả định |
| Decode từng TCP chunk là an toàn | Chunk có thể cắt giữa UTF-8 sequence |
| StringEncoder thêm newline | Delimiter phải do protocol/handler thêm |
| LengthFieldPrepender đo String.length | Nó làm việc với outbound ByteBuf đã encode |
| TLS record tương ứng một String | TLS và application framing là hai lớp |
| StringDecoder không giải phóng ByteBuf input | Codec decoder quản lý input theo hợp đồng MessageToMessageDecoder |
| UTF-8 hợp lệ đồng nghĩa nội dung hợp lệ | Vẫn cần validation nghiệp vụ |

## 16. Bài tập vận dụng

### Bài tập 1 — Chọn charset cho protocol

Thiết kế một protocol text mới. Chọn charset, quy định charset đó trong tài liệu wire format, và giải thích vì sao không dùng charset mặc định JVM. Nêu cách hai bên xác nhận cấu hình giống nhau.

### Bài tập 2 — Tính length đúng

Với các chuỗi `"A"`, `"Tiếng Việt"` và `"🙂"`, so sánh `String.length()`, `codePointCount` và số byte `getBytes(StandardCharsets.UTF_8).length`. Giải thích vì sao length-prefix phải đếm byte.

### Bài tập 3 — Sửa pipeline sai

Pipeline hiện tại:

~~~java
pipeline.addLast(new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast(new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4));
~~~

Giải thích vì sao sai và sắp xếp lại theo inbound/outbound. Nêu chiều đi của event qua từng handler.

### Bài tập 4 — StringDecoder không phải framer

Một client gửi `"one"` và `"two"` trong hai lần write. Server nhận `"onetwo"` trong một String. Hãy giải thích vì sao hợp lệ theo TCP và thêm framing length-prefix để server nhận hai String riêng.

### Bài tập 5 — UTF-8 bị chia giữa chunks

Payload chứa một emoji UTF-8 bốn byte. TCP đưa header + hai byte đầu trong lần read thứ nhất, hai byte còn lại trong lần thứ hai. Mô tả tại sao framing decoder phải đợi đủ payload trước StringDecoder và viết EmbeddedChannel test.

### Bài tập 6 — Strict malformed input

Viết một decoder dùng `CharsetDecoder` với `CodingErrorAction.REPORT`. Nêu cách xử lý `CharacterCodingException`, vì sao CharsetDecoder không nên được dùng đồng thời bởi nhiều Channel, và khi nào nên đóng kết nối.

### Bài tập 7 — Line protocol

Dùng `LineBasedFrameDecoder` và `StringDecoder` cho inbound. Viết response thêm `\r\n` trước `StringEncoder`. Nêu điều gì xảy ra nếu payload có newline và protocol chưa định nghĩa escaping.

### Bài tập 8 — LengthFieldPrepender

Với chuỗi `"Tiếng Việt 🙂"`, tạo UTF-8 payload rồi kiểm tra header length bằng số byte. Viết test nối các outbound ByteBuf từ `EmbeddedChannel` và parse lại header/payload.

### Bài tập 9 — TLS pipeline

Vẽ pipeline inbound/outbound khi có `SslHandler`, framing decoder, StringDecoder, StringEncoder và LengthFieldPrepender. Giải thích tại sao TLS records không thay application framing.

### Bài tập 10 — Bounded processing

Một client gửi nhiều String dài, trong khi worker xử lý chậm và Channel outbound trở nên non-writable. Thiết kế giới hạn frame bytes, bounded queue, timeout, cách từ chối/defer request và metrics mà không block EventLoop.

## 17. Checklist trước khi triển khai

- [ ] Chọn charset cụ thể, ưu tiên UTF-8 cho protocol mới.
- [ ] Cấu hình cùng charset ở StringEncoder và StringDecoder.
- [ ] Không dựa vào `Charset.defaultCharset()` hoặc overload không nêu charset.
- [ ] Tính length theo số byte sau encode, không theo `String.length()`.
- [ ] Đặt framing decoder trước StringDecoder ở inbound.
- [ ] Đặt StringEncoder trước LengthFieldPrepender theo chiều outbound.
- [ ] Nhớ StringEncoder không tự thêm delimiter hoặc length field.
- [ ] Không dùng StringDecoder như TCP message framer.
- [ ] Giữ trọn UTF-8 payload trước khi decode; không decode tùy tiện từng TCP chunk.
- [ ] Định nghĩa malformed input policy; dùng strict CharsetDecoder khi cần.
- [ ] Phân biệt charset, byte order, framing và Unicode normalization.
- [ ] Giới hạn payload bytes cả inbound và outbound.
- [ ] Hiểu StringEncoder/StringDecoder có tạo dữ liệu mới, không zero-copy.
- [ ] Không block EventLoop; giới hạn queue và áp dụng backpressure.
- [ ] Test Unicode, multibyte split, frame concatenation, charset mismatch và wire bytes bằng EmbeddedChannel.
- [ ] Bổ sung integration test TCP/TLS cho môi trường thật.

**Kết luận:** `StringEncoder` và `StringDecoder` chỉ chuyển đổi giữa text và bytes theo charset; chúng không xác định ranh giới message của TCP. Chọn charset tường minh — thường là UTF-8 — và dùng cùng cấu hình ở hai đầu. Với protocol có length-prefix hoặc delimiter, hãy **framing trước rồi mới decode text** ở inbound; outbound thì encode String thành bytes trước khi thêm header. Luôn tính length theo số byte, kiểm thử ký tự nhiều byte và đặt giới hạn tài nguyên để codec văn bản hoạt động chính xác trong Netty bất đồng bộ.
