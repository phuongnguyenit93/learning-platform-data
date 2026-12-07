# Mã hóa giá trị và lựa chọn bằng hàm ở mức khái niệm

Trong phần lớn ngôn ngữ lập trình, ta quen với các giá trị có sẵn như `true`, `false`, số nguyên, cặp giá trị hay các biến thể dữ liệu. Nhưng nếu xuất phát từ một mô hình rất tối giản, chỉ có **hàm**, **tham số** và **phép áp dụng hàm**, liệu có thể biểu diễn những giá trị đó không?

Một trong những câu trả lời quan trọng của nền tảng hình thức trong *Functional Programming* là: **có thể mã hóa một giá trị bằng chính cách nó chọn hoặc kết hợp những hành động mà người sử dụng cung cấp**. Ví dụ, thay vì lưu một bit boolean, ta có thể biểu diễn “đúng” bằng một hàm luôn chọn lựa chọn thứ nhất và “sai” bằng một hàm luôn chọn lựa chọn thứ hai.

Cách tiếp cận này thường được giới thiệu qua **mã hóa Church** (*Church encoding*) trong lambda calculus. Mục đích bài học không phải thay `boolean`, `number` hay cấu trúc dữ liệu của ứng dụng bằng những hàm trừu tượng. Ta dùng mã hóa hàm để hiểu sâu hơn ba câu hỏi:

1. **Giá trị là gì?** Có thể nhận biết một giá trị thông qua cách nó ứng xử khi được sử dụng hay không?
2. **Lựa chọn là gì?** Có thể biểu diễn điều kiện, mẫu dữ liệu và các nhánh xử lý bằng cách truyền hàm hay không?
3. **Tính toán là gì?** Có thể xây dựng những phép biến đổi từ các hàm thuần, bằng hợp thành và áp dụng hàm, mà không cần thay đổi trạng thái bên ngoài hay không?

Sau bài này, bạn có thể đọc biểu thức lambda đơn giản, tự suy ra phép chọn nhánh, tạo cặp, biểu diễn số tự nhiên bằng số lần lặp, hiểu cách một kiểu dữ liệu nhiều trường hợp được “giải mã” bằng cách chọn hàm xử lý, và phân biệt rõ **ý nghĩa toán học** với **đánh giá eager/lazy trong ngôn ngữ triển khai**.

## 1. Bộ công cụ tối thiểu: biến, hàm và áp dụng hàm

Trong **lambda calculus** không kiểu ở mức cơ bản, cú pháp biểu thức có thể mô tả bằng ba dạng:

\[
e ::= x \mid (\lambda x.e) \mid (e_1\ e_2)
\]

Trong đó:

- `x` là một biến.
- `λx.e` là một hàm nhận đối số `x` và có thân `e`.
- `(e₁ e₂)` là phép áp dụng hàm `e₁` cho đối số `e₂`.

Ví dụ:

\[
I = \lambda x.x
\]

`I` là **hàm đồng nhất**, trả lại đúng giá trị nhận vào. Phép áp dụng được viết bằng khoảng trắng thay vì cặp dấu ngoặc:

\[
(\lambda x.x)\ a \;\longrightarrow_{\beta}\; a
\]

Mũi tên này biểu thị một bước **rút gọn beta** (*β-reduction*): thay những lần xuất hiện tự do của tham số trong thân hàm bằng đối số tương ứng, với quy tắc tránh “bắt nhầm” biến.

### Cú pháp của hàm nhiều tham số

Ta có thể mô tả một hàm chọn tham số đầu tiên:

\[
K = \lambda x.\lambda y.x
\]

Theo quy ước, `λx.λy.x` nghĩa là `λx.(λy.x)`; mỗi lần chỉ nhận một đối số. Phép áp dụng liên tiếp được nhóm **từ trái sang phải**:

\[
K\ a\ b = ((K\ a)\ b)
\]

Vì vậy:

\[
((\lambda x.\lambda y.x)\ a)\ b
\;\longrightarrow_{\beta}\;(\lambda y.a)\ b
\;\longrightarrow_{\beta}\;a
\]

Đây là **currying**: hàm nhận nhiều tham số có thể được mô tả thành chuỗi hàm nhận lần lượt một tham số.

~~~ts
const keepFirst = <A, B>(first: A) =>
  (_second: B): A => first;

const chooseFirst = keepFirst("trái");

console.assert(chooseFirst("phải") === "trái");
~~~

Các ví dụ TypeScript trong bài minh họa hành vi của biểu thức lambda; bản thân TypeScript có hệ thống kiểu, số nguyên, bộ nhớ và quy tắc đánh giá khác với lambda calculus thuần.

### Đổi tên tham số và tránh bắt biến

Hai hàm `λx.x` và `λz.z` chỉ khác **tên biến bị ràng buộc**; chúng tương đương theo *α-equivalence*. Khi thay biến trong rút gọn beta, đôi lúc phải đổi tên tham số để không làm thay đổi ý nghĩa:

\[
(\lambda x.\lambda y.x)\ y
\;\longrightarrow_{\beta}\; \lambda z.y
\]

Ở đây `z` là tên mới để tránh biến `y` tự do trong đối số bị ràng buộc nhầm bởi `λy`. Nếu viết máy móc thành `λy.y`, ý nghĩa đã đổi: kết quả không còn là một hàm hằng giữ giá trị `y` từ bên ngoài.

Trong ngôn ngữ lập trình thực tế, trình biên dịch hoặc runtime xử lý phạm vi biến và closure; lập trình viên thường không tự thực hiện phép thay biến thủ công. Nhưng hiểu điểm này giúp đọc phép biến đổi hình thức một cách chính xác.

## 2. Boolean như những hàm lựa chọn

Nếu chỉ có hàm, ta có thể định nghĩa hai giá trị boolean bằng hai cách chọn đối số:

\[
\begin{aligned}
\operatorname{TRUE} &= \lambda t.\lambda f.t \\
\operatorname{FALSE} &= \lambda t.\lambda f.f
\end{aligned}
\]

`TRUE` nhận hai lựa chọn và trả lựa chọn đầu; `FALSE` nhận hai lựa chọn và trả lựa chọn sau. Chính **hành vi chọn** định nghĩa ý nghĩa “đúng” và “sai”.

Ta có thể định nghĩa câu lệnh điều kiện hoàn toàn bằng áp dụng hàm:

\[
\operatorname{IF} = \lambda b.\lambda t.\lambda f.\;b\ t\ f
\]

Với điều kiện đúng:

\[
\begin{aligned}
\operatorname{IF}\ \operatorname{TRUE}\ A\ B
&= \operatorname{TRUE}\ A\ B \\
&= ((\lambda t.\lambda f.t)\ A)\ B \\
&\longrightarrow_{\beta}(\lambda f.A)\ B\\
&\longrightarrow_{\beta} A
\end{aligned}
\]

Tương tự, `IF FALSE A B` rút gọn về `B`.

**Điều quan trọng:** boolean ở đây không cần được lưu dưới dạng bit; nó “mang theo” cách chọn kết quả khi được áp dụng cho hai khả năng.

### Minh họa bằng TypeScript

~~~ts
type ChurchBool = <T>(whenTrue: T) => (whenFalse: T) => T;

const churchTrue: ChurchBool =
  <T>(whenTrue: T) => (_whenFalse: T): T => whenTrue;

const churchFalse: ChurchBool =
  <T>(_whenTrue: T) => (whenFalse: T): T => whenFalse;

const ifChurch = <T>(
  condition: ChurchBool,
  whenTrue: T,
  whenFalse: T
): T => condition(whenTrue)(whenFalse);

console.assert(ifChurch(churchTrue, "Có", "Không") === "Có");
console.assert(ifChurch(churchFalse, "Có", "Không") === "Không");
~~~

Kiểu `ChurchBool` có thể hiểu là một hàm **đa hình theo kiểu kết quả**: người sử dụng cung cấp hai giá trị cùng kiểu `T` và nhận lại một giá trị kiểu `T`. Trong mô hình thuần, hai lựa chọn chuẩn là lấy giá trị thứ nhất hoặc thứ hai. TypeScript không phải một hệ chứng minh hình thức rằng mọi đoạn mã tự nhận kiểu này đều thỏa các định luật; nó còn có ép kiểu, ngoại lệ và hiệu ứng.

### Các phép logic chỉ cần kết hợp hàm chọn

Từ định nghĩa trên, ta có thể xây dựng:

\[
\begin{aligned}
\operatorname{NOT}\ p &= p\ \operatorname{FALSE}\ \operatorname{TRUE}\\
\operatorname{AND}\ p\ q &= p\ q\ \operatorname{FALSE}\\
\operatorname{OR}\ p\ q &= p\ \operatorname{TRUE}\ q
\end{aligned}
\]

~~~ts
// Sử dụng ChurchBool, churchTrue và churchFalse đã định nghĩa.
const churchNot = (p: ChurchBool): ChurchBool =>
  <T>(yes: T) => (no: T) => p(no)(yes);

const churchAnd = (p: ChurchBool, q: ChurchBool): ChurchBool =>
  p(q)(churchFalse);

const churchOr = (p: ChurchBool, q: ChurchBool): ChurchBool =>
  p(churchTrue)(q);

const toBoolean = (p: ChurchBool): boolean => p(true)(false);

console.assert(toBoolean(churchNot(churchTrue)) === false);
console.assert(toBoolean(churchAnd(churchTrue, churchFalse)) === false);
console.assert(toBoolean(churchOr(churchFalse, churchTrue)) === true);
~~~

Ví dụ chứng minh rằng ý nghĩa logic có thể được **hợp thành từ các hàm thuần**. Không nhất thiết dùng toán tử `!`, `&&` hay `||` để mô tả hành vi chọn ở mức hình thức.

## 3. Eager evaluation thay đổi điều gì khi mã hóa điều kiện?

Trong lambda calculus, cách rút gọn biểu thức phụ thuộc vào **chiến lược đánh giá**. Còn JavaScript thông thường là ngôn ngữ đánh giá nghiêm ngặt (*eager/call by value*) đối với đối số hàm: biểu thức truyền vào hàm được đánh giá trước khi hàm có thể chọn.

~~~ts
let calls = 0;

function costly(): number {
  calls += 1;
  return 99;
}

const picked = ifChurch(churchTrue, 7, costly());

console.assert(picked === 7);
console.assert(calls === 1); // Nhánh không chọn vẫn đã chạy.
~~~

Ở đây `churchTrue` thực sự chọn `7`, nhưng `costly()` **đã được gọi** trước khi `ifChurch` nhận đủ đối số. Nếu `costly()` gọi API, ghi log hoặc ném lỗi, tác dụng phụ hoặc lỗi vẫn có thể xảy ra.

Để mô phỏng cách **chỉ đánh giá nhánh được chọn** trong JavaScript, truyền hai **thunk** (hàm không tham số), rồi chỉ gọi thunk sau khi chọn:

~~~ts
const chooseLazy = <T>(
  condition: ChurchBool,
  whenTrue: () => T,
  whenFalse: () => T
): T => condition(whenTrue)(whenFalse)();

let calls = 0;
const chosen = chooseLazy(
  churchTrue,
  () => 7,
  () => {
    calls += 1;
    return 99;
  }
);

console.assert(chosen === 7);
console.assert(calls === 0);
~~~

Trong biểu thức `condition(whenTrue)(whenFalse)()`, giá trị boolean mã hóa chỉ chọn **một hàm**; cặp dấu `()` cuối cùng mới thực thi hàm được chọn.

**Lưu ý:** việc đóng gói một tác dụng phụ vào thunk không làm nó trở thành thuần. Nó chỉ **trì hoãn** tác dụng phụ đến khi thunk được gọi. Nếu ai đó gọi thunk nhiều lần, hiệu ứng có thể xảy ra nhiều lần. Khi mô tả luật logic hoặc tối ưu phép biến đổi, cần phân biệt *giá trị được lựa chọn* với *thời điểm đánh giá những phép tính tạo ra giá trị ấy*.

## 4. Cặp giá trị được mã hóa bằng một hàm nhận bộ chọn

Không có kiểu `Pair<A, B>` xây sẵn vẫn có thể “gói” hai giá trị bằng cách tạo một hàm nhận **bộ chọn** (*selector*):

\[
\operatorname{PAIR} = \lambda a.\lambda b.\lambda s.\;s\ a\ b
\]

Khi cần thành phần đầu hoặc sau, chỉ cần cung cấp các hàm chọn tương ứng:

\[
\begin{aligned}
\operatorname{FIRST} &= \lambda p.\;p\ \operatorname{TRUE}\\
\operatorname{SECOND} &= \lambda p.\;p\ \operatorname{FALSE}
\end{aligned}
\]

Ví dụ:

\[
\begin{aligned}
\operatorname{FIRST}\ (\operatorname{PAIR}\ a\ b)
&= (\lambda s.\;s\ a\ b)\ \operatorname{TRUE}\\
&\longrightarrow_{\beta} \operatorname{TRUE}\ a\ b\\
&\longrightarrow_{\beta} a
\end{aligned}
\]

Điều tương tự cho `SECOND` trả về `b`. Đây là **mã hóa Church của cặp**: thay vì một ô nhớ chứa hai trường, cặp được xem như hàm biết giao hai thành phần cho một bộ xử lý.

### Bản minh họa có kiểu

Với TypeScript, khi hai thành phần có **kiểu khác nhau**, ta có thể cho bộ chọn là một hàm nhận `A` rồi nhận `B` và trả về `R`:

~~~ts
type ChurchPair<A, B> =
  <R>(select: (first: A) => (second: B) => R) => R;

const makeChurchPair = <A, B>(
  first: A,
  second: B
): ChurchPair<A, B> =>
  <R>(select: (a: A) => (b: B) => R): R =>
    select(first)(second);

const firstOf = <A, B>(pair: ChurchPair<A, B>): A =>
  pair((a: A) => (_b: B) => a);

const secondOf = <A, B>(pair: ChurchPair<A, B>): B =>
  pair((_a: A) => (b: B) => b);

const entry = makeChurchPair(2026, "functional");

console.assert(firstOf(entry) === 2026);
console.assert(secondOf(entry) === "functional");
~~~

Ta không dùng trực tiếp `churchTrue` làm bộ chọn trong ví dụ TypeScript vì kiểu `ChurchBool` trước đó nhận hai giá trị **cùng kiểu `T`**, còn các thành phần của `ChurchPair<A, B>` có thể khác kiểu. Hai hàm `firstOf`/`secondOf` mô phỏng đúng ý nghĩa bộ chọn trong bản mã hóa lambda không kiểu, nhưng khai báo kiểu rõ ràng hơn.

### Cặp hàm và bản ghi thông thường

| Biểu diễn | Cách truy cập | Thuận lợi | Đánh đổi |
| --- | --- | --- | --- |
| `{ first, second }` | Đọc thuộc tính | Dễ hiểu, dễ debug, dễ chuyển JSON | Dựa vào cấu trúc dữ liệu có sẵn |
| `ChurchPair<A, B>` | Truyền callback xử lý hai thành phần | Thể hiện ý tưởng “dữ liệu là cách sử dụng” | Nhiều closure, ít trực quan, khó tuần tự hóa |

Trong ứng dụng thật, `{ first, second }` thường là lựa chọn rõ ràng hơn. Mã hóa Church có giá trị lớn nhất như **công cụ hiểu cơ sở của đại số dữ liệu và hàm xử lý**.

## 5. “Lựa chọn” tổng quát: mã hóa một trong hai trường hợp

Boolean chọn giữa **hai kết quả cho sẵn**; kiểu tổng (*sum type*) chọn giữa **hai trường hợp có thể mang dữ liệu khác nhau**. Ví dụ, một phép xử lý có thể trả:

- `Left(error)`: lỗi kèm thông điệp.
- `Right(value)`: thành công kèm dữ liệu.

Trong biểu diễn tường minh của TypeScript:

~~~ts
type Result<E, A> =
  | Readonly<{ kind: "error"; error: E }>
  | Readonly<{ kind: "ok"; value: A }>;
~~~

Nếu mã hóa bằng hàm, thay vì lưu `kind` rồi `switch`, ta trả một hàm **chọn handler** của đúng trường hợp:

\[
\begin{aligned}
\operatorname{LEFT}\ a &= \lambda l.\lambda r.\;l\ a \\
\operatorname{RIGHT}\ b &= \lambda l.\lambda r.\;r\ b
\end{aligned}
\]

Trong đó `l` là hàm xử lý trường hợp trái, `r` là hàm xử lý trường hợp phải. Kết quả cuối cùng nhận được khi gọi đúng handler với giá trị chứa bên trong.

~~~ts
type ChurchEither<L, R> =
  <T>(onLeft: (value: L) => T) =>
    (onRight: (value: R) => T) => T;

const makeLeft = <L, R>(value: L): ChurchEither<L, R> =>
  <T>(onLeft: (v: L) => T) =>
    (_onRight: (v: R) => T): T => onLeft(value);

const makeRight = <L, R>(value: R): ChurchEither<L, R> =>
  <T>(_onLeft: (v: L) => T) =>
    (onRight: (v: R) => T): T => onRight(value);

const success: ChurchEither<string, number> =
  makeRight<string, number>(42);

const failure: ChurchEither<string, number> =
  makeLeft<string, number>("Đầu vào không hợp lệ");

const describe = (result: ChurchEither<string, number>): string =>
  result(
    (error) => "Lỗi: " + error
  )(
    (value) => "Giá trị: " + value
  );

console.assert(describe(success) === "Giá trị: 42");
console.assert(describe(failure) === "Lỗi: Đầu vào không hợp lệ");
~~~

Về trực giác, `ChurchEither<L, R>` hoạt động như một **`switch` được chuyển thành hàm**: giá trị được mã hóa quyết định handler nào được gọi. Việc xử lý cả hai trường hợp trở thành một phần của giao diện sử dụng giá trị.

Đây là ví dụ của một nguyên tắc rộng hơn: **một kiểu dữ liệu nhiều biến thể có thể được nhìn như cách loại bỏ/tiêu thụ các biến thể ấy** (*elimination rule*). Người sử dụng phải cung cấp một hàm xử lý tương ứng cho từng trường hợp.

### Trường hợp không có giá trị: Option

Kiểu `Option<A>` thường có hai trường hợp `None` và `Some(A)`. Ta cũng có thể mã hóa nó bằng cách chọn giữa hai handler:

~~~ts
type ChurchOption<A> =
  <R>(onNone: () => R) =>
    (onSome: (value: A) => R) => R;

const none = <A>(): ChurchOption<A> =>
  <R>(onNone: () => R) =>
    (_onSome: (value: A) => R): R => onNone();

const some = <A>(value: A): ChurchOption<A> =>
  <R>(_onNone: () => R) =>
    (onSome: (value: A) => R): R => onSome(value);

const showOption = (option: ChurchOption<number>): string =>
  option(
    () => "Không có số"
  )(
    (value) => "Số: " + value
  );

console.assert(showOption(none<number>()) === "Không có số");
console.assert(showOption(some(7)) === "Số: 7");
~~~

Tương tự mã hóa điều kiện bằng thunk, các handler ở đây là **hàm**, vì vậy `onSome` không bị thực thi khi giá trị là `None` và ngược lại. Nhưng việc tạo ra chính các handler và bất kỳ hiệu ứng nào ngoài thân chúng vẫn tuân theo quy tắc đánh giá của JavaScript.

## 6. Số tự nhiên như số lần áp dụng một hàm

Một ý tưởng bất ngờ của Church encoding là **số tự nhiên không nhất thiết được lưu như chữ số hoặc bit**. Thay vào đó, số `n` có thể được biểu diễn bằng **hành động áp dụng một hàm `f` đúng `n` lần lên giá trị ban đầu `x`**:

\[
\begin{aligned}
\overline{0} &= \lambda f.\lambda x.x \\
\overline{1} &= \lambda f.\lambda x.f\ x \\
\overline{2} &= \lambda f.\lambda x.f\ (f\ x) \\
\overline{3} &= \lambda f.\lambda x.f\ (f\ (f\ x))
\end{aligned}
\]

Ký hiệu `\overline{n}` dùng để phân biệt **mã hóa Church của n** với số nguyên máy tính thông thường. Mã hóa này biểu diễn ý nghĩa “lặp một phép biến đổi `n` lần”.

Ví dụ, chọn `f(x) = x + 1` và giá trị ban đầu `0`:

\[
\overline{3}\ (\lambda x.x+1)\ 0
\;\longrightarrow_{\beta}^{*}\;
((0+1)+1)+1 = 3
\]

Hoặc chọn `f(x)` là thao tác thêm ký tự `"!"` vào chuỗi:

\[
\overline{3}\ (\lambda s.s+\texttt{"!"})\ \texttt{""}
= \texttt{"!!!"}
\]

Cùng một giá trị Church `3` diễn tả **ba lần áp dụng**, bất kể phép biến đổi cụ thể là tăng số hay nối chuỗi.

### Cài đặt mô hình bằng TypeScript

~~~ts
type ChurchNat = <T>(step: (value: T) => T) => (seed: T) => T;

const zero: ChurchNat =
  <T>(_step: (value: T) => T) => (seed: T): T => seed;

const successor = (n: ChurchNat): ChurchNat =>
  <T>(step: (value: T) => T) => (seed: T): T =>
    step(n(step)(seed));

const one = successor(zero);
const two = successor(one);
const three = successor(two);

const toNumber = (n: ChurchNat): number =>
  n((value: number) => value + 1)(0);

console.assert(toNumber(zero) === 0);
console.assert(toNumber(one) === 1);
console.assert(toNumber(three) === 3);

const exclamations = three(
  (text: string) => text + "!"
)("");

console.assert(exclamations === "!!!");
~~~

Ở đây `successor` nhận một Church numeral `n` và tạo số kế tiếp bằng cách thêm **một lần gọi `step`**. Thân hàm sử dụng cùng một giá trị `n` như một phép lặp lại, không cần truy cập số nguyên nội bộ nào.

### Cộng và nhân là hợp thành các phép lặp

Tổng `m + n` có thể được hiểu là “lặp `n` lần rồi lặp tiếp `m` lần”:

\[
\operatorname{ADD} =
\lambda m.\lambda n.\lambda f.\lambda x.\;
m\ f\ (n\ f\ x)
\]

Tích `m \times n` có thể được hiểu là “lặp `m` lần một phép biến đổi vốn lặp `n` lần”:

\[
\operatorname{MUL} =
\lambda m.\lambda n.\lambda f.\;
m\ (n\ f)
\]

~~~ts
// Dùng ChurchNat, zero, one, two, three và toNumber ở trên.
const add = (m: ChurchNat, n: ChurchNat): ChurchNat =>
  <T>(step: (value: T) => T) => (seed: T): T =>
    m(step)(n(step)(seed));

const multiply = (m: ChurchNat, n: ChurchNat): ChurchNat =>
  <T>(step: (value: T) => T) => (seed: T): T =>
    m(n(step))(seed);

console.assert(toNumber(add(one, two)) === 3);
console.assert(toNumber(multiply(two, three)) === 6);
console.assert(toNumber(multiply(zero, three)) === 0);
~~~

Nhìn theo mô hình hàm, `ADD` và `MUL` không cần thuật toán cộng/nhân số nguyên của máy; chúng được mô tả từ **phép áp dụng** và **hợp thành**. Trong mã TypeScript, phép cộng `+` chỉ xuất hiện ở bước **giải mã** `toNumber` để ta đối chiếu kết quả với số thông thường.

### Giới hạn của mã hóa số tự nhiên

Số Church `n` có thể yêu cầu áp dụng hàm `n` lần để giải mã. Trong JavaScript, mỗi bước gọi hàm có chi phí và có thể gặp **giới hạn call stack** với số lớn hoặc những phép hợp thành lồng sâu. Đây là biểu diễn lý thuyết tốt để hiểu ý nghĩa của số và phép lặp, nhưng **không phải cách thay thế hiệu quả cho `number`, `bigint` hay thư viện số học** trong ứng dụng.

## 7. Danh sách như một phép gấp được đóng gói trong hàm

Một danh sách có thể được mô tả bằng hai cấu tử:

\[
\operatorname{List}(A) = \operatorname{Nil}\mid
\operatorname{Cons}(A,\operatorname{List}(A))
\]

Để sử dụng một danh sách, ta thường cần **cách xử lý danh sách rỗng** và **cách kết hợp phần tử đầu với kết quả của phần còn lại**. Đây chính là ý nghĩa của `foldRight`.

Mã hóa Church cho danh sách mang theo quyền được “gấp” nó:

\[
\begin{aligned}
\operatorname{NIL} &= \lambda c.\lambda z.z\\
\operatorname{CONS}\ h\ t &= \lambda c.\lambda z.\;c\ h\ (t\ c\ z)
\end{aligned}
\]

Trong đó:

- `c` là hàm kết hợp một phần tử đầu với kết quả đã gấp của đuôi.
- `z` là kết quả của danh sách rỗng.
- `t c z` là việc dùng cùng quy tắc `c` và giá trị `z` để gấp phần đuôi.

Một bản minh họa có kiểu trong TypeScript:

~~~ts
type ChurchList<A> =
  <R>(onCons: (head: A) => (foldedTail: R) => R) =>
    (onNil: R) => R;

const emptyList = <A>(): ChurchList<A> =>
  <R>(_onCons: (head: A) => (tail: R) => R) =>
    (onNil: R): R => onNil;

const prepend = <A>(
  head: A,
  tail: ChurchList<A>
): ChurchList<A> =>
  <R>(onCons: (head: A) => (tail: R) => R) =>
    (onNil: R): R =>
      onCons(head)(tail(onCons)(onNil));

const list = prepend(
  1,
  prepend(2, prepend(3, emptyList<number>()))
);

const sum = list<number>(
  (head) => (foldedTail) => head + foldedTail
)(0);

const values = list<readonly number[]>(
  (head) => (foldedTail) => [head, ...foldedTail]
)([]);

console.assert(sum === 6);
console.assert(values.join(",") === "1,2,3");
~~~

Giá trị `list` ở đây **là một hàm biết cách tự gấp nó theo quy tắc được cung cấp**. Khác với một mảng có thể truy cập `list[0]`, danh sách Church bộc lộ giao diện chính là *cách tiêu thụ danh sách*. Một phép `map` hay `filter` trên danh sách cũng có thể mô tả bằng những phép gấp phù hợp.

Đoạn TypeScript minh họa dùng đánh giá eager, nên trong `prepend` lời gọi `tail(onCons)(onNil)` được đánh giá trước khi `onCons(head)` áp dụng cho nó. Không nên coi bản mã này là một luồng vô hạn có thể xử lý lười mặc định. Danh sách lớn cũng có thể gặp chi phí về stack, cấp phát closure và tạo mảng trung gian.

### Liên hệ với phép gấp trên cấu trúc đệ quy

Cả mã hóa Church của danh sách lẫn `foldTree` trên cây đều có chung mô hình:

~~~text
Giá trị dữ liệu
      │
      ├── cung cấp cách xử lý trường hợp cơ sở
      │
      └── cung cấp cách kết hợp trường hợp đệ quy
                         │
                         ▼
                     Kết quả R
~~~

Với danh sách, quy tắc thường là `onNil` và `onCons`. Với cây nhị phân, quy tắc có thể là `onLeaf` và `onBranch`. Về mặt hình thức, các quy tắc đó gần với khái niệm **algebra** của phép gấp, còn mã hóa dữ liệu bằng hàm giúp ta nhìn thấy rõ mối quan hệ giữa **cấu tử dữ liệu** và **cách loại bỏ/đánh giá dữ liệu**.

## 8. Chọn hàm xử lý tương ứng với pattern matching

Khi một ngôn ngữ có **algebraic data types** (kiểu dữ liệu đại số), ta thường viết:

~~~ts
type Payment =
  | Readonly<{ kind: "cash"; amountCents: number }>
  | Readonly<{ kind: "card"; lastFour: string }>
  | Readonly<{ kind: "failed"; reason: string }>;

function explainPayment(payment: Payment): string {
  switch (payment.kind) {
    case "cash":
      return "Tiền mặt: " + payment.amountCents;
    case "card":
      return "Thẻ kết thúc bằng " + payment.lastFour;
    case "failed":
      return "Thất bại: " + payment.reason;
  }
}
~~~

Một góc nhìn khác là **mỗi giá trị tự biết nên gọi handler nào**, với handler do người sử dụng cung cấp. Ví dụ, ba biến thể này có thể được mô tả bằng ba hàm:

\[
\begin{aligned}
\operatorname{CASH}\ a &= \lambda c.\lambda k.\lambda e.\;c\ a\\
\operatorname{CARD}\ b &= \lambda c.\lambda k.\lambda e.\;k\ b\\
\operatorname{FAILED}\ r &= \lambda c.\lambda k.\lambda e.\;e\ r
\end{aligned}
\]

Trong đó `c`, `k`, `e` là ba handler ứng với thanh toán tiền mặt, thanh toán thẻ và thất bại. Biểu diễn bằng hàm kiểu này đẩy trách nhiệm chọn nhánh vào dữ liệu được mã hóa. Trong cách viết TypeScript thông thường, `switch` thực hiện việc chọn, còn từng nhánh tính kết quả.

Điểm chung giữa hai cách là: **tập trường hợp hợp lệ phải được xác định rõ**, và người dùng cung cấp quy tắc xử lý cho từng trường hợp. Nhờ đó, ta tránh những quy ước ngầm như “`-1` nghĩa là thất bại”, “chuỗi rỗng nghĩa là không tồn tại” hoặc một số phép toán bị âm thầm bỏ qua.

Các cách mã hóa có thể khác nhau về biểu diễn và cách triển khai. Church encoding, Scott encoding và các kiểu dữ liệu đại số của ngôn ngữ **không phải tên gọi đồng nghĩa**, dù cùng có thể diễn tả dữ liệu thông qua những phép chọn và xử lý. Bài học này tập trung vào Church encoding như một mô hình dễ quan sát qua hàm.

## 9. Các định luật giúp suy luận về mã hóa

Khi thiết kế một biểu diễn bằng hàm, ta cần biết các phép xử lý có trả đúng ý nghĩa mong muốn hay không. Một số định luật cơ bản có thể kiểm tra:

**Boolean**

\[
\begin{aligned}
\operatorname{TRUE}\ a\ b &= a\\
\operatorname{FALSE}\ a\ b &= b\\
\operatorname{NOT}\ \operatorname{TRUE} &= \operatorname{FALSE}\\
\operatorname{AND}\ \operatorname{TRUE}\ q &= q
\end{aligned}
\]

**Cặp**

\[
\begin{aligned}
\operatorname{FIRST}(\operatorname{PAIR}\ a\ b) &= a\\
\operatorname{SECOND}(\operatorname{PAIR}\ a\ b) &= b
\end{aligned}
\]

**Số tự nhiên**

\[
\begin{aligned}
\operatorname{ADD}\ \overline{0}\ n &= n\\
\operatorname{ADD}\ (\operatorname{SUCC}\ m)\ n
&= \operatorname{SUCC}(\operatorname{ADD}\ m\ n)\\
\operatorname{MUL}\ \overline{0}\ n &= \overline{0}
\end{aligned}
\]

**Danh sách**

\[
\begin{aligned}
\operatorname{fold}\ c\ z\ \operatorname{NIL} &= z\\
\operatorname{fold}\ c\ z\ (\operatorname{CONS}\ h\ t)
&= c\ h\ (\operatorname{fold}\ c\ z\ t)
\end{aligned}
\]

Đó là các **định luật mô tả hành vi của giá trị**. Nhờ chúng, ta có thể chứng minh các phép biến đổi mà không cần biết chi tiết dữ liệu nằm trong bộ nhớ như thế nào.

### Vai trò của β-reduction và η-equivalence

`β-reduction` thực hiện phép áp dụng hàm bằng thay tham số. Một quy tắc hình thức khác là **η-equivalence**:

\[
\lambda x.\;f\ x \;\equiv_{\eta}\; f
\quad\text{khi } x \text{ không xuất hiện tự do trong } f
\]

Theo trực giác, “nhận `x` rồi chuyển cho `f`” không làm thay đổi bản chất của hàm `f` nếu không có thêm công việc. Trong ngữ cảnh thuần, các phép biến đổi như β/η tạo nền tảng cho **suy luận bằng biểu thức** (*equational reasoning*).

Tuy nhiên, khi đưa một biểu thức vào ngôn ngữ eager có ngoại lệ, thay đổi trạng thái, identity của function object hay thời điểm I/O, cần kiểm tra thêm **điều gì người quan sát có thể phân biệt**. Định luật ở mức mô hình thuần không cấp quyền tự động hoán đổi hoặc bỏ qua các hiệu ứng ở runtime.

## 10. “Hàm chính là dữ liệu” không đồng nghĩa “không còn dữ liệu”

Mã hóa Church gợi ý rằng trong một mô hình tính toán rất nhỏ, **hành vi của dữ liệu có thể được đặc tả hoàn toàn qua các hàm**. Nhưng không nên hiểu thành:

- “Kiểu dữ liệu của mọi ngôn ngữ thực tế đều được cài bằng Church encoding.”
- “Dữ liệu mã hóa bằng hàm chắc chắn nhanh, tiết kiệm bộ nhớ hoặc an toàn hơn dữ liệu thông thường.”
- “Mọi function object đều thuần vì nó đại diện cho dữ liệu.”
- “Cứ biểu diễn một lựa chọn bằng hàm là bảo đảm nhánh không chọn không chạy.”

Trong chương trình thực tế, bản ghi và tagged union thường biểu diễn ý định tốt hơn vì có **tên trường rõ ràng**, hỗ trợ giải mã JSON, gỡ lỗi, kiểm tra dữ liệu và tương tác giữa các hệ thống. Hàm mã hóa một giá trị vẫn là một closure ở runtime; nó có thể giữ tham chiếu ngoài, đọc trạng thái thay đổi hoặc thực hiện tác dụng phụ nếu lập trình viên viết như vậy.

### Sự đánh đổi giữa cách mã hóa bằng hàm và dữ liệu tường minh

| Khía cạnh | Mã hóa bằng hàm | Kiểu dữ liệu tường minh |
| --- | --- | --- |
| Cách sử dụng | Truyền các hàm/handler cho giá trị | Đọc trường, `switch`, pattern matching |
| Cách học khái niệm | Làm rõ luật chọn, hợp thành, fold và tính biểu đạt của hàm | Làm rõ cấu trúc và ràng buộc kiểu nghiệp vụ |
| Hiệu năng | Có thể tạo nhiều closure và lời gọi hàm | Thường gần với biểu diễn tối ưu của runtime |
| Kiểm tra/gỡ lỗi | Cần gọi “bộ giải mã” để xem ý nghĩa | Dễ quan sát trực tiếp các trường |
| Lưu trữ/truyền tải | Hàm không thể đưa nguyên trạng vào JSON thông thường | Record, array, union dễ chuyển thành dữ liệu tuần tự |
| Tính thuần | Có thể thuần nếu closure và handler đều thuần | Có thể thuần nếu dữ liệu bất biến và xử lý không có hiệu ứng |

Do vậy, giá trị của mã hóa Church là **hiểu cách hình thành các thao tác trên dữ liệu từ hàm**, chứ không phải biến nó thành quy tắc bắt buộc cho thiết kế sản phẩm.

## 11. Liên hệ với Functor, Monad và thiết kế phần mềm

Khi dữ liệu được xem như cách **chấp nhận phép xử lý**, các khái niệm hàm bậc cao trở nên tự nhiên hơn:

- `map` nói rằng ta muốn biến đổi giá trị *bên trong* một cấu trúc và giữ lại hình dạng cấu trúc.
- `fold` nói rằng ta muốn **loại bỏ cấu trúc** bằng cách cho quy tắc xử lý từng cấu tử.
- `flatMap` (hay `bind`) nối các bước mà mỗi bước tiếp theo lại trả một giá trị trong cùng loại ngữ cảnh.

Ví dụ, với `Option<A>`, hàm `map` có thể áp dụng một phép biến đổi khi có `Some(A)` và giữ nguyên `None`. Với `Either<E, A>`, một phép `flatMap` có thể đưa kết quả thành công sang bước tiếp, hoặc chuyển tiếp lỗi. Các cấu trúc **Functor** và **Monad** tổng quát hóa những mẫu thao tác này và cần thỏa các luật riêng; chúng **không đồng nhất** với Church encoding.

Mã hóa bằng hàm giúp ta thấy tại sao một **giá trị có thể quy định cách xử lý tiếp theo**. Chẳng hạn, handler thành công và handler thất bại đều là các hàm, còn giá trị `Either` quyết định handler nào được dùng. Ý tưởng này có thể làm rõ thiết kế API xử lý lỗi, pipeline xử lý dữ liệu và các nhánh nghiệp vụ.

Một điểm cần tách biệt là **mô tả tính toán** và **thực thi hiệu ứng**. Trong một chương trình lập trình hàm, các hàm biến đổi thuần có thể được tổ chức bằng `map`/`fold`/`flatMap`, còn việc đọc tệp, truy vấn cơ sở dữ liệu và ghi kết quả cần được điều phối với hợp đồng rõ ràng. Không nên đưa hành vi ghi dữ liệu vào callback của một biểu diễn chỉ vì callback đó có tên `map` hoặc `fold`.

## 12. Khi nào nên sử dụng tư duy mã hóa bằng hàm?

Một số tình huống mà mô hình này đặc biệt hữu ích:

1. **Đọc tài liệu lambda calculus và type theory.** Bạn có thể tự rút gọn `TRUE`, `FALSE`, Church numeral, Church pair và hiểu vì sao chúng biểu diễn các giá trị đã quen.
2. **Thiết kế kiểu dữ liệu đại số.** Bạn hiểu rằng mỗi biến thể cần một handler; kiểu `Result` có thể được dùng để làm nhánh lỗi hiển thị rõ trong hợp đồng.
3. **Suy luận về hợp thành hàm.** Cộng và nhân Church numeral cho thấy lặp lại và hợp thành có quan hệ sâu với nhau.
4. **Hiểu thao tác fold.** Church list cho thấy một danh sách có thể được nhìn qua toàn bộ các cách gấp của nó, thay vì chỉ nhìn qua con trỏ `head`/`tail`.
5. **Nhận diện tác dụng phụ khi đổi cách đánh giá.** Truyền một callback thay cho giá trị có thể trì hoãn công việc; cần xem việc gọi callback ảnh hưởng gì tới trạng thái và lỗi.

### Các dấu hiệu không nên dùng trực tiếp Church encoding trong mã nghiệp vụ

Khi cần trao đổi dữ liệu JSON giữa dịch vụ, hiển thị cấu trúc trong công cụ debug, xử lý mảng lớn hiệu quả, lưu cache kết quả hoặc tối ưu truy cập ngẫu nhiên, cấu trúc dữ liệu tường minh thường thuận tiện hơn.

Khi giao diện người dùng cần rõ “đang tải”, “thành công”, “thất bại” hay “không có dữ liệu”, nên dùng tên trường và biến thể rõ nghĩa. Bạn vẫn có thể **vận dụng ý tưởng mã hóa bằng hàm** qua các handler, pattern matching, reducer và hàm xử lý để giữ luồng nghiệp vụ minh bạch.

## 13. Bài tập thực hành có hướng kiểm tra

Các bài tập sau có thể thực hiện bằng TypeScript hoặc rút gọn tay các biểu thức lambda. Với TypeScript, dùng các định nghĩa từ những mục tương ứng của bài.

### Bài 1 — Rút gọn một phép chọn

Từng bước rút gọn:

\[
((\lambda x.\lambda y.y)\ \texttt{"A"})\ \texttt{"B"}
\]

Giải thích vì sao kết quả là `"B"`. Sau đó đổi hàm thành `λx.λy.x` và xác định kết quả mới.

### Bài 2 — Tạo phép XOR từ boolean mã hóa

Viết `churchXor(p, q)` bằng `churchTrue`, `churchFalse`, `churchAnd`, `churchOr`, `churchNot` hoặc chỉ dùng lựa chọn hàm. Kiểm tra bảng chân trị:

| `p` | `q` | `XOR(p, q)` |
| --- | --- | --- |
| False | False | False |
| False | True | True |
| True | False | True |
| True | True | False |

Gợi ý: `XOR(p, q) = p(¬q)(q)`. Kiểm tra xem callback nào cần thuần nếu muốn hoán đổi quy tắc đánh giá mà vẫn giữ cùng hành vi quan sát.

### Bài 3 — Cặp nhiều kiểu

Tạo `makeChurchPair("Bài học", 12)`. Dùng `firstOf` và `secondOf` để nhận chuỗi và số. Viết thêm `swapPair` nhận một `ChurchPair<A, B>` và trả `ChurchPair<B, A>` mà không sử dụng mảng hoặc đối tượng lưu hai giá trị.

Một cách tự kiểm tra: `firstOf(swapPair(pair))` phải bằng `secondOf(pair)` và ngược lại.

### Bài 4 — Church numeral và phép lặp

Dùng `zero`, `successor`, `add`, `multiply` để xây dựng `four` và `six`; kiểm tra bằng `toNumber`. Sau đó dùng `four` với hàm `(s: string) => s + "a"` và giá trị bắt đầu `""`. Kết quả phải là `"aaaa"`.

Hãy trả lời: điều gì xảy ra với số lần gọi khi `step` ghi log? Vì sao lúc này thao tác `multiply` có thể làm thay đổi số lần và thứ tự hiệu ứng khi so với mã số học thông thường?

### Bài 5 — Option dưới dạng handler

Viết hàm `getOrElse(option, fallback)` cho `ChurchOption<A>`. Thiết kế để `fallback` là một thunk `() => A`, và chỉ gọi nó khi giá trị là `None`. Dùng một bộ đếm để xác minh trường hợp `Some` không gọi thunk.

### Bài 6 — Church list và fold

Tạo danh sách Church tương ứng `[2, 4, 6]`. Viết hai phép gấp: tính tổng (kết quả `12`) và tạo chuỗi `"2-4-6"`. Với phép nối chuỗi, xác định vai trò của kết quả đuôi để không thêm dấu `"-"` sau phần tử cuối.

Tự đánh giá lời giải bằng ba tiêu chí: rút gọn đúng các hàm được chọn, không sửa dữ liệu được chia sẻ, và không nhầm **giá trị được mã hóa** với **hiệu ứng xảy ra lúc thực thi handler**.

## Ghi nhớ

**Mã hóa giá trị bằng hàm** cho thấy dữ liệu có thể được biểu diễn thông qua **cách nó phản ứng với những hàm xử lý được cung cấp**. Boolean chọn giữa hai giá trị; cặp chuyển hai thành phần cho bộ chọn; `Either` và `Option` chọn handler tương ứng với trường hợp dữ liệu; Church numeral lặp một phép biến đổi; Church list cung cấp một phép gấp. Tất cả đều được xây dựng từ tham số, áp dụng hàm và hợp thành.

Những ví dụ này giúp củng cố tư duy **hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và suy luận biểu thức** trong Functional Programming. Khi áp dụng vào ngôn ngữ thực tế, hãy giữ sự phân biệt giữa **mô hình toán học**, **biểu diễn runtime**, **chiến lược đánh giá**, và **tác dụng phụ**. Dùng mã hóa hàm để hiểu nguyên lý; chọn kiểu dữ liệu và công cụ phù hợp nhất với tính rõ ràng, an toàn và hiệu năng của phần mềm.
