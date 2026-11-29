# Vì sao checkpoint riêng lẻ chưa bảo đảm mọi tác dụng phụ đúng một lần

## 1. Vấn đề: nhớ tiến độ khác với thực hiện tác dụng phụ đúng một lần

Trong module **DATA_PROCESSING**, dữ liệu được đọc từ collection, tệp, truy vấn hoặc luồng sự kiện; sau đó chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, batch, streaming hoặc các hệ xử lý phân tán. Pipeline có thể ghi **checkpoint** để tiếp tục từ tiến độ đã lưu sau lỗi: Kafka offset, CDC log position, file cursor, operator state, dedup state, cửa sổ và timer.

Nhưng pipeline còn làm thay đổi thế giới bên ngoài: cập nhật số dư, ghi sổ, gọi cổng thanh toán, tạo file báo cáo, gửi Kafka event, email, SMS hoặc webhook. Những thao tác có ảnh hưởng được quan sát bên ngoài phép tính thuần là **tác dụng phụ** (*side effects*).

**Checkpoint riêng lẻ không đồng nghĩa mọi tác dụng phụ đã được thực hiện đúng một lần.** Nó chỉ giúp bảo đảm tiến độ/trạng thái **trong phạm vi giao thức checkpoint**. Hành động ghi tới một database, payment API, object store hay email provider có thể commit độc lập với checkpoint. Sau crash, replay có thể tạo **bản ghi trùng**; nếu checkpoint tiến quá sớm, một side effect lại có thể bị **mất**.

Một tuyên bố “exactly-once” chỉ có ý nghĩa khi xác định rõ **effect nào, định danh logic nào, các hệ tham gia transaction nào, điều kiện lỗi/replay nào và thời hạn lưu idempotency ra sao**.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt delivery, state-processing, source checkpoint và external-effect guarantees.
2. Mô tả hai failure windows khi checkpoint nằm trước hoặc sau side effect.
3. Phân biệt at-most-once, at-least-once, exactly-once **theo phạm vi** và effectively-once.
4. Thiết kế business effect ID, idempotency ledger và kiểm tra payload conflict.
5. Áp dụng transaction chung, unique constraint, outbox/inbox hoặc transactional sink khi phù hợp.
6. Giải thích vì sao outbox, 2PC, checkpoint và retry **đều có giới hạn riêng**.
7. Xử lý crash, timeout không rõ commit, worker rebalance, duplicate, replay và dedup TTL.
8. Viết Java 17 minh họa, đối chiếu với SQL transaction và lập ma trận fault injection.
9. Đối soát đúng số effect trong batch/streaming phân tán và event-time corrections.

## 2. Tách source, state, effect và publication

| Lớp | Cần lưu/xác nhận gì? | Ví dụ | Không tự chứng minh điều gì? |
| --- | --- | --- | --- |
| **Source progress** | Nguồn đã được xử lý đến đâu | Kafka offset, file range, CDC LSN | Sink bên ngoài đã commit |
| **Processing state** | Trạng thái để tính tiếp | `sum`, `count`, `dedupSet`, timers | Email/API/DB effect được áp dụng một lần |
| **Effect progress** | Tác dụng phụ nào đã commit | Ledger row, charge ID, outbox ID | Source checkpoint đã kịp ghi |
| **Publication progress** | Phiên bản kết quả nào đang được xem | Current manifest/report version | Tất cả file staging đã được dọn |
| **Audit/provenance** | Chứng cứ liên kết input–output | Event ID, effect ID, run ID, policy version | Quy tắc nghiệp vụ đã đúng |

Ví dụ:

~~~text
Kafka partition-2 offset=100
  -> validate / normalize
  -> keyed aggregate
       -> ghi account balance ở database A
       -> gửi payment API
       -> phát receipt qua email
  -> checkpoint source offset/state
~~~

Các thao tác ghi DB, thanh toán và email **không mặc nhiên nằm trong một transaction** với checkpoint.

### 2.1. Các từ không được sử dụng thay cho nhau

- **Sent:** đã phát request.
- **Accepted:** đích đã nhận hoặc xếp hàng.
- **Committed:** đích đã ghi bền vững theo API/transaction contract.
- **Acknowledged:** worker nhận phản hồi; ACK có thể mất dù commit thành công.
- **Checkpointed:** engine lưu tiến độ có thể khôi phục.
- **Published:** output version đã hiện ra cho downstream/consumer.
- **Settled:** giao dịch nghiệp vụ hoàn tất theo nghĩa riêng của hệ thanh toán; không suy ra chỉ từ HTTP 200.

`CompletableFuture` hoàn thành hoặc `onNext` đã chạy không luôn đồng nghĩa tác dụng phụ đã commit. Phải đọc contract của sink/API.

## 3. Hai thứ tự commit đều có cửa sổ lỗi

Giả sử sự kiện logic `payment-101`, số tiền **10.00 USD**, nằm ở source offset 100. Mong muốn **cộng đúng 10.00 một lần**.

### 3.1. Effect trước checkpoint: nguy cơ lặp

~~~text
t0  Đọc offset 100, payment-101, amount=10.00
t1  UPDATE account SET balance = balance + 10.00
t2  Database COMMIT thành công
t3  Worker CRASH trước checkpoint offset=100
t4  Restart từ checkpoint cũ
t5  Đọc lại offset 100 và UPDATE thêm 10.00
~~~

Số dư có thể tăng **20.00 USD** vì replay lặp một side effect không idempotent. Kafka/broker phát lại là đúng theo cơ chế bảo vệ khỏi mất message; lỗi nằm ở ranh giới effect–checkpoint.

### 3.2. Checkpoint trước effect: nguy cơ mất

~~~text
t0  Đọc offset 100, payment-101, amount=10.00
t1  Đánh dấu checkpoint/source offset=100 đã xong
t2  Worker CRASH trước khi cập nhật database
t3  Restart sau offset=100
t4  Không còn replay payment-101 theo tiến độ thông thường
~~~

Số dư không được tăng. **Không thể giải quyết cả hai tình huống chỉ bằng đổi thứ tự** nếu hai hệ commit độc lập.

### 3.3. Ma trận ngắn

| Thứ tự | Crash giữa bước nào? | Kết quả có thể xảy ra |
| --- | --- | --- |
| Effect → checkpoint | Sau effect commit, trước checkpoint | Replay tạo effect trùng |
| Checkpoint → effect | Sau checkpoint, trước effect | Bỏ sót effect |
| Effect → checkpoint | Trước effect commit | Replay cần kiểm tra tình trạng commit mơ hồ |
| Idempotent effect → checkpoint | Sau effect commit, trước checkpoint | Replay vẫn xảy ra nhưng duplicate guard chặn áp dụng lại |
| Transaction chung source/state/sink | Giao thức có hỗ trợ và commit thành công | Có thể bảo đảm atomicity trong **phạm vi participant** |
| DB transaction + outbox | Sau DB commit, trước dispatch | Ý định gửi không mất, nhưng dispatch có thể lặp |

Chỉ test happy path “đọc thành công → ghi thành công → checkpoint thành công” chưa chứng minh các failure windows đã được xử lý.

## 4. Các mức bảo đảm: định nghĩa đúng phạm vi

| Thuật ngữ | Ý nghĩa | Hệ quả khi lỗi |
| --- | --- | --- |
| **At-most-once delivery/effect** | Tối đa một lần xử lý theo chính sách | Có thể mất |
| **At-least-once delivery** | Replay/retry để không bỏ qua khi chưa xác nhận | Cùng event có thể được nhận nhiều lần |
| **Exactly-once state** | Một logical input được phản ánh đúng một lần trong state do engine/checkpoint quản lý | External effects ngoài giao thức vẫn có thể lặp |
| **Exactly-once effect** | Một business effect được áp dụng đúng một lần với identity, phạm vi và giả định đã xác định | Cần transaction hoặc guard bền vững, xử lý race/timeout |
| **Effectively-once** | Có thể có nhiều attempts nhưng kết quả business không khác một lần áp dụng | Nhờ idempotency và reconciliation |

### 4.1. Một logical event có nhiều attempts

~~~text
source occurrence   = (topic, partition, offset)
logical event       = (sourceSystem, eventId)
processing attempt  = (runId, workerId, attemptNumber)
business effect     = (effectType, businessOperationId)
result revision     = (windowKey, outputVersion)
~~~

`eventId` là danh tính của event, còn `attemptNumber` là danh tính lần thử. Nếu dùng `attemptNumber` làm idempotency key, mỗi retry có key mới và mất tác dụng chống nhân đôi.

Cùng một event có thể phát sinh **nhiều effect hợp lệ**, chẳng hạn `POST_LEDGER` và `SEND_RECEIPT`. Khi đó ID chống trùng phải có **effect scope**, không dùng một eventId toàn cục để bỏ nhầm effect thứ hai.

### 4.2. Tính đúng business khác số lần gọi API

Một request charge có thể được gửi hai lần nhưng API đích trả về cùng `chargeId` nhờ idempotency key; business charge chỉ xảy ra một lần. Ngược lại, email vẫn có thể được gửi hai lần dù ledger chỉ ghi một hàng. “Exactly-once” phải nêu rõ **tác dụng phụ nào đã được bảo vệ**.

## 5. Checkpoint thực sự giúp gì?

Một checkpoint đúng thiết kế có thể bao gồm:

- Source progress theo partition/range.
- Operator state: count/sum, dedup, keyed state, windows, timers.
- Inflight data hoặc barrier alignment theo semantics của engine.
- Watermark và metadata cần restore khi hệ hỗ trợ.
- Snapshot/run/plan version để tái lập hoặc bàn giao sau rebalance.

Checkpoint **không tự**:

- Buộc SMTP/payment API tham gia transaction.
- Hoàn tác email đã gửi.
- Tạo unique constraint trong DB đích.
- Xác định timeout có nghĩa request đã commit hay chưa.
- Biến hai hệ DB khác nhau thành một transaction.
- Bảo vệ khỏi bug chọn sai khóa, currency hay nghiệp vụ correction.
- Đảm bảo idempotency ledger không hết hạn trước replay.
- Giữ report manifest nhất quán với file staging nếu không có publication protocol.

Một số engine có thể **tích hợp checkpoint với transactional sink/2PC**, tạo bảo đảm mạnh trong phạm vi connector tương ứng. Bài này phân tích **checkpoint riêng lẻ không có sự phối hợp đó**. Không phủ nhận các nền tảng có giao thức mạnh hơn.

### 5.1. Điểm commit của sink là ranh giới cần chứng minh

Nếu state snapshot chứa `sum=10.00`, trong khi database ngoài đã cộng 10.00 nhưng chưa được quản lý theo giao thức chung, checkpoint không tự biết việc cộng đó. Khi replay, state có thể được restore đúng nhưng side effect tiếp tục sai.

Cần phân biệt **snapshot nhất quán nội bộ** với **atomic commit trên mọi nơi có tác dụng phụ**.

## 6. Idempotency: chấp nhận replay nhưng không nhân đôi effect

Một thao tác `f` là idempotent khi lặp lại không đổi kết quả so với một lần:

\[
f(f(x))=f(x).
\]

Ví dụ:

- `balance = balance + 10` **không idempotent**.
- `SET status='PAID'` có thể idempotent với cùng revision, nhưng cần guard để không ghi đè revision mới hơn.
- `UPSERT(balance=100, version=5)` có thể an toàn nếu 100 là snapshot đúng của version 5 và có compare-and-set/guard.
- `INSERT ON CONFLICT DO NOTHING` giúp bỏ duplicate row khi unique key đúng, nhưng **không được nuốt payload conflict**.
- `sendEmail` không idempotent nếu provider không có cơ chế idempotency/dedup.

### 6.1. Khóa idempotency có nguồn gốc nghiệp vụ

Một khóa minh họa:

~~~text
effectId = (sourceSystem, eventId, effectType, targetAccount)
~~~

Với một payment có hai ledger legs, dùng ID riêng ổn định cho `DEBIT` và `CREDIT`. Với report correction, dùng `(windowKey, correctionId)` hoặc `(windowKey, revision)` theo contract.

Tránh sinh key từ `Instant.now()`, `UUID.randomUUID()` ở mỗi attempt, worker ID, batch index có thể đổi hoặc `attemptNumber`. Những key này làm một effect logic trở thành nhiều effect khác nhau sau retry.

### 6.2. Duplicate chính xác khác conflict

~~~text
effectId=pay-101, account=A, amount=10.00 -> APPLY
effectId=pay-101, account=A, amount=10.00 -> DUPLICATE
effectId=pay-101, account=A, amount=20.00 -> CONFLICT
~~~

Guard tốt lưu identity + dữ liệu cần kiểm tra hoặc payload fingerprint canonical. Cùng ID nhưng amount/currency/account khác phải được điều tra, không âm thầm bỏ như duplicate. Fingerprint cần canonical serializer/schema version và không dùng worker timestamp biến đổi giữa attempts.

### 6.3. Bền vững và retention

Một `HashSet` trong JVM chỉ bảo vệ tới khi process chết. Nếu hai workers đồng thời xử lý cùng event, cả hai có thể cùng không thấy ID và thực hiện effect. Production cần unique constraint, conditional insert hoặc giao thức atomic có phạm vi liên worker.

Nếu broker có thể replay sau 7 ngày nhưng idempotency key chỉ giữ 1 giờ, replay sau TTL có nguy cơ tạo effect mới. Retention cần phù hợp **replay/backfill/correction horizon** và quy định nghiệp vụ; với ledger tài chính có thể cần danh tính transaction lưu dài hạn thay vì cache ngắn.

## 7. Java 17: mô phỏng crash và replay của một payment

Ví dụ Java 17 dưới đây cố ý dùng hai mô hình:

1. `UnsafeWorkflow` cho thấy lỗi **effect-first** và **checkpoint-first**.
2. `SimulatedEffectStore` mô phỏng một **external store sống sót khi worker bị tạo lại**; nó kiểm tra event ID và nội dung trước khi apply.

**Quan trọng:** đây là mô phỏng in-memory. `synchronized` và `HashMap` không tự bền vững qua JVM crash, không cung cấp transaction giữa nhiều JVM và không bảo vệ network side effects. Trong ví dụ, `SimulatedEffectStore` được cố ý **giữ nguyên đối tượng** khi tạo `Worker` mới, để minh họa hành vi mong muốn từ một database có transaction/unique constraints.

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class CheckpointVsEffectExample {

    record Payment(
        String eventId,
        String accountId,
        String currency,
        BigDecimal amount
    ) {}

    static Payment payment(
            String id, String account, String amount) {
        return new Payment(
            id, account, "USD", new BigDecimal(amount));
    }

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.eventId() == null
                || p.eventId().isBlank()
                || p.accountId() == null
                || p.accountId().isBlank()
                || !"USD".equals(p.currency())
                || p.amount() == null
                || p.amount().signum() <= 0
                || p.amount().scale() != 2) {
            throw new IllegalArgumentException("Invalid payment");
        }
    }

    static final class UnsafeWorkflow {
        int checkpointedOffset = 99;
        BigDecimal externalBalance = BigDecimal.ZERO;

        void effectFirst(Payment p) {
            validate(p);
            externalBalance =
                externalBalance.add(p.amount());
            // CRASH ở đây: checkpoint vẫn = 99.
        }

        void checkpointFirst() {
            checkpointedOffset = 100;
            // CRASH ở đây: effect chưa được thực hiện.
        }
    }

    // Mô phỏng store bền vững bên ngoài worker,
    // chứ KHÔNG là durable database thật.
    static final class SimulatedEffectStore {
        private final Map<String, Payment> applied =
            new HashMap<>();
        private final Map<String, BigDecimal> balances =
            new HashMap<>();

        synchronized boolean applyOnce(Payment p) {
            validate(p);
            Payment earlier = applied.get(p.eventId());
            if (earlier != null) {
                if (!earlier.equals(p)) {
                    throw new IllegalStateException(
                        "Same eventId, conflicting payload");
                }
                return false; // Exact duplicate.
            }

            balances.merge(
                p.accountId(), p.amount(), BigDecimal::add);
            applied.put(p.eventId(), p);
            return true;
        }

        synchronized BigDecimal balance(String accountId) {
            return balances.getOrDefault(
                accountId, BigDecimal.ZERO);
        }

        synchronized int uniqueCount() {
            return applied.size();
        }
    }

    static final class Worker {
        private final SimulatedEffectStore store;
        private int checkpointedOffset;

        Worker(SimulatedEffectStore store, int offset) {
            this.store = Objects.requireNonNull(store);
            checkpointedOffset = offset;
        }

        void consume(int offset, Payment p, boolean crash) {
            if (offset <= checkpointedOffset) {
                return;
            }

            store.applyOnce(p);

            if (crash) {
                throw new IllegalStateException(
                    "Simulated worker crash after effect");
            }

            checkpointedOffset = offset;
        }

        int checkpoint() {
            return checkpointedOffset;
        }
    }

    public static void main(String[] args) {
        Payment e101 = payment(
            "pay-101", "account-A", "10.00");
        Payment e102 = payment(
            "pay-102", "account-A", "20.00");

        UnsafeWorkflow unsafeEffectFirst =
            new UnsafeWorkflow();
        unsafeEffectFirst.effectFirst(e101);
        unsafeEffectFirst.effectFirst(e101); // replay
        System.out.println(
            unsafeEffectFirst.externalBalance); // 20.00

        UnsafeWorkflow unsafeCheckpointFirst =
            new UnsafeWorkflow();
        unsafeCheckpointFirst.checkpointFirst();
        System.out.println(
            unsafeCheckpointFirst.checkpointedOffset); // 100
        System.out.println(
            unsafeCheckpointFirst.externalBalance); // 0

        // Giữ external simulated store khi tạo Worker mới.
        SimulatedEffectStore store =
            new SimulatedEffectStore();

        Worker firstAttempt = new Worker(store, 99);
        try {
            firstAttempt.consume(100, e101, true);
        } catch (IllegalStateException expected) {
            System.out.println(expected.getMessage());
        }

        // Restore checkpoint cũ = 99, replay offset 100.
        Worker secondAttempt = new Worker(store, 99);
        secondAttempt.consume(100, e101, false);
        secondAttempt.consume(101, e102, false);

        System.out.println(secondAttempt.checkpoint()); // 101
        System.out.println(
            store.balance("account-A")); // 30.00
        System.out.println(store.uniqueCount()); // 2
    }
}
~~~

### 7.1. Kết quả mong đợi

- Unsafe effect-first: một logical payment 10.00 được cộng hai lần, thành **20.00 USD**.
- Unsafe checkpoint-first: offset đã được đánh dấu **100**, nhưng số dư còn **0** vì effect chưa thực hiện.
- Với guard `applyOnce` trong store giả lập, `pay-101` được gọi hai lần nhưng apply một lần; cộng `pay-102` tạo tổng **30.00 USD**, count unique=2.
- Kết quả cuối của ví dụ không phụ thuộc vào số lần gọi `consume` cho cùng eventId, miễn nội dung giống và ledger chưa mất.

### 7.2. Tại sao code không chứng minh exactly-once thật?

`synchronized` chỉ giới hạn thread đi qua **cùng instance** trong một JVM. `HashMap` mất khi process chết; nếu hai JVM dùng hai map, cả hai đều có thể áp dụng effect. Ngoài ra, một JVM chết giữa `balances.merge` và `applied.put` không có transaction rollback tự động.

Trong production phải thay phần `SimulatedEffectStore` bằng **atomic business effect + idempotency ledger** trong database/state store bền vững, hoặc giao thức giao dịch được hỗ trợ. Worker vẫn cần checkpoint nguồn đúng **theo từng partition** và kiểm soát concurrent attempts.

### 7.3. Stream API không tạo exactly-once

~~~java
// Đoạn minh họa: payments và gateway là biến ứng dụng.
payments.stream().forEach(
    p -> gateway.charge(p.eventId(), p.amount()));
~~~

`Stream.forEach` không có checkpoint/transaction/idempotency. Dùng `parallelStream()` còn làm thứ tự hoàn thành khó dự đoán hơn và có thể có nhiều side effects inflight. Các phép `map/filter/reduce/groupingBy` thuần có thể replay và tính lại; một HTTP charge trong `forEach`, `peek`, collector hoặc callback không tự có tính chất đó.

## 8. SQL transaction: ghi marker cùng business update

Với database hỗ trợ transaction và unique constraint, có thể lưu **idempotency marker** cùng **effect thực** trong một transaction.

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE applied_effect (
    effect_type TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    account_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (effect_type, event_id)
);

CREATE TABLE account_balance (
    account_id TEXT NOT NULL,
    currency CHAR(3) NOT NULL,
    balance NUMERIC(20, 2) NOT NULL DEFAULT 0,
    PRIMARY KEY (account_id, currency)
);
~~~

`payload_sha256` ở đây là fingerprint của **canonical payload có ý nghĩa nghiệp vụ** (effect, account, currency, amount...), không chứa attemptNo hay receivedAt thay đổi theo lần nhận.

### 8.1. Pseudocode giao dịch có điều kiện

~~~text
BEGIN TRANSACTION

INSERT INTO applied_effect(effectType, eventId, payloadHash, account)
  ON CONFLICT DO NOTHING RETURNING eventId

IF inserted one row:
    INSERT/UPDATE account_balance with +amount
    COMMIT marker AND balance update atomically
ELSE:
    READ existing marker
    IF payload hash/content matches:
        treat as DUPLICATE; DO NOT add money
    ELSE:
        treat as CONFLICT; DO NOT add money
    COMMIT/ROLLBACK according to audit policy

AFTER database commit:
    source progress may be checkpointed
    if crash before checkpoint: replay uses same effectId
~~~

Minh họa SQL cho nhánh **marker mới được insert thành công**:

~~~sql
BEGIN;

INSERT INTO applied_effect(
    effect_type, event_id, payload_sha256, account_id
)
VALUES (
    'POST_CREDIT', 'pay-101', :canonical_hash, 'account-A'
)
ON CONFLICT DO NOTHING
RETURNING event_id;

-- CHỈ nếu INSERT tạo đúng một row mới:
INSERT INTO account_balance(account_id, currency, balance)
VALUES ('account-A', 'USD', 10.00)
ON CONFLICT (account_id, currency)
DO UPDATE
SET balance = account_balance.balance + EXCLUDED.balance;

COMMIT;
~~~

**Không chạy UPDATE vô điều kiện** khi INSERT marker không trả row. Logic ứng dụng phải kiểm tra `RETURNING`, và nhánh conflict phải kiểm tra payload. Dùng prepared statement để truyền dữ liệu; trong thực tế còn cần isolation/locking, validate amount/currency, tenant scope và xử lý SQL retries/deadlocks.

### 8.2. Tại sao giải pháp này chịu được replay?

Nếu DB transaction đã commit nhưng Kafka checkpoint chưa kịp ghi, replay với cùng `(effectType,eventId)` gặp unique marker đã tồn tại. Worker **không cộng tiền lần nữa**. Như vậy nguồn có thể **at-least-once delivery** còn kết quả số dư là **effectively-once** theo identity/retention được thiết kế.

Trường hợp marker insert thành công nhưng cập nhật balance thất bại phải **rollback cả marker**; nếu không, replay sẽ nghĩ effect đã xảy ra dù balance chưa đổi.

### 8.3. Transaction một DB không bao gồm mọi hệ thống

Transaction PostgreSQL không tự bao gồm Kafka topic khác, email, payment API, object storage hoặc một database khác. Nếu source progress cũng được ghi **trong cùng database transaction** với business update, có thể có phạm vi atomicity rộng hơn; nhưng nếu offset do broker quản lý ở hệ khác, checkpoint commit vẫn có ranh giới riêng. Replay và idempotency vẫn là công cụ thiết yếu.

## 9. Transactional outbox và inbox

**Transactional outbox** giúp giữ **business update + ý định phát event** trong cùng transaction database, thay vì update DB thành công rồi gửi event ra broker theo một bước hoàn toàn rời rạc.

~~~mermaid
flowchart LR
    A["Input event"] --> B["DB transaction"]
    B --> C["Business state / ledger"]
    B --> D["Outbox row"]
    D --> E["Dispatcher / CDC"]
    E --> F["Broker / HTTP"]
    F --> G["Inbox/dedup ở đích"]
    G --> H["Business effect ở đích"]
~~~

Một quy trình:

1. Trong cùng transaction, ghi state + outbox row có `outboxId` ổn định.
2. Commit DB: **ý định gửi đã bền vững**.
3. Dispatcher/CDC đọc outbox và phát message.
4. Khi đích nhận và xác nhận theo contract, đánh dấu dispatch progress.
5. Dispatcher có thể crash sau khi gửi nhưng trước khi đánh dấu sent.
6. Sau restart, outbox sẽ được gửi lại.
7. Đích cần **idempotency/inbox** để duplicate delivery không tạo effect lặp.

### 9.1. Vì sao outbox chưa đủ?

Outbox bảo đảm **business state và ý định gửi** không bị tách rời; nó **không tự bảo đảm downstream chỉ nhận một lần**. Nếu HTTP request đã tạo charge nhưng response mất, dispatcher có thể gửi lại.

**Inbox** ở đích thường dùng unique `(source,messageId)` và ghi inbox marker + business effect **cùng transaction**, rồi trả duplicate-success nếu message đến lại. Nếu payload cùng ID nhưng khác nội dung, phải báo conflict.

### 9.2. Outbox ordering

Nếu nhiều updates trên cùng order, outbox cần `orderId`, source revision/sequence và commit order có thẩm quyền. Nhiều dispatchers song song có thể hoàn tất khác thứ tự; cần partition theo entity hoặc version guard. Timestamp precision hữu hạn không tự làm total order khi hai messages cùng thời gian.

### 9.3. Bảng gợi ý

~~~sql
CREATE TABLE outbox_message (
    outbox_id TEXT PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    aggregate_revision BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inbox_message (
    source_system TEXT NOT NULL,
    message_id TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (source_system, message_id)
);
~~~

`outbox.status` có thể là `PENDING/SENT/RETRY`, nhưng không nên diễn giải `SENT` là đích đã commit business effect nếu protocol chỉ xác nhận broker đã nhận. Có thể lưu một trạng thái `CONFIRMED_BY_DESTINATION` riêng khi có bằng chứng.

## 10. Transactional sink, 2PC và phạm vi bảo đảm

Một số stream processors phối hợp checkpoint với **transactional sink** hoặc mô hình hai pha:

1. **Prepare/pre-commit:** sink chuẩn bị transaction tương ứng với một checkpoint.
2. **Commit/abort:** coordinator quyết định commit khi checkpoint an toàn theo giao thức.

Khi **tất cả participant liên quan hỗ trợ** và recovery/fencing được thiết kế đúng, cơ chế này có thể bảo đảm exactly-once effect **trong phạm vi các participant đó**.

### 10.1. Điều kiện thực tế

- Sink phải có transaction/prepare-commit phù hợp hoặc adapter được kiểm chứng.
- Coordinator và metadata checkpoint phải durable.
- Transaction timeout, abort, retained transactions và recovery phải được giải quyết.
- Worker cũ không được commit sau rebalance; cần fencing/generation.
- Thời gian giữ giao dịch không được phá giới hạn DB/broker hoặc gây lock quá lâu.
- Không tuyên bố một email/SMS/HTTP call ngoài transaction cũng exactly-once.

### 10.2. Chi phí và giới hạn

2PC có thể tăng latency, chiếm tài nguyên khi transaction còn mở và phức tạp khi coordinator lỗi. Nhiều API bên ngoài không hỗ trợ prepare/commit hoặc không thể rollback side effects đã quan sát.

Một phần mềm có hai hàm `prepare()` và `commit()` không tự trở thành distributed transaction thật; phải có **protocol, durable decision log, participant contract và recovery**. Trong nhiều nghiệp vụ, at-least-once + idempotent sink + outbox/inbox + reconciliation thực tế hơn.

## 11. Timeout không rõ commit: trạng thái IN_DOUBT

Một lệnh thanh toán có thể đã thành công tại provider dù worker không nhận được ACK:

~~~text
Worker                         Payment API
   | -- charge(operationId=K) --> |
   |                              | commit charge
   | <--- response lost / timeout X
   |
   | Không biết charge đã xảy ra hay chưa.
~~~

**Timeout không chứng minh chưa ghi**, và cũng không chứng minh đã ghi. Trạng thái phù hợp là **UNKNOWN/IN_DOUBT** tới khi có thể xác nhận.

### 11.1. Cách xử lý

1. Tạo **operationId/idempotencyKey ổn định** từ nghiệp vụ, lưu `PENDING` và request fingerprint bền vững.
2. Gửi request theo contract của provider.
3. Nếu timeout, tra trạng thái bằng `operationId` hoặc transaction reference khi API hỗ trợ.
4. Nếu đã committed và payload khớp, đánh dấu confirmed.
5. Nếu chưa có effect và provider đảm bảo retry idempotent, gửi lại **cùng key** với backoff.
6. Nếu không xác định được, giữ IN_DOUBT, cảnh báo và chạy reconciliation/thủ công.
7. Không tạo key mới mỗi lần thử nếu đó là cùng một logical charge.
8. Không công bố “đã thanh toán” chỉ từ việc đã gửi request.

### 11.2. Provider idempotency có phạm vi và thời hạn

Một provider có thể lưu idempotency key vài giờ/ngày hoặc giới hạn theo account/endpoint. Không suy ra key tồn tại vĩnh viễn; cần biết retry horizon, key scope, điều kiện payload matching và khả năng query kết quả.

### 11.3. Vì sao email/SMS khó đạt đúng một lần tuyệt đối?

Sau khi gửi email thành công nhưng mất ACK, retry có thể gửi hai email. Nếu provider không có idempotency và không cho tra theo operation ID, **không có cách tổng quát chắc chắn** để phân biệt gửi thành công với thất bại sau timeout. Có thể chọn at-most-once attempt (có thể mất), at-least-once notification (có thể trùng), hoặc thay đổi hệ thống/provider để hỗ trợ dedup. Không hứa exactly-once cho tác dụng phụ không thể xác nhận/dedup.

## 12. Từng tác dụng phụ cần một chiến lược riêng

| Tác dụng phụ | Cơ chế phù hợp | Điểm phải kiểm chứng |
| --- | --- | --- |
| Cộng số dư DB | Idempotency marker + update cùng transaction | Unique effect ID, amount/currency, concurrent commits |
| Ghi ledger debit/credit | Double-entry + unique business operation/leg IDs | Atomicity của các legs và reconciliation |
| Gửi event ra broker | Transactional producer khi được hỗ trợ, outbox hoặc event ID | Downstream dedup, source-to-sink scope |
| Gửi HTTP charge | Provider idempotency key + query/reconcile | Scope, retention, ambiguous timeout |
| Gửi email/SMS | Provider dedup nếu có; outbox và chọn delivery policy | Có thể có duplicate bên ngoài |
| Cập nhật search index | Versioned upsert, external version/sequence | Old replay không ghi đè new |
| Cập nhật cache | Invalidate/versioned write | Cache stale và race update |
| Ghi file Parquet | Unique attempt path + manifest commit | File staging không bị coi là published |
| Báo cáo ngày/window | Versioned snapshot/upsert/retraction | Không cộng lại các snapshot revision |
| Webhook | Stable event ID + inbox ở receiver nếu kiểm soát | Retry và duplicate receiver effects |
| Tạo ticket/CRM record | External idempotent create hoặc lookup by external ID | Không tạo hai ticket cho cùng operation |

**Không có một checkpoint duy nhất bảo vệ đồng đều mọi dòng trên.** Cần đánh giá từng effect theo business criticality và khả năng giao dịch của hệ đích.

## 13. Source progress: offset, file cursor và checkpoint khi xử lý song song

Trong hệ xử lý thực tế, một checkpoint thường lưu **vị trí**. Nhưng “offset mới nhất đã thấy” không nhất thiết là “mọi record trước đó đã commit an toàn”.

### 13.1. Kafka offsets theo từng partition

Kafka có offset trong từng topic partition, ví dụ:

~~~text
topic=payments
partition 0: offset 100, 101, 102, ...
partition 1: offset 200, 201, 202, ...
~~~

Không có một `maxOffset` toàn topic dùng để tuyên bố mọi partition đều an toàn. Nếu xử lý song song trong partition 0:

~~~text
offset 100 -> sink commit
offset 101 -> sink đang pending
offset 102 -> sink commit
~~~

Không thể commit tiến độ như thể **101 cũng xong** chỉ vì 102 đã hoàn tất. Cần theo dõi **vị trí liên tiếp đã hoàn thành** (*contiguous committed frontier*) theo mỗi partition và xử lý những holes do async tasks.

### 13.2. Source ack sớm chỉ sau enqueue

Một flow dễ sai:

~~~text
poll 500 records
 -> put vào BlockingQueue trong RAM
 -> commit Kafka offsets ngay
 -> worker process crash
~~~

Queue RAM biến mất, trong khi nguồn tin rằng đã hoàn tất. Đây là **mất record**, không phải giải quyết bằng tăng queue size hay số checkpoint.

Phải gắn source commit với **kết quả sink/error-path durable** theo contract. Nếu queue không bền vững, việc enqueue chưa phải cơ sở đủ để xác nhận source.

### 13.3. JDBC/file batch

Với tệp đầu vào:

- Lưu `inputSnapshotId`, file version/checksum và record ranges đã commit.
- Không checkpoint `lineNumber=10.000` nếu các lines trước còn trong asynchronous sink buffer chưa ghi.
- Nếu file CSV có quoted newline, byte offsets phải trỏ đúng **record boundaries**, không cắt giữa bản ghi.
- File bị thay đổi giữa attempt 1 và 2 có thể làm checkpoint cũ không còn ý nghĩa; retry cùng run cần snapshot bất biến.
- Nếu một partition fail, không publish final manifest thiếu part bắt buộc.

Với JDBC cursor, cần snapshot isolation hoặc ranh giới truy vấn có thể tái lập khi dữ liệu nguồn thay đổi. Một cursor đọc qua các lần retry không tự bảo đảm cùng tập bản ghi nếu transaction/snapshot khác.

### 13.4. CDC không dùng event time làm commit order

CDC có thể mang `before/after`, source transaction ID, LSN/log position và event time nghiệp vụ. Dùng **source revision/sequence** để chọn thay đổi mới nhất trong miền được bảo đảm. Dùng event time/effective time để quyết định bản ghi thuộc ngày/cửa sổ nào.

Checkpoint ở CDC source không bảo đảm side effect ngoài nếu event update đã tới sink nhưng nguồn checkpoint chưa commit; cần version guard/idempotency tương ứng.

## 14. Async side effects và speculative execution

Một số pipeline có nhiều HTTP/DB requests đang chạy song song. Gọi `future.complete()` hoặc `request(n)` không mặc nhiên là sink đã durable.

### 14.1. Một race khi checkpoint đi trước future

~~~text
t0  Worker nhận e1, e2, e3
t1  Gửi ba async DB writes
t2  Future(e3) xong trước, future(e2) chưa xong
t3  Worker tính max offset=3 và checkpoint
t4  Worker crash, e2 chưa commit
~~~

Nếu restore sau offset 3, e2 có thể mất. Phải xác nhận **mọi vị trí liên tiếp** đã đạt trạng thái cần thiết, không chỉ future ở offset lớn nhất.

### 14.2. Giới hạn số request inflight

Dùng bounded queue, semaphore hoặc demand `Flow.Subscription.request(n)` để điều tiết downstream; nhưng **backpressure khác acknowledgement**:

- Demand cho phép publisher phát thêm item.
- Permit cho phép thêm một request đang thực thi.
- Future completion biểu thị bước API cam kết hoàn tất theo contract.
- Source checkpoint nói rằng tiến độ đã lưu bền vững.
- Business effect commit có thể là một bước khác nữa.

Nếu API báo timeout sau khi commit, release permit rồi retry **phải** đi qua idempotency/reconciliation, không gửi effect mới với key mới.

### 14.3. Speculative/retry execution

Một batch task chậm có thể bị chạy lại ở worker thứ hai. Nếu hai attempts cùng ghi vào đường output cố định và thực hiện tác dụng phụ trực tiếp, có thể xuất hiện hai writer đang tranh cùng dữ liệu.

Cần:

- `logicalPartitionId` và `attemptId` riêng.
- Output staging riêng theo attempt.
- Chỉ một winner theo commit protocol/manifest.
- Fencing hoặc conditional commit ngăn stale attempt.
- Idempotency ledger cho external effects.
- Cleanup staging sau khi an toàn, không xóa file đang được consumer sử dụng.

Không dùng `taskId` hoặc `attemptId` thay business eventId khi dedup external charge.

## 15. Batch output: staging, manifest và atomic publication

Batch xử lý một dataset hữu hạn, nhưng vẫn có thể nhân đôi tác dụng phụ khi retry hoặc merge output từ nhiều attempts.

### 15.1. Mẫu sai

~~~text
run-42, partition-1, attempt-1:
  writes report/part-1.csv
  crashes before checkpoint

run-42, partition-1, attempt-2:
  appends to report/part-1.csv
  checkpoint succeeds
~~~

Nếu cả hai attempts append cùng file, kết quả có thể có record trùng hoặc bị hỏng. Checkpoint của attempt 2 không làm phần ghi dở của attempt 1 biến mất.

### 15.2. Mẫu staging và publish

~~~text
inputSnapshot=payments-s42
logicalPartition=1
attempt-1 writes staging/run-42/p1/a1/part.csv
attempt-2 writes staging/run-42/p1/a2/part.csv

Commit protocol chooses exactly one valid attempt for p1.

finalManifest(run-42, version=1):
  p0 -> staging/run-42/p0/a1/part.csv
  p1 -> staging/run-42/p1/a2/part.csv
  p2 -> staging/run-42/p2/a1/part.csv

Publish current pointer -> manifest version=1
~~~

Các bước quan trọng:

1. Ghi file có danh tính attempt riêng, hoàn tất bytes/checksum.
2. Ghi metadata `rowCount`, `checksum`, `inputSnapshotId`, `partitionPlanVersion`.
3. Chọn **một output hợp lệ cho mỗi logical partition**.
4. Chỉ publish manifest khi đủ required partitions và đối soát.
5. Đổi con trỏ `current` bằng một thao tác atomic/conditional được nơi lưu hỗ trợ; nếu không, dùng version protocol riêng.
6. Retry publish cùng version phải idempotent, không append thêm logical rows.
7. Cleanup staging riêng và có retention để phục hồi.

### 15.3. Rename không phải lúc nào atomic

Một file system có atomic rename trong một namespace nhất định, nhưng object storage và các connector khác có semantics khác. Đừng mặc định “rename folder staging sang final” là transaction atomic cho mọi storage. Có thể dùng **immutable versioned objects + manifest pointer** và conditional update có version guard nếu hệ đích hỗ trợ.

### 15.4. Full snapshot khác delta

Nếu report version 1 có total 100.00 và report version 2 đã sửa thành 105.00:

- Với **snapshot semantics**, consumer chọn bản v2 và xem 105.00.
- Với **delta semantics**, consumer áp dụng `+5.00` có correctionId ổn định.

Không cộng cả snapshot 100.00 và snapshot 105.00 thành 205.00. Checkpoint “đã xuất file v2” không tự giải thích cho consumer bản nào hiện hành.

## 16. Streaming windows, late events và correction side effects

Checkpoint nội bộ thường hỗ trợ khôi phục keyed/window state, nhưng xuất aggregate ra dashboard có thể cần versioning.

### 16.1. Một late event sau output ban đầu

~~~text
window=[10:00,10:05), customer=A, currency=USD
initial result v1: sum=10.00, count=1
late event e2: amount=5.00, eventTime=10:04
corrected v2: sum=15.00, count=2
~~~

Nếu worker đã gửi v2 thành công rồi crash trước checkpoint, nó có thể phát v2 lần nữa sau replay. Consumer phải nhận ra cùng `(windowKey,revision=2)` và không cộng snapshot hai lần. Nếu sink là append-only, cần retraction/delta có danh tính thay vì cộng mọi full snapshot.

### 16.2. Out-of-order không phải duplicate

Một late event mới thuộc cửa sổ cũ **không phải duplicate** chỉ vì event time nhỏ hơn watermark hoặc đã có output v1. Ngược lại, replay đúng cùng eventId sau checkpoint fail **là duplicate logical event** dù thời điểm xử lý đã khác.

Cần tách hai phép kiểm tra:

1. Event này đã được áp dụng trước đó chưa?
2. Event mới này có được phép sửa window theo grace/business policy không?

Checkpoint không tự tạo quyết định late-data đúng về nghiệp vụ nếu `allowedLateness`, `stateTTL` hoặc output semantics chưa được định nghĩa.

### 16.3. UPDATE/DELETE có thể cần retract

Một CDC UPDATE có thể chuyển đơn hàng từ ngày 29/11 sang 30/11 hoặc từ customer A sang B. Để giữ báo cáo đúng:

1. Xác định revision mới nhất theo source sequence.
2. Tìm đóng góp `before` cũ.
3. Rút old contribution khỏi group/window cũ.
4. Thêm `after` vào group/window mới.
5. Phát correction versions cho các group bị ảnh hưởng.
6. Commit entity state + output/correction trong phạm vi được hỗ trợ.

Nếu chỉ checkpoint offset sau khi cộng `after` mà không retract `before`, checkpoint có thể hoàn tất nhưng tổng vẫn sai do **lỗi nghiệp vụ**, không phải lỗi crash.

### 16.4. Window state TTL và dedup horizon

Xóa aggregate state sau watermark cutoff có thể đúng cho realtime, nhưng nếu dedup ledger cũng bị xóa trước khi source replay, same event có thể đi vào đường repair và tạo side effect trùng. Cần retention phù hợp cho:

- Window state / watermark / grace.
- Event dedup.
- Source retention/backfill.
- Correction/outbox ledger.
- Business report freeze và audit.

Không coi TTL của một map là đúng cho mọi loại state.

## 17. Distributed workers, rebalance và fencing

Trong cụm nhiều workers, **không chỉ crash mới gây duplicate**. Rebalance hoặc network partition có thể để worker cũ chưa biết nó đã mất quyền xử lý.

### 17.1. Tình huống stale writer

~~~text
t0  worker-A sở hữu key=account-17, revision=7
t1  lease hết hạn; coordinator giao key cho worker-B
t2  worker-B restore checkpoint revision=7
t3  worker-B xử lý event revision=8, ghi thành công
t4  worker-A bị treo từ trước tiếp tục ghi revision=7
~~~

Nếu sink cho phép update vô điều kiện, worker A có thể **ghi đè state mới** dù các checkpoints của hai worker có vẻ hợp lệ. Cần **fencing token/generation**, compare-and-set theo revision hoặc write protocol chỉ owner hiện hành được commit.

### 17.2. Fencing và version guard khác dedup

- **Dedup:** ngăn cùng event logic được áp dụng thêm một lần.
- **Revision guard:** ngăn update cũ ghi đè state mới.
- **Fencing:** ngăn worker thế hệ cũ ghi sau khi mất ownership.
- **Checkpoint:** giữ state/progress để khôi phục.
- **Transaction:** gộp các thay đổi cần atomicity trong phạm vi store.

Một hệ robust có thể cần **tất cả**, không thay thế lẫn nhau. Ví dụ dedup ngăn duplicate event nhưng không ngăn stale writer với **event khác** ghi đè latest revision.

### 17.3. Phạm vi duy nhất của eventId

Hai nguồn độc lập có thể sinh cùng `eventId`. Nếu key dedup chỉ là `eventId`, một event có thể bị loại nhầm. Có thể dùng `(tenantId,sourceSystem,eventId,effectType)` theo contract. Nếu replay từ Kafka sau repartition, source position và business event identity vẫn là hai thứ khác nhau.

### 17.4. Quorum không tự làm external API exactly-once

Một state store replicated có thể tránh mất state khi node lỗi, nhưng nó không tự thu hồi email hoặc charge đã gửi. Chỉ khi external effect có giao thức xác nhận/idempotency tương thích, replication mới giúp giữ **bằng chứng** để retry đúng.

## 18. Lựa chọn bảo đảm theo tác dụng phụ

Một hệ thống thực tế có thể dùng **nhiều cơ chế cùng lúc**, với một contract rõ cho từng effect.

| Bối cảnh | Thiết kế có thể phù hợp | Điều phải làm rõ |
| --- | --- | --- |
| Một DB chứa cả state và ledger | Unique effect marker + business mutation trong transaction | Isolation, uniqueness, payload conflict |
| Source Kafka → DB đích | DB idempotent transaction; checkpoint offset sau commit | Replay, mỗi partition offset, duplicate guard |
| DB → broker | Transactional outbox + dispatcher | Delivery có thể lặp; downstream cần inbox |
| Broker → broker trong phạm vi transactional connector | Transactional producer/sink, checkpoint integration | Transaction timeout, fencing, consumer isolation |
| Payment API bên ngoài | Stable idempotency key + query/reconcile | Provider TTL, phạm vi key, timeout mơ hồ |
| Email/SMS | Provider idempotency nếu có; chọn delivery trade-off | Có thể vẫn có notification trùng |
| Batch file output | Immutable attempt staging + versioned manifest | Một winner per partition, atomic pointer publication |
| Dashboard streaming | Versioned upsert/retraction/delta có correction ID | Consumer hiểu snapshot vs delta |
| CDC cập nhật entity | Source revision guard + old/new compensation | Đúng thứ tự cập nhật và state |
| Multi-service workflow | Saga + durable steps + compensation | Không phải rollback nguyên tử mọi hệ |
| Hot-key distributed state | Fencing + snapshot handoff + version guard | Stale writer, replay khi reshard |

### 18.1. Saga không làm tác dụng phụ cũ “chưa từng xảy ra”

Một saga có thể thu tiền, đặt hàng, rồi hoàn tiền khi bước giao hàng thất bại. Bước hoàn tiền là **effect bù trừ**, không phải thao tác đảo ngược không có dấu vết: người dùng có thể đã nhìn thấy khoản thu và khoản hoàn, phí hoặc khoảng thời gian chờ. Saga có thể tạo **business consistency** qua các hệ không có transaction chung, nhưng không đồng nghĩa một distributed atomic transaction.

### 18.2. Cần tách “một lần” khỏi “một lần còn hiệu lực”

Một báo cáo có thể phát v1 rồi phát v2 correction. Nếu hai versions cùng được lưu trong audit, điều đó không có nghĩa business total đã bị áp dụng hai lần. Nếu consumer chọn **version mới nhất**, trạng thái báo cáo hiện hành có một kết quả đúng. Ngược lại, nếu consumer cộng tất cả versions, đó mới là double count.

Với ledger, một charge có thể có một refund hợp lệ; đây là **hai business effects khác nhau**, không phải duplicate của một charge. Thiết kế idempotency phải phân biệt charge ID và refund ID.

### 18.3. Khi nào không thể hứa exactly-once?

Nếu external API không hỗ trợ idempotency, không cho truy trạng thái, phản hồi có thể mất và action không thể hoàn tác (gửi email, thông báo vật lý...), **không có thuật toán checkpoint đơn lẻ** nào vừa chắc chắn không mất vừa chắc chắn không trùng dưới mọi crash/network failure.

Cần **thay đổi hợp đồng với đích**, chấp nhận trade-off có công bố, dùng provider hỗ trợ idempotency hoặc triển khai business reconciliation. Đừng dùng từ exactly-once để che một tình huống chưa giải được.

## 19. Đối soát kết quả và kiểm toán

Bảo đảm kết quả cần **bằng chứng và đo lường**, không chỉ cấu hình một checkbox “exactly-once”.

### 19.1. Chỉ số khuyến nghị

| Metric | Ý nghĩa |
| --- | --- |
| `source_occurrences_total` | Số occurrence đọc từ nguồn |
| `source_replays_total` | Số lần phát lại đã nhận diện |
| `logical_events_unique_total` | Số event ID logic phân biệt |
| `effects_applied_total` | Effect mới được commit |
| `effects_duplicate_suppressed_total` | Replay bị idempotency guard chặn |
| `effects_conflict_total` | Cùng ID nhưng payload không khớp |
| `effects_in_doubt_total` | Request chưa xác định đã commit hay chưa |
| `outbox_pending_total` | Ý định gửi chưa được dispatcher xác nhận |
| `inbox_duplicates_total` | Messages nhận lặp ở đích |
| `checkpoint_age_seconds` | Độ tuổi checkpoint durable |
| `uncommitted_source_records` | Records chưa tiến source commit frontier |
| `stale_writer_rejections_total` | Fencing từ chối worker cũ |
| `report_version_conflicts_total` | Hai output cùng version khác nội dung |
| `reconciliation_amount_delta` | Chênh so authoritative ledger |
| `repair_backlog` | Operations cần đối soát/sửa lỗi |

Metric về source **attempts** khác metric về unique business events. Một event được nhận 3 lần có thể làm source_occurrences_total tăng 3 nhưng effects_applied_total chỉ tăng 1.

Không sử dụng raw eventId, accountId hoặc thông tin cá nhân làm label metric cardinality cao; dùng audit store có kiểm soát truy cập khi cần điều tra cụ thể.

### 19.2. Bất biến một effect per logical operation

Nếu có một tập operations logic hợp lệ, mỗi operation đã giải quyết thuộc đúng một trong ba nhóm **COMMITTED**, **REJECTED theo policy**, hoặc **PENDING/IN_DOUBT**, thì:

\[
N_{\mathrm{validLogical}}
= N_{\mathrm{committedUnique}}
+ N_{\mathrm{rejectedUnique}}
+ N_{\mathrm{pendingUnique}}.
\]

Chỉ áp dụng nếu các nhóm **loại trừ nhau** và cùng snapshot/phạm vi. Nếu một operation sinh nhiều effects bắt buộc, phải đối soát **riêng từng loại effect**.

Với payment tăng số dư USD mà mỗi payment là một positive credit, không có refund/correction trong mẫu:

\[
\sum_{\mathrm{validPaymentsUnique}} amount
= \sum_{\mathrm{creditsCommittedUnique}} amount
+ \sum_{\mathrm{unresolvedPaymentsUnique}} amount.
\]

Nếu report chỉ tính accepted events và có invalid/rejected events, phải nêu rõ tập nào được loại khỏi nguồn. Không cộng USD và EUR vào cùng một tổng mà không có tỷ giá/snapshot quy định.

### 19.3. Đối soát identity và money, không chỉ aggregate

Giả sử `pay-101=10.00` bị cộng hai lần, còn `pay-102=10.00` bị mất. Tổng tiền vẫn có thể giống nguồn mặc dù kết quả sai trên từng account/event ID. Vì vậy cần đối soát:

- Tập `businessOperationId` đã commit.
- Payload hash và account/currency/amount.
- Số ledger legs cho mỗi operation.
- Source positions + checkpoint boundary.
- Output revision/manifest và recovery status.
- Amount/count theo account/currency/window hoặc kỳ kế toán.
- Kết quả repair/reconciliation và lý do nếu có delta.

### 19.4. Audit record mẫu

~~~json
{
  "sourceSystem": "payments",
  "sourcePartition": "topic-payments-2",
  "sourceOffset": 100,
  "eventId": "pay-101",
  "effectType": "POST_CREDIT",
  "effectId": "payments:pay-101:POST_CREDIT",
  "payloadFingerprint": "sha256-of-canonical-fields",
  "decision": "DUPLICATE_SUPPRESSED",
  "originalEffectRef": "ledger-000101",
  "workerGeneration": 12,
  "checkpointRef": "checkpoint-42",
  "policyVersion": "effect-policy-v3"
}
~~~

Ví dụ JSON cố ý dùng fingerprint minh họa, không phải SHA-256 thật; production cần thuật toán, key scope, canonical fields và retention. Không lưu toàn bộ request/PII không cần thiết trong audit nếu không có chính sách bảo mật.

## 20. Ma trận kiểm thử checkpoint và side effects

Các tình huống dưới đây nên được thực hiện bằng fault injection hoặc mô phỏng bền vững theo khả năng môi trường. Phép kiểm “task không báo lỗi” **không đủ**; cần đối soát state/source/sink và effects cuối cùng.

| Test | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Effect commit trước checkpoint, worker crash | Replay nhưng không double effect khi có idempotency |
| T02 | Checkpoint trước effect, worker crash | Test chỉ ra nguy cơ mất; thiết kế production không cho ack sớm |
| T03 | Effect transaction rollback | Marker cũng rollback; replay được apply |
| T04 | Marker commit nhưng balance update chưa ghi | Transaction thiết kế đúng không cho trạng thái này |
| T05 | DB commit thành công nhưng ACK mất | Reconcile/retry cùng effectId, không cộng lại |
| T06 | Source replay offset đã có marker | DUPLICATE_SUPPRESSED |
| T07 | Source replay offset mới chưa có marker | Apply đúng một lần |
| T08 | Cùng event ID và payload giống hệt | Không áp dụng effect lần hai |
| T09 | Cùng event ID nhưng amount khác | CONFLICT, không nuốt im lặng |
| T10 | Cùng event ID nhưng account khác | CONFLICT theo scope |
| T11 | Hai workers xử lý cùng effectId đồng thời | Unique constraint/transaction cho một winner |
| T12 | Dedup ledger nằm trong RAM rồi JVM chết | Test phát hiện không durable |
| T13 | Dedup TTL ngắn hơn replay horizon | Test phát hiện duplicate risk sau expiry |
| T14 | EventId reused bởi hai source khác nhau | Scoped key không loại nhầm |
| T15 | Retry tạo UUID mới mỗi lần | Test phát hiện idempotency bị vô hiệu |
| T16 | Event có hai effect types khác nhau | Cả hai hợp lệ được áp dụng một lần mỗi loại |
| T17 | Event có debit/credit legs | Không tạo thiếu hoặc nhân đôi một leg |
| T18 | Transaction DB deadlock và retry | Retry cùng ID, đảm bảo once effect |
| T19 | Kafka offset 102 xong, offset 101 pending | Không commit vượt contiguous safe frontier |
| T20 | Queue RAM nhận record rồi source ack | Test phát hiện mất khi crash |
| T21 | Nhiều source partitions | Offset/checkpoint riêng theo partition |
| T22 | Rebalance làm old worker tiếp tục ghi | Fencing từ chối stale generation |
| T23 | Revision cũ đến sau revision mới | Version guard không ghi đè state |
| T24 | Checkpoint restore state khi sink đã commit | Không phát lại non-idempotent effect |
| T25 | Outbox transaction commit nhưng dispatcher crash | Ý định gửi còn bền vững |
| T26 | Dispatcher gửi xong rồi crash trước sent marker | Message có thể lặp; inbox idempotent |
| T27 | Inbox marker đã commit nhưng business effect chưa | Transaction đúng không tạo trạng thái này |
| T28 | Outbox cùng ID khác payload | Conflict, không bỏ âm thầm |
| T29 | HTTP charge timeout sau provider commit | Query by key, không charge lần nữa |
| T30 | Provider key hết hạn trước retry | Có risk policy/reconciliation rõ |
| T31 | API không hỗ trợ idempotency/status query | Không hứa exactly-once; IN_DOUBT |
| T32 | Email gửi thành công nhưng ACK mất | Đánh giá duplicate/loss trade-off |
| T33 | Report partition attempt 1 fail, attempt 2 success | Final manifest chỉ chọn một attempt |
| T34 | Hai output cùng logical partition/version khác checksum | OUTPUT_CONFLICT |
| T35 | Current report pointer publish thất bại | Old manifest vẫn hợp lệ; retry publish an toàn |
| T36 | Append full report v1 và v2 | Consumer không cộng cả hai snapshots |
| T37 | Late event mới tới window cũ | Correction hợp lệ, không nhầm duplicate |
| T38 | Replay late event đã correction | Không phát hoặc apply correction hai lần |
| T39 | CDC UPDATE đổi group/window | Retract old, apply new và revision đúng |
| T40 | DELETE sau snapshot/report đã công bố | Correction/repair theo business policy |
| T41 | Parallel stream side effect throw giữa chừng | Phải có retry/idempotency, không suy from stream completion |
| T42 | Async future offset cao xong trước offset thấp | Không checkpoint qua hole |
| T43 | Sink rate limit + retry storm | Bounded inflight/backoff, không nhân effect |
| T44 | Worker crash giữa reshard | Restore state/source progress và fencing |
| T45 | Source snapshot thay đổi giữa batch attempts | Không dùng checkpoint cũ với input mới |
| T46 | Partial aggregate được merge hai lần | Partial ID/version chặn double count |
| T47 | Cross-currency payments | Đối soát từng currency, không trộn tiền |
| T48 | Same grand total nhưng missing+duplicate IDs | Đối soát identity phát hiện lỗi |
| T49 | Payment source invalid timestamp | Quarantine, không mất effect hợp lệ khác |
| T50 | Hệ thống sink không có transaction bền vững | Công bố giới hạn và đường repair rõ |

### 20.1. Fault injection cần đặt ngay giữa các ranh giới commit

Đối với mỗi effect có nhiều bước:

~~~text
1. Đọc nguồn
2. Parse/validate
3. Lưu intent/ledger
4. Gửi effect
5. Effect commit
6. Nhận ACK
7. Commit transaction/mark success
8. Commit source checkpoint
9. Publish output version
~~~

Hãy gây crash **sau từng bước**, rồi khởi động lại với cùng input snapshot. Hệ phải phân biệt tác dụng phụ đã commit, chưa commit và không rõ. Một kết quả tốt là:

- Không mất logical events đã chấp nhận theo business contract.
- Không tạo duplicate externally visible effects đối với các đích được tuyên bố bảo vệ.
- Không ghi đè revision mới bởi stale writer.
- Pending/IN_DOUBT có owner/SLA, không bị đếm là completed.
- Final output snapshot đúng với nguồn authoritative.

### 20.2. Replay kiểm thử cả tiến độ và dữ liệu

Một test có thể tạo cùng event 3 attempts và xác minh `effects_applied=1`, nhưng vẫn phải kiểm tra **đúng account, amount, currency và source position**. Nếu idempotency key được thiết kế quá rộng, hệ có thể loại nhầm **event khác** và cho `effects_applied=1` dù lẽ ra phải bằng 2.

## 21. Bài tập tổng hợp: thanh toán, CDC và báo cáo realtime

Một hệ thống thương mại có:

~~~text
Kafka payments + Orders CDC + CSV backfill
    -> validate / normalize
    -> dedup by (sourceSystem,eventId)
    -> update ledger PostgreSQL
    -> aggregate by customer/currency/businessDate
    -> publish dashboard revisions
    -> outbox receipt event
    -> email provider
~~~

Giả định:

- Mỗi payment có một business ID ổn định và amount/currency.
- Payment Kafka có nhiều partitions; source offset có thể replay.
- Worker có thể crash sau PostgreSQL commit nhưng trước checkpoint.
- CDC UPDATE có thể sửa `customerId`, `occurredAt` hoặc một trạng thái đơn hàng.
- Dashboard hỗ trợ upsert theo window key/revision.
- Email provider không chắc có idempotency key hoặc transaction chung.
- Batch backfill dùng immutable source snapshot và partition manifests.
- Có thể scale từ 4 lên 8 workers, gây rebalance key-group.

**Yêu cầu thiết kế:**

1. Xác định source occurrence ID, logical eventId, effectId, attemptId, runId và outputVersion.
2. Vẽ hai failure windows cho một payment 10.00 USD và giải thích duplicate/loss.
3. Chọn transaction schema cho idempotency marker cùng ledger balance/entries.
4. Mô tả xử lý hai workers đồng thời ghi cùng effectId; kiểm tra content conflict.
5. Chọn vị trí source checkpoint sau khi effect commit hoặc có cơ chế recovery tương đương.
6. Vẽ outbox/inbox cho receipt event, phân biệt `PENDING`, `SENT`, `CONFIRMED`.
7. Nếu email provider không hỗ trợ idempotency, công bố giới hạn và chính sách retry.
8. Với payment API timeout mơ hồ, tạo `IN_DOUBT` và cách tra cứu/tránh charge lặp.
9. Thiết kế Kafka offset checkpoint theo từng partition khi async tasks hoàn tất ngoài thứ tự.
10. Với CDC UPDATE chuyển một order từ ngày cũ sang ngày mới, xác định retract/apply.
11. Thiết kế dashboard output revisions để không cộng snapshots nhiều lần.
12. Lập final manifest batch từ output staging của nhiều attempts.
13. Thiết kế owner generation/fencing khi reshard hoặc rebalance.
14. Đặt retention cho dedup/outbox ledger dựa trên replay và correction horizon.
15. Lập dashboard metric và audit để đối soát identity, amount và pending effects.
16. Gây crash sau mỗi bước commit, đối soát báo cáo cuối trên cùng source snapshot.

### 21.1. Bài tập Java mở rộng

Từ `CheckpointVsEffectExample`:

- Thêm `effectType` vào key của `SimulatedEffectStore`.
- Thử cùng eventId nhưng amount khác, xác minh `CONFLICT`.
- Thử cùng eventId với hai effect types hợp lệ.
- Mô phỏng 3 attempts cho e101 và xác minh amount vẫn 10.00.
- Thêm per-partition checkpoint map; không commit offset 102 khi 101 chưa xong.
- Thêm `version` cho account state và conditional update.
- Đưa store qua interface `EffectStore`, thay in-memory mock bằng giao diện database transactional.
- Mô phỏng “commit success nhưng ACK lost” và retry cùng idempotency key.
- Thêm mô hình outbox message, dispatcher replay và inbox duplicate guard.
- Đối chiếu effect counts và amounts sau khi tăng số workers.

**Gợi ý:** ưu tiên một luồng an toàn **at-least-once delivery → idempotent transactional effect → source checkpoint**, với outbox/inbox cho phát sự kiện phụ và reconciliation cho thao tác không rõ trạng thái. Không cố biến mọi external API thành thành viên của checkpoint nếu nó không hỗ trợ.

## 22. Checklist trước khi tuyên bố một tác dụng phụ “đúng một lần”

- [ ] Đã nêu rõ **effect nào** được bảo đảm, scope và điều kiện lỗi.
- [ ] Phân biệt source progress, processing state, sink commit, ACK và publication.
- [ ] Đã chứng minh không mất effect nếu crash sau checkpoint trước external write.
- [ ] Đã chứng minh không nhân effect nếu crash sau external commit trước checkpoint.
- [ ] Mỗi business effect có ID ổn định, không phụ thuộc attempt/run-time timestamp.
- [ ] Unique/dedup scope phù hợp source, tenant, event và effect type.
- [ ] Cùng key khác payload gây conflict, không bị bỏ qua âm thầm.
- [ ] Idempotency ledger durable và atomic với business update khi cần.
- [ ] Dedup retention tương thích replay, backfill và correction horizon.
- [ ] Source offset/checkpoint được commit theo per-partition contiguous frontier.
- [ ] Inflight async tasks và timeout không được coi là durable effect khi chưa xác nhận.
- [ ] Sink retries có backoff, idempotency và xử lý IN_DOUBT rõ.
- [ ] Nếu dùng outbox, đã xử lý trường hợp dispatcher gửi xong rồi crash.
- [ ] Nếu dùng inbox, marker và business effect cùng transaction.
- [ ] Nếu dùng 2PC/transactional sink, các participant/timeout/fencing/recovery được xác minh.
- [ ] Các external API/email không hỗ trợ giao thức được công bố giới hạn.
- [ ] Batch output dùng immutable staging và versioned manifest; không merge attempts trùng.
- [ ] Streaming correction dùng output revision hoặc delta/retraction có identity riêng.
- [ ] CDC UPDATE/DELETE xử lý before/after và revision, không chỉ insert mới.
- [ ] Khi rebalance, stale writer bị fencing hoặc conditional version guard.
- [ ] Có metric duplicates, conflicts, pending/in-doubt, outbox lag và checkpoint age.
- [ ] Đối soát event IDs, ledger lines, amount/currency và output versions, không chỉ grand total.
- [ ] Đã fault-inject crash giữa tất cả các commit boundaries.
- [ ] Có quy trình repair/compensation, owner, SLA và audit cho các effect chưa xác nhận.
- [ ] Tài liệu phân biệt **bảo đảm kỹ thuật đã kiểm chứng** với **mục tiêu nghiệp vụ mong muốn**.

**Kết luận:** Checkpoint giúp hệ DATA_PROCESSING **khôi phục tiến độ và state**, nhưng nó không tự ghép các lần ghi ở database, broker, file, HTTP API hay email thành một giao dịch duy nhất. Ghi effect trước checkpoint có thể gây **lặp khi replay**; checkpoint trước effect có thể gây **mất tác dụng phụ**. Để áp dụng một business effect đúng một lần trong phạm vi có thể chứng minh, cần **danh tính logic ổn định, idempotency bền vững, transaction/unique constraint hoặc giao thức commit thích hợp, xử lý timeout mơ hồ, fencing, versioned output và đối soát**. Java Collections/Stream API, batch, streaming và xử lý phân tán có thể dùng chung các nguyên tắc đó, nhưng mỗi nguồn và đích phải có **hợp đồng bảo đảm cụ thể**, không chỉ một checkpoint thành công.
