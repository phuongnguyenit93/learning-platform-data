# Phân biệt đồng thời, song song và bất đồng bộ

> **Chương:** Đồng thời và song song  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nêu đúng ý nghĩa của **đồng thời (concurrency)**, **song song (parallelism)** và **bất đồng bộ (asynchrony)**; tránh dùng ba từ như những từ đồng nghĩa.
2. Phân biệt **đang có nhiều công việc tiến triển**, **đang thực thi đồng thời trên nhiều đơn vị xử lý** và **lời gọi không phải chờ ngay kết quả**.
3. Giải thích sự khác biệt giữa **synchronous/asynchronous** và **blocking/non-blocking**, bao gồm trường hợp API bất đồng bộ nhưng worker vẫn thực hiện I/O chặn luồng.
4. Viết Java 17 dùng `ExecutorService`, `Future` và `CompletableFuture`; so sánh kết quả với cách làm tuần tự, không phụ thuộc thứ tự task hoàn thành.
5. Nhận diện công đoạn phù hợp với concurrency kiểu I/O-bound hay parallelism kiểu CPU-bound, và chọn giới hạn worker/in-flight/rate theo tài nguyên.
6. Phòng tránh race condition, deadlock, mất cập nhật, queue không giới hạn, retry cộng trùng, thay đổi thứ tự và lỗi xuất báo cáo dở dang.
7. Vận dụng trong batch, streaming và xử lý phân tán với trạng thái, checkpoint, backpressure và phép đối soát kết quả.

## 2. Đặt vấn đề: pipeline làm giàu giao dịch

Giả sử một job xử lý một triệu giao dịch `PAID`. Mỗi bản ghi cần:

1. Parse và kiểm tra `amount`, `customerId`, `eventTime`.
2. Lấy `customerTier` từ dịch vụ hồ sơ khách hàng.
3. Chuyển đổi dữ liệu và cộng `SUM/COUNT` theo `(businessDay,customerTier)`.
4. Ghi báo cáo vào sink sau khi kiểm chứng.

```mermaid
flowchart LR
    S[(Nguồn giao dịch)] --> V["Parse / validate"]
    V --> L["Tra cứu hồ sơ khách hàng"]
    L --> T["Transform / groupBy"]
    T --> M["Merge / finalize"]
    M --> O[(Sink báo cáo)]
    L --- A[(Dịch vụ ngoài)]
```

Nếu mỗi lần gọi dịch vụ ngoài mất 100 mili giây và chương trình chờ xong bản ghi trước khi chuyển sang bản ghi kế tiếp, thời gian chờ mạng có thể chiếm phần lớn công việc. Ta có thể quản lý nhiều yêu cầu tra cứu đang tiến hành để tận dụng lúc request khác đang đợi.

Nếu bước parse/transform rất nặng CPU, nhiều lõi xử lý có thể chia tập bản ghi thành các chunk và tính cùng lúc. Nếu API tra cứu có thể trả một đối tượng đại diện cho **kết quả sẽ có trong tương lai**, luồng điều phối không cần đứng chờ ngay tại dòng gọi.

Đó là ba vấn đề liên quan nhưng **không giống nhau**: concurrency, parallelism và asynchrony.

## 3. Ba khái niệm cốt lõi

| Khái niệm | Câu hỏi mà nó trả lời | Đặc trưng |
|---|---|---|
| **Đồng thời — concurrency** | Hệ thống có thể quản lý và làm tiến triển **nhiều tác vụ trong cùng một giai đoạn** không? | Các tác vụ có thể xen kẽ nhau; không nhất thiết chạy cùng một tích tắc |
| **Song song — parallelism** | Nhiều tác vụ có **thực thi cùng lúc** trên các đơn vị xử lý khác nhau không? | Có thực thi trùng thời gian; thường tận dụng nhiều lõi CPU/thiết bị |
| **Bất đồng bộ — asynchrony** | Người gọi có phải **chờ kết quả tại điểm gọi** hay có thể tiếp tục và nhận kết quả sau? | Lời gọi khởi tạo công việc rồi trả về; kết quả có thể được báo qua future, callback hoặc event |

**Đồng thời** là cách tổ chức để nhiều hoạt động có thể cùng tồn tại và tiến triển. Một CPU đơn lõi có thể xen kẽ các tác vụ: lúc xử lý A, lúc xử lý B, hoặc chuyển sang B trong khi A đợi I/O.

**Song song** là tình huống có nhiều hoạt động thực sự được thực thi trùng thời gian. Trên một máy nhiều lõi, hai task tính toán có thể chạy trên hai lõi khác nhau. Song song là một cách thực hiện concurrency, nhưng concurrency không bảo đảm song song.

**Bất đồng bộ** là đặc tính **tương tác giữa người gọi và kết quả**. Hàm có thể trả `CompletableFuture` ngay sau khi gửi yêu cầu, trong khi công việc tiếp tục ở nơi khác. Bản thân việc dùng kiểu `Future` không chứng minh có nhiều lõi đang tính cùng lúc hoặc I/O là non-blocking.

### Một câu ghi nhớ

- **Concurrency:** nhiều việc **đang được tiến hành**.
- **Parallelism:** nhiều việc **đang thực thi đồng thời thật sự**.
- **Asynchrony:** người gọi **nhận kết quả sau, không phải chờ ngay lúc khởi tạo**.

Không nên khẳng định mọi thuật toán có nhiều thread đều nhanh hơn, mọi API async đều chạy đa lõi hoặc mọi pipeline có nhiều partition đều được chạy song song.

## 4. Nhìn qua trục thời gian

### 4.1. Tuần tự: làm xong A mới đến B

```text
Thời gian →
Luồng chính: [ Task A CPU / chờ I/O ][ Task B CPU / chờ I/O ]
            A hoàn tất              B bắt đầu
```

Đây là một luồng xử lý tuần tự và thường là **đồng bộ** nếu hàm A chỉ trả về sau khi có kết quả cuối.

### 4.2. Đồng thời bằng xen kẽ trên một đơn vị thực thi

```text
Thời gian →
CPU/Core 1: [A1][B1][A2][B2][A3][B3]
             ↑       ↑
           chuyển giữa các tác vụ
```

A và B cùng nằm trong giai đoạn công việc của hệ thống nhưng không phải đang chạy trên CPU ở cùng một tích tắc. Xen kẽ có thể đến từ scheduler hoặc cơ chế event loop/cooperative scheduling tùy runtime.

### 4.3. Song song trên nhiều đơn vị xử lý

```text
Thời gian →
CPU/Core 1: [ A1 ][ A2 ][ A3 ][ A4 ]
CPU/Core 2: [ B1 ][ B2 ][ B3 ][ B4 ]
             |    hai CPU cùng làm    |
```

Thực tế runtime/OS có thể di chuyển task giữa lõi, tạm dừng thread hoặc giới hạn tài nguyên. Vì vậy thấy có hai `Thread` trong Java **không đủ** chứng minh hai task đã thực sự chạy song song ở mọi thời điểm.

### 4.4. Bất đồng bộ: bắt đầu rồi nhận kết quả sau

```text
Thời gian →
Caller: [gửi yêu cầu A] [làm việc B] [...chờ nếu cần] [đọc kết quả A]
Service:            [ xử lý A ... trả kết quả ]
```

Người gọi có thể tiếp tục công việc độc lập trong lúc A chưa xong. Nếu gọi `join()` ngay sau `supplyAsync()` và không làm gì khác, chương trình vẫn **chặn luồng gọi tại join**; nó không khai thác được nhiều lợi ích của cách tổ chức bất đồng bộ.

## 5. Bốn trục dễ nhầm: đồng bộ, bất đồng bộ, blocking, non-blocking

**Synchronous/asynchronous** nói về **cách người gọi nhận kết quả**. **Blocking/non-blocking** nói về việc một thao tác có khiến **luồng đang gọi phải chờ** hay không. Hai trục có liên hệ nhưng không đồng nhất.

| Tình huống | Giao diện gọi | Có chặn luồng nào? | Điều cần chú ý |
|---|---|---|---|
| `profileClient.get(id)` chờ HTTP response rồi trả profile | Đồng bộ | Luồng gọi bị chặn trong lúc đợi | Dễ viết, throughput có thể bị I/O chi phối |
| `CompletableFuture.supplyAsync(() -> blockingGet(id), pool)` | Bất đồng bộ với caller | **Worker trong pool vẫn bị chặn** bởi `blockingGet` | Async wrapper không biến thư viện I/O thành non-blocking |
| HTTP client non-blocking trả `CompletableFuture` | Bất đồng bộ | Có thể không giữ một worker riêng chờ cả thời gian request | Vẫn có lúc caller chặn nếu gọi `get()`/`join()` |
| Event loop nhận event và chạy callback ngắn | Bất đồng bộ theo event | Thread event loop không nên bị chặn lâu | CPU/blocking callback dài có thể làm tắc mọi event khác |

**Ví dụ:** `Thread.sleep(100)` không dùng CPU để tính toán trong 100 ms, nhưng thread đang ngủ **không thể thực hiện công việc khác** cho đến khi được đánh thức. Một cơ chế I/O bất đồng bộ thực sự có thể đăng ký completion rồi để thread phục vụ những việc khác.

### “Non-blocking” còn có nhiều nghĩa

Trong API I/O, non-blocking thường nghĩa là thao tác không cần giữ thread chờ dữ liệu. Trong thuật toán concurrent, **non-blocking algorithm** (lock-free/wait-free) lại liên quan đến bảo đảm tiến triển khi có tranh chấp, không đồng nghĩa với “gọi HTTP async”. Khi thảo luận thiết kế, nên nói rõ đang dùng nghĩa nào.

## 6. Chọn cách thực thi theo bản chất CPU-bound hay I/O-bound

| Công đoạn | Ví dụ | Nút thắt thường gặp | Hướng thiết kế |
|---|---|---|---|
| **CPU-bound** | Parse phức tạp, mã hóa, tính hash, transform nặng | CPU/lõi xử lý | Chia dữ liệu độc lập, parallel reduction, số worker có kiểm soát |
| **I/O-bound** | Đọc DB, gọi API hồ sơ, chờ file/network | Latency và connection/quota | Async I/O hoặc concurrency có giới hạn, batch/cache/backpressure |
| **Memory-bound** | `groupBy` hàng triệu khóa, dedup toàn cục | Heap, GC, băng thông bộ nhớ | Partial aggregation, partition, spill; không chỉ tăng thread |
| **Disk-bound** | Sort ngoài bộ nhớ, ghi nhiều run | IOPS và throughput đĩa | Điều tiết I/O, tăng batch phù hợp, đo spill |
| **Sink-bound** | Ghi database/remote API chậm | Transaction/connection/write latency | Bounded queue, batch write, idempotent publish |

Một pipeline có thể chứa **nhiều loại nút thắt trong các stage khác nhau**. Chọn số worker cho parse CPU-bound khác chọn số request in-flight cho HTTP I/O-bound. Không đặt một “parallelism=100” rồi kỳ vọng mọi stage đều tốt hơn.

### Vì sao I/O và CPU cần được đo riêng?

Nếu phép tính chỉ mất 1 ms nhưng network request mất 100 ms, 10 request có thể có lợi khi overlap thời gian đợi (nếu dịch vụ và client hỗ trợ). Ngược lại, nếu mỗi task mất 100 ms **CPU thật sự**, thêm nhiều task hơn số lõi có thể làm tăng tranh chấp và giảm hiệu suất.

Chạy đồng thời không làm latency của **một** request tự giảm. Nó chủ yếu cho phép **nhiều request cùng ở trạng thái đang xử lý/chờ**, tăng throughput đến khi gặp giới hạn tài nguyên.

## 7. Các công cụ Java 17 và ngữ nghĩa chính

| Công cụ | Vai trò | Điều không tự bảo đảm |
|---|---|---|
| `Thread` | Đơn vị thực thi do runtime/OS lập lịch | Không bảo đảm CPU core riêng hoặc tốc độ tốt hơn |
| `ExecutorService` | Quản lý nhóm worker và submit task | Queue luôn có giới hạn; tự chống lỗi trùng/commit |
| `Future<T>` | Đại diện kết quả một task, cho phép kiểm tra/chờ/hủy | Chaining bất đồng bộ tiện lợi hoặc không chặn nếu gọi `get()` |
| `CompletableFuture<T>` | Đại diện kết quả và pipeline xử lý completion/callback | I/O bên trong worker non-blocking; an toàn khi share mutable state |
| `CompletionStage` | Giao diện mô tả các bước xử lý khi kết quả hoàn tất | Cách executor/scheduler hoạt động như một giao thức checkpoint |
| `parallelStream()` | Cho phép Stream API xử lý các phần nguồn có thể chia | Đảm bảo speedup, an toàn side effects hoặc thứ tự trong `forEach` |
| `ForkJoinPool` | Executor tối ưu cho một số kiểu task chia nhỏ và work-stealing | Tự phù hợp với tác vụ blocking I/O kéo dài |
| `Semaphore`/bounded queue | Giới hạn tài nguyên dùng đồng thời | Rate limit theo giây hoặc chống dữ liệu nguồn trùng |
| `AtomicLong`/`ConcurrentHashMap` | Cập nhật một số trạng thái chia sẻ an toàn hơn | Tính nguyên tử cho toàn bộ nhiều trường và mọi giao dịch nghiệp vụ |

Trong Java 17, `ExecutorService` thường có lifecycle riêng; nên đóng tài nguyên bằng `shutdown` và theo dõi việc chấm dứt. `ExecutorService` chưa phải là một `AutoCloseable` có `close()` theo cách viết `try (var pool = ...)` ở các phiên bản Java mới hơn: **không sao chép ví dụ Java 21+ mà mặc định chạy được trên Java 17**.

## 8. Ví dụ Java 17 đầy đủ: tuần tự, concurrent tasks và async future

Chương trình bên dưới mô phỏng tra cứu tier khách hàng bằng một hàm **blocking**. Nó không gọi API thật: `Thread.sleep` chỉ tạo khoảng chờ minh họa để thấy các cách tổ chức yêu cầu.

Hợp đồng:

- Ba khóa khách hàng đã được validate và không có bản ghi trùng.
- Kết quả theo khóa là **xác định**, không phụ thuộc cách lập lịch.
- Output danh sách cần giữ đúng **thứ tự input** dù task chạy/hoàn thành khác thứ tự.
- Phần “async” trả `CompletableFuture` cho caller; bên trong vẫn dùng worker thread và sleep, nên **không phải non-blocking I/O thật**.
- `parallelStream()` minh họa phép reduction CPU đơn giản; runtime có thể có nhiều hoặc ít lõi CPU.

Lưu thành `ConcurrencyParallelAsyncExample.java` và chạy với Java 17:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.LongStream;

public class ConcurrencyParallelAsyncExample {
    // Mô phỏng một lời gọi mạng chặn thread đang thực hiện.
    static String blockingLookup(String customerId)
            throws InterruptedException {
        Thread.sleep(80);
        return customerId + ":GOLD";
    }

    // 1. Tuần tự: caller chờ từng kết quả trước khi gọi tiếp.
    static List<String> sequential(List<String> ids)
            throws InterruptedException {
        List<String> results = new ArrayList<>();
        for (String id : ids) {
            results.add(blockingLookup(id));
        }
        return List.copyOf(results);
    }

    // 2. Nhiều task: submit hết, rồi lấy Future theo thứ tự input.
    // Pool có thể chạy task đồng thời hoặc song song tùy số thread/core.
    static List<String> concurrent(
            List<String> ids, ExecutorService pool)
            throws InterruptedException, ExecutionException {
        List<Future<String>> pending = new ArrayList<>();
        for (String id : ids) {
            pending.add(pool.submit(() -> blockingLookup(id)));
        }

        List<String> results = new ArrayList<>();
        for (Future<String> future : pending) {
            results.add(future.get()); // Caller chặn tại đây nếu chưa xong.
        }
        return List.copyOf(results);
    }

    // 3. Bất đồng bộ với caller: trả future cho cả danh sách.
    static CompletableFuture<List<String>> asynchronous(
            List<String> ids, ExecutorService pool) {
        List<CompletableFuture<String>> pending = ids.stream()
            .map(id -> CompletableFuture.supplyAsync(() -> {
                try {
                    return blockingLookup(id);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new CompletionException(ex);
                }
            }, pool))
            .toList();

        CompletableFuture<Void> allDone =
            CompletableFuture.allOf(
                pending.toArray(new CompletableFuture<?>[0])
            );
        return allDone.thenApply(ignored ->
            pending.stream()
                .map(CompletableFuture::join)
                .toList()
        );
    }

    public static void main(String[] args) throws Exception {
        List<String> ids = List.of("c-01", "c-02", "c-03");
        List<String> baseline = sequential(ids);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            List<String> fromTasks = concurrent(ids, pool);

            // Lời gọi trả về future; chưa yêu cầu caller chờ kết quả.
            CompletableFuture<List<String>> pending =
                asynchronous(ids, pool);

            // Caller có thể làm việc độc lập trong lúc lookup đang chạy.
            long cpuSequential =
                LongStream.rangeClosed(1, 10_000).sum();
            long cpuParallel =
                LongStream.rangeClosed(1, 10_000).parallel().sum();

            // Chỉ tại đây caller mới chờ, với deadline tường minh.
            List<String> fromAsync = pending.get(3, TimeUnit.SECONDS);

            if (!baseline.equals(fromTasks)
                    || !baseline.equals(fromAsync)
                    || cpuSequential != 50_005_000L
                    || cpuParallel != cpuSequential) {
                throw new AssertionError("RESULT_MISMATCH");
            }

            System.out.println("Sequential: " + baseline);
            System.out.println("Concurrent: " + fromTasks);
            System.out.println("Async: " + fromAsync);
            System.out.println("CPU sum: " + cpuParallel);
            System.out.println("Reconciled: true");
        } finally {
            pool.shutdownNow();
            // Trong production: bổ sung cơ chế chờ kết thúc và log task.
        }
    }
}
```

Đầu ra nghiệp vụ dự kiến:

```text
Sequential: [c-01:GOLD, c-02:GOLD, c-03:GOLD]
Concurrent: [c-01:GOLD, c-02:GOLD, c-03:GOLD]
Async: [c-01:GOLD, c-02:GOLD, c-03:GOLD]
CPU sum: 50005000
Reconciled: true
```

**Không đưa ra một thời gian chạy cố định** cho ví dụ: thời gian phụ thuộc scheduler, CPU và tải môi trường. Kết quả cần giống nhau về **giá trị** nhưng thời điểm task bắt đầu/kết thúc có thể thay đổi. Trường hợp CPU parallel dùng nhiều task vẫn có thể không nhanh hơn xử lý tuần tự do overhead.

### Điều gì xảy ra khi chỉ có một worker?

Nếu thay `newFixedThreadPool(2)` bằng `newFixedThreadPool(1)`, các task vẫn được **submit độc lập** và có `Future` đại diện, nhưng các `blockingLookup` do cùng một worker xử lý lần lượt. Caller có thể không chờ ngay khi submit, nhưng **không có hai hàm lookup cùng thực thi trên hai worker của pool đó**.

Vì vậy `submit` và `CompletableFuture` thể hiện cách **điều phối và nhận kết quả**, còn số lõi/worker và đặc điểm thao tác quyết định mức độ overlap và song song thực tế.

## 9. Đọc đúng ý nghĩa của `Future` và `CompletableFuture`

### `Future.get()` không phải “non-blocking”

`ExecutorService.submit` thường trả `Future` ngay. Nhưng:

```java
Future<String> future = pool.submit(() -> blockingLookup("c-01"));
String result = future.get(); // Có thể block caller đến khi xong.
```

Nếu không có việc nào khác trong caller, việc lấy ngay `get()` trên từng submission có thể biến luồng điều phối thành “submit một task, chờ xong, submit task tiếp”, làm giảm khả năng overlap.

### Chain của `CompletableFuture`

Thay vì lấy kết quả ngay, có thể đăng ký công đoạn tiếp theo:

```java
CompletableFuture<String> enriched =
    CompletableFuture.supplyAsync(
        () -> "c-01:GOLD", pool
    ).thenApply(value -> value + ":ENRICHED");

// thenApply chạy sau khi future nguồn hoàn thành.
// Không nhất thiết chạy trên một thread mới.
```

`thenApply` có thể chạy ngay trên thread hoàn thành công đoạn trước, hoặc thread gọi hàm khi future đã xong; **không cam kết luôn có thread riêng**. `thenApplyAsync` thường lịch một công việc qua executor; nếu không truyền executor, hành vi phụ thuộc cơ chế mặc định của `CompletableFuture`. Khi cần giới hạn tài nguyên và đo đạc, nên truyền executor tường minh cho công đoạn nặng.

### Kết hợp phụ thuộc và độc lập

| Trường hợp | Phép kết hợp phù hợp | Ý nghĩa |
|---|---|---|
| B cần kết quả A | `thenApply`/`thenCompose` | Bắt đầu B sau khi A thành công |
| A và B độc lập, cần cả hai | `thenCombine`/`allOf` | Không ép thực thi tuần tự nếu không cần |
| A hoặc B hoàn tất trước và đủ dùng | `applyToEither`/`anyOf` với hợp đồng rõ | Cần quyết định xử lý future còn lại |
| Một bước lỗi | `handle`/`exceptionally`/`whenComplete` | Phân biệt phục hồi, biến đổi lỗi và chỉ quan sát |
| Cần kết quả cuối ở boundary | `get(timeout)` hoặc `join()` | Đây có thể là **điểm chặn** của caller |

Không nhầm `allOf` với “kết quả tự được gom lại thành danh sách”: `allOf` trả `CompletableFuture<Void>`, cần đọc kết quả từ các future thành phần sau khi tất cả hoàn tất.

## 10. Bất đồng bộ không đồng nghĩa non-blocking I/O

Trong ví dụ Java đầy đủ:

```java
CompletableFuture.supplyAsync(
    () -> blockingLookup("c-01"), pool
);
```

Caller không chờ `blockingLookup`, nhưng **một worker trong pool bị giữ 80 ms**. Nếu gửi 50.000 request vào pool 2 thread, queue có thể tăng rất lớn và timeout hàng loạt. Async wrapper không tạo thêm năng lực vô hạn.

### Với HTTP client bất đồng bộ thật

Java 17 cung cấp `java.net.http.HttpClient`, có thể dùng `sendAsync` để nhận `CompletableFuture<HttpResponse<T>>`. Ví dụ minh họa **chữ ký API**:

```java
// request và client phải được cấu hình trước.
CompletableFuture<HttpResponse<String>> response =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    );
```

Trong mã thực cần import `java.net.http.HttpClient`, `HttpRequest`, `HttpResponse`, xử lý timeout/status code/body, cancellation, rate limit, dữ liệu nhạy cảm và nguồn cấp credentials. `sendAsync` giúp không chặn caller tại điểm gửi nhưng response handling và callback vẫn tiêu thụ tài nguyên; không có nghĩa backend không bị quá tải.

Đừng dùng `Thread.sleep` trong event loop hoặc trên thread xử lý completion của nhiều request để “giãn nhịp” mà không có kế hoạch: nó giữ thread và có thể trì hoãn những callback khác. Rate limiting nên được thiết kế như một lớp điều tiết riêng.

## 11. Chạy song song CPU bằng Java Stream API

Phép tổng hợp trên các phần **độc lập** có thể tận dụng `parallel()`:

```java
long sequentialSum =
    LongStream.rangeClosed(1, 10_000).sum();

long parallelSum =
    LongStream.rangeClosed(1, 10_000)
        .parallel()
        .sum();

if (sequentialSum != parallelSum) {
    throw new AssertionError("SUM_MISMATCH");
}
```

`parallel()` là **yêu cầu thực thi có thể chia việc**, không phải mệnh lệnh bảo đảm mọi lúc có N lõi đang chạy. Với tập nhỏ như 10.000 số, overhead chia/ghép có thể lớn hơn lợi ích.

### Điều kiện để phép reduction đúng

Với `reduce(identity, accumulator, combiner)`, `identity` phải là phần tử trung hòa và phép kết hợp phải tương thích, có tính kết hợp theo yêu cầu Stream API. Ví dụ tổng số nguyên `long` với miền không tràn số có tính kết hợp/giao hoán theo số học chính xác.

Với `BigDecimal` dùng để cộng tiền, phép cộng chính xác phù hợp cho partial aggregation; cần giữ scale/rounding theo hợp đồng. Với `double`, thay đổi cách chia và thứ tự cộng có thể làm kết quả khác ở chữ số cuối do sai số floating-point.

### Phản ví dụ: side effect lên `ArrayList` dùng chung

```java
// SAI: ArrayList không an toàn với nhiều thread ghi đồng thời.
List<Long> unsafe = new ArrayList<>();
LongStream.range(0, 10_000)
    .parallel()
    .forEach(unsafe::add);
```

Lỗi có thể biểu hiện bằng thiếu phần tử, thay đổi thứ tự, trạng thái không nhất quán, hoặc đôi khi test tình cờ chạy đúng. Nên dùng **collector/reduction thích hợp**, thay vì sửa một collection mutable dùng chung.

```java
List<Long> safe = LongStream.range(0, 10_000)
    .parallel()
    .boxed()
    .toList();
// Với nguồn có encounter order như LongStream.range,
// toList() giữ thứ tự encounter order trong kết quả.
```

**Chú ý:** thứ tự của `forEach` trên parallel stream không được đảm bảo theo encounter order; `forEachOrdered` có thể giữ thứ tự nhưng có thêm ràng buộc phối hợp, giảm lợi ích song song cho một số công đoạn.

## 12. Race condition, state chia sẻ và tính nguyên tử nghiệp vụ

Một **race condition** xuất hiện khi tính đúng phụ thuộc lịch xen kẽ các truy cập không được đồng bộ tới state chia sẻ.

Ví dụ không an toàn:

```java
// Ý tưởng sai: nhiều task cùng thực hiện read-modify-write.
long current = total;
total = current + amount;
```

Hai task có thể cùng đọc giá trị cũ, cùng tính tổng mới rồi ghi đè nhau, làm mất một lần cộng. `volatile` chỉ giải quyết các bảo đảm nhất định về hiển thị/thứ tự bộ nhớ, **không làm phép đọc–cộng–ghi ở trên tự động nguyên tử**.

### Chọn đúng mô hình sở hữu state

| Mô hình | Cách dùng | Lợi ích / giới hạn |
|---|---|---|
| **Thread confinement** | Mỗi worker tạo `Map<Key,Stats>` riêng rồi trả partial | Dễ kiểm chứng; cần merge và quản lý số khóa |
| **Keyed ownership** | Các update của cùng `paymentId` hoặc `customerId` đến cùng state owner | Phù hợp cho dedup, CDC và per-key ordering; chú ý skew |
| **Immutable state** | `record` hoặc object không sửa sau khi tạo | Dễ truyền qua task; nhiều state vẫn cần commit nguyên tử |
| **Atomic counter** | `AtomicLong`/`LongAdder` cho một metric đơn giản | Không thay transaction nhiều trường hoặc group update |
| **Concurrent collection** | `ConcurrentHashMap` cho truy cập đồng thời được thiết kế | Hàm phối hợp nhiều key/field cần giao thức riêng |
| **Lock/transaction** | Đồng bộ một vùng cập nhật trạng thái phức tạp | Có thể gây contention/deadlock, phải xác định thứ tự lock |

**Trong pipeline tổng hợp `SUM/COUNT`**, lựa chọn dễ kiểm chứng thường là state riêng theo worker rồi merge:

```text
Worker A: Map<Key, (sum,count)>  \
                                 → merge theo Key → output
Worker B: Map<Key, (sum,count)>  /
```

Nếu source thay đổi (UPSERT/DELETE), cần before/after image, version và cập nhật cả khóa cũ–mới. Không thể bảo đảm đúng chỉ bằng `ConcurrentHashMap` nếu một correction phải đồng thời trừ nhóm A và cộng nhóm B.

### Khi nào có nguy cơ deadlock?

Nếu task A giữ khóa X rồi chờ khóa Y, trong khi task B giữ khóa Y rồi chờ khóa X, cả hai có thể không tiến triển. Tương tự, một task trong pool nhỏ gọi `Future.get()` để chờ một task khác **cũng đang xếp hàng trong chính pool đầy kín** có thể tự làm hệ thống kẹt.

Giảm nguy cơ bằng thứ tự khóa cố định, không gọi I/O lâu khi đang giữ lock, tránh blocking wait trên executor không đủ khả năng chạy dependency, và đo deadlock/thread dump khi có triệu chứng.

## 13. Bounded concurrency: kiểm soát việc đang chạy và đang chờ

**Nhiều tác vụ đang tiến hành không có nghĩa có thể giữ vô hạn tác vụ.** Nếu source tạo 10.000 batch/giây nhưng pool chỉ xử lý được 1.000 batch/giây, hàng đợi tăng theo chênh lệch cho tới khi thiếu RAM hoặc trễ vượt SLA.

Ba hạn mức khác nhau:

| Hạn mức | Ý nghĩa | Ví dụ |
|---|---|---|
| **Worker count** | Số tác vụ thực sự được pool chạy đồng thời | 4 thread xử lý |
| **Max in-flight** | Số task đã gửi nhưng chưa được nhận kết quả, gồm cả chờ | Tối đa 8 task |
| **Rate limit** | Số request hoặc quota cho mỗi đơn vị thời gian | 20 request/giây |

Giới hạn worker **không tự giới hạn queue**: `Executors.newFixedThreadPool` dùng queue không giới hạn theo cấu hình mặc định. Giới hạn in-flight **không tự giới hạn rate/giây** nếu task hoàn tất rất nhanh.

### Mẫu xử lý chunk hữu hạn với `CompletionService`

Đoạn sau là **phác thảo**, giả định ứng dụng đã định nghĩa `Chunk`, `Partial`, `chunks`, `processChunk` và `merge`:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
ExecutorCompletionService<Partial> done =
    new ExecutorCompletionService<>(pool);
int inFlight = 0;

try {
    for (Chunk chunk : chunks) {
        if (inFlight == 8) {
            merge(done.take().get());
            inFlight--;
        }
        done.submit(() -> processChunk(chunk));
        inFlight++;
    }
    while (inFlight > 0) {
        merge(done.take().get());
        inFlight--;
    }
} finally {
    pool.shutdownNow();
}
```

Đoạn này chỉ minh họa **bounded submission** trong một job hữu hạn, không phải chương trình tự chạy độc lập. Trong hệ thực phải thêm deadline, cancellation, cách xử lý `ExecutionException`, `InterruptedException`, chờ executor chấm dứt, giới hạn byte của chunk và staging/commit kết quả.

`done.take()` là thao tác **blocking** khi chưa có task hoàn tất. Điều này không mâu thuẫn việc các task chạy concurrently trong pool: coordinator có thể chủ động chặn để **áp backpressure** cho nguồn, không tạo thêm hàng chờ vô hạn.

### Backpressure

`Backpressure` là cách giảm/tạm dừng việc nhận thêm đầu vào khi downstream không theo kịp. Với pipeline dữ liệu:

```mermaid
flowchart LR
    S[(Source)] --> Q["Bounded queue / admission"]
    Q --> W["Worker pool"]
    W --> M["Merge / sink"]
    M -. "khi chậm" .-> B["Backpressure"]
    B -. "giảm tốc đọc" .-> S
```

Không dùng `Thread.sleep` trong worker để giả làm backpressure nếu queue upstream vẫn tăng không giới hạn. Cần kiểm soát tại điểm nhận công việc, queue, số byte, connection và tốc độ của cả nguồn lẫn sink.

## 14. Thứ tự hoàn thành khác thứ tự nghiệp vụ

Giả sử ba giao dịch được đọc từ file theo thứ tự `e-01, e-02, e-03`. Các task tra cứu hoàn thành theo thứ tự `e-03, e-01, e-02`. Nếu ghi kết quả ngay khi callback chạy, file output có thể bị đảo.

Chính sách phụ thuộc hợp đồng:

- **Đầu ra là bản đồ tổng theo khóa:** thứ tự các partial thường không quan trọng nếu phép merge chính xác và không có replay trùng.
- **Đầu ra yêu cầu giữ thứ tự nguồn:** gắn `sourceOrdinal`, `chunkIndex` hoặc offset; sau khi xử lý, sắp/tái phát theo thứ tự này với **bộ đệm có giới hạn**.
- **First-wins/last-wins:** chọn theo thứ tự/version nghiệp vụ, **không** chọn “future nào hoàn thành trước”.
- **Top K:** dùng comparator đầy đủ, có tie-break ổn định để tránh kết quả thay đổi giữa các lần chạy.
- **Báo cáo thời gian:** gán tumbling window theo `eventTime`, không theo completion time của task.

Nếu một task đầu tiên quá chậm nhưng hàng nghìn task sau đã hoàn thành, reorder buffer có thể tăng nhanh. Vì vậy giữ thứ tự đầu ra đồng thời với concurrency cần **giới hạn số tác vụ/byte đang chờ** và chính sách timeout/skip/error.

### `CompletableFuture.allOf` và thứ tự output

Trong ví dụ mục 8, danh sách future được tạo theo thứ tự input; sau khi `allOf` hoàn tất, code duyệt **danh sách future ban đầu**. Vì vậy kết quả không phụ thuộc vào thứ tự các future hoàn tất. Nếu thay bằng cơ chế emit ngay trong mỗi `whenComplete`, cần tự quản lý thứ tự khi nghiệp vụ yêu cầu.

## 15. Lỗi, timeout, cancellation và retry

Một pipeline đồng thời có nhiều điểm lỗi hơn một vòng lặp tuần tự đơn giản: mỗi task có thể timeout riêng, nguồn có thể phát lại, sink có thể ghi dở và callback có thể ném exception.

| Tình huống | Phản ứng cần cân nhắc |
|---|---|
| `Future.get()` gặp `ExecutionException` | Xác định lỗi gốc ở task; không coi task thành công |
| `CompletableFuture.join()` gặp `CompletionException` | Truy vết nguyên nhân, không âm thầm chuyển thành giá trị nghiệp vụ |
| `get(timeout)` gặp `TimeoutException` | Deadline đã hết ở caller; tác vụ phía sau **không nhất thiết tự dừng** |
| `cancel(true)` trên `Future` | Gửi yêu cầu hủy/ngắt khi được hỗ trợ; worker cần hợp tác xử lý interruption |
| `CompletableFuture.cancel` | Future bị đánh dấu hủy theo contract; **không bảo đảm** tác vụ bên dưới/remote request bị ngắt hoặc hủy |
| HTTP `429`/`503` | Backoff + jitter, giảm tải, retry budget; tôn trọng quota |
| Task gửi output xong rồi crash | Retry có thể ghi lặp; cần idempotency key/transaction |
| Một partial bị lỗi | Fail toàn batch hoặc side output theo chính sách, không công bố kết quả thiếu như đã hoàn tất |

### Không dùng fallback để che lỗi nghiệp vụ

Ví dụ làm giàu `customerTier` thất bại vì dịch vụ trả 503. Tự gán `tier="UNKNOWN"` rồi cộng doanh thu vào nhóm UNKNOWN có thể làm sai báo cáo. **Không tìm thấy khách hàng** và **không thể tra cứu do lỗi mạng** là hai tình huống khác nhau.

### Async composition và xử lý lỗi

```java
CompletableFuture<String> checked =
    CompletableFuture.supplyAsync(
        () -> "c-01:GOLD", pool
    ).thenApply(value -> {
        if (value.isBlank()) {
            throw new IllegalStateException("EMPTY_PROFILE");
        }
        return value;
    });

// handle/exceptionally có thể bổ sung xử lý lỗi theo hợp đồng.
// Không nên trả giá trị mặc định nếu thất bại làm sai số liệu.
```

Đừng gọi `exceptionally(ex -> "GOLD")` chỉ để job luôn xanh khi không có quy tắc hợp lệ cho fallback đó. Một báo cáo “thành công” nhưng dữ liệu sai thường nguy hiểm hơn một job có lỗi được quan sát rõ.

## 16. Batch, streaming và phân tán: áp dụng ba khái niệm ra sao?

| Tiêu chí | Batch một JVM | Streaming | Hệ phân tán nhiều máy |
|---|---|---|---|
| **Concurrency** | Nhiều chunk/task được quản lý bởi executor | Nhiều event/partition/window đang tiến triển | Nhiều task và network transfer cùng tiến triển |
| **Parallelism** | Nhiều chunk CPU chạy trên các lõi | Nhiều operator/partition tính đồng thời | Nhiều node/core thực thi task thật sự |
| **Asynchrony** | Tra cứu API trả `Future`, coordinator xử lý kết quả sau | Async I/O, callback, event-driven operator | RPC/shuffle/checkpoint/completion không chặn caller ở điểm gọi |
| State | Partial map rồi merge | Keyed/window state, TTL, watermark | Partition state, checkpoint, shuffle |
| Rủi ro | Race, queue lớn, partial thiếu | Backpressure, late event, replay, out-of-order | Network, skew, node failure, duplicate attempt |
| Kiểm chứng | So với chạy tuần tự cùng snapshot | So theo window, lateness và changelog | So partial/global và checkpoint/sink nhất quán |

### Batch

Một nguồn hữu hạn có thể chia thành chunk `[start,end)`, xử lý đồng thời qua `ExecutorService` rồi merge. Để đúng, mỗi record được gán đúng một chunk, mọi worker dùng cùng schema và quy tắc, phép merge bảo toàn ngữ nghĩa. Nếu file rất lớn, không `collect(toList())` toàn bộ trước khi chia chỉ để có thể gọi `parallelStream()`.

### Streaming

Một stream vô hạn không có điểm “đã đọc hết”. Concurrency có thể diễn ra qua nhiều partition, key hoặc cửa sổ thời gian; asynchronous I/O giúp overlap lúc chờ hồ sơ khách hàng; parallelism qua nhiều operator/task.

Nhưng cửa sổ `[10:00,10:05)` phải dùng **event time và watermark** theo hợp đồng. Request enrich hoàn thành muộn **không được tự biến** một event 10:04 thành event thuộc cửa sổ 10:06. Async I/O có thể làm đổi thứ tự hoàn thành và tăng thời gian chờ trước watermark hoặc checkpoint, nên cần quản lý in-flight và state.

### Hệ phân tán

Nhiều máy cùng thực thi đúng nghĩa song song, nhưng cũng tăng những vấn đề **không có trong một vòng lặp đơn máy**: độ trễ mạng, retry do node chết, data shuffle, partition skew và trạng thái không cùng thời điểm.

Một worker chạy 20 request/giây có thể an toàn, nhưng 30 worker chạy cùng quota có thể tạo **600 request/giây** đến dịch vụ hồ sơ. Giới hạn concurrency và rate limit cần xem xét **toàn cụm**, không chỉ theo thread pool trên một node.

Không đồng nhất `parallelStream()` của Java với Spark/Flink hay một engine phân tán: Java Stream không tự cung cấp global shuffle, checkpoint, event-time watermark hoặc giao thức commit xuyên máy.

## 17. Định lượng hiệu quả: latency, throughput và giới hạn tăng tốc

### Latency không phải throughput

- **Latency:** mất bao lâu để một bản ghi/yêu cầu có kết quả.
- **Throughput:** xử lý được bao nhiêu bản ghi/yêu cầu trên một đơn vị thời gian.
- **Concurrency / in-flight:** có bao nhiêu tác vụ đang chạy hoặc đang chờ hoàn tất.
- **Utilization:** CPU/connection/disk/bộ nhớ được sử dụng tới mức nào.

Ví dụ một request lookup có thời gian đợi trung bình `L=0,1 giây`. Một worker blocking tuần tự có thể hoàn tất xấp xỉ 10 request/giây trong điều kiện lý tưởng. Nếu có 4 request in-flight được phục vụ độc lập, throughput lý thuyết có thể cao hơn, nhưng sẽ bị giới hạn bởi rate limit, network, server, xử lý callback, queue và nguồn. **Không suy từ “4 worker” ra latency của từng request giảm bốn lần**.

Theo một cách nhìn gần đúng trong trạng thái ổn định:

\[
\text{inFlight}\approx \text{throughput}\times\text{latency}.
\]

Đây là quan hệ thường gắn với **Little's law** khi định nghĩa cùng tập việc và cùng khoảng đo ổn định, không phải công thức cho phép tạo queue vô hạn. Nếu latency tăng khi quá tải, tăng in-flight có thể gây vòng lặp xấu: queue lớn hơn, deadline nhiều hơn và retry càng đẩy tải lên.

### Amdahl và phần tuần tự

Nếu tỷ lệ `f` công việc bắt buộc tuần tự và phần còn lại có thể chia đều lý tưởng cho `P` lõi:

\[
\operatorname{Speedup}(P)\le
\frac{1}{f+(1-f)/P}.
\]

Với `f=0,2` và `P=4`:

\[
\operatorname{Speedup}(4)\le
\frac{1}{0,2+0,8/4}=2,5.
\]

Đây là **giới hạn lý tưởng** chưa tính scheduling, serialize, merge, GC và I/O. Nếu pipeline dành 20% thời gian cho phần tuần tự hoặc sink không thể song song, bốn lõi không tự làm toàn bộ job nhanh gấp bốn.

### Đo trước khi tăng concurrency

Nên ghi `records_in/s`, `records_out/s`, `p50/p95/p99_latency`, `active_workers`, `in_flight`, `queue_depth`, `CPU_utilization`, `GC_pause`, `rate_limit_rejected`, `retry_count`, `sink_commit_latency` và `result_mismatch_count`.

Chạy benchmark trên **cùng dữ liệu, cùng quy tắc lọc, cùng snapshot tham chiếu**; báo cáo cả kết quả chính xác và chi phí. Một cấu hình throughput cao nhưng tạo sai lệch nhóm do race/retry không được coi là tối ưu.

## 18. Checklist thiết kế an toàn

| Câu hỏi | Cần trả lời trước khi triển khai |
|---|---|
| Stage chậm vì CPU hay chờ I/O? | Dùng số liệu đo thay vì suy đoán |
| Đầu vào có chia độc lập được không? | Chunk/partition bao phủ nguồn, dedup và khóa rõ |
| Phần nào cần giữ thứ tự? | Chốt source order, tie-break, window/event time |
| State thuộc về ai? | Task-local, keyed owner hoặc concurrent data structure |
| Phép merge có đúng không? | `SUM/COUNT`, `AVG(sum,count)`, distinct/join/top K có quy tắc riêng |
| Task bất đồng bộ chặn thread nào? | Caller, worker, event loop và điểm `get()/join()` |
| Có giới hạn tổng tác vụ không? | Worker, in-flight, queue bytes, timeout |
| Có giới hạn quota của hệ ngoài không? | Rate limit, connection, retry budget toàn cụm |
| Một tác vụ lỗi thì sao? | Fail, retry, quarantine, partial result và timeout |
| Task bị hủy có thực sự dừng không? | Interruption/cancellation/cooperative cleanup |
| Retry có tạo kết quả trùng không? | Idempotency key, partial ID, checkpoint, transaction |
| Khi nào output được công bố? | Chỉ khi đủ task, đối soát PASS và commit đúng |
| Có thể tái lập không? | Input snapshot, schema/version, timezone, reference snapshot |

**Mẫu tư duy:** chọn **mô hình thực thi** trước, sau đó chốt **giới hạn tài nguyên**, **sở hữu state**, **hợp đồng lỗi** và **phép đối soát**. Không bắt đầu bằng số thread rồi suy ra kiến trúc.

## 19. Các lỗi tư duy thường gặp

| Nhận định sai | Vì sao sai? | Cách hiểu đúng |
|---|---|---|
| “Có nhiều thread tức là song song.” | OS có thể chỉ chạy một thread tại một thời điểm | Nhiều thread tạo khả năng concurrency; parallelism còn phụ thuộc lõi và scheduling |
| “Async luôn non-blocking.” | `supplyAsync` có thể chỉ đẩy blocking I/O sang worker | Caller không block ngay, nhưng worker có thể vẫn block |
| “Gọi `Future.get()` là async.” | `get()` có thể block caller | Future là handle của kết quả; async benefit tùy cách sử dụng |
| “`parallelStream()` luôn nhanh hơn.” | Overhead và tài nguyên có thể vượt lợi ích | Benchmark trên tải thực và đúng phép reduction |
| “`HashMap` local của mỗi task vẫn nguy hiểm.” | Không có hai thread cùng sửa thì không có race trên chính map đó | Thread confinement thường đơn giản và an toàn |
| “`volatile` biến `count++` thành atomic.” | Đọc–cộng–ghi là nhiều thao tác | Dùng atomic update hoặc owner duy nhất phù hợp |
| “`ConcurrentHashMap` bảo đảm mọi update nghiệp vụ nguyên tử.” | Hai khóa/field có thể cần transaction | Thiết kế atomicity theo toàn bộ thay đổi nghiệp vụ |
| “Thứ tự task hoàn thành chính là thứ tự input.” | Latency mỗi task khác nhau | Gắn ordinal/chunkId và reorder khi cần |
| “4 thread thì tối đa 4 task trong bộ nhớ.” | Queue của pool có thể không giới hạn | Cần max in-flight/queue cap riêng |
| “Retry request đọc vô hại nên không cần kiểm soát.” | Vẫn có thể vượt quota và làm tăng lỗi | Backoff, deadline và retry budget |
| “Một task thành công nghĩa là báo cáo đủ.” | Chunk khác có thể lỗi/chưa xong | Chờ đủ task và đối soát trước commit |
| “Streaming song song giống batch song song.” | Stream còn lateness, window và replay | Quản lý event time, watermark, checkpoint và state |

## 20. Ma trận kiểm thử khi chuyển từ tuần tự sang concurrent/async

| Trường hợp | Điều cần xác minh |
|---|---|
| Input rỗng | Trả kết quả rỗng đúng; không gửi request thừa |
| Một record | Chạy đúng khi concurrency=1; không có deadlock |
| N record, worker=1 vs worker=2/4 | Giá trị nghiệp vụ bằng nhau |
| Completion đảo thứ tự | Output giữ đúng order nếu contract yêu cầu |
| Hai record cùng khóa | Merge/dedup theo khóa đúng, không mất update |
| Task ném exception | Không coi một phần output là thành công |
| Task treo/quá deadline | Job có đường timeout, không chiếm tài nguyên vô hạn |
| `Future.cancel` không dừng remote call | Không giả định task đã dừng; xử lý completion muộn |
| Queue nhiều hơn năng lực worker | Backpressure giữ hạn mức in-flight và byte |
| `429`/`503` | Retry có giới hạn, không tạo retry storm |
| Sink commit xong trước khi checkpoint | Replay không ghi trùng delta |
| Multi-key update | Giao thức atomic/transaction không để trạng thái nửa cũ nửa mới |
| `SUM/AVG` khi chia chunk | Kết quả theo từng khóa bằng oracle một lượt |
| `COUNT(DISTINCT)` xuyên chunk | Không cộng distinct count cục bộ sai |
| Event time đến sai thứ tự | Gán cửa sổ theo timestamp, không theo completion |
| Worker thay đổi timezone/default locale | Quy tắc parse và group không đổi |
| Worker tăng lên nhiều node | Quota tổng và idempotency vẫn được giữ |
| Chạy lại cùng snapshot | Kết quả canonical theo khóa không đổi |

### Đối soát theo pipeline, không chỉ theo tổng cuối

Giả sử nguồn có `recordsRead` bản ghi, được validate và phân tuyến hoàn toàn:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected}.
\]

Nếu `recordsAccepted` chứa các payment đã dedup, sau khi lọc:

\[
\mathrm{recordsAcceptedUnique}
=\mathrm{recordsPaid}+\mathrm{recordsOther}.
\]

Với phép group theo khách mà mỗi payment PAID đóng góp đúng một nhóm:

\[
\sum_k \mathrm{groupCount}[k]=\mathrm{recordsPaid}.
\]

Nếu chuyển sang xử lý đồng thời, phải giữ những bất biến này **bất kể số worker hoặc thứ tự hoàn thành**. Khi có replay, correction hoặc join một-nhiều, cần điều chỉnh phạm vi và phương trình cho đúng nghiệp vụ.

### Property-based/metamorphic testing

Với tập đầu vào hợp lệ `R`, chia thành `R_1,...,R_n` không chồng lặp rồi so:

\[
\mathrm{Direct}(R)
=\mathrm{Merge}(\mathrm{Partial}(R_1),...,\mathrm{Partial}(R_n)).
\]

Đổi chunk size, worker count, thứ tự hoàn thành và thứ tự merge (khi phép merge giao hoán) vẫn phải cho cùng kết quả. Nếu yêu cầu first-wins hoặc sort ổn định, phép kiểm thử phải giữ thêm ordinal/tie-break, không chỉ so `SUM`.

## 21. Quy trình lựa chọn mô hình thực thi

1. **Xác định nghiệp vụ:** khóa nhóm, thứ tự, kết quả, độ trễ và tính đầy đủ yêu cầu.
2. **Đo bottleneck:** CPU, chờ I/O, queue, network, memory, GC, sink.
3. **Chia dữ liệu đúng:** xác định task/partition/chunk độc lập và phụ thuộc cần merge.
4. **Chọn concurrency:** nhiều task được điều phối cùng giai đoạn nếu phù hợp với nguồn và deadline.
5. **Chọn parallelism:** tăng worker cho CPU-bound khi có đủ lõi và phép tính có thể chia an toàn.
6. **Chọn asynchrony:** dùng future/callback/non-blocking I/O khi caller có việc hữu ích khác hoặc cần overlap nhiều I/O; nhận diện điểm blocking ẩn.
7. **Giới hạn tài nguyên:** worker, in-flight, byte queue, connection, rate, timeout và retry toàn cụm.
8. **Sở hữu state rõ:** task-local + merge, per-key owner hoặc giao thức concurrent update an toàn.
9. **Thiết kế lỗi/khôi phục:** cancellation, idempotent retries, staging/checkpoint và chỉ publish khi đủ điều kiện.
10. **Đối soát trước khi tối ưu:** so với phiên bản tuần tự/oracle, kiểm tra kết quả theo khóa và benchmark end-to-end.

Kết quả của bước thiết kế nên là một sơ đồ thực thi, ranh giới task, quy tắc state/merge, các hạn mức, chính sách lỗi và các chỉ số xác minh. **Đừng bắt đầu bằng câu hỏi “cần bao nhiêu thread?” khi chưa biết đang muốn giải quyết chờ I/O hay tải CPU.**

## 22. Bài tập vận dụng

**Bài 1 — Phân loại khái niệm.** Một chương trình chạy trên một lõi CPU và xen kẽ xử lý ba request; một chương trình khác chia phép mã hóa thành bốn chunk chạy trên bốn lõi; một API trả `CompletableFuture` nhưng dùng worker gọi HTTP chặn. Với mỗi trường hợp, hãy chỉ rõ concurrency, parallelism, asynchrony và loại thread bị chặn.

**Bài 2 — Java 17 và hiệu năng.** Chạy `ConcurrencyParallelAsyncExample` với pool 1, 2 và 4 worker, đo thời gian từ lúc bắt đầu đến khi có cùng kết quả. Giải thích tại sao kết quả không đổi nhưng thời gian biến động; thêm một API giả lập có độ trễ không đều mà vẫn giữ đúng thứ tự output.

**Bài 3 — Async composition.** Hai request độc lập lấy `CustomerProfile` và `RiskLevel`, request thứ ba chỉ được thực hiện sau khi có cả hai. Hãy dùng `thenCombine`/`thenCompose` để diễn đạt phụ thuộc và thêm timeout, xử lý `404` khác `503`. Không tự chuyển lỗi tra cứu thành dữ liệu hợp lệ.

**Bài 4 — Race condition.** Dùng `parallelStream().forEach` cập nhật một `HashMap<String, BigDecimal>` chung. Tạo bộ kiểm thử chứng minh kết quả có nguy cơ sai. Thay bằng `Collectors.toMap` có hàm merge hoặc partial map riêng, rồi so với bản tuần tự theo từng khách hàng.

**Bài 5 — Bounded concurrency.** Source tạo 5.000 task/giây, worker pool xử lý được 3.000 task/giây. Tính tốc độ tăng backlog nếu queue không giới hạn. Thiết kế max in-flight, backpressure và timeout; làm rõ tại sao bốn thread không tự khống chế queue.

**Bài 6 — CPU-bound vs I/O-bound.** Một bước parse mất 4 ms CPU/record, bước tra cứu API chờ 100 ms và có quota 50 request/giây. Đề xuất sơ đồ với số worker/queue/rate limit có lý do, chỉ ra vị trí nên batch/cache và vị trí cần parallel reduction. Không giả định tăng concurrency có thể vượt quota.

**Bài 7 — Streaming và event time.** Một event thanh toán có `eventTime=10:04` nhưng yêu cầu async lookup chỉ hoàn tất lúc 10:08. Cửa sổ tumbling 5 phút nào cần nhận event này? Mô tả cách watermark, late event, async in-flight và checkpoint tương tác; xử lý nếu window đã chốt.

**Bài 8 — Retry và đúng một lần ở sink.** Chunk A ghi một partial `sum=100` rồi worker chết trước checkpoint. Task mới chạy lại và gửi cùng partial. Hãy phân biệt concurrency với idempotency, thiết kế `chunkId/attemptId` và cơ chế commit sao cho báo cáo cuối không cộng 200.

**Bài 9 — Tính số học song song.** Cho ba giá trị dấu phẩy động `1e16`, `-1e16` và `1`. So sánh hai cách đặt ngoặc khi cộng `double`, rồi đề xuất cách tổng hợp số tiền bằng `BigDecimal`; giải thích điều kiện để kết quả độc lập cách chia partition.

**Bài 10 — Đọc dấu hiệu deadlock.** Một task trong pool một thread submit một task con **vào cùng pool**, rồi gọi `Future.get()` đợi task con. Giải thích vì sao có thể kẹt, sau đó đề xuất cách bỏ blocking wait, thay cấu trúc phụ thuộc hoặc dùng executor phù hợp.

### Ghi nhớ

**Đồng thời** là tổ chức nhiều tác vụ cùng tiến triển; **song song** là thực thi nhiều tác vụ thật sự cùng lúc; **bất đồng bộ** là khởi tạo công việc mà không phải chờ kết quả ngay tại điểm gọi. Chúng có thể kết hợp nhưng không thay thế nhau. Trong `DATA_PROCESSING`, cần chọn cách làm theo bản chất CPU/I/O, giữ trạng thái và phép merge đúng, hạn chế in-flight/queue, quản lý thứ tự–timeout–retry và đối soát kết quả trước khi kết luận pipeline đã được tối ưu an toàn.
