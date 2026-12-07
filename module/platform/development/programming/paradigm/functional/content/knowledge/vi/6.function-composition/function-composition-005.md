# Hàm nhiều tham số và các trở ngại khi hợp thành trực tiếp

Hợp thành hàm thường được giới thiệu bằng hình ảnh rất gọn: hàm thứ nhất trả giá trị mà hàm thứ hai cần, nên ta có thể nối chúng thành một phép biến đổi mới. Với hai hàm một tham số, Java cung cấp ngay `Function.andThen` và `Function.compose`. Nhưng nhiều hàm nghiệp vụ không chỉ nhận một tham số: tính giá cần **đơn hàng và chính sách giảm giá**, kiểm phân quyền cần **người dùng và tài nguyên**, tính khoảng cách cần **hai điểm**, còn định dạng thông báo có thể cần **dữ liệu, ngôn ngữ và múi giờ**.

Khi đầu ra của bước trước mới cung cấp được **một trong nhiều tham số** của bước sau, việc hợp thành trực tiếp gặp trở ngại: thiếu dữ liệu, không khớp kiểu, thứ tự đối số chưa rõ và không biết tham số còn lại đến từ đâu. Java có `BiFunction`, nhưng nó không tự giải quyết mọi tình huống `A -> B` cần nối với `(B,C) -> D`. Bài này học cách nhìn trở ngại đó như **một vấn đề mô hình đầu vào**, rồi chọn cách phù hợp: **partial application**, **currying**, **đóng gói tham số bằng record**, **kết hợp hai nhánh từ một nguồn** hoặc **đưa ngữ cảnh vào ranh giới điều phối**.

Bài thuộc chương **Hợp thành hàm** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu rộng của module là hiểu hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy và lazy evaluation, cùng khả năng suy luận về tác dụng phụ và đánh đổi khi dùng phong cách hàm trong thiết kế Java. Vì vậy, ngoài cú pháp, chúng ta sẽ bàn về ngữ nghĩa, khả năng kiểm thử, lỗi, hiệu năng và tính dễ đọc.

> **Phạm vi:** Ví dụ dùng Java 17 trở lên để có `record` và các API chuẩn. Kiểu ký hiệu `A -> B` là **ký hiệu toán học**, không phải cú pháp định nghĩa method Java. Các đoạn code ngắn trình bày ý tưởng theo từng mục; một ví dụ Java 17 độc lập có đầy đủ import và `main` được đưa ở phần thực hành tổng hợp. Không dùng callback có tác dụng phụ chỉ để chứng minh các luật tương đương về giá trị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích điều kiện để hợp thành trực tiếp hai hàm một tham số.
2. Đọc đúng kiểu của `Function<A,B>` và `BiFunction<A,B,C>`.
3. Phân biệt `BiFunction.andThen` (biến đổi **kết quả**) với việc phải cung cấp **đầu vào thứ hai**.
4. Nhận ra những tình huống «đầu ra của bước trước mới đáp ứng một phần đầu vào bước sau».
5. Dùng **partial application** để cố định tham số ở bên trái hoặc bên phải.
6. Dùng **currying** và **uncurrying** để chuyển đổi biểu diễn hàm hai tham số.
7. Biểu diễn các tham số liên quan bằng **record/value object** thay vì lạm dụng nhiều closure.
8. Dùng **fan-out** để tính hai giá trị từ cùng một input rồi gộp bằng `BiFunction`.
9. Phân biệt **zip hai nguồn**, **kết hợp hai nhánh** và **truyền một cấu hình được cố định**.
10. Cân nhắc null, checked exception, `Optional`/`Result` và những dependency ẩn khi adapter hóa.
11. Giữ được thứ tự đánh giá, tính thuần và hợp đồng lỗi khi refactor pipeline.
12. Viết test cho adapter, luật curry/uncurry, luật hợp thành và trường hợp giá trị biên.
13. Chọn giữa Java method nhiều tham số, `BiFunction`, function factory, record, interface riêng và vòng lặp.

## 2. Ôn lại điều kiện hợp thành hai hàm một tham số

Cho:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

Ta hợp thành:

\[
(g\circ f):A\rightarrow C,
\quad (g\circ f)(a)=g(f(a)).
\]

Trong Java:

~~~java
import java.util.function.Function;

Function<String, Integer> parseLength = String::length;
Function<Integer, String> label = size -> "length=" + size;

Function<String, String> pipeline =
    parseLength.andThen(label);

System.out.println(pipeline.apply("JAVA")); // length=4
~~~

`parseLength` trả `Integer`, đúng kiểu mà `label` nhận. Compiler có đủ thông tin để kiểm hợp đồng kết nối.

### Đọc đúng compose và andThen

~~~java
Function<String, String> equivalent =
    label.compose(parseLength);
~~~

Cả `parseLength.andThen(label)` lẫn `label.compose(parseLength)` chạy **`parseLength` trước rồi `label` sau**.

**Điều kiện bắt buộc:** kiểu đầu ra của hàm thứ nhất phải tương thích với **toàn bộ kiểu đầu vào** của hàm thứ hai.

## 3. Vấn đề: bước sau cần hai tham số

Giả sử:

\[
f:A\rightarrow B,\qquad h:(B,C)\rightarrow D.
\]

Ta có `f(a)` thuộc `B`, nhưng `h` còn cần một giá trị `C`.

~~~text
   A -- f --> B -----+
                     |
                     v
                h(B, C) ---> D
                     ^
                     |
                  C từ đâu?
~~~

Trong Java:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

Function<String, Integer> length = String::length;
BiFunction<Integer, Integer, Integer> add = Integer::sum;

// KHÔNG BIÊN DỊCH:
// Function<String, Integer> bad = length.andThen(add);
~~~

`Function.andThen` chờ một `Function<? super Integer, ? extends R>`: nghĩa là hàm nhận **một** giá trị kiểu tương thích với `Integer`. Nhưng `add` là `BiFunction<Integer,Integer,Integer>` và cần **hai** đối số.

Đây là **mismatch ở dạng hàm (arity)**, không phải do compiler «không thích cú pháp» hay Java không hỗ trợ lambda.

## 4. BiFunction có andThen, nhưng nó làm việc khác

Java `BiFunction<A,B,R>` **có** method `andThen(Function<? super R,? extends V>)`.

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> add = Integer::sum;
Function<Integer, String> describe = n -> "sum=" + n;

BiFunction<Integer, Integer, String> labeled =
    add.andThen(describe);

System.out.println(labeled.apply(3, 4)); // sum=7
~~~

`andThen` ở đây nối **kết quả của BiFunction** với một **hàm một tham số**:

\[
h:(A,B)\to R,\qquad k:R\to V
\]

\[
h.andThen(k):(A,B)\to V.
\]

Nó **không** tự cung cấp đối số thứ hai của `h`. Cụ thể:

~~~java
Function<String, Integer> length = String::length;

// VẪN KHÔNG BIÊN DỊCH:
// Function<String,Integer> impossible = length.andThen(add);
~~~

Nếu đang có đủ **hai đối số**, `BiFunction.andThen` rất hữu ích; nếu cần nối một pipeline unary vào `BiFunction`, phải **thiết kế nguồn của đối số còn lại**.

## 5. Phân biệt trở ngại kiểu và trở ngại dữ liệu

Hai vấn đề liên quan nhưng khác nhau:

1. **Trở ngại kiểu:** `Function.andThen` không chấp nhận một `BiFunction` ở vị trí chờ `Function`.
2. **Trở ngại dữ liệu:** chỉ có `B=f(a)`, chưa có giá trị `C` để gọi `h(B,C)`.

Chúng ta có thể sửa **kiểu** bằng một lambda:

~~~java
Function<String, Integer> length = String::length;
BiFunction<Integer, Integer, Integer> add = Integer::sum;

Function<String, Integer> withTen =
    length.andThen(value -> add.apply(value, 10));
~~~

Ở đây lambda `value -> add.apply(value,10)` có đúng kiểu `Integer -> Integer`. Nhưng **đồng thời** ta đã đưa ra quyết định nghiệp vụ: đối số thứ hai là **10**.

Nếu một dự án thật cần thuế, khách hàng hoặc tỉ giá, không nên tự đặt một hằng chỉ để compiler chấp nhận. Trước tiên hãy hỏi **đối số thứ hai được xác định từ yêu cầu nào**.

## 6. Bốn nguồn có thể của đối số còn thiếu

Giả sử `price: (Subtotal, Policy) -> Quote`, còn pipeline hiện chỉ tạo `Subtotal`.

| Nguồn `Policy` | Mô hình thích hợp | Đặc trưng |
|---|---|---|
| Cố định cho toàn bộ một batch | **Partial application / closure** | Đưa policy vào function factory một lần |
| Được cung cấp cùng mỗi input | **Product type / record** | Stage nhận `PricingInput(Subtotal,Policy)` |
| Tính được từ chính input gốc | **Fan-out** | Tính cả subtotal và policy rồi combine |
| Đọc từ DB/config/clock khi xử lý | **Imperative shell** thu snapshot | Quyết định thời điểm đọc và cách xử lý lỗi |

Ví dụ:

~~~text
Fixed policy:
  Order --> subtotal --> [price with bound Policy] --> Quote

Policy per request:
  Order + Policy --> PricingInput --> quote --> Quote

Policy derived from input:
  Request ---+--> subtotal(Request) --+
             +--> policy(Request) ----+--> quote --> Quote
~~~

**Không có một adapter đúng cho mọi bài toán.** Mô hình đúng là mô hình trung thực về **nguồn dữ liệu** và **hợp đồng nghiệp vụ**.

## 7. Partial application: cố định tham số bên phải

Giả sử:

\[
h:(A,B)\rightarrow R.
\]

Nếu `b` đã được xác định, ta tạo:

\[
h_b:A\rightarrow R,\qquad h_b(a)=h(a,b).
\]

Java:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.Objects;

static <A, B, R> Function<A, R> bindRight(
    BiFunction<? super A, ? super B, ? extends R> operation,
    B fixedRight
) {
    Objects.requireNonNull(operation, "operation");
    return left -> operation.apply(left, fixedRight);
}
~~~

Sử dụng:

~~~java
BiFunction<Integer, Integer, Integer> add = Integer::sum;

Function<Integer, Integer> addTen =
    bindRight(add, 10);

System.out.println(addTen.apply(7)); // 17
~~~

Giờ `addTen` là một `Function<Integer,Integer>` bình thường, nên có thể nối bằng `andThen`:

~~~java
Function<String, Integer> length = String::length;

Function<String, Integer> lengthPlusTen =
    length.andThen(addTen);

System.out.println(lengthPlusTen.apply("abc")); // 13
~~~

**Bản chất:** adapter chuyển phép tính cần hai tham số thành phép tính một tham số bằng cách **ghi nhớ tham số thứ hai**.

## 8. Partial application: cố định tham số bên trái

Nếu muốn giữ tham số đầu tiên:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.Objects;

static <A, B, R> Function<B, R> bindLeft(
    BiFunction<? super A, ? super B, ? extends R> operation,
    A fixedLeft
) {
    Objects.requireNonNull(operation, "operation");
    return right -> operation.apply(fixedLeft, right);
}
~~~

Ví dụ phép trừ:

~~~java
BiFunction<Integer, Integer, Integer> subtract =
    (left, right) -> left - right;

Function<Integer, Integer> subtractFromHundred =
    bindLeft(subtract, 100);

Function<Integer, Integer> subtractFive =
    bindRight(subtract, 5);

System.out.println(subtractFromHundred.apply(7)); // 93
System.out.println(subtractFive.apply(7));        // 2
~~~

`bindLeft` và `bindRight` **khác nhau khi phép tính không giao hoán**.

\[
bindLeft(subtract,100)(7)=100-7=93
\]

\[
bindRight(subtract,5)(7)=7-5=2.
\]

**Lỗi thiết kế thường gặp:** đặt tên helper chỉ là `partial` rồi đảo thứ tự tham số vô ý. Với phép trừ, phép chia, nối chuỗi, giá/thuế và phân quyền, **vị trí cố định tham số có ý nghĩa**.

## 9. Partial application không phải gọi phép tính ngay

~~~java
BiFunction<String, String, String> join =
    (prefix, value) -> prefix + value;

Function<String, String> withPrefix =
    bindLeft(join, "INV-");
~~~

Ở thời điểm tạo `withPrefix`, phép nối chuỗi của `join` **chưa được thực thi trên một value cụ thể**.

~~~java
String first = withPrefix.apply("001"); // INV-001
String next = withPrefix.apply("002");  // INV-002
~~~

Một function factory cho phép chuẩn bị quy tắc một lần rồi áp dụng nhiều lần. Giá trị `"INV-"` được capture trong closure.

**Không nhầm với thực thi eager của Java:** các biểu thức đối số truyền vào `bindLeft(join, someExpression())` được đánh giá trước khi `bindLeft` được gọi. Chỉ phần `join.apply(fixedLeft, right)` được **hoãn** đến khi callback trả về được áp dụng.

## 10. Currying: đổi hình dạng của một hàm hai tham số

*Currying* biến:

\[
h:(A,B)\rightarrow R
\]

thành:

\[
\operatorname{curry}(h):A\rightarrow(B\rightarrow R).
\]

Trong Java:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<A, Function<B, R>> curry(
    BiFunction<? super A, ? super B, ? extends R> operation
) {
    return left -> right -> operation.apply(left, right);
}
~~~

Sử dụng:

~~~java
BiFunction<Integer, Integer, Integer> add = Integer::sum;

Function<Integer, Function<Integer, Integer>> curried =
    curry(add);

int value = curried.apply(10).apply(7); // 17
~~~

Sau lời gọi `curried.apply(10)`, ta có một **Function<Integer,Integer>` đã giữ sẵn 10. Chính bước này là **partial application** được thực hiện trên dạng curried.

### Currying không chỉ là thêm ngoặc

| Đặc tính | BiFunction | Dạng curried |
|---|---|---|
| Hình dạng kiểu | `(A,B) -> R` | `A -> (B -> R)` |
| Cách gọi | `f.apply(a,b)` | `f.apply(a).apply(b)` |
| Cố định đối số đầu | Thông qua adapter/lambda | `f.apply(a)` trả hàm mới |
| Đưa vào `Function.andThen` | Không trực tiếp nếu arity không khớp | Có thể nối ở từng tầng `Function` |
| Khả năng đọc API | Rõ khi luôn có đủ hai tham số | Hữu ích nếu thường xuyên áp dụng từng phần |

## 11. Uncurrying: chuyển trở lại dạng hai tham số

Nếu một API muốn nhận `BiFunction` nhưng ta đang có dạng curried:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> BiFunction<A, B, R> uncurry(
    Function<? super A, ? extends Function<? super B, ? extends R>>
        curried
) {
    return (a, b) -> curried.apply(a).apply(b);
}
~~~

Ví dụ:

~~~java
Function<Integer, Function<Integer, Integer>> curriedAdd =
    a -> b -> a + b;

BiFunction<Integer, Integer, Integer> addAgain =
    uncurry(curriedAdd);

System.out.println(addAgain.apply(4, 9)); // 13
~~~

Về hành vi trên các đầu vào hợp lệ:

\[
\operatorname{uncurry}(\operatorname{curry}(h))(a,b)=h(a,b).
\]

**Không bắt buộc các object hàm là cùng một reference.** Đây là sự tương đương **kết quả và hành vi**, không phải equality của lambda object.

## 12. Currying khác partial application ở mục tiêu

**Currying** thay đổi **kiểu/hình dạng hàm**, biến một tham số kép thành chuỗi lời gọi.

**Partial application** thay đổi **số tham số còn chưa được cung cấp**, tạo một hàm ít đối số hơn bằng cách giữ sẵn giá trị.

Ví dụ:

~~~java
BiFunction<String, String, String> pair =
    (left, right) -> left + ":" + right;

// Partial application trực tiếp trên BiFunction:
Function<String, String> asLeft =
    bindLeft(pair, "CODE");

// Currying trước, rồi partial application:
Function<String, Function<String, String>> curriedPair =
    curry(pair);

Function<String, String> alsoAsLeft =
    curriedPair.apply("CODE");

System.out.println(asLeft.apply("X"));     // CODE:X
System.out.println(alsoAsLeft.apply("X")); // CODE:X
~~~

Không nên đồng nhất hai thuật ngữ. Nhiều ví dụ trông giống nhau vì **partial application là một thao tác tự nhiên sau currying**.

## 13. Ba tham số: thêm một tầng hay dùng kiểu có tên?

Java chuẩn không cung cấp sẵn `TriFunction<A,B,C,R>` trong `java.util.function`. Nếu cần một interface ba tham số:

~~~java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A a, B b, C c);
}
~~~

Ta có thể curry thành:

~~~java
static <A, B, C, R>
java.util.function.Function<A,
    java.util.function.Function<B,
        java.util.function.Function<C, R>>>
curry3(TriFunction<A, B, C, R> operation) {
    return a -> b -> c -> operation.apply(a, b, c);
}
~~~

Nhưng kiểu:

~~~text
Function<A, Function<B, Function<C, R>>>
~~~

có thể **khó đọc** trong một API nhiều tầng. Khi ba tham số là một nhóm dữ liệu có ý nghĩa, một `record` thường diễn đạt tốt hơn:

~~~java
record CalculationInput(
    long baseCents,
    int discountBasisPoints,
    int taxBasisPoints
) {}
~~~

Khi ấy công thức có thể nhận **một giá trị có tên** thay cho nhiều tầng function. Việc chọn currying hay record phụ thuộc **cách dùng**: thường xuyên cố định riêng từng tham số, hay luôn truyền chúng cùng nhau thành một yêu cầu?

## 14. Đóng gói hai tham số thành một product type

Toán học có thể coi `(A,B)` là một **cặp dữ liệu** thuộc tích Descartes \(A\times B\). Một hàm hai tham số:

\[
h:A\times B\rightarrow R
\]

có thể được biểu diễn như **hàm một tham số nhận cặp**.

Java 17:

~~~java
record Pair<A, B>(A first, B second) {}

static <A, B, R> java.util.function.Function<Pair<A, B>, R>
tupled(java.util.function.BiFunction<A, B, R> operation) {
    return pair -> operation.apply(
        pair.first(), pair.second()
    );
}
~~~

Sử dụng:

~~~java
BiFunction<Integer, Integer, Integer> add = Integer::sum;

Function<Pair<Integer, Integer>, Integer> addPair =
    tupled(add);

System.out.println(
    addPair.apply(new Pair<>(3, 4))
); // 7
~~~

Giờ `addPair` có đúng **một đối số kiểu `Pair<Integer,Integer>`**, nên hợp thành được với một hàm trả Pair.

### Đừng lạm dụng Pair nếu dữ liệu có tên miền

~~~java
record PricingInput(
    BigInteger subtotalCents,
    PricingPolicy policy
) {}
~~~

`PricingInput` giàu ngữ nghĩa hơn `Pair<BigInteger,PricingPolicy>`. Nó cho thấy vai trò của từng giá trị, tạo chỗ đặt validation/invariant, thuận tiện khi thêm metadata hoặc thay đổi quy tắc.

## 15. Khi nào không nên tạo tuple chung chung?

Một cặp `Pair<String,String>` không nói lên liệu đó là:

- Mã đơn + mã khách hàng.
- Ngôn ngữ + quốc gia.
- Đường dẫn + nội dung file.
- Tên người nhận + email.

Trong nghiệp vụ quan trọng, các kiểu riêng:

~~~java
record CustomerRef(String customerId, String regionCode) {}
~~~

thường dễ đọc và kiểm thử hơn. Đặc biệt, nếu cần phân biệt thứ tự hoặc validation, kiểu có tên ngăn nhiều lỗi ở compile time và runtime.

**Nguyên tắc:** hãy chọn product type với **ý nghĩa và invariant** thích hợp, không tạo tuple chỉ để làm compiler ngừng báo lỗi.

## 16. Fan-out: hai tham số đều tính từ cùng một input

Đôi khi đối số thứ hai **không phải hằng số** và cũng không được cung cấp riêng. Cả hai được tính từ **cùng input ban đầu**:

\[
f:X\rightarrow A,\qquad
g:X\rightarrow B,\qquad
h:(A,B)\rightarrow R.
\]

Hợp thành đúng là:

\[
x\mapsto h(f(x),g(x)).
\]

Ta gọi mô hình này là **fan-out** hoặc **branch-and-merge**:

~~~text
                   +--> f(x): A --+
                   |              |
          X -------+              +--> h(A,B) --> R
                   |              |
                   +--> g(x): B --+
~~~

Một HOF:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <X, A, B, R> Function<X, R> fanout(
    Function<? super X, ? extends A> first,
    Function<? super X, ? extends B> second,
    BiFunction<? super A, ? super B, ? extends R> merge
) {
    return input -> merge.apply(
        first.apply(input),
        second.apply(input)
    );
}
~~~

Ví dụ:

~~~java
record Person(String name, int age) {}

Function<Person, String> summary =
    fanout(
        Person::name,
        Person::age,
        (name, age) -> name + " (" + age + ")"
    );

System.out.println(
    summary.apply(new Person("An", 28))
); // An (28)
~~~

**Khác bindRight:** không có một tham số bị cố định. Cả `A` và `B` được tạo riêng từ **chính `X`**.

## 17. Fan-out phải giữ đúng input và thứ tự gọi

~~~java
Function<Person, String> name = Person::name;
Function<Person, Integer> age = Person::age;

Function<Person, String> label =
    person -> name.apply(person)
        + ": " + age.apply(person);
~~~

Một lỗi là cố «nối» hai phép biến đổi:

~~~java
// KHÔNG BIÊN DỊCH:
// Function<Person,String> impossible = name.andThen(age);
~~~

`name` trả `String`, nhưng `age` cần `Person`, không phải `String`. Hai hàm này là **hai nhánh xuất phát từ Person**, không phải hai bước nối tiếp.

### Chi phí và hiệu ứng

Trong phiên bản `fanout` đã định nghĩa:

~~~text
input
  -> first(input)
  -> second(input)
  -> merge(firstResult,secondResult)
~~~

Java đánh giá các biểu thức đối số `merge.apply` **từ trái sang phải**. Điều đó giúp giải thích thứ tự quan sát, nhưng không phải là lý do đặt I/O vào callback:

- Nếu `first` mutate input, `second` có thể đọc dữ liệu đã thay đổi.
- Nếu `first` ném exception, `second` không được thực thi.
- Nếu `second` đọc đồng hồ, kết quả còn phụ thuộc thời điểm chạy.
- Nếu merge không thuần, hai lần gọi cùng input có thể có hiệu ứng khác nhau.

**Thiết kế khuyến nghị:** các nhánh trong functional core nên là phép đọc/biến đổi thuần trên input ổn định, hoặc thứ tự và tác dụng phụ phải được công bố rõ như một phần hợp đồng.

## 18. Kết hợp hai nguồn độc lập: zipWith

Trường hợp khác: ta có **hai danh sách** đã được căn theo cùng một chỉ số:

~~~text
prices:      [100, 200, 300]
quantities:  [  2,   1,   4]
                |    |    |
totals:      [200, 200,1200]
~~~

Đây là phép **zip**, không phải fan-out: mỗi phần tử ở nguồn thứ nhất được ghép với phần tử **cùng vị trí** ở nguồn thứ hai.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> List<R> zipWith(
    List<A> left,
    List<B> right,
    BiFunction<? super A, ? super B, ? extends R> combine
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    Objects.requireNonNull(combine, "combine");

    if (left.size() != right.size()) {
        throw new IllegalArgumentException(
            "Lists must have equal lengths"
        );
    }

    List<R> output = new ArrayList<>(left.size());
    for (int i = 0; i < left.size(); i++) {
        output.add(combine.apply(left.get(i), right.get(i)));
    }
    return List.copyOf(output);
}
~~~

Sử dụng:

~~~java
List<Integer> prices = List.of(100, 200, 300);
List<Integer> quantities = List.of(2, 1, 4);

List<Integer> lineTotals =
    zipWith(prices, quantities, (price, count) -> price * count);

System.out.println(lineTotals); // [200, 200, 1200]
~~~

**Hợp đồng lựa chọn trong bài:** hai danh sách phải bằng độ dài; mapper không trả null do `List.copyOf` không chấp nhận null; input ổn định trong suốt phép duyệt. Với tiền thực tế, chọn kiểu số/chính sách overflow thích hợp, không coi phép nhân `int` luôn chính xác.

## 19. Zip không tự bảo vệ sự căn chỉnh dữ liệu

Sự bằng nhau của hai độ dài **không chứng minh** chúng ứng với cùng thực thể.

~~~text
priceRows:     [Order-A:100, Order-B:200]
quantityRows:  [Order-B:3,   Order-A:2]
~~~

Ghép theo chỉ số sẽ cho **giá sai** nếu các nguồn đã bị sắp xếp khác nhau.

**Các cách đáng tin hơn:**

- Nếu dữ liệu vốn là cùng một thực thể, hãy mô hình bằng `OrderLine(price,quantity)` ngay từ đầu.
- Nếu đọc từ hai nguồn độc lập, join theo **ID có nghĩa**, không dựa trên index ngẫu nhiên.
- Nếu nguồn có thể thiếu bản ghi, xác định chính sách **thiếu trái**, **thiếu phải**, **trùng ID** và **thứ tự kết quả**.
- Nếu cần kiểm soát lỗi, trả kiểu báo cáo/`Result` thay vì mặc định loại bỏ dữ liệu không khớp.

### Lý do product type thường dễ đọc hơn zip

~~~java
record OrderLine(String sku, long unitCents, int quantity) {}
~~~

Mỗi dòng đã giữ hai giá trị liên quan trong cùng một object. Việc tính tổng một dòng không còn phụ thuộc vào cách hai list được đồng bộ hóa.

## 20. Filter một nguồn rồi zip với nguồn kia là phản mẫu

~~~java
List<Integer> unitPrices = List.of(100, 200, 300);
List<Integer> quantities = List.of(2, 0, 4);

List<Integer> nonzeroQuantities = quantities.stream()
    .filter(q -> q > 0)
    .toList(); // [2,4]
~~~

Nếu ta lọc `quantities` trước rồi ghép theo vị trí với `unitPrices`, danh sách không chỉ khác kích thước mà còn **mất ánh xạ với SKU ban đầu**.

Chỉ có thể filter **sau khi** đã ghép đúng cặp:

~~~java
record Line(int price, int quantity) {}

List<Line> lines = List.of(
    new Line(100, 2),
    new Line(200, 0),
    new Line(300, 4)
);

List<Integer> totals = lines.stream()
    .filter(line -> line.quantity() > 0)
    .map(line -> line.price() * line.quantity())
    .toList(); // [200, 1200]
~~~

**Nguyên tắc:** khi hai tham số có quan hệ cùng thực thể, hãy bảo vệ **mối quan hệ đó trong kiểu dữ liệu**, không để nó chỉ tồn tại ngầm trong vị trí mảng.

## 21. Hai tham số được truyền cùng lúc: dùng request record

Giả sử một stage cần một đơn hàng và chính sách riêng của đơn:

~~~java
record PricingRequest(
    Order order,
    PricingPolicy policy
) {}
~~~

Khi có đủ hai giá trị trong một request, việc tạo `Function<PricingRequest,Quote>` rõ:

~~~java
Function<PricingRequest, Quote> calculate =
    request -> price(
        request.order(), request.policy()
    );
~~~

Ở đây `Order`, `PricingPolicy`, `Quote` và `price` là các kiểu/phép tính miền được xây trong ví dụ tổng hợp ở phần sau.

**Đặc trưng:** policy là **dữ liệu của từng request**, không phải một giá trị cố định trong function factory. Một callback được tạo riêng cho từng policy vẫn có thể đúng, nhưng nếu đa số lời gọi đã có cả hai giá trị, record có tên thường dễ đọc và dễ debug hơn.

## 22. Generic variance khi adapter nhận hàm

Để một HOF dùng lại tốt, Java thường dùng wildcard theo quy tắc **consumer/super, producer/extends**:

~~~java
static <A, B, R> java.util.function.Function<A, R>
bindRight(
    java.util.function.BiFunction<? super A, ? super B, ? extends R> op,
    B b
) {
    return a -> op.apply(a, b);
}
~~~

Chữ ký cho phép một hàm nhận **kiểu cha** của `A` hoặc `B` và trả **kiểu con** của `R`:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Number, Number, String> showSum =
    (x, y) -> "sum=" + (
        x.doubleValue() + y.doubleValue()
    );

Function<Integer, CharSequence> fixed =
    bindRight(showSum, 2);

System.out.println(fixed.apply(5)); // sum=7.0
~~~

**Chú ý inference:** Java suy kiểu generic theo target type, type của đối số và wildcard. Với chuỗi hàm lồng nhau, đôi khi cần khai báo kiểu trung gian hoặc chỉ định type witness:

~~~java
Function<Integer, CharSequence> namedStep =
    MyHelpers.<Integer, Integer, CharSequence>
        bindRight(showSum, 2);
~~~

`MyHelpers` ở đây là tên lớp chứa adapter khi tách vào utility class; đây là **minh họa cách đặt type witness**, không phải một lớp bắt buộc của bài.

**Không lạm dụng wildcard:** nếu một API dùng nội bộ với hai kiểu cụ thể và không cần mở rộng, chữ ký đơn giản có thể dễ bảo trì hơn.

## 23. Method reference có «hai tham số ngầm» không?

Một method instance một tham số:

~~~java
String left = "A";
String joined = left.concat("B"); // AB
~~~

có thể được biểu diễn bằng **unbound instance method reference**:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, String, String> concat =
    String::concat;

System.out.println(concat.apply("A", "B")); // AB
~~~

Tham số thứ nhất trở thành **receiver**, tham số thứ hai là đối số method. Trong khi đó:

~~~java
Function<String, String> appendToA =
    "A"::concat;

System.out.println(appendToA.apply("B")); // AB
~~~

Ở đây receiver `"A"` đã được **bound** vào method reference, nên còn đúng một đối số chưa cung cấp.

### Phân biệt adapter với method reference

Method reference có thể **tiện cho một số method instance**, nhưng không giải quyết tự động tất cả nhu cầu bind tham số **bên phải** hoặc **tham số thứ ba**. Hãy chọn `bindLeft`/`bindRight` hoặc lambda rõ ràng khi cần quy định nguồn và vị trí đối số.

## 24. Overload có thể làm method reference mơ hồ

Java dùng **target type** để suy method mà method reference trỏ tới. Với method overload:

~~~java
static String print(int value) { return "int:" + value; }
static String print(String value) { return "str:" + value; }
~~~

Ta có thể khai báo tường minh:

~~~java
java.util.function.IntFunction<String> integerPrinter =
    MyClass::print;

java.util.function.Function<String, String> stringPrinter =
    MyClass::print;
~~~

`MyClass` ở đây là tên minh họa của lớp chứa hai overload. Nếu không có target type đủ cụ thể, compiler có thể không biết nên chọn overload nào.

**Cách sửa thường tốt:** khai báo một biến typed callback trước khi hợp thành, thay vì thêm cast phức tạp ngay trong một pipeline dài.

## 25. Primitive specialization giảm boxing

`BiFunction<Integer,Integer,Integer>` dùng boxed `Integer`. Với phép số học lặp lại rất nhiều lần, Java có:

~~~java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

IntBinaryOperator add = Integer::sum;
IntUnaryOperator addTen = value -> add.applyAsInt(value, 10);

System.out.println(addTen.applyAsInt(7)); // 17
~~~

`IntBinaryOperator` tương đương «hai `int` vào, một `int` ra»; `IntUnaryOperator` là «một `int` vào, một `int` ra».

Chúng **không cùng interface** với `BiFunction<Integer,Integer,Integer>` và `Function<Integer,Integer>`. Vì vậy các adapter generic ở trên không tự áp dụng cho `IntBinaryOperator`; ta có thể viết adapter chuyên biệt nếu workload cần:

~~~java
static IntUnaryOperator bindRightInt(
    IntBinaryOperator operation,
    int fixed
) {
    return value -> operation.applyAsInt(value, fixed);
}
~~~

Đừng phỏng đoán mọi code dùng primitive interface đều nhanh hơn: JIT có thể tối ưu boxing trong nhiều tình huống. Benchmark sau khi bảo đảm semantics.

## 26. Closure giữ tham số cố định: an toàn với dữ liệu nào?

~~~java
record Rate(int basisPoints) {}

Rate fixedRate = new Rate(500);
Function<Long, Long> addFivePercent =
    bindRight(
        (Long cents, Rate rate) ->
            cents + cents * rate.basisPoints() / 10_000,
        fixedRate
    );
~~~

`Rate` ở đây là record chỉ chứa primitive nên giá trị được capture ổn định. Tuy nhiên phép nhân `long` trong ví dụ có thể **tràn**; đoạn này chỉ minh họa cách bind tham số, không phải chính sách số học production.

Nếu thay policy bằng object mutable:

~~~java
final class MutableRate {
    int basisPoints;
}

MutableRate rate = new MutableRate();
rate.basisPoints = 500;

Function<Long, Long> fragile =
    bindRight(
        (Long cents, MutableRate r) ->
            cents + cents * r.basisPoints / 10_000,
        rate
    );

rate.basisPoints = 2_000;
~~~

Sau khi đổi `rate.basisPoints`, cùng một callback `fragile` có thể cho kết quả khác với cùng số tiền. Biến reference được capture có thể là `final` hoặc *effectively final*, nhưng **object nó tham chiếu tới vẫn mutable**.

### Snapshot khi bind

Thay vì capture `MutableRate`, chụp thành `Rate` bất biến:

~~~java
Rate snapshot = new Rate(rate.basisPoints);
~~~

Rồi bind callback vào `snapshot`. Điều này tạo một chính sách **cố định tại thời điểm thiết lập pipeline**, phù hợp khi nghiệp vụ yêu cầu toàn bộ batch dùng cùng một tỷ lệ.

## 27. Thứ tự đánh giá và exception

Giả sử:

~~~java
static String fail() {
    throw new IllegalStateException("boom");
}
~~~

Trong Java, các biểu thức đối số method được đánh giá **từ trái sang phải**:

~~~java
// Minh họa về đánh giá đối số:
// combine(first(), fail()); // second fails after first completed.
~~~

Với fan-out:

~~~java
return input -> merge.apply(
    first.apply(input),
    second.apply(input)
);
~~~

Nếu `first.apply` ném exception, `second.apply` **không được gọi**. Nếu `second.apply` ném, `first.apply` đã chạy xong.

Điều này trở nên quan trọng khi refactor:

~~~java
// Có thể không tương đương nếu callback có hiệu ứng:
// merge.apply(first.apply(x), second.apply(x))
// merge.apply(second.apply(x), first.apply(x))
~~~

Không chỉ thứ tự giá trị bị đảo; các hiệu ứng và ngoại lệ có thể thay đổi. Với hàm thuần và cùng hợp đồng tham số, phép biến đổi an toàn hơn nhưng vẫn cần giữ **đúng vị trí dữ liệu** mà `merge` yêu cầu.

## 28. Kiểu của tham số có thể đúng nhưng ngữ nghĩa sai

Hai tham số cùng là `String`:

~~~java
BiFunction<String, String, String> lookup =
    (customerId, orderId) ->
        "customer=" + customerId + ", order=" + orderId;
~~~

Java cho phép:

~~~java
lookup.apply("ORDER-7", "CUSTOMER-9");
~~~

vì cả hai đều là `String`. Nhưng **thứ tự nghiệp vụ bị đảo**.

Giải pháp:

~~~java
record CustomerId(String value) {}
record OrderId(String value) {}

BiFunction<CustomerId, OrderId, String> typedLookup =
    (customer, order) ->
        "customer=" + customer.value()
        + ", order=" + order.value();
~~~

Typed wrappers giúp compiler phát hiện nhiều lỗi đảo tham số, nhất là khi hợp thành nhiều adapter có thứ tự trái/phải.

**Hợp thành đúng kiểu Java chưa bảo đảm đúng nghiệp vụ.** Kiểm cả semantic contract, invariant và test.

## 29. Null và giá trị vắng mặt khi cố định tham số

Một adapter generic như:

~~~java
static <A, B, R> Function<A, R> bindRight(
    BiFunction<? super A, ? super B, ? extends R> op,
    B b
) {
    return a -> op.apply(a, b);
}
~~~

không cấm `b == null`. Tùy trường hợp:

- Nếu null là **không hợp lệ**, kiểm `Objects.requireNonNull(b,"b")` lúc tạo function.
- Nếu null có **nghĩa nghiệp vụ**, ghi rõ hợp đồng và xử lý tại callback.
- Nếu đối số **có thể không tồn tại bình thường**, cân nhắc `Optional<B>` với semantics được thiết kế.
- Nếu có **lý do thất bại**, dùng kiểu lỗi có nhãn, không biến mọi lỗi thành một null.

**Đặc biệt:** một adapter giữ sẵn null có thể chỉ thất bại khi callback được chạy về sau, khiến lỗi xa nguồn cấu hình. Validate **ngay khi dựng factory** thường giúp chẩn đoán sớm hơn nếu đó là tiền điều kiện.

## 30. Checked exception tạo trở ngại khác với arity

`Function<T,R>` và `BiFunction<T,U,R>` không khai báo checked exception trong các method `apply`.

~~~java
// Files.readString(Path) ném IOException.
// Không thể dùng trực tiếp như một Function<Path,String>
// trong Stream.map nếu chưa có adapter xử lý lỗi checked.
~~~

Nếu pipeline có hàm nhiều tham số vừa **thiếu đối số** vừa **throws IOException**, việc curry đơn thuần **không xóa** checked exception.

Các lựa chọn:

1. **Imperative shell:** đọc file/DB ở biên, rồi truyền immutable snapshot vào các hàm thuần.
2. **Checked functional interface** do ứng dụng định nghĩa cho callback có `throws`.
3. **Result/Either:** trả lỗi có kiểu nếu cần hợp thành xử lý lỗi như dữ liệu.
4. **Exception contract tường minh:** khi phù hợp với API Java hiện có, bắt/đóng gói tại ranh giới có chủ ý, giữ nguyên cause.

### Checked BiFunction riêng

~~~java
import java.io.IOException;

@FunctionalInterface
interface IoBiFunction<A, B, R> {
    R apply(A first, B second) throws IOException;
}

static <A, B, R> R executeIo(
    A a,
    B b,
    IoBiFunction<A, B, R> action
) throws IOException {
    return action.apply(a, b);
}
~~~

Đây vẫn là một **HOF nhận hàm hai tham số**, nhưng caller phải xử lý `IOException`. Không nên ép checked failure vào `null` chỉ để sử dụng `Function.andThen`.

## 31. Optional: thiếu giá trị không giải quyết bằng curry

Giả sử bước đầu trả:

\[
parse:String\rightarrow Optional<Integer>.
\]

Và bước sau cần:

\[
check:(Integer,Integer)\rightarrow Optional<Integer>.
\]

Ta có thể bind điều kiện thứ hai:

~~~java
import java.util.Optional;
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Optional<Integer>> greaterThan =
    (value, minimum) ->
        value > minimum
            ? Optional.of(value)
            : Optional.empty();

Function<Integer, Optional<Integer>> greaterThanTen =
    bindRight(greaterThan, 10);
~~~

Nhưng `parse(input)` là một **Optional**, không phải `Integer`. Để áp dụng bước có thể vắng mặt, cần nối **bên trong Optional**:

~~~java
Optional<Integer> result = Optional.of("42")
    .flatMap(text -> {
        try {
            return Optional.of(Integer.parseInt(text));
        } catch (NumberFormatException e) {
            return Optional.empty();
        }
    })
    .flatMap(greaterThanTen);

System.out.println(result); // Optional[42]
~~~

**Hai trở ngại khác nhau:**

- `BiFunction` cần đối số thứ hai → `bindRight`.
- Kết quả trước nằm trong `Optional` → `flatMap` để nối bước có thể thất bại.

Currying giải quyết **arity**, còn `flatMap` giải quyết **ngữ cảnh kết quả**. Chúng có thể phối hợp, nhưng không thay thế nhau.

## 32. Result: khi lỗi phải giữ lý do

Một phép chia hai tham số:

~~~java
static java.util.OptionalInt safeDivide(int numerator, int denominator) {
    return denominator == 0
        ? java.util.OptionalInt.empty()
        : java.util.OptionalInt.of(numerator / denominator);
}
~~~

Với yêu cầu chỉ biết **có hay không có thương**, `OptionalInt` có thể đủ. Nhưng nếu nghiệp vụ cần phân biệt:

- Mẫu số bằng 0.
- Đầu vào không phải số nguyên.
- Tràn miền toán học muốn hỗ trợ.

thì một kiểu `Result<T,DivideError>` sẽ biểu đạt rõ hơn.

~~~text
parseNumerator : String -> Result<Integer, ParseError>
parseDenominator: String -> Result<Integer, ParseError>
divide         : (Integer,Integer) -> Result<Integer,DivideError>
~~~

**Cả hai đầu vào đều có thể lỗi**. Đây là bài toán hợp thành nhiều phép tính có ngữ cảnh, phức tạp hơn việc chỉ thiếu tham số thứ hai:

1. Chọn chính sách **dừng ở lỗi đầu tiên** (sequential `flatMap`).
2. Hoặc **tích lũy nhiều lỗi độc lập** (validation/applicative-style).
3. Chuyển `ParseError` và `DivideError` thành một kiểu lỗi chung nếu cần API trả một `Result` tổng thể.

Một chuỗi `flatMap` thông thường **không tự tích lũy tất cả lỗi**. Hãy chọn semantics từ yêu cầu sản phẩm, không chọn vì tên API nghe «functional» hơn.

## 33. Nhiều tham số không phải lý do giấu I/O trong closure

Giả sử `calculateQuote` cần `Order` và `TaxPolicy`. Thật dễ viết:

~~~java
// Phản mẫu về dependency ẩn:
// Function<Order,Quote> quote = order ->
//     calculateQuote(order, database.currentTaxPolicy());
~~~

Hàm có đúng một đối số ở kiểu Java, nhưng đã **giấu một dependency thay đổi theo thời gian** bên trong.

Nếu cần dùng cùng tax policy cho cả batch, shell có thể:

1. Đọc chính sách từ DB hoặc API.
2. Kiểm version và thời điểm hiệu lực.
3. Chuyển kết quả thành value object `TaxPolicy` bất biến.
4. Gọi `bindRight(calculateQuote, policySnapshot)`.
5. Dùng function mới để xử lý batch mà không gọi DB trên từng dòng.

### Nhưng nếu policy thực sự thay đổi theo từng đơn?

Khi đó **đừng bind policy một lần**. Truyền một `PricingRequest(order,policy)` cho từng đơn, hoặc dùng fan-out tính policy từ **dữ liệu request xác định**.

**Bài học:** partial application chọn **lifetime của một tham số**. Chọn sai lifetime có thể tạo lỗi nghiệp vụ dù adapter hoàn toàn đúng cú pháp.

## 34. Hợp thành có điều kiện và short-circuit

Một pipeline có thể cần:

~~~text
input
  -> validate(input)
  -> nếu hợp lệ, calculate(value,policy)
  -> nếu không, trả lỗi
~~~

Với `Predicate<T>`, điều kiện chỉ cho `true/false`:

~~~java
import java.util.function.Predicate;

Predicate<Integer> positive = value -> value > 0;
Predicate<Integer> small = value -> value < 1_000;

Predicate<Integer> accepted =
    positive.and(small);
~~~

`Predicate.and` có **short-circuit**: nếu `positive.test(value)` là false, `small` không được gọi. Đây là một hợp đồng khác với fan-out (thường tính cả hai nhánh khi không có exception).

Nếu cần thông báo **mọi lỗi độc lập**, dùng một cấu trúc validation tích lũy, không chỉ nối hai predicate bằng `and` rồi mất thông tin.

## 35. Streams có thể làm sai giả định về thời điểm gọi adapter

~~~java
import java.util.List;
import java.util.stream.Stream;

Function<Integer, Integer> addTen =
    bindRight(Integer::sum, 10);

Stream<Integer> pending = List.of(1, 2, 3).stream()
    .map(addTen);

// Chưa có terminal operation, mapper chưa cần được gọi.
List<Integer> result = pending.toList(); // [11,12,13]
~~~

`map` là phép trung gian lazy. Kể cả có terminal operation:

~~~java
long size = List.of(1, 2, 3).stream()
    .map(addTen)
    .count(); // 3
~~~

`count` có thể được tối ưu để không gọi mapper khi kích thước nguồn đã biết và số phần tử không đổi.

**Hệ quả thực tế:** việc bind policy có thể xảy ra lúc tạo pipeline, nhưng **phép tính giá** chỉ được thực thi khi nguồn thực sự bị tiêu thụ. Đừng đặt tác dụng phụ bắt buộc vào mapper rồi kỳ vọng số lần gọi được bảo đảm.

## 36. Đừng chia hai Stream rồi «zip» bằng cách consume lại

Một `Stream` Java không phải collection được dùng nhiều lần:

~~~java
Stream<Integer> values = List.of(1, 2, 3).stream();
long count = values.count();

// SAI: values đã được tiêu thụ.
// List<Integer> doubled = values.map(n -> n * 2).toList();
~~~

Khi cần hai nhánh `f(x)` và `g(x)` từ **cùng phần tử**, dùng một hàm `fanout` trên từng phần tử hoặc kết hợp thành một record trung gian:

~~~java
record Detail(int value, int doubled) {}

List<Detail> details = List.of(1, 2, 3).stream()
    .map(n -> new Detail(n, n * 2))
    .toList();
~~~

Không nên tạo hai Stream độc lập từ nguồn I/O rồi zip theo vị trí mà không tính tới:

- Hai lần đọc I/O.
- Có thể mất tính nhất quán giữa các lần đọc.
- Hai nguồn có số lượng/encounter order khác nhau.
- Quản lý close nếu Stream giữ tài nguyên.

## 37. Callback song song: không chia sẻ mutable đối số được bind

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

List<Integer> accumulator = new ArrayList<>();

Function<Integer, Integer> unsafe = value -> {
    accumulator.add(value);
    return value * 2;
};

// Phản mẫu:
// List.of(1,2,3,4).parallelStream().map(unsafe).toList();
~~~

`unsafe` mutate một list ngoài callback. Nếu gọi trong parallel Stream, các luồng có thể ghi cùng `ArrayList`, gây race. Ngay cả khi dùng collection thread-safe, thứ tự và **số lần gọi mapper** không nên được sử dụng làm giao thức audit nghiệp vụ.

Với các hàm thuần:

~~~java
Function<Integer, Integer> doubleIt = x -> x * 2;

List<Integer> values = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(doubleIt)
    .toList();
~~~

Nguồn `List` có encounter order, `toList()` giữ thứ tự output; **không** bảo đảm callback chạy lần lượt 1, 2, 3, 4.

### Partial application có thể làm lộ hoặc giấu shared state

Nếu bind một `Map` mutable vào callback để nó ghi kết quả, closure trở thành điểm chia sẻ state. Nếu bind một **value snapshot** chỉ đọc, mỗi nhánh có thể dùng chung snapshot an toàn về dữ liệu, miễn là các chức năng còn lại tuân thủ hợp đồng.

## 38. Luật tương đương khi đổi biểu diễn hàm

Với một hàm thuần `h:A×B -> R`:

**Bind bên phải:**

\[
bindRight(h,b)(a)=h(a,b).
\]

**Bind bên trái:**

\[
bindLeft(h,a)(b)=h(a,b).
\]

**Curry:**

\[
curry(h)(a)(b)=h(a,b).
\]

**Uncurry:**

\[
uncurry(curry(h))(a,b)=h(a,b).
\]

**Tuple:**

\[
tupled(h)(Pair(a,b))=h(a,b).
\]

**Fan-out:**

\[
fanout(f,g,h)(x)=h(f(x),g(x)).
\]

Đây là **những luật hành vi** mà ta có thể kiểm bằng input có miền xác định. Chúng giúp đổi biểu diễn mà không làm sai giá trị.

### Độ đúng của luật không đồng nghĩa không có tác dụng phụ

Nếu `h` phụ thuộc global state hoặc các callback có I/O, một test chỉ so giá trị trả về có thể bỏ qua:

- Thứ tự hiệu ứng.
- Lời gọi bị bỏ qua do exception/short-circuit.
- Lời gọi bị lặp do retry.
- Thời gian giữ dữ liệu được capture.

**Để hợp thành có thể suy luận như đại số, ưu tiên hàm thuần** và value objects ổn định ở phần functional core.

## 39. Case study: báo giá với giỏ hàng và chính sách tính tiền

Yêu cầu:

- Giỏ hàng có nhiều dòng `OrderLine(sku, unitCents, quantity)`.
- Tính tổng tiền trước giảm giá: `subtotal`.
- Tính giảm giá theo **basis points** (10.000 basis points = 100%).
- Tính thuế trên giá **sau giảm** theo cùng đơn vị basis points.
- Kết quả là `Quote` bất biến gồm subtotal, discount, tax và total.
- Một **chiến dịch** có thể dùng cùng policy cho nhiều giỏ hàng.
- Một **request khác** có thể mang policy riêng.

Giả sử:

~~~text
Cart C-1:
  A: 250 cents × 2 = 500
  B: 100 cents × 1 = 100
Subtotal                = 600 cents
Discount 10%            =  60 cents
After discount          = 540 cents
Tax 5% of discounted    =  27 cents
Total                   = 567 cents
~~~

Ở đây:

\[
discount=\left\lfloor\frac{subtotal \cdot discountBps}{10\,000}\right\rfloor
\]

\[
after=subtotal-discount
\]

\[
tax=\left\lfloor\frac{after\cdot taxBps}{10\,000}\right\rfloor
\]

\[
total=after+tax.
\]

Đây là **chính sách làm tròn xuống theo cents cho số không âm** dùng trong bài học, không phải mô hình thuế/báo giá chung cho mọi quốc gia. Dùng `BigInteger` để tránh tràn khi cộng và nhân trên các giá trị lớn.

## 40. Thiết kế kiểu trung gian trước khi viết pipeline

Ta dùng các kiểu:

~~~text
Cart
  -> Subtotal(cartId, cents)

PricingPolicy(discountBps, taxBps)

Subtotal × PricingPolicy
  -> Quote
~~~

Ba cách xử lý:

**A — Cố định chính sách cho batch:**

~~~text
Cart -- subtotal --> Subtotal -- bindRight(price,policy) --> Quote
~~~

**B — Mỗi request có policy riêng:**

~~~text
PricingRequest(cart,policy)
   |                    |
   +-- cart -> subtotal-+
   +-- policy ----------+--> price --> Quote
~~~

**C — API nhận hai giá trị:**

~~~text
price(Subtotal, PricingPolicy) -> Quote
~~~

Cả ba có thể sử dụng **cùng một phép tính miền** `price(Subtotal,PricingPolicy)`. Không nên viết lại công thức giảm giá/thuế ở ba nơi rồi để chúng diverge theo thời gian.

## 41. Mã Java 17 hoàn chỉnh: MultiArgumentCompositionLab

Đây là **một lớp độc lập**, có thể đặt trong `MultiArgumentCompositionLab.java` để tự chạy với Java 17+. Hàm chính `price` nhận **hai tham số**. Các adapter ở trên biến nó thành nhiều hình thức hợp thành khác nhau mà vẫn dùng chung một công thức.

~~~java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class MultiArgumentCompositionLab {
    private MultiArgumentCompositionLab() {}

    private static final BigInteger BASIS =
        BigInteger.valueOf(10_000L);

    record OrderLine(String sku, long unitCents, int quantity) {
        OrderLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }
    }

    record Cart(String id, List<OrderLine> lines) {
        Cart {
            Objects.requireNonNull(id, "id");
            if (id.isBlank()) {
                throw new IllegalArgumentException("Blank cart id");
            }
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
        }
    }

    record PricingPolicy(int discountBps, int taxBps) {
        PricingPolicy {
            if (discountBps < 0 || discountBps > 10_000
                    || taxBps < 0 || taxBps > 10_000) {
                throw new IllegalArgumentException(
                    "Basis points must be in [0, 10000]"
                );
            }
        }
    }

    record Subtotal(String cartId, BigInteger cents) {
        Subtotal {
            Objects.requireNonNull(cartId, "cartId");
            Objects.requireNonNull(cents, "cents");
            if (cartId.isBlank() || cents.signum() < 0) {
                throw new IllegalArgumentException(
                    "Invalid subtotal"
                );
            }
        }
    }

    record Quote(
        String cartId,
        BigInteger subtotalCents,
        BigInteger discountCents,
        BigInteger taxCents,
        BigInteger totalCents
    ) {}

    record PricingRequest(Cart cart, PricingPolicy policy) {
        PricingRequest {
            Objects.requireNonNull(cart, "cart");
            Objects.requireNonNull(policy, "policy");
        }
    }

    static Subtotal subtotal(Cart cart) {
        Objects.requireNonNull(cart, "cart");
        BigInteger sum = cart.lines().stream()
            .map(line ->
                BigInteger.valueOf(line.unitCents())
                    .multiply(BigInteger.valueOf(line.quantity()))
            )
            .reduce(BigInteger.ZERO, BigInteger::add);

        return new Subtotal(cart.id(), sum);
    }

    // Bản chất miền: cần đủ HAI tham số.
    static Quote price(Subtotal subtotal, PricingPolicy policy) {
        Objects.requireNonNull(subtotal, "subtotal");
        Objects.requireNonNull(policy, "policy");

        BigInteger discount = subtotal.cents()
            .multiply(BigInteger.valueOf(policy.discountBps()))
            .divide(BASIS);

        BigInteger discounted = subtotal.cents()
            .subtract(discount);

        BigInteger tax = discounted
            .multiply(BigInteger.valueOf(policy.taxBps()))
            .divide(BASIS);

        BigInteger total = discounted.add(tax);

        return new Quote(
            subtotal.cartId(),
            subtotal.cents(),
            discount,
            tax,
            total
        );
    }

    static <A, B, R> Function<A, R> bindRight(
        BiFunction<? super A, ? super B, ? extends R> fn,
        B right
    ) {
        Objects.requireNonNull(fn, "fn");
        return left -> fn.apply(left, right);
    }

    static <A, B, R> Function<B, R> bindLeft(
        BiFunction<? super A, ? super B, ? extends R> fn,
        A left
    ) {
        Objects.requireNonNull(fn, "fn");
        return right -> fn.apply(left, right);
    }

    static <A, B, R> Function<A, Function<B, R>> curry(
        BiFunction<? super A, ? super B, ? extends R> fn
    ) {
        Objects.requireNonNull(fn, "fn");
        return a -> b -> fn.apply(a, b);
    }

    static <X, A, B, R> Function<X, R> fanout(
        Function<? super X, ? extends A> first,
        Function<? super X, ? extends B> second,
        BiFunction<? super A, ? super B, ? extends R> merge
    ) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");
        Objects.requireNonNull(merge, "merge");

        return input -> merge.apply(
            first.apply(input),
            second.apply(input)
        );
    }

    // Policy được bind đúng một lần cho cả batch.
    static Function<Cart, Quote> forPolicy(
        PricingPolicy policy
    ) {
        Objects.requireNonNull(policy, "policy");
        Function<Cart, Subtotal> first =
            MultiArgumentCompositionLab::subtotal;

        BiFunction<Subtotal, PricingPolicy, Quote> pricing =
            MultiArgumentCompositionLab::price;

        Function<Subtotal, Quote> second =
            bindRight(pricing, policy);

        return first.andThen(second);
    }

    // Mỗi request mang policy riêng, không bind một policy global.
    static Function<PricingRequest, Quote> perRequest() {
        return fanout(
            (PricingRequest req) -> subtotal(req.cart()),
            PricingRequest::policy,
            MultiArgumentCompositionLab::price
        );
    }

    static void assertEqual(Object expected,
                            Object actual, String context) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                context + ": expected=" + expected
                + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        Cart firstCart = new Cart(
            "C-1",
            List.of(
                new OrderLine("A", 250L, 2),
                new OrderLine("B", 100L, 1)
            )
        );

        Cart secondCart = new Cart(
            "C-2",
            List.of(new OrderLine("C", 1_000L, 2))
        );

        PricingPolicy policy = new PricingPolicy(1_000, 500);

        // Cách A: partial application + andThen.
        Function<Cart, Quote> campaign = forPolicy(policy);
        List<Quote> batch = List.of(firstCart, secondCart)
            .stream()
            .map(campaign)
            .toList();

        // Cách B: fan-out vì mỗi request có policy riêng.
        Function<PricingRequest, Quote> byRequest =
            perRequest();
        Quote fromRequest = byRequest.apply(
            new PricingRequest(firstCart, policy)
        );

        // Cách C: gọi trực tiếp method hai tham số.
        Quote direct = price(subtotal(firstCart), policy);

        assertEqual(direct, campaign.apply(firstCart), "bound");
        assertEqual(direct, fromRequest, "fanout");

        // Cách D: đổi thứ tự tham số để curry theo policy trước.
        BiFunction<PricingPolicy, Subtotal, Quote> policyFirst =
            (p, amount) -> price(amount, p);

        Function<Subtotal, Quote> curried =
            curry(policyFirst).apply(policy);
        assertEqual(
            direct,
            curried.apply(subtotal(firstCart)),
            "curried"
        );

        assertEqual(
            BigInteger.valueOf(600),
            batch.get(0).subtotalCents(),
            "subtotal"
        );
        assertEqual(
            BigInteger.valueOf(60),
            batch.get(0).discountCents(),
            "discount"
        );
        assertEqual(
            BigInteger.valueOf(27),
            batch.get(0).taxCents(),
            "tax"
        );
        assertEqual(
            BigInteger.valueOf(567),
            batch.get(0).totalCents(),
            "total"
        );

        batch.forEach(System.out::println);
        System.out.println("All composition checks passed");
    }
}
~~~

### Điều gì làm ví dụ này đáng tin cậy?

1. `price(Subtotal,PricingPolicy)` là **nguồn chân lý của công thức**.
2. `forPolicy` bind policy đúng vị trí (bên phải), rồi hợp thành bằng `andThen`.
3. `perRequest` lấy cả subtotal và policy từ **cùng request** bằng `fanout`.
4. `curry` dùng `policyFirst` để cố định policy ở **bước đầu**.
5. `Cart` và `OrderLine` không làm lộ list mutable, vì `Cart` gọi `List.copyOf`; phần tử là record chỉ có dữ liệu bất biến.
6. `BigInteger` giúp phép cộng/nhân giá tiền tránh tràn `long`; việc chia có **quy tắc làm tròn cụ thể**.
7. `assertEqual` so theo **giá trị record**; không dùng identity của lambda.

**Giới hạn:** `Quote` không được thiết kế làm API tiền tệ production; các quy tắc thuế, làm tròn, loại tiền, giá trị âm và giá ưu đãi là đặc tả minh họa. Bài không giả định mọi policy trên thế giới nằm trong 0–100%.

## 42. Kết quả mong đợi của chương trình

Với `PricingPolicy(1_000,500)`, tức là giảm 10% và thuế 5%:

~~~text
Quote[cartId=C-1, subtotalCents=600,
      discountCents=60, taxCents=27, totalCents=567]

Quote[cartId=C-2, subtotalCents=2000,
      discountCents=200, taxCents=90, totalCents=1890]

All composition checks passed
~~~

Mã thực tế của `record.toString()` có thể hiển thị mỗi `Quote` trên **một dòng**; ví dụ xuống dòng để dễ đối chiếu từng trường.

Hai kết quả quan trọng:

- Với C-1: `600 - 60 + 27 = 567`.
- Với C-2: `2000 - 200 + 90 = 1890`.

Người học nên tự tính tay hai ví dụ trước khi tin kết quả do chương trình in ra. Nếu cả bốn adapter gọi chung một hàm `price` sai công thức, chúng vẫn có thể **đồng ý với nhau nhưng cùng sai nghiệp vụ**. Test kết quả mong đợi độc lập là cần thiết.

## 43. Kiểm các luật bindLeft và bindRight

Đặt phương thức dưới đây **trong `MultiArgumentCompositionLab`**:

~~~java
static void testBindingLaws() {
    BiFunction<Integer, Integer, Integer> subtract =
        (a, b) -> a - b;

    for (int a = -100; a <= 100; a++) {
        for (int b = -100; b <= 100; b++) {
            int expected = subtract.apply(a, b);

            int fromLeft = bindLeft(subtract, a).apply(b);
            int fromRight = bindRight(subtract, b).apply(a);

            assertEqual(expected, fromLeft, "bindLeft");
            assertEqual(expected, fromRight, "bindRight");
        }
    }
}
~~~

Chọn phép **trừ** thay vì cộng để test không che lỗi đảo đối số. Với phép cộng, hai adapter bind sai phía đôi lúc vẫn cho kết quả giống nhau vì phép cộng giao hoán.

### Kiểm đặc biệt số học

Phép trừ `int` Java có thể tràn, nhưng với miền `[-100,100]` trong test, phép trừ ở khoảng `[-200,200]` nên không tràn. Với bài toán tổng quát hơn, cần định nghĩa chính sách overflow phù hợp và sinh dữ liệu biên.

## 44. Kiểm luật curry/uncurry

~~~java
static void testCurryUncurry() {
    BiFunction<String, Integer, String> repeat =
        (text, times) -> text.repeat(times);

    Function<String, Function<Integer, String>> curried =
        curry(repeat);

    for (String text : List.of("", "A", "Việt")) {
        for (int count = 0; count <= 6; count++) {
            String expected = repeat.apply(text, count);
            String actual = curried.apply(text).apply(count);
            assertEqual(expected, actual, "curry law");
        }
    }
}
~~~

Để kiểm **uncurry**, dùng adapter đã định nghĩa:

~~~java
static <A, B, R> BiFunction<A, B, R> uncurry(
    Function<A, Function<B, R>> function
) {
    return (a, b) -> function.apply(a).apply(b);
}

static void testUncurry() {
    BiFunction<String, Integer, String> repeat =
        String::repeat;

    BiFunction<String, Integer, String> restored =
        uncurry(curry(repeat));

    assertEqual(
        repeat.apply("ab", 3),
        restored.apply("ab", 3),
        "uncurry(curry)"
    );
}
~~~

Trong ví dụ, `String::repeat` là **unbound instance method reference** nhận receiver `String` và đối số `int`, phù hợp `BiFunction<String,Integer,String>` nhờ boxing/unboxing.

**Miền hợp lệ:** `String.repeat` yêu cầu số lần lặp không âm; nếu test với giá trị âm, cả hai cách đều có thể ném exception thay vì trả String. Đừng viết property «luôn trả String» ngoài miền hợp đồng.

## 45. Kiểm fan-out trên cùng một input

Đặt trong `MultiArgumentCompositionLab`:

~~~java
static void testFanout() {
    Function<String, String> formatter =
        fanout(
            text -> text.trim(),
            String::length,
            (normalized, rawLength) ->
                normalized + " (rawLength=" + rawLength + ")"
        );

    assertEqual(
        "A (rawLength=3)",
        formatter.apply(" A "),
        "fanout source"
    );
}
~~~

Lưu ý **chủ đích của test**: nhánh thứ nhất trả độ dài sau khi trim, nhưng nhánh thứ hai trả **độ dài chuỗi gốc**. Một pipeline sai như:

~~~java
// KHÔNG THỂ coi hai nhánh là nối tiếp:
// trim.andThen(String::length)
~~~

chỉ tạo được độ dài chuỗi đã trim (1) và **mất thông tin raw length (3)**.

### Kiểm số lần gọi khi cần hợp đồng tường minh

~~~java
static void testFanoutCalls() {
    java.util.concurrent.atomic.AtomicInteger firstCalls =
        new java.util.concurrent.atomic.AtomicInteger();
    java.util.concurrent.atomic.AtomicInteger secondCalls =
        new java.util.concurrent.atomic.AtomicInteger();

    Function<Integer, Integer> both =
        fanout(
            x -> {
                firstCalls.incrementAndGet();
                return x + 1;
            },
            x -> {
                secondCalls.incrementAndGet();
                return x * 2;
            },
            Integer::sum
        );

    assertEqual(16, both.apply(5), "fanout value");
    assertEqual(1, firstCalls.get(), "first calls");
    assertEqual(1, secondCalls.get(), "second calls");
}
~~~

Ở đây counter mutable chỉ được dùng **trong test** để quan sát số lần gọi của adapter `fanout` do chính ta triển khai. Đừng suy từ test này rằng **mọi** HOF hoặc mọi Stream luôn gọi callback một lần.

## 46. Kiểm trường hợp rỗng, một phần tử và lỗi dữ liệu

Đối với case study:

~~~java
static void testEmptyCart() {
    Cart cart = new Cart("E", List.of());
    PricingPolicy policy = new PricingPolicy(2_000, 500);

    Quote actual = forPolicy(policy).apply(cart);
    assertEqual(BigInteger.ZERO, actual.subtotalCents(),
        "empty subtotal");
    assertEqual(BigInteger.ZERO, actual.totalCents(),
        "empty total");
}

static void testNoDiscountAndFullDiscount() {
    Cart cart = new Cart(
        "X",
        List.of(new OrderLine("SKU", 100L, 1))
    );

    Quote zeroDiscount =
        forPolicy(new PricingPolicy(0, 500)).apply(cart);
    assertEqual(BigInteger.valueOf(105),
        zeroDiscount.totalCents(), "0% discount");

    Quote fullDiscount =
        forPolicy(new PricingPolicy(10_000, 500)).apply(cart);
    assertEqual(BigInteger.ZERO,
        fullDiscount.totalCents(), "100% discount");
}
~~~

Với 0% giảm giá, 100 cents chịu thuế 5% nên total 105. Với 100% giảm giá, số tiền sau giảm 0 nên thuế cũng 0.

Các test đầu vào không hợp lệ nên kiểm constructor từ chối:

- `OrderLine` có SKU rỗng.
- `unitCents` âm.
- `quantity <= 0`.
- `Cart` có ID trống hoặc list chứa null.
- `PricingPolicy` có basis points âm hoặc vượt 10.000.
- `PricingRequest` chứa cart hoặc policy null.

**Giới hạn test:** `Cart` là snapshot cấu trúc và `OrderLine` chứa giá trị bất biến; nếu thay bằng list của các DTO mutable, cần test nested aliasing bổ sung.

## 47. Property-based testing cho nhiều cách hợp thành

Trên các `Cart` và `PricingPolicy` hợp lệ, phát biểu:

\[
price(subtotal(cart),policy)
\equiv forPolicy(policy)(cart).
\]

Và:

\[
price(subtotal(cart),policy)
\equiv perRequest(PricingRequest(cart,policy)).
\]

Với phương thức `assertEqual`:

~~~java
static void verifyEquivalence(
    Cart cart,
    PricingPolicy policy
) {
    Quote expected = price(subtotal(cart), policy);

    assertEqual(expected,
        forPolicy(policy).apply(cart), "bound");

    assertEqual(expected,
        perRequest().apply(
            new PricingRequest(cart, policy)
        ), "per request");
}
~~~

**Generator hữu ích:** Giỏ rỗng, một hoặc nhiều dòng, số tiền 0, `Long.MAX_VALUE`, quantity lớn nhưng dương, discount 0/10.000, tax 0/10.000 và chính sách có giá trị ở sát ranh giới.

BigInteger ngăn tràn tổng/nhân; nhưng việc sinh số lượng dòng khổng lồ có thể quá tốn tài nguyên, nên cần giới hạn kích thước list.

### Test so hai adapter không đủ

Nếu cả `forPolicy` và `perRequest` gọi cùng một hàm `price` bị sai, chúng vẫn cho output giống nhau. Vì vậy hãy có **oracle riêng** từ những ví dụ tính tay, chẳng hạn `C-1` có total 567, `C-2` có 1890.

## 48. Đọc pipeline dài theo bảng kiểu

Khi debug một pipeline có hai tham số, hãy viết bảng:

| Stage | Input | Output | Dữ liệu còn thiếu |
|---|---|---|---|
| `subtotal` | `Cart` | `Subtotal` | Chưa có `PricingPolicy` |
| `bindRight(price,policy)` | `Subtotal` | `Quote` | Không, policy đã cố định |
| `forPolicy(policy)` | `Cart` | `Quote` | Không |
| `perRequest` | `PricingRequest` | `Quote` | Không, request chứa cả hai |
| `tupled(price)` | `Pair<Subtotal,Policy>` | `Quote` | Không |
| `fanout(cartFn,policyFn,price)` | `PricingRequest` | `Quote` | Hai nhánh cung cấp đủ |

Đặt tên biến intermediate:

~~~java
Function<Cart, Subtotal> getSubtotal =
    MultiArgumentCompositionLab::subtotal;

Function<Subtotal, Quote> applyPolicy =
    bindRight(MultiArgumentCompositionLab::price, policy);

Function<Cart, Quote> quoteCart =
    getSubtotal.andThen(applyPolicy);
~~~

Đoạn này dùng `policy` là biến `PricingPolicy` thuộc ngữ cảnh gọi và các method từ lớp case study. Khi IDE biết kiểu từng bước, lỗi generic/arity dễ đọc hơn nhiều so với một dòng lambda lồng nhau.

### Debug giá trị và debug luật là hai việc

- **Debug giá trị:** kiểm `Subtotal` là 600, discount là 60, tax là 27.
- **Debug luật:** kiểm `bindRight(price,p)(x)==price(x,p)` với nhiều input.
- **Debug hiệu ứng:** nếu callback đọc I/O, kiểm số lần gọi và trạng thái bên ngoài riêng.

## 49. Đánh đổi: partial application, curry, tuple, fan-out hay method thường?

| Hoàn cảnh | Thường nên chọn | Vì sao |
|---|---|---|
| Một policy dùng cho hàng nghìn bản ghi | `bindRight` hoặc function factory có tên | Tránh truyền lặp cùng policy |
| Hai tham số được cung cấp cùng nhau mỗi lần | Method nhiều tham số / `BiFunction` | Rõ ràng và trực tiếp |
| Mỗi request mang dữ liệu + policy | `record PricingRequest` | Bảo toàn quan hệ và provenance |
| Hai giá trị cùng được tính từ một input | `fanout` hoặc lambda rõ | Không làm mất input gốc |
| Hai collection độc lập đã căn theo index | `zipWith` với hợp đồng chiều dài | Ghép phần tử cùng vị trí |
| Hai nguồn có ID chung, thứ tự khác nhau | Join theo ID với validation | Zip theo index có thể sai dữ liệu |
| Thường xuyên áp dụng từng tham số theo giai đoạn | Currying | Dễ tạo function từng mức |
| Bắt đầu bằng logic nghiệp vụ nhỏ, gọi một lần | Method thường hoặc lambda đơn giản | Không cần abstraction thừa |
| Nhiều tham số có invariant chung | Record/value object | Compiler và constructor hỗ trợ mô hình |
| Lỗi nhiều nhánh hoặc I/O phức tạp | Functional core + imperative shell | Quản lý lỗi, tài nguyên và side effect |

**Một API đẹp không nhất thiết phải «đưa hết về Function».** Hàm nhiều tham số là lựa chọn hoàn toàn hợp lý khi nó diễn đạt trực tiếp hợp đồng nghiệp vụ.

## 50. Chi phí hiệu năng và tài nguyên

**Adapter function** thường chỉ là một lớp abstraction mỏng, nhưng không có bảo đảm rằng mọi trường hợp đều miễn phí:

- Tạo closure có thể cấp phát object giữ policy.
- Closure sống lâu có thể giữ cả object graph thông qua các reference capture.
- Nhiều lớp `andThen`/`compose` tạo thêm cấp gọi; JIT có thể inline nhưng không phải mọi trường hợp.
- Dùng `BiFunction<Integer,Integer,Integer>` có thể boxing/unboxing; `IntBinaryOperator` có thể hữu ích cho đường nóng.
- Tuple/record trung gian có thể tăng allocation, đôi khi JIT tối ưu được.
- Gọi DB hoặc đọc file bên trong callback làm chi phí I/O lấn át mọi tối ưu lambda.
- Materialize thêm `List` giữa Stream stages đổi bộ nhớ, số lượt duyệt và mức độ lazy.

### Cách đánh giá

Chọn **workload đại diện**, đo kết quả đúng trước, rồi dùng profiler/JMH để kiểm:

1. Thời gian trung bình và tail latency.
2. Throughput.
3. Allocation rate và live heap.
4. Số lần I/O và thời gian chờ I/O.
5. Số lượt callback được gọi khi có short-circuit/retry.

**Không đổi hợp đồng cho đúng thứ tự và lỗi chỉ để giảm một cấp gọi function** nếu chưa có bằng chứng hiệu năng đáng tin.

## 51. Những ngộ nhận và phản mẫu thường gặp

| Ngộ nhận/phản mẫu | Vì sao sai | Cách khắc phục |
|---|---|---|
| «Function.andThen nhận mọi loại hàm» | Nó chờ hàm có **một** tham số | Dùng adapter cho arity |
| «BiFunction không có andThen» | Nó có `andThen(Function<R,V>)` | Phân biệt biến đổi output với bổ sung input |
| «Chỉ cần cast BiFunction sang Function» | Hai interface không tương đương kiểu | Partial/curry/tuple |
| «Cứ bind tham số nào cũng được» | Vị trí tham số có nghĩa | Phân biệt bindLeft/bindRight |
| «Curry tự tính ra giá trị cuối» | Curry trả các hàm lồng nhau | Phải áp dụng đủ tham số |
| «Partial application chính là currying» | Một bên cố định giá trị, một bên đổi dạng kiểu | Tách hai khái niệm |
| «Hai nhánh có cùng input thì nối bằng andThen» | Output của nhánh đầu có thể không là input của nhánh sau | Fan-out |
| «Zip hai list bằng index luôn đúng» | Có thể mất alignment theo ID | Product type/join keyed |
| «Filter trước zip không ảnh hưởng» | Mất vị trí cặp tương ứng | Filter sau khi ghép đúng |
| «Pair<String,String> ngăn đảo ID» | Hai thành phần cùng kiểu | Wrapper/domain record |
| «Record có nghĩa dữ liệu sâu bất biến» | Field con có thể mutable | Defensive snapshot |
| «Closure capture policy nghĩa policy bất biến» | Có thể capture mutable alias | Snapshot value object |
| «Null bị bind sẽ tự được kiểm ngay» | Có thể lỗi muộn khi gọi callback | Validate tại factory nếu cần |
| «Curry giải quyết IOException» | Checked exception là trở ngại khác | Shell/typed error/checked interface |
| «Optional và Function nối luôn bằng andThen» | Ngữ cảnh Optional cần unwrap/flatMap | Thiết kế map/flatMap |
| «Fanout gọi callback bất kỳ thứ tự nào cũng được» | Effect/order/exception có thể khác | Hợp đồng rõ và pure callback |
| «Stream.map chắc chắn gọi mapper mọi lúc» | Intermediate lazy, có tối ưu | Không đặt side effect bắt buộc |
| «parallelStream tự đồng bộ mutable list được capture» | Có data race | Local accumulation/collect đúng |
| «Hai adapter ra cùng giá trị thì công thức đúng» | Có thể dùng chung một bug | Oracle tính tay độc lập |

## 52. Bài tập vận dụng

**Bài 1 — Nhận diện mismatch.** Cho `f:String->Integer` và `g:BiFunction<Integer,Integer,String>`. Vì sao `f.andThen(g)` không biên dịch? Thông tin nào đang thiếu?

**Bài 2 — BiFunction.andThen.** Với `add:BiFunction<Integer,Integer,Integer>` và `format:Function<Integer,String>`, viết một biểu thức hợp thành hợp lệ và xác định kiểu kết quả.

**Bài 3 — Bind bên phải.** Viết hàm `addFive:IntUnaryOperator` từ `IntBinaryOperator add` mà không tạo thêm dữ liệu mutable. Kiểm với input 7.

**Bài 4 — Bind bên trái.** Viết `subtractFrom100` từ phép trừ hai số. Với input 7, hàm phải trả bao nhiêu?

**Bài 5 — Thứ tự tham số.** Tại sao `bindLeft(divide,100)` và `bindRight(divide,100)` không tương đương? Nêu kết quả với input 5 và miền phép chia phù hợp.

**Bài 6 — Currying.** Viết kiểu Java của hàm nhận `BiFunction<A,B,R>` rồi trả `A -> (B -> R)`.

**Bài 7 — Uncurrying.** Viết lambda chuyển `Function<Integer,Function<Integer,Integer>>` thành `BiFunction<Integer,Integer,Integer>`.

**Bài 8 — Phân biệt khái niệm.** Giải thích ngắn sự khác nhau giữa **currying**, **partial application** và **composition**.

**Bài 9 — Ba tham số.** Java `java.util.function` có `TriFunction` chuẩn không? Nêu hai cách biểu diễn hàm nhận ba giá trị mà không dùng `Object[]`.

**Bài 10 — Tuple.** Viết `record Pair<A,B>` và adapter `tupled` biến `BiFunction<A,B,R>` thành `Function<Pair<A,B>,R>`.

**Bài 11 — Product type miền.** Khi nào nên dùng `PricingInput(Subtotal,Policy)` thay `Pair<Subtotal,Policy>`? Vì sao nó giúp bảo vệ thứ tự và ngữ nghĩa?

**Bài 12 — Fan-out.** Với `Person(name,age)`, tạo một `Function<Person,String>` cho đầu ra `"An (28)"` bằng cách dùng `Person::name`, `Person::age` và hàm gộp.

**Bài 13 — Zip.** Với `prices=[100,200,300]` và `counts=[2,1,4]`, tính kết quả `zipWith(prices,counts,(p,q)->p*q)` và nêu chính sách khi hai list khác độ dài.

**Bài 14 — Alignment.** Hai list có cùng chiều dài nhưng thứ tự SKU khác nhau. Tại sao zip theo index có thể sai? Đề xuất cấu trúc dữ liệu tránh lỗi.

**Bài 15 — Filter trước zip.** Nếu lọc bỏ quantity 0 trước khi zip, dữ liệu nào có thể bị mất? Nêu cách lọc an toàn.

**Bài 16 — Method reference.** Phân biệt `String::concat` và `"A"::concat` về số tham số trong functional interface phù hợp.

**Bài 17 — Generic.** Giải thích vì sao adapter `bindRight` có thể nhận `BiFunction<Number,Number,String>` mà trả `Function<Integer,CharSequence>`.

**Bài 18 — Primitive.** Khi nào nên chọn `IntBinaryOperator`/`IntUnaryOperator` thay cho `BiFunction<Integer,Integer,Integer>`/`Function<Integer,Integer>`?

**Bài 19 — Closure mutable.** Một callback bind `MutableRate` có thể trả hai giá khác nhau cho cùng `cents` như thế nào? Nên sửa gì nếu toàn batch phải dùng cùng rate?

**Bài 20 — Lifetime của policy.** Nếu mức thuế có thể khác nhau theo từng đơn, có nên bind một policy cho toàn bộ batch không? Hãy chọn cách truyền tham số phù hợp.

**Bài 21 — Null.** Một `bindRight` được tạo với null policy rồi chỉ thất bại khi `apply` ở nơi khác. Cách nào phát hiện lỗi sớm và làm hợp đồng rõ hơn?

**Bài 22 — Checked exception.** Vì sao curry một `BiFunction` thông thường không tự giải quyết lỗi `IOException` khi callback đọc file? Đưa ra hai chiến lược hợp lệ.

**Bài 23 — Optional.** Sau `parse:String->Optional<Integer>`, hàm kiểm cần `(Integer,minimum)->Optional<Integer>`. Những adapter/toán tử nào lần lượt giải quyết **arity** và **ngữ cảnh Optional**?

**Bài 24 — Lỗi độc lập.** Hai tham số cùng cần parse và đều sai. Vì sao một chuỗi `flatMap` thường chỉ trả lỗi đầu tiên? Nếu cần báo cả hai lỗi, nên chọn mô hình nào?

**Bài 25 — Thứ tự đánh giá.** `fanout(f,g,h)` gọi `f` trước hay `g` trước theo implementation trong bài? Nếu `f` ném exception thì `g` có chạy không?

**Bài 26 — Lazy evaluation.** Vì sao lời gọi `Stream.map(boundRule).count()` không thể được dùng làm bằng chứng `boundRule` đã thực thi với mọi phần tử?

**Bài 27 — Song song.** Một callback giữ reference tới `ArrayList` và gọi `add` trên đó. Đưa callback vào `parallelStream().map(...)` có rủi ro gì? Thay thế nào?

**Bài 28 — Tính tay báo giá.** Giỏ có hai dòng: 250 cents × 2 và 100 cents × 1. Giảm 10%, thuế 5% trên tiền sau giảm. Tính subtotal/discount/tax/total.

**Bài 29 — So hai hình thức truyền policy.** Nêu chữ ký phù hợp cho (A) một policy dùng chung 1.000 cart và (B) một policy đi kèm từng cart. Vì sao không nên viết hai công thức giá?

**Bài 30 — Luật tương đương.** Với cùng `cart`, `policy`, phát biểu property so `price(subtotal(cart),policy)`, `forPolicy(policy).apply(cart)` và `perRequest().apply(request)`.

**Bài 31 — Tràn số và làm tròn.** Vì sao case study dùng `BigInteger` và hai lần `divide(10_000)`? Điều gì phải đổi nếu chính sách thuế yêu cầu làm tròn HALF_UP?

**Bài 32 — Quyết định kiến trúc.** Một API nhận bảy tham số cùng kiểu `String`, gọi mỗi tháng một lần, chỉ có một nơi sử dụng. Có nên curry bảy tầng không? Đề xuất cách dễ đọc và kiểm thử hơn, kèm các phép đo nếu tối ưu.

### Gợi ý đáp án

1. `Function.andThen` chờ một hàm nhận **một Integer**; `BiFunction` cần **hai**. Thiếu giá trị Integer thứ hai hoặc một quy tắc tạo nó.
2. `add.andThen(format)` có kiểu `BiFunction<Integer,Integer,String>`; ví dụ `apply(3,4)` cho chuỗi mô tả tổng 7.
3. `IntUnaryOperator addFive = x -> add.applyAsInt(x,5);`, với input 7 cho 12.
4. `bindLeft(subtract,100)` nhận `7` và trả `93`.
5. Nếu `divide(a,b)=a/b` với b khác 0: `bindLeft(divide,100)(5)=20`, còn `bindRight(divide,100)(5)=0` với phép chia nguyên Java. Đổi vị trí tạo phép tính khác.
6. `<A,B,R> Function<A,Function<B,R>> curry(BiFunction<? super A,? super B,? extends R> op)` và thân `a -> b -> op.apply(a,b)`.
7. `BiFunction<Integer,Integer,Integer> uncurried = (a,b) -> curried.apply(a).apply(b);`.
8. **Curry** đổi kiểu thành chuỗi hàm một tham số; **partial application** cố định một số đối số thành một hàm mới; **composition** nối output của hàm trước vào input hàm sau.
9. Java 17 không có `TriFunction` trong `java.util.function`. Có thể tự định nghĩa interface ba tham số, dùng nested `Function<A,Function<B,Function<C,R>>>`, hoặc dùng record đầu vào có tên.
10. `record Pair<A,B>(A first,B second){}`; `tupled(op)` trả `pair -> op.apply(pair.first(),pair.second())`.
11. Khi hai giá trị đi cùng nhau và có nghĩa nghiệp vụ, record có field `subtotal`/`policy` giúp đọc rõ và đặt validation; cặp generic không tự diễn đạt vai trò và invariant.
12. `fanout(Person::name,Person::age,(name,age)->name+" ("+age+")")`.
13. `[200,200,1200]`. Adapter trong bài yêu cầu độ dài hai list bằng nhau, nếu không ném `IllegalArgumentException`; không tự cắt ngắn im lặng.
14. Index không đại diện cho ID. Dùng `OrderLine(sku,price,quantity)` hoặc join keyed by SKU/ID có validation quan hệ.
15. Mất vị trí tương ứng với price/SKU. Ghép thành line đúng trước rồi filter toàn bộ `Line`.
16. `String::concat` là unbound reference phù hợp `BiFunction<String,String,String>`; `"A"::concat` đã bound receiver nên phù hợp `Function<String,String>`.
17. `? super Integer` có thể nhận `Number`, còn `? extends CharSequence` có thể trả `String`. Wildcard cho phép nhận kiểu rộng và trả kiểu hẹp.
18. Khi workload số học lớn và boxing gây chi phí đáng kể; cần benchmark thực tế, vì JIT có thể loại bỏ một phần boxing trong nhiều trường hợp.
19. Callback capture reference tới mutable rate; nơi khác sửa `basisPoints` rồi callback đọc giá trị mới. Chụp `Rate` bất biến trước khi tạo callback, hoặc truyền policy minh bạch mỗi lần nếu policy phải đổi.
20. Không nên bind chung. Dùng `PricingRequest(cart,policy)` cho từng request hoặc `fanout` từ dữ liệu request, với chính sách snapshot đúng thời điểm.
21. Kiểm `Objects.requireNonNull(policy,"policy")` ở factory/constructor khi null không hợp lệ. Nếu thiếu policy là trường hợp nghiệp vụ, dùng kiểu vắng mặt hoặc lỗi có nhãn.
22. `Function.apply`/`BiFunction.apply` không khai báo checked `IOException`; curry chỉ đổi hình dạng tham số. Xử lý I/O tại shell, dùng checked functional interface hoặc trả `Result`.
23. `bindRight` cố định `minimum`, tạo `Function<Integer,Optional<Integer>>`; `Optional.flatMap` nối với kết quả parse đang nằm trong `Optional`.
24. `flatMap` dừng khi bước đầu thất bại, nên bước parse sau có thể không được gọi. Muốn gom lỗi độc lập, dùng `Validation` tích lũy lỗi hoặc gọi cả hai phép parse, rồi gộp danh sách lỗi một cách tường minh.
25. Implementation `fanout` đánh giá `first.apply(input)` trước `second.apply(input)` (Java left-to-right). Nếu first ném, second không được gọi.
26. `Stream.map` lazy; terminal `count` có thể tận dụng kích thước nguồn mà không gọi mapper. Hiệu ứng bắt buộc không đặt ở map/peek.
27. Data race và mất phần tử/đổi thứ tự do mutable `ArrayList` chia sẻ. Dùng mapper thuần và `collect`/`toList` đúng hợp đồng hoặc điều phối side effect riêng.
28. `subtotal=600`, `discount=60`, `after=540`, `tax=27`, `total=567` cents.
29. A: `Function<Cart,Quote> forPolicy(PricingPolicy policy)`, pipeline map nhiều cart. B: `Function<PricingRequest,Quote> perRequest()`. Cả hai gọi cùng `price(Subtotal,Policy)`.
30. Với input hợp lệ: cả ba `Quote` phải bằng nhau theo `record.equals`. Kiểm thêm oracle giá trị tính tay vì cùng dùng chung `price`.
31. `BigInteger` tránh tràn cộng/nhân; `divide` hiện mô hình làm tròn xuống cho giá trị không âm ở mỗi bước theo cents. Nếu yêu cầu HALF_UP, dùng phép chia với rounding rõ (ví dụ `BigDecimal.setScale`/`divide` hoặc quotient/remainder để làm tròn số nguyên), nhất quán tại từng bước.
32. Không nhất thiết. Dùng một `record Request` có field tên rõ và validation, method trực tiếp hoặc dịch vụ miền chuyên biệt. Chỉ tối ưu sau khi đo throughput, allocation, latency và kiểm contract; bảy tầng closure sẽ tăng tải nhận thức.

## 53. Checklist khi hợp thành hàm nhiều tham số

1. **Kiểu:** Đã viết rõ `A -> B` và `(B,C) -> R` chưa?
2. **Arity:** Đã phân biệt số tham số của hai hàm?
3. **BiFunction.andThen:** Có hiểu nó biến đổi **output**, không tự cung cấp **input thứ hai**?
4. **Nguồn dữ liệu:** Đối số còn thiếu từ hằng số, request, cùng input hay I/O?
5. **Bind:** Cần cố định tham số trái hay phải?
6. **Vị trí:** Phép trừ/chia/nối chuỗi có bị đảo thứ tự đối số?
7. **Currying:** Có thực sự cần áp dụng từng tham số theo nhiều giai đoạn?
8. **Uncurrying:** API đích muốn nhận `BiFunction` hay nested `Function`?
9. **Product type:** Một `record` có field tên rõ có dễ đọc hơn `Pair`?
10. **Fan-out:** Hai nhánh có nhận **cùng input ban đầu**?
11. **Zip:** Hai nguồn có đúng alignment và chiều dài không?
12. **Filter:** Có làm mất mapping giữa hai danh sách trước khi zip không?
13. **Domain types:** Hai tham số cùng kiểu primitive/String nhưng khác ý nghĩa?
14. **Generic:** Wildcards `super`/`extends` có đúng hướng dữ liệu?
15. **Method reference:** Bound/unbound receiver có làm thay đổi arity?
16. **Overload:** Target type có đủ rõ để Java suy phương thức?
17. **Closure:** Policy được capture có bất biến và đúng lifetime?
18. **Null:** Có validate tiền điều kiện sớm ở factory không?
19. **Checked exception:** Có cần interface `throws` hoặc kiểu lỗi tường minh?
20. **Optional/Result:** Đã giải quyết ngữ cảnh kết quả bằng map/flatMap, không chỉ arity?
21. **Error accumulation:** Cần lỗi đầu tiên hay mọi lỗi độc lập?
22. **Evaluation:** Thứ tự gọi các nhánh và short-circuit có rõ không?
23. **Laziness:** Có giả định `Stream.map` luôn chạy callback không?
24. **Concurrency:** Có state mutable chia sẻ qua closure trong parallel Stream?
25. **Source:** Có giữ immutable snapshot và không mutate input khi hợp thành?
26. **Tests:** Có test luật bind/curry/uncurry/fanout với input biên?
27. **Oracle:** Có kết quả nghiệp vụ tính độc lập, không chỉ so các adapter?
28. **Performance:** Boxing, allocation và retention có thực sự là vấn đề đo được?
29. **Readability:** Adapter có giảm độ khó đọc, hay biến method đơn giản thành generic lồng sâu?
30. **Thiết kế:** Có một phép tính miền chính làm nguồn chân lý cho mọi cách gọi?

## 54. Tổng kết

Đối với hai hàm một tham số \(f:A\to B\) và \(g:B\to C\), hợp thành trực tiếp bằng `andThen`/`compose` là tự nhiên vì **đầu ra của hàm trước đáp ứng toàn bộ đầu vào của hàm sau**. Khi bước sau cần nhiều tham số, chẳng hạn \(h:(B,C)\to R\), ta phải trả lời **giá trị `C` đến từ đâu**. Đây vừa là bài toán **kiểu hàm**, vừa là bài toán **thiết kế dữ liệu và dependency**.

Nếu một tham số cố định trong một phạm vi, **partial application** chuyển `BiFunction` thành `Function` để nối pipeline. Nếu cần áp dụng từng tham số theo từng giai đoạn, **currying** cho dạng `A -> (B -> R)` và **uncurrying** chuyển lại. Nếu nhiều giá trị luôn đi cùng nhau, một **record/product type** có thể rõ nghĩa hơn. Nếu cả hai giá trị được tính từ một nguồn, dùng **fan-out**; nếu từ hai nguồn độc lập, dùng **zip/join với hợp đồng alignment**. Những kỹ thuật này không thay thế lẫn nhau một cách máy móc.

Trong Java, `BiFunction.andThen` xử lý phần **output**, không giải quyết đối số còn thiếu. Việc kết nối đúng cú pháp cũng chưa đủ: cần giữ **thứ tự tham số, domain invariants, lỗi, thời điểm đánh giá, tác dụng phụ, tính lười và ownership của closure**. Case study báo giá đã minh họa một phép tính hai tham số được dùng qua method trực tiếp, policy-bound function, fan-out request và currying mà vẫn dùng chung một công thức.

**Nguyên tắc thực hành:** mô hình đúng nguồn của mọi tham số trước; chọn adapter đơn giản nhất; giữ phép tính miền và dữ liệu bất biến ở lõi; đưa I/O vào biên có hợp đồng rõ; kiểm các luật tương đương cùng với oracle nghiệp vụ. Hợp thành tốt không phải là **buộc mọi hàm thành một tham số**, mà là **tạo một luồng biến đổi có thể đọc, kiểm chứng và không đánh mất ý nghĩa dữ liệu**.
