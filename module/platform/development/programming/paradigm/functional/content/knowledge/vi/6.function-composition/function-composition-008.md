# Đổi thứ tự tham số để thuận tiện chuyên biệt hóa và tái sử dụng

Trong một chương trình xử lý dữ liệu, ta thường áp dụng **cùng một quy tắc** lên nhiều giá trị: lọc danh sách theo một ngưỡng, chuẩn hóa nhiều chuỗi theo một cấu hình, tính giá cho nhiều sản phẩm với cùng tỷ lệ giảm giá, hoặc xác thực nhiều yêu cầu theo một chính sách. Hàm có hai tham số làm được việc đó, nhưng **thứ tự đặt tham số** ảnh hưởng lớn đến mức độ thuận tiện khi ta muốn tạo trước một hàm chuyên biệt rồi đưa nó vào `map`, `filter`, `reduce` hoặc một pipeline hợp thành.

Ví dụ, hai API sau mô tả cùng một quan hệ toán học:

```java
static boolean eligible(int minAge, int actualAge) {
    return actualAge >= minAge;
}

static boolean eligibleDataFirst(int actualAge, int minAge) {
    return actualAge >= minAge;
}
```

Khi gọi trực tiếp với đủ hai đối số, cả hai đều dễ hiểu nếu tên rõ ràng. Nhưng nếu cần **giữ trước ngưỡng 18** để tạo một `IntPredicate` dùng lại cho hàng nghìn độ tuổi, dạng `eligible(minAge, actualAge)` đặt cấu hình trước giúp tạo hàm chuyên biệt theo hướng trái sang phải. Dạng đặt dữ liệu trước vẫn có thể dùng được, nhưng đôi khi cần **đổi thứ tự tham số** (*flip*) hoặc một helper **gắn sẵn đối số thứ hai** (*bind second*) để đạt cùng cách hợp thành.

Đây là chủ đề của bài trong chương **Hợp thành hàm** của module **FUNCTIONAL_PROGRAMMING**. Tư duy lập trình hàm quan tâm đến **hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và khả năng suy luận về tác dụng phụ**. Đổi thứ tự tham số không phải mẹo đổi tên biến để code ngắn hơn; đó là cách **thiết kế API để tách chính sách khỏi dữ liệu và tạo ra các hàm có thể tái sử dụng**. Bài cũng làm rõ khi nào việc đổi thứ tự có thể thay đổi ý nghĩa, lỗi, thời điểm thực thi hoặc khả năng suy luận.

Các ví dụ chính sử dụng **Java 17** với `Function`, `BiFunction`, `Predicate` và các primitive functional interfaces; phần đối chiếu **TypeScript** giúp thấy rõ kiểu hàm curried và cách thiết kế API theo hướng *data-last*. Không cần thư viện lập trình hàm bên ngoài để hiểu hoặc chạy ví dụ. Những snippet ngắn giả định biến và helper đã được khai báo ở phần tương ứng; các chương trình độc lập có `public class` được nêu rõ tên file.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đổi thứ tự tham số**, **partial application**, **currying** và **function composition**.
2. Giải thích vì sao **cấu hình trước, dữ liệu sau** thường thuận tiện cho chuyên biệt hóa một hàm.
3. Viết và áp dụng `flip` cho `BiFunction<A,B,R>` trong Java với kiểu tham số không bị đảo nhầm.
4. Viết `bindFirst` và `bindSecond` để tạo `Function` từ một `BiFunction`.
5. Chuyển hàm hai đối số sang dạng curried `A -> (B -> R)` và hiểu cách đảo thứ tự của hàm curried.
6. Sử dụng `Function.compose` và `andThen` để lắp pipeline từ hàm đã chuyên biệt hóa.
7. Phân biệt API **data-first**, **data-last** và **dual API** dựa trên mục đích sử dụng.
8. Nhận ra các toán tử **không giao hoán**: đảo tham số không có nghĩa đảo kết quả hoặc đổi quy tắc.
9. Kiểm tra luật `flip(flip(f))` và tính tương đương của bind/curry bằng các phép kiểm thử.
10. Thiết kế nhà máy `Predicate`, transformer và validator dùng chung một cấu hình bất biến.
11. Giải thích vì sao **đổi thứ tự tham số không làm side effects biến mất**.
12. Phân tích thời điểm tạo closure, capture giá trị/tham chiếu, exception và thứ tự đánh giá biểu thức.
13. Hiểu những đánh đổi về đọc hiểu, generic types, allocation, caching và interface trong Java.
14. Hoàn thành một case study Java 17 về **chuyên biệt hóa chính sách định giá** có kiểm thử tính đúng.

## 1. Mô hình toán học: một hàm hai đầu vào có hai “vai trò”

Xét hàm:

\[
f : A \times B \to R.
\]

Hai đối số có thể cùng vai trò, nhưng trong API thực tế chúng thường có **vai trò không đối xứng**. Chẳng hạn:

- `A` là cấu hình, `B` là một bản ghi dữ liệu.
- `A` là ngưỡng tối thiểu, `B` là số cần kiểm tra.
- `A` là locale, `B` là chuỗi cần chuẩn hóa.
- `A` là quy tắc định giá, `B` là dòng hàng.

Ta muốn chọn trước một `a : A` rồi tạo:

\[
f_a : B \to R,\qquad f_a(b)=f(a,b).
\]

Đây là **chuyên biệt hóa** (*specialization*) bằng cách cố định một tham số. Kết quả không còn cần hai dữ kiện khi gọi: nó chỉ cần giá trị đang được xử lý.

```text
f(config, data) -> result
       |
  cố định config
       |
       v
  specialized(data) -> result
       |
       +-> dùng trong map
       +-> dùng trong filter
       +-> lắp vào pipeline
       +-> tái sử dụng cho nhiều data
```

### 1.1. Tại sao không chỉ gọi hàm đầy đủ mỗi lần?

Chúng ta hoàn toàn có thể viết:

```java
List<Integer> ages = List.of(16, 18, 21);
List<Integer> accepted = ages.stream()
    .filter(age -> eligible(18, age))
    .toList();
```

Nhưng trong một ứng dụng có nhiều pipeline dùng chung ngưỡng, việc tạo hàm chuyên biệt làm cho **chính sách trở thành một giá trị có tên**:

```java
import java.util.function.IntPredicate;

IntPredicate adult = age -> eligible(18, age);
```

Sau đó có thể đưa `adult` vào `filter`, điều kiện UI hoặc lớp điều phối mà không lặp lại số 18. Đây không nhất thiết là cải thiện về tốc độ; lợi ích chính là **một dependency cố định được biểu diễn trực tiếp bằng một hàm mới**.

### 1.2. “Chọn tham số trước” không buộc phải là tham số bên trái

Nếu API có thứ tự `f(data, config)`, ta vẫn có thể chuyên biệt hóa `config` bằng cách **gắn trước đối số thứ hai**. Đổi thứ tự tham số chỉ là một cách tổ chức để việc này thuận tiện hơn, đặc biệt trong những ngôn ngữ hoặc thư viện thường **curry tham số từ trái sang phải**.

### 1.3. Không nhầm “đầu vào” với “dữ liệu chạy trong pipeline”

Đối với toán học, cả `config` và `data` đều là đầu vào của hàm. Tên *data-last* là **quy ước API**: đặt giá trị thay đổi theo từng phần tử **ở vị trí cuối** để các tham số phía trước có thể được cố định khi tạo pipeline. Nó không có nghĩa config là hằng số toàn cục hay miễn cần đưa vào kiểm thử.

## 2. Bốn thao tác liên quan nhưng khác nhau

| Thao tác | Kiểu khái niệm | Điều thay đổi | Ví dụ |
| --- | --- | --- | --- |
| **Flip** | `(A,B)->R` thành `(B,A)->R` | **Thứ tự vị trí** của tham số | `flip(subtract)(2,10) = subtract(10,2)` |
| **Partial application** | Cố định một hoặc nhiều đối số | Giảm số đối số còn cần khi gọi | `greaterThan(18) -> age -> age > 18` |
| **Currying** | `(A,B)->R` thành `A->(B->R)` | Cách **chia nhiều tham số thành nhiều lần gọi** | `curry(f)(a)(b)` |
| **Composition** | `A->B` và `B->C` thành `A->C` | Nối **đầu ra của hàm trước** với **đầu vào hàm sau** | `parse.andThen(validate)` |

Các thao tác có thể dùng cùng nhau, nhưng không thay thế nhau:

```text
Hàm ban đầu:
    f(A, B) -> R

Flip:
    flipped(B, A) -> R

Curry:
    curried(A) -> (B -> R)

Bind first:
    bindFirst(f, a) -> (B -> R)

Bind second:
    bindSecond(f, b) -> (A -> R)

Composition:
    g : X -> A
    h : A -> R
    h ∘ g : X -> R
```

### 2.1. Một phép flip không tự tạo hàm một tham số

`flip(f)` vẫn là hàm **hai đối số**. Để dùng trong `map`/`filter` thường còn cần **partial application** để cố định config.

### 2.2. Currying không mặc nhiên đổi thứ tự tham số

`curry(f)(a)(b)` vẫn truyền `a` vào **vị trí thứ nhất** của `f`, `b` vào **vị trí thứ hai**. Nếu muốn gọi `b` trước, cần **đảo trước hoặc sau khi curry** theo kiểu phù hợp.

### 2.3. Composition không phải phép gọi nhiều đối số

`f.andThen(g)` chỉ hợp lệ nếu đầu ra của `f` phù hợp với đầu vào `g`. Nó không tự chọn cách đưa một config vào `f`. Chúng ta thường **chuyên biệt hóa hàm nhiều tham số trước**, rồi **hợp thành các hàm một tham số**.

## 3. Java: `flip` cho `BiFunction`

Java `BiFunction<A,B,R>` biểu diễn một hàm nhận hai đối số theo thứ tự `A` rồi `B`:

```java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> subtract =
    (left, right) -> left - right;

System.out.println(subtract.apply(10, 3)); // 7
```

Helper `flip` sẽ tạo ra một hàm **nhận hai đối số theo thứ tự ngược** nhưng gọi lại hàm gốc đúng vị trí:

```java
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> BiFunction<B, A, R> flip(
    BiFunction<A, B, R> function
) {
    Objects.requireNonNull(function, "function");
    return (b, a) -> function.apply(a, b);
}
```

Chú ý chữ ký:

- Input của `function`: `A` trước, `B` sau.
- Input của hàm mới: `B` trước, `A` sau.
- Output: vẫn là `R`.
- Lambda `(b, a) -> function.apply(a, b)` **đưa lại từng giá trị đúng vị trí gốc**, không hoán đổi ý nghĩa trong nội bộ hàm gốc.

### 3.1. Ví dụ không giao hoán: phép trừ

```java
BiFunction<Integer, Integer, Integer> subtract =
    (left, right) -> left - right;

BiFunction<Integer, Integer, Integer> reversed =
    flip(subtract);

System.out.println(subtract.apply(10, 3)); // 7
System.out.println(reversed.apply(3, 10)); // 7
System.out.println(reversed.apply(10, 3)); // -7
```

Chúng ta phải **đưa tham số theo thứ tự đã đổi** vào `reversed`. Không được suy rằng `flip(subtract).apply(10,3)` vẫn bằng `subtract.apply(10,3)`; đó chỉ đúng tình cờ với một số phép giao hoán.

### 3.2. Ví dụ khác kiểu: thứ tự được compiler kiểm tra

```java
import java.util.function.BiFunction;

BiFunction<Integer, String, String> prefixN =
    (times, text) -> text.repeat(times);

BiFunction<String, Integer, String> textFirst =
    flip(prefixN);

System.out.println(prefixN.apply(3, "ha"));    // hahaha
System.out.println(textFirst.apply("ha", 3)); // hahaha
```

Khi `A` và `B` là hai kiểu khác nhau, compiler phát hiện được nhiều lỗi đưa nhầm vị trí. Khi cùng kiểu, như phép trừ hai `Integer`, **type checker không biết ý nghĩa “left” hay “right”**; cần tên biến rõ và test.

### 3.3. Luật đảo hai lần

Với một hàm hai đối số và giá trị `a`, `b`:

\[
\operatorname{flip}(\operatorname{flip}(f))(a,b)=f(a,b).
\]

Luật này mô tả **giá trị trả về và hành vi gọi hàm gốc sau khi đã nhận các đối số**. Nếu các **biểu thức tạo đối số** tự có side effect, đổi thứ tự các biểu thức ở call site có thể làm thay đổi hành vi trước khi `f` được gọi; xem mục 14.

## 4. Java: gắn trước đối số thứ nhất hoặc thứ hai

Không nhất thiết phải `flip` trước khi chuyên biệt hóa. Có thể viết hai helper:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<B, R> bindFirst(
    BiFunction<A, B, R> function,
    A fixedA
) {
    Objects.requireNonNull(function, "function");
    return b -> function.apply(fixedA, b);
}

static <A, B, R> Function<A, R> bindSecond(
    BiFunction<A, B, R> function,
    B fixedB
) {
    Objects.requireNonNull(function, "function");
    return a -> function.apply(a, fixedB);
}
```

### 4.1. Ví dụ: kiểm tra độ dài tối thiểu

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, String, Boolean> hasMinLength =
    (minimum, text) -> text.length() >= minimum;

Function<String, Boolean> lengthAtLeast8 =
    bindFirst(hasMinLength, 8);

System.out.println(lengthAtLeast8.apply("Functional")); // true
System.out.println(lengthAtLeast8.apply("Java"));       // false
```

Thứ tự `(minimum, text)` cho phép giữ trước **quy tắc** rồi áp dụng cho nhiều `text`. Nếu hàm ban đầu có dạng `(text, minimum)`, ta có thể `bindSecond` ngưỡng hoặc `flip` rồi `bindFirst`:

```java
BiFunction<String, Integer, Boolean> dataFirst =
    (text, minimum) -> text.length() >= minimum;

Function<String, Boolean> ruleA =
    bindSecond(dataFirst, 8);

Function<String, Boolean> ruleB =
    bindFirst(flip(dataFirst), 8);

System.out.println(ruleA.apply("Functional")); // true
System.out.println(ruleB.apply("Functional")); // true
```

### 4.2. Quan hệ hữu ích

Về giá trị cho các input tương ứng:

\[
\operatorname{bindSecond}(f,b)
=\operatorname{bindFirst}(\operatorname{flip}(f),b).
\]

Đây là lý do `flip` và partial application thường xuất hiện cùng nhau. Nhưng **không nhất thiết lúc nào cũng tạo thêm một wrapper bằng `flip`**: `bindSecond` trực tiếp có thể dễ đọc hơn trong Java.

### 4.3. Gắn một tham số không làm biến mất dependency

`bindFirst(f, config)` chỉ tạo ra một closure nhớ `config`. Nếu `config` là object mutable và nơi khác giữ alias để sửa nó, callback chuyên biệt có thể cho kết quả khác theo thời gian. Để có **quy tắc cố định**, hãy chuyên biệt hóa bằng **giá trị bất biến hoặc snapshot** phù hợp.

## 5. Currying và chuyên biệt hóa theo thứ tự từ trái sang phải

Currying chuyển:

\[
f : (A,B)\to R
\quad\longrightarrow\quad
\operatorname{curry}(f):A\to(B\to R).
\]

Ví dụ Java:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<A, Function<B, R>> curry(
    BiFunction<A, B, R> function
) {
    Objects.requireNonNull(function, "function");
    return a -> b -> function.apply(a, b);
}
```

### 5.1. Cố định config trước

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, String, Boolean> minimumLength =
    (min, text) -> text.length() >= min;

Function<Integer, Function<String, Boolean>> curried =
    curry(minimumLength);

Function<String, Boolean> minFive =
    curried.apply(5);

System.out.println(minFive.apply("Hello")); // true
System.out.println(minFive.apply("Hi"));    // false
```

Điểm mạnh: hàm chuyên biệt có kiểu `String -> Boolean` và có thể được đưa vào pipeline cần hàm một đối số.

### 5.2. Hàm đã curry nhưng đặt data trước

Nếu curry:

```java
BiFunction<String, Integer, Boolean> dataFirst =
    (text, min) -> text.length() >= min;

Function<String, Function<Integer, Boolean>> curriedDataFirst =
    curry(dataFirst);
```

thì `curriedDataFirst.apply("Hello")` cố định **chuỗi "Hello"**, để lại hàm `Integer -> Boolean`. Nó không phù hợp bằng cách trước nếu mục tiêu là cố định **một ngưỡng** rồi kiểm tra nhiều chuỗi.

Đổi thứ tự tham số giúp định hình **tham số nào được chuyên biệt hóa một cách tự nhiên**:

```java
Function<Integer, Function<String, Boolean>> configFirst =
    curry(flip(dataFirst));

Function<String, Boolean> minFive =
    configFirst.apply(5);
```

### 5.3. Currying không nhất thiết cải thiện API Java

Trong Java, `Function<A,Function<B,R>>` có thể dài, tạo thêm nesting `apply` và tăng số bước đọc code so với phương thức hai tham số. Nếu code chỉ gọi đầy đủ `f(a,b)`, giữ `BiFunction`/method nhiều tham số là lựa chọn hợp lý. Currying đáng giá khi **người gọi thực sự cần nhận hoặc tái sử dụng hàm sau khi cố định một phần tham số**.

## 6. TypeScript: biểu diễn thứ tự tham số và currying rõ bằng kiểu hàm

TypeScript cho phép viết hàm nhiều tham số, hàm curried và hàm bậc cao với cú pháp tương đối gọn. Vì vậy đây là môi trường dễ quan sát ưu điểm của **data-last**.

### 6.1. Hai dạng API tương đương khi gọi đủ tham số

```ts
type Article = {
  id: string;
  priceCents: number;
};

const pricedAtLeastDataFirst = (
  article: Article,
  minCents: number
): boolean => article.priceCents >= minCents;

const pricedAtLeastConfigFirst = (
  minCents: number,
  article: Article
): boolean => article.priceCents >= minCents;

const item: Article = { id: "A", priceCents: 1500 };
console.log(pricedAtLeastDataFirst(item, 1000)); // true
console.log(pricedAtLeastConfigFirst(1000, item)); // true
```

### 6.2. Curry hàm config-first để tái sử dụng

```ts
const pricedAtLeast = (minimum: number) =>
  (article: Article): boolean =>
    article.priceCents >= minimum;

const premium = pricedAtLeast(1000);

const products: Article[] = [
  { id: "A", priceCents: 1500 },
  { id: "B", priceCents: 700 },
  { id: "C", priceCents: 2500 },
];

const selected = products.filter(premium);
console.log(selected.map(x => x.id)); // ["A", "C"]
```

`premium` là một `(article: Article) => boolean` đã giữ **minimum = 1000**. Ta không cần tạo một lambda mới `article => pricedAtLeastConfigFirst(1000,article)` ở từng pipeline.

### 6.3. Generic `flip` cho hàm không curried

```ts
function flip<A, B, R>(
  function2: (a: A, b: B) => R
): (b: B, a: A) => R {
  return (b, a) => function2(a, b);
}

const dataFirst = (
  article: Article,
  minimum: number
) => article.priceCents >= minimum;

const configFirst = flip(dataFirst);
console.log(configFirst(1000, products[0])); // true
```

Kiểu trả về bảo đảm thứ tự tham số mới là `B, A`. Nếu hai đối số có kiểu khác nhau, TypeScript dễ phát hiện gọi nhầm vị trí; nếu cả hai đều là `number`, chỉ có tên biến, test và contract mới bảo vệ ngữ nghĩa.

### 6.4. Curry và bind trong TypeScript

```ts
function curry2<A, B, R>(
  function2: (a: A, b: B) => R
): (a: A) => (b: B) => R {
  return a => b => function2(a, b);
}

const configFirstCurried = curry2(flip(dataFirst));
const premiumAgain = configFirstCurried(1000);

console.log(premiumAgain(products[0])); // true
console.log(premiumAgain(products[1])); // false
```

### 6.5. Flip trực tiếp một hàm curried

Lúc này input của helper là **hàm trả về hàm**:

```ts
function flipCurried<A, B, R>(
  f: (a: A) => (b: B) => R
): (b: B) => (a: A) => R {
  return b => a => f(a)(b);
}

const subtract = (left: number) =>
  (right: number): number => left - right;

const fromRight = flipCurried(subtract);
console.log(subtract(10)(3));   // 7
console.log(fromRight(3)(10)); // 7
```

`flipCurried` **không có cùng kiểu đầu vào** với `flip` của hàm hai đối số; đừng lẫn `f(a)(b)` với `f(a,b)` khi tự thiết kế tiện ích.

## 7. Data-first, data-last và API hai dạng (*dual API*)

Không có luật ngôn ngữ nào bắt mọi hàm phải nhận config trước. Mục tiêu là chọn **thứ tự thuận tiện cho cách người dùng dự kiến gọi hàm**.

| Nhu cầu phổ biến | Dạng dễ sử dụng | Lý do |
| --- | --- | --- |
| Gọi trực tiếp với dữ liệu đang có | `evaluate(data, config)` hoặc `evaluate(config,data)` | Tên đủ rõ quan trọng hơn quy ước |
| Tạo bộ xử lý từ config một lần | `makeEvaluator(config) -> data -> result` | Chuyên biệt hóa rồi tái sử dụng |
| Lắp chuỗi nhiều phép biến đổi | `map(fixedTransform)`, `filter(fixedRule)` | Hàm còn lại nhận một giá trị |
| Tiếp cận theo quy ước data-last | `transform(config)(data)` | Config được đặt trước để curry |
| Giữ cả tiện gọi trực tiếp và tiện hợp thành | Direct method + factory hoặc overload | Người gọi chọn dạng phù hợp |

### 7.1. API data-first

```ts
function increaseByDataFirst(value: number, amount: number) {
  return value + amount;
}

console.log(increaseByDataFirst(10, 5)); // 15
```

Ưu điểm: **giá trị đang xử lý** xuất hiện ngay ở vị trí đầu, thuận tiện cho lời gọi trực tiếp và những thư viện hỗ trợ tự truyền dữ liệu ở vị trí ấy. Điểm hạn chế: với currying mặc định từ trái sang phải, việc cố định `amount` không phải bước đầu.

### 7.2. API data-last curried

```ts
const increaseBy = (amount: number) =>
  (value: number): number => value + amount;

const plusFive = increaseBy(5);
console.log([1, 2, 3].map(plusFive)); // [6, 7, 8]
```

Đây là dạng đặc biệt hữu ích khi các tham số phía trước đại diện **chính sách, cấu hình hoặc phép biến đổi**, và giá trị cuối đi qua pipeline.

### 7.3. API “hai lối vào”

Một thư viện có thể cung cấp cả gọi trực tiếp và factory:

```java
import java.util.function.IntUnaryOperator;

final class PriceMath {
    private PriceMath() {}

    static int increase(int value, int amount) {
        return Math.addExact(value, amount);
    }

    static IntUnaryOperator increaseBy(int amount) {
        return value -> increase(value, amount);
    }
}
```

`increase(value, amount)` rõ khi gọi một lần. `increaseBy(amount)` tạo hàm chuyên biệt thuận tiện cho pipeline. **Không bắt buộc đổi toàn bộ API về currying** nếu một factory nhỏ đã diễn đạt đúng ý định.

### 7.4. Đừng lạm dụng overload mơ hồ

Với Java, hai method có cùng tên và cùng kiểu tham số nhưng **đảo thứ tự ngữ nghĩa** sẽ không tạo được overload:

```java
// Hai chữ ký sau đều là (int, int), không thể tồn tại
// dưới cùng tên trong một class:
//
// int adjust(int amount, int base);
// int adjust(int base, int amount);
```

Java phân biệt overload theo **kiểu và thứ tự kiểu tham số**, không theo tên biến. Nếu cả hai vị trí cùng kiểu `int`, hãy dùng tên method rõ như `increaseBy`, `withMinimum` hoặc một domain value object.

### 7.5. Phân biệt API data-last với đảo thứ tự pipeline

Đặt dữ liệu cuối trong `transform(config)(data)` giúp chuyên biệt hóa config, **không có nghĩa tự động đảo trình tự các phép biến đổi**. Nếu một pipeline có `sanitize` rồi `parse`, việc đổi thứ tự thành `parse` rồi `sanitize` có thể không hợp lệ về kiểu hoặc làm đổi ngữ nghĩa.

## 8. Hợp thành sau khi chuyên biệt hóa

Khi cố định config, ta có hàm một đối số và có thể lắp chuỗi bằng `compose` hoặc `andThen`.

### 8.1. Ví dụ Java: chuẩn hóa, kiểm tra và gắn nhãn

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> normalize =
    raw -> raw.strip().toUpperCase(Locale.ROOT);

Function<String, Boolean> hasAtLeast3 =
    text -> text.length() >= 3;

Function<Boolean, String> label =
    ok -> ok ? "VALID" : "TOO_SHORT";

Function<String, String> pipeline = normalize
    .andThen(hasAtLeast3)
    .andThen(label);

System.out.println(pipeline.apply("  fp ")); // TOO_SHORT
System.out.println(pipeline.apply(" Java ")); // VALID
```

Đây là hợp thành:

\[
\operatorname{label}\circ
\operatorname{hasAtLeast3}\circ
\operatorname{normalize}.
\]

Mỗi bước có **một đầu vào và một đầu ra**; kiểu đầu ra bước trước phù hợp với kiểu đầu vào bước sau.

### 8.2. `compose` và `andThen` ngược chiều cách đọc

```java
import java.util.function.Function;

Function<Integer, Integer> doubleIt = x -> x * 2;
Function<Integer, Integer> addThree = x -> x + 3;

int a = doubleIt.andThen(addThree).apply(5); // 13
int b = doubleIt.compose(addThree).apply(5); // 16
```

`doubleIt.andThen(addThree)` gọi `doubleIt` trước, `addThree` sau. `doubleIt.compose(addThree)` gọi `addThree` trước, `doubleIt` sau. **Đây là đổi thứ tự các hàm trong pipeline**, khác với `flip` (đổi vị trí đối số của một hàm).

### 8.3. Ghép một factory config-first với pipeline

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, String, Boolean> minLength =
    (min, text) -> text.length() >= min;

Function<String, Boolean> rule = bindFirst(minLength, 5);

Function<String, String> normalize =
    String::strip;

Function<String, Boolean> validate =
    normalize.andThen(rule);

System.out.println(validate.apply(" Java ")); // false (4 ký tự)
System.out.println(validate.apply(" Kotlin ")); // true (6 ký tự)
```

Chuyên biệt hóa trả `Function<String,Boolean>`, giúp nối vào `Function<String,String>`. Nếu để `BiFunction<Integer,String,Boolean>` nguyên trạng, `andThen` có thể xử lý đầu ra của `BiFunction` nhưng **không tự biến nó thành `Function<String,Boolean>`**; ta vẫn phải cấp ngưỡng.

### 8.4. Kiểu đầu ra là điều kiện hợp thành

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Boolean> positive = value -> value > 0;

Function<String, Boolean> validPositive =
    parse.andThen(positive);

System.out.println(validPositive.apply("12")); // true
```

Nếu dùng một hàm `Function<LocalDate,Boolean>` thay `positive`, Java từ chối vì `Integer` không phải `LocalDate`. Đổi thứ tự tham số không thể giải quyết **mismatch kiểu của hai đầu nối**; cần bước chuyển kiểu có ý nghĩa.

## 9. Primitive functional interfaces: tránh boxing không cần thiết

Java `Function<Integer,Boolean>` và `BiFunction<Integer,Integer,Integer>` dùng **wrapper objects**. Với phép toán trên primitive, JDK còn cung cấp các giao diện phù hợp:

- `IntPredicate`: `int -> boolean`.
- `IntUnaryOperator`: `int -> int`.
- `IntBinaryOperator`: `(int,int) -> int`.
- `ToIntFunction<T>`: `T -> int`.
- `BiPredicate<A,B>`: `(A,B) -> boolean`.

### 9.1. Factory đơn giản có thể rõ hơn `BiFunction` tổng quát

```java
import java.util.function.IntPredicate;

static IntPredicate atLeast(int minimum) {
    return actual -> actual >= minimum;
}

IntPredicate adult = atLeast(18);
System.out.println(adult.test(21)); // true
```

Trong Java, việc **đặt config trước trong factory** thường đủ để chuyên biệt hóa. Không cần lúc nào cũng đi qua `BiFunction<Integer,Integer,Boolean>` rồi `curry`/`flip`.

### 9.2. Nếu dùng `IntBinaryOperator`, cần bảo toàn thứ tự toán hạng

```java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

static IntBinaryOperator flipInt(IntBinaryOperator f) {
    return (b, a) -> f.applyAsInt(a, b);
}

static IntUnaryOperator bindIntFirst(
    IntBinaryOperator f,
    int fixedFirst
) {
    return second -> f.applyAsInt(fixedFirst, second);
}

IntBinaryOperator subtract = (a, b) -> a - b;
IntUnaryOperator subtractFrom100 =
    bindIntFirst(subtract, 100);

System.out.println(subtractFrom100.applyAsInt(30)); // 70
```

Primitive interfaces giúp tránh boxing ở biên chức năng, nhưng **không bảo đảm mọi pipeline dùng chúng sẽ nhanh hơn một cách đáng kể**; JIT, dữ liệu và workload ảnh hưởng kết quả. Chọn kiểu rõ và benchmark nếu đây là đường nóng.

### 9.3. `BiPredicate` khi muốn binder trả đúng `Predicate`

```java
import java.util.Objects;
import java.util.function.BiPredicate;
import java.util.function.Predicate;

static <A, B> Predicate<B> fixFirst(
    BiPredicate<A, B> predicate,
    A first
) {
    Objects.requireNonNull(predicate, "predicate");
    return second -> predicate.test(first, second);
}
```

Ví dụ:

```java
BiPredicate<Integer, String> minLen =
    (minimum, value) -> value.length() >= minimum;

Predicate<String> longerThan7 = fixFirst(minLen, 8);

List<String> result = List.of("ab", "functional", "java")
    .stream()
    .filter(longerThan7)
    .toList();

System.out.println(result); // [functional]
```

`Predicate<String>` đi trực tiếp vào `Stream.filter`, không cần `Function<String,Boolean>` phải unbox kết quả.

## 10. Chọn thứ tự tham số theo **vai trò và vòng đời**

Một nguyên tắc hữu ích: khi các tham số thuộc hai nhóm có **tốc độ thay đổi khác nhau**, hãy xem xét gom những thứ **thay đổi ít hơn hoặc cần dùng chung** vào factory, để dữ liệu từng item đến sau.

```text
Policy (chọn một lần cho batch)
   |
   v
specialize(policy)
   |
   v
Function<Item, Output>
   |
   +---- item 1 ----> output 1
   +---- item 2 ----> output 2
   +---- item 3 ----> output 3
```

### 10.1. “Ổn định theo batch” khác “bất biến toàn hệ thống”

Một chính sách có thể thay đổi mỗi giờ, nhưng **phải giữ nguyên trong một báo giá**. Factory có thể lấy snapshot chính sách tại đầu batch. Request sau tạo factory mới với chính sách phiên bản mới. Data-last không đòi policy không đổi vĩnh viễn; nó khuyến khích **chọn rõ thời điểm policy được cố định**.

### 10.2. Ví dụ hàm cấu hình trước cho nhiều dòng

```java
record NormalizationRule(boolean trim, boolean upper) {}

static java.util.function.Function<String, String> normalizerFor(
    NormalizationRule rule
) {
    return input -> {
        String text = rule.trim() ? input.strip() : input;
        return rule.upper()
            ? text.toUpperCase(java.util.Locale.ROOT)
            : text;
    };
}
```

`NormalizationRule` là record chứa hai boolean, phù hợp làm giá trị cấu hình bất biến. Khi gọi `normalizerFor(rule)`, ta tạo một hàm dùng chung cho nhiều chuỗi. Sẽ hợp lý hơn việc truyền lặp lại hai cờ vào mỗi lần biến đổi, đặc biệt khi hàm phải được đưa vào `map`.

### 10.3. Thứ tự tham số không tự định nghĩa hiệu ứng

Nếu `rule` là một class mutable và lambda đọc field mỗi lần chạy, một factory config-first vẫn có thể là **live reader**. Đổi thứ tự từ `apply(data,rule)` sang `apply(rule,data)` không biến class ấy thành immutable snapshot. Khi cần tính thuần, phải kiểm soát **dữ liệu thực tế bị capture**.

## 11. Không giao hoán: đổi thứ tự tham số không phải hoán đổi vô hại

Nhiều phép toán **không giao hoán**, nghĩa là:

\[
f(a,b) \ne f(b,a)
\]

trong trường hợp tổng quát. `flip` không khẳng định chúng bằng nhau; nó tạo một **giao diện nhận đối số theo thứ tự khác**:

\[
\operatorname{flip}(f)(b,a)=f(a,b).
\]

### 11.1. Phép trừ và phép chia

```java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> subtract =
    (left, right) -> left - right;

System.out.println(subtract.apply(10, 2));       // 8
System.out.println(subtract.apply(2, 10));       // -8
System.out.println(flip(subtract).apply(2, 10)); // 8
```

Với phép chia, còn phải xét **chia cho 0**, chia nguyên và tràn trong trường hợp `Integer.MIN_VALUE / -1`. Đổi thứ tự làm thay đổi đối số nào là **số chia**, nên không thể nói một lời gọi flipped “tương đương” nếu không đưa đúng thứ tự đối số.

### 11.2. `startsWith` và `contains`

```java
import java.util.function.BiFunction;

BiFunction<String, String, Boolean> startsWith =
    (text, prefix) -> text.startsWith(prefix);

System.out.println(startsWith.apply("functional", "fun")); // true
System.out.println(startsWith.apply("fun", "functional")); // false

BiFunction<String, String, Boolean> prefixFirst =
    flip(startsWith);

System.out.println(prefixFirst.apply("fun", "functional")); // true
```

Đặt `prefix` trước rất hợp lý khi chuyên biệt hóa **một prefix dùng nhiều lần**:

```java
import java.util.function.Function;

Function<String, Boolean> beginsFun =
    bindFirst(prefixFirst, "fun");

System.out.println(beginsFun.apply("function")); // true
System.out.println(beginsFun.apply("compiler")); // false
```

### 11.3. So sánh và chiều quan hệ

```java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Boolean> greaterThan =
    (left, right) -> left > right;

System.out.println(greaterThan.apply(10, 3));        // true
System.out.println(flip(greaterThan).apply(3, 10)); // true
```

Trong code:

- `greaterThan(a,b)` có nghĩa `a > b`.
- `flip(greaterThan)(b,a)` cũng kiểm tra `a > b`.
- `flip(greaterThan)(a,b)` kiểm tra `b > a`.

Đó là ba biểu thức không được trộn lẫn.

### 11.4. `Comparator` đã có API thể hiện ý định đảo chiều

```java
import java.util.Comparator;

Comparator<Integer> ascending = Integer::compare;
Comparator<Integer> descending = ascending.reversed();

System.out.println(ascending.compare(2, 5) < 0);  // true
System.out.println(descending.compare(2, 5) > 0); // true
```

Về dấu so sánh, `Comparator.reversed()` diễn đạt mục tiêu rõ ràng hơn việc viết một `flip` tổng quát chỉ để đảo comparator. Một API chuyên biệt có tên hợp đồng rõ nên được ưu tiên khi sẵn có.

### 11.5. Luật đúng không bảo đảm hiệu năng giống nhau

`flip(flip(f))` cho cùng kết quả quan sát theo các input đã đối chiếu, nhưng hai wrapper có thể tạo thêm đối tượng hàm hoặc tác động đến JIT theo cách khác. Đây là **luật ngữ nghĩa của phép biến đổi hàm**, không phải bảo đảm tạo cùng bytecode hay cùng thời gian chạy.

## 12. Nếu hàm có ba tham số thì sao?

Thực tế, nhiều hàm nhận `locale`, `policy` và `data`. Với ba tham số, có **nhiều phép hoán vị**, không chỉ một `flip`.

```java
static String render(
    String locale,
    String style,
    String input
) {
    return "[" + locale + "/" + style + "] " + input;
}
```

Giả sử cần một renderer cho locale `"vi"` và style `"compact"`. Cách rõ nhất có thể là một factory:

```java
import java.util.function.Function;

static Function<String, String> rendererFor(
    String locale,
    String style
) {
    return input -> render(locale, style, input);
}

Function<String, String> compactVi =
    rendererFor("vi", "compact");

System.out.println(compactVi.apply("Hóa đơn"));
// [vi/compact] Hóa đơn
```

### 12.1. Gom cấu hình vào một value object

Khi số config tăng, một record có tên thường dễ bảo trì hơn một chuỗi `curry` nhiều tầng:

```java
import java.util.Objects;
import java.util.function.Function;

record RenderConfig(String locale, String style) {
    RenderConfig {
        Objects.requireNonNull(locale, "locale");
        Objects.requireNonNull(style, "style");
    }
}

static Function<String, String> forConfig(
    RenderConfig config
) {
    Objects.requireNonNull(config, "config");
    return input -> render(
        config.locale(), config.style(), input
    );
}
```

Hợp đồng giờ là:

\[
\operatorname{forConfig} : \mathrm{Config}
\to(\mathrm{Data}\to\mathrm{Result}).
\]

Nó biểu diễn rõ **tất cả dữ kiện cố định** bằng một giá trị bất biến, rồi mới nhận dữ liệu biến thiên. Hơn nữa, nếu thêm thuộc tính vào cấu hình, code gọi factory không phải đổi một loạt thứ tự đối số positional.

### 12.2. Đừng tạo một thư viện hoán vị nếu vấn đề chỉ là một API

Trong lý thuyết, có thể xây các helper `swap12`, `rotate`, `curry3` hoặc `partial3`. Nhưng số lượng tổ hợp và kiểu generic có thể nhanh chóng làm code khó hiểu. Với business API, **đặt tên factory theo mục đích** như `formatterFor(locale,style)` thường tốt hơn.

### 12.3. Một lỗi dễ bị che khi các tham số đều cùng kiểu

```java
static boolean between(
    int minimum,
    int maximum,
    int value
) {
    return value >= minimum && value <= maximum;
}
```

Cả ba đều `int`. Nếu vô tình gọi `between(value,minimum,maximum)`, code **vẫn biên dịch** nhưng ngữ nghĩa sai. Một loại domain:

```java
record IntRange(int minimum, int maximum) {
    IntRange {
        if (minimum > maximum) {
            throw new IllegalArgumentException("Invalid range");
        }
    }

    boolean contains(int value) {
        return value >= minimum && value <= maximum;
    }
}
```

giúp chuyên biệt hóa rõ bằng `new IntRange(10,20)::contains` mà không phải ghi nhớ vị trí của ba số. **API dễ hợp thành là API khiến vai trò của tham số rõ**, không nhất thiết là API có nhiều helper flip nhất.

## 13. Khi chuyển thành closure, cần xét giá trị hay tham chiếu được nắm giữ

Một ví dụ nguy hiểm khi config là object mutable:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntPredicate;

AtomicInteger minimum = new AtomicInteger(10);

IntPredicate live = value -> value >= minimum.get();

System.out.println(live.test(15)); // true
minimum.set(20);
System.out.println(live.test(15)); // false
```

`minimum` là một **tham chiếu không được gán lại**, nhưng state của `AtomicInteger` thay đổi. Hàm chuyên biệt `live` **không cố định ngưỡng theo giá trị**; nó chỉ cố định **đường truy cập tới nguồn ngưỡng**.

### 13.1. Tạo snapshot thật sự

```java
final int fixedMinimum = minimum.get();
IntPredicate fixed = value -> value >= fixedMinimum;

minimum.set(30);
System.out.println(fixed.test(15)); // false (giữ ngưỡng 20)
```

Vì `fixedMinimum` là primitive local, callback giữ **giá trị 20** đã đọc trước đó. Khi `minimum` thành 30, callback `fixed` vẫn so với 20.

### 13.2. Snapshot cấu trúc chưa chắc snapshot sâu

```java
import java.util.List;
import java.util.function.Function;

final class MutableRule {
    int minimum;

    MutableRule(int minimum) {
        this.minimum = minimum;
    }
}

List<MutableRule> rules = List.of(new MutableRule(10));
List<MutableRule> snapshot = List.copyOf(rules);

Function<Integer, Boolean> test =
    value -> value >= snapshot.get(0).minimum;

rules.get(0).minimum = 20;

System.out.println(test.apply(15)); // false
```

`List.copyOf` làm cấu trúc List không cho sửa, nhưng vẫn giữ reference tới **MutableRule**. Nếu cần một policy bất biến, hãy chuyển sang record chứa giá trị primitive như `record MinRule(int minimum)`, hoặc copy/validate các nested fields theo hợp đồng.

### 13.3. Không lẫn cache function với cache dữ liệu

Nếu dùng một factory tạo callback từ object mutable, việc lưu callback trong cache không làm nó thành hàm bất biến. Ví dụ cache theo `policyId` nhưng callback đọc live policy khiến kết quả có thể đổi giữa những lần gọi, hoặc cache **kết quả** có thể trở nên lỗi thời. Hãy phân biệt:

- Cache **hàm nhận một policy snapshot**: thường ổn định khi snapshot bất biến.
- Cache **hàm đọc live policy**: có thể hợp lệ, nhưng gọi lại cùng input có thể trả khác.
- Cache **kết quả theo input**: cần key hoặc invalidation bao gồm mọi dữ kiện ảnh hưởng output.

## 14. Đổi thứ tự tham số và thứ tự đánh giá biểu thức có side effect

Trong Java, các biểu thức đối số khi gọi method được đánh giá theo **thứ tự từ trái sang phải**. Một `flip` đúng nghĩa sẽ gọi hàm gốc với các **giá trị đã nhận theo thứ tự mới**, nhưng nếu **biểu thức tạo các đối số** có tác dụng phụ, thời điểm tính các biểu thức có thể thay đổi khi ta đổi thứ tự lời gọi.

### 14.1. So sánh hai lời gọi tưởng như tương đương

```java
import java.util.function.BiFunction;

static int printAndReturn(String label, int value) {
    System.out.println(label);
    return value;
}

BiFunction<Integer, Integer, Integer> subtract =
    (a, b) -> a - b;

int first = subtract.apply(
    printAndReturn("A", 10),
    printAndReturn("B", 3)
);
// In A, rồi B. Kết quả 7.

int second = flip(subtract).apply(
    printAndReturn("B", 3),
    printAndReturn("A", 10)
);
// In B, rồi A. Kết quả vẫn 7.
```

Ở mức **giá trị truyền vào `subtract`**, hai lần đều tính `10 - 3`. Nhưng thứ tự log **A/B** khác nhau. Nếu những biểu thức ấy gửi request, ghi DB hoặc cập nhật cùng state, việc đổi thứ tự tạo biểu thức có thể thay đổi kết quả cả chương trình.

### 14.2. Currying có thể kéo hai lần đánh giá ra hai thời điểm khác nhau

```java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> curried =
    curry((Integer a, Integer b) -> a - b);

Function<Integer, Integer> subtractFrom10 =
    curried.apply(printAndReturn("capture A", 10));

// Code khác có thể chạy ở đây.

int output =
    subtractFrom10.apply(printAndReturn("supply B", 3));
```

Đối số đầu được tính khi **chuyên biệt hóa**, đối số sau được tính khi **gọi hàm chuyên biệt**. Đây là lợi ích khi muốn cố định policy nhưng cũng là thay đổi thời điểm có thể quan sát được nếu đối số có I/O hoặc ném exception.

### 14.3. Luật toán học cần giả định thích hợp

Viết:

\[
\operatorname{bindFirst}(f,a)(b)=f(a,b)
\]

là một đẳng thức **theo giá trị và hiệu ứng nội tại của `f` khi nhận cùng `a,b`**. Để suy luận việc thay toàn bộ biểu thức trong ứng dụng là vô hại, cần xét cả:

- Khi nào `a` và `b` được **tính**.
- Chúng có chứa **tham chiếu tới dữ liệu mutable** không.
- Có **ngoại lệ** xảy ra sớm/muộn không.
- Có **side effect** trước khi `f` nhận giá trị không.
- Callback có được gọi hay bị short-circuit không.

Trong FP, hàm thuần và dữ liệu bất biến làm các luật trên dễ áp dụng; với hiệu ứng, cần hợp đồng chặt chẽ hơn.

## 15. Validation và ngoại lệ: kiểm tra config khi nào?

Đổi thứ tự và curry thường đi kèm một thay đổi quan trọng: **config được biết sớm**, nên có thể được validate **một lần** khi tạo hàm chuyên biệt.

### 15.1. Factory fail-fast

```java
import java.util.function.IntPredicate;

static IntPredicate minimumAge(int minimum) {
    if (minimum < 0 || minimum > 150) {
        throw new IllegalArgumentException(
            "Invalid minimum age"
        );
    }
    return age -> age >= minimum;
}
```

Hợp đồng:

- Nếu config sai, exception xuất hiện ngay khi `minimumAge(minimum)` được gọi.
- Nếu tạo thành công, mọi lần `test` dùng cùng ngưỡng đã validate.
- Nếu `age` có ràng buộc riêng, có thể validate trong callback hoặc trước đó theo tầng nghiệp vụ.

### 15.2. Một cách trì hoãn validation

```java
static IntPredicate minimumAgeDeferred(int minimum) {
    return age -> {
        if (minimum < 0 || minimum > 150) {
            throw new IllegalArgumentException(
                "Invalid minimum age"
            );
        }
        return age >= minimum;
    };
}
```

Hàm này cho phép **tạo callback** với ngưỡng sai nhưng **ném lỗi khi callback được gọi**. Nếu callback nằm trong Stream lười và terminal không cần duyệt, lỗi có thể không được phát hiện như ta mong.

### 15.3. Thời điểm lỗi là một phần của API

Không thể tuyên bố hai thiết kế “hoàn toàn tương đương” nếu một cái ném lỗi lúc **khởi tạo** còn cái kia lúc **xử lý dữ liệu**. Với factory cấu hình, fail-fast thường có lợi vì:

- Một lỗi policy được phát hiện trước khi xử lý hàng nghìn bản ghi.
- Validation không phải chạy lại cho từng item.
- Callback chuyên biệt có thể dựa vào invariant đã được kiểm tra.

Nhưng nếu config phải được tải lười hoặc thất bại chỉ khi dùng tài nguyên là yêu cầu thiết kế, thời điểm lỗi cần được diễn đạt rõ. Không có quy tắc “validation càng sớm càng đúng” áp dụng mọi trường hợp.

### 15.4. Dữ liệu bất biến giúp giữ validation có hiệu lực

Nếu `minimum` là một primitive đã capture, nó không thể bị nơi khác sửa về một giá trị chưa validate. Nếu factory giữ **một object mutable** sau khi validate, caller có thể thay object thành trạng thái sai trước lần gọi tiếp theo. Hãy copy dữ liệu cần thiết, dùng immutable value object hoặc quy tắc ownership thích hợp.

## 16. Chuyên biệt hóa trong Stream lười: giữ quy tắc cho cả batch

Hàm chuyên biệt thường được đưa vào một Stream:

```java
import java.util.List;
import java.util.function.IntPredicate;

IntPredicate adult = atLeast(18);

List<Integer> ages = List.of(15, 18, 21);
int[] selected = ages.stream()
    .mapToInt(Integer::intValue)
    .filter(adult)
    .toArray();
// selected là [18, 21].
```

Ở đây `adult` đã capture ngưỡng primitive 18; dù Stream xử lý từng phần tử lúc terminal `toArray()` được gọi, policy vẫn không đổi. Tuy nhiên, **Stream lười** vẫn có những ràng buộc riêng.

### 16.1. Không đặt side effect nghiệp vụ trong mapper

```java
import java.util.List;

long n = List.of("A", "B", "C").stream()
    .map(value -> {
        System.out.println("transform " + value);
        return value.toLowerCase(java.util.Locale.ROOT);
    })
    .count();
```

`count()` có thể suy ra số phần tử từ nguồn `List` mà **không duyệt mapper** nếu pipeline không đổi số phần tử. Việc chuyển mapper thành dạng curried hoặc data-last không làm callback trở thành một hành động phải chạy đúng một lần.

Nếu cần **lưu database, audit, gửi email**, hãy đặt hiệu ứng ở ranh giới điều phối có hợp đồng lỗi, retry và transaction phù hợp. Nếu cần **biến đổi dữ liệu**, các mapper thuần khiết và terminal trả kết quả phù hợp hơn.

### 16.2. Một batch có thể vô tình dùng nhiều phiên bản chính sách

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger currentMinimum = new AtomicInteger(10);

List<Integer> values = List.of(9, 15, 21);

var liveRule = (java.util.function.IntPredicate)
    value -> value >= currentMinimum.get();
```

Nếu nơi khác thay `currentMinimum` trong khi các phần tử đang được lọc, mỗi lần gọi predicate có thể thấy **một ngưỡng khác nhau**. `AtomicInteger` ngăn một số lỗi race trên con số, nhưng không bảo đảm **mọi item cùng version**.

Muốn cố định một phiên:

```java
final int minimumAtStart = currentMinimum.get();
java.util.function.IntPredicate fixedRule =
    value -> value >= minimumAtStart;

int[] result = values.stream()
    .mapToInt(Integer::intValue)
    .filter(fixedRule)
    .toArray();
```

Chuyên biệt hóa policy một lần rồi dùng lại cho batch tạo ra ranh giới rõ để kiểm thử và giải thích dữ liệu.

### 16.3. Đừng nhầm thứ tự tham số với thứ tự kết quả

Đảo tham số của hàm xử lý **không** làm `parallelStream()` giữ hay bỏ thứ tự output theo một quy tắc mới. Encounter order của nguồn, các intermediate operations và terminal quyết định hợp đồng thứ tự. Chẳng hạn một pipeline `map(...).toList()` trên List ordered có output theo encounter order, dù việc tính từng phần tử có thể chạy song song; `forEach` trong parallel mode lại không cam kết thứ tự hành động theo nguồn.

### 16.4. Không tái sử dụng một Stream đã tiêu thụ

Tái sử dụng **hàm chuyên biệt** là hợp lệ:

```java
java.util.function.Function<String, Boolean> minFive =
    text -> text.length() >= 5;

boolean a = minFive.apply("hello");
boolean b = minFive.apply("hi");
```

Nhưng một **Stream đã chạy terminal** không được giả định có thể chạy terminal lần thứ hai. Nếu cần áp dụng cùng rule lên hai nguồn, tạo **hai Stream mới**, tái sử dụng chính `minFive` hoặc `Predicate` tương ứng.

## 17. Kiểm soát chi phí và độ rõ ràng

Đổi thứ tự tham số và tạo closure thường có chi phí rất nhỏ trong một pipeline có nhiều xử lý, nhưng không phải “miễn phí” theo mọi implementation.

### 17.1. Các khả năng cần đo

- Tạo thêm closure hoặc wrapper cho `flip`, `curry`, `bindFirst`.
- Boxing/unboxing khi dùng `BiFunction<Integer,...>` thay primitive interfaces.
- Tăng số lần kiểm tra validation nếu không tách cấu hình đúng cách.
- Lưu giữ reference tới một object lớn lâu hơn vì callback capture nó.
- Tạo những snapshot không cần thiết nếu cứ copy config lớn mỗi lần xử lý một item.
- Chi phí gọi gián tiếp so với loop trực tiếp trong một hot path nhỏ.

JIT có thể inline một số wrapper/loại bỏ một số allocation trong điều kiện phù hợp. Không nên dựa vào **độ dài cú pháp** để suy tốc độ hoặc khẳng định curry/flip luôn gây overhead lớn.

### 17.2. Chuyên biệt hóa ở đúng tầng

```java
// Thiết kế thường hợp lý:
// Policy fixedPolicy = readPolicyOnce();
// Function<Line, Output> calculate = calculatorFor(fixedPolicy);
// List<Output> outputs = lines.stream()
//     .map(calculate)
//     .toList();
```

So với:

```java
// Phản mẫu nếu calculatorFor phải validate/copy cấu hình nặng:
// List<Output> outputs = lines.stream()
//     .map(line -> calculatorFor(policy).apply(line))
//     .toList();
```

Đoạn sau có thể khởi tạo lại function/validate/copy policy **cho từng item**. Khi policy ổn định trong batch, hãy tạo một lần ngoài pipeline. Đây là cách hợp lý để **tách công việc setup và công việc từng phần tử**, không phải một lời hứa rằng nó nhanh hơn trên mọi JVM.

### 17.3. Không cưỡng ép toàn bộ code thành biểu thức `apply` lồng nhau

```java
// Dễ đọc khi người dùng chỉ cần một lần tính:
// Money result = price(policy, item);
//
// Khó đọc hơn mà chưa chắc đem lại lợi ích:
// Money result = curry(priceFunction).apply(policy).apply(item);
```

Nếu một helper chỉ dùng đúng một lần và không tham gia composition, gọi method có tên rõ có thể dễ bảo trì hơn. Mục tiêu của FP là **rõ dữ kiện và quy tắc**, không phải tối đa số lambda trong code.

### 17.4. Luật về hiệu năng phải đi sau luật về tính đúng

Một benchmark có ý nghĩa phải so cùng **input, output, validation, exception và mutability contract**. Không thể bỏ validation trong bản curried rồi nói nó nhanh hơn API hai tham số. Nếu thay `long` arithmetic exact bằng arithmetic có thể overflow để được nhanh hơn, đó đã là **thay đổi ngữ nghĩa**.

## 18. Case study Java 17: cố định chính sách giá, dùng một hàm cho nhiều dòng hàng

### 18.1. Bài toán

Một service định giá giỏ hàng có hai cách gọi:

1. **Direct:** tính `price(policy, line)` cho một dòng.
2. **Specialized:** chọn `Policy` một lần, tạo `Function<Line,PricedLine>` rồi đưa vào `map` để xử lý hàng loạt.

Một API cũ có thể viết `priceDataFirst(line,policy)`, nhưng nhóm muốn tạo hàm chuyên biệt **theo policy**. Ta sẽ minh họa cả `bindFirst` trên API config-first và `flip` cho API data-first.

Yêu cầu dữ liệu:

- `Policy` có `version >= 0` và phần trăm giảm giá tính bằng **basis points** từ 0 đến 10000.
- `Line` gồm SKU không rỗng, đơn giá cents không âm, số lượng dương.
- Giá gốc là `unitCents × quantity`.
- Mức giảm theo từng dòng là `floor(originalCents × discountBps / 10000)`; số học dùng `long` và `Math.*Exact` để phát hiện overflow.
- Giá phải trả của dòng là `original - discount`.
- Một báo giá dùng **một policy version** cho mọi dòng, trả `Quote` chứa danh sách unmodifiable.
- Không sửa input, không đọc clock/database trong hàm core.

### 18.2. Chương trình độc lập

Tạo file `ParameterOrderPricingDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class ParameterOrderPricingDemo {
    private ParameterOrderPricingDemo() {}

    record Policy(long version, int discountBps) {
        Policy {
            if (version < 0 ||
                discountBps < 0 || discountBps > 10_000) {
                throw new IllegalArgumentException(
                    "Invalid pricing policy"
                );
            }
        }
    }

    record Line(String sku, long unitCents, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }

        long originalCents() {
            return Math.multiplyExact(
                unitCents, (long) quantity
            );
        }
    }

    record PricedLine(
        String sku,
        long originalCents,
        long discountCents,
        long payableCents
    ) {
        PricedLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                originalCents < 0 ||
                discountCents < 0 ||
                payableCents < 0 ||
                Math.addExact(discountCents, payableCents)
                    != originalCents) {
                throw new IllegalArgumentException(
                    "Invalid priced line"
                );
            }
        }
    }

    record Quote(
        long policyVersion,
        List<PricedLine> lines,
        long totalCents
    ) {
        Quote {
            if (policyVersion < 0) {
                throw new IllegalArgumentException(
                    "Invalid policy version"
                );
            }
            lines = List.copyOf(lines);
            long calculated = 0L;
            for (PricedLine line : lines) {
                calculated = Math.addExact(
                    calculated, line.payableCents()
                );
            }
            if (calculated != totalCents) {
                throw new IllegalArgumentException(
                    "Quote total mismatch"
                );
            }
        }
    }

    // Config-first: Policy ở vị trí dễ bind.
    static PricedLine price(Policy policy, Line line) {
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(line, "line");

        long original = line.originalCents();
        long scaled = Math.multiplyExact(
            original, (long) policy.discountBps()
        );
        long discount = scaled / 10_000L;
        long payable = Math.subtractExact(
            original, discount
        );

        return new PricedLine(
            line.sku(), original, discount, payable
        );
    }

    // Cùng kết quả, nhưng API cũ dùng data-first.
    static PricedLine priceDataFirst(
        Line line,
        Policy policy
    ) {
        return price(policy, line);
    }

    static <A, B, R> BiFunction<B, A, R> flip(
        BiFunction<A, B, R> function
    ) {
        Objects.requireNonNull(function, "function");
        return (b, a) -> function.apply(a, b);
    }

    static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> function,
        A fixed
    ) {
        Objects.requireNonNull(function, "function");
        return second -> function.apply(fixed, second);
    }

    static Function<Line, PricedLine> pricingFor(
        Policy policy
    ) {
        Objects.requireNonNull(policy, "policy");

        BiFunction<Policy, Line, PricedLine> original =
            ParameterOrderPricingDemo::price;

        return bindFirst(original, policy);
    }

    static Function<Line, PricedLine> pricingFromDataFirst(
        Policy policy
    ) {
        Objects.requireNonNull(policy, "policy");

        BiFunction<Line, Policy, PricedLine> dataFirst =
            ParameterOrderPricingDemo::priceDataFirst;

        // Đổi từ (Line,Policy) sang (Policy,Line)
        // rồi cố định Policy.
        return bindFirst(flip(dataFirst), policy);
    }

    static Quote quote(
        Policy policy,
        List<Line> source
    ) {
        Objects.requireNonNull(policy, "policy");
        List<Line> input = List.copyOf(source);

        // Factory được gọi một lần cho batch.
        Function<Line, PricedLine> calculate =
            pricingFor(policy);

        List<PricedLine> priced = input.stream()
            .map(calculate)
            .toList();

        long sum = 0L;
        for (PricedLine item : priced) {
            sum = Math.addExact(
                sum, item.payableCents()
            );
        }
        return new Quote(
            policy.version(), priced, sum
        );
    }

    public static void main(String[] args) {
        Policy p7 = new Policy(7L, 1_000); // Giảm 10%.
        Line book = new Line("BOOK", 1_000L, 2);
        Line pen = new Line("PEN", 250L, 2);

        PricedLine direct = price(p7, book);
        PricedLine viaFactory =
            pricingFor(p7).apply(book);
        PricedLine viaFlip =
            pricingFromDataFirst(p7).apply(book);

        if (!direct.equals(viaFactory) ||
            !direct.equals(viaFlip)) {
            throw new AssertionError(
                "Parameter-order mismatch"
            );
        }

        List<Line> mutableBasket = new ArrayList<>();
        mutableBasket.add(book);
        mutableBasket.add(pen);

        Quote first = quote(p7, mutableBasket);
        System.out.println(first.policyVersion()); // 7
        System.out.println(first.totalCents());     // 2250

        Policy p8 = new Policy(8L, 2_000); // Giảm 20%.
        mutableBasket.add(
            new Line("ERASER", 100L, 1)
        );

        Quote second = quote(p8, mutableBasket);
        System.out.println(second.policyVersion()); // 8
        System.out.println(second.totalCents());     // 2080

        // Báo giá version cũ không phụ thuộc giỏ đang đổi.
        if (first.totalCents() != 2250L ||
            first.lines().size() != 2) {
            throw new AssertionError(
                "Old quote unexpectedly changed"
            );
        }

        // Cấu trúc danh sách kết quả là unmodifiable.
        try {
            first.lines().clear();
            throw new AssertionError("Quote should be immutable");
        } catch (UnsupportedOperationException expected) {
            // Thành công: không sửa được cấu trúc quote.
        }

        System.out.println("PASS");
    }
}
```

### 18.3. Cách chạy và kết quả mong đợi

Với JDK 17, ở thư mục chứa file:

```bash
javac ParameterOrderPricingDemo.java
java ParameterOrderPricingDemo
```

Các giá trị chính trong output:

```text
7
2250
8
2080
PASS
```

Hai dòng của version 7 có tổng gốc `2000 + 500 = 2500` cents, giảm 10% theo từng dòng thành `1800 + 450 = 2250`. Version 8 có thêm `100` cents từ eraser, tổng gốc `2600` cents; giảm 20% thành `2080`.

### 18.4. Vì sao case study này nhấn mạnh **thứ tự tham số**?

```text
Config-first:
  price(policy, line)
       |
  bindFirst(price, policy)
       |
       v
  Function<Line,PricedLine>
       |
  lines.stream().map(function).toList()

Data-first:
  priceDataFirst(line, policy)
       |
    flip(...)
       |
  (policy, line) -> PricedLine
       |
  bindFirst(..., policy)
       |
       v
  Function<Line,PricedLine>
```

Cả hai đường đều tạo **một hàm chuyên biệt theo policy**. Không có lý do nghiệp vụ nào bắt buộc refactor toàn bộ API cũ thành config-first nếu có thể cung cấp một adapter như `pricingFromDataFirst`. Trong Java, factory có tên rõ đôi khi hữu ích hơn việc buộc caller tự thao tác `flip` và `bindFirst`.

### 18.5. Các giới hạn và đánh đổi

- `List.copyOf(source)` tạo snapshot **cấu trúc**, dựa trên điều kiện nguồn không bị thread khác sửa trong quá trình copy; `Line` và `PricedLine` chỉ chứa immutable components.
- Không có **database transaction**, mã quote duy nhất, xác nhận tồn kho hay thời hạn báo giá. Đó là yêu cầu khác.
- `Math.multiplyExact(original,discountBps)` có thể overflow ở phép tính trung gian, kể cả khi kết quả chiết khấu toán học cuối cùng có thể nằm trong `long`; đây là chính sách **báo lỗi** đã chọn. Với hệ thống tiền tệ phức tạp, cần mô hình `BigDecimal`/`BigInteger` và quy tắc làm tròn rõ.
- Đặt policy vào `Function` không chứng minh thread safety của một policy mutable; ví dụ sử dụng record bất biến và constructor đã validate.
- Kết quả có thể tái hiện theo policy snapshot được đưa vào; nếu service đọc policy live ở nơi khác thì **thời điểm chọn version** vẫn cần định nghĩa.

## 19. Kiểm thử các luật `flip`, currying và partial application

Kiểm thử chỉ một ví dụ có thể bỏ sót lỗi đảo nhầm đối số, nhất là khi cả hai cùng kiểu. Hãy kiểm tra các **quan hệ đại số** trên nhiều giá trị.

### 19.1. Ba luật quan trọng

Với các input hợp lệ và hàm thuần:

**Luật 1 — Flip hai lần:**

\[
\operatorname{flip}(\operatorname{flip}(f))(a,b)=f(a,b).
\]

**Luật 2 — Bind và hàm gốc:**

\[
\operatorname{bindFirst}(f,a)(b)=f(a,b),
\]

\[
\operatorname{bindSecond}(f,b)(a)=f(a,b).
\]

**Luật 3 — Curry và hàm gốc:**

\[
\operatorname{curry}(f)(a)(b)=f(a,b).
\]

Các luật bảo vệ việc **đổi cách cung cấp đối số mà không đổi giá trị trả về**. Chúng không tự bảo đảm các callback sẽ chạy cùng thời điểm trong một chương trình có side effects, cũng không bảo đảm hai hàm có cùng performance.

### 19.2. Chương trình test luật độc lập Java 17

Tạo `ParameterOrderLawsDemo.java`:

```java
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class ParameterOrderLawsDemo {
    private ParameterOrderLawsDemo() {}

    static <A, B, R> BiFunction<B, A, R> flip(
        BiFunction<A, B, R> f
    ) {
        Objects.requireNonNull(f, "f");
        return (b, a) -> f.apply(a, b);
    }

    static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> f,
        A a
    ) {
        Objects.requireNonNull(f, "f");
        return b -> f.apply(a, b);
    }

    static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> f,
        B b
    ) {
        Objects.requireNonNull(f, "f");
        return a -> f.apply(a, b);
    }

    static <A, B, R> Function<A, Function<B, R>> curry(
        BiFunction<A, B, R> f
    ) {
        Objects.requireNonNull(f, "f");
        return a -> b -> f.apply(a, b);
    }

    static void assertEqual(
        Object actual,
        Object expected,
        String description
    ) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(
                description + ": expected=" + expected
                    + " actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        // Không giao hoán và A != B về mặt kiểu.
        BiFunction<String, Integer, String> repeat =
            (text, times) -> text.repeat(times);

        for (String text : List.of("", "a", "xy")) {
            for (int times : List.of(0, 1, 3)) {
                String expected = repeat.apply(text, times);

                assertEqual(
                    flip(flip(repeat)).apply(text, times),
                    expected,
                    "flip twice"
                );

                assertEqual(
                    bindFirst(repeat, text).apply(times),
                    expected,
                    "bind first"
                );

                assertEqual(
                    bindSecond(repeat, times).apply(text),
                    expected,
                    "bind second"
                );

                assertEqual(
                    curry(repeat).apply(text).apply(times),
                    expected,
                    "curry"
                );

                assertEqual(
                    bindFirst(flip(repeat), times).apply(text),
                    expected,
                    "flip then bind first"
                );
            }
        }

        // Kiểm thử hướng hợp thành của ba hàm thuần.
        Function<Integer, Integer> addTwo = x -> x + 2;
        Function<Integer, Integer> doubleIt = x -> x * 2;
        Function<Integer, String> show = x -> "#" + x;

        Function<Integer, String> left =
            addTwo.andThen(doubleIt).andThen(show);

        Function<Integer, String> right =
            addTwo.andThen(doubleIt.andThen(show));

        for (int input : List.of(-3, 0, 5)) {
            assertEqual(
                left.apply(input),
                right.apply(input),
                "composition grouping"
            );
        }

        System.out.println("ALL LAW CHECKS PASSED");
    }
}
```

Đoạn code chạy bằng JDK 17:

```bash
javac ParameterOrderLawsDemo.java
java ParameterOrderLawsDemo
```

Mục tiêu là bảo vệ **hợp đồng giá trị** của các helper. Chương trình không đo throughput và không thể thay cho kiểm thử về thời điểm exception/side effect trong ứng dụng thực.

### 19.3. Property-based test nên sinh giá trị nào?

Sau khi có test cố định, có thể tạo dữ liệu với seed để thử:

- Hai tham số **khác kiểu**, ví dụ `(String,Integer)`.
- Hai tham số **cùng kiểu nhưng phép không giao hoán**, ví dụ trừ.
- Các phần tử rỗng, chuỗi Unicode, giới hạn độ dài và `times=0`.
- Các hàm có miền xác định (ví dụ chia) và chính sách exception rõ.
- Những hàm với result là value object bất biến để so `equals`.

Nếu input có thể làm overflow, hoặc hàm gốc có side effects, cần lập luận riêng về **đẳng thức quan sát** và lỗi. Không dùng luật đại số như một giấy phép thay đổi thứ tự tác dụng phụ.

### 19.4. Kiểm thử lỗi của API chuyên biệt hóa

Ví dụ `minimumAge(-1)` ở mục 15 phải ném ngay khi tạo callback. Đây là test **thời điểm ném lỗi**, khác với test `rule.test(age)`. Khi thay factory hoặc đổi thứ tự tham số, giữ lại test cho cả hai giai đoạn.

## 20. TypeScript: xây pipeline từ các factory data-last

Một pattern gọn trong TypeScript là mỗi factory trả về một phép biến đổi một đầu vào:

```ts
type Product = {
  sku: string;
  priceCents: number;
};

const minPrice = (minimum: number) =>
  (product: Product): boolean =>
    product.priceCents >= minimum;

const addTax = (rate: number) =>
  (cents: number): number =>
    Math.round(cents * (1 + rate));

const toPrice = (product: Product): number =>
  product.priceCents;

function pipe2<A, B, C>(
  first: (value: A) => B,
  second: (value: B) => C
): (value: A) => C {
  return value => second(first(value));
}

const taxedPrice = pipe2(toPrice, addTax(0.08));

const products: Product[] = [
  { sku: "A", priceCents: 1000 },
  { sku: "B", priceCents: 500 },
  { sku: "C", priceCents: 2000 }
];

const selected = products
  .filter(minPrice(1000))
  .map(taxedPrice);

console.log(selected); // [1080, 2160]
```

Ở đây:

1. `minPrice(1000)` chuyên biệt hóa một `Predicate` theo ngưỡng.
2. `addTax(0.08)` chuyên biệt hóa tỷ lệ; kết quả là `number -> number`.
3. `pipe2(toPrice, addTax(0.08))` tạo `Product -> number`.
4. `filter` và `map` nhận **các hàm một tham số**, không cần biết chi tiết về cấu hình.

**Giới hạn số học:** JavaScript `number` dùng biểu diễn floating-point, `Math.round` theo quy tắc JS và không tự bảo đảm tiền tệ chính xác với mọi giá trị/thuế. Ví dụ trên chỉ minh họa **API và hợp thành**, không phải triển khai hệ thống tài chính. Khi xử lý tiền thật, cần policy rõ cho integer cents, giới hạn safe integer, currency, rounding và lỗi.

### 20.1. Data-last ở đâu, dữ liệu đến lúc nào?

`minPrice(1000)` và `addTax(0.08)` là những phép **chọn cấu hình**. Chúng tạo ra callback có thể tái sử dụng khi các bản ghi thực sự được đưa vào. Mỗi phần tử của `products` là **dữ liệu cuối cùng** của từng phép.

### 20.2. Có cần đổi API gốc hay chỉ viết adapter?

Nếu code hiện có:

```ts
const hasMinPrice = (
  product: Product,
  minimum: number
) => product.priceCents >= minimum;
```

Ta có thể tạo adapter:

```ts
const minPriceFromDataFirst = (minimum: number) =>
  (product: Product) => hasMinPrice(product, minimum);
```

Không cần refactor mọi caller sử dụng `hasMinPrice(product,minimum)`. Adapter giúp API cũ và kiểu pipeline mới cùng tồn tại, miễn chúng dùng **cùng chính sách validation và ngữ nghĩa**.

### 20.3. Tránh tạo một factory lại trong mỗi phần tử

```ts
// Có thể lãng phí nếu factory validate/copy config nặng:
const result = products.map(product =>
  addTax(0.08)(product.priceCents)
);

// Chọn config một lần:
const tax8 = addTax(0.08);
const result2 = products.map(product =>
  tax8(product.priceCents)
);
```

Hai cách cho cùng kết quả trong ví dụ với helper thuần. Nhưng nếu factory xây index, validate/copy dữ liệu lớn hoặc cấp phát object, chuyên biệt hóa ngoài pipeline giúp tránh lặp công việc setup. Nếu factory có side effects, việc đổi thời điểm/số lần gọi đã thành **thay đổi hành vi**, cần xem lại thiết kế thay vì chỉ tối ưu.

## 21. Ngộ nhận và lỗi triển khai thường gặp

| Ngộ nhận | Thực tế cần nhớ |
| --- | --- |
| “`flip` đổi giá trị tính toán thành kết quả ngược.” | Nó đổi **vị trí nhận đối số**, rồi chuyển lại đúng vị trí gốc khi gọi `f`. |
| “`flip(f)(a,b)` luôn bằng `f(a,b)`.” | Chỉ đúng tùy phép toán; với phép trừ/so sánh thường sai. |
| “`flip` và `curry` là một.” | Flip đổi thứ tự; curry đổi cấu trúc lời gọi thành nhiều hàm một tham số. |
| “Partial application giống composition.” | Partial application cố định argument; composition nối output vào input hàm khác. |
| “Data-last nghĩa dữ liệu không phải input.” | Data vẫn là input, chỉ được đặt ở vị trí thuận tiện cho pipeline. |
| “Config-first luôn tốt hơn data-first.” | Phụ thuộc mức độ dùng trực tiếp, chuyên biệt hóa, thư viện và ergonomics. |
| “Curry một hàm data-first sẽ tự cố định config.” | Curry cố định **tham số bên trái trước**; cần flip/bind second nếu config ở bên phải. |
| “Mọi hàm hai tham số nên đổi thành `Function<A,Function<B,R>>`.” | Với Java, direct method hoặc factory có tên có thể dễ đọc hơn. |
| “Đổi thứ tự tham số cho một hàm là đổi thứ tự các stage pipeline.” | `flip` khác `compose`/`andThen`. |
| “`compose` và `andThen` có cùng chiều gọi.” | `compose(before)` chạy before trước; `andThen(after)` chạy after sau. |
| “Các tham số cùng kiểu được compiler bảo vệ ngữ nghĩa.” | Compiler không phân biệt vai trò của hai `int` hoặc hai `String`. |
| “`List.copyOf` deep-copy mọi config object bên trong.” | Snapshot cấu trúc; phần tử mutable vẫn có alias. |
| “Capture config reference tức là cố định trạng thái config.” | Reference cố định vẫn có thể trỏ object mutable được sửa từ nơi khác. |
| “`AtomicInteger` làm callback thuần.” | Nó chỉ cung cấp atomic state semantics; giá trị vẫn có thể đổi qua thời gian. |
| “Biến factory thành lambda luôn giữ nguyên thời điểm lỗi.” | Validation có thể xảy ra lúc tạo hoặc lúc gọi callback. |
| “`flip` không thể thay đổi thứ tự side effects.” | Đối số ở call site có thể được đánh giá theo thứ tự khác. |
| “`flip(flip(f))` bảo đảm cùng thời gian chạy.” | Luật ngữ nghĩa không bảo đảm JIT, allocation hay performance giống nhau. |
| “Cứ đặt mọi thứ vào lambda là hàm thuần.” | Side effect và state bên ngoài vẫn tồn tại dù cú pháp là lambda. |
| “`Stream.map` chắc chắn gọi mapper cho từng phần tử.” | Intermediate operations lười; `count` có thể bỏ mapper nếu không cần. |
| “Một factory tạo trong từng callback lúc nào cũng rẻ.” | Setup có thể lặp; kiểm tra chi phí và bản chất của factory. |
| “Nếu API nhận ba tham số, nên viết mọi phép hoán vị.” | Gom config trong một value object/factory có tên thường rõ hơn. |
| “Comparator đảo chiều nên viết `flip` ở mọi nơi.” | `Comparator.reversed()` mô tả ý định và hợp đồng rõ. |
| “Thứ tự tham số có thể thay đổi tùy cảm hứng.” | Public API cần thống nhất, dễ đọc và có migration path. |
| “Bản data-first được thay thành data-last sẽ luôn tương đương lỗi.” | Thời điểm tính config và validation có thể đổi. |
| “Chỉ cần một phép thử trùng giá trị là helper flip đúng.” | Cần test các hàm không giao hoán và đầu vào khác kiểu. |
| “Đặt policy trước bảo đảm quote dùng cùng version.” | Chỉ khi policy được cố định thành **snapshot bất biến** cho batch. |
| “Kết quả JMH nhanh hơn cho phép bỏ validation.” | Không, benchmark phải giữ cùng contract. |
| “Trả closure từ service là vô hại về vòng đời.” | Callback có thể giữ receiver/config object dài hạn; xem resource ownership. |
| “Flip có thể sửa mismatch kiểu trong composition.” | Cần **đầu ra/đầu vào nối được kiểu**; đảo argument của một BiFunction chưa chắc giải quyết. |
| “Đổi mọi API về một phong cách là mục tiêu cuối.” | Mục tiêu là đúng ngữ nghĩa, dễ chuyên biệt hóa, hợp thành và bảo trì. |

## 22. Bài tập thực hành có lời giải

Các bài tập sau được sắp từ đọc kiểu hàm, đổi thứ tự tham số, chuyên biệt hóa tới thiết kế API và suy luận về side effects. Các snippet giả định import thích hợp (`java.util.function.*`, `java.util.*`) và helper `flip`/`bindFirst`/`bindSecond`/`curry` đã được định nghĩa ở mục 3–5, trừ khi đề yêu cầu tự viết. Không tự ghép các snippet khai báo trùng tên thành một file; chương trình độc lập để chạy nguyên vẹn đã có ở mục 18 và 19.

### Bài 1 — xác định vai trò của hai tham số

```java
static boolean containsAtLeast(
    int minimum,
    String text
) {
    return text.length() >= minimum;
}
```

**Hỏi:** nếu muốn tạo một hàm kiểm tra mọi chuỗi có độ dài tối thiểu 8, nên cố định tham số nào?

**Đáp án:** cố định `minimum = 8`, để lại `String text` làm đầu vào biến thiên. Có thể viết:

```java
Predicate<String> minEight =
    text -> containsAtLeast(8, text);
```

Trong một factory curried, `minimum` ở vị trí đầu nên thuận tiện để áp dụng từng phần.

### Bài 2 — `flip` làm gì?

```java
BiFunction<Integer, Integer, Integer> subtract =
    (a, b) -> a - b;

BiFunction<Integer, Integer, Integer> reverse =
    flip(subtract);
```

**Hỏi:** `reverse.apply(2,10)` bằng bao nhiêu?

**Đáp án:** `8` vì `reverse.apply(2,10)` gọi `subtract.apply(10,2)`. `reverse.apply(10,2)` lại bằng `-8`. Đây không phải phép toán giao hoán.

### Bài 3 — kiểu của `flip`

Nếu `f` có kiểu `BiFunction<String,Integer,Boolean>` thì `flip(f)` có kiểu gì?

**Đáp án:** `BiFunction<Integer,String,Boolean>`. Hai kiểu đối số đổi vị trí; kiểu kết quả `Boolean` giữ nguyên.

### Bài 4 — `bindFirst` còn kiểu gì?

```java
BiFunction<Integer, String, Boolean> longEnough =
    (min, value) -> value.length() >= min;

Function<String, Boolean> f = bindFirst(longEnough, 5);
```

**Hỏi:** `f.apply("abcd")` trả gì? `f.apply("abcde")` trả gì?

**Đáp án:** lần lượt `false` và `true`. Giá trị `min=5` được cố định; `value` vẫn là tham số đầu vào của hàm chuyên biệt.

### Bài 5 — `bindSecond` trên API data-first

```java
BiFunction<String, Integer, Boolean> longEnough =
    (value, min) -> value.length() >= min;
```

**Hỏi:** tạo hàm `Function<String,Boolean>` kiểm tra min=5 mà không dùng `flip`.

**Đáp án:**

```java
Function<String, Boolean> minFive =
    bindSecond(longEnough, 5);
```

Đây là gắn trực tiếp **tham số thứ hai**, không cần tạo wrapper đảo đối số.

### Bài 6 — bind và flip có quan hệ gì?

**Hỏi:** hai biểu thức nào cho cùng kết quả trên mọi `String` hợp lệ?

```java
Function<String, Boolean> a =
    bindSecond(longEnough, 5);
Function<String, Boolean> b =
    bindFirst(flip(longEnough), 5);
```

**Đáp án:** `a.apply(text) == b.apply(text)` theo luật gắn đối số. `flip` chuyển `(String,Integer)` thành `(Integer,String)`, rồi `bindFirst` giữ `5`.

### Bài 7 — currying thay đổi điều gì?

Cho `BiFunction<Integer,String,Boolean> valid`. Kiểu của `curry(valid)` là gì?

**Đáp án:** `Function<Integer,Function<String,Boolean>>`. Hàm ngoài nhận một `Integer`, trả lại hàm nhận `String` và cho `Boolean`. Currying không đổi thứ tự ngữ nghĩa của hai input.

### Bài 8 — curry data-first không tự có config-first

```java
BiFunction<String, Integer, Boolean> lengthAtLeast =
    (value, min) -> value.length() >= min;
```

**Hỏi:** `curry(lengthAtLeast).apply("Hello")` giữ dữ liệu hay config?

**Đáp án:** giữ **data** là `"Hello"` và trả `Function<Integer,Boolean>`. Nếu muốn giữ `minimum`, dùng `curry(flip(lengthAtLeast)).apply(5)` hoặc `bindSecond(lengthAtLeast,5)`.

### Bài 9 — chuyên biệt hóa một `BiPredicate`

```java
BiPredicate<Integer, String> valid =
    (min, value) -> value.length() >= min;
```

**Hỏi:** tạo `Predicate<String>` có ngưỡng 3 để đưa vào `Stream.filter`.

**Đáp án:**

```java
Predicate<String> atLeast3 =
    value -> valid.test(3, value);

List<String> kept = List.of("a", "abc", "abcd")
    .stream()
    .filter(atLeast3)
    .toList();
// [abc, abcd]
```

Có thể dùng helper `fixFirst` của mục 9 để giảm lặp code khi nhiều predicate cần gắn tham số.

### Bài 10 — `compose` và `andThen` có cùng chiều?

```java
Function<Integer, Integer> doubleIt = x -> x * 2;
Function<Integer, Integer> addThree = x -> x + 3;
```

**Hỏi:** `doubleIt.andThen(addThree).apply(5)` và `doubleIt.compose(addThree).apply(5)` lần lượt là gì?

**Đáp án:** `13` và `16`. `andThen` thực hiện double trước rồi add; `compose` thực hiện add trước rồi double.

### Bài 11 — flip khác compose thế nào?

**Hỏi:** nếu `f:(A,B)->R`, `g:X->A`, tại sao `flip(f)` không tự tạo được hàm `X->R`?

**Đáp án:** `flip(f)` vẫn cần **hai input** kiểu `B,A`. Để tạo `X->R`, cần cung cấp `B` hoặc một mapper phù hợp và lắp `g` vào vị trí `A`. Composition yêu cầu đầu ra/đầu vào khớp kiểu; flip chỉ đổi vị trí của đối số.

### Bài 12 — TypeScript data-last

Đổi hàm:

```ts
const beginsWith = (text: string, prefix: string) =>
  text.startsWith(prefix);
```

sang dạng **cố định prefix trước**, rồi xử lý nhiều chuỗi.

**Đáp án:**

```ts
const startsWith = (prefix: string) =>
  (text: string) => text.startsWith(prefix);

const beginsFun = startsWith("fun");
console.log(["function", "java", "functional"]
  .filter(beginsFun));
// ["function", "functional"]
```

### Bài 13 — tính lại ví dụ không giao hoán

```java
BiFunction<Integer, Integer, Boolean> greater =
    (a, b) -> a > b;
```

**Hỏi:** `greater.apply(10,3)`, `flip(greater).apply(3,10)` và `flip(greater).apply(10,3)` có giá trị nào?

**Đáp án:** lần lượt `true`, `true` và `false`. Đưa đúng thứ tự vào flipped function là điều kiện để giữ cùng quan hệ `a>b`.

### Bài 14 — ba tham số đều cùng kiểu

```java
static boolean between(int minimum, int maximum, int value) {
    return value >= minimum && value <= maximum;
}
```

**Hỏi:** vì sao `between(value,minimum,maximum)` nguy hiểm dù compiler không báo lỗi?

**Đáp án:** cả ba tham số có kiểu `int`, compiler không thể kiểm tra **vai trò**. Dùng `record IntRange(minimum,maximum)` với `contains(value)`, hoặc factory `within(min,max)` trả `IntPredicate` có validation để giảm lỗi thứ tự.

### Bài 15 — snapshot config khi tạo hàm

```java
AtomicInteger minimum = new AtomicInteger(10);
IntPredicate live = x -> x >= minimum.get();

final int fixedMinimum = minimum.get();
IntPredicate fixed = x -> x >= fixedMinimum;

minimum.set(20);
```

**Hỏi:** `live.test(15)` và `fixed.test(15)`?

**Đáp án:** `false` và `true`. `live` đọc state 20 hiện tại; `fixed` giữ primitive snapshot 10. Thứ tự tham số và sự chuyên biệt hóa không có ích cho purity nếu callback vẫn đọc state mutable.

### Bài 16 — `List.copyOf` và alias lồng nhau

Một factory giữ `List<MutableRule> rulesSnapshot = List.copyOf(rules)` rồi đọc `rulesSnapshot.get(0).minimum`. Caller sửa `rules.get(0).minimum`. Callback có thể thấy thay đổi không?

**Đáp án:** Có. `List.copyOf` không deep-copy `MutableRule`; cả hai danh sách giữ reference tới cùng element. Cần immutable value object hoặc sao chép các trường có ý nghĩa nếu muốn snapshot giá trị sâu.

### Bài 17 — hàm curried có thể đổi thời điểm ném lỗi

**Đề:** một factory nhận minimum âm, nhưng chỉ validate trong lambda `value -> ...` trả về. Nếu callback được tạo mà không gọi, có thấy lỗi không?

**Đáp án:** Không nhất thiết. Nếu validation nằm **trong callback**, lỗi xuất hiện khi callback thực sự chạy; nếu callback nằm trong Stream lười và terminal không duyệt, validation có thể không xảy ra. Nếu yêu cầu config sai phải bị phát hiện ngay, validate **trước `return`** trong factory.

### Bài 18 — side effects ở biểu thức đối số

```java
BiFunction<Integer, Integer, Integer> f =
    (a, b) -> a - b;
```

**Hỏi:** `f.apply(logAndReturn("A",10), logAndReturn("B",3))` và `flip(f).apply(logAndReturn("B",3), logAndReturn("A",10))` có luôn tạo cùng thứ tự log không?

**Đáp án:** Không. Java đánh giá đối số theo thứ tự trái sang phải; lời gọi đầu log `A` rồi `B`, lời gọi flipped log `B` rồi `A`. Kết quả số học đều bằng 7 nếu helper trả đúng giá trị, nhưng hiệu ứng đã khác thứ tự.

### Bài 19 — tại sao không thể dùng `map` để đảm bảo audit?

```java
long count = items.stream()
    .map(item -> {
        audit(item);
        return item;
    })
    .count();
```

**Đáp án:** Mapper là intermediate operation lười; khi `count` có thể suy ra kích thước nguồn, nó có thể không cần gọi mapper. Chuyển mapper thành hàm curried/config-first không thay đổi bảo đảm ấy. Audit cần cơ chế có hợp đồng thực thi, thất bại, retry và idempotency rõ.

### Bài 20 — chuyên biệt hóa ở cấp batch

Một pipeline có 10.000 bản ghi, mỗi lần `calculatorFor(policy)` phải parse policy JSON và build bảng tra cứu. Nên gọi factory trong từng `map` hay trước pipeline?

**Đáp án:** Nếu policy ổn định trong batch, **validate/parse và tạo calculator một lần** rồi đưa calculator vào `map`. Điều này tránh lặp setup; vẫn cần so sánh cùng contract và đo nếu chi phí là bottleneck. Nếu policy phải live theo từng item, tạo một lần sẽ thay semantics — cần chọn hợp đồng trước.

### Bài 21 — phân biệt giữ phiên bản và giữ tham chiếu

Một `PolicyStore` chứa `AtomicReference<Policy>`, `Policy` là record immutable. Khi tạo báo giá, nên callback đọc `store.get()` cho từng item hay lấy `Policy policyAtStart = store.get()` một lần?

**Đáp án:** Nếu mỗi báo giá phải nhất quán, lấy **một snapshot `Policy` ở đầu lời gọi** rồi tạo `pricingFor(policyAtStart)`. Nếu đọc per item, rule có thể thay đổi trong lúc map. Việc publish/commit chính sách và lưu quote xuống DB vẫn có contract riêng.

### Bài 22 — áp dụng hai API vào cùng kết quả

Trong `ParameterOrderPricingDemo`, với `Policy(7,1000)` và `Line("BOOK",1000,2)`, ba lời gọi `price(policy,line)`, `pricingFor(policy).apply(line)` và `pricingFromDataFirst(policy).apply(line)` trả payable bao nhiêu?

**Đáp án:** Cả ba trả `1800` cents (gốc `2000`, giảm 10% là `200`). Đây là kiểm thử tương đương giữa direct, bind-first và flip-then-bind. Nó không có nghĩa ta được đổi policy version trong lúc định giá cùng quote.

### Bài 23 — tràn số học là một phần hợp đồng

**Hỏi:** nếu `originalCents × discountBps` tràn `long`, phương thức `price` ở case study làm gì?

**Đáp án:** `Math.multiplyExact` ném `ArithmeticException`, không trả số âm do tràn một cách im lặng. Đây là chính sách của ví dụ; nếu hệ thống tiền tệ yêu cầu hỗ trợ giá trị lớn hơn, cần kiểu/thuật toán và rounding phù hợp. Không đổi sang phép nhân thường chỉ để benchmark nhanh hơn.

### Bài 24 — test `flip(flip(f))`

**Đề:** vì sao nên dùng cả `(String,Integer)` và phép trừ `(Integer,Integer)` để test?

**Đáp án:** Với hai kiểu khác nhau, compiler giúp phát hiện sai vị trí. Với hai kiểu giống nhau nhưng hàm không giao hoán, test phát hiện lỗi **đảo thứ tự ngữ nghĩa** mà compiler không thấy. Nên kiểm tra nhiều cặp `a,b` thay vì chỉ những giá trị bằng nhau.

### Bài 25 — chọn direct method hay currying?

Một method `calculate(config,data)` chỉ được gọi một lần ở một controller; không có pipeline hay callback cần truyền đi. Có bắt buộc tạo `curry(calculate)` không?

**Đáp án:** Không. Gọi trực tiếp với tên rõ thường đơn giản hơn. Currying/partial application hữu ích khi **một phần input cần được giữ để tạo hàm dùng lại hoặc hợp thành**; không nên thêm cấu trúc hàm lồng nhau chỉ vì theo phong cách FP.

### Bài 26 — TypeScript generic flip

Cho:

```ts
const join = (text: string, times: number) =>
  text.repeat(times);
```

**Hỏi:** `flip(join)` có kiểu gì và phải gọi thế nào để được `"hahaha"`?

**Đáp án:** Kiểu `(times: number, text: string) => string`; gọi `flip(join)(3,"ha")`. Không gọi `flip(join)("ha",3)` vì thứ tự đã đảo.

### Bài 27 — luật hợp thành theo nhóm

Với `f:A->B`, `g:B->C`, `h:C->D` đều thuần và total trong miền đang xét, hai pipeline `f.andThen(g).andThen(h)` và `f.andThen(g.andThen(h))` có cùng kết quả không?

**Đáp án:** Có, theo tính kết hợp của function composition về giá trị: cả hai đều tính `h(g(f(x)))`. Điều đó **không** có nghĩa đổi thứ tự các stage thành `g(f(...))` bất kỳ, hoặc bảo đảm cùng chi phí runtime.

### Bài 28 — quyết định API cho một bộ lọc có ngưỡng thay đổi

Một ứng dụng có ngưỡng cảnh báo do operator cập nhật. Một số màn hình cần **ngưỡng mới nhất mỗi lần render**, còn báo cáo xuất cuối ngày cần **ngưỡng cố định theo phiên báo cáo**. Có nên dùng cùng một closure đọc global state cho cả hai?

**Đáp án:** Không nên nếu chưa phân biệt semantics. Với màn hình, có thể cung cấp **live reader** có concurrency contract. Với báo cáo, hãy lấy policy snapshot/version một lần, tạo `Predicate` chuyên biệt cho phiên và lưu version cùng báo cáo. Thứ tự tham số giúp tổ chức factory, còn **lựa chọn live hay snapshot** mới quyết định tính ổn định.

### Bài 29 — hai tham số có cùng kiểu nhưng vai trò khác

Cho `transfer(int fromAccountId, int toAccountId)`. Có nên tự động flip để chuẩn hóa về “data-last” không?

**Đáp án:** Không. Đây là hai **đối số nghiệp vụ mang ý nghĩa nguồn và đích**, không phải config/data theo cách dễ chuyên biệt hóa. Một `flip` tùy tiện có thể đảo hướng chuyển tiền. Nên thiết kế domain types có tên, command object và validation rõ; đừng áp quy tắc vị trí máy móc.

### Bài 30 — thử viết một factory an toàn

**Đề:** viết `startsWithPrefix(String prefix)` trả `Predicate<String>`; từ chối prefix null, giữ prefix không đổi, xử lý chuỗi đầu vào null thành false. Dùng nó để lọc một List.

**Đáp án:**

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;

static Predicate<String> startsWithPrefix(String prefix) {
    String fixed = Objects.requireNonNull(
        prefix, "prefix"
    );
    return value -> value != null && value.startsWith(fixed);
}

Predicate<String> startsFun = startsWithPrefix("fun");

List<String> selected =
    List.of("functional", "java", "function")
        .stream()
        .filter(startsFun)
        .toList();

System.out.println(selected);
// [functional, function]
```

Chính sách `null` của **prefix** được kiểm tra ở factory; chính sách `null` của **data** được thực thi khi gọi predicate. `String` immutable nên capture `fixed` không cần deep copy.

## 23. Checklist thiết kế hàm dễ chuyên biệt hóa và hợp thành

### 23.1. Chọn vai trò và thứ tự tham số

1. **Mỗi tham số có vai trò gì?** Phân biệt cấu hình/policy với giá trị dữ liệu đang xử lý.
2. **Dữ kiện nào ổn định trong cả batch?** Đó là ứng viên để chuyên biệt hóa.
3. **Hàm được gọi trực tiếp hay thường được truyền vào pipeline?** Không ép mọi API vào cùng một kiểu lời gọi.
4. **Thứ tự hiện tại có làm khó gắn sẵn config không?** Cân nhắc `bindSecond`, `flip` hoặc factory có tên.
5. **Có các tham số cùng kiểu nhưng khác ý nghĩa không?** Dùng tên rõ hoặc domain value object để giảm đảo nhầm.
6. **Có hơn hai tham số config không?** Cân nhắc gom trong immutable `Config`.
7. **Có cần giữ API cũ tương thích không?** Viết adapter thay vì đổi toàn bộ call site một cách vội vàng.
8. **Có method chuyên biệt sẵn trong thư viện không?** Dùng `Comparator.reversed()` thay vì tạo abstractions không cần thiết.
9. **Tên factory có nói rõ tham số được cố định không?** Ví dụ `minimumLength(8)`, `pricingFor(policy)`.

### 23.2. Bảo đảm tính đúng của `flip` và currying

10. **`flip` có trả `BiFunction<B,A,R>` không?** Kiểu đối số phải thật sự đảo.
11. **Body của flip có gọi `f.apply(a,b)` không?** Không đảo lại logic gốc một cách tùy tiện.
12. **Có test phép không giao hoán không?** Dùng phép trừ, so sánh, prefix.
13. **Có test tham số khác kiểu không?** Giúp phát hiện sai thứ tự.
14. **Có kiểm thử `flip(flip(f))` không?** Cùng input đã đối chiếu phải cho cùng output.
15. **Có kiểm thử `bindFirst` và `bindSecond` không?** Kết quả phải bằng gọi hàm gốc với fixed argument.
16. **Có phân biệt `curry(f)(a)(b)` với `flipCurried` không?** Cú pháp gọi và kiểu khác nhau.
17. **Có suy luận đúng về `compose`/`andThen` không?** Đừng nhầm đảo tham số với đảo stage.
18. **Đầu ra/đầu vào của các stage có khớp kiểu không?** Flip không sửa được mọi type mismatch.

### 23.3. Kiểm tra dữ liệu được capture và hiệu ứng

19. **Config đã được validate ở đúng thời điểm chưa?** Fail-fast hay deferred phải được công bố.
20. **Config là primitive/immutable value hay mutable reference?** Capture không tự deep-copy.
21. **Có alias nào còn được phép sửa config không?** Tránh hidden mutable dependency.
22. **Có nested mutable object trong List/Map snapshot không?** `List.copyOf` chỉ bảo vệ cấu trúc.
23. **Một batch cần cùng phiên bản policy không?** Capture snapshot một lần ở ranh giới batch.
24. **Callback có thể chạy lười hoặc short-circuit không?** Không đặt side effect bắt buộc trong intermediate `map`.
25. **Callback có thể chạy song song không?** Hàm chuyên biệt nên non-interfering/thread-safe theo contract.
26. **Biểu thức đối số có side effect không?** Đổi thứ tự lời gọi có thể đổi thứ tự đánh giá.
27. **Có exception phụ thuộc thời điểm khởi tạo/call không?** Kiểm thử cả hai thời điểm.
28. **Factory có giữ resource handle sống lâu không?** Tránh callback dùng resource đã đóng.
29. **Cache có tính captured config/version không?** Không cache output theo mỗi data nếu kết quả còn phụ thuộc policy.
30. **Một callback được chia sẻ giữa request có giữ state mutable không?** Xem ownership và concurrency.

### 23.4. Chất lượng API, hiệu năng và bảo trì

31. **Có thể dùng một factory domain thay cho chuỗi `apply` quá dài không?** Ưu tiên code dễ đọc.
32. **Chọn `BiFunction`, `BiPredicate` hay primitive interface phù hợp chưa?** Hạn chế boxing không cần thiết.
33. **Có tạo factory lại mỗi item dù config ổn định không?** Tách setup khỏi map nếu có lợi.
34. **Khi thêm adapter có thay đổi validation không?** Giữ cùng hợp đồng lỗi và đầu ra.
35. **Khi so hiệu năng có dùng cùng ngữ nghĩa không?** Không bỏ validation, overflow checks hoặc copy bắt buộc.
36. **Có tài liệu ngắn về data-first/data-last không?** Người dùng API cần biết thứ tự.
37. **Có test để giữ backward compatibility không?** Direct và specialized phải cùng kết quả trên miền hợp lệ.
38. **Có đo được lợi ích thật khi thêm abstraction không?** Không đổi vì phong cách thuần túy.
39. **Một factory tạo closure có giữ object lớn quá lâu không?** Cân nhắc lifetime và cleanup.
40. **Có đưa constants magic vào một place có tên không?** Config/value object rõ hơn lặp lại số trong pipeline.

### 23.5. Kiểm thử và triển khai

41. **Đã test empty input và boundary values chưa?** Đặc biệt với filter, reduce, value ranges.
42. **Có test overflow hoặc số học khác thường không?** Đừng để kết quả tràn thành lỗi im lặng.
43. **Có test config sai từ lúc tạo factory không?** Đảm bảo thời điểm thất bại như tài liệu.
44. **Có test dữ liệu thay đổi qua alias sau khi tạo callback không?** Phân biệt live và snapshot.
45. **Có test một batch sử dụng đúng một policy version không?** Không suy từ việc config được đặt trước về mặt cú pháp.
46. **Có test result collection không bị sửa qua accessor không?** Nếu API hứa immutable output, phải bảo vệ.
47. **Có test trực tiếp và adapter/flip trên cùng dữ liệu không?** Bảo vệ ngữ nghĩa khi refactor.
48. **Có ghi lại mục đích đổi thứ tự tham số không?** Giải thích lợi ích chuyên biệt hóa cụ thể cho người bảo trì.

## 24. Kết luận: đổi thứ tự để biến cấu hình thành một hàm dùng lại

Trong hợp thành hàm, **thứ tự tham số là một quyết định thiết kế API**. Khi những tham số cấu hình được đặt trước, ta có thể cố định chúng rồi tạo một hàm chỉ còn nhận **dữ liệu của từng phần tử**. Hàm chuyên biệt dễ đưa vào `map`, `filter`, pipeline `andThen`/`compose`, các callback và những lớp điều phối cần một chức năng có kiểu rõ.

Những thao tác chính cần phân biệt:

```text
f(a, b)             // Hai tham số đầy đủ.

flip(f)(b, a)       // Đổi vị trí nhận tham số.

curry(f)(a)(b)      // Chuyển thành hai lần gọi một tham số.

bindFirst(f, a)(b)  // Cố định đối số thứ nhất.

bindSecond(f, b)(a) // Cố định đối số thứ hai.

f.andThen(g)(x)     // Nối hàm: g(f(x)).
```

Không có thao tác nào tự thay thế cho thao tác khác. `flip` không làm phép trừ trở thành giao hoán; currying không tự làm hàm data-first thành config-first; function composition không tự chọn config cho một `BiFunction`.

**Thực tiễn Java:** chỉ cần một factory có tên như `pricingFor(policy)` hoặc `minimumLength(8)` đôi khi đã đủ. Các helper tổng quát `flip`, `bindFirst` và `curry` rất hữu ích khi ta xây một hệ thống hàm tái sử dụng, nhưng không nên cưỡng ép mọi lời gọi trực tiếp thành chuỗi `apply` dài khó đọc.

**Thực tiễn TypeScript:** dạng `(config) => (data) => result` thường ngắn và thuận tiện, đặc biệt khi dùng trong `array.filter`, `array.map` và các helper pipeline. Tuy nhiên, cùng một quy tắc quan trọng vẫn áp dụng: **policy được nắm giữ là giá trị bất biến hay tham chiếu tới trạng thái có thể đổi?**

Cuối cùng, một lựa chọn thứ tự tham số tốt phải đi kèm **hợp đồng về tính thuần khiết, mutation, validation, lỗi và thời điểm đánh giá**. Nếu đổi thứ tự nhưng làm thay đổi thứ tự I/O, áp dụng nhiều policy version trong một batch hoặc bỏ các bước kiểm tra dữ liệu, đó không còn là refactor ngữ nghĩa an toàn.

**Điểm cốt lõi:** hãy thiết kế hàm để **chuyên biệt hóa được những dữ kiện cần dùng chung**, rồi hợp thành các phép biến đổi một đầu vào trên dữ liệu. Chỉ đổi thứ tự tham số khi nó thực sự làm API rõ hơn, dễ tái sử dụng hơn và vẫn **giữ đúng ý nghĩa nghiệp vụ**. Tư duy này kết hợp sức mạnh của hàm bậc cao với sự cẩn trọng của dữ liệu bất biến và pure functions, tạo nền tảng để phần mềm vừa linh hoạt vừa dễ suy luận.








