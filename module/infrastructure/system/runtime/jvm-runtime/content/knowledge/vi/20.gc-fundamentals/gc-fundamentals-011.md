# Giới hạn của System.gc() và các giả định sai về thời điểm thu gom

Khi thấy heap tăng, nhiều lập trình viên thử gọi System.gc() với hy vọng JVM lập tức giải phóng object không còn dùng. Cách làm này thường xuất phát từ một giả định sai: chương trình có thể chủ động quyết định chính xác khi nào Garbage Collector (GC) chạy và object nào sẽ biến mất sau lời gọi đó.

System.gc() chỉ là một yêu cầu gợi ý cho JVM thực hiện nỗ lực thu gom. Nó không phải lệnh buộc mọi object không còn được sử dụng phải bị thu hồi ngay, không bảo đảm heap giảm về một con số cụ thể và không sửa được memory leak do object vẫn còn reachable. Hành vi thực tế còn phụ thuộc collector, phiên bản JDK, cấu hình runtime và trạng thái bộ nhớ.

Cần phân biệt ba việc khác nhau:

1. Object không còn reachable theo quy tắc của Java và đủ điều kiện để GC thu hồi.
2. Collector thực sự chạy và xử lý object đó.
3. JVM giảm dung lượng heap đã commit hoặc trả bộ nhớ về hệ điều hành.

Ba việc này không xảy ra đồng thời và không có cùng một bảo đảm. Object có thể đủ điều kiện thu hồi nhưng chưa được xử lý; GC có thể chạy nhưng phần lớn heap vẫn chứa object còn sống; heap used có thể giảm trong khi heap committed hoặc RSS của process vẫn giữ nguyên.

Bài học thuộc chương **Nền tảng GC** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Giải thích hợp đồng và giới hạn của System.gc() và Runtime.gc().
- Phân biệt yêu cầu explicit GC với điều kiện kích hoạt GC tự động.
- Giải thích vì sao không thể dự đoán chính xác thời điểm thu gom.
- Phân biệt heap used, committed, maximum và bộ nhớ của toàn process.
- Hiểu ảnh hưởng của collector, JDK và JVM flags tới explicit GC.
- Nhận diện chi phí latency, throughput và CPU khi gọi explicit GC.
- Giải thích vì sao System.gc() không sửa memory leak hoặc giải phóng tài nguyên native một cách xác định.
- Thiết kế test không phụ thuộc vào việc GC phải chạy ngay.
- Đọc GC log, JFR, class histogram và heap dump để điều tra áp lực bộ nhớ.
- Chọn cách quản lý vòng đời object và resource có thể kiểm chứng.

## 1. System.gc() thực sự yêu cầu điều gì?

Java cung cấp phương thức tĩnh System.gc():

~~~java
System.gc();
~~~

Lời gọi này tương đương về mục đích với việc yêu cầu runtime thực hiện garbage collection thông qua Runtime.getRuntime().gc():

~~~java
Runtime.getRuntime().gc();
~~~

API mô tả đây là một gợi ý để JVM dành nỗ lực thu hồi bộ nhớ đang được các object đã bỏ đi chiếm giữ. JVM có thể bỏ qua yêu cầu. Ngay cả khi runtime thực hiện một đợt GC, chương trình cũng không có bảo đảm rằng mọi object đã không còn được sử dụng sẽ được thu hồi ngay tại thời điểm lời gọi trả về.

### Một yêu cầu, không phải một cam kết

System.gc() không nhận tham số để chỉ định:

- Object hoặc class nào phải được thu hồi.
- Generation, region hoặc heap area nào phải được xử lý.
- Collector phải chạy trong bao lâu.
- Pause được phép kéo dài bao nhiêu.
- Dung lượng heap phải giảm bao nhiêu.
- Bộ nhớ nào phải được trả về hệ điều hành.

Ứng dụng không có API chuẩn để yêu cầu GC thu hồi một instance cụ thể. Khi không còn strong reachability, object trở thành ứng viên thu hồi theo quy tắc reachability; thời điểm xử lý thuộc quyền quyết định của JVM.

### Runtime.gc() có bảo đảm mạnh hơn không?

Không. Runtime.getRuntime().gc() và System.gc() có cùng ý nghĩa yêu cầu explicit collection. Chọn cách gọi nào không làm tăng mức bảo đảm về thời điểm hay số object được thu hồi.

~~~java
Runtime runtime = Runtime.getRuntime();

runtime.gc();  // Vẫn chỉ là yêu cầu cho runtime.
System.gc();   // Không có bảo đảm mạnh hơn.
~~~

Không nên tạo wrapper như forceGarbageCollection() rồi đặt tên khiến người đọc nghĩ thao tác này có thể ép JVM thu hồi chính xác.

## 2. Ba trạng thái cần phân biệt: eligible, collected và memory returned

Một object không còn được chương trình sử dụng chưa chắc đã đủ điều kiện thu hồi. Nếu vẫn có đường tham chiếu từ GC roots, object còn reachable và collector phải giữ nó.

Khi object đã không còn reachable theo các quy tắc áp dụng, nó đủ điều kiện để collector thu hồi. Nhưng điều kiện đó không buộc collector chạy ngay.

Sau khi collector xử lý object, dung lượng heap được giải phóng cho JVM tái sử dụng. Điều đó cũng không đồng nghĩa JVM lập tức trả vùng heap ấy cho hệ điều hành.

### Ví dụ về ba giai đoạn

~~~text
Application drops its last strong reference
                 |
                 v
        Object becomes eligible
                 |
                 | GC has not necessarily run
                 v
       Collector processes the object
                 |
                 v
        Heap space becomes reusable
                 |
                 | May remain committed to JVM
                 v
    JVM may or may not return memory to OS
~~~

### Object đủ điều kiện thu hồi

~~~java
byte[] payload = new byte[20_000_000];

process(payload);

payload = null;
~~~

Sau khi không còn reference nào khác giữ array, object có thể trở thành unreachable. Tuy nhiên, nếu process() lưu payload vào cache hoặc một task khác, object vẫn reachable.

Gán null chỉ loại bỏ một cạnh tham chiếu cụ thể. Nó không chứng minh rằng toàn bộ đường giữ object đã biến mất.

### Collector xử lý object

GC có thể chạy khi JVM thấy cần thiết dựa trên allocation pressure, occupancy, heap region, pause target và chiến lược của collector. Lời gọi System.gc() có thể ảnh hưởng quyết định này, nhưng không cung cấp cam kết rằng một object cụ thể sẽ được xử lý ngay.

### Heap space được tái sử dụng

Sau khi object được thu hồi, JVM có thể tái sử dụng phần dung lượng đó cho allocation tiếp theo. Heap committed vẫn có thể giữ nguyên vì JVM dự kiến cần dùng lại vùng nhớ.

### Bộ nhớ được trả về hệ điều hành

Việc uncommit hoặc trả vùng nhớ cho hệ điều hành là một quyết định riêng của JVM và collector. Nó phụ thuộc cấu hình, khả năng co heap, thời điểm, kích thước vùng và chính sách runtime.

Vì vậy, nhìn RSS của process không giảm sau GC không chứng minh rằng GC không thu hồi object. Ngược lại, heap used giảm cũng không có nghĩa toàn bộ bộ nhớ process đã được trả lại.

## 3. Vì sao không thể dự đoán chính xác thời điểm GC?

GC là một phần của runtime, được điều phối theo tình trạng bộ nhớ và chính sách của collector. Ứng dụng tạo allocation, bỏ reference và tiếp tục chạy; JVM quyết định khi nào cần thu thập.

Các yếu tố thường ảnh hưởng tới quyết định này:

- Tốc độ allocation và lượng object sống sót.
- Dung lượng heap hiện tại và giới hạn heap.
- Phân bố object giữa các generation hoặc region.
- Khả năng cấp phát ở vùng tiếp theo.
- Mục tiêu pause và throughput.
- Collector đang sử dụng.
- Cấu hình JDK và JVM flags.
- Hoạt động concurrent, background hoặc explicit GC.
- Áp lực bộ nhớ của process và môi trường chạy.

### Allocation pressure

Một ứng dụng tạo object nhanh có thể kích hoạt GC thường xuyên hơn ứng dụng tạo ít object. Nếu phần lớn object có vòng đời ngắn, nhiều object có thể được thu hồi ở young collection.

Ngược lại, nếu nhiều object sống lâu và được promote hoặc giữ trong old generation, collector có thể cần một chu kỳ xử lý khác.

### Heap occupancy

Một heap có mức sử dụng cao có thể thúc đẩy collection, nhưng không có một ngưỡng phần trăm chung áp dụng cho mọi collector. Một số collector dùng region, allocation reserve, adaptive policy hoặc concurrent cycle để quyết định thời điểm.

### Pause target và throughput

Collector có thể cân bằng giữa thời gian dừng ứng dụng, CPU dành cho GC và lượng công việc thu hồi. Một cấu hình ưu tiên latency có thể chấp nhận nhiều công việc concurrent hơn; cấu hình ưu tiên throughput có thể chọn hành vi khác.

### Không thể dùng thời gian ngủ để chờ GC

~~~java
payload = null;
Thread.sleep(1_000);

System.out.println("Assume payload has been collected");
~~~

Một giây ngủ không tạo bảo đảm rằng GC đã chạy hoặc object đã được xử lý. Thread.sleep() cũng không phải cơ chế đồng bộ với collector.

Nếu cần xác định xu hướng bộ nhớ, hãy quan sát GC event và heap metric theo thời gian thay vì suy luận từ một khoảng delay cố định.

## 4. Những giả định sai phổ biến về System.gc()

| Giả định | Thực tế |
|---|---|
| System.gc() buộc JVM thu gom ngay. | Đây là yêu cầu gợi ý; JVM có thể bỏ qua. |
| Khi lời gọi trả về, mọi object unreachable đều đã bị thu hồi. | Không có bảo đảm cho từng object hoặc dung lượng cụ thể. |
| Gọi System.gc() làm heap used luôn giảm. | Object còn sống, reference processing và hành vi collector có thể khiến mức used không giảm như mong đợi. |
| Heap used giảm thì process RSS phải giảm. | Heap committed và native memory có thể vẫn được giữ lại. |
| Gọi nhiều lần sẽ thu hồi được nhiều hơn. | Lặp lời gọi có thể chỉ tăng overhead và pause. |
| System.gc() sửa được memory leak. | Object vẫn reachable không thể được GC thu hồi chỉ vì gọi explicit GC. |
| System.gc() đóng file, socket và native handle. | GC không thay thế close() và quản lý resource tường minh. |
| System.gc() là memory barrier. | Nó không thay thế volatile, synchronized hoặc các cơ chế happens-before. |
| Có thể kiểm thử Cleaner/finalizer bằng một lời gọi GC. | Thời điểm xử lý và cleanup không được bảo đảm. |
| Mọi collector xử lý explicit GC giống nhau. | Hành vi phụ thuộc collector, JDK và flags. |

## 5. Explicit GC và automatic GC khác nhau thế nào?

**Automatic GC** là hoạt động thu gom được JVM tự kích hoạt theo chiến lược của collector. Đây là đường vận hành bình thường của ứng dụng Java.

**Explicit GC** là yêu cầu do ứng dụng hoặc công cụ runtime đưa ra, ví dụ System.gc(), Runtime.gc() hoặc một lệnh quản trị như jcmd GC.run.

Hai đường này có thể dẫn tới hoạt động collection khác nhau tùy collector và cấu hình.

### Automatic collection

JVM có thể kích hoạt young collection, mixed collection, concurrent marking hoặc một chu kỳ khác khi điều kiện runtime phù hợp.

Ứng dụng không cần gọi System.gc() sau mỗi lần tạo nhiều object. Collector đã theo dõi allocation và quản lý heap.

### Explicit collection

Khi nhận yêu cầu explicit GC, HotSpot có thể thực hiện hành động collection theo chính sách collector hiện tại. Ở một số cấu hình, nó có thể gây Full GC hoặc pause đáng kể. Ở cấu hình khác, explicit request có thể được xử lý concurrent hoặc bị vô hiệu hóa.

Không suy luận hành vi chỉ từ tên System.gc(). Hãy kiểm tra collector đang dùng, phiên bản JDK, flags và GC log thực tế.

### Lệnh quản trị cũng không phải bảo đảm

~~~bash
jcmd <pid> GC.run
~~~

Lệnh này gửi yêu cầu GC tới JVM đích. Nó hữu ích trong một số tình huống chẩn đoán có kiểm soát, nhưng vẫn phụ thuộc runtime và có thể ảnh hưởng hiệu năng. Không dùng như một bước mặc định trong health check hoặc request path.

## 6. Hành vi phụ thuộc collector và cấu hình JVM

Explicit GC không có một kiểu thực thi giống nhau trên mọi collector. Cần đọc cấu hình runtime thay vì dựa trên trải nghiệm từ một máy hoặc một JDK khác.

### HotSpot và Full GC

Trong một số cấu hình HotSpot, explicit GC có thể dẫn tới một đợt Full GC. Full GC có thể xử lý phạm vi heap rộng và gây pause dài, tùy collector và tình trạng heap.

Với G1, flag HotSpot như ExplicitGCInvokesConcurrent có thể làm thay đổi cách explicit request được xử lý để kích hoạt chu kỳ concurrent thay vì hành vi Full GC mặc định của cấu hình tương ứng. Hãy kiểm tra tài liệu của JDK đang triển khai và xác nhận bằng log; đừng sao chép flag từ một môi trường khác.

### Vô hiệu hóa explicit GC

HotSpot cung cấp flag:

~~~bash
-XX:+DisableExplicitGC
~~~

Flag này có thể khiến các yêu cầu explicit GC như System.gc() bị bỏ qua. Đây là một lựa chọn vận hành có thể dùng khi ứng dụng hoặc thư viện gọi explicit GC gây ảnh hưởng không mong muốn.

Tuy nhiên, automatic GC vẫn hoạt động theo chính sách collector. Vô hiệu hóa explicit GC không có nghĩa tắt toàn bộ garbage collection.

### Concurrent explicit collection

Một số collector hoặc cấu hình có thể xử lý yêu cầu explicit GC bằng một chu kỳ concurrent hoặc một dạng collection ít dừng ứng dụng hơn. Concurrent không có nghĩa hoàn toàn không pause: các collector vẫn có thể cần những pha dừng ngắn để đồng bộ trạng thái.

### Collector hiện đại

G1, ZGC, Shenandoah và các collector khác có chiến lược quản lý heap khác nhau. Cách chúng phản ứng với explicit GC, thu hồi vùng nhớ và trả committed memory về hệ điều hành phụ thuộc phiên bản JDK và cấu hình.

Không dùng một quan sát từ Serial GC hoặc Parallel GC để khẳng định hành vi của ZGC hoặc Shenandoah.

## 7. Chi phí vận hành của việc gọi System.gc()

Explicit GC có thể tạo chi phí ngay cả khi nó thu hồi được một phần bộ nhớ.

### Latency và pause

Nếu yêu cầu dẫn tới một pha stop-the-world lớn, tất cả hoặc phần lớn application thread có thể bị tạm dừng trong thời gian collection. Với dịch vụ có SLA latency, một pause dài có thể gây tăng p99/p999 hoặc timeout request.

### Throughput

GC tiêu tốn CPU cho việc đánh dấu, quét, copy, compact hoặc xử lý reference. Nếu explicit GC xảy ra quá thường xuyên, CPU dành cho application work giảm.

### Concurrent overhead

Ngay cả khi collector thực hiện concurrent cycle, GC vẫn sử dụng CPU và băng thông bộ nhớ trong lúc ứng dụng tiếp tục chạy. Nó có thể làm tăng contention và giảm throughput.

### Lặp lại vô ích

~~~java
while (true) {
    createObjects();
    System.gc();
}
~~~

Mẫu này có thể tạo collection liên tục, gây pause và tiêu tốn CPU. Nó cũng không bảo đảm rằng object còn reachable sẽ biến mất.

### Gọi trong request path

Không nên gọi System.gc() mỗi khi một request hoàn tất, khi một batch xử lý xong hoặc khi cache xóa entry. Việc đó khiến application code can thiệp vào chính sách quản lý heap của runtime và có thể tạo spike latency khó dự đoán.

Nếu ứng dụng có memory pressure, hãy điều tra allocation rate, retained objects, heap sizing và collector behavior.

## 8. Vì sao System.gc() không sửa được memory leak?

GC xác định object sống dựa trên reachability. Nếu một object vẫn có đường tham chiếu hợp lệ từ GC roots, collector không thể thu hồi nó chỉ vì ứng dụng không còn cần object đó về mặt nghiệp vụ.

Ví dụ:

~~~java
class Cache {
    static final Map<String, byte[]> VALUES = new HashMap<>();

    static void put(String key, byte[] value) {
        VALUES.put(key, value);
    }
}
~~~

Mỗi value vẫn reachable qua static field → map → entry → byte array. Gọi System.gc() không làm mất đường tham chiếu này.

### Các nguồn retention thường gặp

- Static collection không giới hạn.
- Cache không có eviction hoặc TTL cleanup.
- Listener không được unregister.
- ThreadLocal không được remove trên thread pool.
- Executor queue giữ task và object đã capture.
- Class loader cũ vẫn được thread hoặc registry giữ.
- JNI global reference không được xóa.
- Callback hoặc closure giữ request context đã hết vòng đời.

### Điều tra memory leak

Hãy tìm đường từ object nghi vấn tới GC roots. Heap dump và công cụ như Eclipse MAT có thể cho biết:

- Object nào có retained heap lớn.
- Dominator nào giữ một nhóm object.
- Path to GC roots đi qua static field, thread, listener hay cache nào.
- Số lượng instance tăng giữa các lần snapshot ra sao.

Sửa leak bằng cách loại bỏ reference không còn hợp lệ, giới hạn cache hoặc kết thúc lifecycle của thành phần. System.gc() không thay thế việc sửa ownership.

## 9. System.gc() không phải cơ chế đóng tài nguyên

GC quản lý bộ nhớ object trên Java heap. Nhiều tài nguyên mà ứng dụng sử dụng có vòng đời riêng:

- File descriptor.
- Socket và network connection.
- Database connection.
- Native memory.
- Direct byte buffer.
- Handle của thư viện native.
- Lock hoặc session ở hệ thống bên ngoài.

Một object wrapper trở thành unreachable không có nghĩa tài nguyên bên ngoài được đóng ngay. Cleanup dựa trên finalization hoặc Cleaner có thời điểm không xác định.

### Dùng try-with-resources

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

InputStream được đóng khi block kết thúc theo luồng điều khiển, kể cả khi có exception. Đây là cách quản lý resource có thể kiểm chứng.

### Đóng socket và connection tường minh

~~~java
try (Socket socket = new Socket(host, port)) {
    communicate(socket);
}
~~~

Nếu API cung cấp close(), shutdown(), release() hoặc dispose(), hãy dùng cơ chế lifecycle được API định nghĩa.

### Cleaner chỉ là safety net

Cleaner có thể thực hiện cleanup khi object tới phantom reachability, nhưng không bảo đảm chạy ngay. Nó phù hợp làm lớp dự phòng cho một số native resource wrapper, không phải hợp đồng đóng tài nguyên chính.

Không gọi System.gc() với hy vọng file, socket hoặc connection sẽ được đóng trước khi chương trình tiếp tục.

## 10. Finalization, Cleaner và giả định về thời điểm cleanup

Trong các phiên bản Java cũ, finalize() từng được dùng để yêu cầu JVM gọi một phương thức trước khi thu hồi object. Finalization có nhiều vấn đề:

- Không có thời điểm thực thi xác định.
- Có thể trì hoãn thu hồi object.
- Có thể tạo thêm áp lực bộ nhớ.
- Finalizer có thể làm object sống lại bằng cách lưu this vào nơi reachable.
- Thứ tự finalization giữa các object không được bảo đảm.
- Exception và lỗi trong finalizer khó kiểm soát.

Finalization đã bị deprecated for removal từ JDK 18. Không thiết kế resource management mới dựa trên finalize().

Cleaner hiện đại hơn nhưng vẫn chạy theo reachability và không có thời điểm cleanup xác định.

~~~java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicLong;

class NativeOwner implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private final AtomicLong handle;

        State(long handle) {
            this.handle = new AtomicLong(handle);
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0);
            if (value != 0) {
                releaseNativeHandle(value);
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    NativeOwner(long handle) {
        state = new State(handle);
        cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }
}
~~~

Đây là mẫu minh họa. State phải độc lập và không giữ strong reference ngược tới NativeOwner; nếu không, owner có thể bị giữ sống qua cleanup action. Phương thức releaseNativeHandle() là lời gọi native giả định. AtomicLong giúp lấy handle đúng một lần ngay cả khi close() và Cleaner action cùng được gọi.

### System.gc() có buộc finalizer hoặc Cleaner chạy không?

Không nên dựa vào điều đó. Một lời gọi GC không cung cấp bảo đảm rằng mọi finalizer hoặc Cleaner action sẽ chạy trước khi lời gọi trả về. System.runFinalization() cũng chỉ là yêu cầu runtime xử lý các finalizer đang chờ theo khả năng; nó không tạo một hợp đồng cleanup xác định cho ứng dụng.

Nếu resource cần được đóng đúng lúc, hãy gọi close() tường minh.

## 11. System.gc() không phải memory barrier hay synchronization

Một hiểu nhầm khác là GC làm mới trạng thái bộ nhớ nên các thread sẽ nhìn thấy dữ liệu mới sau khi gọi System.gc().

Điều này sai. System.gc() không thay thế quan hệ happens-before của Java Memory Model.

~~~java
// Thread A
sharedValue = 42;

// Thread B
System.gc();
System.out.println(sharedValue);
~~~

Nếu sharedValue không được bảo vệ bằng synchronized, volatile, atomic hoặc cơ chế publish an toàn, lời gọi System.gc() không bảo đảm Thread B nhìn thấy 42.

### Dùng synchronization đúng mục đích

~~~java
class SharedState {
    private volatile int value;

    void publish(int next) {
        value = next;
    }

    int read() {
        return value;
    }
}
~~~

Hoặc dùng lock:

~~~java
class SharedCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
~~~

Synchronization quản lý visibility và ordering theo Java Memory Model. GC quản lý vòng đời object. Hai cơ chế giải quyết hai vấn đề khác nhau.

## 12. Heap used, committed, max và RSS không giống nhau

Khi đánh giá tác động của GC, cần hiểu các chỉ số bộ nhớ.

- **Heap used:** phần heap đang được object sử dụng tại thời điểm đo.
- **Heap committed:** dung lượng heap JVM đã commit để có thể sử dụng.
- **Heap max:** giới hạn heap tối đa JVM được phép dùng theo cấu hình.
- **Process RSS:** lượng trang bộ nhớ của process hiện diện trong RAM theo cách hệ điều hành báo cáo; nó bao gồm nhiều vùng ngoài Java heap.

### Runtime memory metrics

Có thể đọc một số chỉ số bằng Runtime:

~~~java
Runtime runtime = Runtime.getRuntime();

long used = runtime.totalMemory() - runtime.freeMemory();
long committed = runtime.totalMemory();
long max = runtime.maxMemory();

System.out.printf(
        "used=%d committed=%d max=%d%n",
        used, committed, max);
~~~

Các giá trị này là snapshot tại thời điểm gọi. Chúng không tạo một phép đo đồng bộ với GC và có thể thay đổi ngay sau đó.

### Heap used giảm nhưng committed không giảm

Ví dụ minh họa:

| Thời điểm | Heap used | Heap committed | Heap max |
|---|---:|---:|---:|
| Trước GC | 700 MB | 1.024 MB | 2.048 MB |
| Sau GC | 250 MB | 1.024 MB | 2.048 MB |

GC đã làm giảm lượng object đang sử dụng, nhưng JVM vẫn giữ 1.024 MB heap committed để phục vụ allocation tiếp theo.

### Heap committed giảm nhưng RSS không giảm tương ứng

RSS còn bao gồm:

- Metaspace.
- Code cache.
- Thread stack.
- Direct buffer và native allocation.
- Thư viện native.
- Memory mapping.
- Runtime và các vùng dữ liệu khác.

Vì vậy, không thể dùng một chỉ số duy nhất để kết luận toàn bộ memory behavior.

### Trả bộ nhớ về OS phụ thuộc runtime

Một số collector có thể uncommit hoặc trả region về hệ điều hành trong những điều kiện nhất định. Việc này phụ thuộc collector, JDK, heap sizing, idle behavior và flags.

Không có bảo đảm rằng mỗi lần System.gc() chạy, committed heap hoặc RSS sẽ giảm.

## 13. Kiểm thử không được phụ thuộc vào việc GC chạy đúng lúc

Một test thông thường không nên khẳng định rằng System.gc() làm một object biến mất ngay.

Ví dụ dễ gây flaky:

~~~java
Object referent = new Object();
WeakReference<Object> weak = new WeakReference<>(referent);

referent = null;
System.gc();

assertNull(weak.get());
~~~

Test này không đáng tin cậy vì:

- JVM có thể bỏ qua explicit GC.
- Thời điểm GC không được bảo đảm.
- Object có thể còn strong reference tạm thời do cách code được biên dịch hoặc thực thi.
- Collector có thể chưa xử lý weak reference.
- Môi trường CI và JDK khác nhau có thể có hành vi khác.

### Nếu cần quan sát ReferenceQueue

Có thể xây test có timeout và polling, nhưng kết quả vẫn phụ thuộc collector có thực hiện GC trong thời gian test hay không.

~~~java
ReferenceQueue<Object> queue = new ReferenceQueue<>();
Object value = new Object();

WeakReference<Object> weak = new WeakReference<>(value, queue);
value = null;

// System.gc() chỉ là một gợi ý để runtime thử thu gom.
System.gc();

Reference<?> cleared = queue.poll();
// cleared có thể vẫn null.
~~~

Không dùng test này làm điều kiện đúng/sai của logic nghiệp vụ. Nếu mục tiêu là kiểm tra code xử lý queue, có thể tách phần xử lý event khỏi phần phụ thuộc GC và kiểm tra bằng reference/event được tạo trong test.

### Kiểm tra logic độc lập với GC

Ví dụ, tách việc dọn entry đã stale thành một phương thức nhận dữ liệu đầu vào:

~~~java
void removeStaleEntry(Reference<?> reference) {
    registry.remove(reference);
}
~~~

Test trực tiếp phương thức quản lý registry với reference object hoặc event phù hợp. Việc kiểm tra GC thực tế nên thuộc nhóm test runtime chuyên biệt, có timeout và không giả định một lịch thu gom chính xác.

### Reference.reachabilityFence()

Java cung cấp Reference.reachabilityFence() để bảo đảm một object vẫn strongly reachable tới điểm gọi fence. API này hữu ích trong một số wrapper quản lý native resource, khi JIT có thể xem object không còn cần thiết sớm hơn phạm vi lexical mà lập trình viên nhìn thấy.

~~~java
try {
    useNativeHandle(owner);
} finally {
    Reference.reachabilityFence(owner);
}
~~~

Fence không kích hoạt GC và không chờ GC. Nó bảo đảm owner vẫn reachable ít nhất tới điểm fence trong execution của thread gọi.

## 14. Khi nào nên gọi System.gc()?

Trong code ứng dụng thông thường, rất hiếm khi cần gọi System.gc() như một phần của business logic.

Một số tình huống có thể cân nhắc yêu cầu explicit GC:

- Thử nghiệm có kiểm soát để quan sát hành vi collector.
- Một công cụ quản trị hoặc diagnostic cần yêu cầu runtime thử thu gom trong cửa sổ vận hành.
- Một ứng dụng đặc thù đã đo lường được lợi ích và hiểu rõ tác động của collector/JDK đang dùng.
- Thí nghiệm so sánh cấu hình GC trong môi trường riêng biệt.

Ngay cả trong các tình huống này, hãy xem lời gọi là một yêu cầu có chi phí và không có bảo đảm kết quả.

### Khi không nên gọi

- Sau mỗi request.
- Sau mỗi batch hoặc mỗi vòng lặp.
- Mỗi khi xóa một entry khỏi cache.
- Để chữa OutOfMemoryError bằng cách thử gọi nhiều lần.
- Để ép Cleaner hoặc finalizer chạy trước khi tiếp tục.
- Để đồng bộ dữ liệu giữa thread.
- Để làm RSS giảm trước khi chụp metric.
- Trong health check hoặc endpoint được gọi thường xuyên.

### Trước khi cân nhắc explicit GC

1. Xác định loại memory pressure: Java heap, direct memory, metaspace, thread stack hay native memory.
2. Xác định allocation rate và object sống sót.
3. Kiểm tra collector, JDK và flags.
4. Đọc GC log để biết GC đang chạy vì lý do gì.
5. Dùng heap dump tìm retained object nếu nghi leak.
6. Đo latency và throughput trước/sau trong workload đại diện.
7. Chỉ giữ thay đổi nếu kết quả lặp lại và lợi ích lớn hơn chi phí.

## 15. Chẩn đoán hành vi explicit GC bằng công cụ runtime

### Xác định JVM flags và collector

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Kiểm tra collector, heap sizing và các flag liên quan explicit GC. Cấu hình có thể được truyền qua script khởi động, container image hoặc biến môi trường, nên hãy quan sát tiến trình thực tế.

### Xem heap information

~~~bash
jcmd <pid> GC.heap_info
~~~

Lệnh này cung cấp thông tin heap tại thời điểm quan sát. Cần đối chiếu với GC log và các metric theo thời gian.

### Gửi yêu cầu explicit collection có kiểm soát

~~~bash
jcmd <pid> GC.run
~~~

Lệnh này có thể yêu cầu JVM chạy GC. Chỉ dùng trong môi trường và cửa sổ vận hành đã đánh giá tác động. Không chạy lặp lại để ép số liệu đẹp hơn.

### Class histogram

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histogram giúp tìm class có nhiều instance hoặc shallow bytes lớn. Một histogram đơn lẻ không cho biết object nào còn cần thiết hoặc đường nào đang giữ chúng.

GC.class_histogram có thể có tác động đáng kể vì JVM phải thống kê heap; tùy JDK và tùy chọn, thao tác này có thể gây pause hoặc kích hoạt collection. Hãy kiểm tra mức tác động của lệnh trên JDK đang dùng và tránh chạy lặp lại trong giờ cao điểm.

### Heap dump

~~~bash
jcmd <pid> GC.heap_dump /tmp/application.hprof
~~~

Heap dump có thể hỗ trợ phân tích object graph, retained heap và paths to GC roots. Lệnh có thể gây pause và tạo file lớn; cần cân nhắc tác động và dữ liệu nhạy cảm.

## 16. Đọc GC log và JFR để kiểm chứng thay vì phỏng đoán

### Bật GC logging

Trên các JDK hiện đại hỗ trợ unified logging:

~~~bash
-Xlog:gc*
~~~

Với JDK 8, cú pháp logging GC khác, thường dùng các tùy chọn như PrintGCDetails và Xloggc. Hãy dùng cú pháp tương ứng với JDK đang chạy.

### Điều cần tìm trong GC log

- Loại collection: young, mixed, full hoặc chu kỳ concurrent.
- Trigger/cause của collection, nếu log cung cấp.
- Heap occupancy trước và sau GC.
- Pause duration.
- Concurrent phase duration.
- Có explicit GC event hay không.
- Có dấu hiệu allocation failure hoặc evacuation failure không.
- Heap có tiếp tục tăng sau nhiều chu kỳ không.

Nếu System.gc() được gọi, log có thể cho biết collector đã xử lý yêu cầu như thế nào. Nhưng log không tự chứng minh một object cụ thể đã được thu hồi.

### JFR

Java Flight Recorder có thể ghi sự kiện GC, allocation, heap summary, thread activity và các event runtime khác tùy cấu hình.

~~~bash
jcmd <pid> JFR.start name=gc-study settings=profile duration=60s filename=gc-study.jfr
~~~

Sau khi recording hoàn tất:

~~~bash
jfr summary gc-study.jfr
~~~

Dùng JFR để xem thời điểm GC, allocation pressure, pause và hoạt động thread trong khoảng quan sát. Kết hợp heap dump khi cần xác định object retention.

### So sánh các công cụ

| Công cụ | Câu hỏi chính |
|---|---|
| GC log | GC nào chạy, vì sao, pause bao lâu, heap thay đổi ra sao? |
| JFR | Allocation, GC và thread activity diễn ra thế nào theo thời gian? |
| GC.heap_info | Heap đang có cấu trúc và occupancy ra sao tại thời điểm đo? |
| GC.class_histogram | Class nào có nhiều instance hoặc shallow bytes lớn? |
| Heap dump + MAT | Object nào giữ object nào, path to GC roots là gì? |
| VM.flags / VM.info | JVM đang chạy collector và cấu hình nào? |

## 17. Quy trình điều tra khi heap tăng hoặc System.gc() không giúp

Giả sử ứng dụng gọi System.gc() nhưng heap used vẫn cao. Không nên lập tức tăng số lần gọi. Hãy phân tích theo trình tự.

### Bước 1: xác định loại bộ nhớ

Phân biệt heap với direct memory, metaspace, stack và native allocation. Nếu RSS tăng nhưng heap used ổn định, vấn đề có thể nằm ngoài Java heap.

### Bước 2: xác định object có còn reachable không

Lấy heap dump trong điều kiện phù hợp. Dùng dominator tree và path to GC roots để xác định object graph đang được giữ.

### Bước 3: đọc GC log

Xem GC có chạy không, explicit request có được ghi nhận không, collection type là gì và mức heap sau collection thay đổi thế nào.

### Bước 4: kiểm tra cấu hình

Xác nhận collector, JDK version, heap max/initial, DisableExplicitGC và các flag liên quan explicit collection.

### Bước 5: kiểm tra allocation và retention

Dùng JFR để tìm allocation hot spots. Dùng heap dump để xác định object sống lâu, cache tăng không giới hạn, ThreadLocal hoặc task queue giữ object.

### Bước 6: sửa nguyên nhân

- Giới hạn cache.
- Xóa listener khi component kết thúc.
- Remove ThreadLocal trong finally.
- Giới hạn queue và concurrency.
- Đóng resource tường minh.
- Giảm allocation không cần thiết.
- Điều chỉnh heap sizing hoặc collector nếu có bằng chứng.

### Bước 7: đo lại

So sánh workload tương đương trước và sau. Theo dõi heap used, committed, pause, allocation rate, retained heap, throughput và latency.

## 18. Các tình huống thực tế và cách diễn giải đúng

### Tình huống A: System.gc() chạy nhưng heap used vẫn cao

Có thể phần lớn object vẫn reachable. Hãy xem retained object và paths to GC roots. Collector không thể thu hồi cache hoặc session vẫn được ứng dụng giữ.

### Tình huống B: Heap used giảm nhưng RSS không đổi

JVM có thể giữ heap committed để tái sử dụng. RSS cũng bao gồm native memory, stack, metaspace và code cache. So sánh đúng loại metric.

### Tình huống C: System.gc() làm latency tăng

Explicit request có thể gây Full GC hoặc một chu kỳ collector tốn CPU. Kiểm tra pause time, GC cause và collector flags. Cân nhắc loại bỏ lời gọi trong request path.

### Tình huống D: System.gc() không tạo GC event

Explicit GC có thể bị vô hiệu hóa hoặc bị runtime bỏ qua theo cấu hình. Kiểm tra DisableExplicitGC, JDK và log.

### Tình huống E: Direct buffer tăng nhưng heap object không nhiều

Direct buffer dùng native memory. Wrapper Java có thể nhỏ nhưng buffer backing memory lớn. Theo dõi direct buffer pool/native memory và quản lý lifecycle; không kỳ vọng một lời gọi System.gc() giải quyết ngay.

### Tình huống F: Cleaner action không chạy sau System.gc()

GC request không bảo đảm object đạt phantom reachability và Cleaner action được thực thi trước khi lời gọi trả về. Hãy gọi close() tường minh cho resource cần giải phóng đúng lúc.

## 19. Bài tập tự kiểm tra

### Bài 1: Phân biệt eligible và collected

Một method tạo array lớn, dùng xong rồi gán local reference thành null.

**Câu hỏi:** Object có thể đã đủ điều kiện thu hồi chưa? Có thể kết luận GC đã chạy không? Vì sao?

**Gợi ý:** Tách reachability khỏi thời điểm collector xử lý.

### Bài 2: System.gc() không làm RSS giảm

Sau một lần gọi System.gc(), heap used giảm nhưng RSS gần như không đổi.

**Câu hỏi:** Hãy giải thích vai trò của heap committed, native memory và chính sách trả memory về OS.

**Gợi ý:** Heap used, committed và RSS là ba chỉ số khác nhau.

### Bài 3: Memory leak qua static cache

Một static map giữ hàng triệu object sau khi request kết thúc. System.gc() không làm số instance giảm.

**Câu hỏi:** Hãy mô tả path to GC roots và sửa ownership/lifecycle.

**Gợi ý:** Object vẫn reachable qua static root.

### Bài 4: Explicit GC trong request path

Một service gọi System.gc() sau mỗi 100 request để giảm heap.

**Câu hỏi:** Những rủi ro latency và throughput nào có thể xuất hiện? Bạn sẽ thu thập số liệu gì trước khi quyết định giữ lời gọi?

**Gợi ý:** Kiểm tra GC cause, pause, allocation rate, p99 và retained heap.

### Bài 5: Vô hiệu hóa explicit GC

Một ứng dụng dùng thư viện gọi System.gc() thường xuyên. Runtime được khởi chạy với DisableExplicitGC.

**Câu hỏi:** Automatic GC có còn hoạt động không? Cần xác minh điều gì trong GC log?

**Gợi ý:** Flag này nhắm tới explicit request, không tắt toàn bộ GC.

### Bài 6: Kiểm thử WeakReference

Một test gọi System.gc() rồi assert WeakReference.get() trả null.

**Câu hỏi:** Vì sao test flaky? Hãy tách logic xử lý ReferenceQueue khỏi việc phụ thuộc GC.

**Gợi ý:** Không có bảo đảm về thời điểm collection hoặc enqueue.

### Bài 7: Resource native

Một wrapper Java quản lý native handle và có Cleaner làm cleanup dự phòng. Nhóm phát triển gọi System.gc() trước khi mở handle mới.

**Câu hỏi:** Vì sao đây không phải lifecycle an toàn? Hãy đề xuất cách dùng close(), try-with-resources và Cleaner.

**Gợi ý:** Cleanup phải được gọi tường minh; Cleaner chỉ là safety net.

## 20. Ghi nhớ khi sử dụng và điều tra System.gc()

Khi gặp lời gọi explicit GC, hãy đặt bốn câu hỏi:

1. **Ứng dụng đang yêu cầu điều gì?** System.gc() chỉ là gợi ý cho runtime; không chỉ định object và không bảo đảm thời điểm thu hồi.
2. **Object có thực sự unreachable không?** Nếu còn đường từ GC roots, GC không thể thu hồi object đó.
3. **Bạn đang đo loại memory nào?** Heap used, heap committed, heap max và process RSS có ý nghĩa khác nhau.
4. **Có bằng chứng runtime nào?** Dùng GC log, JFR, heap dump, class histogram và VM flags để giải thích hành vi.

Không dùng System.gc() làm công cụ dọn bộ nhớ định kỳ, cơ chế đóng resource, memory barrier hoặc bản vá cho memory leak. Hãy để collector tự quản lý heap theo chính sách của nó, sửa các đường tham chiếu giữ object ngoài ý muốn, quản lý resource bằng close()/try-with-resources và xác nhận kết quả bằng dữ liệu runtime. Khi explicit GC thật sự cần cho chẩn đoán, hãy xem nó như một thao tác có chi phí, phụ thuộc cấu hình và không có cam kết về kết quả cụ thể.



