# Giới hạn của System.gc và các biện pháp ép thu hồi

Khi heap tăng cao, nhiều người thử gọi `System.gc()` với hy vọng JVM sẽ lập tức giải phóng bộ nhớ. Cách này thường không giải quyết được nguyên nhân. `System.gc()` chỉ gửi một yêu cầu gợi ý cho JVM xem xét thực hiện garbage collection; JVM có thể bỏ qua, trì hoãn hoặc xử lý theo chính sách của collector. Ngay cả khi một chu kỳ GC diễn ra, chỉ những object không còn reachable mới có thể được thu hồi. Object vẫn được giữ bởi cache, static field, thread, queue hoặc một reference sống lâu sẽ tiếp tục chiếm heap.

Trong ứng dụng runtime, cần phân biệt ba việc: thu hồi object Java không còn được sử dụng, giải phóng tài nguyên ngoài heap như file/socket/native memory, và trả vùng nhớ đã commit về hệ điều hành. Ba việc này có vòng đời và cơ chế khác nhau. Gọi GC không thay thế việc đóng tài nguyên tường minh, cũng không bảo đảm RSS của tiến trình giảm ngay.

## 1. Garbage collection thu hồi gì?

Garbage collector (GC) quản lý vòng đời của object trên Java heap. JVM xác định object nào còn reachable từ các GC roots và giữ chúng sống; object không còn reachable có thể được thu hồi trong một chu kỳ GC phù hợp.

GC roots thường bao gồm tham chiếu từ stack của thread đang hoạt động, static field, một số cấu trúc nội bộ của JVM, JNI references và các nguồn gốc tham chiếu khác do runtime quản lý. Một object có thể không còn được code nghiệp vụ cần đến nhưng vẫn reachable thông qua một root.

```text
GC Roots
   |
   +--> static cache --> Map --> Entry --> Value
   |
   +--> thread stack --> local variable --> RequestContext
   |
   +--> active thread --> ThreadLocalMap --> Context
   |
   +--> JNI global reference --> Native wrapper

Object không còn đường đi từ bất kỳ GC root nào
   --> eligible for garbage collection
```

### 1.1. Eligible for GC không có nghĩa đã được thu hồi

Khi object không còn reachable, nó trở thành eligible for garbage collection. Đây chỉ là điều kiện để collector có thể thu hồi object, không phải lời hứa rằng object sẽ bị thu hồi ngay lập tức.

GC chạy theo thuật toán và chính sách của JVM. Có object chỉ được phát hiện trong chu kỳ sau; có object được giữ lại qua nhiều chu kỳ do reference; có object cần xử lý finalization hoặc reference queue theo cơ chế riêng. Vì vậy, không nên viết logic ứng dụng dựa trên giả định rằng một object sẽ được thu hồi ngay sau khi biến tham chiếu ra khỏi scope.

### 1.2. GC không đóng mọi tài nguyên

GC chủ yếu quản lý object trên heap. Một object Java có thể là wrapper cho tài nguyên hệ điều hành hoặc native resource, nhưng việc object trở nên unreachable không đồng nghĩa tài nguyên đó được giải phóng ngay.

Ví dụ:

- `InputStream.close()` đóng stream và giải phóng handle/file descriptor theo hợp đồng của implementation.
- `Connection.close()` thường trả connection handle về pool.
- `ExecutorService.shutdown()` ngừng nhận task mới và cho executor hoàn tất các task đang chạy theo chính sách.
- Buffer native hoặc direct memory cần được quản lý theo API và vòng đời của allocator/buffer tương ứng.

Hãy dùng `try-with-resources`, `close()`, `release()` hoặc lifecycle hook phù hợp. Không chờ GC để đóng file, socket, connection, executor hoặc lock ngoài heap.

## 2. `System.gc()` thực sự làm gì?

`System.gc()` là một yêu cầu gợi ý JVM thực hiện garbage collection. API không bảo đảm rằng GC sẽ chạy, chạy ngay, thu hồi một object cụ thể hay trả heap về hệ điều hành.

```java
System.gc();
```

Lời gọi này không nhận danh sách object cần thu hồi. JVM vẫn tự xác định reachability, chọn collector và quyết định cách thực hiện dựa trên cấu hình, trạng thái heap, chính sách runtime và các cờ khởi động.

### 2.1. Không bảo đảm một lần Full GC cụ thể

Trong một số JVM/collector, explicit GC request có thể dẫn đến một chu kỳ collection lớn hoặc một chu kỳ concurrent. Trong cấu hình khác, yêu cầu có thể bị vô hiệu hóa hoặc xử lý khác. Hành vi phụ thuộc implementation, collector và cờ JVM.

Ví dụ, HotSpot có cờ `-XX:+DisableExplicitGC` để bỏ qua các yêu cầu explicit GC. Một số collector/cấu hình có cờ điều khiển cách xử lý explicit request. Không nên giả định mọi JVM đều xử lý `System.gc()` giống nhau.

### 2.2. Có thể gây pause và giảm throughput

Một explicit GC có thể khiến ứng dụng chịu chi phí CPU và thời gian dừng tùy collector. Với collector có pha stop-the-world, request đang chạy có thể bị tạm dừng. Ngay cả collector concurrent cũng cần CPU để đánh dấu, quét hoặc xử lý reference; phần CPU này cạnh tranh với workload ứng dụng.

Nếu gọi `System.gc()` trên mỗi request hoặc sau mỗi batch nhỏ, hệ thống có thể tạo thêm pause, giảm throughput, tăng tail latency và làm thời gian xử lý dao động. Một lần gọi GC không làm object graph nhỏ lại nếu object vẫn được giữ reachable.

### 2.3. Không thể chọn object cụ thể để thu hồi

Không có API Java tiêu chuẩn nào cho phép yêu cầu GC thu hồi chính xác một object hoặc một nhóm object. `System.gc()` chỉ gợi ý collection tổng thể theo chính sách JVM.

Nếu một cache giữ tham chiếu đến hàng triệu object, cần thay đổi cache: eviction, TTL, maximum size hoặc xóa entry không còn cần thiết. Gọi GC trong khi cache vẫn giữ reference không thể thu hồi những object đó.

### 2.4. Không bảo đảm heap committed hoặc RSS giảm

Sau khi GC thu hồi object, JVM có thể giữ các vùng heap đã commit để tái sử dụng cho allocation tiếp theo. Do đó:

- Heap used có thể giảm sau GC.
- Heap committed có thể giữ nguyên.
- RSS của tiến trình có thể không giảm tương ứng.
- Native memory, thread stack, direct buffer hoặc page cache có thể vẫn đang được sử dụng.

Việc trả vùng nhớ về hệ điều hành phụ thuộc collector, JVM, layout vùng nhớ, thời điểm và chính sách uncommit. Không dùng RSS giảm ngay sau `System.gc()` làm tiêu chí duy nhất để kết luận GC thành công hay thất bại.

## 3. Vì sao `System.gc()` thường không giải quyết memory pressure?

Memory pressure có nhiều nguyên nhân khác nhau. Nếu xác định sai loại áp lực, gọi GC có thể không có tác dụng hoặc làm tình hình tệ hơn.

| Triệu chứng | Nguyên nhân có thể có | Hướng xử lý phù hợp |
| --- | --- | --- |
| Heap used cao sau nhiều chu kỳ GC | Object còn reachable hoặc live set thật sự lớn | Tìm GC roots, cache, queue, ThreadLocal và object graph |
| Allocation rate cao, heap lên xuống nhanh | Nhiều object tạm từ request, boxing, String hoặc serialization | Giảm allocation hot path, batch hợp lý và đo bytes/request |
| Old generation tăng dần | Object sống lâu, cache không giới hạn hoặc retention ngoài ý muốn | Heap dump, dominator tree, eviction và lifecycle cleanup |
| Container OOM dù heap chưa đầy | Native memory, direct buffer, thread stack hoặc memory ngoài heap | Đo RSS, NMT, direct memory và container memory |
| File descriptor/socket tăng | Handle chưa đóng, connection churn hoặc leak | Đóng tường minh, kiểm tra pool và descriptor count |
| Heap committed cao sau GC | JVM giữ heap để tái sử dụng hoặc chưa uncommit vùng | Theo dõi used/committed/max và chính sách collector |
| GC pause cao | Heap pressure, allocation lớn hoặc cấu hình/workload không phù hợp | Phân tích GC logs/JFR và điều chỉnh nguyên nhân |

### 3.1. Object vẫn reachable

Một object không thể được thu hồi nếu vẫn có đường tham chiếu mạnh từ GC root. Các nguồn retention phổ biến gồm:

- Static collection hoặc singleton cache không có giới hạn.
- Listener, callback hoặc registry không được unregister.
- `ThreadLocal` trên thread pool không được `remove()` sau request.
- Queue giữ task hoặc payload khi consumer bị chậm.
- Session/request context bị lưu trong field sống lâu.
- Collection giữ view hoặc reference đến dữ liệu lớn ngoài ý muốn.
- JNI global reference hoặc native integration giữ wrapper object.

Trong các trường hợp này, gọi GC không giải phóng object. Cần gỡ reference hoặc điều chỉnh owner/lifecycle.

### 3.2. Allocation churn

Ứng dụng có thể tạo rất nhiều object ngắn hạn. GC thu hồi được chúng, nhưng vẫn phải xử lý allocation và collection. Nếu allocation rate vượt khả năng xử lý của collector, pause hoặc CPU overhead tăng.

Tối ưu cần tập trung vào call site tạo object: boxing trong vòng lặp, nối String, copy collection, parse payload, tạo object trung gian hoặc tạo request context quá lớn. `System.gc()` không giảm lượng object sẽ được tạo ở request tiếp theo.

### 3.3. Native memory và container limit

Java heap chỉ là một phần bộ nhớ tiến trình. Container memory còn có thể gồm metaspace, code cache, direct buffer, thread stack, JNI/native allocation và các vùng runtime khác. Nếu container chạm memory limit, kernel có thể OOM-kill tiến trình dù heap chưa chạm `-Xmx`.

Trong tình huống đó, explicit GC có thể không thu hồi đúng vùng gây áp lực. Cần theo dõi RSS, container working set, direct buffer pool, thread count và Native Memory Tracking khi có thể.

## 4. Các cơ chế reference trong Java

Java cung cấp nhiều loại reference với semantics khác nhau. Chúng ảnh hưởng đến reachability và có thể được collector xử lý khi bộ nhớ chịu áp lực. Chúng không phải cơ chế thay thế cho quản lý ownership tường minh.

### 4.1. Strong reference

Strong reference là kiểu tham chiếu thông thường. Khi object còn reachable qua strong reference từ GC root, GC không thu hồi object đó.

```java
List<byte[]> cache = new ArrayList<>();
cache.add(new byte[10_000_000]);
```

Miễn là `cache` còn reachable và entry chưa bị xóa, mảng byte vẫn được giữ sống. Gọi `System.gc()` không làm mảng này biến mất.

### 4.2. WeakReference

`WeakReference` không giữ referent sống chỉ vì weak reference tồn tại. Khi object không còn strong reference hoặc soft reference đủ mạnh để giữ nó, collector có thể xóa weak reference và đưa nó vào `ReferenceQueue` nếu được đăng ký.

Weak reference hữu ích cho một số registry hoặc metadata gắn với vòng đời object. Nó không phù hợp làm cache có hit rate ổn định vì entry có thể biến mất sau GC mà không theo một chính sách dung lượng hoặc thời gian có thể dự đoán.

```java
ReferenceQueue<MyValue> queue = new ReferenceQueue<>();
WeakReference<MyValue> reference =
        new WeakReference<>(new MyValue(), queue);

MyValue value = reference.get();
if (value == null) {
    // Referent không còn sẵn sàng.
}
```

Trong ví dụ, nếu không lưu strong reference đến `MyValue`, object có thể trở nên eligible for GC ngay sau khi tạo. Việc `get()` trả về object hay `null` phụ thuộc thời điểm collector xử lý; không dùng weak reference để điều khiển logic nghiệp vụ bắt buộc.

### 4.3. SoftReference

Soft reference cho phép JVM giữ referent trong một khoảng thời gian khi bộ nhớ còn phù hợp và có thể xóa nó khi cần bộ nhớ. Thời điểm và chính sách xóa phụ thuộc implementation JVM; ứng dụng không có SLA về thời điểm một soft reference bị clear.

Trước đây, soft reference thường được dùng cho cache. Trong hệ thống hiện đại, cache nên có maximum size/weight, TTL và eviction policy tường minh. SoftReference không cho phép kiểm soát memory budget, hit rate hoặc hành vi dưới áp lực theo cách ổn định.

Nếu dùng soft reference, ứng dụng vẫn phải xử lý trường hợp `get()` trả về `null` và tái tạo dữ liệu khi phù hợp. Không được coi soft reference là bảo đảm giữ cache đến khi heap gần đầy.

### 4.4. PhantomReference và ReferenceQueue

`PhantomReference` không cho phép lấy referent bằng `get()`; `get()` luôn trả về `null`. Nó có thể được dùng để nhận biết object đã đến giai đoạn phantom reachable và phối hợp cleanup ngoài heap trong một số thiết kế.

Phantom reference cần được đăng ký với `ReferenceQueue` và có worker xử lý queue. Việc xử lý có thể diễn ra muộn; không nên dựa vào nó để đóng file/socket đúng hạn hoặc để đáp ứng timeout. Với native resource, ưu tiên API quản lý vòng đời tường minh; phantom reference chỉ nên là một phần của thiết kế chuyên biệt đã được kiểm chứng.

### 4.5. So sánh các loại reference

| Loại reference | Có giữ object sống như strong reference? | Khi nào có thể bị xóa? | Công dụng điển hình |
| --- | --- | --- | --- |
| Strong | Có | Khi không còn đường strong reachability | Sử dụng object bình thường |
| Soft | Có điều kiện theo chính sách memory pressure của JVM | JVM quyết định khi cần bộ nhớ | Cache có thể tái tạo, nhưng khó kiểm soát |
| Weak | Không giữ referent sống khi không còn strong/soft reachability | Collector xử lý weakly reachable object | Registry hoặc metadata gắn với object |
| Phantom | Không cho phép truy cập referent | Sau khi object trở thành phantom reachable và được xử lý | Phối hợp cleanup chuyên biệt qua queue |

Thứ tự xử lý reference và thời điểm clear phụ thuộc collector. Code không nên giả định GC sẽ xử lý tất cả loại reference trong một thời điểm cụ thể.

## 5. Finalization không phải cách ép thu hồi

Finalizer là cơ chế cũ cho phép một class định nghĩa `finalize()` để JVM có thể gọi trước khi thu hồi object. Cơ chế này có thời điểm thực thi không xác định, có thể làm chậm GC và có nhiều vấn đề về bảo mật, hiệu năng cũng như khả năng phục hồi object.

Finalization đã bị deprecated for removal từ JDK 18 theo hướng loại bỏ khỏi nền tảng Java. Không dùng `finalize()` để đóng file, socket, connection hoặc native memory.

### 5.1. Vì sao finalizer không đáng tin cậy?

- Không có bảo đảm thời điểm finalizer chạy.
- Finalizer có thể chạy trên thread riêng và tạo backlog.
- Finalizer ném exception không được truyền như lỗi thông thường cho caller.
- Object có thể được resurrect bằng cách lưu lại `this` vào một static field hoặc nơi khác.
- Finalization có thể làm tăng latency và làm phức tạp reachability.
- Tiến trình có thể dừng trước khi finalizer được chạy.

### 5.2. Dùng Cleaner như lớp bảo vệ cuối

`java.lang.ref.Cleaner` cung cấp cơ chế đăng ký cleanup action khi object được phát hiện không còn reachable theo semantics của Cleaner. Cleanup action chạy bất đồng bộ trên thread do Cleaner quản lý và thời điểm không xác định.

Cleaner có thể hữu ích như một safety net cho native resource, nhưng không thay thế `close()` tường minh. Cleanup action không nên giữ strong reference đến object đăng ký, nếu không nó có thể vô tình ngăn object trở nên unreachable.

Cleanup action nên ngắn, an toàn khi chạy đồng thời và không ném exception. Nếu action ném exception, Cleaner bỏ qua exception đó; caller không nhận được lỗi cleanup theo cách của một lời gọi `close()` thông thường. Vì vậy, nếu cần báo lỗi native cleanup, action phải tự ghi nhận bằng cơ chế chẩn đoán phù hợp và không làm Cleaner thread bị chặn lâu.

Ví dụ khung:

```java
final class NativeHandle implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private long address;

        State(long address) {
            this.address = address;
        }

        @Override
        public synchronized void run() {
            if (address != 0) {
                releaseNative(address);
                address = 0;
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    NativeHandle(long address) {
        this.state = new State(address);
        this.cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }
}
```

Đây là ví dụ minh họa cấu trúc, trong đó `releaseNative` đại diện cho lời gọi giải phóng native memory an toàn. `State` là object độc lập, không giữ tham chiếu đến `NativeHandle`, để tránh tạo vòng giữ sống. Triển khai thực tế phải xử lý thread-safety, trạng thái đóng, lỗi native call và bảo đảm release chỉ xảy ra đúng một lần.

Khi caller gọi `close()`, `cleanable.clean()` chạy cleanup ngay theo lời gọi tường minh. Nếu caller quên đóng, Cleaner có thể chạy cleanup sau khi handle trở nên eligible; không có thời hạn bảo đảm. Vì vậy, vẫn nên dùng `try-with-resources`.

## 6. Những cách “ép GC” không nên dùng

Một số cách thường được thử khi thấy heap cao nhưng không có bảo đảm và có thể tạo rủi ro:

### 6.1. Gọi `System.gc()` liên tục

Gọi GC trong vòng lặp, mỗi request hoặc sau mỗi lần thêm dữ liệu có thể tạo pause và CPU overhead. Nếu object vẫn reachable, heap không giảm. Nếu allocation tiếp tục diễn ra, GC lại phải xử lý lượng object mới.

Chỉ cân nhắc explicit GC trong một số tình huống vận hành rất cụ thể, có số liệu chứng minh lợi ích và đã kiểm thử latency trên đúng collector. Không dùng nó như cơ chế điều khiển bộ nhớ trong business path.

### 6.2. Gọi `System.runFinalization()`

Phương thức này yêu cầu JVM chạy finalizer đang chờ, nhưng không bảo đảm object nào sẽ được finalize hoặc khi nào tất cả finalizer hoàn tất. Finalization đã deprecated for removal. Không dùng phương thức này để giải phóng tài nguyên.

### 6.3. Gán biến thành `null` để ép thu hồi

Gán `null` chỉ loại bỏ một reference. Object chỉ eligible for GC nếu không còn đường tham chiếu mạnh nào khác. Biến local có thể không còn được xem là live sau điểm sử dụng cuối cùng theo phân tích của JVM, nên gán `null` không phải cách đáng tin cậy để điều khiển GC.

```java
byte[] data = loadLargePayload();
process(data);
data = null; // Không bảo đảm GC chạy hoặc heap giảm ngay.
```

Nếu object còn được giữ bởi cache, field, closure, task hoặc thread, gán biến local thành `null` không giải quyết retention. Tập trung loại bỏ owner/reference không còn cần thiết.

### 6.4. Tạo áp lực bộ nhớ giả để kích hoạt GC

Tạo mảng lớn hoặc cấp phát liên tục để “buộc” JVM chạy GC có thể dẫn đến `OutOfMemoryError`, container OOM kill hoặc làm dịch vụ đang hoạt động mất khả năng phục vụ. Đây không phải kỹ thuật thu hồi an toàn.

Không tạo allocation giả trong production để kích hoạt collector. Nếu cần kiểm thử hành vi GC, hãy dùng môi trường thử nghiệm có giới hạn rõ và workload được kiểm soát.

### 6.5. Dùng `finalize()` hoặc Cleaner thay cho close

Các cơ chế cleanup gắn với reachability có thời điểm không xác định. Chúng không phù hợp với deadline, transaction, connection pool hoặc tài nguyên cần được trả ngay khi công việc kết thúc.

## 7. Biện pháp đúng để giảm heap usage

Muốn GC có thể thu hồi object, trước hết phải kết thúc vòng đời sử dụng và loại bỏ reference không còn cần thiết. Một số biện pháp thực tế:

1. Xóa entry cache khi hết TTL hoặc khi vượt maximum size/weight.
2. Xóa request context, listener và registry entry sau khi xử lý.
3. Gọi `ThreadLocal.remove()` trong `finally` trên worker thread dùng chung.
4. Drain hoặc giới hạn queue; không giữ payload vô hạn khi consumer chậm.
5. Đóng stream, socket, connection lease và buffer lease đúng owner.
6. Giảm object tạm và allocation không cần thiết trong hot path.
7. Chia batch lớn thành các phần có vòng đời ngắn và giới hạn rõ.
8. Dừng task và executor theo lifecycle; không giữ thread hoặc callback lâu hơn cần thiết.

### 7.1. Giới hạn cache thay vì dựa vào SoftReference

Cache cần có ngân sách và chính sách eviction. Ví dụ, cache có maximum entry count hoặc maximum weight, TTL và metric cho eviction/hit/miss. Khi vượt ngưỡng, cache chủ động loại entry theo chính sách thay vì chờ JVM quyết định xóa soft reference.

Nếu kích thước mỗi value rất khác nhau, giới hạn số entry không đủ. Cần ước lượng weight hoặc byte size gần đúng và giới hạn tổng trọng số. Weight estimator không nhất thiết chính xác tuyệt đối, nhưng phải ổn định và được hiệu chỉnh bằng profiling.

### 7.2. Giải phóng request-scoped data

Một request có thể tạo context, parsed payload, danh sách kết quả và các buffer tạm. Khi request hoàn tất, các reference đến dữ liệu này cần rời khỏi queue, callback, ThreadLocal và field sống lâu.

```java
try {
    requestContext.set(context);
    handleRequest(context);
} finally {
    requestContext.remove();
}
```

Đây là mẫu cần thiết khi dùng `ThreadLocal` trên thread pool. Worker thread được tái sử dụng sau request; nếu không xóa context, object có thể được giữ sống trong thời gian dài và thậm chí rò rỉ dữ liệu giữa request.

### 7.3. Đóng tài nguyên ngoài heap tường minh

```java
try (InputStream input = Files.newInputStream(path);
     Connection connection = dataSource.getConnection()) {
    process(input, connection);
}
```

Ví dụ minh họa scope cleanup cho stream và connection handle. `Connection.close()` thường trả connection về pool theo hợp đồng driver/pool; nó không nhất thiết đóng connection vật lý. Việc đóng pool thuộc lifecycle của owner cấp cao hơn.

Với direct buffer hoặc native allocation, dùng API quản lý vòng đời được thư viện cung cấp. Không dựa vào `System.gc()` hoặc truy cập internal Cleaner API không được hỗ trợ để ép giải phóng ngay.

## 8. Khi nào explicit GC có thể được cân nhắc?

Explicit GC không phải công cụ tối ưu thường xuyên, nhưng có thể có tình huống vận hành đặc biệt cần đánh giá.

Ví dụ, một tiến trình batch vừa hoàn tất giai đoạn xử lý tạo ra lượng lớn object tạm và sắp chuyển sang giai đoạn có yêu cầu memory footprint khác. Một lần explicit GC trong khoảng nghỉ có thể được thử nghiệm nếu collector hỗ trợ, object graph đã được giải phóng và có bằng chứng heap committed có thể được uncommit hoặc memory pressure giảm.

Trước khi dùng, cần xác minh:

- Object của giai đoạn trước thực sự không còn reachable.
- Collector/JVM đang dùng xử lý explicit request như thế nào.
- Cờ `DisableExplicitGC` hoặc cấu hình liên quan có đang bật không.
- Pause, CPU overhead và latency của lần gọi có chấp nhận được không.
- Heap used, committed, RSS và native memory thay đổi ra sao.
- Hiệu quả có lặp lại ổn định trên môi trường triển khai thật không.

Nếu không có số liệu cho thấy lợi ích rõ ràng, để JVM tự quản lý GC thường phù hợp hơn. Có thể dùng process boundary hoặc tách workload batch sang worker riêng nếu cần giải phóng toàn bộ heap của một giai đoạn một cách xác định hơn.

## 9. Đo lường trước và sau GC

Để đánh giá GC, phải quan sát nhiều chỉ số cùng lúc. Một con số heap used đơn lẻ không đủ.

### 9.1. Heap used, committed và max

- **Used:** dung lượng heap hiện đang được sử dụng cho object.
- **Committed:** dung lượng heap JVM đã cam kết để có thể dùng.
- **Max:** giới hạn heap tối đa JVM có thể sử dụng theo cấu hình/runtime.

Sau GC, used có thể giảm trong khi committed không đổi. JVM giữ committed để tránh phải xin thêm vùng nhớ ở lần allocation sau. `-Xmx` giới hạn heap tối đa, không phải cam kết rằng toàn bộ vùng đó đã được cấp từ đầu hoặc sẽ được trả lại hệ điều hành ngay sau GC.

### 9.2. Chỉ số GC

Theo dõi:

- Số lần và thời lượng Young/Minor GC, Old/Major GC hoặc các pha tương ứng của collector.
- Tổng thời gian ứng dụng bị pause.
- Allocation rate và promotion rate.
- Heap occupancy trước/sau collection.
- Live set sau collection và xu hướng qua thời gian.
- Reference processing và thời gian xử lý nếu có dấu hiệu liên quan.
- Throughput, p95/p99 latency, timeout và error rate.

Tên và cách phân loại sự kiện GC thay đổi theo collector và JDK. Hãy đọc log theo collector đang dùng thay vì áp một cách gọi chung cho mọi JVM.

### 9.3. Chỉ số native và container

Khi điều tra OOM, bổ sung:

- RSS và memory working set của container.
- Direct buffer count/capacity.
- Metaspace và code cache.
- Thread count và stack memory ước tính.
- Native Memory Tracking nếu được bật.
- File descriptor, socket và connection pool usage.
- Container memory limit và trạng thái OOM kill.

Nếu heap used thấp nhưng RSS cao, cần tìm thành phần ngoài heap hoặc vùng heap đã commit. Không nên tăng `-Xmx` khi container memory budget không đủ cho native memory và thread stack.

## 10. Công cụ chẩn đoán

### 10.1. GC logs

GC logs giúp xác định collection xảy ra khi nào, mất bao lâu và heap occupancy thay đổi ra sao. Trên các JDK hiện đại, logging được cấu hình qua unified logging, ví dụ:

```text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
```

Đây là ví dụ cấu hình cho HotSpot JDK hiện đại; cú pháp và tag có thể khác theo phiên bản/runtime. Log nên được thu thập trong khoảng thời gian có tải đại diện và được đối chiếu với request latency.

### 10.2. Java Flight Recorder

JFR có thể ghi allocation, GC pause, thread state, lock contention và nhiều sự kiện runtime khác. Dữ liệu này giúp phân biệt allocation churn với retained heap, đồng thời tìm call site tạo object.

### 10.3. Heap dump và dominator tree

Heap dump cho biết object nào còn sống tại thời điểm chụp. Trong Eclipse MAT, histogram và dominator tree giúp tìm collection hoặc object giữ retained heap lớn. Paths to GC Roots giúp xác định vì sao object chưa thể thu hồi.

Heap dump thường không giải thích đầy đủ object tạm đã được thu hồi trước thời điểm chụp. Muốn tìm nơi tạo object, cần allocation profiling như JFR hoặc profiler phù hợp.

### 10.4. JMX và MemoryMXBean

JMX `MemoryMXBean` và `MemoryPoolMXBean` cung cấp số liệu về heap/non-heap usage và memory pool. Các số liệu này hữu ích cho dashboard và alert, nhưng cần hiểu phạm vi của từng pool và collector. `Runtime.freeMemory()` cũng không phải phép đo toàn bộ memory còn khả dụng của container.

Ví dụ đọc heap usage:

```java
MemoryUsage heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
long used = heap.getUsed();
long committed = heap.getCommitted();
long max = heap.getMax();
```

Đây là snapshot tại một thời điểm. Để hiểu xu hướng, cần lấy mẫu theo thời gian và đối chiếu với GC events, allocation và tải.

## 11. Xử lý `OutOfMemoryError` đúng cách

`OutOfMemoryError` có thể xảy ra khi JVM không thể cấp phát object cần thiết sau khi đã thực hiện các nỗ lực thu hồi phù hợp. Nguyên nhân không chỉ là heap đầy.

Các dạng thường gặp:

- `Java heap space`: không đủ heap để cấp phát object.
- `GC overhead limit exceeded`: JVM dành tỷ lệ thời gian lớn cho GC nhưng thu hồi được quá ít trong một số điều kiện/collector.
- `Metaspace`: không đủ vùng metaspace hoặc chạm giới hạn cấu hình.
- `Direct buffer memory`: không cấp phát được direct buffer theo giới hạn runtime.
- `unable to create native thread`: hệ điều hành hoặc giới hạn tiến trình không cho tạo thêm thread.
- Native allocation failure: cấp phát native memory thất bại.

Không nên bắt `OutOfMemoryError` rồi tiếp tục xử lý request như bình thường. Sau OOM, trạng thái ứng dụng có thể không còn đủ tài nguyên để đảm bảo invariants. Cần ghi nhận diagnostic phù hợp, bảo toàn dữ liệu quan trọng nếu có thể và để orchestration/restart policy xử lý theo thiết kế vận hành.

### 11.1. Heap dump on OOM

Có thể cấu hình JVM tạo heap dump khi gặp OOM, ví dụ trên HotSpot:

```text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/app/heapdump.hprof
```

Đường dẫn cần có dung lượng và quyền ghi phù hợp. Heap dump có thể rất lớn, chứa dữ liệu nhạy cảm và làm tăng I/O; cần có chính sách lưu trữ, bảo vệ và xóa phù hợp. Với container, cần bảo đảm volume còn đủ dung lượng để dump hoàn tất.

### 11.2. Phân biệt leak và capacity shortage

Nếu live set tăng đều qua nhiều chu kỳ với cùng tải, có thể có retention/leak. Nếu live set ổn định nhưng peak allocation vượt heap budget trong spike, vấn đề có thể là capacity hoặc concurrency. Nếu heap ổn định nhưng RSS tăng, cần điều tra native memory, direct buffer hoặc thread.

Không tăng heap ngay khi gặp OOM nếu container limit không đủ. Tăng `-Xmx` có thể khiến tiến trình bị OOM kill sớm hơn do tổng memory vượt giới hạn container.

## 12. Ví dụ: vì sao `System.gc()` không giải phóng cache

```java
final class ReportCache {
    private static final Map<String, byte[]> CACHE = new HashMap<>();

    static void put(String key, byte[] report) {
        CACHE.put(key, report);
    }

    static void releaseAll() {
        CACHE.clear();
        System.gc();
    }
}
```

Trước khi gọi `CACHE.clear()`, các mảng byte vẫn reachable qua static map. GC không thể thu hồi chúng. Sau khi clear, các mảng không còn được map giữ; nếu không có reference khác, chúng trở thành eligible for GC. `System.gc()` vẫn không bảo đảm thu hồi ngay và không bảo đảm committed heap/RSS giảm.

Trong ứng dụng thực tế, `releaseAll()` nên được thay bằng cache có maximum size, TTL và eviction policy. Không nên có thao tác clear toàn bộ cache cộng explicit GC trên đường request thông thường.

## 13. Checklist vận hành

Khi thấy heap hoặc memory pressure tăng, kiểm tra theo thứ tự:

- [ ] Xác định đang tăng heap used, heap committed, RSS hay container working set.
- [ ] Xem live set sau nhiều chu kỳ GC có tăng liên tục không.
- [ ] Kiểm tra allocation rate, GC CPU, pause và p95/p99 latency.
- [ ] Tìm object giữ sống qua GC roots, cache, queue, static field và ThreadLocal.
- [ ] Kiểm tra collection có giới hạn size/weight và eviction không.
- [ ] Kiểm tra stream, socket, connection lease và buffer lease có được đóng/trả không.
- [ ] Kiểm tra direct memory, metaspace, thread stack và native allocation.
- [ ] Xác minh CPU/memory limit của container và trạng thái OOM kill.
- [ ] Chỉ thử explicit GC trong môi trường kiểm soát hoặc tình huống vận hành đã có số liệu.
- [ ] So sánh trước/sau bằng cùng workload và collector/JDK.

## 14. Nguyên tắc thực hành

- Xem `System.gc()` là gợi ý, không phải lệnh thu hồi bắt buộc.
- Không dựa vào explicit GC để điều khiển latency hoặc giải phóng object cụ thể.
- Loại bỏ reference không còn cần thiết và quản lý cache/queue bằng ngân sách rõ ràng.
- Đóng file, socket, connection, executor và native resource tường minh theo owner.
- Dùng weak/soft/phantom reference đúng semantics; không dùng chúng thay cache policy hoặc close.
- Tránh finalizer; dùng `AutoCloseable` và Cleaner chỉ như lớp bảo vệ cuối cho trường hợp phù hợp.
- Không tạo áp lực bộ nhớ giả để kích hoạt GC.
- Theo dõi heap used/committed/max cùng RSS, direct memory, thread và container limit.
- Dùng GC logs, JFR, heap dump, MAT và JMX để tìm nguyên nhân trước khi thay đổi cấu hình.
- Khi gặp OOM, phân biệt heap exhaustion với native/container memory pressure trước khi tăng heap.

GC là cơ chế tự động thu hồi object không còn reachable, không phải công cụ đóng tài nguyên hoặc nút điều khiển bộ nhớ tức thời. `System.gc()` không bảo đảm chạy hay thu hồi một object cụ thể; nó còn có thể làm tăng pause và CPU overhead. Cách quản lý bền vững là kiểm soát ownership, kết thúc vòng đời resource đúng lúc, loại bỏ reference không cần thiết, giới hạn cache/queue và dùng số liệu heap cùng native memory để xác định nguyên nhân.
