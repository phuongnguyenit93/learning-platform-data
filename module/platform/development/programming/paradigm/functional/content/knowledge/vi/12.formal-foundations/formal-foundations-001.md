# Lambda calculus và vai trò mô hình hóa phép tính bằng hàm

**Lambda calculus** (phép tính lambda, hay **λ-calculus**) là một mô hình hình thức rất nhỏ gọn để diễn tả phép tính thông qua **định nghĩa hàm, áp dụng hàm và thay thế biến**. Từ ba cấu trúc cơ bản, mô hình này giúp giải thích cách biểu thức được rút gọn, vì sao hàm có thể là giá trị, sự khác biệt giữa các chiến lược đánh giá và nền tảng suy luận của lập trình hàm (*functional programming*).

Bài thuộc chương **Nền tảng hình thức** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu không phải học thuộc mọi phép chứng minh lý thuyết mà là đọc được biểu thức lambda, tự thực hiện một số bước rút gọn đúng, và hiểu cách mô hình này liên hệ với **pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation**, cũng như lý do các chương trình thực tế cần cách biểu diễn tác dụng phụ.

Sau bài này, người học có thể:

- Đọc ba dạng cú pháp cơ bản của lambda calculus và phân biệt **biến tự do** với **biến liên kết**.
- Thực hiện đổi tên α (*alpha conversion*), rút gọn β (*beta reduction*) và nhận diện tương đương η (*eta equivalence*) trong các trường hợp thích hợp.
- Giải thích tại sao **tránh bắt nhầm biến** (*variable capture*) là điều kiện bắt buộc của phép thay thế đúng.
- Phân biệt chiến lược đánh giá sớm, đánh giá theo thứ tự chuẩn và đánh giá lười; thấy ví dụ không kết thúc.
- Nối những khái niệm hình thức với kiểu hàm, closure, currying, composition, các cách mã hóa dữ liệu và cách thiết kế phần mềm.

## 1. Vì sao cần một mô hình hình thức cho phép tính bằng hàm?

Một chương trình có thể có biến, vòng lặp, đối tượng, kiểu dữ liệu, I/O và nhiều thư viện. Khi nghiên cứu **bản chất của phép tính**, ta muốn một hệ tối giản để phân biệt điều gì thuộc ý nghĩa của biểu thức và điều gì chỉ thuộc cú pháp hoặc cơ chế vận hành của ngôn ngữ cụ thể.

Lambda calculus đưa ra ý tưởng: **mọi bước tính toán có thể được nghiên cứu qua cách áp dụng một hàm cho một đối số**. Trong phiên bản thuần túy không kiểu (*untyped lambda calculus*), mô hình cơ bản không cần sẵn toán tử `+`, biến có thể thay đổi hay câu lệnh `for`.

Ví dụ, thay vì mô tả “gán `x = 5` rồi tính `x + 1`”, ta có thể nghĩ đến một hàm nhận đầu vào `x`, rồi áp dụng hàm đó cho `5`. Khi muốn diễn đạt số học hoặc cấu trúc dữ liệu trong lambda calculus thuần túy, ta phải bổ sung quy ước mã hóa chúng bằng hàm (xem phần Church encoding).

| Mục tiêu | Lambda calculus giúp làm rõ |
| --- | --- |
| Mô tả tính toán | Một phép tính là chuỗi áp dụng và rút gọn biểu thức hàm. |
| Giải thích phạm vi biến (*scope*) | Biến nào thuộc tham số của hàm nào, biến nào đến từ môi trường bên ngoài. |
| Nghiên cứu đánh giá | Khi nào đối số được tính; vì sao một chiến lược có thể kết thúc còn chiến lược khác thì không. |
| Suy luận về chương trình | Khi nào hai biểu thức tương đương theo hệ quy tắc đã chọn. |
| Thiết kế ngôn ngữ | Làm nền cho biểu thức lambda, hàm bậc cao, kiểu hàm, hệ thống kiểu và những phép tối ưu hóa hợp lệ. |

**Phạm vi:** bài tập trung vào **lambda calculus thuần** làm mô hình lõi. JavaScript/TypeScript được dùng làm ngôn ngữ minh họa, nhưng JavaScript còn có trạng thái, ngoại lệ, I/O và nhiều hành vi mà mô hình lõi chưa biểu diễn trực tiếp.

## 2. Chỉ ba dạng cú pháp

Có thể mô tả một biểu thức lambda (ký hiệu `M`, `N`) bằng ngữ pháp:

```text
M ::= x             Biến (variable)
    | (M N)         Áp dụng hàm (application)
    | (λx. M)       Trừu tượng hóa hàm (abstraction)
```

- **Biến:** `x`, `y`, `z` là tên dùng trong biểu thức.
- **Trừu tượng hóa:** `λx. M` là hàm nhận tham số `x`, có thân `M`. Nó chưa thực hiện áp dụng lên một đối số.
- **Áp dụng:** `M N` có nghĩa là lấy biểu thức `M` làm hàm và áp dụng nó cho đối số `N`.

Ví dụ:

```text
x                       -- biến
λx. x                   -- hàm đồng nhất (identity)
λx. λy. x               -- nhận x, trả một hàm nhận y và trả x
(λx. x) z               -- áp dụng hàm đồng nhất cho z
(λf. λx. f x) g a       -- truyền một hàm g rồi một giá trị a
```

### Quy ước đọc biểu thức

1. **Áp dụng kết hợp về bên trái:** `f x y` nghĩa là `((f x) y)`, không phải `f (x y)`.
2. **Phần thân của λ mở rộng sang phải:** `λx. x y` nghĩa là `λx. (x y)` theo quy ước thông dụng.
3. **Nhiều tham số là cú pháp rút gọn:** `λx. λy. M` có thể viết `λx y. M` trong một số tài liệu, nhưng cú pháp lõi chỉ cần một tham số mỗi lần.
4. **Dấu ngoặc quyết định nhóm:** `(λx. x) y` là áp dụng một hàm; `λx. (x y)` là *định nghĩa* một hàm.

Đọc từ ví dụ nhỏ:

```text
(λx. x) a              -- ứng dụng: hàm đồng nhất nhận a
(λx. λy. x) a b        -- ứng dụng lần lượt cho a rồi b
```

Đối chiếu với TypeScript:

```ts
const identity = <T>(x: T): T => x;

const keepFirst = <A>(x: A) =>
  <B>(_: B): A => x;

identity("FP");           // "FP"
keepFirst("đầu")("sau"); // "đầu"
```

Hình thức `λx. λy. x` tương ứng ý tưởng **currying**: thay vì một hàm nhận hai tham số cùng lúc, ta dùng một hàm nhận tham số đầu rồi **trả về một hàm** nhận tham số tiếp theo. Trong JavaScript, hai cách viết có cách gọi khác nhau: `f(a)(b)` và `f(a, b)`.

## 3. Biến tự do, biến liên kết và phạm vi (*scope*)

Trong `λx. M`, sự xuất hiện của `x` trong phần thân `M` do lambda này quản lý được gọi là **biến liên kết** (*bound variable*). Những biến xuất hiện nhưng **không bị bất kỳ λ bao quanh nào liên kết** là **biến tự do** (*free variable*).

Ví dụ:

```text
λx. x                     -- x liên kết; không có biến tự do
λx. y                     -- x là tham số; y tự do
λx. (x y)                 -- x liên kết; y tự do
λx. (λy. x y)             -- x và y đều liên kết
(λx. x) y                 -- x liên kết bên trái; y tự do bên phải
```

Ký hiệu `FV(M)` chỉ tập các biến tự do của `M`:

\[
FV(x) = \{x\}
\]

\[
FV(M\,N) = FV(M) \cup FV(N)
\]

\[
FV(\lambda x.M) = FV(M) \setminus \{x\}
\]

Chẳng hạn:

\[
FV(\lambda x.x\,y) = \{y\}
\]

**Một biểu thức đóng** (*closed term*) không có biến tự do. Ví dụ `λx. x` là biểu thức đóng; `λx. x y` là biểu thức mở vì còn `y` tự do.

### Đọc phạm vi từ trong ra ngoài

```text
λx. (λx. x) x
```

Hai ký hiệu `λx` **liên kết hai vùng khác nhau**. Biến `x` trong `λx. x` ở phía trong thuộc lambda **trong cùng**, còn `x` ở cuối thuộc lambda bên ngoài. Đây là **shadowing** (che khuất tên). Để tránh nhầm, ta có thể đổi tên tham số trong:

```text
λx. (λz. z) x
```

Đổi như vậy giữ nguyên ý nghĩa nếu chỉ thay đúng những lần xuất hiện bị liên kết bởi lambda đang đổi tên.

Trong ngôn ngữ thực tế, nguyên tắc này tương ứng với **lexical scope** (phạm vi từ vựng). Một closure có thể giữ tham chiếu đến biến thuộc môi trường bên ngoài nó; tuy nhiên closure JavaScript còn có thể tham chiếu trạng thái có thể thay đổi, khác với biểu thức lambda thuần.

## 4. Ba quy tắc quan trọng: α, β và η

### 4.1. α-conversion: đổi tên biến liên kết

Ta được quyền đổi tên tham số của lambda, miễn là **không làm thay đổi quan hệ liên kết** hoặc bắt nhầm biến tự do.

\[
\lambda x.x \equiv_{\alpha} \lambda z.z
\]

Hai biểu thức này đều biểu diễn hàm đồng nhất. Tên `x` hay `z` không làm thay đổi hành vi của hàm.

Nhưng không thể tùy tiện đổi:

```text
λx. λy. x
```

thành

```text
λy. λy. y
```

vì các lần xuất hiện của biến sẽ bị liên kết bởi lambda khác; kết quả không còn là “giữ đối số đầu” như ban đầu. Một lựa chọn đổi tên an toàn là:

```text
λa. λb. a
```

### 4.2. β-reduction: áp dụng hàm bằng phép thay thế

**β-reduction** là quy tắc tính toán trung tâm:

\[
(\lambda x.M)\;N \longrightarrow_{\beta} M[x := N]
\]

Trong đó `M[x := N]` nghĩa là **thay những lần xuất hiện tự do của `x` trong `M` bằng `N`, theo cách tránh bắt nhầm biến**.

Ví dụ:

```text
(λx. x) a
→β a
```

```text
(λx. λy. x) a b
→β (λy. a) b
→β a
```

Phép thay thế tác động lên **thân của lambda được áp dụng**, không tùy tiện thay các biến trùng tên nằm ngoài phạm vi đó.

### 4.3. η-conversion: tương đương theo cách sử dụng hàm

**η-equivalence** biểu diễn một nguyên tắc **mở rộng/thu gọn theo hành vi hàm** trong ngữ cảnh phù hợp:

\[
\lambda x.(f\,x) \equiv_{\eta} f
\quad \text{khi } x \notin FV(f)
\]

Biểu thức `λx. f x` chỉ nhận `x` rồi đưa ngay cho `f`, nên tương đương về hành vi với `f` nếu `x` không xuất hiện tự do trong `f`.

**Không áp dụng** quy tắc này nếu `x` xuất hiện tự do trong `f` hoặc nếu mô hình ngôn ngữ/quan sát đang xét không cho phép suy luận tương đương ngoại diên như vậy. Trong chương trình thực tế có hiệu ứng hoặc cơ chế so sánh danh tính hàm, việc tạo wrapper mới có thể có khác biệt quan sát được.

| Quy tắc | Ý nghĩa dễ nhớ | Ví dụ |
| --- | --- | --- |
| α | Đổi tên tham số liên kết một cách an toàn | `λx.x ≡α λy.y` |
| β | Áp dụng hàm bằng thay thế đối số vào thân | `(λx.x) z →β z` |
| η | Bỏ/thêm một lớp chuyển tiếp tham số khi hợp lệ | `λx.f x ≡η f` nếu `x` không tự do trong `f` |

## 5. Vì sao phải tránh bắt nhầm biến (*variable capture*)?

Đây là lỗi tinh vi nhất khi tự thực hiện β-reduction.

Xét biểu thức:

```text
(λx. λy. x) y
```

Ta muốn áp dụng hàm bên trái cho đối số **`y` đang tự do** ở bên phải. Nếu thay thẳng `x` bằng `y` trong thân, ta có thể viết nhầm:

```text
λy. y                -- SAI
```

Vì `y` vừa được đưa vào lại bị `λy` **liên kết**, dẫn tới thay đổi ý nghĩa. Để thay thế đúng, hãy **đổi tên biến liên kết bên trong trước**:

```text
(λx. λy. x) y
≡α (λx. λz. x) y
→β λz. y             -- ĐÚNG: y vẫn tự do
```

Quy trình tổng quát khi thay `N` vào thân `M` là:

1. Xác định những lần xuất hiện của biến tham số cần thay.
2. Kiểm tra xem biến tự do của đối số `N` có trùng với tên biến được lambda bên trong liên kết không.
3. Nếu có nguy cơ trùng, đổi tên α cho lambda bên trong trước khi thay.
4. Thực hiện thay thế trong các vùng hợp lệ; dừng khi gặp một lambda liên kết lại chính tên đang cần thay.

Một số cách cài đặt bộ thông dịch thay tên biến bằng **de Bruijn indices** thay vì tên người đọc để tránh sai sót về α-equivalence và quản lý phạm vi. Đây là kỹ thuật triển khai bộ biểu diễn biểu thức, không làm thay đổi ý nghĩa cốt lõi của bài học.

## 6. Từ các phép biến đổi đến kết quả: normal form

Một biểu thức có **redex** (*reducible expression*) nếu chứa một cấu trúc có thể rút gọn, chẳng hạn `(λx.M) N` theo β-reduction.

Một biểu thức ở **β-normal form** khi **không còn β-redex** nào trong nó. Ví dụ:

```text
(λx. x) a           -- có β-redex
a                   -- không còn β-redex (normal form)
```

Có biểu thức giảm được theo nhiều thứ tự khác nhau. Xét:

```text
(λx. x) ((λy. y) a)
```

Ta có thể rút phần trong trước:

```text
(λx. x) ((λy. y) a)
→β (λx. x) a
→β a
```

Hoặc rút phần ngoài trước:

```text
(λx. x) ((λy. y) a)
→β (λy. y) a
→β a
```

**Tính hợp lưu** (*confluence*, gắn với định lý Church–Rosser) nói rằng nếu một biểu thức có thể giảm về hai biểu thức khác nhau, các nhánh đó vẫn có thể tiếp tục về một biểu thức chung (tới tương đương α, khi thích hợp). Vì vậy, nếu một biểu thức có normal form thì normal form đó là duy nhất đến phép đổi tên α.

Nhưng tính hợp lưu **không có nghĩa mọi chiến lược đánh giá đều kết thúc**. Một chiến lược có thể mải rút gọn một phần không cần thiết, dù có một thứ tự khác tìm được normal form.

### Biểu thức không kết thúc Ω

Đặt:

\[
\Omega = (\lambda x.x\,x)(\lambda x.x\,x)
\]

Rút gọn một bước ta lại được chính nó:

```text
(λx. x x) (λx. x x)
→β (λx. x x) (λx. x x)
→β ... mãi mãi
```

Trong lambda calculus không kiểu, Ω là một ví dụ chuẩn của **phép tính không kết thúc**, tức không có β-normal form. Nó nhắc rằng việc có thể *viết* biểu thức không đồng nghĩa mọi đầu vào đều có kết quả hữu hạn.

## 7. Lambda calculus và chiến lược đánh giá: eager, normal order, lazy

Giả sử:

```text
(λx. a) Ω
```

Thân hàm **không dùng** tham số `x`; nó chỉ trả `a`. Hai chiến lược cho kết quả khác nhau về **khả năng kết thúc**.

- **Applicative order / call by value (trực giác eager):** cố gắng đánh giá đối số `Ω` trước khi áp dụng hàm. Vì `Ω` không kết thúc, toàn bộ phép tính không hoàn tất.
- **Normal order (rút redex ngoài cùng, bên trái trước):** áp dụng hàm ngoài trước để được `a` mà không cần đánh giá `Ω`.
- **Call by need (lazy có chia sẻ):** cũng tránh tính đối số không được dùng; nếu biểu thức bị yêu cầu nhiều lần, kết quả có thể được ghi nhớ và tái sử dụng.

```mermaid
flowchart TD
    A["(λx. a) Ω"] --> B{"Chọn chiến lược"}
    B --> C["Eager: đánh giá Ω trước"]
    C --> D["Ω → Ω → ... không kết thúc"]
    B --> E["Normal order / lazy: xét hàm ngoài"]
    E --> F["Thay x bằng Ω trong a: không có x"]
    F --> G["Kết quả: a"]
```

Với **lambda calculus thuần không kiểu**, normal-order reduction có thuộc tính đáng chú ý: **nếu có β-normal form thì thứ tự rút gọn chuẩn sẽ tìm được nó**. Điều đó không có nghĩa mọi biểu thức đều có normal form (Ω là phản ví dụ), cũng không có nghĩa normal order luôn tiết kiệm công việc hoặc bộ nhớ.

Trong **call by name**, một đối số được dùng nhiều lần có thể bị tính nhiều lần. **Call by need** thường chia sẻ kết quả đánh giá để tránh lặp lại; đó là điểm khác nhau quan trọng giữa hai cách thường được gọi chung là “lười”.

Ví dụ TypeScript:

```ts
function expensive(): number {
  console.log("expensive được gọi");
  return 10;
}

const keep = (first: number, second: number): number => first;

// JavaScript đánh giá đối số thứ hai trước khi gọi keep.
keep(5, expensive());  // In log dù không dùng second.

const keepDeferred = (
  first: number,
  second: () => number
): number => first;

keepDeferred(5, () => expensive()); // Không in log.
```

Đây chỉ là kỹ thuật **thunk** mô phỏng trì hoãn. Thân JavaScript của chương trình có thể có tác dụng phụ; trong lambda calculus thuần túy, đánh giá được mô hình hóa bằng phép rút gọn biểu thức, không có khái niệm `console.log` dựng sẵn.

**Cẩn thận về thuật ngữ:** normal-order reduction là chiến lược rút gọn cả bên trong các lambda để tìm β-normal form; còn các ngôn ngữ lập trình thực tế thường dừng khi tìm được một **giá trị** theo quy tắc vận hành của chúng, có thể không giảm dưới lambda. Không đồng nhất “normal order” với mọi chi tiết của từng runtime lazy.

## 8. Mã hóa dữ liệu chỉ bằng hàm: Church encoding

Nếu chỉ có biến, hàm và áp dụng, làm sao biểu diễn `true`, `false` hoặc số tự nhiên? **Church encoding** cho thấy nhiều kiểu dữ liệu có thể được **mô tả bằng cách chúng hành xử khi được truyền hàm khác**.

### 8.1. Boolean qua việc chọn một trong hai giá trị

```text
TRUE  = λt. λf. t
FALSE = λt. λf. f

IF = λb. λt. λf. b t f
```

Áp dụng `TRUE` cho `x`, rồi `y` sẽ trả `x`; `FALSE` trả `y`. Với `IF TRUE x y`, các bước rút gọn thuần túy cho kết quả `x`:

```text
IF TRUE x y
→β TRUE x y
→β x
```

Với `IF FALSE x y` kết quả là `y`. Ta không cần một câu lệnh `if` nguyên thủy để **biểu diễn phép lựa chọn** trong mô hình này.

Khi chuyển ý tưởng sang JavaScript, chú ý **đánh giá sớm**. Nếu hai nhánh có tính toán đắt hoặc tác dụng phụ, hãy truyền **hàm trì hoãn** thay vì truyền kết quả đã tính:

```ts
type Choice<T> = (whenTrue: () => T) => (whenFalse: () => T) => T;

const churchTrue = <T>(): Choice<T> =>
  onTrue => _onFalse => onTrue();

const churchFalse = <T>(): Choice<T> =>
  _onTrue => onFalse => onFalse();

churchTrue<number>()(
  () => 10
)(
  () => { throw new Error("Nhánh không dùng"); }
); // 10: nhánh bị bỏ qua không chạy.
```

Ở đây các thunk phản ánh nhu cầu trì hoãn nhánh trên JavaScript; Church booleans nguyên bản là những biểu thức lambda không cần thư viện ngôn ngữ để biểu diễn sự lựa chọn.

### 8.2. Số tự nhiên qua số lần áp dụng hàm

Một **Church numeral** biểu diễn số tự nhiên `n` bằng cách nhận một hàm `f`, nhận giá trị ban đầu `x`, rồi áp dụng `f` đúng `n` lần lên `x`:

```text
ZERO = λf. λx. x
ONE  = λf. λx. f x
TWO  = λf. λx. f (f x)
```

Ví dụ:

```text
TWO successor 0
→ successor (successor 0)
→ 2
```

Trong ví dụ này, `successor` và `0` là cách diễn giải **bên ngoài** dùng để quan sát số lần áp dụng; Church numeral bản thân nó vẫn là một hàm.

Viết theo TypeScript:

```ts
type ChurchNat = <T>(f: (value: T) => T) =>
  (initial: T) => T;

const zero: ChurchNat = <T>(_f: (value: T) => T) =>
  (initial: T) => initial;

const successor = (n: ChurchNat): ChurchNat =>
  <T>(f: (value: T) => T) =>
  (initial: T) => f(n(f)(initial));

const one = successor(zero);
const two = successor(one);

const toNumber = (n: ChurchNat): number =>
  n(value => value + 1)(0);

toNumber(zero); // 0
toNumber(one);  // 1
toNumber(two);  // 2
```

**Giới hạn của ví dụ:** `number` của JavaScript có giới hạn về biểu diễn, độ chính xác và tài nguyên máy. Church encoding chứng minh khả năng **biểu diễn thông tin bằng hàm**, không khẳng định đây là cách lưu trữ số tối ưu cho ứng dụng thực tế.

### 8.3. Cặp giá trị, danh sách và cấu trúc dữ liệu

Một cặp có thể biểu diễn theo ý tưởng “nhận một hàm chọn, rồi chuyển hai thành phần cho hàm đó”:

```text
PAIR = λa. λb. λchoose. choose a b

FIRST  = λpair. pair (λa. λb. a)
SECOND = λpair. pair (λa. λb. b)
```

Ví dụ `FIRST (PAIR x y)` rút gọn về `x`.

Về nguyên tắc, ta cũng có thể xây các cấu trúc khác từ phép mã hóa dựa trên hành vi hàm. Tuy vậy, **có thể mã hóa** không có nghĩa sử dụng chương trình thực tế mà thiếu kiểu dữ liệu, cấu trúc tối ưu hoặc hỗ trợ của runtime. Church encoding chủ yếu giúp hiểu rằng **hàm có thể đóng vai trò vừa là thuật toán vừa là cách biểu diễn dữ liệu**.

## 9. Hợp thành, hàm bậc cao và currying

Lambda calculus diễn tả rất tự nhiên **hàm bậc cao**: một hàm có thể nhận hàm hoặc trả về hàm khác, vì về mặt cú pháp mọi giá trị có thể được biểu diễn như một biểu thức lambda.

**Phép hợp thành** hai hàm `f` và `g` có thể viết:

\[
COMPOSE = \lambda f.\lambda g.\lambda x. f\,(g\,x)
\]

Suy luận:

```text
COMPOSE f g x
→β (λg. λx. f (g x)) g x
→β (λx. f (g x)) x
→β f (g x)
```

Ở dòng trên, ký hiệu `f`, `g`, `x` ở ngoài là những giá trị/tên biểu thức được truyền vào; ta dùng lại chữ `x` để trực giác dễ theo dõi. Với các biểu thức có biến tự do trùng tên, phải thực hiện **đổi tên α tránh bắt biến** như đã học.

Một phiên bản TypeScript dễ đọc:

```ts
const compose = <A, B, C>(
  f: (value: B) => C,
  g: (value: A) => B
): ((value: A) => C) =>
  (value: A) => f(g(value));

const trim = (text: string) => text.trim();
const length = (text: string) => text.length;

const meaningfulLength = compose(length, trim);
meaningfulLength("  lambda  "); // 6
```

`compose` nhận hai **hàm như đối số**, trả về một **hàm mới**, nên là hàm bậc cao. Mô hình lambda calculus cho ta cách mô tả và suy luận về cấu trúc `f(g(x))` trước khi quan tâm cú pháp một ngôn ngữ cụ thể.

### Tính thuần, dữ liệu bất biến và khả năng thay thế

Trong **lambda calculus thuần**, β-reduction vận hành qua việc thay thế biểu thức, không dựa vào câu lệnh thay đổi trạng thái ngoài. Vì vậy mô hình này rất phù hợp để học **referential transparency** (khả năng thay một biểu thức bằng giá trị tương đương mà vẫn giữ ý nghĩa của phép tính).

Tuy nhiên, **không phải mọi hàm viết bằng cú pháp `=>` đều là pure function**:

```ts
let offset = 1;

const addOffset = (x: number): number => x + offset;
addOffset(5); // 6

offset = 10;
addOffset(5); // 15
```

Hàm này phụ thuộc vào trạng thái ngoài đang thay đổi; việc thay một lời gọi bằng kết quả tính từ trước có thể đổi hành vi. Muốn dễ suy luận theo phong cách lambda calculus, có thể truyền `offset` thành tham số và tránh sửa dữ liệu được chia sẻ:

```ts
const add = (offset: number) =>
  (value: number): number => value + offset;

const addTen = add(10);
addTen(5); // 15
```

Ví dụ này giúp liên hệ **lambda calculus → currying → closure → hàm thuần**. Tính thuần không phải thuộc tính tự động của tên gọi “lập trình hàm”; nó phụ thuộc hành vi thực tế và môi trường quan sát.

## 10. Đệ quy, điểm bất động và sự khác biệt giữa kiểu hóa/không kiểu hóa

Một biểu thức lambda **không được gán tên cho chính nó** trong cú pháp lõi. Vậy làm sao diễn tả đệ quy?

Trong lambda calculus **không kiểu**, một cách hình thức dùng **bộ tổ hợp điểm bất động** (*fixed-point combinator*), chẳng hạn tổ hợp `Y`:

\[
Y = \lambda f.(\lambda x.f(x\,x))(\lambda x.f(x\,x))
\]

Tính chất quan trọng theo β-equivalence là:

\[
Y\,F \;=_{\beta}\; F\,(Y\,F)
\]

Trực giác: `Y F` tạo ra một giá trị **được định nghĩa theo chính nó**, cho phép diễn tả một hàm đệ quy từ “một công thức nhận hàm đệ quy làm tham số”.

Ví dụ ý tưởng (dùng cú pháp giả để biểu đạt điều kiện, không phải mã lambda calculus thuần):

```text
F = λrecur. λn.
      if n == 0 then 1
      else n * recur(n - 1)

factorial = Y F
```

Mọi số học và `if` trong ví dụ là **cú pháp gợi ý**; để đưa về lambda calculus thuần, cần mã hóa các phép này. Đồng thời phải chọn chiến lược đánh giá phù hợp: triển khai trực tiếp `Y` trong JavaScript eager theo cú pháp lambda có thể lặp không dừng ngay cả trước khi làm công việc mong muốn. Với ngôn ngữ eager thường cần cách tổ chức đệ quy khác hoặc một biến thể tổ hợp phù hợp (như `Z`).

**Tính toán được không đồng nghĩa luôn kết thúc.** Lambda calculus không kiểu đủ mạnh để diễn tả các hàm tính toán tổng quát, kể cả các phép tính có thể không kết thúc. Vì thế một bài toán bất kỳ không có lời giải dừng trên mọi đầu vào chỉ bằng việc đổi cú pháp thành hàm.

### Hệ thống kiểu làm thay đổi điều gì?

**Simply typed lambda calculus** (lambda calculus có kiểu đơn giản) bổ sung kiểu cho biến/hàm và hạn chế phép áp dụng:

\[
\frac{\Gamma \vdash f : A \to B \quad \Gamma \vdash x : A}
{\Gamma \vdash f\,x : B}
\]

Đọc: nếu trong môi trường kiểu `Γ`, `f` có kiểu `A → B` và `x` có kiểu `A`, thì `f x` có kiểu `B`.

Nhờ ràng buộc kiểu, nhiều biểu thức vô nghĩa do áp dụng sai kiểu bị loại sớm. Trong **simply typed lambda calculus thuần** (không có bộ toán tử đệ quy tổng quát), mọi biểu thức định kiểu đúng đều có tính **strong normalization**: mọi chuỗi β-reduction kết thúc. Đây là một kết quả hình thức của mô hình đó.

Không nên suy ra ngôn ngữ “có TypeScript”, “có kiểu tĩnh” hoặc “là functional” thì mọi chương trình đều kết thúc: TypeScript cho phép vòng lặp vô hạn, đệ quy không dừng, I/O và các ngoại lệ; nhiều ngôn ngữ có kiểu cũng cố ý hỗ trợ đệ quy tổng quát. Các khả năng của runtime và các tính chất chứng minh được của một hệ hình thức là những vấn đề khác nhau.

## 11. Lambda calculus giải thích được gì và chưa giải thích trực tiếp điều gì?

| Chủ đề | Mô hình lambda calculus thuần | Trong phần mềm thực tế |
| --- | --- | --- |
| Hàm, ứng dụng, hàm bậc cao | Có trực tiếp | Closure, callback, hàm trả về hàm |
| Currying, composition | Diễn đạt bằng λ và ứng dụng | API hàm, pipeline dữ liệu |
| Thay thế, phạm vi biến | Có quy tắc rõ | Lexical scope, trình biên dịch, công cụ phân tích |
| Số, boolean, cặp | Có thể mã hóa bằng hàm | Thường dùng kiểu và biểu diễn hiệu quả hơn |
| Đệ quy | Có thể diễn tả nhờ điểm bất động trong hệ không kiểu | Hàm tự gọi, đệ quy có tên, vòng lặp |
| Lazy/eager | Nghiên cứu qua chiến lược rút gọn | Strict/lazy runtime, iterator, thunk |
| Trạng thái có thể thay đổi | Không có toán tử thay đổi trạng thái nguyên thủy | Biến, bộ nhớ, cache, giao diện |
| I/O, mạng, thời gian, ngẫu nhiên | Không có hiệu ứng nguyên thủy trong lõi thuần | Cần mô hình hiệu ứng hoặc runtime/FFI |
| Lỗi, không kết thúc | Có thể phân tích phép rút gọn không kết thúc | Ngoại lệ, timeout, lỗi tài nguyên, xử lý kết quả |

Khi xây ứng dụng chức năng, ta thường:

1. Dùng **phần tính toán thuần** để mô tả phép biến đổi từ đầu vào thành đầu ra.
2. Đưa **dữ liệu và điều kiện hợp lệ** vào các kiểu/giá trị rõ ràng (ví dụ `Option`, `Result`).
3. Đặt **I/O và tác dụng phụ** tại những ranh giới có thể kiểm soát, với hợp đồng về lỗi và thứ tự thực thi.
4. Chọn **eager hoặc lazy** theo nhu cầu dữ liệu, hiệu năng và thời điểm muốn quan sát tác dụng phụ.

Các khái niệm **Functor** và **Monad** có thể được nhìn như những cấu trúc bổ sung quy luật để **ánh xạ và kết nối các phép tính trong một ngữ cảnh**. Lambda calculus cung cấp ngôn ngữ để diễn đạt hàm bậc cao, áp dụng và hợp thành đứng phía sau các API kiểu `map` hay `flatMap`; nhưng **không đủ** để định nghĩa cụ thể mọi Functor/Monad hay xử lý tự động I/O. Cần thêm kiểu dữ liệu, phép toán cùng các quy luật tương ứng.

## 12. Lỗi thường gặp khi học phép tính lambda

| Ngộ nhận | Sửa lại |
| --- | --- |
| “`λx. M` đã chạy hàm và cho ra kết quả.” | Đó là **biểu thức tạo hàm**; cần một ứng dụng `(... ) N` để tạo β-redex. |
| “`f x y` nghĩa là `f (x y)`.” | Áp dụng kết hợp trái: `(f x) y`. |
| “Đổi tên mọi chữ `x` thành `y` đều hợp lệ.” | Chỉ đổi tên **biến liên kết** và các lần xuất hiện đúng phạm vi; phải tránh bắt biến. |
| “Thay đối số vào thân chỉ là tìm và thay chuỗi.” | Thay thế phải **capture-avoiding**, có thể cần α-conversion. |
| “Mỗi biểu thức đều có normal form.” | Ω là biểu thức không kết thúc. |
| “Hợp lưu bảo đảm mọi cách rút gọn đều kết thúc.” | Hợp lưu là tính chất có thể nối các nhánh rút gọn, không bảo đảm kết thúc. |
| “Normal order và eager chỉ khác tốc độ.” | Chúng có thể khác cả **khả năng kết thúc** với cùng biểu thức không kiểu. |
| “Có `=>` thì hàm JavaScript là hàm thuần.” | Hàm JavaScript có thể đọc/sửa trạng thái và tạo tác dụng phụ. |
| “Church numeral chính là kiểu `number` của JavaScript.” | Church numeral là **hàm mã hóa số lần áp dụng**; JavaScript `number` là biểu diễn số của runtime. |
| “Có kiểu tĩnh thì tất cả chương trình đều dừng.” | Strong normalization chỉ được chứng minh cho các hệ hình thức có ràng buộc phù hợp, không cho mọi ngôn ngữ có kiểu. |

## 13. Bài tập và lời giải mẫu

### Bài 1 — nhận diện dạng cú pháp

Xác định đâu là trừu tượng hóa, đâu là ứng dụng; viết lại với dấu ngoặc rõ ràng:

```text
a. λx. x
b. (λx. x) y
c. f g h
d. λx. f x
```

**Gợi ý đáp án:** `a` là trừu tượng hóa; `b` là áp dụng; `c = ((f g) h)` là chuỗi áp dụng; `d = λx.(f x)` là trừu tượng hóa có một ứng dụng ở trong thân.

### Bài 2 — biến tự do

Tìm `FV` cho các biểu thức:

```text
a. λx. x z
b. λx. λy. x y
c. (λx. x) y
```

**Đáp án:**

```text
FV(λx. x z)       = {z}
FV(λx. λy. x y)   = {}
FV((λx. x) y)     = {y}
```

### Bài 3 — β-reduction và bắt biến

Rút gọn `(λx. λy. x y) y` một bước cho đúng.

**Lời giải:** Vì đối số `y` tự do có nguy cơ bị lambda bên trong bắt, đổi tên α trước:

```text
(λx. λy. x y) y
≡α (λx. λz. x z) y
→β λz. y z
```

Không được trả `λy. y y`, vì như vậy đã làm biến `y` bên ngoài mất tính tự do.

### Bài 4 — eager và normal order

Với `Ω = (λx. x x)(λx. x x)`, so sánh cách giảm `(λz. k) Ω` trong hai chiến lược.

**Đáp án:** Trong call by value theo trực giác eager, chương trình cố tính `Ω` và không kết thúc. Theo normal order, rút hàm ngoài trước: `(λz. k) Ω →β k`, nên kết thúc mà không cần tính `Ω`.

### Bài 5 — đọc Church numerals

Hãy cho biết kết quả của:

```text
TWO f x
```

và ý nghĩa của:

```text
SUCCESSOR TWO
```

**Đáp án:** `TWO f x` rút gọn về `f (f x)`, nghĩa là áp dụng `f` hai lần. `SUCCESSOR TWO` biểu diễn Church numeral ba: áp dụng `f` ba lần lên giá trị ban đầu.

### Bài 6 — liên hệ với mã ứng dụng

Phân tích đoạn TypeScript:

```ts
const addTax = (rate: number) =>
  (price: number): number => price * (1 + rate);

const withTax = addTax(0.1);
withTax(100); // 110
```

**Đáp án:** `addTax` là hàm bậc cao vì trả về một hàm; chương trình dùng currying, closure và áp dụng hàm từng bước. Nếu các tham số là số hợp lệ và bỏ qua sai số số học theo yêu cầu nghiệp vụ, đoạn tính toán không sửa trạng thái ngoài. Khả năng suy luận đầu vào–đầu ra này gắn với mô hình hàm thuần; việc dùng cú pháp `=>` **không tự động** chứng minh mọi callback khác cũng thuần.

## 14. Checklist khi vận dụng kiến thức hình thức

Khi đọc hoặc thiết kế một biểu thức dùng hàm, hãy đặt sáu câu hỏi:

1. **Đang định nghĩa hàm hay áp dụng hàm?** Dấu ngoặc và thứ tự áp dụng có rõ ràng không?
2. **Biến thuộc phạm vi nào?** Có biến tự do, shadowing, hoặc nguy cơ bắt biến khi đổi tên/thay thế không?
3. **Có thể rút gọn bước nào?** Dùng α để đổi tên an toàn, β để áp dụng và η trong điều kiện phù hợp.
4. **Phép tính có kết thúc không?** Có nhánh tự gọi hoặc đối số không kết thúc? Chiến lược eager/lazy ảnh hưởng ra sao?
5. **Hàm có thuần và dữ liệu có bất biến không?** Có đọc hoặc sửa môi trường bên ngoài khiến việc thay thế bằng giá trị không còn an toàn không?
6. **Mô hình đang xét là mô hình nào?** Lambda calculus thuần không kiểu, hệ có kiểu, hay JavaScript/TypeScript có hiệu ứng? Chỉ dùng kết luận đúng với mô hình đó.

**Ý tưởng cần giữ lại:** lambda calculus cho thấy **định nghĩa hàm + áp dụng hàm + thay thế biến có quy tắc** đủ để nghiên cứu những khía cạnh căn bản của phép tính. Những khái niệm hình thức như α, β, η, phạm vi, normal form và chiến lược đánh giá là công cụ giúp người lập trình giải thích chính xác điều gì xảy ra khi các hàm được truyền, gọi và hợp thành; từ đó thiết kế phần tính toán có thể suy luận rõ ràng trong phần mềm thực tế.
