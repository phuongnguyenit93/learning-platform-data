# Pinning và khác biệt hành vi theo phiên bản JDK

Virtual thread giúp một ứng dụng Java xử lý nhiều tác vụ đồng thời mà không cần tạo một native OS thread cho mỗi tác vụ. Khi virtual thread chờ ở một thao tác blocking mà JVM có thể hỗ trợ unmount, nó được tháo khỏi carrier platform thread; carrier có thể chạy virtual thread khác. Cơ chế này giúp số tác vụ logic lớn hơn nhiều so với số native threads.

**Pinning** xảy ra khi virtual thread không thể unmount khỏi carrier trong một khoảng thời gian. Nếu virtual thread thực hiện thao tác blocking trong lúc bị pin, carrier thread cũng bị giữ lại. Khi nhiều carrier bị chiếm cùng lúc, scheduler còn ít năng lực thực thi virtual thread khác, làm throughput giảm và queueing latency tăng.

Hành vi pinning phụ thuộc JDK. Trong JDK 21–23, virtual thread có thể bị pin khi blocking trong vùng **synchronized** hoặc khi thực thi native code. Từ JDK 24, JEP 491 loại bỏ phần lớn pinning do monitor synchronization; native và foreign calls vẫn cần được đánh giá riêng. Vì vậy, phải chẩn đoán trên đúng JDK đang chạy, không áp dụng máy móc hướng dẫn của một phiên bản khác.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học giúp nhận diện pinning, hiểu tác động lên carrier và giới hạn concurrency, chọn cách xử lý phù hợp theo phiên bản JDK và xác minh bằng JFR cùng tải thực tế.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích virtual thread, carrier thread, mount và unmount.
- Phân biệt pinning với blocking thông thường và monitor contention.
- Mô tả hành vi pinning do synchronized trong JDK 21–23.
- Giải thích thay đổi của JEP 491 trong JDK 24.
- Nhận diện pinning còn lại khi virtual thread gọi native/foreign code.
- Đánh giá tác động của carrier bị giữ lên scheduler, throughput và latency.
- Dùng JFR và công cụ chẩn đoán phù hợp với JDK để tìm pinning.
- Chọn giải pháp cho code cũ và code chạy trên JDK mới.
- Kiểm thử và đặt giới hạn cho native calls hoặc dependency blocking.

## 1. Virtual thread chạy trên carrier như thế nào?

Virtual thread là một java.lang.Thread được JVM lập lịch. Nó không gắn cố định với một native thread trong toàn bộ vòng đời. Khi cần chạy, scheduler mount virtual thread lên một carrier platform thread; carrier là native thread thực thi mã của virtual thread trên CPU.

Khi virtual thread đến một điểm blocking có thể unmount:

1. Virtual thread lưu trạng thái tiếp tục thực thi (continuation).
2. JVM tháo virtual thread khỏi carrier.
3. Carrier được trả về scheduler để chạy virtual thread khác.
4. Khi thao tác chờ hoàn tất, virtual thread có thể được mount lên một carrier phù hợp và tiếp tục.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A["Virtual thread sẵn sàng"] --> B["Mount lên carrier"]
    B --> C["Thực thi Java code"]
    C --> D{"Gặp thao tác blocking?"}
    D -->|Không| C
    D -->|Có, unmount được| E["Unmount và lưu continuation"]
    E --> F["Carrier chạy virtual thread khác"]
    E --> G["I/O hoặc điều kiện chờ hoàn tất"]
    G --> H["Virtual thread sẵn sàng chạy tiếp"]
    H --> B
    D -->|Bị pin| I["Virtual thread vẫn gắn carrier"]
    I --> J["Carrier bị giữ trong lúc blocking"]
    J --> K["Carrier chỉ rảnh khi đoạn pin kết thúc"]
~~~

Số virtual threads có thể lớn, nhưng số carrier platform threads thường nhỏ hơn nhiều và được quản lý bởi scheduler. Vì vậy, khả năng unmount là yếu tố quan trọng để tận dụng mô hình này.

## 2. Pinning là gì?

Pinning là trạng thái virtual thread không thể unmount khỏi carrier trong một đoạn thực thi. Pinning không có nghĩa virtual thread không thể chạy; nó vẫn chạy bình thường trên carrier. Vấn đề xuất hiện khi virtual thread bị block trong lúc pin: carrier cũng không thể chuyển sang chạy virtual thread khác.

### 2.1. Pinning khác blocking thông thường

Blocking thông thường có thể giải phóng carrier:

- Virtual thread chờ socket hoặc thao tác I/O được JVM hỗ trợ.
- Virtual thread park trên một synchronization primitive hỗ trợ unmount.
- Virtual thread sleep hoặc chờ một điều kiện có thể được scheduler xử lý.

Trong trường hợp unmount thành công, virtual thread chờ nhưng carrier có thể phục vụ tác vụ khác.

Khi bị pin:

- Virtual thread vẫn gắn với carrier.
- Blocking operation làm carrier chờ theo virtual thread.
- Năng lực carrier pool giảm trong thời gian đó.
- Nhiều virtual threads bị pin đồng thời có thể làm giảm khả năng xử lý các tác vụ khác.

### 2.2. Pinning không đồng nghĩa với monitor contention

Monitor contention xảy ra khi một thread phải chờ để vào vùng synchronized đang được thread khác giữ. Pinning là việc virtual thread không thể unmount khỏi carrier.

Hai hiện tượng có thể xuất hiện cùng nhau nhưng không phải một:

- Một đoạn synchronized rất ngắn, không block, không nhất thiết gây vấn đề về carrier.
- Một virtual thread chờ monitor có thể bị pin trên các JDK cũ khi không thể unmount trong đường synchronization đó.
- Một virtual thread có thể bị pin trong native call mà không hề giữ Java monitor.
- Từ JDK 24, thay đổi monitor implementation loại bỏ phần lớn pinning do synchronized, nhưng không biến native blocking thành thao tác unmount được.

Không dùng số lượng synchronized trong code làm chỉ số pinning. Hãy tìm các đoạn thực sự block khi virtual thread đang ở trạng thái pin.

## 3. JDK 21–23: blocking trong synchronized có thể pin carrier

Virtual threads được chuẩn hóa trong Java 21. Ở các JDK 21, 22 và 23, JVM có thể không unmount virtual thread khi nó block trong một đoạn synchronized hoặc method synchronized. Khi đó carrier bị giữ cùng virtual thread.

Ví dụ:

~~~java
public final class LegacyCache {
    public synchronized byte[] load(String key) throws IOException {
        // Cache lookup hoặc cập nhật trạng thái
        return blockingFileRead(key);
    }
}
~~~

Nếu blockingFileRead() chờ file I/O trong khi virtual thread đang giữ intrinsic monitor, virtual thread có thể bị pin trên carrier trong JDK 21–23. Trong lúc đó, carrier không thể chuyển sang virtual thread khác.

### 3.1. Điều gì làm rủi ro tăng?

- Blocking I/O nằm bên trong synchronized method/block.
- Network call hoặc database call giữ monitor trong thời gian dài.
- Gọi Thread.sleep() hoặc chờ I/O trong khi vẫn giữ monitor; Thread.sleep() không nhả monitor.
- Critical section có thời gian thực thi không ổn định theo tải.
- Nhiều virtual threads cùng đi qua một vùng monitor có blocking operation.

Không phải mọi synchronized đều cần thay đổi. Một critical section nhỏ, chỉ cập nhật trạng thái trong bộ nhớ và không chờ I/O có thể vẫn phù hợp.

Object.wait() có semantics khác Thread.sleep(): wait() nhả monitor trong lúc chờ rồi reacquire monitor trước khi tiếp tục. Không gộp hai API này thành cùng một ví dụ về việc ngủ trong khi vẫn giữ monitor.

### 3.2. Hướng xử lý cho JDK 21–23

Tách phần blocking ra khỏi vùng monitor:

~~~java
public final class LegacyCache {
    private final Object lock = new Object();
    private byte[] cached;

    public byte[] load(String key) throws IOException {
        synchronized (lock) {
            if (cached != null) {
                return cached;
            }
        }

        // Thực hiện I/O bên ngoài synchronized
        byte[] loaded = blockingFileRead(key);

        synchronized (lock) {
            if (cached == null) {
                cached = loaded;
            }
            return cached;
        }
    }
}
~~~

Ví dụ minh họa cách giảm thời gian giữ monitor. Trong ứng dụng thực tế, cần xử lý hai thread cùng tải một key, invalidation, visibility, duplicate I/O và ownership của byte array. Không được sao chép đoạn mã này mà bỏ qua tính đúng đắn của cache.

Một lựa chọn khác là dùng ReentrantLock nếu cần giữ cấu trúc khóa quanh thao tác có thể park. Các thao tác chờ trên cơ chế lock dựa trên park có thể cho phép virtual thread unmount trên các JDK hỗ trợ. Tuy nhiên, thay synchronized bằng ReentrantLock không phải sửa đổi tự động: phải bảo đảm unlock() trong finally, giữ đúng memory visibility và đánh giá fairness/interrupt semantics.

## 4. JDK 24: JEP 491 thay đổi monitor synchronization

JEP 491, *Synchronize Virtual Threads without Pinning*, được đưa vào JDK 24. Thay đổi này cho phép virtual thread unmount khi chờ monitor và khi blocking trong synchronized methods/statements, loại bỏ phần lớn pinning do monitor synchronization.

Điều đó có nghĩa:

- Code synchronized thông thường không còn cần được chuyển đổi hàng loạt chỉ để tránh pinning trên JDK 24+.
- Virtual thread có thể unmount khi bị block trong một số tình huống monitor mà trước đây làm carrier bị giữ.
- Monitor contention vẫn có thể làm virtual thread phải chờ và ảnh hưởng latency; JEP 491 không loại bỏ chi phí tranh chấp khóa.
- Các native method và foreign function calls vẫn có thể pin virtual thread khi đang được thực thi.

### 4.1. Ví dụ cùng code trên hai thế hệ JDK

~~~java
public synchronized Result refresh() throws IOException {
    return blockingNativeOrIoOperation();
}
~~~

| Runtime | Khi virtual thread block trong method này |
|---|---|
| JDK 21–23 | Có thể bị pin do đang thực thi synchronized code/giữ monitor |
| JDK 24+ | Monitor synchronization không còn tự gây pinning; cần xem thao tác blocking bên trong có phải native/foreign call hay không |

Nếu blockingNativeOrIoOperation() thực hiện I/O qua API Java được hỗ trợ unmount, virtual thread có thể nhả carrier trên JDK 24+. Nếu nó gọi native method hoặc foreign function đang block, carrier vẫn có thể bị giữ.

### 4.2. Không suy ra mọi blocking đều đã an toàn

JEP 491 chỉ giải quyết pinning liên quan đến monitor synchronization. Nó không bảo đảm mọi thư viện, JNI call, foreign call, driver hoặc native I/O đều có thể unmount.

Sau khi nâng JDK:

- Kiểm tra lại phiên bản JDK thực tế của production container.
- Lấy JFR recording trong workload có native calls.
- Đọc release notes của JDK đang chạy.
- Benchmark lại throughput, p95/p99 và carrier utilization.
- Giữ giới hạn concurrency cho dependency dù monitor pinning đã giảm.

## 5. Native và foreign calls: nguồn pinning cần chú ý

Virtual thread có thể bị pin khi đang thực thi native method hoặc foreign function. Trong khoảng thời gian JVM đang ở native code, virtual thread không thể được tháo khỏi carrier theo cơ chế continuation thông thường.

Nếu native call hoàn tất nhanh, thời gian carrier bị giữ có thể nhỏ. Nếu native call block lâu trên file, socket, thiết bị hoặc thư viện bên ngoài, carrier có thể bị giữ trong suốt khoảng đó.

### 5.1. Ví dụ JNI

~~~java
public final class NativeDevice {
    public native int readDevice(byte[] target, int timeoutMillis);

    public int read(byte[] target) {
        return readDevice(target, 5_000);
    }
}
~~~

Nếu readDevice() chờ native resource trong nhiều giây, virtual thread gọi nó có thể giữ carrier trong khoảng native call. Tăng số virtual threads không tự tạo thêm carrier để thay thế mọi native call đang chờ.

### 5.2. Foreign Function & Memory API

Foreign Function & Memory API cho phép Java gọi hàm native mà không cần JNI theo cách truyền thống. Khi virtual thread gọi foreign function, cần đánh giá thời gian thực thi và blocking behavior của hàm native. Native call dài hoặc block có thể giữ carrier.

Không phải mọi lời gọi native đều gây sự cố. Một hàm native ngắn, CPU-bound có thể chỉ chiếm carrier trong thời gian thực thi bình thường. Rủi ro tập trung ở native call kéo dài hoặc block dưới tải đồng thời lớn.

### 5.3. Thư viện bên thứ ba

Một thư viện có thể ẩn native call phía sau API Java. Ví dụ có thể là compression, cryptography, database driver, TLS, media codec hoặc client thiết bị. Khi dùng virtual threads, hãy biết API nào đi vào native code và có thể block.

Nếu thư viện không cung cấp thông tin rõ:

- Kiểm tra tài liệu và implementation của phiên bản đang dùng.
- Dùng JFR để tìm pinned duration.
- Benchmark dưới concurrency mục tiêu.
- Đặt timeout và giới hạn số native operations đồng thời.
- Cân nhắc chạy native blocking operation trong một platform-thread executor riêng có giới hạn nếu cần cô lập carrier scheduler.

## 6. Pinning ảnh hưởng scheduler và latency như thế nào?

Virtual thread scheduler thực thi nhiều virtual threads trên một nhóm carrier platform threads. Khi carrier bị pin và block, carrier đó không thể phục vụ virtual thread khác trong khoảng thời gian bị giữ.

### 6.1. Carrier capacity

Giả sử scheduler có 16 carrier và 12 carrier cùng bị giữ bởi native calls kéo dài. Chỉ còn khoảng 4 carrier sẵn sàng cho các virtual threads khác trong thời gian đó. Đây là ví dụ minh họa, không phải dự báo chính xác scheduler throughput.

Hệ quả có thể gồm:

- Virtual threads runnable phải chờ carrier.
- Queueing delay tăng.
- Throughput giảm dù số virtual threads được tạo rất lớn.
- p95/p99 latency tăng.
- Các tác vụ không liên quan tới native call cũng bị ảnh hưởng do dùng chung carrier pool.

### 6.2. Scheduler không thay thế giới hạn tài nguyên

Virtual threads giúp giảm chi phí thread-per-task nhưng không làm dependency có capacity vô hạn. Một ứng dụng có thể tạo nhiều virtual threads đang chờ, nhưng database chỉ chấp nhận một số lượng connection nhất định và native library có thể chỉ hỗ trợ một số call đồng thời.

Hãy dùng semaphore, connection pool, rate limiter hoặc bounded executor để giới hạn tài nguyên khan hiếm. Không dùng số lượng virtual threads làm giới hạn duy nhất cho DB, remote API hoặc native device.

### 6.3. Phân biệt carrier starvation với CPU saturation

Hai tình huống có thể cùng làm latency tăng:

- **CPU saturation:** carrier đang chạy công việc CPU-bound; CPU utilization cao và runnable work nhiều.
- **Carrier bị giữ do pinning:** carrier đang block trong đoạn pinned; CPU utilization của ứng dụng có thể không cao tương ứng, nhưng số carrier sẵn sàng giảm.

Đối chiếu JFR pinned events, carrier thread states, CPU utilization, throughput và queue delay để phân biệt.

## 7. Chẩn đoán pinning theo phiên bản JDK

Chẩn đoán phải bắt đầu bằng việc xác định đúng runtime. Build JDK, IDE JDK và JDK trong production container có thể khác nhau.

### 7.1. Xác nhận phiên bản đang chạy

~~~shell
java -version
jcmd PID VM.version
~~~

Ghi lại vendor, version, build và JVM flags. Nếu service chạy trong container, kiểm tra executable và process thực tế trong container; không chỉ xem JDK trên máy build.

### 7.2. JFR: VirtualThreadPinned

Java Flight Recorder có event jdk.VirtualThreadPinned để ghi nhận virtual thread bị pin trong thời gian blocking. Có thể tạo recording giới hạn thời gian:

~~~shell
jcmd PID JFR.start name=vt-pinning settings=profile duration=120s filename=vt-pinning.jfr
jfr summary vt-pinning.jfr
jfr print --events jdk.VirtualThreadPinned vt-pinning.jfr
~~~

Event có thể cung cấp thời lượng và stack trace tùy recording settings/JDK. Kiểm tra event configuration và threshold của profile đang dùng; không giả định mọi pinning ngắn đều được ghi nhận.

Khi phân tích:

- Nhóm stack trace theo native method, foreign call hoặc synchronized code.
- Xem thời lượng và tần suất pinned events.
- Đối chiếu timestamp với throughput, p95/p99 và carrier states.
- Tìm dependency hoặc endpoint liên quan.
- Lặp lại dưới workload đại diện để xác nhận.

### 7.3. jdk.tracePinnedThreads trên JDK cũ

Trong một số bản JDK 21–23, có thể dùng system property:

~~~shell
-Djdk.tracePinnedThreads=full
~~~

hoặc mức short để yêu cầu JVM in stack trace khi virtual thread bị pin trong tình huống được hỗ trợ. Đây là công cụ chẩn đoán phụ thuộc phiên bản; kiểm tra tài liệu của JDK cụ thể và không xem việc không có log là bằng chứng không có pinning.

Trên JDK 24+, ưu tiên JFR để tìm các trường hợp pinning còn lại, đặc biệt native/foreign calls. Tên event, cấu hình và khả năng chẩn đoán cần xác minh trên bản JDK đang triển khai.

### 7.4. Thread dump và runtime metrics

Có thể tạo thread dump hỗ trợ virtual threads trên JDK phù hợp:

~~~shell
jcmd PID Thread.dump_to_file -format=json threads.json
~~~

Lệnh và khả năng dump phụ thuộc phiên bản JDK. Thread dump giúp hiểu stack và trạng thái thread nhưng không thay thế JFR pinned events để đo thời lượng pinning.

Theo dõi thêm:

- Số virtual threads đang sống và số carrier threads.
- Carrier runnable, blocked và thời gian hoạt động.
- Số native calls đang chạy và thời gian hoàn tất.
- Queue delay trước khi task được thực thi.
- Throughput, p50/p95/p99 và timeout.
- CPU utilization, context switching và memory.

## 8. Chọn giải pháp theo JDK

| Tình huống | JDK 21–23 | JDK 24+ |
|---|---|---|
| Blocking I/O trong synchronized | Có thể pin carrier; tách I/O khỏi monitor hoặc cân nhắc lock có thể park | Monitor không còn tự gây pinning; vẫn kiểm tra API I/O |
| Critical section ngắn, không block | Thường không cần thay đổi chỉ vì pinning | Thường không cần thay đổi chỉ vì pinning |
| Native method block lâu | Có thể pin carrier | Vẫn có thể pin carrier |
| Foreign function block lâu | Có thể pin carrier | Vẫn có thể pin carrier |
| Nhiều virtual threads cùng chờ dependency | Giới hạn bằng pool/semaphore và timeout | Vẫn phải giới hạn bằng pool/semaphore và timeout |
| Cần điều tra pinning | JFR và diagnostic property phù hợp phiên bản | JFR và kiểm tra native/foreign calls |

### 8.1. Giữ synchronized khi nó phù hợp

Nếu critical section ngắn, không chứa blocking operation và có semantics đơn giản, synchronized vẫn là công cụ hợp lệ. JDK 24 càng giảm lý do phải thay mọi monitor chỉ vì virtual threads.

Đừng thay toàn bộ monitor bằng ReentrantLock mà không đánh giá:

- Tính đúng đắn và memory visibility.
- Khả năng interrupt khi chờ lock.
- Fairness và throughput.
- Lock ordering và nguy cơ deadlock.
- Vòng đời unlock trong finally.

### 8.2. Tách native blocking workload

Nếu native library có call block dài, có thể cô lập chúng trong một executor dùng platform threads với số worker giới hạn. Virtual threads gọi tới executor đó sẽ chờ kết quả; carrier của virtual thread có thể được giải phóng trong lúc chờ Future nếu API chờ hỗ trợ unmount.

Ví dụ:

~~~java
ThreadPoolExecutor nativeExecutor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());

Future<Integer> result = nativeExecutor.submit(
        () -> nativeDevice.readDevice(buffer, 5_000));

int bytesRead = result.get(6, TimeUnit.SECONDS);
~~~

Đây là ví dụ cô lập native call trên tối đa 8 platform workers với queue bounded. Cần xử lý rejection, timeout, cancellation và shutdown; timeout của get() không tự bảo đảm native call đã dừng. Nếu native library không hỗ trợ interruption, cần timeout ở chính API native hoặc cơ chế hủy riêng.

### 8.3. Giới hạn native concurrency

Nếu native library chỉ an toàn hoặc có capacity cho một số call đồng thời, đặt semaphore trước khi submit native work. Điều này ngăn hàng nghìn virtual threads cùng đẩy call vào native layer.

Semaphore giới hạn số operation đồng thời, không tự làm một native call đang block unmount khỏi carrier. Khi dùng executor platform-thread riêng, semaphore và worker count cần phối hợp để tránh queue retention hoặc giữ permit quá lâu.

## 9. Kiểm thử pinning dưới tải

Không chỉ kiểm tra một unit test gọi synchronized hoặc native method. Pinning là vấn đề về thời gian giữ carrier dưới concurrency.

### 9.1. Thiết kế workload

Tạo workload có:

- Nhiều virtual threads cùng gọi một endpoint.
- Một nhóm tác vụ đi qua synchronized code có blocking operation.
- Một nhóm gọi native/foreign function có thời gian thực thi được kiểm soát.
- Một nhóm tác vụ I/O bình thường để làm baseline.
- Tốc độ đến và concurrency được ghi nhận rõ.

Chạy trên JDK 21–23 và JDK 24+ nếu cần so sánh hành vi monitor. Giữ nguyên workload, cấu hình scheduler, CPU quota và dependency để so sánh có ý nghĩa.

### 9.2. Metric cần so sánh

- Số và tổng thời lượng jdk.VirtualThreadPinned.
- Carrier utilization và thời gian carrier bị giữ.
- Throughput thành công.
- p50, p95 và p99 latency.
- Queueing delay và số virtual threads runnable đang chờ.
- CPU utilization và GC.
- Native call concurrency và timeout/rejection.

### 9.3. Tiêu chí đánh giá

Một thay đổi tốt cần:

- Giảm pinned duration hoặc giảm số carrier bị giữ lâu.
- Cải thiện hoặc giữ throughput ở arrival rate mục tiêu.
- Giảm queue delay và tail latency.
- Không làm tăng lỗi, timeout hoặc memory vượt budget.
- Không tạo quá nhiều platform threads hoặc queue backlog ở executor native.

Nếu JFR pinned events giảm nhưng p99 không cải thiện, nguyên nhân latency có thể nằm ở dependency, queue hoặc CPU saturation khác. Không dùng một metric đơn lẻ để kết luận.

## 10. Các sai lầm thường gặp

- **Cho rằng mọi synchronized đều pin:** rủi ro cốt lõi là virtual thread bị block trong điều kiện không thể unmount; đoạn ngắn không block không đồng nghĩa carrier bị giữ lâu.
- **Áp dụng hướng dẫn JDK 21 cho JDK 24:** JEP 491 thay đổi pinning do monitor.
- **Cho rằng JDK 24 loại bỏ mọi pinning:** native/foreign calls vẫn có thể giữ carrier.
- **Nhầm pinning với monitor contention:** contention là chờ khóa; pinning là không thể unmount.
- **Tăng số virtual threads để bù carrier bị giữ:** không tạo thêm native carrier capacity.
- **Dùng virtual threads mà bỏ semaphore/connection pool:** dependency vẫn có giới hạn.
- **Chỉ xem CPU utilization:** carrier có thể bị block trong khi CPU không bận tương ứng.
- **Dùng ReentrantLock để thay mọi synchronized:** có thể tăng độ phức tạp và làm thay đổi semantics.
- **Cho rằng cancel/timeout sẽ dừng native call:** native API cần hỗ trợ timeout hoặc cancellation riêng.
- **Không kiểm tra JDK trong container:** phiên bản production có thể khác local/build.
- **Dựa vào việc không có log pinning:** event threshold và diagnostic support phụ thuộc JDK/settings.
- **Cô lập native call bằng executor nhưng dùng queue vô hạn:** queue vẫn có thể giữ payload và làm memory tăng.

## 11. Quy trình chẩn đoán và xử lý

**1. Xác nhận JDK.** Ghi version/build của JVM thực tế, đặc biệt xác định runtime trước hay từ JDK 24.

**2. Xác định triệu chứng.** Ghi throughput, p95/p99, timeout, CPU, số virtual threads và carrier metrics trong cùng cửa sổ.

**3. Thu JFR.** Bật recording có thời hạn và xem jdk.VirtualThreadPinned; xác minh event settings và threshold.

**4. Đọc stack trace.** Phân loại pinning do monitor trên JDK cũ hay do native/foreign calls.

**5. Kiểm tra code path.** Tìm blocking operation trong synchronized region, native methods, foreign functions và thư viện bên thứ ba.

**6. Chọn giải pháp theo JDK.** Với JDK 21–23, tách blocking ra khỏi monitor khi cần; với JDK 24+, tập trung vào native/foreign calls còn pinning.

**7. Kiểm soát tài nguyên.** Đặt semaphore, bounded executor, queue, timeout và rejection/backpressure cho native/dependency operations.

**8. Kiểm thử lại.** Dùng cùng workload và so sánh pinned duration, carrier utilization, throughput, queue delay và p99.

**9. Kiểm tra vòng đời.** Xác nhận timeout/cancel không giải phóng buffer hoặc tài nguyên dùng chung khi native operation vẫn đang sử dụng chúng.

**10. Ghi lại phạm vi.** Lưu JDK version, JVM flags, JFR recording, workload và kết luận để tránh áp dụng nhầm giữa các runtime.

## 12. Checklist vận hành

- [ ] Đã xác nhận JDK vendor, version và build trong môi trường chạy thật.
- [ ] Đã phân biệt virtual thread, carrier và platform/native thread.
- [ ] Đã phân biệt pinning với blocking và monitor contention.
- [ ] Đã đánh giá synchronized blocking theo JDK 21–23 hoặc JDK 24+.
- [ ] Đã kiểm tra native methods và foreign function calls.
- [ ] Đã thu JFR và xem jdk.VirtualThreadPinned với event settings phù hợp.
- [ ] Đã dùng diagnostic property chỉ khi JDK cụ thể hỗ trợ.
- [ ] Đã đối chiếu carrier utilization, queue delay, throughput và p95/p99.
- [ ] Đã tách blocking I/O khỏi monitor khi cần trên JDK cũ.
- [ ] Đã giới hạn native/dependency concurrency bằng semaphore hoặc bounded executor.
- [ ] Đã đặt timeout và xác định native cancellation semantics.
- [ ] Đã kiểm tra queue capacity và rejection của executor phụ.
- [ ] Đã kiểm thử cùng workload trước/sau thay đổi.
- [ ] Đã xác nhận memory, CPU và các resource budgets vẫn trong giới hạn.

Pinning làm virtual thread tiếp tục chiếm carrier trong lúc nó không thể unmount. JDK 21–23 có thể pin khi blocking trong synchronized code; JDK 24 với JEP 491 loại bỏ phần lớn pinning do monitor, nhưng native và foreign calls vẫn có thể giữ carrier. Chẩn đoán trên đúng JDK, dùng JFR và giới hạn concurrency của native/dependency operations giúp tận dụng virtual threads mà vẫn bảo vệ throughput, latency và ngân sách tài nguyên.
