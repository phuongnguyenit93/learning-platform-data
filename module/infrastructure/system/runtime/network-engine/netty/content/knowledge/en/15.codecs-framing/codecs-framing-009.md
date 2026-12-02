# LengthFieldPrepender và đối xứng chiều mã hóa

## 1. Vì sao encoder và decoder phải thống nhất cùng một công thức?

Một TCP server nhận request **PING** và trả **PONG**. Ở tầng ứng dụng, business handler chỉ muốn làm việc với chuỗi `PING` và `PONG`. Trên mạng, mỗi message cần có ranh giới để bên nhận biết chính xác payload kết thúc ở đâu. Một giao thức đơn giản dùng **4 byte length prefix big-endian**, theo sau là payload:

~~~text
Payload: PING

Frame:
+--------------------------+----------------------+
| 4 byte length (big-endian)| payload              |
+--------------------------+----------------------+
| 00 00 00 04               | 50 49 4E 47          |
+--------------------------+----------------------+
  length = 4                  P  I  N  G
~~~

Khi gửi, **LengthFieldPrepender** thêm trường độ dài vào trước payload. Khi nhận, **LengthFieldBasedFrameDecoder** đọc trường độ dài, chờ đủ byte và tách đúng frame. Hai thành phần này là hai nửa của cùng một định dạng giao thức. Nếu encoder tính độ dài theo một quy ước nhưng decoder diễn giải theo quy ước khác, frame sẽ bị cắt sai, decoder chờ vô hạn hoặc báo frame quá lớn.

Đây là bài **“LengthFieldPrepender và đối xứng chiều mã hóa”**, thuộc chương **Codec và định khung** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Module hướng tới xây dựng client/server bất đồng bộ với **EventLoop, Channel, ChannelPipeline, handler, codec, TCP/UDP**, đồng thời quản lý **ByteBuf, reference counting, backpressure, TLS**, kiểm thử **EmbeddedChannel** và tránh chặn EventLoop.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của **LengthFieldPrepender** trên outbound path và **LengthFieldBasedFrameDecoder** trên inbound path.
2. Đối chiếu chính xác **lengthFieldLength, lengthIncludesLengthFieldLength, lengthAdjustment, lengthFieldOffset, initialBytesToStrip**.
3. Tính được giá trị length field và **maxFrameLength** cho giao thức có header/payload khác nhau.
4. Sắp xếp handler đúng thứ tự để outbound message đi qua **StringEncoder → LengthFieldPrepender**.
5. Hiểu vì sao một frame logic có thể được biểu diễn bằng hai ByteBuf outbound trong EmbeddedChannel.
6. Kiểm thử round trip, byte order, frame chia/gộp, length sai, payload rỗng và ownership bằng **JUnit 5 + EmbeddedChannel**.
7. Nhận diện giới hạn của writeFuture, TCP byte stream, TLS, UDP và backpressure trong hệ thống thực tế.

## 2. LengthFieldPrepender làm gì?

**LengthFieldPrepender** là outbound encoder có nhiệm vụ **tạo trường độ dài và đặt nó trước message ByteBuf**. Nó không tự biết cấu trúc business của payload; nó chỉ áp dụng quy tắc framing được cấu hình.

~~~java
pipeline.addLast("framePrepender", new LengthFieldPrepender(4));
~~~

Với payload có **4 byte** là PING, encoder tạo header 4 byte biểu diễn số **4** rồi chuyển header và payload vào outbound pipeline:

~~~text
Input của LengthFieldPrepender:
  ByteBuf payload = [50 49 4E 47]  readableBytes = 4

Output logic:
  header  = [00 00 00 04]
  payload = [50 49 4E 47]

Frame trên TCP:
  [00 00 00 04 50 49 4E 47]
~~~

**LengthFieldPrepender không phải decoder** và không xử lý dữ liệu inbound. Nó chạy khi ứng dụng ghi một ByteBuf qua outbound pipeline.

### Nó đếm byte nào?

LengthFieldPrepender tính độ dài dựa trên **readable bytes** của ByteBuf, tức vùng từ **readerIndex đến writerIndex**:

\[
\text{payloadLength} = \text{writerIndex} - \text{readerIndex}.
\]

Nó không lấy **capacity()** làm độ dài, vì capacity có thể lớn hơn dữ liệu hợp lệ. Nếu ByteBuf có `readerIndex=5`, `writerIndex=13`, length được tính là **8 byte**, không phải 13.

### Nó có tự encode String không?

Không. **LengthFieldPrepender nhận ByteBuf**. Nếu business gọi:

~~~java
ctx.writeAndFlush("PONG");
~~~

thì outbound pipeline phải có **StringEncoder** để chuyển String thành ByteBuf trước khi LengthFieldPrepender nhận message. Nếu không có encoder thích hợp, Netty có thể báo `UnsupportedMessageTypeException` hoặc lỗi tương ứng ở outbound pipeline.

## 3. Các tham số của LengthFieldPrepender

Các constructor phổ biến trong Netty 4.1 cho phép điều khiển:

| Constructor/thuộc tính | Ý nghĩa |
| --- | --- |
| `LengthFieldPrepender(int lengthFieldLength)` | Tạo length field với byte order mặc định; giá trị đếm payload |
| `LengthFieldPrepender(int lengthFieldLength, boolean lengthIncludesLengthFieldLength)` | Chọn có tính chính trường length vào giá trị được ghi hay không |
| `LengthFieldPrepender(int lengthFieldLength, int lengthAdjustment, boolean lengthIncludesLengthFieldLength)` | Thêm một lượng điều chỉnh vào độ dài trước khi ghi |
| `LengthFieldPrepender(ByteOrder byteOrder, int lengthFieldLength)` | Chọn byte order tường minh |
| Constructor có `ByteOrder`, `lengthFieldLength`, `lengthAdjustment`, `lengthIncludesLengthFieldLength` | Chọn đầy đủ quy tắc byte order và length |

### 3.1. lengthFieldLength

Đây là số byte dùng để biểu diễn chiều dài. Những độ rộng thường dùng:

| Độ rộng | Miền unsigned có thể biểu diễn | Ví dụ |
| ---: | ---: | --- |
| 1 byte | 0 đến 255 | Datagram/message rất nhỏ |
| 2 byte | 0 đến 65.535 | Protocol có payload tối đa 64 KiB |
| 3 byte | 0 đến 16.777.215 | Format nhị phân dùng medium integer |
| 4 byte | 0 đến 4.294.967.295 theo biểu diễn unsigned | Length prefix phổ biến |
| 8 byte | Miền 64-bit | Protocol cần length field rộng |

Miền trên mô tả **bit pattern unsigned**; giới hạn thực tế còn phụ thuộc API Java, kích thước ByteBuf tối đa, constructor decoder và giới hạn tài nguyên ứng dụng. Với length 4 byte, không nên nhận payload nhiều gigabyte chỉ vì trường có 32 bit. Đặt **MAX_PAYLOAD** nhỏ hơn nhiều theo nhu cầu dịch vụ.

**LengthFieldPrepender kiểm tra giá trị có vừa độ rộng trường đã chọn hay không** và có thể ném lỗi nếu độ dài vượt miền cho phép. Ứng dụng vẫn phải validate payload trước khi encode để tạo lỗi nghiệp vụ rõ ràng và tránh cấp phát không cần thiết.

### 3.2. lengthIncludesLengthFieldLength

Tham số boolean quyết định **giá trị length được ghi có tính số byte của chính trường length hay không**.

Với payload PING dài 4 byte:

| Cấu hình | Giá trị length được ghi | Frame tổng |
| --- | ---: | ---: |
| `new LengthFieldPrepender(4)` | 4 (payload-only) | 4 + 4 = 8 byte |
| `new LengthFieldPrepender(4, true)` | 8 (length field + payload) | 4 + 4 = 8 byte |

Hai frame có cùng số byte trên wire, nhưng **giá trị trong header khác nhau**. Decoder phải được cấu hình đúng quy ước đó.

### 3.3. lengthAdjustment

**lengthAdjustment** là lượng được cộng vào độ dài payload trước khi ghi length field. Nó hữu ích khi protocol quy định length bao gồm hoặc loại trừ một số byte bổ sung.

Với constructor ba tham số:

~~~java
new LengthFieldPrepender(4, 0, false);
~~~

giá trị length là `payloadReadableBytes + 0`, không bao gồm trường length.

~~~java
new LengthFieldPrepender(4, 0, true);
~~~

giá trị length là `payloadReadableBytes + 4`, có tính trường length 4 byte.

Nếu `lengthAdjustment=2`, encoder cộng thêm 2 vào giá trị length ngoài payload và quy tắc include-length-field đã chọn. Không dùng adjustment để “sửa đại” một decoder đang cấu hình sai; hãy viết công thức frame trên giấy trước.

### 3.4. ByteOrder

Byte order phải giống nhau ở client và server:

~~~java
new LengthFieldPrepender(ByteOrder.BIG_ENDIAN, 4);
~~~

hoặc:

~~~java
new LengthFieldPrepender(ByteOrder.LITTLE_ENDIAN, 4);
~~~

Trong protocol network, **big-endian** thường được chọn. Nếu client ghi little-endian nhưng server đọc big-endian, header `04 00 00 00` có thể bị hiểu thành length rất lớn. Chọn một byte order trong protocol specification và kiểm tra cả hai phía.

## 4. Decoder đối xứng: LengthFieldBasedFrameDecoder

**LengthFieldBasedFrameDecoder** đọc trường length từ ByteBuf inbound, xác định tổng chiều dài frame, chờ đủ dữ liệu và phát frame hoàn chỉnh. Những tham số quan trọng:

| Tham số | Ý nghĩa |
| --- | --- |
| **maxFrameLength** | Tổng số byte tối đa của frame, bao gồm header và payload |
| **lengthFieldOffset** | Offset từ đầu frame đến trường length |
| **lengthFieldLength** | Độ rộng của length field theo byte |
| **lengthAdjustment** | Điều chỉnh giá trị length để tính được toàn bộ frame |
| **initialBytesToStrip** | Số byte đầu frame bỏ khỏi output |
| **failFast** | Chọn thời điểm báo lỗi khi frame quá dài ở constructor overload tương ứng |
| **ByteOrder** | Cách diễn giải trường length |

### Công thức cần thuộc

Netty tính chiều dài frame theo ý tưởng:

\[
\text{frameLength}
= \text{lengthFieldValue}
+ \text{lengthFieldEndOffset}
+ \text{lengthAdjustment}
\]

Trong đó:

\[
\text{lengthFieldEndOffset}
= \text{lengthFieldOffset} + \text{lengthFieldLength}.
\]

Sau khi frame đủ, decoder có thể loại bỏ `initialBytesToStrip` byte đầu trước khi phát output.

**lengthFieldValue** là số đọc được từ header theo byte order và độ rộng trường. **lengthFieldEndOffset** là vị trí ngay sau trường length tính từ đầu frame. **lengthAdjustment** làm cho tổng chiều dài tính được khớp với frame thực tế.

### Ví dụ payload-only

Protocol:

~~~text
00 00 00 04 | 50 49 4E 47
length=4      payload=4 byte
~~~

Cấu hình:

~~~java
new LengthFieldBasedFrameDecoder(
    1028, // maxFrameLength = 4 header + 1024 payload
    0,    // lengthFieldOffset
    4,    // lengthFieldLength
    0,    // lengthAdjustment
    4     // initialBytesToStrip
);
~~~

Tính toán:

~~~text
lengthFieldValue       = 4
lengthFieldEndOffset   = 0 + 4 = 4
lengthAdjustment       = 0
frameLength            = 4 + 4 + 0 = 8
initialBytesToStrip    = 4
output                 = 4 byte payload PING
~~~

Đây là cặp cấu hình đối xứng với:

~~~java
new LengthFieldPrepender(4);
~~~

### Ví dụ length bao gồm chính header

Vẫn là frame tổng 8 byte, nhưng header ghi **8**:

~~~text
00 00 00 08 | 50 49 4E 47
length=8      payload=4 byte
~~~

Encoder:

~~~java
new LengthFieldPrepender(4, true);
~~~

Decoder:

~~~java
new LengthFieldBasedFrameDecoder(
    1028,
    0,
    4,
    -4, // Trừ 4 byte length field vì length đã tính header.
    4
);
~~~

Tính toán:

~~~text
lengthFieldValue       = 8
lengthFieldEndOffset   = 4
lengthAdjustment       = -4
frameLength            = 8 + 4 - 4 = 8
initialBytesToStrip    = 4
output                 = PING
~~~

**Lý do cần -4:** length field đã chứa 4 byte header trong con số 8; công thức decoder vốn cộng `lengthFieldEndOffset=4` để bù phần header trước payload. Trừ lại 4 để không tính header hai lần.

## 5. Bảng đối xứng encoder/decoder

| Quy ước protocol | LengthFieldPrepender | LengthFieldBasedFrameDecoder |
| --- | --- | --- |
| Length chỉ đếm payload | `new LengthFieldPrepender(4)` | `max=4+MAX`, `offset=0`, `field=4`, `adjustment=0`, `strip=4` |
| Length đếm header + payload | `new LengthFieldPrepender(4, true)` | `max=4+MAX`, `offset=0`, `field=4`, `adjustment=-4`, `strip=4` |
| Little-endian, payload-only | `new LengthFieldPrepender(ByteOrder.LITTLE_ENDIAN, 4)` | Overload decoder có `ByteOrder.LITTLE_ENDIAN`, `adjustment=0` |
| Length field sau 2 byte magic, đếm payload-only | Cần encoder tạo thêm magic prefix; Prepender ghi length trước payload | `offset=2`, `field=4`, `adjustment=0`, `strip=6` |
| Length field sau magic, length tính cả 4 byte field | Encoder phải phát đúng magic + length + payload và ghi length theo spec | `offset=2`, `field=4`, `adjustment=-4`, `strip=6` |

**Đối xứng không có nghĩa tham số encoder và decoder giống hệt nhau.** Encoder tính giá trị length cần ghi; decoder suy ra tổng frame từ giá trị đó và vị trí trường. Hai phía phải cho ra **cùng một frameLength thực tế**.

### Trường hợp length field nằm sau magic

Frame:

~~~text
CA FE | 00 00 00 04 | 50 49 4E 47
magic    length=4     P  I  N  G
~~~

Length field bắt đầu ở offset 2, dài 4 byte. Nếu length chỉ tính payload:

\[
\text{frameLength} = 4 + (2+4) + 0 = 10.
\]

`initialBytesToStrip=6` loại magic và length khỏi output, để downstream chỉ nhận PING. **LengthFieldPrepender chỉ prepends trường length**, không tự tạo magic `CA FE`; ứng dụng cần custom encoder/handler cho phần prefix bổ sung, và thứ tự outbound phải đảm bảo magic được thêm ở ngoài length field.

### Đừng suy luận adjustment bằng cảm giác

Với mỗi protocol, hãy lập bảng:

| Byte trong frame | Offset | Có được length field đếm không? |
| --- | ---: | --- |
| Magic (nếu có) | 0..1 | Theo đặc tả |
| Length field | 2..5 hoặc vị trí khác | Theo `lengthIncludesLengthFieldLength` |
| Type/flags | Sau length | Theo đặc tả |
| Payload | Phần dữ liệu | Thường có |
| Checksum/trailer | Cuối frame | Theo đặc tả |

Sau đó tính `frameLength` từ byte đầu đến byte cuối và so với công thức decoder. Encoder phải ghi đúng con số protocol quy định. Nếu trường length đếm thêm flags hoặc checksum, `lengthAdjustment` của decoder và `lengthAdjustment` của prepender phải phản ánh chính xác phần đó.

## 6. Sắp xếp ChannelPipeline đúng cho hai chiều

Một lỗi phổ biến là đặt StringEncoder và LengthFieldPrepender sai thứ tự. Pipeline có thứ tự danh sách **Head → Tail**, nhưng outbound event tìm handler theo chiều **từ Tail ngược về Head**.

Với server trao đổi String:

~~~java
pipeline.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(MAX_FRAME, 0, 4, 0, 4));
pipeline.addLast("framePrepender",
    new LengthFieldPrepender(4));
pipeline.addLast("stringDecoder",
    new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("stringEncoder",
    new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new PingHandler());
~~~

### Inbound path

~~~text
HEAD
  -> frameDecoder       ByteBuf raw -> ByteBuf payload
  -> framePrepender     bỏ qua (outbound-only)
  -> stringDecoder      ByteBuf payload -> String
  -> stringEncoder      bỏ qua (outbound-only)
  -> business           nhận String
  -> TAIL
~~~

### Outbound path khi business gọi ctx.writeAndFlush(String)

~~~text
business
  -> stringEncoder      String -> ByteBuf UTF-8
  -> stringDecoder      bỏ qua (inbound-only)
  -> framePrepender     ByteBuf payload -> length header + payload
  -> frameDecoder       bỏ qua (inbound-only)
  -> HEAD               transport
~~~

**StringEncoder phải đứng sau LengthFieldPrepender trong thứ tự danh sách** (gần business hơn), để khi đi ngược outbound, StringEncoder chạy trước và tạo ByteBuf; sau đó LengthFieldPrepender mới thêm header.

Nếu đảo hai handler:

~~~text
HEAD -> stringEncoder -> framePrepender -> ... -> business
~~~

Outbound từ business sẽ đi `framePrepender` trước khi StringEncoder chạy. Prepender nhận String thay vì ByteBuf và không thể đóng khung đúng. Hãy kiểm tra **kiểu message tại mỗi ranh giới handler**, không chỉ nhìn tên handler.

### ctx.write và channel.write

- `ctx.writeAndFlush(msg)` bắt đầu outbound từ context hiện tại, đi về Head; các outbound handler **đứng trước context đó** được gọi.
- `channel.writeAndFlush(msg)` bắt đầu từ Tail, đi ngược về Head; có thể đi qua outbound handler đứng sau business.
- `ctx.fireChannelRead(msg)` chuyển inbound về phía Tail, không phải thao tác outbound.

Trong ví dụ, gọi từ business context bằng `ctx.writeAndFlush("PONG")` sẽ đi qua StringEncoder và LengthFieldPrepender do cả hai đứng trước business.

## 7. LengthFieldPrepender phát ra bao nhiêu ByteBuf?

Một frame ở tầng giao thức là **một message logic**. Tuy nhiên, **LengthFieldPrepender trong Netty 4.1 là MessageToMessageEncoder** và có thể đưa **header ByteBuf** cùng **payload ByteBuf** thành hai output riêng của outbound pipeline.

~~~text
Application gọi:
  ctx.writeAndFlush("PONG")

StringEncoder:
  String "PONG" -> ByteBuf payload (4 byte)

LengthFieldPrepender:
  ByteBuf header  (4 byte: 00 00 00 04)
  ByteBuf payload (4 byte: PONG)

EmbeddedChannel.readOutbound():
  Lần 1 -> header
  Lần 2 -> payload
~~~

Khi transport TCP ghi dữ liệu, hai buffer này vẫn tạo ra **một chuỗi byte liên tục theo thứ tự**. TCP có thể gộp/chia dữ liệu tùy cách vận hành; peer không được dựa vào ranh giới write.

### Test không được đếm nhầm frame

Nếu một response có header và payload tách riêng, test gọi `readOutbound()` hai lần không có nghĩa server trả **hai response**. Test phải ghép chúng theo protocol hoặc kiểm tra riêng:

1. Header có length bằng payload bytes.
2. Payload có đúng nội dung.
3. Không còn ByteBuf outbound dư.
4. Release cả hai buffer sau khi assert.

### Ownership của payload

LengthFieldPrepender quản lý input theo hợp đồng của encoder và phát output hợp lệ cho outbound pipeline. Caller không nên tự release payload ngay sau `writeAndFlush`. Test trở thành owner của các ByteBuf lấy ra từ `readOutbound()` và phải release chúng.

## 8. Ví dụ Netty TCP server

Ví dụ dùng **Netty 4.1.x**, giao thức **4 byte big-endian length chỉ đếm payload**, payload là UTF-8. Request `PING` trả `PONG`; `ECHO hello` trả `hello`.

**LengthPrefixServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class LengthPrefixServer {
    static final int MAX_PAYLOAD = 1024;
    static final int MAX_FRAME = Integer.BYTES + MAX_PAYLOAD;

    static void installPipeline(ChannelPipeline p) {
        p.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME, 0, Integer.BYTES, 0, Integer.BYTES));
        p.addLast("framePrepender",
            new LengthFieldPrepender(Integer.BYTES));
        p.addLast("stringDecoder",
            new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("stringEncoder",
            new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("business", new PingHandler());
    }

    static final class PingHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String request) {
            String response;
            if ("PING".equals(request)) {
                response = "PONG";
            } else if (request.startsWith("ECHO ")) {
                response = request.substring(5);
            } else {
                response = "ERR unsupported command";
            }

            int responseBytes =
                response.getBytes(StandardCharsets.UTF_8).length;
            if (responseBytes < 1 || responseBytes > MAX_PAYLOAD) {
                ctx.close();
                return;
            }

            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Protocol error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        installPipeline(child.pipeline());
                    }
                });

            Channel listening = server.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Main thread được phép chờ bind.
                .channel();
            System.out.println("Listening at 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Tại sao handler không tự tạo length header?** Vì trách nhiệm đó thuộc `LengthFieldPrepender`. Business chỉ trả String; StringEncoder biến nó thành ByteBuf và prepender áp dụng framing. Tách trách nhiệm giúp thay đổi payload serialization mà không viết lại framing.

### Client Java Socket tương ứng

**LengthPrefixClient.java**

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class LengthPrefixClient {
    private static final int MAX_PAYLOAD = 1024;

    static void send(DataOutputStream out, String message)
            throws Exception {
        byte[] payload = message.getBytes(StandardCharsets.UTF_8);
        if (payload.length < 1 || payload.length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Invalid payload length");
        }
        out.writeInt(payload.length); // 4-byte big-endian, payload-only.
        out.write(payload);
        out.flush();
    }

    static String receive(DataInputStream in) throws Exception {
        int length = in.readInt();
        if (length < 1 || length > MAX_PAYLOAD) {
            throw new IllegalStateException("Invalid response length");
        }
        byte[] payload = new byte[length];
        in.readFully(payload);
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            DataInputStream in =
                new DataInputStream(socket.getInputStream());
            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());

            send(out, "PING");
            System.out.println(receive(in)); // PONG

            send(out, "ECHO Xin chào");
            System.out.println(receive(in)); // Xin chào
        }
    }
}
~~~

`DataOutputStream.writeInt` và `DataInputStream.readInt` sử dụng big-endian, khớp cấu hình Netty trong ví dụ. `readFully` bảo đảm client chờ đủ payload theo length thay vì giả định một lần read trả đủ frame.

## 9. Kiểm thử đối xứng encoder/decoder bằng EmbeddedChannel

**EmbeddedChannel** chạy pipeline trong bộ nhớ, phù hợp để kiểm tra:

- Encoder ghi đúng length field.
- Decoder tái tạo đúng payload.
- Header và payload có đúng byte order.
- Dữ liệu chia nhỏ được cumulate.
- Một input chứa nhiều frame phát nhiều message.
- Frame vượt giới hạn bị từ chối.
- Test giải phóng ByteBuf nhận từ outbound.

Nó không mô phỏng kernel TCP, packet loss, TLS handshake thật hay throughput production.

### 9.1. Test LengthFieldPrepender: header và payload

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LengthFieldPrependerTest {
    @Test
    void prependerWritesPayloadLengthAndKeepsPayloadBytes() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8));
        ByteBuf header = null;
        ByteBuf payload = null;
        try {
            channel.writeOutbound("PING");
            header = channel.readOutbound();
            payload = channel.readOutbound();

            assertNotNull(header);
            assertNotNull(payload);
            assertEquals(4, header.readInt());
            assertEquals("PING",
                payload.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (header != null) header.release();
            if (payload != null) payload.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Danh sách handler là `LengthFieldPrepender` rồi `StringEncoder`; outbound đi ngược nên **StringEncoder chạy trước**. Test đọc hai ByteBuf outbound vì prepender phát header và payload như hai thành phần.

### 9.2. Test decoder đối xứng payload-only

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LengthFieldDecoderTest {
    @Test
    void decoderStripsFourBytePayloadOnlyHeader() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                1028, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8));
        try {
            ByteBuf frame = Unpooled.buffer(8, 8);
            frame.writeInt(4);
            frame.writeBytes("PING".getBytes(StandardCharsets.UTF_8));

            channel.writeInbound(frame);
            String message = channel.readInbound();
            assertEquals("PING", message);
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void decoderRejectsFrameAboveConfiguredMaximum() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                8, 0, 4, 0, 4)); // Tối đa 4 header + 4 payload.
        ByteBuf headerOnly = Unpooled.buffer(4, 4).writeInt(5);
        try {
            assertThrows(TooLongFrameException.class,
                () -> channel.writeInbound(headerOnly));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test xác nhận header bị strip và StringDecoder nhận đúng payload. ByteBuf input được chuyển ownership cho pipeline; test không release thêm input sau `writeInbound`.

### 9.3. Round trip qua pipeline hoàn chỉnh

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LengthPrefixPipelineTest {
    private static EmbeddedChannel newChannel() {
        EmbeddedChannel channel = new EmbeddedChannel();
        LengthPrefixServer.installPipeline(channel.pipeline());
        return channel;
    }

    private static String readResponse(EmbeddedChannel channel) {
        ByteBuf header = null;
        ByteBuf payload = null;
        try {
            header = channel.readOutbound();
            payload = channel.readOutbound();
            assertNotNull(header);
            assertNotNull(payload);
            int length = header.readInt();
            assertEquals(length, payload.readableBytes());
            return payload.toString(StandardCharsets.UTF_8);
        } finally {
            if (header != null) header.release();
            if (payload != null) payload.release();
        }
    }

    @Test
    void fragmentedRequestProducesOneFramedResponse() {
        EmbeddedChannel channel = newChannel();
        try {
            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0}));
            assertNull(channel.readOutbound());

            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 4, 'P'}));
            assertNull(channel.readOutbound());

            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {'I', 'N', 'G'}));
            assertEquals("PONG", readResponse(channel));
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneInputProduceTwoLogicalResponses() {
        EmbeddedChannel channel = newChannel();
        ByteBuf input = Unpooled.buffer();
        input.writeInt(4).writeBytes("PING".getBytes(StandardCharsets.UTF_8));
        input.writeInt(10).writeBytes(
            "ECHO hello".getBytes(StandardCharsets.UTF_8));
        try {
            channel.writeInbound(input);
            assertEquals("PONG", readResponse(channel));
            assertEquals("hello", readResponse(channel));
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test thứ nhất chứng minh **header bị chia qua nhiều lần inbound** không làm server phản hồi sớm. Test thứ hai chứng minh **một lần inbound có thể chứa nhiều frame** và business được gọi nhiều lần. Mỗi response logic có header và payload, nên helper đọc hai ByteBuf rồi release cả hai.

## 10. Các biến thể cấu hình thường gặp

### 10.1. Length field tính cả header

~~~java
EmbeddedChannel encoder = new EmbeddedChannel(
    new LengthFieldPrepender(4, true));
~~~

Với payload 4 byte, header value phải là **8**. Decoder tương ứng dùng:

~~~java
new LengthFieldBasedFrameDecoder(
    1028, 0, 4, -4, 4);
~~~

Không ghép encoder payload-only với decoder include-header hoặc ngược lại.

### 10.2. Little-endian

~~~java
LengthFieldPrepender prepender =
    new LengthFieldPrepender(ByteOrder.LITTLE_ENDIAN, 4);
~~~

Decoder phải dùng constructor nhận cùng **ByteOrder.LITTLE_ENDIAN**. Với payload dài 4:

~~~text
Big-endian:    00 00 00 04
Little-endian: 04 00 00 00
~~~

### 10.3. Độ rộng hai byte

~~~java
new LengthFieldPrepender(2);
new LengthFieldBasedFrameDecoder(
    2 + MAX_PAYLOAD, 0, 2, 0, 2);
~~~

Với length 2 byte, **MAX_PAYLOAD không thể vượt 65.535** theo miền unsigned của trường. Đặt giới hạn ứng dụng thấp hơn nếu dịch vụ cần.

### 10.4. Length bao gồm một phần bổ sung

Giả sử payload ByteBuf đã chứa **1 byte message type + body**, và protocol quy định length field đếm toàn bộ phần đó. Vì type đã nằm trong payload ByteBuf, `LengthFieldPrepender(4)` mặc định đã đếm cả type và body. Không cần thêm adjustment.

Nếu protocol quy định trường length **không đếm một trailer 2 byte** nhưng trailer nằm trong frame, encoder phải điều chỉnh length theo định nghĩa đó và decoder phải cộng lại hai byte để tính frame tổng. Việc dùng `lengthAdjustment` cần dựa trên vị trí thực của trailer, không chỉ nhìn kích thước payload business.

### 10.5. Length field không ở đầu frame

Ví dụ có magic 2 byte trước trường length:

~~~text
CA FE | 00 00 00 04 | P I N G
~~~

`LengthFieldPrepender` không tự thêm magic. Có thể dùng custom outbound encoder hoặc handler để thêm magic cùng length/payload. Decoder đặt:

~~~java
new LengthFieldBasedFrameDecoder(
    MAX_FRAME,
    2, // length field bắt đầu sau 2 byte magic
    4,
    0,
    6  // strip magic + length nếu output chỉ cần payload
);
~~~

Nếu trường length đếm **header length field + payload** nhưng không đếm magic, adjustment decoder là **-4**:

~~~java
new LengthFieldBasedFrameDecoder(
    MAX_FRAME, 2, 4, -4, 6);
~~~

Tính frame length: lengthValue (4+payload) + endOffset (6) - 4 = 2+4+payload, đúng tổng magic + length + payload.

## 11. Bảo vệ length field và tài nguyên

Length field đến từ mạng là **dữ liệu không đáng tin cậy**. Không cấp phát buffer theo một giá trị do client gửi trước khi validate.

### Các điều kiện cần kiểm tra

- Length không âm theo protocol.
- Length không vượt **MAX_PAYLOAD**.
- Tổng frame tính theo header + payload + trailer không vượt **MAX_FRAME**.
- Phép cộng length và offset không overflow.
- Kích thước sau giải nén hoặc sau decode object cũng có giới hạn riêng.
- Có timeout/idle policy cho client gửi header rồi giữ kết nối không gửi phần còn lại.

**LengthFieldBasedFrameDecoder** có giới hạn `maxFrameLength`; frame quá dài sẽ bị từ chối theo policy của decoder. Với custom decoder, phải tự validate length trước khi cộng/cấp phát.

### Empty payload

Nếu protocol cho phép length=0, LengthFieldPrepender có thể tạo header với giá trị 0. Decoder có thể phát một frame rỗng sau khi strip header. Business handler cần định nghĩa empty message có hợp lệ không.

Nếu protocol không cho phép payload rỗng, hãy từ chối ở tầng semantic/business hoặc custom decoder có kiểm tra rõ. Không giả định frame decoder mặc định sẽ hiểu mọi quy tắc nghiệp vụ.

### Length field quá nhỏ

Nếu dùng 1 byte length field, payload 256 byte không thể biểu diễn. LengthFieldPrepender có thể ném lỗi khi giá trị vượt khả năng trường. Ứng dụng nên kiểm tra sớm và trả lỗi phù hợp thay vì để lỗi bất ngờ xảy ra trong outbound pipeline.

### Không để decoder chờ vô hạn

Một client có thể gửi header hợp lệ báo 1024 byte rồi gửi 1 byte mỗi phút. Decoder giữ cumulation cho đến khi đủ frame hoặc Channel đóng. Cần **read/idle timeout**, giới hạn số connection và chính sách slowloris; chỉ giới hạn maxFrameLength chưa giải quyết được thời gian giữ kết nối.

## 12. ByteBuf ownership khi dùng LengthFieldPrepender

LengthFieldPrepender là encoder, vì vậy cần hiểu quyền sở hữu input/output:

1. Caller gọi write với ByteBuf payload.
2. Encoder nhận payload theo hợp đồng của `MessageToMessageEncoder`.
3. Encoder tạo header ByteBuf và phát output header/payload cho outbound pipeline.
4. Framework quản lý việc release input của encoder theo contract; output được chuyển tiếp.
5. Transport xử lý các buffer outbound; caller không release cùng ownership sau khi đã chuyển.

**Đừng tự release payload ngay sau `ctx.writeAndFlush(payload)`**, và cũng đừng release ByteBuf outbound trong listener của writeFuture. Nếu test lấy header/payload qua `readOutbound()`, test sở hữu chúng và phải release.

### Ví dụ lỗi double release

~~~java
ByteBuf payload = ctx.alloc().buffer();
payload.writeBytes(bytes);
ctx.writeAndFlush(payload).addListener(done -> {
    payload.release(); // SAI: outbound pipeline đã nhận ownership.
});
~~~

### Trường hợp encode thất bại trước khi chuyển output

Nếu ứng dụng tự viết encoder tạo buffer mới, nó phải release buffer mới khi lỗi xảy ra trước khi output được thêm/chuyển ownership. Với LengthFieldPrepender chuẩn, ưu tiên để codec quản lý theo contract của Netty; không chèn cleanup thủ công ở caller dựa trên phỏng đoán nội bộ.

### Reference count khác write completion

`refCnt()` cho biết reference ownership của ByteBuf; `ChannelFuture` cho biết kết quả thao tác write. Không dùng một cái thay cho cái kia. **WriteFuture success** cũng không chứng minh peer đã đọc hoặc xử lý payload; nếu cần xác nhận nghiệp vụ, protocol phải có response/ACK riêng với request ID.

## 13. TLS, UDP và thứ tự codec

### TLS: mã hóa ở ngoài framing ứng dụng

Với TLS trên TCP, pipeline điển hình:

~~~text
Inbound:
  Socket ciphertext
    -> SslHandler (decrypt)
    -> LengthFieldBasedFrameDecoder
    -> StringDecoder
    -> Business

Outbound:
  Business
    -> StringEncoder
    -> LengthFieldPrepender
    -> SslHandler (encrypt)
    -> Socket ciphertext
~~~

`SslHandler` phải nằm sao cho inbound plaintext được giải mã trước khi frame decoder đọc length field; chiều outbound thì frame được tạo trước khi TLS mã hóa. Nếu đặt framing decoder trước TLS, nó sẽ đọc ciphertext như header length và dễ báo frame không hợp lệ.

**TCP connect success không đồng nghĩa TLS handshake success**. Theo dõi handshakeFuture và xử lý certificate/timeout riêng. LengthFieldPrepender vẫn chỉ đóng khung plaintext của ứng dụng; TLS record framing là tầng khác.

### UDP: mỗi datagram đã có ranh giới

UDP server thường dùng `NioDatagramChannel` và nhận `DatagramPacket`. Ranh giới một datagram đã do transport cung cấp, nên không cần LengthFieldBasedFrameDecoder chỉ để tách datagram A khỏi datagram B. Tuy nhiên, nếu **payload trong một datagram** có cấu trúc length-prefixed hoặc nhiều record, ứng dụng vẫn cần codec để parse nội dung đó.

Datagram có thể mất, trùng hoặc đảo thứ tự. UDP writeFuture success chỉ cho biết thao tác ghi cục bộ hoàn tất theo transport; không chứng minh peer đã nhận datagram. Nếu cần reliability, protocol phải thêm sequence/request ID, ACK và retry phù hợp.

### Backpressure

Encoder có thể tạo ByteBuf nhanh hơn client đọc. Khi outbound buffer tăng, `Channel.isWritable()`, `WriteBufferWaterMark` và `channelWritabilityChanged(...)` cung cấp tín hiệu để ứng dụng điều tiết. LengthFieldPrepender **không giới hạn tổng số message pending**, vì vậy cần queue bounded, max concurrent requests, timeout và policy cho slow clients.

Không chặn EventLoop bằng `sync()`, `await()`, sleep hoặc vòng lặp chờ writable. Không release thủ công ByteBuf đang thuộc outbound queue để “giảm memory”; hãy điều tiết nguồn phát và xử lý queue theo ownership.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Decoder hiểu length lớn bất thường | Client/server khác byte order | Thống nhất BIG_ENDIAN/LITTLE_ENDIAN |
| Frame bị coi dài hơn thực tế đúng bằng header | Length đã bao gồm header nhưng decoder adjustment vẫn 0 | Dùng adjustment âm bằng phần header đã được tính trong length |
| Decoder strip mất payload | `initialBytesToStrip` quá lớn | Strip đúng số byte header cần bỏ |
| Business vẫn thấy length header | `initialBytesToStrip` bằng 0 hoặc sai | Cấu hình strip phù hợp |
| Outbound báo UnsupportedMessageType | Prepender nhận String thay vì ByteBuf | Đặt StringEncoder trước prepender trên outbound path |
| Đảo thứ tự encoder/prepender | Outbound duyệt ngược nên prepender chạy trước StringEncoder | Pipeline list: Prepender trước, StringEncoder sau |
| Test đọc hai ByteBuf và tưởng hai response | Prepender phát header và payload riêng | Ghép theo frame logic trong test |
| Length vượt miền field | Dùng field quá nhỏ hoặc payload không giới hạn | Validate trước encode, chọn field phù hợp |
| Memory tăng vì header hợp lệ nhưng body chưa tới | Client gửi frame chậm/giữ kết nối | Idle/read timeout, connection limits |
| Frame decoder lỗi khi input bị chia | Custom decoder consume header quá sớm | Peek bằng getInt(readerIndex), consume khi đủ |
| Frame bị dính | Không có decoder hoặc max/adjustment sai | Xác minh công thức và đặt frame decoder |
| Outbound ByteBuf leak | Test/handler quên release hoặc queue giữ buffer | Ownership map và refCnt checks |
| Double release | Caller release sau khi write đã chuyển ownership | Để outbound pipeline quản lý |
| WriteFuture success nhưng peer không xử lý | Nhầm local completion với application ACK | Thêm response/ACK và correlation ID |
| TLS handshake xong nhưng decoder lỗi | Thứ tự SslHandler/framing sai hoặc format không khớp | TLS decrypt trước frame decode |

## 15. Quy trình thiết kế một length-prefixed protocol

Trước khi code, viết một protocol contract có các thông tin:

| Thuộc tính | Ví dụ của bài |
| --- | --- |
| Transport | TCP |
| Length field offset | 0 |
| Length field size | 4 byte |
| Byte order | Big-endian |
| Length counts | Payload only |
| Header bytes | 4 |
| Max payload | 1024 |
| Max frame | 1028 |
| Bytes stripped | 4 |
| Empty payload | Không cho phép ở business layer |
| Oversized frame | Decoder reject/close theo policy |
| Charset | UTF-8 strict cho semantic decoder |
| Response correlation | Bài demo tuần tự; production dùng request ID nếu concurrent |

Sau đó:

1. Chọn **LengthFieldPrepender** phù hợp với quy ước length.
2. Tính **LengthFieldBasedFrameDecoder** bằng công thức frameLength.
3. Kiểm tra byte order hai phía.
4. Sắp xếp inbound/outbound handler theo kiểu message tại từng ranh giới.
5. Test encode độc lập, decode độc lập và round trip.
6. Test fragmented/coalesced input, oversized/zero length, malformed payload.
7. Rà ownership ByteBuf và Future ở mọi nhánh.
8. Thêm TCP/TLS integration và load test theo workload thực.

## 16. Bài tập thực hành

### Bài tập A — Tính length field

Payload dài 17 byte, length field 2 byte:

1. Nếu length chỉ đếm payload, giá trị header là bao nhiêu?
2. Nếu length tính cả header 2 byte, giá trị header là bao nhiêu?
3. Tổng frame có bao nhiêu byte trong cả hai trường hợp?
4. Cấu hình `lengthAdjustment` decoder tương ứng là gì?

### Bài tập B — Đối xứng một header khác

Protocol có magic 2 byte, length 4 byte, payload N byte. Length field **chỉ đếm payload**:

~~~text
CA FE | length(4) | payload(N)
~~~

Hãy cấu hình `LengthFieldBasedFrameDecoder` với offset và strip chính xác. Thiết kế encoder tạo magic + length + payload; giải thích vì sao LengthFieldPrepender một mình không sinh magic.

### Bài tập C — Thay byte order

Đổi protocol sang little-endian. Viết encoder và decoder cùng ByteOrder, tạo frame PING và kiểm tra header byte thực tế bằng EmbeddedChannel. Giải thích biểu diễn `04 00 00 00`.

### Bài tập D — Sửa pipeline sai

Pipeline hiện tại:

~~~java
pipeline.addLast("stringEncoder", new StringEncoder(UTF_8));
pipeline.addLast("framePrepender", new LengthFieldPrepender(4));
pipeline.addLast("business", handler);
~~~

Business gọi `ctx.writeAndFlush("PONG")`. Hãy dự đoán handler nào chạy trước và vì sao sai kiểu dữ liệu. Sắp xếp lại pipeline để StringEncoder chạy trước LengthFieldPrepender trên outbound path.

### Bài tập E — Length includes field

Viết một test encoder với `new LengthFieldPrepender(4, true)` và decoder có `lengthAdjustment=-4`. Xác minh payload 4 byte tạo header value 8, frame tổng 8 byte và output decoder chỉ còn payload.

### Bài tập F — Nhiều frame trong một lần inbound

Gửi hai frame PING và ECHO hello trong cùng một ByteBuf. Xác minh hai logical response. Đếm số ByteBuf outbound và giải thích vì sao bốn buffer không có nghĩa bốn response.

### Bài tập G — Giới hạn và slow client

Một client gửi header length=1024 rồi mỗi 10 giây gửi một byte. Thiết kế idle/read timeout và giới hạn số kết nối. Giải thích tại sao maxFrameLength không đủ để ngăn client giữ cumulation lâu.

### Bài tập H — TLS

Vẽ lại pipeline có SslHandler. Chỉ ra chiều inbound giải mã trước framing, chiều outbound framing trước mã hóa, và Future nào theo dõi TCP connect so với TLS handshake.

### Bài tập I — Ownership

Viết test lấy header và payload qua `readOutbound()`. Sau khi assert, release cả hai. Cố ý release thêm ở listener của writeFuture và giải thích vì sao gây double release.

## 17. Câu hỏi tự đánh giá

1. LengthFieldPrepender nhận kiểu message nào?
2. Nó lấy length từ capacity hay readableBytes?
3. `lengthIncludesLengthFieldLength` thay đổi giá trị header ra sao?
4. `lengthAdjustment` có tác dụng gì trong encoder?
5. `lengthFieldOffset` và `lengthFieldEndOffset` khác nhau thế nào?
6. Công thức frameLength của LengthFieldBasedFrameDecoder là gì?
7. Với payload-only 4-byte length field, adjustment decoder là bao nhiêu?
8. Khi length field đã tính chính nó, adjustment decoder cần thay đổi ra sao?
9. `initialBytesToStrip` quyết định phần nào của output?
10. Vì sao maxFrameLength bao gồm cả header?
11. Tại sao StringEncoder phải đứng sau LengthFieldPrepender trong danh sách pipeline?
12. Outbound event đi theo chiều nào trong ChannelPipeline?
13. Vì sao LengthFieldPrepender có thể tạo hai ByteBuf outbound cho một frame logic?
14. EmbeddedChannel test phải release các buffer lấy từ readOutbound không?
15. Vì sao TCP không bảo toàn ranh giới các lần write?
16. Tại sao một length field lớn cần bị từ chối trước khi decoder giữ quá nhiều dữ liệu?
17. SslHandler nằm ở đâu so với frame decoder?
18. UDP datagram có cần stream framing để phân tách các datagram không?
19. WriteFuture success có phải ACK nghiệp vụ không?
20. Những metric nào cần theo dõi khi client đọc chậm?

**Tiêu chí hoàn thành:** Người học cấu hình được **LengthFieldPrepender** và **LengthFieldBasedFrameDecoder** theo cùng một protocol contract, chứng minh được hai chiều encode/decode tạo và đọc cùng frame, đặt đúng thứ tự pipeline, xử lý giới hạn/ownership và kiểm thử được cả fragmented lẫn coalesced TCP input.

## 18. Tài liệu tham khảo

- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — constructor, lengthAdjustment và lengthIncludesLengthFieldLength.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — công thức frameLength, offset, strip và maxFrameLength.
- **Netty 4.1 — MessageToMessageEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html — output list và ownership của input.
- **Netty 4.1 — StringEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/string/StringEncoder.html — chuyển String thành ByteBuf.
- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — thứ tự inbound/outbound handler.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — kết quả thao tác write bất đồng bộ.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — readableBytes, readerIndex, writerIndex và reference count.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — kiểm thử pipeline trong bộ nhớ.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS handshake và pipeline integration.
- **Netty Reference-counted objects:** https://netty.io/wiki/reference-counted-objects.html — ownership, retain và release.
