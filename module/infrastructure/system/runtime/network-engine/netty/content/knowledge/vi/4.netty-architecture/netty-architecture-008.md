# ByteBuf và mô hình dữ liệu truyền qua Pipeline

## 1. ByteBuf nằm ở đâu trong kiến trúc Netty?

Trong chương **Kiến trúc Netty**, `ByteBuf` là kiểu dữ liệu nền tảng để lưu và thao tác byte khi một `Channel` đọc từ hoặc ghi ra transport. `ChannelPipeline` là chuỗi các `ChannelHandler` phối hợp biến đổi và xử lý dữ liệu. Hiểu cả hai cùng lúc giúp giải thích **dữ liệu đang ở dạng gì**, **ai sở hữu bộ nhớ**, **handler nào nhận message**, và **message đi theo hướng nào**.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, bạn sẽ xây dựng client/server bất đồng bộ trên TCP/UDP, sử dụng `EventLoop`, codec, backpressure, TLS và kiểm thử `EmbeddedChannel`. Việc quản lý `ByteBuf` và reference counting đúng là điều kiện để những thành phần ấy hoạt động ổn định khi có nhiều kết nối đồng thời.

Một hình dung về server TCP nhận một request và trả lời:

```mermaid
flowchart LR
    A["Socket nhận byte TCP"] --> B["ByteBuf thô"]
    B --> C["Framing decoder"]
    C --> D["ByteBuf của 1 frame"]
    D --> E["Protocol decoder"]
    E --> F["Request object"]
    F --> G["Handler nghiệp vụ"]
    G --> H["Response object"]
    H --> I["Protocol encoder"]
    I --> J["ByteBuf payload"]
    J --> K["Framing encoder"]
    K --> L["ByteBuf có header"]
    L --> M["Socket gửi byte TCP"]
```

Đây là **luồng dữ liệu khái niệm**. Netty có thể dùng nhiều `ByteBuf`, các vùng nhớ chia sẻ và nhiều bước xử lý nội bộ thay vì luôn tạo một buffer mới ở mỗi ô. Quan trọng là:

- **Inbound:** byte từ transport được giải khung, giải mã và đưa tới xử lý nghiệp vụ.
- **Outbound:** dữ liệu ứng dụng được mã hóa, đóng khung, rồi ghi xuống transport.
- **Ownership:** từng message hoặc buffer có thể được chuyển quyền sở hữu, retain, release hoặc sao chép; không thể chỉ nhìn kiểu dữ liệu để biết ai phải giải phóng.
- **I/O bất đồng bộ:** `writeAndFlush()` thường trả về `ChannelFuture`; một lệnh ghi được gửi đi không đồng nghĩa client đã nhận hoặc đã xử lý.

## 2. ByteBuf khác byte[] và ByteBuffer như thế nào?

### 2.1. Khái niệm

`ByteBuf` là abstraction buffer của Netty, hỗ trợ bộ nhớ heap/direct, cấp phát qua allocator, chỉ số đọc/ghi riêng biệt, các thao tác byte và quản lý reference count đối với nhiều implementation. Trong thực tế, một `Channel` có thể nhận các chunk byte có kích thước bất kỳ; codec cần lưu chúng cho đến khi đủ một message giao thức.

| Đặc điểm | `byte[]` | Java NIO `ByteBuffer` | Netty `ByteBuf` |
| --- | --- | --- | --- |
| Bộ nhớ | Mảng byte trên heap. | Heap hoặc direct. | Heap hoặc direct, pooled/unpooled tùy allocator. |
| Vị trí đọc/ghi | Do ứng dụng tự quản. | Một `position`, `limit`, `capacity`. | `readerIndex` và `writerIndex` độc lập. |
| Mở rộng dung lượng | Tạo mảng khác. | Capacity cố định cho buffer đã tạo. | Có thể mở rộng trong `maxCapacity`, tùy implementation. |
| Slicing/duplicating | Thường tự tính offset/copy. | `slice()`/`duplicate()` chia sẻ bộ nhớ. | `slice()`/`duplicate()`, biến thể retained, `copy()`. |
| Pooling | Tự triển khai. | Không có pooling sẵn trong API `ByteBuffer`. | `PooledByteBufAllocator`, allocator theo `ChannelHandlerContext`. |
| Vòng đời | Thường theo GC. | GC/cleaner tùy loại. | Reference counting là cơ chế ownership quan trọng. |

Chọn `ByteBuf` không làm cho mọi thao tác đều zero-copy. `copy()`, mã hóa UTF-8, giải nén, TLS và nhiều handler có thể phải copy hoặc tạo byte mới. Cần phân biệt **buffer interface** với **chi phí xử lý thực tế**.

### 2.2. Mô hình chỉ số

Một `ByteBuf` sử dụng ba mốc chính:

```text
       0          readerIndex       writerIndex        capacity
       |---------------|----------------|-----------------|
       | đã đọc         | có thể đọc     | có thể ghi      |
       | (discardable)  | (readable)     | (writable)      |
       +----------------------------------------------------+
```

Các bất biến thường gặp:

\[
0 \le readerIndex \le writerIndex \le capacity \le maxCapacity
\]

Các công thức:

\[
readableBytes = writerIndex - readerIndex
\]

\[
writableBytes = capacity - writerIndex
\]

Ví dụ tạo một buffer và đọc hai byte:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

ByteBuf buf = Unpooled.buffer(16);
try {
    buf.writeBytes("Netty".getBytes(StandardCharsets.UTF_8));

    // readerIndex = 0, writerIndex = 5, readableBytes = 5
    byte n = buf.readByte();
    byte e = buf.readByte();

    // readerIndex = 2, writerIndex = 5, readableBytes = 3
    byte originalFirst = buf.getByte(0); // get* không dịch index.
    buf.setByte(0, (byte) 'n');         // set* không dịch writerIndex.

    System.out.println((char) n + " " + (char) e);
    System.out.println((char) originalFirst); // 'N'
} finally {
    buf.release();
}
```

Khi thao tác:

- `writeByte/writeBytes` ghi tại `writerIndex` rồi tăng chỉ số ghi.
- `readByte/readBytes` đọc từ `readerIndex` rồi tăng chỉ số đọc.
- `getByte/getBytes` và `setByte/setBytes` dùng offset tuyệt đối, **không tự thay đổi** reader/writer index.
- `clear()` chỉ đặt lại `readerIndex=0`, `writerIndex=0`; **không xóa byte, không release bộ nhớ**.
- `discardReadBytes()` có thể dồn byte chưa đọc về đầu buffer; phải cẩn trọng nếu đang giữ slice/derived view liên quan.
- Ghi thêm có thể làm buffer nở rộng tới `maxCapacity`; điều này không thay thế kiểm tra giới hạn message.

**Lỗi thường gặp:** sau khi dùng `getBytes(0, ...)`, lập trình viên tưởng readerIndex đã đi tới cuối; sau đó codec đọc lại cùng byte. Hãy chọn rõ thao tác có đổi chỉ số (`read*`) hoặc không (`get*`).

### 2.3. Đọc số nguyên và byte order

`ByteBuf` cung cấp `readInt()`, `writeInt()`, `readShort()`, `getUnsignedByte()`, v.v. Các phương thức mặc định cho số đa byte dùng **big-endian**; khi giao thức quy định little-endian, sử dụng các phương thức như `readIntLE()` và `writeIntLE()`.

```java
ByteBuf frame = Unpooled.buffer();
try {
    frame.writeInt(0x01020304);    // 01 02 03 04
    frame.writeIntLE(0x01020304);  // 04 03 02 01
    assert frame.readInt() == 0x01020304;
    assert frame.readIntLE() == 0x01020304;
} finally {
    frame.release();
}
```

Hai phía của giao thức phải thống nhất **byte order, kiểu field, encoding chuỗi, framing, version, giới hạn kích thước**. Sai byte order ở một length header có thể khiến decoder đọc ra kích thước khổng lồ và từ chối frame.

## 3. Heap, direct, pooled và unpooled ByteBuf

### 3.1. Các loại bộ nhớ

| Loại | Đặc điểm | Trade-off |
| --- | --- | --- |
| **Heap ByteBuf** | Dữ liệu thường nằm trong heap JVM; có thể có backing array. | Thuận tiện khi logic Java cần truy cập mảng; có thể phát sinh copy trong I/O. |
| **Direct ByteBuf** | Vùng dữ liệu ngoài heap JVM, phù hợp nhiều thao tác I/O nền tảng. | Tiêu thụ direct memory, cần quản lý vòng đời; `hasArray()` thường false. |
| **Pooled ByteBuf** | Allocator tái sử dụng vùng nhớ theo chiến lược pool. | Giảm chi phí cấp phát lặp lại; cần theo dõi pool, áp lực bộ nhớ và leak. |
| **Unpooled ByteBuf** | Cấp phát không dựa trên pool tái sử dụng của allocator. | Tiện thử nghiệm và các tình huống đơn giản, nhưng có thể tốn allocation khi tải cao. |

**Heap/direct** mô tả vị trí dữ liệu; **pooled/unpooled** mô tả cơ chế cấp phát/tái sử dụng. Đây là hai trục khác nhau.

Trong một handler Netty, ưu tiên lấy allocator từ context:

```java
ByteBuf buf = ctx.alloc().buffer(256);
ByteBuf heap = ctx.alloc().heapBuffer(256);
ByteBuf direct = ctx.alloc().directBuffer(256);

try {
    buf.writeInt(42);
    heap.writeByte(1);
    direct.writeByte(2);
} finally {
    buf.release();
    heap.release();
    direct.release();
}
```

Ví dụ minh họa cấp phát rồi giải phóng cục bộ; `ctx` là `ChannelHandlerContext`. Trong một server, `ctx.alloc()` tôn trọng cấu hình `ByteBufAllocator` cho channel (thường phù hợp hơn việc tạo allocator mới cho từng request). Đừng dựa vào giả định rằng `buffer()` **luôn** cấp phát direct hay luôn pooled; lựa chọn cụ thể phụ thuộc allocator/cấu hình.

Đối với buffer **direct** hoặc **composite**, gọi `array()` có thể không hợp lệ. Chỉ dùng `array()` khi `hasArray() == true` và xử lý đúng `arrayOffset()`. API `getBytes()`, `readBytes()`, `nioBuffer(s)()` hoặc đọc trực tiếp bằng `ByteBuf` thường phù hợp hơn việc giả định có mảng Java.

### 3.2. Tại sao pooling có ích nhưng không chữa mọi vấn đề?

Với server chat có nhiều kết nối, mỗi giây có thể tạo hàng chục nghìn frame. Pooling làm giảm số lần xin/hoàn trả vùng nhớ mới, nhưng hiệu quả còn phụ thuộc kích thước message và hành vi sử dụng. Một ứng dụng giữ `ByteBuf` quá lâu, retain mà không release hoặc đẩy response vào hàng đợi không giới hạn vẫn có thể cạn bộ nhớ dù dùng pooling.

Theo dõi **heap**, **direct memory**, RSS tiến trình, số connection, pending outbound bytes, GC pauses và log của leak detector. Đừng suy luận chi phí bộ nhớ từ riêng `readableBytes()`: buffer có thể có capacity lớn hơn phần dữ liệu có ích và pool còn giữ các vùng nhớ đã giải phóng để tái sử dụng.

## 4. Inbound, outbound và kiểu message thay đổi qua Pipeline

### 4.1. Pipeline là chuỗi handler có hai chiều

Mỗi `Channel` có một `ChannelPipeline` riêng. Handler inbound thường nhận sự kiện như `channelRead`, `channelActive`; handler outbound xử lý `write`, `flush`, `connect`, v.v.

Với pipeline được thêm theo thứ tự từ trái sang phải:

```text
HEAD
  │
  ├── FrameDecoder          [inbound]
  ├── PayloadDecoder        [inbound]
  ├── FrameEncoder          [outbound]
  ├── PayloadEncoder        [outbound]
  └── BusinessHandler       [inbound]
TAIL
```

**Luồng inbound:** bắt đầu gần `HEAD` rồi chuyển tiếp qua các inbound handler hướng `TAIL`.

**Luồng outbound:** đi từ điểm bắt đầu lệnh ghi **ngược về HEAD**, qua các outbound handler ở phía trước điểm đó. Với `ctx.writeAndFlush(...)` gọi từ `BusinessHandler` trong ví dụ, đường ghi qua `PayloadEncoder` **trước**, rồi `FrameEncoder`. Đây là lý do sắp xếp outbound encoder nhìn từ HEAD có thể gây nhầm.

```mermaid
flowchart LR
    S["Socket: bytes"] --> H["HEAD"]
    H --> FD["FrameDecoder"]
    FD --> PD["PayloadDecoder"]
    PD --> BH["BusinessHandler"]
    BH --> PE["PayloadEncoder"]
    PE --> FE["FrameEncoder"]
    FE --> H2["HEAD: socket write"]
```

Sơ đồ trên biểu diễn thứ tự dữ liệu **nhận rồi phản hồi**; outbound không đi từ `BusinessHandler` tới `TAIL`. Thứ tự thực tế phụ thuộc việc gọi:

- `ctx.writeAndFlush(message)`: bắt đầu tìm outbound handler **phía trước context hiện tại**.
- `channel.writeAndFlush(message)`: khởi phát từ cuối pipeline rồi đi ngược về HEAD.
- `ctx.fireChannelRead(message)`: chuyển message tới **inbound handler kế tiếp**.
- Nếu handler xử lý message mà không gọi `fireChannelRead`, message sẽ dừng ở đó (có thể là mong muốn hoặc bug).

Đặt sai vị trí encoder đôi khi tạo lỗi “unsupported message type” hoặc gửi raw POJO tới transport. Luôn vẽ ra **kiểu Java tại từng bước** trước khi nối pipeline.

### 4.2. Một dòng TCP không tương ứng một message Java

TCP cung cấp luồng byte có thứ tự, không bảo toàn ranh giới lệnh gửi. Hai lần `writeAndFlush()` ở client có thể được server đọc thành một chunk; một lệnh gửi lớn có thể chia thành nhiều lần `channelRead`.

Ví dụ protocol: `[4-byte length][UTF-8 payload]`.

```text
TCP socket có thể giao các chunk:
    lần đọc #1: 00 00
    lần đọc #2: 00 05 68 65
    lần đọc #3: 6c 6c 6f
Mạch byte thực:
    00 00 00 05 | 68 65 6c 6c 6f
        length 5 | "hello"
Sau framing:
    ByteBuf: 68 65 6c 6c 6f
Sau decode:
    String: "hello"
```

Handler nghiệp vụ chỉ nên nhận `String "hello"` **sau khi framing đủ byte**. Nếu tự đọc `readInt()` trực tiếp từ mỗi chunk không có tích lũy trạng thái, handler sẽ lỗi khi header hoặc payload bị chia.

## 5. Các codec đổi ByteBuf sang kiểu miền dữ liệu

### 5.1. Decoder và encoder thường dùng

| Handler / lớp cơ sở | Biến đổi đầu vào → đầu ra | Lưu ý ownership |
| --- | --- | --- |
| `ByteToMessageDecoder` | Chunk `ByteBuf` → một hoặc nhiều message. | Decoder quản lý tích lũy byte; implementation phải xử lý partial frame và không tự retain/release tùy tiện. |
| `LengthFieldBasedFrameDecoder` | Luồng byte có length header → `ByteBuf` của frame. | Đặt `maxFrameLength` để từ chối frame quá lớn. |
| `LineBasedFrameDecoder` | Luồng byte → frame ngăn bởi newline. | Giới hạn chiều dài dòng. |
| `MessageToMessageDecoder<I>` | Một message kiểu I → một hoặc nhiều message khác. | Implementation Netty thường release input sau `decode`; khi pass-through đối tượng reference-counted cần retain thích hợp. |
| `MessageToByteEncoder<I>` | Message kiểu I → byte được ghi vào output `ByteBuf`. | Netty quản lý output và giải phóng input reference-counted theo pipeline encoder. |
| `MessageToMessageEncoder<I>` | Một message kiểu I → nhiều message outbound. | Cần rõ quyền sở hữu input và các output. |
| `StringDecoder` / `StringEncoder` | `ByteBuf` ↔ chuỗi. | Dùng charset thống nhất; với message TCP phải có framing trước. |
| `LengthFieldPrepender` | `ByteBuf` payload → header độ dài + payload. | Phải chạy **sau payload encoder** trên đường outbound. |

Codec thông dụng trong `io.netty.handler.codec` thường tự động giải phóng input khi chuyển kiểu thành công, nhưng **không phải mọi custom handler đều tự release**. Đối với codec tự viết, cần đọc rõ contract của class cơ sở và xử lý exception/ownership.

### 5.2. Cấu hình pipeline chuẩn cho length-prefixed String

Giả sử mọi message có **header 4 byte big-endian ghi số byte UTF-8 của payload**. Giới hạn payload là **64 KiB = 65.536 byte**. Vậy tổng frame tối đa là `65.540 byte` bao gồm header.

```java
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

ChannelPipeline p = ch.pipeline();

p.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(
        65_540, // maxFrameLength (header 4 + payload tối đa 65.536)
        0,      // lengthFieldOffset
        4,      // lengthFieldLength
        0,      // lengthAdjustment
        4       // initialBytesToStrip: bỏ length header
    )
);
p.addLast("payloadDecoder", new StringDecoder(StandardCharsets.UTF_8));

// Outbound chạy từ handler nghiệp vụ về HEAD: StringEncoder rồi Prepender.
p.addLast("frameEncoder", new LengthFieldPrepender(4));
p.addLast("payloadEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
```

Trong đoạn cấu hình trên, `ch` là `SocketChannel`; `BusinessHandler` do ứng dụng tự triển khai và có thể nhận `String`. Chúng ta chủ động sắp xếp:

1. Inbound: `LengthFieldBasedFrameDecoder` nhận byte thô, đợi frame đủ, bỏ bốn byte header rồi phát `ByteBuf` chỉ chứa payload.
2. Inbound: `StringDecoder` chuyển payload thành `String`.
3. Nghiệp vụ: `BusinessHandler` nhận `String`, tạo phản hồi kiểu `String`.
4. Outbound: `StringEncoder` chuyển `String` thành `ByteBuf` UTF-8.
5. Outbound: `LengthFieldPrepender` bổ sung header độ dài.
6. Transport: Netty ghi các byte lên TCP connection.

`LengthFieldPrepender` **không tự chuyển POJO/chuỗi thành byte payload**. Nếu đảo chiều hai encoder trong danh sách được `addLast`, có nguy cơ prepender nhìn thấy `String` thay vì `ByteBuf` và xử lý sai. Cũng cần nhớ payload có thể chứa Unicode nhiều byte: header phải ghi **số byte UTF-8**, không được dùng số ký tự Java.

## 6. Ví dụ server Netty: dữ liệu qua Pipeline từ đầu đến cuối

Ví dụ này minh họa một TCP server nhận String theo length header rồi trả về `ACK:<message>`. Có thể đặt nội dung vào một class `LengthPrefixedEchoServer` trong project Java có dependency Netty 4.1.x.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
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

public final class LengthPrefixedEchoServer {
    private static final int MAX_PAYLOAD = 65_536;

    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LengthFieldBasedFrameDecoder(
                                MAX_PAYLOAD + 4, 0, 4, 0, 4
                            )
                        );
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8)
                        );
                        ch.pipeline().addLast(
                            new LengthFieldPrepender(4)
                        );
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8)
                        );
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String request) {
                                    // Handler ngắn; không blocking I/O.
                                    ctx.writeAndFlush("ACK:" + request)
                                        .addListener(future -> {
                                            if (!future.isSuccess()) {
                                                ctx.close();
                                            }
                                        });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel listening = server.bind(9090).sync().channel();
            System.out.println("Listening on TCP port 9090");
            listening.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**Giới hạn demo:** server chưa có TLS, xác thực, connection limit, idle timeout, giới hạn request in-flight và điều tiết producer khi `isWritable() == false`. Watermark chỉ cung cấp tín hiệu trạng thái outbound, **không tự làm ứng dụng dừng sinh response**. Không gửi message lớn hơn giới hạn đặt cho decoder; với phản hồi có tiền tố `ACK:`, production còn phải kiểm soát kích thước **outbound** độc lập.

`sync()` chỉ xuất hiện trên **main thread** lúc bind/chờ đóng và shutdown. Không dùng `sync()` trong `channelRead0()` vì có thể chặn `EventLoop`. Listener của future ghi là ví dụ xử lý lỗi bất đồng bộ, không phải tín hiệu client đã nhận đủ hay xử lý request.

### 6.1. Bảng luồng dữ liệu của yêu cầu "hi"

| Điểm đi qua | Kiểu message | Nội dung |
| --- | --- | --- |
| Socket → pipeline | `ByteBuf` | `00 00 00 02 68 69` (4-byte length + "hi"). |
| Sau frame decoder | `ByteBuf` | `68 69`. |
| Sau StringDecoder | `String` | `"hi"`. |
| BusinessHandler trả lời | `String` | `"ACK:hi"`. |
| Sau StringEncoder | `ByteBuf` | `41 43 4b 3a 68 69` (6 byte UTF-8). |
| Sau LengthFieldPrepender | Byte stream outbound | `00 00 00 06 41 43 4b 3a 68 69`. |

Đây là **logical data model** theo contract của handler; Netty có thể sử dụng nhiều buffer bên dưới để ghi header và payload.

## 7. Reference counting: ai là chủ sở hữu ByteBuf?

### 7.1. Quy tắc cơ bản

Nhiều `ByteBuf` triển khai `ReferenceCounted` với `refCnt()`. Một buffer được cấp phát mới thường có `refCnt == 1`. Gọi `retain()` tăng số tham chiếu; gọi `release()` giảm số tham chiếu. Khi về 0, vùng nhớ có thể được tái sử dụng/giải phóng và **không được tiếp tục truy cập**.

```text
allocate()            refCnt = 1
retain()              refCnt = 2
release()             refCnt = 1
release()             refCnt = 0 → invalid để truy cập tiếp
```

Reference counting không phải cơ chế “mỗi biến Java là một tham chiếu”. Copy biến `ByteBuf b = a` **không tự retain()**. Thư viện và code ứng dụng cần một **quy tắc ownership** rõ ràng: ai sở hữu buffer lúc này, ai chuyển quyền sở hữu, ai giải phóng.

### 7.2. Contract của các handler phổ biến

| Tình huống | Ai quản lý buffer đầu vào? | Thao tác đúng điển hình |
| --- | --- | --- |
| `ChannelInboundHandlerAdapter.channelRead(ctx, msg)` chỉ chuyển tiếp | Handler sau/pipeline nhận ownership theo quy tắc truyền message. | `ctx.fireChannelRead(msg)`, không release cùng message sau đó. |
| `ChannelInboundHandlerAdapter` xử lý và **nuốt** buffer | Handler hiện tại. | `ReferenceCountUtil.release(msg)` trong `finally` khi không forward. |
| `SimpleChannelInboundHandler<ByteBuf>` mặc định | Handler cơ sở auto-release message đã xử lý sau `channelRead0()`. | Không gọi `release()` thêm một lần cho input mặc định. |
| `SimpleChannelInboundHandler<ByteBuf>` cần forward input | Handler cơ sở sẽ release sau callback. | `ctx.fireChannelRead(msg.retain())` để consumer sau nhận phần reference còn sống. |
| `ByteToMessageDecoder` | Decoder xử lý cumulation và life cycle byte đầu vào. | Không tự release chunk decoder đã nhận bên ngoài contract. |
| Decoder từ `ByteBuf` sang `String` | Codec xử lý release input reference-counted theo contract. | Handler nhận `String`, không cần release `ByteBuf` đã được codec xử lý. |
| Ứng dụng tự cấp phát buffer rồi `ctx.writeAndFlush(buf)` | Ownership của outbound message chuyển sang pipeline Netty khi ghi thành công được chấp nhận. | Không gọi `release()` trên cùng reference ngay sau khi write; dùng future listener để quan sát lỗi. |
| Tác vụ async giữ buffer qua callback | Consumer phải giữ reference còn sống. | Copy hoặc retain trước khi callback kết thúc; release sau khi task hoàn tất. |

**Điểm cần phân biệt:** “ghi thành công” ở hàng outbound nêu trên nói đến **việc chuyển message cho lời gọi write** theo flow Netty, không đồng nghĩa `ChannelFuture` đã hoàn tất thành công trên mạng. Với ngoại lệ đồng bộ xảy ra trước khi ownership được chuyển, code cần xử lý theo contract của API cụ thể; không blindly release một buffer đã có người nhận.

### 7.3. Những lỗi phổ biến

**Memory leak** vì không release input đã tiêu thụ:

```java
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ByteBuf buf = (ByteBuf) msg;
    System.out.println(buf.readableBytes());
    // Sai: không forward, không release -> leak.
}
```

Cách xử lý nếu handler chủ đích kết thúc inbound message tại đây:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        if (msg instanceof ByteBuf) {
            ByteBuf buf = (ByteBuf) msg;
            System.out.println("bytes=" + buf.readableBytes());
        }
    } finally {
        io.netty.util.ReferenceCountUtil.release(msg);
    }
}
```

Ngược lại, nếu chuyển tiếp bằng `ctx.fireChannelRead(msg)` thì handler không được tự release lại cùng reference ngay sau đó.

**Use-after-release** vì giữ input từ `SimpleChannelInboundHandler`:

```java
// Sai: lưu ByteBuf inbound vào queue async mà không retain/copy.
// Handler cha sẽ auto-release sau khi channelRead0() kết thúc.
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    asyncQueue.add(msg); // Rủi ro truy cập buffer sau khi refCnt về 0.
}
```

Phải sửa bằng ownership rõ ràng, kể cả nhánh executor từ chối task.

### 7.4. Ví dụ chuyển xử lý sang executor bằng copy độc lập

Ví dụ dưới đây giả sử handler kế thừa `SimpleChannelInboundHandler<ByteBuf>` và đã được cung cấp một `Executor` có queue giới hạn:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf snapshot = input.copy(); // refCnt riêng, không dùng chung memory.
    try {
        executor.execute(() -> {
            try {
                int payloadSize = snapshot.readableBytes();
                // writeAndFlush từ thread khác được Netty điều phối
                // về EventLoop thích hợp; cần xét channel đã đóng.
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush("bytes=" + payloadSize);
                }
            } finally {
                snapshot.release(); // Consumer release khi xong.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        snapshot.release(); // Executor chưa nhận task.
        ctx.close();        // Chính sách overload minh họa.
    }
}
```

Code giả định `executor` đã khai báo và outbound pipeline có encoder cho `String`; sao chép payload thường tốn thêm CPU/bộ nhớ. Nếu dùng `retain()` hoặc `retainedDuplicate()` để giảm copy, cần tính đến bộ nhớ chia sẻ, thread safety, khả năng consumer sửa cùng vùng byte và reference count. Dù chuyển xử lý ra executor, **không sử dụng queue vô hạn** và không block EventLoop.

## 8. Slice, duplicate, copy và CompositeByteBuf

### 8.1. View chia sẻ dữ liệu so với bản sao

```java
ByteBuf original = Unpooled.copiedBuffer(
    "abcdefgh", StandardCharsets.UTF_8
);
try {
    ByteBuf slice = original.slice(2, 3); // "cde"; chia sẻ vùng nhớ.
    ByteBuf duplicate = original.duplicate(); // View cùng dữ liệu.
    ByteBuf copy = original.copy(2, 3); // "cde"; dữ liệu độc lập.

    try {
        original.setByte(2, (byte) 'X');
        // slice đọc được 'X' ở index 0, copy vẫn là "cde".
    } finally {
        copy.release();
    }
    // Không release thêm slice/duplicate khi chưa retain.
} finally {
    original.release();
}
```

`slice()` và `duplicate()` **không copy** vùng byte. Chúng có chỉ số riêng nhưng chia sẻ dữ liệu và vòng đời backing storage. Những derived buffer không-retained thường **không tăng ref count**; không được giữ chúng sau khi owner gốc đã release. Khi cần chuyển view sang consumer có lifetime độc lập, dùng `retainedSlice()` hoặc `retainedDuplicate()` rồi đảm bảo consumer release đúng cách. Gọi `release()` cả original và slice không-retained có thể gây double-release.

`copy()` tạo bản sao dữ liệu có ownership riêng; an toàn hơn khi task bất đồng bộ có thể tồn tại lâu, nhưng tốn cấp phát và sao chép. Chọn dựa trên lifetime và khối lượng dữ liệu thực tế.

### 8.2. CompositeByteBuf và ý tưởng gom buffer không copy

Một frame có thể gồm header và payload. Nếu dùng `CompositeByteBuf`, có thể biểu diễn chúng như một buffer logic từ nhiều component:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;

ByteBuf header = ctx.alloc().buffer(4).writeInt(5);
ByteBuf payload = ctx.alloc().buffer(5)
    .writeBytes("hello".getBytes(StandardCharsets.UTF_8));

// addComponents(true, ...) chuyển ownership component cho composite.
// Không release riêng header/payload sau khi đã add thành công.
CompositeByteBuf composite = ctx.alloc().compositeBuffer(2);
composite.addComponents(true, header, payload);
ctx.writeAndFlush(composite); // Pipeline tiếp quản ownership composite.
```

Ví dụ tập trung vào trường hợp bình thường, **chưa xử lý đầy đủ ngoại lệ** khi cấp phát, thêm component hoặc enqueue write thất bại đồng bộ. Trong production, phải bảo đảm mọi reference còn sở hữu được giải phóng cả ở nhánh lỗi. Composite có thể tránh copy payload thành một mảng lớn, nhưng việc truy cập xuyên nhiều component hoặc tương tác với transport có thể có chi phí; “composite” không bảo đảm zero-copy trong mọi cấu hình.

## 9. Dữ liệu đi qua TLS, HTTP, WebSocket và UDP như thế nào?

### 9.1. TLS bọc dữ liệu byte của transport

Trong pipeline TCP có TLS, thường đặt `SslHandler` ở đầu pipeline, trước framing/codec của ứng dụng trên đường inbound:

```text
Inbound:
socket → encrypted ByteBuf → SslHandler → plaintext ByteBuf
       → frame decoder → payload decoder → business

Outbound:
business → payload encoder → frame encoder → plaintext ByteBuf
         → SslHandler → encrypted ByteBuf → socket
```

TLS là một tầng mã hóa/xác thực, **không thay thế** message framing của protocol ứng dụng. TLS record và một business message **không có ranh giới 1:1**. Cấu hình TLS phải xác minh certificate/hostname phía client và dùng certificate/private key phía server, kiểm soát handshake timeout và không dùng trust-all trong production.

### 9.2. HTTP và WebSocket

Đối với HTTP/1.1, `HttpServerCodec`/`HttpClientCodec` chuyển byte thành các object như `HttpRequest`, `HttpContent`, `HttpResponse`. Nếu dùng `HttpObjectAggregator`, pipeline tạo full message để dễ xử lý nhưng có thể giữ body trong bộ nhớ: cần giới hạn kích thước để tránh tiêu thụ bộ nhớ quá mức. Với body lớn, nên xử lý chunked/streaming và release content đúng contract.

WebSocket bắt đầu từ HTTP upgrade và sau đó trao đổi `WebSocketFrame`, ví dụ `TextWebSocketFrame` hoặc `BinaryWebSocketFrame`. Một frame nhị phân có `content()` là `ByteBuf`; handler `SimpleChannelInboundHandler<BinaryWebSocketFrame>` auto-release frame đầu vào theo mặc định, bao gồm nội dung được sở hữu bởi frame. Nếu phải phản hồi bằng dữ liệu còn sống sau callback, tạo frame mới từ copy hoặc retain với ownership rõ ràng.

### 9.3. UDP DatagramPacket

Với UDP, endpoint thường nhận `DatagramPacket` chứa `content(): ByteBuf` và địa chỉ `sender()`. Không có TCP accept tạo mỗi `Channel` cho từng peer, và datagram có ranh giới thông điệp riêng do UDP cung cấp (tuy vậy giao thức ứng dụng vẫn có thể cần header/codec).

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {
    ByteBuf payload = packet.content();
    ByteBuf response = ctx.alloc().buffer(payload.readableBytes());
    response.writeBytes(
        payload, payload.readerIndex(), payload.readableBytes()
    );
    ctx.writeAndFlush(new DatagramPacket(response, packet.sender()));
}
```

Snippet đặt trong `SimpleChannelInboundHandler<DatagramPacket>`; cần import `DatagramPacket`, `ByteBuf` và `ChannelHandlerContext`. Input `DatagramPacket` sẽ được auto-release sau callback, còn output là buffer độc lập chuyển sang outbound pipeline. UDP **không** bảo đảm datagram đến đích, đúng thứ tự hay không bị trùng lặp. Khi giữ message qua callback, phải quản lý reference hoặc copy như TCP.

## 10. Ghi dữ liệu, write/flush và backpressure

### 10.1. `write()` khác `flush()`

Netty có `write(message)` để đưa message vào luồng outbound theo contract, còn `flush()` thúc đẩy dữ liệu đang pending được truyền xuống các tầng ghi thích hợp. `writeAndFlush(message)` kết hợp hai thao tác. Nhiều lần `write()` rồi một lần `flush()` có thể giảm số lần flush khi cần batching, nhưng có thể tăng độ trễ do giữ dữ liệu chờ flush.

**Trạng thái future:** `ChannelFuture` từ `writeAndFlush()` cho biết thao tác write của Netty hoàn tất hoặc gặp lỗi. Nó **không xác nhận** server/client bên kia đã parse, validate hay commit nghiệp vụ. Nếu protocol cần acknowledgment, phải thiết kế request ID, response/ACK và timeout riêng.

### 10.2. Khi peer nhận chậm

Một client có thể gửi request rất nhanh nhưng đọc response rất chậm. Outbound pending bytes sẽ tăng; kể cả Netty dùng nhiều EventLoop, bộ nhớ vẫn có thể cạn nếu cứ tạo phản hồi.

```mermaid
flowchart LR
    A["Business producer"] --> B["Encoder / ByteBuf"]
    B --> C["Outbound buffer"]
    C --> D["Socket / peer đọc chậm"]
    C -. "High watermark" .-> E["channelWritabilityChanged"]
    E --> F["Giảm tạo response / bounded queue"]
    F --> A
```

Dùng `Channel.isWritable()` và `channelWritabilityChanged()` cùng cấu hình `WriteBufferWaterMark` để đưa ra tín hiệu điều tiết:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Khi lượng pending outbound bytes vượt high watermark, channel thường trở thành non-writable; sau khi giảm dưới low watermark, channel có thể writable trở lại. Đây là **tín hiệu**, không phải giới hạn cứng cho tổng heap, direct memory hay queue ứng dụng.

Các biện pháp thường dùng là giới hạn request in-flight, bounded queue, giảm tốc hoặc từ chối khi quá tải, áp dụng timeout và theo dõi pending writes. Có thể tạm ngừng inbound bằng `AUTO_READ=false` trong một số giao thức, nhưng cần điều kiện bật lại để tránh deadlock và phải xét các lý do ngừng đọc khác. Với UDP, không có TCP flow control bảo đảm nên cần chính sách giới hạn tốc độ/drop/retry ở tầng ứng dụng.

### 10.3. Bảo vệ EventLoop

Mọi callback được dispatch trên `EventLoop` cần ngắn và dự đoán được. Không dùng `Thread.sleep()`, JDBC/HTTP client đồng bộ hoặc `ChannelFuture.sync()` bên trong handler; chúng có thể chặn nhiều channel thuộc cùng loop.

Một handler có thể chuyển công việc blocking sang executor có giới hạn hoặc dùng API thực sự bất đồng bộ. Tuy nhiên nếu truyền `ByteBuf` cho tác vụ ngoài loop, vòng đời phải được tính riêng; offload xử lý **không tự giải quyết ownership** và có thể làm response hoàn tất sai thứ tự so với request.

## 11. Kiểm thử toàn bộ đường đi dữ liệu bằng EmbeddedChannel

`EmbeddedChannel` chạy các handler/codec trong bộ nhớ, giúp thử data model và reference counting mà không cần mở port TCP. Bài test dưới đây kiểm tra:

1. TCP frame được chia thành hai chunk inbound.
2. Decoder chờ đủ bốn byte header và toàn bộ payload.
3. Handler nhận một `String "hello"`.
4. Outbound tạo phản hồi `"ACK:hello"` với length header **9 byte**.
5. Test release các `ByteBuf` outbound mà nó nhận quyền sở hữu.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

public class PipelineDataFlowTest {
    @Test
    void decoderAndEncoderRoundTrip() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(65_540, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8),
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String request) {
                    ctx.writeAndFlush("ACK:" + request);
                }
            }
        );

        // Đầu vào bị chia ở giữa header bốn byte:
        ByteBuf first = Unpooled.buffer().writeShort(0);
        ByteBuf second = Unpooled.buffer()
            .writeShort(5)
            .writeBytes("hello".getBytes(StandardCharsets.UTF_8));

        // EmbeddedChannel/decoder sẽ tiếp quản inbound buffers.
        channel.writeInbound(first);
        assertNull(channel.readOutbound()); // Chưa đủ frame.

        channel.writeInbound(second);
        // LengthFieldPrepender có thể phát 2 ByteBuf outbound:
        // một header độ dài và một buffer payload.
        ByteBuf lengthHeader = channel.readOutbound();
        ByteBuf payload = channel.readOutbound();
        try {
            assertEquals(9, lengthHeader.readInt());
            assertEquals(
                "ACK:hello", payload.toString(StandardCharsets.UTF_8)
            );
        } finally {
            lengthHeader.release();
            payload.release();
            channel.finishAndReleaseAll();
        }
    }
}
```

Đoạn test yêu cầu dependency JUnit 5 và Netty 4.1.x tương thích. Cần bổ sung ca thử: frame quá lớn, header sai, payload rỗng, message có Unicode nhiều byte, hai frame nối liền, decoder ném exception, outbound thất bại, channel đóng giữa chừng, và test buffer được release khi handler xử lý/forward.

**Giới hạn:** `EmbeddedChannel` kiểm tra hành vi codec/handler, không mô phỏng chính xác TCP congestion, retransmission, TLS handshake thực tế, latency của NIC, scheduler của OS hoặc tải đa kết nối. Để đánh giá hiệu năng, cần thêm integration/benchmark trên socket thật.

## 12. Quy trình debug pipeline và tìm lỗi ByteBuf

Khi gặp lỗi “server không đọc được request”, “unsupported message type”, leak hoặc data corruption, hãy kiểm tra theo thứ tự:

1. **Xác nhận frame format:** header dài bao nhiêu byte, byte order gì, body tính bằng byte hay ký tự, giới hạn frame bao nhiêu?
2. **Vẽ kiểu dữ liệu từng tầng:** socket byte → framed `ByteBuf` → protocol object → response object → outbound `ByteBuf`.
3. **Kiểm tra hướng handler:** inbound chạy HEAD → TAIL; outbound từ vị trí write trở về HEAD. Có encoder đúng kiểu trước điểm ghi không?
4. **Kiểm tra propagation:** handler đã gọi `fireChannelRead` khi cần chuyển tiếp chưa? Có handler nào tiêu thụ message mà không xử lý/release không?
5. **Kiểm tra ownership:** input có auto-release không? `retain()`/`release()` có cân bằng không? Có slice sống lâu hơn owner gốc không?
6. **Kiểm tra async:** tác vụ ngoài EventLoop có giữ buffer đã release? Queue có giới hạn? Response có bị đảo thứ tự không?
7. **Kiểm tra backpressure:** `isWritable()`, outbound pending bytes, request in-flight, tốc độ tạo dữ liệu so với peer.
8. **Kiểm tra TLS và loại protocol:** nếu có `SslHandler`, byte thô inbound của protocol ứng dụng chỉ xuất hiện **sau** giải mã TLS; với HTTP/WebSocket phải xử lý qua codec đúng loại.

Netty có `ResourceLeakDetector` hỗ trợ phát hiện leak reference-counted object. Có thể bật mức chẩn đoán chi tiết hơn khi debug (ví dụ `-Dio.netty.leakDetection.level=advanced` tùy phiên bản), nhưng chế độ theo dõi sâu có chi phí và không chứng minh rằng mọi bug ownership đều đã được phát hiện. Nên kết hợp test vòng đời buffer với quan sát bộ nhớ và kiểm thử tải.

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `IndexOutOfBoundsException` khi parse | Đọc nhiều byte hơn `readableBytes()`; chưa đủ frame. | Dùng framing decoder và kiểm tra giới hạn. |
| `IllegalReferenceCountException` | Dùng buffer sau release hoặc release hai lần. | Rà soát ownership, autoRelease, slice/retain. |
| Leak detector cảnh báo | Buffer bị tiêu thụ nhưng chưa release hoặc giữ reference quá lâu. | Xác định handler cuối cùng sở hữu buffer; release đúng nhánh thành công/lỗi. |
| `UnsupportedMessageTypeException` / lỗi outbound kiểu message | Thiếu encoder, thứ tự outbound sai hoặc write từ context chưa qua encoder. | Vẽ đường outbound và kiểu object tại mỗi handler. |
| Byte sai nội dung giữa các task | Dùng chung view rồi sửa backing memory hoặc sử dụng sau release. | Copy dữ liệu hoặc thống nhất quyền ghi và lifetime. |
| RSS/direct memory tăng mạnh khi peer đọc chậm | Pending outbound buffer hoặc queue ứng dụng không giới hạn. | Backpressure, bounded queue và timeout. |
| p99 tăng dù CPU thấp | EventLoop bị block, I/O downstream chờ, queue và timer. | Đo event loop lag, profile callback, tách blocking work. |

## 13. Bài thực hành và câu hỏi tự kiểm tra

### 13.1. Bài thực hành

**Phần A — chỉ số của ByteBuf:** tạo `Unpooled.buffer(32)`, ghi `writeInt(7)` và `writeBytes("ABC")`; ghi lại `readerIndex`, `writerIndex`, `readableBytes` trước và sau `readInt()`. Dùng `getByte(4)` để chứng minh truy cập tuyệt đối không dời readerIndex. Cuối cùng release buffer.

**Phần B — giao thức nhị phân:** thay String payload bằng một message có `version: 1 byte`, `requestId: 8 byte`, `type: 1 byte` và body UTF-8. Dùng length-prefixed framing với giới hạn tối đa; viết decoder/encoder chuyển `ByteBuf ↔ Request`, xử lý version không hỗ trợ, payload thiếu/đủ và dữ liệu Unicode. Dùng `EmbeddedChannel` cho các ca frame phân mảnh, frame liên tiếp, frame vượt giới hạn.

**Phần C — ownership:** viết hai handler xử lý `ByteBuf`: một dùng `ChannelInboundHandlerAdapter`, một dùng `SimpleChannelInboundHandler<ByteBuf>`. Cho mỗi handler các tình huống tiêu thụ, forward, chạy task async và exception; xác định chính xác nơi retain/release/copy. Dùng leak detection khi debug, không cố ý giữ buffer leak trong hệ thống thực.

**Phần D — backpressure:** cho client gửi nhiều request trong khi server cố tình tạo phản hồi lớn và phía client đọc chậm (môi trường thử nghiệm). Đo pending outbound bytes và `channelWritabilityChanged()`. Thêm bounded queue và điều tiết producer; so sánh heap/direct memory, p95/p99, throughput thành công và tỷ lệ lỗi.

### 13.2. Câu hỏi tự kiểm tra

1. Vì sao `ByteBuf` có riêng `readerIndex` và `writerIndex`? `clear()` có xóa dữ liệu hoặc release không?
2. Vì sao không được giả định mỗi lần đọc TCP sẽ cho đúng một request?
3. Khi gọi `ctx.writeAndFlush()` trong business handler, encoder nào được thực thi trước nếu pipeline thêm `LengthFieldPrepender` rồi `StringEncoder`?
4. Trong `SimpleChannelInboundHandler<ByteBuf>`, nếu forward `ByteBuf` qua `fireChannelRead()`, tại sao cần chú ý `retain()`?
5. `slice()` và `copy()` khác nhau thế nào về memory, indices và lifetime?
6. Vì sao không nên gọi `array()` vô điều kiện trên một `ByteBuf`?
7. Bốn byte độ dài protocol nên mô tả số **byte** hay số ký tự Java? Điều gì xảy ra với tiếng Việt có dấu?
8. `writeAndFlush()` thành công có chứng minh peer đã xử lý nghiệp vụ không?
9. Backpressure dựa trên `WriteBufferWaterMark` có bảo vệ mọi queue ứng dụng và direct memory không?
10. Test nào nên dùng `EmbeddedChannel` và test nào phải sử dụng TCP socket/TLS thực?

**Ghi nhớ:** khi dữ liệu đi qua Netty Pipeline, câu hỏi quan trọng không chỉ là “handler nào chạy tiếp?” mà còn là **message đang thuộc kiểu gì, theo hướng nào, có đủ frame chưa và ai đang sở hữu vùng nhớ đó**. Giữ rõ bốn yếu tố này giúp giảm lỗi phân mảnh message, double-release, memory leak và quá tải khi triển khai client/server Netty ở quy mô thực tế.
