# Heap buffer, direct buffer và truy cập mảng nền

Trong Netty, dữ liệu nhận từ TCP/UDP và dữ liệu chuẩn bị gửi ra mạng thường được biểu diễn bằng `ByteBuf`. Cùng một API này có thể đại diện cho vùng byte trong **Java heap** hoặc **direct memory ngoài heap**. Sự khác biệt không nằm ở cách gọi `readBytes()` hay `writeBytes()`, mà chủ yếu ở vị trí lưu trữ, khả năng truy cập mảng `byte[]` nền, chi phí giao tiếp với thư viện khác và vòng đời quản lý bộ nhớ.

Một lỗi phổ biến là viết `byte[] payload = buf.array()` trên mọi `ByteBuf`: chương trình có thể chạy tốt trong test dùng heap buffer nhưng ném `UnsupportedOperationException` khi production nhận direct buffer. Ngay cả khi `array()` hoạt động, mảng có thể chứa dữ liệu **ngoài** phần payload hợp lệ. Dùng sai `arrayOffset()`, `readerIndex()` hoặc `readableBytes()` có thể khiến parse sai thông điệp, gửi thừa byte hay làm lộ dữ liệu không mong muốn.

Bài thuộc chương **ByteBuf** trong module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục tiêu là phân biệt heap/direct, sử dụng `hasArray()` và `arrayOffset()` chính xác, xử lý view/slice/composite, cấp phát và giải phóng theo reference counting, đồng thời minh họa một pipeline Netty 4.x với kiểm thử `EmbeddedChannel`.

## 1. ByteBuf trừu tượng hóa thao tác byte, không đảm bảo có byte[]

`ByteBuf` cung cấp reader/writer indexes, capacity, các thao tác đọc/ghi theo index và các view dữ liệu. Nó **không cam kết** mọi implementation đều chứa một mảng Java có thể lấy trực tiếp.

~~~text
                          ByteBuf (API)
                              |
              +---------------+---------------+
              |                               |
         Heap-backed                     Direct memory
         Java heap                       off-heap/native
              |                               |
       byte[] có thể có                Không phải byte[] nền
       và có thể truy cập              Java thông thường
              |                               |
       Unpooled / pooled                Unpooled / pooled
              |                               |
              +---------------+---------------+
                              |
                     slice / duplicate /
                     composite / wrapper
             có thể thay đổi cách truy cập
                     và vòng đời dữ liệu
~~~

| Khía cạnh | Heap buffer | Direct buffer |
| --- | --- | --- |
| Nơi lưu byte | Java heap | Vùng nhớ ngoài Java heap |
| `isDirect()` | Thông thường `false` | `true` |
| `hasArray()` | **Có thể** `true` nếu có mảng nền truy cập được | Thông thường `false` |
| `array()` | Chỉ gọi khi `hasArray()` trả `true` | Không được giả định có mảng |
| Phù hợp với API chỉ nhận `byte[]` | Có thể truy cập mảng có kiểm soát hoặc copy | Thường copy sang `byte[]` hoặc dùng API nhận `ByteBuffer` |
| Tương tác I/O | Có thể phải copy tới vùng nhớ phù hợp transport | Có thể thuận lợi với một số đường I/O native/NIO |
| Quản lý tài nguyên | Heap chịu áp lực GC, buffer vẫn có thể reference-counted | Direct memory có hạn mức riêng; pooling và release rất quan trọng |
| Hiệu năng | Phụ thuộc workload, codec và allocator | Không mặc định nhanh hơn trong mọi trường hợp |

**Hai câu hỏi khác nhau:** `isDirect()` hỏi về tính chất vùng nhớ; `hasArray()` hỏi có thể truy cập mảng Java nền không. Không suy ra `hasArray() == true` chỉ vì `isDirect() == false`: `CompositeByteBuf` hoặc một wrapper có thể không cung cấp mảng nền duy nhất.

Không nên buộc handler phải biết lớp cụ thể như `UnpooledHeapByteBuf` hay `PooledUnsafeDirectByteBuf`. Handler được thiết kế đúng cần hoạt động qua **hợp đồng `ByteBuf`**, trừ khi thật sự có một tối ưu đã được đo và giới hạn rõ.

## 2. Đầu tiên phải hiểu readerIndex, writerIndex và capacity

Trong `ByteBuf`, vùng dữ liệu có thể đọc là khoảng **[readerIndex(), writerIndex())**, không phải toàn bộ storage.

~~~text
capacity = 12 byte

byte index:     0   1   2   3   4   5   6   7   ... 11
              [ ? ][ ? ][ P ][ I ][ N ][ G ][ ? ][ ? ] ...
                         ^               ^
                    readerIndex=2   writerIndex=6

readableBytes() = writerIndex - readerIndex = 4
payload hợp lệ  = PING, không phải cả capacity 12 byte
~~~

| API | Ý nghĩa | Làm thay đổi index? |
| --- | --- | --- |
| `capacity()` | Dung lượng ByteBuf hiện có | Không |
| `readerIndex()` | Vị trí byte sẽ được đọc tiếp | Getter: không |
| `writerIndex()` | Vị trí tiếp theo có thể ghi tuần tự | Getter: không |
| `readableBytes()` | Số byte ở khoảng reader/writer index | Không |
| `getByte(index)` và `getBytes(index,...)` | Đọc theo index chỉ định | **Không** |
| `readByte()` và `readBytes(...)` | Đọc tuần tự và tiêu thụ dữ liệu | **Có**, tiến reader index |
| `setByte(index,value)` | Ghi theo index chỉ định | Không tự tiến writer index |
| `writeByte(value)` và `writeBytes(...)` | Ghi tuần tự | **Có**, tiến writer index |

Một buffer mới có thể được cấp phát capacity lớn nhưng `writerIndex() == 0`, nghĩa là **chưa chứa byte nào có thể đọc**. Khi buffer đã tiêu thụ một phần, `readerIndex() > 0`; phần đầu storage không còn thuộc payload hiện tại.

Vì vậy, không dùng `buf.array().length` hoặc `buf.capacity()` làm chiều dài bản tin. Những byte ngoài vùng readable có thể là dữ liệu cũ, chưa được ghi, hoặc vùng nhớ được dùng cho mục đích khác.

## 3. Kiểm tra khả năng truy cập mảng nền bằng hasArray

Đây là mẫu kiểm tra cơ bản trước khi đưa ByteBuf vào một API nhận `byte[]` với offset và length:

~~~java
import io.netty.buffer.ByteBuf;

void consumeReadableArray(ByteBuf buf) {
    if (!buf.hasArray()) {
        // Phải dùng đường khác, không được gọi buf.array().
        return;
    }

    byte[] underlying = buf.array();
    int offset = buf.arrayOffset() + buf.readerIndex();
    int length = buf.readableBytes();

    // API xử lý đồng bộ trong lúc buf còn sống.
    consumeBytes(underlying, offset, length);
}
~~~

`consumeBytes` ở đây là hàm của ứng dụng (không phải Netty API). Với một buffer có mảng nền:

- `array()` trả **tham chiếu** đến mảng; không tự tạo bản copy.
- `arrayOffset()` cho biết byte ở index 0 của **ByteBuf view hiện tại** nằm ở vị trí nào trong mảng nền.
- `readerIndex()` chỉ điểm bắt đầu đoạn dữ liệu còn đọc được trong view.
- `readableBytes()` chỉ chiều dài đoạn hợp lệ.

Công thức phải sử dụng:

~~~text
start = buf.arrayOffset() + buf.readerIndex()
length = buf.readableBytes()

Mảng cần xử lý: underlying[start ... start + length - 1]
~~~

### Tại sao không thể bỏ arrayOffset?

Một `ByteBuf` có thể là slice của một buffer khác.

~~~text
Mảng gốc:
index   0   1   2   3   4   5   6   7   8
       [x] [x] [H] [E] [L] [L] [O] [y] [y]
               |------- slice -------|

Slice từ parent.slice(2, 5):
index   0   1   2   3   4
       [H] [E] [L] [L] [O]

readerIndex của slice = 0
readableBytes của slice = 5
arrayOffset của slice có thể bằng 2
~~~

Nếu lập trình viên lấy `buf.array()` rồi đọc từ `buf.readerIndex()` mà bỏ `arrayOffset()`, kết quả từ slice phía trên bắt đầu tại `xx` thay vì `HELLO`. Đây là lỗi có thể bị bỏ sót khi test chỉ tạo buffer từ index 0.

Không tự tính offset từ parent khi đã nhận một slice khác. Hãy truy vấn `arrayOffset()` trên **chính ByteBuf mà handler đang dùng**.

## 4. Cách viết hàm đọc an toàn cho cả heap và direct

Một helper chuyển đúng đoạn byte readable thành `String` có thể tận dụng array khi có, và copy có chủ đích khi không có:

~~~java
import io.netty.buffer.ByteBuf;
import java.nio.charset.StandardCharsets;

public final class SafeByteBufText {
    private SafeByteBufText() {}

    public static String readableUtf8(ByteBuf buf) {
        int index = buf.readerIndex();
        int length = buf.readableBytes();

        if (buf.hasArray()) {
            return new String(
                    buf.array(),
                    buf.arrayOffset() + index,
                    length,
                    StandardCharsets.UTF_8);
        }

        byte[] copy = new byte[length];
        buf.getBytes(index, copy);
        return new String(copy, StandardCharsets.UTF_8);
    }

    public static byte[] copyReadable(ByteBuf buf) {
        byte[] copy = new byte[buf.readableBytes()];
        buf.getBytes(buf.readerIndex(), copy);
        return copy;
    }
}
~~~

**Ba điểm cần kiểm tra trong code:**

1. Hàm không gọi `array()` trên direct buffer hoặc ByteBuf không có mảng nền.
2. Hàm chỉ đọc `readableBytes()` byte, bắt đầu tại `readerIndex()` và cộng `arrayOffset()` nếu dùng array.
3. `getBytes(index, copy)` không làm tiến `readerIndex()`. `new String(...)` hoặc mảng được copy có vòng đời độc lập với buffer ban đầu.

Nếu muốn **tiêu thụ** byte và tiến reader index, có thể chọn `readBytes(byte[])` thay cho `getBytes(...)`. Điều này phải được chủ ý: codec và handler khác trong pipeline có thể dựa trên các index hiện tại.

Đoạn mã giả định các byte đã là UTF-8 phù hợp. Java có thể dùng ký tự thay thế với chuỗi byte mã hóa không hợp lệ; giao thức đòi hỏi UTF-8 nghiêm ngặt nên sử dụng `CharsetDecoder` với `CodingErrorAction.REPORT` hoặc validation tương đương.

### Khi nào luôn copy là lựa chọn tốt hơn?

Với API có thể giữ dữ liệu, truyền dữ liệu tới worker thread hoặc xử lý sau khi callback Netty trả về, `copyReadable(buf)` thường là hợp đồng đơn giản và an toàn hơn. Nó trả một mảng Java **do ứng dụng sở hữu**, không còn phụ thuộc vòng đời pooled buffer.

Nếu API chỉ **đọc đồng bộ** trong cùng callback và không giữ mảng, đường `hasArray()` có thể tránh copy. Nhưng tối ưu đó phải dựa trên profile thực tế; việc sử dụng trực tiếp mảng nền làm coupling giữa ứng dụng và chi tiết storage cao hơn.

## 5. Các trường hợp gọi array() là sai hoặc nguy hiểm

| Tình huống | Vấn đề | Cách an toàn |
| --- | --- | --- |
| `buf.isDirect() == true` | Không có mảng Java nền phù hợp `array()` | Dùng `getBytes(...)`, ByteBuf API hoặc NIO view |
| `buf.hasArray() == false` | `array()` có thể ném `UnsupportedOperationException` | Kiểm tra `hasArray()`, fallback có chủ đích |
| Heap slice có offset khác 0 | Đọc sai vị trí đầu nếu quên offset | `arrayOffset() + readerIndex()` |
| Buffer đã đọc bớt byte | `readerIndex() > 0` | Không đưa byte đã tiêu thụ vào payload |
| Buffer còn capacity chưa được ghi | Mảng dài hơn readable region | Không gửi cả mảng nền |
| `CompositeByteBuf` | Không nhất thiết có một `byte[]` duy nhất | `getBytes(...)` hoặc `nioBuffers(...)` |
| Pooled buffer sau release | Mảng có thể được tái sử dụng | Copy trước khi release nếu muốn giữ dữ liệu |
| API khác lưu tham chiếu `byte[]` | Có thể đọc sau khi storage thay đổi hoặc bị tái dùng | Cấp bản copy với ownership riêng |
| Handler giữ `ByteBuf` qua async callback | Inbound có thể đã được auto-release | `retain()/release()` hoặc copy thành DTO |

**Đừng cho rằng `hasArray() == true` nghĩa là mảng được sở hữu riêng.** `buf.array()` có thể chính là mảng do caller khác cung cấp bằng `Unpooled.wrappedBuffer(byte[])`; việc ghi qua một bên sẽ ảnh hưởng bên kia.

Ví dụ:

~~~java
byte[] bytes = new byte[] {'P', 'I', 'N', 'G'};
ByteBuf wrapped = Unpooled.wrappedBuffer(bytes);

try {
    bytes[0] = 'S';
    // wrapped nhìn thấy sự thay đổi trên cùng storage.
    // Không dùng wrapped làm snapshot dữ liệu bất biến.
} finally {
    wrapped.release();
}
~~~

Nếu muốn một snapshot độc lập từ `byte[]` nguồn, chọn `Unpooled.copiedBuffer(...)` hoặc copy theo cách khác.

## 6. Cấp phát heap và direct qua ByteBufAllocator

`ByteBufAllocator` cho phép yêu cầu loại buffer mong muốn. Trong handler, nên dùng `ctx.alloc()` nếu muốn tuân theo allocator của Channel.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;

// Đoạn ví dụ đặt trong handler đã có ChannelHandlerContext ctx.
ByteBufAllocator allocator = ctx.alloc();

ByteBuf heap = allocator.heapBuffer(256);
ByteBuf direct = allocator.directBuffer(256);

try {
    heap.writeBytes(new byte[] {1, 2, 3});
    direct.writeBytes(new byte[] {4, 5, 6});

    System.out.printf("heap direct=%b hasArray=%b%n",
            heap.isDirect(), heap.hasArray());
    System.out.printf("direct direct=%b hasArray=%b%n",
            direct.isDirect(), direct.hasArray());
} finally {
    // Ta tự cấp phát và chưa giao ownership đi nơi khác.
    heap.release();
    direct.release();
}
~~~

| Cách tạo | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `ctx.alloc().heapBuffer(n)` | Yêu cầu buffer trên heap | Không suy luận array access nếu chưa gọi `hasArray()` |
| `ctx.alloc().directBuffer(n)` | Yêu cầu buffer direct | Không dựa vào `array()` |
| `ctx.alloc().buffer(n)` | Để allocator chọn loại mặc định | Loại cụ thể có thể phụ thuộc cấu hình allocator |
| `ctx.alloc().ioBuffer(n)` | Yêu cầu buffer phù hợp định hướng I/O | Có thể ưu tiên direct theo điều kiện nền tảng |
| `Unpooled.heapBuffer(n)` | Heap buffer không dùng pooled allocator | Tiện cho test/ví dụ |
| `Unpooled.directBuffer(n)` | Direct buffer không dùng pooled allocator | Cấp phát native thường cần tránh lặp quá nhiều |
| `Unpooled.wrappedBuffer(array)` | Bọc mảng hiện có, không copy payload | Chia sẻ vùng nhớ với mảng gốc |
| `Unpooled.copiedBuffer(array)` | Copy dữ liệu thành buffer mới | Tạo thêm bản sao nhưng giảm aliasing |

Netty thường dùng `PooledByteBufAllocator` để tái sử dụng vùng nhớ, giúp giảm chi phí cấp phát liên tục. Nhưng pooling khiến lỗi **giữ reference sau release** khó phát hiện hơn: vùng nhớ có thể được dùng cho một thông điệp khác. Cả pooled heap và pooled direct buffer đều cần tuân thủ hợp đồng `refCnt()/retain()/release()` khi dùng trong Netty.

Không nên cấp phát rồi không release chỉ vì buffer là heap; ngược lại, không release trực tiếp buffer đã được chuyển ownership cho Netty khi gọi `writeAndFlush`.

## 7. Direct buffer không tự động đồng nghĩa nhanh hơn hoặc zero-copy

Direct memory có thể giảm chi phí chuyển dữ liệu trong một số đường I/O vì `ByteBuffer` direct hỗ trợ tương tác thuận lợi với native transport. Tuy nhiên, hiệu quả phụ thuộc vào toàn bộ pipeline:

~~~text
Application payload
      |
      +--- heap ByteBuf -------> codec / transport ---> socket
      |                            |                  /
      +--- direct ByteBuf ---------+-----------------+
                                   |
                           có thể phát sinh copy
                      TLS / charset / frame / NIO / OS
~~~

Một số tình huống:

- Nếu logic ứng dụng luôn gọi `getBytes(...)` để tạo `byte[]` trước khi giải mã, direct buffer vẫn có chi phí copy trong tầng nghiệp vụ.
- Nếu payload được gửi qua TLS, quá trình mã hóa và cấu trúc record TLS có thể yêu cầu các bước xử lý/copy bổ sung.
- Nếu direct buffer được tạo rồi giải phóng rất thường xuyên không pooling, chi phí cấp phát có thể lớn hơn lợi ích.
- Nếu thuật toán chủ yếu xử lý mảng Java và không dùng I/O trực tiếp, heap buffer có thể là lựa chọn hợp lý hơn.
- Nếu dùng pooled direct nhưng quên release, áp lực off-heap có thể tăng ngay cả khi Java heap còn nhiều chỗ.

**Không gọi direct buffer là “zero-copy từ ứng dụng ra NIC”.** Chỉ riêng `isDirect() == true` không chứng minh không có copy ở codec, SSL, transport hay kernel.

Cách quyết định phù hợp là **đo trên workload thực tế**: throughput, p95/p99 latency, CPU, allocation, heap GC, direct memory, số buffer đang giữ, thời gian EventLoop và kích thước pending writes.

## 8. Tích hợp với Java NIO ByteBuffer

Khi thư viện bên ngoài chấp nhận `java.nio.ByteBuffer`, có thể dùng API NIO view thay vì ép về `byte[]`:

~~~java
import io.netty.buffer.ByteBuf;
import java.nio.ByteBuffer;

// source là ByteBuf đang có ownership hợp lệ.
ByteBuffer nioView = source.nioBuffer(
        source.readerIndex(),
        source.readableBytes());

// Gọi API nhận ByteBuffer khi source còn sống.
// Không giữ nioView sau khi vùng nhớ nguồn đã release.
~~~

Điểm cần lưu ý:

- NIO view **có thể** chia sẻ storage với ByteBuf. Khi source bị release, không được giả định view còn truy cập được.
- `nioBuffer(...)` trên implementation phức tạp có thể phải tạo buffer/copy; không mặc định mọi trường hợp là zero-copy.
- `ByteBuffer.array()` cũng có giới hạn: buffer direct hoặc read-only có thể không cho truy cập mảng.
- `nioBuffers(...)` có thể cung cấp nhiều `ByteBuffer` khi dữ liệu là composite, phù hợp với một số API scatter/gather.
- Đừng biến NIO view thành đối tượng sống qua nhiều callback mà không xác định ownership và đồng bộ dữ liệu.

Nếu đích nhận dữ liệu phải giữ bản sao độc lập, `SafeByteBufText.copyReadable(source)` vẫn là lựa chọn minh bạch, dù có chi phí sao chép.

## 9. Composite, slice, duplicate và reference counting

Một buffer logic có thể được tạo từ nhiều phần không liên tục: `CompositeByteBuf` có thể ghép header và payload. Nó vẫn hỗ trợ `getByte`, `getBytes` và readable indexes, nhưng có thể **không có một mảng byte[] nền duy nhất**. Vì vậy, `isDirect() == false` không phải bằng chứng cho `hasArray() == true`.

Các view khác cũng ảnh hưởng ownership:

| API | Có chia sẻ storage? | Có tự giữ thêm reference? |
| --- | --- | --- |
| `slice(index,length)` | Có | Không |
| `readSlice(length)` | Có, đồng thời tiến reader index | Không |
| `retainedSlice(index,length)` | Có | Có |
| `duplicate()` | Có, các index độc lập | Không |
| `retainedDuplicate()` | Có, các index độc lập | Có |
| `copy()` | Không; tạo bản dữ liệu riêng | Bản copy có ownership riêng |

**Index độc lập không có nghĩa storage độc lập.** Nếu view A và view B cùng chia sẻ byte, ghi vào một view có thể thay đổi dữ liệu nhìn thấy ở view kia.

~~~text
Parent ByteBuf, refCnt = 1
       |
       +--- slice() ----------> cùng storage, không retain
       |
       +--- retainedSlice() --> cùng storage, tăng reference
       |
       +--- copy() -----------> storage độc lập

release parent:
  slice không retain có thể hết hiệu lực;
  retainedSlice còn hợp lệ nếu vẫn có reference;
  copy không phụ thuộc reference count của parent.
~~~

Một `SimpleChannelInboundHandler<ByteBuf>` mặc định tự release message sau `channelRead0()`. Nếu handler chuyển buffer vào một future hoặc callback chạy sau, hãy **copy dữ liệu** hoặc `retain` trước khi callback kết thúc, sau đó `release` đúng khi công việc hoàn tất. Nếu chỉ forward `ctx.fireChannelRead(msg)` thì ownership đi theo pipeline; không tự release cùng message tại chỗ.

## 10. Ví dụ server Netty: echo payload bất kể heap hay direct

Server TCP sau dùng frame **4 byte length big-endian + payload**, giới hạn payload 64 KiB. Handler không gọi `array()` nên hoạt động với buffer đến từ transport/decoder mà không phụ thuộc vào mảng nền.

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

public final class ByteBufEchoServer {
    private static final int LENGTH_BYTES = 4;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    private ByteBufEchoServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            Channel listening = new ServerBootstrap()
                    .group(bossGroup, workerGroup)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            configurePipeline(ch.pipeline());
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Chỉ chờ trên main thread.
                    .channel();

            System.out.println("ByteBuf echo on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    static void configurePipeline(ChannelPipeline p) {
        // Dữ liệu TCP có thể chia/gộp; decoder tích lũy đúng frame.
        p.addLast("frameIn", new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD_BYTES + LENGTH_BYTES,
                0, LENGTH_BYTES, 0, LENGTH_BYTES));

        // Outbound gọi từ EchoPayloadHandler đi ngược qua encoder.
        p.addLast("frameOut", new LengthFieldPrepender(LENGTH_BYTES));
        p.addLast("echo", new EchoPayloadHandler());
    }

    static final class EchoPayloadHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf payload) {
            // SimpleChannelInboundHandler sẽ auto-release payload.
            // Outbound cần một reference riêng sống đến lúc ghi xong.
            ctx.writeAndFlush(payload.retainedDuplicate())
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: log có kiểm soát và cleanup.
            ctx.close();
        }
    }
}
~~~

**Điểm cần giải thích:**

1. `LengthFieldBasedFrameDecoder` tách message theo giao thức; không giả định một lượt `channelRead()` bằng một message TCP.
2. `EchoPayloadHandler` chỉ dựa vào contract `ByteBuf`. Nó không phân nhánh theo `heap/direct` hoặc cố gọi `array()`.
3. `retainedDuplicate()` chia sẻ byte nhưng tăng reference count, để outbound vẫn sở hữu dữ liệu sau khi handler inbound auto-release buffer ban đầu.
4. `LengthFieldPrepender` thêm trường độ dài khi ghi. Vì outbound chạy từ handler ngược về head, encoder phải đứng **trước** handler theo thứ tự `addLast`.
5. `writeAndFlush` là bất đồng bộ và listener xử lý write failure mà không chặn `EventLoop`. Thành công I/O không đồng nghĩa peer đã xử lý nghiệp vụ.

Không sửa payload sau khi đã chuyển ownership cho outbound; `retainedDuplicate` **không** tạo copy độc lập. Khi dùng TLS, cần thêm `SslHandler` trước decoder inbound và bảo đảm pipeline outbound đi qua TLS. Khi peer đọc chậm, vẫn cần backpressure dù đã dùng pooled direct buffer.

## 11. Kiểm thử khả năng truy cập mảng cho heap và direct

Một test chỉ dùng `Unpooled.wrappedBuffer(byte[])` sẽ dễ bỏ sót lỗi trên direct buffer. Hãy test **heap**, **direct** và **slice có array offset khác 0**.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class SafeByteBufTextTest {

    @Test
    void docHeapVaDirectKhongThayReaderIndex() {
        ByteBuf heap = Unpooled.heapBuffer(16);
        ByteBuf direct = Unpooled.directBuffer(16);

        try {
            heap.writeByte('X');
            heap.writeBytes("PING".getBytes(StandardCharsets.UTF_8));
            heap.readByte();

            direct.writeByte('X');
            direct.writeBytes("PING".getBytes(StandardCharsets.UTF_8));
            direct.readByte();

            assertTrue(heap.hasArray());
            assertFalse(direct.hasArray());
            assertTrue(direct.isDirect());

            assertEquals("PING", SafeByteBufText.readableUtf8(heap));
            assertEquals("PING", SafeByteBufText.readableUtf8(direct));
            assertEquals(1, heap.readerIndex());
            assertEquals(1, direct.readerIndex());
        } finally {
            heap.release();
            direct.release();
        }
    }

    @Test
    void sliceLayDungArrayOffset() {
        ByteBuf parent = Unpooled.wrappedBuffer(
                "xxHELLOyy".getBytes(StandardCharsets.UTF_8));
        try {
            ByteBuf slice = parent.slice(2, 5);
            assertTrue(slice.hasArray());
            assertEquals("HELLO", SafeByteBufText.readableUtf8(slice));
            // slice() không retain: không release slice riêng.
        } finally {
            parent.release();
        }
    }
}
~~~

Lệnh `getBytes` của helper không làm tiến `readerIndex()`. `String` tạo ra có vòng đời riêng, nên test không giữ mảng `array()` hoặc NIO view sau khi buffer bị release. Trong test pooled allocator thật, cần kiểm tra memory leak và reference count khi các thao tác thất bại.

## 12. Kiểm thử pipeline bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra pipeline/framing mà không mở socket. Test truyền header và payload trong ba mảnh để chứng minh handler không cần mảng nền hay phụ thuộc ranh giới đọc TCP.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ByteBufEchoServerTest {

    @Test
    void echoDungKhiFrameDenTungManh() {
        EmbeddedChannel ch = new EmbeddedChannel();
        ByteBufEchoServer.configurePipeline(ch.pipeline());

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 4, 'P'}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {'I', 'N', 'G'}));

            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(4, response.readInt());
                assertEquals("PING",
                        response.toString(StandardCharsets.UTF_8));
            } finally {
                // readOutbound trao quyền sở hữu buffer cho test.
                response.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test kiểm tra framing, pipeline outbound và ownership; không chứng minh sự khác biệt hiệu năng direct/heap trên socket thật, TLS, backpressure hay khả năng chịu hàng nghìn kết nối. Cần integration/load test với NIO transport thật và allocator được cấu hình như production.

## 13. Bảo mật, quản lý bộ nhớ và backpressure

Khi xử lý buffer trực tiếp trong ứng dụng production, có thêm các rủi ro ngoài lỗi `array()`:

- **Giữ dữ liệu nhạy cảm trong pooled storage:** không suy ra `release()` đã xóa sạch nội dung. Hạn chế copy vô ích, không log payload nhạy cảm và áp dụng chính sách bảo vệ secret.
- **Rò direct memory:** buffer reference-counted có thể còn được giữ sau khi request/Channel đóng. Cần giải phóng ở mọi nhánh lỗi, nhất là khi retain để chạy callback bất đồng bộ.
- **Frame quá lớn:** luôn đặt giới hạn trong frame decoder; một client có thể gửi header báo payload khổng lồ nhằm ép hệ thống tích lũy dữ liệu.
- **Peer đọc chậm:** `WriteBufferWaterMark` và `Channel.isWritable()` cho biết khả năng tiếp nhận outbound; ứng dụng phải dừng/giảm producer, không chỉ cấp phát thêm direct buffer.
- **Không chặn EventLoop:** parse hoặc copy payload cực lớn, xử lý CPU nặng hay I/O đồng bộ trong handler sẽ làm chậm những Channel khác cùng EventLoop. Offload khi cần, nhưng copy/retain dữ liệu đúng ownership.
- **NIO view sau release:** không cho một thư viện bất đồng bộ giữ `ByteBuffer` đang chia sẻ storage với `ByteBuf` đã bị giải phóng.
- **ByteBuf leak detection:** tận dụng cơ chế leak detection và metric phù hợp trong môi trường kiểm thử/vận hành, đồng thời không coi lấy mẫu leak detector là bằng chứng mọi đường release đều đúng.

### Checklist trước khi tối ưu truy cập mảng nền

| Câu hỏi | Quyết định đúng |
| --- | --- |
| ByteBuf có `hasArray() == true` không? | Nếu không, dùng đường fallback hoặc NIO API |
| Đang đọc bao nhiêu byte? | Dùng `readableBytes()`, không dùng capacity |
| Bắt đầu tại byte nào trong mảng? | `arrayOffset() + readerIndex()` |
| Buffer là slice/composite? | Không suy luận offset hoặc single array |
| Callee có giữ mảng sau khi trả về không? | Nếu có, copy dữ liệu độc lập |
| Có async callback sau handler không? | Copy DTO/byte array hoặc retain/release đúng |
| Ai sở hữu buffer outbound? | Khi đã chuyển qua write, không release lại tùy tiện |
| Có giới hạn frame/in-flight và pending writes không? | Thiết kế trước khi tăng tải |
| Direct có thực sự tốt hơn heap trong workload này không? | Đo với dữ liệu thực và cả chi phí TLS/GC |

## 14. Tình huống thực tế: tích hợp decoder chỉ nhận byte[]

Một gateway Netty nhận dữ liệu từ 20.000 thiết bị. Giao thức nhị phân có length-prefix, các bản tin không đồng đều; module decode nội bộ chỉ cung cấp API `decode(byte[] bytes, int offset, int length)`. Trong test, dữ liệu thường là heap buffer, nhưng khi chạy thật allocator và transport có thể tạo direct buffer.

**Đường xử lý phù hợp:**

1. `LengthFieldBasedFrameDecoder` phân tách và giới hạn frame trước khi đưa cho handler.
2. Handler kiểm tra `hasArray()`. Nếu có và decoder **chỉ đọc đồng bộ**, có thể truyền mảng/offset/length của vùng readable.
3. Nếu không có mảng, hoặc decoder nhận dữ liệu để xử lý async, copy `readableBytes()` sang mảng mới. Không giữ borrowed array từ pooled buffer sau callback.
4. Business service trả DTO hoặc completion stage, không giữ raw `ByteBuf` qua vòng đời bất định.
5. Khi gửi response, dùng ByteBuf allocator/pipeline đúng ownership, và kiểm tra write future. Nếu peer nhận chậm, điều tiết producer theo `isWritable()`.
6. Theo dõi direct memory, heap/GC, EventLoop lag, request in-flight và leak metrics để xác định nút thắt thật. Không chọn heap/direct chỉ dựa vào giả định.

### Câu hỏi tự kiểm tra

1. **`isDirect()` và `hasArray()` có đồng nghĩa?** Không. Một API nói về loại storage, API kia nói về khả năng lấy mảng nền Java.
2. **`!isDirect()` có bảo đảm `hasArray()`?** Không; composite/wrapper có thể không có một mảng nền duy nhất.
3. **Làm thế nào lấy đúng readable bytes từ array?** `buf.array()` với offset `buf.arrayOffset() + buf.readerIndex()` và length `buf.readableBytes()`, sau khi kiểm tra `hasArray()`.
4. **Vì sao không lấy `buf.array().length` để gửi message?** Nó có thể bao gồm các byte ngoài payload và phần dữ liệu chưa được ghi.
5. **`getBytes(index,...)` có thay đổi `readerIndex()` không?** Không.
6. **`slice()` tạo copy dữ liệu riêng?** Không, thường chia sẻ storage và reference count; `copy()` mới tạo bản độc lập.
7. **`retainedDuplicate()` dùng trong echo để làm gì?** Giữ thêm reference cho outbound sau khi inbound được auto-release.
8. **Direct buffer có luôn giúp zero-copy?** Không; codec/TLS/OS và API tầng nghiệp vụ vẫn có thể copy.
9. **Có thể giữ mảng nền của pooled ByteBuf sau `release()`?** Không, vùng nhớ có thể được tái sử dụng.
10. **Vì sao cần test cả heap, direct và slice?** Để phát hiện giả định sai về array access, offset và readable region.

**Ghi nhớ:** `ByteBuf` là abstraction thống nhất cho heap/direct. **`hasArray()` mới là điều kiện để truy cập `byte[]` nền; `isDirect()` không thay thế được điều đó.** Hãy luôn dùng `arrayOffset() + readerIndex()` với `readableBytes()`, copy có chủ đích khi dữ liệu cần vòng đời độc lập, và tuân thủ `retain/release`, giới hạn frame cùng backpressure trong mọi handler Netty.
