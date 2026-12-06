# Lời gọi native, tác vụ CPU dài và các giới hạn cần đo

## 1. Virtual thread phù hợp với loại công việc nào?

Virtual thread được thiết kế để hỗ trợ số lượng lớn tác vụ đồng thời, đặc biệt là các tác vụ phần lớn thời gian chờ I/O hoặc chờ một thao tác có thể park thread. Khi virtual thread thực hiện một thao tác blocking mà JDK có thể quản lý, JVM có thể unmount virtual thread khỏi carrier platform thread. Carrier sau đó được dùng để chạy một virtual thread khác.

Mô hình này giúp ứng dụng viết code tuần tự, dễ đọc mà vẫn phục vụ được nhiều tác vụ đồng thời. Tuy nhiên, virtual thread không làm CPU nhanh hơn và không loại bỏ mọi giới hạn của hệ điều hành hoặc native code.

Chủ đề này tập trung vào ba tình huống cần đánh giá riêng:

- Lời gọi JNI hoặc Foreign Function & Memory (FFM) đi vào native code.
- Tác vụ tính toán CPU kéo dài trên virtual thread.
- Các giới hạn về carrier, CPU quota, native thread, bộ nhớ, thời gian chờ và khả năng quan sát.

Khi thiết kế, hãy xem virtual thread là cách biểu diễn một tác vụ đồng thời. Việc tác vụ đó có thể nhường carrier hay không còn phụ thuộc vào loại hoạt động mà nó thực hiện.

## 2. Virtual thread, carrier và native thread

Virtual thread là đối tượng `Thread` do JVM quản lý. Nó không sở hữu một OS thread riêng trong suốt vòng đời. Khi được scheduler chạy, virtual thread được **mount** lên một platform thread gọi là carrier. Khi virtual thread thực hiện thao tác có thể unmount, JVM lưu trạng thái cần thiết và giải phóng carrier để chạy tác vụ khác.

```mermaid
flowchart TD
    A[Virtual thread A] --> S[Virtual thread scheduler]
    B[Virtual thread B] --> S
    C[Virtual thread C] --> S
    S --> P1[Carrier platform thread 1]
    S --> P2[Carrier platform thread 2]
    P1 --> O1[OS thread 1]
    P2 --> O2[OS thread 2]
    P1 -. mount/unmount .-> A
    P1 -. mount/unmount .-> C
    P2 -. mount/unmount .-> B
```

Một carrier có thể lần lượt chạy nhiều virtual thread. Khi virtual thread bị park và unmount thành công, carrier được trả về scheduler. Khi virtual thread bị **pin**, nó vẫn gắn với carrier; carrier không thể chạy virtual thread khác cho đến khi vùng pin kết thúc.

Các thuật ngữ cần phân biệt:

| Thành phần | Vai trò |
|---|---|
| Virtual thread | Đại diện cho một tác vụ Java; được JVM lập lịch |
| Carrier thread | Platform thread chạy virtual thread tại một thời điểm |
| OS/native thread | Thread mà hệ điều hành lập lịch; platform thread ánh xạ với OS thread |
| Native function | Hàm chạy trong thư viện native, thường qua JNI hoặc FFM |

## 3. Vì sao lời gọi native có thể pin virtual thread?

Khi virtual thread đi vào một native method qua JNI hoặc thực hiện foreign function downcall qua FFM, JVM thường phải giữ virtual thread trên carrier trong suốt lời gọi native. Native code có thể truy cập trạng thái thread và tài nguyên của OS thread hiện tại theo cách JVM không thể tùy ý chuyển sang carrier khác.

Ví dụ:

```java
final class NativeCodec {
    static {
        System.loadLibrary("nativecodec");
    }

    // Hàm được triển khai trong thư viện native.
    static native byte[] compress(byte[] input);
}

byte[] result = NativeCodec.compress(payload);
```

Nếu đoạn code được gọi từ virtual thread, virtual thread có thể bị pin trong khi native method chạy. Nếu native function mất thời gian dài, carrier bị chiếm trong toàn bộ khoảng thời gian đó.

### 3.1. Native call nhanh và native call kéo dài

Không phải native call nào cũng gây vấn đề. Một native function ngắn, có thời gian thực thi nhỏ và không block lâu có thể chỉ giữ carrier trong thời gian ngắn.

Rủi ro tăng lên khi native function:

- Chờ socket, file, thiết bị hoặc lock ở native layer.
- Chờ một thư viện bên thứ ba hoàn tất công việc.
- Thực hiện tính toán CPU dài trong native code.
- Chờ callback hoặc tài nguyên mà thread khác trong cùng tiến trình đang giữ.
- Có thời gian chạy biến động lớn và không có timeout.

Một native call đang block có thể giữ carrier ngay cả khi virtual thread không tiêu thụ CPU. Vì vậy, CPU utilization thấp không loại trừ tình trạng carrier bị pin và throughput giảm.

### 3.2. JNI và FFM đều cần được xem xét

JNI native method và FFM downcall đều có thể đưa execution vào native code. Khi đo hệ thống, cần liệt kê cả hai loại đường gọi cùng các thư viện native gián tiếp mà framework sử dụng.

Một API Java trông như lời gọi bình thường có thể đi vào native layer bên dưới, ví dụ driver, compression library, cryptography provider hoặc client library có native acceleration. Hãy kiểm tra implementation và profiler thay vì chỉ tìm từ khóa `native` trong source code.

## 4. Pinning do `synchronized` phụ thuộc phiên bản JDK

Ở các JDK 21 đến 23, virtual thread có thể bị pin khi thực hiện blocking operation trong một vùng `synchronized` đang giữ monitor. Khi đó, virtual thread không unmount được khỏi carrier trong lúc chờ.

Từ JDK 24, JEP 491 thay đổi cách JVM thực hiện monitor synchronization để virtual thread có thể unmount khi block trong `synchronized` ở các trường hợp trước đây gây pinning. Tuy nhiên, native method và foreign function call vẫn là trường hợp cần chú ý vì virtual thread phải giữ carrier khi chạy native code.

Do đó, khi đọc tài liệu hoặc log về pinning, luôn ghi nhận phiên bản JDK. Một kết luận đúng với JDK 21 có thể không còn đúng với JDK 24 trở lên.

Không nên bỏ `synchronized` hàng loạt chỉ vì ứng dụng dùng virtual thread. Trước tiên hãy xác định JDK đang chạy, thời gian giữ lock, contention và loại blocking operation.

## 5. Tác vụ CPU dài không tự nhường carrier

Virtual thread scheduler chủ yếu giúp quản lý các tác vụ đồng thời có thể block. Nó không tạo thêm năng lực tính toán CPU.

Ví dụ:

```java
void calculateLargeResult() {
    long result = 0;
    for (long i = 0; i < 5_000_000_000L; i++) {
        result += expensiveFunction(i);
    }
    consume(result);
}
```

Nếu nhiều virtual thread chạy các vòng tính toán CPU dài, mỗi virtual thread tiếp tục chiếm carrier trong lúc chạy. Scheduler không tự động biến một tác vụ CPU-bound dài thành nhiều đoạn nhỏ hoặc bảo đảm time-slicing công bằng giữa các virtual thread.

Hệ quả có thể thấy:

- Carrier pool bị chiếm bởi các tác vụ tính toán dài.
- Virtual thread khác phải chờ được mount dù chúng chỉ cần xử lý I/O ngắn.
- Request latency và tail latency tăng.
- CPU đạt giới hạn quota hoặc số logical CPU khả dụng.
- Tạo thêm virtual thread không làm tăng throughput CPU-bound.

Nếu tác vụ CPU ngắn, xen kẽ với I/O và số lượng đồng thời phù hợp, có thể thực thi trực tiếp trên virtual thread. Với tác vụ CPU nặng hoặc kéo dài, nên tách sang executor platform thread có concurrency được giới hạn.

## 6. Tách tác vụ CPU-bound sang pool có giới hạn

Một pool CPU-bound thường có số worker gần với số CPU khả dụng của workload. Kích thước thực tế phải được benchmark trong container và tính đến các process/thread khác.

Ví dụ dùng `ThreadPoolExecutor` với queue có giới hạn:

```java
int workers = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        Thread.ofPlatform().name("cpu-worker-", 0).factory(),
        new ThreadPoolExecutor.AbortPolicy());
```

Virtual thread có thể submit công việc rồi chờ kết quả:

```java
Future<Result> future = cpuPool.submit(() -> calculate(input));
Result result = future.get();
```

Trong lúc `future.get()` chờ, virtual thread có thể park và nhường carrier. Tác vụ tính toán chạy trên platform worker riêng.

### 6.1. Vì sao queue phải có giới hạn?

Nếu dùng một queue không giới hạn, hệ thống có thể tích lũy quá nhiều tác vụ CPU chờ xử lý. Mỗi task có thể giữ payload và object graph, làm tăng heap và latency.

Với bounded queue và rejection policy rõ ràng, ứng dụng có thể:

- Từ chối sớm khi hệ thống quá tải.
- Trả lỗi hoặc status retry phù hợp cho caller.
- Áp dụng backpressure ở tầng API.
- Theo dõi queue depth và thời gian chờ.

Không nên dùng `CallerRunsPolicy` một cách vô thức khi submit từ virtual thread: task có thể chạy ngay trên virtual thread của caller, làm mất tác dụng cô lập CPU pool và chiếm carrier.

### 6.2. Không tạo một platform thread cho mọi tác vụ CPU

Mục tiêu của pool là giới hạn số tác vụ CPU chạy đồng thời. Tạo platform thread không giới hạn cho từng tác vụ có thể làm tăng native stack, context switching và áp lực scheduler.

Đóng executor đúng lifecycle của ứng dụng bằng `shutdown()`/`close()` phù hợp với JDK và framework. Khi shutdown, xử lý task đang chạy, task trong queue và timeout một cách rõ ràng.

## 7. Cô lập native call có thể block

Nếu native API có thể block lâu và không thể thay đổi implementation, một cách thiết kế là chạy lời gọi đó trên pool platform thread chuyên dụng. Virtual thread gọi pool và chờ `Future`; thời gian chờ ở Java side có thể park virtual thread, còn native call chiếm một worker platform thread riêng.

Ví dụ minh họa:

```java
int nativeWorkers = 8;

ThreadPoolExecutor nativePool = new ThreadPoolExecutor(
        nativeWorkers,
        nativeWorkers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        Thread.ofPlatform().name("native-worker-", 0).factory(),
        new ThreadPoolExecutor.AbortPolicy());

Result invokeNativeWithIsolation(Input input)
        throws InterruptedException, ExecutionException {
    Future<Result> future = nativePool.submit(
            () -> NativeLibrary.call(input));
    return future.get();
}
```

Trong thiết kế này:

- Virtual thread không trực tiếp ở trong native method.
- Native call chạy trên platform worker.
- Số native call đồng thời bị giới hạn bởi pool size.
- Queue có giới hạn để tránh backlog không kiểm soát.

Đây là một ví dụ cấu trúc; code production cần xử lý timeout, cancellation, exception mapping, shutdown và ownership của input/output.

### 7.1. Cancellation và timeout không tự dừng native code

`Future.cancel(true)` hoặc interrupt không bảo đảm một native function đang chạy sẽ dừng. Native API phải có cơ chế timeout/cancel riêng hoặc được thiết kế để kiểm tra trạng thái hủy.

Nếu native call có thể treo vô hạn, pool có thể bị chiếm hết worker. Khi đó queue tiếp tục đầy và hệ thống không thể nhận thêm công việc. Cần:

- Dùng timeout ở chính native/client API nếu có.
- Đặt giới hạn concurrency.
- Theo dõi thời gian native call và số call đang chạy.
- Có chính sách cách ly hoặc restart worker/process nếu thư viện không thể hủy an toàn.
- Không tạo thêm worker vô hạn để che giấu native call bị treo.

### 7.2. Dùng semaphore để giới hạn native concurrency

Một semaphore có thể giới hạn số native call đồng thời:

```java
Semaphore nativePermits = new Semaphore(8);

Result callNative(Input input) throws InterruptedException {
    nativePermits.acquire();
    try {
        return NativeLibrary.call(input);
    } finally {
        nativePermits.release();
    }
}
```

`Semaphore.acquire()` có thể park virtual thread khi không còn permit, giúp giới hạn concurrency ở tầng Java. Tuy nhiên, khi đã đi vào `NativeLibrary.call`, virtual thread vẫn có thể pin carrier. Semaphore giới hạn số call đồng thời nhưng không tự làm native call trở nên unmountable.

Nếu native call có thể block lâu, kết hợp semaphore với pool platform thread chuyên dụng hoặc giới hạn concurrency ở native client. Chọn một cơ chế điều phối nhất quán để tránh giữ permit trong khi task chưa thực sự bắt đầu.

## 8. Native call, lock và deadlock

Native code có thể lấy lock riêng, gọi callback ngược vào Java hoặc chờ một thread khác. Nếu virtual thread đang pin carrier trong lúc native call chờ một điều kiện phụ thuộc vào công việc trên cùng carrier pool, hệ thống có thể mất tiến triển.

Ví dụ tình huống rủi ro:

1. Virtual thread A gọi native function và giữ carrier.
2. Native function chờ callback hoặc kết quả từ tác vụ Java B.
3. Tác vụ B đang chờ được scheduler mount nhưng carrier đều bị các native call khác chiếm.
4. Không còn carrier rảnh để chạy B, nên A tiếp tục chờ.

Đây là dạng starvation/deadlock do thiết kế phụ thuộc tài nguyên. Cần kiểm tra lock graph, thread dump, JFR pinning event và stack native.

Không gọi callback Java tùy tiện từ native thread mà chưa tuân thủ quy tắc JNI/FFM về thread attachment, lifetime và đồng bộ. Nếu callback chạy trên thread khác, cần quản lý context và exception propagation rõ ràng.

## 9. Giới hạn của virtual thread scheduler

Virtual thread scheduler trong HotSpot dựa trên `ForkJoinPool` và sử dụng carrier platform threads để chạy virtual thread. Một số thuộc tính cấu hình thường gặp:

| System property | Ý nghĩa |
|---|---|
| `jdk.virtualThreadScheduler.parallelism` | Mức parallelism mục tiêu của scheduler; mặc định thường dựa trên số processor JVM nhận diện |
| `jdk.virtualThreadScheduler.maxPoolSize` | Giới hạn số carrier thread mà scheduler có thể tạo trong các trường hợp cần bù đắp |

Giá trị mặc định và hành vi chi tiết phụ thuộc JDK. Hãy kiểm tra tài liệu của phiên bản đang chạy trước khi thay đổi.

### 9.1. Tăng parallelism không giải quyết CPU saturation

Tăng `jdk.virtualThreadScheduler.parallelism` có thể làm tăng số carrier chạy đồng thời. Nhưng nếu workload CPU-bound đã dùng hết CPU quota, thêm carrier có thể làm tăng context switching và tranh chấp CPU mà không cải thiện throughput.

Đối với native call pin carrier, không nên giả định scheduler sẽ tự bù đủ carrier để giải quyết mọi trường hợp. Việc mở rộng pool có giới hạn và không thay thế timeout, native isolation hoặc sửa API blocking.

### 9.2. Carrier count không phải virtual thread count

Ứng dụng có thể có hàng chục nghìn virtual thread nhưng chỉ cần một số lượng carrier nhỏ hơn nhiều. Số virtual thread lớn không có nghĩa OS phải tạo số native thread tương ứng.

Ngược lại, nếu nhiều virtual thread cùng pin carrier, số carrier khả dụng cho tác vụ khác giảm. Vì vậy, theo dõi cả số virtual thread, carrier/platform thread và thời gian pinning.

## 10. Những giới hạn khác cần tính đến

Virtual thread giảm chi phí tạo thread so với platform thread trong nhiều workload, nhưng không làm mọi tài nguyên trở nên vô hạn.

| Giới hạn | Tác động | Metric cần theo dõi |
|---|---|---|
| CPU capacity/quota | CPU-bound task tranh chấp và latency tăng | Process CPU, CPU throttling, run queue, task duration |
| Carrier bị pin | Virtual thread khác chậm được mount | Pinning duration/count, carrier utilization, request latency |
| Native thread limit | Không thể tạo thêm carrier hoặc worker platform | OS thread count, PID limit, native thread creation errors |
| Native library concurrency | Thư viện không an toàn khi gọi song song hoặc có giới hạn nội bộ | In-flight calls, lock wait, native call duration |
| Queue/backlog | Task chờ tăng, payload bị giữ lâu | Queue depth, task age, rejection rate |
| Heap/ThreadLocal | Nhiều virtual thread giữ context và object graph | Heap live set, retained size, ThreadLocal usage |
| I/O connection pool | Nhiều virtual thread chờ cùng một pool nhỏ | Active/idle/pending connection, acquisition latency |
| Cancellation | Task/native call không dừng sau timeout | Cancel latency, task còn chạy sau deadline |

Một virtual thread thường nhẹ hơn platform thread nhưng vẫn là object Java và có stack state, context, ThreadLocal values cùng các object mà nó tham chiếu. Tạo hàng triệu virtual thread cùng lúc có thể làm heap tăng đáng kể.

## 11. Đo pinning bằng Java Flight Recorder

JFR cung cấp event `jdk.VirtualThreadPinned` trên các JDK có hỗ trợ. Event này giúp nhận biết những khoảng virtual thread bị pin trong thời gian đáng kể, kèm thông tin thời lượng và stack theo cấu hình event.

Bắt recording:

```bash
jcmd 18420 JFR.start name=virtual-thread-profile settings=profile duration=120s filename=/tmp/virtual-thread-profile.jfr
```

Phân tích event:

```bash
jfr summary /tmp/virtual-thread-profile.jfr
jfr print --events jdk.VirtualThreadPinned /tmp/virtual-thread-profile.jfr
```

Tên event, threshold mặc định, field và availability phụ thuộc JDK/settings. Nếu không thấy event, kiểm tra event có được bật, threshold, recording window và phiên bản JDK.

### 11.1. Event pinning không phải bộ đếm mọi native call

JFR pinning event giúp phát hiện các khoảng pin đáng chú ý theo điều kiện ghi. Nó không nhất thiết ghi mọi lần vào/ra native method, đặc biệt nếu lời gọi ngắn hoặc không thỏa threshold.

Nếu native function dùng CPU liên tục nhưng không block, cần kết hợp execution samples và OS per-thread CPU. Nếu native function block, cần quan sát duration, số call đồng thời, carrier occupancy và latency.

## 12. Dùng `jdk.tracePinnedThreads` khi phù hợp

Một số JDK hỗ trợ system property:

```bash
-Djdk.tracePinnedThreads=full
```

Property này có thể yêu cầu runtime in stack trace khi virtual thread park trong trạng thái pinned. Giá trị `short` cũng có thể được hỗ trợ để giảm lượng thông tin. Cú pháp, availability và hành vi thay đổi theo JDK; kiểm tra đúng phiên bản.

Đây là công cụ chẩn đoán có thể tạo nhiều log nếu pinning xảy ra thường xuyên. Chỉ bật trong cửa sổ điều tra có kiểm soát và tắt sau khi thu đủ bằng chứng. Với production dài hạn, JFR thường phù hợp hơn để lưu dữ liệu có cấu trúc.

## 13. Thread dump và virtual thread

Thread dump truyền thống và các API quản lý thread cũ được thiết kế chủ yếu quanh platform thread. Chúng có thể không hiển thị đầy đủ hàng chục nghìn virtual thread.

Trên JDK hỗ trợ virtual-thread dump, có thể dùng:

```bash
jcmd 18420 Thread.dump_to_file -format=json /tmp/virtual-threads.json
```

JSON dump có thể chứa số lượng lớn thread và stack; file có thể lớn. Kiểm tra `jcmd 18420 help Thread.dump_to_file` trên target JVM để xác nhận cú pháp.

`ThreadMXBean` truyền thống và `Thread.getAllStackTraces()` không phải cách tổng quát để liệt kê/đo mọi virtual thread. Để điều tra workload virtual thread, kết hợp JFR, thread dump format hỗ trợ virtual thread, application metrics và OS metrics.

## 14. Các metric cần đo trong production

Không chỉ đếm số virtual thread. Một bộ metric hữu ích nên bao gồm:

### 14.1. Mức tải ứng dụng

- Số virtual thread đang hoạt động và số tác vụ được submit.
- Request throughput và latency p50/p95/p99.
- Task duration, timeout, cancellation và rejection rate.
- Số tác vụ đang chờ ở application queue.

### 14.2. Carrier và native activity

- Số carrier/platform thread và trạng thái của chúng.
- Số lượng và tổng thời gian `jdk.VirtualThreadPinned`.
- Native call in-flight, latency, timeout và lỗi theo thư viện.
- Số OS thread và CPU time theo TID.
- Native lock contention hoặc callback wait nếu thư viện cung cấp metric.

### 14.3. CPU và container

- Process CPU và per-thread CPU.
- CPU quota, cpuset và throttling time.
- Run queue/context switching nếu cần phân tích OS.
- CPU time của GC/JIT so với application/native work.

### 14.4. Bộ nhớ và tài nguyên phụ thuộc

- Heap used/post-GC live set và allocation rate.
- Số object/context mà virtual thread đang giữ.
- ThreadLocal values và retained object graph.
- Connection pool active/idle/pending.
- Direct buffer/native memory và NMT nếu phù hợp.
- Queue depth và task age.

Đặt baseline theo workload thực tế. Một con số carrier hoặc virtual thread đơn lẻ không thể mô tả khả năng phục vụ của ứng dụng.

## 15. Ví dụ: native call làm giảm throughput của virtual thread

Giả sử một API nhận request bằng virtual thread. Mỗi request gọi một native library để đọc thiết bị. Native function có thể block vài giây.

Nếu mỗi virtual thread gọi native method trực tiếp:

1. Virtual thread mount lên carrier.
2. Native function bắt đầu và giữ carrier.
3. Native function block chờ thiết bị.
4. Virtual thread chưa thể unmount khỏi carrier trong thời gian native call.
5. Nhiều request đồng thời có thể chiếm hết carrier.
6. Request khác phải chờ được mount, dù chúng chỉ cần thao tác Java ngắn.

Hướng xử lý:

- Đo thời gian native call và số call đồng thời.
- Nếu thư viện có async API thực sự, ưu tiên dùng API đó.
- Nếu native call phải block, cô lập nó trên pool platform thread giới hạn.
- Đặt timeout ở tầng native/client và giới hạn concurrency.
- Theo dõi queue, rejection, carrier và tail latency.
- Kiểm thử với tỷ lệ native call và thời gian block gần production.

## 16. Ví dụ: CPU-bound task làm scheduler mất khả năng đáp ứng

Giả sử hàng trăm virtual thread chạy một thuật toán nén CPU-intensive trong vài giây. Các tác vụ này không block nên tiếp tục chiếm carrier trong lúc tính toán. Nếu carrier pool có parallelism gần số CPU khả dụng, chỉ một số tác vụ chạy đồng thời; các virtual thread khác chờ được mount.

Tạo thêm virtual thread không tăng số core. Tăng scheduler parallelism quá cao có thể làm hệ thống tranh chấp CPU nhiều hơn.

Thiết kế phù hợp hơn:

- Giữ virtual thread cho phần orchestration và I/O.
- Submit phần tính toán dài sang bounded CPU executor.
- Chọn worker count theo CPU quota và benchmark.
- Đặt bounded queue và rejection/backpressure.
- Đo CPU time, task duration và queue wait trước/sau thay đổi.

## 17. Quy trình điều tra pinning hoặc CPU starvation

1. **Xác minh phiên bản JDK:** đặc biệt kiểm tra hành vi monitor pinning trước/sau JDK 24.
2. **Xác định symptom:** latency tăng, throughput giảm, CPU cao hay carrier không còn khả dụng.
3. **Đo process và OS threads:** xác định CPU, số native thread, TID nóng và container throttling.
4. **Bắt JFR:** thu `jdk.VirtualThreadPinned`, execution samples, thread events và các event runtime liên quan.
5. **Lấy virtual-thread dump:** dùng command hỗ trợ trên JDK đích nếu cần xem nhiều virtual thread.
6. **Tìm native boundary:** rà soát JNI, FFM downcall và thư viện gián tiếp.
7. **Phân biệt block với CPU:** native call duration dài nhưng CPU thấp thường là wait; CPU cao có thể là native/Java compute.
8. **Kiểm tra scheduler pressure:** xem carrier activity, queue wait và tỷ lệ tác vụ CPU-bound.
9. **Kiểm tra pool/lock:** xem connection pool, bounded executor, semaphore, native lock và callback dependency.
10. **Thử cô lập:** chuyển native/CPU work sang bounded platform pool và so sánh.
11. **Đo lại:** so sánh throughput, p95/p99, CPU, pinning duration, queue depth và lỗi timeout.

```mermaid
flowchart TD
    A[Latency cao voi virtual threads] --> B[Xac dinh JDK va workload]
    B --> C[JFR pinning va execution samples]
    C --> D{Native call hay CPU task?}
    D -->|Native call| E[Do native duration va in-flight]
    D -->|CPU-bound| F[Do CPU time va carrier saturation]
    E --> G[Timeout, async API hoac bounded platform pool]
    F --> H[Bounded CPU executor theo quota]
    G --> I[Do lai latency throughput va queue]
    H --> I
```

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Virtual thread luôn nhường carrier khi block | Native method/FFM downcall có thể pin carrier; hành vi phụ thuộc JDK và loại call |
| Mọi `synchronized` đều pin virtual thread trên mọi JDK | JDK 21–23 có thể pin trong một số blocking path; JDK 24 cải thiện monitor pinning qua JEP 491 |
| Native call chỉ pin khi nó block | Virtual thread thường giữ carrier trong suốt native call; thời gian call ngắn hay dài quyết định mức ảnh hưởng |
| CPU-bound task tự được scheduler chia lát công bằng | Tác vụ CPU dài tiếp tục chiếm carrier; scheduler không biến nó thành công việc có thể unmount |
| Tạo thêm virtual thread làm CPU throughput tăng | Số core/quota vẫn giới hạn năng lực tính toán |
| Tăng scheduler parallelism luôn chữa starvation | Có thể tăng tranh chấp CPU; cần tìm nguyên nhân pinning hoặc CPU saturation |
| Semaphore làm native call unmountable | Semaphore chỉ giới hạn concurrency; native call vẫn có thể pin carrier |
| Interrupt luôn dừng native call | Native code phải hỗ trợ cancellation/timeout; interrupt Java không bảo đảm hủy native execution |
| `ThreadMXBean` liệt kê và đo mọi virtual thread | API quản lý thread truyền thống chủ yếu phản ánh platform thread; dùng JFR/dump phù hợp |
| Không thấy `VirtualThreadPinned` nghĩa là không pin | Event có thể tắt, bị threshold lọc, không có trong JDK hoặc ngoài recording window |

## 19. Tự kiểm tra kiến thức

1. Phân biệt virtual thread, carrier platform thread và OS thread.
2. Vì sao JNI hoặc FFM native downcall có thể pin virtual thread?
3. Một native call ngắn khác native call block lâu ở tác động lên carrier như thế nào?
4. JEP 491 thay đổi monitor pinning từ JDK 24 ra sao?
5. Vì sao CPU-bound task dài có thể làm các virtual thread khác chậm được mount?
6. Khi nào nên chuyển CPU work sang bounded platform-thread executor?
7. Vì sao queue của executor cần giới hạn và vì sao `CallerRunsPolicy` có thể không phù hợp?
8. Cô lập native call bằng platform pool giúp gì và cần xử lý timeout/cancellation ra sao?
9. Semaphore giới hạn native concurrency nhưng không giải quyết vấn đề nào?
10. `jdk.VirtualThreadPinned` và `jdk.tracePinnedThreads` giúp chẩn đoán ra sao?
11. Vì sao cần đo CPU quota, carrier, queue wait, native duration và p95/p99 cùng nhau?
12. Xây dựng quy trình phân biệt native pinning với CPU starvation.

## 20. Ghi nhớ

Virtual thread hiệu quả nhất với workload có nhiều thao tác chờ mà JDK có thể park và unmount. JNI/FFM native calls có thể giữ virtual thread trên carrier trong suốt lời gọi; nếu native code block lâu hoặc chạy CPU lâu, carrier bị chiếm. Tác vụ CPU-bound dài cũng không tự nhường carrier và không được virtual-thread scheduler biến thành CPU capacity mới. Hãy tách CPU work sang bounded platform pool, cô lập native call có thể block, đặt timeout/concurrency limit và backpressure. Đo JFR pinning event, execution samples, carrier/native thread, process CPU, CPU quota, native duration, queue depth, heap và tail latency. Luôn diễn giải pinning theo đúng JDK, đặc biệt khác biệt monitor synchronization trước và từ JDK 24.
