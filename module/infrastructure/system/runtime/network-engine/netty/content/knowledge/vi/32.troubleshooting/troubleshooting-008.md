# OutOfDirectMemoryError và áp lực bộ nhớ ngoài heap

Trong ứng dụng Netty, dữ liệu mạng thường được lưu trong `ByteBuf`. Khi allocator cấp phát vùng nhớ trực tiếp (direct memory), phần dữ liệu này nằm ngoài Java heap. Vì vậy, ứng dụng có thể còn nhiều heap trống nhưng vẫn gặp `OutOfDirectMemoryError` hoặc lỗi cấp phát direct buffer. Sự cố thường xuất hiện khi bộ nhớ được giữ lâu hơn dự kiến, một nhánh xử lý quên giải phóng `ByteBuf`, hàng đợi outbound tăng nhanh, hoặc giới hạn direct memory không phù hợp với tải thực tế.

Bài học này thuộc chương **Chẩn đoán sự cố** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Phạm vi module là xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; đồng thời rèn kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Nội dung tập trung vào cách nhận diện áp lực bộ nhớ ngoài heap, thu thập bằng chứng và chọn biện pháp xử lý theo nguyên nhân.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt Java heap, direct memory và các vùng native memory khác của tiến trình.
- Giải thích vì sao Netty dùng direct `ByteBuf`, allocator pool có thể giữ bộ nhớ để tái sử dụng và vì sao số liệu bộ nhớ cao chưa đủ kết luận có memory leak.
- Phân loại các nguyên nhân thường gặp: quên `release()`, giữ tham chiếu quá lâu, hàng đợi không giới hạn, payload lớn, tải tăng đột biến và cấu hình giới hạn không phù hợp.
- Thu thập số liệu từ Netty allocator, `BufferPoolMXBean`, JVM và hệ điều hành để tìm điểm tăng bộ nhớ.
- Sửa đúng vòng đời `ByteBuf`, giới hạn dữ liệu đầu vào, áp dụng backpressure và thiết lập ngân sách bộ nhớ có tính đến giới hạn container.

## 1. Direct memory nằm ở đâu?

Java heap chứa các đối tượng Java và được garbage collector quản lý. Direct buffer có vùng dữ liệu nằm ngoài heap; đối tượng `ByteBuffer` hoặc `ByteBuf` đại diện cho vùng dữ liệu đó vẫn có phần metadata và wrapper nằm trên heap. Khi heap còn chỗ, tiến trình vẫn có thể hết direct memory vì hai ngân sách này khác nhau.

Netty cung cấp `ByteBuf` để ứng dụng làm việc với dữ liệu nhị phân. `ByteBuf` có thể dựa trên heap hoặc direct memory. Direct buffer thường hữu ích cho I/O vì có thể giảm bước sao chép giữa vùng nhớ của JVM và vùng nhớ native mà transport sử dụng. Hiệu quả cụ thể phụ thuộc JDK, hệ điều hành, transport và đường đi dữ liệu; direct memory không tự động làm mọi thao tác nhanh hơn.

Không nên đồng nhất direct memory với toàn bộ native memory. Tiến trình JVM còn sử dụng native memory cho metaspace, code cache, thread stack, thư viện native, cấu trúc nội bộ của JVM và các thành phần khác. Một tiến trình có thể gặp áp lực native memory dù direct buffer chưa chạm giới hạn.

### Các giới hạn liên quan

`-XX:MaxDirectMemorySize` đặt giới hạn cho dung lượng direct buffer được JVM quản lý theo cơ chế của JDK. Ví dụ:

~~~text
-XX:MaxDirectMemorySize=512m
~~~

Giá trị thực tế đang áp dụng cần được kiểm tra trên chính JVM đang chạy. Khi không cấu hình rõ, giá trị mặc định phụ thuộc triển khai JVM và phiên bản; không nên suy ra giới hạn chỉ từ `-Xmx` mà bỏ qua cờ JVM và cách allocator cấp phát.

Netty có các đường cấp phát direct buffer khác nhau tùy phiên bản, JDK và cấu hình. Một số đường dùng cơ chế quản lý của JDK; một số phiên bản/cấu hình có thể dùng vùng nhớ direct không qua cleaner thông thường và theo dõi ngân sách qua tiện ích nội bộ của Netty. Vì vậy, thông báo lỗi, số liệu Netty và số liệu `BufferPoolMXBean` có thể không hoàn toàn trùng nhau. Khi điều tra, hãy ghi nhận phiên bản Netty/JDK và loại allocator thực tế.

### Nhận diện thông báo lỗi

| Dấu hiệu | Ý nghĩa cần kiểm tra |
|---|---|
| `io.netty.util.internal.OutOfDirectMemoryError` | Netty không thể cấp phát direct memory theo giới hạn mà đường cấp phát của Netty đang áp dụng. Kiểm tra allocator, dung lượng đang dùng và các `ByteBuf` còn được giữ. |
| `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory` | JDK từ chối cấp phát direct buffer theo ngân sách direct memory của JVM. Kiểm tra `MaxDirectMemorySize`, số liệu buffer pool và vòng đời buffer. |
| `OutOfMemoryError: Java heap space` | Heap đã cạn; có thể liên quan đến wrapper, hàng đợi hoặc bản sao dữ liệu trên heap. Đây là một ngân sách khác với direct memory. |
| `unable to create native thread` hoặc tiến trình bị hệ điều hành/container kết thúc | Có thể là áp lực native memory, giới hạn số thread hoặc giới hạn bộ nhớ của hệ điều hành/container. Không xử lý bằng cách chỉ tăng direct memory. |

Tên và nội dung thông báo có thể khác theo phiên bản JDK/Netty. Hãy lưu đầy đủ stack trace và dòng lỗi đầu tiên để xác định bên nào từ chối cấp phát.

## 2. Netty allocator và vòng đời bộ nhớ

### Pooling không đồng nghĩa với leak

`PooledByteBufAllocator` tái sử dụng các vùng nhớ để giảm chi phí cấp phát và giải phóng liên tục. Allocator chia bộ nhớ thành các arena, chunk và các đơn vị nhỏ hơn để phục vụ những kích thước buffer khác nhau. Khi một `ByteBuf` được giải phóng, vùng nhớ có thể quay về pool để tái sử dụng thay vì được trả ngay cho hệ điều hành.

Do đó, số liệu bộ nhớ mà allocator đã giữ có thể vẫn cao sau khi một đợt tải kết thúc. Đây có thể là hành vi pooling bình thường. Cần phân biệt:

- **Bộ nhớ đã cấp phát/đã giữ bởi pool:** allocator đang sở hữu các vùng nhớ để phục vụ những lần cấp phát sau.
- **Bộ nhớ đang được buffer sống sử dụng:** các `ByteBuf` chưa được giải phóng hoặc còn tham chiếu hợp lệ.
- **Bộ nhớ tiến trình đang resident:** lượng trang nhớ thực tế đang cư trú trong RAM theo cách đo của hệ điều hành.

Ba đại lượng này không nhất thiết bằng nhau. Một biểu đồ duy nhất không đủ để kết luận có leak. Hãy quan sát xu hướng qua nhiều chu kỳ tải và đối chiếu với số buffer đang hoạt động, hàng đợi, lưu lượng và thời điểm kết nối đóng.

### Reference counting quyết định thời điểm giải phóng

Nhiều `ByteBuf` của Netty triển khai `ReferenceCounted`. Khi buffer được tạo, reference count thường bắt đầu từ một. `retain()` tăng số tham chiếu; `release()` giảm số tham chiếu. Khi bộ đếm về không, Netty có thể trả vùng nhớ về allocator hoặc giải phóng vùng nhớ theo cơ chế tương ứng.

Quy tắc thực hành:

1. Xác định handler hoặc thành phần nào đang sở hữu message tại mỗi điểm trong pipeline.
2. Thành phần tiêu thụ message phải giải phóng đúng một lần cho mỗi quyền sở hữu mà nó nắm giữ.
3. Nếu chuyển message sang handler kế tiếp bằng `ctx.fireChannelRead(msg)`, quyền sở hữu được chuyển tiếp; handler hiện tại không được giải phóng message sau khi đã chuyển.
4. Nếu giữ message để xử lý bất đồng bộ sau khi callback hiện tại kết thúc, phải giữ thêm tham chiếu bằng `retain()` hoặc tạo retained view phù hợp, rồi `release()` khi công việc hoàn tất.
5. Nếu tạo một buffer mới và chuyển nó cho outbound pipeline qua `write()` hoặc `writeAndFlush()`, pipeline nhận quyền sở hữu message. Không giải phóng lại buffer đó như thể vẫn còn sở hữu nó.

`SimpleChannelInboundHandler` mặc định tự giải phóng message sau khi `channelRead0()` kết thúc. Nếu cần giữ hoặc chuyển message ra khỏi vòng đời callback, phải tăng reference count trước khi callback kết thúc. Với `ChannelInboundHandlerAdapter`, handler thường tự quản lý việc giải phóng nếu nó tiêu thụ message.

Ví dụ: handler tiêu thụ hoàn toàn một `ByteBuf` và không chuyển nó xuống pipeline:

~~~java
public final class InspectHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            ByteBuf in = (ByteBuf) msg;
            inspect(in);
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }

    private void inspect(ByteBuf in) {
        // Đọc dữ liệu trong giới hạn readerIndex()/writerIndex().
    }
}
~~~

Ví dụ này chỉ phù hợp khi handler thực sự tiêu thụ message. Nếu handler cần chuyển message nguyên vẹn xuống bước tiếp theo, hãy chuyển tiếp nó và để handler nhận tiếp quản lý vòng đời:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg); // Chuyển quyền sở hữu xuống handler tiếp theo.
}
~~~

Khi cần giữ một lát cắt của buffer gốc sau callback, dùng retained view:

~~~java
ByteBuf part = in.retainedSlice(offset, length);
submitForAsyncProcessing(part); // Thành phần nhận phải release khi xong.
~~~

`slice()` và `duplicate()` thông thường tạo view dùng chung vùng nhớ nhưng không tự tăng reference count. Nếu view sống lâu hơn buffer gốc, hãy dùng biến thể retained hoặc gọi `retain()` đúng cách. Cần có hợp đồng rõ ràng về thành phần nào giải phóng view.

## 3. Những nguyên nhân thường gặp

### 3.1. Quên giải phóng hoặc giữ tham chiếu sai

Đây là nhóm nguyên nhân cần kiểm tra sớm khi bộ nhớ tăng dần theo thời gian. Lỗi thường xuất hiện trong handler tự viết, nhánh xử lý lỗi, callback bất đồng bộ, bộ giải mã tùy chỉnh hoặc logic tạo bản sao/retained slice.

Các mẫu lỗi phổ biến:

- Handler tiêu thụ `ByteBuf` nhưng không gọi `release()`.
- Gọi `retain()` để đưa buffer vào executor nhưng quên giải phóng trong cả nhánh thành công lẫn nhánh thất bại.
- Tạo `retainedSlice()` cho một tác vụ nhưng tác vụ bị hủy hoặc bị loại khỏi hàng đợi mà không giải phóng.
- Giải phóng message sau khi đã chuyển nó cho handler khác, gây lỗi `IllegalReferenceCountException` ở bước sau.
- Dùng `SimpleChannelInboundHandler` nhưng giữ message ra ngoài callback mà không `retain()`; lỗi có thể xuất hiện dưới dạng buffer đã bị giải phóng trước khi tác vụ bất đồng bộ đọc nó.

Leak không nhất thiết làm heap tăng tương ứng. Wrapper có thể nhỏ trong khi vùng dữ liệu direct lớn hơn nhiều.

### 3.2. Hàng đợi giữ buffer lâu hơn tốc độ giải phóng

Một ứng dụng có thể quản lý reference count đúng nhưng vẫn hết direct memory nếu nó nhận dữ liệu nhanh hơn tốc độ xử lý. Ví dụ, mỗi message được chuyển vào một queue để chờ ghi cơ sở dữ liệu hoặc chờ một dịch vụ khác. Nếu queue không giới hạn, mỗi phần tử có thể giữ một `ByteBuf` sống trong thời gian dài.

Tình huống tương tự xảy ra khi:

- Tác vụ blocking được gửi vào executor không giới hạn trong khi EventLoop tiếp tục đọc dữ liệu.
- Kết nối chậm nhận dữ liệu outbound, khiến pending write bytes tăng.
- Một downstream service chậm làm tích tụ request đang chờ phản hồi.
- Ứng dụng giữ payload gốc trong cache hoặc retry queue thay vì lưu dữ liệu đã được giới hạn/kích thước phù hợp.

Trong nhóm này, việc thêm `release()` tùy tiện có thể gây use-after-release. Cần giới hạn lượng công việc đang chờ, thiết kế backpressure và chỉ giải phóng khi quyền sở hữu thực sự kết thúc.

### 3.3. Payload lớn hoặc dữ liệu đầu vào không có giới hạn

Một kết nối đơn lẻ có thể yêu cầu buffer rất lớn nếu protocol cho phép frame không giới hạn hoặc decoder chờ đủ dữ liệu. Các điểm cần xem lại gồm:

- Giới hạn kích thước frame trong decoder.
- Giới hạn nội dung trong `HttpObjectAggregator` hoặc thành phần gom message tương tự.
- Cách xử lý `Content-Length` và dữ liệu phân mảnh qua nhiều lần đọc.
- Cơ chế chống client gửi header/body kéo dài hoặc không hoàn tất frame.
- Số lượng kết nối đồng thời và kích thước dữ liệu tối đa trên mỗi kết nối.

Giới hạn một message là chưa đủ nếu số message đồng thời không bị giới hạn. Hãy tính ngân sách theo cả kích thước tối đa và mức đồng thời.

### 3.4. Tải tăng đột biến và ngân sách direct memory quá thấp

Một cấu hình có thể hoạt động trong kiểm thử nhỏ nhưng thất bại khi số kết nối, kích thước message hoặc số tác vụ đồng thời tăng. Nếu dữ liệu cho thấy buffer được giải phóng đúng và bộ nhớ trở về mức ổn định sau tải, có thể ngân sách hiện tại không đủ cho tải hợp lệ.

Tuy vậy, không nên tăng `MaxDirectMemorySize` ngay khi thấy lỗi. Trước hết cần xác định:

- Direct memory thực tế đang được cấp phát bởi JDK hay bởi đường cấp phát của Netty.
- Giới hạn đang áp dụng và dung lượng tiến trình/container còn lại.
- Đỉnh sử dụng trong điều kiện tải dự kiến, bao gồm burst và thời gian downstream chậm.
- Mức bộ nhớ dành cho heap, metaspace, thread stack, code cache và thư viện native.

Tăng direct memory trong container có giới hạn RAM thấp có thể đẩy tổng RSS vượt giới hạn và khiến hệ điều hành kết thúc tiến trình.

### 3.5. Nhiều nguồn native memory cùng gây áp lực

Netty không phải thành phần duy nhất sử dụng native memory. TLS provider, compression library, database driver, thư viện JNI và các thành phần khác có thể cấp phát native memory riêng. Nếu direct buffer metrics ổn định nhưng RSS vẫn tăng, hãy mở rộng điều tra sang các nguồn này và giới hạn bộ nhớ của container.

## 4. Quy trình chẩn đoán có bằng chứng

### Bước 1: Ghi nhận bối cảnh và stack trace

Thu thập thông tin tại thời điểm lỗi:

- Toàn bộ stack trace và thông báo cấp phát thất bại.
- Phiên bản JDK, Netty, transport và allocator đang dùng.
- Các cờ JVM liên quan đến heap/direct memory, giới hạn RAM container và mức sử dụng bộ nhớ của tiến trình.
- Số kết nối đang hoạt động, tốc độ nhận/gửi, kích thước message, số request đang xử lý và độ dài các queue.
- Thời điểm triển khai, thay đổi cấu hình hoặc thay đổi lưu lượng gần nhất.

Stack trace giúp phân biệt lỗi phát sinh khi allocator của Netty cấp phát hay khi JDK tạo direct `ByteBuffer`. Đây là bước quan trọng để chọn đúng nguồn số liệu tiếp theo.

### Bước 2: Quan sát Netty allocator

Với `PooledByteBufAllocator`, có thể đọc metric để theo dõi bộ nhớ allocator đã giữ. Ví dụ:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
PooledByteBufAllocatorMetric metric = allocator.metric();

long directBytes = metric.usedDirectMemory();
long heapBytes = metric.usedHeapMemory();
~~~

Đưa các giá trị này vào hệ thống metrics theo chu kỳ và gắn nhãn theo instance. Tên metric/API có thể khác nếu ứng dụng dùng allocator khác hoặc phiên bản Netty khác. Một số allocator không cung cấp số liệu tương ứng; giá trị không khả dụng không được diễn giải thành zero.

Metric `usedDirectMemory()` phản ánh bộ nhớ mà allocator báo cáo đang sử dụng/giữ theo cách triển khai của nó. Nó không phải phép đo chính xác số byte payload của mọi message còn sống. Hãy kết hợp với pending bytes, số message đang xử lý và số liệu hệ điều hành.

### Bước 3: Đọc số liệu direct buffer của JDK

JDK cung cấp `BufferPoolMXBean` để quan sát các buffer pool, thường có pool tên `direct` và `mapped`:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    if ("direct".equals(pool.getName())) {
        long count = pool.getCount();
        long capacity = pool.getTotalCapacity();
        long memoryUsed = pool.getMemoryUsed();
        // Xuất count, capacity và memoryUsed thành metrics.
    }
}
~~~

`getTotalCapacity()` là tổng capacity của buffer trong pool; `getMemoryUsed()` là ước lượng bộ nhớ được dùng cho pool. Chúng không nhất thiết bằng nhau. Giá trị có thể không khả dụng tùy implementation. Đặc biệt, số liệu này có thể không bao gồm mọi vùng nhớ do Netty cấp phát qua cơ chế no-cleaner. Vì vậy, không dùng `BufferPoolMXBean` một mình để kết luận Netty không giữ direct memory.

### Bước 4: Kiểm tra cấu hình JVM và native memory

Trên máy có quyền truy cập tiến trình, các lệnh sau giúp xác minh cấu hình:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Nếu Native Memory Tracking (NMT) đã được bật từ lúc JVM khởi động, có thể xem tổng quan:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT cần được bật trước, ví dụ bằng `-XX:NativeMemoryTracking=summary` hoặc `detail`, và có chi phí theo dõi. NMT hữu ích để phân tích nhiều nhóm native memory của JVM nhưng không phải công cụ đo chính xác mọi cấp phát native từ thư viện bên thứ ba. Không bật được NMT sau khi sự cố đã xảy ra để truy ngược đầy đủ các cấp phát trước đó.

Đồng thời quan sát RSS/working set và giới hạn memory của container. So sánh tổng thể: heap committed/used, direct memory, metaspace, thread count, native memory và phần bộ nhớ còn lại cho hệ điều hành. Nếu tổng RSS tiến sát giới hạn container trong khi direct metrics còn thấp, hãy tìm thêm nguồn native memory.

### Bước 5: Bật leak detection có kiểm soát

Netty có `ResourceLeakDetector` để phát hiện một số trường hợp `ByteBuf` được thu hồi mà không được giải phóng đúng cách. Có thể tăng mức kiểm tra bằng system property lúc khởi động:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Các mức thường dùng gồm `DISABLED`, `SIMPLE`, `ADVANCED` và `PARANOID`. Mức cao hơn tăng khả năng phát hiện nhưng cũng tăng chi phí CPU và metadata theo dõi. Dùng `ADVANCED` hoặc `PARANOID` trong môi trường tái hiện lỗi hoặc trong khoảng thời gian chẩn đoán có kiểm soát; không bật mức nặng lâu dài trên hệ thống tải cao nếu chưa đánh giá overhead.

Leak detector có thể báo vị trí truy cập gần nơi buffer bị rò rỉ, nhưng không phải lúc nào cũng chỉ ra chính xác nơi thiếu `release()`. Nó cũng không thay thế việc kiểm tra các queue đang giữ buffer hợp lệ. Không thấy cảnh báo không chứng minh chắc chắn ứng dụng không có lỗi vòng đời.

### Bước 6: Đối chiếu xu hướng với tải

Quan sát đồng thời các chuỗi thời gian:

- `usedDirectMemory` của allocator và direct buffer pool của JDK.
- Heap used, GC pause và tốc độ cấp phát heap.
- Số kết nối, số request đang xử lý, số tác vụ trong executor và độ dài queue.
- Số byte chờ ghi, trạng thái writable của channel và tốc độ hoàn tất write.
- RSS/working set, giới hạn container và số thread.

Một số cách đọc tín hiệu:

| Quan sát | Hướng điều tra |
|---|---|
| Direct memory tăng dần qua nhiều chu kỳ tải, không giảm sau khi công việc hoàn tất | Kiểm tra leak, retained buffer, callback bị bỏ quên và queue giữ tham chiếu. |
| Direct memory tăng cùng pending write bytes, rồi giảm khi downstream phục hồi | Áp lực do backlog; cần backpressure và giới hạn queue. |
| Allocator metric cao nhưng ổn định sau burst, lưu lượng đã giảm và không còn buffer sống bất thường | Có thể pool đang giữ chunk để tái sử dụng; tiếp tục theo dõi qua nhiều chu kỳ thay vì kết luận leak. |
| Direct metrics ổn định nhưng RSS tăng | Kiểm tra native memory khác, thread stack, TLS/compression/JNI và giới hạn container. |
| Lỗi chỉ xuất hiện khi một frame lớn hoặc nhiều frame đến đồng thời | Kiểm tra giới hạn frame, số request đồng thời và ngân sách bộ nhớ theo kết nối. |

## 5. Khắc phục theo nguyên nhân

### Sửa quyền sở hữu và reference counting

Với mỗi nhánh xử lý, viết rõ ai sở hữu message trước và sau lời gọi. Khi chuyển message, chuyển quyền sở hữu đúng một lần. Khi giữ message qua ranh giới callback hoặc executor, tăng tham chiếu trước khi callback kết thúc và giải phóng trong `finally` của tác vụ nhận.

Ví dụ đưa một retained buffer vào executor:

~~~java
ByteBuf retained = input.retainedDuplicate();
try {
    executor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
~~~

Đoạn mã giả định `input` vẫn thuộc quyền sở hữu của handler hiện tại và executor nhận quyền sở hữu `retained` khi submit thành công. Nếu executor có thể hủy tác vụ sau khi nhận, chính sách hủy phải giải phóng buffer chưa được xử lý. Cần tránh hai bên cùng giải phóng một tham chiếu.

Nếu tác vụ không thể được xếp hàng, hãy xử lý nhánh từ chối ngay lập tức. Một queue có giới hạn nhưng bỏ quên việc giải phóng phần tử khi bị loại bỏ vẫn có thể gây leak.

### Áp dụng backpressure cho outbound

Khi một channel ghi chậm, `ChannelOutboundBuffer` có thể giữ nhiều message. Cấu hình `WriteBufferWaterMark` đặt ngưỡng thấp/cao cho trạng thái writable:

~~~java
WriteBufferWaterMark waterMark = new WriteBufferWaterMark(
    32 * 1024,  // low watermark
    64 * 1024   // high watermark
);

bootstrap.childOption(ChannelOption.WRITE_BUFFER_WATER_MARK, waterMark);
~~~

Giá trị trên chỉ là ví dụ minh họa; cần chọn theo kích thước message, số channel, RAM được cấp và độ trễ chấp nhận được. Khi `channel.isWritable()` trả về `false`, ứng dụng nên giảm hoặc tạm dừng việc tạo thêm dữ liệu outbound. Khi channel writable trở lại, có thể tiếp tục gửi phần dữ liệu đang chờ trong một queue có giới hạn.

Với inbound, có thể tạm dừng đọc bằng `ChannelConfig.setAutoRead(false)` trong một số thiết kế, rồi bật lại khi downstream đã xử lý bớt backlog. Cần thiết kế rõ điều kiện bật lại, xử lý timeout và bảo đảm một channel không bị dừng đọc vô thời hạn. Backpressure tốt nhất là truyền tín hiệu ngược tới nguồn tạo tải khi protocol và kiến trúc cho phép.

Không giải quyết backlog bằng cách chỉ tăng watermark hoặc tăng kích thước queue. Làm vậy thường chuyển sự cố từ lỗi ghi chậm thành tiêu thụ bộ nhớ lớn hơn.

### Giới hạn frame và mức đồng thời

Đặt giới hạn kích thước message ngay tại decoder/aggregator, từ chối frame vượt giới hạn và đóng kết nối nếu protocol yêu cầu. Ví dụ, với decoder dựa trên length field, truyền `maxFrameLength` hữu hạn vào `LengthFieldBasedFrameDecoder`. Không tin trực tiếp kích thước do client khai báo mà không kiểm tra giới hạn và tính hợp lệ.

Ngoài giới hạn từng frame, cần có giới hạn tổng thể cho:

- Số request đồng thời trên mỗi channel.
- Số tác vụ đang chờ trong executor.
- Tổng byte payload đang giữ trong queue.
- Số kết nối đồng thời và số phiên đang tải dữ liệu lớn.
- Thời gian tối đa một message được phép nằm trong trạng thái chưa xử lý.

Giới hạn theo byte thường có ý nghĩa hơn giới hạn theo số phần tử khi kích thước message biến động mạnh.

### Điều chỉnh ngân sách direct memory

Chỉ tăng `-XX:MaxDirectMemorySize` sau khi đã loại trừ leak và backlog không kiểm soát, đồng thời có số liệu về tải hợp lệ. Ước lượng ngân sách dựa trên số channel đồng thời, số message đang xử lý, kích thước buffer, dữ liệu pending outbound, allocator pooling và các vùng native memory khác.

Ví dụ cấu hình:

~~~text
-Xmx2g
-XX:MaxDirectMemorySize=512m
~~~

Đây không phải cặp giá trị khuyến nghị chung. Tổng ngân sách cần nằm trong giới hạn RAM thực tế sau khi tính heap, direct memory, metaspace, code cache, thread stack, TLS/native libraries và phần dành cho hệ điều hành. Trong container, cần kiểm tra memory limit và RSS thực tế; tăng direct memory mà không tăng ngân sách container có thể làm tiến trình bị OOM-kill.

Thay đổi giới hạn nên đi kèm kiểm thử tải đại diện và theo dõi đỉnh sử dụng, thời gian giữ buffer, RSS, độ trễ và tỷ lệ lỗi. Không dùng `System.gc()` như biện pháp xử lý thường trực: nó không sửa lỗi reference counting, không giải quyết backlog và có thể gây pause.

## 6. Phòng ngừa trong thiết kế và kiểm thử

### Thiết kế quyền sở hữu rõ ràng

Ở mỗi handler, ghi rõ một trong các hành vi: tiêu thụ message, chuyển tiếp message, tạo message mới hoặc giữ message cho tác vụ bất đồng bộ. Tránh API mơ hồ khiến caller không biết ai phải giải phóng buffer. Với các hàm nhận `ByteBuf`, tài liệu/hợp đồng nên nói rõ hàm chỉ đọc, có giữ tham chiếu hay nhận quyền sở hữu.

Ưu tiên các cấu trúc tự động quản lý vòng đời khi phù hợp, nhưng vẫn hiểu rõ semantics của Netty. `try/finally` hữu ích khi handler tự tiêu thụ message; `SimpleChannelInboundHandler` hữu ích khi callback có vòng đời đồng bộ. Không dựa vào garbage collector để giải phóng `ByteBuf` đúng thời điểm.

### Kiểm thử reference count

`EmbeddedChannel` cho phép kiểm tra handler mà không cần mở socket thật. Kiểm thử nên bao gồm đường thành công, lỗi giải mã, exception trong xử lý, executor từ chối tác vụ và channel đóng khi còn message chờ.

Ví dụ khung kiểm thử:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(new MyInboundHandler());
ByteBuf input = Unpooled.directBuffer().writeInt(42);

channel.writeInbound(input);

// Kiểm tra kết quả nghiệp vụ và trạng thái reference count theo
// hợp đồng quyền sở hữu của handler.
channel.finishAndReleaseAll();
~~~

Không khẳng định mọi handler phải làm `input.refCnt()` bằng một giá trị cố định sau `writeInbound`; giá trị mong đợi phụ thuộc handler tiêu thụ, chuyển tiếp hay giữ buffer. Hãy viết assertion theo hợp đồng cụ thể của handler. `finishAndReleaseAll()` giúp giải phóng các message còn nằm trong EmbeddedChannel khi kết thúc kiểm thử.

### Kiểm thử tải và theo dõi vận hành

Kiểm thử tải cần có cả tải ổn định và burst, payload nhỏ và lớn, downstream chậm, client ngắt kết nối giữa chừng, ghi outbound bị nghẽn và executor từ chối tác vụ. Sau khi tải dừng, theo dõi xem bộ nhớ allocator có ổn định ở mức pool dự kiến hay tiếp tục tăng qua các chu kỳ.

Các metrics nên có:

- Netty allocator: direct/heap memory đã giữ, số arena hoặc số liệu pool nếu allocator cung cấp.
- JVM: heap, GC, direct buffer pool, thread count và native memory khi có NMT.
- Netty channel: trạng thái writable, pending outbound bytes và số kết nối.
- Ứng dụng: queue depth/queued bytes, request in-flight, kích thước frame và thời gian xử lý.
- Hệ điều hành/container: RSS/working set, memory limit và số lần OOM-kill.

Đặt cảnh báo theo xu hướng và ngân sách của dịch vụ. Cảnh báo chỉ dựa trên một ngưỡng allocator tuyệt đối có thể gây báo động giả vì pool có thể giữ bộ nhớ sau burst. Nên kết hợp ngưỡng với tốc độ tăng, thời gian duy trì, RSS và backlog.

## 7. Tình huống minh họa

Một gateway Netty nhận message từ nhiều client, giải mã thành `ByteBuf` rồi gửi tác vụ xử lý sang executor. Sau khi tăng lưu lượng, direct memory tăng liên tục và cuối cùng phát sinh `OutOfDirectMemoryError`. Heap vẫn còn nhiều dung lượng.

Nhóm vận hành thu thập các dữ liệu sau:

1. `PooledByteBufAllocatorMetric.usedDirectMemory()` tăng cùng số tác vụ đang chờ trong executor.
2. Direct buffer pool của JDK tăng ít hơn số liệu allocator, nên không thể dùng riêng JMX để đánh giá toàn bộ vùng nhớ Netty.
3. Queue của executor không có giới hạn theo byte; mỗi tác vụ giữ một retained view của message.
4. Khi downstream chậm, thời gian chờ tăng và các buffer được giữ lâu hơn. Leak detector không báo rõ leak vì các tham chiếu vẫn còn được giữ hợp lệ.

Nguyên nhân chính là backlog không giới hạn. Nhóm phát triển đặt giới hạn cho số byte đang chờ, xử lý trường hợp executor từ chối tác vụ và giải phóng retained view ở cả nhánh hoàn tất lẫn nhánh bị loại bỏ. Họ bổ sung cơ chế giảm đọc hoặc từ chối request khi backlog vượt ngưỡng, đồng thời giới hạn kích thước frame.

Sau khi sửa, kiểm thử lại với downstream chậm và burst. Số byte trong queue đạt ngưỡng rồi ổn định; channel chịu áp lực được giảm tốc; direct memory không còn tăng vô hạn và trở về mức pool ổn định sau khi tải kết thúc. Trong tình huống này, tăng `MaxDirectMemorySize` chỉ trì hoãn lỗi và làm tăng rủi ro vượt giới hạn RAM của container.

## 8. Runbook khi gặp lỗi

Khi sự cố xảy ra, thực hiện theo thứ tự:

1. Lưu stack trace đầy đủ, xác định lỗi đến từ Netty allocator hay JDK direct buffer.
2. Ghi nhận phiên bản JDK/Netty, allocator, `MaxDirectMemorySize`, heap limit và memory limit của container.
3. Chụp cùng thời điểm các số liệu allocator, JDK buffer pool, RSS, queue depth, pending outbound bytes, số kết nối và request in-flight.
4. Xác định xu hướng: tăng đơn điệu, tăng theo backlog, tăng theo burst hay RSS tăng trong khi direct metrics ổn định.
5. Bật leak detection ở mức phù hợp trong môi trường có thể tái hiện; rà soát `retain()`, `release()`, retained slice, callback bất đồng bộ và nhánh exception/cancel.
6. Giới hạn queue/frame/mức đồng thời và bổ sung backpressure nếu dữ liệu cho thấy buffer bị giữ do backlog.
7. Chỉ điều chỉnh direct memory sau khi đã tính ngân sách toàn tiến trình và kiểm thử tải đại diện.
8. Sau khi triển khai sửa lỗi, theo dõi ít nhất một chu kỳ tải cao và giai đoạn tải giảm để xác nhận bộ nhớ ổn định.

Khi xử lý khẩn cấp, có thể giảm tải, tạm dừng nhận thêm request hoặc loại bỏ các request vượt ngưỡng theo chính sách dịch vụ. Không giải phóng cưỡng bức các buffer vẫn đang được handler khác sử dụng; hành động đó có thể biến lỗi áp lực bộ nhớ thành lỗi truy cập vùng nhớ đã giải phóng và làm hỏng luồng xử lý.

## 9. Checklist rà soát

- [ ] Đã xác định chính xác loại lỗi và nơi phát sinh cấp phát thất bại.
- [ ] Đã kiểm tra giới hạn direct memory thực tế, cấu hình allocator và giới hạn RAM của tiến trình/container.
- [ ] Đã đối chiếu Netty allocator metrics, JDK buffer pool và RSS; hiểu rõ giới hạn của từng nguồn số liệu.
- [ ] Đã rà soát mọi `retain()`, `release()`, `retainedSlice()` và các nhánh lỗi/hủy tác vụ.
- [ ] Mọi queue giữ `ByteBuf` đều có giới hạn và chính sách giải phóng khi từ chối/hủy.
- [ ] Đã giới hạn kích thước frame, số request đồng thời và dữ liệu pending outbound.
- [ ] Đã có backpressure khi channel không writable hoặc downstream chậm.
- [ ] Đã kiểm thử tải burst, downstream chậm, ngắt kết nối và executor từ chối tác vụ.
- [ ] Đã xác nhận direct memory và RSS ổn định sau khi tải kết thúc.

`OutOfDirectMemoryError` là tín hiệu cho thấy một ngân sách bộ nhớ ngoài heap đã cạn. Chẩn đoán đáng tin cậy cần kết hợp stack trace, số liệu allocator/JVM, vòng đời `ByteBuf` và lượng công việc đang chờ. Khi quyền sở hữu buffer rõ ràng, queue có giới hạn và backpressure hoạt động, ứng dụng Netty có thể giữ mức sử dụng direct memory ổn định ngay cả khi tải mạng biến động.
