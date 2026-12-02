# Đối chiếu xử lý tăng dần với kết quả tính lại toàn bộ

## 1. Bài toán thực hành tổng hợp

Trong chương **Thực hành tổng hợp** của module **DATA_PROCESSING**, ta đã có thể thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API. Hệ thống còn phải giải quyết batch, streaming, trạng thái, cửa sổ thời gian, điều tiết tải và xử lý lỗi. Một yêu cầu quan trọng trước khi tin tưởng kết quả sản xuất là **chứng minh xử lý tăng dần không làm lệch kết quả so với tính lại toàn bộ từ dữ liệu nguồn**.

Giả sử báo cáo doanh thu được tính theo danh mục:

- **Tính lại toàn bộ (full recomputation):** đọc một snapshot nguồn, áp dụng mọi quy tắc rồi tính lại tổng doanh thu từ đầu.
- **Xử lý tăng dần (incremental processing):** giữ trạng thái kết quả đã có và chỉ áp dụng phần thay đổi kể từ checkpoint trước.

Hai hướng có thể có chi phí rất khác nhau. Tính lại toàn bộ thường đơn giản hơn về mặt suy luận nhưng tốn I/O và CPU với tập dữ liệu lớn. Xử lý tăng dần tiết kiệm công việc lặp lại nhưng phải quản lý cập nhật, xóa, bản ghi gửi lặp, thứ tự sự kiện, phiên bản dữ liệu tham chiếu và khôi phục trạng thái sau lỗi.

Ví dụ dữ liệu tại thời điểm ban đầu:

| Bản ghi | Danh mục | Số tiền (đơn vị cent) | Đưa vào tổng? |
| --- | --- | ---: | --- |
| A | `food` | 1.000 | Có |
| B | `BOOKS` | 300 | Có |
| C | `food` | 500 | Có |
| D | `food` | -200 | Không, do bộ lọc `amount > 0` |

Kết quả ban đầu là `FOOD=(count=2,sum=1.500)`, `BOOKS=(count=1,sum=300)`.

Sau đó nguồn phát các thay đổi:

1. A được sửa từ 1.000 thành 1.200.
2. B bị xóa.
3. C chuyển nhóm từ FOOD sang TECH, giữ số tiền 500.
4. E được thêm với FOOD=400, rồi được sửa thành 0.
5. D được sửa từ -200 thành 200.
6. Một số sự kiện A/B được gửi lại hoặc đến muộn.

Kết quả cuối mong đợi là **`FOOD=(count=2,sum=1.400)`, `TECH=(count=1,sum=500)`**. Một pipeline chỉ biết cộng thêm số tiền mới sẽ sai vì không trừ đóng góp cũ của A, B, C và E.

**Mục tiêu học tập:** xác định hợp đồng đối chiếu, thiết kế phép cập nhật trạng thái có thể đảo đóng góp cũ, viết chương trình Java 17 so sánh incremental với full recompute tại mỗi mốc, tìm nguyên nhân mismatch và xây dựng quy trình sửa sai mà không gây mất dữ liệu hay công bố kết quả trùng.

## 2. Phát biểu tính chất cần kiểm chứng

Gọi:

- `S_t`: trạng thái nguồn **đúng tại mốc t** (snapshot dữ liệu logic, không phải danh sách các lần nhận).
- `F(S_t, V)`: hàm tính lại toàn bộ từ snapshot `S_t`, dùng bộ quy tắc và dữ liệu tham chiếu phiên bản `V`.
- `I_t`: trạng thái của phép xử lý tăng dần sau khi áp dụng các thay đổi được xác nhận đến cùng mốc `t`.
- `finish(I_t)`: chuyển trạng thái tích lũy thành kết quả nghiệp vụ cần so sánh.

Mệnh đề chính:

```text
finish(I_t) == F(S_t, V)
```

Dấu `==` là **tương đương theo hợp đồng nghiệp vụ**, không nhất thiết cùng thứ tự hàng trong `HashMap` hoặc cùng biểu diễn số thực từng bit.

Để phép so có ý nghĩa, hai nhánh phải dùng cùng:

1. **Phạm vi đầu vào:** snapshot ID, tập partition, high-watermark/offset, transaction sequence hay cutoff phù hợp.
2. **Logic nghiệp vụ:** phiên bản normalize/filter, cách xử lý null, phân loại lỗi, quy tắc làm tròn, múi giờ, cách xác định cửa sổ.
3. **Dữ liệu tham chiếu:** phiên bản của bảng join hoặc chính sách sử dụng snapshot tương ứng.
4. **Đơn vị kết quả:** nhóm theo khóa, cửa sổ, phiên bản đầu ra, số đếm và tổng đúng loại; phân biệt lần công bố với giá trị hiện hành.
5. **Trạng thái nhất quán:** tiến độ đã commit, state store và sink tương ứng với cùng một ranh giới hoàn tất.

Nếu nhánh tăng dần đã xử lý đến offset 200 nhưng bản snapshot để tính lại chỉ chứa dữ liệu đến offset 180, kết quả có thể lệch **dù cả hai thuật toán đều đúng**. Đây là lỗi thiết kế phép đối chiếu, không phải bằng chứng lỗi nghiệp vụ.

```mermaid
flowchart TD
    S["Snapshot S_t và cấu hình V"] --> F["Full recompute F(S_t, V)"]
    S --> C["Change stream / CDC đến cùng cutoff t"]
    C --> I["Áp dụng delta lên state I_t"]
    I --> O["finish(I_t)"]
    F --> R{"So sánh theo khóa, giá trị, phiên bản"}
    O --> R
    R -->|"Bằng nhau"| P["PASS: reconciliation"]
    R -->|"Lệch"| D["Diff → lineage, offset, rule, join, state"]
```

Luồng CDC ở sơ đồ là phần thay đổi *tương ứng* với snapshot nguồn; không nên suy ra hệ thống nào cũng có sẵn khả năng lấy snapshot và CDC cùng mốc nhất quán. Việc thiết lập ranh giới đó phải dựa trên giao thức của nguồn.

## 3. Chọn đúng loại xử lý tăng dần

Không phải pipeline nào cũng có cùng phép cập nhật.

| Loại nguồn / tác vụ | Cách cập nhật | Điều kiện để đối chiếu đúng |
| --- | --- | --- |
| **Append-only** | Chỉ thêm bản ghi mới | Nguồn thực sự không sửa/xóa; chống giao lại trùng |
| **Upsert (thay thế toàn bộ hàng)** | Trừ đóng góp cũ, cộng đóng góp mới | Biết trạng thái cũ và khóa hàng ổn định |
| **Delete** | Xóa hàng khỏi trạng thái hiện hành và trừ đóng góp | Có tombstone/phiên bản để ngăn sự kiện cũ làm sống lại hàng |
| **CDC dạng delta** | Áp dụng thay đổi của từng trường | Cần thứ tự/phiên bản và dữ liệu trước/sau hoặc đủ state để tái dựng |
| **Join với bảng tham chiếu đổi theo thời gian** | Tính lại các đầu ra chịu ảnh hưởng | Có lineage/index ngược hoặc chính sách snapshot |
| **Window có dữ liệu đến muộn** | Cập nhật/retract kết quả cửa sổ | Định nghĩa watermark, allowed lateness và revision |
| **Batch backfill hoặc sửa quy tắc** | Rebuild vùng dữ liệu bị ảnh hưởng hoặc toàn bộ | Chốt phiên bản rule và mốc dữ liệu cho từng lần so |

Bài thực hành sử dụng **upsert toàn hàng + delete** với `version` tăng theo từng khóa. Đây là cách dễ quan sát việc “trừ cũ, cộng mới” và có thể kiểm chứng bằng snapshot hiện hành. Không tự áp dụng thuật toán y hệt cho sự kiện kiểu `INCREMENT_BALANCE_BY(10)` hoặc `SET_FIELD_X` thiếu thứ tự; loại delta đó đòi hợp đồng khác.

### 3.1. Đóng góp cục bộ và phép đảo đóng góp

Với số tiền dương `amount`, một bản ghi đóng góp vào nhóm `category`:

```text
contribution(sale) = (count=1, amountCents=amount)
```

Nếu số tiền không dương theo **quy tắc minh họa**, bản ghi không đóng góp:

```text
contribution(sale) = (count=0, amountCents=0)
```

Khi một hàng thay đổi `old -> new`, cập nhật đúng là:

```text
aggregate := aggregate - contribution(old) + contribution(new)
```

Đối với đổi nhóm, trừ đóng góp ở **khóa nhóm cũ**, cộng vào **khóa nhóm mới**. Đối với xóa, chỉ trừ đóng góp cũ. Đối với thay đổi từ `amount=0` sang dương, bản ghi bắt đầu đóng góp và `count` tăng. Đối với sửa từ dương sang không dương, đóng góp cũ phải được rút lại.

Phép “trừ đóng góp cũ” chỉ khả thi khi state lưu được thông tin cần thiết về hàng trước đó. Nếu chỉ giữ một tổng cộng dồn mà không biết bản ghi nào đã đóng góp, không thể tự suy ra cần trừ bao nhiêu khi có bản ghi sửa hoặc xóa.

## 4. Thiết kế trạng thái và idempotency

Một pipeline tăng dần tối thiểu cần ba nhóm dữ liệu:

| Trạng thái | Khóa | Mục đích |
| --- | --- | --- |
| `currentRows` | `recordId` | Hàng hiện hành để xác định đóng góp cũ và mới |
| `lastVersion` | `recordId` | Phiên bản cuối đã áp dụng; giữ lại cả sau delete |
| `aggregate` | `groupKey` | Kết quả tổng hợp tăng dần (`count`, `sum`) |

Dùng `recordId` làm khóa nghiệp vụ logic, còn `attemptId` chỉ là lần thử kỹ thuật. Một sự kiện có thể được giao nhiều lần do worker retry, mất ACK hoặc rebalance. Nếu `version` đã được áp dụng, lần giao lại tương ứng cần **không làm thay đổi kết quả**.

Ví dụ:

```text
A@v2 UPSERT amount=1200  -> áp dụng
A@v2 UPSERT amount=1200  -> replay, bỏ qua
B@v2 DELETE              -> trừ đóng góp và lưu tombstone version=2
B@v1 UPSERT amount=300   -> đến muộn, không làm sống lại B
```

Giữ `lastVersion` sau khi xóa là điều quan trọng. Nếu xóa luôn lịch sử phiên bản của B, một `UPSERT B@v1` đến muộn có thể vô tình tái tạo B. Ở hệ thống thật, cơ chế retention tombstone/version phải dài hơn khoảng thời gian sự kiện cũ còn có khả năng được phát lại, hoặc cần ranh giới snapshot/replay được kiểm soát.

**Không phải mọi version đều so sánh được.** Ví dụ giả định version của một khóa có thứ tự và tăng đơn điệu. Nếu nguồn chỉ có timestamp không bảo đảm thứ tự, hoặc có nhiều writer phát cập nhật mâu thuẫn, phải dùng sequence/transaction ordering, cơ chế giải quyết xung đột hoặc một hợp đồng phù hợp với nguồn đó.

### 4.1. Một cập nhật phải có ranh giới nguyên tử

Trạng thái gồm `currentRows`, `lastVersion`, `aggregate` và checkpoint phải được xử lý nhất quán. Nếu hệ thống trừ đóng góp cũ rồi crash trước khi cộng đóng góp mới, hoặc tăng offset trước khi ghi state bền vững, phép đối chiếu sẽ lệch sau khi restart.

Trong ví dụ Java ở phần sau, mọi thao tác chạy **tuần tự trong một JVM** và một bản cập nhật tính bản nháp `aggregate` trước khi thay vào state. Cách đó giúp mô tả logic, **không phải bảo đảm giao dịch bền vững**. Trong sản xuất cần state store/transaction/checkpoint có khả năng khôi phục, kèm idempotency đối với những tác dụng phụ ở sink bên ngoài.

## 5. Xây dựng hai nhánh đối chiếu độc lập

Một lỗi phổ biến là tính `fullRecompute` từ chính `aggregate` đang được kiểm thử. Khi đó hai nhánh không độc lập và có thể **cùng sai**.

Trong thực hành, thiết kế:

- **Nhánh tham chiếu (authoritative snapshot):** phản ánh trạng thái nguồn tại một cutoff; tính lại từ **toàn bộ hàng nguồn hiện hành** bằng Java Stream API.
- **Nhánh tăng dần:** lấy chuỗi thay đổi, giữ hàng cũ/phiên bản, áp dụng đúng delta vào aggregate.
- **Bộ đối chiếu:** so tập khóa, count và sum; ghi kết quả từng mốc; có ít nhất một fixture với đáp án tính thủ công.

Ví dụ Java sẽ mô phỏng snapshot nguồn bằng một `SourceSnapshot` riêng. Đó là **oracle logic trong bộ nhớ**, không phải snapshot DB thật. Khi áp dụng ngoài thực tế, phải lấy snapshot nguồn từ hệ thống có khả năng bảo đảm mốc đọc nhất quán, thay vì tự mặc định stream CDC và truy vấn DB luôn đồng bộ với nhau.

## 6. Ví dụ Java 17 hoàn chỉnh: so incremental và full sau từng thay đổi

Đoạn chương trình chạy độc lập trên **Java 17+**, dùng `record`, `Map`, `List`, `Collectors.groupingBy` và `Collectors.reducing`. Dữ liệu tiền được biểu diễn bằng **cent nguyên** để phép cộng/trừ chính xác, tránh khác biệt do số thực.

Điểm chính:

- `SourceSnapshot` xử lý các phiên bản sự kiện để có snapshot nguồn logic, sau đó **tính lại toàn bộ bằng Stream API**.
- `IncrementalView` quản lý hàng hiện hành và aggregate, **rút đóng góp cũ rồi thêm đóng góp mới**.
- `reconcile` chạy sau **mỗi sự kiện**, so nhánh tăng dần và full recompute.
- Fixture bao gồm insert/upsert, delete, đổi nhóm, đi qua ranh giới bộ lọc, duplicate và stale event.
- Đáp án cuối được kiểm tra với số liệu đã tính tay, tránh hai cách triển khai cùng cho ra một kết quả sai mà test vẫn pass.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class IncrementalFullReconciliationDemo {
    enum Kind { UPSERT, DELETE }

    record Sale(String id, String category, long amountCents) {}

    record Change(String id, long version, Kind kind, Sale sale) {
        Change {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(kind, "kind");
            if (id.isBlank() || version <= 0) {
                throw new IllegalArgumentException("Invalid change key/version");
            }
            if (kind == Kind.UPSERT &&
                    (sale == null || !id.equals(sale.id())
                        || sale.category() == null)) {
                throw new IllegalArgumentException(
                    "UPSERT needs complete matching row");
            }
            if (kind == Kind.DELETE && sale != null) {
                throw new IllegalArgumentException(
                    "DELETE must not contain a row");
            }
        }

        static Change upsert(long version, Sale sale) {
            return new Change(sale.id(), version, Kind.UPSERT, sale);
        }

        static Change delete(String id, long version) {
            return new Change(id, version, Kind.DELETE, null);
        }
    }

    record Totals(long count, long amountCents) {
        static final Totals ZERO = new Totals(0L, 0L);

        Totals plus(Totals other) {
            return new Totals(
                Math.addExact(count, other.count),
                Math.addExact(amountCents, other.amountCents)
            );
        }
    }

    static String groupKey(Sale sale) {
        return sale.category().strip().toUpperCase(Locale.ROOT);
    }

    static boolean accepted(Sale sale) {
        return sale.amountCents() > 0;
    }

    // Nhánh tham chiếu: giữ snapshot nguồn và tính lại từ đầu.
    static final class SourceSnapshot {
        private final Map<String, Sale> rows = new HashMap<>();
        private final Map<String, Long> versions = new HashMap<>();

        void reflect(Change change) {
            long previousVersion = versions.getOrDefault(
                change.id(), 0L);
            if (change.version() <= previousVersion) {
                return; // Retry hoặc cập nhật cũ, không đổi snapshot.
            }
            if (change.kind() == Kind.DELETE) {
                rows.remove(change.id());
            } else {
                rows.put(change.id(), change.sale());
            }
            versions.put(change.id(), change.version());
        }

        Map<String, Totals> fullRecompute() {
            return rows.values().stream()
                .filter(IncrementalFullReconciliationDemo::accepted)
                .collect(Collectors.groupingBy(
                    IncrementalFullReconciliationDemo::groupKey,
                    Collectors.reducing(
                        Totals.ZERO,
                        sale -> new Totals(1L, sale.amountCents()),
                        Totals::plus
                    )
                ));
        }

        int currentRowCount() {
            return rows.size();
        }
    }

    // Nhánh cần kiểm tra: cập nhật aggregate bằng delta.
    static final class IncrementalView {
        private final Map<String, Sale> currentRows = new HashMap<>();
        private final Map<String, Long> lastVersion = new HashMap<>();
        private Map<String, Totals> aggregate = new HashMap<>();

        // direction = -1: rút đóng góp; +1: thêm đóng góp.
        private static void adjust(
                Map<String, Totals> target,
                Sale row, int direction) {
            if (row == null || !accepted(row)) return;

            String group = groupKey(row);
            Totals delta = new Totals(
                direction,
                Math.multiplyExact(row.amountCents(), direction)
            );
            Totals next = target
                .getOrDefault(group, Totals.ZERO)
                .plus(delta);

            if (next.count() < 0 || next.amountCents() < 0) {
                throw new IllegalStateException(
                    "Inconsistent aggregate: " + group);
            }
            if (next.count() == 0L) {
                if (next.amountCents() != 0L) {
                    throw new IllegalStateException(
                        "Non-zero sum with zero count");
                }
                target.remove(group);
            } else {
                target.put(group, next);
            }
        }

        boolean apply(Change change) {
            long previousVersion = lastVersion.getOrDefault(
                change.id(), 0L);
            if (change.version() <= previousVersion) {
                return false; // Không nhân đôi contribution.
            }

            Sale previous = currentRows.get(change.id());
            Sale replacement =
                change.kind() == Kind.UPSERT ? change.sale() : null;

            // Tính trên bản nháp trước khi thay state trong bộ nhớ.
            Map<String, Totals> candidate = new HashMap<>(aggregate);
            adjust(candidate, previous, -1);
            adjust(candidate, replacement, +1);

            aggregate = candidate;
            if (replacement == null) {
                currentRows.remove(change.id());
            } else {
                currentRows.put(change.id(), replacement);
            }
            // Giữ phiên bản kể cả sau DELETE (tombstone).
            lastVersion.put(change.id(), change.version());
            return true;
        }

        Map<String, Totals> view() {
            return Map.copyOf(aggregate);
        }

        int currentRowCount() {
            return currentRows.size();
        }
    }

    static void reconcile(
            int step, Change change,
            SourceSnapshot source, IncrementalView incremental) {
        Map<String, Totals> expected = source.fullRecompute();
        Map<String, Totals> actual = incremental.view();

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Mismatch after step " + step
                + ", change=" + change.id() + "@v"
                + change.version()
                + ", expected=" + new TreeMap<>(expected)
                + ", actual=" + new TreeMap<>(actual)
            );
        }
        if (source.currentRowCount()
                != incremental.currentRowCount()) {
            throw new AssertionError("Source row count mismatch");
        }
    }

    public static void main(String[] args) {
        List<Change> changes = List.of(
            Change.upsert(1, new Sale("A", "food", 1000)),
            Change.upsert(1, new Sale("B", "BOOKS", 300)),
            Change.upsert(1, new Sale("C", "food", 500)),
            Change.upsert(1, new Sale("D", "food", -200)),

            Change.upsert(2, new Sale("A", " food ", 1200)),
            Change.delete("B", 2),
            Change.upsert(2, new Sale("C", "tech", 500)),
            Change.upsert(1, new Sale("E", "FOOD", 400)),

            // At-least-once: phát lại chính bản sửa A@v2.
            Change.upsert(2, new Sale("A", " food ", 1200)),
            // B@v1 đến sau B@v2 DELETE: tombstone ngăn sống lại.
            Change.upsert(1, new Sale("B", "BOOKS", 300)),

            Change.upsert(2, new Sale("E", "FOOD", 0)),
            Change.upsert(2, new Sale("D", "FOOD", 200))
        );

        SourceSnapshot source = new SourceSnapshot();
        IncrementalView incremental = new IncrementalView();
        int applied = 0;
        int skipped = 0;

        for (int i = 0; i < changes.size(); i++) {
            Change change = changes.get(i);
            source.reflect(change);
            if (incremental.apply(change)) {
                applied++;
            } else {
                skipped++;
            }
            reconcile(i + 1, change, source, incremental);
        }

        // Oracle cố định độc lập với hai thuật toán tính.
        Map<String, Totals> knownAnswer = Map.of(
            "FOOD", new Totals(2L, 1400L),
            "TECH", new Totals(1L, 500L)
        );
        if (!knownAnswer.equals(source.fullRecompute())
                || !knownAnswer.equals(incremental.view())) {
            throw new AssertionError("Fixture result is wrong");
        }
        if (applied != 10 || skipped != 2
                || source.currentRowCount() != 4) {
            throw new AssertionError("Wrong transition/attempt counts");
        }

        System.out.println("events=" + changes.size()
            + " applied=" + applied + " skipped=" + skipped);
        System.out.println("currentRows=" + source.currentRowCount());
        System.out.println(
            "totals=" + new TreeMap<>(incremental.view()));
        System.out.println("PASS: incremental == full at every step");
    }
}
```

Kết quả kỳ vọng:

```text
events=12 applied=10 skipped=2
currentRows=4
totals={FOOD=Totals[count=2, amountCents=1400], TECH=Totals[count=1, amountCents=500]}
PASS: incremental == full at every step
```

Chạy bằng JDK 17+ trong một thư mục thực hành có tên tệp tương ứng:

```text
javac IncrementalFullReconciliationDemo.java
java IncrementalFullReconciliationDemo
```

### 6.1. Phân tích những trường hợp khó trong fixture

| Sự kiện | Lỗi của thuật toán tăng dần ngây thơ | Cách ví dụ xử lý |
| --- | --- | --- |
| A từ 1.000 thành 1.200 | Cộng thêm 1.200, giữ luôn 1.000 | Trừ 1.000, cộng 1.200 |
| B bị DELETE | Không xóa đóng góp | Trừ 300 và giữ `lastVersion[B]=2` |
| C đổi FOOD thành TECH | Vẫn giữ C trong FOOD | Trừ 500 ở FOOD, cộng 500 ở TECH |
| E từ 400 thành 0 | Giữ contribution dù không còn qua filter | Trừ 400, không thêm contribution mới |
| D từ -200 thành 200 | Bỏ qua vì lần trước không được tính | Thêm contribution 200 khi qua filter |
| A@v2 được giao lại | Cộng lại 1.200 | Bỏ qua do version đã áp dụng |
| B@v1 đến sau DELETE@v2 | Tái tạo B sai | Bỏ qua do tombstone version |

`SourceSnapshot.reflect` và `IncrementalView.apply` dùng **hai cách tính kết quả**: nhánh tham chiếu quét các hàng hiện hành để nhóm bằng collector; nhánh tăng dần cập nhật map theo delta. Hai nhánh vẫn chia sẻ **định nghĩa nghiệp vụ** về khóa nhóm và bộ lọc; vì vậy cần oracle fixture tính thủ công và những kiểm thử độc lập cho `groupKey`/`accepted`. Trong sản xuất, nhánh full nên đọc từ nguồn có thẩm quyền, không chỉ dựng lại từ đúng event stream đang được kiểm tra.

### 6.2. Giới hạn của chương trình

- Đây là mô phỏng **tuần tự trong bộ nhớ**. `Map.copyOf`, `HashMap` và việc gán `aggregate=candidate` không bảo đảm dữ liệu sống qua crash hoặc an toàn cho nhiều JVM.
- `version` tăng theo khóa và `UPSERT` thay thế **toàn bộ hàng**, không phải patch một trường; sự kiện đến muộn bị bỏ qua theo chính sách *last version wins*.
- Chưa mô phỏng parsing invalid, quarantine, transaction đa hệ thống, đổi nguồn tham chiếu, join nhiều–nhiều, window hoặc output bất đồng bộ. Những trường hợp đó cần các kiểm thử mở rộng.
- Trong ví dụ, đầu ra `Totals` lưu count và sum. Nếu cần `average`, phải tính `sum/count` **sau khi hoàn tất cập nhật**, không lấy trung bình của trung bình từng batch.
- `Math.addExact` và `Math.multiplyExact` làm lộ lỗi tràn số. Khi quy mô thực tế vượt giới hạn `long`, cần thay kiểu số hoặc giới hạn miền dữ liệu theo yêu cầu nghiệp vụ.
- Việc `reconcile` sau mọi sự kiện phù hợp fixture nhỏ; trên kho lớn nên lấy mẫu, đối soát theo phân vùng/cửa sổ hoặc chạy full định kỳ với snapshot được chốt.

## 7. So sánh đầu ra thế nào để không báo sai lệch giả?

### 7.1. So khóa, số lượng và giá trị

Với kết quả tổng theo `(category, window)`, mỗi bản ghi output nên có khóa chuẩn hóa rõ ràng. Bộ so phải phát hiện:

- **Missing keys:** khóa có trong full nhưng không có incremental.
- **Unexpected keys:** khóa có trong incremental nhưng không có full.
- **Value mismatch:** cùng khóa nhưng count, sum hoặc các trường khác khác nhau.
- **Duplicate output:** một khóa logic xuất hiện nhiều lần trong sink dù state map chỉ có một giá trị.
- **Version mismatch:** hai nhánh dùng khác revision/commit/cutoff hoặc khác quy tắc.

Khi đầu ra là `List` và không yêu cầu thứ tự, đừng chỉ so `Set`: sẽ làm mất bội số phần tử. Có thể tạo multiset `Map<Row, Long>` hoặc chuẩn hóa output bằng khóa + version. Nếu thứ tự là một phần hợp đồng, hãy so chính xác thứ tự.

Với số thực `double`, thứ tự hợp nhất có thể làm thay đổi chữ số cuối do làm tròn. Cần tolerance được quy định rõ theo yêu cầu nghiệp vụ; đối với số tiền, cân nhắc cent nguyên hoặc `BigDecimal` với precision và rounding cố định. Không chấp nhận sai số tùy tiện chỉ để che một phép tính incremental bị sai.

### 7.2. Phân biệt khác biệt dữ liệu và khác biệt trạng thái công bố

Ví dụ một trạng thái tăng dần đã tính `sum=1400` nhưng sink chưa commit bản cập nhật. So **state nội bộ** với full sẽ PASS, trong khi so **bảng báo cáo đã công bố** với full lại FAIL. Đây là hai phép kiểm tra khác nhau:

```text
internal_state_at_checkpoint  vs  full_recompute_at_checkpoint
published_sink_at_commit      vs  expected_published_view_at_commit
```

Cần lưu `checkpointId`, `outputRevision` hoặc `sinkCommitId` tương ứng. Một lỗi mất ACK có thể khiến cùng một update được gửi lại: nếu sink không có idempotency/upsert theo khóa và revision, bảng đích có thể chứa hàng trùng dù state nội bộ đúng.

### 7.3. Báo cáo diff tối thiểu

Báo cáo đối chiếu nên có:

```json
{
  "runRef": "recon-042",
  "snapshotRef": "source-snapshot-2026-11-29",
  "rulesetVersion": "sales-v7",
  "referenceSnapshot": "customers-s42",
  "groupKeyVersion": "category-normalize-v3",
  "sourceCutoff": "partition-0:offset-120",
  "comparedGroups": 250,
  "missingGroups": 1,
  "unexpectedGroups": 0,
  "valueMismatches": 2,
  "status": "FAILED"
}
```

Các giá trị trong JSON chỉ là **minh họa**. Không gắn email, số tài khoản hoặc toàn bộ payload vào metric label hay log đối chiếu. Khi cần điều tra một dòng cụ thể, lưu tham chiếu theo quyền truy cập thay vì sao chép dữ liệu nhạy cảm ra dashboard.

## 8. Khi xảy ra lệch: khoanh vùng nguyên nhân theo lớp

Một phương pháp điều tra hiệu quả là đi từ mốc dữ liệu tới phép tính:

| Triệu chứng | Giả thuyết thường gặp | Phép kiểm tra |
| --- | --- | --- |
| Nhiều khóa đều thấp hơn full | Chưa nhận đủ change, checkpoint vượt state, bỏ lô | So high-watermark, input manifest, lag và checkpoint |
| Tổng cao hơn full ở một khóa | Replay được cộng lặp, không trừ giá trị cũ | Tìm contribution ID, version, số lần cập nhật |
| Khóa cũ còn, khóa mới cũng có | Khi đổi nhóm chỉ cộng ở khóa mới | So trạng thái trước/sau của cùng `recordId` |
| Một bản ghi đã DELETE vẫn xuất hiện | Không xử lý tombstone hoặc stale event hồi sinh | Kiểm tra version cuối kể cả sau delete |
| Chỉ sai một vài nhóm khi đổi rule | Bản tăng dần dùng ruleset khác full | Chốt ruleset, normalize, locale, filter |
| Lệch sau khi cập nhật dimension | Incremental chưa tái xử lý các fact chịu ảnh hưởng | So reference snapshot và lineage join |
| Sai gần ranh giới thời gian | Khác timezone, watermark hoặc window policy | So event-time, cutoff, allowed lateness |
| Full và incremental đều đúng nội bộ, sink sai | Publish retry, revision hoặc ack chưa nhất quán | So output key, sink commit, outbox, dedup |
| Sai sau restart/scale | State/checkpoint không đồng bộ, replay mất hoặc lặp | So snapshot state, checkpoint, epoch, log replay |
| Chỉ sai lượng rất nhỏ với `double` | Thứ tự cộng khác nhau hoặc làm tròn | Kiểm tra tolerance và chính sách số học |

**Không sửa trực tiếp tổng tăng dần bằng một con số bù thủ công** nếu chưa hiểu nguyên nhân và chưa ghi được vết hiệu chỉnh. Một bản sửa tay có thể làm hiện tại trùng full nhưng khiến các thay đổi sau đó trừ/cộng trên state không đúng.

### 8.1. Tìm sai lệch bằng cách thu nhỏ phạm vi

Với dữ liệu lớn, đối chiếu có thể tiến hành theo tầng:

1. So `rowCount`, số khóa nhóm và tổng lượng dữ liệu ở cùng cutoff.
2. So checksum/tổng theo partition hoặc theo khoảng khóa để tìm vùng lệch.
3. Trong vùng lệch, so từng group key và các trường accumulator.
4. Truy vấn lineage từ output key đến các `recordId` đóng góp.
5. Replay một tập event nhỏ có đầy đủ `before/after`, version và checkpoint trong môi trường kiểm thử.
6. Dùng oracle tính lại riêng vùng đó để phát hiện phép biến đổi gây sai.

Checksum chỉ là công cụ định vị; hash trùng không chứng minh hai tập dữ liệu luôn bằng nhau, và hash không nhất quán về thứ tự/serialization cũng có thể gây báo lệch giả. Nếu dùng checksum, phải chuẩn hóa thứ tự khóa, kiểu số, null và encoding trước khi tính.

## 9. Đối chiếu trong batch và streaming

### 9.1. Batch tăng dần theo phân đoạn

Giả sử lần đầu xử lý file A, sau đó bổ sung file B và C. Chỉ tính delta trên B/C sẽ đúng **nếu** nguồn append-only thật sự hoặc có hợp đồng thay đổi/ghi đè được phản ánh đầy đủ. Nếu file B bị thay thế âm thầm, chỉ dựa vào “file mới” sẽ không rút đóng góp cũ.

Một manifest batch nên ghi:

- `snapshotId` hoặc `fileId`/checksum của từng phần dữ liệu;
- danh sách file được thêm, thay thế hoặc xóa;
- quy tắc xử lý bản ghi trùng;
- `batchId`, `pipelineVersion`, `rulesetVersion`;
- mốc commit trạng thái và kết quả.

Đối chiếu full tại mốc manifest được chốt, thay vì đọc một thư mục đang được cập nhật đồng thời rồi gọi đó là một snapshot.

### 9.2. Streaming theo offset/checkpoint

Trong streaming, không có “toàn bộ dữ liệu” nếu nguồn là vô hạn. Cần chọn một **tập dữ liệu đóng**: offset đến `o`, snapshot giao dịch, hoặc các window đã chốt theo watermark.

Đối với Kafka consumer, offset commit thường biểu diễn **offset kế tiếp sẽ đọc**; nếu code lưu `lastProcessedOffset`, cần chuyển đổi minh bạch để tránh lỗi lệch một. Ví dụ: đã xử lý xong offset 100 thì Kafka commit thường là 101, trong khi báo cáo theo bản ghi có thể ghi `lastProcessed=100`.

Nếu xử lý offset 101 và 103 đã xong nhưng 102 còn chờ, checkpoint theo tiền tố liên tục không được nhảy tới 104 chỉ vì 103 hoàn tất. Đối chiếu phải tính đến những bản ghi chưa hoàn tất và thao tác replay, không xem nguồn phát liên tục như batch đã đóng.

### 9.3. Window có sự kiện đến muộn

Tổng theo cửa sổ nên dùng khóa `(groupKey, windowStart, windowEnd, revision)` hoặc một hợp đồng tương đương. Hai nhánh phải đồng ý về:

- event time hay processing time;
- múi giờ, cửa sổ nửa mở `[start,end)`;
- watermark, thời gian cho phép đến muộn;
- có được sửa cửa sổ đã công bố hay không;
- cách biểu diễn cập nhật/retraction của output.

Ví dụ một sự kiện lúc `10:04:59` thuộc cửa sổ `[10:00,10:05)`, còn sự kiện `10:05:00` thuộc `[10:05,10:10)`. Một phép so incremental chưa nhận late event với full đã chứa late event sẽ lệch theo thời điểm, không phải chắc chắn vì thuật toán sai.

### 9.4. Join với dữ liệu tham chiếu thay đổi

Nếu báo cáo doanh thu nhóm theo phân khúc khách hàng, một giao dịch có thể đổi nhóm dù bản ghi giao dịch **không thay đổi**, chỉ vì bản ghi khách hàng được cập nhật từ STANDARD sang VIP.

Hai chính sách khác nhau:

1. **As-of join:** giữ phân khúc tại thời điểm giao dịch theo lịch sử tham chiếu.
2. **Current-snapshot join:** tính theo phân khúc ở snapshot khách hàng hiện hành.

Phải chọn và ghi rõ một chính sách. Với current-snapshot join, chỉ xử lý CDC của giao dịch là **không đủ**; khi dimension thay đổi, phải tìm lại các giao dịch chịu ảnh hưởng hoặc dùng thiết kế materialized view có phụ thuộc ngược. Với as-of join, cần dữ liệu phiên bản theo thời gian để xác định hàng tham chiếu đúng.

Một bài đối chiếu chỉ đọc fact mới mà bỏ qua dimension updates sẽ có thể PASS trong fixture đơn giản nhưng FAIL khi dữ liệu tham chiếu thay đổi ngoài production.

## 10. Khôi phục khi đối chiếu phát hiện sai

Không nên trực tiếp ghi đè bảng báo cáo đang phục vụ người dùng bằng một phép tính lại đang chạy dở. Có thể thiết kế luồng sửa như sau:

```mermaid
flowchart TD
    A["Phát hiện mismatch tại cutoff C"] --> B["Cố định input snapshot, ruleset, reference"]
    B --> D["Tính full vào vùng staging riêng"]
    D --> E["So và kiểm tra schema, count, hash, lineage"]
    E --> G{"Đã đạt tiêu chí?"}
    G -->|"Không"| H["Giữ kết quả hiện tại, điều tra"]
    G -->|"Có"| J["Chuyển revision/manifest atomically"]
    J --> K["Đồng bộ checkpoint và state tăng dần"]
    K --> L["Tiếp tục CDC sau cutoff C"]
```

Một quy trình an toàn có thể gồm:

1. **Đóng băng phạm vi:** lưu snapshot, cutoff, ruleset, reference snapshot, schema và phiên bản code; không thay nhiều biến cùng lúc.
2. **Phân biệt lỗi thuật toán và lỗi publish:** so state tăng dần, source snapshot, sink hiện hành và commit marker.
3. **Tính lại vào staging:** không gây nhiễu báo cáo đang dùng; chạy kiểm thử bất biến và đối soát từng khóa.
4. **Phát hành theo revision:** nếu có thể, chuyển con trỏ/manifest hoặc phiên bản bảng một cách nguyên tử. Khả năng `atomic swap` phụ thuộc kho dữ liệu, không nên giả định mọi hệ thống hỗ trợ.
5. **Đồng bộ state và checkpoint:** không công bố một bản full mới nhưng để state incremental ở phiên bản cũ. Nếu cần, xây dựng state mới tại cutoff C rồi replay CDC từ sau C.
6. **Kiểm tra lại:** so những mốc tiếp theo, giám sát duplicate output, lag, retry và chênh lệch để xác nhận sai lệch không tái diễn.
7. **Ghi audit:** nguyên nhân, phạm vi ảnh hưởng, revision cũ/mới, operator và thời điểm khắc phục.

Nếu source không giữ lịch sử đủ lâu để replay từ C, khôi phục có thể cần snapshot mới và một cơ chế lấy CDC tiếp nối không có khoảng hở. Không bỏ qua ranh giới đó bằng cách đọc “bất kỳ thay đổi nào đang có” rồi coi dữ liệu đã nhất quán.

## 11. Kiểm thử tự động và quan sát vận hành

### 11.1. Test fixture theo chuỗi thay đổi

Bộ test nên có ít nhất:

| Test case | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Insert bản ghi dương | Khóa chưa tồn tại | `count` tăng 1, `sum` tăng tương ứng |
| Update số tiền | Giá trị cũ và mới dương | Trừ số cũ, cộng số mới |
| Update đổi group key | FOOD → TECH | Nhóm cũ giảm, nhóm mới tăng |
| Update đi qua filter | Dương → 0/âm | Contribution bị rút; dữ liệu hiện hành vẫn lưu |
| Update vượt qua filter | 0/âm → dương | Bắt đầu đóng góp vào tổng |
| Delete | Có hàng cũ | Rút contribution, ghi tombstone/version |
| Duplicate event | Cùng key + version | Không đổi state và tổng |
| Stale event | Version thấp hơn sau delete | Không hồi sinh hàng đã xóa |
| Restart sau crash | Replay chưa ack | Không tạo contribution trùng |
| Tràn số / invalid schema | Vượt giới hạn hoặc không parse được | Không commit trạng thái dở; phân loại lỗi đúng |
| Grouping / join | Một–nhiều, nhiều–một | Kết quả theo hợp đồng output, lineage đầy đủ |
| Window late event | Đến sát ranh giới hoặc muộn | Đúng revision và chính sách watermark |

Có thể mở rộng bằng **property-based testing**: sinh ngẫu nhiên các dãy insert/upsert/delete hợp lệ, các lần replay và thay đổi thứ tự được phép, sau đó sau mỗi bước so incremental với full. Lưu seed khi lỗi xảy ra để tái hiện phản ví dụ ngắn nhất.

**Lưu ý quan trọng:** nếu thử một sự kiện `UPSERT@v3` trước `UPSERT@v2`, ví dụ dùng hàng **thay thế toàn bộ** và ưu tiên version cao nhất, nên sau cùng có thể giữ v3. Nhưng với sự kiện **delta cộng thêm** hoặc bản patch phụ thuộc thứ tự, bỏ qua v2 có thể làm mất hiệu ứng cần thiết. Test phải phản ánh chính sách nguồn cụ thể, không áp đặt last-write-wins cho mọi kiểu CDC.

### 11.2. Metric và ngưỡng cảnh báo

| Metric | Ý nghĩa | Gợi ý chẩn đoán |
| --- | --- | --- |
| `reconcile_runs_total` theo kết quả | Số lần đối chiếu và trạng thái | Phát hiện chu kỳ đối chiếu bị ngừng |
| `reconcile_mismatched_groups` | Số group key có sai lệch | Khoanh vùng tác động |
| `reconcile_missing_keys` | Nhóm chỉ có ở full | Mất cập nhật hoặc sai join |
| `reconcile_extra_keys` | Nhóm chỉ có ở incremental | Không retract, stale state |
| `reconcile_amount_delta` | Chênh lệch tổng theo đơn vị nghiệp vụ | Định lượng sai lệch; cần xử lý dấu và overflow |
| `checkpoint_lag` | Mức tụt sau cutoff nguồn | Lý do chưa nên so hoặc chưa nên công bố |
| `duplicate_event_attempts_total` | Lần phát lại bị phát hiện | Giám sát at-least-once / retry |
| `late_events_total` | Sự kiện đến muộn | Kiểm tra watermark/window policy |
| `state_restore_duration` | Thời gian phục hồi state | Ảnh hưởng của restart/scale |
| `sink_commit_failures_total` | Lỗi xác nhận công bố | Phân biệt tính toán đúng với publish sai |

Không gắn `recordId`/email vào label metrics vì rủi ro thông tin nhạy cảm và cardinality cao. Khi cần drill-down, lưu diff có kiểm soát quyền truy cập theo `runRef`, `snapshotRef`, `groupRef` và mã lý do.

Đặt ngưỡng tùy loại pipeline. Trong hệ thống tiền tệ với cent nguyên và tập input đóng, thường kỳ vọng **chênh lệch bằng 0**. Trong hệ thống xấp xỉ như distinct sketch hoặc floating-point, phải có hợp đồng sai số riêng; không dùng `epsilon` để che mất hàng hoặc lỗi idempotency.

## 12. Một số chống mẫu dễ gặp

| Chống mẫu | Vì sao sai? | Hướng khắc phục |
| --- | --- | --- |
| `sum += newAmount` khi nhận UPSERT | Không trừ đóng góp cũ | Lưu before image/state, subtract old + add new |
| Xóa luôn `lastVersion` khi DELETE | Event cũ có thể làm sống lại bản ghi | Tombstone/version retention |
| So incremental offset 200 với full offset 180 | Hai phạm vi đầu vào khác nhau | Chốt cùng snapshot/cutoff |
| Chỉ so tổng toàn hệ thống | Sai số ở hai nhóm có thể triệt tiêu nhau | So theo khóa, count, sum, revision |
| Tính full từ chính map aggregate | Oracle không độc lập | Đọc snapshot nguồn, tính lại từ hàng gốc |
| Coi duplicate attempt là bản ghi mới | Replay làm cộng hai lần | Idempotency theo input key/version |
| Chỉ xử lý fact CDC khi dimension thay đổi | Join/output còn phụ thuộc dimension cũ | Theo dõi phụ thuộc ngược hoặc rebuild vùng ảnh hưởng |
| Bỏ qua pending/ACK chưa rõ | State nội bộ và sink có thể lệch | Tách committed state, published sink, retry/reconcile |
| Sửa tay trực tiếp tổng sản xuất | Hậu quả tiếp tục lệch sau delta kế tiếp | Staging + revision + state/checkpoint nhất quán |
| So `HashMap.toString()` | Thứ tự map không bảo đảm | So tập khóa và giá trị theo semantics |
| Dùng `double` nhưng yêu cầu đúng từng bit | Thứ tự cộng gây khác biệt số thực | Định nghĩa tolerance hoặc kiểu số chính xác |
| Tăng parallelism mà không kiểm tra trạng thái | Race, ghi trùng hoặc đổi thứ tự | State theo khóa, transaction, invariant và fault injection |

## 13. Bài tập mở rộng

**Bài tập A — Đối chiếu khi sửa và xóa:** bắt đầu từ chương trình Java 17, bổ sung sự kiện `F@v1` với FOOD=700 rồi `F@v2 DELETE`. Kiểm tra sau mỗi bước full và incremental bằng nhau; xác nhận FOOD cuối vẫn bằng 1.400.

**Bài tập B — Phân loại dữ liệu lỗi:** thêm kiểm tra `category` rỗng và tiền vượt phạm vi. Một thay đổi không hợp lệ phải dẫn tới trạng thái cách ly hoặc lỗi kỹ thuật theo hợp đồng, **không cập nhật nửa chừng aggregate và version**. Thiết kế lại giao dịch cập nhật nếu cần.

**Bài tập C — Phát hiện lỗi cố ý:** loại bỏ thao tác `adjust(candidate, previous, -1)` trong nhánh incremental. Chạy fixture và tìm chính xác sự kiện đầu tiên mà `reconcile` báo sai. Phân tích diff theo khóa và số tiền.

**Bài tập D — Đối chiếu snapshot join:** giả sử bảng khách hàng có trường `segment` và báo cáo nhóm theo segment. Thêm sự kiện đổi `segment` của một khách hàng khi giao dịch không đổi. Xây dựng thuật toán cập nhật những fact chịu ảnh hưởng và chứng minh kết quả trùng bản full với cùng reference snapshot.

**Bài tập E — Streaming và cửa sổ:** tạo sự kiện có event time gần ranh giới cửa sổ 5 phút; đổi số worker và thứ tự nhận trong phạm vi cho phép. So trạng thái tăng dần với full recompute **chỉ ở các cửa sổ đã đóng** theo cùng watermark, đồng thời kiểm tra late event/retraction.

**Bài tập F — Khôi phục qua checkpoint:** mô phỏng sink ghi thành công nhưng mất ACK trước checkpoint. Chạy lại cùng changes và xác minh idempotency, output không trùng, tiến độ vẫn phản ánh đúng phạm vi đã commit.

## 14. Checklist hoàn thành bài thực hành

Trước khi kết luận pipeline tăng dần đáng tin cậy, hãy kiểm tra:

1. Có định nghĩa **snapshot/cutoff** mà cả hai nhánh cùng sử dụng.
2. Có oracle full recompute đọc từ nguồn dữ liệu có thẩm quyền hoặc một mô hình nguồn độc lập.
3. Các quy tắc normalize, filter, join, group/window, null, timezone và numeric precision dùng cùng version.
4. Có state cho before image, last version/tombstone, accumulator và checkpoint theo hợp đồng.
5. UPSERT, DELETE, đổi nhóm, chuyển qua ranh giới filter và duplicate/retry đều có test.
6. So từng khóa và trường nghiệp vụ, không chỉ tổng toàn hệ thống hay số lượng hàng.
7. Có phân biệt **state nội bộ đúng** và **kết quả đã được sink công bố thành công**.
8. Có kế hoạch khi mismatch: khoanh vùng, đóng băng cutoff, dựng staging, xác minh và công bố revision an toàn.
9. Có metric/alert, log không lộ dữ liệu nhạy cảm, lineage và cách tái hiện lỗi.
10. Có phép thử restart, rebalance, late event và thay đổi schema/ruleset phù hợp với cách vận hành thật.

**Kết luận:** xử lý tăng dần chỉ thực sự đáng tin cậy khi có thể chứng minh rằng, tại **cùng mốc dữ liệu và cùng hợp đồng nghiệp vụ**, kết quả từ trạng thái và các delta đã áp dụng **bằng kết quả tính lại toàn bộ**. Đó là phép kiểm chứng nối liền Java Collections/Stream API, quản lý trạng thái, streaming, join, cửa sổ thời gian, retry, chất lượng dữ liệu và quan sát vận hành trong DATA_PROCESSING.

