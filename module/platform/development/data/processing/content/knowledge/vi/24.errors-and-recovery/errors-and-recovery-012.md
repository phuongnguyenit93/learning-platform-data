# Kiểm tra kết quả và tiến độ trước khi cho phép xử lý tiếp

> **Chương:** Lỗi và khôi phục  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời xử lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một pipeline xử lý sáu giao dịch từ một partition: offset 100–105. Worker xử lý offset 104 rất nhanh; offset 100 và 101 cũng hoàn tất. Nhưng offset 102 đã ghi thành công vào cơ sở dữ liệu rồi mất phản hồi, còn offset 103 chưa ghi được vì phụ thuộc bị timeout. Trên dashboard, số sự kiện “đã xử lý” có thể gần bằng số sự kiện “đã đọc”; tuy nhiên, **chưa thể xác nhận nguồn đã an toàn qua offset 103 hoặc bắt đầu một đợt phụ thuộc kết quả của toàn bộ sáu giao dịch**.

Nếu coordinator chỉ lấy `maxCompletedOffset + 1` hoặc nhận một callback `future.isDone()` rồi phát lệnh xử lý tiếp, nó có thể bỏ qua chỗ trống, mất dữ liệu khi restart hoặc khiến kết quả mới được tính trên snapshot chưa hoàn tất. Ngược lại, nếu bắt cả hệ thống chờ mọi record của mọi partition dù nghiệp vụ chỉ cần thứ tự theo một khóa, hệ thống có thể tắc nghẽn không cần thiết.

**Kiểm tra kết quả và tiến độ trước khi cho phép xử lý tiếp** là thiết kế một **cổng điều kiện** (*validation/progress gate*): có đủ bằng chứng rằng phạm vi công việc trước đã đạt đúng trạng thái yêu cầu hay chưa? Cổng này phải tách rõ **tiến độ đọc**, **tiến độ tính toán**, **tiến độ ghi bền**, **tiến độ công bố**, và **tiến độ nguồn đã xác nhận**; đồng thời xét chất lượng dữ liệu, lỗi, quyền sở hữu và khả năng replay.

Một câu hỏi đúng không phải “worker đã trả về chưa?”, mà là:

> “**Kết quả nào đã được xác minh và cam kết, công việc nào còn pending, checkpoint hiện an toàn tới đâu, và điều kiện nghiệp vụ nào thực sự cần hoàn thành trước khi nhận/phát giai đoạn tiếp theo?**”

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt `fetched`, `admitted`, `processed`, `classified`, `sink-committed`, `source-acknowledged` và `published`; xác định mốc cần kiểm tra trước mỗi bước.
2. Chọn đúng **đơn vị phạm vi** của gate: record, key, partition, checkpoint epoch, micro-batch, window, stage hoặc toàn job.
3. Xây điều kiện **tiền tố liên tục** cho checkpoint khi tác vụ hoàn tất lệch thứ tự và có record pending.
4. Thiết kế cổng **GO / WAIT / RETRY / QUARANTINE / FAIL / COMMIT_UNKNOWN** với nguyên nhân và hành động phù hợp.
5. Kiểm tra bất biến count, số tiền, schema, source version, reference/rule version, event-time window và tính bền của output.
6. Viết mô phỏng Java 17 có sink idempotent, xử lý lệch thứ tự, lỗi trước commit, commit chưa xác định, retry và gate chỉ mở khi đủ bằng chứng.
7. Phân biệt tiến độ **giao việc** với tiến độ **được phép xác nhận**, không dùng `max(offset)` hoặc `Future.isDone()` làm bằng chứng kết quả.
8. Phối hợp batch, streaming, distributed processing, checkpoint, replay, watermark, backpressure và dừng có kiểm soát.
9. Thiết kế metric, fault-injection tests và runbook để giải thích khi nào pipeline an toàn để tiếp tục.

## 2. “Cho phép xử lý tiếp” cần định nghĩa đúng ranh giới

Cụm từ **xử lý tiếp** có ít nhất bốn nghĩa:

| Bước muốn làm tiếp | Bằng chứng tối thiểu cần cân nhắc | Khi nào không được tự tiếp tục? |
| --- | --- | --- |
| **Nhận thêm input** từ source | Capacity/in-flight quota, quyền owner, khả năng lưu hoặc replay | Queue đầy, nguồn sắp hết retention mà chưa bảo toàn backlog |
| **Chạy bước phụ thuộc** vào kết quả trước | Đủ record/key/window state và decision hợp lệ | Còn record không được phân loại hoặc kết quả thiếu phần bắt buộc |
| **Phát/publish kết quả** cho consumer | Validation PASS, sink/staging commit protocol phù hợp | Chưa đủ part, sum/count sai, commit đang không rõ |
| **Checkpoint/ack nguồn** | Tất cả tác động/decision bắt buộc của tiền tố đã bền hoặc được bảo vệ bởi protocol giao dịch | Có lỗ hổng offset, DLQ chưa commit, sink commit unknown |
| **Khởi chạy batch/epoch kế tiếp** phụ thuộc batch trước | Barrier/manifest/output version và trạng thái job trước đã qua gate | Batch trước chưa publish hoặc state/checkpoint không tương ứng |
| **Đóng/dọn window state** | Watermark/retention/allowed lateness và các tác động cần thiết đã hoàn tất | Còn late correction hoặc output version chưa commit |

**Không phải lúc nào cũng phải đợi toàn hệ thống.** Pipeline có thể đang xử lý record mới trong khi record cũ còn in-flight, miễn admission quota và cơ chế checkpoint/ordering giữ được an toàn. Chỉ **những bước có phụ thuộc thực sự** mới cần barrier chặt.

Ví dụ: tính tổng độc lập theo từng partition có thể cho partition B tiếp tục khi partition A đang retry, nhưng một báo cáo snapshot cuối ngày yêu cầu tất cả partition đã commit sẽ phải đợi A trước khi publish manifest hoàn chỉnh.

## 3. Sáu mốc tiến độ khác nhau

```mermaid
flowchart LR
    S["Source event"] --> F["FETCHED: đã đọc"]
    F --> A["ADMITTED: đã nhận trách nhiệm"]
    A --> D["DECIDED: có quyết định xử lý"]
    D --> C["COMMITTED: đã ghi bền kết quả"]
    C --> K["ACKED: nguồn xác nhận tiến độ"]
    C --> P["PUBLISHED: consumer thấy output hợp lệ"]
```

Thứ tự của `ACKED` và `PUBLISHED` tùy giao thức, transaction và đối tượng cần bảo đảm; chúng là **hai chiều tiến độ khác nhau**, không phải lúc nào cũng nằm trên một chuỗi tuyến tính.

| Mốc | Có nghĩa gì? | Chưa đủ để khẳng định |
| --- | --- | --- |
| `FETCHED` | Client đọc được bytes/message từ nguồn | Đã xử lý, đã lưu bền hay được phép ack |
| `ADMITTED` | Service đã nhận trách nhiệm theo hợp đồng được định nghĩa | Kết quả nghiệp vụ đã có |
| `PROCESSED/DECIDED` | Đã tính toán/phân loại trong attempt hoặc ghi ledger theo contract | Sink đã commit; retry không thể nhân hiệu ứng |
| `STAGED` | Kết quả tạm tồn tại ở một khu vực chưa công bố | Reader thấy báo cáo cuối |
| `SINK_COMMITTED` | Tác động/decision đã được sink xác nhận theo durability contract | Source checkpoint đã tiến |
| `SOURCE_ACKED` | Nguồn ghi nhận vị trí có thể tiếp tục | Mọi reader đã nhìn thấy output nếu sink có replica/cache |
| `PUBLISHED` | Một output version/manifest/transaction có hiệu lực với consumer theo hợp đồng | Mọi thông báo phụ như email đã gửi |

**Processed không phải published.** Một hàm `map` trả thành công trong RAM là kết quả tính toán, không phải giao dịch ghi bền. Một hàm `sendAsync` trả future mới chỉ nghĩa yêu cầu gửi đã được xếp lịch; chưa chắc sink đã commit.

### Cần nói rõ đơn vị của mỗi metric

`processed_attempts=1000` có thể tính cả nhiều lượt retry của cùng event. `published_rows=20` có thể là 20 nhóm aggregate đại diện cho 900 event hợp lệ. Hai con số đó không thể đối chiếu như hai tập con trực tiếp của cùng tập dữ liệu.

Mọi trạng thái/metric nên mang **đơn vị**: số record nguồn duy nhất, lượt xử lý, số đóng góp, số result row, số window version, offset đã ack hay số job.

## 4. Cấu trúc một validation/progress gate

Cổng quyết định có thể gồm sáu nhóm kiểm tra:

| Nhóm | Câu hỏi | Dấu hiệu chặn |
| --- | --- | --- |
| **Completeness** | Mọi nguồn, range, key hoặc part bắt buộc đã đưa ra quyết định chưa? | Còn missing/pending, chưa có EOF/barrier |
| **Correctness** | Schema, count, amount, key/window, reference/rule version có đúng không? | Vi phạm invariant, checksum không khớp |
| **Durability** | Tác động hoặc quyết định bắt buộc đã commit chưa? | Chỉ còn RAM/staging hoặc commit unknown |
| **Progress** | Checkpoint có là tiền tố liên tục, tương ứng state/sink không? | Có lỗ hổng offset hoặc watermark/state lệch |
| **Ownership** | Worker/attempt hiện tại có quyền phát/commit không? | Owner epoch cũ, retry trùng logical range |
| **Resources & policy** | Còn quota, deadline, retry budget, loss/late policy đã rõ không? | Queue đầy, disk full, không có nơi giữ input |

Một gate có thể trả về:

```text
GO             : đạt điều kiện, tiếp tục đúng bước đã xin phép
WAIT           : chưa đủ kết quả, còn in-flight
RETRY          : lỗi tạm và còn budget
QUARANTINE     : input sai đã được phân loại, phải lưu bằng chứng
FAIL           : invariant/program lỗi hoặc policy không cho partial result
COMMIT_UNKNOWN : side effect có thể đã xảy ra, phải reconcile
```

**Không nên chỉ trả boolean `true/false` ở production** nếu cần giải trình và tự động phục hồi. Một quyết định có thể chứa `gateId`, `scope`, `expectedVersion`, `reasonCode`, `blockingOffsets`, `nextAction` và `observedAt`. Với ví dụ Java 17 ở dưới, boolean dùng đơn giản để minh họa; hệ thống thật cần một kiểu quyết định giàu thông tin hơn.

### Gate kiểm tra chứng cứ, không dựa vào niềm tin của worker

Một worker trả `SUCCESS` có thể là thành công của **attempt** nhưng callback bị mất trước khi sink commit. Cổng publish nên dựa vào **sink transaction/commit marker**; cổng checkpoint nên dựa vào **tác động/decision bền và source position**; cổng batch complete nên dựa vào **manifest và output validation**, không đơn thuần là tổng số callback.

## 5. Tiền tố liên tục quyết định tiến độ ack an toàn

Với một nguồn có offset nguyên liên tiếp:

```text
Nguồn:                100  101  102  103  104  105
Sink xác nhận:          ✓    ✓    ?    ✗    ✓    ✓
Checkpoint nextOffset:           102
```

Trong ví dụ, offset 102 đã được gửi đến sink nhưng phản hồi commit mất (`?`). Offset 103 còn lỗi hạ tầng (`✗`). Các offset 104–105 có thể đã ghi bền, nhưng checkpoint không được “nhảy” qua 102–103.

**Bất biến:**

\[
\forall o < \mathrm{nextOffset},\quad
o\text{ đã có tác động/decision đủ điều kiện và bền vững}.
\]

Nếu `nextOffset=102` nghĩa là các offset từ điểm bắt đầu phạm vi tới 101 đã được giải quyết theo contract; không hàm ý offset 102 đã hoàn tất. Cần thêm namespace `(sourceId,partitionId)`; offset 102 ở hai partition khác nhau là hai vị trí độc lập.

### Không dùng những công thức sai sau

- `checkpoint = maxCompletedOffset + 1` khi có tác vụ chạy song song.
- `checkpoint = maxFetchedOffset + 1` ngay sau poll.
- `checkpoint = maxSubmittedTaskIndex + 1` ngay sau enqueue.
- `checkpoint = maxCallbackIndex + 1` khi callback chỉ báo process trong RAM xong.
- `checkpoint = lastWatermarkTimestamp` vì watermark không phải offset nguồn.

Với nguồn có cursor opaque hoặc offset không liên tiếp, **không tự cộng một**; dùng protocol acknowledgment hoặc cursor của nguồn. Công thức tiền tố chỉ áp dụng khi position space có thứ tự và semantics đã được định nghĩa.

### Theo key hay partition?

Nếu nghiệp vụ chỉ cần tiến độ riêng từng partition, mỗi partition có `nextAck` độc lập. Một partition chậm không nhất thiết giữ checkpoint của các partition khác. Nếu phải xuất file tổng hợp **toàn bộ** nhiều partition, gate publish có thể vẫn chặn cho đến khi tất cả partition của snapshot đã hoàn tất.

## 6. Tiến độ tác vụ song song và head-of-line blocking

Cùng một batch có thể giao sáu task cho ba worker. Completion order có thể là:

```text
submit:   100, 101, 102, 103, 104, 105
finish:   104, 102, 100, 105, 101, 103
```

Nếu chỉ cần kết quả cuối theo group và phép merge kết hợp/giao hoán đúng, completion order có thể không quan trọng **về thuật toán**. Nhưng nếu cần checkpoint theo offset, offset 103 chưa hoàn tất vẫn tạo một lỗ hổng.

Một coordinator có thể giữ:

- `inFlight`: nguồn position đã giao nhưng chưa có decision terminal.
- `ready`: kết quả đã xử lý, nhưng chưa đủ điều kiện phát/commit.
- `confirmed`: position đã được sink xác nhận; có thể là tập rời rạc.
- `nextToAck`: vị trí nhỏ nhất chưa được giải quyết trong tiền tố đã ack.
- `nextToSubmit`: vị trí kế tiếp có thể nạp vào giới hạn outstanding.
- `publishedVersion`: output snapshot/manifest được người đọc sử dụng.

**Ready không đồng nghĩa confirmed.** Một result có trong `TreeMap` chờ ghi vẫn có thể mất khi JVM crash. **Confirmed không đồng nghĩa acknowledged.** Có thể đã commit offset 105 nhưng chưa được ack vì offset 103 còn thiếu.

### Giới hạn bộ đệm đúng

Nếu task ở offset 103 lỗi liên tục, producer vẫn có thể gửi hàng triệu record sau đó; bản đã hoàn thành ở phía sau bị giữ chờ checkpoint. Chỉ giới hạn thread pool chưa đủ nếu số result đang chờ tăng vô hạn.

Một bất biến điều tiết theo sequence có thể là:

\[
0\le \mathrm{nextToSubmit}-\mathrm{nextToEmit}\le B,
\]

trong đó `B` là số vị trí chưa được emit tối đa, gồm in-flight và ready results. Với checkpoint, có thể cần thêm một giới hạn `maxUnackedPositions` để ngăn khoảng cách giữa fetched và acknowledged tăng vô hạn khi một chỗ trống lâu không khép lại.

**Không vì muốn thoát head-of-line blocking mà tự ack qua lỗ hổng.** Có thể phân vùng theo key hoặc partition để giảm phạm vi bị chặn khi nghiệp vụ cho phép.

## 7. Lỗi dữ liệu, lỗi chương trình và lỗi hạ tầng ảnh hưởng gate ra sao?

| Tình trạng | Có thể coi là terminal cho record? | Có thể cho checkpoint đi qua? | Khi nào cần dừng |
| --- | --- | --- | --- |
| Bản `CANCELLED` bị filter đúng policy | Có: `REJECTED_BY_POLICY` | Sau khi decision/audit bắt buộc được commit | Nếu downstream bắt buộc xử lý mọi trạng thái |
| Record có `amount="oops"` | Có thể: `FAILED_DATA` | Chỉ sau quarantine/decision đủ bền theo contract | Nếu batch yêu cầu 100% input hợp lệ |
| Code ném `IllegalStateException` vì invariant sai | Không tự coi là data error | Không khi phần tác động chưa giải quyết | Dừng scope ảnh hưởng, sửa/replay |
| DB timeout khi ghi | Chưa chắc | Không theo giả định “chưa ghi”; cần reconcile | Khi retry budget hết hoặc commit unknown dai dẳng |
| DLQ không ghi được | Record lỗi dữ liệu **chưa có quyết định bền** | Không | Pause/fail theo policy |
| Source retention hết trước checkpoint | Chưa có khả năng replay từ điểm cũ | Không tự seek latest | Khôi phục/backfill hoặc báo thiếu dữ liệu |
| Hệ thống quá tải | Task có thể pending | Không ack dựa trên enqueue | Backpressure/admission rejection |
| Sink đã commit, ack mất | Sink decision có thể bền | Retry/reconcile rồi tiến theo tiền tố | Không tự cộng side effect lần hai |

### “Đã phân loại” và “đã giải quyết” khác nhau

Một parser trả `FAILED_DATA/BAD_AMOUNT` trong RAM chỉ có nghĩa code đã quyết định input sai. Nếu policy bắt buộc ghi quarantine và hệ thống đó đang lỗi, **bản ghi vẫn pending về mặt durability**. Gate không được mở chỉ vì một error counter đã tăng.

Tương tự, lỗi code ở một stage có thể đã làm aggregate sai trước khi bị phát hiện. Việc dừng sau exception không tự khôi phục được output cũ: cần tìm affected source range/window, rollback version hoặc bù trừ và đối soát.

## 8. Java 17: cổng chỉ mở sau khi kết quả và checkpoint đều đúng

Ví dụ này độc lập, không yêu cầu broker hay database. Nó minh họa:

- Một source có offset 100–105 trong một partition.
- Task được **trình diễn theo thứ tự hoàn thành không giống thứ tự nguồn**.
- Sink lưu decision theo offset và từ chối replay mâu thuẫn. Cùng decision có thể retry idempotent.
- Offset 102 **đã commit nhưng mất phản hồi**; phải retry idempotent mới có xác nhận.
- Offset 103 **lỗi tạm trước commit**, trong khi 104 và 105 có thể hoàn tất.
- Coordinator chỉ tiến checkpoint qua **tiền tố đã được sink xác nhận**.
- Gate đòi **mọi offset trong phạm vi đã có quyết định**, checkpoint đạt ranh giới cuối, count và doanh thu khớp một baseline kiểm thử độc lập.

**Cảnh báo về phạm vi:** đây là sink/checkpoint **mô phỏng bằng RAM trong cùng JVM**. Exception chỉ giả lập mất phản hồi, không phải kill process. Chương trình chứng minh bất biến/logic điều phối, **không** chứng minh durability/exactly-once qua crash máy thật. Trong production, thay bằng transaction, durable ledger, checkpoint/owner epoch và protocol tương ứng.

Lưu thành `ResultProgressGateDemo.java`; chạy với Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ResultProgressGateDemo {
    enum Disposition { SUCCESS, REJECTED, FAILED_DATA }

    record Event(
        long offset, String id, String status,
        String region, String amountText
    ) {
        Event {
            if (offset < 0) {
                throw new IllegalArgumentException("Bad offset");
            }
            Objects.requireNonNull(id, "id");
        }
    }

    record Decision(
        long offset,
        String id,
        Disposition disposition,
        String reason,
        String region,
        BigDecimal amount
    ) {
        Decision {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(disposition, "disposition");
            Objects.requireNonNull(reason, "reason");
            if (disposition == Disposition.SUCCESS
                    && (region == null || amount == null)) {
                throw new IllegalArgumentException(
                    "Success needs region and amount");
            }
        }
    }

    static Decision classify(Event e) {
        String id = e.id().strip();
        if (!id.matches("[A-Za-z0-9-]{1,30}")) {
            return new Decision(
                e.offset(), e.id(), Disposition.FAILED_DATA,
                "BAD_ID", null, null);
        }

        String status = e.status() == null
            ? "" : e.status().strip()
                .toUpperCase(Locale.ROOT);

        if (!Set.of("PAID", "CANCELLED").contains(status)) {
            return new Decision(
                e.offset(), e.id(), Disposition.FAILED_DATA,
                "BAD_STATUS", null, null);
        }

        String region = e.region() == null
            ? "" : e.region().strip()
                .toUpperCase(Locale.ROOT);
        if (!Set.of("HCM", "HN").contains(region)) {
            return new Decision(
                e.offset(), e.id(), Disposition.FAILED_DATA,
                "BAD_REGION", null, null);
        }

        String amountText = e.amountText() == null
            ? "" : e.amountText().strip();
        if (!amountText.matches(
                "(0|[1-9][0-9]*)(\\.[0-9]{1,2})?")) {
            return new Decision(
                e.offset(), e.id(), Disposition.FAILED_DATA,
                "BAD_AMOUNT", null, null);
        }

        BigDecimal amount = new BigDecimal(amountText)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (status.equals("CANCELLED")) {
            return new Decision(
                e.offset(), id, Disposition.REJECTED,
                "NOT_PAID", null, null);
        }

        return new Decision(
            e.offset(), id, Disposition.SUCCESS,
            "ACCEPTED", region, amount);
    }

    static final class TransientFailure
            extends RuntimeException {
        TransientFailure() {
            super("Injected failure before commit");
        }
    }

    static final class CommitUnknown
            extends RuntimeException {
        CommitUnknown() {
            super("Injected lost commit response");
        }
    }

    static final class SimulatedSink {
        private final Map<Long, Decision> committed =
            new HashMap<>();
        private final Set<Long> failBeforeOnce =
            new java.util.HashSet<>();
        private final Set<Long> failAfterOnce =
            new java.util.HashSet<>();

        void injectFailureBefore(long offset) {
            failBeforeOnce.add(offset);
        }

        void injectLostResponseAfter(long offset) {
            failAfterOnce.add(offset);
        }

        void commit(Decision decision) {
            Decision existing = committed.get(
                decision.offset());

            if (existing != null) {
                if (!existing.equals(decision)) {
                    throw new IllegalStateException(
                        "Conflicting committed decision");
                }
                return; // Cùng operation: idempotent retry.
            }

            if (failBeforeOnce.remove(decision.offset())) {
                throw new TransientFailure();
            }

            committed.put(decision.offset(), decision);

            if (failAfterOnce.remove(decision.offset())) {
                // ĐÃ GHI, nhưng client chưa nhận được
                // confirmation. Không nên tự ack.
                throw new CommitUnknown();
            }
        }

        Decision find(long offset) {
            return committed.get(offset);
        }

        int uniqueCount() {
            return committed.size();
        }

        Map<Disposition, Long> counts() {
            return committed.values().stream()
                .collect(Collectors.groupingBy(
                    Decision::disposition,
                    Collectors.counting()));
        }

        Map<String, BigDecimal> revenue() {
            return committed.values().stream()
                .filter(d -> d.disposition()
                    == Disposition.SUCCESS)
                .collect(Collectors.toMap(
                    Decision::region,
                    Decision::amount,
                    BigDecimal::add));
        }
    }

    static final class Checkpoint {
        private long nextOffset;

        Checkpoint(long firstOffset) {
            nextOffset = firstOffset;
        }

        long nextOffset() {
            return nextOffset;
        }

        void advance(long expected) {
            if (nextOffset != expected) {
                throw new IllegalStateException(
                    "Unsafe checkpoint gap");
            }
            nextOffset = Math.addExact(expected, 1L);
        }
    }

    static final class Coordinator {
        final SimulatedSink sink;
        final Checkpoint checkpoint;
        private final TreeMap<Long, Decision> confirmed =
            new TreeMap<>();
        int attempts;
        int transientErrors;
        int unknownResponses;
        int idempotentRetries;

        Coordinator(SimulatedSink sink, Checkpoint checkpoint) {
            this.sink = Objects.requireNonNull(sink);
            this.checkpoint = Objects.requireNonNull(checkpoint);
        }

        // Chỉ được gọi từ MỘT owner/coordinator thread
        // trong mô hình này; không tự thread-safe.
        boolean attempt(Event event) {
            if (event.offset() < checkpoint.nextOffset()) {
                return true; // Đã ack trong cùng namespace.
            }
            if (confirmed.containsKey(event.offset())) {
                return true; // Đã xác nhận, đang chờ gap.
            }

            attempts++;
            Decision decision = classify(event);

            try {
                boolean wasAlreadyCommitted =
                    sink.find(decision.offset()) != null;
                sink.commit(decision);

                if (wasAlreadyCommitted) {
                    idempotentRetries++;
                }

                Decision previous = confirmed.putIfAbsent(
                    decision.offset(), decision);
                if (previous != null &&
                        !previous.equals(decision)) {
                    throw new IllegalStateException(
                        "Conflicting confirmed result");
                }

                // Tiến đúng tiền tố, không dùng maxCompleted.
                while (true) {
                    long next = checkpoint.nextOffset();
                    Decision ready = confirmed.remove(next);
                    if (ready == null) {
                        break;
                    }
                    checkpoint.advance(next);
                }
                return true;
            } catch (TransientFailure failure) {
                transientErrors++;
                return false; // Không có sink commit.
            } catch (CommitUnknown unknown) {
                unknownResponses++;
                return false; // Không tự suy đã commit.
            }
        }

        boolean canStartNextEpoch(
            List<Event> expectedInput,
            long expectedEndOffset,
            Map<String, BigDecimal> expectedRevenue
        ) {
            // Đây là gate CHO MỘT epoch hữu hạn.
            if (checkpoint.nextOffset() != expectedEndOffset
                    || sink.uniqueCount() != expectedInput.size()
                    || !confirmed.isEmpty()) {
                return false;
            }

            // Kiểm tra đủ từng vị trí, đúng identity;
            // count tổng bằng N chưa phát hiện được một
            // bản thiếu bị thay bởi một bản thừa.
            for (Event event : expectedInput) {
                Decision saved = sink.find(event.offset());
                if (saved == null ||
                        !saved.id().equals(event.id())) {
                    return false;
                }
            }

            if (!sink.revenue().equals(expectedRevenue)) {
                return false;
            }

            long classified = sink.counts().values().stream()
                .mapToLong(Long::longValue).sum();
            return classified == expectedInput.size();
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
            new Event(100, "e100", "PAID",
                "HCM", "100.00"),
            new Event(101, "e101", "PAID",
                "HN", "50.00"),
            new Event(102, "e102", "PAID",
                "HCM", "20.00"),
            new Event(103, "e103", "PAID",
                "HN", "30.00"),
            new Event(104, "e104", "CANCELLED",
                "HN", "99.00"),
            new Event(105, "e105", "PAID",
                "HCM", "10.00")
        );

        Map<String, BigDecimal> expectedRevenue =
            Map.of("HCM", new BigDecimal("130.00"),
                   "HN", new BigDecimal("80.00"));

        SimulatedSink sink = new SimulatedSink();
        sink.injectLostResponseAfter(102);
        sink.injectFailureBefore(103);
        Checkpoint checkpoint = new Checkpoint(100);
        Coordinator c = new Coordinator(sink, checkpoint);

        // Tác vụ hoàn thành lệch thứ tự: 102 chưa
        // xác nhận, 104 đã thành công, 100/101 xong.
        check(!c.attempt(input.get(2)), "102 unknown");
        check(c.attempt(input.get(4)), "104 committed");
        check(c.attempt(input.get(0)), "100 committed");
        check(c.attempt(input.get(1)), "101 committed");

        check(checkpoint.nextOffset() == 102,
            "No ack past unknown offset 102");
        check(sink.uniqueCount() == 4,
            "Sink already has four decisions");
        check(!c.canStartNextEpoch(input, 106, expectedRevenue),
            "Gate must block before recovery");
        System.out.println(
            "Before recovery: next=102 gate=BLOCKED");

        // Retry 102 với cùng ID: sink no-op rồi
        // checkpoint tiến đến 103.
        check(c.attempt(input.get(2)),
            "102 idempotent retry should succeed");
        check(checkpoint.nextOffset() == 103,
            "102 should be acknowledged");

        // 103 lỗi hạ tầng trước commit; 105 hoàn tất.
        check(!c.attempt(input.get(3)),
            "103 should fail before commit");
        check(c.attempt(input.get(5)),
            "105 committed out of order");
        check(checkpoint.nextOffset() == 103,
            "105 cannot skip unresolved 103");
        check(!c.canStartNextEpoch(input, 106, expectedRevenue),
            "Gate must remain closed at 103");
        System.out.println(
            "Partial recovery: next=103 gate=BLOCKED");

        // Retry 103 thành công, giải phóng 104,105.
        check(c.attempt(input.get(3)),
            "103 retry should succeed");
        check(checkpoint.nextOffset() == 106,
            "Checkpoint must reach end of epoch");
        check(c.canStartNextEpoch(input, 106, expectedRevenue),
            "Gate must open after all checks");

        Map<Disposition, Long> counts = sink.counts();
        check(counts.getOrDefault(
            Disposition.SUCCESS, 0L) == 5L,
            "Wrong success count");
        check(counts.getOrDefault(
            Disposition.REJECTED, 0L) == 1L,
            "Wrong reject count");
        check(c.attempts == 8
                && c.transientErrors == 1
                && c.unknownResponses == 1
                && c.idempotentRetries == 1,
            "Incorrect attempt/retry accounting");

        System.out.println(
            "After recovery: next=106 gate=OPEN");
        System.out.println(
            "Committed=6, SUCCESS=5, REJECTED=1");
        System.out.println(
            "Revenue HCM=130.00 HN=80.00");
        System.out.println(
            "Attempts=8, transient=1, unknown=1");
        System.out.println("Validation: PASS");
    }
}
```

Kết quả kỳ vọng:

```text
Before recovery: next=102 gate=BLOCKED
Partial recovery: next=103 gate=BLOCKED
After recovery: next=106 gate=OPEN
Committed=6, SUCCESS=5, REJECTED=1
Revenue HCM=130.00 HN=80.00
Attempts=8, transient=1, unknown=1
Validation: PASS
```

### 8.1. Vì sao checkpoint có thể thấp hơn số decision đã commit?

Trước recovery, sink đã có decision cho 100, 101, 102, 104. Nhưng coordinator chỉ xác nhận chắc chắn 100, 101; offset 102 có **commit outcome unknown**. Do đó `nextOffset=102` là đúng ngay cả khi sink map nội bộ đã chứa 102.

Sau retry 102, một quyết định giống hệt đã có được sink xác nhận; checkpoint tiến đến 103. Nhưng offset 103 vẫn chưa commit khi lần ghi đầu lỗi, nên offset 104 và 105 không thể giải phóng checkpoint cho đến khi 103 được xác nhận.

### 8.2. Gate kiểm tra nhiều điều kiện, không chỉ số lượng

Một bug có thể làm thiếu offset 103 nhưng tạo hai bản khác có số lượng bằng 6. Chỉ kiểm tra `sink.uniqueCount()==6` có thể không đủ. Ví dụ còn:

- Kiểm tra identity của từng offset trong snapshot nguồn.
- Kiểm tra checkpoint đạt ranh giới cuối.
- Kiểm tra không còn confirmed-but-unacked gap.
- So doanh thu HCM/HN với baseline đáng tin **trong bài demo**.
- Kiểm tra tổng số quyết định terminal bằng số input cần xử lý.

**Trong production, không nhất thiết có sẵn số tiền “đúng” hard-code**; baseline có thể là independent reconciliation, signed manifest, direct oracle cho sample/batch, hoặc kiểm chứng đóng góp theo ID/partition/window. Gate phải có chiến lược xác minh tương thích hệ thống, không giả vờ mọi dữ liệu streaming đều có một “expected total” biết trước.

### 8.3. Vì sao kết quả đã commit vẫn cần retry?

Sau lỗi `CommitUnknown`, client không được tự ack vì không có xác nhận. Sink thật có thể cung cấp `operationId` và API tra trạng thái; nếu hỗ trợ idempotent retry, có thể gửi lại cùng logical operation ID để lấy confirmation. Demo dùng kiểm tra record đã có theo offset.

Nếu sink chỉ hỗ trợ `UPDATE total = total + amount` không idempotent, retry mù có thể cộng tiền hai lần. Cần transaction với unique constraint/inbox hoặc delta/upsert theo contribution ID có tính xác định.

### 8.4. Những giới hạn quan trọng

- `SimulatedSink` và `Checkpoint` là **in-memory** và không chịu crash thật. Hai object tồn tại xuyên suốt demo.
- Mọi source offset từ 100 tới 105 liên tiếp trong **một partition**; namespace không được thể hiện đầy đủ trong ví dụ.
- Gate dùng một baseline cố định và một epoch hữu hạn; streaming vô hạn phải kiểm tra theo checkpoint epoch/window/range chứ không đợi “toàn bộ stream kết thúc”.
- Mô hình tuần tự gọi `Coordinator.attempt` theo lịch hoàn thành minh họa; không chạy đa thread thật. Với executor song song, coordinator/sink cần owner-thread hoặc synchronization/transaction.
- Các record chỉ được phát một decision; `CANCELLED` là rejected theo policy và đã được lưu trong simulated sink. Dữ liệu lỗi/quarantine thật cần bảo đảm riêng.
- Không có keyed-window state, watermark, reference join, multi-sink transaction, owner epoch hay network durability. Những phần đó được thiết kế ở các mục tiếp theo.
- Demo không đếm lại một decision đã ack khi replay source; source thực phải giữ cursor/checkpoint và idempotency đúng namespace/retention.

## 9. Cổng chất lượng kết quả: “có output” không có nghĩa “đúng output”

Kiểm tra tiến độ chỉ bảo đảm các bước đã được giải quyết theo giao thức; nó không thay kiểm tra **tính đúng nghiệp vụ**. Một bug có thể xử lý đủ N record, commit đủ N quyết định nhưng tính amount sai.

Các loại kiểm chứng:

| Loại | Kiểm tra gì? | Ví dụ |
| --- | --- | --- |
| **Schema validation** | Đủ trường, đúng type/version | `amount` là decimal, `eventTime` là timestamp hợp lệ |
| **Domain validation** | Giá trị thuộc miền hợp lệ | Currency 3 ký tự, region có mã được hỗ trợ |
| **Cardinality** | Số record/decision/match | `success+reject+failed=pending-adjusted input` |
| **Uniqueness** | Identity không bị nhân | Một logical `(tenant,eventId,revision)` có một final contribution |
| **Conservation** | Tổng count/amount theo đơn vị | Sum committed amount bằng accepted contributions |
| **Reference consistency** | Rule/reference snapshot có version | Join đúng catalog tại event time |
| **Window assignment** | Event time và ranh giới | `[10:00,10:05)` không chứa đúng 10:05 |
| **Determinism/replay** | Cùng input/version → cùng quyết định | Retry không đổi output cuối |
| **Durability** | Output/decision thực sự commit | Có transaction/manifest/commit marker |
| **Ownership** | Attempt được phép commit | Stale worker không công bố sau rebalance |

### Kiểm tra count phải theo đúng đơn vị

Ví dụ 1.000 message bao gồm 20 duplicate retry, 10 invalid, 70 rejected hợp lệ và 900 accepted contributions. Nếu phân loại theo **logical unique events**, phép đối soát phải định nghĩa rõ 20 duplicate được loại khỏi đơn vị thống kê trước hay sau bước dedup.

Không lấy `groupedRows=12` rồi kết luận còn thiếu 988 event. Mỗi group có thể đại diện nhiều contributions; cần:

\[
\sum_{\text{group}}\mathrm{count}
=N_{\text{accepted contributions}},
\]

khi mỗi accepted event đóng góp đúng một lần. Với sliding windows hoặc join one-to-many, phải đối soát số **assignments/fan-out**, không chỉ raw events.

### Kiểm tra tiền theo currency

Không cộng 100 USD và 100 VND thành 200 một đơn vị không rõ. Một bất biến đúng hơn:

\[
\forall c,\quad
\sum_{\substack{\text{published groups}\\\text{currency}=c}}
\mathrm{amountTotal}
=
\sum_{\substack{\text{accepted contributions}\\\text{currency}=c}}
\mathrm{amount}.
\]

Nếu có correction đổi region/currency, các đóng góp cũ phải được trừ/được thay thế theo policy trước khi so. Nếu rounding theo transaction hoặc conversion theo event time, dùng đúng version quy tắc ở cả hai vế.

## 10. Gating với filter, dedup, join, grouping và fan-out

Một lỗi phổ biến là buộc mọi input phải có đúng một output row. Điều đó sai với nhiều phép xử lý dữ liệu:

| Công đoạn | Đầu ra hợp lệ | Gate nên kiểm tra |
| --- | --- | --- |
| `map` một-một | Một result cho mỗi input hợp lệ | Mapping theo source position |
| `filter` | 0/1 record qua, nhưng có decision | Passed + rejected theo policy |
| Dedup | Duplicate có thể không tạo business effect | Duplicate/accepted/conflict có dấu vết |
| `flatMap` | 0..n rows cho mỗi input | Fan-out count/lineage |
| Join many-to-one | 0/1 match | Unmatched/matched đúng contract |
| Join one-to-many | Nhiều rows | Cardinality và phân bổ amount |
| `groupingBy` | Một group thay nhiều events | Sum group counts và amount |
| Window sliding | Một event thuộc nhiều window | Số window assignments |
| Latest-state coalesce | Nhiều update thành một snapshot | Revision winner, superseded count |
| Partial preaggregation | N events thành M partial | Merge đúng, partial identity không trùng |
| Late correction | Output version được thay/cập nhật | Upsert/retraction đúng version |

Một record bị filter không có output ở sink chính, nhưng nếu hợp đồng yêu cầu decision ledger, gate chỉ cho checkpoint qua khi **decision lọc đã được ghi bền**. Ngược lại, nếu policy đã xác định filter có thể diễn ra không cần audit từng record và nguồn có khả năng replay, gate có thể dựa trên cơ chế state/checkpoint tương ứng. **Phạm vi quyết định luôn do hợp đồng xác định.**

### Join không tìm thấy khác lookup thất bại

Nếu bảng tham chiếu trả kết quả thành công nhưng `productId` không tồn tại, đây có thể là unmatched/data error theo policy. Nếu lookup timeout hoặc service trả 503, đó là trạng thái phụ thuộc chưa thực hiện thành công; không được mở gate như thể “reference không có” khi chưa có bằng chứng.

## 11. Batch: công bố chỉ khi manifest và validation đạt

Với batch hữu hạn, một cổng publish thường đặt tại ranh giới **staging → validated → published**:

```mermaid
flowchart TD
    I["Input snapshot / manifest"] --> S["Workers xử lý các partition"]
    S --> T["Stage output part + decision ledger"]
    T --> B{"Tất cả part và phạm vi nguồn đủ?"}
    B -->|Không| W["WAIT / RETRY partition còn thiếu"]
    B -->|Có| V{"Schema, count, amount, hash, version PASS?"}
    V -->|Không| F["FAILED / investigate / backfill"]
    V -->|Có| C["Commit manifest hoặc transaction"]
    C --> K{"Đã xác định commit?"}
    K -->|Có| P["PUBLISHED output version"]
    K -->|Không rõ| U["COMMIT_UNKNOWN / reconcile"]
```

### Hai mức checkpoint của batch

1. **Checkpoint tiến độ chunk:** biết chunk/source range đã được xử lý và staging/decision đủ bền để không làm lại sai.
2. **Commit toàn batch:** output final chỉ được consumer thấy sau khi tất cả required chunk đã qua validation gate.

Đừng đánh đồng “20/20 task callback hoàn tất” với “20/20 output part đã commit”. Một task có thể thành công về CPU nhưng upload part thất bại; một task khác đã upload part nhưng attempt không còn quyền commit do speculative execution.

### Công bố nhiều file không tự atomic

Nếu một report gồm 20 file và object store không có transaction nhiều object, có thể publish **manifest version** chỉ sau khi các part cần thiết đã có checksum và metadata đúng. Consumer chỉ đọc manifest final, không quét staging directory rồi lấy những file nhìn thấy được.

Khi commit manifest bị timeout, kiểm tra manifest/version và transaction ID trước khi tạo bản mới để tránh công bố lặp hoặc thay nhầm bản trước.

### Fail với partial data hay publish-with-errors?

Có thể công bố báo cáo với một số record `FAILED_DATA` đã quarantine nếu business rule cho phép và tỷ lệ chất lượng đạt. Nhưng nếu còn record **UNPROCESSED** do outage, không được đổi chúng thành `FAILED_DATA` để làm count khớp. Gate cần hiển thị chất lượng theo chính sách và phần dữ liệu chưa được giải quyết.

## 12. Streaming: cổng theo epoch/partition thay vì chờ cả luồng

Stream liên tục không có `end-of-stream` chung. Cổng có thể dựa vào:

- Một offset range cụ thể của từng partition.
- Một checkpoint epoch với source/state/sink barrier.
- Một event-time window đã đạt watermark trigger.
- Một transaction output version hoặc một thời đoạn micro-batch.
- Một keyed state update yêu cầu serial order theo key.

### Chọn correct cursor

Với partition A, `nextOffset=300` có nghĩa tiếp tục từ 300 khi source dùng offset liên tiếp kiểu này. Với partition B, nextOffset riêng có thể là 900. Không lấy `min(300,900)` thành một source checkpoint chung nếu namespace offset độc lập.

Có thể có record offset 304 đã sink commit trước offset 302; checkpoint vẫn phải theo **contiguous prefix**. Nếu framework dùng checkpoint barrier nhất quán cho state, tuân thủ protocol của engine; đừng tự cập nhật offset theo callback cuối cùng.

### Watermark không phải điều kiện đủ để publish

Watermark đạt mốc đóng một cửa sổ có thể kích hoạt tính aggregate, nhưng không chứng minh:

- Tất cả output side effect đã được commit.
- Không còn late correction trong retention cho phép.
- Downstream consumer đã nhìn thấy version mới.
- Keyed state, dedup và checkpoint đồng bộ.

Một window có thể đã *fired* on-time nhưng còn chấp nhận late events, phát upsert/retraction. Gate dành cho **final historical report** có thể cần quy tắc khác gate dành cho **on-time dashboard update**.

### Input idle và tiến độ

Một partition không phát sự kiện mới có thể giữ global watermark đứng yên nếu vẫn active trong phép min. Có thể đánh dấu idle theo cơ chế nguồn/framework khi có cơ sở, nhưng không được coi absence of events là chứng minh partition đã hoàn tất.

Khi watermark tiến sau idle, late event có thể quay lại; gate dọn state phải xét allowed lateness và correction policy, không tự xóa tất cả state ngay khi on-time fire.

## 13. Distributed processing: quyền công bố và commit authority

Khi nhiều worker cùng xử lý:

```text
logicalTask=(job-7,partition-2,range=[100,200))
attempt A: staged partial, timeout
attempt B: retry, committed partial
attempt A: callback muộn
```

Nếu gate chỉ đếm “đã nhận hai callback SUCCESS”, nó có thể cộng hai partial của cùng source range và tạo double count. Gate toàn cục cần xác định:

- **Logical work unit**: `(jobId,sourceId,partition,range,ruleVersion)`.
- **Attempt ID**: lượt chạy, không phải một đóng góp mới.
- **Owner epoch/fencing token**: ai được phép commit vào lúc nào.
- **Partial/output version**: snapshot hay delta, có identity gì.
- **Commit marker**: attempt nào được chấp nhận làm kết quả cuối.

**Một worker cũ có thể vẫn chạy sau khi scheduler cho rằng nó đã chết.** Cancellation request hoặc timeout không bảo đảm mọi side effect đã dừng. Sink/coordinator phải dùng version/fencing/transaction để từ chối stale writes khi cần.

### Local partial và global merge gate

Local preaggregation theo `(region,windowStart)` có thể phát `sum=100` rồi sau đó snapshot `sum=120`. Nếu global cộng cả hai, doanh thu thành 220. Gate phải phân biệt:

- Partial delta `+100` rồi `+20`, mỗi delta có identity/ack đúng.
- Partial snapshot version 1=100, version 2=120; phiên bản sau **thay thế** bản trước hoặc global tính delta đúng.
- Retry cùng logical partial; chỉ áp dụng một lần.

Một cổng global có thể yêu cầu đủ các **đóng góp của phạm vi** trước khi finalize; với streaming không giới hạn, tiêu chí đủ phụ thuộc watermark/epoch/source progress chứ không thể đợi “mọi event của vũ trụ”.

### Gating theo namespace để tránh tắc toàn hệ thống

Nếu key `account-A` đang chờ một lệnh `revision=6`, có thể khóa việc publish revision 7 của chính account A. Nhưng `account-B` có thể tiếp tục nếu không có phụ thuộc, dù cùng partition physical hoặc worker. Đây là tối ưu có điều kiện; phải biết yêu cầu thứ tự của nguồn và nguồn checkpoint vẫn chỉ được tiến an toàn.

## 14. Gate xử lý kết quả commit không xác định

Đây là khoảng lỗi thường xuyên gây mất hoặc nhân dữ liệu:

```text
worker gửi ghi sink
sink COMMIT thành công
phản hồi bị mất trên mạng
worker thấy timeout
```

Từ phía worker, không có căn cứ chắc chắn lệnh đã thành công hay thất bại. Nếu coi timeout là success rồi ack, có thể bỏ qua một lệnh thực sự chưa commit. Nếu coi timeout là failure rồi gửi lệnh `ADD total += 100` lần nữa, có thể double count.

Một số chiến lược:

1. **Tra operation status** bằng một `operationId` ổn định khi sink hỗ trợ.
2. **Retry idempotent** với cùng logical contribution ID, unique constraint hoặc inbox transaction.
3. **Fencing/versioned upsert** để worker cũ không ghi đè worker mới.
4. **Reconciliation** qua commit log/manifest/decision ledger nếu trạng thái vẫn mơ hồ.
5. **Giữ gate đóng** và nguồn chưa ack qua phạm vi đó nếu chưa có bảo đảm thay thế.

Không tự dùng `Thread.sleep` rồi giả định timeout biến mất. Retry phải có budget, exponential backoff/jitter, deadline và giới hạn in-flight để tránh retry storm.

### Khác biệt giữa một lệnh chỉ đọc và lệnh ghi

Timeout của lookup read-only có thể an toàn retry theo API contract, vì không có side effect nghiệp vụ. Timeout của write transaction có thể tạo **COMMIT_UNKNOWN**. Cùng lớp `TimeoutException` không quyết định an toàn retry; phải biết lệnh nào, side effect nào và trạng thái nào.

### Đối soát sink với source

Một gate tốt kiểm tra **contribution ID** và **phiên bản**. Source offset riêng có thể không đủ cho dedup nghiệp vụ nếu cùng `eventId` xuất hiện ở hai partition; cần thêm identity như `(tenantId,eventId,revision)` và resolver conflict. Không lấy việc map theo offset đã chặn trùng làm chứng minh exactly-once toàn hệ thống.

## 15. Dừng có kiểm soát: cổng trước khi đóng tài nguyên

Khi nhận shutdown/cancel/rebalance:

1. Ngừng **admission** input mới ở scope cần dừng.
2. Ghi nhận các task in-flight, ready, confirmed-but-unacked và staged.
3. Cho phép drain trong deadline khi an toàn.
4. Kiểm tra error/pending/commit unknown; không biến tất cả thành success vì deadline đến.
5. Commit sink/decision cần thiết, sau đó checkpoint tiền tố an toàn hoặc dùng protocol giao dịch của engine.
6. Những record chưa đủ điều kiện giữ nguồn/cursor để replay; không xóa state hoặc file spill cần phục hồi.
7. Đóng resource theo ownership; task remote còn side effect cần fencing/idempotency.
8. Báo `STOPPED`, `PARTIAL_DRAIN` hoặc `FAILED` kèm lý do và phạm vi, không báo `PUBLISHED` nếu gate chưa đạt.

**Dừng có kiểm soát khác dừng bằng mọi giá.** Nếu đang chờ commit unknown ở một lệnh thanh toán, chặn checkpoint và giữ đường reconciliation có thể đúng hơn cố kéo checkpoint cho kịp deadline.

### Queue đầy và lệnh dừng

Một producer bị chặn tại `BlockingQueue.put` có thể làm shutdown mắc kẹt. Dùng timeout/cancellation/interrupt theo contract và không giữ lock ngăn consumer drain. Một poison-pill không tự giải quyết trường hợp queue đầy hoặc nhiều consumer; cần giao thức đóng nguồn và task ownership rõ.

## 16. Tài nguyên và chi phí của gate

Đặt:

- `N`: số logical record của một phạm vi hữu hạn.
- `P`: số partition.
- `B`: giới hạn số vị trí outstanding trên mỗi scope.
- `R`: số result đã hoàn tất nhưng phải giữ chờ tiền tố.
- `K`: số key/window còn giữ state.
- `U`: số source/sink updates hoặc commit acknowledgments.
- `C`: số commit chưa phân giải.

Với `TreeMap` giữ kết quả đã xác nhận lệch thứ tự, bộ nhớ có thể là `O(R)` và insert/remove thường `O(log R)`. Nếu đã giới hạn số vị trí outstanding `B`, thì `R≤B` theo thiết kế. Nếu không giới hạn prefetch và attempt mới, R có thể tăng cùng backlog sau một offset bị kẹt.

Gate kiểm tra **toàn bộ N identity** mỗi lần nhận một callback sẽ có overhead cao, có thể lên đến `O(NU)` trong triển khai ngây thơ. Có thể tách:

- **Fast-path incremental:** giữ confirmed prefix, số lượng, checksum/aggregate, commit flags.
- **Barrier validation:** tại cuối batch/epoch, quét manifest hoặc đối chiếu phạm vi cần phát.
- **Audit/reconciliation:** kiểm tra sâu theo mẫu hoặc toàn bộ khi cần, không chặn từng record không có phụ thuộc.

Tuy nhiên một bộ đếm incremental đơn lẻ không chứng minh không thiếu/không trùng nếu có bug trong logic đếm. Cần chọn cấu trúc dữ liệu/commit marker đủ mạnh, theo risk/SLA và correctness requirement.

### Không mở gate bằng cách làm quá tải hệ khác

Một gate đợi đủ mọi output có thể khiến queue tăng khi một dependency chậm. Giới hạn:

- `maxInFlight` theo stage và partition.
- `maxUnackedPositions`, `readyBytes` và `oldestGapAge`.
- `checkpointLag` và thời gian giữ dedup IDs.
- `spillBytes`, `diskQuotaRemaining`.
- Số key-window state đang sống và watermark lag.
- Rate của retry/commit unknown và backlog của DLQ.

Nếu toàn bộ quota đầy, trả backpressure hoặc admission rejection theo contract. Không âm thầm drop giao dịch để giúp cổng có đủ count “đã xử lý”.

## 17. Bất biến quan trọng cần chứng minh

### 17.1. Bất biến nguồn–tiến độ

Cho `p` là một partition và `nextAck_p` là vị trí kế tiếp theo semantics của source:

\[
\forall o \prec \mathrm{nextAck}_p,\quad
\mathrm{requiredEffect}(p,o)\text{ đã bền hoặc có bảo đảm khôi phục tương đương}.
\]

Ký hiệu `≺` là thứ tự nguồn của partition, không nhất thiết phép so sánh số học cho mọi connector.

### 17.2. Bất biến đầy đủ của phạm vi

Với snapshot nguồn có N logical record và mọi record ở đúng một nhóm trạng thái:

\[
N=N_{\mathrm{resolved}}+N_{\mathrm{pending}}+N_{\mathrm{unprocessed}}.
\]

Nếu gate yêu cầu hoàn tất, cần `pending=0` và `unprocessed=0`. Các bản lỗi được **quarantine bền theo policy** có thể thuộc `resolved`; record chỉ có lỗi trong RAM thì chưa.

### 17.3. Bất biến quyết định cuối

\[
N_{\mathrm{resolved}}
=N_{\mathrm{success}}
+N_{\mathrm{rejected}}
+N_{\mathrm{failedDataQuarantined}}
+N_{\mathrm{otherAuthorizedTerminal}}.
\]

Không cộng `retry_attempts` như các record mới, không cộng `spilled_records` như một disposition loại trừ; một record spill rồi commit vẫn là một record.

### 17.4. Bất biến không cộng trùng

Một logical contribution có identity/version xác định không được áp vào tổng tiền hai lần vì retry, rebalance hoặc commit response thất lạc. Nếu cùng event ID có revision mới, resolver phải quyết định **thay thế, delta hoặc conflict**, không mặc định đó là một event tiền mới.

### 17.5. Bất biến chất lượng nghiệp vụ

Với cùng currency, rule và tập đóng góp cuối:

\[
\sum_{\mathrm{accepted\ contribution}}\mathrm{amount}
=\sum_{\mathrm{committed\ aggregate}}\mathrm{amountTotal},
\]

khi mỗi accepted contribution thuộc đúng một group. Với join one-to-many/sliding window/correction, phải tính số đóng góp đúng theo cardinality và event-time policy.

### 17.6. Bất biến output version

Một output có trạng thái `PUBLISHED` phải trỏ đến một manifest/commit được xác nhận, mang đủ các part yêu cầu, đúng rule/reference/source versions. Không công bố staged data như final.

### 17.7. Bất biến không hạ chuẩn vì lỗi

Khi một dependency lỗi, gate có thể chọn WAIT/RETRY/FAIL có dấu vết. Nó không được tự bỏ kiểm tra amount, tự ack thiếu offset hoặc thay `COMMIT_UNKNOWN` bằng `SUCCESS` chỉ để cho job “không bị kẹt”.

## 18. Quan sát vận hành: gate đang chặn vì điều gì?

| Metric | Tác dụng |
| --- | --- |
| `gate_open_total{scope}` | Số phạm vi đủ điều kiện chuyển bước |
| `gate_blocked_total{reason}` | Số lần gate từ chối theo reason ổn định |
| `gate_blocked_duration_seconds` | Thời gian một gate bị chặn |
| `oldest_unresolved_offset_age` | Độ tuổi lỗ hổng sớm nhất |
| `fetched_next_offset` | Tiến độ đọc nguồn |
| `processed_max_offset` | Mốc xử lý đã quan sát, **không dùng làm ack** |
| `committed_decision_count` | Số logical decision đã commit theo scope |
| `acknowledged_next_offset` | Tiền tố nguồn đã an toàn |
| `confirmed_out_of_order_count` | Số vị trí đã commit nhưng chưa đẩy tiền tố |
| `sink_commit_unknown_total` | Số commit cần reconcile |
| `retry_pending_count` và `retry_exhausted_total` | Phần việc chưa có quyết định bền |
| `quarantine_committed_total` | Data errors đã ghi bên ngoài theo policy |
| `business_rejected_total` | Bản bị filter hợp lệ |
| `output_manifest_status` | Staged/Validated/Published |
| `reconciliation_gap_total` | Chênh giữa expected contribution và committed |
| `checkpoint_age_seconds` | Độ trễ giữa snapshot/state và nguồn |
| `watermark_lag_seconds` | Độ trễ event-time progress |
| `active_window_state_bytes` | Áp lực khi window chưa đủ điều kiện cleanup |
| `backpressure_wait_seconds` | Tác động của gate với upstream |
| `owner_epoch_conflicts_total` | Attempt cũ muốn commit khi đã mất quyền |

Không dùng từng `eventId` làm nhãn metric có cardinality vô hạn. Log/trace chi tiết có thể chứa source position, event ID, rule version, operation ID, nhưng cần quản lý dữ liệu nhạy cảm và retention.

### Cảnh báo có thể hành động

- **Checkpoint không tiến nhưng sink committed tăng:** có lỗ hổng sớm hoặc commit unknown; tìm `oldestUnresolved`.
- **Processed tăng nhưng published đứng:** kiểm tra validation, staging, commit manifest và sink lag.
- **Gate chặn vì count mismatch:** xác minh filter/dedup/fan-out trước khi nghi mất record.
- **Quarantine tăng đồng loạt sau deploy:** có thể là schema mismatch hoặc bug rule, không tự gọi mọi bản ghi xấu.
- **Commit unknown tăng cùng retry:** kiểm tra operation idempotency/driver và network.
- **Watermark đứng, state tăng:** phân biệt input idle, backpressure và error.
- **Worker cũ vẫn gửi result:** kiểm tra fencing và commit authority.

## 19. Ma trận kiểm thử gate và fault injection

Test nên cố ý làm lệch **tiến độ đọc, tiến độ tính toán, tiến độ commit và tiến độ ack**.

| Test | Cách thiết lập | Gate kỳ vọng |
| --- | --- | --- |
| Input rỗng có EOF thật | Manifest N=0 được xác nhận | Gate có thể GO nếu không còn điều kiện khác |
| N=0 do đọc source lỗi | Kết nối lỗi nên không fetch được | Không coi là batch rỗng thành công |
| Callback đến lệch thứ tự | 104 xong trước 100 | Ack vẫn theo tiền tố |
| Lỗ hổng offset giữa | 100,102,103 committed; 101 pending | Không checkpoint qua 101 |
| Commit unknown | Sink ghi rồi mất response | WAIT/RECONCILE; không ack theo phỏng đoán |
| Retry idempotent | Gửi lại cùng operation ID | Chỉ một hiệu ứng, gate mở sau confirmation |
| Commit conflict | Cùng ID nhưng payload khác | FAIL/CONFLICT, không bỏ qua |
| Lỗi parse | `amount="oops"` | FAILED_DATA; cần quarantine theo policy |
| DLQ unavailable | Data error không thể ghi bền | WAIT/FAIL; không ack |
| Filter hợp lệ | `CANCELLED` | REJECTED terminal theo contract |
| Bug chương trình | Invariant sai khi aggregate | FAIL; không xuất kết quả final |
| Sink timeout trước commit | Nhiều lần thử | Bounded retry; checkpoint đứng |
| Retry budget hết | Dependency không phục hồi | PAUSE/FAILED, không đổi thành data error |
| Out-of-order sink commit | 104 committed, 103 pending | `nextAck` chưa vượt 103 |
| Partial batch output | 19/20 part staged | Không publish manifest |
| Count đúng nhưng ID thiếu | Một ID thiếu, một ID thừa | Gate kiểm tra identity bắt lỗi |
| Grouped output | 1.000 input → 12 groups | `ΣgroupCount` đối chiếu accepted |
| Join one-to-many | Một record tạo 4 output | Đối chiếu fan-out, không ép rows=N |
| Cross-partition duplicate | Cùng eventId hai offset | Resolver không nhân contribution |
| Revision đổi amount | New revision sửa old | Upsert/retraction, sum đúng |
| Watermark tới window end | Window đủ điều kiện on-time fire | Gate sink vẫn cần commit |
| Late event trong retention | Window đã phát, còn sửa được | Version mới, không cộng hai snapshot |
| Late event hết retention | Không giữ state | Side output/drop/backfill theo policy |
| Checkpoint/state lệch | State cũ offset mới | Gate/recovery test phát hiện |
| Crash sau sink trước ack | Replay từ offset cũ | Không nhân hiệu ứng |
| Attempt cũ sau rebalance | A/B cùng trả partial | Fencing, một logical contribution |
| Queue đầy | Không thể nhận thêm | Backpressure/admission rejection, không accepted giả |
| Stop giữa drain | Task còn in-flight | PARTIAL_DRAIN, giữ replay path |
| Commit manifest timeout | Không biết publish đã thành công | COMMIT_UNKNOWN, kiểm tra version |
| Reference version khác | Hai worker dùng catalog khác | Fail/segregate version, không merge mù |
| Coalesce latest state | Snapshot v1/v2 | Gate theo revision, không đòi mọi update trong output |
| Key skew | Một key chậm lâu | Gate theo scope, không chặn key độc lập nếu không cần |

### Kiểm tra trạng thái sau crash thật

Một test chỉ ném exception trong cùng JVM **không đủ chứng minh độ bền**. Test production cần tắt process/node hoặc mất network vào các khoảng trước/sau sink commit, khởi động lại từ checkpoint thực, rồi đối soát durable ledger và kết quả consumer thấy.

Khi nhiều attempt xử lý cùng logical range, phải test cả việc worker cũ vẫn có thể gửi callback **sau khi** owner mới đã commit. Fencing không được chỉ tồn tại trong bộ nhớ của coordinator cũ.

## 20. Runbook: pipeline đã xử lý nhưng chưa thể tiếp tục

Khi job bị kẹt tại gate:

1. **Xác định gate nào bị chặn:** admission, record ack, per-key order, checkpoint epoch, window trigger hay batch publish.
2. **Lấy phạm vi cụ thể:** source ID, partition, offset range, job/epoch, key/window, code/rule/reference version.
3. **So ba mốc:** fetched/processed, sink committed và acknowledged; không thay cái này bằng cái kia.
4. **Tìm chỗ trống đầu:** `oldestUnresolved`, decision pending, retry/DLQ, commit unknown hoặc output part missing.
5. **Kiểm tra chất lượng:** data errors, mismatched IDs/counts/amount/currency, cardinality join, duplicate partial.
6. **Kiểm tra quyền worker:** owner epoch, attempt còn hiệu lực, checkpoint/state consistency.
7. **Giải quyết theo nguyên nhân:** sửa dữ liệu/quarantine bền; retry hạ tầng an toàn; sửa bug và replay; reconcile commit unknown.
8. **Đối soát lại:** không chỉ nhìn metric SUCCESS, mà so logical contributions và published version.
9. **Mở gate đúng scope** khi đủ bằng chứng, không hạ chuẩn validation để tăng throughput.
10. **Ghi incident và test chống tái diễn:** root cause, affected range, corrective action, restoration proof.

Nếu source retention đã hết cho một offset chưa được xác nhận, không thể “seek latest rồi GO” mà vẫn tuyên bố bảo đảm kết quả. Phải phục hồi từ nguồn thay thế/backfill hoặc báo phần dữ liệu không thể khôi phục theo hợp đồng.

## 21. Checklist thiết kế trước khi triển khai

Trả lời các câu hỏi sau cho mỗi stage:

1. **Đơn vị và phạm vi công việc là gì?** Raw message, logical event, key, window, source range, chunk hay job?
2. **Bước nào cần chờ bước nào?** Có thể song song theo key/partition không?
3. **Điều kiện thành công là gì?** Đã tính trong RAM, sink commit, decision durable, source ack hay manifest published?
4. **Gate lấy bằng chứng ở đâu?** Transaction log, commit marker, source checkpoint, state snapshot, quality report?
5. **Bộ đếm có đúng đơn vị không?** Attempts, logical events, contributions, output rows, versions?
6. **Lỗ hổng tiến độ được giữ thế nào?** Có `nextAck`, set confirmed, pending retry, oldest gap?
7. **Khi commit unknown thì sao?** Operation ID, idempotent retry và reconcile?
8. **Record bị filter/invalid có quyết định bền không?** Khi nào được ack?
9. **Có chương trình lỗi làm kết quả sai nhưng vẫn commit không?** Direct oracle/invariant có bắt không?
10. **Checkpoints và keyed/window state có nhất quán không?** Retention có đủ replay/late window?
11. **Mỗi worker/attempt có quyền gì?** Fencing token và version?
12. **Khi queue/spill đầy thì sao?** Backpressure/rejection, không âm thầm mất dữ liệu?
13. **Khi dừng giữa chừng?** Drain deadline, partial progress và replay path?
14. **Mọi sink bắt buộc đã commit chưa?** Có side effect phụ nào cho phép pending?
15. **Khi nào publish output final?** Single object, transaction hay manifest version?
16. **Số liệu nào chứng minh kết quả đúng?** Count/amount, source snapshot, checksum, identity, replay equivalence?
17. **Làm sao biết gate mở sai?** Fault injection, production alert, reconciliation gap?

## 22. Bài tập vận dụng

Một nền tảng bán hàng có nguồn Kafka-like gồm ba partition; input:

```text
sourceId, partitionId, offset,
tenantId, eventId, revision,
status, region, currency, amount,
eventTime, referenceVersion
```

Pipeline:

```text
poll source
 -> parse / validate
 -> normalize / dedup
 -> join reference snapshot
 -> filter PAID
 -> groupBy(region,currency,5-minute-event-time-window)
 -> partial aggregate / global merge
 -> sink transaction + audit/quarantine
 -> source checkpoint
 -> publish dashboard/report
```

Bối cảnh sự cố:

- Partition p0 xử lý offset 100–109 song song, các offset 107–109 đã ghi sink nhưng 104 vẫn đang retry.
- Offset 103 có amount sai; parser đã phát hiện nhưng DLQ đang mất kết nối.
- Offset 105 đã ghi DB nhưng phản hồi commit bị mất.
- Partition p1 không có event mới trong 30 phút, nhưng không có tín hiệu EOF chính thức.
- Partition p2 đã tính aggregate bằng reference version khác với p0.
- Một report batch gồm 20 output part, chỉ 19 part đã commit.
- Worker A bị rebalance nhưng vẫn gửi một partial sau khi worker B đã nhận quyền mới.
- Một late correction đổi giao dịch từ HCM sang HN sau khi window on-time result đã phát.

Hãy thực hiện:

1. Xác định các loại gate: per-record, per-partition checkpoint, per-window publication, whole-batch manifest. Nêu **điều kiện GO/WAIT/FAIL** của từng gate.
2. Tính checkpoint an toàn của p0, giải thích vì sao không dùng `maxCompletedOffset+1`. Đề xuất cách quản lý confirmed offsets và lỗ hổng.
3. Chỉ ra vì sao offset 103 chưa được ack dù đã có `FAILED_DATA` trong RAM; cần bằng chứng nào từ DLQ?
4. Thiết kế `operationId` và retry idempotent hoặc transaction status lookup cho offset 105 trong trạng thái `COMMIT_UNKNOWN`.
5. Vẽ state machine phân biệt `FETCHED`, `PROCESSED`, `SINK_COMMITTED`, `ACKED` và `PUBLISHED`. Nêu bước nào có thể thực hiện song song.
6. Chọn rule/version gate để không merge hai partial được tính từ hai reference snapshots khác nhau.
7. Giải thích tại sao p1 im lặng không tương đương finished. Đề xuất watermark/idleness policy và ảnh hưởng tới window gate.
8. Thiết kế versioned upsert/retraction cho late correction chuyển HCM → HN, tránh cộng cả bản cũ và bản mới.
9. Đề xuất output manifest/transaction để reader không thấy báo cáo thiếu part thứ 20.
10. Thiết kế owner epoch/fencing để callback muộn của worker A không vượt gate dù attempt A báo SUCCESS.
11. Xây công thức đối soát từ 1.000 logical input qua dedup/filter/join/aggregate; phân biệt output rows, attempts và unique contributions.
12. Viết Java 17 dùng `Map` hoặc `TreeMap` để giữ confirmed-but-unacked positions theo partition, cùng điều kiện gate trước epoch tiếp theo.
13. Thiết kế ít nhất 12 fault-injection tests ở các khoảng parse, decision, DLQ, sink commit, checkpoint, rebalance và publish.
14. Lập dashboard cho fetched, processed attempts, committed decisions, checkpoint, oldest gap age, commit unknown, quarantine pending, watermark lag và manifest state.
15. Đề xuất chính sách khi RAM/spill đầy trong lúc gate chặn: bounded queue, pause, retry budget hoặc admission rejection, không báo accepted giả.
16. Viết runbook cho tình huống “dashboard báo processed 100% nhưng report chưa publish”, nêu cách tìm output part thiếu, commit status unknown và dữ liệu còn pending.

**Tiêu chí hoàn thành:** reviewer có thể giải thích chính xác **gate nào đang chặn, vì sao, trạng thái nào đã được xác nhận, chứng cứ commit nằm ở đâu, checkpoint nào có thể khôi phục an toàn, và dữ liệu/phiên bản nào người dùng đã được phép sử dụng**.

## Ghi nhớ

**Kết quả đã tính và tiến độ đã quan sát chưa đủ để cho phép bước tiếp theo.** Cần kiểm tra đúng phạm vi phụ thuộc, bản ghi/nhóm/cửa sổ đã được quyết định, validation đủ, sink hoặc side output đã commit, checkpoint là tiền tố an toàn, và attempt hiện tại còn quyền công bố. Lỗi hạ tầng, lỗi dữ liệu chưa quarantine, lỗi chương trình hoặc `COMMIT_UNKNOWN` đều có thể khiến gate phải giữ trạng thái đóng.

Trong DATA_PROCESSING, hãy tách **fetched → processed → committed → acknowledged → published** theo hợp đồng của từng nguồn/sink; dùng idempotency và reconciliation cho retry, state/checkpoint nhất quán cho streaming, manifest cho batch, owner fencing cho distributed, và backpressure khi tiến độ bị giữ. **Mở gate chỉ khi có bằng chứng bảo toàn tính đúng và khả năng khôi phục; không dùng số callback, offset lớn nhất hoặc một cờ SUCCESS trong RAM để thay cho kết quả thực sự đã được cam kết.**

