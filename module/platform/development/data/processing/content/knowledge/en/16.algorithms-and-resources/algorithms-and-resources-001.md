# Phân tích độ phức tạp theo số bản ghi và số khóa

> **Chương:** Thuật toán và tài nguyên  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API; đồng thời phân biệt batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một pipeline xử lý 10 triệu giao dịch có thể chạy nhanh khi toàn bộ dữ liệu thuộc 10 khu vực, nhưng lại tiêu thụ rất nhiều bộ nhớ nếu nhóm theo 10 triệu `transactionId` khác nhau. Cả hai trường hợp đều có **10 triệu bản ghi đầu vào**, song số **khóa nhóm duy nhất** hoàn toàn khác nhau.

Ngược lại, một phép sắp xếp toàn bộ 10 triệu bản ghi có thể đắt dù chỉ có vài khu vực. Một phép join với bảng tham chiếu cũng không chỉ phụ thuộc số bản ghi ở một phía: phải xét kích thước bảng còn lại, số dòng được ghép và cardinality của khóa.

Trong DATA_PROCESSING, không thể chỉ nói “độ phức tạp O(N)” rồi kết luận pipeline dùng ít tài nguyên. Để thiết kế được giải pháp đáng tin cậy, cần tách bạch **khối lượng bản ghi đi qua các công đoạn**, **số khóa cần nhớ**, **số kết quả được sinh**, **độ lớn trạng thái theo thời gian**, **chi phí phân tán** và **tính đúng đắn của phép tổng hợp**.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Đặt ký hiệu số bản ghi, số khóa, số bản ghi tham chiếu, số cửa sổ và kích thước đầu ra trước khi phân tích một pipeline.
2. Ước lượng độ phức tạp thời gian và bộ nhớ của `map`, `filter`, `distinct`, `sorted`, `limit`, `groupingBy`, `partitioningBy`, `toMap`, `reduce`, join và top-K.
3. Giải thích vì sao `groupingBy(key, counting())` thường giữ bộ nhớ theo số khóa, còn `groupingBy(key)` giữ danh sách có bộ nhớ theo số bản ghi.
4. So sánh lặp qua từng khóa với gom nhóm một lượt, nested-loop join với hash join, sort toàn bộ với heap top-K.
5. Phân tích số khóa/cửa sổ hoạt động trong streaming và ảnh hưởng của TTL, watermark, late event, backpressure.
6. Nhận ra trường hợp xử lý phân tán vẫn chậm do key skew, shuffle, snapshot và state lớn; thiết kế phép merge đúng.
7. Kiểm chứng bằng dữ liệu thử và metric thực tế thay vì coi ký hiệu Big-O là dự đoán tuyệt đối về thời gian hoặc RAM.

## 2. Bắt đầu bằng các biến đầu vào đúng nghĩa

Trước khi ước lượng, hãy xác định **tập dữ liệu ở ranh giới nào**. Số bản ghi raw khác số bản ghi sau lọc, số dòng sau join hoặc số dòng sau `flatMap`.

| Ký hiệu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `N` | Số **lượt bản ghi** đầu vào của một công đoạn đang xét | 10.000.000 giao dịch |
| `N'` | Số bản ghi sau filter/transform/flatMap | 8.000.000 sau filter |
| `K` | Số **khóa nhóm duy nhất** của công đoạn | 100 khu vực hoặc 9.000.000 customer ID |
| `M` | Số dòng của bảng tham chiếu dùng để join | 200.000 SKU |
| `E` | Số dòng kết quả join | Có thể nhỏ hơn, bằng hoặc lớn hơn `N` |
| `D` | Số định danh duy nhất cần lưu để dedup | 7.000.000 event ID |
| `T` | Số ứng viên cần chọn cho top-T | Top 100 |
| `P` | Số partition/worker tham gia xử lý song song | 16 partition |
| `W` | Số cửa sổ đang hoạt động trong khoảng giữ state | 12 cửa sổ 5 phút chưa dọn |
| `Q` | Số cặp **(khóa, cửa sổ)** thực sự có state | 30.000 cặp trong bộ nhớ |
| `F` | Số cửa sổ/nhãn được **một** bản ghi đóng góp trung bình hoặc tối đa | Sliding window 10 phút, bước 1 phút: thường tối đa 10 |
| `L` | Độ dài/chi phí xử lý một khóa hoặc một payload, nếu không coi là hằng số | Chuỗi mã dài, JSON lớn |

Một số ràng buộc cơ bản:

- Với mỗi đầu vào được gán đúng **một** khóa hợp lệ, `0 ≤ K ≤ N`.
- Nếu tất cả `K` khóa có state trong từng `W` cửa sổ, số tổ hợp tiềm năng là `K × W`; nhưng số tổ hợp **thực sự tồn tại** là `Q ≤ K × W`, không nhất thiết có mọi cặp.
- Một join một-nhiều có thể tạo `E > N`; nếu cardinality bị bỏ qua, ước lượng CPU, RAM và doanh thu sau join đều có thể sai.
- Một phép `flatMap` tạo trung bình `F` dòng trên mỗi đầu vào sẽ đưa khoảng `NF` dòng sang công đoạn sau, không còn là `N`.
- Một key có thể rất “nóng”: cùng `K` và `N` nhưng phân phối tải giữa các key khác nhau tạo hiệu năng khác nhau.

**Điểm then chốt:** `N` đo lượng dữ liệu đi qua; `K` đo số miền trạng thái cần nhớ. Ký hiệu Big-O cần gắn với **công đoạn cụ thể** và **giả định về cấu trúc dữ liệu**.

## 3. Big-O nói được gì và không nói được gì?

Ký hiệu `O(f(N))` mô tả cách giới hạn chi phí tăng theo kích thước đầu vào khi xét những giả định nhất định. Nó **không phải** phép đổi trực tiếp từ N sang giây hoặc byte.

Ví dụ, hai chương trình đều có chi phí trung bình `O(N)`:

- Chương trình A chỉ kiểm tra một trường Boolean trong mỗi bản ghi.
- Chương trình B parse JSON lớn, chuẩn hóa Unicode, gọi nhiều phép tính `BigDecimal` và ghi kết quả ra mạng.

B có thể chậm hơn A rất nhiều vì **hằng số và chi phí hệ thống** khác nhau. Tương tự, `HashMap` lookup được xem là `O(1)` *trung bình theo giả định hashing phù hợp*; không có nghĩa mỗi lần lookup có đúng một thao tác CPU hoặc không bị ảnh hưởng bởi va chạm hash, độ dài khóa, GC và bộ nhớ.

Khi lập kế hoạch tài nguyên, cần mô tả cả:

1. **Thời gian CPU:** bao nhiêu lần parse, so sánh, băm khóa, cộng tiền, gọi logic nghiệp vụ?
2. **Bộ nhớ đang giữ:** gồm input, index, accumulator, danh sách nhóm, state streaming, object tạm và overhead?
3. **I/O:** bao nhiêu byte đọc/ghi, số lần gọi DB/HTTP, số bản ghi phải shuffle giữa worker?
4. **Độ trễ:** thời gian hoàn thành batch, độ trễ mỗi sự kiện, p95/p99 của lookup và thời gian chờ watermark?
5. **Độ đúng:** kết quả sau tối ưu còn đúng với duplicate, thiếu khóa, join one-to-many, sửa phiên bản và xử lý lại không?

### Chi phí tổng các công đoạn

Giả sử một pipeline gồm parse `O(N)`, filter `O(N)`, group `O(N)` trung bình và sort **K kết quả nhóm** `O(K log K)`. Có thể ghi:

\[
T(N,K) = O(N + K\log K).
\]

Đây là cách viết có ích hơn `O(N\log N)` nếu `K ≪ N`. Tuy nhiên, nếu `K` có thể tiến sát `N` thì trường hợp xấu về quy mô vẫn có thể gần `O(N\log N)`.

Về bộ nhớ, nếu không cần giữ tất cả đầu vào trong RAM và collector chỉ lưu một accumulator cho mỗi key:

\[
S(N,K) = O(K)
\]

cho **trạng thái tổng hợp bổ sung**, không tính bộ nhớ nguồn dữ liệu, batch đang được materialize, bộ đệm framework hoặc kết quả in-memory khác. Nếu nguồn là `List` đã nạp đủ N phần tử thì tổng bộ nhớ của chương trình vẫn bao gồm `O(N)` cho danh sách ấy.

## 4. Map, filter và biến đổi từng bản ghi

Với một stage đọc và xử lý mỗi bản ghi đúng một lần:

| Phép xử lý | Thời gian thường gặp | Bộ nhớ bổ sung nếu xử lý từng dòng | Lưu ý |
| --- | --- | --- | --- |
| `map(f)` | `O(N × C_f)` | Gần `O(1)` cho logic stateless, chưa tính kết quả được giữ | `C_f` là chi phí riêng của `f` |
| `filter(p)` | `O(N × C_p)` | Gần `O(1)` khi chuyển tiếp trực tiếp | Nếu `toList()` thì cần bộ nhớ lưu các dòng được giữ |
| `flatMap` | Phụ thuộc số dòng được sinh, thường `O(N + E_{\mathrm{out}})` cộng chi phí biến đổi | Phụ thuộc có materialize đầu ra không | Một đầu vào có thể sinh 0–nhiều dòng |
| `map(...).filter(...).count()` | Thường đi qua phần tử cần xét theo pipeline và tối ưu hóa của Stream | Có thể không cần lưu các phần tử | Không dựa vào side effect của `map` để đảm bảo chúng luôn được gọi |
| `toList()` | Khoảng `O(N')` để tạo kết quả | `O(N')` | Không phải streaming state vô hạn; lưu đủ kết quả |
| `forEach` ghi ra DB | Ít nhất theo số bản ghi gửi | Tùy buffer | Số lần round-trip và transaction có thể chi phối |

`Stream API` có các intermediate operation thường **lazy**; `map` và `filter` được định nghĩa theo chuỗi nhưng không nhất thiết tạo một list mới sau mỗi stage. Khi gọi terminal operation như `collect`, pipeline có thể xử lý lần lượt qua các stage cho từng phần tử. Không nên lấy số dấu `.map()` trong code để suy ra số bản sao list được tạo.

Một phép chuẩn hóa mã có độ dài `L` có thể phải duyệt từng ký tự; khi đó chi phí không còn đơn giản `O(N)` nếu `L` tăng theo dữ liệu:

\[
T_{\mathrm{normalize}} = O\left(\sum_{i=1}^{N} L_i\right).
\]

Các thao tác parse JSON, regex, chuyển đơn vị hoặc xử lý Unicode nên được đo bằng profile thực tế. Tăng số bản ghi chỉ là một trong nhiều biến.

## 5. Nhóm theo khóa: O(N) thời gian không có nghĩa O(1) bộ nhớ

### 5.1. Nhóm giữ toàn bộ bản ghi

```java
Map<String, List<Sale>> byRegion = sales.stream()
    .collect(Collectors.groupingBy(Sale::region));
```

Với nguồn `N` phần tử và `K` vùng khác nhau, collector giữ danh sách các phần tử theo từng nhóm:

- **Thời gian trung bình:** khoảng `O(N)` cho hashing/thêm phần tử, giả sử lấy khóa và hash/equals có chi phí trung bình bị chặn.
- **Bộ nhớ bổ sung:** `O(K + N)` cho map, các list và tham chiếu đến phần tử được gom; nếu upstream còn giữ input list, các reference bổ sung vẫn chiếm bộ nhớ dù không copy sâu `Sale`.
- **Rủi ro:** khi `N` rất lớn, chỉ có vài khóa vẫn phải giữ rất nhiều tham chiếu trong các list.

Nếu chỉ cần tổng tiền và số lượng, không cần lưu từng dòng theo nhóm.

### 5.2. Nhóm chỉ giữ accumulator

```java
Map<String, Long> counts = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::region,
        Collectors.counting()
    ));
```

- **Thời gian trung bình:** khoảng `O(N)`.
- **Bộ nhớ cho bảng nhóm:** `O(K)` vì mỗi khóa giữ một số đếm, cộng overhead map.
- **Nếu `K ≈ N`:** vẫn là `O(N)` bộ nhớ; dữ liệu “gần như mỗi bản ghi một khóa” không hưởng lợi nhiều từ gộp.
- **Nếu chạy parallel stream:** có thể tồn tại các accumulator/map cục bộ rồi merge, khiến **đỉnh bộ nhớ tạm** lớn hơn `O(K)` của kết quả cuối.

Để tính nhiều chỉ số, một accumulator theo key có thể chứa `count`, `sum`, `min`, `max` hoặc các thông tin cần thiết khác. Miễn kích thước mỗi accumulator được giới hạn độc lập với số dòng của nhóm, bộ nhớ chính vẫn đi theo `K`.

### 5.3. Phân hoạch Boolean

```java
Map<Boolean, Long> paidCounts = sales.stream()
    .collect(Collectors.partitioningBy(
        sale -> sale.paid(),
        Collectors.counting()
    ));
```

Đối với **hai** bucket Boolean, collector đếm cần `O(1)` state theo số nhóm; `N` bản ghi được duyệt. Nhưng `partitioningBy(predicate)` không có downstream counting sẽ giữ **hai danh sách** chứa tổng cộng `N` phần tử, vì thế cần `O(N)` reference trong kết quả.

**Bài học:** cùng một hàm chia nhóm có thể có hình dạng chi phí rất khác tùy **downstream collector**.

### 5.4. Nhóm nhiều chiều

Nếu nhóm theo `(region, status, window)`, số khóa không còn chỉ là số region. Gọi `K_r` là số vùng, `K_s` là số trạng thái, `W` là số cửa sổ đang mở; số tổ hợp lý thuyết:

\[
K_{\mathrm{potential}} = K_r \times K_s \times W.
\]

Nhưng bộ nhớ phần lớn đi theo số tổ hợp **thực sự xuất hiện và chưa được dọn**, ký hiệu `Q`:

\[
S_{\mathrm{aggregate}} = O(Q).
\]

Nếu cùng một khách hàng có hàng nghìn nhãn phân loại, một phép nhóm theo nhiều chiều có thể gây **bùng nổ cardinality** ngay cả khi `N` trong một phút không đổi. Cần theo dõi `K`, `Q` thực tế theo thời gian chứ không chỉ dự báo từ catalog.

## 6. Java 17: so sánh quét lại theo từng khóa với gom nhóm một lượt

Giả sử có một danh sách giao dịch đã parse/normalize theo khu vực. Mục tiêu là tính số giao dịch và tổng tiền ở từng vùng.

**Cách chậm:** với mỗi vùng, quét toàn bộ danh sách giao dịch để tính số lượng và tổng; nếu có `K` vùng, ta duyệt khoảng `N × K` lần.

**Cách phù hợp hơn:** duyệt giao dịch **một lượt**; mỗi bản ghi cập nhật accumulator theo khóa `region`. Với hash map và khóa hợp lệ, thời gian kỳ vọng gần `O(N)`, bộ nhớ accumulator gần `O(K)`.

Ví dụ hoàn chỉnh dưới đây chạy với Java 17+. Lưu thành `RecordsAndKeysComplexityDemo.java`.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class RecordsAndKeysComplexityDemo {
    record Sale(
        String id, String region, BigDecimal amount, Instant eventTime
    ) {
        Sale {
            id = Objects.requireNonNull(id, "id").strip();
            region = Objects.requireNonNull(
                region, "region").strip().toUpperCase(Locale.ROOT);
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(eventTime, "eventTime");

            if (id.isBlank() || region.isBlank() ||
                    amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid sale");
            }
        }
    }

    record Summary(long count, BigDecimal total) {
        Summary {
            Objects.requireNonNull(total, "total");
        }
    }

    static final class Acc {
        private long count;
        private BigDecimal total = BigDecimal.ZERO;

        void add(Sale sale) {
            count = Math.addExact(count, 1L);
            total = total.add(sale.amount());
        }

        Acc merge(Acc other) {
            count = Math.addExact(count, other.count);
            total = total.add(other.total);
            return this;
        }

        Summary snapshot() {
            return new Summary(count, total);
        }
    }

    // O(N*K): mỗi khóa lại quét N giao dịch.
    static Map<String, Summary> naive(
        List<Sale> sales, List<String> uniqueRegions
    ) {
        Map<String, Summary> result = new java.util.HashMap<>();

        for (String region : uniqueRegions) {
            long count = 0;
            BigDecimal total = BigDecimal.ZERO;
            for (Sale sale : sales) {
                if (sale.region().equals(region)) {
                    count = Math.addExact(count, 1L);
                    total = total.add(sale.amount());
                }
            }
            result.put(region, new Summary(count, total));
        }
        return Map.copyOf(result);
    }

    // Expected O(N) thời gian, O(K) state (không tính input).
    static Map<String, Summary> grouped(
        List<Sale> sales, boolean parallel
    ) {
        var source = parallel
            ? sales.parallelStream()
            : sales.stream();

        Map<String, Summary> result = source.collect(
            Collectors.groupingBy(
                Sale::region,
                Collector.of(
                    Acc::new,
                    Acc::add,
                    Acc::merge,
                    Acc::snapshot
                )
            )
        );
        return Map.copyOf(result);
    }

    // Sắp xếp K kết quả nhóm thay vì N dòng nguồn.
    static List<Map.Entry<String, Summary>> rankByTotal(
        Map<String, Summary> totals
    ) {
        return totals.entrySet().stream()
            .sorted(
                Comparator.<Map.Entry<String, Summary>, BigDecimal>
                    comparing(entry -> entry.getValue().total())
                    .reversed()
                    .thenComparing(Map.Entry::getKey)
            )
            .toList();
    }

    public static void main(String[] args) {
        Instant t = Instant.parse("2026-11-29T01:00:00Z");
        List<Sale> sales = List.of(
            new Sale("s1", " hcm ", new BigDecimal("100.00"), t),
            new Sale("s2", "HN", new BigDecimal("20.00"), t),
            new Sale("s3", "HCM", new BigDecimal("25.00"), t),
            new Sale("s4", "DN", new BigDecimal("40.00"), t),
            new Sale("s5", "HN", new BigDecimal("30.00"), t)
        );

        List<String> regions = sales.stream()
            .map(Sale::region).distinct().toList();

        Map<String, Summary> slow = naive(sales, regions);
        Map<String, Summary> fast = grouped(sales, false);
        Map<String, Summary> parallel = grouped(sales, true);

        if (!slow.equals(fast) || !fast.equals(parallel)) {
            throw new AssertionError("Different aggregation results");
        }

        Summary hcm = fast.get("HCM");
        Summary hn = fast.get("HN");
        Summary dn = fast.get("DN");

        if (hcm == null || hcm.count() != 2 ||
            hcm.total().compareTo(new BigDecimal("125.00")) != 0 ||
            hn == null || hn.count() != 2 ||
            hn.total().compareTo(new BigDecimal("50.00")) != 0 ||
            dn == null || dn.count() != 1 ||
            dn.total().compareTo(new BigDecimal("40.00")) != 0) {
            throw new AssertionError("Wrong totals: " + fast);
        }

        var ranked = rankByTotal(fast);
        if (!ranked.stream()
                .map(Map.Entry::getKey)
                .toList().equals(List.of("HCM", "HN", "DN"))) {
            throw new AssertionError("Wrong ranking");
        }

        System.out.println("N=" + sales.size());
        System.out.println("K=" + fast.size());
        System.out.println("HCM total=" + hcm.total());
        System.out.println("Ranked regions=" +
            ranked.stream().map(Map.Entry::getKey).toList());
    }
}
```

Kết quả mong đợi:

```text
N=5
K=3
HCM total=125.00
Ranked regions=[HCM, HN, DN]
```

### Phân tích độ phức tạp của ví dụ

**Cách `naive`:**

- Duyệt `K` tên vùng, mỗi vùng quét `N` sale → khoảng `N × K` lần kiểm tra khóa, thời gian `O(NK)` với phép so sánh khóa được coi là chi phí giới hạn.
- Chỉ giữ `K` summary ở kết quả nên bộ nhớ phụ `O(K)`, không tính list đầu vào và list tên vùng.
- Nếu `K = 1`, cách này có thể chấp nhận. Nếu `K ≈ N`, thời gian tiến về `O(N²)`, rất tốn kém.

**Cách `grouped`:**

- Mỗi sale được phân loại vào một khóa hash; thời gian trung bình gần `O(N)` cho stage chính.
- Mỗi khóa duy nhất giữ một `Acc`; bộ nhớ trạng thái `O(K)`.
- `Map.copyOf` tạo bản snapshot khác với map còn sửa được, mất thêm thời gian/bộ nhớ theo `K` khi kết thúc.
- `Collector.of(Acc::new, ...)` tạo accumulator **cục bộ theo việc thu thập**; không có biến static mutable được dùng chung giữa các lần chạy.
- Trong chế độ parallel, có thể có nhiều bảng nhóm tạm và bước merge, nên đỉnh RAM và CPU có thể cao hơn dù thời gian thực tế trên nhiều lõi giảm.

**Cách `rankByTotal`:**

- Chỉ sắp `K` entry đầu ra, với chi phí comparison sort thông thường khoảng `O(K log K)`.
- Kết quả là danh sách `K` entry, cần bộ nhớ `O(K)`.
- `thenComparing(Map.Entry::getKey)` tạo tie-break xác định cho các vùng cùng tổng tiền; không phụ thuộc thứ tự duyệt của `Map.copyOf`.

**Giả định quan trọng:** dữ liệu đầu vào đã chuẩn hóa, không cần đọc DB, không có duplicate event, không có phép join nhân dòng, khóa và thao tác hash/equals có chi phí đủ nhỏ. Khi bỏ những giả định ấy, phương trình phải bổ sung chi phí và khả năng nhân kết quả tương ứng.

### Phân biệt hiệu quả thuật toán với benchmark

Ví dụ `N=5, K=3` chỉ xác minh **tính đúng**. Nó không đủ để chứng minh cách nào nhanh hơn bao nhiêu phần trăm. Với tập nhỏ, chi phí tạo collector, JVM warm-up, JIT và allocation có thể lớn hơn lợi ích của chiến lược tiệm cận.

Khi đo hiệu năng nghiêm túc, dùng tập dữ liệu gần thực tế, JVM đã warm-up và một công cụ benchmark phù hợp; đo throughput, phân bố độ trễ, allocation/GC và peak heap. Không dùng một lần `System.nanoTime()` trên mẫu vài bản ghi làm kết luận tối ưu.

## 7. HashMap, TreeMap và chi phí tạo khóa

`HashMap` có thời gian tra cứu/chèn trung bình gần `O(1)` trong giả định hashing tốt. `TreeMap` duy trì khóa có thứ tự và thao tác tìm/chèn thường `O(log K)`.

| Cấu trúc | Tra cứu/chèn thường gặp | Thứ tự khóa | Tài nguyên/đánh đổi |
| --- | --- | --- | --- |
| `HashMap` | Trung bình `O(1)` | Không bảo đảm thứ tự duyệt | Thường hiệu quả cho group theo key |
| `LinkedHashMap` | Trung bình `O(1)` | Có thứ tự duyệt theo cấu hình (thường insertion order) | Thêm overhead để giữ liên kết thứ tự |
| `TreeMap` | `O(log K)` | Sắp theo comparator của khóa | Có thể hữu ích nếu cần duyệt/range query theo khóa |
| `ConcurrentHashMap` | Tra cứu/cập nhật đồng thời có hiệu năng phụ thuộc tranh chấp | Không đảm bảo thứ tự duyệt tổng thể | Không tự tạo isolation giữa các job |
| `HashSet` | Trung bình `O(1)` cho `contains/add` | Không có thứ tự nghiệp vụ | Dedup ID trong phạm vi lưu giữ |

**Chi phí của khóa cũng quan trọng.** Băm `String` có thể phải duyệt nội dung nếu chưa có mã hash được lưu lại; so sánh chuỗi dài có thể tốn nhiều công. Tạo key bằng cách nối chuỗi, tạo JSON hay dựng object phức tạp cho mỗi event có thể tạo nhiều allocation dù cấu trúc map vẫn có Big-O thuận lợi.

Ưu tiên khóa có kiểu rõ ràng và bất biến:

```java
record GroupKey(String region, Instant windowStart) {}
```

Không dùng một object key còn có thể sửa trường sau khi được thêm vào `HashMap`; hash/equals thay đổi có thể khiến không tìm lại được entry.

### Worst-case không giống average-case

Không được hứa mọi thao tác hash đều **O(1) tệ nhất**. Hash collision, cấu trúc bucket, phân bố key, bộ nhớ và GC làm chi phí thực tế tăng; trong Java hiện đại, `HashMap` có cơ chế xử lý một số bucket va chạm bằng cấu trúc cây khi đủ điều kiện, nhưng phân tích cuối cùng vẫn phụ thuộc loại khóa và hợp đồng của phiên bản JDK.

Do đó hãy viết “**O(N) trung bình/expected** cho grouping bằng hash” thay vì khẳng định “O(N) trong mọi trường hợp”.

## 8. Sắp xếp toàn bộ dữ liệu hay chỉ sắp kết quả nhóm?

### Sắp N bản ghi

```java
List<Sale> ordered = sales.stream()
    .sorted(Comparator.comparing(Sale::eventTime))
    .toList();
```

Một comparison sort thông dụng mất khoảng `O(N log N)` thời gian; `Stream.sorted()` là stateful operation và khi cần tạo kết quả sort đầy đủ thường phải giữ dữ liệu để sắp. Nếu `N` rất lớn, đây có thể là bước chi phối cả CPU lẫn RAM.

### Gom nhóm rồi sắp K kết quả

Nếu mục tiêu là “khu vực nào có doanh thu cao nhất”, không nhất thiết sort mọi giao dịch. Có thể:

```text
N sale -> groupingBy(region, sum) -> K group result
       -> sort K group result -> ranked report
```

Chi phí dự kiến:

\[
T = O(N + K\log K), \qquad
S_{\mathrm{aggregate+rank}} = O(K)
\]

không tính input nếu đã nạp vào RAM. Khi `K ≪ N`, giảm đáng kể chi phí sort.

**Không được đảo tùy ý phép group/sort.** Nếu yêu cầu “10 giao dịch mới nhất”, cần so sánh theo từng **giao dịch**, không thể group theo region rồi sort tổng tiền để tạo danh sách ấy.

### Top-T bằng heap

Nếu chỉ cần `T` kết quả đứng đầu trong `K` nhóm:

- Sort toàn bộ `K` nhóm: khoảng `O(K log K)` thời gian, `O(K)` bộ nhớ kết quả.
- Giữ heap kích thước `T`: khoảng `O(K log T)` thời gian, `O(T)` bộ nhớ ứng viên; cuối cùng có thể sort `T` kết quả để hiển thị.

`PriorityQueue` không bảo đảm FIFO cho phần tử có điểm bằng nhau. Phải dùng comparator có **tie-break xác định**, chẳng hạn tổng doanh thu giảm dần rồi mã vùng tăng dần. Với streaming, heap top-T có thể chỉ giữ T ứng viên, nhưng nếu ứng viên đã được công bố có thể bị sửa/thu hồi, cần giữ thêm state để xử lý correction. Không thể cắt bỏ mọi dữ liệu mà vẫn hỗ trợ mọi dạng truy vấn lịch sử.

## 9. Khử trùng lặp theo số ID duy nhất

Với tập `N` event và `D` ID duy nhất:

```java
Set<String> seen = new HashSet<>();
List<Event> unique = new ArrayList<>();

for (Event event : events) {
    if (seen.add(event.id())) {
        unique.add(event);
    }
}
```

- **Thời gian trung bình:** `O(N)` phép hash/insert.
- **Bộ nhớ trạng thái:** `O(D)` cho `seen`, cộng `O(D)` cho danh sách `unique` nếu lưu kết quả.
- **Nếu chỉ đếm unique:** có thể không cần danh sách, nhưng vẫn cần lưu những ID đã thấy để đếm chính xác, trừ khi dùng một phương pháp khác với giới hạn cụ thể.

Tuy nhiên, **dedup không đồng nghĩa conflict resolution**. Nếu cùng `eventId` có hai payload khác nhau, code trên chọn bản đầu gặp và bỏ bản sau. Kết quả phụ thuộc thứ tự đầu vào nếu không có chính sách phiên bản. Phải phân biệt bản lặp nguyên vẹn, sửa đổi hợp lệ và xung đột cần quarantine.

### Streaming và TTL

Trên luồng không giới hạn, giữ mọi ID mãi sẽ khiến `D` tăng theo thời gian. Nếu chỉ lưu ID trong TTL hoặc một cửa sổ, bộ nhớ phụ thuộc **số ID còn hoạt động**, không phải tổng ID từng xuất hiện từ trước.

Điều này tạo đánh đổi:

- TTL ngắn: RAM thấp hơn, nhưng duplicate đến muộn sau TTL có thể đi qua.
- TTL dài: giữ được nhiều lịch sử, nhưng RAM/state store/checkpoint lớn.
- Muốn dedup chính xác toàn lịch sử: thường cần kho lưu bền, unique constraint hoặc quy trình phân xử có phạm vi cụ thể; không thể giả định một `HashSet` in-memory là đủ.

Có thể dùng approximate distinct counting khi chỉ cần **ước lượng số phần tử duy nhất**; nhưng ước lượng không phù hợp để quyết định chính xác một payment ID đã được xử lý hay chưa.

## 10. Join: N, M và số dòng kết quả E

Giả sử có `N` giao dịch và `M` dòng trong bảng tham chiếu sản phẩm.

### 10.1. Nested-loop join

Cách đơn giản:

```text
for each sale in N:
    for each product in M:
        if sale.sku == product.sku:
            emit joined row
```

Có khoảng `N × M` lần so sánh khóa, thời gian `O(NM)` chưa tính công phát ra kết quả `E`. Nếu cả hai nguồn lớn, độ phức tạp này rất tốn kém.

### 10.2. Hash join

Chuẩn bị index của phía reference:

```text
Build index: M product rows -> Map<sku, product>
Probe:       N sale rows -> lookup sku
Emit:        E joined rows theo cardinality
```

Nếu mỗi SKU có đúng **một** dòng reference hợp lệ và hash có đặc tính tốt:

\[
T_{\mathrm{hashJoin}} = O(M+N+E)
\]

trong mô hình chi phí trung bình, với bộ nhớ build index khoảng `O(M)`. Với join many-to-one, `E ≤ N` cho inner join, còn left join kiểu mỗi sale tạo một outcome thì `E = N`.

**Không được nạp trùng SKU vào `Map.put` rồi mặc nhiên coi đây là join hợp lệ.** Bảng tham chiếu có khóa trùng nhưng payload khác cần chính sách phân xử, nếu không map sẽ âm thầm lấy bản cuối; một SQL join có thể phát nhiều dòng và nhân số tiền.

### 10.3. One-to-many và many-to-many

Gọi `m_i` là số dòng bên phải khớp với giao dịch thứ `i`, với inner join:

\[
E = \sum_{i=1}^{N} m_i.
\]

Nếu một khóa xuất hiện trong tất cả `N` giao dịch và tất cả `M` dòng tham chiếu, `E` có thể tiến tới `N × M`. Khi đó dù tìm khóa bằng hash nhanh, **chi phí tạo và lưu đầu ra vẫn rất lớn**.

Bộ nhớ kết quả materialized thường có thành phần `O(E)`, còn nếu phát ra streaming trực tiếp, bộ nhớ sinh kết quả có thể nhỏ hơn nhưng I/O và công xử lý downstream vẫn phụ thuộc `E`.

### 10.4. Sort-merge join và temporal join

Với hai nguồn chưa sắp, sort-merge join có thể cần khoảng:

\[
O(N\log N+M\log M+E)
\]

cho việc sắp và xuất kết quả. Nếu hai nguồn đã có thứ tự phù hợp, phần ghép có thể gần `O(N+M+E)`, tùy cardinality và xử lý bản ghi trùng khóa.

Với bảng tham chiếu versioned, mỗi key có `v_k` khoảng hiệu lực, cấu trúc `NavigableMap<Instant, Version>` có thể tra mốc bắt đầu bằng `floorEntry` trong khoảng `O(log v_k)`, **nếu đã chuẩn bị index đúng và kiểm tra validTo/overlap**. Đừng tra “phiên bản hiện tại” khi yêu cầu là giá trị có hiệu lực tại **event time**.

## 11. Cửa sổ thời gian và số trạng thái đang hoạt động

Trong streaming, tổng bản ghi từ khi hệ thống bắt đầu có thể tăng vô hạn. Vì vậy Big-O theo toàn bộ `N_{\mathrm{ever}}` không giúp dự toán RAM nếu state được dọn đúng.

Cần xem:

- `K_{\mathrm{active}}`: số khóa có sự kiện hoặc state còn sống;
- `W_{\mathrm{active}}`: số cửa sổ đang mở hoặc còn giữ vì late data;
- `Q_{\mathrm{active}}`: số cặp `(key, window)` thực sự có accumulator;
- `D_{\mathrm{active}}`: số event ID được giữ để dedup;
- `R_{\mathrm{active}}`: số kết quả/correction đang chờ sink xác nhận.

Nếu mỗi cặp chỉ giữ một accumulator kích thước bị chặn, bộ nhớ chính có dạng:

\[
S_{\mathrm{state}} =
O(Q_{\mathrm{active}} + D_{\mathrm{active}} + R_{\mathrm{active}}),
\]

chưa tính byte payload, index/reference, log/checkpoint và overhead của engine. `Q_{\mathrm{active}}` bị chặn trên bởi `K_{\mathrm{active}} × W_{\mathrm{active}}`, nhưng có thể nhỏ hơn nhiều nếu không phải khóa nào cũng hoạt động ở mọi cửa sổ.

### Tumbling window

Với cửa sổ 5 phút, mỗi sự kiện thuộc đúng một cửa sổ nếu event time hợp lệ và dùng khoảng `[start,end)`. Đưa `N` sự kiện vào keyed window rồi cộng có thời gian trung bình gần `O(N)`; bộ nhớ state theo số `Q` cặp (khóa, cửa sổ) còn giữ.

Nếu mỗi cửa sổ cần toàn bộ danh sách bản ghi để sort, bộ nhớ còn phụ thuộc số event giữ trong cửa sổ, không chỉ `Q`.

### Sliding window và hệ số F

Cửa sổ dài 10 phút, trượt mỗi phút làm một event có thể thuộc tối đa khoảng **10 cửa sổ** trong các thời điểm thông thường. Khi đó fan-out `F ≈ 10`:

\[
T_{\mathrm{updates}} = O(NF)
\]

và số cặp trạng thái có thể tăng tương ứng. Một framework có thể tối ưu bằng cách chia sẻ subwindow hoặc tích lũy theo pane, nhưng đó là **tối ưu cụ thể**, không phải đảm bảo của mọi thuật toán sliding window.

### Session window

Với session window, số phiên tạo ra phụ thuộc khoảng cách giữa các event theo từng key và quy tắc session gap. Sự kiện đến trễ có thể **nối hai session đã tách**, khiến cần merge/retract kết quả. Phân tích chi phí phải bao gồm số state session và chi phí hợp nhất, không chỉ số event đến.

### TTL, allowed lateness và watermark

Giữ state càng lâu để chấp nhận late event thì `W_{\mathrm{active}}` và `Q_{\mathrm{active}}` có thể càng lớn. Watermark giúp điều phối việc công bố/đóng cửa sổ theo event time nhưng không chứng minh sẽ không còn sự kiện trễ.

Một TTL quá ngắn có thể xóa cửa sổ trước khi chính sách lateness kết thúc; một TTL quá dài tăng RAM và kích thước checkpoint. Cần dự toán **đỉnh state khi backlog/backpressure**, không chỉ trung bình lúc hệ thống khỏe.

## 12. Phân tán: P worker không bảo đảm nhanh gấp P lần

Giả sử chia `N` sự kiện cho `P` partition. Nếu chia tương đối đều và mỗi worker thực hiện cùng lượng công `O(N/P)`, có thể tăng throughput. Nhưng thực tế còn:

- Chi phí shuffle dữ liệu qua mạng để gom cùng key;
- Chi phí serialize/deserialize, checkpoint và lưu state;
- Kích thước dữ liệu cần broadcast;
- Quá trình gộp partial aggregate;
- **Key skew** khiến một partition xử lý nhiều dữ liệu hơn các partition khác.

Gọi `N_i` là số event worker thứ `i` xử lý. Nếu các worker tương đương và chạy song song, thời gian phần công việc chia được thường bị chi phối bởi:

\[
T_{\mathrm{critical}} \gtrsim
\max_{1\le i\le P} T_i,
\]

với `T_i` thường tăng theo `N_i` và state của partition ấy, cộng overhead giao tiếp/điều phối. Khi một key nóng nhận 70% số sự kiện, phần lớn tải có thể dồn vào một partition, tạo bottleneck dù nhiều worker khác rảnh.

### Phân vùng theo khóa và số khóa phân bố

Hai input cùng `N=10^7` và `K=10^4` có thể rất khác nhau:

- **Phân bố tương đối đều:** mỗi key nhận khoảng 1.000 sự kiện.
- **Phân bố lệch:** một key nhận 7 triệu sự kiện, 9.999 key chia phần còn lại.

Cùng N, cùng K, cùng Big-O trung bình, nhưng throughput và p99 latency có thể khác nhau nhiều. Cần đo **nhóm lớn nhất**, top hot keys, tần suất theo partition, đỉnh state và thời gian checkpoint.

### Pre-aggregation cục bộ

Nếu phép gộp có tính kết hợp, có thể:

```text
Worker A: events -> partial Summary(key)
Worker B: events -> partial Summary(key)
Worker C: events -> partial Summary(key)
                   ↓
        Merge Summary theo key
                   ↓
                 Sink
```

Thay vì gửi mỗi event qua mạng, worker có thể gửi một summary cho từng key cục bộ. Khi mỗi partition có `K_i` khóa, lượng bản ghi trao đổi tiềm năng giảm từ khoảng `N` xuống `ΣK_i`; lợi ích phụ thuộc độ phân bố khóa và overhead. Không phải lúc nào cũng giảm nếu mỗi event là một key riêng.

**Điều kiện đúng:** summary phải giữ đủ thông tin để merge. Ví dụ trung bình phải giữ `(sum,count)`, không chỉ số trung bình; correction/retraction phải có quy tắc cập nhật. Với phép chọn “bản ghi mới nhất”, phải có comparator/sequence xác định thay vì chọn bản hoàn thành task sau cùng.

### Broadcast bảng tham chiếu

Một bảng nhỏ `M` dòng có thể được broadcast cho `P` worker, cho lookup local nhanh nhưng tổng số bản copy trong toàn hệ thống có thể gần `P×M` (cộng overhead). Nếu reference lớn, phân vùng reference hoặc dùng remote lookup có thể hợp lý hơn; đổi lại tăng shuffle, network latency hoặc áp lực tới kho tham chiếu.

Khi reference được cập nhật, phải đồng bộ version giữa worker; một bản ghi chạy bằng v1 và bản ghi tương tự bằng v2 có thể đổi category/amount, ngay cả khi thuật toán join là `O(1)`.

## 13. Backpressure: số bản ghi trên giây chưa đủ

Pipeline có tốc độ nhận `λ` (event/giây) và tốc độ xử lý khả dụng `μ` (event/giây). Nếu `λ > μ` trong một khoảng thời gian, backlog có xu hướng tăng theo độ lệch giữa hai tốc độ. Khi backlog tăng:

1. Độ trễ processing time tăng so với event time.
2. Số event nằm trong queue/buffer tăng; RAM hoặc dung lượng hàng đợi tăng.
3. Nhiều cửa sổ/state có thể bị giữ lâu hơn vì watermark chậm.
4. Tra cứu reference theo “current processing time” dễ lệch với bản có hiệu lực theo event time.
5. Checkpoint hoặc snapshot state có thể mất thêm thời gian.

Không dùng một công thức Big-O đơn lẻ để dự đoán backpressure. Cần đo **tốc độ vào/ra**, queue depth, CPU, heap, GC, I/O, event-time lag, checkpoint duration và số cửa sổ đang hoạt động.

Nếu tốc độ vào trung bình thấp hơn tốc độ ra nhưng input đến theo burst, vẫn có thể có đỉnh backlog và p99 latency đáng kể. Trong một hệ thống có nhiều stage, thông lượng toàn pipeline bị chi phối bởi **stage chậm nhất hoặc điểm nghẽn tài nguyên**, không phải tổng thông lượng lý thuyết của các stage.

### Các cách giảm tải mà vẫn đúng ngữ nghĩa

| Biện pháp | Lợi ích | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Filter sớm | Giảm N cho downstream | Predicate không phụ thuộc trường được tính sau và không mất audit |
| Aggregate cục bộ | Giảm số dòng shuffle | Hàm merge đúng, không làm mất chi tiết cần correction |
| Index reference | Giảm lookup quét M dòng | Khóa duy nhất, snapshot/version phù hợp |
| Chọn top-T bằng heap | Tránh sort toàn bộ K nhóm | Chính sách tie và dữ liệu sửa đổi/đến trễ |
| Giới hạn TTL | Hạn chế state lâu dài | Không vi phạm dedup/late-event contract |
| Tăng partition | Tăng song song khi có tải phân phối được | Kiểm tra key skew, network và merge overhead |
| Spill ra disk | Tránh OOM khi state/list quá lớn | I/O và độ trễ tăng, tính nhất quán vẫn phải đúng |
| Batch lookup/cache | Giảm network round-trip | Cache gắn version, không dùng dữ liệu tham chiếu cũ sai |

## 14. Bộ nhớ thật: đừng ước lượng chỉ bằng sizeof(value)

Giả sử giữ `K` entry trong `HashMap<String, Summary>`. Mỗi entry thường tiêu tốn nhiều hơn số byte của key và count:

- Object của map/node/bucket và tham chiếu;
- Object `String` và dữ liệu ký tự hoặc các object tạo key;
- `Summary` hoặc accumulator;
- `BigDecimal` và phần biểu diễn số nội bộ;
- Padding/alignment, header object và đặc điểm JVM;
- Bộ đệm của collector, stream, hash table resizing, snapshot/copy;
- Các object còn được tham chiếu từ input, queue, log và checkpoint.

Vì vậy **`O(K)` không có nghĩa “mỗi khóa chỉ 8 byte”**. Nếu `K` tăng từ 1.000 lên 10 triệu, overhead entry và allocation có thể trở thành yếu tố lớn hơn phép cộng tiền.

### Minh họa tương phản N và K

| Kịch bản | N trong batch | K khóa duy nhất | State count/sum theo key | Rủi ro nổi bật |
| --- | ---: | ---: | --- | --- |
| Doanh thu theo 20 vùng | 10.000.000 | 20 | `O(20)` accumulator | CPU đọc/parse và I/O chi phối |
| Doanh thu theo 1 triệu khách | 10.000.000 | 1.000.000 | `O(10^6)` accumulator | RAM, GC, checkpoint, hotspot |
| Group theo event ID | 10.000.000 | Gần 10.000.000 | Gần `O(N)` state | Group-by ít giảm kích thước dữ liệu |
| Group và giữ list của 20 vùng | 10.000.000 | 20 | `O(N+K)` reference | List giữ toàn bộ N bản ghi |
| 20 vùng trong 12 cửa sổ còn mở | Theo tốc độ stream | Tối đa 20 khóa vùng | Tối đa 240 cặp nếu mọi vùng hoạt động | State retention và lateness |
| 1 triệu khách trong 12 cửa sổ | Theo tốc độ stream | 1.000.000 | Lý thuyết tối đa 12 triệu cặp | Cardinality cao, state store có thể rất lớn |

Các con số minh họa để làm rõ **hình dạng độ phức tạp**, không phải benchmark RAM cụ thể. Muốn cấp phát máy, cần đo byte thực tế/key, số key tại đỉnh, tần suất cập nhật, snapshot/checkpoint và hệ số an toàn.

### Từ Big-O sang dự toán tài nguyên

Một cách thực dụng là đo trên mẫu đại diện:

1. Xác định số bản ghi `N_sample` và số khóa `K_sample`; đo nhóm lớn nhất.
2. Đo heap còn sống sau GC, peak heap, allocation rate và thời gian xử lý.
3. So sánh hai mẫu có **cùng N nhưng K khác nhau**, và hai mẫu có **cùng K nhưng N khác nhau**.
4. Dự toán tăng trưởng bằng mô hình có thành phần `aN + bK + cQ + dE`, với các hệ số **được đo** và có giới hạn tin cậy.
5. Dành ngân sách cho burst, checkpoint, fan-out, buffer, JVM overhead và phiên bản chạy song song.
6. Lặp lại sau thay đổi collector, DTO, rule, reference hay số partition.

Không lấy một mẫu dữ liệu phân bố đều để ngoại suy vô điều kiện cho hệ thống bị skew mạnh hoặc nhiều late event.

## 15. Lựa chọn cấu trúc theo mục tiêu

Bảng tổng hợp sau là ước lượng điển hình **trong RAM**, với khóa băm có tính chất tốt và input hợp lệ. `S` là bộ nhớ **bổ sung của công đoạn**, không nhất thiết gồm toàn bộ input/sink.

| Nhu cầu | Phương án | Thời gian dự kiến | State/bộ nhớ dự kiến |
| --- | --- | --- | --- |
| Đọc và chuẩn hóa từng dòng | `map`, `filter` | `O(N)` × chi phí mỗi record | `O(1)` nếu phát trực tiếp |
| Materialize kết quả lọc | `filter().toList()` | `O(N)` | `O(N')` |
| Đếm theo Boolean | `partitioningBy(p, counting())` | `O(N)` | `O(1)` |
| Gom mọi dòng vào list theo khóa | `groupingBy(key)` | Trung bình `O(N)` | `O(N+K)` |
| Count/sum theo khóa | `groupingBy(key, downstream)` | Trung bình `O(N)` | `O(K)` |
| Dedup ID chính xác | `HashSet` / keyed state | Trung bình `O(N)` | `O(D)` |
| Sort N bản ghi | `sorted(comparator)` | Thông thường `O(N log N)` | Có thể `O(N)` khi materialize |
| Sort K nhóm đã tính | Sort `Map.Entry` | Thông thường `O(K log K)` | `O(K)` |
| Top-T từ K nhóm | Heap kích thước T | Thường `O(K log T)` | `O(T)`, chưa tính đầu vào nhóm |
| Nested-loop join | Quét N × M | `O(NM+E)` | Phụ thuộc cách lưu kết quả |
| Hash join với reference | Build M, probe N | Trung bình `O(M+N+E)` | `O(M)` + output nếu giữ |
| As-of lookup theo key | `floorEntry` trên `v_k` bản | `O(log v_k)` mỗi query | `O(M)` history/index |
| Tumbling keyed aggregate | Một update mỗi event | Trung bình `O(N)` trong phạm vi đo | `O(Q_{\mathrm{active}})` |
| Sliding keyed aggregate | Event vào F cửa sổ | Thường `O(NF)` nếu không chia sẻ pane | Theo cặp key-window đang sống |
| Nhiều nhãn bằng `flatMap` | F assignment mỗi event | `O(NF)` | Theo việc materialize hay aggregate |
| Partial aggregate phân tán | Local + merge | Local theo N_i, merge theo số partial keys | Theo `ΣK_i` và state mỗi worker |

Không áp bảng này một cách máy móc cho các operator có side effect, lookup ngoài hệ thống, comparator đắt, source vô hạn hoặc yêu cầu chính xác cao với late correction. Khi một bước sinh `E` dòng, **N của downstream chính là E**, không còn là N đầu vào trước join.

## 16. Kiểm chứng complexity và tính đúng đắn bằng thí nghiệm có kiểm soát

Muốn xác minh thiết kế, hãy thay đổi **một biến tại một thời điểm**:

| Thí nghiệm | Cố định | Thay đổi | Điều cần quan sát |
| --- | --- | --- | --- |
| Group key ít/nhiều | `N` và payload size | `K` từ 10 đến gần N | Heap, allocation, checkpoint |
| Scale theo N | `K`, phân bố key | `N` tăng 10 lần | CPU/throughput, số lần xử lý |
| Key skew | `N` và `K` | Phân bố đều → 1 hot key | Max partition lag, p99 latency |
| Join cardinality | `N, M` | Số reference match mỗi key | `E`, output bytes, doanh thu |
| Top-T | `K` | `T` nhỏ → lớn | CPU heap/sort, RAM ứng viên |
| Sliding windows | N, K | `F` và allowed lateness | Q active, CPU update/state |
| Snapshot/reference | `N` | `M` và số version hiệu lực | Bộ nhớ index, latency lookup |
| Parallelism | `N, K`, skew | `P` worker | Speedup thực, overhead shuffle/merge |
| TTL | Tốc độ event | Retention ngắn/dài | State bytes và duplicate đến muộn |

**Không đánh đổi kết quả đúng lấy benchmark đẹp.** Mỗi thay đổi thuật toán phải chạy bộ bất biến dữ liệu:

1. **Conservation:** số bản ghi được nhận ở ranh giới xác định bằng tổng accepted/rejected/quarantined theo cách phân loại không chồng lấp.
2. **Group total:** nếu mỗi bản ghi hợp lệ thuộc đúng một nhóm, tổng `count` theo nhóm bằng số bản ghi đã chấp nhận sau dedup.
3. **Amount total:** tổng `BigDecimal` theo group bằng tổng amount hợp lệ theo chính sách làm tròn và currency.
4. **Join cardinality:** nếu hợp đồng many-to-one, mỗi input tạo tối đa một matched row; có metric riêng cho unmatched.
5. **Replay/idempotency:** phát lại cùng ID và cùng version không tăng đóng góp; correction đổi nhóm phải trừ cũ cộng mới.
6. **Partition invariance:** cùng multiset dữ liệu, chia khác partition hoặc thay encounter order không đổi tổng nhóm khi phép gộp được thiết kế kết hợp đúng.
7. **Top-T semantics:** các phần tử ở ranh giới đồng điểm tuân theo tie-break xác định, không theo lịch worker hoàn thành.
8. **Reference version:** cùng input và cùng snapshot/rule version tạo cùng kết quả; nếu version khác phải giải thích phần lệch.

### Test tăng K nhưng không tăng N

Một kiểm thử hữu ích: tạo hai batch cùng 100.000 bản ghi, nhưng batch A chỉ có 10 `regionKey`, batch B có 90.000 `customerId` khác nhau. Sau `groupingBy(counting())`, batch A cần khoảng 10 accumulator, batch B khoảng 90.000 accumulator. Đây là ví dụ trực tiếp cho nhận định **độ phức tạp bộ nhớ theo K, không chỉ theo N**.

### Test join trước và sau khi tăng cardinality

Cho 1.000 sales, mỗi sale match đúng một product reference: `E=1.000`. Sau đó thêm hai hàng tham chiếu trùng SKU cho mỗi product, nếu dùng join many-to-many `E` có thể thành 3.000. Nếu metric doanh thu tăng gấp ba, đó là lỗi **hợp đồng dữ liệu**, không phải chỉ vấn đề hiệu năng. Phải phát hiện khóa trùng/độ lớn join trước khi tính tiền.

### Các phép đo vận hành cần công bố

Ít nhất nên có:

- `input_events_total`, `output_events_total`, `join_output_rows`, `quarantine_total`;
- `distinct_group_keys`, `active_key_window_pairs`, `active_dedup_ids`;
- `max_group_size`, `hot_key_fraction`, số lượng key theo partition;
- `heap_used_bytes`, `allocation_rate`, `gc_pause`, `state_store_bytes`;
- `processing_latency`, `event_time_lag`, `backpressure_queue_depth`;
- `checkpoint_size`, `checkpoint_duration`, `late_event_count`;
- `reference_version` và `rule_version` của kết quả.

Metric phải có phạm vi đo thống nhất. Số key trong một batch, số key còn sống trong streaming state và số key từng xuất hiện từ khi hệ thống khởi động là **ba đại lượng khác nhau**.

## 17. Bài tập vận dụng

Một nền tảng thương mại điện tử triển khai pipeline:

```text
raw orders
  → validate / normalize
  → dedup theo eventId
  → join product reference
  → filter paid
  → group theo (region, category, windowStart)
  → aggregate amount/count
  → top 20 category-region theo doanh thu
  → sink có cập nhật kết quả
```

Giả sử một batch có 30 triệu event, 25 triệu ID duy nhất, 5.000.000 sản phẩm trong reference, 50 vùng, 200 category, và cửa sổ thời gian 5 phút. Hệ thống chạy song song trên 16 partition. Một số vùng cực kỳ nóng, sự kiện có thể đến trễ tới nhiều giờ và product reference thay đổi phiên bản theo thời điểm hiệu lực.

Yêu cầu:

1. Đặt các biến `N, N', K, M, D, E, P, W, Q, T` tại **đúng ranh giới** của pipeline. Không mặc định K là 50: cần xét tổ hợp `(region, category, windowStart)`.
2. Ước lượng thời gian/bộ nhớ của dedup, chuẩn bị reference, hash join, grouping và top-T; ghi rõ các giả định cần để kết luận `O(N)` trung bình.
3. Phân tích hai trường hợp: mỗi event match tối đa một reference, và mỗi event có thể match ba reference. Cho biết thay đổi nào tác động lên `E` và các phép tổng phía sau.
4. So sánh ba cách nhóm: giữ `List<Order>` theo khóa, dùng `count/sum accumulator`, và quét lại toàn bộ N theo từng K. Phân tích khi `K≪N` và khi `K≈N`.
5. Chọn một chiến lược top 20: sort toàn bộ nhóm hay heap kích thước T; thiết kế tie-break để replay có kết quả nhất quán.
6. Dự toán số cặp key-window hoạt động dưới chính sách allowed lateness nhiều giờ; giải thích vì sao TTL state không nên tính chỉ bằng “một cửa sổ 5 phút”.
7. Phân tích key skew khi 70% sự kiện tập trung vào một khu vực, đề xuất partial aggregate hoặc phân vùng lại và những điều kiện để không double count.
8. Đề xuất ít nhất sáu metric tài nguyên và bốn bất biến chất lượng dữ liệu cho job batch, streaming và distributed.
9. Thiết kế ba bộ dữ liệu thử: (a) cùng N khác K; (b) cùng N, K nhưng phân bố khóa khác nhau; (c) cùng N, M nhưng số dòng kết quả join khác nhau.
10. Đề xuất cách kiểm chứng trước/sau tối ưu để chứng minh đã giảm CPU/RAM thực sự mà không thay đổi số tiền, số lượng hay quyết định giải quyết duplicate/correction.

**Tiêu chí hoàn thành:** người đọc bản thiết kế có thể trả lời **bao nhiêu dòng được duyệt, bao nhiêu khóa được giữ, bao nhiêu dòng được sinh sau join, bao nhiêu cửa sổ đang sống và tài nguyên nào là điểm nghẽn thực tế**; các giả định và giới hạn của mỗi ước lượng đều được nêu rõ.

## Ghi nhớ

**Số bản ghi N quyết định lượng công việc đi qua pipeline; số khóa K thường quyết định bộ nhớ của trạng thái nhóm.** Nhưng một phép join có thể sinh `E` dòng, streaming có thể giữ `Q` cặp key-window và `D` ID dedup, còn hệ thống phân tán chịu ảnh hưởng của `P` worker, key skew, shuffle và checkpoint. Không đánh đồng `O(N)` trung bình của `groupingBy` với “luôn nhanh” hoặc “ít RAM”.

Trong DATA_PROCESSING, hãy chọn cấu trúc theo mục tiêu: xử lý từng dòng khi có thể; chỉ giữ accumulator thay vì toàn list nếu cần tổng; chuẩn bị bảng tham chiếu trước join; sort K nhóm thay vì N dòng khi phù hợp; dùng heap cho top-T có hợp đồng; giới hạn keyed/window state theo thời gian và kiểm chứng hiệu quả bằng metric thực. **Phân tích tốt phải chỉ ra biến nào đang tăng, tài nguyên nào bị giữ và kết quả nào buộc phải bảo toàn**.

