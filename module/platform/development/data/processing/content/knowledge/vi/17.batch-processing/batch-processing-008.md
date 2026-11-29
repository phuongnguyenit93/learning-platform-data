# Phân biệt chạy lại cùng lần xử lý với tạo lần chạy mới

## 1. Vì sao hai cách “chạy lại” không giống nhau?

Trong module **DATA_PROCESSING**, một pipeline theo lô có thể đọc collection, tệp, truy vấn hoặc tập sự kiện có ranh giới xác định; tiếp đó chuẩn hóa, lọc, biến đổi, khử trùng, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc hệ thống phân tán. Khi một worker bị lỗi, người vận hành thường nói “chạy lại job”. Nhưng câu này có thể có hai nghĩa rất khác nhau:

- **Chạy lại cùng lần xử lý** (*retry/resume the same run*): thử thêm để hoàn thành **cùng một mục tiêu**, cùng định danh lần chạy, cùng tập dữ liệu và chính sách đã cố định. Có thể đọc lại một phần hoặc toàn bộ nguồn, nhưng không được tạo kết quả nghiệp vụ mới ngoài mục tiêu ban đầu.
- **Tạo lần chạy mới** (*new run/rerun*): mở **một thực thể thực thi độc lập** để xử lý kỳ dữ liệu mới, snapshot mới, logic đã sửa, backfill hoặc tạo kết quả đối chiếu. Lần chạy mới cần lịch sử và định danh đầu ra riêng, ngay cả khi đầu vào tình cờ giống lần trước.

Nếu nhầm hai hành động, hệ thống có thể **cộng doanh thu hai lần**, dùng checkpoint không thuộc phiên bản nguồn hiện tại, công bố báo cáo chưa hoàn chỉnh hoặc lặng lẽ ghi đè kết quả đã phê duyệt.

### 1.1. Tình huống xuyên suốt

Job `daily-payments` xử lý snapshot `payments-2026-11-29-s42`:

| Vị trí | eventId | customerId | amount (USD) | Phân loại |
| ---: | --- | --- | ---: | --- |
| 1 | `e-1` | A | 10.00 | Giữ |
| 2 | `e-2` | A | 5.00 | Giữ |
| 3 | `e-2` | A | 5.00 | Duplicate |
| 4 | `e-3` | B | 7.50 | Giữ |

Sau khử trùng theo `eventId`, có **4 lần xuất hiện**, **3 sự kiện duy nhất**, **1 duplicate**. Tổng theo khách hàng là **A = 15.00 USD**, **B = 7.50 USD**; tổng là **22.50 USD**.

Giả sử `run-42/attempt-1` ghi thành công hai summary xuống sink nhưng crash trước khi cập nhật trạng thái run. `run-42/attempt-2` là **retry của cùng run**: kiểm chứng đầu ra đã commit và tiếp tục mà không cộng thêm 22.50 USD. Ngược lại, `run-43` là **run mới**. Dù chạy trên cùng snapshot và tính ra 22.50 USD, đó là một **bộ kết quả tính toán khác**, không phải doanh thu mới phát sinh.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `jobId`, `runId`, `attemptId`, `stageId`, `partitionId` và `outputVersion`.
2. Quyết định khi nào retry/resume **cùng run**, khi nào tạo **run mới**.
3. Khóa snapshot, schema, policy, code artifact và mốc nguồn để retry tái lập được.
4. Thiết kế checkpoint, staging, manifest và idempotent sink để chịu lỗi trước/sau commit.
5. Viết ví dụ Java 17 về quản lý run/attempt và tổng hợp dữ liệu không nhân đôi.
6. Hiểu ranh giới giữa **full rerun**, **incremental delta**, **publish** và **business side effect**.
7. Xây dựng ma trận kiểm thử, đối soát và quy trình khôi phục trong batch/streaming phân tán.

## 2. Các cấp định danh không được trộn lẫn

| Định danh | Ý nghĩa | Retry cùng run | Tạo run mới |
| --- | --- | --- | --- |
| `jobId` | Công việc logic, ví dụ `daily-payments` | Thường giữ | Thường giữ |
| `runId` | Một lần xử lý logic cụ thể | **Giữ nguyên** | **Tạo mới** |
| `attemptId` | Một lượt thử trong run | **Tạo mới** | Bắt đầu lượt thử riêng |
| `stageId` | READ, VALIDATE, DEDUP, AGGREGATE, SINK | Giữ chức năng | Có thể cùng tên |
| `partitionId` | Phân vùng công việc/nguồn | Giữ khi checkpoint cần | Theo kế hoạch của run mới |
| `taskAttemptId` | Lượt thử cho một stage/partition | Tăng khi retry task | Thuộc namespace run mới |
| `snapshotId` | Phiên bản nguồn được cố định | **Không tự đổi** | Có thể giữ/đổi có chủ đích |
| `policyVersion` | Quy tắc chuẩn hóa, dedup, join, rounding | **Không tự đổi** | Có thể cập nhật |
| `outputVersion` | Phiên bản bộ kết quả | Thường giữ | Quản lý riêng |
| `eventId` | Định danh sự kiện nghiệp vụ | Giữ | Không đổi chỉ vì chạy lại |

Ví dụ:

~~~text
jobId = daily-payments
runId = run-42
snapshotId = payments-s42
policyVersion = revenue-v1
outputVersion = report-2026-11-29-v1

attemptId = run-42/attempt-1
attemptId = run-42/attempt-2   <- retry cùng run

runId = run-43                   <- new run
attemptId = run-43/attempt-1
snapshotId = payments-s43
policyVersion = revenue-v2
outputVersion = report-2026-11-29-v2
~~~

Tên gọi trong từng framework có thể khác nhau. Có hệ gọi một lần chạy là *job execution* và retry là *task attempt*; có hệ dùng *run attempt*. Điều quan trọng là phải ghi rõ **một lần chạy logic được định danh ra sao** và **lượt thử được tính riêng thế nào**.

### 2.1. RunSpec: hợp đồng bất biến trong cùng run

Một run nên có một bản đặc tả được ghi bền vững:

~~~text
RunSpec {
    jobId, runId,
    inputSnapshotId / fileManifestDigest / partitionOffsetRanges,
    schemaVersion,
    processingPolicyVersion,
    codeArtifactVersion,
    businessDate,
    businessTimezone,
    referenceDataSnapshot,
    outputVersion
}
~~~

Một attempt mới phải xác nhận RunSpec giống bản đã được nhận lúc khởi tạo. Nếu cùng `runId` mà thay nguồn, đổi thuật toán dedup hoặc đổi timezone, đó **không còn là cùng bài toán**. Hãy từ chối retry hoặc tạo run mới theo quy trình.

Các tham số vận hành như timeout, số thread hoặc batch size có thể được điều chỉnh **chỉ khi** chúng không phá vỡ ngữ nghĩa, thứ tự cần bảo toàn và ranh giới checkpoint/output. Đổi batch size không có nghĩa được phép thay đổi thứ tự first-wins theo cách làm kết quả khác nhau.

## 3. Retry và resume trong cùng run

**Retry** là thử lại một thao tác sau lỗi. **Resume** là bắt đầu từ một ranh giới tiến độ đã được xác nhận. Cả hai có thể tạo thêm attempt **bên trong cùng run**.

~~~text
run-42:
  attempt-1:
    READ      -> SUCCEEDED
    DEDUP     -> SUCCEEDED
    AGGREGATE -> SUCCEEDED
    WRITE     -> UNKNOWN (request timeout)
  attempt-2:
    kiểm chứng output đã commit hay chưa
    ghi lại chỉ phần cần thiết qua idempotent sink
    VERIFY -> SUCCEEDED
  run-42 status -> COMPLETED
~~~

Attempt 2 có thể đọc lại toàn bộ snapshot nếu mất bộ nhớ tạm, nhưng vẫn phải tạo **cùng kết quả được nhận diện bởi run-42**, không thêm một báo cáo độc lập vì số attempt tăng.

### 3.1. Khi nào được resume từ checkpoint?

Một checkpoint có thể lưu:

~~~json
{
  "runId": "run-42",
  "stageId": "WRITE",
  "partitionId": "p-03",
  "lastDurableSourcePosition": "offset-1099",
  "inputSnapshotId": "payments-s42",
  "policyVersion": "revenue-v1",
  "outputManifestId": "run-42/p03-v1",
  "checkpointVersion": 8
}
~~~

Chỉ được resume từ vị trí đó nếu:

- Checkpoint tương thích với snapshot và policy hiện tại.
- Kết quả của các bản ghi trước vị trí đó **đã commit** hoặc có thể retry idempotent.
- Không có lỗ hổng trong phạm vi đã hoàn thành.
- Output manifest/transaction ID còn truy xuất được để đối chiếu.
- Stage/partition owner và attempt mới được điều phối đúng.

**Checkpoint sau khi đọc** không nhất thiết là **checkpoint sau khi ghi bền vững**. Nếu nguồn phát lại vì crash trước commit tiến độ, sink phải đủ khả năng tránh double count.

### 3.2. Retry từ đầu cũng có thể là cùng run

Nếu không có checkpoint khả dụng nhưng snapshot vẫn bất biến, có thể tính lại từ dòng đầu, miễn những output đã commit được kiểm tra/ghi đè an toàn. **Tính lại từ đầu** là lựa chọn phục hồi kỹ thuật; nó không tự động biến tác vụ thành run mới.

## 4. Khi nào phải tạo một run mới?

| Tình huống | Hành động điển hình | Lý do |
| --- | --- | --- |
| Crash lúc run chưa hoàn tất | Retry cùng run, attempt mới | Mục tiêu chưa đổi |
| Một partition timeout | Retry task của cùng run | Giữ các output part hợp lệ |
| Ngày/kỳ báo cáo kế tiếp | Run mới | Phạm vi dữ liệu mới |
| Sửa nguồn và có snapshot mới | Run mới | Input contract khác |
| Đổi cách làm tròn/dedup | Run mới | Processing policy khác |
| Backfill một tháng lịch sử | Run mới | Cần provenance riêng |
| Tính lại để đối chiếu run đã hoàn tất | Run đối chiếu mới | Không viết đè lịch sử |
| Báo cáo đã xuất bản cần sửa | Run sửa chữa/version mới | Có quan hệ supersedes/approval |
| Attempt cũ đã commit nhưng status cập nhật lỗi | Reconcile trong run cũ | Không tạo run mới để né trạng thái UNKNOWN |

Một số orchestration system cho phép reopen hoặc reset run. Điều này chỉ an toàn khi có **hợp đồng rõ về tính bất biến, lịch sử, phiên bản output và quyền thao tác**. Thiết kế thông thường nên tránh âm thầm chuyển một run terminal `COMPLETED` trở lại `RUNNING` rồi ghi đè đầu ra cũ.

### 4.1. Cùng snapshot, cùng policy, nhưng run mới

Người vận hành có thể tạo `run-43` dùng lại snapshot `s42` và policy `v1` để kiểm chứng. Kết quả vẫn **22.50 USD**. Tuy nhiên:

- Run có định danh và lịch sử attempt riêng.
- Có thể lưu output đối chiếu chưa được publish.
- Không tạo lại sự kiện thanh toán.
- Không cộng `22.50 + 22.50` thành 45.00 USD.
- Muốn thay báo cáo công khai phải có quyết định publish rõ.

### 4.2. Snapshot đã thay đổi

Nếu `s43` bổ sung một giao dịch 2.50 USD, kết quả snapshot mới là **25.00 USD**.

- **Full replacement:** thay báo cáo 22.50 bằng báo cáo 25.00.
- **Incremental delta:** áp dụng **+2.50** nếu chứng minh được đó là đúng phần thay đổi.
- **Compare only:** giữ hai phiên bản để đối chiếu, chưa thay kết quả công bố.

Sai lầm là `22.50 + 25.00 = 47.50` vì coi **toàn bộ snapshot của run mới** như một delta. Với UPDATE/DELETE hay đổi khóa nhóm, phép delta phải tính từ `before/after` theo từng thực thể, không chỉ lấy tổng trừ tổng một cách tùy tiện.

## 5. Máy trạng thái của run và lịch sử attempt

Một state machine tham khảo:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: start attempt
    RUNNING --> READY_TO_COMMIT: compute + validate
    RUNNING --> RECOVERING: worker failure
    READY_TO_COMMIT --> COMMITTING: publish request
    COMMITTING --> COMPLETED: durable outputs + reconciliation
    COMMITTING --> RECOVERING: commit unknown
    RECOVERING --> RUNNING: retry same run
    RECOVERING --> FAILED: retry exhausted
    RUNNING --> CANCELLED: cancellation
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Đây là trạng thái **run**. Attempt có thể có `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `TIMED_OUT`. Một run có hai attempt, trong đó attempt 1 lỗi và attempt 2 thành công, **vẫn có thể hoàn tất**.

Không ghi đè attempt 1 bằng attempt 2. Lịch sử attempt cần giữ `attemptId`, worker, thời điểm, stage, lỗi và checkpoint để truy vết.

### 5.1. COMMITTING và kết quả không rõ

Một request đến database có thể thành công, nhưng phản hồi bị mất. Worker nhận timeout **không chứng minh transaction chưa commit**.

Trong `RECOVERING`:

1. Tra output manifest/transaction ledger/unique key.
2. Nếu đã commit đúng payload và version, công nhận kết quả cũ.
3. Nếu chưa commit, retry bằng khóa idempotency phù hợp.
4. Nếu đã commit payload khác dưới cùng identity, báo **CONFLICT**.
5. Chỉ chuyển run sang `COMPLETED` khi đã xác minh các đầu ra bắt buộc.

## 6. Khóa đầu vào để retry tái lập

Nếu retry cùng SQL trên bảng đang thay đổi, attempt 2 có thể nhận dữ liệu khác attempt 1 dù `runId` không đổi.

| Nguồn | Cách cố định phạm vi | Nguy cơ |
| --- | --- | --- |
| CSV/Parquet | Manifest file version, checksum, row range | Tên file không chứng minh nội dung bất biến |
| Object storage | Object version/digest và manifest | Listing/sửa file giữa các attempt |
| Database | Snapshot isolation, export hoặc snapshot ID | Query “dữ liệu hiện tại” trả kết quả khác |
| Broker | Topic/partition và offset ranges | “N bản ghi gần nhất” đổi theo thời gian |
| Java Collection | Bản sao bất biến hoặc dữ liệu đã cố định | Collection mutable bị sửa khi retry |
| API phân trang | Snapshot token/next cursor có cam kết | Trang thuộc các phiên bản khác nhau |

Để job có nhiều nguồn join, phải xem xét **tính nhất quán liên nguồn**. Một snapshot database và một tệp tham chiếu có thể thuộc hai thời điểm khác nhau; cần công bố đúng mốc dữ liệu hoặc đánh dấu giới hạn tính tái lập.

### 6.1. Khóa quy tắc xử lý và nguồn tham chiếu

Nên version hóa các yếu tố ảnh hưởng tới kết quả:

- Schema parser, Unicode normalization, canonical key.
- Filter, dedup policy, conflict rules và join semantics.
- Rounding, units, currency, `BigDecimal` scale.
- Business date/timezone, event-time window và tie-breaker.
- Reference data như bảng tỷ giá hoặc dimension snapshot.
- Code artifact của phép tính và state schema.

Nếu attempt 1 sử dụng tỷ giá hôm qua còn attempt 2 đọc tỷ giá hôm nay, retry không còn tái tạo cùng kết quả. **Tách metadata attempt** như `startedAt`, duration, workerId khỏi **business output**; không dùng `Instant.now()` thay event time.

## 7. Đầu ra theo run và staging theo attempt

Một thiết kế file/object sink:

~~~text
/jobs/daily-payments/run-42/
  run-spec.json
  attempts/
    attempt-1/parts/...    <- có thể ghi dở
    attempt-2/parts/...    <- candidate khác
  commits/
    manifest-v1.json       <- danh sách part được công nhận

/reports/daily-payments/2026-11-29/
  current-version -> report-v1
~~~

Đường dẫn chỉ minh họa. Mục đích:

- Attempt có vùng output tạm riêng, tránh hai lần thử ghi chồng.
- Manifest theo run chỉ tới **một bộ part đầy đủ**.
- Bộ kết quả có checksum, row count, version và provenance.
- Con trỏ publish riêng, để một run đối chiếu chưa tự thay báo cáo công khai.

**Đừng mặc định rename nhiều object là giao dịch nguyên tử**. Cần kiểm tra khả năng commit marker, conditional write, manifest và tính nhất quán của storage thực tế.

### 7.1. Commit và publish không phải một việc

`READY_TO_COMMIT` có thể nghĩa đã tính xong trong RAM. `COMMITTED` nghĩa kết quả đã bền vững theo hợp đồng. `PUBLISHED` nghĩa phiên bản đã được chọn làm kết quả có hiệu lực.

Một run có thể **tính và commit xong** nhưng chưa được phê duyệt publish. Cần mô hình trạng thái đủ tường minh, không dùng một cờ `done=true` cho cả ba điều kiện.

### 7.2. Hai run cùng businessDate

Nếu `run-42` và `run-43` cùng tạo báo cáo ngày 2026-11-29, cần một quy tắc chọn phiên bản công bố. Có thể dùng `expectedCurrentVersion` và compare-and-set: run cũ không được ghi đè run mới khi đến sau. Việc rollback sang phiên bản cũ cũng cần một thao tác có audit, không phải sửa output gốc.

## 8. Idempotency ở ba cấp

**Idempotency** là việc lặp lại cùng thao tác logic không tạo thêm tác động ngoài ý muốn.

| Cấp | Khóa minh họa | Mục tiêu |
| --- | --- | --- |
| Business event | `(sourceSystem,eventId)` | Không ghi tiền/ghi sổ hai lần qua nhiều run |
| Run output | `(runId,partitionId,outputVersion)` | Retry không nhân đôi part hoặc summary |
| Attempt | `(runId,attemptId,stageId)` | Truy vết lượt thử, không nhầm với bản ghi nghiệp vụ |

`runId` là khóa tốt để phân biệt **hai bộ báo cáo**, nhưng không đủ bảo đảm một `PaymentCaptured` không bị xử lý như hai thanh toán khi hai run đọc cùng event.

### 8.1. Upsert và increment khác nhau

~~~text
UPSERT report(run-42,A,USD) = 15.00
INCREMENT total_revenue(A,USD) BY 15.00
~~~

Lệnh UPSERT vào khóa được version hóa có thể idempotent nếu cùng payload. Lệnh INCREMENT có thể thực hiện nhiều lần nếu retry; nó chỉ an toàn khi được bảo vệ bởi transaction hoặc idempotency ledger theo đúng delta/event.

Không tự dùng `INSERT ... ON CONFLICT DO NOTHING` để che payload mâu thuẫn: cùng khóa nhưng khác dữ liệu phải phát hiện conflict.

### 8.2. Đổi kích thước batch không đổi danh tính event

Attempt 1 chia 1.000 record/lô, attempt 2 chia 500 record/lô. Nếu khóa chống trùng chỉ là `batchNumber`, các lô mới không còn ứng với lô cũ. Cần event identity hoặc source range/manifest đã được định nghĩa ổn định. Thay đổi tham số kỹ thuật không nên làm source event xuất hiện như một giao dịch mới.

### 8.3. Exactly-once phải có phạm vi

Broker, framework và sink có thể hỗ trợ transaction ở những phạm vi khác nhau. Không tự suy ra **exactly-once end-to-end** từ việc một thành phần có checkpoint. Với external DB/HTTP, cần transaction, idempotent write, outbox hoặc reconciliation phù hợp.

## 9. Ví dụ Java 17: hai attempt cùng run và một run mới

Ví dụ sau là **mô phỏng trong RAM** để giải thích danh tính run và idempotency. Nó không phải hệ thống checkpoint bền vững. Hợp đồng:

- `eventId` duy nhất cho một giao dịch; duplicate cùng payload chỉ tính một lần.
- Amount là USD, không âm, scale 2.
- `RunSpec` bất biến; retry không được thay snapshot/policy/output version.
- Output ledger keyed theo `runId`: cùng result thì ghi lại vô hại, khác result báo conflict.
- Run mới có ID và output riêng; publish là bước ngoài ví dụ.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class BatchRunRetryExample {

    record RunSpec(
        String jobId,
        String runId,
        String snapshotId,
        String policyVersion,
        String outputVersion
    ) {}

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary add(BigDecimal amount) {
            return new Summary(
                Math.addExact(count, 1L),
                total.add(amount)
            );
        }
    }

    enum RunStatus { CREATED, RUNNING, COMPLETED }

    static final class Run {
        final RunSpec spec;
        final List<String> attemptIds = new ArrayList<>();
        RunStatus status = RunStatus.CREATED;

        Run(RunSpec spec) {
            this.spec = Objects.requireNonNull(spec);
        }

        String beginAttempt(RunSpec requested) {
            if (!spec.equals(requested)) {
                throw new IllegalArgumentException(
                    "RunSpec changed: create a new run");
            }
            if (status == RunStatus.COMPLETED) {
                throw new IllegalStateException(
                    "Cannot retry a completed run");
            }
            // Demo tuần tự; production cần lease/fencing.
            String id = spec.runId() + "/attempt-"
                + (attemptIds.size() + 1);
            attemptIds.add(id);
            status = RunStatus.RUNNING;
            return id;
        }

        void markCompleted(OutputLedger ledger) {
            if (!ledger.hasCommitted(spec.runId())) {
                throw new IllegalStateException("Output missing");
            }
            status = RunStatus.COMPLETED;
        }
    }

    static final class OutputLedger {
        private final Map<String, Map<GroupKey, Summary>>
            committed = new HashMap<>();

        void commit(String runId, Map<GroupKey, Summary> output) {
            Map<GroupKey, Summary> snapshot =
                Map.copyOf(output);
            Map<GroupKey, Summary> previous =
                committed.putIfAbsent(runId, snapshot);
            if (previous != null && !previous.equals(snapshot)) {
                throw new IllegalStateException(
                    "Conflicting output for " + runId);
            }
        }

        boolean hasCommitted(String runId) {
            return committed.containsKey(runId);
        }

        Map<GroupKey, Summary> get(String runId) {
            return committed.get(runId);
        }

        int committedRunCount() {
            return committed.size();
        }
    }

    static Map<GroupKey, Summary> aggregate(
            List<Payment> rows) {
        Map<String, Payment> seen = new HashMap<>();
        Map<GroupKey, Summary> result = new HashMap<>();

        for (Payment p : rows) {
            Objects.requireNonNull(p, "payment");
            if (p.eventId() == null || p.eventId().isBlank()
                    || p.customerId() == null
                    || p.customerId().isBlank()
                    || !"USD".equals(p.currency())
                    || p.amount() == null
                    || p.amount().signum() < 0
                    || p.amount().scale() != 2) {
                throw new IllegalArgumentException("Invalid row");
            }

            Payment old = seen.putIfAbsent(p.eventId(), p);
            if (old != null) {
                if (!old.equals(p)) {
                    throw new IllegalStateException(
                        "Same eventId but different payload");
                }
                continue;
            }

            GroupKey key = new GroupKey(
                p.customerId(), p.currency());
            result.compute(key, (k, value) -> value == null
                ? new Summary(1L, p.amount())
                : value.add(p.amount()));
        }
        return Map.copyOf(result);
    }

    static List<Payment> sample() {
        return List.of(
            new Payment("e-1", "A", "USD",
                new BigDecimal("10.00")),
            new Payment("e-2", "A", "USD",
                new BigDecimal("5.00")),
            new Payment("e-2", "A", "USD",
                new BigDecimal("5.00")),
            new Payment("e-3", "B", "USD",
                new BigDecimal("7.50"))
        );
    }

    public static void main(String[] args) {
        List<Payment> sourceSnapshot = sample();
        OutputLedger ledger = new OutputLedger();

        RunSpec spec42 = new RunSpec(
            "daily-payments", "run-42", "payments-s42",
            "policy-v1", "report-v1");
        Run run42 = new Run(spec42);

        System.out.println(run42.beginAttempt(spec42));
        // run-42/attempt-1
        ledger.commit("run-42", aggregate(sourceSnapshot));
        // Mô phỏng mất phản hồi/status sau khi đã ghi
        // trong bộ nhớ. Chưa gọi markCompleted().

        System.out.println(run42.beginAttempt(spec42));
        // run-42/attempt-2
        ledger.commit("run-42", aggregate(sourceSnapshot));
        run42.markCompleted(ledger);

        System.out.println(run42.status); // COMPLETED
        System.out.println(run42.attemptIds.size()); // 2
        System.out.println(ledger.committedRunCount()); // 1

        Map<GroupKey, Summary> output42 =
            ledger.get("run-42");
        System.out.println(output42.get(
            new GroupKey("A", "USD")));
        // Summary[count=2, total=15.00]
        System.out.println(output42.get(
            new GroupKey("B", "USD")));
        // Summary[count=1, total=7.50]

        // Run mới độc lập trên cùng dữ liệu:
        RunSpec spec43 = new RunSpec(
            "daily-payments", "run-43", "payments-s42",
            "policy-v1", "report-v2");
        Run run43 = new Run(spec43);
        run43.beginAttempt(spec43);
        ledger.commit("run-43", aggregate(sourceSnapshot));
        run43.markCompleted(ledger);

        System.out.println(ledger.committedRunCount()); // 2
        // Hai kết quả tính, KHÔNG phải doanh thu cộng đôi.
    }
}
~~~

### 9.1. Điều mẫu Java chứng minh

- Attempt 1 và 2 có **cùng `runId=run-42`**, nhưng attempt ID khác.
- Nếu ghi lại **đúng cùng kết quả** vào ledger, `run-42` chỉ có một mục committed.
- Ghi nội dung khác cho cùng run sẽ ném lỗi **conflict**.
- New run `run-43` tạo mục committed khác, dù input giống.
- Dedup theo `eventId` chỉ tính một lần bản `e-2`.
- Nhóm A = 15.00, B = 7.50; không cộng hai kết quả của hai run.

### 9.2. Những điều mã chưa làm

`OutputLedger` là `HashMap` trong RAM, **không tồn tại sau khi JVM crash thật**. “Mô phỏng” chỉ bỏ qua một lời gọi trong cùng tiến trình để minh họa logic; hệ thống sản xuất phải lưu `RunSpec`, trạng thái, transaction IDs và output manifest **bền vững**, sau restart nạp lại và đối chiếu.

`HashMap.putIfAbsent` **không phải** transaction cross-JVM; khi hai worker chạy đồng thời, cần unique constraint, compare-and-swap, lock/lease hoặc fencing ở nơi commit. `markCompleted` trong ví dụ chỉ kiểm tra có output, còn production phải xác nhận **đầy đủ partition, đúng snapshot/policy và các đầu ra bắt buộc**.

### 9.3. Stream API để đối soát kết quả

Trong cùng phạm vi lớp `BatchRunRetryExample` sau khi lấy `output42`:

~~~java
long uniqueCount = output42.values().stream()
    .mapToLong(Summary::count)
    .reduce(0L, Math::addExact);

BigDecimal total = output42.values().stream()
    .map(Summary::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);

System.out.println(uniqueCount); // 3
System.out.println(total);       // 22.50
~~~

Kết quả đúng về số học **không chứng minh** output đã ghi bền vững. Với nhiều currency, phải đối soát riêng theo currency thay vì cộng các đơn vị tiền khác nhau.

## 10. Retry trên nhiều partition và stage

Một batch lớn có thể chia snapshot thành 4 partition:

~~~text
run-42 / AGGREGATE
  p0: input 0..999      output part-0 committed
  p1: input 1000..1999  output part-1 committed
  p2: input 2000..2999  attempt-1 failed
  p3: input 3000..3999  output part-3 committed
~~~

Nếu checkpoint đáng tin, retry p2 **trong cùng run** rồi công bố bộ part p0/p1/p2/p3. Không được chọn đồng thời cả hai output p2 từ hai attempt nếu chúng biểu diễn cùng phạm vi.

### 10.1. Chứng cứ cần lưu theo partition

- `runId`, `stageId`, `partitionId`, source range.
- `snapshotId`, `policyVersion`, checkpoint/state schema version.
- `attemptId` đã ghi candidate output.
- `outputPartRef`, row count, checksum, transaction/manifest ID.
- `lastDurablePosition` và trạng thái commit.
- Fencing generation để tránh stale worker ghi muộn.

Nếu 3/4 partition xong, stage **chưa hoàn tất**. Coordinator chỉ được publish khi có đủ các part bắt buộc, không overlap/missing range và đạt đối soát.

### 10.2. Đổi partition plan có thể không an toàn

Attempt 1 chia lô 1.000 record, attempt 2 dùng 500. Điều này có thể thay ranh giới output. Nếu checkpoint gắn theo **partition ranges cũ**, phải giữ plan hoặc thiết kế retry có thể chứng minh từng record/partial được áp dụng một lần. Không thể chỉ đổi `batchSize` rồi tái sử dụng mọi checkpoint theo chỉ số batch.

### 10.3. Stale worker và fencing token

Một task attempt 1 mất kết nối nhưng vẫn tiếp tục chạy; coordinator cấp p2 cho attempt 2. Khi attempt 1 trở lại, nó có thể ghi output cũ. **AttemptId khác nhau tự nó không ngăn được race**.

Cần cơ chế owner lease/fencing generation, conditional commit hoặc staging riêng theo attempt và chọn winner có transaction. Worker cũ sau khi mất quyền phải bị từ chối ở bước commit.

## 11. Lỗi ở đâu thì khôi phục thế nào?

| Thời điểm lỗi | Điều có thể đã xảy ra | Hành động cùng run |
| --- | --- | --- |
| Trước khi đọc | Chưa có tác dụng phụ | Attempt mới |
| Đọc xong, chỉ tính trong RAM | State tạm có thể mất | Resume/tính lại |
| File staging mới ghi một phần | Candidate chưa đầy đủ | Bỏ qua/đọc và xác minh file dở |
| Transaction rollback đã xác nhận | Chưa commit transaction | Retry an toàn theo transaction |
| Request timeout | Có thể đã commit | Tra transaction/unique key trước retry |
| Sink commit xong, checkpoint chưa ghi | Source có thể phát lại | Reconcile + idempotency |
| Manifest publish, run status chưa đổi | Output có thể đã có hiệu lực | Xác minh manifest, hoàn tất metadata |
| Một partition lỗi | Output toàn job chưa đủ | Retry partition lỗi |
| Attempt cũ ghi sau attempt mới | Có thể chồng output | Reject bằng fencing/conditional write |
| Snapshot nguồn thay đổi | Input không còn giống | Dừng retry, phục hồi snapshot hoặc run mới |
| Policy thay đổi | Tính cùng run có thể ra kết quả khác | Run mới với policyVersion mới |
| Run cũ đã COMPLETED | Kết quả cần được bảo toàn | Rerun/backfill thành run độc lập |

### 11.1. Phân loại lỗi

- **Transient:** timeout, throttling, kết nối, deadlock — thường retry có backoff/giới hạn.
- **Data contract:** thiếu khóa, sai schema, cùng eventId khác payload — quarantine hoặc sửa nguồn.
- **RunSpec mismatch:** chính sách/snapshot đổi — không retry cùng run.
- **Commit ambiguous:** tra cứu thực trạng đã commit.
- **Resource exhaustion:** điều chỉnh concurrency, queue, batching trong giới hạn semantic contract.

Không tạo run mới mỗi lần gặp một timeout; điều đó có thể che một lỗi nguồn/sink dai dẳng và làm phát sinh nhiều bản output cùng kỳ.

## 12. Lưu metadata bằng database và quản lý publish

Một schema logic có thể gồm:

~~~sql
CREATE TABLE batch_run (
    run_id VARCHAR(120) PRIMARY KEY,
    job_id VARCHAR(120) NOT NULL,
    snapshot_id VARCHAR(200) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    output_version VARCHAR(120) NOT NULL,
    status VARCHAR(40) NOT NULL,
    fencing_version BIGINT NOT NULL
);

CREATE TABLE batch_attempt (
    run_id VARCHAR(120) NOT NULL,
    attempt_no BIGINT NOT NULL,
    status VARCHAR(40) NOT NULL,
    PRIMARY KEY (run_id, attempt_no)
);

CREATE TABLE report_result (
    run_id VARCHAR(120) NOT NULL,
    customer_id VARCHAR(120) NOT NULL,
    currency VARCHAR(12) NOT NULL,
    event_count BIGINT NOT NULL,
    total_amount DECIMAL(28,2) NOT NULL,
    PRIMARY KEY (run_id, customer_id, currency)
);
~~~

Câu lệnh minh họa, chưa có đầy đủ khóa ngoại, transaction, chỉ mục và logic publication. Tạo run mới bằng **INSERT runId mới**. Retry cùng run thì đọc metadata cũ, xác minh spec và tạo **attempt record mới**.

### 12.1. Conditional update

~~~sql
UPDATE batch_run
SET status = 'COMPLETED',
    fencing_version = fencing_version + 1
WHERE run_id = :run_id
  AND status = 'COMMITTING'
  AND fencing_version = :expected_version;
~~~

Cần kiểm tra số hàng được cập nhật; 0 nghĩa run status hoặc generation đã thay. **Câu SQL này không tự chứng minh output durable**; caller phải xác minh manifest và các đầu ra trước khi chuyển status.

### 12.2. Quan hệ giữa run cũ và run mới

Có thể ghi:

~~~text
run-43:
  parentRunId = run-42
  reason = CORRECTION
  inputSnapshotId = payments-s43
  processingPolicyVersion = revenue-v2
  replacesOutputVersion = report-v1
  proposedOutputVersion = report-v2
  publicationStatus = PENDING_APPROVAL
~~~

Một lần chạy đối chiếu có thể để `reason=VERIFY` và không publish. Một backfill có thể đề xuất `report-v2` nhưng cần phê duyệt/đối soát trước khi đổi con trỏ current. **Tái sử dụng cache/partial** từ run cũ có thể hợp lệ nếu chứng minh cùng input/policy và lineage; nhưng không được coi việc tái sử dụng artifact là tái sử dụng run identity.

## 13. Batch, streaming, CDC và side effects

### 13.1. Full snapshot khác incremental delta

New run trên snapshot `s43` có thể tính **đầy đủ 25.00 USD**. Một job incremental chỉ đọc event mới có thể tạo **delta +2.50 USD** nếu source chứng minh không có sửa/xóa khác. Phải định nghĩa rõ input là snapshot hay changelog.

Nếu có UPDATE/DELETE, có thể cần retract old contribution rồi apply new contribution theo entity key; không coi kết quả full recompute là một sự kiện cộng thêm.

### 13.2. Backfill song song với live streaming

Khi backfill đọc lịch sử mà live consumer vẫn xử lý sự kiện mới:

- Khóa cutoff/snapshot + CDC position nhất quán.
- Dùng output version riêng cho backfill, không ghi đè live state một cách mù quáng.
- Có rule publish/cutover sau khi bắt kịp source position.
- Chống trùng business event giữa backfill và live.
- Dùng transaction/version guard nếu hai luồng có thể cùng sửa projection.

Streaming job chạy liên tục có thể ở `RUNNING` rất lâu; retry offset hoặc khôi phục checkpoint **không đồng nghĩa tạo một run báo cáo mới**. Micro-batch ID và event-time watermark cũng không phải `runId` hoặc `eventId`.

### 13.3. Bút toán và thanh toán

Tạo `run-43` không cho phép charge cùng `eventId` lần nữa. Event-level idempotency phải bảo vệ side effect có ý nghĩa tiền tệ, còn run-level idempotency bảo vệ **bộ kết quả tính toán**. Hai lớp có mục đích khác nhau và đều cần khi pipeline phát sinh business action.

## 14. Metric, lineage và đối soát giữa các attempt

| Chỉ số / thuộc tính | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `job_id`, `run_id` | Run | Danh tính lần xử lý |
| `attempt_id`, `task_attempt_id` | Attempt | Lần thử nào phát sinh lỗi |
| `run_status`, `attempt_status` | Riêng từng cấp | Không nhầm run lỗi với attempt lỗi |
| `snapshot_id`, `policy_version` | Run | Có cùng hợp đồng khi retry không |
| `output_version`, `manifest_id` | Run/output | Bộ kết quả nào đã commit |
| `committed_partitions`, `pending_partitions` | Stage | Đã đủ partition chưa |
| `source_occurrences`, `unique_events`, `duplicates` | Dữ liệu | Phân loại nguồn theo run |
| `commit_unknown_count` | Sink | Cần kiểm tra kết quả timeout |
| `stale_attempt_rejected` | Coordinator | Fencing hoạt động ra sao |
| `retry_attempt_count`, `retry_delay` | Vận hành | Chi phí phục hồi |
| `reconciliation_mismatch` | Run | Độ đúng của kết quả |
| `publish_conflict`, `superseded_run` | Publication | Quản lý phiên bản báo cáo |

Không dùng `eventId` hay `customerId` làm metric label cho mọi record: cardinality và dữ liệu nhạy cảm có thể làm hệ giám sát quá tải. Lineage chi tiết nên nằm trong kho audit có quyền truy cập phù hợp.

### 14.1. Đối soát số lượng không nhân theo attempt

Với ví dụ bốn occurrence:

\[
N_{\mathrm{source}}=N_{\mathrm{unique}}+N_{\mathrm{duplicate}}=3+1=4.
\]

Nếu mỗi unique event thuộc đúng một nhóm:

\[
N_{\mathrm{unique}}=\sum_{g}count(g)=2+1=3.
\]

Theo USD:

\[
\sum_{\mathrm{unique}} amount
=\sum_g total(g)=15.00+7.50=22.50.
\]

Attempt 1 và 2 có thể **mỗi attempt đọc 4 occurrence**, nhưng unique committed events của run vẫn là **3**, không phải 6. Metric `processing_attempts` được phép tăng khi retry; metric `logical_events_committed` không được tăng theo số lần thử.

### 14.2. Điều kiện hoàn thành run

Một run `COMPLETED` cần có:

1. Snapshot và policy đã được xác định.
2. Mọi stage/partition bắt buộc có output hoàn tất.
3. Manifest/transaction ghi bền vững với checksum/count đúng.
4. Audit, quarantine và ngoại lệ được giải quyết theo ngưỡng hợp đồng.
5. Tổng hợp số record và giá trị nghiệp vụ khớp nguồn logic.
6. Không còn commit ambiguous chưa được kiểm chứng.
7. Publication status được quản lý riêng nếu bước publish cần phê duyệt.

## 15. Ma trận kiểm thử và fault injection

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Tạo run đầu tiên | Có runId, snapshot, policy, attempt-1 |
| T02 | Retry run chưa hoàn tất | Giữ runId, tăng attemptId |
| T03 | Retry nhưng đổi snapshot | Từ chối RunSpec mismatch |
| T04 | Retry nhưng đổi policy/rounding | Từ chối, tạo run mới |
| T05 | Fail trước khi đọc | Có thể retry cùng run |
| T06 | Fail sau khi tính trong RAM | Có thể replay/tính lại |
| T07 | File staging ghi dở | Không công bố part dở |
| T08 | Sink đã commit, status còn RUNNING | Reconcile rồi hoàn tất |
| T09 | Sink timeout chưa biết commit | Kiểm tra ledger/unique key trước retry |
| T10 | Ghi cùng result vào runId cũ | Idempotent |
| T11 | Ghi result khác vào runId cũ | Conflict, không ghi đè |
| T12 | p2 lỗi, p0/p1/p3 đã commit | Retry p2, chưa COMPLETED |
| T13 | Attempt cũ ghi sau attempt mới | Fencing từ chối |
| T14 | Đổi batch size giữa attempt | Không đổi event identity hoặc output đúng |
| T15 | Duplicate event ở hai batch | Dedup xuyên batch |
| T16 | New run cùng snapshot | Hai output run, không double count doanh thu |
| T17 | New snapshot thêm 2.50 | Replacement 25.00, không cộng 25.00 vào 22.50 |
| T18 | New run đổi policy | Có version và đối soát |
| T19 | New run đã tính xong nhưng chưa publish | Current report không đổi |
| T20 | Hai run cạnh tranh publish | Conditional publish, không overwrite sai |
| T21 | Backfill và live xử lý cùng event | Event-level idempotency |
| T22 | Tệp đầu vào bị thay nội dung | Digest/snapshot mismatch |
| T23 | JDBC partial commit | Rollback/reconcile theo contract |
| T24 | Restart JVM thật sau commit | Recovery từ durable ledger/state |
| T25 | Mẫu bốn occurrence | Unique=3, duplicate=1, USD=22.50 |
| T26 | Hai attempt đọc cùng bốn occurrence | Chỉ một bộ output committed cho run |
| T27 | Input invalid/conflict | Quarantine và điều kiện hoàn thành rõ |
| T28 | Hủy run khi còn staging files | Không publish output dở |
| T29 | Retry run đã COMPLETED | Từ chối hoặc workflow new run có audit |
| T30 | Recompute nhiều partition | Bằng kết quả chuẩn trên cùng snapshot |

### 15.1. Kiểm thử máy trạng thái

Nên kiểm thử thêm:

- Không trực tiếp chuyển `CREATED → COMPLETED` khi chưa có manifest.
- Attempt lỗi không nhất thiết làm run `FAILED` nếu còn retry hợp lệ.
- Không cho thay input spec của run đang thực thi.
- Không cho stale worker commit sau khi mất quyền.
- Lặp lại sự kiện `COMMIT_SUCCEEDED` không publish hai lần.
- Run mới không kế thừa `COMPLETED` hoặc checkpoint cũ một cách mù quáng.

## 16. Bài tập thực hành: khôi phục batch 12 triệu giao dịch

Một job `daily-revenue` xử lý **12 triệu bản ghi** từ file lịch sử và một ranh giới CDC đã cố định, tính doanh thu theo `(customerId,currency,businessDate)` rồi ghi ra database và object storage.

Run đang xử lý:

~~~text
jobId: daily-revenue
runId: r-100
snapshotId: payments-2026-11-29-s100
policyVersion: revenue-v1
outputVersion: report-2026-11-29-v1
partitions: 20
~~~

Tại phút thứ 12, stage WRITE đã commit 18/20 partition; worker p19 nhận timeout rồi crash trước khi coordinator ghi status.

**Yêu cầu:**

1. Xác định `runId`, `attemptId`, `partitionId` và các trường checkpoint.
2. Giải thích vì sao nên retry p19 trong **r-100**, không lập tức tạo r-101.
3. Cần bằng chứng gì để giữ 18 output part đã commit?
4. Nếu p19 timeout nhưng thực tế đã ghi, phục hồi thế nào để không ghi trùng?
5. Đề xuất staging riêng theo attempt và manifest cuối theo run.
6. Xác định khi nào `r-100` được đánh dấu `COMPLETED`.
7. Ngày hôm sau nguồn thay đổi, tạo r-101 với snapshot s101: phân biệt full replacement và delta.
8. Nếu r-101 là backfill đổi rounding policy, thiết kế báo cáo so sánh và publish có kiểm soát.
9. Thử cố ý đổi partition plan giữa attempt 1 và 2; đánh giá có thể resume hay phải thiết kế lại.
10. Tạo dashboard gồm commit status theo partition, attempt failures, output manifest và reconciliation.

**Gợi ý giải:** giữ run identity r-100; ghi task attempt mới cho partition thất bại; tra manifest/transaction trước khi retry; chỉ công bố khi đủ 20/20 partition và khớp đối soát. Run r-101 là thực thể khác, có provenance và output version riêng. Nếu side effect là charge tiền, phải chống trùng theo eventId xuyên run.

### 16.1. Bài tập mở rộng Java

Từ `BatchRunRetryExample`:

1. Bổ sung `RECOVERING`, `READY_TO_COMMIT` và attempt status.
2. Mô phỏng sink timeout **sau khi** ledger đã ghi map. Đọc lại ledger trước khi retry.
3. Lưu cả RunSpec trong ledger, không chỉ runId.
4. Bổ sung checksum/count/total validation trước `markCompleted`.
5. Thử gọi `beginAttempt` với RunSpec khác: phải bị từ chối.
6. Thử gọi `beginAttempt` sau `COMPLETED`: phải bị từ chối.
7. Tạo run mới cùng source và một con trỏ `publishedRunId` riêng. Chỉ khi được phê duyệt mới đổi con trỏ.
8. Thêm một giao dịch 2.50 USD ở snapshot mới: chứng minh replacement là 25.00 USD.

## 17. Checklist trước khi triển khai

- [ ] Đã phân biệt `jobId`, `runId`, `attemptId`, `stage/partition` và `outputVersion`.
- [ ] RunSpec bất biến: nguồn, snapshot, schema, policy, artifact, timezone và reference data.
- [ ] Retry/resume cùng run không tự tạo sự kiện nghiệp vụ hoặc bộ báo cáo độc lập.
- [ ] New run có danh tính, lịch sử, lý do và output version riêng.
- [ ] Checkpoint/manifest lưu theo stage/partition và source range đáng tin.
- [ ] Có bằng chứng phân biệt READ, COMPUTED, STAGED, COMMITTED và PUBLISHED.
- [ ] Sink có idempotency cấp event và cấp run/partition phù hợp.
- [ ] Có reconciliation cho commit timeout/UNKNOWN và partial success.
- [ ] Có fencing/conditional commit ngăn attempt cũ ghi muộn.
- [ ] Full replacement không bị nhầm với incremental delta.
- [ ] New run không tự động thay current output không có chính sách.
- [ ] Retry policy phân biệt lỗi transient, data contract và RunSpec mismatch.
- [ ] Đã đối soát record count, duplicate, sum/currency và đủ partitions.
- [ ] Có fault injection ở ranh giới trước/sau sink commit và source checkpoint.
- [ ] Có audit/metric/provenance cho run, attempt, snapshot và publish.

**Kết luận:** **Chạy lại cùng run** là tiếp tục hoàn thành một mục tiêu batch đã xác định, giữ nguyên `runId`, snapshot, chính sách và danh tính đầu ra, nhưng có thể thêm attempt. **Tạo run mới** là một phép thực thi độc lập với lịch sử và phiên bản kết quả riêng, kể cả khi đọc lại đúng dữ liệu cũ. Trong DATA_PROCESSING, tách đúng hai trường hợp này giúp sử dụng Java Collections, Stream API, checkpoint, idempotency và manifest mà không mất, nhân đôi hoặc âm thầm ghi đè dữ liệu khi retry, backfill và xử lý phân tán.
