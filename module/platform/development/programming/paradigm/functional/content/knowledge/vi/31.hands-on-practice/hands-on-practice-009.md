# Xây dựng Collector tùy chỉnh và kiểm tra các cách chia dữ liệu

Một Stream Java có thể được xử lý tuần tự hoặc chia thành nhiều phần để thực thi song song. Nếu phép tổng hợp chỉ đúng khi dữ liệu được duyệt **từ đầu đến cuối theo một cách duy nhất**, kết quả có thể sai khi Stream chia nguồn thành các phân đoạn, tính kết quả tạm rồi gộp lại. Vì thế, xây dựng `Collector` tùy chỉnh không đơn giản là viết một vòng lặp khác dưới dạng lambda: ta phải hiểu **trạng thái tích lũy**, **quy tắc gộp hai trạng thái** và **những luật bảo đảm kết quả không phụ thuộc cách chia dữ liệu hợp lệ**.

Bài thực hành này hướng dẫn xây dựng Collector thống kê đơn hàng bằng Java. Người học sẽ tự tạo `supplier`, `accumulator`, `combiner` và `finisher`; giải thích ý nghĩa của `Characteristics`; sau đó kiểm bằng dữ liệu rỗng, trường hợp biên, mọi điểm chia hai phần, mọi cặp điểm chia ba phần, cây chia ngẫu nhiên và `parallelStream`. Ta cũng chủ động tạo Collector sai để thấy một pipeline **qua bài kiểm tra tuần tự** vẫn có thể thất bại khi bị chia hoặc gộp.

Trong module **FUNCTIONAL_PROGRAMMING**, bài nối kết **tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, phép gộp kết hợp, tác dụng phụ có kiểm soát, property-based testing và song song hóa**. Đặc biệt, một Collector có thể dùng **mutation cục bộ** để đạt hiệu năng mà vẫn trả kết quả bất biến ở bên ngoài; điều kiện là không để trạng thái tích lũy rò rỉ hoặc chia sẻ sai giữa các luồng.

> **Phiên bản:** Ví dụ dùng Java 17 trở lên, chỉ cần các API chuẩn trong JDK. Các khối mã có ghi «đặt trong `CustomCollectorLab`» là những phương thức/phần bổ sung cho lớp hoàn chỉnh ở mục 13, không phải tệp nguồn riêng. Các test Java `assert` cần bật `-ea`; trong các hàm kiểm chính của bài, ta dùng `AssertionError` tường minh để không phụ thuộc cờ này.

## 1. Mục tiêu thực hành

Hoàn thành bài, bạn có thể:

1. Giải thích vai trò của **supplier, accumulator, combiner, finisher** và ba nhóm `Collector.Characteristics`.
2. Thiết kế **kiểu accumulator mutable thuộc quyền sở hữu cục bộ**, tách khỏi **kiểu kết quả bất biến**.
3. Xây dựng Collector thống kê số bản ghi, số đơn được chấp nhận/từ chối, tổng tiền chính xác và min/max.
4. Phát biểu invariant của bộ tích lũy và điều kiện **phần tử đơn vị, tính kết hợp, khả năng chia–gộp**.
5. Viết bài kiểm tạo **accumulator mới** cho mỗi phần dữ liệu, thay vì vô tình dùng chung một state.
6. Kiểm **mọi điểm cắt**, **các cách nhóm ba phần**, **cây phân hoạch ngẫu nhiên**, **dữ liệu đảo thứ tự** và **Stream song song**.
7. Tìm phản ví dụ cho combiner sai dù `stream().collect(...)` tuần tự vẫn có thể trả kết quả đúng.
8. Phân biệt **khả năng gộp an toàn** với **khả năng cập nhật cùng accumulator từ nhiều luồng**.
9. Hiểu khi nào được dùng `UNORDERED`, `CONCURRENT` và `IDENTITY_FINISH`, và khi nào không được khai báo.
10. Kiểm tính đúng trước khi benchmark, xử lý dữ liệu lớn, overflow, object retention và lựa chọn collector có sẵn.

## 2. Yêu cầu bài toán: thống kê một đợt bán hàng

Nguồn dữ liệu là danh sách đơn:

~~~java
record Sale(String id, long cents, boolean approved) {}
~~~

Giả sử một bản ghi được **chấp nhận** khi:

- `approved == true`.
- `cents > 0`.
- `id` không rỗng hoặc chỉ chứa khoảng trắng.

Các bản ghi khác được **từ chối**. Đây là **quy tắc bài tập**, không phải chuẩn chung về nghiệp vụ bán hàng.

Kết quả cần có:

~~~java
record SaleSummary(
    long rows,
    long accepted,
    long rejected,
    java.math.BigInteger acceptedCents,
    java.util.OptionalLong minAcceptedCents,
    java.util.OptionalLong maxAcceptedCents
) {}
~~~

Trong kết quả:

- `rows` là tổng số bản ghi đã xử lý.
- `accepted` là số bản ghi đạt điều kiện.
- `rejected` là số bản ghi không đạt điều kiện.
- `acceptedCents` là tổng tiền của các bản ghi đạt điều kiện, dùng `BigInteger` để tránh tràn phép cộng `long`.
- Min/max chỉ xét đơn được chấp nhận; không có đơn hợp lệ thì cả hai đều là `OptionalLong.empty()`.

Các invariant:

\[
rows=accepted+rejected,\qquad
accepted\ge0,\ rejected\ge0.
\]

Khi `accepted == 0`:

\[
acceptedCents=0,\qquad \min=\varnothing,\quad \max=\varnothing.
\]

Khi `accepted > 0`:

\[
0 < \min \le \max,\quad acceptedCents>0.
\]

## 3. Dữ liệu mẫu và kết quả mong đợi

~~~java
import java.util.List;

List<Sale> sample = List.of(
    new Sale("A", 1_200, true),
    new Sale("B", 3_000, true),
    new Sale("C", -100, true),
    new Sale("D", 5_000, false),
    new Sale(" ", 900, true),
    new Sale("E", 200, true)
);
~~~

Kết quả theo đặc tả:

| Trường | Giá trị |
|---|---:|
| `rows` | 6 |
| `accepted` | 3 |
| `rejected` | 3 |
| `acceptedCents` | 4.400 |
| `minAcceptedCents` | 200 |
| `maxAcceptedCents` | 3.000 |

Lý do: chỉ A, B và E được chấp nhận; C âm, D chưa được duyệt và đơn có ID chỉ chứa khoảng trắng bị từ chối.

Hãy thử tính tay bảng này **trước khi** chạy bất kỳ đoạn mã nào. Một Collector có thể nhất quán với chính nó nhưng vẫn sai **đặc tả**, vì vậy cần một oracle hoặc vài trường hợp kỳ vọng độc lập.

## 4. Vì sao Collector cần nhiều hơn một accumulator?

Trong `java.util.stream`, kiểu tổng quát là:

~~~java
Collector<T, A, R>
~~~

Trong đó:

- `T` — kiểu phần tử đầu vào của Stream.
- `A` — kiểu **container tích lũy trung gian**.
- `R` — kiểu **kết quả trả ra cho caller**.

Một Collector thường gồm bốn hàm:

| Thành phần | Kiểu ý niệm | Trách nhiệm |
|---|---|---|
| **supplier** | `() -> A` | Tạo **accumulator mới** cho một nhánh |
| **accumulator** | `(A,T) -> void` | Thêm một phần tử vào accumulator cục bộ |
| **combiner** | `(A,A) -> A` | Gộp kết quả từ hai phần dữ liệu |
| **finisher** | `A -> R` | Chuyển state cuối thành kết quả công bố |

~~~text
                Stream<Sale>
                     |
          chia thành các phần
         /         |         \
      chunk1     chunk2     chunk3
         |         |         |
     supplier  supplier  supplier
         |         |         |
      Acc1       Acc2       Acc3
         |         |         |
    accumulate accumulate accumulate
         \         |         /
             combiner
                 |
               Acc
                 |
              finisher
                 |
             SaleSummary
~~~

Không được tự giả định runtime sẽ tạo đúng hai nhánh hoặc gọi combiner theo một cây cố định. `parallelStream` có thể chia khác nhau theo nguồn, kích thước, tải máy và chiến lược framework; một nguồn nhỏ có thể không làm lộ lỗi combiner.

## 5. Một Collector tuần tự «chạy được» vẫn có thể sai

Ví dụ không đúng:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<Integer, List<Integer>, List<Integer>> broken =
    Collector.of(
        ArrayList::new,
        List::add,
        (left, right) -> left // SAI: bỏ toàn bộ phần bên phải.
    );

List<Integer> input = List.of(1, 2, 3, 4);
List<Integer> result = input.stream().collect(broken);
~~~

Trong một phép thu thập tuần tự, runtime **có thể không cần gọi combiner**, nên `result` vẫn trông đúng. Nếu thực sự chia:

~~~text
fold([1,2]) -> [1,2]
fold([3,4]) -> [3,4]
combine(left,right) -> [1,2]   # MẤT [3,4].
~~~

**Đừng xem việc test thành công với `stream()` là chứng minh collector đúng.** Ta cần test combiner **trực tiếp** trên những accumulator khác nhau.

## 6. Phép gộp đúng phải bảo toàn ý nghĩa phần dữ liệu

Gọi `fold(xs)` là trạng thái được tạo khi cộng dồn mọi phần tử của `xs` vào một accumulator mới. Với hai đoạn liên tiếp `xs` và `ys`, kết quả phải thỏa:

\[
finish(combine(fold(xs),fold(ys)))
\equiv finish(fold(xs\mathbin{+\!\!+}ys)).
\]

Ký hiệu \(\equiv\) nghĩa là **tương đương theo hợp đồng kết quả**; với `SaleSummary` bất biến, ta dùng `equals`.

Những trường hợp biên quan trọng:

\[
combine(emptyAcc,fold(xs))\equiv fold(xs)
\]

\[
combine(fold(xs),emptyAcc)\equiv fold(xs).
\]

Với ba đoạn:

\[
combine(combine(a,b),c)
\equiv combine(a,combine(b,c)).
\]

Đây là **tính kết hợp** của ý nghĩa gộp, không nhất thiết đòi mọi đối tượng accumulator có **cùng identity tham chiếu**. Nếu combiner mutate accumulator bên trái, ta phải tạo **các accumulator mới độc lập** khi kiểm hai cách đặt ngoặc.

## 7. Những luật cần thiết cho parallel reduction

Tư duy đại số giúp diễn giải điều kiện:

- **Phần tử đơn vị:** một accumulator rỗng không làm thay đổi kết quả.
- **Tính kết hợp:** có thể gộp các phần theo cây khác nhau mà giữ kết quả tương đương.
- **Tương thích accumulator–combiner:** gộp một singleton từ supplier tương đương accumulate trực tiếp phần tử ấy.
- **Không lộ state:** các nhánh không sửa container của nhau.
- **Tính nhất quán của finisher:** chuyển một accumulator tương đương thành cùng giá trị công bố.

Một cách viết yêu cầu tương thích:

\[
accumulate(a,t)
\equiv combine(a,accumulate(supplier(),t)).
\]

Hai vế mô tả **giá trị sau thao tác**, không nhất thiết cùng object; `accumulate` kiểu `BiConsumer<A,T>` nên bản thân nó trả `void`.

### Không đòi phép gộp giao hoán trừ khi hợp đồng không quan tâm thứ tự

**Kết hợp** khác **giao hoán**. Với phép nối danh sách:

~~~text
combine([A],[B]) = [A,B]
combine([B],[A]) = [B,A]
~~~

Hai thứ tự **khác nhau** nhưng việc nhóm:

~~~text
([A] ++ [B]) ++ [C] = [A] ++ ([B] ++ [C])
~~~

vẫn giữ kết quả. Nếu Collector quan tâm **encounter order**, combiner phải tôn trọng thứ tự các phần của nguồn khi được gọi.

## 8. Bất biến tách khỏi cách thực thi

Một pipeline functional đẹp có thể dùng một **accumulator mutable cục bộ**:

~~~java
final class CounterBox {
    long count;

    void addOne() {
        count = Math.addExact(count, 1L);
    }
}
~~~

Điều này không tự vi phạm mô hình hàm khi:

1. Mỗi nhánh nhận một `CounterBox` **mới** từ supplier.
2. Accumulator chỉ biến đổi container mà nó sở hữu.
3. Combiner ghép dữ liệu các nhánh theo quy tắc chính xác.
4. Caller chỉ nhận **giá trị kết quả** do finisher tạo, không nắm giữ box mutable.

Đây là mẫu **mutation cục bộ được bao kín**; nó khác với việc mapper ghi vào một `ArrayList` global hoặc nhiều luồng cùng mutate một box bất kỳ.

## 9. Thiết kế kiểu kết quả bất biến

Trong bài thực hành, kết quả nên có **cấu trúc cụ thể** thay vì một `Map<String,Object>`:

~~~java
import java.math.BigInteger;
import java.util.OptionalLong;

record SaleSummary(
    long rows,
    long accepted,
    long rejected,
    BigInteger acceptedCents,
    OptionalLong minAcceptedCents,
    OptionalLong maxAcceptedCents
) {}
~~~

Lợi ích:

- Compiler biết `acceptedCents` là `BigInteger`, không phải chuỗi hoặc `Object`.
- `OptionalLong.empty()` diễn đạt **không có min/max** khi rỗng.
- `record` tạo so sánh giá trị theo các component, thuận tiện cho test phân hoạch.
- Kiểu kết quả không chứa tham chiếu tới accumulator mutable nội bộ.

**Lưu ý:** record là **bất biến nông**, không đóng băng mutable object bên trong. Ở đây `BigInteger` và `OptionalLong` là các kiểu bất biến nên dễ dùng an toàn hơn một field `ArrayList`.

## 10. Quy tắc xử lý giá trị biên

Tổng `long` của hai giá trị dương có thể tràn:

~~~java
long x = Long.MAX_VALUE;
long y = 1L;
long wrong = x + y; // Long.MIN_VALUE do tràn theo Java.
~~~

Nếu dùng `long sum`, một collector thống kê tiền có thể tạo giá trị sai. Vì thế:

~~~java
BigInteger sum = BigInteger.ZERO;
sum = sum.add(BigInteger.valueOf(x));
sum = sum.add(BigInteger.valueOf(y));
~~~

Ta **không** tự động tuyên bố toàn bộ Collector chính xác vô hạn:

- `rows`/`accepted`/`rejected` vẫn là `long`; bài dùng `Math.addExact` và giả định số bản ghi **không vượt `Long.MAX_VALUE`**.
- `BigInteger` bảo vệ **tổng tiền** khỏi tràn.
- Min/max là `long` vì mỗi `Sale.cents` có kiểu `long`.
- Không tính trung bình bằng `double` trong Collector này, tránh kết quả phụ thuộc thứ tự làm tròn.

Như vậy ta làm rõ **miền và giới hạn kiểu dữ liệu** trước khi phát biểu tính kết hợp.

## 11. Định nghĩa accumulator và invariant nội bộ

Ta sẽ dùng container có các trường:

~~~java
long rows;
long accepted;
long rejected;
BigInteger sum = BigInteger.ZERO;
boolean hasAccepted;
long min;
long max;
~~~

**Invariant nội bộ:**

\[
rows=accepted+rejected.
\]

`hasAccepted == false` có nghĩa chưa có giá trị min/max hợp lệ; lúc ấy nội dung hai field `min`/`max` chưa có ý nghĩa. Khi `hasAccepted == true`, chúng là min/max của **mọi đơn hợp lệ đã tích lũy**.

Một accumulator có thể là trạng thái **tạm** nhưng phải luôn nhất quán sau mỗi thao tác `add` hoặc `merge` thành công.

### Vì sao dùng cờ boolean thay vì sentinel?

Giá trị `Long.MAX_VALUE` và `Long.MIN_VALUE` có thể xuất hiện trong input; nếu dùng một sentinel để biểu diễn «chưa có min», có thể trộn dữ liệu thật với trạng thái rỗng. `hasAccepted` diễn đạt chính xác hơn và không phụ thuộc một giá trị đặc biệt của `long`.

## 12. Trách nhiệm của từng thao tác accumulator

**Supplier:** tạo `new Acc()` với `rows=accepted=rejected=0`, `sum=0`, `hasAccepted=false`.

**Accumulator:** nhận `Sale`, tăng `rows`; nếu đạt điều kiện thì tăng `accepted`, cộng tiền và cập nhật min/max; nếu không thì tăng `rejected`.

**Combiner:** thêm số lượng và tổng tiền của `right` vào `left`, cập nhật min/max, trả `left`. Không sửa `right` và không giữ reference `right` bên trong kết quả.

**Finisher:** tạo `SaleSummary` bất biến, chuyển `hasAccepted` thành hai `OptionalLong`.

**Characteristics:** mặc định không khai báo cờ đặc biệt. Bộ kết quả thống kê này không phụ thuộc thứ tự input, nhưng ta sẽ chỉ thảo luận `UNORDERED` **sau khi kiểm luật**.

## 13. Mã hoàn chỉnh: CustomCollectorLab

Đây là **ví dụ độc lập, có thể đặt vào tệp `CustomCollectorLab.java` trong một dự án Java 17+**. Bài không yêu cầu người học tạo tệp ấy trong workspace hiện tại; mã trình bày để học và tự thử.

~~~java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.OptionalLong;
import java.util.stream.Collector;

public final class CustomCollectorLab {
    private CustomCollectorLab() {}

    record Sale(String id, long cents, boolean approved) {
        Sale {
            Objects.requireNonNull(id, "id");
        }
    }

    record SaleSummary(
        long rows,
        long accepted,
        long rejected,
        BigInteger acceptedCents,
        OptionalLong minAcceptedCents,
        OptionalLong maxAcceptedCents
    ) {}

    static boolean eligible(Sale sale) {
        return sale.approved()
            && sale.cents() > 0
            && !sale.id().isBlank();
    }

    static final class Acc {
        private long rows;
        private long accepted;
        private long rejected;
        private BigInteger sum = BigInteger.ZERO;
        private boolean hasAccepted;
        private long min;
        private long max;

        void add(Sale sale) {
            Objects.requireNonNull(sale, "sale");
            rows = Math.addExact(rows, 1L);

            if (eligible(sale)) {
                accepted = Math.addExact(accepted, 1L);
                sum = sum.add(BigInteger.valueOf(sale.cents()));
                if (!hasAccepted) {
                    min = sale.cents();
                    max = sale.cents();
                    hasAccepted = true;
                } else {
                    min = Math.min(min, sale.cents());
                    max = Math.max(max, sale.cents());
                }
            } else {
                rejected = Math.addExact(rejected, 1L);
            }
        }

        Acc merge(Acc other) {
            Objects.requireNonNull(other, "other");
            if (this == other) {
                throw new IllegalArgumentException(
                    "Cannot combine the same accumulator instance"
                );
            }

            rows = Math.addExact(rows, other.rows);
            accepted = Math.addExact(accepted, other.accepted);
            rejected = Math.addExact(rejected, other.rejected);
            sum = sum.add(other.sum);

            if (other.hasAccepted) {
                if (!hasAccepted) {
                    min = other.min;
                    max = other.max;
                    hasAccepted = true;
                } else {
                    min = Math.min(min, other.min);
                    max = Math.max(max, other.max);
                }
            }

            return this;
        }

        SaleSummary finish() {
            return new SaleSummary(
                rows,
                accepted,
                rejected,
                sum,
                hasAccepted
                    ? OptionalLong.of(min)
                    : OptionalLong.empty(),
                hasAccepted
                    ? OptionalLong.of(max)
                    : OptionalLong.empty()
            );
        }
    }

    static Collector<Sale, Acc, SaleSummary> summaryCollector() {
        return Collector.of(
            Acc::new,
            Acc::add,
            Acc::merge,
            Acc::finish
        );
    }

    static SaleSummary summarize(List<Sale> rows) {
        return rows.stream().collect(summaryCollector());
    }

    public static void main(String[] args) {
        List<Sale> rows = List.of(
            new Sale("A", 1_200, true),
            new Sale("B", 3_000, true),
            new Sale("C", -100, true),
            new Sale("D", 5_000, false),
            new Sale(" ", 900, true),
            new Sale("E", 200, true)
        );

        System.out.println(summarize(rows));
        System.out.println(
            rows.parallelStream().collect(summaryCollector())
        );
    }
}
~~~

### Phân tích chữ ký thực tế

Trong `Collector.of`:

- `Acc::new` là supplier `Supplier<Acc>`.
- `Acc::add` tương đương `(acc,sale) -> acc.add(sale)`, kiểu `BiConsumer<Acc,Sale>`.
- `Acc::merge` tương đương `(left,right) -> left.merge(right)`, kiểu `BinaryOperator<Acc>`.
- `Acc::finish` là `Function<Acc,SaleSummary>`.

`Collector<Sale,Acc,SaleSummary>` thể hiện **hai kiểu không trùng nhau** cho container trung gian và kết quả cuối. Do đó, ta **không** dùng `IDENTITY_FINISH`.

## 14. Kết quả mẫu và kiểm invariant

Kết quả tương đương:

~~~text
SaleSummary[
  rows=6,
  accepted=3,
  rejected=3,
  acceptedCents=4400,
  minAcceptedCents=OptionalLong[200],
  maxAcceptedCents=OptionalLong[3000]
]
~~~

Định dạng chính xác một dòng do `record.toString()` quyết định; ở đây ta xuống dòng để dễ đọc.

Đặt phương thức sau **trong `CustomCollectorLab`** để kiểm invariant:

~~~java
static void assertValidSummary(SaleSummary summary) {
    if (summary.rows() != Math.addExact(
            summary.accepted(), summary.rejected())) {
        throw new AssertionError("count invariant failed");
    }
    if (summary.accepted() == 0) {
        if (summary.acceptedCents().signum() != 0
                || summary.minAcceptedCents().isPresent()
                || summary.maxAcceptedCents().isPresent()) {
            throw new AssertionError("empty summary invariant failed");
        }
    } else {
        if (summary.acceptedCents().signum() <= 0
                || summary.minAcceptedCents().isEmpty()
                || summary.maxAcceptedCents().isEmpty()
                || summary.minAcceptedCents().getAsLong()
                   > summary.maxAcceptedCents().getAsLong()) {
            throw new AssertionError("nonempty summary invariant failed");
        }
    }
}
~~~

**Cẩn trọng:** một bản tổng hợp sai có thể **vẫn thỏa invariant** (ví dụ luôn trả rỗng). Vì vậy, ngoài invariant cần so với **kết quả kỳ vọng từ bài toán** hoặc một **reference model** độc lập.

## 15. Vì sao state mutable ở đây vẫn có thể an toàn?

Lời gọi:

~~~java
List<Sale> rows = List.of(
    new Sale("A", 100, true),
    new Sale("B", 200, true)
);

SaleSummary result = rows.parallelStream()
    .collect(CustomCollectorLab.summaryCollector());
~~~

**Không có shared `Acc` do mã ứng dụng tự tạo**. Với Collector **không khai báo `CONCURRENT`**, cơ chế reduction dùng các container tích lũy độc lập để tránh việc nhiều tác vụ cùng mutate một container không an toàn; chúng được gộp lại theo combiner.

**Không đúng** khi từ đó suy rằng mọi collector custom đều thread-safe hay một instance `Acc` có thể an toàn cho nhiều thread cùng gọi `add`. `Acc` ở đây **không thread-safe**; sự an toàn dựa trên giao thức ownership và characteristics của `collect`.

### Bên ngoài chỉ nhìn thấy giá trị bất biến

`SaleSummary` dùng primitive, `BigInteger` và `OptionalLong`, nên caller không có reference để sửa `Acc`. Đây là ranh giới quan trọng giữa **mutation cục bộ có kiểm soát** và **side effect ra trạng thái chia sẻ**.

## 16. Việc đầu tiên sau khi viết Collector: kiểm dữ liệu rỗng

Một nguồn rỗng phải cho phần tử đơn vị:

~~~java
// Đặt trong CustomCollectorLab.
static void testEmpty() {
    SaleSummary empty = summarize(List.of());

    SaleSummary expected = new SaleSummary(
        0L, 0L, 0L,
        BigInteger.ZERO,
        OptionalLong.empty(),
        OptionalLong.empty()
    );

    if (!expected.equals(empty)) {
        throw new AssertionError(
            "empty: expected=" + expected + ", actual=" + empty
        );
    }
}
~~~

Các lỗi thường lộ ở case rỗng:

- Finisher gọi `min` với giả định luôn có phần tử.
- Supplier tạo counter bằng `1` thay vì `0`.
- Combiner thêm sai một đơn khi ghép container rỗng.
- `OptionalLong` được tạo bằng sentinel không hợp lệ.

**Dữ liệu rỗng không phải trường hợp phụ:** nó là thành phần trung tâm của luật identity trong phép gộp.

## 17. Kiểm đúng một phần tử

Với đơn hợp lệ:

~~~java
static void testSingletonAccepted() {
    SaleSummary actual = summarize(List.of(
        new Sale("A", Long.MAX_VALUE, true)
    ));

    if (actual.rows() != 1
            || actual.accepted() != 1
            || actual.rejected() != 0
            || !actual.acceptedCents()
                .equals(BigInteger.valueOf(Long.MAX_VALUE))
            || actual.minAcceptedCents().orElseThrow()
                != Long.MAX_VALUE
            || actual.maxAcceptedCents().orElseThrow()
                != Long.MAX_VALUE) {
        throw new AssertionError("singleton accepted");
    }
}
~~~

Với đơn bị từ chối:

~~~java
static void testSingletonRejected() {
    SaleSummary actual = summarize(List.of(
        new Sale("B", 0, true)
    ));

    if (actual.rows() != 1
            || actual.accepted() != 0
            || actual.rejected() != 1
            || actual.acceptedCents().signum() != 0
            || actual.minAcceptedCents().isPresent()) {
        throw new AssertionError("singleton rejected");
    }
}
~~~

Ở đây ta kiểm cả min/max, tổng tiền và số lượng, không chỉ một trường. Đây là cơ sở trước khi kiểm các phân hoạch phức tạp hơn.

## 18. Tạo một reference model độc lập

Nếu kết quả mong đợi được tính bằng chính `Acc.add` rồi so với `Collector.of(Acc::add)`, hai phía có thể **cùng sai**. Ta cần một **bản tham chiếu dễ hiểu**, ưu tiên dùng các API tổng hợp có sẵn.

Đặt phương thức sau **trong `CustomCollectorLab`**:

~~~java
static SaleSummary referenceModel(List<Sale> rows) {
    List<Sale> acceptedRows = rows.stream()
        .filter(sale ->
            sale.approved()
                && sale.cents() > 0
                && !sale.id().isBlank()
        )
        .toList();

    BigInteger sum = acceptedRows.stream()
        .map(sale -> BigInteger.valueOf(sale.cents()))
        .reduce(BigInteger.ZERO, BigInteger::add);

    OptionalLong min = acceptedRows.stream()
        .mapToLong(Sale::cents)
        .min();

    OptionalLong max = acceptedRows.stream()
        .mapToLong(Sale::cents)
        .max();

    return new SaleSummary(
        rows.size(),
        acceptedRows.size(),
        rows.size() - acceptedRows.size(),
        sum, min, max
    );
}
~~~

Đây là một oracle ở mức bài tập: mô hình dựa trên **lọc các dòng đã duyệt, rút trích tiền, rồi sử dụng các phép tổng hợp built-in**. Nó không dùng `Acc` hoặc `merge`, nên giúp bắt lỗi ở combiner và cấu trúc accumulator.

**Giới hạn của tính độc lập:** model vẫn dùng cùng **quy tắc nghiệp vụ** (và vì thế có thể chia sẻ một lỗi trong cách hiểu quy tắc). Bảng kết quả mẫu và các test trường hợp biên là nguồn đối chiếu bổ sung.

## 19. Hàm so sánh kết quả có thông báo chi tiết

~~~java
static void assertSame(
    SaleSummary expected,
    SaleSummary actual,
    String context
) {
    if (!expected.equals(actual)) {
        throw new AssertionError(
            context
            + "\nexpected: " + expected
            + "\nactual:   " + actual
        );
    }
    assertValidSummary(actual);
}
~~~

Với `record SaleSummary`, `equals` kiểm từng component; `BigInteger` và `OptionalLong` có ngữ nghĩa equality theo giá trị, nên test không phải tự so từng field.

**Mẹo gỡ lỗi:** `context` nên chứa **seed, trial, điểm cắt, cây phân hoạch** hoặc input đã sinh, để từ một assertion failure ta biết **cách tái hiện** chứ không chỉ thấy «expected != actual».

## 20. Kiểm hai phần ở mọi điểm cắt

Với danh sách \(xs\) độ dài \(n\), có **\(n+1\)** điểm cắt:

~~~text
[]          | [A, B, C]
[A]         | [B, C]
[A, B]      | [C]
[A, B, C]   | []
~~~

Hai trường hợp **một bên rỗng** là cách kiểm phần tử đơn vị trực tiếp.

Đặt trong `CustomCollectorLab`:

~~~java
static Acc fold(List<Sale> rows) {
    Acc acc = new Acc();
    for (Sale sale : rows) {
        acc.add(sale);
    }
    return acc;
}

static void testEveryTwoWayCut(List<Sale> rows) {
    SaleSummary expected = referenceModel(rows);

    for (int cut = 0; cut <= rows.size(); cut++) {
        Acc left = fold(rows.subList(0, cut));
        Acc right = fold(rows.subList(cut, rows.size()));

        SaleSummary actual = left.merge(right).finish();

        assertSame(
            expected,
            actual,
            "two-way cut=" + cut + ", rows=" + rows
        );
    }
}
~~~

Điểm thiết kế quan trọng:

- `fold` **tạo một `Acc` mới** mỗi lần.
- Hai nửa không dùng chung container.
- `subList` dùng để đọc phân đoạn, không sửa nguồn.
- `merge` có thể mutate `left`; sau khi merge, không dùng `left` như thể nó còn chứa kết quả **trước merge**.
- Test so với `referenceModel(rows)` của **toàn bộ danh sách**, không so với kết quả mà combiner tự tuyên bố đúng.

**Ví dụ:** Với list sáu phần tử, test kiểm cả bảy điểm cắt. Nếu combiner bỏ qua `right`, trường hợp `cut=0` hoặc các điểm cắt khác sẽ thất bại.

## 21. Kiểm hai phía rỗng riêng biệt

Ngoài test tổng quát, kiểm tường minh hai đẳng thức:

~~~java
static void testIdentity(List<Sale> rows) {
    SaleSummary expected = referenceModel(rows);

    SaleSummary emptyThenData = new Acc()
        .merge(fold(rows))
        .finish();

    SaleSummary dataThenEmpty = fold(rows)
        .merge(new Acc())
        .finish();

    assertSame(expected, emptyThenData, "empty + data");
    assertSame(expected, dataThenEmpty, "data + empty");
}
~~~

Khi một bên không có đơn hợp lệ, `hasAccepted` vẫn phải cập nhật đúng từ bên còn lại. Kiểm đặc biệt:

~~~java
static void testRejectedOnlyThenAccepted() {
    List<Sale> rejectedOnly = List.of(
        new Sale("R", -1, true),
        new Sale("Q", 100, false)
    );
    List<Sale> acceptedOnly = List.of(
        new Sale("A", Long.MAX_VALUE, true)
    );

    Acc left = fold(rejectedOnly);
    Acc right = fold(acceptedOnly);
    SaleSummary combined = left.merge(right).finish();

    List<Sale> all = new java.util.ArrayList<>(rejectedOnly);
    all.addAll(acceptedOnly);
    assertSame(referenceModel(all), combined, "rejected + accepted");
}
~~~

Nếu combiner chỉ xét min/max khi `left.hasAccepted == true`, test này sẽ cho thấy sai lệch ngay.

### Kiểm tương thích giữa add và merge

Một luật riêng cần kiểm: **thêm một phần tử trực tiếp** phải tương đương **gộp accumulator với một singleton**. Đặt trong `CustomCollectorLab`:

~~~java
static void testAddMergeCompatibility(List<Sale> rows) {
    for (int i = 0; i < rows.size(); i++) {
        List<Sale> prefix = rows.subList(0, i);
        Sale next = rows.get(i);

        Acc direct = fold(prefix);
        direct.add(next);

        Acc split = fold(prefix);
        split.merge(fold(List.of(next)));

        assertSame(
            direct.finish(),
            split.finish(),
            "add/merge compatibility, index=" + i
        );
    }
}
~~~

Luật này tập trung vào **sự nhất quán giữa hai cách xử lý một phần tử**. Nó không thay thế reference model: nếu `add` và `merge` cùng mắc một lỗi giống nhau, một phép so riêng như thế vẫn có thể xanh.

## 22. Kiểm mọi cách chia thành ba phần liên tiếp

Với \(0\le i\le j\le n\), ta có:

~~~text
A = rows[0 .. i)
B = rows[i .. j)
C = rows[j .. n)
~~~

Chia ba phần kiểm **cách đặt ngoặc**:

\[
(A\oplus B)\oplus C
\equiv A\oplus(B\oplus C)
\equiv A\mathbin{+\!\!+}B\mathbin{+\!\!+}C.
\]

Đặt trong `CustomCollectorLab`:

~~~java
static void testEveryThreeWaySplit(List<Sale> rows) {
    SaleSummary expected = referenceModel(rows);
    int n = rows.size();

    for (int i = 0; i <= n; i++) {
        for (int j = i; j <= n; j++) {
            List<Sale> a = rows.subList(0, i);
            List<Sale> b = rows.subList(i, j);
            List<Sale> c = rows.subList(j, n);

            // Ba accumulator được tạo mới ở mỗi phép tính.
            SaleSummary leftAssociative = fold(a)
                .merge(fold(b))
                .merge(fold(c))
                .finish();

            SaleSummary rightAssociative = fold(a)
                .merge(fold(b).merge(fold(c)))
                .finish();

            String context =
                "three-way i=" + i + ", j=" + j + ", rows=" + rows;

            assertSame(expected, leftAssociative, context + " left");
            assertSame(expected, rightAssociative, context + " right");
        }
    }
}
~~~

**Đừng viết:**

~~~java
// Phản mẫu test mutable:
// Acc a = fold(partA);
// Acc b = fold(partB);
// Acc c = fold(partC);
//
// Acc left = a.merge(b).merge(c);
// Acc right = a.merge(b.merge(c));
//
// 'a' và 'b' đã bị mutate, nên phép kiểm thứ hai
// không còn bắt đầu từ các trạng thái gốc độc lập.
~~~

Với `n` phần tử, số cặp `(i,j)` khoảng \(O(n^2)\). Dùng tất cả cách chia ba cho **dữ liệu nhỏ**; với dữ liệu lớn, sinh một tập mẫu điểm cắt sẽ hợp lý hơn.

## 23. Phân hoạch không chỉ là «cắt đôi ở giữa»

Một bài kiểm quá hẹp:

~~~java
int middle = rows.size() / 2;
Acc combined = fold(rows.subList(0, middle))
    .merge(fold(rows.subList(middle, rows.size())));
~~~

cho thấy đúng **một** cách chia. Nếu một nửa chứa toàn bản ghi bị từ chối hoặc `min` nằm ở nhánh phải, nhiều lỗi chỉ lộ ở điểm cắt khác.

Các điểm cần nhắm:

- Cắt tại đầu và cuối (một bên rỗng).
- Cắt ngay trước/sau bản ghi hợp lệ đầu tiên.
- Cắt giữa các giá trị cực trị.
- Cắt sao cho một nhánh chỉ có bản ghi bị từ chối.
- Cắt sao cho nhánh trái có min còn nhánh phải có max.
- Cắt nơi bản ghi bị lặp ID hoặc lặp giá trị tiền.

**Mục tiêu của test phân hoạch** là tạo nhiều hình dạng **trạng thái tạm**, không chỉ thử nhiều dòng đầu vào khác nhau.

## 24. Kiểm cây gộp ngẫu nhiên bằng seed

Với nhiều phần, runtime có thể gộp theo cây khác nhau:

~~~text
       ((A+B) + (C+D))

       (((A+B)+C)+D)

       (A+(B+(C+D)))
~~~

Ta có thể dựng các cây ngẫu nhiên nhưng **tái lập được** từ seed. Đặt trong `CustomCollectorLab`:

~~~java
static Acc foldAsRandomTree(
    List<Sale> rows,
    int start,
    int end,
    java.util.SplittableRandom random
) {
    int length = end - start;
    if (length <= 1) {
        return fold(rows.subList(start, end));
    }

    int cut = random.nextInt(start + 1, end);

    Acc left = foldAsRandomTree(
        rows, start, cut, random.split()
    );
    Acc right = foldAsRandomTree(
        rows, cut, end, random.split()
    );

    return left.merge(right);
}
~~~

**Giải thích:**

- `start` và `end` là khoảng nửa mở `[start,end)`.
- Với độ dài 0/1, dùng `fold` tạo state mới từ phân đoạn.
- Với độ dài lớn hơn 1, chọn điểm cắt hợp lệ giữa hai đầu.
- Hai nhánh dùng các generator tách từ `random.split()`, giúp tạo nhiều cấu trúc gộp có thể replay.
- Gộp bằng `merge` theo **thứ tự trái trước, phải sau**.

Không dùng `Collections.shuffle` trên cùng nguồn trong bước này, vì ta đang kiểm **thay cây gộp mà giữ nguyên encounter order**. Kiểm thay thứ tự là một property **khác**.

## 25. Dữ liệu ngẫu nhiên nhưng có nhiều giá trị biên

Sinh 0–40 bản ghi với các nhóm:

- `0`, `-1` và số tiền âm.
- `Long.MIN_VALUE`, `Long.MAX_VALUE`.
- Các số tiền dương/âm nhỏ trong khoảng hữu hạn.
- ID rỗng chỉ chứa khoảng trắng.
- Cờ duyệt `true/false`.
- Một số ID trùng để kiểm Collector không vô tình sử dụng `distinct`.

Đặt trong `CustomCollectorLab`:

~~~java
static List<Sale> randomSales(
    java.util.SplittableRandom random,
    int size
) {
    List<Sale> rows = new java.util.ArrayList<>();
    for (int i = 0; i < size; i++) {
        int kind = random.nextInt(8);
        long cents = switch (kind) {
            case 0 -> 0L;
            case 1 -> -1L;
            case 2 -> Long.MIN_VALUE;
            case 3 -> Long.MAX_VALUE;
            default -> random.nextLong(-100_000L, 100_001L);
        };

        String id = random.nextInt(6) == 0
            ? " "
            : "SALE-" + random.nextInt(4);

        rows.add(new Sale(id, cents, random.nextBoolean()));
    }
    return List.copyOf(rows);
}
~~~

`Long.MIN_VALUE` sẽ bị từ chối vì không dương. `Long.MAX_VALUE` là một đơn hợp lệ khi `approved` và ID hợp lệ, giúp phát hiện tổng tiền bị overflow nếu ai đó đổi `BigInteger` thành `long`.

Generator này **không phải phân phối dữ liệu production**; nó cố tình nhấn mạnh **giá trị biên**, nhằm tìm lỗi tốt hơn so với chỉ sinh số ngẫu nhiên dương.

## 26. Vòng kiểm toàn diện có thể tái lập

Đặt trong `CustomCollectorLab`:

~~~java
static void randomizedPartitionTests() {
    long seed = 20261207L;
    java.util.SplittableRandom random =
        new java.util.SplittableRandom(seed);

    for (int trial = 0; trial < 400; trial++) {
        List<Sale> rows = randomSales(
            random,
            random.nextInt(0, 41)
        );
        SaleSummary expected = referenceModel(rows);
        String context = "seed=" + seed
            + ", trial=" + trial
            + ", rows=" + rows;

        assertSame(expected, summarize(rows), context + " sequential");

        SaleSummary parallel = rows.parallelStream()
            .collect(summaryCollector());
        assertSame(expected, parallel, context + " parallel");

        testEveryTwoWayCut(rows);
        testIdentity(rows);
        testAddMergeCompatibility(rows);
        testReverseOrder(rows);

        // Mọi cặp điểm cắt chỉ cho những danh sách nhỏ.
        if (rows.size() <= 8) {
            testEveryThreeWaySplit(rows);
        }

        for (int tree = 0; tree < 12; tree++) {
            SaleSummary actual = foldAsRandomTree(
                rows, 0, rows.size(), random.split()
            ).finish();
            assertSame(
                expected,
                actual,
                context + ", tree=" + tree
            );
        }
    }
}
~~~

Vòng này kiểm kết quả bằng nhiều cách **tạo và ghép các container**:

1. Thu thập tuần tự.
2. Thu thập song song.
3. Mọi điểm chia hai phần.
4. Phần tử đơn vị trái và phải.
5. Mọi điểm chia ba phần trên danh sách nhỏ.
6. Mười hai cây gộp ngẫu nhiên cho mỗi danh sách.

**Seed và input được ghi trong thông báo** giúp phát triển regression test khi tìm phản ví dụ. Test hữu hạn **không chứng minh** mọi bộ dữ liệu đều đúng; nó giúp tìm phản ví dụ cho một luật thiết kế có cơ sở đại số.

## 27. Kiểm supplier thật sự tạo state độc lập

Một sai lầm nghiêm trọng:

~~~java
// KHÔNG NÊN:
// Acc shared = new Acc();
// Supplier<Acc> supplier = () -> shared;
~~~

Như vậy, những phân đoạn khác nhau nhận **cùng accumulator**. Khi merge, các counter đã bị cộng vào nhau nhiều lần hoặc xảy ra data race.

Kiểm:

~~~java
static void testSupplierFreshness() {
    Collector<Sale, Acc, SaleSummary> collector =
        summaryCollector();

    Acc first = collector.supplier().get();
    Acc second = collector.supplier().get();

    if (first == second) {
        throw new AssertionError(
            "Supplier returned the same mutable accumulator"
        );
    }

    first.add(new Sale("A", 100, true));

    if (second.finish().rows() != 0) {
        throw new AssertionError(
            "Second accumulator was mutated through aliasing"
        );
    }
}
~~~

**Mục tiêu:** kiểm không chỉ số tham chiếu khác nhau mà còn xác nhận mutation trên container thứ nhất không ảnh hưởng container thứ hai.

## 28. Combiner không được phá hủy phía phải

Trong mẫu của bài, `merge` **mutate trái** và **đọc phải**. Ta không cần yêu cầu mọi combiner trên đời đều có hợp đồng giữ nguyên phía phải, nhưng đây là một **quy ước implementation** giúp việc gộp dễ suy luận và tránh side effect chéo.

~~~java
static void testRightSideUnchanged() {
    Acc left = fold(List.of(new Sale("A", 100, true)));
    Acc right = fold(List.of(new Sale("B", 200, true)));

    SaleSummary rightBefore = right.finish();
    SaleSummary combined = left.merge(right).finish();
    SaleSummary rightAfter = right.finish();

    assertSame(rightBefore, rightAfter, "right side after merge");
    if (!combined.acceptedCents().equals(BigInteger.valueOf(300))) {
        throw new AssertionError("incorrect merged sum");
    }
}
~~~

Tại sao điều này quan trọng? Nếu combiner vừa mutate trái vừa **xóa dữ liệu của phải**, một caller thử gộp nhiều nhánh, hay test kiểm parenthesization mà tái sử dụng state, có thể thấy kết quả phụ thuộc thứ tự kiểm thử.

**Đồng thời:** không có lý do để gọi `merge(left,right)` từ nhiều luồng trên cùng `left`; collector không được khai báo concurrent.

## 29. Phản ví dụ 1: combiner bỏ qua một trường

Giả sử sửa:

~~~java
// SAI, minh họa riêng:
// Acc mergeBroken(Acc other) {
//     rows = Math.addExact(rows, other.rows);
//     accepted = Math.addExact(accepted, other.accepted);
//     rejected = Math.addExact(rejected, other.rejected);
//     // Quên: sum = sum.add(other.sum);
//     // Quên cập nhật min/max của other.
//     return this;
// }
~~~

Một Stream tuần tự có thể chỉ gọi `add`, nên mọi trường đều đúng. Nhưng với:

~~~text
left  = fold([Sale(A,100,true)])
right = fold([Sale(B,200,true)])
~~~

Kết quả đúng là:

~~~text
rows=2, accepted=2, acceptedCents=300,
min=100, max=200
~~~

Combiner sai có thể trả `acceptedCents=100` và `max=100` dù count đúng. **Test chỉ kiểm count sẽ bỏ lỡ lỗi.**

## 30. Phản ví dụ 2: combiner dùng phép trừ

~~~java
// SAI về đại số:
// sum = sum.subtract(other.sum);
~~~

Phép trừ không có identity/tính kết hợp phù hợp cho tổng hợp này:

\[
(a-b)-c \ne a-(b-c)
\]

với nhiều bộ giá trị. Ví dụ:

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

Nếu phân đoạn được gộp thành những cây khác nhau, kết quả khác nhau. Đây là lỗi **luật gộp**, không chỉ lỗi «song song hóa khó dự đoán».

## 31. Phản ví dụ 3: trung bình cộng trực tiếp

Một ý tưởng sai:

~~~java
// SAI nếu hai nhánh có số lượng phần tử khác nhau:
// avg = (leftAvg + rightAvg) / 2.0;
~~~

Giả sử:

~~~text
Nhánh A: 1 phần tử [100]         -> avg = 100
Nhánh B: 3 phần tử [10,10,10]    -> avg = 10
Trung bình thực: (100+10+10+10)/4 = 32.5
Trung bình hai avg: (100+10)/2 = 55   # SAI
~~~

Khi cần trung bình, giữ **cặp `(sum,count)`** ở accumulator, gộp tổng và số lượng, rồi chỉ chia trong finisher:

\[
average = \frac{sum}{count},\qquad count>0.
\]

Với tiền hoặc dữ liệu đòi chính xác, dùng kiểu số và chính sách làm tròn rõ ràng, chẳng hạn `BigDecimal.divide(..., scale, RoundingMode)`. Không lấy `double` làm phép gộp bắt buộc phải kết hợp **bit-for-bit** trên mọi đầu vào.

## 32. Phản ví dụ 4: dùng phép cộng double như đại số chính xác

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
~~~

Phép cộng `double` không **kết hợp chính xác** do làm tròn IEEE 754. Một collector dùng `double` cho tổng có thể cho kết quả nhỏ khác nhau theo cách phân hoạch.

Có ba hướng xử lý:

- Chọn **mô hình số chính xác hơn** nếu nghiệp vụ cần nhất quán nghiêm ngặt, như `BigInteger` cho tiền tính bằng đơn vị nhỏ nhất.
- Đặt **dung sai số** theo yêu cầu khoa học/đo lường, và kiểm tính tương đương trong dung sai.
- Dùng thuật toán cộng số thực có độ ổn định số học tốt hơn, đồng thời chấp nhận rằng thứ tự cộng có thể ảnh hưởng các bit kết quả.

**Không được tuyên bố `double` sai:** nó có ngữ nghĩa riêng; điều sai là viết property yêu cầu phép cộng floating-point là phép cộng số thực toán học.

## 33. Kiểm tính độc lập với thứ tự dữ liệu

Với `SaleSummary`, thứ tự đơn hàng **không ảnh hưởng** count, sum, min/max. Ta có thể thêm một property mạnh hơn:

~~~java
static void testReverseOrder(List<Sale> rows) {
    List<Sale> reversed = new java.util.ArrayList<>(rows);
    java.util.Collections.reverse(reversed);

    assertSame(
        summarize(rows),
        summarize(reversed),
        "reverse input order"
    );
}
~~~

**Đây là property của bài toán thống kê**, không phải yêu cầu chung cho mọi Collector. Với Collector tạo danh sách theo thứ tự, `collect([A,B])` khác `collect([B,A])` là hành vi hoàn toàn đúng.

Đừng đánh đồng:

- **Kết hợp:** thay đổi cách đặt ngoặc gộp các phần **nhưng giữ thứ tự**.
- **Giao hoán/không quan tâm thứ tự:** đổi vị trí các phần hoặc phần tử mà vẫn phải có kết quả tương đương.

## 34. Kiểm không thay đổi nguồn

Collector không được tự sửa `List<Sale>` nguồn theo cách khiến các bước khác nhìn thấy dữ liệu thay đổi:

~~~java
static void testInputUnchanged(List<Sale> rows) {
    List<Sale> before = List.copyOf(rows);

    summarize(rows);
    rows.parallelStream().collect(summaryCollector());

    if (!rows.equals(before)) {
        throw new AssertionError("source was mutated");
    }
}
~~~

Test này có ý nghĩa trong bài vì `Sale` là record chỉ chứa `String`, `long`, `boolean` (giá trị ổn định theo hợp đồng), và list được kiểm không đổi cấu trúc. Với các phần tử mutable lồng nhau, `List.copyOf` là **snapshot nông**, không đủ phát hiện thay đổi thuộc tính bên trong.

**Bài học về purity:** mutation của `Acc` là cục bộ và được cho phép theo Collector contract; mutation của `rows` hoặc object của người gọi **không được phép** nếu ta đã hứa nguồn chỉ đọc.

## 35. Ba Collector.Characteristics

Java cung cấp ba characteristic quan trọng:

| Characteristic | Ý nghĩa hợp đồng | Collector của bài |
|---|---|---|
| `IDENTITY_FINISH` | Container trung gian có thể được dùng như kết quả mà không cần biến đổi finisher thực chất | **Không**: `Acc` và `SaleSummary` khác kiểu |
| `UNORDERED` | Kết quả không yêu cầu giữ encounter order của các phần tử | **Có thể** dùng, vì count/sum/min/max không phụ thuộc thứ tự |
| `CONCURRENT` | Accumulator hỗ trợ nhiều thread tích lũy **đồng thời trên cùng một container** | **Không**: `Acc.add` sửa field không đồng bộ |

Khi khai báo:

~~~java
static Collector<Sale, Acc, SaleSummary> unorderedSummaryCollector() {
    return Collector.of(
        Acc::new,
        Acc::add,
        Acc::merge,
        Acc::finish,
        Collector.Characteristics.UNORDERED
    );
}
~~~

Lựa chọn `UNORDERED` chỉ phù hợp **vì bài toán thống kê này không giữ thứ tự**. Nó không có nghĩa Collector sẽ sắp xếp hoặc xáo trộn dữ liệu. Đó là **một tuyên bố hợp đồng** rằng thứ tự gặp phần tử không có ý nghĩa với kết quả.

### Đừng dùng UNORDERED theo thói quen

Ví dụ collector xuất `List<String>` từ sự kiện theo thứ tự:

~~~text
input:  [A, B, C]
result: [A, B, C]
~~~

Nếu hợp đồng đòi giữ thứ tự, **không khai báo `UNORDERED`**. Test hoán vị nguồn phải được dùng theo đúng ngữ nghĩa: không ai yêu cầu collector list theo thứ tự khi nhận [B,A] phải trả [A,B].

## 36. Parallel không đồng nghĩa CONCURRENT

Hai khả năng thường bị nhầm:

**A. Parallel reduction không concurrent collector:**

~~~text
Thread 1 -> Acc riêng 1 \
                         -> merge -> SaleSummary
Thread 2 -> Acc riêng 2 /
~~~

**B. Concurrent collector:**

~~~text
Thread 1 -----\
Thread 2 ------> CÙNG Acc (accumulator phải thread-safe)
Thread 3 -----/
~~~

`Collectors.toList()` và nhiều collector thông thường có thể được dùng với `parallelStream()` **mà không khai báo `CONCURRENT`**. Framework dùng các accumulator riêng theo hợp đồng reduction thay vì yêu cầu một `ArrayList` hoặc `Acc` tự chịu mọi race.

`CONCURRENT` cho phép gọi accumulator đồng thời trên cùng container. Khi đó:

- Bộ đếm cần thao tác an toàn đồng thời hoặc đồng bộ đúng.
- Tổng tiền/min/max cũng phải nhất quán.
- Đảm bảo visibility, atomicity và invariant nhiều field.
- Với ordered source, cơ chế concurrent reduction còn phụ thuộc các điều kiện về order và collector theo hợp đồng Stream.

**Không thêm `CONCURRENT` chỉ để «tăng tốc».** Mã `Acc` của bài cố ý **không** bảo đảm điều đó.

## 37. Vì sao IDENTITY_FINISH sai trong bài này?

Kiểu trung gian:

~~~java
CustomCollectorLab.Acc
~~~

Kiểu kết quả:

~~~java
CustomCollectorLab.SaleSummary
~~~

Chúng không giống nhau. `Acc` mutable có các field quản lý min/max tạm; `SaleSummary` bất biến dùng `OptionalLong` và chỉ công bố giá trị.

Nếu dùng:

~~~java
// SAI:
// Collector.Characteristics.IDENTITY_FINISH
~~~

runtime được phép bỏ qua finisher hoặc xử lý như identity theo contract, trong khi kết quả cần chuyển kiểu. Điều đó phá hợp đồng, có thể gây lỗi kiểu ở runtime hoặc làm lộ accumulator thay vì kết quả đã chốt.

`Collector.of(supplier, accumulator, combiner)` (overload không có finisher) dành cho tình huống **`A` đồng thời là `R`** và thu thập trực tiếp ra container ấy. Nhưng nó không tự biến container ấy thành immutable.

### Nếu kết quả chính là container mutable thì sao?

Một `Collector<T,List<T>,List<T>>` có thể trả list mutable làm kết quả theo hợp đồng, như cách `Collectors.toList()` không cam kết kết quả bất biến. Điều quan trọng là **đặc tả và loại collector**, không phải cứ dùng Collector thì kết quả luôn immutable.

## 38. Kết hợp Collector tùy chỉnh với Collectors có sẵn

Một Collector tốt có thể được dùng làm **downstream collector**:

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, SaleSummary> byApproval = rows.stream()
    .collect(Collectors.partitioningBy(
        Sale::approved,
        CustomCollectorLab.summaryCollector()
    ));
~~~

Mỗi nhóm được tổng hợp bằng Collector của bài:

- Nhóm `true` chứa cả đơn được duyệt **và** các dòng được duyệt nhưng có tiền/ID không hợp lệ; bên trong nhóm vẫn có `accepted` và `rejected`.
- Nhóm `false` chứa các đơn chưa duyệt; theo quy tắc bài, tất cả đều bị từ chối.

**Không được suy sai** rằng nhóm `true` luôn có `rejected=0`. Trách nhiệm của predicate nhóm và trách nhiệm của collector thống kê **khác nhau**.

### Khi nào nên dùng collector có sẵn?

Nếu chỉ cần đếm:

~~~java
long count = rows.stream().filter(CustomCollectorLab::eligible).count();
~~~

Nếu chỉ cần tổng `BigInteger`:

~~~java
BigInteger sum = rows.stream()
    .filter(CustomCollectorLab::eligible)
    .map(sale -> BigInteger.valueOf(sale.cents()))
    .reduce(BigInteger.ZERO, BigInteger::add);
~~~

Không nhất thiết phải tạo Collector tùy chỉnh cho một phép tổng hợp đơn giản. Collector ở bài này có giá trị vì nó thu thập **nhiều chỉ số cùng lúc trong một lượt** và được kiểm luật chia–gộp có hệ thống.

## 39. Collector và reduce với trạng thái mutable khác nhau ra sao?

Một phản mẫu quen thuộc:

~~~java
// KHÔNG NÊN:
// ArrayList<Integer> result = source.parallelStream()
//     .reduce(
//         new ArrayList<>(),
//         (list, value) -> {
//             list.add(value);
//             return list;
//         },
//         (left, right) -> {
//             left.addAll(right);
//             return left;
//         }
//     );
~~~

`reduce(identity, accumulator, combiner)` có các yêu cầu về **identity/associativity/compatibility**; việc dùng một **identity mutable có thể bị sửa** và chia sẻ sai làm phép reduce không còn đáp ứng hợp đồng. Đặc biệt, truyền cùng một instance mutable làm identity không có nghĩa framework sẽ tạo các bản sao độc lập.

`collect` được thiết kế cho **mutable reduction** với `supplier` tạo container riêng, `accumulator` mutate container và `combiner` ghép chúng.

**Khác biệt tư duy:**

- `reduce` phù hợp với phép gộp **giá trị** theo toán tử thích hợp.
- `collect` phù hợp với việc dựng một **container kết quả** qua state tích lũy có ownership rõ.

Không có nghĩa mọi `reduce` với object đều sai, hoặc mọi collector đều đúng; vấn đề là **đại số của phép gộp và quyền sở hữu state**.

## 40. Độ phức tạp và hiệu năng của Collector

Với \(n\) phần tử và giả định thao tác trên counter/min/max có chi phí hằng số:

- `add` thực hiện \(O(1)\) thao tác trên một phần tử, **ngoại trừ chi phí số học `BigInteger` phụ thuộc số chữ số của tổng**.
- Toàn bộ quá trình accumulate tuần tự có \(n\) lượt gọi.
- `merge` ghép các số đếm, tổng và min/max mà không duyệt lại từng `Sale`.
- `finish` tạo một record và hai `OptionalLong`, không duyệt nguồn.

Vì tổng dùng `BigInteger`, không nên tuyên bố thời gian toàn bộ là \(O(n)\) độc lập kích thước bit khi input và số lượng lớn không bị chặn. Trong quy mô tiền tệ thực tế với giới hạn rõ, mô hình một lượt gần tuyến tính thường hữu ích.

### Chi phí của test cũng khác workload production

- `testEveryTwoWayCut` gọi `fold` lại cho mỗi cut, nên tổng công việc có thể \(O(n^2)\) cho danh sách độ dài \(n\).
- `testEveryThreeWaySplit` có khoảng \(O(n^2)\) cặp điểm cắt, mỗi cặp lại fold toàn bộ nguồn, nên có thể tới \(O(n^3)\).
- Cây gộp ngẫu nhiên mỗi lần fold tổng cộng khoảng \(n\) phần tử, số lượt test là biến bổ sung.

Những test exhaustive được giới hạn **danh sách nhỏ** để mua **độ chắc về luật gộp**, không dùng chúng trên hàng triệu bản ghi.

### Song song không luôn nhanh

`parallelStream` còn tốn chia việc, tạo accumulator, gộp, đồng bộ điều phối và cấp phát. Với vài trăm bản ghi và số học đơn giản, overhead có thể lớn hơn phần việc hữu ích. Hãy benchmark sau khi kiểm đúng, trên máy và dữ liệu đại diện.

## 41. Exception và chính sách xử lý dữ liệu sai

Collector của bài không ném lỗi nghiệp vụ khi `approved=false`, `cents<=0` hoặc `id.isBlank()`: nó **đếm các bản ghi bị từ chối**. Nhưng:

- `Sale.id == null` bị constructor từ chối bằng `NullPointerException` do `requireNonNull`.
- Nếu một `Sale` null nằm trong nguồn mutable, `Acc.add` báo lỗi.
- Nếu counter vượt miền `long`, `Math.addExact` ném `ArithmeticException`.
- Nếu collector đang dùng với nguồn có mutation đồng thời không hợp lệ, hành vi là ngoài tiền điều kiện an toàn của Stream/source.

**Quan trọng:** collector dùng mutable accumulator **không bảo đảm rollback state tích lũy** sau khi exception xảy ra giữa `add` hoặc `merge`. Ví dụ, nếu tăng `rows` thành công rồi tăng `accepted` bị overflow, một phần state đã bị sửa trước khi ném lỗi. Bài toán giới hạn số bản ghi phù hợp `long`; nếu cần **atomic failure** cho một operation hoặc một transaction, phải thiết kế riêng.

Nếu nghiệp vụ yêu cầu **ghi nhận từng lỗi**, một `SaleSummary` chỉ có `rejected count` có thể không đủ. Hãy thiết kế:

- Một pipeline **parse/validate** trả `Result<Sale,SaleError>` theo từng dòng.
- Hoặc Collector mở rộng thu thập lỗi theo mã/nhóm, có quản lý bộ nhớ.
- Hoặc hai bước: phân loại theo record, rồi tổng hợp số lượng với một Collector có hợp đồng rõ.

**Đừng biến `catch(Exception)` bên trong accumulator thành «bỏ qua» dữ liệu** nếu người dùng cần biết lý do thất bại.

## 42. Bộ test tổng hợp để thực hành

Sau khi đã chèn các phương thức test của mục 14–34 vào `CustomCollectorLab`, bạn có thể thay phương thức `main` của ví dụ bằng:

~~~java
public static void main(String[] args) {
    List<Sale> sample = List.of(
        new Sale("A", 1_200, true),
        new Sale("B", 3_000, true),
        new Sale("C", -100, true),
        new Sale("D", 5_000, false),
        new Sale(" ", 900, true),
        new Sale("E", 200, true)
    );

    SaleSummary expectedSample = new SaleSummary(
        6L, 3L, 3L,
        BigInteger.valueOf(4_400L),
        OptionalLong.of(200L),
        OptionalLong.of(3_000L)
    );

    assertSame(expectedSample, summarize(sample), "sample");
    assertSame(
        expectedSample,
        sample.parallelStream().collect(summaryCollector()),
        "sample parallel"
    );

    testEmpty();
    testSingletonAccepted();
    testSingletonRejected();
    testSupplierFreshness();
    testRightSideUnchanged();
    testRejectedOnlyThenAccepted();
    testEveryTwoWayCut(sample);
    testEveryThreeWaySplit(sample);
    testIdentity(sample);
    testAddMergeCompatibility(sample);
    testReverseOrder(sample);
    testInputUnchanged(sample);
    randomizedPartitionTests();

    System.out.println("All collector checks passed");
}
~~~

**Kết quả mong đợi:** các bài kiểm kết thúc không ném `AssertionError`. Nếu bạn cố tình làm hỏng `merge` và chạy lại, một hoặc nhiều kiểm phân hoạch phải thất bại. Đó là **thành công của bộ test**, không phải lỗi của việc sử dụng Stream.

### Bước kiểm bổ sung: không nhầm «chạy xanh» với chứng minh

Thử tạo các lỗi giả lập:

1. Bỏ dòng `sum = sum.add(other.sum)` khỏi `merge`.
2. Không chuyển `hasAccepted` khi phía phải có min/max đầu tiên.
3. Tăng `rows` hai lần mỗi phần tử.
4. Đặt `supplier` trả một instance dùng chung.
5. Đổi `merge` thành phép trừ trên một counter.

Từng sai lệch phải được một bài kiểm phù hợp phát hiện. Nếu một lỗi vẫn qua, hãy **tăng độ mạnh test**, không chỉ tăng số lần random.

## 43. Một quy trình gỡ lỗi Collector thất bại

Khi có lỗi như:

~~~text
seed=20261207, trial=57, cut=3
expected: accepted=4, sum=...
actual:   accepted=4, sum=...
~~~

hãy làm theo trình tự:

1. **Giữ input và seed** của trường hợp thất bại.
2. In/quan sát hai accumulator trước merge: count, sum, min/max, `hasAccepted`.
3. Kiểm combiner có bỏ trường, đếm trùng hoặc mutate nhánh phải không.
4. Rút gọn input xuống vài phần tử gây lỗi; thử list rỗng và singleton.
5. Kiểm các cách nhóm ba phần bằng **container mới** mỗi lần.
6. Kiểm lại reference model và đặc tả nghiệp vụ.
7. Lưu phản ví dụ đã thu gọn thành regression test.
8. Chỉ sau khi đúng mới đo hiệu năng song song.

### Công thức chẩn đoán

Nếu **sequential đúng, split sai**, nghi `combiner` hoặc ownership/supplier.

Nếu **cả sequential và split đều sai**, nghi `accumulator`, quy tắc eligible, supplier hoặc finisher.

Nếu **split đúng nhưng parallel sai thỉnh thoảng**, kiểm state chia sẻ, source concurrent mutation, characteristics và các callback ngoài Collector.

Nếu **kết quả đúng nhưng memory tăng**, kiểm accumulator giữ tham chiếu vào toàn bộ input, danh sách lỗi không giới hạn hoặc vòng đời các kết quả/nguồn.

Đây là **gợi ý ưu tiên điều tra**, không phải chứng minh nguyên nhân duy nhất.

## 44. Khi nào nên dừng ở Collector có sẵn?

Trước khi duy trì một Collector tùy chỉnh, thử đặt câu hỏi:

- Chỉ cần `count()`, `summingLong()` hoặc `minBy()`?
- Có thể dùng `Collectors.summarizingLong(...)` khi số học `long` đủ miền và các chỉ số yêu cầu phù hợp?
- Có thể dùng `groupingBy`, `partitioningBy` hoặc `mapping` với downstream collector?
- Có cần kết hợp nhiều kết quả độc lập bằng `Collectors.teeing` (Java 12+)?
- Có cần bảo toàn encounter order hoặc thông tin lỗi theo từng dòng?
- Việc tự viết combiner sẽ mang lại lợi ích đo được gì?

Collector của bài được xây để **học đại số chia–gộp và quản lý state**, đồng thời tổng hợp nhiều chỉ số với `BigInteger`. Trong hệ thống production, **độ đơn giản và bộ test bảo vệ** có giá trị không kém việc giảm một lần duyệt.

## 45. Bài tập thực hành có thể kiểm chứng

**Bài 1 — Nhận diện thành phần Collector.** Từ `Collector.of(Acc::new,Acc::add,Acc::merge,Acc::finish)`, hãy nêu kiểu `T`, `A`, `R` của bài và vì sao chúng không nhất thiết giống nhau.

**Bài 2 — Trạng thái rỗng.** Tính chính xác mọi trường của `SaleSummary` cho `List.of()`. Vì sao min/max là `OptionalLong.empty()` thay vì `0`?

**Bài 3 — Phân loại bản ghi.** Với ba dòng `("A",100,true)`, `("B",0,true)`, `("C",200,false)`, hãy tự tính count, sum và min/max. Kiểm bằng `summarize`.

**Bài 4 — Supplier.** Thay `Acc::new` bằng một supplier luôn trả cùng một object. Dự đoán `testSupplierFreshness` sẽ báo gì và vì sao cách triển khai ấy sai khi chia nguồn.

**Bài 5 — Accumulator.** Sửa `Acc.add` để ID trống bị từ chối nhưng vẫn tăng `rows` chính xác một lần. Thêm test gồm ID `""`, `" "` và `"A"`.

**Bài 6 — Combiner.** Cố tình bỏ `sum = sum.add(other.sum)`. Tìm input ngắn nhất có hai phần đủ làm lộ lỗi khi gộp, và so với collect tuần tự.

**Bài 7 — Identity trái/phải.** Kiểm `combine(empty, fold(xs))` và `combine(fold(xs), empty)`. Vì sao phải kiểm cả hai phía?

**Bài 8 — Hai phần.** Với list năm đơn, hãy đếm có bao nhiêu điểm cắt liên tiếp và viết vòng lặp kiểm tất cả.

**Bài 9 — Ba phần.** Cho `A=[100]`, `B=[200]`, `C=[300]` (đều được duyệt, ID hợp lệ). Tính kết quả của `(A⊕B)⊕C` và `A⊕(B⊕C)`.

**Bài 10 — State mutable trong test.** Vì sao không thể dùng lại chính `Acc a,b,c` đã mutate khi so hai cách đặt ngoặc? Viết lại bằng `fold(...)` mới.

**Bài 11 — Min/max.** Tạo case bên trái không có dòng hợp lệ, bên phải có `Long.MAX_VALUE` hợp lệ. Kiểm `hasAccepted` và min/max sau merge.

**Bài 12 — Tràn số.** Vì sao `Long.MAX_VALUE + 1` không phải tổng `long` chính xác? Thay bằng phép tổng hợp kiểu gì để báo đúng giá trị?

**Bài 13 — Trung bình.** Hai nhóm có count khác nhau và avg lần lượt 100 và 10. Vì sao trung bình hai avg chưa chắc là trung bình cả dữ liệu? Đề xuất state đúng cho Collector.

**Bài 14 — Giao hoán và kết hợp.** Phân biệt `(a⊕b)⊕c=a⊕(b⊕c)` với `a⊕b=b⊕a`. Collector ghép danh sách theo encounter order cần luật nào?

**Bài 15 — Cây chia ngẫu nhiên.** Với seed cố định, tạo nhiều cây gộp bằng `foldAsRandomTree`. Vì sao cùng input nhưng cây khác có thể phơi bày một combiner sai?

**Bài 16 — Property-based test.** Thiết kế generator bao phủ list rỗng, singleton, ID trống, tiền âm, trùng ID và `Long.MAX_VALUE`. Nên lưu gì khi phát hiện phản ví dụ?

**Bài 17 — Reference model.** Vì sao test `summarize(xs)==fold(xs).finish()` có thể bỏ sót bug? Trong bài đã xây oracle nào độc lập hơn?

**Bài 18 — Parallel vs concurrent.** Có cần thêm `CONCURRENT` để gọi `rows.parallelStream().collect(summaryCollector())` không? Giải thích ownership của accumulator.

**Bài 19 — Characteristics.** Trong bài, vì sao `IDENTITY_FINISH` sai, `CONCURRENT` sai, còn `UNORDERED` có thể đúng?

**Bài 20 — Kết quả theo thứ tự.** Nếu đổi Collector thành xuất `List<String>` theo thứ tự nguồn, có thể dùng cùng property `summary(xs)==summary(reverse(xs))` không? Vì sao?

**Bài 21 — Source mutation.** Xây test kiểm collection nguồn không bị Collector thay đổi. Vì sao snapshot nông chưa đủ nếu phần tử chứa `StringBuilder`?

**Bài 22 — Tổng hợp lồng.** Dùng `Collectors.partitioningBy(Sale::approved,summaryCollector())`. Nhóm `approved=true` có thể chứa những đơn bị `rejected` không? Cho ví dụ.

**Bài 23 — Tốc độ.** Nêu ít nhất bốn phép đo khi so Collector này với `Collectors` built-in hoặc vòng lặp tuần tự. Vì sao «parallel» không tự đồng nghĩa «nhanh hơn»?

**Bài 24 — Tự thiết kế một Collector khác.** Xây `Collector<String,?,WordStats>` trả số dòng, tổng ký tự và độ dài dài nhất. Phát biểu identity, associativity và viết test hai phần, ba phần; nêu hợp đồng xử lý `null`.

### Gợi ý đáp án

1. `T=Sale`, `A=Acc`, `R=SaleSummary`. Acc mutable thuộc sở hữu collector; summary là value object công bố ra ngoài.
2. `rows=accepted=rejected=0`, `sum=0`, min/max vắng mặt. `0` là **một giá trị tiền cụ thể**, không phải thông tin «không có đơn được chấp nhận».
3. `rows=3`, `accepted=1`, `rejected=2`, `sum=100`, `min=max=100`.
4. Supplier không tạo instance mới; các nhánh chia sẻ state, phép gộp đếm trùng hoặc gặp race. `testSupplierFreshness` phát hiện identity trùng hay mutation lan sang container khác.
5. Kiểm `id.isBlank()` cùng `approved`/`cents`. Mỗi `add` tăng `rows` một lần; ID `""`/`" "` bị từ chối, ID `"A"` hợp lệ nếu điều kiện còn lại đúng.
6. Hai phần singleton được chấp nhận `[100]` và `[200]`. Nếu bỏ sum của phải, kết quả sai là 100 thay vì 300; tuần tự có thể không gọi combiner.
7. Phần tử rỗng là identity bên trái và bên phải. Lỗi trong `hasAccepted` hoặc điều kiện xử lý nhánh rỗng có thể chỉ xuất hiện ở một phía.
8. Có `n+1=6` điểm cắt với n=5, từ `cut=0` đến `cut=5`; `testEveryTwoWayCut` minh họa đầy đủ.
9. Cả hai cách phải cho `accepted=3`, `sum=600`, `min=100`, `max=300`; count tổng là 3.
10. `merge` mutate object bên trái. Hai thử nghiệm cần `fold(partA)`, `fold(partB)`, `fold(partC)` **mới** cho từng cây gộp.
11. Sau merge có `accepted=1`, `hasAccepted=true`, `min=max=Long.MAX_VALUE`; count bị từ chối của bên trái vẫn được cộng đúng.
12. Phép cộng `long` tràn thành giá trị âm. Dùng `BigInteger` và cộng các `BigInteger.valueOf(cents)`.
13. Phải giữ `sum` và `count` của mỗi nhóm, gộp từng trường rồi chia một lần trong finisher với kiểu số/rounding phù hợp.
14. Kết hợp cho phép đổi **cây gộp**, giao hoán cho phép đổi **thứ tự** toán hạng. Collector list phải kết hợp theo encounter order, không cần giao hoán.
15. Các cây đặt ngoặc khác nhau kiểm tính kết hợp và xử lý state rỗng/min/max. Seed tái lập phân hoạch để phân tích lỗi.
16. Sinh giá trị biên có chủ đích, không chỉ random dương. Lưu seed, trial, input, cây/cut và phản ví dụ đã thu nhỏ.
17. Hai phía cùng dùng `Acc.add` có thể mắc cùng lỗi. `referenceModel` dùng built-in Stream lọc và tổng hợp, cộng với bảng kết quả mẫu tính tay.
18. Không. Collector thường có thể chạy parallel bằng các container **riêng** rồi merge. `CONCURRENT` yêu cầu an toàn khi nhiều thread cùng tích lũy vào một container.
19. `Acc` khác `SaleSummary` nên không identity finish; `Acc.add` không thread-safe nên không concurrent; thống kê không phụ thuộc encounter order nên unordered có thể đúng.
20. Không. Với list kết quả có thứ tự, đảo input có thể đổi output hợp lệ. Cần kiểm giữ thứ tự tương ứng thay vì luật giao hoán.
21. Sao chép nguồn trước rồi so sau. Với phần tử mutable, phải snapshot các trường lồng nhau hoặc dùng value object bất biến để phát hiện mutation.
22. Có, chẳng hạn `Sale("A",0,true)` đã approved nhưng `cents <= 0` nên rejected theo rule của accumulator.
23. Update/collect latency, throughput, allocation rate, retained heap, GC, memory peak, CPU. Parallel có chi phí chia/gộp/điều phối, không tự tăng tốc với dữ liệu nhỏ.
24. Có thể dùng `Acc{rows, totalChars, longest}`; supplier tạo các field 0, accumulator cộng một dòng, combiner cộng rows/chars và lấy max longest. Với `null`, chọn hợp đồng từ chối bằng exception hoặc đếm riêng rõ ràng. Kiểm mọi cut và hai cách nhóm ba đoạn.

## 46. Checklist trước khi sử dụng Collector tùy chỉnh

1. **Hợp đồng:** `T`, `A`, `R` và kết quả mong muốn đã được mô tả rõ?
2. **Supplier:** Mỗi lời gọi tạo accumulator **độc lập**, ở trạng thái đơn vị?
3. **Accumulator:** Mọi phần tử được xử lý đúng một lần, mọi field cập nhật nhất quán?
4. **Combiner:** Gộp **đầy đủ** count, sum, min/max và các metadata cần thiết?
5. **Identity:** Gộp với container rỗng ở **cả hai phía** giữ kết quả tương đương?
6. **Associativity:** Hai cách nhóm ba phần cho kết quả tương đương?
7. **Compatibility:** Accumulate một phần tử tương đương gộp singleton từ supplier?
8. **Source:** Collector không sửa input hoặc object được dùng chung ngoài hợp đồng?
9. **Ownership:** Có lộ accumulator mutable hoặc dùng chung accumulator giữa nhánh?
10. **Finisher:** Kết quả đúng kiểu, có thể được đọc an toàn và xử lý nguồn rỗng?
11. **IDENTITY_FINISH:** Chỉ khai báo khi finisher thật sự là identity theo contract?
12. **CONCURRENT:** Chỉ khai báo khi accumulator hỗ trợ ghi đồng thời an toàn?
13. **UNORDERED:** Chỉ khai báo khi output không yêu cầu encounter order?
14. **Miền số học:** Có xét tràn `long`, rounding `double`, giá trị min/max?
15. **Lỗi:** Có hợp đồng rõ cho dữ liệu bị từ chối, `null` và exception?
16. **Test đơn giản:** Rỗng, singleton, chấp nhận/từ chối, trùng dữ liệu đều đã kiểm?
17. **Test phân hoạch:** Mọi điểm cắt hai phần và các cách nhóm ba phần trên list nhỏ?
18. **Test cây:** Có kiểm nhiều cây gộp với seed và lưu phản ví dụ?
19. **Oracle:** Có reference model độc lập, không chỉ so Collector với chính nó?
20. **Parallel:** Có kiểm trên ordered source với mapper/accumulator đúng ngữ nghĩa?
21. **Khả năng tái lập:** Thất bại có in seed, trial, cut/tree và input?
22. **Hiệu năng:** Có benchmark sau kiểm tính đúng, trên workload có kích thước thật?
23. **Độ đơn giản:** Có thể dùng Collector có sẵn nếu yêu cầu không phức tạp?
24. **Kiến trúc:** Mutation có được bao kín, kết quả có giá trị bất biến rõ?

## 47. Tổng kết

Trong một Collector Java, **accumulator** mô tả cách nhận từng phần tử, còn **combiner** mô tả cách ghép kết quả được xây từ các phần dữ liệu. Collector đúng cần cho cùng kết quả có ý nghĩa khi nguồn được xử lý một lượt, chia ở bất kỳ điểm cắt hợp lệ nào hoặc gộp theo nhiều cây khác nhau. Vì thế, tính đúng của Collector phải được kiểm từ **luật chia–gộp**, không chỉ từ việc gọi `stream().collect(...)` trên một vài list.

Bài thực hành đã xây dựng `Collector<Sale,Acc,SaleSummary>` với một **container mutable riêng cho từng nhánh**, dùng `BigInteger` cho tổng tiền, theo dõi min/max an toàn khi rỗng và trả `SaleSummary` bất biến. Bộ kiểm gồm **reference model, identity, tất cả điểm cắt hai phần, các cách đặt ngoặc ba phần, cây gộp random có seed, nguồn đảo thứ tự và Stream song song**; các phản ví dụ cho thấy chỉ một combiner thiếu trường cũng đủ làm mất dữ liệu mà test tuần tự có thể bỏ sót.

**Nguyên tắc cốt lõi:** hãy viết **đúng hợp đồng và đại số của phép gộp**, giữ **tác dụng phụ trong phạm vi accumulator có ownership rõ**, kiểm thử **nhiều cách chia và gộp**, rồi mới quan tâm tối ưu hóa song song. Đó là cách biến `Collector` từ một API tiện dụng thành một bài thực hành thực chất về lập trình hàm có kiểm chứng.
