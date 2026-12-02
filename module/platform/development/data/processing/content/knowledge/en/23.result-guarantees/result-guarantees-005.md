# Phân biệt số lần thực thi với số lần kết quả có hiệu lực

> **Chương:** Bảo đảm kết quả  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **lượt nhận/phát thông điệp**, **lượt thực thi logic**, **lượt thử ghi**, **giao dịch đã commit** và **số lần một đóng góp thực sự có hiệu lực nghiệp vụ**.
2. Giải thích vì sao at-least-once delivery có thể dẫn đến nhiều lần thực thi mà **vẫn** cho một kết quả có hiệu lực đúng một lần khi có idempotency và commit thích hợp.
3. Phân biệt `at-most-once`, `at-least-once` và `exactly-once` theo **phạm vi được bảo đảm**, tránh hiểu “exactly once” là code không bao giờ được chạy lại.
4. Thiết kế khóa nhận diện hiệu lực, kiểm tra trùng, xử lý xung đột payload, unique constraint và transaction để bảo vệ `SUM/COUNT` trước retry.
5. Viết Java 17 mô phỏng nhiều delivery/attempt có thể đồng thời, chỉ áp dụng một đóng góp cho mỗi `eventId`, rồi đối soát với Java Stream trên bộ sự kiện chuẩn.
6. Phân tích các cửa sổ lỗi: crash trước/sau commit, mất acknowledgement, checkpoint không cùng giao dịch với sink, retry/speculative attempt và ghi ra hai hệ thống.
7. Áp dụng nguyên tắc vào batch, streaming, CDC, tumbling window và xử lý phân tán; nêu được giới hạn của inbox/outbox, TTL dedup, upsert và checkpoint.
8. Viết các bất biến, metric và ca kiểm thử để **chứng minh kết quả có hiệu lực đúng** chứ không chỉ đếm số lần chạy thành công.

## 2. Câu hỏi nền tảng: “Đã chạy bao nhiêu lần?” hay “Đã tác động bao nhiêu lần?”

Một pipeline `DATA_PROCESSING` đọc sự kiện thanh toán `e-101` với `customerId=c-01` và `amountUsd=100.00`. Worker tính đóng góp và ghi vào bảng doanh thu. Database **đã commit**, nhưng ngay trước khi worker xác nhận đã xử lý nguồn, worker mất kết nối hoặc tiến trình chết.

Nguồn không nhận được xác nhận nên **phát lại `e-101`**. Worker mới đọc và xử lý lại cùng sự kiện.

```mermaid
sequenceDiagram
    participant S as Source / broker
    participant W as Worker
    participant D as Database / sink
    S->>W: Delivery 1: e-101
    W->>W: Parse, validate, aggregate
    W->>D: Ghi đóng góp e-101
    D-->>W: COMMIT thành công
    Note over W: Crash trước khi ACK source
    S->>W: Delivery 2: e-101
    W->>W: Logic được thực thi lại
    W->>D: Kiểm tra eventId đã áp dụng?
    D-->>W: Có: bỏ hiệu lực trùng
    W-->>S: ACK sau khi biết kết quả an toàn
```

Có ít nhất **hai lượt nhận**, **hai lượt xử lý hoặc kiểm tra**, nhưng có thể chỉ **một đóng góp doanh thu có hiệu lực** nếu bước ghi được bảo vệ bằng danh tính sự kiện và cơ chế nguyên tử.

Ngược lại, nếu mỗi lần xử lý đều thực hiện:

```sql
UPDATE customer_totals
SET sum_usd = sum_usd + 100.00
WHERE customer_id = 'c-01';
```

thì hai lần thực thi có thể biến `100.00` thành `200.00`. Không có lỗi cú pháp; lỗi là **thực thi lại làm nhân đôi tác động nghiệp vụ**.

**Ý chính:** số lần code chạy và số lần hiệu lực được công nhận là **hai đại lượng khác nhau**. Hệ thống có thể chấp nhận tính toán lại để khôi phục, miễn kết quả cuối vẫn phản ánh đúng tập sự kiện có hiệu lực.

## 3. Tách các lớp đếm: delivery, execution, attempt, commit và effect

| Đại lượng | Đếm cái gì? | Có thể lớn hơn 1 với cùng eventId? |
|---|---|---|
| **Delivery count** | Số lần nguồn đưa message cho consumer | Có: replay, rebalancing, redelivery |
| **Execution/handling count** | Số lần handler chạy logic/kiểm tra message | Có: retry, restart, speculative attempt |
| **Write attempt count** | Số lần thử gửi tác vụ ghi tới sink | Có: timeout, lỗi kết nối, retry |
| **Commit count** | Số giao dịch thực sự được hệ lưu trữ commit | Có thể có nhiều giao dịch, nhưng không nên có nhiều **đóng góp** trùng |
| **Effective contribution count** | Số đóng góp nghiệp vụ độc lập được áp dụng vào kết quả mục tiêu | Theo hợp đồng: đúng một cho mỗi sự kiện có hiệu lực |
| **ACK/checkpoint count** | Số lần xác nhận tiến độ xử lý nguồn | Không nhất thiết bằng số effect hoặc số attempt |

Chú ý: `COMMIT` có thể là commit của **một giao dịch chỉ ghi log/marker**, không nhất thiết làm tăng doanh thu. Vì vậy “database có hai transaction commit” chưa đủ để kết luận “doanh thu có hiệu lực hai lần”. Phải nhìn **phép thay đổi trạng thái nghiệp vụ được chấp nhận**.

### Tính toán lại không phải ghi lại

Trong xử lý song song, một chunk có thể bị tính lại ba lần:

```text
Chunk C7 / Attempt 1: tính sum=300 → lỗi trước publish
Chunk C7 / Attempt 2: tính sum=300 → ghi staging
Chunk C7 / Attempt 3: tính sum=300 → speculative copy

Coordinator: chỉ nhận một partial hợp lệ của C7
Effective contribution của C7 vào output cuối = 1
```

Ba lượt tính là chi phí hiệu năng; **chỉ một lượt hợp nhất hợp lệ** là điều kiện tính đúng. Việc lưu nhiều artifact trung gian không thành vấn đề nếu chúng không đều được merge hoặc publish như những đóng góp độc lập.

## 4. Bảng sự cố: hai lần chạy nhưng số lần hiệu lực có thể khác

Giả sử một payment `p-01` đúng ra đóng góp `(sum=100,count=1)`.

| Lần xử lý thứ nhất | Nguồn/worker làm gì tiếp? | Nếu ghi bằng cộng dồn không chống trùng | Nếu có commit idempotent |
|---|---|---|---|
| Crash **trước** commit | Replay và xử lý lại | Nếu chưa có ghi nào: kết quả 100 | Kết quả 100 |
| Commit thành công, crash **trước ACK** | Replay và xử lý lại | Kết quả 200, sai | Kết quả 100 |
| DB commit thành công nhưng response bị mất | Worker không chắc commit, có thể retry | Có nguy cơ kết quả 200 | Dùng cùng eventId, kết quả 100 |
| Gặp hai delivery đồng thời | Hai worker xử lý cùng eventId | Có nguy cơ kết quả 200 | Unique constraint/transaction chọn một đóng góp |
| Cùng eventId nhưng payload khác | Worker không phân biệt xung đột | Có thể ghi số liệu mâu thuẫn | Báo `ID_COLLISION`, không im lặng cho qua |
| Retry dùng **eventId mới** | Sink thấy như sự kiện khác | Kết quả 200 | Idempotency key sai nên vẫn có thể 200 |

**Bài học quan trọng:** một API hoặc sink “hỗ trợ upsert” không tự động bảo đảm một đóng góp có hiệu lực đúng một lần. Phải biết **upsert theo khóa nào**, giá trị ghi là **trạng thái tuyệt đối** hay **delta**, có ghi kèm marker cùng transaction không và scope của khóa trùng có đúng không.

## 5. At-most-once, at-least-once và exactly-once theo phạm vi

| Cam kết | Cách nhìn trực giác | Lợi ích | Rủi ro / điều kiện |
|---|---|---|---|
| **At-most-once delivery/effect** | Có thể nhận/áp dụng tối đa một lần; không retry vô hạn | Không nhân bản ở phạm vi đã định | Có thể mất công việc khi lỗi xảy ra trước khi thực sự xử lý |
| **At-least-once delivery** | Hệ thống cố phát lại cho tới khi đạt điều kiện xác nhận | Giảm khả năng mất event chưa xử lý | Handler có thể chạy lặp, phải chống trùng effect |
| **Exactly-once effect** trong một ranh giới cụ thể | Mỗi sự kiện hợp lệ cuối cùng có một đóng góp được commit | Kết quả bền vững không cộng trùng trong phạm vi bảo đảm | Cần source/processing/sink phối hợp, khóa đúng và xử lý lỗi |

Thuật ngữ `exactly-once` còn có thể mô tả ngữ nghĩa xử lý trong một streaming engine hoặc chu trình commit giữa những thành phần cụ thể. **Không suy từ nhãn exactly-once của một connector sang mọi API bên ngoài, email, HTTP side effect, database khác hoặc kết quả người dùng cuối nhìn thấy.**

### Không phải yêu cầu “handler chỉ chạy đúng một lần”

Với lỗi máy, timeout, retry và rebalancing, hệ thống đáng tin thường **cho phép tính lại**. Điều quan trọng là:

\[
\forall e\in E_{\text{eligible}},\quad
\mathrm{effectiveContributions}(e)=1.
\]

Trong đó `E_eligible` là tập **sự kiện nghiệp vụ có hiệu lực** sau validation, dedup và chính sách version, chứ không phải tập mọi message được mạng truyền tới.

Nếu nghiệp vụ dùng event bất biến, một `eventId` có thể đại diện cho một đóng góp. Nếu nghiệp vụ dùng `UPSERT/DELETE`, “một eventId đúng một lần” chỉ bảo đảm mỗi **thay đổi** áp dụng một lần; còn giá trị **trạng thái hiện hành** phải xử lý revision và việc rút/đổi đóng góp đúng quy tắc.

### Phạm vi nào cần xác định?

- Một partition/consumer, một job run, một topic, một database hay toàn bộ pipeline?
- Một lần ghi row hay một kết quả aggregate của nhiều row?
- Đóng góp tính theo message, payment, version hay bản sửa đổi?
- Bảo đảm giữ hiệu lực qua crash, failover, rescale và bao lâu sau replay?
- Nếu sink là dịch vụ ngoài không có idempotency, có thể bảo đảm gì?

Chỉ sau khi trả lời được các câu này mới nên khẳng định một hệ thống có “exactly-once” ở mức nào.

## 6. Ví dụ tính tay: tám lần nhận, bốn lần hiệu lực

Tập sự kiện chuẩn **không trùng**:

| eventId | customerId | amountUsd | Đóng góp |
|---|---|---:|---|
| `e-01` | `c-01` | 100.00 | `(100.00,1)` |
| `e-02` | `c-01` | 40.00 | `(40.00,1)` |
| `e-03` | `c-02` | 60.00 | `(60.00,1)` |
| `e-04` | `c-01` | 10.00 | `(10.00,1)` |

Do redelivery và thử lại, handler nhận theo thứ tự logic:

```text
Delivery 1: e-01 → APPLIED
Delivery 2: e-02 → APPLIED
Delivery 3: e-01 → DUPLICATE
Delivery 4: e-03 → APPLIED
Delivery 5: e-02 → DUPLICATE
Delivery 6: e-04 → APPLIED
Delivery 7: e-03 → DUPLICATE
Delivery 8: e-04 → DUPLICATE
```

Khi chạy đồng thời, **thứ tự chính xác của kết quả `APPLIED`/`DUPLICATE` phụ thuộc lịch chạy**, nhưng phải có:

```text
Handler attempts             = 8
Unique events applied        = 4
Duplicate attempts skipped   = 4
Effective business rows      = 4

c-01 → sum=150.00, count=3
c-02 → sum= 60.00, count=1
```

**Không dùng `handlerAttempts=8` làm mẫu số để tính doanh thu hay số giao dịch.** Giá trị nghiệp vụ phải xuất phát từ **bốn event có hiệu lực**, không phải số lần broker giao event hay số lần hệ thống thử.

## 7. Chọn danh tính hiệu lực đúng: event ID, payment ID, version và scope

Khóa idempotency phải đại diện đúng cho **đơn vị nghiệp vụ mà người dùng muốn thấy có hiệu lực đúng một lần**:

| Khóa | Thường đại diện | Sai lầm dễ gặp |
|---|---|---|
| `eventId` ổn định | Một sự kiện bất biến duy nhất | Tạo eventId mới mỗi lần retry |
| `paymentId` | Một giao dịch gốc | Bỏ mọi correction hợp lệ vì tưởng là trùng |
| `(paymentId,revision)` | Một thay đổi cụ thể của giao dịch | Cộng tất cả revision như các payment mới |
| `(jobId,chunkId)` | Một partial của chunk trong một job | Cộng nhiều speculative attempt của cùng chunk |
| `(consumerId,source,eventId)` | Một consumer/sink đã áp dụng một event cụ thể | Quên phân biệt consumer khác cần cùng event |
| `(reportVersion,source,eventId)` | Một event đã đóng góp vào một phiên bản báo cáo | Tái dựng phiên bản mới nhưng marker phiên bản cũ chặn lại |
| `(windowStart,key,eventId)` | Một đóng góp vào một window/key | Revision đổi window/key bị nhận như đóng góp mới mà không rút cũ |

### Khóa phải ổn định qua retry

Thứ tự tạo phải là:

```text
Nguồn tạo/nhận eventId e-101 ổn định
       ↓
Mọi attempt dùng CÙNG e-101
       ↓
Sink nhận ra cùng đơn vị hiệu lực
```

Không dùng `UUID.randomUUID()` trong **mỗi lần retry** làm idempotency key: lần sau trở thành sự kiện mới. Nếu không có ID do nguồn cung cấp, có thể xây khóa từ những trường **được bảo đảm duy nhất và bất biến** theo hợp đồng; hash payload đơn thuần không luôn đủ vì hai giao dịch độc lập có thể có payload giống hệt.

### Trùng ID nhưng khác payload

Hai message cùng `eventId=e-101` nhưng một message có `100.00`, message kia có `900.00` cần được coi là **xung đột dữ liệu/phiên bản**, không nên âm thầm bỏ qua message thứ hai. Có thể lưu fingerprint từ các trường chuẩn hóa và so khi gặp trùng ID; collision của hash cũng cần chiến lược theo mức bảo đảm.

**Phân biệt:** `DUPLICATE` = cùng danh tính, cùng nội dung hợp lệ đã áp dụng; `CONFLICT` = cùng danh tính nhưng nội dung mâu thuẫn và phải điều tra.

## 8. Mô hình trạng thái: xử lý lại được, commit chỉ một lần

```mermaid
flowchart TD
    A[(Source delivery)] --> V["Validate + normalize"]
    V --> K["Xác định idempotency key ổn định"]
    K --> T["Bắt đầu transaction tại sink"]
    T --> U{"Key đã tồn tại?"}
    U -->|Chưa| I["Claim key + thay đổi trạng thái cùng transaction"]
    U -->|Có và payload giống| D["Không đổi trạng thái nghiệp vụ"]
    U -->|Có nhưng payload khác| E["CONFLICT / quarantine"]
    I --> C["COMMIT"]
    D --> C
    C --> ACK["ACK / checkpoint sau commit"]
    E --> F["Fail / điều tra, không ACK thành success"]
```

Một **marker** như `processed_event(eventId)` chỉ hữu ích khi nó và thay đổi tổng/bảng đích nằm trong **cùng ranh giới commit nguyên tử**:

- Nếu ghi marker rồi crash trước khi cộng tiền, retry nhìn thấy marker và **bỏ sót tiền**.
- Nếu cộng tiền rồi crash trước khi ghi marker, retry không thấy marker và **cộng trùng**.
- Nếu marker và aggregate cùng transaction, rollback/commit của cả hai nhất quán.

Việc ghi thành công ở sink **không đồng nghĩa nguồn đã nhận ACK**. Trường hợp commit xong nhưng ACK bị mất là tình huống bình thường cần được xử lý, không phải lỗi hiếm có thể bỏ qua.

## 9. Java 17 hoàn chỉnh: nhiều attempt đồng thời, một hiệu lực mỗi event

Ví dụ tự chứa sau mô phỏng nguồn phát lại cùng `eventId` và nhiều worker gọi handler đồng thời. Để tập trung vào phân biệt execution/effect, một **ledger trong RAM** bảo đảm một event được merge vào aggregate tối đa một lần trong **cùng tiến trình**.

**Hợp đồng:**

- `PaymentEvent` bất biến; `eventId` là danh tính duy nhất cho một **event đã chuẩn hóa**.
- Các bản phát lại có cùng `eventId` phải có cùng `paymentId`, `customerId` và `amountUsd`.
- Dữ liệu mẫu gồm bốn event `PAID` hợp lệ, amount USD có scale 2 và không âm.
- Mỗi attempt gọi `apply` một lần; `apply` trả `APPLIED` khi đóng góp mới được chấp nhận, `DUPLICATE` nếu event đã được chấp nhận trước đó.
- `synchronized` giữ check + update trong cùng critical section **của một object JVM**. Nó không đại diện cho transaction bền vững sau crash; mục 11 giải thích cách chuyển sang database.
- Đối chiếu với `Collectors.toMap` trên **tập bốn event chuẩn** để bảo đảm không nhân đôi doanh thu.

Lưu thành `ExecutionVsEffectExample.java` và chạy bằng Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collectors;

public class ExecutionVsEffectExample {
    record PaymentEvent(
        String eventId,
        String paymentId,
        String customerId,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    enum Outcome { APPLIED, DUPLICATE }

    record Summary(
        long handlerAttempts,
        long effectiveEvents,
        long duplicateAttempts,
        Map<String, Stats> byCustomer
    ) {}

    static void validate(PaymentEvent event) {
        if (event == null
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.paymentId() == null
                || event.paymentId().isBlank()
                || event.customerId() == null
                || event.customerId().isBlank()
                || event.amountUsd() == null
                || event.amountUsd().signum() < 0
                || event.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_EVENT");
        }
    }

    // Mô phỏng nơi ghi trong MỘT JVM, không bền vững sau restart.
    static final class InMemoryLedger {
        private final Map<String, PaymentEvent> applied = new HashMap<>();
        private final Map<String, Stats> totals = new HashMap<>();
        private long handlerAttempts;
        private long effectiveEvents;
        private long duplicateAttempts;

        synchronized Outcome apply(PaymentEvent event) {
            validate(event);
            handlerAttempts = Math.addExact(handlerAttempts, 1L);

            PaymentEvent previous = applied.get(event.eventId());
            if (previous != null) {
                // equals() gồm cả paymentId, customerId và amount.
                if (!previous.equals(event)) {
                    throw new IllegalStateException("EVENT_ID_CONFLICT");
                }
                duplicateAttempts =
                    Math.addExact(duplicateAttempts, 1L);
                return Outcome.DUPLICATE;
            }

            Stats old = totals.getOrDefault(
                event.customerId(),
                new Stats(new BigDecimal("0.00"), 0L)
            );
            Stats updated = old.plus(
                new Stats(event.amountUsd(), 1L)
            );
            long nextEffective =
                Math.addExact(effectiveEvents, 1L);

            // Tất cả thao tác trạng thái dùng chung được bảo vệ
            // bằng cùng monitor; KHÔNG phải durable DB transaction.
            totals.put(event.customerId(), updated);
            applied.put(event.eventId(), event);
            effectiveEvents = nextEffective;
            return Outcome.APPLIED;
        }

        synchronized Summary snapshot() {
            return new Summary(
                handlerAttempts,
                effectiveEvents,
                duplicateAttempts,
                Map.copyOf(totals)
            );
        }
    }

    static PaymentEvent event(
            String eventId,
            String paymentId,
            String customerId,
            String amount) {
        return new PaymentEvent(
            eventId, paymentId, customerId, new BigDecimal(amount)
        );
    }

    public static void main(String[] args) throws Exception {
        PaymentEvent e1 = event(
            "e-01", "p-01", "c-01", "100.00");
        PaymentEvent e2 = event(
            "e-02", "p-02", "c-01", "40.00");
        PaymentEvent e3 = event(
            "e-03", "p-03", "c-02", "60.00");
        PaymentEvent e4 = event(
            "e-04", "p-04", "c-01", "10.00");

        List<PaymentEvent> unique = List.of(e1, e2, e3, e4);
        List<PaymentEvent> deliveries = List.of(
            e1, e2, e1, e3, e2, e4, e3, e4
        );

        Map<String, Stats> reference = unique.stream()
            .peek(ExecutionVsEffectExample::validate)
            .collect(Collectors.toMap(
                PaymentEvent::customerId,
                e -> new Stats(e.amountUsd(), 1L),
                Stats::plus
            ));

        InMemoryLedger ledger = new InMemoryLedger();
        ExecutorService pool = Executors.newFixedThreadPool(3);
        int accepted = 0;
        int duplicates = 0;
        try {
            List<Future<Outcome>> futures = new ArrayList<>();
            for (PaymentEvent delivery : deliveries) {
                futures.add(pool.submit(() -> ledger.apply(delivery)));
            }
            for (Future<Outcome> future : futures) {
                Outcome outcome = future.get();
                if (outcome == Outcome.APPLIED) {
                    accepted++;
                } else {
                    duplicates++;
                }
            }
        } finally {
            pool.shutdownNow();
        }

        Summary result = ledger.snapshot();
        if (result.handlerAttempts() != 8L
                || result.effectiveEvents() != 4L
                || result.duplicateAttempts() != 4L
                || accepted != 4 || duplicates != 4
                || !result.byCustomer().equals(reference)
                || !new Stats(new BigDecimal("150.00"), 3L)
                    .equals(result.byCustomer().get("c-01"))
                || !new Stats(new BigDecimal("60.00"), 1L)
                    .equals(result.byCustomer().get("c-02"))) {
            throw new AssertionError("EFFECT_RECONCILIATION_FAILED");
        }

        System.out.println(
            "Attempts=" + result.handlerAttempts()
            + " Applied=" + result.effectiveEvents()
            + " Duplicate=" + result.duplicateAttempts()
        );
        new TreeMap<>(result.byCustomer())
            .forEach((customerId, stats) ->
                System.out.println(
                    customerId
                    + " sum=" + stats.sumUsd().toPlainString()
                    + " count=" + stats.count()
                ));
        System.out.println("Matches baseline=true");
    }
}
```

Đầu ra nghiệp vụ **không phụ thuộc thứ tự hoàn thành** của ba worker:

```text
Attempts=8 Applied=4 Duplicate=4
c-01 sum=150.00 count=3
c-02 sum=60.00 count=1
Matches baseline=true
```

### Điều chương trình chứng minh

1. Handler `apply` được gọi **tám lần** nhưng có **bốn** eventId độc lập nên chỉ có **bốn lần cộng vào aggregate**.
2. Các bản phát lại có thể đến đồng thời. `synchronized` trên cùng `InMemoryLedger` ngăn hai thread cùng kiểm tra “chưa có eventId” rồi cùng cộng.
3. Nếu cùng eventId có payload khác, handler báo `EVENT_ID_CONFLICT` thay vì coi là bản sao an toàn.
4. Kết quả cuối được so theo khóa với cách tổng hợp `Stream` từ **danh sách unique chuẩn**; không dựa vào thứ tự task hoàn tất.
5. `Stats.plus` dùng `BigDecimal` và `Math.addExact` để minh họa số học tiền tệ/count có quy tắc rõ.
6. `Attempts` là số lần **handler thực sự được gọi trong demo**, không phải số lần network request của một hệ thống thật; `Applied` là số sự kiện logic được ledger này chấp nhận.

### Điều chương trình **không** chứng minh

`InMemoryLedger` không có disk commit, source ACK, transaction xuyên tiến trình, crash recovery, timeout HTTP hoặc nhiều JVM. Sau khi restart, cả map ID lẫn totals mất nếu không persist; vì vậy **không thể suy từ ví dụ này rằng hệ thống có exactly-once end-to-end**.

Nếu xảy ra lỗi nghiêm trọng giữa các thao tác cập nhật map hoặc tiến trình chết, `synchronized` không cung cấp atomicity bền vững. Triển khai thật phải dùng datastore có unique constraint/transaction, hoặc giao thức state–checkpoint–sink cho ranh giới cụ thể.

## 10. Tại sao chỉ có `Set<eventId>` vẫn chưa đủ?

Một triển khai nguy hiểm:

```java
// SAI nếu đây là hai thay đổi bền vững độc lập.
if (processedEventIds.add(event.eventId())) {
    database.incrementCustomerTotal(
        event.customerId(), event.amountUsd()
    );
}
```

Đây là pseudocode Java; giả định `database` có phương thức cộng tiền. Có hai lỗi:

1. **Marker trước effect:** đánh dấu ID xong rồi crash trước khi gọi DB. Lần phát lại thấy marker và bỏ qua, khiến payment **mất hiệu lực**.
2. **Marker và effect khác nơi:** DB commit rồi tiến trình crash trước khi marker `Set` được lưu bền vững. Lần sau không thấy marker, khiến payment bị **cộng hai lần**.

Ngay cả thay `HashSet` bằng `ConcurrentHashMap.newKeySet()` chỉ giải quyết một số race trong một JVM, **không** tạo một transaction xuyên giữa map và database. `Synchronized`/`ConcurrentHashMap`/`AtomicLong` giải quyết concurrency nội bộ; chúng không thay thế atomic commit của sink.

### Quy tắc cốt lõi

**Ghi dấu “đã áp dụng” và thay đổi trạng thái phải commit nguyên tử trong cùng ranh giới hiệu lực.** Khi không thể có một transaction chung, cần dùng giao thức khác như outbox/inbox, idempotency key của API, staging và reconciliation, tùy mục tiêu.

## 11. Transactional inbox: claim event và tăng aggregate cùng giao dịch

Ví dụ dưới đây dùng **PostgreSQL** làm một sink có khả năng giao dịch. Trước hết, một bảng ghi nhận event nào đã áp dụng vào **một phiên bản báo cáo**:

```sql
CREATE TABLE applied_events (
    report_version TEXT NOT NULL,
    consumer_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (
        report_version, consumer_id, source_name, event_id
    )
);

CREATE TABLE customer_totals (
    report_version TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    sum_usd NUMERIC(24, 2) NOT NULL DEFAULT 0,
    payment_count BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (report_version, customer_id)
);
```

Với mỗi event `PAID` đã validate, ứng dụng mở **một transaction** và áp dụng cả marker lẫn tổng bằng một câu lệnh có CTE:

```sql
BEGIN;

WITH accepted AS (
    INSERT INTO applied_events (
        report_version, consumer_id, source_name,
        event_id, payload_fingerprint
    )
    VALUES (
        :report_version, :consumer_id, :source_name,
        :event_id, :fingerprint
    )
    ON CONFLICT (
        report_version, consumer_id, source_name, event_id
    ) DO NOTHING
    RETURNING event_id
)
INSERT INTO customer_totals (
    report_version, customer_id, sum_usd, payment_count
)
SELECT
    :report_version, :customer_id, :amount_usd, 1
FROM accepted
WHERE TRUE
ON CONFLICT (report_version, customer_id)
DO UPDATE SET
    sum_usd =
        customer_totals.sum_usd + EXCLUDED.sum_usd,
    payment_count =
        customer_totals.payment_count
        + EXCLUDED.payment_count;

COMMIT;
```

Đây là **mẫu minh họa giao thức**, không phải migration sẵn dùng cho mọi workload. `:parameter` là placeholder do tầng truy vấn gắn giá trị; ứng dụng cần dùng prepared statement, xác định isolation/timeout, xử lý SQL error, overflow và khóa giao dịch.

**Ý nghĩa:**

1. Lần đầu, câu lệnh `INSERT applied_events` thành công và trả một hàng; `accepted` có dữ liệu, nên `customer_totals` được tăng một lần.
2. Lần sau cùng khóa, `ON CONFLICT DO NOTHING` không trả hàng; `accepted` rỗng, nên **không có phép tăng doanh thu nào**.
3. Nếu transaction rollback, cả marker và phép tăng tổng đều không có hiệu lực; retry có thể thử lại.
4. Concurrent workers cùng claim một khóa sẽ chịu ràng buộc unique của database. Không dựa vào `SELECT` trước rồi `INSERT` ngoài transaction để ngăn race.
5. **Nếu không có hàng accepted**, ứng dụng còn phải **đọc và so fingerprint đã lưu** theo cùng hợp đồng để phân biệt trùng hợp lệ với cùng ID nhưng payload xung đột. `DO NOTHING` tự nó không phát hiện xung đột nội dung.
6. Tăng tổng theo `report_version` tránh việc event của một lần rebuild hợp lệ bị marker của bản báo cáo khác chặn.
7. Chỉ **ACK/checkpoint** thông điệp sau khi có bằng chứng transaction commit thành công. Nếu commit thành công nhưng response mất, retry cùng khóa vẫn an toàn ở sink này.

Với event lớn, tỷ lệ tranh chấp cao hoặc aggregate `COUNT(DISTINCT)`, cần đánh giá index/locking, partitioning, overflow và cấu trúc state khác. Không tự áp mẫu `SUM/COUNT` cho mọi phép toán.

## 12. Điểm ACK/checkpoint và cửa sổ crash

Một consumer thường cần phối hợp **hai tiến độ**: trạng thái đã commit tại sink và vị trí đã xác nhận ở source.

```text
Source delivery → Handler → DB commit → Source ACK/checkpoint
                                ↑
                    hiệu lực nghiệp vụ ở đây
```

| Crash xảy ra khi nào? | Trạng thái có thể còn lại | Khi replay cần làm gì? |
|---|---|---|
| Trước khi đọc message | Chưa có effect | Đọc bình thường |
| Sau khi đọc, trước khi commit DB | Chưa có effect bền vững | Thực thi và commit lại |
| DB đã commit, trước ACK source | Effect đã có, source có thể phát lại | Phát lại an toàn: marker ngăn tăng trùng |
| ACK đã bền vững, DB chưa commit | Có nguy cơ mất event vĩnh viễn | **Tránh thứ tự này** hoặc phải có giao thức atomic khác |
| Source offset/consumer chuyển owner | Nhiều attempt có thể xuất hiện | Dùng key/transaction/fencing thích hợp, không tin mỗi worker là duy nhất |

**At-least-once delivery thường chấp nhận redelivery** để tránh mất dữ liệu. Bằng cách chọn sink idempotent, hệ có thể cung cấp **exactly-once effect trong sink** mà không đòi hỏi handler chỉ chạy một lần.

### Commit không chắc chắn

Nếu client gửi `COMMIT` nhưng mất kết nối trước khi nhận phản hồi, client không biết giao dịch đã commit hay chưa. **Không** nên thử lại thao tác `+100` với một eventId mới. Hãy retry cùng khóa idempotency, truy vấn trạng thái hoặc sử dụng giao thức commit của hệ lưu trữ.

### Không xác nhận source quá sớm

Một event đã được nhận vào queue trong RAM nhưng chưa ghi bền vững vào sink hoặc durable queue **không** nên được xem như đã hoàn tất chỉ vì worker đã submit một future. Nếu tiến trình chết, queue RAM mất, ACK đã gửi có thể khiến nguồn không phát lại.

## 13. Khi phải ghi database và phát event: transactional outbox/inbox

Giả sử pipeline vừa cập nhật số dư/tổng doanh thu trong database A, vừa phải phát thông báo `PaymentApplied` lên broker B. Đây là **hai hệ thống có ranh giới commit khác nhau**.

Một thứ tự ngây thơ:

```text
1. COMMIT vào database A
2. Publish event lên broker B
```

Nếu tiến trình chết sau bước 1, trước bước 2, database đã đổi nhưng event downstream không tồn tại. Đảo ngược thứ tự:

```text
1. Publish event lên broker B
2. COMMIT vào database A
```

thì nếu bước 2 thất bại, downstream có thể thấy một event cho trạng thái thực tế chưa tồn tại. **Chỉ gọi hai API theo thứ tự khác nhau không tạo transaction chung.**

### Transactional outbox

Một mẫu phổ biến là ghi **trạng thái nghiệp vụ và bản ghi outbox trong cùng transaction** của database A:

```mermaid
flowchart TD
    I[(Input event)] --> T["DB transaction"]
    T --> B["Update business state"]
    T --> X["Insert outbox row"]
    B --> C["Atomic COMMIT trong database A"]
    X --> C
    C --> R["Publisher / CDC đọc outbox"]
    R --> Q[(Broker)]
    Q --> D["Consumer với inbox/idempotency"]
    D --> S[(DB B / downstream effect)]
```

- Nếu transaction rollback, cả business state và outbox row đều không có.
- Nếu commit thành công, outbox row là bằng chứng **cần phát**. Publisher có thể retry khi lỗi mạng hoặc broker.
- Publisher **có thể phát trùng** khi broker đã nhận nhưng publisher chưa đánh dấu đã phát. Downstream cần inbox/idempotent effect theo `eventId`.
- Việc có outbox không tự tạo **exactly-once physical delivery** qua broker. Nó giúp tránh mất ý định phát và chuyển yêu cầu sang **at-least-once publish + dedup downstream**.
- Cần giữ đúng thứ tự theo aggregate key nếu consumer yêu cầu ordering/version, có cơ chế xử lý poison event và giám sát outbox backlog.

**Ranh giới bảo đảm:** database A có thể commit nguyên tử trạng thái + outbox; database B có thể dùng inbox + transaction cho effect riêng. Không tự suy rằng giữa A và B có một transaction toàn cục chỉ vì cả hai đều có bảng marker.

### Inbox ở downstream

Consumer B đọc `PaymentApplied(eventId=..., payload=...)`, thực hiện **claim eventId và cập nhật trạng thái B trong cùng transaction**, sau đó ACK broker. Nếu broker gửi lại, inbox cho biết effect đã được áp dụng. Phạm vi dedup key ở B phải phù hợp với consumer/event source, không phụ thuộc attempt của publisher.

## 14. `UPSERT`, `UPDATE`, `DELETE`: một lần thay đổi có hiệu lực khác một giao dịch được đếm

Trong một nguồn **append-only event bất biến**, mỗi payment event có thể tương ứng một đóng góp mới. Nhưng trong CDC, nhiều message có thể mô tả **nhiều phiên bản của cùng một payment**. Khi báo cáo cần phản ánh **trạng thái hiện hành**, không được cộng mọi revision như các giao dịch mới.

Ví dụ:

| Message | paymentId | revision | customerId | status | amountUsd |
|---|---|---:|---|---|---:|
| `UPSERT` | `p-01` | 1 | `c-01` | PAID | 100.00 |
| `UPSERT` | `p-01` | 2 | `c-01` | PAID | 120.00 |
| `UPSERT` | `p-01` | 3 | `c-02` | PAID | 120.00 |
| `DELETE` | `p-01` | 4 | — | — | — |

Nếu báo cáo cần tổng hiện hành theo khách:

```text
Sau revision 1: c-01 = (100.00, 1)
Sau revision 2: c-01 = (120.00, 1)   [rút 100, thêm 120]
Sau revision 3: c-01 = (  0.00, 0)
                c-02 = (120.00, 1)   [chuyển khóa]
Sau revision 4: c-02 = (  0.00, 0)   [xóa đóng góp]
```

Đóng góp cuối cùng của `p-01` là **không có payment còn hiệu lực**, dù logic xử lý có thể đã được chạy nhiều lần và nhiều revision hợp lệ đã xuất hiện.

### Hai dạng dedup khác nhau

1. **Delivery dedup:** cùng `(paymentId,revision)`/`changeId` được gửi lại → bỏ attempt trùng, không áp cùng transition hai lần.
2. **Revision ordering:** revision 2 đến sau revision 3 → không được áp bản cũ đè bản mới. Cần version/sequence đáng tin, chính sách gap và trạng thái hiện hành.

Đây là hai bài toán độc lập. Một `Set<changeId>` có thể ngăn replay trùng nhưng **không** đảm bảo message revision 1, 3, 2 đến sai thứ tự vẫn cho trạng thái revision 3 cuối cùng.

### Trạng thái phục vụ retraction

Để xử lý revision mới, có thể cần `currentByPaymentId`:

```text
paymentId -> (latestRevision, oldCustomer, oldBusinessDay,
              oldStatus, oldAmount)
```

Khi nhận revision hợp lệ:

```text
1. Đọc current row/version
2. Nếu revision trùng → không áp lại
3. Nếu revision cũ → bỏ hoặc route lỗi theo hợp đồng
4. Nếu revision mới:
     retract(oldContribution)
     add(newContribution)
     update current row/version
5. COMMIT nguyên tử cả current row và aggregate
```

Nếu revision nhảy từ 1 lên 3 và bị thiếu 2, chọn chờ, truy vấn snapshot hoặc dùng semantics event có đủ after image phải được quyết định trước; không giả định mọi hệ thống CDC có cùng bảo đảm thứ tự.

## 15. Phép tổng hợp nào idempotent, phép nào không?

**Idempotent** nghĩa là lặp lại **cùng một thao tác trên cùng trạng thái mục tiêu** không làm thay đổi kết quả sau lần đầu:

\[
f(f(x))=f(x).
\]

Đối với tổng doanh thu:

```text
applyDelta(+100) một lần → total=100
applyDelta(+100) hai lần → total=200
```

Do đó `SUM += delta` **không idempotent**. Tương tự `COUNT += 1` không idempotent.

| Thao tác | Bản thân có idempotent không? | Điều kiện/ngoại lệ |
|---|---|---|
| `total = total + 100` | **Không** | Cần dedup/transaction theo danh tính đóng góp |
| `count = count + 1` | **Không** | Retry có thể tăng count hai lần |
| `row = absoluteValue` với cùng key và value | Thường có | Last write từ bản cũ có thể ghi đè bản mới |
| `Set.add(eventId)` | Có theo thành viên tập | Tập phải bền vững và cập nhật cùng effect |
| `max = max(max,value)` trên dữ liệu append-only | Có về giá trị max | Không giải quyết DELETE hoặc sửa cực trị |
| `min = min(min,value)` trên dữ liệu append-only | Có về giá trị min | Không đủ cho retraction |
| `Map.put(key, sameValue)` | Có cho một giá trị cố định | Không tự bảo toàn thứ tự revision hoặc nhiều trường |
| Ghi file theo đường dẫn cố định | Không mặc định | Có thể append/truncate/đọc dở, cần version + atomic publish |
| Gửi email/thanh toán | Không mặc định | Cần hỗ trợ idempotency ở dịch vụ nhận hoặc reconciliation |

### Tính kết hợp, giao hoán và idempotency khác nhau

Với `Stats(sum,count)`:

\[
(s_1,c_1)\oplus(s_2,c_2)=(s_1+s_2,c_1+c_2).
\]

Phép merge này **kết hợp** và **giao hoán** trên miền số học phù hợp, nên partial có thể merge theo thứ tự khác nhau. Nhưng:

\[
(100,1)\oplus(100,1)=(200,2)\ne(100,1).
\]

Nó **không idempotent**. Vì vậy khả năng gộp kết quả từ nhiều worker **không** chứng minh an toàn trước retry.

**AVG:** giữ `(sum,count)` để merge rồi mới chia; dedup phải áp cả hai thành phần. **COUNT(DISTINCT):** hợp tập ID có tính idempotent theo phần tử, nhưng chi phí/state và nghiệp vụ revision/TTL vẫn cần kiểm soát. **Top K:** hợp nhất các ứng viên có comparator rõ, không tự đảm bảo một event được tính đúng một lần khi có thể trùng giữa các partial.

## 16. Upsert kết quả tuyệt đối và cộng delta: hai giao thức khác nhau

Một số báo cáo batch được **tính lại toàn phần** từ snapshot nguồn. Thay vì cộng từng partial vào tổng đang có, có thể tính:

```text
reportVersion=2026-11-29-v2
key=(businessDay=2026-11-29, customerId=c-01)
absoluteSumUsd=150.00
absoluteCount=3
```

rồi publish bằng **upsert giá trị tuyệt đối** cho đúng `(reportVersion,key)`. Nếu retry gửi cùng bản snapshot chính xác, giá trị cuối không tăng lên 300.

Tuy nhiên:

- Hai phiên bản `v1` và `v2` có thể đến ngược thứ tự. Cần quy tắc **version/fencing** để bản cũ không ghi đè bản mới.
- Nếu chỉ ghi một số nhóm rồi thất bại, consumer có thể thấy **một nửa báo cáo mới**. Dùng staging và atomic manifest/snapshot publication khi báo cáo đòi tính nhất quán toàn bộ.
- Nếu output được phát thành nhiều message snapshot, consumer phải **thay thế** giá trị theo khóa/version, không cộng các snapshot như delta.
- Nếu hai job cùng rebuild một kỳ, phải có quyền sở hữu phiên bản và quy tắc chọn winner để không publish kết quả từ snapshot không mong muốn.

### Chọn khi nào dùng delta, khi nào dùng absolute state

| Dạng output | Ưu điểm | Rủi ro chính |
|---|---|---|
| **Delta event** `(+100, +1)` | Hỗ trợ cập nhật tăng dần, ít phải tính lại | Lặp delta → double-count; cần idempotency |
| **Absolute snapshot** `(sum=150,count=3)` | Upsert cùng version thường dễ retry hơn | Ghi bản cũ sau bản mới, công bố thiếu tập nhóm |
| **Changelog** `UPDATE_BEFORE/AFTER` | Biểu diễn correction, retract/add | Consumer phải hiểu thứ tự/version |
| **Full versioned report** | Dễ đối soát snapshot và rollback | Tốn storage, cần atomic publish/manifest |

Không có một dạng duy nhất đúng cho mọi hệ; chọn theo nghiệp vụ, tốc độ cập nhật, khả năng khôi phục và đặc tính sink.

## 17. Batch song song: task chạy lại và partial chỉ có hiệu lực một lần

Batch `DATA_PROCESSING` có thể chia nguồn thành chunk, mỗi worker thực hiện `filter → normalize → groupBy → partial SUM/COUNT`. Nếu worker lỗi, coordinator có thể chạy lại cùng chunk.

```mermaid
flowchart LR
    S[(Input snapshot)] --> P["Chunk 1, 2, 3..."]
    P --> W["Worker attempts"]
    W --> ST[(Staging theo job/chunk/attempt)]
    ST --> C["Chọn một result/chunk"]
    C --> M["Merge đủ partial, đối soát"]
    M --> PUB["Atomic publish report version"]
    PUB --> O[(Báo cáo hiện hành)]
```

Một partial tối thiểu nên có:

```text
jobId, sourceSnapshotId, chunkId, attemptId
inputRangeOrPartition
recordsRead, recordsAccepted, recordsRejected
statsByKey: Map<Key, (sum,count)>
partialChecksum, schemaVersion
```

Các điều kiện cần chứng minh:

1. Các chunk tạo từ **cùng snapshot** bao phủ tập nguồn theo ranh giới xác định; không chồng lặp ngoài dữ liệu được chủ đích dedup.
2. Các attempt có cùng `chunkId` luôn đọc cùng phạm vi nguồn và áp cùng quy tắc parse/filter.
3. Coordinator chỉ chọn **một partial hợp lệ** cho mỗi chunk, không chỉ dựa vào task đã trả mã exit 0.
4. Phép merge áp dụng đúng một lần cho mỗi partial được chọn; kết quả `SUM/COUNT` đúng per key.
5. Mọi chunk bắt buộc đã hoàn tất và số liệu đối soát khớp trước khi report version được publish.

### Thử lại một chunk không phải cộng thêm một chunk

```text
Chunk 17 / Attempt A → (c-01,100,2)
Chunk 17 / Attempt B → (c-01,100,2)
Chunk 17 / Attempt C → (c-01,100,2)

Số attempt = 3
Số partial có hiệu lực cho Chunk 17 = 1
Đóng góp cuối vào aggregate = (100,2), không phải (300,6)
```

**Speculative execution** có thể cho attempt B chạy đồng thời với A khi A chậm. Điều này làm tăng số lần tính toán mà không được tăng số lần hiệu lực. Kết quả cần staging/fencing/atomic winner, không chỉ `cancel` attempt thua vì task có thể đã gây side effect.

## 18. Streaming và cửa sổ: hiệu lực được xác định theo event time

Trong streaming, một event có `eventTime=10:04` có thể tới lúc xử lý 10:08 và được replay lúc 10:09. Nếu dùng tumbling window 5 phút căn theo 10:00 UTC, nó vẫn thuộc **`[10:00,10:05)`**, không chuyển sang cửa sổ mới mỗi lần handler chạy.

| Đại lượng | Lần đầu | Lần replay |
|---|---|---|
| `eventId` | `e-101` | `e-101` |
| Event time | 10:04 | 10:04 |
| Processing time | 10:08 | 10:09 |
| Window theo event time | `[10:00,10:05)` | `[10:00,10:05)` |
| Có phải đóng góp nghiệp vụ mới? | Nếu chưa áp dụng | **Không**, nếu đúng bản sao |

### Cửa sổ đã phát không có nghĩa state có thể quên mọi ID ngay

Giả sử cửa sổ `[10:00,10:05)` đã được phát thành `sum=100,count=1`. State dedup bị xóa vì TTL trong khi broker vẫn có thể replay `e-101`. Nếu worker nhận lại event sau TTL và xem như mới, tổng có thể tăng lên `200,count=2`.

Vì vậy thời hạn giữ trạng thái nhận diện/phiên bản cần tương thích với:

- Thời gian nguồn có thể redeliver/replay.
- `allowedLateness` và cách sửa cửa sổ đã phát.
- Thời gian giữ checkpoint và khả năng phục hồi sau outage dài.
- Quy tắc backfill/correction cho kỳ đã khóa.

Nếu phải giải phóng state sớm, cần một cơ chế dedup bền vững khác, giới hạn replay đã xác nhận hoặc chấp nhận và xử lý sai lệch theo hợp đồng. Không tuyên bố exactly-once effect vô thời hạn nếu marker bị xóa sau 24 giờ nhưng replay có thể diễn ra sau 30 ngày.

### Cửa sổ với correction

Nếu revision chuyển payment từ cửa sổ `W0` sang `W1`, hiệu lực đúng không phải “giữ một trong hai bản ghi”; nó là **rút đóng góp cũ ở W0, thêm đóng góp mới ở W1**, và cập nhật version atomically hoặc thông qua changelog có thể replay an toàn.

Watermark giúp điều phối thời điểm phát/cleanup theo event time, nhưng **watermark tự nó không dedup** và cũng không bảo đảm sink chỉ nhận một lần effect.

## 19. Phân tán, rescale và fencing: quyền ghi cũng là một phần của bảo đảm

Giả sử partition 7 được chuyển từ worker A sang worker B sau failover. A có thể chưa chết hẳn: mạng chập chờn khiến coordinator tưởng A mất, nhưng A vẫn có thể gửi partial hoặc ghi sink muộn.

Nếu chỉ dùng `workerId` để định danh, cả A và B có thể tin mình là owner hợp lệ. Cần một cơ chế **fencing token/ownership epoch**:

```text
Partition 7 / epoch 41 → Owner A
Failover: epoch 42       → Owner B

Sink chấp nhận ghi từ epoch 42
Sink từ chối ghi muộn của epoch 41
```

Fencing không thay idempotency key:

- **Fencing:** ngăn **owner cũ** tiếp tục ghi hiệu lực sau chuyển giao.
- **Idempotency:** ngăn **cùng đơn vị nghiệp vụ** bị áp dụng nhiều lần, kể cả bởi owner hợp lệ.
- **Ordering/version check:** ngăn revision cũ ghi đè revision mới.
- **Atomic commit:** bảo đảm marker, state và output cần thiết chuyển trạng thái nhất quán.

Một hệ có thể cần cả bốn. Chỉ “mỗi partition có một owner trên sơ đồ” không đủ để loại trừ split-brain hoặc response đến muộn trong lỗi mạng.

### Retry và shuffle trong cụm

Shuffle có thể chuyển lại partial khi task fail/retry; `SUM` không idempotent nên không thể merge tất cả partial nhận được. Coordinator nên xác định:

```text
(jobId, stageId, partitionId, inputSnapshotId)
    → một attempt/result được công nhận
```

Đối với streaming keyed state, checkpoint cần nhất quán giữa offset, state, timer, phiên bản routing và sink ở mức mà hệ thống cam kết. Đối với batch, dùng manifest kết quả theo phiên bản, không publish trước khi mọi partition hoàn tất.

## 20. Side effect ngoài database: không phải cái gì cũng rollback được

Một bước pipeline có thể gọi HTTP API để tạo thanh toán, gửi email, phát lệnh giao hàng hoặc cập nhật hệ khác. Đây là những **side effect** có thể không nằm trong transaction của báo cáo.

| Side effect | Nguy cơ khi retry | Hướng xử lý |
|---|---|---|
| `SUM/COUNT` vào DB | Cộng hai lần | Marker + update chung transaction |
| Gửi email | Hai email gửi cho người nhận | Idempotency key ở dịch vụ gửi hoặc ledger theo notification, chấp nhận giới hạn thực tế |
| Tạo khoản thanh toán | Bị thu tiền hai lần | API/provider có idempotency key, xác minh trạng thái trước retry |
| Gọi API làm giàu chỉ đọc | Tăng quota/chi phí dù output giống nhau | Cache, bounded retry và rate limit |
| Ghi vào hai database | Một nơi commit, nơi khác chưa | Outbox, CDC, reconciliation hoặc distributed transaction nếu được hỗ trợ |
| Upload file báo cáo | File dở dang, bản cũ bị ghi đè | Ghi staging, checksum, version và atomic publish khi filesystem hỗ trợ |

**Idempotent ở phía gọi không tự ngăn side effect ở phía nhận.** Nếu một HTTP request đã làm thay đổi trạng thái nhưng response bị mất, retry cần dùng **cùng idempotency key** mà provider thực sự hiểu, hoặc truy vấn trạng thái bằng business ID.

Ngay cả API được mô tả là “idempotent” vẫn có giới hạn về **phạm vi, TTL lưu khóa, HTTP method, tenant và payload conflict**. Phải xác nhận hợp đồng của đúng provider thay vì suy đoán.

### Tách effect kinh doanh khỏi telemetry

Có thể một event được xử lý lại khiến `handler_attempts` và `http_requests` tăng thêm — đó là metric/chi phí thực thi. Điều này không có nghĩa `payment_count` hay `revenue_usd` phải tăng. Ngược lại, không xóa metric retry để giả vờ công việc chỉ chạy một lần.

## 21. Retention, TTL và vòng đời khóa chống trùng

Giữ marker idempotency vô thời hạn có thể tốn lưu trữ rất lớn. Xóa marker quá sớm có thể cho phép một event cũ **có hiệu lực lần thứ hai** khi replay/backfill.

### Những khoảng thời gian cần xét

- Nguồn giữ message/replay được bao lâu?
- Consumer có thể downtime hoặc checkpoint lùi bao lâu?
- Outbox/inbox được giữ trong bao lâu?
- Báo cáo cũ có thể được backfill/rebuild không?
- Sự kiện có thể đến muộn sau window end bao lâu?
- Provider giữ idempotency key bao lâu và trả kết quả thế nào khi hết TTL?

**Ví dụ:** broker giữ message 7 ngày, nhưng hệ thống còn lưu bản snapshot có thể chạy lại sau 90 ngày. Nếu bảng marker chỉ giữ 7 ngày, cùng `eventId` trong một report version có thể được xem là mới sau 90 ngày. Có thể giải bằng:

1. Báo cáo có **version mới** khi rebuild và công bố theo snapshot, thay vì cộng delta vào bản cũ.
2. Lưu marker đủ lâu theo replay horizon thực tế.
3. Lưu event ledger/record identity bền vững để đối soát khi backfill.
4. Đảm bảo nguồn cũ không còn được áp vào cùng ranh giới effect sau khi marker đã hết hạn.

Không tự chọn TTL chỉ dựa trên memory/disk budget nếu nghiệp vụ yêu cầu bảo đảm chống trùng lâu hơn. Khi retention không thể đáp ứng, phải mô tả giới hạn và kế hoạch reconciliation.

## 22. Giám sát: đếm đúng những gì đang xảy ra

Một hệ thống chỉ báo “100% tasks succeeded” vẫn có thể **nhân đôi effect**. Cần quan sát tách lớp:

| Metric | Ý nghĩa |
|---|---|
| `sourceDeliveries` | Message được giao tới handler bao nhiêu lượt |
| `handlerAttempts` | Logic bắt đầu thực thi bao nhiêu lượt |
| `writeAttempts` | Lượt thử ghi tới sink |
| `dbCommittedEffects` | Đơn vị hiệu lực mới đã commit vào sink |
| `duplicatesSkipped` | Redelivery/attempt không tạo effect mới |
| `idConflicts` | Trùng ID nhưng payload/version mâu thuẫn |
| `failedAttempts` / `timeoutAttempts` | Chi phí và nguyên nhân retry |
| `sourceAcked` / `checkpointAge` | Tiến độ nguồn đã xác nhận |
| `inboxBacklog` / `outboxBacklog` | Work chưa đồng bộ tới/downstream |
| `effectiveEventsByReport` | Số event nghiệp vụ được công nhận trong phiên bản báo cáo |
| `sumGroupCounts` / `amountByGroup` | Phép đối soát với input đã chuẩn hóa |
| `reconciliationMismatches` | Sai lệch giữa kết quả hiện hành và oracle/rebuild |
| `duplicateAttemptRatio` | Tỷ lệ retry/replay gây chi phí nhưng không tăng effect |

Đừng ép một công thức `attempts = effective + duplicates` cho mọi hệ thống nếu còn **failed/in-flight/conflicting attempts**. Trong ví dụ Java không có lỗi ngoài trùng nên:

\[
8\ \mathrm{handlerAttempts}
=4\ \mathrm{applied}
+4\ \mathrm{duplicates}.
\]

Trong hệ thực, có thể cần:

\[
\mathrm{attemptsStarted}
=\mathrm{applied}
+\mathrm{duplicates}
+\mathrm{failed}
+\mathrm{stillInFlight}
+\mathrm{otherTerminalStates}
\]

với các nhóm được phân loại **loại trừ nhau** tại cùng thời điểm quan sát.

### Đối soát nghiệp vụ

Với dữ liệu nguồn sau validation, dedup và chọn revision hợp lệ:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected}.
\]

Nếu `recordsAccepted` được phân biệt tiếp theo trạng thái delivery:

\[
\mathrm{recordsAccepted}
=\mathrm{uniqueBusinessEvents}+\mathrm{duplicateDeliveries}
\]

**chỉ** khi mỗi delivery hợp lệ được phân loại vào một trong hai tập và không còn event đang chờ/khác loại.

Với mọi payment `PAID` còn hiệu lực đóng góp đúng một nhóm:

\[
\sum_k\mathrm{groupCount}[k]
=\mathrm{countOfEffectivePaidPayments},
\]

\[
\sum_k\mathrm{groupSum}[k]
=\sum_{\text{effective PAID payment}}\mathrm{amountUsd}.
\]

Nếu `JOIN` một-nhiều, `COUNT(DISTINCT)`, retraction hoặc reporting window xuất nhiều snapshot, phạm vi hai bất biến phải được điều chỉnh theo **ngữ nghĩa đang áp dụng**.

## 23. Kiểm thử sự cố: cố tình chạy lại, mất ACK và ghi trùng

### Ma trận kiểm thử tối thiểu

| Ca | Cách tạo tình huống | Kết quả đúng |
|---|---|---|
| Một event, một delivery | Xử lý bình thường | Một effect |
| Một event, ba delivery tuần tự | Phát lại cùng ID/payload | Một effect, hai duplicate |
| Hai delivery cùng ID đồng thời | Hai worker chạy vào cùng sink | Unique/transaction chọn một effect |
| Một ID, hai payload khác | Đổi amount nhưng giữ eventId | `ID_CONFLICT`, không âm thầm chấp nhận |
| Crash trước transaction | Ngắt trước khi ghi marker/effect | Retry tạo effect đúng một lần |
| Crash giữa marker và aggregate | Inject lỗi trước COMMIT | Rollback cả hai, không mất effect |
| DB COMMIT xong, mất ACK | Ngắt trước checkpoint nguồn | Replay không cộng trùng |
| DB commit response không chắc | Làm đứt kết nối ở COMMIT | Retry cùng idempotency key an toàn |
| ACK source trước DB commit | Cố tạo thứ tự sai | Test chứng minh nguy cơ mất effect; không triển khai |
| Hai speculative attempt cùng chunk | Cả hai tạo partial | Chỉ một partial/chunk có hiệu lực |
| Job rebuild report version mới | Cùng input, reportVersion khác | Báo cáo mới được dựng đúng, không bị marker bản cũ chặn |
| Retry outbox publisher | Cùng event gửi broker hai lần | Downstream inbox chỉ áp một effect |
| Xóa marker khi còn replay | Replay event sau TTL | Phát hiện giới hạn bảo đảm, có policy sửa |
| Event correction amount | Revision 1=100, revision 2=120 | Trạng thái cuối 120, không phải 220 |
| Correction đổi group/window | Payment chuyển khách/ngày | Rút nhóm cũ, thêm nhóm mới |
| Revision đến sai thứ tự | 3 trước 2 | Không để revision cũ ghi đè 3 |
| Sink là HTTP có side effect | Timeout sau request thành công | Retry cùng key hoặc xác minh trạng thái |
| Crash khi publish report snapshot | Một nửa nhóm đã ghi staging | Không công bố report version thiếu nhóm |
| Rescale/fencing | Owner cũ ghi muộn | Sink từ chối epoch cũ |
| Chunk có event trùng ở nhiều partition | Split/range sai | Nhận diện duplication, đối soát record coverage |

### Fault injection nên đặt đúng nơi

Không chỉ mock `process()` ném exception ngay từ đầu. Cần cố tạo lỗi ở những ranh giới nguy hiểm:

```text
1. Sau khi đọc event, trước khi bắt đầu transaction
2. Sau khi ghi marker, trước khi cập nhật aggregate
3. Sau khi cập nhật aggregate, trước COMMIT
4. Sau COMMIT, trước nhận response
5. Sau response, trước source ACK/checkpoint
6. Sau ACK, trước khi downstream nhìn thấy report version
7. Trong khi có hai attempt cùng ghi một idempotency key
```

Tại mỗi điểm, khôi phục hoặc replay rồi so **trạng thái bền vững** theo key. Hãy xác minh số ID trong inbox, `SUM/COUNT` từng nhóm, số chunk được nhận, snapshot version và tiến độ nguồn, không chỉ nhìn log “task complete”.

### Kiểm thử nhiều lịch thực thi

Với một nguồn sự kiện bất biến `E`:

```text
oracle = aggregate(uniqueEligibleEvents(E))

for each permutation / replay pattern / worker count:
    apply(deliveriesWithDuplicates, concurrentWorkers)
    assert persistedAggregate == oracle
    assert each effectiveEventId was applied once
```

Đây là **pseudocode kiểm thử**, không nên lấy việc hai hàm dùng cùng helper làm bằng chứng duy nhất. Với tập nhỏ, có đáp án tính tay và một oracle độc lập; với tập lớn, dùng reconciliation theo key/snapshot.

## 24. Quy trình thiết kế bảo đảm hiệu lực cho pipeline

1. **Định nghĩa kết quả nghiệp vụ:** event bất biến, trạng thái payment hiện hành, summary theo khách hay summary theo cửa sổ? Chọn một ngữ nghĩa rõ.
2. **Xác định đơn vị hiệu lực:** eventId, `(paymentId,revision)`, chunk, reportVersion hay output key; phân biệt các ID theo scope.
3. **Liệt kê các lần thực thi có thể lặp:** broker redelivery, timeout, retry, crash, rebalance, speculative execution và backfill.
4. **Chọn delivery/processing contract:** at-most/at-least và phạm vi exactly-once effect thực sự cần; xác định giới hạn ranh giới hệ thống.
5. **Thiết kế commit idempotent:** unique constraint/transaction cho marker + effect hoặc output absolute theo version; so fingerprint trùng.
6. **Chốt thứ tự ACK/checkpoint:** không ACK trước khi effect hoặc quyền sở hữu công việc đã bền vững ở nơi thích hợp.
7. **Xử lý thay đổi bản ghi:** version, before/after, retraction, tombstone, window-key migration và event đến sai thứ tự.
8. **Thiết kế side effect ngoài transaction:** outbox/inbox, provider idempotency key, trạng thái bù và reconciliation.
9. **Giữ quyền ghi đúng:** partition ownership, routing epoch/fencing, one-winner speculative result và atomic publish.
10. **Đặt retention/TTL:** bảo đảm không quên ID trong khi replay còn hợp lệ; có chính sách rebuild theo reportVersion.
11. **Quan sát hai lớp:** attempts/retries và effective effects, cùng checksum, group counts, pending và mâu thuẫn payload.
12. **Thử crash ở mọi cửa sổ lỗi:** đặc biệt sau commit trước ACK và khi hai attempt chạy đồng thời; kiểm chứng output từ snapshot nguồn.

**Một tài liệu thiết kế đầy đủ phải trả lời được:** “Công việc có thể chạy lại ở đâu, cùng một event được nhận diện bằng gì, ranh giới commit bảo vệ những thay đổi nào, sau crash sẽ replay từ đâu, và điều gì chứng minh kết quả cuối không mất hoặc nhân đôi đóng góp?”

## 25. Bài tập vận dụng

**Bài 1 — Phân biệt các loại lần đếm.** Một payment `p-01` được broker giao ba lần, handler chạy ba lần, hai lần gọi DB và một transaction tạo đóng góp `+100` đã commit. Hãy chỉ ra delivery count, handler count, write attempt count và effective contribution count. Nếu một transaction khác chỉ ghi log, có tính nó là đóng góp doanh thu không?

**Bài 2 — Crash sau commit.** Worker xử lý `e-01` và DB xác nhận commit, nhưng worker chết trước khi ACK. Vẽ timeline xử lý lại dưới at-least-once delivery, so kết quả nếu dùng `total += amount` thông thường và nếu dùng một transaction claim eventId + apply delta.

**Bài 3 — Java 17.** Chạy `ExecutionVsEffectExample` với pool 1, 3 và 8 thread. Tăng số lần phát lại mỗi event lên 10, tráo thứ tự delivery và xác nhận `SUM/COUNT` không đổi. Thêm một delivery có cùng `eventId` nhưng amount khác; chương trình phải báo `EVENT_ID_CONFLICT`, không coi đây là duplicate an toàn.

**Bài 4 — Phân tích transaction.** Với bảng `applied_events` và `customer_totals`, hãy chỉ ra hậu quả nếu ghi marker trước, aggregate sau bằng hai transaction độc lập; rồi đảo thứ tự. Giải thích vì sao unique constraint và cập nhật aggregate **cùng transaction** giải quyết cả hai cửa sổ lỗi.

**Bài 5 — Report version.** Một job tính doanh thu ngày 29/11 dùng `reportVersion=v1` rồi được chạy lại từ snapshot mới thành `v2`. Hãy thiết kế danh tính sự kiện, staging, manifest và publish để v2 được dựng đầy đủ mà không bị marker v1 chặn hoặc bị các task v1 ghi đè sau khi v2 đã có hiệu lực.

**Bài 6 — CDC và retraction.** Payment `p-01` qua revision 1 (`c-01,100`), revision 2 (`c-01,120`), revision 3 (`c-02,120`) và revision 4 `DELETE`. Hãy viết delta theo khóa và kết quả hiện hành sau từng revision. Nếu revision 2 đến sau revision 3, phải xử lý như thế nào?

**Bài 7 — Outbox/inbox.** Một ứng dụng ghi DB rồi phát event sang broker. Hãy mô tả những tình huống lỗi xảy ra nếu chỉ có hai API gọi nối tiếp, sau đó thiết kế transaction chứa business update + outbox và downstream inbox chống trùng. Phân biệt **publish nhiều lần** với **effect ở sink B một lần**.

**Bài 8 — Streaming window.** Một event thuộc `[10:00,10:05)` được xử lý lần đầu lúc 10:06 và replay lúc 10:15. Nếu marker dedup đã bị TTL xóa lúc 10:10, điều gì có thể xảy ra? Đề xuất TTL/replay contract, side output hoặc rebuild version để không cộng trùng sau late replay.

**Bài 9 — Speculative execution.** Chunk 7 được hai worker A và B cùng xử lý, mỗi worker ghi partial `(sum=250,count=5)`. Hãy thiết kế `(jobId,chunkId,attemptId)`, quyền sở hữu, marker một winner và cơ chế bảo vệ sink để tổng không trở thành `(500,10)`.

**Bài 10 — Kiểm chứng toàn pipeline.** Một nguồn có 10.000 message: 200 lỗi validation, 300 bản duplicate hợp lệ, 1.000 `PENDING` trong các event unique, các event unique còn lại là `PAID`. Hãy đặt rõ **thứ tự validation → dedup → filter**, tính số lượng ở từng bước rồi viết các bất biến cho `effectivePaidEvents`, `sum(groupCount)`, `duplicateAttempts` và số message chưa ACK. Giải thích tại sao số handler attempts không được dùng làm `COUNT(payment)`.

### Ghi nhớ

**Số lần logic được thực thi khác số lần kết quả nghiệp vụ có hiệu lực.** Một event có thể được nhận, xử lý, tính toán hoặc thử ghi nhiều lần vì retry, crash, rebalancing và speculation; điều đó không bắt buộc tạo nhiều đóng góp. Với `DATA_PROCESSING`, cần danh tính hiệu lực ổn định, marker và thay đổi trạng thái cùng ranh giới commit, ACK/checkpoint đúng thứ tự, version/retraction cho CDC, idempotent sink/outbox cho hệ ngoài và phép đối soát theo khóa. Chỉ gọi “exactly-once effect” khi đã nói rõ phạm vi và chứng minh rằng replay không làm mất hoặc nhân đôi kết quả.
