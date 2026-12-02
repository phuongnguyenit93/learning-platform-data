# Giới hạn số lần thử và xác định điểm dừng trong RabbitMQ

Trong hệ thống nhắn tin bất đồng bộ, một consumer RabbitMQ có thể gặp lỗi khi gọi cơ sở dữ liệu, dịch vụ thanh toán, API bên ngoài, hoặc khi dữ liệu nhận được không hợp lệ. **Retry** giúp vượt qua lỗi tạm thời, nhưng **retry vô hạn** có thể tạo vòng lặp nóng, làm đầy queue và DLQ, vượt hạn mức dịch vụ bên ngoài hoặc thực hiện một tác vụ nghiệp vụ nhiều lần. Câu hỏi cốt lõi không chỉ là *“thử lại như thế nào?”*, mà còn là **“thử bao nhiêu lần, trong bao lâu, khi nào phải dừng, ai chịu trách nhiệm cho message đã dừng?”**

Bài thuộc chương **Thử lại và thông điệp lỗi** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing qua Java client/Spring AMQP, kết hợp publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cluster.

**Mục tiêu sau bài học:** người học có thể phân loại lỗi; đặt ngân sách **`maxAttempts`**, **deadline** và **retry rate**; thiết kế trạng thái dừng `SUCCEEDED`/`FAILED_FINAL`/`QUARANTINED`; xử lý delivery redelivery, mất confirm, DLX/DLQ; viết ví dụ Java/Spring AMQP và kiểm thử chứng minh **không có đường retry vô hạn**.

> **Nguyên tắc:** Một message chỉ được retry khi **lỗi có khả năng khắc phục**, **còn ngân sách retry** và **hành động thử lại vẫn hợp lệ về nghiệp vụ**. Khi không thỏa bất kỳ điều kiện nào, hệ thống phải **dừng retry tự động**, chuyển sang trạng thái cuối có thể quan sát, quarantine/DLQ hoặc yêu cầu đối soát, thay vì requeue mãi hoặc ACK âm thầm.

## 1. Tại sao phải có điểm dừng?

Giả sử dịch vụ Billing xử lý sự kiện `order.paid`, tạo hóa đơn và gọi một downstream API. Khi API trả HTTP 503, việc thử lại có thể hữu ích. Nhưng nếu JSON thiếu `orderId` hoặc mã đơn hàng không còn tồn tại, gửi đi gửi lại cùng payload trong nhiều giờ thường không thay đổi kết quả.

```mermaid
flowchart LR
    P["Publisher"] --> X["billing.events exchange"]
    X --> Q["billing.work queue"]
    Q --> C["Billing consumer"]
    C --> D{"Xử lý thành công?"}
    D -->|Có| OK["Commit → consumer ACK"]
    D -->|Không| K{"Retryable?<br/>Còn budget?<br/>Chưa quá deadline?"}
    K -->|Có| R["Retry delay / scheduler"]
    R --> X
    K -->|Không| F["FAILED_FINAL / DLQ / quarantine"]
```

Nếu consumer dùng `basicNack(deliveryTag, false, true)` ngay khi gặp lỗi vĩnh viễn, RabbitMQ có thể giao lại chính message ấy rất nhanh:

```text
10:00:00.001  Receive evt-42 → validation error
10:00:00.002  basicNack(requeue=true)
10:00:00.003  Receive evt-42 → same validation error
10:00:00.004  basicNack(requeue=true)
              ...
```

Vòng lặp này tiêu tốn CPU, network, DB connections và log storage; nếu nhiều consumer cùng làm như vậy, hệ thống có thể rơi vào **retry storm** và khiến những message hợp lệ phía sau bị chậm. Thêm `durable=true` hoặc tăng số consumer **không** giải quyết bản chất lỗi.

### Định nghĩa ba kết quả

| Kết quả | Nghĩa nghiệp vụ | Hành động tiếp theo |
| --- | --- | --- |
| `SUCCEEDED` | Business transaction/handoff bền vững hoàn tất | ACK delivery; cập nhật completion nếu cần |
| `RETRY_SCHEDULED` | Lỗi tạm, còn retry budget, đã lập lịch retry bền vững | ACK delivery gốc **sau** khi handoff retry an toàn |
| `FAILED_FINAL` / `QUARANTINED` | Không được tự thử lại nữa | Lưu case lỗi/DLQ bền vững; cảnh báo/cho phép quyết định thủ công |

`FAILED_FINAL` **không đồng nghĩa vĩnh viễn mất cơ hội xử lý**: con người có thể sửa dữ liệu hoặc hệ thống rồi **re-drive có phê duyệt**. Nó chỉ có nghĩa **vòng retry tự động hiện tại phải dừng**. Đối với các tác vụ tài chính, cần phân biệt `UNKNOWN` (kết quả side effect chưa rõ) với `FAILED_FINAL` (đã có kết luận cuối); không tự gộp hai trạng thái.

## 2. Phân loại lỗi trước khi quyết định retry

Retry không nên dựa duy nhất vào một `catch (Exception e)` rồi requeue. Một lỗi có thể thuộc loại **tạm thời**, **vĩnh viễn**, **kết quả chưa rõ** hoặc **vượt hạn mức/hợp đồng**.

| Nhóm lỗi | Ví dụ | Hướng xử lý thông thường |
| --- | --- | --- |
| **Tạm thời (transient)** | HTTP 503, connection reset, DB pool tạm hết connection, deadlock transaction có thể retry | Retry có backoff/jitter, `maxAttempts` và deadline |
| **Rate limited** | HTTP 429, `Retry-After` từ downstream | Tôn trọng `Retry-After` hợp lệ, rate limiter/circuit breaker, vẫn giới hạn tổng thời gian |
| **Vĩnh viễn (permanent)** | Schema không hỗ trợ, thiếu trường bắt buộc, signature sai, business rule không hợp lệ | Không retry tự động; quarantine/DLQ hoặc ghi terminal failure |
| **Chưa rõ kết quả (ambiguous/unknown)** | Gửi thanh toán đi rồi timeout trước response | Đối soát bằng idempotency key/status API; **không blind retry** side effect |
| **Phụ thuộc thứ tự/version** | Nhận `order.version=9` khi DB mới version 7 | Durable hold/inbox và reconciliation, không hot requeue |
| **Hết hiệu lực nghiệp vụ** | OTP hết hạn, đơn đã hủy, deadline giao hàng đã qua | Dừng dù lỗi hạ tầng có thể retry được |
| **Quá tải kéo dài** | RabbitMQ `connection.blocked`, disk alarm, downstream circuit mở | Tạm ngừng intake, giữ work trong store có quota; không tạo backlog vô hạn |
| **Lỗi không biết loại** | Exception mới, trạng thái khó xác minh | Fail-safe: giới hạn attempts + alert; không giả định retry vô hạn |

### Retryable không đồng nghĩa sẽ thử lại

Ví dụ downstream HTTP 503 thường là lỗi tạm thời, nhưng sự kiện `confirmReservation` chỉ có giá trị trước 18:00. Nếu thời gian đã qua, retry lúc 18:30 **không còn đúng nghiệp vụ**. Vì vậy quyết định phải xét **loại lỗi và bối cảnh nghiệp vụ**, không chỉ mã HTTP.

### Idempotency là điều kiện nền tảng

Một lỗi timeout có thể xảy ra **sau khi downstream đã hoàn tất side effect**. Nếu retry bằng cách tạo một giao dịch khác, có thể trừ tiền hai lần. Với những side effect quan trọng, dùng `eventId`/`idempotencyKey`, unique constraint hoặc API tra cứu trạng thái trước khi thử lại. Không coi `redelivered=true` là bằng chứng duy nhất của duplicate.

## 3. Xác định rõ “một lần thử” là gì

Trong một workflow, rất nhiều bộ đếm có thể tăng nhưng **không tương đương**:

| Bộ đếm | Đo điều gì? | Có phải business attempt? |
| --- | --- | --- |
| **Business attempt** | Một lần chạy handler nghiệp vụ theo contract | **Có**, nên là nguồn chính của `maxAttempts` |
| RabbitMQ delivery | Một lần broker phát delivery tới consumer | Không nhất thiết: delivery có thể crash trước xử lý |
| `redelivered` flag | Message có thể đã được giao trước đó | Không cung cấp số lần |
| Quorum delivery count/limit | Số lần giao/trả theo semantics quorum queue | Không bằng business attempt tuyệt đối |
| `x-death.count` | Lịch sử dead-letter tổng hợp theo queue/reason | Không tương đương số lần handler chạy |
| HTTP client retry | Những lần thư viện HTTP thử lại trong một handler | Có thể khiến tổng số lần gọi vượt dự tính |
| Outbox publisher retry | Số lần relay cố publish cùng event | Khác số lần consumer xử lý |
| Manual re-drive | Người vận hành cho chạy lại một terminal case | Phải có policy riêng về ngân sách mới |

### Chọn hợp đồng thống nhất

Trong bài này, sử dụng:

```text
maxAttempts = 5
initialAttempt = 1

Attempt 1: xử lý lần đầu
Attempt 2: retry sau lần lỗi thứ nhất
Attempt 3: retry sau lần lỗi thứ hai
Attempt 4: retry sau lần lỗi thứ ba
Attempt 5: lần thử cuối

Nếu Attempt 5 vẫn lỗi → STOP: FAILED_FINAL / QUARANTINED
```

Ở quy ước này, `maxAttempts=5` nghĩa **tổng tối đa năm lần business handler attempt**, **không phải** năm lần retry *thêm* sau lần đầu. Hãy ghi rõ quy ước trong code/config/dashboard để tránh lỗi off-by-one.

### Nếu có nested retries

Giả sử Spring Retry thử handler **4 lần**, trong mỗi lần handler gọi HTTP client tự retry **3 lần**, và broker-level DLX đưa message về consumer **5 vòng**. Trong tình huống xấu, một event có thể gây tới **4 × 3 × 5 = 60 lần gọi HTTP** nếu không có ngân sách chung. Vì vậy:

1. Ưu tiên **một tầng chịu trách nhiệm quản lý retry budget nghiệp vụ**.
2. Cấu hình từng thư viện con với budget nhỏ, được tính vào tổng tải.
3. Ghi rõ `maxAttempts` tại mỗi tầng và giới hạn tổng thời gian.
4. Tránh kết hợp `retry vô hạn của listener + requeue vô hạn của broker`.
5. Dùng metrics đo **actual side-effect calls**, không chỉ message requeue count.

## 4. Retry budget phải gồm cả số lần, thời gian và nguồn lực

Một policy an toàn có nhiều rào chắn:

```text
shouldRetry(event, error, now):
  retryable(error)
    AND businessStateStillValid(event)
    AND attemptsUsed < maxAttempts
    AND now < deadline
    AND elapsedSinceFirstAttempt < maxRetryWindow
    AND retryQueueOrStoreHasCapacity
    AND retryRateBudgetAvailable
```

Điều kiện cụ thể tùy ứng dụng. Nếu đã vượt một trong các giới hạn, **không âm thầm xóa event**: lưu terminal case hoặc chuyển sang nhánh reconcile, kèm reason rõ ràng.

### Ba ranh giới quan trọng

1. **Attempt budget:** tối đa bao nhiêu lần chạy logic nghiệp vụ (`maxAttempts`).
2. **Time budget:** đến khi nào retry không còn ý nghĩa (`deadline`, `maxElapsedTime`).
3. **Capacity/rate budget:** retry chiếm bao nhiêu workers, DB connections, queue bytes và API quota so với traffic mới.

| Workload | Max attempts minh họa | Tổng cửa sổ | Stop condition bổ sung |
| --- | ---: | --- | --- |
| Đồng bộ trạng thái hóa đơn | 5 | 15 phút | Hóa đơn đã hủy, schema invalid |
| Gửi email transactional | 4 | 1 giờ | Email bị permanent bounce; không gửi trùng |
| Cập nhật tồn kho | 6 | 10 phút | Version conflict không còn reconcile được |
| Telemetry có thể bỏ mẫu | 2 | 30 giây | Hết quota, drop có metric theo policy |
| Gọi cổng thanh toán | Không quyết định chỉ theo số | Theo hợp đồng giao dịch | Trạng thái `UNKNOWN` phải **reconcile trước retry** |

Các giá trị trong bảng **chỉ là ví dụ thiết kế**, không phải defaults của RabbitMQ hoặc lời khuyên áp dụng mọi hệ thống. Chủ sở hữu nghiệp vụ phải chọn RTO/SLO, tính đúng đắn và tác động nếu dừng.

### State machine cho retry có điểm dừng

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: Claim / deliver
    PROCESSING --> SUCCEEDED: Commit + ACK
    PROCESSING --> WAITING_RETRY: Retryable và còn budget
    PROCESSING --> UNKNOWN: Side effect outcome không rõ
    PROCESSING --> FAILED_FINAL: Permanent / hết attempts / deadline
    WAITING_RETRY --> PROCESSING: Đúng thời điểm, còn budget
    WAITING_RETRY --> FAILED_FINAL: Deadline hết trong lúc chờ
    UNKNOWN --> SUCCEEDED: Reconcile thấy đã hoàn tất
    UNKNOWN --> WAITING_RETRY: Xác minh chưa hoàn tất, cho retry
    UNKNOWN --> FAILED_FINAL: Có kết luận terminal theo policy
    FAILED_FINAL --> MANUAL_REVIEW: Case được triage
    MANUAL_REVIEW --> PENDING: Re-drive được phê duyệt
    SUCCEEDED --> [*]
```

Đây là các **trạng thái của ứng dụng**, không phải trường mà RabbitMQ tự lưu cho từng business event. Một message có thể ở DLQ nhưng business event đã hoàn tất từ một publish attempt khác; cần **idempotent reconciliation**.

## 5. Quy tắc dừng: “còn thử được” khác “nên thử”

Các điều kiện khiến retry tự động phải dừng gồm:

- **`attemptsUsed >= maxAttempts`** sau lần xử lý vừa thất bại.
- **Đã quá `deadline` hoặc tổng retry window**, kể cả còn attempts.
- **Lỗi permanent**: invalid schema, invariant violation, request không hợp lệ.
- **Business state không còn cho phép**: đơn đã hủy, giao dịch đã được xử lý/compensate.
- **Không thể xác nhận side effect trước khi thử lại**: chuyển sang `UNKNOWN`/reconciliation thay vì thực hiện lại mù.
- **Poison message gây lỗi lặp lại**: mã/schema không hỗ trợ, cùng lỗi ở nhiều attempts; giữ thông tin điều tra.
- **Chính sách circuit/queue capacity yêu cầu tạm dừng**: đây có thể là **PAUSED** chứ chưa phải terminal; cần phân biệt với `FAILED_FINAL`.
- **Operator/manual hold**: sự cố pháp lý, bảo mật hoặc dữ liệu nhạy cảm phải được phê duyệt trước khi chạy tiếp.

### STOP không có nghĩa ACK bỏ mất dữ liệu

Khi kết luận không retry tự động nữa, trước khi ACK hoặc reject delivery nguồn, hãy xác định **nơi bền vững tiếp theo**:

```text
Business permanent error
   ↓
Persist terminal failure / quarantine case (durable, idempotent)
   ↓
Confirm persistence hoặc handoff DLX theo contract
   ↓
ACK/REJECT delivery nguồn phù hợp semantics
   ↓
Alert + triage / manual re-drive policy
```

Nếu source queue cấu hình DLX, có thể dùng `basicReject(tag,false)` để broker chuyển message tới DLQ, nhưng cần hiểu **dead-lettering mặc định có giới hạn độ tin cậy**. Với tác vụ không được mất, thiết kế nguồn bền vững/outbox hoặc quorum **at-least-once dead-lettering** khi đáp ứng đúng điều kiện.

## 6. Chọn backoff và jitter theo khả năng phục hồi

Retry ngay lập tức có thể biến lỗi tạm thành sự cố kéo dài. Khi một downstream 503, hàng nghìn consumer cùng retry mỗi vài mili giây sẽ tiếp tục gây áp lực lên dịch vụ đang yếu. **Backoff** giảm nhịp thử; **jitter** làm lệch thời điểm để các client không cùng phát lại.

### 6.1. Exponential backoff có giới hạn

Một công thức phổ biến:

\[
d_n = \min(d_{\max},\, d_0 \times 2^{n-1})
\]

Trong đó `n` là thứ tự lần **retry sau lần xử lý đầu** (`n=1` cho lần retry đầu), `d0` là khoảng chờ cơ sở và `dMax` là trần chờ. Với `d0=2 s`, `dMax=30 s`:

| Retry số | Delay trước khi retry (không jitter) |
| ---: | ---: |
| 1 | 2 giây |
| 2 | 4 giây |
| 3 | 8 giây |
| 4 | 16 giây |
| 5 | 30 giây (đã chạm trần) |

Đây chỉ là **delay giữa attempts**, không phải tổng SLA. Với `maxAttempts=5` **bao gồm lần đầu**, chỉ có tối đa **4 lần retry**, tức các delay tương ứng `2 + 4 + 8 + 16 = 30 giây` nếu mọi lần đều dùng budget. Thời gian xử lý và thời gian queue chờ còn cộng thêm.

### 6.2. Full jitter

Một biến thể:

\[
\text{delay}_n \sim \operatorname{Uniform}(0,\ \min(d_{\max},d_0\,2^{n-1}))
\]

Jitter giúp tránh **thundering herd** khi nhiều services cùng gặp lỗi; nhưng full jitter có thể cho delay gần 0. Nếu downstream yêu cầu khoảng chờ tối thiểu hoặc trả `Retry-After`, cần **tôn trọng mức chờ tối thiểu/hợp đồng** và đặt trần hợp lý.

### 6.3. Mã Java tính delay có deadline

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryTiming {
    private static final long BASE_MS = 2_000;
    private static final long MAX_MS = 30_000;

    // retryNumber=1 cho lần thử lại đầu tiên, không phải attempt đầu.
    static Duration delayFor(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber must be >= 1");
        }
        int exponent = Math.min(retryNumber - 1, 30);
        long capped = Math.min(MAX_MS, BASE_MS * (1L << exponent));
        long jitterMs = ThreadLocalRandom.current()
                .nextLong(capped + 1); // 0..capped ms
        return Duration.ofMillis(jitterMs);
    }

    static boolean fitsDeadline(Instant now, Duration delay,
                                Instant deadline) {
        return !now.plus(delay).isAfter(deadline);
    }
}
```

Ví dụ tính toán không có I/O, thích hợp đưa vào policy engine. Trong hệ thống thật, cần cân nhắc `Retry-After` từ dịch vụ đích, clocks/time zones, **max total elapsed**, thời gian xử lý dự kiến và một chút ngân sách đủ để handler kịp hoàn tất trước deadline.

### 6.4. Không giữ consumer unacked khi sleep quá lâu

```java
// Không nên là chiến lược tổng quát cho hàng nghìn retry:
try {
    process(message);
} catch (Exception ex) {
    Thread.sleep(60_000); // giữ delivery và thread/connection trong lúc chờ
    process(message);
}
```

Giữ nhiều consumer threads ngủ làm **prefetch credit** bị chiếm, `messages_unacknowledged` tăng, cản throughput và có thể chịu ảnh hưởng consumer acknowledgement timeout hoặc Pod shutdown. Với delay dài (giây/phút/giờ), ưu tiên **durable retry queue** hoặc **job scheduler** có trạng thái bền vững và quota. In-process retry thường phù hợp cho lỗi rất ngắn, số lần rất ít và có deadline nhỏ.

## 7. Ba tầng retry khác nhau trong RabbitMQ

### 7.1. Retry ngay trong handler

```text
RabbitMQ deliver event once
       ↓
Handler attempt #1 → temporary error
       ↓ (local backoff)
Handler attempt #2 → success
       ↓
Consumer ACK original delivery
```

Ưu điểm: đơn giản, giữ cùng delivery, không cần publish lại. Nhược điểm: giữ thread/prefetch, thời gian xử lý dài, crash làm state attempts trong RAM mất. Dùng khi backoff rất ngắn và workload có giới hạn.

### 7.2. Requeue cùng queue

```java
channel.basicNack(deliveryTag, false, true);
```

RabbitMQ có thể **redeliver** message về queue. Đây **không phải** lệnh “chờ 30 giây rồi retry”, và không có counter business attempts chuẩn được tăng theo ý muốn trong `basicNack`. Nếu không có chính sách khác, có nguy cơ **requeue nóng**. Một số quorum queue có **delivery-limit**, nhưng không được coi broker limit là thay thế hoàn chỉnh cho budget nghiệp vụ.

### 7.3. Lập lịch retry bằng queue TTL + DLX hoặc scheduler

```mermaid
flowchart LR
    W["billing.work"] -->|"Failure, still retryable"| REX["billing.retry.exchange"]
    REX -->|"retry.10s"| RQ["billing.retry.10s<br/>x-message-ttl=10000"]
    RQ -->|"Expired: DLX= billing.events<br/>DLRK=invoice.create"| EX["billing.events"]
    EX --> W
    W -->|"Permanent/exhausted"| DLX["billing.dlx"]
    DLX --> DLQ["billing.failed<br/>triage"]
```

Khi handler quyết định retry, nó phải **chuyển giao message vào retry lane một cách đáng tin cậy** (publish + confirm/return hoặc durable store) **trước** khi ACK delivery gốc. Khi message hết TTL trong retry queue, broker dead-letter trở lại exchange chính theo `x-dead-letter-exchange`/`x-dead-letter-routing-key` của retry queue.

**Điểm cần cân nhắc:** TTL không bảo đảm độ trễ chính xác từng mili giây; với per-message TTL khác nhau trong cùng queue, message có TTL ngắn nằm sau message dài có thể phải chờ theo semantics queue. Dùng **nhiều delay queues theo bucket** (`10s`, `1m`, `5m`) hoặc scheduler thích hợp khi cần nhiều mức backoff.

### 7.4. Phân biệt retry exchange và error DLX

| Đối tượng | Nhiệm vụ | Điều kiện chuyển |
| --- | --- | --- |
| **Work queue** | Công việc đang cần xử lý | Publisher route theo exchange/binding |
| **Retry exchange/queue** | Chờ đến lúc được thử lại | Lỗi tạm, budget còn, handoff bền vững |
| **Dead-letter exchange** | Route message bị broker dead-letter | Reject không requeue, expired, maxlen, delivery-limit... |
| **DLQ/quarantine** | Lưu công việc lỗi cuối/triage | Permanent, exhausted, manual hold; qua DLX hoặc app publisher |

Không có quy tắc RabbitMQ bắt buộc tất cả retry phải qua **DLX**. Có thể dùng ứng dụng chủ động republish sang retry exchange và ACK gốc sau confirm; cũng có thể dùng nack-to-DLX rồi route đến retry queue, nhưng cách đó thường cần **cơ chế phân loại và đếm attempts riêng**.

## 8. DLX, DLQ và “điểm dừng” là hợp đồng topology

Một source queue có thể cấu hình:

```text
billing.work:
  x-dead-letter-exchange: billing.dlx
  x-dead-letter-routing-key: billing.failed

billing.dlx (direct):
  binding billing.failed → billing.failed [DLQ]
```

Khi consumer `basicReject(deliveryTag, false)` hoặc `basicNack(tag,false,false)`, broker **có thể dead-letter** message về `billing.dlx` với key `billing.failed`, và DLX phải có binding khớp đến DLQ. Nếu source không cấu hình `x-dead-letter-routing-key`, broker dùng **original routing key(s)** theo semantics, nên phải kiểm đúng binding.

### Vì sao queue có DLX nhưng lỗi vẫn không tới DLQ?

- Source consumer không thực sự gọi reject/nack **`requeue=false`**, hoặc Spring error handler mặc định cho requeue.
- Source queue không có DLX hiệu lực vì policy/queue arguments khác mong đợi.
- DLX chưa được tạo hoặc nằm ở vhost khác.
- DLX direct/topic không có binding khớp routing key thực tế.
- DLQ đã bị xóa, đầy, TTL quá ngắn hoặc không có quorum đích.
- DLQ consumer đã consume/ACK trước khi người vận hành nhìn thấy backlog.
- At-most-once dead-lettering có thể làm mất message trong tình huống republish nội bộ không được bảo đảm.

Một **publisher confirm ACK cho lần publish ban đầu** không chứng minh **lần dead-letter republish sau đó đã tới DLQ**. Muốn bảo toàn dữ liệu lỗi quan trọng, đánh giá **quorum at-least-once dead-lettering** với điều kiện hỗ trợ và cấu hình phù hợp, hoặc lưu terminal case bền vững để có khả năng replay.

### `x-death` là lịch sử, không phải ngân sách retry mặc định

Broker có thể thêm `x-death` với các `reason` như `rejected`, `expired`, `maxlen`, `delivery_limit`, thông tin queue/exchange và số lần tổng hợp. Không nên lấy `x-death.count` làm **nguồn sự thật duy nhất** cho `attemptsUsed` vì:

- Một lần handler retry tại chỗ không tạo dead-letter.
- Có thể dead-letter qua nhiều queue/reasons, số count được tổng hợp.
- Một publish mới do ứng dụng re-drive có thể không mang cùng lịch sử nếu headers không được sao chép.
- Cách giữ/chỉnh sửa header theo phiên bản và chiều chuyển message không đơn giản là một counter ứng dụng.
- Một broker redelivery hoặc failure trước khi handler bắt đầu không nhất thiết tương ứng một business attempt.

Đối với ứng dụng có **maxAttempts bắt buộc và audit được**, hãy lưu **`attemptsUsed` và `firstAttemptAt` trong durable state store theo `eventId`**, hoặc sử dụng header do ứng dụng kiểm soát **kết hợp với idempotent/atomic state update**; không chỉ tin vào header từ publisher bất kỳ.

## 9. Quorum queue delivery-limit: lưới an toàn, không phải bộ đếm business

Quorum queue hỗ trợ cơ chế **delivery limit** nhằm hạn chế các message bị giao/trả liên tục và có thể dead-letter sau khi vượt ngưỡng. Cơ chế này hữu ích để chặn poison message gây vòng redelivery vô hạn, nhưng có semantics riêng và có thể thay đổi giữa các phiên bản.

| Khái niệm | Ai chịu trách nhiệm? | Không nên nhầm |
| --- | --- | --- |
| Quorum `delivery-limit` | RabbitMQ queue policy/arguments theo phiên bản | Không phải `maxAttempts` business handler |
| Header `x-delivery-count` / thông tin delivery | Broker/quorum queue | Không luôn bằng số lần side effect đã gọi |
| Header `x-death` | Lịch sử các lần dead-letter | Không phải retry counter toàn cục |
| `attemptsUsed` trong DB | Ứng dụng nghiệp vụ | Có thể khác số deliveries khi crash |
| Consumer `redelivered` | Cờ delivery từ broker | Không biết chính xác bao nhiêu lần |

**Ví dụ bất đồng:** một handler bắt đầu transaction rồi process crash. Broker redeliver, quorum delivery count có thể thay đổi, nhưng ứng dụng chưa commit lần business attempt ấy. Ngược lại, một handler tự thử HTTP ba lần trong cùng delivery nhưng broker chỉ thấy một delivery. Vì thế, dùng **delivery-limit như “vòng chặn cuối”**, còn logic dừng theo deadline/side-effect contract vẫn do ứng dụng thực hiện.

**At-least-once DLX trên quorum queue** có các điều kiện riêng (source quorum, strategy/overflow phù hợp, target route/quorum khả dụng); khi target không sẵn sàng, message chờ dead-letter có thể tiếp tục chiếm nguồn lực source. Điều này phải được giám sát để retry không biến thành cạn disk/quorum của cluster.

## 10. Tính toán rủi ro retry amplification

Giả sử hệ thống nhận 1.000 event/s. Một phần lỗi tạm tạo trung bình **3 handler attempts** cho mỗi event lỗi. Nếu tỷ lệ lỗi là 20%, tải handler ước tính:

\[
R_{\mathrm{handler}} =
R_{\mathrm{new}} \big[(1-p) + p \times \bar{a}_{\mathrm{failed}}\big]
\]

Với \(R_{\mathrm{new}}=1000\), \(p=0.2\), \(\bar{a}_{\mathrm{failed}}=3\):

```text
800 event/s × 1 attempt  = 800 handler calls/s
200 event/s × 3 attempts = 600 handler calls/s
Tổng                    = 1400 handler calls/s
```

Retry làm tải **tăng 40%** so với chỉ xử lý mỗi event một lần, chưa tính publisher/queue/DLQ I/O và nested HTTP retries. Nếu downstream đã quá tải vì 1.000 requests/s, gửi thêm 400 attempts/s có thể làm sự cố kéo dài.

### Backpressure phải đặt trước retry scheduling

- Đặt **retry rate cap** và quota ưu tiên traffic mới theo nghiệp vụ.
- Cắt **circuit** khi downstream không phục vụ thay vì cho mọi event retry ngay.
- Dùng exponential backoff + jitter để phân tán.
- Đặt max pending retry jobs/bytes và oldest pending age alert.
- Khi retry store đầy, **tạm dừng intake hoặc chuyển trạng thái cần can thiệp**, không drop những event đã được cam kết nhận.
- Không tăng consumer concurrency chỉ để “thoát backlog” nếu bottleneck là database/HTTP.

Một DLQ có retention dài không giải quyết vô hạn backlog: dữ liệu lỗi tiếp tục chiếm disk/replication, và re-drive hàng loạt có thể tái tạo tải gấp nhiều lần.

## 11. Java client: topology có tuyến retry và tuyến lỗi cuối

Ví dụ dưới đây dùng **vhost test `/retry-lab`**. Publish ban đầu đi vào `billing.work`; khi lỗi tạm, application publish sang `billing.retry.exchange`; queue `billing.retry.10s` hết TTL rồi dead-letter trở lại `billing.events`; khi lỗi cuối, consumer reject không requeue và DLX của source queue định tuyến tới `billing.failed`.

```mermaid
flowchart TB
    P["Publisher"] --> EX["billing.events<br/>direct"]
    EX -->|"invoice.create"| W["billing.work<br/>durable"]
    W --> C{"Handler + retry policy"}
    C -->|Success| ACK["Business commit → ACK"]
    C -->|"Transient + còn budget<br/>publish retry + confirm"| RX["billing.retry.exchange"]
    RX -->|"retry.10s"| RQ["billing.retry.10s<br/>TTL=10s"]
    RQ -->|"expired; DLX=billing.events<br/>DLRK=invoice.create"| EX
    C -->|"Permanent/exhausted<br/>reject requeue=false"| DLX["billing.dlx"]
    DLX -->|"billing.failed"| F["billing.failed<br/>DLQ"]
    F --> TRIAGE["Triage/quarantine owner"]
```

### 11.1. Provision Java cho môi trường lab

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class RetryTopologyLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/retry-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                     factory.newConnection("retry-topology-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "billing.events", BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    "billing.retry.exchange", BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    "billing.dlx", BuiltinExchangeType.DIRECT, true);

            // Tạo DLQ trước khi source có thể dead-letter.
            channel.queueDeclare("billing.failed", true, false, false, null);
            channel.queueBind(
                    "billing.failed", "billing.dlx", "billing.failed");

            Map<String, Object> retryArgs = Map.of(
                    "x-message-ttl", 10_000,
                    "x-dead-letter-exchange", "billing.events",
                    "x-dead-letter-routing-key", "invoice.create");
            channel.queueDeclare(
                    "billing.retry.10s", true, false, false, retryArgs);
            channel.queueBind(
                    "billing.retry.10s", "billing.retry.exchange", "retry.10s");

            Map<String, Object> workArgs = Map.of(
                    "x-dead-letter-exchange", "billing.dlx",
                    "x-dead-letter-routing-key", "billing.failed");
            channel.queueDeclare(
                    "billing.work", true, false, false, workArgs);
            channel.queueBind(
                    "billing.work", "billing.events", "invoice.create");
        }
    }
}
```

**Điều kiện chạy:** tạo vhost `/retry-lab`, dùng user có quyền configure/read/write phù hợp và không có tài nguyên cùng tên với arguments xung đột. Chỉ dùng trên broker development/test. Trong production thường ưu tiên **policies để quản lý DLX/TTL/limits** khi platform sở hữu topology, thay vì hardcode queue arguments; cần kiểm tra precedence và ownership.

### 11.2. Vì sao một retry queue 10 giây chưa phải exponential backoff?

Topology này dùng **delay cố định 10 giây**. Để thực hiện lịch `2s → 4s → 8s → 16s`, có thể:

- Tạo **nhiều delay queues cố định** và định tuyến theo bucket, chấp nhận độ phân giải delay.
- Dùng **durable scheduler/job store** với `nextAttemptAt` để phát đúng kỳ vào work exchange.
- Sử dụng cơ chế delayed delivery được tổ chức vận hành hỗ trợ và kiểm thử, không mặc định mọi RabbitMQ đều có plugin tương ứng.

Không nên đưa nhiều **per-message expirations** khác nhau vào một queue rồi hứa delay sẽ chính xác và độc lập hoàn toàn. Việc hết hạn chịu ảnh hưởng cơ chế loại message của queue.

### 11.3. Đặt DLQ terminal bằng DLX có giới hạn độ tin cậy

Khi consumer `basicReject(requeue=false)`, source queue sử dụng DLX. Đây là mẫu dễ học nhưng **dead-lettering mặc định không đồng nghĩa một publisher-confirmed handoff end-to-end**. Nếu message không được phép mất, cân nhắc:

1. Source quorum queue hỗ trợ **at-least-once dead-lettering** với các điều kiện version/strategy/overflow phù hợp.
2. Durable **error case store** ghi terminal record theo `eventId` trước ACK.
3. Ứng dụng chủ động publish terminal error event với publisher confirms/returns rồi ACK nguồn, chấp nhận cửa sổ duplicate và thiết kế idempotency.

Luôn kiểm DLX tồn tại, DLRK khớp binding và DLQ sẵn sàng. **ACK ban đầu của publisher không chứng minh DLQ đã nhận message sau khi consumer lỗi.**

## 12. Java: xây bộ quyết định retry với điểm dừng rõ ràng

Thay vì để policy rải rác trong nhiều `catch`, tập trung quyết định thành một thành phần có thể kiểm thử độc lập:

```java
import java.time.Duration;
import java.time.Instant;

enum FailureKind {
    TRANSIENT, RATE_LIMITED, PERMANENT, AMBIGUOUS, ORDERING_GAP
}

enum RetryAction {
    SCHEDULE_RETRY, STOP_FINAL, RECONCILE, HOLD_FOR_SEQUENCE
}

record RetryContext(
        String eventId,
        int attemptsUsed,
        int maxAttempts,
        Instant deadline,
        boolean businessStillValid,
        boolean retryCapacityAvailable) {}

record RetryDecision(
        RetryAction action,
        String reason,
        Instant nextAttemptAt) {}

final class RetryPolicy {
    static RetryDecision onFailure(
            RetryContext ctx,
            FailureKind kind,
            Instant now,
            Duration delay) {

        if (kind == FailureKind.AMBIGUOUS) {
            return new RetryDecision(
                    RetryAction.RECONCILE, "side-effect-unknown", null);
        }
        if (kind == FailureKind.ORDERING_GAP) {
            return new RetryDecision(
                    RetryAction.HOLD_FOR_SEQUENCE, "missing-version", null);
        }
        if (kind == FailureKind.PERMANENT) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "non-retryable", null);
        }
        if (!ctx.businessStillValid()) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "business-expired", null);
        }
        if (ctx.attemptsUsed() >= ctx.maxAttempts()) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "attempt-budget-exhausted", null);
        }
        if (!now.isBefore(ctx.deadline())) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "retry-deadline-expired", null);
        }
        if (!ctx.retryCapacityAvailable()) {
            // Pause/reconcile; tuyệt đối không xóa dữ liệu đã nhận.
            return new RetryDecision(
                    RetryAction.RECONCILE, "retry-store-capacity-exhausted", null);
        }

        Instant next = now.plus(delay);
        if (!next.isBefore(ctx.deadline())) {
            return new RetryDecision(
                    RetryAction.STOP_FINAL, "no-time-for-next-attempt", null);
        }
        return new RetryDecision(
                RetryAction.SCHEDULE_RETRY, "transient-error", next);
    }
}
```

Đây là **logic ra quyết định**, không phải một consumer hoàn chỉnh. `attemptsUsed` phải đến từ **nguồn bền vững có cập nhật atomic**; `deadline` do nghiệp vụ định nghĩa; `FailureKind` được classifier cung cấp; `delay` được tính từ backoff/jitter hoặc `Retry-After`.

**Phân biệt thêm:** trong mã demo, `RECONCILE` được dùng cho cả kết quả side effect không rõ và capacity đã đầy. Triển khai thực nên tách hai action `RECONCILE_UNKNOWN` và `PAUSE_CAPACITY`; cả hai **không được ACK nguồn nếu chưa có durable handoff**.

### 12.1. Bảng test off-by-one và dừng

| `attemptsUsed` sau lần lỗi | `maxAttempts` | Failure kind | Deadline | Kết quả |
| ---: | ---: | --- | --- | --- |
| 1 | 5 | Transient | Còn thời gian | `SCHEDULE_RETRY` |
| 4 | 5 | Transient | Còn thời gian | `SCHEDULE_RETRY` (lần 5 cuối) |
| 5 | 5 | Transient | Còn thời gian | `STOP_FINAL` |
| 1 | 5 | Permanent | Còn thời gian | `STOP_FINAL` ngay |
| 2 | 5 | Ambiguous | Còn thời gian | `RECONCILE` trước khi thử lại side effect |
| 2 | 5 | Ordering gap | Còn thời gian | `HOLD_FOR_SEQUENCE` |
| 2 | 5 | Transient | Deadline đã quá | `STOP_FINAL` |
| 2 | 5 | Transient | Retry store hết quota | Pause/reconcile, **không ACK/drop** |

### 12.2. Mỗi action cần handoff bền vững

| Action | Hành động cần hoàn tất | Khi nào ACK delivery nguồn? |
| --- | --- | --- |
| `SUCCESS` | Commit transaction/idempotency marker | Sau commit |
| `SCHEDULE_RETRY` | Commit scheduler job hoặc publish retry + confirm/return | Sau handoff |
| `STOP_FINAL` | Lưu terminal error case hoặc chuyển DLQ theo hợp đồng | Sau handoff |
| `RECONCILE` | Lưu pending/unknown case cho worker đối soát | Sau durable handoff; nếu không có thì giữ delivery |
| `HOLD_FOR_SEQUENCE` | Lưu event vào durable inbox theo key/version | Sau durable inbox commit |

Không dùng `finally { channel.basicAck(tag,false); }` cho mọi nhánh. Nó có thể ACK source trước lúc retry/quarantine được lưu, khiến event mất khi process chết.

## 13. Atomic attempt tracking và rào chắn xử lý song song

Hai consumer có thể nhận **hai bản sao cùng `eventId`** vì publisher retry sau timeout hoặc delivery bị redeliver. Nếu cả hai cùng đọc `attemptsUsed=4`, cả hai có thể nghĩ mình có quyền chạy attempt số 5. Muốn giới hạn số lần thực thi có ý nghĩa, state cần được cập nhật có **transaction/locking**.

### 13.1. Bảng trạng thái minh họa

```sql
CREATE TABLE retry_jobs (
    event_id          VARCHAR(120) PRIMARY KEY,
    status            VARCHAR(40) NOT NULL,
    attempts_used     INTEGER NOT NULL DEFAULT 0,
    max_attempts      INTEGER NOT NULL,
    first_attempt_at  TIMESTAMPTZ,
    deadline_at       TIMESTAMPTZ NOT NULL,
    next_attempt_at   TIMESTAMPTZ,
    lease_owner       VARCHAR(120),
    lease_until       TIMESTAMPTZ,
    claim_generation  BIGINT NOT NULL DEFAULT 0,
    last_error_code   VARCHAR(100),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (attempts_used >= 0),
    CHECK (max_attempts >= 1)
);
```

Đây là **lược đồ minh họa PostgreSQL**, không phải bảng RabbitMQ tự tạo. Ứng dụng thực cần indexes, partition/retention, constraints, security và phương án migration thích hợp.

### 13.2. Claim attempt theo transaction

```sql
-- :event_id, :worker_id là bind parameters.
BEGIN;

UPDATE retry_jobs
SET attempts_used = attempts_used + 1,
    status = 'PROCESSING',
    lease_owner = :worker_id,
    lease_until = now() + INTERVAL '30 seconds',
    first_attempt_at = COALESCE(first_attempt_at, now()),
    claim_generation = claim_generation + 1,
    updated_at = now()
WHERE event_id = :event_id
  AND attempts_used < max_attempts
  AND deadline_at > now()
  AND (
      status IN ('PENDING', 'RETRY_READY')
      OR (status = 'PROCESSING' AND lease_until < now())
  )
RETURNING event_id, attempts_used, claim_generation, deadline_at;

COMMIT;
```

Nếu `UPDATE ... RETURNING` trả **0 rows**, worker **không được chạy handler** như thể đã claim. Nó cần đọc trạng thái để biết event đã completed, đang được worker khác giữ lease, chưa đến `nextAttemptAt`, hết deadline hay hết budget.

**Thành phần còn cần bổ sung:** predicate `next_attempt_at <= now()`/`NULL` phù hợp với scheduler, các status transitions hợp lệ, thời hạn retry store, và transaction để commit business result riêng. SQL này minh họa **atomic claim**, không phải một hệ thống scheduler hoàn chỉnh.

### 13.3. Attempt được tính tại thời điểm nào?

Trong mẫu SQL, attempt được tính **khi claim thành công**, không phải khi downstream gọi xong. Nếu JVM chết ngay sau claim, counter đã tăng dù handler chưa chạy. Đây là lựa chọn safety/liveness rõ ràng:

- Đếm ở lúc **claim** giúp tránh nhiều worker cùng vượt budget khi xử lý đồng thời.
- Đếm ở lúc **handler hoàn tất** có thể làm nhiều execution trước crash không được ghi lại, vượt số physical attempts.
- Không thể đạt đồng thời “số side effects luôn đúng tuyệt đối” và “không bao giờ mất một attempt” qua mọi lỗi mạng mà không có giao thức idempotency/reconciliation với hệ thống đích.

Khi tác vụ có thanh toán, dùng **business idempotency key** và khả năng tra cứu trạng thái bên thanh toán. Attempt budget trong DB không thể một mình ngăn API bên ngoài thực hiện trùng nếu worker cũ chưa dừng.

### 13.4. Lease/epoch ngăn stale worker ghi đè

```text
evt-42 generation=18 leased to worker-A
lease expired
evt-42 generation=19 leased to worker-B

worker-A ghi kết quả với generation=18 → UPDATE 0 rows, phải dừng
worker-B ghi kết quả với generation=19 → được cập nhật nếu còn owner
```

Nên có **fencing token/claim generation** trên câu lệnh cập nhật trạng thái. Nếu có external side effect, fencing trong DB **không tự bảo vệ** API ngoài DB; dùng thêm idempotency key và reconciliation.

### 13.5. Các counter cần giám sát riêng

- `business_attempts_used`: số lần nghiệp vụ đã bắt đầu theo contract.
- `broker_delivery_count`: số delivery/redelivery quan sát được, khác business attempts.
- `http_attempts_total`: số request thực sự gọi downstream (gồm nested retry).
- `publisher_attempts_total`: số lần relay publish/re-publish vào RabbitMQ.
- `retry_scheduled_total`, `retry_exhausted_total`, `manual_redrive_total`: các loại workflow riêng.

Không dùng một biến tên `retryCount` cho tất cả các tầng, bởi nó dễ dẫn tới cả **quá ít retries hữu ích** lẫn **vòng retry không có điểm dừng**.

## 14. Java client: handoff retry có publisher confirm trước ACK nguồn

Khi cần delay dài, consumer nên **chuyển message sang retry lane** rồi ACK delivery nguồn thay vì `Thread.sleep()` rất lâu. Tuy nhiên, đây là **hai thao tác không nguyên tử**: một lần publish mới và một lần ACK delivery cũ. Phải giải quyết cửa sổ lỗi.

### 14.1. Trình tự cần bảo vệ

```mermaid
sequenceDiagram
    participant W as billing.work
    participant C as Java consumer
    participant RS as Retry state store
    participant RX as billing.retry.exchange
    participant RQ as billing.retry.10s
    W-->>C: Deliver evt-42, tag=11
    C->>RS: Claim business attempt atomically
    RS-->>C: attempt 2 / max 5
    C->>C: Handler lỗi tạm
    C->>RS: Đặt next attempt / ghi intent retry
    C->>RX: Publish persistent retry(evt-42)
    RX->>RQ: Route theo retry.10s
    RX-->>C: Publisher confirm ACK
    Note over C: Kiểm mandatory return/binding
    C->>W: Consumer basicAck(tag=11)
    Note over C: Nếu ACK W mất thì có thể duplicate
```

Mẫu này cần:

1. **Hai channel khác nhau cho publisher và consumer** (và có thể hai physical connections nếu muốn tránh blocked publishing làm ACK consumer cũng bị ảnh hưởng).
2. `mandatory=true` và callback return để phát hiện message hoàn toàn unroutable.
3. `confirmSelect` rồi chờ publisher confirms (hoặc correlated asynchronous confirms).
4. Message `deliveryMode=2` vào retry queue durable phù hợp.
5. `eventId` ổn định, attempt/generation ID riêng để đối soát.
6. Khi outcome publish chưa rõ, **không ACK source như thể retry đã được lưu**; xử lý duplicate khi redelivery.
7. Không dùng infinite wait: deadline hữu hạn và backpressure khi broker `connection.blocked`.

### 14.2. Helper Java gửi một message retry tại một thời điểm

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ConfirmedRetryPublisher {
    private final Channel publisherChannel; // một owner thread trong demo

    public ConfirmedRetryPublisher(Channel channel) throws IOException {
        this.publisherChannel = channel;
        channel.confirmSelect();
    }

    // Một publish outstanding trên channel trong đoạn demo này.
    public synchronized void publishRetry(
            String eventId,
            byte[] body,
            int nextBusinessAttempt)
            throws IOException, InterruptedException, TimeoutException {

        AtomicBoolean wasReturned = new AtomicBoolean(false);

        com.rabbitmq.client.ReturnListener returnListener =
                (code, text, exchange, key, props, returnedBody) -> {
                    wasReturned.set(true);
                };
        publisherChannel.addReturnListener(returnListener);
        try {
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .headers(Map.of(
                                    "x-app-next-attempt", nextBusinessAttempt))
                            .build();

            publisherChannel.basicPublish(
                    "billing.retry.exchange",
                    "retry.10s",
                    true, // mandatory
                    properties,
                    body);

            publisherChannel.waitForConfirmsOrDie(10_000);
            if (wasReturned.get()) {
                throw new IOException(
                        "Retry publish was unroutable for " + eventId);
            }
        } finally {
            publisherChannel.removeReturnListener(returnListener);
        }
    }
}
```

**Đây là đoạn lab minh họa**, dùng **một channel với đúng một publish outstanding** do một owner thread sở hữu. Trong production:

- Listener có thể chạy trên thread khác; việc đăng ký/hủy listener động chỉ đơn giản để trình bày. Nên có một bộ callback/correlation theo publish sequence/attempt ID thay vì thay listener cho mỗi publish.
- `x-app-next-attempt` do ứng dụng tạo, **không phải header đếm số lần retry mà RabbitMQ tự cập nhật**. Không tin header từ publisher không xác thực; business budget nằm trong durable store.
- Nếu `waitForConfirmsOrDie` timeout hoặc connection chết, publish có thể đã tới broker; không reuse channel/generation với outcome mơ hồ mà không xử lý session recovery.
- Callback `basic.return` cần được tương quan đúng trong mô hình nhiều message in-flight; ví dụ một message không áp dụng nguyên xi cho high throughput.
- Không copy nguyên bộ `x-death` hoặc `expiration` từ message cũ sang retry publish mới mà không kiểm policy; chúng có semantics thuộc broker/source queue.

### 14.3. Quyết định ACK theo outcome

```java
// PSEUDOCODE có các service nghiệp vụ không được định nghĩa ở đây:
void handle(Delivery sourceDelivery) throws Exception {
    String eventId = sourceDelivery.getProperties().getMessageId();
    long tag = sourceDelivery.getEnvelope().getDeliveryTag();

    // Bắt đầu business attempt qua DB claim có fencing.
    AttemptLease lease = retryStore.claim(eventId);

    try {
        businessService.processOnce(eventId, sourceDelivery.getBody());
        retryStore.completeSuccess(lease);
        sourceChannel.basicAck(tag, false);
    } catch (PermanentBusinessException ex) {
        retryStore.recordTerminalCase(lease, ex);
        // Chỉ ACK khi terminal case đã commit bền vững.
        sourceChannel.basicAck(tag, false);
    } catch (RetryableBusinessException ex) {
        RetryDecision decision = policy.evaluate(lease, ex);
        if (decision.shouldStop()) {
            retryStore.recordTerminalCase(lease, ex);
            sourceChannel.basicAck(tag, false);
        } else {
            retryStore.recordRetryIntent(lease, decision.nextAt());
            retryPublisher.publishRetry(
                    eventId, sourceDelivery.getBody(), lease.attempt() + 1);
            retryStore.markRetryPublished(lease);
            sourceChannel.basicAck(tag, false);
        }
    }
}
```

`Delivery`, `AttemptLease`, `retryStore`, `policy`, `businessService` và các exception trên là **hợp đồng minh họa cần tự cài đặt**, không phải một class copy-paste chạy độc lập. Trong thực tế phải xử lý các lỗi xảy ra *trong chính* `recordRetryIntent`, `markRetryPublished`, publish confirm và ACK. Nếu một lời gọi thất bại trước ACK, cần để broker redeliver hoặc giữ nguồn công việc bền vững, với quy tắc dedupe/lease tránh hai worker xử lý cùng `eventId`.

**Cửa sổ duplicate cốt lõi:**

```text
T0  Publish retry evt-42 thành công, broker ACK publisher confirm.
T1  JVM crash trước khi source basicAck.
T2  RabbitMQ redeliver source evt-42.
T3  Retry queue vẫn có một bản sao của evt-42.
```

Do đó, không hứa “đúng một bản sao message” nhờ publisher confirms. Dùng **idempotent consumer**, durable retry state, idempotent scheduling và **business effect invariant**.

## 15. Spring AMQP: retry tại listener với số lần hữu hạn

Spring AMQP cung cấp retry interceptors cho listener containers thông qua **Spring Retry**. Để tránh retry vô hạn, phải cấu hình số lần hữu hạn và **recoverer** rõ ràng sau khi hết budget.

### 15.1. Ví dụ stateless local retry tối đa ba attempts

```java
import org.aopalliance.aop.Advice;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BoundedRabbitListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory billingListenerFactory(
            ConnectionFactory connectionFactory) {

        Advice retryAdvice = RetryInterceptorBuilder.stateless()
                .maxAttempts(3) // gồm lần thử đầu tiên
                .backOffOptions(1_000, 2.0, 5_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setAdviceChain(retryAdvice);
        return factory;
    }
}
```

Với một delivery, listener được thử theo chính sách của interceptor; sau khi hết `maxAttempts`, `RejectAndDontRequeueRecoverer` yêu cầu **reject không requeue** theo cơ chế Spring phù hợp để broker có thể dead-letter message nếu source queue đã cấu hình DLX.

**Chú ý:**

- Đây là **local retry**: handler và delivery thường được giữ trong quá trình sleep/backoff. Không dùng làm scheduler chờ hàng giờ.
- Cấu hình trên **không phân loại rõ permanent vs transient**, vì nó retry theo exception được advice xử lý. Production nên dùng classifier/policy phù hợp, và có tuyến skip cho lỗi permanent hoặc `UNKNOWN`; không để payment timeout đi theo một retry mặc định mù.
- `maxAttempts(3)` của ví dụ có nghĩa **tối đa ba invocation trong interceptor**, không bao gồm mọi lần broker redeliver/new delivery hoặc nested HTTP retry.
- `RejectAndDontRequeueRecoverer` và Spring container handling không bảo đảm DLX/DLQ đích đã giữ message; kiểm routing và DLQ retention.
- Import/API phụ thuộc phiên bản Spring AMQP/Spring Retry đang dùng; xác minh trên dependency thực tế.

### 15.2. Listener có business transaction và idempotency

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class BillingListener {
    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "billing.work",
            containerFactory = "billingListenerFactory")
    public void onMessage(BillingEvent event) {
        // Business transaction / unique eventId phải diễn ra trước ACK.
        service.createInvoiceOnce(
                event.eventId(), event.orderId());
    }
}
```

`BillingEvent`, `BillingService` là các kiểu nghiệp vụ **chưa được định nghĩa**. Mã giả định converter/schema phù hợp, service commit transaction và consumer có idempotency theo `eventId`. Với Spring `AcknowledgeMode.AUTO`, container ACK khi listener/advice trả về thành công; **khác** AMQP `autoAck=true`. Không tự gọi `basicAck` khi container vẫn sở hữu ACK ở chế độ AUTO.

### 15.3. Bẫy cấu hình retry hai tầng

Nếu có local retry interceptor `maxAttempts(3)` nhưng sau khi hết lần nó **requeue=true** và broker giao lại vô hạn, tổng attempts không còn giới hạn. Tương tự, nếu local interceptor 3 attempts rồi dead-letter tới retry queue trở về source 5 vòng, tổng số lần gọi handler có thể cao hơn `3`.

Để có **budget end-to-end**:

1. Chọn một tầng chịu trách nhiệm số `businessAttemptsUsed` (thường DB/retry workflow).
2. Dùng local retry ít lần khi phù hợp, coi đó là **nội bộ một attempt nghiệp vụ** *hoặc* cộng nó vào budget; phải định nghĩa rõ.
3. Kết thúc bằng **recoverer/quarantine** có chủ đích, không requeue nóng.
4. Nếu dùng broker-delay retries, đánh dấu attempt/nextAttemptAt bền vững theo `eventId`.
5. Test một poison message và xác minh nó **không quay lại work queue vô hạn**.

### 15.4. Spring recoverer khác nhau ở đâu?

| Cơ chế | Hành vi mong muốn | Lưu ý |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Hết attempts → từ chối delivery không requeue | Source DLX quyết định có tới DLQ không |
| `RepublishMessageRecoverer` | Hết attempts → ứng dụng republish message lỗi sang error exchange | Handoff mới; cân nhắc confirm/return và duplicate |
| Custom `MessageRecoverer` | Phân loại và lưu case/retry intent theo nghiệp vụ | Phải bảo đảm durable handoff/exception semantics |
| `defaultRequeueRejected=false` ở container | Lỗi bị reject thay vì requeue theo cơ chế container | Nếu bật chung cho mọi lỗi, có thể đẩy lỗi transient vào DLQ quá sớm |

Không coi mọi `MessageRecoverer` đồng nghĩa “đã chuyển data an toàn tới DLQ”. Nếu recoverer republish mà không có xác nhận, process/broker lỗi giữa republish và ACK có thể gây mất hoặc duplicate; với dữ liệu quan trọng, dùng recovery workflow có durable store và publisher confirm/return.

## 16. Transactional outbox, durable inbox và idempotent consumer

Một RabbitMQ retry workflow liên quan **ít nhất ba hệ thống trạng thái**: nơi phát event, broker/queues và nơi thực thi side effect. Không có một AMQP ACK hay cờ durability nào biến ba bên thành một transaction phân tán duy nhất.

### 16.1. Publisher outbox giải quyết mất sự kiện sau DB commit

```mermaid
sequenceDiagram
    participant A as Order API
    participant DB as Orders DB + outbox
    participant R as Outbox relay
    participant MQ as RabbitMQ
    A->>DB: Transaction: order PAID + outbox(evt-42)
    DB-->>A: COMMIT OK
    R->>DB: Claim evt-42
    R->>MQ: Persistent publish evt-42
    MQ-->>R: Publisher confirm ACK
    R->>DB: Mark broker-confirmed
```

Outbox bảo vệ **ý định phát message** sau business commit, nhưng relay vẫn có thể crash **sau broker confirm trước DB update** và phát lại cùng `eventId`. Consumer phải idempotent.

### 16.2. Durable inbox giữ event khi chưa thể xử lý

Consumer có thể gặp **ordering gap**, downstream không khả dụng kéo dài hoặc cần manual review. Thay vì giữ delivery unacked trong RAM/threads hàng giờ:

```text
RabbitMQ delivery
   ↓
DB transaction:
  - insert inbox(eventId, businessKey, status=WAITING_RETRY)
  - persist retry policy, attemptsUsed, deadline, nextAttemptAt
  - deduplicate bằng unique eventId + consumerGroup
   ↓
COMMIT
   ↓
Consumer ACK delivery
   ↓
Retry scheduler process inbox sau deadline/backoff
```

Sau durable handoff, ACK nguồn là hợp lệ theo thiết kế vì **trách nhiệm chưa hoàn tất chuyển từ RabbitMQ sang DB inbox**. Nếu JVM crash, scheduler vẫn có thể tiếp tục. Cần quota, retention và recovery plan cho inbox; database không phải queue vô hạn.

### 16.3. Đặt idempotency trong transaction nghiệp vụ

Ví dụ PostgreSQL:

```sql
-- Unique constraint trên (consumer_group, event_id).
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('billing', :event_id)
ON CONFLICT (consumer_group, event_id) DO NOTHING
RETURNING event_id;

-- Chỉ tạo invoice nếu INSERT vừa tạo row mới.
-- Cùng transaction:
--   validate business state
--   INSERT invoice với unique business key
--   UPDATE projection/status

COMMIT;
-- Sau COMMIT, ACK delivery RabbitMQ.
```

Không được insert `processed_events` trong transaction độc lập rồi thực hiện invoice sau đó: crash giữa hai transaction có thể khiến event bị coi **đã xử lý** khi hóa đơn chưa tồn tại. Với side effects ngoài database, cân nhắc external idempotency key/status API và saga/reconciliation.

### 16.4. Ba trạng thái cần tách khi API trả lời người dùng

```text
ACCEPTED          : yêu cầu đã được nhận bền vững (ví dụ DB/outbox commit)
BROKER_CONFIRMED  : broker xác nhận publish theo semantics queue
BUSINESS_COMPLETED: effect của consumer đã commit và được đối soát
```

Retry message có thể đã được broker confirm nhiều lần trong khi **business vẫn pending/FAILED_FINAL**. Không cập nhật `BUSINESS_COMPLETED` chỉ vì RabbitMQ queue ready giảm hoặc một message đã được chuyển vào DLQ.

## 17. Khi lỗi mơ hồ: dừng retry và đối soát trước

Lỗi đáng lo nhất không phải luôn là HTTP 500 rõ ràng, mà là **timeout sau khi đã gửi side effect**. Ví dụ:

```mermaid
sequenceDiagram
    participant B as Billing consumer
    participant PG as Payment gateway
    participant DB as Billing DB
    B->>PG: Capture payment (idempotencyKey=ord-42)
    PG->>PG: Thực hiện capture thành công
    Note over B,PG: HTTP response bị mất / timeout
    B->>DB: Mark state UNKNOWN + pending reconciliation
    Note over B: Không gửi capture mới bằng key khác
    B->>PG: Query status by idempotencyKey/orderRef
    PG-->>B: CAPTURED
    B->>DB: Commit completed without recapturing
```

Nếu retry mù bằng một request ID mới, có thể thu tiền hai lần. Vì vậy `AMBIGUOUS` đi sang **`RECONCILE`**, không sang `SCHEDULE_RETRY` trực tiếp. Khi có bằng chứng gateway chưa nhận hoặc idempotency key chống trùng theo hợp đồng provider, hệ thống mới quyết định thử lại hợp lệ.

### Có thể coi timeout publisher cũng là UNKNOWN

Nếu publisher gửi RabbitMQ message rồi mất kết nối trước confirm, broker **có thể đã nhận**; retry cùng `eventId` có thể tạo duplicate delivery. Đây là `PUBLISH_UNKNOWN`, khác `BUSINESS_UNKNOWN` do tác vụ bên ngoài. **Hai loại UNKNOWN cần đối soát khác nhau**:

| Trạng thái chưa rõ | Điều chưa biết | Cách hạn chế tác hại |
| --- | --- | --- |
| `PUBLISH_UNKNOWN` | Broker đã nhận publish chưa | Outbox replay cùng `eventId`, consumer idempotent |
| `BUSINESS_UNKNOWN` | Downstream side effect đã xảy ra chưa | Idempotency key/status API, reconciliation |
| `RETRY_HANDOFF_UNKNOWN` | Retry message đã vào retry lane chưa | Giữ nguồn/inbox; correlation/confirm và idempotent schedule |
| `TERMINAL_HANDOFF_UNKNOWN` | Error case/DLQ đã giữ message chưa | Kiểm durable case/target; không ACK mất dữ liệu |

Đặt một deadline cho quá trình **reconciliation**; nếu không thể chứng minh kết quả, giữ trong manual review/quarantine kèm owner và escalation chứ không cứ gọi API lặp vô hạn.

## 18. Retry và thứ tự xử lý theo business key

Trong một queue chứa các event `order-42 v1 → v2 → v3`, nếu v2 lỗi và chuyển qua **retry queue TTL 30 giây**, v3 có thể được xử lý **trước** khi v2 trở lại.

```text
billing.work:
  order-42 v1  → processed
  order-42 v2  → retry.delay (waiting)
  order-42 v3  → handler sees immediately
```

**SAC (Single Active Consumer) và `prefetch=1` không tự giải quyết vấn đề** nếu v2 đã rời source queue. Retry policy cần xác định **ordering scope**:

1. Gắn `aggregateId` và `version` từ nguồn sự thật.
2. Chỉ cho commit version N+1 nếu version N đã hoàn tất hoặc được bù trừ theo contract.
3. Nếu gặp gap, chuyển event tới **durable inbox/hold store** để không giữ delivery unacked vô hạn.
4. Dùng partition theo `orderId` nếu cần tăng throughput mà vẫn giữ per-key serialization.
5. Khi re-drive DLQ, không áp version cũ lên trạng thái mới rồi ghi lùi dữ liệu.

### Không dừng toàn hệ thống vì một poison key

Nếu một key A bị lỗi vĩnh viễn, có thể giữ chuỗi của A để triage, nhưng keys B/C độc lập cần tiến triển theo mô hình đã chọn. Để tránh **head-of-line blocking**, thiết kế per-key hold/partition, queue lane riêng hoặc workflow state machine. Không biến một poison message thành vòng requeue giữ tất cả consumer workers.

## 19. Retry, giới hạn tải và sự cố `connection.blocked`

Khi RabbitMQ phát **memory/disk resource alarm**, publishing connections có thể bị chặn. Nếu mọi consumer lỗi lập tức republish sang retry exchange, số in-flight confirms, threads chờ và outbox pending có thể tăng không kiểm soát.

### Phản ứng hợp lý khi broker bị block

- Đặt **publishing gate** `PAUSED` hoặc giảm tốc khi có `connection.blocked`, confirm latency cao hay queue age vượt ngưỡng.
- Không nhận thêm công việc vào `LinkedBlockingQueue` không giới hạn; dùng **bounded buffers theo count/bytes**.
- Giữ công việc chưa gửi trong **outbox/inbox bền vững có quota**; khi hết quota, giảm admission upstream/429/503 thay vì hứa nhận vô hạn.
- Không retry publish trong callback blocked và không mở connection mới liên tục để né alarm.
- Tách publishing connection khỏi consuming connection nếu một service vừa consume vừa publish để giảm vòng chờ khi broker block publisher.
- Chỉ tăng lại retry throughput theo **rate ramp-up + jitter** sau unblocked, có theo dõi consumer capacity.

`connection.unblocked` không chứng minh **broker có capacity vô hạn** hoặc consumer đã xử lý xong backlog. Nếu throughput nguồn vẫn lớn hơn khả năng xử lý, retry storm sẽ tái diễn dù toàn bộ message đều persistent/durable.

### Retry storm amplification và queue budgets

| Tầng | Giới hạn cần có | Nếu vượt |
| --- | --- | --- |
| In-process local retry | Tối đa attempts/time/threads đang chờ | Kết thúc local retry, handoff bền vững |
| Retry scheduler | Pending count/bytes, concurrency, due jobs/s | Pause admission, ưu tiên theo nghiệp vụ |
| RabbitMQ retry queue | TTL/retention/maxlen được phê duyệt | Cảnh báo, không âm thầm drop dữ liệu quan trọng |
| Publisher | Confirm in-flight count/bytes và timeout | `UNKNOWN`, backoff và recovery |
| Consumer | Prefetch, worker concurrency, external rate limit | Giảm nhận việc mới / circuit |
| DLQ/quarantine | Oldest case age, quota và owner xử lý | Manual escalation, tăng capacity có kiểm soát |

Phải **chọn loại lỗi có thể drop** theo hợp đồng trước khi dùng queue overflow `drop-head` hoặc TTL ngắn, không để broker tự quyết định giá trị nghiệp vụ của một event.

## 20. Observability: giám sát để chứng minh retry thực sự dừng

Một dashboard chỉ có `queue ready`, `queue unacked` và `DLQ depth` không đủ chứng minh số lần xử lý đã được giới hạn. Cần metrics **theo từng tầng**, đặc biệt là **retries attempted, exhausted, delayed, terminal cases và business completion**.

### 20.1. Tín hiệu tối thiểu

| Tầng | Metric/log cần có | Câu hỏi |
| --- | --- | --- |
| Business event | `eventId`, `consumerGroup`, status, `maxAttempts` | Event này hiện ở bước nào? |
| Attempt state | Attempts used, attempt started/finished, claim generation | Có vượt budget không? |
| Error classification | Transient/permanent/ambiguous/order-gap và error code | Vì sao có hoặc không retry? |
| Scheduler | Pending retry jobs, due jobs, oldest due age | Có retry bị kẹt quá hạn không? |
| Backoff | Scheduled vs actual retry time | Delay/jitter có được thực thi không? |
| Broker | Ready, unacked, deliver/redeliver rates | Broker đang giao công việc ra sao? |
| Publisher | Confirm ACK/NACK/timeout, returned messages | Retry publish có được nhận/route không? |
| DLQ | Queue depth, oldest age, triage rate | Công việc lỗi cuối đã có owner không? |
| Quorum | Delivery-limit drops/dead-letters, quorum health | Poison message và replica ảnh hưởng gì? |
| Capacity | Retry worker concurrency, pending bytes, outbox quota | Retry có tạo overload không? |
| Downstream | HTTP 429/5xx, rate limit, circuit state, p95/p99 latency | Lỗi bên ngoài đã hồi phục chưa? |
| Nghiệp vụ | `BUSINESS_COMPLETED`/terminal failure, SLA breaches | Công việc thật đã hoàn tất hay thất bại cuối? |

### 20.2. Metric names phía ứng dụng (minh họa)

```text
consumer_business_attempts_total{consumer_group,outcome}
consumer_retry_scheduled_total{consumer_group,error_class}
consumer_retry_exhausted_total{consumer_group,stop_reason}
consumer_retry_pending_jobs{consumer_group}
consumer_retry_pending_bytes{consumer_group}
consumer_retry_oldest_age_seconds{consumer_group}
consumer_retry_scheduling_lag_seconds{consumer_group}
consumer_retry_reconcile_pending{consumer_group}
consumer_terminal_cases_total{consumer_group,reason}
consumer_manual_redrive_total{consumer_group,outcome}
consumer_business_completion_latency_seconds{consumer_group}
```

Các tên trên là **metric do ứng dụng tự định nghĩa**, không phải RabbitMQ mặc định xuất tất cả. Đừng gắn `eventId`, `orderId` hay stack trace vào Prometheus labels vì **cardinality không giới hạn**. Dùng structured logs có ID cho truy vết từng event; metrics chỉ nên phân nhóm bằng label có tập giá trị hữu hạn.

### 20.3. Log một vòng retry có thể đối soát

```text
INFO  event-received eventId=evt-42 attempt=1 maxAttempts=5
WARN  handler-failed eventId=evt-42 attempt=1
      errorCode=DOWNSTREAM_503 kind=TRANSIENT
INFO  retry-scheduled eventId=evt-42 nextAttemptAt=2026-11-28T08:00:10Z
      deadlineAt=2026-11-28T08:10:00Z
INFO  retry-handoff-confirmed eventId=evt-42 publishAttemptId=pub-19
INFO  source-delivery-acknowledged eventId=evt-42
INFO  event-received eventId=evt-42 attempt=2 maxAttempts=5
INFO  business-committed eventId=evt-42 invoiceId=inv-42
INFO  event-succeeded eventId=evt-42 attemptsUsed=2
```

Timestamp, IDs và outcomes đều minh họa. Trong triển khai thực, phân biệt rõ **attempt counter có trong DB** và một giá trị được ứng dụng suy ra từ header; không in password, token hoặc nguyên dữ liệu thanh toán. `source-delivery-acknowledged` thể hiện đã phát consumer ACK, không phải một “ACK-of-ACK” chắc chắn từ broker.

### 20.4. Các alert có ý nghĩa hơn queue depth đơn lẻ

- `retry_exhausted_total` tăng đột biến so với baseline.
- Oldest retry job quá **business deadline**, dù số retry jobs không lớn.
- `UNKNOWN` tồn tại lâu hơn reconciliation SLA.
- Retry throughput vượt quá một tỷ lệ cho phép của total processing rate.
- Số **terminal cases không có owner** hoặc chưa xử lý vượt ngưỡng.
- Quorum delivery-limit hoặc DLQ reason `rejected` tăng bất thường.
- Broker resource alarms, `connection.blocked`, confirm latency tăng trước retry storm.
- Business completion rate giảm dù broker publisher confirms vẫn ACK cao.

Không làm automation tự purge DLQ khi alert nổ. Phản ứng mặc định nên là **giảm nguồn, giới hạn retries và chuyển sang triage** có chứng cứ.

## 21. Runbook: một event retry liên tục hoặc không dừng

Khi phát hiện cùng `eventId` xuất hiện nhiều lần, phân biệt **nhiều deliveries**, **nhiều business attempts** và **nhiều publish attempts** trước khi sửa cấu hình.

### Bước 1 — Chốt danh tính và quy ước attempt

Lấy `eventId`, `consumerGroup`, source queue, retry queue(s), DLQ, business key, `maxAttempts`, `attemptsUsed`, `firstAttemptAt`, `deadline` và policy version. Không đoán `attemptsUsed` chỉ từ `redelivered` hoặc một object `x-death`.

### Bước 2 — Tìm tầng đang tạo lặp

- **In-process:** Spring Retry interceptor hoặc HTTP library đang thử lại bao nhiêu lần?
- **Broker:** consumer có `basicNack(requeue=true)` lặp nóng hoặc Spring container `defaultRequeueRejected=true` không?
- **Retry lane:** TTL retry queue có DLX quay về source và không có stop budget không?
- **Publisher:** relay timeout confirm rồi publish lại cùng event ID bao nhiêu lần?
- **Operator:** một script re-drive đã gửi lại toàn bộ DLQ bao nhiêu lần?

Log `deliveryTag`/`redelivered` chỉ giúp xác định chặng AMQP; nó không đủ giải thích một business transaction có bị gọi lại không.

### Bước 3 — Phân loại lỗi gốc

Đọc error code, stack context, downstream status và business state; quyết định `TRANSIENT`, `PERMANENT`, `AMBIGUOUS`, `ORDERING_GAP` hoặc `CAPACITY_PAUSE`. Một lỗi permanent mà code đang retry thì **sửa classifier**, không chỉ tăng `maxAttempts`.

### Bước 4 — Kiểm topology nguồn và DLQ

Xác minh DLX/DLRK của source queue có hiệu lực, DLX type, binding tới DLQ, retry queue TTL và DLX quay về work queue. Nếu DLX không tồn tại hoặc không có binding, `reject(false)` có thể không đến DLQ; **không giả định message cũ tự trở lại sau khi sửa topology**.

Các lệnh CLI **đọc-only** trong vhost `/retry-lab`:

```bash
rabbitmqctl list_exchanges -p /retry-lab name type durable
rabbitmqctl list_queues -p /retry-lab \
  name type consumers messages_ready messages_unacknowledged arguments
rabbitmqctl list_bindings -p /retry-lab \
  source_name destination_name destination_kind routing_key arguments
rabbitmqctl list_policies -p /retry-lab
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

Dấu `\` nối dòng theo shell POSIX; trên Windows PowerShell nhập lệnh một dòng với quote phù hợp. Field CLI có thể thay đổi theo phiên bản RabbitMQ, kiểm `rabbitmqctl help` khi cần. Không purge/delete queue production chỉ để xác định retry loop.

### Bước 5 — Kiểm broker, consumer và store capacity

Kiểm `messages_ready`, `messages_unacknowledged`, consumers, prefetch, deliver/ack/redelivery rates, queue age, DLQ depth, memory/disk alarms, quorum availability và publisher confirms/returns. Đối chiếu retry state store: có **due jobs chưa xử lý**, lease bị kẹt, counter có bị cập nhật **không atomic**, hoặc worker cũ ghi đè state sau lease expiry không?

### Bước 6 — Ngăn storm nhưng giữ dữ liệu

1. Pause retry scheduler/relay theo policy hoặc giảm concurrency/rate.
2. Chặn claim job mới khi hết budget/capacity, không xóa event đã nhận.
3. Đưa poison events vào terminal case/quarantine có owner.
4. Nếu side effect mơ hồ, chuyển `UNKNOWN` và **reconcile** trước khi gọi lại.
5. Sửa policy `requeue=true` nóng, nested retries hoặc DLX loop.
6. Chỉ mở lại retries theo **jitter/ramp-up** sau khi downstream/broker khỏe.

### Bước 7 — Đối soát kết quả nghiệp vụ

Sau khi sửa, kiểm tra:

- Mỗi event đã `SUCCEEDED`, `FAILED_FINAL`, `QUARANTINED` hoặc `UNKNOWN` có owner/plan.
- Không có business effect trùng; unique constraints hoặc gateway idempotency đã được xác minh.
- Số attempts **không vượt budget theo quy ước**.
- Deadline/oldest pending age trong SLA.
- Không còn hot loop và DLQ có triage owner.

Incident chỉ nên đóng khi **business state và backlog** đạt yêu cầu, không chỉ khi queue depth nhỏ hoặc RabbitMQ connection đã unblocked.

### Management UI/HTTP API hỗ trợ kiểm topology

```http
GET /api/queues/%2Fretry-lab/billing.work
GET /api/queues/%2Fretry-lab/billing.retry.10s
GET /api/queues/%2Fretry-lab/billing.failed
GET /api/exchanges/%2Fretry-lab/billing.dlx
GET /api/bindings/%2Fretry-lab
```

`%2Fretry-lab` là URL encoding của vhost `/retry-lab`. API chỉ nên đọc qua TLS/tài khoản có quyền, không đưa credential vào logs. Metadata queue không tự cho biết business attempts: kết hợp DB retry state/structured logs.

## 22. Ma trận thất bại và phương án dừng

| Tình huống | Có retry tự động ngay? | Điểm dừng/nhánh cuối |
| --- | --- | --- |
| HTTP 503 một lần, còn budget | Có, backoff | Sau `maxAttempts` hoặc deadline |
| HTTP 429 có `Retry-After` | Có nếu hợp lệ về deadline/quota | Chờ theo provider rồi ngừng khi hết budget |
| Invalid JSON/schema | **Không** | `FAILED_FINAL`, quarantine/error case |
| Business rule `ORDER_CANCELLED` | **Không** | Terminal hoặc compensation |
| HTTP timeout sau capture payment | **Không retry mù** | `UNKNOWN` + status reconciliation |
| DB deadlock có thể retry | Có, giới hạn nhỏ | Max attempts + log/alert nếu không hồi phục |
| RabbitMQ publish confirm timeout | Không khẳng định publish thất bại | `PUBLISH_UNKNOWN` + idempotent replay |
| Consumer crash trước ACK | Broker có thể redeliver | Dedup `eventId`, claim generation, budget |
| Consumer commit rồi mất ACK | Có thể redeliver dù đã thành công | Nhận duplicate, ACK không thực hiện side effect lại |
| `basicNack(requeue=true)` liên tục | **Không** coi là delay retry hợp lệ | Sửa requeue policy, quarantine poison |
| Source queue DLX bị thiếu binding | Không requeue để “chữa” routing | Sửa topology, replay từ source of truth |
| Retry queue TTL đưa event cũ trở lại muộn | Chỉ nếu causal/version hợp lệ | Durable hold/reconciliation theo key |
| Quorum queue chạm delivery-limit | Broker có thể dead-letter/drop tùy config | Triaging, target DLQ và business counter riêng |
| Hết deadline nhưng attempts còn | **Không** | Terminal/compensation theo contract |
| Hết attempt budget nhưng deadline còn | **Không** | Terminal/manual review |
| Retry store hết quota | Không tiếp tục nhận vô hạn | Backpressure/pause và giữ nguồn bền vững |
| DLQ target không sẵn sàng | Không ACK nguồn tùy tiện | At-least-once transfer hoặc durable case/recovery |
| Operator re-drive case đã thành công | Không tự làm lại side effect | Reconcile, mark resolved |
| Thay code/parser đã sửa poison event | Có thể re-drive có phê duyệt | Tính budget phiên mới, audit/rollback |

**Điểm phân biệt quan trọng:** `PAUSED` do **capacity chưa đủ** không giống `FAILED_FINAL` do **nghiệp vụ không thể tự sửa**. Với PAUSED, giữ công việc bền vững cho đến khi capacity phục hồi; với terminal failure, có owner/triage và không cho automatic retry loop kéo dài.

## 23. Bộ bài thực hành giới hạn retries và xác định điểm dừng

**Môi trường bắt buộc:** RabbitMQ development/test hoặc broker container độc lập, vhost riêng và dữ liệu giả. Không hạ quorum, cố ý làm đầy disk, thay policy, purge queue hay re-drive message thật trong production. Dùng `eventId` riêng và lưu bảng **attempts, nextAttemptAt, stopReason, businessResult** cho từng thí nghiệm.

### Bài 1 — `maxAttempts` tính cả lần đầu

1. Xây `RetryPolicy` với `maxAttempts=3` (attempts 1, 2, 3).
2. Mock handler luôn ném `TransientException`.
3. Ở attempt 1 và 2, kiểm nhánh `SCHEDULE_RETRY`.
4. Sau attempt 3 thất bại, kiểm nhánh `STOP_FINAL`.
5. Ghi total handler invocations và số lần publish sang retry lane.
6. Thử `maxAttempts=1` để xác minh lần xử lý đầu thất bại thì **không retry thêm**.

**PASS:** tối đa ba business attempts và tối đa hai lần retry scheduling; không có off-by-one “thêm ba lần nữa”.

### Bài 2 — Permanent error dừng sớm

1. Publish một event JSON thiếu trường bắt buộc tới `billing.work` trong lab.
2. Handler phân loại `PERMANENT` trước khi lập lịch retry.
3. Lưu `FAILED_FINAL`/quarantine case chứa `eventId`, error code và schema version.
4. ACK/reject nguồn **chỉ sau handoff bền vững** theo thiết kế.
5. Quan sát retry queue không có event tương ứng.

**PASS:** permanent error **không tiêu tốn** các attempts còn lại; có terminal case có thể tra cứu.

### Bài 3 — Deadline hết trước khi hết attempts

1. Set `maxAttempts=8`, `deadline=now+15s`.
2. Bắt đầu với 1 business attempt lỗi tạm, delay 20s.
3. Policy phải từ chối schedule một attempt vào lúc **sau deadline**.
4. Dùng clock test/fake clock để tránh sleep 20s thật trong unit test.
5. Kiểm `stopReason=no-time-for-next-attempt`.

**PASS:** deadline thắng attempts budget; không có job nằm trong retry queue khi đã hết hiệu lực nghiệp vụ.

### Bài 4 — Exponential backoff và jitter

1. Dùng `baseDelay=2s`, `maxDelay=30s`, `maxAttempts=6`.
2. Kiểm các khoảng trần delay tương ứng retry số 1–5: 2, 4, 8, 16, 30 giây.
3. Với jitter, kiểm mọi delay không âm và **không vượt trần**.
4. Tạo 1.000 sự kiện giả cùng lúc, quan sát các nextAttemptAt phân tán.
5. Thử trường hợp downstream trả `Retry-After`, đảm bảo delay không vi phạm hợp đồng provider.

**PASS:** không có delay âm/tràn số; lịch retry phân tán thay vì tất cả cùng phút/giây.

### Bài 5 — `basicNack(requeue=true)` tạo hot loop

1. Trên queue lab chỉ có message giả, handler luôn fail.
2. Gọi `basicNack(tag,false,true)` trong thời gian rất ngắn và đo deliver/redeliver rate.
3. Dừng consumer để không tạo bão tải kéo dài.
4. So sánh với flow publish retry có confirms vào queue TTL 10 giây rồi ACK source.
5. Thêm retry budget để message dừng ở DLQ/case sau số lần quy định.

**PASS:** phân biệt requeue ngay với delayed retry; không thiết kế vòng lặp vô hạn.

### Bài 6 — Spring Retry stateless có recoverer

1. Tạo Spring Boot test dùng `RetryInterceptorBuilder.stateless().maxAttempts(3)`.
2. Mock service ném lỗi cố định, đếm số lần listener được gọi cho **một delivery**.
3. Đảm bảo recoverer kết thúc sau attempts hữu hạn, không requeue vô hạn.
4. Bật source DLX/DLRK đúng và kiểm error event được route theo policy.
5. Lặp lại khi có một **broker redelivery mới** để thấy `maxAttempts(3)` không tự đồng nghĩa global budget.

**PASS:** biết đâu là local retry limit, đâu là business/global retry budget.

### Bài 7 — Hai tầng retry khuếch đại số requests

1. HTTP client mock tự retry 3 lần mỗi handler invocation.
2. Listener interceptor maxAttempts=2.
3. Workflow broker-delay cho tối đa 4 vòng xử lý.
4. Đo số HTTP attempts thực tế trong worst case.
5. Định nghĩa budget chung, giảm nested retries hoặc chuyển attempt counting về policy store.
6. Kiểm alert khi downstream request rate vượt ngưỡng.

**PASS:** không coi 4 broker rounds là “chỉ 4 lần gọi API”; tính được mức amplification theo cấu hình.

### Bài 8 — Mất confirm sau retry publish

1. Consumer nhận message `lab-8`, attempt 1 lỗi tạm.
2. Publisher bắt đầu gửi bản retry đến queue delay, rồi mô phỏng mất connection **trước khi thấy confirm** trong lab.
3. Giữ source delivery chưa ACK hoặc durable retry intent theo chính sách.
4. Phục hồi connection, thực hiện retry với cùng `eventId`.
5. Kiểm tra có thể có duplicate messages và xử lý idempotent.

**PASS:** outcome `UNKNOWN` không bị coi là chắc chắn chưa gửi; không ACK nguồn trong trạng thái chuyển giao không rõ nếu chưa có nguồn bền vững.

### Bài 9 — Quorum delivery-limit không bằng business attempt count

1. Tạo source quorum queue trong broker test hỗ trợ `delivery-limit`.
2. Publish message có event ID, nhiều lần làm channel consumer đóng trước ACK để tạo redelivery.
3. Quan sát header/counter do broker hỗ trợ.
4. So sánh số broker deliveries với số lần business handler thực sự bắt đầu (ghi DB).
5. Kiểm DLX/DLQ khi chạm delivery limit theo policy.
6. Giải thích vì sao không dùng broker count làm nguồn duy nhất cho `maxAttempts`.

**PASS:** counter phân biệt rõ và message lỗi có điểm dừng theo cả hai hợp đồng.

### Bài 10 — Hai workers tranh attempt cuối

1. Tạo retry job `eventId=lab-10`, `attemptsUsed=4`, `maxAttempts=5`.
2. Cho hai workers cùng chạy `claim` qua transaction.
3. Kiểm **tối đa một worker** nhận được attempt số 5 đang hợp lệ.
4. Cho worker A giữ lease rồi timeout, worker B claim lại theo policy.
5. Kiểm generation/fencing ngăn worker cũ cập nhật trạng thái mới.
6. Nếu side effect bên ngoài, kiểm idempotency key để ngăn duplicate.

**PASS:** không cho hai concurrent claims cùng làm tiêu hao một attempt mà không ghi nhận.

### Bài 11 — Lỗi thanh toán UNKNOWN không được retry mù

1. Mock payment gateway “capture thành công nhưng response timeout”.
2. Consumer nhận `TimeoutException` và chuyển workflow sang `BUSINESS_UNKNOWN`.
3. Không tạo capture mới bằng ID mới.
4. Mock status query trả `CAPTURED` theo idempotency key.
5. Consumer commit `BUSINESS_COMPLETED`, ACK/handoff đúng.
6. Thử status query trả “không có giao dịch” rồi kiểm retry policy quyết định có thử lại bằng **cùng idempotency key** theo provider contract không.

**PASS:** không có double charge dù có timeout; UNKNOWN có owner và đường reconciliation.

### Bài 12 — Retry TTL làm version đến sai thứ tự

1. Publish `order-42` versions 1, 2, 3 theo thứ tự.
2. Giả lập version 2 lỗi và được chuyển vào retry delay queue.
3. Quan sát version 3 có thể được deliver trước khi version 2 quay lại.
4. Đặt business version gate để không commit 3 từ state 1.
5. Lưu version 3 vào durable hold/inbox, ACK nguồn sau khi commit inbox.
6. Khi version 2 thành công, xử lý version 3 từ hold store.

**PASS:** retry không làm DB ghi lùi hoặc bỏ qua causal ordering.

### Bài 13 — DLQ terminal và manual re-drive

1. Cho một poison event vượt `maxAttempts` và ghi terminal case có `stopReason`.
2. Kiểm event không còn tự chạy lại dù consumer restart.
3. Sửa parser trong version mới, quyết định manual re-drive có approval.
4. Tạo một **retry epoch/attempt budget mới có audit**, giữ business `eventId` ổn định.
5. Publish có confirm/return rồi ACK/cập nhật terminal case theo giao thức đã chọn.
6. Kiểm idempotency để side effect không nhân đôi khi operator chạy re-drive lần hai.

**PASS:** terminal nghĩa “không tự retry”, manual recovery chỉ xảy ra có kiểm soát và truy vết.

### Bài 14 — Retry quota và resource alarm

1. Trong lab, đặt outbox/retry scheduler quota nhỏ theo count và bytes.
2. Giả lập broker `connection.blocked` ở controller hoặc tạo resource alarm trên broker **cô lập** theo quy trình test được cho phép.
3. Phát thêm work; khi hết quota, API phải giảm admission/trả 429 hoặc 503 theo hợp đồng.
4. Kiểm không có unbounded RAM queue hoặc futures.
5. Khi unblocked, ramp-up retry throughput với jitter, đo pending age giảm.
6. Không xóa DLQ/source queue và không tắt production node để thực hiện test.

**PASS:** retry policy dừng tăng tải trong khi broker bị block, công việc đã accepted vẫn có nguồn bền vững.

### Bài 15 — Chaos test consumer crash sau business commit

1. Consumer nhận event, commit nghiệp vụ và ghi `processed_events`.
2. Mô phỏng process/channel chết ngay trước ACK.
3. Để RabbitMQ redeliver trên consumer khác.
4. Consumer mới nhận ra event đã xử lý, không tăng business attempt vô ích và ACK tag mới.
5. Kiểm publisher confirms/retry histories không được dùng để quyết định business success.

**PASS:** duplicate delivery không tạo duplicate business effect, không khiến `attemptsUsed` vượt budget.

### Bảng nghiệm thu

| Mục tiêu | Cách kiểm |
| --- | --- |
| Giới hạn lần thử | Số business attempts không vượt max theo quy ước |
| Permanent lỗi | Không retry, vào terminal/quarantine có owner |
| Deadline | Không schedule attempt sau deadline |
| Backoff/jitter | Delay có trần, phát lại phân tán |
| Broker requeue | Không có hot loop ngoài ý muốn |
| Publisher uncertainty | `UNKNOWN`, không xóa nguồn trước handoff |
| DLQ | Topology route đúng; không giả định at-most-once luôn an toàn |
| Quorum | Broker delivery limit khác business counter |
| Concurrency | Atomic claim/lease generation, stale worker bị chặn |
| Side effect | Idempotent, reconciliation khi unknown |
| Ordering | Không commit version N+1 trước N |
| Overload | Bounded retry queue/store, giảm upstream |
| Operations | Manual redrive có audit, không tự lặp |

## 24. Case study: một poison message khiến queue retry cả buổi

Một hệ thống gửi hóa đơn dùng RabbitMQ direct exchange `billing.events` và `billing.work`. Listener có Spring Retry cục bộ `maxAttempts=3`, nhưng Spring container vẫn được cấu hình **requeue cho lỗi sau interceptor** theo một đường xử lý không đúng; đồng thời `billing.work` có DLX tới retry queue TTL rồi route lại source, **không có attempt budget toàn cục**. Một event sai schema có `eventId=evt-invalid-42` đến lúc 09:00.

### Timeline lỗi

```text
09:00:00  Publish evt-invalid-42; publisher confirm ACK.
09:00:01  Listener attempt #1: deserialize/validation failed.
09:00:02  Listener attempt #2: same deterministic failure.
09:00:04  Listener attempt #3: same deterministic failure.
09:00:04  Container requeue/DLX retry theo đường cấu hình.
09:00:14  Event quay lại source, interceptor lại có 3 local attempts.
09:00:24  Event quay lại lần nữa.
...
09:30:00  DLQ cuối vẫn trống, application logs lớn, backlog tăng.
```

Số giờ, giây và cơ chế retry trong timeline chỉ minh họa một **cấu hình sai**, không phải default của mọi Spring AMQP version. Lỗi gốc là **schema invalid** nên không thể tự sửa khi retry, nhưng tất cả các tầng vẫn cho phép thử lại.

### Phân tích nguyên nhân

1. **Sai classifier:** `PERMANENT` bị coi là `TRANSIENT`.
2. **Không có global maxAttempts:** interceptor chỉ giới hạn trong một lần delivery; broker retry tạo những deliveries mới.
3. **Không có deadline:** event lỗi tiếp tục quay về source.
4. **Retry loop không có nhánh terminal:** không ghi case/quarantine sau khi hết budget.
5. **Metrics không đủ:** dashboard chỉ đo queue ready; không có `retry_exhausted_total` hoặc distinct events retrying.
6. **Thiếu DLQ owner:** đội vận hành không có runbook re-drive/terminal case.

### Phương án khắc phục

```mermaid
flowchart TB
    A["evt-invalid-42"] --> V{"Validate schema"}
    V -->|"Invalid permanent"| F["Persist FAILED_FINAL<br/>errorCode=UNSUPPORTED_SCHEMA"]
    V -->|"Valid"| H["Business handler"]
    H -->|"Transient"| B{"attemptsUsed < 5<br/>deadline còn?"}
    B -->|Có| R["Schedule retry with backoff"]
    B -->|Không| F
    R --> H
    F --> Q["Quarantine/DLQ owner"]
    H -->|Commit thành công| S["SUCCEEDED + ACK"]
```

- Đưa validation/schema errors vào **permanent**, lưu terminal case và không tự retry.
- Đặt `maxAttempts=5` tính cả lần đầu, `deadline=15 phút` cho loại lỗi transient phù hợp.
- Thêm quota retry store và phân loại `AMBIGUOUS` sang reconciliation.
- Bật/kiểm DLX/DLRK/binding và chuẩn bị DLQ/error case store bền vững.
- Dùng idempotency theo event ID và transaction trong Billing.
- Thử regression **poison message, retry timeout, duplicate delivery, manual redrive**.
- Theo dõi tỷ lệ terminal, pending retries, oldest age và business completion.

### Kết quả mong muốn

Một event không hợp lệ chuyển sang `FAILED_FINAL` ngay sau khi được xác định, giữ được `eventId` và lý do, có owner xử lý; nó **không quay lại work queue** khi consumer restart. Các event hợp lệ phía sau có thể tiếp tục được xử lý theo capacity. Khi parser được sửa, operator có thể re-drive một cách audit được, với version/schema check và idempotency.

## 25. Vận hành, quyền hạn và bảo mật của retry/terminal cases

Retry system lưu nhiều bản ghi, headers và payload liên quan lỗi, thường giữ lâu hơn message bình thường. Vì vậy phải có **security/retention policy** rõ ràng:

- **Quyền tối thiểu:** publisher chỉ có quyền write tới exchange cần thiết, consumer read queue, topology owner mới có configure/policy permissions phù hợp.
- **Re-drive được kiểm soát:** role/operator cụ thể được phép chuyển case `FAILED_FINAL → MANUAL_REVIEW → PENDING`, có audit who/when/why, số lượng/retry epoch.
- **Không tin header từ người gửi:** `x-app-attempt`, `eventId` hoặc `errorCode` có thể bị giả; xác minh producer identity/schema, dùng durable DB state nếu cần tính đúng.
- **Không log nguyên body lỗi** nếu chứa PII/payment secrets/token; dùng correlation ID và error code, kiểm soát quyền vào DLQ/Management UI.
- **Retention và xóa dữ liệu:** DLQ, inbox, outbox, terminal case đều cần thời gian lưu/quota, backup/replay theo yêu cầu và quy trình xóa/anonymization đúng chính sách.
- **Không purge để chữa backlog:** dead letters có thể là dữ liệu chưa được xử lý; xóa có thể phá khả năng đối soát và nghĩa vụ nghiệp vụ.
- **Không tạo worker vô hạn khi lỗi:** concurrency, in-flight confirms, API outbound rate và circuit breaker phải có trần.
- **Quorum/HA hợp lý:** durable queue không tự sao chép classic queue trên mọi node; chọn queue type/replication theo RPO/RTO, vẫn cần idempotency.
- **Kubernetes shutdown:** dừng nhận việc mới, không claim retry batch mới, cho transaction hoàn tất trong deadline, lưu pending/unknown bền vững khi Pod bị dừng.

### Manual re-drive là một nghiệp vụ mới

Khi một case `FAILED_FINAL` được cho thử lại:

```text
Original eventId: evt-42
Original retry epoch: 1
Original status: FAILED_FINAL

Operator approved after fix:
  - audit case reopened
  - retry epoch: 2
  - eventId vẫn ổn định để chống trùng
  - policy version + reason + operator được lưu
  - attempts budget mới chỉ nếu business contract cho phép
```

**Không tự reset `attemptsUsed` khi consumer restart** hoặc khi DLQ message được re-drive: như vậy chỉ cần restart liên tục là vô hiệu hóa giới hạn. Một retry epoch mới phải có **quyết định rõ ràng, identity và audit**, và vẫn cần kiểm xem business effect đã xảy ra chưa.

## 26. Câu hỏi ôn tập và bài tập thiết kế

1. **Tại sao retry vô hạn nguy hiểm?** Nêu ba dạng tài nguyên bị ảnh hưởng và một rủi ro nghiệp vụ.
2. `maxAttempts=5` **gồm lần đầu** nghĩa là còn bao nhiêu retry sau attempt #1 thất bại?
3. Vì sao cần **deadline** bên cạnh `maxAttempts`?
4. Khi HTTP 503 xuất hiện, liệu mọi lần gọi lại đều hợp lệ về mặt nghiệp vụ không?
5. Khi payload sai schema vĩnh viễn, nên `requeue=true` hay `FAILED_FINAL`?
6. `basicNack(tag,false,true)` có tự tạo backoff 30 giây không?
7. Phân biệt in-process local retry, broker requeue, retry queue TTL + DLX.
8. Vì sao `x-death.count` không phải counter business attempts?
9. Quorum queue delivery-limit có thay thế hoàn toàn `maxAttempts` của ứng dụng không?
10. `RetryInterceptorBuilder.stateless().maxAttempts(3)` đảm bảo tối đa ba lần xử lý trong mọi vòng đời event không?
11. Một HTTP client có 3 attempts, local handler retry 4 lần và broker-delay workflow 5 rounds; tối đa bao nhiêu lần gọi HTTP trong mô hình nhân?
12. `Retry-After` từ downstream nên được xét thế nào trong backoff/deadline?
13. Retry scheduled đã được publisher confirm nhưng ACK nguồn bị mất. Tại sao có thể có duplicate?
14. Publisher timeout trước confirm có phải bằng chứng broker chưa nhận retry message không?
15. Vì sao phải dùng idempotency theo `eventId` và unique business key ở consumer?
16. Hai workers cùng đọc `attemptsUsed=4` với max=5; nếu không dùng atomic claim, lỗi gì xảy ra?
17. Fencing token/claim generation giải quyết vấn đề gì khi lease đã hết hạn?
18. Nếu một attempt được tính lúc claim rồi JVM crash trước handler, budget có bị tiêu hao không? Đó là một đánh đổi gì?
19. Consumer đã gọi payment gateway, gateway hoàn tất nhưng response mất. Có nên retry với transaction ID mới không?
20. `PUBLISH_UNKNOWN` khác `BUSINESS_UNKNOWN` ra sao?
21. Dừng retry vì **capacity pause** khác dừng vì **permanent failure** ở đâu?
22. Vì sao ACK source trước khi lưu retry intent/terminal case có thể làm mất công việc?
23. DLX/DLQ đã cấu hình nhưng binding sai. `basicReject(false)` có đảm bảo có message ở DLQ không?
24. Một version 2 đi retry TTL, version 3 đến xử lý trước. Làm sao giữ causal ordering?
25. Vì sao `connection.blocked` không nên làm publisher mở thêm vô hạn connections?
26. Những metric nào chứng minh một poison event đã dừng retry và có owner xử lý?
27. DLQ bị backlog dài; có nên tự động re-drive toàn bộ DLQ để giảm depth không?
28. Nếu operator chạy lại một terminal event sau khi sửa code, có cần retry epoch/audit và đối soát business state không?
29. `202 Accepted`, publisher confirm ACK và `BUSINESS_COMPLETED` khác nhau thế nào?
30. Khi nào nên chuyển từ automatic retry sang manual review thay vì tiếp tục tăng backoff?

**Gợi ý đáp án nhanh:** (1) retry storm/duplicate/backlog; (2) tối đa 4 lần thử lại; (3) tính hợp lệ và SLO; (4) phải xét business state; (5) terminal/quarantine; (6) không; (7) local giữ delivery, requeue tức thời, TTL chuyển qua queue; (8) lịch sử dead-letter khác handler executions; (9) không; (10) không, chỉ interceptor scope; (11) 3×4×5=60; (12) chờ hợp đồng nhưng không vượt deadline; (13) publish mới đã thành công nhưng source redelivery; (14) không, outcome unknown; (15) duplicate delivery và publish retry; (16) oversubscription; (17) stale worker; (18) có, safety/liveness; (19) không, phải reconcile; (20) chặng broker và chặng side effect; (21) pause giữ công việc, terminal có kết luận; (22) mất durable handoff; (23) không; (24) version gate/hold inbox; (25) alarm cluster-wide và memory pressure; (26) exhausted/terminal counts, case state; (27) không, phân loại và chọn scope; (28) có; (29) ba mốc tiếp nhận, broker, nghiệp vụ; (30) hết budget/deadline, permanent hoặc unknown không đối soát được.

## 27. Checklist triển khai production

| Câu hỏi | Điều kiện nghiệm thu |
| --- | --- |
| `maxAttempts` có quy ước tính cả lần đầu không? | Có, được unit test chống off-by-one |
| Đã phân loại transient/permanent/unknown/order-gap? | Có classifier với error codes |
| Có deadline/max elapsed time theo nghiệp vụ? | Có, không retry tác vụ đã hết hiệu lực |
| Có backoff có trần và jitter? | Có, không tạo thundering herd |
| Có xử lý `Retry-After` và provider rate limit? | Có, vẫn giữ total budget |
| Có giới hạn nested HTTP/local/broker retries? | Có, tính được worst-case amplification |
| Có một nguồn sự thật cho business attempts? | Có durable store/atomic counter hoặc contract tương đương |
| Có lease, generation/fencing nếu nhiều workers? | Có, stale workers không ghi đè |
| Có cơ chế idempotent business side effects? | Có unique event/business key trong transaction |
| Khi side effect timeout có trạng thái `UNKNOWN`? | Có reconciliation trước blind retry |
| Consumer ACK sau business commit hoặc durable handoff? | Có, không dùng ACK trong finally |
| Retry publish có confirms và returns khi cần routing? | Có, timeout được coi `UNKNOWN` |
| Queue retry/TTL/DLX/route đã được test? | Có, message trở về đúng work queue |
| Có tránh hot requeue loop (`requeue=true`)? | Có, thử poison message |
| Source DLX/DLRK/DLQ có owner, binding và retention? | Có, không giả định DLX tự tạo DLQ |
| Có hiểu at-most/at-least-once dead-lettering theo queue type? | Có, chọn độ tin cậy phù hợp |
| Có `FAILED_FINAL`/quarantine khi hết budget? | Có case bền vững, triage owner |
| Có phân biệt `PAUSED` do thiếu capacity với terminal failure? | Có, không xóa pending |
| Có giới hạn retry scheduler/outbox/inbox count + bytes? | Có backpressure upstream |
| Có giám sát broker alarm/blocked và retry storm? | Có metric + alert |
| Có kiểm side-effect status sau redelivery? | Có, không áp dụng trùng |
| Có version/ordering protection khi dùng delayed retry? | Có per-key sequence/inbox nếu cần |
| Manual redrive có approval/audit/retry epoch? | Có, không tự reset attempts |
| Có thiết kế graceful shutdown và crash recovery? | Có, deadline và pending durable |
| Có metrics exhausted/unknown/oldest retry age? | Có, dashboard end-to-end |
| Có test max attempts, deadline, concurrency, confirm lost, DLQ? | Có lab/CI integration tests |
| Không purge DLQ/source queue để chữa alarm? | Có runbook, phân quyền tối thiểu |
| `BUSINESS_COMPLETED` có bằng chứng ở downstream? | Có, không chỉ dựa publisher confirms |

## 28. Tổng kết

Một cơ chế retry RabbitMQ tin cậy cần **điểm dừng được định nghĩa trước**, không phải vòng `catch → nack(requeue=true)` vô hạn. Đầu tiên, phân loại lỗi thành **transient, permanent, ambiguous, ordering gap hoặc capacity pause**. Tiếp theo, đặt **`maxAttempts` tính rõ lần đầu, deadline, exponential backoff/jitter và retry throughput quota**. Khi không đủ điều kiện retry, hãy dừng tự động và **lưu terminal case/quarantine hoặc reconciliation state bền vững** có người chịu trách nhiệm.

`x-death`, `redelivered` và quorum delivery-limit giúp quan sát hoặc giới hạn ở **tầng broker**, nhưng không thay **counter business attempts** được quản lý atomic. Java client/Spring AMQP có thể hỗ trợ manual ACK, publisher confirms/returns, retry interceptors và DLX/DLQ, song không cơ chế nào tự biến publish retry và ACK nguồn thành một transaction exactly-once. Phải kết hợp **durable outbox/inbox, idempotency, lease/fencing, bounded buffers, safe handoff và recovery**.

Một retry policy đạt yêu cầu khi nó **thử lại đúng loại lỗi trong ngân sách**, không che dấu việc xử lý đã thất bại, không khuếch đại tải vô hạn, không tạo side effect trùng và có bằng chứng cuối cùng rằng mỗi business event đã **hoàn tất, thất bại cuối có kiểm soát hoặc đang được đối soát**.

### Tài liệu tham khảo

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK/confirm và các ranh giới bảo đảm.
- [RabbitMQ – Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, `requeue` và redelivery.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, DLX routing, policies và at-least-once quorum dead-lettering.
- [RabbitMQ – Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): TTL trên queue/message và các giới hạn delay.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery-limit, replication và dead-lettering reliability.
- [RabbitMQ – Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): outstanding deliveries và backpressure phía consumer.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms và publisher blocking.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection recovery, redelivery và publisher confirms.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java `basicAck/basicNack`, channels và confirm callbacks.
- [Spring AMQP – Resilience and Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry interceptors và exception recovery.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): recoverers/error handlers và reject/requeue.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers và ACK mode.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing confirms/returns.
