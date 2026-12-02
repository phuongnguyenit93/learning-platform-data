# Tổng hợp cục bộ trước khi hợp nhất toàn cục

> **Chương:** Xử lý phân tán  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời xử lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một nền tảng thương mại điện tử nhận 100 triệu giao dịch mỗi ngày từ nhiều partition. Mục tiêu là tính **số giao dịch và doanh thu theo (khu vực, đơn vị tiền tệ, cửa sổ 5 phút)**. Nếu mỗi worker gửi toàn bộ các giao dịch đã chuẩn hóa đến một worker tổng hợp theo khóa, mạng phải mang gần như toàn bộ dữ liệu qua bước **shuffle**. Nhưng nhiều giao dịch cùng khu vực và cùng cửa sổ đã nằm ngay trên worker nguồn: có thể cộng chúng **trước khi truyền**, rồi chỉ gửi bản tóm tắt có kích thước nhỏ cho mỗi khóa cục bộ.

Đó là ý tưởng **tổng hợp cục bộ trước khi hợp nhất toàn cục** (*local/partial aggregation before global aggregation*), thường được gọi là *pre-aggregation* hoặc *combiner* trong các hệ thống xử lý dữ liệu phân tán. Một phép gộp đúng có thể giảm số bản ghi qua mạng, giảm số object và giảm lượng công việc của stage toàn cục. Tuy nhiên, việc “gộp bớt dữ liệu” **không mặc nhiên giữ đúng kết quả**: trung bình, trùng ID, giá trị đến muộn, cập nhật revision, phép join nhân dòng, top-K và các phép toán phụ thuộc thứ tự đều cần điều kiện riêng.

**Nguyên tắc cốt lõi:** chỉ thay các bản ghi gốc bằng một **trạng thái tổng hợp đủ thông tin** (*sufficient partial state*) khi có một phép hợp nhất trả đúng cùng kết quả nghiệp vụ như xử lý tất cả bản ghi một lần tại cùng một ranh giới logic. Trong hệ thống có retry, chỉ đúng về công thức toán học chưa đủ: còn phải bảo đảm mỗi đóng góp được tính **đúng một lần theo hợp đồng** hoặc có cơ chế bù trừ tương ứng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả luồng **map/normalize → local aggregate → shuffle theo key → global merge → finalize → sink**, và chỉ ra bước nào giảm dữ liệu mạng.
2. Phân biệt **số bản ghi N**, **số khóa toàn cục K**, **số khóa xuất hiện tại từng worker Kᵢ**, **số partial được truyền M** và **số worker P**.
3. Thiết kế accumulator hỗ trợ `add(record)`, `merge(partial)` và `finish()`, đồng thời giải thích tính kết hợp, phần tử đơn vị và vai trò của tính giao hoán.
4. Gộp đúng `count`, `sum`, `min/max` và **trung bình có trọng số theo số bản ghi**; nhận ra các phép không thể gộp bằng một scalar đơn giản.
5. Viết ví dụ Java 17 sử dụng `record`, `HashMap.merge`, `BigDecimal`, `Map.copyOf` và Stream API để so sánh tổng hợp trực tiếp với hai tầng cục bộ/toàn cục.
6. Ước lượng lợi ích và overhead khi `Kᵢ ≪ Nᵢ`, khi cardinality cao, khi có *hot key*, khi nhiều partition và khi partial state lớn.
7. Đặt pre-aggregation đúng vị trí tương đối với validation, dedup, filter, join/enrichment, window và correction.
8. Thiết kế checkpoint, idempotency, fencing, watermark, TTL và kiểm thử để tránh cộng trùng partial khi chạy lại worker hoặc cập nhật kết quả.
9. Đo hiệu quả bằng số byte shuffle, tỷ lệ giảm partial, peak state, CPU, checkpoint, độ trễ và **bất biến kết quả**.

## 2. Từ hàng triệu sự kiện sang vài bản tổng hợp theo khóa

Giả sử worker 0 nhận:

```text
eventId   region   amount
e01       HCM      100.00
e02       HN        30.00
e03       HCM       50.00
e04       HCM       25.00
```

Thay vì gửi bốn dòng tới stage hợp nhất, worker 0 có thể phát:

```text
key=HCM, count=3, sum=175.00, min=25.00, max=100.00
key=HN,  count=1, sum=30.00,  min=30.00, max=30.00
```

Worker 1 có thể nhận các giao dịch khác và phát partial cho chính các key đó:

```text
key=HCM, count=2, sum=80.00, min=20.00, max=60.00
key=HN,  count=1, sum=70.00, min=70.00, max=70.00
```

Stage toàn cục chỉ cần gộp hai partial HCM và hai partial HN:

```text
HCM: count = 3 + 2 = 5
     sum   = 175.00 + 80.00 = 255.00
     min   = min(25.00, 20.00) = 20.00
     max   = max(100.00, 60.00) = 100.00

HN:  count = 1 + 1 = 2
     sum   = 30.00 + 70.00 = 100.00
```

Ví dụ này chưa xét window/currency, nhưng minh họa nguyên tắc: **không cần chuyển từng event nếu kết quả cuối chỉ cần một số ít thống kê có thể merge**.

### Sơ đồ pipeline

```mermaid
flowchart TD
    S["Dữ liệu nguồn N bản ghi"] --> P0["Worker 0: parse → normalize → local aggregate"]
    S --> P1["Worker 1: parse → normalize → local aggregate"]
    S --> P2["Worker 2: parse → normalize → local aggregate"]
    P0 -->|K0 partial theo key| H["Shuffle / repartition theo key"]
    P1 -->|K1 partial theo key| H
    P2 -->|K2 partial theo key| H
    H --> G["Global merge: một summary cho mỗi key"]
    G --> V["Finalize: average, output version, validation"]
    V --> O["Commit / publish sink"]
```

**Lưu ý:** “local” là phạm vi worker/task/partition **trước mạng**, không nhất thiết là một process vật lý duy nhất. “Global” là bước hợp nhất trên **tất cả dữ liệu của phạm vi và phiên bản được giao**, có thể tiếp tục chạy phân tán theo key; không nhất thiết là một máy chủ gom hết mọi key.

## 3. Chọn biến để phân tích hiệu quả

Đặt:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `N` | Số bản ghi thuộc một batch hoặc phạm vi đo được xác định |
| `P` | Số worker/task/partition nguồn trước shuffle |
| `Nᵢ` | Số bản ghi được worker `i` nhận trong phạm vi đó |
| `K` | Số khóa tổng hợp khác nhau trên **toàn bộ** dữ liệu |
| `Kᵢ` | Số khóa xuất hiện ở worker `i` |
| `M = ΣᵢKᵢ` | Số partial output nếu mỗi worker phát đúng **một partial cho mỗi key** |
| `Q` | Số cặp `(key, window)` đang có keyed/window state trong stream |
| `Sᵣ` | Kích thước trung bình một record cần shuffle, tính theo byte |
| `Sₚ` | Kích thước trung bình một partial cần shuffle, tính theo byte |
| `F` | Hệ số fan-out nếu một event đóng góp vào nhiều group/window |
| `R` | Số epoch/batch flush partial trong một khoảng, nếu local state phải flush nhiều lần |

Khi một event thuộc đúng một khóa trong phạm vi tổng hợp, và mỗi worker chỉ phát một partial cho mỗi key của mình:

\[
\sum_{i=1}^{P}N_i=N,
\qquad K\le M=\sum_{i=1}^{P}K_i\le N.
\]

Bất đẳng thức trên cần điều kiện: không phát partial rỗng, mỗi local key có ít nhất một record và không đếm cùng input vào nhiều nhóm. Nếu một sự kiện có thể đóng góp cho `F` cửa sổ hoặc nhãn, tổng **đóng góp** có thể lên tới khoảng `NF`, lúc đó cần đặt lại biến ở ranh giới sau fan-out.

Không nên gọi `M` là “số bản ghi nguồn còn lại”: đó là **số partial result**; mỗi partial có thể đại diện cho hàng nghìn sự kiện.

### Byte mạng mới là metric quan trọng

Không thể khẳng định giảm số message luôn giảm tổng byte nếu partial rất lớn.

- Không pre-aggregate: khoảng `N × Sᵣ` byte shuffle, chưa tính overhead.
- Có pre-aggregate: khoảng `M × Sₚ` byte shuffle, cộng overhead tạo key, state, serialize và flush.

Với partial nhỏ và `M ≪ N`, lợi ích có thể rất lớn. Nhưng với `Kᵢ ≈ Nᵢ`, mỗi event tạo một key riêng, `M≈N`; partial có thêm metadata nên **byte shuffle có thể còn tăng**. Quyết định bật combiner cần dựa trên cardinality thực và số byte đo được.

### Khi local state được flush nhiều lần

Trong streaming hoặc batch dùng spill, worker có thể không giữ summary cho cả phạm vi: nó flush nhiều lần, tạo **nhiều partial cho cùng một key**. Khi đó `M` thực là tổng số partial được phát qua mọi lần flush, không nhất thiết bằng `ΣKᵢ` cho toàn bộ epoch. Nếu gọi `Kᵢ,r` là số khóa trong flush r của worker i:

\[
M=\sum_i\sum_r K_{i,r}.
\]

Tổng số partial vẫn có thể thấp hơn số record, nhưng phụ thuộc buffer size, memory quota, flush cadence và việc key tái xuất hiện qua các lần flush.

## 4. Điều kiện toán học để phép gộp đúng

Mô hình một phép tổng hợp gồm ba hoạt động:

1. `add(state, record)`: đưa bản ghi vào state cục bộ.
2. `merge(stateA, stateB)`: hợp nhất hai state từ những tập đóng góp **không chồng lấp** hoặc đã được dedup đúng.
3. `finish(state)`: tính kết quả cuối cho sink, ví dụ trung bình từ `sum/count`.

Nếu `⊕` là phép merge và `e` là trạng thái đơn vị, một thiết kế tốt thường có:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\quad\text{(kết hợp)}
\]

\[
a\oplus e=e\oplus a=a
\quad\text{(phần tử đơn vị)}.
\]

Đây là cấu trúc thường được gọi là một *monoid* khi tập trạng thái đóng dưới phép merge. Nếu thứ tự kết quả partial không được bảo đảm, một điều kiện bổ sung hữu ích là:

\[
a\oplus b=b\oplus a
\quad\text{(giao hoán)}.
\]

**Tính kết hợp** cho phép đặt ngoặc gộp lại. **Tính giao hoán** cho phép đổi thứ tự partial. Nhiều framework có thể merge các partial theo cây, theo thời điểm worker hoàn thành hoặc sau retry; nếu phép merge không giao hoán, thứ tự ấy phải được quản lý bằng một hợp đồng riêng.

### Phép merge đúng không đồng nghĩa duplicate-safe

Cộng số là kết hợp và giao hoán, nhưng **không idempotent**:

\[
a + a \ne a
\]

nếu `a≠0`. Gửi lại một partial `sum=100` hai lần vẫn làm global sum tăng 200, dù cả hai lần đều dùng phép cộng “đúng”.

Trong distributed processing cần phân biệt:

- **Merge correctness:** hợp nhất các tập đóng góp đã xác định và không trùng cho ra kết quả đúng.
- **Delivery correctness:** retry/rebalance không khiến cùng tập đóng góp được tính hai lần.
- **Publication correctness:** sink nhận đúng một kết quả final hoặc bản cập nhật có version, không lấy nhiều snapshot rồi cộng chồng.

### Tính bất biến của state khi merge

Một partial đã phát nên là **snapshot bất biến hoặc được chuyển quyền sở hữu rõ ràng**. Nếu worker tiếp tục sửa chung object `Accumulator` sau khi gửi, global merge có thể nhìn thấy dữ liệu thay đổi giữa chừng, tạo race hoặc sai số liệu. Khi truyền qua mạng, serialize thường tạo bản độc lập, nhưng trong Java local simulation vẫn phải bảo vệ ownership.

## 5. Những thống kê nào gộp được?

| Nhu cầu | Partial state đủ dùng | Phép hợp nhất | Chú ý |
| --- | --- | --- | --- |
| Count | `count` | Cộng count | Mỗi logical record đóng góp đúng một lần; kiểm tra tràn |
| Sum số tiền | `sum` | Cộng theo cùng currency/scale | `BigDecimal`, rounding/correction |
| Min/max | `min`/`max` | Lấy min/max | Comparator và null/empty group rõ |
| Average | `(sum,count)` | Cộng sum và count, **chia ở cuối** | Không lấy trung bình của hai average chưa trọng số |
| Weighted average | `(Σwx,Σw)` | Cộng hai tổng | Quy tắc weight/currency và zero-weight |
| Variance | State có đủ count/mean/M2 | Dùng công thức merge ổn định | Không chỉ merge hai độ lệch chuẩn |
| Distinct exact | Set ID hoặc cấu trúc dedup có đủ identity | Union set | Dễ chiếm bộ nhớ theo số ID duy nhất |
| Approximate distinct | Sketch có phép merge tương thích | Merge sketch | Có sai số; không dùng quyết định payment ID chính xác |
| Top-T | Cần điều kiện phân vùng/score đặc biệt | Không tự mặc định local top-T đủ | Key xuất hiện nhiều worker có thể bị loại sai |
| Median/percentile exact | Cần đủ phân bố hoặc state đặc biệt | Không thể chỉ cộng các median | Có thể dùng mergeable sketch với sai số được công bố |
| First/last theo revision | `(version,value,tie-break)` | Chọn winner theo comparator xác định | Không dựa vào worker hoàn thành sau |
| Nối chuỗi theo input | Sequence/ordering state | Merge theo thứ tự có nghĩa | Không giao hoán, thường tăng state |

### Sai lầm kinh điển: trung bình của các trung bình

Worker A có 100 giao dịch, trung bình 10. Worker B có một giao dịch, trung bình 100.

Nếu lấy trung bình hai average:

\[
(10+100)/2=55
\]

thì **sai**. Trung bình toàn cục đúng:

\[
(100\times10+1\times100)/(100+1)
=1100/101\approx10.89.
\]

Partial đúng là `(sum=1000,count=100)` và `(sum=100,count=1)`. Chỉ sau khi hợp nhất `(1100,101)` mới tính trung bình.

### Sai lầm khác: top-T theo worker rồi trộn

Worker A có key X điểm 100 và key Z điểm 99; worker B có key Y điểm 100 và Z điểm 99. Mỗi worker chọn top-1 cục bộ sẽ chỉ gửi X hoặc Y. Nhưng tổng điểm toàn cục:

```text
X = 100
Y = 100
Z =  99 + 99 = 198  ← top-1 toàn cục!
```

Z bị mất vì không lọt vào **top-1 tại worker nào**. Vì vậy không được tùy tiện lấy local top-T rồi merge làm global top-T khi **một khóa có đóng góp ở nhiều worker**. Chỉ có thể cắt ứng viên cục bộ an toàn dưới những điều kiện/phép chặn được chứng minh, hoặc khi mọi key được phân vùng duy nhất vào một owner, hay khi giữ đủ upper bounds.

## 6. Chọn đúng khóa tổng hợp trước khi tối ưu

Một key không chỉ là `region`. Với pipeline doanh thu, khóa có thể gồm:

```text
(tenantId, currency, region, windowStart, ruleVersion)
```

Nếu bỏ `currency`, tổng `100 USD + 100 VND` thành 200 một đơn vị không rõ nghĩa. Nếu bỏ `tenantId`, các khách hàng/tenant bị trộn. Nếu bỏ `windowStart`, dữ liệu 10:00 và 10:05 bị cộng cùng nhóm. Nếu rule hoặc bảng tham chiếu thay đổi, partial cũ và mới có thể dùng logic khác nhau.

Trong Java 17, một `record` bất biến thích hợp:

```java
record WindowKey(
    String region,
    String currency,
    Instant windowStart
) {}
```

Trong pipeline đa tenant, thêm tenant/rule version nếu cần theo hợp đồng. Không dùng object key mutable sau khi cho vào `HashMap`; hash/equals thay đổi có thể khiến không tìm lại được nhóm.

### Chuẩn hóa trước khi tạo key

`hcm`, `HCM` và `" HCM "` có thể là cùng một khu vực theo chính sách. Nếu worker A tổng hợp theo `"hcm"`, worker B theo `"HCM"`, hai partial có thể bị phân thành hai khóa khác nhau và không tự hợp nhất.

Cần chốt `normalizationVersion` và áp dụng thống nhất: kiểu dữ liệu, timezone/UTC, mã vùng, currency, null handling, mã tham chiếu và phép làm tròn.

### Có nên group trước join?

Không có một vị trí đúng cho mọi join. Nếu kết quả phải nhóm theo `productCategory` nhưng category chỉ biết sau join theo SKU, không thể aggregate theo category trước khi join mà không giữ đủ thông tin để phân bổ. Có thể aggregate theo `SKU` trước join **nếu** join là many-to-one, cùng phiên bản tham chiếu hợp lệ và phép phân bổ về category là tuyến tính; nhưng nếu bảng reference one-to-many, filter/revenue split hoặc interval validity theo event time khác nhau, pre-aggregation trước join có thể **làm sai kết quả**.

**Quy tắc:** chỉ đẩy aggregate lên trước join/filter/transform khi chứng minh được các phép biến đổi **giao hoán** hoặc summary vẫn mang đủ thông tin cần cho bước sau.

## 7. Java 17: mô phỏng ba worker và global merge

Ví dụ sau triển khai hai tầng bằng Java 17, không cần framework phân tán. Nó minh họa cách worker nhận các phân vùng đầu vào **không chồng lấp**; mỗi worker giữ một `Map<WindowKey,Summary>` cục bộ; global merge gom partial theo cùng key rồi tạo kết quả cuối. Bài dùng `BigDecimal` để giữ phép cộng tiền chính xác, tách tiền theo currency và gán event-time vào cửa sổ 5 phút.

Dữ liệu có 12 giao dịch, ba worker, năm khóa toàn cục. Số partial theo worker tương ứng 2, 3 và 3, tổng **8 partial thay cho 12 record**. Quy mô nhỏ chỉ để dễ xác minh; lợi ích thực tế phải đo theo số byte, CPU và cardinality.

Lưu thành `LocalThenGlobalAggregationDemo.java`, chạy với Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Stream;

public class LocalThenGlobalAggregationDemo {
    record Sale(
        String eventId, String region, String currency,
        BigDecimal amount, Instant eventTime
    ) {
        Sale {
            Objects.requireNonNull(eventId, "eventId");
            region = Objects.requireNonNull(
                region, "region").strip().toUpperCase(Locale.ROOT);
            currency = Objects.requireNonNull(
                currency, "currency").strip().toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(
                amount, "amount").setScale(
                    2, RoundingMode.UNNECESSARY);
            Objects.requireNonNull(eventTime, "eventTime");

            if (eventId.isBlank()
                    || !region.matches("[A-Z]{2,10}")
                    || !currency.matches("[A-Z]{3}")
                    || amount.signum() < 0) {
                throw new IllegalArgumentException(
                    "Invalid sale");
            }
        }
    }

    record WindowKey(
        String region, String currency, Instant windowStart
    ) {
        WindowKey {
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(currency, "currency");
            Objects.requireNonNull(windowStart, "windowStart");
        }
    }

    // Partial state bất biến, đủ để merge.
    record Summary(
        long count,
        BigDecimal sum,
        BigDecimal min,
        BigDecimal max
    ) {
        Summary {
            if (count <= 0) {
                throw new IllegalArgumentException(
                    "Summary must be nonempty");
            }
            Objects.requireNonNull(sum, "sum");
            Objects.requireNonNull(min, "min");
            Objects.requireNonNull(max, "max");
        }

        static Summary from(Sale sale) {
            BigDecimal amount = sale.amount();
            return new Summary(1L, amount, amount, amount);
        }

        Summary merge(Summary other) {
            Objects.requireNonNull(other, "other");
            return new Summary(
                Math.addExact(count, other.count),
                sum.add(other.sum),
                min.min(other.min),
                max.max(other.max)
            );
        }

        BigDecimal average() {
            return sum.divide(
                BigDecimal.valueOf(count),
                2, RoundingMode.HALF_UP
            );
        }
    }

    static Instant windowStart(Instant eventTime) {
        long second = eventTime.getEpochSecond();
        long start = Math.floorDiv(second, 300L) * 300L;
        return Instant.ofEpochSecond(start);
    }

    static WindowKey keyOf(Sale sale) {
        return new WindowKey(
            sale.region(),
            sale.currency(),
            windowStart(sale.eventTime())
        );
    }

    // Local aggregate: không giữ List<Sale> theo key.
    static Map<WindowKey, Summary> aggregateLocal(
        List<Sale> partition
    ) {
        Map<WindowKey, Summary> partial = new HashMap<>();

        for (Sale sale : partition) {
            partial.merge(
                keyOf(sale),
                Summary.from(sale),
                Summary::merge
            );
        }
        return Map.copyOf(partial);
    }

    // Global merge: nhận các partial, không cần raw Sale.
    static Map<WindowKey, Summary> mergeGlobal(
        List<Map<WindowKey, Summary>> partials
    ) {
        Map<WindowKey, Summary> merged = new HashMap<>();

        for (Map<WindowKey, Summary> partial : partials) {
            for (var entry : partial.entrySet()) {
                merged.merge(
                    entry.getKey(),
                    entry.getValue(),
                    Summary::merge
                );
            }
        }
        return Map.copyOf(merged);
    }

    static Sale sale(
        String id, String region, String currency,
        String amount, String timestamp
    ) {
        return new Sale(
            id, region, currency,
            new BigDecimal(amount), Instant.parse(timestamp)
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Sale> worker0 = List.of(
            sale("e01", "hcm", "VND", "100.00",
                "2026-11-29T10:01:00Z"),
            sale("e02", "HCM", "VND", "50.00",
                "2026-11-29T10:03:00Z"),
            sale("e03", "HN", "VND", "30.00",
                "2026-11-29T10:02:00Z"),
            sale("e04", " HCM ", "VND", "25.00",
                "2026-11-29T10:04:00Z")
        );

        List<Sale> worker1 = List.of(
            sale("e05", "HCM", "VND", "20.00",
                "2026-11-29T10:04:00Z"),
            sale("e06", "HN", "VND", "70.00",
                "2026-11-29T10:02:00Z"),
            sale("e07", "HCM", "VND", "40.00",
                "2026-11-29T10:06:00Z"),
            sale("e08", "HCM", "VND", "60.00",
                "2026-11-29T10:04:00Z")
        );

        List<Sale> worker2 = List.of(
            sale("e09", "HCM", "VND", "30.00",
                "2026-11-29T10:00:00Z"),
            sale("e10", "HN", "VND", "80.00",
                "2026-11-29T10:09:00Z"),
            sale("e11", "HCM", "USD", "8.00",
                "2026-11-29T10:02:00Z"),
            sale("e12", "HCM", "VND", "10.00",
                "2026-11-29T10:01:00Z")
        );

        List<List<Sale>> partitions = List.of(
            worker0, worker1, worker2);

        // Ba worker có thể chạy song song; tại đây mô phỏng
        // tuần tự để kiểm tra cùng phép merge, không đo tốc độ.
        List<Map<WindowKey, Summary>> partials =
            partitions.stream()
                .map(LocalThenGlobalAggregationDemo::aggregateLocal)
                .toList();

        Map<WindowKey, Summary> global =
            mergeGlobal(partials);

        // Oracle: tính trực tiếp từ toàn bộ 12 record,
        // không làm pre-aggregation theo worker.
        List<Sale> all = partitions.stream()
            .flatMap(List::stream)
            .toList();
        Map<WindowKey, Summary> direct =
            aggregateLocal(all);

        check(global.equals(direct),
            "Local/global aggregate differs from direct");

        // Đổi thứ tự PARTIAL khi merge vẫn phải đúng vì
        // count, sum, min, max đã được thiết kế mergeable.
        List<Map<WindowKey, Summary>> reversed =
            new ArrayList<>(partials);
        Collections.reverse(reversed);
        check(global.equals(mergeGlobal(reversed)),
            "Merge order changed result");

        int partialCount = partials.stream()
            .mapToInt(Map::size)
            .sum();

        check(partials.get(0).size() == 2
                && partials.get(1).size() == 3
                && partials.get(2).size() == 3,
            "Unexpected local cardinality");
        check(all.size() == 12
                && partialCount == 8
                && global.size() == 5,
            "Wrong record/partial/key count");

        long counted = global.values().stream()
            .mapToLong(Summary::count)
            .sum();
        check(counted == all.size(),
            "Conservation of event count failed");

        Instant start = Instant.parse(
            "2026-11-29T10:00:00Z");
        WindowKey key = new WindowKey(
            "HCM", "VND", start);
        Summary hcm = global.get(key);

        check(hcm != null
                && hcm.count() == 7L
                && hcm.sum().compareTo(
                    new BigDecimal("295.00")) == 0
                && hcm.min().compareTo(
                    new BigDecimal("10.00")) == 0
                && hcm.max().compareTo(
                    new BigDecimal("100.00")) == 0
                && hcm.average().compareTo(
                    new BigDecimal("42.14")) == 0,
            "Wrong HCM/VND window aggregate");

        WindowKey usd = new WindowKey(
            "HCM", "USD", start);
        check(global.get(usd).sum().compareTo(
                new BigDecimal("8.00")) == 0,
            "Currency must remain separated");

        System.out.println("Input records=" + all.size());
        System.out.println("Local partial groups=" + partialCount);
        System.out.println("Global groups=" + global.size());
        System.out.println(
            "HCM/VND 10:00: count=" + hcm.count()
            + " sum=" + hcm.sum()
            + " avg=" + hcm.average()
            + " min=" + hcm.min()
            + " max=" + hcm.max()
        );
        System.out.println("Validation: PASS");
    }
}
```

Kết quả dự kiến:

```text
Input records=12
Local partial groups=8
Global groups=5
HCM/VND 10:00: count=7 sum=295.00 avg=42.14 min=10.00 max=100.00
Validation: PASS
```

### 7.1. Cách dữ liệu đi qua hai tầng

| Worker | Nᵢ giao dịch | Kᵢ partial được phát | Một số khóa có mặt |
| --- | ---: | ---: | --- |
| Worker 0 | 4 | 2 | HCM/VND/10:00; HN/VND/10:00 |
| Worker 1 | 4 | 3 | HCM/VND/10:00; HN/VND/10:00; HCM/VND/10:05 |
| Worker 2 | 4 | 3 | HCM/VND/10:00; HN/VND/10:05; HCM/USD/10:00 |
| **Tổng partial** | **12** | **8** | **5 khóa khác nhau toàn cục** |

Một partial không phải một bản ghi nguồn. Ví dụ partial `HCM/VND/10:00` của worker 0 đại diện cho **ba** giao dịch có cùng khóa. Sau global merge, summary chính có bảy giao dịch, tổng `295.00`, min `10.00`, max `100.00` và average `42.14` theo policy làm tròn cuối.

### 7.2. Vì sao phép kiểm chứng trực tiếp quan trọng?

`direct` duyệt cả 12 bản ghi trong một map duy nhất. `global` merge các map local. Nếu hai map khác nhau, có thể stage local đã bỏ record, dùng sai key, tính sai window hoặc merge sai summary.

Đổi thứ tự danh sách partial rồi so lại giúp xác minh **tính giao hoán với chính bộ dữ liệu này**, nhưng không thay thế chứng minh tổng quát hoặc kiểm thử đa dạng. Chương trình cố ý không dựa vào thứ tự iteration của `HashMap`/`Map.copyOf` để in toàn bộ báo cáo.

### 7.3. Những giả định quan trọng của ví dụ

- Mỗi event có ID riêng, không có duplicate hay correction; ba partition chứa các tập input **không chồng lấp**.
- Mỗi event chỉ thuộc một tumbling window 5 phút, không có fan-out.
- Currency và region được chuẩn hóa; `BigDecimal` dùng cùng scale, không chuyển tỷ giá.
- Mỗi partial bất biến và được merge **một lần**.
- Chưa có network, broker, checkpoint, sink transaction, retries hay watermark.
- Các `List` chứa tất cả input để mô phỏng nên bộ nhớ chương trình vẫn có `O(N)`, dù **state của từng aggregate** chỉ phụ thuộc số key cục bộ.
- Thời gian stamp là `Instant` UTC; cửa sổ cố định 300 giây, không phải business day theo timezone.
- `mergeGlobal` nhận các partial của **cùng phạm vi tổng hợp và cùng rule/reference version**. Không cộng kết quả của hai lần chạy cùng input như hai tập dữ liệu độc lập.

**Không gọi ví dụ này là exactly-once end-to-end.** Nó chứng minh phép merge toán học và các bất biến trên dữ liệu mô phỏng, còn tính bền vững khi crash/retry phải được triển khai ở hệ thống thật.

## 8. Java Collections và Stream API: chọn collector phù hợp

### 8.1. `groupingBy` mặc định có thể giữ toàn bộ record

```java
Map<WindowKey, List<Sale>> byKey = sales.stream()
    .collect(Collectors.groupingBy(
        LocalThenGlobalAggregationDemo::keyOf
    ));
```

Collector mặc định giữ danh sách record cho mỗi key, nên bộ nhớ phụ có thể là `O(N+K)` reference. Nếu chỉ cần count/sum/min/max, việc giữ danh sách có thể khiến local pre-aggregation không còn tiết kiệm RAM.

### 8.2. Chỉ giữ state cần thiết bằng downstream collector

Trong bài toán đơn giản chỉ đếm:

```java
Map<WindowKey, Long> counts = sales.stream()
    .collect(Collectors.groupingBy(
        LocalThenGlobalAggregationDemo::keyOf,
        Collectors.counting()
    ));
```

State count theo `K` key, không cần list record. Nếu cần nhiều chỉ số, có thể dùng `Collector.of` để tạo accumulator cục bộ, hoặc dùng `Map.merge` trên một vòng lặp như ví dụ chính.

Đối với một collector mutable:

```java
record ImmutableSummary(long count, BigDecimal sum) {}

static final class Acc {
    long count;
    BigDecimal sum = BigDecimal.ZERO;

    void add(BigDecimal amount) {
        count = Math.addExact(count, 1L);
        sum = sum.add(amount);
    }

    Acc combine(Acc other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    ImmutableSummary finish() {
        return new ImmutableSummary(count, sum);
    }
}
```

`Acc` trong snippet là **state do collector/task sở hữu**. Không dùng một `static Acc` cho mọi key/worker; không chia sẻ một instance mutable qua nhiều lần chạy đồng thời. Snippet chỉ minh họa accumulator; code chính ở mục 7 dùng record `Summary` bất biến để dễ kiểm chứng.

### 8.3. `parallelStream` không có nghĩa tự giảm shuffle mạng

```java
Map<String, Long> byRegion = sales.parallelStream()
    .collect(Collectors.groupingBy(
        Sale::region, Collectors.counting()
    ));
```

Trên một JVM, `parallelStream` có thể chia công việc cho nhiều task rồi combine. Nhưng Java Stream API **không tự tạo một cluster hay network shuffle**. Bài học distributed cần xác định rõ điểm tạo partial, partition key, serialize, gửi/nhận, retry và checkpoint.

Với collector chạy song song, các map/accumulator tạm có thể tăng peak RAM và chi phí merge. Đừng mặc nhiên cho rằng `parallelStream` nhanh hơn trên mọi workload; cần đo CPU, allocation/GC, kích thước key và contention.

### 8.4. Tại sao `toConcurrentMap` không giải quyết mọi vấn đề?

Cấu trúc concurrent map giúp các thread cập nhật đồng thời theo contract của nó, nhưng không tự ngăn duplicate event hoặc đảm bảo snapshot bền vững khi process crash. Các phép cập nhật state theo key phải được thiết kế atomic và không trộn dữ liệu từ các job khác nhau. Với correctness theo event-time window, còn phải kiểm soát watermark, allowed lateness và cleanup.

## 9. Độ phức tạp: giảm shuffle nhưng thêm CPU, state và serialize

Giả sử hashing tốt, mỗi event đóng góp vào đúng một group, accumulator có kích thước bị chặn:

**Không pre-aggregate:**

- Tối thiểu xử lý `N` bản ghi trước shuffle; gửi gần `N` record qua mạng.
- Stage global hash group có thời gian trung bình gần `O(N)` cho cập nhật.
- Có thể cần giữ `O(K)` state ở các global owner, nhưng phải nhận/deserialize `N` record.

**Có local pre-aggregation:**

- Mỗi worker cập nhật map local bằng `Nᵢ` event; tổng CPU dự kiến `O(N)` trung bình cho local updates.
- State local worker i khoảng `O(Kᵢ)` khi mỗi key có summary kích thước bị chặn.
- Phát `M=ΣKᵢ` partial result (trong một flush per worker).
- Global merge dự kiến `O(M)` trung bình, state kết quả theo `O(K)`.
- Thêm CPU/bytes cho serialize partial, hash lookup ở cả hai tầng và có thể checkpoint local state.

So sánh tương đối:

\[
\begin{aligned}
\text{NoPreAgg network records} &\approx N,\\
\text{PreAgg network partials} &\approx M,\\
\text{Count reduction ratio} &= N/M\quad(M>0).
\end{aligned}
\]

Trong ví dụ Java, `N/M=12/8=1.5` lần giảm số message tượng trưng. Với một triệu event và chỉ 20 key mỗi worker trên 10 worker, một flush mỗi worker có thể tạo khoảng 200 partial thay cho một triệu event; nhưng đó là **kịch bản lý tưởng**, chưa tính kích thước partial, flush lặp, skew và state overhead.

### Khi tối ưu phản tác dụng

Nếu nhóm theo `eventId` và gần như mỗi event có ID duy nhất, `Kᵢ≈Nᵢ`. Worker vẫn mất công tạo summary/map, rồi gửi gần N partial có metadata lớn hơn raw record; kết quả có thể **chậm hơn**.

Nếu summary chứa nguyên một danh sách bản ghi, một tập ID kích thước lớn hoặc một sketch rất nặng, số message ít nhưng byte mạng không nhất thiết giảm. Cần đo:

\[
\text{shuffleByteRatio} =
\frac{\text{bytesWithoutPreAgg}}
{\text{bytesWithPreAgg}},
\]

không chỉ `N/M`.

### Tải và key skew

Một key nóng có thể nhận 70% sự kiện. Local pre-aggregation giúp giảm lượng record phải shuffle cho key ấy, nhưng nếu accumulator vẫn cần xử lý 70% update trên một worker cục bộ, worker đó có thể là bottleneck. Có thể dùng nhiều shard cục bộ rồi merge theo key khi phép merge cho phép; nhưng phải giữ đúng isolation/dedup/revision và tránh tạo quá nhiều state.

Ngược lại, global owner của hot key có thể nhận một partial từ mỗi worker thay vì hàng triệu event, giảm tải merge đáng kể.

## 10. Đặt pre-aggregation sau hay trước các phép xử lý khác?

Chuỗi xử lý điển hình:

```text
Read / parse
  → validate / normalize
  → dedup / resolve version
  → enrich / join khi cần thiết
  → filter theo policy
  → keyBy(tenant, currency, region, window)
  → LOCAL AGGREGATE
  → shuffle theo key
  → GLOBAL MERGE
  → finalize / validate
  → sink transaction hoặc upsert
```

Đây là cách đặt **tham khảo**, không phải thứ tự bắt buộc của mọi pipeline.

| Công đoạn | Điều phải đúng trước khi đẩy aggregate qua |
| --- | --- |
| Validation | Không để record sai schema/currency được cộng vào summary rồi mất dấu vết |
| Normalize | Hai worker phải dùng cùng canonical key/rule version |
| Dedup | Cùng logical event phải được loại trùng trong đúng phạm vi; local dedup không đủ nếu duplicate ở worker khác |
| Version resolution | Không cộng cả bản cũ và bản sửa như hai giao dịch nếu contract chỉ tính trạng thái cuối |
| Filter | Policy cần áp vào từng record hay có thể suy từ summary? Nếu không, filter trước aggregate |
| Join many-to-one | Có thể đẩy aggregate qua khi bảo toàn đầy đủ khóa/phiên bản và giá trị cần ghép |
| Join one-to-many | Một input có thể nhân output; aggregate trước join phải tính được fan-out chính xác |
| Grouping/window | Khóa phải chứa mọi chiều phân tách cần cho global |
| Currency conversion | Tổng trước/sau đổi tỷ giá có thể khác nếu tỷ giá theo từng event time hoặc rounding từng record |
| Sink | Global phải phát version/commit bảo đảm không double count partial khi retry |

### Dedup cục bộ không đủ cho duplicate xuyên worker

Giả sử event `pay-007` được đọc ở worker A và cũng được phát lại ở worker B. Mỗi worker có `HashSet` riêng: cả hai đều xem là lần đầu và cộng `+100`. Global nhận hai partial và cộng thành `200`.

Cách xử lý có thể là **repartition theo identity** để resolver nhìn thấy mọi bản cùng ID, hoặc dùng kho dedup có transaction/idempotency, hay một giao thức source đảm bảo tập đóng góp disjoint theo phạm vi xác nhận. Chỉ nói “dedup trước local aggregate” là chưa đủ nếu phạm vi dedup không bao phủ duplicate xuyên partition.

### Không được group mất khóa cần cho truy vết

Nếu tổng hợp theo `region` nhưng sau đó cần loại giao dịch theo `merchantStatus`, một partial chỉ có `(count,sum)` đã mất thông tin merchant để filter. Có thể giữ merchant trong key hoặc chuyển bước lọc lên trước, tùy độ lớn state/semantics.

Nếu sau aggregate còn cần phân tích từng giao dịch lỗi để quarantine, nên giữ **decision ledger/side output** trước khi mất chi tiết raw input.

## 11. Streaming: local partial theo cửa sổ và thời điểm flush

Trong batch hữu hạn, có thể giữ local summary tới cuối chunk/partition rồi phát. Streaming không có “cuối dữ liệu” tự nhiên: phải quyết định **khi nào phát partial**.

Một số cơ chế:

1. **Micro-batch/epoch:** xử lý các source offset thuộc một phạm vi hữu hạn, phát partial cho mỗi key trong epoch rồi commit.
2. **Processing-time flush:** mỗi khoảng thời gian, chụp snapshot hoặc phát delta — phải khai báo rõ dạng gì.
3. **Count/size threshold:** flush khi state vượt giới hạn key/byte; cần nhận biết cùng key có thể xuất hiện ở nhiều flush.
4. **Event-time trigger:** phát theo watermark/window, vẫn có thể nhận late event sau on-time emission.
5. **Checkpoint coordinated:** đồng bộ vị trí nguồn, local state và partial output theo barrier/transaction của engine.

**Phải phân biệt partial snapshot và partial delta.**

- **Snapshot:** `sumSoFar=100` rồi sau đó `sumSoFar=120`. Nếu global cộng cả hai sẽ sai thành 220.
- **Delta:** lần đầu `+100`, lần sau `+20`. Nếu global cộng hai delta một lần mỗi cái, được 120.
- **Upsert versioned:** global thay thế snapshot version 1 bằng version 2, hoặc tính chênh `+20` rồi cập nhật.

Một hệ thống có thể dùng cả ba nhưng không được trộn mà không có metadata xác định.

### Local state và global state có thể cùng giữ một key

Cửa sổ `[10:00,10:05)` có thể có partial trên ba worker; global state cũng có summary theo key-window đó. Một phần dữ liệu có thể bị late sau khi partial on-time đã phát.

Cần tính ngân sách:

\[
Q_{\mathrm{local}} =
\sum_i \text{số key-window còn hoạt động ở worker }i,
\]

và `Q_global` cho số cặp key-window tại stage merge. Khi watermark bị giữ bởi một input idle/chậm, nhiều cửa sổ có thể còn sống lâu hơn dự kiến.

TTL/allowed lateness phải tương thích với:

- Các event đến muộn từ upstream.
- Retry/replay sau crash.
- Dedup state cần để ngăn partial trùng.
- Cửa sổ đã phát nhưng còn có thể sửa.
- Khả năng source/sink replay và retention.

Không xóa local state quá sớm chỉ để giảm RAM nếu sau đó global cần retraction/correction chính xác.

## 12. Watermark và dữ liệu muộn trong hai tầng aggregation

Giả sử cửa sổ 5 phút `[10:00,10:05)` của một region:

1. Worker A thấy tổng 100 và phát partial version 1 khi trigger.
2. Worker B thấy tổng 50 và phát partial version 1.
3. Global merge ra 150 rồi xuất kết quả on-time.
4. Một event cũ với event time 10:03 đến worker A sau đó, làm tổng thực của A thành 120.

Nếu worker A phát **snapshot mới 120**, global không được `150 + 120`. Global có thể:

- Thay partial của A từ 100 bằng 120, khiến global tổng thành 170.
- Hoặc nhận delta `+20` (được định danh/đảm bảo exactly-once theo contract) để cập nhật 150 thành 170.

Nếu event mới lại là **correction** thay đổi amount từ 100 sang 120 hoặc chuyển region, việc điều chỉnh có thể cần trừ đóng góp cũ và cộng nhóm mới. Đơn giản “merge sum mới” không còn đúng nếu không biết dữ liệu trước đó.

### Watermark không phải tín hiệu mỗi worker đã gửi xong mọi partial

Một số engine điều phối watermark và checkpoint, nhưng một watermark không tự chứng minh sink đã commit tất cả output. Global có thể cần chờ partial theo nguồn/window, barrier hoặc tiến độ từ input được xem là active để kích hoạt chính xác.

Partition idle có thể làm min watermark bị giữ. Mark idle giúp tiến watermark nhưng late event khi partition hoạt động lại có thể cần correction hoặc side output. Cần tách:

- **On-time aggregate**: kết quả lúc đủ điều kiện trigger.
- **Late update**: kết quả sửa trong allowed lateness.
- **Cleanup**: hết trách nhiệm giữ state/đầu ra theo policy.

## 13. Retry, partial ID và tính đúng khi worker chạy lại

Một lỗi rất thường gặp:

```text
worker A (partition p0, epoch 12)
  -> partial HCM sum=100
  -> global nhận và cộng 100
  -> worker A crash trước khi được xác nhận

retry A' chạy lại p0, epoch 12
  -> partial HCM sum=100
  -> global nhận và cộng thêm 100   # SAI
```

Tính kết hợp/giao hoán của `BigDecimal.add` không ngăn việc này. Muốn không double count cần một giao thức định danh **đóng góp logic**, không chỉ tên attempt.

### Hai chiến lược thiết kế thường gặp

**Chiến lược 1 — Exactly-once/transactional commit theo epoch.**

- Source offset/partition range xác định phạm vi đóng góp.
- Local state/partial output chỉ được công bố theo checkpoint/transaction thành công.
- Global nhìn đúng một bộ partial hợp lệ cho mỗi phạm vi nguồn, dưới một owner/epoch hợp lệ.
- Sink final commit đồng bộ với tiến độ đã xác nhận theo khả năng framework.

**Chiến lược 2 — Idempotent upsert cho partial có định danh.**

Đặt khóa partial như:

```text
(jobId, sourcePartition, sourceRangeOrEpoch,
 groupKey, partialVersion)
```

Hoặc dùng khóa logic không chứa attempt ID cho một snapshot có version, cộng thêm **fencing/owner epoch** để ngăn attempt cũ ghi chồng. Nếu cùng logical partial được gửi lại, global nhận diện và **không áp dụng đóng góp lần hai**. Khi version mới thay thế version cũ, tính delta hoặc thay snapshot một cách có phiên bản.

**Cần lưu ý:** nếu mỗi retry tạo một attemptId mới và global coi mỗi attempt là một partial độc lập, duplicate vẫn bị cộng. Attempt ID hữu ích cho trace và fencing, nhưng không thay thế **logical contribution ID**.

### Trạng thái commit không chắc chắn

Một worker gửi partial, timeout khi nhận phản hồi. Có thể partial **đã commit** rồi nhưng ack bị mất. Không được giả định chắc chắn chưa ghi và cộng lại mù. Cần tra trạng thái contribution/commit marker, hoặc retry idempotent với cùng logical ID.

### Fencing khi rebalance

Khi partition p0 chuyển từ worker A sang B, worker A có thể vẫn gửi callback muộn. Global/sink phải kiểm tra owner epoch/generation để chỉ chấp nhận contribution phù hợp và không để attempt cũ ghi đè snapshot mới. Nếu các partial từ hai owner đã lọt vào hệ thống, cần protocol reconcile để tránh duplicate/chồng phạm vi offset.

## 14. Kiểm soát độ chính xác của phép hợp nhất

### `BigDecimal`, scale và rounding

Cộng `BigDecimal` cùng currency cho kết quả chính xác theo số biểu diễn thập phân, nhưng **vẫn phải chốt cách làm tròn**. Làm tròn từng event, từng partial hoặc chỉ ở global có thể cho tổng khác nhau khi phép biến đổi (thuế, tỷ giá, phí) tạo phần thập phân dư.

Nếu nghiệp vụ định nghĩa “phí được làm tròn cho từng giao dịch”, phải làm tròn trước khi add. Nếu định nghĩa “làm tròn tổng cuối”, phải giữ đủ precision đến finalize. Không thể đổi thứ tự làm tròn chỉ vì tối ưu shuffle.

### `double` và khả năng tái lập bit-for-bit

Phép cộng `double` không kết hợp chính xác do rounding IEEE 754. Hai cây merge khác nhau có thể cho chênh vài bit, dù về toán học cùng tổng. Với thống kê chấp nhận sai số, cần công bố tolerance và phương pháp giảm sai số; với số tiền cần exact decimal, dùng `BigDecimal`/số nguyên đơn vị nhỏ nhất theo policy.

### Min/max có tie

Nếu chỉ cần giá trị min, `min(a,b)` có thể merge. Nhưng nếu cần “bản ghi nào có min”, phải giữ cả `(value,eventTime,eventId)` và một comparator có tie-break xác định. Nếu hai worker có cùng min, chọn theo completion order sẽ khiến kết quả audit thay đổi sau replay.

### Trung bình và phương sai

Trung bình cần `(sum,count)`. Phương sai có thể dùng trạng thái `(count,mean,M2)` và phép merge chuyên dụng ổn định về số học. **Không** lấy trung bình hai phương sai cục bộ; chênh lệch giữa trung bình các nhóm cũng đóng góp vào phương sai toàn bộ.

## 15. Phân vùng theo key, hot key và partial aggregation nhiều tầng

Nếu dữ liệu đã được phân vùng đúng theo group key, mọi record cùng key có thể nằm tại một worker. Khi ấy stage global đôi khi chỉ cần thu kết quả của từng key, không cần merge nhiều partial cùng key. Tuy nhiên, với key nóng, một owner có thể quá tải.

Một chiến lược là **tổng hợp theo shard/salt cục bộ rồi hợp nhất lại**:

```text
input key=HCM
     ↓
shard (HCM,0)   shard (HCM,1)   shard (HCM,2)
     ↓               ↓               ↓
 local partial0   local partial1   local partial2
             \       |        /
                  merge HCM
                     ↓
               final HCM
```

Điều kiện: phép merge đúng, mọi event chỉ được định tuyến tới một shard logic trong phạm vi, không thiếu/trùng, và bản ghi correction có cách tìm/thu hồi đóng góp cũ.

### Kết hợp theo cây

Thay vì để mọi worker gửi trực tiếp vào một global coordinator, có thể có tầng trung gian:

```text
P worker → local partial → rack/region combiner
         → key-owner global merge → sink
```

Mỗi tầng thêm CPU/state/latency nhưng có thể giảm byte đi qua các liên kết mạng đắt và giảm số message global. Lợi ích phụ thuộc vị trí dữ liệu, số key, hot key, kích thước partial và batch/flush cadence.

Không nên gộp nhiều **currency/tenant/rule version** chỉ để làm số key ít hơn; đó là thay đổi nghĩa dữ liệu, không phải một tối ưu hợp lệ.

## 16. Quản lý bộ nhớ, flush và backpressure

Local pre-aggregation thường thay việc giữ N raw records bằng việc giữ Kᵢ accumulator. Nhưng nếu Kᵢ rất lớn hoặc một accumulator chứa tập ID rất lớn, state vẫn có thể hết RAM.

Một số phương án:

| Phương án | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Giữ map tới cuối micro-batch | Ít lần phát partial | Peak RAM theo số local key |
| Flush theo số key/byte | Giới hạn RAM, giảm OOM | Cùng key có thể tạo nhiều partial; tăng merge/I/O |
| Spill partial xuống disk | Chuyển áp lực sang đĩa | Serialize/I/O, quota, cleanup và recovery |
| Partition local hash map | Chia tải khi worker có nhiều thread | Tăng local merge và contention |
| Backpressure upstream | Không nhận vô hạn | Latency/source backlog tăng |
| Hot-key salting | Giảm bottleneck của một owner | Thêm tầng merge, định tuyến/revision phức tạp |
| Adaptive combine | Bỏ preagg cho key cardinality cao | Cần metric và chính sách thay đổi ổn định |

### Quota theo byte và số key

Đặt `maxKeys` chỉ giới hạn số entry; một key có accumulator là `HashSet` vài triệu ID vẫn có thể dùng rất nhiều RAM. Nên đo:

- `local_state_bytes`, `local_key_count`, `partial_bytes`.
- `peak_memory`, `allocation_rate`, `gc_pause`.
- `spill_bytes`, `spill_file_count`, `disk_quota_remaining`.
- `flush_count`, `partial_records_sent`, `shuffle_bytes`.
- `backpressure_wait`, `processing_lag`, `checkpoint_duration`.

### Bản tóm tắt đã ghi ra đĩa có còn cần giữ raw event?

Nếu partial là đủ theo nghiệp vụ và việc replay/lineage đã được đảm bảo ở một nơi khác, có thể không cần raw event tại global stage. Nhưng nếu cần truy vết audit, điều tra lỗi, sửa revision hay backfill với quy tắc mới, **partial không thay được lịch sử nguồn**. Phải có retention và quyền truy cập nguồn/audit phù hợp; đừng xóa raw source chỉ vì đã có một summary.

## 17. Batch, streaming và distributed: khác nhau ở ranh giới nhất quán

| Khía cạnh | Batch hữu hạn | Streaming liên tục | Distributed processing nói chung |
| --- | --- | --- | --- |
| Phạm vi đóng góp | File/chunk/manifest và runId | Offset range, epoch, window/key | Partition/task attempt và owner |
| Khi phát partial | Cuối chunk hoặc spill | Flush theo trigger/size/checkpoint | Theo chiến lược shuffle/combiner |
| Tính đầy đủ | Có thể kiểm chứng manifest cuối batch | Cần progress/watermark/late policy | Cần thống nhất partition/attempt |
| Giao thức retry | Chạy lại chunk/job với staging idempotent | Replay từ checkpoint | Fencing, attempt, owner epoch |
| State | Local Kᵢ rồi global K | Local/global key-window state | Có thể phân tán và nhân bản |
| Chi phí chính | CPU, spill, network shuffle | Throughput, lag, state, checkpoint | Key skew, shuffle, serialization |
| Đầu ra | Báo cáo đã validate/commit | Upsert/delta/retraction theo thời gian | Transactional/idempotent sink |
| Kiểm chứng | So direct batch oracle | So replay/epoch/window invariants | So partition merge và fault injection |

Một thiết kế có thể xuất hiện đồng thời trong cả ba cột: micro-batch streaming trên nhiều worker vẫn dùng local combiner, window, shuffle, checkpoint và sink có version.

### Không coi partial “đến sớm nhất” là bản chính

Trong distributed job, worker có thể retry và speculative execution. Nếu global cộng mọi partial nhận được, nó có thể nhận hai bản của cùng logical range. Nếu chỉ chọn “partial đến sớm nhất”, có thể chọn attempt không được commit hoặc rule version sai. Phải chọn theo **logical work unit, version và commit authority**, không theo thời gian đến của message.

## 18. Kiểm chứng bằng bất biến và đo thực nghiệm

Để chứng minh pre-aggregation **không làm sai dữ liệu**, cần so cả số lượng lẫn giá trị, ở đúng phạm vi.

### Bất biến 1 — Bảo toàn số đóng góp

Với các record hợp lệ, được dedup đúng và mỗi event thuộc đúng một group:

\[
\sum_{g}\mathrm{count}_{global}(g)
=N_{\mathrm{accepted}}.
\]

Nếu một event đóng góp cho F sliding windows hoặc nhiều nhãn, vế phải phải là **số đóng góp** chứ không chỉ số raw records. Nếu group/aggregate được cập nhật bằng correction, count cuối có thể giảm/tăng tương ứng với trạng thái logic.

### Bất biến 2 — Tổng giá trị theo currency

Với mỗi currency c và cùng policy:

\[
\sum_{g:\,\mathrm{currency}(g)=c}
\mathrm{sum}_{global}(g)
=
\sum_{\mathrm{accepted\ events\ in\ }c}\mathrm{amount}.
\]

Không cộng các currency khác đơn vị rồi so một tổng chung không có ý nghĩa. Nếu có conversion, chốt tỷ giá theo thời điểm và rounding policy.

### Bất biến 3 — Hai tầng bằng tổng hợp trực tiếp

\[
\mathrm{merge}\bigl(
\mathrm{local}(D_1),\ldots,\mathrm{local}(D_P)\bigr)
=
\mathrm{direct}(D_1\cup\cdots\cup D_P)
\]

khi các `Dᵢ` là các tập đóng góp không chồng lấp, cùng rule/version. Không lấy phép hợp của **multiset có duplicate** rồi coi nó là tập ID duy nhất.

### Bất biến 4 — Không nhạy với chia partition

Chia lại cùng một multiset input thành các partition khác nhau, chạy local aggregate và merge đúng, phải cho cùng kết quả cuối đối với các phép merge **kết hợp và giao hoán** tương ứng. Nếu dùng float, cần so với tolerance/precision policy; nếu logic chọn winner theo thứ tự nguồn thì cần bảo toàn sequence/tie-break, không tự đòi bất biến khi gặp xung đột chưa phân giải.

### Bất biến 5 — Replay không cộng trùng

Cùng một partial của source range đã được commit, nếu được gửi lại với cùng logical contribution ID, global result **không thay đổi**. Nếu gửi version mới của cùng partial, kết quả được thay/cập nhật delta theo hợp đồng thay vì cộng snapshot hai lần.

### Bất biến 6 — Cửa sổ và lateness đúng

Mỗi event hợp lệ phải đóng góp vào cửa sổ theo **event time**, không theo lúc partial đến global. Late event và correction phải theo watermark/retention/sink version đã công bố; không được “đổi cửa sổ” khi worker retry.

### Thí nghiệm hiệu năng nên thực hiện

| Thí nghiệm | Giữ cố định | Thay đổi | Cần đo |
| --- | --- | --- | --- |
| Ít key, nhiều record | N, P, schema | K nhỏ | M, shuffle bytes, CPU, latency |
| Gần mỗi record một key | N, P, payload | K≈N | Overhead preagg, peak memory |
| Key skew | N, K | Phân bố đều → một hot key | Lag worker, global merge bottleneck |
| Kích thước partial | N, K | Count-only → summary lớn | Serialized bytes và network |
| Flush cadence | Source/rule | Flush thường xuyên vs ít | M thực tế, RAM, checkpoint |
| Số worker | N, K | P tăng | ΣKᵢ, shuffle cost, speedup |
| Window count | Event rate, K | Số active windows tăng | Q, state bytes, checkpoint |
| Retry/attempt overlap | Input/rule | Fault injection | Partial dedup, final correctness |
| Late correction | Window/rule | Event đến muộn/revision | Upsert/retraction, sum cuối |
| Bật/tắt combiner | Cùng input snapshot | Algorithm | Throughput, network, GC, correctness |

**Khi benchmark**, không chỉ so `records shuffled`; cần so **byte thực tế**, serialize/deserialization, heap, số lần spill, CPU của stage local/global, p95/p99 latency và tổng tiền đúng. Một tối ưu giảm mạng nhưng làm CPU local tăng gấp đôi có thể không đáng nếu bottleneck thật nằm ở CPU.

## 19. Các lỗi thiết kế phổ biến

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng `groupingBy` mặc định giữ list | Giữ N reference, dễ OOM | Collector chỉ giữ accumulator cần thiết |
| Gộp trung bình trực tiếp | Sai khi nhóm có count khác nhau | Merge `(sum,count)`, chia khi finalize |
| Gộp nhiều currency | Doanh thu vô nghĩa | Currency là chiều khóa hoặc convert với policy |
| Local dedup rồi tin rằng toàn cục không trùng | Duplicate giữa worker bị cộng hai lần | Dedup toàn phạm vi identity/source delivery |
| Gộp trước filter cần field raw | Không còn đủ thông tin lọc | Filter trước hoặc summary giữ dữ liệu đủ |
| Join one-to-many sau preagg mà không xét cardinality | Nhân tiền/số lượng | Kiểm chứng join contract và fan-out |
| Top-1 mỗi worker rồi lấy top-1 global | Có thể mất key thực sự đứng đầu | Chứng minh pruning an toàn hoặc giữ đủ ứng viên |
| Cộng partial snapshot nhiều version | Double count | Upsert snapshot hoặc áp delta có ID |
| Cộng partial từ cả retry attempt | Double count dù phép cộng kết hợp | Logical contribution ID, transactional commit/fencing |
| Dùng arrival/completion order làm winner | Kết quả đổi theo lịch worker | Revision/sequence và comparator xác định |
| Một global aggregator cho mọi key | Bottleneck toàn cục | Repartition by key, fan-in nhiều tầng |
| Bỏ mọi eventId sau khi preagg | Không thể audit, dedup/correction | Giữ lineage/source theo retention hợp đồng |
| Local state vô hạn với K cao | OOM, checkpoint quá lớn | Quota, flush, spill, backpressure |
| Phát theo processing time thay event time | Giao dịch rơi sai cửa sổ | Giữ `Instant` và window key |
| Mark idle sai khi có backpressure | Watermark đi trước dữ liệu cũ | Idle detection theo source progress |
| Dọn state ngay lúc on-time firing | Không thể sửa late event | TTL/allowed lateness phù hợp |
| Dựa vào `Map.copyOf` có thứ tự duyệt | Output không xác định | Sort key khi cần publish có thứ tự |
| Chỉ kiểm tra tốc độ, không so tổng | Tối ưu nhanh nhưng mất tiền/record | Direct oracle, per-currency invariants |
| Merge `double` rồi đòi bit-identical | Sai khác rounding theo cây merge | Tolerance hoặc fixed/exact decimal |
| Xóa checkpoint cùng spill | Mất khả năng recovery | Ranh giới ownership/retention rõ |

## 20. Bài tập vận dụng

Một nền tảng DATA_PROCESSING nhận 50 triệu sự kiện giao dịch mỗi ngày qua 24 partition. Mỗi event có:

```text
tenantId, eventId, revision, region, currency, amount,
productId, eventTime, partitionId, offset
```

Mục tiêu là tính `count`, `sum`, `min`, `max`, `average` theo `(tenantId,region,currency,5-minute-window)`. Một số sự kiện đến muộn, có revision thay thế bản cũ, và product category chỉ biết sau join với bảng tham chiếu có version theo event time. Có 32 worker chạy trên nhiều máy; hai worker đôi lúc bị retry cùng logical source range.

Yêu cầu:

1. Vẽ pipeline từ parse/normalize, dedup/resolver, join, filter đến local aggregate, shuffle, global merge và sink. Chỉ rõ **điểm pre-aggregation** và lý do chọn vị trí ấy.
2. Định nghĩa `N`, `P`, `K`, `Kᵢ`, `M`, `Q` cùng đơn vị và ranh giới đo. Ước lượng shuffle record/byte khi có và không combiner.
3. Thiết kế `WindowKey` bao gồm mọi chiều cần thiết, rule/reference version hoặc metadata thích hợp. Giải thích vì sao không trộn currency và tenant.
4. Thiết kế `Summary` mergeable cho `count,sum,min,max,average`; chứng minh average phải tính từ `sum/count` và không lấy trung bình các average worker.
5. Đánh giá việc aggregate trước/sau join product reference. Nếu product category thay đổi theo event time hoặc join one-to-many, cần giữ thêm trường nào để vẫn đúng?
6. Tạo dữ liệu thử có hai tập cùng N nhưng K rất khác; so sánh số partial, state bytes, shuffle bytes và chi phí serialize.
7. Tạo trường hợp top-1 local của mọi worker **không chứa global top-1**. Giải thích tại sao không dùng local top-1 như một pre-aggregation tổng quát.
8. Thiết kế partial ID, checkpoint và owner fencing để retry cùng source range không cộng doanh thu hai lần. Phân biệt **snapshot** và **delta**.
9. Mô tả một late event bổ sung vào cửa sổ đã phát, và một revision chuyển giao dịch từ HCM sang HN; thiết kế upsert/retraction đúng số tiền.
10. Tính tác động khi một hot key nhận 80% event. Đề xuất sharding/two-level merge và những điều kiện để không làm mất thứ tự/identity.
11. Xây quota cho `localKeys`, `stateBytes`, `spillBytes`, số lần flush và backpressure. Khi local state không còn chỗ, pipeline phải làm gì thay vì bỏ dữ liệu?
12. Viết Java 17 dùng `Map.merge` và `BigDecimal` để so kết quả direct với local/global trên các partition ngẫu nhiên có cùng input snapshot.
13. Đề xuất ít nhất mười test gồm input rỗng, K≈N, duplicate xuyên partition, conflict revision, late event, merge order, retry, watermark, spill và sink timeout.
14. Thiết kế dashboard thể hiện `inputRecords`, `partialRecords`, `shuffleBytes`, `globalKeys`, `hotKeyFraction`, `checkpointAge`, `lateCorrections` và `outputAmountByCurrency`; chỉ rõ metric nào có thể chồng lấp.
15. Lập một *decision record* ngắn khi nào bật/tắt combiner cho từng stage, điều kiện về correctness và ngưỡng hiệu quả dựa trên số liệu đo.

**Tiêu chí hoàn thành:** reviewer có thể chỉ ra **điều gì được gộp, khóa nào xác định phạm vi, trạng thái partial có đủ thông tin hay không, đóng góp nào được nhận đúng một lần, khi nào global được phép công bố, và network/state thực sự giảm bao nhiêu**.

## Ghi nhớ

**Tổng hợp cục bộ trước khi hợp nhất toàn cục giúp giảm shuffle khi nhiều bản ghi trong cùng worker chia sẻ một khóa.** Thay vì gửi từng record, worker gửi partial state; stage global merge chúng thành summary cuối. Lợi ích phụ thuộc `N`, `Kᵢ`, tần suất flush, kích thước partial và phân bố hot key, không chỉ số worker.

Trong DATA_PROCESSING, chọn khóa có đủ tenant/currency/window/version; xử lý validation, dedup, filter và join đúng trước khi bỏ chi tiết raw; giữ state mergeable như `(sum,count,min,max)` và chỉ finalize trung bình ở cuối. **Tính kết hợp của phép merge không ngăn retry làm double count**, nên partial cần định danh logic, checkpoint/owner fencing và sink idempotent/transactional. Với streaming, phải phân biệt delta với snapshot, cho late correction và retention phù hợp. **Một pre-aggregation tốt phải vừa giảm chi phí truyền và trạng thái, vừa chứng minh kết quả cuối bằng tổng hợp trực tiếp, bất biến đóng góp và khả năng replay an toàn.**

