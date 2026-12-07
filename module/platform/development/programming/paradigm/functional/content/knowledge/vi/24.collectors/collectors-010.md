# teeing để tính hai kết quả trong cùng một quá trình thu thập

Một báo cáo bán hàng thường cần **nhiều chỉ số trên cùng một tập dữ liệu**: số giao dịch và tổng doanh thu, tổng tiền và giao dịch có giá trị lớn nhất, hoặc số đơn hàng và tập các danh mục đã xuất hiện. Nếu viết mỗi chỉ số bằng một terminal operation riêng, ta có thể phải tạo hai Stream và duyệt nguồn hai lần. Với nguồn chỉ dùng được một lượt, cách đó thậm chí không khả thi.

Từ **Java 12**, `Collectors.teeing` cho phép đưa **cùng mỗi phần tử** đến **hai collector phía dưới** (*downstream collectors*) trong **một quá trình thu thập**, rồi hợp nhất hai kết quả thành một giá trị.

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> prices = List.of(100, 200, 300);

String report = prices.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingInt(Integer::intValue),
        (count, sum) -> "Số giá: " + count + ", tổng: " + sum
    )
);

System.out.println(report); // Số giá: 3, tổng: 600
```

Đây không chỉ là một mẹo tránh viết hai vòng lặp. `teeing` minh họa trực tiếp tư duy **hợp thành các phép tổng hợp** trong lập trình hàm: từng collector mô tả cách tích lũy một loại kết quả, còn hàm hợp nhất quyết định tạo báo cáo cuối cùng. Bài học thuộc chương **Collector** của module **FUNCTIONAL_PROGRAMMING**, nối khái niệm hàm thuần, hàm bậc cao, dữ liệu bất biến, tính kết hợp, đệ quy suy luận và tác dụng phụ với cách sử dụng Stream API thực tế trong Java.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `Collectors.teeing` dùng để làm gì và nó khác hai terminal operations riêng biệt ra sao.
2. Đọc đúng chữ ký generic: hai downstream collectors có **cùng kiểu phần tử đầu vào**, nhưng được phép trả **hai loại kết quả khác nhau**.
3. Sử dụng `counting`, `summingLong`, `maxBy`, `mapping` và các collector khác làm downstream.
4. Thiết kế hàm `merger` nhận hai kết quả và tạo một **kiểu kết quả miền có ý nghĩa**.
5. Xử lý chính xác Stream rỗng, `Optional.empty()`, dữ liệu `null` và ngoại lệ của downstream/merger.
6. Kết hợp `teeing` với `groupingBy`, `partitioningBy`, `filtering` và `collectingAndThen`.
7. Phân biệt một lượt duyệt nguồn với chi phí của **hai nhánh tích lũy**.
8. Giải thích cách tích lũy/ghép kết quả trong parallel Stream và vai trò của **tính kết hợp**.
9. Chọn giữa `teeing`, `summarizingLong`, hai lần `collect`, `reduce` hoặc một `Collector.of` tự viết.
10. Kiểm thử độ đúng của báo cáo, trường hợp rỗng và các quyết định về bất biến, hiệu năng.

## 2. Vấn đề: hai kết quả trên một nguồn

Giả sử cần báo cáo số dòng hàng và tổng số lượng. Cách trực tiếp với danh sách dùng được nhiều lần:

```java
import java.util.List;

List<Integer> quantities = List.of(2, 3, 5, 8);

long count = quantities.stream().count();
int total = quantities.stream()
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(count); // 4
System.out.println(total); // 18
```

Đoạn này hợp lệ vì `quantities` là một `List` có thể tạo nhiều Stream. Nhưng **hai pipeline độc lập đã duyệt danh sách hai lần**.

Nếu nguồn được biểu diễn trực tiếp bởi **một đối tượng Stream**, không thể làm tương tự:

```java
import java.util.stream.Stream;

Stream<Integer> once = Stream.of(2, 3, 5, 8);
long count = once.count();

// Không hợp lệ khi thực thi: Stream đã dùng bởi count.
// int total = once.mapToInt(Integer::intValue).sum();
```

Stream trong Java là pipeline có vòng đời **chỉ dùng một lần**. Muốn lấy hai kết quả từ cùng một Stream, ta cần mô tả một **phép thu thập chung**, thay vì chạy hai terminal operations.

```java
import java.util.stream.Collectors;
import java.util.stream.Stream;

String summary = Stream.of(2, 3, 5, 8).collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingInt(Integer::intValue),
        (numberOfItems, sum) ->
            "count=" + numberOfItems + ", sum=" + sum
    )
);

System.out.println(summary); // count=4, sum=18
```

Phép `collect` cuối cùng xử lý một Stream và cho ra một giá trị báo cáo có đủ hai chỉ số.

## 3. Chữ ký `Collectors.teeing` và ý nghĩa generic

Về mặt khái niệm, chữ ký của `teeing` là:

```java
public static <T, R1, R2, R>
Collector<T, ?, R> teeing(
    Collector<? super T, ?, R1> downstream1,
    Collector<? super T, ?, R2> downstream2,
    BiFunction<? super R1, ? super R2, R> merger
);
```

Những tên kiểu quan trọng:

| Tham số kiểu | Ý nghĩa |
| --- | --- |
| `T` | Kiểu phần tử đầu vào chung của hai downstream |
| `R1` | Kiểu kết quả hoàn tất của downstream thứ nhất |
| `R2` | Kiểu kết quả hoàn tất của downstream thứ hai |
| `R` | Kiểu kết quả sau khi hàm `merger` kết hợp `R1` và `R2` |

Hai downstream **không bắt buộc** tạo cùng một kiểu kết quả:

```text
Stream<T>
   |
   v
Collector<T, ?, R1>  --> R1
   |
   +-- Collector<T, ?, R2> --> R2
                              |
                              v
                    BiFunction<R1,R2,R>
                              |
                              v
                              R
```

Đọc sơ đồ theo ý nghĩa: mỗi phần tử `T` được đưa đến **cả hai collector**, hai collector tạo ra kết quả riêng, sau đó merger biến cặp kết quả thành `R`. Sơ đồ không có nghĩa là downstream thứ hai phải đợi downstream thứ nhất hoàn tất.

### Ví dụ kết quả hai kiểu khác nhau

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Bình", "Chi");

String result = names.stream().collect(
    Collectors.teeing(
        Collectors.counting(),                        // Long
        Collectors.mapping(
            String::toUpperCase,
            Collectors.joining(" | ")
        ),                                            // String
        (count, joined) -> count + " tên: " + joined   // String
    )
);

System.out.println(result); // 3 tên: AN | BÌNH | CHI
```

Ở đây `R1` là `Long`, `R2` là `String`, còn `R` cũng là `String` nhưng có ý nghĩa báo cáo khác.

## 4. Mô hình hoạt động: hai accumulator, một quá trình thu thập

Một collector trong Java có các phần logic: tạo bộ tích lũy (*supplier*), nhận phần tử (*accumulator*), ghép bộ tích lũy (*combiner*), hoàn tất kết quả (*finisher*) và tập đặc tính (*characteristics*).

`teeing` phối hợp **hai collector** thành một collector mới. Có thể hình dung quá trình:

```mermaid
flowchart TB
  S["Stream<T>"] --> E["Mỗi phần tử T"]
  E --> A1["Accumulator của downstream 1"]
  E --> A2["Accumulator của downstream 2"]
  A1 --> R1["Kết quả hoàn tất R1"]
  A2 --> R2["Kết quả hoàn tất R2"]
  R1 --> M["merger(R1, R2)"]
  R2 --> M
  M --> OUT["Kết quả R"]
```

Với stream tuần tự, ý tưởng gần với đoạn mã giả:

```text
state1 = downstream1.supplier()
state2 = downstream2.supplier()

for each element in source:
    downstream1.accumulator(state1, element)
    downstream2.accumulator(state2, element)

result1 = downstream1.finisher(state1)
result2 = downstream2.finisher(state2)
result = merger(result1, result2)
```

Đây là **mô hình tư duy**, không phải mã triển khai của JDK. Trong môi trường song song, có thể tồn tại nhiều cặp bộ tích lũy cục bộ và bước `combiner` trước khi có kết quả cuối.

### Một lần duyệt không đồng nghĩa chỉ làm một phép tính

`teeing` không biến hai phép tính thành một phép tính kỳ diệu:

- Phần tử đầu vào được cung cấp cho **cả hai downstream**.
- Mỗi downstream có thể thực hiện phép kiểm tra, ánh xạ hoặc cập nhật riêng.
- Bộ nhớ cần thiết phụ thuộc **cả hai bộ tích lũy**.
- Merger được áp dụng **sau khi hai kết quả downstream đã hoàn tất**, không phải sau từng phần tử.

Lợi ích chính là **chỉ cần một quá trình duyệt nguồn và diễn đạt rõ việc cùng xử lý một tập phần tử**, không phải luôn giảm một nửa thời gian CPU.

## 5. Ví dụ xuyên suốt: báo cáo giao dịch bất biến

Giả sử một ứng dụng lưu danh sách giao dịch đã được xác thực. Ta dùng một lớp bất biến đơn giản để các ví dụ không phụ thuộc `record`:

```java
import java.util.Objects;

final class Sale {
    private final String id;
    private final String category;
    private final long amountVnd;
    private final boolean paid;

    Sale(String id, String category, long amountVnd, boolean paid) {
        this.id = Objects.requireNonNull(id, "id");
        this.category = Objects.requireNonNull(category, "category");
        if (id.isBlank() || category.isBlank()) {
            throw new IllegalArgumentException("Blank id or category");
        }
        if (amountVnd < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        this.amountVnd = amountVnd;
        this.paid = paid;
    }

    String id() { return id; }
    String category() { return category; }
    long amountVnd() { return amountVnd; }
    boolean paid() { return paid; }
}
```

`String.isBlank()` có từ Java 11; `teeing` yêu cầu Java 12+, nên cách viết trên phù hợp với phiên bản tối thiểu của bài học.

Một kiểu báo cáo bất biến:

```java
final class SalesSummary {
    private final long count;
    private final long revenueVnd;

    SalesSummary(long count, long revenueVnd) {
        this.count = count;
        this.revenueVnd = revenueVnd;
    }

    long count() { return count; }
    long revenueVnd() { return revenueVnd; }

    @Override
    public String toString() {
        return "SalesSummary(count=" + count
            + ", revenueVnd=" + revenueVnd + ")";
    }
}
```

Dữ liệu minh họa:

```java
import java.util.List;

List<Sale> sales = List.of(
    new Sale("S-01", "Sách", 100_000L, true),
    new Sale("S-02", "Bút",   30_000L, true),
    new Sale("S-03", "Sách", 200_000L, false),
    new Sale("S-04", "Bút",   50_000L, true)
);
```

Lưu ý: mô hình chỉ xác thực số tiền **không âm**. Nó chưa bảo đảm việc cộng nhiều `long` không tràn, chưa thể hiện thuế, hoàn tiền hoặc dữ liệu đa tiền tệ. Với bài toán tài chính thật, cần quy định thêm miền giá trị và chính sách số học.

## 6. Bài toán đầu tiên: đếm và cộng doanh thu

Bây giờ dùng `teeing` để lấy **số giao dịch** và **tổng tiền** trong một `collect`:

```java
import java.util.stream.Collectors;

SalesSummary all = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    )
);

System.out.println(all);
// SalesSummary(count=4, revenueVnd=380000)
```

Phân tích:

- `Collectors.counting()`: đếm số phần tử, kết quả là `Long`.
- `Collectors.summingLong(Sale::amountVnd)`: lấy `long` từ từng `Sale` rồi cộng, kết quả là `Long`.
- `SalesSummary::new` là một `BiFunction<Long,Long,SalesSummary>` theo ngữ cảnh: Java có thể unbox hai đối số để gọi constructor nhận `long`.
- Toàn bộ biểu thức `sales.stream().collect(...)` trả `SalesSummary`.

### Chọn tên trường theo ngữ nghĩa

`count` không phải “số khách hàng” nếu một khách có thể mua nhiều lần. `revenueVnd` ở ví dụ là tổng `amountVnd` từ **tất cả giao dịch**, kể cả giao dịch `paid=false`. Nếu nghiệp vụ chỉ tính giao dịch đã thanh toán, phải đặt lọc đúng chỗ.

### Chỉ tính giao dịch đã thanh toán

```java
SalesSummary paidOnly = sales.stream()
    .filter(Sale::paid)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    ));

System.out.println(paidOnly);
// SalesSummary(count=3, revenueVnd=180000)
```

`filter` nằm **trước** `teeing`: cả hai downstream nhận đúng các phần tử đã qua điều kiện `paid`.

## 7. Một ví dụ độc lập có thể biên dịch

Để tránh phụ thuộc vào những đoạn rời nhau trong tài liệu, dưới đây là chương trình Java hoàn chỉnh với cùng ý tưởng:

```java
import java.util.List;
import java.util.stream.Collectors;

public class TeeingDemo {
    static final class Sale {
        private final long amount;
        private final boolean paid;

        Sale(long amount, boolean paid) {
            if (amount < 0) throw new IllegalArgumentException();
            this.amount = amount;
            this.paid = paid;
        }

        long amount() { return amount; }
        boolean paid() { return paid; }
    }

    static final class Summary {
        final long count;
        final long total;

        Summary(long count, long total) {
            this.count = count;
            this.total = total;
        }

        @Override
        public String toString() {
            return "Summary(" + count + ", " + total + ")";
        }
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale(100, true),
            new Sale(200, false),
            new Sale(300, true)
        );

        Summary paid = sales.stream()
            .filter(Sale::paid)
            .collect(Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(Sale::amount),
                Summary::new
            ));

        System.out.println(paid); // Summary(2, 400)
    }
}
```

**Yêu cầu phiên bản:** `Collectors.teeing` có từ **Java 12**. `List.of` có từ Java 9, nên chương trình trên chạy được trên Java 12+ mà không cần `record` hay `Stream.toList` của các phiên bản sau.

## 8. Merger: nơi tạo kiểu kết quả có ý nghĩa

Hàm cuối của `teeing` không nhất thiết trả chuỗi hay mảng hai phần tử. Nên tạo một **kiểu đầu ra thể hiện nghiệp vụ**.

```java
import java.util.function.BiFunction;

BiFunction<Long, Long, SalesSummary> merge =
    (count, total) -> new SalesSummary(count, total);
```

Hàm này có dạng:

\[
merge : (R_1, R_2) \rightarrow R
\]

Với hai phép tích lũy, mô hình tổng quát:

\[
\operatorname{teeing}(C_1,C_2,merge)
\]

kết hợp hai kết quả `R1`, `R2` thành `R`.

### Khi nào nên dùng record?

Nếu dự án dùng Java 16+, kiểu kết quả có thể viết ngắn hơn:

```java
// Java 16+.
record SalesSummaryRecord(long count, long revenueVnd) {}

SalesSummaryRecord report = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummaryRecord::new
    )
);
```

`record` giúp biểu đạt một giá trị dựa trên các component và có sẵn accessor/`equals`/`hashCode`. Tuy nhiên, nếu component là list hoặc bean mutable, record không tự làm chúng bất biến sâu. Trong trường hợp ở trên, hai component `long` là primitive, nên không có tham chiếu mutable bị rò rỉ.

### Merger nên đơn giản và không có tác dụng phụ

```java
// Nên ưu tiên: xây giá trị kết quả.
(count, total) -> new SalesSummary(count, total)
```

Không nên dựa vào một merger để ghi giao dịch vào database, gửi email hoặc sửa trạng thái dùng chung. Thu thập dữ liệu là nơi tính toán; I/O nên được thực hiện sau đó tại ranh giới có thể kiểm soát. Bản thân `teeing` không bảo đảm merger hay downstream là hàm thuần; đó là lựa chọn của người thiết kế.

## 9. Hai kết quả khác nhau: tổng tiền và giao dịch lớn nhất

`teeing` hữu ích hơn ví dụ đếm + cộng khi hai downstream có **cấu trúc kết quả khác nhau**.

```java
import java.util.Comparator;
import java.util.Optional;
import java.util.stream.Collectors;

final class RevenueAndLargest {
    private final long totalVnd;
    private final Optional<Sale> largestSale;

    RevenueAndLargest(long totalVnd, Optional<Sale> largestSale) {
        this.totalVnd = totalVnd;
        this.largestSale = largestSale;
    }

    long totalVnd() { return totalVnd; }
    Optional<Sale> largestSale() { return largestSale; }
}

RevenueAndLargest report = sales.stream().collect(
    Collectors.teeing(
        Collectors.summingLong(Sale::amountVnd),
        Collectors.maxBy(
            Comparator.comparingLong(Sale::amountVnd)
        ),
        RevenueAndLargest::new
    )
);
```

Trong ví dụ này:

- Downstream 1 tạo `Long` tổng doanh thu.
- Downstream 2 tạo `Optional<Sale>` vì tập giao dịch có thể rỗng.
- Merger tạo `RevenueAndLargest` và **giữ nguyên khả năng không có giao dịch lớn nhất**.

### Vì sao giữ `Optional<Sale>`?

Nếu Stream rỗng, `summingLong` trả `0L`, còn `maxBy` trả `Optional.empty()`. Một kiểu báo cáo tốt nên diễn đạt rõ **không có giao dịch lớn nhất**, thay vì tự chọn giao dịch giả với mã `"UNKNOWN"`.

```java
RevenueAndLargest empty = List.<Sale>of().stream().collect(
    Collectors.teeing(
        Collectors.summingLong(Sale::amountVnd),
        Collectors.maxBy(
            Comparator.comparingLong(Sale::amountVnd)
        ),
        RevenueAndLargest::new
    )
);

System.out.println(empty.totalVnd());               // 0
System.out.println(empty.largestSale().isPresent()); // false
```

Không gọi `optional.get()` vô điều kiện bên trong merger nếu bộ dữ liệu có thể rỗng.

## 10. Tính min và max trong cùng một phép collect

Một ví dụ trực quan khác là tạo khoảng số:

```java
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

final class Range<T> {
    final Optional<T> min;
    final Optional<T> max;

    Range(Optional<T> min, Optional<T> max) {
        this.min = min;
        this.max = max;
    }
}

Range<Integer> range = List.of(8, 3, 12, 5).stream().collect(
    Collectors.teeing(
        Collectors.minBy(Comparator.<Integer>naturalOrder()),
        Collectors.maxBy(Comparator.<Integer>naturalOrder()),
        Range::new
    )
);

System.out.println(range.min.orElseThrow()); // 3
System.out.println(range.max.orElseThrow()); // 12
```

Nếu danh sách rỗng, cả hai `Optional` đều rỗng. Việc dùng `Optional<T>` diễn đạt chính xác miền kết quả của `min` và `max`.

### Có lựa chọn đơn giản hơn cho dữ liệu số

Nếu mục tiêu chỉ là `count`, `sum`, `min`, `max`, `average` trên cùng một thuộc tính `int` hoặc `long`, các collector `summarizingInt`/`summarizingLong` hoặc primitive stream `summaryStatistics` có thể **gọn và ít bộ tích lũy hơn**:

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics stats = IntStream.of(8, 3, 12, 5)
    .summaryStatistics();

System.out.println(stats.getMin()); // 3
System.out.println(stats.getMax()); // 12
```

Chọn `teeing` khi hai kết quả **khác ngữ nghĩa hoặc cần hai downstream khác nhau**, không phải chỉ vì cú pháp `teeing` mới.

## 11. Vì sao `teeing` không luôn tốt hơn `summarizingLong`?

Từ dữ liệu `Sale`, giả sử cần số giao dịch và tổng tiền. Ta có thể viết:

```java
import java.util.LongSummaryStatistics;
import java.util.stream.Collectors;

LongSummaryStatistics stats = sales.stream()
    .collect(Collectors.summarizingLong(Sale::amountVnd));

System.out.println(stats.getCount()); // 4
System.out.println(stats.getSum());   // 380000
```

`summarizingLong` đã có **cùng một bộ tích lũy** cho các thống kê trên **cùng phép trích một số**. Trong trường hợp chỉ cần count và sum, dùng nó có thể đơn giản hơn `teeing(counting(), summingLong(...), ...)`.

Nhưng có khác biệt ở **kiểu đầu ra**:

- `summarizingLong` trả `LongSummaryStatistics`, là một bộ tích lũy **có trạng thái mutable**.
- `teeing` có thể trả trực tiếp `SalesSummary` bất biến, phù hợp hợp đồng miền.
- `summarizingLong` cũng tính min, max, average, dù người gọi có thể không dùng.
- Hai phép tính hoàn toàn khác nhau, chẳng hạn tổng tiền và giao dịch có giá trị lớn nhất, không phải lúc nào cũng thay được bằng một statistics collector.

Có thể dùng `collectingAndThen` để chuyển thống kê mutable thành giá trị miền:

```java
SalesSummary summary = sales.stream().collect(
    Collectors.collectingAndThen(
        Collectors.summarizingLong(Sale::amountVnd),
        stats -> new SalesSummary(
            stats.getCount(),
            stats.getSum()
        )
    )
);
```

**Quy tắc lựa chọn:** Nếu đã có collector chuyên biệt đáp ứng đúng việc cần làm, ưu tiên API rõ hơn. `teeing` là công cụ hợp thành linh hoạt, không nhất thiết tối ưu cho mọi cặp chỉ số.

## 12. Lọc một lần trước `teeing` hay lọc từng nhánh?

Đây là một khác biệt thiết kế quan trọng.

### Lọc trước: cả hai downstream thấy cùng tập con

```java
SalesSummary paid = sales.stream()
    .filter(Sale::paid)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    ));
```

Cả `count` lẫn `revenueVnd` chỉ tính các `Sale` đã thanh toán.

### Lọc trong downstream: hai kết quả có thể dùng các tập con khác nhau

`Collectors.filtering` có từ **Java 9**. Nó chỉ chuyển phần tử đạt điều kiện đến collector phía trong:

```java
import java.util.stream.Collectors;

final class TotalCountAndPaidRevenue {
    final long allCount;
    final long paidRevenueVnd;

    TotalCountAndPaidRevenue(long allCount, long paidRevenueVnd) {
        this.allCount = allCount;
        this.paidRevenueVnd = paidRevenueVnd;
    }
}

TotalCountAndPaidRevenue mixed = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.filtering(
            Sale::paid,
            Collectors.summingLong(Sale::amountVnd)
        ),
        TotalCountAndPaidRevenue::new
    )
);

System.out.println(mixed.allCount);       // 4
System.out.println(mixed.paidRevenueVnd); // 180000
```

Cách này có ý nghĩa: **đếm tất cả giao dịch**, nhưng chỉ cộng tiền của những giao dịch đã thanh toán. Nếu `filter(Sale::paid)` nằm trước `teeing`, `allCount` sẽ không còn là số giao dịch toàn bộ.

### Không nhầm “cùng nguồn” với “cùng chính sách lọc”

Mọi phần tử đầu vào `teeing` được đưa tới **hai downstream ở cấp ngoài**. Tuy nhiên, mỗi downstream có thể tự dùng `filtering` hoặc `mapping` để quyết định phần tử nào thực sự được đưa vào bộ tích lũy con của nó. Đây là một lý do `teeing` hữu ích hơn một `summarizingLong` duy nhất.

## 13. Kết hợp `teeing` với `groupingBy`

Khi cần **một bộ chỉ số cho từng nhóm**, ta đặt `teeing` ở vị trí downstream của `groupingBy`:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, SalesSummary> byCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Sale::amountVnd),
            SalesSummary::new
        )
    ));

System.out.println(byCategory.get("Sách"));
// SalesSummary(count=2, revenueVnd=300000)

System.out.println(byCategory.get("Bút"));
// SalesSummary(count=2, revenueVnd=80000)
```

Mô hình:

```text
Stream<Sale>
  |
  +-- groupingBy(category)
         |
         +-- "Sách" -> teeing(count, sum) -> SalesSummary
         |
         +-- "Bút"  -> teeing(count, sum) -> SalesSummary
```

**Lưu ý:** `Collectors.groupingBy` mặc định trả một `Map` mà tính bất biến, thứ tự khóa và implementation không phải những điều được bảo đảm như một API nghiệp vụ bất biến. Nếu cần một kết quả ổn định ở lõi, hãy tạo bản sao hoặc mô hình dữ liệu thích hợp sau khi collect.

### Nhóm không xuất hiện không tự có báo cáo rỗng

Trong ví dụ, `byCategory.get("Quần áo")` trả `null` vì không có nhóm như vậy. Điều này khác với `partitioningBy`, nơi kết quả được xác định theo hai khóa Boolean.

Nếu nghiệp vụ cần **mọi danh mục đã định nghĩa**, kể cả danh mục không có giao dịch, phải bổ sung chính sách điền nhóm rỗng từ danh sách danh mục được tin cậy.

## 14. Kết hợp `teeing` với `partitioningBy`

Với một phân loại hai nhánh đúng/sai, có thể lấy báo cáo cho giao dịch đã thanh toán và chưa thanh toán:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, SalesSummary> byPaid = sales.stream()
    .collect(Collectors.partitioningBy(
        Sale::paid,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Sale::amountVnd),
            SalesSummary::new
        )
    ));

System.out.println(byPaid.get(true));
// SalesSummary(count=3, revenueVnd=180000)

System.out.println(byPaid.get(false));
// SalesSummary(count=1, revenueVnd=200000)
```

`partitioningBy` cung cấp kết quả cho cả hai khóa `true` và `false`, kể cả khi một nhánh không có phần tử. Với downstream `teeing(counting(), summingLong(...),...)`, nhánh rỗng có báo cáo `count=0, revenueVnd=0`.

### Hai báo cáo theo nhánh khác với hai báo cáo trên cùng tập

- `teeing(C1, C2, merge)`: **hai phép tổng hợp** trên đầu vào chung.
- `partitioningBy(predicate, downstream)`: **chia phần tử thành hai nhóm** Boolean, sau đó tổng hợp trong từng nhóm.
- `partitioningBy(predicate, teeing(...))`: **mỗi nhóm** nhận hai phép tổng hợp.

Không thay thế chúng tùy tiện, vì kết quả có ý nghĩa khác nhau.

## 15. Kết hợp với `mapping` và `joining`

`teeing` có thể tạo hai kết quả khác bản chất: một số và một chuỗi trình bày.

```java
import java.util.stream.Collectors;

final class CategoryAndCount {
    final long count;
    final String categoriesText;

    CategoryAndCount(long count, String categoriesText) {
        this.count = count;
        this.categoriesText = categoriesText;
    }
}

CategoryAndCount report = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            Sale::category,
            Collectors.joining(", ")
        ),
        CategoryAndCount::new
    )
);

System.out.println(report.count);          // 4
System.out.println(report.categoriesText);
// Sách, Bút, Sách, Bút
```

Phép `mapping` chuyển từng `Sale` thành `String` danh mục, rồi `joining` nối các chuỗi theo encounter order của nguồn có thứ tự như `List` trong ví dụ tuần tự.

### Nếu cần tập danh mục không trùng

```java
import java.util.Set;
import java.util.stream.Collectors;

final class CountAndCategories {
    final long count;
    final Set<String> categories;

    CountAndCategories(long count, Set<String> categories) {
        this.count = count;
        this.categories = Set.copyOf(categories);
    }
}

CountAndCategories result = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            Sale::category,
            Collectors.toSet()
        ),
        CountAndCategories::new
    )
);
```

`Set.copyOf` (Java 10+) giúp kết quả không chứa cấu trúc set mutable do collector tạo ra; các phần tử `String` bất biến. `toSet`/`Set.copyOf` không bảo đảm một thứ tự liệt kê cố định, nên không dùng nó để tạo báo cáo cần thứ tự hiển thị ổn định.

## 16. Một nguồn chỉ dùng được một lượt

`teeing` đặc biệt hữu ích khi người gọi **chỉ có một Stream đã được cung cấp**:

```java
import java.util.stream.Collectors;
import java.util.stream.Stream;

static SalesSummary collectSales(Stream<Sale> source) {
    return source.collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    ));
}
```

Nếu API nhận `Stream<Sale>`, không thể chạy `source.count()` rồi quay lại `source.collect(...)`. `teeing` cho phép **tạo cả hai kết quả trong một terminal operation**.

### Một lần duyệt không đồng nghĩa một lần đọc I/O luôn thành công

Nếu phần tử đến từ tệp, cơ sở dữ liệu hoặc socket, việc sử dụng `teeing` không tự tạo transaction, snapshot nhất quán, retry hay xác nhận nguồn. Đọc dữ liệu ngoài là hiệu ứng cần hợp đồng riêng.

Với Stream giữ tài nguyên, nên dùng `try-with-resources` khi nguồn yêu cầu đóng:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;
import java.util.stream.Collectors;
import java.util.stream.Stream;

static final class LineStatistics {
    final long lineCount;
    final long characterCount;

    LineStatistics(long lineCount, long characterCount) {
        this.lineCount = lineCount;
        this.characterCount = characterCount;
    }
}

static LineStatistics collectFromLines(Path path)
        throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
            .filter(s -> !s.isBlank())
            .collect(Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(String::length),
                LineStatistics::new
            ));
    }
}
```

Ở đây `LineStatistics.lineCount` đếm số dòng không rỗng sau khi lọc, còn `characterCount` tổng hợp độ dài Java `String.length()` của các dòng ấy (đơn vị mã UTF-16, không nhất thiết là số ký tự người dùng nhìn thấy). Các khai báo `static` minh họa cần đặt bên trong một lớp Java. Kiểu kết quả có tên phù hợp giúp tránh nhầm số ký tự với doanh thu hoặc dữ liệu tài chính.

### Nguồn có thể thất bại ở giữa quá trình

Nếu việc đọc phần tử bị lỗi trước khi Stream hoàn thành, `collect` có thể ném exception; **không có bảo đảm kết quả báo cáo hoàn chỉnh**. Đừng dùng các kết quả tích lũy tạm để báo “thành công” nếu thiếu dữ liệu; tầng biên cần quy tắc xử lý lỗi hoặc retry, kể cả trường hợp dữ liệu nguồn đã thay đổi giữa hai lần thử.

## 17. Xử lý Stream rỗng và Optional

Một trong những bẫy hay gặp là kết hợp một collector luôn có giá trị với một collector có kết quả `Optional`.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

Optional<Integer> greatest = List.<Integer>of().stream()
    .collect(Collectors.maxBy(
        Comparator.<Integer>naturalOrder()
    ));

System.out.println(greatest.isPresent()); // false
```

Nếu viết `teeing(counting(), maxBy(...), (count,max) -> max.get())`, Stream rỗng sẽ gây `NoSuchElementException`.

### Lựa chọn 1: giữ Optional trong kiểu kết quả

```java
final class CountAndMax {
    final long count;
    final Optional<Integer> max;

    CountAndMax(long count, Optional<Integer> max) {
        this.count = count;
        this.max = max;
    }
}

CountAndMax report = List.<Integer>of().stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.maxBy(Comparator.<Integer>naturalOrder()),
        CountAndMax::new
    )
);

System.out.println(report.count);           // 0
System.out.println(report.max.isPresent()); // false
```

### Lựa chọn 2: xác định fallback nghiệp vụ

Nếu hợp đồng UI yêu cầu hiển thị dấu gạch khi không có giá trị:

```java
String display = List.<Integer>of().stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.maxBy(Comparator.<Integer>naturalOrder()),
        (count, max) ->
            "Có " + count + " mục; lớn nhất: "
                + max.map(String::valueOf).orElse("—")
    )
);
```

Đây chỉ là **fallback hiển thị**, không có nghĩa “giá trị lớn nhất của tập rỗng bằng 0”.

### Merger không tự chạy hai nhánh thay thế

`teeing` không có ý nghĩa “thử collector thứ nhất, nếu lỗi thì dùng collector thứ hai”. **Cả hai downstream được dùng trong cùng quá trình thu thập**. Nếu một nhánh ném lỗi, toàn bộ `collect` có thể thất bại; merger không phải cơ chế khôi phục lỗi.

## 18. `null`, lỗi dữ liệu và trường hợp ngoài miền

`teeing` không loại bỏ rủi ro `null`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> values = Arrays.asList(10, null, 20);

// Có thể ném NullPointerException trong downstream summingInt:
// values.stream().collect(Collectors.teeing(
//     Collectors.counting(),
//     Collectors.summingInt(Integer::intValue),
//     (count, sum) -> count + ":" + sum
// ));
```

Trong ví dụ này:

- `counting` có thể đếm cả phần tử null.
- `summingInt(Integer::intValue)` không thể gọi `intValue()` trên null.
- Nếu một downstream thất bại, không có báo cáo hợp lệ của toàn bộ `teeing`.

### Bỏ null trước khi chia hai nhánh

```java
import java.util.Objects;
import java.util.stream.Collectors;

String report = values.stream()
    .filter(Objects::nonNull)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingInt(Integer::intValue),
        (count, sum) -> count + ":" + sum
    ));

System.out.println(report); // 2:30
```

Cách này diễn đạt “chỉ tính phần tử có giá trị”. Nhưng nếu nghiệp vụ muốn **đếm cả số phần tử thiếu** và cộng các số hiện có, phải đặt hai chính sách riêng:

```java
String mixed = values.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.filtering(
            Objects::nonNull,
            Collectors.summingInt(Integer::intValue)
        ),
        (count, sum) -> count + ":" + sum
    )
);

System.out.println(mixed); // 3:30
```

**Điểm mấu chốt:** Tập phần tử mà mỗi nhánh tính có thể khác nhau nếu chính downstream áp dụng `filtering`. Quy tắc dữ liệu thiếu phải được công bố chứ không ẩn trong cú pháp collect.

## 19. Độ đúng số học: tràn số và giá trị tiền

`Collectors.summingInt` và `Collectors.summingLong` có thể tràn theo kiểu số tương ứng. `teeing` không thay đổi điều này.

```java
import java.util.stream.Collectors;
import java.util.stream.Stream;

long correctForExample = Stream.of(
    1_500_000_000, 1_500_000_000
).collect(Collectors.summingLong(Integer::longValue));

System.out.println(correctForExample); // 3000000000
```

Nếu dùng `summingInt`, tổng nằm ngoài miền `int`.

### Chuyển kiểu trước phép nhân

```java
long squareSum = Stream.of(50_000, 60_000).collect(
    Collectors.summingLong(n -> (long) n * n)
);

System.out.println(squareSum); // 6100000000
```

Viết `n -> n * n` rồi mới chuyển kết quả sang `long` có thể đã làm tràn `int`. Hãy xác định kiểu của **biểu thức số học**, không chỉ kiểu kết quả collector.

### `long` cũng có giới hạn

Ngay cả `summingLong` cũng có thể tràn nếu số tiền/số lượng vượt miền `long`. Với tổng tiền cần độ chính xác lớn, có thể dùng `BigDecimal`:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Collectors;

List<BigDecimal> amounts = List.of(
    new BigDecimal("1.25"),
    new BigDecimal("2.50")
);

BigDecimal total = amounts.stream().collect(
    Collectors.reducing(
        BigDecimal.ZERO,
        BigDecimal::add
    )
);

System.out.println(total); // 3.75
```

Trong một bài toán thực tế, nếu muốn dùng `teeing` với số tiền thập phân, đặt `reducing(BigDecimal.ZERO, ...)` làm một downstream và một collector khác ở nhánh còn lại.

**Không chọn `averagingDouble` cho tiền chính xác** chỉ vì nó dễ kết hợp với `teeing`. Hợp đồng số học và quy tắc làm tròn cần được xác định theo miền nghiệp vụ.

## 20. Bất biến của kết quả và nguồn dữ liệu

Một bộ thu thập có thể dùng trạng thái mutable **nội bộ**, nhưng merger nên trả một **giá trị ổn định** cho lõi ứng dụng nếu báo cáo được dùng qua nhiều bước.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

final class ReportWithIds {
    final long count;
    final List<String> ids;

    ReportWithIds(long count, List<String> ids) {
        this.count = count;
        this.ids = List.copyOf(ids);
    }
}

ReportWithIds report = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            Sale::id,
            Collectors.toList()
        ),
        ReportWithIds::new
    )
);
```

`Collectors.toList()` không cam kết danh sách trả về có bất biến. `ReportWithIds` **sao chép** danh sách vào `List.copyOf`, giúp caller không thể làm thay đổi cấu trúc danh sách đã lưu trong báo cáo.

### `List.copyOf` không sao chép sâu

Nếu danh sách chứa `Sale` mà bản thân `Sale` mutable, `List.copyOf` chỉ bảo vệ **cấu trúc collection**, không ngăn sửa dữ liệu của từng `Sale`. Trong ví dụ, `ids` là `String` bất biến và `Sale` được định nghĩa bất biến, nên việc chỉ trích các ID là phù hợp.

### Giữ đúng ý nghĩa tên báo cáo

Một giá trị tổng hợp tên `SalesSummary` nên biểu thị rõ số dòng hàng, doanh thu, chính sách lọc và đơn vị. Đừng đặt `count` là “số khách” nếu dữ liệu đầu vào là giao dịch; đừng dùng `revenueVnd` cho tổng số ký tự nếu muốn API dễ bảo trì.

## 21. Hành vi khi chạy song song

`teeing` có thể dùng với Stream song song:

```java
import java.util.List;
import java.util.stream.Collectors;

SalesSummary parallel = sales.parallelStream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        SalesSummary::new
    )
);

System.out.println(parallel);
// SalesSummary(count=4, revenueVnd=380000)
```

Về mặt khái niệm, các đoạn dữ liệu có thể được tích lũy trong các bộ trạng thái cục bộ, sau đó được **combiner** của downstream ghép lại. `teeing` điều phối **hai combiner** tương ứng. Khi hai downstream tuân thủ hợp đồng collector và dữ liệu không bị thay đổi ngoài ý muốn, kết quả tổng hợp cần đúng theo ngữ nghĩa đã công bố.

### Các collector phải đáp ứng quy tắc kết hợp

Một collector hợp lệ cần xử lý quá trình tách và ghép trạng thái mà vẫn cho kết quả tương đương theo hợp đồng, đặc biệt khi parallel. Ví dụ một collector đếm/cộng theo `long` có thể ghép hai phần bằng phép cộng.

Ngược lại, phép toán có thứ tự không kết hợp như **trừ lần lượt**, hoặc một combiner tự ý đảo thứ tự thông tin, có thể làm kết quả phụ thuộc vào cách phân vùng.

Với `double`, số học dấu phẩy động không kết hợp bit-for-bit theo số thực, nên việc thay thứ tự cộng có thể thay đổi bit kết quả. Không áp dụng tính kết hợp đại số thực một cách vô điều kiện cho tính toán máy.

### Đặc tính của collector kết quả

Theo hợp đồng `Collectors.teeing`:

- Collector kết quả có đặc tính `CONCURRENT` **nếu cả hai downstream đều `CONCURRENT`**.
- Có `UNORDERED` **nếu cả hai downstream đều `UNORDERED`**.
- Không có `IDENTITY_FINISH`: cần hoàn tất hai downstream rồi gọi `merger` để tạo kết quả cuối.

Đừng tự gắn `CONCURRENT` cho collector có bộ tích lũy mutable không thread-safe. Java Stream có thể sử dụng nhiều accumulator tách biệt trong parallel collection; điều đó khác với việc nhiều thread cùng sửa một accumulator chung.

### Song song không tự nhanh hơn

Hai downstream đều có chi phí. Việc chia/ghép các accumulator trong parallel cũng có chi phí. Với vài chục hoặc vài trăm phần tử, `parallelStream()` có thể chậm hơn. Chỉ tối ưu dựa trên kích thước dữ liệu, loại công việc và số đo thực tế; đồng thời tránh lambda có tác dụng phụ vào trạng thái chung.

## 22. `teeing` khác `reduce` và collector tự viết thế nào?

`reduce` tổng hợp một luồng theo toán tử kết hợp và giá trị đơn vị, chẳng hạn cộng số:

```java
import java.util.List;

int total = List.of(2, 3, 5).stream()
    .reduce(0, Integer::sum);

System.out.println(total); // 10
```

`teeing` cần thiết khi muốn **hai kết quả downstream** và sau đó hợp nhất chúng, có thể với hai dạng dữ liệu khác nhau.

### Có thể dùng một collector tự viết

Ta có thể tự định nghĩa accumulator chứa cả count và sum:

```java
import java.util.stream.Collector;

final class MutableCounter {
    long count;
    long sum;

    void add(Sale sale) {
        count++;
        sum += sale.amountVnd();
    }

    MutableCounter merge(MutableCounter other) {
        count += other.count;
        sum += other.sum;
        return this;
    }

    SalesSummary finish() {
        return new SalesSummary(count, sum);
    }
}

Collector<Sale, MutableCounter, SalesSummary> collector =
    Collector.of(
        MutableCounter::new,
        MutableCounter::add,
        MutableCounter::merge,
        MutableCounter::finish
    );

SalesSummary custom = sales.stream().collect(collector);
```

Collector tự viết giữ count và sum trong **một trạng thái duy nhất** và người thiết kế kiểm soát cách cập nhật. Nhưng nó đòi hỏi thêm lớp mutable, accumulator, combiner và finisher.

### Khi nào chọn cách nào?

| Nhu cầu | Lựa chọn thường rõ ràng hơn |
| --- | --- |
| Cộng một chuỗi số | `sum`, `summingLong` hoặc `reduce` |
| Count, sum, min, max, average của cùng một số | `summarizingLong` hoặc `summaryStatistics` |
| Hai phép tổng hợp **khác bản chất**, đã có collectors sẵn | `Collectors.teeing` |
| Chia nhóm rồi tính hai chỉ số mỗi nhóm | `groupingBy(..., teeing(...))` |
| Cần một bộ tích lũy đặc thù, giảm cấp phát hoặc nhiều chỉ số rất gắn với nhau | `Collector.of` sau khi có lý do rõ |
| Nguồn là collection nhỏ, cần hai báo cáo độc lập rất dễ hiểu | Hai `collect` riêng cũng có thể chấp nhận được |
| Nguồn là Stream chỉ có một lượt | `teeing` hoặc một collector duy nhất có khả năng tính đủ kết quả |

**Không phải mọi bài toán hai chỉ số đều phải dùng `teeing`**. Chọn công cụ giúp hợp đồng dễ đọc, tính đúng được kiểm soát và chi phí phù hợp.

## 23. Thời điểm thực thi và quản lý tác dụng phụ

`Collectors.teeing(...)` **tạo một đối tượng collector**, không tự duyệt dữ liệu. Phần tử được xử lý khi một terminal operation như `stream.collect(...)` thực thi.

```java
import java.util.stream.Collectors;
import java.util.stream.Stream;

var collector = Collectors.teeing(
    Collectors.counting(),
    Collectors.summingInt(Integer::intValue),
    (count, sum) -> count + ":" + sum
);

// Chỉ tạo cấu hình thu thập: chưa có phần tử nào được xử lý.
String result = Stream.of(1, 2, 3).collect(collector);
System.out.println(result); // 3:6
```

Ngược lại, nếu upstream có `map` gọi mạng hoặc thay đổi danh sách bên ngoài, `teeing` không khiến các thao tác ấy an toàn. Phân biệt:

- **Mô tả phép tính**: xây pipeline và collector.
- **Thực thi**: terminal operation kích hoạt duyệt nguồn, các callback của downstream và merger.
- **Hiệu ứng**: bất kỳ hành vi nào ghi log, thay trạng thái hoặc giao tiếp bên ngoài trong quá trình thực thi.

Để suy luận tốt theo phong cách hàm, ưu tiên callback không sửa trạng thái chia sẻ, sử dụng giá trị đầu vào bất biến và đặt I/O có hợp đồng riêng ở ranh giới.

### Bẫy khi dùng merger cho I/O

`merger` là hàm xây **kết quả thu thập**. Nó không phải một cơ chế transaction hay một bộ xử lý retry. Việc gọi dịch vụ trong merger có thể khiến lỗi hạ tầng ảnh hưởng toàn bộ terminal operation và khó kiểm thử phần thống kê.

Tốt hơn: tính `SalesSummary` trước, rồi gửi báo cáo qua một service ở bước điều phối sau đó. Như vậy phần tính toán có thể kiểm thử không cần I/O.

## 24. Phiên bản Java và lựa chọn thay thế

`Collectors.teeing` được giới thiệu trong **Java 12**.

Một số API xuất hiện ở phiên bản khác:

| API | Phiên bản hỗ trợ |
| --- | --- |
| Stream API, `Collectors.counting`/`summingLong`/`groupingBy` | Java 8 |
| `Collectors.mapping` và `collectingAndThen` | Java 8 |
| `Collectors.filtering` | Java 9 |
| `List.of` | Java 9 |
| `Set.copyOf`, `List.copyOf` | Java 10 |
| `String.isBlank` | Java 11 |
| `Collectors.teeing` | Java 12 |
| `record` là tính năng chính thức | Java 16 |

Nếu dự án bắt buộc Java 8 hoặc 11, không thể gọi `Collectors.teeing` trực tiếp bằng API chuẩn của phiên bản đó. Có các phương án:

1. Với một `List` có thể duyệt lại, dùng hai terminal operations độc lập và hợp nhất kết quả.
2. Dùng `summarizingInt`/`summarizingLong` nếu nó đáp ứng nhu cầu.
3. Tự viết `Collector.of` với bộ tích lũy giữ hai chỉ số.
4. Dùng một thư viện tương thích đã cung cấp combinator tương tự, nếu dự án cho phép thêm phụ thuộc.

### Ví dụ Java 8: hai chỉ số trong một custom collector

`Collector.of` có từ Java 8; ví dụ `MutableCounter` ở phần trước có thể dùng sau khi thay những API Java 9+ khác nếu cần. Tạo collector phù hợp không yêu cầu sửa nguồn hoặc phụ thuộc một thư viện ngoài.

Tuy nhiên, chỉ backport khi thực sự có yêu cầu. Không nên dựng một framework tổng hợp generic phức tạp chỉ để mô phỏng `teeing` cho hai phép đếm/cộng đơn giản.

## 25. Kiểm thử đúng giá trị và đúng ranh giới

Một bộ thu thập cần được kiểm thử theo **ý nghĩa kết quả**, không chỉ “hàm chạy không lỗi”.

### Những trường hợp nên kiểm thử

- Danh sách có một phần tử: mỗi downstream nhận đúng phần tử đó.
- Danh sách nhiều phần tử: count và sum đúng, chính sách lọc đúng.
- Danh sách rỗng: `count=0`, `sum=0`, `maxBy` trả `Optional.empty()`.
- Giá trị `null`: chính sách bỏ qua hay từ chối rõ.
- Số âm/giá trị đặc biệt: tùy hợp đồng; ví dụ `Sale` cấm số âm.
- Tràn `int`/`long`: chọn kiểu số phù hợp, không kết luận `summingLong` luôn an toàn.
- Thu thập theo nhóm: báo cáo cho mỗi category đúng.
- `partitioningBy`: hai nhánh Boolean đúng, kể cả nhánh rỗng.
- Parallel: cho kết quả tương đương khi collector/kiểu số cho phép.
- Dữ liệu đầu ra: không để lọt list mutable nếu báo cáo cần bất biến.

### Ví dụ JUnit 5

Giả sử đã có `Sale`, `SalesSummary` và adapter dữ liệu trong bài:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class TeeingTest {
    private static SalesSummary collect(List<Sale> sales) {
        return sales.stream().collect(Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Sale::amountVnd),
            SalesSummary::new
        ));
    }

    @Test
    void countsAndSumsInOneCollection() {
        List<Sale> input = List.of(
            new Sale("A", "Books", 100, true),
            new Sale("B", "Books", 200, false)
        );

        SalesSummary report = collect(input);
        assertEquals(2, report.count());
        assertEquals(300, report.revenueVnd());
    }

    @Test
    void emptySourceHasNeutralCountAndSum() {
        SalesSummary report = collect(List.of());
        assertEquals(0, report.count());
        assertEquals(0, report.revenueVnd());
    }

    @Test
    void parallelHasSameExactIntegerResult() {
        List<Sale> input = List.of(
            new Sale("A", "Books", 100, true),
            new Sale("B", "Books", 200, false)
        );

        SalesSummary result = input.parallelStream().collect(
            Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(Sale::amountVnd),
                SalesSummary::new
            )
        );

        assertEquals(2, result.count());
        assertEquals(300, result.revenueVnd());
    }
}
```

Đây là **mẫu kiểm thử minh họa** dùng JUnit 5 (phụ thuộc kiểm thử ngoài Java SE). Không thay thế vòng Content QA chuyên môn, kiểm thử tích hợp hay đo hiệu năng của toàn hệ thống.

### Không kiểm thử bằng tác dụng phụ trong accumulator

Không nên dựa vào việc đếm số lần in log từ `peek` hoặc callback có side effect để chứng minh “mỗi phần tử được chạm đúng một lần” trong mọi tối ưu hóa Stream và môi trường chạy. Hãy kiểm thử **giá trị kết quả và hợp đồng dữ liệu**; khi cần đo số lần duyệt nguồn, sử dụng benchmark/instrumentation có mục đích rõ và hiểu pipeline có thể tối ưu.

## 26. Những ngộ nhận và lỗi thường gặp

| Nhận định sai | Điều cần nhớ | Cách làm tốt hơn |
| --- | --- | --- |
| “`teeing` chạy hai Stream độc lập” | Hai downstream dùng chung nguồn trong một collect | Xác định đúng một terminal operation |
| “`teeing` chỉ xử lý mỗi phần tử một phép toán” | Mỗi phần tử được đưa tới cả hai downstream | Tính cả chi phí hai accumulator |
| “`teeing` tự tối ưu hơn `summarizingLong`” | Summarizing có thể làm cùng thống kê với một accumulator | Chọn collector chuyên biệt nếu đủ dùng |
| “Hai downstream phải trả cùng kiểu” | `R1` và `R2` có thể khác | Dùng merger tạo kiểu `R` có ý nghĩa |
| “`maxBy` luôn có kết quả” | Stream rỗng cho `Optional.empty()` | Giữ Optional hoặc có fallback rõ |
| “`teeing` tự bỏ `null`” | Mapper downstream có thể NPE | Validate/filter theo hợp đồng |
| “`filter` trước và `filtering` trong downstream như nhau” | Lọc trước áp dụng cho cả hai; lọc downstream chỉ cho nhánh đó | Đặt chính sách đúng vị trí |
| “`groupingBy` tự sinh báo cáo cho mọi category” | Chỉ có nhóm đã xuất hiện | Thêm nhóm rỗng nếu cần |
| “`partitioningBy` chỉ có khóa từng xuất hiện” | Có cả hai khóa Boolean | Xử lý báo cáo nhánh rỗng |
| “`teeing` luôn bảo toàn thứ tự hiển thị” | Tùy source/collector và tính `UNORDERED` | Chọn collector/tập có thứ tự rõ |
| “Merger chạy sau từng phần tử” | Merger kết hợp hai kết quả hoàn tất | Đừng nhét cập nhật từng phần tử vào merger |
| “Parallel thu thập vào một list chung an toàn” | Accumulator tự viết có thể không thread-safe | Tuân thủ supplier/accumulator/combiner |
| “`summingLong` không bao giờ tràn” | `long` vẫn hữu hạn | Chọn `BigInteger`/`BigDecimal` khi cần |
| “Kết quả của `toList` luôn bất biến” | `Collectors.toList()` không bảo đảm tính bất biến | Tạo snapshot theo hợp đồng |
| “Dùng `teeing` cho Java 8” | API chuẩn xuất hiện ở Java 12 | Dùng summarizing hoặc collector khác |
| “Một lượt duyệt nguồn bảo đảm đọc I/O nguyên tử” | Không phải transaction hay snapshot nguồn | Quy định ranh giới I/O và lỗi |
| “Collector thay thế chính sách nghiệp vụ” | Type/collector không tự giải quyết ý nghĩa số liệu | Định nghĩa dữ liệu, đơn vị và lọc |

## 27. Quy trình quyết định có nên dùng `teeing`

Khi gặp yêu cầu “tính hai kết quả cùng lúc”, hãy tự hỏi:

1. **Hai kết quả có dựa trên cùng một nguồn phần tử không?** Nếu không, `teeing` có thể không đúng mô hình.
2. **Nguồn có tái duyệt được không?** Với `Stream` chỉ dùng một lượt, việc thu thập chung có giá trị rõ.
3. **Đã có collector chuyên biệt chưa?** `summarizingLong` có thể đủ cho count/sum/min/max/average cùng một thuộc tính.
4. **Hai nhánh có chính sách lọc giống nhau không?** Dùng `filter` phía trước nếu giống, `filtering` trong downstream nếu khác.
5. **Downstream có giữ nhiều dữ liệu không?** Hai `toList()` có thể tốn gần gấp đôi bộ nhớ phần giữ lại.
6. **Kết quả có thể vắng mặt không?** Xem `maxBy`/`minBy` và `Optional` cho tập rỗng.
7. **Kiểu merger có ý nghĩa miền không?** Ưu tiên class/record báo cáo có tên thay vì mảng `Object[]`.
8. **Có tác dụng phụ trong callbacks không?** Nếu có, tách hoặc quy định rõ vòng đời/điều phối.
9. **Parallel có được phép không?** Collector, combiner và số học phải tuân hợp đồng kết hợp.
10. **Phiên bản Java là bao nhiêu?** `teeing` yêu cầu Java 12+.
11. **Có cần độ chính xác lớn không?** `long`/`double` không luôn đúng cho mọi miền tiền/số.
12. **Có lý do để tối ưu không?** Đo trước khi viết custom collector quá phức tạp.

## 28. Bài tập thực hành

### Bài 1 — Giải thích một lượt thu thập

Vì sao đoạn sau có thể tính hai giá trị từ cùng một `Stream`?

```java
String result = java.util.stream.Stream.of(2, 3, 5).collect(
    java.util.stream.Collectors.teeing(
        java.util.stream.Collectors.counting(),
        java.util.stream.Collectors.summingInt(Integer::intValue),
        (count, sum) -> count + ":" + sum
    )
);
```

**Đáp án:** `teeing` tạo một collector hợp thành. Trong một terminal operation `collect`, phần tử được cung cấp cho hai downstream; kết quả cuối của mỗi downstream được chuyển tới merger. Kết quả là `"3:10"`, không cần tái sử dụng Stream đã tiêu thụ.

### Bài 2 — Dự đoán kiểu

Với `Collectors.teeing(counting(), joining(", "), (count,text) -> ...)` dùng trên `Stream<String>`, `R1`, `R2` và kiểu đầu ra có thể là gì?

**Đáp án:** `R1` là `Long`, `R2` là `String`, còn `R` do merger quyết định: có thể `String` hoặc một kiểu báo cáo riêng. Hai downstream không cần cùng loại kết quả.

### Bài 3 — Stream rỗng và max

Tại sao viết `max.get()` trong merger có thể lỗi?

**Đáp án:** `maxBy` trả `Optional.empty()` nếu nguồn rỗng. Gọi `get()` vô điều kiện gây `NoSuchElementException`. Giữ Optional trong báo cáo hoặc có fallback theo nghiệp vụ.

### Bài 4 — Hai chính sách lọc

Một hệ thống cần **đếm mọi giao dịch**, nhưng chỉ **cộng tiền giao dịch đã thanh toán**. Đặt `filter(Sale::paid)` ở trước `teeing` có đúng không?

**Đáp án:** Không, vì lúc đó count chỉ đếm giao dịch đã thanh toán. Dùng `teeing(counting(), filtering(Sale::paid, summingLong(Sale::amountVnd)), ...)` để mỗi downstream thực hiện chính sách mong muốn.

### Bài 5 — Báo cáo theo nhóm

Hãy mô tả cách lấy `Map<String, SalesSummary>` trong đó mỗi khóa là danh mục, value chứa count và sum.

**Đáp án:** Dùng `groupingBy(Sale::category, teeing(counting(), summingLong(Sale::amountVnd), SalesSummary::new))`. Các nhóm phát sinh từ dữ liệu; danh mục vắng mặt không tự có value.

### Bài 6 — Nhánh Boolean

Với `partitioningBy(Sale::paid, teeing(...))`, nếu không có giao dịch nào chưa thanh toán, `Map` có giá trị cho khóa `false` không?

**Đáp án:** Có. `partitioningBy` cung cấp cả hai khóa Boolean; downstream của nhánh rỗng với counting/summingLong cho count/sum bằng 0.

### Bài 7 — Chọn API đơn giản

Nếu cần count, sum, min và max của cùng thuộc tính `long`, có bắt buộc dùng hai hoặc ba tầng `teeing` không?

**Đáp án:** Không. `Collectors.summarizingLong` có thể cung cấp tất cả chỉ số trong một bộ tích lũy. Nếu cần một báo cáo bất biến, dùng `collectingAndThen` để chuyển kết quả.

### Bài 8 — Tràn số

Nếu có hai phần tử `1_500_000_000`, `summingInt` trả tổng có đúng 3 tỷ không?

**Đáp án:** Không. `int` không chứa 3 tỷ, nên tổng có thể tràn. Dùng `summingLong(Integer::longValue)` nếu miền `long` đủ; với dữ liệu lớn hơn nữa, dùng số học chính xác tùy nghiệp vụ.

### Bài 9 — Merger có nên ghi database?

Một nhóm muốn gửi email ngay trong `(count,sum) -> {...}` của `teeing`. Tại sao thiết kế này khó kiểm soát?

**Đáp án:** Nó trộn thu thập dữ liệu với I/O, làm kiểm thử và xử lý exception/retry khó hơn. Tốt hơn trả một `SalesSummary` rồi gửi email ở bước điều phối có hợp đồng riêng.

### Bài 10 — Java 11

Dự án chạy Java 11, yêu cầu hai chỉ số trên một Stream. Có thể gọi `Collectors.teeing` của Java SE không?

**Đáp án:** Không, API có từ Java 12. Có thể dùng `summarizingLong` nếu phù hợp, tự viết `Collector.of` hoặc dùng hai lượt trên một collection có thể duyệt lại; không nên dùng lại cùng đối tượng Stream.

### Bài 11 — Thứ tự kết quả

`teeing(counting(), mapping(Sale::category, toSet()), ...)` có bảo đảm set danh mục được lặp theo thứ tự gặp phần tử không?

**Đáp án:** Không. `toSet` không cam kết thứ tự lặp. Nếu báo cáo cần thứ tự, hãy chọn collector và cấu trúc dữ liệu có hợp đồng thứ tự rõ ràng, rồi kiểm thử theo yêu cầu.

### Bài 12 — Song song và combiner

Một custom collector dùng chung một `ArrayList` mutable toàn cục làm accumulator ở mọi thread rồi đưa vào `teeing`. Việc chuyển sang `parallelStream` có an toàn không?

**Đáp án:** Không mặc định. Collector phải tạo/quản lý trạng thái đúng quy tắc đồng thời và combiner; sửa một danh sách dùng chung không bảo vệ có thể gây race. `teeing` không tự sửa collector con bị thiết kế sai.

## 29. Tổng kết

**`Collectors.teeing` (Java 12+) là một collector hợp thành**: mỗi phần tử nguồn được cung cấp cho hai downstream collectors, hai kết quả hoàn tất có thể khác kiểu được đưa vào một `BiFunction` để tạo báo cáo cuối. Nó giúp **tính hai kết quả trong một terminal operation** và đặc biệt hữu ích khi đầu vào là Stream chỉ có thể tiêu thụ một lần.

Tuy nhiên, `teeing` không có nghĩa chỉ còn một phép tính: cả hai downstream vẫn làm công việc riêng, có thể giữ bộ nhớ riêng, ném lỗi hoặc sử dụng phép tích lũy không phù hợp với chạy song song. Với những thống kê trên cùng một thuộc tính số, `summarizingLong`/`summaryStatistics` có thể đơn giản hơn. Với kết quả có thể thiếu, hãy giữ `Optional` hoặc định nghĩa fallback; với dữ liệu sai, hãy đặt chính sách `null`/validation trước khi thu thập; với số tiền, chú ý tràn `long` và độ chính xác.

Khi thiết kế bằng hàm, cách dùng tốt nhất là chọn **hai phép tổng hợp có hợp đồng rõ**, hợp nhất chúng thành **giá trị kết quả có ý nghĩa nghiệp vụ**, giữ callback không tạo tác dụng phụ ngoài ý muốn và để I/O tại ranh giới hệ thống. **Một lượt duyệt nguồn là lợi ích thực tế; tính đúng, ý nghĩa dữ liệu và khả năng bảo trì mới là tiêu chí quyết định có nên dùng `teeing` hay không.**
