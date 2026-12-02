# copy và dữ liệu được sao chép độc lập

> **Chương:** ByteBuf  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một handler Netty có thể nhận `ByteBuf` rồi chuyển dữ liệu sang tác vụ bất đồng bộ, ghi phản hồi hoặc lưu lại để xử lý sau. Vấn đề là **buffer gốc không nhất thiết còn sống sau khi callback kết thúc**. Với `SimpleChannelInboundHandler<ByteBuf>` mặc định, Netty tự giải phóng tham chiếu input sau `channelRead0`. Với `slice()` hay `duplicate()`, dữ liệu có thể vẫn dùng **chung vùng nhớ** với buffer gốc; bên khác sửa bytes thì view cũng thấy thay đổi.

`ByteBuf.copy()` giải quyết một bài toán cụ thể: **tạo một buffer chứa bản sao dữ liệu trong vùng lưu trữ độc lập**, giúp bản sao không phụ thuộc vào các lần sửa byte và giải phóng vùng nhớ của nguồn. Đổi lại, copy phải cấp phát và sao chép bytes, và bản sao **có vòng đời/reference count riêng cần quản lý**. Không nên dùng `copy()` để thay mọi thao tác `slice()` hay `retain()` mà không hiểu đánh đổi.

Bài học tập trung vào tính độc lập của **nội dung bytes, ownership và vòng đời**, các biến thể copy, những API dễ nhầm, trường hợp chuyển thread, cùng ví dụ và kiểm thử Netty 4.x.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `ByteBuf.copy()` và `copy(index, length)` sao chép dữ liệu như thế nào.
2. Phân biệt **copy độc lập** với **view dùng chung bộ nhớ** tạo bởi `slice()`, `duplicate()`, `retainedSlice()` hoặc `retainedDuplicate()`.
3. Dự đoán ảnh hưởng của `readerIndex` và `writerIndex` tới vùng dữ liệu được copy.
4. Hiểu vì sao sửa source không làm đổi copy, sửa copy không làm đổi source và giải phóng source không làm hỏng bản sao hợp lệ.
5. Quản lý reference count của từng ByteBuf sau khi copy, forward, đưa vào outbound hoặc chuyển sang worker thread.
6. Chọn giữa `copy()`, `getBytes(...)` vào mảng mới, `readBytes(...)` và zero-copy view trong tình huống thực tế.
7. Thiết kế code chống use-after-release, double release, leak và giữ bộ nhớ quá lâu khi queue bất đồng bộ đầy.
8. Viết server TCP Netty 4.x phản hồi bằng một bản `copy()` của payload sau framing.
9. Kiểm thử tính độc lập nội dung, index và refCnt bằng JUnit/`EmbeddedChannel`; biết giới hạn của test mô phỏng.
10. Đánh giá chi phí copy, pooling, direct memory, TLS và backpressure theo workload thay vì suy luận “ít copy hơn luôn tốt hơn”.

## 2. ByteBuf là gì và vì sao ownership quan trọng?

`ByteBuf` là abstraction quản lý bytes trong Netty, có thể dùng memory heap hoặc direct memory, có thể được cấp phát bằng allocator/pool. Một ByteBuf thông thường có:

- **Vùng lưu trữ bytes**: không nhất thiết là một mảng Java được truy cập trực tiếp.
- **`capacity()`**: dung lượng tối đa hiện tại có thể truy cập theo chỉ số.
- **`readerIndex()`**: vị trí đọc kế tiếp theo các phương thức đọc tuần tự.
- **`writerIndex()`**: kết thúc dữ liệu được coi là đã ghi.
- **`readableBytes() = writerIndex() - readerIndex()`**: số byte đang sẵn sàng đọc.
- **Reference counting**: nhiều triển khai `ByteBuf` giữ `refCnt()` để xác định thời điểm vùng nhớ có thể được giải phóng/tái sử dụng.

```text
capacity = 12
+------------------------------------------------+
| byte 0 | byte 1 | byte 2 | byte 3 | ... | byte 11 |
+------------------------------------------------+
         ^ readerIndex=1            ^ writerIndex=8
         └──── readable bytes: [1, 8) ──────────┘
```

Theo hợp đồng Netty, dữ liệu đọc được nằm trong khoảng **`[readerIndex, writerIndex)`**, trong khi các phương thức truy cập chỉ số tuyệt đối có điều kiện biên riêng. Không phải mọi byte trong `capacity()` đều là message đã nhận.

### Ownership không phải “ai đã tạo ByteBuf?”

Khi một handler nhận message:

- Nếu nó **chỉ quan sát rồi `ctx.fireChannelRead(msg)`**, nó chuyển tiếp quyền sử dụng tới handler kế tiếp; không được release thêm.
- Nếu nó **tiêu thụ** `ByteBuf` và không forward, nó thường phải release khi xử lý xong, trừ trường hợp base handler đã auto-release.
- Nếu nó **chuyển sang worker** hoặc giữ sau callback, nó phải có một nguồn dữ liệu hợp lệ lâu dài: copy độc lập hoặc một reference được giữ bằng retain đúng hợp đồng.
- Nếu nó **tạo outbound ByteBuf và bàn giao** qua `ctx.writeAndFlush`, Netty tiếp nhận ownership theo đường write; không gọi `release()` thêm sau khi đã bàn giao thành công.

Copy không miễn trừ bất kỳ quy tắc nào ở trên; nó chỉ tạo **một chủ thể sở hữu dữ liệu mới**.

Nếu handler phải tiêu thụ một message có thể là `ReferenceCounted`, `ReferenceCountUtil.release(msg)` là tiện ích giúp release theo kiểu message. Chỉ dùng khi handler **còn sở hữu** message; không release sau khi đã `ctx.fireChannelRead(msg)` hoặc bàn giao sang outbound.

## 3. `copy()`: sao chép bytes vào bộ nhớ độc lập

Hai API cốt lõi:

```java
ByteBuf snapshot = source.copy();
ByteBuf region = source.copy(index, length);
```

Ý nghĩa:

- `copy()` sao chép **vùng dữ liệu hiện đang đọc được**, tức `source.readerIndex()` đến trước `source.writerIndex()`.
- `copy(index, length)` sao chép **đúng vùng được chỉ định bằng chỉ số tuyệt đối**, không phụ thuộc vào vị trí reader hiện tại ngoài các kiểm tra phạm vi hợp lệ.
- Kết quả có **nội dung byte độc lập** với nguồn; thay đổi bytes của một bên không ảnh hưởng bên kia.
- Bản sao có vòng đời buffer riêng; release nguồn không đồng nghĩa release bản sao, và ngược lại.
- `copy()` không phải thao tác đọc tuần tự `readBytes(...)`: nó **không tự làm tăng `readerIndex` của nguồn**.
- Ở các buffer thông thường có dữ liệu, bản sao mới có `readerIndex = 0` và `writerIndex = length copied`. Không giả định mọi chi tiết nội bộ của allocator/pool, nhất là với buffer độ dài 0; hãy dựa trên semantics dữ liệu.

```mermaid
flowchart LR
    S["Source ByteBuf<br/>reader=2, writer=7<br/>vùng nhớ A"] -->|"copy()"| C["Copied ByteBuf<br/>reader=0, writer=5<br/>vùng nhớ B"]
    S -. "không chia sẻ bytes" .- C
```

### Ví dụ: sửa source sau khi copy

```java
ByteBuf original = Unpooled.copiedBuffer(
    "HELLO", StandardCharsets.US_ASCII);
ByteBuf copied = original.copy();

try {
    original.setByte(0, 'X');
    copied.setByte(1, 'Y');

    // original = "XELLO"
    // copied   = "HYLLO"
} finally {
    original.release();
    copied.release();
}
```

Các import cần thiết: `io.netty.buffer.ByteBuf`, `io.netty.buffer.Unpooled`, `java.nio.charset.StandardCharsets`.

Ở ví dụ, `setByte` thay byte tại index chỉ định mà **không tự di chuyển `readerIndex`/`writerIndex`**. Hai nội dung khác nhau chứng minh bản sao không dùng chung vùng dữ liệu có thể quan sát.

**Điểm chính:** “copy độc lập” nghĩa là **sao chép nội dung tại một thời điểm**, không phải tự cập nhật theo nguồn như một view và không phải liên kết copy-on-write.

## 4. Copy độc lập so với slice/duplicate dùng chung dữ liệu

Các phương thức có tên giống nhau nhưng khác bản chất:

| API | Sao chép bytes sang vùng độc lập? | Chia sẻ nội dung với nguồn? | Chỉ số đọc/ghi | Quan hệ ownership |
| --- | --- | --- | --- | --- |
| `copy()` | **Có** | **Không** | Buffer bản sao có indices riêng, thường bắt đầu 0/độ dài copy | Vòng đời bản sao riêng |
| `copy(index,length)` | **Có** | **Không** | Vùng copy chuyển thành buffer riêng | Vòng đời bản sao riêng |
| `slice(index,length)` | Không | **Có** | View theo vùng đã chọn, indices riêng | Thường dùng chung reference count với nguồn; phải bảo đảm nguồn còn sống |
| `duplicate()` | Không | **Có** | View với indices riêng khởi tạo từ nguồn | Thường dùng chung vòng đời/refCnt của nguồn |
| `retainedSlice(...)` | Không | **Có** | View theo vùng | Giữ reference để kéo dài vòng đời vùng nhớ; không tạo dữ liệu độc lập |
| `retainedDuplicate()` | Không | **Có** | View với indices riêng | Giữ reference; vẫn chia sẻ bytes |
| `asReadOnly()` | Không | **Có** | View không cho sửa qua view đó | Không phải snapshot dữ liệu |
| `nioBuffer()` | Không bảo đảm copy | Có thể chia sẻ backing memory | Dùng `ByteBuffer` với indices riêng | Không tự biến dữ liệu thành bản sao sở hữu độc lập |

**Lưu ý kỹ thuật:** Các dạng derived/pooled buffer có thể có cách quản lý reference count wrapper khác nhau tùy implementation. Nhưng `slice/duplicate/retainedSlice/retainedDuplicate` vẫn **chia sẻ dữ liệu vật lý**, không có bảo đảm độc lập bytes như `copy`. Việc retain giúp giữ vùng nhớ sống, **không ngăn dữ liệu bị bên khác sửa**.

### Tình huống nên dùng `slice`

Một frame có header và payload. Bạn chỉ muốn xử lý payload ngay trong callback, không cần giữ sau đó; một view giúp tránh copy. Nếu handler tiếp nhận view còn cần dùng sau callback, phải giữ vùng nhớ sống bằng quy tắc retain/ownership phù hợp.

### Tình huống nên dùng `copy`

Bạn cần một snapshot ổn định để:

- Giao cho worker xử lý sau khi handler inbound trả về;
- Giữ payload đã kiểm tra để so sánh với dữ liệu đến sau;
- Tránh bên tạo/sở hữu nguồn thay đổi bytes trong lúc bạn xử lý;
- Dùng lại dữ liệu khi buffer nguồn bị release/tái sử dụng trong pool;
- Tách một mẫu bytes nhỏ khỏi buffer lớn, tránh giữ cả backing allocation chỉ vì một đoạn ngắn.

`copy` không giải quyết khả năng nhiều worker **cùng sửa chính bản copy**; muốn chia sẻ copy cho nhiều thread, vẫn cần immutable usage hoặc đồng bộ.

## 5. Thí nghiệm khác biệt giữa copy và view

Dùng code sau để thấy ngay:

```java
ByteBuf original = Unpooled.copiedBuffer(
    "ABC", StandardCharsets.US_ASCII);
ByteBuf view = original.slice(0, 3);
ByteBuf snapshot = original.copy();

try {
    original.setByte(0, 'X');

    // view nhìn thấy sửa đổi của vùng nhớ gốc.
    assertEquals((int) 'X', (int) view.getUnsignedByte(0));

    // snapshot vẫn giữ dữ liệu thời điểm copy.
    assertEquals((int) 'A', snapshot.getUnsignedByte(0));

    original.setByte(1, 'Y');
    assertEquals((int) 'Y', (int) view.getUnsignedByte(1));
    assertEquals((int) 'B', snapshot.getUnsignedByte(1));
} finally {
    // view không retained: KHÔNG release riêng sau original.
    original.release();
    snapshot.release();
}
```

`assertEquals` ở đây là assertion của JUnit. `view` là slice **không retain**. Nếu release `original` trước rồi còn dùng `view`, view có thể không hợp lệ. Không gọi `view.release()` riêng trong ví dụ này, vì cùng reference count cơ sở có thể bị giảm thêm lần nữa.

### `retainedSlice` có biến thành copy không?

Không. Xét:

```java
ByteBuf retainedView = original.retainedSlice(0, 3);
```

Nó chủ động giữ quyền sống cho vùng dữ liệu được chia sẻ, nhưng:

- Sửa `original` trong lúc cả hai còn hợp lệ vẫn làm `retainedView` thấy bytes mới.
- Sửa `retainedView` có thể ảnh hưởng bytes của nguồn.
- Cần release **tham chiếu đã retain** theo đúng ownership.
- Phương thức retain **không** giải quyết concurrent mutation.

Nếu cần không nhìn thấy các thay đổi, chọn `copy` hoặc sao chép sang mảng/object bất biến.

## 6. `copy()` phụ thuộc readerIndex và writerIndex ra sao?

Đây là khác biệt thực tế quan trọng nhất khi lập trình protocol decoder.

```java
ByteBuf original = Unpooled.copiedBuffer(
    "HEADpayload", StandardCharsets.US_ASCII);

original.readerIndex(4);
// original.readableBytes() == 7; vùng đọc được là "payload".

ByteBuf readableCopy = original.copy();
ByteBuf headerCopy = original.copy(0, 4);

try {
    assertEquals("payload",
        readableCopy.toString(StandardCharsets.US_ASCII));
    assertEquals("HEAD",
        headerCopy.toString(StandardCharsets.US_ASCII));

    assertEquals(4, original.readerIndex());
    assertEquals(0, readableCopy.readerIndex());
    assertEquals(7, readableCopy.writerIndex());

    // copy(index,length) không làm dịch chuyển readerIndex.
    assertEquals(4, original.readerIndex());
} finally {
    original.release();
    readableCopy.release();
    headerCopy.release();
}
```

`readableCopy` chỉ sao chép bytes từ index 4 tới 10. `headerCopy` sao chép index 0–3 dù vùng header đang nằm trước `readerIndex` của nguồn; vùng đó vẫn còn trong phạm vi index hợp lệ khi buffer còn sống và chưa bị thao tác như discard/compact.

**Không suy ra `copy()` sao chép toàn bộ `capacity()`.** Nếu `capacity` lớn hơn `writerIndex`, bytes chưa ghi không thuộc message đọc được. Nếu cần copy vùng cụ thể, dùng `copy(index,length)` và tự xác định ranh giới hợp lệ theo protocol.

### Copy không thay index của nguồn

Một decoder có thể dùng `copy()` để lấy snapshot cho phân tích nhưng tiếp tục xử lý `source` như trước đó. Ngược lại, `readBytes(length)` là API đọc tuần tự, **tiến `readerIndex` nguồn**. Nhầm hai phương thức có thể khiến parser bỏ sót trường hoặc decode lặp.

## 7. Các API copy dữ liệu dễ nhầm

| API | Có tạo dữ liệu độc lập? | Ảnh hưởng readerIndex nguồn | Kết quả/quyền sở hữu |
| --- | --- | --- | --- |
| `source.copy()` | Có | Không | Một `ByteBuf` mới cần release |
| `source.copy(index,len)` | Có | Không | `ByteBuf` mới cho đúng vùng |
| `source.readBytes(length)` | Có, với buffer đích được cấp phát cho dữ liệu đọc | **Có**, tăng theo length | Trả một `ByteBuf` mới cần release |
| `source.getBytes(index, byte[])` | Có, nếu mảng đích riêng và không bị dùng chung | Không | Dữ liệu trong `byte[]`, do GC quản lý |
| `source.readBytes(byte[])` | Có, sao chép vào mảng đích | **Có** | Mảng được ứng dụng quản lý |
| `source.slice(index,len)` | Không | Không tự thay index nguồn | View dùng chung dữ liệu |
| `source.readSlice(length)` | Không | **Có** | View dùng chung dữ liệu, không tự retain |
| `source.readRetainedSlice(length)` | Không | **Có** | View giữ reference; cần release quyền sở hữu |
| `source.duplicate()` | Không | Không tự thay index nguồn | View có indices riêng |
| `source.retainedDuplicate()` | Không | Không tự thay index nguồn | View được retain nhưng vẫn chia sẻ bytes |

### Lấy một mảng byte độc lập

```java
byte[] snapshot = new byte[source.readableBytes()];
source.getBytes(source.readerIndex(), snapshot);
```

Mẫu này rất hữu ích khi giao dữ liệu sang thư viện Java thông thường, lưu trong object/DTO hoặc muốn để **Netty ByteBuf được release sớm**. Không có `ByteBuf` mới để `release()`; mảng `snapshot` được JVM thu hồi khi không còn tham chiếu.

Tuy nhiên, `byte[]` vẫn **mutable**. Nếu chia sẻ nó với nhiều thread, đừng để một thread thay đổi nội dung khi thread khác đang đọc. Muốn immutable ở mức API, cần đóng gói và không rò reference mutable, hoặc dùng value object/snapshot có kiểm soát.

### `ByteBuffer` không phải luôn là bản sao

`source.nioBuffer(...)` có thể cho một `java.nio.ByteBuffer` nhìn vào cùng vùng lưu trữ. Đừng gửi nó ra khỏi callback rồi nghĩ vùng nhớ đã độc lập. Để tạo bản sao, phải tự cấp phát và chép bytes, hoặc dùng `ByteBuf.copy()` rồi chuyển đổi theo ownership thích hợp.

### Tránh dùng `array()` không kiểm tra

Không phải mọi `ByteBuf` đều có mảng Java; direct buffer thường `hasArray() == false`. Với buffer có mảng, `array()` có thể trả backing array dùng chung, **không phải bản sao**. Để tạo dữ liệu độc lập, `getBytes` vào mảng mới là lựa chọn dễ kiểm tra hơn.

## 8. Copy và reference counting: hai vòng đời tách biệt

Giả sử input là một `ByteBuf` refCnt 1. Gọi `copy()` tạo một ByteBuf khác; sau đó có **hai đối tượng dữ liệu độc lập về vòng đời**:

```text
Source ByteBuf ── backing memory A ── refCnt source
       │
       └── copy()
               │
               ▼
Copied ByteBuf ─ backing memory B ── refCnt copy
```

Với các buffer bình thường có dữ liệu, cả hai thường bắt đầu với `refCnt() == 1`. Khi release source, copy vẫn đọc được nếu nó chưa bị release. Khi release copy, source cũng không bị tác động.

```java
ByteBuf source = Unpooled.copiedBuffer(
    "NETTY", StandardCharsets.US_ASCII);
ByteBuf copied = source.copy();

source.release();

try {
    // source đã không còn hợp lệ; không truy cập nội dung source.
    assertEquals("NETTY",
        copied.toString(StandardCharsets.US_ASCII));
} finally {
    copied.release();
}
```

Không kiểm thử “buffer đã release có còn bytes cũ không” bằng cách đọc nó: đó là sử dụng sau release, kết quả không hợp lệ và có thể ném `IllegalReferenceCountException`.

### Copy không phải retain

- `retain()` **tăng quyền giữ vùng nhớ hiện có**, không copy dữ liệu.
- `copy()` **tạo dữ liệu riêng**, không kéo dài vòng đời vùng nhớ gốc.
- `retainedDuplicate()`/`retainedSlice()` vẫn chia sẻ dữ liệu với nguồn, dù có cơ chế giữ reference.
- Sau `copy()`, nếu không còn cần nguồn, nguồn vẫn phải được release bởi đúng owner ban đầu. Copy không tự giải phóng nguồn.

### Auto-release trong SimpleChannelInboundHandler

`SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release input được nó chấp nhận sau khi `channelRead0` kết thúc. Do đó:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf snapshot = msg.copy();

    try {
        inspect(snapshot);
    } finally {
        snapshot.release(); // Copy thuộc sở hữu handler hiện tại.
    }

    // Không release msg lần nữa: base handler auto-release.
}
```

Đoạn này giả định `inspect` do ứng dụng định nghĩa và không giữ snapshot sau lời gọi. Nếu handler **bàn giao snapshot cho Netty outbound hoặc cho worker**, không được release ở cùng đường code như thể vẫn còn ownership (xem mục tiếp theo).

## 9. Vì sao copy đặc biệt hữu ích khi chuyển công việc sang thread khác?

Một EventLoop xử lý nhiều Channel; không nên thực hiện JDBC blocking, xử lý file chậm hoặc tính toán CPU nặng dài trên callback I/O. Giải pháp thường là chuyển job sang executor khác, trả kết quả về EventLoop sau đó.

### Lỗi kinh điển: giữ ByteBuf inbound mà không retain/copy

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    businessExecutor.execute(() -> process(msg)); // SAI.
    // channelRead0 trả về: msg có thể bị auto-release.
}
```

Worker có thể chỉ chạy sau khi `msg` đã bị release. Với pooled direct buffer, vùng nhớ thậm chí có thể đã được tái sử dụng cho dữ liệu kết nối khác. Lỗi này dễ xuất hiện dưới tải cao và không nhất thiết tái hiện trong test đơn giản.

### An toàn hơn: copy và chuyển ownership cho worker

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    final ByteBuf snapshot = msg.copy();

    try {
        businessExecutor.execute(() -> {
            try {
                process(snapshot);
            } finally {
                snapshot.release(); // Worker sở hữu snapshot sau submit.
            }
        });
    } catch (RejectedExecutionException rejected) {
        // Submit thất bại: worker không nhận ownership.
        snapshot.release();
        ctx.close(); // Chính sách overload minh họa.
    }

    // msg gốc được SimpleChannelInboundHandler auto-release.
}
```

Snippet giả định `businessExecutor` là executor có giới hạn, `process` được định nghĩa và **không giữ snapshot sau khi trả về**. Nếu `process` ném exception, `finally` vẫn release bản copy. Nếu executor từ chối task, thread caller release copy ngay. Nếu executor dừng và bỏ các task **đã nhận nhưng chưa chạy**, hệ thống vẫn cần chính sách cleanup cho những snapshot còn nằm trong queue; chỉ `shutdownNow()` và bỏ qua các `Runnable` trả về có thể gây leak.

### Copy không làm một ByteBuf tự động thread-safe

Nếu worker A và worker B cùng giữ **cùng một snapshot** và cả hai sửa bytes, vẫn có data race. Tính độc lập của copy chỉ so với **buffer nguồn** và các view không chia sẻ vùng lưu trữ với copy. Các lựa chọn:

- Mỗi worker có copy riêng nếu thực sự cần sửa bytes độc lập.
- Chỉ một worker sở hữu snapshot, chuyển quyền sở hữu rõ qua queue.
- Chuyển sang DTO bất biến hoặc `byte[]` chỉ đọc theo hợp đồng; tránh chia sẻ reference mutable.
- Dùng retain cho shared read-only buffer khi chấp nhận aliasing và quản lý lifetime phù hợp.

## 10. Snapshot nhỏ từ một buffer lớn: trade-off về memory retention

Giả sử decoder nhận buffer lớn 1 MiB, trong đó bạn chỉ cần 32 byte header để audit hoặc gửi tới worker.

```java
ByteBuf smallView = bigBuffer.retainedSlice(headerOffset, 32);
ByteBuf smallCopy = bigBuffer.copy(headerOffset, 32);
```

Cả hai mô tả 32 byte, nhưng khác memory ownership:

- **retainedSlice** có thể giữ vùng nhớ backing lớn của `bigBuffer` sống cho tới khi view được release. Không copy bytes, chi phí tạo view nhỏ; phù hợp khi lifetime ngắn và kích thước buffer không phải vấn đề.
- **copy** cấp phát vùng mới chứa 32 byte, cho phép backing storage lớn của nguồn được release theo vòng đời riêng. Có chi phí sao chép 32 byte, nhưng có thể giảm thời gian giữ một allocation lớn.
- Với pool/direct allocator, memory vẫn có thể nằm trong vùng pool sau khi release; “source có thể được release” **không đồng nghĩa** OS được trả ngay tất cả bộ nhớ, và cũng không đồng nghĩa bytes nhạy cảm bị xóa.

### Tại sao copy không phải lúc nào cũng giải phóng tổng bộ nhớ sớm?

Nếu một queue giữ 100.000 snapshot, mỗi snapshot 4 KiB, tổng vùng lưu trữ snapshot vẫn rất lớn, dù source có thể release sớm. Cần **giới hạn số job/bytes trong hàng đợi**, timeout và xử lý cancellation. Copy chỉ chuyển hình dạng ownership, không tự tạo backpressure.

### Quy tắc chọn nhanh

| Tình huống | Lựa chọn thường hợp lý |
| --- | --- |
| Parse frame ngay trong callback | Dùng buffer hiện tại, không copy nếu không cần |
| Chia header/body để xử lý ngay | `slice`/`readSlice` với ownership rõ |
| Gửi 16 byte snapshot ra một worker chậm | `copy(index,16)` hoặc `byte[]` độc lập |
| Giữ bản ghi nhỏ từ một buffer lớn | `copy` để tránh giữ backing memory lớn |
| Giao payload lớn, read-only, lifetime được kiểm soát | Retain/retained view có thể hiệu quả hơn, nhưng không được sửa đồng thời |
| Muốn sửa payload mà không làm thay đổi dữ liệu nguồn | `copy` |
| Cần gọi thư viện nhận `byte[]` | Tạo mảng riêng bằng `getBytes` |
| Message đã có DTO immutable | Truyền DTO, không tạo ByteBuf copy vô ích |

## 11. Ví dụ TCP Netty 4.x: echo bằng bản sao ByteBuf

Server sau dùng protocol **4-byte length-prefix big-endian**. Mỗi frame inbound có header length và payload. `LengthFieldBasedFrameDecoder` tách frame, sau đó `CopyEchoHandler` tạo bản `copy()` của payload rồi gửi bản copy ra outbound. `LengthFieldPrepender` gắn header mới cho response.

Ví dụ không chuyển công việc sang pool vì echo không blocking; mục đích là cho thấy **source inbound bị auto-release nhưng bản copy outbound vẫn hợp lệ**.

### 11.1. Quy ước giao thức

```text
Client request:
+-------------------------+----------------------------+
| 4-byte payload length BE | N bytes arbitrary payload  |
+-------------------------+----------------------------+

Server response:
+-------------------------+----------------------------+
| 4-byte payload length BE | Exact copy of payload      |
+-------------------------+----------------------------+
```

Payload là **bytes tùy ý**, không bắt buộc UTF-8. Nếu client gửi `00 00 00 04 50 49 4E 47`, server gửi lại đúng tám byte đó. Header length tính theo **bytes**, không theo Java `String.length()`.

### 11.2. Code server đầy đủ

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class CopyEchoServer {
    private static final int MAX_PAYLOAD_BYTES = 8192;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installChildPipeline(ch.pipeline());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Copy echo TCP server on port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Mỗi child sở hữu frame decoder có trạng thái riêng.
    static void installChildPipeline(ChannelPipeline p) {
        p.addLast("frameDecoder",
                 new LengthFieldBasedFrameDecoder(
                     MAX_PAYLOAD_BYTES + 4,
                     0,  // lengthFieldOffset
                     4,  // lengthFieldLength
                     0,  // lengthAdjustment
                     4)) // initialBytesToStrip
         .addLast("lengthPrefixEncoder",
                 new LengthFieldPrepender(4))
         .addLast("echo", new CopyEchoHandler());
    }

    static final class CopyEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf frame) {
            // Cấp phát một buffer sở hữu dữ liệu độc lập.
            // Copy hiện đang thuộc ownership của handler.
            ByteBuf independentCopy = frame.copy();

            // Bàn giao copy cho outbound pipeline.
            // KHÔNG release independentCopy sau khi write được bàn giao.
            ctx.writeAndFlush(independentCopy)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // frame gốc được SimpleChannelInboundHandler auto-release
            // khi channelRead0 trả về. Copy vẫn sống trong outbound.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Demo: đóng child khi frame/transport có lỗi.
            System.err.println("Client failed: " + cause);
            ctx.close();
        }
    }
}
```

### 11.3. Vì sao ví dụ cần đặt LengthFieldPrepender trước EchoHandler?

Inbound đi từ **HEAD → TAIL**:

```text
Transport TCP bytes → LengthFieldBasedFrameDecoder → CopyEchoHandler
```

Outbound do `CopyEchoHandler` gọi `ctx.writeAndFlush(ByteBuf)` bắt đầu ở **phía trước context hiện tại**, chạy ngược về HEAD:

```text
CopyEchoHandler
       ↓ ctx.writeAndFlush(independentCopy)
LengthFieldPrepender(4)
       ↓ prefix + payload
TCP transport
```

Nếu encoder ở sau `CopyEchoHandler`, `ctx.writeAndFlush` có thể bỏ qua nó. Lỗi này làm response thiếu header dù handler đã copy đúng payload.

### 11.4. Điều gì được release?

- Input `frame` đã được framing decoder bàn giao cho `SimpleChannelInboundHandler<ByteBuf>`.
- Khi callback `channelRead0` kết thúc, base handler auto-release input `frame` theo hợp đồng.
- `independentCopy` có nội dung không alias với `frame`; khi handler gọi `ctx.writeAndFlush`, quyền sở hữu của copy được chuyển cho Netty outbound.
- Handler **không** gọi `independentCopy.release()` sau `writeAndFlush`.
- Nếu test đọc ByteBuf từ outbound queue của EmbeddedChannel, **test** phải release buffer đó sau khi xác minh.

Server echo này copy từng payload nên có chi phí O(N) per message. Trong server echo tối ưu throughput, bạn có thể cân nhắc chuyển tiếp/retain inbound theo đúng ownership thay vì copy, nhưng phải đo và hiểu tương tác decoder/outbound.

## 12. EmbeddedChannel: kiểm thử source bị release, copy vẫn đúng

`EmbeddedChannel` chạy cùng logic decoder/handler/encoder trong bộ nhớ; không tạo TCP socket thật. Test dưới đây sử dụng cấu hình pipeline của `CopyEchoServer` và payload bị chia làm nhiều mảnh.

### 12.1. Test full pipeline với payload phân mảnh

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CopyEchoServerTest {
    @Test
    void sourceCanBeReleasedWhileOutboundCopyStaysValid() {
        EmbeddedChannel ch = new EmbeddedChannel();
        CopyEchoServer.installChildPipeline(ch.pipeline());

        try {
            // Hai byte đầu của header: chưa đủ frame.
            ByteBuf part1 = Unpooled.wrappedBuffer(
                new byte[] {0, 0});
            ch.writeInbound(part1);
            assertNull(ch.readOutbound());

            // Phần còn lại: length = 4 và payload "PING".
            ByteBuf part2 = Unpooled.wrappedBuffer(
                new byte[] {0, 4, 'P', 'I', 'N', 'G'});
            ch.writeInbound(part2);

            ByteBuf reply = ch.readOutbound();
            try {
                assertNotNull(reply);
                assertEquals(4, reply.readInt());
                assertEquals("PING",
                    reply.toString(StandardCharsets.UTF_8));
            } finally {
                if (reply != null) {
                    reply.release();
                }
            }

            // Business handler đã tiêu thụ message inbound.
            assertNull(ch.readInbound());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test chứng minh rằng khi input frame đã đi hết decoder/handler và được release theo hợp đồng, response copy có thể được Netty giữ ở outbound queue để test đọc và kiểm tra. Test **không** khẳng định kernel đã gửi packet TCP hay kiểm tra thời gian reclaim memory pool.

### 12.2. Test đơn vị: copy không alias nội dung hoặc refCnt

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ByteBufCopyIndependenceTest {
    @Test
    void copiedBufferSurvivesSourceRelease() {
        ByteBuf source = Unpooled.copiedBuffer(
            "ABC", StandardCharsets.US_ASCII);
        ByteBuf copied = source.copy();

        try {
            assertEquals(1, source.refCnt());
            assertEquals(1, copied.refCnt());

            source.setByte(0, 'X');
            assertEquals("XBC",
                source.toString(StandardCharsets.US_ASCII));
            assertEquals("ABC",
                copied.toString(StandardCharsets.US_ASCII));

            copied.setByte(1, 'Y');
            assertEquals("AYC",
                copied.toString(StandardCharsets.US_ASCII));
            assertEquals("XBC",
                source.toString(StandardCharsets.US_ASCII));

            source.release();

            assertEquals(0, source.refCnt());
            assertEquals(1, copied.refCnt());
            assertEquals("AYC",
                copied.toString(StandardCharsets.US_ASCII));
        } finally {
            if (source.refCnt() > 0) {
                source.release();
            }
            if (copied.refCnt() > 0) {
                copied.release();
            }
        }
    }

    @Test
    void copyUsesReadableRegionAndDoesNotMoveReaderIndex() {
        ByteBuf source = Unpooled.copiedBuffer(
            "HEADbody", StandardCharsets.US_ASCII);
        source.readerIndex(4);

        ByteBuf readable = source.copy();
        ByteBuf header = source.copy(0, 4);

        try {
            assertEquals(4, source.readerIndex());
            assertEquals("body",
                readable.toString(StandardCharsets.US_ASCII));
            assertEquals("HEAD",
                header.toString(StandardCharsets.US_ASCII));
            assertEquals(0, readable.readerIndex());
            assertEquals(4, readable.writerIndex());
        } finally {
            header.release();
            readable.release();
            source.release();
        }
    }
}
```

Lưu ý: kiểm tra `refCnt` sau release trong test chỉ để xác nhận vòng đời; **không truy cập dữ liệu của buffer đã release**. Cần release từng copy vì chúng độc lập với nguồn.

### 12.3. Test so sánh slice và copy

```java
@Test
void sliceSharesBytesButCopyDoesNot() {
    ByteBuf original = Unpooled.copiedBuffer(
        "HELLO", StandardCharsets.US_ASCII);
    ByteBuf view = original.slice(0, 5);
    ByteBuf copy = original.copy();

    try {
        original.setByte(0, 'Z');
        assertEquals((int) 'Z', (int) view.getUnsignedByte(0));
        assertEquals((int) 'H', (int) copy.getUnsignedByte(0));
    } finally {
        // view không retained; không release riêng view.
        original.release();
        copy.release();
    }
}
```

Đây là method test độc lập; đặt trong class test với import JUnit/Netty tương ứng. Test này không chứng minh toàn bộ các dạng pooled derived buffer có refCnt giống nhau, mà chứng minh **aliasing nội dung** của slice so với **độc lập nội dung** của copy.

### 12.4. Khi nào test cần socket TCP thật?

`EmbeddedChannel` không mô phỏng chính xác:

- NIO selector/epoll/kqueue và các thời điểm callback ở nhiều EventLoop;
- Kernel send/receive buffers, packetization và partial write;
- Mối quan hệ giữa slow consumer, backpressure và pending writes;
- TLS handshake, mã hóa/giải mã và các bước copy thêm;
- Hành vi GC/pool/NUMA khi tải lớn.

Vì thế nên thêm integration test với server/client TCP thật, payload nhị phân và Unicode, client gửi frame bị chia mảnh, client đọc chậm, nhiều kết nối đồng thời và shutdown giữa lúc đang có write pending.

## 13. Mẫu offload đầy đủ về ownership: snapshot → worker → EventLoop

Đối với công việc CPU tốn thời gian hoặc I/O blocking, cách xử lý an toàn là **copy input trước khi callback kết thúc**, giao ownership bản copy cho worker, release copy trong worker rồi **post kết quả độc lập** về EventLoop. Mục sau đây là ví dụ class có thể tích hợp vào pipeline đã lắp framing và length encoder.

Dùng `ThreadPoolExecutor` có hàng đợi hữu hạn để không giữ vô hạn snapshot. Bài toán minh họa: worker tính tổng các giá trị byte không dấu của một frame và trả một chuỗi `SUM:<number>` dưới dạng payload UTF-8 được định khung length-prefix.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

public final class AsyncSnapshotSumHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final ThreadPoolExecutor workers;

    public AsyncSnapshotSumHandler(ThreadPoolExecutor workers) {
        this.workers = workers;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                ByteBuf frame) {
        // frame inbound sẽ được auto-release sau callback.
        ByteBuf snapshot = frame.copy();

        try {
            workers.execute(() -> {
                final long sum;
                try {
                    long accumulator = 0;
                    int start = snapshot.readerIndex();
                    int len = snapshot.readableBytes();

                    for (int i = 0; i < len; i++) {
                        accumulator +=
                            snapshot.getUnsignedByte(start + i);
                    }
                    sum = accumulator;
                } finally {
                    // Worker đã kết thúc dùng vùng nhớ copy.
                    snapshot.release();
                }

                // Kết quả String không dùng reference counting.
                final String response = "SUM:" + sum;
                try {
                    ctx.executor().execute(() -> {
                        if (!ctx.channel().isActive()) {
                            return;
                        }

                        ByteBuf bytes = Unpooled.copiedBuffer(
                            response, StandardCharsets.UTF_8);

                        // LengthFieldPrepender phải đứng trước
                        // handler này trong child pipeline.
                        ctx.writeAndFlush(bytes).addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
                    });
                } catch (RejectedExecutionException stopping) {
                    // EventLoop có thể đang shutdown.
                    // Snapshot đã release; String để GC quản lý.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // Không enqueue => worker chưa nhận ownership.
            snapshot.release();
            ctx.close(); // Overload policy của ví dụ.
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        ctx.close();
    }
}
```

**Giới hạn cố ý của ví dụ:**

- Cần khởi tạo `ThreadPoolExecutor` **bounded**, đưa vào constructor khi thêm handler cho child; không dùng executor với hàng đợi vô hạn.
- Đây là ví dụ `ByteBuf.copy()` trong worker, **không bắt buộc** phải sử dụng ByteBuf để tính tổng bytes. Một `byte[]` độc lập được tạo bằng `getBytes` có thể đơn giản hơn nếu worker không cần API Netty.
- Nếu công việc worker ném exception trong quá trình tính, `finally` vẫn release snapshot, nhưng đoạn minh họa **chưa triển khai error-response cho job thất bại**; ứng dụng production cần completion/error policy và metric riêng.
- Nếu `shutdownNow()` trả về các `Runnable` chưa chạy, cần **hủy và release mọi snapshot đang được giữ trong những task đó**, hoặc thiết kế worker task có hàm cleanup/idempotency. Không được lặng lẽ bỏ queue, làm leak direct memory.
- Job đã chạy nhưng Channel đóng trước lúc trả kết quả: callback kiểm tra `isActive()`; buffer snapshot đã release, response String được GC quản lý.
- Nếu EventLoop từ chối completion vì shutdown, không tạo một ByteBuf outbound trước khi biết đã vào đúng callback; cách này tránh nhánh rejection giữ ByteBuf chưa bàn giao.
- Thứ tự response không được bảo đảm nếu nhiều worker tính xong khác thứ tự request. Protocol đòi ordering phải có request ID, serial queue hoặc reorder có giới hạn.
- Nếu executor từ chối do queue đầy, đóng Channel chỉ là một chính sách demo. Production có thể trả lỗi overload, pause read, timeout hoặc giảm tốc producer theo hợp đồng.

### Thread ownership vẫn quan trọng

`copy()` bảo đảm vùng bytes riêng, nhưng **không biến state riêng của handler thành thread-safe**. Worker trong ví dụ chỉ đọc snapshot và tính sum. Nó không sửa `Channel`/session mutable; việc kiểm tra active và ghi phản hồi diễn ra trên `ctx.executor()`.

Đối với handler có custom `EventExecutorGroup`, `ctx.executor()` có thể không trùng `channel.eventLoop()`. Hãy đưa cập nhật state về executor thật sự sở hữu callback/state, không mặc định `EventLoopGroup.next()` nào cũng phù hợp.

## 14. Chọn copy theo loại buffer và allocator

Netty thường dùng `ByteBufAllocator` như `PooledByteBufAllocator` để quản lý bộ nhớ, có thể cấp phát heap hoặc direct buffer. Ví dụ:

```java
ByteBuf direct = ctx.alloc().directBuffer(1024);
ByteBuf heap = ctx.alloc().heapBuffer(1024);
```

`ctx` giả định đang ở một handler Netty. Cả hai buffer phải được release nếu code còn sở hữu chúng và chưa bàn giao. `copy()` trả về một ByteBuf mới theo semantics của implementation/allocator; **đừng giả định loại heap/direct hoặc pooled/unpooled của bản copy luôn giống một quy tắc cố định trên mọi nguồn và phiên bản**. Nếu loại memory là yêu cầu kỹ thuật, đo/kiểm tra `isDirect()` và cấp phát tường minh bằng allocator phù hợp rồi chép bytes.

### Copy có thể đắt hơn view vì sao?

Copy thường cần:

1. Cấp phát một buffer khác hoặc lấy vùng trống từ pool.
2. Đọc các bytes cần copy.
3. Ghi bytes sang vùng đích.
4. Quản lý reference count/metadata mới.
5. Sau đó release bản copy đúng thời điểm.

Với payload kích thước N, chi phí chép nội dung có bậc O(N). Một `slice`/`duplicate` không sao chép payload nên thường chỉ cần tạo view/metadata; tuy nhiên nó buộc vòng đời backing storage ràng buộc với dữ liệu được chia sẻ.

### Direct memory và copy

Một bản copy có thể giúp tránh giữ backing allocation lớn nhưng cũng tạo thêm áp lực direct memory/pooled allocator. Nếu không release đúng, direct memory tăng và có thể gây `OutOfDirectMemoryError` hoặc lỗi cấp phát khác, dù heap trông vẫn ổn.

Không suy rằng “dùng direct ByteBuf thì zero-copy” cho toàn bộ hệ thống. TLS, compression, serialization, JNI hoặc chuyển heap/direct có thể tạo những lần copy khác. `copy()` chủ động tạo một **memory copy**, khác với những kỹ thuật zero-copy hướng tới giảm sao chép.

## 15. Hiệu năng: đo khi nào copy hợp lý

Câu hỏi thực tế không phải “copy nhanh hay chậm” chung chung, mà là **có cần độc lập nội dung/lifetime không**, và nếu cần thì copy vào đâu.

| Workload | Có thể phù hợp với | Điều phải đo |
| --- | --- | --- |
| Parse request ngắn đồng bộ | Không copy; đọc trực tiếp frame | CPU/allocations và độ trễ EventLoop |
| Audit 32-byte header ngoài thread | `copy(index,32)` hoặc mảng nhỏ | Chi phí cấp phát, queue memory |
| Gửi file/stream lớn | Giữ view/transfer có kiểm soát khi phù hợp | Memory retention, throughput, TLS |
| Worker cần đọc payload 4 KiB sau callback | `copy()` hoặc mảng mới | Throughput, CPU, GC/direct mem |
| Worker sửa payload độc lập với socket buffer | `copy()` | Tính đúng, chi phí sao chép |
| Nhiều worker chỉ đọc cùng payload lớn | Retain read-only hoặc immutable snapshot tùy ownership | Contention, memory hold time, cancellation |
| Kết nối chậm, queue outbound lớn | Backpressure trước, rồi xét tối ưu copy | Pending bytes, p99, max memory |

### Benchmark có kiểm soát

1. Tạo các payload đại diện: 64 B, 1 KiB, 8 KiB, 64 KiB; xác định heap/direct, pooled/unpooled.
2. Đo ít nhất hai chính sách có semantics đúng: `copy` và `retainedSlice` nếu bài toán cho phép shared read-only; đừng so sánh hai phương án **không tương đương an toàn** như thể chúng thay thế trực tiếp.
3. Quan sát throughput, p95/p99 latency, CPU user/system, allocations, direct memory, GC, queue length và lỗi refCnt.
4. Đo cả khi worker xử lý ngay và khi worker bị chậm: **lifetime của source** có thể ảnh hưởng tổng memory footprint hơn chi phí copy.
5. Giữ số Channel, rate, kích thước frame, TLS và cấu hình allocator giống nhau; chạy nhiều lần sau warm-up.
6. Đảm bảo test đóng Channel, release buffer và không leak; benchmark nhanh nhưng sai ownership không phải tối ưu.

### Không kết luận chỉ từ số lần copy

Một ứng dụng giảm copy từ 2 xuống 1 lần/message nhưng giữ một buffer 1 MiB trong queue suốt vài giây có thể tiêu tốn nhiều memory hơn phương án copy 32-byte snapshot rồi release source sớm. Ngược lại, copy mọi payload 1 MiB chỉ để đọc một checksum có thể làm tăng memory bandwidth/CPU không cần thiết. Quyết định dựa vào **kích thước, thời gian giữ dữ liệu và yêu cầu bất biến**.

## 16. TLS, UDP và an toàn dữ liệu

### TLS trên pipeline TCP

Nếu child pipeline có `SslHandler`, dữ liệu encrypted TCP được giải mã thành plaintext ByteBuf rồi chuyển vào application decoder. Copy plaintext để đưa sang worker tạo một snapshot độc lập, nhưng **snapshot chứa dữ liệu nhạy cảm thật**.

- Giới hạn những gì cần copy; không sao chép token/password nếu không cần.
- Không ghi toàn bộ ByteBuf copy vào log.
- Sau release, vùng nhớ pooled có thể được tái sử dụng; **release không đồng nghĩa zeroize bảo mật**.
- TLS record boundaries không trùng ranh giới message ứng dụng. Vẫn dùng framing nếu protocol yêu cầu.
- Một bản copy trên application layer không loại bỏ chi phí mã hóa/giải mã TLS hoặc đảm bảo dữ liệu được bảo mật khi đặt vào cache/audit queue.

### UDP và DatagramPacket

UDP đưa thông điệp theo datagram có ranh giới, thường dưới dạng `DatagramPacket` có nội dung `ByteBuf` và địa chỉ nguồn/đích. Nếu cần giữ payload sau khi inbound handler trả về:

```java
ByteBuf independentPayload = packet.content().copy();
```

`packet` ở đây là `io.netty.channel.socket.DatagramPacket` do handler nhận; API copy áp dụng cho **content bytes**, không tự sao chép metadata địa chỉ/timestamp hoặc tạo một `DatagramPacket` mới. Nếu cần sender/recipient, lưu lại giá trị metadata thích hợp.

`DatagramPacket` là message reference-counted theo nội dung; nếu handler tự release packet sau khi copy, bản `independentPayload` vẫn có dữ liệu, nhưng nó cần được release bởi bên sở hữu sau. UDP không có TCP receive-window flow control; queue không tiêu thụ kịp có thể dẫn đến packet drops.

### Snapshot dữ liệu không đồng nghĩa tính toàn vẹn nghiệp vụ

Một bản copy độc lập bảo vệ khỏi **sửa đổi không mong muốn do aliasing buffer**, nhưng không:

- Kiểm tra dữ liệu đến có hợp lệ hay đã được xác thực;
- Cung cấp checksum/signature;
- Bảo đảm thread an toàn nếu nhiều thread sửa chính copy;
- Bảo đảm response đã đến client;
- Bảo đảm data đã được mã hóa khi giữ trong RAM/queue.

Với dữ liệu nhạy cảm cần chính sách retention và xóa theo yêu cầu riêng ngoài semantics `ByteBuf.release()`.

## 17. Backpressure: copy không tự giới hạn số dữ liệu đang chờ

Giả sử mỗi request có payload 8 KiB, và mỗi request được `copy()` sang worker queue. Với 10.000 jobs chờ, riêng các bản snapshot đã chiếm khoảng **80.000 KiB (~78 MiB)** dữ liệu, chưa tính overhead allocator, object, executor và các hàng đợi khác. Đây chỉ là phép tính tải danh nghĩa, không phải số memory thực đo.

```mermaid
flowchart LR
    K["TCP receive buffer"] --> D["Netty framing decoder"]
    D --> C["copy() snapshot"]
    C --> Q["Bounded worker queue"]
    Q --> W["Worker xử lý + release"]
    W --> E["EventLoop response"]
    E --> O["Outbound buffer / slow peer"]
```

Cần ít nhất:

- Giới hạn frame (`LengthFieldBasedFrameDecoder` hoặc cơ chế tương đương).
- Giới hạn số công việc in-flight theo Channel/user/toàn server.
- `ThreadPoolExecutor`/business queue hữu hạn hoặc mô hình async có hạn mức.
- Nhánh reject/timeout/cancel có **cleanup snapshot** rõ ràng.
- Chính sách `AUTO_READ=false` hoặc pause/resume khi downstream không còn capacity, nhưng không giả định một `read()` chỉ tạo một request.
- Theo dõi `Channel.isWritable()` và `WRITE_BUFFER_WATER_MARK` cho outbound; tín hiệu này khác với năng lực business queue.
- Không giữ vô hạn ByteBuf trong các task bị kẹt khi client đóng.

### Hai loại rò rỉ cần phân biệt

**Leak reference count:** Một snapshot chưa được release sau khi không còn ai cần, làm vùng nhớ không được trả về allocator đúng hạn.

**Retention hợp lệ nhưng quá lâu:** Snapshot vẫn được giữ đúng ownership trong queue, nhưng số lượng quá lớn. Leak detector có thể không báo lỗi vì reference count vẫn hợp lệ; hệ thống vẫn có thể hết memory.

Cả hai cần được quan sát. Chỉ sửa các lời gọi `release()` không giải quyết retention do queue quá sâu.

## 18. Những sai lầm thường gặp

| Sai lầm | Tại sao sai? | Cách sửa |
| --- | --- | --- |
| Tưởng `slice()` là copy | Slice chia sẻ bytes với source | Dùng `copy()` khi cần snapshot độc lập |
| Tưởng `retainedSlice()` là snapshot | Retain giữ lifetime, không tách dữ liệu | Phân biệt ownership và tính bất biến bytes |
| Nghĩ `copy()` copy toàn bộ `capacity()` | Nó copy vùng readable hiện tại | Dùng `copy(index,length)` nếu cần vùng cụ thể |
| Tưởng `copy()` làm tăng `readerIndex` | Nó không đọc tuần tự | Dùng `readBytes(length)` nếu muốn consume nguồn |
| Dùng `array()` như mảng độc lập | Có thể là backing array dùng chung hoặc không hỗ trợ | Tạo `byte[]` mới với `getBytes` |
| Giữ `ByteBuf` inbound để worker dùng sau callback | Auto-release làm buffer không còn hợp lệ | Copy/retain có ownership đúng |
| Copy rồi không release | Bản copy có vòng đời riêng | Release ở finally hoặc chuyển ownership đúng |
| Release copy ngay sau `ctx.writeAndFlush(copy)` | Netty đã nhận ownership outbound | Không release sau khi bàn giao |
| Release cả source và view slice không retained | Có thể giảm cùng refCnt hai lần | Chỉ release đúng owner/reference |
| Tưởng copy là immutable | Copy vẫn có thể bị sửa | Không chia sẻ copy mutable giữa thread |
| Dùng `retainedDuplicate` rồi cho thread khác sửa bytes | Hai view vẫn alias nội dung | Tạo bản copy riêng nếu cần sửa |
| Copy mọi frame trước khi parse đồng bộ | Tăng CPU/allocations vô ích | Chỉ copy ở ranh giới lifetime/mutation cần thiết |
| Đóng worker pool bằng `shutdownNow()` mà bỏ queued tasks | Các snapshot trong task chưa chạy bị giữ/leak | Dọn queue/task ownership khi hủy |
| Bật TLS rồi log snapshot plaintext | Rò rỉ dữ liệu nhạy cảm | Thu thập tối thiểu, cấm logging secrets |
| Chỉ giới hạn frame size, không giới hạn số copy | Queue vẫn có thể ăn hết memory | Quota in-flight/queue/bytes |
| Dùng EmbeddedChannel để chứng minh TCP delivery | Không có socket thật | Thêm integration test |
| Mong release làm zeroize vùng nhớ | Release không có hợp đồng xóa bí mật | Chính sách dữ liệu nhạy cảm riêng |

### Bảng quyết định ngắn

| Câu hỏi | Nếu trả lời “có” | Hướng thiết kế |
| --- | --- | --- |
| Cần dùng dữ liệu sau khi source callback kết thúc? | Có | Copy hoặc retain theo ownership |
| Dữ liệu có thể bị một bên sửa trong lúc bên kia dùng? | Có | **Copy** trước khi chia sẻ |
| Chỉ cần một vùng rất nhỏ từ source lớn? | Có | Cân nhắc `copy(index,length)` |
| Phần mềm ngoài Netty yêu cầu mảng Java? | Có | `byte[]` riêng từ `getBytes` |
| Dữ liệu chỉ đọc tức thời trên cùng EventLoop? | Có | Thường không cần copy |
| Payload rất lớn và chỉ đọc, lifetime ngắn? | Có | Cân nhắc retained view và đo memory |
| Worker queue có thể đầy/hủy job? | Có | Release copy ở reject/cancel/cleanup |
| Kết quả phải gửi đi sau khi source release? | Có | Copy hoặc transfer ownership hợp lệ |

## 19. Bài tập thực hành

### Bài A — Dự đoán indices

Một buffer chứa `"HEADpayload"` có `readerIndex=4` và `writerIndex=11`.

1. `source.copy()` chứa chuỗi gì?
2. `source.copy(0,4)` chứa chuỗi gì?
3. `copy()` có làm thay đổi readerIndex nguồn không?
4. `readBytes(4)` khác với `copy(0,4)` ở những điểm nào?
5. Sau khi source release, bản copy nào còn được sử dụng?

Viết test cụ thể bằng `Unpooled.copiedBuffer` để xác minh.

### Bài B — So sánh các view

Tạo `original` từ `"NETTY"`. Tạo lần lượt `slice(1,3)`, `retainedSlice(1,3)` và `copy(1,3)`. Thay đổi byte index 1 của original khi mọi đối tượng vẫn còn hợp lệ, rồi mô tả:

- Đối tượng nào thấy thay đổi?
- Đối tượng nào có vùng bytes độc lập?
- Cần release reference nào và không được double-release object nào?
- Tại sao retained view không bảo đảm “snapshot immutable”?

Thực hành với cleanup tách bạch, không truy cập view sau khi backing source đã bị giải phóng.

### Bài C — Offload an toàn

Viết `SimpleChannelInboundHandler<ByteBuf>` chuyển mỗi payload sang worker tính checksum. Thử ba cách:

1. Giao trực tiếp `msg` cho worker (cố tình sai trong test);
2. `retain()` source và release trên worker;
3. `copy()` rồi release copy trên worker.

So sánh thời gian sống, khả năng sửa bytes từ thread khác và nguy cơ leak. Chỉ dùng cách sai trong test cô lập, không đưa vào production.

### Bài D — Test snapshot sau source release

Dùng `ByteBufCopyIndependenceTest`:

- Sửa source và xác nhận copy không đổi.
- Sửa copy và xác nhận source không đổi.
- Release source, đọc copy thành công.
- Release copy; xác minh cleanup.
- Thử `copy(index,length)` với chỉ số hợp lệ và trường hợp vượt biên.

### Bài E — Memory retention

Tạo một buffer lớn và giữ 32 byte của nó bằng `retainedSlice` trong một task async. Sau đó thử cùng logic bằng `copy(index,32)`. Thu metrics memory với direct/pooled buffer và thay đổi thời gian task nằm trong queue. Giải thích vì sao bản slice nhỏ có thể khiến vùng backing lớn tồn tại lâu, trong khi copy có thể làm thay đổi memory profile.

### Bài F — TCP integration và backpressure

Dùng server `CopyEchoServer`, mở nhiều TCP clients gửi payload 8 KiB, kết nối đọc chậm hoặc đóng giữa chừng. Đo:

- Throughput và p95/p99 latency;
- Pending outbound bytes và `isWritable()`;
- Direct memory, GC và leak detection;
- Số frame decode thành công, số kết nối đóng;
- Mức chênh khi thay copy bằng cơ chế chuyển ownership an toàn.

Không kết luận chỉ từ throughput; phải xác nhận response bytes đúng và buffer không leak.

### Câu hỏi tự đánh giá

1. `ByteBuf.copy()` sao chép phần nào của source?
2. `copy(index,length)` có phụ thuộc readerIndex hiện tại không?
3. `copy()` có tăng readerIndex nguồn không?
4. `slice` và `copy` khác nhau thế nào về nội dung và memory ownership?
5. `retainedDuplicate` có ngăn source sửa nội dung được không?
6. Vì sao `source.array()` không phải giải pháp tạo snapshot chung cho mọi ByteBuf?
7. `getBytes` vào `byte[]` mới khác gì so với `readBytes(byte[])`?
8. Sau khi release source, vì sao copy thường vẫn hợp lệ?
9. Vì sao phải release bản copy riêng?
10. Với `SimpleChannelInboundHandler<ByteBuf>`, callback trả về thì input thường ra sao?
11. Khi nào transfer copy cho worker, ai chịu trách nhiệm release?
12. Tại sao `shutdownNow()` có thể tạo leak khi queued tasks giữ snapshot?
13. Khi nào `retainedSlice` tiết kiệm hơn copy? Nó có thể giữ memory lớn lâu hơn vì sao?
14. Vì sao copy không giải quyết vấn đề nhiều worker cùng sửa chính copy?
15. `EmbeddedChannel` chứng minh điều gì và không kiểm thử được TCP/TLS thực ở đâu?
16. Nếu outbound write đã nhận copy, handler có được release ngay không?
17. Tại sao TLS plaintext snapshot là dữ liệu cần bảo vệ?
18. Những giới hạn nào nên đặt trước khi copy hàng nghìn frame vào business queue?

## 20. Ghi nhớ

**`ByteBuf.copy()` tạo dữ liệu byte độc lập từ vùng đang đọc được; `copy(index,length)` tạo một bản sao độc lập của vùng chỉ định.** Bản sao không alias với nguồn, có vòng đời quản lý riêng và thường không di chuyển readerIndex của nguồn. Trái lại, `slice`, `duplicate` và các biến thể `retained` chia sẻ backing bytes; retain giúp quản lý lifetime, **không tạo snapshot dữ liệu**. Copy phù hợp khi cần giữ nội dung ổn định qua callback, release nguồn hoặc bàn giao dữ liệu sang worker có yêu cầu không alias, nhưng phải trả giá cấp phát và chép bytes. Thiết kế Netty đúng phải quản lý **ownership và release ở mọi nhánh**, giới hạn hàng đợi/in-flight, tránh chặn EventLoop, đồng thời kiểm thử nội dung/readerIndex/refCnt bằng `EmbeddedChannel` và kiểm tra transport thật bằng integration test.

