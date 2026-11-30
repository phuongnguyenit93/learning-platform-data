# CompositeByteBuf và ghép dữ liệu từ nhiều vùng nhớ

## 1. Bài toán: một thông điệp nằm ở nhiều vùng nhớ

Trong ứng dụng Netty, dữ liệu của một thông điệp không nhất thiết nằm trong một vùng nhớ liên tục. Một TCP response có thể gồm **header 4 byte**, **phần metadata** và **payload** đã có sẵn trong những `ByteBuf` khác nhau. Nếu cứ tạo một buffer lớn rồi `writeBytes()` từng phần vào đó, ứng dụng phải sao chép lại nội dung, tăng chi phí CPU và băng thông bộ nhớ.

`CompositeByteBuf` giải quyết bài toán bằng cách **biểu diễn nhiều vùng nhớ như một ByteBuf logic duy nhất**. Các thành phần ban đầu không nhất thiết bị sao chép khi được ghép; một thao tác đọc qua `CompositeByteBuf` có thể vượt qua ranh giới nhiều buffer.

~~~text
Ba vùng nhớ vật lý (các component ByteBuf)

  Vùng 1 / heap          Vùng 2 / direct        Vùng 3 / heap
  +---------------+      +----------------+      +-------------+
  | HEADER: 4 B   |      | BODY: 1000 B   |      | CRC: 4 B    |
  +---------------+      +----------------+      +-------------+
          |                       |                     |
          +-----------------------+---------------------+
                                  |
                                  v
                         CompositeByteBuf
                 +----------------------------------+
  Logical index: | 0 ... 3 | 4 ... 1003 | 1004...1007 |
                 +----------------------------------+
                       Một ByteBuf nhìn từ caller
                    (không nhất thiết contiguous)
~~~

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, kỹ thuật này hữu ích khi xây server/client TCP/UDP bất đồng bộ với `EventLoop`, `ChannelPipeline`, codec và `ByteBuf`. Nó cũng làm lộ một điểm rất quan trọng: **ghép logic không xóa trách nhiệm reference counting**. Ai sở hữu từng component trước và sau khi ghép quyết định liệu chương trình có an toàn hay bị leak, double release hoặc use-after-release.

**Mục tiêu bài học:**

- Nắm cách CompositeByteBuf ánh xạ nhiều thành phần vào các chỉ số logic.
- Sử dụng `addComponent(s)` và phân biệt ghép không copy với `writeBytes()`.
- Quản lý quyền sở hữu các component và derived buffer.
- Biết khi nào nên `consolidate()`, `discardReadComponents()` hoặc chọn cách khác.
- Xây frame TCP có length prefix và kiểm thử bằng `EmbeddedChannel`.
- Hiểu ranh giới “zero-copy ở mức ghép ByteBuf” với việc truyền qua mạng thực tế.

## 2. ByteBuf nền tảng: indices, capacity và readable bytes

Trước khi ghép, cần nhớ mỗi `ByteBuf` có các khái niệm riêng:

~~~text
0            readerIndex       writerIndex          capacity
|-----------------|-----------------|------------------|
  đã đọc / bỏ qua    readable bytes     còn chỗ có thể ghi

readableBytes() = writerIndex - readerIndex
~~~

- `capacity()` là không gian byte mà buffer biểu diễn/có thể chứa; **không** đồng nghĩa số byte hợp lệ cần gửi.
- `readerIndex()` và `writerIndex()` xác định cửa sổ byte có thể đọc.
- `readableBytes()` là số byte thực sự thuộc dữ liệu chưa đọc.
- `getByte(index)`/`getInt(index)` không thay đổi reader index; `readByte()`/`readInt()` thay đổi nó.
- `ByteBuf` có thể được cấp phát ở heap, direct memory, pooled hoặc unpooled tùy allocator và cách tạo.

Một `CompositeByteBuf` cũng có `readerIndex`, `writerIndex`, `capacity` **ở mức logic**, cho phép decoder/handler dùng API đọc thông thường mà không tự tính offset của từng component.

### Ghép phần nào của các component?

Khi dùng các API thêm component, cần chú ý **vùng dữ liệu còn đọc được** trong `ByteBuf` đầu vào. Nếu một component đã có `readerIndex > 0`, đừng giả định tất cả byte từ offset 0 của buffer gốc đều thuộc payload cần gửi.

Ví dụ:

~~~java
ByteBuf source = Unpooled.copiedBuffer("XXDATA", StandardCharsets.US_ASCII);
source.skipBytes(2);

// Phần có thể đọc tại thời điểm này là "DATA", không phải "XXDATA".
System.out.println(source.readableBytes());  // 4
~~~

Trong những API xử lý offset phức tạp, nên dùng `retainedSlice(readerIndex, readableBytes)` hoặc sao chép rõ ràng vùng cần dùng thay vì dựa vào chỉ số ẩn.

## 3. CompositeByteBuf là gì và không phải là gì?

`CompositeByteBuf` là một subtype của `ByteBuf` trong Netty, chứa một **danh sách thành phần** nội bộ. Caller đọc/ghi thông qua các chỉ số logic; Netty tìm component chứa byte tương ứng.

| Khái niệm | CompositeByteBuf | ByteBuf thông thường chứa vùng liên tục |
| --- | --- | --- |
| Mô hình bộ nhớ | Nhiều component riêng biệt | Thường một vùng nền liên tục |
| Đọc qua ranh giới | Có, qua API ByteBuf | Không có ranh giới component |
| Ghép header + body có sẵn | Thường không cần copy payload | Thường phải `writeBytes()`/copy |
| Số đoạn NIO | Có thể nhiều `ByteBuffer` | Thường ít hơn, tùy triển khai |
| `array()` | Không nên giả định có mảng liên tục | Chỉ dùng nếu `hasArray() == true` |
| Quản lý reference | Composite chịu trách nhiệm cho component nó sở hữu | Buffer đơn có vòng đời của chính nó |
| Chi phí truy cập ngẫu nhiên | Có thể thêm bước tìm component | Thường đơn giản hơn |
| Số allocation metadata | Có cấu trúc component đi kèm | Không có danh sách component |

Đừng đồng nhất ba cụm từ:

1. **Ghép logic không copy:** việc đưa các component vào composite thường không sao chép byte payload.
2. **Scatter/gather I/O:** một transport có thể lấy nhiều `ByteBuffer` để thực hiện một thao tác gửi/nhận phù hợp.
3. **Zero-copy mạng end-to-end:** không bảo đảm toàn bộ đường đi từ ứng dụng, mã hóa TLS, JVM, kernel tới thiết bị mạng đều không copy. `CompositeByteBuf` **không** hứa điều đó.

Khi dùng TLS hoặc codec cần vùng contiguous, có thể vẫn có bước gom/copy/encrypt. Vì thế hiệu quả thực tế phải được đo, không chỉ dựa vào chữ “zero-copy”.

## 4. Tạo CompositeByteBuf và ghép component

Có thể tạo composite qua allocator hoặc tiện ích `Unpooled`:

~~~java
ByteBufAllocator allocator = channel.alloc();

CompositeByteBuf composite = allocator.compositeBuffer();
// Hoặc đặt giới hạn component mong muốn:
CompositeByteBuf bounded = allocator.compositeBuffer(16);

// Không phụ thuộc Channel trong ví dụ đơn giản:
CompositeByteBuf unpooled = Unpooled.compositeBuffer();
~~~

Đây là những đoạn minh họa cách tạo; mỗi buffer được tạo mà chưa chuyển ownership cho nơi khác phải được `release()` khi dùng xong.

### Ghép hai ByteBuf không copy payload

~~~java
ByteBuf left =
    Unpooled.copiedBuffer("Hello ", StandardCharsets.UTF_8);
ByteBuf right =
    Unpooled.copiedBuffer("Netty", StandardCharsets.UTF_8);

CompositeByteBuf combined = Unpooled.compositeBuffer(2);

// true: tăng writerIndex của composite theo phần byte được thêm.
combined.addComponents(true, left, right);

// Từ lúc addComponents thành công, combined sở hữu các component.
// KHÔNG release left/right lần nữa theo biến tham chiếu gốc.
try {
    System.out.println(combined.readableBytes()); // 11
    System.out.println(combined.toString(StandardCharsets.UTF_8));
    // "Hello Netty"

    System.out.println(combined.numComponents()); // Thường là 2
    System.out.println((char) combined.getByte(6)); // 'N'
} finally {
    combined.release(); // Giải phóng composite và các component do nó giữ.
}
~~~

Chú ý rằng `Unpooled.copiedBuffer(...)` **đã copy từ String sang buffer khi tạo component**. Điều tránh được ở đây là **copy lần nữa khi nối các component**.

### Vai trò của cờ increaseWriterIndex

Một lỗi dễ gặp là dùng overload không tăng `writerIndex`:

~~~java
CompositeByteBuf c = Unpooled.compositeBuffer(2);
c.addComponent(false, first);
// c.capacity() có thể tăng nhưng c.readableBytes() vẫn bằng 0.
~~~

Nếu bạn định gửi/đọc ngay toàn bộ dữ liệu mới ghép, dùng `addComponent(true, ...)` hoặc `addComponents(true, ...)`. Tạo vùng nhớ logic và **đánh dấu byte đã viết** là hai thao tác khác nhau. Không tự tăng writer index tùy tiện nếu các byte trong vùng đó chưa hợp lệ.

Các API liên quan thường gặp:

| API | Mục đích |
| --- | --- |
| `addComponent(true, buf)` | Thêm một thành phần và tính byte vào writer index |
| `addComponents(true, a, b, ...)` | Thêm nhiều thành phần theo thứ tự |
| `numComponents()` | Số component đang được quản lý |
| `maxNumComponents()` | Giới hạn số component được cấu hình |
| `component(index)` | Truy cập component cụ thể; cần cẩn thận với ownership và index |
| `consolidate()` | Gom/copy các component thành vùng biểu diễn ít component hơn |
| `discardReadComponents()` | Bỏ các component đã đọc hết để giảm bộ nhớ giữ lại |
| `nioBufferCount()` / `nioBuffers()` | Quan sát các đoạn NIO tương ứng vùng dữ liệu đọc được |

**Không gọi `component(index).release()` chỉ vì vừa lấy component ra để xem.** Composite đang sở hữu reference của nó; release thủ công khi chưa chuyển ownership có thể phá trạng thái của composite.

## 5. Mô hình ownership: chuyển cho composite, không phải nhân bản

Khi thêm một `ByteBuf` vào composite theo API thành phần, hãy xem đây là **chuyển quyền sở hữu component cho composite**. Không cho rằng add tự giữ một bản copy độc lập hoặc tự thêm refcount để cả hai phía đều sở hữu.

~~~text
Trước add:
  Caller sở hữu header [refCnt=1]
  Caller sở hữu body   [refCnt=1]

Sau addComponents(true, header, body) thành công:
  Composite sở hữu header
  Composite sở hữu body
  Caller không còn quyền giải phóng độc lập hai component này

Sau composite.release() khi refcount composite về 0:
  Composite giải phóng các component mình sở hữu
~~~

Các biến `header` và `body` vẫn tồn tại trong Java sau khi add, nhưng **tham chiếu Java không phải bằng chứng ownership**. Không truy cập/chỉnh sửa chúng sau khi composite đã được chuyển tiếp qua pipeline, đặc biệt khi Netty có thể release nó ở thread khác.

### Lỗi double release

~~~java
ByteBuf header = Unpooled.buffer(4).writeInt(3);
ByteBuf body = Unpooled.copiedBuffer("abc", StandardCharsets.US_ASCII);

CompositeByteBuf frame = Unpooled.compositeBuffer(2);
frame.addComponents(true, header, body);

// SAI: composite đã sở hữu header và body.
header.release();
body.release();

// frame vẫn có vẻ là ByteBuf nhưng component có thể đã bị giải phóng.
frame.release();
~~~

Lỗi này có thể tạo `IllegalReferenceCountException` hoặc lỗi dữ liệu khi đọc/ghi qua composite.

### Khi cần giữ một component để sử dụng độc lập

Nếu vẫn cần dữ liệu của một component **sau khi chuyển quyền sở hữu cho composite**, cần tạo reference riêng theo hợp đồng:

~~~java
ByteBuf payload = Unpooled.copiedBuffer(
    "shared-by-design", StandardCharsets.UTF_8);

// Tạo một view được retain để composite sở hữu riêng.
ByteBuf viewForComposite =
    payload.retainedSlice(payload.readerIndex(), payload.readableBytes());

CompositeByteBuf composite = Unpooled.compositeBuffer(1);
composite.addComponent(true, viewForComposite);

try {
    // Caller vẫn sở hữu payload gốc.
    // Composite sở hữu viewForComposite được retain.
    System.out.println(composite.readableBytes());
} finally {
    composite.release(); // Giải phóng reference/view của composite.
    payload.release();   // Caller giải phóng reference của mình.
}
~~~

`retainedSlice()` thường không copy dữ liệu; hai view có thể chia sẻ bộ nhớ và reference count liên quan. **Không ghi đồng thời** vào cùng vùng nội dung từ nhiều thread hoặc chỉnh sửa nội dung sau khi đã quyết định message phải bất biến.

Khi cần độc lập hoàn toàn cả vòng đời lẫn nội dung, dùng `copy()` thay cho retained view và chấp nhận chi phí sao chép.

## 6. Ví dụ wire protocol: ghép header độ dài với payload

Giả sử TCP protocol quy định:

~~~text
Frame:
+-----------------------+--------------------------+
| 4 byte payload length | payload UTF-8            |
| big-endian, unsigned? | đúng số byte được khai báo|
+-----------------------+--------------------------+

Ví dụ payload "PING":
00 00 00 04 | 50 49 4E 47
~~~

Ở đây độ dài được biểu diễn bằng **32-bit signed integer không âm** theo chuẩn big-endian mặc định của ByteBuf; không cho payload âm hoặc vượt giới hạn cho phép. Byte order ở sender và decoder phải thống nhất.

### Build frame bằng CompositeByteBuf

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.charset.StandardCharsets;

public final class CompositeFrameDemo {
    public static void main(String[] args) {
        ByteBuf payload =
            Unpooled.copiedBuffer("PING", StandardCharsets.UTF_8);

        if (payload.readableBytes() > 1024) {
            payload.release();
            throw new IllegalArgumentException("Payload too large");
        }

        ByteBuf header = Unpooled.buffer(4);
        header.writeInt(payload.readableBytes());

        CompositeByteBuf frame = Unpooled.compositeBuffer(2);
        frame.addComponents(true, header, payload);

        // Từ đây frame sở hữu cả header và payload.
        try {
            if (frame.readableBytes() != 8) {
                throw new AssertionError("Wrong frame length");
            }
            if (frame.getInt(frame.readerIndex()) != 4) {
                throw new AssertionError("Wrong payload length");
            }
            if (!"PING".equals(
                    frame.toString(4, 4, StandardCharsets.UTF_8))) {
                throw new AssertionError("Wrong payload");
            }

            System.out.println("PASS: composite length-prefixed frame");
        } finally {
            frame.release(); // Không release header/payload một lần nữa.
        }
    }
}
~~~

Đây là chương trình Java chạy với các thư viện Netty 4.x. Dòng `addComponents(true, ...)` là điểm **chuyển quyền sở hữu**; ví dụ giả định thao tác tạo/thêm thành phần thành công. Trong code sản xuất, nếu việc cấp phát/ghép buffer thất bại giữa chừng, phải xử lý exception sao cho **mỗi reference được giải phóng đúng một lần**, phân biệt component đã bàn giao và component chưa bàn giao.

### Vì sao đọc được int qua ranh giới component?

Trong ví dụ trên, header bốn byte nằm gọn trong component đầu. Nhưng các API `getInt()` và `readInt()` của `CompositeByteBuf` vẫn có thể xử lý byte qua ranh giới giữa nhiều component. Caller không cần cắt riêng từng thành phần khi truy cập logic.

Điều này không đồng nghĩa mọi thao tác đều có cùng chi phí với một vùng nhớ liên tục: đọc một primitive chạy qua nhiều component thường đòi hỏi thêm phép truy cập nội bộ.

## 7. Các thao tác read, slice, duplicate và copy

Với composite, có thể dùng phần lớn API quen thuộc của `ByteBuf`:

~~~java
int first = composite.getUnsignedByte(0);  // Không đổi readerIndex.
int length = composite.readInt();           // Tiêu thụ 4 byte.
int rest = composite.readableBytes();        // Số byte còn đọc được.
ByteBuf copied = composite.copy();          // Tạo bản sao độc lập.
~~~

**Lưu ý ownership:** `copied` là buffer mới do caller sở hữu và cần `release()` khi không còn dùng. Các view khác nhau có semantics reference counting riêng; cần phân biệt `slice()` với `retainedSlice()`:

| API | Ý nghĩa | Khi nào chọn |
| --- | --- | --- |
| `slice(index, length)` | View chia sẻ nội dung, thường không tăng refcount | Chỉ dùng khi bảo đảm buffer gốc còn sống |
| `retainedSlice(index, length)` | View chia sẻ nội dung, có thêm reference phù hợp | Truyền view sang handler/worker cần sống độc lập về reference |
| `duplicate()` | View toàn bộ vùng tương ứng với index riêng, không mặc định retain | Dùng ngắn hạn trong vòng đời chủ sở hữu |
| `retainedDuplicate()` | View có reference được giữ | Truyền view cho bên khác theo ownership rõ |
| `copy()` | Tạo bản sao byte độc lập | Khi cần sửa/giữ dữ liệu mà không liên quan vùng gốc |

Ví dụ truyền payload của một composite cho worker:

~~~java
ByteBuf payloadForWorker = composite.retainedSlice(
    composite.readerIndex(), composite.readableBytes());

workerExecutor.execute(() -> {
    try {
        consumePayload(payloadForWorker);
    } finally {
        payloadForWorker.release();
    }
});
~~~

Đoạn này là **khung minh họa**: `workerExecutor` và `consumePayload()` do ứng dụng cung cấp. Khi executor từ chối task, caller phải release `payloadForWorker`. Không đọc/ghi đồng thời lên vùng nhớ chia sẻ không an toàn. Nếu payload có chứa byte chưa cần gửi, chọn offset/length chính xác; không giữ toàn bộ composite lớn chỉ vì cần một phần dữ liệu nhỏ nếu có thể copy phần cần thiết.

## 8. Composite so với writeBytes và sao chép liên tục

Hai cách nối header và payload có thể tạo cùng byte logic nhưng chi phí khác nhau.

**Cách A — copy vào ByteBuf mới:**

~~~java
ByteBuf frame = alloc.buffer(4 + payload.readableBytes());
frame.writeInt(payload.readableBytes());
frame.writeBytes(payload, payload.readerIndex(), payload.readableBytes());

// Frame mới chứa toàn bộ byte (contiguous), nhưng payload bị copy.
~~~

Caller vẫn sở hữu `payload` ban đầu và buffer `frame` vừa cấp phát; phải quản lý release cho từng reference theo chính sách sử dụng.

**Cách B — composite:**

~~~java
ByteBuf header = alloc.buffer(4);
header.writeInt(payload.readableBytes());

CompositeByteBuf frame = alloc.compositeBuffer(2);
frame.addComponents(true, header, payload);

// Ghép logic không copy nội dung payload.
// Frame sở hữu cả header và payload sau khi thêm thành công.
~~~

| Đặc tính | Copy vào một ByteBuf | CompositeByteBuf |
| --- | --- | --- |
| Số byte payload phải copy khi ghép | Bằng payload length | Thông thường 0 tại bước add |
| Cấp phát data buffer mới | Có, đủ chứa frame | Không nhất thiết, nhưng có metadata của component |
| Truy cập tuần tự/primitive | Dễ tối ưu do contiguous | Có thể qua nhiều component |
| Áp lực số component | Không có | Cần giới hạn/đôi khi consolidate |
| API cần mảng byte liên tục | Thuận tiện hơn | Có thể phải copy hoặc consolidate |
| Truyền scatter/gather | Không cần chia nhiều đoạn | Có thể tận dụng nhiều NIO ByteBuffer |
| Ownership | Buffer mới độc lập, source còn nguyên | Component được chuyển ownership vào composite |

**Không có phương án thắng tuyệt đối.** Với payload nhỏ và rất nhiều component, chi phí quản lý component, lookup và thao tác NIO có thể lớn hơn lợi ích bỏ copy. Với header nhỏ + payload lớn đã có sẵn, composite thường đáng cân nhắc.

## 9. Component count, consolidate và discardReadComponents

Một composite gồm vài component thường đơn giản. Nhưng nếu thêm một component cho từng packet nhỏ liên tiếp, số component có thể tăng nhanh:

~~~text
Composite
    [chunk1][chunk2][chunk3]...[chunk10000]

=> nhiều object/component metadata
=> tìm vị trí, tạo NIO views, quản lý refcount tốn thêm
=> retention của buffer cũ khi readerIndex đã đi qua
~~~

### maxNumComponents

Khi tạo `allocator.compositeBuffer(maxNumComponents)`, bạn đặt số component tối đa mong muốn. Netty có thể **consolidate** các component khi giới hạn bị vượt theo cơ chế triển khai, kéo theo sao chép dữ liệu. Vì vậy đặt `maxNumComponents` không có nghĩa “luôn không copy”.

~~~java
CompositeByteBuf composite = alloc.compositeBuffer(16);
~~~

Cần chọn giới hạn dựa trên kích thước frame và đặc điểm workload, không phải cứ đặt số thật lớn để tránh mọi thao tác consolidate.

### consolidate()

`consolidate()` gom nội dung các component thành ít vùng nhớ hơn (thường một component), có chi phí cấp phát/copy và thay đổi danh sách component. Nó hữu ích khi downstream yêu cầu contiguous memory hoặc khi quá nhiều component làm giảm hiệu năng.

~~~java
if (composite.numComponents() > 16) {
    composite.consolidate();
}
~~~

Sau consolidate, đừng tiếp tục dùng tham chiếu thô tới component cũ như thể chúng vẫn còn được composite sở hữu nguyên trạng. Nếu có bên khác cần giữ phần dữ liệu cũ, nó phải có reference riêng hợp lệ trước khi thao tác thay đổi cấu trúc.

### discardReadComponents()

Sau khi reader index đã vượt hẳn một số component, `discardReadComponents()` có thể bỏ những component **đã được đọc hết** và điều chỉnh lại các chỉ số logic, giúp tránh giữ vùng nhớ không còn cần thiết.

~~~text
Trước:
  [A: đã đọc hết] [B: đã đọc hết] [C: còn 6 byte] [D: còn 10 byte]
                  ^
             readerIndex đã tiến qua A và B

Sau discardReadComponents():
  [C: còn 6 byte] [D: còn 10 byte]
  component A/B không còn được composite giữ
~~~

Thao tác này **khác** `clear()`. `clear()` chủ yếu điều chỉnh chỉ số đọc/ghi; không phải lệnh thu hồi toàn bộ component hay xóa các byte đã từng chứa.

**Đừng gọi `discardReadComponents()` vô điều kiện trên mọi lần đọc**: thay đổi cấu trúc component có chi phí và có thể ảnh hưởng các view/offset mà code đang quản lý. Chỉ áp dụng khi có chính sách cụ thể, không có người sử dụng offset cũ trái hợp đồng và đã xác định rõ ownership.

## 10. NIO ByteBuffer, gathering write và giới hạn zero-copy

Một composite có thể cung cấp nhiều vùng NIO qua API:

~~~java
int segments = composite.nioBufferCount();
ByteBuffer[] views = composite.nioBuffers(
    composite.readerIndex(), composite.readableBytes());
~~~

Mỗi `ByteBuffer` trong mảng biểu diễn một đoạn dữ liệu có thể truy cập bằng NIO. Một số transport có thể tận dụng mô hình **gathering write** để gửi nhiều đoạn trong ít thao tác hệ thống hơn. Tuy nhiên:

- `nioBufferCount()` không nhất thiết luôn trùng chính xác số component logic nếu cách biểu diễn bên dưới khác nhau.
- `nioBuffers()` trả view, không biến composite thành một mảng byte duy nhất.
- `nioBuffer()` hoặc một API yêu cầu **một** vùng NIO có thể phát sinh copy nếu dữ liệu nằm ở nhiều component.
- `composite.hasArray()` thường không phù hợp để suy ra có một byte array contiguous. Chỉ gọi `array()` nếu `hasArray()` cho phép và bạn hiểu offset của buffer.
- TLS encryption, codec, kernel networking, scatter/gather limits và quyết định của transport có thể tạo thêm copy.

Netty có thể xử lý `CompositeByteBuf` như một `ByteBuf` outbound bình thường, nhưng **không hứa mọi đường truyền là zero-copy**. Muốn kết luận tối ưu hiệu năng, cần đo p50/p95/p99 latency, throughput, CPU, allocation và direct memory trên transport thực tế (NIO, epoll hoặc kqueue tùy môi trường).

## 11. Kết nối với TCP framing và ByteToMessageDecoder

TCP gửi **byte stream**, không giữ ranh giới giữa các lần `write()` của ứng dụng. `CompositeByteBuf` chỉ ghép vùng nhớ; nó **không tự quyết định** byte nào thuộc về request nào.

~~~text
Client writes: frame A | frame B
TCP reads:     [nửa A] [cuối A + đầu B] [cuối B]
                        |
                        v
              ByteToMessageDecoder
              theo length prefix / delimiter
                        |
                        v
              Frame A, Frame B riêng
~~~

Với length-prefix frame ở mục 6, có thể dùng:

~~~java
pipeline.addLast("frame",
    new LengthFieldBasedFrameDecoder(
        1024, // maxFrameLength tính cả header
        0,    // lengthFieldOffset
        4,    // lengthFieldLength
        0,    // lengthAdjustment
        4     // initialBytesToStrip: bỏ header
    ));
~~~

Nếu payload length = 4, decoder đợi đủ 4 byte length + 4 byte payload rồi phát ra một frame có phần nội dung `PING`. Giới hạn `maxFrameLength` bảo vệ trước frame quá lớn; phải xử lý lỗi framing theo giao thức.

### MERGE_CUMULATOR và COMPOSITE_CUMULATOR

`ByteToMessageDecoder` của Netty 4.x có hai chiến lược tích lũy byte đáng biết:

- `MERGE_CUMULATOR`: ghép dữ liệu đến với dữ liệu đang chờ bằng cách ghi/copy khi cần.
- `COMPOSITE_CUMULATOR`: có thể giữ nhiều vùng nhớ làm các component thay vì copy toàn bộ byte mỗi lần tích lũy.

Các chiến lược này **không biến TCP thành giao thức message-oriented**: decoder vẫn phải định nghĩa khi nào đủ byte để phát frame. Composite cumulation có thể giảm sao chép nhưng làm tăng số đoạn bộ nhớ và chi phí quản lý; cần đo theo payload, fragment size, tốc độ kết nối, allocator và giới hạn frame.

Trong một decoder tùy biến (khi API Netty sử dụng hỗ trợ), có thể cấu hình:

~~~java
decoder.setCumulator(ByteToMessageDecoder.COMPOSITE_CUMULATOR);
~~~

Đây là đoạn cấu hình minh họa với `decoder` là một `ByteToMessageDecoder` phù hợp. **Không nên tự tạo một CompositeByteBuf trong mỗi lần `channelRead` để ghép request TCP** nếu đã có decoder chuyên dụng; việc tích lũy byte và chuyển ownership nên do codec quản lý có kỷ luật.

## 12. Outbound encoder: giữ ownership đúng khi tạo composite

Giả sử handler nghiệp vụ đã có `ByteBuf payload` và muốn gửi một frame length-prefixed. Nếu encoder là `MessageToMessageEncoder<ByteBuf>`, cần biết **input sẽ được encoder/framework giải phóng theo hợp đồng auto-release** sau xử lý.

Sai lầm thường gặp:

~~~java
// Trong MessageToMessageEncoder<ByteBuf>.encode(...):
CompositeByteBuf frame = ctx.alloc().compositeBuffer(2);
frame.addComponents(true, header, msg);
out.add(frame);

// Nguy hiểm: input msg sẽ được lớp encoder release sau callback;
// composite cũng đang trông đợi sở hữu chính reference đó.
~~~

Nếu muốn composite sống sau callback, tạo reference riêng cho phần dữ liệu cần ghép:

~~~java
// Khung minh họa trong MessageToMessageEncoder<ByteBuf>.encode(...):
// msg vẫn là input do encoder quản lý, có auto-release.
ByteBuf payloadPart = msg.retainedSlice(
    msg.readerIndex(), msg.readableBytes());

ByteBuf header = ctx.alloc().buffer(4);
header.writeInt(payloadPart.readableBytes());

CompositeByteBuf frame = ctx.alloc().compositeBuffer(2);
frame.addComponents(true, header, payloadPart);
out.add(frame);

// Lớp encoder release input msg theo hợp đồng;
// composite đã sở hữu payloadPart được retain.
~~~

Đây là **khung giải thích ownership**, không phải implementation hoàn chỉnh với các nhánh exception. Code sản xuất phải cleanup phần đã tạo nếu lỗi xuất hiện **trước lúc ownership chuyển thành công**, và không release hai lần component đã chuyển. Ngoài ra phải có frame-length limit và xử lý `ChannelPromise`/future ở phía gọi.

### Không cần CompositeByteBuf ở mọi encoder

Nếu payload rất nhỏ, việc cấp một `ByteBuf` contiguous và `writeInt/writeBytes` có thể đơn giản, ít metadata, dễ tương thích với downstream. Nếu payload đã là một vùng direct lớn hoặc cần ghép nhiều body part, composite có thể giảm đáng kể byte copy. Quyết định dựa trên benchmark, không phải chỉ số dòng code.

## 13. Gửi CompositeByteBuf qua Channel và quan sát future

Sau khi dựng composite chứa frame hợp lệ, có thể gửi như một `ByteBuf` thường:

~~~java
CompositeByteBuf response = buildCompositeResponse(payload);

ChannelFuture writeFuture = channel.writeAndFlush(response);
writeFuture.addListener((ChannelFutureListener) future -> {
    if (!future.isSuccess()) {
        // Ghi log/metric nhẹ; xem xét đóng channel theo protocol.
        handleWriteFailure(future.cause());
    }
});
~~~

`buildCompositeResponse(...)` và `handleWriteFailure(...)` là hàm ứng dụng. Khi gọi `writeAndFlush(response)` thành công về mặt lời gọi, **quyền sở hữu response thường được trao cho outbound pipeline**. Không gọi `response.release()` ngay sau đó vì khi I/O hoàn tất Netty/handler có thể đang sử dụng và giải phóng nó.

Cần phân biệt:

- **Future của write thành công:** Netty đã hoàn thành thao tác ghi theo hợp đồng của nó.
- **Client đã nhận đủ frame:** có thể còn phụ thuộc vào mạng và TCP.
- **Client đã xử lý request:** chỉ được chứng minh khi có ACK/response theo giao thức ứng dụng.

Với `ByteBuf` ghép nhiều component, một lệnh ghi lỗi không có nghĩa ứng dụng nên release lại những component đã trao ownership lần nữa; Netty xử lý thông điệp outbound theo pipeline. Điều quan trọng là xác định **điểm chuyển quyền** rõ ràng trước/sau khi gọi write.

### Netty EventLoop vẫn phải nhẹ

Composite giảm copy tiềm năng, nhưng không giải quyết việc handler gọi JDBC blocking, `Thread.sleep()`, `Future.join()` hay thực hiện mã hóa CPU nặng trên I/O `EventLoop`. Khi cần xử lý nặng, sử dụng executor có giới hạn hoặc API bất đồng bộ thật, đồng thời quản lý refcount của dữ liệu đưa qua thread.

## 14. TLS, UDP và backpressure liên quan thế nào?

### TLS có thể làm thay đổi đường đi dữ liệu

Với Netty TLS pipeline:

~~~text
Outbound:
BusinessHandler -> FrameEncoder -> SslHandler -> TCP transport

Inbound:
TCP transport -> SslHandler -> FrameDecoder -> BusinessHandler
~~~

Một `CompositeByteBuf` chứa plaintext có thể phải được mã hóa thành TLS records; `SslHandler` hoặc SSL engine có thể cần các bước xử lý/cấp phát riêng. Vì vậy không khẳng định ghép composite là “zero-copy TLS”. Cũng không đưa byte ciphertext vào frame decoder plaintext trước khi qua `SslHandler`.

### UDP giữ ranh giới datagram

Với UDP `DatagramPacket`, payload có thể là một `ByteBuf`, kể cả composite nếu transport/encoder hỗ trợ. Nhưng cần kiểm soát tổng kích thước datagram và xử lý tình huống vượt MTU/fragmentation của mạng. Ghép nhiều component thành một packet **không biến nhiều datagram thành một luồng TCP đáng tin cậy**, và không bảo đảm packet tới peer.

### Backpressure là quản lý tải, không chỉ tối ưu copy

Dù composite hạn chế copy lúc ghép, nếu phía nhận chậm thì nhiều `CompositeByteBuf` có thể tồn tại trong outbound queue, giữ sống **tất cả các component** của chúng. Theo dõi:

- `Channel.isWritable()` và `channelWritabilityChanged()` cho outbound write-buffer watermarks.
- Số message và tổng số byte đang chờ ghi.
- Số component trung bình/cao nhất, mức direct memory và số buffer được retain.
- In-flight request, worker queue, timeout, event-loop lag.
- Giới hạn frame, số kết nối và quota theo client.

`setAutoRead(false)` có thể giúp tạm ngừng tự đọc khi quá tải, nhưng không xóa các request đã decode hoặc buffer đã giữ. Cần chính sách nhận lại dữ liệu khi có công suất; không để connection bị tắt đọc mãi.

## 15. Kiểm thử bằng EmbeddedChannel: đọc frame ghép từ hai vùng

`EmbeddedChannel` giúp xác minh frame do composite tạo ra có thể được decode chính xác mà không mở TCP socket thật. Ví dụ dưới dùng `LengthFieldBasedFrameDecoder` và payload UTF-8.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

public final class CompositeFrameCheck {

    public static void main(String[] args) {
        byte[] text = "Netty composite".getBytes(StandardCharsets.UTF_8);

        ByteBuf header = Unpooled.buffer(4);
        header.writeInt(text.length);
        ByteBuf payload = Unpooled.wrappedBuffer(text);

        CompositeByteBuf frame = Unpooled.compositeBuffer(2);
        frame.addComponents(true, header, payload);

        if (frame.numComponents() != 2) {
            frame.release();
            throw new AssertionError("Expected two components");
        }
        if (frame.readableBytes() != 4 + text.length) {
            frame.release();
            throw new AssertionError("Wrong frame size");
        }

        EmbeddedChannel decoder = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                1024, 0, 4, 0, 4
            )
        );

        try {
            // Chuyển ownership của frame cho inbound pipeline.
            decoder.writeInbound(frame);

            ByteBuf decoded = decoder.readInbound();
            if (decoded == null) {
                throw new AssertionError("Decoder emitted no frame");
            }

            try {
                String actual =
                    decoded.toString(StandardCharsets.UTF_8);
                if (!"Netty composite".equals(actual)) {
                    throw new AssertionError(actual);
                }
            } finally {
                decoded.release(); // Test sở hữu output đã đọc ra.
            }

            if (decoder.readInbound() != null) {
                throw new AssertionError("Unexpected second frame");
            }
            System.out.println("PASS: composite frame decoded");
        } finally {
            decoder.finishAndReleaseAll();
        }
    }
}
~~~

**Ownership trong test:** sau khi `addComponents(true, ...)`, không release `header` hoặc `payload` riêng; composite sở hữu chúng. Sau `decoder.writeInbound(frame)`, inbound pipeline sở hữu frame. `decoded` lấy từ `readInbound()` là output mới được chuyển cho test, nên test phải release nó. `finishAndReleaseAll()` dọn những message còn do EmbeddedChannel giữ.

Test này chứng minh **byte logic** của frame composite được codec hiểu đúng. Nó không tự chứng minh không có copy bên trong decoder, số syscall gửi thực, TLS handshake hay hiệu năng dưới tải.

### Kiểm thử thêm khi input bị chia mảnh

Để xác minh decoder không phụ thuộc vào việc TCP chuyển một frame trong một lần đọc:

1. Đưa 2 byte đầu của length header vào `EmbeddedChannel.writeInbound(...)`; chưa được có frame output.
2. Đưa 2 byte còn lại của header và một phần payload; vẫn chưa đủ dữ liệu nếu length đã khai báo lớn hơn.
3. Đưa phần còn lại; chỉ khi đó decoder mới phát message.
4. Thử hai frame gộp vào một lần inbound; phải nhận hai output đúng thứ tự.
5. Thử khai báo length vượt giới hạn 1024; phải xử lý ngoại lệ/đóng theo giao thức, không cấp phát vô hạn.

Đó là kiểm thử **framing TCP**, khác với việc ghép các component thành một composite outbound.

## 16. Kiểm thử hiệu năng và lựa chọn chiến lược

Giả sử hai giải pháp tạo frame 4-byte header + body:

- **A — contiguous:** cấp phát frame mới, `writeInt()` rồi `writeBytes(payload)`.
- **B — composite:** tạo header riêng và `addComponents(true, header, payload)`.

Cần benchmark trong môi trường có tải tiêu biểu:

| Yếu tố đo | Vì sao quan trọng |
| --- | --- |
| Kích thước payload (64 B, 1 KiB, 64 KiB, 1 MiB...) | Bỏ copy giá trị lớn thường đáng tiền hơn |
| Số component mỗi frame | Quá nhiều component làm tăng overhead tìm kiếm và NIO views |
| Heap/direct/pooled allocator | Allocation và việc giải phóng ảnh hưởng throughput/GC |
| NIO/epoll/kqueue | Transport có chiến lược đọc/ghi và giới hạn gather khác nhau |
| Có/không có TLS | Encryption có thể cần copy/buffer trung gian |
| p50/p95/p99 latency | Trung bình thấp có thể che tail latency xấu |
| CPU và allocation rate | Xem lợi ích giảm memory copy có đổi thành metadata/GC không |
| Direct memory và leak metrics | Composite giữ sống nhiều component đến lúc write xong |
| Client đọc chậm, nhiều connection | Backpressure và retention dễ lộ ở tải cao |

Đừng chỉ benchmark vòng lặp `addComponents()` rồi kết luận nhanh hơn toàn server. Phần giải mã, SSL, kết nối thật, chi phí syscall và pressure lên write queue có thể quyết định hiệu năng cuối.

**Gợi ý quyết định:**

- Header nhỏ + payload lớn đã tồn tại: ưu tiên thử composite.
- Rất nhiều mảnh nhỏ, downstream cần contiguous: thử copy/consolidate, đo tổng chi phí.
- Ghép từ 2–4 component: composite thường dễ hiểu và chi phí metadata vừa phải.
- Long-lived accumulator giữ hàng nghìn mảnh: cần chính sách `maxNumComponents`, `discardReadComponents` và hạn mức dung lượng.
- Chỉ cần vài byte của buffer lớn: cân nhắc `copy()` phần nhỏ để tránh giữ sống toàn bộ vùng lớn qua retained view.

## 17. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| `addComponents(false, ...)` rồi lập tức gửi | `writerIndex` chưa phản ánh dữ liệu nên frame có thể rỗng | Dùng `true` khi muốn byte mới là readable |
| Tự release từng component sau khi add thành công | Double release hoặc component mất hiệu lực | Để composite sở hữu và release ở đúng cuối vòng đời |
| Release composite rồi vẫn dùng view không retain | Use-after-release | Tạo retained view/copy nếu cần sống độc lập |
| Cho rằng mỗi component là một request TCP | Sai framing, mất byte | Dùng frame decoder theo protocol |
| Dùng `capacity()` thay cho `readableBytes()` làm length | Gửi byte rác/chưa ghi hoặc length sai | Tính độ dài theo readable window |
| Gọi `array()` vô điều kiện | Composite không bảo đảm một mảng contiguous | Kiểm tra `hasArray()` hoặc copy/nioBuffers |
| Coi composite là zero-copy toàn đường mạng | Kỳ vọng sai với TLS/codec/kernel | Chỉ khẳng định không copy khi ghép logic; đo runtime |
| Tạo vô hạn component trong accumulator | Metadata/memory overhead, tail latency | Giới hạn component và total bytes; consolidate khi cần |
| Gỡ component đã đọc nhưng có code giữ offset cũ | Sai chỉ số/data | Quy hoạch chỉ số và ownership trước khi discard |
| Encoder auto-release input mà đưa thẳng vào composite | Refcount về 0 trước khi outbound dùng | Dùng retained slice/copy cho reference đưa vào composite |
| Gửi composite rồi release ngay tại caller | ByteBuf bị giải phóng trong lúc Netty chưa ghi xong | Chuyển ownership cho outbound pipeline |
| Thấy write future success rồi kết luận peer đã xử lý | Sai nghĩa completion | ACK ở tầng ứng dụng nếu cần |
| Giữ composite trong worker không deadline | Leak/retention khi peer disconnect | Hạn mức, cancellation và release đầy đủ |
| Dùng `setAutoRead(false)` như cơ chế duy nhất chống quá tải | Request đã decode vẫn tồn tại | Giới hạn in-flight và queue riêng |
| Chỉ chạy unit test không kiểm tra TCP socket thật | Không biết performance/TLS/backpressure | Có integration/load test thêm |

## 18. Bài tập vận dụng

**Tình huống:** một gateway Netty cần gửi thông điệp có header 4 byte độ dài, payload đã nằm trong một direct `ByteBuf` 128 KiB và trailer CRC 4 byte. Có 10.000 kết nối, một phần client đọc rất chậm.

1. **Composite có ích ở đâu?** Có thể ghép header, payload, trailer thành một ByteBuf logic mà không phải copy lại 128 KiB payload chỉ để nối frame.
2. **Độ dài trong header là gì?** Phải theo đúng hợp đồng giao thức: nếu length chỉ tính payload thì dùng `payload.readableBytes()`; nếu gồm cả trailer phải định nghĩa/điều chỉnh decoder tương ứng.
3. **Ai release payload sau khi add vào composite?** Composite sở hữu component khi bàn giao thành công. Caller không release payload lần nữa bằng tham chiếu cũ.
4. **Nếu worker vẫn cần đọc payload sau khi gửi?** Tạo reference riêng (retained slice/duplicate) hoặc bản copy, quản lý release đúng; không tự dùng reference đã chuyển quyền.
5. **Nếu client chậm đọc, composite có tự giải phóng sớm các component không?** Không. Những component có thể bị giữ tới khi outbound write/cleanup xử lý xong; cần backpressure và giới hạn byte pending.
6. **Nếu có 5.000 component nhỏ trong một frame?** Cần cân nhắc consolidation và giới hạn component; metadata/access overhead có thể lớn.
7. **Nếu `nioBufferCount() > 1` thì đã bảo đảm không có copy ở TLS chưa?** Chưa. TLS engine có thể xử lý/copy/encrypt theo cách riêng.
8. **Nếu input TCP thành ba fragment header/payload, có cần tự dùng CompositeByteBuf trong business handler để ghép không?** Thường không; dùng `ByteToMessageDecoder`/frame decoder để quản lý cumulation và framing.
9. **Nếu `MessageToMessageEncoder<ByteBuf>` tự release input sau callback, có thể add nguyên input vào composite không?** Không an toàn nếu không retain/copy reference hợp lệ cho output.
10. **Nên dùng `EmbeddedChannel` kiểm tra điều gì?** Logical bytes, length-prefix framing, các fragment, đường release và lỗi frame quá dài; thêm socket/load test để đánh giá I/O thật.

### Checklist khi dùng CompositeByteBuf

- [ ] Biết mỗi component đang chứa vùng readable nào, không nhầm capacity với payload length.
- [ ] Hiểu `addComponent(s)` là bàn giao ownership, không tự release component lần nữa.
- [ ] Sử dụng `increaseWriterIndex=true` khi phần ghép phải được đọc/gửi ngay.
- [ ] Không truy cập/mutate component gốc sau khi đã chuyển quyền cho pipeline.
- [ ] Tách rõ `slice/duplicate` với `retainedSlice/retainedDuplicate/copy`.
- [ ] Giới hạn tổng byte, kích thước frame và số component.
- [ ] Chỉ `consolidate/discardReadComponents` khi có lý do và hiểu chi phí/chỉ số.
- [ ] Không phụ thuộc `array()`; dùng ByteBuf API hoặc NIO views có kiểm tra hỗ trợ.
- [ ] Với TCP, vẫn có framing decoder; với UDP, vẫn theo giới hạn datagram.
- [ ] Với TLS, không giả định zero-copy end-to-end.
- [ ] Khi write, transfer ownership và theo dõi ChannelFuture; không release sớm.
- [ ] Kiểm thử bằng `EmbeddedChannel` và thêm integration/load test khi đánh giá hệ thống thật.

**Ghi nhớ:** `CompositeByteBuf` cung cấp **một cửa sổ byte logic trên nhiều vùng nhớ**, giúp ghép header/payload/trailer mà thường không copy lại nội dung tại bước add. Lợi ích này chỉ an toàn khi quản lý đúng **reader/writer indices, quyền sở hữu các component và reference counting**. Hãy giới hạn số component, hiểu khi nào consolidate làm phát sinh copy, dùng framing TCP đúng cách và đo hiệu năng thực tế thay vì coi composite tự động là zero-copy trên toàn bộ đường mạng.
