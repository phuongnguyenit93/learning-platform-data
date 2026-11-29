# Cập nhật kết quả dẫn xuất khi dữ liệu nguồn bị điều chỉnh

> **Chương:** Xử lý tăng dần  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **dữ liệu gốc hiện hành**, **sự kiện thay đổi nguồn**, **bảng kết quả dẫn xuất** và **trạng thái phục vụ tính tăng dần**.
2. Mô tả đúng cách xử lý `INSERT`, `UPDATE` và `DELETE` khi tổng hợp theo khóa: **rút đóng góp cũ, thêm đóng góp mới** hoặc tính lại phần bị ảnh hưởng.
3. Phát hiện trường hợp bản sửa thay đổi **khóa nhóm**, trạng thái lọc, thời gian sự kiện hay dữ liệu tham chiếu của phép join.
4. Cài đặt ví dụ Java 17 theo `paymentId`, `version` và tombstone, cập nhật `SUM/COUNT` bằng `BigDecimal`, rồi đối chiếu với cách tính lại từ trạng thái nguồn cuối cùng.
5. Giải thích vì sao `SUM/COUNT` thường hỗ trợ delta thuận lợi, còn `MIN/MAX`, `COUNT(DISTINCT)`, trung vị và top K cần trạng thái hoặc phép tính lại khác.
6. Thiết kế tính nhất quán khi retry, replay, cập nhật sai thứ tự, checkpoint và ghi sink; vận dụng cho batch, streaming theo cửa sổ và hệ phân tán.

## 2. Kết quả dẫn xuất là gì và vì sao bản sửa nguồn gây khó?

Giả sử một hệ thống lưu bản ghi thanh toán hiện hành theo `paymentId`. Báo cáo cần **tổng doanh thu và số giao dịch đã thanh toán theo khách hàng/ngày Việt Nam**. Bảng báo cáo này là **kết quả dẫn xuất** (*derived result*, *materialized aggregate*): nó được tính từ nhiều bản ghi nguồn chứ không phải là nguồn sự thật độc lập.

Khi một khoản thanh toán thay đổi:

- Số tiền `100.00` được sửa thành `90.00`: tổng doanh thu phải **giảm 10.00**, không cộng thêm 90.00.
- Trạng thái `PENDING` chuyển thành `PAID`: giao dịch bắt đầu đóng góp vào `SUM` và `COUNT`.
- Trạng thái `PAID` chuyển thành `CANCELLED` hoặc nguồn gửi lệnh xóa: giao dịch phải **rời khỏi** tập được thống kê, nếu báo cáo chỉ tính bản ghi hiện hành `PAID`.
- `customerId` hoặc `eventTime` được sửa: đóng góp có thể **chuyển sang một nhóm khác**; nhóm cũ phải được điều chỉnh.
- Sự kiện sửa bị phát lại: cùng một revision không được trừ/cộng lần thứ hai.

Một chiến lược đơn giản là tính lại mọi báo cáo từ toàn bộ nguồn sau mỗi lần sửa. Cách này có thể đúng nhưng tốn I/O và CPU với dữ liệu lớn. **Xử lý tăng dần** chỉ cập nhật những khóa hay cửa sổ bị ảnh hưởng, với điều kiện giữ đủ trạng thái và quy tắc để kết quả bằng với một lần tính lại chính xác.

```mermaid
flowchart LR
    C[(CDC / revisions)] --> V["Validate + version gate"]
    V --> S[("Current rows by paymentId")]
    S --> B["Lấy before image"]
    B --> R["Rút đóng góp cũ"]
    V --> A["Lấy after image"]
    A --> N["Thêm đóng góp mới"]
    R --> M["Cập nhật nhóm chịu ảnh hưởng"]
    N --> M
    M --> O[(Materialized report / sink)]
    V -->|Bản lỗi hoặc xung đột| Q[(Quarantine)]
```

**Chú ý:** sơ đồ mô tả hai phép điều chỉnh logic. Trong triển khai thực tế, chúng phải được thực hiện theo một đơn vị cập nhật có tính nguyên tử hoặc có cơ chế khôi phục; không được để sink nhìn thấy trạng thái đã trừ nhưng chưa cộng nếu hợp đồng đòi một phiên bản tổng hợp nhất quán.

## 3. Phân biệt bản ghi trùng, bản cập nhật và bản sửa

Ba trường hợp có thể cùng chứa một `paymentId` nhưng có ý nghĩa khác nhau:

| Tình huống | Ví dụ | Hành động đúng |
|---|---|---|
| **Replay / duplicate** | `p-01` version 2, payload giống hệt được gửi lại | Không điều chỉnh tổng lần nữa |
| **Bản cập nhật mới hơn** | `p-01` version 2 thay version 1 | Thay đóng góp version 1 bằng version 2 |
| **Bản cũ đến muộn** | Version 1 đến sau khi đã chấp nhận version 2 | Không ghi đè bản mới hoặc áp dụng delta cũ |
| **Cùng version, payload mâu thuẫn** | Hai bản version 2 có số tiền khác nhau | Báo xung đột, không chọn ngẫu nhiên |
| **Delete/tombstone** | `p-01` version 3 bị xóa | Rút đóng góp version trước; nhớ version xóa để chặn sự kiện cũ |
| **Hai payment khác nhau của cùng order** | `p-01` và `p-02` cùng `orderId` | Không khử trùng theo `orderId` nếu cả hai hợp lệ |

Đơn vị nhận diện ở bài là `paymentId`. `version` tăng đơn điệu **trên từng payment**; một bản mới có dữ liệu sau chỉnh sửa đầy đủ (*full after image*). Nếu hệ thống chỉ gửi `delta = +10` mà không có before image, công thức và yêu cầu dedup thay đổi: phải biết delta nào đã áp dụng, thứ tự của chúng và khả năng phục hồi.

**Dữ liệu hiện hành** không phải “sự kiện xuất hiện sau cùng theo thời điểm nhận”. Một phiên bản cũ có thể đến muộn do mạng, retry hoặc thay đổi partition. Đối với báo cáo ảnh chụp trạng thái hiện tại, cần một tiêu chí version/timestamp có thứ tự và chính sách giải quyết xung đột rõ ràng.

## 4. Hợp đồng của ví dụ: nguồn, khóa, version và phép tính

Trong bài này, báo cáo mô phỏng được chốt như sau:

| Thành phần | Quy tắc |
|---|---|
| Bản ghi nguồn | Một payment hiện hành cho mỗi `paymentId` |
| Thao tác CDC | `UPSERT` chứa toàn bộ trạng thái mới; `DELETE` là tombstone có ID và version |
| Thứ tự phiên bản | `version` nguyên dương, tăng đơn điệu **theo paymentId** |
| Xung đột | Cùng version nhưng payload khác nhau → lỗi cần điều tra |
| Đơn vị tiền | USD; ví dụ dùng `BigDecimal` với chính xác hai chữ số thập phân |
| Trạng thái | `PAID`, `PENDING`, `CANCELLED` |
| Eligibility | Chỉ payment hiện hành có `status == PAID` mới đóng góp |
| Khóa kết quả | `(businessDay, customerId)` |
| Ngày nghiệp vụ | `eventTime` kiểu `Instant` đổi sang `Asia/Ho_Chi_Minh` |
| State nhóm | `Stats(sumUsd, count)`, cộng/trừ chính xác |
| Thiếu/không hợp lệ | Từ chối theo mã lỗi, không tự đặt tiền hoặc timestamp mặc định |
| Sink | Một hàng hiện hành cho mỗi khóa nhóm; nếu `count == 0` thì xóa hàng tổng |
| Kiểm chứng | Kết quả tăng dần phải bằng việc dựng lại từ tập **revision mới nhất** |

Các quy tắc là **hợp đồng minh họa**, không phải mặc định toàn ngành. Nếu dữ liệu nghiệp vụ là sổ cái bất biến, các bút toán điều chỉnh có thể là **giao dịch mới** thay vì sửa/xóa thanh toán trước; khi đó không được áp dụng cùng một mô hình current-row UPSERT mà không xác định lại nguồn sự thật.

## 5. Công thức đúng: rút đóng góp cũ và thêm đóng góp mới

Gọi `g(r)` là khóa nhóm của bản ghi `r`, `eligible(r)` cho biết bản ghi có đóng góp vào báo cáo hay không. Đóng góp của một payment `PAID` là:

\[
\mathrm{contribution}(r)=(\mathrm{amount}(r),1)
\]

và với bản ghi `PENDING`, `CANCELLED` hoặc không tồn tại thì đóng góp là `(0,0)`.

Khi nhận revision mới, cập nhật:

\[
S_{g(old)} \leftarrow S_{g(old)} -
  \mathrm{contribution}(old)
\]

\[
S_{g(new)} \leftarrow S_{g(new)} +
  \mathrm{contribution}(new).
\]

Chỉ thực hiện một trong hai vế nếu bản ghi tương ứng không tồn tại hoặc không thuộc `PAID`. `g(old)` và `g(new)` **có thể khác nhau**. Nếu giống nhau, hai delta có thể gộp:

\[
\Delta \mathrm{sum} = \mathrm{newAmount}-\mathrm{oldAmount},
\qquad
\Delta \mathrm{count}=1-1=0
\]

đối với việc sửa số tiền của payment vẫn thuộc cùng nhóm.

| Thay đổi | Nhóm cũ | Nhóm mới | Điều chỉnh |
|---|---|---|---|
| Insert `PAID 100` | Không có | A | A `+(100,1)` |
| Sửa `PAID 100 → 90`, cùng nhóm | A | A | A `(-10,0)` |
| `PENDING → PAID 50` | Không có đóng góp | A | A `+(50,1)` |
| `PAID → CANCELLED` | A | Không có đóng góp | A `-(100,1)` |
| `PAID 100` chuyển A → B, đồng thời sửa 90 | A | B | A `-(100,1)`; B `+(90,1)` |
| Xóa payment `PAID 100` | A | Không tồn tại | A `-(100,1)` |
| Replay cùng version | Không thay | Không thay | Không điều chỉnh |

Khi nhóm trở thành `count = 0` và `sum = 0`, có thể **xóa khóa nhóm** khỏi bảng dẫn xuất theo hợp đồng. Không nên để một hàng giả `sum=0,count=0` rồi tính `AVG=sum/count`; báo cáo phải quy định rõ cách biểu diễn nhóm không còn thành viên.

### Vì sao phải giữ before image?

Nếu chỉ biết “bản mới `p-01` có giá trị `90`”, không thể xác định cần trừ `100`, `120`, hay trừ ở nhóm khách hàng/ngày nào. Có ba cách nhận before image:

1. Lấy `old` từ **state current-row** đang lưu theo `paymentId`.
2. Nhận cặp sự kiện CDC có `before` và `after` được nguồn bảo đảm thứ tự và tính nguyên tử.
3. Khi không có before đáng tin cậy, tính lại phần kết quả từ nguồn sự thật theo một snapshot được xác định.

Không suy đoán đóng góp cũ từ tổng đã dẫn xuất nếu nhiều payment góp vào cùng nhóm.

## 6. Ví dụ tính tay: số tiền đổi, nhóm đổi, trạng thái đổi rồi xóa

Mỗi event là một revision, có thể đến cùng hoặc khác partition. Sau các cập nhật, trạng thái nguồn mới nhất cho mỗi payment quyết định tổng cuối.

| Bước | Revision nhận | Ý nghĩa |
|---:|---|---|
| 1 | `p-01 v1`: `c-01`, 28/11 VN, `PAID 100.00` | Thêm `(100.00,1)` vào nhóm ngày 28/c-01 |
| 2 | `p-02 v1`: `c-01`, 29/11 VN, `PAID 40.00` | Thêm vào nhóm ngày 29/c-01 |
| 3 | `p-03 v1`: `c-02`, 29/11 VN, `PENDING 70.00` | Không ảnh hưởng báo cáo |
| 4 | `p-01 v2`: cùng khóa, `PAID 90.00` | Rút 100.00, thêm 90.00; giảm 10.00 |
| 5 | `p-02 v2`: sửa khách `c-02`, ngày 28/11, `PAID 50.00` | Rút `(40.00,1)` khỏi 29/c-01; thêm `(50.00,1)` vào 28/c-02 |
| 6 | `p-03 v2`: `PAID 70.00` | Thêm `(70.00,1)` vào nhóm 29/c-02 |
| 7 | `p-03 v3 DELETE` | Rút `(70.00,1)`; nhóm 29/c-02 biến mất |
| 8 | Gửi lại `p-01 v2` giống hệt | Duplicate; không đổi tổng |
| 9 | `p-02 v1` đến lại sau v2 | Stale; không ghi đè phiên bản mới |

Kết quả cuối:

| businessDay | customerId | sumUsd | count |
|---|---|---:|---:|
| `2026-11-28` | `c-01` | 90.00 | 1 |
| `2026-11-28` | `c-02` | 50.00 | 1 |

Doanh thu cuối **140.00**, với **hai** thanh toán hiện hành thuộc `PAID`. Số lượng revision được chấp nhận trong quá trình xử lý không phải số giao dịch cuối: một payment có thể tạo nhiều revision.

## 7. Java 17 hoàn chỉnh: current-row state và phép cập nhật tăng dần

Chương trình dưới đây chỉ dùng Java SE 17. Nó lưu:

- `latestByPaymentId`: revision mới nhất, **kể cả tombstone xóa**, để nhận diện replay/stale.
- `totals`: các nhóm hiện hành với `(sum,count)`.
- `staged`: tối đa những khóa chịu ảnh hưởng trong một lần cập nhật, để kiểm tra phép trừ/cộng **trước khi commit trong bộ nhớ**.

Chương trình chạy với mẫu ở mục 6, kiểm chứng snapshot tăng dần bằng cách **xây lại từ latestByPaymentId**, và so cả với đáp án cố định.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class IncrementalCorrectionExample {
    enum Operation { UPSERT, DELETE }
    enum Status { PAID, PENDING, CANCELLED }
    enum Outcome { APPLIED, DUPLICATE, STALE }

    record Change(
        String paymentId,
        long version,
        Operation operation,
        String customerId,
        Instant eventTime,
        Status status,
        BigDecimal amountUsd
    ) {
        static Change upsert(
                String paymentId, long version,
                String customerId, String isoInstant,
                Status status, String amount) {
            return new Change(
                paymentId, version, Operation.UPSERT,
                customerId, Instant.parse(isoInstant),
                status, new BigDecimal(amount)
            );
        }

        static Change delete(String paymentId, long version) {
            return new Change(
                paymentId, version, Operation.DELETE,
                null, null, null, null
            );
        }
    }

    record ReportKey(LocalDate day, String customerId)
            implements Comparable<ReportKey> {
        @Override
        public int compareTo(ReportKey other) {
            int byDay = day.compareTo(other.day());
            return byDay != 0
                ? byDay
                : customerId.compareTo(other.customerId());
        }
    }

    record Stats(BigDecimal sum, long count) {
        static final Stats ZERO =
            new Stats(new BigDecimal("0.00"), 0);

        Stats adjust(BigDecimal sumDelta, long countDelta) {
            long nextCount = Math.addExact(count, countDelta);
            BigDecimal nextSum = sum.add(sumDelta);
            if (nextCount < 0 || nextSum.signum() < 0
                    || (nextCount == 0 && nextSum.signum() != 0)) {
                throw new IllegalStateException("INVALID_AGGREGATE");
            }
            return new Stats(nextSum, nextCount);
        }
    }

    static final class Ledger {
        private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

        private final Map<String, Change> latestByPaymentId =
            new HashMap<>();
        private final Map<ReportKey, Stats> totals =
            new HashMap<>();

        static void validate(Change change) {
            Objects.requireNonNull(change, "change");
            if (change.paymentId() == null
                    || !change.paymentId().matches("p-[0-9]{2}")
                    || change.version() <= 0
                    || change.operation() == null) {
                throw new IllegalArgumentException("INVALID_ENVELOPE");
            }
            if (change.operation() == Operation.DELETE) {
                if (change.customerId() != null
                        || change.eventTime() != null
                        || change.status() != null
                        || change.amountUsd() != null) {
                    throw new IllegalArgumentException("INVALID_TOMBSTONE");
                }
                return;
            }
            if (change.customerId() == null
                    || !change.customerId().matches("c-[0-9]{2}")
                    || change.eventTime() == null
                    || change.status() == null
                    || change.amountUsd() == null
                    || change.amountUsd().signum() < 0
                    || change.amountUsd().scale() != 2
                    || change.amountUsd().precision() > 14) {
                throw new IllegalArgumentException("INVALID_UPSERT");
            }
        }

        static boolean contributes(Change change) {
            return change != null
                && change.operation() == Operation.UPSERT
                && change.status() == Status.PAID;
        }

        static ReportKey keyOf(Change change) {
            return new ReportKey(
                change.eventTime()
                    .atZone(BUSINESS_ZONE)
                    .toLocalDate(),
                change.customerId()
            );
        }

        private void stageDelta(
                Map<ReportKey, Stats> staged,
                ReportKey key, BigDecimal sumDelta, long countDelta) {
            Stats base = staged.containsKey(key)
                ? staged.get(key)
                : totals.getOrDefault(key, Stats.ZERO);
            staged.put(key, base.adjust(sumDelta, countDelta));
        }

        Outcome apply(Change incoming) {
            validate(incoming);
            Change old = latestByPaymentId.get(incoming.paymentId());

            if (old != null && incoming.version() <= old.version()) {
                if (incoming.version() < old.version()) {
                    return Outcome.STALE;
                }
                if (incoming.equals(old)) {
                    return Outcome.DUPLICATE;
                }
                throw new IllegalStateException("VERSION_CONFLICT");
            }

            // Tính toàn bộ delta cần thiết trước khi đổi các map.
            Map<ReportKey, Stats> staged = new HashMap<>();
            if (contributes(old)) {
                stageDelta(
                    staged, keyOf(old),
                    old.amountUsd().negate(), -1
                );
            }
            if (contributes(incoming)) {
                stageDelta(
                    staged, keyOf(incoming),
                    incoming.amountUsd(), 1
                );
            }

            // Commit bộ nhớ; hệ thống thực cần transaction/checkpoint.
            staged.forEach((key, stats) -> {
                if (stats.count() == 0) {
                    totals.remove(key);
                } else {
                    totals.put(key, stats);
                }
            });
            latestByPaymentId.put(incoming.paymentId(), incoming);
            return Outcome.APPLIED;
        }

        Map<ReportKey, Stats> snapshot() {
            return Map.copyOf(totals);
        }

        // Oracle: tính lại từ các bản ghi hiện hành mới nhất.
        Map<ReportKey, Stats> rebuild() {
            Map<ReportKey, Stats> rebuilt = new HashMap<>();
            for (Change current : latestByPaymentId.values()) {
                if (contributes(current)) {
                    ReportKey key = keyOf(current);
                    rebuilt.merge(
                        key, new Stats(current.amountUsd(), 1),
                        (a, b) -> a.adjust(b.sum(), b.count())
                    );
                }
            }
            return rebuilt;
        }
    }

    static String canonical(Map<ReportKey, Stats> groups) {
        StringBuilder output = new StringBuilder();
        new TreeMap<>(groups).forEach((key, stats) ->
            output.append(key.day()).append("|")
                .append(key.customerId()).append("|")
                .append(stats.sum().toPlainString()).append("|")
                .append(stats.count()).append("\n")
        );
        return output.toString();
    }

    public static void main(String[] args) {
        List<Change> revisions = List.of(
            Change.upsert("p-01", 1, "c-01",
                "2026-11-28T16:55:00Z", Status.PAID, "100.00"),
            Change.upsert("p-02", 1, "c-01",
                "2026-11-28T17:05:00Z", Status.PAID, "40.00"),
            Change.upsert("p-03", 1, "c-02",
                "2026-11-28T18:00:00Z", Status.PENDING, "70.00"),
            Change.upsert("p-01", 2, "c-01",
                "2026-11-28T16:55:00Z", Status.PAID, "90.00"),
            Change.upsert("p-02", 2, "c-02",
                "2026-11-28T16:50:00Z", Status.PAID, "50.00"),
            Change.upsert("p-03", 2, "c-02",
                "2026-11-28T18:00:00Z", Status.PAID, "70.00"),
            Change.delete("p-03", 3),
            Change.upsert("p-01", 2, "c-01",
                "2026-11-28T16:55:00Z", Status.PAID, "90.00"),
            Change.upsert("p-02", 1, "c-01",
                "2026-11-28T17:05:00Z", Status.PAID, "40.00")
        );

        Ledger ledger = new Ledger();
        int applied = 0, duplicate = 0, stale = 0;
        for (Change revision : revisions) {
            switch (ledger.apply(revision)) {
                case APPLIED -> applied++;
                case DUPLICATE -> duplicate++;
                case STALE -> stale++;
            }
        }

        String actual = canonical(ledger.snapshot());
        String expected =
            "2026-11-28|c-01|90.00|1\n"
            + "2026-11-28|c-02|50.00|1\n";

        if (!ledger.snapshot().equals(ledger.rebuild())
                || !actual.equals(expected)) {
            throw new AssertionError("INCREMENTAL_MISMATCH");
        }

        System.out.print(actual);
        System.out.println("Applied=" + applied
            + " Duplicate=" + duplicate + " Stale=" + stale);
        System.out.println("Reconciled=true");
    }
}
```

Đầu ra dự kiến:

```text
2026-11-28|c-01|90.00|1
2026-11-28|c-02|50.00|1
Applied=7 Duplicate=1 Stale=1
Reconciled=true
```

### Điểm cần hiểu trong ví dụ

1. `validate` chạy trước so version, vì dữ liệu lỗi không nên lọt vào state. Nếu phần envelope không parse được, phải có đường lỗi riêng.
2. `latestByPaymentId` giữ cả `DELETE` đã nhận để version thấp hơn **không làm sống lại** bản ghi bị xóa.
3. Khi `UPSERT` mới đến, nếu còn bản cũ `PAID` thì stage delta âm; nếu bản mới `PAID` thì stage delta dương. Hai delta có thể thuộc **hai khóa khác nhau**.
4. `staged` kiểm tra kết quả trước khi cập nhật map thực. Cách này giảm rủi ro trạng thái trung gian trong **một luồng Java**, nhưng **không phải transaction bền vững** nếu tiến trình chết giữa hai lần ghi sink/state store.
5. `Stats.adjust` phát hiện `count < 0`, `sum < 0` và nhóm rỗng còn tổng khác 0 theo hợp đồng tiền không âm; nếu nghiệp vụ cho phép **doanh thu âm** hoặc bút toán hoàn tiền, phải thay quy tắc kiểm tra cho phù hợp.
6. `Map.copyOf` và `TreeMap` giúp lấy snapshot/sắp kết quả một cách xác định; không dùng thứ tự duyệt `HashMap` như thứ tự báo cáo.
7. `rebuild()` là oracle tính lại từ các revision mới nhất; riêng đáp án `expected` được viết cố định để bắt những lỗi chung mà cả hai thuật toán có thể mắc phải.

**Giới hạn phạm vi:** đây là mô hình **current-row UPSERT/DELETE**. Một event chưa đến hoặc một chuỗi change không đầy đủ vẫn có thể khiến “latest state” sai dù chương trình tự đối chiếu thành công. Production cần kiểm soát snapshot ban đầu, nguồn CDC, thứ tự/version và giao thức checkpoint.

## 8. Khi nào không thể cập nhật chỉ bằng cộng/trừ?

Không phải mọi aggregate đều có phép nghịch đảo dễ tính:

| Kết quả dẫn xuất | Khi thêm bản ghi | Khi sửa/xóa bản ghi | Trạng thái cần thêm |
|---|---|---|---|
| `SUM(amount)` | Cộng amount | Trừ amount cũ, cộng amount mới | Đóng góp cũ theo ID; kiểu số chính xác |
| `COUNT(*)` | Cộng 1 | Trừ 1 nếu không còn; sửa cùng nhóm giữ count | Membership và before/after |
| `AVG(amount)` | Cập nhật `(sum,count)` | Trừ/cộng state rồi finalize lại | `sum` + `count`, không chỉ avg |
| `MIN/MAX` | Cập nhật cực trị nếu cần | Nếu xóa/sửa phần tử cực trị, phải tìm ứng viên kế tiếp | Multiset có số lần lặp, ordered index hoặc recompute |
| `COUNT(DISTINCT id)` | Thêm ID chưa xuất hiện | Giảm chỉ khi không còn bản ghi nào giữ ID | `Map<ID, referenceCount>`/set theo nhóm |
| `TOP K` | So với ứng viên hiện tại | Nếu phần tử top bị giảm/xóa, cần biết phần tử thay thế | Ordered state, candidate index hoặc recompute |
| Trung vị/phân vị chính xác | Cập nhật phân bố | Cần duy trì thứ tự/multiset hoặc tính lại | Cấu trúc ordered multiset/index |
| Join-derived totals | Thêm/bớt các cặp join | Phải xử lý thay đổi từ **cả hai phía** | Index quan hệ, fan-out, version tham chiếu |

### MIN/MAX: không biết “người kế tiếp” nếu chỉ lưu một số

Giả sử `MAX = 100` của tập `[70, 90, 100]`. Sau khi xóa bản ghi 100, max mới là 90. Nếu state chỉ có giá trị 100, bạn không thể suy ra 90. Có thể lưu bộ đếm theo giá trị trong một `TreeMap<Value,Count>`, dùng cấu trúc ordered index hoặc đọc lại đúng nhóm bị ảnh hưởng.

### COUNT DISTINCT: số lần tham chiếu quan trọng

Một ID `x` có mặt ở ba bản ghi hợp lệ trong cùng nhóm. Xóa **một** bản ghi chứa `x` không làm count distinct giảm nếu còn hai bản ghi khác. Vì vậy cần reference count, không chỉ duy trì `Set` theo cách xóa ngay ID mỗi khi có một bản ghi `DELETE`.

### AVG: không cập nhật bằng trung bình cũ đơn thuần

Chỉ giữ `avg = 80` mà không biết `count` và `sum` sẽ không đủ để xác định trung bình mới sau khi thêm/xóa một giá trị. Ngay cả khi có công thức cập nhật mean theo count, vẫn phải kiểm soát precision và rounding; tốt hơn là giữ state cơ sở rồi finalize sau mỗi lần đổi.

**Nguyên tắc:** nếu phép dẫn xuất không thể nghịch đảo với state hiện có, hãy bổ sung **index/chi tiết đóng góp** hoặc **tái tính nhóm/cửa sổ chịu ảnh hưởng**, không bịa một delta xấp xỉ khi báo cáo yêu cầu chính xác.

## 9. Khi một thuộc tính nguồn được dùng để join bị sửa

Nguồn kết quả dẫn xuất có thể phụ thuộc **nhiều bảng**. Ví dụ đơn hàng được join với `customers` để lấy `region`, sau đó nhóm tổng doanh thu theo vùng:

```text
payments(customerId, amount)
    JOIN customers(customerId, region)
    → groupBy(region) → sum(amount)
```

Nếu `customers[c-01].region` đổi từ `HN` sang `HCM`, tất cả thanh toán hiện hành thuộc `c-01` có thể phải chuyển **đóng góp từ nhóm HN sang HCM** — dù không payment nào thay đổi. Chỉ lắng nghe CDC của `payments` sẽ làm báo cáo sai.

Các cách xử lý:

1. Duy trì **reverse index** từ `customerId` tới các payment/aggregate bị ảnh hưởng, để phát lại điều chỉnh có chọn lọc.
2. Tính/tổng hợp trước **theo customerId**, rồi có lớp dẫn xuất theo region; khi region thay đổi, di chuyển tổng tương ứng theo khách hàng, nếu phù hợp với nghiệp vụ.
3. Tái tính toàn bộ những vùng/khách hàng bị ảnh hưởng từ snapshot chuẩn.
4. Nếu báo cáo là **region tại thời điểm thanh toán**, sử dụng bảng hiệu lực `validFrom/validTo` hoặc temporal join; đổi vùng hiện tại không nhất thiết được phép thay đổi lịch sử.

`INNER JOIN`, `LEFT JOIN` và quan hệ một-nhiều có cardinality khác nhau. Một bản cập nhật bảng tham chiếu có thể thay đổi số hàng sau join, không chỉ thay một giá trị hiển thị. Vì thế phải đối soát số bản ghi và các khóa join, không chỉ so tổng chung.

## 10. CDC: after-only, before/after, delete và thứ tự sự kiện

Hệ nguồn có thể phát thay đổi ở các dạng khác nhau:

| Dạng thay đổi | Dữ liệu sự kiện | Yêu cầu để cập nhật kết quả |
|---|---|---|
| Full snapshot row | Trạng thái mới nhất tại một thời điểm | So với state bản cũ hoặc xây lại báo cáo |
| After-only `UPSERT` | Bản mới có ID/version đầy đủ | Giữ bản cũ theo ID để rút đóng góp |
| `UPDATE_BEFORE` và `UPDATE_AFTER` | Cặp trước/sau | Ghép đúng cặp/transaction rồi áp delta nhất quán |
| `DELETE`/tombstone | ID/version cho biết bản ghi không còn | Tra state cũ, rút đóng góp, giữ thông tin version xóa |
| Delta event | “Tăng/giảm amount thêm X” | Áp đúng một lần theo event ID và thứ tự; không thể giả định là after image |
| Bản sửa trên nguồn lịch sử | Chỉnh dữ liệu đã được tổng hợp vào kỳ cũ | Reopen/backfill hoặc phát correction theo chính sách đóng kỳ |

### Snapshot ban đầu cộng với CDC liên tục

Một cách thường dùng để khởi tạo materialized view:

```text
Snapshot nhất quán tại vị trí CDC L
       ↓
Xây current state và aggregate từ snapshot
       ↓
Tiếp tục áp những thay đổi sau L theo đúng thứ tự/version
```

Điểm khó là **không bỏ sót hoặc nhân đôi thay đổi ở ranh giới snapshot–CDC**. Cần cơ chế snapshot nhất quán và vị trí đọc phù hợp nguồn (log sequence/offset hoặc một giao thức tương đương). Không tự lấy timestamp hệ thống lúc bắt đầu copy file làm ranh giới an toàn cho mọi database.

### Tombstone không thể xóa metadata version quá sớm

Trong ví dụ, xóa `p-03 v3` vẫn giữ một bản record tombstone trong `latestByPaymentId`. Nếu xóa luôn cả dấu vết và sau đó nhận lại `p-03 v2`, hệ thống có thể coi đây là bản ghi mới và cộng lại 70.00. Nếu cần TTL tombstone để kiểm soát state, phải liên kết với bảo đảm **không có replay cũ ngoài khoảng giữ**, hoặc với cơ chế nguồn/phiên bản khác đủ để chặn hồi sinh.

## 11. Sự kiện đến sai thứ tự và cùng version

Giả sử nguồn phát:

```text
p-01 v1: PAID 100
p-01 v2: PAID 90
```

Do retry hoặc các đường vận chuyển, worker có thể gặp `v2` trước `v1`. Với mô hình **full after image**, nếu `v2` được nhận làm trạng thái hiện hành và sau đó `v1` bị bỏ theo version, snapshot cuối vẫn phản ánh `v2`. Nhưng nếu sink đòi tái hiện **mọi trạng thái trung gian** và thứ tự thay đổi, việc bỏ `v1` có thể không được phép: cần sắp theo sequence hoặc buffer.

Trường hợp hai event đều ghi `version=2` nhưng amount khác nhau là xung đột dữ liệu. Không dùng thời điểm nhận để ngẫu nhiên chọn bản thắng; hoặc chọn một tie-break đã công bố rõ, hoặc đưa vào quarantine và không thay đổi state.

Nếu version là timestamp có thể trùng, không chắc tăng đơn điệu, cần xác định thêm:

- Sequence từ nguồn hoặc số thứ tự commit.
- Thứ tự giữa các thay đổi cùng transaction.
- Phân vùng bảo đảm thứ tự theo khóa hay không.
- Sự kiện tạo lại ID sau xóa có được dùng version cũ hay phải có generation mới.
- Chính sách phát lại khi nhiều processor cùng xử lý một khóa.

**Không đồng nhất** `eventTime` (thời điểm nghiệp vụ) với `version/commitSequence` (thứ tự cập nhật nguồn). Một payment có thể được sửa hôm nay nhưng vẫn thuộc ngày nghiệp vụ của tuần trước.

## 12. Cập nhật cửa sổ thời gian khi nguồn bị sửa

Với streaming theo event time, kết quả dẫn xuất có thể là `(customerId, windowStart, windowEnd) → (sum,count)`. Khi `eventTime` bị sửa, bản ghi có thể chuyển từ cửa sổ A sang cửa sổ B.

Ví dụ:

```text
Trước: p-01 PAID 100, eventTime = 10:04:59
Sau:   p-01 PAID 100, eventTime = 10:05:01
Window tumbling 5 phút:
  A = [10:00, 10:05)
  B = [10:05, 10:10)
```

Cập nhật đúng: A `-(100,1)` và B `+(100,1)`. Nếu chỉ thêm vào B mà không trừ A, tổng hai cửa sổ sai. Nếu chỉ sửa trường timestamp trên bản ghi hiện hành nhưng không chỉnh materialized windows, số liệu lịch sử cũng sai.

### Đóng cửa sổ, watermark và late corrections

Một cửa sổ đã phát kết quả có thể nhận bản chỉnh sửa muộn:

- **Cho phép cập nhật:** ghi phiên bản mới của cửa sổ bằng upsert/changelog/retraction, giữ state đủ lâu.
- **Cửa sổ đã khóa sổ:** phát correction sang một kỳ điều chỉnh hoặc backfill đã được phê duyệt.
- **Ngoài độ trễ cho phép:** chuyển sự kiện vào sink lỗi/đối soát, đo đếm rõ; không làm mất âm thầm.

`Watermark` biểu diễn mức tiến độ event-time theo cơ chế engine, **không tự quyết định** liệu một correction nghiệp vụ đã đóng kỳ có được ghi lại hay không. Phải chốt riêng chính sách `allowed lateness`, TTL state, version sink và cách xử lý late event.

Với **sliding window**, một payment có thể đóng góp vào nhiều cửa sổ; bản sửa phải rút/thêm ở **tất cả** cửa sổ liên quan. Với session windows, thay đổi event time có thể nối hoặc tách session — có khi cần tái tính toàn bộ session chịu ảnh hưởng.

## 13. Batch tăng dần: chỉ tính lại phần bị ảnh hưởng

Không phải hệ thống nào cũng có stream CDC liên tục. Một job batch hằng ngày có thể nhận:

- File delta chứa ID mới, ID bị sửa và ID bị xóa.
- Snapshot `current` mới và cũ để tính thay đổi.
- Danh sách partition/ngày/khách hàng cần reprocess.

Một quy trình batch có thể là:

1. Đóng băng **snapshot nguồn cũ** và **snapshot nguồn mới** theo các ID cần so.
2. Tính tập khóa nhóm cũ và mới của các bản ghi thay đổi.
3. Rút đóng góp cũ, thêm đóng góp mới, hoặc tính lại **chỉ những nhóm bị ảnh hưởng**.
4. Xuất bản một phiên bản báo cáo mới theo transaction/batch commit.
5. Đối soát danh sách thay đổi, count, sum và snapshot mới.

Nếu một payment chuyển từ `day=D1` sang `day=D2`, phải đánh dấu **cả D1 và D2** cần tính lại. Nếu chỉ chọn partition ngày mới, báo cáo ngày cũ vẫn giữ khoản tiền đã chuyển đi.

**So snapshot** bằng `updated_at > lastRunTime` không phải lúc nào cũng đủ: clock có thể không đồng bộ, timestamp có thể bị ghi lùi hoặc các thay đổi được ghi vào khoảng thời gian trùng ranh giới. Nên ưu tiên change sequence/CDC token hoặc một cơ chế xác nhận phạm vi thay đổi an toàn. Khi dùng high-water mark theo thời gian, cần chính sách khoảng overlap và dedup có kiểm soát.

## 14. Tính nhất quán khi cập nhật state và sink

Một cập nhật nghiệp vụ có thể cần ghi:

1. `latestByPaymentId[p-01] = revision mới`.
2. Xóa hoặc cập nhật nhóm báo cáo cũ.
3. Thêm hoặc cập nhật nhóm báo cáo mới.
4. Ghi tiến độ nguồn/checkpoint.

Nếu bốn phần này lưu ở nhiều hệ thống khác nhau, một lỗi giữa chừng có thể để lại trạng thái **một nửa cũ, một nửa mới**. Vì vậy phải lựa chọn giao thức nhất quán phù hợp:

| Phương án | Cách tiếp cận | Hạn chế |
|---|---|---|
| Một transaction trong cùng database | Cập nhật current row, nhóm dẫn xuất, offset/commit trong transaction | Yêu cầu dữ liệu trong cùng phạm vi giao dịch |
| Checkpoint cùng state store của streaming engine | Khôi phục operator state và source position nhất quán | Sink ngoài phải có giao thức tương thích |
| Idempotent upsert theo khóa+version | Ghi **trạng thái cuối** của nhóm, không cộng delta lặp không kiểm soát | Phải ngăn snapshot cũ ghi đè snapshot mới |
| Transactional outbox | Cập nhật nguồn và sự kiện thay đổi trong một transaction, sau đó relay | Cần consumer idempotent và giám sát relay |
| Rebuild/backfill định kỳ | Tính lại từ nguồn sự thật để sửa drift | Có chi phí I/O, thời gian và cần version báo cáo |

### Retry của một delta không tự an toàn

Một operation kiểu `UPDATE total = total + 90` thực hiện hai lần sẽ cộng 180, dù input chỉ có một correction. Cần idempotency key theo revision/partial, transaction hoặc khả năng ghi lại **absolute total** dựa trên state đã xác định.

Với upsert snapshot:

```text
(customerId, day, revision) → absolute sum/count
```

Consumer phải kiểm tra version để tránh trường hợp **kết quả cũ đến sau** ghi đè kết quả mới. Nếu một group được cập nhật bởi nhiều payment khác nhau, `payment.version` không phải là version tổng thể của cả group; cần sequence/epoch của materialization hoặc một cơ chế serialize update theo key.

**Exactly-once** không thể khẳng định chỉ vì `apply()` trong Java trả `DUPLICATE` cho cùng event. Nó còn phụ thuộc offset, snapshot, transaction sink, retry của producer, partition lại và khả năng khôi phục sau crash.

## 15. Phân tán: khóa state, re-partition và thay đổi nhiều nhóm

Để tránh hai worker đồng thời thay đổi cùng current-row state, một mô hình thường định tuyến thay đổi theo `paymentId`, trong khi bảng tổng nhóm được phân vùng theo `(businessDay,customerId)`. Bản sửa làm đổi khách hàng hoặc ngày có thể cần điều chỉnh **hai nhóm ở hai worker khác nhau**:

```mermaid
flowchart TD
    C[(CDC payment revisions)] --> P["Keyed state theo paymentId"]
    P --> B["Rút before: -amount / -1"]
    P --> A["Thêm after: +amount / +1"]
    B --> SH["Repartition delta theo group key"]
    A --> SH
    SH --> G["Aggregate state theo day + customer"]
    G --> O[(Upsert báo cáo + version)]
```

Một cách làm là phát hai delta có ID khác nhau nhưng cùng `revisionId` và `side=BEFORE/AFTER`, rồi định tuyến mỗi delta đến worker của nhóm tương ứng. Consumer cần áp đúng một lần **từng delta**, và báo cáo/sink phải tránh quan sát phiên bản không nhất quán nếu hai delta đến lệch nhau.

**Thứ tự theo paymentId không đồng nghĩa với thứ tự theo group key.** Nhóm có thể nhận delta của nhiều payment với tốc độ khác nhau; nếu phép gộp là cộng `BigDecimal` chính xác, thứ tự cộng không đổi giá trị số nhưng version/atomic publication vẫn cần quản lý. Nếu phép tổng hợp có logic “last wins”, thứ tự trở thành dữ kiện bắt buộc.

**Skew:** nhóm rất lớn có thể nhận nhiều delta, gây nóng một task. Có thể dùng partial aggregation theo shard rồi merge, nhưng khi retract/change key phải biết partial nào đang sở hữu đóng góp và làm sao đối soát sau rescale/retry.

**Backpressure:** không thả vô hạn delta cập nhật vào queue nếu sink chậm. Giới hạn buffer, số event đang chờ, số khóa state và tần suất checkpoint. Nếu coalesce nhiều revision liên tiếp của một payment thành một bản mới nhất, chỉ làm vậy khi hợp đồng cho phép bỏ trạng thái trung gian và không có downstream cần từng event điều chỉnh.

## 16. Bảo vệ tính đúng trước dữ liệu bị điều chỉnh ngoài dự kiến

Những trường hợp cần quyết định chính sách trước:

| Trường hợp | Rủi ro | Biện pháp |
|---|---|---|
| Thay đổi ID chính | Không thể tìm before theo khóa cũ | Mô hình hóa xóa ID cũ + tạo ID mới, có liên kết/audit |
| Cùng version, payload khác | State phụ thuộc thứ tự nhận | Báo xung đột và không cập nhật tùy tiện |
| DELETE không biết before | Không biết nhóm cần trừ | Tra state cũ hoặc tính lại phạm vi chịu ảnh hưởng |
| Correction đổi timezone/ngày | Khoản tiền vẫn nằm ở nhóm cũ | Rút old key, thêm new key |
| Correction đổi currency | Trộn USD/VND sai ý nghĩa | Giữ currency trong khóa và chuyển đóng góp đúng đơn vị |
| Correction đổi khóa join | Nhóm theo dimension sai | Recompute các bản ghi/cặp join bị ảnh hưởng |
| Reference data đổi độc lập | Báo cáo derived không được cập nhật | Theo dõi CDC của cả bảng tham chiếu |
| State TTL xóa version quá sớm | Replay cũ làm sống lại bản đã xóa | Bảo đảm replay horizon hoặc giữ metadata bền vững |
| Dữ liệu sửa sau đóng kỳ | Báo cáo lịch sử thay đổi không kiểm soát | Chính sách reopen/backfill/correction version |
| Update đến song song trên cùng khóa | Lost update hoặc áp version đảo | Serialize per key, compare-and-set/transaction |
| Áp lại cùng partial sau retry | SUM/COUNT nhân đôi | Idempotency key, transactional commit hoặc absolute upsert |

### Giá trị âm và hoàn tiền

Trong ví dụ, `amountUsd >= 0` và các trạng thái nói rõ khoản thanh toán hiện hành có được tính hay không; `Stats.sum >= 0` là một bất biến tương ứng. Nếu hệ thống có hoàn tiền hoặc điều chỉnh âm, hãy xác định xem đó là:

- Sửa giá trị của một payment cũ,
- Bút toán `refund` riêng, hoặc
- Một event retraction trỏ về payment trước.

Không tự đưa mọi giá trị âm vào cùng báo cáo `PAID` nếu chưa rõ định nghĩa **gross revenue**, **net revenue** và số lượng giao dịch. Khi báo cáo cho phép tổng âm, cần bỏ hoặc thay bất biến “sum không âm” trong ví dụ, nhưng vẫn phải kiểm soát việc trừ hai lần và trạng thái count.

## 17. Đối soát: từ current rows đến materialized groups

Cách đối soát mạnh nhất cho mô hình current-row là có thể khẳng định:

\[
\operatorname{MaterializedGroups}(\mathrm{latestSource})
=\operatorname{RebuildFromCurrentRows}(\mathrm{latestSource}).
\]

Ở đây vế trái là state được cập nhật tăng dần, vế phải được tính lại độc lập từ các **revision đang hiệu lực** sau khi áp version/deletion policy. So theo từng khóa nhóm, không chỉ tổng toàn cục.

### Các bất biến cần kiểm tra

1. **Một revision hiệu lực/ID:** chỉ bản có version mới nhất được nhận làm current-row; tombstone là trạng thái hiện hành không đóng góp.
2. **Đúng tập đóng góp:** mọi current-row `PAID` xuất hiện đúng một lần trong state kết quả; `PENDING/CANCELLED/DELETE` không xuất hiện.
3. **Bảo toàn giá trị:** tổng số tiền mỗi nhóm bằng tổng các payment hiện hành trong nhóm đó.
4. **Bảo toàn count:** count mỗi nhóm bằng số payment hiện hành `PAID` trong nhóm.
5. **Không còn nhóm rỗng giả:** nhóm không có payment hợp lệ được xóa hoặc biểu diễn theo hợp đồng.
6. **Độc lập replay:** áp cùng một revision lần nữa không làm đổi state.
7. **Không hồi sinh bản cũ:** revision thấp hơn hoặc tombstone cũ không ghi đè bản mới.
8. **Độc lập thứ tự giữa các ID:** khi mỗi payment có version tăng và full after image, snapshot cuối giống nhau sau khi nhận đủ latest revision của mọi ID, miễn là mọi update được áp theo chính sách xung đột thống nhất.
9. **Tính nhất quán output:** snapshot xuất có cùng rule/version, thứ tự khóa, scale/encoding; nếu cho phép eventual consistency phải công bố thời điểm chốt.

### Đối soát số lượng phải phân biệt revision với payment

Trong ví dụ có **9 revision nhận vào**:

```text
revisionsRead      = 9
revisionsApplied   = 7
revisionsDuplicate = 1
revisionsStale     = 1
currentPaymentIds  = 3      (p-03 hiện là tombstone)
activePaidPayments = 2      (p-01, p-02)
groups             = 2
```

Không dùng `revisionsApplied=7` để so `sum(count)=2` vì **mỗi lần sửa một payment có thể thay đóng góp nhiều lần**. Quan hệ cần so là `sum(currentGroupCounts) == số current-row đủ điều kiện`, không phải số message CDC đã đọc.

### Theo dõi độ lệch với lần tính lại

Một quá trình đối soát định kỳ có thể lấy snapshot nhất quán, tính lại kết quả cho một tập khóa/ngày, rồi so với materialized state:

| Chỉ số | Ý nghĩa |
|---|---|
| `cdc_messages_read`, `applied`, `duplicates`, `stale`, `conflicts` | Tình trạng nguồn và version gate |
| `groups_changed`, `before_deltas`, `after_deltas` | Mức cập nhật state |
| `current_paid_count`, `sum_group_counts` | Đối chiếu số payment hiệu lực |
| `rebuild_mismatch_count` | Số khóa có chênh lệch giữa rebuild và incremental |
| `reconciliation_lag` | Khoảng cách giữa snapshot nguồn và bản dẫn xuất |
| `checkpoint_age`, `sink_commit_failures` | Rủi ro khôi phục/commit |
| `late_corrections`, `reopened_windows` | Số liệu sửa sau thời điểm phát báo cáo |
| `state_size_bytes`, `queue_depth`, `processing_latency` | Áp lực bộ nhớ, điều tiết tải và thời gian |

Đối với sai lệch, lưu `paymentId/revisionId`, khóa nhóm cũ/mới, rule version, nguồn snapshot/offset và mã lỗi. Tránh ghi thông tin nhạy cảm của khách hàng vào log công khai.

## 18. Bộ kiểm thử đề xuất

| Ca kiểm thử | Input | Kết quả đúng |
|---|---|---|
| Insert `PAID` | Không có → `PAID 100` | Thêm `(100,1)` |
| Update amount cùng nhóm | `PAID 100 → 90` | Tổng giảm 10; count không đổi |
| Update status | `PENDING → PAID 70` | Tổng +70, count +1 |
| Chuyển khỏi `PAID` | `PAID → CANCELLED` | Trừ đóng góp cũ |
| Thay customerId | `c-01 → c-02` | Rút nhóm cũ, thêm nhóm mới |
| Thay eventTime qua nửa đêm VN | 16:55Z → 17:05Z | Chuyển ngày 28 sang 29 |
| DELETE payment `PAID` | Bản hiệu lực → tombstone | Rút đóng góp; giữ version xóa |
| DELETE bản `PENDING` | Không đóng góp → tombstone | Không đổi totals; cập nhật current state |
| Replay cùng version, cùng payload | `v2` hai lần | Chỉ lần đầu điều chỉnh |
| Stale đến sau revision mới | `v2` rồi `v1` | `v1` không ghi đè |
| Cùng version khác payload | `v2 amount=90` và `v2 amount=95` | Báo xung đột |
| Delete rồi replay UPSERT cũ | `v3 DELETE` rồi `v2 UPSERT` | Không hồi sinh |
| Nhiều update cùng một key | Các payment khác nhau thay đổi đồng thời | Không lost update |
| Correction làm count về 0 | Xóa payment cuối của nhóm | Xóa nhóm/không chia trung bình 0 |
| Cập nhật nguồn tham chiếu join | Customer đổi region | Báo cáo theo region điều chỉnh đúng |
| Partial/delta gửi lặp sau checkpoint lỗi | Cùng revision tái phát | Không cộng/trừ lặp |
| Window đã đóng nhận correction | Event được sửa muộn | Theo policy reopen/correction/reject, không âm thầm bỏ |
| Đảo thứ tự revision khác ID | Các luồng độc lập | Snapshot cuối khớp rebuild khi đầy đủ version |
| Bản ghi không hợp lệ | Amount sai scale, missing key | Không đổi state, báo lỗi |

Để kiểm chứng nhiều trường hợp hơn, sinh tập dữ liệu nhỏ có version tăng và các hành động `UPSERT/DELETE`, lưu **oracle current-map** độc lập, rồi so kết quả của thuật toán tăng dần với phép dựng lại. Thử chia chuỗi thay đổi thành các lô khác nhau, replay một số revision và đổi thứ tự nhận giữa các payment khác nhau; nhớ giữ các giả định về version và xung đột.

## 19. Quy trình thiết kế cập nhật tăng dần trong thực tế

1. **Định nghĩa nguồn sự thật:** current-row, event log bất biến hay sổ cái giao dịch? Quyết định `UPDATE/DELETE` là thao tác hợp lệ hay phải dùng bút toán điều chỉnh mới.
2. **Định nghĩa output dẫn xuất:** khóa nhóm, giá trị, thời gian, phạm vi cửa sổ, bản ghi đủ điều kiện và thứ tự xuất.
3. **Chốt giao thức thay đổi:** full after image, before/after, delta, delete, ID và version/commit sequence. Xử lý conflict, replay và late arrival.
4. **Lưu trạng thái cần thiết:** before image theo ID, membership nhóm, partial state, reverse index cho join; chọn TTL theo replay horizon.
5. **Thiết kế phép điều chỉnh:** rút old contribution và thêm new contribution; với aggregate không invertible, index hoặc tính lại đúng nhóm chịu ảnh hưởng.
6. **Bảo vệ tính nhất quán:** khóa theo ID, transaction/checkpoint, idempotency của delta, version của sink và xuất báo cáo có kiểm soát.
7. **Xác định chính sách thời gian:** event time, timezone, cửa sổ, watermark, allowed lateness và kỳ đã khóa sổ.
8. **Đối soát độc lập:** rebuild từ snapshot hiện hành, so từng nhóm, count, sum và log lỗi; lưu metadata rule/schema/reference version.
9. **Đo hiệu quả:** số nhóm chịu ảnh hưởng mỗi correction, CPU, I/O, state size, checkpoint cost, lag và tỷ lệ cần backfill.

Một phương án tăng dần đáng tin cậy không chỉ cập nhật nhanh: nó phải trả lời được **“đóng góp cũ nằm ở đâu, revision nào được công nhận, nhóm nào đổi và làm sao chứng minh kết quả cuối đúng?”**.

## 20. Bài tập vận dụng

**Bài 1 — Tính delta bằng tay.** Payment `p-10` ban đầu `PAID 200.00` của `c-01` ngày 28/11. Bản sửa đổi amount thành 175.00, customer thành `c-02` và ngày sang 29/11. Hãy nêu mọi delta `(sum,count)` phải ghi cho nhóm cũ và mới. Nếu nhóm cũ chỉ có payment đó, cần làm gì với hàng kết quả cũ?

**Bài 2 — Kiểm thử Java 17.** Mở rộng `IncrementalCorrectionExample` để tạo 1.000 payment với revision tăng dần, có một số tombstone và thay đổi ngày/khách hàng. Mỗi lần áp revision, so `snapshot()` với `rebuild()`. Thử gửi bản duplicate, stale và conflict, xác nhận chỉ conflict ném lỗi.

**Bài 3 — COUNT(DISTINCT).** Nhiều giao dịch cùng `customerId` tham chiếu cùng `promotionCode`. Thiết kế state để đếm promotion code phân biệt theo ngày; khi xóa một giao dịch, khi nào được giảm count distinct? Giải thích vì sao một `Set` đơn giản không có bộ đếm tham chiếu có thể sai.

**Bài 4 — Join dữ liệu tham chiếu.** Báo cáo tổng doanh thu `PAID` theo `customer.region`. Khách `c-01` chuyển từ `HN` sang `HCM` nhưng không payment nào đổi. Đề xuất reverse index hoặc aggregate theo khách hàng trước, rồi mô tả delta chuyển giữa hai vùng. So sánh báo cáo theo vùng hiện tại và theo vùng tại thời điểm mua.

**Bài 5 — Streaming và cửa sổ.** `p-01` thuộc cửa sổ `[10:00,10:05)`, bản sửa chuyển sang `[10:05,10:10)` sau khi cửa sổ đầu đã phát. Thiết kế xử lý theo watermark, allowed lateness, TTL, upsert/retraction và chính sách “khóa sổ” nếu sửa đến rất muộn.

**Bài 6 — Khôi phục sau lỗi.** Worker đã cập nhật tổng của nhóm A nhưng chưa cập nhật nhóm B và chưa ghi checkpoint. Hãy mô tả vì sao có thể xuất hiện sai lệch, rồi thiết kế cơ chế atomic commit, transactional outbox hoặc replay idempotent để giữ kết quả nhất quán sau restart.

**Bài 7 — Batch tăng dần.** Hai snapshot khác nhau ở 300 payment trong tổng 10 triệu payment. Thiết kế cách tìm đúng phạm vi thay đổi, lấy before/after, đánh dấu mọi khóa cũ/mới và tái tính cục bộ. Nêu cách xác minh không bỏ sót correction ở ranh giới watermark/high-water mark.

### Ghi nhớ

**Khi dữ liệu nguồn bị điều chỉnh, cập nhật kết quả dẫn xuất phải thay thế đóng góp cũ bằng đóng góp mới — không chỉ cộng bản sửa vào tổng hiện có.** Giữ before image hoặc có cách tái tính, quản lý version/tombstone để chặn replay và out-of-order, xử lý cả khóa nhóm cũ và mới, đồng thời bảo vệ state/sink bằng checkpoint và idempotency. Kết quả tăng dần chỉ đáng tin khi có thể đối soát với phép xây lại từ nguồn hiện hành theo cùng hợp đồng số liệu, thời gian và phiên bản.
