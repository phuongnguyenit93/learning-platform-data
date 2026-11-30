# Phân biệt buffer còn được dùng với vùng nhớ pool giữ để tái sử dụng

## 1. Một hiện tượng dễ bị hiểu nhầm: đã release hết mà direct memory vẫn cao

Một Netty gateway nhận lượng lớn bản tin TCP trong giờ cao điểm. Trong handler, nhóm phát triển đã thực hiện `release()` đầy đủ hoặc sử dụng `SimpleChannelInboundHandler<ByteBuf>` để tự động giải phóng input. Sau khi lượng truy cập giảm, số kết nối và số request đang xử lý trở lại mức thấp, nhưng biểu đồ bộ nhớ tiến trình vẫn giữ ở mức cao.

Câu hỏi đặt ra: **đây là memory leak hay là cách Netty giữ bộ nhớ để tái sử dụng?**

Cả hai đều có thể xảy ra. Tuy nhiên, một sai lầm phổ biến là đồng nhất ba điều sau:

1. **Một buffer còn được ứng dụng sử dụng:** vẫn có chủ sở hữu hợp lệ của dữ liệu hoặc một reference chưa được release.
2. **Bộ nhớ đã được trả về allocator/pool:** ứng dụng không còn sở hữu buffer đó, nhưng allocator có thể giữ vùng nhớ vật lý để phục vụ yêu cầu cấp phát tiếp theo.
3. **Bộ nhớ đã được trả về JVM, cơ chế quản lý native hoặc hệ điều hành:** vùng nhớ có thể không còn được giữ trong các cấu trúc của pool, nhưng số liệu RSS/committed memory còn phụ thuộc nhiều tầng.

Ba sự kiện này **không xảy ra đồng thời theo một bảo đảm duy nhất**.

Trong mô-đun `RUNTIME_NETWORK_ENGINE_NETTY`, bài học thuộc chương **Cấp phát bộ nhớ**. Khi xây dựng client/server bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, codec, TCP/UDP, `ByteBuf`, reference counting, backpressure và TLS là cần thiết, nhưng cũng phải biết cách đọc số liệu bộ nhớ: buffer đã trả ownership chưa, pool đang giữ bao nhiêu, và process đang tiêu thụ bao nhiêu tài nguyên?

**Kết luận cần ghi nhớ từ đầu:** `refCnt() == 0` nghĩa là reference-counted buffer đã hết quyền sử dụng theo hợp đồng Netty; nó **không buộc** allocator phải trả ngay vùng nhớ đó về hệ điều hành. Ngược lại, bộ nhớ cao không tự động chứng minh có leak, nhưng cũng không cho phép bỏ qua việc điều tra leak.

## 2. Bốn tầng bộ nhớ phải tách bạch

Để chẩn đoán đúng, hãy nhìn bộ nhớ từ application xuống hệ điều hành:

```mermaid
flowchart TB
    A["Ứng dụng Netty<br/>ByteBuf còn owner, pending message, queue"]
    B["ByteBufAllocator / PooledByteBufAllocator<br/>các cấu trúc cấp phát và tái sử dụng"]
    C["JVM heap / direct và bộ nhớ native liên quan"]
    D["Tiến trình và hệ điều hành<br/>RSS, virtual memory, container limit"]
    A --> B --> C --> D
```

| Tầng quan sát | Câu hỏi chính | Điều không được suy ra |
| --- | --- | --- |
| **Ứng dụng** | Có bao nhiêu message/byte đang thực sự cần được giữ? | Không thể suy ra pool đã trả hết vùng nhớ |
| **Reference counting** | Reference còn hợp lệ không, ai phải release? | `refCnt=0` không đồng nghĩa RSS giảm |
| **Allocator/pool** | Bao nhiêu memory/chunk/cache đang được allocator quản lý? | Không phải tất cả byte ấy đều là payload đang sống |
| **JVM/OS/container** | Process còn giữ/commit/đụng tới bao nhiêu memory? | Không thể quy toàn bộ RSS cho Netty ByteBuf |

Một application có thể có **ít buffer đang active**, nhưng allocator vẫn giữ vùng nhớ đã dùng qua các đợt tải trước. Một application khác có thể có **nhiều buffer bị giữ trong queue không giới hạn**, làm cả memory trong pool và RSS tăng. Hai trường hợp có đồ thị tổng bộ nhớ tương tự, nhưng cách sửa hoàn toàn khác nhau.

### 2.1. Bộ nhớ “đang sử dụng” có nhiều cách định nghĩa

- **Logical bytes:** tổng `readableBytes()` của message hoặc payload đang được giữ.
- **Buffer capacity:** vùng chứa mà một hoặc nhiều `ByteBuf` có quyền truy cập; capacity có thể lớn hơn logical bytes.
- **Live allocation:** phần tài nguyên còn thuộc những allocation chưa được giải phóng theo allocator.
- **Pooled retained memory:** vùng nhớ allocator giữ để cấp phát lại, kể cả khi không còn application buffer dùng tới phần đó.
- **Process resident memory (RSS):** trang bộ nhớ hiện diện trong RAM của process, còn gồm heap, thread stacks, mã JVM, native library và nhiều khoản khác.

Đừng gọi tất cả các đại lượng này bằng một nhãn “used memory”. Khi lập dashboard hoặc viết báo cáo, hãy đặt tên metric và nguồn đo chính xác.

## 3. Vòng đời ByteBuf: live, released và reusable

`ByteBuf` thường triển khai `ReferenceCounted`. Một buffer mới nhận được từ allocator thông thường có `refCnt() == 1`. Bên sở hữu có thể `retain()` để tạo thêm quyền dùng hoặc `release()` để trả reference mà mình sở hữu.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;

PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
ByteBuf payload = allocator.directBuffer(256, 4096);

try {
    assert payload.refCnt() == 1;

    payload.writeInt(123);
    payload.writeBytes(new byte[] {1, 2, 3});
    // Ứng dụng vẫn đang sở hữu payload.
} finally {
    payload.release();
}

// Không đọc/ghi payload sau khi release về 0.
assert payload.refCnt() == 0;
```

Sau `release()` cuối cùng:

- Reference của buffer đó **không còn hợp lệ để đọc/ghi**.
- Với pooled allocator, phần vùng nhớ backing có thể **được đưa lại vào cấu trúc tái sử dụng** thay vì được giải phóng ngay về OS.
- Một lần cấp phát mới có thể tận dụng vùng nhớ đã được trả về pool.
- Không được giữ một `ByteBuf` đã release làm cache “để lần sau dùng lại”; caching vùng nhớ là trách nhiệm của allocator, không phải của application qua tham chiếu đã hết hiệu lực.

### 3.1. Reference count không phải số biến Java

```java
ByteBuf a = allocator.directBuffer(64);
ByteBuf b = a;

assert a == b;
assert a.refCnt() == 1; // Hai biến Java, vẫn chỉ một ownership reference.

a.release();
// b vẫn trỏ tới cùng wrapper nhưng không được dùng tiếp.
```

Việc đặt buffer vào `List`, `Map` hoặc capture nó trong một lambda **không tự gọi `retain()`**. Nếu buffer được chuyển ownership sang consumer khác, cần xác định đúng reference được giao và nơi release cuối.

### 3.2. Retained view giữ backing memory sống

```java
ByteBuf parent = allocator.directBuffer(1024);
ByteBuf fragment = parent.retainedSlice(0, 128);

parent.release(); // Trả reference của parent.

// Backing storage còn được giữ bởi retained slice.
assert fragment.refCnt() == 1;

// Consumer dùng fragment rồi trả reference cuối.
fragment.release();
```

Khi parent đã release, **không dùng parent tiếp**. Retained slice đang sở hữu quyền tồn tại của vùng nhớ được chia sẻ. Một slice nhỏ có thể khiến allocation backing lớn hơn chưa được tái sử dụng, nhất là khi consumer giữ slice lâu.

Đây là một trường hợp **memory vẫn có owner hợp lệ**, khác hoàn toàn với memory đã được release về pool nhưng pool chưa trả về OS.

## 4. PooledByteBufAllocator giữ vùng nhớ để làm gì?

Cấp phát/giải phóng bộ nhớ cho mọi packet có thể gây overhead: cần cấp phát ở hệ điều hành hoặc runtime, cập nhật metadata, tạo áp lực GC và cạnh tranh giữa các thread. `PooledByteBufAllocator` tổ chức vùng nhớ thành các cấu trúc phục vụ nhiều lần cấp phát, nhằm tái sử dụng thay vì liên tục xin/trả vùng nhớ mới.

Trong Netty 4.x, những khái niệm thường được nhắc tới gồm:

- **Arena:** cấu trúc quản lý các allocation theo nhóm, có loại dành cho heap và direct memory.
- **Chunk:** vùng nhớ lớn hơn có thể được chia thành các phần để phục vụ nhiều buffer.
- **Size class / subpage:** cách phục vụ các kích thước allocation nhỏ theo chính sách nội bộ.
- **Thread-local cache:** bộ nhớ/entry được giữ gần thread để giảm chi phí cấp phát lặp hoặc tranh chấp.
- **Allocator metadata:** cấu trúc theo dõi việc cấp phát, giải phóng và tái sử dụng.

Chi tiết size classes, cấu trúc nội bộ, cấu hình cache, chunk size và chiến lược chọn arena **phụ thuộc phiên bản Netty và các tùy chọn runtime**. Không nên viết code nghiệp vụ phụ thuộc một sơ đồ phân bố chunk cố định.

```mermaid
flowchart LR
    A["Allocator cấp ByteBuf"]
    B["Vùng có sẵn trong cache / arena"]
    C["Backing memory được Netty quản lý"]
    D["ByteBuf được ứng dụng sử dụng<br/>refCnt = 1+"]
    E["release reference cuối<br/>refCnt = 0"]
    F["Vùng được thu hồi<br/>cho allocator tái sử dụng"]
    G["Lần cấp phát sau<br/>có thể dùng lại vùng cũ"]
    A --> B
    B --> C --> D --> E --> F --> G
    G --> D
```

**Điều quan trọng:** khi application release xong, allocator có thể giữ một chunk dù chỉ một phần nhỏ trong đó mới được giải phóng. Vì vậy, sự giảm của live buffers **không nhất thiết tạo ra** mức giảm tương ứng trong metric bộ nhớ cấp dưới.

### 4.1. Giữ vùng nhớ không phải lỗi mặc định

Pool giữ tài nguyên để:

1. Tránh lặp lại overhead cấp phát khi traffic tăng trở lại.
2. Tái sử dụng vùng nhớ có kích thước phù hợp.
3. Giảm cạnh tranh trên đường cấp phát trong môi trường nhiều event loop.
4. Có cơ hội giữ hiệu năng ổn định ở workload liên tục.

Một vùng nhớ đã release nhưng còn được pool quản lý là **tài nguyên dành cho tái sử dụng**, không phải một `ByteBuf` sống mà ứng dụng được phép truy cập.

### 4.2. Không bảo đảm pool trả về OS khi traffic giảm

Ngay cả khi một vùng không còn đang phục vụ buffer nào, việc trả về OS phụ thuộc allocator, cách vùng được cấp phát, hệ điều hành và tình trạng phân mảnh/retention. Vì vậy:

- Không yêu cầu `usedDirectMemory()` lập tức về 0 sau mỗi `release()`.
- Không yêu cầu RSS lập tức quay lại mức trước peak.
- Không dựa trên một lần `System.gc()` để đánh giá pool có leak hay không.
- Không giả định một lần giảm số kết nối sẽ giải phóng mọi arena/chunk.

Tuy nhiên, nếu footprint tăng không giới hạn qua nhiều chu kỳ tải giống nhau, phải **điều tra**, không gọi tất cả là “pool bình thường”.

## 5. Heap, direct, pooled và unpooled: bốn khái niệm không đồng nghĩa

Hai trục phân loại độc lập:

1. **Vị trí backing memory:** heap Java hoặc direct/native.
2. **Cách quản lý allocation:** pooled hoặc unpooled.

| Cách cấp phát | Vùng nhớ chính | Có thể tái sử dụng vùng đã release? | Điều cần theo dõi |
| --- | --- | --- | --- |
| Pooled heap `ByteBuf` | JVM heap | Có, theo cơ chế pool | Heap occupancy, GC và allocator heap metrics |
| Pooled direct `ByteBuf` | Direct/native | Có, theo cơ chế pool | Direct memory, RSS, pool metrics |
| Unpooled heap `ByteBuf` | JVM heap | Không có cùng chính sách pool Netty | Heap allocation/GC và ownership |
| Unpooled direct `ByteBuf` | Direct/native | Không có cùng chính sách pool Netty | Chi phí direct allocation, lifetime và memory cleanup |

Một số lời gọi ví dụ:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.Unpooled;

ByteBufAllocator pooled = PooledByteBufAllocator.DEFAULT;

ByteBuf a = pooled.heapBuffer(256, 4096);
ByteBuf b = pooled.directBuffer(256, 4096);
ByteBuf c = Unpooled.buffer(256, 4096);
ByteBuf d = Unpooled.directBuffer(256, 4096);

try {
    // Từng buffer có owner/lifetime của chính nó.
    a.writeInt(1);
    b.writeInt(2);
    c.writeInt(3);
    d.writeInt(4);
} finally {
    a.release();
    b.release();
    c.release();
    d.release();
}
```

**Không đánh đồng “direct” với “pooled”.** Một buffer direct có thể unpooled, và một buffer heap cũng có thể pooled. Cũng không kết luận một loại luôn nhanh hơn: việc chọn phụ thuộc transport, kích thước payload, TLS, codec, tần suất cấp phát và giới hạn bộ nhớ của container.

### 5.1. Tại sao RSS không bằng direct memory metric?

RSS của process gồm nhiều thành phần:

- Java heap đã được chạm tới.
- Direct buffers và các vùng native khác.
- Thread stacks của event loop và các thread phụ.
- JIT code cache, class metadata, native libraries.
- TLS provider, thư viện native transport và những allocations không thuộc `PooledByteBufAllocator`.
- Cách OS quản lý trang nhớ, ánh xạ vùng nhớ và cơ chế reclaim.

Bởi vậy, một số liệu `usedDirectMemory()` từ Netty **không phải** toàn bộ RSS và cũng không phải tổng mọi native allocation của JVM.

## 6. Live buffer bytes khác với allocated/retained pool bytes

Giả sử ứng dụng xử lý 1.000 frame, mỗi frame có payload 256 byte. Payload logic chỉ là một phần câu chuyện:

- Mỗi `ByteBuf` có capacity có thể lớn hơn `readableBytes()`.
- Framing decoder có thể giữ cumulation của nhiều lần TCP read.
- Encoder/TLS có thể tạo buffer trung gian.
- Allocator có thể làm tròn allocation theo nhóm kích thước.
- Pool có thể giữ chunks/cache sau khi tất cả buffer đã release.

Đây là lý do **không thể tính “memory thật” chỉ bằng tổng `readableBytes()` của message**.

### 6.1. Các loại byte nên được ghi nhận riêng

| Nhãn | Định nghĩa thực dụng | Phương pháp đo |
| --- | --- | --- |
| `inflight_payload_bytes` | Bytes nghiệp vụ đang chờ xử lý | Counter do ứng dụng tăng/giảm khi nhận/hoàn tất request |
| `inflight_write_bytes` | Ước lượng payload outbound chưa hoàn tất | Theo dõi tại điểm gọi write và future hoàn tất |
| `live_buffer_owners` | Số owner đang giữ ByteBuf theo chính sách ứng dụng | Instrumentation tại ranh giới ownership |
| `allocator_direct_bytes` | Metric bộ nhớ direct theo allocator | `PooledByteBufAllocatorMetric.usedDirectMemory()` |
| `allocator_heap_bytes` | Metric bộ nhớ heap theo allocator | `PooledByteBufAllocatorMetric.usedHeapMemory()` |
| `process_rss_bytes` | Bộ nhớ resident của toàn process | OS/container monitoring |

Các metric trên **không cộng lại** để tạo “total memory”: nhiều mục có thể đại diện những phần chồng lấp. Ví dụ dữ liệu pending outbound có thể đã nằm trong vùng memory được phản ánh bởi allocator metrics.

### 6.2. Ví dụ về cùng một đồ thị nhưng hai nguyên nhân

**Tình huống A — pool giữ để tái sử dụng:**

- Outstanding requests giảm về mức nền.
- Handler/timer/queue không còn giữ reference tới các payload đã hoàn tất.
- Các ByteBuf liên quan đã release theo hợp đồng.
- Bộ nhớ do allocator quản lý vẫn cao hoặc giảm chậm.
- Các chu kỳ tải tương tự tiếp theo không làm footprint tăng không giới hạn.

**Tình huống B — ứng dụng vẫn giữ buffer:**

- Queue hoặc map pending requests tăng dần.
- Có `retainedSlice`, `ByteBuf` hoặc `DatagramPacket` không được cleanup khi timeout/close.
- Outstanding references hoặc payload bytes tăng cùng bộ nhớ.
- Tải trở về nền nhưng các reference vẫn bị giữ.
- Sau nhiều chu kỳ, footprint tiếp tục tăng và có thể xuất hiện leak detector warnings.

Chỉ nhìn đồ thị direct memory là **không đủ** để phân biệt A và B.

## 7. Đọc PooledByteBufAllocatorMetric cho đúng

Với Netty 4.x, `PooledByteBufAllocator` cung cấp các số liệu tổng hợp qua `PooledByteBufAllocatorMetric`. Ví dụ:

```java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class AllocatorMemorySnapshot {
    public static void print(PooledByteBufAllocator allocator) {
        PooledByteBufAllocatorMetric metric = allocator.metric();

        System.out.println(
            "allocator.usedDirectMemory = " + metric.usedDirectMemory());
        System.out.println(
            "allocator.usedHeapMemory = " + metric.usedHeapMemory());
        System.out.println(
            "allocator.numDirectArenas = " + metric.numDirectArenas());
        System.out.println(
            "allocator.numHeapArenas = " + metric.numHeapArenas());
        System.out.println(
            "allocator.numThreadLocalCaches = " + metric.numThreadLocalCaches());
    }
}
```

Mỗi câu hỏi cần một cách diễn giải riêng:

| Metric | Ý nghĩa sử dụng | Không phải |
| --- | --- | --- |
| `usedDirectMemory()` | Ước lượng direct memory allocator quản lý/ghi nhận theo implementation | Tổng `readableBytes` của live ByteBuf |
| `usedHeapMemory()` | Ước lượng heap memory allocator quản lý/ghi nhận | Tổng Java heap live object trên process |
| `numDirectArenas()` | Số arena dành cho direct allocations | Số connection/client |
| `numHeapArenas()` | Số arena dành cho heap allocations | Số thread đang bận |
| `numThreadLocalCaches()` | Số thread-local cache được ghi nhận | Số ByteBuf chưa release |

Cần thận trọng: **ngữ nghĩa chính xác, độ chính xác của số liệu và khả năng có giá trị không hỗ trợ** phụ thuộc phiên bản Netty/implementation. Các phương thức sử dụng từ allocator metrics có thể phản ánh memory đang do pool giữ, gồm cả các vùng có thể tái sử dụng; chúng **không phải bộ đếm ownership của tầng ứng dụng**. Một số API metric có thể trả sentinel như `-1` khi không có số liệu hỗ trợ.

### 7.1. Ví dụ lấy snapshot trong một tiến trình Netty

```java
PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;

AllocatorMemorySnapshot.print(allocator);

ByteBuf buffer = allocator.directBuffer(1024, 4096);
try {
    buffer.writeInt(42);
    AllocatorMemorySnapshot.print(allocator);
} finally {
    buffer.release();
}

AllocatorMemorySnapshot.print(allocator);
```

**Không viết assertion rằng snapshot sau `release()` phải bằng snapshot trước allocation.** Pool có thể cấp một chunk mới hoặc tái sử dụng vùng đã có; metric có thể giữ nguyên, tăng hoặc thay đổi theo logic của implementation. Điều bạn có thể khẳng định là **reference của buffer vừa release không còn hợp lệ**.

Trong ứng dụng thật, lấy snapshot từ hệ thống metrics được quản lý với chu kỳ hợp lý; đừng log liên tục trong `channelRead()` vì logging cũng gây chi phí và có thể làm chậm event loop.

### 7.2. Metric cấp arena có thể bổ sung ngữ cảnh

Các API metric của arena, chunk và kích thước allocation có thể cung cấp thêm thông tin về hoạt động cấp phát/tái sử dụng trong một phiên bản Netty cụ thể. Nhưng:

- **Active allocations** không đồng nhất số connection.
- **Active bytes** theo metric arena không nhất thiết bằng tổng payload readable của ứng dụng.
- Không nên phụ thuộc vào tên size class hoặc công thức chunk cố định giữa các version.
- Một snapshot tại thời điểm T có thể bị thay đổi bởi nhiều event loop đang hoạt động.

Phân tích tốt cần **chuỗi thời gian và workload đồng hành**, không chỉ in một dòng metric khi vừa phát hiện RSS tăng.

## 8. Release đúng rồi pool giữ lại: dòng thời gian minh họa

Giả sử ở đầu tiến trình allocator chưa dùng một vùng cần thiết cho một loại allocation. Trong đợt tải cao, nó có thể xin thêm vùng nhớ để phục vụ nhiều `ByteBuf`. Khi tải giảm, các buffer được trả ownership, nhưng backing region vẫn được pool quản lý.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant P as PooledByteBufAllocator
    participant M as Backing memory
    A->>P: directBuffer(size)
    P->>M: Xin hoặc tái sử dụng vùng phù hợp
    P-->>A: ByteBuf refCnt=1
    A->>A: Xử lý request / response
    A->>P: release reference cuối
    Note over A: Không được dùng buffer đã release
    P->>M: Trả block vào cấu trúc tái sử dụng
    Note over P,M: Vùng nhớ vẫn có thể do pool giữ
    A->>P: directBuffer(size) lần sau
    P->>M: Có thể chọn block đã trả về pool
    P-->>A: ByteBuf mới hợp lệ
```

Hai hiện tượng đồng thời có thể đúng:

- `oldBuffer.refCnt() == 0`.
- Allocator memory metric hoặc process RSS **chưa giảm**.

Nó **không phải bằng chứng** rằng `oldBuffer` vẫn đang được application sử dụng.

### 8.1. Vì sao không được giữ lại reference của buffer cũ?

Một pooled buffer sau khi được release có thể được reset/tái sử dụng cho allocation khác. Nếu application cố đọc buffer đã release, nội dung có thể không còn là payload cũ, hoặc Netty có thể ném `IllegalReferenceCountException`.

```java
ByteBuf old = allocator.directBuffer(8);
old.writeLong(123L);
old.release();

// TUYỆT ĐỐI KHÔNG:
// long value = old.readLong();

// Cấp phát lần mới, chỉ sử dụng ByteBuf mới được allocator trả về.
ByteBuf fresh = allocator.directBuffer(8);
try {
    fresh.writeLong(456L);
} finally {
    fresh.release();
}
```

Việc pool tái sử dụng memory là một tối ưu nội bộ, **không trao quyền sử dụng lại object cũ đã hết reference**.

## 9. Một trường hợp khó: slice nhỏ giữ cả allocation lớn

Hãy tưởng tượng decoder có một `ByteBuf` backing cho frame 1 MiB. Business handler chỉ cần giữ 32 byte header để xử lý sau, và tạo:

```java
ByteBuf header = frame.retainedSlice(0, 32);
frame.release();
```

Dù header chỉ có `readableBytes() == 32`, nó có thể vẫn giữ backing allocation lớn hơn sống theo reference count. Trong lúc đó, nếu ứng dụng có nhiều request tương tự, tổng lượng memory bị giữ có thể cao hơn đáng kể tổng 32 byte × số request.

Đây **không phải pool giữ memory sau khi release hoàn toàn**: một retained view vẫn là owner hợp lệ, nên backing storage chưa thể được coi là tự do để pool sử dụng tùy ý.

### 9.1. Dùng copy nếu muốn giữ riêng đoạn nhỏ

```java
ByteBuf frame = allocator.directBuffer(1024 * 1024);
try {
    // Frame đã có dữ liệu ở đầu, ví dụ một header 32 byte.
    frame.writeZero(32);

    ByteBuf headerCopy = frame.copy(0, 32);
    try {
        // Có thể giữ bản copy độc lập, giới hạn lifetime theo request.
        consumeSmallHeader(headerCopy);
    } finally {
        headerCopy.release();
    }
} finally {
    frame.release();
}
```

`consumeSmallHeader` là một hàm ứng dụng tự định nghĩa; snippet giả định dữ liệu header thực đã được ghi đầy đủ trước khi copy. Điểm chính: **bản copy nhỏ có lifetime độc lập** và không cần giữ backing frame lớn.

Đổi lại, `copy()` có chi phí cấp phát và sao chép. Không có lựa chọn tối ưu tuyệt đối; phải cân nhắc kích thước nguồn, phần giữ lại, thời gian giữ, tốc độ lưu lượng và khả năng pooling. Với input không có nhu cầu giữ byte thô, giải mã thành object Java nhỏ còn rõ ownership hơn.

### 9.2. Khi nào retainedSlice hợp lý?

Retained slice thường hợp lý nếu:

- Consumer sử dụng ngay trong callback tiếp theo rồi release sớm.
- Vùng backing không quá lớn so với dữ liệu cần giữ.
- Tránh copy có lợi ích đã được đo, nhất là với payload lớn.
- Có owner, deadline và quota rõ ràng.
- Không có thao tác sửa/compact vùng byte chung trái với yêu cầu.

Ngược lại, giữ một retained slice 16 byte trong hàng phút để “tiết kiệm copy” có thể khiến vùng backing lớn chưa được trả về allocator. **“Zero-copy” không tự đồng nghĩa “ít memory hơn”.**

## 10. Buffer còn sống vì ứng dụng giữ ownership: các nguồn thường gặp

Một vài nơi dễ giữ ByteBuf ngoài ý muốn:

- Queue xử lý bất đồng bộ chưa có giới hạn.
- Pending request map chưa xóa entry khi timeout hoặc channel đóng.
- Scheduled task/heartbeat lambda capture `ByteBuf`.
- Per-channel handler lưu `ByteBuf` mà quên release trong `channelInactive` hoặc `handlerRemoved`.
- `SimpleChannelInboundHandler<ByteBuf>` dùng `retain()` để giữ output nhưng không trả reference tương ứng.
- Decoder giữ cumulation vì frame không bao giờ đủ hoặc không có `maxFrameLength`.
- `ChannelGroup`/registry và business state còn giữ tham chiếu tới channel hoặc session chứa buffer.
- Outbound writes pending do client đọc quá chậm.

Đây là những tình huống liên quan **ownership, vòng đời và backpressure**. Nếu số ByteBuf còn sống hoặc outstanding bytes ngày càng tăng, gọi đó đơn giản là “pool giữ lại” sẽ che lỗi.

### 10.1. Một queue đã được giải phóng hay chưa?

Giả sử handler nhận buffer và đưa sang executor:

```java
ByteBuf owned = msg.retain();
queue.add(owned);
```

Một lần `retain()` đúng chỉ tạo quyền giữ thêm. Nếu queue không bao giờ được drain hoặc không release khi hủy, buffer vẫn có reference sống. Nếu queue đã nhận ownership, người thêm không được tự release `owned` ở chỗ khác trừ khi vẫn còn reference riêng.

**Cần thiết kế:** ai release khi task thành công, task thất bại, executor từ chối, timeout, channel inactive và shutdown? Nếu chưa trả lời được, queue giữ `ByteBuf` là điểm rủi ro dù không có `static` hay memory leak warning.

### 10.2. Decoder cumulation không phải dữ liệu “trống”

Với TCP, một frame có thể chia thành nhiều đợt đọc. `ByteToMessageDecoder` có thể giữ ByteBuf cumulation cho tới khi đủ dữ liệu. Một phần memory chưa được release vì **vẫn cần để lắp frame logic**, không phải memory pool tự giữ sau release.

Cần áp dụng framing decoder có giới hạn, ví dụ `LengthFieldBasedFrameDecoder(maxFrameLength, ...)`, timeout đối với client gửi dở và giới hạn tổng số kết nối. Không nhầm `refCnt()` của cumulation đang sống với chunk tự do trong pool.

## 11. Backpressure: một hàng đợi còn sống không phải cache rảnh

Giả sử server stream dữ liệu tới một client chậm. Code gọi `writeAndFlush()` liên tục; Netty có thể giữ nhiều pending outbound entries. Khi đó:

- Message đã được chuyển ownership vào outbound pipeline.
- Future của một số write chưa hoàn tất.
- ByteBuf backing memory vẫn cần tồn tại cho tới khi write hoàn tất hoặc bị loại bỏ.
- Pool **không thể tái sử dụng phần đang thuộc pending write như một block rảnh**.

Nếu outbound pending bytes tăng, nguyên nhân có thể là client không đọc kịp chứ không phải pooled allocator “không chịu trả memory”.

### 11.1. Quản lý writability

```java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Đây là cấu hình minh họa cho `ServerBootstrap` child channels. `ChannelOption` và `WriteBufferWaterMark` thuộc `io.netty.channel`.

Handler có thể quan sát:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeProducerFor(ctx.channel());
    } else {
        pauseProducerFor(ctx.channel());
    }

    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducerFor` và `pauseProducerFor` là chính sách do ứng dụng tự định nghĩa, không phải API Netty dựng sẵn. `isWritable()` là tín hiệu trạng thái, **không thay thế quota pending bytes**.

**Không tăng `maxCapacity` hoặc số arena để sửa một producer ghi vô hạn.** Backpressure cần giới hạn sản xuất/queue, không chỉ cho phép allocator cấp phát thêm.

## 12. Instrumentation: đo live workload ở tầng ứng dụng

Allocator metrics rất hữu ích, nhưng để biết “buffer còn được dùng” cần thêm số liệu từ code nghiệp vụ.

Ví dụ một channel có thể có counter những byte outbound đã submit nhưng write future chưa terminal:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;

public final class InflightWriteBudget {
    private long inflightBytes;

    // Chỉ gọi các method này trên executor sở hữu channel.
    public void send(Channel channel, ByteBuf payload) {
        long bytes = payload.readableBytes();
        inflightBytes += bytes;

        ChannelFuture write = channel.writeAndFlush(payload);
        write.addListener(done -> {
            inflightBytes -= bytes;
            if (!done.isSuccess()) {
                // Quan sát lỗi; ownership payload đã chuyển cho outbound.
                done.channel().close();
            }
        });
    }

    public long inflightBytes() {
        return inflightBytes;
    }
}
```

Đây là **skeleton minh họa metric**: các callback và lời gọi gửi phải được điều phối trên cùng executor; cần xử lý exception ở biên trước khi write thực sự nhận ownership, quota, kiểm tra số âm, đóng channel, pending futures và nhánh shutdown theo contract API. Không dùng như một bộ điều tiết production chưa kiểm thử.

Điều nó đo là **bytes submit chưa có write future terminal**, không phải số byte direct memory thật do allocator cấp và cũng không phải số byte kernel đang giữ.

### 12.1. Các counter cần gắn với điểm ownership

Để tự quan sát số buffer sống:

- Tăng counter tại điểm application thực sự nhận thêm ownership để giữ.
- Giảm counter khi application trả ownership đó bằng release hoặc chuyển giao theo hợp đồng.
- Không đếm hai lần cùng một ByteBuf chỉ vì nó đi qua hai handler.
- Nếu dùng retained view, đo cả **số reference còn giữ** và **độ lớn backing allocation ước lượng** nếu có thể; `readableBytes` của view không phản ánh đầy đủ backing memory.
- Nếu dùng pooled memory, tách metric đó khỏi application in-flight counters.

Instrumentation có thể làm phát sinh overhead; triển khai ở các điểm lifecycle rõ ràng, không đo bằng cách quét mọi buffer trên mọi event loop.

## 13. Ví dụ thử nghiệm: so sánh live reference với allocator metric

Bài thực hành này sử dụng `PooledByteBufAllocator.DEFAULT` để quan sát ba thời điểm:

1. Trước khi tạo buffer.
2. Khi buffer vẫn đang được ứng dụng sở hữu.
3. Sau khi release reference cuối.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class PoolRetentionDemo {
    private static void snapshot(
            String label, PooledByteBufAllocator alloc) {
        PooledByteBufAllocatorMetric m = alloc.metric();
        System.out.printf(
            "%s: direct=%d heap=%d caches=%d%n",
            label,
            m.usedDirectMemory(),
            m.usedHeapMemory(),
            m.numThreadLocalCaches()
        );
    }

    public static void main(String[] args) {
        PooledByteBufAllocator alloc = PooledByteBufAllocator.DEFAULT;

        snapshot("before", alloc);

        ByteBuf buffer = alloc.directBuffer(1024, 8192);
        try {
            buffer.writeInt(42);
            System.out.println("live refCnt=" + buffer.refCnt());
            snapshot("during", alloc);
        } finally {
            buffer.release();
        }

        System.out.println("released refCnt=" + buffer.refCnt());
        snapshot("after", alloc);

        // Không chờ đợi "after.direct == before.direct".
        // Allocator có thể giữ backing memory để tái sử dụng.
    }
}
```

**Cách đọc kết quả đúng:**

- `live refCnt=1` chỉ ra ứng dụng đang sở hữu buffer trong giai đoạn `during`.
- `released refCnt=0` cho biết reference đó không còn hợp lệ.
- `metric.usedDirectMemory` có thể không thay đổi theo từng lần cấp phát/release nhỏ, vì allocator có thể tái sử dụng vùng có sẵn hoặc giữ chunk.
- Kết quả **không chứng minh** có/không memory leak chỉ qua một phép đo. Nên lặp lại trên workload có kiểm soát, theo dõi nhiều chu kỳ và so sánh với số owner/pending requests.

### 13.1. Không dùng snapshot một lần để so sánh pool và unpooled

Nếu ứng dụng chạy lâu, mặc định allocator có thể đã có vùng nhớ từ các request trước. Một lệnh `directBuffer(1024)` có thể không làm metric tăng; không có nghĩa “allocation miễn phí”.

Ngược lại, tạo một allocator mới có thể khiến phải xin backing memory ban đầu và số liệu tăng mạnh dù chỉ cấp một buffer nhỏ. Không kết luận “memory leak” khi thấy một chunk được cấp trong giai đoạn warm-up.

### 13.2. Không gọi allocator riêng cho mỗi request

Tạo allocator mới liên tục có thể làm mất lợi ích tái sử dụng và khiến footprint khó quản lý. Trong ứng dụng Netty thường dùng allocator được cấu hình ở channel/context:

```java
ByteBuf payload = ctx.alloc().buffer(expectedBytes, maxBytes);
```

Nếu hệ thống cấu hình `PooledByteBufAllocator`, cách này giúp handler đi qua chính sách allocator nhất quán. Không mặc định mọi `ctx.alloc()` đều là pooled: cấu hình có thể được thay đổi, và test có thể dùng allocator khác.

## 14. EmbeddedChannel: kiểm tra ownership, không ép pool metric về 0

`EmbeddedChannel` đặc biệt phù hợp kiểm thử quy tắc release của handler. Nhưng test không nên áp đặt rằng sau `finishAndReleaseAll()`, mọi metric memory của pooled allocator phải bằng 0.

### 14.1. Test input được release sau khi consumer dùng xong

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PooledBufferLifecycleTest {
    @Test
    void consumerReleasesInputOwnershipButPoolMayRetainMemory() {
        ByteBuf input =
            PooledByteBufAllocator.DEFAULT.directBuffer(4, 4);
        input.writeInt(123);

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertEquals(123, msg.readInt());
                    // Mặc định autoRelease=true.
                }
            }
        );

        try {
            assertFalse(channel.writeInbound(input));
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }

        // KHÔNG assert PooledByteBufAllocator.DEFAULT
        //     .metric().usedDirectMemory() == 0.
    }
}
```

Test chứng minh **hợp đồng ownership của input**. Nó không chứng minh pool đã thu hồi mọi chunk hoặc trả direct memory về hệ điều hành.

### 14.2. Test outbound ownership

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OutboundOwnershipTest {
    @Test
    void testConsumesOutboundBufferAfterWriteAndFlush() {
        EmbeddedChannel channel = new EmbeddedChannel();
        ByteBuf payload =
            PooledByteBufAllocator.DEFAULT.directBuffer(4, 4);
        payload.writeInt(456);

        try {
            assertTrue(channel.writeOutbound(payload));

            ByteBuf actual = channel.readOutbound();
            assertNotNull(actual);
            try {
                assertEquals(456, actual.readInt());
            } finally {
                actual.release(); // Test là consumer cuối cùng.
            }

            assertEquals(0, payload.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Trong test, `writeOutbound` chuyển payload vào outbound pipeline/queue, sau đó test đọc output và tự release. Ở TCP thật, transport sẽ quản lý reference outbound mà nó nhận khi ghi hoặc loại bỏ message. Không release buffer caller sau khi đã đưa nó vào outbound.

### 14.3. Ma trận test tốt và assertion không tốt

| Kiểm tra | Nên hay không? | Lý do |
| --- | --- | --- |
| `refCnt()==0` sau consumer cuối | **Nên** trong test ownership | Xác nhận reference đã được trả |
| `refCnt()>0` khi retained view còn owner | **Nên** | Xác nhận lifetime còn hợp lệ |
| Output ByteBuf đọc được trước release | **Nên** | Kiểm tra encode/forward đúng |
| `usedDirectMemory()==0` sau release | **Không nên** | Pool có thể giữ vùng nhớ |
| RSS giảm ngay sau `finishAndReleaseAll()` | **Không nên** | Nhiều tầng quản lý memory |
| Memory tăng vô hạn qua chu kỳ tải ổn định | **Cần điều tra** | Có thể leak, queue backlog hoặc retention/cấu hình |
| Không có leak warning nên chắc chắn không leak | **Không** | Leak detector có giới hạn sampling và thời điểm báo |

### 14.4. Khi dùng EmbeddedChannel kết hợp allocator

`EmbeddedChannel` chạy pipeline trong bộ nhớ và cho phép test `ByteBuf` ownership. Nó không mô phỏng đầy đủ TCP socket, native transport, TLS handshake thật, tốc độ client chậm hoặc allocator behavior dưới hàng nghìn event loop. Vì vậy phần lớn kết luận về **footprint thực tế** phải đến từ integration/load test với allocator và môi trường runtime giống production.

## 15. Thread-local caches và vòng đời EventLoop

Netty thường phục vụ nhiều channel bằng số lượng event loop hữu hạn. Bộ nhớ trong thread-local cache có thể giúp một event loop lặp lại các allocation nhỏ với overhead thấp hơn.

Điều cần hiểu:

- Cache thuộc cơ chế allocator/executor, **không phải danh sách ByteBuf mà handler còn dùng**.
- Một connection đóng không đồng nghĩa thread event loop đóng, vì loop còn phục vụ nhiều connection khác.
- Cache có thể tồn tại lâu hơn một channel và đóng vai trò tái sử dụng trên nhiều channel.
- Hành vi trimming/cache cleanup phụ thuộc version, allocator config và vòng đời thread.

Một ví dụ dễ hiểu:

```text
EventLoop-1:
    Channel A đến → cần buffer X → release X
    Channel A đóng
    Channel B đến → allocator có thể tái sử dụng vùng của X
    EventLoop-1 vẫn đang hoạt động

Không có yêu cầu bộ nhớ của X phải biến mất khỏi process
ngay tại thời điểm Channel A đóng.
```

### 15.1. Không dùng ThreadLocal của ứng dụng để giữ ByteBuf của connection

Một event loop phục vụ nhiều channel, nên dùng `ThreadLocal<ByteBuf>` tùy tiện có thể làm state của các kết nối lẫn nhau và kéo dài lifetime của memory không kiểm soát.

Cache của allocator là cơ chế chuyên biệt quản lý allocation; nó **không tương đương** một `static ThreadLocal<ByteBuf>` mà application tự tạo.

### 15.2. Tùy chỉnh allocator phải có bằng chứng

Một số phiên bản Netty cho phép điều chỉnh arena, chunk, cache size, trim interval và các tham số pooled allocation. Nhưng thay đổi này có thể:

- Giảm retention ở workload ít đều đặn.
- Tăng overhead cấp phát trong giờ cao điểm.
- Thay đổi hiệu năng khi nhiều worker thread cạnh tranh.
- Tác động tới memory footprint và p99 latency theo cách khó đoán.

Không đề xuất “tắt cache luôn cho nhanh” hoặc “tăng arena vô hạn”. Hãy benchmark trên phiên bản Netty và JDK thực tế, theo dõi thread count, traffic pattern, RSS, direct memory và allocator metrics.

## 16. Leak detector phát hiện điều gì, và điều gì nằm ngoài nó?

Netty có `ResourceLeakDetector` để hỗ trợ phát hiện các reference-counted objects không được giải phóng đúng hợp đồng. Ví dụ bật mức chẩn đoán:

```bash
java -Dio.netty.leakDetection.level=advanced -jar app.jar
```

Khi thấy cảnh báo kiểu:

```text
LEAK: ByteBuf.release() was not called before it's garbage-collected
```

có thể có một buffer từng được application/framework sở hữu nhưng không release đúng. Tuy nhiên:

- Cơ chế phát hiện phụ thuộc sampling/configuration và tình trạng GC.
- Buffer vẫn reachable từ queue/map có thể chưa được phát hiện theo cách đó.
- Một buffer đã release đúng nhưng backing memory còn trong pool **không tự là leak**.
- Không có warning **không đủ** chứng minh absence của memory leak.
- Một mức leak detection nặng có thể làm tăng overhead; chọn cho test/staging phù hợp.

Có thể dùng `ReferenceCountUtil.touch(msg, "after-decoder")` theo các điểm chuyển ownership để hỗ trợ truy vết trong môi trường chẩn đoán, nếu phiên bản/cấu hình detector hỗ trợ. `touch()` không tăng giảm reference count và không release.

### 16.1. Leak detector không thay dashboard

Nếu biểu đồ direct memory cao nhưng không có leak log, vẫn cần nhìn:

1. Số active connections và pending requests.
2. Queue size, số lượng retained buffers và thời gian giữ.
3. Outbound pending bytes khi peer chậm.
4. Allocator metrics và sự tăng trưởng qua nhiều chu kỳ.
5. Heap/direct/RSS/container pressure.
6. Số thread/caches và thay đổi topology traffic.

Chỉ sau khi đặt các số liệu cạnh nhau mới có cơ sở phân loại “pool retained memory” hay “live reference đang bị giữ”.

## 17. Một quy trình chẩn đoán production có hệ thống

Khi bộ nhớ Netty không giảm sau peak, hãy tiến hành theo các bước.

### Bước 1 — Xác định metric nào cao

Là `usedDirectMemory()` của allocator, `usedHeapMemory()`, Java heap, RSS hay container memory working set? Ghi lại nguồn đo, đơn vị, thời điểm và phiên bản runtime.

### Bước 2 — So với mức tải thực

Đặt đồ thị memory cạnh requests/sec, active connections, message sizes, outbound pending bytes, executor queues và TLS sessions. Nếu tải đang tăng, memory tăng có thể là hệ quả đương nhiên của dữ liệu còn sống.

### Bước 3 — Kiểm tra ownership

Tập trung vào các đoạn `retain()`, `retainedSlice()`, `copy()`, queue async, error path, `channelInactive` và `handlerRemoved`. Tìm những đường không release/cleanup hoặc release trùng.

### Bước 4 — Quan sát khi tải giảm

Sau khi các request hoàn tất, xem outstanding operation và application queue có về mức nền không. Không ép allocator metrics hay RSS phải về đúng mốc ban đầu.

### Bước 5 — Lặp lại chu kỳ tải

Một pool có thể tăng lên khi gặp peak workload và sau đó đạt mặt bằng ổn định. Nếu thực hiện nhiều chu kỳ giống nhau mà memory và số reference còn sống tăng đều không chặn, cần xem xét leak hoặc cấu hình không phù hợp.

### Bước 6 — Tách dữ liệu workload khỏi retention của pool

Nếu application-level outstanding bytes thấp nhưng allocator metric cao, có thể là pool retention, fragmentation hoặc accounting behavior. Nếu outstanding bytes vẫn lớn, ưu tiên kiểm tra backlog và owner đang giữ dữ liệu.

### Bước 7 — Kiểm tra hệ thống ngoài allocator

Đừng bỏ qua TLS native library, direct ByteBuffer của thư viện khác, thread stacks, metaspace, heap và các map/list application. RSS cao **không tự chứng minh** pooled ByteBuf là thủ phạm.

### Bước 8 — Đo tác động thay đổi

Nếu quyết định thay cấu hình allocator, thực hiện với benchmark A/B và rollback plan; kiểm tra throughput, p99 latency, memory peak, tốc độ tái sử dụng và độ ổn định khi traffic biến động.

## 18. Trường hợp thực tế: gateway có traffic theo đợt

Giả sử một gateway IoT phục vụ hàng nghìn thiết bị. Trong 20 phút cao điểm, số thiết bị đồng thời và kích thước frame tăng mạnh. Allocator cần cấp thêm backing memory để đáp ứng. Sau cao điểm:

- Device sessions còn hoạt động giảm.
- Pending requests đã xử lý xong.
- Handler đã release buffers.
- `usedDirectMemory()` vẫn cao hơn lúc khởi động.

Đây **có thể là** retention bình thường: pool đã được làm nóng bởi workload trước đó và giữ memory để tránh cấp phát lại. Nhưng cần xác minh bằng số liệu độc lập.

| Quan sát | Hướng giải thích hợp lý |
| --- | --- |
| Outstanding payload bytes giảm về nền, pool metric cao nhưng ổn định | Khả năng retention để tái sử dụng |
| Queue pending RPC tăng dần dù lưu lượng mới giảm | Có request/buffer còn sống; kiểm tra timeout và cleanup |
| Rất nhiều retained slice nhỏ giữ frame backing lớn | Ownership còn sống, có thể đổi sang copy phần nhỏ |
| Memory tăng sau mỗi chu kỳ peak tương tự | Có thể leak, fragmentation hoặc cách cache/phân bố cấp phát thay đổi; cần điều tra |
| Direct memory ổn định nhưng RSS tăng | Xem heap, TLS, native allocations khác, thread count |
| Leak warning xuất hiện tại handler cụ thể | Kiểm tra đường retain/release, exception và close theo log |

**Không dùng một ngưỡng RSS cố định áp cho mọi gateway.** Capacity và headroom phải dựa trên kích thước frame, connection concurrency, allocator config, số event loop, TLS, memory limit và burst profile.

### 18.1. Sửa đúng nguyên nhân

Nếu do **unbounded pending queue**, sửa quota, backpressure và timeout. Nếu do **retained view giữ vùng lớn**, cân nhắc copy phần cần thiết. Nếu do **pool retention hợp lệ nhưng giới hạn container quá chặt**, cân nhắc cấu hình pool/caches và budget bộ nhớ, đo hiệu năng trước khi triển khai.

**Không chữa tất cả bằng tăng `-Xmx` hoặc `MaxDirectMemorySize`.** Cấu hình đó có thể dời thời điểm hết memory nhưng không khắc phục ownership sai hay backlog không giới hạn.

## 19. JVM, container và giám sát native memory

Một ứng dụng Java trong container chịu nhiều giới hạn:

- Java heap budget, thường được điều chỉnh qua `-Xmx` hoặc cơ chế tính heap theo container.
- Direct/native memory liên quan `ByteBuf` và các thành phần khác.
- Thread stacks và bộ nhớ native runtime.
- Giới hạn memory của cgroup/container và chính sách OOM của hệ thống.

Để chẩn đoán memory tổng thể:

- Quan sát heap usage/GC qua JVM metrics.
- Quan sát allocator Netty bằng `PooledByteBufAllocatorMetric` nếu allocator đang sử dụng phù hợp.
- Quan sát RSS/working set và OOM events của container.
- Khi cần, có thể dùng công cụ JVM như Native Memory Tracking (NMT) **nếu đã bật và được runtime hỗ trợ**; không coi số liệu NMT là bộ đếm trực tiếp cho mọi allocation pooled của Netty.
- So sánh các giá trị theo cùng mốc thời gian và cùng traffic workload.

### 19.1. Một ví dụ về câu hỏi vận hành đúng

Thay vì hỏi “Tại sao RSS không giảm ngay khi channel đóng?”, hãy hỏi:

> “Sau khi channel đóng, tất cả pending buffer thuộc channel đã được release theo owner chưa? Pool metrics đã đạt mặt bằng ổn định qua các chu kỳ tải chưa? RSS có tăng do thành phần khác không?”

Cách đặt câu hỏi này giúp phân biệt **lỗi vòng đời ứng dụng** với **cơ chế giữ memory hợp lệ của allocator**.

## 20. Những ngộ nhận thường gặp

**Ngộ nhận 1 — `release()` đồng nghĩa malloc/free trả về OS ngay.** Không. Release kết thúc ownership reference; pooled backing memory có thể được giữ lại.

**Ngộ nhận 2 — `usedDirectMemory()` bằng tổng live ByteBuf payload bytes.** Không. Nó là metric allocator theo implementation, không phải tổng readable bytes nghiệp vụ.

**Ngộ nhận 3 — RSS không giảm sau peak nghĩa là leak.** Không đủ kết luận. Phải kiểm tra application ownership, queues, pool retention và các native allocations khác.

**Ngộ nhận 4 — Không có leak detector warning nghĩa là không leak.** Không. Detector có sampling/timing và không thay thế theo dõi outstanding references.

**Ngộ nhận 5 — Một retainedSlice nhỏ chỉ giữ đúng số byte của slice.** Nó có thể giữ backing storage lớn hơn còn sống.

**Ngộ nhận 6 — Pool giữ memory nghĩa là application có thể dùng ByteBuf cũ sau release.** Không. Buffer hết reference không còn hợp lệ dù backing memory chưa trả về OS.

**Ngộ nhận 7 — Tăng maxCapacity giúp chống memory pressure.** Không. Nó tăng giới hạn một buffer, không xử lý hàng đợi hoặc client đọc chậm.

**Ngộ nhận 8 — Tạo một allocator mới cho mỗi request để bảo đảm sạch bộ nhớ.** Điều đó có thể đánh mất lợi ích tái sử dụng và làm accounting khó hơn.

**Ngộ nhận 9 — Heap ByteBuf không cần release.** Heap hay direct đều phải tuân thủ ownership nếu buffer thuộc loại reference-counted.

**Ngộ nhận 10 — ThreadLocal<ByteBuf> trong application tương đương allocator cache.** Không. Nó có thể giữ state sai phạm vi và gây lẫn dữ liệu giữa channel.

**Ngộ nhận 11 — `EmbeddedChannel.finishAndReleaseAll()` bắt buộc đưa allocator metrics về 0.** Nó dọn những message do embedded channel sở hữu; không bắt pool trả hết backing memory.

**Ngộ nhận 12 — Dùng zero-copy view luôn tiết kiệm bộ nhớ.** Không. View có thể giữ backing allocation lớn sống lâu hơn một copy nhỏ.

**Ngộ nhận 13 — Các số đo JVM heap, allocator direct memory và RSS cộng lại được.** Không. Chúng đo những tầng khác nhau và có thể chồng lấp.

**Ngộ nhận 14 — Thấy direct memory cao thì tăng cấu hình memory mà không cần tìm owner.** Có thể che mất leak thật hoặc tình trạng producer vượt khả năng downstream.

## 21. Câu hỏi tự kiểm tra và bài tập

1. `ByteBuf.refCnt()==0` chứng minh điều gì, và **không** chứng minh điều gì về backing memory?
2. Vì sao pool có thể giữ memory sau khi mọi reference của một nhóm ByteBuf đã được release?
3. Khác nhau giữa logical payload bytes, capacity, live allocation, allocator memory và process RSS là gì?
4. Tại sao không thể dùng `usedDirectMemory()` để đếm số ByteBuf chưa được release?
5. Một `retainedSlice(0,16)` của frame 1 MiB có thể ảnh hưởng memory footprint thế nào?
6. Khi nào dùng `copy(0,16)` tốt hơn retained slice dù nó cần copy?
7. Vì sao một pooled ByteBuf release rồi vẫn không được dùng lại object cũ?
8. Heap ByteBuf và direct ByteBuf khác gì? Pooled/unpooled có phải cùng trục phân loại với heap/direct không?
9. Tại sao một chunk có thể còn được allocator giữ khi chỉ một phần trong đó đang được dùng hoặc đã được giải phóng?
10. Vì sao `numThreadLocalCaches()` không phải số connection?
11. Một queue async chứa nhiều retained ByteBuf có ref count hợp lệ; tại sao vẫn có thể gây OOM?
12. Khi một client TCP nhận chậm, write future chưa hoàn tất có liên quan thế nào đến ByteBuf còn sống?
13. Vì sao `SimpleChannelInboundHandler<ByteBuf>` có thể auto-release đúng mà RSS vẫn cao?
14. Vì sao `System.gc()` không phải công cụ chứng minh một pooled allocator không leak?
15. Khi tải giảm, bạn sẽ theo dõi những metric nào để phân biệt pool retention với pending request leak?
16. Nếu bộ nhớ tăng qua nhiều chu kỳ tải giống nhau, những nguyên nhân nào cần kiểm tra?
17. Vì sao Netty leak detector có thể không thấy buffer đang bị giữ trong static map?
18. Vì sao test `refCnt()==0` hợp lý trong `EmbeddedChannel` nhưng test `usedDirectMemory()==0` lại giòn và sai giả định?
19. Trong môi trường Kubernetes, tại sao không nên quy mọi memory working set cho Netty direct buffers?
20. Thay đổi số arena/cache có thể tạo trade-off nào về throughput, p99 latency và footprint?

**Bài tập A — Quan sát release và pool retention:** chạy `PoolRetentionDemo`, ghi snapshot trước/khi đang sở hữu/sau release. Xác nhận `refCnt` về 0, nhưng **không giả định** allocator direct memory phải về giá trị trước đó.

**Bài tập B — So sánh cách giữ dữ liệu:** tạo một frame lớn, rồi giữ 32 byte bằng `retainedSlice` hoặc `copy`. Tính logical bytes cần giữ, giải phóng owner đúng cách và đo memory trên nhiều request đồng thời. Đảm bảo test kiểm tra aliasing và lifetime, không chỉ RSS.

**Bài tập C — Chẩn đoán gateway:** tạo test workload có giai đoạn idle → burst → idle → burst; đo requests pending, outbound pending bytes, `PooledByteBufAllocatorMetric` và process RSS. Cố tình giữ một `ByteBuf` trong queue rồi thiếu cleanup để đối chiếu biểu hiện với trường hợp đã release đúng nhưng pool còn giữ chunk.

**Bài tập D — Backpressure:** dùng TCP integration test với một client đọc rất chậm, giới hạn producer theo writability và quota. Quan sát các write futures; xác minh request có timeout/cleanup và không giữ vô hạn ByteBuf khi channel đóng.

## 22. Ghi nhớ

**Buffer còn được dùng và vùng nhớ pool giữ để tái sử dụng là hai trạng thái khác nhau.** `refCnt()>0` cho biết vẫn còn reference ownership hợp lệ; `refCnt()==0` đánh dấu vòng đời truy cập của buffer đã kết thúc, nhưng `PooledByteBufAllocator` có thể vẫn giữ backing memory để phục vụ allocation mới. Vì thế `usedDirectMemory()` và RSS không phải bộ đếm live ByteBuf, cũng không bắt buộc giảm ngay sau `release()`.

Muốn chẩn đoán đúng, hãy kết hợp **ownership và cleanup**, số request/message pending, allocator metrics, heap/direct memory, RSS và chu kỳ tải. Dùng `EmbeddedChannel` để xác minh reference counting; dùng integration/load test để đánh giá pooling, TLS, TCP/UDP và backpressure. Không quy mọi memory retention là leak, nhưng cũng không bỏ qua memory tăng không giới hạn chỉ vì allocator có pool. Chính sự tách bạch giữa **dữ liệu còn sống**, **vùng đã trả cho allocator** và **bộ nhớ tiến trình đang giữ** giúp tối ưu Netty hiệu quả mà không đánh đổi tính đúng đắn.
