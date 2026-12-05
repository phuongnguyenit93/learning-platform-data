# Phát hiện buffer leak bằng cơ chế của thư viện sử dụng

## 1. Vì sao cần dùng cơ chế phát hiện leak của thư viện?

Buffer thường được dùng để chuyển dữ liệu giữa socket, file, codec, database và các bước xử lý streaming. Một số buffer chỉ là object Java thông thường được garbage collector quản lý. Một số khác giữ vùng nhớ direct hoặc native ngoài heap. Các thư viện I/O hiệu năng cao còn có thể dùng reference counting và pool để tái sử dụng vùng nhớ.

Những cơ chế này làm cho việc phát hiện leak phức tạp hơn việc chỉ nhìn heap usage. Một buffer có thể không còn được dùng nhưng vẫn chưa được release; một vùng nhớ có thể được giữ bởi một reference ở nhánh xử lý bất đồng bộ; hoặc một allocator có thể giữ lại vùng nhớ đã giải phóng để tái sử dụng. Các trường hợp này có biểu hiện gần giống nhau ở metric tổng bộ nhớ nhưng nguyên nhân và cách xử lý khác nhau.

Thư viện quản lý buffer thường cung cấp cơ chế chẩn đoán phù hợp với mô hình sở hữu của nó. Ví dụ, Netty có ResourceLeakDetector để tìm ByteBuf không được release; allocator có metric về bộ nhớ đã cấp phát; JVM cung cấp BufferPoolMXBean cho các pool direct/mapped buffer mà JVM quản lý. Cần dùng đúng cơ chế cho loại buffer đang điều tra.

Mục tiêu của bài học là:

- Phân biệt leak thực sự với bộ nhớ được pool giữ lại có chủ đích.
- Hiểu cách reference counting phát hiện và biểu diễn vòng đời buffer.
- Bật và đọc leak detector do thư viện cung cấp.
- Kết hợp metric của allocator, JVM và container để khoanh vùng.
- Tìm nhánh code thiếu release, retain không cân bằng hoặc chuyển quyền sở hữu sai.
- Xác nhận bản sửa bằng thử nghiệm tải và theo dõi sau khi workload kết thúc.

Nguyên tắc quan trọng: **mỗi loại buffer phải được chẩn đoán bằng cơ chế phù hợp với cách thư viện cấp phát, theo dõi và giải phóng nó**. Heap dump, GC log hoặc RSS đơn lẻ không đủ để kết luận mọi trường hợp buffer leak.

## 2. Phân biệt leak, pooling và bộ nhớ đang được sử dụng

### 2.1. Buffer leak là gì?

Một buffer leak xảy ra khi vùng nhớ hoặc đối tượng buffer không còn cần thiết cho công việc nhưng vẫn không được giải phóng theo hợp đồng vòng đời của thư viện. Với buffer reference-counted, tình huống phổ biến là reference count không trở về 0 vì một nhánh code quên gọi release hoặc gọi retain mà không có release tương ứng.

Ví dụ:

    ByteBuf buffer = allocator.buffer();
    decode(buffer);
    // Thiếu release nếu quyền sở hữu vẫn thuộc hàm này.

Nếu buffer được cấp phát với reference count ban đầu bằng 1 và không chuyển quyền sở hữu cho nơi khác, hàm phải release trong mọi nhánh kết thúc, kể cả khi decode ném exception.

Leak cũng có thể xảy ra khi một buffer được chuyển sang tác vụ bất đồng bộ nhưng tác vụ đó bị từ chối, bị hủy trước khi chạy hoặc thoát qua một nhánh exception mà không release. Khi đó, code đường chính có thể trông đúng nhưng một nhánh ít gặp vẫn làm mất quyền sở hữu tài nguyên.

### 2.2. Bộ nhớ được pool giữ lại không tự động là leak

Pool thường giữ vùng nhớ đã được trả về để tái sử dụng, tránh chi phí cấp phát và giải phóng liên tục. Vì vậy, tổng bộ nhớ allocator đã reserve có thể vẫn cao sau khi buffer được release.

Cần phân biệt các khái niệm:

| Trạng thái | Ý nghĩa | Dấu hiệu thường gặp |
|---|---|---|
| Buffer đang hoạt động | Có consumer đang sử dụng hợp lệ | In-use/active allocation tăng theo tải |
| Buffer đã trả về pool | Không còn thuộc một tác vụ nhưng allocator giữ để tái sử dụng | Reserved memory còn cao, active count giảm |
| Buffer bị leak | Vòng đời sở hữu không kết thúc đúng cách | Active allocation hoặc số buffer giữ lại tăng qua nhiều chu kỳ |
| Buffer chờ GC | Wrapper Java không còn được tham chiếu nhưng việc thu hồi vùng nhớ phụ thuộc GC/cleaner | Heap wrapper giảm chậm; direct memory có thể giảm trễ |
| Buffer bị giữ ngoài ý muốn | Vẫn có strong reference tới buffer hoặc object chứa nó | Heap path-to-GC-roots chỉ ra collection, task hoặc field giữ tham chiếu |

Một pool có thể giữ mức bộ nhớ cao ổn định sau khi tải kết thúc mà không có leak. Ngược lại, một leak có thể tồn tại dù RSS chưa tăng rõ rệt vì allocator còn vùng dự phòng. Cần quan sát số allocation đang hoạt động, số release, số buffer đang được mượn và xu hướng qua nhiều chu kỳ.

### 2.3. Leak theo reference count khác với Java heap leak

Với object Java thông thường, garbage collector thu hồi object khi không còn đường tham chiếu mạnh từ GC roots. Với buffer reference-counted, thư viện yêu cầu caller gọi release để giảm reference count. Một buffer có thể vẫn được Java tham chiếu, nhưng không còn hợp lệ sau khi reference count về 0. Ngược lại, một buffer có thể không còn được ứng dụng dùng nhưng vẫn giữ reference count lớn hơn 0, khiến vùng nhớ không được giải phóng.

Do đó, cần kiểm tra cả hai mặt:

- **Java reachability**: object còn được giữ bởi thread, collection, callback, cache hoặc task nào?
- **Library ownership**: reference count, lease hoặc trạng thái cấp phát đã được kết thúc đúng chưa?

Heap dump thường giúp tìm đường tham chiếu tới wrapper và object quản lý. Leak detector hoặc metric của thư viện giúp hiểu trạng thái cấp phát theo hợp đồng riêng của buffer.

## 3. Hiểu vòng đời reference counting

### 3.1. Quy tắc retain và release

Với buffer reference-counted, mỗi buffer có một reference count. Khi cấp phát, count thường bắt đầu từ 1. Mỗi lần giữ thêm một quyền sở hữu cần tăng count bằng retain. Khi một nơi dùng xong quyền sở hữu của mình, nó gọi release.

Ví dụ khái niệm:

    ByteBuf buffer = allocator.buffer(); // refCnt = 1

    buffer.retain();                     // refCnt = 2

    buffer.release();                    // refCnt = 1
    buffer.release();                    // refCnt = 0, vùng nhớ được giải phóng/trả về allocator

Các lời gọi retain/release phải cân bằng theo số quyền sở hữu thực sự được tạo ra. Không gọi release chỉ vì một biến local hết phạm vi; cũng không gọi retain chỉ để tránh lỗi khi chưa xác định rõ ai sở hữu buffer.

Trong code production, nên đặt mỗi retain cạnh điểm chuyển giao hoặc nơi tạo quyền sở hữu mới. Đặt release trong finally hoặc callback hoàn tất tương ứng để tránh bỏ sót khi exception hoặc cancellation xảy ra.

### 3.2. Chuyển quyền sở hữu

Một buffer được tạo trong bước A có thể được chuyển sang bước B. Khi chuyển quyền sở hữu, A không được tiếp tục dùng hoặc release buffer nếu hợp đồng của API nói rằng B nhận toàn bộ quyền sở hữu.

Ví dụ về nguyên tắc:

    ByteBuf buffer = allocator.buffer();
    boolean ownershipTransferred = false;

    try {
        fill(buffer);
        submitToNextStage(buffer);
        ownershipTransferred = true;
    } finally {
        if (!ownershipTransferred) {
            buffer.release();
        }
    }

Đây là mẫu minh họa. Chỉ đặt ownershipTransferred thành true khi API submit xác nhận việc tiếp nhận quyền sở hữu thành công. Nếu submit có thể ném exception sau khi đã tiếp nhận một phần, cần đọc hợp đồng cụ thể của thư viện và thiết kế giao thức chuyển giao rõ ràng.

Một hàm nhận buffer nên ghi rõ một trong các hợp đồng:

- Hàm chỉ mượn buffer trong lúc gọi và không giữ lại.
- Hàm nhận quyền sở hữu và sẽ release khi hoàn tất.
- Hàm retain một quyền sở hữu bổ sung và caller vẫn phải release quyền của mình.
- Hàm tạo view dùng chung vùng nhớ và có quy tắc lifetime riêng.

Không để caller phải đoán hợp đồng từ tên phương thức.

### 3.3. Mọi nhánh kết thúc đều phải được xử lý

Các nhánh dễ bỏ sót:

- Exception xảy ra trước khi enqueue.
- Executor từ chối task.
- Task bị hủy trước khi bắt đầu.
- Callback không được gọi do timeout.
- Ghi socket thất bại.
- Consumer đóng sớm.
- Retry tạo buffer mới nhưng quên release buffer cũ.
- Một nhánh fallback trả về sớm.
- Một handler release tự động nhưng code vẫn release thêm lần nữa.

Hãy lập bảng quyền sở hữu cho từng đường đi: ai giữ buffer sau bước này, ai release khi thành công, ai release khi thất bại và ai xử lý khi task bị hủy. Đây là cơ sở để đọc leak report và sửa lỗi có mục tiêu.

## 4. Cơ chế phát hiện leak của Netty

### 4.1. ResourceLeakDetector

Netty cung cấp ResourceLeakDetector để theo dõi một số đối tượng được quản lý theo reference counting, phổ biến nhất là ByteBuf. Detector có thể phát hiện đối tượng đã bị bỏ rơi mà không được release theo hợp đồng.

Các mức thường dùng:

| Mức | Mục đích | Cách sử dụng |
|---|---|---|
| DISABLED | Tắt leak detection | Chỉ dùng khi đã cân nhắc rõ yêu cầu vận hành |
| SIMPLE | Theo dõi theo sampling, chi phí thấp hơn | Phù hợp cho cấu hình mặc định của nhiều môi trường |
| ADVANCED | Sampling và lưu thêm dấu vết truy cập để hỗ trợ tìm nơi sử dụng | Hữu ích khi điều tra trên test/staging |
| PARANOID | Theo dõi mọi allocation thuộc phạm vi detector | Dùng cho kiểm thử có kiểm soát vì overhead có thể cao |

Tên mức và chi tiết triển khai cần được xác nhận theo phiên bản Netty đang dùng. Leak detection có overhead CPU và bộ nhớ; không bật mức nặng nhất trên production lâu dài nếu chưa đo tác động.

### 4.2. Bật mức phát hiện trong môi trường kiểm thử

Có thể cấu hình bằng system property trước khi ứng dụng khởi động:

    -Dio.netty.leakDetection.level=advanced
    -Dio.netty.leakDetection.targetRecords=16

Hoặc cấu hình trong code trước khi tạo và sử dụng các buffer cần theo dõi:

    ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.ADVANCED);

Cấu hình cần được đặt đủ sớm. Nếu thay đổi sau khi nhiều buffer đã được tạo, những allocation trước đó có thể không chịu cùng chế độ theo dõi.

Sampling có nghĩa là không phải mọi buffer đều được theo dõi ở các mức sampling. Vì vậy, không có log leak không chứng minh rằng ứng dụng không có leak. Khi cần tái hiện lỗi trong test, có thể tăng mức theo dõi lên PARANOID trong một khoảng thời gian và với tải giới hạn.

### 4.3. Thêm dấu mốc bằng touch()

Netty ByteBuf hỗ trợ touch(Object hint) để thêm thông tin gợi ý vào dấu vết truy cập được leak detector ghi nhận.

Ví dụ:

    ByteBuf buffer = allocator.buffer();

    buffer.touch("after frame decode");
    decodeFrame(buffer);

    buffer.touch("before enqueue to compression stage");
    submitCompression(buffer);

Hint nên mô tả bước xử lý hoặc tên component, không chứa payload, token, thông tin xác thực hay dữ liệu cá nhân. Khi leak report xuất hiện, các mốc này giúp khoanh vùng nơi buffer đã đi qua.

touch() không tăng reference count, không chuyển quyền sở hữu và không thay thế retain/release. Nó chỉ hỗ trợ chẩn đoán.

### 4.4. Đọc leak report

Một báo cáo Netty thường cho biết leak detector phát hiện buffer không được release và có thể kèm stack trace nơi buffer được tạo cùng các access record gần nhất.

Khi đọc báo cáo:

1. Xác định loại buffer và allocator tạo nó.
2. Tìm stack trace allocation để biết component cấp phát.
3. Đọc các access record hoặc hint để dựng lại đường đi.
4. Xác định bước cuối cùng đã giữ buffer.
5. Kiểm tra các nhánh sau bước đó: thành công, exception, cancellation, timeout và executor rejection.
6. Tìm điểm kết thúc quyền sở hữu dự kiến và xác nhận release có thực sự chạy.
7. Sửa đúng nhánh thiếu release hoặc chuyển giao ownership không rõ ràng.
8. Chạy lại kịch bản tái hiện với leak detection phù hợp.

Stack trace allocation cho biết buffer được tạo ở đâu; nó không nhất thiết chỉ ra dòng code quên release. Cần lần theo đường sở hữu từ điểm tạo đến điểm hoàn tất.

### 4.5. Giới hạn của leak detector

Leak detector không phải bộ đếm tổng dung lượng native memory. Nó cũng không phải bằng chứng đầy đủ cho mọi loại leak.

Một số giới hạn cần nhớ:

- Mức sampling có thể bỏ qua allocation cụ thể.
- Báo cáo thường chỉ xuất hiện khi đối tượng được phát hiện là đã bị bỏ rơi và đủ điều kiện được thu gom; vì vậy thời điểm báo cáo có thể trễ.
- Nếu ứng dụng vẫn giữ strong reference tới buffer, detector có thể chưa báo leak dù buffer không còn hữu ích về mặt nghiệp vụ.
- Detector chỉ theo dõi các loại resource và đường cấp phát mà thư viện tích hợp vào cơ chế đó.
- Một allocator pool giữ vùng nhớ để tái sử dụng có thể làm metric reserved memory cao dù không có leak.
- Tăng mức theo dõi có thể làm thay đổi timing và chi phí của workload.

Vì vậy cần kết hợp leak report với allocator metrics, số buffer in-flight, heap/direct memory và trạng thái workload.

## 5. Kiểm tra metric của allocator

### 5.1. Đọc metric theo đúng ý nghĩa

Allocator có thể cung cấp các số liệu như:

- Tổng heap/direct memory mà allocator đang quản lý.
- Số arena hoặc vùng cấp phát.
- Số allocation và deallocation.
- Số buffer đang hoạt động hoặc đang được mượn.
- Số buffer được giữ trong cache để tái sử dụng.
- Kích thước chunk, page hoặc cache.
- Số lần cấp phát mới so với số lần tái sử dụng.

Tên metric và cách tính khác nhau theo thư viện và phiên bản. Cần đọc tài liệu của allocator trước khi gắn nhãn metric là “active”, “used”, “reserved” hoặc “free”.

Ví dụ, một metric usedDirectMemory có thể phản ánh dung lượng allocator đã reserve từ hệ điều hành, không phải số byte payload hiện đang được ứng dụng sử dụng. Nếu coi hai đại lượng này là một, nhóm vận hành có thể kết luận nhầm rằng mọi bộ nhớ chưa giảm sau request đều là leak.

### 5.2. Ví dụ metric của Netty PooledByteBufAllocator

Netty cung cấp metric cho allocator để quan sát bộ nhớ heap/direct do allocator quản lý. Ví dụ đọc tổng mức sử dụng được báo cáo:

    PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
    PooledByteBufAllocatorMetric metric = allocator.metric();

    long heapBytes = metric.usedHeapMemory();
    long directBytes = metric.usedDirectMemory();

Hai giá trị này hữu ích để theo dõi xu hướng của allocator. Tuy nhiên, không được diễn giải chúng một cách độc lập như số byte đang được consumer giữ. Pool có thể giữ các chunk đã cấp phát để tái sử dụng sau khi ByteBuf được release.

Khi cần phân biệt active allocation với reserved memory, hãy dùng thêm các metric chi tiết mà phiên bản Netty đang dùng cung cấp, hoặc bổ sung bộ đếm ownership ở tầng ứng dụng. Không hardcode tên metric nội bộ của một phiên bản nếu chưa xác minh API thực tế.

### 5.3. So sánh nhiều chu kỳ tải

Một cách quan sát có ích:

1. Ghi allocator metrics khi ứng dụng nhàn rỗi.
2. Chạy một workload cố định và ghi mức peak.
3. Dừng producer, chờ consumer xử lý hết dữ liệu và hoàn tất cleanup.
4. Ghi lại active/in-use allocation và reserved memory.
5. Lặp lại cùng workload nhiều lần.
6. So sánh baseline sau mỗi chu kỳ.

Nếu active allocations trở về mức nền nhưng reserved memory ổn định ở một high-water mark, đó có thể là hành vi pooling bình thường. Nếu active allocations hoặc số buffer chưa release tăng dần qua mỗi chu kỳ, cần tìm leak hoặc tác vụ còn giữ ownership.

Đừng chỉ so sánh peak giữa hai lần chạy có concurrency khác nhau. Giữ tải, payload, thời gian chạy và thời gian nghỉ tương đương để kết quả có thể đối chiếu.

## 6. Quan sát direct buffer của JVM

### 6.1. BufferPoolMXBean

JVM cung cấp BufferPoolMXBean để quan sát các buffer pool mà JVM công bố, thường có các pool như direct và mapped. Có thể đọc số lượng buffer, tổng capacity và memory used:

    import java.lang.management.BufferPoolMXBean;
    import java.lang.management.ManagementFactory;

    for (BufferPoolMXBean pool :
            ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
        System.out.printf(
            "%s count=%d capacity=%d used=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed()
        );
    }

Các số liệu này giúp nhận biết direct/mapped buffer tăng theo thời gian. getMemoryUsed() là ước lượng do JVM cung cấp; nó không nhất thiết bằng tổng capacity và không đại diện cho mọi native allocation trong tiến trình.

BufferPoolMXBean hữu ích khi làm việc với direct ByteBuffer được JVM quản lý. Một thư viện có allocator native riêng có thể cần metric riêng của nó. Luôn đối chiếu metric JVM với metric của thư viện sử dụng buffer.

### 6.2. DirectByteBuffer và vòng đời GC

DirectByteBuffer không cung cấp phương thức close() như một số wrapper tài nguyên. Vòng đời vùng nhớ thường gắn với cơ chế quản lý nội bộ và cleaner của JVM. Khi wrapper không còn được tham chiếu, việc thu hồi direct memory có thể xảy ra trễ theo chu kỳ GC và cơ chế cleaner.

Không dùng System.gc() như cách sửa leak hoặc như cơ chế cleanup bình thường. Việc gọi GC không bảo đảm thu hồi ngay, có thể gây pause và không giải quyết trường hợp vẫn còn reference mạnh.

Nếu ứng dụng cần vòng đời xác định, cân nhắc dùng abstraction của thư viện có API release/close rõ ràng, và tuân thủ đúng ownership contract. Không gọi API nội bộ hoặc Unsafe để tự giải phóng vùng nhớ khi thư viện vẫn có thể đang dùng nó.

### 6.3. Giới hạn của BufferPoolMXBean

BufferPoolMXBean không phải tổng bộ nhớ native của process. Nó có thể không phản ánh đầy đủ:

- Vùng nhớ native do JNI hoặc thư viện C/C++ cấp phát trực tiếp.
- Các allocator có cơ chế quản lý riêng.
- Thread stack, metaspace hoặc code cache.
- Một số loại memory mapping và vùng nhớ ngoài các pool được JVM công bố.

Nếu RSS tăng mà direct/mapped buffer metrics không tăng tương ứng, cần mở rộng điều tra sang native allocation, thread, memory mapping và các thư viện khác.

## 7. Dùng Native Memory Tracking và công cụ JVM đúng phạm vi

### 7.1. Native Memory Tracking

Native Memory Tracking (NMT) có thể cung cấp thông tin về các nhóm bộ nhớ native mà JVM theo dõi. Cần bật khi JVM khởi động, ví dụ:

    -XX:NativeMemoryTracking=summary

Sau đó có thể xem tổng quan bằng:

    jcmd <pid> VM.native_memory summary

NMT có thể giúp xác định nhóm bộ nhớ native nào tăng, nhưng không phải mọi thư viện native bên thứ ba đều được NMT theo dõi đầy đủ. Cần xem phạm vi hỗ trợ của JDK và cách thư viện cấp phát.

NMT có overhead và phải được bật từ đầu tiến trình; không thể bật đầy đủ hồi tố cho một process đang chạy. Hãy đánh giá overhead trước khi bật ở production.

### 7.2. Heap dump và đường tham chiếu

Heap dump hữu ích khi nghi ngờ object Java giữ buffer hoặc wrapper quá lâu. Có thể dùng dominator tree và path to GC roots để tìm:

- Collection giữ ByteBuf hoặc wrapper.
- Task trong executor chưa kết thúc.
- Callback hoặc closure giữ request context.
- Cache giữ buffer sau khi xử lý.
- ThreadLocal hoặc static field giữ object.
- Future/completion stage còn tham chiếu tới dữ liệu.

Heap dump không hiển thị toàn bộ payload direct/native như object trên Java heap. Nó có thể cho thấy wrapper, capacity hoặc đường tham chiếu nhưng không nên coi kích thước heap của wrapper là kích thước vùng nhớ native mà nó giữ.

### 7.3. Java Flight Recorder

JFR hữu ích để quan sát allocation heap, GC, thread, lock, I/O và các sự kiện runtime khác theo thời gian. Nó giúp xác định workload nào tạo nhiều wrapper hoặc object phụ trợ và liệu GC pressure có tăng cùng thời điểm buffer allocation hay không.

Với direct/native memory, hãy kiểm tra các sự kiện và khả năng quan sát có sẵn trong phiên bản JDK đang chạy. Không giả định JFR mặc định theo dõi đầy đủ mọi cấp phát native của mọi thư viện. Kết hợp JFR với BufferPoolMXBean, NMT và metric của allocator.

## 8. Tìm lỗi ownership trong code Netty

### 8.1. Handler tự động release message

Một số handler của Netty, như SimpleChannelInboundHandler với cấu hình mặc định, tự động release message sau khi callback xử lý kết thúc. Nếu code giữ message để xử lý bất đồng bộ sau callback, cần retain hoặc tạo retained view trước khi callback trả về, rồi release trong tác vụ bất đồng bộ.

Ví dụ:

    final class AsyncHandler extends SimpleChannelInboundHandler<ByteBuf> {
        private final Executor executor;

        AsyncHandler(Executor executor) {
            this.executor = executor;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf message) {

            ByteBuf taskBuffer = message.retainedDuplicate();
            AtomicBoolean taskStarted = new AtomicBoolean();
            Runnable task = () -> {
                taskStarted.set(true);
                try {
                    process(taskBuffer);
                } finally {
                    taskBuffer.release();
                }
            };

            try {
                executor.execute(task);
            } catch (RejectedExecutionException rejected) {
                if (!taskStarted.get()) {
                    taskBuffer.release();
                }
                throw rejected;
            }
        }
    }

Trong ví dụ này, message gốc được handler tự động release sau khi channelRead0 kết thúc. retainedDuplicate tạo một view có quyền sở hữu được giữ thêm cho tác vụ. Tác vụ release view sau khi xử lý xong; nếu executor từ chối, nhánh catch release vì tác vụ chưa nhận ownership.

Cần xác minh handler thực tế có auto-release hay không. Nếu dùng ChannelInboundHandlerAdapter hoặc handler tùy biến không có auto-release, quy tắc sẽ khác. Không áp dụng ví dụ này máy móc cho mọi pipeline.

### 8.2. Slice và duplicate

Một số thao tác tạo view của ByteBuf chia sẻ vùng nhớ nền. View có thể có position/reader index riêng nhưng không nhất thiết sở hữu một vùng nhớ độc lập.

Cần phân biệt:

- slice() và duplicate() tạo view theo quy tắc reference count của loại buffer, thường không tự tăng quyền sở hữu.
- retainedSlice() và retainedDuplicate() tạo view kèm retain để có quyền sở hữu bổ sung.
- Khi view dùng chung vùng nhớ, release parent trong lúc consumer còn đọc view có thể gây use-after-release nếu không có retain phù hợp.

Tên và chi tiết hành vi cần xác minh theo API/version đang dùng. Khi giữ view qua một ranh giới bất đồng bộ, hãy dùng API retained tương ứng hoặc copy sang buffer có vòng đời riêng.

### 8.3. CompositeByteBuf và buffer ghép

Composite buffer có thể giữ nhiều component buffer. Khi ghép hoặc tháo component, ownership của từng thành phần phải theo đúng hợp đồng API. Nếu code giữ reference tới component sau khi composite được release, có thể phát sinh use-after-release; nếu retain component mà không release, có thể tạo leak.

Khi điều tra, kiểm tra cả composite và component. Một báo cáo leak có thể trỏ tới buffer tổng hợp nhưng nguồn gốc quyền sở hữu nằm ở component được thêm vào từ một bước trước đó.

### 8.4. Đường lỗi và executor rejection

Một pattern dễ gây leak:

    ByteBuf buffer = createBuffer();
    executor.execute(() -> process(buffer));

Nếu execute ném RejectedExecutionException, task không chạy và không có nơi nào release buffer. Nếu caller giả định task luôn chạy, buffer bị bỏ quên.

Hãy xử lý rejection ngay tại điểm submit, và xác định rõ ai release khi task không được tiếp nhận. Với task bị hủy trước khi bắt đầu, executor/framework phải có một giao thức cleanup rõ ràng; không giả định finally trong runnable sẽ chạy nếu runnable chưa từng bắt đầu.

## 9. Phát hiện leak trong các loại thư viện khác

Không phải thư viện nào cũng dùng Netty ResourceLeakDetector. Một số dùng lease, close handle, pool metrics hoặc debug allocator riêng.

Khi dùng thư viện buffer khác:

1. Xác định API cấp phát và API giải phóng chính thức.
2. Tìm cơ chế leak detection/debug mode trong tài liệu đúng phiên bản.
3. Kiểm tra allocator có metric active, allocated, pooled, cached hoặc outstanding hay không.
4. Xác định cơ chế log stack trace hoặc allocation site.
5. Kiểm tra API có hỗ trợ owner tag, trace hint hoặc callback khi resource bị bỏ rơi không.
6. Bật chế độ chẩn đoán trong test/staging và đo overhead.
7. Không tự suy ra tên system property hoặc API từ thư viện khác.

Với thư viện cung cấp AutoCloseable, dùng try-with-resources nếu ownership nằm trong phạm vi lexical:

    try (BufferLease lease = pool.acquire()) {
        process(lease.buffer());
    }

Nếu lease được chuyển sang tác vụ bất đồng bộ, phạm vi try-with-resources phải được chuyển theo quyền sở hữu thực tế; không đóng lease khi task vẫn đang sử dụng buffer.

Nếu thư viện chỉ cung cấp reference counting, cần tuân thủ retain/release thay vì gọi close tùy tiện. Nếu thư viện chỉ dùng GC-managed ByteBuffer, quan sát BufferPoolMXBean và các reference giữ wrapper; không tìm release() khi API không có khái niệm đó.

## 10. Quy trình điều tra buffer leak

### 10.1. Xác định loại buffer trước

Trước khi bật công cụ, xác định buffer đến từ đâu:

- ByteBuffer.allocate() trên heap.
- ByteBuffer.allocateDirect() direct memory do JVM quản lý.
- Netty ByteBuf và allocator.
- Buffer pool riêng của driver hoặc thư viện I/O.
- Vùng nhớ native được cấp phát qua JNI.
- Buffer được quản lý bằng lease hoặc reference count của framework.

Cùng một ứng dụng có thể sử dụng nhiều loại buffer. Không gom mọi metric thành một chỉ số “buffer memory” duy nhất.

### 10.2. Lấy baseline

Ghi lại các số liệu khi ứng dụng ở trạng thái nhàn rỗi hoặc tải nền ổn định:

- Heap used và live set sau GC.
- Direct/mapped pool count, capacity và memory used.
- Allocator reserved/active/in-use metrics.
- Số buffer đang được mượn hoặc in-flight.
- Số retain/release hoặc lease acquire/close nếu thư viện cung cấp.
- Queue depth, queue age và số tác vụ bất đồng bộ đang chờ.
- RSS và memory limit của container.

Baseline giúp phân biệt một pool có dung lượng cố định với xu hướng tăng dần theo mỗi workload.

### 10.3. Tái hiện bằng workload có thể lặp lại

Chạy một kịch bản tải có số request, payload và concurrency cố định. Sau khi workload kết thúc:

1. Dừng producer.
2. Chờ consumer hoàn tất.
3. Chờ task và callback cleanup kết thúc.
4. Đọc lại active/in-use allocations.
5. Đọc lại reserved/pooled memory.
6. So sánh với baseline.
7. Lặp lại nhiều chu kỳ.

Nếu active count không giảm về mức dự kiến nhưng reserved memory ổn định, có thể còn ownership chưa kết thúc. Nếu active count giảm nhưng reserved memory giữ high-water mark, có thể allocator đang giữ chunk để tái sử dụng.

Không gọi System.gc() như một bước bắt buộc để “làm sạch” trước khi đo. Nếu cần kiểm tra hành vi GC-managed direct buffer, hãy ghi rõ phép thử đó khác với xác nhận release của reference-counted buffer.

### 10.4. Bật cơ chế leak detector phù hợp

Với Netty, bắt đầu bằng ADVANCED trong test/staging để có thêm access records. Nếu lỗi khó tái hiện và tải thử đủ nhỏ, dùng PARANOID trong một cửa sổ ngắn. Gắn touch() ở các ranh giới component quan trọng.

Với thư viện khác, bật debug/leak detection theo đúng tài liệu. Không đặt system property phỏng đoán hoặc bật mọi chế độ debug cùng lúc vì overhead có thể làm thay đổi timing.

### 10.5. Lần theo ownership

Với từng leak report:

1. Tìm nơi cấp phát.
2. Dựng chuỗi chuyển giao giữa handler, queue, executor, callback và consumer.
3. Xác định ai sở hữu buffer ở từng bước.
4. Tìm nhánh kết thúc không release hoặc không close.
5. Kiểm tra retain/release có cân bằng không.
6. Kiểm tra task có thể bị reject, cancel trước khi chạy hoặc timeout không.
7. Kiểm tra auto-release của handler có trùng với release thủ công không.
8. Sửa hợp đồng ownership hoặc cleanup đúng một nơi chịu trách nhiệm.
9. Chạy lại cùng workload và kiểm tra leak report cùng allocator metrics.

Không chỉ thêm release tại dòng gần leak report nhất. Nếu ownership đã được chuyển cho consumer, release ở producer có thể tạo double release hoặc use-after-release. Phải sửa tại ranh giới quyền sở hữu đúng.

## 11. Phân tích xu hướng và xác nhận leak

### 11.1. Active memory và reserved memory

Hãy vẽ riêng ít nhất hai đường:

- Active/in-use allocation: buffer đang được giữ bởi tác vụ hoặc caller.
- Reserved/pooled memory: vùng nhớ allocator đã lấy và giữ để tái sử dụng.

Một pool có thể tăng reserved memory tới high-water mark rồi ổn định. Điều đó có thể bình thường nếu active allocation giảm sau khi workload kết thúc.

Dấu hiệu đáng nghi hơn là active allocation, số lease chưa đóng hoặc số buffer đang được giữ tăng sau mỗi chu kỳ workload giống nhau. Nếu active metric không có sẵn, bổ sung counter/gauge ở lớp wrapper hoặc điểm acquire/release, nhưng phải tránh làm sai ownership và không biến instrumentation thành nơi giữ tham chiếu mạnh tới buffer.

### 11.2. Đo thời gian giữ buffer

Ngoài số lượng, đo thời gian từ acquire tới release. Một buffer được release cuối cùng nhưng giữ lâu hơn dự kiến vẫn có thể làm pool cạn khi tải tăng.

Có thể ghi:

- Thời điểm acquire.
- Component hoặc operation ID.
- Loại buffer và capacity.
- Thời điểm chuyển giao.
- Thời điểm release/close.
- Lý do kết thúc: success, failure, timeout hoặc cancellation.

Dùng tag không chứa dữ liệu nhạy cảm. Không giữ toàn bộ stack trace cho mọi allocation production nếu overhead quá cao; có thể lấy mẫu hoặc bật ở môi trường tái hiện.

### 11.3. Heap tăng nhưng direct memory ổn định

Nếu heap tăng còn direct pool ổn định, nghi ngờ wrapper, queue entry, payload object, task hoặc collection giữ dữ liệu. Dùng heap dump để xem dominator tree và path to GC roots.

### 11.4. Direct memory tăng nhưng heap ít thay đổi

Nếu direct memory tăng mà heap wrapper không tăng tương ứng, kiểm tra allocator metric, BufferPoolMXBean, số buffer đang mượn và native allocation. Xem liệu release có được gọi hay allocator đang giữ pool ở mức cao.

### 11.5. RSS tăng nhưng cả heap và direct pool không giải thích được

Mở rộng điều tra sang JNI/native library, thread stack, memory mapping, metaspace, code cache và các process-level allocation khác. NMT có thể hỗ trợ một phần nếu được bật và vùng cấp phát nằm trong phạm vi theo dõi.

## 12. Ví dụ xử lý một leak do tác vụ bất đồng bộ

Một handler nhận ByteBuf, tạo tác vụ giải mã chạy trên executor và trả về ngay. Nếu handler tự động release message khi callback kết thúc, task phải giữ quyền sở hữu riêng trước khi callback trả về.

Mẫu sai:

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {
        executor.execute(() -> decode(message));
    }

Task có thể chạy sau khi handler đã release message. Kết quả có thể là use-after-release. Nếu code cố retain ở một nhánh nhưng không release khi executor từ chối, lại phát sinh leak.

Mẫu có ownership rõ hơn:

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {

        ByteBuf taskBuffer = message.retainedDuplicate();
        AtomicBoolean taskStarted = new AtomicBoolean();
        Runnable task = () -> {
            taskStarted.set(true);
            try {
                decode(taskBuffer);
            } finally {
                taskBuffer.release();
            }
        };

        try {
            executor.execute(task);
        } catch (RejectedExecutionException rejected) {
            if (!taskStarted.get()) {
                taskBuffer.release();
            }
            throw rejected;
        }
    }

Ở đây:

- Handler sở hữu message gốc trong callback và framework tự release message theo cấu hình handler.
- Task nhận một retained view có quyền sở hữu riêng.
- Task release view trong finally khi decode hoàn tất hoặc ném exception.
- Nếu task không được tiếp nhận, nhánh rejection release view.
- Không release taskBuffer ở cả caller và task sau khi executor đã nhận task.

AtomicBoolean giúp ví dụ tránh release lần hai nếu executor dùng chính sách chạy task trên caller thread và chính task ném RejectedExecutionException. Với executor có chính sách discard im lặng hoặc hủy task đã queue mà không chạy runnable, vẫn cần hook cleanup riêng; một cờ taskStarted không thể phát hiện mọi kiểu loại bỏ task.

Nếu executor có chính sách discard task im lặng hoặc hủy task đã queue mà không chạy runnable, cần bổ sung hook cleanup tương ứng. Chỉ xử lý RejectedExecutionException chưa đủ cho mọi chính sách executor.

## 13. Những sai lầm thường gặp khi dùng leak detector

| Sai lầm | Vì sao gây hiểu nhầm | Cách xử lý |
|---|---|---|
| Xem RSS cao là bằng chứng buffer leak | Pool có thể giữ vùng nhớ để tái sử dụng | So sánh active và reserved memory |
| Chỉ bật detector rồi chờ log | Sampling và GC timing có thể làm report xuất hiện trễ | Tái hiện workload và dùng mức phù hợp |
| Cho rằng không có report nghĩa là không leak | Detector có phạm vi và sampling | Kết hợp ownership metrics và load test |
| Release ở mọi nơi để hết warning | Có thể tạo double release/use-after-release | Xác định owner tại từng ranh giới |
| Quên nhánh executor rejection | Task không chạy nên finally của task không chạy | Cleanup ở caller nếu submit thất bại |
| Quên task bị cancel trước khi bắt đầu | Runnable có thể không vào finally | Dùng giao thức cleanup của executor/framework |
| Giữ buffer qua callback auto-release mà không retain | Callback kết thúc sẽ làm buffer hết quyền sở hữu | Retain/retained view hoặc copy theo API |
| Tăng retain để “sửa” lỗi use-after-release | Tạo thêm quyền sở hữu nhưng có thể không release | Sửa lifetime và transfer ownership |
| Coi allocator reserved memory là active payload | Pool giữ chunk để tái sử dụng | Đọc đúng định nghĩa metric |
| Chỉ xem heap dump | Direct/native payload không nằm đầy đủ trên heap | Dùng metric allocator/JVM và NMT phù hợp |
| Gọi System.gc() để làm leak biến mất | Không sửa ownership sai và không bảo đảm thu hồi ngay | Sửa release/close và đo lại |
| Bật PARANOID lâu dài không đo overhead | Detector có thể ảnh hưởng latency và CPU | Dùng cửa sổ kiểm thử có kiểm soát |

## 14. Checklist điều tra và phòng ngừa

- [ ] Xác định buffer thuộc heap, direct, native hay reference-counted allocator.
- [ ] Đọc hợp đồng acquire/release hoặc retain/release của đúng phiên bản thư viện.
- [ ] Xác định rõ owner ở từng bước đồng bộ và bất đồng bộ.
- [ ] Kiểm tra handler có auto-release message hay không.
- [ ] Kiểm tra nhánh exception, timeout, cancellation và executor rejection.
- [ ] Bật leak detector/debug mode do thư viện cung cấp ở môi trường phù hợp.
- [ ] Dùng access hint hoặc allocation trace để khoanh vùng nơi buffer đi qua.
- [ ] Theo dõi active/in-use và reserved/pooled memory riêng biệt.
- [ ] Theo dõi BufferPoolMXBean cho direct/mapped buffer JVM quản lý.
- [ ] Dùng heap dump để tìm strong reference giữ wrapper hoặc payload.
- [ ] Dùng NMT khi cần điều tra native memory trong phạm vi JVM theo dõi.
- [ ] Đo số buffer đang mượn và thời gian giữ buffer.
- [ ] Lặp lại workload giống nhau qua nhiều chu kỳ để so sánh xu hướng.
- [ ] Xác nhận active allocations trở về mức dự kiến sau khi workload kết thúc.
- [ ] Không coi việc reserved memory giữ high-water mark là leak nếu active usage đã giảm và pool có chủ đích giữ lại.
- [ ] Kiểm thử không có double release, use-after-release hoặc leak sau khi sửa.

## 15. Tình huống minh họa

Một gateway dùng Netty nhận payload, giải mã thành các frame và gửi một phần công việc sang executor để xử lý bất đồng bộ. Sau vài giờ tải cao, direct memory của process tăng và pool bắt đầu báo thiếu buffer.

Nhóm vận hành ban đầu chỉ nhìn RSS và cho rằng allocator bị leak. Sau khi bật ADVANCED leak detection trong môi trường staging với tải tái hiện, log cho thấy một số ByteBuf được tạo ở handler giải mã nhưng không có release tương ứng. Access records cho thấy buffer đi qua bước enqueue sang executor.

Kiểm tra code phát hiện handler kế thừa SimpleChannelInboundHandler với auto-release mặc định. Đường xử lý đồng bộ hoàn tất trước khi task chạy, vì task chỉ giữ tham chiếu Java tới message gốc mà không retain. Một nhánh sửa trước đó đã thêm retain cho đường thành công nhưng không release khi executor từ chối task.

Nhóm sửa ownership theo một quy tắc thống nhất:

1. Handler tạo retainedDuplicate trước khi submit task.
2. Task nhận quyền sở hữu retained view và release trong finally.
3. Nếu executor từ chối, caller release retained view ngay.
4. Message gốc tiếp tục theo cơ chế auto-release của handler.
5. Các task bị hủy trước khi bắt đầu được xử lý bằng hook cleanup phù hợp với executor.

Sau khi chạy lại cùng workload, leak report không còn xuất hiện trong cửa sổ kiểm thử. Active allocation trở về mức nền sau khi task hoàn tất; reserved direct memory vẫn giữ high-water mark của allocator nhưng ổn định qua các chu kỳ. Nhóm xác nhận đây là bộ nhớ pool giữ lại để tái sử dụng, không phải active buffer leak.

Tình huống này cho thấy cần kết hợp ba bằng chứng: leak detector chỉ ra resource bị bỏ rơi, code ownership chỉ ra nhánh thiếu cleanup, và allocator metrics xác nhận active usage giảm sau bản sửa. Chỉ nhìn RSS sẽ không phân biệt được ba trạng thái.

## 16. Kết luận

Phát hiện buffer leak hiệu quả cần dựa vào cơ chế mà thư viện sử dụng để quản lý vòng đời buffer. Với reference-counted buffer, cần tìm retain/release không cân bằng và các nhánh chuyển quyền sở hữu bị bỏ sót. Với direct ByteBuffer do JVM quản lý, cần theo dõi BufferPoolMXBean và đường tham chiếu tới wrapper. Với native allocator hoặc buffer pool riêng, cần dùng leak detector và metrics do thư viện cung cấp.

Khi điều tra:

1. Xác định loại buffer và API giải phóng chính thức.
2. Bật leak detector đúng phiên bản và đúng môi trường.
3. Đọc allocation trace, access record và hint để lần theo ownership.
4. Phân biệt active memory với reserved memory mà pool giữ để tái sử dụng.
5. Kiểm tra exception, cancellation, timeout và executor rejection.
6. Kết hợp allocator metrics, JVM metrics, heap dump và NMT theo đúng phạm vi.
7. Chạy lại cùng workload qua nhiều chu kỳ để xác nhận active usage trở về mức dự kiến.

Một leak report là điểm bắt đầu để lần theo vòng đời, không phải lý do để thêm release tùy tiện. Khi quyền sở hữu được xác định rõ và được xác minh bằng cơ chế của thư viện, ứng dụng có thể phát hiện leak sớm mà vẫn tận dụng được lợi ích của pooling và streaming.
