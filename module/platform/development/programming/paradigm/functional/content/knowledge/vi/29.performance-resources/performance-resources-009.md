# Tổng hợp nhiều phép biến đổi để giảm cấu trúc trung gian

Một chương trình xử lý dữ liệu thường có chuỗi bước **lọc → biến đổi → chuẩn hóa → tổng hợp**. Viết mỗi bước thành một danh sách mới giúp dễ hiểu và dễ kiểm tra, nhưng cũng có thể tạo ra nhiều **cấu trúc trung gian** (*intermediate collections*) chỉ tồn tại để chuyển dữ liệu sang bước kế tiếp. Khi dữ liệu lớn, các danh sách ấy làm tăng cấp phát bộ nhớ, áp lực thu gom rác và số lượt duyệt dữ liệu.

Trong **Functional Programming**, kỹ thuật **hợp nhất các phép biến đổi** (*fusion*, đôi khi gọi là *deforestation* khi loại bỏ cấu trúc trung gian) giúp giữ **tính hợp thành của hàm** mà không bắt buộc phải hiện thực mỗi kết quả tạm thành một collection. Với Java, nhiều pipeline `Stream` đã có đặc tính **lazy**: các bước `map`, `filter` và một số phép biến đổi trung gian được nối lại và thực thi khi có **terminal operation**. Nhưng “dùng Stream” **không đồng nghĩa không cấp phát**, và không phải mọi phép biến đổi đều có thể hợp nhất tùy ý.

Bài học thuộc chương **Hiệu năng và tài nguyên** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ phân tích khi nào việc gộp nhiều phép biến đổi giảm cấu trúc trung gian mà vẫn giữ **ngữ nghĩa, tính thuần khiết, thứ tự, khả năng xử lý lỗi và đúng luật đại số**; đồng thời nhận biết giới hạn của `sorted`, `distinct`, `groupingBy`, short-circuit và xử lý song song.

Ví dụ chủ yếu dùng **Java 8**. Những tính năng ở phiên bản Java mới hơn sẽ được ghi rõ. Mục tiêu là suy luận về **thiết kế và chi phí thực**, không khẳng định một dạng cú pháp nhất định luôn nhanh hơn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **collection đã vật hóa** (*materialized collection*) với **phép biến đổi trung gian lazy** của Java Stream.
2. Giải thích vì sao chuỗi `map/filter/reduce` có thể hoạt động theo từng phần tử mà không tạo danh sách mới ở mỗi bước.
3. Vận dụng **map fusion**, **filter fusion** và gom phép biến đổi với bước tổng hợp, kèm điều kiện bảo toàn ngữ nghĩa.
4. Phân biệt **loại bỏ collection trung gian** với **loại bỏ mọi allocation** — điều thứ hai không được Java Stream cam kết.
5. Thiết kế một **single-pass aggregation** để tính nhiều chỉ số trong một lượt với accumulator đúng luật.
6. Nhận biết các rào cản hợp nhất: `sorted`, `distinct`, `limit`, `groupingBy`, truy cập nhiều lần và phép tính phụ thuộc thứ tự.
7. Đánh giá chi phí **boxing**, `flatMap`, closure, nguồn dữ liệu, I/O và parallel stream.
8. Kiểm thử tính tương đương trước/sau refactor, rồi đo bằng benchmark/profiler thay vì tối ưu theo cảm giác.

## 1. Cấu trúc trung gian đến từ đâu?

Giả sử ứng dụng có một danh sách các dòng mua hàng. Ta cần:

1. Chọn các dòng đang được áp dụng.
2. Tính thành tiền mỗi dòng.
3. Cộng tổng tiền các dòng đã chọn.

Cách dễ viết bằng những vòng lặp và danh sách tạm:

```java
List<Line> selected = new ArrayList<>();
for (Line line : lines) {
    if (line.isActive()) {
        selected.add(line);
    }
}

List<Long> amounts = new ArrayList<>();
for (Line line : selected) {
    amounts.add(line.amountCents());
}

long total = 0L;
for (Long amount : amounts) {
    total = Math.addExact(total, amount);
}
```

Đoạn này dùng hai kiểu `Line`/`lines` minh họa; định nghĩa hoàn chỉnh xuất hiện ở phần 3.

**Kết quả đúng nhưng có hai cấu trúc trung gian:**

- `selected` giữ tham chiếu tới các dòng được chọn.
- `amounts` giữ các đối tượng `Long` đã được boxing.

Nếu có `n` dòng, `m` dòng hợp lệ, bộ nhớ các danh sách tạm tăng theo `m`; còn nguồn `lines` ban đầu vẫn tồn tại. Chỉ sau khi tính xong tổng, chương trình mới không cần các danh sách tạm nữa.

### 1.1. “Trung gian” khác “đầu ra cần lưu”

Không phải mọi collection là lãng phí:

- Nếu API cần trả **danh sách những dòng đã lọc**, đó là một **kết quả** có chủ đích.
- Nếu một bước khác cần đọc `selected` nhiều lần với cùng dữ liệu, giữ danh sách ấy có thể **tránh tính lại**.
- Nếu chỉ cần **một số tổng**, việc dựng `selected` rồi `amounts` thường không tạo thêm giá trị nghiệp vụ.

**Câu hỏi chính:** dữ liệu được lưu trung gian vì **hợp đồng kết quả** hay chỉ vì **cách ta chia nhỏ mã nguồn**?

### 1.2. Hai sơ đồ xử lý

```text
Vật hóa từng bước:

List<Line>
    |
    v
filter --> List<Line> tạm
               |
               v
        map --> List<Long> tạm
                          |
                          v
                         sum --> long

Pipeline lazy:

List<Line> --> filter --> mapToLong --> reduce --> long
                  \         /
               xử lý theo từng phần tử
               (không có List tạm ở hai bước)
```

Sơ đồ thứ hai nói về **cấu trúc do người lập trình yêu cầu**. JVM vẫn có thể cấp phát đối tượng pipeline, lambda, boxing ở những bước khác hoặc buffer cho một số thao tác.

## 2. “Fusion” và “deforestation” nghĩa là gì?

**Fusion** là hợp nhất các phép biến đổi hoặc cách thực thi của chúng để tránh xây một giá trị trung gian không cần thiết, trong khi vẫn bảo toàn kết quả theo **hợp đồng đã chọn**.

Trong tài liệu về lập trình hàm, **deforestation** thường chỉ các biến đổi chương trình loại bỏ những cấu trúc dữ liệu trung gian — đặc biệt chuỗi list-producing/list-consuming transformations.

Một biểu thức khái niệm:

\[
\operatorname{sum}(
    \operatorname{map}(f,\operatorname{filter}(p,xs))
)
\]

có thể được thực hiện theo từng phần tử:

```text
for each x:
    if p(x):
        accumulate f(x)
```

thay vì tạo trọn danh sách sau `filter` và sau `map`. Điểm quan trọng là **chúng ta vẫn giữ ba trách nhiệm logic**: kiểm tra `p`, tính `f` và tổng hợp; chỉ thay **cách bố trí thực thi/bộ nhớ**.

### 2.1. Hai nghĩa cần phân biệt

1. **Hợp nhất ở cấp biểu thức:** thay `map(f).map(g)` bằng một `map(g ∘ f)`, hoặc ghép nhiều predicate.
2. **Hợp nhất ở cấp thực thi:** một pipeline lazy có thể áp dụng nhiều bước lên từng phần tử **mà không vật hóa danh sách giữa các bước**, dù mã vẫn giữ nhiều lời gọi `map` và `filter`.

Java Stream thường đạt lợi ích loại bỏ collection trung gian **mà không cần tự viết một lambda khổng lồ**. Việc gộp mọi phép biến đổi bằng tay chưa chắc tăng hiệu năng và có thể giảm khả năng đọc.

### 2.2. Lợi ích kỳ vọng và chi phí còn lại

| Yếu tố | Vật hóa nhiều List | Pipeline stateless + terminal reduction |
|---|---|---|
| Số lượt quét dữ liệu | Có thể nhiều lượt | Có thể một lượt xử lý |
| Bộ nhớ của List tạm | Tăng theo số phần tử giữ lại | Không cần các List tạm đó |
| Allocation của pipeline | Không bắt buộc dùng Stream | Có thể có đối tượng pipeline/lambda |
| Boxing | Dễ xuất hiện với `List<Long>` | Có thể tránh bằng `LongStream` |
| Khả năng đọc | Bước nào cũng có tên/List rõ | Hợp thành ngắn, cần tên hàm phù hợp |
| Dùng lại kết quả giữa bước | Dễ | Muốn dùng lại cần vật hóa hoặc chạy lại |
| Thứ tự/side effect | Lộ rõ theo vòng lặp | Phải tuân hợp đồng Stream |

Đây là **những hướng đánh đổi**, không phải số liệu benchmark. Hiệu năng thực còn phụ thuộc JDK, JIT, dữ liệu và terminal operation.

## 3. Ví dụ Java 8 hoàn chỉnh: ba cách tính cùng kết quả

Đặt toàn bộ đoạn sau vào một file **`FusionDemo.java`**. Chương trình dùng tiền dạng **cent nguyên** và kiểm tra tràn số bằng `Math.multiplyExact`/`Math.addExact`, tránh dùng `double` cho tổng tiền. Các giá trị đầu vào không âm; nếu tổng hoặc tích vượt `long`, chương trình ném ngoại lệ thay vì âm thầm quay vòng.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public final class FusionDemo {
    private FusionDemo() {}

    static final class Line {
        private final boolean active;
        private final long quantity;
        private final long unitPriceCents;

        Line(boolean active, long quantity, long unitPriceCents) {
            if (quantity < 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
            this.active = active;
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }

        boolean isActive() {
            return active;
        }

        long amountCents() {
            return Math.multiplyExact(quantity, unitPriceCents);
        }
    }

    // Cách 1: hai collection trung gian được vật hóa.
    static long eager(List<Line> lines) {
        List<Line> selected = new ArrayList<>();
        for (Line line : lines) {
            if (line.isActive()) {
                selected.add(line);
            }
        }

        List<Long> amounts = new ArrayList<>();
        for (Line line : selected) {
            amounts.add(line.amountCents());
        }

        long sum = 0L;
        for (Long amount : amounts) {
            sum = Math.addExact(sum, amount);
        }
        return sum;
    }

    // Cách 2: pipeline lazy, không cần hai List tạm.
    static long fusedStream(List<Line> lines) {
        return lines.stream()
                .filter(Line::isActive)
                .mapToLong(Line::amountCents)
                .reduce(0L, Math::addExact);
    }

    // Cách 3: vòng lặp một lượt, không có List tạm.
    static long singleLoop(List<Line> lines) {
        long sum = 0L;
        for (Line line : lines) {
            if (line.isActive()) {
                sum = Math.addExact(sum, line.amountCents());
            }
        }
        return sum;
    }

    // Một collector tích lũy nhiều chỉ số trong cùng một lượt.
    static final class Summary {
        private long totalCents;
        private long selectedCount;

        void accept(Line line) {
            if (line.isActive()) {
                totalCents = Math.addExact(
                        totalCents, line.amountCents()
                );
                selectedCount = Math.addExact(selectedCount, 1L);
            }
        }

        void combine(Summary other) {
            totalCents = Math.addExact(
                    totalCents, other.totalCents
            );
            selectedCount = Math.addExact(
                    selectedCount, other.selectedCount
            );
        }

        long totalCents() {
            return totalCents;
        }

        long selectedCount() {
            return selectedCount;
        }
    }

    static Summary summarize(List<Line> lines) {
        return lines.stream().collect(
                Summary::new,
                Summary::accept,
                Summary::combine
        );
    }

    static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Line> lines = Arrays.asList(
                new Line(true, 2L, 1_000L),
                new Line(false, 1L, 9_000L),
                new Line(true, 3L, 450L),
                new Line(true, 1L, 500L)
        );

        long a = eager(lines);
        long b = fusedStream(lines);
        long c = singleLoop(lines);

        require(a == 3_850L, "Expected total");
        require(a == b && b == c, "Methods differ");

        Summary summary = summarize(lines);
        require(summary.totalCents() == 3_850L, "Wrong sum");
        require(summary.selectedCount() == 3L, "Wrong count");

        require(
                fusedStream(java.util.Collections.<Line>emptyList())
                        == 0L,
                "Empty input should produce zero"
        );

        System.out.println("All methods agree: " + a);
    }
}
```

### 3.1. Điều gì đã thay đổi?

Cả ba cách có cùng **ý nghĩa nghiệp vụ**: tính tổng tiền của dòng active. Cách `eager` tạo thêm hai danh sách tạm; `fusedStream` và `singleLoop` không tạo chúng.

Trong `fusedStream`:

- `filter` quyết định dòng nào được đi tiếp.
- `mapToLong` chỉ tính thành tiền cho dòng còn lại và trả luồng giá trị `long` nguyên thủy.
- `reduce` cộng trực tiếp từng giá trị vào tổng.

`Summary` biểu diễn một nhu cầu khác: tính **tổng tiền và số dòng được chọn cùng lúc**. Nó tích lũy trạng thái **bên trong collector**, không phát hành mỗi số lượng vào một list trung gian.

### 3.2. Giới hạn miền số của ví dụ

Vì số lượng, đơn giá và thành tiền đều **không âm**, khi tổng cuối biểu diễn được bằng `long`, mọi tổng từng phần cũng nằm trong miền đó. Nếu một tích hoặc tổng vượt `long`, `Math.*Exact` ném lỗi. Đây là cách **phát hiện dữ liệu không nằm trong miền hợp đồng**, không phải giải pháp tính tiền có độ lớn tùy ý.

Nếu nghiệp vụ yêu cầu tổng chính xác không giới hạn, cân nhắc `BigInteger` hoặc mô hình tiền tệ phù hợp. Khi refactor sang `mapToLong(...).sum()`, cần chú ý `LongStream.sum()` **không kiểm tra tràn như `Math.addExact`**; hai cách không còn tương đương đối với đầu vào gây overflow.

### 3.3. Một lượt duyệt không nhất thiết có tốc độ tốt nhất

`singleLoop` có thể được JIT tối ưu tốt nhờ cấu trúc đơn giản. `fusedStream` diễn đạt pipeline khai báo rõ nhưng có chi phí tạo/điều phối Stream. `eager` có thêm danh sách, song việc giữ dữ liệu trung gian đôi khi có ích nếu phải dùng lại nhiều lần. **Phải đo trên dữ liệu thật** trước khi quyết định cách nhanh hơn.

## 4. `Stream` lazy: khi nào các bước thực sự chạy?

Một phép biến đổi trung gian trả **Stream mới về mặt API**, không trả `List`:

```java
java.util.stream.Stream<String> pipeline =
        java.util.stream.Stream.of(" A ", "", " B ")
                .map(String::trim)
                .filter(s -> !s.isEmpty());

// Đến đây chưa có terminal operation tiêu thụ nguồn.
long count = pipeline.count();

System.out.println(count); // 2
```

Các thao tác trung gian ở đây là **lazy**: pipeline mô tả việc xử lý, còn terminal operation `count` kích hoạt tiêu thụ. Java có thể tối ưu cách thực hiện theo hợp đồng; không nên dựa vào **số lần hoặc thứ tự callback** để thực hiện logic nghiệp vụ có tác dụng phụ.

### 4.1. Một hình dung phù hợp cho Stream tuần tự

Với các thao tác **stateless** `filter` và `map`, ta có thể hình dung:

```text
Đọc phần tử #1 -> filter -> map -> đưa vào reduce
Đọc phần tử #2 -> filter (false) -> bỏ qua
Đọc phần tử #3 -> filter -> map -> đưa vào reduce
...
```

Thay vì:

```text
filter toàn bộ nguồn -> materialize List
map toàn bộ List      -> materialize List
reduce List           -> kết quả
```

Việc lười đánh giá cho phép **đường đi theo phần tử** trong nhiều pipeline, giúp tránh List trung gian. Tuy nhiên, đây không phải bảo đảm rằng mọi pipeline Java đều hoạt động theo đúng một trình tự callback cố định; các thao tác stateful, short-circuit và parallel stream làm hành vi thực thi phức tạp hơn.

### 4.2. Terminal operation vẫn có thể tạo cấu trúc lớn

```java
List<String> selected = java.util.stream.Stream
        .of(" A ", "", " B ")
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .collect(java.util.stream.Collectors.toList());
```

Không có List tạm giữa `map` và `filter`, nhưng `collect(toList())` **cố ý tạo danh sách kết quả**. Nếu mục tiêu là trả danh sách, đó là bộ nhớ cần thiết. Nếu mục tiêu chỉ là đếm, có thể dùng `count()` mà không phải gom toàn bộ phần tử.

### 4.3. Một Stream không được tiêu thụ hai lần

```java
java.util.stream.Stream<String> names =
        java.util.stream.Stream.of("Lan", "An");

long count = names.count();

// PHẢN VÍ DỤ:
// long secondCount = names.count();
// IllegalStateException: Stream đã được vận hành/đóng.
```

Nếu cần hai phép tổng hợp:

- **Tạo pipeline mới từ nguồn có thể duyệt lại**; hoặc
- **Thu gom cả hai chỉ số trong một lượt**, nếu chi phí/bất biến phù hợp; hoặc
- **Vật hóa dữ liệu** khi phải dùng lại nhiều lần và việc lưu là lựa chọn có chủ đích.

Không “cache Stream” như một tập kết quả dùng lại tùy ý.

## 5. Map fusion: hợp thành nhiều hàm biến đổi

Giả sử `f : A → B` và `g : B → C`. Ở mức giá trị, hai phép `map` liên tiếp có thể hợp thành:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

Ví dụ Java 8:

```java
import java.util.function.Function;
import java.util.stream.Stream;

Function<String, String> normalize = String::trim;
Function<String, Integer> length = String::length;

int separate = Stream.of("  Lan ")
        .map(normalize)
        .map(length)
        .findFirst()
        .get(); // 3

int composed = Stream.of("  Lan ")
        .map(normalize.andThen(length))
        .findFirst()
        .get(); // 3
```

Ở đây hai nguồn Stream được tạo **riêng**, vì mỗi Stream chỉ được tiêu thụ một lần.

### 5.1. Vì sao phải nêu giả thiết?

Việc suy luận trên **giá trị** đơn giản nhất khi:

- `f` và `g` **thuần khiết**, không sửa trạng thái ngoài.
- Các hàm **toàn phần** trong miền được xét và kết quả đáp ứng hợp đồng null/kiểu.
- Người gọi chỉ cần kết quả biến đổi chứ không dựa vào thời điểm gọi callback.
- Không có phép quan sát tác dụng phụ giữa hai bước được xem là một phần hợp đồng.

Với `Stream.map`, callback có thể trả `null`; một `map` sau đó có thể nhận null. Khác với `Optional.map`, `Stream.map` **không tự chuyển null thành empty**. Khi chuyển đổi các kiểu container, phải xét **ngữ nghĩa thực của container đó**, không áp dụng luật theo tên phương thức một cách máy móc.

### 5.2. Có nhất thiết gộp thành một `map` không?

**Không.** Java Stream đã có thể nối các thao tác stateless mà không dựng List giữa chúng. Việc dùng `andThen` hoặc lambda gộp có thể thay đổi overhead của callback trên một implementation/JIT cụ thể, nhưng cũng có thể không tạo khác biệt đáng kể.

Hai bước có tên rõ:

```java
stream.map(this::validateAndNormalize)
      .map(this::toDomainValue)
```

đôi khi dễ đọc, dễ kiểm thử từng bước hơn một biểu thức lambda dài. **Hợp nhất cấu trúc dữ liệu không bắt buộc hợp nhất mọi hàm ở cấp mã nguồn**.

## 6. Filter fusion: ghép các điều kiện

Với các predicate `p` và `q` thuần khiết:

\[
\operatorname{filter}(q,\operatorname{filter}(p,xs))
=\operatorname{filter}(x\mapsto p(x)\land q(x),xs).
\]

Trong Java:

```java
java.util.List<String> input = java.util.Arrays.asList(
        "  alpha ", " ", "  beta ", "x"
);

long separate = input.stream()
        .filter(s -> !s.trim().isEmpty())
        .filter(s -> s.trim().length() >= 4)
        .count();

long combined = input.stream()
        .filter(s ->
                !s.trim().isEmpty()
                && s.trim().length() >= 4
        )
        .count();

System.out.println(separate == combined); // true
```

### 6.1. Giữ đúng thứ tự điều kiện

Trong Java, `&&` **short-circuit**: nếu điều kiện trái sai, điều kiện phải không được đánh giá. Chuỗi hai `filter` cũng bỏ qua callback filter sau nếu phần tử không vượt filter trước.

Nếu một predicate có chi phí lớn, việc đặt predicate rẻ trước có thể có ích, nhưng **không được tùy ý hoán đổi** nếu chúng phụ thuộc thứ tự, có thể ném lỗi hoặc có tác dụng phụ được quan sát:

```java
// Có thể an toàn nếu chỉ đọc số nguyên và đầu vào khác null:
.filter(n -> n != null)
.filter(n -> n > 0)

// KHÔNG tương đương với:
.filter(n -> n > 0) // NPE nếu n == null.
.filter(n -> n != null)
```

Mục tiêu tối ưu không cho phép thay đổi cách xử lý null, ngoại lệ và điều kiện tiền đề.

### 6.2. Gộp predicate có chắc giảm số lần tính?

Không nhất thiết. Ở ví dụ `input`, biểu thức `trim()` được gọi **hai lần** cho chuỗi không rỗng. Nếu chuẩn hóa tốn chi phí, có thể hợp nhất theo thứ tự:

```java
long count = input.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .filter(s -> s.length() >= 4)
        .count();
```

Ở đây **trim một lần cho mỗi phần tử** rồi dùng kết quả đã biến đổi. Ta đã thay đúng các predicate dựa trên chuỗi gốc bằng predicate trên chuỗi đã trim, nên cần kiểm tra rõ kết quả mới vẫn đúng ý định.

## 7. Không phải mọi thay đổi thứ tự `map` và `filter` đều đúng

Xét hai pipeline:

```java
// A: lọc theo giá trị gốc, rồi biến đổi.
stream.filter(p).map(f)

// B: biến đổi, rồi lọc theo giá trị mới.
stream.map(f).filter(q)
```

Hai pipeline **chỉ tương đương** nếu với mọi `x` trong miền, quy tắc `p(x)` tương ứng chính xác với `q(f(x))`, và việc đánh giá/ngoại lệ/tác dụng phụ có cùng hợp đồng cần bảo toàn.

### 7.1. Một phản ví dụ dễ thấy

```java
java.util.List<Integer> numbers =
        java.util.Arrays.asList(-2, 1, 3);

java.util.List<Integer> first = numbers.stream()
        .filter(x -> x > 0)
        .map(Math::abs)
        .collect(java.util.stream.Collectors.toList());
// [1, 3]

java.util.List<Integer> second = numbers.stream()
        .map(Math::abs)
        .filter(x -> x > 0)
        .collect(java.util.stream.Collectors.toList());
// [2, 1, 3]
```

Đưa `map(Math::abs)` lên trước làm giá trị âm trở thành dương trước khi kiểm tra, vì vậy **thay đổi tập phần tử được giữ**.

### 7.2. Không được tính `f(x)` hai lần chỉ để dời filter

Một biến đổi thiếu cẩn trọng:

```java
// Không nên mặc định thay map(f).filter(q) bằng:
stream.filter(x -> q.test(f.apply(x))).map(f);
```

Đối với phần tử vượt điều kiện, `f` bị gọi **hai lần**. Nếu `f` tốn chi phí, cách mới chậm hơn; nếu có I/O, random hoặc mutable state thì hành vi còn có thể thay đổi. Cách đúng thường là **map một lần rồi filter trên kết quả**:

```java
stream.map(f).filter(q)
```

Đây đã là pipeline **không cần tạo danh sách trung gian** khi thực thi stateless.

## 8. `flatMap`: làm phẳng nguồn lồng nhau không cần tạo danh sách phẳng

Giả sử có danh sách các nhóm số:

```java
java.util.List<java.util.List<Integer>> batches =
        java.util.Arrays.asList(
                java.util.Arrays.asList(1, 2),
                java.util.Arrays.asList(3),
                java.util.Arrays.asList(4, 5)
        );
```

Nếu mục tiêu là **tổng của tất cả số chẵn**, không cần tạo một `List<Integer>` phẳng:

```java
int totalEven = batches.stream()
        .flatMap(java.util.List::stream)
        .filter(x -> x % 2 == 0)
        .mapToInt(Integer::intValue)
        .sum();

System.out.println(totalEven); // 2 + 4 = 6
```

`flatMap` chuyển mỗi danh sách con thành một Stream rồi nối các phần tử về mặt logic; terminal `sum` tiêu thụ phần tử. Ở đây không có bước `collect(toList())` giữa làm phẳng và tính tổng.

### 8.1. Vẫn có thể có allocation

`flatMap(List::stream)` có thể tạo đối tượng Stream con và các cấu trúc thực thi liên quan; nó **không bảo đảm zero allocation**. Lợi ích chính ở đây là **không cấp phát một danh sách phẳng chứa mọi phần tử** chỉ để tính tổng.

Nếu mỗi input chỉ tạo **một** output, `map` thường diễn đạt đúng hơn `flatMap(x -> Stream.of(f(x)))`, vì cách thứ hai thêm một tầng Stream không cần thiết.

### 8.2. Nếu cần giữ mọi phần tử phẳng

```java
java.util.List<Integer> all = batches.stream()
        .flatMap(java.util.List::stream)
        .collect(java.util.stream.Collectors.toList());
```

Lúc này danh sách `all` là **đầu ra có chủ đích**, không phải một cấu trúc tạm có thể xóa mà không đổi hợp đồng.

### 8.3. Nguồn rỗng và null

`flatMap` có thể xử lý Stream con rỗng mà không tạo phần tử kết quả. Nhưng nếu danh sách con `null` và mapper gọi `List::stream`, nó có thể ném `NullPointerException`; Stream lazy **không tự biến dữ liệu lỗi thành hợp lệ**.

Nên chuẩn hóa hoặc báo lỗi tại ranh giới:

```java
// Chỉ lọc null nếu hợp đồng cho phép bỏ nhóm null.
long total = batches.stream()
        .filter(java.util.Objects::nonNull)
        .flatMap(java.util.List::stream)
        .count();
```

Nếu null nghĩa là **dữ liệu không hợp lệ**, nên báo lỗi thay vì âm thầm bỏ.

## 9. Gộp phép biến đổi với `reduce` hoặc phép tổng hợp chuyên biệt

Nếu kết quả cuối là một con số, chuỗi, tập hoặc bản tóm tắt, terminal operation có thể giúp **tiêu thụ giá trị ngay khi được tạo**, tránh lưu toàn bộ các giá trị tạm.

```java
// Một lượt qua các phần tử đủ điều kiện.
long total = lines.stream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .reduce(0L, Math::addExact);
```

Đây là dạng **map/filter fusion với reduction** ở cấp thực thi. Chữ ký vẫn giữ rõ các bước nghiệp vụ.

### 9.1. Chọn `sum`, `count`, `max` khi phù hợp

```java
long count = lines.stream()
        .filter(Line::isActive)
        .count();

java.util.OptionalLong maximum = lines.stream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .max();
```

`max` trả `OptionalLong` vì có thể không có phần tử active; dùng `0` làm mặc định không phải lúc nào cũng đúng nếu miền dữ liệu khác.

`LongStream.sum()` rất tiện nhưng có ngữ nghĩa phép cộng `long` thông thường, **không kiểm tra overflow**. Nếu yêu cầu tổng chính xác hoặc kiểm tra tràn, chọn `reduce(0L,Math::addExact)` trong miền phù hợp hoặc sử dụng kiểu số đáp ứng yêu cầu.

### 9.2. `mapToInt`/`mapToLong` giảm boxing không cần thiết

```java
// Stream<Integer> -> boxing cho giá trị số.
long boxedSum = values.stream()
        .map(x -> x * 2)
        .mapToLong(Integer::longValue)
        .sum();

// IntStream: xử lý kiểu nguyên thủy.
long primitiveSum = values.stream()
        .mapToInt(Integer::intValue)
        .map(x -> x * 2)
        .asLongStream()
        .sum();
```

`values` ở đây là `List<Integer>` từ nguồn ví dụ. Cả hai cách đọc đối tượng `Integer` từ nguồn có sẵn; pipeline thứ hai giúp **tránh tạo Integer mới cho kết quả map**. Nếu phép nhân `x * 2` tràn `int`, cả hai vẫn có thể cho kết quả sai miền toán học; nếu cần nhân chính xác và nới kiểu trước, dùng `mapToLong(x -> 2L * x)`.

**Đừng tự động đổi sang primitive stream nếu người gọi cần `null`, một kiểu số tùy ý hoặc đối tượng kết quả có ý nghĩa khác.**

## 10. Một lượt để tính nhiều chỉ số: `collect` và accumulator riêng

Nếu cần **count, total, min, max** cùng một nguồn, một cách ngây thơ là:

```java
long count = lines.stream().filter(Line::isActive).count();
long sum = lines.stream().filter(Line::isActive)
        .mapToLong(Line::amountCents).sum();
long max = lines.stream().filter(Line::isActive)
        .mapToLong(Line::amountCents).max().orElse(0L);
```

Đây là **ba lượt duyệt nguồn**, mặc dù không nhất thiết tạo danh sách tạm. Nếu nguồn lớn, phép tính mỗi dòng nặng hoặc nguồn không thể duyệt lại, ta có thể chọn một **bản tóm tắt nhiều trường**.

### 10.1. Dùng `LongSummaryStatistics` (Java 8)

```java
java.util.LongSummaryStatistics stats = lines.stream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .summaryStatistics();

System.out.println(stats.getCount());
System.out.println(stats.getSum());
System.out.println(stats.getMin());
System.out.println(stats.getMax());
System.out.println(stats.getAverage());
```

`summaryStatistics()` tính nhiều chỉ số trong một terminal operation. Với dữ liệu rỗng, cần kiểm tra `getCount() == 0` trước khi diễn giải min/max như giá trị nghiệp vụ; giá trị mặc định cho min/max theo API không có nghĩa là có phần tử thật.

**Lưu ý số học:** `LongSummaryStatistics` sử dụng tích lũy theo kiểu `long`, nên phải kiểm tra yêu cầu overflow. `getAverage()` trả `double`, có thể không phù hợp cho tính tiền cần độ chính xác/làm tròn đặc biệt.

### 10.2. Collector chuyên biệt khi chỉ số mang quy tắc nghiệp vụ

Trong ví dụ `FusionDemo`, lớp `Summary` tích lũy:

```java
static Summary summarize(List<Line> lines) {
    return lines.stream().collect(
            Summary::new,
            Summary::accept,
            Summary::combine
    );
}
```

`Summary::accept` tính và cộng **chỉ cho dòng active**. Đây là một lượt duyệt, không cần ba Stream riêng và không phải giữ các số tiền tạm.

Collector được phép dùng **container mutable nội bộ**, miễn mỗi lần supplier cấp một container thích hợp, combiner gộp đúng và accumulator không can thiệp vào nguồn. Không nên ép `reduce` với **một ArrayList mutable dùng chung** làm identity.

### 10.3. “Một lượt” vẫn phải có hợp đồng nhất quán

Nếu cần tính **giá trị trung bình**, lưu `(sum,count)` rồi chia **sau khi tổng hợp**; không lấy trung bình hai trung bình của các nhóm khác kích thước.

Với tiền, một summary chứa `long sum` và `long count` có thể phù hợp nếu miền giá trị được kiểm soát; với giá trị quá lớn, dùng `BigInteger` hoặc kiểu tiền tệ phù hợp. Đổi từ nhiều lượt sang một lượt **không được đổi quy tắc làm tròn, cách tính thiếu dữ liệu hoặc giá trị mặc định**.

## 11. Cùng một lượt duyệt nhưng phải đúng luật khi chạy song song

Một collector tích lũy nhiều chỉ số có thể được dùng trong xử lý song song **nếu** supplier, accumulator và combiner tuân hợp đồng. Với `Summary` trong ví dụ hoàn chỉnh:

```java
Summary result = lines.parallelStream().collect(
        Summary::new,
        Summary::accept,
        Summary::combine
);
```

Điểm cần lưu ý:

1. `Summary::new` tạo một **đối tượng mới mỗi lần được yêu cầu**, không trả một biến `static` dùng chung.
2. `accept` chỉ sửa container do lần thu gom đó quản lý, không sửa `Line` hay danh sách nguồn.
3. `combine` nhận hai bản tóm tắt, gộp đủ **totalCents** và **selectedCount**.
4. Phép cộng theo thành phần có **tính kết hợp** trong miền các kết quả thành công mà không tràn.
5. Nếu phép gộp cần giữ thứ tự, thứ tự encounter order và hợp đồng Collector phải được xét riêng.

### 11.1. Phản ví dụ: một accumulator dùng chung

```java
Summary shared = new Summary();

// PHẢN VÍ DỤ: không dùng supplier như sau.
// lines.parallelStream().collect(
//         () -> shared,
//         Summary::accept,
//         Summary::combine
// );
```

Supplier có thể được gọi nhiều lần; trả lại cùng `shared` khiến nhiều task cùng sửa một container, có thể gây race hoặc **tự gộp với chính nó**. Dù việc cập nhật riêng lẻ được khóa, chương trình vẫn phải chứng minh **identity, ownership và phép gộp** đúng.

### 11.2. Vì sao không dùng `reduce` với một `ArrayList` mutable?

`reduce(identity, accumulator, combiner)` mô hình hóa **giá trị** và giả định identity là giá trị trung hòa. Nếu accumulator sửa chính danh sách identity, các phần có thể chia sẻ tham chiếu; giả thiết đại số bị phá vỡ.

`collect` khác ở chỗ nó có **supplier** tạo container tích lũy, vì vậy phù hợp hơn khi kết quả cần một builder mutable. Sau khi collect, nếu API cần snapshot bất biến, hãy tạo **bản sao bảo vệ** ở ranh giới thích hợp.

### 11.3. Không đánh đổi tính đúng để tiết kiệm một lượt duyệt

Ví dụ phép gộp:

```java
(a, b) -> (a + b) / 2
```

không phải cách gộp trung bình hợp lệ cho các nhóm khác kích thước, vì nó **không kết hợp**. Nếu muốn một lượt tính average, giữ `sum` và `count` rồi chia **một lần ở cuối**.

Tương tự, phép cộng `double` của Java có sai số phụ thuộc cách nhóm. Việc sử dụng parallel collector có thể làm kết quả khác tuần tự ở các chữ số thấp. Tùy yêu cầu, cần thuật toán/kiểu số có bảo đảm phù hợp hoặc một chính sách sai số rõ ràng.

## 12. Các rào cản: `sorted`, `distinct` và thao tác stateful

Không phải mọi intermediate operation đều xử lý hoàn toàn theo từng phần tử mà **không cần giữ trạng thái**.

| Thao tác | Đặc tính chính | Hệ quả tài nguyên |
|---|---|---|
| `map` | Thường stateless | Không phải tự tạo List kết quả |
| `filter` | Thường stateless | Không phải tự tạo List kết quả |
| `mapToLong` | Stateless, kiểu nguyên thủy | Có thể tránh boxing giá trị biến đổi |
| `flatMap` | Làm phẳng nhiều nguồn con | Có thể tạo Stream con; không phải tạo List phẳng |
| `sorted` | **Stateful**, cần biết thứ tự tổng thể | Thường phải giữ nhiều phần tử để sắp xếp |
| `distinct` | **Stateful**, cần biết phần tử đã thấy | Thường cần cấu trúc tra cứu các giá trị phân biệt |
| `limit`/`skip` | Phụ thuộc vị trí/thứ tự khi nguồn ordered | Có thể tạo chi phí phối hợp trong parallel |
| `collect(toList())` | Terminal materialization | Tạo danh sách kết quả có chủ đích |

Các cột mô tả **bản chất thao tác**, không phải một bảo đảm cấp phát cụ thể của mọi JDK.

### 12.1. `sorted` không thể thường xuyên “stream” ngay kết quả đầu tiên

```java
int minimum = java.util.stream.IntStream
        .of(7, 1, 9, 2)
        .sorted()
        .findFirst()
        .getAsInt();

System.out.println(minimum); // 1
```

Để biết phần tử **nhỏ nhất sau sắp xếp**, một implementation tổng quát phải xét đủ dữ liệu đầu vào; `sorted` là thao tác stateful có thể cần buffer. Nếu chỉ cần **giá trị nhỏ nhất**, cách trực tiếp thường rõ và rẻ hơn:

```java
int minimum = java.util.stream.IntStream
        .of(7, 1, 9, 2)
        .min()
        .getAsInt();
```

Với nguồn rỗng, `min()` trả `OptionalInt.empty()`; lời gọi `getAsInt()` ở ví dụ chỉ hợp lệ vì nguồn đã biết không rỗng.

### 12.2. `distinct` cần ghi nhớ những gì đã gặp

```java
long uniqueCount = java.util.stream.Stream
        .of("A", "B", "A", "C")
        .distinct()
        .count();

System.out.println(uniqueCount); // 3
```

Để loại trùng trong dữ liệu tổng quát, cần nhận diện giá trị đã thấy; điều này thường đòi hỏi trạng thái tỷ lệ với số giá trị phân biệt. `Stream` lazy không có nghĩa mọi thuật toán đều dùng **O(1)** bộ nhớ bổ sung.

### 12.3. Đổi thứ tự `sorted`, `distinct`, `map` có thể sai

```java
java.util.List<String> inputs =
        java.util.Arrays.asList("A", "a", "B");

long caseSensitive = inputs.stream()
        .distinct()
        .map(String::toLowerCase)
        .count(); // 3 phần tử logic sau distinct.

long normalizedDistinct = inputs.stream()
        .map(String::toLowerCase)
        .distinct()
        .count(); // 2: "a", "b".
```

Hai pipeline không tương đương vì điều kiện trùng được xác định **trước** hoặc **sau khi chuẩn hóa**. Nếu có quy tắc đồng nhất khóa theo miền dữ liệu, thứ tự này là một phần **ngữ nghĩa**, không phải chi tiết hiệu năng.

### 12.4. Những điểm cần lưu ý khi tối ưu `sorted`

- `sorted()` có thể được thay bằng `min`/`max` khi chỉ cần phần tử cực trị.
- Nếu cần **top-k**, một thuật toán giữ k ứng viên có thể tiết kiệm hơn sắp xếp toàn bộ, nhưng phải xử lý **tie-break**, thứ tự và nguồn rỗng.
- Nếu cần **tất cả kết quả theo thứ tự**, việc sắp xếp toàn cục có chi phí không thể xóa bằng một `map` hợp nhất.
- Nếu nguồn đã có thứ tự được bảo đảm phù hợp, có thể tận dụng đặc tính ấy thay vì sắp xếp lại; phải chứng minh nguồn và comparator đúng hợp đồng.

## 13. `limit`, `findFirst` và short-circuit: giảm công việc chứ không chỉ bộ nhớ

Một pipeline có thể **dừng sớm**, nên giảm số phần tử phải xử lý:

```java
java.util.Optional<String> first = java.util.stream.Stream
        .of("  ", "  Lan ", " An ")
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .findFirst();

System.out.println(first); // Optional[Lan]
```

Với Stream tuần tự, `findFirst` có thể dừng sau khi gặp phần tử đầu tiên thỏa điều kiện. Nếu trước đó đã vật hóa **cả danh sách** sau `map` và `filter`, việc xử lý toàn bộ nguồn có thể là chi phí không cần thiết.

### 13.1. Các terminal operation dừng sớm

| API | Điều nó tìm | Ý nghĩa khi nguồn lớn |
|---|---|---|
| `findFirst` | Phần tử đầu tiên theo encounter order (nếu có) | Không nhất thiết cần tính toàn bộ |
| `findAny` | Một phần tử bất kỳ | Có thể linh hoạt hơn trong parallel |
| `anyMatch` | Có phần tử thỏa predicate? | Có thể dừng khi thấy `true` |
| `allMatch` | Mọi phần tử thỏa predicate? | Có thể dừng khi thấy `false` |
| `noneMatch` | Không có phần tử thỏa? | Có thể dừng khi thấy một phần tử thỏa |
| `limit(n)` | Chỉ lấy tối đa n phần tử | Có thể giảm công việc phía sau |

**Chú ý:** trên parallel stream, một vài phần tử phía sau có thể đã được xử lý trước khi việc hủy các tác vụ khác hoàn tất. Không được dựa vào **đúng n lần gọi mapper** cho tính năng nghiệp vụ hoặc side effect.

### 13.2. Đổi vị trí `limit` và `filter` làm đổi kết quả

```java
java.util.List<Integer> values =
        java.util.Arrays.asList(1, 2, 3, 4);

java.util.List<Integer> a = values.stream()
        .filter(x -> x % 2 == 0)
        .limit(1)
        .collect(java.util.stream.Collectors.toList());
// [2]

java.util.List<Integer> b = values.stream()
        .limit(1)
        .filter(x -> x % 2 == 0)
        .collect(java.util.stream.Collectors.toList());
// []
```

Trường hợp A lấy một phần tử chẵn đầu tiên; trường hợp B chỉ nhìn phần tử đầu tiên rồi kiểm tra nó có chẵn không. Đây là khác biệt **nghiệp vụ**, không thể “tối ưu” bằng cách đổi thứ tự tùy ý.

### 13.3. Không dùng `peek` làm bước bắt buộc

```java
// PHẢN VÍ DỤ: dựa vào peek để thực hiện tác dụng phụ.
long count = values.stream()
        .peek(x -> auditLog(x))
        .count();
```

`auditLog` ở đây là phương thức minh họa ghi log. Không nên dựa vào việc `peek` được gọi đúng một lần cho mỗi phần tử: Java có quyền tối ưu pipeline theo hợp đồng, và một số pipeline có thể tính `count` từ kích thước nguồn mà không phải đánh giá mọi callback trung gian.

Nếu ghi audit là **nghĩa vụ nghiệp vụ**, hãy đưa nó vào ranh giới I/O có hợp đồng rõ, không biến một diagnostic hook thành thao tác chính.

## 14. Điều kiện bảo toàn ngữ nghĩa khi refactor để fusion

Một refactor “ít danh sách hơn” chỉ đúng nếu **đầu ra và các hành vi cần quan sát** còn tương đương. Cần xét:

- **Tập phần tử:** không lọc mất, thêm hoặc nhân đôi.
- **Thứ tự:** nếu kết quả là danh sách hoặc chuỗi, phải giữ encounter order theo hợp đồng.
- **Số lần đánh giá:** các pure function có thể được hợp nhất; side effect không được dựa vào số lần gọi không bảo đảm.
- **Dữ liệu thiếu:** `null`, `Optional.empty()` và phần tử lỗi có được xử lý giống trước không?
- **Số học:** overflow, làm tròn, `NaN` và kiểu số có thay đổi không?
- **Ngoại lệ:** cùng trường hợp lỗi có còn báo lỗi đúng thời điểm/hợp đồng không?
- **Tài nguyên:** I/O và đóng stream có được quản lý đúng không?

### 14.1. Pure function là điều kiện giúp hợp nhất dễ hơn

Giả sử:

```java
static long amountCents(Line line) {
    return line.amountCents();
}
```

Với `Line` bất biến trong ví dụ, phép tính này phụ thuộc vào giá trị dòng, không đọc môi trường. Các lần gọi trên cùng input cho cùng kết quả và không sửa trạng thái ngoài. Ta có thể thử nhiều cách tổ chức pipeline để tối ưu và **chứng minh đầu ra** dễ hơn.

Ngược lại:

```java
static long expensiveAndStateful(Line line) {
    remoteService.recordVisit(line); // I/O giả định.
    return line.amountCents();
}
```

Không thể tùy tiện nhân đôi/bỏ qua/đổi thứ tự lời gọi mà vẫn tuyên bố tương đương. `remoteService` là phụ thuộc ngoài giả định. Nếu việc ghi visit là quan trọng, cần **tách I/O** khỏi phép tính và thiết kế nó ở ranh giới với chính sách lỗi/idempotency rõ ràng.

### 14.2. Thứ tự ngoại lệ cũng có thể khác

Nếu `map(f)` có thể ném lỗi và filter sau có thể loại kết quả, việc dời filter trước map chỉ đúng khi điều kiện lọc có thể được kiểm tra **mà không gọi hoặc nhân đôi f**. Một chương trình có thể thành công trước khi refactor nhưng ném ngoại lệ sau refactor nếu tính một giá trị vốn đáng lẽ bị bỏ.

Trong một API chỉ công bố “kết quả hợp lệ hoặc lỗi”, có thể chấp nhận một số thay đổi thứ tự đánh giá **nếu đã được xác định rõ**; nhưng không nên mặc nhiên coi mọi ngoại lệ là không quan trọng.

### 14.3. Số dấu phẩy động không có tính kết hợp chính xác

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c); // 0.0
```

Khi fusion hoặc parallelization làm đổi cách nhóm phép cộng `double`, kết quả có thể đổi ở mức bit. Nếu bài toán cần so sánh giá trị gần đúng, hãy công bố **sai số cho phép**; nếu cần tổng tiền chính xác, hãy chọn kiểu số và quy tắc làm tròn phù hợp.

## 15. Hợp nhất với I/O: không cần nạp toàn bộ tệp vào bộ nhớ

Không chỉ các List trong bộ nhớ, **nguồn I/O** cũng có thể xử lý theo kiểu dòng. Java 8 có `Files.lines` trả Stream các dòng văn bản, cho phép áp dụng các phép biến đổi lazy rồi tổng hợp.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonblankLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(
            path, StandardCharsets.UTF_8)) {
        return lines
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .count();
    }
}
```

Đây là một **phương thức nằm trong lớp Java**; nó không cần có trong `FusionDemo`. Với một tệp lớn, pipeline có thể đếm các dòng không rỗng mà không tạo một `List<String>` chứa mọi dòng.

### 15.1. Tại sao cần `try-with-resources`?

Stream từ `Files.lines` gắn với **tài nguyên I/O**. Terminal operation không phải lời hứa đóng mọi tài nguyên ngoài; dùng `try-with-resources` để đóng Stream dù phép đọc/tổng hợp kết thúc bình thường hay ném lỗi.

Lưu ý:

- Mở `Files.lines` có thể ném `IOException`.
- Lỗi đọc phát sinh **trong lúc tiêu thụ** có thể đi ra dưới dạng `UncheckedIOException` theo hợp đồng API.
- Xử lý lazy không tự bảo đảm thiết bị I/O nhanh, không tự kiểm soát retry/hủy và không thay thế quản lý tài nguyên.
- Các buffer nội bộ của thư viện vẫn có thể dùng bộ nhớ; “không tạo List toàn tệp” khác “không dùng bộ nhớ”.

### 15.2. Có cần đọc hai lần cùng một tệp?

Nếu muốn đếm số dòng và đồng thời tính tổng số ký tự, có thể tạo **summary một lượt** thay vì mở tệp hai lần, đặc biệt khi nguồn là network hoặc một luồng không thể đọc lại.

```java
final class TextStats {
    long nonblankLines;
    long characters;

    void accept(String line) {
        String trimmed = line.trim();
        if (!trimmed.isEmpty()) {
            nonblankLines = Math.addExact(nonblankLines, 1L);
            characters = Math.addExact(
                    characters, trimmed.length()
            );
        }
    }

    void merge(TextStats other) {
        nonblankLines = Math.addExact(
                nonblankLines, other.nonblankLines
        );
        characters = Math.addExact(
                characters, other.characters
        );
    }
}

// Bên trong try-with-resources:
// TextStats stats = lines.collect(
//         TextStats::new, TextStats::accept, TextStats::merge);
```

Hàm `accept` chuẩn hóa mỗi dòng **một lần**, không tạo một danh sách các chuỗi đã trim. `merge` cho phép ghép bản tóm tắt đúng luật trên miền không tràn.

### 15.3. Khi nào cách streaming không đủ?

Nếu thuật toán cần **truy cập ngẫu nhiên mọi dòng**, **sắp xếp toàn bộ nội dung** hoặc xử lý nhiều cửa sổ với ranh giới phức tạp, có thể cần buffer, bộ nhớ ngoài, tệp tạm hoặc nhiều pha. Không nên khẳng định “dùng Stream” thì bộ nhớ luôn hằng số.

## 16. Vật hóa có chủ đích: cache, dùng lại và snapshot

Loại bỏ toàn bộ trung gian **không phải lúc nào cũng tối ưu**. Giả sử cùng một danh sách chuẩn hóa được dùng cho ba báo cáo:

```java
java.util.List<String> normalized = rawNames.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .collect(java.util.stream.Collectors.toList());

long count = normalized.size();
long length = normalized.stream()
        .mapToLong(String::length)
        .sum();
boolean hasAdmin = normalized.stream()
        .anyMatch(s -> s.equalsIgnoreCase("admin"));
```

`rawNames` là nguồn `List<String>` trong ví dụ. Ở đây `normalized` có thể hữu ích vì:

- `trim` chỉ chạy **một lần cho mỗi phần tử nguồn**.
- Ba phép tổng hợp cùng dùng **snapshot danh sách đã chuẩn hóa**.
- Kết quả có thể được truyền tiếp cho API cần một `List`.

### 16.1. Đánh đổi giữa lưu và tính lại

Không vật hóa:

```text
Lợi ích: ít bộ nhớ tạm.
Đánh đổi: có thể phải đọc nguồn/tính hàm lại.
```

Vật hóa:

```text
Lợi ích: dùng lại kết quả trung gian nhiều lần.
Đánh đổi: giữ dữ liệu trong bộ nhớ, cấp phát và có nguy cơ stale.
```

Một chiến lược tốt xem xét:

\[
\text{Chi phí tổng}
\approx
\text{chi phí tính lại}
+\text{chi phí lưu giữ}
+\text{chi phí cấp phát/GC}.
\]

Đây là mô hình định tính, không phải công thức benchmark chính xác. Nếu nguồn là luồng mạng **không thể phát lại**, việc vật hóa có thể là cách cần thiết để hỗ trợ nhiều lượt, nhưng phải cân nhắc **giới hạn kích thước và an toàn bộ nhớ**.

### 16.2. Snapshot cấu trúc không tự bảo đảm bất biến sâu

Một `List<MutableEntity>` mới vẫn có thể giữ tham chiếu đến đối tượng mutable. Nếu callback khác sửa entity, những lần đọc sau có thể thấy giá trị khác. Khi cần kết quả kiểm thử/tính toán tái lập, dữ liệu đầu vào nên có **hợp đồng sở hữu và bất biến rõ ràng**.

## 17. Hợp thành pipeline mà không nhân bản logic

Một nguy cơ khi tối ưu là đưa mọi điều kiện vào một khối `for` lớn, làm mất khả năng đọc và tái sử dụng các hàm nhỏ. Có thể giữ phép biến đổi **được đặt tên**, nhưng vẫn không tạo collection tạm.

```java
import java.util.function.Predicate;
import java.util.function.ToLongFunction;
import java.util.stream.Stream;

static Stream<Line> activeLines(Stream<Line> source) {
    return source.filter(Line::isActive);
}

static long totalCents(Stream<Line> source) {
    return activeLines(source)
            .mapToLong(Line::amountCents)
            .reduce(0L, Math::addExact);
}
```

Đây là các phương thức **minh họa** trong cùng phạm vi với `Line`. Chúng **trả/nhận Stream một lần**, không giữ một nguồn Stream đã tiêu thụ để dùng lại lần sau.

### 17.1. Đặt tên cho hàm, không cần đặt tên cho List

Thay:

```java
List<Line> active = filterActive(lines);
List<Long> amounts = amountsOf(active);
long total = sum(amounts);
```

bằng:

```java
long total = lines.stream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .reduce(0L, Math::addExact);
```

Hoặc tách predicate/mapper thành **method reference có tên**. Đây là cách giữ **lợi ích thiết kế hàm bậc cao và hợp thành** mà không buộc mỗi bước phải tạo collection.

### 17.2. Transducer như một ý tưởng, không phải API chuẩn của Java

Trong nhiều hệ thống FP, **transducer** biểu diễn phép biến đổi dữ liệu theo cách độc lập với collection đầu vào và cơ chế tích lũy cuối. Nó cho phép **hợp thành bộ biến đổi trước rồi áp dụng trong một lượt reduction**.

Java Stream cung cấp cách dùng `map/filter/flatMap` tương tự về mục tiêu giảm vật hóa, nhưng **không có một `Transducer` chuẩn trong Java SE**. Không nên mặc định mọi thư viện gọi là transducer có cùng hợp đồng về thứ tự, lazy evaluation hoặc resource management.

### 17.3. Khả năng đọc cũng là tài nguyên

Một lambda dài 100 dòng có thể giảm vài đối tượng tạm, nhưng khiến lỗi nghiệp vụ khó phát hiện và khó kiểm thử. Các bước có tên rõ thường tốt hơn việc “nén tất cả vào một expression” nếu hiệu năng chưa được đo là nút thắt.

## 18. Độ phức tạp: đừng nhầm O(n) với chi phí thực tế

Giả sử nguồn có `n` phần tử, sau lọc còn `m` phần tử (`0 ≤ m ≤ n`), và các hàm mapper/predicate có chi phí hằng số trong mô hình đơn giản.

### 18.1. Duyệt nhiều lượt vẫn có thể là O(n)

Pipeline vật hóa:

```text
filter n phần tử  -> O(n)
map m phần tử     -> O(m)
sum m phần tử     -> O(m)
Tổng              -> O(n + m) = O(n)
```

Pipeline fusion:

```text
một lượt nguồn, áp dụng filter/map/reduce
Tổng -> O(n) nếu mỗi bước là O(1)
```

Cả hai đều **O(n)** theo Big-O, nhưng có thể khác **hằng số thời gian**, số lượt chạm bộ nhớ, allocation và chi phí GC. Vì vậy nói “fusion giảm độ phức tạp từ O(n) xuống O(n)” không giải thích đúng lợi ích: lợi ích chính là **giảm các cấu trúc tạm và số lượt**.

### 18.2. Bộ nhớ bổ sung theo mục đích

| Thiết kế | Bộ nhớ bổ sung thường gặp | Ghi chú |
|---|---|---|
| `filter → List → map → List → sum` | O(m) cho List tạm, cùng boxing | Không tính nguồn ban đầu |
| `stream.filter.mapToLong.reduce` tuần tự, stateless | O(1) cho accumulator theo mô hình; có overhead cố định | Không cam kết mọi allocation bằng 0 |
| `collect(toList())` | O(m) cho **đầu ra List** | Có chủ đích nếu caller cần List |
| `sorted` | Thường O(n) cho dữ liệu/buffer cần sắp xếp | Không phải một pipeline streaming hằng bộ nhớ |
| `distinct` | Thường O(u) cho u giá trị phân biệt | Phụ thuộc cấu trúc/nguồn |
| `groupingBy(key, toList())` | O(n) tham chiếu phần tử cùng Map/nhóm | Lưu mọi phần tử theo nhóm |
| `groupingBy(key, counting())` | O(k) cho k nhóm/bản đếm | Không giữ List phần tử từng nhóm |
| Parallel aggregation | Container/buffer cho các phân vùng | Phụ thuộc splitting và implementation |

**Không được suy ra** tổng bộ nhớ của ứng dụng là O(1) nếu chính nguồn `List` đã có O(n) phần tử, hoặc nếu các phần tử chứa đồ thị đối tượng lớn được giữ sống bởi callback.

### 18.3. Không đếm mỗi đối tượng là một chi phí giống nhau

Một `Long` được boxing, một wrapper Stream, một mảng tham chiếu, một đối tượng domain và một buffer sắp xếp có kích thước/vòng đời rất khác nhau. JVM có thể tối ưu một số cấp phát bằng JIT/escape analysis khi điều kiện cho phép, nhưng không phải mọi cấp phát đều bị loại bỏ.

Khi gặp vấn đề bộ nhớ thực tế, hãy đo:

- **Allocation rate** (byte/operation hoặc byte/giây).
- **Heap retained size** và object liveness.
- **GC pause/throughput**.
- **Peak memory** khi dữ liệu lớn.
- **Chi phí số lần duyệt và cache locality**.

Việc nhìn thấy một `Stream` trong mã không đủ để kết luận nơi tốn tài nguyên nhất.

## 19. Khi song song làm câu chuyện fusion phức tạp hơn

Stream có thể vừa lazy vừa parallel:

```java
long total = lines.parallelStream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .reduce(0L, Math::addExact);
```

Với miền dữ liệu **không âm** trong ví dụ, nếu mọi giá trị/tổng đều nằm trong `long`, phép cộng và identity 0 thỏa điều kiện để ghép các tổng từng phần. Nhưng:

- **Supplier/combiner của collector** phải gộp đúng.
- Callback phải **stateless và non-interfering**.
- Nguồn không được sửa đồng thời trái hợp đồng.
- Thứ tự cần được xét nếu phép gộp **không giao hoán**.
- Tác vụ song song có overhead chia/gộp, scheduling, bộ nhớ đệm và tranh chấp.

### 19.1. Không mặc định parallel giảm bộ nhớ

Một thuật toán song song có thể có **nhiều accumulator trung gian**, buffer hoặc cấu trúc phối hợp hơn bản tuần tự. `sorted` hoặc `distinct` trong parallel pipeline có thể cần chi phí đáng kể để phối hợp các phân vùng. Vì thế mục tiêu **giảm cấu trúc trung gian** không đồng nghĩa luôn bật `parallel()`.

### 19.2. Callback có I/O sẽ thay đổi vấn đề

```java
// PHẢN VÍ DỤ: không biến thanh toán thành bước map chỉ vì lazy.
// orders.parallelStream()
//       .map(order -> gateway.charge(order))
//       .collect(toList());
```

`gateway.charge` có tác dụng phụ. Nếu một task thất bại, các task khác có thể đã thực hiện thanh toán; Java Stream không cung cấp rollback toàn cục hay exactly-once. Việc “fusion” các lời gọi I/O không được xem như một tối ưu thuần túy: phải xem **giao thức, idempotency, timeout, retry và hủy**.

### 19.3. Khi nào không nên parallel?

Ví dụ:

- Dữ liệu nhỏ, phép xử lý từng phần tử rất nhẹ.
- Nguồn khó chia đều.
- Combiner hoặc phép tạo summary tốn kém.
- Cần giữ thứ tự chặt với thao tác stateful.
- Nhiều công việc khác đang sử dụng CPU, hoặc pipeline có I/O chặn.
- Kích thước bộ nhớ cho các phần trung gian vượt ngân sách.

Chỉ benchmark sau khi chứng minh/kiểm tra tính đúng đắn của reduction.

## 20. Grouping: tránh List theo nhóm khi chỉ cần tổng hợp

Một trường hợp rất thực tế là gom nhóm rồi lấy **count** của từng nhóm. Cách trực tiếp nhưng vật hóa nhiều danh sách:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<String> words = java.util.Arrays.asList(
        "An", "Lan", "Binh", "Mai", "Li"
);

Map<Integer, List<String>> groups = words.stream()
        .collect(Collectors.groupingBy(String::length));

Map<Integer, Long> eagerCounts = new java.util.HashMap<>();
groups.forEach((length, elements) ->
        eagerCounts.put(length, (long) elements.size())
);
```

Nếu cuối cùng chỉ cần `length → count`, các `List<String>` trong `groups` là cấu trúc trung gian không bắt buộc.

### 20.1. Downstream collector gộp ngay trong quá trình grouping

```java
Map<Integer, Long> fusedCounts = words.stream()
        .collect(Collectors.groupingBy(
                String::length,
                Collectors.counting()
        ));

System.out.println(fusedCounts); // Ví dụ: {2=2, 3=2, 4=1}
System.out.println(fusedCounts.equals(eagerCounts)); // true
```

`groupingBy(...,counting())` vẫn tạo **Map kết quả và các accumulator tương ứng cho các nhóm**, nhưng không phải tạo **List chứa mọi phần tử của từng nhóm**. Đây là fusion giữa **phân nhóm** và **tổng hợp**, phù hợp khi người gọi chỉ cần số đếm.

### 20.2. Các downstream collector khác

Trong Java 8:

- `Collectors.counting()`: đếm mỗi nhóm.
- `Collectors.summingLong(mapper)`: cộng giá trị theo nhóm.
- `Collectors.summarizingLong(mapper)`: thống kê count/sum/min/max/average.
- `Collectors.mapping(mapper, downstream)`: biến đổi phần tử ngay trong collector của mỗi nhóm.
- `Collectors.reducing(...)`: áp dụng phép rút gọn theo nhóm.

Từ **Java 9**, `Collectors.filtering` và `Collectors.flatMapping` bổ sung khả năng xử lý điều kiện/làm phẳng **bên trong downstream collector**.

### 20.3. `filter` bên ngoài và `filtering` downstream không luôn tương đương

Ví dụ muốn hiển thị **mọi nhóm** có trong nguồn, kể cả nhóm mà **không có phần tử thỏa điều kiện**:

- `stream.filter(p).collect(groupingBy(key))` loại hẳn những nhóm không có phần tử vượt `p`.
- `stream.collect(groupingBy(key, filtering(p, toList())))` (Java 9+) có thể giữ khóa nhóm với **danh sách rỗng** cho nhóm đó.

Thay đổi vị trí lọc là thay đổi **ngữ nghĩa hiện diện của nhóm**, không chỉ thay đổi hiệu năng. Tính đúng của fusion luôn cần được xét trước tài nguyên.

## 21. Chứng minh ngắn: pipeline một lượt tương đương với nhiều List tạm

Giả sử:

- `D` là một dãy hữu hạn có encounter order xác định.
- `p : T → boolean` là predicate **thuần khiết, toàn phần** trên miền dữ liệu.
- `f : T → U` là phép biến đổi **thuần khiết, toàn phần**.
- `e` là giá trị khởi tạo của phép gộp `⊕` trên `U`.
- Ta dùng **cùng thứ tự trái sang phải** để giảm trong cả hai chương trình.

Ta so sánh:

\[
E(D)=
\operatorname{foldLeft}_{\oplus,e}
\bigl(\operatorname{map}(f,\operatorname{filter}(p,D))\bigr)
\]

với một phép thực hiện một lượt:

```text
acc = e
for x in D, theo đúng thứ tự:
    if p(x):
        acc = acc ⊕ f(x)
return acc
```

Gọi kết quả của thuật toán một lượt là `F(D)`. Ta chứng minh:

\[
\forall D:\quad E(D)=F(D)
\]

**bằng quy nạp theo số phần tử của `D`**.

### 21.1. Dãy rỗng

Khi `D=[]`:

\[
\operatorname{filter}(p,[])=[]
\]

và:

\[
E([])=e=F([]).
\]

Cả hai cách không có phần tử để xử lý.

### 21.2. Thêm một phần tử cuối

Giả sử `E(D)=F(D)`. Với `D++[x]`, có hai trường hợp:

**Trường hợp `p(x)=false`:** cả pipeline eager và thuật toán một lượt **bỏ `x`**, nên:

\[
E(D++[x])=E(D)=F(D)=F(D++[x]).
\]

**Trường hợp `p(x)=true`:** cả hai cách đều nối giá trị `f(x)` **ở cuối dãy kết quả** và tích lũy từ trái sang phải:

\[
\begin{aligned}
E(D++[x])&=E(D)\oplus f(x),\\
F(D++[x])&=F(D)\oplus f(x).
\end{aligned}
\]

Từ giả thiết quy nạp, hai kết quả bằng nhau. Vậy mệnh đề đúng với mọi dãy hữu hạn.

### 21.3. Chú ý rất quan trọng: sequential fusion chưa cần tính kết hợp

Chứng minh trên giữ **cùng thứ tự và cùng cách cập nhật accumulator**. Vì vậy nó **không cần** `⊕` có tính kết hợp để chứng minh việc **bỏ các List tạm trong một fold tuần tự** là đúng.

Nhưng nếu muốn **chia dữ liệu và gộp các kết quả từng phần theo những cây ghép khác nhau** trong parallel reduction, ta còn cần tính **kết hợp**, phần tử đơn vị đúng và luật tương thích giữa accumulator/combiner.

Đây là hai bài toán khác nhau:

| Biến đổi | Điều kiện cốt lõi |
|---|---|
| Eager lists → một lượt tuần tự, giữ thứ tự phép tính | Cùng dữ liệu, pure callbacks, cùng phép cập nhật và thứ tự |
| Một lượt tuần tự → giảm song song | Thêm luật kết hợp, identity, chia/gộp đúng, tránh mutation chia sẻ |

Không nên dùng kết quả “tuần tự fusion đúng” để tự suy ra “parallel luôn đúng”.

### 21.4. Chứng minh không bảo đảm cùng chi phí

Hai thuật toán có thể bằng nhau về giá trị mà:

- Một cách tạo nhiều `ArrayList`, cách kia không.
- Một cách dùng primitive `long`, cách kia boxing thành `Long`.
- Một cách tạo nhiều wrapper Stream nhưng không tạo List.
- Một cách được JIT tối ưu tốt hơn trong điều kiện chạy cụ thể.

**Đúng ngữ nghĩa** là nghĩa vụ trước; **tốc độ/bộ nhớ** là câu hỏi thực nghiệm sau.

## 22. Đo hiệu năng thay vì phỏng đoán

Một phép refactor nhằm giảm trung gian nên được đánh giá bằng **số liệu**. Chạy một lần rồi lấy `System.nanoTime()` trừ nhau thường không đủ vì JVM có JIT, warm-up, cấp phát, GC, tải hệ thống và nhiều yếu tố nhiễu.

### 22.1. Benchmark đúng các phương án

Với ví dụ `FusionDemo`, có thể đo:

1. `eager(lines)`: tạo hai List tạm.
2. `fusedStream(lines)`: Stream tuần tự stateless rồi reduce.
3. `singleLoop(lines)`: vòng lặp một lượt.
4. `summarize(lines)`: một lượt nhưng cần **hai chỉ số**.
5. Phiên bản parallel nếu bài toán đủ lớn và hợp đồng gộp đúng.

Chỉ so sánh những phương án có **cùng nhiệm vụ**. Nếu `summarize` trả cả count và total, không thể coi việc nó làm nhiều công việc hơn `fusedStream` là một benchmark tương đương đơn giản.

### 22.2. Phương pháp với JMH

**JMH (Java Microbenchmark Harness)** là công cụ chuyên cho microbenchmark trên JVM. Một thí nghiệm đáng tin cậy nên có:

- **Warm-up** để JIT có cơ hội tối ưu mã.
- Nhiều **measurement iterations** và có thể nhiều fork JVM.
- Các cỡ dữ liệu **nhỏ, vừa, lớn**.
- Phân bố dữ liệu khác nhau, ví dụ 0%, 50%, 100% dòng active.
- Cách tạo dữ liệu chung, tránh biến benchmark thành bài đo tạo đầu vào ngoài ý định.
- Cơ chế **consume kết quả** phù hợp để tránh dead-code elimination.
- Đo cả **throughput/latency** lẫn **allocation** khi câu hỏi thực sự là cấu trúc trung gian.

Nếu dùng JMH cần thêm dependency/cấu hình dự án phù hợp; đây là quy trình đo được **đề xuất**, không phải kết quả benchmark đã chạy trong bài.

### 22.3. Các câu hỏi nên trả lời từ số liệu

| Thước đo | Câu hỏi |
|---|---|
| ns/op hoặc ops/s | Có tiết kiệm CPU đáng kể không? |
| B/op | Có giảm cấp phát tạm không? |
| GC count/time | Áp lực thu gom rác có giảm không? |
| Peak heap | Dữ liệu lớn có chạm giới hạn bộ nhớ không? |
| p95/p99 latency | Độ trễ dưới tải thực có cải thiện không? |
| CPU utilization | Có overhead điều phối song song hoặc tranh chấp không? |
| Correctness checks | Tối ưu có giữ kết quả và lỗi theo hợp đồng không? |

Không suy ra “Stream chậm” hoặc “Stream nhanh” từ một tập dữ liệu duy nhất; và không thay cả codebase bằng vòng lặp thủ công nếu lợi ích không đáng kể so với chi phí bảo trì.

## 23. Quy trình refactor an toàn để giảm cấu trúc trung gian

Một quy trình có thể áp dụng khi review code thực tế:

1. **Tìm collection tạm.** Nhận diện những `List`/`Map` chỉ dùng ở bước kế tiếp rồi bỏ.
2. **Ghi hợp đồng đầu ra.** Kết quả cuối là tổng, count, nhóm, danh sách hay thứ tự xuất hiện?
3. **Ghi nghĩa vụ side effect.** Mapper, predicate có đọc thời gian, random, ghi database hoặc sửa đối tượng không?
4. **Khoanh vùng kiểu dữ liệu và lỗi.** Null, overflow, NaN, exception, ranh giới làm tròn và dữ liệu rỗng.
5. **Chuyển các biến đổi thành hàm có tên.** Giữ khả năng đọc/kiểm thử, không nhét mọi logic vào một lambda.
6. **Thử pipeline stateless lazy.** `filter → map/mapToLong → terminal` mà không `collect(toList())` giữa chừng.
7. **Nếu cần nhiều tổng hợp**, cân nhắc `summaryStatistics` hoặc một collector đa trường.
8. **Nếu cần grouping**, dùng downstream collector phù hợp thay vì mặc định nhóm thành List.
9. **Kiểm tra stateful barriers.** `sorted`, `distinct`, `limit`, cửa sổ hoặc nguồn có phụ thuộc thứ tự.
10. **Quản lý I/O.** Với `Files.lines` hoặc nguồn cần đóng, dùng try-with-resources và kiểm soát lỗi.
11. **Viết kiểm thử tương đương.** Đầu ra, thứ tự, các trường hợp biên và hợp đồng lỗi phải khớp.
12. **Đo hiệu năng/bộ nhớ.** Dựa trên cỡ dữ liệu thực và đo allocation/GC.
13. **Chỉ bật song song sau khi chứng minh luật.** Kiểm tra combiner, identity, source snapshot và tác dụng phụ.
14. **Đánh giá khả năng đọc.** Nếu fusion làm mất ranh giới khái niệm quan trọng hoặc tái tính nhiều lần, cân nhắc vật hóa có chủ đích.

### 23.1. Bảng quyết định nhanh

| Nhu cầu | Hướng thường phù hợp | Lưu ý |
|---|---|---|
| Chỉ cần tổng/đếm | `filter/mapToLong/reduce` hoặc terminal chuyên biệt | Không dựng List tạm |
| Cần nhiều chỉ số cùng lúc | `summaryStatistics` hoặc collector tổng hợp | Chú ý overflow và tính kết hợp |
| Cần giữ mọi phần tử sau lọc | `collect(toList())` | List là **đầu ra**, không phải lãng phí |
| Cần cùng kết quả cho nhiều báo cáo | Materialize snapshot có chủ đích | Đánh đổi bộ nhớ với tính lại |
| Cần số đếm/tổng theo nhóm | `groupingBy(key, downstream)` | Tránh List theo nhóm không cần thiết |
| Cần top-k | Thuật toán chọn top-k phù hợp | Không mặc định sort toàn bộ |
| Cần sắp xếp mọi phần tử | `sorted`/sort có hợp đồng rõ | Bộ nhớ và CPU có chi phí thật |
| Nguồn là tệp lớn | Stream I/O với try-with-resources | Lỗi và đóng resource vẫn quan trọng |
| Muốn tối ưu parallel | Kiểm tra algebra + benchmark | Không dùng shared mutable accumulator |

## 24. Kiểm thử tính tương đương trước/sau fusion

Điều cần kiểm tra đầu tiên là **hai cách tổ chức chương trình có cùng hợp đồng** trên toàn bộ miền dữ liệu được hỗ trợ.

### 24.1. Dãy rỗng, một phần tử và nhánh lọc

Với `FusionDemo` đã định nghĩa:

```java
List<Line> empty = java.util.Collections.emptyList();

List<Line> oneActive = java.util.Arrays.asList(
        new Line(true, 1L, 750L)
);

List<Line> allInactive = java.util.Arrays.asList(
        new Line(false, 2L, 999L),
        new Line(false, 3L, 888L)
);

List<List<Line>> cases = java.util.Arrays.asList(
        empty, oneActive, allInactive
);

for (List<Line> input : cases) {
    long eagerResult = eager(input);
    long fusedResult = fusedStream(input);
    long loopResult = singleLoop(input);

    if (eagerResult != fusedResult
            || fusedResult != loopResult) {
        throw new AssertionError("Refactor đổi kết quả");
    }
}
```

Đoạn kiểm thử này nằm trong phạm vi các phương thức của `FusionDemo`. Nó kiểm tra nguồn rỗng, một phần tử và các phần tử bị lọc hết.

### 24.2. Giá trị biên và tràn số

Một dòng có đơn giá hoặc số lượng lớn có thể làm `amountCents()` tràn:

```java
Line overflow = new Line(true, 2L, Long.MAX_VALUE);

// eager(...) và fusedStream(...) đều phải tuân
// chính sách báo tràn qua Math.multiplyExact.
```

Trong ví dụ, trường `active` được kiểm tra **trước** khi tính thành tiền. Nếu dòng **inactive** chứa giá trị mà phép nhân sẽ tràn, cả hai pipeline đúng phải **bỏ qua dòng đó** thay vì tính thành tiền rồi mới lọc:

```java
List<Line> ignored = java.util.Arrays.asList(
        new Line(false, 2L, Long.MAX_VALUE)
);

if (fusedStream(ignored) != 0L) {
    throw new AssertionError("Inactive line was counted");
}
```

Đây là một ví dụ rõ ràng cho việc **đổi thứ tự phép biến đổi có thể đổi cả hành vi ngoại lệ**.

### 24.3. Kiểm thử bằng tính chất

Với các dòng có `amountCents()` xác định và tổng nằm trong miền `long`:

- `eager(input) == fusedStream(input) == singleLoop(input)`.
- Thêm một dòng inactive **không đổi tổng**.
- Nối hai danh sách đầu vào không âm có tổng hợp lệ thì tổng sau nối bằng tổng hai phần.
- Kết quả summary có `selectedCount` bằng số dòng active.
- Khi mọi dòng inactive, tổng và count đều bằng 0.
- Không có thao tác nào sửa `Line` hoặc `List` nguồn nếu hợp đồng yêu cầu bất biến.

**Property-based testing** có thể sinh nhiều danh sách ngắn, thử các vị trí chèn phần tử inactive và kiểm tra những tính chất này. Điều quan trọng là tránh để **cùng một bug nằm trong hai implementation được so sánh**: kết hợp test đối chiếu với các invariant độc lập.

### 24.4. Không biến benchmark thành test tính đúng

Nếu thay đổi thuật toán nhưng không có kiểm thử ngữ nghĩa, một benchmark nhanh hơn có thể chỉ đang **bỏ sót dữ liệu**. Luôn bảo đảm các ca lỗi, dữ liệu thiếu và thứ tự được kiểm tra trước khi nhìn vào biểu đồ hiệu năng.

### 24.5. Kiểm tra hiệu năng bằng bộ nhớ thực tế

Giảm List trung gian trong mã là một **giả thuyết hiệu năng có cơ sở**. Có thể test/profiler cho biết:

- Số `ArrayList` cấp phát giảm.
- Số đối tượng `Long` boxing giảm.
- Allocation rate/GC time cải thiện.
- Peak heap giảm với tập dữ liệu lớn.

Nhưng kết quả phụ thuộc implementation, escape analysis và kích thước bài toán; không nên viết unit test phụ thuộc một **số byte cấp phát tuyệt đối** không được công bố bởi API.

## 25. Bài tập tự kiểm tra

**Câu 1.** “Cấu trúc trung gian” trong pipeline `filter → List → map → List → sum` là gì? Khi nào danh sách sau lọc lại là kết quả **cần thiết**, không nên loại bỏ?

**Câu 2.** Phân biệt **fusion ở cấp biểu thức** với **fusion ở cấp thực thi** trong Java Stream.

**Câu 3.** Vì sao `stream.filter(p).map(f).reduce(...)` thường không cần một `List` giữa `filter` và `map`?

**Câu 4.** Với `List<Integer>`, viết pipeline Java 8 lọc số dương, nhân đôi bằng phép toán trên `long` rồi tính tổng mà không boxing kết quả mỗi bước.

**Câu 5.** Phát biểu luật `map fusion`. Nêu ít nhất hai giả thiết giúp áp dụng luật an toàn khi refactor.

**Câu 6.** Khi nào `filter(p).filter(q)` có thể được viết thành một `filter(x -> p(x) && q(x))`? Vì sao không nên tùy tiện đổi thứ tự hai predicate?

**Câu 7.** Hai pipeline `filter(x>0).map(abs)` và `map(abs).filter(x>0)` có tương đương trên dãy `[-2,1,3]` không? Tính kết quả.

**Câu 8.** Vì sao cách `filter(x -> q(f(x))).map(f)` có thể chậm hơn `map(f).filter(q)`?

**Câu 9.** Muốn tính tổng các số chẵn trong `List<List<Integer>>`, hãy dùng `flatMap` và primitive stream mà không tạo List phẳng.

**Câu 10.** `flatMap` có bảo đảm không cấp phát bất kỳ đối tượng nào không? Phân biệt lợi ích mà nó thường đem lại.

**Câu 11.** Nếu chỉ cần giá trị nhỏ nhất, vì sao `sorted().findFirst()` có thể tốn kém hơn `min()`?

**Câu 12.** `distinct().map(String::toLowerCase)` có luôn tương đương với `map(String::toLowerCase).distinct()` không? Nêu phản ví dụ.

**Câu 13.** Vì sao `filter(isEven).limit(1)` khác `limit(1).filter(isEven)`?

**Câu 14.** Giải thích vì sao một Stream chỉ được tiêu thụ một lần. Nếu cần ba báo cáo từ cùng dữ liệu chuẩn hóa, hãy nêu hai chiến lược và đánh đổi.

**Câu 15.** Thiết kế một summary một lượt tính **count và total** của các dòng active. Điều kiện nào cần cho combiner để xử lý song song đúng?

**Câu 16.** `Collectors.groupingBy(key, toList())` có thể được thay bằng gì nếu mục tiêu chỉ là đếm số phần tử mỗi nhóm? Việc thay đổi này giảm cấu trúc nào?

**Câu 17.** Vì sao `Files.lines(path)` nên được dùng với `try-with-resources`? Lợi ích bộ nhớ của cách streaming là gì?

**Câu 18.** Đổi `reduce(0L,Math::addExact)` thành `sum()` có luôn bảo toàn hợp đồng tràn số không? Vì sao?

**Câu 19.** Tại sao việc loại List trung gian trong một fold **tuần tự** không tự chứng minh rằng chạy `parallel()` cũng đúng?

**Câu 20.** Hãy nêu năm chỉ số hoặc điều kiện cần xem xét khi benchmark `eager`, `fusedStream` và `singleLoop`. Vì sao không nên chỉ chạy một lần rồi kết luận?

<details>
<summary>Đáp án gợi ý</summary>

1. Các List giữ phần tử đã chọn và giá trị đã biến đổi trước khi cộng. Nếu API cần trả những phần tử đã lọc hoặc dùng lại nhiều lần, danh sách có thể là một đầu ra/cache có chủ đích.
2. Cấp biểu thức hợp thành hàm, ví dụ `map(f).map(g)` thành `map(g∘f)`; cấp thực thi xử lý theo từng phần tử trong một pipeline lazy mà không tạo List giữa hai bước.
3. `map` và `filter` là intermediate operations lazy; terminal `reduce` có thể tiêu thụ kết quả theo pipeline trực tiếp.
4. Ví dụ `values.stream().filter(x -> x > 0).mapToLong(x -> 2L * x).sum()`, với ý nghĩa overflow/miền số của `long` được kiểm soát.
5. `map(g,map(f,xs)) = map(g∘f,xs)` về giá trị. Áp dụng an toàn khi hàm thuần khiết, miền đầu vào phù hợp, không có side effect/ngoại lệ bị thay đổi theo hợp đồng.
6. Khi muốn giữ phần tử thỏa cả p và q và các predicate phù hợp; `&&` short-circuit. Đổi thứ tự có thể làm khác lỗi (null), chi phí hoặc side effect.
7. Không. Cách đầu trả `[1,3]`; cách sau trả `[2,1,3]` vì số âm được đổi thành dương trước khi lọc.
8. `f` có thể được gọi **hai lần** cho phần tử giữ lại, gây tăng CPU hoặc thay đổi side effect. Giữ `map(f).filter(q)` để tính f một lần.
9. `batches.stream().flatMap(List::stream).filter(x -> x % 2 == 0).mapToInt(Integer::intValue).sum()`.
10. Không. Nó có thể tạo Stream con hoặc đối tượng pipeline. Lợi ích là không phải vật hóa một **danh sách phẳng chứa tất cả phần tử** chỉ để tiêu thụ tiếp.
11. `sorted` là stateful và có thể cần buffer/sắp xếp toàn bộ; `min` chỉ cần phép so sánh để chọn phần tử cực trị.
12. Không. Với `["A","a","B"]`, distinct trước cho ba phần tử rồi normalize thành `["a","a","b"]`; normalize trước rồi distinct cho hai phần tử.
13. Cách đầu tìm phần tử chẵn đầu tiên, cách sau chỉ nhìn phần tử đầu tiên rồi lọc. Với `[1,2,3,4]`, kết quả lần lượt `[2]` và `[]`.
14. Terminal operation tiêu thụ Stream; không tái sử dụng cùng instance. Có thể chạy lại pipeline từ nguồn lặp lại được hoặc vật hóa snapshot chuẩn hóa và dùng lại, đánh đổi CPU/I/O với bộ nhớ.
15. Dùng `Summary(total,count)`; supplier tạo container mới, accumulator thêm đúng dữ liệu, combiner gộp **cả hai trường**, kết hợp và có identity đúng, không chia sẻ mutable accumulator.
16. `groupingBy(key, counting())`; tránh List chứa toàn bộ phần tử của từng nhóm khi chỉ cần số đếm.
17. Vì Stream gắn với tài nguyên tệp cần đóng. Nó có thể xử lý tuần tự từng dòng để tổng hợp mà không nạp toàn bộ tệp vào List; vẫn dùng buffer I/O.
18. Không. `LongStream.sum()` dùng phép cộng `long` thông thường có thể tràn im lặng; `Math.addExact` báo tràn bằng ngoại lệ.
19. Fold tuần tự giữ thứ tự/cách nhóm nên không cần thêm luật song song; parallel giảm các phần theo cách nhóm khác, cần associativity, identity, combiner compatibility và nguồn ổn định.
20. Ví dụ thời gian/op, throughput, bytes/op, GC, peak heap, kích thước nguồn, tỷ lệ active và warm-up. Một lần chạy chịu ảnh hưởng JIT/GC/tải hệ thống và chưa đại diện cho điều kiện thực tế.

</details>

## Ghi nhớ

- **Fusion/deforestation** loại bỏ **cấu trúc trung gian không cần thiết** giữa các phép biến đổi; không có nghĩa loại bỏ mọi allocation hay luôn tăng tốc.
- **`map`, `filter` và nhiều phép biến đổi Stream là lazy**. Một terminal reduction có thể xử lý theo từng phần tử mà không dựng List sau từng bước.
- **Map/filter fusion phải bảo toàn ngữ nghĩa**: tập phần tử, thứ tự, null, lỗi, số học và side effect; không tùy ý đảo `map` với `filter` hoặc `limit`.
- **Primitive streams** có thể tránh boxing kết quả số; **single-pass collector** có thể tính nhiều chỉ số mà không cần duyệt nguồn nhiều lần.
- **`sorted`, `distinct`, grouping và parallel execution có chi phí trạng thái/buffer thực**; lazy không đồng nghĩa O(1) bộ nhớ cho mọi thuật toán.
- **Vật hóa có chủ đích là hợp lý** khi caller cần một danh sách, snapshot hoặc dùng lại kết quả nhiều lần; đừng đánh đổi hiệu năng để mất cấu trúc mã dễ đọc.
- **Đúng tuần tự khác đúng song song**: phép giảm song song cần associativity, identity/combiner đúng và không dùng mutable state chia sẻ trái hợp đồng.
- **Test tính tương đương trước, benchmark sau** bằng dữ liệu đại diện, allocation/GC/latency và bộ đo đáng tin cậy; không kết luận từ độ ngắn cú pháp.
