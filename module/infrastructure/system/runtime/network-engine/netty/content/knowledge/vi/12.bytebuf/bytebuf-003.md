# readableBytes, writableBytes và vùng dữ liệu hợp lệ

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, người học xây dựng client/server bất đồng bộ bằng Netty; hiểu `EventLoop`, `Channel`, pipeline, handler, codec, TCP/UDP; đồng thời thực hành `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` và cách tránh chặn event loop. Trong chương **ByteBuf**, việc đọc đúng dữ liệu và ghi đúng vị trí không bắt đầu từ một thao tác cấp phát bộ nhớ, mà bắt đầu từ **mô hình các chỉ số**.

Hai phương thức thường xuyên gặp là **`readableBytes()`** và **`writableBytes()`**. Chúng mô tả **độ dài các vùng logic** trong một `ByteBuf`, không phải tổng số byte của một TCP message, không phải lượng RAM còn trống trong JVM và cũng không phải bằng chứng mọi byte trong buffer đã chứa dữ liệu hợp lệ. Nếu hiểu sai, ứng dụng dễ đọc nhầm vùng chưa ghi, bỏ sót phần frame chưa đến, làm hỏng giao thức hoặc vô tình đưa dữ liệu cũ ra mạng.

Bài viết tập trung vào quan hệ giữa `readerIndex`, `writerIndex`, `capacity`, `maxCapacity` và phạm vi byte có ý nghĩa; từ đó nối với decoder, outbound write, ownership và kiểm thử thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích bất biến `0 <= readerIndex <= writerIndex <= capacity <= maxCapacity` của một `ByteBuf` còn truy cập được.
2. Tính chính xác `readableBytes() = writerIndex - readerIndex` và `writableBytes() = capacity - writerIndex`.
3. Xác định vùng byte đã tiêu thụ, vùng còn đọc và vùng còn ghi trong buffer bằng sơ đồ chỉ số.
4. Phân biệt `read*()/write*()` có dịch chuyển chỉ số với `get*()/set*()` theo chỉ số tuyệt đối.
5. Hiểu `isReadable()`, `isWritable()`, `ensureWritable(...)`, `clear()`, `discardReadBytes()`, `capacity()` và `maxCapacity()`.
6. Biết vì sao không được dùng `capacity()` thay `readableBytes()` để xác định kích thước payload cần gửi hoặc giải mã.
7. Viết decoder xử lý TCP phân mảnh bằng `ByteToMessageDecoder`, kiểm tra đủ header/payload và giữ quyền sở hữu `ByteBuf` đúng cách.
8. Quan sát các trạng thái bằng mã Java, kiểm thử `EmbeddedChannel` và áp dụng kiến thức vào TCP/UDP, TLS, backpressure.

## 2. Vì sao Netty dùng ByteBuf thay vì chỉ dùng byte[]?

`ByteBuf` là một abstraction để thao tác dữ liệu nhị phân với **chỉ số đọc/ghi độc lập**, khả năng chọn heap/direct buffer, cơ chế cấp phát và các API hữu ích cho I/O. Trong Java NIO nguyên bản, `ByteBuffer` thường dùng `position`, `limit` và `flip()/compact()`. Netty tạo giao diện thích hợp cho pipeline đọc/ghi dữ liệu và có thể dùng bộ đệm cấp phát từ `ByteBufAllocator`.

Một ví dụ mạng: TCP client gửi **"HELLO"** (5 byte). Phía server dùng một `ByteBuf` có capacity 16 byte. Việc server được cấp phát buffer 16 byte **không có nghĩa** 16 byte đều thuộc request.

- **Capacity**: vùng có thể định địa chỉ theo buffer hiện tại, ví dụ 16 byte.
- **Writer index**: điểm kết thúc vùng đã được đưa vào luồng dữ liệu logic, ví dụ 5.
- **Reader index**: vị trí byte tiếp theo mà thao tác đọc tuần tự sẽ tiêu thụ, ví dụ 0.
- **Readable bytes**: 5 byte, đúng kích thước payload chưa đọc.
- **Writable bytes**: 11 byte, vùng có thể tiếp tục ghi mà không cần tăng capacity.

Nguyên tắc quan trọng: **dữ liệu mạng hợp lệ phải được xác định bằng giao thức và vùng readable của ByteBuf, không chỉ bằng vùng nhớ đã cấp phát**.

## 3. Bốn con số định nghĩa trạng thái ByteBuf

Với một `ByteBuf` còn hợp lệ, mô hình chỉ số thường thỏa:

```text
0 <= readerIndex <= writerIndex <= capacity <= maxCapacity

readableBytes() = writerIndex - readerIndex
writableBytes() = capacity - writerIndex
maxWritableBytes() = maxCapacity - writerIndex
```

Trong đó:

| Khái niệm | Ý nghĩa |
|---|---|
| `readerIndex()` | Vị trí byte **tiếp theo** sẽ được đọc bởi API đọc tuần tự, tính từ 0 |
| `writerIndex()` | Vị trí **ngay sau byte cuối** đã được ghi vào vùng dữ liệu logic |
| `capacity()` | Số byte vùng buffer đang chứa được theo cấu hình hiện tại |
| `maxCapacity()` | Giới hạn capacity tối đa mà buffer được phép tăng tới |
| `readableBytes()` | Số byte trong `[readerIndex, writerIndex)` |
| `writableBytes()` | Số byte trong `[writerIndex, capacity)` |
| `maxWritableBytes()` | Số byte có thể mở rộng để ghi xét tới `maxCapacity` |
| `isReadable()` | Có ít nhất một byte có thể đọc theo vùng readable hiện tại |
| `isReadable(n)` | Có ít nhất `n` byte có thể đọc hay không |
| `isWritable()` | Có ít nhất một byte còn ghi được **ngay trong capacity hiện tại** |
| `isWritable(n)` | Có ít nhất `n` byte trong vùng writable hiện tại hay không |

**Ký hiệu `[a, b)`** nghĩa là tính từ offset `a`, **không bao gồm** offset `b`. Chiều dài vùng này đúng bằng `b-a`. Chỉ số `writerIndex` là **ranh giới bên phải**, không phải vị trí byte dữ liệu cuối cùng.

Trong thực tế một số implementation có cấu trúc storage đặc thù, nhưng các phép kiểm tra chỉ số và API chung của Netty giữ vai trò diễn giải logic nhất quán.

## 4. Sơ đồ ba vùng dữ liệu

Giả sử `capacity = 12`, `readerIndex = 3`, `writerIndex = 8`:

```text
Byte offset:    0   1   2 | 3   4   5   6   7 | 8   9  10  11
              +-----------+-------------------+----------------+
              | Đã tiêu   | Chưa đọc          | Có thể ghi     |
              | thụ       | (readable)        | (writable)     |
              +-----------+-------------------+----------------+
              0        readerIndex=3      writerIndex=8    capacity=12

Consumed region: [0, 3)    -> 3 byte
Readable region: [3, 8)    -> 5 byte
Writable region: [8, 12)   -> 4 byte
```

Đọc được: `8 - 3 = 5` byte. Ghi thêm được mà không mở rộng: `12 - 8 = 4` byte.

**Vùng đã tiêu thụ `[0, readerIndex)`** vẫn có thể chứa những byte trước đây đã ghi. `readByte()` chỉ dịch chuyển `readerIndex`, **không nhất thiết xóa nội dung vật lý**. Chúng không còn thuộc **luồng unread bytes** của buffer.

**Vùng writable `[writerIndex, capacity)`** là khả năng lưu trữ tương lai, **không phải payload hợp lệ**. Bộ nhớ ở đây có thể chứa dữ liệu cũ hoặc giá trị chưa khởi tạo theo cách cấp phát; không được đọc/gửi như nội dung giao thức chưa được ghi và công bố đúng.

**Vùng readable `[readerIndex, writerIndex)`** là những byte logic mà caller có thể xử lý tiếp. Tuy nhiên, chúng chỉ có ý nghĩa **theo protocol** sau khi đã kiểm tra đủ cấu trúc frame, độ dài và nội dung. Có 20 byte readable không chứng minh một message dài 100 byte đã đủ.

### Vì sao buffer có vùng đã đọc nhưng vẫn có writableBytes nhỏ?

Khi đọc, `readerIndex` tăng, còn `writerIndex` không đổi:

```text
Trước read:  reader=0, writer=8, capacity=12  -> writable=4
Sau read 3: reader=3, writer=8, capacity=12  -> writable=4
```

Đọc ba byte **không làm writableBytes tăng tự động**. Vùng đã tiêu thụ ở đầu buffer không biến thành vùng ghi tiếp ở cuối cho đến khi ta chủ động compact bằng `discardReadBytes()`, `clear()` (khi được phép bỏ toàn bộ dữ liệu) hoặc thay đổi cách bố trí buffer.

## 5. Bảng chuyển trạng thái của các thao tác

Với buffer ban đầu có `readerIndex=0`, `writerIndex=0` và `capacity=8`:

| Thao tác | readerIndex | writerIndex | readableBytes | writableBytes |
|---|---:|---:|---:|---:|
| Mới tạo, capacity = 8 | 0 | 0 | 0 | 8 |
| `writeByte('A')` | 0 | 1 | 1 | 7 |
| `writeBytes({'B','C','D'})` | 0 | 4 | 4 | 4 |
| `readByte()` | 1 | 4 | 3 | 4 |
| `getByte(2)` | 1 | 4 | 3 | 4 |
| `setByte(2,'X')` | 1 | 4 | 3 | 4 |
| `writeByte('E')` | 1 | 5 | 4 | 3 |
| `discardReadBytes()` | 0 | 4 | 4 | 4 |
| `clear()` | 0 | 0 | 0 | 8 |

Lưu ý sau `discardReadBytes()`: buffer di chuyển bốn byte chưa đọc về đầu, nên `readerIndex` về 0 và `writerIndex` trở thành 4. Bảng giả định capacity giữ nguyên và chưa có derived view cần bảo vệ.

Tại mỗi thời điểm, nên xác minh bất biến:

```java
assert 0 <= buf.readerIndex();
assert buf.readerIndex() <= buf.writerIndex();
assert buf.writerIndex() <= buf.capacity();
assert buf.capacity() <= buf.maxCapacity();
assert buf.readableBytes() ==
       buf.writerIndex() - buf.readerIndex();
assert buf.writableBytes() ==
       buf.capacity() - buf.writerIndex();
```

Các biểu thức `assert` trong Java chỉ chạy khi bật assertions (`-ea`). Trong ứng dụng xử lý dữ liệu bên ngoài, **không dùng `assert` làm bước validate bảo mật duy nhất**; kiểm tra độ dài bằng điều kiện và đưa lỗi protocol phù hợp.

## 6. Ví dụ Java hoàn chỉnh: quan sát từng chỉ số

Mã này dùng API Netty 4.1.x và không cần kết nối mạng. Chạy trong dự án đã thêm dependency Netty phù hợp. Lưu thành `ByteBufIndexWalkthrough.java`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.charset.StandardCharsets;

public final class ByteBufIndexWalkthrough {
    private ByteBufIndexWalkthrough() {}

    private static void show(String step, ByteBuf b) {
        System.out.printf(
            "%s: reader=%d writer=%d capacity=%d max=%d " +
            "readable=%d writable=%d%n",
            step,
            b.readerIndex(), b.writerIndex(),
            b.capacity(), b.maxCapacity(),
            b.readableBytes(), b.writableBytes()
        );
    }

    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(8, 32);

        try {
            show("new", buf); // reader=0, writer=0, capacity=8

            buf.writeBytes("ABCD".getBytes(StandardCharsets.US_ASCII));
            show("write ABCD", buf); // readable=4

            byte a = buf.readByte();
            System.out.println("read = " + (char) a);
            show("read A", buf); // reader=1; writer=4

            byte peek = buf.getByte(buf.readerIndex());
            System.out.println("peek = " + (char) peek);
            show("get next", buf); // chỉ số không thay đổi

            buf.discardReadBytes();
            show("discard", buf); // reader=0, writer=3

            // Giữ lại "BCD" trong vùng readable.
            byte[] snapshot = new byte[buf.readableBytes()];
            buf.getBytes(buf.readerIndex(), snapshot);
            System.out.println(
                "remaining = " +
                new String(snapshot, StandardCharsets.US_ASCII)
            );

            // Yêu cầu chỗ ghi thêm 12 byte; capacity có thể tăng.
            buf.ensureWritable(12);
            show("ensureWritable(12)", buf);

            // clear chỉ reset hai chỉ số, không xóa bộ nhớ.
            buf.clear();
            show("clear", buf);
        } finally {
            buf.release(); // Unpooled buffer cũng có vòng đời sở hữu.
        }
    }
}
```

Các quan sát quan trọng:

- Sau `writeBytes("ABCD")`: `reader=0`, `writer=4`, `readable=4`, `writable=4`.
- Sau `readByte()`: `reader=1`, `writer=4`, `readable=3`, `writable=4`. Byte `A` không tự bị xóa.
- `getByte(readerIndex)` đọc `B` mà **không** tăng reader index.
- Sau `discardReadBytes()`: `BCD` được dồn về đầu; `reader=0`, `writer=3`.
- `ensureWritable(12)` yêu cầu có ít nhất 12 byte writable, có thể khiến capacity tăng nhưng **không** thay đổi writer index hoặc tạo ra 12 byte payload mới. Không được giả định chính xác capacity tăng lên bao nhiêu vì chiến lược allocator có thể khác.
- `clear()` chỉ đưa `readerIndex` và `writerIndex` về 0. Muốn xóa dữ liệu nhạy cảm cần biện pháp xóa bộ nhớ có chủ đích và chính sách bảo mật phù hợp; **clear không zero-fill**.
- `release()` được gọi tại đúng nhánh cuối vì đoạn demo tự sở hữu buffer. Không dùng buffer sau khi đã giải phóng.

## 7. `read*` và `get*`: hai cách đọc, hai tác động

Netty có các API đọc tuần tự và đọc theo vị trí tuyệt đối.

### Đọc tuần tự: `readByte()`, `readInt()`, `readBytes(...)`

```java
ByteBuf b = Unpooled.buffer();
try {
    b.writeByte(0x12);
    b.writeByte(0x34);

    int first = b.readUnsignedByte();  // 0x12, readerIndex tăng 1
    int second = b.readUnsignedByte(); // 0x34, readerIndex tăng 1

    // Đã tiêu thụ hết payload trong vùng readable.
    if (b.isReadable()) {
        throw new AssertionError("Unexpected remaining data");
    }
} finally {
    b.release();
}
```

`readByte()`/`readUnsignedByte()` tăng `readerIndex` một byte nếu đủ dữ liệu. `readInt()` cần bốn byte và tăng bốn byte nếu thành công. Các phương thức đọc tuần tự **kiểm tra giới hạn vùng readable**; khi thiếu dữ liệu, chúng có thể báo `IndexOutOfBoundsException`.

### Đọc tuyệt đối: `getByte(index)`, `getInt(index)`, `getBytes(index,...)`

```java
int index = buf.readerIndex();
if (buf.readableBytes() >= Integer.BYTES) {
    int length = buf.getInt(index);
    // readerIndex không đổi.
}
```

Cách này rất có ích khi cần **peek header** của frame TCP nhưng chưa chắc phần payload đã đến. Bạn đọc length ở vị trí hiện tại mà **không đánh dấu header đã tiêu thụ**, rồi chỉ di chuyển index khi đủ một frame.

**Phân biệt giới hạn logic với giới hạn API:** thao tác `getByte(index)` thuộc nhóm truy cập tuyệt đối và thường kiểm tra `index` nằm trong **capacity**, không nhất thiết chỉ trong vùng readable. Vì vậy code có thể truy cập một byte nằm sau `writerIndex` nếu index vẫn thuộc capacity. Điều đó **không làm byte đó trở thành nội dung giao thức hợp lệ**.

Để kiểm tra payload ở API level:

```java
int unread = buf.readableBytes();
if (unread < neededBytes) {
    return; // Chưa có đủ nội dung.
}
```

Nếu `neededBytes` xuất phát từ input không tin cậy, cần kiểm tra nó không âm, không vượt giới hạn protocol và không gây overflow trước khi dùng.

## 8. `write*` và `set*`: ghi dữ liệu khác đặt nội dung ở offset

### Ghi tuần tự: `writeByte`, `writeInt`, `writeBytes`

Các API `write*` thường ghi từ `writerIndex` rồi **tăng writer index** theo số byte đã thêm.

```java
ByteBuf buf = Unpooled.buffer(8, 32);
try {
    buf.writeInt(0x01020304);
    buf.writeByte(0x05);

    // reader=0, writer=5, readable=5.
    System.out.println(buf.readableBytes());
} finally {
    buf.release();
}
```

Trong ví dụ, `writeInt` ghi bốn byte theo thứ tự byte của buffer (mặc định thường là big-endian cho các API `writeInt/getInt`; nếu giao thức dùng little-endian, dùng đúng API tương ứng). **Thứ tự byte** là một phần của specification giao thức, không liên quan tới việc buffer còn bao nhiêu chỗ.

### Ghi tuyệt đối: `setByte`, `setInt`, `setBytes`

`set*` ghi vào offset xác định nhưng **không tự tăng `writerIndex`**:

```java
ByteBuf buf = Unpooled.buffer(8, 8);
try {
    buf.setByte(0, 0x41); // Đặt 'A' vào vùng cấp phát.
    System.out.println(buf.readableBytes()); // Vẫn là 0.

    // Chỉ làm vậy nếu ứng dụng THỰC SỰ đã ghi đủ [0,1).
    buf.writerIndex(1);
    System.out.println(buf.readableBytes()); // Bây giờ là 1.
} finally {
    buf.release();
}
```

Đây là kỹ thuật mức thấp dành cho những trường hợp có lý do rõ ràng. Nó rất dễ sai nếu bạn tăng writer index vượt qua những byte chưa thực sự khởi tạo, rồi đưa vùng đó lên mạng.

**Khuyến nghị:** với ghi tuần tự thông thường, dùng `write*` thay vì `set*` + điều chỉnh index bằng tay. Khi cần sửa header đã ghi, có thể dùng `setInt(headerOffset, value)` trong vùng thực sự đã được dành chỗ; vẫn phải giữ hợp đồng về độ dài và encoding.

Ví dụ reserve header:

```java
ByteBuf frame = Unpooled.buffer(8, 1024);
try {
    int headerOffset = frame.writerIndex();

    frame.writeInt(0); // Dành 4 byte hợp lệ cho length.
    int payloadStart = frame.writerIndex();

    frame.writeBytes(new byte[] {1, 2, 3});

    int payloadLength = frame.writerIndex() - payloadStart;
    frame.setInt(headerOffset, payloadLength);
    // writerIndex không đổi; frame readable = header + payload.
} finally {
    frame.release();
}
```

Cách này an toàn hơn việc `setInt(0, length)` vào buffer mới tạo rồi `writerIndex(...)` một cách tùy tiện, vì bốn byte header đã được **reserve bằng `writeInt`**.

## 9. `isReadable(n)` và kiểm tra trước khi giải mã

Một decoder không thể giả định toàn bộ TCP request xuất hiện trong một lần `channelRead`. Trước mỗi thao tác có độ dài cố định, kiểm tra `readableBytes()` hoặc `isReadable(n)`:

```java
if (!in.isReadable(4)) {
    return; // Chưa đủ header 4 byte.
}

int length = in.getInt(in.readerIndex()); // Peek, không consume.

if (length < 0 || length > MAX_FRAME_SIZE) {
    throw new CorruptedFrameException("Invalid frame length");
}

if (!in.isReadable(4 + length)) {
    return; // Header đủ, payload chưa đủ.
}

in.skipBytes(4);
ByteBuf payload = in.readRetainedSlice(length);
// Chuyển ownership của payload cho pipeline downstream.
out.add(payload);
```

`in`, `out`, `MAX_FRAME_SIZE` là các biến của decoder; trích đoạn này giả định `MAX_FRAME_SIZE` đủ nhỏ để phép cộng `4 + length` không tràn kiểu `int`.

Đây là mô hình **peek → validate → check full frame → consume**. Nó đặc biệt quan trọng khi client chậm hoặc mạng chia gói: **thiếu byte không phải lỗi protocol** nếu dữ liệu còn đang đến trong thời hạn cho phép.

Cũng cần phân biệt:

- **Readability đủ để parse** chỉ là điều kiện về độ dài; nội dung vẫn cần validate (version, checksum, schema, authentication).
- **Không đủ bytes để parse** thường có nghĩa decoder nên chờ thêm. Đừng cố truy cập beyond readable.
- **Frame length quá lớn/âm** cần reject theo chính sách; không cấp phát dựa trên length do client tự cung cấp mà không giới hạn.
- **Không có progress** trên một decoder có thể dẫn đến tích tụ buffer; kết hợp length cap, idle/read timeout và quota của connection.

## 10. `writableBytes()` và `ensureWritable(n)`

`writableBytes()` là lượng còn ghi trong **capacity hiện tại**. Nó không phải toàn bộ khả năng mở rộng.

Giả sử:

```text
readerIndex = 2
writerIndex = 6
capacity    = 8
maxCapacity = 64

readableBytes    = 6 - 2 = 4
writableBytes    = 8 - 6 = 2
maxWritableBytes = 64 - 6 = 58
```

Ngay lúc đó chỉ ghi được 2 byte **mà không tăng capacity**, nhưng buffer có thể mở rộng tới mức cho phép.

```java
ByteBuf buf = Unpooled.buffer(8, 64);
try {
    buf.writeBytes(new byte[6]); // writer=6, writable=2.

    // Xin đủ 20 byte writable; có thể tăng capacity.
    buf.ensureWritable(20);

    if (buf.writableBytes() < 20) {
        throw new AssertionError("ensureWritable contract broken");
    }

    // Chỉ khi write diễn ra mới tạo nội dung hợp lệ.
    buf.writeBytes(new byte[20]);
} finally {
    buf.release();
}
```

Những điểm cần nhớ:

1. `ensureWritable(n)` kiểm tra bảo đảm vùng writable theo hợp đồng API; tùy implementation, nó có thể **mở rộng capacity**.
2. Yêu cầu vượt `maxCapacity`/giới hạn có thể thất bại, ví dụ `IndexOutOfBoundsException`; buffer cố định có thể không tăng được.
3. `ensureWritable(n)` **không tự viết n byte** và không tự tăng writerIndex.
4. `writeBytes`/`writeInt` cũng có cơ chế bảo đảm đủ chỗ trong phạm vi khả năng của buffer, không nhất thiết bạn luôn phải gọi `ensureWritable` thủ công.
5. Mở rộng nhiều lần có chi phí phân bổ/copy hoặc quản lý vùng nhớ. Nếu biết kích thước hợp lệ, chọn capacity hợp lý và giới hạn ở tầng protocol.

### `isWritable()` của ByteBuf khác `Channel.isWritable()`

Tên giống nhau nhưng ý nghĩa khác:

| API | Hỏi điều gì? |
|---|---|
| `buf.isWritable()` | Còn ít nhất một byte trong vùng writable hiện tại của **buffer này**? |
| `buf.writableBytes()` | Còn bao nhiêu byte từ writer index tới capacity? |
| `channel.isWritable()` | Channel có đang ở trạng thái có thể chấp nhận thêm pending outbound theo quản lý của Netty không? |
| `channelWritabilityChanged(...)` | Trạng thái writability của Channel vừa thay đổi theo các điều kiện quản lý |
| `WRITE_BUFFER_WATER_MARK` | Ngưỡng signal của Channel outbound pending, không phải capacity của một `ByteBuf` |

Một `ByteBuf` có thể còn 100 byte writable trong khi Channel đã không writable vì peer đọc chậm. Ngược lại, `buf.writableBytes()==0` không có nghĩa Channel bị backpressure; chỉ nói buffer hiện tại hết chỗ ở cuối, có thể cần mở rộng hoặc cấp buffer khác.

## 11. `clear()`, `discardReadBytes()` và tái sử dụng vùng nhớ

### `clear()`: quên cả vùng readable

```java
buf.clear();
// readerIndex = 0, writerIndex = 0.
// Capacity không bị thay đổi, dữ liệu cũ không được xóa vật lý.
```

Dùng khi **toàn bộ nội dung cũ không còn cần dùng** và bạn có quyền sở hữu buffer để tái sử dụng nó. Không dùng `clear()` khi decoder vẫn còn một phần frame chưa xử lý: thao tác này sẽ làm mất ranh giới và dữ liệu pending.

Ví dụ nguy hiểm:

```text
TCP đã nhận header + 2/10 byte payload.
Ứng dụng clear() để "lấy chỗ".
8 byte payload còn lại đến sau.
=> Decoder đã quên header và 2 byte trước, không thể ghép đúng frame.
```

Với dữ liệu nhạy cảm, `clear()` **không phải xóa an toàn**; dữ liệu cũ có thể vẫn tồn tại trong backing memory. Cần chính sách zeroing/redaction/ownership phù hợp, không coi reset index là scrub.

### `discardReadBytes()`: compact byte chưa đọc

Sau khi đã tiêu thụ một phần:

```java
ByteBuf buf = Unpooled.buffer(8);
try {
    buf.writeBytes(new byte[] {10, 20, 30, 40, 50});
    buf.skipBytes(2); // reader=2, writer=5; unread=30,40,50

    buf.discardReadBytes();

    // reader=0, writer=3, unread vẫn là 30,40,50.
    if (buf.readableBytes() != 3 ||
            buf.getUnsignedByte(0) != 30) {
        throw new AssertionError("Wrong compaction result");
    }
} finally {
    buf.release();
}
```

`discardReadBytes()` đưa những byte chưa đọc về đầu; như vậy vùng writable cuối buffer tăng khi writer index giảm. Nhưng nó có thể **sao chép/dịch chuyển dữ liệu**, không phải thao tác không có chi phí.

**Không compact khi còn người khác giữ view tham chiếu cần vị trí/nội dung cũ.** Một `slice`, `duplicate` hoặc `ByteBuffer` view có thể chia sẻ backing memory với buffer gốc. Dịch chuyển nội dung có thể làm thay đổi dữ liệu mà view đang quan sát. Với cumulation trong codec, để Netty quản lý compact theo chiến lược của decoder thường an toàn và hiệu quả hơn việc tự gọi `discardReadBytes()` vô điều kiện sau mỗi frame.

### Vì sao discardReadBytes khác readBytes?

`readBytes(dst)` **tiêu thụ** byte readable từ source để chuyển sang nơi khác. `discardReadBytes()` **không tiêu thụ thêm payload**; nó chỉ dồn những byte chưa đọc và thay đổi cách bố trí indices. Tên hơi giống nhau nhưng trách nhiệm hoàn toàn khác.

## 12. markReaderIndex, resetReaderIndex và khi nào nên peek

Trong parser, có hai cách phổ biến để thử đọc một frame chưa chắc đã đủ.

**Cách A: Peek không tăng readerIndex** (khuyên dùng cho header có độ dài xác định):

```java
if (in.readableBytes() < 4) {
    return;
}
int length = in.getInt(in.readerIndex());
if (length < 0 || length > MAX_FRAME_SIZE) {
    throw new CorruptedFrameException("bad length");
}
if (in.readableBytes() < 4 + length) {
    return;
}
in.skipBytes(4);
out.add(in.readRetainedSlice(length));
```

**Cách B: Đánh dấu rồi rollback**:

```java
if (in.readableBytes() < 4) {
    return;
}
in.markReaderIndex();

int length = in.readInt(); // readerIndex tăng 4.

if (length < 0 || length > MAX_FRAME_SIZE) {
    throw new CorruptedFrameException("bad length");
}
if (in.readableBytes() < length) {
    in.resetReaderIndex(); // Quay về trước header.
    return;
}
out.add(in.readRetainedSlice(length));
```

Hai cách đều có thể đúng nếu được triển khai nhất quán và có giới hạn length. Không được đọc một phần rồi `return` mà quên rollback khi phần đó phải được xử lý lại. `markReaderIndex`/`resetReaderIndex` không thay đổi writerIndex và không mang thêm byte nào đến từ mạng.

Với giao thức phức tạp, một state machine rõ ràng thường dễ kiểm thử hơn các chuỗi mark/reset lồng nhau quá sâu.

## 13. ByteBuf và TCP: "có thể đọc" không đồng nghĩa "đủ một message"

TCP là **byte stream**. Một lần `channelRead(ctx, ByteBuf)` không tương đương một lần client `writeAndFlush`. Ví dụ client gửi một frame gồm header 4 byte và body 6 byte:

```text
Application frame:  [00 00 00 06] [H E L L O !]
                         4 B         6 B

TCP read #1:       [00 00]
TCP read #2:       [00 06 H E]
TCP read #3:       [L L O !]

Mỗi lần channelRead có thể có ByteBuf riêng,
readableBytes lần lượt có thể là 2, 4, 4.
Không lần nào riêng lẻ chứa cả frame 10 byte.
```

Để tạo message đúng, decoder phải **tích lũy/cumulate** những byte chưa đủ và chỉ phát output khi frame đã hoàn chỉnh. `ByteToMessageDecoder` hỗ trợ điều đó. Bạn có thể dùng decoder dựng sẵn như `LengthFieldBasedFrameDecoder` nếu định dạng thích hợp, thay vì viết lại logic.

**Không nên dùng `buf.capacity()` để xác định số byte còn chờ**, vì capacity có thể lớn hơn nội dung vừa nhận. Cũng không nên lấy `buf.readableBytes()` làm message length cuối cùng nếu giao thức còn thiếu header/payload. Hãy luôn kết hợp chỉ số với **cấu trúc protocol**.

## 14. Decoder an toàn: đọc length header mà không vượt vùng readable

Ví dụ decoder nhận các frame: **4 byte big-endian biểu diễn độ dài payload**, theo sau là payload. Quy định độ dài hợp lệ từ 1 đến 1024 byte. Mỗi lần `decode`:

1. Nếu chưa đủ 4 byte header, chờ thêm.
2. Đọc length bằng `getInt(readerIndex)`, không làm thay đổi index.
3. Kiểm tra length trong giới hạn protocol để tránh request yêu cầu cấp phát quá lớn.
4. Nếu chưa đủ 4+length byte readable, chờ thêm.
5. Chỉ khi frame đầy đủ, `skipBytes(4)` và `readRetainedSlice(length)` rồi phát ra downstream.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class SafeLengthFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < HEADER_BYTES) {
            return; // Đợi header.
        }

        // Peek, không consume header.
        int payloadLength = in.getInt(in.readerIndex());

        if (payloadLength <= 0 || payloadLength > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + payloadLength
            );
        }

        // Tránh đọc vượt bytes hiện có.
        int required = HEADER_BYTES + payloadLength;
        if (in.readableBytes() < required) {
            return; // Đợi phần payload còn lại.
        }

        in.skipBytes(HEADER_BYTES);

        // View có một reference được giữ cho downstream.
        out.add(in.readRetainedSlice(payloadLength));
    }
}
```

Cần hiểu kỹ **`readRetainedSlice(length)`**:

- Nó tăng `readerIndex` của source tương ứng `length` byte.
- Nó tạo view chia sẻ backing storage, **không nhất thiết copy** dữ liệu.
- Chữ `Retained` có nghĩa reference count được giữ để output có thể sống sau khi decoder dọn cumulation.
- Downstream nhận output và chịu trách nhiệm theo hợp đồng Netty: handler nào tiêu thụ thì release, handler nào chuyển tiếp thì chuyển quyền sở hữu.
- Không tự `release()` ngay sau `out.add(...)`, vì làm vậy có thể khiến downstream nhận view đã hết quyền sở hữu.

**Các mức kiểm soát bổ sung:** frame length phải giới hạn theo yêu cầu ứng dụng; đặt read idle timeout với client gửi frame dở dang quá lâu; giới hạn số Channel và memory; xác định chính sách khi frame không hợp lệ. `readableBytes()` đủ chỉ mới là điều kiện về byte count, chưa chứng minh payload đã qua xác thực hoặc validation.

## 15. Kiểm thử decoder bị chia frame bằng EmbeddedChannel

`EmbeddedChannel` giúp đẩy các mảnh byte vào pipeline mà không cần socket thật. Đoạn test sau **tự chứa** cả decoder và cách gọi test, dựa trên Netty 4.1.x:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class ByteBufFrameDecoderCheck {
    private static final int MAX_PAYLOAD = 1024;

    private static final class Decoder extends ByteToMessageDecoder {
        @Override
        protected void decode(ChannelHandlerContext ctx,
                              ByteBuf in, List<Object> out) {
            if (in.readableBytes() < Integer.BYTES) {
                return;
            }

            int n = in.getInt(in.readerIndex());
            if (n <= 0 || n > MAX_PAYLOAD) {
                throw new CorruptedFrameException("Bad frame size");
            }

            if (in.readableBytes() < Integer.BYTES + n) {
                return;
            }

            in.skipBytes(Integer.BYTES);
            out.add(in.readRetainedSlice(n));
        }
    }

    private static String takeUtf8(EmbeddedChannel channel) {
        ByteBuf frame = channel.readInbound();
        if (frame == null) {
            throw new AssertionError("No decoded frame");
        }

        try {
            byte[] bytes = new byte[frame.readableBytes()];
            frame.getBytes(frame.readerIndex(), bytes);
            return new String(bytes, StandardCharsets.UTF_8);
        } finally {
            frame.release();
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(new Decoder());

        try {
            // Frame: header length=3, payload="cat".
            // Đợt 1 chỉ có đủ header và byte 'c'.
            ByteBuf first = Unpooled.buffer(5);
            first.writeInt(3);
            first.writeByte('c');
            channel.writeInbound(first); // Ownership chuyển vào pipeline.

            if (channel.readInbound() != null) {
                throw new AssertionError(
                    "Decoder emitted a partial frame"
                );
            }

            // Đợt 2 gửi hai byte còn thiếu: "at".
            ByteBuf second = Unpooled.wrappedBuffer(
                new byte[] {'a', 't'}
            );
            channel.writeInbound(second);

            if (!"cat".equals(takeUtf8(channel))) {
                throw new AssertionError("Expected cat");
            }

            // Một frame đầy đủ được gửi trong một lần.
            byte[] next = "dogs".getBytes(StandardCharsets.UTF_8);
            ByteBuf complete = Unpooled.buffer(4 + next.length);
            complete.writeInt(next.length);
            complete.writeBytes(next);
            channel.writeInbound(complete);

            if (!"dogs".equals(takeUtf8(channel))) {
                throw new AssertionError("Expected dogs");
            }

            if (channel.readInbound() != null) {
                throw new AssertionError("Unexpected extra frame");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Kiểm thử trên chứng minh:

- `ByteToMessageDecoder` giữ phần byte chưa đủ trong cumulation; không phát ra frame chỉ vì có vài byte readable.
- Đọc header qua `getInt(readerIndex)` không làm mất header giữa hai lần nhận.
- Chỉ khi có đủ 4 byte header và 3 byte payload, decoder mới chuyển vùng unread thành output.
- `readRetainedSlice` giữ buffer output hợp lệ khi decoder tiếp tục xử lý hoặc release cumulation.
- `takeUtf8` dùng `getBytes(readerIndex,...)` để sao chép đúng vùng readable và release frame sau khi xong.
- `EmbeddedChannel` quản lý các inbound ByteBuf đã được bàn giao; không release `first/second/complete` lại ở phía test sau `writeInbound`.
- Test không chứng minh hành vi TCP packetization/OS hay tốc độ mạng thật; integration test vẫn cần.

### Kiểm thử lỗi

Thêm các case:

1. Header chỉ có 1–3 byte: decoder **không** phát frame.
2. Header length bằng 0, âm hoặc trên 1024: phát lỗi protocol thay vì cấp phát buffer lớn.
3. Header length 10 nhưng body mới 9 byte: giữ dữ liệu chờ, không truy cập ngoài vùng unread.
4. Hai frame liên tiếp trong một `ByteBuf` inbound: decoder phải phát **hai** frame theo thứ tự.
5. Đóng Channel khi frame chưa hoàn tất: không để leak cumulation/buffer ở test.
6. Vary độ dài payload bằng randomized input trong giới hạn, luôn kiểm tra `readerIndex <= writerIndex`.

## 16. Ví dụ TCP loopback: outbound gửi đúng vùng readable

Ví dụ sau kết nối client tới server Netty NIO trong cùng JVM. Chúng ta dùng `LengthFieldPrepender(4)` ở outbound và `LengthFieldBasedFrameDecoder` ở inbound để có ranh giới message. Handler server nhận `ByteBuf` chứa **payload**, xem `readableBytes()` rồi echo trở lại; handler client xác minh phản hồi.

Để tránh gửi nhầm byte đã tiêu thụ hoặc vùng writable chưa ghi, code chỉ xử lý **`[readerIndex, writerIndex)`**.

Lưu file `ByteBufTcpLoopbackDemo.java` trong dự án có dependency Netty 4.1.x:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ByteBufTcpLoopbackDemo {
    private ByteBufTcpLoopbackDemo() {}

    private static void addFraming(SocketChannel channel) {
        channel.pipeline()
            // Inbound: [4 byte length][payload] -> payload ByteBuf.
            .addLast(new LengthFieldBasedFrameDecoder(
                1024, 0, 4, 0, 4
            ))
            // Outbound: payload ByteBuf -> [4 byte length][payload].
            .addLast(new LengthFieldPrepender(4));
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        CountDownLatch replyReceived = new CountDownLatch(1);
        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        addFraming(ch);
                        ch.pipeline().addLast(new EchoPayloadHandler());
                    }
                });

            listener = server.bind("127.0.0.1", 0).sync().channel();
            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap bootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        addFraming(ch);
                        ch.pipeline().addLast(
                            new VerifyReplyHandler(replyReceived)
                        );
                    }
                });

            client = bootstrap.connect("127.0.0.1", port)
                .sync().channel();

            ByteBuf payload = client.alloc().buffer(16);
            payload.writeBytes(
                "HELLO".getBytes(StandardCharsets.UTF_8)
            );

            // Payload readable = 5; không gửi toàn capacity 16.
            client.writeAndFlush(payload)
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);

            if (!replyReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("No reply received");
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class EchoPayloadHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf message) {
            System.out.printf(
                "Server: reader=%d writer=%d readable=%d capacity=%d%n",
                message.readerIndex(), message.writerIndex(),
                message.readableBytes(), message.capacity()
            );

            // SimpleChannelInboundHandler auto-release message.
            // Giữ một reference mới để chuyển sang outbound pipeline.
            ByteBuf echo = message.retainedDuplicate();
            ctx.writeAndFlush(echo)
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Server: " + error);
            ctx.close();
        }
    }

    private static final class VerifyReplyHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final CountDownLatch received;

        VerifyReplyHandler(CountDownLatch received) {
            this.received = received;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf message) {
            byte[] bytes = new byte[message.readableBytes()];
            message.getBytes(message.readerIndex(), bytes);

            String text = new String(bytes, StandardCharsets.UTF_8);
            if (!"HELLO".equals(text)) {
                throw new IllegalStateException(
                    "Unexpected response: " + text
                );
            }

            System.out.println("Client got: " + text);
            received.countDown();
            // message được SimpleChannelInboundHandler tự release.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Client: " + error);
            ctx.close();
        }
    }
}
```

Đầu ra minh họa:

```text
Server: reader=0 writer=5 readable=5 capacity=5
Client got: HELLO
```

Giá trị `capacity` của buffer mà decoder tạo **có thể khác** theo phiên bản/allocator; con số 5 trong đầu ra chỉ là ví dụ. **Thông số nghiệp vụ cần dựa vào `readableBytes()`**, không dựa vào capacity hoặc giả định `readerIndex()` luôn bằng 0. Ở handler client, `getBytes(readerIndex, bytes)` hoạt động dù buffer bắt đầu đọc tại offset khác 0.

**Điều kiện an toàn về ownership:**

- `LengthFieldPrepender` xử lý outbound `ByteBuf`; khi gửi bằng `client.writeAndFlush(payload)`, ownership được chuyển cho pipeline. Không tự release `payload` ngay sau đó.
- `EchoPayloadHandler` là `SimpleChannelInboundHandler<ByteBuf>`, nên input `message` sẽ được auto-release sau `channelRead0`. Vì echo cần tồn tại độc lập với callback, `retainedDuplicate()` giữ một reference cho outbound.
- Khi chuyển `echo` sang `ctx.writeAndFlush(echo)`, pipeline tiếp quản quyền sở hữu; không tự release `echo` lần nữa.
- `VerifyReplyHandler` chỉ copy vùng readable rồi để handler tự release inbound ByteBuf.
- `sync()` trong demo chỉ xuất hiện tại `main`, không dùng trong `channelRead0` để chờ network.

Đây là bài demo vòng đời vùng dữ liệu và reference count, không phải server có TLS/auth, throttling và overload policy. Ở ứng dụng thật, áp dụng giới hạn frame, idle timeout và backpressure.

## 17. Slices, duplicates, copies: vùng readable của view

`ByteBuf` hỗ trợ tạo các view/copy:

| API | Chia sẻ nội dung với buffer gốc? | Chỉ số riêng? | Lưu ý ownership |
|---|---|---|---|
| `slice(index, length)` | Có | View có indices riêng, thường `readerIndex=0`/`writerIndex=length` | Không tự tăng reference count; lifetime gắn với source |
| `readSlice(length)` | Có | View riêng; source **tăng readerIndex** | Không tự retain |
| `retainedSlice(index, length)` | Có | View riêng | Tăng reference count, cần release đúng quyền sở hữu |
| `readRetainedSlice(length)` | Có | View riêng; source tăng readerIndex | Giữ reference cho output |
| `duplicate()` | Có | Copy indices sang view độc lập | Không tự retain |
| `retainedDuplicate()` | Có | Copy indices sang view độc lập | Retain để dùng sau nguồn/callback |
| `copy()` | Không, sao chép bytes | Buffer mới có ownership riêng | Cần release buffer mới |

Một view có thể có `capacity()` bằng **độ dài slice**, không phải capacity của backing buffer. Vì vậy khi suy luận về `readableBytes`, luôn xem **indices của chính object đang cầm**, không suy từ buffer cha.

### Ví dụ cần giữ view sau callback

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
    if (inbound.readableBytes() < 4) {
        return;
    }

    ByteBuf payload = inbound.readRetainedSlice(4);

    // Bàn giao payload cho outbound. Inbound có thể được auto-release.
    ctx.writeAndFlush(payload)
        .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
}
```

Handler ở đây dùng `SimpleChannelInboundHandler<ByteBuf>`. `readRetainedSlice(4)` cho outbound một reference riêng, trong khi inbound sẽ được auto-release sau callback. Không dùng `readSlice(4)` không retain trong trường hợp cần sống sau callback mà không quản lý lifetime; nếu inbound bị release, view có thể không còn an toàn.

**Không coi duplicate/slice là snapshot bất biến.** Các view có thể chia sẻ vùng byte; ghi vào một view có thể thay đổi byte quan sát từ view khác. Nếu task ở executor khác cần một bản snapshot ổn định, `copy()` hoặc copy sang `byte[]` thường dễ kiểm soát hơn. Reference counting đúng không tự làm shared bytes thread-safe.

## 18. Đọc/gửi chỉ đúng vùng bytes, không để lộ dữ liệu cũ

Các lỗi dễ thấy khi người viết dùng vùng nhớ thay vì vùng logic:

```java
// Sai: coi capacity là độ dài payload phải gửi/parse.
byte[] payload = new byte[buf.capacity()];
buf.getBytes(0, payload);
```

Có hai nguy cơ:

1. `capacity` có thể lớn hơn `writerIndex`, dẫn tới việc đọc cả vùng writable chưa được xác định là payload.
2. `readerIndex` có thể khác 0, dẫn tới việc lấy cả vùng đã tiêu thụ và bỏ qua ranh giới dữ liệu unread.

Mẫu đúng:

```java
int length = buf.readableBytes();
byte[] payload = new byte[length];

// Sao chép từ byte đầu tiên CHƯA ĐỌC.
buf.getBytes(buf.readerIndex(), payload);
// readerIndex không đổi, payload chỉ chứa vùng readable.
```

Khi chuẩn bị message để gửi, dùng `writeBytes`, `ByteBufUtil` hoặc serializer có hợp đồng rõ ràng; không để `writerIndex` vượt dữ liệu thực đã khởi tạo. Nếu trường dữ liệu thuộc loại nhạy cảm, kiểm tra thêm giới hạn frame, bảo mật log và vòng đời buffer.

### `toString(Charset)` và hex dump

`buf.toString(StandardCharsets.UTF_8)` thường đọc vùng readable logic của buffer; còn `ByteBufUtil.hexDump(buf)` hữu ích khi debug byte, với các overload đọc vùng dữ liệu thích hợp. **Không in toàn bộ bytes nhận được trong production**: có thể chứa token, mật khẩu, dữ liệu cá nhân hoặc dữ liệu TLS/protocol nhạy cảm; đồng thời log payload lớn có thể gây áp lực bộ nhớ/I/O.

Trong quá trình debug, nên log **readerIndex, writerIndex, capacity, readableBytes, writableBytes, frame ID** và một preview đã giới hạn/ẩn dữ liệu nhạy cảm.

## 19. Vùng dữ liệu hợp lệ trong TLS, UDP và các transport khác

### TCP

TCP giữ thứ tự byte của **từng connection** nhưng không giữ ranh giới message. `readableBytes` nói số byte **hiện đã đến decoder/callback**, không nói số byte mà peer đã cố gửi hoặc tổng message length. Để xử lý đầy đủ, kết hợp framing, cumulation, length cap và timeout.

### UDP

`NioDatagramChannel` nhận `DatagramPacket` chứa `ByteBuf` của một datagram. UDP giữ ranh giới datagram tại API nhưng không bảo đảm delivery/thứ tự/retransmission. Luôn đọc nội dung bằng `packet.content().readableBytes()` và cân nhắc độ dài tối đa phù hợp đường truyền/MTU.

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx,
                            DatagramPacket packet) {
    ByteBuf content = packet.content();

    int bytes = content.readableBytes();
    System.out.println("sender=" + packet.sender() +
        ", bytes=" + bytes);
    // Không dùng content.capacity() làm độ dài datagram.
}
```

Đoạn này nằm trong `SimpleChannelInboundHandler<DatagramPacket>` và cần các import tương ứng. Với handler tự giải phóng, không giữ `packet.content()` sau callback nếu chưa copy/retain đúng cách.

### TLS

`SslHandler` xử lý dữ liệu TLS record và phát plaintext theo pipeline. ByteBuf inbound sau giải mã vẫn dùng nguyên tắc `readerIndex/writerIndex/readableBytes` như thường. TLS có thêm buffer/overhead riêng và **không thay thế framing của giao thức ứng dụng** trên plaintext stream.

Không cố sửa `readerIndex` của buffer đang được `SslHandler` quản lý từ một thread khác. Mỗi `SslHandler` có trạng thái theo connection; kết quả handshake cần được theo dõi riêng và không tự chứng minh application message đã đủ.

### Local/EmbeddedChannel

`EmbeddedChannel` là công cụ test handler và decoder không phụ thuộc socket thật. Chính vì vậy nó phù hợp kiểm tra index/ownership, nhưng không tái hiện đầy đủ selector, kernel receive buffer, packet loss hay hành vi mạng đa nền tảng.

## 20. ByteBuf writable và backpressure cấp Channel

Hai khái niệm này thường bị trộn lẫn trong hệ thống gửi dữ liệu lớn:

```text
Ứng dụng tạo ByteBuf
    | buffer.writableBytes() -> còn chỗ ghi trong buffer này?
    v
channel.writeAndFlush(buffer)
    | channel.isWritable() -> Channel đang có quá nhiều pending outbound?
    v
Netty outbound queue -> kernel TCP buffer -> mạng -> peer
```

Giả sử `ByteBuf` có `capacity=64 KiB` và `writerIndex=1 KiB`. Nó vẫn còn chỗ ghi rất lớn, nhưng Channel có thể **không writable** nếu peer đọc chậm và nhiều write đang pending. Khi `channel.isWritable() == false`, ứng dụng phải chủ động giảm tốc độ tạo dữ liệu, giới hạn queue/request/bytes hoặc tạm dừng inbound producer theo thiết kế.

`WRITE_BUFFER_WATER_MARK` là ngưỡng để Netty phát tín hiệu writability cho outbound pending, **không phải một giới hạn memory tuyệt đối**. Không tăng capacity buffer hoặc gọi `ensureWritable` chỉ để “xử lý” Channel không writable: đó là hai vấn đề khác nhau.

Ví dụ handler signal:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeProducerIfPaused();
    } else {
        pauseProducer();
    }
    ctx.fireChannelWritabilityChanged();
}
```

Các hàm `resumeProducerIfPaused`, `pauseProducer` là API do ứng dụng tự định nghĩa; nên thực hiện rất nhanh trên EventLoop, tránh chặn đọc/ghi của các Channel dùng chung EventLoop.

Nếu có producer hoặc decoder chạy ở worker pool khác, cần làm rõ owner state và giới hạn task queue. Không đọc/sửa indices của cùng một `ByteBuf` đồng thời ở hai thread mà không thiết kế synchronization/ownership phù hợp.

## 21. Những sai lầm thường gặp

| Hiện tượng hoặc cách làm sai | Nguyên nhân | Cách sửa |
|---|---|---|
| `readableBytes()==0` nhưng vẫn parse `getInt(readerIndex)` | Truy cập trong capacity không đồng nghĩa payload đã tới | Kiểm tra đủ bytes readable trước |
| Lấy `capacity()` làm kích thước request | Vùng writable bị xem nhầm là dữ liệu | Dùng `readableBytes()` và validate frame |
| Sau `readByte()` nghĩ writable tự tăng | Reader index tăng nhưng writer index giữ nguyên | Compact nếu phù hợp hoặc cấp buffer mới |
| Gọi `clear()` để “xóa sạch” dữ liệu nhạy cảm | Clear chỉ reset indices | Áp dụng zeroing/retention policy phù hợp |
| Gọi `clear()` khi frame TCP mới nhận một phần | Mất header/payload còn chờ | Dùng decoder cumulation hoặc giữ unread bytes |
| Dùng `setByte` rồi quên `writerIndex` | Bytes đã đặt không thuộc vùng readable | Dùng `writeByte` hoặc quản lý index chính xác |
| Tăng writer index qua vùng chưa ghi | Phát tán dữ liệu không hợp lệ/cũ | Chỉ công bố vùng đã khởi tạo |
| Dùng `readSlice` rồi đưa sang async task không retain | Buffer có thể bị release khi handler kết thúc | `readRetainedSlice` hoặc `copy()` với ownership rõ |
| Release `ByteBuf` ngay sau khi `writeAndFlush` | Double release/use-after-free | Bàn giao ownership cho pipeline |
| Không release ByteBuf trong queue tự quản lý | Rò heap/direct memory | Cleanup theo close/timeout/retry |
| Lấy `buf.isWritable()` làm chỉ báo network flow control | Chỉ báo còn chỗ trong buffer | Kiểm tra `channel.isWritable()` và watermark |
| Tin rằng `ensureWritable(n)` tạo ra n byte payload | Chỉ tạo khả năng ghi, không thay writer index | Phải thật sự ghi/khởi tạo bytes |
| Decoder tiêu thụ header rồi return khi payload thiếu | Mất ranh giới frame | Peek trước hoặc mark/reset reader index |
| Không giới hạn length từ client | OOM/cumulation vô hạn | Giới hạn frame, timeout, quota |
| Compact trong lúc view khác giữ dữ liệu | View chia sẻ storage thấy nội dung bị dịch chuyển | Bảo đảm ownership, copy hoặc tránh compact |
| Cho rằng một lần channelRead = một message TCP | TCP không có ranh giới message | Dùng framing và kiểm thử phân mảnh |
| Đọc buffer sau `release()` | Reference không còn hợp lệ | Thiết kế vòng đời rõ, release một lần đúng ownership |

## 22. Bài tập thực hành

### Bài A — Tự vẽ vùng hợp lệ

Cho `capacity=16`, `readerIndex=5`, `writerIndex=11`. Hãy tính `readableBytes` và `writableBytes`, đánh dấu các offset thuộc vùng đã tiêu thụ, readable và writable.

**Đáp án:** readable=6, writable=5. Consumed `[0,5)`, readable `[5,11)`, writable `[11,16)`.

### Bài B — Phân biệt get/read và set/write

Dùng `ByteBuf` ban đầu capacity 8. Ghi 4 byte, gọi `getByte(1)`, rồi `readByte()`, sau đó `setByte(1,...)` và `writeByte(...)`. In reader/writer/readable/writable sau mỗi bước; giải thích vì sao `get` và `set` không dịch chuyển index.

### Bài C — Compact dữ liệu chưa đọc

Ghi 6 byte vào buffer capacity 8, tiêu thụ 4 byte rồi gọi `discardReadBytes()`. Trình bày byte nào còn lại và các chỉ số mới. Tạo thêm một `slice` trước khi compact để thảo luận vì sao chia sẻ backing memory có thể gây sai lệch nếu view còn được dùng.

### Bài D — Decoder chịu được TCP fragmentation

Chạy `ByteBufFrameDecoderCheck` rồi sửa input thành 4 phần (1, 2, 3 và phần còn lại). Viết assertion rằng decoder không phát frame trước khi đủ. Thử hai frame trong một lần `writeInbound`.

### Bài E — Bảo vệ giới hạn frame

Cho header khai báo length rất lớn, âm hoặc 0. Yêu cầu decoder báo protocol error có kiểm soát thay vì gọi `ensureWritable` hoặc cấp phát theo length không tin cậy. Đặt thêm idle timeout trong integration test để xử lý client gửi frame dở dang lâu.

### Bài F — Kiểm thử data leak qua vùng writable

Tạo `ByteBuf` capacity 64, chỉ ghi chuỗi `"OK"`. Chứng minh rằng mảng nhận từ `getBytes(readerIndex, byte[readableBytes])` dài 2, không phải 64. Giải thích vì sao việc gửi 64 byte tự tạo mảng từ capacity có thể đưa dữ liệu không thuộc payload ra mạng.

### Bài G — Tương tác với outbound backpressure

Trong `ByteBufTcpLoopbackDemo`, cho server gửi nhiều response tới client đọc chậm. Đặt write-buffer watermark nhỏ; log `channel.isWritable()`, `buf.readableBytes()` và `buf.writableBytes()`. Chứng minh ba đại lượng có ý nghĩa khác nhau. Không dùng `Thread.sleep` trong EventLoop; dùng event hoặc công cụ tạo tải bên ngoài.

### Câu hỏi nhanh

1. **`readableBytes()` tính thế nào?** `writerIndex-readerIndex`.
2. **`writableBytes()` tính thế nào?** `capacity-writerIndex`.
3. **`readerIndex` tăng thì `writableBytes` tự tăng?** Không.
4. **`getInt(readerIndex)` có tiêu thụ header không?** Không.
5. **`readInt()` có thể đọc 4 byte khi chỉ còn 3 readable?** Không, sẽ lỗi phạm vi.
6. **`setByte(0, value)` có tự làm byte đó readable?** Không, writer index không tăng.
7. **`ensureWritable(100)` có ghi 100 byte không?** Không, nó chỉ bảo đảm chỗ ghi nếu có thể.
8. **`clear()` có xóa dữ liệu cũ khỏi bộ nhớ?** Không.
9. **`discardReadBytes()` làm gì?** Dồn byte chưa đọc về đầu và điều chỉnh indices để tái sử dụng vùng.
10. **`ByteBuf.isWritable()` có cùng nghĩa `Channel.isWritable()` không?** Không.
11. **`readRetainedSlice()` có copy độc lập payload không?** Không nhất thiết; nó tạo view có reference count giữ lại.
12. **Một lần TCP `channelRead` có chắc là một frame?** Không, cần decoder/framing.
13. **`capacity()` có luôn bằng payload length?** Không.
14. **Khi `SimpleChannelInboundHandler<ByteBuf>` nhận message, có thể giữ tham chiếu sau callback mà không retain/copy không?** Không an toàn.

## 23. Checklist trước khi đưa ByteBuf vào pipeline

- [ ] Độ dài nội dung được lấy từ **`readableBytes()`** hoặc protocol frame length đã validate, không phải capacity.
- [ ] Mọi `readInt/readBytes/readSlice` có kiểm tra đủ byte readable trước khi tiêu thụ.
- [ ] Header length do peer cung cấp được kiểm tra không âm, có upper bound và không gây overflow.
- [ ] `get/set` và `read/write` được dùng đúng theo chủ ý thay đổi index.
- [ ] Không tăng `writerIndex` quá vùng thực sự đã ghi.
- [ ] Không gọi `clear/discardReadBytes` khi còn dữ liệu/view đang cần giữ.
- [ ] ByteBuf chuyển qua pipeline/async task có ownership rõ: copy, retain/release hoặc transfer đúng một lần.
- [ ] Không truy cập ByteBuf sau khi reference cuối đã release.
- [ ] Client chậm/backpressure được xử lý ở **Channel**, không nhầm với chỗ ghi của buffer.
- [ ] Pipeline TCP có framing; decoder chịu được partial header và partial payload.
- [ ] Có giới hạn frame, request in-flight, queue bytes, timeout và cleanup khi đóng Channel.
- [ ] Có test `EmbeddedChannel` cho fragmented/combined frames, invalid length và ByteBuf lifetime.

## 24. Tổng kết

**`readableBytes()` mô tả dữ liệu chưa đọc trong `[readerIndex, writerIndex)`; `writableBytes()` mô tả vùng còn có thể ghi ngay trong `[writerIndex, capacity)`.** Hai khoảng này gắn với chỉ số của chính `ByteBuf`, không phải kích thước TCP packet, độ dài request trên mạng hay tình trạng writability của `Channel`.

Hãy luôn nhớ: **read/get khác nhau ở cách thay đổi reader index; write/set khác nhau ở cách thay đổi writer index; clear không xóa dữ liệu; discardReadBytes chỉ tái bố trí vùng unread; ensureWritable không tạo payload; capacity không phải nội dung hợp lệ**. Khi kết hợp với framing, `ByteToMessageDecoder`, ownership/reference counting và backpressure, việc đọc ghi Netty trở nên có thể kiểm chứng, an toàn trước dữ liệu phân mảnh và tránh gửi nhầm vùng nhớ không thuộc thông điệp.
