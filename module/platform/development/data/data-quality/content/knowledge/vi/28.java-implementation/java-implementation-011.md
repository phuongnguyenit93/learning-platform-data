# Thiết kế xử lý song song không làm sai lệch kết quả kiểm tra

> **Chương:** Triển khai với Java  
> **Module:** DATA_QUALITY  
> **Phạm vi:** Kiểm soát chất lượng dữ liệu theo độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời bằng Java/SQL, với kết quả có thể đối soát khi chạy nhiều worker, partition, lần retry và phiên bản nguồn.  
> **Mục tiêu:** Xây pipeline song song **đúng ngữ nghĩa**, không chỉ nhanh: chuẩn hóa source identity, dùng immutable snapshots, giữ rules/thread safety, bảo vệ kiểm theo thứ tự, gom kết quả bằng phép toán có tính kết hợp, phát hiện missing/duplicate/stale results, có publication barrier, outbox và thử nghiệm xác định độc lập với lịch chạy thread.

## 1. Vì sao chạy song song có thể làm sai báo cáo DATA_QUALITY?

Giả sử bảng đơn hàng có một triệu rows. Một developer thay vòng `for` bằng `parallelStream()`; chương trình chạy nhanh hơn nhưng tổng số bản ghi lỗi giảm bất thường, số tiền tăng nhẹ và tỷ lệ PASS đạt 100% trong khi một worker timeout. Những triệu chứng này có thể xuất hiện **ngay cả khi từng rule kiểm một row hoàn toàn đúng**.

Những lỗi thường gặp:

1. Hai threads cùng tăng `int badCount`; thao tác đọc–cộng–ghi không nguyên tử, gây **lost updates**.
2. Nhiều workers cùng ghi `ArrayList<RuleResult>` hoặc `HashMap`; dữ liệu bị mất/gián đoạn/cấu trúc không an toàn.
3. Hai partitions cùng xử lý delivery lặp của một logical event; `LongAdder` đếm **rất chính xác cả hai lần**, nhưng metric business vẫn sai.
4. `parallelStream().forEach(...)` không đảm bảo encounter order; dùng biến `previousEvent` chung làm kiểm thứ tự nguồn lúc PASS, lúc FAIL.
5. Mỗi worker nhìn bản `latest` khác nhau của customer reference; cùng một event có thể PASS/FAIL khác theo thời điểm lookup.
6. Một `CompletableFuture` lỗi; code dùng `exceptionally(x -> PASS)` hoặc bỏ future bị lỗi, làm mẫu số nhỏ và **đánh xanh giả**.
7. `double` được cộng theo các thứ tự khác nhau; sai số floating point thay đổi theo cách chia partition, đặc biệt ở số tiền/bù trừ lớn.
8. Worker cũ commit sau khi job đã retry sang generation mới; kết quả stale đè lên quyết định mới.
9. Một partition không có row nào đến; không có task nên không sinh kết quả. Nếu expected inventory lấy từ arrived data, batch thiếu nguồn vẫn bị đánh đủ.
10. Kết quả của bốn rules được nhân đôi khi một event retry, trong khi số business events vẫn chỉ nên là một.

**Chính xác trong hệ song song không đơn thuần là thread safety.** Một `ConcurrentHashMap` loại trừ lỗi cấu trúc bộ nhớ, nhưng không tự chứng minh source key là duy nhất, reference version đúng, đủ tất cả check dự kiến hoặc downstream đã áp dụng một lần.

### 1.1. Những bất biến cần giữ khi đổi số worker

Với **cùng** authoritative source snapshot, rule versions, reference snapshot, cutoff và expected manifests:

- Tập **logical events** sau canonicalization phải giống nhau dù thread schedule thay đổi.
- Mỗi expected logical event × applicable/conditional rule có **đúng một trusted result** theo run/generation hoặc có missing/error rõ ràng.
- Kết quả P/F/U/N/A của từng stable evaluation key **không thay** chỉ vì số worker/thứ tự task thay đổi.
- Số expected/arrived/missing source keys được tính từ **manifest độc lập**, không phụ thuộc lượng task được lập lịch.
- Đếm distinct bad business events **không** bằng tổng số FAIL rule instances khi một event vi phạm nhiều rules.
- Tổng tiền/aggregates được tính từ **một authoritative version mỗi business event**; không tính raw retry hay source corrections hai lần.
- Các rules stateful phải giữ thứ tự/key/watermark theo source contract; không tự hoán vị rồi kiểm sequence.
- Publication chỉ diễn ra khi **đủ expected evidence**, có producer/reference/consumer version proof và chính sách cho phép.

### 1.2. Đặc tả “determinism” hữu ích

Gọi `D` là tập canonical events của một pinned snapshot, `R` là catalog rule, `C` là context/reference và `P` là policy version. Ta cần:

\[
\mathrm{TrustedEvaluation}(D,R,C)
= \mathrm{TrustedEvaluation}_{k,w,s}(D,R,C)
\]

cho mọi cấu hình phân đoạn hợp lệ `k`, số workers `w` và thứ tự hoàn thành tasks `s`. Hai vế so **map từ evaluation key → outcome/reason/evidence**, không so thứ tự dòng log hay elapsed time. Nếu rule có randomness, wall-clock “now”, mutable reference hoặc gọi external state chưa pin, điều kiện này **không được bảo đảm**.

Đối với policy:

\[
\mathrm{Policy}( \mathrm{TrustedEvaluation}, P )
\]

phải sinh cùng logical decisions khi input receipts và policy version giống nhau. Các side effects được áp **idempotently theo generation**; hệ không thể bảo đảm network chỉ giao message một lần.

### 1.3. Ba lớp lỗi cần phân biệt

| Lớp | Ví dụ | Cách biểu diễn |
| --- | --- | --- |
| **Dữ liệu** | PAID amount âm, customer thiếu, source đến trễ. | Rule outcome `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`. |
| **Thực thi phép đo** | Future timeout, worker crash, result stale, retry budget hết. | Execution/collection state `RETRYABLE_FAILURE/PERMANENT_FAILURE/MISSING_RESULT/STALE_RESULT`; không tự tạo data FAIL. |
| **Quyết định vận hành** | ACCEPT, ALERT, QUARANTINE, HOLD, REJECT_PUBLICATION. | Policy decision có version, reason và idempotent effect. |

Rule `FAIL` và executor `SUCCEEDED` có thể xảy ra đồng thời: kiểm đã chạy **thành công và phát hiện dữ liệu sai**. Ngược lại, future timeout không cung cấp bằng chứng cho `FAIL` hoặc `PASS` của dữ liệu.

## 2. Mô hình kiến trúc song song có bằng chứng

### 2.1. Luồng xử lý đầu cuối

```mermaid
flowchart TD
    A["Verified source manifest + expected windows"] --> B["Source/arrival reconciliation"]
    R["Raw delivery ledger + source revisions"] --> C["Canonicalization by stable logical key"]
    B --> C
    C --> D["Immutable canonical snapshot + run manifest"]
    V["Pinned rule/reference/policy versions"] --> D
    D --> E["Expected evaluation inventory"]
    D --> F["Deterministic keyed sharding"]
    E --> G["Reconciliation barrier"]
    F --> W1["Worker shard 0"]
    F --> W2["Worker shard 1"]
    F --> W3["Worker shard N"]
    W1 --> H["Versioned idempotent result ledger"]
    W2 --> H
    W3 --> H
    H --> G
    G --> I{"Coverage + versions + conflicts OK?"}
    I -->|No| J["HOLD / retry / escalate; no false PASS"]
    I -->|Yes| K["Deterministic policy evaluation"]
    K --> L["Atomic decision ledger + outbox"]
    L --> M["Consumer inbox + applied-generation proof"]
    M --> N["Metrics: source / rule / outcome / effect"]
```

### 2.2. Ranh giới trách nhiệm

| Thành phần | Việc làm | Không được làm |
| --- | --- | --- |
| Ingestion/canonicalizer | Lưu raw deliveries, chọn authoritative source revision, phát hiện conflicts. | Đếm mỗi retry như business event mới. |
| Run planner | Pin source/reference/rule/policy versions, xác định expected source/check keys. | Lấy expected = actual successful workers. |
| Sharder | Chia **logical input keys** theo partition/order contract. | Thay business key bằng thread ID. |
| Pure rule | Trả typed outcome và reason từ immutable inputs. | Ghi DB, alert, quarantine hoặc đọc mutable latest. |
| Executor | Quản lý worker attempts, timeouts, errors, resource budgets, receipts. | Bắt mọi exception rồi trả PASS/FAIL. |
| Reconciler | So expected vs trusted actual, phát hiện missing, stale, conflicts. | Loại mất tasks rồi thu hẹp denominator. |
| Aggregator | Merge các summaries đúng grain và đại số cộng gộp. | `COUNT(raw deliveries)` làm logical event count. |
| Policy | Map trusted outcomes + severity + risk thành action versioned. | Sửa dữ liệu tại nguồn hoặc viết lại rule. |
| Effect store/consumer | Commit, outbox, inbox, applied generation, audit. | Dùng delivery ID làm idempotency key business. |

### 2.3. Bốn ranh giới bảo vệ tính đúng

1. **Input barrier:** nguồn đã canonicalize với source/reference version đáng tin; không trộn hai snapshots trong cùng run.
2. **Evaluation barrier:** một expected check có trusted decision hoặc explicit missing/error; không cho partial completion giả.
3. **Publication barrier:** required source/rule quality gates đạt hoặc waiver có thẩm quyền, atomically seal metric/decision generation.
4. **Consumer barrier:** các consumers bắt buộc đã áp dụng đúng generation, nếu business SLO cần end-to-end proof.

Barrier ở đây là **điều kiện logic kiểm chứng bằng persisted state**, không nhất thiết là `CyclicBarrier` của Java. Một barrier trong RAM không thể bảo đảm đã commit DB hay giữ được kết quả sau worker crash.

## 3. Fixture có oracle: 16 expected, 15 arrived, 17 raw deliveries

Để không phụ thuộc tốc độ CPU hay lịch chạy thread, ta dùng fixture synthetic có đáp án xác định. Nguồn `T1/ORDERS_A`, batch `B20261210`, producer manifest `M1` **được giả định đã sealed/verified** với expected logical keys `E01..E16`. Có 15 canonical arrived logical events `E01..E15`, trong khi `E16` vắng hoàn toàn. Broker gửi lại `E04` và `E07` (cùng authoritative revision/payload), nên có **17 raw deliveries**.

### 3.1. Source key, revision và thời gian

Logical key:

```text
(tenant_id, source_system, batch_id, event_id)
```

Source revision=1 cho toàn fixture. Timezone trong mô tả là **+07:00**; event occurrence `event_at` của `En` bằng `2026-12-10 08:00+07 + n phút`. `first_ingested_at` bằng event time + lag, trong đó E12 được cố ý tạo **lag âm** để kiểm tính tin cậy của timestamp. Các raw replays giữ cùng logical event/revision và giá trị gốc, nhưng delivery IDs khác.

### 3.2. Dữ liệu 15 logical events

| Event | Customer | Status | Amount (VND) | First-arrival lag | Ý nghĩa |
| --- | --- | --- | ---: | ---: | --- |
| E01 | C01 | PAID | 100 | 2 phút | Hợp lệ. |
| E02 | C02 | PAID | 200 | 1 phút | Hợp lệ. |
| E03 | `" "` | PAID | 150 | 4 phút | Customer required FAIL. |
| E04 | C04 | PAID | 80 | 3 phút | Có một delivery replay. |
| E05 | C05 | PAID | -20 | 5 phút | PAID amount FAIL. |
| E06 | C06 | PENDING | 60 | 30 phút | Late FAIL; PAID rule N/A. |
| E07 | C07 | REFUNDED | -40 | 2 phút | Có delivery replay; PAID rule N/A. |
| E08 | C08 | CANCELLED | 0 | 1 phút | PAID rule N/A. |
| E09 | C09 | PAID | 90 | 3 phút | Hợp lệ. |
| E10 | C10 | PAID | 110 | 4 phút | Hợp lệ. |
| E11 | NULL | PENDING | 50 | 25 phút | Customer FAIL và late FAIL. |
| E12 | C12 | PAID | 75 | **-2 phút** | Clock integrity U, không mặc nhiên PASS. |
| E13 | C13 | UNKNOWN_CODE | 120 | 5 phút | Status FAIL, PAID applicability U. |
| E14 | C14 | PAID | 130 | 2 phút | Hợp lệ. |
| E15 | C15 | PAID | 140 | 18 phút | Late FAIL. |
| E16 | **Không đến** | — | — | — | Source missing theo verified manifest. |

### 3.3. Bốn rule có phiên bản và mẫu số

| Rule | Chiều DATA_QUALITY | Population | Kết quả khi thiếu bằng chứng |
| --- | --- | --- | --- |
| `CUSTOMER_REQUIRED@1` | Đầy đủ | 15 canonical arrivals. | NULL/ASCII-space-only → FAIL theo contract. |
| `STATUS_DOMAIN@1` | Hợp lệ | 15 canonical arrivals. | Status ngoài PAID/PENDING/CANCELLED/REFUNDED → FAIL. |
| `PAID_AMOUNT_POSITIVE@1` | Hợp lệ | PAID xác định; known non-PAID N/A. | UNKNOWN_CODE → U, không tự N/A hoặc FAIL amount. |
| `ARRIVAL_WITHIN_15M@1` | Kịp thời | 15 canonical arrivals có timestamp. | Lag âm → U_CLOCK; lag >15 phút → FAIL. |

Các rules là **demo validity/completeness/timeliness**. Fixture **không** có independent invoice truth để chứng minh accuracy, customer/reference snapshot để xác nhận referential integrity, hay consumer-applied receipts để chứng minh consistency downstream; không báo sáu chiều đều PASS.

### 3.4. Kết quả dữ liệu dự kiến, độc lập cách chia shard

```text
producer expected logical keys     16
arrived canonical logical events   15
source missing                     1  (E16)
raw delivery attempts             17
extra retry deliveries             2  (E04,E07)

CUSTOMER_REQUIRED       P=13 F=2  U=0 N/A=0
STATUS_DOMAIN           P=14 F=1  U=0 N/A=0
PAID_AMOUNT_POSITIVE    P=9  F=1  U=1 N/A=4
ARRIVAL_WITHIN_15M      P=11 F=3  U=1 N/A=0

total trusted rule instances       60 = 15 * 4
total outcomes                 P=47 F=7 U=2 N/A=4
distinct logical events with FAIL  6
rule FAIL instances               7
canonical observed amount       1245 VND
canonical observed PAID amount  1055 VND
raw delivery amount             1285 VND
```

Sáu events có ít nhất một FAIL: **E03, E05, E06, E11, E13, E15**. E11 có hai FAIL nên **7 violations nhưng chỉ 6 logical bad events**. Nếu cộng amounts ở raw deliveries, E04 lặp +80 và E07 lặp -40, thành `1245+80−40=1285 VND`, không phải tổng authoritative events.

### 3.5. Mẫu số đúng, sai và chưa biết

\[
\mathrm{source\_arrival\_coverage}=\frac{15}{16}=93{,}75\%.
\]

\[
\mathrm{paid\_amount\_pass\_share}
=\frac{9}{9+1}=90\%
\quad\text{(applicable trusted decisions).}
\]

\[
\mathrm{trusted\_evaluation\_coverage}=
\frac{\text{trusted results đúng versions}}{60}.
\]

Trong lượt demo không inject executor failure, `trusted=60/60` **trên 15 arrived canonical events**. Nó không chứng minh source completeness=100%; E16 vẫn missing. Nếu một worker không tạo result, mẫu số 60 **không được tự giảm** theo số thực sự chạy.

### 3.6. Một policy minh họa khi dữ liệu và phép đo đầy đủ

Policy `P1` quy định:

- CUSTOMER/STATUS/PAID_AMOUNT là **HARD**: trusted FAIL → **QUARANTINE**; HARD U nếu không có FAIL → **HOLD_FOR_EVIDENCE**.
- TIMELINESS là **SOFT**: trusted FAIL hoặc U_CLOCK, nếu không có HARD issue → **ACCEPT_WITH_ALERT** (đây là giả định riêng của fixture; hệ tài chính có thể chọn HOLD cho clock U).
- Các records không có issue áp dụng → **ACCEPT**.
- Missing/failed/stale mandatory result → **HOLD/RETRY_EVALUATION**, không tự ACCEPT.
- Product publication yêu cầu 100% producer expected source keys: E16 missing → **REJECT_PUBLICATION** tại batch scope, bất kể 15 row actions.

Kỳ vọng row actions:

```text
QUARANTINE         4: E03,E05,E11,E13
ACCEPT_WITH_ALERT  3: E06,E12,E15
ACCEPT             8: E01,E02,E04,E07,E08,E09,E10,E14
HOLD/RETRY         0: fixture fully evaluated

batch publication: REJECT_PUBLICATION because E16 missing
```

Primary action cho E11 là QUARANTINE vì customer FAIL, nhưng lateness FAIL vẫn được lưu làm evidence. E13 có STATUS FAIL và paid applicability U, vẫn quarantine vì HARD FAIL; U không biến mất khỏi metric. Các hành động ở đây là **kết quả mô phỏng**, không phải effects đã thực sự gửi tới consumer.

### 3.7. Phân bố theo ba business test shards

Chọn test shard `p = numeric_event_id mod 3` (chỉ dùng cho fixture per-row rules):

| Shard | Expected keys | Arrived canonical | Raw deliveries | Missing |
| --- | ---: | ---: | ---: | ---: |
| p0 | 5 | 5 | 5 | 0 |
| p1 | 6 | 5 | 7 | 1 (E16) |
| p2 | 5 | 5 | 5 | 0 |
| **Tổng** | **16** | **15** | **17** | **1** |

E04 và E07 đều rơi vào p1, tạo 2 retries trong cùng shard. Nếu chỉ báo `p1 raw_count=7` và so với `p1 expected=6`, dễ lầm thành “nguồn dư một business event” dù **p1 vẫn thiếu E16**. Cần so **set các logical keys** sau dedup và raw attempts riêng.

**Lưu ý:** chia theo event ID không phù hợp cho rule kiểm **trình tự theo customer hoặc CDC partition** nếu nó làm tách state của cùng một nguồn ordering. Phần sau phân biệt data-parallel per-row với keyed/stateful computations.

## 4. Thread safety không đồng nghĩa semantic correctness

### 4.1. Lost update khi nhiều worker tăng cùng một biến

```java
// SAI: counter++ gồm đọc, cộng, ghi; không atomic.
class SharedBadCounter {
    int failCount = 0;
    void onFailure() {
        failCount++;
    }
}
```

Khi hai threads cùng đọc `failCount=5` rồi cùng ghi `6`, một lần FAIL biến mất. `volatile int` **không** sửa được race của phép `++`; volatile hỗ trợ visibility/order, không biến read-modify-write thành atomic operation.

```java
import java.util.concurrent.atomic.LongAdder;

class ThreadSafeAttemptCounter {
    private final LongAdder attempts = new LongAdder();
    void observedAttempt() {
        attempts.increment();
    }
    long currentCount() {
        return attempts.sum();
    }
}
```

`LongAdder` thích hợp cho telemetry có cạnh tranh cao, nhưng `sum()` trong lúc cập nhật concurrent **không phải atomic snapshot** đồng bộ với nhiều metrics khác. Quan trọng hơn, nếu nhận E04 hai lần, LongAdder sẽ đếm đúng **hai attempts**, không phải một logical event. **Atomicity của counter khác uniqueness của business grain.**

### 4.2. Collection mutable không an toàn

```java
// SAI: ArrayList không hỗ trợ add concurrent một cách an toàn.
List<RuleDecision> results = new ArrayList<>();
events.parallelStream().forEach(e ->
    results.add(checkRule(e))
);
```

Trong các trường hợp cạnh tranh, `ArrayList` có thể mất dữ liệu hoặc lỗi. Thay thế tốt nhất khi chạy các checks độc lập là:

- Mỗi task tạo **local immutable results**.
- Task trả kết quả qua `Future`/`Callable`, thread điều phối merge.
- Trước khi publish, reconciler so expected keys với actual receipts.

Một `Collections.synchronizedList` có thể chống race cho add, nhưng không giúp kiểm thiếu expected check, không giữ deterministic ordering theo business key và không chống duplicate delivery.

### 4.3. ConcurrentHashMap không tự biết revision nào được ưu tiên

```java
// Nguy hiểm về NGỮ NGHĨA dù map thread-safe.
ConcurrentHashMap<String,OrderEvent> latest =
    new ConcurrentHashMap<>();
events.parallelStream().forEach(e ->
    latest.put(e.logicalKey(), e)
);
```

Nếu cùng logical key có source revision 1 và 2, row cuối được thread nào ghi `put` phụ thuộc lịch chạy; có thể **ghi rev1 đè rev2**. Muốn chọn authoritative revision phải:

1. Biết source event identity, source revision và evidence/approval.
2. So revisions bằng một comparator đúng contract; không lấy “đến sau” hay thread hoàn thành cuối.
3. Xác minh cùng key+revision nhưng payload khác là **conflict** chứ không chọn bừa.
4. Dùng transaction/CAS/fencing khi cập nhật durable current state.
5. Giữ lịch sử rev1/rev2 và trigger re-evaluation/retractions.

Một `ConcurrentHashMap.compute` có thể làm update atomic cho **một key**, nhưng logic lựa chọn revision vẫn phải đúng. Nó cũng không tạo atomic transaction qua result ledger, outbox và consumer.

### 4.4. forEach không tạo ordering guarantee

```java
// SAI: previousEvent là shared mutable state giữa threads.
AtomicReference<OrderEvent> previous =
    new AtomicReference<>();
events.parallelStream().forEach(current -> {
    OrderEvent prev = previous.getAndSet(current);
    if (prev != null &&
        current.sourceSequence() < prev.sourceSequence()) {
        reportOutOfOrder(current);
    }
});
```

Dù `AtomicReference` bảo đảm update atomic, “previous” ở đây là **previous worker scheduling event**, không phải previous event trong producer sequence. Chạy lại có thể ra các “out-of-order defects” khác. Cách đúng khi kiểm nguồn order-sensitive:

1. Group theo `(tenant,source,producer_partition,producer_epoch)` hoặc aggregate key đúng contract.
2. Sort theo `source_sequence,stable_event_id` trong một **pinned snapshot**; hoặc dùng keyed state theo sequence/watermark và buffering.
3. Chạy mỗi **keyed sequence** trong một ordered lane/chunk có boundary state được chuyển đúng.
4. Tách **event-time regression** khỏi **arrival-order inversion** (đến trễ có thể hợp lệ).

### 4.5. `ThreadLocal` giảm race nhưng không tự tạo metric đúng

`ThreadLocal<MutableCounter>` khiến mỗi thread có state riêng. Tuy nhiên:

- Thread pools tái sử dụng threads qua runs/tenants → có thể rò dữ liệu cũ nếu không reset/remove.
- Một logical event retry sang worker khác tạo hai local counts.
- Merge local counts vẫn cần correct grain và associative reduction.
- Nếu worker fail chưa trả summary, tổng local counters từ các worker hoàn thành sẽ bỏ phần lỗi.

Nên ưu tiên **task-local state gắn task/shard/run**, immutable output và controlled merge thay vì thread-local global state kéo dài.

### 4.6. Visibility, happens-before và publication

Java `Future.get()` sau khi task kết thúc cung cấp một synchronization boundary hữu ích: các hành động của task xảy ra trước việc caller quan sát kết quả theo contract `Future`. Nhưng:

- Không suy từ `Future.get()` rằng database đã commit, consumer đã ACK hoặc source snapshot đủ.
- Đọc biến non-volatile đang bị cập nhật bên ngoài không được đảm bảo cùng memory semantics với kết quả trả qua Future.
- `shutdown()` không chờ tasks hoàn tất; cần `Future.get`/`awaitTermination` và xử lý failures.
- Một future bị cancelled hoặc timed out không được coi là task đã PASS.
- Đồng bộ Java trong một process không thay distributed transactions/leases của nhiều pods.

### 4.7. Race trong time-of-check/time-of-use

Worker A xác minh customer reference `R10` lúc 09:00, worker B đọc `R11` lúc 09:01, rồi reducer cộng hai kết quả vào cùng metric generation. Cả hai rules có thể “đúng” **cho snapshots riêng**, nhưng tổng hợp **không so cùng một sự thật as-of**. Cách phòng:

```text
run_manifest:
  source_snapshot_id: S17
  reference_snapshot_id: R10
  rule_catalog_version: rules-v1
  policy_version: P1
  cutoff: 2026-12-10T12:00:00+07:00
```

Tất cả tasks phải xác minh cùng run context. Nếu R10 chưa ready, trả U hoặc dependency execution failure theo contract; **không** tự fallback “latest R11” chỉ để đủ tỷ lệ PASS.

## 5. Chọn mức song song đúng với loại rule

### 5.1. Data-parallel cho checks độc lập trên từng row

Các rule đơn hàng trong fixture có thể đánh giá độc lập trên mỗi canonical event:

```text
E01 -> CUSTOMER_REQUIRED, STATUS_DOMAIN, PAID_AMOUNT, TIMELINESS
E02 -> CUSTOMER_REQUIRED, STATUS_DOMAIN, PAID_AMOUNT, TIMELINESS
...
E15 -> CUSTOMER_REQUIRED, STATUS_DOMAIN, PAID_AMOUNT, TIMELINESS
```

Nếu source snapshots/rules/context đều pinned và rules không giữ shared mutable state, có thể chia 15 events thành 3, 5 hoặc 7 shards và chạy bằng 1, 2, 4 workers. Tập evaluation keys/outcomes phải **giống hệt** sau sort theo key.

### 5.2. Rule stateful: phân theo source order key, không theo event ID tùy tiện

Ví dụ `EVENT_TIME_MONOTONICITY` cần xem previous event theo `source_sequence` của mỗi customer hoặc CDC partition. Nếu E05/E06 thuộc cùng producer sequence mà bị chia hai shards và mỗi shard chỉ nhìn local previous event, rule có thể bỏ regression tại boundary.

Thiết kế phù hợp:

```text
business/source order key
  -> stable partition ownership
  -> sort / ordered state updates per key
  -> carry prior state across chunk boundaries
  -> register expected sequence range / watermark
  -> deterministic output by event logical key
```

Nếu một key cực nóng, có thể parallelize theo chunks **có boundary state** (ví dụ predecessor event, rolling windows, prefix summaries); không đơn giản repartition theo random event ID. Với window computations, phép merge state có thể phức tạp hơn cộng counts.

### 5.3. Per-event vs per-batch vs cross-source rules

| Rule | Grain | Cách parallelize an toàn |
| --- | --- | --- |
| Required field, domain, regex | Logical event. | Independent shards; local output rồi reconcile. |
| Numeric bounds/currency | Event + pinned rule/reference version. | Data parallel, chú ý unit, decimal precision. |
| Customer as-of existence | Event + pinned reference snapshot. | Shard local/cache immutable snapshot; dependency readiness gate. |
| Uniqueness | Composite logical key trên toàn scope. | Hash key về cùng owner hoặc durable canonicalization trước shards; exact global reconciliation. |
| Source sequence/order | Producer partition/aggregate epoch. | Keyed ordered processing; boundary state. |
| Timeliness | Expected logical event/window + first arrival. | Event-parallel sau canonical first-arrival; compare source expected manifests. |
| Distribution drift | Dataset/cohort snapshot. | Mergeable sketches/histograms có error policy, không trung bình local P99. |
| Referential consistency | Event/customer/reference as-of. | Pinned shared reference and cardinality checks; tránh join fanout. |
| Batch completeness | Expected source keyspace/window. | Independent manifest partitions; exact set/key reconciliation. |
| Cross-source accuracy | Record pairs/temporal join. | Deterministic join key, versioned truth, conflict detection; không giả độc lập. |

### 5.4. Work stealing và ordering

`ForkJoinPool`/`parallelStream` hỗ trợ work stealing, nhưng không bảo đảm sự kiện cùng aggregate được xử lý đúng source order nếu code chạy tùy ý. Work stealing phù hợp pure per-event rules; với keyed stateful rule, hệ cần **ordered lane** hoặc state merging đã được chứng minh.

Nếu có `source_sequence` reset khi producer restart, phải kèm `producer_epoch`; không so sequence từ hai epochs như cùng một chuỗi. Consumer event time và arrival time là hai thứ tự khác nhau; một event đến muộn không tự là dữ liệu sai.

### 5.5. Hot key, skew và fairness

Partition theo tenant có thể khiến tenant lớn chiếm 90% số events, đẩy một worker quá tải dù workers khác rảnh. Cần:

- Đo per-shard expected vs arrived vs trusted results.
- Đo queue depth, CPU, p95/p99, spilled states và backlog theo bounded labels.
- Với per-row stateless rules, có thể chia sâu hơn bằng event key trong cùng tenant.
- Với per-key stateful rule, chọn specialized hot-key algorithm có boundary semantics đúng.
- Giữ source manifest và policy cutoff bất kể có bao nhiêu subshards.

**Sharding để cân tải không được thay đổi mẫu số hoặc rule semantics.**

### 5.6. Một partition vắng hoàn toàn vẫn là một expected partition

Nếu source expected p2 nhưng không có arrivals, một pool chỉ submit tasks cho partitions có data sẽ không sinh future của p2. Dựa `allOf(submittedFutures)` để chốt batch sẽ cho “all done” dù mất toàn nguồn. Planner phải lấy expected partition/windows từ scheduler/manifest độc lập, có **expected task/run ledger** và event-source completeness gate.

## 6. Phép gom đúng: đại số quan trọng hơn atomic counters

### 6.1. Associativity, commutativity và identity

Một phép `combine(a,b)` trên summaries song song nên:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

và có phần tử đơn vị `e` sao cho `a⊕e=e⊕a=a`. Nếu thứ tự merge không được bảo đảm, nên yêu cầu thêm tính giao hoán **hoặc** áp thứ tự merge canonical rõ ràng.

Ví dụ đúng:

- Tổng số counts kiểu `long` khi không overflow và mỗi event được tính **một lần**.
- `BigDecimal.add` chính xác khi không dùng `MathContext` rounding giữa các bước, scale/units phù hợp.
- Set union của stable failed-event keys (có thể dedup, nhưng cần memory strategy).
- Merge map `eval_key → immutable receipt`, chỉ khi trùng key có **cùng** receipt; khác payload phải báo conflict.

Ví dụ không đơn giản cộng:

- Distinct customers trên các partitions: `distinct(A)+distinct(B)` có thể đếm cùng customer hai lần.
- Global p99: trung bình p99 của shards **không phải p99 toàn dataset**.
- “Latest revision”: `max` theo wall-clock arrival hoặc worker completion không xác định authoritative.
- Median/percentiles và time-dependent sequence checks.
- `COUNT(Fail)` từ raw deliveries thay vì canonical event/rule grain.

### 6.2. Double không có tính kết hợp toán học trong máy tính

Ví dụ sau dùng ba số gần nhau về tổng nhưng rất khác nhau về độ lớn, làm tròn ở từng bước có thể thay kết quả:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;
double left  = (a + b) + c;  // 1.0
double right = a + (b + c);  // 0.0
```

Vì vậy tổng tiền/accuracy không dùng `double`; dùng integer minor units với overflow checks, `BigDecimal`/numeric và explicit currency, exchange-rate version, rounding policy. Với metrics floating point không tránh được, cần reproducible reduction order/compensated summation, error tolerance và ghi precision contract; không đòi bit-identical cho mọi thứ nếu algorithm không bảo đảm.

### 6.3. `BigDecimal` cũng có điều kiện

`BigDecimal.add` không rounding là phép cộng chính xác, nhưng:

- `BigDecimal` có **scale**; `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` là false dù `compareTo` bằng 0. Khi định nghĩa equality, normalize scale hoặc compare numeric.
- Nếu dùng `add(other, MathContext)` với rounding mỗi bước, kết quả có thể phụ thuộc cách group các phép cộng.
- Dữ liệu nhiều currency không được gộp vào một sum mà thiếu unit/conversion snapshot.
- Integer đồng Việt Nam trong fixture dùng `BigDecimal.valueOf(long)`, không dùng binary floating point conversion.

### 6.4. Tránh `reduce` với mutable identity

```java
// SAI nếu parallel: mutable ArrayList dùng chung identity/combiner.
List<String> bad = events.parallelStream().reduce(
    new ArrayList<>(),
    (list,e) -> {
        if (bad(e)) list.add(e.id());
        return list;
    },
    (left,right) -> {
        left.addAll(right);
        return left;
    }
);
```

Biến mutable `new ArrayList<>()` làm identity không an toàn khi reduction framework yêu cầu non-interference/stateless accumulation. Đúng hơn là dùng `collect` phù hợp cho parallel mutable reduction hoặc, dễ audit hơn cho DQ, mỗi worker trả immutable list/map và một reducer kiểm unique keys/conflicts.

### 6.5. Một collector thread-safe vẫn cần verify đủ nguồn

`groupingByConcurrent` hoặc `toConcurrentMap` có thể hữu ích cho aggregation phân tán trong memory. Nhưng:

1. Không chứng minh every expected source event arrived.
2. Không tự chọn canonical source revision đúng.
3. Không cho biết rule worker chưa trả result.
4. Không tự bảo vệ reference snapshot mixing.
5. Không đảm bảo output effects không bị publish hai lần.

Khi cần exact audit, ưu tiên persist **per-evaluation-key receipts** và derive aggregates sau reconciliation, thay vì chỉ giữ một volatile counter chung.

### 6.6. Merge map phải kiểm conflict, không im lặng last-write-wins

```java
static <K,V> void mergeExact(
    Map<K,V> target,
    Map<K,V> source
) {
    source.forEach((key,value) -> {
        V previous=target.putIfAbsent(key,value);
        if (previous!=null && !previous.equals(value)) {
            throw new IllegalStateException(
                "CONFLICTING_RESULT_FOR_SAME_KEY"
            );
        }
    });
}
```

Đây là fragment cho single-thread reduction; nếu cần concurrent merging, phải dùng đúng concurrent map operations và durable CAS/uniqueness constraints. Cùng key/cùng value có thể là at-least-once retry **hợp lệ** nhưng cần log attempts separately; cùng key/khác value phải quarantine evidence, không gọi hai bản là hai independent observations.

### 6.7. Set union của bad events và chi phí nhớ

Một cách exact là merge `Set<logicalKey>` của events có một hay nhiều FAIL, sau đó `size()`. Với hàng tỷ events, set exact có thể rất tốn RAM, cần:

- Unique logical-key dedup persisted in DB;
- Shard keyed exclusively by stable hash và đếm mỗi event một lần sau verification;
- External sort/merge hoặc distributed exact aggregation;
- Approximate sketches (HLL) **chỉ nếu metric cho phép approximation và báo error**, không thay exact hard gate.

Nếu worker count FAIL=7 nhưng mỗi worker chỉ giữ count, không thể suy distinct bad events=6 nếu không có per-event identity hoặc chứng cứ overlap.

## 7. Xây evaluation plan bất biến trước khi tạo threads

### 7.1. Run manifest pin toàn bộ phiên bản cần thiết

```yaml
run_id: "DQ-PARALLEL-R1"
service: "DATA_QUALITY"
source:
  tenant: "T1"
  system: "ORDERS_A"
  batch: "B20261210"
  snapshot: "CANONICAL-S1"
  producer_manifest_id: "M1"
  manifest_sealed: true
  manifest_verified: true
  expected_logical_keys: 16
  arrived_canonical_keys: 15
rule_catalog:
  rule_set_version: "rules-v1"
  mandatory_rule_ids:
    - "CUSTOMER_REQUIRED@1"
    - "STATUS_DOMAIN@1"
    - "PAID_AMOUNT_POSITIVE@1"
    - "ARRIVAL_WITHIN_15M@1"
reference:
  snapshot_id: "NO_EXTERNAL_LOOKUPS_IN_FIXTURE"
  readiness: "NOT_APPLICABLE_FOR_THE_FOUR_RULES"
policy:
  version: "P1"
cutoff: "2026-12-10T12:00:00+07:00"
execution:
  worker_count: "variable benchmark parameter"
  shard_count: "variable benchmark parameter"
  run_generation: 1
```

Các cờ `verified=true` trong fixture chỉ là **giả định được tuyên bố**, không phải bằng chứng có chữ ký từ producer thật. Trong production, manifest phải có provenance/approval, source evidence, expected keyspace và cutoff. Một run mới có reference changes phải ghi generation mới, không cập nhật mutable shared context trong khi workers đang chạy.

### 7.2. Expected source và expected evaluation là hai tập khác nhau

```text
expectedSourceKeys = {E01..E16} (independent M1)
arrivedCanonical  = {E01..E15}

missingSource     = expectedSourceKeys - arrivedCanonical
                  = {E16}
unexpectedSource  = arrivedCanonical - expectedSourceKeys
                  = {}

expectedChecks =
  arrivedCanonical x 4 mandatory rule IDs
  = 15 x 4 = 60
```

E16 chưa có raw/canonical source payload nên không tạo bốn **data outcome FAIL** giả. Source completeness vẫn báo thiếu một key. Nếu business muốn tạo inventory `16×4=64` potential checks, bốn checks bị **blocked-by-source-missing** phải có trạng thái dependency/coverage rõ, **không** đánh FAIL dữ liệu.

### 7.3. Expected check key phải ổn định

```text
(run_id, source_snapshot_id,
 tenant_id, source_system, batch_id,
 event_id, source_revision,
 rule_set_version, rule_id, rule_version,
 reference_snapshot_id)
```

Đây là logical identity để de-duplicate results. `worker_id` và `attempt_id` **không** thuộc logical evaluation key; chúng thuộc attempt ledger. Nếu gắn attempt vào result identity rồi `COUNT(*)`, retry có thể nhân outcome counts.

Trong một sản phẩm DQ thực tế, context còn có **applicability contract, timezone/currency normalization, knowledge as-of và rule dependencies**. Nếu chúng thay đổi, run/result version phải thay hoặc có hash contract bao phủ, tránh kết quả cũ được tái sử dụng sai.

### 7.4. Snapshot immutable và publish isolation

```text
Phase A: seal source canonical snapshot S1
Phase B: derive expected checks for S1 and rules-v1
Phase C: parallel evaluate; workers only read S1
Phase D: reconcile trusted results
Phase E: policy P1 decides on exactly S1/rules-v1
Phase F: seal metric/policy generation G1
Phase G: outbox/consumer apply G1
```

Nếu source correction S2 xuất hiện ở Phase C, không ghi S2 lẫn vào S1. Có thể lên plan **run G2** hoặc invalidate/restart scope theo chính sách; giữ historical G1 nếu đã commit. Với streaming, source snapshot có thể là immutable microbatch/window/checkpoint thay vì một database copy toàn bộ.

### 7.5. Quy tắc không sử dụng wall clock tùy worker

Một rule kiểm freshness như `Instant.now().minus(eventAt) <= duration` có kết quả khác nếu worker A chạy 08:59 và B chạy 09:01. Nếu metric là **age at publication cutoff**, mọi worker phải nhận cùng `asOfCutoff` từ run context; nếu metric là **first arrival timeliness**, dùng source event time và first trusted arrival thay `now`. Đó là lựa chọn **metric semantics**, không chỉ performance optimization.

### 7.6. Rules không thể bảo đảm pure nếu reference context mutable

`final Map<String,CustomerState> ref` chỉ làm reference của Map không đổi, **không** làm Map hoặc các `CustomerState` objects bất biến. Hãy tạo immutable snapshot/copy có kiểm version; nếu cần cache, khóa theo reference snapshot và tenant/source scope, có chính sách không lẫn generations. Không dùng một `static HashMap` được refresh âm thầm trong khi các workers đang lookup.

### 7.7. Trường hợp source chưa đủ readiness

Nếu reference snapshot chưa sealed:

- Nếu rule đã chạy và biết authoritative keyspace chưa đủ, nó có thể trả **INSUFFICIENT_DATA/REFERENCE_NOT_READY**.
- Nếu I/O tới reference service timeout trước khi có response, executor ghi **RETRYABLE_FAILURE/no trusted outcome**.
- Nếu worker chưa chạy hoặc không commit receipt, reconciler ghi **MISSING_RESULT**.
- Nếu có verified completed reference và key vắng thật, rule có thể FAIL **CONFIRMED_ORPHAN** theo contract.

Bốn trường hợp có hành động retry/hold khác nhau; chạy nhiều threads không được gom thành “failed=true” chung.

## 8. Kết quả và barrier: không publish partial results bằng nhầm lẫn

### 8.1. Mỗi check có outcome hoặc execution gap

```text
ExpectedCheck(R1,S1,E09,ARRIVAL_WITHIN_15M@1)
  |-- SUCCEEDED + PASS
  |-- SUCCEEDED + FAIL
  |-- SUCCEEDED + INSUFFICIENT_DATA
  |-- SUCCEEDED + NOT_APPLICABLE
  |-- RETRYABLE_FAILURE / no outcome
  |-- PERMANENT_FAILURE / no outcome
  |-- MISSING_RESULT if no trusted receipt by cutoff
  |-- STALE_RESULT if snapshot/rule version differs
  |-- DUPLICATE_CONFLICT if same key has incompatible proofs
```

**Không** ghi `outcome=FAIL` cho một timeout. Cùng một data record có thể hoàn thành CUSTOMER_REQUIRED check nhưng bị missing TIMELINESS check; coverage trên event cần điều tra từ **tập expected rule keys**.

### 8.2. Reconciliation bằng phép trừ tập hợp

\[
\mathrm{missingChecks}
=\mathrm{expectedChecks}
\setminus\mathrm{trustedResultKeys}.
\]

\[
\mathrm{unexpectedChecks}
=\mathrm{trustedResultKeys}
\setminus\mathrm{expectedChecks}.
\]

Trước khi seal, xác minh không có missing/unexpected/duplicate conflict và versions/source evidence nhất quán. Đếm bằng `expected=actual=60` đơn độc không đủ: có thể có một expected check bị thiếu và một unexpected/duplicate result bù số lượng.

### 8.3. Tác động của một transient failure trên E09

Kịch bản bổ sung: `ARRIVAL_WITHIN_15M@1` của E09 timeout một lần, trong khi ba rules khác của E09 hoàn thành. Khi đó:

```text
expected evaluation keys         60
successful trusted decisions     59
technical retryable failures      1
missing trusted evaluation keys   1

trusted outcomes on 59 checks:
  P=46  F=7  U=2  N/A=4
  (E09's timeliness PASS has not been produced)

E09 primary action:
  RETRY_EVALUATION / HOLD until trusted receipt exists

no new data FAIL for E09
```

Nếu còn lại 59 decisions đều trusted, ta có thể báo số FAIL=7 **trên phạm vi 59 checks hoàn thành**, nhưng **không được tuyên bố full run complete hay chất lượng source=PASS**. Khi retry E09 thành công dưới cùng phiên bản và commit một trusted PASS, các số trở lại `P47/F7/U2/N4`, missing=0.

### 8.4. Barrier trong RAM vs durable commit barrier

`CompletableFuture.allOf(...).join()` chỉ đợi các futures **đã được submit**, không biết nguồn còn thiếu một partition hay chưa có expected rule task. `CountDownLatch` chỉ đếm signals của local threads; worker chết/submit thiếu task vẫn có thể làm sai assumptions.

Production cần durable inventory:

```text
EXPECTED -> LEASED -> ATTEMPTED -> COMMITTED / FAILED
                                   |
                         trusted matching result?
                                   |
                             RECONCILED
                                   |
                       SEALED run generation
```

`COMMITTED` trong một data store chưa chắc đã có full result/evidence và outbox; phải xác định transaction/constraint/receipt signature. Sau process crash, scheduler tái tạo pending từ persisted inventory, không từ `List<Future>` đã mất.

### 8.5. Phát hành partial có thể hợp pháp, nhưng cần versioned waiver

Một hệ telemetry nội bộ có thể chấp nhận partial publication nếu công bố rõ:

```text
source completeness: 15/16
evaluator completeness: 59/60
data outcomes available on 59 checks
data product generation: PARTIAL
approver, scope, validity, expiry, residual risk
```

Không biến partial thành “100% quality” bằng cách thay mẫu số thành 59 hoặc xóa E16 khỏi manifest. Ở fixture này, policy P1 **không** cho partial source publication, nên batch vẫn REJECT_PUBLICATION dù evaluation 60/60.

### 8.6. Chỉ score sáu chiều khi có evidence tương ứng

Các rule per-event hiện chỉ đại diện completeness/validity/timeliness. Accuracy cần independent invoice truth, consistency cần source/reference/consumer reconciliation, uniqueness cần logical/effect identity và canonicalization. Một `RecordScore` có bốn rule PASS không thể được ghi thành six-dimensional “verified clean” nếu chưa có expected rule coverage ở ba chiều khác.

## 9. Java 17: một bộ kiểm song song có oracle và kết quả bất biến

Đoạn Java sau sẽ:

1. Đọc fixture synthetic trong bộ nhớ, tách 17 raw deliveries khỏi 15 logical events.
2. So source manifest `E01..E16`, phát hiện E16 vắng mà không tạo source row giả.
3. Canonicalize trước khi chia shards; cùng key/revision với payload khác bị chặn.
4. Dùng immutable `record` và pure rule implementations cho bốn checks.
5. Lập **60 expected evaluation keys** trước khi workers chạy.
6. Dùng `ThreadPoolExecutor` với queue hữu hạn và các tasks trả **local immutable results**.
7. Merge shard results qua stable keys, `BigDecimal` sums, duplicate checks và exact set reconciliation.
8. Dùng policy để quyết định row actions **chỉ từ trusted receipts**, không từ worker scheduling.
9. So kết quả tại các cấu hình 1/3, 2/5, 4/7 (workers/shards) và inject một failure E09.
10. In oracle số học chứ không bịa latency/throughput production.

Lưu mã vào `ParallelDqCorrectnessDemo.java` bằng **JDK 17**, không cần thư viện thứ ba. **Bài học không thực thi mã trong hệ thống của người học và không có log benchmark thực**; mọi kết quả phía dưới là kỳ vọng cần được xác minh nếu chạy trong môi trường lab.

### 9.1. Chương trình đầy đủ — domain model và pure rules

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class ParallelDqCorrectnessDemo {

    enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    enum ExecState {
        SUCCEEDED, RETRYABLE_FAILURE, PERMANENT_FAILURE
    }

    enum Action {
        ACCEPT, ACCEPT_WITH_ALERT,
        QUARANTINE, HOLD_FOR_EVIDENCE,
        RETRY_EVALUATION
    }

    record Order(
        String tenant, String source, String batch,
        String id, long revision,
        String customerId, String status,
        BigDecimal amountVnd,
        Instant eventAt, Instant firstArrival,
        String payloadFingerprint
    ) {
        Order {
            Objects.requireNonNull(tenant);
            Objects.requireNonNull(source);
            Objects.requireNonNull(batch);
            Objects.requireNonNull(id);
            Objects.requireNonNull(amountVnd);
            Objects.requireNonNull(eventAt);
            Objects.requireNonNull(firstArrival);
            Objects.requireNonNull(payloadFingerprint);
            if (revision < 1) {
                throw new IllegalArgumentException(
                    "INVALID_SOURCE_REVISION"
                );
            }
        }

        String logicalKey() {
            return tenant+"|"+source+"|"+batch+"|"+id;
        }
    }

    record Delivery(
        String deliveryId, Order order
    ) {}

    record RunContext(
        String runId,
        String sourceSnapshotId,
        String ruleSetVersion,
        String policyVersion
    ) {}

    record Decision(
        Outcome outcome, String reasonCode,
        String evidenceRef
    ) {
        Decision {
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(reasonCode);
            Objects.requireNonNull(evidenceRef);
        }
    }

    interface QualityRule {
        String id();
        String version();
        Decision evaluate(Order event, RunContext ctx);
    }

    static Decision result(
        Outcome outcome, String reason,
        Order e, RunContext ctx
    ) {
        // Locator for the synthetic fixture only;
        // NOT a cryptographic evidence signature.
        String evidence=ctx.sourceSnapshotId()
            +"|"+e.logicalKey()
            +"|rev="+e.revision();
        return new Decision(outcome,reason,evidence);
    }

    static boolean blankAsciiSpaces(String value) {
        if (value==null) return true;
        for (int i=0; i<value.length(); i++) {
            if (value.charAt(i)!=' ') return false;
        }
        return true;
    }

    static final Set<String> VALID_STATUSES =
        Set.of("PAID","PENDING","CANCELLED","REFUNDED");

    static final class CustomerRule
        implements QualityRule {
        public String id() { return "CUSTOMER_REQUIRED"; }
        public String version() { return "1"; }
        public Decision evaluate(Order e,RunContext c) {
            boolean bad=blankAsciiSpaces(e.customerId());
            return result(
                bad ? Outcome.FAIL : Outcome.PASS,
                bad ? "CUSTOMER_NULL_OR_BLANK"
                    : "CUSTOMER_PRESENT",
                e,c
            );
        }
    }

    static final class StatusRule
        implements QualityRule {
        public String id() { return "STATUS_DOMAIN"; }
        public String version() { return "1"; }
        public Decision evaluate(Order e,RunContext c) {
            boolean valid=e.status()!=null
                && VALID_STATUSES.contains(e.status());
            return result(
                valid ? Outcome.PASS : Outcome.FAIL,
                valid ? "STATUS_ALLOWED"
                      : "STATUS_UNKNOWN",
                e,c
            );
        }
    }

    static final class AmountRule
        implements QualityRule {
        public String id() {
            return "PAID_AMOUNT_POSITIVE";
        }
        public String version() { return "1"; }
        public Decision evaluate(Order e,RunContext c) {
            String status=e.status();
            if (status==null
                || !VALID_STATUSES.contains(status)) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "STATUS_UNKNOWN_FOR_APPLICABILITY",
                    e,c
                );
            }
            if (!"PAID".equals(status)) {
                return result(
                    Outcome.NOT_APPLICABLE,
                    "VERIFIED_NON_PAID_STATUS",
                    e,c
                );
            }
            boolean positive=e.amountVnd().signum()>0;
            return result(
                positive ? Outcome.PASS : Outcome.FAIL,
                positive ? "PAID_AMOUNT_POSITIVE"
                         : "PAID_AMOUNT_NON_POSITIVE",
                e,c
            );
        }
    }

    static class TimelinessRule
        implements QualityRule {
        public String id() {
            return "ARRIVAL_WITHIN_15M";
        }
        public String version() { return "1"; }
        public Decision evaluate(Order e,RunContext c) {
            Duration lag=Duration.between(
                e.eventAt(),e.firstArrival()
            );
            if (lag.isNegative()) {
                return result(
                    Outcome.INSUFFICIENT_DATA,
                    "CLOCK_INTEGRITY_UNKNOWN",
                    e,c
                );
            }
            boolean onTime=lag.compareTo(
                Duration.ofMinutes(15)
            )<=0;
            return result(
                onTime ? Outcome.PASS : Outcome.FAIL,
                onTime ? "ON_TIME"
                       : "ARRIVAL_LAG_ABOVE_15M",
                e,c
            );
        }
    }

    static final class TemporaryRuleFailure
        extends RuntimeException {
        TemporaryRuleFailure() {
            super("SYNTHETIC_TRANSIENT_DEPENDENCY");
        }
    }

    static final class FaultingTimelinessRule
        implements QualityRule {
        private final TimelinessRule delegate =
            new TimelinessRule();

        public String id() { return delegate.id(); }
        public String version() {
            return delegate.version();
        }
        public Decision evaluate(Order e,RunContext c) {
            if ("E09".equals(e.id())) {
                // Simulates a technical failure BEFORE
                // any trustworthy rule outcome exists.
                throw new TemporaryRuleFailure();
            }
            return delegate.evaluate(e,c);
        }
    }

    record Receipt(
        String evaluationKey,
        String logicalKey,
        String ruleId,
        String ruleVersion,
        ExecState state,
        Decision decision,
        String safeErrorCode
    ) {
        Receipt {
            Objects.requireNonNull(evaluationKey);
            Objects.requireNonNull(logicalKey);
            Objects.requireNonNull(ruleId);
            Objects.requireNonNull(ruleVersion);
            Objects.requireNonNull(state);
            if (state==ExecState.SUCCEEDED
                && decision==null) {
                throw new IllegalArgumentException(
                    "SUCCESS_WITHOUT_DECISION"
                );
            }
            if (state!=ExecState.SUCCEEDED
                && decision!=null) {
                throw new IllegalArgumentException(
                    "ERROR_CANNOT_HAVE_DQ_DECISION"
                );
            }
        }
    }

    record CanonicalSnapshot(
        List<Order> orders,
        int rawDeliveries,
        int replayDeliveries
    ) {
        CanonicalSnapshot {
            orders=List.copyOf(orders);
        }
    }

    static CanonicalSnapshot canonicalize(
        List<Delivery> deliveries
    ) {
        Map<String,Order> current=new LinkedHashMap<>();
        Set<String> deliveryIds=new HashSet<>();
        int replays=0;
        for (Delivery d : deliveries) {
            Objects.requireNonNull(d);
            if (!deliveryIds.add(d.deliveryId())) {
                throw new IllegalStateException(
                    "DUPLICATE_DELIVERY_ID"
                );
            }
            Order event=Objects.requireNonNull(d.order());
            Order previous=current.putIfAbsent(
                event.logicalKey(),event
            );
            if (previous!=null) {
                if (!previous.equals(event)) {
                    // Different revision or same-revision
                    // payload conflict needs an approved
                    // source revision/CAS protocol.
                    throw new IllegalStateException(
                        "SOURCE_VERSION_OR_PAYLOAD_CONFLICT"
                    );
                }
                replays++;
            }
        }
        List<Order> sorted=new ArrayList<>(current.values());
        sorted.sort(Comparator.comparing(
            Order::logicalKey
        ));
        return new CanonicalSnapshot(
            sorted,deliveries.size(),replays
        );
    }

    static Order order(
        int n,String customer,String status,
        long amount,long lagMinutes
    ) {
        String id=String.format(Locale.ROOT,"E%02d",n);
        Instant eventAt=OffsetDateTime.parse(
            "2026-12-10T08:00:00+07:00"
        ).toInstant().plus(
            Duration.ofMinutes(n)
        );
        return new Order(
            "T1","ORDERS_A","B20261210",
            id,1L,customer,status,
            BigDecimal.valueOf(amount),
            eventAt,
            eventAt.plus(
                Duration.ofMinutes(lagMinutes)
            ),
            "synthetic-payload-"+id
        );
    }

    static List<Delivery> rawFixture() {
        List<Order> canonical=List.of(
            order(1,"C01","PAID",100,2),
            order(2,"C02","PAID",200,1),
            order(3," ","PAID",150,4),
            order(4,"C04","PAID",80,3),
            order(5,"C05","PAID",-20,5),
            order(6,"C06","PENDING",60,30),
            order(7,"C07","REFUNDED",-40,2),
            order(8,"C08","CANCELLED",0,1),
            order(9,"C09","PAID",90,3),
            order(10,"C10","PAID",110,4),
            order(11,null,"PENDING",50,25),
            order(12,"C12","PAID",75,-2),
            order(13,"C13","UNKNOWN_CODE",120,5),
            order(14,"C14","PAID",130,2),
            order(15,"C15","PAID",140,18)
        );
        List<Delivery> raw=new ArrayList<>();
        Map<String,Order> byId=new HashMap<>();
        for (Order e : canonical) {
            byId.put(e.id(),e);
            raw.add(new Delivery(
                "DELIVERY-"+e.id(),e
            ));
        }
        raw.add(new Delivery(
            "REPLAY-E04",byId.get("E04")
        ));
        raw.add(new Delivery(
            "REPLAY-E07",byId.get("E07")
        ));
        return List.copyOf(raw);
    }

    static Set<String> expectedSourceKeys() {
        Set<String> expected=new LinkedHashSet<>();
        for (int n=1; n<=16; n++) {
            String id=String.format(Locale.ROOT,"E%02d",n);
            expected.add(
                "T1|ORDERS_A|B20261210|"+id
            );
        }
        return Set.copyOf(expected);
    }

    static List<QualityRule> rules(
        boolean injectFailure
    ) {
        return List.of(
            new CustomerRule(),
            new StatusRule(),
            new AmountRule(),
            injectFailure
                ? new FaultingTimelinessRule()
                : new TimelinessRule()
        );
    }

    static String evaluationKey(
        RunContext c,Order e,QualityRule rule
    ) {
        return c.runId()+"|"+c.sourceSnapshotId()
            +"|"+e.logicalKey()
            +"|rev"+e.revision()
            +"|"+c.ruleSetVersion()
            +"|"+rule.id()+"@"+rule.version();
    }

    static Receipt executeRule(
        QualityRule rule,Order e,RunContext c
    ) {
        String key=evaluationKey(c,e,rule);
        try {
            Decision decision=Objects.requireNonNull(
                rule.evaluate(e,c)
            );
            return new Receipt(
                key,e.logicalKey(),
                rule.id(),rule.version(),
                ExecState.SUCCEEDED,
                decision,null
            );
        } catch (TemporaryRuleFailure error) {
            return new Receipt(
                key,e.logicalKey(),
                rule.id(),rule.version(),
                ExecState.RETRYABLE_FAILURE,
                null,"DEPENDENCY_TEMPORARY"
            );
        } catch (RuntimeException error) {
            // A code/config failure is NOT a data FAIL.
            return new Receipt(
                key,e.logicalKey(),
                rule.id(),rule.version(),
                ExecState.PERMANENT_FAILURE,
                null,"RULE_EXECUTION_ERROR"
            );
        }
    }

    record ShardResult(
        List<Receipt> receipts,
        Set<String> logicalKeys,
        BigDecimal amountVnd,
        BigDecimal paidAmountVnd
    ) {
        ShardResult {
            receipts=List.copyOf(receipts);
            logicalKeys=Set.copyOf(logicalKeys);
        }
    }

    static ShardResult evaluateShard(
        List<Order> localOrders,
        List<QualityRule> rules,
        RunContext context
    ) {
        List<Receipt> receipts=new ArrayList<>();
        Set<String> keys=new HashSet<>();
        BigDecimal allAmount=BigDecimal.ZERO;
        BigDecimal paidAmount=BigDecimal.ZERO;

        for (Order e : localOrders) {
            if (!keys.add(e.logicalKey())) {
                throw new IllegalStateException(
                    "DUPLICATE_EVENT_WITHIN_SHARD"
                );
            }
            // Exact BigDecimal in VND; no intermediate
            // rounding, no mutable global counters.
            allAmount=allAmount.add(e.amountVnd());
            if ("PAID".equals(e.status())) {
                paidAmount=paidAmount.add(e.amountVnd());
            }
            for (QualityRule rule : rules) {
                receipts.add(
                    executeRule(rule,e,context)
                );
            }
        }
        return new ShardResult(
            receipts,keys,allAmount,paidAmount
        );
    }

    static List<List<Order>> partition(
        List<Order> orders,int shardCount
    ) {
        if (shardCount<1 || shardCount>32) {
            throw new IllegalArgumentException(
                "SHARD_COUNT_OUTSIDE_DEMO_BOUND"
            );
        }
        List<List<Order>> shards=new ArrayList<>();
        for (int s=0; s<shardCount; s++) {
            shards.add(new ArrayList<>());
        }
        for (Order e : orders) {
            int numericId=Integer.parseInt(
                e.id().substring(1)
            );
            int shard=Math.floorMod(
                numericId,shardCount
            );
            shards.get(shard).add(e);
        }
        List<List<Order>> frozen=new ArrayList<>();
        for (List<Order> shard : shards) {
            frozen.add(List.copyOf(shard));
        }
        return List.copyOf(frozen);
    }

    static List<ShardResult> evaluateParallel(
        List<Order> orders,
        List<QualityRule> rules,
        RunContext context,
        int workerCount,
        int shardCount
    ) throws InterruptedException, ExecutionException {
        if (workerCount<1 || workerCount>32) {
            throw new IllegalArgumentException(
                "WORKER_COUNT_OUTSIDE_DEMO_BOUND"
            );
        }
        List<List<Order>> shards=partition(
            orders,shardCount
        );
        // Bounded example: <=32 submitted shard tasks
        // and a queue that can hold all demo tasks.
        ThreadPoolExecutor executor=
            new ThreadPoolExecutor(
                workerCount,workerCount,
                0L,TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(32),
                new ThreadPoolExecutor.AbortPolicy()
            );
        try {
            List<Future<ShardResult>> futures=
                new ArrayList<>();
            for (List<Order> shard : shards) {
                Callable<ShardResult> task=() ->
                    evaluateShard(
                        shard,rules,context
                    );
                futures.add(executor.submit(task));
            }
            List<ShardResult> results=new ArrayList<>();
            // Gather in deterministic shard-ID order,
            // irrespective of task completion order.
            for (Future<ShardResult> future : futures) {
                results.add(future.get());
            }
            return List.copyOf(results);
        } finally {
            // On failure, interrupt unfinished tasks.
            // All submitted tasks are pure and in-memory.
            executor.shutdownNow();
        }
    }

    static Action decideForEvent(
        List<Receipt> receipts,
        List<QualityRule> rules
    ) {
        Map<String,Receipt> actual=new HashMap<>();
        Set<String> expectedRuleIds=new HashSet<>();
        for (QualityRule rule : rules) {
            if (!expectedRuleIds.add(rule.id())) {
                throw new IllegalStateException(
                    "DUPLICATE_RULE_IN_CATALOG"
                );
            }
        }
        for (Receipt r : receipts) {
            if (actual.putIfAbsent(
                    r.ruleId(),r)!=null) {
                return Action.HOLD_FOR_EVIDENCE;
            }
        }
        if (!actual.keySet().equals(expectedRuleIds)) {
            return Action.RETRY_EVALUATION;
        }
        for (Receipt r : actual.values()) {
            if (r.state()!=ExecState.SUCCEEDED) {
                return r.state()==ExecState.RETRYABLE_FAILURE
                    ? Action.RETRY_EVALUATION
                    : Action.HOLD_FOR_EVIDENCE;
            }
        }

        Set<String> hard=Set.of(
            "CUSTOMER_REQUIRED",
            "STATUS_DOMAIN",
            "PAID_AMOUNT_POSITIVE"
        );
        boolean hardFail=false;
        boolean hardUnknown=false;
        boolean softIssue=false;
        for (Receipt r : actual.values()) {
            Outcome outcome=r.decision().outcome();
            if (hard.contains(r.ruleId())) {
                if (outcome==Outcome.FAIL) {
                    hardFail=true;
                } else if (
                    outcome==Outcome.INSUFFICIENT_DATA
                ) {
                    hardUnknown=true;
                }
            } else if (r.ruleId().equals(
                    "ARRIVAL_WITHIN_15M")) {
                if (outcome==Outcome.FAIL
                    || outcome==Outcome.INSUFFICIENT_DATA) {
                    softIssue=true;
                }
            }
        }
        if (hardFail) return Action.QUARANTINE;
        if (hardUnknown) return Action.HOLD_FOR_EVIDENCE;
        if (softIssue) return Action.ACCEPT_WITH_ALERT;
        return Action.ACCEPT;
    }

    record Report(
        int sourceExpected,
        int arrivedCanonical,
        int rawDeliveries,
        int replayDeliveries,
        int expectedChecks,
        int trustedChecks,
        int executionFailures,
        int ruleFailInstances,
        int distinctBadLogicalEvents,
        BigDecimal canonicalAmount,
        BigDecimal paidAmount,
        Set<String> sourceMissing,
        Set<String> missingTrustedChecks,
        Map<Outcome,Long> outcomes,
        Map<Action,Integer> actions,
        List<Receipt> receipts,
        boolean publishEligible
    ) {
        Report {
            sourceMissing=Set.copyOf(sourceMissing);
            missingTrustedChecks=
                Set.copyOf(missingTrustedChecks);
            outcomes=Map.copyOf(outcomes);
            actions=Map.copyOf(actions);
            receipts=List.copyOf(receipts);
        }
    }

    static Report run(
        List<Delivery> raw,
        Set<String> sourceExpected,
        List<QualityRule> rules,
        RunContext context,
        int workers,
        int shards
    ) throws InterruptedException, ExecutionException {
        CanonicalSnapshot input=canonicalize(raw);

        Set<String> expectedEvaluationKeys=
            new HashSet<>();
        for (Order e : input.orders()) {
            for (QualityRule rule : rules) {
                if (!expectedEvaluationKeys.add(
                        evaluationKey(context,e,rule))) {
                    throw new IllegalStateException(
                        "DUPLICATE_EXPECTED_CHECK"
                    );
                }
            }
        }

        List<ShardResult> parts=evaluateParallel(
            input.orders(),rules,context,
            workers,shards
        );

        // Single-threaded, deterministic merge;
        // no shared mutable state between workers.
        Map<String,Receipt> actualByKey=new HashMap<>();
        Set<String> actualLogicalKeys=new HashSet<>();
        BigDecimal total=BigDecimal.ZERO;
        BigDecimal paid=BigDecimal.ZERO;

        for (ShardResult part : parts) {
            for (String key : part.logicalKeys()) {
                if (!actualLogicalKeys.add(key)) {
                    throw new IllegalStateException(
                        "LOGICAL_EVENT_IN_MULTIPLE_SHARDS"
                    );
                }
            }
            total=total.add(part.amountVnd());
            paid=paid.add(part.paidAmountVnd());
            for (Receipt r : part.receipts()) {
                if (!expectedEvaluationKeys.contains(
                        r.evaluationKey())) {
                    throw new IllegalStateException(
                        "UNEXPECTED_RULE_RESULT"
                    );
                }
                Receipt old=actualByKey.putIfAbsent(
                    r.evaluationKey(),r
                );
                if (old!=null) {
                    throw new IllegalStateException(
                        old.equals(r)
                          ? "DUPLICATE_EVAL_RECEIPT"
                          : "CONFLICTING_EVAL_RECEIPT"
                    );
                }
            }
        }

        if (actualLogicalKeys.size()
            !=input.orders().size()) {
            throw new IllegalStateException(
                "SHARD_DID_NOT_COVER_CANONICAL_INPUT"
            );
        }

        Set<String> unexpectedSource=
            new HashSet<>(actualLogicalKeys);
        unexpectedSource.removeAll(sourceExpected);
        if (!unexpectedSource.isEmpty()) {
            throw new IllegalStateException(
                "UNEXPECTED_SOURCE_LOGICAL_KEYS"
            );
        }
        Set<String> sourceMissing=
            new HashSet<>(sourceExpected);
        sourceMissing.removeAll(actualLogicalKeys);

        Set<String> trustedKeys=new HashSet<>();
        Set<String> badEvents=new HashSet<>();
        Map<Outcome,Long> outcomeCounts=
            new EnumMap<>(Outcome.class);
        for (Outcome outcome : Outcome.values()) {
            outcomeCounts.put(outcome,0L);
        }
        Map<String,List<Receipt>> byLogical=
            new HashMap<>();
        int technicalFailures=0;
        int failInstances=0;

        for (Receipt r : actualByKey.values()) {
            byLogical.computeIfAbsent(
                r.logicalKey(),
                ignored -> new ArrayList<>()
            ).add(r);

            if (r.state()!=ExecState.SUCCEEDED) {
                technicalFailures++;
                continue;
            }
            trustedKeys.add(r.evaluationKey());
            Outcome outcome=r.decision().outcome();
            outcomeCounts.merge(outcome,1L,Long::sum);
            if (outcome==Outcome.FAIL) {
                failInstances++;
                badEvents.add(r.logicalKey());
            }
        }

        Set<String> missingTrusted=
            new HashSet<>(expectedEvaluationKeys);
        missingTrusted.removeAll(trustedKeys);

        Map<Action,Integer> actions=
            new EnumMap<>(Action.class);
        for (Order e : input.orders()) {
            Action action=decideForEvent(
                byLogical.getOrDefault(
                    e.logicalKey(),List.of()
                ),rules
            );
            actions.merge(action,1,Integer::sum);
        }

        List<Receipt> orderedReceipts=
            new ArrayList<>(actualByKey.values());
        orderedReceipts.sort(Comparator.comparing(
            Receipt::evaluationKey
        ));

        boolean canPublish=
            sourceMissing.isEmpty()
            && missingTrusted.isEmpty()
            && technicalFailures==0
            && actions.getOrDefault(
                Action.QUARANTINE,0
            )==0
            && actions.getOrDefault(
                Action.HOLD_FOR_EVIDENCE,0
            )==0
            && actions.getOrDefault(
                Action.RETRY_EVALUATION,0
            )==0;

        return new Report(
            sourceExpected.size(),
            actualLogicalKeys.size(),
            input.rawDeliveries(),
            input.replayDeliveries(),
            expectedEvaluationKeys.size(),
            trustedKeys.size(),
            technicalFailures,
            failInstances,
            badEvents.size(),
            total,paid,
            sourceMissing,missingTrusted,
            outcomeCounts,actions,
            orderedReceipts,canPublish
        );
    }

    static void check(boolean ok,String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    static int actions(Report r,Action action) {
        return r.actions().getOrDefault(action,0);
    }

    static long outcomes(Report r,Outcome outcome) {
        return r.outcomes().getOrDefault(outcome,0L);
    }

    static void assertBaseline(Report r) {
        check(r.sourceExpected()==16,
            "source expected=16");
        check(r.arrivedCanonical()==15,
            "canonical arrived=15");
        check(r.rawDeliveries()==17,
            "raw=17");
        check(r.replayDeliveries()==2,
            "replays=2");
        check(r.sourceMissing().size()==1,
            "one missing source event");
        check(
            r.sourceMissing().iterator().next()
                .endsWith("|E16"),
            "source missing E16"
        );
        check(r.expectedChecks()==60,"expected=60");
        check(r.trustedChecks()==60,"trusted=60");
        check(r.executionFailures()==0,
            "zero execution failures");
        check(r.missingTrustedChecks().isEmpty(),
            "no missing rule decision");
        check(r.receipts().size()==60,
            "sixty unique receipts");
        check(outcomes(r,Outcome.PASS)==47L,
            "47 P");
        check(outcomes(r,Outcome.FAIL)==7L,
            "7 F");
        check(outcomes(
            r,Outcome.INSUFFICIENT_DATA
        )==2L,"2 U");
        check(outcomes(
            r,Outcome.NOT_APPLICABLE
        )==4L,"4 NA");
        check(r.ruleFailInstances()==7,
            "seven rule FAIL instances");
        check(r.distinctBadLogicalEvents()==6,
            "six bad logical events");
        check(r.canonicalAmount().compareTo(
            BigDecimal.valueOf(1245)
        )==0,"canonical amount=1245");
        check(r.paidAmount().compareTo(
            BigDecimal.valueOf(1055)
        )==0,"paid amount=1055");
        check(actions(r,Action.QUARANTINE)==4,
            "four quarantined");
        check(actions(
            r,Action.ACCEPT_WITH_ALERT
        )==3,"three accepted with alert");
        check(actions(r,Action.ACCEPT)==8,
            "eight accepted");
        check(actions(r,Action.RETRY_EVALUATION)==0,
            "no retries");
        check(actions(r,Action.HOLD_FOR_EVIDENCE)==0,
            "no holds");
        check(!r.publishEligible(),
            "cannot publish when E16 missing");
    }

    public static void main(String[] args)
        throws Exception {

        List<Delivery> raw=rawFixture();
        Set<String> expected=expectedSourceKeys();
        RunContext context=new RunContext(
            "DQ-PARALLEL-R1","CANONICAL-S1",
            "rules-v1","P1"
        );
        List<QualityRule> normal=rules(false);

        // This is the same logical run evaluated in
        // memory with different scheduling layouts.
        Report sequential=run(
            raw,expected,normal,context,1,3
        );
        Report parallelTwo=run(
            raw,expected,normal,context,2,5
        );
        Report parallelFour=run(
            raw,expected,normal,context,4,7
        );

        assertBaseline(sequential);
        assertBaseline(parallelTwo);
        assertBaseline(parallelFour);
        check(sequential.equals(parallelTwo),
            "same logical report for 1 vs 2 workers");
        check(sequential.equals(parallelFour),
            "same logical report for 1 vs 4 workers");

        BigDecimal rawAmount=BigDecimal.ZERO;
        for (Delivery delivery : raw) {
            rawAmount=rawAmount.add(
                delivery.order().amountVnd()
            );
        }
        check(rawAmount.compareTo(
            BigDecimal.valueOf(1285)
        )==0,"raw delivery amount=1285");

        Report injected=run(
            raw,expected,rules(true),context,4,7
        );
        check(injected.expectedChecks()==60,
            "fault cannot change expected checks");
        check(injected.trustedChecks()==59,
            "one rule result missing due to error");
        check(injected.executionFailures()==1,
            "one transient execution failure");
        check(injected.missingTrustedChecks().size()==1,
            "one incomplete trusted evaluation");
        check(outcomes(injected,Outcome.PASS)==46L,
            "the missing E09 check was a PASS");
        check(outcomes(injected,Outcome.FAIL)==7L,
            "no manufactured data FAIL");
        check(outcomes(
            injected,Outcome.INSUFFICIENT_DATA
        )==2L,"data U remains two");
        check(outcomes(
            injected,Outcome.NOT_APPLICABLE
        )==4L,"data NA remains four");
        check(actions(
            injected,Action.RETRY_EVALUATION
        )==1,"incomplete E09 -> retry");
        check(actions(injected,Action.ACCEPT)==7,
            "one fewer accepted record");
        check(actions(
            injected,Action.ACCEPT_WITH_ALERT
        )==3,"existing alert records unchanged");
        check(actions(
            injected,Action.QUARANTINE
        )==4,"hard data FAIL count unchanged");
        check(!injected.publishEligible(),
            "technical failure cannot publish");

        System.out.println(
            "source expected=16 arrived=15 "
            +"raw=17 replays=2 missing=E16"
        );
        System.out.println(
            "rule expected=60 trusted=60 "
            +"P=47 F=7 U=2 NA=4 badEvents=6"
        );
        System.out.println(
            "amount=1245 paidAmount=1055 "
            +"rawAmount=1285 VND"
        );
        System.out.println(
            "worker/shard layouts 1/3,2/5,4/7 "
            +"have identical logical reports"
        );
        System.out.println(
            "fault injection: trusted=59 missing=1 "
            +"retryable=1 no added data FAIL"
        );
        System.out.println(
            "batch publication=REJECT due source E16"
        );
    }
}
```

### 9.2. Kết quả **kỳ vọng từ assertions**, không phải log đã chạy

```text
source expected=16 arrived=15 raw=17 replays=2 missing=E16
rule expected=60 trusted=60 P=47 F=7 U=2 NA=4 badEvents=6
amount=1245 paidAmount=1055 rawAmount=1285 VND
worker/shard layouts 1/3,2/5,4/7 have identical logical reports
fault injection: trusted=59 missing=1 retryable=1 no added data FAIL
batch publication=REJECT due source E16
```

Lưu `ParallelDqCorrectnessDemo.java` rồi trong lab có JDK 17 có thể chạy:

```text
javac ParallelDqCorrectnessDemo.java
java ParallelDqCorrectnessDemo
```

Chương trình ở bài học **chưa được thực thi hoặc benchmark** trong môi trường sản xuất. Output trên thể hiện **điều các assertions yêu cầu**. Không khẳng định đã đo tốc độ, GC, P99, không chứng minh một implementation dùng database/broker thật có cùng behavior.

### 9.3. Những bảo đảm chương trình đã mô hình hóa

- `Order` là Java record với các fields bất biến/`BigDecimal`/`Instant`. Không tạo mutable `List` trong record `Order`.
- Canonicalization diễn ra **trước** sharding, có check conflicts và giữ raw replay count riêng.
- Expected source keys được dựng từ mô hình manifest, **không** từ raw/arrived count.
- Expected evaluation keys được dựng trước khi submit tasks; worker crash không có quyền sửa denominator.
- Tasks chỉ giữ `List<Receipt>`, `Set<logicalKey>` và `BigDecimal` totals **cục bộ**; không có shared `int++`.
- Executor dùng bounded `ArrayBlockingQueue` và pool cố định; không spawn thread cho mỗi event.
- `Future.get` là synchronization point cho các task đã submit; exceptions kỹ thuật được biểu diễn riêng.
- Reducer kiểm unique logical/evaluation keys, không silently last-write-wins.
- Rule outputs chỉ được tính nếu state SUCCEEDED; error làm thiếu trusted decision và action RETRY.
- Report được sort theo `evaluationKey` và so theo **nội dung** giữa các worker/shard layouts.
- `Batch publishEligible=false` do source missing E16 (và do HARD FAIL ở fixture), không biến measurement-complete thành source-complete.

### 9.4. Giới hạn của chương trình demo

| Có trong demo | Cần bổ sung khi xây production |
| --- | --- |
| Synthetic immutable source manifest. | Signed/versioned producer manifest và independent scheduler proof. |
| One source revision per logical event. | CDC source revisions, same-revision conflict, CAS current state và retractions. |
| No external reference dependency. | Snapshot/valid-time lookup, readiness, timeout/circuit breaker và bitemporal consistency. |
| Deterministic per-row checks. | Stateful ordering/window rules theo producer epoch/partition. |
| One-process bounded thread pool. | Distributed leases/fencing/worker restarts/partial task recovery. |
| Immutable lists returned via futures. | Durable expected/attempt/trusted result ledgers, transactions và indexes. |
| `Future.get` no production deadline. | Per-task/run SLAs, bounded retry/backoff, cancellation/poison isolation. |
| In-memory one-time reconciliation. | Multi-node duplicate/stale detection, signed evidence, durable publication barrier. |
| `BigDecimal` exact per local sum. | Units/currencies, overflow/rounding, external truth and accuracy gates. |
| Policy counts only in report. | Atomic decision/outbox/inbox; consumer-applied/version reconciliation. |
| Equal reports on three configurations. | Soak/chaos/race/stress testing across many seeds, nodes and data distributions. |

**Cần lưu ý:** việc so ba cấu hình dùng **cùng `runId` trong bộ nhớ** để chứng minh cùng logical report; không được ghi ba lượt thực thi như ba sets authoritative results vào một production run mà không dùng attempt IDs, leases và idempotent reconciliation.

### 9.5. Vì sao Java `Report.equals` có thể so được?

`Report` là record chứa immutable copied maps/sets/list receipts. `Set.equals` và `Map.equals` không phụ thuộc iteration order, `List<Receipt>` được sort theo stable `evaluationKey`; `BigDecimal` của fixture có cùng scale từ `valueOf(long)` và không intermediate rounding. Nếu đưa `Instant.now()` vào receipts hoặc dùng randomized evidence IDs, equality sẽ fail dù data outcomes cùng. Production nên so **canonical semantic projection**, không so attempt timestamps/hostnames mang tính vận hành khi định nghĩa determinism.

### 9.6. Fail-closed nhưng không gán nhầm data FAIL

Trong injected scenario, E09 vốn có timeliness PASS. `FaultingTimelinessRule` ném `TemporaryRuleFailure`; `executeRule` trả `RETRYABLE_FAILURE` với `decision=null`. Report có expected=60, trusted=59, missing=1, outcomes P46/F7/U2/N4; policy chuyển E09 từ ACCEPT thành RETRY_EVALUATION. Nếu một catch block thay exception thành `Decision(FAIL)`, tổng FAIL sẽ tăng thành 8 **không có chứng cứ dữ liệu**; nếu thay thành PASS, sẽ giả completion. Cả hai đều sai.

## 10. PostgreSQL: source manifests, raw attempts và snapshot canonical

Để kiểm các bất biến của Java bằng SQL và minh họa **durable data contracts**, bài dùng schema `dq_parallel`. Các lệnh sau là **fixture dùng trong một schema thử nghiệm trống**, không có quyền tự tạo dữ liệu production. Khi chạy lại cần reset có kiểm soát; những `PRIMARY KEY` được đặt để báo duplicate thay vì ghi đè.

### 10.1. Nguồn expected keys độc lập với arrivals

```sql
CREATE SCHEMA IF NOT EXISTS dq_parallel;

CREATE TABLE dq_parallel.producer_manifests (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    sealed boolean NOT NULL,
    verified boolean NOT NULL,
    cutoff_at timestamptz NOT NULL,
    expected_logical_count bigint NOT NULL
        CHECK (expected_logical_count>=0),
    PRIMARY KEY (
        tenant_id,source_system,batch_id,manifest_id
    )
);

CREATE TABLE dq_parallel.expected_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    event_id text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        manifest_id,event_id
    ),
    FOREIGN KEY (
        tenant_id,source_system,batch_id,manifest_id
    ) REFERENCES dq_parallel.producer_manifests (
        tenant_id,source_system,batch_id,manifest_id
    )
);

INSERT INTO dq_parallel.producer_manifests (
    tenant_id,source_system,batch_id,manifest_id,
    sealed,verified,cutoff_at,expected_logical_count
)
VALUES (
    'T1','ORDERS_A','B20261210','M1',
    true,true,'2026-12-10 12:00:00+07',16
);

INSERT INTO dq_parallel.expected_events (
    tenant_id,source_system,batch_id,
    manifest_id,event_id
)
SELECT
    'T1','ORDERS_A','B20261210','M1',
    'E'||LPAD(n::text,2,'0')
FROM generate_series(1,16) AS series(n);
```

Giá trị `sealed=true,verified=true` ở đây là **assumption của bộ thử**, không phải bằng chứng đáng tin hình thành từ một lệnh INSERT. Production phải xác minh producer signature/checkpoint, expected sequence/keyspace, source timestamp/cutoff và đúng tenant/partition trước khi gọi verified.

### 10.2. Landing table lưu mọi delivery attempts

```sql
CREATE TABLE dq_parallel.raw_deliveries (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    delivery_id text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision>=1),
    customer_id text,
    status text,
    amount_vnd numeric(18,0) NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    payload_fingerprint text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,delivery_id
    )
);

CREATE INDEX raw_dq_logical_idx
ON dq_parallel.raw_deliveries (
    tenant_id,source_system,batch_id,
    event_id,source_revision,received_at
);
```

`delivery_id` xác định lần giao (at-least-once), không phải business event. Một retry có delivery ID khác nhưng cùng stable logical key/revision/payload. Trong production, `payload_fingerprint` cần được tính từ canonical source payload và xác minh trust, không tự dùng string/row contents chưa được ký làm authoritative proof.

### 10.3. Nạp 15 deliveries gốc và 2 retries

```sql
WITH fixture (
    n,customer_id,status,amount_vnd,lag_minutes
) AS (
    VALUES
      (1,'C01'::text,'PAID'::text,100::numeric,2),
      (2,'C02','PAID',200,1),
      (3,' ','PAID',150,4),
      (4,'C04','PAID',80,3),
      (5,'C05','PAID',-20,5),
      (6,'C06','PENDING',60,30),
      (7,'C07','REFUNDED',-40,2),
      (8,'C08','CANCELLED',0,1),
      (9,'C09','PAID',90,3),
      (10,'C10','PAID',110,4),
      (11,NULL::text,'PENDING',50,25),
      (12,'C12','PAID',75,-2),
      (13,'C13','UNKNOWN_CODE',120,5),
      (14,'C14','PAID',130,2),
      (15,'C15','PAID',140,18)
)
INSERT INTO dq_parallel.raw_deliveries (
    tenant_id,source_system,batch_id,
    delivery_id,event_id,source_revision,
    customer_id,status,amount_vnd,
    event_at,received_at,payload_fingerprint
)
SELECT
    'T1','ORDERS_A','B20261210',
    'D-E'||LPAD(n::text,2,'0'),
    'E'||LPAD(n::text,2,'0'),
    1,customer_id,status,amount_vnd,
    '2026-12-10 08:00:00+07'::timestamptz
        + n*INTERVAL '1 minute',
    '2026-12-10 08:00:00+07'::timestamptz
        + (n+lag_minutes)*INTERVAL '1 minute',
    'synthetic-payload-E'||LPAD(n::text,2,'0')
FROM fixture;

INSERT INTO dq_parallel.raw_deliveries (
    tenant_id,source_system,batch_id,
    delivery_id,event_id,source_revision,
    customer_id,status,amount_vnd,
    event_at,received_at,payload_fingerprint
)
SELECT
    tenant_id,source_system,batch_id,
    'REPLAY-'||event_id,
    event_id,source_revision,customer_id,status,
    amount_vnd,event_at,
    received_at+INTERVAL '1 minute',
    payload_fingerprint
FROM dq_parallel.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
  AND batch_id='B20261210'
  AND event_id IN ('E04','E07')
  AND delivery_id LIKE 'D-E%';
```

Đây là fixture **17 raw rows**, trong đó E04/E07 có hai deliveries, nhưng vẫn một logical event mỗi ID. Trong SQL, ta cố ý cho retries đến muộn hơn initial delivery 1 phút. Không lấy timestamp retry làm `first_ingested_at` và không tính amount của retry như một đơn hàng mới.

### 10.4. Phát hiện same-revision payload conflicts trước khi chọn row

```sql
SELECT
    tenant_id,source_system,batch_id,
    event_id,source_revision,
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT payload_fingerprint)
        AS fingerprint_variants
FROM dq_parallel.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
  AND batch_id='B20261210'
GROUP BY
    tenant_id,source_system,batch_id,
    event_id,source_revision
HAVING COUNT(DISTINCT payload_fingerprint)>1
ORDER BY event_id,source_revision;
```

Fixture expected **0 conflict rows**. Tuy nhiên `COUNT(DISTINCT payload_fingerprint)` không chứng minh cryptographic truth hoặc equality của mọi business fields nếu fingerprints giả/missing/collision; production phải có deterministic canonical digest/trusted producer signature và payload schema-version checks. Nếu conflict xảy ra, quarantine và review source authority, **không** chọn `MAX(amount)`/last delivery.

### 10.5. Chọn một canonical event và first arrival

```sql
CREATE VIEW dq_parallel.canonical_fixture_events AS
WITH ranked AS (
    SELECT
        d.*,
        MIN(received_at) OVER (
            PARTITION BY
                tenant_id,source_system,batch_id,
                event_id,source_revision
        ) AS first_ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY
                tenant_id,source_system,batch_id,
                event_id,source_revision
            ORDER BY received_at,delivery_id
        ) AS delivery_rank
    FROM dq_parallel.raw_deliveries AS d
    WHERE source_revision=1
)
SELECT
    tenant_id,source_system,batch_id,
    event_id,source_revision,customer_id,status,
    amount_vnd,event_at,first_ingested_at,
    payload_fingerprint
FROM ranked
WHERE delivery_rank=1;
```

**Giới hạn được tuyên bố:** View này là canonicalization của fixture **chỉ có revision 1 đã được giả định nhất quán**. Nó chưa bảo vệ khi source revision 2 xuất hiện, chưa chặn cùng revision khác payload, chưa tự pin snapshot hoặc chứng minh data accuracy. Production phải dùng verified authoritative revision selection/validation trước khi tạo trusted canonical snapshot.

### 10.6. Ba mẫu số khác nhau kiểm ngay bằng SQL

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_parallel.expected_events
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210'
       AND manifest_id='M1') AS expected_source,
    (SELECT COUNT(*)
     FROM dq_parallel.raw_deliveries
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210') AS raw_deliveries,
    (SELECT COUNT(*)
     FROM dq_parallel.canonical_fixture_events
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210') AS canonical_events,
    (SELECT SUM(amount_vnd)
     FROM dq_parallel.raw_deliveries
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210') AS raw_amount_vnd,
    (SELECT SUM(amount_vnd)
     FROM dq_parallel.canonical_fixture_events
     WHERE tenant_id='T1'
       AND source_system='ORDERS_A'
       AND batch_id='B20261210') AS canonical_amount_vnd;
```

Kỳ vọng `16 expected,17 raw,15 canonical,1285 raw VND,1245 canonical VND`. Nếu code Java `LongAdder` đếm 17 raw attempt events rất ổn định, nó vẫn không thể dùng 17 làm numerator source completeness. Nếu view lỗi nhân canonical E04/E07, SQL/Java conformance test phải chặn publication.

### 10.7. Anti-join nguồn expected với canonical, hai chiều

```sql
WITH expected AS (
    SELECT e.tenant_id,e.source_system,
           e.batch_id,e.event_id
    FROM dq_parallel.expected_events AS e
    JOIN dq_parallel.producer_manifests AS m
      ON m.tenant_id=e.tenant_id
     AND m.source_system=e.source_system
     AND m.batch_id=e.batch_id
     AND m.manifest_id=e.manifest_id
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
      AND e.batch_id='B20261210'
      AND e.manifest_id='M1'
      AND m.sealed AND m.verified
),
arrived AS (
    SELECT tenant_id,source_system,batch_id,event_id
    FROM dq_parallel.canonical_fixture_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
      AND batch_id='B20261210'
),
missing AS (
    SELECT e.event_id
    FROM expected AS e
    LEFT JOIN arrived AS a
      ON a.tenant_id=e.tenant_id
     AND a.source_system=e.source_system
     AND a.batch_id=e.batch_id
     AND a.event_id=e.event_id
    WHERE a.event_id IS NULL
),
unexpected AS (
    SELECT a.event_id
    FROM arrived AS a
    WHERE NOT EXISTS (
        SELECT 1 FROM expected AS e
        WHERE e.tenant_id=a.tenant_id
          AND e.source_system=a.source_system
          AND e.batch_id=a.batch_id
          AND e.event_id=a.event_id
    )
)
SELECT
    (SELECT COUNT(*) FROM expected) AS expected,
    (SELECT COUNT(*) FROM arrived) AS arrived,
    (SELECT COUNT(*) FROM missing) AS missing,
    (SELECT COUNT(*) FROM unexpected) AS unexpected,
    (SELECT STRING_AGG(event_id,',' ORDER BY event_id)
     FROM missing) AS missing_ids;
```

Kết quả expected `16/15/1/0/'E16'`. Kiểm **set equality** chứ không chỉ `expectedCount=actualCount`: một unexpected key có thể bù một missing key khiến tổng bằng nhau nhưng dữ liệu vẫn sai.

### 10.8. SQL rule oracle độc lập với Java executor

```sql
WITH scoped AS (
    SELECT *
    FROM dq_parallel.canonical_fixture_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
      AND batch_id='B20261210'
),
flags AS (
    SELECT
        event_id,
        CASE WHEN customer_id IS NULL
            OR BTRIM(customer_id)=''
          THEN 'FAIL' ELSE 'PASS'
        END AS customer_result,
        CASE WHEN status IS NULL
             OR status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
             )
          THEN 'FAIL' ELSE 'PASS'
        END AS status_result,
        CASE
          WHEN status IS NULL
            OR status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            ) THEN 'INSUFFICIENT_DATA'
          WHEN status<>'PAID' THEN 'NOT_APPLICABLE'
          WHEN amount_vnd>0 THEN 'PASS'
          ELSE 'FAIL'
        END AS amount_result,
        CASE
          WHEN first_ingested_at<event_at
            THEN 'INSUFFICIENT_DATA'
          WHEN first_ingested_at>
               event_at+INTERVAL '15 minutes'
            THEN 'FAIL'
          ELSE 'PASS'
        END AS timeliness_result
    FROM scoped
),
rule_rows AS (
    SELECT
        f.event_id,
        v.rule_id,v.outcome
    FROM flags AS f
    CROSS JOIN LATERAL (
        VALUES
          ('CUSTOMER_REQUIRED',customer_result),
          ('STATUS_DOMAIN',status_result),
          ('PAID_AMOUNT_POSITIVE',amount_result),
          ('ARRIVAL_WITHIN_15M',timeliness_result)
    ) AS v(rule_id,outcome)
)
SELECT
    rule_id,
    COUNT(*) AS calculated_instances,
    COUNT(*) FILTER (WHERE outcome='PASS') AS p,
    COUNT(*) FILTER (WHERE outcome='FAIL') AS f,
    COUNT(*) FILTER (
        WHERE outcome='INSUFFICIENT_DATA'
    ) AS u,
    COUNT(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    ) AS na
FROM rule_rows
GROUP BY rule_id
ORDER BY rule_id;
```

Kỳ vọng cùng bảng `13/2,14/1,9/1/1/4,11/3/1` ở `3.4`. SQL này là **oracle tính lại rules trên fixture**, **không** chứng minh các worker Java đã thực thi hoặc persist trusted results. Phần tiếp theo dùng expected check inventory và actual receipt ledger để kiểm measurement completeness của hệ song song.

## 11. Durable ledger: expected → attempts → trusted results → seal

### 11.1. DDL cho run và rule catalog

```sql
CREATE TABLE dq_parallel.dq_runs (
    run_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    producer_manifest_id text NOT NULL,
    rule_set_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    policy_version text NOT NULL,
    expected_check_count bigint NOT NULL
        CHECK (expected_check_count>=0),
    cutoff_at timestamptz NOT NULL,
    run_state text NOT NULL CHECK (
        run_state IN (
            'PLANNED','EVALUATING','RECONCILING',
            'SEALED','HELD','FAILED'
        )
    ),
    generation bigint NOT NULL CHECK (generation>0)
);

CREATE TABLE dq_parallel.rule_catalog (
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    mandatory boolean NOT NULL,
    severity text NOT NULL CHECK (
        severity IN ('HARD','SOFT')
    ),
    PRIMARY KEY (
        rule_set_version,rule_id,rule_version
    )
);

INSERT INTO dq_parallel.rule_catalog (
    rule_set_version,rule_id,rule_version,
    dimension,mandatory,severity
)
VALUES
('rules-v1','CUSTOMER_REQUIRED','1',
 'COMPLETENESS',true,'HARD'),
('rules-v1','STATUS_DOMAIN','1',
 'VALIDITY',true,'HARD'),
('rules-v1','PAID_AMOUNT_POSITIVE','1',
 'VALIDITY',true,'HARD'),
('rules-v1','ARRIVAL_WITHIN_15M','1',
 'TIMELINESS',true,'SOFT');

INSERT INTO dq_parallel.dq_runs (
    run_id,tenant_id,source_system,batch_id,
    source_snapshot_id,producer_manifest_id,
    rule_set_version,reference_snapshot_id,
    policy_version,expected_check_count,
    cutoff_at,run_state,generation
)
VALUES (
    'DQ-PARALLEL-R1',
    'T1','ORDERS_A','B20261210',
    'CANONICAL-S1','M1','rules-v1',
    'NO_EXTERNAL_LOOKUPS','P1',60,
    '2026-12-10 12:00+07','PLANNED',1
);
```

Run manifest này giả định frozen input/reference/rule catalog. Một `CREATE TABLE` không tự cung cấp immutable semantics; production cần hạn chế `UPDATE`/`DELETE`, versioned catalog approvals, audit và quyền sở hữu. Nếu source/reference thay revision, tạo run/generation phù hợp, không sửa giữa chừng.

### 11.2. Expected checks được lập trước khi worker chạy

```sql
CREATE TABLE dq_parallel.expected_checks (
    check_id text PRIMARY KEY,
    run_id text NOT NULL
        REFERENCES dq_parallel.dq_runs,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_set_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    UNIQUE (
        run_id,tenant_id,source_system,batch_id,
        event_id,source_revision,rule_id,rule_version
    )
);

INSERT INTO dq_parallel.expected_checks (
    check_id,run_id,
    tenant_id,source_system,batch_id,
    source_snapshot_id,event_id,source_revision,
    rule_set_version,rule_id,rule_version,
    reference_snapshot_id
)
SELECT
    'DQ-PARALLEL-R1|'
        ||c.event_id||'|'||r.rule_id||'@'||r.rule_version,
    'DQ-PARALLEL-R1',
    c.tenant_id,c.source_system,c.batch_id,
    'CANONICAL-S1',c.event_id,c.source_revision,
    r.rule_set_version,r.rule_id,r.rule_version,
    'NO_EXTERNAL_LOOKUPS'
FROM dq_parallel.canonical_fixture_events AS c
CROSS JOIN dq_parallel.rule_catalog AS r
WHERE c.tenant_id='T1'
  AND c.source_system='ORDERS_A'
  AND c.batch_id='B20261210'
  AND r.rule_set_version='rules-v1'
  AND r.mandatory;
```

Kỳ vọng **60 expected checks**. `check_id` trên được rút gọn để đọc dễ trong **fixture một tenant/source/batch/run**; production phải bao phủ **đầy đủ** tenant/source/batch/event/revision/source snapshot/rule set/version/reference snapshot và run generation, thường dùng deterministic canonical key/digest có collision policy. Bảng có thêm UNIQUE composite giúp chặn planning trùng logical check.

### 11.3. Attempt ledger: nhiều attempts có thể thuộc một check

```sql
CREATE TABLE dq_parallel.execution_attempts (
    attempt_id text PRIMARY KEY,
    check_id text NOT NULL
        REFERENCES dq_parallel.expected_checks,
    worker_id text NOT NULL,
    lease_token bigint NOT NULL,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    execution_state text NOT NULL CHECK (
        execution_state IN (
            'RUNNING',
            'SUCCEEDED',
            'RETRYABLE_FAILURE',
            'PERMANENT_FAILURE'
        )
    ),
    safe_error_code text
);

CREATE INDEX dq_attempts_by_check
ON dq_parallel.execution_attempts (
    check_id,lease_token
);
```

Attempt ID là định danh một lần worker thực thi. Retry có thể thêm `attempt_id` nhưng không được thêm outcome mới vào business denominator. `lease_token` cần liên hệ đến ownership/epoch có fencing ở storage; chỉ đặt cột mà không kiểm token **không** chặn worker cũ commit.

### 11.4. Trusted result: đúng một authoritative decision mỗi check

```sql
CREATE TABLE dq_parallel.trusted_results (
    check_id text PRIMARY KEY
        REFERENCES dq_parallel.expected_checks,
    source_snapshot_id text NOT NULL,
    rule_set_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    rule_version text NOT NULL,
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL',
            'INSUFFICIENT_DATA','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    committed_attempt_id text NOT NULL
        REFERENCES dq_parallel.execution_attempts,
    decision_fingerprint text NOT NULL,
    committed_at timestamptz NOT NULL
);
```

Primary key đảm bảo **không có hai rows** cho cùng check; **chưa đủ** để xác thực rule/source/reference versions. Reconciler phải join với `expected_checks` và `dq_runs`, so đúng versions và authoritative source revision. Để mạnh hơn, production cần composite foreign keys/run manifest constraints, immutable signed evidence, transaction/fencing và `committed_attempt_id` phải thuộc **chính check_id** đang ghi, không chỉ là một attempt ID tồn tại bất kỳ.

### 11.5. Trạng thái khi chưa có worker results

```sql
SELECT
    COUNT(*) AS expected_checks,
    COUNT(t.check_id) AS trusted_results_present,
    COUNT(*) FILTER (
        WHERE t.check_id IS NULL
    ) AS missing_results,
    COUNT(*) FILTER (
        WHERE t.outcome='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE t.outcome='FAIL'
    ) AS failed
FROM dq_parallel.expected_checks AS e
LEFT JOIN dq_parallel.trusted_results AS t
  ON t.check_id=e.check_id
 AND t.source_snapshot_id=e.source_snapshot_id
 AND t.rule_set_version=e.rule_set_version
 AND t.rule_version=e.rule_version
 AND t.reference_snapshot_id=e.reference_snapshot_id
WHERE e.run_id='DQ-PARALLEL-R1';
```

Ngay sau khi tạo inventory nhưng trước khi executor persist: `expected=60, trusted=0, missing=60, PASS=0, FAIL=0`. **Không** kết luận “0 FAIL nên dữ liệu sạch”. SQL ở `10.8` dù có thể tính ra `47 PASS/7 FAIL` cũng không được dùng như bằng chứng 60 workers đã chạy.

### 11.6. Injection một timeout E09, không tạo FAIL giả

```sql
INSERT INTO dq_parallel.execution_attempts (
    attempt_id,check_id,worker_id,lease_token,
    started_at,finished_at,
    execution_state,safe_error_code
)
VALUES (
    'ATT-E09-TIMELINESS-1',
    'DQ-PARALLEL-R1|E09|ARRIVAL_WITHIN_15M@1',
    'worker-3',7,
    '2026-12-10 12:00:00+07',
    '2026-12-10 12:00:05+07',
    'RETRYABLE_FAILURE',
    'DEPENDENCY_TEMPORARY'
);
```

Vì chưa INSERT trusted outcome cho check E09, nó vẫn là **MISSING_RESULT** trong reconciliation. Không dùng `execution_state='RETRYABLE_FAILURE'` làm dữ liệu FAIL. Trong production, attempt may timeout sau commit/ACK loss; khi retry phải tra trusted result và xác minh fingerprint/version trước khi tạo attempt/effect mới.

### 11.7. Reconciliation phải kiểm both missing và stale

```sql
WITH checked AS (
    SELECT
        e.check_id,
        e.run_id,e.event_id,e.rule_id,
        t.check_id AS persisted_check_id,
        t.outcome,
        CASE
          WHEN t.check_id IS NULL
            THEN 'MISSING_RESULT'
          WHEN t.source_snapshot_id<>e.source_snapshot_id
            OR t.rule_set_version<>e.rule_set_version
            OR t.rule_version<>e.rule_version
            OR t.reference_snapshot_id<>e.reference_snapshot_id
            THEN 'STALE_RESULT'
          ELSE 'MATCHING_RECEIPT'
        END AS receipt_state
    FROM dq_parallel.expected_checks AS e
    LEFT JOIN dq_parallel.trusted_results AS t
      ON t.check_id=e.check_id
    WHERE e.run_id='DQ-PARALLEL-R1'
)
SELECT
    receipt_state,COUNT(*) AS check_count
FROM checked
GROUP BY receipt_state
ORDER BY receipt_state;
```

Khi chưa persist trusted results, `MISSING_RESULT=60`. Khi đã có 59 trusted matching results và E09 chỉ có retryable attempt, `MATCHING_RECEIPT=59,MISSING_RESULT=1`. Nếu persisted result tồn tại nhưng phiên bản sai, `STALE_RESULT` phải được giữ riêng và **không** được tính vào P/F/U/N/A. Kiểm cả unexpected result keys/run IDs và conflicting fingerprints ở storage, không chỉ đếm expected LEFT JOIN.

### 11.8. Chứng minh status rule coverage từ kết quả thực tế

Sau khi worker persist đầy đủ 60 trusted results, có thể chạy:

```sql
SELECT
    e.rule_id,
    COUNT(*) AS expected_instances,
    COUNT(t.check_id) FILTER (
        WHERE t.source_snapshot_id=e.source_snapshot_id
          AND t.rule_set_version=e.rule_set_version
          AND t.reference_snapshot_id=e.reference_snapshot_id
          AND t.rule_version=e.rule_version
    ) AS trusted_matching_results,
    COUNT(*) FILTER (
        WHERE t.outcome='PASS'
          AND t.source_snapshot_id=e.source_snapshot_id
          AND t.rule_set_version=e.rule_set_version
          AND t.reference_snapshot_id=e.reference_snapshot_id
          AND t.rule_version=e.rule_version
    ) AS passed,
    COUNT(*) FILTER (
        WHERE t.outcome='FAIL'
          AND t.source_snapshot_id=e.source_snapshot_id
          AND t.rule_set_version=e.rule_set_version
          AND t.reference_snapshot_id=e.reference_snapshot_id
          AND t.rule_version=e.rule_version
    ) AS failed
FROM dq_parallel.expected_checks AS e
LEFT JOIN dq_parallel.trusted_results AS t
  ON t.check_id=e.check_id
WHERE e.run_id='DQ-PARALLEL-R1'
GROUP BY e.rule_id
ORDER BY e.rule_id;
```

Đừng chạy query này khi result store còn rỗng rồi coi `failed=0` là business PASS. Đây là actual-ledger query, khác SQL oracle `10.8` tính predicates trực tiếp. Trusted ledger còn cần reconciliation của expected key sets, absence of conflicts, verified evidence, and commit-state fencing before publication.

## 12. Distributed correctness: leases, CAS và exactly-once business effects

### 12.1. Race: worker cũ ghi kết quả sau khi worker mới thắng

```text
09:00 worker A leases check X / token 10
09:01 worker A freezes for 90 seconds
09:02 lease expires
09:02 worker B leases X / token 11
09:03 worker B commits trusted result for S2 / generation 2
09:04 worker A resumes and tries to commit S1 / token 10
```

Nếu chỉ dùng `synchronized` trong mỗi JVM, worker A và B ở hai máy vẫn có thể race. Storage phải từ chối A với **fencing token** hoặc revision/generation CAS. Nếu source snapshots S1/S2 khác, không được cùng ghi authoritative result cho một generation mà không có explicit correction policy.

### 12.2. Claim/lease có version

Một thiết kế ledger cần:

```text
check_id
current_generation
lease_owner
lease_token (monotonically increasing)
lease_expires_at
state = PENDING / LEASED / COMMITTED / FAILED
trusted_result_fingerprint
```

Khi worker claim một check, transaction cập nhật lease owner/token theo expected generation. Khi commit, `WHERE check_id=? AND lease_token=? AND generation=? AND state='LEASED'` phải khớp; zero rows updated ⇒ stale worker, không publish. Phải kiểm lease expiry và clock policy tại authoritative DB/coordinator, không tin đồng hồ cục bộ mỗi worker.

### 12.3. Transactional results và publication barrier

```sql
-- Design outline, not a ready-made production procedure:
--
-- BEGIN;
-- SELECT ... FROM dq_parallel.dq_runs
--  WHERE run_id=:run_id FOR UPDATE;
-- ASSERT run_state='RECONCILING'
--        AND generation=:expected_generation;
-- ASSERT expected source/partition inventory reconciled;
-- ASSERT expected rule checks = matching trusted results;
-- ASSERT no source/rule/reference version conflict;
-- ASSERT approved quality thresholds and waiver policy;
-- INSERT immutable metric snapshot generation G;
-- INSERT atomic publication/outbox decision;
-- UPDATE run_state='SEALED' WHERE same generation;
-- COMMIT;
```

`ASSERT` ở trên là pseudocode **business checks**, không phải SQL keyword PostgreSQL trong đoạn mẫu. Hệ thật có thể dùng stored procedure/transaction/application logic với locking/isolation phù hợp. Chốt bằng `COUNT(*)` trên nhiều tables trong các transactions khác nhau dễ bị TOCTOU race; cần snapshot/serializable protocol hoặc immutable frozen inputs.

### 12.4. Decision và outbox ghi atomically

```sql
CREATE TABLE dq_parallel.policy_decisions (
    decision_id text PRIMARY KEY,
    run_id text NOT NULL REFERENCES dq_parallel.dq_runs,
    generation bigint NOT NULL,
    scope_type text NOT NULL CHECK (
        scope_type IN ('EVENT','BATCH','PRODUCT')
    ),
    scope_key text NOT NULL,
    policy_version text NOT NULL,
    action text NOT NULL,
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    created_at timestamptz NOT NULL,
    UNIQUE (
        run_id,generation,scope_type,
        scope_key,policy_version
    )
);

CREATE TABLE dq_parallel.policy_outbox (
    effect_key text PRIMARY KEY,
    decision_id text NOT NULL
        REFERENCES dq_parallel.policy_decisions,
    topic text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL,
    delivered_at timestamptz
);
```

Một event-level decision và một batch publication gate có **hai scopes**; không tạo event giả E16 với NULL fields để nhận bốn row-level FAIL hoặc dùng một fake event ID đại diện cho batch. `scope_type='BATCH'` cho phép batch gate độc lập.

### 12.5. At-least-once message delivery, exactly-once effect

```mermaid
sequenceDiagram
    participant W as DQ worker
    participant DB as Result/Decision DB
    participant O as Outbox publisher
    participant C as Consumer inbox
    W->>DB: Commit trusted result with check key/token
    DB-->>W: Commit succeeds
    W--xDB: ACK lost, worker restarts
    W->>DB: Retry same logical check
    DB-->>W: Same trusted result; no duplicate decision
    DB->>O: Atomic decision + outbox
    O->>C: Publish effect key, generation
    C->>C: Inbox dedup + apply business effect
    C-->>O: ACK
    O->>C: Retry same message
    C->>C: Duplicate effect key -> no-op
```

Không khẳng định mạng/broker giao exactly once. Đích là **business effect được áp đúng một lần theo stable generation/effect key**, thông qua transactions, inbox dedup, fencing và reconciliation. Một consumer thiếu idempotency vẫn có thể áp duplicate dù DQ metrics trong database chỉ có một row.

### 12.6. Bẫy `ON CONFLICT DO NOTHING`

```sql
-- Không đủ nếu dùng một mình:
-- INSERT ... ON CONFLICT DO NOTHING;
```

Nếu worker A và B cùng key nhưng hai outcomes/fingerprints khác nhau, `DO NOTHING` sẽ im lặng giữ bản thắng race. Hệ phải đọc lại bản đã commit, so **complete semantic fingerprint/version/evidence**:

- Giống hệt ⇒ idempotent replay, log attempt khác nếu cần.
- Khác ⇒ `DUPLICATE_CONFLICT`/incident, không chọn last-writer-wins.
- Khác source/rule/reference generation ⇒ re-evaluate hoặc publish generation mới theo authority, không overwrite.

### 12.7. Corrections và retractions khi source revision thay đổi

Giả sử E05 (PAID amount -20) được owner sửa thành +20 ở source revision 2:

```text
old current:
  amount sum 1245, paid sum 1055
  PAID_AMOUNT_POSITIVE F=1, P=9
  FAIL instances=7
  distinct bad events=6

new current after authorized revision:
  amount sum 1285, paid sum 1095
  PAID_AMOUNT_POSITIVE F=0, P=10
  FAIL instances=6
  distinct bad events=5

logical arrived events still 15
source E16 still missing
```

Độ thay đổi sum: `+20−(−20)=+40 VND`. Không cộng rev2 như event thứ 16; cần **retract old contribution then add new** hoặc rebuild current materialized metrics. Nếu downstream finance dùng append-only ledger, có thể cần reversal/compensation events có idempotent effect keys thay vì overwrite. Giữ historical FAIL, first arrival và old metric generation.

### 12.8. Approximate results và data correctness

Một hệ scale lớn có thể dùng approximate distinct/sketches cho monitoring, nhưng **không** dùng approximate uniqueness để chứng minh batch hard gate nếu contract cần exact count. Nếu result count/histograms từ shards được merge approximate, phải báo algorithm, error bounds, sampling units, seed/version và applicability. Rounding tiền giữa shards hay trung bình local P99 gây sai, không phải tradeoff được mặc định chấp nhận vì “nhiều threads hơn”.

## 13. Rules có trạng thái: tính đúng khi dữ liệu và thời gian không nằm trên một row

### 13.1. LAG logic không được thay bằng previous task completion

Producer phát theo một aggregate `(tenant,source,aggregate_id,producer_epoch)`:

```text
source sequence:  1, 2, 3, 4, 5
event time:       09:00,09:02,09:01,09:04,09:05
arrival order:    1, 3, 2, 5, 4
```

Nếu contract yêu cầu event-time **không giảm theo sequence**, source seq3 là regression vì 09:01 <09:02 của seq2. Nhưng arrival order đảo ở seq3/seq2/seq5/seq4 là một vấn đề **vận chuyển**; có thể hợp lệ trong at-least-once/out-of-order delivery. Không đánh mọi arrival inversion là source event-time defect.

Mọi thread làm:

```java
// SAI: “previous” theo lịch chạy thread,
// không theo producer source sequence.
Order previous = lastSeen.getAndSet(current);
if (previous != null &&
    current.eventAt().isBefore(previous.eventAt())) {
    fail(current);
}
```

sẽ cho các FAIL thay đổi theo timing. `AtomicReference` chỉ sửa race bộ nhớ, không sửa business order.

### 13.2. Hướng giải pháp 1: một ordered lane per key

Một keyed state processor:

```text
key=(tenant,source,producer_partition,producer_epoch)

state:
  last_committed_sequence
  last_committed_event_time
  pending_out_of_order_events
  watermark / expected sequence range
  state_generation / lease token

process next verified sequence
  compare event time to previous event-time
  emit typed result with sequence/evidence
  atomically advance durable checkpoint
```

Những events đến ngoài thứ tự được giữ trong bounded buffer/pending state theo allowed lateness, hoặc đánh source U/pending khi expected predecessor chưa có; **không** dùng current last-arrived event làm authoritative previous. Nếu data source cho phép gaps hoặc sequences reset, phải có epoch/range contract.

### 13.3. Hướng giải pháp 2: chia theo segments với boundary state

Giả sử một aggregate có 1 triệu events đã có trusted sequence order. Có thể chia thành:

```text
segment A: sequence 1..250000
segment B: sequence 250001..500000
segment C: sequence 500001..750000
segment D: sequence 750001..1000000
```

Mỗi segment kiểm cặp nội bộ và xuất:

```text
first_event(sequence, event_time)
last_event(sequence, event_time)
internal_regression_count
internal_pair_evidence
sequence_coverage_manifest
```

Reducer phải kiểm **ba cặp qua ranh giới segment**: A.last→B.first, B.last→C.first, C.last→D.first, với source sequence contiguous/expected proof. Nếu chỉ cộng internal regression counts, sẽ **bỏ mọi regression ở boundary**.

### 13.4. Vì sao `SUM` counts chưa đủ cho sequence checks?

Đặt:

```text
chunk A: (seq1, 09:00), (seq2, 09:10)
chunk B: (seq3, 09:05), (seq4, 09:20)

internal regression counts:
  A = 0, B = 0

cross-boundary:
  A.last 09:10 > B.first 09:05 => 1 regression

correct global count = 1, not 0
```

Muốn merge associative, summary phải mang **đúng boundary state** và correct sequence extent. Một phép cộng counts đơn giản chưa phải monoid cho sequence regression rule; có thể định nghĩa combine(summaryA,summaryB) với `A.last_time/B.first_time` và kiểm sequence adjacency, nhưng cần test associativity/bounds khi có gaps/U/truncated windows.

### 13.5. Missing predecessor không tự là event FAIL

Nếu seq3 đến trước seq2, chưa thể chứng minh seq3 gây event-time regression theo source order. Khi chưa đủ predecessor/manifest:

- Có thể **defer** seq3 trong keyed buffer tới khi seq2 đến.
- Có thể phát **INSUFFICIENT_DATA/MISSING_PREDECESSOR** sau rule execution theo contract và lên recheck.
- Nếu producer manifest verified xác nhận seq2 missing tại cutoff, tạo source completeness issue.
- Không dùng latest-arrival seq1 thay seq2 rồi kết luận PASS/FAIL một cách thiếu chứng cứ.

### 13.6. Watermark không chứng minh source completeness

Watermark thường là tiến triển event-time theo allowed-lateness policy. Một partition không gửi event nào vẫn có thể không xuất hiện trong dòng dữ liệu đang duyệt; nếu scheduler/watermark policy bỏ qua partition đó, việc còn lại xử lý xong không chứng minh expected producer source complete. Cần **independent source manifest/heartbeat**, expected partition/window inventory và rule-result reconciliation.

### 13.7. Temporal reference JOIN: pinned version và exactly-one match

Một rule `CUSTOMER_TIER_APPLIES_AT_EVENT_TIME` có thể cần:

```sql
-- Schematic, not a complete fixture query:
event.event_at >= ref.valid_from
AND (
    ref.valid_to IS NULL
    OR event.event_at < ref.valid_to
)
AND ref.reference_snapshot_id = :pinned_snapshot
AND ref.tenant_id = event.tenant_id
AND ref.customer_id = event.customer_id
```

Nếu cùng event match hai reference intervals, query join có thể nhân amount dù tasks hoàn toàn thread-safe. Phải group theo **logical event** và tính candidate count 0/1/>1:

- Exactly one verified match → rule có thể đánh PASS sau kiểm business values.
- Zero match, verified complete reference → possible FAIL theo coverage contract.
- Zero match, reference CDC chưa ready → U.
- Multiple matches, verified reference → consistency/uniqueness FAIL (hoặc owner resolution policy).
- API timeout → executor failure, không phải một reference outcome.

### 13.8. Bitemporal correction làm kết quả song song thay theo knowledge-as-of

Reference R10 sealed 10:00, R11 correction sealed 11:00, sự kiện xảy ra 09:00. Một worker dùng R10 và worker khác dùng R11 có thể cả hai “đúng” theo knowledge riêng. Để metric generation tái lập:

```text
business event_at        = 09:00
source snapshot          = S1
reference knowledge_asof = R10 (or R11, chosen explicitly)
rule version             = rules-v1
metric generation        = G1 (or G2 after correction)
```

Giữ original G1 và corrected G2, kiểm downstream applied version/retraction. Không để cache refresher âm thầm đổi customer tier giữa hai threads của cùng run.

### 13.9. Window state và data skew trong producer partitions

Một hot aggregate có quá nhiều events trong buffer sẽ làm queue delay, heap/GC và checkpoint cost tăng. Có thể:

1. Giới hạn pending out-of-order windows theo event count/time/memory.
2. Áp backpressure/overflow policy, không silent drop.
3. Spill/persist state có checksum và version.
4. Reconcile expected sequence gaps/late events theo manifest.
5. Theo dõi worst-key lag thay vì chỉ global average.
6. Áp specialized ordered segmentation nếu có proof boundary merging.

**Tối ưu phân phối không được đổi source sequence semantics**.

## 14. Thiết kế phép đo đúng khi parallel reduce

### 14.1. Mỗi metric phải nêu grain và trust state

| Metric | Đơn vị đếm | Sai lầm phổ biến |
| --- | --- | --- |
| Raw attempts | Delivery ID/attempt. | Coi là business events. |
| Arrived logical events | Unique tenant/source/batch/event/current-authoritative revision. | Đếm correction/replay thành record mới. |
| Missing source | Verified expected key/window không có authoritative arrival. | Lấy expected từ arrivals. |
| Rule FAIL instances | Unique logical evaluation key với trusted FAIL. | Cộng attempts/result revisions. |
| Distinct bad records | Unique logical event có ≥1 trusted FAIL trong cùng run. | Tổng rule FAIL instances. |
| Rule pass share | P/(P+F) trên applicable trusted rule results. | N/A/U/MISSING thành PASS. |
| Evaluator coverage | Trusted matching results / expected evaluable checks. | Lấy denominator bằng số futures thành công. |
| Timeliness | First trusted arrival vs event/due time. | Dùng last retry time hoặc worker finish time. |
| Accuracy discrepancy | Event vs independent business truth same version/as-of. | Từ valid-format PASS suy đúng thực tế. |
| Consumer completion | Required consumer applied generation/version. | Từ DQ worker complete suy consumer updated. |

### 14.2. Điều kiện cho một share score

Với rule có P=9,F=1,U=1,N/A=4 và expected=15:

\[
\mathrm{applicable\_pass\_share}
=\frac{9}{9+1}=0{,}9.
\]

Khi denominator P+F=0 thì share không ước lượng được, không mặc định 100%. Tỷ lệ 90% ở đây **không** là 90% source completeness, cũng không tính U hoặc N/A như PASS.

### 14.3. U khác MISSING_RESULT

Trong fixture:

- E12 timeliness U_CLOCK: rule đã chạy xong và có evidence lag âm.
- E13 paid applicability U: rule đã chạy, status không nằm trong known domain.
- Inject E09 timeliness transient failure: không có data outcome; expected check vẫn missing trusted result.

Một reducer chỉ giữ `boolean failed` sẽ có nguy cơ biến cả U và execution gaps thành “not failed” rồi tính PASS rate cao hơn thực tế. Dùng typed outcomes và explicit execution state, bắt completeness trước scoring.

### 14.4. Chỉ số observed và expected cùng tồn tại

Ngay cả nếu `evaluator_coverage=60/60=100%` trong fixture, `source_arrival_coverage=15/16=93,75%`. Một run có thể **đo đúng** rằng nguồn FAIL completeness; không nên sửa fixture để mọi metric PASS. Nếu business threshold yêu cầu 100% expected keys, batch publication vẫn bị HOLD/REJECT, không phụ thuộc 60 rule checks đã chạy.

### 14.5. Phân biệt current metrics và historical SLA

Nếu E16 được backfill sau cutoff:

```text
historical at cutoff:
  expected 16
  arrived 15
  missing 1
  source completeness 93.75%

current after backfill:
  expected 16
  arrived 16
  missing 0
  coverage 100%

historical timeliness breach:
  still recorded, not rewritten
```

Run/generation mới phải kiểm 4 rule instances của E16 và re-evaluate necessary aggregates/consumer generations; không rewrite old cutoff để xóa breach.

### 14.6. Approximate distinct, sketches và partition cardinality

`COUNT(DISTINCT customer_id)` trên các shards **không cộng được** nếu customers xuất hiện ở nhiều shards. `HyperLogLog` có thể dùng monitoring approximate cardinality nhưng cần error bounds/merge version, không cho hard unique constraint cần exact result. Nếu policy cần “không có duplicate business effect”, dùng exact idempotency ledger/set equality, không suy từ HLL ước lượng.

### 14.7. P95/P99 phải gộp theo observations, không gộp local percentiles

Giả sử shard p0 có 10.000 records P99 latency 10ms, p1 có 10 records P99 10s. Trung bình hai P99 là `(10ms+10s)/2`, không đại diện P99 toàn hệ. Để đo tail:

- Thu event/run latency observations đúng grain hoặc merge quantile sketch được duyệt.
- Báo số events, timeouts/censored observations, weighted source mix, uncertainty.
- Đo worst shard/hot key latency khi cần SLO per tenant.
- Không loại failed worker futures khỏi denominator và gọi P99 giảm.

### 14.8. Accuracy và consistency cần nguồn độc lập

Java rule `amount.signum()>0` xác nhận validity PAID, **không** xác nhận amount khớp hóa đơn. Muốn accuracy, dùng authoritative billing truth as-of và business tolerance, phân biệt FP/FN trên labeled set. Muốn consistency, so source/versioned metric/consumer generation cùng business key; một reducer có số học đúng nhưng consumer chưa áp retraction vẫn có inconsistency.

### 14.9. Kết hợp metrics với alert sức khỏe phép đo

Một dashboard đầy đủ cần:

```text
source expected/arrived/missing/unexpected
canonical duplicates/conflicting revisions
expected checks / trusted matching decisions
P / F / U / N/A / MISSING / STALE / CONFLICT
distinct bad logical events / rule failure instances
policy actions / quarantines / holds / waivers
retry attempts and dependency errors
metric seal version / consumer applied generation
run heartbeat / expected windows with no results
```

Đặc biệt nếu hệ DQ chết, `FAIL=0` có thể chỉ vì **không có kết quả mới**. Independent expected run monitor phải báo run missing/stale, không chỉ dựa vào counters do chính evaluator phát.

## 15. Kiểm thử đúng của parallel pipeline: từ race đến chaos

### 15.1. Test pyramid dành riêng cho concurrency và DQ semantics

| Test layer | Mục tiêu | Oracle |
| --- | --- | --- |
| Rule unit | P/F/U/N/A, NULL/blank, status, amount, clock. | Expected decision/reason trên một event. |
| Canonicalization | Raw retry/correction/conflict. | Stable logical key, one authoritative revision. |
| Sharding unit | Partition stable, không mất/nhân event. | Union shards = canonical set, intersections rỗng. |
| Reducer property | Associativity, identity, duplicate/conflict checks. | Same semantic report across permutations/tree shapes. |
| Multithread integration | 1/2/4/8 workers và nhiều shard counts. | Same eval-key→outcome map, sums/sets/actions. |
| Execution failure | Future throws, retryable/permanent, timeout. | Missing trusted check, no invented data FAIL. |
| Ledger integration | Duplicate attempts, stale commit/fencing, CAS. | Exactly one authoritative result/check/generation. |
| Policy isolation | HARD/SOFT/U/N/A/MISSING gate. | Same action with same trusted input, no side effects in rule. |
| Broker failure injection | Replay/ACK loss/outbox retry. | Exactly-once logical business effect. |
| Source/reference outage | Entire partition absent, CDC lag/snapshot change. | Source U/missing and publish hold, no false PASS. |
| Load/soak | Hot keys, high cardinality, burst, backpressure. | Stable correctness under SLA/resource budget. |

Chỉ test `parallelStream` ra cùng tổng COUNT một lần là chưa đủ: race có thể không xảy ra trong mẫu nhỏ, hoặc hai lỗi count bù nhau. Phải có **oracle identity/versions/coverage** và test chủ động lịch chạy xấu.

### 15.2. Metamorphic test 1 — Hoán vị raw delivery order

Lấy raw fixture 17 deliveries, trộn order bằng nhiều seeds. Kết quả canonical/trusted evaluation:

```text
must remain:
  sourceExpected 16
  canonicalArrived 15
  replays 2
  trusted checks 60
  outcomes P47 F7 U2 NA4
  distinctBadEvents 6
  amount 1245 VND
```

Với fixture cùng revision và original delivery timestamps, first arrival phải được tính bằng **minimum trusted arrival timestamp**, không phải raw row gặp đầu tiên trong iteration. Chương trình Java demo giữ `Order.firstArrival` sẵn trong payload để đơn giản hóa; production test cần raw attempt timestamps thực và canonical first-arrival calculation.

### 15.3. Metamorphic test 2 — Thay worker/shard layout

Chạy same logical snapshot với:

```text
1 worker / 3 shards
2 workers / 5 shards
4 workers / 7 shards
8 workers / 16 shards
```

Sau khi sort receipts theo semantic key, cần equality về outcome, reason, authoritative evidence, source/metric counts và policy decisions. Elapsed time và thread IDs không cần giống. Nếu một rule thật sự phụ thuộc source ordering, test phải giữ đúng keyed ordered processing, không dùng random partition rồi kỳ vọng kết quả như pure rules.

### 15.4. Property test 3 — Chia và gộp theo mọi cây hợp lệ

Với summaries A,B,C:

```text
combine(combine(A,B),C)
    == combine(A,combine(B,C))

combine(A,empty) == A
combine(empty,A) == A
```

Đối với counts/`BigDecimal` và exact set union, các tính chất được kỳ vọng khi không có overflow/rounding và no duplicated logical input. Với ordered stateful checks, combine phải mang boundary state/source sequence và thường **không giao hoán**; không tự hoán đổi B/A.

### 15.5. Property test 4 — Thêm replay không đổi logical metrics

Thêm delivery thứ ba cho E04 với same revision/payload và delivery ID mới:

```text
raw deliveries 17 -> 18
replay extras 2 -> 3
canonical events 15 -> 15
expected source 16 -> 16
trusted rule instances 60 -> 60
amount 1245 -> 1245
outcomes P47/F7/U2/N4 unchanged
```

Nếu canonical count tăng, đó là bug dedup grain. Nếu raw audit không tăng, hệ có thể mất dấu retry; tùy policy raw duplicate delivery IDs còn có một tầng duplicate transport khác. Đừng dùng `distinct(payload)` để dedup hai legitimate different events có nội dung giống nhau.

### 15.6. Property test 5 — Hai FAIL cùng một logical event

E11 Customer FAIL và Timeliness FAIL:

```text
rule FAIL instances contributed by E11 = 2
distinct bad logical events contributed by E11 = 1
```

Nếu đổi shard assignment của E11, hai totals không đổi. Dùng failed event key set hoặc per-event OR flags sau keyed merge, không cộng counts of distinct bad records nếu một event có thể xuất hiện ở nhiều shards/revisions.

### 15.7. Failure injection 1 — Một task bị exception giữa run

```text
expected checks 60
59 successes, E09 TIMELINESS transient failure

expected:
  technical error 1
  trusted result count 59
  missing trusted check 1
  no additional data FAIL
  no final SEALED/PUBLISHED state
```

`Future.get()` ném `ExecutionException` khi một task uncaught-exception. Nếu service đặt `try/catch` ở task boundary, vẫn phải đưa technical status vào reconciliation; **không** drop entire failed future rồi chỉ đếm 59 successful. Báo run incomplete với reason/owner/deadline.

### 15.8. Failure injection 2 — Worker dừng sau ghi result trước ACK

1. Worker A nhận check E09/TIMELINESS, ghi trusted result và commit.
2. ACK tới coordinator mất.
3. Lease hết hạn; worker B retry cùng check.
4. Worker B đọc committed result/fingerprint; không ghi khác decision hoặc duplicate effect.
5. Reconciler thấy **one authoritative result**, attempts có thể ≥2.
6. Consumer apply một generation hiệu ứng theo inbox key.

Test phải kiểm **effect state**, không chỉ COUNT rows trong worker memory.

### 15.9. Failure injection 3 — Fencing token lỗi thời

Worker A lease token 7 và bị pause, worker B lease token 8/commit mới. Khi A resume, storage CAS với token 7 phải **fail**. Không cho result cũ overwrite authoritative current. Có thể cần DB isolation/retry logic để handle race unique indexes, lost updates, phantom/source generation changes; test bằng injected barriers/latches nhưng không đồng nhất Java latch với distributed commit.

### 15.10. Failure injection 4 — Reference snapshot đổi giữa các shards

Một test cố ý để worker A đọc reference R10, worker B đọc R11:

- Với run đã pin R10, receipt của worker B là **STALE_RESULT/VERSION_MISMATCH**.
- Không merge hai snapshots thành một P/F count.
- Không dùng `latest` fallback để làm full coverage.
- Sau approved correction R11, tạo run/generation mới và recompute impacted business events.

Đây là **consistency failure của phép đo**, không phải lý do kết luận event data sai.

### 15.11. Failure injection 5 — Một source partition không có arrivals

Giả sử p1 của producer manifest có 6 expected keys nhưng không phát bất kỳ raw delivery:

```text
source expected p1: 6
arrived p1: 0
missing p1: 6

worker tasks for p1: perhaps 0
all submitted futures: may complete successfully

correct product verdict:
  SOURCE_INCOMPLETE
  not PASS just because no rule FAIL exists
```

Scheduler/manifest monitor phải biết p1 dù worker chưa submit gì; source missing và evaluator check inventory là hai lớp riêng. Test này đặc biệt quan trọng trong hệ stream/batch chịu lỗi producer.

### 15.12. Failure injection 6 — Timeout sau khi một phần checks đã hoàn thành

Một shard có 20 expected checks, ghi 12 trusted rồi timeout. Reducer không thể chỉ nhận summary `successCount=12` và suy 8 còn lại PASS. Cần:

```text
expected set of 20 keys
trusted committed set of 12 keys
missing 8 keys
attempt/error states by each expected key
retry/resume with fencing
```

Nếu retry lại cả shard, 12 checks đã commit sẽ được idempotent reconciliation, còn 8 pending được đánh lại; không tạo 32 trusted results cho 20 expected keys.

### 15.13. Boundary test cho numeric/time

| Input | Rule | Expected |
| --- | --- | --- |
| Customer NULL/space-only | CUSTOMER_REQUIRED | FAIL. |
| Customer Unicode whitespace | CUSTOMER_REQUIRED | Theo versioned normalization; không mặc định Java/SQL giống nhau. |
| PAID amount 0 | PAID_AMOUNT_POSITIVE | FAIL. |
| PAID amount -0.01 | PAID_AMOUNT_POSITIVE | FAIL nếu currency precision cho phép. |
| REFUNDED amount -40 | PAID_AMOUNT_POSITIVE | Verified N/A. |
| UNKNOWN_CODE amount 120 | PAID_AMOUNT_POSITIVE | U applicability, status FAIL. |
| First arrival đúng 15 phút | ARRIVAL_WITHIN_15M | PASS. |
| First arrival 15 phút 1 microsecond | ARRIVAL_WITHIN_15M | FAIL nếu precision/contract tương ứng. |
| First arrival trước event-time | ARRIVAL_WITHIN_15M | U clock integrity, không trừ ABS. |
| Two same event/revision different signed payload | Canonicalization | Conflict, không chọn last writer. |
| Same logical event revision 2 approved | Source correction | New generation/re-evaluation/retractions. |
| Required source key absent | Source manifest check | Missing source, không tạo row-level FAIL giả. |

### 15.14. Độ tin cậy của concurrency tests

Một chương trình chạy 100 lần không race không chứng minh không race ở production. Kết hợp:

- Immutable data model/pure functions và review concurrency invariants.
- Static analysis/compiler warnings/code review.
- Deterministic injected barriers, timeouts và stale token tests.
- Randomized scheduling/soak/chaos với bounded time.
- Database transactional serializability/idempotency proofs.
- End-to-end independent source/consumer reconciliation.

Không tăng số lần `Thread.sleep(10)` như một cách duy nhất test race; sleep-based tests thường flaky, không chắc tái hiện interleaving cần kiểm.

## 16. Tối ưu hiệu năng mà không bỏ qua việc kiểm đúng

### 16.1. Throughput có nhiều đơn vị, cần ghi đúng

```text
raw deliveries / second
canonical logical events / second
expected rule instances / second
trusted matching decisions / second
policy decisions / second
consumer applied effects / second
```

Nếu 15 logical events nhân 4 rules tạo 60 checks, đó là **4 checks/event**; 17 raw attempts không được nhân 4 rồi nói 68 distinct business decisions. Với source hàng triệu events, tỉ lệ invalid/conditional/N/A/reference-heavy rules có thể làm cost/rule instance khác nhau, cần profile rule mix và source partitions.

### 16.2. CPU-bound vs I/O-bound executor sizing

Pure validations (required/domain/simple regex) chủ yếu CPU và memory bandwidth. Reference lookups/DB persistence có thể I/O-bound, cần bounded concurrency, connection pool limits và timeouts. Không chọn `workers=1000` khi JDBC pool có 20 connections mà chưa đo queue/DB saturation; kết quả có thể chậm hơn, timeout tăng và business quality metrics mất coverage.

### 16.3. Bounded queues và backpressure

`ThreadPoolExecutor` với `ArrayBlockingQueue` có giới hạn hữu hạn trong demo. Khi overloaded production:

- Từ chối/defer upstream work có **recorded status**, không drop silently.
- Dùng lease/queue/partition credits và retry-after/backoff.
- Theo dõi offered rate, accepted rate, worker service rate và backlog.
- Phân loại threshold exceeded thành operational incident, không thêm data FAIL.
- Không seal batch khi còn queued work hoặc expected metrics chưa có.

`CallerRunsPolicy` có thể giúp backpressure trong một số designs, nhưng thay đổi thread thực thi (caller thread làm task); cần kiểm latency/deadlines và không dùng nếu caller là thread quan trọng của broker ACK mà không có capacity plan.

### 16.4. Work unit size và overhead

Một task mỗi event tạo nhiều scheduling overhead; một task toàn batch làm mất parallelism/recovery granularity. Chọn shard/microbatch size theo:

```text
task overhead
rule cost distribution
expected check count
reference snapshot reuse
checkpoint/write batch size
memory per in-flight task
replay and failure recovery cost
business deadline / tail latency
```

Thử nhiều chunk sizes trên representative data, kiểm **đúng 60 outcomes** khi thay chunk size trong fixture. Không chỉ chọn theo max CPU utilization.

### 16.5. Cache an toàn theo source/reference version

Một reference cache key nên bao gồm `tenant_id,reference_snapshot_id,business_key,as_of` hoặc valid-time semantics tương đương. Cache `customerId→latestStatus` trần dễ khiến cùng customer/event có kết quả khác khi CDC cập nhật. Có thể chia immutable caches theo snapshot hoặc load once per run, nhưng cần privacy/TTL/memory controls.

### 16.6. Batch insert và transaction boundaries

Gom 500 receipts/transaction có thể giảm I/O, nhưng cần idempotent keys, commit state và resume nếu transaction thất bại. Đừng ghi metric `completed=500` **trước** DB commit. Nếu 300 receipts commit rồi process crash, retry phần còn lại phải không nhân 300 trusted results. Quản trị WAL/index bloat, connection pool, hot-key row locks và unique conflict rates.

### 16.7. Thống kê p95/p99 từ nhiều shards

Latency của worker A khác worker B; `AVG(workerP99)` không là global p99. Thu per-event/check observations đúng grain hoặc merge quantile sketch có error policy; đồng thời báo worst shard/tenant tail để tránh che hot key. Include timeouts/cancelled runs trong SLA/censored data, không lọc bỏ rồi tuyên bố p99 cải thiện.

### 16.8. Không đặt throughput lên trước correctness gate

Hai designs:

```text
candidate A:
  100,000 checks/s
  0 MISSING_RESULT
  exact source/revision/consumer reconciliation

candidate B:
  140,000 checks/s
  10% checks silently dropped at peak
  dashboard computes PASS on remaining
```

B **không** phải tối ưu chấp nhận được dù throughput headline cao hơn. Ưu tiên **functional correctness + measurement coverage**, sau đó so resource budget, latency/cost và scalability. Đo current performance trên cùng snapshots/rules/expected population, không so candidate chỉ chạy 70% workload với baseline 100%.

### 16.9. Workload đại diện cho DQ còn có failure paths

Một benchmark tốt gồm:

| Kịch bản | Điều cần kiểm |
| --- | --- |
| Uniform 1M events | Throughput cơ sở, exact counts. |
| Một tenant/key cực nóng | Skew, worker lag, memory, ordered rules. |
| High-cardinality IDs | Hash/map/aggregation pressure. |
| 10% duplicate deliveries | Canonical counts và idempotent effect. |
| Source correction bursts | Re-evaluation/retractions, version fencing. |
| Unsealed reference | U/hold, backlog/recheck, không false orphan. |
| Missing source partitions | Independent expected manifest catches absent tasks. |
| Worker restart/ACK loss | Exactly-once effect, no stale results. |
| Slow DB/reference | Bounded queue, retry and circuit breaker. |
| Conditional rule U/N/A mix | Applicability P/F denominators remain correct. |
| Large payload variance | Parsing/GC/I/O costs under realistic width/entropy. |
| Concurrent readers/writers | Isolation and run snapshot consistency. |

Không lấy synthetic `repeat('X')` siêu dễ nén làm đại diện JSON entropy thật rồi tuyên bố data throughput production. Ghi row sizes/tenant/skew/burst, source/cutoff/rule mix, CPU/RAM/I/O/network và p50/p95/p99 theo đúng stage.

### 16.10. Cost observability và giới hạn giám sát

Metric labels nên ở mức `tenant tier / source / ruleId / version / outcome / bounded errorClass` thay vì event IDs, customer IDs, raw SQL, payload hashes hay secrets. Giữ detailed per-event evidence trong restricted store có ACL/retention và correlated IDs, tránh PII leak/high cardinality. **Independent heartbeat** phải quan sát expected run không được lập lịch/chưa ghi dù worker process chết.

## 17. Runbook triển khai song song an toàn cho DATA_QUALITY

### 17.1. Pha A — Chốt business grain và nguồn kỳ vọng

1. Liệt kê tenant/source/batch/window, logical event key, source revision, producer partition/epoch/sequence.
2. Xác minh expected source manifests/keyspace, cutoff, source SLA và những partitions có thể vắng hẳn.
3. Định nghĩa raw attempts, canonical events và consumer effects là **ba grains khác nhau**.
4. Pin source/reference/rule/policy versions, valid-time/as-of semantics và approval.
5. Phê duyệt six-dimension requirements, mandatory rules, P/F/U/N/A behavior, acceptable exceptions.
6. Xác định loại rules độc lập vs keyed/stateful/cross-source, memory/latency budget.
7. Bảo vệ PII, evidence refs, restricted audit và retention ngay từ input design.

**Đầu ra:** một run plan có authoritative snapshot/versions và expected populations, không chỉ danh sách threads cần spawn.

### 17.2. Pha B — Canonicalize và đóng snapshot

1. Lưu raw deliveries/producer IDs, first trusted arrival và source revisions.
2. Kiểm duplicate delivery IDs, same-revision payload conflicts và authoritative corrections.
3. Dựng one-current-authoritative-record-per-logical-key theo contract.
4. So canonical source key set với verified manifest **cả missing/unexpected**.
5. Pin source snapshot S1 và reference R1; không đọc mutable latest trong lúc evaluate.
6. Quarantine conflicting inputs thay vì `last-write-wins`; ghi issue owner.
7. Tạo source quality status và giữ source partitions thiếu kể cả khi no row arrival.

**Đầu ra:** immutable logical input và source completeness evidence để lập expected checks.

### 17.3. Pha C — Plan và phát tasks có giới hạn

1. Dựng expected rule-instance inventory từ canonical events và mandatory versioned rule catalog.
2. Thêm scope-level checks cho expected producer manifests/sequence coverage.
3. Chia per-row pure rules theo stable shards; keyed rules theo producer/order state ownership.
4. Tạo leases/fencing tokens, per-rule budgets, bounded queues/backpressure.
5. Truyền cùng pinned run context vào mọi worker, không fallback latest reference.
6. Thực thi independent rules, trả typed outcomes hoặc technical execution states.
7. Persist attempts và trusted results atomically/idempotently theo stable check keys.

**Đầu ra:** kết quả có provenance, không phụ thuộc thread scheduling hoặc broker retry.

### 17.4. Pha D — Reconcile trước khi tổng hợp và publish

1. So expected source keys, expected partitions, expected rule checks với **trusted actual**.
2. Phát hiện missing, stale, conflicting, out-of-run, duplicate receipts và wrong source revisions.
3. Chỉ tính P/F/U/N/A từ receipts có đúng context và execution SUCCEEDED.
4. Cộng BigDecimal/long đúng unit/grain; dedup logical bad keys trước đếm distinct.
5. Với sequence/window rules, kiểm boundary state giữa chunks và source watermarks/manifests.
6. Kiểm independent truth cho accuracy và consumer reconciliation cho consistency.
7. Policy đánh row/quarantine/alert/hold và batch publication gate tách nhau.
8. Seal metric/policy generation bằng transaction và ghi outbox cùng quyết định.

**Đầu ra:** metric snapshots đúng source/rule/reference versions và chính sách đã duyệt; **không** đổi sample denominator để che missing checks.

### 17.5. Pha E — Khi một worker dừng giữa run

1. Independent monitor thấy expected run/check chưa có matching trusted receipt tại deadline.
2. Ghi attempt/heartbeat/lease status, không tự đặt data FAIL/PASS.
3. Kiểm task có commit trước crash không; read trusted result theo stable key/fingerprint.
4. Nếu chưa commit, lease/fence và retry/redispatch đúng source/run context.
5. Nếu đã commit, không ghi duplicate trusted result/effect.
6. Quarantine conflicting receipt nếu source/rule/version payload khác.
7. Reconcile lại expected sets; chỉ khi đủ mới xét publication.

**Đầu ra:** phục hồi không mất outcome và không nhân business effects.

### 17.6. Pha F — Khi reference chưa sẵn hoặc thay giữa run

1. Kiểm expected reference snapshot manifest, CDC readiness và valid-time.
2. Nếu chưa sealed, checker có thể trả U theo contract hoặc executor hold; không orphan FAIL giả.
3. Nếu dependency timeout, ghi retryable execution failure/no outcome.
4. Nếu snapshot mới R2 xuất hiện, không ghép receipts R1/R2 cùng run nếu chưa có approved compatibility proof.
5. Tạo new run/generation khi correction được xác nhận.
6. Re-evaluate impacted events, retract old contributions và reconcile consumers.
7. Giữ historical U/FAIL/cutoff và correction reason/provenance.

### 17.7. Pha G — Khi source revision được sửa

Ví dụ E05 -20→+20:

1. Xác minh source owner/authoritative revision2 và payload digest.
2. Xác định impacted rule `PAID_AMOUNT_POSITIVE`, aggregate amount/current metrics và policy action.
3. Không cộng revision2 thành event mới; current key count giữ 15.
4. Re-evaluate trong source snapshot S2/rules-v1 hoặc rule set được phê duyệt.
5. Update current sums bằng delta +40, rule FAIL count -1, distinct bad -1.
6. Policy E05 có thể chuyển QUARANTINE→ACCEPT ở generation mới nếu mandatory checks đủ.
7. Commit compensation/retraction/outbox, yêu cầu consumer applied-generation proof.
8. Giữ old FAIL và historical source-time evidence.

### 17.8. Pha H — Release, canary, rollback và closure

- So baseline sequential và candidate parallel trên **cùng** canonical snapshot/rule/reference versions.
- Shadow/canary không phát duplicate business effects.
- Theo dõi loss of expected check coverage, wrong outcome maps, version conflicts, queue/worker tail.
- Nếu semantic mismatch, HOLD/rollback candidate dù throughput tốt hơn.
- Chỉ publish khi source expected coverage, mandatory decisions, evidence và policy threshold đạt hoặc có authorized partial waiver.
- Consumer apply đúng generation; old/new financial impacts và source expected set reconciled.
- Đóng incident khi có source→evaluation→policy→consumer proof, owner, SLA và recurrence monitor.

### 17.9. Báo cáo run mẫu

```yaml
report:
  service: "DATA_QUALITY"
  title: "Parallel checks without distorted results"
  example_status: "SYNTHETIC_ORACLE_NOT_PRODUCTION_RUN"
  run_id: "DQ-PARALLEL-R1"
  source_snapshot: "CANONICAL-S1"
  producer_manifest: "M1"
  rule_catalog: "rules-v1"
  policy_version: "P1"
  source:
    expected_logical: 16
    canonical_arrived: 15
    raw_deliveries: 17
    retry_deliveries: 2
    missing_source_ids:
      - "E16"
  checks:
    expected_on_arrived: 60
    expected_outcomes_if_all_success:
      PASS: 47
      FAIL: 7
      INSUFFICIENT_DATA: 2
      NOT_APPLICABLE: 4
    distinct_bad_logical_events: 6
  aggregate:
    canonical_amount_vnd: 1245
    canonical_paid_amount_vnd: 1055
    raw_attempt_amount_vnd: 1285
  actions_if_fully_evaluated:
    ACCEPT: 8
    ACCEPT_WITH_ALERT: 3
    QUARANTINE: 4
  batch_publication: "REJECT_PUBLICATION"
  reason: "E16 missing against verified expected source manifest"
  measured_production_latency_ms: null
  evidence_ref: "synthetic-fixture-not-signed"
```

Đây là kết quả **số học kỳ vọng**, không phải log executor đã chạy hay chứng cứ producer/consumer thật. Trong hệ production, phải lấy P/F/U/N/A từ **trusted result ledger sau reconciliation**, không chép số oracle ở đây vào operational dashboard.

## 18. Anti-pattern có thể làm hệ nhanh hơn nhưng DQ sai hơn

### 18.1. Race và shared state

| Anti-pattern | Sai ở đâu | Cách sửa |
| --- | --- | --- |
| `int failCount++` từ nhiều threads. | Lost update. | Task-local counts + controlled merge; atomic counters cho telemetry. |
| `volatile int count++`. | Volatile không làm ++ atomic. | AtomicLong/LongAdder hoặc local aggregation. |
| `parallelStream().forEach(ArrayList::add)`. | ArrayList không thread-safe. | Immutable task results/Future collect. |
| Shared mutable `HashMap` caches. | Races, corruption, mixed versions. | Pinned immutable snapshot and version-keyed caches. |
| ConcurrentHashMap `put(latest)`. | Last scheduled writer không là authoritative revision. | Revision contract + conflict check + CAS. |
| Shared `AtomicReference previousEvent`. | Previous theo scheduler, không theo source sequence. | Ordered keyed state/boundary proof. |
| `ThreadLocal` giữ metrics giữa run. | Rò stale counts sang next tenant/run. | Task-scoped state, clear/remove, audit merge. |
| `Future.get` xong nên source/DB/consumer xong. | Future chỉ local completion. | Durable receipt/publish/consumer barriers. |

### 18.2. Grain, manifest và event identity

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Raw `COUNT(*)` làm business event count. | E04/E07 replays làm 17 thay 15. | Canonical unique logical keys/revisions. |
| `COUNT(actual)` làm `expected`. | Worker drop result thì coverage vẫn 100%. | Independent expected rule inventory. |
| Không có event E16 → không đếm missing. | Source incompleteness bị che. | Verified producer manifest. |
| Count totals bằng nhau nên keyspace bằng. | Missing và unexpected bù nhau. | Two-way set difference/anti-join. |
| Hai payload cùng event/revision chọn random. | Source truth sai phụ thuộc arrival order. | Same-revision conflict quarantine/owner. |
| Cộng current revision và correction. | Counts, sums, business effects nhân bản. | Retract old contribution/current authoritative. |
| Group theo order ID thiếu tenant/source. | Hai nguồn đồng ID bị gộp. | Composite namespace/event key. |
| `distinctBadEvents=sum(FailByRule)`. | E11 đếm hai lần. | Per-event OR/unique key set. |

### 18.3. Reducer và kỹ thuật song song

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Shared mutable identity trong `parallel reduce`. | Race, non-associative reduction. | Immutable summaries/correct collector. |
| `double` cho tiền. | Tổng đổi theo reduction tree. | BigDecimal/integer units, explicit rounding. |
| `AVG(local_p99)`. | Không là global p99. | Merge event observations/sketch. |
| `SUM(local_distinct_customer)`. | Khách chung shards bị đếm nhiều. | Exact union/approved sketches. |
| Merging summaries không unique check. | Cùng event ở 2 shards đếm hai lần. | Stable exclusive sharding + result key dedup. |
| LAG rule mỗi shard tự bắt đầu state rỗng. | Bỏ regression ở chunk boundary. | Keyed ordered lane/boundary summaries. |
| Shard theo event ID cho CDC sequence rule. | Event cùng order-key bị tách, source order sai. | Source partition/epoch/order-key strategy. |
| Caller catches future exception and returns empty list. | Mất check nhưng total PASS giả. | Explicit failed task / MISSING_RESULT and HOLD. |
| `CompletableFuture.allOf(submitted)` là all expected. | Không biết source/window/check chưa submit. | Durable expected inventory + reconciliation. |

### 18.4. Rule, reference và outcome semantics

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| E12 lag âm → PASS vì `-2 < 15`. | Che clock integrity issue. | U_CLOCK và source clock investigation. |
| E13 status invalid → amount N/A. | Không chứng minh PAID applicability. | Status FAIL, dependent rule U. |
| N/A/U/MISSING đều được coi PASS. | Không còn quality coverage thực. | Tách P/F/U/N/A và execution states. |
| Reference not-ready lookup âm tính → orphan FAIL. | False positive do CDC lag. | U/readiness proof hoặc retry execution lỗi. |
| Worker A R10, worker B R11 trong cùng run. | Mixed knowledge state, outcome inconsistent. | Pin reference snapshot, reject stale receipts. |
| Join reference duplicate rồi SUM amount. | Fanout nhân business totals. | Per-event as-of match count 0/1/>1. |
| Positive amount → financial accuracy PASS. | Có thể sai hóa đơn, source-of-truth. | Independent truth and discrepancy tolerance. |
| DQ score bỏ dimensions chưa đo. | Score tăng khi evaluator chết. | Evidence coverage và NOT_MEASURED states. |

### 18.5. Retry và publication

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Last-writer-wins result commit. | Stale worker ghi đè. | Lease fencing + CAS/generation. |
| `ON CONFLICT DO NOTHING` không kiểm payload. | Conflicting results bị mất dấu. | Compare fingerprints/evidence or escalate. |
| ACK mất → ghi hai quarantine effects. | Duplicate business impact. | Transactional decision/outbox/inbox. |
| Retry bằng cách tạo new logical check ID. | Attempt biến thành distinct result. | Stable evaluation key + attempt ID riêng. |
| Batch seal dù mandatory check thiếu. | Publication sai số liệu. | Durable reconciliation barrier. |
| Tắt rule expensive để throughput tăng. | Bỏ measurement scope, dashboard đẹp giả. | Same rule inventory/quality oracle first. |
| “Worker hoàn thành” = “consumer đã áp dụng”. | Downstream stale output. | Applied generation checkpoint. |
| Backfill xóa historical SLA breach. | Mất audit, chất lượng kịp thời sai. | Current metrics revision + immutable historical breach. |

### 18.6. Ba ví dụ chẩn đoán nhanh

**Ví dụ A — 17 successes, nhưng expected business là 16:** Nếu 17 là raw deliveries, không thể dùng làm source coverage; canonical count=15 và expected manifest=16. Kiểm replays E04/E07 và missing E16.

**Ví dụ B — 60 expected checks, 59 results, 0 execution FAIL displayed:** Một worker có thể timeout. Muốn kết luận measurement complete phải thấy 60 trusted matching keys; `0 data FAIL` trên 59 results không có giá trị chứng minh 60 checks đã PASS.

**Ví dụ C — chạy 8 workers làm amount khác 1 worker:** Đầu tiên kiểm raw vs canonical, duplicate keys giữa shards, BigDecimal/currency normalization và source revision mixing; không chỉ đổ lỗi “floating point rounding” nếu dữ liệu dùng exact decimals.

## 19. Bài thực hành có đáp án

### Bài 1 — Race của counter khi hai threads cùng tăng

Counter `failCount=5`. Hai threads cùng chạy `failCount++` và cả hai đọc giá trị 5 trước khi ghi.

**Đáp án:** cả hai có thể ghi 6 → chỉ tăng 1 thay vì 2, **lost update**. `volatile` không sửa được read-modify-write. `AtomicInteger`/`LongAdder` có thể đảm bảo atomic counting cho attempts; để đếm unique logical fail, còn cần stable evaluation key và reconciliation/dedup.

### Bài 2 — Vì sao `LongAdder` đúng mà dashboard sai?

Một broker gửi E04 hai deliveries (same logical source revision); LongAdder đo 17 raw deliveries trên fixture.

**Đáp án:** `rawDeliveries=17` đúng ở tầng vận chuyển. `canonicalLogicalEvents=15`, `expectedSource=16`, `replayExtras=2` và `missingSource=1`. Không lấy 17 làm source-arrival coverage; một atomic counter không tự nhận biết business grain hay source missing.

### Bài 3 — Đối soát ba partition p0/p1/p2

Manifest có E01..E16, shard `numericID mod3`, raw retries E04/E07, E16 missing.

**Đáp án:** p0 expected5/arrived5/raw5; p1 expected6/arrived5/raw7/missing1; p2 expected5/arrived5/raw5. Tất cả cộng thành 16/15/17/missing1. `p1 raw7>expected6` **không** có nghĩa p1 thừa một authoritative business event; p1 vẫn thiếu E16.

### Bài 4 — Đếm P/F/U/N/A trên bốn rules

CUSTOMER P13/F2; STATUS P14/F1; PAID_AMOUNT P9/F1/U1/N4; TIMELINESS P11/F3/U1.

**Đáp án:** `P=47,F=7,U=2,N/A=4`, tổng `60=15×4`. Nếu chỉ lấy `F=7` rồi tính pass share `(60−7)/60`, sẽ coi U và N/A là PASS. Pass share phải theo từng rule và applicable/trusted population, kèm U/N/A/measurement coverage riêng.

### Bài 5 — Số bản ghi lỗi duy nhất

E03 customer FAIL; E05 paid amount FAIL; E06 late FAIL; E11 customer+late FAIL; E13 status FAIL; E15 late FAIL.

**Đáp án:** `distinctBadEvents=6`, `ruleFailInstances=7`. E11 vi phạm hai checks nhưng chỉ một logical event. Đếm per-event OR flag hoặc set union các composite logical keys; không dùng `SUM(local distinct fail counts)` nếu một event có thể xuất hiện nhiều shards.

### Bài 6 — Hai phép tính amount khác nhau

Canonical 15 events có observed sum 1245 VND, E04 replay +80, E07 replay -40.

**Đáp án:** raw sum=`1245+80−40=1285 VND`; canonical sum vẫn **1245 VND**. PAID canonical sum **1055 VND**; raw PAID sum=`1055+80=1135 VND` vì E07 là REFUNDED. Không gọi raw transport sum là doanh thu.

### Bài 7 — Conditional paid-only rule

Trong 15 canonical events có 10 PAID, 4 known non-PAID và 1 UNKNOWN_CODE. Một PAID amount=-20.

**Đáp án:** `P9,F1,N/A4,U1`. Conditional applicable pass share `9/(9+1)=90%`. E13 UNKNOWN_CODE → STATUS_DOMAIN FAIL và paid applicability U, không N/A hay amount FAIL. Non-PAID amount âm E07 được verified N/A theo rule v1.

### Bài 8 — Event-time đến sau first-arrival?

E12 first-arrival lag=-2 phút. Java rule dùng `Duration.between(eventAt,firstArrival)`.

**Đáp án:** `INSUFFICIENT_DATA/CLOCK_INTEGRITY_UNKNOWN` theo contract, không PASS vì `-2<=15`. Cần kiểm clock skew/source timezone, event time provenance. Fixture policy cho SOFT U → ACCEPT_WITH_ALERT, nhưng sản phẩm rủi ro cao có thể HOLD; policy version phải ghi rõ.

### Bài 9 — Action precedence và số actions

HARD là CUSTOMER, STATUS, PAID_AMOUNT; SOFT là TIMELINESS. Tất cả 60 rule evaluations SUCCEEDED.

**Đáp án:** QUARANTINE=4 (E03,E05,E11,E13), ACCEPT_WITH_ALERT=3 (E06,E12,E15), ACCEPT=8 (E01,E02,E04,E07,E08,E09,E10,E14). `4+3+8=15`. Batch vẫn REJECT_PUBLICATION do E16 source missing; row actions và batch gate khác scopes.

### Bài 10 — Biến shared `previous` trong stream

Developer dùng `AtomicReference<Order> previous` và `parallelStream().forEach` để kiểm `eventAt` nondecreasing.

**Đáp án:** `AtomicReference` bảo đảm atomic update nhưng “previous” theo worker scheduling, không theo source sequence; kết quả order-check có thể đổi giữa runs. Phải partition by authoritative producer order key/epoch, sort/buffer by verified sequence, kiểm boundary state và expected manifest.

### Bài 11 — Một segment bỏ regression ở boundary

Chunk A có seq1 09:00, seq2 09:10; chunk B có seq3 09:05, seq4 09:20. Mỗi chunk chỉ tính internal regressions.

**Đáp án:** cả hai local counts=0, nhưng toàn chuỗi có **1 regression** tại seq2→seq3. Summary phải giữ first/last event-time và expected contiguous sequence proof; combiner kiểm boundary trước khi cộng internal counts.

### Bài 12 — Total `double` phụ thuộc reducer tree

Giá trị `a=1e16,b=-1e16,c=1`. Tính `(a+b)+c` và `a+(b+c)`.

**Đáp án:** trên IEEE-754 double thông dụng, kết quả lần lượt 1 và 0 do làm tròn `b+c` thành `-1e16`. Không dùng `double` cho tiền. Dùng `BigDecimal` hoặc minor units, cùng currency/rounding semantics, tránh intermediate `MathContext` rounding gây phụ thuộc thứ tự.

### Bài 13 — Một technical failure, không phát thêm dữ liệu FAIL

`ARRIVAL_WITHIN_15M` của E09 lỗi transient, vốn là PASS. Các rules khác chạy thành công.

**Đáp án:** expected checks=60, trusted results=59, execution failure=1, missing trusted check=1; trusted outcomes `P46/F7/U2/N4`. E09 chuyển từ ACCEPT sang RETRY_EVALUATION. Không tăng F thành 8 hoặc tự thêm PASS thứ 47. Source E16 vẫn missing, nên batch không được publish.

### Bài 14 — `Future.allOf` thành công nhưng batch vẫn sai

Scheduler chỉ submit tasks cho 15 arrived events; `allOf` hoàn thành. Producer manifest yêu cầu 16 events.

**Đáp án:** allOf chỉ chứng minh **15×4 submitted checks** hoàn thành, không chứng minh source expected E16 có. Source completeness=15/16=93,75%, batch gate REJECT_PUBLICATION theo fixture. Cần planner/manifest independent, không lấy successful futures làm expected source denominator.

### Bài 15 — Duplicate evaluation receipt

Hai workers ghi cùng `evaluationKey`, một PASS, một FAIL, cả hai dùng rule version 1 nhưng evidence/source payload khác.

**Đáp án:** `DUPLICATE_CONFLICT`, không chọn bản đến trước/last-writer hoặc `MAX(outcome)`. Xác minh source revision, snapshot, rule version, signature và fencing token; nếu legitimate correction thì tạo version/generation mới. Primary key/`ON CONFLICT DO NOTHING` đơn độc không giải quyết conflict semantics.

### Bài 16 — Worker stale commit

Worker A lease token 10 bị pause. Worker B token 11 commit generation mới. A resume muốn ghi.

**Đáp án:** storage CAS phải từ chối A vì token/generation không khớp, dù A có local synchronized block. Kết quả A có thể được giữ ở attempt/evidence ledger nhưng **không** được làm authoritative trusted result của generation mới.

### Bài 17 — Knowledge snapshot R10 và R11 bị trộn

Một event lookup customer trên R10, một event khác trên R11; reducer cộng cả hai vào cùng run G1.

**Đáp án:** sai tính nhất quán phép đo. Dùng pinned `reference_snapshot_id`/knowledge-as-of trong run; reject stale result. Nếu R11 là correction được owner approved, re-evaluate impacted source events và phát metric generation G2, giữ G1 để audit.

### Bài 18 — Sửa source revision E05

E05 PAID -20 được sửa approved rev2 thành +20. Giữ tất cả events khác, source E16 vẫn chưa đến.

**Đáp án:** current canonical sum `1245→1285 VND`; PAID sum `1055→1095 VND`; PAID F1→0, PAID P9→10; rule FAIL instances 7→6, bad logical events 6→5; arrived vẫn **15**, expected vẫn 16, missing E16=1. Current policy E05 có thể đổi action trong generation mới; historical data FAIL được giữ.

### Bài 19 — Performance candidate nhanh hơn nhưng lược bớt checks

Baseline 60 trusted checks/60 expected, 2.000 ms. Candidate 50 trusted checks/60 expected, 1.200 ms và dashboard vẫn chỉ tính `P/(P+F)` trên 50 results.

**Đáp án:** candidate **không đạt correctness**, thiếu 10 expected trusted results (coverage=83,33%). Không công nhận “40% faster” là cải tiến DQ khi bỏ checks. Đầu tiên sửa scheduler/worker/reconciliation, sau đó so latency/CPU/I/O trên cùng source/rules/expected inventory. Missing results không tự là data FAIL nhưng cần HOLD theo mandatory evaluation policy.

### Bài 20 — Thiết kế hệ DQ Java phân tán có thể kiểm toán

Một công ty dùng Kafka at-least-once, Java workers, PostgreSQL, CDC reference, order-event rules, uniqueness, drift, timeliness, producer replay và source corrections. Cần mở rộng xử lý song song mà không sai sáu chiều DQ. Hãy đề xuất architecture và test gates.

**Đáp án gợi ý:**

1. **Data contracts:** xác định source/tenant/event/revision identity, producer partition/epoch, source manifests, reference valid-time/knowledge-as-of.
2. **Input truth:** raw attempts immutable, verified manifest, canonical authoritative revisions, conflict detection.
3. **Run planning:** pinned source/ref/rule/policy snapshots, expected source/partition/rule inventories, generation id.
4. **Rule separation:** pure Java per-row rules P/F/U/N/A; executor technical status và policy action riêng.
5. **Sharding:** stable hash cho independent rules; keyed ordered lanes/chunk boundary state cho sequence/window rules.
6. **Task execution:** bounded pool/queue/backpressure, timeout, retries/jitter, lease token and fencing.
7. **Result ledger:** one trusted receipt per evaluation key/generation, attempt ledger riêng, reject stale/conflicts.
8. **Reducer:** exact sums in BigDecimal/appropriate units, unique keys for bad events, no local P99 averaging, source/semantic identities preserved.
9. **Measurement coverage:** expected−trusted=missing; P/F/U/N/A/M/STALE tracked, zero missing mandatory before seal.
10. **Quality gates:** completeness from source manifest, validity, accuracy from independent truth, referential consistency, uniqueness, timeliness.
11. **Policy:** HARD/SOFT severity, hold/quarantine/alert, batch vs record decisions và versioned waiver.
12. **Side effects:** atomic decision/outbox, consumer inbox dedup, exactly-once business effect, retraction on approved corrections.
13. **Correctness tests:** 1/2/4/8 workers, shard permutations, duplicate delivery, source missing, nested/time state, reference change, worker crash/ACK loss.
14. **Performance tests:** representative row widths/entropy, skew, burst, CDC corrections, CPU/heap/GC, reference QPS and end-to-end latency P99.
15. **Operations:** independent expected-run heartbeat, source/consumer reconciliation, audit evidence, owner/incident response/canary/rollback.

**Điều kiện chấp nhận:** kết quả **map evaluationKey→outcome** và source/metric/effect invariants giống nhau ở mọi cấu hình song song hợp lệ. Không đánh đổi độ chính xác, tính đầy đủ phép đo hoặc audit chỉ để tăng số checks/s.

## 20. Checklist cuối bài và các nguyên tắc thiết kế

### 20.1. Source identity, manifests và snapshot

- [ ] Xác định logical business event key gồm tenant/source/batch/event ID và source revision.
- [ ] Phân biệt delivery ID, logical key, source revision, rule check ID và effect key.
- [ ] Expected source keyspace/partition/windows độc lập với arrived events.
- [ ] Producer manifest có source, cutoff, sealed/verified proof và owner.
- [ ] Không giả missing source là 4 record-level rule FAIL khi chưa có row.
- [ ] Kiểm expected−arrived và arrived−expected, không chỉ so totals.
- [ ] Lưu raw delivery attempts và first trusted arrival có provenance.
- [ ] Same-revision payload conflict được phát hiện/quarantine, không chọn ngẫu nhiên.
- [ ] Authoritative source correction có version, approval, source-of-truth.
- [ ] Canonical input có một authoritative revision mỗi event/as-of.
- [ ] Input được đóng snapshot trước khi worker chạy, không đổi `latest` giữa run.
- [ ] Reference snapshots/knowledge-as-of/valid-time được pin khi rules dùng external truth.
- [ ] Customer/reference readiness là checked source status, không tự coi lookup âm tính là FAIL.
- [ ] Source missing entirely vẫn xuất hiện trong expected manifest monitoring.
- [ ] Privacy, PII, payload refs/ACL/retention đã có policy.

### 20.2. Rule, source order và deterministic inputs

- [ ] Mọi rule có ID/version/dimension, applicability, reason code và target grain.
- [ ] Rule outputs có typed PASS/FAIL/U/verified N/A.
- [ ] Missing source/ref/applicability proof không bị biến thành PASS.
- [ ] Rule pure/stateless cho per-event checks hoặc có snapshot context bất biến.
- [ ] Rule không tự lấy `Instant.now()` khi hợp đồng yêu cầu common cutoff.
- [ ] Rule không tự gửi alert, quarantine, retry hay commit DB.
- [ ] Rule SQL/Java có normalization/version conformance cho NULL/blank/Unicode.
- [ ] Tiền và units dùng BigDecimal/integer minor units, không dùng double cho financial totals.
- [ ] Source sequence/window rule có order key/producer epoch đúng.
- [ ] Stateful processing giữ keyed order/watermark/first-last segment boundary state.
- [ ] Arrival order không được nhầm với source event-time/business order.
- [ ] Sequence gaps được kiểm với expected range manifest, không chỉ LAG trên arrivals.
- [ ] Temporal JOIN half-open, pinned ref và exact match count 0/1/>1 khi phù hợp.
- [ ] Accuracy/consistency/uniqueness cần independent truth/effect proof ngoài per-row predicates.

### 20.3. Java threading và bounded execution

- [ ] Không tăng shared `int`/`volatile int` bằng `++` từ nhiều threads.
- [ ] Không `ArrayList.add`/`HashMap.put` concurrent khi chưa có sync/ownership đúng.
- [ ] Atomic/LongAdder counts chỉ dùng trên grain đã canonicalize/được phép đếm.
- [ ] Không dùng `AtomicReference previousEvent` để thay producer sequence order.
- [ ] Task local state có owner và lifecycle rõ, không rò `ThreadLocal` giữa runs.
- [ ] Mutable reference cache không refresh giữa một run đã pin snapshot.
- [ ] `ExecutorService` có bounded concurrency/queue, timeout và backpressure.
- [ ] Future completion/error/cancellation được theo dõi đủ cho mỗi expected task/check.
- [ ] Exceptions kỹ thuật không được nuốt để tạo data FAIL/PASS giả.
- [ ] Retry có budget/backoff/jitter/deadline/circuit breaker.
- [ ] Worker leases có monotonic fencing tokens và generation CAS.
- [ ] `Future.get()`/`allOf` không bị dùng thay durable DB/consumer commit proof.
- [ ] Task/chunk sizes phù hợp CPU/I/O/GC/reference QPS và business deadlines.
- [ ] Hot-key skew không làm mất source order/coverage khi repartition.

### 20.4. Reducer, metrics và coverage

- [ ] Mỗi shard trả immutable result set/summary, không ghi shared mutable final counters.
- [ ] Reducer có identity và phép merge hợp lệ/associative theo semantic grain.
- [ ] Duplicate logical/evaluation keys được phát hiện, không last-write-wins.
- [ ] Same evaluation key nhưng payload khác được đánh DUPLICATE_CONFLICT.
- [ ] Decimal sums không intermediate rounding gây lệch theo reduction tree.
- [ ] Distinct bad logical events được dedup theo stable key trước khi đếm.
- [ ] Rule FAIL instances không bị đồng nhất với số distinct bad records.
- [ ] Global quantiles không được tính bằng trung bình local p95/p99.
- [ ] Distinct customers không được tính bằng tổng local distinct counts nếu keys cross-shard.
- [ ] Expected rule-instance inventory được lập trước task submission.
- [ ] Trusted decisions chỉ tính khi execution SUCCEEDED và versions/evidence khớp.
- [ ] MISSING/STALE/technical failures được giữ độc lập với P/F/U/N/A.
- [ ] U_CLOCK, U_REFERENCE và N/A được giữ reason/applicability proof riêng.
- [ ] Evaluator coverage có expected denominator không đổi khi worker chết.
- [ ] Source coverage và trusted rule coverage có hai mẫu số riêng.
- [ ] P/(P+F) chỉ dùng applicable trusted results; denominator 0 không coi 100%.
- [ ] Metric snapshots có run/source/rule/reference/policy versions, cutoff và evidence refs.
- [ ] Nếu chưa đo một dimension, ghi NOT_MEASURED thay vì full six-dimensional PASS.

### 20.5. Policy, persistence và consumer

- [ ] Policy có ID/version, severity HARD/SOFT và owner phê duyệt.
- [ ] HARD FAIL, HARD U, SOFT FAIL/U và execution gaps có action precedence rõ.
- [ ] Record-level action tách batch/product publication gate.
- [ ] Publication cần verified source/required rule coverage hoặc versioned waiver.
- [ ] Source missing E16 không biến thành full batch PASS vì 60/60 rule checks completed.
- [ ] Rule receipts và policy decisions giữ secondary observations, không che multi-fail E11.
- [ ] Trusted results một per check/generation được commit idempotently.
- [ ] Attempts nhiều lần có ledger riêng, không nhân business outcomes.
- [ ] Worker stale lease token/generation không được commit authoritative result.
- [ ] Kết quả khác payload cùng idempotency key không bị `ON CONFLICT DO NOTHING` che.
- [ ] Decision+outbox ghi trong cùng transaction, replay không tạo duplicate effects.
- [ ] Consumer inbox/dedup/applied-generation evidence được đối soát.
- [ ] Không cam kết exactly-once physical network delivery; định nghĩa exactly-once effect.
- [ ] Source correction rút đóng góp cũ và thêm phiên bản mới/rebuild chính xác.
- [ ] Backfill không xóa historical late/source-missing SLA breaches.
- [ ] Audit/quarantine có ACL, retention, owner, recheck trigger và closure evidence.

### 20.6. Kiểm thử, hiệu năng và vận hành

- [ ] Unit tests cho P/F/U/N/A, NULL/blank, amount, status, timeliness boundary/clock.
- [ ] Có fixtures với 16 expected/15 canonical/17 raw, E16 missing, E04/E07 replay.
- [ ] Có exact assertions P47/F7/U2/N4, 6 distinct bad events và 7 FAIL instances.
- [ ] Có exact assertions sums 1245 canonical, 1055 PAID, 1285 raw VND.
- [ ] Có assertions policy QUARANTINE4/ALERT3/ACCEPT8, batch reject.
- [ ] Chạy cùng snapshot ở nhiều layouts 1/3, 2/5, 4/7 workers/shards.
- [ ] Randomized raw order/permutation không đổi canonical first-arrival/outcomes.
- [ ] Thêm retries không đổi current logical metrics.
- [ ] Có regression test cho source sequence crossing shard boundaries.
- [ ] Có test E09 transient: expected60/trusted59/1 missing, không thêm data FAIL.
- [ ] Có test worker crash after commit, ACK loss, outbox retry/inbox dedup.
- [ ] Có test stale worker token và reference source snapshot mixing.
- [ ] Có test entire expected partition missing, producer silence và metric collector silence.
- [ ] Có test source correction revision n+1/retractions/metric consumer applied.
- [ ] Monitor expected runs/partitions/checks từ independent scheduler, không chỉ evaluator logs.
- [ ] Đo actual offered/accepted/trusted rate, queue backlog, CPU/heap/GC, reference QPS.
- [ ] Đo P50/P95/P99 theo đúng grain, không bỏ timeout hoặc trung bình shard P99.
- [ ] Benchmarks dùng representative width/entropy/skew/burst/rule mix/corrections.
- [ ] Candidate nhanh hơn chỉ được duyệt nếu semantic oracle/coverage gates đều đạt.
- [ ] Canary/rollback/reopen có bằng chứng source→DQ→policy→consumer.

### 20.7. Bảy nguyên tắc phải nhớ

1. **Thread-safe chưa chắc business-correct.** Atomic counters có thể đếm đúng 17 raw deliveries nhưng sai business count 15; concurrent maps có thể chọn nhầm source revision nếu thiếu authority.
2. **Đúng grain trước khi đúng concurrency.** Canonicalize source identity/revisions và pin source/ref/rule versions trước khi chia shards; retry attempts khác logical events và effects.
3. **Không có dữ liệu vẫn cần có kỳ vọng.** Expected source manifests và expected rule inventories phải độc lập với arrivals/worker submissions, nhờ đó phát hiện E16 missing và mọi MISSING_RESULT.
4. **Reducer cần tính chất đại số và bằng chứng.** Dùng exact BigDecimal/sums/set union hoặc boundary-aware state cho ordered rules, không tin local P99 average, `double` hoặc shared mutable counters.
5. **Execution failure khác data FAIL.** Một E09 timeliness check timeout phải cho 59 trusted results, 1 missing và retry/hold, **không** được tạo PASS hoặc FAIL giả để làm đủ 60.
6. **Distributed effects cần generation, CAS và outbox/inbox.** Fencing chống worker cũ, idempotent check keys chống retry double-count, correction/retraction giữ current và historical results nhất quán.
7. Với **DATA_QUALITY**, hiệu năng xử lý song song chỉ có ý nghĩa khi sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** vẫn được đo theo **đúng nguồn, ngữ nghĩa, phiên bản, mẫu số và bằng chứng**, và consumer nhận đúng thế hệ kết quả. **Nhanh hơn nhưng mất một expected check không phải tối ưu chất lượng dữ liệu.**
