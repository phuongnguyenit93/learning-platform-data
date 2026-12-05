# Heap buffer, direct buffer và tiêu chí lựa chọn

Java NIO cung cấp hai cách phổ biến để tạo ByteBuffer: allocate() tạo heap buffer, còn allocateDirect() tạo direct buffer. Cả hai đều cung cấp API position, limit, capacity, flip(), clear() và get()/put(), nhưng chúng đặt phần dữ liệu ở những vùng bộ nhớ khác nhau và có chi phí vòng đời khác nhau.

Heap buffer lưu dữ liệu trong một mảng byte thuộc Java heap. Direct buffer lưu vùng dữ liệu ở bộ nhớ native ngoài heap, còn object ByteBuffer dùng để truy cập vùng đó vẫn nằm trên heap. Direct buffer có thể giảm một số lần copy trung gian khi làm I/O native, nhưng cấp phát và thu hồi thường đắt hơn, chịu giới hạn bộ nhớ riêng và không tự bảo đảm zero-copy.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, lựa chọn buffer cần cân bằng throughput, latency, heap pressure, native memory, thời gian giữ buffer và độ phức tạp cleanup. Không có một loại buffer tốt nhất cho mọi workload.

## 1. ByteBuffer quản lý dữ liệu như thế nào?

ByteBuffer là một view có trạng thái để đọc và ghi byte. Nó quản lý bốn giá trị chính:

- **capacity:** số byte tối đa mà buffer có thể chứa.
- **position:** vị trí đọc hoặc ghi tiếp theo.
- **limit:** ranh giới hiện tại của vùng được phép đọc hoặc ghi.
- **mark:** một vị trí đã đánh dấu để có thể quay lại bằng reset().

Các giá trị này xác định phần nào của buffer đang chứa dữ liệu hợp lệ và phần nào còn chỗ trống. Capacity không đổi sau khi tạo buffer; position và limit thay đổi trong quá trình đọc/ghi.

Ví dụ tạo buffer:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

System.out.println(buffer.capacity()); // 1024
System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 1024
~~~

Ngay sau khi tạo, buffer ở trạng thái sẵn sàng ghi: position bằng 0 và limit bằng capacity.

## 2. Heap buffer là gì?

Heap buffer được tạo bằng ByteBuffer.allocate(size). Dữ liệu được lưu trong mảng byte thuộc Java heap và buffer cung cấp quyền truy cập vào mảng đó.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(16);

buffer.put((byte) 10);
buffer.put((byte) 20);

byte[] backingArray = buffer.array();
~~~

Heap buffer có các đặc điểm:

- Dữ liệu thuộc vùng heap và chịu sự quản lý của garbage collector.
- Có thể truy cập backing array khi API cho phép.
- Dễ tích hợp với code Java thao tác trực tiếp trên byte[].
- Cấp phát thường nhẹ hơn direct buffer.
- Buffer object và backing array đều có thể được thu hồi khi không còn reachable.

Với xử lý dữ liệu thuần Java, parse protocol, transform payload nhỏ hoặc buffer sống ngắn, heap buffer thường là điểm bắt đầu hợp lý.

## 3. Direct buffer là gì?

Direct buffer được tạo bằng ByteBuffer.allocateDirect(size). Vùng dữ liệu được cấp phát ngoài Java heap, thường bằng native memory do JVM quản lý.

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(16);

buffer.put((byte) 10);
buffer.put((byte) 20);

System.out.println(buffer.isDirect()); // true
System.out.println(buffer.hasArray()); // false
~~~

Direct buffer có các đặc điểm:

- Vùng dữ liệu nằm ngoài Java heap.
- Object ByteBuffer và metadata vẫn nằm trên Java heap.
- Không có backing byte[] công khai để ứng dụng truy cập.
- Có thể hữu ích cho I/O native vì một số provider có thể thao tác trực tiếp trên vùng nhớ đó.
- Chi phí cấp phát và thu hồi thường cao hơn heap buffer.
- Native memory vẫn tiêu thụ RSS và container memory.

Tên gọi direct không có nghĩa dữ liệu được truyền thẳng từ ứng dụng tới network hoặc disk mà không qua bất kỳ lần copy nào. Nó mô tả cách buffer được lưu trong bộ nhớ; mức độ copy phụ thuộc API, JVM, operating system và I/O provider.

## 4. So sánh heap buffer và direct buffer

| Tiêu chí | Heap buffer | Direct buffer |
|---|---|---|
| Vùng dữ liệu | Java heap | Native memory ngoài heap |
| Backing array | Thường có với buffer tạo bằng allocate() | Không có backing array công khai |
| Cấp phát | Thường rẻ hơn | Thường đắt hơn |
| Thu hồi | Theo GC của heap | Theo cleanup runtime khi buffer không còn reachable |
| Áp lực chính | Heap usage và GC | Native/direct memory và RSS |
| I/O native | Có thể cần copy trung gian tùy provider | Có thể tránh một số copy trung gian |
| Tương thích code array | Thuận tiện | Không truy cập array trực tiếp |
| Phù hợp phổ biến | Buffer ngắn hạn, xử lý trong Java | Buffer I/O lớn, sống đủ lâu và được tái sử dụng |

Đây là xu hướng chung, không phải cam kết hiệu năng cho mọi JVM hoặc thiết bị. Hãy benchmark bằng đúng client, filesystem, network stack và payload production.

## 5. Heap buffer không phải lúc nào cũng chậm hơn

Heap buffer có lợi thế khi dữ liệu được xử lý chủ yếu trong Java. Code có thể truy cập backing array, dùng thư viện nhận byte[] và để GC quản lý object theo vòng đời thông thường.

Nếu một workload tạo buffer nhỏ, dùng một lần rồi bỏ, direct buffer có thể tốn nhiều chi phí cấp phát native và cleanup hơn phần copy mà nó tiết kiệm được.

Với dữ liệu được parse, validate, nén, mã hóa hoặc transform nhiều lần trong Java, heap buffer có thể là lựa chọn tốt. Direct buffer không tự tăng tốc các phép tính trên byte; CPU vẫn phải đọc và ghi dữ liệu.

## 6. Direct buffer có thể hữu ích cho I/O native

Một số API NIO và provider có thể chuyển dữ liệu từ direct buffer tới native I/O mà không cần copy qua một temporary direct buffer. Với heap buffer, implementation có thể cần staging buffer để đưa dữ liệu vào vùng nhớ mà native code truy cập được.

Lợi ích phụ thuộc:

- Loại channel và implementation của provider.
- Kích thước buffer và số lần gọi I/O.
- Tỷ lệ dữ liệu được đọc/ghi so với xử lý trong Java.
- Số lần cấp phát buffer.
- Hành vi copy của JVM và operating system.
- Tải CPU, memory bandwidth và filesystem/network.

Vì vậy, direct buffer thường đáng thử với I/O lớn, lặp lại và có vòng đời đủ dài để tái sử dụng. Nó không phải lựa chọn mặc định cho mọi thao tác đọc ghi.

## 7. Direct không đồng nghĩa zero-copy

Zero-copy là một nhóm kỹ thuật giảm hoặc loại bỏ việc sao chép dữ liệu giữa các vùng nhớ trong một đường truyền cụ thể. Direct ByteBuffer chỉ là một loại buffer có vùng dữ liệu ngoài heap.

Một pipeline dùng direct buffer vẫn có thể thực hiện nhiều lần copy:

1. Network interface chuyển dữ liệu vào kernel buffer.
2. Kernel chuyển dữ liệu qua socket receive buffer.
3. JVM hoặc provider copy dữ liệu vào vùng direct buffer.
4. Ứng dụng copy dữ liệu sang buffer khác để parse.
5. Decoder tạo String hoặc object mới.

Các API như FileChannel.transferTo(), transferFrom() hoặc cơ chế sendfile của hệ điều hành có thể dùng đường đi khác. Chúng là các API/cơ chế riêng, không được bảo đảm chỉ bằng việc gọi allocateDirect().

Khi tối ưu copy, hãy vẽ toàn bộ data path và đo bytes copied, CPU và throughput. Đừng suy luận zero-copy chỉ từ isDirect().

## 8. Các thao tác position, limit và capacity

Ba giá trị này là nền tảng để dùng ByteBuffer đúng:

- position là chỉ số phần tử tiếp theo sẽ được đọc hoặc ghi.
- limit là giới hạn trên của vùng đọc/ghi hiện tại.
- capacity là tổng dung lượng cố định của buffer.

Trong write mode, position tăng sau mỗi lần put(). Limit thường bằng capacity. Trong read mode, flip() đặt limit bằng position cũ và đưa position về 0.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put((byte) 1);
buffer.put((byte) 2);
buffer.put((byte) 3);

buffer.flip();

while (buffer.hasRemaining()) {
    byte value = buffer.get();
    process(value);
}
~~~

Sau flip(), chỉ ba byte đã ghi được xem là dữ liệu để đọc. Nếu quên flip(), code có thể đọc vùng chưa có dữ liệu hoặc không đọc được byte nào tùy trạng thái limit.

## 9. clear(), flip() và compact()

Ba thao tác thường dùng để chuyển trạng thái buffer:

| Phương thức | Tác dụng | Trường hợp dùng |
|---|---|---|
| clear() | position = 0, limit = capacity | Chuẩn bị ghi dữ liệu mới, bỏ nội dung logic cũ |
| flip() | limit = position, position = 0 | Chuyển từ ghi sang đọc |
| compact() | Dời phần chưa đọc về đầu, position sau phần dữ liệu còn lại, limit = capacity | Giữ dữ liệu chưa xử lý rồi tiếp tục ghi thêm |

clear() không xóa byte trong bộ nhớ. Nó chỉ reset position và limit; dữ liệu cũ có thể vẫn tồn tại trong vùng nhớ cho đến khi bị ghi đè. Nếu buffer chứa secret, cần xóa dữ liệu theo chính sách bảo mật trước khi tái sử dụng.

Ví dụ compact():

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put(new byte[] {1, 2, 3, 4});
buffer.flip();

buffer.get();
buffer.get();

buffer.compact();
~~~

Sau hai lần get(), còn hai byte chưa đọc. compact() chuyển chúng về đầu buffer và đặt position sau hai byte đó để có thể ghi tiếp.

## 10. Ví dụ đọc dữ liệu qua FileChannel

Heap buffer và direct buffer có cùng API ByteBuffer nên có thể được dùng với FileChannel:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ)) {

    ByteBuffer buffer = ByteBuffer.allocate(16 * 1024);

    while (true) {
        int count = channel.read(buffer);
        if (count < 0) {
            break;
        }
        if (count == 0) {
            continue;
        }

        buffer.flip();
        while (buffer.hasRemaining()) {
            process(buffer.get());
        }
        buffer.clear();
    }
}
~~~

Ví dụ lược bỏ import và hàm process. Buffer được dùng lại qua mỗi vòng lặp, tránh cấp phát byte array mới cho từng lần đọc. Với FileChannel dạng blocking, vòng lặp đọc tiếp cho tới EOF; khi dùng channel non-blocking, cần tích hợp với selector/event loop để tránh busy loop khi read() trả 0.

Để thử direct buffer, chỉ cần thay allocate() bằng allocateDirect() rồi đo cùng workload. Giữ nguyên kích thước, dữ liệu, channel và cách xử lý để phép so sánh có ý nghĩa.

## 11. Ví dụ ghi dữ liệu qua FileChannel

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.WRITE,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING)) {

    ByteBuffer buffer = ByteBuffer.allocateDirect(8 * 1024);
    fillBuffer(buffer);

    buffer.flip();
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
~~~

FileChannel.write() có thể ghi ít byte hơn số byte còn lại. Vì vậy, code cần lặp khi buffer còn dữ liệu thay vì giả định một lần write() ghi hết.

Ví dụ dùng direct buffer để minh họa I/O; chưa có nghĩa direct buffer chắc chắn nhanh hơn heap buffer. Hãy đo với kích thước payload, filesystem và concurrency thực tế.

## 12. Khi nào nên chọn heap buffer?

Heap buffer thường phù hợp khi:

- Buffer có kích thước nhỏ hoặc vừa.
- Buffer được tạo và bỏ trong thời gian ngắn.
- Phần lớn thao tác là parse hoặc transform trong Java.
- Thư viện nhận byte[] hoặc cần truy cập backing array.
- Throughput chưa bị giới hạn bởi copy trung gian.
- Muốn vòng đời bộ nhớ đơn giản và dễ quan sát qua heap metrics.

Heap buffer cũng là lựa chọn tốt làm baseline khi benchmark. Chỉ chuyển sang direct khi profiling cho thấy chi phí copy hoặc I/O buffer là điểm nghẽn đáng kể.

## 13. Khi nào nên chọn direct buffer?

Direct buffer đáng cân nhắc khi:

- Dữ liệu được truyền thường xuyên qua native I/O.
- Buffer có kích thước tương đối lớn.
- Buffer được tái sử dụng nhiều lần.
- Client/channel/library có hỗ trợ direct buffer hiệu quả.
- Workload bị giới hạn bởi copy hoặc staging buffer.
- Native memory budget đã được tính và giám sát.

Direct buffer cần được quản lý theo ngân sách riêng. Một pool direct buffer lớn có thể làm RSS và container memory tăng dù heap vẫn ổn định.

## 14. Không cấp phát direct buffer cho từng request

allocateDirect() có thể tốn chi phí đáng kể vì JVM cần cấp phát native memory và thiết lập metadata/cleanup. Nếu request rate cao và mỗi request tạo một direct buffer mới, ứng dụng có thể chịu:

- Native allocation overhead.
- Áp lực lên cleaner/GC cleanup.
- Native memory fragmentation hoặc allocator overhead.
- Direct memory exhaustion khi cleanup không theo kịp.
- RSS tăng và khó dự đoán.

Một hướng phổ biến là tạo một số buffer có giới hạn và tái sử dụng chúng. Nhưng pooling cũng có chi phí: buffer idle vẫn giữ native memory và cần quản lý lease cẩn thận. Chỉ dùng pool khi lợi ích đã được đo.

## 15. Direct buffer không có close() công khai

ByteBuffer không triển khai AutoCloseable. Direct ByteBuffer truyền thống không có phương thức close() hoặc free() công khai để ứng dụng chủ động giải phóng native memory.

Trong các implementation JVM phổ biến, vùng direct memory được cleanup khi buffer và các view liên quan không còn reachable, qua cơ chế nội bộ của runtime. Thời điểm GC/cleanup chạy không được bảo đảm theo một deadline cụ thể.

Do đó:

- Bỏ tham chiếu tới buffer không có nghĩa native memory được trả ngay.
- Đóng FileChannel không giải phóng direct buffer do ứng dụng tạo.
- View, slice hoặc duplicate còn reachable có thể giữ vùng nhớ gốc sống.
- Không dùng reflection hoặc Unsafe làm API unmap/free portable.

Nếu cần lifetime native memory có thể đóng xác định, cân nhắc Foreign Function & Memory API với MemorySegment/Arena trên JDK 22 trở lên, sau khi kiểm tra tương thích và contract của thư viện.

## 16. View, slice và duplicate chia sẻ vùng dữ liệu

duplicate(), slice() và asReadOnlyBuffer() tạo các view mới. Chúng có position, limit và mark riêng nhưng chia sẻ nội dung dữ liệu với buffer gốc.

~~~java
ByteBuffer direct = ByteBuffer.allocateDirect(1024);
ByteBuffer view = direct.duplicate();
ByteBuffer slice = direct.slice();
ByteBuffer readOnly = direct.asReadOnlyBuffer();
~~~

Giữ view có thể giữ vùng direct memory gốc còn sống. Bỏ biến direct nhưng vẫn giữ slice không bảo đảm native memory được thu hồi.

Khi thiết kế cache hoặc queue, cần tính tất cả view và reference có thể giữ buffer. Không lưu một slice nhỏ vào cache nếu nó vô tình giữ một vùng direct buffer lớn hơn nhiều.

## 17. Phân biệt direct memory và mapped memory

Direct buffer và memory-mapped buffer đều có liên hệ với bộ nhớ ngoài heap nhưng đại diện cho các loại tài nguyên khác nhau:

| Loại | Nguồn dữ liệu | Lifetime/đặc điểm |
|---|---|---|
| Heap ByteBuffer | Mảng byte trong Java heap | Thu hồi theo GC |
| Direct ByteBuffer | Native memory được cấp phát cho buffer | Cleanup phụ thuộc runtime reachability trong API truyền thống |
| MappedByteBuffer | Vùng file được ánh xạ vào address space | Gắn với file mapping; lifetime khác FileChannel |
| MemorySegment | Vùng nhớ được quản lý bởi FFM API | Có thể gắn lifetime với Arena |

Không cộng tất cả các capacity thành heap usage. Mapped memory có thể phản ánh page cache và virtual address space; direct buffer dùng native allocation; heap buffer nằm trong heap. Cần đo theo đúng nguồn.

## 18. Direct memory budget và MaxDirectMemorySize

Trong HotSpot, tùy chọn -XX:MaxDirectMemorySize đặt giới hạn cho tổng bộ nhớ direct buffer mà NIO direct-buffer allocator quản lý. Đơn vị có thể dùng hậu tố như k, m hoặc g.

Ví dụ cấu hình:

~~~text
-XX:MaxDirectMemorySize=512m
~~~

Đây là ví dụ cấu hình, không phải giá trị khuyến nghị chung. Hãy tính theo số buffer đồng thời, kích thước buffer, các thư viện dùng direct memory và headroom cho native memory khác.

Giới hạn direct memory không phải giới hạn tổng native memory của process. Thread stack, metaspace, code cache, JNI/native library, TLS/native allocator và memory mapping có thể tiêu thụ thêm tài nguyên ngoài heap.

Khi direct memory vượt giới hạn mà runtime không thể thu hồi đủ vùng cũ, ứng dụng có thể gặp OutOfMemoryError với thông báo liên quan direct buffer memory.

## 19. Tính ngân sách buffer theo concurrency

Một ước lượng cơ bản cho pool buffer:

~~~text
direct buffer budget
    = buffer count in use
      x average buffer capacity
      + idle pooled buffer capacity
      + allocation headroom
~~~

Ví dụ, 80 operation đồng thời, mỗi operation giữ một buffer 256 KiB:

~~~text
80 x 256 KiB = 20 MiB
~~~

Đây mới là phần buffer đang được sử dụng theo giả định một buffer mỗi operation. Nếu mỗi operation giữ nhiều buffer, hoặc pool giữ thêm buffer idle, tổng budget sẽ lớn hơn.

Cần tính cả replica count. Mỗi container có giới hạn memory riêng; 20 MiB direct buffer mỗi replica có thể thành một lượng đáng kể khi nhân lên nhiều instance và cộng với heap, thread stack, metaspace cùng native libraries.

## 20. Theo dõi direct buffer bằng BufferPoolMXBean

JVM có thể công bố thông tin về các buffer pool thông qua BufferPoolMXBean. Thường có pool tên direct và mapped:

~~~java
for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {

    logger.info(
            "name={}, count={}, capacity={}, memoryUsed={}",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed()
    );
}
~~~

Các chỉ số chính:

- getCount(): số buffer được JVM ghi nhận trong pool.
- getTotalCapacity(): tổng capacity của các buffer.
- getMemoryUsed(): ước lượng memory được pool sử dụng; có thể trả về -1 nếu không xác định.

Các số liệu này hữu ích để quan sát xu hướng direct buffer, nhưng không phải phép đo RSS chính xác. Hãy ghép chúng với process RSS, container memory, heap usage và OS metrics.

Tên pool và mức chi tiết phụ thuộc implementation JVM. Không giả định mọi runtime cung cấp số liệu giống nhau.

## 21. Heap metrics và direct memory metrics cần xem cùng nhau

Một số triệu chứng thường gặp:

| Heap | Direct pool | RSS/container | Khả năng cần điều tra |
|---|---|---|---|
| Tăng | Ổn định | Tăng | Object retention hoặc heap allocation |
| Ổn định | Tăng liên tục | Tăng | Direct buffer retention hoặc pool không giới hạn |
| Ổn định | Ổn định | Tăng | Thread stack, native library, mapped memory hoặc memory khác |
| Gần giới hạn | Tăng | Gần giới hạn | Heap và native memory cùng tạo áp lực |
| Ổn định | Giảm | Vẫn cao | RSS có thể còn page cache/native allocation khác; cần xem OS metrics |

Không chẩn đoán native memory leak chỉ bằng heap dump. Heap dump có thể cho thấy DirectByteBuffer wrapper và reference chain, nhưng không mô tả đầy đủ mọi native allocation.

## 22. Direct buffer pool cần giới hạn và ownership rõ

Nếu ứng dụng dùng pool direct buffer, cần định nghĩa:

- Maximum số buffer.
- Maximum tổng capacity giữ trong pool.
- Kích thước buffer hoặc các size class.
- Acquire timeout hoặc fail-fast khi pool hết.
- Idle eviction policy.
- Owner của mỗi lease.
- Cleanup khi operation thành công, lỗi, timeout hoặc cancellation.
- Quy tắc reset position/limit và xóa dữ liệu nhạy cảm.

Không tạo một queue unbounded chứa direct buffer. Khi tải giảm, buffer idle có thể tiếp tục giữ native memory lâu dài. Pool phải có giới hạn và chính sách giảm kích thước khi không cần nữa.

## 23. Ví dụ lease buffer có cleanup

Một abstraction pool có thể trả về lease AutoCloseable để caller luôn trả buffer:

~~~java
try (BufferLease lease = directBufferPool.acquire()) {
    ByteBuffer buffer = lease.buffer();

    buffer.clear();
    fill(buffer);
    buffer.flip();

    writeToChannel(buffer);
}
~~~

BufferLease là abstraction do ứng dụng hoặc thư viện cung cấp, không phải lớp chuẩn của JDK. close() trên lease trả buffer về pool; nó không nhất thiết giải phóng native memory. Pool chịu trách nhiệm reset state, kiểm tra buffer và quyết định giữ lại hay loại bỏ.

Không cho caller giữ ByteBuffer reference sau khi đóng lease. Nếu một task bất đồng bộ tiếp tục dùng buffer sau khi lease đã được trả, borrower tiếp theo có thể ghi đè dữ liệu trong lúc task cũ vẫn đọc.

## 24. Buffer pool không phải lúc nào cũng tốt hơn allocation

Pool có thể giảm allocation churn nhưng cũng tạo chi phí:

- Lock hoặc contention khi acquire/release.
- Giữ memory idle.
- Quản lý size class và fragmentation.
- Phải reset buffer và tránh data leakage.
- Rủi ro use-after-release.
- Khó phối hợp cancellation và async ownership.

Nếu heap buffer nhỏ và allocation rẻ, GC có thể xử lý tốt hơn một custom pool. Nếu direct buffer lớn và allocation đắt, pool có thể hữu ích. Đo cả throughput, tail latency, GC pause, native memory và contention trước khi quyết định.

## 25. ByteBuffer không phải cấu trúc dữ liệu thread-safe

ByteBuffer mutable và không được thiết kế để nhiều thread đồng thời thay đổi position/limit hoặc nội dung mà không đồng bộ.

Có thể tạo duplicate hoặc slice để mỗi thread có position/limit riêng, nhưng nội dung vùng nhớ vẫn được chia sẻ. Hai view ghi cùng offset vẫn có data race.

Các nguyên tắc:

- Một owner ghi buffer tại một thời điểm, trừ khi vùng ghi được partition rõ.
- Publish buffer sang thread khác bằng cơ chế đồng bộ có happens-before.
- Không tái sử dụng buffer trước khi consumer hoàn tất.
- Không đóng/trả lease trong khi thread khác còn giữ view.
- Dùng read-only view khi consumer chỉ được đọc, nhưng nhớ read-only không ngăn owner khác sửa backing memory.

Read-only buffer bảo vệ qua API view, không tạo snapshot bất biến.

## 26. Streaming và buffer size

Trong pipeline streaming, buffer size ảnh hưởng số lần I/O, memory footprint và độ trễ.

Buffer nhỏ:

- Giảm memory giữ cho mỗi operation.
- Tăng số lần gọi read/write hoặc callback.
- Có thể tăng overhead khi syscall hoặc scheduling nhiều.

Buffer lớn:

- Có thể giảm số lần gọi I/O.
- Tăng memory mỗi operation.
- Có thể tăng latency nếu pipeline chờ gom đủ dữ liệu.
- Làm memory pressure tăng khi concurrency cao.

Chọn buffer size bằng benchmark. Đo nhiều kích thước và concurrency khác nhau, không chỉ benchmark một request đơn lẻ.

## 27. Backpressure và số buffer đang in-flight

Nếu producer tạo buffer nhanh hơn consumer xử lý, số buffer in-flight sẽ tăng. Dù từng buffer chỉ 64 KiB, hàng nghìn buffer có thể tạo thành memory backlog lớn.

Một pipeline cần:

- Bounded queue hoặc bounded number of in-flight buffers.
- Admission control trước khi cấp buffer.
- Backpressure để producer chậm lại.
- Timeout/cancellation cho operation bị kẹt.
- Release buffer trong mọi đường hoàn tất.
- Metrics về buffer in-use, idle, pending và bytes retained.

Không chỉ giới hạn kích thước từng buffer. Cần giới hạn tổng số buffer hoặc tổng bytes được giữ cùng lúc.

## 28. Reference counting khác với GC reachability

ByteBuffer chuẩn của JDK không cung cấp retain()/release() và không dùng reference count công khai. Heap buffer và direct buffer truyền thống dựa vào reachability và cơ chế cleanup của runtime.

Một số thư viện như Netty cung cấp ByteBuf có reference counting. Trong mô hình đó:

- retain() tăng reference count khi ownership được chia sẻ/chuyển giao theo contract.
- release() giảm reference count.
- Khi reference count về 0, buffer được giải phóng hoặc trả về allocator/pool.
- Truy cập sau khi đã release có thể gây lỗi use-after-release.
- Quên release có thể gây leak dù Java object không còn được sử dụng về mặt nghiệp vụ.

Không áp dụng retain/release cho ByteBuffer chuẩn. Ngược lại, không dựa vào GC để thay thế release bắt buộc của một buffer reference-counted.

## 29. Chuyển ownership buffer giữa callback và task bất đồng bộ

Một lỗi phổ biến là callback nhận buffer rồi enqueue sang task khác nhưng release buffer ngay khi callback kết thúc. Consumer có thể đọc vùng nhớ đã được trả về pool và bị ghi đè.

Khi chuyển ownership, phải chọn một hợp đồng rõ:

1. Copy dữ liệu sang buffer do consumer sở hữu.
2. Retain reference-counted buffer theo contract rồi release sau khi consumer xong.
3. Chuyển lease độc quyền và để consumer là owner mới.
4. Dùng immutable representation có lifetime độc lập.

Không giữ một ByteBuffer view nếu owner gốc đã trả buffer về pool. Không release reference-counted buffer trước khi tất cả consumer hoàn tất.

## 30. Xóa dữ liệu nhạy cảm trước khi tái sử dụng

Buffer pool có thể giữ lại dữ liệu cũ. clear() chỉ reset position và limit; nó không ghi zero vào byte.

Nếu buffer chứa token, credential, dữ liệu cá nhân hoặc payload nhạy cảm, cần có chính sách xóa trước khi trả pool hoặc trước khi tái sử dụng cho tenant/request khác.

~~~java
static void zeroBuffer(ByteBuffer buffer) {
    ByteBuffer view = buffer.duplicate();
    view.clear();

    while (view.hasRemaining()) {
        view.put((byte) 0);
    }

    buffer.clear();
}
~~~

Ví dụ ghi zero qua view để không phụ thuộc position/limit hiện tại của buffer gốc. Tác dụng bảo mật thực tế còn phụ thuộc compiler/JVM và cách dữ liệu đã được copy sang các vùng khác; đây không phải bảo đảm xóa mọi bản sao trong process.

Không xóa buffer khi consumer khác còn sử dụng. Cleanup dữ liệu nhạy cảm phải tuân thủ ownership và đồng bộ.

## 31. Xử lý direct memory exhaustion

Dấu hiệu thường gặp:

- OutOfMemoryError với thông báo không thể reserve direct buffer memory.
- Heap còn nhiều nhưng tạo direct buffer thất bại.
- Direct buffer pool capacity hoặc memoryUsed tăng không giảm.
- RSS/container memory tăng dù heap usage ổn định.
- Latency hoặc GC cleanup tăng khi workload tạo direct buffer liên tục.

Quy trình điều tra:

1. Xem exception và thời điểm xảy ra.
2. Đọc BufferPoolMXBean direct count, capacity và memoryUsed.
3. So sánh heap usage với process RSS và container memory.
4. Kiểm tra số buffer đang in-use và pool idle.
5. Tìm reference chain giữ DirectByteBuffer hoặc view.
6. Kiểm tra code tạo buffer theo request và các đường cancellation/error.
7. Kiểm tra MaxDirectMemorySize và các native allocation khác.
8. Giảm concurrency hoặc load để khôi phục headroom.
9. Sửa ownership, pooling và buffer budget trước khi tăng giới hạn.

Tăng MaxDirectMemorySize mà không tính container memory có thể làm process vượt giới hạn cgroup và bị OOMKilled. Heap và direct memory cùng chia sẻ ngân sách memory của process/container.

## 32. Tiêu chí benchmark heap và direct buffer

Một benchmark hữu ích cần giữ điều kiện so sánh tương đương:

- Cùng kích thước payload và số lần lặp.
- Cùng channel, protocol và filesystem/network.
- Cùng concurrency và số buffer đồng thời.
- Tách chi phí cấp phát khỏi chi phí I/O khi có thể.
- Đo warm-up và JIT compilation.
- Đo throughput và p50/p95/p99 latency.
- Đo heap allocation rate, GC pause và direct memory.
- Đo process RSS và CPU.
- Kiểm tra cả steady state lẫn burst.

Đừng benchmark chỉ bằng vòng lặp put/get trong RAM rồi kết luận direct buffer sẽ tăng tốc socket/file I/O. Đường đi thực tế có provider, syscall, kernel buffer và workload xử lý dữ liệu.

## 33. Bảng quyết định lựa chọn

| Điều kiện | Lựa chọn khởi đầu | Lý do |
|---|---|---|
| Buffer nhỏ, sống ngắn | Heap | Allocation đơn giản, GC quản lý |
| Parse/transform trong Java | Heap | Truy cập array thuận tiện |
| Thư viện yêu cầu byte[] | Heap | Tránh copy/convert không cần thiết |
| I/O native lớn và lặp lại | Direct, cần benchmark | Có thể giảm staging copy |
| Buffer được tái sử dụng lâu dài | Direct có thể phù hợp | Phân bổ native cost qua nhiều lần dùng |
| Nhiều request ngắn, concurrency cao | Heap trước, đo rồi chọn | Tránh native allocation churn |
| Memory limit container chặt | Heap/direct theo tổng budget | Direct vẫn tính vào RSS/container |
| Cần lifetime native xác định | MemorySegment/Arena nếu phù hợp | Có scope đóng rõ hơn ByteBuffer direct truyền thống |

Bảng này là điểm khởi đầu. Chọn cuối cùng theo bottleneck đo được và giới hạn tài nguyên thực tế.

## 34. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ direct buffer luôn nhanh hơn | Tăng native memory nhưng throughput không cải thiện | Benchmark đúng workload |
| Cấp phát direct buffer cho từng request | Native allocation churn và direct memory pressure | Tái sử dụng hoặc dùng heap buffer |
| Nghĩ clear() xóa dữ liệu | Secret cũ vẫn còn trong vùng nhớ | Zero theo chính sách trước reuse |
| Bỏ reference rồi nghĩ native memory được trả ngay | Direct memory vẫn có thể tồn tại tới cleanup | Giới hạn allocation và quản lý lifetime |
| Giữ slice trong cache | View giữ vùng buffer gốc sống | Quản lý mọi view và reference |
| Dùng buffer chung giữa thread không đồng bộ | Race trên position và nội dung | Ownership, synchronization hoặc partition |
| Pool không giới hạn | Native memory bị giữ lâu dài | Giới hạn count, bytes và idle eviction |
| Trả buffer về pool trước khi consumer xong | Use-after-release và dữ liệu bị ghi đè | Chuyển ownership hoặc giữ lease |
| Nhầm direct với mapped memory | Chẩn đoán sai nguồn native memory | Theo dõi từng buffer pool và mapping riêng |
| Chỉ theo dõi heap | Bỏ sót direct/native memory | Ghép BufferPoolMXBean, RSS và container metrics |

## 35. Quy trình chọn và vận hành buffer

1. **Xác định data path:** dữ liệu được tạo, copy, parse, mã hóa và gửi qua những tầng nào?
2. **Xác định API:** code cần byte[], ByteBuffer, direct buffer hay reference-counted buffer?
3. **Đo baseline:** heap buffer, kích thước và concurrency hiện tại.
4. **Thử direct:** chỉ khi profiling cho thấy native I/O hoặc copy là bottleneck.
5. **Tính memory budget:** buffer in-use, idle pool, concurrency và replica count.
6. **Đặt ownership:** ai acquire, ai dùng và ai release/close lease?
7. **Giới hạn backlog:** bounded queue, in-flight bytes và backpressure.
8. **Đặt timeout/cancellation:** mọi operation phải có đường kết thúc.
9. **Theo dõi:** heap, direct pool, RSS, container memory và allocation rate.
10. **Load test:** steady state, burst, slow consumer, cancellation và shutdown.

## 36. Checklist review

- [ ] Đã hiểu khác biệt giữa heap buffer và direct buffer.
- [ ] Không coi direct là zero-copy hoặc luôn nhanh hơn.
- [ ] Đã chọn buffer size theo benchmark và concurrency.
- [ ] Không cấp phát direct buffer mới cho từng request nếu không có lý do.
- [ ] Direct memory có budget riêng và được tính vào container memory.
- [ ] Đã xem xét MaxDirectMemorySize trên JVM triển khai.
- [ ] Buffer pool có giới hạn số lượng và tổng capacity.
- [ ] Mọi lease được trả trong cả success, exception, timeout và cancellation.
- [ ] Không giữ view/slice sau khi buffer gốc được trả pool.
- [ ] Không chia sẻ ByteBuffer mutable giữa thread khi chưa đồng bộ.
- [ ] Đã phân biệt ByteBuffer GC lifecycle với reference-counted ByteBuf.
- [ ] Dữ liệu nhạy cảm được xử lý theo chính sách trước khi reuse.
- [ ] Có metrics cho direct pool, heap, RSS và container memory.
- [ ] Đã load test với payload và concurrency production-like.

Heap buffer thường là lựa chọn đơn giản cho dữ liệu ngắn hạn và xử lý trong Java. Direct buffer có thể hữu ích cho I/O native lớn, lặp lại và được tái sử dụng, nhưng tiêu thụ native memory và có lifecycle cleanup khó dự đoán hơn API heap thông thường. Hãy chọn dựa trên data path và benchmark, đặt giới hạn tổng bytes đang giữ, quản lý ownership của mọi view/lease và theo dõi heap cùng direct memory trong ngân sách process/container.

