# Kiểm thử quy luật và sinh dữ liệu cho một kiểu hoặc phép biến đổi tự xây dựng

## 1. Bài thực hành này nhằm giải quyết điều gì?

Một hàm có thể trả đúng một vài ví dụ nhưng vẫn vi phạm **quy luật chung** của cấu trúc dữ liệu. Chẳng hạn, bạn tự viết `map` cho một container, thử với `[1,2,3]` thấy kết quả đúng, nhưng implementation vô tình sửa dữ liệu gốc, bỏ phần tử cuối hoặc làm kết quả phụ thuộc thứ tự gọi. Một phép chuẩn hóa chuỗi có thể đúng với `" Hello "` nhưng lại sai khi thực hiện hai lần hoặc khi đổi locale.

Bài thực hành này hướng dẫn thiết kế kiểm thử theo hướng ngược lại: **định nghĩa hợp đồng và các luật trước, tự xây kiểu/biến đổi, sinh một tập lớn đầu vào hợp lệ, tìm phản ví dụ và rút gọn phản ví dụ để sửa mã**. Đây là một bước nối thực tế giữa hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, Functor/Monad và property-based testing.

Bài thuộc chương **Thực hành** của module **FUNCTIONAL_PROGRAMMING**: nắm tư duy lập trình hàm ở mức mô hình ngôn ngữ, phân tích tính thuần/tác dụng phụ, hiểu Functor/Monad và các đánh đổi khi áp dụng phong cách hàm vào phần mềm. **Không có ghi chú đặc biệt bổ sung** cho bài này.

**Đầu ra mong đợi của buổi thực hành:**

1. Một kiểu `Nel<T>` (*Non-Empty List*) không bao giờ chứa danh sách rỗng, có `map`, `flatMap` và `concat`.
2. Một chương trình Java 17 độc lập chạy được, với kiểm tra ví dụ và bất biến.
3. Bộ property tests dùng jqwik: sinh `Nel<Integer>` hợp lệ và kiểm tra các luật Functor, Monad, phép nối.
4. Bộ đề xuất shrink không bao giờ sinh `Nel` rỗng; biết vì sao framework cần giữ lỗi cùng miền.
5. Một phép biến đổi `normalizeTags` tự xây, có generator và các property kiểu *metamorphic*.
6. Một báo cáo phản ví dụ: input gốc, input đã thu nhỏ, luật bị vi phạm, cách tái hiện và test hồi quy.

**Phạm vi kỹ thuật:** Java 17 trở lên; `java.util.List`, `Function` và `record` thuộc JDK. jqwik là **thư viện kiểm thử bổ sung**, không có sẵn trong JDK; các đoạn dùng jqwik cần cấu hình dependency phù hợp với JUnit Platform trong project. Không cần chạy trên một repository cụ thể để hiểu bài.

> **Nguyên tắc thực hành:** Đừng bắt đầu bằng việc sinh hàng nghìn số rồi mong phát hiện bug. Hãy hỏi: *“Kiểu của mình hứa điều gì?”, “Các phép biến đổi cần tuân luật nào?”, “Miền nào mới có ý nghĩa?”, “Một phản ví dụ nhỏ nhất còn phải giữ những bất biến gì?”*

## 2. Bản đồ bài lab

~~~text
Định nghĩa kiểu & bất biến
          |
          v
   Cài đặt pure operations
          |
          v
  Viết luật / thuộc tính
          |
          v
  Sinh input đúng miền
          |
          v
   Chạy thử nhiều mẫu
          |
          +---- PASS ----> tăng độ đa dạng + mutation check
          |
          '---> FAIL ----> shrink phản ví dụ
                              |
                              v
                      tạo regression test
                              |
                              v
                         sửa cài đặt
~~~

Ở mỗi bước, cần phân biệt **tính đúng về giá trị** với **tính đúng về trạng thái/hiệu ứng**. Một `map` trả đúng giá trị nhưng sửa list gốc là một lỗi đối với hợp đồng bất biến; ngược lại, một vòng lặp cục bộ dùng `ArrayList` để xây kết quả rồi đóng băng danh sách trước khi trả **vẫn có thể là hàm thuần theo quan sát bên ngoài**.

## 3. Chọn miền: NonEmptyList<T> có bất biến gì?

Ta xây `Nel<T>` với ba quy tắc:

- `values` không được null.
- `values` không được rỗng.
- Bản thân các phần tử không được null để tránh nhập nhằng về mặt giá trị và cho phép `List.copyOf`.

Đây là một **danh sách không rỗng** (non-empty), không phải một wrapper cho danh sách tùy ý. Vì luôn có ít nhất một phần tử, các phép như `head` có thể có kết quả xác định mà không cần `Optional<T>`, miễn `Nel` đã được tạo hợp lệ.

~~~text
Nel<Integer>([1, 2, 3])     hợp lệ
Nel<String>(["A"])          hợp lệ
Nel<Integer>([])            không hợp lệ
Nel<String>([null])        không hợp lệ
~~~

Bất biến phải được bảo vệ **ngay tại nơi tạo object**, không chỉ ở test. Nếu constructor cho phép `[]`, mọi property của `map`/`flatMap` có thể thất bại chỉ vì kiểu đã không giữ lời hứa của nó.

### Vì sao nên thử bằng một kiểu tự tạo?

Java `List<T>` có thể rỗng. Nếu chỉ dùng List, một phương thức `head` thường phải xét trường hợp không có phần tử. `Nel<T>` giới hạn miền, biến “luôn có phần tử đầu” thành hợp đồng của kiểu. Điều này giúp học:

- **Smart constructor / invariant:** kiểm tra dữ liệu tại ranh giới.
- **Immutability:** copy cấu trúc đầu vào để chống aliasing.
- **Higher-order function:** `map` nhận hàm và giữ cấu trúc.
- **Functor laws:** identity và composition.
- **Monad laws:** left identity, right identity, associativity cho `flatMap`.
- **Semigroup:** `concat` có tính kết hợp nhưng không có identity rỗng nằm trong `Nel`.

Ta kiểm tra **từng loại luật độc lập**, không gom mọi đặc tính vào một vài test ví dụ.

## 4. Định nghĩa các phép biến đổi trước khi viết mã

Với `Nel<T>` và các hàm thuần không trả null:

| Phép toán | Ý nghĩa | Miền/kết quả |
| --- | --- | --- |
| `Nel.one(x)` | Tạo danh sách một phần tử | `T -> Nel<T>` |
| `map(f)` | Biến đổi từng phần tử, giữ thứ tự và số lượng | `Nel<T> -> Nel<U>` |
| `flatMap(f)` | Mỗi phần tử sinh một Nel khác; nối các phần trong thứ tự | `Nel<T> -> Nel<U>` |
| `concat(other)` | Nối hai danh sách không rỗng | `Nel<T> × Nel<T> -> Nel<T>` |
| `head()` | Lấy phần tử đầu tiên | `Nel<T> -> T` |
| `size()` | Số phần tử dương | `Nel<T> -> int` |

Giả sử:

~~~text
xs = Nel([1, 2])
xs.map(x -> x * 10)
   = Nel([10, 20])

xs.flatMap(x -> Nel([x, x + 1]))
   = Nel([1, 2, 2, 3])

xs.concat(Nel([3]))
   = Nel([1, 2, 3])
~~~

Định nghĩa trên chứa cả **các yêu cầu nghiệp vụ cụ thể**, không chỉ luật đại số:

- `map` bảo toàn **độ dài** và **thứ tự**.
- `flatMap` bảo toàn **thứ tự các đoạn con** do callback trả về.
- `concat` không sửa hai toán hạng.
- Không phép nào vô tình trả `Nel([])`.
- Một callback trả null bị từ chối theo hợp đồng, thay vì âm thầm đưa null vào cấu trúc.

Những yêu cầu này sẽ tạo ra **property tests bổ sung**. Không nên nghĩ rằng kiểm tra Functor/Monad laws tự chứng minh mọi hành vi mong muốn.

## 5. Cài đặt Java 17 tự chứa

Đoạn sau là một chương trình hoàn chỉnh chỉ dùng JDK. Đặt nội dung vào `NonEmptyListLab.java` trong bài thực hành của bạn; có thể dùng `javac NonEmptyListLab.java` và `java NonEmptyListLab` trên máy có JDK 17 trở lên. (Các lệnh này là hướng dẫn cho người học; chúng không được chạy trong bước biên soạn bài.)

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class NonEmptyListLab {
    private NonEmptyListLab() {}

    public record Nel<T>(List<T> values) {
        public Nel {
            Objects.requireNonNull(values, "values");
            if (values.isEmpty()) {
                throw new IllegalArgumentException(
                        "Nel phải có ít nhất một phần tử");
            }

            // Chống caller sửa danh sách gốc; từ chối phần tử null.
            values = List.copyOf(values);
        }

        public static <T> Nel<T> one(T value) {
            return new Nel<>(
                    List.of(Objects.requireNonNull(value))
            );
        }

        public T head() {
            return values.get(0);
        }

        public int size() {
            return values.size();
        }

        public <U> Nel<U> map(
                Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            List<U> mapped = new ArrayList<>(values.size());
            for (T value : values) {
                mapped.add(Objects.requireNonNull(
                        mapper.apply(value),
                        "mapper không được trả null"
                ));
            }
            return new Nel<>(mapped);
        }

        public <U> Nel<U> flatMap(
                Function<? super T, ? extends Nel<U>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            List<U> flattened = new ArrayList<>();
            for (T value : values) {
                Nel<U> part = Objects.requireNonNull(
                        mapper.apply(value),
                        "flatMap mapper không được trả null"
                );
                flattened.addAll(part.values());
            }
            return new Nel<>(flattened);
        }

        public Nel<T> concat(Nel<T> other) {
            Objects.requireNonNull(other, "other");

            List<T> joined = new ArrayList<>(
                    values.size() + other.values.size()
            );
            joined.addAll(values);
            joined.addAll(other.values);
            return new Nel<>(joined);
        }
    }

    // Các hàm kiểm thử phải thuần và có miền rõ.
    public static Nel<Integer> expand(int x) {
        return new Nel<>(List.of(x, x + 1));
    }

    public static Nel<Integer> doubleOnly(int x) {
        return Nel.one(x * 2);
    }

    static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        Nel<Integer> xs = new Nel<>(List.of(1, 2, 3));

        check(xs.head() == 1, "head");
        check(xs.size() == 3, "size");
        check(xs.map(x -> x * 2).equals(
                new Nel<>(List.of(2, 4, 6))), "map");

        check(xs.flatMap(NonEmptyListLab::expand).equals(
                new Nel<>(List.of(1, 2, 2, 3, 3, 4))),
                "flatMap giữ thứ tự");

        check(xs.concat(Nel.one(4)).equals(
                new Nel<>(List.of(1, 2, 3, 4))),
                "concat");

        check(xs.map(Function.identity()).equals(xs),
                "map identity");

        check(xs.flatMap(Nel::one).equals(xs),
                "flatMap right identity");

        // Không bị aliasing từ danh sách nguồn.
        List<Integer> mutable = new ArrayList<>(
                List.of(10, 20));
        Nel<Integer> snapshot = new Nel<>(mutable);
        mutable.add(30);
        check(snapshot.equals(
                new Nel<>(List.of(10, 20))),
                "constructor phải tạo snapshot");

        boolean rejectedEmpty = false;
        try {
            new Nel<Integer>(List.of());
        } catch (IllegalArgumentException expected) {
            rejectedEmpty = true;
        }
        check(rejectedEmpty, "không nhận danh sách rỗng");

        System.out.println("PASS: kiểm tra ví dụ ban đầu");
    }
}
~~~

### Diễn giải các lựa chọn trong code

- `public record Nel<T>` tạo `equals`/`hashCode` theo `values`: có thể so sánh hai kết quả theo **nội dung danh sách**, không phải tham chiếu.
- Compact constructor sao chép bằng `List.copyOf`: nếu caller thêm phần tử vào List nguồn sau đó, `Nel` vẫn giữ snapshot ban đầu.
- `map` xây một danh sách cục bộ rồi đóng băng qua constructor; không sửa receiver.
- `flatMap` đòi callback trả `Nel<U>` không rỗng; vì ghép các phần không rỗng, kết quả vẫn không rỗng.
- `concat` trả object mới. Quy tắc nối không tự thay `values` của hai toán hạng.
- `one(x)` là phép nhúng một giá trị vào cấu trúc; nó giúp phát biểu các luật Monad.
- `expand` và `doubleOnly` chỉ được dùng với số nhỏ để không phát sinh tràn `int`; ta sẽ giới hạn generator tương ứng.

**Lưu ý về bất biến sâu:** `List.copyOf` cố định **cấu trúc list**, không tự đóng băng những phần tử mutable. Bài này kiểm thử `Nel<Integer>`, với phần tử Integer bất biến. Nếu `T` là `StringBuilder` hoặc một object có state, caller vẫn có thể sửa state ấy; khi đó không thể suy luận mọi hàm áp dụng trên `Nel<T>` đều thuần.

## 6. Thiết kế luật trước khi chọn generator

### 6.1. Functor identity

Ánh xạ một hàm đồng nhất phải không đổi giá trị:

\[
\forall xs:\operatorname{Nel}(T),\quad
xs.\operatorname{map}(\mathrm{id})=xs.
\]

Trong Java:

~~~java
Nel<Integer> xs = new Nel<>(List.of(1, 2, 3));

boolean holds = xs.map(
        java.util.function.Function.identity()
).equals(xs);
~~~

### 6.2. Functor composition

Với hai hàm thuần `f: T -> U` và `g: U -> V`:

\[
xs.\operatorname{map}(f).\operatorname{map}(g)
=
xs.\operatorname{map}(g\circ f).
\]

Trong Java, `f.andThen(g)` là “áp dụng f rồi g”:

~~~java
import java.util.function.Function;

Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x * 2;

var left = xs.map(f).map(g);
var right = xs.map(f.andThen(g));

check(left.equals(right), "Functor composition");
~~~

**Các giả định:** callback là hàm thuần, có nghĩa trên toàn miền được sinh và không trả null. Nếu `f` đọc đồng hồ, `g` dùng RNG stateful hoặc các phép cộng/nhân gây overflow mà property yêu cầu luật số học trong miền không tràn, test có thể đo một vấn đề khác với luật container.

### 6.3. Monad left identity

\[
\operatorname{one}(x).\operatorname{flatMap}(f)=f(x).
\]

~~~java
int x = 5;

var left = Nel.one(x).flatMap(
        NonEmptyListLab::expand);
var right = NonEmptyListLab.expand(x);

check(left.equals(right), "Monad left identity");
~~~

### 6.4. Monad right identity

\[
xs.\operatorname{flatMap}(\operatorname{one})=xs.
\]

~~~java
check(xs.flatMap(Nel::one).equals(xs),
        "Monad right identity");
~~~

### 6.5. Monad associativity

\[
(xs.\operatorname{flatMap}(f)).\operatorname{flatMap}(g)
=
xs.\operatorname{flatMap}(x\mapsto f(x).\operatorname{flatMap}(g)).
\]

~~~java
var left = xs.flatMap(NonEmptyListLab::expand)
        .flatMap(NonEmptyListLab::doubleOnly);

var right = xs.flatMap(x ->
        NonEmptyListLab.expand(x)
                .flatMap(NonEmptyListLab::doubleOnly));

check(left.equals(right), "Monad associativity");
~~~

Phép này không nói rằng callback có thể thay đổi state tùy ý. Luật Monad ở đây mô tả **hành vi hợp thành theo giá trị** khi các callback tuân hợp đồng.

### 6.6. Tính kết hợp của concat

\[
(a\mathbin{+\!\!+}b)\mathbin{+\!\!+}c
=
a\mathbin{+\!\!+}(b\mathbin{+\!\!+}c).
\]

~~~java
Nel<Integer> a = Nel.one(1);
Nel<Integer> b = new Nel<>(List.of(2, 3));
Nel<Integer> c = Nel.one(4);

check(a.concat(b).concat(c)
        .equals(a.concat(b.concat(c))),
        "concat associativity");
~~~

`Nel` với `concat` có cấu trúc **semigroup** (phép kết hợp), nhưng không có **phần tử đơn vị rỗng** thuộc chính tập `Nel`. Vì vậy không tự gọi `Nel` là monoid với phép nối nếu chưa có một giá trị đơn vị đúng miền.

## 7. Luật không thay cho đặc tả chi tiết của phép toán

Một implementation có thể thỏa vài luật nhưng vẫn sai quy tắc sản phẩm. Cần thêm những property trực tiếp về **nội dung, kích thước và bất biến**:

| Property | Vì sao cần |
| --- | --- |
| `xs.size() >= 1` | Không thể tạo Nel rỗng |
| `xs.map(f).size() == xs.size()` | Map không được thêm/bỏ phần tử |
| Phần tử thứ i sau map bằng `f(xs[i])` | Kiểm tra đúng vị trí và giá trị |
| `xs.head() == xs.values().get(0)` | Head đúng định nghĩa |
| `a.concat(b).size() == a.size() + b.size()` | Nối đủ các phần |
| `xs.flatMap(Nel::one).equals(xs)` | Nhúng rồi ghép không đổi |
| Hai lần chạy cùng input/callback thuần ra cùng output | Tính xác định |
| Receiver không đổi sau map/flatMap | Không mutation có thể quan sát |

Ví dụ kiểm tra **map thực sự áp dụng hàm cho mọi phần tử**:

~~~java
Nel<Integer> xs = new Nel<>(List.of(-2, 0, 3));
Nel<Integer> ys = xs.map(x -> x + 10);

for (int i = 0; i < xs.size(); i++) {
    check(ys.values().get(i)
            == xs.values().get(i) + 10,
            "map giữ đúng phần tử ở vị trí " + i);
}
~~~

**Không khẳng định một tập hữu hạn property có thể chứng minh tuyệt đối mọi implementation đúng.** Nó chỉ kiểm tra những quy luật và miền đã phát biểu. Thiết kế luật **mạnh, độc lập và có ý nghĩa** quan trọng hơn chạy rất nhiều lần một luật yếu.

## 8. Bảng đối chiếu ba kiểu kiểm thử

| Loại | Ví dụ | Điểm mạnh / giới hạn |
| --- | --- | --- |
| Example-based | `Nel([1,2]).map(x*2) == Nel([2,4])` | Dễ đọc, nhưng chỉ một trường hợp |
| Property-based | Với mọi Nel hợp lệ, `map(id)==id` | Kiểm tra nhiều mẫu, tìm counterexample |
| Mutation testing | Cố tình sửa `map` thêm phần tử rồi xem test có bắt lỗi | Đo sức phát hiện của test; không tự chứng minh không có bug |

Một bài lab hoàn chỉnh nên có cả ba: **ví dụ dễ hiểu, luật tổng quát và kiểm chứng rằng test có khả năng bắt một số lỗi cài đặt thực sự**.

## 9. Generator phải tạo Nel hợp lệ ngay từ đầu

Sinh một `List<Integer>` bất kỳ có thể tạo danh sách rỗng. Nếu cố gọi constructor `Nel` với list rỗng, generator sẽ ném exception — đó là **lỗi của generator**, không phải phản ví dụ về các luật của `map`.

Ý tưởng sinh đúng miền:

~~~text
integerGenerator:      [-50..50]
list(integerGenerator): độ dài [1..12]
        |
        v
new Nel<>(list)      <-- luôn có ít nhất một phần tử
        |
        v
property test
~~~

Điểm quan trọng:

- **Min size = 1**, không dùng min size = 0 rồi bỏ các mẫu rỗng bằng `assume`.
- Giới hạn giá trị nhỏ để `x+1`, `x*2` và vài lần hợp thành không vượt `int`.
- Có nhiều kích thước danh sách khác nhau, không chỉ singleton.
- Dành chỗ cho số âm, số 0, số dương, giá trị biên.
- Tránh nullable elements vì `Nel` có hợp đồng không nhận null.
- Giữ cùng cấu trúc bất biến khi shrink.

Generator sẽ thay đổi theo property: nếu kiểm thử hành vi từ chối List rỗng, ta **cố ý sinh list rỗng** nhưng property đó kiểm tra constructor/validation, không kiểm tra các luật Functor.

## 10. jqwik: viết property test cho Nel<T>

Đặt đoạn sau vào `NelProperties.java` ở test source set. Đoạn code giả định hai tệp `NonEmptyListLab.java` và `NelProperties.java` cùng package (ví dụ cùng default package cho bài thực hành) và project có jqwik 1.x chạy trên JUnit Platform. Không cần giả định một version cụ thể là mới nhất để hiểu cú pháp.

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.List;
import java.util.function.Function;

class NelProperties {

    enum Operation {
        IDENTITY,
        ADD_ONE,
        DOUBLE,
        NEGATE;

        int apply(int x) {
            return switch (this) {
                case IDENTITY -> x;
                case ADD_ONE -> x + 1;
                case DOUBLE -> x * 2;
                case NEGATE -> -x;
            };
        }
    }

    @Provide
    Arbitrary<NonEmptyListLab.Nel<Integer>> validNels() {
        return Arbitraries.integers()
                .between(-50, 50)
                .list()
                .ofMinSize(1)
                .ofMaxSize(12)
                .map(NonEmptyListLab.Nel::new);
    }

    @Provide
    Arbitrary<Integer> smallIntegers() {
        return Arbitraries.integers().between(-50, 50);
    }

    @Provide
    Arbitrary<Operation> operations() {
        return Arbitraries.of(Operation.values());
    }

    private static void check(boolean ok, String law) {
        if (!ok) {
            throw new AssertionError("Luật thất bại: " + law);
        }
    }

    @Property(tries = 250)
    void mapIdentity(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        var actual = xs.map(Function.identity());
        check(actual.equals(xs), "Functor identity");
    }

    @Property(tries = 250)
    void mapComposition(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs,
            @ForAll("operations") Operation first,
            @ForAll("operations") Operation second
    ) {
        Function<Integer, Integer> f = first::apply;
        Function<Integer, Integer> g = second::apply;

        var left = xs.map(f).map(g);
        var right = xs.map(f.andThen(g));

        check(left.equals(right), "Functor composition");
    }

    @Property(tries = 250)
    void mapPreservesLength(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        check(xs.map(x -> x + 5).size() == xs.size(),
                "map giữ độ dài");
    }

    @Property(tries = 250)
    void mapTransformsEachElement(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        var mapped = xs.map(x -> x + 7);

        for (int i = 0; i < xs.size(); i++) {
            check(mapped.values().get(i)
                    == xs.values().get(i) + 7,
                    "map đúng từng vị trí");
        }
    }

    @Property(tries = 250)
    void monadLeftIdentity(
            @ForAll("smallIntegers") int x
    ) {
        var left = NonEmptyListLab.Nel.one(x)
                .flatMap(NonEmptyListLab::expand);

        check(left.equals(NonEmptyListLab.expand(x)),
                "Monad left identity");
    }

    @Property(tries = 250)
    void monadRightIdentity(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        check(xs.flatMap(NonEmptyListLab.Nel::one)
                .equals(xs), "Monad right identity");
    }

    @Property(tries = 250)
    void monadAssociativity(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        var left = xs.flatMap(NonEmptyListLab::expand)
                .flatMap(NonEmptyListLab::doubleOnly);

        var right = xs.flatMap(x ->
                NonEmptyListLab.expand(x)
                        .flatMap(NonEmptyListLab::doubleOnly));

        check(left.equals(right), "Monad associativity");
    }

    @Property(tries = 250)
    void concatAssociativity(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> a,
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> b,
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> c
    ) {
        var left = a.concat(b).concat(c);
        var right = a.concat(b.concat(c));

        check(left.equals(right), "concat associativity");
    }

    @Property(tries = 250)
    void concatenationLength(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> a,
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> b
    ) {
        check(a.concat(b).size() == a.size() + b.size(),
                "concat giữ kích thước");
    }
}
~~~

### Nhận xét về generator

- `Arbitraries.integers().between(-50,50)` tạo miền số giới hạn.
- `list().ofMinSize(1).ofMaxSize(12)` **tạo cấu trúc hợp lệ** ngay từ đầu.
- `map(Nel::new)` xây value object tự định nghĩa, vẫn được constructor kiểm tra.
- `operations()` tạo một **họ hàm hữu hạn**. Việc property nhận các callback khác nhau giúp kiểm tra nhiều dạng hợp thành, không chỉ một cặp `f`/`g` cố định.
- Hàm `Operation.apply` trên miền được chọn không ném exception và không đọc state bên ngoài.
- Một project có thể tăng số lượng `tries`, nhưng 250 mẫu không phải chứng minh cho mọi `Nel`.

**Về shrinking của jqwik:** khả năng shrink và thứ tự ứng viên phụ thuộc cách xây Arbitrary và phiên bản thư viện. Việc dùng generator danh sách có min size cho phép framework làm việc với miền kích thước hợp lệ, nhưng **không nên cam kết framework luôn tìm được một phản ví dụ nhỏ nhất toàn cục**. Với generator tùy biến phức tạp, cần kiểm tra cách nó giữ bất biến cả khi shrink.

## 11. Kiểm thử bản thân generator và miền hợp lệ

Trước khi tin một property test, hãy chắc rằng **mẫu đầu vào đúng miền**. Nếu generator vô tình tạo `Nel([])`, một exception constructor không chứng minh `map` hay `flatMap` sai; nó cho thấy generator không tôn trọng bất biến.

Thêm phương thức sau vào class `NelProperties` ở mục 10:

~~~java
@Property(tries = 250)
void generatorRespectsInvariant(
        @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
) {
    check(xs.size() >= 1, "Nel không được rỗng");
    check(xs.size() <= 12, "Độ dài vượt miền generator");

    for (Integer value : xs.values()) {
        check(value != null, "Không có phần tử null");
        check(value >= -50 && value <= 50,
                "Giá trị số ngoài miền generator");
    }
}
~~~

Bài test constructor **từ chối dữ liệu rỗng** là một trường hợp khác:

~~~java
boolean rejected = false;
try {
    new NonEmptyListLab.Nel<Integer>(List.of());
} catch (IllegalArgumentException expected) {
    rejected = true;
}
if (!rejected) {
    throw new AssertionError("Nel phải từ chối []");
}
~~~

Generator của **luật Functor/Monad** chỉ sinh `Nel` hợp lệ; generator của **luật validation constructor** có thể cố ý thử `null`, danh sách rỗng hoặc danh sách chứa null. Không trộn hai mục tiêu khiến báo cáo thất bại trở nên vô nghĩa.

### Vì sao nên sinh hợp lệ từ đầu thay vì lọc?

Nếu muốn list dài tối thiểu 1, dùng `.ofMinSize(1)`. Sinh list dài 0..N rồi `filter(!isEmpty)` tạo thêm các giá trị bị loại và có thể làm cơ chế shrink phải đi qua nhiều ứng viên sai miền. Với điều kiện khó như `start <= end`, có thể sinh `start` và `duration >= 0` rồi dựng `end = start + duration` trong miền không tràn; nguyên tắc chung là **generate by construction**.

## 12. Thiết kế shrinker chỉ trả ứng viên Nel hợp lệ

Khi một property thất bại trên `Nel([17,-4,0,9])`, ta muốn thu nhỏ về `Nel([0])` hoặc một singleton khác vẫn lỗi. Nhưng **không bao giờ** trả `Nel([])`: nó vi phạm hợp đồng kiểu, do đó không còn là input hợp lệ của property.

Các động tác shrink cơ bản:

1. **Giảm cấu trúc:** bỏ một phần tử chỉ khi còn ít nhất một phần tử.
2. **Giảm độ lớn:** đưa giá trị `int` về gần 0.
3. **Tránh ứng viên giống input:** không kiểm tra lặp không cần thiết.
4. **Giữ tính xác định:** với cùng input, sinh cùng danh sách ứng viên.

Code minh họa một hàm **đề xuất ứng viên**, chưa quyết định ứng viên nào còn gây lỗi:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

static List<NonEmptyListLab.Nel<Integer>> shrinkCandidates(
        NonEmptyListLab.Nel<Integer> input
) {
    List<Integer> values = input.values();
    Set<NonEmptyListLab.Nel<Integer>> candidates =
            new LinkedHashSet<>();

    if (values.size() > 1) {
        for (int i = 0; i < values.size(); i++) {
            List<Integer> copy = new ArrayList<>(values);
            copy.remove(i);
            candidates.add(
                    new NonEmptyListLab.Nel<>(copy));
        }
    }

    for (int i = 0; i < values.size(); i++) {
        int value = values.get(i);
        if (value == 0) {
            continue;
        }

        List<Integer> half = new ArrayList<>(values);
        half.set(i, value / 2);
        candidates.add(
                new NonEmptyListLab.Nel<>(half));

        List<Integer> zero = new ArrayList<>(values);
        zero.set(i, 0);
        candidates.add(
                new NonEmptyListLab.Nel<>(zero));
    }

    candidates.remove(input);
    return List.copyOf(candidates);
}
~~~

Đoạn này là một **phương thức static** có thể đặt vào class `NelShrinkingDemo` ở mục 13; imports cũng dùng tại đó.

Các invariant cần kiểm tra cho từng ứng viên:

- `candidate.size() >= 1`.
- Không chứa `null`.
- Không sửa `input`.
- Không trả chính `input` làm ứng viên.
- Độ phức tạp giảm theo thước đo của shrinker.
- Khi nhận ứng viên làm phản ví dụ, **property vẫn phải thất bại**.

Một phần tử trong `Nel([100])` không thể bị bỏ đi, nhưng có thể thay giá trị 100 bằng 50, 1 hoặc 0. Ngược lại, `Nel([0,1])` có thể bỏ một phần tử để thành singleton.

**Lưu ý về framework:** định nghĩa `shrinkCandidates` như trên **không tự tích hợp vào jqwik**. jqwik dùng cơ chế shrink gắn với Arbitrary; muốn tùy biến sâu phải dùng API phù hợp phiên bản. Phần này tự xây để thấy rõ điều kiện bất biến, không tuyên bố thay thế shrinker thư viện.

## 13. Chứng minh test phát hiện bug bằng một map cố ý sai

Giả sử một lập trình viên gọi mapper **hai lần trên cùng phần tử**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

// CỐ Ý SAI, dùng cho mutation testing:
static NonEmptyListLab.Nel<Integer> badMapTwice(
        NonEmptyListLab.Nel<Integer> xs,
        Function<Integer, Integer> f
) {
    List<Integer> output = new ArrayList<>();

    for (int value : xs.values()) {
        output.add(f.apply(f.apply(value))); // BUG.
    }

    return new NonEmptyListLab.Nel<>(output);
}
~~~

Phép này **vượt qua identity law** với mapper `id` vì `id(id(x)) = x`. Đó là một ví dụ rằng **một luật đúng chưa đủ bảo vệ mọi quy tắc**.

Nhưng composition law có thể bắt lỗi. Chọn:

\[
f(x)=x+1,\qquad g(x)=2x.
\]

Với `xs = Nel([0])`:

~~~text
badMapTwice(badMapTwice([0], f), g)
  f(f(0)) = 2
  g(g(2)) = 8
  => Nel([8])

badMapTwice([0], f.andThen(g))
  h(x) = 2(x+1)
  h(h(0)) = h(2) = 6
  => Nel([6])

Nel([8]) != Nel([6])
~~~

Đây là một **phản ví dụ rất nhỏ**: một phần tử và giá trị 0. Để tìm nó tự động từ một danh sách dài, ta thêm phép kiểm tra lỗi và vòng shrink greedy.

~~~java
import java.util.function.Function;

static boolean compositionFails(
        NonEmptyListLab.Nel<Integer> xs
) {
    Function<Integer, Integer> f = x -> x + 1;
    Function<Integer, Integer> g = x -> x * 2;

    var left = badMapTwice(
            badMapTwice(xs, f), g);

    var right = badMapTwice(
            xs, f.andThen(g));

    return !left.equals(right);
}

static long magnitude(
        NonEmptyListLab.Nel<Integer> xs
) {
    long result = 0L;
    for (int value : xs.values()) {
        result += Math.abs((long) value);
    }
    return result;
}

static boolean simpler(
        NonEmptyListLab.Nel<Integer> a,
        NonEmptyListLab.Nel<Integer> b
) {
    if (a.size() != b.size()) {
        return a.size() < b.size();
    }
    return magnitude(a) < magnitude(b);
}

static NonEmptyListLab.Nel<Integer> shrinkFailure(
        NonEmptyListLab.Nel<Integer> original
) {
    if (!compositionFails(original)) {
        throw new IllegalArgumentException(
                "Input ban đầu không gây lỗi");
    }

    var current = original;

    while (true) {
        NonEmptyListLab.Nel<Integer> next = null;

        for (var candidate : shrinkCandidates(current)) {
            if (simpler(candidate, current)
                    && compositionFails(candidate)) {
                next = candidate;
                break;
            }
        }

        if (next == null) {
            return current;
        }

        current = next;
    }
}
~~~

Những helper static trên cùng các imports có thể đặt chung trong class `NelShrinkingDemo`; phần thân method là Java 17 thông thường. Ví dụ gọi:

~~~java
var original = new NonEmptyListLab.Nel<>(
        List.of(17, -4, 0, 9)
);
var minimal = shrinkFailure(original);

System.out.println("Trước: " + original);
System.out.println("Sau:   " + minimal);
~~~

**Điều đảm bảo được:** mỗi vòng chỉ nhận ứng viên **đơn giản hơn** theo thứ tự ưu tiên “ít phần tử hơn, rồi tổng trị tuyệt đối nhỏ hơn”, nên trên miền hữu hạn của bài thực hành quá trình không lặp qua lại. Tại mỗi bước, ứng viên cũng phải vẫn làm composition law sai.

**Điều chưa đảm bảo:** đây là *greedy local shrinking*, không phải thuật toán tìm phản ví dụ nhỏ nhất toàn cục. Nó không xóa khối lớn cùng lúc, không tự tìm mọi con đường thu nhỏ và không xử lý phi xác định do tác dụng phụ hoặc concurrency.

### Đóng gói thành class chạy được

Các method `shrinkCandidates`, `badMapTwice`, `compositionFails`, `magnitude`, `simpler` và `shrinkFailure` ở hai mục 12–13 là các method `static`. Để chạy thành một file, đặt chúng **bên trong**:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Function;

public final class NelShrinkingDemo {
    private NelShrinkingDemo() {}

    // Chép các static methods của mục 12–13 vào đây.

    public static void main(String[] args) {
        var xs = new NonEmptyListLab.Nel<>(
                List.of(17, -4, 0, 9)
        );

        System.out.println(shrinkFailure(xs));
    }
}
~~~

Phần khung này giải thích **vị trí đặt các helper đã cung cấp**, không phải một file tự chạy độc lập nếu chưa chép các helper vào. `NonEmptyListLab.java` ở mục 5 vẫn cần được đặt cùng package.

## 14. Mutation testing: kiểm tra sức phát hiện của test suite

Một bộ luật không chỉ cần vượt qua implementation đúng; nó phải **thất bại khi ta cố ý phá một hợp đồng có ý nghĩa**.

| Mutation cố ý | Property có khả năng bắt |
| --- | --- |
| `map` bỏ phần tử cuối | Bảo toàn kích thước; oracle từng phần tử |
| `map` đảo thứ tự | Identity hoặc oracle theo chỉ số |
| `map` gọi callback hai lần | Composition với các hàm không giao hoán |
| `map` tự lọc phần tử trùng | Kích thước; trường hợp dữ liệu lặp |
| `flatMap` làm mất đoạn con | Right identity; độ dài/theo thứ tự |
| `flatMap` đảo thứ tự nối | Right identity; composition/associativity |
| `concat` bỏ vế phải | Kích thước và ví dụ trực tiếp |
| `concat` đan xen hai danh sách | Kiểm tra thứ tự; có thể phá associativity |
| Constructor giữ List nguồn mutable | Test defensive copying |
| Shrinker trả list rỗng | Test invariant của ứng viên |

Một số mutation có thể **sống sót** dù các luật trừu tượng vượt qua. Chẳng hạn, chỉ kiểm tra identity cho `map` không bắt bug gọi mapper hai lần. Kết hợp **luật, property theo đặc tả và ví dụ cụ thể** sẽ mạnh hơn mỗi nhóm riêng lẻ.

Đừng xóa một property đúng để làm test xanh. Nếu mutation làm vi phạm hợp đồng mà test không nhận ra, hãy cải thiện generator/oracle hoặc thêm property phù hợp.

## 15. Sinh cả hàm kiểm thử, không chỉ sinh dữ liệu

Nếu `xs` được sinh nhiều nhưng luôn chọn `f=id` và `g=id`, bài kiểm tra composition quá yếu. Nên chọn các hàm thuần từ một **họ phép biến đổi hữu hạn**:

~~~text
IDENTITY : x -> x
ADD_ONE  : x -> x + 1
DOUBLE   : x -> x * 2
NEGATE   : x -> -x
~~~

Đó là lý do `NelProperties` ở mục 10 có generator `operations()` và sinh độc lập hai `Operation`. Cặp `ADD_ONE` và `DOUBLE` giúp phát hiện nhiều lỗi đổi thứ tự hoặc gọi sai số lần.

Những callback sinh ra phải:

1. Không đọc global state, đồng hồ, random hoặc I/O.
2. Không mutate giá trị đầu vào.
3. Không trả `null` khi `Nel` cấm null.
4. Kết thúc trên mọi input trong miền test.
5. Không ném exception/tràn số ngoài chủ đề property.

Nếu muốn kiểm thử callback **cố ý ném exception hoặc trả null**, hãy viết **một nhóm test riêng** về hợp đồng lỗi; không dùng những callback ấy làm cơ sở để bác bỏ Functor/Monad laws vốn giả định phép biến đổi được định nghĩa trên toàn miền.

## 16. Chọn phân phối generator có khả năng bắt lỗi

Ngay cả khi generator luôn sinh `Nel` hợp lệ, nó vẫn có thể kém hiệu quả nếu chỉ tạo singleton chứa số 0. Những mẫu hữu ích gồm:

| Nhóm đầu vào | Vì sao cần |
| --- | --- |
| Singleton | Kiểm tra `head`, giá trị cơ sở, shrink về phần tử đơn |
| Hai phần tử | Phát hiện lỗi đảo thứ tự hoặc bỏ phần tử |
| List dài gần giới hạn | Kiểm tra `flatMap` nối nhiều đoạn |
| Chỉ số 0 | Bắt lỗi đặc biệt với giá trị neutral |
| Số âm/dương trộn | Phát hiện callback xử lý dấu sai |
| Nhiều phần tử trùng | Bắt mutation vô tình `distinct` |
| Dữ liệu đối xứng | Phát hiện luật yếu trên trường hợp dễ bị che lỗi |
| Giá trị biên -50,50 | Đảm bảo kiểm tra ranh giới miền đã xác định |

Một ví dụ cố định cho mutation “map vô tình loại trùng”:

~~~java
var repeated = new NonEmptyListLab.Nel<>(
        List.of(1, 1, 1)
);

var mapped = repeated.map(x -> x + 10);

if (!mapped.equals(
        new NonEmptyListLab.Nel<>(
                List.of(11, 11, 11)))) {
    throw new AssertionError(
            "map không được loại trùng");
}
~~~

Nếu thống kê cho thấy generator hiếm khi sinh list lặp, bổ sung ví dụ cố định hoặc một generator chuyên tạo repeated values; không chỉ tăng `tries` mù quáng. Một thư viện property-based testing có thể hỗ trợ **phân loại mẫu/collect statistics**; hãy dùng cơ chế phù hợp phiên bản thay vì suy luận coverage từ số lần chạy.

### Tính thuần giúp tái hiện

Với `Nel<Integer>` bất biến và callback thuần, cùng input và callback cho cùng output. Nếu một property “lúc đúng lúc sai”, trước hết hãy tìm:

- Trạng thái mutable bị chia sẻ.
- Clock, random hoặc cấu hình được đọc ngầm.
- Test chạy song song cùng sửa collection.
- Tác dụng phụ trong mapper.
- Input bị sửa sau khi constructor tạo object.

Không phải mọi lỗi không ổn định đều do bug trong kiểu dữ liệu; harness và môi trường cũng có thể làm test không xác định.

## 17. Lab thứ hai: tự xây một phép biến đổi dữ liệu

Trong thực tế, không phải bài toán nào cũng cần tự định nghĩa Functor/Monad. Một phép biến đổi quen thuộc như **chuẩn hóa nhãn tìm kiếm** cũng có thể được kiểm thử bằng các luật mạnh.

Định nghĩa hàm:

\[
N:\operatorname{List(String)}
\rightarrow\operatorname{List(String)}.
\]

**Hợp đồng của `normalizeTags` trong bài thực hành:**

1. Loại whitespace đầu/cuối bằng `String.strip()`.
2. Đổi sang chữ thường theo `Locale.ROOT`.
3. Bỏ chuỗi rỗng sau khi strip.
4. Bỏ nhãn trùng sau chuẩn hóa, **giữ lần xuất hiện đầu tiên**.
5. Giữ thứ tự tương đối của các nhãn được chọn.
6. Không sửa danh sách nguồn.
7. Trả một List không thể sửa qua API.
8. Đầu vào và mọi phần tử phải khác null; đây là **miền hợp lệ**.

Ví dụ:

~~~text
[" Java ", "java", "FP", "", " fp ", "Stream"]
                  |
                  v
           ["java", "fp", "stream"]
~~~

Việc ghi rõ `Locale.ROOT` tránh đọc locale mặc định của process, một **phụ thuộc ẩn** dễ bỏ sót khi viết hàm chuẩn hóa. Tuy nhiên, quy tắc `String.toLowerCase(Locale.ROOT)` không phải giải pháp chuẩn hóa Unicode/case-folding đầy đủ cho mọi ngôn ngữ; hãy xem đây là hợp đồng **đã chọn** cho bài lab.

## 18. Cài đặt normalizeTags trên Java 17

Lưu thành `TagNormalization.java`:

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class TagNormalization {
    private TagNormalization() {}

    public static List<String> normalize(
            List<String> rawTags
    ) {
        Objects.requireNonNull(rawTags, "rawTags");

        return rawTags.stream()
                .map(tag -> Objects.requireNonNull(
                        tag, "tag"))
                .map(String::strip)
                .map(tag -> tag.toLowerCase(Locale.ROOT))
                .filter(tag -> !tag.isEmpty())
                .distinct()
                .toList();
    }

    public static void main(String[] args) {
        List<String> input = List.of(
                " Java ", "java", "FP",
                "", " fp ", "Stream"
        );

        System.out.println(normalize(input));
        // [java, fp, stream]
    }
}
~~~

Vì stream ở đây bắt đầu từ `List` có thứ tự, `distinct()` sẽ giữ lần xuất hiện đầu tiên của mỗi nhãn. `Stream.toList()` trong Java 17 trả danh sách không thể sửa qua API, không mutate list nguồn.

**Điều kiện cần suy luận:** `String` bất biến; caller không sửa `rawTags` trong khi stream đang chạy; cùng môi trường Java/Unicode rules. Nếu hệ thống cần kết quả byte-for-byte giống nhau giữa các phiên bản runtime khác nhau, hãy định rõ hơn cả thuật toán và phiên bản quy tắc Unicode. Bài lab giới hạn generator ở các nhãn ASCII nhằm kiểm tra đúng những luật đã định.

## 19. Luật cho phép biến đổi chuẩn hóa

Ta có thể xây một bộ thuộc tính không đòi tính trước toàn bộ output.

### Idempotence

Chuẩn hóa hai lần phải giống một lần:

\[
N(N(xs))=N(xs).
\]

### Output invariant

Mọi phần tử trong `N(xs)` đều:

- Không rỗng.
- Không có whitespace đầu/cuối theo `strip`.
- Đã hạ chữ theo `Locale.ROOT`.
- Không có nhãn trùng.
- Số phần tử không vượt kích thước nguồn.

### Quy luật kết hợp dữ liệu (*metamorphic relation*)

Nối hai danh sách rồi chuẩn hóa tương đương chuẩn hóa từng danh sách trước, nối lại rồi chuẩn hóa kết quả:

\[
N(xs\mathbin{+\!\!+}ys)=
N(N(xs)\mathbin{+\!\!+}N(ys)).
\]

**Không** được khẳng định `N(xs ++ ys) == N(xs) ++ N(ys)` vì hai danh sách có thể có nhãn trùng nhau và cần bỏ trùng **sau** khi ghép.

### Bảo toàn thứ tự và oracle cụ thể

Khi một nhãn xuất hiện nhiều lần, `normalize` chỉ giữ **lần đầu theo thứ tự**. Đây là đặc tả mạnh cần test ví dụ hoặc oracle vòng lặp độc lập.

~~~java
List<String> sample = List.of(
        " Java ", "java", " FP ", "fp", "A"
);

List<String> expected = List.of(
        "java", "fp", "a"
);

if (!TagNormalization.normalize(sample).equals(expected)) {
    throw new AssertionError(
            "Sai chuẩn hóa theo đặc tả");
}
~~~

Một implementation **luôn trả danh sách rỗng** vẫn thỏa idempotence, không có blank, tính duy nhất và một số quan hệ ghép. Test `sample -> expected` giúp bắt kiểu lỗi đó. Đây là lý do không thể chỉ trông cậy vào một vài luật trừu tượng.

## 20. Sinh nhãn và test bằng jqwik

Bắt đầu bằng generator từ một tập nhỏ chứa **chuỗi rỗng, khoảng trắng, chữ hoa, chữ thường và nhãn trùng sau chuẩn hóa**.

Đặt vào `TagNormalizationProperties.java` ở test source set:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.stream.Stream;

class TagNormalizationProperties {

    @Provide
    Arbitrary<List<String>> tags() {
        return Arbitraries.of(
                "", " ", "A", " a ",
                "B", "b", " C ", "c",
                "FP", " fp ", "-", " -- "
        )
                .list()
                .ofMinSize(0)
                .ofMaxSize(20);
    }

    private static void check(boolean condition, String law) {
        if (!condition) {
            throw new AssertionError(
                    "Thuộc tính thất bại: " + law);
        }
    }

    @Property(tries = 250)
    void idempotence(
            @ForAll("tags") List<String> xs
    ) {
        List<String> once = TagNormalization.normalize(xs);
        List<String> twice = TagNormalization.normalize(once);

        check(once.equals(twice), "idempotence");
    }

    @Property(tries = 250)
    void normalizedOutput(
            @ForAll("tags") List<String> xs
    ) {
        List<String> out = TagNormalization.normalize(xs);

        for (String tag : out) {
            check(!tag.isEmpty(), "không có nhãn rỗng");
            check(tag.equals(tag.strip()), "đã strip");
            check(tag.equals(
                    tag.toLowerCase(Locale.ROOT)),
                    "đã hạ chữ");
        }

        Set<String> unique = new HashSet<>(out);
        check(unique.size() == out.size(),
                "không có trùng");
        check(out.size() <= xs.size(),
                "không tạo nhãn mới");
    }

    @Property(tries = 250)
    void concatenationRelation(
            @ForAll("tags") List<String> xs,
            @ForAll("tags") List<String> ys
    ) {
        List<String> joined = Stream.concat(
                xs.stream(), ys.stream()
        ).toList();

        List<String> parts = Stream.concat(
                TagNormalization.normalize(xs).stream(),
                TagNormalization.normalize(ys).stream()
        ).toList();

        check(
                TagNormalization.normalize(joined)
                        .equals(TagNormalization.normalize(parts)),
                "normalize + concat"
        );
    }
}
~~~

### Những gì bộ generator kiểm tra được và chưa kiểm tra được

Tập nhãn nhỏ giúp property có khả năng gặp:

- Chuỗi rỗng, chỉ có whitespace.
- Cùng một nhãn xuất hiện nhiều lần.
- Một nhãn xuất hiện dưới dạng viết hoa/viết thường hoặc có khoảng trắng.
- List rỗng và list có nhiều phần tử.

Nó **chưa** kiểm tra sâu các ca Unicode như tổ hợp dấu, surrogate pair hoặc quy tắc case-folding theo ngôn ngữ. Nếu đó là yêu cầu sản phẩm, cần có **generator/đặc tả riêng** thay vì suy ra tính đúng Unicode từ bộ test ASCII.

Với `TagNormalization`, list rỗng **là input hợp lệ** (khác với `Nel`), vì vậy `ofMinSize(0)` có chủ đích. Shrinker có thể thử giảm độ dài tới 0, nhưng chỉ giữ ứng viên nếu property **vẫn thất bại**.

## 21. Shrinking với phép biến đổi: không mất điều kiện gây lỗi

Giả sử một implementation lỗi chỉ bỏ trùng **trước** khi chuyển chữ thường:

~~~java
import java.util.List;
import java.util.Locale;

static List<String> wrongNormalize(List<String> tags) {
    return tags.stream()
            .distinct() // Lỗi: "A" và "a" vẫn khác nhau ở đây.
            .map(String::strip)
            .map(s -> s.toLowerCase(Locale.ROOT))
            .filter(s -> !s.isEmpty())
            .toList();
}
~~~

Với:

~~~text
Input          : ["A", "a"]
Expected       : ["a"]
WrongNormalize : ["a", "a"]
~~~

Bộ shrink nên giữ ít nhất **hai đại diện khác nhau trước chuẩn hóa nhưng bằng nhau sau chuẩn hóa**. Nếu rút về `["A"]`, lỗi biến mất và không còn là counterexample.

Đây là ví dụ cho thấy **“mẫu ngắn hơn” chưa chắc “mẫu phản ví dụ”**. Không được giữ một ứng viên chỉ vì nó giảm kích thước; phải chạy lại property.

Một property mạnh bắt lỗi:

~~~java
List<String> input = List.of("A", "a");
List<String> result = wrongNormalize(input);

if (new java.util.HashSet<>(result).size()
        == result.size()) {
    throw new AssertionError(
            "Ví dụ cố ý lỗi không còn lỗi");
}

// Đúng: test trên implementation thực phải yêu cầu
// Set.size == result.size để xác minh không còn trùng.
~~~

Đừng dùng `wrongNormalize` trong sản phẩm; nó chỉ là **mutation minh họa**. Nếu parser hoặc normalizer xử lý dữ liệu nhạy cảm, phản ví dụ ghi vào log/test report cũng cần tránh lộ giá trị thô ngoài ý muốn.

## 22. Seed, replay và regression tests

Một framework property-based testing có thể báo:

~~~text
Property:  mapComposition
Seed:      <seed reported by the chosen framework>
Original:  Nel([17, -4, 0, 9])
Reduced:   Nel([0])
Left:      Nel([8])
Right:     Nel([6])
~~~

Đây là **mẫu báo cáo minh họa**, không phải output thực tế đã được đo của jqwik trên phiên bản cụ thể. Sau khi phát hiện bug:

1. Ghi **tên property, seed/cách replay, phiên bản framework, tham số generator**.
2. Lưu **input ban đầu** nếu hữu ích cho bối cảnh.
3. Lưu **input đã shrink** cùng actual/expected hoặc hai vế của luật.
4. Xác minh lỗi còn xảy ra khi chạy riêng với mẫu rút gọn.
5. Sửa implementation; giữ nguyên property nếu luật đúng.
6. Thêm **regression test cố định** từ mẫu rút gọn.
7. Chạy lại toàn bộ property suite, cả những test ví dụ ban đầu.

Ví dụ hồi quy từ bug `badMapTwice`, sau khi sửa `Nel.map`:

~~~java
import java.util.List;
import java.util.function.Function;

var xs = new NonEmptyListLab.Nel<>(List.of(0));
Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x * 2;

var left = xs.map(f).map(g);
var right = xs.map(f.andThen(g));

if (!left.equals(right)) {
    throw new AssertionError(
            "Regression: map composition trên Nel([0])");
}
~~~

**Seed không thay input hồi quy.** Khi version thư viện, generator, shrink hoặc thứ tự test thay đổi, cùng seed có thể tạo mẫu khác. Test cố định với `Nel([0])` bền hơn cho bug đã biết; generator vẫn cần thiết để khám phá lỗi mới.

## 23. Không dùng thư viện PBT thì có thể thực hành phần nào?

Nếu môi trường chưa cài jqwik, chương trình `NonEmptyListLab.java` ở mục 5 đã cung cấp các test ví dụ ban đầu. Ta còn có thể viết một **harness dùng `Random(seed)`** để thử nhiều input.

Lưu trong `SeededNelChecks.java`, đặt cùng package với `NonEmptyListLab`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.function.Function;

public final class SeededNelChecks {
    private SeededNelChecks() {}

    static NonEmptyListLab.Nel<Integer> generate(
            Random random
    ) {
        int size = 1 + random.nextInt(12);
        List<Integer> values = new ArrayList<>();

        for (int i = 0; i < size; i++) {
            values.add(random.nextInt(101) - 50);
        }

        return new NonEmptyListLab.Nel<>(values);
    }

    static void checkLaws(
            NonEmptyListLab.Nel<Integer> xs
    ) {
        Function<Integer, Integer> f = x -> x + 1;
        Function<Integer, Integer> g = x -> x * 2;

        if (!xs.map(Function.identity()).equals(xs)) {
            throw new AssertionError("map identity");
        }

        if (!xs.map(f).map(g)
                .equals(xs.map(f.andThen(g)))) {
            throw new AssertionError("map composition");
        }

        if (!xs.flatMap(NonEmptyListLab.Nel::one)
                .equals(xs)) {
            throw new AssertionError(
                    "flatMap right identity");
        }

        if (!xs.flatMap(NonEmptyListLab::expand)
                .flatMap(NonEmptyListLab::doubleOnly)
                .equals(xs.flatMap(x ->
                        NonEmptyListLab.expand(x)
                                .flatMap(
                                        NonEmptyListLab::doubleOnly)))) {
            throw new AssertionError(
                    "flatMap associativity");
        }
    }

    public static void main(String[] args) {
        long seed = 20261207L;
        Random random = new Random(seed);

        for (int trial = 0; trial < 1000; trial++) {
            var xs = generate(random);

            try {
                checkLaws(xs);
            } catch (AssertionError failure) {
                throw new AssertionError(
                        "seed=" + seed
                                + ", trial=" + trial
                                + ", xs=" + xs,
                        failure
                );
            }
        }

        System.out.println("PASS: 1000 generated samples");
    }
}
~~~

Hạn chế của harness này:

- Nó **không tự shrink**; khi lỗi, ta cần dùng helper shrink từ mục 12–13 hoặc rút dữ liệu thủ công.
- Generator là một kiểu sinh phân phối đơn giản; không tự báo thống kê theo lớp trường hợp.
- Các hàm thử cố định, không sinh callback đa dạng như `NelProperties`.
- Seed giúp tái hiện **cùng chuỗi random** khi thuật toán sinh, phiên bản và thứ tự gọi không đổi; không thay cho regression test cố định.
- 1.000 mẫu là tập hữu hạn, không chứng minh toàn bộ miền.

Cách này hữu ích để học bản chất property testing **trước khi dựa vào framework**. Khi dùng dự án có công cụ, jqwik giảm công viết harness và cung cấp cơ chế sinh/shrink/báo cáo chuyên dụng.

## 24. Trường hợp kiểm thử sai dù code container đúng

Khi một property fail, chưa chắc lỗi ở `Nel.map`. Hãy kiểm tra cả **phát biểu luật và điều kiện miền**.

### 24.1. Callback có tác dụng phụ

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> stateful = x ->
        x + calls.incrementAndGet();
~~~

Dùng `stateful` để kiểm tra map composition có thể gây sai do số lần gọi khác nhau, ngay cả khi `map` hoạt động đúng trên **các callback thuần**. Các luật Functor/Monad của bài lab được phát biểu cho các hàm thuần trong miền.

Một callback đếm số lần gọi **có thể hữu ích** như fixture để xác minh `map` chạy một lần trên mỗi phần tử, nhưng đó là một **test về cách thực thi/call count**, không phải tiền đề thích hợp cho luật đại số thuần.

### 24.2. Hàm có miền xác định hẹp

~~~java
Function<Integer, Integer> reciprocal =
        x -> 100 / x;
~~~

Nếu generator sinh `x=0`, callback ném `ArithmeticException`. Đó là **một lời gọi sai miền** của hàm `reciprocal`, không tự chứng minh `Nel.map` sai. Có thể giới hạn generator khác 0 hoặc viết test riêng kiểm tra cách `map` lan truyền exception.

### 24.3. Null và cấu trúc mutable

`Nel` cấm null; mapper trả null sẽ được từ chối. Đừng bắt luật map đúng với callback không thỏa hợp đồng. Với `Nel<List<Integer>>`, chỉ List bên ngoài do record giữ được copy; các item còn có thể mutable — cần bất biến sâu nếu muốn lập luận trên toàn object graph.

### 24.4. Overflow số học

Các hàm `x+1` và `x*2` trên `int` có ngữ nghĩa tràn 32 bit của Java. Nếu property muốn chứng minh một luật trên **số nguyên toán học không tràn**, hãy giới hạn miền hoặc dùng `Math.addExact`/`Math.multiplyExact` và kiểm tra lỗi tràn thành một hợp đồng riêng.

**Không nên sửa luật đúng chỉ để che một generator quá rộng hoặc callback không hợp lệ.** Định nghĩa lại miền một cách tường minh rồi kiểm tra đúng mục đích.

## 25. Mở rộng thực hành sang Result/Either hoặc State

Kiểu `Nel` giúp học Functor/Monad ở mức đơn giản. Trong ứng dụng thực tế, có thể chọn một **kiểu tổng** cho lỗi và giá trị thiếu:

~~~java
sealed interface Outcome<T, E>
        permits Success, Failure {}

record Success<T, E>(T value)
        implements Outcome<T, E> {}

record Failure<T, E>(E error)
        implements Outcome<T, E> {}
~~~

Một bài lab mở rộng là định nghĩa `map` và `flatMap` cho `Outcome` rồi kiểm thử:

- `map(identity, outcome) == outcome`.
- `map(g, map(f, outcome)) == map(g∘f, outcome)`.
- Với `Failure`, `map` và `flatMap` phải **giữ nguyên error**, không gọi callback thành công.
- Các luật Monad tương ứng với `success(x)` và các phép tính có thể thất bại, theo điều kiện và ngữ nghĩa đã định nghĩa.
- Generator cần sinh **cả Success và Failure**, không chỉ nhánh thành công.
- Shrinker phải giữ payload/error ở miền thích hợp; không làm mất mã lỗi cần chẩn đoán.

Nếu chọn **State<S,A>` mô phỏng phép chuyển trạng thái thuần, test cần kiểm tra cả hai thành phần **giá trị** và **state cuối**, không chỉ giá trị trả ra. Khi mô hình hóa side effect, một bộ luật chỉ so sánh `value` có thể bỏ qua lỗi thay đổi trạng thái.

Với bất kỳ kiểu nào, bước đầu luôn là **viết hợp đồng và phép so sánh kết quả** trước khi sinh dữ liệu.

## 26. Đánh đổi giữa kiểm thử luật và ví dụ nghiệp vụ

Một số tiêu chí nên dùng khi chọn phương pháp:

| Câu hỏi | Khi ưu tiên property laws | Khi ưu tiên ví dụ cụ thể |
| --- | --- | --- |
| Có cấu trúc đại số rõ? | Map/flatMap/concat, fold, normalization | Phép tính có một vài trường hợp theo quy định |
| Có nhiều đầu vào cùng quy tắc? | Sinh miền lớn, kiểm tra invariant | Những biên pháp lý hoặc hợp đồng cứng |
| Không có oracle toàn phần? | Metamorphic relations, luật hợp thành | Golden output cho vài mẫu đại diện |
| Lỗi cần giải thích ngắn? | Shrinking counterexample | Regression input nhỏ đã biết |
| Có hiệu ứng phức tạp? | Kiểm tra pure decision trong lõi | Integration test cho I/O/transaction |
| Cần phát hiện lỗi cài đặt? | Nhiều luật độc lập và generator đa dạng | Ví dụ mutation và oracle có chủ đích |

Property-based testing có chi phí:

- Xây generator đúng miền.
- Thiết kế shrinker cho cấu trúc khó.
- Tìm các luật đủ mạnh.
- Kiểm soát hiệu năng của test suite.
- Đảm bảo test có khả năng tái hiện.

Không nên tạo một DSL riêng phức tạp cho mỗi hàm nhỏ. Với bài toán đơn giản, vài test theo ví dụ cộng một luật idempotence có thể là mức đầu tư phù hợp.

## 27. Lộ trình thực hành theo từng chặng

### Chặng A — dựng kiểu và test đơn giản

- Tạo `NonEmptyListLab.java`.
- Thử tạo Nel với danh sách rỗng, với List mutable rồi sửa List nguồn.
- Kiểm tra `map`, `flatMap`, `concat` bằng ví dụ cụ thể.
- Đảm bảo kết quả `Nel` không rỗng và đối tượng nguồn không đổi.

**Tiêu chí đạt:** chương trình thông báo `PASS` và mọi lỗi input sai miền được từ chối theo hợp đồng.

### Chặng B — viết và chạy luật

- Viết Functor identity và composition.
- Viết Monad left/right identity và associativity.
- Viết concat associativity.
- Bổ sung property bảo toàn kích thước và per-element mapping.

**Tiêu chí đạt:** các luật có tên rõ ràng, kết quả so sánh theo value equality; không dùng callback có tác dụng phụ.

### Chặng C — sinh nhiều giá trị hợp lệ

- Viết `validNels()` với min size 1.
- Sinh số trong miền để không tạo overflow ngoài chủ đề.
- Chọn nhiều phép biến đổi thuần, không chỉ identity.
- Quan sát khả năng gặp singleton, list dài và phần tử trùng.

**Tiêu chí đạt:** generator không tạo giá trị vi phạm bất biến; property tests chạy trên nhiều mẫu.

### Chặng D — tìm và thu nhỏ lỗi

- Thay `map` đúng bằng `badMapTwice` trong một bài thử riêng.
- Thấy identity vẫn đúng nhưng composition sai.
- Dùng `shrinkCandidates` và `shrinkFailure` để rút về singleton.
- Ghi lại hai vế của luật, input và lý do lỗi.
- Sửa cài đặt, thêm regression test.

**Tiêu chí đạt:** người học giải thích được tại sao `Nel([0])` là phản ví dụ, nhưng `Nel([])` không hợp lệ.

### Chặng E — áp dụng cho phép biến đổi dữ liệu

- Viết `TagNormalization.normalize`.
- Kiểm tra ví dụ, idempotence, no blank, unique và luật ghép.
- Cố ý dùng `wrongNormalize` để quan sát lỗi từ `["A","a"]`.
- Mở rộng generator sang dữ liệu phức tạp khi có đặc tả rõ.

**Tiêu chí đạt:** phát hiện được cả bug trùng nhãn và implementation luôn trả rỗng; không nhầm luật yếu với đặc tả đầy đủ.

## 28. Rubric tự đánh giá kết quả

| Tiêu chí | Đạt nếu |
| --- | --- |
| **Miền dữ liệu** | Bất biến `Nel` rõ, constructor từ chối list rỗng/null |
| **Dữ liệu bất biến** | Không sửa nguồn; có defensive-copy test |
| **Luật Functor** | Identity + composition có test trên nhiều input/callback |
| **Luật Monad** | Left/right identity + associativity được phát biểu và kiểm tra |
| **Phép concat** | Phân biệt associativity với việc có identity rỗng |
| **Generator** | Sinh trực tiếp giá trị hợp lệ, đa dạng kích thước/số |
| **Shrinker** | Mọi ứng viên vẫn không rỗng, chỉ nhận ứng viên còn gây lỗi |
| **Sức phát hiện** | Bắt được mutation gọi mapper hai lần và đổi thứ tự |
| **Normalizer** | Idempotence, output invariant, thứ tự và golden example |
| **Tái hiện** | Có seed nếu dùng random, input đã shrink và regression test |
| **Báo cáo** | Nêu rõ luật, input, hai vế actual/expected, nguyên nhân |
| **Ranh giới hiệu ứng** | Không đọc clock/random/global trong các hàm đang kiểm tra luật |

Đánh giá nên dựa trên **độ rõ của hợp đồng và phản ví dụ**, không dựa chủ yếu vào số dòng code hay số lượng lần thử. Một generator ít mẫu nhưng tìm đúng bug có giá trị hơn 10.000 mẫu lặp vô nghĩa.

## 29. Bài tập vận dụng

**Bài 1 — bất biến của kiểu.** Vì sao `Nel([])` không hợp lệ? Những phương thức nào của `Nel` có thể dựa vào bất biến ấy?

**Bài 2 — defensive copy.** Tạo Nel từ một `ArrayList`, sau đó thêm phần tử vào List gốc. Tại sao Nel không được thay đổi? `List.copyOf` có sao chép sâu không?

**Bài 3 — map identity.** Với `Nel([-1,0,1])`, viết test cho `map(identity)==xs`. Vì sao test này không đủ bắt lỗi gọi mapper hai lần?

**Bài 4 — map composition.** Chọn `f(x)=x+1`, `g(x)=2x`. Kiểm tra hai vế composition trên nhiều Nel; giải thích việc sử dụng `f.andThen(g)`.

**Bài 5 — map length.** Viết property bảo đảm `map` giữ số phần tử, kể cả list có nhiều số trùng.

**Bài 6 — map oracle.** Với mọi chỉ số hợp lệ `i`, khẳng định phần tử thứ `i` sau `map(f)` bằng `f` áp dụng lên phần tử nguồn thứ `i`.

**Bài 7 — left identity.** Viết test `Nel.one(x).flatMap(expand)==expand(x)` cho nhiều số nhỏ.

**Bài 8 — right identity.** Vì sao `xs.flatMap(Nel::one)==xs`? Cài đặt sai nào có thể làm luật này thất bại?

**Bài 9 — associativity.** Viết hai vế của Monad associativity với `expand` và `doubleOnly`. Vì sao cần cùng miền và callback thuần?

**Bài 10 — semigroup.** Chứng minh bằng ví dụ `concat` kết hợp. Có `Nel([])` làm identity không? Vì sao?

**Bài 11 — generator.** Viết jqwik Arbitrary sinh các `Nel<Integer>` độ dài 1..12, số -50..50. Vì sao không nên sinh empty rồi lọc?

**Bài 12 — sinh callback.** Đề xuất bốn hàm thuần có thể dùng để kiểm tra composition và giải thích cặp nào dễ bộc lộ bug đổi thứ tự.

**Bài 13 — bug gọi mapper hai lần.** Tính hai vế composition cho `badMapTwice(Nel([0]))` với f=x+1 và g=2x. Vì sao identity vẫn đạt?

**Bài 14 — shrink.** Từ `Nel([17,-4,0,9])`, đề xuất ba ứng viên shrink hợp lệ. Vì sao không dùng `Nel([])`?

**Bài 15 — thước đo.** So sánh `Nel([100])` và `Nel([1])` theo độ dài và tổng trị tuyệt đối. Chọn thứ tự ưu tiên cho shrinker.

**Bài 16 — normalizer.** Viết `normalizeTags([" Java ","java"," FP ","fp"])` theo hợp đồng. Có được sắp xếp alphabet không?

**Bài 17 — idempotence.** Viết property `N(N(xs))==N(xs)`. Vì sao implementation luôn trả `[]` vẫn vượt qua?

**Bài 18 — concat relation.** Viết `N(xs++ys)==N(N(xs)++N(ys))`. Vì sao không được bỏ phép `N` cuối cùng ở vế phải?

**Bài 19 — normalization bug.** `wrongNormalize` gọi `distinct` trước khi hạ chữ. Tìm phản ví dụ hai phần tử và nêu property bắt được lỗi.

**Bài 20 — báo cáo hồi quy.** Viết báo cáo một bug gồm tên property, seed, input ban đầu, input sau shrink, hai vế của luật, cách sửa và regression test. Tại sao seed không thay test cố định?

### Gợi ý đối chiếu

1. Bất biến không rỗng cho phép `head` có phần tử và `flatMap` luôn nối được ít nhất một đoạn.
2. Phải chụp snapshot list; `List.copyOf` chỉ sao chép cấu trúc, không deep copy phần tử mutable.
3. `id(id(x))=x` nên bug map-twice có thể đạt identity.
4. `f.andThen(g)` nghĩa áp dụng f rồi g; hai vế phải bằng nhau khi map đúng.
5. `xs.map(f).size()==xs.size()`; không được dùng `distinct`.
6. Duyệt chỉ số của list nguồn, so sánh với output đã map.
7. `one` sinh một phần tử nên `flatMap(f)` trả chính `f(x)`.
8. Ghép các singleton theo thứ tự phục hồi danh sách; đảo/bỏ đoạn sẽ lỗi.
9. Cả hai vế là cùng một phép ghép các danh sách con với grouping khác.
10. Nối list kết hợp; danh sách rỗng không thuộc `Nel` nên không có identity rỗng trong miền.
11. `list().ofMinSize(1).ofMaxSize(12).map(Nel::new)`, tránh discard cao và shrink sai miền.
12. ID, +1, *2, negate; +1 và *2 không giao hoán, có ích để phát hiện bug.
13. Vế trái `Nel([8])`, phải `Nel([6])`; identity giữ nguyên khi áp hai lần.
14. Ví dụ `Nel([-4,0,9])`, `Nel([17,0,9])`, `Nel([17,-4,0])` hoặc giảm trị số; không xóa hết.
15. Cùng size=1 nhưng `[1]` có magnitude thấp hơn.
16. `["java","fp"]`; sắp xếp sẽ phá quy tắc giữ thứ tự lần xuất hiện đầu.
17. Vì `N([])==[]` nên hàm luôn trả rỗng thỏa luật yếu; cần golden output.
18. Hai nửa có thể trùng nhãn, cần chuẩn hóa sau ghép để bỏ trùng.
19. `["A","a"]` cho `["a","a"]`, vi phạm unique.
20. Lưu input rút gọn làm regression bền vững; seed có thể thay nghĩa khi framework/generator đổi.

## 30. Tổng kết và hướng mở rộng

Bài thực hành đã xây một vòng làm việc:

~~~text
Hợp đồng kiểu
    -> Luật cấu trúc
    -> Generator đúng miền
    -> Property đa dạng
    -> Phản ví dụ
    -> Shrinking giữ bất biến
    -> Regression test
    -> Sửa và kiểm tra lại
~~~

Qua `NonEmptyListLab`, bạn đã tiếp cận các luật Functor/Monad không phải bằng việc ghi nhớ công thức, mà bằng **một kiểu Java tự viết** cùng các mẫu cụ thể. Qua `TagNormalization`, bạn thấy một phép biến đổi nghiệp vụ cũng có thể có **luật idempotence, bất biến output và quan hệ hợp thành**, nhưng các luật trừu tượng phải đi kèm oracle/ví dụ đủ mạnh để bắt implementation luôn trả kết quả vô nghĩa.

Một vài hướng mở rộng:

- Tự xây `Result<T,E>` có `map`/`flatMap` và kiểm tra bảo toàn nhánh lỗi.
- Sinh cây nhị phân không rỗng, kiểm tra luật map/đệ quy và shrinking giữ cấu trúc cây.
- Sinh chuỗi lệnh cho reducer thuần; shrink mà không phá tiền điều kiện của state machine.
- Thử một bộ hàm có miền lớn hơn nhưng giới hạn overflow rõ.
- Tự thêm cơ chế phân loại mẫu, đo số ca singleton/list trùng và xem mutation nào bị phát hiện.
- So sánh thời gian chạy khi tăng `tries`/độ dài input để chọn mức CI phù hợp.

**Ghi nhớ:** Trong lập trình hàm, luật chỉ hữu ích khi ta biết **phép toán được định nghĩa thế nào và miền đầu vào là gì**. Hãy thiết kế generator sinh **giá trị hợp lệ theo cấu trúc**, chọn những property đủ mạnh để bắt lỗi thật, và shrink tới một đầu vào **đơn giản hơn nhưng vẫn thuộc miền và vẫn gây cùng thất bại**. Với callback thuần và dữ liệu bất biến, lỗi trở nên dễ tái hiện; với tác dụng phụ, trạng thái ẩn hoặc callback sai miền, chính các giả định của bài test phải được xem xét lại. Không có số lượng mẫu hữu hạn nào thay cho chứng minh hình thức, nhưng một bộ luật tốt cùng regression tests sẽ giúp việc refactor, hợp thành và mở rộng phần mềm đáng tin cậy hơn.







