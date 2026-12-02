# Zero-copy ở mức ByteBuf và giới hạn thực tế

**Zero-copy** là cách giảm số lần sao chép payload giữa những vùng nhớ hoặc tầng xử lý. Trong Netty, `ByteBuf.slice()` có thể tạo một view mà không copy byte; `CompositeByteBuf` có thể ghép header và payload thành một chuỗi logic mà không bắt buộc copy vào mảng liên tục; `FileRegion` có thể tận dụng đường gửi file do hệ điều hành hỗ trợ. Tuy nhiên, **không có kỹ thuật nào trong số này tự bảo đảm toàn bộ quá trình từ NIC tới ứng dụng, qua TLS rồi trở lại NIC là zero-copy**.

Bài thuộc chương **Cấp phát bộ nhớ** của module `RUNTIME_NETWORK_ENGINE_NETTY`: xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline và codec cho TCP/UDP, quản lý `ByteBuf`/reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop. Trọng tâm bài này là **zero-copy ở mức ByteBuf và giới hạn thực tế**, bao gồm cả chi phí ẩn về lifetime, memory retention và việc vẫn có copy ở những tầng khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **view không copy payload**, **gathering I/O** và **zero-copy kiểu sendfile của hệ điều hành**.
2. Chọn giữa `slice`, `readSlice`, `retainedSlice`, `readRetainedSlice`, `duplicate`, `retainedDuplicate` và `copy`.
3. Giải thích vì sao view có thể chia sẻ storage nhưng giữ `readerIndex`/`writerIndex` riêng.
4. Dùng `CompositeByteBuf` ghép header/payload, biết khi nào ownership chuyển cho composite.
5. Hiểu `Unpooled.wrappedBuffer` khác `Unpooled.copiedBuffer` ra sao và điều gì xảy ra với mảng Java được wrap.
6. Biết vì sao `nioBuffer()` có thể trả view hoặc copy, và khi nào `nioBuffers()` có ích.
7. Viết decoder TCP dùng `readRetainedSlice` mà không làm rò rỉ hoặc giải phóng sớm buffer.
8. Phân tích giới hạn do TCP cumulation, allocator, TLS, compression, file transfer, socket và client chậm.
9. Viết test `EmbeddedChannel` cho framing và test aliasing/lifetime của ByteBuf.
10. Đánh giá zero-copy bằng throughput, CPU, GC, direct memory, retained bytes và p95/p99 thay vì chỉ đếm lệnh `copy`.

**Kiến thức nền:** Java NIO, `ChannelPipeline`, `ByteToMessageDecoder`, TCP stream, `ByteBuf` và `refCnt/retain/release`. Ví dụ sử dụng API Netty 4.x; test dùng JUnit 5.

## 2. Ba cấp độ zero-copy không được đánh đồng

| Cấp độ | API/kỹ thuật tiêu biểu | Bản sao được tránh | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| **View trên vùng nhớ hiện có** | `slice`, `duplicate`, `retainedSlice` | Không copy payload khi tạo view | Bytes có thể đã được copy trước đó |
| **Ghép nhiều vùng nhớ** | `CompositeByteBuf`, `nioBuffers()` | Không cần luôn nối mọi component thành một buffer lớn | Transport, TLS hay consumer khác vẫn có thể copy |
| **I/O do OS hỗ trợ** | Gathering write, `FileRegion`/sendfile | Có thể giảm số lần copy/bước trung gian khi ghi | Không đồng nghĩa NIC nhận trực tiếp đúng vùng ByteBuf, mọi platform đều giống nhau |

~~~mermaid
flowchart LR
    NIC["Kernel / socket"] --> Transport["Netty transport"]
    Transport --> Cumulation["TCP cumulation"]
    Cumulation --> Frame["retainedSlice<br/>frame view"]
    Frame --> App["Business handler"]
    App --> Composite["CompositeByteBuf<br/>header + payload"]
    Composite --> Write["Transport write"]
    Write --> Network["Kernel / NIC"]
~~~

Các mũi tên trong sơ đồ chỉ mô tả **luồng dữ liệu logic**. Bản copy có thể nằm trong transport, cumulation, codec, TLS hoặc kernel. Khi review thiết kế, hãy nói *“giảm copy ở bước tách frame từ cumulation”*, thay vì tuyên bố *“đã zero-copy từ NIC tới NIC”* nếu chưa có bằng chứng.

### 2.1. Không copy payload không có nghĩa không tạo object

`slice()` có thể tạo object wrapper với chỉ số riêng; `CompositeByteBuf` tạo metadata cho components; `retainedSlice()` tạo/truyền ownership. Các thao tác đó có chi phí nhỏ nhưng vẫn là allocation/CPU. **Zero-copy payload** không đồng nghĩa **zero allocation**.

### 2.2. Khi copy có thể tốt hơn

Copy thường là lựa chọn hợp lý khi:

- Một frame rất nhỏ phải sống lâu nhưng đang giữ parent pooled buffer lớn.
- Một task bất đồng bộ cần snapshot độc lập, dễ kiểm soát hủy/timeout.
- Giao thức cần biến đổi bytes qua TLS, compression, charset hoặc serialization.
- Consumer chỉ hỗ trợ một vùng memory liên tục.
- Composite có quá nhiều thành phần nhỏ, khiến lookup và gathering I/O tốn thêm CPU.
- Copy một lần giúp đơn giản hóa ownership và giảm lỗi use-after-release.

Lợi ích thực tế phải đo bằng độ trễ, throughput, memory và tính đúng.

## 3. ByteBuf: vùng có thể đọc và vùng nhớ nền

`ByteBuf` dùng hai chỉ số độc lập thay vì một `position`/`limit` như Java NIO `ByteBuffer`:

~~~text
0 <= readerIndex <= writerIndex <= capacity

|---- bytes đã đọc ----|---- readable ----|---- writable ----|
0                readerIndex        writerIndex          capacity

readableBytes() = writerIndex - readerIndex
writableBytes() = capacity - writerIndex
~~~

Một `ByteBuf` có thể dùng heap array, direct memory, pooled storage hoặc tập hợp nhiều components. Khi tạo một **derived buffer/view**, ByteBuf mới có thể dùng **chung memory** nhưng có chỉ số riêng.

~~~text
Parent ByteBuf:  A B C D E F G
index:           0 1 2 3 4 5 6

slice(2,3):          C D E
view index:          0 1 2

View có offset riêng, nhưng bytes C D E vẫn nằm trên storage của parent.
~~~

Những thay đổi bytes qua view có thể xuất hiện ở parent. Ngược lại, thay đổi `readerIndex` của view thường không làm index của parent tự thay đổi.

## 4. slice và retainedSlice: cùng storage, khác ownership

### 4.1. `slice(index,length)` là view không copy

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class SliceViewDemo {
    public static void main(String[] args) {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFG", StandardCharsets.US_ASCII);
        try {
            ByteBuf view = parent.slice(2, 3); // "CDE"
            System.out.println(view.toString(
                StandardCharsets.US_ASCII));

            view.setByte(0, 'X');
            System.out.println(parent.toString(
                StandardCharsets.US_ASCII)); // ABXDEFG

            view.readByte();
            System.out.println(view.readerIndex());   // 1
            System.out.println(parent.readerIndex()); // 0
        } finally {
            parent.release();
        }
    }
}
~~~

`slice` không phải bản sao. Nó cũng thường **không tăng refCnt để tạo ownership độc lập**. Nếu parent bị release về 0, tiếp tục truy cập view là sai, dù bạn vẫn đang giữ một biến Java tham chiếu tới view.

### 4.2. `retainedSlice` thêm quyền sở hữu

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFG", StandardCharsets.US_ASCII);

// Giữ một quyền sở hữu cho child view.
ByteBuf child = parent.retainedSlice(2, 3);
parent.release(); // Nhả owner ban đầu.

try {
    System.out.println(child.toString(
        StandardCharsets.US_ASCII)); // CDE
} finally {
    child.release(); // Nhả owner của child.
}
~~~

`retainedSlice` tạo view không copy payload, nhưng giữ thêm quyền sở hữu để view có thể tồn tại sau khi owner của parent nhả tham chiếu. Chi tiết cách refCnt được lưu trên derived buffer có thể phụ thuộc implementation; **hợp đồng chính là mỗi ownership phải được release đúng một lần**.

### 4.3. Bảng lựa chọn

| API | Copy bytes? | Tiến readerIndex parent? | Ownership mới? |
| --- | --- | --- | --- |
| `slice(index,length)` | Không | Không | Không tự retain |
| `readSlice(length)` | Không | Có | Không tự retain |
| `retainedSlice(index,length)` | Không | Không | Có |
| `readRetainedSlice(length)` | Không | Có | Có |
| `duplicate()` | Không | Không | Không tự retain |
| `retainedDuplicate()` | Không | Không | Có |
| `copy(index,length)` | **Có** | Không | Buffer mới độc lập |

**Quy tắc:** Nếu consumer dùng dữ liệu trong phạm vi owner còn sống, view không-retained có thể đủ. Nếu chuyển frame sang handler khác hay task bất đồng bộ, cần retention/copy theo hợp đồng ownership.

## 5. duplicate và copy: hai cách giải bài toán khác nhau

`duplicate()` chia sẻ bytes với parent, nhưng có cursor đọc/ghi riêng:

~~~java
ByteBuf a = Unpooled.copiedBuffer(
    "PING", StandardCharsets.US_ASCII);
try {
    ByteBuf b = a.duplicate();
    b.readByte();

    assert a.readerIndex() == 0;
    assert b.readerIndex() == 1;

    b.setByte(0, 'R');
    assert a.getByte(0) == 'R'; // Storage chia sẻ.
} finally {
    a.release();
}
~~~

`copy()` lại tạo snapshot với storage độc lập:

~~~java
ByteBuf source = Unpooled.copiedBuffer(
    "PING", StandardCharsets.US_ASCII);
ByteBuf snapshot = source.copy();
try {
    source.setByte(0, 'R'); // Source thành "RING".
    assert "PING".equals(
        snapshot.toString(StandardCharsets.US_ASCII));
} finally {
    snapshot.release();
    source.release();
}
~~~

### 5.1. Đổi ít copy lấy nhiều lifetime coupling

Một `duplicate` hoặc `slice` có thể tiết kiệm bộ nhớ ngay tại lúc tạo, nhưng **không độc lập** với parent. Khi dùng qua async task, cancellation, pooled allocator hoặc ownership phức tạp, phí quản lý lifetime có thể lớn hơn chi phí copy một payload nhỏ.

Ngược lại, `retainedDuplicate` giữ thêm owner và vẫn chia sẻ storage, vì vậy chưa phải snapshot độc lập. Nếu muốn dữ liệu không bị thay đổi bởi producer khác, phải có thiết kế bất biến hoặc copy.

## 6. CompositeByteBuf: ghép header và payload theo logic

Một giao thức TCP có cấu trúc `[4-byte length big-endian][payload]`. Nếu header và payload đã nằm ở hai buffers khác nhau, thay vì copy cả hai sang một buffer lớn, có thể tạo `CompositeByteBuf`.

~~~text
header ByteBuf:     [00 00 00 04]
payload ByteBuf:    [P I N G]

CompositeByteBuf:
logical bytes:      [00 00 00 04 | P I N G]

Storage:
  component 0 -> header memory
  component 1 -> payload memory
~~~

### 6.1. Code ghép hai components

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class CompositeFrameDemo {
    public static void main(String[] args) {
        ByteBuf header = Unpooled.buffer(4).writeInt(4);
        ByteBuf payload = Unpooled.copiedBuffer(
            "PING", StandardCharsets.US_ASCII);

        CompositeByteBuf frame = Unpooled.compositeBuffer(2);

        // Khi addComponents thành công, composite nhận ownership
        // của cả header và payload.
        frame.addComponents(true, header, payload);

        try {
            System.out.println(frame.numComponents()); // 2
            System.out.println(frame.readInt());       // 4
            System.out.println(frame.toString(
                frame.readerIndex(), frame.readableBytes(),
                StandardCharsets.US_ASCII));           // PING
        } finally {
            frame.release(); // Giải phóng ownership components.
        }
    }
}
~~~

Tham số `true` giúp cập nhật writerIndex cho các component vừa thêm. **Sau khi ownership đã được chuyển thành công cho composite, không được release riêng `header` và `payload`**; composite chịu trách nhiệm release khi hoàn tất. Code production cũng cần cleanup khi cấp phát hoặc `addComponents` thất bại *trước* khi ownership đã chuyển, không chỉ ở nhánh thành công của demo.

### 6.2. Composite có thực sự không copy?

**Ở bước tạo composite**, Netty có thể quản lý các component bằng metadata mà không copy payload bytes. Tuy nhiên:

- Consumer có thể yêu cầu một vùng liên tục và buộc phải consolidate/copy.
- `getByte(index)` có thể phải tìm component chứa index, tốn chi phí so với vùng liên tục.
- TLS hoặc compression thường cần tạo representation mới.
- Transport có thể sử dụng NIO gathering write hoặc tự hợp nhất do giới hạn của OS.
- Quá nhiều components nhỏ làm metadata và số vùng I/O tăng.

| Tiêu chí | ByteBuf liên tục | CompositeByteBuf |
| --- | --- | --- |
| Lưu payload | Một vùng | Nhiều vùng logic |
| Ghép header/body đã có | Có thể copy | Có thể tránh copy khi ghép |
| Truy cập random | Thường đơn giản | Có thêm lookup component |
| `nioBuffers()` | Thường ít buffer | Có thể nhiều buffer |
| Có một backing array? | Tùy implementation | Không được giả định |
| Lifetime | Release buffer | Release composite và components nó sở hữu |

**Không khẳng định composite luôn nhanh hơn**: cần benchmark đúng kích thước/độ phân mảnh của payload.

## 7. Unpooled.wrappedBuffer và copiedBuffer

`Unpooled.wrappedBuffer(byte[])` thường tạo một ByteBuf **dùng chung mảng Java** thay vì copy sang mảng khác:

~~~java
byte[] raw = {10, 20, 30};
ByteBuf wrapped = Unpooled.wrappedBuffer(raw);

try {
    raw[1] = 99;
    assert wrapped.getUnsignedByte(1) == 99;

    wrapped.setByte(2, 77);
    assert raw[2] == 77;
} finally {
    wrapped.release();
}
~~~

`Unpooled.copiedBuffer(byte[])` tạo buffer độc lập; chỉnh array nguồn sau đó không làm thay đổi dữ liệu đã copy.

**Điều phải lưu ý:** Wrapper không copy bytes lúc tạo, nhưng Java array vẫn có thể bị thay đổi bởi code giữ biến `raw`. Khi buffer đã được giao outbound, việc producer tiếp tục sửa mảng mà không đồng bộ/ownership thích hợp có thể làm nội dung gửi đi bị thay đổi. Đây là **aliasing**, không phải tối ưu miễn phí.

| API | Copy tại bước gọi? | Đặc tính |
| --- | --- | --- |
| `wrappedBuffer(byte[])` | Không | Chia sẻ mảng nguồn |
| `copiedBuffer(byte[])` | Có | Snapshot độc lập |
| `slice` / `duplicate` | Không | View chung storage |
| `retainedSlice` | Không | Chung storage nhưng giữ thêm ownership |
| `copy` | Có | Storage mới |
| `CompositeByteBuf.addComponents` | Không cần copy payload tại bước ghép | Ownership chuyển cho composite theo hợp đồng |

## 8. Chuyển ByteBuf sang Java NIO ByteBuffer

Netty cung cấp:

- `nioBuffer()` và `nioBuffer(index,length)` để lấy NIO `ByteBuffer` cho vùng dữ liệu.
- `nioBuffers()` để mô tả một vùng ByteBuf có thể bao gồm nhiều mảnh.
- `nioBufferCount()` cho biết số buffer NIO mà một số đường truy cập cần.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.ByteBuffer;

ByteBuf netty = Unpooled.wrappedBuffer(
    new byte[]{1, 2, 3, 4});

try {
    int before = netty.readerIndex();
    ByteBuffer nio = netty.nioBuffer(
        netty.readerIndex(), netty.readableBytes());

    assert (nio.get() & 0xFF) == 1;
    assert netty.readerIndex() == before;
} finally {
    netty.release();
}
~~~

### 8.1. Ba điều không được giả định

1. **`nioBuffer` không luôn zero-copy.** Với composite hoặc implementation không liên tục, việc yêu cầu một `ByteBuffer` duy nhất có thể phát sinh copy.
2. `ByteBuffer.position()` và `ByteBuf.readerIndex()` **không tự đồng bộ**. Đọc NIO view không đồng nghĩa Netty ByteBuf đã tiêu thụ bytes.
3. NIO view **không tự giữ backing ByteBuf còn sống**. Nếu chuyển cho thư viện async, đảm bảo ByteBuf vẫn có owner hợp lệ trong toàn bộ lifetime sử dụng, hoặc tạo snapshot.

Một API nhận `ByteBuffer[]` có thể tận dụng nhiều regions và giảm nhu cầu hợp nhất ở application layer, nhưng không chứng minh không có copy ở kernel.

## 9. Heap, direct và pooled không quyết định zero-copy tuyệt đối

| Loại | Tính chất | Giới hạn |
| --- | --- | --- |
| **Heap ByteBuf** | Memory trên heap Java, có thể có array | Không phải mọi heap ByteBuf đều hỗ trợ `array()` |
| **Direct ByteBuf** | Memory vùng direct/native, hữu ích cho một số I/O | Direct không đồng nghĩa zero-copy NIC |
| **Pooled ByteBuf** | Tái sử dụng memory, giảm số allocation | Cần `release` đúng, pool vẫn có thể giữ RAM |
| **Unpooled ByteBuf** | Cấp phát/wrap/copy riêng | Không bảo đảm rẻ hơn pooled khi tải cao |
| **CompositeByteBuf** | Một logical sequence nhiều components | Metadata/index overhead, có thể copy về sau |

### 9.1. Allocator từ Channel

~~~java
ByteBuf buf = ctx.alloc().buffer(1024);
boolean handedOff = false;
try {
    buf.writeInt(42);
    // Chỉ minh họa ownership của buffer outbound mới tạo.
    ctx.writeAndFlush(buf);
    handedOff = true;
} finally {
    if (!handedOff) {
        buf.release();
    }
}
~~~

Đây là khung minh họa đặt **bên trong một callback có `ctx` hợp lệ**, chưa phải handler hoàn chỉnh; vẫn phải quản lý inbound `msg` riêng. Khi outbound đã nhận ownership, không release lại cùng tham chiếu.

### 9.2. Capacity expansion có thể copy

Một ByteBuf có thể tăng `capacity()` tới `maxCapacity()`, nhưng việc tăng capacity có thể cần một backing storage lớn hơn và copy. Nếu cấp phát trước quá lớn, memory footprint tăng; nếu cấp quá nhỏ rồi mở rộng liên tục, copy overhead tăng. Composite là một lựa chọn, không phải câu trả lời mặc định.

## 10. TCP decoder: readRetainedSlice chỉ tránh copy ở output

TCP là dòng byte, không có ranh giới request. `ByteToMessageDecoder` có thể tích lũy nhiều mảnh và phát frame khi có đủ header + payload.

~~~mermaid
sequenceDiagram
    participant TCP as Socket TCP
    participant Cum as Netty cumulation
    participant Decoder as Frame decoder
    participant Handler as Business handler
    TCP->>Cum: 00 00 (nửa header)
    Cum->>Decoder: Chưa đủ 4 byte
    Decoder-->>Cum: return, không block
    TCP->>Cum: 00 03 C A T
    Cum->>Decoder: Đủ header + payload
    Decoder->>Handler: readRetainedSlice(3) → "CAT"
    Note over Handler: Tiêu thụ và release,<br/>hoặc forward ownership
~~~

### 10.1. Decoder đầy đủ cho frame cố định length32

Wire format: `[4-byte length big-endian][N byte payload]`, `0 <= N <= 65536`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class RetainedFrameDecoder
        extends ByteToMessageDecoder {

    private static final int MAX_BODY_BYTES = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        int size = in.getInt(in.readerIndex());
        if (size < 0 || size > MAX_BODY_BYTES) {
            throw new CorruptedFrameException(
                "Invalid frame size: " + size);
        }

        // Không overflow vì size đã bị giới hạn.
        if (in.readableBytes() < Integer.BYTES + size) {
            return;
        }

        in.skipBytes(Integer.BYTES);
        ByteBuf frame = in.readRetainedSlice(size);
        frame.touch("stage=frame-decoded");
        out.add(frame);
    }
}
~~~

**Tại sao không dùng `readSlice(size)`?** Decoder có thể release hoặc điều chỉnh cumulation sau callback; output non-retained có thể không còn memory hợp lệ. `readRetainedSlice(size)` tạo ownership mới để downstream có thể release khi xử lý xong.

**Đây chỉ là zero-copy ở bước tạo frame view.** Dữ liệu TCP trước đó có thể đã được copy khi ghép vào cumulation.

### 10.2. Hai chiến lược cumulation

| Chiến lược | Mô hình | Đổi lại |
| --- | --- | --- |
| `MERGE_CUMULATOR` | Merge bytes mới vào cumulation | Có thể copy payload khi mảnh TCP đến |
| `COMPOSITE_CUMULATOR` | Giữ nhiều chunks trong composite | Có thể giảm một số lần copy, tăng lookup/component overhead |

Netty cho phép các chiến lược này trong `ByteToMessageDecoder`. Đừng chuyển sang COMPOSITE chỉ vì tên “zero-copy”: phải thử trên đúng version Netty, transport, allocator và kích thước frame.

### 10.3. Không coi mỗi ByteBuf thô là frame

~~~java
// Sai về protocol: đây chỉ là bytes của một lần nhận.
// Một request TCP có thể bị chia/gộp.
ByteBuf frame = input.readSlice(input.readableBytes());
ctx.fireChannelRead(frame);
~~~

Phải có framing decoder hoặc state machine phù hợp. Zero-copy không thay thế việc kiểm tra ranh giới message, max frame length và xử lý dữ liệu chưa đủ.

## 11. Chỗ nào vẫn có thể copy khi dùng ByteBuf?

| Điểm trong pipeline | Có thể copy? | Nguyên nhân |
| --- | --- | --- |
| Socket/kernel → buffer của transport | Có | Tùy OS, allocator, native transport |
| Các mảnh TCP → cumulation | Có | MERGE strategy, capacity changes |
| `slice`/`retainedSlice` | Không copy payload ở bước view | Shared storage |
| `CompositeByteBuf` tạo logical sequence | Không cần copy data ở bước ghép | Transport có thể consolidate về sau |
| `ByteBuf.copy()` | **Có** | Snapshot độc lập |
| `StringDecoder`/`StringEncoder` | Có biến đổi/cấp phát | UTF-8 bytes ↔ String |
| JSON/Protobuf codec | Có thể | Deserialize/serialize representation mới |
| Compression | Có thể | Payload bị biến đổi |
| TLS `SslHandler` | Thường có output buffer mới | Plaintext → ciphertext |
| `nioBuffer()` trên composite | Có thể | Cần một vùng NIO liên tục |
| Gathering write | Có thể giảm copy user-space | Không cam kết zero-copy kernel/NIC |

**Kết luận trung gian:** Muốn nói một phần của pipeline “zero-copy” phải nói rõ *từ đâu đến đâu*, không chỉ thấy `readRetainedSlice()`.

## 12. Gathering write và giới hạn transport

Với một composite có header/payload ở hai vùng riêng, Netty có thể biểu diễn dữ liệu thành nhiều NIO `ByteBuffer` và dùng **gathering write** ở transport hỗ trợ.

~~~text
header: [H H H H]
body:   [B B B B B B]

NIO buffers: [header view, body view]
        |
        v
gathering write / native transport
        |
        v
kernel socket
~~~

Gathering I/O có thể tránh việc **tự copy trong Java** để gộp hai vùng. Nhưng:

- Không bảo đảm một lần `writeAndFlush` là một syscall hay một TCP packet.
- Không bảo đảm kernel không copy từ user-space.
- I/O non-blocking có thể chỉ chuyển được một phần data, Netty phải tiếp tục flush.
- OS có giới hạn số buffer iovecs; quá nhiều components có thể bị chia batch hoặc hợp nhất.
- TLS có thể cần mã hóa từng record sang ciphertext buffer.

**Số lượng components là tham số hiệu năng.** Một composite gồm 2 vùng lớn thường khác rất nhiều với 1000 vùng mỗi vùng vài byte.

### 12.1. write, flush và lifetime

| API/trạng thái | Ý nghĩa |
| --- | --- |
| `ctx.write(msg)` | Chuyển message tới outbound pipeline, chưa bắt buộc flush |
| `ctx.flush()` | Yêu cầu flush các write đang chờ |
| `ctx.writeAndFlush(msg)` | Write rồi flush từ context hiện tại |
| `ChannelFuture` | Theo dõi kết quả thao tác ghi theo hợp đồng Netty |
| `Channel.isWritable()` | Tín hiệu khả năng ghi/outbound backpressure |

Một write thành công **không phải** ACK nghiệp vụ của peer. Một `ByteBuf` đang chờ do client đọc chậm vẫn chiếm memory, cho dù nó được tạo mà không copy payload.

## 13. FileRegion và sendfile: zero-copy ở cấp hệ điều hành

Netty có `FileRegion` và `DefaultFileRegion` cho tình huống chuyển một vùng file qua Channel/transport hỗ trợ. Trong các cấu hình thích hợp, OS có thể dùng **sendfile-style transfer**, giảm các bước đưa toàn bộ file vào user-space rồi lại ghi về socket.

~~~text
Gửi file theo đường application buffers:
  file -> đọc chunk vào app buffer -> socket write

Gửi file qua OS file-region path (khi hỗ trợ):
  file / kernel-managed pages -> kernel socket send path
~~~

Đây là một loại tối ưu **khác** với `ByteBuf.slice()`: sendfile tác động đến đường file-to-socket, còn slice chỉ tạo một view trên memory của ứng dụng.

### 13.1. Khung sử dụng FileRegion

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.DefaultFileRegion;
import io.netty.channel.FileRegion;
import java.nio.channels.FileChannel;

// FileChannel đã được mở và chuẩn bị ngoài EventLoop, 
// với policy đóng file và xử lý lỗi rõ ràng.
FileChannel file = ...;
long bytes = file.size();

FileRegion region = new DefaultFileRegion(file, 0, bytes);
ChannelFuture transfer = channel.writeAndFlush(region);

// Sau khi outbound nhận region, không release cùng ownership.
// Quản lý lifetime FileChannel qua kết quả transfer,
// cleanup cả success, failure và Channel close.
~~~

Đây là **khung kiến trúc**, không phải class Java chạy độc lập: `file`/`channel` do ứng dụng cung cấp và phần close/errors cần triển khai. Không nên mở file hoặc gọi blocking filesystem I/O ngay trong EventLoop; chuẩn bị tài nguyên bằng cơ chế offload/async phù hợp rồi gửi qua Channel.

### 13.2. Giới hạn của FileRegion

| Điều kiện | Hệ quả |
| --- | --- |
| TCP plaintext + transport hỗ trợ | Có thể tận dụng file-region/sendfile path |
| TCP/TLS qua `SslHandler` thông thường | Không thể mặc định dùng đường plaintext sendfile trực tiếp vì phải mã hóa |
| Cần nén/chỉnh sửa file | Thường phải xử lý content trong ứng dụng |
| Platform không hỗ trợ FileRegion | Dùng fallback đọc theo chunk |
| Client đọc rất chậm | Cần backpressure/lifetime quản lý file |
| File rất lớn | Gửi theo cơ chế non-blocking, theo dõi completion và lỗi |

Với TLS, thường cần cơ chế chunked write thích hợp, ví dụ dùng `ChunkedWriteHandler` và loại nguồn dữ liệu tương ứng, để `SslHandler` có thể xử lý bytes plaintext và mã hóa. Không thể xem `FileRegion` là giải pháp phổ quát cho mọi đường gửi file.

## 14. TLS và compression: dữ liệu phải được biến đổi

TLS mã hóa plaintext thành ciphertext, còn compression biến đổi payload thành biểu diễn nén. Đây không còn là việc “trỏ view đến cùng byte” như `slice`.

~~~mermaid
flowchart LR
    Business["Business reply"] --> Encoder["Message encoder"]
    Encoder --> Plain["Plaintext ByteBuf"]
    Plain --> SSL["SslHandler<br/>Encrypt"]
    SSL --> Cipher["Ciphertext ByteBuf"]
    Cipher --> Socket["Transport"]
~~~

Một composite có thể giảm copy **trước khi** đi qua `SslHandler`, nhưng TLS vẫn cần tạo/đưa ra dữ liệu mã hóa. Không được quảng bá “zero-copy tới NIC” chỉ dựa vào component logic phía plaintext.

TLS còn làm việc quan sát ByteBuf phức tạp hơn: buffer ciphertext inbound và plaintext outbound/inbound có thể là các tài nguyên khác nhau. `channelActive` cũng không xác nhận handshake TLS hoàn tất; dùng `SslHandler.handshakeFuture()` hoặc event liên quan.

## 15. Chi phí ẩn: retained slice giữ parent storage sống

Một retained view nhỏ có thể giữ cả vùng nhớ lớn còn sống:

~~~text
Parent pooled/direct buffer: 1 MiB
  |
  +--> retainedSlice(16 bytes) -> task giữ 5 phút
  |
  +--> owner gốc release

View vẫn có owner hợp lệ, nên storage chứa nó chưa thể
được thu hồi/tái sử dụng theo vòng đời reference count.
~~~

Đây là tình huống **memory retention**, khác với một leak đã được chứng minh. Số lượng memory thực tế bị giữ tùy allocator và implementation. Nếu một task cần 16 byte trong nhiều phút, **copy 16 byte** có thể tốt hơn giữ reference đến vùng lớn.

### 15.1. Không forward rồi release

~~~java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // SAI: đã chuyển ownership.
}
~~~

Khi forward, quyền sở hữu reference-counted message đã được bàn giao cho handler sau; handler trước không được release cùng owner đó.

### 15.2. SimpleChannelInboundHandler tự auto-release

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain());
}
~~~

Với `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release, `retain()` thêm ownership cho outbound. Nếu không retain, buffer có thể bị auto-release sau callback dù outbound vẫn đang sử dụng.

### 15.3. Async task cần chính sách hủy

Nếu task chạy trên executor phải giữ ByteBuf qua callback, có thể:

- **Copy dữ liệu có giới hạn** thành `byte[]` hoặc ByteBuf độc lập.
- Dùng `retainedSlice`/`retainedDuplicate` nhưng release trên mọi đường success, exception, reject, timeout, cancel, shutdown và Channel close.

**Cạm bẫy:** task đã vào queue nhưng bị cancel trước khi chạy thì `finally` bên trong Runnable **không chạy**. Cần quản lý ownership ở mức task lifecycle, không chỉ code của `run()`.

## 16. Backpressure vẫn bắt buộc với zero-copy

Khi client đọc chậm, những buffer được gửi bằng composite hoặc retained views vẫn có thể chờ trong outbound queue. Không copy không có nghĩa không chiếm bộ nhớ.

~~~text
Producer -> encoder -> outbound pending queue -> slow client
    ^                         |
    |                         v
    +---- pause/resume <- Channel.isWritable()
~~~

Chính sách cần có:

1. Giới hạn frame size và số request in-flight.
2. Dùng bounded queue trước khi enqueue response/task.
3. Theo dõi `Channel.isWritable()`, `channelWritabilityChanged()` và `WriteBufferWaterMark`.
4. Khi không writable, giảm/tạm dừng producer; không spin-loop trên EventLoop.
5. Nếu tắt `AUTO_READ`, phải có đường gọi `read()` khi được phép resume.
6. Cleanup outstanding retained buffers khi timeout, cancel hoặc đóng Channel.
7. Theo dõi số bytes đang được **giữ bởi các view**, không chỉ số lần cấp phát mới.

`ByteBuf.isWritable()` nói về vùng memory của *buffer*, khác hoàn toàn `Channel.isWritable()` nói về khả năng ghi của *Channel*.

## 17. Unit test: view, ownership, composite và framing

`EmbeddedChannel` và JUnit 5 phù hợp để kiểm chứng correctness một cách xác định. Chúng **không chứng minh** kernel sử dụng zero-copy syscall.

### 17.1. Test aliasing và lifetime

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ZeroCopyViewTest {

    @Test
    void sliceSharesDataButHasItsOwnReaderIndex() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDE", StandardCharsets.US_ASCII);
        try {
            ByteBuf view = parent.slice(1, 3); // BCD
            view.setByte(0, 'X');

            assertEquals('X', parent.getUnsignedByte(1));
            view.readByte();
            assertEquals(1, view.readerIndex());
            assertEquals(0, parent.readerIndex());
        } finally {
            parent.release(); // View không có ownership riêng.
        }
    }

    @Test
    void retainedSliceOutlivesParentOwner() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDE", StandardCharsets.US_ASCII);
        ByteBuf child = parent.retainedSlice(1, 3);
        parent.release();

        try {
            assertEquals("BCD",
                child.toString(StandardCharsets.US_ASCII));
            assertTrue(child.refCnt() > 0);
        } finally {
            child.release();
        }
        assertEquals(0, child.refCnt());
    }

    @Test
    void copyIsIndependent() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDE", StandardCharsets.US_ASCII);
        ByteBuf snapshot = parent.copy(1, 3); // BCD
        try {
            parent.setByte(1, 'Z');
            assertEquals("BCD",
                snapshot.toString(StandardCharsets.US_ASCII));
        } finally {
            snapshot.release();
            parent.release();
        }
    }

    @Test
    void wrappingAnArraySharesItsStorage() {
        byte[] bytes = {1, 2, 3};
        ByteBuf wrapped = Unpooled.wrappedBuffer(bytes);
        try {
            bytes[0] = 9;
            assertEquals(9, wrapped.getUnsignedByte(0));
            wrapped.setByte(2, 7);
            assertEquals(7, bytes[2]);
        } finally {
            wrapped.release();
        }
    }
}
~~~

### 17.2. Test CompositeByteBuf

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CompositeFrameTest {

    @Test
    void headerAndPayloadFormOneLogicalFrame() {
        ByteBuf header = Unpooled.buffer(4).writeInt(3);
        ByteBuf payload = Unpooled.copiedBuffer(
            "CAT", StandardCharsets.US_ASCII);

        CompositeByteBuf frame = Unpooled.compositeBuffer(2);
        frame.addComponents(true, header, payload);
        // Composite đã nhận ownership của hai components.

        try {
            assertEquals(2, frame.numComponents());
            assertEquals(7, frame.readableBytes());
            assertEquals(3, frame.readInt());
            assertEquals("CAT", frame.toString(
                frame.readerIndex(), frame.readableBytes(),
                StandardCharsets.US_ASCII));
        } finally {
            frame.release();
        }

        assertEquals(0, header.refCnt());
        assertEquals(0, payload.refCnt());
    }
}
~~~

Test này chứng minh logical frame đúng và giải phóng components theo ownership; **không** chứng minh số lượng copy trong I/O socket.

### 17.3. Test EmbeddedChannel với RetainedFrameDecoder

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RetainedFrameDecoderTest {

    @Test
    void fragmentedInputProducesOneOwnedFrame() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new RetainedFrameDecoder());

        try {
            assertFalse(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 0})));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 3, 'C'})));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{'A', 'T'})));

            ByteBuf frame = ch.readInbound();
            assertNotNull(frame);
            try {
                assertEquals("CAT",
                    frame.toString(StandardCharsets.US_ASCII));
                assertTrue(frame.refCnt() > 0);
            } finally {
                frame.release(); // Test sở hữu output.
            }
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneBufferYieldTwoOutputs() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new RetainedFrameDecoder());
        try {
            ByteBuf input = Unpooled.buffer(16)
                .writeInt(2).writeBytes(new byte[]{'O', 'K'})
                .writeInt(3).writeBytes(new byte[]{'Y', 'E', 'S'});

            assertTrue(ch.writeInbound(input));
            ByteBuf first = ch.readInbound();
            ByteBuf second = ch.readInbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals("OK",
                    first.toString(StandardCharsets.US_ASCII));
                assertEquals("YES",
                    second.toString(StandardCharsets.US_ASCII));
            } finally {
                first.release();
                second.release();
            }
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Trong test này:

- `writeInbound` trả `false` khi decoder chưa phát message vào inbound queue.
- `readRetainedSlice` bàn giao ownership của frame output; test phải release buffer lấy qua `readInbound()`.
- Input ByteBuf đã giao cho decoder qua `writeInbound` không được release lần nữa tại phía test.
- `finishAndReleaseAll()` xử lý các message còn ở queue, không tự release thay buffer test đã lấy ra.
- Test kiểm chứng chia/gộp frame ở API, **không thể chứng minh kernel gửi bao nhiêu TCP packets**.

## 18. Đo hiệu quả thực tế thay vì chỉ nhìn code

Một kế hoạch đo có ý nghĩa nên gồm:

1. **Baseline:** cùng Netty/JDK/OS, allocator, số connection, payload sizes và TLS settings.
2. **Profiling:** allocation rate, GC pause, CPU, direct memory, heap memory, event loop lag, số components và bytes pending outbound.
3. **Thay một đoạn:** ví dụ từ `copy()` sang `readRetainedSlice()` ở frame output.
4. **Giữ correctness:** test frame split/coalesce, timeout, cancel, close và ByteBuf refCnt.
5. **Đo lại:** throughput, p50/p95/p99 latency, CPU và memory footprint.
6. **So sánh trade-off:** ít copy hơn nhưng memory retention tăng hoặc p99 xấu đi là một dấu hiệu thiết kế không tối ưu.
7. **Ghi rõ phạm vi kết luận:** ví dụ “giảm allocation trong decoder”, không phải “zero-copy end-to-end”.

| Metric | Vai trò |
| --- | --- |
| Allocations/s và GC | Đo hiệu quả giảm copy/objects |
| Direct/pooled memory usage | Tìm retained storage và pool footprint |
| Số component của composite | Phát hiện overhead do phân mảnh |
| p95/p99 latency | Đo trải nghiệm khi tải cao |
| Throughput bytes/s, requests/s | Xác nhận tốc độ xử lý |
| EventLoop lag | Phát hiện callback blocking/CPU tăng |
| `Channel.isWritable()`, pending outbound bytes | Theo dõi slow consumer |
| TLS on/off | Kiểm tra tác động mã hóa tới số copy |
| Leak warnings và refCnt tests | Tránh tối ưu gây memory bug |

Leak detector `ADVANCED`/`PARANOID` cũng có overhead; benchmark hiệu năng cần dùng cấu hình instrumentation tương đương giữa hai lần đo.

## 19. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Hướng khắc phục |
| --- | --- | --- |
| Slice không còn đọc được sau callback | Parent đã auto-release | Retained view hoặc copy |
| `IllegalReferenceCountException` khi echo | Không retain inbound trước outbound | `msg.retain()` theo ownership |
| Bộ nhớ tăng dù không copy | Retained slice giữ parent buffer lớn | Snapshot nhỏ, giới hạn lifetime |
| Composite đọc dữ liệu hỏng | Release riêng component đã chuyển owner | Release qua composite |
| Composite thiếu data | WriterIndex chưa được cập nhật | `addComponents(true, ...)` và test |
| CPU tăng do component count | Nhiều vùng quá nhỏ | Consolidate có kiểm soát |
| Consumer đòi NIO buffer liên tục | Composite nhiều vùng | `nioBuffers()` hoặc copy thích hợp |
| TCP request bị chia thành nhiều mảnh | Không có framing | Decoder có giới hạn size |
| TLS làm copy tăng | Ciphertext khác plaintext | Chấp nhận biến đổi, benchmark TLS |
| `FileRegion` lỗi trên đường TLS | Transport không hỗ trợ sendfile trực tiếp | Chunked fallback |
| Client chậm làm outbound queue đầy | Không có backpressure | Giới hạn queue/pause producer |
| Leak khi task async cancel | Retained owner chưa release | Cleanup ở cancel/shutdown |
| Benchmark không thấy lợi ích | Bottleneck ở TLS/DB/CPU, không ở copy | Profile lại đoạn tốn thời gian |
| Gọi `slice` rồi tuyên bố OS zero-copy | Nhầm cấp độ | Mô tả chính xác đoạn tối ưu |

## 20. Bài tập thực hành

**Bài A — aliasing.** Tạo ByteBuf chứa `"ABCDEFG"`; lấy `slice(2,3)` rồi sửa byte đầu. Kiểm tra parent đổi theo. Dùng `copy(2,3)` và chứng minh snapshot độc lập.

**Bài B — ownership.** Giữ `retainedSlice`, release parent rồi đọc view. Sau đó release child. Giải thích vì sao `slice` thường không đủ khi view sống lâu hơn owner cũ.

**Bài C — composite.** Ghép `[length32][payload]` từ hai ByteBuf. Kiểm tra `numComponents()==2` và wire bytes. Release composite; xác minh components đã được giải phóng.

**Bài D — TCP framing.** Gửi header theo hai phần, payload theo hai phần vào `EmbeddedChannel`. Decoder không phát message sớm. Gửi hai frames trong một ByteBuf và kiểm tra hai outputs có owner rõ.

**Bài E — retention.** Một parent buffer 1 MiB có retainedSlice 16 byte dùng bởi task chạy năm phút. So sánh retained view với snapshot 16 byte về CPU, memory và độ phức tạp cleanup.

**Bài F — TLS.** Vẽ đường inbound/outbound có `SslHandler`. Phân biệt bước view không copy với bước mã hóa phải tạo ciphertext. Có thể tuyên bố zero-copy end-to-end không?

**Bài G — FileRegion.** So sánh gửi file lớn qua `DefaultFileRegion` với streaming chunks dưới TLS. Nêu điều kiện OS/transport, resource lifecycle, backpressure và fallback.

**Bài H — benchmarking.** So sánh frame encoder dùng composite 2 components, composite 128 components và copy vào buffer liên tục. Đo allocation, CPU, throughput, p99 theo nhiều payload sizes.

**Bài I — async ownership.** Một worker giữ `retainedDuplicate` nhưng task bị hủy trước khi chạy. Thiết kế cơ chế release đúng một lần cho success, exception, reject, cancel, shutdown và close.

## 21. Checklist review zero-copy

- [ ] Phân biệt ByteBuf view zero-copy, gathering I/O và sendfile.
- [ ] Không khẳng định end-to-end zero-copy khi chưa có đo đạc.
- [ ] `slice/duplicate` chỉ được dùng khi owner gốc còn sống.
- [ ] `retainedSlice/readRetainedSlice` có owner và release tương ứng.
- [ ] `copy` được cân nhắc khi snapshot nhỏ cần sống lâu.
- [ ] `CompositeByteBuf` có ownership và writerIndex đúng.
- [ ] Không release riêng component sau khi composite đã sở hữu.
- [ ] Không giả định `nioBuffer()` luôn trả view không copy.
- [ ] TCP có decoder xử lý partial frame và giới hạn length.
- [ ] Decoder không release cumulation tùy tiện, không block EventLoop.
- [ ] Pooled/direct memory được quản lý bằng `refCnt`.
- [ ] TLS/compression/charset được xét đến khi đánh giá số copy.
- [ ] `FileRegion` chỉ dùng với đường transport hỗ trợ và fallback rõ.
- [ ] Outbound có bounded queue, backpressure và timeout.
- [ ] Async task có cleanup khi reject/cancel/shutdown.
- [ ] `EmbeddedChannel` test đúng aliasing, framing và ownership.
- [ ] Performance benchmark với workload thật, không chỉ tính số lệnh copy.

## 22. Tài liệu tham khảo

- [Netty ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — `slice`, `retainedSlice`, `duplicate`, `copy`, `nioBuffers`.
- [Netty CompositeByteBuf API](https://netty.io/4.1/api/io/netty/buffer/CompositeByteBuf.html) — components, ownership và `addComponents`.
- [Netty Unpooled API](https://netty.io/4.1/api/io/netty/buffer/Unpooled.html) — `wrappedBuffer`, `copiedBuffer`.
- [Netty ByteBufAllocator API](https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html) — heap/direct/composite allocation.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — cumulation và decode.
- [Netty FileRegion API](https://netty.io/4.1/api/io/netty/channel/FileRegion.html) — file transfer path.
- [Netty DefaultFileRegion API](https://netty.io/4.1/api/io/netty/channel/DefaultFileRegion.html) — file region implementation.
- [Netty ChunkedWriteHandler API](https://netty.io/4.1/api/io/netty/handler/stream/ChunkedWriteHandler.html) — stream theo chunk.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit test pipeline.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ownership, retain/release.
- [Java GatheringByteChannel API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/GatheringByteChannel.html) — gathering writes.

**Kết luận:** Zero-copy ở mức `ByteBuf` giúp **tạo view và ghép nhiều vùng dữ liệu mà không nhất thiết copy payload ở bước đó**; nó không bảo đảm toàn bộ TCP/TLS/socket path không sao chép. `slice`, `retainedSlice` và `CompositeByteBuf` hữu ích khi data đủ lớn và lifetime được quản lý tốt, nhưng decoder có thể copy ở cumulation, TLS phải biến đổi plaintext, transport/OS có giới hạn và client chậm vẫn giữ outbound memory. Hãy ưu tiên correctness, reference counting, backpressure và benchmark trước khi kết luận một giải pháp nhanh hơn. Các ví dụ theo API Netty 4.x; vòng Content QA chuyên môn và kiểm thử tích hợp thuộc bước khác của quy trình.
