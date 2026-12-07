# Nâng hàm nhiều tham số bằng map2 hoặc các phép tương đương

Trong lập trình hàm (*functional programming*), một hàm bình thường có thể kết hợp hai giá trị:

```ts
const add = (a: number, b: number): number => a + b;

add(10, 20); // 30
```

Nhưng điều gì xảy ra nếu hai đầu vào **đều nằm trong ngữ cảnh**? Chẳng hạn, ta có `Option<number>` cho hai giá trị có thể vắng mặt, `Result<number, Error>` cho hai phép kiểm tra có thể thất bại, hoặc hai `Promise` đại diện cho kết quả bất đồng bộ. Không thể truyền các cấu trúc ấy vào `add` như thể chúng là `number` thông thường.

**Applicative** cung cấp một cách tổng quát để **nâng (*lift*) hàm nhiều tham số** lên những đầu vào cùng loại ngữ cảnh. Các API thường gặp là **`map2`**, **`liftA2`**, **`ap`/`<*>`** và các biến thể `mapN`. Điểm then chốt: cấu trúc phép tính cho biết trước ta cần những đầu vào nào; cách kết hợp chúng được diễn đạt bằng một hàm thông thường.

Bài thuộc chương **Applicative** của module **FUNCTIONAL_PROGRAMMING**. Nó liên kết mô hình hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy và lazy evaluation với những bài toán thực tế như kiểm tra form, kết hợp dữ liệu có thể thiếu và tổng hợp tác vụ bất đồng bộ. Chúng ta cũng sẽ phân biệt Applicative với **Functor** và **Monad**, đặc biệt khi cần suy luận về tác dụng phụ, tính độc lập và thứ tự đánh giá.

## 1. Bài toán: `map` một đầu vào, `map2` hai đầu vào

Với một ngữ cảnh `F`, phép `map` kiểu Functor có hình dạng khái niệm:

\[
\operatorname{map} : (A\to B)\to F(A)\to F(B)
\]

Nó nâng hàm **một đầu vào** `A → B` để áp dụng cho giá trị `F<A>`.

```text
double:       number  ──────→ number
map(double):  F<number> ─────→ F<number>
```

Nếu hàm cần **hai** tham số, ta mong muốn:

\[
\operatorname{map2} : (A\times B\to C)\to F(A)\to F(B)\to F(C)
\]

Dấu `×` biểu thị một cặp đầu vào. Trong API TypeScript, ta thường viết:

```ts
map2(fa, fb, (a, b) => makeResult(a, b))
```

`map2` nhận:

1. Một giá trị kiểu `F<A>`.
2. Một giá trị kiểu `F<B>`.
3. Một hàm kết hợp thông thường `(a: A, b: B) => C`.

Kết quả là **`F<C>`**. Hai giá trị bên trong có thể mang **kiểu khác nhau** (`string` và `number`, chẳng hạn).

Ví dụ nghiệp vụ:

```ts
type Person = Readonly<{ name: string; age: number }>;

const createPerson = (
  name: string,
  age: number
): Person => ({ name, age });
```

`createPerson` thuần và trả dữ liệu mới. Mục tiêu là tái sử dụng chính hàm này khi `name` và `age` nằm trong `Option`, `Result` hoặc một ngữ cảnh khác, trong khi **ngữ cảnh tự quyết định cách ghép**.

| Ngữ cảnh `F` | Ý nghĩa điển hình của `map2` | Kết quả khi không đủ điều kiện |
| --- | --- | --- |
| `Option` | Chỉ ghép khi cả hai giá trị có mặt | `None` nếu có đầu vào `None` |
| `Result` kiểu dừng ở lỗi đầu | Ghép nếu cả hai bước thành công | `Err` nếu một bước thất bại, theo quy tắc ưu tiên lỗi |
| `Validation` tích lũy lỗi | Ghép khi cả hai hợp lệ | Thu thập các lỗi của cả hai phía |
| `Promise` | Ghép khi cả hai tác vụ hoàn thành thành công | Promise bị từ chối khi có thất bại |
| Danh sách với ngữ nghĩa tổ hợp | Kết hợp từng phần tử của danh sách này với từng phần tử của danh sách kia | Mảng rỗng nếu một phía rỗng |

Đây là **những cách diễn giải cụ thể**, không có nghĩa mọi `F` phải hoạt động giống `Option`.

## 2. Applicative bổ sung gì so với Functor?

Functor cho phép ánh xạ:

```text
F<A>  --map(f)--> F<B>
```

Applicative có thêm khả năng đặt **một hàm trong ngữ cảnh** rồi áp dụng nó cho **một đối số cũng ở trong ngữ cảnh**:

\[
\operatorname{ap}:F(A\to B)\to F(A)\to F(B)
\]

Và phép đưa một giá trị bình thường vào ngữ cảnh:

\[
\operatorname{pure}:A\to F(A)
\]

Trong Haskell, `pure` và phép áp dụng `<*>` là các thao tác cốt lõi của `Applicative`. Với những ngữ cảnh quen thuộc, `map2` (hay `liftA2`) có thể biểu diễn từ chúng. Điều đáng lưu ý là **`pure` phụ thuộc vào ngữ cảnh**: `Some(x)` đối với `Option`, `Ok(x)` đối với `Result`, một tác vụ đã hoàn thành đối với `Promise`, v.v.

Một cách diễn đạt trực giác:

```mermaid
flowchart LR
    A["F<A>"] --> X["map2(f)"]
    B["F<B>"] --> X
    F["f: (A, B) → C"] --> X
    X --> C["F<C>"]
```

**Applicative có ích khi các phép tính tạo đầu vào đã được chọn trước**, và việc cần làm là kết hợp những kết quả đó. Những phép tính có thể đều quan trọng, nhưng bản thân **cấu trúc** không nhất thiết phải thay đổi dựa theo một giá trị đã nhận được.

**Không đồng nghĩa với xử lý song song.** Applicative diễn tả **cấu trúc kết hợp**; việc thực thi song song, tuần tự, eager hay lazy phụ thuộc ngữ cảnh và triển khai.

## 3. Xây `map2Option` từ đầu

Ta biểu diễn `Option<T>` bằng kiểu tổng (*discriminated union*). Đây là cách diễn đạt “có giá trị” hoặc “không có giá trị” mà không cần tự ném lỗi:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const some = <T>(value: T): Option<T> => ({
  tag: "some",
  value
});

const none = <T>(): Option<T> => ({ tag: "none" });
```

Một `map2` phù hợp với ngữ nghĩa `Option`:

```ts
function map2Option<A, B, C>(
  first: Option<A>,
  second: Option<B>,
  combine: (a: A, b: B) => C
): Option<C> {
  if (first.tag === "none" || second.tag === "none") {
    return none<C>();
  }

  return some(combine(first.value, second.value));
}
```

Sử dụng với hàm nhiều tham số:

```ts
const maybeName: Option<string> = some("An");
const maybeAge: Option<number> = some(24);

const person = map2Option(
  maybeName,
  maybeAge,
  createPerson
);
// Some({ name: "An", age: 24 })

const missingAge: Option<number> = none<number>();

const unavailable = map2Option(
  maybeName,
  missingAge,
  createPerson
);
// None
```

Trong trường hợp `Some/Some`, `combine` chỉ được gọi **một lần**. Nếu có `None`, hàm kết hợp không chạy vì không đủ giá trị đầu vào.

### Lập luận qua bốn trường hợp

| Đầu vào 1 | Đầu vào 2 | `map2Option` |
| --- | --- | --- |
| `Some(a)` | `Some(b)` | `Some(combine(a,b))` |
| `Some(a)` | `None` | `None` |
| `None` | `Some(b)` | `None` |
| `None` | `None` | `None` |

Vì `Option` chỉ có hai nhánh, bốn trường hợp này mô tả đầy đủ hành vi kết hợp hai giá trị. `map2Option` **không quyết định giá trị thay thế** khi thiếu dữ liệu; chính sách mặc định cần một hàm riêng như `getOrElse`.

### Ví dụ áp dụng tính tiền

```ts
const formatPrice = (
  amount: number,
  currency: string
): string => `${amount} ${currency}`;

const price: Option<number> = some(150);
const currency: Option<string> = some("VND");

const label = map2Option(price, currency, formatPrice);
// Some("150 VND")
```

Kết quả giữ **ngữ cảnh có/không có**, đồng thời cho phép biến đổi **hai kiểu đầu vào** thành một kiểu kết quả khác. Đây là điểm mà `map2` hữu dụng hơn `map` thông thường khi cả hai tham số đều ở trong ngữ cảnh.

## 4. Từ `map` và `ap` đến `map2`: vai trò của currying

Giả sử ta có hàm hai tham số:

```ts
const multiply = (a: number, b: number): number => a * b;
```

Ta có thể **curry** thành hàm nhận tham số đầu rồi trả hàm nhận tham số thứ hai:

```ts
const multiplyCurried =
  (a: number) => (b: number): number => multiply(a, b);
```

Ở dạng kiểu:

```text
multiply:        (A, B) → C
multiplyCurried: A → (B → C)
```

Cùng `Option`, trước tiên định nghĩa `map`:

```ts
function mapOption<A, B>(
  option: Option<A>,
  transform: (value: A) => B
): Option<B> {
  return option.tag === "some"
    ? some(transform(option.value))
    : none<B>();
}
```

Rồi định nghĩa `ap`: đối số đầu chứa **một hàm**; đối số thứ hai chứa **một giá trị**.

```ts
function apOption<A, B>(
  fnOption: Option<(value: A) => B>,
  valueOption: Option<A>
): Option<B> {
  return map2Option(
    fnOption,
    valueOption,
    (fn, value) => fn(value)
  );
}
```

Khi có `mapOption` và `apOption`, ta nâng hàm hai tham số theo từng bước:

```ts
const left: Option<number> = some(3);
const right: Option<number> = some(7);

const partiallyApplied = mapOption(
  left,
  (a: number) => (b: number) => multiply(a, b)
);
// partiallyApplied: Option<(b: number) => number>

const result = apOption(partiallyApplied, right);
// result: Some(21)
```

Và có thể viết trực tiếp:

```ts
const direct = map2Option(left, right, multiply);
// Some(21)
```

Hai cách tương đương về giá trị dưới ngữ nghĩa `Option` đã định nghĩa và giả định hàm kết hợp thuần, kết thúc.

### Công thức tổng quát

Với một Applicative `F`, dạng toán học quen thuộc là:

\[
\operatorname{liftA2}(f,fa,fb)
=
\operatorname{pure}(\operatorname{curry}(f))
\mathbin{<*>} fa \mathbin{<*>} fb
\]

Một cách viết với `map`:

\[
\operatorname{map2}(fa,fb,f)
=
\operatorname{ap}(\operatorname{map}(fa,\operatorname{curry}(f)),fb)
\]

Trong TypeScript, chọn thứ tự tham số `(fa, fb, f)` hoặc `(f, fa, fb)` là quyết định API; bản chất **nâng hàm hai tham số lên hai đầu vào có ngữ cảnh** không đổi.

Ở `Option`, `pureOption` chỉ cần:

```ts
const pureOption = <T>(value: T): Option<T> => some(value);
```

Nếu viết `apOption` trực tiếp từ `map2Option` như trên, ta đang mô tả quan hệ giữa các phép, không trình bày một hệ định nghĩa độc lập tất cả thao tác. Trong thư viện thực tế có thể chọn `pure`/`ap` làm cơ sở rồi **suy ra** `map2` từ đó.

## 5. Nâng hàm ba, bốn hoặc nhiều tham số

Ý tưởng không dừng ở `map2`. Một hàm tạo bản ghi cần ba trường có thể được nâng bằng `map3`, hoặc bằng chuỗi `map` và `ap`.

Ví dụ:

```ts
type Product = Readonly<{
  name: string;
  quantity: number;
  currency: string;
}>;

const createProduct = (
  name: string,
  quantity: number,
  currency: string
): Product => ({ name, quantity, currency });
```

Có thể tự định nghĩa `map3Option` từ các phép đã học:

```ts
function map3Option<A, B, C, D>(
  first: Option<A>,
  second: Option<B>,
  third: Option<C>,
  combine: (a: A, b: B, c: C) => D
): Option<D> {
  const firstStep = mapOption(
    first,
    a => (b: B) => (c: C) => combine(a, b, c)
  );

  const secondStep = apOption(firstStep, second);

  return apOption(secondStep, third);
}
```

Sử dụng:

```ts
const product = map3Option(
  some("Bút"),
  some(2),
  some("VND"),
  createProduct
);
// Some({ name: "Bút", quantity: 2, currency: "VND" })
```

Nếu một đầu vào `None`, kết quả vẫn `None`, theo đúng ngữ nghĩa `Option`. Với số lượng trường lớn, các thư viện thường cung cấp `mapN`, `tuple`, `struct`, `sequence` hoặc `traverse` để gom nhiều phép tính có ngữ cảnh.

**Đánh đổi:** `map3`, `map4`, ... rất dễ đọc cho những trường cố định; nhiều phép `ap` lồng nhau phản ánh tính tổng quát nhưng có thể làm kiểu và cú pháp phức tạp. Nên chọn cách biểu diễn làm rõ tên trường, thứ tự và nhánh lỗi.

## 6. `map2Result`: chọn quy tắc dừng ở lỗi đầu tiên

`Option` chỉ biết có/không; `Result` còn giữ **nguyên nhân thất bại**.

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

const ok = <T, E>(value: T): Result<T, E> => ({
  ok: true,
  value
});

const err = <T, E>(error: E): Result<T, E> => ({
  ok: false,
  error
});
```

Một cách kết hợp phổ biến là **fail-fast**, ưu tiên lỗi của đầu vào thứ nhất rồi đầu vào thứ hai:

```ts
function map2Result<A, B, C, E>(
  first: Result<A, E>,
  second: Result<B, E>,
  combine: (a: A, b: B) => C
): Result<C, E> {
  if (!first.ok) {
    return err<C, E>(first.error);
  }

  if (!second.ok) {
    return err<C, E>(second.error);
  }

  return ok<C, E>(combine(first.value, second.value));
}
```

Ví dụ kết hợp kết quả phân tích dữ liệu:

```ts
type InputError = "NAME_MISSING" | "AGE_INVALID";

const validName: Result<string, InputError> =
  ok<string, InputError>("An");

const validAge: Result<number, InputError> =
  ok<number, InputError>(24);

map2Result(validName, validAge, createPerson);
// Ok({ name: "An", age: 24 })

const badName: Result<string, InputError> =
  err<string, InputError>("NAME_MISSING");

const badAge: Result<number, InputError> =
  err<number, InputError>("AGE_INVALID");

map2Result(badName, badAge, createPerson);
// Err("NAME_MISSING") theo quy tắc ưu tiên lỗi đầu.
```

**Phân biệt hai thời điểm:** `map2Result` chỉ kiểm tra hai **giá trị `Result` đã được tạo**. Nếu viết `map2Result(validateName(rawName), validateAge(rawAge), createPerson)` trong JavaScript, hai hàm xác thực **đều được gọi để tạo đối số trước khi vào `map2Result`**. Vì vậy “fail-fast” ở đây có nghĩa **chọn kết quả lỗi đầu tiên**, không mặc nhiên là “không chạy phép tính thứ hai”. Nếu các phép tính có tác dụng phụ hoặc chi phí lớn, cách tổ chức lúc gọi cần được xem xét riêng.

`Result` fail-fast phù hợp khi muốn thông báo một lỗi ưu tiên; với form cần báo **tất cả lỗi độc lập**, cần một ngữ nghĩa khác.

## 7. `map2Validation`: tích lũy lỗi từ nhiều trường độc lập

Giả sử người dùng nhập tên và tuổi, ta muốn hiển thị **cả hai lỗi cùng lúc**. Đây là ví dụ kinh điển cho Applicative bởi việc kiểm tra tên **không cần biết** kết quả kiểm tra tuổi và ngược lại.

Ta biểu diễn trạng thái thành công hoặc tập lỗi:

```ts
type ErrorList = readonly [string, ...string[]];

type Validation<T> =
  | Readonly<{ tag: "valid"; value: T }>
  | Readonly<{ tag: "invalid"; errors: ErrorList }>;

const valid = <T>(value: T): Validation<T> => ({
  tag: "valid",
  value
});

const invalid = <T>(message: string): Validation<T> => ({
  tag: "invalid",
  errors: [message]
});
```

Định nghĩa `map2Validation` xử lý đủ bốn trường hợp:

```ts
function map2Validation<A, B, C>(
  first: Validation<A>,
  second: Validation<B>,
  combine: (a: A, b: B) => C
): Validation<C> {
  if (first.tag === "invalid" && second.tag === "invalid") {
    return {
      tag: "invalid",
      errors: [
        first.errors[0],
        ...first.errors.slice(1),
        ...second.errors
      ]
    };
  }

  if (first.tag === "invalid") {
    return { tag: "invalid", errors: first.errors };
  }

  if (second.tag === "invalid") {
    return { tag: "invalid", errors: second.errors };
  }

  return valid(combine(first.value, second.value));
}
```

Các thông báo lỗi được **nối từ trái sang phải**. Thao tác nối danh sách có tính kết hợp (*associative*), nên có thể mở rộng cách tích lũy lỗi sang nhiều đầu vào mà vẫn có quy tắc nhất quán. Danh sách lỗi sử dụng tuple không rỗng để một trạng thái `invalid` thực sự chứa ít nhất một lỗi.

Ví dụ xác thực:

```ts
function validateName(raw: string): Validation<string> {
  const name = raw.trim();

  return name.length > 0
    ? valid(name)
    : invalid<string>("Tên không được để trống");
}

function validateAge(raw: string): Validation<number> {
  const age = Number(raw);

  return raw.trim() !== "" &&
    Number.isSafeInteger(age) &&
    age >= 18
      ? valid(age)
      : invalid<number>("Tuổi phải là số nguyên từ 18 trở lên");
}

const input = map2Validation(
  validateName(" "),
  validateAge("abc"),
  createPerson
);

// Invalid([
//   "Tên không được để trống",
//   "Tuổi phải là số nguyên từ 18 trở lên"
// ])
```

Điểm khác biệt với `map2Result`:

| Hai đầu vào đều lỗi | `Result` fail-fast | `Validation` tích lũy |
| --- | --- | --- |
| Kết quả | Một lỗi theo quy tắc ưu tiên | Danh sách gồm cả hai lỗi |
| Khi phù hợp | Xử lý ưu tiên một nguyên nhân, chuỗi tính toán phụ thuộc | Kiểm tra nhiều trường độc lập |
| Điều kiện để ghép thành công | Cả hai thành công | Cả hai hợp lệ |
| Thứ tự chạy các hàm xác thực | Do nơi gọi/triển khai quyết định | Do nơi gọi/triển khai quyết định |
| Luật tích lũy lỗi | Không áp dụng | Cần phép kết hợp lỗi nhất quán, thường là một *Semigroup* |

**Lưu ý quan trọng:** Validation tích lũy lỗi chỉ hợp lý khi các phép kiểm tra **độc lập**. Nếu trường B chỉ có nghĩa khi trường A đã hợp lệ (ví dụ B phải là mã đơn hàng thuộc khách hàng A vừa tìm thấy), cần một chiến lược cho phép bước B phụ thuộc kết quả A; phần về Monad sẽ giúp làm rõ.

## 8. Kết hợp hai Promise: cùng mẫu `map2`, ngữ nghĩa khác

Hai `Promise` cùng hứa hẹn giá trị trong tương lai. Ta có thể định nghĩa:

```ts
async function map2Promise<A, B, C>(
  first: Promise<A>,
  second: Promise<B>,
  combine: (a: A, b: B) => C
): Promise<C> {
  const [a, b] = await Promise.all([first, second] as const);
  return combine(a, b);
}
```

Sử dụng:

```ts
const readName = async (): Promise<string> => "An";
const readAge = async (): Promise<number> => 24;

const personPromise = map2Promise(
  readName(),
  readAge(),
  createPerson
);

// await personPromise -> { name: "An", age: 24 }
```

Ở đây `map2Promise` kết hợp **hai kết quả** khi cả hai Promise hoàn tất thành công. Nếu một Promise bị từ chối (*reject*), Promise kết quả cũng bị từ chối theo ngữ nghĩa `Promise.all`.

### Hiểu đúng thời điểm khởi động

Trong JavaScript:

- Hàm `async` thường **bắt đầu chạy khi được gọi** và thực thi tới điểm tạm dừng đầu tiên.
- Executor truyền cho `new Promise(...)` chạy ngay khi tạo Promise.
- `Promise.all` **không tự khởi động** các công việc bị trì hoãn trong một hàm chưa gọi; nó quan sát các Promise được truyền vào.
- Khi một Promise từ chối, các Promise còn lại **không tự bị hủy** bởi `Promise.all`.

```ts
const first = readName(); // Tác vụ đã được tạo/bắt đầu.
const second = readAge();

const combined = map2Promise(first, second, createPerson);
```

Cách này cho phép các tác vụ **có thể** tiến triển chồng lấn, nhưng không khẳng định chúng luôn chạy song song thực sự trên nhiều lõi CPU. Nếu các API là bất đồng bộ với thời gian chờ I/O, khả năng chồng lấn có thể giảm thời gian tổng.

Cũng cần chú ý: `Promise.all` **không tích lũy mọi rejection** thành danh sách lỗi kiểu Validation. Nếu cần báo tất cả kết quả thành công/thất bại, phải thiết kế cơ chế riêng, ví dụ tổng hợp từ `Promise.allSettled` sau khi diễn giải từng kết quả.

### Applicative và tác dụng phụ

Việc kết hợp hai Promise liên quan I/O **không có nghĩa toàn bộ chương trình thuần**. Ta chỉ tách được cấu trúc **“cần cả A lẫn B để tạo C”** ra khỏi chi tiết hoạt động bất đồng bộ.

Vì Promise thực tế có hiệu ứng và quan sát thời gian, thứ tự, trạng thái, những quy luật toán học của Applicative cần được hiểu với **ngữ nghĩa quan sát phù hợp**. Đừng suy ra hoán đổi thứ tự đối số của `map2Promise` luôn giữ nguyên mọi hành vi có thể quan sát.

## 9. Danh sách: nhiều lựa chọn ghép, không chỉ một `map2`

Với hai danh sách, “kết hợp hai giá trị” còn có thể có nhiều nghĩa.

### Tổ hợp mọi cặp (*Cartesian product*)

```ts
function map2Array<A, B, C>(
  first: readonly A[],
  second: readonly B[],
  combine: (a: A, b: B) => C
): C[] {
  return first.flatMap(a =>
    second.map(b => combine(a, b))
  );
}

map2Array(
  ["S", "M"],
  ["Đỏ", "Xanh"],
  (size, color) => `${size}-${color}`
);

// ["S-Đỏ", "S-Xanh", "M-Đỏ", "M-Xanh"]
```

Nếu danh sách thứ nhất có `m` phần tử và danh sách thứ hai có `n` phần tử, kết quả chứa **`m × n` phần tử** trong trường hợp mảng thông thường. Với hai mảng lớn, chi phí bộ nhớ và tính toán có thể tăng nhanh.

### Ghép theo vị trí (*zip*)

```ts
function zipWith<A, B, C>(
  first: readonly A[],
  second: readonly B[],
  combine: (a: A, b: B) => C
): C[] {
  const length = Math.min(first.length, second.length);
  const result: C[] = [];

  for (let i = 0; i < length; i += 1) {
    result.push(combine(first[i], second[i]));
  }

  return result;
}

zipWith(
  ["S", "M"],
  ["Đỏ", "Xanh"],
  (size, color) => `${size}-${color}`
);

// ["S-Đỏ", "M-Xanh"]
```

Cả hai cách ghép đều hợp lý cho những bài toán khác nhau, nhưng **không thể dùng thay nhau**.

Một điểm hình thức: Applicative **Cartesian** quen thuộc trên danh sách có `pure(x) = [x]`. Ngược lại, một Applicative **zip** đúng luật đồng nhất cần `pure(x)` có hành vi như **luồng lặp vô hạn giá trị `x`** (hoặc cấu trúc tương đương), thay vì mảng singleton `[x]` thông thường. Chỉ có hàm `zipWith` không đủ để kết luận đã định nghĩa được một Applicative zip hợp luật trên mảng hữu hạn với `pure(x)=[x]`.

| Cách ghép | Ví dụ đầu vào | Đầu ra | Mô hình |
| --- | --- | --- | --- |
| Cartesian | `[1, 2]`, `[10, 20]` | `[11, 21, 12, 22]` khi cộng | Mọi tổ hợp |
| Zip | `[1, 2]`, `[10, 20]` | `[11, 22]` khi cộng | Các vị trí tương ứng |

Câu hỏi “Applicative trên danh sách sẽ ghép thế nào?” chỉ trả lời được sau khi **chọn ngữ nghĩa và bộ phép toán cụ thể**.

## 10. Reader: kết hợp hai phép tính cần cùng môi trường

Applicative không nhất thiết mô tả một container vật lý. Với kiểu `Reader<Env, A>`, ngữ cảnh là **“cần môi trường `Env` mới tạo được giá trị `A`”**:

```ts
type Reader<Env, A> = (env: Env) => A;

function map2Reader<Env, A, B, C>(
  first: Reader<Env, A>,
  second: Reader<Env, B>,
  combine: (a: A, b: B) => C
): Reader<Env, C> {
  return env => combine(first(env), second(env));
}
```

Ví dụ hai cấu hình độc lập dùng cùng nguồn:

```ts
type Config = Readonly<{
  host: string;
  port: number;
}>;

const readHost: Reader<Config, string> = config => config.host;
const readPort: Reader<Config, number> = config => config.port;

const address = map2Reader(
  readHost,
  readPort,
  (host, port) => `${host}:${port}`
);

address({ host: "localhost", port: 8080 });
// "localhost:8080"
```

`map2Reader` không cần có một đối tượng “chứa sẵn” chuỗi host hay số port; nó tạo **một hàm mới**, khi nhận môi trường thì tính hai giá trị và kết hợp. Vì vậy ngữ cảnh Applicative có thể là **một tính toán phụ thuộc môi trường**, không chỉ là hộp có giá trị.

Ở ví dụ này việc tính các Reader diễn ra khi gọi `address(config)`, nên thời điểm đánh giá khác với `Array.map` eager. Nếu Reader có tác dụng phụ, thứ tự gọi `first(env)` rồi `second(env)` sẽ trở thành điều đáng quan sát; trong mô hình thuần, sự khác biệt về lịch tính ít ảnh hưởng tới giá trị kết quả.

## 11. Khi nào dùng Applicative, khi nào cần Monad?

Hãy phân biệt **hai đầu vào đã biết phải tính** với **bước tiếp theo phụ thuộc giá trị của bước trước**.

### Trường hợp Applicative: hai đầu vào độc lập

```ts
// Tên và tuổi đều phải được kiểm tra theo quy tắc riêng.
const checkedPerson = map2Validation(
  validateName("An"),
  validateAge("24"),
  createPerson
);
```

Bước kiểm tra tuổi không cần xem tên đã hợp lệ hay chưa. Ta có thể **mô tả trước** toàn bộ cấu trúc: “kiểm tra tên”, “kiểm tra tuổi”, rồi “ghép thành người dùng”. Điều này cho phép tích lũy lỗi khi ngữ cảnh hỗ trợ.

### Trường hợp Monad: phép tính tiếp theo phụ thuộc kết quả trước

Ví dụ cần tìm đơn hàng của một người sau khi đã lấy được `userId`:

```ts
type User = Readonly<{ id: string }>;
type Order = Readonly<{ ownerId: string; total: number }>;

function findUser(name: string): Option<User> {
  return name === "An" ? some({ id: "u-1" }) : none<User>();
}

function findOrder(userId: string): Option<Order> {
  return userId === "u-1"
    ? some({ ownerId: userId, total: 200 })
    : none<Order>();
}
```

Muốn lấy đơn hàng, ta **phải biết `id` từ `User` trước**. `map2Option(findUser(name), ???, ...)` chưa thể điền phép tìm đơn vì chưa có `userId`. Dùng `flatMap`:

```ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (a: A) => Option<B>
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none<B>();
}

const order = flatMapOption(
  findUser("An"),
  user => findOrder(user.id)
);
// Some({ ownerId: "u-1", total: 200 })
```

Đây là **cấu trúc phụ thuộc dữ liệu**: loại phép tính tiếp theo và tham số của nó chỉ được quyết định sau khi có kết quả trước.

| Câu hỏi | Applicative (`map2`/`ap`) | Monad (`flatMap`/`bind`) |
| --- | --- | --- |
| Có biết trước những phép tính cần kết hợp? | Thường có | Có thể không |
| Bước sau cần giá trị của bước trước để quyết định phép tính? | Không theo cấu trúc `map2` thuần túy | Có |
| Có thể kiểm tra trường độc lập và tích lũy lỗi? | Có, với Applicative Validation phù hợp | `Result`/`Option` dạng chuỗi thường dừng khi gặp lỗi |
| Có tự động chạy song song? | Không | Không |
| Điểm nhấn | Ghép **kết quả trong ngữ cảnh** theo cấu trúc cố định | Chuỗi **tính toán có ngữ cảnh** mà bước sau phụ thuộc bước trước |

Applicative không “yếu” về giá trị thực tiễn: khi các trường hợp độc lập, chính việc **không có phụ thuộc dữ liệu động** giúp ta diễn đạt khả năng gom lỗi, phân tích cấu trúc và đôi khi tổ chức thực thi đồng thời.

## 12. Luật Applicative và mối liên hệ với Functor

Một triển khai hợp lệ không chỉ có phương thức tên `ap`: các phép `pure`, `ap` phải nhất quán theo **các luật Applicative**. Dùng ký hiệu `<*>` cho `ap`:

| Luật | Phát biểu trực giác | Biểu thức chuẩn |
| --- | --- | --- |
| Identity | Áp dụng hàm đồng nhất không đổi kết quả | `pure id <*> v = v` |
| Homomorphism | Đưa hàm và giá trị thuần vào ngữ cảnh rồi áp dụng tương đương đưa kết quả đã tính vào | `pure f <*> pure x = pure (f x)` |
| Interchange | Với giá trị thuần `y`, có thể chuyển vị trí áp dụng qua một hàm trung gian tương ứng | `u <*> pure y = pure ($ y) <*> u` |
| Composition | Các hàm trong ngữ cảnh hợp thành theo cấu trúc nhất quán | `pure (.) <*> u <*> v <*> w = u <*> (v <*> w)` |

Trong đó `($ y)` là hàm nhận `f` rồi trả `f(y)`, còn `(.)` là toán tử hợp thành hàm ở dạng curried. Các công thức được hiểu với kiểu phù hợp và một khái niệm **tương đương** thích hợp; ví dụ TypeScript không yêu cầu hai đối tượng mới tạo phải có cùng tham chiếu `===`.

Applicative còn có thể suy ra phép ánh xạ Functor:

\[
\operatorname{map}(f,fa)
=
\operatorname{ap}(\operatorname{pure}(f),fa).
\]

Đây là lý do thường nói **Applicative mở rộng Functor** về mặt khả năng cấu trúc: có thể áp dụng hàm trong ngữ cảnh, không chỉ ánh xạ hàm thường lên một giá trị có ngữ cảnh.

Với nhiều đầu vào, dùng luật đồng nhất và hợp thành giúp thay đổi cách nhóm các bước mà vẫn giữ hành vi **trong mô hình phù hợp**. Nhưng nếu callback ghi log, đọc trạng thái ngoài hoặc gọi API, “tương đương” cần tính cả hiệu ứng và thứ tự quan sát; một phép viết lại đúng về số học chưa chắc đúng với toàn bộ chương trình có tác dụng phụ.

### Kiểm tra trực giác trên `Option`

Giả sử `id` là hàm đồng nhất:

```ts
const id = <T>(value: T): T => value;

const identityResult = apOption(
  pureOption(id<number>),
  some(5)
);
// Some(5)
```

Một điểm TypeScript: `id<number>` trong ví dụ trên là **biểu thức instantiation** cho generic function ở các phiên bản TypeScript hỗ trợ cú pháp này. Có thể tránh phụ thuộc cú pháp bằng cách dùng `(n: number) => n`:

```ts
const simpleIdentity = apOption(
  pureOption((n: number) => n),
  some(5)
);
// Some(5)
```

Đây mới là một kiểm tra **ví dụ cụ thể**, không phải chứng minh toàn bộ luật cho mọi kiểu và mọi ngữ cảnh. Để xác nhận một Applicative, cần xem cách định nghĩa và lập luận cho các luật.

## 13. Tác dụng phụ, tính thuần, bất biến và chiến lược đánh giá

### 13.1. `map2` không làm callback tự động thuần

```ts
let calls = 0;

const combineWithEffect = (a: number, b: number): number => {
  calls += 1;
  return a + b;
};

const value = map2Option(
  some(1),
  some(2),
  combineWithEffect
);

// value = Some(3), calls = 1
```

Kết quả `Option` có thể chính xác, nhưng chương trình cũng thay đổi `calls`. Muốn lập luận bằng các luật Applicative/Functor như những phép biến đổi thuần, hãy ưu tiên **hàm kết hợp không sửa trạng thái ngoài**.

### 13.2. Dữ liệu bất biến làm kết quả dễ suy luận

```ts
type Bounds = Readonly<{ min: number; max: number }>;

const makeBounds = (min: number, max: number): Bounds => ({
  min,
  max
});

const bounds = map2Option(
  some(10),
  some(100),
  makeBounds
);
// Some({ min: 10, max: 100 })
```

Kết hợp bằng hàm trả đối tượng mới giúp giảm phụ thuộc vào trạng thái chia sẻ. `Readonly` trong TypeScript hỗ trợ hạn chế sửa ở cấp kiểu, **không đóng băng runtime**; khi làm việc với dữ liệu đến từ nơi khác, vẫn cần biết các tham chiếu có bị thay đổi hay không.

### 13.3. Eager và lazy quyết định *khi nào* đầu vào được tính

Trong JavaScript:

```ts
function trace(label: string): Option<number> {
  console.log("Tạo:", label);
  return some(1);
}

map2Option(
  trace("A"),
  trace("B"),
  (a, b) => a + b
);

// Log "Tạo: A", rồi "Tạo: B" trước khi map2Option chạy.
```

Nếu `trace("A")` trả `None`, `trace("B")` **vẫn được gọi** vì đối số JavaScript được đánh giá sớm trước lời gọi `map2Option`. Đừng suy luận rằng `None` tự ngăn các đối số còn lại chạy.

Nếu muốn trì hoãn thật sự, API phải **nhận thunk** hoặc sử dụng một cấu trúc lazy thích hợp:

```ts
function map2OptionDeferred<A, B, C>(
  first: () => Option<A>,
  second: () => Option<B>,
  combine: (a: A, b: B) => C
): Option<C> {
  const a = first();

  if (a.tag === "none") return none<C>();

  return map2Option(a, second(), combine);
}
```

Phiên bản này **không gọi** `second()` nếu `first()` trả `None`; ngữ nghĩa thời điểm đánh giá đã thay đổi. Nó cũng không tự cho phép **tích lũy lỗi hai phía** như `Validation`. Lựa chọn lazy, eager hoặc đánh giá đồng thời phải phù hợp mục tiêu, không được suy từ riêng chữ “Applicative”.

## 14. Hiệu năng và lựa chọn thiết kế

Nâng hàm nhiều tham số đem lại một cách diễn tả **rõ những đầu vào phải kết hợp**, nhưng mỗi ngữ cảnh có chi phí riêng.

| Ngữ cảnh | Chi phí/đặc tính cần cân nhắc | Gợi ý |
| --- | --- | --- |
| `Option` | Nhánh `Some`/`None`, phân bổ các giá trị kết quả nhỏ | Thích hợp khi thiếu dữ liệu là trạng thái bình thường |
| `Result` | Chọn một lỗi; có thể mất những lỗi độc lập khác | Dùng khi quy tắc ưu tiên lỗi rõ ràng |
| `Validation` | Thu thập và cấp phát danh sách lỗi | Phù hợp form và kiểm tra độc lập, cần thứ tự lỗi ổn định |
| `Promise` | Chờ nhiều tác vụ; các tác vụ có thể có I/O, thất bại và hủy | Phân biệt bắt đầu tác vụ, chờ kết quả và xử lý rejection |
| Array Cartesian | Kích thước kết quả tăng theo tích kích thước hai đầu vào | Tránh tạo tất cả tổ hợp nếu chỉ cần một phần |
| Reader | Đọc cùng môi trường cho nhiều phép tính | Thuận tiện để tách cấu hình khỏi các hàm biến đổi |

Không nên đánh đồng Applicative với tốc độ nhanh hơn. Một pipeline có cấu trúc rõ ràng có thể giúp phân tích và tối ưu, nhưng **hiệu năng phụ thuộc triển khai**, số phần tử, cách đánh giá, lưu trung gian và tác dụng phụ.

Với nhiều trường dữ liệu cần xác thực, cách viết bằng `map2`/`mapN` thường giúp **ít nhánh điều kiện lặp lại**, dễ kiểm tra hợp đồng và giảm nguy cơ vô tình bỏ qua một kết quả lỗi. Với quy trình phụ thuộc dữ liệu, ép mọi bước vào `map2` có thể làm mã khó đọc và khó kiểm soát; `flatMap` hoặc điều phối tường minh phù hợp hơn.

## 15. Ngộ nhận thường gặp

| Nhận định | Giải thích |
| --- | --- |
| “`map2` chỉ dùng cho cộng hai số.” | Sai. Callback có thể là **bất kỳ hàm hai tham số phù hợp kiểu**: tạo record, tính nhãn, so khớp dữ liệu. |
| “Functor đã đủ để kết hợp hai đầu vào có ngữ cảnh độc lập.” | `map` một đầu vào chưa cung cấp cách kết hợp hai `F` tổng quát; Applicative bổ sung khả năng đó. |
| “`map2` luôn chạy song song.” | Không. Promise có thể cho công việc chồng lấn, `Option` và `Reader` thường đồng bộ; còn tùy API. |
| “`Result` fail-fast nghĩa là validator thứ hai không chạy.” | Không nếu nó đã được đánh giá để tạo đối số của `map2Result` trong JavaScript. |
| “Applicative luôn thu thập toàn bộ lỗi.” | Không. Tích lũy lỗi phụ thuộc **ngữ nghĩa Validation** và phép kết hợp lỗi. |
| “`map2` và `flatMap` cùng mức khả năng.” | `flatMap` có thể chọn bước sau dựa vào giá trị bước trước; `map2` mô tả kết hợp theo cấu trúc đã biết. |
| “Đầu vào là mảng thì `map2` luôn zip.” | Sai. Cartesian và zip là những lựa chọn khác nhau; cần nêu rõ luật và cấu trúc. |
| “Một ngữ cảnh có phương thức tên `ap` chắc chắn đúng Applicative.” | Sai. Phải xét `pure`, kiểu và **các luật Applicative**. |
| “Chỉ cần `readonly` là callback không thể có hiệu ứng.” | Sai. Callback vẫn có thể ghi log, gọi mạng, sửa biến ngoài. |
| “`Promise.all` sẽ hủy các tác vụ còn lại khi một Promise reject.” | Sai. `Promise.all` không tự hủy các Promise đầu vào. |

## 16. Bài tập tự kiểm tra và lời giải

### Bài 1. Xác định kiểu nâng hàm

Cho:

```ts
const makeLabel = (id: number, name: string): string =>
  `${id}: ${name}`;
```

Nếu có `Option<number>` và `Option<string>`, phép `map2Option` cho kiểu gì?

**Đáp án:** `Option<string>`. Hàm nhận `number` và `string`, trả `string`; lớp ngữ cảnh `Option` được giữ.

### Bài 2. Tính kết quả của `map2Option`

```ts
map2Option(some(3), some(4), (a, b) => a * b);
map2Option(some(3), none<number>(), (a, b) => a * b);
```

**Đáp án:** `Some(12)` và `None`. Ở trường hợp thứ hai, callback không được gọi.

### Bài 3. Viết `map2` bằng `map` và `ap`

Nếu đã có `mapOption` và `apOption`, hãy nâng `(x: number, y: number) => x - y` lên hai giá trị `Option<number>`.

**Gợi ý lời giải:**

```ts
const subtract = (x: number, y: number) => x - y;

const subtracted = apOption(
  mapOption(
    some(10),
    x => (y: number) => subtract(x, y)
  ),
  some(3)
);

// Some(7)
```

Đầu tiên biến `Some(10)` thành một Option chứa **hàm nhận tham số còn lại**; sau đó dùng `ap` đưa `Some(3)` vào hàm ấy.

### Bài 4. So sánh hai kiểu báo lỗi

Nếu `validateName(" ")` và `validateAge("abc")` đều thất bại, hãy so sánh `map2Result` fail-fast với `map2Validation`.

**Đáp án:** `map2Result` trả một `Err` theo ưu tiên lỗi (ví dụ `"NAME_MISSING"` nếu kết quả tương ứng được truyền ở vị trí đầu). `map2Validation` trả `Invalid` với hai thông báo lỗi. Cả hai hàm xác thực có thể đã chạy trước khi thực hiện phép ghép; việc trả một lỗi không tự đồng nghĩa bỏ qua tính toán đầu vào còn lại.

### Bài 5. Phân biệt Cartesian và zip

```text
A = [1, 2]
B = [10, 20, 30]
combine(a, b) = a + b
```

Dự đoán kết quả của `map2Array(A, B, combine)` và `zipWith(A, B, combine)`.

**Đáp án:**

```text
Cartesian: [11, 21, 31, 12, 22, 32]
Zip:       [11, 22]
```

Cartesian tạo mọi tổ hợp; zip chỉ ghép hai vị trí cùng chỉ số tới độ dài nhỏ hơn.

### Bài 6. Xác định khi cần `flatMap`

Quy trình: nhận mã vùng `regionId`; từ mã vùng, lấy danh sách kho hàng. Có thể gọi `getWarehouses(regionId)` trước khi có `regionId` không?

**Đáp án:** Không, nếu phép tìm kho cần `regionId` là đầu vào. Phép tính thứ hai **phụ thuộc giá trị** của phép tính thứ nhất; nên dùng `flatMap`/`bind` hoặc điều phối tuần tự tường minh.

### Bài 7. Thời điểm đánh giá trong JavaScript

```ts
const a = trace("A");
const b = trace("B");

map2Option(a, b, (x, y) => x + y);
```

So sánh với:

```ts
map2OptionDeferred(
  () => none<number>(),
  () => trace("B"),
  (x, y) => x + y
);
```

**Đáp án:** Ở đoạn thứ nhất, `trace("A")` và `trace("B")` đều chạy khi gán `a` và `b`. Ở đoạn thứ hai, `first()` trả `None` nên `second()` không chạy; vì thế không có log `"B"` từ callback thứ hai.

## 17. Checklist dùng `map2` trong chương trình

Trước khi nâng một hàm nhiều tham số, hãy xác định:

1. **Hàm gốc có kiểu gì?** `(A, B) → C` hay cần ba/nhiều tham số?
2. **Ngữ cảnh là gì?** `Option`, `Result`, `Validation`, `Promise`, danh sách hay Reader?
3. **Quy tắc kết hợp cụ thể là gì?** Thiếu dữ liệu trả `None`, lỗi dừng sớm, gom lỗi, mọi tổ hợp hay ghép theo vị trí?
4. **Các đầu vào có độc lập không?** Nếu cần kết quả trước để chọn phép tính sau, xem xét `flatMap`.
5. **Khi nào các phép tính chạy?** Đối số có được đánh giá sớm không; Promise đã được khởi động chưa; có thunk hoặc iterator lười không?
6. **Tác dụng phụ nằm ở đâu?** Callback có thể sửa dữ liệu, ghi log hoặc gọi dịch vụ không? Thay đổi cách nhóm có ảnh hưởng thứ tự quan sát không?
7. **Các luật có được thỏa không?** `pure`/`ap` có nhất quán theo các luật Applicative, với kiểu và tương đương đã chọn không?
8. **Chi phí thực tế thế nào?** Có tạo mảng tích Cartesian quá lớn, giữ nhiều tác vụ chờ, hoặc thu thập quá nhiều lỗi không?

**Điều cần ghi nhớ:** `map2` nâng một hàm `(A, B) → C` lên cấu trúc kết hợp `F<A>` và `F<B>` để trả `F<C>`. `ap`, `pure`, currying, `liftA2` và `mapN` là những cách diễn đạt cùng ý tưởng Applicative ở các mức tổng quát khác nhau. Giá trị thực tiễn nằm ở khả năng **tái sử dụng hàm thuần để ghép những kết quả có ngữ cảnh**, đồng thời buộc ta làm rõ **ngữ nghĩa khi thiếu dữ liệu, khi có lỗi và khi có tác dụng phụ**.
