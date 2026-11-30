# Mở rộng dung lượng và chi phí sao chép

## 1. Một gói tin nhỏ có thể khiến server cấp phát và sao chép nhiều lần

Một gateway TCP Netty nhận các bản tin nhị phân có trường độ dài ở đầu. Phần lớn bản tin dài vài trăm byte, nhưng đôi khi thiết bị gửi một payload gần 1 MiB. Nếu decoder hoặc handler luôn bắt đầu với `ByteBuf` chỉ có 16 byte rồi liên tục ghi thêm dữ liệu, buffer có thể phải **mở rộng dung lượng** nhiều lần. Tùy loại buffer và allocator, việc mở rộng có thể cần cấp một vùng nhớ lớn hơn, chuyển dữ liệu còn hiệu lực sang vùng mới và giải phóng vùng cũ.

Ở tải cao, chi phí này không chỉ là vài lần gọi method: nó có thể làm tăng lượng byte được sao chép, độ trễ xử lý, áp lực bộ nhớ và biến động thời gian phản hồi. Ngược lại, nếu luôn cấp ngay một buffer 1 MiB cho từng kết nối, rất nhiều vùng nhớ sẽ bị sử dụng không hiệu quả khi payload thực tế chỉ có vài trăm byte.

Câu hỏi không phải đơn giản là “nên cấp phát thật lớn hay thật nhỏ?”, mà là:

- `capacity`, `maxCapacity` và `writerIndex` giới hạn điều gì?
- `ensureWritable(...)` làm gì và khi nào phải mở rộng vùng lưu trữ?
- Những thao tác nào **sao chép byte**, thao tác nào chỉ tạo **view** trên dữ liệu hiện có?
- Khi tối ưu bằng `slice`, `duplicate` hoặc `CompositeByteBuf`, ai giữ quyền sở hữu vùng nhớ?
- Làm sao không biến dữ liệu đầu vào lớn thành nguy cơ cạn bộ nhớ hoặc phá vỡ backpressure?

Bài học **“Mở rộng dung lượng và chi phí sao chép”** thuộc chương **ByteBuf** của mô-đun `RUNTIME_NETWORK_ENGINE_NETTY`. Kiến thức này được dùng khi xây dựng client/server bất đồng bộ, tổ chức `EventLoop` và `ChannelPipeline`, thiết kế codec TCP/UDP, quản lý reference counting, TLS, backpressure và kiểm thử bằng `EmbeddedChannel`.

**Nguyên tắc cốt lõi:** mở rộng buffer, sao chép dữ liệu và thay đổi quyền sở hữu là ba việc khác nhau. Muốn tối ưu đúng phải đo chúng riêng, hiểu giới hạn của từng API và kiểm soát vòng đời của `ByteBuf`.

## 2. ByteBuf là vùng lưu trữ kèm hai con trỏ logic

Khác với mảng byte thuần, `ByteBuf` có các chỉ số và giới hạn giúp đọc/ghi liên tục:

- `readerIndex`: vị trí bắt đầu của dữ liệu chưa đọc.
- `writerIndex`: vị trí ngay sau byte đã ghi cuối cùng.
- `capacity()`: số byte mà buffer hiện có thể chứa.
- `maxCapacity()`: giới hạn capacity lớn nhất được phép.
- `readableBytes()`: số byte có thể đọc, bằng `writerIndex - readerIndex`.
- `writableBytes()`: số byte có thể ghi **ngay mà không cần mở rộng**, bằng `capacity - writerIndex`.
- `maxWritableBytes()`: giới hạn byte có thể bổ sung tính từ `writerIndex` tới `maxCapacity`.

Bất biến quan trọng:

```text
0 <= readerIndex <= writerIndex <= capacity <= maxCapacity

|<-------- capacity hiện tại -------->|
+--------------+----------------+------+
| đã đọc / bỏ qua|   chưa đọc     | chưa ghi |
+--------------+----------------+------+
0        readerIndex       writerIndex capacity
         <--- readableBytes ---><-- writableBytes -->

                         maxCapacity
                             |
                             v
                 có thể mở rộng thêm nếu cần
```

`readerIndex` và `writerIndex` là **chỉ số logic**, không phải địa chỉ bộ nhớ. Một lời gọi đọc như `readByte()` tiến `readerIndex`, còn `writeByte()` tiến `writerIndex`. Các method truy cập tuyệt đối như `getByte(index)` và `setByte(index, value)` không tự di chuyển các chỉ số này.

Ví dụ:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.buffer(8, 64);
try {
    buf.writeBytes(new byte[] {10, 20, 30, 40, 50});

    System.out.println(buf.readerIndex());   // 0
    System.out.println(buf.writerIndex());   // 5
    System.out.println(buf.readableBytes()); // 5
    System.out.println(buf.writableBytes()); // >= 3 nếu capacity >= 8

    byte first = buf.readByte();              // 10
    System.out.println(buf.readerIndex());   // 1
    System.out.println(buf.readableBytes()); // 4
} finally {
    buf.release();
}
```

Với `Unpooled.buffer(8, 64)`, giá trị đầu tiên yêu cầu dung lượng ban đầu 8 byte, giá trị thứ hai giới hạn tối đa 64 byte. Không được nhầm `maxCapacity=64` với việc Netty đã cấp phát đủ 64 byte ngay từ đầu.

## 3. Ba cách ByteBuf thay đổi dung lượng

### 3.1. Tự mở rộng khi ghi

Nhiều implementation `ByteBuf` có thể mở rộng tới `maxCapacity`. Những lời gọi tương đối như `writeByte(...)` hoặc `writeBytes(...)` cần đủ vùng ghi; Netty có thể bảo đảm chỗ trống trước khi thực hiện, tức có thể tăng `capacity` nếu hiện tại không đủ.

```java
ByteBuf buf = Unpooled.buffer(4, 16);
try {
    int before = buf.capacity();
    buf.writeBytes(new byte[] {1, 2, 3, 4, 5, 6, 7, 8});

    // Không giả định luôn tăng đúng gấp đôi hoặc lên đúng 8 byte.
    assert buf.capacity() >= 8;
    assert buf.capacity() <= buf.maxCapacity();
    assert buf.capacity() >= before;
    assert buf.writerIndex() == 8;
} finally {
    buf.release();
}
```

**Không phụ thuộc vào một hệ số tăng trưởng cố định.** Netty có chiến lược tính dung lượng mới tùy version, allocator và loại buffer. Ứng dụng cần dựa vào hợp đồng `capacity >= số byte bắt buộc` và `capacity <= maxCapacity`, không dựa vào giá trị chính xác sau mỗi lần mở rộng.

### 3.2. Chủ động gọi ensureWritable

Khi chuẩn bị ghi một khối dữ liệu lớn, có thể dùng:

```java
buf.ensureWritable(payloadLength);
buf.writeBytes(payload);
```

`ensureWritable(int minWritableBytes)` kiểm tra vùng ghi còn lại và cố gắng tăng capacity nếu cần, trong phạm vi `maxCapacity`. Nếu yêu cầu vượt giới hạn, overload thông thường có thể ném `IndexOutOfBoundsException`. Dùng method này để thể hiện rõ nhu cầu dung lượng, **không coi nó là lời hứa tránh mọi lần copy**.

```java
ByteBuf buf = Unpooled.buffer(4, 16);
try {
    buf.writeInt(123);
    buf.ensureWritable(8);
    buf.writeLong(456L);

    System.out.println(buf.writerIndex()); // 12
    System.out.println(buf.capacity());    // >= 12, <= 16
} finally {
    buf.release();
}
```

Nếu sau đó lại gọi `writeLong(...)`, tổng 20 byte sẽ vượt `maxCapacity=16`. Việc buffer có thể mở rộng không có nghĩa nó không có giới hạn.

### 3.3. Chủ động chỉnh capacity(int)

`capacity(int newCapacity)` thay đổi dung lượng hiện tại khi implementation cho phép:

```java
ByteBuf buf = Unpooled.buffer(8, 64);
try {
    buf.writeBytes(new byte[] {1, 2, 3, 4});

    buf.capacity(32);
    System.out.println(buf.capacity()); // 32

    // Không cần tự shrink ngay sau mỗi lượt đọc:
    // buf.capacity(4); // có thể cần cấp phát/copy và cắt mất dữ liệu.
} finally {
    buf.release();
}
```

Việc tăng/giảm capacity thủ công có thể dẫn đến cấp phát, sao chép hoặc thay đổi chỉ số. Khi giảm capacity xuống dưới `writerIndex`, dữ liệu nằm ngoài giới hạn mới không còn truy cập được; reader/writer index có thể được điều chỉnh để tuân theo bất biến.

**Không dùng `capacity(int)` như một phương pháp “dọn buffer” tùy tiện.** Hãy phân biệt nhu cầu trả lại bộ nhớ với thao tác reset chỉ số. Đặc biệt thận trọng nếu có `slice`/`duplicate` đang dùng chung dữ liệu nền.

## 4. Mở rộng có thể tốn chi phí sao chép như thế nào?

Giả sử buffer chứa 8 KiB dữ liệu và cần thêm 1 byte nhưng `writableBytes() == 0`. Với một implementation dùng vùng nhớ liên tục, quá trình mở rộng có thể là:

```mermaid
flowchart TD
    A["Capacity cũ hết chỗ"]
    B["Tính capacity mới <= maxCapacity"]
    C["Tìm / cấp vùng nhớ lớn hơn"]
    D["Chuyển các byte cần giữ sang vùng mới"]
    E["Cập nhật cấu trúc buffer, vị trí và con trỏ"]
    F["Ghi thêm byte mới"]
    A --> B --> C --> D --> E --> F
```

**Chi phí quan trọng:**

| Chi phí | Vì sao phát sinh | Hệ quả có thể |
| --- | --- | --- |
| Cấp phát/chọn lại vùng nhớ | Cần capacity lớn hơn | Latency, tiêu thụ heap/direct memory |
| Sao chép dữ liệu cũ | Phải giữ những byte còn hiệu lực | Tốn băng thông bộ nhớ/CPU |
| Chạm tới bộ nhớ mới | Vùng mới cần được truy cập | Cache misses, áp lực cache |
| Giữ tạm cả vùng cũ và mới | Di chuyển dữ liệu trong một số triển khai | Peak memory có thể cao hơn capacity cuối |
| GC hoặc quản lý pool | Vùng cũ phải được giải phóng/tái sử dụng | Ảnh hưởng latency và memory accounting |

Không phải mọi `ByteBuf` hoặc mọi lần resize đều thực hiện chính xác các bước trên. Một pooled buffer có thể có khả năng dùng lại vùng đã cấp, hoặc một composite buffer có thể ghép component khác thay vì sao chép tất cả byte. **Đây là mô hình chi phí**, không phải mô tả thuật toán cố định của mọi phiên bản Netty.

### 4.1. Vì sao nhiều lần tăng nhỏ có thể đắt?

Giả sử một frame 256 KiB được ghi qua hàng trăm chunk rất nhỏ. Nếu buffer phải tăng capacity nhiều lần và mỗi lần phải chuyển dữ liệu đang có, tổng lượng byte phải sao chép có thể lớn hơn đáng kể 256 KiB.

```text
Lần 1: copy dữ liệu đã có → vùng lớn hơn
Lần 2: copy dữ liệu đã có → vùng lớn hơn nữa
Lần 3: ...
Đến cuối: đã nhiều lần di chuyển những byte cũ
```

Tuy nhiên, allocator thường không tăng đúng một byte mỗi lần: chiến lược tăng trưởng giúp giảm số lần resize. Vì vậy, không kết luận độ phức tạp thực tế chỉ từ số `writeByte`; hãy đo lượng dữ liệu di chuyển, số resize và đường cấp phát trong workload thật.

### 4.2. Tránh cấp phát quá lớn cũng quan trọng

Nếu mỗi request 200 byte đều xin buffer 1 MiB:

- Nhiều vùng nhớ được giữ chỗ nhưng không chứa dữ liệu có ích.
- Pool có thể giữ các vùng đã phân bổ cho những lần sử dụng sau; mức sử dụng/giữ bộ nhớ cần được quan sát.
- Khi có hàng nghìn kết nối hoặc request đồng thời, peak memory có thể vượt ngân sách của JVM/container.

Giải pháp thường là **ước lượng có giới hạn**, cấp phát gần kích thước phổ biến và chỉ mở rộng khi cần; với giao thức biết trước chiều dài, cấp phát theo chiều dài đã xác thực giúp giảm resize không cần thiết.

## 5. maxCapacity và giới hạn payload chống cạn bộ nhớ

`maxCapacity` là giới hạn của một buffer cụ thể; nó **không tự thay thế giới hạn giao thức**. Một kẻ gửi frame có thể khai báo length cực lớn hoặc stream mãi không gửi delimiter để làm decoder giữ dữ liệu không giới hạn, nếu ứng dụng không áp dụng quota phù hợp.

### 5.1. Đặt giới hạn theo hợp đồng giao thức

Ví dụ:

```java
private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

public static ByteBuf encodeFrame(
        ByteBufAllocator alloc,
        byte[] payload) {

    if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
        throw new IllegalArgumentException("Invalid payload length");
    }

    int frameSize = Integer.BYTES + payload.length;

    // Đã kiểm tra MAX_PAYLOAD_BYTES nên frameSize không overflow.
    ByteBuf out = alloc.buffer(frameSize, frameSize);
    try {
        out.writeInt(payload.length); // 4-byte length prefix, big-endian.
        out.writeBytes(payload);      // Copy byte[] vào buffer một lần.
        return out;                   // Caller sở hữu ByteBuf trả về.
    } catch (RuntimeException | Error error) {
        out.release();
        throw error;
    }
}
```

Code yêu cầu import `io.netty.buffer.ByteBuf` và `ByteBufAllocator`. Hàm này tạo buffer có capacity theo kích thước frame đã biết, tránh phải tăng từ 16 byte lên hơn 1 MiB theo từng bước.

Điều kiện `frameSize = 4 + payload.length` an toàn vì `MAX_PAYLOAD_BYTES` đã giới hạn payload ở 1 MiB. Với payload chưa được xác thực, **kiểm tra overflow trước phép cộng**, không dùng dữ liệu length không tin cậy để cấp phát buffer.

### 5.2. Decoder cũng phải giới hạn frame

Với giao thức length-prefix 4 byte, có thể sử dụng:

```java
int maxFrameLength = 4 + MAX_PAYLOAD_BYTES;

ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(
        maxFrameLength, // Bao gồm cả phần length field.
        0,              // offset của length field.
        4,              // length field dài 4 byte.
        0,              // length adjustment.
        4               // Bỏ 4 byte prefix khỏi frame được phát ra.
    )
);
```

Cần import `io.netty.handler.codec.LengthFieldBasedFrameDecoder`. Giới hạn ở decoder giúp tránh tích lũy vô hạn dữ liệu inbound do một frame quá dài. Kể cả vậy, cần thêm giới hạn số kết nối, tốc độ, timeout và quota nếu nhiều client cùng gửi frame gần giới hạn.

Nếu muốn tự viết decoder, cần xử lý partial read, length âm/quá lớn, EOF và ownership `ByteBuf`. Trong phần lớn trường hợp thông dụng, ưu tiên decoder có sẵn đã xử lý tốt việc tích lũy và tách frame.

## 6. Đã đọc dữ liệu rồi thì có thể tái sử dụng phần đầu buffer không?

Giả sử buffer có `capacity=16`, `writerIndex=12` và `readerIndex=8`. Lúc này:

- Chỉ còn 4 byte chưa đọc.
- Có 4 byte writable ở cuối.
- Có 8 byte phía trước `readerIndex` đã được tiêu thụ về mặt logic.

Một câu hỏi tự nhiên: có thể “thu hồi” 8 byte đã đọc để ghi tiếp hay không?

### 6.1. clear() chỉ đặt lại chỉ số

```java
ByteBuf buf = Unpooled.buffer(16);
try {
    buf.writeBytes(new byte[12]);
    int oldCapacity = buf.capacity();

    buf.clear();

    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 0;
    assert buf.capacity() == oldCapacity;
} finally {
    buf.release();
}
```

`clear()` **không xóa dữ liệu vật lý, không release buffer và không bắt buộc làm giảm capacity**. Nó chỉ reset `readerIndex` và `writerIndex`. Dữ liệu cũ có thể còn tồn tại trong vùng nhớ, vì thế đừng dùng `clear()` như cơ chế xóa dữ liệu nhạy cảm.

Chỉ `clear()` khi tất cả byte cũ đã không cần nữa. Nếu còn byte chưa đọc, `clear()` sẽ làm mất ranh giới dữ liệu hợp lệ ở mức logic.

### 6.2. discardReadBytes() dồn dữ liệu chưa đọc về đầu

```java
ByteBuf buf = Unpooled.buffer(8, 32);
try {
    buf.writeBytes(new byte[] {1, 2, 3, 4, 5, 6});
    buf.skipBytes(4);       // Đã đọc 1,2,3,4.

    buf.discardReadBytes();  // Giữ các byte 5,6 ở đầu vùng đọc.
    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 2;
    assert buf.readUnsignedByte() == 5;
    assert buf.readUnsignedByte() == 6;
} finally {
    buf.release();
}
```

Đây là một dạng **compaction**: phần chưa đọc được giữ lại, chỉ số được tái bố trí. Với nhiều loại buffer, thao tác có thể **dịch chuyển/sao chép byte** trong cùng vùng nhớ; nó không bảo đảm miễn phí.

`discardSomeReadBytes()` có thể giảm việc dồn dữ liệu quá thường xuyên bằng cách quyết định có thực sự compact hay không theo chính sách của implementation. Không nên giả định method này luôn compact hoặc luôn giữ nguyên buffer.

### 6.3. Tránh compact ở mọi lượt đọc

Giả sử mỗi lần TCP đưa tới một byte, handler lập tức gọi `discardReadBytes()` khi còn một frame dở dang. Dù chỉ mới nhận thêm một byte, việc dồn dữ liệu chưa đọc có thể khiến những byte cũ bị di chuyển nhiều lần.

Thiết kế phù hợp hơn:

1. Sử dụng framing decoder biết cách tích lũy dữ liệu hiệu quả.
2. Chỉ compact khi có lượng byte đã tiêu thụ đủ đáng kể hoặc cần không gian ghi tiếp.
3. Giới hạn kích thước frame và số byte đang giữ.
4. Tránh compact khi có các view/slice trên cùng vùng nhớ vẫn cần dữ liệu ổn định.

**Cảnh báo:** `slice`/`duplicate` chia sẻ underlying storage. Nếu parent thực hiện `discardReadBytes()` hoặc thay đổi nội dung, các view có thể quan sát byte khác so với trước đó. Reference counting bảo đảm vòng đời memory, **không bảo đảm nội dung là snapshot bất biến**.

## 7. Những thao tác nào tạo bản sao, thao tác nào chỉ tạo view?

Đây là bảng cốt lõi khi tối ưu ByteBuf:

| Thao tác | Có tạo bản sao byte không? | Đặc điểm / rủi ro |
| --- | --- | --- |
| `writeBytes(byte[])` | **Có**, chuyển byte từ mảng nguồn vào buffer đích | Có thể phải mở rộng buffer đích trước |
| `writeBytes(ByteBuf)` | **Có**, chuyển byte giữa các buffer | Một số overload làm thay đổi `readerIndex` của nguồn |
| `readBytes(byte[])` | **Có**, sao chép dữ liệu sang mảng đích | Tiến `readerIndex` |
| `copy()` / `copy(index, length)` | **Có**, tạo vùng chứa độc lập | Dữ liệu không còn alias với nguồn |
| `slice(...)` | Thông thường **không** | View chung storage, không tự tăng reference count |
| `retainedSlice(...)` | Thông thường **không** | View + giữ thêm reference để quản lý lifetime |
| `duplicate()` | Thông thường **không** | View chung storage nhưng có reader/writer indices riêng |
| `retainedDuplicate()` | Thông thường **không** | Duplicate + giữ thêm reference |
| `readSlice(n)` | Thông thường **không** | Tạo view cho n byte và tiến readerIndex nguồn |
| `readRetainedSlice(n)` | Thông thường **không** | Như readSlice, nhưng có retain |
| `CompositeByteBuf.addComponents(...)` | **Không nhất thiết** sao chép payload ngay | Ghép nhiều component, có overhead và ownership riêng |
| `capacity(newCapacity)` / tăng dung lượng | **Có thể** sao chép/di chuyển dữ liệu | Tùy implementation/allocator và khả năng tận dụng vùng sẵn có |
| `discardReadBytes()` | **Có thể** di chuyển byte | Compaction, không phải lệnh giải phóng bộ nhớ |

Từ “không” ở các thao tác view là **không sao chép nội dung khi tạo view theo ngữ nghĩa thông dụng**, không phải bảo đảm toàn bộ đường gửi/nhận mạng tuyệt đối zero-copy. Codec, TLS, kernel và việc chuyển kiểu dữ liệu ở phía khác vẫn có thể tạo bản sao.

### 7.1. copy: độc lập dữ liệu, có chi phí bộ nhớ

```java
ByteBuf original = Unpooled.wrappedBuffer(
    new byte[] {10, 20, 30, 40});

ByteBuf independent = original.copy(1, 2);
try {
    original.setByte(1, 99);

    // Nội dung bản sao vẫn là [20,30].
    assert independent.getUnsignedByte(0) == 20;
    assert original.getUnsignedByte(1) == 99;
} finally {
    original.release();
    independent.release();
}
```

`copy` có chi phí cấp phát và sao chép nhưng phù hợp khi muốn có **snapshot độc lập**, nhất là khi dữ liệu nguồn sẽ bị sửa/compact hoặc được một handler khác giải phóng.

### 7.2. retainedSlice: chia sẻ dữ liệu, quản lý lifetime

```java
ByteBuf source = Unpooled.wrappedBuffer(
    new byte[] {10, 20, 30, 40});

ByteBuf view = source.retainedSlice(1, 2);
try {
    source.setByte(1, 99);

    // View thấy thay đổi vì dùng chung vùng byte.
    assert view.getUnsignedByte(0) == 99;

    // Retained view có thêm một reference hợp lệ.
    assert source.refCnt() >= 2;
} finally {
    source.release(); // Quyền của source.
    view.release();   // Quyền của retainedSlice.
}
```

`retainedSlice` tiện khi một handler muốn chuyển một đoạn byte sang downstream mà không sao chép. Nhưng view **không độc lập nội dung**; không được sửa nguồn rồi kỳ vọng view là bản sao bất biến.

`slice` không thực hiện retain như `retainedSlice`. Nếu nguồn bị release trước khi view được dùng xong, thao tác trên view có thể thất bại vì vùng nhớ không còn hợp lệ. Vì vậy, khi chuyển quyền sở hữu qua callback hoặc async boundary, `retainedSlice`/`copy` thường rõ nghĩa hơn `slice` thuần.

## 8. ReaderIndex, WriterIndex và các view có thể gây hiểu nhầm

Một `ByteBuf` view thường có **readerIndex/writerIndex riêng** nhưng **chia sẻ byte lưu trữ** với parent. Cần phân biệt các thao tác:

```java
ByteBuf src = Unpooled.wrappedBuffer(
    new byte[] {1, 2, 3, 4, 5});
ByteBuf part = src.retainedSlice(1, 3);
try {
    // part có vùng nhìn là [2,3,4].
    assert part.readUnsignedByte() == 2;

    // Đọc part không tự tiến readerIndex của src.
    assert src.readerIndex() == 0;

    // Sửa nội dung part vẫn tác động byte chung.
    part.setByte(0, 99);
    assert src.getUnsignedByte(1) == 99;
} finally {
    part.release();
    src.release();
}
```

Đối với `readRetainedSlice(n)`, nguồn **tiến readerIndex** theo số byte lấy ra. Phương thức này thuận tiện cho decoder, nhưng nếu quên điều đó có thể làm mất ranh giới frame trong state machine.

Không tự thay đổi `writerIndex` để “phát minh” dữ liệu hợp lệ ở vùng chưa được ghi, và không dùng `setByte` như thể nó tăng `writerIndex`. Nhiều lỗi codec đến từ việc đã ghi bytes bằng method tuyệt đối nhưng quên xác định phần dữ liệu nào được xem là readable.

## 9. CompositeByteBuf: nối nhiều mảnh mà không copy tất cả ngay

Giả sử cần gửi một frame gồm **4 byte độ dài + payload**. Cách dễ hiểu là tạo một buffer mới có kích thước tổng, rồi ghi prefix và copy payload vào cùng vùng.

Trong một số tình huống, Netty cho phép ghép các `ByteBuf` có sẵn bằng `CompositeByteBuf` để biểu diễn một vùng byte logic liên tục qua nhiều component vật lý.

```mermaid
flowchart LR
    H["Header ByteBuf<br/>4 byte"]
    B["Body ByteBuf<br/>n byte"]
    C["CompositeByteBuf<br/>4+n byte logic"]
    H --> C
    B --> C
    C --> T["Outbound pipeline / transport"]
```

### 9.1. Mã minh họa ghép hai component

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.CompositeByteBuf;

// Đoạn này chạy trong một phạm vi được kiểm soát ownership.
ByteBufAllocator alloc = ctx.alloc();
ByteBuf header = alloc.buffer(4, 4);
ByteBuf payload = alloc.buffer(3, 3);
CompositeByteBuf composite = alloc.compositeBuffer(2);

header.writeInt(3);
payload.writeBytes(new byte[] {7, 8, 9});

// addComponents(true, ...) tăng writerIndex của composite.
// Ownership các component chuyển cho composite khi add thành công.
composite.addComponents(true, header, payload);

// Từ đây KHÔNG tự release header hoặc payload riêng.
try {
    assert composite.readableBytes() == 7;
    assert composite.getInt(0) == 3;
    assert composite.getUnsignedByte(4) == 7;
} finally {
    composite.release(); // Giải phóng các component do composite sở hữu.
}
```

Đây là **đường thành công để diễn giải ownership**. Với code production, phải xử lý ngoại lệ ở từng bước tạo header/payload/composite và khi thêm component; khi transfer ownership thất bại giữa chừng phải dọn đúng các component chưa chuyển giao. Không áp dụng máy móc một `finally` release tất cả object sau khi add thành công, vì sẽ dễ double-release.

Nếu gửi composite qua `ctx.writeAndFlush(composite)`, ownership chuyển tiếp vào outbound pipeline. Khi đó **không** gọi `composite.release()` ở producer sau khi Netty đã nhận ownership; Netty chịu trách nhiệm giải phóng message sau khi ghi hoặc loại bỏ vì lỗi.

### 9.2. CompositeByteBuf không phải “miễn phí”

Ghép component có thể tránh một lượt copy payload, nhưng đổi lại:

- Cần giữ metadata cho các component.
- Truy cập ở vị trí bất kỳ có thể phải xác định component chứa byte.
- Một số API cần dữ liệu liên tục có thể kích hoạt **consolidation/copy**.
- Quá nhiều component có thể tăng chi phí quản lý hoặc làm việc I/O gather phức tạp hơn.
- Một số đường truyền/codec/TLS có thể yêu cầu transform thành vùng dữ liệu khác dù trước đó payload được ghép zero-copy.

Không ghép hàng chục nghìn component không giới hạn chỉ vì muốn giảm copy. Chọn số component tối đa, kích thước hợp lý và đo tải thật. `CompositeByteBuf` đặc biệt hữu ích khi đã có nhiều `ByteBuf` cần gửi chung mà không muốn tạo một mảng mới.

## 10. Heap, direct, pooled và unpooled tác động đến chi phí

`ByteBuf` có nhiều implementation và allocator, thường theo hai trục:

- **Heap vs direct:** lưu byte trong heap Java hay vùng nhớ off-heap/direct.
- **Pooled vs unpooled:** tái sử dụng những vùng/bucket đã cấp phát hay cấp phát riêng cho yêu cầu.

| Loại / cách chọn | Điểm mạnh có thể | Chi phí hoặc giới hạn |
| --- | --- | --- |
| Heap ByteBuf | Truy cập mảng Java thuận tiện với loại có `hasArray()` | Có thể phát sinh copy khi đường I/O cần direct/native buffer |
| Direct ByteBuf | Thuận tiện cho một số đường I/O và tránh một số bản sao trung gian | Chi phí quản lý direct memory; không có `array()` thông thường |
| Pooled allocator | Có thể giảm chi phí cấp phát lặp khi workload tái sử dụng kích thước | Pool giữ bộ nhớ, có overhead quản lý và cần quan sát footprint |
| Unpooled buffer | Đơn giản cho ví dụ, thử nghiệm hoặc workload phù hợp | Cấp phát thường xuyên có thể đắt dưới tải lớn |

**Không suy ra “direct luôn nhanh hơn heap” hoặc “pooled luôn tốt hơn”**. Kết quả phụ thuộc tỉ lệ đọc/ghi, kích thước message, transport, TLS, allocator, môi trường JVM và hardware.

Trong handler, cách phổ biến là dùng allocator gắn với context:

```java
ByteBuf out = ctx.alloc().buffer(expectedBytes, maxBytes);
```

Không phải handler nào cũng nên gọi `Unpooled.buffer(...)` cho mỗi message: `ctx.alloc()` dùng allocator được cấu hình cho channel, thường giúp thống nhất cơ chế cấp phát trong ứng dụng.

### 10.1. hasArray không phải lúc nào cũng true

```java
if (buf.hasArray()) {
    byte[] array = buf.array();
    int offset = buf.arrayOffset() + buf.readerIndex();
    int length = buf.readableBytes();
    // Dùng phạm vi [offset, offset + length) theo lifetime của buf.
} else {
    // Direct/composite buffer có thể không có mảng để truy cập.
    byte[] data = new byte[buf.readableBytes()];
    buf.getBytes(buf.readerIndex(), data); // Copy khi cần một array.
}
```

Không gọi `buf.array()` một cách vô điều kiện. Nếu đã có mảng nền, đó vẫn có thể là **shared mutable memory**; không giữ tham chiếu để dùng sau khi buffer được tái sử dụng hoặc nội dung bị thay đổi.

`buf.nioBuffer()` có thể cung cấp view dạng `ByteBuffer` trong những trường hợp phù hợp, nhưng với composite hoặc buffer không liên tục có thể cần chuyển/copy. Không mặc định việc chuyển API sang Java NIO là zero-copy trong mọi đường đi.

## 11. TCP cumulation và decoder: để Netty quản lý dữ liệu dở dang

TCP là **byte stream**, không bảo toàn ranh giới mỗi lần gửi. Một frame ứng dụng có thể nằm trong một, nhiều hoặc một phần lượt `channelRead`. Nếu tự nối mọi fragment bằng cách liên tục tạo mảng mới và copy dữ liệu cũ, ứng dụng dễ tạo nhiều lượt copy không cần thiết.

```text
Network read #1: [length 4 byte][payload byte 1..20]
Network read #2: [payload byte 21..100]
Network read #3: [payload byte 101..N]

Decoder phải lắp frame logic đủ N byte,
nhưng không có yêu cầu "mỗi read là một frame".
```

Netty có `ByteToMessageDecoder` để hỗ trợ cumulation, phát message khi đủ dữ liệu và quản lý một phần phức tạp về buffer. Nhiều decoder sẵn có, như `LengthFieldBasedFrameDecoder` và `LineBasedFrameDecoder`, nên được ưu tiên khi phù hợp.

### 11.1. Một decoder length-prefix có kiểm tra giới hạn

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;

public final class BoundedLengthDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

        if (in.readableBytes() < Integer.BYTES) {
            return; // Chưa đủ 4 byte độ dài.
        }

        in.markReaderIndex();
        int length = in.readInt();

        if (length < 0 || length > MAX_PAYLOAD_BYTES) {
            throw new TooLongFrameException(
                "Invalid payload length: " + length);
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex(); // Frame chưa đầy đủ, đợi read tiếp theo.
            return;
        }

        // Chuyển cho downstream một retained view của payload.
        out.add(in.readRetainedSlice(length));
    }
}
```

Netty sẽ tích lũy byte cho decoder và phát message đã có trong `out` xuống các inbound handler tiếp theo. Khi `length` quá lớn, decoder từ chối thay vì cấp phát buffer vô hạn theo giá trị client khai báo.

**Giới hạn:** đoạn này minh họa framing và retention, không thay thế kiểm thử security/robustness đầy đủ; production nên xem xét cách xử lý lỗi, close channel, khả năng có zero-length frame, fragmentation và giới hạn timeout. Nếu có sẵn `LengthFieldBasedFrameDecoder` phù hợp, nó giúp giảm code tự quản lý trạng thái.

### 11.2. Cumulation và retained slice có quan hệ chi phí

Một retained slice chia sẻ vùng byte của cumulation. Nếu consumer giữ slice quá lâu, decoder/allocator có thể không tận dụng lại bộ nhớ theo cách mong muốn; trong một số trường hợp cần copy/cumulation mới để tiếp tục đọc. Như vậy **zero-copy ở một bước có thể làm tăng áp lực bộ nhớ hoặc copy ở bước sau**.

Điểm thiết kế quan trọng là lifetime của frame downstream:

- Nếu handler dùng ngay rồi release, retained slice thường thuận tiện.
- Nếu cần giữ payload lâu trong cache hoặc worker queue, có thể nên copy một phần nhỏ, sau đó release vùng cumulation sớm.
- Nếu consumer chỉ cần vài field, đọc/giải mã thành object nhỏ thay vì giữ cả frame.
- Không đưa ByteBuf của decoder vào queue vô hạn rồi hy vọng pool tự dọn nó.

## 12. Reference counting quyết định chi phí giữ bộ nhớ

`ByteBuf` của Netty thường dùng reference counting. Sao chép, tạo view và truyền message qua pipeline cần hiểu ai sở hữu reference.

### 12.1. ByteBuf mới do handler tạo

```java
ByteBuf out = ctx.alloc().buffer(128, 4096);
try {
    out.writeBytes(new byte[] {1, 2, 3, 4});
    // Xử lý hoặc truyền đi trong phạm vi này.
} finally {
    out.release();
}
```

Khi buffer **chưa được chuyển ownership** sang thành phần khác, `finally` release là cách phù hợp.

### 12.2. ByteBuf đã đưa vào outbound pipeline

```java
ByteBuf out = ctx.alloc().buffer(4, 4);
out.writeInt(42);

// Từ đây ownership của out chuyển cho outbound khi write thành công
// được tiếp nhận. Không release ngay sau lời gọi.
ctx.writeAndFlush(out)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

Khi dùng đúng hợp đồng của Netty, message outbound được đường ghi xử lý/release khi hoàn tất hoặc thất bại. **Không release cùng một reference lần nữa** ở callback caller. Nếu code tạo buffer rồi gặp lỗi **trước khi gọi write**, chính caller phải release buffer đó.

### 12.3. SimpleChannelInboundHandler và retained view

`SimpleChannelInboundHandler<ByteBuf>` mặc định tự release message được chấp nhận sau callback `channelRead0`. Nếu muốn dùng data sau callback, cần giữ reference/copy:

```java
public final class EchoBytes
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf inbound) {
        // Retain để outbound còn sống sau auto-release của inbound.
        ByteBuf response = inbound.retainedDuplicate();
        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
```

Nếu dùng `inbound.duplicate()` hoặc `inbound.slice(...)` mà không retain rồi chuyển sang outbound, callback có thể auto-release buffer gốc trước khi outbound hoàn tất. Ngược lại, retain mà quên release lại làm memory bị giữ lâu.

**Quy tắc:** view và parent có thể cùng vùng nhớ; reference count quản lý lifetime, còn logic nghiệp vụ phải quản lý nội dung, chỉ số, quyền sửa và tình huống dữ liệu đến từ nhiều thread.

## 13. Backpressure: capacity không phải toàn bộ câu chuyện bộ nhớ

Dù mỗi buffer có `maxCapacity=1 MiB`, một server có 10.000 kết nối và mỗi kết nối đang giữ nhiều buffer vẫn có thể cạn bộ nhớ. Thêm vào đó, sau khi write, các payload có thể chờ trong outbound queue vì client đọc chậm.

```mermaid
flowchart LR
    I["Inbound frames<br/>maxFrameLength"]
    A["Handler / async queue<br/>quota theo connection"]
    O["Netty outbound writes<br/>pending bytes"]
    K["Kernel send buffer"]
    C["Client nhận chậm"]
    I --> A --> O --> K --> C
```

Netty cung cấp `Channel.isWritable()`, `channelWritabilityChanged(...)` và `WRITE_BUFFER_WATER_MARK` để ứng dụng quan sát trạng thái backpressure. Nhưng một channel writable **không** có nghĩa ghi tùy ý bao nhiêu byte cũng an toàn; watermark chỉ là tín hiệu và có thể đổi sau khi producer gửi thêm.

Ví dụ định nghĩa giới hạn ghi pending:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Các class tương ứng thuộc `io.netty.channel`. Giá trị 32/64 KiB chỉ minh họa; chọn theo frame size, thông lượng, độ trễ, bộ nhớ và tính chất traffic thật.

Cần phân biệt các tầng ngân sách:

| Tầng | Kiểm soát |
| --- | --- |
| Một frame | `maxFrameLength`, payload validation |
| Một ByteBuf | `capacity` / `maxCapacity` |
| Một channel | Số frame pending, quota byte, write-buffer watermark |
| Một ứng dụng | Tổng số kết nối, total memory, queue/executor capacity |
| JVM/container | Heap, direct memory, giới hạn cgroup/OS |
| Peer và mạng | Tốc độ client đọc, TCP/UDP behavior, thời gian chờ |

**Không giải quyết backpressure bằng cách tăng `maxCapacity`.** Nó chỉ cho phép một buffer lớn hơn, không làm client nhận dữ liệu nhanh hơn. Khi peer chậm, cần giảm producer, chia batch có kiểm soát, trả lỗi hoặc đóng kết nối theo chính sách.

## 14. TLS, UDP và FileRegion ảnh hưởng tới sao chép

### 14.1. TLS thay đổi đường xử lý byte

Khi có `SslHandler`, dữ liệu ứng dụng cần được mã hóa thành TLS records. Việc ghép `CompositeByteBuf` hay tạo `retainedSlice` ở tầng ứng dụng **không bảo đảm zero-copy end-to-end**, bởi mã hóa có thể cần đọc, biến đổi và ghi dữ liệu vào vùng nhớ khác.

Chọn pooled/direct allocator và batch có thể giúp hiệu năng trong một số workload, nhưng phải benchmark trên đúng TLS provider, cipher suite, kích thước message và transport.

### 14.2. UDP giữ ranh giới datagram

`DatagramPacket` trong Netty chứa `ByteBuf` của payload và metadata địa chỉ. Gửi một packet qua `writeAndFlush` vẫn đòi hỏi quản lý buffer ownership. UDP không có ranh giới byte stream như TCP, nhưng payload quá lớn có thể bị từ chối, phân mảnh ở tầng IP hoặc ảnh hưởng mạng; không tăng capacity tùy ý chỉ để đẩy datagram khổng lồ.

### 14.3. Chuyển file và zero-copy ở tầng kernel

Netty có `FileRegion`, ví dụ `DefaultFileRegion`, cho một số trường hợp chuyển dữ liệu file qua socket mà không đưa toàn bộ nội dung qua một mảng `byte[]` trong heap Java. Tuy vậy, khả năng tối ưu phụ thuộc OS/transport và thường **không áp dụng trực tiếp khi phải mã hóa TLS ở tầng ứng dụng**.

Không dùng câu “Netty luôn gửi file zero-copy”: cần xác định đường đi file, transport, TLS, codec và tính tương thích thực tế.

## 15. Kiểm thử bằng JUnit 5 và EmbeddedChannel

Các test dưới đây chủ yếu kiểm tra **hợp đồng ByteBuf và ownership**, không khẳng định thuật toán cấp phát nội bộ có số lần copy cố định. Nếu cần kiểm tra latency/copy thật, phải dùng profiling/benchmark ở môi trường phù hợp.

### 15.1. Capacity tăng nhưng không vượt maxCapacity

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ByteBufGrowthTest {
    @Test
    void growsWithinMaximumAndRejectsOversizedWrite() {
        ByteBuf buf = Unpooled.buffer(4, 16);
        try {
            buf.writeBytes(new byte[12]);

            assertTrue(buf.capacity() >= 12);
            assertTrue(buf.capacity() <= 16);
            assertEquals(12, buf.writerIndex());
            assertEquals(12, buf.readableBytes());

            // 12 byte đã ghi + 5 byte mới > maxCapacity 16.
            assertThrows(IndexOutOfBoundsException.class,
                () -> buf.writeBytes(new byte[5]));

            assertEquals(12, buf.writerIndex());
        } finally {
            buf.release();
        }
    }

    @Test
    void clearResetsIndicesWithoutFreeingCapacity() {
        ByteBuf buf = Unpooled.buffer(8, 32);
        try {
            buf.writeBytes(new byte[10]);
            int before = buf.capacity();

            buf.clear();

            assertEquals(0, buf.readerIndex());
            assertEquals(0, buf.writerIndex());
            assertEquals(before, buf.capacity());
        } finally {
            buf.release();
        }
    }
}
```

Không assert capacity chính xác bằng 12 hoặc 16 sau tăng trưởng. Kiểm tra điều kiện API bảo đảm, không lệ thuộc thuật toán growth của một version Netty.

### 15.2. View và copy khác nhau về nội dung

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ByteBufViewTest {
    @Test
    void retainedSliceSharesBytesButCopyIsIndependent() {
        ByteBuf root = Unpooled.wrappedBuffer(
            new byte[] {10, 20, 30, 40});
        ByteBuf view = root.retainedSlice(1, 2);
        ByteBuf copy = root.copy(1, 2);

        try {
            root.setByte(1, 99);

            assertEquals(99, view.getUnsignedByte(0));
            assertEquals(20, copy.getUnsignedByte(0));
            assertEquals(2, root.refCnt());
            assertEquals(0, root.readerIndex());
        } finally {
            root.release();
            view.release();
            copy.release();
        }
    }
}
```

Test cho thấy zero-copy view có tính **aliasing**, còn copy có bộ nhớ riêng. Nó không đo số byte đã được copy bởi allocator trong những tối ưu nội bộ khác.

### 15.3. EmbeddedChannel kiểm thử framing qua nhiều chunk

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class LengthFrameTest {
    @Test
    void waitsForCompleteFrameBeforePublishingPayload() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                1024, 0, 4, 0, 4)
        );

        try {
            ByteBuf first = Unpooled.buffer();
            first.writeInt(5);
            first.writeBytes(new byte[] {1, 2});

            // EmbeddedChannel nhận ownership của first.
            assertFalse(ch.writeInbound(first));
            assertNull(ch.readInbound());

            ByteBuf second = Unpooled.wrappedBuffer(
                new byte[] {3, 4, 5});
            assertTrue(ch.writeInbound(second));

            ByteBuf payload = ch.readInbound();
            try {
                assertNotNull(payload);
                assertEquals(5, payload.readableBytes());
                for (int expected = 1; expected <= 5; expected++) {
                    assertEquals(expected, payload.readUnsignedByte());
                }
                assertNull(ch.readInbound());
            } finally {
                if (payload != null) {
                    payload.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test trên kiểm tra frame 5 byte được phát **chỉ sau khi đã nhận đủ bytes**. Nó không xác nhận kernel sẽ chia TCP thành đúng hai read như test; dữ liệu chia nhỏ được đưa vào bằng tay để mô phỏng tình huống mà decoder phải xử lý.

### 15.4. Ma trận kiểm thử đề xuất

| Tình huống | Kỳ vọng |
| --- | --- |
| Ghi vượt capacity nhưng dưới maxCapacity | Tăng dung lượng khi cần, giữ dữ liệu hợp lệ |
| Ghi vượt maxCapacity | Từ chối rõ, không làm mất chỉ số theo hợp đồng |
| `clear()` sau khi đọc | Reset reader/writer index, capacity không nhất thiết giảm |
| `discardReadBytes()` sau khi đã tiêu thụ prefix | Byte chưa đọc được giữ đúng thứ tự |
| `slice`/`retainedSlice` | Chia sẻ byte; retained reference có lifetime đúng |
| `copy` | Sau khi sửa nguồn, bản sao không đổi |
| `CompositeByteBuf` | Nội dung logic đúng; release component theo ownership |
| Partial TCP frame qua nhiều inbound chunks | Decoder chỉ phát payload sau khi đủ frame |
| Frame có length vượt giới hạn | Decoder từ chối, không cấp buffer theo length tùy ý |
| Channel đóng khi outbound đang pending | Các buffer được giải phóng theo ownership; future có kết quả phù hợp |
| Client đọc chậm | Không tăng queue vô hạn, có backpressure/quota |
| TLS pipeline | Kết quả đúng dù có transform/copy thêm vì mã hóa |

## 16. Đo hiệu năng và chi phí sao chép như thế nào?

Một benchmark tốt cần đo **tác động thực tế của lựa chọn buffer**, không chỉ so sánh thời gian gọi `slice()` với `copy()` ở một lần thực thi.

Các chỉ số nên cân nhắc:

| Chỉ số | Điều cần quan sát |
| --- | --- |
| Throughput | Số message/byte xử lý mỗi giây |
| Latency p50/p95/p99 | Biến động độ trễ khi mở rộng/compact hoặc allocation |
| Allocation rate | Số byte heap/direct memory mới cấp |
| Heap/direct memory footprint | Bộ nhớ giữ lại của allocator và ứng dụng |
| GC pause | Tác động của allocation heap và object churn |
| Pending outbound bytes | Dữ liệu chờ client nhận, không chỉ ByteBuf capacity |
| EventLoop lag | Handler có bị chiếm quá lâu vì copy/GC không |
| Số component composite | Metadata/gather I/O có vượt mức hợp lý không |
| Buffer leak warnings | Retained view có được release đúng lúc không |

Nếu cần benchmark vi mô, có thể dùng JMH với warm-up, các cấu hình allocation và payload size thực tế. Với ứng dụng Netty end-to-end, cần chạy load test qua TCP/UDP/TLS đúng môi trường và tránh để logger hoặc test harness tạo bias lớn hơn chi phí muốn đo.

### Những trường hợp cần so sánh

1. `alloc.buffer(16, limit)` rồi tăng nhiều lần so với cấp trước gần kích thước payload đã biết.
2. `copy(index,length)` so với `retainedSlice(index,length)` khi downstream tiêu thụ ngay.
3. Retained slice giữ lâu so với copy nhỏ rồi release cumulation sớm.
4. Nối header+payload bằng một buffer liên tục so với `CompositeByteBuf`.
5. Pooled/direct so với lựa chọn allocator khác, cùng phiên bản Netty và transport.
6. Có TLS và không TLS; có backpressure và không có backpressure.

**Không công bố một hệ số nhanh hơn cố định** khi chưa đo đúng workload. Ít copy ở bước A không luôn đồng nghĩa hệ thống nhanh hơn tổng thể; giữ view lâu hoặc có nhiều component cũng có chi phí.

## 17. Những lỗi thiết kế thường gặp

**Lỗi 1 — Chỉ quan tâm capacity, quên maxCapacity.** Decoder có thể tăng buffer theo dữ liệu độc hại. Cần giới hạn frame từ giao thức và quota trên từng kết nối.

**Lỗi 2 — Ghi từng byte vào buffer quá nhỏ rồi kết luận mọi writeByte đều rất chậm.** Chi phí chủ yếu có thể nằm ở các lần mở rộng; dùng size estimate và đo đúng.

**Lỗi 3 — Cấp 1 MiB cho mọi request 200 byte.** Lãng phí memory footprint; chọn kích thước theo phân phối payload và giới hạn chấp nhận.

**Lỗi 4 — Gọi clear để “giải phóng” hoặc xóa dữ liệu nhạy cảm.** Clear chỉ đổi chỉ số, không release hay xóa bytes.

**Lỗi 5 — Gọi discardReadBytes ở mọi lần read.** Dễ tạo nhiều lần di chuyển dữ liệu; thiết kế chính sách compaction phù hợp.

**Lỗi 6 — Tin slice là copy độc lập.** Slice chia sẻ byte; thay đổi/compact nguồn có thể làm view quan sát dữ liệu khác.

**Lỗi 7 — Dùng slice thường khi parent sắp release.** View có thể dùng memory không còn hợp lệ; cần retainedSlice/copy và ownership rõ.

**Lỗi 8 — Retain rồi không release.** Pool/direct memory có thể bị giữ lâu, dẫn tới leak và OOM dù heap nhìn chưa đầy.

**Lỗi 9 — Release cùng ByteBuf sau khi đã giao cho outbound.** Có thể gây double-release hoặc `IllegalReferenceCountException`.

**Lỗi 10 — Ghép quá nhiều component vào CompositeByteBuf.** Chi phí metadata, access và consolidation có thể lấn át lợi ích tránh copy.

**Lỗi 11 — Nghĩ direct ByteBuf luôn có array() và mọi NIO conversion đều zero-copy.** Kiểm tra `hasArray()`, `nioBufferCount()` và đường xử lý thực tế.

**Lỗi 12 — Nghĩ Netty flush đồng nghĩa peer đã nhận.** Write future là kết quả local, không phải ACK nghiệp vụ; copy và outbound queue không giải quyết độ tin cậy ứng dụng.

**Lỗi 13 — Tối ưu copy nhưng bỏ qua TLS.** Mã hóa có thể cần transform thêm; đo trên đúng pipeline đã bật TLS.

**Lỗi 14 — Giữ payload quá lâu trong queue async không giới hạn.** Retained buffer làm bộ nhớ không thể tái sử dụng sớm; cần timeout, quota, cancellation và release.

## 18. Câu hỏi tự kiểm tra

1. `capacity()`, `maxCapacity()` và `writableBytes()` khác nhau thế nào?
2. Vì sao `writerIndex=capacity` chưa chắc có nghĩa không thể ghi thêm?
3. `ensureWritable(1024)` làm gì khi buffer chỉ còn 128 byte writable? Có bảo đảm đúng một lần cấp phát hay một mức capacity cụ thể không?
4. Một decoder biết payload dài 200 KiB. Vì sao cấp phát theo độ dài đã xác thực có thể giảm chi phí hơn mở rộng từ 16 byte?
5. Vì sao `clear()` không giải phóng và không xóa dữ liệu vật lý của ByteBuf?
6. Khi nào `discardReadBytes()` có thể phát sinh copy? Vì sao không nên gọi liên tục?
7. `copy()` và `retainedSlice()` khác nhau về aliasing, bộ nhớ và reference counting ra sao?
8. Vì sao retained slice không tự bảo đảm “snapshot dữ liệu không đổi”?
9. `readRetainedSlice(n)` có tác động thế nào đến `readerIndex` của nguồn?
10. `CompositeByteBuf` có thể giảm copy bằng cách nào, và vì sao vẫn cần giới hạn số component?
11. Vì sao `ctx.alloc()` thường được ưu tiên hơn gọi `Unpooled.buffer()` tùy tiện trong handler?
12. Khi nào dùng heap ByteBuf, khi nào dùng direct ByteBuf? Có nên khẳng định một loại luôn nhanh hơn không?
13. `SimpleChannelInboundHandler<ByteBuf>` muốn echo inbound message bất đồng bộ phải xử lý reference count thế nào?
14. Khi client đọc chậm, tại sao tăng `maxCapacity` không thay thế được backpressure?
15. Vì sao bật TLS khiến một đường đi “zero-copy” ở tầng ứng dụng vẫn có thể tạo các bản sao khác?
16. `EmbeddedChannel` kiểm tra được gì về frame bị chia nhỏ, và phần nào vẫn cần load test TCP thật?
17. Vì sao giới hạn 1 MiB **mỗi buffer** không đủ bảo vệ một server có nhiều nghìn kết nối?
18. Khi quyết định dùng `retainedSlice` thay vì `copy`, cần xem xét thêm lifetime của decoder cumulation như thế nào?

**Bài thực hành:** xây dựng encoder cho giao thức length-prefix với giới hạn 1 MiB, so sánh cấp phát `buffer(16,max)` rồi ghi từng phần với `buffer(frameSize,frameSize)` cho frame có độ dài đã biết. Viết test JUnit cho giới hạn capacity, `clear`, `discardReadBytes`, `copy` và `retainedSlice`. Dùng `EmbeddedChannel` đưa cùng một frame qua hai lần `writeInbound`; xác nhận decoder chỉ phát message khi đủ byte và giải phóng ByteBuf sau khi dùng. Cuối cùng, chạy benchmark có/không TLS với client đọc chậm, quan sát pool, direct memory, pending writes và p99 latency trước khi kết luận nên tối ưu theo hướng nào.

## 19. Ghi nhớ

**Mở rộng dung lượng ByteBuf có thể cần cấp phát và sao chép dữ liệu; tránh cả việc tăng quá nhiều lần lẫn cấp phát quá lớn ngay từ đầu.** `capacity` là dung lượng hiện tại, `maxCapacity` là giới hạn, còn `readerIndex/writerIndex` chỉ xác định vùng dữ liệu logic. `ensureWritable` và các write method có thể tăng capacity trong giới hạn; `clear` không giải phóng bộ nhớ; `discardReadBytes` có thể phải di chuyển dữ liệu. `copy` tạo nội dung độc lập, trong khi `slice/duplicate/retainedSlice` chia sẻ storage và đòi hỏi quản lý lifetime đúng; `CompositeByteBuf` giảm một số lần copy nhưng không miễn phí. Khi áp dụng trong Netty, phải kết hợp giới hạn frame, `ByteBuf` reference counting, backpressure, pipeline/codec và TLS, rồi đo trên workload thực tế trước khi chọn phương án tối ưu.
