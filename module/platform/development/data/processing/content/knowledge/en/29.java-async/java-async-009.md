# Vai trò luồng ảo Java 21 trong công việc chờ I/O

## 1. Vì sao xử lý dữ liệu cần nhiều công việc chờ I/O?

Trong **DATA_PROCESSING**, pipeline không chỉ chạy các phép lọc, `map`, `join` và `groupingBy` trong bộ nhớ. Nó còn phải **chờ** cơ sở dữ liệu trả bản ghi, API enrichment phản hồi, object storage đọc một khối dữ liệu, broker xác nhận ghi, hoặc một dịch vụ kiểm tra thông tin bên ngoài. Thời gian chờ này thường lớn hơn nhiều so với thời gian CPU thực sự biến đổi mỗi record.

Giả sử một job nhận 1.000 đơn hàng và cần gọi một API để bổ sung mã vùng. Mỗi request dành khoảng 30 ms cho mạng và remote service, còn phần ghép kết quả Java chỉ mất một phần nhỏ của khoảng thời gian đó:

- Gọi **tuần tự** sẽ làm những request sau phải chờ request trước kết thúc.
- Tạo quá nhiều **platform threads** để chặn chờ có thể tăng chi phí stack, scheduler và tài nguyên hệ điều hành.
- Dùng **Java 21 virtual threads** cho phép diễn đạt mỗi công việc chờ I/O bằng mã **blocking theo phong cách tuần tự**, nhưng JVM có thể tạm dừng virtual thread và nhường carrier platform thread cho công việc khác khi nó gặp điểm chờ được hỗ trợ.
- Tuy nhiên, nếu API phía sau chỉ chịu được 20 request đồng thời, tăng lên 2.000 virtual threads **không làm API chịu tải tốt hơn**; cần giới hạn concurrency và điều tiết tốc độ.

**Ý chính:** virtual thread (luồng ảo) giúp **mở rộng số lượng tác vụ đồng thời đang chờ** mà không yêu cầu cùng số lượng platform threads. Nó **không làm mỗi RPC nhanh hơn, không tạo thêm CPU, không tự cung cấp backpressure, transaction, retry an toàn hoặc kết quả exactly-once**.

### 1.1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích virtual thread, platform thread, carrier thread và trạng thái chờ I/O của Java 21.
2. Sử dụng `Executors.newVirtualThreadPerTaskExecutor()` và `Thread.startVirtualThread(...)`.
3. Chọn virtual thread cho workload **I/O-bound**, phân biệt với CPU-bound và event-loop/non-blocking.
4. Giải thích khi nào một virtual thread được **unmount**, khi nào bị **pinning** trong Java 21 và tác hại của blocking bên trong `synchronized`.
5. Thiết kế **giới hạn I/O concurrency, timeout, cancellation, admission/backpressure** bên ngoài số lượng virtual threads.
6. Viết Java 21 xử lý enrichment song song, thu `Future`, xác minh lỗi và gộp kết quả bằng Java Collections/Stream API.
7. Liên hệ với batch, micro-batch, streaming, distributed processing, checkpoint, retry và idempotency.
8. Thiết kế kiểm thử lỗi, kiểm soát số liệu và quan sát production để virtual threads tăng throughput **mà không làm sai pipeline**.

**Phạm vi phiên bản:** các API ổn định được trình bày theo **JDK 21**. Một số hành vi thực thi liên quan đến pinning có thể thay đổi ở các phiên bản JDK sau; phần dưới luôn nói rõ đó là tính chất cần xét **trong Java 21**, không coi nó là lời khẳng định cho mọi JDK.

## 2. Blocking I/O, CPU work và concurrency khác nhau thế nào?

Một thread chạy code Java có thể:

- **Đang tính toán trên CPU:** parse dữ liệu, tính hash, normalize chuỗi, join trong bộ nhớ, aggregate.
- **Đang chờ I/O:** chờ HTTP response, đọc socket, một lời gọi driver kết nối database hoặc một thao tác storage.
- **Đang chờ đồng bộ:** chờ lock, semaphore, queue hay điều kiện tiến độ.
- **Đang ngủ hoặc chờ timer:** `Thread.sleep(...)`, delay/retry policy.

Khác biệt quan trọng: một tác vụ “đang tồn tại” không đồng nghĩa “đang sử dụng CPU”.

### 2.1. Ví dụ quy trình enrich đơn hàng

~~~mermaid
flowchart LR
    A["Input đã validate / chọn revision"] --> B["Chuẩn bị request"]
    B --> C["Blocking remote I/O"]
    C --> D["Nhận response và kiểm tra schema"]
    D --> E["Join/enrich vào Order"]
    E --> F["Stream filter/group/sum"]
    F --> G["Quality gate + publication"]
~~~

`C` có thể chiếm phần lớn thời gian tường (wall-clock time) nhưng không tiêu thụ CPU tương ứng. Virtual threads có thể giúp giữ nhiều tác vụ kiểu này đang chờ mà không chiếm một platform thread cho mỗi tác vụ **khi thao tác chờ được JDK hỗ trợ unmount**.

Ở `D/E/F`, CPU vẫn cần thực thi. Nếu 100 virtual threads đồng thời thực hiện phép biến đổi nặng CPU, chúng vẫn phải chia sẻ số core thật; virtual thread không biến 8 core thành 100 core.

### 2.2. Concurrency không phải parallelism

| Khái niệm | Nghĩa trong pipeline |
| --- | --- |
| **Concurrency** | Nhiều tác vụ cùng có tiến độ theo thời gian, xen kẽ các lúc chờ |
| **Parallelism** | Nhiều phép tính thực sự chạy cùng lúc trên các core |
| **Throughput** | Số yêu cầu/bản ghi hoàn tất trên một đơn vị thời gian |
| **Latency** | Thời gian một yêu cầu từ lúc bắt đầu đến hoàn tất |
| **Outstanding requests** | Số yêu cầu đã được nhận nhưng chưa hoàn tất |
| **Backpressure** | Cơ chế làm producer chậm hoặc ngừng nhận thêm việc khi downstream quá tải |

Virtual threads chủ yếu làm cho việc xử lý **nhiều tác vụ blocking-style đồng thời** có chi phí thread thấp hơn. Hiệu quả thực phụ thuộc I/O implementation, remote capacity, queueing và số core.

### 2.3. Ước lượng concurrency từ throughput và thời gian chờ

Một quan hệ sizing gần đúng trong trạng thái ổn định là:

\[
\text{concurrent in-flight}\approx
\text{throughput}\times\text{average latency}.
\]

Ví dụ hệ cần 200 yêu cầu/giây, mỗi yêu cầu chờ trung bình 0,25 giây, thì mức concurrency I/O khoảng 50 yêu cầu là một điểm khởi đầu để đo. Đây **không phải** cam kết đạt SLA: latency đuôi dài, rate limit, kết nối, CPU và backpressure có thể làm mức an toàn thực tế khác hẳn.

Một remote service chỉ cho phép 12 connections hoặc 100 QPS vẫn là giới hạn dù JVM có hàng nghìn virtual threads.

## 3. Virtual thread Java 21 hoạt động theo mô hình nào?

### 3.1. Platform thread và virtual thread

**Platform thread** là `java.lang.Thread` gắn với một cơ chế thread do hệ điều hành cung cấp; chi phí và giới hạn thực tế chịu ảnh hưởng stack và scheduler của OS/JVM.

**Virtual thread** cũng là `java.lang.Thread` theo API Java, nhưng được JVM/JDK quản lý để số lượng tác vụ lớn hơn số lượng platform threads đang chạy. Virtual threads không có cùng một platform thread dành riêng trong toàn bộ lifetime.

Có thể hình dung:

~~~text
Virtual tasks (blocking-style):
  VT-01  ---- CPU ---- [waiting on I/O] ------ CPU -> done
  VT-02  ---- CPU ---------- [waiting] ------- CPU -> done
  VT-03  -------- [waiting] ----- CPU -------- CPU -> done
  VT-04  ---- CPU ---------------- [waiting] --------- done
                           |
Carrier platform threads:  [P0] [P1] ... [Pn]
                           JVM scheduler
~~~

Khi một virtual thread bắt đầu chạy Java code, nó được **mount** lên một **carrier** (platform thread đang thực thi nó). Nếu gặp một thao tác chờ mà JDK tích hợp với virtual-thread scheduler, virtual thread có thể **unmount**, giữ trạng thái tiếp tục của nó và **nhường carrier** cho một virtual thread khác. Khi tác vụ sẵn sàng, nó có thể được mount lên **một carrier khác**; không giả định carrier cố định theo virtual thread.

**Không được suy ra:** mọi blocking call từ mọi thư viện đều tự unmount. Một lời gọi native/foreign hoặc một đoạn bị pinning có thể giữ carrier trong lúc chờ; cần kiểm tra thư viện và runtime thực tế.

### 3.2. Virtual thread vẫn có identity và stack trace

Một virtual thread vẫn có:

- `Thread.currentThread()` và `isVirtual()` để kiểm tra.
- Stack trace/exception như một lời gọi Java thông thường.
- Cơ chế interruption, `join` và API thread phù hợp.
- `ThreadLocal`, dù dùng quá nhiều giá trị ThreadLocal trên số lượng virtual threads lớn có thể làm tăng memory.
- Tên và metadata phục vụ truy vết.

Virtual threads là **daemon threads** trong Java 21; không dựa vào việc JVM còn chạy chỉ vì một virtual thread chưa xong. Phải sử dụng `join`, `Future.get` hoặc đóng executor bằng lifecycle đúng. Không cố biến virtual thread thành non-daemon như platform thread.

### 3.3. “Một virtual thread cho một tác vụ” không phải “pool virtual thread”

Virtual threads được thiết kế đủ nhẹ để **tạo theo logical task**, ví dụ một request hoặc một thao tác enrichment. Mẫu thường dùng:

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future =
            executor.submit(() -> blockingLookup("O01"));

    String result = future.get();
    System.out.println(result);
}
~~~

`newVirtualThreadPerTaskExecutor()` tạo virtual thread mới cho từng task được submit; **không phải pool cố định 8 hoặc 32 virtual threads**. Nếu cần giới hạn concurrency với external API hoặc database, sử dụng **Semaphore/admission policy/connection pool** thay vì tạo một pool nhỏ virtual threads rồi giả đó là backpressure đầy đủ.

Trong snippet trên, `blockingLookup` là một phương thức giả định được ứng dụng cung cấp. Ví dụ Java 21 **chạy độc lập** với toàn bộ phương thức và dữ liệu sẽ có ở mục 9.

## 4. Hai API tạo virtual thread phổ biến trong Java 21

### 4.1. Tạo một virtual thread trực tiếp

~~~java
Thread task = Thread.startVirtualThread(() -> {
    System.out.println(
            "Running on virtual: "
                    + Thread.currentThread().isVirtual());
});

task.join(); // Chờ cho task hoàn tất.
~~~

`Thread.startVirtualThread(Runnable)` tạo và khởi chạy một virtual thread. Mã trên có thể chạy trong một `main` khai báo `throws InterruptedException`. Nếu cần tên:

~~~java
Thread task = Thread.ofVirtual()
        .name("enrich-order-O01")
        .start(() -> doBlockingWork());

task.join();
~~~

`doBlockingWork()` ở ví dụ này là phương thức giả định; không phải chương trình đầy đủ. Lưu ý `join()` chờ lifecycle nhưng **không tự truyền lại exception đã ném từ Runnable** theo cách `Future.get()` báo `ExecutionException`. Nếu muốn xử lý kết quả/lỗi của nhiều tasks, executor với `Future` hoặc một cơ chế có failure propagation là lựa chọn dễ kiểm chứng hơn.

### 4.2. Dùng `ExecutorService` và `Future`

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    Future<Integer> f1 = executor.submit(() -> {
        Thread.sleep(50);
        return 10;
    });

    Future<Integer> f2 = executor.submit(() -> {
        Thread.sleep(50);
        return 20;
    });

    int sum = Math.addExact(f1.get(), f2.get());
    System.out.println(sum); // 30
}
~~~

Trong JDK 21, `ExecutorService` hỗ trợ `close()` và có thể dùng `try-with-resources`; `close()` chờ các tasks hoàn tất theo contract. Không phải là cơ chế timeout toàn cục vô điều kiện: nếu task bị kẹt mãi trong driver không hợp tác với interruption, đóng executor cũng có thể chờ lâu.

`Future.get()`:

- Chờ kết quả khi chưa hoàn tất.
- Ném `ExecutionException` khi Callable lỗi; cần xem nguyên nhân qua `getCause()`.
- Ném `InterruptedException` nếu **thread đang chờ** bị interrupt.
- Có overload `get(timeout, unit)` để giới hạn thời gian chờ kết quả.

**Không gọi `future.get()` ngay sau từng `submit()` trong cùng vòng lặp** nếu mục tiêu là cho nhiều I/O tasks chờ đồng thời; làm vậy có thể vô tình tuần tự hóa việc gửi requests. Hãy submit một số lượng có giới hạn trước, sau đó thu kết quả hoặc dùng completion service.

### 4.3. Virtual thread không cần được tái sử dụng

Một virtual thread kết thúc khi task xong. Việc “pooling virtual threads” như pool một số ít platform threads có thể làm mất lợi ích mô hình **task-per-thread**. Giới hạn tài nguyên hệ thống được thực hiện ở **mức remote request, connection, memory/queue và thời gian**, không bằng cách cố ép nhiều logical tasks chạy lặp trên đúng một số ít virtual thread workers.

## 5. Những thao tác chờ nào là trường hợp sử dụng tốt?

### 5.1. Mã blocking-style dễ đọc

~~~java
// Mã minh họa: dùng HttpClient đồng bộ với request đã có.
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IOException(
            "Unexpected HTTP status " + response.statusCode());
}

String body = response.body();
~~~

Khi dùng virtual threads, người lập trình có thể giữ cấu trúc `try/catch`, biến cục bộ và điều kiện xử lý tuần tự. Đối với các hoạt động networking được JDK hỗ trợ, virtual thread thường có thể nhường carrier khi chờ. Tuy nhiên, **thư viện bên dưới, TLS, native code hoặc locking** có thể ảnh hưởng hành vi thực; không suy từ tên phương thức rằng mọi thời gian chờ đều unmount.

### 5.2. I/O vẫn có giới hạn thật

| Tài nguyên | Virtual thread giúp gì? | Điều vẫn phải quản lý |
| --- | --- | --- |
| HTTP API | Nhiều lời gọi blocking-style đồng thời | Rate limit, connection pool, timeouts, retries |
| Database query | Giảm chi phí platform thread khi chờ | Connection pool, transaction, isolation, query capacity |
| Object storage | Nhiều lần tải/chờ đồng thời | Băng thông, request quotas, memory buffers |
| Socket read/write | Chờ dữ liệu theo mô hình thread-per-task | Open sockets, file descriptors, connection health |
| Broker ACK | Đơn giản hóa code đợi kết quả | Producer semantics, idempotency, partition ordering |
| `Thread.sleep` | Virtual thread chờ mà không cần giữ carrier trong trường hợp hỗ trợ | Không làm clock nhanh hơn; chỉ dùng mô phỏng latency |
| CPU-heavy parsing | Không tạo thêm CPU | Core count, CPU pool và thuật toán |

Trong Java 21, một số blocking operations do thư viện hoặc driver thực hiện có thể không nhường carrier hiệu quả. Đo hệ thống thật với phiên bản driver/JDK đang dùng, không mặc nhiên hứa mọi JDBC implementation đều scale tốt chỉ vì task chạy trong virtual thread.

### 5.3. Các tình huống không phải lời giải của virtual threads

- Một vòng lặp tính hash/JSON rất nặng CPU: virtual thread không tăng số core.
- Một database chỉ cho tối đa 12 connections: 10.000 virtual threads sẽ chủ yếu **xếp hàng chờ connection**.
- Một API giới hạn 100 QPS: phải có rate limiter, không gửi 10.000 requests cùng lúc.
- Một stateful stream cần watermark, event-time window, checkpoint: virtual thread không tự là streaming engine.
- Một kết quả chỉ được phép xuất bản một lần: virtual thread không tự có dedup, idempotency hay transaction.
- Một nhiệm vụ cần truy cập state mutable chung: virtual thread không loại bỏ data races.

## 6. So với `CompletableFuture`, reactive và platform-thread pool

| Cách tiếp cận | Điểm mạnh | Đổi lại |
| --- | --- | --- |
| **Virtual thread + blocking API** | Control flow tuần tự, stack trace rõ, dễ `try/catch`, nhiều waits đồng thời | Cần kiểm soát tài nguyên, pinning, interruption |
| **Platform thread pool + blocking API** | Hệ sinh thái lâu đời, phù hợp số task vừa phải/CPU jobs | Nhiều I/O waits chiếm platform threads và stack/OS resources |
| **`CompletableFuture`/async callback** | Ghép các tác vụ bất đồng bộ, tránh block thread khi dùng non-blocking API | Chuỗi callback/completion/error/cancellation có thể khó đọc |
| **Reactive/non-blocking event loop** | Hiệu quả khi toàn bộ stack non-blocking, có quy tắc backpressure | Cần tuân thủ non-blocking xuyên suốt, khác mô hình lập trình |
| **Java Stream/parallelStream** | Dễ diễn đạt biến đổi/tổng hợp một tập hữu hạn | Không phải I/O orchestration, không tạo virtual threads hoặc checkpoint |

Không có quy tắc “virtual threads luôn tốt hơn async”. Nếu ứng dụng đã có luồng reactive hiệu quả và kiểm soát backpressure đúng, không cần viết lại chỉ để dùng virtual threads. Virtual threads là một **lựa chọn thực thi** giúp dùng API blocking-style với số lượng tác vụ chờ lớn, trong khi business semantics và quy tắc tải vẫn cần thiết kế riêng.

### 6.1. Không dùng `parallelStream()` để làm HTTP enrichment hàng loạt một cách mù quáng

~~~java
// Không nên mặc định dùng parallelStream cho hàng nghìn
// blocking RPC mà không có quota/timeouts.
List<Enriched> rows = orders.parallelStream()
        .map(this::blockingRemoteLookup)
        .toList();
~~~

`parallelStream()` dùng cơ chế song song của stream (thường liên quan common ForkJoinPool), không tự tạo một virtual thread cho mỗi record. Việc block trong tasks có thể làm ảnh hưởng tài nguyên pool và các hoạt động khác. Cần giới hạn outbound concurrency, timeout, error handling, kết quả theo key và downstream capacity.

Một mô hình dễ hiểu hơn là **I/O trong các virtual tasks được điều tiết**, sau đó dùng **Stream API để xử lý CPU/grouping trên kết quả đã có**.

### 6.2. Structured concurrency ở Java 21 là preview

Java 21 có Structured Concurrency ở dạng **preview API** (ví dụ `StructuredTaskScope`), **không phải API ổn định mặc định** của Java 21. Bài học dùng `ExecutorService`/`Future` với API ổn định để có thể biên dịch/chạy trên JDK 21 thông thường mà không cần cờ preview.

Tư tưởng hữu ích của structured concurrency là **gắn lifetime các tác vụ con vào một phạm vi**, giúp failure/cancellation propagation và quan sát dễ hơn. Khi chọn API thực tế, luôn kiểm tra phiên bản JDK, trạng thái preview và yêu cầu bật preview của build/runtime.

## 7. Pinning: vấn đề quan trọng cần biết trên JDK 21

### 7.1. Pinning là gì?

Trong Java 21, có những tình huống một virtual thread bị **pin** lên carrier thread nên khi nó đi vào một thao tác blocking, carrier **không được giải phóng** như trường hợp unmount bình thường. Tình huống hay gặp trong Java 21 là virtual thread thực hiện blocking operation **bên trong vùng `synchronized`** hoặc một đoạn native/foreign code.

~~~java
private final Object monitor = new Object();

void riskyBlockingCall() throws InterruptedException {
    synchronized (monitor) {
        // Java 21: chờ trong vùng synchronized có thể
        // pin carrier trong thời gian blocking.
        Thread.sleep(500);
    }
}
~~~

Mã trên không phải “sai vì synchronized” trong mọi hoàn cảnh; vấn đề là **blocking lâu khi đang giữ monitor** dưới những điều kiện pinning của Java 21. Một lock nhỏ chỉ bảo vệ cập nhật dữ liệu rất nhanh khác với việc giữ lock suốt một RPC dài.

### 7.2. Tách vùng critical section khỏi I/O

Nếu có thể, chụp trạng thái cần thiết bên trong monitor rồi thực hiện I/O **bên ngoài**:

~~~java
RequestSnapshot snapshot;

synchronized (monitor) {
    snapshot = readImmutableRequestSnapshot();
}

// Không giữ monitor trong lúc chờ remote service.
RemoteResult result = blockingRemoteLookup(snapshot);

synchronized (monitor) {
    applyIfStillCurrent(result);
}
~~~

Hai phép đọc/ghi trong synchronized ở đây **không tạo transaction bao trùm RPC**. Nếu state có thể đổi giữa chúng, `applyIfStillCurrent` phải kiểm tra version/epoch/idempotency phù hợp; không đơn giản bỏ lock rồi hy vọng kết quả không bị stale.

### 7.3. `ReentrantLock` và native blocking

Trên JDK 21, các cơ chế `java.util.concurrent.locks` thường phù hợp hơn monitor trong những đoạn có chờ dài nếu cần tránh pinning do `synchronized`, nhưng **không nên giữ bất kỳ lock nào trong một RPC nếu có thể thiết kế lại**. Lock dài gây contention và nguy cơ deadlock dù carrier có thể được unmount.

Native methods, foreign calls hoặc mã thư viện bên dưới cũng có thể tạo pinning/blocking carrier; không giả mọi driver/SDK đều tương thích giống nhau.

### 7.4. Quan sát pinning đúng cách

Trên Java 21, có thể dùng:

- **Java Flight Recorder (JFR)**, đặc biệt event `jdk.VirtualThreadPinned`.
- **`-Djdk.tracePinnedThreads=full`** để hỗ trợ chẩn đoán các trường hợp pinning phù hợp (chế độ này có thể tạo nhiều log).
- Quan sát thread/CPU, latency, waiting tasks và pool saturation bên cạnh số pinned events.

Một log pinning riêng lẻ không tự kết luận có vấn đề nghiêm trọng. Cần nhìn **thời gian pinning, tần suất, carrier saturation và ảnh hưởng throughput/latency**. Một số runtime/JDK sau Java 21 có thay đổi triển khai quanh monitor; đối chiếu với đúng phiên bản đang vận hành.


## 8. Giới hạn đồng thời, timeout, cancellation và backpressure

### 8.1. Có thể tạo hàng nghìn virtual threads nhưng remote service vẫn hữu hạn

`Executors.newVirtualThreadPerTaskExecutor()` không tự giới hạn số task được submit. Nếu đọc một triệu records rồi tạo một triệu `Future` đang chờ remote I/O, JVM vẫn phải giữ task objects, stacks, payloads, timeouts và queue metadata; dù virtual threads nhẹ, memory và downstream capacity vẫn có giới hạn.

Phân biệt bốn loại giới hạn:

| Điều cần giới hạn | Công cụ thường dùng | Không nên nhầm với |
| --- | --- | --- |
| Số RPC đang chạy tới một API | `Semaphore` hoặc connection pool | Số virtual threads đã tạo |
| Số tasks được chấp nhận nhưng chưa hoàn tất | Bounded admission, batch/window in-flight | Chỉ giới hạn RPC bên trong tasks |
| Requests mỗi giây | Rate limiter/token bucket, quota | Semaphore active concurrency |
| Tổng thời gian chờ | Connect/read/request timeout, global deadline | Timeout của một `Future.get` |

### 8.2. Semaphore giới hạn active I/O

~~~java
Semaphore remoteCapacity = new Semaphore(16);

void callRemoteSafely() throws InterruptedException {
    remoteCapacity.acquire();
    try {
        performBlockingIo();
    } finally {
        remoteCapacity.release();
    }
}
~~~

`performBlockingIo()` là phương thức ứng dụng giả định. Semaphore giúp không có quá 16 tasks **đang giữ permit** cho remote operation; nó **không ngăn** producer submit một triệu tasks rồi tất cả chờ `acquire()`. Để có backpressure đầy đủ, phải giới hạn **trước khi submit** hoặc dùng một cửa sổ số Futures hữu hạn.

Nếu cần timeout khi lấy permit, dùng `tryAcquire(timeout,TimeUnit)` và xử lý trường hợp hết thời gian; không được tự tiếp tục gọi I/O khi không có permit.

### 8.3. Bounded admission ở phía producer

~~~java
Semaphore admitted = new Semaphore(64);
List<Future<?>> submitted = new ArrayList<>();

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    for (Order order : orders) {
        admitted.acquire(); // Producer bị backpressure.
        try {
            submitted.add(executor.submit(() -> {
                try {
                    processOrder(order);
                } finally {
                    admitted.release();
                }
            }));
        } catch (RuntimeException failedSubmit) {
            admitted.release();
            throw failedSubmit;
        }
    }

    for (Future<?> f : submitted) {
        f.get(); // Không che lỗi từ tác vụ.
    }
}
~~~

Đây là đoạn minh họa giả định đã định nghĩa `Order`, `orders` và `processOrder`. Nó chặn **số tasks chưa hoàn tất** ở ngưỡng 64 nhờ permit được lấy **trước submit**. Tuy nhiên danh sách `submitted` vẫn giữ mọi Future của cả job. Với hàng triệu tasks, cần **thu và loại bỏ Futures đã hoàn tất**, dùng `ExecutorCompletionService`/bounded batches hoặc phối hợp một completion queue có giới hạn; không giữ toàn bộ history Futures mãi trong RAM.

### 8.4. `Future.get(timeout)` không tự dừng I/O

~~~java
try {
    Result value = future.get(2, TimeUnit.SECONDS);
    consume(value);
} catch (TimeoutException timeout) {
    future.cancel(true); // Yêu cầu interrupt task.
    throw timeout;
}
~~~

`get(timeout)` giới hạn **thời gian thread gọi get chờ**, không nhất thiết cắt kết nối đã mở. `cancel(true)` chỉ yêu cầu interruption, phụ thuộc thao tác đang chạy có hợp tác hay không. Phải cấu hình timeout của HTTP/JDBC/SDK ở chính tầng I/O và có `finally` để trả permits, đóng resources.

Nếu gọi `get(2s)` trên 100 Futures liên tiếp, deadline của toàn job **không phải 2 giây**. Chốt một `deadline` bằng `System.nanoTime()` và tính phần thời gian còn lại mỗi lần chờ, như ví dụ `main` dưới đây.

### 8.5. Interruption phải làm task dừng hợp tác

Nếu một phương thức không thể khai báo `throws InterruptedException`:

~~~java
try {
    doInterruptibleIo();
} catch (InterruptedException stop) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Nếu phương thức cho phép `throws InterruptedException`, cứ để exception lan ra sau `finally` cleanup. **Không nuốt interruption** rồi tiếp tục retry vô hạn; coordinator sẽ không hủy được task.

### 8.6. Retry không thể tách khỏi deadline và idempotency

- Chỉ retry lỗi được phép, chẳng hạn một số lỗi tạm thời; không retry vô điều kiện mọi response.
- Đặt retry budget: số attempts, time budget, backoff và jitter.
- Tuân thủ rate limit/`Retry-After` ở remote API.
- Không giữ active-I/O permit trong backoff nếu chính sách chỉ giới hạn RPC đang chạy.
- Dùng stable idempotency key khi RPC hoặc sink có side effect.
- Phân biệt retry **cùng logical operation** với tạo một nghiệp vụ mới.
- Dừng nếu đã vượt deadline hoặc caller cancel.
- Theo dõi queue wait/timeout/429 và giảm concurrency khi cần.

Virtual thread giúp **viết code chờ gọn**, chứ không quyết định nghiệp vụ retry thay pipeline.

## 9. Java 21 chạy độc lập: enrichment I/O và aggregate bằng Stream API

Chương trình dưới đây dùng **JDK 21**, không cần mạng hay thư viện ngoài. `Thread.sleep(40)` **giả lập thời gian chờ I/O**, không phải benchmark HTTP/JDBC. Mỗi đơn CONFIRMED được gửi vào một virtual thread; một `Semaphore(3)` chặn tối đa ba tác vụ trong vùng mô phỏng RPC. Sau khi thu `Future`, pipeline dùng Java Stream/Collectors tổng hợp theo tenant/vùng.

### 9.1. Bộ dữ liệu mẫu và expected results

Tất cả amounts tính bằng **USD cents**, mỗi row là một current-state order đã normalize và được chốt tại một source cut. Trong 10 rows, có **9 CONFIRMED** và **1 CANCELED**.

| ID | Tenant | Region | Amount cents | Status |
| --- | --- | --- | ---: | --- |
| O01 | A | HCM | 1000 | CONFIRMED |
| O02 | A | HN | 2000 | CONFIRMED |
| O03 | A | HCM | 0 | CONFIRMED |
| O04 | B | HN | 3000 | CONFIRMED |
| O05 | B | HCM | 1500 | CONFIRMED |
| O06 | A | HCM | 700 | CANCELED |
| O07 | B | HN | 4000 | CONFIRMED |
| O08 | A | HN | 1000 | CONFIRMED |
| O09 | B | HCM | 500 | CONFIRMED |
| O10 | A | HCM | 500 | CONFIRMED |

Remote enrichment giả lập ánh xạ `HCM → SOUTH` và `HN → NORTH`. Kết quả expected:

| GroupKey (tenant,zone,currency) | Sum cents | Count |
| --- | ---: | ---: |
| A,NORTH,USD | 3000 | 2 |
| A,SOUTH,USD | 1500 | 3 |
| B,NORTH,USD | 7000 | 2 |
| B,SOUTH,USD | 2000 | 2 |
| **Tổng** | **13500** | **9** |

Đơn O03 amount 0 vẫn tăng count. O06 CANCELED không được làm tăng doanh thu CONFIRMED.

### 9.2. Mã `VirtualThreadEnrichmentExample.java`

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;

public final class VirtualThreadEnrichmentExample {
    private VirtualThreadEnrichmentExample() {}

    enum Status { CONFIRMED, CANCELED }

    record Order(
            String orderId, String tenantId, String region,
            String currency, long amountCents, Status status) {
        Order {
            if (orderId == null || orderId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || region == null || region.isBlank()
                    || currency == null || currency.isBlank()
                    || amountCents < 0 || status == null) {
                throw new IllegalArgumentException(
                        "Invalid normalized order");
            }
        }
    }

    record OrderKey(String tenantId, String orderId) {}

    record Batch(String sourceCut, List<Order> rows) {
        Batch {
            if (sourceCut == null || sourceCut.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing source cut");
            }
            rows = List.copyOf(
                    Objects.requireNonNull(rows, "rows"));
        }
    }

    record EnrichedOrder(Order order, String zone) {
        EnrichedOrder {
            Objects.requireNonNull(order, "order");
            Objects.requireNonNull(zone, "zone");
        }
    }

    record GroupKey(
            String tenantId, String zone, String currency) {}

    record Totals(long sumCents, long count) {
        Totals plus(Totals other) {
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    private static final Totals ZERO = new Totals(0L, 0L);
    private static final Map<String, String> ZONES =
            Map.of("HCM", "SOUTH", "HN", "NORTH");

    private static Order row(
            String id, String tenant, String region,
            long cents, Status status) {
        return new Order(
                id, tenant, region, "USD", cents, status);
    }

    private static Batch sample() {
        return new Batch("orders-cut-2026-11-29", List.of(
                row("O01", "A", "HCM", 1000,
                        Status.CONFIRMED),
                row("O02", "A", "HN", 2000,
                        Status.CONFIRMED),
                row("O03", "A", "HCM", 0,
                        Status.CONFIRMED),
                row("O04", "B", "HN", 3000,
                        Status.CONFIRMED),
                row("O05", "B", "HCM", 1500,
                        Status.CONFIRMED),
                row("O06", "A", "HCM", 700,
                        Status.CANCELED),
                row("O07", "B", "HN", 4000,
                        Status.CONFIRMED),
                row("O08", "A", "HN", 1000,
                        Status.CONFIRMED),
                row("O09", "B", "HCM", 500,
                        Status.CONFIRMED),
                row("O10", "A", "HCM", 500,
                        Status.CONFIRMED)));
    }

    private static void validateCurrentEntities(
            Batch batch) {
        Set<OrderKey> ids = new HashSet<>();
        for (Order order : batch.rows()) {
            if (!ids.add(new OrderKey(
                    order.tenantId(), order.orderId()))) {
                throw new IllegalStateException(
                        "Duplicate current entity");
            }
        }
    }

    // Các task chạy trên virtual threads.
    // Semaphore giới hạn tối đa 3 RPC active.
    private static EnrichedOrder enrich(
            Order order,
            Semaphore capacity,
            AtomicInteger activeIo,
            AtomicInteger maxActiveIo,
            AtomicInteger virtualCalls)
            throws InterruptedException {

        if (!Thread.currentThread().isVirtual()) {
            throw new IllegalStateException(
                    "Expected virtual thread");
        }
        virtualCalls.incrementAndGet();

        capacity.acquire();
        try {
            int active = activeIo.incrementAndGet();
            maxActiveIo.accumulateAndGet(active, Math::max);
            try {
                // Thay bằng remote client có timeout khi
                // triển khai trên hệ thống thật.
                Thread.sleep(40);
                String zone = ZONES.get(order.region());
                if (zone == null) {
                    throw new IllegalArgumentException(
                            "Unknown region");
                }
                return new EnrichedOrder(order, zone);
            } finally {
                activeIo.decrementAndGet();
            }
        } finally {
            capacity.release();
        }
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args)
            throws Exception {

        Batch input = sample();
        validateCurrentEntities(input);

        List<Order> eligible = input.rows().stream()
                .filter(o ->
                        o.status() == Status.CONFIRMED)
                .toList();

        Semaphore capacity = new Semaphore(3);
        AtomicInteger activeIo = new AtomicInteger();
        AtomicInteger maxActiveIo = new AtomicInteger();
        AtomicInteger virtualCalls = new AtomicInteger();

        List<EnrichedOrder> enriched = new ArrayList<>();
        List<Future<EnrichedOrder>> futures =
                new ArrayList<>();

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            // Submit trước, chờ sau: cho phép chờ I/O
            // đồng thời, không tuần tự hóa submission.
            for (Order order : eligible) {
                futures.add(executor.submit(() ->
                        enrich(order, capacity, activeIo,
                                maxActiveIo, virtualCalls)));
            }

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(5);

            try {
                for (Future<EnrichedOrder> future : futures) {
                    long remaining =
                            deadline - System.nanoTime();
                    if (remaining <= 0L) {
                        throw new TimeoutException(
                                "Enrichment deadline exceeded");
                    }
                    enriched.add(future.get(
                            remaining, TimeUnit.NANOSECONDS));
                }
            } finally {
                for (Future<?> future : futures) {
                    if (!future.isDone()) {
                        future.cancel(true);
                    }
                }
            }
        }

        Map<GroupKey, Totals> grouped =
                enriched.stream().collect(
                    Collectors.groupingBy(
                        item -> new GroupKey(
                            item.order().tenantId(),
                            item.zone(),
                            item.order().currency()),
                        Collectors.reducing(
                            ZERO,
                            item -> new Totals(
                                item.order().amountCents(), 1L),
                            Totals::plus)));

        Totals total = grouped.values().stream()
                .reduce(ZERO, Totals::plus);

        Map<GroupKey, Totals> expected = Map.of(
                new GroupKey("A", "NORTH", "USD"),
                    new Totals(3000L, 2L),
                new GroupKey("A", "SOUTH", "USD"),
                    new Totals(1500L, 3L),
                new GroupKey("B", "NORTH", "USD"),
                    new Totals(7000L, 2L),
                new GroupKey("B", "SOUTH", "USD"),
                    new Totals(2000L, 2L));

        check(input.rows().size() == 10,
                "Unexpected source count");
        check(eligible.size() == 9
                        && enriched.size() == 9,
                "Unexpected eligible/enriched counts");
        check(grouped.equals(expected),
                "Wrong group totals");
        check(total.equals(new Totals(13500L, 9L)),
                "Wrong overall sum/count");
        check(virtualCalls.get() == eligible.size(),
                "Not all tasks used virtual threads");
        check(maxActiveIo.get() >= 1
                        && maxActiveIo.get() <= 3
                        && activeIo.get() == 0,
                "I/O concurrency limit violated");

        System.out.println(
                "RAW_ROWS=" + input.rows().size());
        System.out.println(
                "ELIGIBLE_ROWS=" + eligible.size());
        System.out.println(
                "ENRICHED_ROWS=" + enriched.size());
        System.out.println(
                "TOTAL_SUM_CENTS=" + total.sumCents());
        System.out.println(
                "TOTAL_COUNT=" + total.count());
        System.out.println(
                "GROUPS=" + grouped.size());
        System.out.println(
                "VIRTUAL_LOOKUPS=" + virtualCalls.get());
        System.out.println("IO_LIMIT_RESPECTED=true");
        System.out.println(
                "ACTIVE_IO_AFTER=" + activeIo.get());

        Comparator<GroupKey> byGroup =
                Comparator.comparing(GroupKey::tenantId)
                        .thenComparing(GroupKey::zone)
                        .thenComparing(GroupKey::currency);

        grouped.entrySet().stream()
                .sorted(Map.Entry.comparingByKey(byGroup))
                .forEach(e -> System.out.println(
                        e.getKey() + "=" + e.getValue()));

        System.out.println("CHECKS=PASS");
    }
}
~~~

### 9.3. Chạy bằng JDK 21

Lưu mã thành `VirtualThreadEnrichmentExample.java`:

~~~text
javac VirtualThreadEnrichmentExample.java
java VirtualThreadEnrichmentExample
~~~

Mã sử dụng API **ổn định của Java 21**, không cần `--enable-preview` hoặc thư viện ngoài. Không dùng JDK 17 để compile vì phiên bản này chưa có `Executors.newVirtualThreadPerTaskExecutor()` và các API virtual thread chuẩn như trên.

### 9.4. Kết quả dự kiến

~~~text
RAW_ROWS=10
ELIGIBLE_ROWS=9
ENRICHED_ROWS=9
TOTAL_SUM_CENTS=13500
TOTAL_COUNT=9
GROUPS=4
VIRTUAL_LOOKUPS=9
IO_LIMIT_RESPECTED=true
ACTIVE_IO_AFTER=0
GroupKey[tenantId=A, zone=NORTH, currency=USD]=Totals[sumCents=3000, count=2]
GroupKey[tenantId=A, zone=SOUTH, currency=USD]=Totals[sumCents=1500, count=3]
GroupKey[tenantId=B, zone=NORTH, currency=USD]=Totals[sumCents=7000, count=2]
GroupKey[tenantId=B, zone=SOUTH, currency=USD]=Totals[sumCents=2000, count=2]
CHECKS=PASS
~~~

Task completion order và `maxActiveIo` có thể thay đổi; output cố tình không in chúng. Chương trình thu Futures theo thứ tự submission rồi **sort GroupKey tường minh** để kết quả dễ kiểm tra.

### 9.5. Những gì chương trình thực sự chứng minh

- Đã thực hiện đúng 9 task trên virtual threads, không mất hoặc thêm record sau lọc.
- Semaphore giới hạn **vùng active I/O** ở tối đa 3 và trả mọi permit sau khi tác vụ xong.
- `Future.get()` cho phép nhận kết quả hoặc lỗi, có một **deadline chung** và hủy tasks còn chạy khi bước chờ thất bại.
- Aggregation diễn ra trên dữ liệu đã enrich bằng `groupingBy + reducing`, không cập nhật một `HashMap` chung từ nhiều virtual threads.
- `Math.addExact` kiểm soát overflow trong phép tính sum/count trên `long`.
- `CHECKS=PASS` là các assert của **fixture**, chưa phải Content QA học thuật STEP 6.

**Không được suy ra:** mọi network library đều unmount carrier, thực tế đạt một throughput cụ thể, đã có durable source snapshot, checkpoint, idempotent sink, transaction nhiều keys, watermark hoặc distributed ownership.

## 10. Áp dụng với HTTP client thật: blocking-style nhưng có hạn mức

Mẫu `Thread.sleep` ở mục 9 chỉ mô phỏng thời gian chờ. Trong hệ thật, enrichment có thể sử dụng Java `HttpClient` và `HttpClient.send` theo kiểu **blocking** bên trong một virtual thread.

### 10.1. Connect timeout và request timeout

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

final class RemoteLookup {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    String fetch(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(4))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException(
                    "Unexpected HTTP status: "
                            + response.statusCode());
        }
        return response.body();
    }
}
~~~

Code trên là một **thành phần độc lập minh họa HTTP**, không nằm trong `VirtualThreadEnrichmentExample.java`. Caller có trách nhiệm chọn URI hợp lệ, kiểm tra response schema, retry policy và giới hạn concurrency. `HttpClient` có thể được chia sẻ theo thiết kế của API thay vì tạo một client mới cho từng order; việc tạo client cho mỗi record có thể tốn connection/TLS resources.

Hai mốc thời gian khác nhau:

- `connectTimeout` giới hạn thời gian thiết lập kết nối trong phạm vi hợp đồng client.
- `HttpRequest.timeout` giới hạn thời gian xử lý request theo hợp đồng của `java.net.http`.

Thêm **deadline end-to-end** nếu logical operation còn phải chờ permit, parse JSON, join và ghi sink. Khi network call lỗi, exception cần được gắn `orderId,sourceCut,attempt` trong **log có kiểm soát dữ liệu nhạy cảm**, không chỉ in một stack trace rồi tiếp tục publish dữ liệu thiếu.

### 10.2. HTTP thành công không đồng nghĩa dữ liệu có thể dùng

Một response HTTP 200 vẫn có thể:

- Sai JSON schema, version hoặc field bắt buộc.
- Trả vùng/currency không nằm trong reference map hợp lệ.
- Mang revision cũ hơn record đã được xử lý.
- Trả cùng entity ID nhưng thuộc tenant khác.
- Có checksum hoặc business timestamp không phù hợp source cut.

Do đó pipeline nên:

1. Kiểm tra status/network timeout.
2. Parse và validate payload.
3. Kiểm tra id/version, tenant, reference data và policy.
4. Trả về **immutable enrichment value**.
5. Gộp với input theo **stable OrderKey**, không theo thứ tự task completion.
6. Đối soát đủ những records được yêu cầu enrichment.
7. Chỉ publish sau khi đáp ứng chất lượng đã định.

Tăng concurrency bằng virtual threads **không làm những kiểm tra trên bớt cần thiết**.

### 10.3. Các mã lỗi và retry

| Trạng thái | Cách tiếp cận thường gặp |
| --- | --- |
| 200 + dữ liệu hợp lệ | Chấp nhận, gắn reference version |
| 200 + schema bất hợp lệ | Reject/quarantine hoặc fail job theo contract |
| 400/401/403 | Thường là lỗi request/quyền, không retry mù quáng |
| 404 | Có thể là missing dimension hợp lệ hoặc lỗi; phải định nghĩa |
| 408/429/5xx | Có thể retry có giới hạn, tôn trọng `Retry-After` và deadline |
| Connect timeout | Quan sát trạng thái remote/pool, retry theo budget |
| Read/request timeout | Request có thể đã được remote xử lý; chú ý idempotency |
| Caller interrupted | Dừng tác vụ hợp tác, cleanup, không lén tiếp tục |
| Partial success 8/9 orders | Không tự gọi báo cáo đầy đủ nếu contract yêu cầu đủ 9 |

Mọi retry làm tăng tải lên remote. Khi remote quá tải, retry tức thời của nhiều virtual threads có thể tạo **retry storm**. Backoff, jitter, circuit breaker và admission limits quan trọng hơn việc có thể tạo thêm 100.000 threads.

### 10.4. Head-of-line blocking khi lấy Futures theo thứ tự submit

Ví dụ mục 9 lấy `Future` theo thứ tự gửi. Một request đầu tiên chậm có thể làm thread gọi `get` đợi lâu dù request gửi sau đã xong. Việc này **không tuần tự hóa công việc I/O đã submit**, nhưng gây head-of-line blocking ở **bước thu kết quả**.

Nếu muốn xử lý response theo thứ tự hoàn thành, dùng `ExecutorCompletionService` (hoặc một giải pháp async completion tương đương), rồi **gắn `OrderKey` và sequence** vào mỗi kết quả để join đúng record. Khi output yêu cầu thứ tự business deterministic, sắp kết quả theo khóa/thứ tự có thẩm quyền trước publication, không lấy completion order làm business order.

## 11. JDBC, connection pool và các thao tác blocking khác

### 11.1. Nhiều virtual threads không tạo thêm database connections

Giả sử database pool chỉ có 16 kết nối. Khi 500 virtual threads cùng gọi `dataSource.getConnection()`:

- Tối đa khoảng 16 truy vấn cùng sử dụng connection nếu pool cấp tối đa 16 (chưa xét reserved/khác pool).
- Những task khác chờ connection hoặc timeout theo cấu hình pool.
- CPU/database locks có thể thành nút nghẽn.
- Một transaction giữ connection quá lâu làm queue wait tăng.

Không tăng pool size lên 500 chỉ vì có 500 virtual threads. Sizing pool cần dựa trên năng lực database, query duration, transaction isolation và workload thật.

### 11.2. Mẫu JDBC với ownership của connection

~~~java
Connection connection = dataSource.getConnection();
try (connection;
     PreparedStatement statement = connection.prepareStatement(
             "SELECT region FROM reference_region WHERE id = ?")) {

    statement.setString(1, regionId);

    try (ResultSet rows = statement.executeQuery()) {
        if (!rows.next()) {
            throw new IllegalStateException(
                    "Unknown region");
        }
        return rows.getString(1);
    }
}
~~~

Đây là **đoạn code thuộc một method có kiểu trả về `String`** và các biến `dataSource,regionId` đã được cung cấp. Cần xử lý `SQLException` theo contract của method gọi. `try-with-resources` đảm bảo đóng `ResultSet`/`PreparedStatement`/`Connection` đúng cấu trúc (với pooled `Connection`, `close` thường trả kết nối về pool theo contract của DataSource).

**Không** truyền một `Connection` mutable chung giữa nhiều virtual threads và để họ cùng sử dụng không đồng bộ; connection/transaction thường gắn với ownership của một logical operation. Việc dùng `ThreadLocal<Connection>` khi có hàng nghìn virtual threads cũng dễ làm quản lý lifecycle khó hơn; truyền resource qua method/try-with-resources thường rõ ràng.

### 11.3. Tương thích với virtual threads tùy driver

Java 21 có các cơ chế chờ I/O được JDK hỗ trợ, nhưng JDBC driver có thể sử dụng synchronized/native paths hoặc blocking implementations khác nhau. Nên kiểm chứng:

- Driver và phiên bản cụ thể có blocking hiệu quả trên virtual threads không?
- `JFR jdk.VirtualThreadPinned` có phát hiện pinning đáng kể?
- Connection pool wait time có tăng?
- Có deadlock/transaction giữ connection quá lâu?
- Cancellation có được driver hỗ trợ thật không?
- Query timeout và socket/network timeout có hoạt động?
- Khi client timeout, remote query có thể vẫn đang chạy và giữ connection không?

Không dựa trên cảm giác “mã JDBC nhìn có vẻ giống HTTP” để khẳng định tất cả driver giải phóng carrier đúng cách.

### 11.4. Không giữ lock hoặc transaction quá lâu

Nếu một tác vụ vừa giữ lock nội bộ, vừa chờ một truy vấn SQL 30 giây, những task khác có thể bị chặn và transaction/connection có thể vượt SLA. Thiết kế nên giữ vùng critical section nhỏ; các cập nhật trạng thái sau I/O cần **version guard/CAS/transaction** để từ chối dữ liệu stale.

## 12. Batch processing: song song hóa thời gian chờ nhưng giữ tính đúng

Trong batch, các tác vụ enrichment thường độc lập theo record hoặc theo một khóa reference. Virtual threads có thể giúp gửi nhiều yêu cầu remote song song nhưng không làm thay đổi định nghĩa đầu ra.

### 12.1. Bước đúng về mặt dữ liệu

~~~text
Source snapshot / manifest
    -> parse + validate
    -> dedup / current revision selection
    -> filter eligible records
    -> bounded I/O fan-out via virtual threads
    -> validate response by stable OrderKey
    -> regroup / join / aggregate
    -> reconcile counts, sums, keys
    -> stage + atomic/versioned publish
~~~

**Không fan-out trước khi dedup** nếu bản ghi trùng sẽ tạo side effect hoặc làm API bị gọi vô ích, trừ khi contract nguồn/bước đó có lý do riêng. Khi có source partitions, phải biết record nào thuộc partition/cut nào trước khi merge results.

### 12.2. Nhận response theo khóa, không theo thứ tự hoàn thành

Nếu O02 gọi remote mất 300 ms còn O03 mất 20 ms, O03 có thể hoàn tất trước. Không ghép:

~~~text
input[0] + firstCompletedResponse
input[1] + secondCompletedResponse
~~~

nếu “first completed” không được định nghĩa tương ứng với input index. Nên trả về `EnrichedOrder(order,remoteData)` hoặc `Map<OrderKey,RemoteValue>`; kiểm tra response ID/tenant trùng với request.

Trong ví dụ mục 9, một `Future` được lưu theo thứ tự submit và chứa chính `Order`, nên ghép đúng nguồn. Trong production lớn, chọn completion queue có `OrderKey` để không bị head-of-line và không giữ toàn bộ Futures.

### 12.3. Chỉ công bố khi đủ dữ liệu bắt buộc

Giả sử có 9 đơn cần enrichment, remote trả 8 thành công và 1 timeout. Nếu contract báo cáo yêu cầu tất cả đơn CONFIRMED đã enrich, không được publish một báo cáo `count=8` mà dán nhãn FINAL cho source cut có 9 đơn.

Các policy có thể:

- **Fail whole batch:** không commit bản mới, giữ bản đã công bố.
- **Quarantine/dead letter:** chỉ dùng nếu business contract cho phép thiếu và có minh bạch counters.
- **Default/fallback:** chỉ khi reference value dự phòng được định nghĩa, versioned và có kiểm soát chất lượng.
- **Retry later/backfill:** giữ logical batch/run ID và source cut để kết quả không bị ghép lẫn.

Có thể lưu một ledger `expected=9, enriched=8, failed=1` và quality gate; đẳng thức đó chỉ giải thích lỗi, không tự biến báo cáo thiếu thành đúng.

### 12.4. CPU stage nên tách khỏi blocking stage khi cần

Sau khi HTTP/JDBC trả response, bước parse JSON lớn, join phức tạp hoặc aggregation nặng có thể bão hòa CPU. Virtual threads không tăng CPU. Có thể dùng một CPU-oriented executor/partition processing stage riêng với mức parallelism phù hợp, còn virtual threads phục vụ blocking calls. Đừng tạo hai trăm nghìn virtual tasks cho một phép toán CPU 100% rồi mong latency giảm tương ứng.

### 12.5. Kết quả có thể tái lập không chỉ nhờ virtual threads

Với cùng source cut và rule/reference version, việc đổi:

- số virtual threads;
- thứ tự response hoàn tất;
- mức Semaphore 3 → 8;
- số source partitions/worker instances;

không được làm đổi **business output** nếu phép tổng hợp và nguồn đúng. Nếu output thay, kiểm tra race, sử dụng completion order làm business order, nondeterministic predicate, missing/duplicate records hoặc floating-point merge order.

## 13. Streaming và micro-batch: virtual threads không phải streaming engine

Một pipeline streaming có thể xử lý mỗi micro-batch bằng virtual threads cho enrichment hoặc I/O sink, nhưng nó vẫn cần:

- **Source offsets và checkpoint** để biết đã xử lý đến đâu.
- **Keyed state** để giữ last revision và phần đóng góp hiện hành.
- **Window/timer/watermark** để xử lý event time.
- **Allowed lateness/correction** để sửa kết quả đã phát.
- **Backpressure** khi source nhanh hơn remote service.
- **Sink transaction/idempotency** để tránh phát trùng khi checkpoint lỗi.

### 13.1. Một micro-batch không tự là final snapshot

~~~text
Micro-batch 1: HCM +1000
Micro-batch 2: HCM +500
Current HCM = 1500
~~~

Nếu hai micro-batches đại diện **contributions mới, không trùng**, có thể cộng. Nếu micro-batch 2 là **ảnh current value HCM=500** sau correction, phép cộng sẽ sai. Virtual threads chỉ làm các I/O calls của từng batch có thể overlap, không quyết định records là delta hay snapshot.

### 13.2. Source replay và duplicate enrichment

Một stream at-least-once có thể phát lại E01 sau restart:

~~~text
Attempt 1: E01 -> remote enrichment -> sink ghi
Checkpoint nguồn chưa commit
Attempt 2: E01 -> remote enrichment -> sink ghi lần nữa
~~~

Nếu remote call là **read-only**, lặp lại có thể tốn chi phí nhưng chưa chắc gây side effect. Nếu remote call là `POST` tạo nghiệp vụ mới hoặc sink append một metric/event, replay có thể **nhân kết quả**. Cần stable event/operation ID, dedup/transaction và endpoint idempotency theo contract.

Một virtual thread bị hủy không có nghĩa request đã gửi trước đó được server rollback. Khi retry sau timeout, có thể nhận response muộn của cả hai attempts; dùng **revision/epoch/version guard** để chặn bản cũ.

### 13.3. Cửa sổ event time

Với window:

\[
W=[startInclusive,endExclusive),
\]

event được phân loại theo **event time** và business time zone, không phải theo thứ tự virtual threads hoàn tất. Một remote enrichment chậm có thể hoàn tất sau watermark; cần cách định nghĩa khi nào event được tính, khi nào phát PRELIMINARY/FINAL và khi nào correction.

Ví dụ event O01 có `eventTime=10:03` nhưng request enrichment xong lúc 10:12; nếu window là 10:00–10:10, không được tự đưa O01 sang window 10:10–10:20 chỉ vì **processing completion time**.

### 13.4. Backpressure theo remote latency

Nếu stream nhận 1.000 events/s nhưng remote API chỉ xử lý 200 requests/s, hàng đợi sẽ tăng khoảng theo chênh lệch nếu không có rate regulation. Virtual threads có thể khiến queueing ẩn dưới hàng nghìn tasks đang chờ. Cần:

- Giới hạn number of admitted/in-flight tasks.
- Bound queue và pause/slow source intake theo engine.
- Batch/key-cache enrichment nếu semantics cho phép.
- Circuit breaker hoặc fallback có audit khi remote lỗi.
- Theo dõi queue age/consumer lag để phát hiện mất SLA.

Không để **stream lag** tăng vô hạn rồi giả hệ ổn vì CPU vẫn thấp.

### 13.5. Không đưa mutable state dùng chung vào các virtual threads

~~~java
// Sai nếu mỗi task đồng thời cập nhật HashMap chung.
Map<String, Long> totals = new HashMap<>();
for (Order order : orders) {
    Thread.startVirtualThread(() ->
            totals.merge(
                    order.region(), order.amountCents(),
                    Long::sum));
}
~~~

`HashMap` không được bảo vệ cho concurrent writes và đoạn trên cũng không `join` các threads. Dùng **immutable results/Futures** rồi gom trong một stage có ownership rõ, hoặc một state backend/collector/concurrent map theo đúng consistency semantics. `ConcurrentHashMap` làm một số atomic operations an toàn nhưng không tự tạo transaction snapshot/offset checkpoint trên toàn map.

## 14. Xử lý phân tán: carrier chỉ tồn tại bên trong một JVM

Một cụm processing có 10 workers; mỗi worker có carrier threads và các virtual tasks của JVM riêng. Virtual threads **không tự chuyển task qua node, không tạo phân hoạch nguồn và không điều phối distributed state**.

### 14.1. Cần bảo vệ source partition ownership

Giả sử worker A nhận P0, worker B nhận P1. Nếu A timeout và coordinator giao lại P0 cho C, cả A và C có thể đã gửi remote requests. Cần:

- Logical partition/run/sourceCut ID.
- Owner epoch/lease với cơ chế fencing khi commit.
- Chọn **một committed partial cho mỗi partition logic**.
- Cùng reference/rule version cho những partial được merge.
- Source manifest kiểm chứng không thiếu hoặc double-count.
- Idempotent sink và checkpoint/replay phù hợp.

**Một virtual thread hoàn tất task không chứng minh worker còn quyền công bố.**

### 14.2. Retry partial không được cộng hai lần

~~~text
P0 attempt-A => Totals(sum=5000,count=4)
P0 attempt-B => Totals(sum=5000,count=4)
~~~

Nếu aggregator cộng cả hai thì P0 bị nhân đôi. Phép cộng `Totals::plus` là associative, nhưng **không idempotent**. Coordinator phải chọn một partial có thẩm quyền; retry của cùng logical partition không phải đóng góp mới.

### 14.3. Distributed join và external enrichment

Một order có thể join với nhiều bản reference theo key/cửa sổ:

- Chọn revision đúng của entity trước khi enrich.
- Chốt version/as-of của reference data, nếu các workers gọi remote service ở những thời điểm khác nhau.
- Phân biệt missing reference hợp lệ với lỗi HTTP/network.
- Nếu reference tier/region đổi trong lúc job chạy, các workers có thể nhận **phiên bản khác nhau**; phải pin reference snapshot/temporal join policy.
- Đưa `OrderKey`, `sourceCut`, `referenceVersion` vào kết quả để kiểm tra độc lập khỏi task completion order.
- Đối soát cardinality sau join: một đơn có thể nở thành nhiều rows khi join 1:N, không tự tính là nhiều đơn.

### 14.4. Fencing writer sau khi mất lease

Worker A có epoch 41 bị pause. B tiếp quản với epoch 42 và commit v2. A tỉnh lại, các virtual threads của A vẫn có thể trả response và cố ghi v1. Chặn ở **commit boundary** bằng epoch/version guard hoặc transaction có điều kiện; chỉ check “worker còn sống” trong scheduler dashboard không đủ.

### 14.5. Scale node và virtual threads là hai tầng điều tiết

- **Số node:** quyết định tổng CPU/network/memory và các source partitions đang được sở hữu.
- **Carrier scheduling trong một node:** quản lý cách virtual threads được chạy.
- **In-flight API quota toàn cụm:** có thể cần distributed rate limiter, không chỉ Semaphore cục bộ.
- **DB pool/connections:** có thể có giới hạn **mỗi node** và giới hạn **toàn database**.
- **Sink commit:** cần đúng một kết quả có thẩm quyền dù nhiều attempts.

Nếu mỗi node tự cho 100 RPC đang chạy và scale 5→20 nodes, downstream có thể từ 500 lên 2.000 concurrent RPC. **Semaphore cục bộ không bảo vệ quota toàn hệ** nếu không phối hợp với global rate/connection limits.

## 15. Quan sát vận hành: đo bottleneck thay vì chỉ đếm threads

Virtual threads có thể làm CPU utilization nhìn khá thấp trong khi queue đang kéo dài, database pool hết connection hoặc một dịch vụ bị 429. Monitoring nên mô tả **tác vụ logic và tài nguyên thật**, không chỉ số object `Thread`.

### 15.1. Metrics cần thiết

| Nhóm | Metric gợi ý | Câu hỏi |
| --- | --- | --- |
| **Admission** | `admitted_tasks`, `rejected_tasks` | Có nhận vượt khả năng không? |
| **Backpressure** | `in_flight_tasks`, `queue_depth`, `queue_age_p95` | Producer có bị điều tiết đúng không? |
| **I/O capacity** | `active_remote_requests`, `semaphore_wait_time` | Permit có là nút nghẽn? |
| **Network** | `connect_timeout_count`, `request_timeout_count` | Lỗi mạng ở giai đoạn nào? |
| **Remote API** | `http_status_429/5xx`, `retry_attempts` | Có overload hoặc retry storm không? |
| **Database** | `pool_active`, `pool_pending`, `pool_timeout` | Có thiếu kết nối? |
| **Latency** | `end_to_end_p95/p99`, `remote_latency_p95/p99` | Latency đến từ queue hay remote? |
| **Cancellation** | `cancel_requested`, `interrupted_tasks`, `unfinished_tasks` | Task có dừng khi hết deadline? |
| **Virtual threads** | `virtual_tasks_started/completed/failed` | Có rò nhiệm vụ chưa xong? |
| **Pinning** | JFR `jdk.VirtualThreadPinned` durations/count | Carrier có bị giữ bởi I/O trong monitor/native? |
| **Resources** | Heap, GC, open file descriptors, CPU | Chỗ nào bị giới hạn? |
| **Correctness** | `expected/enriched/failed`, `sum_diff`, `count_diff` | Output có thiếu hoặc nhân đôi? |
| **Publication** | `source_cut`, `result_version`, `commit_success` | Đã commit đúng bản chưa? |
| **Streaming** | `source_lag`, `watermark_lag`, `late_corrections` | Data lỡ window hoặc chờ quá lâu? |

Tách **queue-wait time** khỏi **active I/O time** rất quan trọng. Nếu request mất 3 giây nhưng trong đó 2,5 giây chờ permit, tăng số virtual threads không làm API trả lời nhanh hơn; nó chỉ giữ thêm tác vụ đang đợi.

### 15.2. Trace theo logical operation, không theo carrier

Một virtual thread có thể được mount trên carrier này rồi carrier khác. Không dùng carrier thread ID làm business key, partition ID, request ID hoặc idempotency key.

Các trường truy vết nên gồm:

~~~text
traceId
logicalOperationId / eventId
tenantId (nếu được phép ghi log)
sourceCut / sourcePartition / sourceOffset
orderId hoặc safe-hash thay thế theo chính sách
attemptId
remoteEndpoint / referenceVersion
deadline / latency / status
resultVersion / publicationId
~~~

Giữ cardinality lớn trong logs/traces có kiểm soát, **không gắn `orderId` vào label của metric cho mọi request**. Ghi thông tin nhạy cảm và response bodies phải tuân thủ chính sách bảo mật của hệ thống.

### 15.3. Thread dump và JFR

Trong hệ có nhiều virtual threads, thread dump theo kiểu cũ có thể không phải cách hiệu quả nhất để hiểu mọi tác vụ. Kết hợp JFR/virtual-thread diagnostics với:

- Stack traces của tác vụ chậm và exception causes.
- Số active requests/queue depth/remote pool wait.
- Các điểm `synchronized` giữ monitor khi đang block trong Java 21.
- Thời gian GC, CPU utilization, allocation.
- Tần suất và thời lượng pinning đủ gây ảnh hưởng.

**Không chỉ nhìn một con số “1 triệu virtual threads được tạo” rồi kết luận hệ thống tốt.** Nếu 900.000 tác vụ đã bị timeout hoặc đang xếp hàng không tiến triển, throughput và tính đúng có thể kém.

## 16. Thiết kế thử nghiệm hiệu năng đúng

### 16.1. Không dùng `Thread.sleep` làm benchmark network

`Thread.sleep(40)` hữu ích để mô phỏng một tác vụ đang chờ và xác minh cancellation/permit; nó không đo:

- Connection establishment/TLS handshake.
- HTTP/2 multiplexing hoặc keep-alive reuse.
- Network bandwidth, packet loss, retransmission.
- Remote CPU/quota/rate limits.
- JDBC connection acquisition/query/transaction.
- Serialization, payload sizes hoặc socket buffer pressure.

Muốn kết luận production, phải đo bằng **client/driver thật**, trên một remote endpoint có điều kiện tương đương và được phép load test.

### 16.2. Quy trình so sánh

So ba cấu hình:

1. Blocking calls trên platform-thread executor có mức concurrency giới hạn.
2. Blocking calls trên virtual-thread-per-task executor, cùng **giới hạn remote concurrency**.
3. Nếu hệ thống có non-blocking/reactive client, so một cấu hình reactive tương đương.

Giữ nhất quán:

- Bộ input, source cut và expected outputs.
- Remote endpoint, connection pool, timeout và retry policy.
- Giới hạn remote concurrency/rate và payload.
- Máy/JDK/runtime, CPU/memory limit.
- Warmup và nhiều lần đo.
- Backpressure, queueing và thời gian đo ổn định.

Thu thập throughput, p50/p95/p99 latency, CPU, heap/GC, open connections, pool wait, errors, 429 và kết quả đối soát. **Chỉ so wall-clock time khi correctness và failure semantics tương đương**.

### 16.3. Dấu hiệu nên giảm concurrency

- `remoteLatency_p99` tăng nhanh khi tăng in-flight.
- HTTP 429/503, DB pool timeout hoặc connection reset xuất hiện nhiều.
- Throughput không tăng nhưng outstanding requests/heap tiếp tục tăng.
- GC pause tăng vì một số lượng lớn tasks giữ payload/buffers.
- Queue age vượt SLA hoặc source lag tăng.
- JFR cho thấy carrier bị pin lâu khiến nhiều virtual tasks không tiến triển.
- Timeout dẫn đến retry storm và tăng tải thêm.

Concurrency tối ưu có thể nhỏ hơn nhiều số virtual threads JVM có thể tạo. Sizing là bài toán **end-to-end**, không phải đua tạo threads.

### 16.4. ThreadLocal và context propagation

Virtual threads hỗ trợ `ThreadLocal`, nhưng nếu ứng dụng tạo rất nhiều virtual threads và mỗi thread lưu context/payload lớn, memory có thể tăng đáng kể.

- Hạn chế cache lớn gắn vào `ThreadLocal` trên một virtual thread dùng một lần.
- Không giả context của caller tự được truyền đúng qua mọi executor boundary.
- Kiểm tra cách truyền tracing/security context theo thư viện/framework đang dùng.
- Không lưu `Connection` hoặc transaction state vào ThreadLocal rồi quên cleanup.
- Khi dùng `InheritableThreadLocal` hoặc cơ chế inheritance của builder, phải cân nhắc dữ liệu nào **được phép thừa kế**, lifecycle và security boundary.

`ScopedValue` trong Java 21 là API preview, không dùng làm giải pháp mặc định ổn định của bài. Truyền immutable request context rõ ràng qua parameters/records vẫn là thiết kế đơn giản và dễ kiểm thử.

## 17. Ma trận kiểm thử virtual threads và tính đúng pipeline

| Tình huống | Điều kiện PASS |
| --- | --- |
| Chạy trên JDK 21 | Các API virtual thread compile không cần preview |
| Gọi `Thread.startVirtualThread` | `isVirtual()==true` trong task |
| `Executors.newVirtualThreadPerTaskExecutor` | Mỗi submitted task chạy trên virtual thread |
| Task hoàn tất thành công | `Future.get` trả đúng value |
| Task ném exception | `Future.get` báo `ExecutionException`, không mất lỗi |
| Caller chờ bị interrupt | Không nuốt interruption, cleanup đúng |
| Timeout của `Future.get` | Không coi task remote chắc chắn đã dừng |
| `cancel(true)` trên sleep/interruption | Task hợp tác dừng, trả permit |
| Driver không hợp tác cancel | Có request timeout/alert, không treo vô hạn ngoài policy |
| Kết quả `main` mẫu | 10 input, 9 enriched, sum 13500, count 9 |
| Đơn amount=0 | Count tăng 1, sum tăng 0 |
| Đơn CANCELED | Không xuất hiện trong revenue CONFIRMED |
| Enrichment vùng HCM/HN | SOUTH/NORTH đúng reference |
| Source có duplicate `(tenant,orderId)` | Preflight/dedup/validation chặn |
| Remote trả wrong order ID/tenant | Không join sang entity sai |
| Remote trả vùng không hợp lệ | Fail/quarantine theo contract |
| Semaphore 3 permits | Không quá 3 active I/O |
| Exception xảy ra trong vùng có permit | Permit được trả qua `finally` |
| Producer submit quá nhanh | Bounded admission/queue có backpressure |
| Một triệu Futures | Không giữ toàn bộ trong RAM; bounded completion |
| HTTP 429/503 | Retry có budget/backoff/rate limit |
| HTTP 400/401 | Không retry vô điều kiện |
| Request/connection timeout | Được phân biệt và giám sát |
| Lost ACK sau side effect | Stable idempotency key ngăn duplicate |
| Synchronized + I/O trong Java 21 | Có test/JFR pinning và xử lý khi cần |
| Blocking trong native library | Kiểm chứng tính tương thích runtime |
| JDBC pool nhỏ | Pending tasks không biến thành database overload |
| CPU-heavy work | Không kỳ vọng tăng tốc chỉ vì nhiều virtual threads |
| `parallelStream` làm blocking RPC | Không dùng làm virtual-thread executor trá hình |
| Completion order thay đổi | Business output theo key/source sequence vẫn đúng |
| Source partition P2 thiếu | Source manifest gate FAIL |
| Retry cùng source partition | Không merge hai committed partials |
| Worker cũ mất lease | Fencing chặn commit cũ |
| Stream at-least-once replay event | Dedup/checkpoint/sink idempotency đúng |
| Event time thuộc window trước nhưng enrich xong muộn | Không tự chuyển sang window sau |
| Late correction sau FINAL | Result version/side output theo policy |
| Consumer đọc output | Không thấy bản staging/partial chưa commit |
| ThreadLocal quá lớn | Memory/GC và lifecycle được theo dõi |
| `ExecutorService.close` với tasks kẹt | Không giả close là timeout; driver có timeout |
| Scale nhiều nodes | Global remote concurrency/rate quota không vượt |

### 17.1. Các bất biến cần kiểm

**Bảo toàn số lượng (sau validation/filter):**

\[
ExpectedEligible=EnrichedSuccess+EnrichedFailed+EnrichedPending.
\]

Nếu contract yêu cầu hoàn tất đầy đủ trước công bố:

\[
EnrichedFailed=0,\quad EnrichedPending=0.
\]

**Bảo toàn grain và khóa:**

- Mỗi `OrderKey` cần enrichment xuất hiện tối đa một lần trong kết quả đã commit của cùng source cut/revision.
- Không ghép response của O02 vào O03 chỉ vì O03 hoàn tất trước.
- Mỗi current-state order chỉ đóng góp một lần cho `(sum,count)` theo output grain.

**Bảo toàn tài nguyên:**

- Số permit đang giữ không âm và không vượt limit.
- Sau khi toàn bộ tasks kết thúc/cancel hợp tác, `activeIo=0`.
- Every acquired permit được release đúng một lần, không leak sau exception.

**Bảo toàn công bố:**

- Một logical result version chỉ được commit theo cơ chế có thẩm quyền.
- Attempt cũ/replay không nhân side effects hay ghi đè version mới.
- Source manifest đầy đủ; sums/counts theo group được kiểm chứng trước publish.

## 18. Fault injection: những lỗi phải thử chứ không chỉ mô phỏng chờ

### 18.1. Network timeout sau khi server đã xử lý

Tạo response bị trì hoãn đến sau client timeout, trong khi remote đã thực hiện side effect.

**Kỳ vọng:** retry dùng **cùng idempotency key** nếu endpoint hỗ trợ; nếu không, dùng giao thức kiểm tra trạng thái giao dịch và ngăn thao tác lặp nghiệp vụ. Không coi `cancel(true)` là rollback server.

### 18.2. Một request rất chậm trong nhóm

Một trong 9 requests mất 10 giây, những request còn lại dưới 100 ms; deadline toàn job 5 giây.

**Kỳ vọng:** timeout được báo; các Futures chưa hoàn tất bị yêu cầu cancel; permit/connection được cleanup khi task hợp tác; **không publish 8/9** nếu contract yêu cầu 9/9. Hãy thử cả cách thu theo submit order và completion order.

### 18.3. Remote trả 429 khi tăng concurrency

Tăng mức `Semaphore` từ 3 lên 200, khiến remote rate limit.

**Kỳ vọng:** circuit breaker/rate limiter/retry budget phản ứng; throughput không bị đo sai vì số virtual threads lớn hơn; hệ thống không sinh retry storm.

### 18.4. Task lỗi sau khi đã lấy permit

Cho `enrich` ném exception sau `activeIo.incrementAndGet()`.

**Kỳ vọng:** `finally` làm `activeIo.decrementAndGet()` và `capacity.release()`; Future chuyển lỗi lên caller, batch không âm thầm thành công.

### 18.5. Pinning do giữ monitor khi chờ

Chèn chờ I/O dài bên trong `synchronized` trên JDK 21 với nhiều concurrent virtual threads.

**Kỳ vọng:** quan sát JFR/trace pinning và carrier saturation nếu workload đủ làm lộ vấn đề. Sửa bằng giảm thời gian giữ monitor, tách I/O khỏi critical section hoặc cơ chế lock phù hợp, và dùng version guard cho state stale.

### 18.6. JDBC pool exhaustion

Pool có 10 connections; tăng virtual-thread concurrency lên 500.

**Kỳ vọng:** có admission/pool timeout và xử lý overload; query không tăng hiệu quả vô hạn; không leak connection; không giữ transaction mở khi caller đã timeout.

### 18.7. Worker bị thay quyền

Worker A source epoch 41 bị pause, B epoch 42 tiếp quản và commit; A tỉnh lại với các tasks đã nhận response.

**Kỳ vọng:** commit authority từ chối A, không overwrite v2 của B; local task success không đồng nghĩa permission còn hiệu lực.

### 18.8. Streaming replay và late event

Lặp lại một event sau checkpoint failure; sau đó đưa event-time cũ đến muộn khi window đã phát FINAL.

**Kỳ vọng:** không double-count replay, correction theo event time/allowed lateness, chỉ công bố version nhất quán. Virtual threads không thay những quy tắc này.

## 19. Bài tập có đáp án

### 19.1. Virtual thread có làm remote API phản hồi nhanh hơn?

**Đáp án:** Không trực tiếp. Nó có thể làm nhiều tác vụ chờ I/O cùng tiến triển với ít platform threads hơn, tăng throughput khi remote còn khả năng xử lý. Latency của một RPC chủ yếu do remote/network/queue và chính sách tải quyết định.

### 19.2. Có 8 CPU cores và 10.000 yêu cầu đang chờ mạng; có cần 10.000 platform threads?

**Đáp án:** Không. Virtual threads có thể đại diện nhiều tasks chờ trong khi JVM dùng ít carrier threads hơn. Tuy vậy vẫn phải giới hạn outstanding remote requests, connections, memory và rate.

### 19.3. Tại sao dùng `newVirtualThreadPerTaskExecutor` thay vì pool 8 virtual threads?

**Đáp án:** Virtual thread được thiết kế **theo task**, không giữ một số ít virtual threads để tái sử dụng như platform-thread workers. Nếu cần hạn chế external RPC concurrency, dùng Semaphore/connection pool/admission policy riêng.

### 19.4. Chỉ Semaphore bên trong task đã đủ backpressure chưa?

**Đáp án:** Chưa. Nó giới hạn số tác vụ **đang giữ permit**, nhưng producer vẫn có thể submit một triệu Futures/virtual threads đang chờ. Cần bounded admission trước khi submit và thu/giải phóng Futures trong cửa sổ giới hạn.

### 19.5. `Future.get(2,SECONDS)` timeout có chứng minh server chưa làm gì không?

**Đáp án:** Không. Client chỉ biết kết quả chưa về đúng hạn. Server có thể đã xử lý và response bị mất/trễ. Với side effects, cần idempotency key hoặc giao thức kiểm tra trạng thái trước retry.

### 19.6. Vì sao Java 21 cần chú ý I/O bên trong `synchronized`?

**Đáp án:** Trên JDK 21, virtual thread có thể bị pin vào carrier khi thực hiện blocking trong monitor. Carrier bị giữ trong lúc chờ, giảm khả năng scale. Giữ critical section ngắn; kiểm thử pinning với đúng JDK và driver.

### 19.7. Chuyển `synchronized` sang `ReentrantLock` có giải quyết mọi vấn đề không?

**Đáp án:** Không. Nó có thể tránh một nguyên nhân pinning của Java 21 trong trường hợp phù hợp, nhưng lock dài vẫn gây contention, stale state và deadlock. Nên tách I/O khỏi lock nếu có thể và kiểm tra version/epoch trước khi áp kết quả.

### 19.8. Dùng `parallelStream().map(this::httpCall)` có tương đương virtual threads không?

**Đáp án:** Không. Parallel stream dùng cơ chế parallel processing của Stream API, không tự tạo virtual thread cho mỗi element. Với blocking I/O nhiều, cần thiết kế executor/concurrency limit/timeouts riêng.

### 19.9. O03 bằng 0 cents có cần tính là đơn?

**Đáp án:** Có nếu status CONFIRMED và nghiệp vụ đếm mọi đơn hợp lệ. Mã mẫu cho `TOTAL_COUNT=9`, bao gồm O03, trong khi `TOTAL_SUM_CENTS=13500`.

### 19.10. Remote có 16 DB connections, tạo 1.000 virtual threads sẽ chạy 1.000 SQL queries ngay chứ?

**Đáp án:** Không. Connection pool và năng lực database vẫn là bottleneck. Nhiều task sẽ chờ connection; cần pool/admission sizing và timeout, không tăng số kết nối vô điều kiện.

### 19.11. Enrichment của O02 hoàn tất sau O03; có được gắn response O03 vào O02?

**Đáp án:** Không. Phải join theo `OrderKey`/request ID, hoặc duy trì ánh xạ Future→Order/Result; completion order không phải identity/order nghiệp vụ.

### 19.12. Vì sao một batch 8/9 enrichment thành công chưa được gọi FINAL?

**Đáp án:** Nếu contract yêu cầu cả 9 đơn phải enrich, còn 1 đơn timeout là dữ liệu thiếu. Cần fail, retry có kiểm soát, quarantine hoặc fallback được cho phép; không âm thầm publish `count=8`.

### 19.13. Tại sao virtual threads không cung cấp exactly-once?

**Đáp án:** Exactly-once end-to-end phụ thuộc source offsets, state checkpoint, dedup/idempotency, sink transaction, commit protocol và consumer. Thread scheduling không quyết định sự kiện phát lại hoặc side effect có bị nhân đôi.

### 19.14. Late event có eventTime 10:03 nhưng enrichment hoàn tất lúc 10:12 thuộc window nào?

**Đáp án:** Theo event-time window `[10:00,10:10)` nó thuộc window 10:00–10:10. Cách chấp nhận correction hay side-output phụ thuộc watermark/allowed lateness, không phụ thuộc lúc virtual thread hoàn tất.

### 19.15. Khi nào có thể giữ platform threads hoặc reactive?

**Đáp án:** Khi công việc CPU-bound với số tác vụ nhỏ, platform-thread pool có thể đủ. Nếu toàn bộ stack reactive/non-blocking đã vận hành hiệu quả và có backpressure đúng, không cần chuyển đổi chỉ vì virtual threads mới. Lựa chọn dựa trên API, workload, latency, tài nguyên và chi phí vận hành.

## 20. Checklist triển khai virtual threads cho DATA_PROCESSING

Trước khi vận hành, hãy trả lời:

- **Phiên bản:** Runtime thực sự là Java 21+? Có nhầm API preview với stable API không?
- **Workload:** Tác vụ chủ yếu chờ I/O hay CPU-bound?
- **Driver/client:** Blocking calls có tương thích với virtual threads theo runtime/driver thật không?
- **Pinning:** Có blocking trong `synchronized` hoặc native calls của JDK 21 không?
- **Ownership:** Một task đại diện record/request nào, có stable logical operation ID không?
- **Source:** Input đã validate, dedup, chọn current revision và chốt source cut chưa?
- **Join:** Remote response được ghép đúng `OrderKey`, không theo completion order?
- **Admission:** Có giới hạn tasks chưa hoàn tất trước khi submit không?
- **Capacity:** Có giới hạn active connections/RPCs và rate limit toàn cụm không?
- **Timeout:** Connect, request, queue wait và global deadline được thiết kế thế nào?
- **Cancellation:** Task hợp tác interruption, `finally` trả permit/connection không?
- **Retry:** Có budget, backoff/jitter, circuit breaker và stable idempotency key?
- **Failures:** `Future.get()` có nhận lỗi, không âm thầm bỏ một số rows không?
- **Numerics:** Sum/count, amount=0, overflow, currency và grouping grain có đúng không?
- **Parallelism:** CPU-heavy stages có executor/parallelism phù hợp thay vì fan-out vô hạn?
- **Memory:** Có loại bỏ Futures đã hoàn tất, kiểm soát ThreadLocal, heap/GC và queue depth?
- **Streaming:** Source offset, checkpoint, watermark, late correction, state TTL có hợp đồng?
- **Distributed:** Partition ownership, retry partial, fencing và manifest coverage được kiểm chứng?
- **Publication:** Sink có version/commit marker/idempotency và quality gate trước FINAL?
- **Observability:** Có active I/O, queue wait, JFR pinning, 429, timeout, p95/p99, error/lag metrics?
- **Testing:** Có fault injection cho timeout, cancel, pool exhaustion, lost ACK, replay, stale writer?
- **Performance:** Đã benchmark cùng workload và đối soát kết quả trước khi so throughput?

**Kết luận:** **Luồng ảo Java 21** giúp dùng phong cách code **blocking dễ đọc** cho một lượng lớn tác vụ **đang chờ I/O**, với khả năng JVM nhường carrier platform thread trong nhiều thao tác chờ được hỗ trợ. Đó là một cải tiến quan trọng cho những bước như HTTP/JDBC enrichment hoặc đọc/ghi I/O song song, nhưng **không thay CPU, connection pool, quota, timeout, backpressure, checkpoint hay sink transaction**. Trong **DATA_PROCESSING**, hãy dùng virtual threads như một **cơ chế thực thi**, đồng thời giữ bất biến về **source cut, grain, dedup, kết quả đúng theo key, quality gate và công bố có thẩm quyền**. Chỉ khi cả hai phần — **điều tiết tài nguyên** và **đúng dữ liệu** — được kiểm chứng thì pipeline mới có thể mở rộng an toàn.
