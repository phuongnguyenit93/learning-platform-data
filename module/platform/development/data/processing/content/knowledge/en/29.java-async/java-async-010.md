# Giữ giới hạn truy cập cơ sở dữ liệu hoặc dịch vụ ngoài

Trong chương **Java bất đồng bộ** của module **DATA_PROCESSING**, một pipeline thường phải xử lý nhiều bản ghi bằng Java Collections, Stream API và các tác vụ chạy đồng thời. Dữ liệu có thể cần đọc thêm từ cơ sở dữ liệu (database, DB), gọi HTTP API để làm giàu thông tin, kiểm tra với dịch vụ bên ngoài rồi mới lọc, biến đổi, gom nhóm, join hoặc tổng hợp. Khi tăng số tác vụ song song, hệ thống cũng tăng số kết nối, truy vấn hoặc yêu cầu gửi tới các tài nguyên phụ thuộc.

**Giới hạn truy cập** là cơ chế giữ số yêu cầu đồng thời và tốc độ gửi yêu cầu trong ngân sách cho phép. Nó giúp tránh làm cạn connection pool, vượt hạn mức API, tạo hàng đợi vô hạn và khuếch đại lỗi khi dịch vụ bên ngoài chậm. Đây là một phần thiết yếu của việc thiết kế pipeline batch, streaming và xử lý phân tán có điều tiết tải (*backpressure*), timeout, xử lý lỗi và kiểm chứng kết quả.

Sau bài này, bạn sẽ:

- Phân biệt giới hạn **đồng thời** (concurrency), **tốc độ** (rate), **số kết nối**, **số tác vụ chờ** và **thời gian chờ**.
- Dùng `Semaphore` để giới hạn số lời gọi DB/API đang thực thi, kể cả khi có nhiều worker thread.
- Phối hợp `ExecutorService`, `Future`, timeout, hủy tác vụ và cơ chế giải phóng tài nguyên.
- Áp dụng giới hạn kết nối JDBC, hạn mức HTTP API, retry có kiểm soát và backpressure.
- Chọn phạm vi giới hạn phù hợp khi ứng dụng có nhiều instance hoặc chia dữ liệu thành nhiều partition.

## 1. Tại sao tăng số luồng không đồng nghĩa tăng thông lượng?

Giả sử một hệ thống làm giàu 50.000 giao dịch bằng cách tra cứu hồ sơ khách hàng:

```mermaid
flowchart LR
    A["Batch giao dịch"] --> B["Chia thành tác vụ"]
    B --> C["ExecutorService"]
    C --> D["Giới hạn truy cập"]
    D --> E["DB / HTTP API"]
    E --> F["Chuẩn hóa và join kết quả"]
    F --> G["Tổng hợp và kiểm chứng"]
```

Đặt thread pool thành 100 **không** có nghĩa hệ thống có khả năng xử lý 100 lời gọi DB/API cùng lúc. DB có thể chỉ cấp được 10 kết nối; API có thể cho tối đa 20 request mỗi giây; proxy có thể đóng kết nối khi quá tải. Nếu không chủ động điều tiết:

1. Tác vụ bị kẹt trong lúc lấy connection hoặc chờ HTTP response, làm đầy worker pool.
2. Hàng đợi request tăng, độ trễ cuối (*tail latency*) và mức dùng bộ nhớ tăng theo.
3. Hệ thống phát sinh lỗi như timeout, `SQLTransientConnectionException` hoặc HTTP `429 Too Many Requests`.
4. Retry dồn dập có thể đẩy tải lên cao hơn, khiến lỗi lan rộng sang các dịch vụ khác.
5. Một batch có thể thu được kết quả thiếu hoặc trùng nếu xử lý lỗi không rõ ràng.

Ta cần bảo vệ tài nguyên chung bằng một **ngân sách truy cập** được quản lý tường minh.

## 2. Các loại giới hạn cần tách biệt

| Loại | Trả lời câu hỏi | Công cụ / cấu hình thường dùng |
| --- | --- | --- |
| **Concurrency limit** | Tại một thời điểm có bao nhiêu yêu cầu đang thực thi? | `Semaphore`, bulkhead, số connection đang dùng |
| **Rate limit** | Trong một khoảng thời gian được gửi bao nhiêu yêu cầu? | Token bucket, leaky bucket, bộ điều tiết tốc độ |
| **Connection limit** | Có tối đa bao nhiêu kết nối DB/HTTP có thể giữ? | JDBC connection pool, HTTP connection manager |
| **Queue / pending limit** | Cho phép bao nhiêu tác vụ chưa chạy đang chờ? | Bounded queue, chính sách từ chối, backpressure |
| **Timeout / deadline** | Một yêu cầu hoặc cả batch được chờ tối đa bao lâu? | JDBC query timeout, HTTP timeout, `Future.get(timeout)` |

Các giới hạn này liên quan nhưng **không thay thế nhau**.

Ví dụ, cho phép tối đa 5 yêu cầu cùng lúc bằng `Semaphore(5)` vẫn có thể tạo ra 100 yêu cầu/giây nếu mỗi lời gọi chỉ mất 50 ms; điều đó vẫn vượt hạn mức 20 yêu cầu/giây của API. Ngược lại, giới hạn trung bình 20 yêu cầu/giây không ngăn 20 yêu cầu khởi động gần như cùng lúc và làm đầy pool chỉ có 5 kết nối.

Một phép ước lượng giúp thiết kế ban đầu là:

\[
\text{Số yêu cầu đồng thời trung bình} \approx
\text{Thông lượng (request/s)} \times
\text{Thời gian xử lý trung bình (s)}
\]

Đây là dạng ứng dụng của **Little's Law** trong trạng thái ổn định. Nếu API đáp ứng trung bình 0,4 giây và muốn đạt 10 request/giây, hệ thống cần khoảng 4 lời gọi đồng thời đang hoạt động. Công thức chỉ để ước lượng; còn phải đo độ trễ p95/p99, kích thước hàng đợi, lỗi và giới hạn thực tế từ nhà cung cấp.

## 3. Dùng `Semaphore` làm cổng giới hạn đồng thời

`java.util.concurrent.Semaphore` nắm giữ một số *permit* (vé truy cập). Tác vụ phải lấy một permit trước khi dùng tài nguyên và trả lại permit khi hoàn tất.

```java
Semaphore dbSlots = new Semaphore(3, true);

dbSlots.acquire(); // Chờ khi đã có 3 tác vụ khác đang giữ permit.
try {
    // Gọi DB hoặc dịch vụ ngoài.
} finally {
    dbSlots.release(); // Luôn hoàn trả permit đã lấy.
}
```

`acquire()` có thể ném `InterruptedException` và đoạn minh họa cần được đặt trong phương thức khai báo hoặc xử lý ngoại lệ đó. Tham số thứ hai `true` bật chế độ ưu tiên công bằng cho các luồng đang xếp hàng tại những điểm lấy permit được hỗ trợ; tính công bằng có thêm chi phí điều phối và không biến lịch chạy của hệ thống thành hoàn toàn xác định.

**Vị trí `acquire()` và `release()` quyết định giới hạn có đúng hay không:**

- Lấy permit **ngay trước khi bắt đầu** phần sử dụng tài nguyên cần bảo vệ.
- Chỉ gọi `release()` sau khi **đã lấy được** permit; đặt trong `finally` để không rò rỉ khi xử lý lỗi.
- Giữ permit trong suốt thời gian kết nối/truy vấn/yêu cầu đang hoạt động; tránh trả permit trước khi thao tác bất đồng bộ thật sự hoàn tất.
- Không giữ permit trong giai đoạn xử lý CPU độc lập, ngủ trước retry, serialize kết quả hoặc gộp dữ liệu nếu các giai đoạn ấy không chiếm tài nguyên đang giới hạn.
- Chia các nhóm permit theo từng tài nguyên: DB A, DB B và API C có ngân sách riêng.

Một `Semaphore` chỉ điều tiết các luồng thực sự **dùng chung đúng đối tượng semaphore đó**. Tạo `new Semaphore(3)` trong mỗi tác vụ sẽ không giữ được tổng giới hạn 3; mỗi tác vụ khi ấy lại có riêng 3 permit.

### Vì sao không chỉ giảm kích thước thread pool?

Với `newFixedThreadPool(8)`, ta có nhiều nhất 8 worker thực thi đồng thời. Tuy nhiên, các worker có thể làm nhiều việc khác nhau: parse/validate, truy vấn DB, gọi API, biến đổi dữ liệu. Nếu DB chỉ chịu được 3 truy vấn cùng lúc, một semaphore riêng giữ số truy vấn DB tối đa 3 mà vẫn cho các worker khác thực hiện công việc độc lập.

Thread pool giới hạn **số worker**, còn semaphore giới hạn **số lần sử dụng tài nguyên**. Một hệ thống production thường cần cả hai, cùng cơ chế ngăn hàng đợi tăng vô hạn.

## 4. Ví dụ hoàn chỉnh Java 17: xử lý 12 bản ghi, tối đa 3 lời gọi ngoài

Ví dụ sau mô phỏng một dịch vụ bên ngoài bằng `sleep(150 ms)` để dễ chạy mà không cần tài khoản DB/API thật. Một pool 8 worker xử lý 12 phần tử; semaphore giữ **tối đa 3 lời gọi đồng thời**. Các worker trả về kết quả độc lập để bước tổng hợp không phải cập nhật một biến chung.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class LimitedExternalAccessExample {
    record ProcessedRecord(int id, long normalizedValue) {}

    static ProcessedRecord callExternalService(
            int id,
            Semaphore serviceSlots,
            AtomicInteger activeCalls,
            AtomicInteger peakCalls) throws InterruptedException {

        serviceSlots.acquire();
        try {
            int nowActive = activeCalls.incrementAndGet();
            peakCalls.accumulateAndGet(nowActive, Math::max);
            try {
                // Mô phỏng thời gian đợi I/O của API hoặc DB.
                TimeUnit.MILLISECONDS.sleep(150);
                return new ProcessedRecord(id, id * 100L);
            } finally {
                activeCalls.decrementAndGet();
            }
        } finally {
            serviceSlots.release();
        }
    }

    public static void main(String[] args) {
        Semaphore serviceSlots = new Semaphore(3, true);
        AtomicInteger activeCalls = new AtomicInteger();
        AtomicInteger peakCalls = new AtomicInteger();
        ExecutorService workers = Executors.newFixedThreadPool(8);
        List<Future<ProcessedRecord>> futures = new ArrayList<>();
        boolean completed = false;

        try {
            // Gửi tất cả tác vụ trước, không get() ngay sau từng submit().
            for (int id = 1; id <= 12; id++) {
                final int recordId = id;
                Callable<ProcessedRecord> task = () ->
                    callExternalService(
                        recordId, serviceSlots, activeCalls, peakCalls
                    );
                futures.add(workers.submit(task));
            }

            // Deadline chung cho toàn bộ giai đoạn thu kết quả.
            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(5);
            int processed = 0;
            long total = 0L;

            for (Future<ProcessedRecord> future : futures) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0L) {
                    throw new TimeoutException("Batch quá thời hạn");
                }

                ProcessedRecord result =
                    future.get(remaining, TimeUnit.NANOSECONDS);
                total = Math.addExact(total, result.normalizedValue());
                processed++;
            }

            completed = true;
            System.out.printf(
                "Đã xử lý: %d, tổng: %d, đỉnh đồng thời: %d%n",
                processed, total, peakCalls.get()
            );
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Luồng điều phối bị ngắt");
        } catch (TimeoutException e) {
            System.err.println("Hết thời gian chờ batch: " + e.getMessage());
        } catch (ExecutionException e) {
            System.err.println("Tác vụ lỗi: " + e.getCause());
        } finally {
            if (!completed) {
                for (Future<ProcessedRecord> future : futures) {
                    future.cancel(true);
                }
            }

            workers.shutdown();
            try {
                if (!workers.awaitTermination(3, TimeUnit.SECONDS)) {
                    workers.shutdownNow();
                }
            } catch (InterruptedException e) {
                workers.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Kết quả mẫu:

```text
Đã xử lý: 12, tổng: 7800, đỉnh đồng thời: 3
```

Con số **đỉnh đồng thời** có thể khác theo lịch thực thi, nhưng luôn **không vượt quá 3**. Với 12 bản ghi, tổng `100 × (1 + 2 + ... + 12) = 7800` luôn như nhau nếu xử lý thành công.

Đọc kỹ các điểm sau:

1. `newFixedThreadPool(8)` tạo tối đa 8 worker; `new Semaphore(3, true)` giữ tối đa 3 lời gọi mô phỏng đang hoạt động.
2. Luồng đang chờ `serviceSlots.acquire()` chưa được tính vào số lời gọi ngoài đang thực thi. Worker chờ permit vẫn chiếm một thread của pool.
3. `finally` bên trong giảm `activeCalls` khi hoàn tất tác vụ mô phỏng, kể cả khi bị interrupt; `finally` bên ngoài hoàn trả đúng permit.
4. Mọi `Future` được tạo trước khi luồng chính bắt đầu đợi, giúp các worker có cơ hội chạy đồng thời.
5. Timeout dùng một mốc thời gian chung (`System.nanoTime()`), tránh cộng dồn thời gian đợi cho từng `Future`. Khi timeout hoặc lỗi, chương trình yêu cầu hủy những tác vụ còn lại.
6. `Future.cancel(true)` là yêu cầu ngắt/hủy, không bảo đảm tác vụ chấm dứt tức thì. Đoạn mô phỏng dùng `sleep` nên đáp ứng interrupt, nhưng I/O thực phụ thuộc thư viện và timeout của kết nối.
7. Executor được đóng trong `finally`. Đối với hệ thống phục vụ liên tục, executor thường được tạo một lần theo vòng đời service và đóng khi service dừng.

Ví dụ này kiểm chứng **giới hạn đồng thời**, chưa giới hạn số yêu cầu trên giây. Nó cũng sử dụng `newFixedThreadPool` với hàng đợi mặc định không giới hạn dung lượng; cần kiểm soát số tác vụ chờ ở môi trường tải lớn.

## 5. Đặt giới hạn với JDBC và connection pool

Trong ứng dụng Java, nên dùng `DataSource`/connection pool để tái sử dụng kết nối DB. Các pool như HikariCP thường có tham số số kết nối tối đa, thời gian chờ lấy kết nối và thời gian sống kết nối. Đây là giới hạn ở **tầng kết nối vật lý**. Semaphore có thể đặt một ngưỡng **nghiệp vụ** thấp hơn để dành tài nguyên cho request khác.

Ví dụ một service có pool tối đa 10 kết nối, trong đó pipeline batch được dùng tối đa 6 kết nối để còn năng lực cho luồng xử lý trực tuyến:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.OptionalLong;
import java.util.concurrent.Semaphore;
import javax.sql.DataSource;

public class TransactionReader {
    private final DataSource dataSource;
    private final Semaphore batchDbSlots = new Semaphore(6);

    public TransactionReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OptionalLong findAmount(long transactionId)
            throws SQLException, InterruptedException {
        batchDbSlots.acquire();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                 "SELECT amount_vnd FROM transactions WHERE id = ?"
             )) {

            statement.setLong(1, transactionId);
            statement.setQueryTimeout(2); // Đơn vị: giây.

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next()
                    ? OptionalLong.of(rows.getLong("amount_vnd"))
                    : OptionalLong.empty();
            }
        } finally {
            batchDbSlots.release();
        }
    }
}
```

Trong ví dụ JDBC:

- `Connection`, `PreparedStatement` và `ResultSet` được đóng bằng `try-with-resources`. Đối với connection pool, việc đóng `Connection` proxy thường trả kết nối về pool.
- Permit được giữ từ lúc bắt đầu lấy connection cho đến sau khi truy vấn hoàn tất và connection được đóng.
- `setQueryTimeout(2)` là timeout cho truy vấn theo hỗ trợ của JDBC driver; cần cấu hình thêm timeout lấy kết nối, kết nối mạng và các giới hạn DB ở tầng thích hợp.
- `new Semaphore(6)` giới hạn **trên một đối tượng `TransactionReader`**. Nếu tạo nhiều reader, mỗi reader có bộ đếm riêng; muốn hạn mức chung cho pipeline trong một JVM thì phải chia sẻ limiter.
- Phép đo cần đối chiếu cả số connection đang sử dụng trong pool và số truy vấn đang chạy ở DB để xác nhận giới hạn thực sự đạt mục tiêu.

Không giải quyết quá tải bằng cách tăng vô điều kiện `maximumPoolSize`: database còn có hạn mức phiên kết nối, RAM, CPU, khóa dữ liệu, số query phức tạp và contention. Với một truy vấn nặng, giảm concurrency đôi khi làm **tăng** thông lượng tổng thể và ổn định độ trễ.

## 6. Giới hạn tốc độ khi gọi HTTP API

API bên ngoài thường công bố quota như **10 request/giây**, **1.000 request/phút** hoặc **100 request burst**. Một quota tốc độ là quy tắc khác với concurrency. Thiết kế đầy đủ thường dùng:

```text
Tác vụ chuẩn bị dữ liệu
      ↓
Hàng đợi có giới hạn / backpressure
      ↓
Rate limiter (giới hạn tốc độ bắt đầu request)
      ↓
Concurrency limiter (giới hạn request đang bay)
      ↓
HTTP client (connect + request timeout)
      ↓
Kiểm tra status, xử lý lỗi, thu hồi permit
```

### Ví dụ bộ điều tiết nhịp gọi tối giản

Java standard library không cung cấp sẵn một `RateLimiter` đa dụng giống các thư viện chuyên dụng. Đoạn sau phân bổ **thời điểm dự kiến bắt đầu** các lời gọi cách nhau tối thiểu một khoảng, hữu ích để hiểu cơ chế điều tiết:

```java
import java.util.concurrent.TimeUnit;

public class StartRatePacer {
    private final long spacingNanos;
    private long nextStartNanos = System.nanoTime();

    public StartRatePacer(int requestsPerSecond) {
        if (requestsPerSecond < 1 || requestsPerSecond > 1_000_000) {
            throw new IllegalArgumentException("Tốc độ không hợp lệ");
        }
        spacingNanos = TimeUnit.SECONDS.toNanos(1)
            / requestsPerSecond;
    }

    public void acquire() throws InterruptedException {
        long delay;
        synchronized (this) {
            long now = System.nanoTime();
            long reserved = Math.max(now, nextStartNanos);
            nextStartNanos = reserved + spacingNanos;
            delay = reserved - now;
        }
        if (delay > 0) {
            TimeUnit.NANOSECONDS.sleep(delay);
        }
    }
}
```

Ví dụ:

```java
StartRatePacer rate = new StartRatePacer(10);
Semaphore inFlight = new Semaphore(3);

// Đoạn sau nằm trong tác vụ có khai báo throws InterruptedException.
rate.acquire();   // Điều tiết gần đúng: 10 lượt bắt đầu mỗi giây.
inFlight.acquire();
try {
    // Gọi HTTP và chờ đến khi nhận được response hoặc kết thúc vì lỗi.
} finally {
    inFlight.release();
}
```

Đây chỉ là ví dụ **pacing trong một JVM**. Khi thread bị lập lịch muộn, các lượt đã đặt chỗ có thể bắt đầu gần nhau hơn dự kiến; tác vụ bị interrupt vẫn có thể để lại một lượt đặt chỗ chưa sử dụng. Vì thế, nó **không cam kết** tuân thủ chính xác cửa sổ trượt, burst hoặc quota từ nhà cung cấp. Trong production, hãy dùng thuật toán token bucket/leaky bucket được kiểm chứng, hoặc cơ chế quota của gateway; cấu hình theo cách nhà cung cấp định nghĩa giới hạn.

Với `java.net.http.HttpClient`, cần thêm timeout kết nối trên client và timeout cho từng `HttpRequest`, ví dụ:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/customers/123"))
    .timeout(Duration.ofSeconds(3))
    .GET()
    .build();
```

`HttpClient.send(request, ...)` chặn thread thực hiện cho đến khi nhận kết quả hoặc lỗi; phù hợp nếu được chạy trong executor có kiểm soát. `HttpClient.sendAsync(request, ...)` trả về `CompletableFuture`, không cần giữ thread đang chờ phản hồi như phiên bản đồng bộ. Tuy nhiên, **permit của in-flight limiter phải được hoàn trả theo vòng đời của lời gọi HTTP thực tế**, và xử lý cancellation cần chú ý vì hủy future không nhất thiết chấm dứt network I/O ngay lập tức. Với luồng `sendAsync`, nên dùng limiter hỗ trợ non-blocking acquisition, bộ đếm request thực tế và cơ chế cleanup tương ứng, tránh `Semaphore.acquire()` trực tiếp trên event loop.

## 7. Bounded queue và backpressure: giới hạn cả phần đang chờ

`Semaphore` chỉ giữ số lời gọi đang hoạt động; nó không trực tiếp giới hạn số tác vụ được gửi tới executor. Trong `Executors.newFixedThreadPool(n)`, hàng đợi công việc mặc định không giới hạn dung lượng. Nếu producer đẩy hàng triệu bản ghi thành hàng triệu `Callable`, hệ thống có thể hết bộ nhớ trước khi các tác vụ có cơ hội lấy permit.

Một cấu hình điều tiết tải có hàng đợi hữu hạn:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService boundedExecutor = new ThreadPoolExecutor(
    8, 8,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Ở đây có tối đa 8 tác vụ chạy trên worker và 100 tác vụ chờ trong queue. `CallerRunsPolicy` cho luồng gửi tự thực thi công việc khi pool và queue đều bão hòa, **nếu executor chưa shutdown**. Từ đó producer tự chậm lại. Tuy nhiên, cách này cũng có thể khiến thread điều phối hoặc request thread bị chặn; không nên áp dụng máy móc trên event loop, UI thread hoặc nơi không được phép blocking.

Các lựa chọn khi quá tải:

| Chính sách | Tác động | Trường hợp phù hợp |
| --- | --- | --- |
| Để producer chờ / `CallerRunsPolicy` | Giảm tốc độ tạo thêm việc | Pipeline batch cho phép chờ |
| Từ chối nhanh | Trả lỗi hoặc đưa công việc sang hệ thống hàng đợi khác | API cần bảo vệ độ trễ và tài nguyên |
| Buffer bền vững | Lưu sự kiện để xử lý sau | Hệ thống chấp nhận trễ, cần khôi phục |
| Giảm hoặc dừng tạm việc đọc upstream | Tác động ngược tới nguồn phát | Streaming có hỗ trợ backpressure |

Không có một chính sách đúng cho mọi hệ thống. Phải xác định dữ liệu có được phép mất hay không, độ trễ chấp nhận được, thứ tự xử lý và điều kiện retry. Với batch, có thể chia thành từng **cửa sổ công việc hữu hạn**, xử lý xong rồi nhận tiếp, tránh materialize hàng triệu `Future` cùng lúc.

## 8. Timeout, retry, quota và tránh khuếch đại sự cố

### Timeout theo từng tầng

Nên phân biệt các mốc:

- **Chờ trong queue:** tác vụ đã được submit nhưng chưa có worker thực thi.
- **Chờ lấy permit:** tác vụ có worker nhưng tài nguyên đang bận.
- **Chờ lấy connection:** JDBC pool chưa cấp được connection.
- **Kết nối / I/O:** connect timeout, HTTP request timeout hoặc JDBC query timeout.
- **Deadline toàn batch:** thời hạn cuối cho toàn bộ chuỗi đọc, chuẩn hóa và tổng hợp.

`Future.get(2, TimeUnit.SECONDS)` chỉ giới hạn thời gian **luồng gọi đợi kết quả**; nó không tự dừng task hoặc đóng HTTP connection. Có thể giới hạn thời gian lấy permit:

```java
if (!dbSlots.tryAcquire(300, TimeUnit.MILLISECONDS)) {
    throw new IllegalStateException("DB đang quá tải");
}
try {
    // Thao tác DB.
} finally {
    dbSlots.release();
}
```

Khi có timeout, luôn xác định ai chịu trách nhiệm hủy hoặc bỏ kết quả, ai đóng connection và trạng thái business của batch sẽ được ghi nhận ra sao.

### Khi nhận HTTP 429 hoặc 503

HTTP `429 Too Many Requests` có thể kèm header `Retry-After` cho biết thời điểm hoặc số giây nên chờ trước khi thử lại; HTTP `503 Service Unavailable` cũng có thể kèm `Retry-After`. Không tự động giả định mọi `4xx` đều retry được.

Thiết kế retry an toàn thường có đủ các điều kiện:

1. **Phân loại lỗi:** timeout tạm thời, `429`, `503` hoặc lỗi kết nối có thể retry theo chính sách; lỗi xác thực, đầu vào sai thường cần sửa dữ liệu/cấu hình.
2. **Giới hạn số lần:** ví dụ nhiều nhất 3 lượt thử, với một deadline tổng; không retry vô hạn.
3. **Exponential backoff + jitter:** giãn thời gian thử lại và thêm nhiễu ngẫu nhiên để tránh tất cả worker đồng loạt gọi lại.
4. **Tôn trọng `Retry-After`:** dùng giới hạn của nhà cung cấp và cập nhật rate limiter khi cần.
5. **Giải phóng permit giữa các lần thử:** không giữ connection/permit trong khi đang ngủ backoff; lần thử mới phải lấy permit lại.
6. **Idempotency:** với thao tác ghi, gửi tiền hoặc tạo đơn, phải có khóa idempotency hoặc cơ chế chống ghi trùng trước khi retry.

Ví dụ công thức backoff có jitter cho lượt thử `attempt` (bắt đầu từ 0):

```java
long capMillis = 5_000L;
long exponentialMillis =
    Math.min(capMillis, 200L * (1L << Math.min(attempt, 4)));
long delayMillis = java.util.concurrent.ThreadLocalRandom.current()
    .nextLong(exponentialMillis + 1L);
// Scheduler đặt lịch lần retry kế tiếp sau delayMillis.
```

Đây là cách chọn thời gian chờ, **không** phải cơ chế retry hoàn chỉnh. Trong hệ thống bất đồng bộ, hãy lập lịch lại bằng scheduler/queue để tránh giữ worker chỉ để `sleep`. Các lần thử lại cũng phải tuân thủ concurrency limit, rate limit, timeout và ngân sách retry.

### Circuit breaker và bulkhead

- **Bulkhead:** tách ngân sách dành cho từng phụ thuộc. API tra cứu A bị chậm không nên chiếm hết worker/connection của chức năng đọc DB B.
- **Circuit breaker:** khi lỗi liên tục hoặc latency vượt ngưỡng, tạm thời từ chối lời gọi mới rồi thử lại có kiểm soát. Nó giúp tránh dồn tải lên một dịch vụ đang lỗi, nhưng không thay thế rate limiter.
- **Fallback:** có thể dùng dữ liệu cache hoặc kết quả mặc định **chỉ khi nghiệp vụ cho phép**. Đối với tổng hợp tài chính hoặc dữ liệu yêu cầu tính đúng, trả giá trị mặc định im lặng sẽ gây sai lệch.

## 9. Nhiều service instance và xử lý phân tán

Một `Semaphore(5)` trong JVM A không biết đến `Semaphore(5)` trong JVM B. Nếu triển khai 4 instance, mỗi instance chạy tối đa 5 request thì hệ thống có thể tạo **20 request đồng thời** tới cùng một API.

| Phạm vi | Cơ chế phù hợp | Điều cần xác định |
| --- | --- | --- |
| Một thành phần trong một JVM | Dùng chung `Semaphore` hoặc limiter singleton | Ai sở hữu và đóng limiter? |
| Nhiều loại tác vụ cùng JVM | Limiter theo tài nguyên, chia quota giữa các nguồn gọi | Batch và online có cần ưu tiên khác nhau? |
| Nhiều JVM/pod | Gateway, distributed rate limiter hoặc chia quota theo số instance | Tính cả autoscaling, drift và khả năng mất liên lạc |
| Nhiều partition / worker phân tán | Quota tổng được phối hợp hoặc phân bổ theo partition | Rebalance và retry có làm vượt quota không? |

Nếu API chỉ cho 40 request/giây trên toàn bộ API key, 4 instance mỗi cái tự giới hạn 40 request/giây là sai. Có thể dùng cơ chế phân bổ quota trung tâm, hoặc chia tổng quota cho từng instance kèm vùng đệm để tránh vượt khi autoscaling. Quota phân tán cần định nghĩa cách xử lý khi hệ thống lưu trạng thái giới hạn bị lỗi (fail-open hay fail-closed) theo yêu cầu nghiệp vụ.

Hệ thống streaming còn cần liên kết tốc độ đọc upstream với khả năng xử lý downstream, thời gian cửa sổ và trạng thái khi retry. Semaphore và Future trong một JVM tự chúng không cung cấp checkpoint, exactly-once processing hay bảo đảm thứ tự dữ liệu giữa các máy.

## 10. Quan sát và kiểm chứng giới hạn

Trước khi tăng số worker hoặc nâng quota, hãy đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `in_flight_requests` | Số lời gọi DB/API thực sự đang hoạt động |
| `active_connections` / `idle_connections` | Mức sử dụng và độ dự phòng của connection pool |
| `pending_acquire` / `acquire_wait_ms` | Bao nhiêu tác vụ chờ permit và chờ bao lâu |
| `executor_queue_depth` | Số tác vụ chưa có worker, nguy cơ tích tụ |
| `request_rate`, `429_count` | Tốc độ gửi và tình trạng vượt quota |
| `latency_p50/p95/p99` | Độ trễ trung bình điển hình và đuôi phân phối |
| `timeout_count` / `retry_count` | Dịch vụ chậm và mức tải do retry |
| `records_processed` / `records_failed` | Mức hoàn tất của pipeline và khả năng thiếu dữ liệu |

Với tác vụ chia batch, hãy kiểm chứng theo các trường hợp:

1. **Không vượt concurrency:** tăng số task lên nhiều lần và xác nhận `in_flight_requests <= configured_limit` (trong phạm vi limiter đang kiểm tra).
2. **Không rò rỉ permit:** gây lỗi, timeout và interrupt; sau khi các thao tác thật sự kết thúc, số permit khả dụng phải trở lại ngưỡng ban đầu.
3. **Không vượt rate:** đo số request **bắt đầu thực tế** theo cửa sổ quota mà nhà cung cấp quy định, kể cả burst và retry.
4. **Không mất/nhân đôi dữ liệu:** so sánh số bản ghi đầu vào = thành công + thất bại + còn chờ, kiểm tra khóa bản ghi và kết quả với phép tính tuần tự.
5. **Chịu được downstream chậm:** cố tình tăng độ trễ DB/API; quan sát queue, memory, timeout, trạng thái hủy và cơ chế từ chối.
6. **Chịu được một instance mới:** scale lên, xuống và xác nhận quota toàn cụm vẫn được giữ.

Lưu ý rằng `Semaphore.availablePermits()` chỉ cho biết trạng thái tại một thời điểm, có thể thay đổi ngay lập tức do các luồng khác. Nó hữu ích để quan sát nhưng không thay thế phép đo request đang thực thi trong thực tế.

## 11. Bài tập thực hành

**Bài 1 — Giới hạn truy cập DB:** Sửa ví dụ `LimitedExternalAccessExample` để chạy 100 tác vụ, thread pool 16, semaphore 4. Ghi lại số lời gọi đồng thời tối đa, tổng kết quả và thời gian thực thi. Sau đó thử semaphore 1, 2, 8 và giải thích sự thay đổi.

**Bài 2 — Rate và concurrency:** Mô phỏng một HTTP API cho 5 request/giây và tối đa 2 request đồng thời. Kết hợp bộ điều tiết tốc độ với semaphore; ghi timestamp bắt đầu request, số in-flight, thời gian chờ permit và lỗi. Kiểm tra cả tình huống response trở nên chậm hơn.

**Bài 3 — Quá tải và retry:** Đặt hàng đợi executor có dung lượng 10, gửi nhanh 1.000 tác vụ; so sánh `CallerRunsPolicy` với chính sách từ chối rõ ràng. Cho 20% request giả lập trả lỗi tạm thời, thêm retry tối đa 2 lần với jitter; xác nhận các lượt retry không phá giới hạn.

**Bài 4 — Nhiều instance:** Giả lập 3 instance, mỗi instance sở hữu limiter riêng. Tính quota toàn cụm và sửa cấu hình để tôn trọng hạn mức 30 request/giây trên một API key. Giải thích điều gì xảy ra nếu instance thứ tư được khởi tạo mà quota chưa được phân phối lại.

## Tổng kết

Với pipeline xử lý dữ liệu bất đồng bộ, **thread pool** điều phối tác vụ, **semaphore** giữ số lời gọi đang hoạt động, **rate limiter** điều tiết tốc độ khởi tạo request, **connection pool** kiểm soát kết nối và **bounded queue/backpressure** kiểm soát phần việc đang chờ. Timeout, retry có giới hạn, idempotency, quan sát chỉ số và cơ chế hủy giúp pipeline giữ dữ liệu đúng khi DB hoặc API bên ngoài chậm, lỗi hoặc quá tải.

Khi tăng quy mô từ một batch trong JVM sang streaming hoặc xử lý phân tán, giới hạn phải được thiết kế theo **phạm vi tài nguyên thực tế**: mỗi instance, mỗi DB, mỗi API key và toàn cụm. Chỉ khi xác định đúng ngân sách và kiểm chứng bằng số liệu, việc tăng mức song song mới có thể mang lại thông lượng ổn định.
