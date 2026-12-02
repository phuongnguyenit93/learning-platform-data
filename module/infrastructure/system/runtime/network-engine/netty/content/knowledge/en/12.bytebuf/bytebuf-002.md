# capacity, maxCapacity, readerIndex và writerIndex

> **Chương: ByteBuf**  
> **Ngữ cảnh:** Module `RUNTIME_NETWORK_ENGINE_NETTY` hướng đến xây client/server bất đồng bộ với Netty, xử lý TCP/UDP, codec, pipeline và quản lý `ByteBuf` đúng cách. Bài này tập trung vào **dung lượng** và **hai chỉ số đọc/ghi** của `ByteBuf`, trước khi liên hệ với reference counting, backpressure, `EmbeddedChannel` và quy tắc không chặn `EventLoop`.

## 1. ByteBuf giải quyết vấn đề gì?

Mạng truyền **byte**, trong khi ứng dụng lại cần đọc số nguyên, chuỗi, length-prefix, message nhị phân, header hoặc payload theo giao thức riêng. Netty cung cấp `io.netty.buffer.ByteBuf` để quản lý bộ nhớ byte và thao tác đọc/ghi hiệu quả.

Khác với một mảng `byte[]` chỉ mang dữ liệu và chiều dài, `ByteBuf` mang theo **trạng thái vùng đệm**:

- **`capacity()`:** số byte mà vùng đệm hiện có thể chứa.
- **`maxCapacity()`:** giới hạn dung lượng tối đa mà loại buffer đó cho phép.
- **`readerIndex()`:** vị trí bắt đầu của phần dữ liệu **chưa được đọc**.
- **`writerIndex()`:** vị trí kết thúc của phần dữ liệu **đã được ghi hợp lệ**.
- Ngoài ra còn có reference count, allocator, loại heap/direct, khả năng mở rộng và những góc nhìn chia sẻ bộ nhớ (`slice`/`duplicate`).

Một frame TCP thường đến **thành nhiều mảnh** hoặc nhiều frame có thể đến cùng một lần đọc. Nếu không hiểu `readerIndex` và `writerIndex`, decoder dễ đọc quá sớm, bỏ qua byte chưa xử lý, giữ buffer quá lâu hoặc làm sai giao thức.

Mục tiêu của bài là có thể trả lời một cách chính xác: “Byte nào đã có dữ liệu? Byte nào đã đọc? Còn chỗ để ghi không? Khi nào cần tăng capacity, và khi nào không thể tăng nữa?”

## 2. Mô hình bốn con số: bất biến cốt lõi

Với `ByteBuf` có thể đọc/ghi thông thường, các giá trị luôn thỏa:

\[
0 \leq \text{readerIndex} \leq \text{writerIndex} \leq \text{capacity} \leq \text{maxCapacity}
\]

Đây là **bất biến cần nhớ nhất**.

Giả sử một buffer có:

~~~text
capacity     = 16
maxCapacity  = 64
readerIndex  =  5
writerIndex  = 11
~~~

Ta có sơ đồ:

~~~text
                 readerIndex=5         writerIndex=11  capacity=16
                       |                    |             |
                       v                    v             v
index:   0 1 2 3 4 | 5 6 7 8 9 10 | 11 12 13 14 15
         └─────────┘ └────────────┘ └────────────────┘
            (A)          (B)               (C)

(A) Byte đã đọc/được bỏ qua      : [0, 5)
(B) Byte còn đọc được             : [5, 11)
(C) Vùng trống hiện có thể ghi    : [11, 16)

Nếu được phép tăng capacity, dung lượng tối đa có thể đạt maxCapacity=64.
~~~

Các đoạn dùng **khoảng nửa mở** `[start, end)`: chứa `start` nhưng không chứa `end`. Vùng `[readerIndex, writerIndex)` chứa đúng `writerIndex - readerIndex` byte đọc được.

### 2.1. Công thức cần thuộc

| Đại lượng | Công thức / API | Ví dụ ở trên |
|---|---|---:|
| Tổng dung lượng hiện tại | `capacity()` | 16 |
| Dung lượng lớn nhất | `maxCapacity()` | 64 |
| Byte còn đọc được | `readableBytes() = writerIndex - readerIndex` | 6 |
| Byte trống còn ghi được **ngay** | `writableBytes() = capacity - writerIndex` | 5 |
| Số byte có thể ghi thêm nếu được mở rộng tối đa | `maxWritableBytes() = maxCapacity - writerIndex` | 53 |
| Vùng đã đọc/đã đi qua | `[0, readerIndex)` | 5 byte |
| Vùng đã ghi hợp lệ | `[0, writerIndex)` | 11 byte |

Công thức không có nghĩa `[0, readerIndex)` đã được xóa khỏi RAM: byte có thể còn nằm trong memory, nhưng **không còn thuộc vùng đọc tuần tự hợp lệ**.

### 2.2. capacity khác writerIndex

Một `ByteBuf` mới tạo với `capacity=16` thường có:

~~~text
readerIndex=0
writerIndex=0
readableBytes=0
writableBytes=16
~~~

Dù đã cấp phát chỗ cho 16 byte, **chưa có byte nào được ghi**. Vì thế không thể gọi `readInt()` ngay chỉ vì `capacity() >= 4`; phải kiểm tra `readableBytes() >= 4` hoặc `isReadable(4)`.

### 2.3. maxCapacity không đồng nghĩa capacity đã cấp phát

`maxCapacity()` là **giới hạn được phép**, không phải vùng nhớ đã thực sự cấp phát. Một buffer có `capacity=16`, `maxCapacity=1024` không nhất thiết chiếm ngay 1024 byte cho dữ liệu. Khi ghi thêm, allocator/implementation có thể mở rộng capacity dần; cách phân bổ thực tế phụ thuộc loại buffer.

Ngược lại, maxCapacity lớn không chứng minh ứng dụng có đủ heap/direct memory trong mọi tình huống. Việc mở rộng có thể thất bại vì thiếu tài nguyên hoặc giới hạn allocator.

## 3. Tạo ByteBuf với capacity và maxCapacity

### 3.1. Ví dụ dùng Unpooled

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class AllocateExample {
    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(8, 32);
        try {
            System.out.println("capacity=" + buf.capacity());       // 8
            System.out.println("maxCapacity=" + buf.maxCapacity()); // 32
            System.out.println("reader=" + buf.readerIndex());      // 0
            System.out.println("writer=" + buf.writerIndex());      // 0
        } finally {
            buf.release();
        }
    }
}
~~~

`Unpooled.buffer(8, 32)` minh họa một buffer có capacity ban đầu 8 và maxCapacity 32. `release()` kết thúc quyền sở hữu của code ví dụ. Khi sử dụng `ByteBuf` trong pipeline Netty, **không tự release tùy tiện** nếu message đã được chuyển tiếp hoặc đã bàn giao cho framework.

### 3.2. Tạo từ Channel allocator

Trong handler, thường dùng allocator của Channel:

~~~java
ByteBuf out = ctx.alloc().buffer(128, 4096);
try {
    // Tạo thông điệp hoặc ghi dữ liệu.
    out.writeInt(42);
    consumeLocally(out);
} finally {
    out.release(); // Chỉ đúng nếu consumeLocally KHÔNG nhận ownership.
}
~~~

`consumeLocally` là một hàm minh họa. Nếu thay bằng `ctx.writeAndFlush(out)`, **không được** release `out` trong `finally` như ví dụ này vì ownership của outbound message đã chuyển sang Netty. Phần quản lý reference count được làm rõ ở mục 11.

### 3.3. Không phải ByteBuf nào cũng có khả năng mở rộng

| Kiểu tạo / góc nhìn | Đặc điểm cần chú ý |
|---|---|
| `Unpooled.buffer(initial, max)` | Thường có khả năng mở rộng đến giới hạn cấu hình |
| `ctx.alloc().buffer(initial, max)` | Allocator chọn triển khai pooled/heap/direct phù hợp |
| `Unpooled.wrappedBuffer(byte[])` | Thường bọc vùng nhớ cố định; không nên giả định có thể tăng |
| `slice(...)` / `readSlice(...)` | Một góc nhìn lên vùng nhớ của buffer khác, capacity có giới hạn của slice |
| `duplicate()` | Góc nhìn cùng bộ nhớ nhưng có chỉ số riêng, vẫn chia sẻ dữ liệu bên dưới |
| Read-only view | Không thể ghi dù có giá trị capacity và writerIndex hợp lệ |

Do đó, hãy đọc hợp đồng của **loại buffer đang dùng**. Không viết logic phụ thuộc giả định “mọi ByteBuf đều có thể tăng `capacity` tới `maxCapacity`” nếu đang xử lý slice, wrapped buffer hoặc read-only view.

## 4. readerIndex và writerIndex thay đổi thế nào khi đọc/ghi?

Các phương thức `read*` và `write*` thường thao tác tuần tự tại chỉ số hiện tại:

~~~text
readXxx()   đọc từ readerIndex  → tăng readerIndex theo số byte đọc
writeXxx()  ghi tại writerIndex → tăng writerIndex theo số byte ghi
~~~

Ngược lại, `get*` và `set*` truy cập tại **offset chỉ định**, thường **không thay đổi** hai chỉ số.

### 4.1. Thao tác tuần tự

~~~java
ByteBuf buf = Unpooled.buffer(8, 16);
try {
    buf.writeByte(0x11);
    buf.writeShort(0x2233);
    buf.writeByte(0x44);

    // readerIndex=0, writerIndex=4, readableBytes=4
    int first = buf.readUnsignedByte();   // 0x11
    int next = buf.readUnsignedShort();   // 0x2233

    // readerIndex=3, writerIndex=4, readableBytes=1
    int last = buf.readUnsignedByte();    // 0x44
    // readerIndex=4, writerIndex=4, không còn dữ liệu để đọc.
} finally {
    buf.release();
}
~~~

Netty mặc định dùng big-endian cho những phương thức đọc/ghi số nguyên tiêu chuẩn; có biến thể `readIntLE()`/`writeIntLE()` hoặc view đổi byte order khi giao thức cần little-endian.

Một lần `readInt()` cần **ít nhất 4 readable bytes**, không đơn thuần có `capacity >= 4`.

### 4.2. Bảng ảnh hưởng của API đến hai chỉ số

| API | `readerIndex` | `writerIndex` | Ý nghĩa |
|---|---|---|---|
| `writeByte(v)` | Không đổi | +1 | Ghi một byte tại writer |
| `writeInt(v)` | Không đổi | +4 | Ghi bốn byte |
| `writeBytes(src)` | Không đổi | + số byte ghi | Ghi nhiều byte |
| `readByte()` | +1 | Không đổi | Tiêu thụ một byte |
| `readInt()` | +4 | Không đổi | Tiêu thụ bốn byte |
| `skipBytes(n)` | +n | Không đổi | Bỏ qua n byte đang đọc được |
| `getByte(i)` | Không đổi | Không đổi | Đọc tuyệt đối tại i |
| `setByte(i, v)` | Không đổi | Không đổi | Ghi tuyệt đối tại i |
| `getInt(i)` / `setInt(i,v)` | Không đổi | Không đổi | Đọc/ghi tại offset cố định |
| `clear()` | Đặt về 0 | Đặt về 0 | Reset chỉ số, **không xóa bộ nhớ** |
| `markReaderIndex()` | Không đổi | Không đổi | Ghi lại mốc reader |
| `resetReaderIndex()` | Về mốc đã mark | Không đổi | Quay lại khi parse thiếu dữ liệu |
| `discardReadBytes()` | Về 0 | Giảm bằng readerIndex cũ | Dồn vùng còn đọc được về đầu |

Lưu ý các thao tác đọc/ghi chỉ làm thay đổi chỉ số khi thành công; khi vượt giới hạn có thể ném `IndexOutOfBoundsException`.

### 4.3. getByte và setByte không làm dữ liệu “tự nhiên trở thành readable”

Ví dụ:

~~~java
ByteBuf buf = Unpooled.buffer(8, 16);
try {
    buf.setByte(0, 0x41);

    System.out.println(buf.writerIndex()); // 0
    System.out.println(buf.readableBytes()); // 0

    // byte ở offset 0 đã được set, nhưng vùng đọc tuần tự vẫn rỗng.
    buf.writerIndex(1); // Chỉ nên làm khi biết chắc byte [0,1) hợp lệ.
    System.out.println(buf.readUnsignedByte()); // 0x41
} finally {
    buf.release();
}
~~~

Ở đây `setByte` có thể viết vào vùng `[0, capacity)`, nhưng **không tự nâng `writerIndex`**. Nếu tự đặt `writerIndex` vượt những byte thực sự đã khởi tạo, ứng dụng có thể vô tình đọc/rò dữ liệu cũ. Trong phần lớn code xây message, nên dùng `writeByte`/`writeBytes` thay vì kết hợp `set...` và chỉnh chỉ số thủ công.

## 5. Biểu đồ trạng thái sau từng bước

Bắt đầu với:

~~~text
ByteBuf(capacity=8, maxCapacity=16)
readerIndex=0, writerIndex=0

0        7
|--------|   tất cả chưa ghi
 ^R,W
~~~

Sau khi `writeBytes(new byte[]{'N','e','t','t','y'})`:

~~~text
index:    0   1   2   3   4  |  5   6   7
value:    N   e   t   t   y  |  (vùng trống)
         └────── readable ──┘
readerIndex=0
writerIndex=5
capacity=8
readableBytes=5
writableBytes=3
~~~

Sau khi `readByte()` hai lần:

~~~text
index:   0   1  |  2   3   4  |  5   6   7
         N   e  |  t   t   y  |  (trống)
          đã đọc    còn đọc được
readerIndex=2
writerIndex=5
capacity=8
readableBytes=3
writableBytes=3
~~~

Sau đó `writeBytes(new byte[]{'4','2','!'})`:

~~~text
index:   0   1 |  2   3   4   5   6   7
         N   e |  t   t   y   4   2   !
readerIndex=2
writerIndex=8
capacity=8
writableBytes=0
~~~

**Điều rất quan trọng:** đọc đã tăng `readerIndex` nhưng **không hạ `writerIndex`** và không tự “thu hồi” phần đầu buffer. Khi `writerIndex=capacity`, writable hiện tại bằng 0 dù `readerIndex > 0`.

Giải pháp tùy ngữ cảnh: (a) mở rộng capacity nếu được phép, (b) dồn phần chưa đọc về đầu bằng `discardReadBytes()`, (c) tạo một buffer mới hay để codec của Netty quản lý cumulation.

## 6. Khi ghi vượt capacity: ensureWritable và maxCapacity

### 6.1. Phân biệt writableBytes với maxWritableBytes

Giả sử:

~~~text
capacity=8, maxCapacity=32, readerIndex=2, writerIndex=8
~~~

Ta có:

~~~text
readableBytes()     = 8 - 2 = 6
writableBytes()     = 8 - 8 = 0
maxWritableBytes()  = 32 - 8 = 24
~~~

Không còn chỗ ghi **ngay lập tức**, nhưng với buffer có thể mở rộng, Netty có thể tăng `capacity` để ghi thêm. Không nên đọc `writableBytes()==0` rồi kết luận buffer đã đạt maxCapacity.

### 6.2. ensureWritable(minWritableBytes)

~~~java
ByteBuf buf = Unpooled.buffer(4, 16);
try {
    buf.writeInt(0x01020304);

    // readerIndex=0, writerIndex=4, capacity=4, writableBytes=0
    buf.ensureWritable(4);

    // Nếu thành công, vùng trống ít nhất là 4 byte.
    // Netty có thể tăng capacity theo chiến lược allocator;
    // không nên giả định giá trị capacity mới chính xác là 8.
    buf.writeInt(0x05060708);

    // writerIndex=8, readableBytes=8
} finally {
    buf.release();
}
~~~

`ensureWritable(4)` đảm bảo đủ vùng ghi cho 4 byte nếu có thể, không **ghi 4 byte** và không tự thay đổi `writerIndex`. Nếu yêu cầu vượt `maxCapacity` hoặc không thể cấp phát/resize, thao tác có thể thất bại (ví dụ `IndexOutOfBoundsException`). Không giả định việc mở rộng luôn thành công.

### 6.3. Khi nào maxCapacity ngăn ghi?

~~~java
ByteBuf buf = Unpooled.buffer(4, 6);
try {
    buf.writeInt(100); // writerIndex=4
    buf.ensureWritable(2); // Có thể mở rộng đến mức >=6.

    // writerIndex vẫn = 4 sau ensureWritable(2).
    // Yêu cầu thêm 3 byte sẽ vượt maxCapacity 6:
    // buf.ensureWritable(3); // Sẽ thất bại.
} finally {
    buf.release();
}
~~~

Hai điều cần kiểm tra tách biệt:

- **Giới hạn logic:** `writerIndex + minWritableBytes <= maxCapacity`?
- **Khả năng thực tế:** implementation và memory allocator có mở rộng được không?

`maxCapacity` là giới hạn của **buffer đơn**, không phải quota bộ nhớ cho toàn bộ ứng dụng. Một server có 10.000 Channel mà mỗi Channel giữ buffer tối đa 1 MiB vẫn có nguy cơ áp lực bộ nhớ rất lớn.

### 6.4. capacity(newCapacity) và sự thay đổi bộ nhớ

Một số loại buffer hỗ trợ:

~~~java
buf.capacity(128);
~~~

Nếu cần thay đổi capacity trực tiếp, phải kiểm tra loại buffer và phạm vi `0 <= newCapacity <= maxCapacity`. Với việc **thu nhỏ** capacity, dữ liệu bị cắt ngoài giới hạn mới không thể giữ nguyên; các chỉ số cũng có thể được điều chỉnh để vẫn thỏa bất biến. Không tùy tiện shrink một buffer chứa frame còn chờ.

Với pooled/direct buffer, tăng capacity có thể kéo theo cấp phát hoặc di chuyển vùng nhớ. Khi cần giữ `slice`, `duplicate`, `ByteBuffer.nioBuffer()` hoặc reference nền, không giả định vùng nhớ ban đầu luôn còn hợp lệ sau resize hay release. Đọc hợp đồng của loại buffer và quản lý reference đúng.

## 7. mark/reset: đọc thử header khi TCP frame đến chưa đủ

TCP là **byte stream**, không bảo đảm mỗi lần `channelRead` có một frame đầy đủ. Một decoder có thể thấy 2/4 byte length-prefix và phải **đợi thêm dữ liệu**.

### 7.1. Sai: đọc header khi chưa đủ byte

~~~java
int length = in.readInt(); // Có thể ném IndexOutOfBoundsException.
~~~

Nếu `in.readableBytes() < 4`, không có đủ header. Ngay cả khi có đủ header nhưng chưa đủ payload, code phải giữ được trạng thái để xử lý lại khi thêm byte đến.

### 7.2. Đúng: kiểm tra rồi đánh dấu readerIndex

Ví dụ minh họa khái niệm:

~~~java
if (in.readableBytes() < 4) {
    return;
}

in.markReaderIndex();
int length = in.readInt();

if (length < 0 || length > MAX_FRAME_BYTES) {
    throw new CorruptedFrameException("Invalid length: " + length);
}

if (in.readableBytes() < length) {
    // Payload còn thiếu, trả reader về trước header.
    in.resetReaderIndex();
    return;
}

// Ở đây frame đủ bytes; có thể tiêu thụ payload.
ByteBuf payload = in.readRetainedSlice(length);
out.add(payload); // Chuyển ownership cho decoder pipeline.
~~~

`MAX_FRAME_BYTES` và `out` là biến của một decoder, không phải API Netty có sẵn. Đoạn code phải nằm trong decoder có **cơ chế tích lũy bytes** nếu muốn chờ frame đến từ nhiều lần TCP read. **Chỉ resetReaderIndex trên một buffer nhận qua `ChannelInboundHandlerAdapter` không có nghĩa Netty sẽ tự giữ buffer đó**; cần một component như `ByteToMessageDecoder` để quản lý cumulation và ownership.

### 7.3. Ví dụ ByteToMessageDecoder tối giản

Sử dụng Netty 4.1.x, Java 11+:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class LengthPrefixFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = 4;
    private static final int MAX_PAYLOAD_BYTES = 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) throws Exception {

        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        in.markReaderIndex();
        int length = in.readInt();

        if (length < 0 || length > MAX_PAYLOAD_BYTES) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + length
            );
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex();
            return;
        }

        // readRetainedSlice tăng ref count để payload sống được
        // sau khi decoder xử lý/release cumulation.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

**Diễn tiến:** đọc đủ 4 byte header → kiểm tra chiều dài → nếu payload chưa đủ thì reset về trước header → khi payload đủ thì tạo retained slice làm một frame và chuyển vào pipeline.

Một số lưu ý:

- `ByteToMessageDecoder` quản lý buffer tích lũy (cumulation) giữa nhiều lần `channelRead`; tạo **decoder instance riêng cho từng Channel**, không tùy tiện đánh dấu `@Sharable`.
- Không trả frame có `length` chưa được kiểm tra vì có thể gây cấp phát vô hạn hoặc lỗi giao thức.
- `readRetainedSlice(length)` chuyển ra một `ByteBuf` có ownership riêng, chia sẻ vùng nhớ nền; downstream phải xử lý/release theo hợp đồng.
- Nếu không cần tự viết, `LengthFieldBasedFrameDecoder` đã giải quyết nhiều trường hợp length-prefix tiêu chuẩn và cung cấp các tùy chọn length field/offset/strip.
- Không chặn `EventLoop` bằng `sleep`, polling hoặc đọc socket đồng bộ để “chờ đủ header”; hãy **return** và để Netty gọi lại khi thêm dữ liệu.

### 7.4. Phân biệt frame length và capacity

Một client gửi length-prefix là 16 MiB không có nghĩa server phải tự tạo `ByteBuf(capacity=16MiB)`. Đầu tiên phải áp **giới hạn giao thức**, giới hạn số connection và ngân sách bộ nhớ. `maxCapacity` của một buffer không thay thế `MAX_PAYLOAD_BYTES` trong decoder.

## 8. clear, setIndex và các API thay đổi chỉ số trực tiếp

### 8.1. clear() là reset logic, không phải zero memory

~~~java
ByteBuf buf = Unpooled.buffer(8, 16);
try {
    buf.writeBytes(new byte[] {1, 2, 3});

    buf.clear();

    // readerIndex=0, writerIndex=0
    // capacity vẫn là 8; maxCapacity vẫn là 16.
    // Dữ liệu cũ KHÔNG được bảo đảm xóa khỏi vùng nhớ.
} finally {
    buf.release();
}
~~~

`clear()` không gọi `release()` và không cấp phát buffer mới. Nó chỉ đặt readerIndex/writerIndex về 0 và thường còn giữ vùng nhớ hiện tại.

**Bảo mật:** không dùng `clear()` như cơ chế xóa mật khẩu, token, khóa mã hóa khỏi RAM. Khi cần xóa dữ liệu nhạy cảm, phải có chính sách xử lý bộ nhớ phù hợp; dù có ghi đè nội dung, vẫn phải xem xét những bản sao và vùng nhớ do TLS/codec/OS tạo.

### 8.2. Chỉnh chỉ số thủ công rất dễ tạo lỗi

ByteBuf cho phép:

~~~java
buf.readerIndex(newReaderIndex);
buf.writerIndex(newWriterIndex);
buf.setIndex(newReaderIndex, newWriterIndex);
~~~

Các lời gọi phải tuân thủ `0 <= readerIndex <= writerIndex <= capacity`. Ví dụ:

- Đặt `readerIndex` vượt `writerIndex` là không hợp lệ.
- Đặt `writerIndex` vượt `capacity` là không hợp lệ.
- Tăng `writerIndex` sau `setByte(...)` chỉ đúng nếu tất cả byte được đánh dấu readable đã thực sự được khởi tạo.
- Giảm `writerIndex` có thể khiến một phần dữ liệu đã ghi không còn thuộc vùng readable, dù bytes vật lý còn trong memory.

Trong code thông thường nên ưu tiên `read*`/`write*` và chỉ chỉnh chỉ số trực tiếp khi thật sự hiểu framing protocol.

### 8.3. markReaderIndex và resetReaderIndex

~~~java
ByteBuf buf = Unpooled.wrappedBuffer(new byte[] {0x01, 0x02, 0x03});
try {
    buf.markReaderIndex(); // readerIndex=0
    int a = buf.readUnsignedByte(); // readerIndex=1
    int b = buf.readUnsignedByte(); // readerIndex=2

    // Parse thử không hợp lệ; đọc lại từ đầu.
    buf.resetReaderIndex(); // readerIndex=0
} finally {
    buf.release();
}
~~~

`markWriterIndex()`/`resetWriterIndex()` tồn tại cho đường ghi thử. Cần thận trọng khi dùng resetWriterIndex sau khi đã ghi hoặc sau khi phát sinh view chia sẻ, vì những byte cũ vẫn có thể nằm trong vùng nhớ và các chỉ số logic bị thay đổi.

## 9. discardReadBytes và cách tái sử dụng không gian đầu buffer

Trở lại ví dụ:

~~~text
capacity=8, readerIndex=2, writerIndex=8
readableBytes=6, writableBytes=0
~~~

Có **2 byte đã đọc** ở đầu buffer nhưng writerIndex đang ở cuối. `discardReadBytes()` có thể dồn phần chưa đọc từ `[2,8)` về `[0,6)`:

~~~text
TRƯỚC:
index: [0 1] [2 3 4 5 6 7]
         cũ     6 byte chưa đọc
readerIndex=2, writerIndex=8, capacity=8

SAU discardReadBytes():
index: [0 1 2 3 4 5] [6 7]
        6 byte còn đọc     trống
readerIndex=0, writerIndex=6, capacity=8
~~~

`capacity` không thay đổi; `writableBytes` tăng từ 0 lên 2.

### 9.1. Ví dụ

~~~java
ByteBuf buf = Unpooled.buffer(8, 16);
try {
    buf.writeBytes(new byte[] {10, 20, 30, 40, 50});
    buf.skipBytes(2);

    // readerIndex=2, writerIndex=5, readable=3
    buf.discardReadBytes();

    // readerIndex=0, writerIndex=3
    // readable: [30, 40, 50]
    // writableBytes=8-3=5
} finally {
    buf.release();
}
~~~

### 9.2. Không nên discardReadBytes ở mọi lần đọc

Dồn dữ liệu có thể phải **copy/move byte**, tạo chi phí CPU. Với nhiều frame nhỏ, liên tục compact từng chút có thể làm throughput tệ hơn. Đồng thời, nếu có `slice` hoặc view khác đang tham chiếu vùng nhớ chia sẻ, việc di chuyển byte có thể thay đổi nội dung nhìn từ view đó.

Trong thực tế, `ByteToMessageDecoder` và các codec Netty đã có cơ chế quản lý cumulation/discard, không nên tự viết vòng compact thiếu cân nhắc cho mỗi lần `channelRead`. Phân biệt **giải phóng memory** bằng reference counting và **thu hồi chỗ ghi trong buffer** bằng compaction; đó là hai việc khác nhau.

## 10. slice, duplicate, copy và vòng đời các chỉ số

Một `ByteBuf` có thể tạo nhiều view:

| API | Dữ liệu nền | Chỉ số trên view | Tác động đến ownership |
|---|---|---|---|
| `slice(index, length)` | Chia sẻ bytes nền | Chỉ số tương đối theo vùng slice | Không tự tăng reference count |
| `readSlice(length)` | Chia sẻ bytes nền | Tiêu thụ length byte của reader bên nguồn | Không tự tăng reference count |
| `retainedSlice(index, length)` | Chia sẻ bytes nền | View riêng | Tăng reference count để sống độc lập về vòng đời |
| `readRetainedSlice(length)` | Chia sẻ bytes nền | Nguồn tăng readerIndex | Tăng reference count |
| `duplicate()` | Chia sẻ bytes nền | Chỉ số riêng | Không tự tăng reference count |
| `retainedDuplicate()` | Chia sẻ bytes nền | Chỉ số riêng | Tăng reference count |
| `copy(...)` | Sao chép bytes | Buffer mới có bộ nhớ riêng | Quyền sở hữu/release riêng |

**Hai ý riêng biệt:** view có thể có **readerIndex/writerIndex riêng**, nhưng vẫn **chia sẻ dữ liệu vật lý**; thay đổi một byte của vùng nền có thể ảnh hưởng mọi view nhìn vào vùng đó. Ngược lại, điều chỉnh chỉ số của view không nhất thiết làm thay đổi chỉ số trên buffer gốc.

### 10.1. Ví dụ retainedSlice

~~~java
ByteBuf original = Unpooled.buffer(8, 16);
original.writeBytes(new byte[] {11, 22, 33, 44});

ByteBuf frame = original.retainedSlice(1, 2);
try {
    // frame đại diện hai byte: [22, 33]
    System.out.println(frame.readUnsignedByte()); // 22
    System.out.println(frame.readUnsignedByte()); // 33
} finally {
    frame.release();     // Bỏ reference do retainedSlice tăng.
    original.release();  // Bỏ reference gốc.
}
~~~

Đừng gọi `original.release()` rồi tiếp tục dùng một `slice()` không retained: view không có ownership độc lập và có thể trở thành reference không hợp lệ. Nếu ứng dụng cần giữ một vùng payload sau callback của decoder, `readRetainedSlice` hoặc copy với ownership rõ ràng là lựa chọn thường gặp.

### 10.2. Slice có capacity riêng

Một slice độ dài 2 thường có `capacity=2` cho view đó dù buffer nền có capacity lớn hơn. `readerIndex`/`writerIndex` của slice nói về phạm vi **tương đối từ 0 đến 2**, không phải offset tuyệt đối trong buffer gốc. Đừng dùng chỉ số của view để truy cập nhầm buffer gốc.

## 11. Reference counting, ownership và bảo vệ bộ nhớ

`capacity` và hai chỉ số mô tả **không gian đọc/ghi**, nhưng **không mô tả ai sở hữu buffer và khi nào vùng nhớ được giải phóng**. Netty `ByteBuf` thường triển khai reference counting.

### 11.1. Bàn giao inbound/outbound

- Trong `SimpleChannelInboundHandler<ByteBuf>`, thông điệp inbound thường được **auto-release** sau `channelRead0` (mặc định). Nếu muốn dùng ngoài callback, cần `retain()` hoặc copy và release tương ứng.
- Trong `ChannelInboundHandlerAdapter.channelRead`, nếu handler tiêu thụ buffer và không forward thì phải `release()` theo hợp đồng. Nếu forward bằng `ctx.fireChannelRead(msg)`, không release ngay trên nhánh đã chuyển ownership.
- Khi gọi `ctx.writeAndFlush(buf)`, quyền xử lý outbound message chuyển vào pipeline/transport; không release ngay sau lời gọi.
- Khi tự giữ queue chứa buffer, ứng dụng phải thu hồi các buffer **vẫn thuộc quyền sở hữu của mình** khi đóng Channel, timeout hoặc hủy request.

### 11.2. Lỗi dễ mắc

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf payload = msg.readSlice(4);

    // Sai nếu gửi payload sang worker thread rồi callback kết thúc:
    // readSlice không retain và SimpleChannelInboundHandler auto-release msg.
    backgroundExecutor.execute(() -> process(payload));
}
~~~

Nếu cần offload:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    if (msg.readableBytes() < 4) {
        return;
    }

    ByteBuf payload = msg.readRetainedSlice(4);
    try {
        backgroundExecutor.execute(() -> {
            try {
                process(payload); // Không truy cập sau khi release.
            } finally {
                payload.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        payload.release();
        ctx.close(); // Hoặc xử lý quá tải theo giao thức.
    }
}
~~~

`backgroundExecutor` và `process` do ứng dụng cung cấp; cần import `RejectedExecutionException`. Đây là ví dụ về ownership. Với một tác vụ dài, có thể tốt hơn là copy dữ liệu sang dạng bất biến rồi release ByteBuf sớm để tránh giữ pooled/direct memory lâu. Không gửi công việc blocking trực tiếp vào I/O EventLoop.

### 11.3. clear không thay release

`clear()` đặt chỉ số về 0 nhưng **không** giải phóng bộ nhớ; `release()` tác động vòng đời reference count nhưng **không** phải thao tác đổi `readerIndex`. Đừng dùng một hàm thay cho hàm còn lại.

## 12. Dùng bốn con số để thiết kế decoder TCP đúng

Một lỗi hay gặp:

~~~java
if (buffer.capacity() >= HEADER_SIZE) {
    int length = buffer.readInt();
}
~~~

Đoạn này sai vì buffer có thể được cấp phát 8 KiB nhưng mới nhận 2 byte. Điều kiện đúng phải dựa trên **readable bytes**:

~~~java
if (buffer.readableBytes() >= HEADER_SIZE) {
    int length = buffer.readInt();
}
~~~

### 12.1. Thiết kế phòng thủ

Một decoder tốt cần:

1. Xác minh đủ byte header: `readableBytes() >= HEADER_SIZE`.
2. Parse chiều dài theo đúng byte order/encoding và có giới hạn.
3. Không tiêu thụ header vĩnh viễn nếu payload chưa đủ: dùng mark/reset hoặc state machine.
4. Không phân bổ lớn chỉ vì trường length do client cung cấp.
5. Trả frame có ownership đúng để handler sau dùng an toàn.
6. Giới hạn số buffer/frame/tác vụ đang chờ trên **mỗi Channel** và toàn server.
7. Xử lý EOF, frame quá dài, timeout, client gửi nửa header rồi đứng yên.
8. Giữ xử lý decode ngắn, không làm blocking I/O trên EventLoop.

### 12.2. Quản lý state theo Channel

`ByteToMessageDecoder` thường có state tích lũy riêng và không phải handler để chia sẻ tùy tiện qua mọi Channel. Mỗi client TCP có thể gửi fragment khác nhau; nếu dùng chung một buffer tích lũy giữa nhiều client, frame có thể bị trộn dữ liệu.

Khi `channelInactive`, các buffer do application giữ cho phiên phải được release/cancel theo hợp đồng. Việc một Channel đóng không tự đảm bảo những buffer được giữ trong pool/queue riêng của application được dọn đúng.

### 12.3. UDP khác TCP

UDP nhận **datagram**, nghĩa là ranh giới message của transport được giữ ở mức datagram. Nhưng payload của mỗi datagram vẫn có `ByteBuf` với reader/writer indexes. Không vì đã nhận datagram mà đọc `readInt()` khi payload có ít hơn 4 byte. Cũng cần kiểm tra kích thước, xác thực datagram, rủi ro mất/đảo thứ tự và giới hạn bộ nhớ.

## 13. Code Java hoàn chỉnh để quan sát biến đổi chỉ số

Dưới đây là chương trình độc lập sử dụng Netty 4.1.x, Java 11+. Không cần mở TCP socket.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class ByteBufIndexWalkthrough {
    private static void show(String stage, ByteBuf b) {
        System.out.printf(
            "%-19s capacity=%2d max=%2d reader=%2d writer=%2d"
                + " readable=%2d writable=%2d%n",
            stage,
            b.capacity(),
            b.maxCapacity(),
            b.readerIndex(),
            b.writerIndex(),
            b.readableBytes(),
            b.writableBytes()
        );
    }

    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(4, 16);

        try {
            show("new", buf);

            buf.writeInt(0x01020304);
            show("writeInt", buf);
            // capacity=4, reader=0, writer=4

            int peek = buf.getUnsignedByte(0);
            if (peek != 1 || buf.readerIndex() != 0) {
                throw new AssertionError("get changed indexes");
            }

            buf.markReaderIndex();
            int first = buf.readUnsignedByte();
            show("read one", buf);
            // reader=1, writer=4

            buf.resetReaderIndex();
            show("reset reader", buf);
            // reader=0, writer=4

            buf.ensureWritable(4);
            show("ensure 4", buf);
            // writer không tăng khi chỉ đảm bảo vùng ghi.

            buf.writeInt(0x05060708);
            show("second int", buf);
            // reader=0, writer=8; capacity >=8

            buf.skipBytes(3);
            show("skip 3", buf);
            // reader=3, writer=8, readable=5

            buf.discardReadBytes();
            show("discard read", buf);
            // reader=0, writer=5, readable=5

            buf.clear();
            show("clear", buf);
            // reader=0, writer=0; không zero memory.

            if (first != 1) {
                throw new AssertionError("Unexpected value");
            }
        } finally {
            buf.release();
        }
    }
}
~~~

Điều cần quan sát:

- `getUnsignedByte(0)` không làm `readerIndex` thay đổi.
- `writeInt` tăng writerIndex 4, còn `readUnsignedByte` tăng readerIndex 1.
- `resetReaderIndex` trả reader về mốc đã mark.
- `ensureWritable(4)` có thể mở rộng capacity nhưng không tăng writerIndex.
- `skipBytes(3)` giảm lượng readable mà không xóa byte.
- `discardReadBytes` đưa vùng còn đọc được về đầu, làm readerIndex=0.
- `clear` đặt readerIndex=writerIndex=0, **không** zero dữ liệu hay release vùng nhớ.

Giá trị `capacity` sau `ensureWritable` phụ thuộc implementation; **không** viết test khẳng định capacity phải đúng một số cố định, miễn đáp ứng điều kiện API và không vượt maxCapacity.

## 14. Kiểm thử index và framing với EmbeddedChannel

`EmbeddedChannel` chạy pipeline trong môi trường kiểm thử mà không mở socket thật. Nó phù hợp để thử decoder nhận dữ liệu theo nhiều mảnh và kiểm tra ownership của `ByteBuf`.

### 14.1. Test các chỉ số và công thức

Ví dụ JUnit 5:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class ByteBufIndexTest {
    @Test
    void readerWriterIndexesAndCapacityFollowInvariant() {
        ByteBuf b = Unpooled.buffer(8, 16);

        try {
            assertEquals(0, b.readerIndex());
            assertEquals(0, b.writerIndex());
            assertEquals(8, b.capacity());
            assertEquals(16, b.maxCapacity());

            b.writeBytes(new byte[] {10, 20, 30, 40, 50});
            assertEquals(5, b.writerIndex());
            assertEquals(5, b.readableBytes());
            assertEquals(3, b.writableBytes());

            assertEquals(10, b.getUnsignedByte(0));
            assertEquals(0, b.readerIndex());

            assertEquals(10, b.readUnsignedByte());
            assertEquals(1, b.readerIndex());
            assertEquals(4, b.readableBytes());

            b.discardReadBytes();
            assertEquals(0, b.readerIndex());
            assertEquals(4, b.writerIndex());
            assertEquals(20, b.readUnsignedByte());

            b.clear();
            assertEquals(0, b.readerIndex());
            assertEquals(0, b.writerIndex());
        } finally {
            b.release();
        }
    }

    @Test
    void cannotGrowPastMaxCapacity() {
        ByteBuf b = Unpooled.buffer(4, 6);

        try {
            b.writeInt(123);
            b.ensureWritable(2);
            assertTrue(b.capacity() >= 6);
            assertTrue(b.capacity() <= b.maxCapacity());
            assertEquals(4, b.writerIndex());

            assertThrows(
                IndexOutOfBoundsException.class,
                () -> b.ensureWritable(3)
            );
        } finally {
            b.release();
        }
    }
}
~~~

Test không phụ thuộc chiến lược làm tròn capacity của allocator. Nó chỉ xác minh capacity đáp ứng yêu cầu, không vượt maxCapacity, chỉ số ghi không tự tăng và yêu cầu quá giới hạn bị từ chối.

### 14.2. Test TCP length-prefix đến theo nhiều mảnh

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class FragmentedFrameTest {
    @Test
    void waitsForCompleteHeaderAndPayload() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new LengthPrefixFrameDecoder());

        try {
            // Mảnh 1: 3 byte đầu của length-prefix.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0, 0})
            ));

            // Mảnh 2: byte thứ tư (length=3) + payload "abc".
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {3, 97, 98, 99})
            ));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(0, frame.readerIndex());
                assertEquals(3, frame.readableBytes());
                assertEquals(
                    "abc", frame.toString(StandardCharsets.UTF_8)
                );
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test giả định `LengthPrefixFrameDecoder` từ mục 7 đã có trong test classpath. Khi mảnh đầu chỉ có 3 byte header, decoder phải **return** mà không tạo frame; khi đủ header + payload, nó tạo đúng frame 3 byte.

`EmbeddedChannel.writeInbound(...)` chuyển ownership của buffer đầu vào cho pipeline. `readInbound()` trả `ByteBuf` cho code kiểm thử, nên test phải `release()` nó sau khi kiểm tra. `finishAndReleaseAll()` dọn những message còn nằm trong queue của EmbeddedChannel.

### 14.3. Những trường hợp cần thử thêm

- Header đã đủ nhưng payload còn thiếu: decoder phải reset readerIndex và đợi thêm dữ liệu.
- Hai frame nằm liên tiếp trong một inbound buffer: decoder phải tách được hai message.
- Length âm, length vượt max, frame EOF giữa chừng: từ chối hoặc đóng theo chính sách, không cấp phát bừa.
- Buffer có `capacity` lớn nhưng `writerIndex` nhỏ: đọc dựa trên readableBytes, không dựa vào capacity.
- Buffer đạt maxCapacity: không giả định `ensureWritable` chắc chắn thành công.
- View `readSlice`/`readRetainedSlice` và reference counting: giải phóng đúng một lần.
- Inbound handler offload async: buffer không bị dùng sau release và không giữ memory vô thời hạn.

Unit test `EmbeddedChannel` không chứng minh TCP accept, network fragmentation thực trên kernel, TLS handshake hay backpressure production. Những yêu cầu đó cần integration test có socket thật.

## 15. Hiệu năng, backpressure và cấu hình bộ nhớ

### 15.1. maxCapacity có phải giới hạn bộ nhớ tổng không?

Không. Một maxCapacity=1 MiB chỉ giới hạn **một buffer** thuộc loại hỗ trợ giới hạn đó. Một Channel còn có thể có nhiều buffer inbound/outbound, queue ứng dụng, TLS buffers, codec cumulation, allocator pooled chunks và request đang chờ. Do đó:

~~~text
Memory budget của server
  ≠ maxCapacity của một ByteBuf

Memory budget của server
  = nhiều ByteBuf đang sống
    + queue đang giữ message
    + TLS/codec state
    + heap/direct pool, object khác
~~~

Cần giới hạn số client, kích thước frame, số message pending, outbound bytes và thời gian chờ.

### 15.2. Khi nào nên mở rộng capacity, khi nào nên flush hoặc backpressure?

- **Với buffer local đang xây một frame nhỏ:** `ensureWritable(n)` có thể phù hợp nếu maxCapacity cho phép.
- **Với inbound TCP decoder:** thường nên dựa vào `ByteToMessageDecoder`, giới hạn frame và timeout; không tự mở rộng tới độ dài client khai báo mà chưa xác thực.
- **Với outbound queue:** tăng capacity của một buffer **không sửa** tình trạng client đọc chậm. Cần `Channel.isWritable()`, `channelWritabilityChanged()`, `WRITE_BUFFER_WATER_MARK` và hạn mức producer.
- **Với xử lý ngoài luồng:** không để pooled ByteBuf sống quá lâu chỉ vì task trong queue chờ; copy nhỏ sang dữ liệu ứng dụng hoặc thiết kế ownership/rate limit rõ.

### 15.3. Chặn EventLoop không giúp đủ bytes đến nhanh hơn

Sai:

~~~java
while (in.readableBytes() < expectedLength) {
    Thread.sleep(1);
}
~~~

Code này nằm trong decoder/handler có thể **chặn chính EventLoop** cần đọc thêm dữ liệu từ socket, làm nhiều Channel cùng loop đình trệ. Đúng là kiểm tra readable, trả về và cho Netty nhận dữ liệu mới, hoặc dùng codec có sẵn.

## 16. Lỗi thường gặp và hướng sửa

| Triệu chứng | Hiểu sai thường gặp | Cách xử lý |
|---|---|---|
| `IndexOutOfBoundsException` khi `readInt` | Kiểm tra `capacity >= 4` thay vì `readableBytes >= 4` | Dựa trên readable, đợi thêm bytes |
| Có capacity lớn nhưng không đọc được byte nào | Mới cấp phát, `writerIndex=0` | Ghi dữ liệu trước, không tăng writer tùy tiện |
| `writableBytes=0` dù đã đọc nhiều byte | Reader đã tăng nhưng writer vẫn ở cuối | Có thể compact hoặc mở rộng theo policy |
| `ensureWritable` thất bại | `maxCapacity` thấp hoặc buffer fixed-size/không resize được | Giới hạn frame, chọn allocator/type đúng |
| Dữ liệu cũ lộ sau `clear()` | Nghĩ clear sẽ zero memory | Phân biệt reset chỉ số với xóa vùng nhớ |
| Frame bị parse sai khi TCP chia mảnh | Đọc header/payload trước khi đủ | `ByteToMessageDecoder`, mark/reset |
| `setByte` rồi `readByte` báo không đủ dữ liệu | `setByte` không tăng writerIndex | Dùng `writeByte` hoặc đặt writer đúng sau khi khởi tạo |
| Lỗi khi `readSlice` sống qua callback | View không retained bị release cùng nguồn | `readRetainedSlice`/copy và release đúng |
| `IllegalReferenceCountException` | Dùng buffer sau release hoặc release hai lần | Xác định ownership, retain/release |
| Direct memory tăng liên tục | Buffer giữ trong queue/decoder không có giới hạn | Quota, timeout, metrics, cleanup |
| Mỗi lần đọc đều `discardReadBytes` làm chậm | Di chuyển bytes quá thường xuyên | Để codec quản lý cumulation/compaction |
| Dùng một decoder chung cho nhiều client | Trộn state và buffer giữa Channel | Tạo decoder per-Channel |
| `writerIndex` tự chỉnh vượt capacity | Phá bất biến | Dùng API write hoặc kiểm tra index trước |
| Frame quá lớn làm OOM | Tin trực tiếp length-prefix của client | Validate max frame size và tổng memory budget |

## 17. Bài tập vận dụng

### Bài tập 1 — Tính các vùng

Cho `capacity=24`, `maxCapacity=64`, `readerIndex=7`, `writerIndex=19`. Tính `readableBytes`, `writableBytes`, `maxWritableBytes` và số byte trong vùng đã đọc. Vẽ sơ đồ `[0,readerIndex)`, `[readerIndex,writerIndex)`, `[writerIndex,capacity)`.

### Bài tập 2 — Truy vết thao tác

Bắt đầu với `Unpooled.buffer(8,16)`, thực hiện:

~~~java
buf.writeInt(100);
buf.writeShort(200);
buf.readByte();
buf.markReaderIndex();
buf.readShort();
buf.resetReaderIndex();
buf.clear();
~~~

Ghi `readerIndex`, `writerIndex`, `readableBytes` sau mỗi bước; xác định thao tác nào thay đổi capacity (nếu có).

### Bài tập 3 — Phân biệt get/set và read/write

Một developer dùng `setInt(0, 42)` trên buffer mới và sau đó `readInt()` báo không đủ dữ liệu. Giải thích vì sao và viết hai cách sửa: `writeInt(42)` hoặc dùng `setInt` rồi chỉ nâng writerIndex sau khi biết chắc vùng byte hợp lệ.

### Bài tập 4 — Giới hạn capacity

Với `Unpooled.buffer(4,12)`, thực hiện hai lần `writeInt` rồi `ensureWritable(4)`. Khi nào thành công? Tại sao không thể tiếp tục bảo đảm thêm 5 byte nếu writerIndex đang là 8 và maxCapacity=12? Phân biệt `writableBytes` và `maxWritableBytes` trước/sau mở rộng.

### Bài tập 5 — Framing từ nhiều TCP reads

Một frame có header chiều dài 4 byte và payload 6 byte đến thành ba lần: 2 byte header, 2 byte header + 2 byte payload, rồi 4 byte payload. Hãy mô tả readerIndex của `ByteToMessageDecoder` sau mỗi lần, mốc mark/reset, và khi nào có thể xuất một frame an toàn. Không dùng vòng lặp chặn EventLoop.

### Bài tập 6 — Compact hay expand?

Buffer có `capacity=16`, `maxCapacity=32`, `readerIndex=12`, `writerIndex=16`. Muốn thêm 8 byte, so sánh:

1. `discardReadBytes()` rồi ghi;
2. `ensureWritable(8)` rồi ghi.

Phân tích lượng dữ liệu còn đọc được, chi phí copy, ảnh hưởng tới những slice đang trỏ vào vùng nhớ và trade-off hiệu năng/bộ nhớ.

### Bài tập 7 — Ownership

Một handler dùng `msg.readSlice(100)` và đưa slice sang worker pool. Sau khi callback kết thúc, `SimpleChannelInboundHandler<ByteBuf>` release `msg`. Giải thích rủi ro; sửa bằng `readRetainedSlice` hoặc copy, và ghi rõ đường release ở success/error/rejected/cancelled.

### Bài tập 8 — Viết EmbeddedChannel tests

Bổ sung các test:

- Header đầy đủ nhưng payload thiếu, kiểm tra decoder giữ bytes đúng;
- Hai frames liên tục được emit riêng;
- Length vượt giới hạn bị reject;
- Trường hợp `clear` chỉ reset chỉ số;
- `discardReadBytes` bảo toàn nội dung chưa đọc;
- `readRetainedSlice` không bị truy cập sau khi release.

## 18. Checklist tự đánh giá

- [ ] Thuộc bất biến `0 <= readerIndex <= writerIndex <= capacity <= maxCapacity`.
- [ ] Biết `readableBytes = writerIndex - readerIndex` và `writableBytes = capacity - writerIndex`.
- [ ] Phân biệt `capacity` hiện tại với `maxCapacity` giới hạn và memory budget của server.
- [ ] Hiểu `read*/write*` thay đổi chỉ số, `get*/set*` thường không.
- [ ] Không đọc khi `readableBytes` chưa đủ, dù capacity lớn.
- [ ] Dùng `ensureWritable` có kiểm soát; không giả định buffer nào cũng resize được.
- [ ] Hiểu `clear` reset chỉ số, không zero memory hay release.
- [ ] Biết khi nào `discardReadBytes` phù hợp và rủi ro với shared views.
- [ ] Dùng mark/reset hoặc decoder state để xử lý frame TCP đến từng mảnh.
- [ ] Không dựa vào length-prefix của client để cấp phát buffer không giới hạn.
- [ ] Nắm ownership của `slice`, `retainedSlice`, `duplicate`, `copy` và reference counting.
- [ ] Không giữ `ByteBuf` ngoài callback mà không retain/copy rồi release đúng thời điểm.
- [ ] Không dùng vòng chờ blocking trên EventLoop để đợi bytes.
- [ ] Kiểm thử chỉ số và framing bằng `EmbeddedChannel`, bổ sung integration test khi cần.
- [ ] Có quota bộ nhớ, frame size, outbound watermarks và giới hạn queue.

**Kết luận:** `capacity` và `maxCapacity` xác định giới hạn của **không gian chứa byte**, còn `readerIndex` và `writerIndex` xác định **bao nhiêu byte đã được ghi hợp lệ và bao nhiêu byte vẫn còn đọc được**. Hiểu đúng bốn giá trị này giúp xây decoder TCP an toàn, tránh đọc quá giới hạn, quản lý buffer hiệu quả và không nhầm việc reset/compact chỉ số với giải phóng bộ nhớ. Khi triển khai Netty thật, luôn kết hợp chúng với reference counting, giới hạn frame, backpressure và nguyên tắc không chặn `EventLoop`.
