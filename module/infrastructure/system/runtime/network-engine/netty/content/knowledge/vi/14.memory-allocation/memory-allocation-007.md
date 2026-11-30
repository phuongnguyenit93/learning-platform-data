# Dung lượng buffer, phân mảnh và chi phí giữ buffer lớn

Trong chương **Cấp phát bộ nhớ** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, hiệu năng của TCP/UDP server không chỉ phụ thuộc vào số thread `EventLoop` hay tốc độ codec. Một ứng dụng có thể có rất ít byte dữ liệu *đang sử dụng* nhưng lại giữ một lượng lớn heap/direct memory vì chọn buffer quá rộng, mở rộng capacity không kiểm soát, giữ các view/slice quá lâu hoặc tích tụ message trong các hàng đợi bất đồng bộ.

Ba câu hỏi thường bị trộn lẫn là:

1. **Dung lượng logic:** một `ByteBuf` có bao nhiêu byte *đọc được*, bao nhiêu byte *có thể ghi*, và `capacity()` hiện tại là bao nhiêu?
2. **Chi phí cấp phát:** allocator có thể phải dành nhiều vùng nhớ hơn dung lượng logic do pooling, size class, căn chỉnh, chunk và bộ nhớ dự phòng.
3. **Chi phí giữ sống:** một reference nhỏ như `retainedSlice(0, 32)` có thể kéo dài vòng đời của **vùng nhớ lớn** mà nó tham chiếu, dù bản thân message chỉ còn 32 byte có ích.

> **Điểm cốt lõi:** Đừng dùng riêng `readableBytes()` hay `refCnt()` để suy ra bộ nhớ thực tế đã được trả cho hệ thống. Hãy quan sát thêm **capacity, cách allocator quản lý backing memory, số buffer đang giữ, thời gian sống và tổng ngân sách byte đang chờ**.

Bài học gắn với mục tiêu của dịch vụ **RUNTIME_NETWORK_ENGINE_NETTY**: xây client/server mạng bất đồng bộ, xử lý `ChannelPipeline`, codec, `ByteBuf` và reference counting, đồng thời biết dùng backpressure, TLS, kiểm thử `EmbeddedChannel` và **không chặn EventLoop**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `readerIndex`, `writerIndex`, `readableBytes`, `capacity`, `maxCapacity` và dung lượng allocator thật sự giữ.
2. Giải thích internal fragmentation, external fragmentation, memory retention và sự khác nhau giữa **cấp phát nhiều** với **rò rỉ bộ nhớ**.
3. Hiểu khái quát `PooledByteBufAllocator`, `UnpooledByteBufAllocator`, heap/direct buffer và các size classes mà không phụ thuộc vào tham số nội bộ của một phiên bản cụ thể.
4. Phân tích vì sao retained slice/duplicate nhỏ có thể **giữ sống parent allocation** lớn.
5. So sánh `retainedSlice()`, `copy()`, `capacity(int)` và `CompositeByteBuf` về chi phí bộ nhớ, copy và vòng đời.
6. Đặt giới hạn kích thước frame, inflight byte, số task và pending outbound data cho TCP server.
7. Đo và giải thích đúng các allocator metrics; tránh coi mức memory sau `release()` không giảm ngay là bằng chứng leak.
8. Viết và kiểm thử các ví dụ Netty 4.x cho cả **view giữ vùng nhớ** và **copy tách vùng nhớ**.

## 2. Dung lượng nhìn từ ByteBuf: bốn đại lượng không đồng nghĩa

Một `ByteBuf` cung cấp các chỉ số quan trọng:

- `capacity()`: dung lượng logic hiện thời của buffer.
- `maxCapacity()`: giới hạn tăng capacity của **buffer đó**, không phải hạn mức toàn ứng dụng.
- `readerIndex()`: byte tiếp theo sẽ được đọc bằng thao tác đọc tương đối.
- `writerIndex()`: giới hạn của vùng đã ghi và đọc được.
- `readableBytes() = writerIndex - readerIndex`.
- `writableBytes() = capacity - writerIndex`.

```text
ByteBuf (đơn vị byte)
0                  readerIndex          writerIndex             capacity
|-----------------------|======================|------------------------|
        đã đọc                readable                writable

                        capacity ≤ maxCapacity
             (maxCapacity không phải memory budget của server)
```

Ví dụ:

```java
ByteBuf b = ctx.alloc().buffer(1024, 8192);
try {
    b.writeBytes(new byte[200]);
    b.skipBytes(150);

    System.out.println(b.capacity());      // 1024 (logic ban đầu).
    System.out.println(b.maxCapacity());   // 8192.
    System.out.println(b.readerIndex());   // 150.
    System.out.println(b.writerIndex());   // 200.
    System.out.println(b.readableBytes()); // 50.
    System.out.println(b.writableBytes()); // 824.
} finally {
    b.release();
}
```

Trong ví dụ, chỉ **50 byte đọc được** nhưng `capacity` vẫn 1024 byte. Nếu một thư viện giữ reference tới buffer này, không thể tính chi phí giữ theo 50 byte duy nhất.

**Lưu ý:** Với pooled buffer, kích thước backing allocation có thể được làm tròn theo size class; `capacity()` là kích thước logic mà buffer báo cho caller, không phải phép đo đầy đủ mức memory allocator đã dành. Các implementation có thể khác nhau; không giả định `capacity()` luôn bằng kích thước allocation vật lý.

### 2.1. Đã đọc hết không có nghĩa đã trả bộ nhớ

```java
ByteBuf b = ctx.alloc().buffer(4096);
b.writeBytes(payload);
b.skipBytes(b.readableBytes());

System.out.println(b.readableBytes()); // 0
System.out.println(b.capacity());      // Capacity vẫn tồn tại.
```

Code trên là đoạn trích; `payload` giả định có kích thước phù hợp, và caller vẫn phải `release()` khi không còn dùng buffer.

Việc `readerIndex == writerIndex` chỉ cho biết không còn byte đang chờ đọc. Buffer vẫn được giữ, có thể mang capacity lớn và các reference hoặc view khác vẫn đang sống. `clear()` đặt lại chỉ số, **không release bộ nhớ**. Tương tự, `discardReadBytes()` có thể sắp xếp lại nội dung và chỉ số, nhưng **không tự là lời hứa giảm capacity về mức nhỏ nhất**.

### 2.2. `maxCapacity` không phải hạn mức an toàn cho dữ liệu từ mạng

`ctx.alloc().buffer(1024, 8 * 1024 * 1024)` cho phép một buffer tăng tới giới hạn lớn theo API. Nó **không** áp hạn mức cho:

- Tổng số buffer đang sống của các Channel.
- Tổng pending outbound bytes.
- Task/queue của business executor.
- Buffer của TLS, decoder cumulation hoặc socket kernel.
- Số connection và số request đồng thời.

Cần có **quota ở cấp request, Channel và toàn ứng dụng**. Đặt `maxCapacity` nhỏ có thể giúp ngăn tăng trưởng của *một buffer* nhưng không thay thế giới hạn tổng hệ thống.

## 3. Cấp phát thực tế: heap, direct, pooled và unpooled

Netty có hai hướng memory quan trọng:

| Phân loại | Đặc điểm | Ảnh hưởng cần đo |
| --- | --- | --- |
| **Heap ByteBuf** | Backing data nằm trong Java heap hoặc cấu trúc liên quan heap | GC pressure, heap occupancy, copy đến native I/O tùy đường đi |
| **Direct ByteBuf** | Backing data ở off-heap/native memory theo cách của implementation | Direct memory, RSS, vòng đời reference và nguy cơ lỗi ngoài heap |
| **Pooled allocator** | Tái sử dụng vùng nhớ từ cấu trúc allocator | Ít allocation churn hơn; có memory giữ lại để tái dùng |
| **Unpooled allocator** | Cấp phát mà không áp dụng cơ chế pool tái sử dụng của Netty cho vùng tương ứng | Chi phí tạo/hủy nhiều lần; memory vẫn có thể chịu quản lý của JVM/OS |

Một số API quan trọng:

```java
ByteBufAllocator allocator = ctx.alloc();

ByteBuf heap = allocator.heapBuffer(1024);
ByteBuf direct = allocator.directBuffer(1024);
ByteBuf preferred = allocator.buffer(1024);

try {
    System.out.println(heap.isDirect());   // false với heapBuffer.
    System.out.println(direct.isDirect()); // true với directBuffer.
    System.out.println(preferred.isDirect()); // Phụ thuộc allocator.
} finally {
    preferred.release();
    direct.release();
    heap.release();
}
```

Đây là minh họa; phải import `io.netty.buffer.ByteBuf` và `ByteBufAllocator`. `buffer(...)` thường tôn trọng lựa chọn preferred direct/heap của allocator, nên **không cứng hóa kết luận mọi lệnh `buffer()` đều cấp direct**.

### 3.1. Không đồng nhất direct memory với Java heap

Direct buffer có thể tạo áp lực **ngoài Java heap**, nhưng vẫn cần những object wrapper ở Java heap. Vì vậy một ứng dụng có `heapUsed` thấp vẫn có thể tăng RSS hoặc gặp vấn đề về direct memory do những buffer giữ lâu.

Ngược lại, vùng pooled đã được deallocate về **allocator pool** chưa chắc được trả về ngay cho OS. Java garbage collector cũng không phải cơ chế quản lý vòng đời chính của những `ByteBuf` reference-counted. Hãy xét **heap, direct, native allocations, memory pool caching và kernel buffers** như những phần khác nhau của tổng footprint.

### 3.2. Pooling là tái sử dụng, không phải bộ nhớ miễn phí

`PooledByteBufAllocator` quản lý các vùng cấp phát để giảm chi phí tạo và hủy byte storage lặp lại. Tùy phiên bản và cấu hình, nó dùng các đơn vị quản lý như arena, chunk, page, size classes và thread-local caches.

```mermaid
flowchart TB
    ALLOC["PooledByteBufAllocator"] --> ARENA["Các arena heap/direct"]
    ARENA --> CHUNK["Các chunk/vùng cấp phát lớn"]
    CHUNK --> BLOCK["Vùng phân bổ cho ByteBuf"]
    BLOCK --> A["ByteBuf A, logical capacity"]
    BLOCK --> B["ByteBuf B, logical capacity"]
    CHUNK --> FREE["Các phần đang rảnh/có thể tái dùng"]
    ARENA --> CACHE["Caches cho đường cấp phát thường gặp"]
```

Sơ đồ là **khái niệm**, không bảo đảm mỗi bản Netty 4.1 đều dùng cùng kích thước chunk/page hoặc cùng sơ đồ quản lý chi tiết. Không hard-code kiến trúc allocator bằng những con số quen thuộc từ một bài viết cũ mà chưa kiểm tra phiên bản đang triển khai.

## 4. Ba nhóm vấn đề thường bị gọi chung là “phân mảnh”

Từ “fragmentation” đôi khi được dùng lẫn cho ba hiện tượng khác nhau. Cần phân biệt để chọn đúng giải pháp.

### 4.1. Internal fragmentation — cấp phát dư bên trong một slot

Một request cần 1000 byte nhưng allocator cấp một slot hoặc vùng backing lớn hơn, chẳng hạn theo size class. Phần chênh lệch có thể chưa có dữ liệu ứng dụng nào sử dụng.

```text
Yêu cầu logic:       [          1000 byte           ]
Vùng cấp phát:       [          1000 byte           | phần dư ]
```

Nếu có hàng triệu allocation nhỏ, phần dư lặp lại có thể đáng kể. Nhưng kích thước slot thật tùy allocator implementation; không nên suy ra trực tiếp từ `capacity()`.

### 4.2. External fragmentation — còn tổng byte trống nhưng khó cấp phát vùng cần thiết

Một chunk/arena có thể còn nhiều vùng rảnh nhưng bị xen kẽ với các vùng đang sống. Nếu yêu cầu allocation lớn cần một layout phù hợp, allocator có thể phải dùng một chunk khác hoặc đi đường cấp phát riêng.

```text
Chunk A:
[ĐANG DÙNG][RẢNH][ĐANG DÙNG][RẢNH][ĐANG DÙNG][RẢNH]

Tổng phần rảnh > 0
Nhưng chưa chắc có vùng liên tục/size class phù hợp cho yêu cầu mới.
```

Pooling và các size classes giảm một số chi phí, nhưng không làm external fragmentation biến mất trong mọi workload. Trộn nhiều cỡ buffer và lifetime rất khác nhau có thể làm mức sử dụng chunk thấp.

### 4.3. Memory retention — byte hữu ích ít nhưng vùng backing còn bị giữ

Đây là hiện tượng trọng tâm của bài. Bạn có thể giữ một `ByteBuf` lớn chỉ vì một view/slice nhỏ vẫn đang sống.

```text
Parent allocation 4 MiB:
[32 byte cần giữ][                 phần còn lại                  ]
     |
     └── retainedSlice(0, 32) giữ backing memory sống

Kích thước dữ liệu hữu ích: 32 B
Vùng parent chưa thể tái sử dụng: có thể cỡ 4 MiB
```

Một lượng memory lớn vẫn đang được **giữ hợp lệ theo reference count**, nên leak detector không nhất thiết báo leak. Đây là **retention/over-retention**, không giống “quên release vĩnh viễn”.

### 4.4. Bảng chẩn đoán

| Hiện tượng | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| Internal fragmentation | Nhiều allocation nhỏ, allocator dành nhiều hơn nhu cầu logic | Size distribution, pooling metrics, coalescing/chunking hợp lý |
| External fragmentation | Pool/chunk còn rảnh nhưng vẫn cần thêm vùng cấp phát | Phân bố lifetime/size classes, active chunks và cache |
| Giữ parent buffer lớn | `readableBytes` nhỏ nhưng parent capacity/backing memory rất lớn | Slice/duplicate, decoder cumulation, queued references |
| Memory leak | Reference cuối không được release | Ownership paths, `ResourceLeakDetector`, test cancellation/error |
| Pool cache giữ memory | Đã release nhưng allocator vẫn giữ vùng rảnh để tái dùng | Chênh lệch memory active và pool reserved, workload sau warm-up |
| Outbound backlog | Peer đọc chậm làm queued bytes/Channel tăng | Watermarks, `isWritable`, producer rate |
| Java heap pressure | Nhiều byte[] snapshots/DTO/queue | Heap profiling, GC logs, inflight byte quotas |

**Không dùng mỗi heap dump hoặc một số liệu RSS để quyết định loại lỗi.** Cần phối hợp metrics của allocator, trạng thái Channel, số buffer đang sống, queue và GC/native memory theo môi trường.

## 5. Vì sao một retainedSlice nhỏ có thể rất đắt?

`ByteBuf.slice(index, length)` thường tạo view chia sẻ nội dung buffer gốc **mà không tự tăng reference count**. `retainedSlice(index, length)` tạo một slice được **giữ tham chiếu thích hợp** để tồn tại độc lập hơn về mặt lifetime, nhưng nó vẫn có thể **chia sẻ backing storage** với parent.

Các họ API khác nhau:

| API | Copy byte? | Reference/lifetime | Khi dùng |
| --- | --- | --- | --- |
| `slice(index, length)` | Thường không | Chia sẻ parent; không tự giữ thêm ownership | Chỉ dùng khi parent chắc chắn còn sống |
| `retainedSlice(index, length)` | Thường không | Giữ thêm lifetime cho backing storage | Cần view ngắn sống sau callback, có cleanup |
| `duplicate()` | Thường không | View chỉ số riêng, chia sẻ dữ liệu và reference count theo implementation | Quan sát/đọc đồng thời có kiểm soát |
| `retainedDuplicate()` | Thường không | Giữ thêm reference/lifetime trên backing storage | Cần cùng nội dung ở bước async nhưng không cần copy |
| `copy(index, length)` | **Có** | Data copy độc lập về mặt backing bytes | Cần snapshot nhỏ, tránh giữ parent lớn |
| `readRetainedSlice(length)` | Thường không | Tiêu thụ `readerIndex` nguồn và giữ slice | Decoder tạo frame với hợp đồng ownership rõ |

**Lưu ý:** một số retained derived buffers có cách quản lý `refCnt` riêng ở lớp wrapper, nên không dựa vào con số chính xác của `parent.refCnt()` để suy ra kích thước memory đang pin. Hợp đồng quan trọng là **backing storage vẫn hợp lệ cho retained view** cho tới khi reference cuối liên quan được release.

### 5.1. Ví dụ: dữ liệu 32 B giữ backing storage 4 MiB

Giả sử có 10.000 kết nối, mỗi kết nối giữ một slice 32 B từ một parent allocation 4 MiB:

```text
Dữ liệu hữu ích = 10.000 × 32 B = 320.000 B ≈ 312,5 KiB

Backing allocation bị giữ (minh họa):
10.000 × 4 MiB = 40.000 MiB ≈ 39,1 GiB
```

Con số 39,1 GiB là **ước lượng có điều kiện**, không phải kết quả chắc chắn của mọi allocator: nó giả định mỗi slice thực sự pin một backing allocation riêng cỡ 4 MiB. Trong hệ thống pooled, vùng dùng chung và size classes làm cách hạch toán physical/reserved memory phức tạp hơn. Dù vậy, nguyên lý vẫn rất quan trọng: **số byte hữu ích ít không đồng nghĩa chi phí giữ bộ nhớ ít**.

### 5.2. Chọn copy khi lifetime khác biệt lớn

Nếu dữ liệu chỉ dài 32 B nhưng parent có capacity rất lớn và cần giữ lâu, **copy 32 B** thường hợp lý hơn giữ một retained slice tham chiếu đến parent. Chi phí copy vài chục byte thường thấp hơn chi phí giữ một allocation lớn lâu dài.

Ngược lại, với một payload vài MiB cần ghi ngay ra socket mà không giữ quá lâu, retain/view có thể tránh copy đắt; quyết định đúng phụ thuộc **kích thước, lifetime, concurrency, allocator và throughput**.

### 5.3. Không “giải phóng” parent bằng cách release nhầm slice

Với retained view, thứ tự an toàn là: giữ reference riêng cho view; release ownership của parent mà caller đang giữ; chỉ tiếp tục dùng view khi reference hợp lệ; cuối cùng release view. **Không** gọi release thêm trên parent nếu đã chuyển ownership, và không gọi release hai lần cho cùng reference.

Nếu dùng `slice()` **không retain**, rồi release parent trước khi đọc slice, bạn có nguy cơ truy cập memory không còn hợp lệ. Cả hai lỗi **use-after-release** và **memory retention** đều bắt nguồn từ việc không ghi rõ quyền sở hữu.

## 6. Ví dụ chạy độc lập: retention so với snapshot copy

Ví dụ Netty 4.1 sau dùng 4 MiB direct ByteBuf, giữ 32 byte đầu bằng `retainedSlice` trong một nhánh và bằng `copy` trong nhánh khác. Nó nhấn mạnh rằng retained slice vẫn dùng backing storage gốc; bản copy tạo một buffer mới độc lập.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;

public final class BufferRetentionLab {

    private static final int FOUR_MIB = 4 * 1024 * 1024;

    public static void main(String[] args) {
        PooledByteBufAllocator alloc = PooledByteBufAllocator.DEFAULT;

        ByteBuf big = alloc.directBuffer(FOUR_MIB, FOUR_MIB);
        ByteBuf tinyView = null;
        ByteBuf tinyCopy = null;

        try {
            // Chỉ có 32 byte dữ liệu hữu ích để giữ lâu.
            big.writeZero(32);
            big.setByte(0, 0x42);

            tinyView = big.retainedSlice(0, 32);
            tinyCopy = big.copy(0, 32);

            System.out.println("big capacity=" + big.capacity());
            System.out.println("view readable=" + tinyView.readableBytes());
            System.out.println("copy readable=" + tinyCopy.readableBytes());

            // Caller không cần dùng parent nữa.
            big.release();
            big = null;

            // View và bản copy vẫn hợp lệ cho đến khi release riêng.
            System.out.println("view first=" + tinyView.getUnsignedByte(0));
            System.out.println("copy first=" + tinyCopy.getUnsignedByte(0));

            // View giữ vòng đời backing memory gốc;
            // copy không cần giữ parent backing memory.
        } finally {
            if (tinyView != null) {
                tinyView.release();
            }
            if (tinyCopy != null) {
                tinyCopy.release();
            }
            if (big != null) {
                big.release();
            }
        }
    }
}
```

**Điểm quan sát:**

- `tinyView.capacity()` có thể chỉ 32, **không cho biết** toàn bộ vùng nhớ nó khiến allocator chưa thể tái sử dụng.
- `tinyCopy` dùng một allocation mới cho dữ liệu hữu ích nhỏ; phần backing parent không cần giữ vì copy.
- Sau `big.release()`, **không truy cập lại `big`**. Đọc `tinyView` vẫn được vì ta đã tạo retained view hợp lệ; cuối cùng release view đúng một lần.
- Trong ví dụ, `PooledByteBufAllocator.DEFAULT` có thể tiếp tục giữ chunk/caches cho lần cấp phát sau ngay cả khi mọi reference đã release. **Không** diễn giải việc số liệu allocator không giảm tức thời là rò rỉ.
- Nếu mục tiêu là một snapshot không bị ảnh hưởng bởi thread khác sửa dữ liệu, **copy** đáng tin hơn view có chung backing bytes.

### 6.1. Một bẫy khác: copy sau khi đã giải phóng parent

```java
// SAI: sử dụng parent sau release.
ByteBuf parent = ctx.alloc().directBuffer(1024 * 1024);
parent.writeInt(42);
parent.release();

ByteBuf detached = parent.copy(0, 4); // Use-after-release.
```

Nếu muốn copy, phải copy **trong khi nguồn còn sống**, rồi mới release nguồn. Nếu đang ở `SimpleChannelInboundHandler<ByteBuf>` với auto-release, việc copy hoặc retain phải thực hiện **trước khi `channelRead0` trả về**.

## 7. Capacity growth: mở rộng cũng có chi phí

`ByteBuf.ensureWritable(minWritableBytes)` và các phương thức `writeBytes(...)` có thể làm buffer mở rộng nếu chưa đủ vùng writable và `maxCapacity` cho phép. Việc mở rộng có thể cần **cấp vùng backing mới và copy dữ liệu cũ**, tùy implementation.

```java
ByteBuf b = ctx.alloc().buffer(256, 4 * 1024 * 1024);
try {
    b.writeZero(200);
    b.ensureWritable(512 * 1024);

    System.out.println("capacity=" + b.capacity());
    System.out.println("readable=" + b.readableBytes());
} finally {
    b.release();
}
```

Việc gọi `ensureWritable(512 KiB)` không có nghĩa đang có 512 KiB byte hữu ích; nó yêu cầu đảm bảo **capacity để ghi thêm**. Một lần growth có thể gây allocation/copy, ảnh hưởng latency ở EventLoop. Không gọi `ensureWritable(lengthFromUntrustedHeader)` khi chưa kiểm tra length và quota.

### 7.1. Tăng/giảm capacity không miễn phí

- **Grow**: có thể allocate/copy, giữ cả vùng cũ và mới trong một khoảng ngắn, tăng peak memory.
- **Shrink**: `capacity(smaller)` có thể giải phóng hoặc thay đổi vùng backing tùy loại buffer và allocator, nhưng không bảo đảm memory pooled sẽ lập tức giảm trên RSS.
- **Clear/discard**: chủ yếu thay đổi chỉ số hoặc di chuyển dữ liệu; không tự bảo đảm giải phóng vùng nhớ lớn.
- **Composite**: cho phép ghép nhiều vùng byte mà không copy tất cả ngay khi ghép, nhưng tăng số component, metadata, reference và đôi khi cần consolidate.

Không nên tự tối ưu bằng cách shrink/grow liên tục trên hot path. Nếu kích thước message có phân bố ổn định, thiết kế **size budget và buffer reuse strategy** sau khi đo thường hiệu quả hơn.

### 7.2. Dự trữ quá rộng làm tăng giữ bộ nhớ

Một handler cấp buffer 16 MiB cho mỗi request vì “đề phòng request lớn”, dù phần lớn request chỉ vài KiB, sẽ tăng áp lực allocator và memory locality. Không phải lúc nào `capacity()` cũng bằng physical allocation ngay sau cấp, nhưng **ý định đặt capacity quá lớn** vẫn có thể tạo footprint đáng kể, nhất là khi nhiều Channel cùng sống lâu.

Hướng tiếp cận tốt:

1. Chọn initial capacity theo kích thước message thường gặp đã đo, không theo worst-case không giới hạn.
2. Đặt hard cap cho frame và aggregate payload.
3. Chuyển sang chunk/streaming cho dữ liệu lớn.
4. Tránh giữ buffer full-size chỉ để truy cập metadata rất nhỏ.
5. Đánh giá p95/p99 allocation latency và memory high-water mark, không chỉ throughput trung bình.

## 8. ByteToMessageDecoder, cumulation và buffer lớn sống lâu

`ByteToMessageDecoder` có thể phải **tích lũy (cumulate)** byte đọc từ TCP cho đến khi đủ một frame. Một client gửi chậm hoặc không gửi phần còn lại có thể khiến cumulation giữ memory một thời gian dài. Nguy cơ tăng mạnh khi:

- Frame size limit quá rộng hoặc không có.
- Header length do client khai báo không được validate.
- Decoder chờ body hàng MiB nhưng client ngừng gửi.
- Kết nối giữ nhiều state/buffer khi idle, deadline quá dài.
- Dùng retained view từ cumulation mà không kết thúc lifetime đúng.

### 8.1. Merge so với composite cumulation

Netty có những chiến lược cumulation như **merge** (ghép bằng copy vào một buffer thích hợp) và **composite** (quản lý nhiều buffer thành một aggregate logic). Hai cách có trade-off:

| Hướng | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Merge cumulation | Ít component hơn, truy cập liên tục đơn giản | Có thể copy/resize dữ liệu đang tích lũy |
| Composite cumulation | Có thể tránh một số lần copy khi ghép | Metadata/component overhead, quản lý reference, truy cập random và consolidation có thể đắt |
| Streaming/chunking | Giảm peak memory nếu downstream xử lý theo luồng | State machine, deadline, backpressure phức tạp hơn |

Không nên tự thay cumulator vì tưởng composite chắc chắn nhanh hơn. Hiệu quả phụ thuộc kích thước frame, số mảnh TCP, số component, allocator và thời gian sống; cần benchmark workload thật, đặc biệt dưới tải đồng thời.

### 8.2. Kích thước frame khác dung lượng pending tổng

Một decoder cho phép mỗi frame tối đa 64 KiB **không** giới hạn tổng memory nếu một Channel đồng thời giữ 1.000 frame. Cần hai lớp giới hạn:

- **Per-frame:** giới hạn số byte cho một request/message.
- **Aggregate inflight:** giới hạn tổng payload đang giữ cho một Channel, worker hoặc service.

Ví dụ:

```text
maxFrameBytes = 64 KiB
maxInflightFramesPerChannel = 8
maxInflightBytesPerChannel = 256 KiB

=> Không thể cho 8 frame tối đa 64 KiB
   đồng thời mà không chạm aggregate byte budget.
```

Trong production, quota phải xét cả outbound bytes, buffer đang dùng bởi business tasks và các thư viện ngoài Netty. Cân đối ngưỡng sao cho **giới hạn tổng vẫn đúng khi các quota riêng có thể cùng đạt cực đại**.

## 9. Ví dụ TCP server: giới hạn frame và ngân sách outbound

Ví dụ Netty 4.x dưới đây **không giữ slice lâu dài**. Nó nhận từng frame có header 4 byte biểu thị chiều dài payload, giới hạn payload khoảng 64 KiB, tạo một response buffer riêng có kích thước tương ứng rồi bàn giao cho outbound pipeline.

Để tránh outbound memory tích tụ vô hạn, handler giữ ngân sách **byte response mà nó đang chờ write Future**, và dùng `Channel.isWritable()` để tạm dừng đọc tự động trong demo. Đây là ví dụ thực hành về *logical in-flight accounting* và ownership; nó **không phải một phép đo chính xác physical direct memory**.

### 9.1. Mã Java server

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class MemoryBudgetEchoServer {
    private static final int MAX_PAYLOAD = 64 * 1024;
    private static final int MAX_FRAME = 4 + MAX_PAYLOAD;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(
                        32 * 1024, 128 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME, 0, 4, 0, 4))
                            .addLast("length-out",
                                new LengthFieldPrepender(4))
                            .addLast("echo",
                                new BoundedEchoHandler());
                    }
                })
                .bind("127.0.0.1", 9100)
                .sync() // Chỉ chờ trong main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9100");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    static final class BoundedEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private static final long MAX_PENDING_RESPONSE_BYTES =
            256L * 1024;

        private long pendingResponseBytes;
        private boolean pausedByWritability;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf input) {
            int n = input.readableBytes();

            if (n > MAX_PAYLOAD
                    || pendingResponseBytes + n >
                       MAX_PENDING_RESPONSE_BYTES) {
                // Demo chọn đóng khi vượt quota để không giữ thêm data.
                ctx.close();
                return; // Inbound được auto-release bởi base handler.
            }

            // Copy tạo outbound owner độc lập, không pin inbound slice.
            ByteBuf response = ctx.alloc().buffer(n, n);
            response.writeBytes(input, input.readerIndex(), n);

            // Chỉ handler này cập nhật counter trên EventLoop.
            pendingResponseBytes += n;

            ChannelFuture write = ctx.writeAndFlush(response);
            // Đã chuyển ownership response cho outbound pipeline:
            // KHÔNG tự response.release() trong callback này.

            write.addListener(future -> {
                pendingResponseBytes -= n;
                if (!future.isSuccess()) {
                    future.channel().close();
                }
            });
        }

        @Override
        public void channelWritabilityChanged(
                ChannelHandlerContext ctx) {
            if (!ctx.channel().isWritable() && !pausedByWritability) {
                pausedByWritability = true;
                ctx.channel().config().setAutoRead(false);
            } else if (ctx.channel().isWritable()
                    && pausedByWritability) {
                pausedByWritability = false;
                ctx.channel().config().setAutoRead(true);
            }
            ctx.fireChannelWritabilityChanged();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Client failure: " + cause);
            ctx.close();
        }
    }
}
```

**Các giới hạn của ví dụ cần hiểu đúng:**

1. `LengthFieldBasedFrameDecoder(MAX_FRAME, 0, 4, 0, 4)` đọc chiều dài 4 byte big-endian rồi bỏ header khỏi frame inbound. `MAX_FRAME` bao gồm overhead của header; không đọc cả TCP stream như một request duy nhất.
2. `SimpleChannelInboundHandler<ByteBuf>` mặc định **auto-release inbound** sau `channelRead0`. `response` là buffer mới độc lập và được bàn giao qua `writeAndFlush`; không release response bằng tay sau write.
3. `pendingResponseBytes` đếm **payload responses mà handler vừa gửi nhưng write Future chưa hoàn tất**, không phải số byte allocated thật, không bao gồm toàn bộ pipeline/TLS/socket/kernel overhead.
4. `WriteBufferWaterMark` làm `isWritable()` thay đổi theo pending outbound state của Netty. Demo dùng `setAutoRead(false)` để hạn chế tiếp tục nhận input khi outbound bị áp lực; nó không khiến peer ngừng gửi ngay và không xóa bytes đã được kernel nhận.
5. Nếu có thêm thành phần cần pause input, một handler tự bật `autoRead(true)` như demo sẽ không đủ; phải **điều phối các lý do pause**.
6. Demo chọn **đóng Channel khi vượt ngân sách** thay vì tự giữ request đang chờ. Production có thể trả mã bận, giảm tải hoặc streaming nhưng phải giữ cùng ràng buộc bộ nhớ.
7. Một lỗi cấp phát/OOM hoặc failure đồng bộ bất thường trong đường tạo/ghi outbound cần error handling và cleanup phù hợp; mẫu tập trung vào đường bình thường và write Future. **Không coi đoạn code này là một chính sách hard-limit cho tổng RSS**.

### 9.2. Trường hợp nào nên tránh copy?

Với echo thuần túy, có thể cân nhắc `input.retainedDuplicate()` rồi bàn giao outbound để tránh copy. Nhưng lúc đó lifetime của inbound backing storage được kéo dài đến khi write hoàn tất. Với peer đọc chậm hoặc parent buffer rất lớn, **tránh copy có thể trả giá bằng retention**. Do đó, so sánh phải dựa trên:

- Kích thước payload so với backing allocation.
- Số response đồng thời đang chờ.
- Thời gian từ read đến write completion.
- Allocator/cumulation/composite characteristics.
- CPU cost copy so với memory residency, GC/direct memory pressure.

Với payload nhỏ, copy có thể cho phép giải phóng vùng buffer lớn sớm. Với payload lớn cần truyền ngay, sử dụng retained buffer đúng ownership có thể hiệu quả hơn. **Không có một lựa chọn tối ưu cho mọi workload**.

## 10. Streaming và chunking: không giữ toàn bộ dữ liệu trong RAM

Khi xử lý file upload, media stream, log replication hoặc large binary messages, giữ một `ByteBuf` chứa toàn bộ payload có thể tạo peak memory lớn và gây fragmentation. Thiết kế streaming thường tốt hơn:

```mermaid
flowchart LR
    CLIENT["TCP client"] --> DEC["Framing / incremental decoder"]
    DEC --> CHUNK["Chunk có kích thước giới hạn"]
    CHUNK --> GATE["Quota + bounded queue"]
    GATE --> IO["File/remote service worker"]
    IO --> DONE["Completion / capacity available"]
    DONE -. "resume read" .-> DEC
```

Một giao thức streaming cần:

1. Giới hạn mỗi chunk (ví dụ vài KiB đến vài chục KiB tùy workload).
2. Giới hạn **số chunk đồng thời** và tổng byte đang giữ.
3. Cập nhật checksum/sequence/offset để phát hiện thiếu/trùng/đảo thứ tự chunk.
4. Chỉ mở lại việc đọc khi downstream đã xử lý xong và có capacity.
5. Phân biệt complete/cancel/timeout/client disconnect.
6. Quản lý ownership cho mỗi chunk; nếu offload, copy/retain và release trên mọi completion path.
7. Dùng deadline tổng phiên, không chỉ read-idle timeout.

**Phân mảnh không tự biến mất nhờ chunking**, nhưng chunking giúp giảm nhu cầu cấp vùng cực lớn và làm bộ nhớ đang sống dễ giới hạn hơn. Đừng tạo quá nhiều chunk siêu nhỏ khiến overhead metadata, context switch, syscall và queue tăng. Chọn kích thước chunk bằng benchmark.

### 10.1. ByteBufHolder và CompositeByteBuf

Một `ByteBufHolder` có thể bao một payload lớn; giữ holder thường cũng giữ backing ByteBuf. Một `CompositeByteBuf` có nhiều component có thể tránh copy lúc ghép nhưng **giữ sống mọi component chưa được release**.

Không đồng nhất “composite không copy” với “composite ít bộ nhớ hơn”. Nếu giữ một composite lâu chỉ vì vài byte ở một component, tổng lượng backing memory còn sống vẫn có thể lớn. Khi chỉ cần metadata ngắn, tách snapshot nhỏ để component lớn có thể được trả về allocator sớm.

### 10.2. TLS và buffer phụ

`SslHandler` có thể tạo/giữ những buffer phục vụ bản ghi TLS, handshake, encryption/decryption và pending writes. Vì thế bộ nhớ của kết nối TLS **không bằng** tổng payload ứng dụng đơn thuần. Khi ước lượng capacity, tính thêm TLS overhead, write buffering và handshake concurrency.

Không tự “tối ưu direct memory” bằng cách bỏ TLS hoặc truy cập trực tiếp `SSLEngine` ngoài pipeline mà không hiểu memory ownership. Ưu tiên cấu hình đúng TLS, giới hạn handshake/connection và đo với chính pipeline production.

## 11. Ước lượng ngân sách bộ nhớ theo số kết nối

Một bảng budget đơn giản giúp tránh suy nghĩ “mỗi message tối đa 64 KiB là đủ an toàn”.

Giả sử một service có:

- 8.000 kết nối đồng thời.
- Tối đa 256 KiB inbound/cumulation logic mỗi kết nối.
- Tối đa 64 KiB outbound pending logic mỗi kết nối.
- Tối đa 64 KiB payload được giữ ở business jobs mỗi kết nối.

Khi cả ba đạt đỉnh đồng thời:

```text
Per-connection application-controlled logical budget:
256 KiB + 64 KiB + 64 KiB = 384 KiB

8.000 × 384 KiB = 3.000 MiB ≈ 2,93 GiB
```

Đây **chưa phải tổng RSS**: còn size-class overhead, allocator cached chunks, heap wrappers, task queues, TLS buffers, kernel socket buffers, JVM, thread stacks và headroom dành cho traffic burst.

### 11.1. Công thức vận hành

Một mô hình gần đúng là:

```text
PeakMemory ≈
  ActiveConnections × (
      InboundBudget
    + OutboundBudget
    + BusinessInFlightBudget
    + ProtocolOverhead
  )
  + PoolReservedOverhead
  + Heap/JVM/ThreadOverhead
  + KernelSocketMemory
  + BurstHeadroom
```

Không dùng công thức này như số đo chính xác tuyệt đối vì các hạng mục có thể được hạch toán khác nhau hoặc bị đếm trùng tùy công cụ. Mục đích là **thấy rõ nguồn memory cần budget và các giả định đồng thời**.

### 11.2. Đặt admission control trước khi cấp phát lớn

Khi nhận một frame có chiều dài do peer khai báo, trước khi tạo buffer cỡ frame đó:

1. Xác minh header/frame hợp lệ theo protocol.
2. Kiểm tra max frame length và giới hạn tổng request.
3. Kiểm tra capacity còn lại của per-Channel/global budgets.
4. Chỉ sau đó mới cấp phát/copy/retain.
5. Trả quota khi job hoàn thành hoặc bị hủy **sau khi resource thực sự được giải phóng**.

Nếu đã dùng decoder có max frame, vẫn phải tính các buffer phát sinh do TLS, aggregation, offload tasks và outbound response. “Validate sau khi allocate” là thiết kế nguy hiểm khi client gửi length field do nó tự kiểm soát.

## 12. Metrics: đo allocator hay đo payload?

Một vài API quan sát của Netty:

- `PooledByteBufAllocator.DEFAULT.metric()`: truy cập các metrics liên quan allocator.
- `PooledByteBufAllocatorMetric.usedDirectMemory()` và `usedHeapMemory()`: ước lượng/giá trị reported của memory mà pooled allocator quản lý theo hợp đồng metric.
- `numDirectArenas()`, `numHeapArenas()` và một số cache/arena metrics: giúp hiểu cấu hình pool, tùy phiên bản.
- `ByteBuf.refCnt()`: phát hiện message đã release hoặc còn reference, **không** đo kích thước memory.
- `Channel.isWritable()`, `bytesBeforeWritable()` và `bytesBeforeUnwritable()`: tín hiệu flow control outbound, **không** đo toàn bộ direct memory.

### 12.1. Ví dụ quan sát pooled allocator

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class AllocatorMetricsLab {
    public static void main(String[] args) {
        PooledByteBufAllocator pool = PooledByteBufAllocator.DEFAULT;
        PooledByteBufAllocatorMetric metric = pool.metric();

        print("before", metric);

        ByteBuf a = pool.directBuffer(1024);
        ByteBuf b = pool.directBuffer(2 * 1024 * 1024);

        try {
            a.writeZero(64);
            b.writeZero(64);
            print("while alive", metric);
        } finally {
            a.release();
            b.release();
        }

        print("after release", metric);
    }

    private static void print(
            String stage, PooledByteBufAllocatorMetric m) {
        System.out.printf(
            "%s: direct=%d heap=%d directArenas=%d heapArenas=%d%n",
            stage,
            m.usedDirectMemory(),
            m.usedHeapMemory(),
            m.numDirectArenas(),
            m.numHeapArenas());
    }
}
```

**Không kỳ vọng** số `usedDirectMemory()` giảm đúng bằng `a.capacity() + b.capacity()` sau release. Allocator có thể giữ các chunk đã cấp để tái sử dụng, và cả hệ thống có thể đang dùng `DEFAULT` allocator đồng thời. Metric thuộc phạm vi allocator và implementation, **không** phải bộ đếm per-buffer, không thay thế Java heap/Native Memory Tracking/OS RSS hay per-request accounting.

### 12.2. Bốn nhóm số liệu nên ghép lại

| Nhóm | Ví dụ metric | Trả lời câu hỏi |
| --- | --- | --- |
| **Application ownership** | Inflight payload bytes, retained buffer counts, task queue bytes | Có bao nhiêu dữ liệu ứng dụng đang giữ? |
| **Netty allocator** | Pooled used direct/heap, arenas/chunks, allocator caches | Bộ cấp phát đang giữ/quản lý bao nhiêu memory? |
| **Channel/I/O** | Active channels, write pending, writability, read rates | Kết nối nào tạo áp lực I/O và queue? |
| **JVM/OS** | Heap committed/used, GC, RSS, native memory, limits | Tổng footprint có sát hạn mức container/host không? |

Cần cùng một mốc thời gian để so sánh. Ví dụ RSS cao ổn định sau khi traffic giảm có thể là cache pool hợp lệ; RSS tăng mãi theo số lần request dù số connection và inflight đã giảm có thể cần điều tra leak/retention. Không kết luận chỉ bằng một snapshot.

### 12.3. Không log payload nhạy cảm để debug memory

Khi đo, log các trường như Channel ID (trong log có kiểm soát), size class/buffer capacity, readableBytes, request phase, allocator type, thời gian giữ và owner cuối. Không log raw buffer, token, credentials, TLS secret hay payload dữ liệu người dùng. Metrics label cần cardinality thấp; không dùng mỗi Channel ID thành một label Prometheus.

## 13. Phân biệt leak, retention và cache bằng thí nghiệm

Một quy trình điều tra có kiểm soát:

1. Tạo workload với mức concurrency và phân bố frame size xác định.
2. Ghi **logical inflight bytes** và số object reference-counted mà ứng dụng sở hữu.
3. Ghi allocator metrics và memory RSS theo chu kỳ.
4. Ngừng nhận request mới và **drain** mọi task/Channel có thời gian chờ hợp lý.
5. Kiểm tra các Future, cancellation paths và callback cleanup đã hoàn tất.
6. Ghi lại các chỉ số sau drain; nếu pool memory còn cao, thử workload mới để xem memory được **tái sử dụng** hay tiếp tục tăng.
7. Dùng leak detector/heap profiler/native memory tools khi có bằng chứng nghi vấn; không tự động gọi `System.gc()` rồi coi đó là phép chứng minh.

### 13.1. Leak detection hữu ích nhưng không phải bộ đo fragmentation

Netty có `ResourceLeakDetector` và các mức cấu hình như `advanced` dành cho môi trường test:

```text
-Dio.netty.leakDetection.level=advanced
```

Leak detector hỗ trợ tìm reference-counted buffers không được release. Nhưng với **retainedSlice hợp lệ vẫn đang được một task giữ**, reference-count đúng nên không nhất thiết có leak report. Với pooled chunk còn cached dù mọi buffer đã release, leak report cũng không có nghĩa sẽ xuất hiện.

Mức kiểm tra mạnh có overhead, nên áp dụng phù hợp môi trường và phạm vi. Cần test cả trường hợp **release sớm** (use-after-release) và **release trễ** (retention), vì leak detector không thay thế kiểm thử owner.

### 13.2. Một bảng hỏi nhanh khi memory tăng

| Câu hỏi | Nếu trả lời “có” | Hướng xử lý |
| --- | --- | --- |
| Readable bytes nhỏ nhưng capacity lớn? | Có thể đang giữ buffer dư thừa | Copy snapshot nhỏ hoặc giảm capacity hợp lý |
| Có retainedSlice/retainedDuplicate sống lâu? | Có thể pin backing allocation lớn | So sánh copy vs retain, kiểm tra timer/task |
| Inflight bytes tăng theo load nhưng không giảm? | Queue/backpressure/cleanup chưa ổn | Budget và ownership audit |
| Đã release mọi buffer nhưng pool memory vẫn cao ổn định? | Có thể là cache/tái sử dụng | Đo sau warm-up, không tự coi là leak |
| Số active Channel tăng liên tục? | Có thể session leak, timeout thiếu | Idle/deadline/connection quota |
| OOM xảy ra ngoài Java heap? | Direct/native memory pressure | Pool config, direct memory, RSS, container limits |
| Fragmentation nhiều khi mix size lớn/nhỏ? | Lifetimes và size classes khác nhau | Chunking và điều chỉnh allocation patterns |
| Outbound peer chậm? | Write queue phình | `isWritable`, watermarks, hạn chế producer |

## 14. Kiểm thử với EmbeddedChannel

`EmbeddedChannel` giúp kiểm thử handler và ByteBuf ownership mà không mở socket thật. Tuy nhiên, nó **không tái hiện đầy đủ** allocator pooling dưới hàng nghìn luồng, kernel socket buffers, TLS tải thực hoặc OS RSS.

### 14.1. Kiểm tra echo handler không giữ inbound buffer

Ví dụ sau dùng `MemoryBudgetEchoServer.BoundedEchoHandler` từ mục 9 (khi viết test cùng package và class có thể truy cập):

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.nio.charset.StandardCharsets;

public final class MemoryBudgetEmbeddedTest {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                4 + 64 * 1024, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new MemoryBudgetEchoServer.BoundedEchoHandler()
        );

        try {
            byte[] body = "hello".getBytes(StandardCharsets.UTF_8);
            ByteBuf input = Unpooled.buffer(4 + body.length);
            input.writeInt(body.length);
            input.writeBytes(body);

            ch.writeInbound(input);
            ch.runPendingTasks();

            ByteBuf outbound = ch.readOutbound();
            if (outbound == null) {
                throw new AssertionError("Missing outbound frame");
            }

            try {
                int advertisedLength = outbound.readInt();
                String actual = outbound.toString(
                    StandardCharsets.UTF_8);

                if (advertisedLength != body.length
                        || !"hello".equals(actual)) {
                    throw new AssertionError("Wrong echo frame");
                }
            } finally {
                outbound.release(); // Test sở hữu buffer đã readOutbound.
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Bài test minh họa đường frame hợp lệ và cách giải phóng outbound buffer. Nó không chứng minh memory footprint của allocator hoặc rằng một TCP peer thực tế nhận đúng từng packet; cần integration test với socket thật cho các tính chất đó.

### 14.2. Test giữ slice vs copy

Thiết kế test:

- Cấp parent buffer lớn, tạo `retainedSlice(0, n)` rồi release parent. Xác nhận slice vẫn đọc được cho đến khi release slice.
- Trong nhánh khác, gọi `copy(0, n)`, release parent, xác nhận copy vẫn dùng được và không phụ thuộc nội dung gốc.
- Chỉ kiểm tra **logical contents và ownership**. Đừng viết assertion rằng allocator metric chắc chắn giảm ngay đúng `parent.capacity()`.
- Kiểm tra đường cancel trước khi task chạy và đường task đã bắt đầu: owner phải đảm bảo release sau consumer thật sự kết thúc, không release trước.
- Với `ByteBufHolder` hoặc `CompositeByteBuf`, test release ở đúng chủ sở hữu thay vì vừa release content vừa release holder.

### 14.3. Test kích thước và quota

Các ca cần có:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Frame đúng giới hạn | Codec chuyển frame hợp lệ, handler xử lý một lần |
| Frame vượt `maxFrameLength` | Lỗi/đóng theo policy, không cấp payload khổng lồ |
| Nhiều response chưa hoàn tất | Handler budget không vượt giới hạn logical đã định |
| Channel unwritable | Có pause/resume inbound khi phù hợp, không busy-loop |
| Channel đóng trước write completion | Không gửi thêm reply và dọn state |
| Async task bị từ chối | Copy/retained buffer không leak |
| Completion tới muộn | Không dùng Channel cũ, resource cleanup đầy đủ |
| Parent buffer lớn + retained slice nhỏ | Không release parent backing quá sớm, không giữ lâu vô hạn |
| Composite nhiều components | Release đúng từng owner, không double-release |
| TLS handshake/idle timeout | Memory quota/cleanup vẫn áp dụng ở event paths khác |

## 15. Chiến lược tối ưu dựa trên workload

Không tối ưu mỗi buffer độc lập rồi bỏ qua toàn hệ thống. Có một số quyết định cần cân nhắc:

| Workload | Lựa chọn thường hợp lý | Điều kiện cần đo |
| --- | --- | --- |
| Nhiều TCP message nhỏ, ngắn | Pooling và initial capacity vừa phải | Allocation rate, cache footprint, latency |
| Metadata nhỏ tách ra từ payload lớn | Copy metadata thành buffer/DTO nhỏ | Parent lifetime, số retained slices |
| TCP echo/relay payload lớn, gửi ngay | Retain/forward không copy khi đúng ownership | Peer chậm, outbound buffer và thời gian giữ |
| Large file upload | Streaming chunks, bounded file executor | Memory peak, disk throughput, queue age |
| Ghép nhiều segment trước khi gửi | Composite + gathering khi phù hợp | Component overhead, contiguous conversion copy |
| Payload size rất dao động | Quota, adaptive capacity, phân loại theo size | Tail latency, fragmentation, OOM risk |
| Pipeline TLS với nhiều connection | Hạn mức connection/handshake và buffer pressure | TLS overhead, direct memory, RSS |
| Business task giữ buffer qua thread khác | Snapshot hoặc retain có owner state machine | Cancellation, async completion, race |

### 15.1. Đừng đánh đổi an toàn lấy zero-copy bằng mọi giá

**Zero-copy không phải mục tiêu độc lập.** Nếu muốn tránh copy 32 byte mà phải pin allocation 4 MiB suốt vài phút, chi phí memory có thể lớn hơn chi phí CPU copy không đáng kể. Ngược lại, copy liên tục payload hàng MiB trong đường I/O nóng có thể tăng CPU, allocation và latency rõ rệt. Quyết định đúng phải cân bằng **memory residency, throughput, CPU, latency và độ phức tạp ownership**.

### 15.2. Quy tắc thực dụng

- **Đừng giữ thứ không cần:** tách metadata nhỏ khỏi buffer lớn khi cần lưu lâu.
- **Đừng cấp phát quá sớm:** validate length và quota trước khi allocate/copy.
- **Đừng xếp hàng vô hạn:** giới hạn cả số task lẫn số byte đang giữ.
- **Đừng xem release là RSS giảm ngay:** phân biệt active memory với pool cache.
- **Đừng chặn EventLoop để đợi memory rảnh:** dùng backpressure/admission control.
- **Đừng bỏ qua error/cancel:** buffer đã retain phải có đường giải phóng ngay cả khi task không bao giờ chạy.
- **Đừng đoán tối ưu:** đo dưới concurrency, payload distribution và thời gian sống giống production.

## 16. Bài tập thực hành

**Bài 1 — Capacity vs readable.** Tạo `ByteBuf` capacity 4096, ghi 200 byte rồi đọc 190 byte. So sánh `readableBytes()`, `capacity()` và `maxCapacity()`; vì sao chỉ còn 10 byte readable không có nghĩa allocation chỉ tốn 10 byte?

**Bài 2 — Growth cost.** Cấp buffer ban đầu 128 byte, tăng dần bằng `ensureWritable` tới vài MiB. Quan sát capacity và thời gian tăng trưởng. Giải thích rủi ro khi client điều khiển length field không được validate.

**Bài 3 — Slice vs copy.** Dùng `BufferRetentionLab`, tạo retained slice 32 byte từ parent 4 MiB. Giữ slice 1 phút trong test, đối chiếu với copy 32 byte. Vì sao ref-count đúng vẫn có memory retention?

**Bài 4 — Composite.** Ghép nhiều component bằng `CompositeByteBuf` rồi giữ một view chứa metadata nhỏ. Theo dõi ownership từng component và thời điểm được release. Khi nào nên consolidate/copy?

**Bài 5 — Pool warm-up.** Đọc `PooledByteBufAllocatorMetric` trước và sau 10.000 lần cấp phát/release buffer nhỏ. Vì sao pool memory có thể cao hơn ban đầu dù ref-count đều được dọn?

**Bài 6 — Direct vs heap.** So sánh buffer direct và heap trong cùng workload. Đo Java heap, direct allocator metrics và RSS; đừng kết luận loại nào tốt hơn chỉ từ một giá trị.

**Bài 7 — Limit theo Channel.** Thêm quota `maxPendingResponseBytes` cho echo server. Cho client đọc chậm hoặc ngừng đọc; quan sát write Futures, `isWritable` và thời điểm Channel bị từ chối/đóng.

**Bài 8 — Frame lớn.** Thử request hợp lệ 64 KiB và request quá giới hạn; kiểm tra decoder không để client ép cấp một buffer cực lớn. Phân biệt giới hạn *một frame* với tổng *inflight*.

**Bài 9 — Offload file.** Viết pipeline upload chunk đến bounded executor. Lập bảng owner cho mỗi chunk khi queued/running/completed/cancelled. Kiểm tra không release trước khi file API hoàn tất.

**Bài 10 — Timeout và lifetime.** Giữ một `retainedDuplicate` trong scheduled task. Hủy task trước khi Runnable bắt đầu và kiểm tra reference có được release không. Tại sao `finally` trong Runnable không chạy ở nhánh này?

**Bài 11 — Ngân sách tổng.** Với 12.000 Channel và giả định riêng về inbound/outbound/business bytes, tính logical worst-case, thêm headroom cho pooling, TLS và queues. Tìm cấu hình có thể vượt container limit.

**Bài 12 — Phân mảnh hay leak?** Tạo hai workload: (a) tất cả buffers được release nhưng pool giữ chunk; (b) giữ lại một số retained slices lớn vô thời hạn. So sánh metrics, thời gian sống và khả năng tái sử dụng; lập kế hoạch điều tra khác nhau.

### Câu hỏi tự kiểm tra

1. `readableBytes()` và `capacity()` khác nhau như thế nào?
2. `maxCapacity()` có giới hạn tổng direct memory của server không?
3. Vì sao một `ByteBuf` có `readableBytes()==0` vẫn có thể giữ nhiều memory?
4. Internal fragmentation khác external fragmentation ở điểm nào?
5. Phân biệt memory retention với leak và pool caching.
6. Vì sao `retainedSlice(0, 32)` có thể khiến backing allocation vài MiB chưa được tái sử dụng?
7. Khi nào `copy()` hợp lý hơn `retainedSlice()`?
8. `PooledByteBufAllocatorMetric.usedDirectMemory()` có tương đương tổng `capacity()` mọi buffer sống không?
9. Tại sao allocator metric/RSS có thể không giảm ngay sau `release()`?
10. `ensureWritable()` có thể phát sinh chi phí gì?
11. Vì sao `clear()` và `discardReadBytes()` không phải lời hứa trả bộ nhớ?
12. Composite cumulation có thể tiết kiệm copy nhưng làm tăng chi phí gì?
13. Giới hạn frame size đã đủ để giới hạn tổng memory của Channel chưa?
14. `isWritable()` đo outbound pressure hay tổng direct memory?
15. Một Netty handler gọi `FileChannel.write` blocking trên EventLoop có thể gây hậu quả gì cho memory và latency?
16. Khi task bị cancel trước khi chạy, ai phải release `ByteBuf` đã retain cho task?
17. Vì sao snapshot 32 B đôi khi tốt hơn giữ một 4 MiB parent?
18. Kiểm thử `EmbeddedChannel` có thay được load test đo fragmentation của pooled allocator trong production không?

**Kết luận:** Dung lượng của `ByteBuf`, lượng dữ liệu hữu ích và memory mà allocator giữ là **ba đại lượng liên quan nhưng không đồng nhất**. Pooling có thể giảm chi phí cấp phát, đồng thời để lại reserved memory; fragmentation làm sử dụng memory kém hiệu quả; retained slice nhỏ có thể kéo dài lifetime của backing allocation rất lớn. Thiết kế Netty bền vững cần **framing limit + inflight byte budget + reference ownership + backpressure + metrics đúng tầng**, và lựa chọn **copy, retain hoặc streaming** dựa trên workload thay vì mặc định “zero-copy luôn tốt nhất”.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [Netty 4.1 API — ByteBufAllocator](https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html)
- [Netty 4.1 API — PooledByteBufAllocator](https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocator.html)
- [Netty 4.1 API — PooledByteBufAllocatorMetric](https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocatorMetric.html)
- [Netty 4.1 API — CompositeByteBuf](https://netty.io/4.1/api/io/netty/buffer/CompositeByteBuf.html)
- [Netty 4.1 API — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
