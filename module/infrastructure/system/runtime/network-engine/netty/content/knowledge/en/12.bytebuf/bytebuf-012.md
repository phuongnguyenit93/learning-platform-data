# Làm việc với NIO buffer và API ngoài Netty

Trong chương **ByteBuf** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, `ByteBuf` là cấu trúc dữ liệu chủ đạo để xử lý byte trong `ChannelPipeline`, codec và các transport TCP/UDP. Tuy nhiên, nhiều API của JDK và thư viện bên ngoài nhận **`java.nio.ByteBuffer`**, `byte[]`, `InputStream` hoặc một vùng nhớ riêng, không hiểu trực tiếp kiểu `io.netty.buffer.ByteBuf`. Khi cần dùng chung, lập trình viên phải giải quyết ba vấn đề độc lập:

1. **Ánh xạ dữ liệu:** lấy đúng những byte muốn chuyển mà không đọc nhầm vùng chưa ghi hoặc làm thay đổi chỉ số ngoài ý muốn.
2. **Vòng đời bộ nhớ:** biết khi nào dữ liệu được chia sẻ, sao chép, giữ reference và giải phóng.
3. **Mô hình thực thi:** xác định API ngoài Netty có thể **blocking**, giữ buffer bất đồng bộ hoặc chạy trên thread khác hay không; tuyệt đối tránh chặn `EventLoop`.

Điều quan trọng nhất: **một `ByteBuffer` được lấy từ `ByteBuf.nioBuffer()` không đồng nghĩa với một bản sao độc lập có vòng đời riêng**. Nó có thể là view trên vùng nhớ do Netty quản lý; nếu `ByteBuf` đã `release()`, việc tiếp tục dùng view có thể đọc dữ liệu đã tái sử dụng hoặc gặp lỗi không dự đoán được. Ngược lại, với buffer phức hợp, API có thể phải tạo bản sao để gom dữ liệu thành một vùng liên tục, làm thay đổi cả chi phí và tính chất chia sẻ.

Bài viết sử dụng API phổ biến của **Netty 4.1.x** và Java NIO. Những ví dụ dùng Java 8+ khi có thể; nếu API của thư viện ngoài giữ lại `ByteBuffer` sau khi phương thức trả về, phải tuân theo hợp đồng async và ownership riêng của thư viện đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `ByteBuf.readerIndex()/writerIndex()` với `ByteBuffer.position()/limit()`.
2. Dùng `nioBuffer()`, `nioBuffer(index, length)`, `nioBuffers()`, `nioBufferCount()` đúng cho buffer thông thường và buffer phức hợp.
3. Phân biệt **view/sharing** với **copy**, kể cả khi bọc `ByteBuffer` thành `ByteBuf` bằng `Unpooled.wrappedBuffer(...)`.
4. Truyền dữ liệu an toàn sang API JDK như `MessageDigest.update(ByteBuffer)`, `FileChannel.write(ByteBuffer)` hoặc API NIO nhận nhiều buffers.
5. Xử lý partial read/write và không nhầm thay đổi position của NIO buffer với chỉ số của Netty buffer.
6. Tổ chức xử lý ngoài EventLoop có giới hạn khi cần API có thể blocking hoặc tác vụ CPU nặng.
7. Giữ đúng lifetime khi một API bất đồng bộ giữ buffer sau khi lời gọi trả về.
8. Kiểm thử, chẩn đoán lỗi `IllegalReferenceCountException`, memory leak, dữ liệu sai và hiệu năng chuyển đổi.

## 2. Hai mô hình vùng nhớ: ByteBuf và ByteBuffer

### 2.1. `ByteBuf` của Netty

`ByteBuf` có những chỉ số quan trọng:

- `readerIndex`: vị trí đọc tiếp theo.
- `writerIndex`: ranh giới byte đã được ghi vào buffer.
- `capacity`: dung lượng vùng lưu trữ.
- `readableBytes() = writerIndex - readerIndex`.
- `writableBytes() = capacity - writerIndex`.

Một buffer Netty có thể dùng **heap memory**, **direct memory** hoặc gồm nhiều thành phần như `CompositeByteBuf`. Buffer có thể được cấp phát từ allocator có **pooling**, tái sử dụng vùng nhớ và **reference counting**. Chỉ số của Netty được quản lý bởi chính `ByteBuf`.

```text
ByteBuf:
0           readerIndex             writerIndex          capacity
|----------------|========================|---------------------|
    đã đọc             readable bytes         vùng còn có thể ghi
```

### 2.2. `ByteBuffer` của Java NIO

`ByteBuffer` sử dụng những thuộc tính khác:

- `position`: vị trí đọc/ghi tiếp theo của **view NIO hiện tại**.
- `limit`: ranh giới mà thao tác tương đối được phép chạm tới.
- `capacity`: dung lượng cố định của buffer NIO.
- `remaining() = limit - position`.
- `flip()`: thường dùng sau khi **ghi dữ liệu vào ByteBuffer**, chuẩn bị nó để **đọc**.
- `clear()`: đặt lại position/limit để **ghi đè/tái sử dụng**, không xóa nội dung vùng nhớ.
- `slice()` và `duplicate()`: tạo view NIO có trạng thái position/limit riêng nhưng có thể **chung nội dung bộ nhớ**.

```text
ByteBuffer (đang đọc):
0         position          limit                capacity
|-------------|================|----------------------|
    đã dùng        remaining        ngoài giới hạn hiện tại
```

**Không có phép đồng bộ tự động hai bộ chỉ số.** Nếu bạn lấy `ByteBuffer nio = byteBuf.nioBuffer()` rồi một API làm `nio.position()` tăng, `byteBuf.readerIndex()` **không vì thế tự tăng**. Ngược lại, việc gọi `byteBuf.skipBytes(n)` không tự cập nhật position của những `ByteBuffer` view đã lấy ra trước đó.

### 2.3. Bảng so sánh nhanh

| Khía cạnh | Netty `ByteBuf` | JDK `ByteBuffer` |
| --- | --- | --- |
| Vị trí đọc | `readerIndex` | `position` trong chế độ đọc |
| Vùng có dữ liệu | `[readerIndex, writerIndex)` | `[position, limit)` |
| Ghi thêm dữ liệu | `writeBytes(...)` cập nhật `writerIndex` | `put(...)` cập nhật `position` |
| Quản lý bộ nhớ | Có thể pooled, reference-counted | Bản thân ByteBuffer không expose `release()` |
| Heap/direct | Có | Có |
| Buffer nhiều thành phần | `CompositeByteBuf` | Một `ByteBuffer` diễn tả một vùng liên tục; API có thể nhận mảng buffers |
| Tương thích API Java NIO | `nioBuffer()/nioBuffers()` | Là kiểu đầu vào trực tiếp của nhiều JDK NIO APIs |
| Sở hữu dữ liệu khi chuyển view | Phải giữ vòng đời Netty buffer | View **không tự tăng** reference count Netty |

Vì vậy, chọn kiểu buffer không chỉ là chọn tên class. Nó quyết định **ai được phép sửa dữ liệu**, **chỉ số nào tiến lên** và **ai phải thu hồi vùng nhớ**.

## 3. Chuyển từ ByteBuf sang ByteBuffer

Các API quan trọng của `ByteBuf`:

| Phương thức | Kết quả | Tình huống |
| --- | --- | --- |
| `nioBuffer()` | Một `ByteBuffer` đại diện vùng byte đang đọc | API ngoài chỉ nhận một buffer |
| `nioBuffer(index, length)` | `ByteBuffer` cho một vùng chỉ định, không tự tiêu thụ chỉ số Netty | Hash/checksum hoặc chuyển một field cụ thể |
| `nioBuffers()` | Mảng `ByteBuffer[]` cho vùng readable | Gathering write, nhất là với `CompositeByteBuf` |
| `nioBuffers(index, length)` | Mảng NIO views cho vùng cụ thể | Ghi một phần của buffer phức hợp |
| `nioBufferCount()` | Thông tin số buffer NIO liên quan biểu diễn dữ liệu | Quyết định dùng API single-buffer hay multiple-buffer |
| `internalNioBuffer(index, length)` | Truy cập một NIO buffer nội bộ khi implementation hỗ trợ | Chỉ dành cho code hiểu rõ hiệu năng và ownership |
| `getBytes(index, byte[])` | Copy byte mà không tiêu thụ `readerIndex` | Snapshot nhỏ, API chỉ chấp nhận array |
| `copy(index, length)` | Tạo `ByteBuf` độc lập với dữ liệu được sao chép | Cần tách lifetime khỏi nguồn |

**Đối với hầu hết code tích hợp, bắt đầu bằng `nioBuffer(...)` hoặc `nioBuffers(...)`; tránh `internalNioBuffer(...)`.** Một số buffer không hỗ trợ cách truy cập nội bộ, và phương thức này có các ràng buộc về reuse/view khiến việc giữ lại hoặc sửa position của buffer nội bộ đặc biệt nguy hiểm.

### 3.1. Lấy đúng vùng readable

```java
ByteBuf data = ...;

int start = data.readerIndex();
int length = data.readableBytes();

ByteBuffer nio = data.nioBuffer(start, length);
// nio.remaining() biểu diễn số byte cần chuyển;
// data.readerIndex() không đổi chỉ vì tạo view.
```

Đoạn trên là ví dụ trích; `data` phải còn hợp lệ (refCnt lớn hơn 0) trong suốt thời gian dùng view. `index/length` là chỉ số **theo ByteBuf gốc**, không phải offset trực tiếp vào mảng backing tùy ý.

Khi cần quan sát mà **không tiêu thụ** dữ liệu Netty, nên dùng `getBytes` hoặc view như trên. Khi thực sự muốn tiêu thụ, cập nhật `readerIndex` **một cách có chủ đích** sau khi API xử lý xong và đã xác minh số byte cần chuyển.

### 3.2. View có thật sự zero-copy?

Không được khẳng định mọi `nioBuffer()` đều zero-copy.

- Với `ByteBuf` tương ứng một vùng heap/direct contiguous, nhiều implementation trả một NIO view **chia sẻ nội dung**, không copy byte.
- Với `CompositeByteBuf` chứa nhiều thành phần, tạo **một ByteBuffer duy nhất** có thể yêu cầu **gom/copy** sang vùng tạm.
- Với các buffer/read-only wrapper khác, tính chất sharing hoặc khả năng sửa nội dung có thể khác nhau.

Vì vậy khi muốn hạn chế copy trên `CompositeByteBuf`, ưu tiên `nioBuffers()` nếu API bên ngoài hỗ trợ **scatter/gather**. Và dù việc chuyển đổi có copy hay không, **đừng dùng sự tình cờ ấy làm hợp đồng lifetime**: nếu cần dữ liệu tồn tại độc lập, hãy sao chép rõ ràng.

### 3.3. Lưu ý ByteBuffer có thể read-only

Không nên mặc định `nio.hasArray()` là true hoặc `nio.put(...)` luôn hợp lệ. Một NIO view có thể là **direct buffer**, **read-only buffer** hoặc không expose mảng Java. `ByteBuffer.array()` có thể ném `UnsupportedOperationException` hoặc `ReadOnlyBufferException` tùy loại buffer.

Nếu một API chỉ nhận `byte[]`, dùng copy có kiểm soát:

```java
byte[] snapshot = new byte[buf.readableBytes()];
buf.getBytes(buf.readerIndex(), snapshot);

// snapshot là mảng độc lập để truyền cho API chỉ nhận byte[].
// Không tự thay đổi readerIndex của buf.
```

Với dữ liệu lớn, hãy giới hạn kích thước snapshot; đừng cấp phát mảng theo length do client không tin cậy khai báo mà chưa kiểm tra quota.

## 4. Ví dụ chạy độc lập: position của ByteBuffer không thay readerIndex của ByteBuf

Ví dụ sau dùng Netty 4.x và Java chuẩn; nó minh họa cả hai chiều chuyển dữ liệu, cách JDK `MessageDigest` tiêu thụ một NIO view và cách copy từ NIO về Netty.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;

public final class ByteBufNioInteropDemo {
    public static void main(String[] args) throws Exception {
        ByteBuf netty = Unpooled.buffer(64);
        try {
            netty.writeBytes("hello".getBytes(StandardCharsets.UTF_8));

            int initialReader = netty.readerIndex();
            int initialWriter = netty.writerIndex();

            // Chỉ chọn vùng đã ghi; không thay chỉ số Netty.
            ByteBuffer nioView = netty.nioBuffer(
                netty.readerIndex(), netty.readableBytes());

            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(nioView.duplicate());
            byte[] hash = digest.digest();

            System.out.println("SHA-256: " + Arrays.toString(hash));
            System.out.println("Netty indices unchanged: "
                + (netty.readerIndex() == initialReader)
                + ", " + (netty.writerIndex() == initialWriter));

            // Nguồn là ByteBuffer: chuyển bytes vào ByteBuf.
            ByteBuffer source = ByteBuffer.wrap(
                " world".getBytes(StandardCharsets.UTF_8));
            netty.writeBytes(source);
            System.out.println("NIO source remaining: "
                + source.remaining()); // 0: source.position tiến lên.

            // Tiêu thụ dữ liệu Netty sang một ByteBuffer đích.
            ByteBuffer target = ByteBuffer.allocate(netty.readableBytes());
            netty.readBytes(target);   // readerIndex của Netty tiến lên.
            target.flip();             // NIO chuyển sang chế độ đọc.

            System.out.println("Message: "
                + StandardCharsets.UTF_8.decode(target));
            System.out.println("Netty readable after read: "
                + netty.readableBytes()); // 0.
        } finally {
            netty.release();
        }
    }
}
```

**Điểm cần quan sát:**

1. `digest.update(nioView.duplicate())` tiêu thụ `position` của **duplicate**, không thay `position` của `nioView` và không tự thay `netty.readerIndex()`.
2. `netty.writeBytes(source)` lấy các byte ở vùng `[source.position(), source.limit())`; sau đó `source.position()` tiến lên và `netty.writerIndex()` cũng tăng.
3. `netty.readBytes(target)` chuyển dữ liệu từ vùng readable sang ByteBuffer đích; `netty.readerIndex()` tăng theo số byte đọc, còn `target.position()` tăng theo số byte ghi vào.
4. `target.flip()` áp dụng cho ByteBuffer đích vì ta vừa **ghi** dữ liệu vào nó. Không gọi `flip()` bừa bãi trên view đang ở trạng thái sẵn sàng đọc.
5. `release()` thuộc **ByteBuf**; JDK `ByteBuffer` không có phương thức release tương đương và không tự quản lý reference count Netty.

Nếu sử dụng view chia sẻ vùng nhớ, không được tiếp tục truy cập view **sau khi finally release nguồn**. Trong ví dụ, mọi thao tác với view đều hoàn tất trước `release()`.

## 5. Chuyển từ ByteBuffer sang ByteBuf

Khi API ngoài trả về một NIO `ByteBuffer`, có ít nhất ba lựa chọn:

| Cách | Ý nghĩa | Ownership và chi phí |
| --- | --- | --- |
| `Unpooled.wrappedBuffer(nio)` | Bọc vùng **remaining** của ByteBuffer để Netty đọc | Có thể chia sẻ dữ liệu, không copy; phải bảo đảm backing memory còn hợp lệ |
| `Unpooled.copiedBuffer(nio)` | Copy vùng bytes đang đọc sang ByteBuf mới | Dữ liệu độc lập hơn; tốn copy và vẫn cần release ByteBuf mới |
| `allocator.buffer(n).writeBytes(nio)` | Cấp buffer Netty rồi copy từ NIO source | Dùng allocator có pooling nếu phù hợp; xử lý exception và release đúng |

### 5.1. Wrapping không phải cloning

```java
ByteBuffer external = ByteBuffer.wrap(
    "NETTY".getBytes(StandardCharsets.UTF_8));

ByteBuf wrapped = Unpooled.wrappedBuffer(external);
try {
    System.out.println(wrapped.toString(StandardCharsets.UTF_8));
} finally {
    wrapped.release();
}
```

Trong trường hợp dữ liệu được bọc chia sẻ, người gọi cần đảm bảo backing storage của `external` không bị ghi đè hoặc tái sử dụng khi Netty còn dùng. `wrappedBuffer` không tự tạo isolation giữa các luồng và không được dùng để “chữa” một lifetime chưa rõ ràng của API ngoài.

Với `ByteBuffer` là một view của **ByteBuf khác**, hãy đặc biệt cẩn thận: bọc lại view bằng một ByteBuf mới không tự động tạo **reference-count link** quản lý vòng đời của ByteBuf nguồn. Không phát minh ownership mới bằng cách bọc qua lại nhiều lần; nếu cần truyền ownership độc lập, chọn copy hoặc dùng API retain/duplicate của Netty phù hợp.

### 5.2. Copy khi cần snapshot độc lập

```java
ByteBuffer source = ByteBuffer.wrap(
    "stable data".getBytes(StandardCharsets.UTF_8));

ByteBuf detached = Unpooled.copiedBuffer(source);
try {
    // detached sở hữu dữ liệu độc lập được copy từ source.
    // Có thể truyền detached vào Netty pipeline theo hợp đồng ownership.
} finally {
    detached.release(); // Chỉ khi chưa chuyển quyền sở hữu.
}
```

Nếu gọi `channel.writeAndFlush(detached)` và Netty đã tiếp quản message, **không được unconditional release lại** cùng reference trong `finally`. Cần phân biệt code chỉ *đọc/sử dụng tạm* buffer với code *chuyển ownership cho pipeline*.

### 5.3. ByteOrder và định dạng nhị phân

`ByteBuffer.order(ByteOrder.LITTLE_ENDIAN)` ảnh hưởng việc diễn giải multi-byte values trên NIO view. `ByteBuf` cũng có API đọc big-endian/little-endian (ví dụ `readInt()` và `readIntLE()`). Khi tích hợp binary protocol, đừng phụ thuộc vào thứ tự byte mặc định của hai thư viện mà không đặt contract rõ.

Một message TCP phải quy định byte order, encoding, length-prefix và cách xử lý frame dở dang. **Chuyển buffer không tự sinh ranh giới request**. Nếu đã có decoder Netty biến TCP byte stream thành complete message, nên chuyển đúng payload đã được xác minh thay vì đưa toàn bộ socket buffer thẳng tới API bên ngoài.

## 6. CompositeByteBuf và API scatter/gather

`CompositeByteBuf` là buffer logic có nhiều thành phần. Nó cho phép biểu diễn dữ liệu ghép từ nhiều ByteBuf mà không nhất thiết copy tất cả bytes thành một vùng mới ngay khi ghép. Nhưng một API đòi **một** ByteBuffer contiguous có thể buộc Netty **copy khi chuyển đổi**.

```mermaid
flowchart LR
    CB["CompositeByteBuf"] --> A["Component A: bytes 0..2"]
    CB --> B["Component B: bytes 3..5"]
    CB --> C["Component C: bytes 6..8"]
    A --> NV1["ByteBuffer 1"]
    B --> NV2["ByteBuffer 2"]
    C --> NV3["ByteBuffer 3"]
    NV1 --> IO["API nhận ByteBuffer[]"]
    NV2 --> IO
    NV3 --> IO
```

Khi `nioBufferCount()` lớn hơn 1, `nioBuffers()` thường là cách tự nhiên để truyền dữ liệu tới API hỗ trợ **gathering write**, chẳng hạn `GatheringByteChannel.write(ByteBuffer[])` hoặc `FileChannel.write(ByteBuffer[])`.

### 6.1. Ví dụ kiểm tra nhiều NIO views

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public final class CompositeNioDemo {
    public static void main(String[] args) {
        ByteBuf first = Unpooled.copiedBuffer(
            "abc", StandardCharsets.UTF_8);
        ByteBuf second = Unpooled.copiedBuffer(
            "def", StandardCharsets.UTF_8);

        CompositeByteBuf composite = Unpooled.compositeBuffer();
        // Khi addComponents thành công, composite sở hữu components.
        composite.addComponents(true, first, second);

        try {
            System.out.println("Components: " + composite.numComponents());
            System.out.println("NIO buffers: " + composite.nioBufferCount());

            ByteBuffer[] parts = composite.nioBuffers(
                composite.readerIndex(), composite.readableBytes());

            for (ByteBuffer part : parts) {
                ByteBuffer copyOfPosition = part.duplicate();
                System.out.print(StandardCharsets.UTF_8
                    .decode(copyOfPosition).toString());
            }
            System.out.println();
        } finally {
            // Giải phóng composite sẽ giải phóng components mà nó sở hữu.
            composite.release();
        }
    }
}
```

**Ownership:** `addComponents(true, first, second)` chuyển các component vào composite khi thành công; không gọi `first.release()` và `second.release()` thêm lần nữa ở đường thành công. Khi xây code production có thể gặp exception trong lúc ghép, cần xử lý ownership của từng buffer chưa được chuyển thành công.

**Cảnh báo về hiệu năng:** `composite.nioBuffer(index, length)` có thể tạo **một copy mới** để gom các component thành một vùng nếu API yêu cầu single-buffer. Không đoán rằng “`nioBuffer` luôn zero-copy”. Ưu tiên `nioBuffers` với các API có khả năng nhận mảng buffers; nếu consumer yêu cầu contiguous buffer, cân nhắc copy có chủ ý và đo chi phí.

## 7. Kết nối với FileChannel và các API JDK có thể blocking

`FileChannel` nhận `ByteBuffer` và có overload nhận mảng `ByteBuffer[]`. Nhiều người thấy từ “NIO” rồi suy ra mọi lời gọi của `FileChannel` **không blocking**. Điều đó sai: thao tác đọc/ghi file của `FileChannel` có thể **chặn thread đang gọi** để đợi OS/storage.

**Không thực hiện `FileChannel.write(...)` trên Netty EventLoop** chỉ vì tham số của nó là ByteBuffer. Nếu cần thao tác file đáng kể, hãy chuyển sang **bounded executor** hoặc kiến trúc I/O thích hợp, và bảo vệ dữ liệu giữ qua ranh giới luồng.

### 7.1. Partial write: phải kiểm tra `hasRemaining()`

Ví dụ ghi một ByteBuffer vào `FileChannel`:

```java
// Đoạn trích chạy trong worker thread dành cho file I/O,
// không chạy trong channelRead() trên Netty EventLoop.
while (nio.hasRemaining()) {
    int written = fileChannel.write(nio);
    if (written <= 0) {
        throw new IOException("No progress while writing file");
    }
}
```

Một lần `write(nio)` **không buộc ghi hết `nio.remaining()` byte**. Nó có thể chỉ chuyển một phần, và `nio.position()` tiến lên tương ứng. Vòng lặp kiểm tra `hasRemaining` để tránh cắt cụt dữ liệu. Trong ví dụ có chính sách fail-fast khi không tiến triển để tránh busy-spin vô hạn; production cần chính sách retry/timeout phù hợp đặc tính storage/API.

Tương tự, khi truyền `ByteBuffer[]` cho một gathering channel, phải biết **tổng số byte thực sự đã ghi** và **những buffer nào còn remaining**. Đừng giả định gọi một lần `write(buffers)` là toàn bộ message đã được xử lý.

### 7.2. Không tự tăng readerIndex theo số byte đã *dự định* ghi

Nếu dùng NIO views lấy từ `ByteBuf`, việc `FileChannel.write(view)` thay đổi `view.position()` nhưng không cập nhật `ByteBuf.readerIndex()`. Nếu muốn đánh dấu đã tiêu thụ dữ liệu sau một thao tác thành công, hãy dùng **số byte thực tế đã ghi**:

```java
int before = nio.position();
int written = fileChannel.write(nio);

// Nếu đây là một ByteBuf do caller sở hữu và muốn tiêu thụ,
// chỉ sau khi bảo đảm đúng thread/đúng ranh giới:
source.skipBytes(written);

// Không sử dụng source.skipBytes(nio.limit()) một cách mù quáng.
```

Đoạn trích minh họa dành cho một vùng liên tục với `source` đang ở đúng readerIndex tương ứng `nio`, và chỉ khi không có thread nào khác đồng thời thay đổi chỉ số. Với nhiều NIO views/partial writes, nên tách một biến `consumed` được kiểm soát và cập nhật Netty index tại điểm an toàn sau khi tổng hợp tiến trình. **Không** cập nhật ByteBuf đang thuộc một handler khác hoặc đã được pipeline tiếp quản.

### 7.3. Ví dụ offload file I/O với ownership rõ ràng

Một handler nhận **một payload `ByteBuf` đã được đóng khung đầy đủ** có thể snapshot dữ liệu rồi gửi tác vụ ghi file sang pool riêng. Ví dụ trích dưới đây minh họa rõ **không sử dụng inbound ByteBuf sau callback** và **không ghi file trên EventLoop**:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class FileOffloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor boundedFileExecutor;
    private final Path uniqueTarget;

    // uniqueTarget phải được xác thực, cô lập riêng cho payload này.
    public FileOffloadHandler(
            Executor boundedFileExecutor, Path uniqueTarget) {
        this.boundedFileExecutor = boundedFileExecutor;
        this.uniqueTarget = uniqueTarget;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf input) {
        // Snapshot độc lập, tránh use-after-release từ auto-release.
        ByteBuf owned = input.copy();

        try {
            boundedFileExecutor.execute(() -> {
                try {
                    // Trên thread của file pool; không chặn EventLoop.
                    try (FileChannel out = FileChannel.open(
                            uniqueTarget,
                            StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE)) {
                        ByteBuffer[] segments = owned.nioBuffers(
                            owned.readerIndex(), owned.readableBytes());
                        for (ByteBuffer segment : segments) {
                            while (segment.hasRemaining()) {
                                int n = out.write(segment);
                                if (n <= 0) {
                                    throw new IOException(
                                        "File write made no progress");
                                }
                            }
                        }
                    }

                    // Kết quả trả về đúng executor của handler.
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive()) {
                            ctx.writeAndFlush("SAVED\n");
                        }
                    });
                } catch (IOException e) {
                    ctx.executor().execute(
                        () -> ctx.fireExceptionCaught(e));
                } finally {
                    owned.release(); // Cleanup success/error file I/O.
                }
            });
        } catch (RejectedExecutionException rejected) {
            owned.release(); // Chưa bàn giao task: caller vẫn sở hữu.
            ctx.fireExceptionCaught(rejected);
        }
    }
}
```

**Điều kiện của mẫu:** `uniqueTarget` không được dùng đồng thời cho các payload khác và đã được kiểm soát chống path traversal; `boundedFileExecutor` là executor **có giới hạn** do ứng dụng quản lý. Pipeline phải có outbound encoder cho `String` nếu muốn gửi `"SAVED\n"` như trong code; nếu không, tạo response `ByteBuf` phù hợp. Ví dụ chưa định nghĩa quota payload, deadline, xử lý executor bị từ chối khi shutdown, deadline của thao tác file hoặc cơ chế rollback file tạo dở dang.

Nếu `ctx.executor().execute(...)` bị từ chối khi Channel/EventLoopGroup đang đóng, callback completion không chạy; production phải xử lý trường hợp đó và log kết quả **ngoài EventLoop** nếu cần. Buffer `owned` trong ví dụ vẫn được giải phóng ở `finally` của file task. Với tác vụ có thể bị hủy **trước khi chạy**, cần cơ chế cleanup bổ sung: `finally` trong Runnable không chạy nếu Runnable chưa bắt đầu.

### 7.4. Bảo vệ trạng thái application trước file I/O chậm

Khi offload, completion có thể đến **sau** khi Channel đóng, timeout hết hoặc request ID đã bị hủy. Trước khi gửi kết quả, kiểm tra trạng thái request, không chỉ `channel.isActive()`. Việc file đã được ghi thành công **không tự biến mất** nếu client disconnect; cần quy định rõ tác dụng phụ có được giữ, bị bù trừ hoặc bị bỏ.

Nếu một Channel nhận nhiều payload, kết quả file I/O có thể hoàn tất **khác thứ tự nhận** trên pool nhiều worker. Cần sequence/request ID và điểm cập nhật state thống nhất. Nếu để các kết quả tự ghi vào cùng một file, phải thiết kế locking, offset hoặc thứ tự append phù hợp; `ByteBuffer[]` không giải quyết những vấn đề này.

## 8. AsynchronousFileChannel và API giữ ByteBuffer sau khi trả về

`AsynchronousFileChannel.write(ByteBuffer src, long position, A attachment, CompletionHandler<Integer, ? super A> handler)` là API bất đồng bộ ở JDK: phương thức có thể **trả về trước khi dữ liệu trong ByteBuffer được xử lý xong**. Trong khoảng đó, API có thể **giữ tham chiếu và đọc nội dung buffer ở thời điểm sau**.

Nếu truyền một view từ `ByteBuf.nioBuffer()` cho một API kiểu này:

```java
ByteBuffer nioView = inbound.nioBuffer(
    inbound.readerIndex(), inbound.readableBytes());

// NGUY HIỂM nếu inbound bị auto-release ngay sau channelRead0,
// trong khi tác vụ bất đồng bộ còn giữ nioView.
asyncFileChannel.write(nioView, 0L, null, completionHandler);
```

Bạn không thể giải phóng `inbound` khi callback `channelRead0` kết thúc rồi mong async writer luôn nhìn thấy dữ liệu gốc hợp lệ. `ByteBuffer` không tự tăng `ByteBuf.refCnt()` và pooled memory có thể được Netty tái sử dụng.

### 8.1. Cách an toàn: snapshot độc lập và giữ tới completion

Ví dụ chuyển dữ liệu sang **byte array copy** rồi tạo NIO buffer bao mảng:

```java
byte[] snapshot = new byte[inbound.readableBytes()];
inbound.getBytes(inbound.readerIndex(), snapshot);
ByteBuffer ownedNio = ByteBuffer.wrap(snapshot);

// ownedNio và snapshot không dựa vào lifetime của inbound ByteBuf.
// Giữ chúng không bị sửa/clear/put cho đến khi async write hoàn tất.
asyncFileChannel.write(ownedNio, offset, null,
    new CompletionHandler<Integer, Void>() {
        @Override
        public void completed(Integer count, Void ignored) {
            // Một lần write có thể chỉ hoàn thành một phần.
            // Nếu còn ownedNio.hasRemaining(), lên lịch lần ghi tiếp
            // tại offset đã tăng đúng count, hoặc báo lỗi theo policy.
            // Chỉ thông báo request done khi toàn bộ bytes đã ghi.
        }

        @Override
        public void failed(Throwable cause, Void ignored) {
            // Ghi nhận lỗi, cleanup request/channel state.
        }
    });
```

Đây là **đoạn minh họa ý tưởng**, không phải thủ tục ghi file đầy đủ; cần giữ `AsynchronousFileChannel` mở, quản lý partial writes, offset và completion. Dữ liệu `snapshot` do GC quản lý, nhưng không được sửa trước khi API dùng xong. Kết quả callback có thể xuất hiện trên thread khác; nếu cần cập nhật state của Netty Channel, đưa kết quả về đúng executor.

### 8.2. Nếu không muốn copy thì phải giữ reference đúng

Có thể `retain()` hoặc tạo `retainedDuplicate()` cho `ByteBuf`, lấy NIO views từ buffer được giữ và chỉ `release()` **sau completion cuối cùng**, miễn là:

- API bên ngoài cho phép truyền direct/heap ByteBuffer view như mong muốn.
- Vùng nhớ không bị producer/consumer khác sửa đồng thời.
- Không có đường callback error, timeout hoặc cancellation nào quên `release()`.
- Một task bị hủy nhưng callback hoàn thành sau đó vẫn có chính sách ownership đúng.
- Không giải phóng vùng nhớ ngay khi caller “không cần kết quả”, nếu I/O có thể **vẫn đang đọc buffer**.

**Hủy Future không chứng minh underlying asynchronous I/O đã ngừng chạm vào memory.** Trước khi release retained buffer, cần dựa vào hợp đồng completion/cancellation thực tế của API ngoài, không suy đoán.

## 9. Giao tiếp với SocketChannel, SSLEngine và thư viện ngoài

### 9.1. SocketChannel Java NIO

Java `SocketChannel.write(ByteBuffer)` hoặc `GatheringByteChannel.write(ByteBuffer[])` làm `position` của các NIO buffer tiến lên theo **số byte thực tế đã ghi**. Với non-blocking socket, một lần write có thể ghi **ít hơn yêu cầu**, kể cả ghi **0 byte**. Bạn phải chờ readiness/thời điểm có thể ghi lại; **không** lặp vô hạn trong EventLoop khi `write` trả 0.

Trong Netty application, **không** tự truy cập/chèn một `SocketChannel` JDK vào đường ghi của Netty `Channel` đã đăng ký rồi cạnh tranh với cơ chế flush/selector của Netty. Cách đúng là `ctx.write()/writeAndFlush()` qua ChannelPipeline; chỉ tích hợp Java SocketChannel khi bạn **thực sự sở hữu** socket/selector đó trong một thành phần riêng.

### 9.2. SSLEngine và TLS

`javax.net.ssl.SSLEngine` nhận các NIO buffers cho quá trình `wrap/unwrap`, nhưng nó mang theo **trạng thái handshake, delegated tasks, overflow/underflow và quy tắc close_notify**. Không nên tự gọi `SSLEngine.unwrap` trên `ByteBuf.nioBuffer()` rồi bỏ qua `SslHandler` đã nằm trong pipeline.

Nếu dùng Netty, thông thường hãy đặt `SslHandler` đúng vị trí trong child pipeline để Netty điều phối TLS. Chỉ trực tiếp tích hợp SSLEngine nếu xây dựng transport adapter độc lập và đã xử lý trọn vẹn trạng thái non-blocking TLS, buffer sizing, delegated tasks và lỗi bảo mật.

**Một ByteBuffer hợp lệ không phải bằng chứng TLS message hợp lệ.** Transport framing và application protocol phải được decode qua các lớp đúng thứ tự.

### 9.3. MessageDigest, compression và native libraries

Với API đồng bộ không blocking và tác vụ nhỏ như `MessageDigest.update(ByteBuffer)`, có thể dùng NIO view trực tiếp **trong thời gian ByteBuf còn sống**. Với payload lớn và hashing/compression CPU-intensive, đo chi phí trước khi đặt trong EventLoop; có thể cần offload.

Nếu API native/FFI giữ địa chỉ direct memory qua callback, rủi ro lifetime còn cao hơn: **một vùng pooled Netty có thể được recycle ngay sau release**. Tránh lấy địa chỉ bộ nhớ thô hoặc bọc view cho thư viện giữ pointer khi chưa có hợp đồng memory ownership và completion cụ thể.

## 10. Direct, heap, pooled và byte order: ảnh hưởng gì tới interop?

| Đặc tính | Ý nghĩa với API ngoài Netty | Rủi ro |
| --- | --- | --- |
| Heap `ByteBuf` | Dữ liệu có thể ở Java heap, đôi khi expose backing array | Không phải mọi heap wrapper cho phép `array()`; đừng giả định offset 0 |
| Direct `ByteBuf` | Giảm một số copy trên đường I/O, được NIO/native APIs hỗ trợ | `hasArray()` thường false; release/reuse có thể làm view không an toàn |
| Pooled `ByteBuf` | Allocator tái sử dụng vùng nhớ giảm allocation | View giữ lại sau release có thể nhìn thấy dữ liệu của allocation khác |
| `CompositeByteBuf` | Ghép các vùng byte logic không cần copy lúc tạo | Single-buffer conversion có thể copy; phù hợp `nioBuffers()` |
| Read-only buffer | Phù hợp tiêu thụ không sửa dữ liệu | API yêu cầu ghi vào view có thể lỗi |
| Byte order khác nhau | Ảnh hưởng đọc/ghi multi-byte integer/float | Diễn giải sai binary protocol |
| Slice/duplicate | View khác chỉ số trên cùng backing memory | Không tự cấp reference độc lập; có thể chia sẻ dữ liệu |
| Copy | Tạo snapshot tách dữ liệu khỏi nguồn | Tốn CPU/memory, cần giới hạn số byte |

### 10.1. Khi API yêu cầu backing array

Không dùng cách sau một cách mù quáng:

```java
// Không an toàn cho mọi ByteBuf:
byte[] bytes = buffer.array();
```

Nếu buffer có backing array, `arrayOffset()` và `readerIndex()` còn ảnh hưởng offset thực. Với direct buffer hoặc wrapper không expose array, phải copy:

```java
byte[] bytes = new byte[buffer.readableBytes()];
buffer.getBytes(buffer.readerIndex(), bytes);
```

Tương tự với NIO `ByteBuffer`: kiểm tra `hasArray()` trước `array()`, và tính offset đúng theo `arrayOffset() + position()` nếu API cần một vùng mảng. Trong code public API, copy đôi khi an toàn và dễ kiểm chứng hơn tối ưu zero-copy quá sớm.

### 10.2. ByteOrder không tự dịch khi bọc view

Một protocol truyền `0x01 0x02 0x03 0x04` dưới dạng một số nguyên cần thống nhất little-endian hay big-endian. Netty có `getIntLE()`/`readIntLE()` và các API big-endian; NIO có `ByteBuffer.order(ByteOrder.LITTLE_ENDIAN)`. **Wrapping không thay đổi thứ tự byte trên wire**. Đảm bảo cả hai phía dùng cùng contract, và không nhầm ByteBuffer `order()` với thứ tự của trường do codec khác đã giải mã.

## 11. Thread safety và lifetime qua ranh giới executor

Một `ByteBuf` thường được xử lý tuần tự trên EventLoop của `Channel`, nhưng điều đó **không** làm object tự thread-safe khi được chuyển sang business pool. Khi một view chia sẻ backing memory được gửi sang thread khác, hãy trả lời:

- Có thread nào tiếp tục ghi vào vùng dữ liệu gốc không?
- Handler inbound có auto-release buffer sau callback không?
- Ai giữ reference bổ sung nếu cần? Ai release và khi nào?
- Một task có thể bị từ chối, bị cancel trước khi chạy hoặc hoàn tất sau `channelInactive` không?
- Có giới hạn số job và tổng số byte được giữ trong queue không?
- Kết quả có cần trả về EventLoop trước khi sửa state phiên hoặc viết outbound không?

Một số phương án:

| Phương án | Ưu điểm | Nhược điểm/điều kiện |
| --- | --- | --- |
| Đọc/biến đổi nhỏ ngay trên EventLoop | Không cần chuyển executor; lifetime đơn giản | Chỉ dành cho việc ngắn, không blocking |
| Snapshot `byte[]` hoặc immutable DTO | Không lệ thuộc ByteBuf ref-count nguồn | Copy và memory overhead, cần quota |
| `ByteBuf.copy()` rồi offload | Snapshot độc lập nhưng vẫn dùng API Netty | Bắt buộc release bản copy trên mọi đường |
| `retainedDuplicate()` rồi offload | Có thể tránh copy | Chia sẻ vùng nhớ; cần thread-safety và release trên completion/cancel/reject |
| Streaming/chunking | Giảm peak memory; hợp file/upload lớn | Cần backpressure, framing, trạng thái và error handling đầy đủ |

**Không biến `CompletableFuture`, `Promise` hoặc `ScheduledFuture.cancel(false)` thành chính sách sở hữu bộ nhớ.** Future báo trạng thái completion; nếu underlying I/O vẫn đọc buffer, phải giữ buffer đúng cho đến khi consumer thực sự kết thúc theo API contract.

## 12. Backpressure khi chuyển dữ liệu qua API ngoài

Một TCP client có thể gửi nhanh hơn khả năng disk ghi hoặc thư viện nén dữ liệu. Nếu handler liên tục gọi `ByteBuf.copy()` rồi đẩy vào executor có hàng đợi vô hạn, **không chặn EventLoop** chưa đủ: direct/heap memory và queue vẫn có thể tăng không giới hạn.

Nên dùng:

1. **Giới hạn frame/payload:** `LengthFieldBasedFrameDecoder`, `LineBasedFrameDecoder` hoặc decoder riêng có max size.
2. **Bounded executor và bounded queue:** từ chối sớm khi không có capacity.
3. **Giới hạn inflight theo Channel/tenant:** số task, tổng byte snapshot, tổng request đang chờ.
4. **Điều tiết inbound:** tạm dừng `autoRead` có kiểm soát khi quota đầy, bật lại khi downstream có capacity.
5. **Điều tiết outbound:** `channel.isWritable()`, `channelWritabilityChanged()` và write-buffer watermarks khi phản hồi cho peer chậm.
6. **Deadline/cancellation có cleanup:** yêu cầu hủy và tác vụ hoàn tất là hai trạng thái khác nhau; không release buffer đang được API ngoài sử dụng.
7. **Metrics:** bytes queued, task queue age, offload time, event-loop lag, direct memory, leak detection và p95/p99 latency.

```mermaid
flowchart TB
    NET["TCP inbound ByteBuf"] --> CODEC["Frame decoder + size limit"]
    CODEC --> GATE{"Quota/inflight còn chỗ?"}
    GATE -->|Không| PAUSE["Pause autoRead / reject có kiểm soát"]
    GATE -->|Có| SNAP["Snapshot hoặc retain đúng ownership"]
    SNAP --> POOL["Bounded external API executor"]
    POOL --> RES["Result / error / cancel"]
    RES --> LOOP["Quay về EventLoop để cập nhật session"]
    LOOP --> OUT{"Outbound writable?"}
    OUT -->|Có| WRITE["writeAndFlush response"]
    OUT -->|Không| WAIT["Điều tiết producer, giới hạn queue"]
    PAUSE --> GATE
    WAIT --> OUT
```

Sơ đồ minh họa ý tưởng, không phải vòng lặp polling thực thi. Trong code thật, việc resume inbound/outbound được kích hoạt bằng tín hiệu capacity, completion callback và `channelWritabilityChanged`; **không dùng vòng `while(!isWritable()) Thread.sleep(...)` trên EventLoop**.

## 13. Những lỗi phổ biến khi chuyển đổi

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `nioBuffer()` rồi nghĩ NIO `position` cập nhật `readerIndex` | Đọc lại hoặc bỏ sót dữ liệu | Ghi nhận số byte thật và cập nhật Netty index có chủ đích |
| Lấy `nioBuffer()` của composite rồi mặc định zero-copy | Copy ngầm, tăng allocation/latency | Dùng `nioBuffers()` khi API hỗ trợ scatter/gather |
| Release ByteBuf trước khi async NIO callback chạy | View còn dùng vùng nhớ đã thu hồi | Snapshot độc lập hoặc giữ ref đến completion |
| `retain()` nhưng không `release()` khi task bị cancel trước khi chạy | Leak direct memory | Ownership state/cleanup riêng cho cancel/reject |
| Gọi `ByteBuffer.array()` trên direct buffer | Exception | Kiểm tra `hasArray()` hoặc copy |
| Quên `arrayOffset()` và `position()` | Đọc nhầm dữ liệu | Tính offset thực và bounds đúng |
| Gọi `flip()` sai thời điểm | `remaining()==0` hoặc đọc dữ liệu cũ | Phân biệt ByteBuffer vừa được ghi với view đang đọc |
| Gọi `FileChannel.write` trong `channelRead` | Chặn EventLoop, tăng tail latency | Bounded file executor |
| Giả định một NIO `write` ghi hết buffer | Truncated file/message | Lặp theo `hasRemaining` và xử lý partial writes |
| Copy payload vô hạn từ frame size do client khai | OutOfMemoryError | Validate max length trước allocation |
| Ghi vào shared view từ thread khác | Race/corruption | Snapshot hoặc thread confinement |
| Bọc `ByteBuffer` từ ByteBuf khác rồi tin wrapper quản lý lifetime gốc | Use-after-release | Dùng copy hoặc hợp đồng retain của nguồn |
| Dùng `setAutoRead(false)` rồi quên bật lại | Kết nối treo | Theo dõi quota và có cơ chế resume |
| Tự đụng `SocketChannel` JDK dưới một Netty Channel | Cạnh tranh với EventLoop/selector | Gửi qua Netty pipeline |
| Gọi outbound `writeAndFlush` rồi tự release cùng ByteBuf | Double-release/use-after-release | Hiểu rõ quyền sở hữu sau khi chuyển cho pipeline |

## 14. Kiểm thử bằng EmbeddedChannel và test tương tác ngoài Netty

`EmbeddedChannel` hữu ích để kiểm tra decode/encode và ownership của handler trong môi trường không có socket thật. Nhưng một số lỗi lifetime liên quan NIO thực hiện bất đồng bộ trên thread khác chỉ có thể kiểm thử bằng **integration/concurrency tests** và API ngoài thực tế.

### 14.1. Test các chỉ số và position

Với ví dụ `ByteBufNioInteropDemo`, hãy assert:

- `nioBuffer(...)` đọc đúng vùng `[readerIndex, writerIndex)`.
- `MessageDigest.update(nio.duplicate())` không thay `ByteBuf.readerIndex`.
- `writeBytes(ByteBuffer)` làm Netty `writerIndex` tăng và JDK `ByteBuffer.position` tiến đúng số byte.
- `readBytes(ByteBuffer)` làm `readerIndex` tiến và ByteBuffer đích cần `flip()` để đọc.
- `ByteBuf.copy()` tạo dữ liệu độc lập, còn view/duplicate có thể chia sẻ nội dung.

### 14.2. Test composite

Tạo `CompositeByteBuf` có hai thành phần rồi kiểm tra:

- Logic dữ liệu sau ghép vẫn là `abcdef`.
- `nioBuffers()` có thể biểu diễn các phần bằng nhiều ByteBuffers.
- Những thao tác relative read trên từng ByteBuffer không tự thay đổi chỉ số Netty.
- Khi release composite, không release thêm các component đã chuyển ownership.

**Đừng viết assertion cứng rằng mỗi bản Netty luôn có đúng hai NIO buffers** trong mọi cấu hình wrapper/composition; test nên tập trung vào byte sequence, ownership và behavior cần thiết.

### 14.3. Mẫu test EmbeddedChannel về handler chuyển sang API ngoài

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;

// Ví dụ ý tưởng: SnapshotHandler là handler do ứng dụng định nghĩa,
// có nhiệm vụ copy dữ liệu trong channelRead0 và chuyển sang service.
EmbeddedChannel channel = new EmbeddedChannel(
    new SnapshotHandler()
);

try {
    ByteBuf input = Unpooled.copiedBuffer(
        "payload", StandardCharsets.UTF_8);

    channel.writeInbound(input);
    channel.runPendingTasks();

    // Assert service nhận đúng byte[] độc lập; không giữ inbound ByteBuf
    // sau khi SimpleChannelInboundHandler đã auto-release.
} finally {
    channel.finishAndReleaseAll();
}
```

Đây là **khung minh họa**, chưa phải bài test chạy độc lập vì cần định nghĩa `SnapshotHandler` và service test double. Nếu handler không forward inbound, `writeInbound(...)` có thể không trả message outbound/inbound để đọc ở test; kết quả cần assert qua fake service hoặc biến quan sát được.

### 14.4. Test cancellation và FileChannel

Thiết kế test với executor kiểm soát được lúc task bắt đầu và lúc task hoàn tất; kiểm tra các đường:

| Tình huống | Bằng chứng cần có |
| --- | --- |
| Task ghi file thành công | File chứa đúng bytes; buffer đã release; Channel nhận response khi active |
| Executor từ chối trước khi task nhận | Snapshot/referenced buffer được release ngay |
| Channel đóng trong lúc file task đang chạy | Không dùng Channel cũ để trả kết quả; trạng thái yêu cầu được dọn |
| Task bị cancel trước khi chạy | Bản copy/retain được cleanup dù Runnable chưa chạy |
| Write file thất bại một phần | Lỗi được truyền về đúng context; không báo success |
| AsyncFileChannel callback trễ | Snapshot/retained buffer vẫn hợp lệ tới completion thực tế |
| Peer gửi frame vượt quota | Không snapshot quá giới hạn, không OOM |

Dùng `ByteBuf.refCnt()` để chẩn đoán vòng đời trong test và bật leak detector ở mức phù hợp khi cần. Không dựa vào việc GC chạy hay không để chứng minh reference-count đúng. Test socket/transport thực tế cần chạy riêng nếu muốn kiểm chứng TCP framing, backpressure và các điều kiện OS.

## 15. Bài tập thực hành

**Bài 1 — Bộ chỉ số.** Tạo ByteBuf chứa chuỗi `hello world`, gọi `skipBytes(6)` rồi `nioBuffer()`. Xác định byte đầu tiên NIO API nhận được, `remaining` và hai chỉ số Netty trước/sau khi API làm NIO `position` tăng.

**Bài 2 — Hash bằng MessageDigest.** Viết hàm tạo SHA-256 từ vùng readable của ByteBuf mà không thay `readerIndex`. So sánh trực tiếp NIO view với cách copy sang byte[]; phân tích chi phí và giới hạn lifetime.

**Bài 3 — Composite.** Ghép ba ByteBuf thành một `CompositeByteBuf`; gọi `nioBuffers()` và truyền từng phần cho một consumer. So sánh với `nioBuffer()` về số buffer, copy và chi phí bộ nhớ.

**Bài 4 — Wrapping/copying.** Tạo `ByteBuffer` rồi sinh hai ByteBuf: một wrapped, một copied. Sửa backing array của nguồn (trong điều kiện test kiểm soát), quan sát sự khác nhau và giải thích vì sao shared view không phù hợp khi ownership nguồn không rõ.

**Bài 5 — Direct memory.** Cấp một direct ByteBuf bằng allocator; thử `hasArray()`, `array()` và chuyển sang NIO view. Viết phiên bản API adapter hoạt động với cả heap/direct mà không dựa vào backing array.

**Bài 6 — FileChannel.** Viết file từ payload đã decode đầy đủ trong bounded worker pool, xử lý partial writes và giải phóng ByteBuf khi thành công/thất bại. Đo event-loop lag để so sánh với phiên bản cố ý ghi file blocking trên EventLoop **chỉ trong môi trường thử nghiệm**.

**Bài 7 — Async lifetime.** Truyền một ByteBuffer tới một API mock giữ lại và chỉ đọc sau callback. Cho ByteBuf gốc bị release trước lúc API mock đọc để tái hiện nguy cơ, rồi sửa bằng snapshot hoặc retained reference có cleanup.

**Bài 8 — Cancellation.** Hủy task **trước khi nó bắt đầu**, sau khi đã giữ thêm `ByteBuf` reference. Vì sao `finally` trong Runnable không chạy? Thiết kế owner bảo đảm release đúng một lần.

**Bài 9 — Binary protocol.** Dùng `ByteBuf.readIntLE()` và `ByteBuffer.order(LITTLE_ENDIAN).getInt()` để kiểm tra diễn giải số nguyên. Thêm test với big-endian và frame length không hợp lệ.

**Bài 10 — Backpressure.** Cho client gửi payload nhanh hơn tốc độ ghi file. Thêm quota tổng byte snapshot/inflight, điều kiện pause/resume `autoRead` và reject policy. Đo heap/direct memory, số pending tasks và thời gian chờ.

### Câu hỏi tự kiểm tra

1. `readerIndex` và `writerIndex` của ByteBuf khác `position`/`limit` của ByteBuffer thế nào?
2. `ByteBuf.nioBuffer()` có luôn trả view zero-copy không?
3. Khi nào nên dùng `nioBuffers()` thay vì `nioBuffer()`?
4. Gọi `MessageDigest.update(ByteBuffer)` có tự tiêu thụ `ByteBuf.readerIndex()` không?
5. Tại sao không gọi `ByteBuffer.array()` trên mọi direct buffer?
6. `Unpooled.wrappedBuffer(ByteBuffer)` có bảo đảm ownership độc lập khỏi buffer nguồn không?
7. Nếu handler inbound auto-release ByteBuf, có thể giữ NIO view để async writer dùng sau callback không?
8. `FileChannel.write(ByteBuffer)` có thể blocking không, dù tên thuộc NIO?
9. Vì sao một lần gọi `FileChannel.write` không đồng nghĩa toàn bộ bytes đã ghi?
10. Ai phải `release()` một ByteBuf được giữ thêm khi task bị cancel trước khi chạy?
11. Tại sao không được tự sử dụng JDK `SocketChannel.write` trên kết nối đang do Netty quản lý?
12. `isWritable()` giải quyết gì và không giải quyết gì khi upstream tạo dữ liệu nhanh hơn file writer?
13. Vì sao cần kiểm tra request status/Channel lifecycle khi completion ngoài EventLoop tới muộn?
14. Một `ByteBuffer` view của pooled ByteBuf có thể an toàn sau `ByteBuf.release()` không?

**Kết luận:** `ByteBuf` và `ByteBuffer` có thể trao đổi dữ liệu qua các API NIO của Netty, nhưng **chuyển đổi kiểu không chuyển đổi trách nhiệm sở hữu**. Cần phân biệt view với copy, giữ đúng `readerIndex/writerIndex` và `position/limit`, chọn `nioBuffers()` khi làm việc với composite, xử lý partial I/O và không để vùng nhớ pooled bị sử dụng sau release. Đặc biệt, một API bên ngoài có thể **blocking** hoặc **giữ dữ liệu bất đồng bộ**; hãy offload đúng chỗ, đặt quota/backpressure và gắn cleanup vào **completion thật** của consumer.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [Netty 4.1 API — CompositeByteBuf](https://netty.io/4.1/api/io/netty/buffer/CompositeByteBuf.html)
- [Netty 4.1 API — Unpooled](https://netty.io/4.1/api/io/netty/buffer/Unpooled.html)
- [Netty 4.1 API — ByteBufAllocator](https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — ByteBuffer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java SE 21 — FileChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/FileChannel.html)
- [Java SE 21 — AsynchronousFileChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html)
- [Java SE 21 — MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)
