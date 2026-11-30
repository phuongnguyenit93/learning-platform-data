# ByteBuf khác ByteBuffer ở mô hình truy cập dữ liệu

Trong Java NIO, `java.nio.ByteBuffer` tổ chức việc đọc và ghi quanh **một con trỏ `position` và một giới hạn `limit`**. Khi ghi xong rồi muốn đọc dữ liệu vừa ghi, ta thường phải gọi `flip()` để chuyển từ chế độ ghi sang chế độ đọc. Ngược lại, `io.netty.buffer.ByteBuf` của Netty dùng **hai chỉ số độc lập**: `readerIndex` và `writerIndex`. Chương trình có thể đọc phần dữ liệu đã ghi và tiếp tục ghi thêm dữ liệu mà **không cần `flip()`**.

Khác biệt này không chỉ giúp code ngắn hơn. Nó quyết định cách xây dựng **codec TCP**, đọc frame bị phân mảnh, quản lý bộ nhớ, giao dữ liệu giữa các handler và xử lý bất đồng bộ trong `ChannelPipeline`. Nếu áp thói quen dùng `ByteBuffer` sang `ByteBuf` một cách máy móc, bạn dễ đọc nhầm vùng chưa ghi, mất dữ liệu khi điều chỉnh chỉ số hoặc gây lỗi reference counting.

Bài thuộc chương **ByteBuf**, trong module `RUNTIME_NETWORK_ENGINE_NETTY`, phục vụ mục tiêu xây dựng client/server mạng bất đồng bộ; hiểu `EventLoop`, `Channel`, handler, codec và transport TCP/UDP; thực hành `ByteBuf`, quản lý tham chiếu, backpressure, TLS và kiểm thử `EmbeddedChannel` mà không chặn event loop.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả chính xác mô hình `position/limit/capacity` của `ByteBuffer` và `readerIndex/writerIndex/capacity/maxCapacity` của `ByteBuf`.
2. Giải thích tại sao `ByteBuffer` thường cần `flip()`, `clear()` và `compact()`, còn `ByteBuf` cho phép đọc/ghi xen kẽ với hai index.
3. Phân biệt API **tương đối** (`readByte`, `writeInt`) và **tuyệt đối** (`getByte`, `setInt`); chỉ ra API nào làm thay đổi index.
4. Đọc một bản ghi length-prefix bị chia thành nhiều lần nhận mà không nhầm “socket readable” với “frame đã đủ”.
5. Hiểu ranh giới giữa `capacity`, vùng bytes đã ghi, vùng bytes còn đọc được và vùng trống còn ghi được.
6. Chọn `slice`, `retainedSlice`, `duplicate` hoặc `copy`, đồng thời kiểm soát vòng đời reference-counted memory.
7. Chuyển dữ liệu giữa `ByteBuf` và `ByteBuffer` khi thật sự cần tương tác với Java NIO/API bên ngoài, không giả định chia sẻ bộ nhớ và index như nhau.
8. Viết bài test `EmbeddedChannel` cho decoder length-prefix với dữ liệu phân mảnh và gộp khung.

**Tiền đề:** Java căn bản, khái niệm buffer byte, TCP là dòng byte, Netty pipeline và EventLoop. Ví dụ dùng API Netty 4.x; phần test dùng JUnit 5.

## 2. Mô hình truy cập của Java NIO ByteBuffer

Một `ByteBuffer` có ba thuộc tính nền tảng:

- **`capacity`**: kích thước chứa tối đa của buffer; cố định đối với instance `ByteBuffer` thông thường.
- **`position`**: vị trí mà thao tác **relative** tiếp theo sẽ đọc hoặc ghi.
- **`limit`**: ranh giới trên (exclusive) của vùng thao tác hiện tại; `position <= limit <= capacity`.

Ngoài ra, `ByteBuffer` có **mark** tùy chọn để `reset()` quay lại vị trí đã đánh dấu.

~~~text
ByteBuffer.allocate(8), ban đầu:

index       0 1 2 3 4 5 6 7
storage    [_ _ _ _ _ _ _ _]
           ^               ^
        position=0        capacity=8
limit=8

Sau put('A'), put('B'), put('C'):

index       0 1 2 3 4 5 6 7
storage    [A B C _ _ _ _ _]
                 ^
             position=3
limit=8 (đang chuẩn bị ghi thêm)

Sau flip():

index       0 1 2 3 4 5 6 7
storage    [A B C _ _ _ _ _]
           ^     ^
      position=0 limit=3

Sau get():

index       0 1 2 3 4 5 6 7
storage    [A B C _ _ _ _ _]
             ^   ^
       position=1 limit=3
~~~

Điểm cần nhớ: **`position` không có một nghĩa cố định là “đã đọc tới đâu”**. Khi ứng dụng đang ghi, `position` chỉ vị trí ghi tiếp theo; sau `flip()` nó trở thành vị trí đọc tiếp theo.

### 2.1. Chu trình put → flip → get → compact

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public final class NioBufferWalkthrough {
    public static void main(String[] args) {
        ByteBuffer b = ByteBuffer.allocate(8);

        b.put("ABC".getBytes(StandardCharsets.US_ASCII));
        System.out.printf("write: pos=%d lim=%d cap=%d%n",
            b.position(), b.limit(), b.capacity());  // 3, 8, 8

        b.flip(); // limit=3, position=0: chuyển sang đọc.
        System.out.printf("read:  pos=%d lim=%d%n",
            b.position(), b.limit());                 // 0, 3

        byte first = b.get();                          // 'A'
        System.out.println((char) first);             // A

        b.compact(); // Dời 'B','C' về đầu, pos=2, lim=8.
        b.put((byte) 'D'); // Lúc này storage chứa B,C,D ở đầu.

        b.flip();
        byte[] unread = new byte[b.remaining()];
        b.get(unread);
        System.out.println(
            new String(unread, StandardCharsets.US_ASCII)); // BCD
    }
}
~~~

Hãy phân biệt các thao tác:

| API NIO | Thay đổi |
| --- | --- |
| `put(value)` | Ghi tại position hiện tại, tăng position |
| `get()` | Đọc tại position hiện tại, tăng position |
| `flip()` | `limit = position`, rồi `position = 0`; chuẩn bị đọc phần vừa ghi |
| `clear()` | `position = 0`, `limit = capacity`; chuẩn bị ghi lại, **không xóa bytes** |
| `rewind()` | `position = 0`, giữ nguyên limit; đọc lại từ đầu vùng hiện tại |
| `compact()` | Dời bytes còn lại từ position..limit về đầu; đặt position sau bytes đó, limit=capacity |
| `mark()/reset()` | Ghi nhớ và khôi phục position, khi mark còn hợp lệ |
| `remaining()` | `limit - position`, có nghĩa khác nhau theo chế độ đọc/ghi |
| `get(index)/put(index, value)` | Truy cập tuyệt đối; không thay đổi position |

**Nhược điểm thường thấy trong parser bất đồng bộ:** khi một frame chưa đủ, người lập trình phải quản lý cẩn thận các lần `flip`/`compact` và vùng chưa đọc. Quên một lần flip hoặc compact có thể làm parser đọc nhầm bytes cũ, ghi đè dữ liệu chưa xử lý hoặc gặp `BufferUnderflowException`/`BufferOverflowException`.

## 3. Mô hình truy cập của Netty ByteBuf

`ByteBuf` dùng **hai con trỏ độc lập** thay vì một position dùng cho cả hai hướng:

- **`readerIndex`**: byte kế tiếp được đọc bằng API relative như `readByte()` hoặc `readInt()`.
- **`writerIndex`**: byte kế tiếp được ghi bằng API relative như `writeByte()`, `writeInt()` hoặc `writeBytes(...)`.
- **`capacity()`**: dung lượng hiện tại của bộ đệm.
- **`maxCapacity()`**: giới hạn trên mà buffer có thể tăng tới, tùy implementation/allocator.

Các bất biến quan trọng:

~~~text
0 <= readerIndex <= writerIndex <= capacity <= maxCapacity

          bytes đã đọc     bytes có thể đọc           vùng còn có thể ghi
       +----------------+----------------------+----------------------+
index  0              readerIndex          writerIndex          capacity
       |<--- consumed -->|<----- readable ---->|<------ writable ---->|

readableBytes() = writerIndex - readerIndex
writableBytes() = capacity - writerIndex
~~~

`readableBytes()` trả về lượng byte **đã ghi nhưng chưa được tiêu thụ bởi readerIndex**. `writableBytes()` trả lượng byte trống từ writerIndex đến capacity hiện tại; nếu buffer cho phép tăng dung lượng, ghi thêm có thể kích hoạt mở rộng capacity.

### 3.1. Đọc và ghi xen kẽ không cần flip()

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class NettyBufferWalkthrough {
    public static void main(String[] args) {
        ByteBuf b = Unpooled.buffer(8, 32);
        try {
            b.writeBytes("ABC".getBytes(StandardCharsets.US_ASCII));
            // readerIndex=0, writerIndex=3, capacity=8.
            System.out.printf("r=%d w=%d cap=%d%n",
                b.readerIndex(), b.writerIndex(), b.capacity());

            byte first = b.readByte(); // 'A'; readerIndex=1.
            System.out.println((char) first);

            b.writeByte('D');          // writerIndex=4; KHÔNG cần flip().
            // Phần còn đọc: B, C, D. readerIndex=1, writerIndex=4.
            System.out.println(b.readableBytes()); // 3

            byte[] unread = new byte[b.readableBytes()];
            b.readBytes(unread);       // readerIndex=4.
            System.out.println(
                new String(unread, StandardCharsets.US_ASCII)); // BCD
        } finally {
            b.release(); // Không dùng b tiếp sau khi refCnt về 0.
        }
    }
}
~~~

Trong ví dụ này, `readerIndex` đã đi từ 0 → 1 → 4, còn `writerIndex` đi từ 0 → 3 → 4. Hai chỉ số không có bước “đổi chế độ”, nên lập trình viên có thể thêm bytes đến từ TCP trong khi vẫn còn phần cũ chưa được xử lý.

### 3.2. Bảng đối chiếu nhanh

| Nhu cầu | `ByteBuffer` | `ByteBuf` |
| --- | --- | --- |
| Vị trí đọc kế tiếp | `position` khi ở chế độ đọc | `readerIndex` |
| Vị trí ghi kế tiếp | `position` khi ở chế độ ghi | `writerIndex` |
| Giới hạn đọc | `limit` khi ở chế độ đọc | Mặc định `writerIndex` đối với API `read...` |
| Lượng byte chưa đọc | `remaining()` ở chế độ đọc | `readableBytes()` |
| Chỗ trống ghi ngay | `remaining()` ở chế độ ghi | `writableBytes()` |
| Chuyển từ ghi sang đọc | Thường cần `flip()` | **Không cần flip** |
| Giữ phần chưa đọc để ghi tiếp | Thường `compact()` | Có thể ghi tiếp nếu còn capacity, hoặc `discardReadBytes()` khi cần |
| Đọc một byte và tiến con trỏ | `get()` | `readByte()` |
| Ghi một byte và tiến con trỏ | `put(value)` | `writeByte(value)` |
| Đọc tuyệt đối | `get(index)` | `getByte(index)` |
| Ghi tuyệt đối | `put(index, value)` | `setByte(index, value)` |
| Dung lượng | `capacity()` cố định cho instance | `capacity()` hiện tại, `maxCapacity()` là giới hạn có thể tăng |
| Quản lý memory trong Netty | Không theo Netty refCnt | Nhiều `ByteBuf` dùng `refCnt()`, `retain()`, `release()` |

**Không tương đương 1:1:** `ByteBuffer.remaining()` phụ thuộc mode mà bạn đang dùng; một `ByteBuf` đồng thời cung cấp cả `readableBytes` và `writableBytes`. Vì vậy đừng viết các wrapper chuyển đổi chỉ bằng cách thay tên method.

## 4. Truy cập tương đối và tuyệt đối

Trên `ByteBuf`, hai nhóm API quan trọng nhất là **read/write** và **get/set**.

### 4.1. Relative: read và write thay đổi index

~~~java
ByteBuf b = Unpooled.buffer(16);
try {
    b.writeInt(0x01020304); // writerIndex: 0 -> 4.
    b.writeByte(0x7F);      // writerIndex: 4 -> 5.

    int header = b.readInt(); // readerIndex: 0 -> 4.
    byte marker = b.readByte(); // readerIndex: 4 -> 5.
    // readableBytes() == 0, nhưng bytes chưa tự động bị xóa.
} finally {
    b.release();
}
~~~

`writeInt` mặc định sử dụng thứ tự byte big-endian theo hợp đồng thao tác thông thường; nếu protocol cần little-endian, dùng API `writeIntLE`/`readIntLE` cho trường tương ứng.

**Quy tắc:** `readInt()` cần ít nhất 4 bytes **có thể đọc**; nếu không đủ có thể ném `IndexOutOfBoundsException`. Đừng gọi `readInt()` chỉ vì socket báo readable hoặc `ByteBuf.isReadable()` đúng; một byte readable vẫn không đủ 4-byte header.

### 4.2. Absolute: get và set không thay đổi index

~~~java
ByteBuf b = Unpooled.buffer(8);
try {
    b.writeBytes(new byte[]{10, 20, 30});
    int beforeRead = b.readerIndex();   // 0
    int beforeWrite = b.writerIndex();  // 3

    byte second = b.getByte(1);         // 20
    b.setByte(1, 99);                   // Sửa byte đã tồn tại.

    assert beforeRead == b.readerIndex();
    assert beforeWrite == b.writerIndex();
    assert second == 20;
    assert b.getByte(1) == 99;
} finally {
    b.release();
}
~~~

`getByte(index)` và `setByte(index, value)` truy cập theo **absolute index** mà không tăng reader/writer index. Đây là điểm tiện lợi khi parser cần nhìn trước một header (peek) hoặc sửa lại trường độ dài sau khi ghi payload.

**Cảnh báo:** `setByte` **không tăng `writerIndex`**. Nếu bạn dùng `setByte(5, ...)` khi `writerIndex=3`, byte vừa set vẫn **không nằm trong vùng readable** theo API relative. Việc cố ý thay `writerIndex` để mở vùng dữ liệu chưa được khởi tạo là nguy hiểm, đặc biệt khi memory được tái sử dụng. Hãy dùng `write...` cho bytes mới, `set...` khi sửa bytes đã ghi.

### 4.3. Bảng API thường dùng

| API | Có thay `readerIndex`? | Có thay `writerIndex`? | Mục đích |
| --- | --- | --- | --- |
| `readByte()`, `readInt()` | Có | Không | Tiêu thụ dữ liệu |
| `readBytes(byte[])` | Có | Không | Sao chép bytes từ vùng readable ra mảng |
| `skipBytes(n)` | Có | Không | Bỏ qua n bytes đã có |
| `writeByte(v)`, `writeInt(v)` | Không | Có | Ghi dữ liệu mới |
| `writeBytes(byte[])` | Không | Có | Ghi liên tiếp nhiều bytes |
| `getByte(i)`, `getInt(i)` | Không | Không | Đọc tuyệt đối, không tiêu thụ |
| `setByte(i, v)`, `setInt(i, v)` | Không | Không | Sửa bytes tại chỉ số tuyệt đối |
| `markReaderIndex()` | Không ngay | Không | Đánh dấu điểm đọc |
| `resetReaderIndex()` | Khôi phục | Không | Quay về mark đã lưu |
| `readerIndex(i)` | Đặt trực tiếp | Không | Điều chỉnh bằng chủ ý và kiểm tra index |
| `writerIndex(i)` | Không | Đặt trực tiếp | Điều chỉnh bằng chủ ý; cần bảo đảm dữ liệu hợp lệ |
| `clear()` | Đặt về 0 | Đặt về 0 | Xem buffer như rỗng; không xóa nội dung |
| `discardReadBytes()` | Thường về 0 | Giảm theo số byte đã đọc | Dời phần chưa đọc về đầu, có thể tốn chi phí sao chép |

`ByteBuf` còn nhiều hàm chuyên biệt như `readUnsignedByte`, `readShortLE`, `readLong`, `readSlice`, `readRetainedSlice` và các dạng truy cập theo charset. Khi xây dựng codec, hãy đọc đúng kích thước, signed/unsigned và byte order của wire format.

## 5. Walkthrough chỉ số từng bước

Giả sử một `ByteBuf` có capacity 12 và ban đầu rỗng. Thực hiện:

~~~java
ByteBuf b = Unpooled.buffer(12);
try {
    b.writeBytes(new byte[]{'A', 'B', 'C', 'D'});
    b.readByte();
    b.readByte();
    b.writeBytes(new byte[]{'E', 'F'});
    byte peek = b.getByte(2);
    // ...
} finally {
    b.release();
}
~~~

| Bước | `readerIndex` | `writerIndex` | `readableBytes` | Vùng readable |
| --- | ---: | ---: | ---: | --- |
| Ban đầu | 0 | 0 | 0 | Rỗng |
| `writeBytes(ABCD)` | 0 | 4 | 4 | ABCD |
| `readByte()` → A | 1 | 4 | 3 | BCD |
| `readByte()` → B | 2 | 4 | 2 | CD |
| `writeBytes(EF)` | 2 | 6 | 4 | CDEF |
| `getByte(2)` → C | 2 | 6 | 4 | CDEF, không đổi index |

Đồ họa sau bước cuối:

~~~text
index:         0   1   2   3   4   5   6   7   8   9  10  11
bytes:         A   B   C   D   E   F   .   .   .   .   .   .
               |_______|   |_____________|   |_________________|
               đã đọc         readable             writable

readerIndex = 2
writerIndex = 6
capacity = 12
~~~

**Điểm quyết định:** Hai byte A, B đã được đọc **vẫn có thể nằm trong memory**. `readerIndex=2` chỉ khiến những byte đó không còn là một phần của vùng readable. Netty không tự xóa dữ liệu đã đọc để bảo vệ bí mật; nếu có yêu cầu bảo mật nhạy cảm, thiết kế chính sách xóa dữ liệu/giải phóng phù hợp.

## 6. Dung lượng hiện tại và khả năng tăng của ByteBuf

Một `ByteBuffer.allocate(8)` có capacity cố định 8. Muốn chứa nhiều hơn, ứng dụng thường phải tạo buffer khác, copy bytes chưa xử lý và tiếp tục ghi. Với nhiều implementation của `ByteBuf`, buffer có thể tự **mở rộng capacity trong giới hạn `maxCapacity`** khi cần ghi.

~~~java
ByteBuf b = Unpooled.buffer(4, 32);
try {
    System.out.println(b.capacity());     // 4
    System.out.println(b.maxCapacity());  // 32

    b.writeBytes(new byte[10]); // Có thể tự tăng capacity.
    System.out.println(b.writerIndex());  // 10
    System.out.println(b.readableBytes()); // 10

    // Không giả định capacity mới bằng chính xác 10:
    // Netty có thể dùng chính sách tăng dung lượng.
    assert b.capacity() >= 10;
} finally {
    b.release();
}
~~~

**Không phải mọi ByteBuf đều mở rộng được.** Slice có thể có capacity giới hạn; buffer đọc-only hoặc một implementation đặc biệt có quy tắc riêng. Ghi quá `maxCapacity` có thể thất bại. Đừng giả định có quyền cấp phát vô hạn vì thấy `writeBytes` chạy được với payload nhỏ.

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `capacity()` | Số bytes có thể chứa trong vùng memory hiện tại |
| `maxCapacity()` | Giới hạn capacity theo buffer/allocator |
| `writableBytes()` | Số bytes có thể ghi trước khi cần mở rộng |
| `maxWritableBytes()` | Số bytes có thể ghi thêm xét tới maxCapacity |
| `ensureWritable(n)` | Bảo đảm còn chỗ cho ít nhất n bytes hoặc thất bại |
| `isReadable()` | Có ít nhất một byte từ readerIndex đến writerIndex |
| `isWritable()` | Có chỗ ghi tại capacity hiện tại; không bảo đảm số byte bất kỳ sẽ vừa |
| `readableBytes()` | Lượng byte ứng dụng có thể đọc ngay |

**Phân biệt với backpressure:** `ByteBuf.isWritable()` hỏi vùng **memory buffer** còn chỗ trống. `Channel.isWritable()` hỏi trạng thái khả năng ghi của **Channel** theo cơ chế outbound queue/watermarks. Một buffer còn trống không có nghĩa socket hoặc client đang đọc đủ nhanh.

### 6.1. Allocator, pooled và direct memory

Netty thường cấp phát ByteBuf qua `ByteBufAllocator`, ví dụ:

~~~java
ByteBuf buf = ctx.alloc().buffer(1024);
try {
    // Xử lý dữ liệu trong callback hoặc chủ động quản lý ownership.
} finally {
    buf.release();
}
~~~

Đoạn trên **chỉ phù hợp khi chính callback còn sở hữu buffer tới lúc finally**. Nếu đã chuyển buffer vào `ctx.writeAndFlush(buf)` hoặc `ctx.fireChannelRead(buf)`, quyền sở hữu đã được bàn giao và **không được release lại** trong finally.

- **Heap ByteBuf:** thường có dữ liệu ở heap; khi `hasArray()` true, có thể dùng `array()`, `arrayOffset()` với kiểm tra index. Không phải mọi ByteBuf đều có array khả dụng.
- **Direct ByteBuf:** dữ liệu ở vùng direct memory; thuận lợi cho một số đường I/O native nhưng không đồng nghĩa mọi thao tác nhanh hơn.
- **Pooled ByteBuf:** allocator có thể tái sử dụng vùng memory để giảm overhead cấp phát; cần giải phóng reference đúng thời điểm.
- **Unpooled ByteBuf:** hữu ích cho ví dụ, test hoặc tình huống phù hợp; vẫn có thể reference-counted và yêu cầu `release()`.

`ByteBuffer` cũng có `allocateDirect` nên **“ByteBuf khác ByteBuffer vì ByteBuf off-heap” là kết luận sai**. Điểm phân biệt cốt lõi ở bài này là mô hình chỉ số truy cập; pooling/reference counting là đặc điểm Netty bổ sung cần hiểu.

## 7. clear, discardReadBytes và compact: giống tên, khác tác dụng

Một thói quen sai là dùng `clear()` của `ByteBuf` để “dọn phần đã đọc”. Với `ByteBuf`, `clear()` đặt **cả readerIndex và writerIndex về 0**, nghĩa là mọi dữ liệu cũ không còn ở vùng readable theo index. Nó không xóa memory và có thể khiến bạn **mất vị trí phần dữ liệu đang chờ** nếu gọi sai lúc.

### 7.1. Khi còn bytes chưa đọc

~~~text
Trước:
  memory:       A B C D E F . .
  readerIndex:      2
  writerIndex:              6
  readable:     C D E F

Sau discardReadBytes():
  memory:       C D E F ? ? . .
  readerIndex: 0
  writerIndex:         4
  readable:     C D E F
~~~

`discardReadBytes()` dịch chuyển vùng chưa đọc về đầu và điều chỉnh indices. Nó có thể **copy bytes**, vì thế không nên gọi sau mỗi lần đọc một byte theo thói quen. Ngoài ra, nếu có view/slice khác chia sẻ storage, thao tác di chuyển dữ liệu có thể làm giả định về offset/nội dung của view trở nên sai. Hãy quản lý derived buffers thận trọng.

So sánh với `ByteBuffer.compact()`:

| Sau khi đã tiêu thụ một phần | `ByteBuffer` | `ByteBuf` |
| --- | --- | --- |
| Giữ bytes chưa đọc và chuẩn bị ghi tiếp | `compact()` từ vùng `position..limit`, đặt position sau bytes còn lại | Thường có thể `write...` tiếp nếu còn chỗ; nếu muốn thu hồi prefix đã đọc có thể `discardReadBytes()` |
| Không còn dữ liệu cần giữ | `clear()` để quay về chế độ ghi | `clear()` để đặt readerIndex=writerIndex=0 |
| Đọc lại từ đầu dữ liệu hiện tại | `rewind()` tùy limit | Có thể điều chỉnh `readerIndex` về vị trí hợp lệ, hoặc `resetReaderIndex` về mark |
| Chi phí sao chép | `compact()` có thể di chuyển bytes | `discardReadBytes()` có thể di chuyển bytes; không bắt buộc nếu còn writable capacity |

**Quy tắc thực hành:** ưu tiên để decoder có trách nhiệm quản lý phần frame dở; không tự `clear` hoặc `discardReadBytes` trên buffer do Netty/decoder khác đang sở hữu.

## 8. Mark/reset và đọc thử một frame chưa đủ

Với một giao thức TCP có khung:

~~~text
[4 byte length big-endian][payload UTF-8]
00 00 00 05 | H E L L O
~~~

Giả sử TCP mới đưa đến `00 00 00 05 48 45`: đủ header nhưng thiếu ba byte của `HELLO`.

### 8.1. Cách sai: đọc header rồi “đợi” trong handler

~~~java
// Không dùng kiểu này trong Netty EventLoop.
int length = in.readInt();
while (in.readableBytes() < length) {
    Thread.sleep(10); // SAI: chặn EventLoop, byte mới không được xử lý kịp.
}
~~~

Sai ở hai điểm: dữ liệu từ socket chưa chắc đã được đưa vào chính object `in` đang giữ và việc chặn callback khiến EventLoop không thể tiếp tục xử lý các Channel khác. **Readiness không có nghĩa một request đã đầy đủ.**

### 8.2. Mô hình đúng: giữ trạng thái và đợi event tiếp theo

Có hai cách phổ biến:

1. Dùng decoder có sẵn như `LengthFieldBasedFrameDecoder` để tích lũy bytes, giới hạn kích thước và phát frame khi đủ.
2. Tự viết `ByteToMessageDecoder`, tận dụng cơ chế cumulation của Netty, kiểm tra `readableBytes()` rồi chỉ đọc khi đủ. Khi cần đọc thử header mà payload chưa đến, dùng `markReaderIndex()/resetReaderIndex()`.

Đoạn decoder bên dưới trình bày cách 2 cho mục đích học tập.

## 9. Ví dụ decoder hoàn chỉnh: 4-byte length-prefix

`ByteToMessageDecoder` quản lý vùng bytes chưa đủ giữa các lần `channelRead` và gọi `decode(...)` khi có dữ liệu mới. Bạn không cần tự gọi `flip()`. Quan trọng: decoder không được tiêu thụ nửa frame rồi mất phần còn lại.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class LengthPrefixedStringDecoder
        extends ByteToMessageDecoder {

    private static final int MAX_PAYLOAD_BYTES = 4096;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

        // Chưa đủ 4-byte header: không tiến readerIndex.
        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        // Đọc thử header; nếu thiếu payload thì quay lại điểm đánh dấu.
        in.markReaderIndex();
        int payloadLength = in.readInt();

        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + payloadLength);
        }

        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Đủ cả frame. readCharSequence tiến readerIndex theo số bytes.
        // Chuyển thành String, không giữ reference đến cumulation ByteBuf.
        String message = in.readCharSequence(
            payloadLength, StandardCharsets.UTF_8).toString();

        out.add(message);
    }
}
~~~

### 9.1. Giải thích từng bước và chỉ số

Giả sử `in` nhận `00 00 00 05 48 45` (header + `HE`):

1. `in.readableBytes() == 6` nên đủ 4 bytes header.
2. `markReaderIndex()` nhớ readerIndex ban đầu, giả sử 0.
3. `readInt()` đọc giá trị 5, tăng readerIndex từ 0 lên 4.
4. Chỉ còn 2 bytes readable, nhỏ hơn 5.
5. `resetReaderIndex()` đưa readerIndex về 0: giữ cả header và payload đang dở để đọc lại lần sau.
6. `decode` kết thúc **ngay**, trả quyền điều khiển cho EventLoop. Khi TCP đưa thêm bytes, Netty gọi decoder tiếp.

Khi nhận thêm `LLO`, vùng readable đủ `[header][HELLO]`:

1. Decoder đọc lại header 5.
2. Kiểm tra đủ 5 bytes payload.
3. `readCharSequence(5, UTF_8)` đọc đúng phần payload và tăng readerIndex.
4. `out.add("HELLO")` phát **một message String** tới handler tiếp theo.
5. `ByteToMessageDecoder` xử lý vùng còn lại/cumulation theo cơ chế của Netty.

Nếu có thêm frame ngay sau đó trong cùng một đợt đọc, Netty có thể gọi `decode` thêm để phát message kế tiếp.

**Lưu ý:** decoder sử dụng `String` nên không phát một `ByteBuf` cần transfer ownership. Nếu bạn phát `ByteBuf` dưới dạng zero-copy view, phải theo đúng hợp đồng sở hữu của `ByteToMessageDecoder`; xem mục 10.

### 9.2. Decoder có sẵn thường tốt hơn tự viết

Cho khung 4-byte length-prefix tương ứng, Netty có sẵn:

~~~java
ch.pipeline().addLast("frame",
    new LengthFieldBasedFrameDecoder(
        4100, // maxFrameLength: 4 byte header + tối đa 4096 byte payload
        0,    // lengthFieldOffset
        4,    // lengthFieldLength
        0,    // lengthAdjustment
        4     // initialBytesToStrip: bỏ 4 byte header
    ));
ch.pipeline().addLast("utf8",
    new StringDecoder(StandardCharsets.UTF_8));
~~~

`LengthFieldBasedFrameDecoder` mặc định đọc length big-endian theo cấu hình thông thường. Tham số `maxFrameLength` đếm **toàn frame**, trong khi `MAX_PAYLOAD_BYTES` của decoder tự viết chỉ giới hạn **payload**. Hai giới hạn này khác đơn vị tính 4 byte; phải kiểm tra rõ ràng để tránh chấp nhận frame vượt hạn mức.

### 9.3. ByteBuf không làm TCP giữ message boundaries

Một điểm dễ hiểu sai: có `readerIndex`/`writerIndex` **không tự động** khiến một `ByteBuf` chứa đúng một frame. TCP có thể chia/gộp byte tùy thời điểm đọc, buffer allocator và kernel. Cần protocol framing rõ ràng. `ByteBuf` chỉ giúp theo dõi vùng bytes đã ghi/chưa đọc; decoder mới quyết định **khi nào có message hoàn chỉnh**.

## 10. slice, duplicate, copy và reference counting

`ByteBuffer` có `slice()`/`duplicate()` để tạo view chia sẻ storage với position/limit độc lập. `ByteBuf` cũng có các thao tác tạo view, nhưng kèm **quy tắc reference counting** cần được hiểu chính xác.

| API ByteBuf | Chia sẻ storage? | Có copy bytes? | Ý nghĩa quản lý vòng đời |
| --- | --- | --- | --- |
| `slice(index, length)` | Có | Không | View thường **không tăng refCnt**; không sử dụng sau khi vùng memory gốc được release |
| `readSlice(length)` | Có | Không | View của vùng readable và tăng readerIndex của nguồn; thường không tăng refCnt |
| `retainedSlice(index, length)` | Có | Không | Tạo view giữ thêm một reference; bên nhận phải release |
| `readRetainedSlice(length)` | Có | Không | Tăng readerIndex và giữ thêm một reference cho view; bên nhận phải release |
| `duplicate()` | Có | Không | View có reader/writer index riêng, không tự giữ thêm reference |
| `retainedDuplicate()` | Có | Không | Duplicate đồng thời giữ thêm reference cho ownership mới |
| `copy(index, length)` | Không | Có | Một bộ đệm **độc lập** với bộ nhớ riêng, phải quản lý/release riêng |

**Các view chia sẻ nội dung:** thay đổi một byte trong view có thể thay đổi byte tương ứng của parent, dù readerIndex/writerIndex của mỗi view có thể khác. Một view không đồng nghĩa có vùng memory độc lập.

### 10.1. Ví dụ retainedSlice an toàn khi giữ lâu hơn parent

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class RetainedSliceExample {
    public static void main(String[] args) {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFG", StandardCharsets.US_ASCII);

        // Một reference được giữ thêm cho slice.
        ByteBuf retained = parent.retainedSlice(2, 3); // "CDE"
        try {
            parent.release(); // Bỏ ownership của parent.
            System.out.println(
                retained.toString(StandardCharsets.US_ASCII)); // CDE
        } finally {
            retained.release(); // Bỏ ownership của slice.
        }
    }
}
~~~

Trong ví dụ này, `retainedSlice` giữ vùng memory còn sống sau khi parent đã nhả một reference. Nếu chỉ dùng `slice(2,3)` rồi parent `release()` làm refCnt xuống 0, tiếp tục truy cập slice có thể gây `IllegalReferenceCountException`.

**Đừng release tùy tiện hai lần:** số lần `retain` và `release` phải khớp với quyền sở hữu đã thực sự được tạo và bàn giao. Với message đã chuyển cho outbound bằng `ctx.writeAndFlush(buf)`, pipeline/transport quản lý phần ownership được giao; handler không tự release cùng reference ngay sau write.

### 10.2. Khi nào cần copy?

- Khi chuyển dữ liệu cho API có thể giữ mảng bytes lâu mà không hiểu reference counting Netty.
- Khi muốn giữ một snapshot **không thay đổi** dù parent tiếp tục bị ghi.
- Khi đối tượng bị chuyển giữa các executor và lifetime khó phối hợp, trong khi payload có giới hạn nhỏ.
- Khi cần tránh tác động của `discardReadBytes()` trên những view chia sẻ cùng memory.

Copy tốn CPU/bộ nhớ; không phải lúc nào cũng tốt hơn retained view. Với payload lớn, cân nhắc zero-copy kèm ownership/timeout/cancellation rõ ràng. Đừng giữ nguyên một `ByteBuf` của handler auto-release vào task async mà không retain hoặc copy.

## 11. Chuyển dữ liệu giữa ByteBuf và ByteBuffer

Vì Netty tương tác với Java NIO và nhiều thư viện Java khác, đôi khi cần `java.nio.ByteBuffer` view của một `ByteBuf`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.ByteBuffer;

ByteBuf netty = Unpooled.wrappedBuffer(new byte[]{10, 20, 30});
try {
    ByteBuffer nioView = netty.nioBuffer(
        netty.readerIndex(), netty.readableBytes());

    int nettyReader = netty.readerIndex();
    byte value = nioView.get(); // Thay đổi position của NIO view.

    // Truy cập qua NIO view không tự thay đổi readerIndex của ByteBuf.
    assert value == 10;
    assert netty.readerIndex() == nettyReader;
} finally {
    netty.release();
}
~~~

**Hai lớp có hệ chỉ số độc lập**, kể cả khi cùng nhìn thấy một vùng memory. Ngoài ra:

- `ByteBuf.nioBuffer()` thường lấy vùng readable theo chỉ số hiện tại; `nioBuffer(index,length)` tạo một view vùng chỉ định.
- `nioBuffers()` hữu ích khi `CompositeByteBuf` gồm nhiều thành phần; `nioBufferCount()` cho biết số NIO buffers cần để mô tả nội dung.
- **Không khẳng định mọi `nioBuffer()` đều zero-copy.** Với buffer tổng hợp không liên tục hoặc implementation đặc biệt, việc tạo một NIO buffer liên tục có thể cần copy/ghép vùng dữ liệu.
- Sự tồn tại của NIO view **không cấp quyền giữ ByteBuf sau khi đã release**. Thời gian sống của memory Netty phải được quản lý trong toàn thời gian thư viện ngoài còn dùng view.
- `ByteBuf.hasArray()` có thể false đối với direct/composite buffers. Không gọi `array()` trừ khi đã kiểm tra.

### 11.1. Byte order và wire format

`ByteBuffer` có `order(ByteOrder.BIG_ENDIAN/LITTLE_ENDIAN)`. Với `ByteBuf`, nhiều method có cặp big-endian/little-endian như `readInt()` và `readIntLE()`, `writeInt()` và `writeIntLE()`.

~~~text
Giá trị: 0x01020304

Big-endian:    01 02 03 04
Little-endian: 04 03 02 01
~~~

Protocol phải định nghĩa rõ thứ tự bytes cho **từng trường số**. Nếu gửi prefix bằng `writeIntLE` nhưng decoder đọc `readInt`, chiều dài bị giải thích sai, dễ dẫn đến frame-too-large, thiếu frame hoặc lỗi bộ nhớ. Đừng dùng native byte order của CPU như mặc định giao thức nếu không có thỏa thuận rõ ràng.

## 12. ByteBuf trong ChannelPipeline: ai sở hữu dữ liệu?

Netty thường cấp phát/nhận `ByteBuf` trong transport, rồi chuyển qua pipeline. Sự thay đổi readerIndex không đồng nghĩa được phép sở hữu hoặc release buffer. **Đây là hai vấn đề độc lập**:

1. **Truy cập:** API nào tiến readerIndex/writerIndex?
2. **Vòng đời:** handler nào đang sở hữu reference và ai có trách nhiệm release?

### 12.1. Inbound handler quan sát rồi chuyển tiếp

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ByteBufObserver extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf bytes = (ByteBuf) msg;
            int n = bytes.readableBytes(); // Không tiến readerIndex.
            recordByteCount(n);            // Hàm metric do ứng dụng cung cấp.
        }
        ctx.fireChannelRead(msg); // Bàn giao ownership cho handler sau.
    }
}
~~~

**Không** làm cả `ctx.fireChannelRead(msg)` và `ReferenceCountUtil.release(msg)` cho cùng một reference. Handler sau có thể vẫn cần dữ liệu; release sai lúc sẽ tạo use-after-release.

### 12.2. Inbound handler tiêu thụ hoàn toàn buffer

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        consume(msg); // Hàm ứng dụng; không forward message này.
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

Đây là pattern khi handler quyết định **tiêu thụ hoàn toàn** một message. Nếu một nhánh gửi message sang handler khác hoặc executor, quy tắc sở hữu phải được điều chỉnh; không được giải phóng trong finally theo kiểu cố định sau khi đã bàn giao ownership.

### 12.3. SimpleChannelInboundHandler auto-release

`SimpleChannelInboundHandler<ByteBuf>` theo mặc định tự release message được xử lý sau `channelRead0`. Khi muốn echo chính ByteBuf đó, cần tạo quyền sở hữu cho outbound:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain());
}
~~~

`retain()` làm tăng reference count; outbound tiếp nhận phần ownership được gửi. Nếu bạn chỉ `ctx.writeAndFlush(msg)` rồi callback kết thúc, auto-release có thể làm buffer không còn hợp lệ khi outbound vẫn đang dùng nó.

**Nếu muốn giữ nội dung trong CompletableFuture:** copy có giới hạn hoặc giữ một reference đúng cách, rồi xử lý mọi nhánh thành công, lỗi, timeout, cancellation và Channel close.

## 13. ByteBuf, EventLoop, backpressure và bảo mật

### 13.1. ByteBuf không phải bộ điều tốc của Channel

`ByteBuf` có thể mở rộng capacity trong phạm vi maxCapacity, nhưng việc đó không có nghĩa hệ thống chịu được vô hạn request hoặc reply đang chờ gửi. Một pipeline phải có:

- Giới hạn kích thước frame (`LengthFieldBasedFrameDecoder.maxFrameLength` hoặc decoder tự viết).
- Giới hạn số message/byte in-flight theo Channel.
- Hàng đợi ứng dụng có giới hạn cho tác vụ async.
- Quan sát `Channel.isWritable()`/`channelWritabilityChanged()` và `WriteBufferWaterMark` khi gửi.
- Chính sách pause/resume producer; nếu dùng `AUTO_READ=false`, phải có đường gọi `read()` để tiếp tục.
- Timeout và huỷ, tránh giữ `ByteBuf`/retained views vô hạn.

Đừng dùng `Thread.sleep()`, vòng `while(!channel.isWritable())` hoặc `Future.get()` đồng bộ trong handler để đợi kết nối. Một EventLoop thường phục vụ nhiều Channel; callback blocking sẽ làm các Channel khác chậm theo.

### 13.2. TCP, UDP và TLS

| Trường hợp | ByteBuf được dùng thế nào? | Điều cần lưu ý |
| --- | --- | --- |
| TCP stream | Transport phát những ByteBuf chứa bytes đọc được | Không có ranh giới request, phải có frame decoder |
| UDP datagram | `DatagramPacket.content()` là ByteBuf payload | Datagram giữ ranh giới gói, sender/recipient thuộc packet; holder cũng reference-counted |
| TCP với TLS | `SslHandler` giải mã ciphertext thành plaintext trước codec ứng dụng | Không parse header plaintext trước TLS; theo dõi handshake future |
| Unix domain stream | Dữ liệu là dòng byte cục bộ tương tự TCP | Vẫn cần framing cho request; Channel/transport khác |

`channelRead()` có thể nhận `ByteBuf` thô hoặc một kiểu message khác tùy handler đứng trước. Bạn không nên ép kiểu `(ByteBuf) msg` vô điều kiện ở một vị trí có thể nhận `DatagramPacket`, `String` hoặc object đã decode.

### 13.3. Giữ dữ liệu nhạy cảm

`clear()`, `discardReadBytes()` và `release()` **không phải bảo đảm xóa sạch bí mật khỏi memory**. Buffer pooled có thể được tái sử dụng; thiết kế lưu giữ token/khóa cần cân nhắc giảm thời gian sống, tránh dump/log memory và dùng cơ chế xóa dữ liệu an toàn phù hợp yêu cầu, thay vì coi reset index là zeroization.

## 14. EmbeddedChannel test: phân mảnh và ghép frame

Bộ test JUnit 5 dưới đây sử dụng `LengthPrefixedStringDecoder` ở mục 9. Không cần TCP socket thật: `EmbeddedChannel.writeInbound(...)` đưa các mảnh `ByteBuf` vào pipeline để mô phỏng dữ liệu đến nhiều đợt.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ByteBufFramingTest {

    private static ByteBuf bytes(byte... values) {
        return Unpooled.wrappedBuffer(values);
    }

    @Test
    void splitLengthPrefixAndPayloadProducesOneMessage() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new LengthPrefixedStringDecoder());
        try {
            // Chưa đủ 4-byte header.
            assertFalse(ch.writeInbound(bytes((byte) 0, (byte) 0)));
            assertNull(ch.readInbound());

            // Header là 5, mới có byte 'H'.
            assertFalse(ch.writeInbound(bytes(
                (byte) 0, (byte) 5, (byte) 'H')));
            assertNull(ch.readInbound());

            // Thêm 4 byte payload để đủ HELLO.
            assertTrue(ch.writeInbound(bytes(
                (byte) 'E', (byte) 'L', (byte) 'L', (byte) 'O')));
            assertEquals("HELLO", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneInputProduceTwoMessages() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new LengthPrefixedStringDecoder());
        try {
            ByteBuf frames = Unpooled.buffer(32);
            frames.writeInt(2).writeBytes(
                "OK".getBytes(StandardCharsets.UTF_8));
            frames.writeInt(4).writeBytes(
                "NEXT".getBytes(StandardCharsets.UTF_8));

            assertTrue(ch.writeInbound(frames));
            assertEquals("OK", ch.readInbound());
            assertEquals("NEXT", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void absoluteGetDoesNotAdvanceReaderIndex() {
        ByteBuf b = Unpooled.buffer(8);
        try {
            b.writeInt(0x01020304);
            assertEquals(0, b.readerIndex());
            assertEquals(4, b.writerIndex());

            assertEquals(0x01020304, b.getInt(0));
            assertEquals(0, b.readerIndex()); // Absolute read.

            assertEquals(0x01020304, b.readInt());
            assertEquals(4, b.readerIndex()); // Relative read.
            assertEquals(0, b.readableBytes());
        } finally {
            b.release();
        }
    }
}
~~~

### 14.1. Giải thích kết quả test

- `writeInbound(...)` trả `false` trong hai lần đầu vì decoder **chưa phát message hoàn chỉnh** vào inbound queue của EmbeddedChannel.
- Lần thứ ba có đủ length và payload, `out.add("HELLO")` nên `writeInbound(...)` trả `true` và test đọc được đúng một `String`.
- Một buffer chứa `[len=2][OK][len=4][NEXT]` có thể phát hai String trong cùng lần đưa dữ liệu vào pipeline.
- `getInt(0)` không đổi readerIndex, còn `readInt()` tiến readerIndex đi 4 bytes.
- `finishAndReleaseAll()` dọn message còn giữ trong queue. Dữ liệu thô do decoder tiêu thụ được Netty quản lý theo hợp đồng decoder; test không tự release thêm những input buffers đã bàn giao cho `writeInbound`.

**Giới hạn:** `EmbeddedChannel` kiểm chứng logic decoder và reference ownership trên pipeline giả lập. Nó không chứng minh tốc độ mạng, cách TCP bị chia packet ngoài thực tế, phân phối Channel giữa các worker hay TLS handshake thật. Các tình huống đó cần integration test trên socket thật.

### 14.2. Bài kiểm thử bổ sung nên có

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Header có length âm | Báo lỗi frame theo policy; không cấp phát payload âm |
| Header có length vượt 4096 | Từ chối frame, không giữ memory không giới hạn |
| Prefix đến một byte mỗi lần | Decoder không phát message sớm |
| Hai frame trong một lần `writeInbound` | Hai message đúng thứ tự |
| Frame hợp lệ + frame thiếu payload | Chỉ phát frame hoàn chỉnh; phần sau được giữ lại |
| Payload UTF-8 nhiều byte | Prefix tính theo **byte**, không theo số ký tự Java |
| ByteBuf bị retain rồi task hủy | Reference được release theo đúng ownership |
| Handler chuyển tiếp ByteBuf | Không double-release |
| `ByteBuf` còn writable nhưng Channel không writable | Producer vẫn áp backpressure theo Channel |

## 15. Những lỗi thường gặp khi chuyển từ ByteBuffer sang ByteBuf

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Code tìm `flip()` trên ByteBuf | Mang mô hình một position của NIO sang Netty | Dùng readerIndex/writerIndex, không cần flip |
| Đọc ra dữ liệu trống dù vừa gọi `setByte` | `setByte` không tăng writerIndex | Dùng `writeByte`/`writeBytes` khi tạo dữ liệu mới |
| Payload thiếu byte | Gọi `readInt` khi header hoặc payload chưa đủ | `readableBytes` + `markReaderIndex/resetReaderIndex`, hoặc decoder chuẩn |
| Parser xử lý một request thành nhiều mảnh | Tưởng một `channelRead` là một frame TCP | Dùng `ByteToMessageDecoder` hoặc frame decoder có sẵn |
| Buffer mất dữ liệu chưa xử lý | Gọi `clear()` hoặc điều chỉnh indices sai | Giữ phần chưa đọc và kiểm soát buffer ownership |
| CPU cao do compact liên tục | `discardReadBytes` sau mỗi byte | Hạn chế di chuyển, để decoder quản lý cumulation |
| Lỗi `IllegalReferenceCountException` | Sử dụng view sau release hoặc double-release | Retain/release đúng ownership |
| Pooled memory tăng liên tục | Retained buffers không được giải phóng | Soát nhánh lỗi/hủy/timeout và leak detection |
| `nioBuffer()` không cho một view liên tục như mong đợi | ByteBuf composite/noncontiguous | Xử lý `nioBuffers()` hoặc copy có kiểm soát |
| Byte order sai | Encoder ghi little-endian, decoder đọc big-endian | Định nghĩa wire format thống nhất |
| `ByteBuf.isWritable()==true` mà client vẫn chậm | Nhầm buffer capacity với outbound backpressure | Theo dõi `Channel.isWritable()` và queue |
| Clear buffer rồi vẫn còn dữ liệu bí mật trong RAM | `clear()` chỉ reset indices | Thiết kế zeroization và giới hạn lifetime phù hợp |

## 16. Bài tập tự thực hành

### Bài A — Tính indices bằng tay

Một `ByteBuf` có capacity 16, readerIndex=0, writerIndex=0. Lần lượt:

1. `writeInt(5)`.
2. `writeBytes(new byte[]{1,2,3})`.
3. `readInt()`.
4. `getByte(5)`.
5. `readByte()`.
6. `writeByte(9)`.

Hãy lập bảng readerIndex, writerIndex, readableBytes và writableBytes sau mỗi bước. **Gợi ý:** `getByte(5)` không thay indices, nhưng chỉ số 5 phải nằm trong vùng capacity hợp lệ.

### Bài B — So sánh ByteBuffer và ByteBuf

Viết hai đoạn code tạo `"ABC"` rồi đọc `'A'`, ghi thêm `'D'` và cuối cùng thu `"BCD"`. Với ByteBuffer hãy chỉ rõ `flip/compact/flip`; với ByteBuf hãy chứng minh không cần flip hay di chuyển vùng bytes.

### Bài C — Decoder TCP

Sửa `LengthPrefixedStringDecoder` để nhận một frame có payload UTF-8 nhiều byte. Gửi header chứa **số byte UTF-8 thực**, không phải `String.length()`. Viết test mảnh header/payload có kích thước khác nhau và frame quá dài.

### Bài D — get/set và read/write

Tạo buffer 12 bytes. Ghi `writeInt(0)` làm placeholder cho length, ghi payload, rồi dùng `setInt(0, payloadLength)` sửa header. Giải thích vì sao `setInt` không tiến writerIndex và vì sao payload vẫn đọc được đúng vị trí.

### Bài E — Derived view và ownership

Tạo buffer `"ABCDEFG"`, lấy `retainedSlice(2, 3)` rồi release parent. Kiểm tra slice vẫn đọc `"CDE"` và release slice. Thử biến thể dùng `slice` không retain trong môi trường test để quan sát lỗi khi parent bị giải phóng; không dùng đoạn lỗi trong production.

### Bài F — Backpressure

Một worker tạo các ByteBuf phản hồi rất nhanh, nhưng client đọc chậm. Giải thích vì sao tăng `maxCapacity` của một ByteBuf không giải quyết áp lực trên outbound queue. Nêu cách sử dụng `Channel.isWritable()`, bounded queue và policy pause/resume để tránh tràn bộ nhớ.

### Bài G — Phân tích sự cố

Một handler gọi `ByteBuf.nioBuffer()`, chuyển NIO view tới một thư viện async và ngay sau đó release ByteBuf gốc. Chỉ ra nguy cơ về lifetime, cách dùng retain/copy, và vì sao thay đổi `nioView.position()` không tương đương cập nhật `readerIndex` của ByteBuf.

## 17. Checklist khi review code ByteBuf

- [ ] Biết chính xác `readerIndex`, `writerIndex` và vùng readable trước khi đọc.
- [ ] Không mang `flip()`/`compact()` của NIO vào ByteBuf như một quy tắc máy móc.
- [ ] Kiểm tra số byte cần đọc trước `readInt`/`readLong`/`readBytes`.
- [ ] Dùng `get/set` cho truy cập tuyệt đối và `read/write` khi chủ đích tiến index.
- [ ] Dữ liệu mới không được “mở readable” chỉ bằng tăng writerIndex trên vùng chưa khởi tạo.
- [ ] Xác định rõ byte order và length-field semantics của protocol.
- [ ] Giới hạn max frame length và giới hạn bộ nhớ/in-flight request.
- [ ] Không tự `clear`/`discardReadBytes` trên buffer do codec khác đang sở hữu.
- [ ] Mọi `slice/duplicate/copy` có quy tắc ownership và release.
- [ ] Không dùng ByteBuffer/NIO view sau khi ByteBuf owner đã release.
- [ ] Handler forward không release cùng reference đã chuyển cho pipeline sau.
- [ ] Business handler không chặn EventLoop khi chờ thêm TCP bytes.
- [ ] Đánh giá `Channel.isWritable()` khác `ByteBuf.isWritable()`.
- [ ] Có test frame bị chia/gộp và test đọc tuyệt đối không tiến readerIndex.
- [ ] Test/metrics phát hiện leak và xử lý hủy/timeout an toàn.

## 18. Tài liệu tham khảo

- [Netty `ByteBuf` API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — readerIndex, writerIndex, get/set, read/write, slice và capacity.
- [Netty `ByteBufAllocator` API](https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html) — phân bổ heap/direct buffers.
- [Netty `ByteToMessageDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — tích lũy và chuyển đổi stream bytes thành messages.
- [Netty `LengthFieldBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — length-prefix framing có giới hạn kích thước.
- [Netty `EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit test codec/handler.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — `refCnt`, `retain` và `release`.
- [Java NIO `Buffer` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/Buffer.html) — position, limit, capacity, mark, clear, flip và rewind.
- [Java NIO `ByteBuffer` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html) — relative/absolute access, compact, direct buffer và slicing.

**Kết luận:** `ByteBuffer` dùng **một position với limit** để điều phối các pha đọc/ghi, còn `ByteBuf` dùng **readerIndex và writerIndex tách biệt** nên có thể đọc/ghi xen kẽ trực tiếp. Trên Netty, lợi thế đó chỉ thật sự phát huy khi bạn đồng thời kiểm soát **framing**, **memory ownership** và **không chặn EventLoop**. Các ví dụ minh họa kiến thức API Netty 4.x; cần chạy test và thực hiện Content QA của quy trình trước khi đưa vào triển khai thật.
