# Liên hệ lambda calculus với lambda có kiểu trong ngôn ngữ thực tế

**Lambda calculus** (phép tính lambda) mô tả phép tính bằng ba cấu trúc: **biến**, **định nghĩa hàm** và **áp dụng hàm**. Khi bổ sung **kiểu dữ liệu** cho biến và biểu thức, ta có cơ sở để kiểm tra liệu một hàm có được áp dụng cho đầu vào phù hợp hay không, và kết quả của phép áp dụng có kiểu gì. Ý tưởng này hiện diện trong cú pháp lambda, hàm ẩn danh, closure, hàm bậc cao và hệ thống kiểu của nhiều ngôn ngữ lập trình hiện đại.

Bài thuộc chương **Nền tảng hình thức** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là **liên hệ mô hình hình thức với mã thực tế**, trong bối cảnh tư duy lập trình hàm: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, xử lý tác dụng phụ, Functor/Monad và những đánh đổi khi thiết kế phần mềm. Ví dụ chính dùng TypeScript; Kotlin và Haskell xuất hiện để đối chiếu một vài khác biệt về cú pháp và ngữ nghĩa.

Sau bài học, người học có thể:

- Đọc một biểu thức lambda có chú thích kiểu và dịch ý nghĩa của nó sang hàm có kiểu trong một ngôn ngữ thực tế.
- Dùng ba quy tắc kiểu cơ bản để suy luận kiểu của phép áp dụng và của hàm bậc cao.
- Phân biệt **hệ lambda không kiểu**, **lambda calculus có kiểu đơn giản**, **suy luận kiểu** và **generic/polymorphism**.
- Giải thích tại sao quy tắc thay thế biểu thức trong toán học cần thận trọng khi áp dụng vào mã có trạng thái, I/O, ngoại lệ hoặc đánh giá sớm.
- Xây một pipeline hàm có kiểu, quản lý trường hợp lỗi bằng kiểu kết quả rõ ràng, đồng thời nhận ra giới hạn của bảo đảm kiểu trong chương trình chạy thật.

## 1. Cầu nối từ biểu thức lambda sang hàm của ngôn ngữ lập trình

Trong lambda calculus không kiểu (*untyped lambda calculus*), một biểu thức có dạng:

```text
M ::= x           -- biến
    | λx. M       -- định nghĩa hàm có tham số x, thân M
    | M N         -- áp dụng biểu thức M cho đối số N
```

Lambda calculus có kiểu đơn giản (*simply typed lambda calculus*, viết tắt **STLC**) gắn kiểu cho tham số của phép trừu tượng hóa:

```text
λx:A. M
```

Đọc là: “Hàm nhận một giá trị `x` có kiểu `A`, rồi tính biểu thức `M`”. Nếu `M` có kiểu `B` trong môi trường biết `x:A`, toàn bộ hàm có kiểu **`A → B`**.

Ba khái niệm này có cách biểu diễn rất gần trong TypeScript:

| Lambda calculus | Cú pháp TypeScript | Ý nghĩa |
| --- | --- | --- |
| `x` | `x` | Truy cập một biến trong phạm vi hợp lệ. |
| `λx:A. M` | `(x: A): B => M` | Tạo hàm nhận `A`, trả `B`; kiểu trả về thường có thể suy luận. |
| `M N` | `m(n)` | Gọi hàm `m` với đối số `n`. |
| `λx:A. λy:B. M` | `(x: A) => (y: B) => M` | Hàm nhận `x`, rồi trả hàm nhận `y`. |
| `λf:(A→B). λx:A. f x` | `(f: (x: A) => B) => (x: A) => f(x)` | Một hàm nhận hàm khác làm đối số. |

Ví dụ đơn giản:

```ts
const increment = (x: number): number => x + 1;

const result = increment(5);
// result === 6
```

Ta có thể đọc tương tự biểu thức hình thức:

```text
(λx:Number. x + 1) 5
→β 5 + 1
→ 6
```

Ở đây `Number`, hằng `5` và phép cộng `+` là những **phần mở rộng minh họa**. STLC tối giản chỉ cần kiểu cơ sở được giả định, kiểu hàm và quy tắc áp dụng; nó không tự có sẵn toàn bộ số học JavaScript.

**Điểm quan trọng:** cú pháp mũi tên `=>` gợi nhớ phép trừu tượng hóa lambda, nhưng **hàm JavaScript có thêm ngữ nghĩa runtime** như trạng thái có thể thay đổi, ngoại lệ, đối tượng, `this`, bất đồng bộ và I/O. Không thể đồng nhất hoàn toàn một arrow function JavaScript với biểu thức lambda thuần.

## 2. Kiểu hàm `A → B` mô tả điều gì?

Nếu một hàm có kiểu `A → B`, ta hiểu nó được thiết kế để nhận đầu vào kiểu `A` và trả giá trị kiểu `B`, theo các quy tắc vận hành và giả định của ngôn ngữ.

Ví dụ trong TypeScript:

```ts
type Predicate<T> = (value: T) => boolean;

type TextLength = (text: string) => number;

const isLong: Predicate<string> = text => text.length > 10;
const length: TextLength = text => text.length;
```

Kiểu hàm cho phép ta suy luận những phép áp dụng phù hợp:

```ts
length("lambda");  // 6
// length(123);   // Lỗi kiểu: 123 không phải string.
```

Một hàm trả về hàm cũng có kiểu hàm ở đầu ra:

```ts
const add = (a: number) =>
  (b: number): number => a + b;

const addFive = add(5);  // addFive: (b: number) => number
addFive(7);              // 12
```

Kiểu tương ứng là:

```text
add : Number → (Number → Number)
```

Theo quy ước, dấu mũi tên kiểu **kết hợp về bên phải**:

```text
A → B → C  ≡  A → (B → C)
```

Vì vậy, `A → B → C` là một hàm nhận `A` và trả **hàm từ `B` sang `C`**. Nó không đồng nghĩa `((A → B) → C)` và cũng không hoàn toàn đồng nghĩa một hàm nhận một tuple `(A, B)`.

```ts
const curried = (a: number) => (b: number) => a + b;
const tupled = ([a, b]: readonly [number, number]) => a + b;
const multiArg = (a: number, b: number) => a + b;

curried(2)(3);    // 5
tupled([2, 3]);   // 5
multiArg(2, 3);   // 5
```

Các hàm trên cùng tính phép cộng nhưng có **kiểu giao diện và cách gọi khác nhau**. Currying đặc biệt hữu ích khi muốn cố định một phần tham số rồi truyền hàm kết quả vào `map`, `filter` hoặc `compose`.

## 3. Ba quy tắc suy luận kiểu cốt lõi

STLC dùng một **môi trường kiểu** (typing context) ký hiệu `Γ` (*Gamma*), chứa thông tin kiểu cho các biến đang trong phạm vi. Mệnh đề:

\[
\Gamma \vdash M : A
\]

đọc là: “Trong môi trường kiểu `Γ`, biểu thức `M` có kiểu `A`”.

### Quy tắc biến (T-Var)

Nếu môi trường đã ghi nhận `x` có kiểu `A`, ta có thể dùng `x` như một biểu thức kiểu `A`:

\[
\frac{x:A \in \Gamma}{\Gamma \vdash x : A}
\]

### Quy tắc tạo hàm (T-Abs)

Nếu đặt giả thiết `x:A` giúp kiểm tra thân `M` có kiểu `B`, thì hàm nhận `x` có kiểu `A → B`:

\[
\frac{\Gamma,x:A \vdash M:B}
     {\Gamma \vdash (\lambda x:A.M):A\to B}
\]

### Quy tắc áp dụng hàm (T-App)

Nếu `M` là một hàm từ `A` sang `B` và đối số `N` có kiểu `A`, thì `M N` có kiểu `B`:

\[
\frac{\Gamma \vdash M:A\to B \qquad \Gamma \vdash N:A}
     {\Gamma \vdash M\,N:B}
\]

Ba quy tắc đủ để đọc phần lõi của các ví dụ lambda có kiểu. Trong ngôn ngữ thực tế còn có kiểu số, chuỗi, tuple, record, union, generic, ép kiểu, ngoại lệ và các quy tắc khác.

### Suy kiểu từng bước: hàm đồng nhất

Xét biểu thức:

\[
id_A=\lambda x:A.x
\]

1. Giả sử tham số `x` có kiểu `A`.
2. Theo T-Var, trong môi trường này biểu thức `x` có kiểu `A`.
3. Theo T-Abs, `λx:A.x` có kiểu **`A → A`**.

Nếu có `v:A`, T-App cho biết:

```text
(λx:A. x) v : A
```

### Suy kiểu từng bước: hàm nhận hàm

Xét:

```text
λf:(A → B). λx:A. f x
```

- Trong môi trường chứa `f : A → B` và `x : A`, phép áp dụng `f x` có kiểu `B`.
- Vậy `λx:A. f x` có kiểu `A → B`.
- Suy ra toàn bộ biểu thức có kiểu **`(A → B) → (A → B)`**.

Đây là trực giác hình thức phía sau một hàm bậc cao:

```ts
const applyWith = <A, B>(f: (value: A) => B) =>
  (value: A): B => f(value);

const toLabel = applyWith((value: number) => `#${value}`);
toLabel(12); // "#12"
```

Lưu ý: ký hiệu `A`, `B` trong ví dụ hình thức có thể được xem như **các kiểu đã chọn**. Việc cho một định nghĩa có thể dùng chung với **mọi kiểu `A`, `B`** là chủ đề của polymorphism, cần nói rõ ở phần sau.

## 4. Không kiểu, có kiểu, suy luận kiểu và generic khác nhau thế nào?

### Lambda calculus không kiểu

Trong lambda calculus không kiểu, không có điều kiện kiểu cấm viết biểu thức tự áp dụng:

```text
λx. x x
```

Ta có thể đưa nó vào một biểu thức tự lặp như:

```text
Ω = (λx. x x) (λx. x x)
```

Phép rút gọn β của `Ω` lại tạo chính `Ω`; đây là ví dụ quen thuộc về phép tính không kết thúc.

### Simply typed lambda calculus

STLC giới hạn cách áp dụng. Để `x x` có kiểu, `x` vừa phải có kiểu đầu vào của một hàm, vừa phải có kiểu hàm nhận chính kiểu đó. Trong hệ kiểu đơn giản hữu hạn thông thường, yêu cầu này dẫn đến phương trình kiểu dạng `A = A → B`, không có lời giải là một kiểu đơn giản hữu hạn. Vì vậy, **`λx. x x` không định kiểu được trong STLC thuần**.

Trong STLC thuần không có đệ quy tổng quát, mọi biểu thức được định kiểu đúng đều **strongly normalizing**: mọi chuỗi β-reduction kết thúc. Đó là một bảo đảm đáng chú ý của **hệ hình thức này**, không phải bảo đảm của mọi ngôn ngữ có cú pháp lambda.

### Suy luận kiểu không có nghĩa là không có kiểu

Lập trình viên thường bỏ qua chú thích kiểu khi trình biên dịch có thể suy ra:

```ts
const twice = (n: number) => n * 2;
// TypeScript suy ra kiểu (n: number) => number.

const values = [1, 2, 3];
const doubled = values.map(n => n * 2);
// Callback nhận n theo kiểu ngữ cảnh (contextual typing).
```

Hàm vẫn có kiểu được kiểm tra. Việc **suy luận** là phương thức tìm kiểu, không phải cơ chế bỏ qua kiểm tra kiểu.

### Generic/polymorphism mở rộng khả năng tái sử dụng

Một hàm đồng nhất có thể dùng ở nhiều kiểu:

```ts
const identity = <T,>(value: T): T => value;

const a = identity(42);       // number
const b = identity("lambda"); // string
```

Đây là **generic function** trong TypeScript. Trong ký hiệu hình thức gần với **System F** (hệ lambda đa hình), ta có thể diễn đạt ý tưởng bằng lượng từ kiểu:

\[
\forall A.\; A \to A
\]

Đừng nhầm `∀A. A → A` với **một kiểu `A → A` cố định** trong STLC đơn giản. System F thêm khả năng trừu tượng hóa/áp dụng **theo kiểu**, vượt ra ngoài STLC cơ bản.

Một bảng đối chiếu:

| Khái niệm | Câu hỏi | Ý nghĩa thực tế |
| --- | --- | --- |
| Untyped lambda calculus | Biểu thức được tạo từ những cấu trúc nào và rút gọn thế nào? | Nghiên cứu phép tính không dựa vào bộ kiểm tra kiểu. |
| STLC | Hàm nhận và trả kiểu gì? | Giải thích T-Var, T-Abs, T-App và bảo đảm của mô hình thuần. |
| Type inference | Trình biên dịch có thể suy ra kiểu mà không cần viết hết không? | Giảm chú thích dư thừa, vẫn giữ kiểm tra kiểu. |
| Generic/polymorphism | Một hàm có thể dùng trên nhiều kiểu không? | Tái sử dụng hàm đồng nhất, `map`, `compose` qua nhiều kiểu. |
| Runtime validation | Dữ liệu thực sự từ bên ngoài có đúng hợp đồng không? | Kiểm tra JSON, API, người dùng; hệ kiểu tĩnh không tự thay thế. |

## 5. Lambda có kiểu trong TypeScript, Kotlin và Haskell

Cùng ý tưởng “tăng số nguyên lên một” có cú pháp khác nhau.

### TypeScript

```ts
const increment = (x: number): number => x + 1;
```

`number` trong JavaScript là kiểu số theo runtime với những giá trị như `NaN`, `Infinity`, không phải tập số nguyên toán học. Chú thích kiểu TypeScript bị xóa khi biên dịch thành JavaScript và không tự thêm kiểm tra dữ liệu runtime.

### Kotlin

```kotlin
val increment: (Int) -> Int = { x -> x + 1 }
```

Kiểu hàm `(Int) -> Int` diễn tả nhận `Int`, trả `Int`. Kotlin là ngôn ngữ strict trong đánh giá thông thường và hỗ trợ lambda cùng closure; cần xét chính sách tràn số `Int` của runtime khi suy luận về số học.

### Haskell

```haskell
increment :: Int -> Int
increment = \x -> x + 1
```

Ký hiệu `\x -> ...` tương ứng biểu thức lambda. Haskell nổi bật với đánh giá **không nghiêm ngặt** (*non-strict*) mặc định; hệ kiểu và ngữ nghĩa đánh giá khác đáng kể so với JavaScript/Kotlin. Haskell cũng có đệ quy, các giá trị không kết thúc (*bottom*) và cơ chế cho hiệu ứng, vì vậy có kiểu hàm **không đồng nghĩa** mọi hàm luôn trả kết quả hữu hạn.

**Cùng kiểu hàm không có nghĩa cùng cách chạy.** Để so sánh hành vi, cần biết quy tắc số học, đánh giá, xử lý ngoại lệ, hiệu ứng và hợp đồng của từng ngôn ngữ.

## 6. Phạm vi biến, closure và phép đổi tên α

Trong lambda calculus, lambda liên kết một biến vào phần thân của nó. Ví dụ:

```text
λx:A. λy:B. x
```

Hàm nhận `x`, sau đó nhận `y`, rồi trả `x`. Tên `x` và `y` không quan trọng nếu đổi tên **an toàn**:

```text
λa:A. λb:B. a
```

Hai biểu thức trên là **α-equivalent** (tương đương α).

Nhưng đổi tên tùy tiện có thể làm một biến tự do bị một lambda khác bắt (*variable capture*). Với biểu thức:

```text
(λx. λy. x) y
```

Nếu thay `x` bằng `y` một cách máy móc, ta nhận `λy. y`, trong đó `y` vừa bị liên kết sai. Cần đổi tên biến liên kết ở trong trước:

```text
(λx. λy. x) y
≡α (λx. λz. x) y
→β λz. y
```

`y` trong kết quả vẫn **tự do**, đúng nghĩa của đối số ban đầu.

### Closure thực tế giữ môi trường như thế nào?

```ts
const makeAdder = (offset: number) =>
  (value: number): number => value + offset;

const addTen = makeAdder(10);
addTen(5); // 15
```

Hàm được trả về sử dụng `offset` thuộc phạm vi bên ngoài nó. Đây là **closure**: hàm đi cùng quyền truy cập vào những liên kết biến trong môi trường lexical của nó.

Trong JavaScript, closure cũng có thể quan sát **biến có thể thay đổi**:

```ts
let rate = 0.1;
const total = (price: number) => price * (1 + rate);

total(100); // 110
rate = 0.2;
total(100); // 120
```

Cùng đối số `100` lại cho kết quả khác do môi trường đã thay đổi. Hàm này **không thuần** theo nghĩa phụ thuộc đầu vào tường minh. Lambda calculus thuần không có thao tác gán biến như `rate = 0.2`; khi chuyển sang ngôn ngữ thật, phải xét thêm môi trường và hiệu ứng.

Một cách thiết kế rõ hợp đồng hơn:

```ts
const calculateTotal = (
  price: number,
  rate: number
): number => price * (1 + rate);

calculateTotal(100, 0.1); // 110
calculateTotal(100, 0.2); // 120
```

Ở đây điều quyết định kết quả được truyền thành tham số. Cách này hỗ trợ **referential transparency** khi các phép toán liên quan không có tác dụng phụ khác.

## 7. Phép β trong toán học và tác dụng phụ khi chạy chương trình

Quy tắc tính toán trung tâm của lambda calculus thuần:

\[
(\lambda x.M)\;N \longrightarrow_{\beta} M[x := N]
\]

`M[x := N]` là phép **thay thế tránh bắt biến**, không phải tìm và thay chuỗi tùy tiện. Trong một hệ thuần, phép β là công cụ cơ bản để suy luận về ý nghĩa biểu thức.

Ví dụ:

```text
(λx. x) a
→β a
```

Và:

```text
(λx. x x) v
→β v v
```

Nhưng phép thay thế hình thức **không thể áp dụng bừa bãi như một phép tối ưu hóa mã nguồn** ở ngôn ngữ eager có hiệu ứng.

Xét TypeScript:

```ts
let counter = 0;

const next = (): number => {
  counter += 1;
  return counter;
};

const twice = (x: number): number => x + x;

const first = twice(next());
// next() chạy đúng một lần: counter = 1, first = 2.

counter = 0;
const second = next() + next();
// next() chạy hai lần: 1 + 2 = 3.
```

Trong mô hình thay thế cú pháp đơn giản, ta có thể thấy `twice(next())` giống `next() + next()`. Nhưng trên JavaScript **đánh giá đối số trước khi gọi hàm**, phiên bản ban đầu gọi `next()` một lần; phiên bản thay thế chạy nó hai lần. Vì `next()` có tác dụng phụ, hai chương trình **không tương đương quan sát được**.

Ngay cả khi phép tính thuần, thay đổi chiến lược đánh giá cũng có thể đổi **chi phí**, và trong hệ có biểu thức không kết thúc còn có thể đổi **khả năng kết thúc**.

**Nguyên tắc thiết kế:** tính thay thế của lambda calculus là công cụ suy luận mạnh khi đã xác định rõ **ngữ nghĩa và điều kiện áp dụng**. Trong ngôn ngữ có trạng thái, ngoại lệ, I/O và đánh giá sớm, trình biên dịch và lập trình viên cần bảo toàn những quan sát liên quan, không suy luận chỉ từ một bước β của mô hình thuần.

## 8. η-equivalence và giới hạn của “hai hàm giống nhau”

Ở mức trực giác, nếu `f` là một hàm và `x` không tự do trong `f` thì:

\[
\lambda x. f\,x \equiv_{\eta} f
\]

Điều này gọi là **η-equivalence**: một hàm chỉ nhận tham số rồi chuyển thẳng tham số cho hàm khác thường có cùng **hành vi đầu vào–đầu ra** như hàm gốc, trong mô hình phù hợp.

Tuy nhiên, trong JavaScript:

```ts
const f = (x: number): number => x + 1;
const wrapped = (x: number): number => f(x);

f(2) === wrapped(2); // true
f === wrapped;       // false: đây là hai đối tượng hàm khác nhau.
```

Nếu quan sát **danh tính đối tượng hàm** thì hai biểu thức không thay thế được cho nhau. Wrapper còn có thể ảnh hưởng đến `this`, số tham số quan sát được, stack trace, metadata hay hành vi của một API cụ thể. Với hàm có hiệu ứng, điều kiện tương đương còn chặt chẽ hơn.

Vì thế, η-equivalence là kết luận trong **mô hình ngữ nghĩa đã chọn**; đừng suy ra hai giá trị hàm JavaScript luôn hoàn toàn giống nhau ở mọi quan sát runtime.

## 9. Hợp thành hàm có kiểu: một ví dụ quan trọng

Hợp thành hai hàm có thể viết bằng lambda calculus:

\[
compose = \lambda f:(B\to C).\lambda g:(A\to B).\lambda x:A.f(g\,x)
\]

Với từng kiểu `A`, `B`, `C` đã chọn, ta suy được:

\[
compose : (B \to C) \to (A \to B) \to A \to C
\]

Giải thích:

1. `x` có kiểu `A`, còn `g` có kiểu `A → B`, nên `g x` có kiểu `B`.
2. `f` có kiểu `B → C`, nên `f (g x)` có kiểu `C`.
3. Vì vậy `λx:A. f(g x)` có kiểu `A → C`.
4. Trừu tượng hóa thêm `g` rồi `f` cho ra kiểu của `compose`.

Một phiên bản generic TypeScript:

```ts
function compose<A, B, C>(
  outer: (value: B) => C,
  inner: (value: A) => B
): (value: A) => C {
  return value => outer(inner(value));
}

const trim = (value: string): string => value.trim();
const length = (value: string): number => value.length;

const trimmedLength = compose(length, trim);

trimmedLength("  lambda  "); // 6
```

Trong lần gọi này:
- `A = string` là miền đầu vào của `trim`.
- `B = string` là kết quả của `trim` và đầu vào của `length`.
- `C = number` là kết quả cuối.

Phần quan trọng của kiểu hóa không nằm ở tên `compose`, mà ở **khớp kiểu đầu ra của hàm bên trong với kiểu đầu vào của hàm bên ngoài**.

```ts
const isPositive = (n: number): boolean => n > 0;

// compose(trim, isPositive);
// Lỗi kiểu: isPositive trả boolean, nhưng trim cần string.
```

Giới hạn: kiểm tra kiểu có thể chặn bất tương thích **kiểu tĩnh**, nhưng không chứng minh nghiệp vụ đúng. Chẳng hạn `(n: number) => n / 0` vẫn có kiểu `number => number` trong TypeScript; chữ ký không tự nói gì về giá trị hữu hạn hoặc trường hợp `NaN`.

## 10. Hàm có kiểu, dữ liệu bất biến và kiểu dữ liệu mở rộng

STLC cơ bản chỉ có biến, lambda và ứng dụng; các ngôn ngữ thực tế cần thêm kiểu dữ liệu để xây ứng dụng: số, chuỗi, record, tuple, danh sách, **kiểu tổng** (*sum type*) và nhiều cấu trúc khác.

### Mã hóa hợp đồng bằng record và tham số readonly

```ts
type InvoiceLine = Readonly<{
  sku: string;
  unitPrice: number;
  quantity: number;
}>;

const amount = (line: InvoiceLine): number =>
  line.unitPrice * line.quantity;

const total = (lines: readonly InvoiceLine[]): number =>
  lines.map(amount).reduce((sum, value) => sum + value, 0);
```

`amount` có kiểu hàm:

```text
InvoiceLine → number
```

`total` có kiểu:

```text
ReadonlyArray<InvoiceLine> → number
```

Các chữ ký và `readonly` giúp mô tả **quyền sửa dữ liệu theo kiểu tĩnh**. Nhưng `readonly` trong TypeScript không đóng băng dữ liệu khi chạy; hơn nữa những hàm khác vẫn có thể giữ tham chiếu tới đối tượng ban đầu và thay đổi nó. Tính thuần là tính chất **hành vi**, cần xét toàn bộ phụ thuộc và hiệu ứng, không chỉ đọc từ chữ ký.

### Kiểu tổng cho các kết quả có thể thất bại

Một phép tính ngoài đời có thể không áp dụng được cho mọi đầu vào. Nếu mảng rỗng được chấp nhận, hàm “lấy phần tử đầu tiên” không thể hứa luôn có `T`. Có thể diễn đạt kết quả theo hai nhánh:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

function first<T>(items: readonly T[]): Option<T> {
  for (const item of items) {
    return { tag: "some", value: item };
  }

  return { tag: "none" };
}

first([5, 6]); // { tag: "some", value: 5 }
first([]);     // { tag: "none" }
```

Kiểu:

```text
first : List<T> → Option<T>
```

truyền đạt việc **thiếu kết quả là một giá trị được định nghĩa**, không phải ngoại lệ bất ngờ. Đây là ví dụ mở rộng mô hình hàm bằng kiểu dữ liệu có cấu trúc; STLC tối giản không có sẵn kiểu tổng `Option`.

### `Result` diễn đạt lý do thất bại

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type PriceError = "EMPTY_INPUT" | "NOT_POSITIVE_FINITE";

function parsePositivePrice(
  raw: string
): Result<number, PriceError> {
  const text = raw.trim();

  if (text.length === 0) {
    return { ok: false, error: "EMPTY_INPUT" };
  }

  const value = Number(text);

  if (!Number.isFinite(value) || value <= 0) {
    return { ok: false, error: "NOT_POSITIVE_FINITE" };
  }

  return { ok: true, value };
}

parsePositivePrice("100");  // { ok: true, value: 100 }
parsePositivePrice("-10");  // { ok: false, error: "NOT_POSITIVE_FINITE" }
parsePositivePrice("abc");  // { ok: false, error: "NOT_POSITIVE_FINITE" }
```

Hàm có kiểu `string → Result<number, PriceError>` và diễn đạt rõ đầu ra trong hai trường hợp. Việc trả `Result` **không tự chứng minh** một hàm khác, đặc biệt hàm có đệ quy/I/O, sẽ kết thúc trên mọi đầu vào. Nó chỉ làm **các trường hợp thất bại đã mô hình hóa** trở thành một phần của hợp đồng kiểu.

## 11. Khi kiểu không đủ: hiệu ứng, I/O và bất đồng bộ

Trong mô hình lambda calculus thuần, việc thay thế một biểu thức bằng biểu thức tương đương rất thuận tiện để suy luận. Nhưng một ứng dụng thật phải đọc file, lưu đơn hàng, gọi API, lấy thời gian hiện tại hoặc thay đổi giao diện.

Kiểu hàm thông thường `A → B` **không nói đầy đủ** hàm có gây hiệu ứng hay không:

```ts
const pureDouble = (n: number): number => n * 2;

let lastDouble = 0;
const effectfulDouble = (n: number): number => {
  lastDouble = n * 2;
  return lastDouble;
};
```

Cả hai hàm có chữ ký `(number) => number`; hàm thứ hai **sửa trạng thái bên ngoài** nên không thuần.

Một cách tổ chức là giữ phần tính toán thuần, sau đó điều phối I/O ở ranh giới:

```ts
type SaveError = PriceError | "SAVE_FAILED";

const addVat = (price: number, rate: number): number =>
  price * (1 + rate);

async function calculateAndSavePrice(
  raw: string,
  save: (price: number) => Promise<void>
): Promise<Result<number, SaveError>> {
  const parsed = parsePositivePrice(raw);

  if (!parsed.ok) {
    return parsed;
  }

  const finalPrice = addVat(parsed.value, 0.1);

  try {
    await save(finalPrice);
    return { ok: true, value: finalPrice };
  } catch {
    return { ok: false, error: "SAVE_FAILED" };
  }
}
```

- `parsePositivePrice` và `addVat` là phần biến đổi giá trị, dễ kiểm thử riêng.
- `calculateAndSavePrice` có hiệu ứng qua hàm `save` được truyền vào, được viết để điều phối các bước.
- `Promise<Result<...>>` cho biết hàm **trả về một Promise** mà khi hoàn tất thành công sẽ chứa `Result`; nó không tự bảo đảm dịch vụ sẽ phản hồi, không có timeout, hoặc không thể có lỗi runtime khác.

Một số ngôn ngữ và thư viện dùng hệ **effect**, cấu trúc `IO`, `Task`, `Result` hoặc kiểu hàm đặc biệt để mô tả thao tác có hiệu ứng. Đây là những **phần mở rộng thiết kế**, chứ không phải mọi vấn đề hiệu ứng đều được STLC đơn giản giải quyết tự động.

### Liên hệ Functor và Monad

Khi một giá trị nằm trong ngữ cảnh như `Option<T>` hoặc `Result<T, E>`, thao tác kiểu `map` cho phép **áp dụng một hàm** lên giá trị thành công mà vẫn giữ ngữ cảnh. Ý tưởng này liên quan đến **Functor**. Khi muốn nối các bước cùng có thể thất bại, thao tác kiểu `flatMap`/`bind` giúp tránh lồng nhiều lớp ngữ cảnh; đây là trực giác khi bắt đầu học **Monad**.

Hai khái niệm đó bổ sung **cấu trúc, phép toán và quy luật** ngoài kiểu hàm cơ bản. Việc `map` có kiểu hợp lệ không tự chứng minh một kiểu dữ liệu thỏa luật Functor; việc đặt tên `flatMap` không tự làm một cấu trúc thành Monad. Các quy luật cần được phát biểu và kiểm tra trong mô hình tương ứng.

## 12. Đệ quy, totality và đánh giá sớm/lười

Trong STLC thuần, không có một toán tử đệ quy tổng quát tùy ý. Khi ngôn ngữ cho phép đệ quy tổng quát, tính **kết thúc** không còn được bảo đảm chỉ nhờ kiểu của hàm.

```ts
const loop = (n: number): number => loop(n);

const value: number = 10;
// loop(value); // Không trả về bình thường; thường tràn ngăn xếp.
```

`loop` có kiểu `number → number` hợp lệ trong TypeScript, nhưng không trả kết quả cho các lời gọi thông thường. Bởi vậy:

- **Well-typed**: biểu thức phù hợp các quy tắc kiểu được áp dụng.
- **Total**: biểu thức có kết quả xác định và kết thúc trên toàn bộ miền công bố.
- **Pure**: biểu thức không có tác dụng phụ quan sát được và kết quả phụ thuộc đầu vào tường minh.

Đây là **ba tiêu chí khác nhau**. Một hàm có thể có kiểu, thuần theo nghĩa không sửa trạng thái ngoài, nhưng vẫn không kết thúc.

### Eager và lazy ảnh hưởng tới phép áp dụng

Xét biểu thức hình thức:

```text
(λx:A. k) Ω
```

Giả sử `k` không dùng `x`. Trong lambda calculus không kiểu, nếu áp dụng **normal order** (rút gọn redex ngoài cùng trước), biểu thức có thể trả `k` mà không cần đánh giá `Ω`. Với **call by value**, đối số `Ω` được tính trước nên phép tính không kết thúc.

Trong ngôn ngữ eager như JavaScript, có thể diễn đạt sự trì hoãn tường minh bằng *thunk*:

```ts
function expensive(): number {
  console.log("Đã tính expensive");
  return 99;
}

const keepFirst = (
  a: number,
  unused: number
): number => a;

keepFirst(1, expensive()); // Gọi expensive trước khi vào keepFirst.

const keepFirstDeferred = (
  a: number,
  unused: () => number
): number => a;

keepFirstDeferred(1, () => expensive());
// Không gọi expensive vì thunk không bị yêu cầu.
```

Ở đây kiểu `() => number` cho biết **một hàm không nhận tham số, trả số khi được gọi**, nhưng không thể hiện nó sẽ được gọi bao nhiêu lần hoặc có được memoize hay không. Không nên nhầm thunk, generator và call-by-need: cả ba có thể trì hoãn công việc, nhưng cơ chế chia sẻ và thứ tự thực thi khác nhau.

**Kiểu và chiến lược đánh giá là hai chiều khác nhau.** Một biểu thức lambda có kiểu vẫn có thể được chạy theo mô hình eager hoặc lazy tùy ngôn ngữ, thư viện và API. Cần xem ngữ nghĩa cụ thể khi suy luận về hiệu năng và tác dụng phụ.

## 13. TypeScript bảo đảm gì và chưa bảo đảm gì?

TypeScript rất hữu ích để nối kiểu hàm với mã thực tế, nhưng không phải một hiện thực trực tiếp của STLC thuần.

| Vấn đề | TypeScript có thể giúp | Giới hạn phải nhớ |
| --- | --- | --- |
| Kiểu tham số và kết quả | Bắt nhiều lỗi gọi nhầm kiểu tại thời điểm kiểm tra. | Kiểu bị xóa khi chạy; JavaScript runtime không thực thi chú thích kiểu. |
| Generic | Biểu diễn hàm hoạt động trên nhiều kiểu dữ liệu. | Không đồng nghĩa với mọi tính chất của System F hoặc chứng minh toán học. |
| Union có nhãn | Buộc người gọi xét `ok`/`error` qua phân nhánh kiểu. | Người lập trình vẫn có thể bỏ qua kết quả hoặc vượt kiểm tra kiểu. |
| `readonly` | Hạn chế sửa dữ liệu ở cấp kiểu. | Không đóng băng runtime, và có thể không bảo đảm bất biến sâu. |
| `unknown` | Yêu cầu kiểm tra/narrowing trước khi dùng như kiểu cụ thể. | Việc kiểm tra có đúng và đầy đủ hay không vẫn là trách nhiệm mã nguồn. |
| `any`, ép kiểu `as` | Cho phép tương tác với mã không có kiểu hoặc khẳng định kiểu. | Có thể bỏ qua hoặc làm mất các bảo đảm của bộ kiểm tra. |
| Hàm `A → B` | Mô tả cách gọi và kiểu kết quả. | Không chứng minh không có I/O, luôn kết thúc, không ném lỗi hoặc thỏa bất biến nghiệp vụ. |

**Ví dụ dữ liệu runtime:**

```ts
function isUserRecord(value: unknown): value is {
  id: string;
  active: boolean;
} {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const record = value as Record<string, unknown>;

  return typeof record.id === "string" &&
    typeof record.active === "boolean";
}

function describeUser(input: unknown): string {
  if (!isUserRecord(input)) return "Dữ liệu không hợp lệ";

  return input.active ? `Đang hoạt động: ${input.id}` : "Ngừng hoạt động";
}
```

Kiểu `unknown` buộc ta kiểm tra trước khi coi dữ liệu ngoài là đối tượng đã xác thực. Đây là phương pháp tiếp cận ranh giới dữ liệu thực tế; chú thích `(input: User)` đơn thuần không khiến JSON từ mạng tự phù hợp với kiểu `User`.

**Hạn chế của ví dụ:** `isUserRecord` chỉ kiểm tra các trường được sử dụng. Nếu nghiệp vụ yêu cầu `id` khác rỗng, kiểm tra đó phải được bổ sung. Hệ thống kiểu diễn tả những giả định ta **đã mô hình hóa**, không suy ra yêu cầu nghiệp vụ chưa được nói ra.

## 14. Một ví dụ tích hợp: pipeline có kiểu, thuần ở lõi

Giả sử có nhiều chuỗi giá nhập vào; ta muốn lấy các giá dương hữu hạn, tính sau thuế và lấy tổng. Hàm nhỏ và kiểu dữ liệu giúp suy luận từng bước.

```ts
type ValidPrice = Readonly<{
  raw: string;
  value: number;
}>;

function parsePrice(raw: string): Option<ValidPrice> {
  const parsed = parsePositivePrice(raw);

  return parsed.ok
    ? { tag: "some", value: { raw, value: parsed.value } }
    : { tag: "none" };
}

const addTax = (rate: number) =>
  (price: number): number => price * (1 + rate);

function sumValidPrices(
  inputs: readonly string[],
  rate: number
): number {
  const withTax = addTax(rate);

  return inputs
    .map(parsePrice)
    .filter(
      (result): result is Readonly<{
        tag: "some";
        value: ValidPrice;
      }> => result.tag === "some"
    )
    .map(result => withTax(result.value.value))
    .reduce((sum, price) => sum + price, 0);
}

sumValidPrices(["100", "-2", "50"], 0.1); // 165
```

Chuỗi biến đổi:

```mermaid
flowchart LR
    A["string[]"] --> B["map(parsePrice)"]
    B --> C["Option<ValidPrice>[]"]
    C --> D["filter(some)"]
    D --> E["ValidPrice thành công"]
    E --> F["map(addTax(rate))"]
    F --> G["reduce(sum, 0)"]
    G --> H["number"]
```

Nhìn theo góc độ lambda calculus và thiết kế kiểu:

1. **Các biến đổi đều là hàm:** `parsePrice`, `addTax`, callback của `map` và `filter`.
2. **Hàm bậc cao:** `map`, `filter`, `reduce` nhận hàm làm đối số; `addTax` trả một hàm.
3. **Khớp kiểu:** kết quả của mỗi bước có kiểu phù hợp cho bước tiếp theo, và type guard giúp loại bỏ nhánh `none` một cách tường minh.
4. **Lõi tính toán thuần theo hợp đồng:** không sửa mảng đầu vào hoặc trạng thái dùng chung; có thể kiểm thử bằng dữ liệu và kết quả.
5. **Đánh đổi:** bản minh họa ưu tiên dễ đọc và kiểu rõ ràng; `map`/`filter` tạo mảng trung gian trong JavaScript. Với dữ liệu rất lớn, có thể cân nhắc một vòng lặp thuần trong phạm vi cục bộ hoặc iterator lazy và đo hiệu năng.
6. **Giới hạn số học:** `number` có sai số dấu phẩy động. Trong bài toán tiền tệ thực tế cần cách biểu diễn số tiền/đơn vị và làm tròn phù hợp, cũng như kiểm tra kết quả hữu hạn.

Pipeline này có cấu trúc gần với phép hợp thành toán học, nhưng không “trở thành STLC” chỉ vì có arrow function. Nó còn dựa vào danh sách, kiểu tổng, số học JavaScript, generic và các quy tắc chạy của runtime.

## 15. Những ngộ nhận thường gặp

| Nhận định | Kết luận đúng |
| --- | --- |
| “Viết `(x: A) => ...` nghĩa là lambda calculus thuần.” | Cú pháp tương tự; JavaScript/TypeScript có nhiều khả năng và hiệu ứng ngoài mô hình lõi. |
| “Kiểu của hàm chứng minh nó không có tác dụng phụ.” | `A → B` thông thường không diễn đạt mọi hiệu ứng; hàm vẫn có thể ghi log, I/O hoặc sửa trạng thái. |
| “Suy luận kiểu nghĩa là mã không có kiểu.” | Type inference tìm và kiểm tra kiểu từ ngữ cảnh mà không cần chú thích tất cả. |
| “Mọi generic đều chỉ là STLC có tên kiểu khác.” | Generic/polymorphism đòi khả năng trừu tượng hóa theo kiểu vượt STLC đơn giản. |
| “Có kiểu đúng thì hàm luôn dừng.” | Strong normalization thuộc một số hệ hình thức; ngôn ngữ thực tế thường cho phép đệ quy và vòng lặp vô hạn. |
| “Thay lời gọi hàm bằng thân hàm luôn hợp lệ.” | Với trạng thái/I/O và eager evaluation, phép thay thế có thể làm đổi số lần gọi, thứ tự và kết quả. |
| “Hai hàm trả cùng kết quả thì có cùng danh tính.” | JavaScript phân biệt danh tính đối tượng hàm; η-equivalence cần ngữ cảnh ngữ nghĩa thích hợp. |
| “`readonly` làm dữ liệu bất biến khi chạy.” | `readonly` chủ yếu được kiểm tra ở bước kiểu, không tự đóng băng object ở runtime. |
| “`Promise<T>` là một phép tính lazy.” | Promise mô tả kết quả bất đồng bộ; việc khởi động tác vụ phụ thuộc API. |
| “Thao tác tên `flatMap` tự chứng minh một Monad.” | Cần cấu trúc và các luật tương ứng, không chỉ một hàm trùng tên. |

## 16. Bài tập tự kiểm tra và lời giải

### Bài 1. Xác định kiểu của biểu thức

Cho:

```text
λx:A. λy:B. x
```

**Đáp án:** Dùng T-Abs hai lần; phần thân `x` có kiểu `A`, nên toàn bộ biểu thức có kiểu:

\[
A \to B \to A
\]

Hàm này nhận một giá trị kiểu `A`, sau đó nhận `B` rồi trả lại giá trị `A` ban đầu.

### Bài 2. Phép áp dụng nào không khớp kiểu?

Cho:

```text
f : String → Number
g : Number → Boolean
```

Xét `g (f "abc")` và `f (g 1)`.

**Đáp án:** `g(f "abc")` hợp lệ: `f "abc" : Number`, phù hợp đầu vào của `g`, kết quả `Boolean`. `f(g 1)` không hợp lệ: `g 1 : Boolean`, còn `f` cần `String`.

### Bài 3. Vì sao `λx. x x` không định kiểu được trong STLC?

**Đáp án:** `x` phải vừa là một hàm nhận kiểu của chính `x`, vừa mang kiểu đó. Điều kiện dẫn đến đẳng thức kiểu vô hạn dạng `A = A → B`, không biểu diễn được bằng kiểu đơn giản hữu hạn của STLC thuần.

### Bài 4. Tại sao `twice(next())` không được thay máy móc thành `next() + next()`?

**Đáp án:** JavaScript đánh giá đối số `next()` một lần trước lời gọi `twice`; phiên bản thay thế đánh giá `next()` hai lần. Nếu `next` thay đổi trạng thái hoặc tạo I/O, hành vi quan sát được khác. Phép β hình thức cần được dùng trong mô hình ngữ nghĩa tương ứng.

### Bài 5. Viết hàm hợp thành có kiểu

Từ:

```ts
const trimText = (s: string): string => s.trim();
const isEmpty = (s: string): boolean => s.length === 0;
```

Tạo hàm `isBlank: string → boolean` bằng `compose`.

**Một đáp án:**

```ts
const isBlank = compose(isEmpty, trimText);

isBlank("   ");      // true
isBlank(" lambda "); // false
```

`trimText` trả `string`, chính là kiểu mà `isEmpty` nhận vào.

### Bài 6. Phân biệt kiểu, tính thuần và tính toàn phần

Cho:

```ts
let totalCalls = 0;

const countAndDouble = (n: number): number => {
  totalCalls += 1;
  return n * 2;
};

const forever = (n: number): number => forever(n);
```

**Đáp án:** Cả hai đều có kiểu `(number) => number` theo TypeScript. `countAndDouble` không thuần vì sửa biến ngoài nhưng thường kết thúc. `forever` không có tác dụng phụ ngoài rõ ràng trong thân biểu thức, nhưng không kết thúc bình thường, nên không toàn phần trên miền `number`. Chú thích kiểu không thay thế đánh giá các tính chất này.

### Bài 7. Làm rõ dữ liệu từ API

Nếu nhận JSON từ một nguồn ngoài, chữ ký `function process(user: User)` đã đủ bảo đảm thuộc tính `user.id` là chuỗi hợp lệ hay chưa?

**Đáp án:** Chưa. TypeScript không tự kiểm tra dữ liệu runtime. Cần xác thực dữ liệu chưa tin cậy, nên bắt đầu với `unknown`, viết kiểm tra hoặc dùng công cụ validation phù hợp, rồi mới đưa vào phần tính toán có kiểu.

## 17. Checklist khi chuyển từ mô hình hình thức sang mã thật

Trước khi dùng một bước suy luận của lambda calculus cho mã nguồn, hãy xác định:

1. **Biểu thức:** đang định nghĩa hàm, áp dụng hàm hay hợp thành các hàm? Có hiểu đúng thứ tự nhóm dấu ngoặc không?
2. **Kiểu:** miền đầu vào/đầu ra của mỗi hàm có khớp không? Kiểu nào được suy luận, kiểu nào được ghi rõ?
3. **Phạm vi:** biến thuộc lambda nào, có shadowing, closure hoặc trạng thái bên ngoài thay đổi không?
4. **Ngữ nghĩa:** rút gọn α/β/η áp dụng được trong mô hình nào? Khi chuyển sang runtime, điều gì là quan sát được?
5. **Hiệu ứng:** có đọc/ghi trạng thái, file, mạng, thời gian, ngẫu nhiên hoặc ném lỗi không?
6. **Đánh giá:** ngôn ngữ tính đối số sớm hay muộn, có thunk hoặc generator, có memoization không?
7. **Kết thúc:** có đệ quy, vòng lặp hoặc chờ I/O không giới hạn? Kiểu hàm có chưa phản ánh các rủi ro đó không?
8. **Dữ liệu:** dữ liệu từ bên ngoài đã được xác thực chưa? Có giá trị bất hợp lệ mà kiểu tĩnh vẫn cho phép không?
9. **Thiết kế:** có thể giữ phần tính toán thuần, đặt ranh giới tác dụng phụ rõ ràng, và đo lường chi phí của hợp thành không?

**Điều cốt lõi:** lambda calculus có kiểu cung cấp một ngôn ngữ chính xác để hiểu **hàm là gì, hàm nhận kiểu nào, áp dụng hàm cho kết quả kiểu gì**. Ngôn ngữ lập trình thực tế mở rộng mô hình này bằng dữ liệu, trạng thái, I/O, runtime và hệ kiểu phong phú. Nắm rõ điểm chung và giới hạn của mỗi mô hình giúp ta dùng kỹ thuật lập trình hàm một cách có cơ sở, thay vì cho rằng chỉ cần viết lambda hoặc có type annotation là chương trình tự động thuần, an toàn và luôn kết thúc.
