# Kiểm thử bất biến bằng dữ liệu sinh theo thuộc tính

## 1. Vì sao vài test case cố định chưa đủ cho pipeline dữ liệu?

Trong module **DATA_PROCESSING**, chúng ta thiết kế pipeline **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** bằng Java Collections và Stream API. Một pipeline có thể chạy đúng với ba đơn hàng minh họa nhưng gặp lỗi khi:

- Danh sách đầu vào **rỗng**, chỉ có một phần tử hoặc gồm nhiều bản ghi trùng khóa.
- Mã khu vực khác nhau về chữ hoa, chữ thường, dấu cách hoặc không có giá trị.
- Dữ liệu được phân vùng, đổi thứ tự, xử lý song song hay chạy lại sau lỗi.
- Tổng số tiền tiến gần giới hạn kiểu số, một số nhóm không xuất hiện hoặc một nhóm có số lượng vượt trội.
- Một phép join làm **nhân bản** bản ghi, hoặc một bước lọc làm mất dữ liệu mà không được ghi nhận.

Kiểm thử bằng ví dụ (*example-based testing*) thường viết dữ liệu đầu vào và kết quả mong đợi cố định. **Property-based testing** (kiểm thử dựa trên thuộc tính) diễn đạt những **quy luật phải đúng trên cả một họ dữ liệu**, rồi dùng **generator** sinh nhiều đầu vào để thử các quy luật đó. Khi một thuộc tính thất bại, công cụ thường cố **thu nhỏ phản ví dụ (shrinking)** để tìm đầu vào đơn giản hơn vẫn tái hiện được lỗi.

Ví dụ, thay vì chỉ kiểm tra “ba đơn có tổng 450.000”, ta kiểm tra:

> Với mọi tập đơn hợp lệ, **tổng doanh thu của các nhóm phải bằng tổng doanh thu của các đơn đầu vào**, trong phạm vi số học đã định nghĩa.

Đây là một **bất biến** (*invariant*) của phép gom nhóm khi mỗi đơn thuộc đúng một nhóm và không bị loại, nhân bản hay sửa số tiền.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt test theo ví dụ, kiểm thử thuộc tính và chứng minh toán học.
2. Viết bất biến có **tiền điều kiện** cho các bước normalize, filter, map, group, join và aggregation.
3. Tạo dữ liệu hợp lệ, dữ liệu biên và dữ liệu lỗi bằng generator; hiểu shrinking, seed và khả năng tái lập.
4. Viết bài kiểm thử Java bằng **jqwik** và đối chiếu với mô hình tham chiếu độc lập.
5. Mở rộng cách kiểm thử sang parallel stream, batch, streaming có window/state và xử lý phân tán.

## 2. Một thuộc tính kiểm thử gồm những phần nào?

Một thuộc tính tốt thường có bốn phần:

1. **Miền đầu vào (domain):** những đối tượng và trạng thái nào được phép sinh.
2. **Tiền điều kiện (precondition):** điều gì phải đúng trước khi áp dụng quy luật.
3. **Hành động kiểm thử:** gọi hàm hoặc pipeline trên đầu vào được sinh.
4. **Hậu điều kiện/bất biến (postcondition):** quan hệ nào phải đúng với kết quả.

Ví dụ, với `amountVnd` là số nguyên không âm và tổng không tràn `long`:

\[
\sum_{k \in K}\operatorname{revenueByRegion}(k)
=\sum_{r \in R}r.\operatorname{amountVnd}
\]

Trong đó `R` là tập có thứ tự/có thể lặp của các đơn đầu vào; `K` là các khóa nhóm. Tính chất này **không đúng vô điều kiện**: nếu pipeline chủ ý lọc đơn chưa thanh toán, vế phải phải lấy **những đơn đã được giữ lại**; nếu join một-nhiều, một đơn có thể được tính nhiều lần nếu chưa khử trùng phù hợp.

```mermaid
flowchart LR
    G["Generator tạo đầu vào theo quy tắc"] --> P["Pipeline cần kiểm thử"]
    G --> O["Oracle / kỳ vọng / bất biến"]
    P --> C{"Thuộc tính đúng?"}
    O --> C
    C -->|Đúng| N["Sinh trường hợp tiếp theo"]
    C -->|Sai| S["Shrink phản ví dụ"]
    S --> R["Đầu vào nhỏ tái hiện lỗi"]
```

**Cần phân biệt:** một bộ thử sinh 300 trường hợp không phải là chứng minh rằng thuộc tính đúng với mọi đầu vào có thể tồn tại. Nó tăng khả năng phát hiện lỗi, đặc biệt khi generator đi qua nhiều tổ hợp mà người viết test ít nghĩ tới. Độ tin cậy phụ thuộc chất lượng thuộc tính, generator và phạm vi được kiểm tra.

## 3. Chuyển yêu cầu nghiệp vụ thành bất biến

Trong pipeline dữ liệu, nên ưu tiên các quy luật có thể kiểm chứng độc lập:

| Giai đoạn | Bất biến hoặc thuộc tính | Tiền điều kiện quan trọng |
| --- | --- | --- |
| Chuẩn hóa | `normalize(normalize(x)) = normalize(x)` (*idempotence*) | Normalize có quy tắc nhất quán, không phụ thuộc thời điểm/hệ thống |
| Chuẩn hóa khóa | Các biến thể tương đương như `"hn"` và `" HN "` tạo cùng khóa | Đã định nghĩa rõ các biến thể được xem là tương đương |
| Lọc | `inputCount = keptCount + rejectedCount` | Mỗi bản ghi được quyết định giữ/bỏ đúng một lần, không tạo thêm bản ghi |
| Biến đổi một-một | `outputCount = inputCount` | Hàm `map` trả một phần tử cho mỗi phần tử đầu vào, không lỗi |
| Grouping | Tổng số phần tử qua mọi nhóm bằng số phần tử đầu vào | Mỗi bản ghi được gán đúng một khóa, không có bước lọc |
| Tổng hợp | Tổng theo tất cả nhóm bằng tổng đầu vào | Không tràn số, không làm tròn/nhân bản, phép cộng phù hợp |
| Khử trùng | Mỗi khóa nghiệp vụ xuất hiện tối đa một lần | Đã định nghĩa trùng theo ID/sự kiện/trạng thái |
| Join nhiều-một | Left join giữ nguyên số đơn hàng | Bảng bên phải có nhiều nhất một bản ghi cho mỗi khóa |
| Phân vùng | Gộp kết quả các partition bằng kết quả xử lý toàn bộ | Phép gộp kết hợp được, không mất/trùng phần tử |
| Chạy lại | Kết quả công bố không bị cộng trùng | Sink/idempotency có cơ chế xử lý replay phù hợp |

**Không chọn bất biến sai với nghiệp vụ.** Ví dụ, `flatMap` được phép tạo 0, 1 hoặc nhiều phần tử nên không yêu cầu số dòng trước/sau bằng nhau. Inner join có thể giảm số dòng; join một-nhiều có thể tăng số dòng. Bất biến phải phản ánh hợp đồng đầu vào, phép biến đổi và cách định nghĩa kết quả.

## 4. Generator cần sinh gì để test có ý nghĩa?

Một generator tạo dữ liệu theo một miền xác định. Với đơn hàng, chỉ sinh khu vực `HN` và số tiền `100` sẽ kiểm tra được rất ít điều.

Các chiều dữ liệu nên kết hợp:

- **Kích thước:** danh sách rỗng, 1 phần tử, vài phần tử, nhiều phần tử, gần ngưỡng kích thước batch.
- **Khóa:** cùng khóa, nhiều khóa, khóa lệch phân bố, chữ hoa/thường, có khoảng trắng, `null` hoặc khóa không được nhận diện.
- **Giá trị số:** 0, số dương rất nhỏ, gần giới hạn miền nghiệp vụ, cặp có thể gây tràn số, giá trị âm nếu hợp đồng cho phép.
- **Quan hệ:** bản ghi thiếu đối tác join, khóa tham chiếu trùng, bản ghi lặp ID, dữ liệu không theo thứ tự.
- **Thời gian:** sự kiện sớm, đúng ranh giới cửa sổ, đến trễ, cùng timestamp, sai múi giờ theo đặc tả.
- **Trạng thái/lỗi:** trộn sự kiện thành công và bị từ chối, retry, ngắt xử lý sau khi đã ghi một phần kết quả.

Nên có **hai loại test riêng**:

1. **Đầu vào hợp lệ:** generator chỉ sinh trong phạm vi được API chấp nhận; kiểm tra bất biến của kết quả thành công.
2. **Đầu vào không hợp lệ:** generator chủ ý sinh dữ liệu ngoài hợp đồng; kiểm tra hệ thống từ chối hoặc cách ly **có thể quan sát**, không âm thầm làm sai tổng hợp.

Tạo dữ liệu hợp lệ **từ cấu trúc miền** thường tốt hơn sinh chuỗi tự do rồi loại bỏ phần lớn bằng giả định. Chẳng hạn, muốn kiểm thử join nhiều-một thì nên sinh một bảng khách hàng có **khóa duy nhất ngay từ generator**, sau đó sinh đơn hàng tham chiếu tập khóa đó.

### Đừng lạm dụng bỏ qua đầu vào bằng assume

Một test lọc bỏ 99% dữ liệu sinh ra bằng điều kiện giả định có thể chạy ít trường hợp hữu ích, bỏ sót biên và tốn thời gian. Hãy mô hình hóa quan hệ trong generator: sinh trước tập khóa, sau đó sinh bản ghi có khóa thuộc tập đó. Chỉ dùng `Assume.that(...)` khi tiền điều kiện thật sự khó biểu diễn trực tiếp và tỷ lệ trường hợp bị bỏ không quá cao.

## 5. Ví dụ Java với jqwik: kiểm thử phép nhóm và tổng hợp

**jqwik** là thư viện property-based testing cho Java, tích hợp qua **JUnit Platform**. Ví dụ bên dưới dùng cú pháp Java 11+ để mô tả các thuộc tính. Khi triển khai trong dự án, bổ sung dependency `net.jqwik:jqwik` với phiên bản tương thích và bật JUnit Platform trong công cụ chạy test (Maven/Gradle/IDE).

Đoạn mã là một **lớp kiểm thử tự chứa** ở mức code (không phụ thuộc lớp ứng dụng khác), có thể đặt dưới thư mục test khi đã cấu hình jqwik. Ví dụ minh họa dùng kiểm tra `AssertionError` trực tiếp để không cần thêm thư viện assertion.

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.Example;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;

class DataProcessingProperties {
    static final class Order {
        final String region;
        final long amountVnd;

        Order(String region, long amountVnd) {
            this.region = region;
            this.amountVnd = amountVnd;
        }
    }

    static String normalizeRegion(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return "UNKNOWN";
        }
        return raw.trim().toUpperCase(Locale.ROOT);
    }

    // Đây là hàm cần kiểm thử (system under test).
    static Map<String, Long> revenueByRegion(List<Order> orders) {
        return orders.stream().collect(Collectors.groupingBy(
                o -> normalizeRegion(o.region),
                Collectors.reducing(
                        0L, o -> o.amountVnd, Math::addExact)));
    }

    static Map<String, Long> countByRegion(List<Order> orders) {
        return orders.stream().collect(Collectors.groupingBy(
                o -> normalizeRegion(o.region),
                Collectors.counting()));
    }

    @Provide
    Arbitrary<String> rawRegions() {
        return Arbitraries.of(
                "HN", " hn ", "HCM", "hcm", " DN ",
                "OTHER", "UNKNOWN", "", "  ");
    }

    @Provide
    Arbitrary<List<Order>> orders() {
        Arbitrary<String> regions = rawRegions();
        // 100 * 1_000_000 < Long.MAX_VALUE: miền thử không bị tràn.
        Arbitrary<Long> amounts =
                Arbitraries.longs().between(0L, 1_000_000L);

        Arbitrary<Order> oneOrder = Combinators.combine(regions, amounts)
                .as(Order::new);
        return oneOrder.list().ofMinSize(0).ofMaxSize(100);
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    @Property(tries = 300)
    void normalizationIsIdempotent(@ForAll("rawRegions") String raw) {
        String once = normalizeRegion(raw);
        String twice = normalizeRegion(once);
        require(once.equals(twice), "normalize không idempotent");
    }

    @Property(tries = 300)
    void groupingPreservesCountAndSum(@ForAll("orders") List<Order> data) {
        Map<String, Long> groupedCounts = countByRegion(data);
        Map<String, Long> groupedRevenue = revenueByRegion(data);

        long actualCount = groupedCounts.values().stream()
                .mapToLong(Long::longValue).sum();
        long expectedRevenue = data.stream()
                .mapToLong(o -> o.amountVnd).sum();
        long actualRevenue = groupedRevenue.values().stream()
                .mapToLong(Long::longValue).sum();

        require(actualCount == data.size(),
                "Gom nhóm đã làm mất hoặc nhân bản bản ghi");
        require(actualRevenue == expectedRevenue,
                "Tổng tiền qua gom nhóm khác tổng đầu vào");
    }

    @Property(tries = 300)
    void groupingMatchesIndependentOracle(
            @ForAll("orders") List<Order> data) {
        // Oracle đơn giản: vòng lặp độc lập với Collectors.groupingBy.
        Map<String, Long> expected = new HashMap<>();
        for (Order order : data) {
            String key = normalizeRegion(order.region);
            expected.merge(key, order.amountVnd, Math::addExact);
        }

        Map<String, Long> actual = revenueByRegion(data);
        require(expected.equals(actual),
                "Kết quả grouping khác oracle vòng lặp");
    }

    @Property(tries = 300)
    void aggregationDoesNotDependOnInputOrder(
            @ForAll("orders") List<Order> data) {
        List<Order> reversed = new ArrayList<>(data);
        Collections.reverse(reversed);

        Map<String, Long> original = revenueByRegion(data);
        Map<String, Long> reordered = revenueByRegion(reversed);
        require(original.equals(reordered),
                "Đổi thứ tự đầu vào làm đổi số tổng");
    }

    @Example
    void handlesEmptyInputAndMissingRegion() {
        require(revenueByRegion(Collections.emptyList()).isEmpty(),
                "Dữ liệu rỗng phải tạo map rỗng");

        List<Order> one = Arrays.asList(new Order(null, 100L));
        require(Long.valueOf(100L).equals(
                revenueByRegion(one).get("UNKNOWN")),
                "Region null cần được chuẩn hóa thành UNKNOWN");
    }

    @Example
    void detectsOverflowInsteadOfReturningWrongSum() {
        List<Order> input = Arrays.asList(
                new Order("HN", Long.MAX_VALUE),
                new Order("HN", 1L));
        try {
            revenueByRegion(input);
            throw new AssertionError("Phải phát hiện tràn long");
        } catch (ArithmeticException expected) {
            // Math.addExact đã chặn tổng vượt miền long.
        }
    }
}
```

### Đọc từng phần của ví dụ

- `@Provide` khai báo **generator** được gọi tên `rawRegions` và `orders`.
- `Arbitraries.longs().between(0L, 1_000_000L)` tạo số tiền hợp lệ trong miền đã chọn; `oneOrder.list().ofMinSize(0).ofMaxSize(100)` tạo danh sách có nhiều kích thước, bao gồm **rỗng**.
- `Combinators.combine(...).as(Order::new)` sinh đối tượng `Order` từ các thành phần; dễ mở rộng thêm trạng thái thanh toán, thời gian hoặc ID.
- `@Property(tries = 300)` yêu cầu framework thử nhiều dữ liệu trong miền generator. Số lần thử là cấu hình, không phải độ bao phủ được bảo đảm.
- `@Example` giữ các trường hợp **biên quan trọng** như `null`, tập rỗng và tràn số, ngay cả khi generator thường không sinh tới.
- `Math.addExact` bảo đảm phép cộng `long` sẽ ném ngoại lệ khi tràn thay vì lặng lẽ quay vòng. Generator số tiền thông thường tránh tràn để các bất biến thành công có tiền điều kiện rõ ràng.

Với dữ liệu mẫu, phương thức nhóm bằng Stream API là **đối tượng đang kiểm thử**, còn vòng lặp `for` là **oracle tương đối độc lập**. Nếu thay `Collectors.groupingBy` bằng một phép nhóm viết tay mà dùng y hệt thuật toán ở hai bên, oracle sẽ bớt khả năng phát hiện lỗi chung. Độ độc lập của logic kiểm tra rất quan trọng.

## 6. Không chỉ so tổng: một bất biến có thể bỏ sót nhiều lỗi

Giả sử dữ liệu:

```text
HN,100
HCM,200
DN,0
```

Nếu lập trình viên vô tình viết:

```java
List<Order> kept = orders.stream()
        .filter(o -> o.amountVnd > 0)
        .collect(Collectors.toList());
```

Thì **tổng tiền vẫn là 300**, nhưng bản ghi `DN,0` đã biến mất. Thuộc tính “tổng tiền được bảo toàn” **không phát hiện** lỗi này. Thuộc tính “số bản ghi được bảo toàn” sẽ phát hiện.

Ngược lại, nếu code không chuẩn hóa khóa và nhóm `"HN"` với `" hn "` thành hai nhóm riêng, **tổng tiền và số dòng vẫn có thể đúng**. Khi đó cần bất biến chuẩn hóa khóa và oracle so sánh **giá trị theo từng nhóm**.

| Lỗi ẩn | Sum conservation | Count conservation | Kiểm tra theo khóa/oracle |
| --- | --- | --- | --- |
| Làm mất bản ghi số tiền 0 | Có thể vẫn pass | Fail | Có thể fail |
| Gán sai khu vực nhưng giữ số tiền | Pass | Pass | Fail |
| Làm trùng một bản ghi có số tiền dương | Fail | Fail | Fail |
| Nhân bản và bỏ sót các bản ghi có tiền triệt tiêu | Có thể pass | Có thể pass | Có thể fail |

Thiết kế nhiều thuộc tính **khác nhau về loại sai lệch được phát hiện** sẽ hữu ích hơn viết nhiều test cùng kiểm tra một tổng.

## 7. Metamorphic testing: kiểm tra quan hệ khi đầu vào biến đổi

Khi không thể biết trước toàn bộ đầu ra cho một bộ dữ liệu ngẫu nhiên, có thể kiểm tra **quan hệ giữa hai lần chạy**. Đây là cách kiểm thử theo quan hệ biến đổi (*metamorphic testing*).

### 7.1. Hoán vị dữ liệu không đổi kết quả tổng hợp

Với phép cộng số nguyên trong miền không tràn, đổi thứ tự bản ghi không được đổi **`Map<region, sum>`**. Thuộc tính `aggregationDoesNotDependOnInputOrder` ở mục 5 đã dùng phép đảo danh sách làm phép biến đổi.

Ta cũng có thể trộn danh sách bằng `Collections.shuffle(copy, new Random(seed))`. Không so sánh `Map.toString()` vì thứ tự hiển thị khóa của `HashMap` không được bảo đảm.

### 7.2. Nhân đôi số tiền làm các tổng tăng gấp đôi

Khi mọi `amountVnd` không âm và không tràn trong cả hai lần chạy:

\[
\operatorname{groupSum}(2 \times R)
=2 \times \operatorname{groupSum}(R)
\]

Một property bổ sung đặt trong lớp ví dụ mục 5:

```java
@Property(tries = 200)
void doublingAmountsDoublesEveryGroup(
        @ForAll("orders") List<Order> data) {
    List<Order> doubled = data.stream()
            .map(o -> new Order(
                    o.region, Math.multiplyExact(o.amountVnd, 2L)))
            .collect(Collectors.toList());

    Map<String, Long> original = revenueByRegion(data);
    Map<String, Long> updated = revenueByRegion(doubled);
    require(original.keySet().equals(updated.keySet()),
            "Thay amount không được đổi khóa nhóm");
    for (String region : original.keySet()) {
        long expected = Math.multiplyExact(original.get(region), 2L);
        require(updated.get(region) == expected,
                "Tổng nhóm không tăng gấp đôi");
    }
}
```

Phép so sánh `Long == long` trong ví dụ thực hiện **unboxing để so giá trị số**, không kiểm tra danh tính đối tượng. Miền sinh hiện tại bảo đảm không tràn khi nhân đôi. Nếu mở rộng giá trị tiền đến gần `Long.MAX_VALUE`, phải thay tiền điều kiện hoặc kiểm thử riêng hành vi từ chối do tràn.

### 7.3. Chia partition rồi gộp phải tương đương chạy toàn bộ

Với một tập đơn được chia thành hai phần `A` và `B` mà mỗi đơn xuất hiện đúng một lần:

\[
\operatorname{aggregate}(A \uplus B)
=\operatorname{merge}(
\operatorname{aggregate}(A),
\operatorname{aggregate}(B))
\]

Ký hiệu `\uplus` biểu thị hợp của hai phần **có giữ số lần xuất hiện**. Quy luật này đặc biệt quan trọng khi chuyển từ Java Stream tuần tự sang `parallelStream()` hoặc một engine phân tán, nơi dữ liệu được chia partition.

```java
// Đặt trong lớp DataProcessingProperties ở mục 5.
@Property(tries = 300)
void partitionAndMergeMatchesWhole(
        @ForAll("orders") List<Order> data) {
    int splitAt = data.size() / 2;
    List<Order> left = data.subList(0, splitAt);
    List<Order> right = data.subList(splitAt, data.size());

    Map<String, Long> merged = new HashMap<>(revenueByRegion(left));
    revenueByRegion(right).forEach(
            (key, value) -> merged.merge(key, value, Math::addExact));

    require(merged.equals(revenueByRegion(data)),
            "Gộp partition khác tổng hợp toàn bộ");
}
```

**Điều kiện bắt buộc:** phép gộp phải phù hợp với cách phân vùng, không được mất hoặc nhân bản đầu vào. Phép cộng số thực `double` có thể cho sai khác làm tròn khi đổi thứ tự; không thể mặc nhiên so bằng `==` nếu yêu cầu số học cho phép dung sai. Các phép toán phụ thuộc thứ tự, như `first()` hay nối chuỗi theo thời gian, cũng không thỏa quy luật trên nếu không bảo toàn thứ tự và quy tắc kết hợp.

## 8. Kiểm thử lọc, nhóm, join và bảo toàn bản ghi

### 8.1. Lọc: phân chia đầu vào thành kept và rejected

Nếu quy tắc phân loại là thuần (*pure*) và mọi bản ghi được xếp **đúng một** trạng thái:

```java
// Giả sử records là List<Order>, validOrder là Predicate<Order>.
Map<Boolean, List<Order>> partitions = records.stream()
        .collect(Collectors.partitioningBy(validOrder));

long kept = partitions.get(true).size();
long rejected = partitions.get(false).size();
if (kept + rejected != records.size()) {
    throw new AssertionError("Phân loại đã làm mất bản ghi");
}
```

`partitioningBy` trả về hai phía `true`/`false`, kể cả phía rỗng. Với pipeline thực tế, cần đo cả số bản ghi **không thể parse** trước khi tạo `Order`; nếu parser bỏ qua dòng lỗi, bất biến ở cấp `List<Order>` sẽ không phát hiện mất dòng từ file gốc.

Một quy luật tiếp theo là:

\[
\operatorname{inputCount}
=\operatorname{acceptedCount}
+\operatorname{rejectedCount}
\]

và, nếu mọi bản ghi được chấp nhận thuộc đúng một nhóm:

\[
\operatorname{acceptedCount}
=\sum_k \operatorname{countByGroup}(k)
\]

Các tổng tiền **sau lọc** phải được so với **tập accepted**, không tự động bằng tổng tiền của tất cả đầu vào.

### 8.2. Join: số dòng đúng phụ thuộc cardinality

Cho `orders` và `customers`:

| Quan hệ | Bất biến có thể kiểm tra |
| --- | --- |
| **Left join nhiều-một**, `customerId` duy nhất ở bảng khách hàng | Số dòng kết quả bằng số dòng orders |
| **Inner join nhiều-một** | Số dòng kết quả bằng số orders có đối tác; không vượt số orders |
| **Left join một-nhiều** | Số dòng kết quả có thể lớn hơn số orders; không áp dụng bất biến đếm như trường hợp nhiều-một |
| **Join có thể thiếu đối tác** | `matched + unmatched = input` dưới quy tắc phân loại rõ ràng |

Ví dụ kiểm thử generator cho join nhiều-một nên:

1. Sinh một tập `customerId` không trùng.
2. Sinh các đơn hàng, có bản ghi tham chiếu khách hàng tồn tại và một số bản ghi tham chiếu ID không tồn tại.
3. Chạy left join, kiểm tra số đơn được bảo toàn, số unmatched và tiền của từng đơn không bị nhân lên.
4. Biến đổi generator để cố tình sinh khóa khách hàng trùng, kiểm tra hệ thống **từ chối dữ liệu tham chiếu sai** hoặc áp dụng quy tắc chọn một bản ghi đã được định nghĩa.

Nếu một khách hàng có nhiều phiên bản hợp lệ theo thời gian, phải xác định logic chọn phiên bản (effective time/SCD) trước khi viết bất biến. Không thể dùng “khóa luôn duy nhất” khi mô hình dữ liệu cố ý lưu lịch sử.

### 8.3. Khử trùng: phân biệt duplicate với cập nhật hợp lệ

Thuộc tính “mỗi `orderId` chỉ còn một dòng” phù hợp với bảng **trạng thái hiện hành** nếu hợp đồng quy định upsert theo ID. Nhưng dòng sự kiện **append-only** có thể chứa nhiều cập nhật hợp lệ của cùng đơn, ví dụ `Created`, `Paid` và `Cancelled`. Khi đó deduplicate theo `orderId` sẽ làm mất thông tin. Generator cần mô phỏng đúng phiên bản sự kiện, ID sự kiện và quy tắc nghiệp vụ.

## 9. Shrinking: từ đầu vào dài đến phản ví dụ dễ hiểu

Khi một thuộc tính thất bại, framework thử **thu nhỏ đầu vào** trong phạm vi mà generator cho phép. Với danh sách đơn, shrinker có thể thử giảm số phần tử, giảm giá trị số hoặc chọn một khóa đơn giản hơn.

Giả sử code lỗi bỏ bản ghi có `amountVnd == 0`, nhưng chỉ kiểm tra bảo toàn số dòng. Một phản ví dụ lý tưởng là:

```text
Input:  [Order(region="HN", amountVnd=0)]
Actual: [] 
Expected count: 1
Actual count: 0
```

Trường hợp này dễ hiểu hơn một danh sách 100 đơn lẫn nhiều trạng thái. Tuy nhiên, shrinking **không bảo đảm luôn tìm được phản ví dụ nhỏ nhất tuyệt đối**; kết quả phụ thuộc generator và cách định nghĩa điều kiện lỗi.

Để một lần chạy thất bại có thể tái hiện:

- Lưu **seed** và phản ví dụ mà framework báo, kèm phiên bản generator, mã nguồn, JDK và thư viện kiểm thử khi cần.
- Chạy lại với **cùng seed và cấu hình** theo khả năng hỗ trợ của framework; chú ý thay đổi phiên bản generator có thể làm chuỗi dữ liệu khác.
- Sau khi sửa lỗi, bổ sung một `@Example` cố định cho phản ví dụ nhỏ bên cạnh property, giúp chống tái phát rõ ràng.
- Tránh generator lấy `Instant.now()`, `Math.random()` hoặc gọi dịch vụ ngoài không kiểm soát; chúng làm giảm tính tái lập.
- Nếu thuộc tính liên quan song song, đừng mặc định seed kiểm soát được **lịch thực thi thread**. Các lỗi race có thể cần stress test và cách điều khiển lịch riêng.

**Đừng viết property chỉ để nó xanh.** Nếu test tìm thấy một phản ví dụ nằm trong miền nghiệp vụ hợp lệ, hãy kiểm tra hợp đồng và sửa triển khai. Chỉ thu hẹp miền generator khi thật sự có tiền điều kiện được nghiệp vụ xác nhận; không loại dữ liệu khó chỉ vì nó làm test thất bại.

## 10. Kiểm thử song song và phân tán

### Java `parallelStream()`

Các hàm `map`, `filter` và classifier của `groupingBy` nên thuần, không sửa biến dùng chung thiếu đồng bộ. Có thể viết một thuộc tính so sánh kết quả tuần tự và song song:

```java
@Property(tries = 300)
void parallelMatchesSequential(@ForAll("orders") List<Order> data) {
    Map<String, Long> sequential = revenueByRegion(data);
    Map<String, Long> parallel = data.parallelStream().collect(
            Collectors.groupingBy(
                    o -> normalizeRegion(o.region),
                    Collectors.reducing(
                            0L, o -> o.amountVnd, Math::addExact)));

    require(sequential.equals(parallel),
            "Parallel aggregation khác tuần tự");
}
```

Với `long` trong miền không tràn, phép cộng có tính kết hợp và giao hoán, nên hai cách cho kết quả bằng nhau. Với `double`, khác biệt thứ tự cộng có thể gây chênh lệch làm tròn; nếu nghiệp vụ cho phép, dùng giới hạn sai số được giải thích rõ thay vì so bằng tuyệt đối. `Map.equals` kiểm tra ánh xạ khóa-giá trị, không phụ thuộc thứ tự in.

Một property cho kết quả đúng không đủ để loại trừ **race condition**, deadlock hoặc rò rỉ tài nguyên; cần thêm kiểm thử đồng thời và thử tải phù hợp khi pipeline dùng trạng thái chung, I/O hoặc executor.

### Engine phân tán

Với Spark hoặc công cụ xử lý phân tán khác, có thể sinh một tập dữ liệu nhỏ rồi:

1. Chạy **oracle tuần tự** trên JVM.
2. Nạp đúng tập đó thành nhiều partition, thay đổi số partition và phân bố khóa.
3. Chạy phép xử lý phân tán và thu **kết quả đủ nhỏ** để so sánh theo khóa.
4. Thử đầu vào trống, khóa nóng, dữ liệu trùng và lỗi một task/partition.
5. Xác nhận retry hoặc chạy lại không làm đầu ra được công bố trùng nếu hợp đồng yêu cầu idempotency.

Với kết quả lớn, không được `collect()` mọi dữ liệu về driver chỉ để so sánh. Có thể đối chiếu metric theo partition, checksum phù hợp hoặc mẫu dữ liệu có chủ đích; cần hiểu giới hạn của kiểm tra gần đúng.

## 11. Streaming: bất biến phụ thuộc cửa sổ, trạng thái và thời điểm quan sát

Trong streaming, cùng một tập sự kiện có thể tạo kết quả trung gian khác nhau vì **thứ tự đến**, **thời gian sự kiện**, **watermark**, **grace** và **điểm khôi phục trạng thái**. Vì vậy phải nêu rõ *khi nào* bất biến được kiểm tra.

Ví dụ, tính doanh thu trong các cửa sổ tumbling 5 phút:

- Sự kiện 10:01 thuộc cửa sổ `[10:00, 10:05)`; sự kiện đúng 10:05 thuộc cửa sổ kế tiếp `[10:05, 10:10)`.
- Một sự kiện có event time 10:02 nhưng đến lúc 10:07 có thể vẫn được nhận hoặc bị coi quá trễ, phụ thuộc watermark/grace và hợp đồng xử lý.
- Tổng doanh thu lúc 10:04 chỉ là **tổng tạm thời** khi cửa sổ chưa hoàn tất; không nên so với tổng batch của mọi sự kiện sẽ đến trong tương lai.

Những thuộc tính nên kiểm tra:

| Thuộc tính | Tiền điều kiện/phạm vi |
| --- | --- |
| Mỗi sự kiện thuộc đúng một cửa sổ tumbling | Dùng quy tắc half-open `[start, end)` và event time hợp lệ |
| Tổng theo cửa sổ bằng batch oracle | Chỉ tính các sự kiện được chấp nhận theo chính sách late event, tại thời điểm cửa sổ đã chốt |
| Thứ tự nhận thay đổi không làm đổi tổng cuối | Các sự kiện như nhau và vẫn nằm trong vùng được chấp nhận; aggregator kết hợp được |
| Khôi phục sau lỗi không làm tổng tăng đôi | Trạng thái, offset, checkpoint và ghi kết quả có bảo đảm phù hợp |
| Số bản ghi lỗi/đến trễ được ghi nhận | Hệ thống có kênh hoặc metric biểu diễn rõ record bị từ chối |

Đối với stream có join, generator nên tạo **hai chuỗi sự kiện** cùng khóa hoặc không khớp, với các timestamp ở ranh giới cửa sổ, sau đó mô phỏng nhiều thứ tự đến. Không thể mặc định “mọi cặp trùng khóa sẽ join” khi engine áp dụng giới hạn thời gian hoặc loại bỏ state cũ.

Các property mô tả **logic nghiệp vụ**; test end-to-end còn phải kiểm tra **timeout, backpressure, retry, duplicate và retention**. Việc một engine cung cấp checkpoint không tự bảo đảm phép ghi ra hệ ngoài có exactly-once.

## 12. Những sai lầm thường gặp khi viết property-based test

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Generator chỉ sinh giá trị “đẹp” | Không chạm tới rỗng, null, trùng khóa, biên | Sinh có chủ đích các lớp tương đương và giá trị biên |
| Test sao chép nguyên thuật toán production | Cùng lỗi có thể xuất hiện trong test và triển khai | Dùng oracle đơn giản/độc lập hoặc quan hệ metamorphic |
| Bất biến không có tiền điều kiện | Fail giả khi có lọc, join, overflow hoặc rounding hợp lệ | Ghi rõ miền và hợp đồng đầu ra |
| Chỉ kiểm tra tổng, bỏ qua số dòng và từng nhóm | Có thể bỏ sót bản ghi số tiền 0 hoặc gán sai khóa | Kết hợp count, sum, key set, oracle |
| Dùng `==` tuyệt đối với `double` | Thứ tự cộng làm tròn khác nhau | Chọn mô hình số tiền chính xác hoặc tolerance phù hợp |
| Dựa vào thứ tự `HashMap` | Kết quả in có thể thay đổi | So `Map.equals` hoặc sắp xếp để hiển thị |
| Lạm dụng `assume` bỏ nhiều đầu vào | Ít trường hợp hợp lệ được thực thi | Sinh dữ liệu hợp lệ trực tiếp theo cấu trúc |
| Bỏ seed và phản ví dụ sau lỗi | Khó tái hiện và chống tái phát | Ghi seed, lưu regression example |
| Sinh dữ liệu phụ thuộc thời gian/hệ thống | Test không ổn định giữa máy và lần chạy | Cố định `Clock`, `ZoneId`, `Locale`, dữ liệu tham chiếu |
| Property kết quả đúng nên kết luận không có race | Race có thể hiếm và phụ thuộc lịch thread | Bổ sung kiểm thử đồng thời, stress, fault injection |
| Dùng test trên tập quá nhỏ như chứng minh hiệu năng | Correctness và throughput là hai thuộc tính khác nhau | Tách bài đo hiệu năng, profile trên dữ liệu đại diện |

## 13. Quy trình áp dụng vào module DATA_PROCESSING

Khi phát triển một pipeline mới, có thể triển khai theo trình tự:

1. **Viết hợp đồng mỗi bước:** số bản ghi vào/ra, trường bắt buộc, khóa, quy tắc filter, cardinality join, phép tổng hợp và chính sách dữ liệu lỗi.
2. **Chọn bất biến có giá trị:** bảo toàn count/sum khi thích hợp, idempotence normalize, không thay đổi kết quả do hoán vị, tính tương đương giữa partition và toàn bộ, tính đúng theo key.
3. **Thiết kế generator phản ánh miền:** kích thước, phân bố khóa, null/missing, duplicate, dữ liệu trễ, timestamp biên, số lớn và tình huống thiếu join partner.
4. **Dùng oracle đơn giản:** vòng lặp tuần tự hoặc phép tính độc lập trên tập nhỏ; kết hợp metamorphic properties khi không thể biết trước toàn bộ kết quả.
5. **Cho framework sinh và shrink:** đọc phản ví dụ cùng seed; xác định lỗi ở đặc tả, pipeline hay generator.
6. **Lưu regression test:** sau khi sửa, ghi lại ca nhỏ gây lỗi để test nhanh ngay cả khi số lần sinh ngẫu nhiên thay đổi.
7. **Mở rộng thực thi:** so tuần tự với song song, theo partition và theo cửa sổ; xác minh khả năng chịu lỗi/retry/idempotency trong tích hợp.
8. **Theo dõi chất lượng thực tế:** đưa các chỉ số count, sum, rejected, unmatched, duplicate và lineage vào giám sát để phát hiện sai lệch sau triển khai.

Một bất biến nên trả lời được câu hỏi cụ thể: **“Điều gì phải luôn đúng, trên miền dữ liệu nào, ở giai đoạn nào và tại thời điểm nào?”**. Khi trả lời rõ bốn phần này, property-based testing giúp khám phá nhiều lỗi tinh vi của pipeline hơn việc chỉ kiểm tra một vài dòng ví dụ, đồng thời tạo nền tảng kiểm chứng đáng tin cậy cho xử lý batch, streaming và phân tán.
