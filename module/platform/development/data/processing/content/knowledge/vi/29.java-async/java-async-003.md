# Chia công việc thành `Callable` và nhận kết quả qua `Future`

Trong chương **Java bất đồng bộ** của module **DATA_PROCESSING**, ta học cách chia một tập dữ liệu thành nhiều phần độc lập, xử lý các phần đó trên một nhóm luồng và thu kết quả để tổng hợp. Kỹ thuật này đặc biệt hữu ích với các bước chuẩn hóa, lọc, biến đổi, kiểm tra dữ liệu và tính toán theo lô. Nó cũng đặt nền tảng để hiểu việc điều phối tác vụ, trạng thái, lỗi và điều tiết tải trong các pipeline xử lý dữ liệu phức tạp hơn.

Sau bài này, bạn có thể:

- Phân biệt `Runnable`, `Callable<V>`, `ExecutorService` và `Future<V>`.
- Chia một batch thành các tác vụ độc lập, gửi tác vụ vào thread pool và gom kết quả một cách an toàn.
- Xử lý `InterruptedException`, `ExecutionException`, `TimeoutException` và việc hủy tác vụ.
- Nhận ra trường hợp `Future.get()` làm luồng gọi bị chặn, cách đặt timeout và cách đóng executor.
- Đánh giá giới hạn của cách làm này khi dữ liệu lớn, tải không ổn định hoặc cần xử lý streaming/phân tán.

## 1. Vì sao cần chia tác vụ?

Giả sử một dịch vụ nhận 100.000 giao dịch mỗi giờ. Mỗi giao dịch phải được kiểm tra dữ liệu, chuẩn hóa, tính giá trị và sau đó gộp thành báo cáo. Cách tuần tự có thể đơn giản:

```text
Đọc dữ liệu → kiểm tra từng giao dịch → tính toán từng giao dịch → cộng tổng → xuất báo cáo
```

Khi các giao dịch độc lập, ta có thể chia danh sách thành nhiều lô nhỏ. Mỗi lô được xử lý bởi một tác vụ, trả về kết quả cục bộ; luồng điều phối chỉ cần nhận các kết quả và gộp chúng:

```mermaid
flowchart LR
    A["Batch đầu vào"] --> B["Chia thành các lô"]
    B --> C1["Callable lô 1"]
    B --> C2["Callable lô 2"]
    B --> C3["Callable lô 3"]
    C1 --> F1["Future kết quả 1"]
    C2 --> F2["Future kết quả 2"]
    C3 --> F3["Future kết quả 3"]
    F1 --> R["Tổng hợp"]
    F2 --> R
    F3 --> R
    R --> O["Kết quả cuối"]
```

**Điều kiện quan trọng:** Các tác vụ phải có ranh giới dữ liệu rõ ràng. Nếu hai tác vụ cùng cập nhật một biến đếm hoặc cùng sửa một danh sách, chúng có thể gây race condition. Để bắt đầu, hãy cho mỗi tác vụ **đọc dữ liệu bất biến** và **trả về kết quả riêng**, sau đó chỉ gộp kết quả trên một luồng.

Xử lý đồng thời không luôn nhanh hơn: tạo nhiều tác vụ có chi phí, và phần tổng hợp vẫn có thể trở thành nút thắt. Việc chia lô phát huy tác dụng khi khối lượng xử lý đủ lớn và các phần thực sự độc lập.

## 2. Bốn thành phần cần hiểu

| Thành phần | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| `Runnable` | Mô tả công việc không trả về giá trị qua phương thức `run()` | `run()` không khai báo checked exception |
| `Callable<V>` | Mô tả công việc có kết quả kiểu `V` qua `call()` | `call()` có thể khai báo `throws Exception` |
| `ExecutorService` | Nhận, xếp lịch và chạy tác vụ bằng các worker thread | Cần quản lý số luồng và vòng đời executor |
| `Future<V>` | Đại diện cho kết quả có thể xuất hiện trong tương lai | `get()` chờ kết quả; có thể kiểm tra, hủy hoặc đặt timeout |

Định nghĩa tối giản:

```java
@FunctionalInterface
public interface Callable<V> {
    V call() throws Exception;
}
```

Ví dụ một phép tính:

```java
Callable<Integer> calculate = () -> 20 + 22;

ExecutorService pool = Executors.newSingleThreadExecutor();
try {
    Future<Integer> result = pool.submit(calculate);
    System.out.println(result.get()); // 42
} finally {
    pool.shutdown();
}
```

Đoạn mã này nằm bên trong một phương thức có khai báo `throws InterruptedException, ExecutionException`, hoặc có khối `catch` tương ứng. `submit` trả về `Future` gần như ngay lập tức; còn `get` chờ tác vụ hoàn thành nếu kết quả chưa sẵn sàng.

**Phân biệt `execute` và `submit`:**

- `execute(Runnable)` gửi tác vụ để chạy và không trả `Future`.
- `submit(Callable<V>)` trả `Future<V>`, cho phép lấy giá trị hoặc nhận lỗi của tác vụ.
- `submit(Runnable)` trả `Future<?>`, nhưng `get()` thường trả `null` nếu tác vụ thành công; quá tải nhận lỗi vẫn phải qua `get()`.

`Callable` không tự tạo luồng mới. Một tác vụ chỉ bắt đầu chạy khi được gọi trực tiếp hoặc được một executor tiếp nhận. Trong bài này ta dùng executor để kiểm soát số luồng và tránh tạo một `Thread` mới cho mỗi bản ghi.

## 3. `Future` hoạt động như thế nào?

`Future` là một *handle* theo dõi kết quả của tác vụ đã gửi. Các thao tác thường dùng:

| Phương thức | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `get()` | Chờ cho đến khi có kết quả hoặc lỗi | Có thể chặn vô thời hạn |
| `get(timeout, unit)` | Chờ tối đa một khoảng thời gian | Ném `TimeoutException` khi hết hạn; **không tự hủy** tác vụ |
| `isDone()` | Đã kết thúc theo nghĩa thành công, thất bại hoặc bị hủy | Không có nghĩa kết quả chắc chắn thành công |
| `isCancelled()` | Yêu cầu hủy đã được chấp nhận | Không bảo đảm phần xử lý đang chạy đã dừng tức thì |
| `cancel(true)` | Yêu cầu hủy, có thể ngắt luồng đang chạy | Tác vụ cần hợp tác với cơ chế interruption |

Trình tự thường gặp:

```text
submit(task)
    └─ Future chưa hoàn tất
         ├─ tác vụ thành công → get() trả giá trị
         ├─ tác vụ ném lỗi → get() ném ExecutionException
         └─ hủy thành công → get() ném CancellationException
```

`isDone() == false` không cho biết tác vụ đang chờ trong hàng đợi hay đang chạy. `isDone() == true` cũng không xác định nguyên nhân kết thúc; muốn lấy giá trị hoặc lỗi phải gọi `get()` (hoặc xem `isCancelled()` trước nếu cần).

Khi `Future.get()` trả về thành công, các thay đổi bộ nhớ mà tác vụ thực hiện trước khi hoàn tất có quan hệ *happens-before* với các thao tác của luồng gọi sau `get()`. Tuy vậy, điều này không biến các cập nhật đồng thời lên một đối tượng chia sẻ thành an toàn; vẫn cần thiết kế tránh chia sẻ hoặc cơ chế đồng bộ phù hợp.

## 4. Ví dụ đầy đủ: xử lý doanh thu theo lô

Giả sử pipeline đã chuẩn hóa giao dịch thành các bản ghi có `id` và `amountVnd`. Ta chia danh sách thành các lô có hai phần tử, mỗi `Callable<Long>` tính tổng một lô. Tất cả kết quả được gộp tại luồng chính bằng `Math.addExact` để phát hiện tràn số nguyên.

Mã dưới đây chạy với **JDK 17 trở lên** và chỉ dùng Java standard library:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class BatchRevenueExample {
    record Transaction(String id, long amountVnd) {}

    public static void main(String[] args) {
        List<Transaction> transactions = List.of(
            new Transaction("A01", 125_000),
            new Transaction("A02", 75_000),
            new Transaction("A03", 200_000),
            new Transaction("A04", 50_000),
            new Transaction("A05", 40_000)
        );

        ExecutorService executor = Executors.newFixedThreadPool(3);
        List<Future<Long>> futures = new ArrayList<>();
        boolean completed = false;

        try {
            int batchSize = 2;
            for (int start = 0; start < transactions.size(); start += batchSize) {
                int end = Math.min(start + batchSize, transactions.size());
                List<Transaction> batch =
                    List.copyOf(transactions.subList(start, end));

                Callable<Long> task = () -> {
                    long batchTotal = 0L;
                    for (Transaction transaction : batch) {
                        if (Thread.currentThread().isInterrupted()) {
                            throw new InterruptedException("Tác vụ bị yêu cầu dừng");
                        }
                        if (transaction.amountVnd() < 0) {
                            throw new IllegalArgumentException(
                                "Số tiền âm tại " + transaction.id()
                            );
                        }
                        batchTotal = Math.addExact(
                            batchTotal, transaction.amountVnd()
                        );
                    }
                    return batchTotal;
                };

                futures.add(executor.submit(task));
            }

            long grandTotal = 0L;
            for (Future<Long> future : futures) {
                long partialTotal = future.get(2, TimeUnit.SECONDS);
                grandTotal = Math.addExact(grandTotal, partialTotal);
            }

            completed = true;
            System.out.println("Tổng doanh thu = " + grandTotal + " VND");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Luồng thu thập kết quả bị ngắt");
        } catch (TimeoutException e) {
            System.err.println("Hết thời gian chờ kết quả của một lô");
        } catch (ExecutionException e) {
            System.err.println("Lô xử lý thất bại: " + e.getCause());
        } finally {
            if (!completed) {
                for (Future<Long> future : futures) {
                    future.cancel(true);
                }
            }

            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Với dữ liệu mẫu, chương trình in:

```text
Tổng doanh thu = 490000 VND
```

Quá trình thực hiện:

1. `newFixedThreadPool(3)` tạo executor có tối đa ba worker đang chạy đồng thời.
2. Vòng lặp chia 5 giao dịch thành 3 lô: hai lô gồm 2 giao dịch và một lô gồm 1 giao dịch.
3. `List.copyOf` tạo danh sách lô không thể sửa bằng các thao tác trên danh sách, giúp tác vụ chỉ đọc đầu vào. Các bản ghi `Transaction` là `record` có trường bất biến.
4. `submit(task)` gửi ba `Callable` vào executor và lưu từng `Future<Long>`.
5. Mỗi tác vụ tự cộng tổng: `200000`, `250000` và `40000`. Các tác vụ có thể hoàn thành theo thứ tự bất kỳ.
6. Luồng chính gọi `get` cho từng `Future` để lấy đủ kết quả, rồi cộng thành `490000`. Việc đọc theo thứ tự danh sách `futures` **không** có nghĩa các tác vụ chạy tuần tự.
7. Nếu thành công, executor được đóng có kiểm soát; nếu lỗi hoặc timeout, các `Future` được yêu cầu hủy trước khi đóng.

**Điểm thiết kế:** Không dùng biến `grandTotal` chung để các worker cùng cập nhật. Mỗi tác vụ trả về kết quả riêng, còn bước gộp chạy trên một luồng. Đây là mô hình *map (mỗi lô) → reduce (gộp kết quả)* rất phù hợp với xử lý batch.

**Lưu ý về ngoại lệ:** Trong ví dụ, lỗi thực thi của `Callable` được bọc trong `ExecutionException` và lấy nguyên nhân bằng `getCause()`. Các lỗi không kiểm tra khác, ví dụ `ArithmeticException` khi tổng bị tràn, vẫn có thể lan ra luồng chính. Hệ thống thực tế nên ghi log có mã lô, đánh dấu batch thất bại và quyết định retry hoặc đưa vào luồng xử lý lỗi; không dùng tổng một phần làm kết quả chính thức.

## 5. Timeout, hủy và ngắt luồng

### `get()` có thể chặn luồng gọi

`Future` giúp chạy công việc ở luồng khác, nhưng `future.get()` **vẫn là lời gọi blocking**. Nếu gọi ngay sau từng `submit` trong cùng vòng lặp, bạn vô tình hạn chế sự đồng thời:

```java
// Kém hiệu quả: chờ xong tác vụ thứ nhất mới gửi tác vụ thứ hai.
for (Callable<Long> task : tasks) {
    Future<Long> future = executor.submit(task);
    process(future.get());
}

// Tốt hơn khi các tác vụ độc lập: gửi hết trước, rồi mới thu kết quả.
List<Future<Long>> futures = new ArrayList<>();
for (Callable<Long> task : tasks) {
    futures.add(executor.submit(task));
}
for (Future<Long> future : futures) {
    process(future.get());
}
```

Đây là các đoạn minh họa trong một phương thức có sẵn `executor`, `tasks`, `process` và xử lý các ngoại lệ bắt buộc.

### Timeout của từng tác vụ khác timeout cho toàn batch

Trong ví dụ đầy đủ, mỗi `future.get(2, TimeUnit.SECONDS)` được giới hạn 2 giây **tính từ lúc gọi `get`**. Nếu cần giới hạn **tổng thời gian thu kết quả của batch**, hãy dùng một deadline chung:

```java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);
long grandTotal = 0L;

for (Future<Long> future : futures) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        throw new TimeoutException("Batch vượt quá 2 giây");
    }
    grandTotal = Math.addExact(
        grandTotal, future.get(remaining, TimeUnit.NANOSECONDS)
    );
}
```

`System.nanoTime()` thích hợp để đo khoảng thời gian trôi qua, tránh phụ thuộc việc chỉnh đồng hồ hệ thống. Với thời hạn thực tế ngắn như ví dụ, phép cộng và trừ này đáp ứng mục đích tính thời gian tương đối.

### Hủy là yêu cầu hợp tác

`future.cancel(true)` có thể gửi tín hiệu interrupt đến thread đang thực thi; nó không cưỡng bức dừng mã Java tùy ý. Tác vụ tính toán dài nên kiểm tra `Thread.currentThread().isInterrupted()` hoặc đáp ứng `InterruptedException` từ các phương thức blocking. Nếu bắt `InterruptedException` nhưng chưa thể ném tiếp, hãy khôi phục trạng thái bằng `Thread.currentThread().interrupt()` và thoát phù hợp.

Với tác vụ gọi I/O, thời gian ngắt và khả năng hủy còn phụ thuộc vào thư viện, loại I/O và timeout của chính thao tác đó. `Future.cancel` không thay thế timeout cho kết nối mạng, cơ sở dữ liệu hoặc API ngoài.

## 6. Đọc và xử lý lỗi đúng cách

| Tình huống | Biểu hiện khi gọi `get` | Hướng xử lý |
| --- | --- | --- |
| Tác vụ thành công | Trả về `V` | Kiểm tra kết quả, gộp vào batch |
| `Callable.call()` ném ngoại lệ | `ExecutionException` | Xem `getCause()`, gắn mã lô, ghi nhận lỗi, cân nhắc retry |
| Luồng chờ kết quả bị interrupt | `InterruptedException` | Khôi phục cờ interrupt, ngừng chờ và hủy phần việc cần thiết |
| Chờ vượt thời hạn | `TimeoutException` | Xử lý SLA, chủ động `cancel(true)` nếu không cần kết quả nữa |
| `Future` đã bị hủy | `CancellationException` (unchecked) | Xem như kết quả không sử dụng được; xử lý chính sách hủy |

Một số nguyên tắc:

- Không bắt `Exception` rồi trả mặc định `0` hoặc danh sách rỗng: lỗi thật có thể biến thành dữ liệu báo cáo sai.
- Retry cần có giới hạn số lần, khoảng chờ và điều kiện lỗi có thể khôi phục. Khi tác vụ có side effect như ghi DB, hãy tính đến idempotency để tránh ghi trùng.
- Nếu một lô lỗi, quyết định rõ cả batch thất bại hay có chính sách cho phép kết quả một phần. Không được ngầm coi tổng thiếu lô là tổng hợp lệ.
- Không bỏ qua `InterruptedException`: luồng điều phối có thể đang được yêu cầu dừng do hệ thống shutdown hoặc hủy request.
- Với `Future` bị hủy, `isDone()` vẫn có thể trả `true`; không dùng một mình nó để kết luận xử lý thành công.

## 7. Thu kết quả theo thứ tự nào?

Khi thu bằng vòng lặp trên `List<Future<V>>`, bạn **chờ theo thứ tự đã gửi**, dù thực tế tác vụ B có thể xong trước A. Điều này thuận tiện khi kết quả cần giữ đúng vị trí tương ứng với dữ liệu đầu vào, nhưng có thể làm chậm việc xử lý các kết quả đã sẵn sàng.

Java có những cách khác:

| API | Đặc điểm | Dùng khi nào |
| --- | --- | --- |
| `submit` + danh sách `Future` | Gửi từng tác vụ, tự quản lý từng kết quả | Cần gắn tác vụ với ID, chính sách hủy riêng |
| `invokeAll(tasks)` | Gửi cả nhóm, chờ tất cả hoàn tất rồi trả danh sách `Future` theo thứ tự đầu vào | Batch cần kết thúc đầy đủ trước khi gộp; cần đọc từng `get()` để thấy lỗi |
| `invokeAll(tasks, timeout, unit)` | Chờ tối đa thời hạn nhóm; yêu cầu hủy các tác vụ chưa hoàn tất khi hết hạn | Muốn giới hạn thời gian chạy của cả nhóm |
| `ExecutorCompletionService<V>` | Lấy `Future` theo **thứ tự hoàn tất** qua `take()`/`poll()` | Muốn xử lý kết quả lô nhanh ngay khi từng lô xong |
| `CompletableFuture<V>` | Hỗ trợ kết hợp và tạo chuỗi các bước xử lý kết quả | Pipeline có các bước phụ thuộc và cần mô hình composition |

Ví dụ dùng `invokeAll` trong một phương thức có sẵn executor và tập jobs:

```java
List<Callable<Long>> jobs = List.of(
    () -> 100L,
    () -> 250L,
    () -> 50L
);
List<Future<Long>> results = executor.invokeAll(jobs);

long total = 0L;
for (Future<Long> future : results) {
    total = Math.addExact(total, future.get());
}
// total = 400
```

`invokeAll` chờ các tác vụ trong nhóm hoàn tất hoặc bị hủy; nó không tự ném lỗi mà từng `Callable` đã phát sinh. Lỗi ấy vẫn xuất hiện khi gọi `get()` trên `Future` tương ứng.

Nếu cần nhận kết quả ngay khi hoàn tất, có thể dùng `ExecutorCompletionService`:

```java
ExecutorCompletionService<Long> completion =
    new ExecutorCompletionService<>(executor);

for (Callable<Long> job : jobs) {
    completion.submit(job);
}
for (int i = 0; i < jobs.size(); i++) {
    Future<Long> finished = completion.take();
    process(finished.get());
}
```

`take()` chặn đến khi có một tác vụ hoàn thành. Cách này không đảm bảo thứ tự đầu vào; nếu cần ghép lại theo giao dịch hay lô, hãy để kết quả chứa `batchId` và dùng ID để đối chiếu.

## 8. Thiết kế cho xử lý dữ liệu ở quy mô lớn

### Chọn kích thước lô và thread pool

Một tác vụ cho mỗi bản ghi thường tạo quá nhiều đối tượng và áp lực điều phối. Ngược lại, chia thành quá ít lô khiến nhiều worker rảnh. Hãy bắt đầu bằng kích thước lô có ý nghĩa (ví dụ vài trăm hoặc vài nghìn bản ghi tùy chi phí xử lý), đo thời gian rồi điều chỉnh.

- **CPU-bound** (parse, chuẩn hóa, tính toán nặng): số worker thường nên gần số lõi CPU có thể dùng, rồi đo thực tế.
- **I/O-bound** (gọi dịch vụ, truy vấn DB): có thể cần nhiều tác vụ chờ I/O hơn số lõi, nhưng phải tôn trọng giới hạn của DB/API và connection pool.
- **Memory-bound**: tăng số tác vụ đồng thời có thể làm tốn bộ nhớ hoặc tăng GC; hãy quan sát kích thước dữ liệu giữ trong các `Future` và hàng đợi.

`Executors.newFixedThreadPool(n)` giới hạn số worker nhưng sử dụng hàng đợi công việc không giới hạn dung lượng theo cấu hình mặc định. Nếu producer gửi nhanh hơn tốc độ xử lý trong thời gian dài, hàng đợi có thể phình to. Trong ứng dụng production, cân nhắc `ThreadPoolExecutor` với queue có giới hạn, chính sách từ chối hoặc backpressure:

```java
ExecutorService boundedExecutor = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Đoạn trên cần import `java.util.concurrent.ThreadPoolExecutor` và `java.util.concurrent.ArrayBlockingQueue`. `CallerRunsPolicy` cho phép luồng gửi tự chạy tác vụ khi pool và queue bão hòa (nếu executor còn hoạt động), giúp làm chậm producer. Cũng có thể chọn chính sách từ chối tường minh để tầng gọi xử lý quá tải. Luôn đóng executor khi không dùng nữa.

### Giữ dữ liệu và trạng thái rõ ràng

- Chuẩn hóa và kiểm tra đầu vào trước khi chia lô, hoặc để mỗi lô trả riêng cả dữ liệu hợp lệ lẫn danh sách lỗi theo một cấu trúc kết quả.
- Không cho nhiều `Callable` cùng thêm vào một `ArrayList` hoặc cập nhật một `HashMap` thông thường nếu chưa đồng bộ hóa.
- Gắn `batchId`/`partitionId` và số bản ghi đã xử lý vào kết quả để kiểm tra tính đầy đủ, phát hiện thiếu hoặc xử lý lặp.
- Nếu phải ghi kết quả xuống DB hoặc queue, xác định rõ ranh giới transaction, cơ chế retry và khả năng thực hiện lại an toàn.
- Không gửi công việc con vào cùng một pool nhỏ rồi chờ `get()` ngay trong worker nếu toàn bộ worker đều có thể bị chiếm bởi tác vụ đang chờ; thiết kế đó có nguy cơ **thread starvation deadlock**.

`Callable` và `Future` trong ví dụ chỉ thực thi trên các thread của **cùng một JVM**. Chúng không tự giải quyết phân vùng giữa nhiều máy, bảo đảm truyền nhận thông điệp, checkpoint, xử lý window/event time hay khôi phục trạng thái của hệ thống streaming và phân tán. Những khả năng đó đòi hỏi kiến trúc hoặc framework tương ứng.

## 9. Kiểm chứng kết quả và các lỗi thường gặp

Khi triển khai xử lý song song, hãy đối chiếu kết quả với thuật toán tuần tự trên cùng dữ liệu và kiểm tra những tình huống sau:

| Tình huống kiểm thử | Kỳ vọng |
| --- | --- |
| Dữ liệu rỗng | Tổng bằng 0, không treo, vẫn đóng executor |
| Một phần tử / số phần tử không chia hết kích thước lô | Không bỏ sót lô cuối |
| Giá trị lớn gây tràn `long` | Phát hiện lỗi, không âm thầm trả kết quả sai |
| Bản ghi không hợp lệ | Lô lỗi, batch tuân theo chính sách lỗi đã định |
| Một lô chậm hơn timeout | Có tín hiệu timeout và hủy/thu hồi tài nguyên phù hợp |
| Luồng điều phối bị interrupt | Không nuốt tín hiệu; khôi phục interrupt và kết thúc hợp lý |
| Nhiều tác vụ cùng chạy | Kết quả đúng bất kể thứ tự hoàn tất |
| Tải vào vượt năng lực xử lý | Queue/memory có giới hạn hoặc có cơ chế backpressure |

Các sai lầm đáng tránh là gọi `get()` quá sớm, tưởng `isDone()` nghĩa là thành công, coi `cancel(true)` là dừng tức thì, bỏ `shutdown()`, chia tác vụ quá nhỏ, và gộp kết quả bằng biến mutable chia sẻ.

## 10. Bài tập tự thực hành

1. **Thống kê giao dịch:** Thay giá trị trả về `Long` bằng một `record BatchStats(long count, long total, long rejected)`. Mỗi `Callable<BatchStats>` kiểm tra giao dịch, trả số dòng hợp lệ, số bị từ chối và tổng tiền. Gộp kết quả, xác minh `count + rejected` bằng số dòng đầu vào.
2. **Lô chậm và timeout:** Thêm một tác vụ mô phỏng chậm bằng `TimeUnit.SECONDS.sleep(3)`. Đặt timeout 1 giây, quan sát `TimeoutException`, yêu cầu hủy tác vụ rồi kiểm tra tài nguyên đã được thu hồi.
3. **Thứ tự hoàn tất:** Cho các lô ngủ những khoảng khác nhau, so sánh thu kết quả theo `List<Future<?>>` với `ExecutorCompletionService`. Ghi `batchId` để đảm bảo kết quả vẫn gắn đúng nguồn, dù thứ tự nhận thay đổi.

**Ghi nhớ:** `Callable<V>` định nghĩa công việc có kết quả, `ExecutorService` điều phối việc chạy và `Future<V>` quản lý việc chờ, lấy hoặc hủy kết quả. Với pipeline xử lý dữ liệu, nên chia thành các lô độc lập, trả kết quả cục bộ, gộp có kiểm chứng và quản lý đầy đủ timeout, lỗi, tài nguyên cùng khả năng điều tiết tải.
