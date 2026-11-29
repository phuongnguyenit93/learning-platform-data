# Lập hướng dẫn chạy bù, đối soát và xử lý bản ghi lỗi

> **Chương: Quan sát và vận hành — module `DATA_PROCESSING`.** Sau khi triển khai một pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections hoặc Stream API, công việc vẫn chưa kết thúc. Hệ thống còn phải xử lý dữ liệu đến muộn, sự cố đọc/ghi, checkpoint không nhất quán, lỗi quy tắc và bản ghi sai cấu trúc. Bài này xây dựng **runbook**: hướng dẫn có thể thực thi và kiểm chứng để chạy bù (*backfill/replay*), đối soát (*reconciliation*) và xử lý bản ghi lỗi. Các nguyên tắc áp dụng cho batch, streaming và xử lý phân tán, có lưu ý riêng về state, window, backpressure, retry và độ tin cậy của kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt chạy bù dữ liệu thiếu, phát lại sự kiện, tính lại toàn bộ và sửa kết quả đã công bố.
2. Viết hướng dẫn vận hành gồm **điều kiện bắt đầu, người chịu trách nhiệm, phạm vi, lệnh thực hiện, điểm dừng, bằng chứng và tiêu chí hoàn tất**.
3. Chốt cùng mốc dữ liệu, cùng quy tắc và cùng ngữ nghĩa nghiệp vụ để đối soát full recomputation với incremental processing.
4. Phân loại lỗi tạm thời với bản ghi hỏng (*poison record*), chuyển vào vùng cách ly/DLQ, sửa nguyên nhân rồi phát lại an toàn.
5. Thiết kế dashboard, alert và diễn tập cho backlog, thời gian phục hồi, đối soát, dữ liệu bị loại, checkpoint và sink.

## 2. Ba hoạt động liên quan nhưng khác mục tiêu

| Hoạt động | Khi nào thực hiện | Mục tiêu đạt được | Rủi ro lớn nhất |
| --- | --- | --- | --- |
| **Chạy bù** (*backfill*) | Thiếu một khoảng dữ liệu; sửa rule lịch sử; luồng tạm ngưng | Tạo kết quả đúng cho phạm vi cần bù | Ghi trùng, ghi đè, thiếu state, quá tải sink |
| **Đối soát** (*reconciliation*) | Sau chạy bù, triển khai rule, sự cố hoặc theo lịch | Chứng minh đầu ra phù hợp nguồn và hợp đồng | So hai mốc khác nhau, bỏ qua sai lệch theo khóa |
| **Xử lý bản ghi lỗi** (*error handling*) | Parser/schema/validation/lookup hoặc sink báo lỗi | Cách ly dữ liệu lỗi, giữ khả năng truy vết và xử lý lại | Mất dữ liệu, retry vô hạn, lộ dữ liệu nhạy cảm |

**Chạy bù** không phải chỉ là “chạy lại job”. Trước khi làm phải xác định điều gì bị thiếu hoặc sai, mốc input cần dùng, state có cần xây lại hay không, kết quả phải ghi ở đâu và người dùng sẽ nhìn thấy phiên bản nào. **Đối soát** không chỉ là so tổng số dòng; cần kiểm tra theo khóa, cửa sổ và phiên bản. **Bản ghi lỗi** không tự biến mất khi chuyển sang DLQ: nó vẫn là một khoản nợ dữ liệu cần người chịu trách nhiệm và tiêu chí đóng xử lý.

## 3. Tình huống thực hành: doanh thu theo khách hàng và ngày

Một pipeline nhận sự kiện thanh toán với các trường:

```text
eventId, customerId, eventTime, amountCents, status, schemaVersion
```

Luồng logic: đọc dữ liệu → kiểm tra schema → chuẩn hóa `customerId` → lọc `status=PAID` và tiền hợp lệ → chống trùng theo `eventId` → nhóm theo `(customerId, UTC-day)` → tổng hợp `amountCents` → ghi kết quả có version vào sink.

```mermaid
flowchart LR
    A[(Source / event log)] --> B[Parse + validate]
    B -->|Hợp lệ| C[Normalize / deduplicate]
    B -->|Dữ liệu lỗi| Q[(Quarantine / DLQ)]
    C --> D[Group + window + aggregate]
    D --> S[(Candidate sink)]
    S --> R[Reconcile theo mốc]
    R -->|PASS| P[Publish version]
    R -->|FAIL| I[Điều tra / chạy lại]
    Q --> T[Phân loại + sửa dữ liệu]
    T -->|Được duyệt replay| A
```

Ví dụ đầu vào của một batch (các bản ghi thuộc cùng ngày UTC):

| Dòng | `eventId` | `customerId` | `amountCents` | `status` | Xử lý dự kiến |
| --- | --- | --- | ---: | --- | --- |
| 1 | `e-01` | ` a ` | 1.200 | PAID | Chuẩn hóa khóa thành A, cộng 1.200 |
| 2 | `e-02` | `A` | 300 | PAID | Cộng 300 |
| 3 | `e-02` | `A` | 300 | PAID | Phát lại đúng nội dung, bỏ tác dụng trùng |
| 4 | `e-03` | `b` | 800 | PAID | Cộng 800 cho B |
| 5 | `e-04` | `A` | 500 | PENDING | Hợp lệ nhưng không cộng doanh thu |
| 6 | `e-05` | `B` | `abc` | PAID | Sai định dạng tiền, đưa vào vùng cách ly |

Với dữ liệu hợp lệ và **chưa xử lý lại dòng 6**, kết quả tính tay: `A = 1.500 cent`, `B = 800 cent`. Batch có **6 dòng đọc**, **5 dòng parse hợp lệ**, **4 eventId hợp lệ duy nhất**, **1 bản ghi phát lại** và **1 bản ghi lỗi dữ liệu**. Trong bốn event hợp lệ duy nhất, ba event `PAID` đóng góp vào tổng, một event `PENDING` không đóng góp. Phải ghi rõ mẫu số của từng metric, nếu không những con số “đã xử lý” dễ gây hiểu nhầm.

Nếu sau đó sửa dòng 6 thành số tiền hợp lệ nhưng dùng lại `eventId=e-05`, kết quả mới phụ thuộc quy tắc sửa dữ liệu và phiên bản đầu vào; phải **đối soát trên cùng tập dữ liệu đã được phê duyệt**, không tự đổi kết quả mong đợi mà không ghi lý do.

## 4. Cấu trúc runbook nên có

Một runbook hữu dụng phải cho người trực vận hành biết **khi nào làm, làm gì, vì sao và dừng ở đâu**. Nên dùng mẫu cố định:

| Trường | Nội dung cần điền |
| --- | --- |
| Mã runbook / version | Ví dụ `DP-OPS-BACKFILL-01`, người sở hữu, ngày cập nhật |
| Triệu chứng / trigger | Khoảng dữ liệu thiếu, mismatch, lag cao, lỗi schema, alert cụ thể |
| Tác động | Tenant/dataset, bảng/consumer, thời gian sự kiện, số record dự kiến |
| Quyền và phê duyệt | Ai được chạy, ai duyệt, ai đối soát, ai công bố kết quả |
| Phạm vi nguồn | Snapshot ID, manifest/checksum hoặc vector offset theo partition |
| Quy tắc và state | Phiên bản schema/rule/code, watermark/late policy, checkpoint/state tương ứng |
| Đích ghi | Candidate path/table/version, idempotency key, publish pointer hiện tại |
| Điều kiện bắt đầu | Nguồn còn dữ liệu, quota đủ, backup/rollback sẵn, người liên quan được thông báo |
| Các bước thực hiện | Dry-run, chạy từng lô, monitor, đối soát, phê duyệt, publish |
| Điểm dừng / rollback | Khi nào pause/cancel; bản cũ nào có thể khôi phục |
| Tiêu chí hoàn tất | Mốc xử lý, sai lệch cho phép, DLQ, số liệu và audit đã xác nhận |
| Bằng chứng | `operationId`, log, manifest, checkpoint, report đối soát, approval |

Các lệnh và tên tool trong tài liệu vận hành phải tương ứng với hệ thống **đang chạy thật**. Không nên viết lệnh xóa checkpoint hoặc truncate sink như một bước mặc định. Nếu môi trường chưa có công cụ chạy bù, mô tả **hợp đồng API/CLI dự kiến** rồi xác minh cách triển khai trước khi đưa vào runbook production.

## 5. Runbook chạy bù: từ phát hiện đến kết quả ứng viên

### 5.1. Bước 0 — Khoanh vùng sự cố và chọn chiến lược

Trước khi thao tác, xác nhận:

- Mất sự kiện đầu vào, bỏ sót khi filter, xử lý sai quy tắc, lỗi join, sai cửa sổ hay chỉ **sink chưa hiển thị** kết quả đã có?
- Nguồn còn khả năng replay đến đâu (retention), có snapshot nhất quán, CDC log hay file đầu vào bất biến không?
- Cần **catch-up** phần dữ liệu chưa xử lý, **replay** một đoạn log, **rebuild** toàn bộ state hay **recompute** output từ dữ liệu chuẩn?
- Pipeline hiện tại vẫn đang chạy hay sẽ tạm dừng? Có nguy cơ hai job cùng ghi vào một state/sink không?
- Đang sửa dữ liệu thô, quy tắc xử lý, hay cả hai? Những consumer nào bị ảnh hưởng?

| Triệu chứng | Cách ưu tiên xem xét | Vì sao |
| --- | --- | --- |
| Job dừng trước khi commit, checkpoint nhất quán, rule không đổi | Resume từ checkpoint hợp lệ | Tránh tính lại dữ liệu đã hoàn tất |
| Source lưu đủ log, sink có idempotency, state bị mất | Restore state/checkpoint hoặc dựng lại từ mốc nguồn đáng tin cậy | Bảo đảm offset và state tương ứng |
| Rule tổng hợp hoặc join đã thay đổi ý nghĩa | Rebuild/recompute theo rule version mới vào candidate mới | State cũ có thể không tương thích |
| Chỉ một số partition/ngày bị thiếu | Backfill phạm vi hẹp sau xác minh dependency | Giảm tải, giảm vùng có nguy cơ ghi sai |
| Output đã publish sai nhưng nguồn vẫn đúng | Tạo candidate sửa và đổi version có điều kiện | Giữ người đọc trên bản hoàn chỉnh, có thể rollback |

### 5.2. Bước 1 — Chốt phạm vi và mốc nguồn

Một bản kế hoạch có thể biểu diễn như sau (các giá trị chỉ để minh họa, không phải cấu hình hệ thống đang tồn tại):

```yaml
operationId: dp-backfill-20261129-01
tenantId: tenant-a
datasetId: daily-revenue
reason: "Recompute after validation-rule correction"
eventTimeRange: "2026-11-20T00:00:00Z/2026-11-22T00:00:00Z"
sourceSnapshot: source-snapshot-187
sourceOffsets:
  partition-0: 52490
  partition-1: 68770
ruleVersion: revenue-rule-v7
schemaVersion: 3
stateStrategy: rebuild-from-source
candidateTarget: revenue/versions/dp-backfill-20261129-01
expectedActiveVersion: v6
maxParallelism: 4
approvalId: change-review-241
```

**Phân biệt `eventTimeRange` và `sourceOffsets`:** Một sự kiện có event time thuộc ngày cũ vẫn có thể đến ở offset mới. Mốc cắt theo offset phải đảm bảo tập dữ liệu cần đối soát đã đầy đủ theo chính sách late event. Với log nhiều partition, offset phải được ghi **cho từng partition** và quy ước inclusive/exclusive phải thống nhất; không tùy ý dùng một offset toàn cục. Với file batch, ghi danh sách file và checksum; với DB, dùng snapshot hoặc transaction isolation phù hợp.

Chốt thêm digest của rule, schema, mapping, phiên bản bảng lookup, timezone và chính sách cửa sổ. Một câu lệnh “chạy bù ngày hôm qua” là chưa đủ chính xác nếu event-time và processing-time khác nhau.

### 5.3. Bước 2 — Đánh giá tác động và quyền thực hiện

1. Đếm số record, số partition, khóa nhóm, cửa sổ, kích thước state và thời lượng ước lượng.
2. Kiểm tra nguồn còn dữ liệu; giữ lại bản gốc hoặc manifest trong suốt thời gian chạy bù và đối soát.
3. Kiểm tra sức chứa CPU, heap, disk, network, DB connection, tốc độ sink và quota của tenant; không để backfill làm nghẽn luồng online.
4. Xác nhận quyền đọc đúng nguồn, ghi **candidate** đúng namespace, thay đổi checkpoint trong phạm vi job; operator chạy bù không mặc nhiên có quyền publish.
5. Lưu kế hoạch, phê duyệt, danh tính người chạy và thời hạn; nếu điều kiện thay đổi, cần đánh giá lại trước khi chạy.

### 5.4. Bước 3 — Dry-run và chuẩn bị rollback

Chạy một mẫu nhỏ hoặc mô phỏng kế hoạch để xác định phạm vi đọc, số lượng record, rule version, đường dẫn đích và tài nguyên. Dry-run phải tránh tác động vào sink đang được phục vụ. Ghi nhận **phiên bản đang active**, checkpoint hiện tại, health của source/sink, bản sao state/snapshot cần dùng và cách quay lại phiên bản trước.

Khi state dùng cho rule mới khác rule cũ, ưu tiên state namespace mới hoặc rebuild có version. Không dùng cùng một checkpoint của rule cũ mà mặc định nó tương thích với rule mới. Cần kiểm tra test phục hồi và logic chống trùng sau replay.

### 5.5. Bước 4 — Thực thi có điều tiết và theo dõi

Một CLI lý tưởng nên buộc khai báo tường minh tham số quan trọng. Đây là **pseudocommand để mô tả hợp đồng**, không phải lệnh có sẵn trong repository:

```text
dpctl backfill plan --operation-id dp-backfill-20261129-01
dpctl backfill dry-run --operation-id dp-backfill-20261129-01
dpctl backfill start --operation-id dp-backfill-20261129-01
dpctl backfill status --operation-id dp-backfill-20261129-01
dpctl backfill pause --operation-id dp-backfill-20261129-01
```

Trong khi chạy, theo dõi `input_records`, `valid_records`, `duplicate_records`, `error_records`, `output_records`, `source_lag`, `sink_latency`, `retry_count`, `backpressure`, `checkpoint_duration` và các chỉ số JVM. Nếu sink quá tải hoặc backlog tăng ngoài dự kiến, **giảm concurrency/rate** hoặc pause tại điểm an toàn. Chạy lại cùng `operationId` phải dựa trên trạng thái job và idempotency, không tạo một đợt ghi song song trùng đích.

**Điểm dừng bắt buộc:** nguồn hoặc rule khác với kế hoạch đã duyệt; namespace tenant sai; không đủ retention để replay; checkpoint/state không thể khôi phục nhất quán; lỗi sink không có chiến lược retry an toàn; DLQ vượt ngưỡng đã thỏa thuận; hoặc output candidate không thể đối soát. Khi dừng, lưu progress và lý do; không tự tuyên bố thành công chỉ vì process đã kết thúc.

### 5.6. Bước 5 — Đối soát, phê duyệt và công bố

1. Đợi tất cả partition hoàn thành mốc cắt, sink ghi xong và candidate được đóng/publish ở trạng thái có thể đọc nhất quán.
2. Kiểm tra số record đầu vào/hợp lệ/bị loại, uniqueness, trạng thái của DLQ và các bất biến nghiệp vụ.
3. Đối soát candidate với baseline trên **cùng dữ liệu, cùng rule, cùng timezone/watermark, cùng cách xử lý lỗi**.
4. Nếu có lệch, giữ candidate ở trạng thái chưa công bố, điều tra theo khóa/cửa sổ; không âm thầm bỏ qua mismatch chỉ vì tổng toàn hệ thống khớp.
5. Sau khi đạt các cổng kiểm soát và approval, người có quyền publish đổi **con trỏ phiên bản** bằng transaction/CAS hoặc manifest atomic phù hợp với sink. Worker chạy bù chỉ ghi candidate.
6. Theo dõi truy vấn downstream; lưu report, rule digest, input cut, `operationId`, thời điểm và version trước/sau. Nếu cần rollback, đổi con trỏ về bản đã kiểm chứng theo quy trình được ủy quyền.

## 6. Đối soát: chọn một chuẩn so sánh đáng tin cậy

### 6.1. Cùng ngữ nghĩa và cùng điểm quan sát

So sánh chỉ có ý nghĩa khi **full recomputation** và **incremental processing** cùng nhìn thấy tập bản ghi tương đương:

- **Nguồn:** cùng snapshot hoặc vector offset, có quy ước về sự kiện đến muộn.
- **Quy tắc:** cùng normalize/filter/join/group/window, cùng schema, timezone, rounding và version bảng tham chiếu.
- **Dữ liệu lỗi:** cùng chính sách loại/cách ly/sửa, cùng tập record đã xử lý lại.
- **Trạng thái kết quả:** cả hai đã commit và hoàn tất đến mốc; tránh so output tạm với output cuối.
- **Kiểu toán:** doanh thu dùng `long` cent hoặc `BigDecimal` với scale/rounding đã chốt; không dùng so sánh `double` tuyệt đối cho tiền.

```mermaid
flowchart LR
    A[Source cut + rule version] --> B[Full recompute / oracle]
    A --> C[Incremental tới cùng cut]
    B --> D[Canonicalize theo key/window]
    C --> E[Canonicalize theo key/window]
    D --> F[Diff keys + values + counts]
    E --> F
    F -->|0 sai lệch theo policy| G[PASS + report]
    F -->|Có sai lệch| H[FAIL / điều tra]
```

Với CDC/upsert, full recomputation phải dựng **trạng thái mới nhất** của từng bản ghi, không cộng mọi thông điệp thay đổi. Với event append-only, phải tránh tính hai lần event cùng định danh. Với join, có thể đổi cardinality; với window, cần hiểu output provisional/final và allowed lateness.

### 6.2. Đối soát nhiều lớp

| Lớp | Kiểm tra | Có thể phát hiện |
| --- | --- | --- |
| Thông tin mốc | Input cut, rule digest, schema version, watermark | Hai nhánh không so cùng tập dữ liệu |
| Số lượng | Read, parsed, valid, filtered, duplicate, rejected, emitted | Thiếu record, filter quá tay, lỗi parse |
| Định danh | Unique key/event ID, missing/extra key, tombstone | Ghi trùng, bỏ sót, hồi sinh bản xóa |
| Giá trị | Sum/count theo `(customerId, windowStart)` | Sai tổng, sai khóa, sai cửa sổ |
| Toàn vẹn | Manifest/checksum và trạng thái commit/publish | File/batch thiếu, dữ liệu đổi sau khi kiểm tra |
| Nghiệp vụ | Tổng theo ngày, đơn đã hoàn, refund, đối chiếu nguồn | Sai quy tắc dù hai thuật toán cùng mắc lỗi |

Ví dụ báo cáo (mọi số liệu minh họa, đơn vị cent):

| Key `(customerId, UTC-day)` | Baseline | Candidate | Delta | Kết quả |
| --- | ---: | ---: | ---: | --- |
| `(A, 2026-11-20)` | 1.500 | 1.500 | 0 | PASS |
| `(B, 2026-11-20)` | 800 | 1.100 | +300 | FAIL, nghi duplicate hoặc sai source cut |
| `(C, 2026-11-20)` | 0 | 0 | 0 | PASS |

Nếu không có bản ghi hợp lệ cho một key thì **không cần lưu nhóm 0**; nhưng khi so sánh phải định nghĩa rõ `missing key` và `zero value` có tương đương theo hợp đồng hay không. Với báo cáo chứa giá trị âm/credit, không được bỏ nhóm âm như thể lỗi.

### 6.3. Ví dụ Java 17: đối soát map theo khóa

Đoạn dưới nhận hai map **đã được chuẩn hóa về cùng khóa**. Nó dùng `BigInteger` khi tính delta để tránh tràn số nếu hiệu hai giá trị `long` vượt miền biểu diễn của `long`.

```java
package example.processing.ops;

import java.math.BigInteger;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ReconcileTotals {
    private ReconcileTotals() {}

    public record Difference(String key, Long expected, Long actual,
                             BigInteger delta) {}

    // Mỗi map là snapshot bất biến ở cùng cut và cùng rule version.
    // Missing key khác với tổng thực sự bằng 0.
    public static Map<String, Difference> compare(
            Map<String, Long> expected, Map<String, Long> actual) {
        Objects.requireNonNull(expected, "expected");
        Objects.requireNonNull(actual, "actual");

        Set<String> allKeys = new HashSet<>(expected.keySet());
        allKeys.addAll(actual.keySet());
        Map<String, Difference> diff = new HashMap<>();
        for (String key : allKeys) {
            Long left = expected.get(key);
            Long right = actual.get(key);
            if (!Objects.equals(left, right)) {
                BigInteger delta = left == null || right == null
                        ? null
                        : BigInteger.valueOf(right).subtract(
                                BigInteger.valueOf(left));
                diff.put(key, new Difference(key, left, right, delta));
            }
        }
        return Map.copyOf(diff);
    }
}
```

Ví dụ kiểm tra với JUnit 5:

```java
package example.processing.ops;

import static org.junit.jupiter.api.Assertions.*;
import java.math.BigInteger;
import java.util.Map;
import org.junit.jupiter.api.Test;

class ReconcileTotalsTest {
    @Test
    void reportsDifferentValuesAndMissingKeys() {
        var expected = Map.of("A", 1500L, "B", 800L, "C", 0L);
        var actual = Map.of("A", 1500L, "B", 1100L, "D", 0L);

        var diff = ReconcileTotals.compare(expected, actual);
        assertEquals(3, diff.size());
        assertFalse(diff.containsKey("A"));
        assertEquals(BigInteger.valueOf(300), diff.get("B").delta());
        assertNull(diff.get("C").actual()); // key bị thiếu
        assertNull(diff.get("D").expected()); // key thừa
    }

    @Test
    void exactMatchHasNoDifferences() {
        assertTrue(ReconcileTotals.compare(Map.of("A", 1L),
                Map.of("A", 1L)).isEmpty());
    }
}
```

**Phạm vi code:** Đây là bước so map trong bộ nhớ để minh họa, không tự đảm bảo source cut, transaction hoặc sink consistency. Với bảng lớn, không tải mọi key vào RAM; nên đối soát theo partition/bucket, dùng truy vấn tổng hợp hoặc streaming merge join của hai tập đã sắp xếp. Khi dùng checksum để khoanh vùng, cần canonical serialization, thứ tự ổn định và quy tắc biểu diễn `null` nhất quán.

### 6.4. Ngưỡng chấp nhận và quyết định PASS/FAIL

Với tiền nguyên cent và yêu cầu chính xác, **không tự áp dụng tolerance** để bỏ qua một vài cent khác biệt; thông thường mismatch theo khóa phải bằng 0 hoặc có waiver/ngoại lệ nghiệp vụ được phê duyệt rõ ràng. Với metric gần đúng (ví dụ approximate distinct count), chấp nhận sai số chỉ khi thuật toán có hợp đồng error bound và kiểm thử áp dụng cùng giả định. Báo cáo phải hiển thị cả `missing_keys`, `extra_keys`, `mismatched_keys`, `absolute_delta` và các kiểm tra tính đầy đủ, không chỉ một cờ `success`.

## 7. Bản ghi lỗi: phân loại trước khi retry

Không phải lỗi nào cũng có thể tự khắc phục khi thử lại. Phân loại theo **nguồn gốc, khả năng phục hồi và tác động**:

| Nhóm lỗi | Ví dụ | Hành động ưu tiên |
| --- | --- | --- |
| **Transient dependency** | Timeout DB, broker tạm mất kết nối, HTTP 503 | Retry có giới hạn, backoff + jitter, giữ idempotency key |
| **Throttling / capacity** | Sink trả 429, queue đầy, disk gần hết | Giảm rate/concurrency, backpressure, cảnh báo; không retry vô hạn |
| **Data validation** | Thiếu ID, số tiền `abc`, status không hợp đồng | Cách ly record cùng lý do; không retry y nguyên vô hạn |
| **Schema incompatibility** | Trường mới không được parser hiểu | Kiểm tra schema registry/version, nâng parser hoặc migration, rồi replay |
| **Reference / join missing** | Thiếu khóa ở bảng lookup | Chờ dữ liệu tham chiếu theo SLA hoặc cách ly có thời hạn; xác định inner/left join |
| **Poison record** | Nội dung khiến transform luôn ném exception | Cách ly để luồng còn lại tiến lên theo chính sách; điều tra bug/dữ liệu |
| **State/checkpoint corruption** | Restore không giải mã được snapshot | Dừng phạm vi liên quan; restore checkpoint hợp lệ hoặc rebuild từ nguồn |
| **Business conflict** | Cùng `eventId` nhưng payload khác | Không tự chọn một bản; điều tra nguồn hoặc cách xử lý phiên bản |

Chính sách “bỏ qua lỗi để pipeline tiếp tục” có thể khiến báo cáo thiếu mà không có cảnh báo. Ngược lại, một bản ghi lỗi giữ toàn bộ partition đứng yên có thể làm trễ dữ liệu hợp lệ. Cần hợp đồng rõ **fail-fast**, **quarantine**, **retry** hoặc **chờ dữ liệu phụ thuộc** cho từng loại lỗi.

### 7.1. Những thông tin cần có trong record cách ly

Một entry DLQ/quarantine nên lưu **metadata đủ để tái hiện**, không nhất thiết sao chép nguyên dữ liệu nhạy cảm vào log:

```json
{
  "errorId": "dlq-20261129-00017",
  "eventId": "e-05",
  "source": "payments",
  "partition": 1,
  "offset": 68752,
  "eventTime": "2026-11-20T10:15:00Z",
  "schemaVersion": 3,
  "ruleVersion": "revenue-rule-v7",
  "errorCode": "INVALID_AMOUNT",
  "errorStage": "validate",
  "payloadRef": "restricted://quarantine/2026/11/29/dlq-00017",
  "payloadDigest": "sha256:<digest>",
  "attempts": 1,
  "status": "OPEN"
}
```

`payloadRef` trỏ tới kho cách ly có **ACL, mã hóa và retention** riêng; chuỗi URI/digest chỉ minh họa. Không đưa token, mật khẩu, PII hoặc payload thô vào metric labels và log công khai. Kèm `operationId`/trace ID, exception class, thời điểm phát hiện, phiên bản code và worker nếu cần điều tra. Tránh dùng thông báo exception không cấu trúc làm `errorCode` vì khó tổng hợp và có thể chứa dữ liệu nhạy cảm.

### 7.2. Vòng đời một bản ghi lỗi

```mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> RETRYING: Lỗi tạm thời
    RETRYING --> RESOLVED: Xử lý thành công
    RETRYING --> QUARANTINED: Hết retry budget
    DETECTED --> QUARANTINED: Lỗi dữ liệu / poison
    QUARANTINED --> TRIAGED: Người sở hữu phân loại
    TRIAGED --> READY_TO_REPLAY: Đã sửa dữ liệu/rule và duyệt
    TRIAGED --> ACCEPTED_EXCLUSION: Có phê duyệt loại vĩnh viễn
    READY_TO_REPLAY --> REPLAYED: Replay với key/phiên bản xác định
    REPLAYED --> VERIFIED: Đối soát PASS
    REPLAYED --> QUARANTINED: Lại thất bại
    VERIFIED --> RESOLVED
    ACCEPTED_EXCLUSION --> CLOSED_WITH_REASON
    RESOLVED --> [*]
    CLOSED_WITH_REASON --> [*]
```

Quarantine là **trạng thái đang xử lý**, không có nghĩa dữ liệu đã được tính vào kết quả. Việc loại vĩnh viễn phải có người/nhóm có thẩm quyền, lý do và ảnh hưởng nghiệp vụ; báo cáo đối soát cần nêu số record bị loại. Không xóa metadata DLQ ngay sau khi replay thành công nếu còn cần lưu lineage/audit.

### 7.3. Retry với giới hạn rõ ràng

Một chính sách ví dụ cho lỗi mạng: tối đa 5 lần thử, exponential backoff bắt đầu 200 ms, giới hạn delay 10 giây, thêm jitter, tổng thời gian nằm trong SLA của batch/job. Các con số này là **ví dụ**, phải điều chỉnh theo timeout của sink, retention nguồn, tải và SLO thực tế. Retry phải giữ cùng idempotency key và nhận biết kết quả commit có thể không rõ khi timeout; không cộng tổng thêm một lần chỉ vì client không nhận được phản hồi.

Với stream, cần quyết định khi gặp poison record: tạm dừng partition, ghi quarantine có bảo đảm bền vững rồi tiến offset, hay fail cả job. **Không được commit offset trước khi record được xử lý thành công hoặc lưu cách ly bền vững theo hợp đồng**, vì crash giữa chừng có thể làm mất bằng chứng. Với nhiều consumer, chọn cơ chế ghi/commit nhất quán hoặc xử lý phát lại idempotent. Cần kiểm tra hệ thống không lặp vô hạn cùng một record gây log storm và backlog mất kiểm soát.

## 8. Xử lý lại từ DLQ an toàn

Runbook replay DLQ nên có các bước:

1. **Triage:** xác định nhóm lỗi, phạm vi tenant/partition/offset, số lượng và tác động số liệu; tìm nguyên nhân chính.
2. **Sửa nguyên nhân:** sửa bản ghi ở nguồn có version, nâng schema/parser, bổ sung dữ liệu lookup hoặc sửa rule. Không tự sửa payload rồi giữ nguyên metadata giả rằng nó là bản gốc.
3. **Xác định identity:** quy tắc giữ `eventId` gốc hay tạo correction event mới phải được công bố; tránh dùng cùng ID với payload khác mà bộ dedup xử lý sai.
4. **Kiểm tra phạm vi:** xác minh phép replay không vượt quyền tenant, ngày, dataset; chốt input/cut/rule và target.
5. **Replay vào candidate hoặc pipeline đã hỗ trợ cập nhật idempotent:** điều tiết batch size/rate, không đẩy toàn bộ DLQ một lần vào sink đang quá tải.
6. **Đối soát:** xác minh event đã được áp dụng đúng một lần theo hợp đồng; kiểm tra window cũ nếu eventTime đã nằm ngoài watermark.
7. **Đóng record:** ghi kết quả, version, người duyệt, trạng thái final và checksum; chỉ đóng khi đã có bằng chứng xử lý hoặc quyết định loại có phê duyệt.

Với dữ liệu append-only, một correction event cần có ngữ nghĩa delta hoặc supersede rõ ràng. Với CDC/upsert, update/delete phải **thu hồi đóng góp cũ rồi áp dụng mới**; phép cộng lại toàn bộ có thể làm tăng doanh thu sai. Với window đã chốt, cần chính sách sửa output đã công bố (revision/version), không âm thầm ghi lại kết quả mà downstream không biết.

## 9. Quan sát và cảnh báo trong quá trình vận hành

### 9.1. Các metric cần thu thập

| Tín hiệu | Metric minh họa | Cách diễn giải / yêu cầu |
| --- | --- | --- |
| Dữ liệu vào | `records_received_total` | Tổng theo source/job, không gắn `eventId` thành label |
| Đầu ra | `records_emitted_total` | Phân biệt record cuối, update/changelog và event bị filter |
| Dữ liệu lỗi | `records_rejected_total{reason}` | Tách schema/validation/lookup/business; reason có tập giá trị hữu hạn |
| Retry | `retry_attempts_total{cause}` | Tăng đột biến là tín hiệu sự cố phụ thuộc |
| DLQ | `dlq_open_records`, `dlq_oldest_age_seconds` | Cần cảnh báo theo tuổi và tác động dữ liệu, không chỉ số lượng |
| Đối soát | `reconcile_mismatched_keys`, `reconcile_delta_cents` | Kèm cut ID, rule version ở log/report, tránh label quá nhiều giá trị |
| Chạy bù | `backfill_records_processed`, `backfill_remaining_records` | Theo dõi tiến độ và ETA ước lượng theo throughput ổn định |
| Streaming | `source_lag`, `watermark_lag_seconds` | Tách backlog đọc và độ muộn của event time |
| State | `state_bytes`, `open_windows`, `checkpoint_duration_seconds` | Quan sát retention, slow checkpoint và nguy cơ hết bộ nhớ |
| Sink | `sink_errors_total`, `sink_latency_seconds`, `sink_backpressure` | Gắn với lỗi commit, batch và retries |
| JVM/worker | CPU, heap, GC pause, RSS, OOM count | Kiểm tra tác động tài nguyên của backfill và queue |

Tránh cardinality cao trong metric labels: `eventId`, `operationId`, `customerId`, stack trace và URL động nên ở **log/tracing/audit** có bảo vệ, không phải dimension của metric toàn cục. Có thể dùng tập label hữu hạn như `environment`, `pipeline`, `stage`, `errorCode`, `tenantTier` nếu chính sách quan sát cho phép.

### 9.2. Cảnh báo phải dẫn tới hành động

| Trigger minh họa | Điều kiện kiểm tra trước | Hành động đầu tiên |
| --- | --- | --- |
| DLQ oldest age vượt SLA | Phân biệt record mới và tồn đọng cũ | Giao người sở hữu, mở nhóm lỗi và tác động |
| Reconciliation mismatch sau cut đã hoàn tất | Source cut/rule/schema có thật sự giống nhau? | Chặn publish, xuất diff theo khóa |
| Backfill sink lỗi hoặc latency tăng | DB connection, quota, batch size, retry storm | Giảm rate/pause tại checkpoint an toàn |
| Checkpoint thất bại liên tiếp | Storage, size, timeout, state version | Dừng rủi ro commit không nhất quán; khôi phục hợp lệ |
| Watermark đứng yên nhưng input tiếp tục tăng | Late events, partition idle, nguồn lệch thời gian | Kiểm tra từng partition, window/state và chính sách lateness |
| Throughput giảm, GC pause/RSS tăng | Tải/record size, state cardinality, backpressure | Điều tra phân bố tải và memory trước khi tăng worker |

Ngưỡng cụ thể phải lấy từ **SLO, năng lực hệ thống và thời gian phục hồi thực tế**. Không cảnh báo trên mọi DLQ record nếu dữ liệu đầu vào vốn có tỷ lệ lỗi được chấp nhận; thay vào đó dùng tỷ lệ, tuổi, loại lỗi và ảnh hưởng nghiệp vụ. Mọi cảnh báo nên dẫn tới runbook, dashboard, người trực và cách escalation khi vượt thẩm quyền.

## 10. Xử lý các tình huống khó

| Tình huống | Rủi ro | Cách hành động |
| --- | --- | --- |
| Bù lại một ngày đã publish | Người đọc thấy bản cũ và mới trộn lẫn | Ghi candidate bất biến, đối soát, đổi pointer nguyên tử |
| Timeout sau khi sink đã commit | Retry khiến ghi hai lần | Idempotency key/transaction, truy vấn trạng thái commit khi không chắc |
| Checkpoint cũ nhưng rule mới | State không hợp đồng, tổng sai | Rebuild state hoặc migration có kiểm chứng từ nguồn |
| Input cut không chốt, nguồn tiếp tục cập nhật | Full và incremental so hai tập khác nhau | Chốt snapshot/vector offset, đợi cùng cut |
| Tombstone/delete đến muộn | Bản ghi đã xóa xuất hiện trở lại | Giữ version xóa/dedup đủ lâu, kiểm tra replay |
| Poison event giữ partition đứng yên | Lag tăng, ảnh hưởng mọi event sau | Quarantine bền vững hoặc dừng theo policy rồi mới commit offset |
| TTL dedup ngắn hơn cửa sổ replay | Event cũ bị tính lại | Đặt retention theo chính sách replay hoặc idempotency tại sink |
| Bản ghi sửa sau khi đã đối soát | Approval không còn đúng với dữ liệu được publish | Kiểm tra digest/manifest, tạo candidate và phê duyệt lại |
| DB kết quả đối soát lệch do timezone | Cùng event rơi vào ngày khác nhau | Chuẩn hóa `eventTime`, timezone, ranh giới window |
| Chạy bù nhiều partition đồng thời | Hot key, tranh chấp state/sink, mất thứ tự | Giới hạn concurrency, partition theo key, fencing/lease và transaction |

### 10.1. Khi nào nên rollback?

Rollback cần được cân nhắc khi phiên bản vừa công bố gây sai lệch vượt ngưỡng, phá hợp đồng dữ liệu hoặc tạo tác động lớn cho downstream. Việc quay lại `active_version` trước đó thường an toàn hơn sửa từng dòng thủ công khi output được version hóa. Tuy nhiên, rollback ở sink **không thu hồi** những bản export, email hay giao dịch ngoài hệ thống đã dùng bản sai. Runbook phải liệt kê consumer bị tác động, bản sửa/bù cần gửi và cách kiểm chứng sau khắc phục.

### 10.2. Khi nào không được tự động bỏ qua lỗi?

Không tự động bỏ qua khi: thiếu khóa định danh, sai phân quyền tenant, lỗi tính tiền, conflict cùng `eventId` nhưng payload khác, lỗi state/checkpoint hoặc không thể chứng minh data cut. Một tỉ lệ `success` cao không bù được cho những record lỗi làm thay đổi kết quả tài chính hoặc quyền truy cập. Phải có quy tắc phân loại, người có quyền quyết định và dấu vết kiểm toán.

## 11. Báo cáo hoàn tất sau chạy bù và đối soát

Mỗi operation nên tạo một **gói bằng chứng** để người không trực tiếp chạy vẫn xác minh được:

```text
Operation:       dp-backfill-20261129-01
Status:          VERIFIED (hoặc FAILED / PARTIAL / CANCELLED)
Tenant/Dataset:  tenant-a / daily-revenue
Input Cut:       source-snapshot-187 + offsets theo partition
Rule Version:    revenue-rule-v7 (kèm digest)
Output Version:  candidate dp-backfill-20261129-01
Source Counts:   received / parsed / valid / duplicate / quarantined
Sink Counts:     emitted / committed / rejected
Reconciliation:  mismatched_keys / missing_keys / extra_keys / delta
DLQ:             open count, reason, owner, SLA
Execution:       started_at / completed_at / retry_count / checkpoints
Resources:       max CPU / heap / sink latency / backlog
Approval:        request ID, reviewer, publish decision
Publication:     old_version -> new_version (nếu đã publish)
Rollback:        phiên bản và điều kiện quay lại
Evidence:        manifest, checksum, audit, logs, trace, report URI
```

Trạng thái cần có nghĩa rõ ràng: `COMPLETED` ở mức job chỉ có nghĩa worker kết thúc theo giao thức; `VERIFIED` yêu cầu các kiểm tra đối soát đã đạt; `PUBLISHED` yêu cầu phiên bản được đưa vào phục vụ sau phê duyệt. Một job xử lý xong nhưng còn hàng nghìn DLQ record chưa có quyết định phải được ghi rõ **kết quả có loại trừ**, không đánh đồng với dữ liệu đầy đủ.

## 12. Diễn tập runbook và kiểm thử khả năng khôi phục

Trước khi đưa runbook vào vận hành, nên diễn tập trên dữ liệu mô phỏng có oracle tính tay:

1. **Happy path:** backfill một batch nhỏ và đối soát từng khóa, kết quả đúng, không có DLQ.
2. **Replay trùng:** phát lại `e-02` nhiều lần; sink không cộng doanh thu nhiều lần.
3. **Poison record:** bản ghi có `amountCents=abc` được cách ly bền vững, những record tốt tiếp tục theo policy, report phản ánh đúng số thiếu.
4. **Sửa bản ghi lỗi:** bổ sung payload hợp lệ/phiên bản sửa, replay đúng phạm vi và xác nhận output mới; lịch sử lỗi vẫn truy vết được.
5. **Crash trước commit:** restart từ checkpoint/offset tương ứng rồi kiểm tra không mất dữ liệu.
6. **Crash sau sink commit:** replay an toàn với idempotency; không tăng tổng lần hai.
7. **Rule thay đổi:** state cũ bị từ chối hoặc migrate/rebuild đúng, đối soát với full recomputation.
8. **Sự kiện muộn:** window cũ được điều chỉnh hoặc record bị loại theo chính sách đã ghi nhận.
9. **Sink chậm:** rate limiter/backpressure giữ queue và tài nguyên trong giới hạn, operation có thể pause/resume.
10. **Publish/rollback:** chỉ candidate đã đối soát mới được publish, rollback có audit và consumer thấy một version hoàn chỉnh.

Sau diễn tập, đo **RTO** (thời gian phục hồi mong muốn/tối đa theo mục tiêu đã công bố) và **RPO** (mức mất dữ liệu có thể chấp nhận), cùng thời gian bắt kịp backlog, độ chính xác của số liệu và mức ảnh hưởng downstream. Không ghi RPO bằng 0 nếu nguồn không còn giữ dữ liệu hoặc đường commit có thể mất sự kiện. Những con số phải xuất phát từ phép đo và hợp đồng dịch vụ.

## 13. Bài tập vận dụng

**Bài 1 — Viết runbook backfill.** Pipeline báo thiếu doanh thu ngày 20/11 cho tenant A, dữ liệu nguồn còn đủ nhưng sink ghi dở. Viết kế hoạch có mốc nguồn, state strategy, candidate, quota, phê duyệt, metric, điểm dừng, đối soát và publish.

**Bài 2 — Đối soát theo khóa.** Baseline có `A=1500`, `B=800`, candidate có `A=1500`, `B=1100`, `C=0`. Hãy tính mismatch, extra key và delta; giải thích vì sao tổng số key hoặc tổng tiền của tất cả khách hàng không đủ để kết luận đúng.

**Bài 3 — Phân loại lỗi.** Với năm tình huống timeout DB, `amountCents=abc`, thiếu khách hàng trong join, xung đột `eventId` và checkpoint không đọc được, hãy chọn `retry`, `quarantine`, `fail` hoặc `wait`, nêu điều kiện để replay.

**Bài 4 — Phục hồi sau crash.** Source phát lại batch sau khi sink đã commit nhưng offset chưa được ghi. Thiết kế idempotency key, state/offset, và bài kiểm thử chứng minh không cộng doanh thu hai lần.

**Bài 5 — Dữ liệu đến muộn.** Sự kiện lúc `10:04:59.999` đến sau khi cửa sổ `[10:00, 10:05)` đã được công bố. Soạn hướng dẫn xử lý dựa trên watermark/allowed lateness và quy tắc phát hành phiên bản sửa.

## 14. Checklist trước khi đóng một sự cố dữ liệu

- [ ] Xác định nguồn gốc, phạm vi thiếu/sai và người chịu trách nhiệm nghiệp vụ.
- [ ] Nguồn replay, snapshot/vector offset và rule/schema/join version đã được chốt, có thể tái hiện.
- [ ] Runbook có quyền/phê duyệt, quota, dry-run, idempotency, điểm dừng và rollback.
- [ ] State, checkpoint, dedup và late-event/window policy tương thích với backfill.
- [ ] Job ghi vào candidate có version, không để lộ kết quả ghi dở cho người đọc.
- [ ] Đã kiểm tra completeness, duplicate, rejected và đối soát theo từng khóa/cửa sổ.
- [ ] Bản ghi lỗi có error code, owner, thời hạn, trạng thái, đường replay và audit.
- [ ] Retry/backpressure được giới hạn; không có vòng lặp retry vô hạn hoặc queue tăng không kiểm soát.
- [ ] Publish chỉ sau khi đủ điều kiện đối soát/phê duyệt, có bản cũ để rollback khi cần.
- [ ] Dashboard, alert, bằng chứng vận hành và kết quả kiểm tra downstream đã được cập nhật.
- [ ] Đã diễn tập các điểm lỗi chính và đo lại thời gian phục hồi/mức mất dữ liệu thực tế.

**Ghi nhớ:** Runbook tốt cho pipeline dữ liệu kết nối ba việc **chạy bù có kiểm soát → đối soát trên cùng mốc dữ liệu → xử lý dứt điểm bản ghi lỗi**. Thành công phải được chứng minh bằng kết quả theo khóa/cửa sổ, trạng thái source–state–sink nhất quán và dấu vết đủ để một người vận hành khác có thể khôi phục hoặc điều tra lại.
