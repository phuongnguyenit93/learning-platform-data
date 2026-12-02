# Xử lý nhiều khung trong một lần nhận dữ liệu

> **Chương: Codec và định khung**  
> Bài học trong module `RUNTIME_NETWORK_ENGINE_NETTY`: xây dựng client/server TCP/UDP bất đồng bộ, hiểu `EventLoop`, `ChannelPipeline`, codec, `ByteBuf`, reference counting, backpressure và TLS. Chủ đề tập trung vào cách Netty xử lý **nhiều khung (frame) trong một lần nhận bytes**, kể cả khi phần cuối chỉ chứa một frame chưa hoàn chỉnh; cách kiểm thử đúng bằng `EmbeddedChannel` và tránh mất, lặp hoặc tráo dữ liệu.

## 1. Bài toán: một lần channelRead không tương ứng một message

TCP là một **byte stream**, không bảo tồn ranh giới các message ứng dụng hoặc ranh giới các lần gọi `write` của bên gửi. Kernel và Netty có thể trao cho handler một `ByteBuf` chứa:

- Một phần của một frame;
- Chính xác một frame;
- Nhiều frame liền nhau;
- Đuôi frame trước, nhiều frame đầy đủ và phần đầu frame tiếp theo.

Ví dụ protocol dùng 4 byte độ dài payload (big-endian) + nội dung UTF-8. Người gửi lần lượt gửi `"A"`, `"BC"` và `"DEF"`:

~~~text
Frame A:    00 00 00 01 | 41
Frame BC:   00 00 00 02 | 42 43
Frame DEF:  00 00 00 03 | 44 45 46
~~~

Netty có thể nhận cả ba trong **một** `channelRead`:

~~~text
00 00 00 01 41 00 00 00 02 42 43 00 00 00 03 44 45 46
|---frame 1--| |-----frame 2----| |------frame 3------|
~~~

Hoặc theo các mảnh khác:

~~~text
channelRead #1: 00 00
channelRead #2: 00 01 41 00 00 00 02 42
channelRead #3: 43 00 00 00 03 44 45 46
~~~

Cả hai trường hợp đều hoàn toàn hợp lệ. Cách gọi thông dụng “TCP sticky packet” đôi khi gây hiểu nhầm: TCP vốn không có ranh giới message ứng dụng. Tách message là trách nhiệm của **framing protocol/decoder**.

**Yêu cầu đúng:** một inbound buffer có thể sinh **0, 1 hoặc N frame hoàn chỉnh**. Dữ liệu chưa đủ của frame cuối phải được giữ để nhận thêm. Không được giả định “một lần write của client = một lần channelRead của server = một frame”.

## 2. Phân biệt fragmentation và coalescing

| Tình huống | Ví dụ | Decoder cần thực hiện |
|---|---|---|
| Phân mảnh | Header 4 byte đến 2+2 byte | Đợi đủ header, không đọc sớm |
| Payload chưa đủ | Header khai báo 10 byte, mới có 3 | Giữ nguyên trạng thái để đợi 7 byte còn lại |
| Gộp nhiều frame | Một chunk chứa ba frame đủ | Phát ba message riêng theo thứ tự |
| Gộp và phân mảnh | Hai frame đầy đủ + 2 byte header frame thứ ba | Phát hai frame, giữ 2 byte dư |
| Frame nối chéo read | Đuôi A + B đầy đủ + đầu C | Hoàn tất A, phát B, giữ C |
| Đầu vào bất hợp lệ | Length vượt max, header sai | Reject/close theo chính sách, không cấp phát vô hạn |

~~~mermaid
flowchart LR
    T["TCP: các đoạn bytes tùy ý"] --> C["Cumulation ByteBuf"]
    C --> D["Framing Decoder"]
    D --> F1["Frame 1"]
    D --> F2["Frame 2"]
    D --> F3["Frame 3"]
    F1 --> P["Payload Decoder"]
    F2 --> P
    F3 --> P
    P --> H["Business Handler"]
~~~

Decoder không chỉ giải quyết “gộp frame”; nó còn giải quyết “frame được chia qua nhiều lần đọc”. Vì vậy, mọi ví dụ và test về nhiều frame nên kiểm tra đồng thời hai hiện tượng này.

## 3. Các tầng của pipeline

~~~text
Socket TCP
   ↓ inbound ByteBuf (chunk không có ranh giới message)
Frame decoder (length-prefix / delimiter / fixed-length)
   ↓ 0..N ByteBuf, mỗi buffer đúng một payload/frame
Message decoder (String / JSON / protobuf)
   ↓ 0..N đối tượng nghiệp vụ
Business handler
~~~

- **Framing decoder** quyết định ranh giới dựa trên một giao thức có định nghĩa.
- **Message decoder** hiểu nội dung **bên trong một frame**.
- **Business handler** nhận message đã hoàn chỉnh, không cần tự ghép các mảnh TCP.

Không đặt `StringDecoder` trực tiếp sau transport rồi mong nó hiểu các frame. Nếu một chunk chứa hai chuỗi cùng các header nhị phân, StringDecoder có thể tạo một chuỗi chứa cả phần header và hai payload, không phải hai message.

### 3.1. Những cách định khung thường gặp

| Giao thức | Codec Netty | Phù hợp | Rủi ro |
|---|---|---|---|
| Độ dài cố định | `FixedLengthFrameDecoder` | Mỗi record n byte | Không hỗ trợ độ dài thay đổi nếu không có quy ước thêm |
| Dòng/delimiter | `LineBasedFrameDecoder`, `DelimiterBasedFrameDecoder` | Command text/log | Delimiter trong payload, escape, max length |
| Length-prefix | `LengthFieldBasedFrameDecoder` | RPC, binary records, TCP text | Offset, byte order, length adjustment, max frame |
| Protocol stateful | `ByteToMessageDecoder` tùy biến | Header phức tạp, nhiều trạng thái | Quên reset, không tiến index, leak buffer |

Nếu protocol length-prefix tiêu chuẩn, **ưu tiên codec dựng sẵn**. Viết decoder tùy biến khi có logic không thể biểu đạt rõ bằng codec chuẩn.

## 4. ByteBuf và những bất biến cần nhớ

`ByteBuf` có hai chỉ số quan trọng:

~~~text
0 <= readerIndex <= writerIndex <= capacity <= maxCapacity

readableBytes() = writerIndex() - readerIndex()
~~~

- `readerIndex`: vị trí byte tiếp theo có thể đọc.
- `writerIndex`: sau byte cuối đã ghi hợp lệ.
- `readableBytes`: số byte thực sự có để parse.
- `capacity`: lượng chỗ hiện cấp phát, **không phải** lượng dữ liệu đã nhận.

Ví dụ capacity=1024, writerIndex=2 thì decoder chỉ có **2 readable bytes** nếu readerIndex=0; không thể `readInt()` 4 byte chỉ vì capacity đủ lớn.

### 4.1. Nhiều frame trong một vùng readable

~~~text
readerIndex = 0
  |
  v
[Length 1][A][Length 2][B C][Length 3][D E F]
                                          ^
                                          writerIndex

Decode lần 1: readerIndex tăng từ 0 lên 5
Decode lần 2: readerIndex tăng từ 5 lên 11
Decode lần 3: readerIndex tăng từ 11 lên 18
~~~

Mỗi frame được tiêu thụ nghĩa là `readerIndex` phải tiến **đúng số byte của frame**. Không được nhảy qua header của frame tiếp theo, cũng không được quay lại đọc lại frame đã phát.

### 4.2. Vì sao cần xử lý phần chưa đủ?

Giả sử:

~~~text
[Length=1][A][Length=2][B C][00 00]
                            └── chỉ có 2 byte đầu header kế tiếp
~~~

Decoder phải phát A và BC, nhưng **giữ lại 00 00**, không xóa hay emit. Khi nhận `00 02 4F 4B`, hai mảnh kết hợp thành header `00 00 00 02` và payload `"OK"`.

## 5. ByteToMessageDecoder có cơ chế decode nhiều lần

`ByteToMessageDecoder` của Netty quản lý **cumulation** — vùng bytes mới nhận được cộng với phần chưa đọc đủ từ trước. Trên một đợt xử lý inbound, nó có thể gọi `decode(ctx,in,out)` **nhiều lượt** để tách hết những frame đủ dữ liệu.

Một mô hình logic:

~~~text
channelRead(inputBuffer)
    │
    ├─ Tích lũy input và bytes còn dư trước đó
    │
    ├─ callDecode(cumulation, output)
    │     ├─ decode() → frame A, index tăng
    │     ├─ decode() → frame B, index tăng
    │     ├─ decode() → frame C, index tăng
    │     └─ decode() → thiếu byte hoặc hết input → dừng
    │
    └─ Chuyển từng frame đã tạo cho inbound handler kế tiếp
~~~

Sơ đồ là khái niệm, không phải cam kết chi tiết mọi bước nội bộ; nhưng kết quả quan trọng là **một lần inbound có thể tạo nhiều output messages**.

### 5.1. Mỗi decode chỉ xuất một frame vẫn đủ

Thường nên viết `decode` như sau:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf in,
        List<Object> out) {
    if (in.readableBytes() < 4) {
        return;
    }

    in.markReaderIndex();
    int length = in.readInt();

    if (length <= 0 || length > MAX_PAYLOAD_BYTES) {
        throw new CorruptedFrameException("Invalid length");
    }

    if (in.readableBytes() < length) {
        in.resetReaderIndex();
        return;
    }

    out.add(in.readRetainedSlice(length));
}
~~~

Đoạn code này tạo **một frame cho mỗi lần gọi decode**; `ByteToMessageDecoder` sẽ tiếp tục gọi decode khi có đủ điều kiện tiến triển và còn bytes, nên không cần tự thêm một vòng while khó kiểm soát.

### 5.2. Quy tắc tiến triển (progress)

| Một lần decode làm gì? | Đánh giá |
|---|---|
| Không tiêu thụ bytes, không emit | Đúng nếu chưa đủ header/payload: return và đợi |
| Tiêu thụ một frame, emit một output | Đúng, có tiến triển |
| Tiêu thụ bytes nhưng không emit | Có thể hợp lệ khi skip header/byte theo protocol; phải có lý do rõ |
| Emit một output nhưng **không tiêu thụ bytes** | Sai; có thể lặp/nhân bản cùng message; Netty có kiểm tra tiến triển |
| Tự spin/polling đến khi bytes xuất hiện | Sai; có thể khóa chính EventLoop đang cần đọc socket |

### 5.3. Vì sao không nên tự viết while(true) thiếu điều kiện?

~~~java
while (true) {
    out.add(parseWithoutMovingReaderIndex(in)); // Sai: lặp vô hạn.
}
~~~

Một vòng lặp tùy biến bắt buộc phải đảm bảo **tiến index hoặc return** ở mọi nhánh. Khi đã dùng `ByteToMessageDecoder`, tận dụng decode loop có sẵn sẽ dễ kiểm thử hơn.

`setSingleDecode(true)` của `ByteToMessageDecoder` có thể hữu ích cho một số ca cần thay đổi pipeline/protocol sau frame đầu, nhưng không phải cấu hình thông thường cho một protocol nhiều frame: bytes còn lại có thể chờ lượt decode tiếp và tạo độ trễ không mong muốn.

## 6. Decoder length-prefix tự viết có giới hạn

Protocol của ví dụ:

~~~text
[4 byte unsigned length, big-endian][payload UTF-8]

Trường length đếm số byte payload, không tính header.
Chấp nhận length từ 1 đến maxPayloadBytes.
Length bằng 0 không hợp lệ trong ví dụ này.
~~~

Dùng `readUnsignedInt()` vì trường length là unsigned 32-bit; giá trị trả về là `long`. Kiểm tra giới hạn **trước khi cast về int**.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class BoundedLengthFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = 4;

    private final int maxPayloadBytes;

    public BoundedLengthFrameDecoder(int maxPayloadBytes) {
        if (maxPayloadBytes <= 0) {
            throw new IllegalArgumentException(
                "maxPayloadBytes must be positive"
            );
        }
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Header chưa đủ: giữ nguyên các bytes đang có.
        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        // Đánh dấu trước header để có thể thử đọc lại.
        in.markReaderIndex();
        long payloadLength = in.readUnsignedInt();

        // Chặn frame rỗng và frame quá dài trước khi cấp phát.
        if (payloadLength == 0
                || payloadLength > maxPayloadBytes) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + payloadLength
            );
        }

        // Mới có một phần payload: khôi phục cả header.
        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Có một frame đầy đủ. Reader tiến đúng payloadLength.
        // Retain để frame còn hợp lệ khi decoder release cumulation.
        ByteBuf frame =
            in.readRetainedSlice((int) payloadLength);

        // Bàn giao frame cho inbound pipeline tiếp theo.
        out.add(frame);
    }
}
~~~

### 6.1. Vì sao mark/reset quan trọng?

Giả sử nhận:

~~~text
00 00 00 05 | 48 45
length=5      H  E
~~~

Sau `readUnsignedInt()`, `readerIndex` đứng ngay trước H, chỉ còn 2 byte readable nhưng cần 5. Phải gọi `resetReaderIndex()` để quay lại **đầu header**, không chỉ quay về đầu payload.

Nếu không reset, lần tiếp theo decoder có thể hiểu những byte đầu của payload là length mới, gây lệch frame và có nguy cơ từ chối sai hoặc giữ cumulation lớn.

**Đúng:**

~~~text
Trước parse:   readerIndex → 00 00 00 05 H E
Đọc header:                    readerIndex → H E
Thiếu payload: readerIndex → 00 00 00 05 H E
Đợi bytes mới; sau đó parse lại cùng header.
~~~

### 6.2. Vì sao dùng readRetainedSlice?

`ByteToMessageDecoder` quản lý `in` và cumulation. Nếu decoder muốn đưa một frame tồn tại sau lượt decode vào `out`, output phải giữ quyền tham chiếu hợp lệ. `readRetainedSlice` tạo view chia sẻ bytes nền nhưng tăng reference count thích hợp cho downstream.

Sau `out.add(frame)`, decoder không được `frame.release()` ngay, vì đã chuyển quyền. Handler cuối cùng phải xử lý/release theo contract; `StringDecoder` thường tự release input `ByteBuf` nó xử lý, còn `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release sau callback.

### 6.3. Frame rỗng có hợp lệ không?

Protocol ví dụ từ chối length 0. Một giao thức khác có thể dùng frame rỗng làm keepalive; khi đó phải định nghĩa rõ hành vi và vẫn **tiêu thụ header** để bảo đảm decoder tiến triển. Không tự tạo output liên tục trên cùng bytes mà chưa move readerIndex.

### 6.4. Giới hạn một frame chưa đủ để chống quá tải

Max payload 1024 bytes chỉ chặn **một** frame quá lớn. Một client vẫn có thể gửi 100.000 frames nhỏ, giữ server bận, hoặc mở nhiều kết nối. Cần thêm giới hạn connections, inbound cumulation, CPU, queue nghiệp vụ, thời gian chờ và outbound backpressure.

## 7. Truy vết ba frame và một phần frame kế tiếp

Dữ liệu một inbound `ByteBuf`:

~~~text
00 00 00 01 41 00 00 00 02 42 43 00 00 00 03 44 45 46
              A                  B  C                 D  E  F
~~~

Tổng 18 byte gồm frame A dài 5, frame BC dài 6, frame DEF dài 7.

| Lượt decode | readerIndex ban đầu | Length | Output | readerIndex sau |
|---|---:|---:|---|---:|
| 1 | 0 | 1 | A | 5 |
| 2 | 5 | 2 | BC | 11 |
| 3 | 11 | 3 | DEF | 18 |
| 4 | 18 | Không còn header | Không có | 18 |

Business nhận lần lượt:

~~~text
business.channelRead("A")
business.channelRead("BC")
business.channelRead("DEF")
~~~

Nếu sau frame DEF còn hai byte đầu header tiếp theo `00 00`, decoder phải **giữ chúng**, không emit frame thứ tư. Khi `00 02 4F 4B` đến, nó mới ghép được `00 00 00 02 4F 4B` và phát `"OK"`.

Điểm cần nhớ: **một input buffer không đồng nghĩa một lần business.channelRead** khi đã có framing decoder.

## 8. Ưu tiên LengthFieldBasedFrameDecoder nếu format đơn giản

Với protocol `[4 byte length][payload]`, dùng codec có sẵn:

~~~java
channel.pipeline().addLast(
    "frameIn",
    new LengthFieldBasedFrameDecoder(
        1024 + 4, // maxFrameLength gồm header và payload
        0,        // lengthFieldOffset
        4,        // lengthFieldLength
        0,        // lengthAdjustment
        4         // initialBytesToStrip: bỏ header
    )
);
~~~

### 8.1. Ý nghĩa tham số

| Tham số | Ý nghĩa | Giá trị trong ví dụ |
|---|---|---:|
| `maxFrameLength` | Giới hạn cả frame theo cách codec tính | 1028 |
| `lengthFieldOffset` | Vị trí trường length trong frame | 0 |
| `lengthFieldLength` | Độ dài trường length | 4 |
| `lengthAdjustment` | Bù trừ khi length không đơn thuần là payload size | 0 |
| `initialBytesToStrip` | Số byte bỏ ở đầu output | 4 |

Nếu header gồm magic/version trước length hoặc length tính cả header, cách cấu hình khác. Không sao chép thông số chỉ vì cùng có field length.

### 8.2. Decoder built-in vẫn xử lý nhiều frame

`LengthFieldBasedFrameDecoder` dựa trên cơ chế `ByteToMessageDecoder`: khi có đủ bytes cho frame 1 nó phát frame 1, tiếp tục với frame 2, rồi dừng khi thiếu bytes cho frame tiếp theo.

~~~java
channel.pipeline()
    .addLast("frameIn",
        new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4))
    .addLast("textIn",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("business",
        new MyStringHandler());
~~~

`MyStringHandler` do ứng dụng tự viết. Một `ByteBuf` TCP chứa nhiều frame có thể khiến business handler nhận nhiều `String` riêng biệt trong cùng một đợt inbound.

### 8.3. Quá dài và dữ liệu không hợp lệ

`LengthFieldBasedFrameDecoder` có `TooLongFrameException`/cơ chế xử lý frame quá dài. Nếu peer cố tình gửi length vượt giới hạn hoặc format sai, cần áp chính sách từ chối/đóng child connection và ghi metrics. Không tích lũy bytes vô hạn để chờ một frame theo length mà client tự khai báo.

## 9. Ví dụ hoàn chỉnh: nhiều request trong một read → nhiều response

Server sau dùng Netty 4.1.x và Java 11+. Client gửi request length-prefixed UTF-8. Business trả `"ack:<số thứ tự>:<request>"`. Nếu một inbound buffer chứa ba frame hoàn chỉnh, business sẽ xử lý ba lần và tạo ba response.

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

public final class MultiFrameTcpServer {
    private static final int MAX_PAYLOAD = 64 * 1024;
    private static final int PORT = 9000;

    private static final class BusinessHandler
            extends SimpleChannelInboundHandler<String> {

        private long sequenceForThisChannel;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            sequenceForThisChannel++;
            String response = "ack:" + sequenceForThisChannel
                + ":" + request;

            // Viết response của từng frame; chưa flush từng lần.
            ctx.write(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            ctx.flush(); // Gom các write trong đợt nhận.
            ctx.fireChannelReadComplete();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: phân loại lỗi, không log payload nhạy cảm.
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
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD + 4, 0, 4, 0, 4))
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            .addLast("textIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("textOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business",
                                new BusinessHandler());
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

### 9.1. Truy vết inbound và outbound

Inbound đi từ head về tail:

~~~text
TCP ByteBuf
 → LengthFieldBasedFrameDecoder: 0..N payload ByteBuf
 → StringDecoder: mỗi payload ByteBuf → String
 → BusinessHandler: mỗi String → một response
~~~

Outbound từ `ctx.write(response)` đi về head:

~~~text
BusinessHandler context
 → StringEncoder: String → UTF-8 ByteBuf
 → LengthFieldPrepender: thêm 4 byte length
 → transport: chờ flush
~~~

Thứ tự đăng ký `LengthFieldPrepender` **trước** `StringEncoder` là cần thiết vì outbound đi từ tail về head. Đảo vị trí có thể khiến prepender gặp `String` trước khi được encode, khiến client nhận dữ liệu thiếu length-prefix.

### 9.2. Vì sao không writeAndFlush cho từng frame?

Business gọi `ctx.write` cho mỗi response rồi `ctx.flush` ở `channelReadComplete`. Batching có thể giảm overhead của nhiều flush nhỏ khi một lần inbound tạo nhiều frame.

Tuy nhiên, `channelReadComplete` **không** phải ranh giới batch message do client định nghĩa; nó là sự kiện hoàn tất một đợt đọc trong Netty. Nếu response được tạo bất đồng bộ ở worker pool, flush ở readComplete có thể diễn ra **trước** khi response được viết, cần flush/deadline riêng. Với ứng dụng ưu tiên latency và không batching, dùng `ctx.writeAndFlush` cho từng response.

### 9.3. State theo Channel

Mỗi child được tạo `new BusinessHandler()`, nên `sequenceForThisChannel` thuộc một Channel. Với callback của handler trên owner EventLoop và không có thread khác truy cập field, tăng biến thường là phù hợp. Đừng dùng một mutable handler cho mọi Channel chỉ để tiết kiệm object mà không thiết kế đúng state/thread safety.

### 9.4. Giới hạn bản demo

Ví dụ dạy framing chứ chưa phải server production: chưa có TLS, authentication, connection quota, idle timeout, các đường graceful drain child channels, hệ thống metrics hoặc backpressure toàn diện. Khi thêm TLS, đặt `SslHandler` gần head, giải mã trước framing và mã hóa sau outbound framing.

## 10. Kiểm thử EmbeddedChannel: ba frame từ một inbound buffer

`EmbeddedChannel` là công cụ kiểm thử đường handler/codec không cần mở socket. JUnit 5 + Netty 4.1.x.

### 10.1. Test 1 — N frame xuất riêng theo thứ tự

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class MultipleFramesTest {
    @Test
    void oneBufferProducesThreeStrings() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new BoundedLengthFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        ByteBuf wire = Unpooled.buffer();
        wire.writeInt(1);
        wire.writeCharSequence("A", StandardCharsets.UTF_8);
        wire.writeInt(2);
        wire.writeCharSequence("BC", StandardCharsets.UTF_8);
        wire.writeInt(3);
        wire.writeCharSequence("DEF", StandardCharsets.UTF_8);

        try {
            assertTrue(channel.writeInbound(wire));
            assertEquals("A", channel.readInbound());
            assertEquals("BC", channel.readInbound());
            assertEquals("DEF", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            // Đã chuyển ownership wire vào EmbeddedChannel.
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Một `writeInbound(wire)` đã tạo ba output `String`. `StringDecoder` tiêu thụ và release input `ByteBuf` theo cơ chế codec; test chỉ lấy String từ inbound queue.

### 10.2. Test 2 — Mảnh tiếp theo hoàn tất A và chứa B

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class FragmentAndCoalesceTest {
    @Test
    void waitsThenEmitsTwoFramesAfterSecondChunk() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new BoundedLengthFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            // Length=3, nhưng chỉ một byte payload 'A'.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {0, 0, 0, 3, 65}
                )
            ));
            assertNull(channel.readInbound());

            // Hoàn thành 'ABC', tiếp theo là frame 'Z'.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {66, 67, 0, 0, 0, 1, 90}
                )
            ));

            assertEquals("ABC", channel.readInbound());
            assertEquals("Z", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Kết quả này chứng minh cumulation vừa giữ phần còn thiếu của A, vừa xử lý B có trong cùng inbound chunk mới.

### 10.3. Test 3 — Decoder có sẵn cũng xử lý nhiều frame

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class BuiltInDecoderTest {
    @Test
    void twoConcatenatedFramesYieldTwoMessages() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        ByteBuf wire = Unpooled.buffer();
        wire.writeInt(2);
        wire.writeCharSequence("hi", StandardCharsets.UTF_8);
        wire.writeInt(3);
        wire.writeCharSequence("bye", StandardCharsets.UTF_8);

        try {
            assertTrue(channel.writeInbound(wire));
            assertEquals("hi", channel.readInbound());
            assertEquals("bye", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### 10.4. Test 4 — Length quá lớn bị từ chối ở header

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class OversizedLengthTest {
    @Test
    void rejectsLengthBeyondLimit() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedLengthFrameDecoder(1024));

        try {
            // Header length = 1025; chưa cần chờ payload.
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 0, 4, 1})
                )
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`CorruptedFrameException` của decoder thuộc họ `DecoderException`. Đóng child theo chính sách khi nhận invalid length; không cần đợi payload bị khai báo quá lớn.

### 10.5. Test 5 — Business handler tiêu thụ hết message

Nếu thêm business handler tiêu thụ String ngay, `EmbeddedChannel.readInbound()` có thể rỗng dù business đã nhận đủ N callbacks. Hãy kiểm thử state riêng:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

final class BusinessReceiveCountTest {
    @Test
    void oneChunkCallsBusinessThreeTimes() {
        List<String> seen = new ArrayList<>();

        SimpleChannelInboundHandler<String> business =
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String msg) {
                    seen.add(msg);
                }
            };

        EmbeddedChannel channel = new EmbeddedChannel(
            new BoundedLengthFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            business
        );

        ByteBuf wire = Unpooled.buffer();
        wire.writeInt(1);
        wire.writeByte('X');
        wire.writeInt(1);
        wire.writeByte('Y');
        wire.writeInt(1);
        wire.writeByte('Z');

        try {
            channel.writeInbound(wire);
            assertEquals(List.of("X", "Y", "Z"), seen);
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`writeInbound(...)` của `EmbeddedChannel` báo liệu còn message trong **hàng đợi inbound của test**; khi business đã tiêu thụ tất cả, queue rỗng không có nghĩa decoder thất bại.

## 11. Kiểm thử outbound: header và payload là một chuỗi byte logic

Định dạng phản hồi của protocol là:

~~~text
String response → UTF-8 bytes → 4-byte length-prefix → TCP
~~~

Trong pipeline, đăng ký `LengthFieldPrepender` trước `StringEncoder` vì hướng outbound đi ngược:

~~~java
p.addLast("frameOut", new LengthFieldPrepender(4));
p.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
~~~

`LengthFieldPrepender` có thể đưa **header và payload thành hai ByteBuf riêng** trên outbound queue. TCP cũng có thể chia/gộp bytes tùy ý. Test không được yêu cầu “một response = một ByteBuf = một packet”.

### 11.1. Test hợp nhất các ByteBuf để so định dạng

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class OutboundFrameFormatTest {
    @Test
    void outputContainsLengthThenUtf8() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8)
        );

        ByteBuf combined = Unpooled.buffer();

        try {
            assertTrue(channel.writeOutbound("ABC"));

            ByteBuf part;
            while ((part = channel.readOutbound()) != null) {
                try {
                    combined.writeBytes(
                        part, part.readerIndex(), part.readableBytes()
                    );
                } finally {
                    part.release();
                }
            }

            assertEquals(3, combined.readInt());
            assertEquals(
                "ABC", combined.toString(StandardCharsets.UTF_8)
            );
            assertEquals(3, combined.readableBytes());
        } finally {
            combined.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Mỗi `readOutbound` bàn giao ownership của `ByteBuf` cho test, vì vậy test phải release từng part. `combined` là buffer do test tạo và cũng cần release.

## 12. Tình huống frame đầy đủ + partial tail

Giả sử input một lần là:

~~~text
[Frame A đủ][Frame B đủ][Header C đủ][Payload C mới có 2/5 bytes]
~~~

Decoder đúng phải:

1. Phát A;
2. Phát B;
3. Đọc thử header C;
4. Thấy payload C chưa đủ và `resetReaderIndex` về trước header C;
5. Return; giữ bytes chưa hoàn chỉnh trong cumulation;
6. Khi nhận tiếp, parse C, rồi xử lý những frame kế tiếp nếu còn bytes.

Các cách sai:

- Return vĩnh viễn sau frame A và bỏ B;
- `clear()` input sau khi xuất A/B;
- Đọc header C rồi return **không reset**;
- Coi `capacity>=payloadLength` là đã có đủ bytes;
- Giải phóng `in` do `ByteToMessageDecoder` đang sở hữu;
- Tự mở một queue vô hạn để chứa mọi phần dư.

### 12.1. Nếu cần parser chuyên biệt

Một decoder có state machine cũng có thể chọn **tiêu thụ header**, lưu length vào field per-Channel rồi đợi payload tiếp theo mà **không reset**. Cách đó hợp lệ nếu state machine ghi nhớ chính xác trạng thái. Nhưng không được pha trộn “đã tiêu thụ header” với cách parse “lần sau luôn đợi header mới”.

Với protocol đơn giản, dùng mark/reset giúp code dễ hiểu và kiểm thử hơn.

## 13. Reference counting khi một input sinh N outputs

Một inbound buffer chứa N frame có thể tạo N retained slices:

~~~text
ByteToMessageDecoder cumulation
   ├─ readRetainedSlice(frame A) → downstream A
   ├─ readRetainedSlice(frame B) → downstream B
   ├─ readRetainedSlice(frame C) → downstream C
   └─ partial tail             → decoder giữ lại
~~~

Quy tắc ownership:

- `ByteToMessageDecoder` quản lý input/cumulation, custom decoder không release `in`.
- `out.add(frame)` chuyển quyền output cho downstream, decoder không release nó ngay.
- `readRetainedSlice` tạo lifetime hợp lệ cho view khi decoder release/discard cumulation.
- `MessageToMessageDecoder` thường auto-release input nó xử lý, ví dụ `StringDecoder` nhận ByteBuf rồi trả String.
- `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release sau callback; không release trùng.
- `ctx.writeAndFlush(buf)` chuyển quyền outbound; caller không release buf sau write.

### 13.1. Sai: giữ non-retained slice sau callback

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ByteBuf frameA = msg.readSlice(5);
    ByteBuf frameB = msg.readSlice(5);

    // SAI nếu queue dùng frame sau callback auto-release msg.
    workQueue.add(frameA);
    workQueue.add(frameB);
}
~~~

`readSlice` không tăng refCnt. Nếu phải gửi frame cho executor khác, hãy tạo `readRetainedSlice` với lifecycle và cleanup rõ, hoặc copy sang `byte[]`/object bất biến. Bounded queue và cancel policy là bắt buộc nếu không muốn giữ pooled/direct memory vô hạn.

### 13.2. Một chunk có nhiều frame không nên làm ứng dụng queue vô hạn

Một peer có thể gửi hàng nghìn frame nhỏ. Decoder phát đủ là đúng về **giao thức**, nhưng phía nghiệp vụ cần hạn mức: số pending requests per Channel, global queue bytes, timeout, scheduler fairness và backpressure. Không sinh một thread cho mỗi frame.

## 14. Backpressure và tránh chặn EventLoop

| Tầng | Rủi ro | Giải pháp |
|---|---|---|
| Cumulation | Client gửi header nhưng không hoàn tất frame | Max length, idle/read timeout, connection limits |
| Decoder | Nhiều frame trên một input | Callback ngắn, tránh parsing nặng, metrics |
| Business | N requests cần JDBC/HTTP blocking | Offload bounded worker pool, timeout |
| Worker queue | N task được tạo nhanh hơn tiêu thụ | Quota per Channel và toàn hệ thống |
| Outbound | Client đọc chậm, writes pending tăng | `Channel.isWritable()`, `channelWritabilityChanged()`, watermarks |
| Memory | Giữ nhiều `ByteBuf` retained | Ownership/cancel cleanup, frame limits, bounded queues |

### 14.1. Không sleep/polling để đợi đủ bytes

Sai trong `decode`:

~~~java
while (in.readableBytes() < requiredBytes) {
    Thread.sleep(1);
}
~~~

Đó là cách chặn chính `EventLoop` có nhiệm vụ nhận thêm bytes từ socket, làm trì hoãn nhiều Channel. Đúng là **return khi thiếu dữ liệu**; Netty gọi lại khi có input mới.

### 14.2. channelReadComplete không phải kết thúc một message batch

`channelReadComplete` được phát sau một đợt đọc trong pipeline, không có nghĩa peer đã gửi hết tất cả business messages. Nếu batching response, có thể flush tại đây, nhưng cần chiến lược riêng với response async và không được để data treo mãi khi upstream handler không forward event.

### 14.3. Không dùng setSingleDecode để che overload

`setSingleDecode(true)` có thể giúp một số tình huống protocol switch, nhưng không tự giải quyết backpressure. Việc giảm số frame decode mỗi lần có thể để bytes còn lại nằm trong cumulation chờ cơ hội tiếp theo. Đối với stream thông thường, ưu tiên giới hạn queue/tốc độ producer và giữ handler nhẹ trên EventLoop.

## 15. Phân biệt TCP, TLS và UDP

**TCP:** Byte stream có thứ tự, nhưng không có message boundaries. Dù sender gửi một frame mỗi write, receiver vẫn có thể nhận nhiều frame trong một read.

**TLS:** `SslHandler` giải mã TLS records trước framing ứng dụng. TLS record cũng không đồng nghĩa application frame. Đúng pipeline:

~~~text
TCP → SslHandler (decrypt)
    → LengthFieldBasedFrameDecoder
    → StringDecoder / business
~~~

Outbound đi ngược: business → StringEncoder → LengthFieldPrepender → SslHandler → TCP. TCP active chưa chứng minh TLS handshake hoặc authentication đã thành công.

**UDP:** Datagram boundary được giữ theo transport, nhưng **một datagram có thể chứa nhiều records nội bộ** nếu protocol định nghĩa vậy. Parser UDP phải tách records trong datagram; không mặc nhiên tích lũy bytes qua các datagram/peer như TCP. UDP còn có khả năng mất, lặp hoặc đảo thứ tự datagram.

## 16. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Kiểm tra/sửa |
|---|---|---|
| Ba frame trong một chunk nhưng business chỉ thấy một | Tự parse một frame rồi bỏ bytes dư | Dùng `ByteToMessageDecoder`/codec chuẩn, kiểm tra decode loop |
| Header frame tiếp theo bị hiểu nhầm | Quên reset khi payload thiếu | Mark/reset hoặc state machine per Channel |
| `IndexOutOfBoundsException` | Dùng `capacity` thay vì `readableBytes` | Kiểm tra đủ header/payload |
| String có byte header lạ | Đặt StringDecoder trước frame decoder | Framing trước, payload decoder sau |
| Decoder vòng lặp vô hạn | Emit nhưng không tiêu thụ; thiếu return | Kiểm tra progress invariant |
| Partial tail bị mất | Gọi `clear()`/release input sai | Để cumulation giữ phần dư |
| Frame quá lớn làm memory tăng | Không giới hạn length | Max frame, timeout và quota bộ nhớ |
| `IllegalReferenceCountException` | View không retained, double release, use-after-handoff | Kiểm tra ownership input/output |
| EmbeddedChannel trả false dù business nhận N message | Business đã tiêu thụ tất cả, inbound queue rỗng | Assert callback list/state |
| Response không có length-prefix | Đặt encoder outbound sai thứ tự | StringEncoder chạy trước prepender khi đi từ tail về head |
| EventLoop lag | Business/blocking hoặc decode CPU quá lớn | Offload công việc nặng có giới hạn |
| TLS thành công nhưng app framing sai | Nhầm TLS record với application frame | Vẫn cần framing decoder sau TLS |

### 16.1. Quy trình debug khuyến nghị

1. Viết ra các bytes protocol của ba frame, gồm cả header.
2. Đẩy chúng bằng **một** `EmbeddedChannel.writeInbound`.
3. Assert đủ ba outputs, đúng thứ tự.
4. Chia frame đầu làm nhiều chunks, kiểm tra decoder không emit sớm.
5. Thử chunk chứa đuôi frame A rồi frame B đầy đủ.
6. Thêm StringDecoder/protocol codec, kiểm tra business callback count.
7. Kiểm tra outbound length-prefix bằng cách nối các ByteBuf output.
8. Thử length 0, quá max, frame thiếu, EOF, client đóng giữa chừng.
9. Kiểm tra ownership và leak detector trên môi trường dev/CI.
10. Thêm integration test TCP loopback và TLS nếu hệ thống dùng TLS.

## 17. Bài tập vận dụng

### Bài tập 1 — Tính readerIndex

Một `ByteBuf` chứa frame payload 2 byte `AB`, frame 1 byte `C`, frame 3 byte `DEF`. Tính tổng số byte; readerIndex sau mỗi frame và số callback nghiệp vụ nếu decoder đúng.

### Bài tập 2 — Hai frame và partial tail

Input có hai frame đầy đủ, sau đó là ba byte đầu của header frame thứ ba. Hãy mô tả output và readerIndex sau decoder, bytes cần giữ để chờ lượt nhận tiếp.

### Bài tập 3 — Viết lại decoder sai

Một `ChannelInboundHandlerAdapter` gọi `readInt`, đọc payload rồi return. Hãy đổi sang `ByteToMessageDecoder` với một frame mỗi lượt decode, có max length, mark/reset và `readRetainedSlice`.

### Bài tập 4 — Progress invariant

Một decoder gọi `out.add(in.slice(in.readerIndex(), 1))` nhưng không tăng readerIndex. Vì sao nguy hiểm? Thay `slice` bằng `retainedSlice` có giải quyết được không?

### Bài tập 5 — Header khác layout

Một frame có 2 byte magic, 1 byte version, 4 byte length và payload. Length chỉ tính payload. Xác định `lengthFieldOffset=3`, `lengthFieldLength=4`, `lengthAdjustment=0` và `initialBytesToStrip=7` nếu muốn output chỉ chứa payload. Tính maxFrameLength khi payload tối đa 1024 bytes.

### Bài tập 6 — Batching response

Một đợt inbound sinh 50 response. Hãy viết business handler dùng `ctx.write` trong `channelRead0` và `ctx.flush` tại `channelReadComplete`. Vì sao phương án này cần sửa khi response được tạo sau khi worker pool hoàn thành?

### Bài tập 7 — ByteBuf ownership

Sau `out.add(in.readRetainedSlice(length))`, ai release frame? Nếu business nhận ByteBuf qua `SimpleChannelInboundHandler` thì auto-release ra sao? Nếu chuyển qua executor, nên copy hay retained view; cleanup khi task reject/cancel thế nào?

### Bài tập 8 — Giới hạn tài nguyên

Một client gửi header length=2 GiB rồi im lặng, một client gửi 100.000 frames dài 1 byte. Hãy thiết kế max frame, timeout, quota CPU/queue, backpressure và quyết định đóng kết nối.

### Bài tập 9 — TCP khác UDP

Một UDP datagram chứa ba records TLV. Phân biệt việc tách ba records đó với việc tích lũy frame trên TCP. Nêu vì sao phải kiểm tra sender, sequence number nếu ứng dụng cần reliability.

### Bài tập 10 — Bộ test hoàn chỉnh

Viết `EmbeddedChannel` tests cho N frames một lần đọc, frame phân mảnh, chunk chứa đuôi A + B, header sai, length quá max, length 0 theo policy, two frames + partial tail, outbound framing và release ByteBuf. Sau đó kiểm thử thêm TCP thật trên loopback.

## 18. Checklist thiết kế và kết luận

- [ ] Không coi một `channelRead` là một application message.
- [ ] Phân biệt TCP fragmentation và coalescing.
- [ ] Framing decoder đặt **trước** String/JSON/protocol decoder.
- [ ] Một chunk có thể xuất **0..N** frames.
- [ ] Decoder phát đủ các frame hoàn chỉnh và giữ phần chưa đủ.
- [ ] Dùng `readableBytes` thay vì capacity để kiểm tra header/payload.
- [ ] Mark/reset hoặc state machine đúng khi header đã đọc nhưng payload thiếu.
- [ ] Decode có progress: emit đi kèm tiêu thụ bytes.
- [ ] Không spin hoặc chặn `EventLoop` để chờ input.
- [ ] Có max frame size, timeout và giới hạn queue/memory.
- [ ] Dùng retained slice hoặc copy theo ownership, release đúng ở downstream.
- [ ] Không share decoder có state/cumulation giữa các Channel.
- [ ] Outbound StringEncoder/LengthFieldPrepender đúng thứ tự.
- [ ] Batching/flush và backpressure có chính sách rõ.
- [ ] Test bằng `EmbeddedChannel` cho gộp, phân mảnh, partial tail, invalid length và lỗi.
- [ ] Bổ sung integration test TCP/TLS trước production.

**Kết luận:** Một lần Netty nhận dữ liệu có thể chứa nhiều frame hoàn chỉnh cùng một phần frame chưa đủ. Framing decoder phải **xuất từng frame đúng thứ tự**, tiến readerIndex theo lượng byte đã tiêu thụ và giữ phần dư đến lần nhận tiếp theo. `ByteToMessageDecoder` đã hỗ trợ cumulation và gọi decode lặp; kết hợp kiểm tra length, ownership `ByteBuf`, `EmbeddedChannel`, timeout và backpressure sẽ giúp xử lý an toàn những trường hợp TCP chia hoặc gộp message.
