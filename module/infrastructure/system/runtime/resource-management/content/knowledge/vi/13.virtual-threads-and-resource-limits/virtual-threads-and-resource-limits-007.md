# Tương tác với native call, thư viện blocking và driver

Virtual thread giúp ứng dụng Java biểu diễn nhiều tác vụ đồng thời với chi phí thấp hơn platform thread. Khi một virtual thread chờ ở các API blocking được JVM hỗ trợ, runtime thường có thể unmount virtual thread khỏi carrier platform thread để carrier chạy tác vụ khác. Cơ chế này giúp một số workload I/O-bound mở rộng tốt hơn mà không cần một native OS thread cho mỗi tác vụ.

Tuy nhiên, virtual thread không thể giải phóng carrier trong mọi tình huống. Khi đang thực thi native method hoặc gọi native function qua Foreign Function & Memory API, virtual thread phải tiếp tục gắn với carrier trong thời gian native call. Nếu native code chờ I/O, khóa nội bộ hoặc một tài nguyên bên ngoài, carrier có thể bị giữ trong suốt thời gian chờ. Đây là một nguồn pinning quan trọng cần đánh giá khi dùng virtual thread với thư viện native, driver và API blocking.

Tương tác với thư viện blocking còn có nhiều giới hạn khác: API có thể không hỗ trợ interrupt, giữ thread-local state của OS, yêu cầu thread affinity, giữ connection hoặc native buffer lâu hơn dự kiến. Một ứng dụng có thể tạo hàng chục nghìn virtual thread nhưng vẫn bị giới hạn bởi số carrier, CPU, native call slot, file descriptor, socket, connection pool và bộ nhớ native.

Bài học này giải thích cách virtual thread tương tác với native call, thư viện blocking và driver; cách nhận diện carrier pinning; cách giới hạn concurrency và quản lý ownership; cùng các công cụ chẩn đoán và hướng xử lý trong JVM/container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích quan hệ giữa virtual thread, carrier platform thread và native OS thread.
- Phân biệt blocking có thể unmount với native call giữ carrier.
- Nhận diện pinning do native/foreign call và khác biệt của synchronized giữa các phiên bản JDK.
- Đánh giá driver JDBC, thư viện JNI/FFM và API blocking theo hành vi thực tế.
- Hiểu thread affinity, native thread-local state và giới hạn của việc chuyển carrier.
- Giới hạn số native call, connection và tài nguyên downstream bằng semaphore, pool và admission control.
- Thiết kế timeout, cancellation, interruption và cleanup cho native operation.
- Dùng JFR, thread dump, log và metrics để xác định carrier bị giữ.
- Chọn giữa virtual thread, platform-thread executor và API asynchronous dựa trên hợp đồng thư viện.

## 1. Virtual thread chạy trên carrier như thế nào?

Virtual thread là một thread Java được JVM scheduler lập lịch trên một platform thread gọi là carrier. Carrier là thread thực sự được hệ điều hành lập lịch lên CPU. Nhiều virtual thread có thể lần lượt sử dụng cùng một carrier.

Khi virtual thread thực hiện một thao tác blocking mà runtime hỗ trợ, JVM có thể tạm unmount virtual thread khỏi carrier. Carrier sau đó chạy virtual thread khác. Khi thao tác chờ hoàn tất, virtual thread trở lại trạng thái runnable và được scheduler gắn lên một carrier khi có năng lực.

Mô hình khái quát:

~~~mermaid
flowchart TD
    A[Virtual thread A] --> C[Carrier platform thread]
    B[Virtual thread B] --> C
    D[Virtual thread C] --> E[Carrier platform thread khác]
    C --> F[Native OS thread]
    E --> G[Native OS thread khác]
    F --> H[OS scheduler và CPU]
    G --> H
~~~

Virtual thread không có một OS thread riêng gắn cố định trong suốt vòng đời. Nó có thể chạy trên carrier này, unmount khi chờ và tiếp tục trên carrier khác sau đó.

Điều này tạo ra một khác biệt quan trọng: code không được giả định rằng mọi lần thực thi của cùng một virtual thread luôn diễn ra trên cùng native thread. Thư viện dựa vào thread-local state của OS hoặc yêu cầu thread affinity cần được kiểm tra kỹ.

### Blocking không đồng nghĩa với pinning

Có ba tình huống cần phân biệt:

1. **Blocking có thể unmount:** virtual thread chờ qua API được runtime hỗ trợ. Carrier được giải phóng để chạy virtual thread khác.
2. **Pinned blocking:** virtual thread bị giữ trên carrier trong khi chờ. Carrier không thể chạy virtual thread khác cho đến khi vùng pinning kết thúc.
3. **CPU-bound execution:** virtual thread đang thực hiện tính toán trên carrier. Không có blocking để unmount; carrier vẫn bận vì đang chạy code.

Một thread dump cho thấy virtual thread đang chờ chưa đủ để kết luận carrier bị pin. Cần biết nó chờ ở API nào và có sự kiện pinning hay không.

## 2. Native call giữ carrier

Khi virtual thread gọi một native method qua JNI hoặc gọi native function qua Foreign Function & Memory API, JVM không thể tạm dừng native stack tùy ý rồi chuyển phần thực thi đó sang carrier khác. Trong thời gian native call đang chạy, virtual thread tiếp tục gắn với carrier.

Ví dụ minh họa JNI:

~~~java
public final class NativeCrypto {
    public native byte[] encrypt(byte[] input);
}

byte[] result = nativeCrypto.encrypt(payload);
~~~

Nếu encrypt chạy nhanh, việc giữ carrier có thể không đáng kể. Nếu native code thực hiện I/O blocking, chờ khóa native, gọi thiết bị hoặc chờ một dịch vụ bên ngoài trong thời gian dài, carrier bị giữ lâu hơn dự kiến.

Điều tương tự có thể xảy ra với native downcall qua FFM:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment input = arena.allocateFrom(payload);
    MemorySegment output = invokeNativeFunction(input);
    consume(output);
}
~~~

Ví dụ chỉ minh họa lifetime của segment và lời gọi native; cách tạo Linker, FunctionDescriptor và MethodHandle phụ thuộc API cụ thể. Trong khi downcall đang chạy, virtual thread không thể unmount khỏi carrier như ở một số Java blocking API.

### Native call không nhất thiết gây vấn đề

Một native method ngắn, không blocking và có thời gian thực thi ổn định có thể phù hợp với virtual thread. Rủi ro tăng khi native call:

- Có thời gian thực thi dài hoặc không có giới hạn.
- Chờ socket, file, thiết bị hoặc lock native.
- Gọi API bên ngoài có latency biến động.
- Giữ native mutex trong khi chờ.
- Thực hiện callback hoặc chờ một thread khác.
- Cấp phát native memory lớn theo số tác vụ đồng thời.
- Có thể treo hoặc không phản ứng với interrupt.

Cần đo thời gian native call và số carrier bị giữ trong workload thực tế. Không nên loại bỏ mọi native library chỉ vì nó có JNI; cần hiểu call path, thời gian và khả năng blocking.

## 3. Pinning do synchronized và khác biệt JDK

Trong các phiên bản JDK 21 đến JDK 23, virtual thread có thể bị pin khi blocking trong một synchronized block hoặc synchronized method. Nếu virtual thread cần chờ monitor trong lúc vẫn giữ carrier theo implementation của các phiên bản này, carrier không thể chạy virtual thread khác.

Ví dụ có rủi ro trên JDK 21–23:

~~~java
synchronized (nativeLock) {
    return nativeLibrary.readFromDevice();
}
~~~

Nếu readFromDevice gọi native code hoặc block trong khi monitor đang được giữ, carrier có thể bị pin trong thời gian dài.

Từ JDK 24, JEP 491 thay đổi cách triển khai monitor để virtual thread không còn bị pin chỉ vì blocking khi giữ intrinsic monitor. Tuy nhiên, native method và native/foreign call vẫn có thể giữ carrier. Nâng cấp lên JDK 24 giải quyết một nhóm pinning liên quan monitor, không làm native call tự động unmount được.

### Có nên thay synchronized bằng ReentrantLock?

Trên JDK 21–23, nếu một critical section có thể block trong khi giữ monitor, có thể cân nhắc dùng ReentrantLock hoặc tách phần blocking ra khỏi vùng synchronized. Nhưng không nên thay toàn bộ synchronized một cách máy móc.

Cần kiểm tra:

- Critical section có thật sự cần giữ lock trong lúc gọi thư viện không?
- Có thể copy trạng thái cần thiết ra ngoài lock rồi gọi native API không?
- Việc đổi lock có làm thay đổi tính nguyên tử hoặc thứ tự cập nhật không?
- Có cần fairness, timeout hoặc interruptible acquisition không?
- Phiên bản JDK triển khai có thay đổi hành vi pinning không?

Thiết kế tốt thường giữ lock ngắn, không thực hiện I/O hoặc native call dài trong vùng đồng bộ. Trên JDK 24+, monitor pinning đã thay đổi, nhưng việc giữ lock qua native call vẫn có thể gây contention và deadlock ở tầng ứng dụng.

## 4. Thư viện blocking trong Java

Không phải mọi API có tên blocking đều giữ carrier. Một số API của JDK được thiết kế để phối hợp với virtual thread scheduler. Khi virtual thread chờ ở những thao tác này, runtime có thể unmount nó.

Các ví dụ thường phù hợp với mô hình virtual thread gồm:

- BlockingQueue.take() hoặc poll(timeout).
- Semaphore.acquire() hoặc tryAcquire(timeout).
- LockSupport.park() trong cơ chế đồng bộ được runtime hỗ trợ.
- Thread.sleep().
- Một số API java.net socket được JDK tích hợp để hỗ trợ virtual thread.
- Một số thao tác chờ của Future hoặc đồng bộ hóa Java.

Tuy nhiên, hành vi cụ thể phụ thuộc API, JDK và implementation. Một thư viện có thể gọi native method hoặc dùng cơ chế đồng bộ nội bộ làm thay đổi khả năng unmount.

### Thư viện Java có thể gọi native code bên dưới

Một API trông như Java thuần không bảo đảm toàn bộ đường thực thi là Java thuần. Thư viện có thể gọi:

- JNI.
- FFM downcall.
- Native compression hoặc cryptography.
- Native transport.
- Driver hệ điều hành.
- Thư viện C/C++ thông qua wrapper.

Vì vậy, đánh giá thư viện cần xem implementation và phiên bản cụ thể, tài liệu vendor, JFR và thử nghiệm tải. Chỉ nhìn chữ ký phương thức hoặc tên package không đủ để kết luận carrier sẽ được giải phóng khi chờ.

### API blocking không có timeout

Một lời gọi blocking không có timeout có thể giữ virtual thread và tài nguyên liên quan vô thời hạn. Nếu đó là native call, carrier cũng có thể bị giữ vô thời hạn.

Ưu tiên API có:

- Connect timeout.
- Read/write timeout.
- Query timeout.
- Deadline tổng cho request.
- Cancellation API.
- Cơ chế đóng handle để đánh thức thao tác chờ nếu hợp đồng hỗ trợ.

Nếu thư viện không hỗ trợ timeout hoặc cancellation, cần cô lập nó trong một nhóm platform thread có giới hạn và có chiến lược xử lý task bị kẹt.

## 5. JDBC driver và connection pool

Virtual thread có thể giúp mô hình một request một thread trở nên dễ dùng hơn khi request chờ database. Tuy nhiên, số virtual thread không phải số connection mà database có thể phục vụ.

Nhiều JDBC driver thực hiện I/O qua Java socket API và có thể tận dụng khả năng blocking của virtual thread. Một số driver hoặc phiên bản driver có thể dùng native code, vùng synchronized dài, thư viện TLS/compression hoặc cơ chế chờ riêng. Hành vi cần được kiểm tra theo driver và cấu hình thực tế.

Các giới hạn cần xem:

- Maximum connections của pool.
- Thời gian chờ lấy connection.
- Query timeout và socket/read timeout.
- Số query đồng thời database chịu được.
- Connection có được trả về pool trong mọi đường exception không?
- Statement có được cancel khi request bị hủy không?
- Connection/Statement có bị chia sẻ đồng thời giữa các virtual thread không?

### Ví dụ sử dụng connection theo scope

~~~java
Response handle(Request request) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "select status from orders where id = ?")) {

        statement.setLong(1, request.orderId());
        statement.setQueryTimeout(3);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return Response.notFound();
            }
            return Response.ok(result.getString("status"));
        }
    }
}
~~~

Ví dụ dùng try-with-resources để trả connection về pool và đóng statement/result set. Thời gian query timeout và cách driver thực thi cancellation phụ thuộc JDBC driver. Cần cấu hình cả connection acquisition timeout và network timeout theo thư viện/pool.

Không chia sẻ cùng một JDBC Connection cho nhiều virtual thread đồng thời nếu driver không công bố hỗ trợ. Một request thường mượn một connection trong scope của thao tác database rồi trả lại khi hoàn tất.

### Pool vẫn là giới hạn thực

Giả sử ứng dụng có 10.000 virtual thread đang xử lý request nhưng connection pool chỉ có 50 connection. Tối đa khoảng 50 request có thể giữ connection cùng lúc; các request khác có thể chờ pool.

Đây có thể là hành vi mong muốn nếu pool acquisition timeout và admission control được thiết kế đúng. Nếu không giới hạn số request chờ, ứng dụng có thể giữ nhiều request context, payload và virtual thread trong khi chờ connection, làm tăng heap và latency.

Không tăng maximum pool size chỉ để làm giảm số virtual thread đang chờ. Database có giới hạn CPU, I/O, lock và session riêng. Tăng connection vượt năng lực database có thể làm mọi query chậm hơn.

## 6. Thư viện native có thread affinity hoặc thread-local state

Một số thư viện native giả định các lời gọi liên quan sẽ chạy trên cùng OS thread. Chúng có thể lưu trạng thái trong:

- Thread-local storage của C/C++.
- Native thread-specific data.
- Context gắn với OS thread.
- Thread-bound event loop hoặc device context.
- Mutex hoặc callback chỉ hợp lệ trên thread đã khởi tạo.

Virtual thread có thể tiếp tục trên carrier khác sau khi unmount. Vì vậy, native TLS của carrier A không tự động đi theo virtual thread khi nó tiếp tục trên carrier B.

Ví dụ khái niệm:

1. Virtual thread chạy trên carrier A.
2. Native library lưu context vào OS thread-local storage của A.
3. Virtual thread thực hiện một thao tác có thể unmount.
4. Virtual thread được tiếp tục trên carrier B.
5. Native call tiếp theo đọc TLS của B và không tìm thấy context đã lưu trên A.

Nếu thư viện yêu cầu thread affinity, không được giả định virtual thread có thể gọi nó an toàn chỉ vì API Java là blocking.

Điều này khác với ThreadLocal của Java. Giá trị ThreadLocal được gắn với logical Java thread, nên vẫn thuộc về virtual thread khi nó chuyển sang carrier khác. Native TLS lại gắn với OS thread/carrier và không tự di chuyển theo virtual thread. Dù vậy, tạo rất nhiều virtual thread có thể làm tăng heap retention nếu mỗi virtual thread giữ ThreadLocal value lớn; cần giới hạn lifetime của các giá trị đó.

### Cách xử lý thread affinity

- Dùng API thư viện có context handle tường minh thay vì TLS ngầm nếu có.
- Khởi tạo và sử dụng native context trên cùng worker theo hợp đồng vendor.
- Cô lập lời gọi trong dedicated platform thread hoặc single-thread executor khi thật sự cần affinity.
- Nếu chỉ cần giới hạn số native call mà không cần affinity, dùng bounded platform-thread executor hoặc semaphore.
- Không lưu native pointer/TLS handle trong ThreadLocal Java với giả định virtual thread luôn ở cùng carrier.
- Kiểm thử nhiều lần yield/block/resume để phát hiện lỗi phụ thuộc carrier.

Một fixed platform-thread pool không tự động bảo đảm cùng một tác vụ luôn chạy trên cùng worker. Nếu thư viện yêu cầu một session gắn với đúng OS thread, cần một dedicated worker/session hoặc API có handle độc lập thread.

## 7. Cô lập native call bằng platform-thread executor

Nếu thư viện native có thể block lâu, không hỗ trợ cancellation hoặc có yêu cầu thread affinity, một nhóm platform thread hữu hạn có thể là ranh giới cách ly phù hợp.

Ví dụ tạo executor nhỏ cho native driver:

~~~java
ThreadFactory factory = Thread.ofPlatform()
    .name("native-driver-", 0)
    .factory();

ExecutorService nativeExecutor =
    Executors.newFixedThreadPool(8, factory);
~~~

Virtual thread có thể submit công việc sang executor này và chờ Future. Khi native worker bị block, nó giữ một trong tám platform thread đã dành riêng cho nhóm native call; nó không chiếm carrier scheduler theo cách native call chạy trực tiếp trên virtual thread.

Cách này tạo ra một giới hạn concurrency rõ ràng, nhưng cần lưu ý:

- Queue của executor phải có giới hạn nếu workload có thể tăng không kiểm soát.
- FixedThreadPool mặc định dùng queue không giới hạn; trong production cần ThreadPoolExecutor với bounded queue và rejection policy.
- Một native call bị treo có thể chiếm worker mãi.
- shutdown phải có deadline và chính sách xử lý task bị kẹt.
- Nếu native API yêu cầu cùng thread cho cả vòng đời session, phải bảo đảm mọi thao tác session được định tuyến về đúng worker, không chỉ bất kỳ worker nào trong pool.

### Executor với queue hữu hạn

~~~java
ThreadPoolExecutor nativeExecutor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    factory,
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Khi tám worker bận và queue có 100 task, task mới bị từ chối. Caller cần xử lý RejectedExecutionException bằng cách trả lỗi quá tải, backpressure hoặc fallback đã được thiết kế. Không âm thầm bỏ task.

Không dùng queue không giới hạn để che giấu native dependency chậm. Queue lớn có thể giữ request context, payload và Future lâu hơn deadline.

## 8. Giới hạn native call bằng Semaphore

Nếu thư viện không cần thread affinity nhưng chỉ cho phép một số lượng native operation đồng thời, Semaphore có thể giới hạn concurrency trực tiếp.

~~~java
private final Semaphore nativePermits = new Semaphore(12);

Result invokeNative(Input input)
        throws InterruptedException, NativeException {
    if (!nativePermits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
        throw new NativeBusyException();
    }

    try {
        return nativeLibrary.invoke(input);
    } finally {
        nativePermits.release();
    }
}
~~~

Semaphore acquisition có thể park virtual thread và cho phép nó unmount trong khi chờ. Khi permit được cấp, native call chạy trên carrier và có thể giữ carrier cho đến khi native call trả về.

Thiết kế này giúp giới hạn số native call đang chạy đồng thời ở mức 12, bất kể có bao nhiêu virtual thread đang chờ.

Cần chọn số permit theo:

- Giới hạn concurrency của thư viện.
- Số native worker hoặc handle mà thư viện hỗ trợ.
- CPU và memory của container.
- Số connection hoặc thiết bị downstream.
- Thời gian trung bình và tail latency của native call.
- Deadline của request và khả năng timeout/cancel.

Không tăng permit chỉ vì có nhiều virtual thread đang chờ. Permit đại diện cho một tài nguyên hữu hạn.

### Semaphore không thay thế timeout bên trong native call

tryAcquire(timeout) chỉ giới hạn thời gian chờ lấy permit. Sau khi đã vào nativeLibrary.invoke, lời gọi vẫn có thể block vô hạn nếu API không có timeout hoặc cancellation. Cần timeout riêng ở tầng native/driver nếu được hỗ trợ.

## 9. Timeout, interrupt và cancellation

Virtual thread hỗ trợ interruption như thread Java khác, nhưng interrupt không thể tự động dừng mọi native call. Native method có thể không kiểm tra interrupt status và OS call có thể tiếp tục chờ.

Các cơ chế dừng cần được chọn theo API:

- **Java blocking API có interrupt support:** interrupt có thể đánh thức thao tác và ném InterruptedException.
- **Socket hoặc channel:** đóng socket/channel hoặc dùng timeout có thể đánh thức thao tác theo hợp đồng API.
- **JDBC:** query timeout, Statement.cancel hoặc network timeout có thể giúp; mức độ hiệu quả phụ thuộc driver/database.
- **Native library:** dùng cancellation handle hoặc hàm cancel riêng nếu thư viện cung cấp.
- **Native call không thể hủy:** cô lập trên worker hữu hạn, đặt deadline phía caller và xác định cách xử lý worker bị kẹt.

Ví dụ caller có deadline khi chờ native executor:

~~~java
Result awaitNative(Future<Result> future)
        throws InterruptedException, ExecutionException,
               ServiceTimeoutException {
    try {
        return future.get(2, TimeUnit.SECONDS);
    } catch (TimeoutException timeout) {
        future.cancel(true);
        throw new ServiceTimeoutException(timeout);
    }
}
~~~

Caller submit task trước rồi gọi awaitNative. future.cancel(true) yêu cầu interrupt task đang chạy, nhưng không bảo đảm native code dừng. Nếu native library không phản ứng với interrupt, worker có thể tiếp tục bị chiếm dù caller đã timeout. InterruptedException và ExecutionException được truyền cho caller để xử lý theo hợp đồng của ứng dụng.

Không được release permit hoặc trả native buffer chỉ vì caller timeout nếu native operation vẫn còn chạy và có thể truy cập chúng. Ownership phải được giữ đến khi native code thực sự kết thúc hoặc thư viện xác nhận cancellation hoàn tất.

### Deadline xuyên suốt

Một request có thể chờ nhiều tầng: queue, semaphore, connection pool, native call và response. Nếu mỗi tầng đặt timeout độc lập dài hơn tổng deadline, request có thể tiếp tục chạy sau khi caller đã từ bỏ.

Truyền deadline hoặc thời gian còn lại xuống các tầng:

1. Admission control.
2. Chờ permit.
3. Acquire connection/handle.
4. Native/driver operation.
5. Cleanup và trả resource.

Khi deadline hết, ngừng nhận công việc mới, yêu cầu cancellation phù hợp và bảo đảm tài nguyên chỉ được release khi không còn consumer sử dụng.

## 10. Quản lý native memory và handle theo scope

Native call có thể sử dụng native memory, direct buffer, file descriptor, socket hoặc handle do thư viện cấp. Virtual thread làm việc tạo nhiều tác vụ dễ hơn, nhưng không làm những tài nguyên này vô hạn.

Một task có thể giữ:

- ByteBuffer direct hoặc MemorySegment.
- Pointer hoặc native handle.
- File descriptor và socket.
- Database connection.
- Native context hoặc session.
- Buffer pool lease.
- Semaphore permit.

Mỗi resource cần owner và điểm release rõ ràng. Nếu native library giữ pointer sau khi hàm Java trả về, không được đóng Arena hoặc trả buffer về pool cho đến khi native library xác nhận không còn sử dụng.

Với FFM Arena, native segment chỉ hợp lệ trong lifetime của arena. Không để native code giữ pointer vượt qua thời điểm arena đóng, trừ khi hợp đồng API và ownership được thiết kế riêng.

Với direct ByteBuffer, không dựa vào GC để release đúng thời điểm. Dùng pool/lease có giới hạn hoặc abstraction có lifecycle xác định khi cần kiểm soát chặt.

## 11. Driver và thư viện blocking: ma trận đánh giá

Trước khi chuyển một workload sang virtual thread, lập ma trận đánh giá theo từng dependency:

| Thành phần | Câu hỏi cần kiểm tra | Dấu hiệu rủi ro |
|---|---|---|
| JDBC driver | Socket blocking có được JDK hỗ trợ? Có native call hoặc synchronized dài? | Pinned event, query giữ carrier lâu |
| TLS/crypto provider | Có JNI/native call? Có khóa hoặc context theo OS thread? | Native call duration cao, carrier bị giữ |
| Compression/image codec | Tính toán CPU-bound hay native call? Có allocation native lớn? | Carrier bận CPU hoặc native memory tăng |
| DNS/client library | Có native resolver hoặc call không timeout? | Carrier bị giữ trong lookup chậm |
| Device/serial driver | Có thread affinity hoặc native wait? | Không thể resume an toàn trên carrier khác |
| FFM/JNI wrapper | Native call có blocking, callback hoặc giữ pointer? | Pinning, use-after-free, cancellation thất bại |
| Logging/telemetry agent | Có native I/O hoặc synchronized appender? | Pinning hoặc latency tăng khi logging burst |

Không thể kết luận một driver an toàn hay không chỉ dựa vào tên sản phẩm. Ghi rõ vendor, version, JDK, cấu hình transport và call path đã thử nghiệm.

## 12. Chẩn đoán carrier pinning

Dấu hiệu có thể gồm:

- Số virtual thread đang chờ tăng, nhưng throughput không tăng.
- Latency tăng khi native call đồng thời tăng.
- JFR ghi nhận sự kiện VirtualThreadPinned có duration đáng kể.
- Carrier pool bận trong khi nhiều virtual thread chưa được chạy.
- Stack trace của pinned event đi qua JNI, FFM hoặc thư viện driver.
- CPU có thể thấp nếu carrier đang chờ native I/O; hoặc cao nếu native call đang tính toán.

Không phải mọi carrier bận đều do pinning. CPU-bound code cũng giữ carrier vì đang thực thi. Cần phân biệt CPU saturation với pinned blocking.

### JFR VirtualThreadPinned event

JFR có sự kiện jdk.VirtualThreadPinned trong các JDK hỗ trợ virtual thread. Sự kiện ghi nhận khi virtual thread bị pin trong lúc blocking đủ điều kiện theo cấu hình event/threshold.

Có thể bắt đầu recording:

~~~bash
jcmd <PID> JFR.start name=virtual-thread-pinning settings=profile duration=120s filename=virtual-thread-pinning.jfr
~~~

Mở file trong Java Mission Control và kiểm tra:

- Duration của từng pinned event.
- Stack trace tại thời điểm pin.
- Thread name và operation liên quan.
- Tần suất sự kiện.
- Tương quan với latency, request rate và native-call concurrency.

Event threshold và cấu hình recording phụ thuộc JDK. Sự kiện không xuất hiện không chứng minh rằng mọi blocking đều unmount thành công; cần xác minh event được bật và ngưỡng phù hợp.

### Trace pinned thread trên một số JDK

Một số phiên bản JDK hỗ trợ tùy chọn chẩn đoán:

~~~bash
-Djdk.tracePinnedThreads=full
~~~

Tùy chọn này có thể in stack trace khi phát hiện virtual thread bị pin. Khả năng và hành vi phụ thuộc phiên bản JDK; kiểm tra tài liệu của runtime đang dùng. Đây là công cụ điều tra, không phải mặc định production lâu dài vì log có thể nhiều và gây overhead.

## 13. Thread dump và virtual thread

ThreadMXBean truyền thống tập trung vào platform thread; không dùng getThreadCount() để suy ra số virtual thread đang sống.

Trên JDK 21+, jcmd hỗ trợ thread dump định dạng mới có thể bao gồm virtual thread:

~~~bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
~~~

Cú pháp và khả năng hiển thị phụ thuộc JDK. JSON dump có thể lớn khi ứng dụng có số virtual thread rất cao; cần kiểm tra dung lượng, quyền lưu và tác động trước khi dùng trên production.

Thread dump truyền thống như Thread.print vẫn hữu ích để xem platform thread/carrier, nhưng có thể không phải công cụ đầy đủ để liệt kê mọi virtual thread. Kết hợp JFR, dump hỗ trợ virtual thread và metrics ở tầng ứng dụng.

Khi đọc dump, phân biệt:

- Carrier platform thread đang chạy native call.
- Virtual thread đang chờ permit hoặc connection.
- Virtual thread đang parked ở Java blocking API.
- Virtual thread đang runnable nhưng chờ carrier.
- Virtual thread bị pin trong native/monitor region.

## 14. Đọc các mẫu sự cố

| Triệu chứng | Khả năng | Bằng chứng cần tìm |
|---|---|---|
| Virtual thread count cao, carrier pool ổn định, latency bình thường | Nhiều tác vụ chờ I/O được unmount hiệu quả | JFR và throughput ổn định |
| Virtual thread chờ tăng, pinned event tăng | Native/foreign call hoặc pinning region giữ carrier | JFR VirtualThreadPinned và stack trace |
| Carrier bận, CPU cao, pinned event thấp | CPU-bound native/Java work | CPU profile, native profiling |
| Carrier bận, CPU thấp, native call duration cao | Native blocking hoặc driver chờ I/O | Native stack, driver logs, JFR |
| Connection pool pending tăng | Virtual thread chờ database connection | Pool metrics, query duration, max connections |
| Semaphore wait tăng | Native concurrency cap đang đạt giới hạn | Permit usage, wait time, call duration |
| Caller timeout nhưng worker vẫn sống | Native call không phản ứng interrupt | Worker stack, native API cancellation contract |
| Native memory tăng cùng in-flight task | Mỗi call giữ buffer/handle native | Native allocation metrics, lease duration |
| Lỗi dữ liệu không ổn định sau resume | Thư viện phụ thuộc OS thread/TLS hoặc thread affinity | Vendor docs, thread identity, reproducible test |

## 15. Hướng xử lý khi phát hiện pinning hoặc blocking dài

**Ưu tiên API có hỗ trợ virtual thread.** Nếu thư viện có phiên bản mới sử dụng Java socket/channel API phù hợp, nâng cấp có thể giúp blocking I/O unmount được.

**Rút ngắn native call.** Chia công việc thành bước nhỏ nếu hợp đồng thư viện cho phép; tránh giữ carrier qua thời gian chờ bên ngoài không cần thiết.

**Dùng asynchronous API.** Nếu dependency cung cấp callback hoặc CompletionStage không chặn thread trong lúc I/O, có thể giảm số carrier bị giữ. Vẫn cần giới hạn số operation và buffer đang in-flight.

**Cô lập bằng platform-thread executor hữu hạn.** Dành một nhóm worker có giới hạn cho native library không thể unmount hoặc cần thread affinity.

**Giới hạn concurrency.** Dùng semaphore, bounded executor, connection pool hoặc admission control. Chọn giới hạn theo năng lực dependency.

**Đặt timeout và cancellation.** Dùng timeout của driver/native API nếu có. Caller timeout không đồng nghĩa native worker đã dừng.

**Nâng cấp JDK khi phù hợp.** JDK 24 loại bỏ pinning do monitor trong nhiều tình huống theo JEP 491; native/foreign call vẫn có thể giữ carrier.

**Không tăng scheduler parallelism một cách mù quáng.** Thêm carrier làm tăng số native thread và memory budget; nếu dependency hoặc native library là bottleneck, nhiều carrier hơn có thể chỉ tạo thêm concurrency gây quá tải.

## 16. Kiểm thử tương thích trước khi đưa vào production

Một thư viện có thể hoạt động đúng với platform thread nhưng có vấn đề khi chạy trên virtual thread do pinning, thread affinity, TLS hoặc cancellation. Cần kiểm thử theo phiên bản JDK và driver cụ thể.

Kịch bản nên có:

1. Chạy một native call ngắn và đo latency.
2. Chạy native call có thời gian chờ được kiểm soát.
3. Tăng dần số virtual thread gọi đồng thời.
4. Quan sát JFR VirtualThreadPinned và carrier utilization.
5. Đặt timeout ngắn và xác minh native call có thực sự dừng không.
6. Interrupt virtual thread trong lúc native call chạy.
7. Kiểm tra native TLS hoặc thread-affine context nếu thư viện có sử dụng.
8. Kiểm tra buffer/handle vẫn sống đến khi native code kết thúc.
9. Kiểm tra shutdown khi có native call đang chạy.
10. Đo p95/p99, throughput, native memory, OS thread count và downstream saturation.

Giữ nguyên JDK, driver version, cấu hình pool và workload khi so sánh. Thay đổi một yếu tố mỗi lần để biết nguyên nhân.

## 17. Ví dụ tổng hợp: virtual thread gọi native image codec

Giả sử API nhận ảnh và gọi thư viện native để giải mã. Native codec có thể block do đọc file hoặc dùng lock nội bộ; mỗi call cũng cấp phát một vùng native buffer.

Một thiết kế có thể:

1. Dùng virtual thread cho request orchestration và I/O Java phù hợp.
2. Dùng semaphore để giới hạn số native codec call.
3. Đặt acquisition timeout cho permit.
4. Cấp buffer/segment trong scope có lifetime rõ ràng.
5. Không trả buffer về pool khi native call còn truy cập.
6. Dùng platform-thread executor nếu codec yêu cầu thread affinity hoặc thường xuyên pin carrier.
7. Đo native call duration, pinned duration, permit wait, native memory và p95/p99.
8. Khi request timeout, dùng cancellation API của codec nếu có; không giả định interrupt dừng native code.

~~~mermaid
flowchart TD
    A[Virtual thread nhận request] --> B[Acquire native permit]
    B --> C{Permit có sẵn?}
    C -- Không --> D[Timeout hoặc trả lỗi quá tải]
    C -- Có --> E[Chuẩn bị buffer/segment]
    E --> F[Native codec call]
    F --> G{Native call hoàn tất?}
    G -- Có --> H[Đọc kết quả]
    G -- Không --> I[Timeout/cancel theo API]
    H --> J[Release buffer và permit]
    I --> K[Chờ xác nhận native call dừng]
    K --> J
    J --> L[Trả response]
~~~

Sơ đồ nhấn mạnh rằng permit và buffer phải được giữ đến khi native call không còn sử dụng chúng. Nếu caller timeout nhưng native call vẫn chạy, không release resource quá sớm.

## 18. Checklist đánh giá thư viện và driver

- [ ] Đã xác định JDK version và implementation của virtual thread scheduler.
- [ ] Đã biết thư viện có gọi JNI, FFM hoặc native code không.
- [ ] Đã đo thời gian native call và thời gian blocking.
- [ ] Đã kiểm tra JFR VirtualThreadPinned.
- [ ] Đã phân biệt pinning với CPU-bound carrier execution.
- [ ] Đã kiểm tra synchronized behavior theo JDK 21–23 hay JDK 24+.
- [ ] Đã kiểm tra driver có dùng native TLS hoặc yêu cầu thread affinity không.
- [ ] Đã xác minh virtual thread có thể resume trên carrier khác mà không phá hợp đồng thư viện.
- [ ] Native call concurrency có giới hạn.
- [ ] Queue và permit wait có timeout/backpressure.
- [ ] Connection pool có maximum size và acquisition timeout.
- [ ] Native memory, direct buffer và handle có ownership rõ ràng.
- [ ] Interrupt/cancellation được kiểm tra trên driver/native API thật.
- [ ] Caller timeout không làm release buffer/permit khi native call vẫn chạy.
- [ ] Native call có thể được cô lập trên bounded platform executor nếu cần.
- [ ] Có test shutdown khi native call đang chạy.
- [ ] Có metrics pinned duration, native call duration, in-flight, queue wait và downstream latency.

## Kết luận

Virtual thread giúp xử lý nhiều tác vụ blocking với số platform thread nhỏ hơn, nhưng không thể unmount trong mọi call path. Khi thực thi native method hoặc FFM downcall, virtual thread tiếp tục giữ carrier; nếu native code block lâu, carrier cũng bị giữ lâu. Pinning do synchronized đã được cải thiện từ JDK 24 theo JEP 491, nhưng native call vẫn cần được đánh giá riêng.

Driver và thư viện cần được kiểm tra theo phiên bản, API blocking, thread affinity, native TLS, timeout và cancellation. Giới hạn native concurrency bằng semaphore hoặc bounded platform-thread executor, quản lý connection/buffer theo scope và giữ resource đến khi native operation thật sự kết thúc.

Dùng JFR VirtualThreadPinned, thread dump phù hợp với virtual thread, native profiling và metrics của pool/dependency để xác định nguyên nhân. Virtual thread giảm chi phí tạo tác vụ, nhưng CPU, carrier, native memory, socket, connection và năng lực driver vẫn hữu hạn. Thiết kế giới hạn tải và lifecycle rõ ràng mới giúp ứng dụng tận dụng virtual thread ổn định.

