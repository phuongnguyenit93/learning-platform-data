# So sánh kết quả tính lại toàn bộ với xử lý tăng dần

> **Chương: Kiểm thử — module `DATA_PROCESSING`.** Trong pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, kết quả có thể được xây lại từ toàn bộ dữ liệu (*full recomputation*) hoặc duy trì bằng cách áp dụng các thay đổi mới (*incremental processing*). Bài này hướng dẫn dùng phép tính lại toàn bộ làm đối chứng, xây kiểm thử có thể lặp lại và đối soát khi pipeline chạy theo batch, streaming hoặc phân tán. Các vấn đề về state, cửa sổ thời gian, backpressure, lỗi và sink đều ảnh hưởng trực tiếp đến cách so sánh.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt phép tính lại toàn bộ và cập nhật tăng dần theo **ngữ nghĩa dữ liệu**: dữ liệu chỉ thêm, upsert, update và delete.
2. Chọn cùng một **mốc đầu vào nhất quán** để so sánh hai kết quả, tránh báo sai lệch do nguồn đang thay đổi.
3. Viết một baseline độc lập và một bộ xử lý tăng dần có trạng thái, rồi kiểm tra bằng ví dụ Java 17/JUnit 5.
4. Thiết kế các ca kiểm thử cho phát lại, trùng lặp, sự kiện sai thứ tự, bản ghi xóa, đổi khóa nhóm, lỗi giữa chừng và cửa sổ đến muộn.
5. Đối soát theo khóa, theo cửa sổ và theo tổng thể; phân loại sai lệch và xác định nguyên nhân trước khi vận hành.

## 2. Hai cách xử lý và câu hỏi cần trả lời

Giả sử hệ thống tổng hợp doanh thu các đơn hàng có trạng thái `PAID`, nhóm theo khách hàng.

| Cách xử lý | Cơ chế | Điểm mạnh | Rủi ro chính |
| --- | --- | --- | --- |
| **Tính lại toàn bộ** | Đọc snapshot/log nguồn tại một mốc cố định, dựng trạng thái mới rồi tổng hợp lại tất cả | Dễ dùng làm baseline, không phụ thuộc state chạy trước đó | Tốn thời gian và tài nguyên; sai nếu snapshot nguồn không nhất quán |
| **Xử lý tăng dần** | Giữ state/tổng hiện tại; áp dụng lần lượt bản ghi thay đổi mới | Hiệu quả cho nguồn lớn, latency thấp | Dễ bỏ sót, nhân đôi, xử lý sai update/delete hoặc mất checkpoint |

Hai cách phải có **cùng hợp đồng nghiệp vụ**. Tính lại toàn bộ không nhất thiết luôn đúng: nếu cả hai dùng chung một hàm chuẩn hóa sai, hai kết quả vẫn có thể khớp. Vì vậy, cần thêm fixture nhỏ có đáp án tính tay, bất biến độc lập và kiểm thử khác ở lớp kết nối nguồn/sink.

### 2.1. Trường hợp chỉ có bản ghi thêm mới

Nếu mỗi sự kiện đại diện cho một khoản phát sinh **bất biến, duy nhất**, tổng theo khóa có thể cập nhật bằng:

\[
T_{k}^{(n+1)} = T_k^{(n)} + \Delta_{k}^{(n+1)}
\]

Trong đó `Δ` là khoản phát sinh hợp lệ của sự kiện mới. Công thức chỉ đúng khi sự kiện được áp dụng một lần theo danh tính nghiệp vụ hoặc có cơ chế loại trùng. Nếu đọc lại sự kiện sau crash rồi cộng thêm lần nữa thì tổng sai.

### 2.2. Trường hợp có cập nhật và xóa

Với **CDC/upsert** (bản ghi mới là ảnh trạng thái *hiện tại* của cùng một đơn hàng), cộng toàn bộ giá trị của mỗi thông điệp là sai. Khi `o1` chuyển từ `100` thành `150` cent, tổng cần tăng `50`, không tăng `150`. Khi `o1` được xóa hoặc chuyển từ `PAID` sang `CANCELLED`, cần loại đóng góp cũ.

Đặt `contribution(order)` bằng số cent nếu đơn `PAID`, bằng `0` nếu không. Với một sự kiện đổi đơn hàng:

\[
T'_k = T_k - C_k(old) + C_k(new)
\]

`C_k` là đóng góp cho **riêng khóa k**. Nếu khách hàng thay đổi từ `A` sang `B`, phải trừ ở `A` và cộng ở `B`. Nếu bản ghi bị xóa thì `new` không có đóng góp. Phân biệt hai mô hình là điều kiện tiên quyết để không viết sai kiểm thử.

## 3. Chỉ so sánh ở một mốc dữ liệu nhất quán

```mermaid
flowchart LR
    I[Log thay đổi / snapshot nguồn] --> C{Chọn mốc cắt dữ liệu}
    C --> F[Đọc đầy đủ đến mốc và tính lại]
    C --> N[Khôi phục state và áp dụng tăng dần đến mốc]
    F --> J[Chuẩn hóa kết quả]
    N --> J
    J --> V{So sánh theo khóa / cửa sổ}
    V -->|Khớp| P[Đạt tại mốc kiểm thử]
    V -->|Lệch| D[Chẩn đoán, replay, đối soát]
```

Một phép đối soát có ý nghĩa khi hai nhánh nhìn thấy **cùng tập thay đổi và cùng phiên bản quy tắc**. Ví dụ, full recomputation đọc đến offset `1000` nhưng nhánh incremental đã xử lý đến `1030` sẽ có kết quả khác hợp lệ; không được xem đây là lỗi thuật toán.

Cần ghi nhận tối thiểu:

- **Nguồn và mốc cắt:** snapshot ID hoặc batch ID; với log phân vùng là tập `partition → offset` (hoặc vị trí tương đương), không chỉ một con số chung tùy ý.
- **Phiên bản quy tắc:** version của schema, normalization, predicate lọc, join và quy tắc làm tròn/số tiền.
- **Bộ khóa và phạm vi thời gian:** khách hàng nào, cửa sổ event time nào, múi giờ, watermark và chính sách cập nhật sự kiện muộn.
- **Trạng thái hoàn tất:** full snapshot được đọc nhất quán; incremental đã áp dụng xong mọi thay đổi thuộc mốc cắt và các giao dịch cần thiết đã commit.
- **Cách quan sát sink:** dữ liệu đã publish/commit, không phải output tạm đang được ghi.

Với batch, có thể chốt bộ file đầu vào bằng manifest chứa danh sách file, checksum và batch ID. Với database, dùng snapshot/transaction isolation thích hợp để các bảng không thay đổi giữa chừng trong phép đọc. Với streaming, đóng băng vị trí theo từng partition và đợi state/sink hội tụ đến đúng tập offset. Khi nhiều nguồn không có snapshot phối hợp, cần định nghĩa một mốc logic và giới hạn của phép so sánh; đừng khẳng định đã đối soát toàn bộ nếu hai nguồn còn đang lệch phiên bản.

## 4. Bài toán thực hành: đối soát doanh thu theo khách hàng

Giả sử log CDC có cấu trúc `{orderId, version, value}`:

- `orderId` là định danh đơn hàng ổn định.
- `version` tăng **đơn điệu theo từng `orderId`**, không nhất thiết theo thứ tự giữa các đơn hàng.
- `value` chứa ảnh trạng thái hiện tại `(customerId, amountCents, status)`; `null` tượng trưng tombstone (xóa đơn).
- Hai thông điệp cùng `orderId` và `version` chỉ hợp lệ khi chứa cùng `value`. Nếu payload khác nhau thì nguồn có xung đột phiên bản, phải báo lỗi hoặc cách ly.
- Chỉ đơn `PAID` với `amountCents > 0` góp vào tổng. Tiền được lưu bằng số nguyên cent; input đã được chuẩn hóa ở bước trước.

Ví dụ log:

| Bước | Thay đổi | Tổng đúng sau bước (cent) |
| --- | --- | --- |
| 1 | `o1 v1`: A, `100`, PAID | `A=100` |
| 2 | `o2 v1`: A, `200`, PENDING | `A=100` |
| 3 | `o2 v2`: A, `200`, PAID | `A=300` |
| 4 | `o1 v2`: A, `150`, PAID | `A=350` |
| 5 | `o3 v1`: B, `50`, PAID | `A=350, B=50` |
| 6 | `o2 v3`: B, `200`, PAID (đổi khách hàng) | `A=150, B=250` |
| 7 | `o3 v2`: tombstone | `A=150, B=200` |

Nếu xử lý lại `o2 v1` sau bước 7, kết quả **không đổi** vì `o2 v3` đã là phiên bản mới nhất. Nếu phát lại `o3 v2` (tombstone), B vẫn là `200`: phải lưu phiên bản tombstone, không được xóa sạch dấu vết phiên bản rồi để sự kiện cũ hồi sinh.

## 5. Triển khai hai thuật toán Java 17

Ví dụ minh họa sau có hai phương thức độc lập trong một lớp. Một phương thức đọc lại **toàn bộ danh sách thay đổi** và dựng snapshot theo phiên bản lớn nhất; phương thức còn lại cập nhật từ `State` cũ. Cả hai dùng `Map` bất biến để tránh thay đổi state cũ và dùng `Math.addExact`/`subtractExact` để không âm thầm tràn `long`.

Tạo `Reconciliation.java`:

```java
package example.processing;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class Reconciliation {
    private Reconciliation() {}

    public enum Status { PAID, PENDING, CANCELLED }

    public record Order(String customerId, long amountCents, Status status) {
        public Order {
            if (customerId == null || customerId.isBlank()
                    || amountCents < 0 || status == null) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    // value == null nghĩa là delete; version tăng theo orderId.
    public record Change(String orderId, long version, Order value) {
        public Change {
            if (orderId == null || orderId.isBlank() || version <= 0) {
                throw new IllegalArgumentException("Invalid orderId/version");
            }
        }
    }

    public record Versioned(long version, Order value) {}

    public record State(Map<String, Versioned> latest,
                        Map<String, Long> totals) {
        public State {
            latest = Map.copyOf(latest);
            totals = Map.copyOf(totals);
        }

        public static State empty() {
            return new State(Map.of(), Map.of());
        }
    }

    // Cách 1: baseline. Mỗi lần gọi đều đọc toàn bộ log cho đến cut.
    public static Map<String, Long> fullRecompute(List<Change> log) {
        Map<String, Versioned> latest = new HashMap<>();
        for (Change change : log) {
            Versioned prior = latest.get(change.orderId());
            if (prior == null || change.version() > prior.version()) {
                latest.put(change.orderId(),
                        new Versioned(change.version(), change.value()));
            } else if (change.version() == prior.version()
                    && !Objects.equals(change.value(), prior.value())) {
                throw new IllegalArgumentException("Conflicting version");
            }
        }

        Map<String, Long> totals = new HashMap<>();
        for (Versioned versioned : latest.values()) {
            Order order = versioned.value();
            if (order != null && order.status() == Status.PAID
                    && order.amountCents() > 0) {
                totals.merge(order.customerId(), order.amountCents(),
                        Math::addExact);
            }
        }
        return Map.copyOf(totals);
    }

    // Cách 2: xử lý incremental từng change, không sửa state truyền vào.
    public static State apply(State state, Change change) {
        Objects.requireNonNull(state, "state");
        Objects.requireNonNull(change, "change");
        Versioned old = state.latest().get(change.orderId());
        if (old != null) {
            if (change.version() < old.version()) return state; // stale
            if (change.version() == old.version()) {
                if (!Objects.equals(change.value(), old.value())) {
                    throw new IllegalArgumentException("Conflicting version");
                }
                return state; // duplicate, no effect
            }
        }

        Map<String, Long> totals = new HashMap<>(state.totals());

        // Thu hồi đóng góp cũ, kể cả khi customerId bị đổi.
        if (old != null && old.value() != null
                && old.value().status() == Status.PAID
                && old.value().amountCents() > 0) {
            Order previous = old.value();
            long after = Math.subtractExact(
                    totals.getOrDefault(previous.customerId(), 0L),
                    previous.amountCents());
            if (after == 0) totals.remove(previous.customerId());
            else totals.put(previous.customerId(), after);
        }

        Order current = change.value();
        if (current != null && current.status() == Status.PAID
                && current.amountCents() > 0) {
            long after = Math.addExact(
                    totals.getOrDefault(current.customerId(), 0L),
                    current.amountCents());
            totals.put(current.customerId(), after);
        }

        Map<String, Versioned> latest = new HashMap<>(state.latest());
        latest.put(change.orderId(),
                new Versioned(change.version(), change.value()));
        return new State(latest, totals);
    }
}
```

Điểm cần hiểu trong code:

1. `State.latest` nhớ phiên bản mới nhất **kể cả tombstone**. Nếu chỉ xóa khỏi `latest` khi nhận tombstone, thông điệp cũ có thể tạo lại đơn hàng.
2. Khi cập nhật, `apply` thu hồi đóng góp từ trạng thái cũ rồi cộng đóng góp mới. Nhờ đó xử lý đúng sửa tiền, đổi `status`, đổi `customerId` và delete.
3. `State` và các map được copy khi cập nhật; nếu phép cộng bị overflow, phương thức ném ngoại lệ và state cũ **không bị sửa dở**.
4. Baseline tính lại các tổng **từ snapshot cuối**, không cộng từng thông điệp CDC. Đây là điều kiện để hai thuật toán cùng ngữ nghĩa.
5. `fullRecompute` dùng phiên bản mới nhất khi quét log; `apply` bỏ qua phiên bản cũ đến muộn. Cả hai chỉ hợp lệ khi `version` là một thứ tự đáng tin cậy theo đơn hàng.

**Giới hạn của ví dụ:** Đoạn code mô phỏng state trong RAM và yêu cầu đầu vào không chứa `null` ở phần tử `List<Change>`. Nó chưa cung cấp checkpoint, transaction, retention, parallelism hoặc ghi DB. Khi đầu vào có cùng `orderId/version` nhưng payload khác nhau, nên phát hiện xung đột ngay tại lớp nhận dữ liệu bằng ràng buộc duy nhất hoặc validation, kể cả khi phiên bản đó đã cũ hơn phiên bản hiện tại. Ứng dụng thật cần schema/định danh, metadata và quy tắc tombstone rõ ràng. Với cập nhật đồng thời, cần nhất quán thao tác đọc-sửa-ghi state theo `orderId` và theo tổng từng khóa.

## 6. Kiểm thử so sánh sau từng tiền tố log

Không chỉ so sánh ở cuối đợt xử lý. Nếu một bước update làm sai tổng rồi bước sau vô tình bù lại, so sánh cuối cùng có thể bỏ sót. So sánh sau **mỗi prefix** giúp xác định thay đổi đầu tiên tạo lệch.

Tạo `ReconciliationTest.java` với JUnit 5:

```java
package example.processing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import example.processing.Reconciliation.Change;
import example.processing.Reconciliation.Order;
import example.processing.Reconciliation.State;
import example.processing.Reconciliation.Status;

class ReconciliationTest {

    private static Change upsert(String id, long version,
                                 String customer, long cents, Status status) {
        return new Change(id, version, new Order(customer, cents, status));
    }

    @Test
    void incrementalEqualsRecomputeAtEveryPrefix() {
        List<Change> log = List.of(
                upsert("o1", 1, "A", 100, Status.PAID),
                upsert("o2", 1, "A", 200, Status.PENDING),
                upsert("o2", 2, "A", 200, Status.PAID),
                upsert("o1", 2, "A", 150, Status.PAID),
                upsert("o3", 1, "B", 50, Status.PAID),
                upsert("o2", 3, "B", 200, Status.PAID),
                new Change("o3", 2, null));

        State state = State.empty();
        List<Change> prefix = new ArrayList<>();
        for (Change change : log) {
            prefix.add(change);
            State before = state;
            state = Reconciliation.apply(state, change);
            assertEquals(Reconciliation.fullRecompute(prefix), state.totals(),
                    () -> "Mismatch after " + change);
            assertNotSame(before, state); // version mới luôn sinh state mới
        }
        // Oracle tính tay độc lập, không chỉ so hai hàm với nhau.
        assertEquals(Map.of("A", 150L, "B", 200L), state.totals());
    }

    @Test
    void replayAndOlderVersionDoNotDoubleCountOrResurrect() {
        Change first = upsert("o1", 1, "A", 100, Status.PAID);
        Change update = upsert("o1", 2, "A", 150, Status.PAID);
        State state = Reconciliation.apply(
                Reconciliation.apply(State.empty(), first), update);

        assertEquals(state, Reconciliation.apply(state, first));  // stale
        assertEquals(state, Reconciliation.apply(state, update)); // replay

        Change delete = new Change("o1", 3, null);
        State removed = Reconciliation.apply(state, delete);
        assertEquals(Map.of(), removed.totals());
        assertEquals(removed, Reconciliation.apply(removed, first));
        assertEquals(removed, Reconciliation.apply(removed, delete));
    }

    @Test
    void duplicateVersionWithDifferentContentIsAnError() {
        State state = Reconciliation.apply(State.empty(),
                upsert("o1", 1, "A", 100, Status.PAID));
        assertThrows(IllegalArgumentException.class, () ->
                Reconciliation.apply(state,
                        upsert("o1", 1, "A", 999, Status.PAID)));
    }

    @Test
    void emptyResultAndOverflowHaveExplicitContracts() {
        assertEquals(Map.of(), Reconciliation.fullRecompute(List.of()));
        assertEquals(Map.of(), State.empty().totals());

        State first = Reconciliation.apply(State.empty(),
                upsert("o1", 1, "A", Long.MAX_VALUE, Status.PAID));
        assertThrows(ArithmeticException.class, () ->
                Reconciliation.apply(first,
                        upsert("o2", 1, "A", 1, Status.PAID)));
        assertEquals(Map.of("A", Long.MAX_VALUE), first.totals());
    }
}
```

Trong một dự án có JUnit Jupiter trên test classpath, các phương thức `@Test` có thể chạy như unit test thông thường. Mã trên minh họa thuật toán và hợp đồng; việc biên dịch/chạy cùng dependencies thuộc bước kiểm tra của dự án. Khi so sánh dữ liệu có số thực, tránh so sánh bằng `==` tùy tiện: phép cộng `double` không kết hợp tuyệt đối và có sai số. Với tiền, nên dùng `long` cent hoặc `BigDecimal` và quy tắc làm tròn nhất quán.

## 7. Ma trận trường hợp cần đối soát

| Ca kiểm thử | Baseline tính lại toàn bộ | Incremental phải đảm bảo |
| --- | --- | --- |
| Input rỗng | `{}` | State trống, không tạo nhóm giả |
| Thêm một `PAID` | Tăng tổng khóa tương ứng | Cộng một lần đúng số cent |
| Thêm `PENDING`/`CANCELLED` | Không đổi tổng | Không cộng nhầm |
| Update tiền từ `100` thành `150` | Chỉ tính `150` của phiên bản mới | Trừ `100`, cộng `150` |
| Chuyển `PENDING → PAID` | Chỉ tính giá trị hiện tại | Cộng khi đổi trạng thái |
| Chuyển `PAID → CANCELLED` | Không còn đóng góp | Thu hồi đóng góp cũ |
| Đổi khóa `A → B` | A giảm, B tăng | Cập nhật **cả hai nhóm** |
| Tombstone/delete | Loại bản ghi khỏi tổng | Giảm tổng; vẫn nhớ version xóa |
| Replay cùng `id/version` | Một trạng thái cuối cùng | Không cộng/trừ lại |
| Thông điệp cũ đến sau bản mới | Chọn bản có version lớn nhất | Bỏ qua bản stale |
| Trùng phiên bản nhưng payload khác | Báo xung đột dữ liệu | Không im lặng chấp nhận |
| Nhiều đơn cùng khách hàng | Tổng theo từng khách hàng | Kết quả không phụ thuộc thứ tự khác đơn |
| `0`, `Long.MAX_VALUE`, overflow | Theo hợp đồng số học | Không âm thầm wrap/tràn |
| Checkpoint/restart | Tính từ tập dữ liệu đã chốt | Khôi phục rồi replay cho kết quả tương đương |
| Dữ liệu không hợp lệ | Bản ghi lỗi có thống kê/quy tắc cách ly | Không silently drop làm lệch tập đầu vào |

Với nghiệp vụ khác, cần viết lại oracle và phép tổng. Ví dụ: `COUNT(DISTINCT customerId)` không thể duy trì bằng cách chỉ cộng số event nếu có delete; trung bình phải giữ **sum và count**, rồi tính `sum / count` trên state; `min/max` khi xóa phần tử cực trị phải có cấu trúc đa tập hoặc tính lại phần liên quan; phép join có thể phát sinh nhiều output từ một input, làm thay đổi cardinality.

## 8. Những bất biến và kiểm thử biến hình hữu ích

Ngoài fixture cố định, có thể kiểm chứng những tính chất dưới đây trên nhiều chuỗi thay đổi sinh ngẫu nhiên. Dùng seed cố định để tái hiện ca fail; thư viện property-based như jqwik có thể hỗ trợ sinh dữ liệu và thu nhỏ phản ví dụ.

### 8.1. Tương đương tại mỗi điểm cắt

Với log tiền tố `L[0..n]` và state tăng dần `S_n`, điều kiện quan trọng là:

\[
\operatorname{incremental}(L[0..n]).totals
= \operatorname{fullRecompute}(L[0..n])
\]

Áp dụng sau mọi event hoặc sau từng batch, chọn theo chi phí. Khi phát hiện lệch, ghi lại **prefix nhỏ nhất**, event gây lỗi, state trước/sau và output theo khóa để tái hiện nhanh.

### 8.2. Replay và thay đổi thứ tự được phép

- **Lặp lại cùng thông điệp:** `apply(apply(s,e),e) = apply(s,e)` khi cùng `id/version/payload`. Chỉ hợp lệ nếu hợp đồng chống trùng như trong ví dụ.
- **Sự kiện cũ:** một `version` thấp hơn version đã áp dụng không đổi state.
- **Đổi thứ tự giữa các đơn hàng:** trạng thái cuối phải tương đương, miễn là mỗi `orderId` có thứ tự phiên bản có ý nghĩa và không có xung đột payload/overflow; không áp dụng vô điều kiện cho phép toán order-sensitive.
- **Tách batch rồi nối lại:** kết quả xử lý `batchA` sau đó `batchB` phải bằng xử lý tất cả trong một lần với cùng state khởi tạo.
- **Delete sau upsert:** đóng góp của bản ghi phải biến mất, và bản cũ không được hồi sinh sau replay.

Mọi phép kiểm tra nên so sánh **map theo khóa**, không phụ thuộc thứ tự iteration của `HashMap`. Đối với kết quả có thứ tự như top-N, cần thống nhất khóa sắp xếp và quy tắc phân xử khi bằng điểm (*tie-breaker*).

### 8.3. So sánh với đáp án độc lập

Nếu baseline và incremental dùng chung logic sai, việc chúng khớp nhau chưa đủ. Thêm các test có kết quả tính tay (ví dụ bảng bảy bước ở trên), tập dữ liệu rất nhỏ có thể duyệt hết trường hợp, và các quan hệ biến hình:

- Thêm đơn `PENDING` không đổi tổng `PAID`.
- Sửa tiền `PAID` tăng `25` cent thì tổng của đúng khách hàng tăng `25`, nếu không overflow.
- Đổi một đơn `PAID` từ A sang B làm tổng toàn hệ thống **không đổi**, nhưng tổng từng khóa đổi.
- Xóa đơn `PAID` giảm tổng toàn hệ thống đúng bằng số cent đã đóng góp.
- Phát lại sau khi xóa không được làm sống lại dữ liệu cũ.

## 9. Với window, join và state, so sánh phải mở rộng thế nào?

### 9.1. Cửa sổ theo event time

Với doanh thu theo cửa sổ 5 phút, khóa đối soát là `(customerId, windowStart)` thay vì chỉ `customerId`. Ví dụ cửa sổ UTC `[10:00,10:05)`, sự kiện lúc `10:04:59.999` thuộc cửa sổ `10:00`, còn lúc `10:05:00.000` thuộc cửa sổ `10:05`.

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Sự kiện đến muộn nhưng nằm trong allowed lateness | Cửa sổ cũ được cập nhật đúng theo chính sách |
| Sự kiện bị loại vì quá muộn | Baseline phải áp dụng **cùng chính sách loại** hoặc so sánh riêng phần late/drop |
| Cập nhật `eventTime` làm đổi cửa sổ | Trừ đóng góp khỏi cửa sổ cũ, cộng vào cửa sổ mới |
| Watermark/chốt cửa sổ | Đối soát sau khi cửa sổ hoàn tất hoặc phân biệt output tạm với output cuối |
| Khôi phục state window từ checkpoint | Không cộng trùng phần dữ liệu đã lưu trong state |

Nếu full recomputation chấp nhận toàn bộ sự kiện muộn nhưng incremental đã từ chối chúng theo watermark, kết quả sẽ lệch **theo thiết kế**, không nhất thiết là lỗi. Cần chọn rõ mục tiêu: so với “dữ liệu chuẩn đầy đủ” để đo sai lệch nghiệp vụ, hay so với cùng chính sách runtime để kiểm chứng thuật toán.

### 9.2. Join và dữ liệu tham chiếu biến đổi

Đối với join giữa đơn hàng và khách hàng, cần chốt phiên bản bảng khách hàng dùng cho cả hai nhánh. Khi thông tin khách hàng thay đổi, incremental join có thể cần cập nhật những đơn đã ghép trước đó. Kiểm thử:

- Join không có khóa / có nhiều khóa khớp: xác minh loại join và cardinality.
- Thông tin khách hàng cập nhật: các kết quả bị ảnh hưởng được thu hồi và phát hành lại đúng.
- Lookup table có phiên bản theo thời gian: so sánh theo *as-of event time* hoặc snapshot time đã khai báo, không dùng trạng thái hiện tại cho nhánh này và lịch sử cho nhánh kia.
- Join nhiều luồng có watermark khác nhau: ghi nhận thời điểm kết quả có thể coi là cuối cùng.

### 9.3. Phân vùng, state và thứ tự

Trong xử lý phân tán, source có thể có nhiều partition; mốc cắt là **vector offset** và thời điểm hoàn tất checkpoint trên các operator. Khi đổi số partition hoặc rescale, cùng một khóa nghiệp vụ cần được khôi phục đúng state, không nhân đôi. Với update/delete, việc xử lý cùng `orderId` ở nhiều worker phải có cơ chế serial hóa, khóa hoặc transaction thích hợp. Unit test của hàm `apply` chỉ chứng minh chuyển đổi trạng thái trên dữ liệu tuần tự; còn race condition, state backend và checkpoint cần integration/fault-injection test.

## 10. Thử nghiệm lỗi và so sánh sau phục hồi

Một pipeline tăng dần có thể đúng khi không lỗi nhưng sai sau restart. Thiết lập thử nghiệm:

1. **Chốt input**: tập log có ID, version và mốc cắt có thể tái hiện; tính baseline từ nguồn bất biến.
2. **Chạy incremental** đến một vị trí giữa log; lưu checkpoint của **state và tiến độ nguồn tương ứng**.
3. **Chèn lỗi** trước commit sink, sau commit sink nhưng trước lưu offset, giữa checkpoint, lúc ghi state hoặc lúc nhận timeout.
4. **Khôi phục** theo đúng quy trình vận hành, replay từ vị trí nguồn đã commit, giữ idempotency theo khóa nghiệp vụ.
5. **Đợi hoàn tất mốc cắt**: không so sánh khi một partition còn lag hoặc sink chưa công bố kết quả.
6. **Đối soát** tổng theo khóa/cửa sổ và state metadata. Kiểm tra duplicate, missing, phiên bản mới nhất, tombstone và chênh lệch tiền.

| Điểm lỗi | Sai lệch thường gặp | Bằng chứng PASS |
| --- | --- | --- |
| Crash trước checkpoint | Replay phần chưa checkpoint | Tổng/state sau replay bằng full recomputation |
| Crash sau sink commit, trước offset commit | Source phát lại sự kiện đã ghi | Sink idempotent, không có hiệu ứng nhân đôi |
| Commit offset trước sink | Có thể mất sự kiện | Thiết kế không chấp nhận trình tự gây mất dữ liệu, hoặc có cơ chế phục hồi phù hợp |
| State đã lưu nhưng offset chưa đồng bộ | Cùng thay đổi được áp dụng lại | Snapshot state/offset nhất quán hoặc update idempotent |
| Replay sau tombstone | Bản cũ xuất hiện trở lại | State giữ version xóa đủ lâu; output vẫn khớp |
| Sink chậm kéo dài | Backlog và độ trễ tăng | Có giới hạn bộ nhớ, retry, backpressure; sau phục hồi bắt kịp mốc cắt |

Với DB, thao tác ghi tổng, dedup marker và checkpoint/offset phải được phối hợp theo cơ chế nhất quán đã thiết kế. Với file/object storage, nên ghi kết quả theo batch/version bất biến rồi công bố thông qua atomic rename hoặc manifest/pointer phù hợp. Việc `write()` trả về thành công không đồng nghĩa toàn bộ kết quả đã được commit hay publish.

## 11. Xây quy trình đối soát dữ liệu thực tế

### 11.1. Từ kiểm thử nhỏ tới đối soát định kỳ

| Cấp độ | Dữ liệu | Mục tiêu | Thời điểm phù hợp |
| --- | --- | --- | --- |
| Unit test | Vài event/record xây tay | Chứng minh phép cập nhật, update/delete, version | Mỗi lần thay code |
| Property/metamorphic | Chuỗi event được sinh theo ràng buộc | Tìm lỗi trình tự, lặp lại, hoán vị và overflow | Trong CI theo ngân sách chạy |
| Integration test | DB, queue, state store/sink thử nghiệm | Xác minh checkpoint, replay, transaction và serialization | Trước phát hành, khi đổi công nghệ |
| Shadow/reconciliation | Snapshot/log thực tại mốc cắt | Đo lệch theo khóa, phân khúc, cửa sổ | Theo batch hoặc lịch vận hành |
| Diễn tập phục hồi | Dữ liệu có thể replay, lỗi tiêm có kiểm soát | Đảm bảo restart không gây thiếu/trùng | Theo mục tiêu RTO/RPO |

Đối soát trên tập dữ liệu lớn có thể chia theo ngày, hash bucket khách hàng hoặc partition. Trước tiên so sánh số dòng, số khóa, `count`, `sum` và checksum/canonical hash theo phần. Chỉ khi một bucket lệch mới truy xuất từng khóa. **Checksum chỉ giúp phát hiện khả năng sai khác**, không thay thế đối chiếu chi tiết khi cần chứng minh tính đúng; cần chuẩn hóa serialization, thứ tự và cách biểu diễn `null` trước khi băm.

### 11.2. Ví dụ báo cáo sai lệch theo khóa

Giả sử hai nhánh đã chốt cùng batch ID `2026-11-29-B01`:

| Khách hàng | Full (cent) | Incremental (cent) | Delta = Incremental − Full | Kết quả |
| --- | ---: | ---: | ---: | --- |
| A | 150 | 150 | 0 | Khớp |
| B | 200 | 250 | +50 | Lệch: nghi chưa áp dụng delete `o3` |
| C | 0 | 0 | 0 | Khớp |

Không chỉ báo số lượng khóa khác nhau; nên lưu một artifact/bản ghi đối soát có `cutId`, `ruleVersion`, `key`, `expected`, `actual`, `delta`, `eventId/version` liên quan, `checkpointId` và thời điểm chạy. Trong công cụ vận hành, báo metric `mismatched_keys`, `absolute_delta_cents`, `missing_keys`, `extra_keys`, `source_lag` và tỷ lệ đối soát. Nếu độ lệch xuất hiện do chưa đến cùng offset, gắn trạng thái **NOT_READY** thay vì gắn cờ sai nghiệp vụ.

### 11.3. Chẩn đoán khi hai kết quả không khớp

Lần lượt xác minh:

1. **Mốc dữ liệu:** hai nhánh có cùng snapshot ID, vector offset và watermark chưa?
2. **Quy tắc:** schema, normalize, filter, timezone, kiểu số và phiên bản join có giống nhau không?
3. **Bản ghi nguồn:** có thiếu, trùng, sai thứ tự, conflict version, tombstone hoặc bản ghi lỗi bị bỏ qua khác nhau không?
4. **State:** có áp dụng đúng delta cũ/mới, chuyển khóa, reset khi khôi phục, TTL hay lỗi serialize không?
5. **Sink:** kết quả đã commit/publish chưa, có ghi trùng sau timeout/retry hoặc thiếu một phần batch không?
6. **Tối thiểu hóa phản ví dụ:** thu hẹp về khóa/cửa sổ đầu tiên lệch và tập sự kiện liên quan, rồi chạy lại bằng oracle độc lập.

Không tự động sửa số liệu production chỉ bằng cách ghi đè kết quả tăng dần bằng full output nếu chưa hiểu nguyên nhân: một sink khác, checkpoint hoặc nguồn downstream có thể vẫn giữ trạng thái cũ. Cần quy trình backfill/rebuild có định danh phiên bản, cơ chế publish và đối soát sau sửa.

## 12. Bài tập thực hành

**Bài 1 — Bắt lỗi update:** Từ log bảy bước trong bài, viết một phiên bản incremental sai cố ý chỉ cộng `new.amountCents` mà không trừ `old.amountCents`. Xác định prefix đầu tiên lệch và giá trị sai lệch. Sửa thuật toán rồi chạy lại test từng prefix.

**Bài 2 — Replay và tombstone:** Tạo log nhận `o1 v3` xóa trước khi `o1 v1` đến muộn. Chứng minh vì sao chỉ xóa phần tử khỏi map mà không lưu `version` xóa sẽ cho kết quả sai.

**Bài 3 — Group và join:** Thêm `productCategory` lấy từ bảng tra cứu có version, tổng hợp theo `(customerId, productCategory)`. Viết test khi thông tin phân loại thay đổi và đề xuất mốc snapshot để hai nhánh có cùng bảng tra cứu.

**Bài 4 — Window:** Tính tổng `PAID` theo cửa sổ 5 phút UTC, thử event time ở `10:04:59.999` và `10:05:00.000`. Cho một thay đổi sửa event time làm đơn chuyển cửa sổ; xác nhận cập nhật tăng dần trừ/cộng đúng hai cửa sổ.

**Bài 5 — Failure injection:** Mô tả một bài integration test cho crash sau commit sink nhưng trước commit offset. Xác định checkpoint, replay, idempotency key, oracle và tiêu chí PASS.

## 13. Checklist trước khi tuyên bố kết quả khớp

- [ ] Hai nhánh dùng **cùng mốc cắt dữ liệu**, phạm vi khóa/cửa sổ và phiên bản quy tắc.
- [ ] Phân biệt append-only event với CDC/upsert; update/delete được tính theo đóng góp cũ và mới.
- [ ] Có fixture có oracle tính tay và so sánh sau từng prefix hoặc từng batch có kiểm soát.
- [ ] Kiểm thử trùng event, version cũ, xung đột version, tombstone và đổi khóa nhóm.
- [ ] So sánh kết quả theo khóa/cửa sổ, số lượng, kiểu dữ liệu và quy tắc làm tròn rõ ràng.
- [ ] Có ca input rỗng, biên thời gian, dữ liệu sai và overflow.
- [ ] Với streaming, đã chốt watermark, allowed lateness và trạng thái output cuối hay tạm.
- [ ] Với join, hai nhánh sử dụng cùng snapshot/version của bảng tham chiếu.
- [ ] Thử checkpoint, restart, replay, retry và commit sink; sau lỗi kết quả vẫn đối soát được.
- [ ] Có báo cáo sai lệch, metric, cơ chế khoanh vùng khóa lỗi và quy trình backfill/reconcile.

**Ghi nhớ:** Tính lại toàn bộ là một đối chứng mạnh khi kiểm thử pipeline tăng dần, nhưng phải kiểm soát **cùng dữ liệu, cùng quy tắc và cùng thời điểm quan sát**. Test theo từng prefix, giữ đúng ngữ nghĩa update/delete, kiểm tra replay và đối soát theo khóa giúp phát hiện những lỗi mà so sánh một tổng cuối cùng dễ bỏ qua.
