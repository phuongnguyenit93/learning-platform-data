# Tách xử lý thiên về CPU với thao tác chờ I/O

## 1. Vì sao phải tách hai loại công việc?

Trong module **DATA_PROCESSING**, một pipeline thường đọc dữ liệu từ tệp, cơ sở dữ liệu hoặc API; sau đó **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** bằng Java Collections và Stream API. Các bước này không sử dụng tài nguyên máy tính theo cùng một cách:

- **Công việc thiên về CPU (CPU-bound):** tốn thời gian tính toán như phân tích cú pháp hàng triệu bản ghi, mã hóa, kiểm tra quy tắc, biến đổi đối tượng, tính tổng hoặc gom nhóm dữ liệu lớn.
- **Công việc chờ I/O (I/O-bound):** dành phần lớn thời gian đợi kết quả từ tệp, socket, HTTP, cơ sở dữ liệu hoặc hệ thống lưu trữ. Khi gọi I/O đồng bộ, luồng Java có thể bị chặn dù CPU chưa có việc để làm.

Nếu đưa cả hai loại tác vụ vào cùng một nhóm thread nhỏ, các thread đang đợi I/O có thể chiếm hết chỗ của tác vụ CPU. Ngược lại, nếu mở quá nhiều tác vụ tính toán, hệ thống có thể phải chuyển ngữ cảnh liên tục, giảm hiệu suất và làm chậm các tác vụ khác.

**Tách CPU và I/O** nghĩa là đặt ra các giới hạn thực thi và cách quản lý hàng đợi phù hợp cho từng loại công việc. Bất đồng bộ giúp điều phối việc đợi và xử lý kết quả; **không đồng nghĩa một tác vụ CPU sẽ tự chạy nhanh hơn**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thời gian tính toán, thời gian chờ I/O, tác vụ đồng bộ và API bất đồng bộ.
2. Thiết kế pipeline sử dụng `Executor` riêng cho đọc I/O và xử lý CPU.
3. Dùng `CompletableFuture` để chuyển công việc giữa các giai đoạn mà không chặn thread tính toán.
4. Giới hạn số công việc đồng thời, quản lý lỗi, timeout và vòng đời thread pool.
5. Đo và kiểm chứng hiệu quả trong xử lý batch; nhận ra các vấn đề phát sinh ở streaming hoặc hệ thống phân tán.

## 2. CPU-bound và I/O-bound: nhìn vào thời gian thực sự tiêu tốn

| Tiêu chí | Thiên về CPU | Chờ I/O |
| --- | --- | --- |
| Phần lớn thời gian | Thực thi phép tính trên CPU | Chờ hệ thống ngoài phản hồi |
| Ví dụ trong pipeline | Parse dữ liệu, tính hash, chuẩn hóa phức tạp, tổng hợp | Đọc file, truy vấn DB, gọi REST API, ghi đối tượng lưu trữ |
| Tăng số thread | Thường chỉ có lợi tới gần số lõi CPU có thể dùng | Có thể tăng số yêu cầu đang chờ, nếu hệ thống ngoài chịu được |
| Nguy cơ khi tăng quá mức | Tranh CPU, chuyển ngữ cảnh, áp lực bộ nhớ | Cạn connection, file descriptor, timeout, hàng đợi dài |
| Thước đo chính | CPU utilization, thời gian chạy tác vụ, throughput | Thời gian chờ, yêu cầu đang xử lý, connection pool, timeout |

Một tác vụ có thể là **hỗn hợp**: đọc một trang dữ liệu từ DB, phân tích cú pháp, lọc rồi ghi kết quả. Vì vậy, cách phân loại hữu ích nhất là **theo từng giai đoạn**, không gán một nhãn cố định cho toàn bộ pipeline.

Ví dụ xử lý đơn hàng:

```text
Đọc file / gọi API          -> chờ I/O
Parse và chuẩn hóa bản ghi  -> dùng CPU
Tra cứu dữ liệu bổ sung     -> có thể chờ I/O
Join, groupingBy, tính tổng -> dùng CPU và bộ nhớ
Ghi kết quả                 -> chờ I/O
```

**Đồng bộ/bất đồng bộ** là cách điều phối thời điểm có kết quả; **blocking/non-blocking** là hành vi chờ của một thao tác. Ví dụ `CompletableFuture.supplyAsync(() -> Files.readAllLines(...), ioPool)` cung cấp giao diện bất đồng bộ cho bên gọi, nhưng bản thân `Files.readAllLines` vẫn là thao tác I/O **blocking** trên thread của `ioPool`.

## 3. Mô hình kiến trúc: tách hai khu vực thực thi

Một thiết kế đơn giản dùng hai `ExecutorService`:

```mermaid
flowchart LR
    A["Đầu vào: path / request"] --> I["I/O executor"]
    I --> B["Đọc file, DB, HTTP blocking"]
    B --> F["CompletableFuture: dữ liệu sẵn sàng"]
    F --> C["CPU executor"]
    C --> D["Parse, chuẩn hóa, lọc, tổng hợp"]
    D --> R["Future kết quả"]
    R --> E["Gửi phản hồi / ghi đầu ra"]
```

Điểm tách nằm ở nơi dữ liệu từ nguồn bên ngoài đã sẵn sàng cho bước tính toán:

- **I/O executor** chịu trách nhiệm các lời gọi có thể chặn. Số tác vụ đồng thời cần tính theo giới hạn máy và dịch vụ bên ngoài.
- **CPU executor** chịu trách nhiệm biến đổi và tổng hợp. Với tác vụ tính toán nặng, số thread thường bắt đầu ở gần số lõi CPU dành cho tiến trình và được điều chỉnh theo phép đo thực tế.
- **Hàng đợi và giới hạn in-flight** ngăn đầu vào tăng nhanh hơn khả năng xử lý.
- **Future** mô tả quan hệ phụ thuộc giữa các giai đoạn: xong I/O rồi mới chạy CPU, không cần thread ngồi chờ bằng `get()` hay `join()` trong lúc chuyển bước.

Trong API bất đồng bộ thực sự, ví dụ HTTP client có cơ chế non-blocking, không nhất thiết cần một thread riêng chỉ để ngồi đợi I/O. Ta vẫn cần giới hạn yêu cầu đồng thời và có thể dùng executor riêng cho bước xử lý CPU khi dữ liệu trả về.

## 4. Ví dụ Java hoàn chỉnh: đọc CSV trên I/O pool, tổng hợp trên CPU pool

Ví dụ sau dùng **Java 11+**, phù hợp với ứng dụng batch đọc tệp CSV nhỏ hoặc có kích thước đã được kiểm soát. File `sales.csv` có cấu trúc:

```csv
region,amount
HN,120000
HCM,80000
HN,250000
DN,45000
```

Chương trình đọc file trên I/O executor, rồi chuẩn hóa khu vực và tổng hợp số tiền trên CPU executor. Nó trả kết quả qua `CompletableFuture<Map<String, Long>>` thay vì chặn tại điểm chuyển giai đoạn.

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
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class SeparateCpuIoDemo {
    private static CompletableFuture<Map<String, Long>> processFile(
            Path path, ExecutorService ioPool, ExecutorService cpuPool) {

        // Giai đoạn 1: có thể chặn vì phải chờ hệ thống tệp.
        CompletableFuture<List<String>> loaded =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        return Files.readAllLines(path, StandardCharsets.UTF_8);
                    } catch (IOException ex) {
                        throw new UncheckedIOException("Không đọc được " + path, ex);
                    }
                }, ioPool);

        // Giai đoạn 2: chỉ tính toán trên dữ liệu đã nạp.
        return loaded.thenApplyAsync(SeparateCpuIoDemo::aggregate, cpuPool);
    }

    private static Map<String, Long> aggregate(List<String> lines) {
        Map<String, Long> totalByRegion = new HashMap<>();

        for (String line : lines) {
            String normalized = line.trim();
            if (normalized.isEmpty() ||
                    normalized.equalsIgnoreCase("region,amount")) {
                continue;
            }

            String[] parts = normalized.split(",", -1);
            if (parts.length != 2 || parts[0].trim().isEmpty()) {
                throw new IllegalArgumentException("Dòng CSV không hợp lệ: " + line);
            }

            String region = parts[0].trim().toUpperCase(Locale.ROOT);
            long amount = Long.parseLong(parts[1].trim());

            // Tích lũy với kiểm tra tràn long.
            totalByRegion.merge(region, amount, Math::addExact);
        }
        return totalByRegion;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println("Cách chạy: java SeparateCpuIoDemo sales.csv");
            return;
        }

        int cpuThreads = Math.max(1,
                Runtime.getRuntime().availableProcessors());
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        ExecutorService cpuPool = Executors.newFixedThreadPool(cpuThreads);

        try {
            CompletableFuture<Map<String, Long>> report =
                    processFile(Paths.get(args[0]), ioPool, cpuPool);

            // Chỉ chờ ở ranh giới ngoài cùng của ứng dụng batch.
            Map<String, Long> totals = report.get(30, TimeUnit.SECONDS);
            System.out.println(totals);
            // Ví dụ: {HCM=80000, DN=45000, HN=370000}
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
            if (!ioPool.awaitTermination(10, TimeUnit.SECONDS)) {
                ioPool.shutdownNow();
            }
            if (!cpuPool.awaitTermination(10, TimeUnit.SECONDS)) {
                cpuPool.shutdownNow();
            }
        }
    }
}
```

Có thể lưu lớp trên thành `SeparateCpuIoDemo.java`, biên dịch với `javac SeparateCpuIoDemo.java` và truyền đường dẫn file CSV khi chạy. Đây là ví dụ minh họa; việc thực hiện ở bước này chỉ là viết tài liệu, không yêu cầu tạo file Java trong dự án.

### Phân tích luồng thực thi

1. `supplyAsync(..., ioPool)` lập lịch cho thao tác đọc file trên `ioPool`. Thread gọi `processFile` nhận lại `CompletableFuture` mà không phải chờ dữ liệu được đọc xong.
2. `thenApplyAsync(..., cpuPool)` chỉ được kích hoạt sau khi bước đọc hoàn thành thành công. Phần xử lý tính toán sẽ được lập lịch trên `cpuPool`.
3. Nếu đọc file thất bại, Future trở thành trạng thái hoàn thành với lỗi; giai đoạn tổng hợp sẽ không được thực hiện.
4. `get(30, TimeUnit.SECONDS)` chờ ở **điểm điều phối bên ngoài** cho ví dụ chạy dòng lệnh. Nó có thể ném `InterruptedException`, `ExecutionException` hoặc `TimeoutException`.
5. Khối `finally` yêu cầu dừng cả hai executor và chờ hoàn thành có giới hạn. `shutdownNow()` chỉ **cố gắng ngắt** công việc đang chạy; không bảo đảm mọi thao tác I/O sẽ dừng tức thì.

**Giới hạn của ví dụ:** `Files.readAllLines` nạp toàn bộ file vào bộ nhớ; không thích hợp với file lớn hoặc nguồn dữ liệu không có điểm kết thúc. Với dữ liệu lớn, nên đọc **từng khối** rồi chuyển khối sang giai đoạn CPU, hoặc dùng cơ chế streaming có quản lý số khối đang chờ xử lý. Mặc dù tách executor, ví dụ này cũng chưa giới hạn kích thước hàng đợi nếu gọi `processFile` liên tục cho rất nhiều tệp.

## 5. Hiểu đúng các phương thức trong CompletableFuture

| Phương thức | Luồng thực thi và ý nghĩa |
| --- | --- |
| `supplyAsync(supplier, executor)` | Lập lịch tác vụ tạo kết quả trên executor chỉ định |
| `thenApply(fn)` | Biến đổi kết quả khi bước trước hoàn thành; callback có thể chạy ngay trên thread hoàn tất bước trước hoặc thread đang gắn callback |
| `thenApplyAsync(fn, executor)` | Lập lịch biến đổi trên executor được chỉ định; phù hợp khi muốn chuyển sang CPU pool |
| `thenCompose(fn)` | Nối một hàm trả về `CompletionStage` thành một chuỗi bất đồng bộ, tránh Future lồng Future |
| `thenCombine(other, fn)` | Kết hợp kết quả của hai Future khi cả hai đã hoàn thành |
| `allOf(futures...)` | Tạo mốc hoàn thành khi toàn bộ Future đầu vào đã hoàn tất; tự nó không gom giá trị |
| `whenComplete((value, error) -> ...)` | Ghi log, đo đạc hoặc giải phóng quyền xử lý; không phải nơi lý tưởng để che giấu lỗi |
| `exceptionally(fn)` | Khôi phục bằng giá trị dự phòng khi có lỗi; cần thận trọng với dữ liệu báo cáo thiếu |
| `get()` / `join()` | **Chặn thread gọi** khi kết quả chưa sẵn sàng; thường đặt ở ranh giới đồng bộ cuối cùng |

**Bẫy phổ biến:** nếu dùng `thenApply(SeparateCpuIoDemo::aggregate)` thay cho `thenApplyAsync(..., cpuPool)`, tác vụ tổng hợp CPU có thể chạy ngay trên **thread I/O** vừa hoàn tất bước đọc. Khi đó I/O pool bị chiếm bởi giai đoạn tính toán, phá vỡ mục tiêu phân tách.

Tương tự, `CompletableFuture.supplyAsync(task)` không truyền executor thường sử dụng `ForkJoinPool.commonPool()` trong trường hợp thông thường. Không nên mặc định đưa các thao tác I/O blocking kéo dài vào common pool vì chúng có thể cạnh tranh với các tác vụ khác của ứng dụng. Khi có yêu cầu kiểm soát tài nguyên, hãy truyền executor tường minh.

### Fan-out và fan-in: đọc nhiều nguồn rồi gộp

Nếu cần xử lý nhiều file độc lập, có thể tạo một Future cho mỗi file và đợi chúng cùng hoàn thành:

```java
// Giả sử files là List<Path>, ioPool và cpuPool đã được tạo.
List<CompletableFuture<Map<String, Long>>> parts = files.stream()
        .map(path -> processFile(path, ioPool, cpuPool))
        .collect(java.util.stream.Collectors.toList());

CompletableFuture<Void> all = CompletableFuture.allOf(
        parts.toArray(new CompletableFuture<?>[0])
);

CompletableFuture<Map<String, Long>> combined =
        all.thenApplyAsync(ignored -> {
            Map<String, Long> merged = new HashMap<>();
            for (CompletableFuture<Map<String, Long>> part : parts) {
                // all đã hoàn thành thành công nên join không phải chờ kết quả.
                part.join().forEach(
                        (region, amount) ->
                                merged.merge(region, amount, Math::addExact)
                );
            }
            return merged;
        }, cpuPool);
```

Đoạn này phù hợp khi danh sách file **hữu hạn, có kiểm soát**. `allOf` cho phép mô tả phụ thuộc mà không chiếm một thread chỉ để ngồi chờ từng Future. Nếu một Future lỗi, bước `thenApplyAsync` sau `allOf` sẽ không chạy, trừ khi bạn xử lý lỗi rõ ràng trước đó. Trong hệ thống thật, việc tạo hàng nghìn Future cùng lúc vẫn có thể gây quá tải hàng đợi.

## 6. Chọn kích thước executor dựa trên đặc tính tác vụ

Không có một cấu hình thread pool tối ưu cho mọi ứng dụng. Điểm bắt đầu thường là:

- **CPU pool:** xấp xỉ số lõi CPU được cấp cho tiến trình, sau đó đo throughput, mức sử dụng CPU, độ trễ và tác động của garbage collection. Nếu máy chạy container, cần chú ý giới hạn CPU thực tế.
- **I/O pool:** có thể lớn hơn CPU pool khi phần lớn thời gian chờ là I/O blocking, nhưng phải tuân thủ giới hạn số kết nối DB, rate limit của API, băng thông và số file descriptor.
- **Queue:** kích thước hàng đợi cần hữu hạn để khi nguồn đẩy dữ liệu quá nhanh, ứng dụng có tín hiệu giảm tốc, từ chối hoặc đợi cấp quyền.
- **Số tác vụ đang chạy (*in-flight*):** giới hạn độc lập với số thread, nhất là khi mỗi tác vụ có thể chứa nhiều Future con hoặc sử dụng nhiều bộ nhớ.

Ví dụ không nên nghĩ “CPU có 8 lõi thì cứ mở 200 thread tính toán để xử lý nhanh hơn”. Nếu mọi thread liên tục dùng CPU, số thread vượt xa số lõi thường khiến tranh CPU và tăng chuyển ngữ cảnh. Ngược lại, chỉ có 8 thread trong một nhóm dành cho I/O blocking mà mỗi yêu cầu đợi hàng trăm mili giây cũng có thể không tận dụng tốt năng lực của hệ thống ngoài.

### Lưu ý: newFixedThreadPool không tự giới hạn hàng đợi

`Executors.newFixedThreadPool(n)` cố định số thread nhưng dùng **hàng đợi không giới hạn thực tế theo API**, nên lượng công việc chờ vẫn có thể tăng và làm cạn bộ nhớ.

Một lựa chọn cho ứng dụng cần chịu tải ổn định là cấu hình `ThreadPoolExecutor` với hàng đợi có sức chứa:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int cpuThreads = Math.max(1, Runtime.getRuntime().availableProcessors());
ThreadPoolExecutor boundedCpuPool = new ThreadPoolExecutor(
        cpuThreads,
        cpuThreads,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(128),
        new ThreadPoolExecutor.AbortPolicy()
);
```

`AbortPolicy` ném `RejectedExecutionException` khi hàng đợi đầy và không còn khả năng nhận việc. Đây là **tín hiệu quá tải cần xử lý**, không phải lỗi có thể bỏ qua. Ví dụ, tầng nhận request có thể trả phản hồi quá tải có kiểm soát; tầng batch có thể tạm ngừng lấy đầu vào rồi thử lại khi phù hợp. Đừng retry liên tục không giới hạn, vì điều đó làm tải nặng thêm.

### Giới hạn số pipeline đồng thời với Semaphore

Khi đọc nhiều file, có thể chặn ở **tầng điều phối**, trước khi tạo quá nhiều pipeline:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Semaphore;
import java.util.concurrent.CompletableFuture;

Semaphore slots = new Semaphore(32);
List<CompletableFuture<Map<String, Long>>> tasks = new ArrayList<>();

for (Path path : files) {
    slots.acquire(); // Đợi khi đã có 32 pipeline đang hoạt động.
    try {
        CompletableFuture<Map<String, Long>> task =
                processFile(path, ioPool, cpuPool);
        task.whenComplete((value, error) -> slots.release());
        tasks.add(task);
    } catch (RuntimeException ex) {
        // Nếu thất bại ngay lúc tạo/lập lịch Future.
        slots.release();
        throw ex;
    }
}
```

Ví dụ này giới hạn khoảng **32 pipeline chưa hoàn thành** tại một thời điểm. Nó giả định `files` là danh sách hữu hạn và việc điều phối được thực hiện bởi một thread chịu trách nhiệm nhận việc; `slots.acquire()` có chủ ý chặn **thread điều phối**, không chặn CPU worker. Trong ứng dụng thực tế vẫn phải hoàn tất các Future đã tạo, quản lý lỗi và đóng executor ở vòng đời bên ngoài. Số `32` chỉ là tham số ví dụ, cần điều chỉnh theo bộ nhớ và năng lực nguồn dữ liệu.

## 7. Xử lý lỗi, timeout và hủy tác vụ

Tách giai đoạn giúp xác định lỗi đến từ đâu, nhưng không tự bảo đảm một tác vụ sẽ hoàn thành:

| Tình huống | Hành vi cần hiểu | Hướng giải quyết |
| --- | --- | --- |
| File không tồn tại, mất quyền đọc | `Files.readAllLines` ném `IOException` trong I/O worker | Bọc hoặc truyền lỗi có ngữ cảnh nguồn và cho Future hoàn thành với lỗi |
| Dòng CSV sai cấu trúc | Giai đoạn CPU ném `IllegalArgumentException` hoặc `NumberFormatException` | Có chính sách từ chối, ghi nhận dòng lỗi, hoặc tách vùng dữ liệu hỏng |
| Chờ nguồn quá lâu | Future có thể không hoàn thành trong thời gian mong muốn | Đặt timeout ở thao tác I/O nếu API hỗ trợ và deadline ở cấp pipeline |
| CPU pool hoặc I/O pool quá tải | Executor từ chối lập lịch hoặc hàng đợi tăng | Giới hạn in-flight, queue hữu hạn, phản hồi quá tải |
| Hủy `CompletableFuture` | Future được đánh dấu hủy, nhưng công việc đã gửi vào executor có thể tiếp tục | Thiết kế cơ chế hủy hợp tác, timeout ở client và dọn dẹp tài nguyên |

Từ Java 9, có thể thêm deadline cho Future:

```java
CompletableFuture<Map<String, Long>> timed =
        processFile(path, ioPool, cpuPool)
                .orTimeout(5, TimeUnit.SECONDS);

timed.whenComplete((result, error) -> {
    if (error != null) {
        System.err.println("Pipeline thất bại hoặc quá hạn: " + error);
    }
});
```

`orTimeout` khiến Future hoàn thành với lỗi khi vượt hạn; **nó không bảo đảm ngắt hoặc đóng tức thì lời gọi I/O blocking đang chạy**. Đối với HTTP/DB, nên đặt cả timeout của client, query, kết nối và giới hạn ở tầng nguồn. Đối với file, cần quản lý vòng đời stream/reader và cách dừng công việc khi không còn cần kết quả.

### Không che giấu lỗi bằng dữ liệu mặc định

Đoạn sau có thể khiến báo cáo thiếu dữ liệu mà vẫn nhìn như thành công:

```java
// Nguy hiểm nếu dùng cho báo cáo tài chính:
CompletableFuture<Map<String, Long>> unsafe =
        processFile(path, ioPool, cpuPool)
                .exceptionally(error -> java.util.Collections.emptyMap());
```

Một map rỗng do **không có đơn hàng** khác với map rỗng do **không đọc được nguồn**. Khi xử lý dữ liệu quan trọng, hãy truyền lỗi lên tầng điều phối hoặc trả về kiểu kết quả có trường `success`, `errors` và số bản ghi hợp lệ/không hợp lệ. Chỉ fallback khi yêu cầu nghiệp vụ chấp nhận dữ liệu thiếu và có dấu hiệu rõ ràng để kiểm chứng.

## 8. Những lỗi thiết kế thường gặp

### 8.1. Chặn CPU pool bằng lời gọi I/O

```java
// Sai mục tiêu phân tách: công việc blocking chạy trên cpuPool.
CompletableFuture<List<String>> lines =
        CompletableFuture.supplyAsync(() -> {
            try {
                return Files.readAllLines(path, StandardCharsets.UTF_8);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        }, cpuPool);
```

Nếu `readBlockingFile` là hàm đọc I/O đồng bộ, các thread CPU sẽ có thể ngồi chờ file. Hãy đặt phần đọc trên I/O executor và dùng `thenApplyAsync(..., cpuPool)` cho phần tính toán.

### 8.2. Gọi `join()` bên trong CPU worker để chờ I/O

```java
// Không nên: chiếm thread CPU khi Future I/O chưa sẵn sàng.
CompletableFuture<Map<String, Long>> blocked =
        CompletableFuture.supplyAsync(() -> {
            List<String> lines = readFuture.join();
            return aggregate(lines);
        }, cpuPool);

// Nên: biểu diễn phụ thuộc giữa hai giai đoạn.
CompletableFuture<Map<String, Long>> composed =
        readFuture.thenApplyAsync(SeparateCpuIoDemo::aggregate, cpuPool);
```

Trong đoạn minh họa, `readFuture` là Future đọc đã được tạo trước; cách thứ hai chỉ lập lịch giai đoạn CPU khi dữ liệu sẵn sàng. Với chuỗi phụ thuộc nhiều bước mà mỗi bước trả về một Future, `thenCompose` tránh tạo `CompletableFuture<CompletableFuture<T>>`.

### 8.3. Dùng parallelStream để thay thế bất đồng bộ I/O

`parallelStream()` phân chia và xử lý phần tử song song, thường dựa vào fork/join; nó **không biến API I/O blocking thành non-blocking**, không cung cấp sẵn quản lý kết nối, deadline hoặc giới hạn in-flight theo nghiệp vụ. Với bài toán có nhiều lời gọi I/O, cần cơ chế đồng thời và quản lý tài nguyên dành riêng cho I/O; khi dữ liệu đã sẵn sàng, `parallelStream` cũng cần được đo đạc kỹ trước khi sử dụng cho giai đoạn tính toán.

### 8.4. Chia executor quá nhiều hoặc đóng sai vòng đời

Không cần một thread pool mới cho mỗi bản ghi hoặc request: việc tạo, hủy thread liên tục gây tốn tài nguyên. Executor thường thuộc **vòng đời của dịch vụ hoặc tác vụ batch**, được tạo một số lượng nhỏ, tái sử dụng và đóng có kiểm soát khi không còn công việc. Không gọi `shutdown()` ngay sau mỗi lần `submit` nếu còn nhiều giai đoạn cần được lập lịch trên pool đó.

### 8.5. Bỏ qua độ lớn đối tượng trung gian

Đọc 100 file cùng lúc rồi giữ `List<String>` của mỗi file để chuyển sang CPU có thể làm heap đầy dù CPU pool chỉ có 4 thread. Giới hạn tổng số pipeline, kích thước batch, queue và bộ nhớ kết quả. Với nguồn vô hạn, cần mô hình streaming hỗ trợ **backpressure** thay vì cứ tiếp tục nạp dữ liệu.

## 9. Java 21+: virtual threads giải quyết gì?

**Virtual threads** (ổn định từ Java 21) giúp viết lượng lớn tác vụ I/O đồng bộ với cách lập trình gần với thread thông thường mà giảm chi phí duy trì một platform thread cho mỗi tác vụ đang chờ. Ví dụ:

```java
// Java 21+
try (var ioExecutor = java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    var future = ioExecutor.submit(
            () -> Files.readAllLines(path, StandardCharsets.UTF_8));
    var lines = future.get();
    // Phần tính toán lớn vẫn cần kiểm soát mức song song theo CPU.
}
```

Virtual threads giúp ứng dụng mở rộng **số công việc chờ I/O**, nhưng không làm tăng số lõi CPU; cũng không tự nâng số kết nối DB, loại bỏ rate limit hay tránh cạn bộ nhớ. Chúng không phải cách tăng tốc thuật toán CPU. Với I/O virtual threads, vẫn nên giới hạn số request đồng thời bằng connection pool, semaphore hay cơ chế thích hợp; phần CPU nặng vẫn nên được điều phối với mức song song có giới hạn.

Không bắt buộc phải dùng virtual threads để áp dụng bài học: ví dụ ở trên dùng `CompletableFuture` và executor truyền thống, hoạt động trên Java 11.

## 10. Đo hiệu năng và kiểm chứng kết quả

Không kết luận thiết kế nhanh hơn chỉ vì chuyển sang bất đồng bộ. Cần đo trên khối lượng và đặc tính dữ liệu thực:

| Chỉ số | Cần quan sát |
| --- | --- |
| **Throughput** | Số file hoặc bản ghi hoàn tất mỗi giây |
| **Latency** | Thời gian từ nhận yêu cầu tới có kết quả; chú ý p95/p99 |
| **CPU utilization** | CPU có bận thực sự không, hay thread chủ yếu đang chờ I/O |
| **Queue depth / active threads** | Hàng đợi có tăng liên tục hoặc executor bị bão hòa không |
| **I/O thời gian chờ** | DB/HTTP latency, timeout, thời gian mở/đọc/ghi file |
| **Heap và GC** | Kích thước dữ liệu trung gian, tăng bộ nhớ khi có nhiều task |
| **Độ đúng** | Tổng dữ liệu vào/ra, số bản ghi lỗi, nhóm và tổng đối chiếu được |

Một phép thử có ý nghĩa gồm ít nhất ba cấu hình: pipeline đồng bộ tuần tự; pipeline có executor riêng nhưng chạy với số lượng tác vụ nhỏ; pipeline có giới hạn in-flight và queue phù hợp. Giữ nguyên dữ liệu, môi trường và tiêu chí kết quả để so sánh; phân biệt thời gian chờ ở hàng đợi với thời gian xử lý thật.

**Kiểm chứng tính đúng đắn** cũng quan trọng như hiệu năng. Ví dụ CSV mục 4 phải tạo ra `HN=370000`, `HCM=80000`, `DN=45000`. Kết quả không được phụ thuộc vào thứ tự hoàn thành Future hoặc thứ tự duyệt của `HashMap`. Khi gộp các nhóm song song, tránh sửa chung một `HashMap` từ nhiều task; hãy dùng kết quả độc lập theo file rồi gộp ở bước có kiểm soát hoặc chọn cấu trúc đồng thời phù hợp.

## 11. Phân biệt batch, streaming và xử lý phân tán

- **Batch:** có tập file hoặc bản ghi hữu hạn. Có thể tạo các tác vụ I/O và CPU theo đợt, chốt kết quả khi tất cả giai đoạn đã hoàn thành, xử lý lỗi rồi ghi báo cáo cuối cùng.
- **Streaming:** dữ liệu liên tục đến. Tách CPU/I/O vẫn cần thiết, nhưng phải bổ sung giới hạn bộ đệm, **backpressure**, chính sách trạng thái, cửa sổ thời gian (*window*) và cách xử lý sự kiện trễ. `CompletableFuture` tự nó không cung cấp đầy đủ các cơ chế đó.
- **Phân tán:** một hoặc nhiều máy xử lý các phân vùng dữ liệu. Ngoài phân tách CPU/I/O cục bộ, cần cân nhắc chi phí truyền mạng, phân vùng tải, thứ tự sự kiện, retry, duplicate, tính idempotent và kiểm chứng kết quả giữa các node.

Trong pipeline có bước **join**, dữ liệu từ hai nguồn có thể đến ở các tốc độ khác nhau. Cần xác định join có đợi cả hai nguồn không, có timeout hay không, lưu trạng thái bao lâu và chính sách khi một phía chậm. Việc gán executor khác nhau chỉ giải quyết một phần của bài toán điều phối đó.

## 12. Checklist thiết kế

1. **Phân tách giai đoạn:** bước nào thực thi CPU, bước nào gọi I/O, có bước nào vừa làm cả hai?
2. **Chọn executor tường minh:** phần đọc blocking dùng I/O executor; phần biến đổi/tổng hợp nặng dùng CPU executor.
3. **Diễn tả phụ thuộc qua Future:** dùng `thenApplyAsync` và `thenCompose`, hạn chế `get()/join()` ở worker.
4. **Giới hạn tải:** xác định số thread, queue, request đang xử lý, connection pool và bộ nhớ của dữ liệu trung gian.
5. **Xử lý lỗi và deadline:** tách lỗi I/O, lỗi dữ liệu, lỗi quá tải; đặt timeout đúng tầng và quy tắc dọn dẹp.
6. **Quản lý vòng đời:** dùng chung executor đúng phạm vi và đóng khi tác vụ/dịch vụ kết thúc.
7. **Kiểm chứng:** đo throughput, latency và tài nguyên; so sánh kết quả tổng hợp với dữ liệu gốc ở cả trường hợp bình thường và lỗi.

**Ghi nhớ:** tách CPU-bound khỏi I/O-bound là cách **đặt mỗi giai đoạn vào cơ chế thực thi phù hợp**. `CompletableFuture` giúp nối các giai đoạn bất đồng bộ; executor và giới hạn tải giúp ứng dụng sử dụng tài nguyên có kiểm soát. Độ đúng của kết quả, quy tắc xử lý lỗi và đo đạc thực tế quyết định pipeline có đủ tin cậy khi vận hành hay không.
