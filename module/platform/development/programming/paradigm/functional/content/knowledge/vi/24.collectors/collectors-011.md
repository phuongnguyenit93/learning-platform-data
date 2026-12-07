# Xây dựng Collector tùy chỉnh và chứng minh phép gộp đúng

Khi xử lý dữ liệu bằng **Java Stream API**, một phép tính đơn giản như đếm, lấy tổng hoặc gom nhóm thường có sẵn trong `Collectors`. Nhưng có những yêu cầu đặc thù: tính **tổng, số lượng, nhỏ nhất và lớn nhất trong cùng một lượt**, thống kê tần suất theo quy tắc riêng, hoặc tạo một bản báo cáo bất biến mà không giữ tất cả bản ghi đầu vào. Khi đó, ta có thể xây **Collector tùy chỉnh**.

Viết một collector chạy đúng trên `stream()` tuần tự chưa đủ. Java có thể chia nguồn thành nhiều phần, tạo nhiều bộ tích lũy, xử lý chúng riêng và gọi **combiner** để hợp nhất theo những cách khác nhau. Nếu combiner không tuân các luật đại số, một collector tưởng như hoạt động bình thường có thể mất dữ liệu, đếm sai hoặc trả kết quả khác khi dùng `parallelStream()`.

Bài thuộc chương **Collector** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ kết nối API Java với tư duy lập trình hàm: **hàm bậc cao, dữ liệu bất biến ở biên, phép gộp kết hợp, phần tử đơn vị, suy luận về tác dụng phụ và đánh đổi của song song hóa**. Mục tiêu không chỉ là viết ra `Collector.of(...)` mà còn biết **vì sao phép gộp đúng**.

> **Môi trường:** Ví dụ dùng Java 17 trở lên. `Collector` và `Collector.of` có từ Java 8; `record` dùng trong ví dụ có từ Java 16. Các ví dụ nhỏ có thể dùng lại tên kiểu và được hiểu là chạy độc lập khi cần.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `Collector<T,A,R>` với `Stream.collect(...)`, hiểu vai trò của kiểu phần tử `T`, trạng thái tích lũy `A` và kết quả cuối `R`.
2. Xây collector từ **supplier, accumulator, combiner, finisher** và khai báo **characteristics** đúng.
3. Viết một collector thống kê có trạng thái mutable **chỉ sống bên trong phép thu thập**, rồi trả về kết quả bất biến.
4. Chứng minh các điều kiện **identity**, **associativity**, **compatibility** với accumulator và tính ổn định của finisher bằng một mô hình tóm tắt toán học.
5. Phát hiện các combiner sai: bỏ mất nhánh phải, cộng thêm phần tử ảo, gộp trung bình không có trọng số, dựa vào thứ tự không được bảo đảm.
6. Phân biệt `UNORDERED`, `CONCURRENT` và `IDENTITY_FINISH`, đặc biệt không đánh đồng *parallel* với *thread-safe*.
7. Viết kiểm thử chia nguồn thành hai/ba đoạn, so kết quả tuần tự–song song và hiểu giới hạn của property-based testing.
8. Chọn giữa collector tùy chỉnh, `Collectors.groupingBy`, `reducing`, `teeing` hoặc vòng lặp dựa trên nhu cầu thực tế.

## 2. Collector giải quyết việc gì?

Một Stream thường có ba giai đoạn:

~~~text
Nguồn (source) -> Trung gian (filter/map/flatMap) -> Kết thúc (collect)
~~~

`collect` là **terminal operation** đưa các phần tử đã đi qua pipeline vào một kết quả:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Product(String category, String sku, long price) {}

List<Product> products = List.of(
    new Product("book", "B-1", 20_000),
    new Product("pen", "P-1", 5_000),
    new Product("book", "B-2", 30_000)
);

Map<String, Long> counts = products.stream()
    .collect(Collectors.groupingBy(
        Product::category,
        Collectors.counting()
    ));

System.out.println(counts); // {book=2, pen=1}, thứ tự key không bảo đảm.
~~~

`Collectors.groupingBy` và `Collectors.counting` đã mô tả cách tạo bucket, tích lũy và trả kết quả. Nếu yêu cầu chỉ là đếm theo nhóm, **không cần tự phát minh collector mới**. Nhưng khi cần kết hợp nhiều thống kê trong một lượt hoặc tối ưu một cấu trúc chuyên biệt, việc hiểu cách collector được xây sẽ hữu ích.

### Collector không phải là một danh sách

`Collector` là **một mô tả của quá trình thu thập**, không phải container chứa sẵn dữ liệu:

~~~java
Collector<String, ?, List<String>> specification =
    Collectors.toList();

List<String> result = List.of("An", "Bình")
    .stream()
    .collect(specification);
~~~

`specification` có thể được dùng làm mô tả cho **những lần collect khác nhau**, nếu collector được thiết kế đúng. Mỗi lần thực thi phải có bộ tích lũy mới do `supplier` tạo ra; không được giữ một container mutable toàn cục và coi nó là kết quả chung của mọi lần thu thập.

## 3. Chữ ký Collector<T, A, R>

Trong Java:

~~~java
import java.util.stream.Collector;

// Đọc ở mức kiểu:
Collector<T, A, R>
~~~

Ba tham số kiểu có ý nghĩa:

| Tham số | Vai trò | Ví dụ thống kê |
|---|---|---|
| `T` | Kiểu phần tử từ Stream | `Long` |
| `A` | Kiểu container tích lũy nội bộ | `StatsBox`, có thể mutable |
| `R` | Kiểu kết quả công khai cuối cùng | `Stats` record bất biến |

Không nhất thiết `A=R`. Trong nhiều thiết kế tốt, `A` là **builder mutable** tối ưu cho cập nhật, còn `R` là **snapshot bất biến** thuận tiện cho suy luận.

### Bốn chức năng và nhóm đặc tính

Một collector có:

1. **Supplier:** `() -> A` — tạo một container tích lũy ban đầu.
2. **Accumulator:** `(A,T) -> void` — cập nhật container bằng một phần tử.
3. **Combiner:** `(A,A) -> A` — gộp hai container chứa các phần dữ liệu đã xử lý.
4. **Finisher:** `A -> R` — chuyển trạng thái tích lũy thành kết quả cuối.
5. **Characteristics:** cung cấp một số thông tin ngữ nghĩa để Stream runtime có thể chọn cách thực thi.

~~~mermaid
flowchart TD
    S["Stream<T>"] --> P{"Chia thành các phần để xử lý"}
    P --> A1["supplier() -> A₁"]
    P --> A2["supplier() -> A₂"]
    A1 --> C1["accumulator(A₁, T) nhiều lần"]
    A2 --> C2["accumulator(A₂, T) nhiều lần"]
    C1 --> M["combiner(A₁, A₂) -> A"]
    C2 --> M
    M --> F["finisher(A) -> R"]
    F --> R["Kết quả R"]
~~~

Sơ đồ mô tả **một cách thực thi có thể xảy ra**, không phải lời hứa runtime luôn tạo đúng hai accumulator. Với stream tuần tự, combiner thường không cần gọi. Với stream song song, số lần tạo container và cấu trúc cây gộp có thể thay đổi.

## 4. Collector.of: cách lắp ráp collector

Các overload `Collector.of` cho phép truyền bốn chức năng dưới dạng method reference/lambda:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

static Collector<String, ?, List<String>> copyToList() {
    return Collector.of(
        ArrayList::new,      // Supplier<List<String>>
        List::add,           // BiConsumer<List<String>, String>
        (left, right) -> {   // BinaryOperator<List<String>>
            left.addAll(right);
            return left;
        }
    );
}

List<String> result = List.of("A", "B", "C")
    .parallelStream()
    .collect(copyToList());
~~~

Ví dụ trên chỉ để thấy cấu trúc; trong ứng dụng thực tế, `Collectors.toList()`, `Collectors.toCollection(ArrayList::new)` hoặc `Stream.toList()` thường dễ hiểu hơn.

Overload chỉ có supplier, accumulator và combiner **dùng kết quả tích lũy làm kết quả cuối**: `A=R` và mang đặc tính `IDENTITY_FINISH`. Khi `A` khác `R`, ta cung cấp finisher:

~~~java
import java.util.List;

static Collector<String, ?, List<String>> unmodifiableCopy() {
    return Collector.of(
        ArrayList::new,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        List::copyOf
    );
}
~~~

`List.copyOf` ở finisher tạo danh sách không sửa được. Vì `A` là `ArrayList` còn kết quả muốn công bố là `List` được bảo vệ, **không được tuyên bố `IDENTITY_FINISH`**.

## 5. Mô hình luật: đừng bắt đầu từ mã Java

Giả sử \(X\) và \(Y\) là hai chuỗi phần tử hữu hạn. Gọi:

- \(e = \operatorname{supplier}()\): container rỗng.
- \(\operatorname{fold}(X)\): một container mới, nhận lần lượt các phần tử của \(X\) qua accumulator.
- \(a\otimes b\): kết quả **quan sát về mặt ý nghĩa** của combiner trên hai phần kết quả.
- \(\alpha(a)\): nội dung/ngữ nghĩa tóm tắt mà container \(a\) biểu diễn.

Ta muốn **chia nguồn rồi gộp** giống như **xử lý nguyên nguồn**, theo quan hệ tương đương được xác định:

\[
\alpha(\operatorname{fold}(X\mathbin{+\!\!+}Y))
=
\alpha(\operatorname{combine}(\operatorname{fold}(X),\operatorname{fold}(Y))).
\]

Ở đây \(+\!\!+\) là phép **nối chuỗi**, không phải dấu cộng số; các container được tạo **độc lập** khi kiểm luật. Mục tiêu tổng quát là cho mọi cách phân hoạch hợp lệ của một nguồn, kết quả cuối cùng có cùng ngữ nghĩa.

Để thực hiện ổn định, cần:

1. **Identity:** container rỗng là phần tử đơn vị khi gộp.
2. **Associativity:** nhóm cây gộp theo cách khác nhau không làm thay đổi ngữ nghĩa.
3. **Compatibility:** accumulator một phần tử và combiner những phần đã tích lũy phải mô tả cùng phép tính.
4. **Finisher:** diễn giải trạng thái cuối thành kết quả đúng và không dựa vào một thứ tự lịch chạy chưa được bảo đảm.

Các luật được hiểu theo **tương đương kết quả**, không phải so tham chiếu Java `a == b`. Một combiner có thể **mutate container bên trái** rồi trả về chính nó; điều đó vẫn hợp lệ nếu nghĩa của kết quả được bảo toàn.

## 6. Ví dụ sai: vì sao tuần tự chạy đúng nhưng song song hỏng?

Xét collector đếm phần tử:

~~~java
import java.util.stream.Collector;

static Collector<String, long[], Long> wrongCount() {
    return Collector.of(
        () -> new long[1],
        (box, item) -> box[0]++,
        (left, right) -> left, // SAI: bỏ hoàn toàn nhánh phải.
        box -> box[0]
    );
}
~~~

Trên một stream tuần tự, container ban đầu nhận tất cả phần tử, nên có thể thấy kết quả đúng:

~~~java
long sequential = java.util.stream.Stream.of("A", "B", "C")
    .collect(wrongCount()); // Có thể là 3.
~~~

Nhưng nếu nguồn được chia:

~~~text
Nhánh trái xử lý ["A", "B"] -> count = 2
Nhánh phải xử lý ["C"]     -> count = 1
Combiner trả nhánh trái     -> count = 2  (sai: phải là 3)
~~~

Không được dựa vào một lần chạy `parallelStream()` có kết quả ngẫu nhiên đúng/sai: cách chia phụ thuộc runtime và kích thước nguồn. Sai lầm **có thể được chứng minh trực tiếp** từ việc combiner làm mất nhánh phải.

### Combiner đúng cho ví dụ đếm

~~~java
static Collector<String, long[], Long> correctCount() {
    return Collector.of(
        () -> new long[1],
        (box, item) -> box[0]++,
        (left, right) -> {
            left[0] += right[0];
            return left;
        },
        box -> box[0]
    );
}
~~~

Phép gộp dựa trên **cộng số lượng**. Khi tổng số phần tử không vượt miền đếm được và không có tràn phá hợp đồng, cộng có **phần tử đơn vị 0** và **tính kết hợp**. Tuy nhiên, vì chỉ đếm, `Stream.count()` là lựa chọn đơn giản hơn nhiều.

## 7. Một ví dụ đầy đủ: thống kê trong một lượt

Ta muốn thu thập một dãy số nguyên `long` thành:

- Số lượng phần tử.
- Tổng **chính xác** dùng `BigInteger` để không tràn khi cộng nhiều số `long` có dấu.
- Giá trị nhỏ nhất và lớn nhất.
- Kết quả cuối cùng là một `record`, không làm lộ container mutable.

Với một stream rỗng, `count = 0`, `sum = 0`; min/max không tồn tại nên dùng `OptionalLong.empty()`.

### Mã hoàn chỉnh

~~~java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.OptionalLong;
import java.util.stream.Collector;

public class StatisticsCollectors {
    public record Stats(
        long count,
        BigInteger sum,
        OptionalLong min,
        OptionalLong max
    ) {}

    private static final class StatsBox {
        private long count = 0L;
        private BigInteger sum = BigInteger.ZERO;
        private Long min = null;
        private Long max = null;

        private void add(Long boxed) {
            long value = Objects.requireNonNull(boxed, "value");
            count = Math.addExact(count, 1L);
            sum = sum.add(BigInteger.valueOf(value));
            min = min == null ? value : Math.min(min, value);
            max = max == null ? value : Math.max(max, value);
        }

        private StatsBox merge(StatsBox right) {
            count = Math.addExact(count, right.count);
            sum = sum.add(right.sum);

            if (right.min != null) {
                min = min == null
                    ? right.min
                    : Math.min(min, right.min);
            }
            if (right.max != null) {
                max = max == null
                    ? right.max
                    : Math.max(max, right.max);
            }
            return this;
        }

        private Stats finish() {
            return new Stats(
                count,
                sum,
                min == null
                    ? OptionalLong.empty()
                    : OptionalLong.of(min),
                max == null
                    ? OptionalLong.empty()
                    : OptionalLong.of(max)
            );
        }
    }

    public static Collector<Long, ?, Stats> statsCollector() {
        return Collector.of(
            StatsBox::new,
            StatsBox::add,
            StatsBox::merge,
            StatsBox::finish,
            Collector.Characteristics.UNORDERED
        );
    }

    public static void main(String[] args) {
        List<Long> values = List.of(7L, -2L, 9L, 7L);

        Stats serial = values.stream().collect(statsCollector());
        Stats parallel = values.parallelStream()
            .collect(statsCollector());

        System.out.println(serial.equals(parallel)); // true
        System.out.println(serial.count());           // 4
        System.out.println(serial.sum());             // 21
        System.out.println(serial.min().orElseThrow()); // -2
        System.out.println(serial.max().orElseThrow()); // 9
    }
}
~~~

Chú ý những lựa chọn thiết kế:

1. `StatsBox` **mutable nhưng private**, chỉ dùng trong quá trình tích lũy. Đây là mutation **được bao kín**, không tự nó làm biến toàn bộ pipeline thành một tác vụ có tác dụng phụ bên ngoài.
2. `Stats` là record chứa `long`, `BigInteger` và `OptionalLong` — các giá trị không bị thay đổi qua API này.
3. `StatsBox::new` tạo container **mới mỗi lần runtime cần một phần tích lũy**.
4. `StatsBox::add` nhận từng phần tử và cập nhật bộ tích lũy.
5. `StatsBox::merge` gộp hai container, giữ lại toàn bộ nội dung tổng hợp của cả hai.
6. `StatsBox::finish` công bố snapshot bất biến và không lưu reference tới `StatsBox`.
7. `UNORDERED` hợp lệ ở đây vì count, sum, min và max **không phụ thuộc thứ tự các giá trị**.
8. **Không** khai báo `CONCURRENT` vì `StatsBox` không được bảo vệ để nhiều luồng gọi `add` đồng thời trên **cùng một instance**.
9. **Không** khai báo `IDENTITY_FINISH` vì `A=StatsBox` và `R=Stats` là hai kiểu khác nhau.

`Math.addExact` trên `count` báo lỗi nếu số lượng vượt `Long.MAX_VALUE`. Chứng minh dưới đây xét miền nguồn hữu hạn có số phần tử không vượt giới hạn ấy. Vì số đếm không âm, mọi tổng số đếm trung gian của các phần không chồng lặp cũng không vượt số phần tử toàn nguồn. Tổng giá trị dùng `BigInteger` nên tránh lỗi tràn phụ thuộc cách nhóm.

## 8. Định nghĩa ý nghĩa của container trước khi chứng minh

Với một dãy hữu hạn \(X=[x_1,\ldots,x_n]\), ta định nghĩa:

\[
\sigma(X)=\left(
n,\ \sum_{i=1}^{n}x_i,\
\min(X),\ \max(X)
\right).
\]

Với dãy rỗng:

\[
\sigma([])=(0,0,\bot,\bot),
\]

trong đó \(\bot\) nghĩa là «chưa có giá trị min/max». Trong Java, trạng thái \(\bot\) bên trong `StatsBox` là `null` cục bộ; ở kết quả công khai là `OptionalLong.empty()`.

Định nghĩa phép gộp hai bản thống kê:

\[
(n_1,s_1,m_1,M_1)\ \otimes\
(n_2,s_2,m_2,M_2)
=
(n_1+n_2,\ s_1+s_2,\
\min^*(m_1,m_2),\ \max^*(M_1,M_2)).
\]

Trong đó:

- \(\min^*(\bot,x)=x\), \(\min^*(x,\bot)=x\); nếu cả hai có số thì lấy min.
- \(\max^*\) tương tự nhưng lấy max.
- Nếu cả hai vế là \(\bot\), kết quả tương ứng vẫn là \(\bot\).

Đây là **phép gộp tóm tắt**, không phải nối danh sách gốc. Thứ quan trọng là ý nghĩa của bộ bốn, không phải object Java nào đang cất chúng.

## 9. Chứng minh luật identity

Đặt phần tử đơn vị:

\[
e=(0,0,\bot,\bot).
\]

Với một bản thống kê \(a=(n,s,m,M)\):

\[
e\otimes a
=(0+n,\ 0+s,\ \min^*(\bot,m),\ \max^*(\bot,M))
=a.
\]

Tương tự:

\[
a\otimes e=a.
\]

Trong mã:

~~~java
StatsBox empty = new StatsBox();
StatsBox values = new StatsBox();
values.add(7L);
values.add(-2L);

Stats combined = empty.merge(values).finish();
// combined có count=2, sum=5, min=-2, max=7.
~~~

Trong phép kiểm luật trên, `empty` bị biến đổi để trở thành container gộp, điều đó **không vi phạm** luật identity: nội dung sau gộp giống nội dung của `values`. Không yêu cầu `empty == values` và cũng không yêu cầu các đối tượng gốc có danh tính bằng nhau.

**Kỷ luật kiểm thử:** tạo container mới cho mỗi nhánh thử. Vì `merge` có tác dụng phụ lên đối tượng nhận, việc dùng lại một `StatsBox` đã merge ở phép thử khác có thể làm sai bản thân bài kiểm thử.

## 10. Chứng minh luật associativity

Cần chứng minh:

\[
(a\otimes b)\otimes c
=a\otimes(b\otimes c)
\]

theo **giá trị thống kê** với mọi ba trạng thái hợp lệ.

Xét từng thành phần:

1. **Count:** \((n_a+n_b)+n_c=n_a+(n_b+n_c)\) trên miền đếm không tràn.
2. **Sum:** cộng `BigInteger` chính xác và kết hợp.
3. **Min:** \(\min(\min(a,b),c)=\min(a,\min(b,c))\), kể cả khi một số đoạn rỗng nhờ quy ước \(\bot\).
4. **Max:** tính chất kết hợp tương tự của `max`.

Vậy bộ bốn cũng kết hợp theo từng thành phần. Java runtime có thể chọn cây gộp nào mà vẫn nhận **cùng thống kê cuối cùng**.

~~~text
Cách nhóm 1: (A ⊗ B) ⊗ C

        A        B        C
         \      /
          A ⊗ B
             \        /
              (A ⊗ B) ⊗ C

Cách nhóm 2: A ⊗ (B ⊗ C)

        A        B        C
                  \      /
                   B ⊗ C
             \         /
              A ⊗ (B ⊗ C)
~~~

Sơ đồ chỉ biểu diễn cách nhóm logic; trong implementation mutable, mỗi nhánh phải có **container riêng** trước khi gộp. Nếu ba biến cùng trỏ đến một container, phép thử này không còn là phép gộp ba phần độc lập.

## 11. Chứng minh compatibility với accumulator

Luật identity và associativity cho phép gộp các bản thống kê, nhưng cần thêm một câu hỏi: **accumulator có đang tạo đúng những bản thống kê ấy không?**

Với một phần tử \(x\), ta định nghĩa tóm tắt đơn phần tử:

\[
\sigma([x])=(1,x,x,x).
\]

Phép `StatsBox.add(x)` cập nhật:

- `count` tăng 1.
- `sum` cộng `x`.
- `min` lấy nhỏ nhất giữa giá trị cũ và `x`.
- `max` lấy lớn nhất giữa giá trị cũ và `x`.

Do đó:

\[
\alpha(\operatorname{accumulate}(a,x))
=\alpha(a)\otimes\sigma([x]).
\]

Bắt đầu từ `supplier()` mang ý nghĩa \(e\), lặp lại với \(x_1,x_2,\ldots,x_n\) cho ta:

\[
\alpha(\operatorname{fold}(X))
=\sigma(X).
\]

Từ định nghĩa của \(\otimes\):

\[
\sigma(X\mathbin{+\!\!+}Y)
=\sigma(X)\otimes\sigma(Y).
\]

Vậy:

\[
\operatorname{finish}(\operatorname{fold}(X\mathbin{+\!\!+}Y))
\equiv
\operatorname{finish}(
\operatorname{combine}(
\operatorname{fold}(X),\operatorname{fold}(Y))).
\]

Đó là lý do **chia nguồn để xử lý riêng rồi gộp lại** vẫn đúng theo kết quả cuối. Đây chính là luận cứ cần có khi xây một collector được dùng trong Stream song song.

## 12. Chứng minh không đồng nghĩa so hai object bằng ==

Với collector mutable, hai container được tạo riêng gần như chắc chắn có **danh tính đối tượng khác nhau**. Kết quả của các đường gộp cũng có thể tạo object khác nhau.

~~~java
Stats fromSingle = List.of(1L, 2L, 3L)
    .stream()
    .collect(statsCollector());

Stats fromParallel = List.of(1L, 2L, 3L)
    .parallelStream()
    .collect(statsCollector());

System.out.println(fromSingle == fromParallel);     // false, hai record riêng.
System.out.println(fromSingle.equals(fromParallel)); // true.
~~~

`Stats` là record có các thành phần theo giá trị, nên `equals` diễn đạt sự tương đương nội dung thích hợp trong ví dụ này. Với kết quả là một `Map`, so nội dung bằng `Map.equals`; với kết quả là danh sách, xét **nội dung và thứ tự** nếu thứ tự thuộc hợp đồng. Nếu container chứa array, `equals` mặc định của array không so sâu các phần tử.

Các luật collector cần một **quan hệ tương đương quan sát được** phù hợp với kết quả `R`, không phải «cùng địa chỉ vùng nhớ».

## 13. Phản ví dụ: trung bình của các trung bình

Giả sử mỗi nhánh chứa giá trị trung bình cục bộ:

~~~text
Nhánh A: [1, 3] -> trung bình = 2
Nhánh B: [10]   -> trung bình = 10
~~~

Gộp bằng trung bình của hai giá trị trung bình:

\[
\frac{2+10}{2}=6.
\]

Nhưng trung bình của cả ba giá trị là:

\[
\frac{1+3+10}{3}=\frac{14}{3}\approx4.67.
\]

**Sai lầm:** chỉ giữ `average` mà không giữ **trọng số (count)**, rồi dùng `(a+b)/2` làm combiner. Khi các phần có kích thước khác nhau, phép gộp sai; bản thân phép trung bình hai số cũng không kết hợp.

### Thiết kế đúng: giữ đủ thông tin để gộp

Mỗi container cần giữ:

\[
(sum,\ count).
\]

Combiner:

\[
(s_1,n_1)\otimes(s_2,n_2)
=(s_1+s_2,n_1+n_2).
\]

Finisher mới tính:

\[
average=\frac{sum}{count}\quad (count>0).
\]

Nếu nguồn có giá trị tiền tệ theo đơn vị nhỏ nhất, có thể dùng `BigInteger` cho tổng và `BigDecimal` với quy tắc làm tròn tường minh để chia. **Không nên làm tròn trung bình ở từng phần rồi mới gộp**: thông tin cần thiết đã bị mất.

Đây là nguyên tắc quan trọng khi thiết kế `A`: **trạng thái tích lũy phải chứa đủ thông tin để hợp nhất hai phần bất kỳ**.

## 14. Phản ví dụ: combiner thêm phần tử ảo

~~~java
// SAI về mặt logic:
(left, right) -> {
    left.count += right.count + 1;
    return left;
}
~~~

Nếu cả hai container đều rỗng, phép gộp trả count bằng `1` thay vì `0`:

\[
e\otimes e\neq e.
\]

Nó vi phạm ngay luật identity. Càng chia nhiều phần, kết quả có thể càng bị cộng thừa.

Một lỗi tương tự xảy ra nếu `supplier` trả bộ đếm khởi tạo bằng `1` để «đại diện cho phần đầu tiên», trong khi nguồn có thể rỗng và các phần song song có thể được tạo tùy ý. **Supplier phải biểu diễn trạng thái rỗng**, còn accumulator mới là nơi tính mỗi phần tử thực sự.

## 15. Ví dụ Collector thứ hai: bảng tần suất

Với nguồn `Stream<String>`, cần kết quả `Map<String,BigInteger>` đếm số lần mỗi từ xuất hiện. Bản đồ tần suất là một ví dụ tự nhiên cho tính kết hợp **theo từng khóa**.

~~~java
import java.math.BigInteger;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collector;

public class WordFrequencyCollector {
    static Collector<String, ?, Map<String, BigInteger>> frequency() {
        return Collector.of(
            () -> new HashMap<String, BigInteger>(),
            (counts, word) -> counts.merge(
                Objects.requireNonNull(word, "word"),
                BigInteger.ONE,
                BigInteger::add
            ),
            (left, right) -> {
                right.forEach((word, count) ->
                    left.merge(word, count, BigInteger::add)
                );
                return left;
            },
            counts -> Map.copyOf(counts),
            Collector.Characteristics.UNORDERED
        );
    }

    public static void main(String[] args) {
        List<String> words =
            List.of("java", "fp", "java", "stream", "fp", "java");

        Map<String, BigInteger> counts =
            words.parallelStream().collect(frequency());

        System.out.println(counts.get("java")); // 3
        System.out.println(counts.get("fp"));   // 2
        System.out.println(counts.get("stream")); // 1
    }
}
~~~

**Điều quan trọng trong ví dụ:**

- `supplier` tạo `HashMap` mới, không giữ một bản đồ dùng chung.
- `accumulator` tăng tần suất của một từ; từ `null` được từ chối một cách tường minh.
- `combiner` đi qua tất cả cặp khóa–số lượng ở nhánh phải, cộng vào nhánh trái.
- `finisher` trả `Map.copyOf` để không lộ bản đồ mutable ở bên trong.
- Kết quả không yêu cầu thứ tự duyệt key nên khai báo `UNORDERED`.
- Không khai báo `CONCURRENT` vì `HashMap` không an toàn nếu nhiều luồng cùng cập nhật một instance.

### Chứng minh nhanh

Gọi \(f_X(k)\) là tần suất của từ \(k\) trong dãy \(X\), mặc định `0` nếu khóa không xuất hiện. Combiner thực hiện:

\[
(f_X\otimes f_Y)(k)=f_X(k)+f_Y(k).
\]

Do cộng `BigInteger` có phần tử đơn vị 0 và có tính kết hợp:

\[
((f_A\otimes f_B)\otimes f_C)(k)
=f_A(k)+f_B(k)+f_C(k)
=(f_A\otimes(f_B\otimes f_C))(k).
\]

Tính chất đúng với **mọi khóa** nên đúng cho toàn bộ bản đồ. Accumulator thêm `1` cho đúng từ đang xử lý, do đó kết quả sau gộp các phần bằng kết quả đếm toàn nguồn.

Đây là **phép gộp giao hoán** theo từng khóa, nên thứ tự các từ không ảnh hưởng tới bản đồ tần suất cuối. Với `String` và `BigInteger` là các giá trị bất biến, `Map.copyOf` còn tạo một snapshot không thể sửa qua Map API.

**Lưu ý:** với bài toán tần suất thông thường, `Collectors.groupingBy(Function.identity(), Collectors.counting())` dễ bảo trì hơn. Custom collector có ý nghĩa khi cần kiểu đếm khác, định dạng kết quả đặc thù hoặc tối ưu có căn cứ.

## 16. Collector phụ thuộc thứ tự: nối chuỗi

Không phải phép gộp nào cũng giao hoán. Nối chuỗi **có tính kết hợp**, nhưng **không giao hoán**:

\[
("a"\mathbin{+\!\!+}"b")\mathbin{+\!\!+}"c"
="a"\mathbin{+\!\!+}("b"\mathbin{+\!\!+}"c"),
\]

trong khi:

\[
"a"\mathbin{+\!\!+}"b"\neq"b"\mathbin{+\!\!+}"a".
\]

Một collector ghép các token theo thứ tự encounter:

~~~java
import java.util.List;
import java.util.StringJoiner;
import java.util.stream.Collector;

Collector<String, StringJoiner, String> joined = Collector.of(
    () -> new StringJoiner("|"),
    StringJoiner::add,
    StringJoiner::merge,
    StringJoiner::toString
);

String value = List.of("A", "B", "C")
    .parallelStream()
    .collect(joined);

System.out.println(value); // A|B|C
~~~

`StringJoiner.merge` giữ đúng dấu phân cách khi gộp hai đoạn. Có thể xem trạng thái là một **chuỗi token**, còn `StringJoiner` là biểu diễn tích lũy hiệu quả. Phép nối các chuỗi token kết hợp và có chuỗi rỗng là đơn vị.

Nhưng **không** khai báo `UNORDERED` vì `"A|B|C"` khác `"C|B|A"`. Trên Stream có encounter order và collector không đánh dấu unordered, framework giữ ngữ nghĩa thu thập có thứ tự, dù cách chia và cây gộp có thể khác.

`StringJoiner` cũng không phải một container an toàn để nhiều luồng cùng gọi `add` trên chính một instance, nên **không** khai báo `CONCURRENT`.

### Đừng dùng phép ghép tùy tiện làm combiner

~~~java
// SAI nếu đang biểu diễn dãy token theo thứ tự:
(left, right) -> {
    left.add(right.toString()); // Có thể làm sai dấu phân cách.
    return left;
}
~~~

Với `StringJoiner`, hãy dùng `merge` theo hợp đồng của nó. Nếu tự viết cấu trúc có separator/prefix/suffix, phải **chứng minh** phép gộp giữ đúng biểu diễn trong các trường hợp rỗng, một phần tử và nhiều phần tử.

## 17. Ba đặc tính Collector cần khai báo đúng

`Collector.Characteristics` không phải nhãn trang trí. Chúng là **cam kết cho runtime** về cách được phép xử lý:

| Đặc tính | Ý nghĩa | Khi nào hợp lý? |
|---|---|---|
| `IDENTITY_FINISH` | Có thể bỏ qua bước finisher vì `A` đã là kết quả `R` tương thích theo hợp đồng | Collector trả trực tiếp container tích lũy |
| `UNORDERED` | Kết quả collector không phụ thuộc encounter order | Count, sum, min/max, tần suất theo khóa |
| `CONCURRENT` | Nhiều luồng có thể đồng thời gọi accumulator trên cùng container một cách an toàn | Container/accumulator có đồng bộ hoặc cơ chế concurrent đúng |

**Không có đặc tính nào mặc nhiên làm collector đúng**. Một khai báo sai có thể khiến engine áp dụng cách thực thi mà implementation của bạn không đáp ứng.

### IDENTITY_FINISH

~~~java
Collector<String, ?, List<String>> mutableList =
    Collector.of(
        java.util.ArrayList::new,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Overload ba chức năng trên dùng identity finisher. Kết quả là container list có thể sửa. Nếu muốn chuyển `ArrayList` thành `List.copyOf` trong finisher, **không** được khai báo `IDENTITY_FINISH`; runtime có thể bỏ qua finisher và trả đối tượng tích lũy chưa được bảo vệ.

### UNORDERED

Nó nói rằng collector **không cam kết giữ encounter order trong kết quả**. Thống kê số học hoặc tần suất theo khóa có thể đánh dấu, nhưng collector ghép chuỗi token theo thứ tự thì không. `UNORDERED` cũng **không** có nghĩa kết quả đã được sắp xếp.

### CONCURRENT

Nó có nghĩa **accumulator trên cùng kết quả tích lũy có thể được gọi đồng thời** mà không phá tính đúng đắn. Đây là cam kết mạnh hơn việc có thể thu thập một Stream song song bằng những container **riêng biệt**.

`HashMap`, `ArrayList`, `StatsBox` và `StringJoiner` trong các ví dụ trên đều **không** cung cấp khả năng đó một cách mặc định. Vì vậy, dùng `parallelStream()` không đòi collector phải có `CONCURRENT`; Java vẫn có thể tạo nhiều container riêng và gộp bằng combiner.

## 18. CONCURRENT không có nghĩa tự động chạy nhanh

Giả sử muốn thống kê tần suất từ dữ liệu rất lớn. Một ý tưởng là dùng `ConcurrentHashMap` và `LongAdder` trong accumulator.

Điều này **có thể** hỗ trợ cập nhật đồng thời một container, nhưng vẫn cần kiểm:

1. **Supplier** thực sự tạo trạng thái ban đầu đúng.
2. **Accumulator** an toàn khi nhiều luồng cùng xử lý một khóa hoặc các khóa khác nhau.
3. **Combiner** vẫn hợp lệ nếu runtime chọn gộp các container khác nhau.
4. **Finisher** chỉ đọc trạng thái khi không còn lượt accumulator chưa hoàn tất.
5. Kết quả có thể **không có thứ tự** hay không; nếu có, có thể khai báo `UNORDERED`.
6. Chi phí contention trên các khóa nóng và cấp phát cấu trúc concurrent có đáng giá không.

Nếu cần đúng một bài toán chuẩn, ưu tiên kiểm tra `Collectors.toConcurrentMap` hoặc `groupingByConcurrent` trước khi viết lại cơ chế đồng thời.

**Bẫy:** gắn `CONCURRENT` lên collector dùng `HashMap` không làm `HashMap` trở thành thread-safe. Nó chỉ báo với runtime rằng bạn **đã bảo đảm** điều kiện thread safety ấy — trong khi thực tế chưa có.

## 19. Những ràng buộc triển khai thường bị bỏ quên

### Supplier phải tạo container độc lập

~~~java
// SAI: tất cả lời gọi supplier có thể dùng chung đúng một list.
List<String> shared = new java.util.ArrayList<>();

Collector<String, ?, List<String>> broken = Collector.of(
    () -> shared,
    List::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
~~~

Trong xử lý song song, `left` và `right` có thể cùng tham chiếu `shared`. `addAll` lúc đó không còn là phép gộp **hai phần độc lập**. Ngay cả các lần collect tuần tự sau nhau cũng tích lũy vào một trạng thái cũ.

### Không được sửa nguồn Stream khi đang collect

~~~java
List<String> source = new java.util.ArrayList<>(
    List.of("A", "B", "C")
);

// KHÔNG NÊN:
// source.stream().collect(Collector.of(
//     ArrayList::new,
//     (box, item) -> { source.add(item); box.add(item); },
//     ...
// ));
~~~

Callback cần **non-interfering** với nguồn không có hợp đồng concurrent thích hợp. Mutation nguồn có thể gây lỗi, mất phần tử hoặc hành vi không xác định theo API.

### Không để accumulator bị dùng sau khi đã chuyển giao

Collector framework có thể giữ hoặc bỏ một trong hai container sau combiner. Implementation không nên dựa vào việc một container đã chuyển giao vẫn được tiếp tục sửa từ nơi khác; nếu có đối tượng mutable chia sẻ từ bên ngoài, phải kiểm soát ownership.

### Không trả container nội bộ nếu muốn kết quả bất biến

`StatsBox::finish` tạo một record từ các giá trị immutable. `Map.copyOf` tạo Map không sửa được, nhưng **chỉ nông**: nếu value là đối tượng mutable, bản đồ vẫn có thể quan sát thay đổi của value. Tính bất biến sâu phụ thuộc từng kiểu dữ liệu.

## 20. Đừng trộn tác dụng phụ vào combiner

Một số implementation cố đặt ghi log, gửi sự kiện hoặc cập nhật database trong combiner:

~~~java
// Phản mẫu:
(left, right) -> {
    auditService.record("merged");
    left.addAll(right);
    return left;
}
~~~

Số lần combiner được gọi **không cố định**: stream tuần tự có thể không gọi, stream song song có thể gọi nhiều lần và theo lịch không xác định. Nếu ghi sự kiện nghiệp vụ trong combiner, kết quả phụ có thể biến đổi theo cách runtime chia nguồn.

**Chính sách tốt hơn:** collector chỉ tính **kết quả dữ liệu**; sau khi `collect` hoàn tất và đã xác nhận kết quả, tầng điều phối thực hiện hiệu ứng theo hợp đồng riêng. Nếu cần trace kỹ thuật, không được dựa vào số lượng log combiner như một thuộc tính nghiệp vụ.

Tính đúng đắn collector gồm cả **hành vi quan sát** mà ứng dụng quan tâm, không chỉ bằng nhau của `R`. Một collector trả đúng `Stats` nhưng gửi số email khác nhau theo số nhánh song song là một thiết kế sai nếu email là hiệu ứng nghiệp vụ bắt buộc.

## 21. Kiểm thử phép gộp theo mọi điểm cắt

Chứng minh toán học cung cấp lập luận tổng quát. Kiểm thử giúp phát hiện implementation **không khớp** với chứng minh — ví dụ quên cập nhật `max` trong combiner.

Giả sử ta đặt các phép kiểm sau **bên trong lớp `StatisticsCollectors`**, để truy cập `StatsBox` đang là private:

~~~java
private static StatsBox fold(List<Long> values) {
    StatsBox box = new StatsBox();
    for (Long value : values) {
        box.add(value);
    }
    return box;
}

private static void verifyAllSplits(List<Long> values) {
    Stats expected = fold(values).finish();

    for (int cut = 0; cut <= values.size(); cut++) {
        StatsBox left = fold(values.subList(0, cut));
        StatsBox right = fold(values.subList(cut, values.size()));

        Stats actual = left.merge(right).finish();
        assert expected.equals(actual)
            : "Split at " + cut + " changed the result";
    }
}

private static void testSplits() {
    verifyAllSplits(List.of());
    verifyAllSplits(List.of(5L));
    verifyAllSplits(List.of(3L, -7L, 3L, 20L));
    verifyAllSplits(List.of(Long.MAX_VALUE, Long.MIN_VALUE));
}
~~~

Lệnh `assert` của Java chỉ chạy khi bật assertions (ví dụ `java -ea StatisticsCollectors`). Trong dự án thực tế, hãy dùng JUnit để kiểm thử không phụ thuộc tùy chọn chạy chương trình.

**Điểm cốt lõi:** mọi phép kiểm dùng hai **StatsBox mới**, không reuse object đã merge. Kiểm cả `cut=0` và `cut=length` là cách trực tiếp kiểm phần tử đơn vị ở hai phía.

## 22. Kiểm thử associativity với ba đoạn

Ta có thể thử tất cả các cách chia nguồn mẫu thành ba đoạn liên tiếp \(A,B,C\), rồi so:

\[
(A\otimes B)\otimes C
\quad\text{với}\quad
A\otimes(B\otimes C).
\]

~~~java
private static void verifyThreeParts(List<Long> values) {
    for (int i = 0; i <= values.size(); i++) {
        for (int j = i; j <= values.size(); j++) {
            List<Long> first = values.subList(0, i);
            List<Long> second = values.subList(i, j);
            List<Long> third = values.subList(j, values.size());

            Stats leftGrouped =
                fold(first).merge(fold(second))
                    .merge(fold(third)).finish();

            Stats rightGrouped =
                fold(first).merge(
                    fold(second).merge(fold(third))
                ).finish();

            assert leftGrouped.equals(rightGrouped);
            assert leftGrouped.equals(fold(values).finish());
        }
    }
}
~~~

**Vì sao phải gọi `fold(...)` lại ở nhánh phải?** `StatsBox.merge` biến đổi container nhận. Dùng cùng object `a,b,c` cho cả hai cách nhóm sẽ khiến phép thử sau bị ảnh hưởng bởi mutation của phép thử trước, tạo kết luận sai.

Thử ba đoạn là hữu ích, nhưng chỉ chứng minh trên những danh sách mẫu đã duyệt. Để có bảo đảm tổng quát, phải kết hợp với **lập luận đại số** ở các mục 8–11.

## 23. Kiểm thử Stream tuần tự, song song và những hoán vị

Khi tính toán **không phụ thuộc thứ tự**, ta nên kiểm cả các hoán vị đầu vào:

~~~java
import java.math.BigInteger;
import java.util.List;

static void verifyStats() {
    List<Long> values = List.of(7L, -2L, 9L, 7L);

    Stats serial = values.stream().collect(statsCollector());
    Stats parallel = values.parallelStream()
        .collect(statsCollector());
    Stats permuted = List.of(9L, 7L, -2L, 7L)
        .parallelStream()
        .collect(statsCollector());

    assert serial.equals(parallel);
    assert serial.equals(permuted);
    assert serial.count() == 4L;
    assert serial.sum().equals(BigInteger.valueOf(21L));
    assert serial.min().orElseThrow() == -2L;
    assert serial.max().orElseThrow() == 9L;
}
~~~

Vì collector thống kê có tính **giao hoán**, hoán vị không làm đổi kết quả. **Không áp dụng thử hoán vị như một luật bắt buộc cho collector ghép chuỗi có thứ tự**: `"A|B"` và `"B|A"` được phép khác nhau vì encounter order thuộc hợp đồng.

Với nguồn rỗng:

~~~java
Stats empty = java.util.stream.Stream.<Long>empty()
    .collect(statsCollector());

assert empty.count() == 0L;
assert empty.sum().equals(BigInteger.ZERO);
assert empty.min().isEmpty();
assert empty.max().isEmpty();
~~~

Cần bao phủ cả dữ liệu âm, dương, trùng lặp, `Long.MIN_VALUE`/`Long.MAX_VALUE`, và trường hợp nhiều phân đoạn. Phép kiểm `serial.equals(parallel)` rất hữu ích nhưng **không thay thế chứng minh**; một lần chạy có thể không chạm vào cách nhóm gây lỗi.

## 24. Property-based testing nên phát biểu luật gì?

Với framework sinh dữ liệu kiểm thử, có thể nêu các thuộc tính:

| Thuộc tính | Đầu vào | Điều kiện cần so |
|---|---|---|
| Identity trái | Một dãy `X` | `merge(fold([]), fold(X)) ≈ fold(X)` |
| Identity phải | Một dãy `X` | `merge(fold(X), fold([])) ≈ fold(X)` |
| Compatibility | Hai dãy `X,Y` | `merge(fold(X), fold(Y)) ≈ fold(X++Y)` |
| Associativity | Ba dãy `A,B,C` | Hai cách nhóm gộp có kết quả bằng nhau |
| Empty | Dãy rỗng | Count=0, sum=0, min/max rỗng |
| Parallel consistency | Dãy hữu hạn | Kết quả sequential và parallel tương đương |
| Permutation invariance | Dãy số bất kỳ | Chỉ cho collector được khai báo unordered |
| No mutation leak | Kết quả `R` | Người dùng không sửa được trạng thái nội bộ qua result |

Ký hiệu `≈` ở đây là **tương đương theo kết quả có ý nghĩa**, không nhất thiết là `==` trên object.

### Giới hạn của test

Một bộ test hữu hạn không chứng minh luật với mọi đầu vào. Với dữ liệu rất lớn, còn có thể gặp **giới hạn đếm**, bộ nhớ, concurrency hoặc các lỗi về nguồn dữ liệu. Những ràng buộc đó phải được nêu trong hợp đồng.

Với custom collector quan trọng, nên **kết hợp hai phương pháp**: chứng minh bằng cấu trúc phép toán và kiểm thử triển khai theo nhiều cách phân hoạch.

## 25. Tính kết hợp của số thực không hiển nhiên

Trong toán học số thực, phép cộng kết hợp. Nhưng `double` trong Java dùng số dấu phẩy động hữu hạn độ chính xác và phép cộng có làm tròn ở từng bước:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0 trong số học double thông thường.
~~~

Vậy khi gộp tổng `double`, thay cách nhóm có thể thay đổi chữ số cuối hoặc tạo sai lệch đáng kể trong tình huống nhạy cảm. **Không được tuyên bố tính kết hợp chính xác ở mức bit** chỉ vì công thức trên giấy là phép cộng số thực.

Các lựa chọn:

- Chấp nhận sai số theo **tolerance có định nghĩa** cho thống kê số thực khi nghiệp vụ cho phép.
- Dùng thuật toán cộng số chính xác hơn hoặc gộp theo thiết kế chuyên biệt.
- Với tiền ở đơn vị nguyên nhỏ nhất, ưu tiên `long` được kiểm soát tràn, `BigInteger` hoặc `BigDecimal` với quy tắc precision/rounding phù hợp.

Ngay cả khi dùng `BigDecimal`, nếu làm tròn ở **mỗi bước accumulator/combiner**, phép gộp có thể mất tính kết hợp. Tránh làm tròn trước khi tổng hợp toàn bộ nếu bài toán đòi tính nhất quán theo nhóm.

## 26. Lỗi và vòng đời tài nguyên

Một collector có thể ném exception trong supplier, accumulator, combiner hoặc finisher. Java Stream **không tự rollback** tác dụng phụ đã xảy ra trước lỗi.

~~~java
// Ví dụ khái niệm: một accumulator không hợp lệ
// có thể ném IllegalArgumentException giữa lúc thu thập.
~~~

Nếu chỉ mutation container nội bộ được bao kín, container lỗi sẽ bị bỏ và không có dữ liệu nghiệp vụ bên ngoài cần hoàn tác. Nếu accumulator gọi database hoặc cập nhật một shared map ngoài collector, lỗi giữa chừng có thể để lại trạng thái không nhất quán.

### Stream từ I/O phải có chủ sở hữu

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static Map<String, BigInteger> countWords(Path path)
    throws java.io.IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
            .flatMap(line -> java.util.Arrays.stream(
                line.trim().split("\\s+")
            ))
            .filter(word -> !word.isEmpty())
            .collect(WordFrequencyCollector.frequency());
    }
}
~~~

Đoạn trên dùng `try-with-resources` để đóng tệp sau khi collect, kể cả khi có lỗi. Terminal operation `collect` **không thay thế** việc đóng nguồn I/O. Muốn ví dụ chạy, `WordFrequencyCollector.frequency()` là phương thức trong lớp ví dụ ở mục 15; khi ghép mã thật cần đặt visibility phù hợp.

**Lưu ý:** bài này tập trung vào Collector; thiết kế cấp phát–sử dụng–giải phóng tài nguyên có hợp đồng riêng và không thể giải quyết chỉ bằng phép gộp đúng.

## 27. Khi nào không nên tự viết Collector?

Custom collector cho phép tối ưu và diễn đạt thống kê chuyên biệt, nhưng nó mang theo:

- Năm thành phần phải có hợp đồng nhất quán.
- Luật identity/associativity/compatibility cần kiểm chứng.
- Quản lý mutable state nội bộ và ranh giới thread safety.
- Chi phí bảo trì, đọc hiểu và kiểm thử lớn hơn dùng collector chuẩn.

Trước khi tự tạo, kiểm:

~~~java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

List<String> words = List.of("java", "fp", "java");

// Một yêu cầu chuẩn: đếm tần suất.
Map<String, Long> countByWord = words.stream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));

// Hai thống kê độc lập (Java 12+):
record CountAndMax(long count, int maxLength) {}

CountAndMax summary = words.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            String::length,
            Collectors.maxBy(Integer::compareTo)
        ),
        (count, max) -> new CountAndMax(
            count,
            max.orElse(0)
        )
    ));
~~~

`Collectors.teeing` kết hợp hai downstream collector và có thể giải quyết một số bài toán nhiều thống kê mà không cần tự viết combiner. Với yêu cầu tổng hợp một pass và kiểu dữ liệu cụ thể như `Stats` ở mục 7, custom collector có thể giúp kiểm soát **trạng thái tích lũy, phép gộp và biểu diễn kết quả** rõ hơn.

### Tính đúng trước, đo lường sau

Một custom collector dùng nhiều mutable cấu trúc hoặc đồng bộ có thể **chậm hơn** collector chuẩn. Không nên chọn `CONCURRENT` hoặc viết collector riêng chỉ vì muốn «tối ưu song song». Hãy dùng benchmark đáng tin như JMH khi hiệu năng là yêu cầu thật, và kiểm kết quả đồng nhất trên nhiều kích thước/kiểu nguồn.

## 28. Một quy trình thiết kế Collector có thể kiểm chứng

**Bước 1: Xác định kết quả.** Viết rõ `R` và **tương đương kết quả** cần dùng. Ví dụ `Stats` có số lượng, tổng, min, max; `Map<String,BigInteger>` chỉ quan tâm tần suất, không quan tâm thứ tự key.

**Bước 2: Chọn trạng thái đủ thông tin.** Xác định `A` sao cho có thể gộp hai container **mà không cần dữ liệu đầu vào gốc**. Không chỉ giữ trung bình nếu combiner cần trọng số.

**Bước 3: Định nghĩa phần tử đơn vị.** Supplier phải tạo trạng thái tóm tắt của nguồn rỗng.

**Bước 4: Định nghĩa phép gộp.** Ghi công thức hoặc luật trước, rồi viết combiner thực hiện đúng phép ấy.

**Bước 5: Chứng minh luật.** Kiểm identity hai phía, associativity và compatibility giữa xử lý tuần tự với nối các đoạn.

**Bước 6: Viết accumulator.** Mỗi phần tử được chuyển thành đúng thông tin đóng góp cho phép gộp.

**Bước 7: Viết finisher.** Trả kiểu `R`, không lộ container mutable ngoài ý định; chỉ bật `IDENTITY_FINISH` khi thực sự đúng.

**Bước 8: Chọn characteristics.** Cần chứng minh sự không phụ thuộc thứ tự trước khi đánh `UNORDERED`, và chứng minh thread safety của accumulator trên **cùng instance** trước khi đánh `CONCURRENT`.

**Bước 9: Kiểm bằng phân hoạch.** Thử rỗng, một phần tử, nhiều điểm cắt, ba cách nhóm, tuần tự–song song, dữ liệu biên và đầu vào bất hợp lệ.

**Bước 10: So với Collector chuẩn.** Chỉ giữ custom implementation nếu lợi ích về miền nghiệp vụ, API hoặc hiệu năng vượt chi phí phức tạp bổ sung.

## 29. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| «Collector chạy đúng tuần tự thì gộp chắc đúng» | Tuần tự có thể không gọi combiner; cần luật cho mọi phân hoạch |
| «Combiner chỉ cần trả left» | Phải chứa **cả** kết quả left và right theo phép gộp |
| «Supplier có thể trả cùng một list để tiết kiệm» | Phải tạo container độc lập; dùng chung phá cách chia và gây đua dữ liệu |
| «Biến mutable trong accumulator luôn trái lập trình hàm» | Mutation nội bộ có ownership rõ có thể bị bao kín |
| «ParallelStream yêu cầu collector CONCURRENT» | Không; có thể dùng container độc lập rồi combine |
| «Đánh dấu CONCURRENT tự làm HashMap thread-safe» | Đặc tính chỉ cam kết an toàn, không tự tạo đồng bộ |
| «UNORDERED có nghĩa được sắp xếp» | Nó có nghĩa không yêu cầu giữ encounter order |
| «IDENTITY_FINISH nghĩa là finisher có vẻ đơn giản» | Chỉ khi result tương thích với chính container tích lũy |
| «Gộp hai average bằng (a+b)/2» | Sai khi các nhánh khác kích thước; cần sum và count |
| «Phép cộng double luôn kết hợp chính xác» | Làm tròn khiến thay cách nhóm có thể đổi kết quả |
| «Finisher có thể gửi sự kiện vì chỉ gọi một lần» | Đừng giấu hiệu ứng nghiệp vụ trong collector; lỗi hoặc thực thi có thể làm khó xác định thời điểm |
| «Map.copyOf làm bất biến sâu toàn bộ dữ liệu» | Snapshot Map không tự deep-copy các object value mutable |
| «Property test chứng minh mọi trường hợp» | Chỉ kiểm tập thử; cần lập luận luật tổng quát |

## 30. Bài tập vận dụng

**Bài 1 — Phân loại thành phần.** Trong `Collector.of(supplier, accumulator, combiner, finisher)`, mỗi hàm nhận/trả kiểu gì với `Collector<Long,StatsBox,Stats>`? Vì sao `StatsBox` khác `Stats`?

**Bài 2 — Đơn vị.** Collector đếm số phần tử có `supplier` trả bộ đếm `1`. Với stream rỗng, kết quả gì có thể sai? Hãy sửa thành phần tử đơn vị phù hợp.

**Bài 3 — Combiner sai.** `(left,right) -> left` có hợp lệ cho collector cộng tổng? Hãy nêu ví dụ chia nguồn làm lộ lỗi.

**Bài 4 — Phần tử đơn vị hai phía.** Chứng minh `min^*(none,x)=x` và `min^*(x,none)=x` để dùng min khi nguồn có thể rỗng.

**Bài 5 — Kết hợp.** Viết phép gộp cho `(count,sum,min,max)` và giải thích từng thành phần có tính kết hợp như thế nào.

**Bài 6 — Compatibility.** Với dãy `[4,-1,7]`, chia sau phần tử đầu rồi tính riêng các bản thống kê. Gộp chúng, so với thống kê trực tiếp trên toàn dãy.

**Bài 7 — Trung bình.** Một nhánh có `[1,3]`, nhánh khác có `[10]`. Vì sao gộp trung bình `(2+10)/2` sai? Hãy đề xuất accumulator đủ thông tin.

**Bài 8 — Frequency map.** Định nghĩa combiner cho hai `Map<String,BigInteger>`. Vì sao nó kết hợp theo từng key?

**Bài 9 — Danh sách có thứ tự.** Collector nối các token `"A|B|C"` có thể đánh `UNORDERED` không? Vì sao việc gộp vẫn có thể chạy song song?

**Bài 10 — CONCURRENT.** Một collector dùng `ArrayList` làm container. Có được gắn `CONCURRENT` nếu chỉ gọi từ `parallelStream()` không? Phân biệt hai kiểu song song hóa.

**Bài 11 — IDENTITY_FINISH.** Một accumulator là `ArrayList<T>`, finisher dùng `List.copyOf`. Đánh `IDENTITY_FINISH` có thể gây lỗi gì?

**Bài 12 — Supplier dùng chung.** Hai lần collect sử dụng cùng một `List` do closure của supplier trả về. Nêu ít nhất hai rủi ro.

**Bài 13 — Kiểm điểm cắt.** Viết mã duyệt `cut=0..n`, so `finish(merge(fold(X),fold(Y)))` với `finish(fold(X++Y))`. Vì sao phải tạo container mới mỗi lần?

**Bài 14 — Ba đoạn.** Với `A,B,C`, hãy nêu cách kiểm `(A⊗B)⊗C≈A⊗(B⊗C)` và một kiểu lỗi implementation mà test này phát hiện được.

**Bài 15 — Số thực.** Vì sao `double` có thể cho kết quả khác giữa cách nhóm? Nêu phương án xử lý khi cần tổng số tài chính chính xác.

**Bài 16 — Ranh giới tác dụng phụ.** Vì sao không nên gọi email/database trong combiner? Đặt tác vụ ấy ở đâu?

**Bài 17 — So sánh lựa chọn.** Khi nào `Collectors.groupingBy(..., counting())` tốt hơn custom frequency collector? Khi nào custom có cơ sở?

**Bài 18 — Thiết kế nâng cao.** Cần thống kê theo từng loại tiền, mỗi loại có `sum`, `count` và `min`. Phác thảo `A` và phép gộp. Có được cộng trực tiếp số tiền của các đơn vị tiền khác nhau không?

### Gợi ý đáp án

1. Supplier `() -> StatsBox`; accumulator `(StatsBox,Long) -> void`; combiner `(StatsBox,StatsBox) -> StatsBox`; finisher `StatsBox -> Stats`. `StatsBox` có mutation kín, `Stats` là kết quả bất biến.
2. Stream rỗng có thể trả count `1` thay vì `0`; supplier cần cung cấp count `0`.
3. Sai vì làm mất nhánh phải. Ví dụ `[1,2]` ở trái và `[3]` ở phải: tổng trái `3`, tổng phải `3`; trả trái cho `3` thay vì `6`.
4. «Không có min» không đưa thêm ứng viên nào, nên min của tập dữ liệu gộp bằng min của tập còn lại, ở cả hai hướng.
5. `(c1+c2, s1+s2, min*(m1,m2), max*(M1,M2))`. Cộng số nguyên trong miền hợp lệ và min/max có tính kết hợp, nên bộ bốn kết hợp.
6. `[4]` → `(1,4,4,4)`; `[-1,7]` → `(2,6,-1,7)`; gộp → `(3,10,-1,7)` bằng xử lý toàn dãy.
7. Kết quả `6` khác `14/3`. Giữ cặp `(sum,count)` và chỉ chia tại finisher.
8. `right.forEach((k,v) -> left.merge(k,v,BigInteger::add))`. Với mỗi khóa, cộng tần suất có đơn vị 0 và kết hợp.
9. Không, vì thứ tự token thay đổi chuỗi kết quả. Vẫn có thể chia thành các đoạn có thứ tự, rồi combiner ghép theo đúng thứ tự đoạn, không cần `CONCURRENT`.
10. Không. Parallel có thể dùng nhiều `ArrayList` **riêng** rồi gộp; `CONCURRENT` yêu cầu accumulator an toàn nếu nhiều luồng cập nhật **cùng** một list.
11. Runtime có thể bỏ qua finisher và trả `ArrayList` mutable, phá hợp đồng muốn `List.copyOf`. Không đánh `IDENTITY_FINISH`.
12. Các lượt collect làm nhiễm dữ liệu lẫn nhau; trong parallel các nhánh đua ghi và có thể gộp list với chính nó.
13. Duyệt mọi cut, fold từng nửa bằng supplier mới, so kết quả cuối. Container cũ bị combiner mutate; reuse có thể tạo kết quả sai giả.
14. Tạo ba container độc lập cho **mỗi cách nhóm**; kiểm kết quả cuối. Phát hiện lỗi như combiner cộng nhầm count, không cập nhật min/max hoặc chèn dấu phân cách sai.
15. Làm tròn ở từng phép cộng khiến cộng `double` không kết hợp bit-exact. Dùng `BigInteger` cho đơn vị nhỏ nhất hoặc `BigDecimal` với chính sách precision/rounding đã thiết kế.
16. Số lần combiner phụ thuộc cách runtime chia/gộp; có thể 0 hoặc nhiều lần. Collector nên trả dữ liệu, tầng điều phối bên ngoài thực hiện email/database theo hợp đồng.
17. Với đếm theo khóa thông thường, collector chuẩn ngắn và đáng tin hơn. Custom khi cần kiểu đếm lớn, thống kê nhiều chiều hoặc tối ưu sau khi đã chứng minh đúng và đo hiệu năng.
18. Dùng `Map<Currency,StatsBox>`, accumulator thêm một khoản vào bucket của đúng currency, combiner gộp các bucket đồng currency bằng phép gộp thống kê. **Không** cộng tổng khác currency như cùng đơn vị; cần tỷ giá, thời điểm và chính sách chuyển đổi nếu nghiệp vụ yêu cầu quy đổi.

## 31. Checklist kiểm tra một Collector tùy chỉnh

1. **T, A, R:** Đã xác định rõ phần tử đầu vào, trạng thái nội bộ và kết quả cuối chưa?
2. **Đủ thông tin:** `A` có chứa đủ dữ liệu tóm tắt để gộp hai phần mà không đọc lại nguồn không?
3. **Supplier:** Mỗi lần có container mới, đại diện đúng cho nguồn rỗng không?
4. **Accumulator:** Mỗi phần tử đóng góp đúng một lần theo ý nghĩa phép tính không?
5. **Combiner:** Có bảo toàn **cả hai phía**, không làm mất hoặc nhân đôi dữ liệu không?
6. **Identity:** `merge(empty,a)` và `merge(a,empty)` có tương đương `a` không?
7. **Associativity:** Thay cách nhóm gộp có giữ nguyên ý nghĩa không?
8. **Compatibility:** `merge(fold(X),fold(Y))` có tương đương `fold(X++Y)` không?
9. **Finisher:** Có trả đúng dạng `R` và không lộ mutable container ngoài ý muốn không?
10. **UNORDERED:** Nếu khai báo, kết quả có thật sự không phụ thuộc encounter order không?
11. **CONCURRENT:** Nếu khai báo, accumulator có an toàn khi nhiều luồng cùng sửa một container không?
12. **IDENTITY_FINISH:** Nếu khai báo, có thể bỏ finisher mà kết quả vẫn đúng hợp đồng không?
13. **Số học:** Có tràn, làm tròn, phép gộp không kết hợp hoặc trường hợp nguồn rỗng không?
14. **Tác dụng phụ:** Có I/O hoặc mutation bên ngoài trong accumulator/combiner/finisher không?
15. **Kiểm thử:** Đã thử điểm cắt, ba cách nhóm, tuần tự–song song, rỗng, một phần tử, giá trị biên và hoán vị khi phù hợp chưa?
16. **Giản lược:** Có collector chuẩn hoặc `teeing` diễn đạt đủ rõ mà không phải duy trì code tùy chỉnh không?
17. **Hiệu năng:** Nguồn dữ liệu, số lượng bucket, allocation, contention và kết quả benchmark có hỗ trợ chọn lựa không?

**Kết luận:** Một custom `Collector<T,A,R>` đúng không chỉ là bộ bốn callback biên dịch được. Nó phải biểu diễn một **phép gộp có phần tử đơn vị, tính kết hợp và tương thích với cách tích lũy từng phần tử**. Khi có thể giải thích trạng thái `A` như một bản tóm tắt, chứng minh rằng gộp các bản tóm tắt tương đương xử lý dữ liệu nối lại, rồi xác minh bằng các cách chia nguồn, ta có cơ sở để dùng collector với `parallelStream()` mà không phụ thuộc cây gộp của runtime. **Mutation cục bộ trong collector có thể là chi tiết triển khai an toàn**, còn kết quả công khai có thể là dữ liệu bất biến. Chọn các characteristics đúng và ưu tiên collector chuẩn khi đủ dùng chính là cách áp dụng tư duy lập trình hàm vào một API Java có nhiều khả năng tối ưu.
