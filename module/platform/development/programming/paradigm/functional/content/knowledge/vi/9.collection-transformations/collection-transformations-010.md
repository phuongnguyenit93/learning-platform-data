# Tích Descartes và mở rộng nhiều tổ hợp dữ liệu

Một cửa hàng bán áo có ba màu, hai kích cỡ và hai kiểu đóng gói. Để xem **mọi biến thể có thể tạo**, ta cần phối hợp **mỗi màu** với **mỗi kích cỡ**, rồi với **mỗi kiểu đóng gói**. Có \(3\times2\times2=12\) cấu hình. Một bộ kiểm thử cũng có bài toán tương tự: kết hợp ba trình duyệt, hai kiểu đăng nhập và bốn mức quyền để kiểm tra nhiều tình huống. Trong xử lý dữ liệu, thao tác tạo các tổ hợp ấy được mô tả bằng **tích Descartes** (*Cartesian product*).

Viết đúng một vòng lặp cho một danh sách rất đơn giản. Nhưng khi dữ liệu đến từ nhiều nguồn, khi cần ràng buộc điều kiện, hoặc khi số chiều tăng, ta cần hiểu:

- **Tổ hợp** ở đây có phân biệt thứ tự của các vị trí không?
- Dữ liệu có trùng lặp hay không? Có cần giữ số lần xuất hiện?
- Khi nào nên **tạo toàn bộ danh sách kết quả**, và khi nào chỉ **duyệt lười** từng tổ hợp?
- Làm thế nào diễn đạt tích bằng `map`, `flatMap` hoặc các hàm bậc cao?
- Vì sao số kết quả có thể tăng cực nhanh theo **tích kích thước các nguồn**?
- Làm thế nào lọc sớm, đếm trước hoặc thay bằng phép **join** để tránh sinh hàng triệu kết quả vô ích?

Bài thuộc chương **Biến đổi tập hợp** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu của module là hình thành tư duy lập trình hàm: hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, cũng như khả năng suy luận về tác dụng phụ và các đánh đổi khi thiết kế phần mềm. Tích Descartes là ví dụ rõ cho việc **hợp thành phép biến đổi trên nhiều nguồn dữ liệu** bằng những hàm trả về cấu trúc mới, đồng thời cho thấy vì sao **mô hình chi phí** cần đi cùng ngữ nghĩa.

Ví dụ chính dùng **Java 17** với `List`, `record`, `Stream`, `flatMap`, `BiFunction` và các kiểu dữ liệu bất biến. Phần đối chiếu SQL và TypeScript giúp phân biệt tích Descartes với phép nối có điều kiện và trình sinh lười. Các chương trình độc lập có tên file, đoạn code nhỏ cần đặt trong lớp và import phù hợp như mô tả; những ví dụ sai được ghi rõ là *phản mẫu*. Không cần thư viện lập trình hàm bên ngoài.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa tích Descartes \(A\times B\) của hai tập hợp và hiểu kết quả là **cặp có thứ tự**.
2. Tính số phần tử của tích: \(|A\times B|=|A||B|\) với các tập hữu hạn, và \(\prod_i |A_i|\) khi có nhiều trục.
3. Phân biệt **tích tập hợp toán học** với việc duyệt hai `List` có thể chứa phần tử trùng nhau.
4. Viết phép tích hai nguồn bằng **vòng lặp lồng nhau** và bằng `Stream.flatMap`.
5. Giải thích vì sao dùng `map` đơn lẻ tạo cấu trúc lồng, còn `flatMap` làm phẳng thành một luồng cặp.
6. Xác định thứ tự duyệt **trục ngoài trước, trục trong nhanh hơn**, khi nguồn có encounter order.
7. Xử lý chính xác **nguồn rỗng**, **không trục nào**, `null` và kiểu kết quả.
8. Viết helper tổng quát `cartesian` và `cartesianMap`, dùng `Pair<A,B>` và `BiFunction`.
9. Mở rộng thành ba trục và \(k\) trục, thiết kế immutable tuple/list kết quả.
10. Phân biệt **Cartesian product**, `zip`, combination, permutation, cross join và equi-join.
11. Nhận diện **bùng nổ tổ hợp**, ước lượng cardinality an toàn trước khi cấp phát.
12. Chọn eager materialization, stream lười, iterator/generator hoặc xử lý trực tiếp từng tổ hợp.
13. Đưa các ràng buộc **độc lập** vào trước phép tích, và biết ràng buộc liên trục cần kiểm tra ở thời điểm khác.
14. Giải thích các luật tương ứng của sản phẩm như empty annihilation, unit, tính phân phối với union trong mô hình tập hợp, và kiểu kết quả khi đổi vị trí trục.
15. Hiểu các vấn đề hiệu năng, ordering, short-circuit, parallelism, mutable alias và side effects.
16. Triển khai và kiểm thử một bài toán cấu hình sản phẩm gồm nhiều lựa chọn, có kiểm tra tổng số tổ hợp và giá trị hợp lệ.

## 1. Tích Descartes trong toán học

Với hai tập hợp \(A\) và \(B\), tích Descartes được định nghĩa:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

Mỗi phần tử kết quả là một **cặp có thứ tự** \((a,b)\): vị trí thứ nhất lấy từ \(A\), vị trí thứ hai lấy từ \(B\). Ví dụ:

\[
A=\{\mathrm{đỏ},\mathrm{xanh}\},\quad
B=\{S,M,L\}.
\]

Khi đó:

\[
\begin{aligned}
A\times B=\{&
(\mathrm{đỏ},S),(\mathrm{đỏ},M),(\mathrm{đỏ},L),\\
&(\mathrm{xanh},S),(\mathrm{xanh},M),(\mathrm{xanh},L)\}.
\end{aligned}
\]

Có \(2\times3=6\) cặp. Lý do: với mỗi trong **2** lựa chọn của trục A, ta có **3** lựa chọn độc lập của trục B.

### 1.1. Sơ đồ hàng–cột

| Màu / Cỡ | S | M | L |
| --- | --- | --- | --- |
| Đỏ | (Đỏ,S) | (Đỏ,M) | (Đỏ,L) |
| Xanh | (Xanh,S) | (Xanh,M) | (Xanh,L) |

Mỗi ô là **một cặp**. Bảng là cách nhìn trực quan của hai vòng lặp: hàng tương ứng với một giá trị A, cột tương ứng với một giá trị B.

### 1.2. Cặp có thứ tự không phải tập hai phần tử

\((a,b)\) và \((b,a)\) có vai trò **vị trí khác nhau**. Nếu A là tên nhân viên, B là vai trò, hai vị trí không thể tùy tiện hoán đổi.

```text
(employee="An", role="Reviewer")
           khác vai trò với
(role="Reviewer", employee="An")
```

Tập \(A\times B\) và \(B\times A\) có **cùng số phần tử** khi hữu hạn, nhưng thông thường **khác kiểu cặp và khác ý nghĩa**. Có ánh xạ đổi vị trí \((a,b)\leftrightarrow(b,a)\), chứ không có phép coi chúng luôn bằng nhau.

### 1.3. Công thức lực lượng phần tử

Với A, B hữu hạn:

\[
|A\times B|=|A|\cdot|B|.
\]

Hệ quả:

- \(A=\varnothing\) hoặc \(B=\varnothing\) thì \(A\times B=\varnothing\).
- Nếu mỗi trục có đúng một phần tử, kết quả có đúng một cặp.
- Một trục có nhiều phần tử làm số cặp tăng theo tỷ lệ của trục ấy.

Đây là **số kết quả phải tạo nếu thật sự liệt kê hết**, không phải thời gian chạy đã bao gồm mọi chi phí từ callback hoặc I/O.

## 2. Tập hợp toán học, List và dữ liệu trùng lặp

Tập hợp toán học **không chứa phần tử trùng nhau**. Nhưng `List` trong Java là một dãy có thể chứa những giá trị bằng nhau ở nhiều vị trí. Khi lặp qua các List, ta tạo **cặp theo mỗi lần xuất hiện**, không tự loại bản sao.

### 2.1. Ví dụ hai List có phần tử trùng

```java
List<String> colors = List.of("red", "red");
List<String> sizes = List.of("S", "M");
```

Nếu chạy hai vòng lặp, có bốn lượt:

```text
(red, S)
(red, M)
(red, S)
(red, M)
```

Số kết quả **theo dãy** là \(2\times2=4\), nhưng chỉ có **hai cặp phân biệt theo equality**. Nếu đầu vào được hiểu là tập hợp độc nhất, cần loại trùng ở các trục trước, hoặc dùng mô hình Set với equality phù hợp.

### 2.2. Ba mô hình phải phân biệt

| Mô hình | Đếm gì? | Thứ tự | Ví dụ |
| --- | --- | --- | --- |
| **Set product** | Các cặp giá trị phân biệt | Không có thứ tự toán học | \(\{a\}\times\{1,2\}\) có 2 cặp |
| **List product** | Mỗi cặp vị trí xuất hiện | Có thể xác định theo encounter order | `["a","a"] × [1,2]` có 4 lượt |
| **Bag/multiset product** | Bảo toàn bội số giá trị | Không nhất thiết có order | Cặp `(a,1)` có thể có bội số 2 |

Không được áp \(|A\times B|=|A||B|\) với \(|A|\) được hiểu là số giá trị **phân biệt** rồi lấy số lượt của List làm kết quả; phải chọn đúng cách hiểu cardinality.

### 2.3. `distinct()` thay đổi bài toán

```java
List<String> uniqueColors = colors.stream()
    .distinct()
    .toList();
```

Lúc này số lựa chọn màu giảm từ 2 lượt còn 1 giá trị. Việc loại trùng có thể đúng nếu business rule là “mỗi màu một biến thể”; nhưng sai nếu hai dòng giống nhau đại diện **hai bản ghi khác ID** hoặc hai lượt thử có ý nghĩa. Không nên gọi `distinct()` theo thói quen chỉ để giảm kết quả.

### 2.4. Equality có thể khác identity nghiệp vụ

Hai record có cùng field `sku` và `size` được coi bằng nhau theo `record.equals`; hai entity có cùng label nhưng ID khác có thể là hai lựa chọn độc lập. Quy tắc loại trùng phải dựa trên **domain key**, không tự suy từ các chuỗi hiển thị.

## 3. Các trường hợp thực tế cần Cartesian product

### 3.1. Mở rộng biến thể sản phẩm

```text
Colors:  [red, blue, green]  (3)
Sizes:   [S, M]             (2)
Packs:   [box, bag]         (2)

Tổng = 3 × 2 × 2 = 12 biến thể
```

Mỗi biến thể có thể mang mã SKU dẫn xuất, cấu hình đóng gói, giá hoặc điều kiện tồn kho. Nhưng số tổ hợp **lý thuyết** có thể khác số biến thể **hợp lệ** sau các ràng buộc (ví dụ không có cỡ S với màu green).

### 3.2. Ma trận kiểm thử

```text
Browser: [Chrome, Firefox, Edge]    (3)
Login:   [password, SSO]            (2)
Role:    [viewer, editor, admin]    (3)

3 × 2 × 3 = 18 ca kiểm thử
```

Phép tích phù hợp nếu mục tiêu là kiểm tra **mọi sự kết hợp**. Trong dự án thực tế, số ca có thể quá lớn; khi đó cần chọn kỹ thuật lấy mẫu, pairwise coverage hoặc ưu tiên rủi ro, không phải luôn chạy full Cartesian product.

### 3.3. Lập lịch và ghép cấu hình

Ghép **ngày × khung giờ × phòng họp** tạo tất cả slot ứng viên, rồi lọc theo quy tắc đặt phòng. Đây là một cách biểu diễn miền tìm kiếm; không bảo đảm slot còn trống ở thời điểm **commit**. Kiểm tra tính sẵn có cuối cùng vẫn phải được thực hiện ở hệ thống nguồn với quy tắc đồng bộ/transaction.

### 3.4. Kết hợp thông tin từ nhiều nguồn

Ghép **quy tắc giá × sản phẩm**, **locale × template**, **nguồn dữ liệu × bộ chuyển đổi** giúp dựng những phép tính có nhiều chiều. Tuy nhiên, nếu một nguồn chỉ có ý nghĩa với đúng một số item nguồn khác, phép **join theo khóa** hoặc index lookup thường tốt hơn full Cartesian product.

## 4. Java 17: phép tích hai List bằng hai vòng lặp

Một model cặp đơn giản:

```java
import java.util.Objects;

record Pair<A, B>(A left, B right) {
    Pair {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
    }
}
```

Một thuật toán thuần theo ranh giới hàm (giả sử input không bị sửa đồng thời):

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static <A, B> List<Pair<A, B>> cartesian(
    List<? extends A> left,
    List<? extends B> right
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    List<Pair<A, B>> result = new ArrayList<>();
    for (A a : left) {
        for (B b : right) {
            result.add(new Pair<>(a, b));
        }
    }
    return List.copyOf(result);
}
```

Sử dụng:

```java
List<Pair<String, String>> variants = cartesian(
    List.of("red", "blue"),
    List.of("S", "M", "L")
);

System.out.println(variants);
// [Pair[left=red, right=S], Pair[left=red, right=M],
//  Pair[left=red, right=L], Pair[left=blue, right=S],
//  Pair[left=blue, right=M], Pair[left=blue, right=L]]
```

### 4.1. Tại sao kết quả được tạo theo thứ tự ấy?

Vòng ngoài giữ `a="red"`, vòng trong chạy qua cả ba kích cỡ S, M, L. Sau đó vòng ngoài chuyển sang `"blue"` và vòng trong bắt đầu lại từ đầu. Vì nguồn là List có encounter order, output mang **thứ tự cặp theo vị trí**:

```text
for a in [red, blue]:
    for b in [S, M, L]:
        emit (a,b)

red-S → red-M → red-L → blue-S → blue-M → blue-L
```

Đây là thứ tự liệt kê, **không phải** một luật toán học bảo rằng Set product phải được sắp như vậy. Nếu nguồn là HashSet, không nên giả định thứ tự cố định.

### 4.2. Chính sách đối với `null`

Trong bản trên:

- `left` hoặc `right` là null → `NullPointerException` do `requireNonNull`.
- Một phần tử null trong một trục → `Pair` constructor ném `NullPointerException`.
- Output trả bằng `List.copyOf` → cấu trúc danh sách unmodifiable.

Những chính sách này là **lựa chọn cụ thể của ví dụ**, không phải thuộc tính bắt buộc của Cartesian product trong toán học. Có những ứng dụng cần cặp chứa null; khi đó phải thiết kế lại kiểu cặp và cách lưu kết quả.

### 4.3. Bất biến ở mức cấu trúc không có nghĩa deep immutable

`Pair<A,B>` giữ final fields, `List.copyOf` chặn sửa cấu trúc list kết quả, nhưng `A` và `B` vẫn có thể là đối tượng mutable. Khi một nơi khác sửa object ấy, giá trị quan sát qua cặp có thể thay đổi. Với `String` hoặc immutable value objects, ví dụ an toàn hơn để dùng như dữ liệu giá trị.

### 4.4. Thời gian và bộ nhớ

Với `m=left.size()` và `n=right.size()`:

- **Số cặp:** \(m\cdot n\).
- **Số lần tạo Pair:** \(m\cdot n\).
- **Thời gian:** \(\Theta(mn)\) nếu tạo cặp và thêm vào kết quả là \(O(1)\) amortized.
- **Bộ nhớ kết quả:** \(\Theta(mn)\) references/cặp, ngoài phần tử A/B được chia sẻ.

Với ít nhất một trục rỗng, số cặp là 0. Bản eager này **không nên dùng** khi \(m n\) quá lớn để chứa được trong bộ nhớ.

## 5. Java Stream: `map` lồng nhau và `flatMap` làm phẳng

Ta có thể nhìn Cartesian product như:

1. Với mỗi `a`, tạo một **danh sách/luồng cặp** `(a,b)` cho mọi `b`.
2. **Nối** các luồng con thành một luồng kết quả.

### 5.1. Dùng `map` đơn thuần tạo cấu trúc lồng

```java
import java.util.List;

List<String> colors = List.of("red", "blue");
List<String> sizes = List.of("S", "M");

List<List<Pair<String, String>>> nested = colors.stream()
    .map(color -> sizes.stream()
        .map(size -> new Pair<>(color, size))
        .toList())
    .toList();
```

Kiểu kết quả là `List<List<Pair<String,String>>>`: mỗi màu có một danh sách biến thể riêng. Đây là **cấu trúc phân nhóm theo màu**, có thể hữu ích nếu API thực sự cần grouping. Nhưng nếu đích là **một danh sách phẳng** mọi cặp, cần làm phẳng.

### 5.2. `flatMap` tạo một luồng cặp phẳng

```java
import java.util.List;

List<Pair<String, String>> flat = colors.stream()
    .flatMap(color -> sizes.stream()
        .map(size -> new Pair<>(color, size)))
    .toList();

System.out.println(flat.size()); // 4
```

Sơ đồ:

```text
colors.stream()
    |
    +-- red  --> [red-S, red-M] --+
    |                            |
    +-- blue --> [blue-S,blue-M] -+
                                 |
                              flatMap
                                 |
                                 v
             [red-S, red-M, blue-S, blue-M]
```

`map` áp dụng hàm và **giữ một kết quả cho mỗi phần tử ngoài**; `flatMap` cho phép mỗi phần tử ngoài mở rộng thành **0, 1 hoặc nhiều phần tử** rồi làm phẳng một tầng.

### 5.3. Không dùng lại cùng một đối tượng Stream bên trong `flatMap`

```java
// PHẢN MẪU — Stream chỉ được tiêu thụ một lần.
//
// Stream<String> sizesStream = sizes.stream();
// colors.stream().flatMap(color ->
//     sizesStream.map(size -> new Pair<>(color, size))
// ).toList();
```

Trong Java, một `Stream` không được tái sử dụng sau khi đã bị tiêu thụ/được liên kết vào pipeline khác. Hãy tạo **một inner stream mới cho mỗi outer item** bằng `sizes.stream()` bên trong lambda. Đây là điều kiện quan trọng khi mở rộng nhiều trục.

### 5.4. `flatMap` không tự sao chép dữ liệu nguồn

Mỗi inner stream thường đọc cùng một `List sizes` từ đầu. Không có `List.copyOf` tự động cho từng phần tử, nên cần tránh sửa cấu trúc nguồn trong lúc stream đang xử lý. Nếu cần snapshot tại thời điểm tạo phép biến đổi, sao chép các trục **trước** rồi dùng các snapshot.

### 5.5. Intermediate operations lười

`flatMap` và `map` chỉ **mô tả pipeline**; kết quả được tính khi có terminal operation như `toList()`, `count()`, `findFirst()` hoặc `forEach()`. Một lời gọi `limit(5)` có thể dừng sau vài cặp, tùy pipeline/source/implementation, không cần tạo tất cả \(mn\) cặp trước.

Không được đặt một side effect **bắt buộc chạy đúng \(mn\) lần** bên trong mapper rồi tin rằng mọi terminal đều thực thi như nhau. Stream có thể short-circuit hoặc tối ưu bỏ một số bước không cần thiết.

## 6. Tổng quát hóa: tạo kết quả tùy ý từ mỗi cặp

Không phải lúc nào ta cũng muốn lưu `Pair<A,B>`. Có thể cần tạo một mã SKU, một thông điệp, một bản ghi nghiệp vụ hoặc một tham số kiểm thử. Cách tự nhiên là truyền **hàm kết hợp**:

\[
\operatorname{productMap}:
List<A>\times List<B>\times(A\to B\to R)
\longrightarrow List<R>.
\]

Ký hiệu \((A\to B\to R)\) ở trên chỉ ý tưởng của hàm nhận hai đối số; trong Java ta dùng `BiFunction<A,B,R>`, không bắt buộc curry.

### 6.1. Helper `cartesianMap` với giới hạn đầu ra

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> List<R> cartesianMap(
    List<? extends A> left,
    List<? extends B> right,
    BiFunction<? super A, ? super B, ? extends R> combine,
    int maxResults
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    Objects.requireNonNull(combine, "combine");
    if (maxResults < 0) {
        throw new IllegalArgumentException("Negative limit");
    }

    long count = Math.multiplyExact(
        (long) left.size(),
        (long) right.size()
    );
    if (count > maxResults) {
        throw new IllegalArgumentException(
            "Too many combinations: " + count
        );
    }

    List<R> result = new ArrayList<>((int) count);
    for (A a : left) {
        for (B b : right) {
            result.add(Objects.requireNonNull(
                combine.apply(a, b),
                "Combined value"
            ));
        }
    }
    return List.copyOf(result);
}
```

Sử dụng:

```java
List<String> labels = cartesianMap(
    List.of("red", "blue"),
    List.of("S", "M"),
    (color, size) -> color + "-" + size,
    100
);
System.out.println(labels);
// [red-S, red-M, blue-S, blue-M]
```

### 6.2. Vì sao kiểm tra trước số lượng?

Với hai `List` Java, kích thước mỗi nguồn là `int`. Ép sang `long` **trước phép nhân** tránh tràn số nguyên 32 bit:

```java
// Phản mẫu:
// int count = left.size() * right.size(); // Có thể overflow.

// Tốt hơn:
long count = (long) left.size() * right.size();
```

Giá trị tích của hai `int` không âm tối đa vẫn nằm trong `long`, nhưng bộ nhớ dành cho hàng tỷ object có thể vượt giới hạn heap rất lâu trước ngưỡng `Integer.MAX_VALUE`. Vì vậy một giới hạn **business/resource budget** như `maxResults` quan trọng hơn việc chỉ kiểm tra overflow.

`maxResults` là trần **số kết quả**, không phải trần dung lượng byte hoặc thời gian: mỗi `R` có thể lớn, và callback có thể tốn nhiều CPU/I/O. Với hệ thống có SLA, thêm giới hạn thời gian, size payload và cơ chế hủy phù hợp.

### 6.3. Type parameter bảo toàn quan hệ đầu vào–đầu ra

`A` và `B` là kiểu dữ liệu hai trục; `R` là kiểu phần tử kết quả. Compiler biết:

- `combine` phải chấp nhận A/B hoặc các supertype phù hợp.
- Kết quả trả về phải tương thích với `R`.
- `List<R>` được dùng tiếp trong pipeline không cần cast.

Đây là ứng dụng **parametric polymorphism** để tái sử dụng một thuật toán liệt kê chung cho nhiều kiểu mà không trộn logic tổ hợp với logic miền.

### 6.4. Hàm kết hợp có thể không thuần

`combine` có thể gửi HTTP request, ghi log, đọc biến mutable hoặc ném exception. Kiểu `BiFunction` **không bảo đảm purity**. Nếu callback có side effect:

- Việc materialize hết sẽ cố thực thi callback theo vòng lặp của helper này.
- Nếu callback ném lỗi ở giữa, danh sách kết quả chưa được trả, nhưng **hiệu ứng đã phát sinh không tự rollback**.
- Retry toàn bộ phép tích có thể lặp lại hiệu ứng đã chạy.

Thiết kế FP thường ưu tiên dựng **dữ liệu kế hoạch bất biến**, sau đó để một tầng điều phối có transaction/idempotency thực hiện hiệu ứng cần thiết.

### 6.5. Việc kiểm tra trước không cấp phát thay cho kết quả

Ngay cả khi kết quả có số lượng **nhỏ hơn maxResults**, việc tạo đủ `count` object vẫn có thể quá nặng nếu `R` chứa đồ thị dữ liệu lớn. Đối với các tập dữ liệu khổng lồ, nên dùng phiên bản **lười** hoặc một API nhận callback tiêu thụ từng tổ hợp thay vì buộc trả `List<R>`.

## 7. Độ phức tạp và hiện tượng bùng nổ tổ hợp

Với hai trục kích thước \(m\) và \(n\), số cặp là:

\[
N=m\cdot n.
\]

Với \(k\) trục hữu hạn \(A_1,A_2,\ldots,A_k\):

\[
N=\prod_{i=1}^{k}|A_i|.
\]

Nếu **mỗi trục có \(q\) lựa chọn**, thì:

\[
N=q^k.
\]

Sự tăng trưởng **lũy thừa theo số trục** này làm nhiều ứng dụng tạo cấu hình/tập test trở thành vấn đề tài nguyên, dù mỗi trục chỉ có vài phần tử.

### 7.1. Một bảng số lượng để cảm nhận quy mô

| Số trục \(k\) | Số lựa chọn mỗi trục | Tổng tổ hợp \(N\) |
| ---: | ---: | ---: |
| 2 | 3 | 9 |
| 4 | 3 | 81 |
| 8 | 3 | 6.561 |
| 12 | 3 | 531.441 |
| 15 | 3 | 14.348.907 |
| 20 | 3 | 3.486.784.401 |
| 10 | 5 | 9.765.625 |

Với 20 trục, mỗi trục 3 giá trị, **số kết quả đã vượt 32-bit signed int**. Dù chỉ lưu một reference 8 byte cho mỗi kết quả, vài tỷ kết quả đã cần hàng chục GB cho references, chưa tính các tuple, object header, collection overhead và các giá trị con.

### 7.2. Chi phí tạo tuple phụ thuộc số trục

Nếu mỗi kết quả là một tuple gồm \(k\) phần tử, việc **sao chép tuple** để lưu độc lập thường tốn \(\Theta(k)\) thời gian và dung lượng references cho mỗi tổ hợp. Vì thế:

\[
\text{Thời gian tạo tất cả tuple}= \Theta(kN)
\]

trong mô hình mỗi phần tử tuple được tham chiếu/copy \(O(1)\) và không có combine tốn thêm công việc. Bộ nhớ lưu toàn bộ tuple cũng là \(\Theta(kN)\), ngoài dữ liệu nguồn.

Với hai trục cố định, \(k=2\) là hằng số nên thường viết \(\Theta(mn)\).

### 7.3. Không thể tạo ra \(N\) bản ghi mà không làm ít nhất \(N\) công việc

Nếu người dùng **bắt buộc lấy tất cả \(N\) tổ hợp**, bất kỳ thuật toán nào cũng cần ít nhất \(\Omega(N)\) lần phát kết quả; nếu mỗi kết quả có k field cần xuất đầy đủ, lower bound có thể \(\Omega(kN)\). Tối ưu hóa chỉ có thể:

- Giảm overhead tạo/giữ các object.
- Không tạo tổ hợp **bị loại bởi ràng buộc**.
- Chỉ phát từng kết quả khi cần.
- Đếm/tổng hợp mà **không liệt kê** nếu bài toán chỉ cần số lượng/thống kê.
- Chuyển sang thuật toán khác để tìm đúng những ứng viên phù hợp.

Không có mẹo `flatMap` khiến việc **vật chất hóa mọi kết quả** trở thành \(O(m+n)\).

### 7.4. Tính cardinality bằng `BigInteger` để không overflow

```java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;

static BigInteger combinationCount(
    List<? extends List<?>> axes
) {
    Objects.requireNonNull(axes, "axes");
    BigInteger count = BigInteger.ONE;
    for (List<?> axis : axes) {
        Objects.requireNonNull(axis, "axis");
        count = count.multiply(
            BigInteger.valueOf(axis.size())
        );
    }
    return count;
}
```

Ví dụ:

```java
var axes = List.of(
    List.of("red", "blue"),
    List.of("S", "M", "L"),
    List.of("bag", "box")
);

System.out.println(combinationCount(axes)); // 12
```

`BigInteger` cho phép đếm tổng tích vượt `long`. Hàm chỉ đi qua các trục **để lấy kích thước**, không liệt kê từng tuple. Chi phí số học phụ thuộc kích thước các số BigInteger trung gian; không nên gọi phép nhân BigInteger là \(O(1)\) trên những giá trị cực lớn.

### 7.5. Bất kỳ trục nào rỗng làm tích bằng rỗng

Nếu một trục có 0 lựa chọn, số cấu hình đầy đủ là 0, **bất kể các trục khác lớn đến đâu**. Có thể dùng điều kiện này để dừng sớm trước khi cấp phát hoặc mở rộng tiền tố.

## 8. Mở rộng thành ba trục: màu × cỡ × đóng gói

Đối với ba nguồn, một kết quả có dạng **bộ ba có thứ tự**:

\[
A\times B\times C
=\{(a,b,c)\mid a\in A,b\in B,c\in C\}.
\]

Với 2 màu, 3 cỡ, 2 kiểu đóng gói:

\[
2\cdot3\cdot2=12.
\]

### 8.1. Java `record Triple`

```java
record Triple<A, B, C>(A first, B second, C third) {}
```

### 8.2. Ba vòng lặp

```java
List<String> colors = List.of("red", "blue");
List<String> sizes = List.of("S", "M", "L");
List<String> packages = List.of("bag", "box");

List<Triple<String, String, String>> variants =
    new java.util.ArrayList<>();

for (String color : colors) {
    for (String size : sizes) {
        for (String packaging : packages) {
            variants.add(new Triple<>(
                color, size, packaging
            ));
        }
    }
}

System.out.println(variants.size()); // 12
```

Trục **ngoài cùng** thay đổi chậm nhất, trục **trong cùng** nhanh nhất. Nếu cần dữ liệu theo thứ tự nhóm khác, có thể đổi thứ tự vòng lặp, nhưng phải biết **thứ tự đầu ra quan sát được sẽ thay đổi**.

### 8.3. Ba `flatMap`/`map`

```java
List<Triple<String, String, String>> viaStream =
    colors.stream()
        .flatMap(color -> sizes.stream()
            .flatMap(size -> packages.stream()
                .map(packaging -> new Triple<>(
                    color, size, packaging
                ))))
        .toList();

System.out.println(viaStream.equals(variants)); // true
```

Hai `flatMap` đầu tiên mở rộng màu → kích cỡ → đóng gói; `map` trong cùng tạo đúng một Triple từ mỗi lựa chọn đóng gói. Các Stream con phải được tạo **mới** trong mỗi lần lambda được gọi.

### 8.4. Khi các trục có kiểu dữ liệu khác nhau

```java
record Color(String name) {}
record Size(String code) {}
record Packaging(String code) {}

record Variant(Color color, Size size, Packaging pack) {}
```

Model `Variant` có tên field rõ hơn `Triple<String,String,String>` trong logic nghiệp vụ. Generics vẫn hữu ích cho helper tổng quát, nhưng **kết quả miền nên diễn đạt đúng ý nghĩa của từng chiều**.

### 8.5. Không nên gộp kiểu mọi trục thành `Object` tùy tiện

`List<List<Object>>` cho phép chứa nhiều kiểu nhưng làm mất thông tin kiểu riêng từng trục. Với một sản phẩm có cấu trúc cố định, dùng record ba field typed; với số trục thay đổi **động** theo metadata, một danh sách các lựa chọn cùng kiểu `T` hoặc một mô hình `AxisValue` có tag có thể hợp lý hơn.

## 9. Tích của \(k\) trục: nhân dần các tiền tố

Để mở rộng 3, 4 hay 20 trục, ta có thể tích lũy danh sách **các tiền tố đã chọn**.

Ban đầu, trước khi xét trục nào, có **một tiền tố rỗng**:

```text
R0 = [[]]
```

Sau mỗi trục, mỗi tiền tố được nối thêm mọi giá trị của trục mới:

```text
Trục 1 = [red, blue]
R1 = [[red], [blue]]

Trục 2 = [S, M]
R2 = [[red,S], [red,M], [blue,S], [blue,M]]

Trục 3 = [bag, box]
R3 = [[red,S,bag], [red,S,box],
      [red,M,bag], [red,M,box],
      [blue,S,bag], [blue,S,box],
      [blue,M,bag], [blue,M,box]]
```

### 9.1. Vì sao bắt đầu bằng `[[]]` chứ không phải `[]`?

Nếu khởi tạo kết quả `[]`, không có tiền tố nào để mở rộng, nên ngay cả một trục có giá trị cũng không tạo được kết quả. **Phần tử đơn vị** của phép tích tuần tự hóa là *một cấu hình chưa chọn gì*, không phải *không có cấu hình*.

Trong toán học tích của **không trục** được quy ước có đúng **một bộ rỗng**, giúp các phép fold/product có phần tử đơn vị:

\[
\prod_{i=1}^{0}|A_i|=1.
\]

Đây là một quy ước đại số hữu ích. Trong một ứng dụng bán hàng, hệ thống có thể chọn **từ chối không có trục cấu hình** thay vì trả một biến thể rỗng; phải ghi policy rõ và validate ở tầng domain.

### 9.2. Implement `productAll` với giới hạn đầu ra

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static <T> List<List<T>> productAll(
    List<? extends List<? extends T>> axes,
    int maxTuples
) {
    Objects.requireNonNull(axes, "axes");
    if (maxTuples < 1) {
        throw new IllegalArgumentException(
            "maxTuples must be positive"
        );
    }

    // Kiểm tra toàn bộ trục trước khi sinh tổ hợp.
    BigInteger count = BigInteger.ONE;
    boolean anyEmpty = false;
    for (List<? extends T> axis : axes) {
        Objects.requireNonNull(axis, "axis");
        if (axis.isEmpty()) {
            anyEmpty = true;
        }
        count = count.multiply(
            BigInteger.valueOf(axis.size())
        );
    }
    if (anyEmpty) {
        return List.of();
    }
    if (count.compareTo(
        BigInteger.valueOf(maxTuples)
    ) > 0) {
        throw new IllegalArgumentException(
            "Too many combinations: " + count
        );
    }

    // Phần tử đơn vị: một tiền tố rỗng.
    List<List<T>> prefixes = List.of(List.of());
    for (List<? extends T> axis : axes) {
        List<List<T>> next = new ArrayList<>();
        for (List<T> prefix : prefixes) {
            for (T value : axis) {
                List<T> tuple = new ArrayList<>(prefix);
                tuple.add(value);
                next.add(List.copyOf(tuple));
            }
        }
        prefixes = List.copyOf(next);
    }
    return prefixes;
}
```

Sử dụng:

```java
List<List<String>> choices = List.of(
    List.of("red", "blue"),
    List.of("S", "M"),
    List.of("bag", "box")
);

List<List<String>> all = productAll(choices, 100);
System.out.println(all.size()); // 8
System.out.println(all.get(0)); // [red, S, bag]
System.out.println(all.get(7)); // [blue, M, box]
```

### 9.3. Trục rỗng và không có trục

```java
System.out.println(
    productAll(List.of(), 100)
);
// [[]] — một tuple rỗng.

System.out.println(
    productAll(
        List.of(List.of("A"), List.<String>of()),
        100
    )
);
// [] — có một trục rỗng, không có tuple đầy đủ.
```

Sự phân biệt giữa **một tuple rỗng** và **danh sách tuple rỗng** là chi tiết nền tảng khi xây API đa chiều. Bỏ qua nó dễ làm các phép fold hoặc pipeline sinh cấu hình sai.

### 9.4. Tính đúng bằng bất biến tiền tố

Sau khi xử lý \(j\) trục đầu tiên, invariant là:

> `prefixes` chứa đúng các tuple chọn một giá trị ở mỗi trong \(j\) trục đầu, theo thứ tự liệt kê đã quy ước.

**Base:** khi \(j=0\), có đúng một tuple rỗng. **Bước quy nạp:** mỗi prefix được ghép với **mọi** giá trị trong trục \(j+1\), nên sinh đúng mọi tuple độ dài \(j+1\), không bỏ qua và không tạo giá trị ngoài các trục. Nếu một trục rỗng, không có tuple hoàn chỉnh.

### 9.5. Chi phí của cách mở rộng tiền tố

Nếu các trục có kích thước \(n_1,\ldots,n_k\), số tuple cuối là \(P=\prod_i n_i\). Ở bước j, phải tạo \(\prod_{i=1}^{j} n_i\) tiền tố độ dài j và sao chép chúng. Tổng thời gian phụ thuộc vào **tất cả các mức tiền tố**:

\[
\sum_{j=1}^{k} O\!\left(
j\prod_{i=1}^{j} n_i
\right).
\]

Với mỗi \(n_i\geq1\), số tuple cuối không nhỏ hơn mỗi mức tiền tố, nên có upper bound \(O(k^2P)\) cho cách thực hiện materialize các mức; trong nhiều trường hợp trục có ít nhất hai lựa chọn và sản phẩm tăng nhanh, phần gần cuối chi phối ở mức gần \(O(kP)\). Không nên tuyên bố một thuật toán vật chất hóa tất cả các tuple độ dài k có thể dùng ít hơn \(\Omega(kP)\) công việc để ghi đủ references.

Về bộ nhớ: bản này giữ **hai thế hệ tiền tố** cùng lúc trong mỗi vòng; peak memory phụ thuộc số tiền tố lớn nhất và độ dài của chúng. Nếu có trục rỗng nằm muộn, kiểm tra trước `anyEmpty` giúp **không sinh hàng triệu tiền tố rồi mới biết kết quả cuối rỗng**.

## 10. Tích Descartes lười: chỉ tạo tuple khi người dùng duyệt tới

Nếu có 5 triệu tổ hợp nhưng UI chỉ cần hiển thị 20 dòng đầu, materialize toàn bộ danh sách là không cần thiết. Một **iterator lười** giữ **vị trí hiện tại trên mỗi trục** và chỉ tạo tuple khi `next()` được gọi.

### 10.1. Bộ đếm đa chữ số (*mixed-radix counter*)

Giả sử có:

```text
A = [red, blue]
B = [S, M, L]
C = [bag, box]
```

Giữ chỉ số:

```text
[i, j, k] ban đầu = [0,0,0].

[0,0,0] -> red, S, bag
[0,0,1] -> red, S, box
[0,1,0] -> red, M, bag
[0,1,1] -> red, M, box
[0,2,0] -> red, L, bag
[0,2,1] -> red, L, box
[1,0,0] -> blue,S, bag
...
[1,2,1] -> blue,L, box
```

Tăng chỉ số **trục cuối** trước; khi vượt giới hạn, đưa nó về 0 và **nhớ** sang trục trước, giống một bộ đếm với mỗi chữ số có cơ số bằng kích thước trục tương ứng.

### 10.2. Implementation `Iterable<List<T>>` Java 17

Tạo file `CartesianLazyDemo.java`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class CartesianLazyDemo {
    private CartesianLazyDemo() {}

    static <T> Iterable<List<T>> cartesianLazy(
        List<? extends List<? extends T>> axes
    ) {
        Objects.requireNonNull(axes, "axes");

        // Snapshot cấu trúc từng trục một lần.
        List<List<T>> copied = new ArrayList<>();
        for (List<? extends T> axis : axes) {
            copied.add(List.copyOf(
                Objects.requireNonNull(axis, "axis")
            ));
        }
        List<List<T>> snapshot = List.copyOf(copied);

        return () -> new Iterator<>() {
            private final int[] positions =
                new int[snapshot.size()];
            private boolean available =
                snapshot.stream().noneMatch(List::isEmpty);

            @Override
            public boolean hasNext() {
                return available;
            }

            @Override
            public List<T> next() {
                if (!available) {
                    throw new NoSuchElementException();
                }

                List<T> tuple =
                    new ArrayList<>(positions.length);
                for (int axis = 0;
                     axis < positions.length;
                     axis++) {
                    tuple.add(snapshot.get(axis).get(
                        positions[axis]
                    ));
                }

                // Tăng trục cuối trước, rồi carry
                // về trục trước nếu đạt giới hạn.
                boolean overflowed = true;
                for (int axis = positions.length - 1;
                     axis >= 0;
                     axis--) {
                    positions[axis]++;
                    if (positions[axis] <
                        snapshot.get(axis).size()) {
                        overflowed = false;
                        break;
                    }
                    positions[axis] = 0;
                }

                if (overflowed) {
                    available = false;
                }
                return List.copyOf(tuple);
            }
        };
    }

    public static void main(String[] args) {
        List<List<String>> axes = List.of(
            List.of("red", "blue"),
            List.of("S", "M"),
            List.of("bag", "box")
        );

        int seen = 0;
        for (List<String> tuple : cartesianLazy(axes)) {
            System.out.println(tuple);
            seen++;
            if (seen == 3) {
                break; // Không tạo 5 tuple còn lại.
            }
        }

        System.out.println("generated=" + seen); // 3
        System.out.println(
            cartesianLazy(List.<List<String>>of())
                .iterator()
                .next()
        ); // [] — một tuple rỗng.
        System.out.println("PASS");
    }
}
```

### 10.3. Kiểm tra các trường hợp biên của iterator

- **Không có trục:** `snapshot.size()==0`, `noneMatch` trên Stream rỗng trả true, nên phát **một tuple rỗng**; sau đó `overflowed=true`, iterator kết thúc.
- **Có trục rỗng:** `noneMatch(List::isEmpty)` trả false, nên `hasNext()` là false ngay từ đầu.
- **Tất cả trục có giá trị:** phát tuple theo thứ tự trục đầu chậm nhất, trục cuối nhanh nhất.
- **Gọi `next()` sau khi hết:** ném `NoSuchElementException`, đúng hợp đồng Iterator.
- **Duyệt hai lần:** mỗi lời gọi `iterator()` trả một object Iterator mới bắt đầu lại từ chỉ số 0; không có việc tái sử dụng một Stream đã tiêu thụ.

### 10.4. Bộ nhớ và thời gian của iterator

Nếu tổng số phần tử ở các trục là \(S=\sum_i |A_i|\), việc copy cấu trúc nguồn tốn \(O(S)\) references, cộng \(O(k)\) chỉ số vị trí. Mỗi lần `next()`:

- Đọc \(k\) giá trị và tạo một tuple độ dài k → \(O(k)\) thời gian và \(O(k)\) bộ nhớ cho **tuple được phát**.
- Cập nhật bộ đếm có worst-case \(O(k)\); bình quân thường ít hơn nếu trục cuối có nhiều lựa chọn.
- **Không giữ mọi tuple đã phát**, trừ khi caller tự lưu.

Nếu caller thu toàn bộ vào List, bộ nhớ kết quả lại tăng \(O(kP)\). Tính lười là **không tạo trước**, không phải phép màu làm kết quả đầy đủ mất chi phí.

### 10.5. Ranh giới immutability của snapshot

`List.copyOf(axis)` giữ snapshot **cấu trúc của các trục**, nhưng nếu `T` là object mutable, những object ấy vẫn được chia sẻ reference. Ví dụ dùng String bất biến, nên cấu hình đã được chọn ổn định theo giá trị.

### 10.6. Khi nào nên chọn iterator thay Stream?

`Iterable` giúp caller duyệt bằng `for-each`, dừng sớm bằng `break` và tạo iterator mới cho lần duyệt khác. `Stream` thuận tiện khi cần `map/filter/limit` và composition, nhưng **một instance Stream chỉ tiêu thụ một lần**. Hai API có thể cùng hữu ích tùy hợp đồng; không cần cưỡng ép mọi bài toán về một loại abstraction.

## 11. Thêm ràng buộc vào tổ hợp: lọc sớm hay lọc muộn?

Không phải mọi cặp hoặc tuple đều hợp lệ. Ví dụ màu xanh không có cỡ XS, hoặc một vùng giao hàng không hỗ trợ một dạng đóng gói.

### 11.1. Ràng buộc độc lập từng trục

Giả sử chỉ có hai trục A và B. Ta muốn các `a` thỏa `p(a)` và các `b` thỏa `q(b)`. Có hai cách:

**Cách 1:** tạo tích rồi lọc:

```java
List<Pair<String, Integer>> selected =
    cartesian(
        List.of("red", "blue", "green"),
        List.of(1, 2, 3, 4)
    ).stream()
        .filter(pair ->
            !pair.left().equals("green") &&
            pair.right() % 2 == 0
        )
        .toList();
```

**Cách 2:** lọc trục trước rồi mới tạo tích:

```java
List<String> colors = List.of("red", "blue", "green")
    .stream()
    .filter(c -> !c.equals("green"))
    .toList();

List<Integer> sizes = List.of(1, 2, 3, 4)
    .stream()
    .filter(n -> n % 2 == 0)
    .toList();

List<Pair<String, Integer>> selectedEarly =
    cartesian(colors, sizes);

System.out.println(selected.equals(selectedEarly)); // true
```

Nếu predicate thuần và không phụ thuộc vào chiều còn lại, hai cách có cùng **kết quả theo giá trị và thứ tự List duyệt**. Tuy nhiên cách 2 chỉ sinh \(2\times2=4\) cặp thay vì \(3\times4=12\) cặp ban đầu.

### 11.2. Luật lọc độc lập

Với \(p:A\to Boolean\), \(q:B\to Boolean\) thuần:

\[
\{(a,b)\in A\times B\mid p(a)\land q(b)\}
=\{a\in A\mid p(a)\}\times\{b\in B\mid q(b)\}.
\]

Ý nghĩa: **đưa predicate độc lập xuống đúng nguồn của nó** trước khi nhân. Tên quen thuộc trong database là **predicate pushdown**. Đây là một quy tắc vừa rõ ngữ nghĩa vừa giảm cardinality trung gian.

### 11.3. Ràng buộc liên trục không thể đưa nguyên vẹn vào một trục

```java
record Color(String name) {}
record Size(String code) {}

static boolean supported(Color color, Size size) {
    return !(color.name().equals("green")
        && size.code().equals("XS"));
}
```

Điều kiện `supported(color,size)` **phụ thuộc đồng thời vào hai giá trị**; không thể lọc riêng colors hoặc sizes mà vẫn giữ đầy đủ các cặp hợp lệ. Cần kiểm tra khi đã chọn đủ những trục mà điều kiện phụ thuộc:

```java
List<Pair<Color, Size>> valid = colorsTyped.stream()
    .flatMap(color -> sizesTyped.stream()
        .filter(size -> supported(color, size))
        .map(size -> new Pair<>(color, size)))
    .toList();
```

`colorsTyped` và `sizesTyped` ở đây là List được khai báo ở caller. Predicate được đặt **trước khi tạo Pair**, nên tránh allocation cho cặp không hợp lệ, dù vẫn phải đánh giá mỗi cặp ứng viên trong trường hợp tổng quát.

### 11.4. Pruning khi có nhiều trục

Với \(A\times B\times C\), nếu sau khi chọn \((a,b)\) đã biết không có \(c\) nào hợp lệ, có thể **bỏ cả nhánh** trước khi duyệt C:

```java
for (A a : axisA) {
    for (B b : axisB) {
        if (!compatibleAB(a, b)) {
            continue;
        }
        for (C c : axisC) {
            if (compatibleABC(a, b, c)) {
                emit(a, b, c);
            }
        }
    }
}
```

Đây là mã **minh họa** với kiểu `A/B/C` và helper `compatibleAB`/`emit` giả định. Điểm cốt lõi là **điều kiện phụ thuộc vào prefix đã biết** có thể được kiểm tra trước khi mở rộng trục kế tiếp.

### 11.5. Không tự ý thay đổi thứ tự thực thi predicate có side effect

Nếu `p(a)` hay `q(b)` ghi log, cập nhật counter, đọc đồng hồ hoặc ném lỗi, cách “lọc trục trước” có thể khiến predicate chạy **số lần/thứ tự khác** so với lọc từng cặp. Luật phân phối ở trên là luật về **tập kết quả trong ngữ cảnh thuần khiết**, không bảo đảm thay thế biểu thức luôn giữ nguyên mọi side effect.

### 11.6. Selectivity và dự báo kết quả

Nếu A có m phần tử, B có n phần tử, sau lọc trục A còn \(m'\), B còn \(n'\), số cặp trước ràng buộc liên trục giảm từ \(mn\) xuống \(m'n'\). Với một join có predicate phụ thuộc cả hai, phải dự đoán **selectivity** của điều kiện để ước lượng output; không có công thức chung nói rằng sẽ luôn còn \(mn/2\) hay một tỷ lệ cố định.

## 12. Các phép toán dễ nhầm với tích Descartes

### 12.1. `zip`: ghép theo vị trí, không phải mọi cặp

```text
A = [a,b,c]
B = [1,2]

Cartesian A×B:
(a,1),(a,2),(b,1),(b,2),(c,1),(c,2)
=> 3×2 = 6 cặp.

Zip(A,B):
(a,1),(b,2)
=> min(3,2) = 2 cặp với chính sách truncate.
```

`zip` có thể được định nghĩa theo chính sách **truncate**, **pad** hoặc **fail nếu độ dài khác nhau**. Không có một luật bắt buộc chung cho mọi thư viện; phải đọc API. Cartesian product không căn các phần tử theo index cùng vị trí, mà ghép **mỗi** A với **mọi** B.

### 12.2. Combination: chọn phần tử mà không quan tâm thứ tự

Cho tập \(S=\{a,b,c\}\), chọn 2 phần tử phân biệt **không tính thứ tự**:

```text
Combination size 2:
{a,b}, {a,c}, {b,c}  => C(3,2)=3
```

Nếu dùng \(S\times S\), có \(3^2=9\) cặp **có thứ tự và cho phép cùng phần tử ở hai vị trí**, gồm \((a,a)\), \((a,b)\), \((b,a)\), v.v. Đây là bài toán khác.

### 12.3. Permutation: sắp thứ tự không lặp phần tử

Với 3 phần tử phân biệt, số cách sắp cả 3 là \(3!=6\):

```text
(a,b,c), (a,c,b),
(b,a,c), (b,c,a),
(c,a,b), (c,b,a)
```

Trong khi \(S^3=S\times S\times S\) có \(3^3=27\) tuple nếu **cho phép chọn lại cùng giá trị** ở mỗi vị trí. Muốn permutation phải thêm ràng buộc **các vị trí chọn phần tử khác nhau**.

### 12.4. Bảng so sánh nhanh

| Toán tử | Quy tắc | Với n phần tử phân biệt |
| --- | --- | --- |
| Product \(S\times S\) | Cặp có thứ tự, có thể lặp giá trị | \(n^2\) |
| Cặp có thứ tự, không chọn trùng | \((a,b), a\neq b\) | \(n(n-1)\) |
| Combination 2, không lặp | Chọn nhóm \(\{a,b\}\) | \(\binom n2\) |
| Combination 2, có lặp | Cho phép \(\{a,a\}\) | \(\binom{n+1}{2}\) |
| Permutation toàn phần | Sắp thứ tự tất cả n item phân biệt | \(n!\) |
| Zip hai List | Ghép theo index | Thường \(\min(m,n)\) với truncate |

Những công thức combination/permutation giả định các item **phân biệt** và mô hình chọn được nêu rõ. Nếu nguồn chứa duplicate theo equality, phải xác định item identity và semantics trước khi áp dụng.

## 13. Self-product: ghép một nguồn với chính nó

Một nhu cầu phổ biến là tạo các cặp giữa những phần tử cùng một nguồn: mọi cặp nhân viên để đánh giá xung đột lịch, mọi cặp điểm để tính khoảng cách, mọi hai đối tượng để so sánh.

### 13.1. Mọi cặp có thứ tự

```java
List<String> people = List.of("An", "Bình", "Chi");
List<Pair<String, String>> pairs =
    cartesian(people, people);
System.out.println(pairs.size()); // 9
```

Kết quả có \((An,An)\), \((An,Bình)\), \((Bình,An)\), ...; **đường chéo** và hai hướng đều xuất hiện.

### 13.2. Chỉ cặp người khác nhau, phân biệt hai hướng

```java
List<Pair<String, String>> directed = people.stream()
    .flatMap(a -> people.stream()
        .filter(b -> !a.equals(b))
        .map(b -> new Pair<>(a, b)))
    .toList();

System.out.println(directed.size()); // 6
```

Nếu người có thể trùng tên nhưng khác ID, không được dùng equality của tên để xác định “cùng người”: dùng ID ổn định hoặc vị trí/index tùy nghiệp vụ.

### 13.3. Cặp không phân biệt chiều: dùng chỉ số \(i<j\)

```java
List<Pair<String, String>> undirected =
    new java.util.ArrayList<>();
for (int i = 0; i < people.size(); i++) {
    for (int j = i + 1; j < people.size(); j++) {
        undirected.add(new Pair<>(
            people.get(i),
            people.get(j)
        ));
    }
}

System.out.println(undirected.size()); // 3
```

Chỉ số \(i<j\) sinh một lần cho mỗi **cặp vị trí khác nhau**, không tạo \((An,An)\), không tạo cả hai hướng. Số cặp \(\binom n2=n(n-1)/2\). Nếu các vị trí chứa cùng giá trị text, vẫn có thể có những cặp bằng nhau theo equality vì **vị trí khác nhau**; cân nhắc deduplicate trước nếu muốn chọn theo giá trị phân biệt.

### 13.4. Cặp không phân biệt chiều và cho phép lặp: \(i\leq j\)

Thay `j=i+1` bằng `j=i`, ta có các cặp đường chéo, tổng \(n(n+1)/2\). Đây là **combination có lặp** theo vị trí. Chọn đúng mô hình sẽ giảm số cặp trước khi tính toán đắt thay vì sinh \(n^2\) rồi `distinct()`.

## 14. SQL CROSS JOIN và INNER JOIN: cùng khái niệm, khác mục tiêu truy vấn

Trong SQL, `CROSS JOIN` kết hợp mỗi hàng nguồn trái với **mọi hàng nguồn phải**. Với hai bảng có m và n hàng, số hàng của cross join là \(mn\), tính cả duplicate rows theo semantics của SQL bag mặc định.

### 14.1. Ví dụ CROSS JOIN

```sql
SELECT
    c.color_code,
    s.size_code
FROM colors AS c
CROSS JOIN sizes AS s;
```

Nếu `colors` có 3 hàng và `sizes` có 4 hàng, kết quả có 12 hàng, **trước khi** áp dụng bất kỳ điều kiện WHERE/HAVING nào. Không có `ORDER BY`, SQL **không cam kết thứ tự hàng**; đừng suy từ nested loops Java rằng database sẽ xuất theo thứ tự bảng trái rồi bảng phải.

### 14.2. Khi có điều kiện liên trục: join

Giả sử chỉ muốn những biến thể được cho phép trong bảng `supported_variants`:

```sql
SELECT
    c.color_code,
    s.size_code
FROM colors AS c
CROSS JOIN sizes AS s
WHERE EXISTS (
    SELECT 1
    FROM supported_variants AS v
    WHERE v.color_code = c.color_code
      AND v.size_code = s.size_code
);
```

Hoặc diễn đạt bằng join theo khóa khi bảng support chứa các cặp hợp lệ:

```sql
SELECT
    c.color_code,
    s.size_code
FROM supported_variants AS v
JOIN colors AS c
  ON c.color_code = v.color_code
JOIN sizes AS s
  ON s.size_code = v.size_code;
```

Hai truy vấn có thể cho **khác multiplicity** nếu dữ liệu có duplicate rows hoặc `supported_variants` không unique theo cặp khóa. Trong ứng dụng thật cần primary/unique constraints và mục tiêu bag/set rõ trước khi khẳng định tương đương.

### 14.3. SQL optimizer có thể không dựng cross join trung gian

Một truy vấn viết `CROSS JOIN ... WHERE ...` không có nghĩa database bắt buộc **materialize tất cả \(mn\) hàng** rồi mới lọc. Optimizer có thể pushdown predicate, chọn hash join, nested loop join hoặc các kế hoạch khác theo chỉ số, thống kê và ràng buộc. Tuy nhiên nếu kết quả thật sự là toàn bộ cặp, chi phí **truy xuất/phát \(mn\) hàng** vẫn là yếu tố không thể bỏ qua.

### 14.4. Tránh accidental Cartesian join

Khi quên điều kiện nối hai bảng trong truy vấn, số hàng có thể tăng bất ngờ từ vài nghìn lên hàng triệu. Nên:

- Diễn đạt điều kiện join một cách tường minh.
- Kiểm tra estimated/actual row counts.
- Đặt giới hạn truy vấn và pagination nếu phù hợp.
- Không mặc định `LIMIT 100` làm query rẻ: optimizer vẫn có thể cần xử lý nhiều hàng tùy query/ordering/filtering.
- Dùng `ORDER BY` nếu consumer thực sự phụ thuộc thứ tự.

### 14.5. SQL NULL và Java null khác bối cảnh

SQL dùng logic ba giá trị cho biểu thức điều kiện với NULL; `JOIN ON a=b` thường không coi hai NULL là bằng nhau trong điều kiện thông thường. Java `Objects.equals(null,null)` trả true. Khi dịch luật về join/tập hợp từ Java sang SQL, cần xét kỹ **null semantics**, duplicate semantics và collation để không tuyên bố hai phép biến đổi tương đương khi thật ra khác.

## 15. Case study Java 17: tạo biến thể sản phẩm và lọc cấu hình không hợp lệ

### 15.1. Bối cảnh nghiệp vụ

Một cửa hàng bán sản phẩm có:

- **Màu:** RED, BLUE, GREEN.
- **Kích cỡ:** S, M.
- **Đóng gói:** BAG, BOX.
- **Giá cơ sở:** 1.000 cents.
- Màu BLUE cộng 100 cents, GREEN cộng 200 cents.
- Kích cỡ M cộng 50 cents.
- Đóng gói BOX cộng 25 cents.

Tích Descartes thô có \(3\times2\times2=12\) ứng viên. Nhưng có hai ràng buộc:

1. GREEN không hỗ trợ kích cỡ S.
2. BOX chỉ dành cho kích cỡ M.

Theo đó, số biến thể hợp lệ là **8**:

| Màu | Cỡ | Đóng gói | Giá cents |
| --- | --- | --- | ---: |
| RED | S | BAG | 1.000 |
| RED | M | BAG | 1.050 |
| RED | M | BOX | 1.075 |
| BLUE | S | BAG | 1.100 |
| BLUE | M | BAG | 1.150 |
| BLUE | M | BOX | 1.175 |
| GREEN | M | BAG | 1.250 |
| GREEN | M | BOX | 1.275 |

Ta muốn mã nguồn:

- **Không sửa** các danh sách đầu vào.
- Dùng **record** chứa giá trị cấu hình có kiểm tra hợp lệ.
- Kiểm tra trần cardinality trước khi liệt kê mọi ứng viên.
- Áp ràng buộc **sớm ở trục phù hợp** để không tạo `Variant` vô ích.
- Dùng số nguyên cents với `Math.addExact` để phát hiện overflow.
- Trả danh sách **không cho sửa cấu trúc**, có encounter order xác định.

### 15.2. Chương trình Java 17 độc lập

Tạo file `ProductVariantCartesianDemo.java`:

```java
import java.util.List;
import java.util.Objects;

public final class ProductVariantCartesianDemo {
    private ProductVariantCartesianDemo() {}

    record Color(String code, long extraCents) {
        Color {
            Objects.requireNonNull(code, "code");
            if (code.isBlank() || extraCents < 0) {
                throw new IllegalArgumentException("Invalid color");
            }
        }
    }

    record Size(String code, long extraCents) {
        Size {
            Objects.requireNonNull(code, "code");
            if (code.isBlank() || extraCents < 0) {
                throw new IllegalArgumentException("Invalid size");
            }
        }
    }

    record Packaging(String code, long extraCents) {
        Packaging {
            Objects.requireNonNull(code, "code");
            if (code.isBlank() || extraCents < 0) {
                throw new IllegalArgumentException("Invalid packaging");
            }
        }
    }

    record Policy(long baseCents, int maxCandidates) {
        Policy {
            if (baseCents < 0 || maxCandidates < 1) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    record Variant(
        Color color,
        Size size,
        Packaging packaging,
        long priceCents
    ) {
        Variant {
            Objects.requireNonNull(color, "color");
            Objects.requireNonNull(size, "size");
            Objects.requireNonNull(packaging, "packaging");
            if (priceCents < 0) {
                throw new IllegalArgumentException("Negative price");
            }
        }

        String sku() {
            return color.code() + "-" + size.code() +
                "-" + packaging.code();
        }
    }

    static boolean allowedColorSize(Color color, Size size) {
        return !(color.code().equals("GREEN") &&
            size.code().equals("S"));
    }

    static boolean allowedSizePackaging(
        Size size,
        Packaging packaging
    ) {
        return !packaging.code().equals("BOX") ||
            size.code().equals("M");
    }

    static Variant makeVariant(
        Policy policy,
        Color color,
        Size size,
        Packaging packaging
    ) {
        long extras = Math.addExact(
            color.extraCents(),
            Math.addExact(
                size.extraCents(),
                packaging.extraCents()
            )
        );
        long price = Math.addExact(
            policy.baseCents(), extras
        );

        return new Variant(
            color, size, packaging, price
        );
    }

    static List<Variant> generate(
        Policy policy,
        List<Color> colors,
        List<Size> sizes,
        List<Packaging> packages
    ) {
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(colors, "colors");
        Objects.requireNonNull(sizes, "sizes");
        Objects.requireNonNull(packages, "packages");

        // Upper bound trước khi áp điều kiện nghiệp vụ.
        long candidates = Math.multiplyExact(
            Math.multiplyExact(
                (long) colors.size(),
                (long) sizes.size()
            ),
            (long) packages.size()
        );
        if (candidates > policy.maxCandidates()) {
            throw new IllegalArgumentException(
                "Too many candidates: " + candidates
            );
        }

        return colors.stream()
            .flatMap(color -> sizes.stream()
                .filter(size ->
                    allowedColorSize(color, size)
                )
                .flatMap(size -> packages.stream()
                    .filter(packaging ->
                        allowedSizePackaging(size, packaging)
                    )
                    .map(packaging -> makeVariant(
                        policy, color, size, packaging
                    ))
                )
            )
            .toList();
    }

    public static void main(String[] args) {
        List<Color> colors = List.of(
            new Color("RED", 0),
            new Color("BLUE", 100),
            new Color("GREEN", 200)
        );
        List<Size> sizes = List.of(
            new Size("S", 0),
            new Size("M", 50)
        );
        List<Packaging> packages = List.of(
            new Packaging("BAG", 0),
            new Packaging("BOX", 25)
        );

        Policy policy = new Policy(1_000, 100);
        List<Variant> variants = generate(
            policy, colors, sizes, packages
        );

        if (variants.size() != 8) {
            throw new AssertionError("Expected 8 variants");
        }
        if (!variants.get(0).sku().equals("RED-S-BAG") ||
            !variants.get(7).sku().equals("GREEN-M-BOX")) {
            throw new AssertionError("Unexpected order");
        }

        for (Variant variant : variants) {
            if (!allowedColorSize(
                variant.color(), variant.size()
            ) || !allowedSizePackaging(
                variant.size(), variant.packaging()
            )) {
                throw new AssertionError("Invalid combination");
            }
            System.out.println(
                variant.sku() + " " + variant.priceCents()
            );
        }

        long total = variants.stream()
            .mapToLong(Variant::priceCents)
            .reduce(0L, Math::addExact);

        if (total != 9_075L) {
            throw new AssertionError("Unexpected total");
        }

        // Stream.toList() trả List unmodifiable.
        try {
            variants.clear();
            throw new AssertionError("Expected unmodifiable List");
        } catch (UnsupportedOperationException expected) {
            // Thành công: không đổi cấu trúc List.
        }

        System.out.println("candidateCount=12");
        System.out.println("validCount=8");
        System.out.println("priceSum=" + total);
        System.out.println("PASS");
    }
}
```

### 15.3. Cách chạy và output cuối

Với JDK 17:

```bash
javac ProductVariantCartesianDemo.java
java ProductVariantCartesianDemo
```

Chương trình in lần lượt tám dòng SKU/giá theo bảng đã cho, rồi:

```text
candidateCount=12
validCount=8
priceSum=9075
PASS
```

### 15.4. Phân tích pipeline

```text
3 Color
   |
   +--> 2 Size
           |
           +-- filter allowedColorSize
           |
           +--> 2 Packaging
                   |
                   +-- filter allowedSizePackaging
                   |
                   +-- map -> Variant
                                |
                                v
                           8 kết quả
```

Với RED và BLUE, mọi SIZE hợp lệ; trong số bốn cặp `Size × Packaging`, chỉ `S-BOX` không hợp lệ, nên mỗi màu tạo **3** biến thể. Với GREEN, chỉ M hợp lệ, tạo **2** biến thể với BAG/BOX. Tổng \(3+3+2=8\).

### 15.5. Những giới hạn của case study

1. Kiểm tra `candidates` là giới hạn **bảo thủ trước lọc**. Có thể từ chối một tập nguồn khổng lồ dù chỉ một số ít cấu hình hợp lệ. Với use case như thế, cần giới hạn **số kết quả hợp lệ phát ra**, pruning mạnh hơn hoặc chiến lược truy vấn trực tiếp.
2. Chương trình giả định **mã màu, cỡ, đóng gói** là định danh đúng và duy nhất theo miền. Nếu nguồn có mã lặp, sẽ có SKU lặp; một hệ thống thương mại cần validation uniqueness.
3. Các record chứa String và primitive nên phù hợp làm immutable values. `List` đầu vào phải không bị sửa đồng thời trong lúc Stream tiêu thụ; muốn snapshot, tạo `List.copyOf` khi đi vào ranh giới.
4. Tính giá chỉ dựa trên policy và ba cấu hình, **không** đọc tồn kho, thời gian, phí ship hoặc exchange rate. Nếu thêm các dependency này phải đưa chúng vào input/snapshot rõ.
5. Kết quả chứa tất cả các biến thể hợp lệ theo dữ liệu mẫu; nó **không** bảo đảm còn tồn kho khi người dùng mua, không tạo reservation và không xử lý transaction.
6. Dùng `Math.addExact` làm overflow trở thành lỗi nhìn thấy được. `reduce(0L,Math::addExact)` tránh việc tổng bị wrap âm một cách âm thầm như phép cộng `long` thông thường.
7. Thứ tự output theo trục **Color → Size → Packaging** và encounter order của các List nguồn. Nếu thay đầu vào bằng một Set không có encounter order hoặc đổi sang terminal unordered, thứ tự in có thể khác.

### 15.6. Tại sao ví dụ này thuộc tư duy hàm?

**Điều kiện hợp lệ** được tách thành các predicate nhỏ có thể kiểm thử; `makeVariant` là hàm tính toán dựa trên các value objects; `flatMap` và `map` biểu diễn cách mở rộng dữ liệu theo nhiều trục. Tầng sản sinh dữ liệu không cần sửa một collection đầu vào hoặc giữ biến đếm global. Đây là một cách diễn đạt có thể suy luận; nhưng việc dùng functional syntax **không loại bỏ** trách nhiệm kiểm soát cardinality và overflow.

## 16. Sinh tổ hợp trong TypeScript bằng generator

JavaScript/TypeScript có cú pháp generator `function*` với `yield`. Nó cho phép xây một iterator phát từng tuple mà không materialize toàn bộ.

### 16.1. Generator hai trục

```ts
function* cartesian<A, B>(
  left: readonly A[],
  right: readonly B[]
): Generator<readonly [A, B]> {
  for (const a of left) {
    for (const b of right) {
      yield [a, b] as const;
    }
  }
}

const gen = cartesian(
  ["red", "blue"],
  ["S", "M"]
);

for (const [color, size] of gen) {
  console.log(color + "-" + size);
}
// red-S, red-M, blue-S, blue-M
```

`readonly A[]` và tuple `readonly [A,B]` cung cấp ràng buộc **tại compile time** trong TypeScript; chúng không tự deep-freeze mảng hoặc các phần tử ở runtime JavaScript. Nếu có alias khác sửa đầu vào trong lúc generator đang duyệt, nội dung phát ra có thể thay đổi.

### 16.2. Generator nhiều trục bằng đệ quy backtracking

```ts
function* productAll<T>(
  axes: readonly (readonly T[])[]
): Generator<readonly T[]> {
  const prefix: T[] = [];

  function* walk(index: number): Generator<readonly T[]> {
    if (index === axes.length) {
      yield [...prefix]; // Snapshot của một tuple.
      return;
    }
    for (const item of axes[index]) {
      prefix.push(item);
      try {
        yield* walk(index + 1);
      } finally {
        prefix.pop();
      }
    }
  }

  yield* walk(0);
}

const values = productAll([
  ["red", "blue"],
  ["S", "M"],
  ["bag", "box"]
]);

console.log(values.next().value); // ["red","S","bag"]
console.log(values.next().value); // ["red","S","box"]
```

Giá trị `prefix` là **mutable buffer nội bộ**, còn `yield [...prefix]` trả một array mới cho từng tuple, tránh việc mọi result cùng trỏ một buffer bị ghi đè. `try/finally` bảo đảm buffer được pop khi generator bị hủy giữa chừng hoặc khi điều khiển rời bước lặp (theo semantics của generator).

### 16.3. Chi phí và giới hạn

- Generator chỉ tạo tuple khi consumer `next()`.
- Bộ nhớ làm việc cho **prefix/call stack** là \(O(k)\) (chưa tính dữ liệu nguồn, tuple đã phát được caller giữ và chi phí runtime).
- Nếu duyệt hết, thời gian vẫn tăng theo số tuple, thường \(\Omega(kP)\) khi mỗi tuple phải sao chép k phần tử.
- Với k rất lớn, đệ quy JavaScript có thể vượt giới hạn stack; iterator mixed-radix tránh call stack đệ quy.
- Muốn bảo đảm dữ liệu trục không đổi trong toàn bộ lượt duyệt, cần snapshot/copy thích hợp trước khi tạo generator; `readonly` ở TypeScript không phải snapshot.

### 16.4. Không ép generator vào tình huống cần full List ngay

Nếu nghiệp vụ cần **random access** tới tuple thứ i, hoặc phải sort/aggregate tất cả kết quả một lần, generator có thể không đem lại lợi ích bộ nhớ lớn nếu cuối cùng vẫn materialize. Chọn abstraction theo cách consumer dùng dữ liệu, không theo cú pháp nào có vẻ “functional” hơn.

## 17. Các luật đại số của Cartesian product và giới hạn khi đưa vào List

Các luật đại số giúp chúng ta refactor phép biến đổi một cách có cơ sở. Nhưng cần phân biệt:

- **Set equality:** hai tập có các giá trị phần tử giống nhau, không quan tâm thứ tự hoặc bội số.
- **List equality:** hai dãy có **cùng số phần tử, cùng vị trí và cùng giá trị** theo `equals`.
- **Observable behavior:** còn xét thứ tự gọi callback, exception, side effects, mutable state và thời điểm đánh giá.

Một luật đúng với Set **không nhất thiết** cho đúng hai List có cùng encounter order.

### 17.1. Luật tập rỗng (*annihilator*)

\[
A\times\varnothing=\varnothing,
\qquad
\varnothing\times B=\varnothing.
\]

Không có phần tử từ một phía thì không hình thành được cặp hoàn chỉnh. Trong Java:

```java
System.out.println(cartesian(
    List.of("A"), List.<Integer>of()
).isEmpty()); // true
```

Nếu helper chạy callback cho một số giá trị dù trục khác rỗng, nó đã có hành vi không tương đương với một phép tích **thuần ở mức phát kết quả**. Không nên sử dụng side effects ở những vị trí mà thứ tự/lượng gọi không thuộc hợp đồng.

### 17.2. Phần tử đơn vị của tích nhiều trục

Trường hợp **không trục nào** có đúng một tuple rỗng:

\[
\operatorname{product}()=\{()\}.
\]

Với một trục A:

\[
\operatorname{product}(\{()\},A)
\cong A
\]

với phép “nối A vào tuple rỗng”. Dấu \(\cong\) là **tương ứng cấu trúc**, không bảo rằng một tuple độ dài 1 bằng trực tiếp một giá trị A trong Java.

### 17.3. Phép tích kết hợp tới phép tái nhóm

\[
(A\times B)\times C
\cong A\times(B\times C).
\]

Một bên gồm cặp `((a,b),c)`, bên kia `(a,(b,c))`. Cả hai tương ứng với một bộ ba `(a,b,c)`. Nhưng trong Java:

```java
Pair<Pair<String, Integer>, Boolean> leftGrouped =
    new Pair<>(new Pair<>("A", 1), true);

Pair<String, Pair<Integer, Boolean>> rightGrouped =
    new Pair<>("A", new Pair<>(1, true));
```

Chúng có **kiểu khác nhau**. Muốn so sánh trực tiếp, cần chuyển cùng về một kiểu `Triple<String,Integer,Boolean>`. Không khẳng định `leftGrouped.equals(rightGrouped)` là true.

### 17.4. Hoán đổi trục là song ánh, không phải equality

\[
A\times B\cong B\times A
\]

qua phép \((a,b)\mapsto(b,a)\). Với List, **thứ tự liệt kê** cũng khác:

```text
A=[a1,a2], B=[b1,b2]

product(A,B):
(a1,b1), (a1,b2), (a2,b1), (a2,b2)

product(B,A):
(b1,a1), (b1,a2), (b2,a1), (b2,a2)
```

Nếu thực hiện `map(swap)` trên product(A,B), ta có **đúng các giá trị cặp đảo** nhưng thứ tự output không nhất thiết giống `product(B,A)`. Luật song ánh thuộc **ngữ nghĩa Set**, còn List ordering là một quan sát bổ sung.

### 17.5. Phân phối qua hợp của Set

\[
(A\cup B)\times C
=(A\times C)\cup(B\times C).
\]

Đúng vì một phần tử bên trái thuộc A hoặc B (hoặc cả hai) được ghép với từng phần tử C. Ở phía Set, cặp trùng được gộp; phía List có thể giữ lặp.

### 17.6. Phân phối qua nối List: phải giữ đúng phía

Với danh sách nối `++`:

```text
(A ++ B) × C
    =
(A × C) ++ (B × C)
```

**đúng về thứ tự** cho helper duyệt trục ngoài trước. Nhưng:

```text
A × (B ++ C)
```

và

```text
(A × B) ++ (A × C)
```

**không nhất thiết cùng thứ tự**. Ví dụ A=[a1,a2], B=[x], C=[y]:

```text
A × [x,y]:
(a1,x),(a1,y),(a2,x),(a2,y)

(A×[x]) ++ (A×[y]):
(a1,x),(a2,x),(a1,y),(a2,y)
```

Hai dãy có cùng **các cặp và bội số**, nhưng khác encounter order. Đây là lý do cần nói rõ loại equality khi đưa các luật của Set vào code dùng List/Stream.

### 17.7. Luật đúng cho kết quả không bảo đảm side effects giống nhau

Nếu một mapper có tác dụng phụ, hoán đổi trục có thể đổi **thứ tự thực thi**; đẩy predicate xuống trục có thể đổi **số lần được gọi**. Trong FP, luật algebraic được áp dụng mạnh nhất khi các hàm là **thuần** và nguồn dữ liệu có value semantics ổn định.

## 18. Kiểm thử đặc tính: cardinality, thứ tự, biên và luật

Một implementation Cartesian product nên được kiểm tra không chỉ bằng vài chuỗi in đẹp mà bằng các **đặc tính có thể phát biểu rõ**:

1. Với hai List kích thước m,n, số lượt được phát là m×n.
2. Mỗi kết quả chứa đúng một phần tử từ mỗi nguồn.
3. Với nguồn có encounter order và implementation tuần tự, thứ tự output theo vòng ngoài/vòng trong.
4. Một trục rỗng cho kết quả rỗng.
5. Duplicate của List được giữ theo **số lượt**.
6. Helper tổng quát không cần biết kiểu miền A/B.
7. Với nhiều trục, mỗi tuple có đúng k phần tử.
8. Trường hợp không trục tạo **một tuple rỗng** nếu dùng convention đại số.
9. Các giới hạn resource được phát hiện **trước khi materialize** theo contract.
10. Nếu yêu cầu snapshot, sửa input sau khi tạo iterator không được thay đổi **cấu trúc lựa chọn** của iterator.

### 18.1. Chương trình Java 17 kiểm tra luật hai List

Tạo file `CartesianLawsDemo.java`:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;

public final class CartesianLawsDemo {
    private CartesianLawsDemo() {}

    record Pair<A, B>(A left, B right) {}

    static <A, B> List<Pair<A, B>> product(
        List<A> left,
        List<B> right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");

        List<Pair<A, B>> result = new ArrayList<>();
        for (A a : left) {
            for (B b : right) {
                result.add(new Pair<>(a, b));
            }
        }
        return List.copyOf(result);
    }

    static <T> List<T> concat(List<T> a, List<T> b) {
        List<T> out = new ArrayList<>(a);
        out.addAll(b);
        return List.copyOf(out);
    }

    static void same(
        Object actual,
        Object expected,
        String name
    ) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(
                name + ": expected=" + expected +
                ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        List<String> left = List.of("a", "b");
        List<Integer> right = List.of(1, 2, 3);

        List<Pair<String, Integer>> all =
            product(left, right);
        same(all.size(), 6, "cardinality");
        same(
            all,
            List.of(
                new Pair<>("a", 1),
                new Pair<>("a", 2),
                new Pair<>("a", 3),
                new Pair<>("b", 1),
                new Pair<>("b", 2),
                new Pair<>("b", 3)
            ),
            "encounter order"
        );

        same(
            product(List.<String>of(), right),
            List.of(),
            "empty left"
        );
        same(
            product(left, List.<Integer>of()),
            List.of(),
            "empty right"
        );

        // Luật phân phối đúng theo List order:
        // (A ++ B) × C = (A×C) ++ (B×C).
        List<String> partA = List.of("a");
        List<String> partB = List.of("b");
        same(
            product(concat(partA, partB), right),
            concat(
                product(partA, right),
                product(partB, right)
            ),
            "left concatenation"
        );

        // Duplicate được giữ theo số lượt của List.
        List<Pair<String, Integer>> repeated =
            product(List.of("a", "a"), List.of(1, 2));
        same(repeated.size(), 4, "list multiplicity");
        same(
            new HashSet<>(repeated).size(),
            2,
            "distinct pairs"
        );

        // Cùng các giá trị nhưng order không giống:
        List<Pair<String, Integer>> first =
            product(left, List.of(1, 2));
        List<Pair<String, Integer>> second =
            concat(
                product(left, List.of(1)),
                product(left, List.of(2))
            );
        if (first.equals(second)) {
            throw new AssertionError(
                "Expected different encounter order"
            );
        }
        same(
            new HashSet<>(first),
            new HashSet<>(second),
            "same set of pairs"
        );

        System.out.println("ALL CARTESIAN CHECKS PASSED");
    }
}
```

Chạy bằng:

```bash
javac CartesianLawsDemo.java
java CartesianLawsDemo
```

Kết quả cuối:

```text
ALL CARTESIAN CHECKS PASSED
```

### 18.2. Kiểm thử riêng cho nhiều trục

Với một `productAll` nhận 3 trục có kích thước 2, 3 và 4, test các tính chất:

```text
count = 2*3*4 = 24
mọi tuple có length = 3
tuple đầu = [a1,b1,c1]
tuple cuối = [a2,b3,c4]
```

Các trục và giá trị minh họa cần được tạo cụ thể trong test. Sau đó thêm test:

- Trục 1 rỗng → 0 tuple.
- Trục 2 rỗng → 0 tuple.
- Danh sách trục rỗng → một tuple rỗng (nếu đây là hợp đồng).
- Giới hạn maxTuples nhỏ hơn cardinality → exception **trước khi tạo kết quả**.
- Trục chứa null → exception theo policy `List.copyOf`.

### 18.3. Property-based testing

Có thể sinh ngẫu nhiên hai List nhỏ, với seed cố định. Test:

\[
\operatorname{size}(\operatorname{cartesian}(A,B))
=\operatorname{size}(A)\operatorname{size}(B).
\]

Cho mỗi index \(i\) và \(j\) trong phạm vi, kiểm tra:

\[
\operatorname{result}[i\cdot n+j]
=\bigl(A[i],B[j]\bigr)
\]

với \(n=|B|>0\) và kết quả duyệt outer-first. Công thức này **phát biểu thứ tự một cách chính xác** và phát hiện sai sót khi tăng chỉ số. Nếu n=0, không có index j hợp lệ để kiểm tra công thức.

### 18.4. Kiểm thử giới hạn không cần tạo hàng triệu tuple

Nếu muốn test guard tràn cardinality, có thể dùng các collection có `size` được giả lập trong test harness, nhưng phải đảm bảo API của collection nhất quán; hoặc dùng helper đếm `BigInteger` trên trục nhỏ nhưng nhiều chiều để tổng số vượt ngưỡng. Bài này không yêu cầu chạy thử một phép tích khổng lồ chỉ để chứng minh sẽ làm cạn heap.

## 19. Lọc, lấy vài kết quả và tìm kiếm trong không gian tích

Rất nhiều use case **không cần toàn bộ \(A\times B\)**. Mục tiêu có thể là:

- Tìm **một** cặp hợp lệ.
- Lấy **tối đa N** cặp đầu tiên theo thứ tự.
- Đếm số cặp thỏa một predicate.
- Tìm cặp có **score tốt nhất**.
- Kiểm tra **có tồn tại** cặp thỏa điều kiện không.

Chọn đúng terminal operation giúp tránh tạo output lớn.

### 19.1. Chỉ lấy 5 cặp đầu

```java
List<String> colors =
    List.of("red", "blue", "green");
List<Integer> sizes =
    List.of(1, 2, 3, 4);

List<Pair<String, Integer>> five =
    colors.stream()
        .flatMap(color -> sizes.stream()
            .map(size -> new Pair<>(color, size)))
        .limit(5)
        .toList();

System.out.println(five);
// [Pair[left=red, right=1], ...,
//  Pair[left=blue, right=1]]
```

Vì nguồn List có thứ tự và flatMap theo outer-first, năm cặp đầu là red-1, red-2, red-3, red-4, blue-1. `limit(5)` có thể ngừng pipeline sớm; không cần materialize đủ 12 cặp trong ví dụ này.

### 19.2. Có tồn tại cặp hợp lệ không?

```java
boolean exists = colors.stream()
    .anyMatch(color -> sizes.stream()
        .anyMatch(size ->
            color.equals("blue") && size == 3
        ));

System.out.println(exists); // true
```

Ở đây chúng ta tránh tạo `Pair` object; chỉ kiểm tra một mệnh đề và dừng khi tìm được. `anyMatch` là terminal có khả năng short-circuit, không bảo đảm mọi callback được gọi. Nếu nhu cầu chỉ là tồn tại, nó diễn đạt ý định rõ hơn việc tạo mọi cặp rồi gọi `contains`.

### 19.3. Đếm mà không liệt kê

Nếu **không có ràng buộc**, số cặp chỉ là:

```java
long total = (long) colors.size() * sizes.size();
```

Nếu có predicate phụ thuộc hai trục, có thể cần duyệt các ứng viên:

```java
long countValid = colors.stream()
    .flatMap(color -> sizes.stream()
        .filter(size ->
            color.equals("blue") || size % 2 == 0
        ))
    .count();
```

Đếm bằng Stream không nhất thiết cấp phát `Pair` cho mọi tổ hợp. Nhưng vẫn có thể phải đánh giá **nhiều cặp ứng viên**, thường \(O(mn)\) trong trường hợp tổng quát. Nếu điều kiện có cấu trúc đặc biệt, có thể dùng số học, index hoặc join để đếm nhanh hơn.

### 19.4. Lấy “cặp tốt nhất” có thể cần duyệt đủ

Để tìm điểm số lớn nhất theo một hàm không có tính chất nào khác, thường phải xem mọi cặp ứng viên. Khi có tính chất đơn điệu, sorting, branch-and-bound hoặc index, có thể loại sớm những vùng không thể tốt hơn. Đừng tự áp `limit` trước khi tính score nếu bài toán yêu cầu **tối ưu toàn cục** — nó có thể làm mất cặp tốt nhất.

### 19.5. Một loại terminal có thể phá kỳ vọng lazy

Nếu dùng `sorted` trước `limit`, muốn biết năm kết quả nhỏ nhất có thể phải xét/giữ rất nhiều phần tử; một số stateful intermediate operations cần quan sát tập lớn trước khi phát. Vì vậy “Stream có `limit`” không đồng nghĩa tổng chi phí luôn \(O(limit)\). Hãy xem **toàn bộ pipeline**.

## 20. Tích Descartes trong tư duy Functor, Applicative và Monad

Tích Descartes là một ví dụ trực quan về **mở rộng nhiều lựa chọn**. Trong phong cách hàm, ta thường biểu diễn “một giá trị có thể có nhiều khả năng” bằng một cấu trúc như List.

### 20.1. `map` biến đổi mỗi lựa chọn

```java
List<Integer> values = List.of(1, 2, 3);
List<Integer> doubled = values.stream()
    .map(x -> x * 2)
    .toList();
```

`map` giữ một kết quả trên mỗi phần tử nguồn trong ví dụ này. Về ý tưởng Functor, nó đưa một hàm \(A\to B\) qua một ngữ cảnh `List<A>` để tạo `List<B>` và kỳ vọng tuân các luật identity/composition thích hợp.

### 20.2. `flatMap` mở rộng một lựa chọn thành nhiều lựa chọn

```java
List<Integer> numbers = List.of(1, 2, 3);
List<Integer> expanded = numbers.stream()
    .flatMap(x -> java.util.stream.Stream.of(
        x, -x
    ))
    .toList();

System.out.println(expanded); // [1, -1, 2, -2, 3, -3]
```

Với Cartesian product, mỗi `a` được mở rộng thành **mọi** `(a,b)` của trục B. Đó là lý do cấu trúc:

```java
aValues.stream()
    .flatMap(a -> bValues.stream()
        .map(b -> combine(a, b)))
```

lại xuất hiện tự nhiên. `aValues`/`bValues`/`combine` là các biến/hàm của caller.

### 20.3. List product như kiểu kết hợp lựa chọn độc lập

Nếu lựa chọn A và B **độc lập về dữ liệu**, một phép tích có thể hiểu là dùng hàm hai tham số cho mọi cặp:

\[
\operatorname{lift2}(f,A,B)
=\{f(a,b)\mid a\in A,\ b\in B\}.
\]

Đây là trực giác gần với **Applicative**: kết hợp các giá trị từ những ngữ cảnh mà không cần giá trị B **phụ thuộc vào** lựa chọn A để xác định tập lựa chọn B. `flatMap` còn cho phép trường hợp **phụ thuộc**:

```java
colors.stream()
    .flatMap(color -> sizesFor(color).stream()
        .map(size -> new Pair<>(color, size)))
```

`sizesFor(color)` là helper nghiệp vụ được caller cung cấp. Ở đây tập B thay đổi theo A, nên không còn là tích của hai tập cố định \(A\times B\); đó là một phép mở rộng **phụ thuộc**.

### 20.4. Applicative không đồng nghĩa tự chạy song song

Hai nguồn độc lập về dữ liệu **có thể** tạo cơ hội xử lý song song, nhưng bản thân chữ ký hay việc dùng `flatMap` không bảo đảm runtime sẽ song song. Cần một execution model rõ (scheduler, thread safety, order, cancellation, resources). Đồng thời các callback có side effects có thể làm thay đổi semantics nếu đổi thứ tự thực thi.

### 20.5. Luật Monad của List và thứ tự

Trong những ngôn ngữ có List Monad, `flatMap` thường được xem như phép **bind**: lấy từng phần tử rồi nối danh sách kết quả. Các luật identity và associativity có ý nghĩa khi cách ghép danh sách được giữ nhất quán. Tuy nhiên `Stream` Java là một pipeline **one-shot**, có thể lazy và có resource lifecycle, nên không nên mặc nhiên thay mọi luật của **List values** thành một bảo đảm rằng các **Stream instances** có thể được dùng lặp hay so sánh như immutable Lists.

### 20.6. Khi nào abstraction nâng cao có ích?

Với hai hoặc ba trục nhỏ, nested loops hoặc `flatMap` là đủ. Khi muốn xây một thư viện có nhiều chiến lược lựa chọn (List, Optional, Result, Future), tư duy Applicative/Monad có thể giúp nhận ra các mẫu hợp thành. Nhưng Java 17 không có cú pháp tham số kiểu bậc cao `F<_>` trực tiếp như lý thuyết; việc dựng encoding tổng quát có thể khiến API dài và khó đọc hơn. Hãy ưu tiên **hợp đồng dễ kiểm chứng**, không thêm abstraction chỉ vì tên quen.

## 21. Ordering, parallelism, nguồn vô hạn và side effects

### 21.1. Encounter order của List trong Stream tuần tự

Với hai List ordered và pipeline `flatMap` tuần tự như ví dụ, kết quả của `toList()` tuân encounter order của pipeline. Trục ngoài thay đổi chậm hơn, trục trong thay đổi nhanh hơn. Nhưng nếu đổi nguồn thành cấu trúc không có thứ tự hoặc dùng các phép `unordered()`, không được dựa vào thứ tự cặp như trước.

### 21.2. Parallel Stream không cho phép ghi chung tùy ý

```java
// PHẢN MẪU:
//
// List<Pair<String, Integer>> shared = new ArrayList<>();
// colors.parallelStream().forEach(color ->
//     sizes.forEach(size ->
//         shared.add(new Pair<>(color, size))
//     )
// );
```

`ArrayList` không an toàn khi nhiều worker `add` đồng thời. Có thể xảy ra data race, mất cập nhật hoặc lỗi cấu trúc. Nếu cần parallel, hãy dùng **terminal collector/toList phù hợp và hàm mapper không sửa shared state**, rồi kiểm tra các ràng buộc về chi phí memory, order và hiệu ứng.

### 21.3. `forEach` và `toList` có hợp đồng order khác nhau

Trong parallel Stream có encounter order:

- `toList()` bảo toàn encounter order nếu nguồn/pipeline cung cấp encounter order, dù việc tính có thể ở các worker khác nhau.
- `forEach()` không cam kết thứ tự hành động theo encounter order.
- `forEachOrdered()` biểu diễn nhu cầu thứ tự nhưng có thể hạn chế khả năng khai thác parallelism.
- `findAny()` có thể chọn một kết quả bất kỳ phù hợp; `findFirst()` ưu tiên encounter order khi có.

Không nên dùng số thứ tự log/counter từ `forEach` song song như một định danh ổn định của tổ hợp.

### 21.4. Nguồn vô hạn và vấn đề công bằng

Xét hai nguồn vô hạn trong mô hình lazy:

```text
A = [0,1,2,3,...]
B = [0,1,2,3,...]

Nested product:
for a in A:
    for b in B:
        emit (a,b)
```

Với `a=0`, vòng trong duyệt B **không bao giờ kết thúc**; do đó các cặp có `a=1` không bao giờ xuất hiện. Để duyệt công bằng **mọi cặp** của hai nguồn vô hạn đếm được, có thể cần **diagonal enumeration** theo `i+j=0,1,2,...` hoặc một chiến lược scheduling khác.

Trong bài này các API `List` dùng **nguồn hữu hạn**, nên vấn đề ấy không phát sinh trực tiếp; nó cho thấy nested `flatMap` không tự bảo đảm mọi kết quả “eventually được duyệt” trong trường hợp vô hạn.

### 21.5. Side effects làm luật hoán đổi trục không còn an toàn

```java
List<String> a = List.of("x", "y");
List<Integer> b = List.of(1, 2);

a.stream().flatMap(x -> b.stream().map(n -> {
    System.out.println(x + ":" + n);
    return new Pair<>(x, n);
})).toList();
```

Nếu đổi hai trục và sửa callback tương ứng, **tập cặp ánh xạ** có thể giống nhau, nhưng **thứ tự log** thay đổi. Nếu callback gửi email hoặc ghi DB, thao tác không còn là phép thay thế ngữ nghĩa an toàn. Đưa hiệu ứng có giao dịch/cancel/retry ra khỏi luồng dựng dữ liệu là cách thiết kế dễ suy luận hơn.

### 21.6. Một số Stream pipeline có thể không duyệt mapper

`Stream.map` là intermediate operation. Với nguồn sized như List và terminal `count()`, runtime có thể tính size mà không cần gọi mapper nếu các bước trước không làm đổi số phần tử. `flatMap` có thể làm thay đổi số phần tử nên tình huống cụ thể khác, nhưng nguyên tắc chung vẫn là: **đừng dựa vào số lần gọi callback làm business metric** nếu API không hứa điều đó.

### 21.7. Resource lifecycle

Nếu một trục là `Stream` đọc file/socket/database thay vì một `List` in-memory, cần xác định:

- Ai sở hữu resource và đóng khi nào?
- Mỗi vòng lặp ngoài có thể mở một inner stream mới an toàn không?
- Dữ liệu có thể đọc lại nhiều lần không?
- Một exception hoặc `limit` short-circuit có đóng resource không?
- Backpressure và cancellation được xử lý ra sao?

Trong Java, `Stream` hỗ trợ `onClose` và `try-with-resources` cho những stream có tài nguyên, nhưng không phải mọi nguồn đều tự đóng chỉ vì terminal chạy xong. Thiết kế dùng resource phải quản lý **vòng đời rõ** thay vì biến một Stream nguồn thành inner stream dùng nhiều lần.

## 22. Khi nào không nên tạo full Cartesian product?

### 22.1. Equi-join theo khóa: tránh kiểm tra tất cả m×n cặp

Giả sử có danh sách user và permission, mỗi user chỉ cần các permission của đúng team. Việc tạo mọi cặp user × permission rồi lọc `user.team == permission.team` làm việc thừa lớn. Có thể nhóm permission theo team trước.

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record User(String id, String team) {}
record Permission(String team, String action) {}

List<User> users = List.of(
    new User("u1", "A"),
    new User("u2", "B")
);
List<Permission> permissions = List.of(
    new Permission("A", "read"),
    new Permission("A", "write"),
    new Permission("B", "read")
);

Map<String, List<Permission>> byTeam =
    permissions.stream().collect(
        Collectors.groupingBy(Permission::team)
    );

List<Pair<User, Permission>> joined = users.stream()
    .flatMap(user ->
        byTeam.getOrDefault(
            user.team(), List.of()
        ).stream().map(permission ->
            new Pair<>(user, permission)
        )
    )
    .toList();

System.out.println(joined.size()); // 3, không phải 6.
```

Về chi phí kỳ vọng khi hash/grouping phù hợp:

- Xây map group: \(O(n)\) với n permissions, giả định hash lookup bình quân hằng số.
- Duyệt m users và phát r kết quả matching: \(O(m+r)\).
- Tổng thường \(O(m+n+r)\), thay vì duyệt kiểm tra \(O(mn)\) cặp.

Đây là **hash join đơn giản**, không phải full Cartesian product. Kết quả vẫn có thể có multiplicity từ nhiều permission cùng key và nhiều user cùng team.

### 22.2. Chỉ cần đếm

Nếu chỉ muốn biết tổng ứng viên, dùng tích số lượng \(\prod |A_i|\) bằng `BigInteger`, không sinh bản ghi. Với ràng buộc liên trục, có thể dùng thống kê theo key hoặc công thức tổ hợp riêng thay vì đếm từng cặp.

### 22.3. Chỉ cần một cấu hình hợp lệ

Thử từng prefix và dừng khi gặp kết quả hợp lệ; dùng `findFirst`/`anyMatch` hoặc backtracking. Không tạo toàn bộ danh sách rồi tìm dòng đầu tiên.

### 22.4. Chỉ cần kiểm thử đủ tương tác

Với hàng chục tham số, full Cartesian product có thể tăng lũy thừa. **Pairwise testing** cố gắng bao phủ các cặp giá trị của các tham số trong một bộ test nhỏ hơn, nhưng **không** tương đương kiểm thử mọi tổ hợp. Nếu bug phụ thuộc tương tác ba hoặc nhiều chiều, pairwise có thể bỏ sót. Chọn mức coverage theo rủi ro.

### 22.5. Chỉ cần top-k kết quả

Nếu cần các cấu hình có score tốt nhất, có thể tận dụng cấu trúc điểm, branch-and-bound, priority queue hoặc index để không sinh tất cả. Nhưng một phép `limit(k)` trên thứ tự liệt kê tùy ý **không** tương đương lấy top-k theo score.

### 22.6. Chỉ cần tổng hợp

Nếu giá mỗi tổ hợp có dạng \(f(a,b)=p(a)+q(b)\), tổng giá trên mọi cặp có công thức:

\[
\sum_{a\in A}\sum_{b\in B}
(p(a)+q(b))
=|B|\sum_{a\in A}p(a)
+|A|\sum_{b\in B}q(b).
\]

Không cần materialize \(mn\) cặp để tính tổng. Công thức đúng khi arithmetic có semantics phù hợp, dữ liệu hữu hạn và p/q chỉ phụ thuộc trục riêng; nếu dùng `long` có overflow hay chính sách rounding từng cặp, phải kiểm tra equivalence cẩn thận.

### 22.7. Lựa chọn tổng quát

| Mục tiêu | Cách tiếp cận thường phù hợp |
| --- | --- |
| Cần mọi tuple, số lượng nhỏ | Nested loop hoặc `flatMap(...).toList()` |
| Cần mọi tuple, nhưng xử lý từng cái | Iterator/generator, consumer callback |
| Chỉ cần một số tuple đầu | Lazy stream + `limit`, không có stateful stage cản trở |
| Cần một tuple thỏa điều kiện | `anyMatch`/`findFirst`/backtracking |
| Có điều kiện độc lập từng trục | Filter từng trục trước |
| Có điều kiện liên trục trên prefix | Early pruning |
| Ghép theo khóa | Hash/index join |
| Chỉ cần cardinality | Product của size/BigInteger |
| Chỉ cần aggregate có thể phân rã | Công thức đại số theo từng trục |
| Không gian cấu hình rất lớn | Sampling/covering arrays/constraint solving |

Chọn cách tối ưu **sau khi xác định chính xác output được yêu cầu**. Một thuật toán ít tổ hợp nhưng bỏ mất trường hợp hợp lệ không phải là tối ưu hóa đúng.

## 23. Những ngộ nhận và lỗi thường gặp

| Ngộ nhận / phản mẫu | Vì sao có thể sai? | Cách suy luận đúng |
| --- | --- | --- |
| “Tích Descartes là nối hai List.” | Nối chỉ cho \(m+n\) phần tử, tích có \(mn\) cặp. | Cần hai vòng chọn hoặc `flatMap`. |
| “Tích Descartes giống `zip`.” | Zip ghép theo vị trí. | Product ghép mọi cặp. |
| “\((a,b)=(b,a)\) vì cùng hai giá trị.” | Cặp có thứ tự. | Vị trí là một phần ý nghĩa. |
| “A×B là một List được sắp cố định theo toán học.” | Set không có order. | Encounter order do container/implementation. |
| “Hai trục cùng kích thước cho cùng sản phẩm.” | Nội dung trục có thể khác. | Size chỉ cho cardinality, không cho giá trị. |
| “Dữ liệu trùng trong List tự được loại.” | List giữ multiple occurrences. | Dùng Set/dedup chỉ khi domain muốn. |
| “Kết quả List có m×n **giá trị phân biệt**.” | Duplicate input tạo cặp bằng nhau. | Đếm lượt khác đếm distinct. |
| “Một trục rỗng vẫn giữ giá trị từ trục kia.” | Không thể có cặp hoàn chỉnh. | \(A\times\varnothing=\varnothing\). |
| “Không trục nào tương đương có một trục rỗng.” | Unit `[[]]` khác `[]`. | Phân biệt zero axes với empty axis. |
| “`map` tự làm phẳng List of Lists.” | `map` giữ một kết quả lồng cho mỗi outer. | `flatMap` khi cần dãy phẳng. |
| “Có thể dùng lại `Stream<B>` trong inner lambda.” | Stream Java one-shot. | Tạo `bList.stream()` mới mỗi lần. |
| “Chỉ đổi `flatMap` thành `map` là kết quả vẫn cùng kiểu.” | Kiểu nesting đổi. | Theo dõi `Stream<Stream<R>>` vs `Stream<R>`. |
| “Bất kỳ `flatMap` đều thuần.” | Callback có thể ghi/đọc state. | Purity là hợp đồng của callback. |
| “`Stream.toList` và `List.copyOf` giống nhau với null.” | `toList` có thể chứa null; `copyOf` từ chối null. | Thiết kế null policy. |
| “Record tự deep-copy field generic.” | Record giữ reference. | Immutable nested value hoặc defensive copy. |
| “`final List` không thể bị sửa qua alias.” | `final` chỉ cố định biến tham chiếu. | Xem mutability/ownership. |
| “Khi số trục tăng thì số tuple tăng tuyến tính.” | Với q lựa chọn/trục là \(q^k\). | Tính cardinality trước. |
| “Dùng `int` cho tổng tổ hợp luôn đủ.” | \(2^{31}\) vượt int; nhiều trục có thể vượt long. | `long` đúng chỗ, `BigInteger` cho nhiều trục. |
| “Không overflow nghĩa là đủ heap.” | Dữ liệu dưới Integer.MAX_VALUE vẫn có thể quá lớn. | Resource budget tường minh. |
| “Iterator lười làm toàn bộ output tốn O(k) memory.” | Nếu caller lưu mọi tuple, vẫn O(kP). | Tách working space và retained output. |
| “`limit(5)` luôn chỉ tốn O(5).” | Upstream `sorted` hoặc filter hiếm có thể cần xét nhiều item. | Phân tích toàn pipeline. |
| “`count()` cho phép dùng mapper để audit mọi cặp.” | Stream có short-circuit/optimizations. | Audit ở effect boundary có contract. |
| “Lọc sau product và lọc trước product luôn hoàn toàn tương đương.” | Side effects, exception timing và predicate liên trục. | Chỉ đẩy xuống predicate độc lập, thuần. |
| “Ràng buộc phụ thuộc A/B có thể lọc riêng A.” | Một A có thể hợp với vài B nhưng không hợp B khác. | Lọc khi đủ dependency. |
| “Chỉ cần `distinct()` sau full product để làm đúng uniqueness.” | Có thể loại các bản ghi hợp lệ khác ID. | Chọn domain identity trước. |
| “Self-product cho các cặp người khác nhau.” | Đường chéo \((a,a)\) luôn xuất hiện. | Filter index hoặc điều kiện ID. |
| “Self-product là combination không thứ tự.” | Có cả hai hướng \((a,b),(b,a)\). | Dùng `i<j` nếu chọn vị trí không thứ tự. |
| “Permutation cho phép chọn lại phần tử mỗi vị trí.” | Permutation không lặp item nếu theo nghĩa chuẩn. | Product có lặp; permutation có ràng buộc. |
| “Cứ dùng `CROSS JOIN` trong SQL là database tạo full bảng trung gian.” | Optimizer có thể đổi plan. | Xem execution plan và output cardinality. |
| “SQL CROSS JOIN tự trả đúng thứ tự vòng lặp Java.” | SQL không cam kết row order nếu không ORDER BY. | Viết ORDER BY khi cần. |
| “Quên điều kiện join chỉ tốn thêm vài hàng.” | Số hàng có thể nhân m×n. | Kiểm tra join keys/cardinality. |
| “Hash join luôn nhanh bất kể dữ liệu.” | Hashing, memory, skew và nguồn nhỏ có thể thay đổi chi phí. | Đo workload/plan thực tế. |
| “Thêm `parallel()` làm product nhỏ nhanh hơn.” | Task overhead và contention có thể lớn. | Benchmark và kiểm soát state. |
| “Shared `ArrayList.add` an toàn khi lambda capture final.” | Final reference không đồng bộ writes. | Dùng collector/ownership phù hợp. |
| “Hai nguồn vô hạn lồng nhau được duyệt công bằng.” | Inner vô hạn làm outer đứng mãi tại phần tử đầu. | Diagonal/fair enumeration nếu cần. |
| “Tạo tuple có null giống nhau ở Java và SQL.” | Java equality, SQL NULL và 3-valued logic khác. | Xác định null semantics. |
| “Chỉ cần một test đếm đủ size là product đúng.” | Có thể lặp thiếu cặp hoặc sai order mà size vẫn đúng. | Test mapping index, values, duplicates, empty. |
| “Các luật Set product giữ nguyên toàn bộ List order.” | Phân phối/commutativity có thể đổi thứ tự. | Phân biệt set equality và sequence equality. |
| “Biến thể hợp lệ ở lúc dựng là còn tồn kho lúc mua.” | Có race với dữ liệu vận hành. | Kiểm tra lại tại commit/transaction. |
| “Mỗi cấu hình độc lập nghĩa Applicative tự chạy song song.” | Khả năng kết hợp dữ liệu không quyết định scheduler. | Parallelism là quyết định thực thi. |

## 24. Bài tập thực hành có lời giải

Các bài tập tăng dần từ đọc định nghĩa, đếm số tổ hợp tới viết pipeline, thiết kế ràng buộc và suy luận về tài nguyên. Những snippet ngắn dùng `Pair`, `cartesian`, `productAll` hoặc các record đã giới thiệu ở phần trước; hãy đặt chúng trong scope có khai báo/import phù hợp khi tự chạy. Các phép đếm lớn **không yêu cầu materialize toàn bộ**.

### Bài 1 — liệt kê tích hai tập nhỏ

Cho \(A=\{x,y\}\), \(B=\{1,2,3\}\). Hãy viết \(A\times B\) và số phần tử.

**Đáp án:**

\[
A\times B=\{(x,1),(x,2),(x,3),
(y,1),(y,2),(y,3)\}.
\]

Có \(2\times3=6\) cặp. Đây là cặp có thứ tự; không được đổi \((x,1)\) thành \((1,x)\) mà vẫn gọi là cùng cặp typed.

### Bài 2 — một trục rỗng

Cho `A=List.of("red","blue")`, `B=List.<String>of()`. `cartesian(A,B)` có bao nhiêu phần tử?

**Đáp án:** 0. Không có giá trị từ B để tạo cặp hoàn chỉnh. Tương tự `cartesian(B,A)` cũng rỗng.

### Bài 3 — duplicate occurrences

```java
List<String> a = List.of("x", "x");
List<Integer> b = List.of(1, 2);
```

**Hỏi:** List product có bao nhiêu phần tử và bao nhiêu cặp **phân biệt theo equality**?

**Đáp án:** Có 4 lượt kết quả: x-1, x-2, x-1, x-2. Có 2 cặp phân biệt. Nếu dùng Set product từ giá trị độc nhất `x`, kết quả có 2 cặp.

### Bài 4 — encounter order

```java
List<String> a = List.of("A", "B");
List<Integer> b = List.of(10, 20);
```

**Hỏi:** với vòng A ngoài, B trong, thứ tự kết quả?

**Đáp án:** (A,10), (A,20), (B,10), (B,20). Trục ngoài thay đổi chậm nhất.

### Bài 5 — product khác zip

```text
A = [a,b,c]
B = [1,2]
```

**Hỏi:** số output của product và của zip-truncate?

**Đáp án:** Product \(3\times2=6\). Zip-truncate có \(\min(3,2)=2\) cặp (a,1), (b,2). Không được dùng zip để kiểm tra mọi cặp.

### Bài 6 — đọc kiểu của `map` và `flatMap`

```java
var a = List.of("red", "blue");
var b = List.of("S", "M");
var nested = a.stream()
    .map(x -> b.stream()
        .map(y -> new Pair<>(x, y))
        .toList())
    .toList();
```

**Hỏi:** kiểu cấu trúc của `nested`?

**Đáp án:** `List<List<Pair<String,String>>>`. Có một List con cho mỗi màu. Thay outer `map` bằng `flatMap` và trả một inner Stream (không `toList` ở inner) để có `List<Pair<String,String>>` phẳng.

### Bài 7 — lỗi dùng lại một Stream

```java
Stream<String> inner = sizes.stream();
colors.stream()
    .flatMap(color -> inner.map(size ->
        new Pair<>(color, size)))
    .toList();
```

**Hỏi:** có vấn đề gì?

**Đáp án:** `inner` là một Stream **one-shot**, bị dùng/tiêu thụ cho một màu và không được tiếp tục dùng lại như Stream mới cho màu khác. Tạo `sizes.stream()` bên trong lambda cho từng color. Các biến/colors/sizes thuộc scope caller.

### Bài 8 — generic result type

Cho `List<Color> colors`, `List<Size> sizes` và:

```java
BiFunction<Color, Size, Variant> make;
```

**Hỏi:** với helper `cartesianMap`, kiểu output là gì?

**Đáp án:** `List<Variant>` theo tham số kiểu `R=Variant`. Compiler liên kết `A=Color`, `B=Size` và return type của `make`. `Variant` là model miền cần được caller khai báo, không phải type chuẩn của JDK.

### Bài 9 — không trục nào

**Hỏi:** `productAll(List.of(), 100)` theo quy ước của bài trả gì, khác gì `productAll(List.of(List.of()),100)`?

**Đáp án:** Trường hợp **không trục** trả `[[]]`: một tuple rỗng. Trường hợp **một trục rỗng** trả `[]`: không có tuple. Hai biểu diễn khác nhau về số phần tử outer List.

### Bài 10 — ba trục

Có 2 màu, 3 cỡ và 4 cách đóng gói. Hỏi cardinality.

**Đáp án:** \(2\times3\times4=24\) tuple. Nếu mỗi tuple được lưu dưới dạng danh sách dài 3 thì riêng 24 tuple có 72 vị trí tham chiếu phần tử, chưa tính overhead collection.

### Bài 11 — nhiều chiều và độ lớn

Có 15 feature flags độc lập, mỗi flag có 3 giá trị. Tạo toàn bộ cần bao nhiêu cấu hình?

**Đáp án:** \(3^{15}=14\,348\,907\) cấu hình. Nếu chỉ cần một số test đại diện, cân nhắc covering array/pairwise theo mục tiêu coverage, không tạo tất cả theo thói quen.

### Bài 12 — vượt 32-bit signed int

31 lựa chọn nhị phân độc lập (mỗi trục có 2 giá trị). Hỏi số tuple.

**Đáp án:** \(2^{31}=2\,147\,483\,648\), lớn hơn `Integer.MAX_VALUE=2_147_483_647` đúng một đơn vị. Cần đếm bằng `long`/`BigInteger` và không vật chất hóa bằng List trong heap thông thường.

### Bài 13 — chọn cách đếm không sinh tuple

**Đề:** chỉ cần cardinality của 100 trục, mỗi trục 3 giá trị. Có nên tạo các tuple?

**Đáp án:** Không. Dùng `BigInteger.valueOf(3).pow(100)` hoặc nhân `size` từng trục. Số rất lớn, không có lợi gì khi cố enumerate.

### Bài 14 — giới hạn kết quả

```java
cartesianMap(
    List.of("a", "b", "c"),
    List.of(1, 2, 3, 4),
    (a, b) -> a + b,
    10
);
```

**Hỏi:** helper ở mục 6 làm gì?

**Đáp án:** Tính trước số cặp \(3\times4=12>10\), ném `IllegalArgumentException` **trước khi gọi `combine` hoặc tạo kết quả**. Điều này ngăn tạo output quá giới hạn, nhưng không phải một quota CPU/heap hoàn hảo.

### Bài 15 — lọc trục trước

Nguồn A có 100 phần tử, chỉ 10 qua `p`; nguồn B có 50 phần tử, chỉ 5 qua `q`. Hai predicate **thuần và độc lập**, cần cặp thỏa cả hai. Bao nhiêu cặp phải materialize nếu lọc trước?

**Đáp án:** \(10\times5=50\), thay vì materialize \(100\times50=5\,000\) cặp rồi lọc. Chi phí chạy `p`/`q` vẫn cần tính, nhưng số Pair được tạo giảm đáng kể.

### Bài 16 — ràng buộc phụ thuộc cả hai trục

Chỉ cho phép cỡ S với màu RED, còn cỡ M với mọi màu. Có thể lọc toàn bộ trục Size chỉ còn M không?

**Đáp án:** Không, vì như thế bỏ mất cặp hợp lệ `(RED,S)`. Điều kiện hợp lệ phụ thuộc **cả Color và Size**; cần lọc theo cặp ở `flatMap` hoặc một lookup/index chứa những cặp được hỗ trợ.

### Bài 17 — kiểm tra kết quả case study

Trong `ProductVariantCartesianDemo`: RED/BLUE/GREEN × S/M × BAG/BOX, GREEN-S bị cấm, S-BOX bị cấm. Có bao nhiêu biến thể hợp lệ?

**Đáp án:** 8 biến thể: RED và BLUE mỗi màu 3 biến thể (S-BAG, M-BAG, M-BOX), GREEN có 2 (M-BAG, M-BOX). Tổng 3+3+2=8. Số ứng viên trước lọc là 12.

### Bài 18 — giá của một tổ hợp

Giá cơ sở 1.000 cents, BLUE +100, M +50, BOX +25. Giá `BLUE-M-BOX` là bao nhiêu?

**Đáp án:** \(1000+100+50+25=1175\) cents. Nếu đầu vào là `long` có thể lớn, dùng `Math.addExact`/model tiền tệ thích hợp để tránh overflow im lặng.

### Bài 19 — kết quả self-product

Một List chứa 4 phần tử phân biệt. Hãy cho số lượng:

1. Mọi cặp có thứ tự, cho phép \((a,a)\).
2. Cặp có thứ tự, không chọn cùng vị trí.
3. Cặp không thứ tự, không chọn cùng vị trí.
4. Cặp không thứ tự, cho phép cặp lặp.

**Đáp án:** Lần lượt \(4^2=16\); \(4\cdot3=12\); \(\binom42=6\); \(\binom52=10\). Đây là các công thức trên **vị trí/phần tử phân biệt**.

### Bài 20 — tránh cả hai hướng của một cặp

```java
List<String> people = List.of("An", "Bình", "Chi");
```

**Đề:** chỉ phát (An,Bình), (An,Chi), (Bình,Chi) theo vị trí, không phát cặp ngược.

**Đáp án:** Dùng hai vòng chỉ số:

```java
for (int i = 0; i < people.size(); i++) {
    for (int j = i + 1; j < people.size(); j++) {
        System.out.println(
            people.get(i) + "," + people.get(j)
        );
    }
}
```

Điều kiện `i<j` khiến mỗi cặp vị trí xuất hiện đúng một lần.

### Bài 21 — product hay permutation?

Có ba chữ A, B, C. Chọn một dãy 3 ký tự, **mỗi ký tự chỉ được dùng một lần**. Dùng \(3^3=27\) có đúng không?

**Đáp án:** Không. Đó là số tuple có thể lặp ký tự. Nếu mỗi ký tự phải dùng đúng một lần thì có \(3!=6\) permutation. Dùng product ba chiều phải thêm ràng buộc distinct theo vị trí, nhưng một thuật toán permutation chuyên biệt sẽ tránh tạo ứng viên vô ích.

### Bài 22 — SQL JOIN và thứ tự output

Một truy vấn `SELECT ... FROM A CROSS JOIN B` không có `ORDER BY`. Có cam kết hàng A đầu tiên kết hợp hết B trước khi sang A thứ hai không?

**Đáp án:** Không. SQL không bảo đảm row order nếu không `ORDER BY`, dù logical result là cross join. Java nested loops trên hai List có order mới có quy ước liệt kê tương ứng.

### Bài 23 — accidental cross join

Bảng `users` có 10.000 hàng, `permissions` có 500 hàng. Nếu quên điều kiện join, số hàng cross join là bao nhiêu?

**Đáp án:** \(10\,000\times500=5\,000\,000\) hàng, trước các điều kiện lọc khác. Một index/hash join theo khóa đúng có thể tránh duyệt mọi cặp khi chỉ một phần nhỏ match.

### Bài 24 — hash join theo khóa

Hai users có team A/B, có 2 permission team A và 1 team B. Full product là bao nhiêu, equi-join bao nhiêu?

**Đáp án:** Full product \(2\times3=6\). Join theo team có 3 kết quả: user A ghép 2 permission A; user B ghép 1 permission B. Có thể group permission theo team để chỉ duyệt cặp có khóa phù hợp.

### Bài 25 — iterator lười với trục rỗng

**Hỏi:** `cartesianLazy` ở mục 10 phát gì với (a) không có trục, (b) một trục rỗng, (c) hai trục size 2 và 3?

**Đáp án:** (a) Một tuple rỗng; (b) không phát tuple; (c) 6 tuple. Trong mỗi trường hợp, `hasNext()` và `next()` tuân Iterator contract; gọi `next()` sau cuối ném `NoSuchElementException`.

### Bài 26 — `limit` và `sorted`

Một Stream tạo nhiều cặp, sau đó `sorted(comparator).limit(5)`. Có thể chắc chắn chỉ cần tính đúng 5 cặp không?

**Đáp án:** Không. Để biết 5 phần tử nhỏ nhất theo comparator, bước sort có thể phải đọc nhiều/toàn bộ đầu vào và giữ dữ liệu trung gian. `limit(5)` ở cuối không có nghĩa mọi stage phía trước đều \(O(5)\). Nếu bài toán là top-5, cần thuật toán/top-k có hợp đồng thích hợp.

### Bài 27 — Parallel Stream và side effect

```java
List<Pair<String, String>> shared = new ArrayList<>();
colors.parallelStream().forEach(color ->
    sizes.forEach(size ->
        shared.add(new Pair<>(color, size))
    )
);
```

**Hỏi:** vấn đề gì?

**Đáp án:** Nhiều worker có thể ghi đồng thời lên `ArrayList` không thread-safe. `colors` hay `shared` effectively final không giải quyết data race. Dùng pipeline tạo kết quả bằng `toList`/collector phù hợp, callback không ghi shared mutable state, hoặc thiết kế vùng dữ liệu riêng cho mỗi worker.

### Bài 28 — tính tổng mà không tạo cặp

Cho \(A=\{1,2\}\), \(B=\{10,20,30\}\), và \(f(a,b)=a+b\). Tính tổng \(f\) trên mọi cặp theo hai cách.

**Đáp án:** Liệt kê:

```text
11 + 21 + 31 + 12 + 22 + 32 = 129.
```

Dùng công thức:

\[
|B|\sum_{a\in A} a
+|A|\sum_{b\in B} b
=3(1+2)+2(10+20+30)
=9+120=129.
\]

Không cần materialize sáu cặp nếu chỉ cần tổng. Với tiền tệ/làm tròn theo từng dòng, cần chứng minh công thức vẫn đúng theo policy arithmetic.

### Bài 29 — hai nguồn vô hạn

Nếu A và B đều vô hạn, một vòng `for a in A: for b in B: emit(a,b)` có đảm bảo sẽ phát \((1,0)\) sau \((0,0)\) không?

**Đáp án:** Không. Vòng trong B khi a=0 không bao giờ kết thúc, nên outer không đến a=1. Muốn công bằng, duyệt theo các đường chéo chỉ số `i+j=0,1,2,...` hoặc thiết kế enumerator khác. Các API `List` hữu hạn của bài không gặp tình huống này.

### Bài 30 — thiết kế generator kiểm thử nhiều tham số

Một API có 4 tham số: HTTP method (2 lựa chọn), auth mode (3), locale (2), response format (2). Trong đó format XML không hỗ trợ locale `vi`. Hãy đề xuất pipeline và số case hợp lệ nếu không có ràng buộc khác.

**Đáp án:**

1. Cardinality thô \(2\times3\times2\times2=24\).
2. Với mọi method/auth mode, combo `locale=vi, format=XML` không hợp lệ, loại \(2\times3\times1\times1=6\) case.
3. Có **18** case hợp lệ.
4. Pipeline nên chọn method → auth → locale → format, sau khi có locale thì lọc format theo predicate `supported(locale,format)`, rồi tạo `TestCase` immutable.
5. Kiểm tra `TestCase` có đủ bốn field, uniqueness theo key cần thiết, count 18, không có `vi/XML` và giới hạn resource trước khi chạy.
6. Nếu test thực sự gọi API, tách bước **dựng dữ liệu ca test** khỏi bước **thực thi HTTP có side effect**, định nghĩa retry/timeouts/reporting riêng.

Đây là một use case mà Cartesian product giúp bảo đảm có đủ **không gian lựa chọn**, còn ràng buộc liên trục và execution policy quyết định những case nào cần chạy thực tế.

## 25. Nâng cao: truy cập tổ hợp thứ \(i\) mà không liệt kê các tổ hợp trước

Nếu các trục có thể truy cập ngẫu nhiên theo chỉ số, ta có thể chuyển **số thứ tự tổ hợp** thành **bộ chỉ số của các trục** bằng phép chia có dư theo nhiều cơ số. Đây chính là phép ngược của bộ đếm mixed-radix ở mục 10.

Giả sử có các trục dài \(n_0,n_1,\ldots,n_{k-1}\). Với thứ tự **trục cuối thay đổi nhanh nhất**, số thứ tự của một tuple chỉ số \((i_0,\ldots,i_{k-1})\) là:

\[
\operatorname{rank}(i_0,\ldots,i_{k-1})
=i_0\prod_{j=1}^{k-1}n_j
+i_1\prod_{j=2}^{k-1}n_j
+\cdots+i_{k-2}n_{k-1}+i_{k-1}.
\]

Giá trị rank chạy từ 0 đến \(P-1\), với \(P=\prod_j n_j\), **nếu mọi trục không rỗng**.

### 25.1. Giải mã rank từ phải sang trái

Để lấy tuple rank 5 trong:

```text
A=[red,blue]  size 2
B=[S,M]       size 2
C=[bag,box]   size 2
```

Ta chia lấy dư:

```text
rank=5
indexC = 5 % 2 = 1; rank = 5 / 2 = 2
indexB = 2 % 2 = 0; rank = 2 / 2 = 1
indexA = 1 % 2 = 1

Tuple = [blue, S, box].
```

Không cần tạo trước các tuple rank 0 đến 4.

### 25.2. Java 17 hỗ trợ rank bằng `BigInteger`

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

static <T> List<T> tupleAt(
    List<? extends List<? extends T>> axes,
    BigInteger ordinal
) {
    Objects.requireNonNull(axes, "axes");
    Objects.requireNonNull(ordinal, "ordinal");
    if (ordinal.signum() < 0) {
        throw new IndexOutOfBoundsException(
            "Negative ordinal"
        );
    }

    BigInteger total = BigInteger.ONE;
    for (List<? extends T> axis : axes) {
        Objects.requireNonNull(axis, "axis");
        total = total.multiply(
            BigInteger.valueOf(axis.size())
        );
    }
    if (ordinal.compareTo(total) >= 0) {
        throw new IndexOutOfBoundsException(
            "Ordinal outside Cartesian product"
        );
    }

    BigInteger remaining = ordinal;
    List<T> reversed = new ArrayList<>(axes.size());

    for (int axisIndex = axes.size() - 1;
         axisIndex >= 0;
         axisIndex--) {
        List<? extends T> axis = axes.get(axisIndex);
        BigInteger[] qr = remaining.divideAndRemainder(
            BigInteger.valueOf(axis.size())
        );
        int index = qr[1].intValueExact();
        reversed.add(axis.get(index));
        remaining = qr[0];
    }

    Collections.reverse(reversed);
    return List.copyOf(reversed);
}
```

Sử dụng:

```java
List<List<String>> axes = List.of(
    List.of("red", "blue"),
    List.of("S", "M"),
    List.of("bag", "box")
);

System.out.println(
    tupleAt(axes, BigInteger.valueOf(5))
);
// [blue, S, box]

System.out.println(
    tupleAt(axes, BigInteger.valueOf(7))
);
// [blue, M, box]
```

### 25.3. Trường hợp rỗng và độ phức tạp

- Nếu **bất kỳ trục nào rỗng**, `total=0`, mọi ordinal không âm đều bị từ chối **trước khi chia cho cơ số 0**.
- Nếu **không có trục**, `total=1`; ordinal 0 trả một tuple rỗng, ordinal khác không hợp lệ.
- Với các trục dạng ArrayList hoặc List hỗ trợ `get(index)` \(O(1)\), việc lấy k phần tử cần \(O(k)\) truy cập, cộng chi phí các phép chia `BigInteger`. Với LinkedList, `get(index)` có thể tuyến tính theo vị trí, cần tính lại chi phí.
- Đầu ra là một tuple độ dài k, nên bộ nhớ cho tuple là \(O(k)\), ngoài các trục nguồn.
- `List.copyOf` từ chối null element; nếu dữ liệu cho phép null, cần thay đổi policy kết quả.

### 25.4. Phân trang không nhất thiết phải đi qua mọi trang trước

Nếu một catalog cấu hình có thứ tự trục ổn định và muốn hiển thị từ rank 1000 đến 1019, một API có thể tính từng tuple bằng `tupleAt` mà không phát 1000 tuple trước. Tuy nhiên:

- Các **trục và thứ tự trong trục** phải được giữ cùng version giữa các trang; nếu nguồn thay đổi, cùng ordinal có thể trỏ vào tuple khác.
- Lọc theo ràng buộc liên trục làm vị trí của **danh sách hợp lệ** khác với vị trí của **tích thô**. Không thể giả định rank 1000 trong raw product cũng là rank 1000 trong filtered results.
- Nếu mỗi tuple cần join dữ liệu I/O hoặc tính giá đắt, việc truy cập random vẫn phải tính chi phí domain đó.
- Nếu số lượng ứng viên cực lớn, cần xét authorization, rate limits, cancellation và thời gian xử lý endpoint.

Vì thế random access qua mixed-radix hữu ích cho **tích hữu hạn và các trục snapshot có order ổn định**; không thay thế một chỉ mục truy vấn thích hợp nếu mục tiêu là các tuple hợp lệ đã bị lọc phức tạp.

## 26. Checklist thiết kế và kiểm thử Cartesian product

### 26.1. Làm rõ mô hình dữ liệu

1. **Đầu vào là Set, List hay multiset?** Có giữ duplicate occurrence không?
2. **Một cặp có thứ tự không?** Phân biệt \((a,b)\) với \((b,a)\).
3. **Output là Pair/Triple hay domain record?** Đừng đánh mất ý nghĩa từng trường.
4. **Các trục có kiểu khác nhau không?** Dùng generics/record typed thay vì `Object` tùy tiện.
5. **Equality/identity của một lựa chọn là gì?** Cần ID hay chỉ các field value?
6. **Có cho phép `null` trong trục hay tuple không?** Định nghĩa chính sách tường minh.
7. **Có yêu cầu giữ encounter order không?** List và Set có hợp đồng khác nhau.
8. **Có yêu cầu uniqueness của SKU/key không?** Duplicate đầu vào có thể tạo duplicate output.
9. **Đầu vào có thể bị sửa khi đang duyệt không?** Snapshot hoặc ownership rõ.
10. **Output có cần immutable sâu không?** Unmodifiable List không deep-copy element.

### 26.2. Đúng về cardinality và điều kiện biên

11. **Đã tính \(m\cdot n\) cho hai trục chưa?** Không nhầm với m+n hoặc min(m,n).
12. **Đã tính \(\prod_i n_i\) cho k trục chưa?** Chú ý bùng nổ theo số trục.
13. **Có trục rỗng không?** Một trục rỗng làm không có tuple đầy đủ.
14. **Không có trục nào được xử lý thế nào?** Thống nhất `[[]]` hay domain error.
15. **Có test một trục singleton không?** Kết quả phải giữ đúng multiplicity.
16. **Có test duplicate input không?** Đếm lượt khác đếm distinct.
17. **Có test kết quả đầu và cuối không?** Bảo vệ thứ tự duyệt.
18. **Có test đúng mọi vị trí chỉ số với List nhỏ không?** `result[i*n+j]` phải khớp.
19. **Có dùng `long` trước khi nhân hai kích thước `int` không?** Tránh int overflow.
20. **Nhiều trục có thể vượt `long` không?** Dùng `BigInteger` khi cần cardinality chính xác.

### 26.3. Giới hạn tài nguyên và chiến lược liệt kê

21. **Có giới hạn trần tổ hợp cần materialize không?** Không dựa riêng vào int capacity.
22. **Có dự đoán chi phí mỗi tuple không?** Record/mapper có thể tốn hơn một reference.
23. **Có cần tất cả tuple không?** Chỉ count/existence/top-k có cách khác.
24. **Có chọn eager hay lazy theo consumer chưa?** Lazy không bảo đảm tất cả sẽ vừa RAM nếu caller collect.
25. **Có dùng `limit` đúng vị trí không?** Stateful stage như `sorted` có thể cản short-circuit.
26. **Có tránh tạo lại inner Stream đã tiêu thụ không?** Dùng factory/new `stream()`.
27. **Có cần truy cập tuple theo rank không?** Mixed-radix giúp tránh enumerate prefix.
28. **Các trục có hỗ trợ random access không?** `List.get` không luôn \(O(1)\).
29. **Có cần pagination ổn định theo version không?** Thứ tự dữ liệu thay đổi làm ordinal đổi.
30. **Có thể thay full product bằng join/index không?** Đặc biệt khi có key equality.
31. **Có công thức tổng hợp không cần enumerate không?** Tận dụng tính phân rã của hàm.
32. **Có giới hạn số test/config bằng sampling không?** Cân nhắc mức coverage chấp nhận được.

### 26.4. Lọc và giữ đúng ngữ nghĩa

33. **Predicate độc lập từng trục đã được pushdown chưa?** Giảm số cặp được tạo.
34. **Predicate phụ thuộc hai trục đã đợi đủ input chưa?** Đừng loại mất cặp hợp lệ.
35. **Có thể prune prefix trước khi mở rộng trục tiếp không?** Tránh nhánh chắc chắn vô ích.
36. **Việc đẩy filter có thay đổi số lần side effect không?** Luật algebraic cần purity.
37. **Có phân biệt raw candidates với valid results không?** Giới hạn bảo thủ có thể từ chối nhiều case hợp lệ.
38. **Có định nghĩa rõ Null/SQL 3-valued logic khi dịch join không?** Tránh sai predicate.
39. **Có cân nhắc multiplicity của bảng SQL không?** SQL thường theo bag semantics.
40. **Có ORDER BY trong SQL khi cần thứ tự không?** Không dựa vào execution plan.
41. **Các điều kiện ràng buộc có được test theo negative cases không?** Ví dụ GREEN-S và S-BOX.
42. **Có test output không có tổ hợp nằm ngoài các trục không?** Tránh tạo dữ liệu giả.

### 26.5. Hợp thành hàm, concurrency và API

43. **`map` hay `flatMap` đúng kiểu output chưa?** Nested khác flat.
44. **`BiFunction<A,B,R>` mô tả combine rõ không?** Return type R giữ kiểu an toàn.
45. **Các hàm combine có thuần không?** Side effects có thể phá tương đương khi refactor.
46. **Có ném exception ở giữa pipeline không?** Không mặc định rollback các hiệu ứng đã có.
47. **Có tránh dùng `forEach` song song để ghi chung ArrayList không?** Shared mutable writer không an toàn.
48. **Parallel order có là yêu cầu nghiệp vụ không?** `toList`, `forEach`, `findAny` khác nhau.
49. **Có resource stream cần đóng không?** Inner stream đọc I/O cần lifecycle rõ.
50. **Có nguy cơ outer infinite × inner infinite bị starve không?** Dùng fair enumeration nếu cần.
51. **Có cần cancellation/backpressure không?** Tránh giữ pipeline sinh liên tục không giới hạn.
52. **Có nhầm Applicative independence với thực thi song song không?** Ngữ nghĩa lựa chọn không phải scheduler.

### 26.6. Kiểm thử, luật và vận hành

53. **Có test empty annihilation không?** \(A\times\varnothing=\varnothing\).
54. **Có test unit zero axes không?** `[[]]` theo convention.
55. **Có phân biệt equality của Set và List không?** Reordering có thể đổi List equality.
56. **Có test luật nối phía trục ngoài không?** `(A++B)×C` giữ order khi tách theo A/B.
57. **Có test luật phía trục trong với đúng loại equality không?** Không khẳng định cùng List order.
58. **Có test self-product, \(i<j\), \(i\leq j\) không?** Bảo vệ mục tiêu combination.
59. **Có test cardinality và uniqueness của case study không?** Không chỉ kiểm một giá trị giá tiền.
60. **Có test overflow/budget trước khi allocate không?** Đặc biệt khi nhiều trục.
61. **Có test iterator `next()` sau khi hết không?** Ném `NoSuchElementException` đúng contract.
62. **Có test nguồn thay đổi sau snapshot không?** Đảm bảo tính ổn định cấu trúc.
63. **Có thống kê số ứng viên và số kết quả hợp lệ không?** Giúp nhận diện bùng nổ tổ hợp.
64. **Có đo workload thật trước khi tối ưu concurrency không?** Không dựa vào số core để đoán.
65. **Có mô tả giới hạn tài nguyên và timeout trong API không?** Đừng để sản phẩm lớn gây OOM không kiểm soát.
66. **Có giữ thuật toán đúng trước khi thêm cache/index/pruning không?** Tối ưu không được bỏ cặp hợp lệ.

## 27. Kết luận: mọi cách chọn một giá trị từ mỗi trục

Tích Descartes là mô hình rõ ràng cho yêu cầu **“mỗi giá trị của trục A kết hợp với mọi giá trị của trục B”**. Với nhiều trục, một tuple chọn đúng một phần tử từ **mỗi trục**, và tổng số cấu hình hữu hạn là:

\[
\boxed{N=\prod_{i=1}^{k}|A_i|}.
\]

Từ mô hình toán học, ta có thể chọn cách biểu diễn phù hợp:

```text
Hai trục:
    for a in A:
        for b in B:
            emit (a,b)

Hàm bậc cao:
    A.flatMap(a -> B.map(b -> combine(a,b)))

Nhiều trục:
    [[]] -> mở rộng từng trục -> mọi tuple

Lười:
    giữ bộ chỉ số vị trí -> phát từng tuple

Chỉ đếm:
    nhân các kích thước -> BigInteger

Có điều kiện:
    lọc trục độc lập -> prune prefix -> emit

Ghép theo khóa:
    group/index -> phát đúng cặp matching
```

Tuy nhiên, **đúng về kết quả** chưa đủ: phải biết dữ liệu có duplicate không, thứ tự có quan trọng không, null có được phép không, mutable alias ảnh hưởng ra sao và số tổ hợp có vượt giới hạn tài nguyên không. Với \(k\) trục, chỉ cần mỗi trục thêm vài lựa chọn là số tuple có thể tăng theo \(q^k\). Không có `flatMap` hay recursion nào tự làm cho việc tạo hàng triệu object trở nên rẻ.

Tư duy FP giúp tổ chức lời giải theo **các phép biến đổi dữ liệu có thể hợp thành**. `map` mô tả biến đổi từng phần tử, `flatMap` mô tả mở rộng một giá trị thành nhiều lựa chọn, immutable value objects làm kết quả ổn định hơn và pure predicates cho phép đưa điều kiện xuống đúng nguồn mà vẫn suy luận được về tính tương đương. Khi kết quả phải gây side effect — tạo đơn hàng, gọi API, ghi cơ sở dữ liệu — hãy tách **lập kế hoạch tổ hợp** khỏi **thực thi hiệu ứng** và có cơ chế quản lý retries, transaction và tài nguyên.

**Điểm cốt lõi:** trước khi viết vòng lặp lồng hoặc `flatMap`, hãy hỏi **cần tất cả tổ hợp hay chỉ những kết quả thỏa mục tiêu?** Nếu cần tất cả, tính cardinality, đặt giới hạn rồi chọn eager hoặc lazy. Nếu chỉ cần một phần, dùng filter pushdown, pruning, join, công thức đếm hoặc truy cập theo rank. Nhờ vậy, Cartesian product trở thành **một công cụ mô hình hóa đa chiều rõ ràng và có kiểm soát**, thay vì nguồn tạo ra bùng nổ dữ liệu không mong muốn.




