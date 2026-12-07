# Hàm đồng nhất (identity), hàm hằng và vai trò khi hợp thành

## Mục tiêu học tập

Trong tư duy **lập trình hàm** (Functional Programming), các hàm có thể được truyền vào hàm khác, trả về như giá trị và kết nối thành chuỗi biến đổi. Hai hàm rất nhỏ — **hàm đồng nhất** (*identity function*) và **hàm hằng** (*constant function*) — đóng vai trò đặc biệt trong các chuỗi đó.

Hàm đồng nhất trả lại chính đối số; hàm hằng bỏ qua đối số và trả một giá trị cố định. Dù định nghĩa chỉ dài một dòng, chúng giúp ta hiểu **phần tử trung tính khi hợp thành**, **phép biến đổi không phụ thuộc đầu vào**, **hàm bậc cao**, các phép `map`, cũng như cách suy luận về chương trình bằng quy luật đại số.

Sau bài học, người học có thể:

- Viết và đọc chính xác `identity`, `constant` ở dạng lambda, TypeScript và ký pháp toán học.
- Phân biệt **hàm hằng** với **giá trị hằng** và nhận diện hai kiểu hàm có chữ ký khác nhau.
- Giải thích và áp dụng `f ∘ id = f`, `id ∘ f = f`, `K_a ∘ g = K_a` và `f ∘ K_a = K_{f(a)}` trong các miền kiểu phù hợp.
- Dùng `identity` và `constant` khi truyền callback, xây pipeline, kiểm tra luật `map` và biểu diễn nhánh dữ liệu.
- Hiểu tác động của tính thuần, giá trị bất biến, danh tính tham chiếu, ngữ cảnh đánh giá và tác dụng phụ đến việc áp dụng các đẳng thức.
- Đọc được ký pháp `I = λx.x` và `K = λa.λb.a` trong lambda calculus, giải một số bài tập hợp thành và kiểm thử tính chất.

## 1. Bắt đầu từ hàm như một giá trị

Một hàm thường được mô tả bằng ánh xạ từ miền đầu vào `A` sang miền đầu ra `B`:

```text
f : A → B
```

Nếu có `f: A → B` và `g: B → C`, ta có thể **hợp thành** (*compose*) chúng thành hàm `g ∘ f: A → C`, nghĩa là áp dụng `f` trước rồi áp dụng `g`:

```text
(g ∘ f)(x) = g(f(x))
```

Ví dụ:

```ts
const trim = (text: string): string => text.trim();
const length = (text: string): number => text.length;

const cleanedLength = (text: string): number =>
  length(trim(text));

cleanedLength("  chào  "); // 4
```

Trong chương trình lớn, một pipeline có thể có nhiều bước:

```text
A --f--> B --g--> C --h--> D
```

Khi thêm, bỏ hoặc sắp xếp lại *cách nhóm* các bước, ta cần biết phép biến đổi nào **không thay đổi giá trị** và phép biến đổi nào **không quan tâm đầu vào**. Đây là lúc `identity` và `constant` xuất hiện.

> Trong bài này, các đẳng thức được giải thích trước hết theo mô hình **hàm thuần**, có miền/đối miền rõ ràng và so sánh theo **kết quả quan sát được**. Các chi tiết về JavaScript có trạng thái, ngoại lệ hoặc tham chiếu hàm sẽ được phân tích riêng.

## 2. Hàm đồng nhất: trả chính đối số

Hàm đồng nhất, ký hiệu `id` hoặc `I`, được định nghĩa bởi:

```text
id_A : A → A

id_A(x) = x
```

Chỉ số `A` nhắc rằng ta đang nói đến một **hàm đồng nhất trên kiểu A**: đầu vào và đầu ra có cùng kiểu, và giá trị không bị sửa.

Trong lambda calculus:

```text
I = λx.x

I a = (λx.x) a →β a
```

Trong TypeScript:

```ts
function identity<T>(value: T): T {
  return value;
}

// Dạng arrow function:
const id = <T>(value: T): T => value;

identity(10);                  // 10
identity("hàm");               // "hàm"
identity({ active: true });    // object đã truyền vào
```

Hàm generic `<T>` mô tả rằng với mọi kiểu `T`, `identity` nhận `T` rồi trả chính giá trị `T`. Ta không cần viết `identityNumber`, `identityString` hay `identityUser` cho từng kiểu.

### 2.1. Không thay đổi giá trị không đồng nghĩa tạo bản sao

```ts
const person = { name: "An" };
const same = identity(person);

person === same; // true: cùng object
```

`identity` trả **cùng tham chiếu** nhận được. Nó không clone object, không gọi `structuredClone`, không tạo bản sao sâu và cũng không làm dữ liệu bất biến.

Ngược lại:

```ts
const copied = { ...person };

person === copied; // false: một object mới
person.name === copied.name; // true
```

Phép sao chép nông có thể giữ cùng nội dung nhưng **không phải hàm đồng nhất theo danh tính tham chiếu**. Trong các mô hình giá trị bất biến, người ta đôi khi so sánh cấu trúc theo nội dung; khi đó phép sao chép có thể tương đương về giá trị nhưng vẫn khác `id` theo một số quan sát runtime.

### 2.2. Đồng nhất khác với “hàm làm gần như không có gì”

So sánh:

```ts
const idNumber = (n: number): number => n;
const round = (n: number): number => Math.round(n);
const absolute = (n: number): number => Math.abs(n);

idNumber(-2.5); // -2.5
round(-2.5);    // -2
absolute(-2.5); // 2.5
```

Có nhiều đầu vào khiến `round(n) === n` hoặc `absolute(n) === n`. Nhưng hai hàm này **không phải identity trên toàn miền số**, vì vẫn có đầu vào làm thay đổi kết quả.

Một hàm chỉ là identity **trên miền đã nêu** nếu mọi phần tử thuộc miền ấy được giữ nguyên theo tiêu chí tương đương của mô hình.

## 3. Hàm hằng: bỏ qua đối số

Với một giá trị cố định `a: A`, hàm hằng `K_a` nhận một đối số bất kỳ trong miền `B` nhưng luôn trả `a`:

```text
K_a : B → A

K_a(x) = a      với mọi x thuộc B
```

Lưu ý: đầu ra không phụ thuộc vào `x`. Hàm vẫn **nhận đối số**; chỉ là đối số không góp phần xác định kết quả.

Trong lambda calculus, combinator `K` có dạng:

```text
K = λa.λb.a

K x y
= ((λa.λb.a) x) y
→β (λb.x) y
→β x
```

`K` nhận **giá trị cần giữ** trước, rồi nhận **đối số sẽ bỏ qua**. Đây là một hàm *curried* hai tham số.

Trong TypeScript:

```ts
const constant = <A>(value: A) =>
  <B>(_ignored: B): A => value;

const alwaysReady = constant("ready");

alwaysReady(1);             // "ready"
alwaysReady("bất kỳ");      // "ready"
alwaysReady({ id: 123 });   // "ready"

const alwaysZero = constant(0);
alwaysZero(true);           // 0
```

Quy ước đặt tên `_ignored` nói với người đọc rằng tham số được nhận nhưng không được sử dụng. Đó là tín hiệu về ý định, không phải một tính năng đặc biệt của JavaScript.

### 3.1. Hàm hằng và giá trị hằng khác nhau

```ts
const status = "ready";               // Một giá trị string.
const getStatus = () => "ready";       // Hàm không đối số.
const alwaysStatus = (_: number) => "ready"; // Hàm một đối số.
```

Ba thực thể có vai trò khác nhau:

| Biểu thức | Kiểu khái niệm | Ý nghĩa |
| --- | --- | --- |
| `"ready"` | `String` | Giá trị cụ thể |
| `() => "ready"` | `Unit → String` | Hàm không cần dữ liệu đầu vào hữu ích |
| `(_: number) => "ready"` | `Number → String` | Hàm nhận số nhưng không dùng nó |
| `constant("ready")` | `B → String` | Hàm hằng được tạo bằng hàm bậc cao |

Ký hiệu `Unit` chỉ một kiểu có một giá trị (hoặc một cách biểu diễn “không có đối số hữu ích”); nó **không đồng nhất hoàn toàn** với `void` của TypeScript trong mọi trường hợp.

Trong nhiều API nhận callback có một đối số, ta cần **một hàm** trả hằng chứ không phải một giá trị hằng đơn lẻ.

### 3.2. Hàm hằng có thực sự bất biến không?

```ts
const settings = { mode: "basic" };
const alwaysSettings = constant(settings);

alwaysSettings(1) === alwaysSettings(2); // true

settings.mode = "advanced";

alwaysSettings(3).mode; // "advanced"
```

Hàm vẫn trả **cùng tham chiếu settings**, nhưng nội dung của object có thể bị thay đổi bên ngoài. Vì vậy, khi nói “hằng”, ta đang nói **đối số của lời gọi không ảnh hưởng kết quả trả về**; nếu giá trị đóng gói là object mutable hoặc hàm có tác dụng phụ, không nên suy ra cả hệ thống có ngữ nghĩa bất biến.

Nếu cần bất biến, hãy áp dụng chính sách dữ liệu bất biến riêng (đóng gói, immutable structures, copy khi phù hợp hoặc kiểm soát sở hữu tham chiếu).

## 4. Hợp thành hàm: nơi identity trở thành phần tử trung tính

Nhắc lại định nghĩa:

```text
(g ∘ f)(x) = g(f(x))
```

Với `f: A → B`, ta có **hai luật đơn vị**:

```text
id_B ∘ f = f          -- Đơn vị bên trái

f ∘ id_A = f          -- Đơn vị bên phải
```

Đẳng thức đầu đúng vì:

```text
(id_B ∘ f)(x)
= id_B(f(x))
= f(x)
```

Đẳng thức sau đúng vì:

```text
(f ∘ id_A)(x)
= f(id_A(x))
= f(x)
```

Cả hai vế có cùng kết quả cho mọi `x: A`. Ta nói `id` là **phần tử trung tính của phép hợp thành hàm**.

### 4.1. Minh họa bằng TypeScript

```ts
const compose = <A, B, C>(
  outer: (b: B) => C,
  inner: (a: A) => B,
) => (a: A): C => outer(inner(a));

const plusOne = (n: number): number => n + 1;
const square = (n: number): number => n * n;

const leftIdentity = compose(identity, plusOne);
const rightIdentity = compose(plusOne, identity);

leftIdentity(5);   // 6
rightIdentity(5);  // 6
plusOne(5);        // 6

const composed = compose(square, plusOne);
composed(5);       // square(plusOne(5)) = 36
```

Các hàm `compose(identity, plusOne)` và `plusOne` **tương đương về kết quả** đối với những giá trị số đầu vào, nhưng không nhất thiết có **cùng tham chiếu hàm**:

```ts
compose(identity, plusOne) === plusOne; // false: tạo wrapper mới
```

Do đó, “bằng nhau” trong luật hợp thành không đồng nghĩa với `===` trong JavaScript. Nếu hệ thống quan sát danh tính hàm, tên hàm, stack trace hoặc thuộc tính gắn lên function object, cần cân nhắc ngữ nghĩa bổ sung.

### 4.2. Sơ đồ hai đường đi tương đương

```mermaid
flowchart LR
    A["A"] -->|"f"| B["B"]
    A -->|"id_A"| A2["A"]
    A2 -->|"f"| B
    B -->|"id_B"| B2["B"]
```

Đường trực tiếp `A → B` qua `f`, đường thêm `id_A` ở trước hoặc `id_B` ở sau đều cho cùng kết quả theo ngữ nghĩa hàm thuần.

## 5. Hàm hằng khi hợp thành: hấp thụ và biến đổi hằng

Gọi `K_a` là hàm luôn trả `a`. Khi hợp thành, cần phân biệt **đặt hàm hằng ở ngoài** và **đặt hàm hằng ở trong**.

### 5.1. Hàm hằng ở phía ngoài

Cho `g: C → B` và `K_a: B → A`. Khi đó:

```text
K_a ∘ g : C → A

(K_a ∘ g)(x)
= K_a(g(x))
= a
```

Vì vậy:

```text
K_a ∘ g = K_a    (trên miền C phù hợp)
```

Dù `g` xử lý giá trị ra sao, kết quả cuối cùng vẫn là `a`. Trong đại số hàm, một hàm hằng thích hợp ở **bên trái phép hợp thành** hoạt động như một dạng phần tử hấp thụ đối với kết quả.

```ts
const allNumbersToText = compose(
  constant("ignored"),
  (n: number) => n * n,
);

allNumbersToText(2);   // "ignored"
allNumbersToText(999); // "ignored"
```

**Chú ý:** Trong JavaScript eager, `n => n * n` vẫn được gọi trước khi `constant("ignored")` nhận kết quả. Do đó, sự “hấp thụ” ở đây là **hấp thụ về giá trị đầu ra**, không tự bảo đảm loại bỏ phép tính hoặc tác dụng phụ của `g`.

### 5.2. Hàm hằng ở phía trong

Cho `K_a: C → A` và `f: A → B`. Khi đó:

```text
f ∘ K_a : C → B

(f ∘ K_a)(x)
= f(K_a(x))
= f(a)
```

Vì `f(a)` không phụ thuộc `x`, ta được:

```text
f ∘ K_a = K_{f(a)}
```

Đây vẫn là **một hàm hằng**, nhưng giá trị hằng của nó là `f(a)` chứ không nhất thiết là `a`.

```ts
const toLabel = (n: number): string => "Mã " + n;
const alwaysSeven = constant(7);

const alwaysLabel = compose(toLabel, alwaysSeven);

alwaysLabel("đầu vào A"); // "Mã 7"
alwaysLabel("đầu vào B"); // "Mã 7"
```

### 5.3. Hai thứ tự hợp thành không giống nhau

```text
K_a ∘ f      = K_a

f ∘ K_a      = K_{f(a)}
```

Chúng chỉ trùng ý nghĩa trong các trường hợp đặc biệt, chẳng hạn `f(a) = a` với kiểu thích hợp. **Hợp thành không giao hoán nói chung**: `f ∘ g` thường khác `g ∘ f`.

Ví dụ lấy `f(x) = x + 1` và `a = 3`:

```text
(K_3 ∘ f)(10) = K_3(11) = 3

(f ∘ K_3)(10) = f(3) = 4
```

Đây là phản ví dụ đơn giản cho việc đổi thứ tự hai bước chỉ vì cả hai đều là hàm.

### 5.4. Bảng so sánh nhanh

| Biểu thức | Đầu ra trên `x` | Tính chất |
| --- | --- | --- |
| `id(x)` | `x` | Giữ nguyên đầu vào |
| `(f ∘ id)(x)` | `f(x)` | Identity bên trong không đổi `f` |
| `(id ∘ f)(x)` | `f(x)` | Identity bên ngoài không đổi `f` |
| `(K_a ∘ f)(x)` | `a` | Bỏ qua kết quả của `f` |
| `(f ∘ K_a)(x)` | `f(a)` | Luôn áp dụng `f` cho giá trị cố định `a` |

Các phương trình phải **đúng kiểu**. Không thể hợp thành tùy tiện hàm nhận chuỗi với một hàm trả object không tương thích rồi kết luận theo công thức toán học.

## 6. Identity và constant dưới góc nhìn lambda calculus

Trong lambda calculus thuần, hai biểu thức rất nổi tiếng:

```text
I = λx.x              -- Identity combinator
K = λa.λb.a           -- Constant combinator
```

Một **combinator** trong cách dùng này là một biểu thức lambda **đóng**, tức không có biến tự do.

### 6.1. I là phép tính không thay đổi đối số

```text
I z
= (λx.x) z
→β z
```

Phép **beta reduction** `(λx.M) N →β M[x := N]` mô tả việc áp dụng hàm bằng thay thế đối số vào thân hàm, với yêu cầu tránh bắt nhầm biến tự do.

### 6.2. K là phép tính chọn đối số đầu tiên

```text
K a b
= ((λx.λy.x) a) b
→β (λy.a) b
→β a
```

Hai đối số được cung cấp theo **thứ tự**. Hàm `K` lấy đối số đầu tiên rồi trả về nó bất kể đối số thứ hai.

Có thể đặt cạnh nhau:

```text
I a       →β a
K a b     →β a
K a       →β λb.a
```

Sau khi nhận `a`, `K a` chính là **hàm hằng trả `a`**. Điều này giải thích tại sao helper `constant(value)` trong TypeScript trả về một hàm.

### 6.3. Biến tự do và ký pháp viết tắt

```text
λx.x          -- Biểu thức đóng: x bị λx ràng buộc.
λx.a          -- Nếu a không được ràng buộc bên ngoài thì a tự do.
λa.λx.a       -- Biểu thức đóng: a và x đều bị ràng buộc.
```

`K_a = λx.a` thường được dùng như **ký pháp viết tắt trong ngữ cảnh đã có giá trị a cố định**. Bản thân biểu thức `λx.a` có biến tự do `a` nếu đứng độc lập; combinator `K = λa.λx.a` mới là biểu thức đóng.

### 6.4. Quan hệ với lựa chọn dữ liệu

`K` có thể hiểu là hàm **chọn phần tử thứ nhất** của hai tham số. Hàm chọn phần tử thứ hai có thể định nghĩa:

```text
K₂ = λa.λb.b
```

Trong TypeScript:

```ts
const first = <A>(a: A) => <B>(_b: B): A => a;
const second = <A>(_a: A) => <B>(b: B): B => b;

first("trái")(99);  // "trái"
second("trái")(99); // 99
```

Các hàm nhỏ như thế là nền tảng để mô tả lựa chọn, phép chiếu (*projection*) từ cặp dữ liệu và các combinator phức tạp hơn. Chúng không thay thế việc thiết kế kiểu dữ liệu có nghĩa rõ ràng trong ứng dụng thật.

## 7. Khi identity làm callback mặc định

Hàm bậc cao có thể nhận một **phép biến đổi tùy chọn**. Nếu người gọi không truyền phép biến đổi, `identity` là một lựa chọn tự nhiên: giữ nguyên đầu vào.

```ts
function transformOrKeep<A>(
  input: A,
  transform: (value: A) => A = identity,
): A {
  return transform(input);
}

transformOrKeep(5);                        // 5
transformOrKeep(5, (n) => n + 2);         // 7
transformOrKeep(" an ", (s) => s.trim()); // "an"
```

Hợp đồng ở đây là **endomorphism**: hàm biến đổi có kiểu `A → A`. Nếu callback cần chuyển `A → B` với `B` khác `A`, không thể tùy tiện dùng identity làm giá trị mặc định mà vẫn giữ cùng chữ ký kết quả.

### 7.1. Pipeline với bước tùy chọn

```ts
type TextTransform = (text: string) => string;

function buildFormatter(
  normalize: TextTransform = identity,
  decorate: TextTransform = identity,
): TextTransform {
  return (text) => decorate(normalize(text));
}

const basic = buildFormatter();
basic(" An "); // " An "

const tidy = buildFormatter((s) => s.trim());
tidy(" An ");  // "An"

const titled = buildFormatter(
  (s) => s.trim(),
  (s) => "[" + s + "]",
);
titled(" An "); // "[An]"
```

Các bước mặc định là identity nên **không cần thêm điều kiện rẽ nhánh** trong thân pipeline. Việc bỏ qua một bước được biểu diễn bằng chính một hàm trung tính theo phép hợp thành.

### 7.2. Không dùng identity để che giấu lỗi

Nếu một bước bắt buộc phải giải mã dữ liệu không hợp lệ hoặc xác thực quyền, đặt identity làm mặc định có thể **vô tình bỏ qua bảo vệ nghiệp vụ**. Chỉ dùng identity khi “không biến đổi” là phương án **hợp lệ theo hợp đồng**.

Ví dụ: bỏ qua bước định dạng để hiển thị raw text có thể chấp nhận trong công cụ nội bộ, nhưng bỏ qua bước xác thực chữ ký số tuyệt đối không phải một fallback vô hại.

## 8. Constant trong callback và phép biến đổi cấu trúc

Hàm hằng hữu ích khi giao diện cần nhận một hàm nhưng quyết định của ta **không phụ thuộc giá trị callback nhận vào**.

### 8.1. Map mọi phần tử sang cùng một nhãn

```ts
const ids = [101, 102, 103];

const statuses = ids.map(constant("pending"));
// ["pending", "pending", "pending"]
```

Ở đây, `map` **vẫn duyệt các phần tử** và tạo danh sách cùng độ dài, chỉ thay mỗi giá trị bằng `"pending"`. Đừng nhầm phép này với `filter` hoặc `reduce`:

```ts
ids.filter(() => true);         // [101, 102, 103]
ids.map(constant(0));           // [0, 0, 0]
ids.reduce((sum) => sum + 1, 0); // 3
```

Hàm hằng có thể được dùng ở callback của `map`, `filter` hoặc các API khác, nhưng **ý nghĩa ngữ cảnh phụ thuộc vào phép toán bao ngoài**. `map(constant(0))` giữ số lượng phần tử theo mô hình danh sách thông thường; `filter(constant(true))` giữ mọi phần tử.

### 8.2. Identity và constant khi map qua Option

Xét kiểu `Option<A>` gồm `some(value)` và `none`:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none: Option<never> = { tag: "none" };

function mapOption<A, B>(
  input: Option<A>,
  f: (a: A) => B,
): Option<B> {
  return input.tag === "some"
    ? some(f(input.value))
    : none;
}
```

Ví dụ:

```ts
const present: Option<number> = some(42);
const absent: Option<number> = none;

mapOption(present, identity);          // some(42)
mapOption(absent, identity);           // none

mapOption(present, constant("ready")); // some("ready")
mapOption(absent, constant("ready"));  // none
```

**Điểm mấu chốt:** truyền hàm hằng vào `mapOption` **không biến `none` thành `some("ready")`**. `map` giữ ý nghĩa ngữ cảnh: chỉ chạy callback khi có giá trị. Nếu nghiệp vụ muốn cung cấp một giá trị mặc định khi thiếu dữ liệu, cần một thao tác khác như `getOrElse` hoặc `fold` của Option.

### 8.3. Identity và các luật của Functor

Luật **identity** của Functor:

```text
map(id, fa) ≈ fa
```

Luật **composition**:

```text
map(g, map(f, fa)) ≈ map(g ∘ f, fa)
```

Hai luật nói rằng `map` của một ngữ cảnh hợp lệ phải tương thích với hàm đồng nhất và hợp thành. Chúng cho phép viết lại pipeline một cách có cơ sở khi callback thuần và khái niệm tương đương được xác định rõ.

Không nên suy ngược rằng mọi hàm tên `map` đều tự động thỏa luật: một hiện thực tự ý đảo danh sách sau khi map sẽ vi phạm luật identity đối với thứ tự phần tử.

## 9. Dùng constant để biểu diễn nhánh, nhưng không làm mất ý nghĩa dữ liệu

Một bài toán hay gặp là **phân loại đầu vào**. Khi nhiều đầu vào khác nhau cần cùng kết quả, hàm hằng diễn đạt sự bỏ qua giá trị:

```ts
type Role = "guest" | "member" | "admin";
type Access = "none" | "read" | "all";

const guestAccess = constant<Access>("none");
const memberAccess = constant<Access>("read");

const accessForRole = (role: Role): Access => {
  if (role === "guest") return guestAccess(role);
  if (role === "member") return memberAccess(role);
  return "all";
};

accessForRole("guest"); // "none"
accessForRole("admin"); // "all"
```

Trong ví dụ nhỏ, viết trực tiếp `return "none"` có thể **đơn giản hơn**. Hàm hằng hữu ích rõ nhất khi phải truyền callback vào một cấu trúc tổng quát: bộ định tuyến, parser combinator, pipeline, `map` hoặc cấu hình quy tắc xử lý.

### 9.1. Branch thay vì callback giả

Ví dụ một giao diện chọn chiến lược:

```ts
type Decision<A> = (input: A) => boolean;

function choose<A, B>(
  predicate: Decision<A>,
  whenTrue: (input: A) => B,
  whenFalse: (input: A) => B,
): (input: A) => B {
  return (input) =>
    predicate(input) ? whenTrue(input) : whenFalse(input);
}

const labelAmount = choose<number, string>(
  (amount) => amount >= 100_000,
  constant("đơn lớn"),
  constant("đơn thường"),
);

labelAmount(120_000); // "đơn lớn"
labelAmount(30_000);  // "đơn thường"
```

`choose` là một hàm bậc cao chọn chiến lược theo đầu vào. Hai nhánh ở đây là **hàm hằng**, nên quyết định cuối chỉ phụ thuộc vào predicate, không cần đọc lại số tiền trong từng nhánh.

Nếu nhánh thực sự cần dùng `amount` để tính kết quả, truyền hàm có sử dụng đầu vào thay vì cố dùng constant.

### 9.2. Đừng biến hàm hằng thành cách che giấu phụ thuộc

Hàm hằng chỉ đáng tin cậy khi giá trị được đóng gói có ngữ nghĩa rõ ràng. Ví dụ:

```ts
let currentStatus = "pending";

const readCurrentStatus = (_: number): string => currentStatus;

readCurrentStatus(1);   // "pending"
currentStatus = "done";
readCurrentStatus(1);   // "done"
```

Hàm này **bỏ qua đối số**, nhưng không còn là hàm hằng theo nghĩa toán học trong môi trường có trạng thái thay đổi: kết quả phụ thuộc biến `currentStatus`. Không được đánh đồng “callback không dùng tham số” với “pure constant function”.

## 10. Kiểu dữ liệu cho composition: điều kiện để các luật đúng

Một trong những lợi ích của việc học `identity` và `constant` là ta có thể **kiểm tra nhanh tính đúng kiểu** của biểu thức hàm.

Cho:

```text
f : A → B
g : B → C
id_A : A → A
id_B : B → B
id_C : C → C
```

Các biểu thức sau hợp kiểu:

```text
g ∘ f       : A → C
f ∘ id_A    : A → B
id_B ∘ f    : A → B
id_C ∘ g ∘ f : A → C
```

Nhưng `id_A ∘ f` chỉ có nghĩa khi **đầu ra của f** có kiểu phù hợp với `A`. Với `f: A → B`, nếu `A` và `B` khác nhau, phải dùng `id_B` ở phía ngoài.

### 10.1. Kiểu hàm hằng phải chọn miền đúng

```text
a : A
K_a^B : B → A

f : C → B
K_a^B ∘ f : C → A

g : A → D
g ∘ K_a^B : B → D
```

Chữ `B` trong `K_a^B` biểu thị kiểu đối số **bị bỏ qua**. Các ngôn ngữ có generic như TypeScript có thể xây hàm hằng dùng được với nhiều kiểu đối số, nhưng trong một phép hợp thành cụ thể, kiểu đầu vào và đầu ra vẫn phải khớp.

### 10.2. Tương đương theo kết quả hay theo toàn bộ quan sát?

Trong lý thuyết hàm thuần, hai hàm thường được xem là **tương đương ngoại diên** (*extensionally equivalent*) nếu cho cùng kết quả ở mọi đầu vào hợp lệ.

Trong JavaScript, người dùng còn có thể quan sát:

- Hai function object có cùng tham chiếu hay không.
- Có callback nào bị gọi, gọi mấy lần, theo thứ tự nào.
- Có ghi log, gọi mạng, ném ngoại lệ hoặc thay đổi state không.
- Thời gian chạy, số lần cấp phát và chi tiết lỗi ở mức runtime.

Do đó, các luật về `id` và `K` nên được hiểu trong **mô hình ngữ nghĩa đã chọn**, không phải cam kết rằng mọi phép thay thế đều bảo toàn toàn bộ hành vi runtime trong các chương trình có hiệu ứng.

## 11. Tính thuần và chiến lược đánh giá: nơi phép biến đổi có thể gây hiểu nhầm

### 11.1. Hàm hằng không tự làm đối số trở nên lazy

Xét:

```ts
const alwaysOk = constant("ok");

const fail = (): number => {
  throw new Error("Đã đánh giá đối số");
};

// alwaysOk(fail()); // Ném lỗi trước khi vào thân alwaysOk.
```

JavaScript đánh giá biểu thức đối số **trước khi gọi** hàm thông thường. Dù `alwaysOk` không dùng đối số, `fail()` vẫn được thực thi trước và ném lỗi.

Nếu thật sự cần **hoãn phép tính**, phải thay đổi giao diện:

```ts
const ignoreThunk = <A, B>(
  value: A,
  _deferred: () => B,
): A => value;

ignoreThunk("ok", () => fail()); // "ok": fail không được gọi
```

Thunk `() => B` chỉ là **mô tả phép tính chưa chạy**; việc nó có được đánh giá hay không tùy hàm tiêu thụ. Thunk không mặc nhiên memoize và không làm tác dụng phụ bên trong trở thành thuần.

### 11.2. Luật hấp thụ của constant và hiệu ứng

Về kết quả, `K_a ∘ f = K_a`. Nhưng giả sử `f` ghi log:

```ts
const logs: string[] = [];

const noisy = (n: number): number => {
  logs.push("đã nhận " + n);
  return n * 2;
};

const withNoisy = compose(constant("ok"), noisy);

withNoisy(3);         // "ok"
logs;                 // ["đã nhận 3"]

const withoutNoisy = constant("ok");
withoutNoisy(3);      // "ok"
// Không thêm log.
```

Hai hàm cho **cùng giá trị trả về**, nhưng chúng không tương đương nếu log là một quan sát quan trọng. Cũng tương tự với callback ném ngoại lệ hoặc không kết thúc.

Vì thế, khi dùng quy luật để xóa một bước khỏi pipeline, cần xác nhận bước bị bỏ là **thuần và kết thúc trên miền đầu vào đang xét**, hoặc hợp đồng hệ thống cho phép bỏ những hiệu ứng liên quan.

### 11.3. Identity không giải quyết tham số ẩn và mutation

```ts
const state = { count: 0 };

const mutate = (s: typeof state): typeof state => {
  s.count += 1;
  return s;
};

const composed = compose(identity, mutate);

composed(state);
state.count; // 1: identity không ngăn mutate sửa object.
```

`identity` không thêm tác dụng phụ nhưng cũng không “rửa sạch” tác dụng phụ của `mutate`. Nếu muốn dễ suy luận, ưu tiên **phép biến đổi bất biến**:

```ts
type Counter = Readonly<{ count: number }>;

const nextCounter = (s: Counter): Counter =>
  ({ count: s.count + 1 });

const original: Counter = { count: 0 };
const updated = nextCounter(original);

original.count; // 0
updated.count;  // 1
```

## 12. Kiểm tra các quy luật bằng ví dụ và kiểm thử

Những quy luật nhỏ có thể được dùng để thử các helper `compose`, `identity` và `constant`. Trong ví dụ này, chúng ta kiểm tra **giá trị đầu ra của hàm thuần**.

```ts
import assert from "node:assert/strict";

const samples = [-5, -1, 0, 2, 7];

const increment = (n: number): number => n + 1;
const double = (n: number): number => n * 2;

for (const x of samples) {
  // Hai luật identity.
  assert.equal(compose(identity, increment)(x), increment(x));
  assert.equal(compose(increment, identity)(x), increment(x));

  // Constant ở ngoài: kết quả luôn là 99.
  assert.equal(
    compose(constant(99), increment)(x),
    99,
  );

  // Constant ở trong: kết quả luôn là increment(3) = 4.
  assert.equal(
    compose(increment, constant(3))(x),
    4,
  );

  // Hợp thành thông thường.
  assert.equal(
    compose(double, increment)(x),
    double(increment(x)),
  );
}
```

Các bài test trên cho thấy luật đúng với **tập mẫu được chọn**, chưa chứng minh cho mọi giá trị/hàm. Một cách suy luận tổng quát là dùng định nghĩa và thay vào phương trình:

```text
(id ∘ f)(x)     = id(f(x)) = f(x)
(f ∘ id)(x)     = f(id(x)) = f(x)

(K_a ∘ f)(x)    = K_a(f(x)) = a
(f ∘ K_a)(x)    = f(K_a(x)) = f(a)
```

Vì các biến đổi đúng theo định nghĩa với mọi `x` trong miền hợp lệ, các phương trình được thiết lập trong mô hình hàm thuần.

### 12.1. Phản ví dụ cho một định nghĩa “identity” sai

```ts
const almostIdentity = (n: number): number =>
  Math.max(0, n);

almostIdentity(2);  // 2
almostIdentity(-2); // 0
```

Nếu chỉ test số không âm, người viết dễ tưởng nó là `id`. Nhưng trên toàn miền `number`, `almostIdentity` không giữ nguyên số âm. Do đó, phải **xác định miền và tính chất cần giữ**, rồi kiểm tra cả các trường hợp biên và phản ví dụ.

### 12.2. Chú ý các giá trị đặc biệt của JavaScript

`NaN`, `-0`, `undefined`, object có getter hoặc Proxy có thể khiến phép so sánh `===` và những quan sát runtime không giống phép bằng nhau toán học. Ví dụ:

```ts
NaN === NaN;     // false
Object.is(NaN, NaN); // true

0 === -0;        // true
Object.is(0, -0); // false
```

Hàm `identity` vẫn trả chính giá trị nhận vào; chỉ riêng **phép đo “bằng nhau”** của test cần phù hợp với loại dữ liệu và yêu cầu của API.

## 13. Các nhầm lẫn phổ biến

1. **“Identity luôn tạo ra một bản sao cùng nội dung.”** Sai. `identity(x)` trả chính `x`, kể cả với object và tham chiếu.
2. **“Hàm hằng là một chuỗi hoặc số hằng.”** Sai. `K_a` là **hàm** nhận đối số và luôn trả `a`; giá trị `a` chỉ là dữ liệu.
3. **“Hàm không dùng tham số chắc chắn thuần.”** Sai. Nó có thể đọc biến toàn cục, thời gian, số ngẫu nhiên hoặc gây I/O.
4. **“`f ∘ id` và `id ∘ f` lúc nào cũng có cùng function object như `f`.”** Sai trong JavaScript nếu `compose` tạo wrapper mới; luật nói về ngữ nghĩa hàm.
5. **“`K_a ∘ f` có thể bỏ gọi `f` trong mọi chương trình.”** Không đúng nếu `f` gây hiệu ứng, ném lỗi hoặc không kết thúc.
6. **“`f ∘ K_a = K_a`.”** Sai nói chung. Kết quả là `K_{f(a)}` khi đúng kiểu.
7. **“Hợp thành các hàm có thể đổi thứ tự tùy ý.”** Sai. Hợp thành thường kết hợp nhưng **không giao hoán**.
8. **“`map(constant(v))` biến ngữ cảnh rỗng thành có giá trị v.”** Sai. `map` phải giữ ý nghĩa của ngữ cảnh theo quy luật; với `Option.none` vẫn là `none`.
9. **“Identity làm callback mặc định lúc nào cũng an toàn.”** Sai nếu bước đó phải bắt buộc xác thực hoặc bảo vệ nghiệp vụ.
10. **“Hàm hằng làm mọi đầu vào trở nên lazy.”** Sai. JavaScript đánh giá đối số hàm trước khi gọi, trừ khi ta chủ động truyền thunk hoặc dùng cơ chế trì hoãn phù hợp.
11. **“Đơn vị của phép cộng và identity là cùng một giá trị.”** Không đúng. `0` là phần tử đơn vị của phép cộng số, còn `id` là hàm đơn vị của phép hợp thành.
12. **“Hai hàm có cùng kết quả vài lần chạy là tương đương.”** Không đủ. Cần xét toàn miền đầu vào và các quan sát liên quan theo hợp đồng.

## 14. Bài tập thực hành

**Bài 1 — Định nghĩa.** Viết hàm `identity` và hàm tạo `constant` bằng TypeScript generic. Cho biết kiểu của `identity("hi")` và `constant(10)("bỏ qua")`.

**Bài 2 — Rút gọn theo luật.** Giả sử `f: A → B` và `g: B → C` là hàm thuần. Rút gọn:

```text
a) id_B ∘ f ∘ id_A
b) id_C ∘ g ∘ f
c) K_0 ∘ f
d) g ∘ K_b        với b : B
```

Lưu ý kiểm tra kiểu cho từng biểu thức.

**Bài 3 — Khác biệt thứ tự.** Cho `f(n) = n * 2` và `K_3(n) = 3`. Tính `(K_3 ∘ f)(10)` và `(f ∘ K_3)(10)`. Vì sao hai kết quả khác nhau?

**Bài 4 — Lambda calculus.** Thực hiện beta reduction:

```text
a) (λx.x) 42

b) ((λa.λb.a) "trái") "phải"

c) (λf.λx.f x) (λy.y)
```

**Bài 5 — Map và ngữ cảnh.** Cho `mapOption`, `some(7)` và `none` như mục 8. Dự đoán kết quả khi `mapOption` nhận `identity` hoặc `constant("x")`. Giải thích vì sao `none` không thành `some("x")`.

**Bài 6 — Pure hay không?** Xét các hàm:

```ts
const a = (x: number) => x;
const b = (_: number) => Math.random();
const c = (_: number) => "ok";

let count = 0;
const d = (_: number) => ++count;
```

Hàm nào là identity, hàm nào là constant theo mô hình thuần? Hàm nào có đầu vào không tường minh hoặc tác dụng phụ?

**Bài 7 — Thiết kế callback.** Xây một hàm `choose<A,B>` nhận predicate và hai callback. Dùng `constant` để phân loại một số thành `"chẵn"` hoặc `"lẻ"`, không viết lại hai hàm thủ công.

**Bài 8 — Hành vi quan sát được.** Cho `noisy` ghi log và trả `n * 2`. Tại sao `compose(constant("ok"), noisy)` và `constant("ok")` cho cùng chuỗi nhưng không thể thay thế tùy ý khi log là một yêu cầu nghiệp vụ?

**Bài 9 — Identity và clone.** Với `const x = { id: 1 }`, so sánh `identity(x) === x` với `({ ...x }) === x`. Nêu tình huống việc thay clone bằng identity sẽ làm thay đổi hành vi.

**Bài 10 — Kiểu hàm.** Cho `parse: string → number` và `format: number → string`, nêu kiểu của `format ∘ parse`. Identity nào đặt ở trước `parse`, identity nào đặt ở sau `format` để toàn biểu thức giữ nguyên ý nghĩa?

### Gợi ý đáp án

- **Bài 1:** `const identity = <T>(x:T):T => x`; `const constant = <A>(a:A) => <B>(_b:B):A => a`. Hai kết quả lần lượt là `string` với giá trị `"hi"` và `number` với giá trị `10`.
- **Bài 2:** a) `f`; b) `g ∘ f`; c) `K_0` với miền được chuyên biệt hóa đúng kiểu; d) `K_{g(b)}`.
- **Bài 3:** `K_3(f(10)) = 3` và `f(K_3(10)) = 6`. Hợp thành không giao hoán.
- **Bài 4:** a) `42`; b) `"trái"`; c) `λx.(λy.y) x →β λx.x` (cùng ý nghĩa identity).
- **Bài 5:** `some(7)`, `none`, `some("x")`, `none` tương ứng. `mapOption` không gọi callback ở nhánh `none`.
- **Bài 6:** `a` là identity; `c` là constant thuần; `b` không phải constant theo nghĩa kết quả cố định vì đọc RNG; `d` tăng trạng thái ngoài nên không thuần.
- **Bài 7:** Dùng `choose((n:number)=>n%2===0, constant("chẵn"), constant("lẻ"))`.
- **Bài 8:** Bản có `noisy` vẫn ghi log; nếu log được quan sát, hai chương trình không tương đương về hành vi.
- **Bài 9:** `identity(x) === x` là `true`, còn `({ ...x }) === x` là `false`. Nếu caller dựa vào tham chiếu để phát hiện thay đổi hoặc sau này có mutation, hai cách có thể khác hành vi.
- **Bài 10:** `format ∘ parse : string → string`; thêm `id_string` ở trước `parse` hoặc sau `format` mà không đổi kết quả trong mô hình hàm thuần.

## Kết luận

**Hàm đồng nhất** `id(x) = x` là phần tử trung tính khi hợp thành: thêm nó trước hoặc sau một hàm thuần không làm đổi ý nghĩa. **Hàm hằng** `K_a(x) = a` là phép biến đổi bỏ qua đối số; khi hợp thành, `K_a ∘ f` luôn trả `a`, còn `f ∘ K_a` luôn trả `f(a)`. Hai hàm ngắn này làm rõ bản chất của hàm bậc cao, phép curry, các callback mặc định và cách vận dụng quy luật trong pipeline.

Khi đưa chúng vào phần mềm thực tế, cần phân biệt **tương đương về kết quả** với **cùng tham chiếu hoặc cùng tác dụng phụ**, và không dùng identity để lược bỏ các bước kiểm tra bắt buộc. Tư duy từ những hàm cơ bản này tạo nền móng cho các khái niệm sâu hơn như Functor, Monad, hợp thành phép biến đổi thuần và thiết kế chương trình dễ suy luận.
