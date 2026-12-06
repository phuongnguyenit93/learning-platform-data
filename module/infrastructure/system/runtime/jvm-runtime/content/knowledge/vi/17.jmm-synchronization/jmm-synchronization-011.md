# Giới hạn của sleep(), yield() và log khi kiểm chứng chương trình đồng thời

Khi kiểm tra một chương trình nhiều thread, lập trình viên thường thêm Thread.sleep(), Thread.yield() hoặc các dòng log để làm chậm chương trình và quan sát thứ tự chạy. Cách này có thể giúp tái hiện một số tình huống, nhưng không tạo ra bảo đảm đồng bộ. Một lần chạy cho kết quả đúng sau khi thêm sleep hoặc log không chứng minh chương trình an toàn khi chạy đồng thời.

sleep() và yield() chỉ tác động tới cơ hội được lập lịch của thread. Chúng không tự tạo quan hệ happens-before, không bảo vệ dữ liệu dùng chung và không làm một chuỗi thao tác trở thành atomic. Logging cũng không phải công cụ đồng bộ: nó có thể thay đổi timing, tuần tự hóa một phần output, ghi theo thứ tự khác với kỳ vọng hoặc làm lỗi khó tái hiện hơn.

Bài học thuộc chương **JMM và đồng bộ** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Giải thích chính xác Thread.sleep() và Thread.yield() làm gì và không làm gì.
- Phân biệt scheduling hint với synchronization và memory visibility.
- Nhận diện vì sao thêm sleep hoặc yield có thể che giấu race condition.
- Giải thích observer effect khi thêm logging vào chương trình đồng thời.
- Phân biệt thứ tự log, timestamp và quan hệ happens-before.
- Dùng System.nanoTime() đúng mục đích để đo thời lượng.
- Thay delay tùy ý bằng CountDownLatch, CyclicBarrier, BlockingQueue, Future hoặc join().
- Thiết kế kiểm thử đồng thời có điều kiện bắt đầu/kết thúc rõ ràng.
- Kết hợp stress test, JCStress, thread dump và JFR để tìm lỗi mà không nhầm kết quả quan sát với bảo đảm của JMM.

## 1. Vấn đề: chương trình chạy đúng khi debug nhưng sai khi chạy thật

Một lỗi đồng thời thường khó tái hiện vì kết quả phụ thuộc vào cách các thread xen kẽ. Khi thêm breakpoint, print, sleep hoặc chạy dưới debugger, thời gian thực thi thay đổi. Một interleaving gây lỗi có thể không còn xuất hiện.

Ví dụ:

~~~java
class SharedState {
    int value;
    boolean ready;
}

SharedState state = new SharedState();

// Thread A
state.value = 42;
state.ready = true;

// Thread B
if (state.ready) {
    System.out.println(state.value);
}
~~~

Nếu không có cơ chế đồng bộ phù hợp, chương trình có data race trên cả hai field. Thread B không được JMM bảo đảm sẽ quan sát trạng thái theo thứ tự mà người viết mong đợi.

Một lập trình viên có thể thêm:

~~~java
// Thread B
Thread.sleep(10);

if (state.ready) {
    System.out.println(state.value);
}
~~~

Hoặc thêm log trước khi đọc:

~~~java
System.out.println("checking state");
if (state.ready) {
    System.out.println(state.value);
}
~~~

Hai thay đổi này có thể khiến lỗi ít xuất hiện hơn, nhưng không sửa data race. Timing mới chỉ làm thay đổi xác suất một lịch thực thi cụ thể xảy ra.

**Nguyên tắc:** nếu tính đúng đắn của chương trình phụ thuộc vào một thread đợi đủ lâu để thread khác kịp làm việc, thiết kế đang thiếu một cơ chế phối hợp hoặc đồng bộ rõ ràng.

## 2. Thread.sleep() làm gì?

Thread.sleep(long millis) yêu cầu thread hiện tại tạm dừng trong khoảng thời gian tối thiểu được chỉ định, với độ chính xác thực tế phụ thuộc hệ điều hành, scheduler và runtime.

Ví dụ:

~~~java
try {
    Thread.sleep(100);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Trong thời gian ngủ, thread thường ở trạng thái TIMED_WAITING. Khi hết thời gian, thread trở thành runnable và có thể được scheduler chọn chạy. Hết thời gian sleep không có nghĩa thread lập tức được cấp CPU.

### sleep() không bảo đảm thời gian thức dậy chính xác

Nếu gọi sleep(100), không thể suy ra thread sẽ tiếp tục đúng sau 100 ms. Nó có thể tiếp tục muộn hơn vì:

- CPU đang bận.
- OS scheduler chưa chọn thread đó.
- Thread bị trì hoãn bởi quota CPU của container.
- Máy đang chịu tải hoặc bị pause.
- Runtime hoặc hệ điều hành có độ phân giải timer khác nhau.

Do đó, sleep() phù hợp cho delay hoặc polling có kiểm soát, nhưng không phù hợp để thiết lập thứ tự chính xác giữa các thread.

### sleep() không nhả monitor

Một điểm quan trọng: Thread.sleep() không nhả monitor lock mà thread hiện tại đang giữ.

~~~java
synchronized (lock) {
    updateState();
    Thread.sleep(1_000); // Vẫn giữ lock trong một giây.
}
~~~

Thread khác muốn vào synchronized block dùng cùng lock vẫn phải chờ. Nếu sleep nằm trong critical section, nó có thể kéo dài contention và tăng latency.

Khi cần chờ một điều kiện được thread khác thay đổi, hãy dùng wait/notify, Condition, latch hoặc queue phù hợp; các cơ chế đó có quy tắc đồng bộ riêng.

### sleep() không tạo happens-before

Gọi sleep() không tạo quan hệ happens-before giữa thread đang ngủ và thread khác. Nó không phải memory barrier để bảo đảm thread khác nhìn thấy các lần ghi trước đó.

Ví dụ:

~~~java
// Thread A
sharedValue = 99;

// Thread B
Thread.sleep(100);
System.out.println(sharedValue);
~~~

Nếu không có synchronization khác, việc ngủ 100 ms không bảo đảm Thread B quan sát giá trị 99. JMM không định nghĩa sleep() là cơ chế publish dữ liệu.

### InterruptedException và interrupt status

Nếu thread đang sleep bị interrupt, sleep() ném InterruptedException và xóa interrupt status của thread khi ném exception.

Mẫu xử lý thường dùng khi task cần kết thúc:

~~~java
try {
    Thread.sleep(1_000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Khôi phục interrupt status giúp tầng gọi phía trên vẫn nhận biết yêu cầu hủy. Nếu phương thức có thể truyền InterruptedException lên caller, hãy cân nhắc khai báo throws thay vì bắt rồi bỏ qua.

## 3. Thread.yield() làm gì?

Thread.yield() là lời gợi ý cho scheduler rằng thread hiện tại sẵn sàng nhường cơ hội thực thi cho thread khác. Đây chỉ là hint. JVM và hệ điều hành có thể bỏ qua lời gợi ý này.

~~~java
while (!condition) {
    Thread.yield();
}
~~~

Đoạn code trên không phải cơ chế chờ condition đáng tin cậy. Nó vẫn có thể tiêu tốn CPU, không có bảo đảm thread cần chạy sẽ được chọn, và không tạo memory visibility.

### yield() không bảo đảm thread khác được chạy

Không có bảo đảm rằng:

- Thread khác chắc chắn được chọn ngay sau yield().
- Thread có priority thấp hơn sẽ được chạy.
- Thread hiện tại sẽ không được scheduler chọn lại.
- Một thread đang WAITING hoặc BLOCKED sẽ tự được đánh thức.
- Thứ tự thực thi của các thread sẽ ổn định.

Kết quả phụ thuộc scheduler, số CPU core, tải hệ thống và cách JVM ánh xạ thread.

### yield() không phải synchronization

~~~java
// Thread A
sharedValue = 10;
Thread.yield();

// Thread B
System.out.println(sharedValue);
~~~

yield() không tạo quan hệ happens-before. Nếu sharedValue không được bảo vệ bằng volatile, lock, atomic hoặc một cơ chế publish an toàn, Thread B vẫn không có bảo đảm nhìn thấy giá trị mới.

### Không dùng yield() để sửa race condition

Thêm yield() có thể làm thay đổi interleaving và khiến một race condition xuất hiện thường xuyên hơn hoặc ít thường xuyên hơn. Nhưng nó không sửa nguyên nhân.

Nếu cần chờ một sự kiện, hãy biểu diễn sự kiện bằng một primitive đồng bộ. Nếu cần bảo vệ trạng thái, hãy dùng lock, atomic hoặc immutable publication.

## 4. So sánh sleep(), yield() và các cơ chế phối hợp

| Cơ chế | Mục đích chính | Có bảo đảm phối hợp? | Tạo đồng bộ bộ nhớ? |
|---|---|---|---|
| Thread.sleep() | Tạm dừng thread trong một khoảng thời gian | Không | Không |
| Thread.yield() | Gợi ý nhường cơ hội thực thi | Không | Không |
| Object.wait()/notify() | Chờ và báo hiệu qua monitor | Có, nếu dùng đúng monitor/condition | Có quy tắc monitor synchronization |
| CountDownLatch | Chờ một hoặc nhiều sự kiện hoàn tất | Có | Có |
| CyclicBarrier | Đồng bộ các thread tại một điểm hội tụ | Có | Có |
| BlockingQueue | Trao đổi task/dữ liệu giữa producer và consumer | Có | Có |
| Future.get() | Chờ kết quả task hoàn tất | Có | Có |
| Thread.join() | Chờ thread kết thúc | Có | Có |

Bảng này không có nghĩa mọi primitive đều thay thế được cho nhau. Hãy chọn theo ý nghĩa nghiệp vụ: chờ một task, đồng bộ nhiều worker, trao đổi dữ liệu hay bảo vệ critical section.

## 5. Vì sao log làm thay đổi chương trình đồng thời?

Logging là một thao tác thực thi thật. Nó tiêu tốn CPU, có thể cấp phát object, định dạng chuỗi, lấy lock nội bộ, ghi vào queue hoặc thực hiện I/O. Những công việc đó thay đổi timing của các thread.

Đây là một dạng **observer effect**: công cụ quan sát có thể tác động tới hệ thống mà nó đang quan sát.

### Logging có thể che giấu race condition

Giả sử hai thread cùng cập nhật một cấu trúc dữ liệu không được bảo vệ. Khi thêm log trước và sau mỗi thao tác:

~~~java
System.out.println("before update");
sharedCounter++;
System.out.println("after update");
~~~

Thời gian thực thi thay đổi. Các thread có thể xen kẽ theo một cách khác so với khi không có log. Lỗi có thể biến mất trong môi trường debug rồi xuất hiện lại khi tắt log.

### Logging có thể tạo serialization ngoài dự kiến

Một logging backend có thể dùng lock, queue hoặc appender đồng bộ. Nhiều lời gọi log có thể bị tuần tự hóa tại một điểm chung. Điều đó làm giảm concurrency và thay đổi interleaving.

Không được suy luận rằng dữ liệu nghiệp vụ được bảo vệ chỉ vì log output trông tuần tự. Cơ chế nội bộ của logger không phải hợp đồng đồng bộ cho các field ứng dụng.

### Async logging có thể ghi sau thời điểm lời gọi log

Một async appender có thể đưa event vào queue rồi để thread khác ghi ra file. Khi đó:

- Thứ tự enqueue có thể khác với thứ tự hoàn tất ghi.
- Log có thể còn trong buffer khi process kết thúc.
- Queue có thể đầy hoặc drop event theo cấu hình.
- Thread ghi log có thể có lifecycle riêng.

Đọc thứ tự dòng trong file không phải lúc nào cũng tái dựng được chính xác thứ tự các thao tác nghiệp vụ.

### Log có thể bị xen kẽ hoặc bị mất ngữ cảnh

Nếu nhiều thread cùng ghi thông điệp ngắn, output có thể khó phân biệt thread nào tạo ra dòng nào nếu thiếu thread name, request ID hoặc task ID.

Hãy thêm context nhận diện vào event, nhưng đừng đưa dữ liệu nhạy cảm vào log. Với ứng dụng có request concurrency cao, nên truyền correlation ID theo context phù hợp và quản lý vòng đời của context.

## 6. Thứ tự log không đồng nghĩa với thứ tự happens-before

JMM định nghĩa quan hệ happens-before để xác định những hành động nào được bảo đảm nhìn thấy giữa các thread. Timestamp hoặc vị trí của dòng log không tự tạo ra quan hệ này.

Ví dụ:

~~~java
// Thread A
sharedValue = 7;
log.info("value written");

// Thread B
log.info("reading value");
int observed = sharedValue;
~~~

Nếu không có synchronization giữa hai thread, việc log của A xuất hiện trước log của B không tự động chứng minh B nhìn thấy sharedValue = 7.

Ngay cả khi logging framework tuần tự hóa các lần ghi log, điều đó chỉ nói về cách các event log được xử lý. Nó không nhất thiết thiết lập happens-before cho thao tác dữ liệu ứng dụng, đặc biệt khi hai thread không dùng cùng một lock hay cơ chế publish được quy định.

### Timestamp không phải đồng hồ thứ tự tuyệt đối

Các timestamp thường dùng wall clock. Đồng hồ hệ thống có thể:

- Có độ phân giải hữu hạn.
- Bị điều chỉnh bởi NTP hoặc quản trị hệ thống.
- Có sai lệch khi so sánh giữa các máy.
- Cho cùng một giá trị timestamp cho nhiều event rất gần nhau.

Dòng log có timestamp nhỏ hơn không đủ để kết luận thao tác tương ứng xảy ra trước theo quan hệ bộ nhớ của Java.

### Dùng sequence number khi cần thứ tự quan sát

Có thể gắn sequence number tăng nguyên tử vào event:

~~~java
private static final AtomicLong sequence = new AtomicLong();

static void trace(String message) {
    long id = sequence.incrementAndGet();
    log.info("seq={} thread={} message={}",
            id,
            Thread.currentThread().getName(),
            message);
}
~~~

Sequence number giúp sắp xếp thứ tự cấp số tại một điểm chung. Tuy nhiên, nó cũng làm các thread tranh chấp trên AtomicLong và chỉ mô tả thứ tự lấy số, không tự chứng minh thứ tự hoàn tất hoặc happens-before của dữ liệu khác.

Dùng sequence number như dữ liệu chẩn đoán, không dùng nó thay cho synchronization.

## 7. Đo thời gian bằng System.nanoTime()

Khi cần đo thời lượng, ưu tiên System.nanoTime() thay vì trừ hai giá trị System.currentTimeMillis().

~~~java
long start = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - start;
System.out.println("elapsed ns = " + elapsedNanos);
~~~

nanoTime() cung cấp nguồn thời gian đơn điệu phù hợp đo elapsed time trong cùng JVM. Giá trị trả về không phải timestamp lịch và không có ý nghĩa nếu diễn giải như giờ/ngày.

### Đo duration, không dùng để tạo đồng bộ

Có thể dùng nanoTime() để đo:

- Thời gian một task chạy.
- Thời gian chờ lock.
- Thời gian request.
- Thời gian một vòng benchmark.

Nhưng việc so sánh nanoTime() giữa hai thread không tạo happens-before. Nó chỉ cung cấp số đo thời gian từ một nguồn đồng hồ đơn điệu theo hợp đồng API.

### Cẩn thận với phép đo quá ngắn

Một thao tác rất ngắn có thể chịu ảnh hưởng bởi:

- Timer resolution và chi phí gọi clock.
- JIT compilation và warm-up.
- CPU frequency scaling.
- GC hoặc safepoint.
- Scheduling và context switch.
- Nhiễu từ các process khác.

Với benchmark, hãy dùng JMH và nhiều lần đo thay vì tự tạo một vòng lặp nanoTime đơn giản rồi kết luận.

## 8. Thay sleep tùy ý bằng cơ chế đồng bộ phù hợp

### CountDownLatch: chờ một sự kiện

Nếu thread B chỉ được tiếp tục sau khi thread A hoàn tất khởi tạo, dùng CountDownLatch:

~~~java
CountDownLatch ready = new CountDownLatch(1);

// Thread A
initializeSharedState();
ready.countDown();

// Thread B
ready.await();
useSharedState();
~~~

countDown() làm giảm counter; await() chờ counter về 0. Khi await() trở về sau khi latch mở, các hành động trước countDown() có quan hệ happens-before với các hành động sau await() theo hợp đồng của CountDownLatch.

Không cần đoán thread A mất bao nhiêu mili giây để khởi tạo.

### CyclicBarrier: đồng bộ nhiều worker

Nếu nhiều worker phải hoàn tất một giai đoạn trước khi cùng chuyển sang giai đoạn tiếp theo:

~~~java
CyclicBarrier barrier = new CyclicBarrier(3);

// Trong mỗi worker
loadPartition();
barrier.await();
processCombinedResult();
~~~

Barrier chặn các worker tại điểm hội tụ cho đến khi đủ số bên tham gia. Nó phù hợp với thuật toán chia pha hoặc xử lý song song theo vòng.

### BlockingQueue: trao đổi dữ liệu và chuyển giao công việc

~~~java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(100);

// Producer
queue.put("job-1");

// Consumer
String job = queue.take();
process(job);
~~~

BlockingQueue kết hợp lưu trữ và đồng bộ. put() có thể chờ khi queue đầy; take() có thể chờ khi queue rỗng. Hợp đồng của BlockingQueue cung cấp quan hệ visibility giữa thao tác đưa object vào queue và thao tác lấy object ra.

### Future.get(): chờ kết quả

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = executor.submit(() -> calculate());
    Integer result = future.get();
    consume(result);
} finally {
    executor.shutdown();
}
~~~

get() chờ task hoàn tất và trả kết quả hoặc ném exception tương ứng. Các hành động của computation có quan hệ happens-before với thao tác lấy kết quả qua Future theo hợp đồng của Future.

### Thread.join(): chờ thread kết thúc

~~~java
Thread worker = new Thread(() -> {
    result = compute();
});

worker.start();
worker.join();

use(result);
~~~

Khi join() trở về bình thường sau khi worker kết thúc, các hành động của worker trước khi kết thúc happens-before các hành động tiếp theo của thread gọi join().

## 9. Bảo vệ dữ liệu: synchronized, volatile và atomic

Chờ đúng thời điểm và bảo vệ dữ liệu là hai vấn đề khác nhau. Primitive phối hợp giúp điều khiển khi nào task được tiếp tục; primitive đồng bộ bộ nhớ giúp bảo đảm trạng thái được nhìn thấy và cập nhật đúng.

### synchronized

~~~java
class Counter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
~~~

Các thao tác cùng dùng monitor này được tuần tự hóa. Việc unlock monitor happens-before lần lock tiếp theo trên cùng monitor.

### volatile

~~~java
class Worker {
    private volatile boolean running = true;

    void stop() {
        running = false;
    }

    void runLoop() {
        while (running) {
            doWork();
        }
    }
}
~~~

volatile phù hợp cho trạng thái đơn giản cần visibility và ordering. Nó không làm phép toán compound như count++ trở thành atomic.

### AtomicInteger

~~~java
AtomicInteger count = new AtomicInteger();

count.incrementAndGet();
~~~

AtomicInteger cung cấp thao tác cập nhật nguyên tử trên một giá trị. Nếu cần duy trì invariant giữa nhiều field, dùng lock hoặc thiết kế dữ liệu phù hợp.

### Happens-before quan trọng

| Cơ chế | Quan hệ bảo đảm |
|---|---|
| Unlock monitor rồi lock cùng monitor | Hành động trước unlock happens-before hành động sau lock |
| Ghi volatile rồi đọc cùng field volatile | Ghi volatile happens-before lần đọc tương ứng sau đó |
| Thread.start() | Hành động trước start happens-before hành động trong thread mới |
| Thread kết thúc rồi thread khác join thành công | Hành động trước kết thúc happens-before hành động sau join |
| CountDownLatch | Hành động trước countDown happens-before hành động sau await mở latch |
| BlockingQueue | Hành động trước khi đưa object vào queue happens-before hành động sau khi thread khác lấy/truy cập object đó theo hợp đồng queue |

Thread.sleep(), Thread.yield() và việc ghi log không nằm trong danh sách cơ chế đồng bộ thay thế các quan hệ trên.

## 10. Ví dụ kiểm thử sai: dùng sleep để chờ worker

~~~java
class Result {
    int value;
}

Result result = new Result();

Thread worker = new Thread(() -> {
    result.value = 42;
});

worker.start();

Thread.sleep(100);
System.out.println(result.value);
~~~

Đoạn code có hai vấn đề:

1. 100 ms không bảo đảm worker đã kết thúc.
2. Không có quan hệ đồng bộ publish kết quả giữa worker và main chỉ nhờ sleep.

Một cách sửa đơn giản là join():

~~~java
Result result = new Result();

Thread worker = new Thread(() -> {
    result.value = 42;
});

worker.start();
worker.join();

System.out.println(result.value);
~~~

join() vừa chờ worker kết thúc vừa cung cấp quan hệ happens-before cần thiết để main quan sát kết quả.

Nếu cần chờ nhiều task hoặc chờ một điều kiện cụ thể, hãy chọn latch, Future, queue hoặc primitive tương ứng.

## 11. Ví dụ kiểm thử sai: dùng yield để chờ cờ

~~~java
volatile boolean done = false;

// Thread A
doWork();
done = true;

// Thread B
while (!done) {
    Thread.yield();
}
continueWork();
~~~

Trong ví dụ này, volatile mới là cơ chế visibility cho done. yield() chỉ là hint scheduling. Nếu bỏ volatile, yield() không sửa được visibility bug.

Dù volatile làm cờ hoạt động đúng, vòng lặp vẫn có thể tiêu tốn CPU khi chờ lâu. Nếu thread cần chờ một sự kiện, CountDownLatch hoặc BlockingQueue có thể phù hợp hơn.

~~~java
CountDownLatch done = new CountDownLatch(1);

// Thread A
doWork();
done.countDown();

// Thread B
done.await();
continueWork();
~~~

Latch diễn đạt trực tiếp ý nghĩa chờ công việc hoàn tất, tránh polling liên tục.

## 12. Logging có ích khi nào và nên ghi gì?

Logging vẫn rất hữu ích để điều tra hệ thống đồng thời, miễn là hiểu giới hạn của nó.

Nên ghi các thông tin giúp nối các event với nhau:

- Timestamp để tham khảo thời gian.
- Thread name và thread ID.
- Request ID, correlation ID hoặc task ID.
- Operation/phase name.
- Sequence number nếu cần thứ tự quan sát.
- Kết quả, trạng thái và thời lượng.
- Lock/resource name nếu phù hợp.

Ví dụ:

~~~java
long start = System.nanoTime();

log.debug("task-start taskId={} thread={}",
        taskId,
        Thread.currentThread().getName());

process(task);

long elapsed = System.nanoTime() - start;

log.debug("task-end taskId={} thread={} elapsedNanos={}",
        taskId,
        Thread.currentThread().getName(),
        elapsed);
~~~

Mẫu này hữu ích cho quan sát task, nhưng không thay thế synchronization. Nếu cần chứng minh dữ liệu được publish an toàn, hãy xem cơ chế JMM đang bảo vệ dữ liệu.

### Tránh log quá nhiều trong critical section

~~~java
synchronized (lock) {
    log.info("starting update");
    updateSharedState();
    log.info("finished update");
}
~~~

Logging trong synchronized block kéo dài thời gian giữ lock và có thể gây contention. Nếu không cần bảo vệ cả thao tác log, hãy giữ critical section ngắn và ghi event sau khi thoát lock.

Tuy nhiên, nếu log cần phản ánh một trạng thái nhất quán, hãy chụp dữ liệu cần ghi trong vùng được bảo vệ rồi ghi ra ngoài với snapshot đó.

### Cẩn thận với asynchronous logging

Async logging giảm thời gian thread ứng dụng chờ I/O trong một số trường hợp, nhưng tạo thêm queue và thread ghi log. Cần cấu hình:

- Queue capacity.
- Chính sách khi queue đầy.
- Flush khi shutdown.
- Xử lý lỗi appender.
- Thread lifecycle.
- Có drop event hay không.

Không coi việc log đã trả về là bằng chứng dữ liệu đã được ghi bền vững xuống storage.

## 13. Thiết kế kiểm thử đồng thời đáng tin cậy

Một kiểm thử tốt cần mô tả rõ điều kiện bắt đầu, phối hợp, kết thúc và kết quả mong đợi.

### Bước 1: xác định invariant

Ví dụ, với counter được tăng bởi N task, invariant là kết quả cuối bằng tổng số lần tăng đã hoàn tất.

~~~java
AtomicInteger counter = new AtomicInteger();

Runnable task = () -> counter.incrementAndGet();
~~~

Nếu thử nghiệm dùng plain int, hãy xác định trước liệu mục tiêu là kiểm tra race condition hay kiểm tra một giải pháp đồng bộ.

### Bước 2: kiểm soát bắt đầu

CountDownLatch có thể giúp nhiều worker bắt đầu gần cùng thời điểm:

~~~java
int workers = 8;

CountDownLatch ready = new CountDownLatch(workers);
CountDownLatch start = new CountDownLatch(1);
CountDownLatch done = new CountDownLatch(workers);

for (int i = 0; i < workers; i++) {
    executor.submit(() -> {
        ready.countDown();

        try {
            start.await();
            performConcurrentWork();
        } finally {
            done.countDown();
        }
    });
}

ready.await();
start.countDown();
done.await();
~~~

ready chờ tất cả worker sẵn sàng; start mở cổng bắt đầu; done chờ tất cả hoàn tất. Đây là phối hợp rõ ràng hơn sleep(100).

### Bước 3: kiểm tra kết quả sau khi task hoàn tất

Dùng Future.get(), join() hoặc latch để xác nhận worker đã xong trước khi đọc kết quả. Nếu cần quan sát exception của worker, giữ Future và gọi get() để exception được truyền về test thread.

### Bước 4: lặp lại và tạo áp lực

Một test chạy đúng một lần không chứng minh chương trình luôn đúng. Có thể lặp lại với nhiều input, số worker và lịch thực thi khác nhau. Tuy nhiên, stress test cũng không thay thế phân tích JMM hoặc test chuyên biệt cho interleaving.

### Bước 5: tránh tạo test phụ thuộc thời gian máy

Không viết test kiểu:

~~~java
Thread.sleep(500);
assertTrue(workerFinished);
~~~

Thời gian 500 ms có thể đủ trên máy developer nhưng không đủ trong CI đang tải cao. Dùng await(timeout), Future.get(timeout) hoặc một điều kiện đồng bộ; nếu timeout, báo lỗi rõ ràng và thu thập thread dump khi cần.

## 14. Công cụ kiểm chứng: JUnit, JCStress, JMH, JFR

Mỗi công cụ trả lời một loại câu hỏi khác nhau.

| Công cụ | Mục đích | Không nên dùng để |
|---|---|---|
| JUnit/TestNG | Kiểm tra kết quả và hành vi ứng dụng | Chứng minh mọi interleaving đều an toàn chỉ bằng một lần chạy |
| JCStress | Khảo sát các kết quả có thể xảy ra của các phép thử đồng thời/JMM | Benchmark throughput tổng thể |
| JMH | Đo hiệu năng với warm-up/fork/measurement có kiểm soát | Chứng minh correctness của synchronization |
| JFR | Quan sát runtime, contention, thread activity và allocation | Thay thế đặc tả JMM hoặc đồng bộ trong code |
| Thread dump | Ảnh chụp stack/state/lock tại một thời điểm | Chứng minh một race condition không thể xảy ra |

### JCStress

JCStress là công cụ của OpenJDK để kiểm tra các tình huống concurrency và Java Memory Model. Nó chạy các actor theo nhiều interleaving và phân loại kết quả quan sát được.

Ví dụ một litmus test khái niệm:

~~~java
// Shared state
int x = 0;
int y = 0;

// Actor 1
x = 1;
int r1 = y;

// Actor 2
y = 1;
int r2 = x;
~~~

Nếu không có synchronization, kết quả r1 = 0 và r2 = 0 có thể là một outcome hợp lệ theo JMM. Một stress test lặp lại bằng tay có thể không bao giờ thấy outcome này trên máy hiện tại; điều đó không chứng minh nó bất khả thi.

JCStress giúp kiểm tra các outcome được phép hoặc cấm theo thiết kế test. Khi cần đánh giá code concurrency nhạy cảm, hãy dùng test harness phù hợp thay vì dựa vào sleep và print.

### JFR và thread dump

Thread dump:

~~~bash
jcmd <pid> Thread.print
~~~

JFR:

~~~bash
jcmd <pid> JFR.start name=concurrency-check settings=profile duration=60s filename=concurrency-check.jfr
~~~

Thread dump giúp xem thread đang RUNNABLE, BLOCKED, WAITING hay TIMED_WAITING và stack đang ở đâu. JFR giúp phân tích contention, park, CPU, allocation và các event runtime theo thời gian tùy cấu hình JDK.

Các công cụ này cho biết điều gì đã xảy ra trong khoảng quan sát; chúng không tự chứng minh chương trình không có data race.

## 15. Chẩn đoán khi lỗi chỉ xuất hiện lúc tắt log

Nếu lỗi biến mất khi bật debug log nhưng xuất hiện khi giảm log level, hãy điều tra theo trình tự:

1. Xác định field/object dùng chung mà các thread cùng đọc hoặc ghi.
2. Liệt kê các thao tác đọc/ghi và primitive đồng bộ hiện có.
3. Vẽ quan hệ happens-before giữa producer và consumer.
4. Kiểm tra có dùng sleep/yield như một điều kiện timing không.
5. Kiểm tra logging backend có lock hoặc async queue làm thay đổi interleaving không.
6. Chạy test đồng thời với latch/barrier để điều khiển điểm bắt đầu.
7. Dùng JCStress cho các pattern JMM nhỏ, dễ cô lập.
8. Dùng JFR/thread dump để xác định contention, blocking và thread behavior.
9. Sửa nguyên nhân bằng lock, volatile, atomic hoặc safe publication phù hợp.
10. Chạy lại test với log bật/tắt và workload đại diện.

Không nên giữ debug log như một bản vá cho lỗi đồng thời. Logging có thể làm lỗi ít xuất hiện, nhưng không bảo đảm dữ liệu đúng.

## 16. Các sai lầm thường gặp

| Sai lầm | Vì sao không đúng | Cách làm phù hợp |
|---|---|---|
| Sleep đủ lâu để thread khác chạy xong | Không có bảo đảm thời gian và không tạo happens-before | join, Future, latch hoặc queue |
| Yield để nhường CPU cho worker cần chạy | Scheduler có thể bỏ qua hint | Dùng cơ chế phối hợp rõ ràng |
| Sleep để flush dữ liệu giữa hai thread | Sleep không phải memory barrier | volatile, lock hoặc safe publication |
| Thêm println để race condition biến mất | Logging thay đổi timing và có thể serialize một phần hoạt động | Phân tích data race và JMM |
| Dựa vào thứ tự log để kết luận thứ tự ghi bộ nhớ | Log order không tự tạo happens-before | Dùng quan hệ đồng bộ có hợp đồng |
| Dùng timestamp để chứng minh thread A chạy trước B | Clock resolution/adjustment và concurrency làm kết luận không đủ cơ sở | Dùng synchronization hoặc event sequence cho mục đích quan sát |
| Dùng currentTimeMillis để đo duration ngắn | Wall clock có thể bị điều chỉnh | Dùng nanoTime |
| Test một lần không thấy lỗi nên kết luận an toàn | Một interleaving không đại diện mọi interleaving | Stress test, JCStress và phân tích JMM |
| Dùng JMH để chứng minh không có race | JMH đo hiệu năng, không phải công cụ kiểm chứng correctness | Dùng JCStress và test đồng bộ |
| Log trong critical section | Tăng thời gian giữ lock và contention | Chụp snapshot rồi log ngoài critical section |

## 17. Bài tập tự kiểm tra

### Bài 1: Sleep có bảo đảm visibility không?

Thread A ghi value = 42. Thread B gọi sleep(100) rồi đọc value.

**Câu hỏi:** Vì sao sleep không bảo đảm B nhìn thấy 42? Hãy sửa bằng volatile hoặc CountDownLatch và giải thích quan hệ happens-before.

**Gợi ý:** Phân biệt scheduling với memory visibility.

### Bài 2: Yield có bảo đảm thread khác được chạy không?

Một thread gọi yield() trong vòng lặp chờ cờ done.

**Câu hỏi:** Scheduler có bắt buộc chạy thread đặt cờ không? Vì sao yield không thay thế BlockingQueue hoặc latch?

**Gợi ý:** yield chỉ là hint; nó không đánh thức một thread đang chờ và không publish dữ liệu.

### Bài 3: Log làm lỗi biến mất

Một race condition xuất hiện khi giảm log level, nhưng biến mất khi bật log DEBUG.

**Câu hỏi:** Logging có thể thay đổi interleaving bằng những cách nào? Hãy liệt kê cách kiểm tra mà không phụ thuộc log.

**Gợi ý:** Xem logger lock, queue, I/O và JMM của dữ liệu nghiệp vụ.

### Bài 4: Thứ tự timestamp

Log của Thread A có timestamp nhỏ hơn log Thread B. Bạn kết luận A đã ghi dữ liệu trước B.

**Câu hỏi:** Kết luận này có hợp lệ không? Hãy phân biệt timestamp, sequence number và happens-before.

**Gợi ý:** Thứ tự ghi event không tự tạo quan hệ đồng bộ bộ nhớ.

### Bài 5: Thay sleep bằng latch

Một test khởi chạy ba worker, sleep 200 ms rồi đọc kết quả.

**Câu hỏi:** Hãy viết lại bằng CountDownLatch để bảo đảm test chỉ đọc kết quả sau khi cả ba worker hoàn tất.

**Gợi ý:** Một latch đếm số worker hoàn tất; dùng await(timeout) để tránh test treo vô hạn.

### Bài 6: Chọn công cụ kiểm chứng

Một nhóm muốn biết một pattern volatile/plain field có thể tạo ra outcome bất ngờ hay không, đồng thời muốn đo chi phí của giải pháp lock.

**Câu hỏi:** Nên dùng JCStress và JMH ở bước nào? Vì sao hai công cụ không thay thế nhau?

**Gợi ý:** JCStress khảo sát correctness/outcome; JMH đo performance.

### Bài 7: Điều tra lỗi chỉ xuất hiện trong production

Một request đôi khi đọc được trạng thái cũ. Thread dump không cho thấy deadlock và log thường ghi đúng thứ tự mong đợi.

**Câu hỏi:** Hãy lập quy trình kiểm tra data race, publication, JFR, thread dump và test có điều khiển interleaving.

**Gợi ý:** Không dùng thứ tự log làm bằng chứng visibility.

## 18. Ghi nhớ khi kiểm chứng chương trình đồng thời

Khi một lỗi concurrency xuất hiện hoặc biến mất sau khi thêm delay/log, hãy tách ba câu hỏi:

1. **Scheduling:** thread nào có cơ hội chạy và khi nào? sleep/yield chỉ tác động ở mức gợi ý hoặc tạm dừng.
2. **Memory semantics:** thao tác nào happens-before thao tác nào? Chỉ các cơ chế đồng bộ được JMM/API quy định mới tạo bảo đảm cần thiết.
3. **Observation:** log, timestamp và profiler đang thay đổi timing hoặc thứ tự ghi nhận ra sao? Chúng giúp chẩn đoán nhưng không chứng minh correctness.

Dùng sleep() cho delay có chủ đích, yield() chỉ khi chấp nhận một scheduling hint không có bảo đảm, và logging để ghi nhận event có context. Khi cần phối hợp thread, dùng latch, barrier, queue, Future hoặc join(); khi cần bảo vệ dữ liệu, dùng synchronized, volatile, atomic hoặc safe publication phù hợp. Kết hợp test có điều khiển, JCStress, JFR và thread dump để tìm lỗi, rồi xác nhận tính đúng đắn bằng lập luận theo Java Memory Model thay vì dựa vào một lần chạy có vẻ thành công.

