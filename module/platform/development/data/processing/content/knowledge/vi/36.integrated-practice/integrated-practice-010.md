# Giới hạn tải khi làm giàu dữ liệu qua dịch vụ ngoài

Một pipeline **DATA_PROCESSING** nhận hàng trăm nghìn đơn hàng mỗi ngày. Bản ghi có `orderId`, `customerId` và `amount`; để phân tích doanh thu theo hạng khách hàng, hệ thống cần gọi dịch vụ bên ngoài lấy thêm `customerTier`. Trên tập dữ liệu nhỏ, gọi HTTP trong vòng lặp Java có vẻ đơn giản. Khi lưu lượng tăng, pipeline có thể gửi quá nhiều request, bị HTTP `429 Too Many Requests`, tạo hàng đợi không giới hạn, chờ phản hồi quá lâu và mất khả năng khôi phục sau lỗi.

Bài thực hành tổng hợp này đặt trọng tâm vào **giới hạn tải khi làm giàu dữ liệu (enrichment) qua dịch vụ ngoài**. Người học kết hợp Java Collections, concurrency, lọc/biến đổi, join theo khóa, kiểm soát lỗi, batch/streaming, quan sát và kiểm chứng kết quả. Sau bài học, bạn cần phân biệt rõ **số tác vụ đang chờ**, **số lời gọi đồng thời**, **tốc độ lời gọi theo thời gian**, **timeout/deadline**, và **hạn mức của chính dịch vụ phụ thuộc**.

> Nguyên tắc cốt lõi: **Không để tốc độ đọc dữ liệu quyết định vô hạn tốc độ gọi API.** Pipeline phải điều tiết tại ranh giới gọi dịch vụ; mỗi bản ghi phải có kết quả hoặc trạng thái xử lý rõ ràng, kể cả khi API chậm hay từ chối.

## 1. Đề bài và tiêu chí hoàn thành

Giả sử một ứng dụng cần đọc đơn hàng, lấy hạng khách hàng từ một API ngoài, sau đó tổng hợp doanh thu theo `tier`.

Dữ liệu đầu vào:

```json
[
  {"orderId":"O-101","customerId":"C-1","amountCents":12000},
  {"orderId":"O-102","customerId":"C-2","amountCents":9000},
  {"orderId":"O-103","customerId":"C-1","amountCents":5000}
]
```

API tra cứu giả định:

```text
GET /v1/customers/{customerId}/tier

200 OK             -> {"tier": "VIP"}
404 Not Found      -> khách hàng không có trong hệ thống tra cứu
429 Too Many Requests -> vượt giới hạn tốc độ, có thể có Retry-After
503 Service Unavailable -> lỗi tạm thời
401/403            -> sai xác thực hoặc không có quyền
```

Yêu cầu thiết kế minh họa:

| Ràng buộc | Giá trị cho bài thực hành | Tại sao cần? |
| --- | --- | --- |
| Số worker xử lý | 4 | Giới hạn công việc CPU/điều phối chạy cùng lúc. |
| Số task đã gửi nhưng chưa thu kết quả | Tối đa 8 | Tránh tạo hàng đợi vô hạn khi nguồn đọc nhanh. |
| Số tác vụ trong vùng gọi dịch vụ | Tối đa 2 | Bảo vệ connection, socket và tài nguyên dịch vụ ngoài. |
| Tốc độ bắt đầu attempt gọi API | Tối đa 5 lần/giây trong mô hình giới hạn cách đều | Không vượt ngân sách request của ví dụ. |
| Timeout mỗi HTTP attempt | Tối đa 400 ms | Tránh một lượt I/O chiếm worker quá lâu. |
| Deadline cho một đơn hàng | 3 giây từ lúc được nhận vào hàng tác vụ | Tính cả thời gian xếp hàng, chờ quota và retry. |
| Số HTTP attempt tối đa | 3 | Ngăn retry vô hạn. |
| Kết quả cuối | ENRICHED / NOT_FOUND / DEGRADED / FAILED | Giữ bằng chứng và quyết định nghiệp vụ khi dữ liệu thiếu. |

Các số liệu trên **là cấu hình giả định để luyện tập**, không phải giới hạn tối ưu phổ quát. Production phải lấy từ hợp đồng API, SLA, phân bố độ trễ, lượng dữ liệu, số replica và đo tải. Một service có thể áp dụng quota theo token, IP, tenant, API key hoặc toàn tài khoản; tăng thêm pod không làm tổng quota tăng tương ứng.

### Tiêu chí nghiệm thu

1. Không gửi mọi dòng trong một danh sách lớn thành một triệu `Future` chưa được kiểm soát.
2. Giới hạn đồng thời và tốc độ được áp dụng cho **mọi lần thử**, gồm retry.
3. Khi gặp `429`/`503`, retry có giới hạn và không tạo bão yêu cầu.
4. `404`, `401` và `403` không bị retry máy móc như lỗi tạm thời.
5. Một bản ghi vẫn được giữ ID và trạng thái khi enrichment thất bại; không âm thầm biến nó thành kết quả “thành công”.
6. Có thể đối soát số bản ghi đọc vào, thành công, thiếu dữ liệu và suy giảm.
7. Có kế hoạch chống trùng sau restart, bảo vệ dữ liệu nhạy cảm và quan sát chất lượng đầu ra.

## 2. Phân biệt bốn loại giới hạn

Bốn giới hạn giải quyết các vấn đề khác nhau:

| Giới hạn | Đơn vị điển hình | Bảo vệ điều gì? | Nếu thiếu |
| --- | --- | --- | --- |
| **Concurrency limit** | Số request đang hoạt động | Số connection, luồng và lượng công việc đồng thời. | API hoặc pool cạn tài nguyên khi có burst. |
| **Rate limit** | Requests/giây hoặc tokens/phút | Ngân sách tốc độ của dịch vụ theo thời gian. | Vẫn có thể `429` dù concurrency rất thấp. |
| **Bounded queue / backpressure** | Số task chờ hoặc chưa thu kết quả | RAM, độ trễ xếp hàng, áp lực ngược tới nguồn. | Số task chờ tăng không giới hạn. |
| **Timeout / deadline** | Mili giây/giây | Thời gian tối đa dành cho I/O và một đơn vị xử lý. | Worker giữ tài nguyên quá lâu, trễ SLA. |

**Giới hạn concurrency không thay thế giới hạn rate.** Ví dụ, một connection xử lý 200 request/giây nếu mỗi request chỉ mất 5 ms; API có quota 20 request/giây vẫn sẽ từ chối.

**Giới hạn rate cũng không thay thế concurrency.** Nếu API chậm 10 giây, dù chỉ gửi 5 request/giây thì có thể tích tụ khoảng 50 request đang chờ, chưa kể hàng đợi và các tác vụ khác.

**Timeout không tự hủy mọi tác dụng phụ.** Caller hết thời gian chờ không chứng minh server chưa xử lý request. Nếu một bước làm giàu được thay bằng API có tác dụng ghi, cần thiết kế idempotency trước khi retry.

### Nguyên lý Little để ước lượng tải

Trong trạng thái ổn định, hệ thức xấp xỉ:

\[
L \approx \lambda \times W
\]

Trong đó `L` là số yêu cầu trung bình đang tồn tại, `λ` là throughput (yêu cầu/giây), và `W` là thời gian trung bình mỗi yêu cầu (giây).

Ví dụ API xử lý trung bình 0,2 giây/request và pipeline gửi 10 request/giây, số request đang chờ/đang thực thi trung bình khoảng **2**. Nếu độ trễ tăng lên 2 giây mà vẫn gửi 10 request/giây, con số trung bình có thể tăng tới **20**. Đây là ước lượng năng lực, **không** phải cam kết về p99, burst, mạng hoặc hiệu ứng hàng đợi.

Để chọn cấu hình, đo cả p50, p95, p99, phân bố độ trễ theo endpoint và ngưỡng quota của nhà cung cấp. Không nên ước lượng kích thước pool chỉ bằng CPU core nếu phần lớn thời gian là chờ I/O.

## 3. Kiến trúc tham chiếu cho pipeline làm giàu dữ liệu

```mermaid
flowchart LR
    S[(Nguồn: CSV / Kafka / DB)] --> R[Đọc có kiểm soát]
    R --> V[Validate + normalize]
    V --> B[Hàng đợi hữu hạn / Backpressure]
    B --> W[Worker pool]
    W --> Q[Rate gate + Bulkhead]
    Q --> A[(External enrichment API)]
    A --> H[Phân loại HTTP + retry/deadline]
    H --> J[Ghép kết quả theo recordId]
    J --> C[Đối soát + quality gate]
    C --> O[(Output / Staging)]
    H --> X[(Quarantine / DLQ khi cần)]
    M[Metrics + structured logs] -. quan sát .-> B
    M -. quan sát .-> Q
    M -. quan sát .-> H
```

Luồng xử lý nên chia thành các trách nhiệm tách biệt:

1. **Reader:** nhận dữ liệu theo chunk hoặc stream; không đẩy vô hạn vào worker queue.
2. **Validator/normalizer:** kiểm tra khóa, timestamp và kiểu dữ liệu trước khi gửi HTTP; tránh tiêu quota cho bản ghi chắc chắn không hợp lệ.
3. **Admission controller:** chỉ nhận tối đa một số task chưa có kết cục. Khi đầy, chờ hoặc trả tín hiệu áp lực ngược theo chính sách.
4. **Bulkhead:** giới hạn số đơn vị có thể sử dụng một phụ thuộc bên ngoài, tránh lỗi lan sang phần còn lại của pipeline.
5. **Rate limiter:** điều tiết tốc độ bắt đầu HTTP attempt, kể cả retry.
6. **Retry/deadline controller:** hiểu status code, `Retry-After`, backoff và ngân sách thời gian còn lại.
7. **Outcome/join:** gắn kết quả enrichment với `orderId` gốc, không phụ thuộc thứ tự HTTP trả về.
8. **Quality gate:** quyết định có thể xuất bản hay phải giữ dữ liệu staging/quarantine.
9. **Observability:** đo backlog, số request đang hoạt động, độ trễ, timeout và tỷ lệ degraded.

Nếu một đơn hàng cần nhiều lời gọi dịch vụ, hãy xác định quota và deadline **cho cả chuỗi** thay vì cho từng HTTP request độc lập rồi cộng dồn vô hạn.

## 4. Thiết kế hợp đồng API và phân loại lỗi

Bộ điều tiết tải chỉ có ích khi kết quả HTTP được hiểu đúng.

| Status / tín hiệu | Cách hiểu thông thường | Chính sách khởi đầu |
| --- | --- | --- |
| `200` | Tra cứu thành công. | Validate schema, gắn kết quả vào order. |
| `204` | Không có content. | Chỉ coi là hợp lệ nếu hợp đồng API cho phép; nếu bắt buộc có tier thì lỗi dữ liệu. |
| `400`/`422` | Input không hợp lệ theo hợp đồng. | Không retry y nguyên; sửa dữ liệu hoặc quarantine. |
| `401`/`403` | Sai credentials hoặc không có quyền. | Dừng/đánh dấu FAILED và cảnh báo cấu hình; không retry dồn dập. |
| `404` | Không tìm thấy tài nguyên. | NOT_FOUND; fallback, quarantine hoặc policy riêng, không mặc định là lỗi server. |
| `408`, `500`, `502`, `503`, `504` | Có thể tạm thời nhưng phải dựa theo hợp đồng. | Retry có giới hạn, nếu còn deadline. |
| `429` | Quota/rate limit bị vượt. | Tôn trọng `Retry-After`, giảm tốc chung; không chỉ thử lại ngay. |
| I/O timeout/network reset | Không có phản hồi đầy đủ. | Retry có giới hạn; với API ghi phải kiểm tra idempotency. |
| Schema `200` không đúng | Payload thành công HTTP nhưng sai contract. | FAILED/quality gate; không mặc định thành công. |

**Phân biệt fallback với skip.** Nếu API không trả tier, nghiệp vụ có thể cho phép gắn `UNKNOWN` rồi tổng hợp riêng, hoặc **không cho phép báo cáo đã chứng nhận** nếu tier là trường bắt buộc. Không được tự thay mọi lỗi bằng `VIP` hay một tier mặc định khiến số liệu đẹp nhưng sai.

### Retry-After và rate-limit headers

Header `Retry-After` có thể mang **số giây** hoặc **mốc ngày giờ HTTP**. Khi API trả `429` hoặc một số lỗi có đề nghị chờ, ứng dụng cần:

- Đọc header theo cú pháp được hỗ trợ, xử lý trường hợp thiếu/sai định dạng.
- Dùng thời gian chờ ít nhất bằng chỉ dẫn hợp lệ nếu chính sách của API yêu cầu.
- Áp dụng trần thời gian chờ và **deadline tổng**; khi thời gian chờ dài hơn ngân sách còn lại, dừng retry và trả trạng thái suy giảm.
- Dùng backoff có jitter để tránh các replica cùng thức dậy vào một thời điểm.
- Quan sát quota **chung** nếu nhiều worker dùng cùng API key/tenant.

Một số API có thông tin quota còn lại hoặc thời điểm reset; tên header và semantics thay đổi theo nhà cung cấp. Không tự coi mọi `X-RateLimit-*` có cùng đơn vị.

## 5. Chọn backpressure và giới hạn hàng đợi

Cách làm dễ gây sự cố:

```java
// Không nên khi orders rất lớn:
List<Future<EnrichedOrder>> futures = orders.stream()
        .map(order -> executor.submit(() -> enrich(order)))
        .toList();
```

Nếu có một triệu orders, danh sách một triệu future và hàng đợi executor có thể chiếm rất nhiều RAM. Thêm thread không làm việc này biến mất; chỉ thay đổi tốc độ tích tụ.

Các chính sách khi quá tải:

| Chính sách | Hành vi | Khi nên dùng |
| --- | --- | --- |
| **Block/Backpressure** | Reader chờ khi số outstanding đạt trần. | Batch cần giữ đủ bản ghi, nguồn có thể tạm dừng. |
| **Reject/Fail fast** | Không nhận thêm request, trả tín hiệu quá tải. | API online cần giới hạn độ trễ và trả lỗi nhanh. |
| **Queue bền vững** | Lưu work item có ID vào broker/job store để xử lý sau. | Muốn chống mất việc khi service restart, có retry/replay. |
| **Shed load** | Loại công việc ưu tiên thấp theo chính sách. | Dữ liệu phụ có thể bỏ hoặc lấy lại, không áp dụng tùy tiện cho giao dịch. |
| **Pause source** | Tạm ngừng poll/nhận dữ liệu. | Streaming/broker có cơ chế pause/resume và quản lý offset. |

Trong ví dụ Java phía dưới, giới hạn outstanding bao gồm **task đang chạy + task đã gửi nhưng chưa thu kết quả**. Caller sẽ thu một kết quả trước khi gửi thêm, tạo áp lực ngược ngay tại vòng đọc.

Cần xác định rõ trường hợp reader là Kafka consumer: nếu chờ quá lâu trong `poll` loop mà không duy trì yêu cầu heartbeat/poll theo cấu hình, consumer có thể bị phân nhóm lại (*rebalance*). Tốt hơn nên thiết kế pause/resume, hàng đợi hữu hạn và commit offset sau khi kết quả đã được ghi theo hợp đồng. Không dùng chờ vô hạn trong thread điều khiển consumer mà không xét ngữ nghĩa của broker.

## 6. Ví dụ Java 17 hoàn chỉnh: worker + bulkhead + rate + retry

Ví dụ dùng **dịch vụ giả lập** để có thể chạy mà không cần tài khoản API thật. Đầu vào là một danh sách đơn hàng, đầu ra giữ nguyên `orderId` và `amountCents` cùng kết quả enrichment. Dịch vụ giả mô phỏng `404`, `429`, `503` và thành công.

Các giới hạn được minh họa:

- `ThreadPoolExecutor` có **4 worker** và **hàng đợi 4 item**.
- `ExecutorCompletionService` nhận tối đa **8 công việc chưa được thu kết quả**.
- `Semaphore(2)` giới hạn **2 task ở vùng gọi API**, bao gồm thời gian đợi slot tốc độ.
- `StartRateGate` giữ khoảng cách tối thiểu giữa hai lượt **được phép bắt đầu HTTP attempt** là 200 ms (tương đương tối đa khoảng 5 lượt/giây sau giai đoạn khởi động; không có burst).
- Một đơn hàng có **deadline 3 giây tính từ khi gửi vào executor**.
- Mỗi lượt gọi API được cấp tối đa **400 ms** hoặc thời gian còn lại nếu ngắn hơn; retry tối đa **3 attempt**.
- `404` → `NOT_FOUND`; lỗi quota hoặc server sau khi hết retry/deadline → `DEGRADED`; lỗi không thể retry → `FAILED`.

```java
import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.ConcurrentHashMap;

public class ExternalEnrichmentLoadDemo {
    record Order(String orderId, String customerId, long amountCents) {}

    enum Status { ENRICHED, NOT_FOUND, DEGRADED, FAILED }

    record Outcome(
            Order order,
            String tier,
            Status status,
            int attempts,
            String reason) {}

    record Reply(int statusCode, String tier, Duration retryAfter) {}

    interface LookupClient {
        Reply lookup(String customerId, Duration requestTimeout)
                throws IOException, InterruptedException;
    }

    // Không gửi request thật; mô phỏng một dịch vụ có lỗi tạm thời.
    static final class FakeLookupClient implements LookupClient {
        private final Map<String, AtomicInteger> calls =
                new ConcurrentHashMap<>();

        @Override
        public Reply lookup(String customerId, Duration timeout)
                throws InterruptedException {

            int attempt = calls.computeIfAbsent(
                    customerId, ignored -> new AtomicInteger())
                    .incrementAndGet();

            TimeUnit.MILLISECONDS.sleep(30);

            if ("C-404".equals(customerId)) {
                return new Reply(404, null, Duration.ZERO);
            }
            if ("C-429".equals(customerId) && attempt == 1) {
                return new Reply(
                        429, null, Duration.ofMillis(250));
            }
            if ("C-503".equals(customerId) && attempt <= 2) {
                return new Reply(503, null, Duration.ZERO);
            }

            String tier = customerId.endsWith("1")
                    ? "VIP" : "REGULAR";
            return new Reply(200, tier, Duration.ZERO);
        }
    }

    // Điều tiết thời điểm được phép bắt đầu mỗi HTTP attempt.
    static final class StartRateGate {
        private final long spacingNanos;
        private long nextSlotNanos;
        private boolean initialized;

        StartRateGate(int startsPerSecond) {
            if (startsPerSecond <= 0) {
                throw new IllegalArgumentException("rate must be positive");
            }
            spacingNanos =
                    TimeUnit.SECONDS.toNanos(1) / startsPerSecond;
        }

        private synchronized long reserveSlot() {
            long now = System.nanoTime();
            // nanoTime có mốc tùy ý, thậm chí là số âm:
            // không dùng 0 như một thời điểm khởi đầu mặc định.
            long slot = !initialized
                    || nextSlotNanos - now <= 0
                    ? now : nextSlotNanos;
            nextSlotNanos = slot + spacingNanos;
            initialized = true;
            return slot;
        }

        void awaitSlot(long deadlineNanos)
                throws InterruptedException, TimeoutException {

            long slot = reserveSlot();
            long waitNanos = slot - System.nanoTime();
            if (waitNanos <= 0) {
                return;
            }

            long budgetNanos = deadlineNanos - System.nanoTime();
            if (budgetNanos <= 0 || waitNanos > budgetNanos) {
                throw new TimeoutException("No time for rate slot");
            }
            TimeUnit.NANOSECONDS.sleep(waitNanos);
        }
    }

    static Outcome enrich(
            Order order,
            long deadlineNanos,
            LookupClient client,
            StartRateGate gate,
            Semaphore remoteSlots)
            throws InterruptedException {

        int attempts = 0;
        for (int retryIndex = 0; retryIndex < 3; retryIndex++) {
            long left = deadlineNanos - System.nanoTime();
            if (left <= 0) {
                break;
            }

            if (!remoteSlots.tryAcquire(
                    left, TimeUnit.NANOSECONDS)) {
                break;
            }

            Reply reply;
            try {
                gate.awaitSlot(deadlineNanos);

                long requestBudget =
                        deadlineNanos - System.nanoTime();
                if (requestBudget <= 0) {
                    break;
                }

                Duration timeout = Duration.ofNanos(Math.min(
                        requestBudget,
                        TimeUnit.MILLISECONDS.toNanos(400)));

                attempts++;
                try {
                    reply = client.lookup(
                            order.customerId(), timeout);
                } catch (IOException io) {
                    // Chuyển lỗi I/O tạm thời sang nhánh retry.
                    reply = new Reply(503, null, Duration.ZERO);
                }
            } catch (TimeoutException timeout) {
                break;
            } finally {
                remoteSlots.release();
            }

            if (reply.statusCode() == 200) {
                if (reply.tier() == null || reply.tier().isBlank()) {
                    return new Outcome(
                            order, null, Status.FAILED,
                            attempts, "INVALID_RESPONSE_SCHEMA");
                }
                return new Outcome(
                        order, reply.tier(), Status.ENRICHED,
                        attempts, "OK");
            }

            if (reply.statusCode() == 404) {
                return new Outcome(
                        order, null, Status.NOT_FOUND,
                        attempts, "CUSTOMER_NOT_FOUND");
            }

            boolean retryable = reply.statusCode() == 429
                    || (reply.statusCode() >= 500
                        && reply.statusCode() < 600);

            if (!retryable) {
                return new Outcome(
                        order, null, Status.FAILED,
                        attempts, "HTTP_" + reply.statusCode());
            }

            if (retryIndex == 2) {
                break;
            }

            // Backoff + jitter; tôn trọng thời gian chờ server nếu dài hơn.
            long baseMillis = Math.min(
                    800L, 100L << retryIndex);
            long jitterMillis =
                    ThreadLocalRandom.current().nextLong(0, 81);
            long serverMillis = reply.retryAfter() == null
                    ? 0
                    : Math.max(0, reply.retryAfter().toMillis());
            long delayMillis = Math.max(
                    baseMillis + jitterMillis, serverMillis);

            long delayNanos =
                    TimeUnit.MILLISECONDS.toNanos(delayMillis);
            long remaining =
                    deadlineNanos - System.nanoTime();
            if (remaining <= delayNanos) {
                break;
            }
            TimeUnit.NANOSECONDS.sleep(delayNanos);
        }

        return new Outcome(
                order, null, Status.DEGRADED,
                attempts, "DEADLINE_OR_RETRY_EXHAUSTED");
    }

    static void closeExecutor(ThreadPoolExecutor executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(4, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(1, TimeUnit.SECONDS)) {
                    System.err.println("Executor has unfinished tasks");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Order> input = List.of(
                new Order("O-1", "C-1", 12000),
                new Order("O-2", "C-2", 9000),
                new Order("O-3", "C-429", 3000),
                new Order("O-4", "C-3", 4500),
                new Order("O-5", "C-503", 6000),
                new Order("O-6", "C-404", 2500),
                new Order("O-7", "C-4", 1800),
                new Order("O-8", "C-5", 3200),
                new Order("O-9", "C-1", 700)
        );

        int workers = 4;
        int maxOutstanding = 8;

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(maxOutstanding - workers),
                new ThreadPoolExecutor.AbortPolicy());

        ExecutorCompletionService<Outcome> completed =
                new ExecutorCompletionService<>(executor);

        LookupClient client = new FakeLookupClient();
        StartRateGate rateGate = new StartRateGate(5);
        Semaphore remoteSlots = new Semaphore(2, true);

        List<Outcome> results = new ArrayList<>();
        int outstanding = 0;

        try {
            for (Order order : input) {
                // Không nhận quá maxOutstanding Future chưa thu kết quả.
                if (outstanding == maxOutstanding) {
                    Future<Outcome> finished = completed.take();
                    results.add(finished.get());
                    outstanding--;
                }

                // Tính từ lúc submit, bao gồm thời gian nằm trong queue.
                long deadline = System.nanoTime()
                        + TimeUnit.SECONDS.toNanos(3);

                completed.submit(() ->
                        enrich(order, deadline, client,
                                rateGate, remoteSlots));
                outstanding++;
            }

            while (outstanding > 0) {
                results.add(completed.take().get());
                outstanding--;
            }
        } finally {
            closeExecutor(executor);
        }

        // Thu theo thứ tự hoàn thành; xuất theo ID nếu cần thứ tự xác định.
        results.sort(Comparator.comparing(
                result -> result.order().orderId()));

        Map<Status, Integer> counts =
                new EnumMap<>(Status.class);

        long totalInputCents = 0;
        long totalOutputCents = 0;

        for (Order order : input) {
            totalInputCents =
                    Math.addExact(totalInputCents, order.amountCents());
        }
        for (Outcome result : results) {
            counts.merge(result.status(), 1, Integer::sum);
            totalOutputCents = Math.addExact(
                    totalOutputCents,
                    result.order().amountCents());

            System.out.printf(
                    "%s -> %s tier=%s attempts=%d reason=%s%n",
                    result.order().orderId(),
                    result.status(),
                    result.tier(),
                    result.attempts(),
                    result.reason());
        }

        System.out.println("Counts: " + counts);
        System.out.println("Input records: " + input.size()
                + ", output records: " + results.size());
        System.out.println("Amount reconciled: "
                + (totalInputCents == totalOutputCents));
    }
}
```

### Đọc thiết kế của chương trình

**Không tạo một triệu `Future`:** vòng đọc dừng thu một kết quả khi số outstanding chạm 8. Executor cũng có hàng đợi hữu hạn. Với cấu hình mẫu, tổng đang chạy/chờ không vượt 8 work item chưa được thu kết quả trong vòng lặp này.

**Giới hạn worker khác giới hạn dịch vụ:** 4 thread của executor có thể đồng thời chuẩn bị và xử lý kết quả; `Semaphore(2)` chỉ cho tối đa 2 tác vụ vào vùng chờ rate/call API. Khi permit được nhả, tác vụ kế tiếp được thử.

**Giới hạn tốc độ áp dụng cho retry:** mọi lần gọi `lookup` đều đi qua `rateGate.awaitSlot`. Tạo retry trong một luồng khác mà đi tắt rate gate sẽ phá quota.

**Deadline bao gồm queue:** thời hạn được tính **trước `submit`**, không phải chỉ bắt đầu đếm khi worker nhận task. Bản ghi chờ quá lâu có thể trả `DEGRADED` mà không gửi HTTP.

**Thu kết quả không có thứ tự:** `ExecutorCompletionService` trả item theo thứ tự hoàn thành. Khi cần ghép với bản gốc, `Outcome` giữ nguyên `Order`, tuyệt đối không dùng vị trí trong danh sách kết quả để ghép với `input.get(i)`.

**Fake client không phải HTTP client production:** ví dụ giả lập `sleep(30 ms)` và một số mã lỗi, chưa thực thi timeout I/O được truyền vào. Bộ HTTP client thật phải hỗ trợ timeout của mỗi request và đóng tài nguyên đúng cách. Một API hoặc thư viện không phản hồi interrupt vẫn có thể khiến worker chưa thoát sau khi caller đã hết deadline.

**Rate gate chỉ là limiter cục bộ và khá bảo thủ:** `Semaphore` được giữ trong lúc chờ slot tốc độ, nên concurrency thực tế có thể thấp hơn 2 request đang chạy. Cơ chế này cấp các **slot thời gian cách đều**; lịch CPU có thể khiến request thực tế bắt đầu muộn và gần nhau hơn các slot đã cấp. Vì vậy không được xem đây là bằng chứng tuân thủ tuyệt đối một quota cửa sổ trượt trên mọi điều kiện, cũng không phải quota chia sẻ giữa nhiều JVM. Khi slot đã được đặt chỗ nhưng deadline/hủy xảy ra, slot có thể bị bỏ phí; đây là đánh đổi của ví dụ. Production cần kiểm chứng semantics limiter phù hợp hợp đồng API.

**Kết quả `DEGRADED` không đồng nghĩa đã hoàn thành enrichment:** bản ghi được giữ để đối soát, không tự gán tier không có bằng chứng. Muốn tổng hợp doanh thu theo tier, phải xác định chính sách cho `NOT_FOUND`/`DEGRADED`/`FAILED` trước khi công bố bảng tin cậy.

## 7. Kết nối HTTP thật: timeout, xác thực và phản hồi

Trong ứng dụng thực, thay `FakeLookupClient` bằng adapter `HttpClient`. Java 17 có `java.net.http.HttpClient`, hỗ trợ connect timeout và request timeout. Mã sau là **đoạn adapter minh họa**, dùng cùng interface `LookupClient` và record `Reply` của mục 6:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final class RealLookupClient
        implements ExternalEnrichmentLoadDemo.LookupClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    @Override
    public ExternalEnrichmentLoadDemo.Reply lookup(
            String customerId, Duration timeout)
            throws IOException, InterruptedException {

        // Chỉ cho phép ID thuộc dạng đường dẫn đã thống nhất.
        if (!customerId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid customerId");
        }

        URI uri = URI.create(
                "https://api.example.test/v1/customers/"
                        + customerId + "/tier");

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(timeout)
                .header("Accept", "text/plain")
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        // Demo chỉ hỗ trợ Retry-After dạng số giây.
        long seconds = 0;
        String retryAfter = response.headers()
                .firstValue("Retry-After").orElse("");
        if (retryAfter.matches("[0-9]{1,5}")) {
            seconds = Math.min(Long.parseLong(retryAfter), 300L);
        }

        String tier = response.statusCode() == 200
                ? response.body() : null;

        return new ExternalEnrichmentLoadDemo.Reply(
                response.statusCode(),
                tier,
                Duration.ofSeconds(seconds));
    }
}
```

Lưu ý khi tích hợp:

- Địa chỉ `api.example.test` là ví dụ, không phải endpoint cần gọi thật. Gắn URL từ cấu hình được phê duyệt và giới hạn host/đường dẫn để tránh SSRF nếu input có thể ảnh hưởng URL.
- Ví dụ giả định response `200` là chuỗi tier trong `text/plain`. Nếu dịch vụ thực trả JSON, phải parse JSON theo schema và kiểm tra kích thước/nội dung, không lấy tùy ý response body làm tier.
- Ví dụ chỉ hỗ trợ `Retry-After` dạng số giây; định dạng ngày giờ HTTP cần parser chuẩn theo hợp đồng. Giá trị thiếu/sai không có nghĩa server cho retry ngay không giới hạn.
- `HttpRequest.timeout` giới hạn thời gian request của client; thời gian kết nối có thể chịu `connectTimeout` riêng. Cần phối hợp với deadline tổng, số connection, DNS/proxy và hành vi thư viện.
- Nếu API cần bearer token hoặc mTLS, lấy secret từ nơi quản lý đáng tin cậy, không hardcode hay log token. Kết nối phải xác thực chứng chỉ và hostname.
- Adapter mẫu ném `IllegalArgumentException` cho ID không hợp lệ. Trong pipeline thật cần **validate trước** hoặc phân loại ngoại lệ đó thành lỗi dữ liệu, tránh đẩy lên `Future.get()` rồi làm hỏng luồng thu kết quả mà không có báo cáo.
- Bảo vệ response body và giới hạn kích thước payload. Với enrichment chỉ cần một trường, không nên đọc và lưu cả một profile chứa thông tin nhạy cảm.

### Thực tế không chỉ có status code

Ngoài mã phản hồi, cần xác minh `Content-Type`, schema, mã nghiệp vụ bên trong payload, thời gian phản hồi, cache headers, ID tương quan và khả năng phân trang nếu API áp dụng. `200` với tier rỗng hoặc schema lạ phải được xử lý theo hợp đồng, không ghi vào bảng phân tích như một giá trị hợp lệ.

## 8. Retry có trách nhiệm: tránh bão yêu cầu và hết deadline

Một chiến lược phổ biến là **exponential backoff + jitter + deadline**. Với `retryIndex` bắt đầu từ 0:

\[
\text{backoff} = \min(\text{maxDelay},\ \text{baseDelay}\times 2^{\text{retryIndex}})
\]

Sau đó thêm jitter để các client không thức dậy cùng lúc. Nếu server trả `Retry-After` hợp lệ, thời gian chờ phải tương thích với chỉ dẫn đó.

```mermaid
flowchart TD
    A[Bắt đầu một attempt] --> B{Còn deadline và quota?}
    B -->|Không| G[DEGRADED / HOLD]
    B -->|Có| C[Gọi API với timeout]
    C --> D{Phản hồi}
    D -->|200 + schema hợp lệ| OK[ENRICHED]
    D -->|404| NF[NOT_FOUND]
    D -->|401/403 hoặc schema lỗi| FAIL[FAILED]
    D -->|429 / 5xx / transient I/O| E{Còn số lần thử và deadline?}
    E -->|Có| W[Backoff + jitter / Retry-After]
    W --> B
    E -->|Không| G
```

Các nguyên tắc không được bỏ qua:

1. **Rate limit cho từng attempt**, không chỉ request ban đầu.
2. **Không retry dữ liệu sai cố định** như customerId không hợp lệ hoặc JSON sai schema.
3. **Không retry vô hạn** khi hệ thống phụ thuộc đang lỗi; retry storm có thể làm sự cố nặng hơn.
4. **Giới hạn ngân sách tổng**, kể cả queue, gọi, timeout và backoff; mỗi attempt không được cấp nguyên một deadline mới vô hạn.
5. **Jitter giúp giảm đồng bộ**, không thay quota toàn cục.
6. Với `429` lan rộng, nên có cơ chế **adaptive rate** hoặc circuit breaker theo tín hiệu từ dịch vụ; chỉ retry từng item có thể vẫn quá tải.
7. Nếu service thực hiện thay đổi trạng thái, timeout không chứng minh yêu cầu trước đó thất bại. Phải dùng idempotency key hoặc kiểm tra kết quả trước khi thử lại.

**Điểm đánh đổi của mã mẫu:** trong lúc backoff, worker đang ngủ và không xử lý item khác; nếu tỷ lệ retry lớn, throughput giảm và số task chờ tăng. Với hệ thống lớn, có thể dùng scheduler bất đồng bộ hoặc hàng đợi retry có `nextAttemptAt`, nhưng vẫn cần bounded capacity và deadline. Đổi sang `CompletableFuture` không tự tạo backpressure, không tự hủy I/O khi timeout và không tự áp dụng rate limit.

## 9. Caching, batching và giảm số lời gọi trước khi tăng quota

Giới hạn tải không chỉ là chặn request; nên **loại bỏ request không cần thiết** khi hợp đồng cho phép.

### Deduplicate lookup theo khóa

Một ngày có 500.000 order nhưng chỉ 30.000 `customerId` khác nhau. Nếu tier không thay đổi trong phạm vi một snapshot, thay vì gọi một API cho mỗi order có thể:

1. Lấy danh sách customerId duy nhất.
2. Lookup mỗi customerId theo một phiên bản/snapshot phù hợp.
3. Tạo `Map<CustomerKey, LookupOutcome>`.
4. Join kết quả lại từng order theo khóa và giữ số liệu đối soát.

```java
// Minh họa bước thu khóa; có thể không phù hợp khi stream vô hạn.
List<String> customerIds = orders.stream()
        .map(Order::customerId)
        .filter(id -> id != null && !id.isBlank())
        .distinct()
        .toList();
```

Nếu gọi API theo batch nhiều khóa, số lượt mạng có thể giảm thêm; phải kiểm tra endpoint có hỗ trợ batch lookup, giới hạn số ID/byte/request và semantics xử lý một phần thất bại.

### Cache có điều kiện

| Cơ chế | Lợi ích | Rủi ro |
| --- | --- | --- |
| Per-run cache | Giảm lookup lặp trong một batch. | Mất cache sau restart; cần kiểm tra dữ liệu có đồng nhất trong run. |
| TTL cache | Giảm tải cho dữ liệu tương đối ổn định. | Tier có thể đổi; stale value làm sai join/aggregate. |
| Versioned cache | Gắn tier với phiên bản dữ liệu hoặc hiệu lực thời gian. | Phức tạp hơn, nhưng hữu ích cho báo cáo quá khứ. |
| Negative cache | Giảm lặp request `404`. | Khách hàng mới có thể xuất hiện; TTL phải ngắn/theo hợp đồng. |
| Single-flight | Nhiều request đồng thời cùng key dùng chung một lookup đang chạy. | Cần quản lý kết quả lỗi, timeout và hủy độc lập của caller. |

**Không dùng cache toàn cục không giới hạn** trong một worker streaming dài hạn: cardinality khách hàng có thể tăng mãi. Tách bộ nhớ dành cho cache khỏi state xử lý chính, đo hit ratio, evictions, kích thước entry và tuổi dữ liệu.

### Dữ liệu thay đổi theo thời gian

Nếu `tier` có thể đổi trong ngày và báo cáo cần tier tại thời điểm đơn hàng, cache theo mỗi `customerId` với giá trị hiện tại **sẽ sai**. Cần khóa cache theo `customerId + effectiveAt/version`, lookup lịch sử hoặc dùng snapshot dimension phù hợp. Tối ưu request không được làm thay đổi semantics của temporal join.

## 10. Chính sách đầu ra: một lỗi enrichment không được biến thành mất dữ liệu âm thầm

Phần quan trọng của bài tập là **kết quả được dùng vào đâu sau khi nhận response**. Một số lựa chọn:

| Outcome | Ý nghĩa | Xử lý đề xuất tùy hợp đồng |
| --- | --- | --- |
| `ENRICHED` | Có tier hợp lệ. | Đưa vào tập kết quả được phép tính doanh thu theo tier. |
| `NOT_FOUND` | Không có khách hàng ở dịch vụ tra cứu. | Cách ly, ghi nhóm UNKNOWN có nhãn rõ hoặc tra cứu nguồn khác; theo hợp đồng. |
| `DEGRADED` | Không thể hoàn thành lookup trong ngân sách. | Đánh dấu cần enrichment sau, không coi `tier` trống là hợp lệ. |
| `FAILED` | Lỗi không cho retry như auth/schema hoặc input sai. | Chặn publication phù hợp, cảnh báo cấu hình hoặc đưa dữ liệu lỗi vào quarantine. |

Một yêu cầu ví dụ: **báo cáo theo tier chỉ được publish khi tối thiểu 99,5% số đơn hàng hợp lệ được enrich và không có lỗi auth/schema**. Với phần còn lại, hệ thống có thể xuất bảng riêng `needs_enrichment`, nhưng không được trộn những đơn đó vào một tier đã đoán.

```text
input_orders              = 100000
validation_rejected       =    100
eligible_for_enrichment   =  99900
enriched                  =  99450
not_found                 =    250
degraded                  =    200
failed                    =      0

enriched_rate = 99450 / 99900 = khoảng 99,55%
```

Các số là minh họa. Tỷ lệ đạt ngưỡng giả định **không** tự bảo đảm mọi phép join/aggregate đều đúng; cần kiểm tra tổng tiền, khóa trùng, phương pháp tính phần trăm và chất lượng đầu ra.

### Đối soát số bản ghi và giá trị tiền

Các bất biến thường dùng:

```text
input_count = validation_rejected + eligible_count

eligible_count =
    enriched_count + not_found_count + degraded_count + failed_count

input_amount =
    rejected_amount + enriched_amount +
    not_found_amount + degraded_amount + failed_amount
```

Các đẳng thức chỉ đúng khi mỗi bản ghi **được phân loại đúng một lần**, không bị duplicate do replay, và các phép tổng dùng cùng quy tắc amount. Với dữ liệu tiền, nên dùng số nguyên đơn vị nhỏ nhất hoặc `BigDecimal` và kiểm tra overflow/rounding.

**Lưu ý:** Mã Java minh họa ở mục 6 đối soát số record và tổng amount bằng cách **giữ cả order thất bại**; nó chưa thực hiện quality gate xuất bản theo tier. Nếu chỉ aggregate các outcome ENRICHED, tổng doanh thu theo tier sẽ **nhỏ hơn** tổng input; chênh lệch phải được ghi nhận theo chính sách chứ không được che bằng cách lọc mất dòng.

## 11. Batch, streaming và phân tán: giới hạn tổng tải

### Batch có thể chờ, nhưng không nên chờ vô hạn

Trong ETL theo lô, khi API chậm, reader có thể giảm tốc và kéo dài thời gian hoàn thành; cần tính deadline của cả batch và trạng thái checkpoint. Nếu không thể đạt SLA, chính sách có thể tạm dừng job, giữ staging và chạy bù sau.

Không nên gửi lại toàn bộ batch khi chỉ một phần enrichment thất bại. Lưu tiến độ theo `orderId`, trạng thái lookup, input version, attempt count và kết quả đã ghi; retry chỉ phần cần làm lại khi có điều kiện. Nếu bài toán join với bảng dimension ổn định, cân nhắc **tải snapshot dimension trước** rồi join cục bộ, giảm phụ thuộc API trong vòng lặp.

### Streaming cần backpressure theo nhịp nguồn

Luồng Kafka có thể nhận 20.000 sự kiện/giây, trong khi API ngoài chỉ cho 50 request/giây. Đây là một **khác biệt năng lực lớn**, không thể giải quyết bền vững chỉ bằng queue/RAM:

- Loại bỏ truy vấn lặp bằng cache/snapshot hoặc batch lookup.
- Giới hạn poll/consumer và quản lý backlog broker theo chính sách.
- Ưu tiên những sự kiện quan trọng, tách nhánh cần làm giàu và nhánh không cần.
- Nếu enrichment không cần tức thì, dùng job bất đồng bộ với bảng `pending_enrichment` và phát bản cập nhật sau.
- Đo event-time lag, throughput và thời gian hoàn tất cửa sổ; dữ liệu đến muộn có thể khiến state/window cập nhật sau.
- Khi có **watermark** và cửa sổ event time, cần xác định kết quả enrichment trả muộn có được cập nhật cửa sổ đã phát hay chuyển sang luồng hiệu chỉnh; timeout của HTTP không tự quyết định watermark.
- Có chính sách khi backlog không thể bắt kịp: tăng năng lực API qua thỏa thuận, thay thiết kế, giảm phạm vi enrichment hoặc chấp nhận trễ được công bố.

Backpressure ngăn JVM hết RAM nhưng **không tự tăng năng lực của API phụ thuộc**. Khi tốc độ nguồn lớn hơn throughput bền vững quá lâu, backlog phải tích tụ ở đâu đó hoặc dữ liệu sẽ phải bị từ chối/điều tiết theo chính sách.

### Nhiều replica và quota toàn cục

Giả sử quota chung của API là 100 request/giây. Nếu triển khai 10 worker pod, mỗi pod đặt limiter 100 request/giây, tổng lý thuyết có thể tới **1.000 request/giây**. Limiter cục bộ không giải quyết quota toàn cục.

Một số hướng kiến trúc:

- Chia ngân sách cho replica theo số lượng, kèm biên an toàn khi scale.
- Dùng rate-limit service/bucket phân tán với cập nhật atomic hoặc cơ chế quota tập trung phù hợp.
- Phân phối request qua một gateway có cơ chế điều tiết chung.
- Dùng quota theo tenant/API key, tách các nhóm ưu tiên và fairness.
- Phối hợp với provider khi cần nâng quota hoặc có endpoint batch.

Rate limiter phân tán phải xét network partition, clock skew, thời gian lease và lỗi của chính limiter. Nếu không thể lấy quyền gọi, chọn **fail closed / chờ / degrade** theo hợp đồng; không tự bỏ qua quota.

## 12. Bảo vệ dịch vụ ngoài bằng circuit breaker và bulkhead

`Semaphore` trong ví dụ là **bulkhead**: giới hạn số yêu cầu có thể cùng sử dụng tài nguyên phụ thuộc. **Circuit breaker** giải quyết vấn đề khác: khi dịch vụ liên tục lỗi, tạm thời không gửi thêm request để cho phụ thuộc phục hồi và bảo vệ tài nguyên của mình.

Ba trạng thái khái niệm:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Tỷ lệ lỗi vượt ngưỡng
    OPEN --> HALF_OPEN: Hết khoảng nghỉ
    HALF_OPEN --> CLOSED: Thử nghiệm thành công
    HALF_OPEN --> OPEN: Thử nghiệm thất bại
```

- **CLOSED:** cho phép request bình thường; đo lỗi theo cửa sổ.
- **OPEN:** từ chối sớm hoặc dùng fallback; không tạo thêm đợt request vô ích.
- **HALF_OPEN:** cho phép số lượng thử nghiệm có giới hạn; dựa vào kết quả để quyết định mở lại.

Circuit breaker cần định nghĩa lỗi nào được tính (`5xx`, timeout, `429` có thể là quota hơn là outage; `404` thường không phải service failure), ngưỡng, kích thước mẫu và thời gian mở. Nếu kích thước mẫu quá nhỏ, circuit dễ rung khi vài request lỗi; nếu quá lớn, phản ứng chậm.

**Không mở circuit chỉ vì một bản ghi có dữ liệu sai.** Bulkhead giới hạn đồng thời, rate limiter giới hạn tốc độ, circuit breaker ngừng tạo tải khi phụ thuộc gặp sự cố; ba cơ chế bổ sung cho nhau. Nếu muốn dùng thư viện như Resilience4j, cần cấu hình chúng cùng nhau để **retry vẫn đi qua quota** và không làm tăng tải vô ý.

## 13. Quan sát: biết khi nào hệ thống đang điều tiết

Chỉ đếm HTTP `200` chưa đủ. Dashboard vận hành nên tách tải nguồn, tải phụ thuộc và kết quả cuối.

| Nhóm | Metric gợi ý | Ý nghĩa |
| --- | --- | --- |
| Ingress | `input_rows_total`, `input_rate` | Lượng dữ liệu đến theo nguồn/partition. |
| Queue | `outstanding_tasks`, `queue_depth`, `queue_wait_seconds` | Bản ghi chờ và độ trễ trước worker. |
| Concurrency | `remote_inflight`, `remote_slots_wait_seconds` | Áp lực lên bulkhead. |
| Rate | `http_attempts_total`, `rate_wait_seconds` | Tốc độ thực tế, thời gian chờ slot quota. |
| HTTP | `http_responses_total{status}`, `http_duration_seconds` | Phản hồi 200/404/429/5xx và phân vị latency. |
| Retry | `retry_attempts_total`, `retry_delay_seconds` | Bão retry và thời gian chờ. |
| Quality | `enrichment_outcomes_total{status}` | ENRICHED/NOT_FOUND/DEGRADED/FAILED. |
| Deadline | `record_deadline_exceeded_total` | Vi phạm ngân sách từ lúc nhận item. |
| End-to-end | `enrichment_pipeline_lag_seconds`, `publish_delay_seconds` | SLA nghiệp vụ, không chỉ thời gian HTTP. |
| Correctness | `record_count_mismatch_total`, `amount_mismatch_total` | Đối soát kết quả sau xử lý. |

Tên metric minh họa, không phải schema bắt buộc. Các nhãn metric nên có cardinality thấp như `service`, `endpoint`, `status`, `environment`; tránh gắn `customerId`, `orderId` hoặc `requestId` trực tiếp vào nhãn time series vì vừa tốn tài nguyên vừa có rủi ro riêng tư.

### Log có cấu trúc

```json
{
  "event": "enrichment_finished",
  "pipeline": "order-enrichment",
  "runId": "batch-2026-11-29",
  "recordId": "O-103",
  "dependency": "customer-tier",
  "status": "DEGRADED",
  "attempts": 3,
  "reason": "DEADLINE_OR_RETRY_EXHAUSTED",
  "queueWaitMs": 180,
  "elapsedMs": 2800
}
```

Ví dụ số liệu dùng để mô tả format log. ID đơn hàng có thể vẫn nhạy cảm, nên áp dụng phân quyền, retention và mask theo chính sách. Không log bearer token, cookie, email, payload PII, response body nhạy cảm hoặc khóa bí mật.

### Tín hiệu cảnh báo hữu ích

- `429` tăng nhanh → giảm rate, xem quota chung/`Retry-After` và tác dụng của retry.
- `remote_inflight` luôn ở trần và `queue_depth` tăng → phụ thuộc đang là nút thắt hoặc limit quá chặt so với SLA.
- `p99 HTTP duration` tăng → xem timeout, network, API degradation.
- `DEGRADED` vượt quality threshold → chặn publication hoặc chuyển sang bản báo cáo chưa chứng nhận.
- `input_rate` liên tục lớn hơn tốc độ enrich bền vững → backlog sẽ tăng; cần thay đổi năng lực hoặc thiết kế.
- Retry storm sau một sự cố → xem jitter, circuit breaker và retry budget.

## 14. Kiểm thử giới hạn tải và tính đúng

Một bài thực hành chỉ được coi là đạt khi có **bằng chứng** về giới hạn tải, không chỉ có vài log `429`.

### Bộ kịch bản tối thiểu

| Test | Dữ liệu/cấu hình | Khẳng định cần có |
| --- | --- | --- |
| Thành công bình thường | 10 ID hợp lệ, fake API phản hồi `200`. | Đủ 10 kết quả ENRICHED, không mất `orderId`. |
| Concurrency | Fake API cố tình giữ request trong một khoảng thời gian. | Max số request đồng thời không vượt ngưỡng bulkhead. |
| Rate | Ghi timestamp bắt đầu từng HTTP attempt. | Mọi attempt (gồm retry) tuân thủ limiter đã định nghĩa. |
| Bounded outstanding | Nguồn đưa 10.000 item, API rất chậm. | Số work item chưa thu kết quả không vượt giới hạn, RAM không tăng vô hạn. |
| HTTP `429` | Lần đầu 429, có `Retry-After`, lần sau 200. | Có chờ phù hợp và cuối cùng ENRICHED nếu còn deadline. |
| HTTP `503` | Lỗi tạm thời rồi hồi phục. | Retry có backoff, tối đa số attempt được phép. |
| HTTP `404` | ID không tồn tại. | NOT_FOUND, không retry vô ích. |
| HTTP `401`/`403` | Credentials sai hoặc mất quyền. | FAILED/alert, không retry như lỗi quota. |
| I/O timeout | Adapter không trả lời trong request timeout. | Không vượt deadline nghiệp vụ đã cấu hình; có trạng thái rõ ràng. |
| Deadline lúc đang queue | Item chờ gần hết deadline trước khi được worker nhận. | Không mở thêm attempt khi đã hết ngân sách. |
| Replay sau restart | Cùng `orderId` được gửi lại. | Không ghi trùng output nếu hợp đồng cần idempotency. |
| Cache staleness | Tier khách hàng thay đổi theo phiên bản. | Dùng đúng snapshot/effective time, không join bằng cache cũ. |
| Đối soát | Trộn ENRICHED, NOT_FOUND, DEGRADED, FAILED. | Tổng số bản ghi và amount được phân loại đúng một lần. |

### Fake service đo số lời gọi đồng thời

Ví dụ kiểm thử một interface `LookupClient` có thể thêm bộ đếm `inFlight` ở adapter giả:

```java
AtomicInteger inFlight = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Reply lookup(String id, Duration timeout)
        throws InterruptedException {

    int active = inFlight.incrementAndGet();
    peak.accumulateAndGet(active, Math::max);
    try {
        TimeUnit.MILLISECONDS.sleep(100);
        return new Reply(200, "VIP", Duration.ZERO);
    } finally {
        inFlight.decrementAndGet();
    }
}
```

Đoạn mã chỉ minh họa thân method của một fake client có sẵn các field, import và record `Reply` như mục 6. Đưa 50–100 item vào pipeline, sau đó kiểm tra `peak.get() <= 2`. Không dùng một lần chạy làm chứng minh hiệu năng trên mọi máy; test này xác minh **bất biến an toàn** trong điều kiện thử. Với test rate, dùng timestamp của mỗi attempt và đồng hồ/scheduler có thể kiểm soát để giảm flaky test do `sleep()`.

### Kiểm thử theo hai tầng

- **Unit tests:** status classification, retry decision, deadline, rate-slot reservation, chính sách fallback, đối soát count/sum. Với lịch và timeout, tiêm clock/scheduler giả khi thích hợp.
- **Integration/load tests:** HTTP client thật tới mock server kiểm soát `429`/`Retry-After`, kết nối bị đóng, latency, TLS, nhiều replica và ghi output/chốt checkpoint. Kiểm tra throughput, p95/p99, backlog, tỷ lệ degraded và recovery.

Một `Clock.fixed` chỉ điều khiển code đọc đồng hồ được tiêm vào; nó **không làm `Thread.sleep`, `HttpClient` timeout hay `System.nanoTime()` tự tiến nhanh**. Nếu cần unit test thời gian chính xác, trừu tượng hóa nguồn thời gian đơn điệu và scheduler, thay vì phụ thuộc vào thực tế đồng hồ chạy.

## 15. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `parallelStream()` để “gọi API nhanh hơn”. | Số lời gọi khó kiểm soát, dùng chung pool với tác vụ khác, dễ vượt quota. | Dùng executor/queue/rate/bulkhead riêng cho dependency. |
| Chỉ giới hạn số thread. | Request quá nhanh vẫn vượt quota theo giây. | Rate limit riêng, áp dụng cho retry. |
| Chỉ giới hạn rate. | Với latency tăng, số I/O đồng thời tích tụ. | Bulkhead và deadline. |
| Tạo `Future` cho toàn bộ file. | Hàng đợi, RAM và độ trễ tăng vô hạn. | Bounded outstanding và backpressure. |
| Retry `429` ngay lập tức. | Tạo retry storm, tăng số lần bị từ chối. | `Retry-After`, backoff + jitter, quota chung. |
| Retry `401`/`403` hoặc lỗi schema. | Tốn quota, che lỗi cấu hình/hợp đồng. | Phân loại lỗi không thể retry. |
| Cấp timeout mới cho mỗi lần retry mà không có deadline tổng. | Một item có thể treo quá SLA. | Dùng thời hạn từ lúc nhận item, tính cả queue/backoff. |
| Caller timeout rồi tin server chưa làm gì. | Có thể duplicate nếu API có side effects. | Idempotency/đối soát trước retry. |
| Cache tier không có version/TTL. | Tổng hợp theo hạng sai khi tier thay đổi. | Cache theo hợp đồng freshness/effective time. |
| Coi `DEGRADED` như `ENRICHED`. | Báo cáo theo tier sai mà không có dấu vết. | Trạng thái riêng, quality gate và quarantine. |
| 10 replica mỗi replica nhận toàn bộ quota. | Tổng tốc độ vượt giới hạn toàn tài khoản. | Phân phối quota hoặc limiter chung. |
| Retry vô hạn trên thread pool nhỏ. | Worker chỉ ngủ/chờ, queue không được tiêu thụ. | Retry budget và scheduler/hàng đợi retry riêng khi cần. |

## 16. Bài tập mở rộng và câu hỏi tự kiểm tra

**Bài tập 1 – Tính năng lực:** API cho 60 request/giây, p95 latency 500 ms, cần xử lý 600.000 order mỗi ngày. Hãy ước lượng concurrency ban đầu, thời gian gọi tối thiểu ở mức quota lý tưởng và thêm biên cho retry, skew và sự cố. Đừng dùng một con số duy nhất làm cấu hình cuối khi chưa chạy thử.

**Bài tập 2 – Idempotency:** Mỗi order có `orderId` ổn định, input version và một `customerId`. Thiết kế bảng `enrichment_result` sao cho replay sau restart không ghi trùng kết quả, có lịch sử attempt và biết kết quả nào cần làm lại.

**Bài tập 3 – Cache:** Có 1.000.000 order nhưng chỉ 20.000 khách hàng. Hãy so sánh số request khi không cache, cache per-run, single-flight và API hỗ trợ tra cứu 100 ID/request. Ghi rõ điều kiện đúng/sai khi tier thay đổi trong ngày.

**Bài tập 4 – Trạng thái chất lượng:** Giả sử 98,8% ENRICHED, 0,5% NOT_FOUND, 0,7% DEGRADED. Chính sách báo cáo chính thức yêu cầu tối thiểu 99,5% ENRICHED. Quyết định publish là gì? Làm sao giữ dữ liệu để xử lý lại mà không mất order ban đầu?

**Bài tập 5 – Quota nhiều replica:** Một API key cho tối đa 100 req/giây, triển khai 5 pod xử lý đồng thời. Thiết kế cách phân chia quota hoặc một cơ chế điều tiết tập trung, rồi thử tình huống pod thứ sáu được scale lên trong lúc đang chạy.

**Bài tập 6 – Kiểm thử chính sách retry:** Tạo fake HTTP trả lần lượt 503, 429 với `Retry-After: 2`, rồi 200. Với deadline 1 giây, chương trình phải xử lý thế nào? Tại sao không được cố chờ đủ 2 giây để hoàn thành lần thứ ba?

**Bài tập 7 – Streaming:** Sự kiện đến 5.000/giây, quota API 200 req/giây và một số bản ghi thuộc cùng customerId. Hãy thiết kế bước dedup/cache/batch lookup, giới hạn backlog và xử lý event-time windows khi kết quả enrichment đến muộn.

### Câu hỏi kết luận

- Vì sao 2 request đồng thời vẫn có thể vượt quota 5 request/giây?
- Khi API có `Retry-After` lớn hơn thời gian còn lại của deadline, nên trả trạng thái nào?
- Nếu `ExecutorCompletionService` trả kết quả không theo thứ tự input, ghép bằng gì?
- Vì sao `HttpClient` có request timeout chưa đủ để đảm bảo SLA toàn batch?
- Khi nào `404` là NOT_FOUND có thể chấp nhận, khi nào là lỗi chất lượng bắt buộc chặn?
- Tại sao cache theo khách hàng hiện tại có thể làm sai temporal join cho đơn hàng quá khứ?
- Tại sao limiter cục bộ không đủ khi nhiều pod dùng chung quota của một API key?

## 17. Checklist đưa vào vận hành

Trước khi triển khai pipeline enrichment ra production, cần có bằng chứng cho các câu hỏi sau:

1. **Contract:** quota theo key/tenant/giây và khả năng batch lookup của provider đã được xác nhận chưa?
2. **Capacity:** có giới hạn outstanding, queue, worker, remote concurrency và rate cho mọi HTTP attempt chưa?
3. **Latency:** deadline có bắt đầu từ lúc nhận item, tính cả queue, backoff và network không?
4. **Failure:** `429`/`503`/I/O timeout, `404`, `401`/`403` và schema lỗi được phân loại riêng chưa?
5. **Retry:** đã giới hạn attempt, dùng `Retry-After`/backoff/jitter và ngừng khi hết ngân sách chưa?
6. **Data correctness:** mỗi order giữ khóa gốc, đủ outcome, có đối soát count/sum và chính sách quality gate chưa?
7. **State/recovery:** có lưu checkpoint, output version, idempotency key và khả năng chạy lại phần chưa hoàn thành không?
8. **Caching:** TTL/version, single-flight, negative cache và trường hợp dữ liệu thay đổi đã được định nghĩa chưa?
9. **Distributed quota:** tổng lưu lượng từ mọi replica có tuân thủ quota chung không?
10. **Security:** dùng TLS, xác thực đúng, bảo vệ token và tránh log PII/response nhạy cảm chưa?
11. **Observability:** có metric queue/inflight/rate/retry/429/timeout/degraded và cảnh báo liên quan SLA không?
12. **Testing:** đã thử burst, phụ thuộc chậm, quota giảm, restart, retry storm và kết quả sau đối soát chưa?

**Ghi nhớ:** Giới hạn tải khi làm giàu dữ liệu qua dịch vụ ngoài là **bài toán phối hợp tốc độ, đồng thời, hàng đợi, deadline và chất lượng dữ liệu**. Java Collections/Stream API giúp chuẩn hóa, lọc và ghép kết quả; `ExecutorService`, semaphore và rate limiter giúp kiểm soát tài nguyên; retry/circuit breaker xử lý suy giảm; checkpoint, idempotency và quality gate bảo đảm kết quả có thể kiểm chứng. **Một pipeline đáng tin cậy không chỉ tránh bị HTTP 429 mà còn biết chính xác bản ghi nào đã được enrich, bản ghi nào chưa, và khi nào được phép công bố kết quả.**

