# Quy luật đơn vị trái, đơn vị phải và tính kết hợp

**Monad** không chỉ là một kiểu dữ liệu có phương thức `flatMap` hoặc `bind`. Điều giúp Monad hữu ích cho việc suy luận về chương trình là **ba quy luật**: **đơn vị trái** (*left identity*), **đơn vị phải** (*right identity*) và **tính kết hợp** (*associativity*). Chúng cho biết cách đưa một giá trị vào ngữ cảnh và cách nối các phép tính có ngữ cảnh phải nhất quán với nhau.

Bài thuộc chương **Monad** của module **FUNCTIONAL_PROGRAMMING**. Nội dung tập trung vào mô hình hàm thuần, dữ liệu bất biến, hàm bậc cao và hợp thành, đồng thời liên hệ với đệ quy, lazy evaluation, Functor/Applicative và cách kiểm soát tác dụng phụ trong phần mềm thực tế.

Sau bài học, người học có thể:

1. Phát biểu đúng ba luật Monad bằng ký hiệu `pure`/`flatMap` và đọc chúng bằng ngôn ngữ tự nhiên.
2. Giải thích vai trò của từng luật khi tái cấu trúc pipeline gồm những bước có thể thất bại.
3. Kiểm chứng từng luật bằng phân tích trường hợp cho `Option` và `Result`.
4. Hiểu quan hệ giữa các luật với hợp thành Kleisli, `map`, `flatten` và Applicative.
5. Phân biệt **tương đương giá trị theo mô hình** với sự bằng nhau tham chiếu hoặc hành vi quan sát được của mã có tác dụng phụ.

## 1. Trước hết: Monad giải quyết bài toán nào?

Một hàm thông thường biến một giá trị kiểu `A` thành một giá trị kiểu `B`:

\[
f : A \rightarrow B
\]

Nhưng nhiều bước trong ứng dụng không chỉ trả về `B`, mà trả một **kết quả trong ngữ cảnh** `M<B>`:

```text
parseUserId: string → Option<number>
findUser:    number → Option<User>
getEmail:    User   → Option<string>
```

Nếu dùng `map` thông thường để gọi hàm trả `Option`, ta có thể nhận một ngữ cảnh lồng:

```text
Option<Option<User>>
```

Trong khi đó, ta thường muốn **nối các bước**, dừng khi thiếu dữ liệu nhưng tiếp tục khi có dữ liệu. Monad cung cấp hai thao tác khái niệm:

- `pure` (cũng gọi `of`, `return` trong một số tài liệu): đưa một giá trị `A` vào ngữ cảnh `M<A>`.
- `flatMap` (cũng gọi `bind`, ký hiệu `>>=`): dùng giá trị `A` bên trong `M<A>` để chọn một phép tính tiếp theo có kiểu `A → M<B>`, rồi thu về `M<B>` thay vì `M<M<B>>`.

Với kiểu dữ liệu `M` đã chọn:

\[
\operatorname{pure}: A \rightarrow M(A)
\]

\[
\operatorname{flatMap}: M(A)\times(A\rightarrow M(B))\rightarrow M(B)
\]

Sơ đồ trực giác:

```mermaid
flowchart LR
    A["m: M<A>"] --> B["flatMap(m, f)"]
    F["f: A → M<B>"] --> B
    B --> C["M<B>"]
    P["pure(a)"] --> D["M<A>"]
```

Ký hiệu `M<A>` là một **cách viết khái niệm**, không ngụ ý `M` bắt buộc là một hộp vật lý. `Option`, `Result`, danh sách, `Reader` hay `State` đều có thể là những ngữ cảnh khác nhau nếu ta định nghĩa thao tác đúng luật.

**Điểm mấu chốt:** một cấu trúc chỉ được xem là Monad theo định nghĩa đang học khi các thao tác `pure` và `flatMap` phù hợp kiểu **và thỏa cả ba luật**. Đặt tên phương thức `bind` không thay thế được các luật.

## 2. Phát biểu chính xác ba luật Monad

Cho:

```text
a : A
m : M<A>
f : A → M<B>
g : B → M<C>
```

Ba luật sau phải đúng theo khái niệm **tương đương** được chọn cho ngữ cảnh `M`.

### 2.1. Đơn vị trái — Left identity

\[
\boxed{\operatorname{flatMap}(\operatorname{pure}(a),f)\ \simeq\ f(a)}
\]

Đọc: **Đưa một giá trị vào ngữ cảnh rồi lập tức chuyển nó qua `f` phải tương đương với gọi thẳng `f` trên giá trị đó.**

`pure(a)` đóng vai trò **đơn vị bên trái** của thao tác nối phép tính.

```text
pure(a) ──flatMap(f)──> f(a)

a ──────────f────────> f(a)
```

### 2.2. Đơn vị phải — Right identity

\[
\boxed{\operatorname{flatMap}(m,\operatorname{pure})\ \simeq\ m}
\]

Đọc: **Nối một phép tính đã có với bước chỉ đưa giá trị của nó trở lại đúng ngữ cảnh không được thay đổi ý nghĩa phép tính.**

`pure` đóng vai trò **đơn vị bên phải**: sau khi `m` đã tạo kết quả trong `M`, bước `pure` không được bổ sung một hiệu ứng hay biến đổi ngoài hợp đồng.

### 2.3. Tính kết hợp — Associativity

\[
\boxed{
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
\ \simeq\
\operatorname{flatMap}\bigl(m,\lambda x.\operatorname{flatMap}(f(x),g)\bigr)
}
\]

Đọc: **Nối ba phép tính theo cách nhóm bên trái hoặc bên phải phải cho cùng ý nghĩa**, miễn là **thứ tự phụ thuộc** của các bước vẫn là `m` → `f` → `g`.

```text
Cách 1: (m >>= f) >>= g
Cách 2:  m >>= (x => f(x) >>= g)
```

Tính kết hợp **không phải** tính giao hoán. Luật không cho phép tự đổi `f` và `g`, cũng không nói có thể chạy các bước theo thứ tự tùy ý.

| Luật | Phát biểu ngắn | Giúp ta làm gì? |
| --- | --- | --- |
| Đơn vị trái | `pure(a) >>= f ≃ f(a)` | Thêm/bỏ bước bao giá trị ban đầu mà không đổi ý nghĩa |
| Đơn vị phải | `m >>= pure ≃ m` | Loại bỏ bước “bọc lại” thừa |
| Tính kết hợp | `(m >>= f) >>= g ≃ m >>= (x => f(x) >>= g)` | Thay đổi cách đặt ngoặc và trích tách các pipeline |

Trong bài, dấu `≃` **không mặc định là `===` của JavaScript**. Ta sẽ định nghĩa rõ thế nào là tương đương cho từng ví dụ.

## 3. Tạo một Monad `Option` tự chứa

Dùng TypeScript biểu diễn `Option<T>` bằng hai nhánh: **có giá trị** và **không có giá trị**.

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const some = <T>(value: T): Option<T> => ({
  tag: "some",
  value
});

const none = <T>(): Option<T> => ({
  tag: "none"
});
```

Với `Option`, phép đưa giá trị vào ngữ cảnh là `some`:

```ts
const pureOption = <T>(value: T): Option<T> => some(value);
```

Thao tác `flatMap`:

```ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none<B>();
}
```

Quy tắc kết hợp hai nhánh:

| Đầu vào | Callback | Kết quả |
| --- | --- | --- |
| `Some(a)` | `f: A → Option<B>` | Chính `f(a)` |
| `None` | Không gọi callback | `None` |

`flatMapOption` **không tự chọn giá trị mặc định**, **không ném lỗi khi thiếu dữ liệu** và **không tạo thêm lớp `Option`**.

Ví dụ một bước nghiệp vụ có thể thất bại:

```ts
const parsePositiveInt = (raw: string): Option<number> => {
  const trimmed = raw.trim();

  if (!/^[0-9]+$/.test(trimmed)) {
    return none<number>();
  }

  const number = Number(trimmed);

  return Number.isSafeInteger(number) && number > 0
    ? some(number)
    : none<number>();
};

const reciprocal = (n: number): Option<number> =>
  n === 0 ? none<number>() : some(1 / n);

const parsed = parsePositiveInt("25"); // Some(25)
const inverse = flatMapOption(parsed, reciprocal); // Some(0.04)
```

`parsePositiveInt` chỉ nhận chuỗi gồm chữ số thập phân và kiểm tra miền số nguyên dương an toàn; `reciprocal` mô tả cách chia có thể thiếu kết quả nếu nhận `0`. Trong ví dụ, cả hai là **hàm thuần**.

## 4. Chứng minh đơn vị trái bằng `Option`

Luật:

\[
\operatorname{flatMapOption}(\operatorname{pureOption}(a),f)
\simeq f(a)
\]

Thay định nghĩa của `pureOption(a)`:

```text
flatMapOption(pureOption(a), f)
= flatMapOption(Some(a), f)
= f(a)
```

Vì nhánh `Some(a)` của `flatMapOption` **trả chính kết quả `f(a)`**, nên hai vế tương đương theo cách quan sát kết quả `Option`.

Ví dụ:

```ts
const next = (n: number): Option<string> =>
  n > 0
    ? some(`ID-${n}`)
    : none<string>();

const left = flatMapOption(pureOption(7), next);
const right = next(7);

// left  = Some("ID-7")
// right = Some("ID-7")
```

Ngay cả khi `next(7)` trả `None`, hai vế vẫn trả `None`.

**Tại sao quan trọng?** Nếu một bước chỉ có giá trị ban đầu, ta được phép đưa nó vào pipeline `flatMap` mà không thay đổi ý nghĩa:

```ts
const direct = next(7);
const viaMonad = flatMapOption(pureOption(7), next);
```

### Phản ví dụ: thao tác không giữ luật đơn vị trái

Giả sử có một triển khai sai luôn bỏ qua callback:

```ts
function brokenFlatMap<A, B>(
  _input: Option<A>,
  _next: (a: A) => Option<B>
): Option<B> {
  return none<B>();
}
```

Với `a = 7` và `next(7) = Some("ID-7")`:

```text
brokenFlatMap(Some(7), next) = None
next(7)                     = Some("ID-7")
```

Hai vế khác nhau; vì vậy không thể coi `brokenFlatMap` là phép `bind` của Monad `Option` hợp luật.

## 5. Chứng minh đơn vị phải bằng `Option`

Luật:

\[
\operatorname{flatMapOption}(m,\operatorname{pureOption})
\simeq m
\]

Xét **đầy đủ hai trường hợp** của `Option`.

**Trường hợp 1: `m = Some(a)`**

```text
flatMapOption(Some(a), pureOption)
= pureOption(a)
= Some(a)
= m
```

**Trường hợp 2: `m = None`**

```text
flatMapOption(None, pureOption)
= None
= m
```

Vì `Option` chỉ có hai nhánh, ta đã kiểm tra đủ cấu trúc ngữ cảnh theo định nghĩa đang dùng.

```ts
const present: Option<number> = some(10);
const absent: Option<number> = none<number>();

const presentAgain = flatMapOption(present, pureOption);
// Some(10)

const absentAgain = flatMapOption(absent, pureOption);
// None
```

Đây là lý do **bước “đóng gói lại” không thay đổi kết quả**. Nó không được biến `None` thành `Some(defaultValue)` hay tự thay giá trị `Some`.

### Phản ví dụ: che giấu lỗi phá luật đơn vị phải

Ví dụ sai đối với `Result` là một `bind` tự đổi mọi lỗi thành `"UNKNOWN"` thay vì giữ nguyên thông tin lỗi:

```ts
// Mã giả cho ý tưởng sai, không phải hàm Result hợp luật:
// badBind(Err("NOT_FOUND"), pure) = Err("UNKNOWN")
// Trong khi m = Err("NOT_FOUND").
```

Nếu hai lỗi có ý nghĩa khác nhau với người dùng, chúng **không tương đương**. Luật đơn vị phải yêu cầu `m >>= pure` **không làm mất thông tin của `m`**.

## 6. Chứng minh tính kết hợp bằng `Option`

Nhớ công thức:

\[
(m \mathbin{>>=} f)\mathbin{>>=}g
\ \simeq\
m\mathbin{>>=}(\lambda x.f(x)\mathbin{>>=}g)
\]

Trong đó `f: A → Option<B>` và `g: B → Option<C>`.

### Khi `m = None`

**Vế trái:**

```text
flatMapOption(flatMapOption(None, f), g)
= flatMapOption(None, g)
= None
```

**Vế phải:**

```text
flatMapOption(None, x => flatMapOption(f(x), g))
= None
```

Callback không được chạy ở hai vế.

### Khi `m = Some(a)`

**Vế trái:**

```text
flatMapOption(flatMapOption(Some(a), f), g)
= flatMapOption(f(a), g)
```

**Vế phải:**

```text
flatMapOption(Some(a), x => flatMapOption(f(x), g))
= flatMapOption(f(a), g)
```

Hai vế có cùng biểu thức còn lại. Điều này vẫn đúng dù `f(a)` là `Some(b)` hay `None`.

### Ví dụ cụ thể với ba bước

```ts
const f = (raw: string): Option<number> =>
  parsePositiveInt(raw);

const g = (id: number): Option<string> =>
  id < 100 ? some(`user-${id}`) : none<string>();

const original: Option<string> = some("12");

const left = flatMapOption(
  flatMapOption(original, f),
  g
);

const right = flatMapOption(
  original,
  raw => flatMapOption(f(raw), g)
);

// Cả hai = Some("user-12")
```

Các bước thực hiện vẫn theo thứ tự logic: lấy `raw`, thực hiện `f(raw)`, rồi nếu thành công thực hiện `g(id)`. Luật chỉ cho phép **đổi chỗ dấu ngoặc kết hợp**, không đổi ý nghĩa phụ thuộc dữ liệu.

Sơ đồ:

```mermaid
flowchart TD
    M["m: Option<A>"] --> L["Vế trái: flatMap(m, f)"]
    L --> LG["flatMap(kết quả, g)"]
    M --> R["Vế phải: flatMap(m, a => ...)"]
    R --> RF["f(a)"]
    RF --> RG["flatMap(f(a), g)"]
    LG --> E["Kết quả tương đương"]
    RG --> E
```

## 7. `Result`: các luật giữ nguyên đường thành công và thất bại

Với `Result<A,E>`, ngữ cảnh thể hiện một giá trị thành công hoặc **lỗi thuộc kiểu `E`**:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A, E>(value: A): Result<A, E> => ({
  ok: true,
  value
});

const err = <A, E>(error: E): Result<A, E> => ({
  ok: false,
  error
});

function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return input.ok
    ? next(input.value)
    : { ok: false, error: input.error };
}
```

Trong một Monad `Result<_,E>` đang xét, **kiểu lỗi `E` được giữ cố định**, và `pure` là nhánh thành công:

```ts
const pureResult = <A, E>(value: A): Result<A, E> =>
  ok<A, E>(value);
```

Ví dụ chuỗi phép kiểm tra:

```ts
type ErrorCode = "EMPTY" | "BAD_NUMBER" | "TOO_LARGE";

const parseNumber = (raw: string): Result<number, ErrorCode> => {
  if (raw.trim() === "") return err<number, ErrorCode>("EMPTY");

  const value = Number(raw);

  return Number.isFinite(value)
    ? ok<number, ErrorCode>(value)
    : err<number, ErrorCode>("BAD_NUMBER");
};

const limit = (n: number): Result<number, ErrorCode> =>
  n <= 100
    ? ok<number, ErrorCode>(n)
    : err<number, ErrorCode>("TOO_LARGE");

const result = flatMapResult(
  parseNumber("120"),
  limit
);
// Err("TOO_LARGE")
```

Khi đầu vào đã là `Err`, callback **không chạy** và lỗi được giữ nguyên. Khi đầu vào là `Ok(a)`, `flatMapResult` gọi callback và **trả đúng kết quả callback**. Hai quy tắc này đủ để lập luận ba luật tương tự `Option`.

### Kiểm tra từng luật với lỗi

**Đơn vị trái:**

```text
flatMapResult(Ok(a), f) = f(a)
```

**Đơn vị phải:**

```text
flatMapResult(Ok(a), pureResult) = Ok(a)
flatMapResult(Err(e), pureResult) = Err(e)
```

**Tính kết hợp:**

- Với `Err(e)`, hai cách nhóm đều trả `Err(e)` mà không gọi `f` hoặc `g`.
- Với `Ok(a)`, hai cách nhóm đều trở thành `flatMapResult(f(a),g)`. Nếu `f(a)` lỗi, hai phía cũng cùng giữ lỗi đó.

Đó là cơ sở để tái tổ chức pipeline `Result` **mà không vô tình bỏ qua nhánh lỗi**.

**Phân biệt lỗi dự kiến và ngoại lệ:** `Result` chỉ mô hình hóa những lỗi ta đưa vào kiểu `E`. Nếu callback ném ngoại lệ JavaScript, không kết thúc hoặc gây I/O ngoài hợp đồng, ba luật không tự bảo đảm tất cả hành vi runtime tương đương với mô hình thuần.

## 8. Quan hệ với `map` và `flatten`

Một trong những lý do Monad tiếp nối kiến thức **Functor** là `map` có thể diễn tả qua `flatMap` và `pure`:

\[
\operatorname{map}(m,f)
=
\operatorname{flatMap}(m,x\mapsto \operatorname{pure}(f(x)))
\]

Ví dụ:

```ts
function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B
): Option<B> {
  return flatMapOption(
    input,
    value => pureOption(f(value))
  );
}
```

Nếu `f` trả một giá trị thường `B`, kết quả là `Option<B>`. Nếu `f` **đã trả** `Option<B>`, dùng `map` sẽ tạo `Option<Option<B>>`:

```ts
const fromText = (raw: string): Option<number> =>
  parsePositiveInt(raw);

const nested = mapOption(
  some("42"),
  fromText
);
// Option<Option<number>>; Some(Some(42))

const flat = flatMapOption(
  some("42"),
  fromText
);
// Option<number>; Some(42)
```

Một thao tác liên quan là **`flatten`/`join`**, dùng để gộp hai lớp ngữ cảnh:

\[
\operatorname{join}:M(M(A))\rightarrow M(A)
\]

Với `Option`:

```ts
const flattenOption = <T>(
  input: Option<Option<T>>
): Option<T> => flatMapOption(input, inner => inner);

flattenOption(some(some(42)));  // Some(42)
flattenOption(some(none<number>())); // None
flattenOption(none<Option<number>>()); // None
```

Ta có mối quan hệ:

\[
\operatorname{flatMap}(m,f)
=
\operatorname{join}(\operatorname{map}(m,f))
\]

Trong mô hình trừu tượng, `pure`, `map`, `join` cũng có thể dùng để phát biểu các luật Monad dưới dạng khác. Dù chọn API nào, **luật đồng nhất/kết hợp của phép nối** vẫn là nền tảng để suy luận.

### So sánh với Applicative

| Cấu trúc | Thao tác điển hình | Khả năng mô tả |
| --- | --- | --- |
| Functor | `map: M<A> × (A→B) → M<B>` | Biến đổi giá trị bên trong một ngữ cảnh |
| Applicative | `pure`, `ap`, `map2` | Kết hợp nhiều phép tính có ngữ cảnh theo cấu trúc được xác định trước |
| Monad | `pure`, `flatMap` | Chọn phép tính có ngữ cảnh kế tiếp **dựa trên giá trị** của bước trước |

Một Monad chuẩn có thể suy ra cách hoạt động kiểu Functor và Applicative phù hợp, nhưng không phải mọi Functor/Applicative đều cho phép một `flatMap` hợp luật. Bài đang tập trung vào **ba luật Monad**, không đồng nhất tất cả cấu trúc nói trên.

## 9. Ba luật và hợp thành Kleisli

Hợp thành thông thường của hai hàm thuần có kiểu:

```text
f : A → B
g : B → C
g ∘ f : A → C
```

Nhưng với các hàm **trả ngữ cảnh**:

```text
f : A → M<B>
g : B → M<C>
```

Ta không thể gọi trực tiếp `g(f(a))`, vì `g` cần `B` chứ không cần `M<B>`.

**Hợp thành Kleisli** nối các hàm này bằng `flatMap`:

\[
(g\star f)(a) = \operatorname{flatMap}(f(a),g)
\]

Ví dụ TypeScript cho `Option`:

```ts
function composeKOption<A, B, C>(
  first: (a: A) => Option<B>,
  second: (b: B) => Option<C>
): (a: A) => Option<C> {
  return a => flatMapOption(first(a), second);
}
```

Dùng:

```ts
const readId = (raw: string): Option<number> =>
  parsePositiveInt(raw);

const findLabel = (id: number): Option<string> =>
  id <= 99 ? some(`user-${id}`) : none<string>();

const readLabel = composeKOption(readId, findLabel);

readLabel("12");  // Some("user-12")
readLabel("abc"); // None
```

### Các luật Monad trở thành luật của hợp thành Kleisli

Xem `pure` như **hàm đơn vị**:

- Đơn vị trái: `composeKOption(pureOption, f)` có ý nghĩa giống `f`.
- Đơn vị phải: `composeKOption(f, pureOption)` có ý nghĩa giống `f`.
- Tính kết hợp: `composeKOption(composeKOption(f,g),h)` tương đương `composeKOption(f,composeKOption(g,h))`, khi các kiểu khớp.

Đây là một trong những cách hiểu giàu giá trị nhất: **Monad biến những hàm “trả kết quả có ngữ cảnh” thành các mũi tên có thể hợp thành nhất quán.** Ta có thể tách, gom hoặc đổi dấu ngoặc các bước mà vẫn giữ ý nghĩa trong mô hình đang xét.

**Không phải hoán đổi:** `f` → `g` → `h` vẫn giữ thứ tự phụ thuộc; luật chỉ quyết định cách nhóm và sự hiện diện của đơn vị.

## 10. Danh sách: luật đúng nhưng ngữ cảnh là nhiều khả năng

Đối với danh sách hữu hạn thông thường, một mô hình Monad quen thuộc là:

```ts
const pureArray = <T>(value: T): T[] => [value];

function flatMapArray<A, B>(
  items: readonly A[],
  f: (value: A) => readonly B[]
): B[] {
  return items.flatMap(value => [...f(value)]);
}
```

Để ý việc một callback trả **nhiều kết quả**. `flatMapArray` nối kết quả của từng phần tử theo **thứ tự duyệt**:

```ts
const candidates = [1, 2];

const variants = (n: number): readonly number[] =>
  [n, n * 10];

flatMapArray(candidates, variants);
// [1, 10, 2, 20]
```

Các luật được thấy qua cấu trúc danh sách:

**Đơn vị trái**:

```text
flatMapArray([a], f) = các phần tử của f(a)
```

**Đơn vị phải**:

```text
flatMapArray([a,b], x => [x]) = [a,b]
```

**Tính kết hợp**: nối các danh sách sau khi mở rộng từng phần tử theo cách nhóm khác nhau vẫn cho thứ tự kết quả tương đương, với giả định sử dụng mảng **dày đặc**, callback thuần và không thay đổi dữ liệu trong quá trình duyệt.

### Lưu ý quan trọng về danh sách JavaScript

`Array.prototype.flatMap` có những hành vi đặc thù của JavaScript, như **bỏ qua vị trí rỗng** (*holes*) ở mảng nguồn. Vì thế, khi phát biểu luật cho *danh sách* trong mô hình toán học, nên giả sử danh sách là dãy phần tử thông thường, không có hole, proxy/generator có hiệu ứng, hoặc mutation bất ngờ.

Ví dụ phản chứng với nguồn mảng thưa:

```ts
const sparse = Array<number>(2);
sparse[1] = 7;

// sparse[0] là hole; đây không phải danh sách dày đặc.
const flattened = sparse.flatMap(x => [x]);
// Kết quả thực tế chứa [7], không giữ hole.
```

Đây là khác biệt giữa **mô hình danh sách thuần** và **đặc tính runtime của Array**. Ta không nên tuyên bố luật cho mọi đối tượng JavaScript chỉ vì nó có phương thức `flatMap`.

## 11. Reader: ba luật như các đẳng thức hàm trên môi trường

`Reader<Env, A>` là một **hàm cần môi trường `Env`** để tạo giá trị `A`:

```ts
type Reader<Env, A> = (env: Env) => A;

function pureReader<Env, A>(value: A): Reader<Env, A> {
  return _env => value;
}

function flatMapReader<Env, A, B>(
  input: Reader<Env, A>,
  next: (value: A) => Reader<Env, B>
): Reader<Env, B> {
  return env => next(input(env))(env);
}
```

Giải thích cơ chế:

1. Khi nhận `env`, tính `input(env)` để được `A`.
2. Truyền `A` vào `next` để chọn **Reader tiếp theo**.
3. Cung cấp **cùng `env`** cho Reader đó để nhận `B`.

Ví dụ:

```ts
type Config = Readonly<{
  basePrice: number;
  vatRate: number;
}>;

const readPrice: Reader<Config, number> =
  config => config.basePrice;

const priceWithTax: Reader<Config, number> =
  flatMapReader(
    readPrice,
    price => config => price * (1 + config.vatRate)
  );

priceWithTax({ basePrice: 100, vatRate: 0.1 }); // 110
```

### Suy luận luật đơn vị và kết hợp

**Đơn vị trái:**

```text
flatMapReader(pureReader(a), f)(env)
= f(pureReader(a)(env))(env)
= f(a)(env)
```

**Đơn vị phải:**

```text
flatMapReader(m, pureReader)(env)
= pureReader(m(env))(env)
= m(env)
```

**Tính kết hợp:** cả hai cách nhóm, khi chạy với cùng `env`, đều tính `m(env)`, chọn `f(a)` và dùng `env` để nhận `b`, rồi chọn `g(b)` và chạy tiếp với `env`. Do đó chúng bằng nhau **theo kết quả hàm trên từng môi trường**, với giả định các Reader và callback thuần theo mô hình.

`Reader` giúp nhận ra **ngữ cảnh không nhất thiết là container có dữ liệu bên trong**; nó có thể là một phép tính chờ môi trường. Các luật vẫn dùng cùng công thức `pure`/`flatMap`.

## 12. State: luật bảo toàn cách truyền trạng thái

Một ví dụ có chiều sâu hơn là **State**, biểu diễn phép tính nhận trạng thái vào, trả **giá trị cùng trạng thái mới**:

```ts
type State<S, A> = (state: S) => readonly [A, S];
```

Ta định nghĩa:

```ts
function pureState<S, A>(value: A): State<S, A> {
  return state => [value, state];
}

function flatMapState<S, A, B>(
  input: State<S, A>,
  next: (value: A) => State<S, B>
): State<S, B> {
  return initialState => {
    const [value, nextState] = input(initialState);
    return next(value)(nextState);
  };
}
```

Đối với `State`, điểm quan trọng là **truyền trạng thái kết quả của bước trước** vào bước kế tiếp. Nếu vô tình đưa `initialState` cho cả hai bước, quy luật và ngữ nghĩa truyền trạng thái có thể bị phá.

Ví dụ một phép tính tăng bộ đếm:

```ts
const increment: State<number, number> = count =>
  [count, count + 1];

const program: State<number, string> =
  flatMapState(
    increment,
    first => flatMapState(
      increment,
      second => pureState<number, string>(
        `trước=${first}, sau-lần-1=${second}`
      )
    )
  );

program(0);
// ["trước=0, sau-lần-1=1", 2]
```

**Chứng minh khái quát bằng thực thi trên trạng thái:**

- `pureState(a)(s)` trả `[a,s]`; vì thế **đơn vị trái** không thay đổi dữ liệu hoặc trạng thái mà `f(a)` nhận.
- `flatMapState(m,pureState)(s)` chạy `m(s)` nhận `[a,s1]`, sau đó `pureState(a)(s1)` trả lại `[a,s1]`; đó là **đơn vị phải**.
- Với **tính kết hợp**, cả hai cách nhóm đều truyền trạng thái theo chuỗi `s0 → s1 → s2 → s3`, tương ứng với `m`, `f`, `g`. Chúng không nhân đôi hoặc bỏ qua bước trạng thái nào.

Nếu so sánh các giá trị `State` bằng `===` trong JavaScript, hai hàm tạo ở hai biểu thức thường không bằng nhau về danh tính tham chiếu. Tương đương phù hợp ở đây là **cùng hành vi trên mọi trạng thái đầu vào được phép**, trong mô hình hàm thuần.

## 13. Mối liên hệ với đệ quy và lazy evaluation

`flatMap` có thể giúp viết chuỗi phép tính rất dễ đọc, nhưng **không tự chứng minh một chương trình kết thúc**.

```ts
const never = (n: number): Option<number> => never(n);

// Đây là hàm không kết thúc bình thường trong mô hình; runtime thực tế
// thường báo tràn ngăn xếp khi gọi.
```

Nếu đưa `never` vào một nhánh được `flatMapOption` thực thi, cả pipeline có thể không có kết quả. Luật Monad thường được trình bày cho những hàm thuộc phạm vi mô hình đã chọn; không được suy rằng chỉ cần trả `Option` thì tất cả phép tính đều **toàn phần**.

Cũng cần phân biệt **đánh giá sớm** và **lười**:

```ts
const fromValue = flatMapOption(
  some(10),
  value => some(value + 1)
);
```

Trong JavaScript, các đối số để gọi `flatMapOption` được tính sớm. Với `Option` trong ví dụ, nhánh `next` chỉ chạy nếu `input` là `Some`; nếu `input` là `None`, callback không chạy. Tuy nhiên, các biểu thức **tạo giá trị đối số** đã chạy trước khi vào `flatMapOption`.

Một thunk trì hoãn **phần thân** phép tính:

```ts
const delayed = () => flatMapOption(
  some(10),
  value => some(value + 1)
);

// Lúc tạo delayed chưa chạy thân hàm.
// Chỉ delayed() mới thực hiện chuỗi tính toán.
```

**Call by need** có chia sẻ kết quả, còn thunk bình thường có thể thực hiện lại mỗi lần gọi. Việc Monad có một phép `flatMap` không quyết định nó phải eager, lazy hoặc memoize. Các luật cần được diễn giải trong mô hình đánh giá tương ứng và với những quan sát được phép.

## 14. Tác dụng phụ và giới hạn của “bằng nhau”

Ba luật Monad thường được dùng để **đổi cách viết chương trình mà không đổi ý nghĩa**. Nhưng phải xác định **ý nghĩa được quan sát** là gì.

### 14.1. Hai kết quả giống nhau không đồng nghĩa cùng tham chiếu

```ts
const x = some({ id: 1 });
const y = some({ id: 1 });

// x === y là false vì hai object khác nhau.
// Nhưng hai giá trị có thể tương đương về cấu trúc dữ liệu.
```

Với `Option` hoặc `Result` thuần, luật thường so sánh **nhánh và nội dung**, không yêu cầu object mới có cùng danh tính.

### 14.2. Log, I/O và thời gian có thể làm thay đổi quan sát

```ts
let calls = 0;

const effectful = (n: number): Option<number> => {
  calls += 1;
  return some(n + 1);
};
```

Trong những ví dụ rất đơn giản, hai phía của luật có thể cùng gọi `effectful` một lần và trả giá trị giống nhau. Tuy nhiên, với **một triển khai Monad hoặc ngữ cảnh có hiệu ứng** và các chi tiết về thời điểm chạy, số lần đánh giá hay cache, quan hệ “tương đương” phải nêu **quan sát nào là hợp lệ** và giả định **các phép tính được mô hình hóa thế nào**.

Đặc biệt, **không được lấy các luật Monad thuần để tự ý xóa, nhân đôi, hoán đổi hoặc chạy song song các lệnh I/O**. Tính kết hợp không phải một giấy phép đổi thứ tự hiệu ứng: `m`, `f` và `g` vẫn có thứ tự phụ thuộc.

### 14.3. Cẩn thận khi dùng Promise như một Monad

Có thể viết phép nối kết quả bất đồng bộ:

```ts
const flatMapPromise = <A, B>(
  input: Promise<A>,
  next: (value: A) => Promise<B>
): Promise<B> => input.then(next);

const purePromise = <T>(value: T): Promise<T> =>
  Promise.resolve(value);
```

Kiểu và hình dạng của chúng giống `pure`/`flatMap`. Trong phạm vi **quan sát giá trị hoàn tất** và những giả định phù hợp, chúng gợi trực giác về ba luật.

Nhưng với **Promise JavaScript thực tế**, việc tạo/khởi động tác vụ, thứ tự microtask, identity của Promise, log và rejection có thể quan sát được. `Promise.resolve(x)` có thể tạo hoặc dùng lại Promise tùy đầu vào, `.then()` tạo Promise mới, và executor của `new Promise(...)` chạy ngay lúc khởi tạo. Vì vậy không nên tuyên bố mọi biểu thức Promise viết lại theo luật Monad đều giữ nguyên **toàn bộ** hành vi quan sát được của runtime.

Với tác vụ bất đồng bộ có hiệu ứng, một số thư viện dùng **`Task`/thunk trả Promise** để mô tả việc khởi động một tác vụ thay vì chỉ nắm một Promise đã được tạo. Ngay cả như vậy vẫn cần định nghĩa rõ tương đương, quản lý hủy, timeout và thứ tự hiệu ứng.

## 15. Luật Monad hướng dẫn refactor như thế nào?

Giả sử pipeline xác thực một định danh và tìm email:

```ts
type User = Readonly<{ id: number; email: string }>;

const findUser = (id: number): Option<User> =>
  id === 7
    ? some({ id: 7, email: "user@example.test" })
    : none<User>();

const getEmail = (user: User): Option<string> =>
  user.email.length > 0
    ? some(user.email)
    : none<string>();
```

### Phiên bản 1: lồng các `flatMap`

```ts
const original = flatMapOption(
  flatMapOption(parsePositiveInt("7"), findUser),
  getEmail
);

// Some("user@example.test")
```

### Phiên bản 2: nhóm khác theo luật kết hợp

```ts
const regrouped = flatMapOption(
  parsePositiveInt("7"),
  id => flatMapOption(findUser(id), getEmail)
);

// Some("user@example.test")
```

Nếu các hàm thành phần thuần và `Option` tuân ba luật, ta có thể **chứng minh hai biểu thức tương đương**. Sự đổi dấu ngoặc có thể giúp:

- Trích `id => flatMapOption(findUser(id), getEmail)` thành một hàm riêng.
- Tái sử dụng các bước trong một luồng khác.
- Viết unit test cho từng đoạn xử lý.
- Chuyển từ cú pháp lồng sâu sang cách đọc tuyến tính mà vẫn giữ hợp đồng lỗi.

Dùng hợp thành Kleisli:

```ts
const findEmail = composeKOption(findUser, getEmail);
const fromInput = composeKOption(parsePositiveInt, findEmail);

fromInput("7");   // Some("user@example.test")
fromInput("bad"); // None
```

Những phép **thêm/bỏ đơn vị** cũng hợp lệ:

```ts
const direct = getEmail({ id: 7, email: "user@example.test" });

const withLeftUnit = flatMapOption(
  pureOption<User>({ id: 7, email: "user@example.test" }),
  getEmail
);

// direct và withLeftUnit tương đương về nội dung Option.
```

```ts
const source = parsePositiveInt("7");
const withRightUnit = flatMapOption(source, pureOption);

// source và withRightUnit tương đương về nội dung Option.
```

**Không nên refactor mù quáng:** nếu mã có callback ném lỗi, side effect hoặc dữ liệu bị thay đổi ngoài ý muốn, hãy kiểm tra lại các giả định của luật và mục tiêu quan sát. Luật là **cơ sở suy luận**, không phải bảo đảm bỏ qua ngữ nghĩa runtime.

## 16. Kiểm thử ba luật bằng dữ liệu mẫu

Bài tập thử luật có hai tầng:

1. **Lập luận từ định nghĩa** `pure`/`flatMap` để chứng minh cho mọi trường hợp thuộc mô hình.
2. **Kiểm thử dữ liệu mẫu** hoặc property-based testing để phát hiện lỗi triển khai.

Ví dụ kiểm tra `Option<number>` bằng các hàm thuần:

```ts
const eqOptionNumber = (
  left: Option<number>,
  right: Option<number>
): boolean =>
  left.tag === right.tag &&
  (
    left.tag === "none" ||
    (
      right.tag === "some" &&
      Object.is(left.value, right.value)
    )
  );

const identity = (n: number): Option<number> => some(n);

const plusOne = (n: number): Option<number> => some(n + 1);
const onlyEven = (n: number): Option<number> =>
  n % 2 === 0 ? some(n * 2) : none<number>();

const samples: readonly Option<number>[] = [
  none<number>(),
  some(-2),
  some(0),
  some(3)
];

const plainSamples = [-2, 0, 3];

for (const a of plainSamples) {
  // Luật đơn vị trái.
  if (!eqOptionNumber(
    flatMapOption(pureOption(a), plusOne),
    plusOne(a)
  )) {
    throw new Error("Left identity failed");
  }
}

for (const m of samples) {
  // Luật đơn vị phải.
  if (!eqOptionNumber(
    flatMapOption(m, identity),
    m
  )) {
    throw new Error("Right identity failed");
  }

  // Luật kết hợp.
  const left = flatMapOption(
    flatMapOption(m, plusOne),
    onlyEven
  );

  const right = flatMapOption(
    m,
    n => flatMapOption(plusOne(n), onlyEven)
  );

  if (!eqOptionNumber(left, right)) {
    throw new Error("Associativity failed");
  }
}
```

`identity` ở đây có kiểu `number → Option<number>` và đúng vai trò của `pure` **trên miền number**. Hàm so sánh `eqOptionNumber` chỉ phục vụ ví dụ với nội dung kiểu số; đối với object, danh sách, Reader hoặc State cần **khái niệm bằng nhau thích hợp** (so cấu trúc hoặc chạy cùng đầu vào).

**Một vài mẫu kiểm thử không phải chứng minh tổng quát.** Khi dùng property-based testing, nên sinh các giá trị và các hàm **thuần, kết thúc** trong miền cần xét, đồng thời kiểm tra các nhánh như `None`, `Err`, số biên và trường hợp bất thường phù hợp với hợp đồng.

## 17. Những ngộ nhận phổ biến

| Nhận định | Giải thích đúng |
| --- | --- |
| “Monad là một hộp chứa giá trị.” | Chỉ là trực giác hạn chế; `Reader` và `State` mô tả phép tính phụ thuộc môi trường hoặc trạng thái. |
| “Chỉ cần có hàm tên `flatMap` là thành Monad.” | Cần `pure`, kiểu tương ứng và thỏa **ba luật**. |
| “Đơn vị trái cho phép xóa bất kỳ bước đầu nào.” | Chỉ cho phép thay `flatMap(pure(a), f)` bằng `f(a)` theo ngữ nghĩa phù hợp. |
| “Đơn vị phải nghĩa là có thể đổi lỗi thành mặc định.” | Không; `m >>= pure` phải giữ ý nghĩa của `m`, gồm cả nhánh thiếu/lỗi. |
| “Tính kết hợp cho phép đảo vị trí hai phép tính.” | Không; nó chỉ đổi cách nhóm, giữ thứ tự phụ thuộc `m` → `f` → `g`. |
| “Kết quả bằng nhau nghĩa là hai object bằng `===`.” | Không; luật thường xét bằng nhau về giá trị/cấu trúc hoặc ngữ nghĩa quan sát. |
| “Monad tự làm mọi callback thuần và an toàn.” | Không; callback có thể ném lỗi, không kết thúc hoặc tạo tác dụng phụ. |
| “Monad và Applicative giống hệt nhau.” | Applicative ghép theo cấu trúc biết trước; Monad có thể chọn bước sau dựa trên giá trị trước. |
| “Dùng `flatMap` là mã sẽ chạy nhanh hơn.” | Không; chi phí phụ thuộc ngữ cảnh, cách đánh giá và dữ liệu. |
| “Một Promise là phép tính lazy.” | Không mặc nhiên; nhiều tác vụ đã được khởi động khi Promise được tạo. |
| “Các luật cho phép hoán đổi I/O.” | Không; thứ tự hiệu ứng phải được xem xét theo ngữ nghĩa của ngữ cảnh. |
| “`Result` đảm bảo mọi lỗi runtime đều thành `Err`.” | Không; chỉ các lỗi được mã hóa tường minh, không bao quát mọi exception, timeout hay lỗi hệ thống. |

## 18. Bài tập tự kiểm tra và lời giải

### Bài 1. Điền tên luật

Cho `x: A`, `m: M<A>`, `f: A → M<B>`, `g: B → M<C>`. Hãy gọi tên từng phương trình:

```text
(a) flatMap(pure(x), f) ≃ f(x)

(b) flatMap(m, pure) ≃ m

(c) flatMap(flatMap(m, f), g)
    ≃ flatMap(m, x => flatMap(f(x), g))
```

**Đáp án:** `(a)` đơn vị trái, `(b)` đơn vị phải, `(c)` tính kết hợp.

### Bài 2. Tại sao `None` không gọi callback?

```ts
let calls = 0;

const result = flatMapOption(none<number>(), n => {
  calls += 1;
  return some(n * 2);
});
```

**Đáp án:** Nhánh `none` của `flatMapOption` trả `None` ngay, không gọi callback; `calls === 0`. Việc dùng biến đếm ở đây chỉ để quan sát, còn luật Monad chuẩn nên được phát biểu trong mô hình phù hợp với hiệu ứng.

### Bài 3. Kiểm tra luật đơn vị trái

```ts
const f = (n: number): Option<string> =>
  n > 0 ? some(`N-${n}`) : none<string>();
```

Tính:

```text
flatMapOption(pureOption(2), f)
f(2)
```

**Đáp án:** Cả hai là `Some("N-2")`. Với `-1`, cả hai cùng là `None`, nên luật không chỉ đúng ở nhánh thành công.

### Bài 4. Kiểm tra luật đơn vị phải với `Result`

Cho `m = Err("NOT_FOUND")` và `pureResult(x) = Ok(x)`. Kết quả của `flatMapResult(m, pureResult)` là gì?

**Đáp án:** Vẫn là `Err("NOT_FOUND")`; nhánh lỗi được giữ nguyên. Nếu một triển khai đổi lỗi thành `"UNKNOWN"` thì không thỏa đơn vị phải theo ngữ nghĩa phân biệt các mã lỗi.

### Bài 5. Đổi dấu ngoặc theo luật kết hợp

Biến đổi:

```ts
flatMapOption(
  flatMapOption(some("18"), parsePositiveInt),
  reciprocal
)
```

thành cách nhóm bên phải.

**Đáp án:**

```ts
flatMapOption(
  some("18"),
  raw => flatMapOption(
    parsePositiveInt(raw),
    reciprocal
  )
)
```

Cả hai cho `Some(1/18)` theo ngữ nghĩa số của JavaScript với dữ liệu mẫu (không cần đồng nhất tuyệt đối với số hữu tỉ toán học).

### Bài 6. Vì sao không thể thay `flatMap` bằng `map`?

Cho `parsePositiveInt: string → Option<number>`, khi gọi:

```ts
mapOption(some("18"), parsePositiveInt)
```

kết quả có kiểu gì?

**Đáp án:** `Option<Option<number>>`. Dùng `flatMapOption` cho kết quả `Option<number>` vì nó **không giữ thêm một lớp Option**.

### Bài 7. Phân tích thứ tự trong `State`

Với:

```ts
const increment: State<number, number> =
  count => [count, count + 1];
```

Dự đoán `flatMapState(increment, first => pureState<number, number>(first))(0)`.

**Đáp án:** `[0, 1]`: `increment(0)` trả giá trị `0` và trạng thái `1`, sau đó `pureState(0)` giữ nguyên trạng thái `1`. Đây là ví dụ của luật đơn vị phải.

### Bài 8. Chọn hình thức hợp thành phù hợp

Một hệ thống có hai bước:

```text
readCustomerId: Request → Result<CustomerId, Error>
loadOrders:     CustomerId → Result<Order[], Error>
```

Có thể dùng `map2` với hai kết quả độc lập không, hay cần `flatMap`?

**Đáp án:** `loadOrders` cần giá trị `CustomerId` để được gọi, nên bước sau **phụ thuộc dữ liệu** của bước trước; `flatMap`/bind hoặc điều phối tuần tự tường minh là lựa chọn tự nhiên. Không thể tạo kết quả `loadOrders(id)` trước khi có `id`.

## 19. Checklist khi áp dụng các luật Monad

Trước khi dùng luật để thiết kế hoặc refactor, hãy kiểm tra:

1. **Ngữ cảnh là gì?** `Option`, `Result<E>`, Array, Reader, State hay một kiểu khác?
2. **Đơn vị `pure` làm gì?** Nó đưa một giá trị vào ngữ cảnh mà không thêm hành vi ngoài ý nghĩa đơn vị được định nghĩa như thế nào?
3. **`flatMap` làm gì?** Khi thiếu/lỗi/không có giá trị, nó xử lý ra sao; khi có giá trị, nó có trả đúng phép tính tiếp theo không?
4. **Đơn vị trái có đúng không?** `flatMap(pure(a), f)` có tương đương `f(a)` với mọi trường hợp hợp lệ không?
5. **Đơn vị phải có đúng không?** `flatMap(m, pure)` có giữ cả giá trị và các nhánh trạng thái/lỗi không?
6. **Tính kết hợp có đúng không?** Hai cách nhóm `m`, `f`, `g` có giữ thứ tự và ngữ nghĩa không?
7. **So sánh theo nghĩa nào?** Giá trị, cấu trúc, trạng thái, thông tin lỗi, hoặc quan sát hiệu ứng?
8. **Tác dụng phụ ở đâu?** Có log, I/O, sửa biến, throw, bất đồng bộ, cache hoặc cơ chế hủy không?
9. **Kết thúc và đánh giá ra sao?** Có vòng lặp/đệ quy không kết thúc, thao tác lazy hay eager và điều kiện sử dụng kết quả không?
10. **Có đúng bài toán không?** Khi các phép tính độc lập, Applicative/Validation có thể rõ hơn; khi bước sau phụ thuộc dữ liệu trước, `flatMap` hữu ích.

**Kết luận:** Ba luật **đơn vị trái, đơn vị phải và tính kết hợp** giúp `pure` và `flatMap` trở thành công cụ hợp thành phép tính có ngữ cảnh một cách nhất quán. Chúng bảo đảm rằng **thêm đơn vị không làm đổi ý nghĩa** và **đổi cách nhóm không làm đổi luồng phụ thuộc** — trong một mô hình có quy tắc tương đương rõ ràng. Khi mang các luật sang JavaScript/TypeScript hay hệ thống có I/O, cần tiếp tục xem xét tính thuần, dữ liệu bất biến, chiến lược đánh giá và hiệu ứng để lựa chọn những phép biến đổi thực sự an toàn.
