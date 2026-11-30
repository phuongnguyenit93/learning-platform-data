# Đánh dấu, khôi phục chỉ mục và đọc thăm dò

## 1. Bài toán: đọc thử dữ liệu nhưng chưa chắc đã có đủ một thông điệp

Trong TCP, một lần đọc từ socket có thể chỉ nhận **một phần** của message ứng dụng. Ví dụ giao thức quy định mỗi frame gồm **4 byte độ dài big-endian** và tiếp theo là đúng số byte payload:

```text
Frame: [ length: 4 bytes ][ payload: length bytes ]

Ví dụ:
00 00 00 05 68 65 6C 6C 6F
|-- len=5 ---| h  e  l  l  o

Lần nhận #1: 00 00
Lần nhận #2: 00 05 68 65
Lần nhận #3: 6C 6C 6F
```

Nếu handler lập tức gọi `readInt()` khi mới có hai byte đầu, Netty không thể đọc đủ header. Nếu handler đã đọc được bốn byte header nhưng payload chưa đủ mà vẫn tiếp tục, nó sẽ để chỉ mục đọc ở giữa frame. Ở lần nhận tiếp theo, code có thể **hiểu sai payload thành header**.

`ByteBuf` cung cấp ba nhóm công cụ để xử lý tình huống này:

1. **Đánh dấu/khôi phục vị trí:** `markReaderIndex()` và `resetReaderIndex()` để thử đọc rồi quay lại một điểm đã đánh dấu.
2. **Đọc thăm dò không thay đổi chỉ mục:** các phương thức `getByte()`, `getInt()`, `getUnsignedShort()`, `getBytes()`... với chỉ số tuyệt đối.
3. **Kiểm tra số byte trước khi đọc:** `readableBytes()`, `isReadable(int)` và các phép kiểm tra giới hạn trước `read*()`.

Bài học thuộc chương **ByteBuf** của module **RUNTIME_NETWORK_ENGINE_NETTY**, nhằm xây dựng TCP/UDP client/server bất đồng bộ, hiểu `EventLoop`, `ChannelPipeline`, codec, reference counting, backpressure, TLS và kiểm thử bằng `EmbeddedChannel`. Chủ đề trọng tâm là **đánh dấu, khôi phục chỉ mục và đọc thăm dò**, không phải “đọc thử rồi nuốt dữ liệu” hoặc chờ blocking tới khi socket có đủ byte.

Sau bài học, bạn sẽ biết lựa chọn giữa `read*()`, `get*()` và mark/reset; viết bộ phân tích frame không ăn mất dữ liệu khi input chưa đủ; xử lý input lỗi một cách an toàn; và tự kiểm tra hành vi bằng các test có thể lặp lại.

## 2. Bốn vùng quan trọng trong ByteBuf

`ByteBuf` có hai chỉ mục thường trực là `readerIndex` và `writerIndex`, cùng một `capacity`. Quan hệ hợp lệ:

\[
0 \leq \text{readerIndex} \leq \text{writerIndex} \leq \text{capacity}
\]

Một buffer có thể được nhìn như sau:

```text
                   ByteBuf (capacity = 12 bytes)
       0          3                    8              12
       |----------|--------------------|---------------|
       | đã đọc   |   đọc được         | còn chỗ ghi   |
       |----------|--------------------|---------------|
                  ^                    ^
             readerIndex=3       writerIndex=8

readableBytes() = writerIndex - readerIndex = 5
writableBytes() = capacity - writerIndex = 4
```

| Thành phần | Ý nghĩa | Cách thay đổi thường gặp |
| --- | --- | --- |
| `readerIndex()` | Điểm đọc tiếp theo. | `read*()`, `skipBytes()`, `readerIndex(newIndex)`, `resetReaderIndex()`. |
| `writerIndex()` | Điểm sau byte cuối cùng đã được ghi vào vùng logic. | `write*()`, `writerIndex(newIndex)`, `resetWriterIndex()`. |
| `capacity()` | Dung lượng có thể truy cập theo kiểu địa chỉ tuyệt đối của buffer. | Có thể khác nhau giữa buffer mở rộng, fixed-size, slice. |
| `readableBytes()` | Số byte logic còn để đọc: `writerIndex - readerIndex`. | Giảm khi đọc, tăng khi ghi thêm hoặc di chuyển chỉ mục. |
| `writableBytes()` | Khoảng chưa được sử dụng sau `writerIndex`. | Giảm khi ghi, có thể tăng sau grow/clear/đổi chỉ mục. |
| `maxCapacity()` | Giới hạn capacity theo đối tượng/cấu hình buffer. | Không phải giới hạn frame/protocol mặc định. |

Các lệnh `readByte()`, `readShort()`, `readInt()` thường làm `readerIndex` tiến lên tương ứng 1, 2, 4 byte. Các lệnh `write*()` tiến `writerIndex`. Ngược lại, các lệnh `get*()` và `set*()` sử dụng **chỉ số tuyệt đối** và không di chuyển `readerIndex/writerIndex` tương ứng.

### 2.1. Ví dụ ngắn về việc chỉ mục di chuyển

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.buffer(8);
try {
    buf.writeByte(0x11);
    buf.writeByte(0x22);
    buf.writeByte(0x33);

    // Sau write: readerIndex = 0, writerIndex = 3.
    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 3;
    assert buf.readableBytes() == 3;

    int first = buf.readUnsignedByte(); // 0x11
    assert first == 0x11;
    assert buf.readerIndex() == 1;
    assert buf.readableBytes() == 2;

    int peek = buf.getUnsignedByte(buf.readerIndex()); // 0x22
    assert peek == 0x22;
    assert buf.readerIndex() == 1; // get không tiêu thụ.
} finally {
    buf.release(); // Vì ví dụ tự cấp phát buffer.
}
```

**Đừng nhầm “đã đọc” với “dữ liệu bị xóa”.** Di chuyển `readerIndex` không xóa các byte ở vùng trước nó. `clear()` đặt reader/writer index về 0 để **tái sử dụng logic** vùng nhớ; nó không phải thao tác xóa dữ liệu bí mật.

## 3. Đánh dấu và khôi phục chỉ mục đọc

### 3.1. `markReaderIndex()` / `resetReaderIndex()` làm gì?

Hai phương thức này làm việc với **một checkpoint của readerIndex trên chính ByteBuf đó**:

- `buf.markReaderIndex()`: lưu giá trị `readerIndex` hiện tại thành *marked reader index*.
- Các lời gọi `read*()` hoặc `skipBytes()` sau đó có thể làm readerIndex tiến lên.
- `buf.resetReaderIndex()`: đưa `readerIndex` về vị trí đã đánh dấu, **nếu vị trí ấy vẫn hợp lệ với trạng thái hiện tại của buffer**.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.wrappedBuffer(
    new byte[] { 0x10, 0x20, 0x30, 0x40 }
);
try {
    buf.markReaderIndex();              // mark = 0
    int a = buf.readUnsignedByte();     // 0x10, reader = 1
    int b = buf.readUnsignedByte();     // 0x20, reader = 2

    buf.resetReaderIndex();             // reader = 0
    int again = buf.readUnsignedByte(); // 0x10, reader = 1

    assert a == 0x10;
    assert b == 0x20;
    assert again == 0x10;
} finally {
    buf.release();
}
```

Lệnh reset **không đọc thêm dữ liệu từ mạng**. Nó chỉ đổi một con số: vị trí sẽ được đọc tiếp ở **cùng vùng byte**. Nhờ vậy, parser có thể thử đọc header rồi quay lại nếu payload chưa đủ.

### 3.2. Một ByteBuf chỉ có một reader mark tại một thời điểm

Gọi `markReaderIndex()` lần nữa sẽ **ghi đè checkpoint reader trước đó**:

```text
readerIndex = 0
markReaderIndex()     -> mark = 0
readByte()            -> reader = 1
markReaderIndex()     -> mark = 1  (mark=0 không còn)
readByte()            -> reader = 2
resetReaderIndex()    -> reader = 1
```

Vì vậy mark/reset **không phải stack checkpoint lồng nhau**. Nếu parser nhiều tầng cùng gọi `markReaderIndex()` trên một buffer, parser bên trong có thể ghi đè mark của parser bên ngoài. Khi cần nhiều checkpoint, hãy lưu các vị trí vào **biến cục bộ** rõ ràng và khôi phục bằng `readerIndex(savedIndex)` sau khi kiểm tra bất biến.

Ví dụ:

```java
int frameStart = buf.readerIndex();
try {
    // Chỉ tiến readerIndex sau khi đã kiểm tra đủ byte cần thiết.
    // ...
} finally {
    if (needRollback) {
        buf.readerIndex(frameStart);
    }
}
```

Đây là snippet minh họa: biến `needRollback` và các bước parse do ứng dụng xác định. **Không cố reset một saved index đã vượt `writerIndex` hiện tại** sau khi buffer bị clear/compact/thay đổi cấu trúc.

### 3.3. Reset khi nào, commit khi nào?

Một mô hình an toàn là:

1. Đặt mark **ngay trước khi đọc phần có thể chưa hoàn chỉnh**.
2. Kiểm tra có đủ byte cho những trường kích thước cố định.
3. Nếu đọc được header, kiểm tra giá trị hợp lệ và giới hạn.
4. Nếu payload chưa đủ, gọi `resetReaderIndex()` rồi **trả quyền điều khiển** để lần nhận tiếp xử lý tiếp.
5. Nếu hoàn tất, đọc payload và **không reset**: readerIndex tiến qua toàn bộ frame.

Lưu ý: **input lỗi khác input chưa đủ**. Với frame length âm hoặc vượt giới hạn, không nên reset rồi đợi mãi. Phải báo lỗi protocol và đóng hoặc loại bỏ kết nối theo chính sách.

## 4. Đánh dấu và khôi phục chỉ mục ghi

### 4.1. `markWriterIndex()` / `resetWriterIndex()`

`ByteBuf` còn có checkpoint độc lập cho phía ghi:

- `markWriterIndex()` lưu `writerIndex` hiện tại.
- `write*()` tăng writerIndex khi ghi dữ liệu.
- `resetWriterIndex()` trả writerIndex về vị trí đã mark, **nếu không vi phạm `readerIndex <= writerIndex`**.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.buffer(8);
try {
    buf.writeByte(0x41);       // 'A'; writerIndex = 1
    buf.markWriterIndex();     // mark writer = 1

    buf.writeByte(0x42);       // 'B'; writerIndex = 2
    buf.writeByte(0x43);       // 'C'; writerIndex = 3

    buf.resetWriterIndex();    // writerIndex = 1
    assert buf.readableBytes() == 1;

    buf.writeByte(0x44);       // 'D', ghi đè vị trí index 1
    assert buf.readableBytes() == 2;
    assert buf.readUnsignedByte() == 0x41;
    assert buf.readUnsignedByte() == 0x44;
} finally {
    buf.release();
}
```

**Điểm then chốt:** khôi phục writerIndex chỉ **rollback phần nhìn thấy được qua các chỉ mục logic**, **không xóa byte đã từng ghi trong bộ nhớ**. Các byte cũ có thể vẫn tồn tại trong capacity cho đến khi bị ghi đè. Không sử dụng thao tác này làm cơ chế xóa dữ liệu nhạy cảm.

### 4.2. Mark writer không rollback một write đã phát ra socket

Nếu bạn đã gọi `ctx.writeAndFlush(msg)`, việc `resetWriterIndex()` trên một buffer khác **không thể thu hồi dữ liệu đã đi vào outbound pipeline**, cũng không hủy callback/future hay side effect mạng. Writer mark chỉ có ý nghĩa **trước khi chuyển ownership** của message, khi ứng dụng còn đang xây dựng dữ liệu cục bộ.

Ví dụ tạo frame length-prefixed theo kiểu **dự phòng chỗ ghi header**:

```java
import io.netty.buffer.ByteBuf;
import java.nio.charset.StandardCharsets;

ByteBuf frame = ctx.alloc().buffer(); // ctx: ChannelHandlerContext
boolean transferred = false;
try {
    int headerIndex = frame.writerIndex();
    frame.writeInt(0); // Chừa 4 byte header, writerIndex tiến lên 4.

    int payloadStart = frame.writerIndex();
    frame.writeCharSequence("hello", StandardCharsets.UTF_8);
    int payloadLength = frame.writerIndex() - payloadStart;

    // setInt thay byte ở vị trí tuyệt đối, không đổi writerIndex.
    frame.setInt(headerIndex, payloadLength);

    ctx.writeAndFlush(frame); // Chuyển ownership cho outbound.
    transferred = true;
} finally {
    if (!transferred) {
        frame.release(); // Nếu chưa chuyển ownership.
    }
}
```

Mẫu này thường **đơn giản hơn** dùng writer mark khi cần điền header sau khi biết độ dài. Nếu muốn gửi nhiều frame, lưu từng buffer và xử lý ownership, giới hạn kích thước, lỗi encode và backpressure. Trong ứng dụng production phải bảo đảm nhánh exception khi submit write được xử lý rõ ràng; ví dụ trên chỉ nhằm giải thích vai trò của `setInt` và writerIndex.

### 4.3. Khôi phục writerIndex có điều kiện

Nếu readerIndex đã vượt vị trí marked writer, Netty không cho giảm writerIndex xuống dưới readerIndex. Ví dụ bạn mark writer lúc chỉ có 1 byte, sau đó ghi thêm, đọc quá byte đầu tiên rồi reset writer: thao tác có thể ném lỗi do vi phạm bất biến.

Với một encoder dùng writer mark, quy trình nên là **ghi dự phòng → xác nhận dữ liệu hợp lệ → commit**, trước khi một consumer khác có thể đọc và di chuyển readerIndex.

## 5. Đọc thăm dò: `get*()` khác `read*()`

### 5.1. `get*()` nhìn tại một vị trí, không tiêu thụ

Nếu chỉ cần xem các byte sắp tới để quyết định một nhánh xử lý, phương thức `get*` thường tốt hơn việc `read*` rồi reset:

```java
// Chỉ đọc header nếu ít nhất 4 byte đã có trong vùng readable.
if (buf.readableBytes() >= 4) {
    int candidateLength = buf.getInt(buf.readerIndex());
    // readerIndex không đổi.
}
```

Ngược lại:

```java
buf.markReaderIndex();
int candidateLength = buf.readInt(); // readerIndex tăng 4.
buf.resetReaderIndex();              // Quay lại readerIndex cũ.
```

Cả hai có thể đọc cùng giá trị khi input đủ, nhưng cách thứ nhất không cần thay đổi state đọc.

| Phương thức | Tham chiếu vị trí | Dịch readerIndex? | Dùng khi |
| --- | --- | --- | --- |
| `readByte()` / `readUnsignedByte()` | Reader hiện tại | Có, 1 byte | Quyết định **tiêu thụ** byte. |
| `readShort()` / `readInt()` | Reader hiện tại | Có, 2/4 byte | Parse trường cố định khi đã đủ. |
| `readBytes(dst)` | Reader hiện tại | Có theo số byte | Chép phần dữ liệu và **tiêu thụ**. |
| `skipBytes(n)` | Reader hiện tại | Có, `n` byte | Bỏ qua phần dữ liệu đã validate. |
| `getByte(index)` / `getUnsignedByte(index)` | Chỉ số tuyệt đối | Không | Xem trước 1 byte. |
| `getUnsignedShort(index)` / `getInt(index)` | Chỉ số tuyệt đối | Không | Xem trước một header. |
| `getBytes(index, dst)` | Chỉ số tuyệt đối | Không | Copy dữ liệu để parse mà không tiêu thụ. |
| `setInt(index, value)` | Chỉ số tuyệt đối | Không đổi writerIndex | Điền header đã dự phòng. |
| `readSlice(n)` / `readRetainedSlice(n)` | Reader hiện tại | Có, `n` byte | Tách message sau khi xác định đủ dữ liệu. |

**Phân biệt:** `readRetainedSlice(n)` vừa dịch readerIndex vừa tạo view **giữ thêm reference**. `getInt(index)` không dịch readerIndex nhưng **vẫn yêu cầu index hợp lệ**.

### 5.2. Không được đọc vượt vùng readable chỉ vì capacity còn lớn

Một bẫy tinh vi: nhiều phương thức `get*` kiểm tra **index theo vùng capacity**, không có nghĩa những byte tại đó đã thuộc vùng dữ liệu được writer “xuất bản”. Đọc các byte sau `writerIndex` có thể thấy dữ liệu cũ/chưa có ý nghĩa.

Vì vậy, **trước khi peek**, phải kiểm tra phần muốn đọc nằm trong `[readerIndex, writerIndex)`:

```java
int start = buf.readerIndex();

// ĐÚNG: ít nhất 4 byte thực sự đã có để đọc.
if (buf.readableBytes() >= 4) {
    int length = buf.getInt(start);
}

// SAI: capacity >= 4 không bảo đảm đã có 4 byte mới từ socket.
if (buf.capacity() >= 4) {
    // int unsafeLength = buf.getInt(start);  // Không làm thế.
}
```

Bất kể dùng heap/direct/pooled `ByteBuf`, code phải coi byte chưa nằm trong vùng readable là **không thuộc message hợp lệ**. Không dùng `capacity()` thay cho `readableBytes()`.

### 5.3. Đọc số không dấu và endianness

Các giao thức thường mã hóa các trường length/version dưới dạng unsigned:

```java
if (buf.isReadable(2)) {
    int version = buf.getUnsignedByte(buf.readerIndex());
    int flags = buf.getUnsignedByte(buf.readerIndex() + 1);
}
```

`readByte()` trả về kiểu `byte` có dấu; nếu giá trị là `0xFF`, Java biểu diễn thành -1. `readUnsignedByte()`/`getUnsignedByte()` trả về giá trị 0–255 trong `short`/`int` tùy API. Với length 2 byte, `getUnsignedShort()` đưa ra dải 0–65.535.

`ByteBuf` mặc định theo **big-endian** cho các phương thức như `readInt()`/`getInt()` trong các trường hợp thông dụng; nếu protocol little-endian, dùng các biến thể `readIntLE()`/`getIntLE()` hoặc cách cấu hình byte order tương ứng. Sender/receiver không đồng ý endianness sẽ khiến độ dài bị diễn giải sai, có thể dẫn đến yêu cầu cấp phát khổng lồ hoặc parse frame lỗi.

## 6. Một parser dùng mark/reset cho frame chưa đầy đủ

Giả sử frame có 4 byte độ dài có dấu, theo big-endian, tối đa 1 MiB payload:

```text
[ 4-byte payloadLength ][ payloadLength bytes ]

Frame "hi":
00 00 00 02 68 69
```

Một lần gọi parse chỉ có thể hoàn tất **khi cả header và payload đã có**. Code minh họa quy tắc, giả sử input là buffer **tích lũy** (cumulation) chứa byte từ những lần đọc trước:

```java
import io.netty.buffer.ByteBuf;
import io.netty.handler.codec.CorruptedFrameException;

// Trong một parser được gọi trên buffer đang tích lũy input.
private static final int MAX_PAYLOAD = 1024 * 1024;

private static ByteBuf tryDecodeOneFrame(ByteBuf in) {
    if (in.readableBytes() < Integer.BYTES) {
        return null; // Header chưa đủ, chưa hề dịch readerIndex.
    }

    in.markReaderIndex(); // Nhớ đầu frame.
    int length = in.readInt(); // Đã đọc 4 byte header.

    if (length < 0 || length > MAX_PAYLOAD) {
        throw new CorruptedFrameException(
            "Illegal length: " + length);
    }

    if (in.readableBytes() < length) {
        in.resetReaderIndex(); // Header phải được parse lại lần sau.
        return null;
    }

    // Đã đủ: hoàn tất frame, không reset readerIndex.
    // Caller nhận một reference riêng và phải release khi xong.
    return in.readRetainedSlice(length);
}
```

**Tại sao phải reset khi payload chưa đủ?** Sau `readInt()`, readerIndex đã tăng 4. Nếu không reset, vòng gọi kế tiếp có thể parse 4 byte payload đầu thành length, làm hỏng đồng bộ frame.

**Tại sao không reset khi length lỗi?** Vì đây không phải tình huống “thiếu input”. Nếu reset rồi đợi tiếp, cùng header độc hại vẫn ở đầu buffer và parser có thể lặp lại vô hạn. Cần fail protocol, đóng kết nối hoặc chuyển trạng thái theo chính sách rõ ràng.

**Giới hạn quan trọng của snippet:** `ByteBuf` phải thực sự chứa dữ liệu **tích lũy** qua nhiều lần nhận. Nếu mỗi lần network read đưa một `ByteBuf` riêng rồi giải phóng ngay, reset trên buffer cũ không khiến các chunk tự ghép lại. Trong Netty hãy dùng `ByteToMessageDecoder` hoặc một framing decoder được thiết kế cho việc tích lũy.

### 6.1. Từng đợt nhận diễn biến thế nào?

Cho frame `00 00 00 05 68 65 6C 6C 6F`:

| Lần gọi decode | Số byte readable lúc vào | Diễn biến | ReaderIndex sau xử lý (tương đối) |
| --- | ---: | --- | --- |
| #1: `00 00` | 2 | Không đủ header, return. | 0 |
| #2: thêm `00 05 68 65` | 6 | Đọc length = 5; payload hiện có 2/5 byte; reset. | 0 |
| #3: thêm `6C 6C 6F` | 9 | Đọc length = 5 và payload 5 byte; xuất frame. | 9 |
| #4: có một frame mới | Theo input mới | Bắt đầu parse từ readerIndex hiện tại. | Tùy số frame tiêu thụ |

Các index ở đây là **vị trí logic tương đối trong buffer tích lũy**, không phải offset tuyệt đối suốt vòng đời kết nối. Netty có thể thay/copy/compact cumulation giữa các lần gọi decode.

### 6.2. Cây quyết định: thiếu dữ liệu thì khôi phục, sai dữ liệu thì báo lỗi

```mermaid
flowchart TD
    A["Bắt đầu decode"] --> B{"Có đủ 4 byte header?"}
    B -->|Không| R0["Return, chưa tiêu thụ"]
    B -->|Có| C["markReaderIndex; readInt length"]
    C --> D{"Length hợp lệ?"}
    D -->|Không| X["Ném CorruptedFrameException"]
    D -->|Có| E{"Đủ length byte payload?"}
    E -->|Không| R1["resetReaderIndex; return"]
    E -->|Có| F["readRetainedSlice(length); out.add(frame)"]
    F --> G["Commit readerIndex, tiếp tục xử lý"]
```

Sự khác nhau giữa nhánh **incomplete** và **malformed** rất quan trọng: nhánh thiếu dữ liệu giữ lại header và chờ thêm byte; nhánh lỗi không được retry vô hạn cùng một header sai.

## 7. ByteToMessageDecoder: kết hợp mark/reset và tích lũy TCP

### 7.1. Vì sao nên dùng decoder thay vì tự xử lý từng channelRead?

`ByteToMessageDecoder` được thiết kế để nhận các mảnh `ByteBuf` inbound, tích lũy chúng theo chính sách của Netty và gọi `decode(ctx, in, out)` khi có thể tạo message. Nó giúp tránh các lỗi khi tự ghép từng TCP chunk.

Bên trong `decode`:

- **Đủ một frame:** tiêu thụ byte và `out.add(frame)` để chuyển message đến handler sau.
- **Chưa đủ một frame:** không thay đổi phần input chưa hoàn chỉnh (hoặc khôi phục readerIndex về đầu frame) rồi return.
- **Dữ liệu lỗi:** ném `CorruptedFrameException` hoặc ngoại lệ decoder thích hợp để ứng dụng đóng/khoanh vùng lỗi.
- **Nhiều frame đã có sẵn:** decoder có thể được Netty gọi tiếp để xuất các frame còn lại theo contract; phải bảo đảm mỗi lần tạo message đều có tiến triển hữu hạn.

### 7.2. Ví dụ decoder đầy đủ

Ví dụ này dùng API Netty 4.1.x quen thuộc:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class ProbeFrameDecoder extends ByteToMessageDecoder {

    private static final int HEADER_SIZE = Integer.BYTES;
    private static final int MAX_PAYLOAD = 1024 * 1024; // 1 MiB

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < HEADER_SIZE) {
            // Không đọc một header dở dang.
            return;
        }

        // Checkpoint đầu frame: nếu chưa đủ payload, phải quay lại.
        in.markReaderIndex();

        int length = in.readInt(); // Header 4 byte, big-endian.

        if (length < 0 || length > MAX_PAYLOAD) {
            // Lỗi protocol, không phải một frame thiếu dữ liệu.
            throw new CorruptedFrameException(
                "Invalid payload length: " + length);
        }

        if (in.readableBytes() < length) {
            // Đã đọc header nhưng payload chưa đủ.
            in.resetReaderIndex();
            return;
        }

        // Header và payload đã đầy đủ: commit readerIndex.
        // Tạo retained slice: downstream có ownership rõ ràng.
        out.add(in.readRetainedSlice(length));
    }
}
```

**Giải thích mã:**

1. Kiểm tra `readableBytes() >= 4` trước `readInt()` để không xử lý input dở dang như exception bình thường.
2. Đặt mark ngay trước header; nếu payload chưa đủ, `resetReaderIndex()` đưa về đầu frame.
3. `MAX_PAYLOAD` chặn length âm, length quá lớn trước khi parse payload; các giới hạn read timeout, lượng buffer đang tích lũy và số connection cũng cần được tính riêng.
4. `readRetainedSlice(length)` tạo view chia sẻ bộ nhớ và **tăng reference count** để message phát ra có lifetime hợp lệ sau khi decoder tiếp tục quản lý cumulation.
5. Khi handler phía sau tiêu thụ frame bằng `SimpleChannelInboundHandler<ByteBuf>` mặc định, nó auto-release frame. Nếu giữ frame cho task khác, phải giữ thêm ownership riêng.
6. Nếu len = 0, decoder có thể xuất một frame rỗng; việc cho phép hay cấm rỗng là lựa chọn protocol. Nếu không chấp nhận frame rỗng, thêm kiểm tra rõ ràng trước khi xuất.
7. Khi một payload sai định dạng, ngoại lệ cần được xử lý ở pipeline (ví dụ `exceptionCaught` đóng Channel) để tránh cố parse lại header lỗi.

**Lưu ý về hiệu năng:** cài đặt mark/reset như trên có thể parse lại header khi dữ liệu đến nhiều mảnh; với header ngắn, chi phí đó thường nhỏ, nhưng muốn tối ưu nên **đo** theo workload. Không tự kết luận thuật toán dùng mark luôn nhanh hơn các phương thức `get*`.

### 7.3. Lắp vào TCP pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.buffer.ByteBuf;

ChannelInitializer<SocketChannel> initializer =
    new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new ProbeFrameDecoder());

            ch.pipeline().addLast(
                new SimpleChannelInboundHandler<ByteBuf>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            ByteBuf frame) {
                        // Demo echo: transfer một reference outbound.
                        // Reference inbound sẽ auto-release sau callback.
                        ctx.writeAndFlush(frame.retain())
                           .addListener(
                               ChannelFutureListener.CLOSE_ON_FAILURE);
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx,
                            Throwable cause) {
                        // Thực tế cần metrics/log hạn chế và chính sách lỗi.
                        ctx.close();
                    }
                }
            );
        }
    };
```

**Cảnh báo về ví dụ echo:** pipeline này **chỉ decode inbound**, chưa thêm encoder length-prefix outbound. `ctx.writeAndFlush(frame.retain())` sẽ gửi **payload thô**, không có 4 byte header, nên **không tương thích** với một client yêu cầu length-prefix cho cả hai chiều. Để có echo đúng giao thức, đặt `LengthFieldPrepender(4)` **phía HEAD** so với business handler:

```java
// Trong initChannel, sau decoder và trước handler nghiệp vụ:
ch.pipeline().addLast(new LengthFieldPrepender(4));
```

Khi đó outbound từ handler đi ngược pipeline qua prepender, ghi header và payload. Đừng thêm hai encoder header khác nhau. Khi compile snippet này, import `io.netty.handler.codec.LengthFieldPrepender`.

### 7.4. Có thể dùng decoder có sẵn thay vì viết tay

Nếu giao thức đúng kiểu length-prefix, `LengthFieldBasedFrameDecoder` là lựa chọn phổ biến, ví dụ:

```java
ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(
        1_048_580, // maxFrameLength: 4 byte header + 1 MiB payload
        0,         // lengthFieldOffset
        4,         // lengthFieldLength
        0,         // lengthAdjustment
        4          // initialBytesToStrip
    )
);
```

Decoder có sẵn xử lý chuyện ghép chunk và frame length theo contract của nó. Viết decoder riêng bằng mark/reset hữu ích khi học cơ chế hoặc khi protocol có header đặc biệt (magic/version/flags/checksum), nhưng không nên lặp lại mã framing thủ công nếu decoder chuẩn đã đáp ứng đầy đủ.

## 8. Cách thay thế: peek header trước, chỉ tiêu thụ khi đủ frame

Không bắt buộc phải dùng mark/reset. Ta có thể dùng `getInt(readerIndex)` để **đọc thăm dò**, sau đó chỉ dịch readerIndex khi frame đã hoàn chỉnh:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class PeekFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER = 4;
    private static final int MAX_PAYLOAD = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

        if (in.readableBytes() < HEADER) {
            return;
        }

        int start = in.readerIndex();
        int length = in.getInt(start); // Không đổi readerIndex.

        if (length < 0 || length > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Illegal frame length: " + length);
        }

        // Tránh overflow của HEADER + length bằng cách kiểm tra
        // hai vế với readableBytes() hiện tại.
        if (in.readableBytes() - HEADER < length) {
            return; // Reader index vẫn nguyên tại đầu frame.
        }

        in.skipBytes(HEADER);           // Commit header.
        out.add(in.readRetainedSlice(length)); // Commit payload.
    }
}
```

So sánh:

| Tiêu chí | Mark/read/reset | Peek/get rồi commit |
| --- | --- | --- |
| Có di chuyển readerIndex lúc kiểm tra header? | Có, rồi reset nếu thiếu. | Không. |
| Có lưu checkpoint trong ByteBuf? | Có, qua `markReaderIndex`. | Không cần. |
| Có nguy cơ bị ghi đè mark nếu parse lồng nhau? | Có, nếu nhiều lớp dùng cùng reader mark. | Không dùng mark nên ít ràng buộc hơn. |
| Đọc đủ frame rồi tiêu thụ? | Có, khi không reset. | Có, bằng `skipBytes` và `readRetainedSlice`. |
| Đọc length sai/độc hại cần fail? | Có. | Có. |
| Có bắt buộc nhanh hơn? | Không. | Không; phải benchmark trong workload thật. |

Trong nhiều bộ parser **chỉ cần xem length ở đầu frame**, peek bằng `getInt()` rất rõ nghĩa: *không thay đổi trạng thái đọc cho đến khi quyết định commit*. Mark/reset phù hợp hơn khi có nhiều trường **đọc tuần tự**, header biến độ dài hoặc cần tạm thăm dò một nhánh parse.

## 9. Kiểm thử bằng EmbeddedChannel: TCP chia nhỏ và gộp frame

`EmbeddedChannel` cho phép gửi các chunk `ByteBuf` qua decoder mà không mở socket thật. Ta sẽ kiểm tra rằng **không có output khi frame chưa đủ**, và **có đúng output khi phần còn thiếu đến**.

### 9.1. Test 1 — chia header và payload qua ba lần nhận

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

public class ProbeFrameDecoderTest {

    @Test
    void waitsForHeaderAndPayloadThenEmitsOneFrame() {
        EmbeddedChannel ch = new EmbeddedChannel(new ProbeFrameDecoder());

        try {
            // Header 00 00 00 05, payload "hello".
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] { 0x00, 0x00 }));
            assertNull(ch.readInbound());

            // Hoàn tất header, mới có 2/5 byte payload.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] { 0x00, 0x05, 'h', 'e' }));
            assertNull(ch.readInbound());

            // 3 byte payload còn lại.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] { 'l', 'l', 'o' }));

            ByteBuf frame = ch.readInbound();
            assertNotNull(frame);
            try {
                assertEquals("hello",
                    frame.toString(StandardCharsets.UTF_8));
            } finally {
                frame.release(); // Test nhận ownership.
            }

            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Vì decoder đã dùng `readRetainedSlice`, đối tượng mà test lấy từ `readInbound()` có một reference hợp lệ. Test phải `release()` sau khi xác minh; không giữ `ByteBuf` tồn tại ngoài lifetime của test.

### 9.2. Test 2 — một chunk chứa nhiều frame

```java
@Test
void emitsTwoFramesFromOneInboundChunk() {
    EmbeddedChannel ch = new EmbeddedChannel(new ProbeFrameDecoder());

    ByteBuf input = Unpooled.buffer();
    input.writeInt(2).writeBytes(
        "hi".getBytes(StandardCharsets.UTF_8));
    input.writeInt(3).writeBytes(
        "bye".getBytes(StandardCharsets.UTF_8));

    try {
        ch.writeInbound(input);

        ByteBuf first = ch.readInbound();
        ByteBuf second = ch.readInbound();
        try {
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("hi", first.toString(StandardCharsets.UTF_8));
            assertEquals("bye", second.toString(StandardCharsets.UTF_8));
        } finally {
            if (first != null) first.release();
            if (second != null) second.release();
        }

        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Đây là **phương thức test thứ hai** đặt cùng class ở mục 9.1, sử dụng cùng imports. Khi `writeInbound(input)` chấp nhận input, quyền sở hữu message inbound được chuyển cho pipeline; test không gọi `input.release()` lần nữa. Decoder quản lý cumulation và cấp references cho frames được xuất.

### 9.3. Test 3 — mark/reset, peek và các chỉ mục

```java
@Test
void markResetAndPeekRespectReaderIndex() {
    ByteBuf b = Unpooled.wrappedBuffer(
        new byte[] { 0x01, 0x02, 0x03, 0x04, 0x05 });
    try {
        assertEquals(0, b.readerIndex());
        assertEquals(5, b.writerIndex());

        int peek = b.getUnsignedShort(b.readerIndex());
        assertEquals(0x0102, peek);
        assertEquals(0, b.readerIndex()); // Peek không tiêu thụ.

        b.markReaderIndex();
        assertEquals(0x01020304, b.readInt());
        assertEquals(4, b.readerIndex());

        b.resetReaderIndex();
        assertEquals(0, b.readerIndex());
        assertEquals(0x01, b.readUnsignedByte());
    } finally {
        b.release();
    }
}
```

Trong một test thực, cũng nên cố tình đổi mark hai lần để chứng minh **mark mới ghi đè mark cũ**, và thử `readerIndex(savedIndex)` với checkpoint độc lập trong parser lồng nhau.

### 9.4. Test 4 — writer checkpoint không làm mất byte vật lý

```java
@Test
void writerResetRollsBackLogicalLengthOnly() {
    ByteBuf b = Unpooled.buffer(8);
    try {
        b.writeByte(0x11);
        b.markWriterIndex();
        b.writeByte(0x22);

        assertEquals(2, b.writerIndex());

        b.resetWriterIndex();
        assertEquals(1, b.writerIndex());
        assertEquals(1, b.readableBytes());

        b.writeByte(0x33);
        assertEquals(2, b.writerIndex());
        assertEquals(0x11, b.readUnsignedByte());
        assertEquals(0x33, b.readUnsignedByte());
    } finally {
        b.release();
    }
}
```

Test không kiểm tra rằng vùng nhớ `0x22` đã bị xóa; thực tế reset writer chỉ thay đổi **giới hạn dữ liệu logic**.

### 9.5. Test 5 — frame length lỗi

Trường hợp:

- Header length âm.
- Header length vượt `MAX_PAYLOAD`.
- Header length = 0 (nếu protocol cấm).
- Header và payload không bao giờ hoàn thành trước timeout/đóng kênh.

Decoder phải phân biệt **malformed** và **incomplete**. Với malformed, code ném `CorruptedFrameException` (được Netty xử lý theo đường codec exception, có thể được bọc tùy phiên bản), handler ứng dụng phải có chính sách đóng/trả lỗi. Với incomplete, decoder không thể tự biến một kết nối đang im lặng thành lỗi đúng hạn nếu không có **timeout policy**.

Một test malformed có thể kiểm tra exception ở pipeline, còn một integration test phải xác minh Channel không giữ buffered input vô hạn khi peer cố tình gửi length hợp lệ nhưng chỉ cung cấp vài byte payload.

## 10. Sự khác biệt quan trọng: reader mark không thay thế tích lũy

Có ba vấn đề khác nhau:

1. **Thứ tự byte trong một buffer:** do `readerIndex` và `writerIndex` quản lý.
2. **Điểm thử đọc có thể rollback:** do `markReaderIndex/resetReaderIndex` hoặc `get*` hỗ trợ.
3. **Giữ dữ liệu qua nhiều lần socket read:** do cumulation/decoder và ownership quản lý.

Chỉ có hai vấn đề đầu là thuộc kỹ thuật mark/peek. Một ví dụ sai:

```java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    ByteBuf chunk = (ByteBuf) msg;
    chunk.markReaderIndex();
    // Chưa đủ length-prefix -> reset.
    // Nhưng sau đó lại release chunk và mong lần sau nó tồn tại.
}
```

Ngay cả khi readerIndex đã được reset, nếu chunk bị release và không có thành phần nào giữ các byte của lần đọc ấy, **dữ liệu đã mất khỏi state parser**. Cách đúng là dùng `ByteToMessageDecoder`, `LengthFieldBasedFrameDecoder` hoặc cơ chế tích lũy đã được thiết kế cùng giới hạn bộ nhớ và ownership.

### 10.1. Vì sao không nên lưu mark qua nhiều callback như một địa chỉ vĩnh viễn?

`ByteToMessageDecoder` có thể compact, thay cumulation hoặc giải phóng vùng đã tiêu thụ, tùy chính sách và điều kiện runtime. Một **số index tuyệt đối của buffer cũ** có thể không còn là vị trí của cùng byte trong buffer mới. Vì vậy:

- Mark và reset trong **cùng lần gọi `decode`** như ví dụ là cách rõ ràng.
- Không lưu một `readerIndex` cũ vào state rồi kỳ vọng sau nhiều lần gọi decode nó vẫn chỉ đúng cùng byte khi cumulation thay đổi.
- Không lưu `ByteBuf` inbound cũ qua callback mà không giữ reference phù hợp.
- Khi dùng state machine parser dài hơi, hãy thiết kế **trạng thái logic** (giai đoạn header/body, độ dài còn thiếu) và cho decoder quản lý bytes, thay vì giữ “con trỏ” raw vào buffer sẽ thay đổi.

### 10.2. `discardReadBytes()` và `clear()` có thể làm checkpoint mất ý nghĩa

`discardReadBytes()` có thể dồn phần bytes chưa đọc về đầu buffer, thay đổi các giá trị index; `clear()` đặt lại readerIndex/writerIndex để tái sử dụng. Trong trường hợp này, **đừng mặc định** một checkpoint từ trước vẫn đại diện cho cùng dữ liệu vật lý/lô-gic.

Khi code tự quản lý cumulation và có nhu cầu compact, hãy hoàn tất một lần parse/rollback **trước** khi compact và xác định lại vị trí sau khi biến đổi. Không cố reset tới marked index cũ đã vượt giới hạn hiện tại.

## 11. Ownership, slice và reference counting khi đọc thăm dò

### 11.1. get và mark/reset không đổi refCnt

Các lệnh `getByte`, `getInt`, `markReaderIndex` và `resetReaderIndex` **không tăng/giảm reference count**. Chúng chỉ truy cập dữ liệu hoặc thay đổi chỉ mục.

Reference counting liên quan đến **vòng đời buffer**, không phải vị trí đọc:

- `ByteBuf` mới thường bắt đầu với `refCnt() == 1`.
- `retain()` tăng reference count để thêm một chủ thể có quyền giữ lifetime.
- `release()` giảm reference count theo contract; khi về 0, buffer không còn hợp lệ để truy cập.
- `slice()`/`duplicate()` thông thường tạo view chia sẻ backing data, **không tự thêm một reference count riêng**.
- `retainedSlice()`/`retainedDuplicate()` tạo view tương ứng nhưng có thêm reference được giữ.

### 11.2. Phân biệt readSlice và readRetainedSlice

```java
ByteBuf frame = in.readSlice(length);
```

`readSlice(length)` di chuyển readerIndex và tạo view chia sẻ bộ nhớ, **không retain**. Nếu truyền view đó sang handler downstream rồi cumulation của decoder được release hoặc thay đổi lifetime, view có thể không còn sống hợp lệ. Khi dùng `ByteToMessageDecoder` để phát buffer cho handler tiếp theo, cách thường an toàn là:

```java
ByteBuf frame = in.readRetainedSlice(length);
out.add(frame);
```

Đây là một **chuyển giao ownership**: handler/consumer nhận frame phải release khi không còn dùng. Nếu dùng `SimpleChannelInboundHandler<ByteBuf>` mặc định, input frame được auto-release sau `channelRead0`. Nếu handler tiếp tục giữ frame cho công việc async, hãy copy hoặc retain trước khi callback kết thúc, rồi release đúng một lần khi xong.

### 11.3. Không đọc thăm dò sau khi buffer đã release

```java
ByteBuf b = Unpooled.wrappedBuffer(new byte[] { 1, 2, 3 });
b.release();

// SAI: b.getByte(0), b.resetReaderIndex(), b.readByte()
// đều không an toàn vì lifetime đã kết thúc.
```

Mark không phải “tấm vé” giữ bộ nhớ tồn tại. Đặc biệt trong `SimpleChannelInboundHandler<ByteBuf>`, input được tự release sau callback; không lưu `ByteBuf` vào field rồi peek trong scheduled task mà chưa copy/retain.

## 12. Header biến độ dài, magic/version và parser nhiều nhánh

Không phải protocol nào cũng chỉ có header `int length`. Giả sử frame gồm:

```text
[magic: 2 bytes][version: 1 byte][flags: 1 byte]
[payloadLength: 2 bytes unsigned][payload]
```

Tổng header cố định là 6 byte. Ta có thể **peek trước** để quyết định tiếp:

```java
import io.netty.buffer.ByteBuf;
import io.netty.handler.codec.CorruptedFrameException;

static final int HEADER_BYTES = 6;
static final int MAGIC = 0xCAFE;
static final int MAX_PAYLOAD = 8192;

// Trong decode() của ByteToMessageDecoder.
if (in.readableBytes() < HEADER_BYTES) {
    return;
}

int start = in.readerIndex();
int magic = in.getUnsignedShort(start);
int version = in.getUnsignedByte(start + 2);
int flags = in.getUnsignedByte(start + 3);
int length = in.getUnsignedShort(start + 4);

if (magic != MAGIC) {
    throw new CorruptedFrameException("Bad magic");
}
if (version != 1) {
    throw new CorruptedFrameException("Unsupported version");
}
if ((flags & 0xF0) != 0) {
    throw new CorruptedFrameException("Reserved flags not zero");
}
if (length > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Payload too large");
}
if (in.readableBytes() - HEADER_BYTES < length) {
    return; // Toàn bộ header và payload vẫn chưa bị tiêu thụ.
}

in.skipBytes(HEADER_BYTES);
out.add(in.readRetainedSlice(length));
```

Mọi giá trị offset được tính **từ readerIndex hiện tại**, không cố định bắt đầu tại 0. Một cumulation có thể chứa frame trước đã được tiêu thụ, nên `getUnsignedShort(0)` thường là sai.

### 12.1. Khi nào mark/reset thích hợp hơn peek?

Nếu protocol có nhiều nhánh biến độ dài, ví dụ một field optional chỉ có mặt khi một bit flags bật, code có thể rõ hơn khi:

1. Mark đầu một cấu trúc cần parse.
2. Đọc các trường theo thứ tự với `read*`.
3. Trước mỗi phần biến độ dài, kiểm tra `readableBytes()`.
4. Thiếu input thì reset về đầu cấu trúc.
5. Đủ input thì commit chỉ mục.

Nhưng phải giữ một ranh giới rõ: **một mark không phải stack**. Nếu cần parser lồng nhau, hãy lưu `int start = readerIndex()` cho từng tầng và dùng `readerIndex(start)` có kiểm tra, hoặc tách thành parser có state logic rõ ràng.

## 13. Input không tin cậy: kiểm tra trước khi cấp phát và giữ buffer

### 13.1. Không cấp phát dựa vào length chưa validate

Nếu đối tượng peer kiểm soát bốn byte header, nó có thể gửi giá trị như `0x7FFFFFFF`. Nếu server gọi:

```java
int length = in.readInt();
ByteBuf payload = ctx.alloc().buffer(length); // Nguy hiểm nếu chưa validate.
```

một request có thể gây cấp phát rất lớn, OOM, hoặc kéo dài tích lũy. Thay vào đó:

- Kiểm tra header đã có đủ byte.
- Parse length và reject nếu âm, vượt `MAX_PAYLOAD` hoặc không hợp lệ theo protocol.
- Kiểm tra số byte hiện có trước khi đọc payload.
- Giới hạn tổng bytes tích lũy, số request in-flight, số connections và thời gian nhận đủ frame.
- Thực hiện timeout cho peer cố tình gửi phần header/body rồi dừng lại (*slow client*).

### 13.2. Không dùng exception như luồng xử lý bình thường khi thiếu byte

Một anti-pattern:

```java
try {
    int length = in.readInt(); // Chưa kiểm tra đủ header.
    // ...
} catch (IndexOutOfBoundsException ignored) {
    return;
}
```

Đây là cách thiếu rõ ràng: nếu readerIndex đã di chuyển ở các bước trước, catch mà không reset sẽ để parser sai; đồng thời exception có overhead và dễ che lỗi thật. Thường tốt hơn:

```java
if (in.readableBytes() < 4) return;

in.markReaderIndex();
int length = in.readInt();

// Sau khi validate length, nếu chưa đủ payload:
if (in.readableBytes() < length) {
    in.resetReaderIndex();
    return;
}
```

Phải kiểm tra `length` âm/vượt giới hạn trước so sánh như trên. Tránh cộng `length + HEADER` ở kiểu `int` nếu đầu vào có thể gây overflow; so sánh bằng `readableBytes() - HEADER` hoặc validate giới hạn trước.

### 13.3. Tính chất bảo mật của resetWriterIndex và clear

`resetWriterIndex()`, `readerIndex(0)` và `clear()` **không xóa nội dung bộ nhớ**. Đừng dùng chúng để “xóa” token, mật khẩu hay key trước khi đưa pooled buffer trở lại allocator. Để xử lý dữ liệu nhạy cảm, cần chính sách lifetime, tránh lưu bí mật quá lâu và thực hiện phương án zeroization phù hợp với contract và môi trường; không mặc định một pool đã xóa bytes trước khi tái sử dụng.

### 13.4. Chặn slowloris ở tầng protocol

Một peer có thể gửi header khai báo length hợp lệ là 1 MiB rồi chỉ gửi 1 byte mỗi phút. Mark/reset bảo vệ **tính đúng đắn của parser**, nhưng không tự ngăn memory exhaustion hoặc connection starvation.

Cần có:

- Timeout nhận đủ frame, quota bytes/connection và connection idle policy.
- Giới hạn số connection chưa hoàn tất handshake/request.
- Admission control và kiểm soát CPU/heap/direct memory.
- Metrics cho incomplete frames, malformed length, decode failures và connections bị timeout.
- Chính sách đóng hoặc hạn chế peer lỗi mà không chặn `EventLoop` bằng `Thread.sleep()`.

## 14. Liên hệ EventLoop, backpressure, TLS và UDP

### 14.1. EventLoop không đợi cho đủ frame

Khi `decode(...)` thấy thiếu bytes và return, Netty trả quyền điều khiển cho `EventLoop`. Nó tiếp tục phục vụ các Channel khác. **Không** viết:

```java
while (in.readableBytes() < expected) {
    Thread.sleep(10); // SAI trên EventLoop; byte mới không được xử lý.
}
```

Tương tự, không dùng `Future.get()` hoặc I/O đồng bộ để đợi peer gửi thêm payload. Việc chờ là **bất đồng bộ qua các lần channelRead**. `EmbeddedChannel` và integration test phải chứng minh khi input đến tiếp decoder vẫn hoạt động.

### 14.2. Backpressure vẫn cần thiết

Một parser đúng không tự giải quyết tình huống downstream xử lý chậm. Khi số frame hoàn chỉnh sinh nhanh hơn tốc độ tiêu thụ, hệ thống có thể tích lũy:

- `ByteBuf` đã decode chờ handler/worker.
- Các task trong business executor queue.
- Response trong outbound pending buffer.
- Dữ liệu trong kernel socket receive/send buffers.

Sử dụng frame-size limit, bounded executor queue, in-flight limits, `WriteBufferWaterMark`, `Channel.isWritable()` và timeout phù hợp. `AUTO_READ=false` có thể được dùng có điều kiện để điều tiết TCP reads, nhưng phải có cơ chế resume rõ ràng; không dùng ngủ để “giảm tốc” I/O thread.

### 14.3. TLS không thay thế framing

Khi chạy TCP+TLS, `SslHandler` xử lý mã hóa/giải mã TLS, sau đó ứng dụng vẫn nhận plaintext **theo luồng byte**, không tự có ranh giới message của protocol ứng dụng. Thứ tự pipeline thông thường:

```text
HEAD
  SslHandler                      TLS decrypt/encrypt
  ProbeFrameDecoder               4-byte length + payload
  BusinessHandler                 xử lý một ByteBuf frame
TAIL
```

Nếu có outbound encoder, đặt nó để các lệnh `ctx.writeAndFlush(...)` ở business handler đi qua encoder rồi `SslHandler` trước socket. `channelActive()` không bảo đảm TLS handshake thành công; cần quan sát `SslHandler.handshakeFuture()` nếu nghiệp vụ yêu cầu kết nối an toàn đã sẵn sàng.

### 14.4. UDP giữ ranh giới datagram nhưng vẫn có thể peek

Với UDP, Netty thường đưa `DatagramPacket` chứa `ByteBuf content()` vào handler. Ranh giới datagram được giữ theo từng packet, khác TCP stream. Tuy nhiên vẫn có thể dùng `content().getUnsignedShort(...)` để peek header/version/length mà không làm di chuyển readerIndex, sau khi kiểm tra `readableBytes()`.

Nếu packet không chứa đủ header hoặc length không khớp content thực tế, ứng dụng thường **drop packet và ghi metric**, không chờ “lần read sau sẽ ghép tiếp” trừ khi protocol riêng có fragmentation/reassembly. Không giả định một UDP datagram bị chia làm nhiều `channelRead` như TCP byte stream.

Khi dùng `SimpleChannelInboundHandler<DatagramPacket>`, input thường auto-release sau callback; nếu giữ payload cho async, cần copy/retain và release đúng.

## 15. Bảng chọn kỹ thuật và lỗi thường gặp

### 15.1. Chọn cách đọc theo tình huống

| Nhu cầu | Nên dùng | Lý do |
| --- | --- | --- |
| Chỉ xem magic/version/length ở vị trí hiện tại | `get*` sau khi kiểm tra `readableBytes()`. | Không thay đổi state; dễ nhìn thấy quyết định commit. |
| Parse nhiều field tuần tự, có thể thiếu payload | `markReaderIndex` → `read*` → `resetReaderIndex` nếu thiếu. | Giữ khả năng thử parse rồi khôi phục. |
| Parser có checkpoint lồng nhau | Lưu `int start` cho từng tầng và khôi phục có kiểm tra. | Một mark của ByteBuf không phải stack. |
| Đọc frame đã đủ và giao cho consumer | `readRetainedSlice(length)` hoặc copy rõ ownership. | Tiêu thụ dữ liệu và giữ lifetime cho message. |
| Tạo header khi chưa biết trước length payload | Dự phòng header bằng `writeInt(0)` rồi `setInt(headerIndex, len)`. | Không cần lùi writerIndex để điền length. |
| Thử ghi buffer cục bộ rồi bỏ phần ghi tạm | `markWriterIndex` / `resetWriterIndex` trước chuyển ownership. | Chỉ rollback logic, không xóa byte hay hoàn tác socket write. |
| Cần length-prefix TCP tiêu chuẩn | `LengthFieldBasedFrameDecoder`. | Tránh tự xử lý cumulation và nhiều lỗi framing. |
| Cần parser protocol phức tạp | `ByteToMessageDecoder` + state/mark/peek có kiểm soát. | Tập trung vào semantics frame, dùng Netty quản lý input. |

### 15.2. Triệu chứng và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Header bị đọc thành số lớn bất thường | Sai endianness, mất đồng bộ, đọc nhầm payload. | Kiểm tra read/peek offsets, log hex dump có giới hạn, reset khi thiếu. |
| Sau lần đọc thứ hai, decoder vẫn chờ vô hạn | Không reset readerIndex sau header thiếu payload. | Khôi phục ở nhánh incomplete; test split frame. |
| Decoder phát message khi mới có 2 byte header | Dùng `capacity()` thay `readableBytes()`. | Kiểm tra vùng readable trước mọi `get*`. |
| Mất frame thứ hai trong một chunk | Decode chỉ chạy một lần hoặc consume sai index. | Kiểm tra tiến triển `decode`, test nhiều frames cùng buffer. |
| `IllegalReferenceCountException` downstream | Dùng `readSlice` rồi owner release, hoặc consumer giữ buffer sau auto-release. | `readRetainedSlice`/retain/copy và cleanup đúng. |
| `resetReaderIndex()` quay về chỗ không mong muốn | Mark bị ghi đè bởi parser bên trong. | Dùng checkpoint cục bộ cho parser nhiều tầng. |
| `resetReaderIndex()` lỗi | Mark không còn hợp lệ với writerIndex hiện tại. | Không reset qua clear/compaction/chuyển buffer. |
| `resetWriterIndex()` lỗi | Mark writer nằm trước readerIndex hiện tại. | Đừng đọc vượt checkpoint trước rollback writer. |
| Byte bí mật còn trong memory sau reset | Nhầm thay chỉ mục với xóa byte vật lý. | Đặt chính sách bảo vệ dữ liệu nhạy cảm riêng. |
| Một peer gửi payload dở dang làm tiêu tốn RAM | Decoder tích lũy mà không có timeout/quota. | Frame deadline, connection limits, resource monitoring. |
| Client không giải mã được phản hồi | Outbound thiếu length-prefix encoder. | Đặt `LengthFieldPrepender` đúng đường outbound. |
| EventLoop bị đứng khi payload thiếu | Dùng sleep/busy wait đợi dữ liệu. | Return từ decode, để Netty gọi lại khi input mới đến. |

## 16. Bài thực hành và câu hỏi tự kiểm tra

### 16.1. Bài thực hành A — dự đoán chỉ mục bằng tay

Cho buffer có `capacity=16`, `readerIndex=0` và `writerIndex=0`. Lần lượt:

1. `writeInt(0x01020304)`.
2. `writeByte(0x05)`.
3. `markReaderIndex()`.
4. `readUnsignedShort()`.
5. `getUnsignedByte(readerIndex())`.
6. `resetReaderIndex()`.
7. `readInt()`.

Hãy ghi giá trị readerIndex, writerIndex và readableBytes sau từng thao tác. Kiểm chứng bằng một test JUnit với các assertion; chú ý bước 5 **không dịch chỉ mục**.

### 16.2. Bài thực hành B — viết hai decoder tương đương

Dựa trên cùng length-prefix TCP, triển khai:

- `ProbeFrameDecoder` dùng `markReaderIndex/readInt/resetReaderIndex`.
- `PeekFrameDecoder` dùng `getInt/skipBytes`.

Chạy cùng các trường hợp: header chia đôi, payload chia ba, hai frame trong một chunk, frame rỗng, length âm, length vượt 1 MiB. Kiểm tra hai decoder tạo **cùng chuỗi payload và cùng hành vi lỗi** (không nhất thiết cùng class exception bọc ngoài theo các phiên bản Netty).

### 16.3. Bài thực hành C — kiểm chứng ownership và leak

Dùng `EmbeddedChannel`, đọc inbound `ByteBuf` do decoder tạo và release. Bỏ release trong một test có kiểm soát để tìm hiểu cảnh báo leak (nếu công cụ phát hiện được), rồi sửa lại. Thử dùng `readSlice` thay `readRetainedSlice` trong decoder; giải thích vì sao view không có reference riêng có thể trở thành invalid khi owner thay đổi lifetime. Không cố gây leak trong môi trường production.

### 16.4. Bài thực hành D — parser có magic/version

Dùng header 6 byte `magic/version/flags/length` ở mục 12. Viết validator bằng `get*`; sau đó viết phiên bản mark/read/reset có cùng semantics. Bổ sung các test version không hỗ trợ, reserved flags và length vượt giới hạn. Khi lỗi, ứng dụng phải có chính sách reject/close thay vì giữ buffer vô hạn.

### 16.5. Bài thực hành E — quan sát backpressure và slow client

Cho client TCP gửi header hợp lệ rồi gửi payload chậm. Đo số connection đang chờ frame, lượng cumulation, timeout và EventLoop lag. Thêm limit/thời gian nhận đủ frame. Kiểm chứng server vẫn phục vụ connection khác vì decoder **return khi thiếu byte**, không chặn EventLoop.

### 16.6. Câu hỏi tự kiểm tra

1. Quan hệ đúng giữa `readerIndex`, `writerIndex` và `capacity` là gì?
2. Khi gọi `readInt()` và `getInt(readerIndex())`, chỉ mục thay đổi ra sao?
3. Khi nào nên dùng `markReaderIndex`/`resetReaderIndex` thay vì `get*`?
4. Một ByteBuf có thể giữ bao nhiêu reader mark được gọi liên tiếp theo cơ chế API thông thường?
5. Tại sao `capacity() >= 4` không bảo đảm có 4 byte header hợp lệ?
6. Nếu đọc header length rồi nhận thấy payload chưa đủ, vì sao phải reset về đầu frame trước khi return?
7. Sự khác biệt giữa frame **incomplete** và **malformed** là gì?
8. `resetWriterIndex()` có xóa những byte từng ghi hoặc thu hồi dữ liệu đã gửi qua socket không?
9. `setInt(headerIndex, length)` có tự di chuyển writerIndex không?
10. Vì sao `ByteToMessageDecoder` hữu ích hơn việc mark/reset trên từng chunk nhận riêng?
11. `readSlice(length)` khác `readRetainedSlice(length)` thế nào về reference count?
12. Tại sao test `EmbeddedChannel` phải release `ByteBuf` đã lấy từ `readInbound()`?
13. Nếu một chunk chứa hai frames, decoder phải xử lý và kiểm thử điều gì?
14. Header big-endian và little-endian có thể dẫn tới những lỗi nào nếu sender/receiver không đồng bộ?
15. Tại sao `clear()` không được dùng như thao tác xóa thông tin nhạy cảm?
16. Trong UDP, khi content thiếu header thì nên đợi các datagram tiếp theo hay xử lý như packet không hợp lệ?
17. Vì sao reset readerIndex không thể giữ lại dữ liệu của một `ByteBuf` đã bị release?
18. Mark/reset có giúp chặn slow client làm đầy bộ nhớ hay vẫn cần timeout, quotas và backpressure?

**Kết luận:** `markReaderIndex()/resetReaderIndex()` giúp **thử đọc rồi khôi phục** khi chưa đủ dữ liệu; `get*()` cho phép **đọc thăm dò mà không thay đổi readerIndex**; `markWriterIndex()/resetWriterIndex()` chỉ khôi phục **ranh giới ghi logic**, không xóa bytes. Trên TCP, hãy kết hợp những kỹ thuật này với decoder tích lũy như `ByteToMessageDecoder`, kiểm tra độ dài trước khi đọc, giữ ownership `ByteBuf` đúng bằng retain/copy/release, không chặn `EventLoop` và giới hạn tài nguyên. Khi parser chưa chắc có đủ một frame, lựa chọn đúng thường là **return mà không tiêu thụ dữ liệu chưa hoàn chỉnh**, để lần nhận tiếp theo tiếp tục an toàn.
