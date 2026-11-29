# Phối hợp ghi kết quả với tiến độ xử lý

> **Chương:** Công bố đầu ra  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **đã tính xong**, **đã ghi tạm**, **đã commit ở sink**, **đã công bố cho người đọc** và **đã xác nhận tiến độ nguồn**; không gộp các mốc này thành một trạng thái “done”.
2. Giải thích hai cửa sổ lỗi đối nghịch: **ACK/checkpoint trước khi ghi kết quả** có nguy cơ mất dữ liệu, còn **ghi kết quả trước ACK** có thể bị phát lại và cộng trùng.
3. Thiết kế phối hợp **source cursor/offset**, **processing state** và **sink commit** bằng transaction, idempotent upsert, checkpoint barrier hoặc staging + manifest tùy khả năng hệ thống.
4. Nêu rõ phạm vi của at-most-once, at-least-once và exactly-once **effect**, không suy rằng handler Java chỉ thực thi một lần.
5. Viết Java 17 mô phỏng sự cố sau khi sink áp dụng một giao dịch nhưng trước khi xác nhận offset, sau đó replay an toàn, đối soát `SUM/COUNT` với kết quả Stream API.
6. Giải thích quy tắc **checkpoint chỉ vượt qua những offset đã hoàn tất liên tục** khi xử lý song song, và cách giữ keyed state, window, watermark hoặc CDC revision nhất quán.
7. Thiết kế công bố báo cáo batch bằng file staging, checksum, manifest/version và atomic visibility; xử lý retry, speculative task, backfill và rollback.
8. Xây dựng ma trận lỗi, metric, bất biến đối soát và bài tập áp dụng cho batch, streaming, xử lý phân tán và nhiều sink.

## 2. Bài toán: ghi doanh thu thành công nhưng nguồn chưa biết

Một job `DATA_PROCESSING` đọc các sự kiện thanh toán `PAID`, normalize tiền tệ, làm giàu `customerTier`, nhóm theo `(businessDay, customerTier)` rồi ghi bảng tổng doanh thu. Nguồn có thể là file batch hoặc topic streaming; sink có thể là database, object storage hoặc broker.

Giả sử worker nhận sự kiện:

```text
source partition=3, offset=125
eventId=e-101, paymentId=p-01
customerId=c-01, amountUsd=100.00
```

Worker tính đúng `SUM += 100.00, COUNT += 1`. Database đã **commit**. Ngay sau đó worker chết, trước khi ACK hoặc lưu checkpoint nguồn. Khi chạy lại, hệ thống đọc tiếp từ offset cũ và gặp **chính sự kiện e-101 thêm một lần**.

Nếu handler chỉ gọi lại lệnh tăng tổng, doanh thu có thể thành `200.00`. Nếu worker làm điều ngược lại — ACK offset trước khi sink commit rồi chết — sự kiện có thể **không bao giờ được gửi lại**, dù chưa có đóng góp nào trong báo cáo.

### Hai lỗi đối nghịch

```mermaid
flowchart TD
    I["Nhận bản ghi từ source"] --> P["Parse / filter / transform / aggregate"]
    P --> C{"Thứ tự thực hiện?"}
    C -->|ACK trước rồi ghi| A["ACK offset thành công"]
    A --> F1["Crash trước sink commit"]
    F1 --> L["MẤT ĐÓNG GÓP: source đã đi qua"]
    C -->|Ghi trước rồi ACK| W["Sink commit thành công"]
    W --> F2["Crash trước ACK"]
    F2 --> R["Source phát lại"]
    R --> D{"Sink có chống trùng?"}
    D -->|Không| X["CỘNG TRÙNG đóng góp"]
    D -->|Có| OK["Một hiệu lực, ACK lại an toàn"]
```

Không phải **chọn thứ tự nào cũng tự giải quyết**. Khi nguồn và sink là hai hệ độc lập, khoảng hở giữa hai commit vẫn tồn tại. Phải bổ sung **giao thức** (transaction chung khi khả thi, hoặc idempotency + replay, hoặc coordinator/checkpoint được sink hỗ trợ).

## 3. Năm mốc khác nhau trong vòng đời đầu ra

| Mốc | Ý nghĩa chính xác | Có đủ để ACK nguồn chưa? |
|---|---|---|
| **Computed** | Worker tạo được giá trị `Stats(sum,count)` trong RAM | **Không**: crash sẽ mất kết quả |
| **Staged** | Kết quả/partial đã ghi vào khu vực tạm, chưa được chấp nhận cuối | Chỉ nếu đã có giao thức bền vững nhận quyền sở hữu việc chưa xong |
| **Sink committed** | Thay đổi hiệu lực ở sink đã commit theo hợp đồng lưu trữ | Có thể, nếu retry an toàn và ACK đúng ranh giới |
| **Published/visible** | Consumer đọc được phiên bản kết quả hoàn chỉnh | Phụ thuộc mô hình công bố; có thể khác thời điểm commit |
| **Source progress committed** | Offset/checkpoint/manifest xác nhận phạm vi đầu vào đã xử lý an toàn | Chỉ được vượt qua công việc đáp ứng điều kiện bảo đảm |

**Write response không luôn là durable commit.** Một API trả thành công có thể mới nhận request vào buffer; một file `flush()` không tự bảo đảm đã đồng bộ bền vững theo mọi filesystem; một lần gửi message không phải lúc nào cũng đồng nghĩa message đã được broker commit và consumer nhìn thấy. Phải hiểu điều kiện durability/visibility cụ thể của sink.

### Các vị trí “progress”

- **Source progress:** broker offset, file range/chunk manifest, source cursor hoặc database log position.
- **Processing progress:** task đã hoàn tất, keyed state, window timer, operator snapshot, partial aggregate ID.
- **Sink progress:** transaction ID, version/epoch đã commit, object manifest hoặc outbound message sequence.
- **Publication progress:** phiên bản báo cáo nào đã được chọn là `CURRENT` hoặc được consumer phép truy cập.

Chỉ ghi `lastProcessed=125` ở log không có nghĩa offset 125 đã được ghi vào sink bền vững.

## 4. Sơ đồ thời gian: vị trí crash tạo khác biệt

```mermaid
sequenceDiagram
    participant S as Source
    participant W as Worker
    participant K as Sink
    S->>W: Delivery e-101 / offset 125
    W->>W: Validate, transform, aggregate
    W->>K: Idempotent write e-101
    K-->>W: Commit e-101 thành công
    Note over W: Crash / mất mạng trước ACK
    S->>W: Redelivery e-101 / offset 125
    W->>K: Thử lại cùng eventId và payload
    K-->>W: Đã áp dụng; không cộng lần hai
    W-->>S: ACK / checkpoint tiến độ
```

Ở đây có hai lượt delivery, hai lượt gọi handler và có thể hai lần thử ghi, nhưng **một đóng góp** được chấp nhận tại sink. Điều này chỉ đúng nếu sink giữ dấu chống trùng và thay đổi nghiệp vụ cùng một ranh giới commit.

### Ma trận crash

| Crash xảy ra tại đâu? | Source progress | Sink effect | Việc cần làm khi khôi phục |
|---|---|---|---|
| Trước parse/validate | Chưa advance | Chưa có | Đọc lại và xử lý |
| Sau khi tính trong RAM, trước write | Chưa advance | Chưa có | Tính lại từ nguồn |
| Sau ghi staging, trước publish | Chưa/đã durable tùy giao thức | Chưa visible | Dùng manifest/staging để resume, không tự coi đã publish |
| Sau sink commit, trước ACK | Chưa advance | Đã có | Replay **cùng idempotency key**; bỏ effect trùng rồi ACK |
| ACK trước sink commit | Đã advance | Chưa có | **Nguy cơ mất vĩnh viễn** nếu không có durable handoff khác |
| Commit request trả timeout | Không chắc | Không chắc | Kiểm tra trạng thái hoặc retry idempotent, không tạo ID mới |
| Sau sink commit và ACK, trước consumer refresh | Đã advance | Đã có nhưng có thể chưa visible trong bản báo cáo đang đọc | Áp chính sách publication/version, không cộng lại |

Không thể kết luận “ghi thành công” chỉ vì worker log `INFO completed`. Cần bằng chứng **commit**, định danh nguồn và cơ chế phục hồi ở trường hợp response không chắc chắn.

## 5. Các bảo đảm kết quả phải chỉ rõ ranh giới

| Mô hình | Cách xử lý thường gặp | Điều phải chấp nhận hoặc bổ sung |
|---|---|---|
| **At-most-once** | Xác nhận trước hoặc không thử lại | Có thể mất dữ liệu khi crash trước effect |
| **At-least-once** | Chỉ ACK sau khi xử lý an toàn; có replay | Code/effect có thể lặp nếu sink không chống trùng |
| **Exactly-once effect trong sink X** | Replay được phép; chỉ một đóng góp logic được commit trong X | Cần định danh đúng, atomic dedup + effect hoặc upsert tuyệt đối |
| **Checkpoint-aligned exactly-once trong engine** | Phối hợp state, source position và sink commit theo protocol | Chỉ áp dụng với connector/sink nằm trong phạm vi giao thức hỗ trợ |
| **End-to-end qua nhiều hệ** | Có thể phải phối hợp outbox/inbox/idempotent API/transaction | Không tự suy từ bảo đảm của một engine rằng HTTP, email hoặc DB khác cũng exactly-once |

**“Exactly once” không có nghĩa Java method chỉ chạy đúng một lần.** Worker có thể thực thi lại do node failure, timeout hoặc speculation. Tính đúng yêu cầu mỗi sự kiện có hiệu lực được phản ánh đúng số lần trong **trạng thái nghiệp vụ** đã định.

### Danh tính đơn vị hiệu lực

Một payment event bất biến có thể dùng `eventId`. Một CDC change cần `(paymentId,revision)` hoặc `changeId`; một partial batch cần `(jobId,chunkId)` với `attemptId` tách riêng; một snapshot output cần `(reportVersion,groupKey)`.

Nếu retry tạo một idempotency key hoàn toàn mới, sink không còn biết đây là **cùng một đóng góp**. Nếu cùng key có payload khác, phải xác minh fingerprint/schema/version hoặc xử lý conflict, không âm thầm gộp vào bản cũ.

## 6. Bất biến cốt lõi: source coverage và effective contributions

Giả sử tập đầu vào hợp lệ của một snapshot là `E`, đã qua validation/dedup, chỉ các event `PAID` trong `E` được tính. Với mỗi event bất biến `e`:

\[
\forall e\in E_{\mathrm{PAID}},\qquad
\mathrm{effectiveContributions}(e)=1.
\]

Đối với phép `groupBy(customerId)`, `SUM/COUNT`:

\[
\sum_k\mathrm{groupCount}[k]
=|E_{\mathrm{PAID}}|,
\]

\[
\sum_k\mathrm{groupSum}[k]
=\sum_{e\in E_{\mathrm{PAID}}}\mathrm{amountUsd}(e).
\]

Ở nguồn, có thể cần phân loại từng stage:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected},
\]

\[
\mathrm{recordsAcceptedUnique}
=\mathrm{recordsPaid}+\mathrm{recordsOther}.
\]

Tùy hợp đồng còn có `recordsDuplicate`, `pendingEnrichment`, `lateEvents` và `corrections`. **Đừng cộng số attempt/retry vào số payment có hiệu lực.**

### Tiến độ chỉ được advance qua phần đầu vào an toàn

Nếu offset 100 và 102 đã commit effect nhưng offset 101 chưa xong, checkpoint **không** được tự nhảy tới 103 nếu source sẽ bắt đầu đọc từ 103 mà không có cơ chế bền vững khác sở hữu offset 101.

```text
Partition 7:
  100 → COMMITTED
  101 → PENDING
  102 → COMMITTED

Contiguous safe prefix = 100
Next offset safe to resume = 101
Không được checkpoint nextOffset=103.
```

Đây là vấn đề đặc biệt quan trọng với xử lý async/concurrent, khi các task **hoàn thành khác thứ tự nguồn**.

## 7. ACK, checkpoint và cursor không cùng một quy ước số

**ACK** có thể theo từng message, một dải offset, nhóm message hoặc consumer transaction. **Checkpoint** có thể ghi source position cùng operator state. **Cursor** có thể là token trang API hoặc offset byte của file.

Ví dụ Kafka thường lưu **offset của bản ghi kế tiếp cần đọc** cho một partition (đọc xong offset 125 thì vị trí tiếp theo là 126). Một số API khác lại ghi “last acknowledged offset=125”. Hãy ghi rõ `nextOffset` hay `lastAck`, tránh lỗi lệch một đơn vị.

| Loại nguồn | Cách định vị tiến độ | Ràng buộc khi công bố |
|---|---|---|
| File batch cố định | `fileVersion, byteRange/chunkId`, status chunk | Không đánh dấu chunk hoàn tất khi output chưa bền vững |
| Kafka-like topic | `topic,partition,nextOffset` | Không bỏ qua gap; xử lý retry/replay theo khóa nghiệp vụ |
| CDC log | `sourceLogPosition,transactionId,revision` | Phải bảo toàn thay đổi cùng transaction và state phiên bản |
| API có cursor | `snapshotId,nextCursor` | Cursor phải gắn với nguồn không đổi hoặc cơ chế snapshot |
| Streaming engine | Checkpoint ID và state của operator | Sink phải tích hợp hoặc có cơ chế idempotency ở ranh giới tương ứng |

Với batch, việc tăng `processedRows` trong RAM không đủ chứng minh job đã công bố đủ output. Với streaming, việc ghi `offset 126` vào log ứng dụng không đủ chứng minh offset đó đã được broker công nhận.

## 8. Một quy trình an toàn tối thiểu cho nguồn có replay

Với sink hỗ trợ idempotency, có thể dùng vòng đời:

1. Nhận event kèm source locator, idempotency key ổn định, schema/config/rule version.
2. Validate, transform và lấy reference snapshot phù hợp.
3. Thử **ghi đóng góp** vào sink thông qua unique key hoặc absolute versioned upsert.
4. Chờ **commit bền vững**; nếu kết quả commit không chắc chắn, truy vấn hoặc retry cùng key.
5. Sau khi biết event đã có hiệu lực hoặc duplicate effect an toàn, cập nhật tiến độ **contiguous** theo partition.
6. ACK/checkpoint tiến độ nguồn theo giao thức, không đẩy qua gap và không ACK khi hiệu lực chưa an toàn.
7. Khi replay, xác minh idempotency key/payload; không coi thao tác chạy lại là một payment mới.

```text
read(e) → process(e) → idempotentSinkCommit(e)
                               ↓
                      safe source progress
                               ↓
                       ACK / checkpoint
```

**Cảnh báo:** quy trình trên tạo một cách làm at-least-once có idempotent effect; nó **không** biến ACK và sink write ở hai hệ thành một transaction vật lý. Độ bền của marker, thời gian giữ khóa, khả năng replay và nguồn phải được nêu trong hợp đồng bảo đảm.

## 9. Java 17 hoàn chỉnh: crash sau sink effect, trước source ACK

Ví dụ sau cố ý mô phỏng hai ranh giới:

- **Sink:** một `InMemoryLedger` đồng bộ, nhớ các event đã áp dụng theo `eventId` và tổng `SUM/COUNT`.
- **Source progress:** một `Progress` giữ `lastAck`; chỉ cho xác nhận offset theo thứ tự **liền kề**.

Chương trình xử lý năm payment có offset 0–4. Ở offset 1, sink đã nhận effect nhưng worker **cố tình crash trước ACK**. Lần chạy tiếp theo bắt đầu từ `lastAck+1` nên offset 1 được xử lý lại. Ledger nhận ra `eventId` đã áp dụng và không cộng thêm.

**Giới hạn có chủ đích:** hai đối tượng nằm trong RAM và được giữ qua hai lượt chạy **của cùng JVM** để mô phỏng. Chúng **không bền vững qua restart thật**. Java monitor không thay được database transaction hoặc checkpoint bền vững.

Lưu thành `PublicationAndProgressExample.java` và chạy bằng Java 17:

```java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class PublicationAndProgressExample {
    record Payment(
        long offset,
        String eventId,
        String customerId,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    enum Outcome { APPLIED, DUPLICATE }

    static void validate(Payment p) {
        if (p == null
                || p.offset() < 0
                || p.eventId() == null || p.eventId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.amountUsd() == null
                || p.amountUsd().scale() != 2
                || p.amountUsd().signum() < 0) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    // Mô phỏng sink với marker và aggregate trong một monitor JVM.
    // Không có durability sau khi tiến trình bị khởi động lại thật.
    static final class InMemoryLedger {
        private final Map<String, Payment> applied = new HashMap<>();
        private final Map<String, Stats> totals = new HashMap<>();
        private long attempts;
        private long effective;
        private long duplicates;

        synchronized Outcome apply(Payment p) {
            validate(p);
            attempts = Math.addExact(attempts, 1);
            Payment previous = applied.get(p.eventId());
            if (previous != null) {
                if (!previous.equals(p)) {
                    throw new IllegalStateException("EVENT_ID_CONFLICT");
                }
                duplicates = Math.addExact(duplicates, 1);
                return Outcome.DUPLICATE;
            }

            Stats old = totals.getOrDefault(
                p.customerId(), new Stats(new BigDecimal("0.00"), 0));
            Stats updated = old.plus(new Stats(p.amountUsd(), 1));

            totals.put(p.customerId(), updated);
            applied.put(p.eventId(), p);
            effective = Math.addExact(effective, 1);
            return Outcome.APPLIED;
        }

        synchronized Map<String, Stats> snapshot() {
            return Map.copyOf(totals);
        }

        synchronized long attempts() { return attempts; }
        synchronized long effective() { return effective; }
        synchronized long duplicates() { return duplicates; }
    }

    // Ở ví dụ nguồn một partition, offset liên tiếp 0..N-1.
    static final class Progress {
        private long lastAck = -1;

        long nextOffset() {
            return lastAck + 1;
        }

        void acknowledge(long completedOffset) {
            if (completedOffset != nextOffset()) {
                throw new IllegalStateException("NON_CONTIGUOUS_ACK");
            }
            lastAck = completedOffset;
        }

        long lastAck() { return lastAck; }
    }

    static final class SimulatedCrash extends RuntimeException {
        SimulatedCrash(long offset) {
            super("CRASH_AFTER_SINK_BEFORE_ACK: offset=" + offset);
        }
    }

    static void consume(
            List<Payment> source,
            InMemoryLedger sink,
            Progress progress,
            long crashAfterSinkAtOffset
    ) {
        for (long i = progress.nextOffset(); i < source.size(); i++) {
            Payment p = source.get((int) i);
            if (p.offset() != i) {
                throw new IllegalStateException("SOURCE_GAP_OR_REORDER");
            }

            // Bước 1: áp dụng effect idempotent tại sink.
            sink.apply(p);

            // Mô phỏng crash SAU sink effect, TRƯỚC ACK.
            if (i == crashAfterSinkAtOffset) {
                throw new SimulatedCrash(i);
            }

            // Bước 2: tiến độ nguồn chỉ advance khi effect đã an toàn.
            progress.acknowledge(i);
        }
    }

    static Payment p(
            long offset, String eventId, String customerId,
            String amount
    ) {
        return new Payment(
            offset, eventId, customerId, new BigDecimal(amount)
        );
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            p(0, "e-001", "c-01", "100.00"),
            p(1, "e-002", "c-02", "40.00"),
            p(2, "e-003", "c-01", "15.00"),
            p(3, "e-004", "c-02", "10.00"),
            p(4, "e-005", "c-03", "5.00")
        );

        // Oracle độc lập với source ACK và ledger.
        Map<String, Stats> reference = source.stream()
            .peek(PublicationAndProgressExample::validate)
            .collect(Collectors.toMap(
                Payment::customerId,
                event -> new Stats(event.amountUsd(), 1),
                Stats::plus
            ));

        InMemoryLedger sink = new InMemoryLedger();
        Progress progress = new Progress();

        try {
            consume(source, sink, progress, 1);
            throw new AssertionError("EXPECTED_CRASH_NOT_TRIGGERED");
        } catch (SimulatedCrash expected) {
            System.out.println(
                "First run crashed after sink at offset=1");
        }
        System.out.println(
            "After first run: lastAck=" + progress.lastAck()
            + " sinkApplied=" + sink.effective());

        // "Restart" mô phỏng: giữ nguyên sink/progress đã có trong RAM.
        // Không tiêm lỗi lần thứ hai. Offset 1 sẽ được đọc lại.
        consume(source, sink, progress, -1);

        if (progress.lastAck() != 4
                || progress.nextOffset() != 5
                || sink.attempts() != 6
                || sink.effective() != 5
                || sink.duplicates() != 1
                || !sink.snapshot().equals(reference)
                || !new Stats(new BigDecimal("115.00"), 2)
                    .equals(reference.get("c-01"))
                || !new Stats(new BigDecimal("50.00"), 2)
                    .equals(reference.get("c-02"))
                || !new Stats(new BigDecimal("5.00"), 1)
                    .equals(reference.get("c-03"))) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }

        System.out.println(
            "After replay: lastAck=" + progress.lastAck()
            + " attempts=" + sink.attempts()
            + " effects=" + sink.effective()
            + " duplicates=" + sink.duplicates());

        new TreeMap<>(sink.snapshot()).forEach((customer, stats) ->
            System.out.println(
                customer + " sum=" + stats.sum().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Reconciled=true");
    }
}
```

Đầu ra nghiệp vụ dự kiến:

```text
First run crashed after sink at offset=1
After first run: lastAck=0 sinkApplied=2
After replay: lastAck=4 attempts=6 effects=5 duplicates=1
c-01 sum=115.00 count=2
c-02 sum=50.00 count=2
c-03 sum=5.00 count=1
Reconciled=true
```

## 10. Phân tích mã Java: điều gì được bảo đảm?

1. Lượt đầu xử lý offset 0, commit effect rồi ACK; offset 1 cũng áp dụng effect nhưng bị crash trước ACK. Vì vậy `lastAck=0` trong khi sink có **hai event đã áp dụng**.
2. Lượt thứ hai đọc lại từ `lastAck+1=1`; `e-002` được phân loại `DUPLICATE` nhưng vẫn có thể hoàn tất an toàn và ACK offset 1. Các offset 2–4 được áp dụng lần đầu.
3. Tổng **6 lần handler gọi `sink.apply`**: 5 event duy nhất và một bản phát lại. Doanh thu chỉ có **5 đóng góp**, khớp oracle tạo từ `source.stream()`.
4. `Progress.acknowledge` chỉ nhận offset liền kề nên không cho coordinator nhảy qua một record chưa hoàn tất.
5. `InMemoryLedger.apply` bảo vệ map ID và aggregate bằng cùng monitor. Trong một JVM, cách này mô phỏng effect không trùng khi replay; **nó không phải transaction bền vững**.
6. `Payment` là record bất biến; cùng `eventId` nhưng customer, amount hoặc offset khác khiến `EVENT_ID_CONFLICT`. Trong thực tế cùng eventId có thể xuất hiện tại **offset khác** khi republish; idempotency key và payload fingerprint nên phân biệt **source locator** với **danh tính nghiệp vụ** thay vì so nguyên cả object chứa offset như demo một partition.
7. Bộ dữ liệu đã validate, không có `PENDING` hoặc correction. Với CDC hay filter, checkpoint phải bao gồm cả quyết định bỏ qua hợp lệ/quarantine đã commit, không chỉ event tạo doanh thu.
8. Bản demo không chạy nhiều thread và không có persist; mọi phát biểu về exactly-once end-to-end sau crash thật cần sink, checkpoint và nguồn hỗ trợ tương ứng.

### Vì sao bài toán không giải bằng một boolean `processed`?

Một map `processed[eventId]=true` tách biệt khỏi lệnh tăng tổng sẽ tạo hai lỗi:

- Lưu `processed` trước khi tăng tổng → crash làm mất đóng góp.
- Tăng tổng trước khi lưu `processed` → crash làm cộng trùng.

Chỉ khi marker và thay đổi nghiệp vụ được commit nguyên tử trong cùng phạm vi bền vững, hoặc khi output là **absolute upsert theo version** và kiểm soát bản cũ, mới có cơ sở đảm bảo replay không làm sai kết quả.

## 11. Nếu sink và tiến độ cùng một database: gộp trong một transaction

Khi một consumer ghi kết quả **và** lưu source progress trong cùng database hỗ trợ ACID, có thể đặt cả hai vào **một transaction**. Ví dụ PostgreSQL, ba bảng ở mức ý tưởng:

```sql
CREATE TABLE processed_events (
    consumer_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (consumer_id, event_id)
);

CREATE TABLE customer_totals (
    consumer_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount_usd NUMERIC(24,2) NOT NULL DEFAULT 0,
    payment_count BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (consumer_id, customer_id)
);

CREATE TABLE source_progress (
    consumer_id TEXT NOT NULL,
    source_partition TEXT NOT NULL,
    next_offset BIGINT NOT NULL,
    PRIMARY KEY (consumer_id, source_partition)
);
```

Giả định `source_progress` đã khởi tạo với offset đầu của từng partition, consumer được phép xử lý theo một owner phù hợp (hoặc có fencing) và các sự kiện đã validate.

### Giao thức transaction tuần tự theo partition

```text
BEGIN
  SELECT next_offset FROM source_progress
    WHERE consumer_id=:id AND source_partition=:p
    FOR UPDATE

  Nếu inputOffset < next_offset:
     → đã nằm trong dải tiến độ commit, kiểm tra trạng thái nếu cần
     → COMMIT, ACK lại an toàn; không cộng tiền

  Nếu inputOffset > next_offset:
     → gap: ROLLBACK, chờ offset trước hoàn tất

  Nếu inputOffset == next_offset:
     → INSERT processed_events(eventId,fingerprint)
       với UNIQUE constraint; nếu trùng thì so fingerprint
     → CHỈ KHI lần đầu chấp nhận eventId:
          upsert customer_totals cộng (amount,1)
     → UPDATE source_progress SET next_offset=inputOffset+1
     → COMMIT nguyên tử cả marker, aggregate và tiến độ

Sau COMMIT:
  ACK source theo contract của broker/cursor
```

Đây là **pseudocode giao thức**, không phải SQL procedure tự chạy. Phần `SELECT ... FOR UPDATE` bảo vệ row tiến độ; ràng buộc unique bảo vệ eventId. Ứng dụng phải thực thi cả claim, update aggregate và update progress **trong cùng transaction** rồi xử lý conflict/deadlock/serialization failure.

### Cách upsert effect khi claim mới

```sql
-- Chạy trong transaction và CHỈ khi INSERT marker
-- mới được chấp nhận. Không dùng cho duplicate eventId.
INSERT INTO customer_totals (
    consumer_id, customer_id, amount_usd, payment_count
)
VALUES (
    :consumer_id, :customer_id, :amount_usd, 1
)
ON CONFLICT (consumer_id, customer_id)
DO UPDATE SET
    amount_usd =
        customer_totals.amount_usd + EXCLUDED.amount_usd,
    payment_count =
        customer_totals.payment_count + EXCLUDED.payment_count;
```

**Nếu DB commit xong nhưng ACK broker thất bại**, broker có thể phát lại offset cũ. DB `next_offset` đã vượt offset ấy, và effect/marker nằm trong cùng transaction, nên consumer có thể xác nhận lại mà không tăng tổng. Không bị kẹt vì tưởng mọi replay phải đáp ứng điều kiện `inputOffset==next_offset`.

**Cần phân biệt hai lớp ACK:** progress trong DB là nguồn sự thật cho công đoạn này; ACK tại broker vẫn có thể bị lặp hoặc trì hoãn. Nếu chỉ dùng broker ACK nhưng progress DB không cùng ranh giới, lại phải dựa vào idempotency và chính sách replay.

### Những giới hạn của giao thức một DB

- Chỉ bảo đảm effect **trong DB này** và theo consumerId/eventId scope đã định; không bảo đảm một HTTP API thứ hai hay email cũng atomic.
- Phải đặt timezone/currency/rule version/reference snapshot ở report contract; **đúng transaction không tự biến dữ liệu sai thành đúng**.
- Nếu xử lý nhiều partition cùng lúc, source progress phải theo **từng partition**; không lưu một `globalOffset` rồi xem như mọi partition đã xong.
- Nếu một payment có revision `UPSERT/DELETE`, phép cộng `(+amount,1)` không tự đúng; cần versioned state, retract/add và atomic update.
- Cần vận hành: retention marker, transaction isolation, lock contention của hot key, overflow và câu trả lời khi commit outcome không chắc chắn.

## 12. Khi nguồn và sink khác hệ: chọn giao thức theo năng lực thật

Không phải mọi ứng dụng có thể đưa source ACK và sink commit vào cùng ACID transaction. Các lựa chọn:

| Chiến lược | Cách phối hợp | Bảo đảm và giới hạn |
|---|---|---|
| **Sink idempotent + ACK sau commit** | Replay an toàn cùng key | Hữu dụng cho at-least-once; marker cần bền vững/giữ đủ lâu |
| **Absolute/versioned upsert** | Ghi giá trị đầy đủ theo `(reportVersion,key)` | Retry cùng version không cộng trùng; cần ngăn bản cũ overwrite bản mới |
| **Transaction chứa effect + progress trong một DB** | Cùng transaction ACID | Bảo đảm trong DB; broker ACK có thể retry |
| **Checkpoint-aware transactional sink** | Prepare/commit theo checkpoint/epoch | Cần engine + connector + sink hỗ trợ protocol, fencing và recovery |
| **Staging + atomic manifest** | Ghi nhiều file/partial, sau đó công bố một phiên bản hoàn chỉnh | Phù hợp báo cáo batch/object storage; atomic visibility cần điểm tham chiếu ổn định |
| **Transactional outbox/inbox** | Ghi ý định phát cùng business state, downstream dedup | Có thể publish trùng vật lý; effect được chống trùng ở consumer |
| **Best-effort dual write** | Ghi hai hệ độc lập không có điều phối | Không đủ để khẳng định không mất hoặc cộng trùng sau crash |

### Không suy từ nhãn connector sang toàn bộ pipeline

Một engine có checkpoint chính xác vẫn có thể gọi một API HTTP tạo side effect không idempotent trong `map()`. Engine có thể replay operator sau failure và gọi API lần thứ hai. Bảo đảm của engine về state/sink được hỗ trợ **không tự mở rộng** sang side effect ngoài giao thức.

Quyết định kiến trúc phải trả lời: **ai biết source progress, ai sở hữu transaction, ai giữ idempotency key, ai quyết định output đã được publish, và điều gì xảy ra khi bất kỳ ACK nào bị mất?**

## 13. Ghi kết quả và công bố kết quả là hai bước khác nhau

Một job có thể **ghi xong** mọi file vào staging nhưng chưa cho downstream đọc. Một database transaction có thể commit thành công từng nhóm, trong khi báo cáo toàn kỳ chỉ nên xuất hiện khi **tất cả nhóm đã hoàn chỉnh**.

### Ví dụ nguy cơ “báo cáo nửa mới nửa cũ”

Giả sử phiên bản báo cáo hiện tại `v1` có hai nhóm:

```text
v1:
  c-01 = (sum=100, count=1)
  c-02 = (sum= 50, count=1)
```

Một job tính lại thành `v2`:

```text
v2:
  c-01 = (sum=120, count=1)
  c-02 = (sum= 60, count=1)
```

Nếu ghi đè trực tiếp `c-01` rồi crash trước khi ghi `c-02`, người đọc có thể nhìn thấy `(120,50)` — một kết quả **không thuộc v1 hay v2**.

Thiết kế an toàn hơn:

```text
1. Ghi bản v2 ở namespace / staging riêng.
2. Đối soát đủ group, input range, checksum và rule version.
3. Commit một manifest có nội dung xác định của v2.
4. Chuyển con trỏ CURRENT từ v1 sang v2 bằng thao tác nguyên tử.
5. Reader dùng một manifest version cố định trong suốt một lần đọc.
```

**Atomic visibility** chỉ có khi công nghệ lưu trữ và giao thức đổi `CURRENT` hỗ trợ thao tác nguyên tử/compare-and-swap như đã thiết kế. Không mặc định một chuỗi thao tác ghi file, copy folder hoặc rename qua hệ lưu trữ khác nhau là atomic.

### Những trạng thái công bố cần phân biệt

| Trạng thái | Ý nghĩa | Có được báo “đã sẵn sàng”? |
|---|---|---|
| `CREATED` | Job mới, chưa có output | Không |
| `RUNNING` | Worker đang xử lý, một số partial có thể hiện diện | Không |
| `STAGED` | Output đã ghi vào không gian chưa công bố | Không |
| `VALIDATED` | Đã kiểm tra completeness, checksum, business rules | Chưa, nếu chưa công bố |
| `PUBLISHED` | Con trỏ/transaction đã khiến một version hoàn chỉnh visible | Có trong phạm vi version này |
| `SUPERSEDED` | Version khác đã thay thế vị trí current | Có thể vẫn dùng để audit/rollback |
| `FAILED/ABORTED` | Không đủ điều kiện xuất bản | Không |

Không nên ghi `jobStatus=SUCCESS` ngay sau khi tất cả worker trả `Future.get()`; sink có thể còn flush, commit, publish hoặc verify pending.

## 14. Batch: staging, manifest và đổi con trỏ phiên bản

Với một job batch từ file nguồn đã chốt snapshot, có thể chia thành `C1…Cn` rồi tạo partial theo worker:

```mermaid
flowchart LR
    S[(Immutable input snapshot)] --> Q["Chunk manifest"]
    Q --> A["Task / attempt A"]
    Q --> B["Task / attempt B"]
    A --> T[(Staging partials)]
    B --> T
    T --> V["Chọn winner/chunk + đối soát"]
    V --> M["Write immutable report manifest"]
    M --> P{"Atomic publish CURRENT"}
    P --> O[(Reader: complete report version)]
```

### Định danh partial để khôi phục chính xác

Một partial có thể được đặt tên:

```text
reportVersion / jobId / inputSnapshotId /
  chunkId / attemptId / outputPartId
```

Trong metadata kèm theo:

```text
chunkRange, schemaVersion, ruleVersion, configDigest
recordsRead, recordsAccepted, recordsRejected
recordsPaid, recordsFiltered, sumByGroup, countByGroup
fileChecksum, fileBytes, createdAt
```

**Không lấy tên file của attempt làm bằng chứng một đóng góp duy nhất.** Attempt A có thể ghi file thành công nhưng crash trước khi báo coordinator; attempt B tính lại cùng chunk và cũng tạo file. Chỉ **một** attempt hợp lệ được đưa vào manifest cho cùng chunk.

### Manifest phiên bản mẫu

```json
{
  "reportVersion": "payments-2026-11-29-v2",
  "sourceSnapshotId": "payments-snapshot-20261129",
  "ruleVersion": "revenue-rules/3.2.0",
  "configDigest": "sha256:example-config-digest",
  "expectedChunks": 3,
  "acceptedChunks": 3,
  "inputRecords": 100000,
  "validRecords": 99800,
  "rejectedRecords": 200,
  "paidRecords": 98000,
  "groupCountTotal": 98000,
  "status": "VALIDATED",
  "parts": [
    {
      "chunkId": "C-001",
      "attemptId": "attempt-2",
      "objectVersion": "part-001-gen-5",
      "checksum": "sha256:example-part-001"
    },
    {
      "chunkId": "C-002",
      "attemptId": "attempt-1",
      "objectVersion": "part-002-gen-8",
      "checksum": "sha256:example-part-002"
    },
    {
      "chunkId": "C-003",
      "attemptId": "attempt-3",
      "objectVersion": "part-003-gen-2",
      "checksum": "sha256:example-part-003"
    }
  ]
}
```

Các checksum và version trong ví dụ là **giá trị minh họa**, không phải digest thực. Trong production tính SHA-256 thật trên byte chuẩn hóa, lưu nguồn tham chiếu bất biến và xác minh file đã bền vững trước khi publish.

### Tại sao cần version của input và rule?

Nếu một worker chạy rule `3.1`, worker khác chạy `3.2`, dù đủ ba chunk, báo cáo có thể không có một ngữ nghĩa chung. Manifest nên khẳng định các partial có **cùng source snapshot, schema, config, reference snapshot và rule version** cần thiết. Nếu quy tắc cho phép mixed version theo phân vùng, phải có hợp đồng chuyển đổi riêng và ghi rõ ranh giới.

### Quy tắc cho reader

Reader đọc `CURRENT` **một lần**, lấy `reportVersion` và manifest cụ thể, rồi chỉ đọc các object được manifest tham chiếu. Nếu `CURRENT` thay đổi giữa chừng, reader vẫn dùng version ban đầu để không trộn nhóm từ hai lần publish.

Không để reader quét trực tiếp toàn bộ thư mục `staging/` rồi tự suy file mới nhất từ timestamp: có thể gặp attempt thua, file chưa hoàn tất hoặc object từ một job đã fail.

## 15. Retry và speculative execution trong batch: một chunk, một hiệu lực

Xem một chunk `C-07` chứa 1.000 payment hợp lệ. Do node chậm, coordinator chạy thêm speculative attempt:

```text
C-07 / attempt-A → partial sum=20000, count=1000
C-07 / attempt-B → partial sum=20000, count=1000

Attempts executed = 2
Logical chunk accepted = 1
Effect in final report = (20000,1000), không phải (40000,2000)
```

Một giao thức:

1. Mỗi attempt ghi file **riêng**, không cùng sửa trực tiếp tổng công bố.
2. Checksum/record coverage của attempt được kiểm tra.
3. Coordinator chọn **một winner/chunk** theo điều kiện nhất quán, có cơ chế chống hai coordinator khác nhau cùng chọn hai winner.
4. Chỉ partial được manifest chọn mới được merge.
5. Khi tất cả chunk đủ, chạy reconciliation rồi publish một report version.
6. Xóa staging orphan theo retention sau khi đã chắc không còn reader/job cần các object ấy.

### Khi hai attempt cho kết quả khác nhau

Nếu cùng `chunkId`, `inputSnapshotId`, `ruleVersion` mà attempt A trả `sum=20000` còn B trả `sum=21000`, **đừng vội chọn attempt nhanh hơn**. Đây có thể là lỗi bất định, đọc sai snapshot, dữ liệu reference thay đổi hoặc bug aggregation. Hãy fail validation hoặc đối soát và điều tra.

**Không phải cứ có idempotency là được phép công bố sai.** Idempotency ngăn nhân đôi cùng effect; nó không bảo đảm tính đúng của một phép tính lỗi.

## 16. Streaming checkpoint: phối hợp offset, operator state và sink

Trong streaming liên tục, không có điểm “đã xử lý hết source”. Engine thường checkpoint một **cut nhất quán** của:

- Vị trí source theo từng partition.
- State của operator, ví dụ `groupBy`, dedup, join cache và window state.
- Timer, event-time watermark và thông tin replay cần thiết.
- Trạng thái sink: transaction chưa commit, committed checkpoint ID hoặc output được bảo vệ bằng idempotency.

```mermaid
sequenceDiagram
    participant S as Source
    participant E as Processing engine
    participant K as Checkpoint-aware sink
    participant C as Checkpoint coordinator
    S->>E: Events đến trước barrier N
    C->>E: Begin checkpoint N
    E->>E: Snapshot state + source positions
    E->>K: Prepare output for checkpoint N
    K-->>C: Prepared N
    E-->>C: Snapshot persisted N
    C->>K: Commit N theo giao thức được hỗ trợ
    K-->>C: Commit confirmed N
    Note over S,K: Khôi phục phải xử lý trường hợp commit response bị mất
```

Đây là **mô hình khái niệm**, không áp một trình tự API cố định cho mọi engine. Một số hệ snapshot offset trước lúc sink final commit vì sink đã được **prepare/transactionally coordinated**. Điều đó khác hẳn việc ACK độc lập trước khi gửi kết quả.

### Giao thức hai giai đoạn và ranh giới khả năng

Với transactional sink hỗ trợ checkpoint:

1. Các record thuộc checkpoint được gửi vào **transaction/epoch chưa visible** hoặc vùng staging theo giao thức.
2. Sink **prepare** và xác nhận đã sẵn sàng commit, đồng thời checkpoint của processing state/source positions được lưu bền vững.
3. Coordinator quyết định commit sau khi checkpoint hợp lệ và có thể **khôi phục quyết định** nếu coordinator chết.
4. Sink commit đúng transaction/epoch; transaction cũ hoặc attempt thua bị abort/fenced.
5. Consumer chỉ nhìn thấy record đã commit theo isolation mà sink hỗ trợ.

**Không tự viết một “2PC” bằng hai boolean trong RAM.** Production cần transaction ID bền vững, fencing, timeout, recovery journal và sink hỗ trợ. Một số connector chỉ cung cấp at-least-once; với chúng phải dùng dedup/upsert ở sink hoặc chấp nhận giới hạn.

### Checkpoint thất bại

Nếu checkpoint N fail, engine có thể khôi phục từ checkpoint N−1 và xử lý lại event. Các output N đã **prepare nhưng chưa commit** phải bị hủy/không visible hoặc được xử lý theo giao thức phục hồi. Nếu output N đã ghi thẳng vào external API không idempotent, replay có thể gây side effect lần hai.

## 17. Xử lý song song: offset hoàn tất sai thứ tự

Đọc từ partition P theo thứ tự offset 40, 41, 42; executor chạy ba tác vụ enrichment bất đồng bộ:

```text
offset 40: sink COMMITTED
offset 41: HTTP lookup vẫn PENDING
offset 42: sink COMMITTED
```

Nếu coordinator lấy `max(completedOffset)+1 = 43` làm checkpoint, sau crash nguồn bắt đầu từ 43, **offset 41 bị bỏ qua**. Cần theo dõi **dải hoàn tất liên tục**:

```text
nextExpected = 40

complete(40) → tiến tới 41
complete(42) → ghi đã xong 42, nextExpected vẫn 41
complete(41) → tiến tới 42 rồi 43 (vì 42 đã an toàn)

Checkpoint nextOffset:
  sau 40 → 41
  sau 42 → 41
  sau 41 → 43
```

### Một cấu trúc điều phối có giới hạn

```java
// Phác thảo thuật toán; không phải class đầy đủ.
long nextExpected = 40L;
Set<Long> safeCompleted = new HashSet<>();

// Khi sink COMMIT thành công cho offset k:
safeCompleted.add(k);
while (safeCompleted.remove(nextExpected)) {
    nextExpected++;
}
// Chỉ checkpoint nextExpected sau khi cơ chế bền vững thích hợp
// ghi nhận dải đã hoàn tất và/hoặc protocol điều phối xác nhận.
```

Trong mã thực cần `import java.util.Set`, `java.util.HashSet` hoặc cấu trúc tương đương. `safeCompleted` ở RAM **không phải durable state**, nên sau crash có thể cần replay các offset đã hoàn tất nhưng chưa được checkpoint; sink phải hỗ trợ idempotency.

### Giữ giới hạn bộ nhớ của completion buffer

Nếu offset 41 treo 10 phút trong khi 10.000 offset sau hoàn tất, `safeCompleted` và dữ liệu reorder có thể tăng lớn. Cần:

- Max in-flight tasks/bytes theo partition.
- Per-task timeout và retry budget có phân loại lỗi.
- Backpressure tới source khi thiếu contiguous progress.
- Policy xử lý poison event, quarantine bền vững và ACK phù hợp hợp đồng.
- Ghi đúng offset nguồn, không dùng thứ tự callback hoặc `Future` completion làm thứ tự nghiệp vụ.

### Nhiều partition

Mỗi partition có tiến độ riêng: `P0: nextOffset=50` không chứng minh `P1` đã xử lý tới 50. Checkpoint của một hệ nhiều partition là **tập vị trí/state nhất quán**, không lấy một số nguyên lớn nhất toàn cụm.

## 18. CDC: checkpoint đúng vị trí chưa đủ nếu update trạng thái sai

Một nguồn CDC ghi thay đổi của `paymentId=p-01`:

| Revision | Loại | customerId | amountUsd | Đóng góp nếu là trạng thái hiện hành |
|---:|---|---|---:|---|
| 1 | UPSERT | c-01 | 100.00 | c-01 = (100,1) |
| 2 | UPSERT | c-01 | 120.00 | c-01 = (120,1) |
| 3 | UPSERT | c-02 | 120.00 | c-02 = (120,1), c-01 = (0,0) |
| 4 | DELETE | — | — | Không còn đóng góp |

Để xử lý revision 2, không chỉ `SUM +=120`: phải **rút đóng góp 100 cũ và cộng 120 mới**, đồng thời lưu `latestRevision=2`. Khi revision 3 đổi nhóm, phải chuyển cả số tiền/count từ c-01 sang c-02. Khi DELETE, phải rút đóng góp đang có.

### Cần commit nguyên tử những gì?

Khi dùng một state store/sink đủ khả năng transaction, lý tưởng trong một ranh giới commit:

```text
read current(paymentId,revision,groupKey,amount)
validate incoming revision/sequence
retract old contribution (nếu có)
add new contribution (nếu còn hiệu lực)
update payment state + latest revision
mark change/event id as applied
advance safe source progress (nếu cùng phạm vi transaction)
COMMIT
```

Nếu một phần thao tác commit nhưng phần còn lại không, tổng theo nhóm có thể sai. Nếu source và sink không cùng transaction, cần checkpoint/state restoration và idempotent changelog phù hợp.

### Lỗi thứ tự revision

Nếu revision 3 đến trước revision 2, không được để callback revision 2 **ghi đè trạng thái mới**. Giữ ordering per key hoặc dùng version check, xử lý gap và resnapshot theo hợp đồng CDC. Source offset đã đi qua revision chưa áp dụng an toàn có thể dẫn đến mất update nếu không có durable handoff.

**Đếm số message đã xử lý không thay thế trạng thái business cuối.** Bốn revision có thể đã được ACK, nhưng payment cuối cùng đã bị DELETE nên số payment còn hiệu lực là 0.

## 19. Event time, watermark và công bố cửa sổ

Trong streaming, output theo thời gian thường dựa trên `eventTime`, không phải thời điểm worker xử lý xong hoặc sink commit.

Ví dụ payment có `eventTime=10:04`, thuộc cửa sổ tumbling 5 phút `[10:00,10:05)`. API enrich trả lời lúc 10:08; sink publish bản tổng ban đầu lúc 10:09.

**Câu hỏi phải chốt:**

1. Có được đợi tất cả enrichment in-flight trước khi chốt window không?
2. Watermark và allowed lateness cho phép event 10:04 cập nhật cửa sổ đến khi nào?
3. Output là **append-only final result**, **upsert theo window key/version** hay **changelog/retraction**?
4. Khi event được replay sau publish, sink nhận biết **eventId đã góp vào window** chưa?
5. Khi state window dọn theo TTL, nguồn còn có thể phát lại event đó không?

### Watermark không phải source ACK và cũng không phải sink commit

- **Watermark:** tín hiệu tiến độ event time theo ngữ nghĩa engine.
- **Source offset/checkpoint:** vị trí và state phục vụ khôi phục.
- **Sink commit:** trạng thái output thực sự có hiệu lực.
- **Publication version:** bản kết quả mà consumer có thể nhìn thấy.

Đẩy watermark không có nghĩa mọi output tương ứng đã bền vững ở sink. Sink commit không có nghĩa record đã đủ điều kiện chốt window theo allowed lateness. Phải phối hợp rõ các tiến độ này.

### Cửa sổ phát nhiều phiên bản

Ví dụ:

```text
(customerId=c-01, windowStart=10:00, windowEnd=10:05)

version=1 → absolute sum=100.00, count=1
version=2 → absolute sum=120.00, count=2  [late addition]
```

Nếu consumer nhận version 2 rồi đến version 1, không được ghi đè bằng kết quả cũ. Có thể dùng upsert conditional theo version hoặc changelog có ordering; không cộng cả hai snapshot như hai delta độc lập.

Khi allowed lateness hết và policy không cho cập nhật, event muộn cần side output/quarantine/backfill có dấu vết; không tự chuyển sang cửa sổ 10:05–10:10 chỉ vì xử lý xong lúc 10:08.

## 20. Rescale, failover và fencing của quyền ghi

Trong cụm phân tán, một partition có thể chuyển owner từ worker A sang worker B. A bị mất kết nối với coordinator nhưng **chưa thực sự chết**; A có thể tiếp tục ghi sink muộn.

```text
partition P7:
  owner A, routingEpoch=17
  failover → owner B, routingEpoch=18

Sink chấp nhận ghi hợp lệ của epoch=18;
sink từ chối attempt cũ epoch=17 sau chuyển giao.
```

**Fencing token/epoch** ngăn owner cũ tiếp tục công bố sau khi quyền sở hữu được chuyển. Điều này khác với:

- **Idempotency key:** bảo vệ cùng event/partial không áp dụng hai lần.
- **Revision ordering:** bảo vệ bản cũ không ghi đè bản mới.
- **Transaction:** bảo vệ nhóm thay đổi đồng nhất cùng ranh giới commit.

Một pipeline stateful có thể cần **cả bốn**.

### Version của checkpoint và partial

Một khóa kết quả có thể mang:

```text
(jobId, reportVersion, stageId, partitionId,
 checkpointId, taskId, attemptId, routingEpoch)
```

Chỉ các attempt được coordinator công nhận cho checkpoint/reportVersion cụ thể mới được publish. Nếu sink bỏ qua epoch và cho bất kỳ worker nào ghi `UPDATE total = total + delta`, một attempt muộn có thể nhân đôi kết quả sau failover.

### Checkpoint cũ và backfill

Khôi phục một job từ checkpoint cũ không tự cho phép ghi đè báo cáo `v2` đã công bố. Cần **publication epoch/version** hoặc quyền ghi mới. Nếu backfill tính lại cùng ngày, nên xuất `reportVersion=v3` có manifest và so sánh, sau đó đổi `CURRENT`, thay vì cộng lại delta vào v2.

## 21. Ghi ra hai sink: outbox, inbox và giới hạn của dual write

Một job có thể vừa lưu doanh thu vào database vừa phát event `RevenueUpdated` lên broker. Hai thao tác thường không nằm trong cùng một transaction:

```text
DB commit thành công → crash → broker chưa nhận event
broker publish thành công → crash → DB chưa commit
```

### Transactional outbox

Một cách giảm rủi ro:

```mermaid
flowchart TD
    I[(Input event)] --> T["Transaction database A"]
    T --> B["Update business state"]
    T --> O["Insert outbox record"]
    B --> C["COMMIT atomically"]
    O --> C
    C --> PUB["Outbox publisher / CDC"]
    PUB --> K[(Broker)]
    K --> IN["Consumer có inbox/idempotent effect"]
    IN --> DB[(Database B)]
```

- Business effect và ý định phát event **cùng commit** trong DB A.
- Publisher đọc outbox và retry cho tới khi broker nhận; do ACK bị mất, một event có thể được publish **nhiều lần**.
- Consumer B dùng inbox hoặc idempotency key để chỉ áp dụng một effect trong DB B.
- Source progress của job A chỉ được ACK khi business state và outbox đã commit theo policy.

Outbox giúp tránh mất **ý định phát**, nhưng không chứng minh **physical delivery exactly once**. Mỗi sink có ranh giới commit riêng; khi cần kết quả đa sink nhất quán tức thời, phải đánh giá transaction/distributed commit thực sự được hỗ trợ hoặc chấp nhận eventual consistency có reconciliation.

### Side effect không nằm trong giao thức

HTTP tạo giao dịch, gửi email hoặc lệnh giao hàng có thể được gọi lại sau crash. Nếu receiver không hỗ trợ idempotency, việc đảm bảo một lần effect có thể **không khả thi** theo yêu cầu. Cần nêu giới hạn, áp provider idempotency key khi có, truy vấn trạng thái thực tế và thiết kế bù/đối soát.

## 22. Timeout, retry và backpressure quanh điểm commit

Khi sink chậm hoặc trả timeout, một coordinator có thể giữ nhiều request in-flight. Phải phân biệt:

| Tình huống | Có thể suy ra điều gì? | Hành động |
|---|---|---|
| Sink trả lỗi validation không retryable | Effect chưa được chấp nhận theo contract | Quarantine/fail; không tự ACK như success |
| Timeout trước khi gửi request | Có thể chưa có effect | Retry trong deadline nếu an toàn |
| Timeout sau khi gửi request | **Không rõ** effect đã commit chưa | Retry cùng key, query status hoặc transaction recovery |
| `429`/`503` | Dependency đang giới hạn/suy yếu | Backoff + jitter + retry budget, rate limit |
| Checkpoint commit lỗi | Chưa có bằng chứng tiến độ an toàn | Dừng/khôi phục theo protocol, không nhảy offset |
| Source ACK thất bại sau sink commit | Effect có thể đã an toàn | Chấp nhận replay; sink phải idempotent |
| Outbox publish response mất | Broker có thể đã nhận | Retry cùng event ID và downstream dedup |

### Không giữ queue vô hạn chỉ vì output chưa commit

Giả sử nguồn tạo 5.000 event/giây nhưng sink chỉ commit 3.000 event/giây. Nếu không có backpressure, backlog tăng khoảng:

\[
5000-3000=2000\ \text{event/giây}.
\]

Sau 30 giây có thể tích thêm khoảng 60.000 event chờ. Cần giới hạn `maxInFlight`, queue bytes, số transaction đang mở, rate, timeout và bộ nhớ của partial/reorder buffer; giảm tốc đọc nguồn hoặc chuyển quyền sở hữu sang durable queue.

**Không ACK sớm để “giải phóng backlog”** khi công việc chỉ đang nằm ở queue RAM. Nếu tiến trình chết, dữ liệu có thể biến mất mà source đã không còn phát lại.

### Retry cũng cần idempotency và budget

Nếu sink write thành công nhưng response timeout, mỗi retry mang **cùng business ID/payload/version**, không tạo một event ID mới. Retry phải có deadline và rate limit, không xây retry storm làm sink chậm hơn. Với chunk retry, attempt có ID riêng nhưng logical chunk ID và input snapshot không được thay đổi tùy tiện.

## 23. Metric và audit trail: nhìn thấy cả hiệu lực lẫn tiến độ

| Metric | Ý nghĩa |
|---|---|
| `sourceReadRecords` | Số bản ghi đã nhận/đọc |
| `sourceLastAck / nextOffset` | Tiến độ xác nhận theo partition |
| `sourceLag` | Độ trễ nguồn chưa xử lý |
| `handlerAttempts` | Số lần logic thực thi, kể cả replay |
| `sinkWriteAttempts` | Số lần gửi request ghi |
| `sinkCommittedEffects` | Số đóng góp nghiệp vụ mới được commit |
| `sinkDuplicateEffectsSkipped` | Lượt replay không làm thay đổi trạng thái |
| `sinkCommitUncertain` | Request chưa biết kết quả commit |
| `safeCompletedPendingGap` | Số offset đã xong nhưng còn chờ gap trước |
| `checkpointSuccess/Failure` | Tình trạng snapshot tiến độ/state |
| `checkpointDuration/Bytes` | Chi phí lưu trạng thái |
| `stagedParts / validatedChunks` | Tiến độ batch trước khi publish |
| `reportPublishedVersion` | Phiên bản hiện đang visible |
| `manifestMismatchCount` | Thiếu/đúp partial hoặc checksum sai |
| `reconciliationMismatchCount` | Sai lệch `SUM/COUNT` hoặc record coverage |
| `outboxBacklog / inboxDuplicates` | Sức khỏe giao tiếp đa hệ |
| `lastSuccessfulPublishAt` | Thời điểm cuối có output hoàn chỉnh |

**Metric về attempts khác metric về effective contributions.** Retry nhiều lần làm `handlerAttempts` tăng, nhưng `SUM/COUNT` nghiệp vụ không được tăng theo số lần retry.

### Audit record của một lần publish

Một record công bố nên tham chiếu:

```text
reportVersion, sourceSnapshotId, ruleVersion, schemaVersion
jobId, checkpointId hoặc chunkManifestId
inputRecords, acceptedRecords, rejectedRecords, paidRecords
effectiveEventCount, groupCountTotal, amountChecksum
sinkCommitId, publishedAt, publisherEpoch
validationStatus, validationPolicyVersion
```

Giữ đủ thông tin để xác minh: **“Báo cáo người đọc đang thấy đến từ nguồn nào, theo rule nào, đã kiểm tra đủ dữ liệu chưa, và tiến độ nào đã được xác nhận?”**

Không dùng `paymentId`/customer PII làm label time series ở quy mô lớn. ID chi tiết nên ở log/audit store có quyền truy cập phù hợp; metric nên gắn stage, sink type, job group và outcome có cardinality thấp.

## 24. Ma trận kiểm thử phối hợp output và progress

| Ca | Cách tạo tình huống | Điều kiện PASS |
|---|---|---|
| Input rỗng | Không có event | Không có effect giả; tiến độ theo policy |
| Một event, không lỗi | Sink commit rồi ACK | Một effect, checkpoint đúng |
| Crash trước sink write | Inject lỗi sau compute | Source phát lại, event vẫn có hiệu lực một lần |
| Crash sau sink commit, trước ACK | Inject lỗi như Java mục 9 | Replay không làm cộng trùng |
| ACK trước sink write | Cố tình đảo thứ tự | Test chứng minh nguy cơ mất; không triển khai |
| Sink timeout sau commit | Cắt kết nối khi trả response | Truy vấn/trùng key an toàn, không tạo ID mới |
| Hai delivery cùng eventId | Hai worker đồng thời | Unique constraint/transaction chọn một effect |
| Trùng eventId khác payload | Thay amount hoặc rule version sai | `ID_CONFLICT`, không bỏ qua im lặng |
| Offset 40 và 42 xong, 41 chưa | Future complete đảo thứ tự | Checkpoint nextOffset=41, không nhảy 43 |
| Offset 41 hoàn tất sau | Gỡ gap 41 | Có thể advance từ 41 lên 43 |
| Hai source partition | P0 nhanh, P1 chậm | Tiến độ riêng, không dùng global max |
| Một partial batch thiếu | Crash worker trước staging | Không publish reportVersion thiếu chunk |
| Hai speculative attempt một chunk | A và B đều tạo file | Chỉ một winner có hiệu lực |
| Manifest checksum sai | File staging bị lỗi byte | Không publish |
| Publish pointer response mất | CURRENT có thể đã đổi | Query version/etag, retry có điều kiện |
| Reader đang đọc version cũ | CURRENT được đổi sang v2 | Reader vẫn thấy một version nhất quán |
| Rule version mixed | Task dùng config khác | Validation fail hoặc policy chuyển đổi rõ |
| Report v2 đến trước v1 | Output upsert out-of-order | v1 không ghi đè v2 |
| Checkpoint fail sau sink prepare | Engine abort/recover | Không thấy output vô chủ |
| Failover khi owner cũ vẫn chạy | Epoch chuyển từ 17 sang 18 | Sink fence owner epoch 17 |
| CDC rev 3 trước rev 2 | Out-of-order completion | State không lùi version |
| CDC DELETE | Rút payment hiện hành | `COUNT`/`SUM` phản ánh deletion |
| Late event sau window publish | EventTime cũ | Correction/side-output theo policy |
| Outbox publisher retry | Broker nhận hai delivery | Consumer inbox chỉ áp một effect |
| DLQ publish fail | Data error trước ACK | Không mất record đã bị loại |
| Bounded queue đầy | Downstream chậm | Backpressure, không ACK queue RAM |
| Crash sau toàn bộ staging, trước publish | Đọc manifest staging | Resume/reconcile, không tạo report một nửa |
| Chạy lại cùng source snapshot | Replay toàn batch | Cùng output version hoặc version mới được công bố có kiểm soát |

### Fault injection cần đúng ranh giới

Nên chèn lỗi có chủ ý **trước/sau từng mốc**, không chỉ ném exception ở đầu hàm:

```text
read → compute → stage → sink prepare → sink commit → publish
                                         ↓
                                     source ACK
```

Với mỗi vị trí, khôi phục rồi so trạng thái **đã bền vững**: source progress, processed-event ledger, aggregate, outbox, manifest và phiên bản reader thực sự thấy.

### Property/metamorphic testing

Trên một snapshot bất biến:

```text
baseline = aggregate(uniqueEligibleSourceEvents)

for each replay pattern, worker count and crash location:
    executeWithRecovery(...)
    assert effectiveAggregate == baseline
    assert publishedReport is complete or explicitly not published
    assert nextOffset never skips uncommitted work
```

Đây là **pseudocode test**, không tự động kiểm chứng bằng việc hai đường code dùng chung một helper. Nên có oracle độc lập hoặc đáp án tính tay; so theo từng group và source coverage, không chỉ tổng tiền toàn cục.

## 25. Quy trình thiết kế một pipeline công bố đầu ra an toàn

1. **Chốt đơn vị nguồn:** event bất biến, payment hiện hành, CDC change, file chunk hay window? Xác định ID và source locator ổn định.
2. **Chốt ngữ nghĩa kết quả:** append-only delta, absolute snapshot, upsert, changelog/retraction hay final report theo phiên bản.
3. **Vẽ ranh giới commit:** nguồn ACK ở đâu, state bền vững ở đâu, sink nào commit, version nào visible và có giao thức chung không.
4. **Liệt kê cửa sổ lỗi:** crash trước/sau stage/write/commit/ACK, commit response mất, task speculative và coordinator failover.
5. **Chọn cơ chế bảo đảm:** transaction chung nếu được; nếu không, idempotent sink + replay, checkpoint-aware sink hoặc staged manifest.
6. **Thiết kế version/identity:** `eventId`, `chunkId`, `attemptId`, `reportVersion`, `checkpointId` và ownership epoch với scope rõ.
7. **Bảo vệ tiến độ liên tục:** nhiều worker/partition chỉ checkpoint dải đã hoàn tất an toàn, giữ gap trong bounded state.
8. **Bảo vệ output visibility:** staging, checksum, toàn bộ chunk, validation rồi atomic publish hoặc commit transaction; reader không xem partial.
9. **Giải quyết các update:** CDC version, before/after, rút/add nhóm, event-time window, late event và state TTL.
10. **Chọn chính sách lỗi:** timeout, retry budget, backpressure, quarantine và đường khôi phục; không ACK chỉ vì đã enqueue trong RAM.
11. **Đối soát nhiều lớp:** read/accepted/rejected/paid, ledger effective IDs, `SUM/COUNT` từng khóa, commit manifest và tiến độ nguồn.
12. **Thử phục hồi thực tế:** inject crash ngay sau sink commit trước ACK, mất commit response, rollback, rescale, checkpoint failure và reader đổi version giữa chừng.

### Checklist trước khi vận hành

| Câu hỏi | Câu trả lời phải kiểm chứng được |
|---|---|
| Nếu worker chết ngay sau ghi sink, nguồn có replay không? | Có đường xác nhận lại bằng idempotency hoặc transaction |
| Nếu nguồn đã ACK nhưng output chưa commit thì sao? | Không xảy ra trong giao thức, hoặc đã có durable handoff rõ |
| Nếu hai attempt tạo cùng partial? | Một winner/chunk và fencing phù hợp |
| Nếu report chỉ có 99/100 chunk? | Không công bố `PUBLISHED` như đã đầy đủ |
| Nếu sink timeout sau commit? | Không tạo contribution mới bằng key khác |
| Nếu Kafka offset lớn nhất đã xong nhưng có gap? | Chỉ checkpoint contiguous safe prefix |
| Nếu CDC revision thay đổi group/window? | Retract/add và version/checkpoint nhất quán |
| Nếu khách hàng đọc trong lúc đổi report version? | Dùng manifest snapshot không trộn phiên bản |
| Nếu source và sink ở hai hệ không có transaction chung? | Bảo đảm và giới hạn được mô tả cụ thể |
| Nếu retry sau nhiều ngày? | Marker/manifest/version vẫn tương thích replay horizon |

## 26. Bài tập vận dụng

**Bài 1 — Hai thứ tự nguy hiểm.** Vẽ timeline cho một payment `+100` trong hai cách: `ACK → sink write` và `sink write → ACK`. Cố tình crash giữa hai bước, nêu trường hợp mất effect và trường hợp cộng trùng. Đề xuất giải pháp nếu sink là database hỗ trợ transaction, và nếu sink là HTTP API chỉ có idempotency key.

**Bài 2 — Chạy Java 17.** Chạy `PublicationAndProgressExample`. Đổi `crashAfterSinkAtOffset` lần đầu từ 1 sang 0, 2 và 4. Tính `handlerAttempts`, `effective`, `duplicateAttempts`, `lastAck` sau hai lượt; kiểm chứng output vẫn khớp Stream oracle.

**Bài 3 — Thử sai idempotency.** Bỏ `applied` marker khỏi `InMemoryLedger` để mọi lần `apply` đều cộng tiền. Chạy crash/replay và giải thích vì sao `SUM/COUNT` sai; sau đó mô tả cách unique constraint + transaction phục hồi tính đúng khi restart JVM thật.

**Bài 4 — Concurrent offset.** Một partition có các offset 20, 21, 22, 23, 24. Task 20, 22, 24 đã sink commit; 21 và 23 còn pending. Hãy xác định `nextOffset` an toàn. Sau khi 21 hoàn tất, `nextOffset` là bao nhiêu? Sau khi 23 hoàn tất thì sao?

**Bài 5 — Batch manifest.** Một job có 10 chunk, trong đó chunk 7 được chạy hai attempt. Thiết kế `(jobId,reportVersion,chunkId,attemptId)`, manifest với đúng một winner/chunk, checksum và cơ chế `CURRENT` để người dùng không bao giờ thấy 9/10 chunk như báo cáo đầy đủ.

**Bài 6 — Transaction một DB.** Dùng `processed_events`, `customer_totals` và `source_progress`. Hãy mô tả thuật toán atomically claim event + tăng tổng + tăng `nextOffset`. Nếu DB commit rồi consumer crash trước ACK broker, việc phát lại xử lý thế nào? Nếu payload cùng eventId thay đổi, xử lý ra sao?

**Bài 7 — Streaming checkpoint.** Một engine đã prepare output trong transaction N nhưng checkpoint N thất bại. Hãy giải thích output N có được visible không, nguồn sẽ khôi phục từ checkpoint nào, và vì sao ghi trực tiếp HTTP side effect ngoài transaction có thể gây double effect.

**Bài 8 — CDC và correction.** Payment `p-01` qua revision 1 `(c-01,100)`, revision 2 `(c-01,120)`, revision 3 `(c-02,120)`, revision 4 `DELETE`. Tính state/group count sau mỗi revision; giải thích các thay đổi nào phải commit cùng source/version progress.

**Bài 9 — Window phát nhiều bản.** Một window `[10:00,10:05)` đã publish `sum=100`. Late event làm tổng thành 120. Thiết kế `(windowKey,version,absoluteSum,absoluteCount)`, cập nhật sink và cơ chế chống việc version cũ đến muộn ghi đè version mới.

**Bài 10 — Backpressure và ACK.** Source tạo 5.000 event/giây, sink commit được 3.000 event/giây. Tính backlog sau 30 giây nếu không giới hạn. Đề xuất bounded queue, max in-flight, retry budget và điều kiện được phép ACK khi một event mới chỉ nằm trong RAM.

**Bài 11 — Outbox/inbox.** Một job cần ghi doanh thu vào DB A và phát `RevenueUpdated` qua broker để DB B cập nhật. Vẽ các tình huống crash nếu dùng dual write đơn giản, rồi thiết kế outbox/inbox với `eventId` và source progress; chỉ rõ hệ nào có exactly-once effect trong phạm vi nào.

**Bài 12 — Kiểm chứng trọn đường.** Batch đọc 10.000 bản ghi, 200 lỗi validation, 300 duplicate sau validation, 1.000 `PENDING`, số còn lại `PAID`. Tính số record hợp lệ có hiệu lực theo từng stage, viết phương trình `sum(groupCount)`, thiết kế report manifest và phép kiểm tra rằng replay một chunk không nhân đôi doanh thu.

**Bài 13 — Fencing failover.** Worker A có `routingEpoch=41`, worker B được chuyển quyền sang `42`, nhưng A gửi một output cũ sau đó. Thiết kế điều kiện sink reject epoch cũ, phân biệt fencing với idempotency key và checkpoint.

**Bài 14 — Audit phiên bản.** Báo cáo `v1` đã được công bố với rule 3.1, bản backfill `v2` dùng rule 3.2. Thiết kế nguồn snapshot, checksum, config/reference snapshot, manifest, con trỏ `CURRENT` và quy tắc rollback sao cho người đọc không trộn v1/v2.

### Ghi nhớ

**Phối hợp ghi kết quả với tiến độ xử lý là thiết kế ranh giới hiệu lực và khả năng khôi phục, không đơn thuần là gọi `write()` rồi cập nhật một biến offset.** ACK quá sớm có thể làm mất dữ liệu; sink commit trước ACK có thể làm phát lại và cộng trùng nếu không có idempotency. Với `DATA_PROCESSING`, phải chọn giao thức phù hợp năng lực nguồn–state–sink, chỉ advance qua tiến độ an toàn, giữ một winner/partial, công bố báo cáo theo phiên bản hoàn chỉnh và đối soát `SUM/COUNT` theo khóa. Một pipeline chỉ được coi là công bố thành công khi người đọc thấy **đúng phiên bản đã được kiểm chứng**, và retry, crash hay rescale không làm mất hoặc nhân đôi đóng góp.
