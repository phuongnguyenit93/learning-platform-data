# Truyền Executor tường minh cho công việc cần giới hạn tài nguyên

## 1. Tại sao cần chọn Executor thay vì để Java tự quyết định?

Trong module **DATA_PROCESSING**, một pipeline thường đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm rồi tổng hợp kết quả bằng **Java Collections và Stream API**. Khi chuyển các giai đoạn sang xử lý bất đồng bộ, hệ thống cần quyết định **công việc chạy ở đâu**, **bao nhiêu công việc được chạy cùng lúc** và **điều gì xảy ra khi quá tải**.

Java cho phép viết:

```java
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(() -> calculate());
```

Không truyền `Executor`, tác vụ bất đồng bộ thường chạy trên `ForkJoinPool.commonPool()`. Đây là vùng tài nguyên dùng chung trong tiến trình. Nếu `calculate()` đọc tệp lớn, gọi HTTP blocking hoặc tính toán rất nặng, tác vụ có thể cạnh tranh với công việc khác và khiến việc đo đạc, cô lập tải trở nên khó khăn. Tùy cấu hình môi trường, Java có thể dùng cơ chế dự phòng khác thay vì common pool; không nên xây dựng hợp đồng tài nguyên dựa trên mặc định này.

Khi **truyền Executor tường minh**, ta thể hiện ngay trong mã: “giai đoạn này được phép dùng bao nhiêu thread và chờ trong hàng đợi như thế nào”. Đây là kỹ thuật nền tảng để điều tiết tải trong pipeline batch, giảm ảnh hưởng chéo giữa các tác vụ và làm rõ trách nhiệm quản lý vòng đời.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Hiểu `Executor`, `ExecutorService` và `ThreadPoolExecutor` khác nhau ở điểm nào.
2. Chọn chính xác các overload có tham số `Executor` trong `CompletableFuture`.
3. Thiết lập giới hạn thread, hàng đợi và hành vi khi từ chối công việc.
4. Tách nhóm thread cho I/O blocking và cho tính toán CPU; giới hạn thêm số yêu cầu đang xử lý nếu cần.
5. Xử lý quá tải, ngoại lệ, hủy, timeout, shutdown và kiểm chứng kết quả pipeline.

## 2. Phân biệt ba thành phần quản lý thực thi

| Thành phần | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| `Executor` | Hợp đồng tối thiểu `execute(Runnable)` để giao công việc | Không quy định cụ thể có bao nhiêu thread, queue hay vòng đời |
| `ExecutorService` | Mở rộng `Executor` với `submit`, `shutdown`, `awaitTermination`, ... | Phù hợp với nhóm worker cần tạo, sử dụng và đóng có kiểm soát |
| `ThreadPoolExecutor` | Hiện thực cho phép cấu hình `corePoolSize`, `maximumPoolSize`, queue, thread factory, chính sách từ chối | Hữu ích khi cần giới hạn chính xác số thread và dung lượng queue |

Một `Executor` là **cách thực thi**, không tự biểu diễn số yêu cầu HTTP đồng thời, số kết nối DB hay dung lượng bộ nhớ. Ví dụ một request có thể gửi đi theo API HTTP non-blocking rồi chờ kết quả mà không chiếm thread thường xuyên; giới hạn 4 thread callback **không đồng nghĩa** chỉ có 4 request được gửi đi. Muốn giới hạn tài nguyên bên ngoài, còn cần connection pool, semaphore, rate limiter hoặc cơ chế điều phối tương ứng.

## 3. Các phương thức CompletableFuture nhận Executor tường minh

```java
Executor ioExecutor = ...;
Executor cpuExecutor = ...;

CompletableFuture<Input> source =
        CompletableFuture.supplyAsync(() -> readBlocking(), ioExecutor);

CompletableFuture<Output> processed =
        source.thenApplyAsync(input -> compute(input), cpuExecutor);
```

Các nhóm API đáng chú ý:

| API | Cách dùng với Executor |
| --- | --- |
| `supplyAsync(supplier, executor)` | Lập lịch một hàm tạo kết quả |
| `runAsync(runnable, executor)` | Lập lịch công việc không trả giá trị |
| `thenApplyAsync(fn, executor)` | Chuyển kết quả sang bước tính toán trên executor đã chọn |
| `thenAcceptAsync(consumer, executor)` | Tiêu thụ kết quả, không trả giá trị |
| `thenRunAsync(action, executor)` | Chạy bước tiếp theo không dùng giá trị trước |
| `thenComposeAsync(fn, executor)` | Lập lịch hàm trả về một stage mới và nối vào pipeline |
| `thenCombineAsync(other, fn, executor)` | Kết hợp hai stage khi cả hai hoàn thành, lập lịch hàm kết hợp trên executor |
| `handleAsync(fn, executor)` | Xử lý cả thành công và lỗi trên executor đã chọn |
| `whenCompleteAsync(action, executor)` | Chạy callback quan sát kết quả hoặc lỗi trên executor đã chọn |

**Phân biệt `thenApply` và `thenApplyAsync`:**

```java
CompletableFuture<Parsed> a =
        readFuture.thenApply(raw -> parse(raw));

CompletableFuture<Parsed> b =
        readFuture.thenApplyAsync(raw -> parse(raw), cpuExecutor);
```

Với `thenApply`, callback có thể chạy ngay trên thread vừa hoàn tất giai đoạn trước hoặc thread đang đăng ký callback. Nếu đó là thread I/O, phép `parse` nặng có thể giữ thread I/O lâu hơn dự kiến. `thenApplyAsync(..., cpuExecutor)` diễn đạt rõ yêu cầu **lập lịch bước parse trên CPU executor**.

Ngược lại, các callback rất ngắn chỉ để ghi số đếm hoặc chuyển trạng thái đôi khi dùng biến thể không có hậu tố `Async` là hợp lý. Không phải mọi bước đều cần chuyển thread. Tuy nhiên, nếu cần **cô lập tài nguyên và dự đoán nơi chạy**, hãy nêu `Executor` ngay tại ranh giới của bước tốn tài nguyên.

> **Cần nhớ:** `thenComposeAsync` kiểm soát nơi thực thi *hàm tạo stage tiếp theo*, nhưng công việc bất đồng bộ bên trong stage đó vẫn phụ thuộc vào executor/client mà chính stage đó sử dụng.

## 4. Executor giới hạn thread và queue

`Executors.newFixedThreadPool(4)` giới hạn 4 worker thread nhưng sử dụng hàng đợi công việc không giới hạn dung lượng ở mức cấu hình API. Nếu liên tục nộp việc nhanh hơn khả năng xử lý, bộ nhớ có thể tăng dù số thread vẫn là 4.

Để **giới hạn cả số thread lẫn số công việc chờ**, dùng `ThreadPoolExecutor` với hàng đợi hữu hạn:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.ThreadFactory;

public static ExecutorService newBoundedExecutor(
        String prefix, int threads, int queuedTasks) {

    AtomicInteger sequence = new AtomicInteger();
    ThreadFactory factory = task ->
            new Thread(task, prefix + "-" + sequence.incrementAndGet());

    return new ThreadPoolExecutor(
            threads,
            threads,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(queuedTasks),
            factory,
            new ThreadPoolExecutor.AbortPolicy()
    );
}
```

Ví dụ `newBoundedExecutor("io", 4, 16)` cho tối đa 4 tác vụ **đang thực thi** trong pool và tối đa 16 tác vụ **xếp hàng chờ**. Nếu cả hai đều kín, `AbortPolicy` sẽ từ chối yêu cầu mới bằng `RejectedExecutionException`. Chính sách này giúp phát hiện quá tải để hệ thống điều tiết nguồn vào.

### Vì sao các chính sách từ chối quan trọng?

| Chính sách | Hành vi | Hệ quả vận hành |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Phù hợp khi phải báo rõ lỗi quá tải cho tầng gọi |
| `CallerRunsPolicy` | Thread nộp công việc tự chạy tác vụ khi pool còn hoạt động và không nhận thêm được | Có thể làm chậm nguồn nộp việc, nhưng nguy hiểm nếu thread đó là event loop, UI hoặc thread phải phản hồi nhanh |
| `DiscardPolicy` | Bỏ công việc bị từ chối mà không báo lỗi | Dễ gây mất dữ liệu; không thích hợp cho pipeline cần kiểm chứng đầy đủ |
| `DiscardOldestPolicy` | Loại công việc cũ nhất trong queue rồi thử lại | Có thể mất tác vụ trước; cần hợp đồng nghiệp vụ đặc biệt rõ |

Với `CompletableFuture`, các chính sách **bỏ việc âm thầm** đặc biệt nguy hiểm: stage có thể không được chạy để hoàn tất kết quả như mong đợi. Đối với xử lý dữ liệu, thường ưu tiên **từ chối có thể quan sát** hoặc chủ động chặn/giảm nhịp ở tầng nhận việc.

## 5. Ví dụ Java 11: truyền rõ I/O Executor và CPU Executor

Giả sử tệp `sales.csv` chứa dữ liệu:

```csv
region,amount
HN,120000
HCM,80000
HN,250000
DN,45000
```

Nhiệm vụ là đọc file (giai đoạn có thể **chờ I/O**) rồi chuẩn hóa khu vực, cộng doanh thu (giai đoạn **thiên về CPU**). Code sau là một chương trình **Java 11+**, tự chứa, có thể đưa vào một file `ExplicitExecutorDemo.java` để chạy:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ExplicitExecutorDemo {
    private static ExecutorService boundedPool(
            String name, int workers, int queueCapacity) {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory namedFactory = task ->
                new Thread(task, name + "-" + sequence.incrementAndGet());

        return new ThreadPoolExecutor(
                workers, workers, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                namedFactory, new ThreadPoolExecutor.AbortPolicy());
    }

    private static CompletableFuture<Map<String, Long>> processFile(
            Path path, Executor ioExecutor, Executor cpuExecutor) {

        CompletableFuture<List<String>> loaded =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        return Files.readAllLines(path, StandardCharsets.UTF_8);
                    } catch (IOException ex) {
                        throw new UncheckedIOException(
                                "Không đọc được file " + path, ex);
                    }
                }, ioExecutor);

        return loaded.thenApplyAsync(
                ExplicitExecutorDemo::aggregateByRegion,
                cpuExecutor
        );
    }

    private static Map<String, Long> aggregateByRegion(List<String> lines) {
        Map<String, Long> totals = new HashMap<>();

        for (String line : lines) {
            String value = line.trim();
            if (value.isEmpty() ||
                    value.equalsIgnoreCase("region,amount")) {
                continue;
            }

            String[] fields = value.split(",", -1);
            if (fields.length != 2 || fields[0].trim().isEmpty()) {
                throw new IllegalArgumentException(
                        "Dòng dữ liệu không hợp lệ: " + line);
            }

            String region = fields[0].trim().toUpperCase(Locale.ROOT);
            long amount = Long.parseLong(fields[1].trim());
            totals.merge(region, amount, Math::addExact);
        }
        return totals;
    }

    private static void stop(ExecutorService pool) {
        pool.shutdown(); // Không nhận thêm tác vụ mới.
        try {
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                pool.shutdownNow(); // Cố gắng ngắt tác vụ còn chạy.
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println("Cách chạy: java ExplicitExecutorDemo sales.csv");
            return;
        }

        int cpuWorkers = Math.max(
                1, Runtime.getRuntime().availableProcessors());
        ExecutorService ioPool = boundedPool("io", 4, 16);
        ExecutorService cpuPool = boundedPool("cpu", cpuWorkers, 32);

        try {
            CompletableFuture<Map<String, Long>> future =
                    processFile(Paths.get(args[0]), ioPool, cpuPool);

            // Chờ ở ranh giới ngoài cùng của ứng dụng batch.
            Map<String, Long> result = future.get(30, TimeUnit.SECONDS);
            System.out.println(new TreeMap<>(result));
            // {DN=45000, HCM=80000, HN=370000}
        } finally {
            stop(ioPool);
            stop(cpuPool);
        }
    }
}
```

### Phân tích luồng thực thi

1. `supplyAsync(..., ioExecutor)` đặt công việc đọc trên pool `io`. `Files.readAllLines` là lời gọi blocking dù API ngoài trả `CompletableFuture`.
2. `thenApplyAsync(..., cpuExecutor)` đặt việc chuẩn hóa và tổng hợp trên pool `cpu` sau khi đọc thành công. Nếu bước đọc lỗi, phần tổng hợp không chạy.
3. `Math.addExact` giúp phát hiện tràn số `long` thay vì trả tổng sai một cách âm thầm.
4. `get(30, TimeUnit.SECONDS)` có thể chặn **thread `main`**; điều này được chấp nhận ở ranh giới cuối của ví dụ batch, nhưng không nên đưa `get()` vào chính worker rồi đợi tác vụ con.
5. Hai pool được đóng trong `finally`. Lệnh `shutdownNow()` là yêu cầu ngắt với nỗ lực tốt nhất, không bảo đảm mọi thao tác I/O bị ngắt ngay.

Ở ví dụ này, đọc cả file giúp tập trung vào cách truyền executor. Với file lớn, `Files.readAllLines` có thể chiếm nhiều bộ nhớ; cần chuyển sang đọc theo **batch nhỏ** và giới hạn số batch đang chờ tính toán. Chỉ giới hạn thread/queue chưa đủ nếu mỗi tác vụ giữ một đối tượng trung gian rất lớn.

### Sơ đồ các vùng tài nguyên

```mermaid
flowchart LR
    A["Nguồn file / yêu cầu"] --> B["I/O pool<br/>4 worker; queue 16"]
    B --> C["Đọc dữ liệu blocking"]
    C --> D["CompletableFuture hoàn tất"]
    D --> E["CPU pool<br/>workers gần số lõi; queue 32"]
    E --> F["Chuẩn hóa, lọc, grouping/tổng hợp"]
    F --> G["Kết quả hoặc lỗi"]
    B -. "Queue đầy" .-> H["RejectedExecutionException"]
    E -. "Queue đầy" .-> H
```

Trong pipeline thực tế, kết quả có thể được thu thập bằng `Collectors.groupingBy(..., Collectors.summingLong(...))` khi dữ liệu đã ở bộ nhớ, nhưng phép `collect()` vẫn cần chạy trên vùng thực thi dành cho CPU nếu việc tổng hợp nặng.

## 6. Hai loại giới hạn: thread pool và công việc đang xử lý

Một nhầm lẫn thường gặp là xem `newFixedThreadPool(4)` như giới hạn tổng cộng 4 yêu cầu đang chờ. Trên thực tế có thể có 4 yêu cầu đang chạy và **rất nhiều** yêu cầu vẫn đang xếp hàng.

Giả sử mỗi pipeline đọc file rồi tạo `List<String>` lớn và chờ CPU pool. Lúc này cần giới hạn **số pipeline đang hoạt động** (*in-flight*), không chỉ số thread của từng pool.

Một cách đơn giản trong chương trình batch với **nguồn điều phối đồng bộ** là dùng `Semaphore`:

```java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Semaphore;

// Giả sử processFile(...) là phương thức ở ví dụ mục 5.
// files là List<Path> hữu hạn, hai executor đã được tạo trước.
Semaphore permits = new Semaphore(8);
List<CompletableFuture<Map<String, Long>>> futures = new ArrayList<>();

for (Path path : files) {
    permits.acquire(); // Chờ ở thread điều phối, trước khi tạo thêm việc.
    try {
        CompletableFuture<Map<String, Long>> task =
                processFile(path, ioPool, cpuPool);
        task.whenComplete((result, error) -> permits.release());
        futures.add(task);
    } catch (RuntimeException ex) {
        permits.release();
        throw ex;
    }
}

CompletableFuture<Void> all = CompletableFuture.allOf(
        futures.toArray(new CompletableFuture<?>[0]));
all.join(); // Chỉ ở ranh giới điều phối sau khi đã nộp việc.
```

Đoạn minh họa này đặt trần **8 pipeline chưa hoàn thành**. Khi một pipeline kết thúc, callback trả lại một quyền; vòng lặp có thể nộp file kế tiếp. `whenComplete` được dùng để dọn dẹp quyền ngay cả khi Future kết thúc với lỗi.

Giới hạn này đặc biệt có ích khi mỗi pipeline giữ nhiều dữ liệu trong bộ nhớ hoặc sử dụng connection. Nhưng `Semaphore(8)` **không thay thế** giới hạn connection của database, không điều tiết tốc độ theo giây và không xử lý phân tán giữa nhiều tiến trình. Nếu đọc từ API hoặc DB, hãy phối hợp thêm connection pool, rate limit hoặc tín hiệu backpressure từ nguồn.

**Giới hạn của đoạn mã:** nếu một tác vụ bị kẹt vĩnh viễn, quyền `Semaphore` có thể không được trả và thread điều phối vẫn chờ. Cần timeout thực sự ở tầng I/O, giám sát tác vụ kẹt và phương án dừng batch. Với hệ thống server có event loop, không được gọi `acquire()` chặn trên event loop; hãy dùng cơ chế giới hạn bất đồng bộ hoặc điều phối ở thread phù hợp.

## 7. Vì sao không dùng Executor mặc định cho mọi bước?

So sánh hai cách:

```java
// Thiếu khả năng kiểm soát nơi chạy.
CompletableFuture<Summary> accidental =
        CompletableFuture.supplyAsync(() -> readFromDatabase())
                .thenApplyAsync(rows -> summarize(rows));

// Có hợp đồng tài nguyên rõ ràng.
CompletableFuture<Summary> deliberate =
        CompletableFuture.supplyAsync(
                () -> readFromDatabase(), ioExecutor)
                .thenApplyAsync(rows -> summarize(rows), cpuExecutor);
```

Ở cách đầu, cả hai bước đều dựa vào executor mặc định cho các stage bất đồng bộ; tác vụ đọc DB blocking có thể chiếm worker mà các công việc khác đang cần. Ở cách thứ hai, ta có thể thay đổi độc lập số thread, queue, cách xử lý quá tải và metrics cho mỗi vùng.

`readFromDatabase` và `summarize` chỉ là tên hàm tượng trưng trong đoạn so sánh này; ví dụ đầy đủ có thể chạy nằm ở mục 5.

Một ngoại lệ cần cân nhắc: nếu đang dùng **API I/O không chặn** (chẳng hạn HTTP client trả Future mà không giữ một worker trong suốt lúc chờ mạng), việc ném một lambda gọi API đó sang ioPool có thể không tạo ra giới hạn yêu cầu như mong muốn. Hãy điều khiển đồng thời ở chính client hoặc trước khi gửi yêu cầu, rồi chuyển **bước xử lý phản hồi tốn CPU** sang cpuPool:

```java
// client.sendAsync(...) thực hiện I/O bất đồng bộ thực sự.
// Tùy ứng dụng, giới hạn số request bằng semaphore/rate limiter
// trước khi gọi client.sendAsync(...).
CompletableFuture<Parsed> parsed =
        client.sendAsync(request, bodyHandler)
                .thenApplyAsync(
                        response -> parseBody(response.body()),
                        cpuExecutor
                );
```

Ở đây `client`, `request`, `bodyHandler` và `parseBody` là các thành phần giả định của ví dụ tích hợp; chúng phải được khởi tạo theo API HTTP của dự án.

## 8. Xử lý quá tải và lỗi từ Executor

### 8.1. RejectedExecutionException có thể xuất hiện ở nhiều thời điểm

Với `AbortPolicy`, nếu pool đầy hoặc đã shutdown, việc nộp tác vụ có thể bị từ chối:

```java
try {
    CompletableFuture<Map<String, Long>> task =
            processFile(path, ioPool, cpuPool);
    // Sử dụng task hoặc đưa vào danh sách chờ kết quả.
} catch (java.util.concurrent.RejectedExecutionException ex) {
    System.err.println("Quá tải khi tiếp nhận file: " + path);
}
```

Cần nhớ: từ chối ngay khi gọi `supplyAsync` có thể xảy ra **đồng bộ**, nhưng việc nộp một stage `thenApplyAsync` có thể diễn ra **sau đó**, khi stage trước vừa hoàn thành. Trong trường hợp sau, Future đầu ra có thể hoàn thành với lỗi. Vì vậy, chỉ bọc lời gọi tạo Future trong `try/catch` là **chưa đủ**.

```java
CompletableFuture<Map<String, Long>> task =
        processFile(path, ioPool, cpuPool);

task.whenComplete((result, error) -> {
    if (error != null) {
        System.err.println("Không thể xử lý file " + path
                + ": " + error);
    }
});
```

Đối với hệ thống cần bảo toàn dữ liệu, hãy quyết định rõ khi nào **tạm dừng nguồn nhận việc**, khi nào **retry có giới hạn**, khi nào **đưa công việc sang hàng đợi bền vững** và khi nào **báo thất bại**. Không được coi một tác vụ bị từ chối là đã xử lý thành công.

### 8.2. Không biến mọi lỗi thành kết quả rỗng

```java
// Nguy hiểm nếu tạo báo cáo tài chính:
CompletableFuture<Map<String, Long>> silent =
        processFile(path, ioPool, cpuPool)
                .exceptionally(error -> java.util.Collections.emptyMap());
```

Một map rỗng có thể có nghĩa “file không có bản ghi” hoặc “file chưa từng được xử lý”. Nếu không phân biệt, tổng hợp cuối cùng sẽ thiếu dữ liệu mà trông vẫn hợp lệ. Có thể dùng kiểu kết quả chứa trạng thái thành công, số bản ghi lỗi và danh sách file thất bại hoặc truyền ngoại lệ cho tầng điều phối để quyết định.

### 8.3. Timeout không bảo đảm dừng tác vụ nền

```java
// Java 9+
CompletableFuture<Map<String, Long>> timed =
        processFile(path, ioPool, cpuPool)
                .orTimeout(10, TimeUnit.SECONDS);
```

`orTimeout` hoàn tất Future với lỗi nếu quá hạn, nhưng không bảo đảm hủy lời gọi I/O blocking hoặc ngắt worker tương ứng. Với DB và HTTP, cần **timeout thực tế của client/query**; với file, cần quản lý reader/stream và cách thoát khi có yêu cầu dừng. Tương tự, `CompletableFuture.cancel(true)` không bảo đảm interrupt được tác vụ đã khởi chạy trong pool.

### 8.4. Tránh deadlock do chờ cùng pool

```java
// Nguy cơ deadlock với pool chỉ có một thread:
pool.submit(() -> {
    java.util.concurrent.Future<Integer> inner =
            pool.submit(() -> 42);
    return inner.get(); // Worker duy nhất chờ chính công việc xếp hàng sau.
});
```

Đoạn mã mang tính cảnh báo và giả định `pool` là `ExecutorService` một worker. Thiết kế đúng là **biểu diễn phụ thuộc bằng các stage**, tránh để worker chặn khi đợi tác vụ được nộp vào chính pool của nó. Nếu bắt buộc dùng blocking `get()`, cần xác định thread chờ và khả năng chạy của công việc được chờ.

## 9. Quản lý vòng đời Executor

Executor thường được tạo ở **phạm vi dịch vụ hoặc một batch**, rồi tái sử dụng cho nhiều công việc. Tạo pool mới cho mỗi bản ghi hoặc mỗi request có thể dẫn đến quá nhiều thread, queue và tài nguyên khó kiểm soát.

### Khi ứng dụng batch kết thúc

Quy trình cơ bản:

1. Ngừng nhận hoặc nộp thêm công việc.
2. Theo dõi các Future đang xử lý, chờ chúng hoàn thành hoặc báo lỗi rõ ràng.
3. Gọi `shutdown()` để từ chối công việc mới và cho phép hoàn tất việc đã nhận.
4. Dùng `awaitTermination(timeout, unit)` để chờ có giới hạn; nếu quá hạn, có thể gọi `shutdownNow()` và xử lý những tác vụ chưa hoàn thành.
5. Đóng kết nối, tệp và client theo hợp đồng tài nguyên của chúng.

Một bẫy khi phối hợp nhiều executor là **đóng CPU pool quá sớm**: một Future ở I/O pool chưa hoàn thành vẫn có thể cần nộp bước `thenApplyAsync` vào CPU pool. Khi CPU pool đã shutdown, bước này sẽ bị từ chối. Vì vậy, trong dịch vụ thực, cần có tầng điều phối biết các pipeline đã hoàn thành hoặc bị hủy trước khi đóng các pool phụ thuộc.

### Cách dừng mẫu

```java
static void shutdownGracefully(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

Trong Java 21+, một số executor hỗ trợ cú pháp `try-with-resources` vì `ExecutorService` kế thừa `AutoCloseable`. Với Java 11 như ví dụ chính, hãy sử dụng `shutdown()` / `awaitTermination()` rõ ràng.

## 10. Đặc điểm Java 21: virtual threads và giới hạn tài nguyên

Virtual threads phù hợp với nhiều tác vụ I/O blocking, nhưng **`Executors.newVirtualThreadPerTaskExecutor()` không giới hạn số tác vụ được nhận theo một pool cố định**:

```java
// Java 21+, phù hợp khi thao tác chủ yếu chờ I/O.
try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() -> blockingDatabaseQuery());
    var rows = future.get();
}
```

`blockingDatabaseQuery()` là hàm minh họa. Virtual threads giảm chi phí duy trì một platform thread cho mỗi công việc chờ, nhưng không làm tăng số kết nối DB, băng thông mạng hoặc dung lượng bộ nhớ. Để bảo vệ DB có 8 kết nối, vẫn cần giới hạn request đang truy vấn (chẳng hạn connection pool hay `Semaphore(8)`).

Không nên dùng virtual threads để “tăng tốc” phép tính toán CPU nặng: số lõi máy vẫn hữu hạn. Khi cần điều phối mức song song cho phép biến đổi hoặc gom nhóm lớn, vẫn phải đặt giới hạn theo CPU hoặc dùng một executor tính toán thích hợp.

## 11. Kiểm chứng giới hạn và đo hiệu năng

Muốn biết việc truyền Executor tường minh đã giải quyết vấn đề gì, cần kiểm tra cả hiệu năng **và tính đúng đắn**.

| Điều cần đo | Câu hỏi kiểm chứng |
| --- | --- |
| `activeCount` | Có bao nhiêu thread trong `ThreadPoolExecutor` đang thực thi? |
| `getQueue().size()` | Hàng đợi có tăng liên tục, chạm ngưỡng thường xuyên không? |
| Rejection count | Có tác vụ bị từ chối? Chúng được retry, báo lỗi hay xử lý theo chính sách nào? |
| Throughput | Mỗi giây hoàn thành bao nhiêu file hoặc bản ghi? |
| Latency p95/p99 | Tác vụ chờ queue bao lâu, xử lý I/O/CPU bao lâu? |
| CPU, heap, GC | Tăng thread có gây tranh CPU hoặc giữ quá nhiều dữ liệu trung gian? |
| Connection/rate limit | Nguồn DB/API có bị quá nhiều kết nối hoặc giới hạn tốc độ? |
| Độ đúng đầu ra | Tổng theo khu vực, số dòng lỗi và danh sách file thiếu có khớp dữ liệu gốc? |

Với `ThreadPoolExecutor`, có thể lấy số liệu nhanh:

```java
ThreadPoolExecutor pool = (ThreadPoolExecutor) ioPool;
System.out.println("active = " + pool.getActiveCount());
System.out.println("queued = " + pool.getQueue().size());
System.out.println("completed = " + pool.getCompletedTaskCount());
```

Đây là các chỉ số mang tính **ảnh chụp tức thời**, không thay thế hệ thống metrics chuyên dụng. Khi đo, cần phân biệt thời gian chờ queue, thời gian I/O và thời gian CPU; nếu chỉ nhìn tổng latency, khó biết nút thắt ở đâu.

Ví dụ dữ liệu mục 5 phải cho tổng `HN = 370000`, `HCM = 80000`, `DN = 45000`. Kết quả không được thay đổi khi điều chỉnh số worker. Đối chiếu cả tình huống file thiếu, dòng lỗi, số tiền vượt giới hạn, queue đầy và một giai đoạn thất bại.

### Ghi chú về batch, streaming và phân tán

- **Batch:** giới hạn số file/batch đang nạp, số worker tính toán và bộ nhớ giữ bản ghi; ghi rõ file nào thành công hoặc thất bại trước khi kết sổ kết quả.
- **Streaming:** nguồn có thể liên tục đến; cần backpressure, giới hạn state, window và chính sách sự kiện trễ. Một Executor hữu hạn **không tự tạo ra** cơ chế streaming có cửa sổ và trạng thái.
- **Phân tán:** mỗi node có executor riêng; tổng giới hạn từ nhiều node có thể vượt khả năng DB/API dùng chung. Cần giới hạn ở tầng dùng chung hoặc cơ chế điều phối phân tán, đồng thời xử lý retry, duplicate, idempotency và kiểm chứng đầu ra.

Trong các pipeline có **join**, việc một nguồn chậm có thể làm dữ liệu trung gian tích tụ ở giai đoạn ghép. Cần giới hạn cả lượng dữ liệu đang chờ đối tác join, không chỉ số thread chạy hàm join.

## 12. Quy tắc ra quyết định nhanh

1. **Xác định công việc cần giới hạn:** tính toán CPU, đọc I/O blocking, gọi API non-blocking hay truy cập DB.
2. **Chọn Executor phù hợp:** dùng pool riêng cho nhóm tài nguyên khác nhau; truyền tường minh vào `supplyAsync` và các stage `...Async(..., executor)` tốn tài nguyên.
3. **Thiết lập queue hữu hạn:** với `ThreadPoolExecutor`, kiểm soát dung lượng và chính sách khi đầy.
4. **Giới hạn in-flight ở tầng nguồn:** dùng semaphore/connection pool/rate limiter khi pool thread không đủ để bảo vệ tài nguyên.
5. **Chọn cách báo quá tải:** từ chối có thể quan sát, tạm dừng tiếp nhận hoặc retry có giới hạn theo nghiệp vụ; không âm thầm bỏ dữ liệu.
6. **Bảo đảm vòng đời:** hoàn tất các stage còn phụ thuộc executor trước khi shutdown; giải phóng I/O và dọn dẹp tài nguyên.
7. **Đo và kiểm chứng:** theo dõi thời gian chờ queue, throughput, p95/p99, tài nguyên và đối chiếu kết quả tổng hợp.

**Ghi nhớ:** truyền `Executor` tường minh cho biết **công việc được chạy trên tài nguyên nào**. Muốn giới hạn tải thật sự, cần đồng thời kiểm soát **thread, queue, số pipeline đang hoạt động và tài nguyên bên ngoài**. Sự phân tách này giúp pipeline xử lý dữ liệu ổn định, dễ theo dõi và phát hiện lỗi khi mở rộng khối lượng công việc.
