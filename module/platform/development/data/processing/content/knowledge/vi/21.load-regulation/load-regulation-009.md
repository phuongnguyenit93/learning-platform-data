# Bảo vệ dịch vụ phụ thuộc trước tải đột biến

> **Chương:** Điều tiết tải  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một pipeline xử lý dữ liệu có thể gây **tải đột biến** cho database, HTTP API, broker hoặc sink dù bản thân pipeline vẫn còn tài nguyên.
2. Phân biệt và phối hợp **rate limit**, **giới hạn concurrency**, **giới hạn hàng chờ**, **backpressure**, **bulkhead**, **load shedding** và **circuit breaker**.
3. Thiết kế **token bucket** với sức chứa burst và tốc độ nạp, đồng thời giải thích sự khác nhau giữa giới hạn lượt gọi mỗi giây với giới hạn request đang xử lý.
4. Cài đặt Java 17 mô phỏng bước làm giàu thanh toán sử dụng token bucket, thread pool và bounded in-flight, không giữ vô hạn tác vụ trong hàng chờ.
5. Chọn timeout, retry có backoff/jitter và retry budget sao cho lỗi tạm thời không biến thành **bão retry**.
6. Giảm số lượt gọi bằng filter sớm, cache theo ngữ nghĩa, batching, dedup và join với snapshot mà không làm sai số liệu.
7. Thiết kế theo batch, streaming và xử lý phân tán; ghi nhận bản ghi chưa xử lý, checkpoint, idempotency và phép đối soát khi bị từ chối hoặc tạm dừng.

## 2. Tải đột biến có thể xuất phát từ một job “bình thường”

Giả sử công đoạn xử lý doanh thu đọc **100.000 thanh toán** từ một file. Mỗi thanh toán `PAID` cần gọi dịch vụ hồ sơ để lấy `customerTier` trước khi `groupBy(tier)` và `SUM(amount)`. Công đoạn đọc file rất nhanh, còn dịch vụ hồ sơ chỉ đáp ứng ổn định một số request/giây và kết nối đồng thời hữu hạn.

Nếu chương trình dùng:

```java
payments.parallelStream()
    .map(p -> profileClient.lookup(p.customerId()))
    .toList();
```

thì việc gọi `parallelStream()` **không** tự bảo đảm tuân thủ quota của `profileClient`. Khi tiến trình khởi động, nhiều bản ghi có thể tạo request gần như cùng lúc; nhiều job hoặc node khác cũng có thể đang dùng chung API.

Hệ quả có thể gồm:

- Dịch vụ trả `429 Too Many Requests`, `503 Service Unavailable` hoặc từ chối kết nối.
- Response chậm khiến mỗi request **giữ slot lâu hơn**, làm số request in-flight tăng.
- Hàng đợi trong pipeline dài ra, giữ nhiều `Payment`, `Future` và buffer trên heap.
- Timeout và retry không giới hạn khuếch đại tải đúng lúc dịch vụ đang yếu.
- Job đọc nguồn thành công nhưng một số payment không được làm giàu; nếu âm thầm bỏ qua, báo cáo `SUM/COUNT` bị thiếu hoặc gán tier sai.
- Khi nhiều partition hoặc node chạy song song, mỗi node có thể tuân thủ giới hạn cục bộ nhưng **tổng cụm** vẫn vượt hạn mức của dịch vụ chung.

**Mục tiêu không chỉ là “đừng gọi quá nhanh”.** Phải bảo vệ dịch vụ phụ thuộc, giữ pipeline ổn định và duy trì một kết quả nghiệp vụ **đầy đủ, có thể giải thích, có thể đối soát**.

```mermaid
flowchart LR
    S[(Nguồn dữ liệu)] --> V["Parse / validate"]
    V --> F["Filter + dedup theo hợp đồng"]
    F --> A["Admission + rate limit"]
    A --> Q["Bounded in-flight / bulkhead"]
    Q --> D[(Dịch vụ phụ thuộc)]
    D --> E["Enrich"]
    E --> G["groupBy / aggregate"]
    G --> C["Đối soát + commit"]
    C --> O[(Báo cáo)]
    A -->|Không thể nhận ngay| B["Backpressure / retry bền vững / fail batch"]
    D -->|Timeout / 429 / 503| R["Retry có budget hoặc lỗi được phân loại"]
    R --> A
```

Sơ đồ thể hiện **những cơ chế có thể phối hợp**, không có nghĩa phải thêm cả token bucket, circuit breaker và cache cho mọi dự án. Mỗi biện pháp cần giải quyết một giới hạn hoặc lỗi đã nhận diện.

## 3. Xác định hợp đồng và mức chịu tải trước khi tối ưu

Ví dụ dịch vụ `customer-profile` có hợp đồng đã được xác nhận:

| Hạng mục | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Hạn mức gọi API | 10 request/giây **cho cả ứng dụng** | Không thiết kế 10 request/giây cho từng worker |
| Burst cho phép | Tối đa 2 token tích lũy | Cho phép một ít request sát nhau mà không cấp vô hạn |
| Concurrency mục tiêu | Tối đa 2 request thực sự gọi dịch vụ cùng lúc | Bảo vệ connection và khả năng xử lý downstream |
| In-flight của công đoạn | Tối đa 4 tác vụ đã submit nhưng chưa được nhận kết quả | Bao gồm task đang chạy và đang chờ trong hàng đợi |
| Phân loại lỗi | `404` khác `429/503`, timeout khác dữ liệu không hợp lệ | Chọn retry/quarantine/fail đúng |
| Thời gian chờ | Có deadline trên request và toàn stage | Không treo một batch vô hạn |
| Tính đầy đủ | Mỗi payment `PAID` phải được làm giàu hợp lệ hoặc job không được publish báo cáo “đã đủ” | Không âm thầm làm mất giao dịch |
| Phạm vi nguồn | Snapshot cố định, `paymentId` đã được xử lý trùng theo hợp đồng | Cho phép tính lại và đối soát |

Đây chỉ là **các con số cho bài học**, không phải quota thực tế của một API. Khi triển khai phải lấy giới hạn từ nhà cung cấp và đo latency/throughput thực tế; cân nhắc nhiều tenant, endpoint, method và các ứng dụng cùng sử dụng dịch vụ.

### “Từ chối nhận request” không đồng nghĩa “được xóa bản ghi”

Trong pipeline phân tích chính xác, khi chưa có slot gọi API, các lựa chọn an toàn thường là:

1. **Chậm việc đọc/đẩy dữ liệu lên** (*backpressure*) cho đến khi có năng lực.
2. Đưa công việc vào **hàng chờ bền vững có giới hạn** và ghi nhận quyền sở hữu/checkpoint rõ ràng.
3. **Fail một phần hoặc toàn job theo hợp đồng**, lưu nguyên nhân và cho phép chạy lại từ snapshot.

Chỉ được **drop** khi nghiệp vụ cho phép mất dữ liệu, ví dụ một số tín hiệu telemetry có thể bỏ mẫu với metric. Không áp dụng chính sách đó cho doanh thu cần đối soát nếu không có cơ chế bù.

## 4. Ba giới hạn khác nhau: rate, concurrency và queue

| Cơ chế | Giới hạn điều gì? | Đơn vị ví dụ | Nếu thiếu |
|---|---|---|---|
| **Rate limiting** | Số lần được **khởi tạo** request theo thời gian | 10 request/giây, burst 2 | Một đợt ngắn có thể vượt quota dù request chạy nhanh |
| **Concurrency limiting / bulkhead** | Số request **đang sử dụng** tài nguyên downstream cùng lúc | 2 request active | Request chậm chiếm nhiều kết nối và làm quá tải |
| **Bounded queue / max in-flight** | Công việc đang chờ cộng đang chạy mà pipeline giữ trong RAM | 4 task in-flight | Task/Future/buffer có thể tăng vô hạn |

Đây là **ba trục độc lập**. Một pool 2 thread có thể giữ hàng triệu task **đang chờ** nếu queue không giới hạn. Một rate limiter 10 request/giây vẫn có thể dẫn đến hàng trăm request đang xử lý khi mỗi request kéo dài nhiều giây. Một giới hạn concurrency 2 không ngăn một endpoint trả response cực nhanh bị gọi hàng nghìn lần mỗi giây.

### Ví dụ khi downstream chậm đi

Giả sử mỗi request bình thường mất trung bình 0,2 giây. Với 2 slot active, mức throughput lý tưởng do giới hạn concurrency khoảng `2/0,2 = 10 request/giây` khi tải đủ, trước khi tính overhead.

Nếu latency tăng lên **2 giây**, cùng 2 slot chỉ còn khoảng `2/2 = 1 request/giây`. Rate limiter vẫn cho phép tối đa 10 request/giây ở phía admission, nhưng **bulkhead và backpressure** phải ngăn hàng đợi tăng vô hạn.

Đây là phép ước tính để hiểu sức chứa, không phải đảm bảo SLA; latency có phân phối, timeout, jitter và contention.

## 5. Bão hòa và nguyên lý hàng chờ

Gọi `λ` là tốc độ input, `μ` là khả năng xử lý downstream. Nếu nguồn liên tục đưa vào `λ=200 request/giây` trong khi downstream chỉ hoàn tất `μ=50 request/giây`, hàng đợi tăng xấp xỉ:

\[
\Delta Q/\Delta t = \lambda-\mu=150\ \text{request/giây}.
\]

Sau 20 giây, nếu không có backpressure hoặc giới hạn khác, có thể tích thêm khoảng **3.000 request**. Mỗi request còn giữ metadata, payload, future, timeout state và retry context; không thể xem 3.000 chỉ là một con số vô hại.

Trong hệ thống đạt trạng thái ổn định, quan hệ gần đúng theo **Little's law**:

\[
L=\lambda W
\]

với `L` là số công việc trung bình đang trong hệ, `λ` là tốc độ hoàn tất/đến trung bình phù hợp và `W` là thời gian trung bình nằm trong hệ. Không áp dụng máy móc công thức này khi hàng đợi đang tăng không giới hạn hoặc hệ thống chưa ổn định.

### Thực tế phải đo đuôi latency

Một dịch vụ có trung bình 100 ms nhưng p99 bằng 5 giây có thể giữ slot lâu bất thường. Đừng chọn concurrency chỉ từ trung bình: quan sát p95/p99, tỷ lệ timeout, số connection đang mở, queue wait và throughput đã được công nhận ở downstream.

**Tăng concurrency khi downstream đang quá tải có thể làm tình hình tệ hơn**: nhiều request bị treo, tăng retry, p99 dài hơn và throughput thành công giảm.

## 6. Token bucket: cho phép burst nhỏ nhưng kiểm soát tốc độ lâu dài

**Token bucket** lưu tối đa `B` token. Bucket được nạp với tốc độ `r` token/giây và mỗi request cần lấy một token. Nếu hết token, hệ thống có thể chờ, từ chối hoặc đưa việc vào đường retry theo hợp đồng.

```text
                  nạp r token/giây
                          ↓
                ┌────────────────┐
                │ token bucket   │ ← sức chứa B
                │  ● ●           │
                └────────┬───────┘
                         │ lấy 1 token/request
                         ↓
                    Gửi request
```

Ví dụ `B=2` và `r=10/s`:

- Khi bucket đầy, **hai request** có thể được cấp token liên tiếp.
- Nếu không có request khác, token tiếp tục nạp nhưng **không vượt quá 2**.
- Nếu bucket rỗng, cần khoảng 100 ms để nạp được thêm một token ở tốc độ 10/s.
- Trong một khoảng thời gian dài, lượng request được nhận chịu ràng buộc bởi tốc độ nạp và lượng token tích lũy ban đầu; không phải “tối đa đúng 10 request trong mọi cửa sổ trượt một giây”.

### Token bucket khác một ngưỡng concurrency

Lấy được token nghĩa là request được **phép khởi tạo theo quota tốc độ**, chưa chắc có sẵn kết nối. Ngược lại, có một slot connection rảnh không có nghĩa được phép gọi vượt rate quota.

### Các lựa chọn rate limiter khác

| Cơ chế | Đặc tính | Điểm cần cân nhắc |
|---|---|---|
| Token bucket | Cho phép burst có kiểm soát, tốc độ dài hạn | Phải chọn `B` và `r`; cần đồng bộ nếu nhiều worker |
| Leaky bucket / paced admission | Làm đều nhịp request | Có thể tăng latency của burst hợp lệ |
| Fixed window counter | Đếm request trong từng khoảng cố định | Có thể bùng tải quanh ranh giới hai window |
| Sliding window | Giới hạn gần hơn trên cửa sổ trượt | Tốn thêm state/ước lượng tùy thuật toán |
| Adaptive limiter | Điều chỉnh theo latency/error/capacity | Phức tạp, cần tránh dao động và xung đột chính sách |

Không coi các thuật toán là tương đương nếu dịch vụ công bố quota theo cửa sổ trượt hoặc theo tổ hợp endpoint/tenant. Mô hình token bucket phù hợp khi quota thực tế cho phép burst theo cách đã cấu hình.

## 7. Bulkhead: cô lập số kết nối và phạm vi lỗi

**Bulkhead** mượn hình ảnh các khoang kín trong tàu: sự cố ở một khoang không làm cả tàu bị ngập. Trong phần mềm, có thể tách:

- Pool hoặc semaphore cho API hồ sơ khách hàng.
- Pool hoặc semaphore riêng cho API tính thuế.
- Queue và deadline riêng cho ghi báo cáo.
- Quota theo tenant hoặc nhóm độ ưu tiên.

Nếu API hồ sơ bị chậm, nó không nên giữ **toàn bộ thread của hệ thống**, làm các công đoạn không phụ thuộc API đó cũng ngừng tiến triển.

```mermaid
flowchart TD
    P["Pipeline chung"] --> A["Bulkhead A: profile, tối đa 2"]
    P --> B["Bulkhead B: tax, tối đa 3"]
    P --> C["Bulkhead C: reporting, tối đa 1"]
    A --> DA[(Profile API)]
    B --> DB[(Tax API)]
    C --> DC[(Reporting sink)]
```

Trong Java, `Semaphore` thường dùng giới hạn số lời gọi đang sử dụng một tài nguyên:

```java
Semaphore permits = new Semaphore(2, true);
if (!permits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
    throw new IllegalStateException("PROFILE_CAPACITY_EXHAUSTED");
}
try {
    // Gọi dependency với timeout thực sự ở HTTP/DB client.
} finally {
    permits.release();
}
```

Đây là **đoạn minh họa**, cần import `java.util.concurrent.Semaphore` và `TimeUnit`. `tryAcquire(timeout)` chỉ giới hạn thời gian **chờ lấy permit**. Nó không thay thế timeout của network request bên trong `try`.

Semaphore công bằng (`fair=true`) có thể giúp giảm hiện tượng chen ngang trong một số trường hợp nhưng có chi phí điều phối; không biến nó thành rate limiter và cũng không tự bảo vệ quota toàn cụm.

## 8. Bounded queue, backpressure và load shedding

Khi không thể xử lý thêm ngay, có ba hướng chính:

| Cách phản ứng | Ý nghĩa | Dùng khi nào |
|---|---|---|
| **Backpressure** | Làm chậm/tạm dừng upstream, chờ downstream giải phóng slot | Nguồn cho phép điều tiết, báo cáo không được thiếu |
| **Bộ đệm bền vững có giới hạn** | Ghi nhận công việc để xử lý sau, có offset/ack/version | Cần tách nhịp nguồn và xử lý; đã có cơ chế replay |
| **Load shedding / fail-fast** | Từ chối việc mới, trả lỗi hoặc route sang đường khác | Có SLA và mức ưu tiên; có chính sách lỗi rõ ràng |

**Backpressure là phản hồi tới phía tạo tải**, không chỉ là việc gọi `Thread.sleep` ở worker. Nếu producer vẫn nạp hàng triệu payment vào một `ArrayList` trong lúc worker chờ, heap vẫn tăng.

### Giới hạn theo số task và theo byte

Giả sử `maxInFlight=4` và mỗi task giữ tối đa `B` byte input, thì phần dữ liệu đang giữ có cận sơ bộ `4×B`. Tuy nhiên mỗi task còn có output buffer, metadata và có thể tạo nhiều bản ghi join; cần tính **chi phí thực**.

Một queue giới hạn 100 task vẫn có thể nguy hiểm nếu mỗi task chứa file 1 GB. Vì vậy nên quy định max record bytes, chunk bytes và tổng byte pending, không chỉ số phần tử.

### Khi load shedding được phép

- **Telemetry có thể lấy mẫu:** nếu hợp đồng cho phép, có thể drop có đo đếm và công bố tỷ lệ.
- **Thanh toán/doanh thu cần chính xác:** không được drop im lặng. Từ chối phải được chuyển thành một job lỗi, hàng chờ bền vững hoặc hành động bù có thể đối soát.
- **Traffic đa tenant:** có thể tách quota/ưu tiên để một tenant không làm kiệt dung lượng của tất cả tenant khác.

## 9. Định tuyến và giảm tải trước khi gọi dependency

Biện pháp hiệu quả nhất nhiều khi là **không tạo request không cần thiết**:

1. **Validate** và lọc bản ghi theo status trước khi tra cứu nếu predicate không phụ thuộc dữ liệu enrich.
2. **Dedup** theo `paymentId/eventId/version` theo đúng hợp đồng, tránh gọi lại cho bản sao do replay.
3. **Distinct lookup keys:** nhiều payment cùng `customerId` có thể dùng một profile nếu freshness/tenant/authorization cho phép.
4. **Batch API:** gửi một danh sách khóa có kích thước giới hạn khi dịch vụ hỗ trợ thay vì N lượt gọi đơn lẻ.
5. **Cache:** lưu dữ liệu tham chiếu theo key, version, tenant và TTL phù hợp; dùng negative cache cẩn trọng.
6. **Snapshot/local join:** nếu dữ liệu khách hàng có thể đồng bộ theo snapshot/as-of, join cục bộ thay vì tra cứu từ xa cho từng dòng.

Ví dụ 100.000 payment chỉ thuộc 2.000 khách hàng. Nếu hợp đồng cho phép dùng cùng một snapshot hồ sơ, số lookup khóa khác nhau có thể giảm mạnh so với tra từng payment. Nhưng **không** giảm request bằng cách dùng hồ sơ hiện tại cho giao dịch lịch sử nếu báo cáo cần tier **tại thời điểm thanh toán**.

### Cache không phải “đúng luôn”

Cache hit giảm tải nhưng dữ liệu sai phiên bản vẫn làm kết quả sai. Cần chốt:

- Khóa cache gồm tenant/điều kiện authorization và tham số nghiệp vụ nào?
- TTL/freshness chịu được tối đa bao lâu?
- Khi `customerTier` thay đổi, có cần invalidate/backfill những tổng đã phát không?
- Khi `404` là “không tìm thấy”, được cache bao lâu? Có khác lỗi timeout/`503` không?
- Có cần **single-flight** để nhiều request cùng một key không cùng tạo một đợt cache miss?

Không cache lỗi 503 như một kết quả profile hợp lệ chỉ để giảm request.

## 10. Quy trình admission nhiều tầng

Một cách tổ chức đúng cho bước làm giàu:

```text
Source snapshot / stream
  ↓
Validate → Dedup → Filter PAID
  ↓
Kiểm tra quyền nhận task (max in-flight)
  ↓
Rate limiter / token bucket
  ↓
Bulkhead / connection pool
  ↓
Gọi profile với request timeout
  ↓
Phân loại kết quả và lỗi
  ├─ thành công → Enrich → Partial aggregate
  ├─ lỗi retryable → retry budget + backoff/jitter → admission lại
  └─ lỗi permanent → quarantine hoặc fail job theo hợp đồng
  ↓
Merge + reconciliation + commit output
```

**Thứ tự chính xác** có thể khác theo cách cài đặt, nhưng không nên để một request **đã chiếm worker thread và hàng chờ lớn** chỉ để chờ token không giới hạn. Tốt hơn là điều tiết ở admission hoặc thiết kế một scheduler riêng không giữ worker trong lúc đợi quota.

Một retry cũng là **một lần gọi dependency mới**: nó phải đi qua rate limit, concurrency limit và deadline, không được “miễn quota” chỉ vì request từng thất bại.

## 11. Java 17 hoàn chỉnh: giới hạn rate, in-flight và worker

Ví dụ Java SE 17 sau mô phỏng tám payment. Sau khi validate và lọc `PAID`, mỗi payment hợp lệ gọi một **dịch vụ giả lập** để lấy tier khách hàng. Không có HTTP thật, giúp tập trung vào cách điều tiết.

Hợp đồng của ví dụ:

- `Rate` = **10 lookup/giây**, bucket tích tối đa **2 token**.
- `ThreadPoolExecutor` có **2 worker** và **queue tối đa 2 task đang đợi**.
- Coordinator giới hạn **4 task in-flight**, bao gồm đang chạy và chưa nhận kết quả.
- Mỗi `lookup` được mô phỏng bằng `Thread.sleep(35)`; đây là **blocking worker**, không phải I/O non-blocking.
- Mỗi payment `PAID` phải có tier hợp lệ `GOLD` hoặc `SILVER`; `PENDING` không được gửi lookup nhưng vẫn được validate.
- Sau khi mọi task thành công, chương trình so `SUM/COUNT` với **cách tính chuẩn độc lập** rồi mới in báo cáo.
- Nếu lỗi hoặc timeout, hàm không trả một `Summary` “thành công” để downstream coi là báo cáo đầy đủ.

Lưu thành `ProtectDownstreamExample.java` và chạy bằng Java 17:

```java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class ProtectDownstreamExample {
    enum Status { PAID, PENDING }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Enriched(Payment payment, String tier) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    record Summary(
        int read,
        int eligible,
        int skipped,
        int lookedUp,
        Map<String, Stats> byTier
    ) {}

    // Token bucket dùng thời gian đơn điệu; nạp r token/giây.
    // Chỉ coordinator gọi acquire() trong ví dụ.
    static final class TokenBucket {
        private final int capacity;
        private final double refillPerNanosecond;
        private double tokens;
        private long lastRefillNanos;

        TokenBucket(int burstCapacity, double requestsPerSecond) {
            if (burstCapacity <= 0
                    || !Double.isFinite(requestsPerSecond)
                    || requestsPerSecond <= 0) {
                throw new IllegalArgumentException("INVALID_RATE");
            }
            capacity = burstCapacity;
            tokens = burstCapacity;
            refillPerNanosecond =
                requestsPerSecond / 1_000_000_000.0;
            lastRefillNanos = System.nanoTime();
        }

        synchronized void acquire() throws InterruptedException {
            while (true) {
                long now = System.nanoTime();
                long elapsed = Math.max(0L, now - lastRefillNanos);
                lastRefillNanos = now;
                tokens = Math.min(
                    capacity,
                    tokens + elapsed * refillPerNanosecond
                );
                if (tokens >= 1.0) {
                    tokens -= 1.0;
                    return;
                }
                long nanosToOne = (long) Math.ceil(
                    (1.0 - tokens) / refillPerNanosecond
                );
                long waitMillis = Math.max(
                    1L, (long) Math.ceil(nanosToOne / 1_000_000.0)
                );
                wait(waitMillis); // Chặn admission, không giữ worker.
            }
        }
    }

    static final class FakeDependency {
        private final AtomicInteger active = new AtomicInteger();
        private final AtomicInteger peak = new AtomicInteger();

        String lookup(String customerId)
                throws InterruptedException {
            int current = active.incrementAndGet();
            peak.accumulateAndGet(current, Math::max);
            try {
                Thread.sleep(35); // Mô phỏng I/O blocking.
                return switch (customerId) {
                    case "c-01", "c-03" -> "GOLD";
                    case "c-02" -> "SILVER";
                    default -> throw new IllegalArgumentException(
                        "UNKNOWN_CUSTOMER");
                };
            } finally {
                active.decrementAndGet();
            }
        }

        int peakActive() {
            return peak.get();
        }
    }

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.paymentId() == null || p.paymentId().isBlank()
                || p.customerId() == null
                || p.customerId().isBlank()
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().scale() != 2
                || p.amountUsd().signum() < 0) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static final class Accumulator {
        private final Map<String, Stats> totals = new HashMap<>();
        private int read;
        private int eligible;
        private int skipped;
        private int lookedUp;

        void onSource(Payment p) {
            read = Math.addExact(read, 1);
            if (p.status() == Status.PAID) {
                eligible = Math.addExact(eligible, 1);
            } else {
                skipped = Math.addExact(skipped, 1);
            }
        }

        void accept(Enriched result) {
            if (!"GOLD".equals(result.tier())
                    && !"SILVER".equals(result.tier())) {
                throw new IllegalStateException("INVALID_TIER");
            }
            lookedUp = Math.addExact(lookedUp, 1);
            totals.merge(
                result.tier(),
                new Stats(result.payment().amountUsd(), 1L),
                Stats::plus
            );
        }

        Summary snapshot() {
            return new Summary(
                read, eligible, skipped, lookedUp,
                Map.copyOf(totals)
            );
        }
    }

    static void consume(
            Future<Enriched> future, Accumulator accumulator)
            throws Exception {
        if (future == null) {
            // Đây là timeout CHỜ task hoàn tất, chưa hủy được HTTP thật.
            throw new TimeoutException("COMPLETION_WAIT_EXPIRED");
        }
        accumulator.accept(future.get());
    }

    static Summary protectedBatch(
            List<Payment> source, FakeDependency dependency)
            throws Exception {
        TokenBucket limiter = new TokenBucket(2, 10.0);
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
            2, 2, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(2),
            new ThreadPoolExecutor.AbortPolicy()
        );
        ExecutorCompletionService<Enriched> completed =
            new ExecutorCompletionService<>(pool);
        Accumulator accumulator = new Accumulator();
        int inFlight = 0;
        final int maxInFlight = 4;

        try {
            for (Payment p : source) {
                validate(p); // Validate cả PENDING.
                accumulator.onSource(p);
                if (p.status() != Status.PAID) {
                    continue;
                }

                // Dừng admission nếu đã có maxInFlight task.
                if (inFlight == maxInFlight) {
                    consume(completed.poll(3, TimeUnit.SECONDS),
                        accumulator);
                    inFlight--;
                }

                // Điều tiết tại coordinator; không giữ worker để chờ token.
                limiter.acquire();
                completed.submit(
                    () -> new Enriched(
                        p, dependency.lookup(p.customerId())
                    )
                );
                inFlight++;
            }

            while (inFlight > 0) {
                consume(completed.poll(3, TimeUnit.SECONDS),
                    accumulator);
                inFlight--;
            }
            return accumulator.snapshot();
        } finally {
            // Yêu cầu ngắt task còn chạy nếu có lỗi;
            // production cần thêm deadline và awaitTermination.
            pool.shutdownNow();
        }
    }

    // Oracle đơn giản: không dùng pool, token bucket hay fake I/O.
    static Summary reference(List<Payment> source) {
        Accumulator accumulator = new Accumulator();
        for (Payment p : source) {
            validate(p);
            accumulator.onSource(p);
            if (p.status() != Status.PAID) {
                continue;
            }
            String tier = switch (p.customerId()) {
                case "c-01", "c-03" -> "GOLD";
                case "c-02" -> "SILVER";
                default -> throw new IllegalArgumentException(
                    "UNKNOWN_CUSTOMER");
            };
            accumulator.accept(new Enriched(p, tier));
        }
        return accumulator.snapshot();
    }

    static Payment p(
            String id, String customer, Status status, String amount) {
        return new Payment(
            id, customer, status, new BigDecimal(amount)
        );
    }

    public static void main(String[] args) throws Exception {
        List<Payment> payments = List.of(
            p("p-01", "c-01", Status.PAID, "10.00"),
            p("p-02", "c-02", Status.PAID, "20.00"),
            p("p-03", "c-01", Status.PENDING, "900.00"),
            p("p-04", "c-03", Status.PAID, "30.00"),
            p("p-05", "c-01", Status.PAID, "15.00"),
            p("p-06", "c-02", Status.PAID, "25.00"),
            p("p-07", "c-03", Status.PAID, "5.00"),
            p("p-08", "c-01", Status.PAID, "5.00")
        );

        FakeDependency dependency = new FakeDependency();
        Summary actual = protectedBatch(payments, dependency);
        Summary expected = reference(payments);

        if (!actual.equals(expected)
                || actual.read() != 8
                || actual.eligible() != 7
                || actual.skipped() != 1
                || actual.lookedUp() != 7
                || dependency.peakActive() > 2
                || !new Stats(new BigDecimal("65.00"), 5L)
                    .equals(actual.byTier().get("GOLD"))
                || !new Stats(new BigDecimal("45.00"), 2L)
                    .equals(actual.byTier().get("SILVER"))) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }

        System.out.println("Read=" + actual.read()
            + " Eligible=" + actual.eligible()
            + " Skipped=" + actual.skipped()
            + " Lookups=" + actual.lookedUp());
        new TreeMap<>(actual.byTier()).forEach((tier, stats) ->
            System.out.println(
                tier + " sum=" + stats.sum().toPlainString()
                + " count=" + stats.count()
            )
        );
        System.out.println(
            "Peak dependency concurrency <= 2: "
            + (dependency.peakActive() <= 2));
        System.out.println("Reconciled=true");
    }
}
```

Đầu ra nghiệp vụ dự kiến (không khẳng định thời gian chạy cố định):

```text
Read=8 Eligible=7 Skipped=1 Lookups=7
GOLD sum=65.00 count=5
SILVER sum=45.00 count=2
Peak dependency concurrency <= 2: true
Reconciled=true
```

## 12. Đọc đúng những gì ví dụ Java bảo đảm

1. `TokenBucket.acquire()` cấp token ở **luồng điều phối**. Nó có thể chặn coordinator khi chưa đủ token, nhưng không chiếm một trong hai worker chỉ để chờ đến lượt.
2. `ThreadPoolExecutor` có tối đa **2 task chạy** và **2 task chờ**; `maxInFlight=4` tránh submit vô hạn vào queue. `ExecutorCompletionService` cho phép nhận kết quả theo **thứ tự hoàn thành**.
3. `FakeDependency.peakActive()` ghi nhận concurrency thực sự của service giả lập; kiểm tra cuối chỉ chứng minh **trong lần chạy này** không vượt 2. Rate limiter tuân theo thuật toán đã viết, nhưng chương trình không đo chính xác mọi cửa sổ quota thực tế.
4. `PENDING` vẫn được validate nhưng không gọi lookup. `Read=8`, `Eligible=7`, `Skipped=1` và `Lookups=7`; số nhóm cuối gồm `5+2=7` payment.
5. `BigDecimal` giữ số tiền chính xác theo scale 2; `Map.copyOf`, `record` và việc chỉ coordinator cập nhật `Accumulator` tránh shared mutable aggregation giữa các task.
6. Thứ tự completion không ảnh hưởng `SUM/COUNT` theo tier; nếu cần xuất giao dịch theo thứ tự nguồn, phải mang `sourceOrdinal` hoặc `paymentId` có thứ tự nghiệp vụ và dùng bước reorder riêng.
7. Khi `poll(timeout)` hết hạn hoặc `Future.get()` báo lỗi, hàm không trả `Summary`. Bộ tổng hợp đã tính một phần chỉ ở trong RAM, không có sink publish; `shutdownNow()` **không bảo đảm mọi I/O nền dừng ngay**.
8. `reference()` tính kết quả không phụ thuộc lịch thực thi; các assertion còn kiểm tra các tổng dự kiến `65.00` và `45.00`, giúp bắt sai lệch nếu hai cách vô tình cùng mắc lỗi.

### Giới hạn có chủ đích

- Dịch vụ trong demo là **giả lập** và không có `429`, `503`, circuit breaker, cache hay retry. Những biện pháp này được phân tích ở các mục sau.
- `TokenBucket` chỉ nằm trong **một instance/JVM**. Nhiều node chạy mã này sẽ có bucket độc lập, **không** tự thực hiện quota tổng cụm.
- Dùng `System.nanoTime()` tránh ảnh hưởng chỉnh đồng hồ hệ thống trong quá trình nạp token. Thuật toán token bucket minh họa không phải thư viện production có đầy đủ fairness, scheduler không chặn, cấu hình động và điều phối toàn cụm.
- `poll(3, TimeUnit.SECONDS)` là deadline **chờ một kết quả hoàn tất ở coordinator**, không phải timeout cụ thể của request. Với HTTP/DB thật phải đặt connect/request/query timeout và deadline trên từng lời gọi.
- Chương trình vẫn giả định payment đã được dedup theo khóa hợp đồng, dữ liệu tham chiếu là đúng phiên bản và không có sửa `UPSERT/DELETE` trong lúc tính. Nếu khác, phải bổ sung các công đoạn tương ứng.
- Không coi ví dụ vài giao dịch với latency giả lập là benchmark xác nhận quota hay hiệu năng production.

## 13. Timeout và retry: không tạo bão tải lần thứ hai

Một timeout nên có **ngân sách** ở nhiều tầng:

| Mức | Ý nghĩa |
|---|---|
| Connection timeout | Giới hạn thời gian thiết lập kết nối |
| Request/read timeout | Giới hạn thời gian chờ response của một lời gọi |
| Per-attempt deadline | Giới hạn thời gian một attempt được phép tiêu thụ |
| Overall operation deadline | Giới hạn tổng thời gian của mọi attempt, backoff và xử lý |
| Job/window deadline | Quy định khi nào batch/window được xem là quá chậm và phải fail/correction |

Không đặt ba retry, mỗi attempt timeout 30 giây, cho một công đoạn chỉ có deadline tổng 10 giây mà không tính toán ngân sách.

### Phân loại lỗi trước khi retry

| Kết quả | Có nên retry? | Lý do |
|---|---|---|
| `200` và payload hợp lệ | Không | Xử lý thành công |
| `404` khách hàng không tồn tại | Thường không, theo hợp đồng lookup | Cần phân loại dữ liệu thiếu; khác timeout |
| `400` do request invalid | Không cho cùng payload | Phải sửa dữ liệu/schema |
| `401/403` | Không retry vô hạn | Cần xử lý quyền truy cập/cấu hình |
| `408` hoặc timeout mạng | Có thể, nếu an toàn và trong budget | Trạng thái request cũ có thể chưa biết |
| `429` | Có thể sau `Retry-After`, rate giảm | Không gửi dồn ngay |
| `500/502/503/504` | Có thể theo chính sách, quota và tình trạng | Downstream có thể đang quá tải |
| Schema response sai | Thường fail/quarantine thay vì retry ngay | Lặp cùng request có thể không sửa lỗi |

Nếu nghiệp vụ có tác dụng phụ như ghi thanh toán, **retry có thể thực hiện thao tác lần nữa**. Cần idempotency key hoặc API có ngữ nghĩa bảo đảm; không suy rằng mọi HTTP request đọc hay ghi đều an toàn nếu không có hợp đồng.

### Exponential backoff với jitter

Phác thảo độ trễ giữa các retry:

\[
\mathrm{cap}_n=\min(\mathrm{maxDelay},
\mathrm{baseDelay}\times 2^n)
\]

và chọn một độ trễ ngẫu nhiên trong khoảng `[0, cap_n]` (*full jitter*) để các worker không cùng thử lại đúng một thời điểm.

Ví dụ `baseDelay=100 ms`, `maxDelay=2 s`, tối đa 3 lần retry sau request đầu. Đây là **tham số minh họa**; phải áp giới hạn số attempt, tổng deadline, quy định `Retry-After` và rate limiter ở mọi attempt.

**Không retry lồng nhiều tầng vô hạn.** Nếu HTTP client retry ba lần, wrapper retry ba lần và workflow cũng retry ba lần, số request thực tế có thể tăng mạnh. Quy định rõ tầng nào sở hữu retry budget và cách truyền deadline còn lại.

## 14. Circuit breaker: ngừng gọi khi dependency đang thất bại

Circuit breaker thường có ba trạng thái:

```mermaid
flowchart LR
    C["CLOSED: cho request đi qua"] -->|Lỗi/timeout vượt ngưỡng trong cửa sổ đo| O["OPEN: fail-fast"]
    O -->|Hết thời gian cooldown| H["HALF-OPEN: thử số ít request"]
    H -->|Probe đạt điều kiện phục hồi| C
    H -->|Probe lại thất bại| O
```

- **Closed:** yêu cầu được xử lý bình thường, lỗi/latency được đo.
- **Open:** yêu cầu không gọi dependency, giảm tải nhanh. Pipeline phải ghi nhận trạng thái chưa được xử lý và chọn backpressure, retry sau hoặc fail theo hợp đồng.
- **Half-open:** chỉ nhận số ít request thăm dò; nếu phục hồi theo điều kiện đã chọn thì mở lại dần, nếu không quay về open.

**Circuit breaker không thay rate limiter.** Rate limiter quản lý quota kể cả khi API khỏe; breaker phản ứng với tình trạng lỗi/độ trễ cho thấy dependency có vấn đề. Bulkhead lại giới hạn số tài nguyên có thể bị chiếm đồng thời.

### Không dùng breaker để che thiếu dữ liệu

Khi breaker open, không thể tự cho mọi payment có `tier="UNKNOWN"` rồi xuất báo cáo như bình thường nếu `tier` là thành phần bắt buộc của khóa nhóm. Đúng hơn là giữ công việc chưa hoàn tất, phát lỗi rõ hoặc công bố một báo cáo `PARTIAL` **chỉ khi** người dùng và downstream chấp nhận trạng thái đó.

Một breaker cấu hình sai có thể liên tục đóng/mở gây dao động. Nên đo số mẫu, tỷ lệ lỗi, p95/p99 và cooldown, cũng như phân loại `404` hợp lệ khỏi lỗi dịch vụ.

## 15. Kết hợp nhiều biện pháp theo thứ tự ưu tiên

Một bảng quyết định thực dụng:

| Triệu chứng | Biện pháp ưu tiên | Không nên làm |
|---|---|---|
| Nhiều lookup lặp cùng khách | Distinct keys, batch/cache/snapshot | Tăng concurrency để gọi cùng key nhiều lần |
| API quy định quota request/giây | Rate limiter, quota toàn cụm nếu cần | Chỉ giảm worker mà không đo request rate |
| API chậm, connection bận lâu | Bulkhead, per-request timeout, bounded in-flight | Đưa thêm task vô hạn vào queue |
| Job nhập dữ liệu nhanh hơn downstream | Backpressure tại nguồn, durable queue có giới hạn | Giữ vô hạn payload/future trên heap |
| API trả `429` thường xuyên | Tôn trọng `Retry-After`, giảm tốc, backoff/jitter | Retry ngay mọi request |
| `503`/timeout tăng cao | Circuit breaker, giới hạn retry, quan sát downstream | Tiếp tục tăng số thread |
| Một tenant tạo phần lớn tải | Quota/fairness theo tenant, isolation | Để tenant đó chiếm toàn bộ permit |
| Output bị thiếu khi reject | Fail/replay/quarantine có đối soát | Im lặng drop giao dịch |
| Worker khác nhau tạo burst cùng lúc | Global/shared quota, phân chia token, jitter | Mỗi node tự cho phép đầy quota tổng |

**Quy tắc tối ưu đầu tiên:** giảm request **không cần thiết** và điều tiết đúng nguồn, sau đó mới tối ưu concurrency. Có những trường hợp không cần circuit breaker nếu một client đơn giản đã có backpressure, timeout và phạm vi lỗi phù hợp.

## 16. Batch hữu hạn: chậm lại nhưng không mất kết quả

Trong batch, có thể chia nguồn thành chunk rồi xử lý từng phần:

```text
Source snapshot → bounded chunk reader → validate/filter/dedup
                → batch lookup hoặc rate-limited enrichment
                → partial SUM/COUNT
                → merge
                → reconciliation
                → publish version kết quả
```

Nếu dịch vụ phụ thuộc quá tải, coordinator **ngừng lấy chunk mới**, chờ slot hoặc fail job. Một phần việc đã hoàn thành có thể được giữ ở staging theo `(jobId,chunkId,attemptId)`, nhưng chỉ công bố báo cáo cuối khi mọi chunk bắt buộc đã hoàn tất và được merge **đúng một lần**.

### Retry không đồng nghĩa tạo một khoản doanh thu mới

Giả sử chunk `C-07` đã truy vấn xong, xuất partial `sum=100,count=2`, nhưng worker chết trước khi ghi checkpoint. Retry chunk này có thể tạo lại cùng partial. Nếu sink dùng `UPDATE total = total + 100` cho **cả hai attempt**, báo cáo bị đếm trùng.

Cần có:

- `chunkId` ổn định theo snapshot và khoảng nguồn.
- `attemptId` riêng cho từng lần xử lý.
- Staging hoặc manifest để coordinator chọn **một** attempt hợp lệ/chunk.
- Transaction hoặc idempotent upsert khi công bố absolute result.
- Đối soát `recordsRead/valid/rejected/duplicates` và `sum(groupCount)` trước publish.

Tăng số worker trên batch cũng làm tăng request tới dependency. Tham số `workerCount` và hạn mức API cần được thiết kế **cùng nhau**; không tối ưu stage local khiến stage remote bị sập.

## 17. Streaming: backpressure, cửa sổ và dữ liệu đến muộn

Đối với stream vô hạn, tải cao không chỉ kéo dài một job mà có thể tạo **lag tăng liên tục**. Khi lookup chậm:

- Event vẫn được đọc từ broker nhưng chưa làm giàu; in-flight state tăng.
- Checkpoint có thể chứa nhiều request/pending state; recovery tốn thời gian.
- Watermark và trigger cửa sổ có thể bị trì hoãn tùy cách engine xử lý async I/O và event time.
- Event có `eventTime` cũ hoàn thành enrichment muộn; phải áp chính sách late events, không tự chuyển event sang cửa sổ theo **completion time**.

### Ví dụ cửa sổ thời gian

Một payment có `eventTime=10:04`, thuộc tumbling window `[10:00,10:05)`. Dịch vụ khách hàng phản hồi lúc 10:08. **Nếu báo cáo theo event time**, payment vẫn thuộc cửa sổ cũ. Pipeline cần trả lời:

1. Có cho phép event hoàn tất làm giàu sau thời điểm phát cửa sổ không?
2. Nếu late update được phép, sink nhận `UPSERT`/retraction hay dòng append?
3. Nếu cửa sổ đã khóa, có side output/backfill/correction không?
4. Pending async requests và nguồn offset có được checkpoint nhất quán không?

Backpressure có thể làm giảm tốc đọc nguồn và tăng lag, nhưng **đó là một trạng thái quan sát được** khác với âm thầm bỏ event. Chọn allowed lateness, TTL state và mức chấp nhận độ trễ phải xuất phát từ hợp đồng dữ liệu.

### Queue và state không được vô hạn

Một keyed stream có thể giữ `(customerId,windowStart)` state lớn, cộng thêm pending lookup theo key. Cần giới hạn queue/in-flight, cache có TTL, checkpoint, spill/disk-backed state nếu phù hợp, và theo dõi lag theo partition. Nếu sử dụng per-key order trong CDC, không được tự xử lý revision song song rồi áp `last-write-wins` theo thứ tự completion.

## 18. Phân tán: quota của một dịch vụ là tài nguyên chung

Giả sử một dependency cho phép **100 request/giây tổng cộng**. Một cụm có 20 worker, mỗi worker tự cấu hình token bucket `10 request/giây` sẽ có khả năng tạo **200 request/giây**, vượt quota tổng, dù từng bucket hoạt động đúng.

Các phương án quản lý quota:

| Phương án | Ưu điểm | Điểm cần giải quyết |
|---|---|---|
| Quota cố định chia theo worker | Đơn giản, ít phụ thuộc coordinator | Lãng phí quota khi worker rảnh; thay đổi số worker cần cấp lại |
| Distributed/shared rate limiter | Nhìn quota toàn cụm | Đồng bộ, độ trễ, lỗi kho lưu token và khả năng sẵn sàng |
| Quota lease/token allocation từ coordinator | Cấp token theo nhu cầu từng nhóm | Cần TTL/lease/reclaim và xử lý node chết |
| Chia quota theo tenant/priority | Tránh tenant lớn lấn phần tenant nhỏ | Fairness, starvation, thay đổi SLA |
| Một proxy/gateway admission | Kiểm soát tập trung, policy thống nhất | Gateway có thể thành nút thắt/điểm lỗi |

**Không giả định clock trên các node hoàn toàn đồng bộ** khi thực hiện rate-limit logic theo thời gian thực. Nếu dùng lease/token phân tán, cần định nghĩa thời gian hiệu lực và khả năng cấp trùng sau lỗi mạng.

### Tránh đàn retry cùng thời điểm

Nếu cả 20 worker gặp lỗi 503 và cùng retry đúng sau 1 giây, dependency có thể nhận đợt tải thứ hai còn lớn hơn. Jitter, retry budget và quota chung giúp phân tán đỉnh tải. Retry cũng phải tính vào số request rate-limited, không bỏ ngoài thống kê.

### Tách giới hạn theo tầng

Một pipeline nhiều node có thể có:

```text
Per-instance worker/queue budget
        ↓
Per-dependency concurrency budget
        ↓
Global quota across cluster
        ↓
Remote dependency
```

Các hạn mức này bảo vệ các điểm nghẽn khác nhau và cần được giám sát theo cùng định danh endpoint/tenant/job.

## 19. Bảo toàn tính đúng trong tình huống overload

**Điều tiết tải không được sửa tập dữ liệu một cách không khai báo.** Với pipeline làm giàu doanh thu, cần xác định:

- **Đơn vị đầu vào:** mỗi payment hiện hành hay mỗi event bất biến?
- **Đơn vị lookup:** một request/payment, một request/customer hoặc một batch nhiều customer?
- **Điều kiện lọc:** chỉ `PAID` hay thêm điều kiện nghiệp vụ khác?
- **Phiên bản tham chiếu:** profile hiện tại hay tier tại event time?
- **Kết quả cuối:** tổng theo customerTier và ngày, hoặc một bảng trung gian chưa đủ?
- **Chính sách lỗi:** fail batch, quarantine, side output, báo cáo partial có nhãn hoặc retry bền vững?

### Các phép đối soát

Nếu mọi payment đầu vào đều được validate rồi phân loại:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected}.
\]

Nếu recordsAccepted được dedup hoàn toàn:

\[
\mathrm{recordsAccepted}
=\mathrm{recordsUnique}+\mathrm{recordsDuplicate}.
\]

Nếu chỉ `PAID` được làm giàu:

\[
\mathrm{recordsUnique}
=\mathrm{recordsPaid}+\mathrm{recordsOther}.
\]

Với bài toán mỗi payment `PAID` góp đúng một nhóm:

\[
\sum_k\mathrm{groupCount}[k]
=\mathrm{recordsPaid}.
\]

**Số request không nhất thiết bằng số payment.** Nếu cache hoặc batch lookup, có thể `requestsSent < recordsPaid` mà kết quả vẫn đủ. Thay vào đó, phải xác minh `paymentsEnriched + paymentsFailed/Deferred` theo trạng thái nghiệp vụ, số bản ghi chưa hoàn tất và đóng góp cuối của mỗi payment.

Trong ví dụ Java:

```text
Read            = 8
Eligible PAID   = 7
Skipped PENDING = 1
Lookups sent    = 7   (không cache/batch)
groupCount      = 5 + 2 = 7
groupSum USD    = 65.00 + 45.00 = 110.00
```

Nếu thay sang batch/cache, `Lookups sent` có thể giảm, nhưng `groupCount=7` và `groupSum=110.00` phải giữ nguyên khi cùng snapshot và hợp đồng enrich.

### Phân biệt “đã đọc nguồn” và “đã commit kết quả”

Một event đã được đọc nhưng đang đợi token **chưa** được phép ghi ack/checkpoint theo cách khiến nguồn không thể phát lại, trừ khi sự tồn tại của nó đã được chuyển an toàn sang một state/queue bền vững khác. Đây là ranh giới quan trọng giữa điều tiết tải và làm mất dữ liệu khi tiến trình gặp lỗi.

## 20. Quan sát hệ thống và chỉ báo quá tải

| Metric | Cần dùng để phát hiện |
|---|---|
| `sourceRecordsPerSecond` / `sourceLag` | Độ chênh giữa nguồn và khả năng xử lý |
| `dependencyRequestsPerSecond` | Có vi phạm quota hoặc tăng đột biến không? |
| `dependencyInFlight` / `connectionActive` | Số slot đang bị chiếm |
| `rateTokensAvailable` / `rateWaitMs` | Bao nhiêu thời gian bị giới hạn tốc độ |
| `queueDepth` / `queuedBytes` / `inFlightTasks` | Rủi ro heap/queue tăng |
| `queueWaitP95` / `requestLatencyP95/P99` | Độ trễ phát sinh do xếp hàng hay do downstream |
| `429Count` / `503Count` / `timeoutCount` | Dependency đang từ chối hoặc suy yếu |
| `retryAttempts` / `retryBudgetUsed` | Retry có khuếch đại tải hay không |
| `circuitState` / `openDuration` / `halfOpenProbes` | Breaker có mở liên tục hoặc dao động không |
| `cacheHitRate` / `batchSize` / `lookupKeysUnique` | Tối ưu có thực sự giảm request không |
| `enrichmentPending` / `quarantineCount` | Có bản ghi chưa đủ dữ liệu để tổng hợp không |
| `recordsInput` / `sumGroupCount` / `mismatchCount` | Tính đầy đủ của kết quả |
| `sinkCommitFailures` / `checkpointAge` | Rủi ro mất dữ liệu hoặc ghi trùng sau restart |
| `dependencyQuotaGlobal` / `quotaPerTenant` | Một node/tenant có vượt ngân sách tổng không |

### Dấu hiệu cần điều chỉnh

**Queue tăng và latency downstream tăng:** giảm admission, không vội tăng concurrency.

**Rate wait cao nhưng downstream còn rất rảnh:** kiểm tra quota có quá bảo thủ hoặc có thể batch/cache tốt hơn, không tự tăng quota vượt thỏa thuận.

**429 tăng đồng thời retry tăng:** có thể đang tạo retry storm; cần giảm tốc, giới hạn retry và tôn trọng phản hồi của dependency.

**CPU thấp nhưng job chậm:** có thể đang chờ token/HTTP hoặc sink; xác nhận bằng metric thay vì quy mọi chậm trễ cho Java Stream.

**Output doanh thu thiếu dù job xanh:** kiểm tra đường fail/timeout có đang bị chuyển thành `UNKNOWN` hoặc drop mà không ghi `enrichmentPending`.

## 21. Ma trận kiểm thử tải, lỗi và tính đúng

| Ca kiểm thử | Điều kiện | Kỳ vọng |
|---|---|---|
| Không có payment | Nguồn rỗng | Không gọi dependency, báo cáo rỗng |
| Chỉ có `PENDING` | Nhiều payment không thuộc tập tính | Validate nhưng không gửi lookup |
| Burst lớn | Nhiều `PAID` đến sát nhau | Không vượt rate/burst và in-flight đã định |
| Dependency chạy chậm | Latency tăng 100 ms lên vài giây | Concurrency giữ giới hạn, upstream bị backpressure |
| Queue đầy | Chưa có slot mới | Chờ/fail/defer đúng chính sách, không ăn RAM vô hạn |
| Một request timeout | Không có response trong deadline | Phân loại lỗi, không xuất thành công giả |
| `429 Retry-After` | API từ chối tạm thời | Chờ và retry trong budget, lần retry đi qua limiter |
| `503` liên tục | Dependency mất khả năng | Breaker mở theo chính sách, có đường hồi phục |
| `404` hợp lệ | Không tìm thấy khách | Không retry mãi và không gán tier giả |
| Nhiều cache miss cùng key | 100 payment chung customer | Single-flight/batch nếu phù hợp, không dồn 100 lookup |
| Hồ sơ khách đổi tier | Cache cũ khác snapshot mới | Kết quả theo rule version/as-of, có invalidate/backfill |
| Retry sau checkpoint lỗi | Cùng chunk được phát hai lần | Không cộng trùng sum/count vào sink |
| Multi-node cùng quota | Mỗi node có token bucket riêng | Tổng cụm vẫn bị giới hạn bởi quota chung |
| Một tenant chiếm nhiều request | Tải bất cân bằng | Không làm tenant khác starvation ngoài SLA |
| Hết hạn token/permit | Khi không có năng lực | Không chiếm worker chờ vô hạn hoặc cấp vượt quota |
| Hủy request | Caller timeout hoặc task bị cancel | Không giả định remote side-effect đã bị hủy |
| Sự kiện đến muộn | Enrich xong sau window end | Phân bucket theo event time và late policy |
| Đảo thứ tự completion | Request nhanh/chậm lẫn nhau | Aggregate đúng, thứ tự nếu yêu cầu được khôi phục |
| Dữ liệu sai định dạng | Null amount/tier hoặc sai scale | Reject/quarantine; không biến thành 0 |
| Đổi worker/maxInFlight | 1, 2, 4 worker và nhiều cấu hình | Cùng kết quả nghiệp vụ khi cùng snapshot |
| So baseline | Bản trực tiếp vs bản điều tiết | Cùng group key, SUM/COUNT và record coverage |

### Cách thử token bucket cho kết quả xác định

Để test quy tắc burst/rate mà không phụ thuộc `Thread.sleep` và scheduler, nên tách **nguồn thời gian có thể giả lập** (*fake clock*). Cấp token ở các thời điểm mô phỏng:

```text
B = 2 token; r = 10 token/giây
t =   0 ms: request A → nhận token 1
t =   0 ms: request B → nhận token 2
t =   0 ms: request C → chưa có token
t = 100 ms: request C → có thể nhận 1 token
t = 200 ms: request D → có thể nhận 1 token
```

Nếu chuyển sang chạy với đồng hồ thật, phép đo thời gian có nhiễu; không viết test kiểu “phải hoàn tất đúng 100 ms” trên CI. Hãy kiểm chứng các **bất biến quota/burst**, số in-flight đỉnh, tính đầy đủ và khả năng phục hồi với nhiều thứ tự thực thi.

## 22. Quy trình thiết kế để bảo vệ dependency

1. **Chốt nghiệp vụ:** bản ghi nào phải được enrich, điều kiện nào được skip, output nào không chấp nhận thiếu dữ liệu.
2. **Khảo sát dependency:** quota theo giây/cửa sổ, burst, concurrency, timeout, payload size, rate theo tenant/endpoint và cam kết khi quá tải.
3. **Đo workload:** peak arrival, p95/p99 latency, tỷ lệ lookup khóa trùng, cache hit, batch khả thi, lỗi và độ nhạy với sự kiện đến muộn.
4. **Giảm request không cần thiết:** validate, filter, dedup, cache/batch/snapshot theo version đúng.
5. **Thiết kế admission:** rate limit, bulkhead, bounded in-flight/queue, giới hạn byte, timeout trước khi giữ quá nhiều tài nguyên.
6. **Điều tiết ngược upstream:** áp backpressure hoặc dùng durable queue; không giữ nguồn vô hạn trên heap.
7. **Thiết kế failure policy:** phân loại lỗi, retry budget, jitter, breaker, fail-fast và side output; không gán kết quả giả khi không có profile hợp lệ.
8. **Thiết kế checkpoint/commit:** bảo toàn ownership của việc chưa hoàn tất, idempotency khi retry và công bố output chỉ khi đủ điều kiện.
9. **Cân nhắc quy mô cụm:** global quota, tenant fairness, hot key, giới hạn của từng node và node chết/khởi động lại.
10. **Kiểm chứng và quan sát:** so baseline theo khóa, số bản ghi, pending/errors; kiểm tra burst/timeout/restart và metric trước khi triển khai.

Một thiết kế hoàn chỉnh phải trả lời được: **“Khi 10.000 payment đến cùng lúc, ai được phép gọi dịch vụ, bao nhiêu request được chờ, khi nào nguồn phải chậm lại, nếu dependency lỗi bản ghi sẽ ở đâu, và làm sao chứng minh báo cáo không thiếu tiền?”**

## 23. Bài tập vận dụng

**Bài 1 — Phân biệt ba hạn mức.** Dịch vụ cho phép 50 request/giây, tối đa 8 kết nối cùng lúc; pipeline giữ được 20 task in-flight. Giải thích vì sao một limiter duy nhất không thể thay thế cả ba giới hạn, rồi đề xuất thứ tự admission và các metric cần theo dõi.

**Bài 2 — Mô phỏng burst.** Với token bucket `B=3` và `r=5 token/giây`, cho 6 request đến cùng lúc khi bucket đầy. Xác định số request nhận ngay và những thời điểm sớm nhất có thể nhận ba request còn lại khi không có tải khác. Phân biệt kết quả với fixed-window limiter 5 request/giây.

**Bài 3 — Java 17.** Chạy `ProtectDownstreamExample` với 2, 4 và 8 worker, thay giới hạn queue/in-flight tương ứng. Giữ cùng rate limit, so `Summary` với `reference` và kiểm tra peak active. Thêm một request fake có latency dài để quan sát sự khác nhau giữa rate và concurrency.

**Bài 4 — Backpressure.** Source tạo 400 request/giây, dependency xử lý bền vững 100 request/giây. Tính tốc độ tăng backlog khi không có giới hạn, đề xuất max queue/in-flight và cách tạm dừng đọc nguồn. Giải thích vì sao chỉ gọi `Thread.sleep` trong worker không giải quyết queue upstream.

**Bài 5 — Retry storm.** Một cụm 20 worker đồng loạt nhận lỗi `503`. Mỗi worker có chính sách retry ba lần ngay lập tức. Phân tích nguy cơ khuếch đại tải rồi thiết kế exponential backoff + jitter, retry budget và limiter chung. Nếu response có `Retry-After`, cần tích hợp ra sao?

**Bài 6 — Cache và tính đúng.** Có 100.000 payment thuộc 2.000 khách hàng, nhưng tier của khách có thể thay đổi theo ngày. Thiết kế cache/batch lookup để giảm request mà vẫn báo cáo đúng **tier tại eventTime**; nêu các trường cần đưa vào khóa cache và chính sách snapshot/as-of join.

**Bài 7 — Circuit breaker.** Thiết kế bảng trạng thái closed/open/half-open cho dịch vụ hồ sơ bị lỗi trong 2 phút. Khi breaker open, payment mới được xử lý theo đường nào để **không mất giao dịch**? Khi phục hồi, làm sao tránh thả toàn bộ backlog cùng lúc?

**Bài 8 — Streaming window.** Một event có event time 10:04 nhưng API enrich trả lời lúc 10:08. Xác định tumbling window 5 phút của event, đề xuất watermark/allowed lateness, side output và upsert/retraction khi cửa sổ đã phát.

**Bài 9 — Quota toàn cụm.** Một API có 100 request/giây cho cả hệ. Mười node chạy local limiter 20 request/giây. Chứng minh vì sao cấu hình này vẫn có thể vượt quota và đề xuất hai phương án: chia token tĩnh và limiter phân tán. Phân tích trade-off khi node rảnh hoặc mất kết nối.

**Bài 10 — Đối soát khi overload.** Một batch đọc 10.000 dòng; 200 dòng sai schema, 300 dòng duplicate, 1.000 dòng `PENDING`, số còn lại `PAID`. Trong `PAID` có 100 payment đang chờ enrich sau một đợt `429`. Viết các phương trình đối soát theo thứ tự validation/dedup/filter/enrich và giải thích vì sao không thể công bố báo cáo “hoàn tất” nếu còn 100 payment chưa có tier.

### Ghi nhớ

**Bảo vệ dịch vụ phụ thuộc trước tải đột biến cần phối hợp kiểm soát tốc độ gọi, số request đang xử lý và lượng công việc đang chờ.** Rate limiter giữ quota; bulkhead giới hạn tác động khi request chậm; bounded queue và backpressure ngăn backlog tăng vô hạn; timeout, retry có jitter và circuit breaker giúp ứng xử khi dịch vụ suy yếu. Giảm request bằng filter, dedup, batching/cache chỉ an toàn khi giữ đúng hợp đồng dữ liệu. Trong `DATA_PROCESSING`, điều tiết tải được xem là đúng khi không làm mất bản ghi, không nhân đôi đóng góp sau retry và vẫn đối soát được kết quả batch, streaming hay phân tán với nguồn sự thật.
