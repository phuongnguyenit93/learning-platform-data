# Pool buffer, fragmentation và cân bằng chi phí tái sử dụng

## Mục tiêu

Buffer là vùng nhớ dùng để giữ dữ liệu trong khi ứng dụng đọc, ghi, mã hóa, giải mã hoặc truyền qua network. Cấp phát buffer mới cho mỗi thao tác có thể tạo nhiều object, gây áp lực lên garbage collector hoặc tốn chi phí cấp phát bộ nhớ native. Pool buffer giảm số lần cấp phát bằng cách tái sử dụng vùng nhớ đã có, nhưng cũng có thể giữ lại nhiều bộ nhớ hơn nhu cầu hiện tại, tạo fragmentation và thêm chi phí quản lý ownership.

Không phải workload nào cũng có lợi khi dùng pool. Quyết định cần dựa trên kích thước buffer, tần suất cấp phát, thời gian giữ, concurrency, chi phí khởi tạo, khả năng tái sử dụng và giới hạn memory của process/container.

Sau bài học, người học có thể:

- Giải thích vòng đời cấp phát, mượn, sử dụng và trả buffer.
- Phân biệt heap buffer, direct buffer và pooled buffer.
- Nhận diện internal fragmentation, external fragmentation và memory retention.
- Hiểu size class, page, chunk, arena và thread-local cache.
- So sánh chi phí cấp phát mới với chi phí tái sử dụng.
- Quản lý ownership của ByteBuffer và buffer có reference count.
- Dùng retain/release đúng khi chuyển buffer qua pipeline bất đồng bộ.
- Thiết kế streaming với chunk size, bounded pool và backpressure.
- Đo memory usage, pool utilization, allocation rate và fragmentation.
- Chọn chính sách pool phù hợp với workload thay vì pool mọi buffer.

Ví dụ dùng Java NIO và Netty ByteBuf để minh họa. ByteBuffer của JDK không có API reference counting hoặc release tường minh; Netty ByteBuf có contract reference counting riêng. Không áp dụng quy tắc retain/release của Netty cho ByteBuffer thông thường hoặc ngược lại.

## 1. Buffer là vùng nhớ chứa dữ liệu tạm thời

Buffer thường được dùng ở ranh giới giữa các bước xử lý:

- Đọc byte từ socket hoặc file.
- Gom dữ liệu trước khi ghi.
- Chuyển dữ liệu giữa các thread.
- Nén, giải nén, mã hóa hoặc giải mã.
- Đọc response theo từng chunk.
- Chuyển dữ liệu từ Java sang native I/O.

Một buffer có thể tồn tại trong vài microsecond hoặc được giữ qua nhiều giai đoạn bất đồng bộ. Thời gian sống và số buffer đồng thời ảnh hưởng trực tiếp đến footprint memory.

~~~text
Socket / File
     |
     v
Acquire buffer
     |
     v
Read bytes into buffer
     |
     v
Process / transform / encode
     |
     v
Write or hand off buffer
     |
     v
Release / return to pool
~~~

Pool có thể quản lý các buffer có kích thước cố định, các size class hoặc các vùng nhớ lớn được chia thành nhiều slice. Caller chỉ được sử dụng buffer trong thời gian lease còn hiệu lực.

## 2. Heap buffer, direct buffer và pooled buffer

Ba khái niệm này mô tả các khía cạnh khác nhau:

| Loại | Vị trí/bản chất | Đặc điểm |
| --- | --- | --- |
| Heap ByteBuffer | Bộ nhớ heap của JVM | Dễ được GC quản lý; có thể cần copy khi native I/O |
| Direct ByteBuffer | Bộ nhớ ngoài heap được JVM quản lý | Có thể phù hợp với native I/O; cấp phát/thu hồi thường đắt hơn |
| Pooled buffer | Buffer được tái sử dụng qua allocator/pool | Có thể là heap hoặc direct; giảm cấp phát lặp lại nhưng giữ memory |

Pooled không đồng nghĩa với direct. Một allocator có thể pool heap buffer, direct buffer hoặc cả hai.

### Heap buffer

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8192);
~~~

Vùng dữ liệu nằm trong heap. Vòng đời object được GC quản lý. Heap buffer thuận tiện cho thao tác Java và thường phù hợp với dữ liệu nhỏ hoặc xử lý thuần Java.

### Direct buffer

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(8192);
~~~

Direct buffer dùng vùng nhớ ngoài heap. Nó có thể giảm một số bước copy trong native I/O, nhưng không bảo đảm mọi đường I/O đều zero-copy hoặc nhanh hơn. Cấp phát direct buffer có chi phí và footprint của nó vẫn tính vào memory process/container.

JDK quản lý vòng đời direct buffer theo cơ chế nội bộ, thường gắn với reclamation của object/cleaner. API ByteBuffer chuẩn không cung cấp close() hoặc release() để thu hồi direct memory một cách tường minh, xác định thời điểm. Không tạo direct buffer liên tục rồi trông chờ GC thu hồi đúng lúc.

### Pooled buffer

Pool giữ lại vùng nhớ đã cấp phát để lần sau tái sử dụng. Khi caller trả buffer, pool có thể đưa nó về danh sách idle hoặc cache thay vì trả ngay cho hệ điều hành.

Điều này giảm allocation churn nhưng có thể khiến RSS hoặc direct memory giữ ở mức cao sau khi traffic giảm. Memory được giữ trong pool không nhất thiết là leak; cần so sánh với capacity và chính sách retention đã cấu hình.

## 3. Vòng đời của buffer trong pool

Vòng đời cơ bản:

1. Allocator tạo vùng nhớ hoặc lấy một vùng idle.
2. Pool cấp lease cho caller.
3. Caller ghi/đọc dữ liệu trong phạm vi được cấp.
4. Caller trả buffer theo contract.
5. Pool reset metadata hoặc trạng thái cần thiết.
6. Pool giữ buffer để tái sử dụng hoặc loại bỏ khi vượt chính sách.

~~~text
             +-----------------------+
             | Pool / allocator      |
             |                       |
             | idle buffers          |
             +-----------+-----------+
                         |
                         | acquire
                         v
                  +------+------+
                  | Caller lease |
                  +------+------+
                         |
                         | use
                         v
                  +------+------+
                  | Buffer data  |
                  +------+------+
                         |
                         | release
                         v
             +-----------+-----------+
             | reset / cache / evict |
             +-----------------------+
~~~

Caller không được dùng buffer sau khi đã trả về pool. Pool có thể cấp cùng vùng nhớ đó cho một caller khác và dữ liệu mới sẽ ghi đè nội dung cũ.

## 4. Vì sao pool có thể giảm chi phí?

Tái sử dụng buffer có thể giảm:

- Số lần cấp phát object và vùng nhớ native.
- Áp lực lên garbage collector do tạo nhiều wrapper/object.
- Chi phí khởi tạo và chuẩn bị buffer.
- Số lần gọi allocator hệ điều hành hoặc JVM.
- Latency tail do các đợt cấp phát lớn.

Lợi ích rõ hơn khi buffer có kích thước đáng kể, được cấp phát thường xuyên và có vòng đời ngắn nhưng lặp lại.

Tuy nhiên, pool cũng thêm:

- Chi phí tìm buffer phù hợp.
- Lock, atomic operation hoặc contention giữa thread.
- Reset/clear và kiểm tra trạng thái.
- Cache và metadata.
- Memory retention khi buffer không được trả hoặc pool giữ quá nhiều idle buffer.
- Internal fragmentation do làm tròn lên size class.

Pool chỉ hữu ích nếu tổng chi phí acquire, release, synchronization và retained memory thấp hơn chi phí cấp phát mới trong workload thực tế.

## 5. Cân bằng chi phí cấp phát và tái sử dụng

Không có một kích thước hoặc tần suất chung mà từ đó mọi buffer đều nên pool. Hãy xem xét:

| Đặc điểm workload | Xu hướng lựa chọn |
| --- | --- |
| Buffer nhỏ, cấp phát ít | Cấp phát mới thường đơn giản và đủ nhanh |
| Buffer nhỏ, cấp phát rất nhiều | Benchmark pool hoặc allocator theo size class |
| Buffer lớn, cấp phát thường xuyên | Pool có giới hạn có thể giảm allocation churn |
| Buffer lớn, hiếm khi dùng | Cấp phát theo nhu cầu và evict sau khi dùng có thể tiết kiệm memory |
| Kích thước biến động mạnh | Cần size class, cap và chính sách xử lý buffer lớn |
| Vòng đời dài, khó xác định owner | Pool có thể làm vấn đề retention khó chẩn đoán hơn |
| Nhiều thread tranh chấp | Đo contention; cân nhắc arena hoặc cache theo thread |

Đừng chỉ benchmark throughput trung bình. Đo p95/p99 latency, allocation rate, GC pause, direct memory, RSS và mức sử dụng pool sau khi tải giảm.

## 6. Fragmentation là gì?

Fragmentation là tình trạng bộ nhớ còn trống nhưng không được sử dụng hiệu quả do cách vùng nhớ được chia, cấp phát hoặc giữ lại.

Hai dạng thường được phân biệt:

- **Internal fragmentation**: caller yêu cầu ít hơn kích thước block mà allocator phải cấp.
- **External fragmentation**: tổng memory tự do có thể đủ nhưng bị chia thành nhiều vùng nhỏ, không có vùng liền kề đủ lớn cho yêu cầu.

Pool theo size class thường giảm một số vấn đề external fragmentation bằng cách quản lý các block theo kích thước chuẩn, nhưng có thể tăng internal fragmentation do làm tròn kích thước.

Không nên gọi mọi memory chưa dùng trong pool là fragmentation. Idle buffer có thể là capacity được giữ có chủ đích để tái sử dụng.

## 7. Internal fragmentation do size class

Allocator thường gom request vào các nhóm kích thước để tái sử dụng nhanh. Nếu caller yêu cầu 5.000 byte nhưng allocator cấp block 8.192 byte, phần chênh lệch là capacity không dùng được trong lease đó.

\[
W_{\text{internal}} =
C_{\text{allocated}} - C_{\text{requested}}
\]

Tỷ lệ lãng phí trên capacity được cấp:

\[
F_{\text{internal}} =
\frac{C_{\text{allocated}} - C_{\text{requested}}}
{C_{\text{allocated}}}
\]

Ví dụ yêu cầu 5.000 byte, cấp block 8.192 byte:

\[
W_{\text{internal}} = 8192 - 5000 = 3192\text{ bytes}
\]

\[
F_{\text{internal}} \approx 39.0\%
\]

Đây là phép tính cho một allocation. Đánh giá pool cần cộng trên toàn bộ buffer đang được cấp và tính cả vùng metadata/allocator overhead nếu có dữ liệu.

Size class càng thưa thì lookup và quản lý có thể đơn giản hơn, nhưng phần chênh lệch do làm tròn có thể lớn. Size class dày hơn giảm lãng phí mỗi block nhưng tăng số nhóm và metadata.

## 8. External fragmentation

External fragmentation xảy ra khi vùng nhớ trống bị chia thành nhiều đoạn rời rạc. Ví dụ tổng free memory là 16 MiB nhưng vùng liên tục lớn nhất chỉ 2 MiB; một yêu cầu cần block liên tục 8 MiB có thể không được đáp ứng dù tổng free memory lớn hơn yêu cầu.

Một chỉ số minh họa nếu allocator có thể đo vùng trống lớn nhất:

\[
F_{\text{external}} =
1 - \frac{\text{largest free block}}
{\text{total free bytes}}
\]

Chỉ số này không áp dụng đồng nhất cho mọi pool. Allocator dạng slab/page hoặc size-class không nhất thiết có một vùng free block liên tục tổng quát mà caller có thể yêu cầu. Hãy dùng metric native của allocator và không suy ra external fragmentation chỉ từ free bytes.

Các yếu tố làm tăng fragmentation:

- Kích thước request thay đổi nhiều.
- Allocation và release xen kẽ với vòng đời khác nhau.
- Block lớn và nhỏ dùng chung một vùng quản lý.
- Pool không thể ghép các block liền kề.
- Buffer lớn bị giữ lâu trong khi các buffer nhỏ liên tục được cấp/trả.

## 9. Memory retention không đồng nghĩa với fragmentation

Pool thường giữ lại buffer idle để tránh cấp phát lại. Khi tải giảm, memory process có thể không giảm ngay vì allocator vẫn giữ cache hoặc chunk.

Phân biệt:

| Hiện tượng | Dấu hiệu | Cách kiểm tra |
| --- | --- | --- |
| Idle retention | In-use thấp, idle/cached cao, tổng pool ổn định | Xem cache cap và eviction policy |
| Internal fragmentation | Allocated capacity lớn hơn requested bytes | So sánh size class và requested/allocated |
| External fragmentation | Free memory phân tán, allocation lớn thất bại | Dùng allocator diagnostics nếu có |
| Leak | In-use tăng và không giảm sau khi workload kết thúc | Kiểm tra owner, release path và reference |
| Native memory pressure | RSS/direct memory cao dù heap thấp | Theo dõi native/direct metrics và container memory |

Pool có thể giữ memory hợp lệ nhưng vẫn chiếm ngân sách container. Nếu pool không có maximum retained capacity, một đợt tải lớn có thể làm footprint cao kéo dài sau khi traffic đã giảm.

## 10. Size class và làm tròn kích thước

Một allocator có thể hỗ trợ các lớp kích thước như 256 B, 512 B, 1 KiB, 2 KiB, 4 KiB và 8 KiB. Đây chỉ là ví dụ minh họa; các allocator thực tế có quy tắc riêng.

Nếu yêu cầu 900 byte được làm tròn lên 1 KiB, phần dư là 124 byte. Nếu yêu cầu 1.100 byte được làm tròn lên 2 KiB, phần dư là 948 byte.

| Requested | Allocated size class | Internal waste |
| ---: | ---: | ---: |
| 200 B | 256 B | 56 B |
| 700 B | 1 KiB | 324 B |
| 900 B | 1 KiB | 124 B |
| 1.100 B | 2 KiB | 948 B |
| 3.500 B | 4 KiB | 596 B |

Khi chọn size class, xem histogram kích thước thực tế. Nếu workload chủ yếu tập trung quanh một số kích thước, nhóm phù hợp có thể giảm waste và tăng hit rate.

## 11. Page, chunk và arena

Allocator hiệu năng cao thường chia bộ nhớ thành nhiều cấp:

- **Page**: đơn vị nhỏ hơn được dùng để chia vùng lớn.
- **Chunk**: vùng nhớ lớn gồm nhiều page.
- **Subpage**: cấu trúc quản lý các allocation nhỏ nằm trong page.
- **Arena**: vùng quản lý độc lập hoặc bán độc lập để giảm contention giữa các thread.
- **Thread-local cache**: cache cục bộ giúp thread tái sử dụng buffer nhanh hơn.

Các thuật ngữ và cấu trúc cụ thể phụ thuộc allocator. Netty pooled allocator, chẳng hạn, tổ chức chunk/page/subpage và arena để phục vụ nhiều kích thước allocation.

~~~text
Allocator
   |
   +-- Arena A ---- Chunk ---- Pages ---- Subpage blocks
   |
   +-- Arena B ---- Chunk ---- Pages ---- Subpage blocks
   |
   +-- Arena C ---- Chunk ---- Pages ---- Subpage blocks
          ^
          |
   Thread-local cache
~~~

Arena giúp phân tán contention nhưng có thể giữ capacity riêng. Quá nhiều arena hoặc thread-local cache có thể làm tăng tổng memory retained. Cấu hình phải cân bằng số thread, allocation rate và memory budget.

## 12. Thread-local cache: nhanh hơn nhưng giữ memory lâu hơn

Thread-local cache cho phép một thread lấy lại buffer mà không phải đi qua cấu trúc quản lý chung trong mọi lần. Điều này có thể giảm lock contention và latency.

Đổi lại:

- Buffer idle có thể nằm trong cache của thread.
- Thread sống lâu có thể giữ cache lâu.
- Nhiều thread cùng có cache làm tăng tổng retained memory.
- Khi thread count tăng, memory cache có thể tăng theo.
- Buffer cache ở thread này có thể không dễ được thread khác tái sử dụng ngay.

Không tăng cache size chỉ để tối đa hóa hit rate. Đo cache hit/miss, retained bytes, thread count và allocation rate. Nếu memory budget chặt, cache nhỏ hơn có thể là lựa chọn tốt dù có thêm một ít allocator work.

## 13. Buffer lớn và allocation đặc biệt

Buffer rất lớn có thể không phù hợp với size class thông thường. Allocator có thể cấp riêng, dùng chunk lớn hoặc áp dụng đường xử lý đặc biệt.

Rủi ro:

- Một vài buffer lớn chiếm phần lớn memory budget.
- Allocation lớn tạo peak memory khi copy hoặc transform.
- Buffer lớn được giữ lâu làm giảm khả năng phục vụ workload khác.
- Một request bất thường có thể làm pool tăng capacity đáng kể.

Nên đặt giới hạn kích thước request/body và giới hạn tổng bytes đang được giữ đồng thời. Nếu dữ liệu lớn, streaming theo chunk thường dễ kiểm soát hơn materialize toàn bộ vào một buffer.

## 14. ByteBuffer: position, limit, capacity và view

Java NIO ByteBuffer có ba giá trị quan trọng:

- capacity: số byte tối đa của vùng buffer.
- position: vị trí đọc/ghi tiếp theo.
- limit: ranh giới hiện tại của vùng được phép đọc/ghi.

clear() đặt position về 0 và limit về capacity; nó không xóa hoặc zero dữ liệu cũ.

flip() đặt limit bằng position hiện tại và position về 0 để chuyển từ ghi sang đọc.

rewind() đặt position về 0 nhưng giữ limit hiện tại.

### Slice và duplicate chia sẻ vùng nhớ

slice() tạo view của một phần vùng dữ liệu; duplicate() tạo view có position/limit độc lập. Nội dung nền vẫn được chia sẻ với buffer gốc.

~~~java
ByteBuffer parent = ByteBuffer.allocateDirect(4096);
parent.position(512);
parent.limit(1536);

ByteBuffer view = parent.slice();
ByteBuffer duplicate = parent.duplicate();
~~~

view và duplicate không phải hai vùng nhớ độc lập. Ghi qua một view có thể thay đổi byte mà view khác nhìn thấy. Thay đổi position/limit của view không nhất thiết thay đổi position/limit của buffer còn lại.

Nếu một vùng nhớ được tái sử dụng trong khi view cũ vẫn còn được dùng, dữ liệu có thể bị ghi đè ngoài dự kiến. Pool owner phải bảo đảm mọi borrower/view đã hoàn tất trước khi trả vùng nhớ.

## 15. ByteBuffer không có reference counting tường minh

ByteBuffer chuẩn không triển khai contract retain()/release() như Netty ByteBuf. Direct ByteBuffer được JVM quản lý vòng đời nội bộ; ứng dụng không thể gọi close() để bảo đảm native memory được thu hồi ngay.

Vì vậy:

- Không gọi một API release giả định trên ByteBuffer chuẩn.
- Không dùng reference counting Netty để quản lý ByteBuffer.
- Không tạo direct buffer tạm liên tục rồi trông chờ GC như cơ chế pool.
- Nếu cần reuse, dùng pool có ownership contract rõ ràng hoặc một allocator có lifecycle được tài liệu hóa.
- Không trả buffer về pool khi còn view, task hoặc I/O operation đang sử dụng vùng nhớ.

clear() chỉ reset metadata position/limit/mark; nó không giải phóng memory, không xóa byte và không trả buffer cho pool.

## 16. Reference counting trong Netty ByteBuf

Netty ByteBuf có reference count. Khi tạo buffer, reference count thường bắt đầu ở 1. Mỗi lần chuyển quyền sử dụng cần tuân thủ contract:

- retain() tăng reference count khi thêm một owner cần giữ buffer.
- release() giảm reference count khi owner hoàn tất.
- Khi reference count về 0, buffer được giải phóng hoặc trả về allocator/pool theo implementation.

Mỗi lần retain bổ sung phải có một release tương ứng. Nếu release quá nhiều, buffer có thể bị giải phóng khi vẫn còn người dùng. Nếu thiếu release, buffer bị giữ lại và có thể gây leak.

~~~java
ByteBuf buffer = allocator.buffer(1024);
try {
    buffer.writeBytes(payload);
    process(buffer);
} finally {
    buffer.release();
}
~~~

Ví dụ giả định code hiện tại sở hữu reference ban đầu và process() chỉ mượn buffer, không giữ lại sau khi trả về. Nếu process() chuyển ownership hoặc retain buffer cho tác vụ bất đồng bộ, hợp đồng phải được thay đổi tương ứng.

## 17. Derived ByteBuf: slice, duplicate và retained view

Netty có các API tạo view như slice(), duplicate() và readSlice(). Các derived buffer thông thường chia sẻ reference count với buffer gốc và không tự động tăng count chỉ vì view được tạo.

Các API dạng retainedSlice() hoặc retainedDuplicate() tạo view đồng thời tăng reference count để view có thể sống độc lập theo contract của API.

~~~java
ByteBuf parent = allocator.buffer(1024);
ByteBuf view = parent.slice(0, 128);

// view chia sẻ reference count với parent.
// Không release parent rồi tiếp tục dùng view.
~~~

Nếu view cần tồn tại sau khi owner parent release, dùng API retained tương ứng và release view đúng một lần:

~~~java
ByteBuf parent = allocator.buffer(1024);
ByteBuf child = parent.retainedSlice(0, 128);

try {
    useLater(child);
} finally {
    child.release();
    parent.release();
}
~~~

Ví dụ trên chỉ đúng nếu useLater() hoàn tất đồng bộ trước khi finally chạy. Nếu useLater() giữ child bất đồng bộ, quyền release child phải được chuyển cho completion/cancellation handler của tác vụ đó.

## 18. Chuyển ownership qua pipeline bất đồng bộ

Một buffer được gửi sang event loop hoặc worker khác có thể tiếp tục được sử dụng sau khi method hiện tại kết thúc. Owner ban đầu không được release trước khi bên nhận hoàn tất.

Có hai cách phổ biến:

1. Chuyển ownership: caller không còn sử dụng hoặc release sau khi handoff thành công; bên nhận chịu trách nhiệm release.
2. Chia sẻ reference: caller retain cho bên nhận, mỗi owner release đúng một lần khi hoàn tất.

Ví dụ minh họa chuyển ownership vào Netty outbound pipeline:

~~~java
ByteBuf message = allocator.buffer();
try {
    message.writeBytes(payload);
    ChannelFuture future = channel.writeAndFlush(message);

    // Sau khi handoff thành công, outbound pipeline quản lý message.
    message = null;
} finally {
    if (message != null) {
        message.release();
    }
}
~~~

Đoạn code minh họa cần được áp dụng theo contract của pipeline và phiên bản Netty. Sau khi outbound write nhận ownership, pipeline sẽ xử lý release; không release thêm từ caller. Nếu handoff thất bại trước khi ownership được chuyển, caller vẫn phải release buffer.

Nếu một buffer cần được giữ cho cả write operation và một callback khác, retain trước khi chuyển thêm owner và release trong callback khi hoàn tất. Không dựa vào thứ tự callback để đoán reference count.

## 19. Use-after-release và double release

Hai lỗi reference counting thường gặp:

### Use-after-release

Buffer đã có reference count bằng 0 nhưng code vẫn đọc hoặc ghi. Vùng nhớ có thể đã được trả về pool và cấp cho request khác, dẫn đến dữ liệu sai hoặc lỗi runtime.

### Double release

Một owner release hai lần hoặc hai thành phần cùng nghĩ mình sở hữu cùng một reference. Reference count có thể xuống dưới 0 và Netty báo lỗi hoặc phát sinh hành vi không hợp lệ.

Nguyên tắc:

- Mỗi reference phải có owner rõ ràng.
- Mỗi retain tạo thêm một nghĩa vụ release.
- Chỉ release reference mà component đang sở hữu.
- Không dùng buffer sau khi release.
- Không giữ view không-retained vượt qua lifetime của parent.
- Ghi rõ transfer ownership trong API và code review.

## 20. Leak detection và kiểm tra reference count

Netty có cơ chế leak detection để phát hiện một số ByteBuf không được release đúng cách. Mức phát hiện và overhead phụ thuộc cấu hình/phiên bản:

- Disabled: ít overhead nhất nhưng không chủ động phát hiện.
- Simple: lấy mẫu một phần allocation.
- Advanced: thu thập thêm thông tin truy cập.
- Paranoid: kiểm tra mạnh hơn, thường chỉ phù hợp cho test hoặc debug do overhead.

Tên mức và hành vi cần đối chiếu tài liệu Netty đang dùng. Không bật chế độ nặng nhất liên tục trong production nếu chưa đánh giá chi phí.

refCnt() hữu ích khi debug nhưng không nên dùng như cơ chế đồng bộ hóa. Giá trị có thể thay đổi ngay sau khi đọc nếu nhiều owner đang release.

Leak detector không thay thế ownership design. Một leak có thể chỉ xuất hiện ở đường exception, cancellation hoặc rejection hiếm gặp; cần test những đường thoát đó.

## 21. Pool reset: clear không đồng nghĩa zero dữ liệu

Trước khi tái sử dụng buffer, pool thường reset position/limit hoặc metadata để caller mới bắt đầu từ trạng thái dự kiến.

Với ByteBuffer:

- clear() reset position và limit.
- Nó không ghi zero vào byte.
- Byte cũ vẫn có thể đọc được nếu caller truy cập vùng đó trước khi ghi dữ liệu mới.

Nếu buffer có thể chứa dữ liệu nhạy cảm như token, credential, dữ liệu cá nhân hoặc payload bảo mật, cần chính sách zeroing trước khi trả pool hoặc trước khi cấp cho trust domain khác.

Zeroing có chi phí CPU tỷ lệ với số byte được xóa. Cân nhắc phạm vi bảo mật, kích thước và tần suất; không bỏ qua yêu cầu xóa dữ liệu nhạy cảm chỉ để tối ưu benchmark.

## 22. Streaming giảm peak memory nhưng cần buffer budget

Đọc toàn bộ response lớn vào một byte array làm peak memory tăng theo kích thước payload. Streaming chia dữ liệu thành chunk nhỏ:

~~~text
Input stream
    |
    v
Read chunk (e.g. 16 KiB)
    |
    v
Process / transform
    |
    v
Write downstream
    |
    v
Return chunk buffer
    |
    +---- repeat until EOF
~~~

Nếu mỗi stream chỉ giữ một chunk 16 KiB và có 200 stream đang hoạt động, memory payload tối thiểu cho chunk hiện tại xấp xỉ:

\[
200 \times 16\text{ KiB} = 3.125\text{ MiB}
\]

Con số này chưa tính buffer phụ, TLS, socket, object wrapper, queue, allocator overhead hoặc nhiều chunk được giữ đồng thời. Cần tính số chunk tối đa đang outstanding, không chỉ chunk size.

Streaming giúp giới hạn peak memory khi pipeline có thể xử lý và trả chunk đều đặn. Nếu downstream chậm và ứng dụng tiếp tục đọc, buffer vẫn tích lũy.

## 23. Backpressure để giới hạn buffer outstanding

Backpressure điều tiết tốc độ producer theo khả năng consumer. Nếu producer tạo buffer nhanh hơn consumer xử lý, số buffer outstanding tăng và pool có thể cạn.

Các cách kiểm soát:

- Bounded queue chứa chunk.
- Giới hạn số request hoặc stream đồng thời.
- Semaphore giới hạn tổng byte đang được giữ.
- Reactive demand hoặc pull-based reading.
- Dừng đọc khi downstream chưa sẵn sàng.
- Timeout/cancel stream nếu consumer không tiến triển.

Không chỉ giới hạn số buffer nếu kích thước buffer biến động mạnh. Một pool có 100 slot nhưng mỗi slot có thể là 64 KiB hoặc 16 MiB sẽ có memory budget rất khác.

### Budget theo byte

Đặt:

- N: số buffer outstanding tối đa.
- S_max: kích thước buffer tối đa.
- B_metadata: metadata và allocator overhead dự kiến.

Một giới hạn bảo thủ:

\[
B_{\text{pool}} \leq N \times S_{\max}
+ B_{\text{metadata}}
\]

Nếu pool có nhiều size class, tính tổng theo từng class:

\[
B_{\text{pool}} =
\sum_i N_i \times S_i + B_{\text{metadata}}
\]

Đây là budget capacity; memory thực tế có thể lớn hơn do page/chunk rounding, cache và allocator metadata.

## 24. Pool buffer và giới hạn container

Direct buffer, native allocator và memory-mapped region có thể nằm ngoài heap nhưng vẫn tiêu thụ memory của process/container.

Không chỉ theo dõi Xmx. Cần xem:

- Heap used/committed.
- Direct buffer pool capacity và memory used.
- Native memory nếu có công cụ theo dõi.
- RSS hoặc working set của process.
- Container memory current/limit.
- Thread stack, code cache, metaspace và native library allocation.
- Buffer pool retained capacity và in-use bytes.

Một JVM có heap còn thấp nhưng container memory gần limit vẫn có thể bị OOM kill. Pooled direct memory có thể giữ lại sau khi tải giảm; cần đối chiếu in-use với retained/allocated capacity và eviction policy.

## 25. Đo buffer pool utilization và fragmentation

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| Requested bytes | Tổng byte caller thực sự yêu cầu |
| Allocated bytes | Tổng capacity allocator đã cấp |
| In-use bytes | Capacity hiện được caller giữ |
| Idle/cached bytes | Capacity pool giữ để tái sử dụng |
| Max/retained bytes | Giới hạn hoặc lượng memory pool giữ |
| Allocation count/rate | Số lần cấp buffer |
| Reuse/cache hit rate | Tỷ lệ request được phục vụ từ buffer có sẵn |
| Allocation miss | Request phải tạo chunk hoặc buffer mới |
| Wait time | Thời gian chờ buffer nếu pool có blocking acquire |
| Release count | Số buffer được trả về |
| Leak/outstanding count | Buffer chưa được trả hoặc còn owner |

Có thể ước lượng internal waste:

\[
W_{\text{internal}} =
B_{\text{allocated}} - B_{\text{requested}}
\]

Chỉ số này cần cùng phạm vi và thời điểm đo. Không lấy tổng requested bytes của một cửa sổ rồi trừ allocated bytes hiện tại vì hai số không cùng semantics.

Không phải allocator nào cũng có metric external fragmentation. Nếu không có largest free block hoặc allocator-specific diagnostic, ghi nhận là không đo được thay vì suy luận từ RSS.

## 26. Đo chi phí reuse so với allocation mới

Benchmark nên so sánh hai đường:

1. Cấp phát buffer mới, dùng, rồi để cơ chế quản lý vòng đời thu hồi.
2. Acquire buffer từ pool, dùng, reset và release.

Đo:

- Throughput và allocations/second.
- p50/p95/p99 operation latency.
- CPU time.
- GC allocation rate và pause.
- Direct memory/RSS peak.
- Pool hit/miss và retained bytes.
- Contention hoặc lock wait.
- Hành vi khi tải giảm về gần 0.

Dùng cùng payload size distribution, concurrency, warmup và thời gian chạy. Tránh chỉ benchmark một kích thước buffer hoặc một thread vì pool có thể có contention khi chạy production.

Một pool có thể tăng throughput nhưng làm retained memory gấp nhiều lần. Quyết định cần cân bằng latency, CPU và memory headroom.

## 27. Khi nào nên giảm hoặc tắt pooling?

Pooling có thể gây hại nếu:

- Buffer nhỏ và cấp phát mới đã rất rẻ.
- Request size phân tán khiến internal waste cao.
- Pool giữ quá nhiều idle memory.
- Thread-local cache làm memory phân mảnh theo thread.
- Lock/atomic contention cao.
- Buffer có lifetime dài và khó xác định owner.
- Việc reset hoặc zeroing tốn nhiều CPU.
- Allocation rate thấp nên reuse không tạo lợi ích đo được.

Có thể thử giảm cache, giảm retained capacity, giới hạn số arena hoặc tắt pool trong benchmark có kiểm soát. Không thay đổi cấu hình production chỉ dựa trên một phép đo ngắn; xác nhận cả peak traffic và memory pressure.

## 28. Chính sách eviction và thu nhỏ pool

Pool có thể giữ idle buffer vô thời hạn hoặc giảm capacity sau một thời gian không hoạt động. Chính sách thường gồm:

- Maximum retained bytes.
- Maximum idle buffers theo size class.
- Idle timeout.
- Eviction theo đợt.
- Giới hạn cache theo thread.
- Loại bỏ buffer lớn hoặc ít được dùng.

Eviction giúp trả bớt memory nhưng có thể làm allocation churn tăng khi traffic quay lại. Nếu eviction diễn ra quá thường xuyên, pool liên tục giải phóng rồi cấp phát lại.

Chọn idle timeout và retained cap dựa trên chu kỳ traffic. Workload có burst theo phút có thể cần giữ cache lâu hơn workload chỉ chạy một lần mỗi giờ.

## 29. Các lỗi ownership thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Trả buffer về pool khi async task còn dùng | Dữ liệu bị ghi đè hoặc corrupt | Chuyển ownership hoặc retain đúng contract |
| Quên release ByteBuf | Leak và tăng direct memory | Release trong finally hoặc completion handler |
| Release ByteBuf hai lần | Reference count xuống 0 quá sớm hoặc lỗi runtime | Một nghĩa vụ release cho mỗi reference |
| Dùng slice sau khi parent đã release | Use-after-release | Dùng retained view nếu cần lifetime riêng |
| Nghĩ ByteBuffer.clear() xóa dữ liệu | Dữ liệu cũ có thể lộ cho caller sau | Zeroing khi yêu cầu bảo mật |
| Pool mọi buffer nhỏ | Tăng contention và retained memory | Benchmark với allocation mới |
| Chỉ giới hạn số buffer | Buffer lớn làm vượt byte budget | Giới hạn tổng outstanding bytes |
| Cache theo thread không giới hạn | Memory retained tăng theo thread count | Giới hạn cache và số thread |
| Chỉ nhìn heap khi direct memory tăng | Bỏ sót container OOM | Theo dõi direct/native/RSS/container |
| Chỉ nhìn RSS để kết luận leak | Nhầm idle retention với leak | So sánh in-use, idle, refcount và release |
| Producer đọc nhanh hơn consumer | Queue/chunk outstanding tăng | Backpressure và bounded queue |

## 30. Runbook khi buffer memory tăng

Khi direct memory hoặc RSS tăng:

1. Xác định heap, direct, mapped và native memory nào đang tăng.
2. So sánh requested, allocated, in-use và idle/cached bytes.
3. Kiểm tra allocation rate và pool hit/miss.
4. Xem số stream/request đang hoạt động và chunk outstanding.
5. Kiểm tra buffer lease duration hoặc ByteBuf reference count/leak report.
6. Tìm đường exception, cancellation, rejection và async handoff thiếu release.
7. Kiểm tra thread-local cache, arena count và retained cap.
8. Xác nhận container memory headroom.
9. Giảm concurrency hoặc áp dụng backpressure nếu producer vượt consumer.
10. Thay đổi cache/eviction sau khi xác định nguyên nhân và kiểm chứng bằng load test.

Không kết luận leak chỉ vì RSS không giảm ngay sau khi traffic hạ. Pool có thể giữ memory idle để reuse. Cần xác định in-use/reference count có tiếp tục tăng hoặc không được trả hay không.

## 31. Checklist pool buffer

- [ ] Đã xác định buffer là heap, direct hay pooled.
- [ ] Đã đo size distribution và allocation rate.
- [ ] Có maximum retained bytes và outstanding bytes.
- [ ] Đã phân biệt requested bytes với allocated capacity.
- [ ] Đã đánh giá internal fragmentation theo size class.
- [ ] Chỉ gọi external fragmentation khi allocator có metric phù hợp.
- [ ] Đã đo in-use, idle, cache hit/miss và allocation churn.
- [ ] Đã đánh giá arena và thread-local cache theo thread count.
- [ ] ByteBuffer view không sống lâu hơn vùng nhớ nền.
- [ ] Không nhầm ByteBuffer.clear() với zeroing hoặc release.
- [ ] Netty ByteBuf có một owner rõ ràng cho mỗi reference.
- [ ] Mỗi retain có release tương ứng.
- [ ] Derived view dùng retained API khi cần lifetime độc lập.
- [ ] Async handoff chuyển ownership hoặc retain đúng contract.
- [ ] Exception, cancellation và rejection đều có cleanup.
- [ ] Streaming có chunk size và byte budget hữu hạn.
- [ ] Producer chịu backpressure khi consumer chậm.
- [ ] Theo dõi direct/native memory cùng heap và container RSS.
- [ ] Benchmark pooling với workload và concurrency gần production.
- [ ] Có runbook phân biệt leak, retention và fragmentation.

Pool buffer có thể giảm allocation churn và latency khi workload cấp phát lặp lại, nhưng đổi lại là chi phí quản lý, contention và memory retention. Size class giúp tái sử dụng nhanh nhưng có thể tạo internal fragmentation; arena và thread-local cache giảm tranh chấp nhưng có thể giữ thêm memory. Cần đo requested/allocated/in-use/idle bytes, acquire wait, lease duration, hit/miss và direct memory. Với streaming, giới hạn chunk và tổng byte outstanding rồi áp dụng backpressure. Với Netty ByteBuf, ownership và reference count phải rõ ràng ở mọi handoff; với ByteBuffer chuẩn, không có retain/release tường minh. Chỉ giữ pool khi benchmark cho thấy lợi ích về throughput hoặc latency đáng giá so với memory footprint.
