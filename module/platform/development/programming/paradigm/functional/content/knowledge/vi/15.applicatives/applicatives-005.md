# Nhận diện các quy luật của Applicative

## Mục tiêu học tập

**Applicative** là một cấu trúc trong lập trình hàm cho phép **áp dụng một hàm nằm trong ngữ cảnh** lên **một giá trị cũng nằm trong ngữ cảnh**. Nếu Functor cho phép biến đổi bằng hàm thông thường `A → B` thông qua `map`, Applicative cung cấp thêm `pure` và phép áp dụng `<*>` (thường gọi là `ap`) để kết hợp nhiều giá trị có ngữ cảnh.

Điểm cốt lõi của bài học là **nhận diện và kiểm tra bốn quy luật Applicative**. Các quy luật không phải khẩu hiệu về phong cách viết mã; chúng là hợp đồng ngữ nghĩa giúp các phép biến đổi tổng quát có thể được hợp thành và tái cấu trúc một cách đáng tin cậy.

Sau bài này, người học có thể:

- Đọc chữ ký và giải thích ý nghĩa của `pure`, `ap`/`<*>`, `map` và `liftA2`.
- Phát biểu chính xác bốn luật Applicative: **identity, homomorphism, interchange và composition**.
- Kiểm tra từng luật trên `Option`, xác định các biến trong phương trình có kiểu gì và vì sao hai vế phải tương đương.
- Nhận ra một hiện thực `ap` vi phạm luật, kể cả khi chữ ký kiểu của nó trông hợp lệ.
- Giải thích cách Applicative hỗ trợ kiểm tra dữ liệu độc lập, kết hợp lỗi và tái cấu trúc phép tính.
- Phân biệt **quy luật đại số**, **thứ tự tác dụng phụ**, **chiến lược đánh giá** và **khả năng chạy song song**.

## 1. Từ Functor đến Applicative: khi cả hàm lẫn đối số có ngữ cảnh

Giả sử một phép chuẩn hóa tên là hàm thuần:

```ts
const normalizeName = (name: string): string =>
  name.trim().replace(/\s+/g, " ");
```

Với Functor `Option`, ta có thể dùng `map` để áp dụng hàm thông thường lên một tên có thể vắng mặt:

```text
normalizeName : String → String

map(normalizeName) : Option<String> → Option<String>
```

Nhưng nếu bản thân **hàm** cũng ở trong ngữ cảnh thì sao?

```text
maybeFormatter : Option<(String → String)>
maybeName      : Option<String>
```

Ta cần một phép áp dụng giữ quy tắc của `Option`: chỉ tính khi có cả hàm và giá trị; nếu thiếu một trong hai, kết quả là `none`.

Applicative tổng quát hóa thao tác này:

```text
pure : A → F<A>

(<*>) : F<(A → B)> → F<A> → F<B>
```

Trong đó:

- `F` là cấu trúc/ngữ cảnh, ví dụ `Option`, danh sách, `Result` hoặc một kiểu tính toán.
- `pure` đặt một giá trị thông thường vào ngữ cảnh mà không thêm hiệu ứng mang ý nghĩa ngoài việc bọc giá trị, theo các quy luật.
- `<*>` hoặc `ap` lấy một **hàm trong ngữ cảnh** và một **đối số trong ngữ cảnh**, trả lại **kết quả trong ngữ cảnh**.

Có thể nhìn thành sơ đồ:

```mermaid
flowchart LR
    F["F&lt;(A → B)&gt;"] --> AP["ap / &lt;*&gt;"]
    X["F&lt;A&gt;"] --> AP
    AP --> Y["F&lt;B&gt;"]
    A["A"] --> P["pure"] --> FA["F&lt;A&gt;"]
```

Đặt `fmap = map`, ta có đẳng thức quan trọng:

```text
map f x = pure f <*> x
```

Nghĩa là Applicative có thể tái tạo phép biến đổi Functor. Trong cách định nghĩa truyền thống, một Applicative hợp luật **cũng là một Functor** và hai thao tác này phải nhất quán.

### 1.1. Cách đọc ký pháp trong Haskell

Trong Haskell, `<*>` là toán tử áp dụng; ở các thư viện TypeScript, ta thường dùng tên `ap`. Toán tử `<*>` được dùng theo dạng:

```haskell
pure (+) <*> Just 2 <*> Just 3
-- Just 5
```

Vì hàm nhiều đối số trong ngữ cảnh này được **curry**, biểu thức trên tương đương:

```text
(pure (+) <*> Just 2) <*> Just 3
```

Sau bước thứ nhất, ta nhận một hàm một đối số còn lại trong `Maybe`; bước thứ hai mới cho giá trị kết quả.

**Lưu ý:** `<*>` trong Haskell có thứ tự kết hợp trái; ký pháp `pure f <*> x <*> y` phải được đọc `(pure f <*> x) <*> y`. Ở TypeScript, không có toán tử `<*>`, vì vậy bài này dùng `apOption` hoặc `apValidation` để biểu diễn đúng ý tưởng.

## 2. Bốn quy luật Applicative: bảng ghi nhớ

Giả sử `v : F<A>`, `u : F<(A → B)>`; trong luật composition, chọn các kiểu thích hợp để `u : F<(B → C)>`, `v : F<(A → B)>`, `w : F<A>`. Bốn phương trình tiêu chuẩn:

| Tên luật | Phương trình | Câu hỏi để ghi nhớ |
| --- | --- | --- |
| **Identity** | `pure id <*> v ≈ v` | Hàm đồng nhất trong ngữ cảnh có giữ nguyên giá trị trong ngữ cảnh không? |
| **Homomorphism** | `pure f <*> pure x ≈ pure (f x)` | Bọc các giá trị thuần rồi áp dụng có như tính trước rồi bọc không? |
| **Interchange** | `u <*> pure y ≈ pure (\f -> f y) <*> u` | Có thể đưa giá trị thuần `y` sang phía hàm mà không đổi nghĩa không? |
| **Composition** | `pure (.) <*> u <*> v <*> w ≈ u <*> (v <*> w)` | Đổi cách ghép hai hàm trong ngữ cảnh có giữ kết quả không? |

Trong đó:

```text
id x = x

(\f -> f y)   là hàm nhận f rồi gọi f y.

(.) f g x = f (g x)
```

Ký hiệu `≈` có nghĩa là **tương đương theo ngữ nghĩa quan sát được** của Applicative đang xét. Nó không nhất thiết là bằng nhau theo **tham chiếu object** hoặc có cùng đường thực thi bên trong.

**Điều kiện khi suy luận:** các phương trình được hiểu trong ngữ nghĩa phù hợp với kiểu và hiệu ứng của instance Applicative. Khi chuyển sang JavaScript/TypeScript với callback có tác dụng phụ tùy ý, thời điểm ném ngoại lệ, cách đánh giá đối số hoặc so sánh tham chiếu, không được tự động dùng `===` để kết luận hai vế có cùng hành vi.

## 3. Chuẩn bị một Applicative cụ thể: `Option`

Ta sẽ dùng `Option<A>` để kiểm tra lần lượt từng luật. `Option` biểu diễn **có giá trị** hoặc **không có giá trị**:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> => ({
  tag: "some",
  value,
});

const none: Option<never> = { tag: "none" };

const pureOption = <A>(value: A): Option<A> =>
  some(value);

function apOption<A, B>(
  wrappedFunction: Option<(value: A) => B>,
  wrappedValue: Option<A>,
): Option<B> {
  if (wrappedFunction.tag === "none") return none;
  if (wrappedValue.tag === "none") return none;

  return some(wrappedFunction.value(wrappedValue.value));
}

function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return apOption(pureOption(f), input);
}
```

Hãy đọc hiện thực này như sau:

- `pureOption(x)` tạo `some(x)`: đặt một giá trị vào ngữ cảnh `Option`.
- `apOption(some(f), some(x))` trả `some(f(x))`.
- `apOption(none, some(x))`, `apOption(some(f), none)` và `apOption(none, none)` đều trả `none`.
- `mapOption(input, f)` chính là phép `pure f <*> input`.

Hai nhánh `none` không bị “sửa chữa” hay thay bằng mặc định bất ngờ. Đây là cách instance giữ ý nghĩa ngữ cảnh.

### 3.1. Một phép áp dụng có nhiều đối số

```ts
const add = (x: number) =>
  (y: number): number => x + y;

const withFirst = apOption(
  pureOption(add),
  some(20),
);
// Option<(y: number) => number>

const result = apOption(withFirst, some(22));
// { tag: "some", value: 42 }

const missing = apOption(withFirst, none);
// { tag: "none" }
```

Trong phép biến đổi này, `add` là hàm thuần có curry, `Option` quyết định liệu có đủ dữ liệu để áp dụng hay không. Các quy luật ở phần sau bảo đảm thao tác ghép này có hành vi nhất quán ở mọi tình huống.

## 4. Luật Identity: áp dụng hàm đồng nhất không thay đổi ngữ cảnh

Công thức:

```text
pure id <*> v ≈ v
```

Với `id(x) = x`, thao tác `pure id` đưa hàm đồng nhất vào ngữ cảnh. Áp dụng nó lên `v` không được làm mất giá trị, tạo lỗi hoặc biến đổi cấu trúc.

### 4.1. Kiểm tra bằng `Option`

```ts
const id = <A>(value: A): A => value;

const a: Option<number> = some(7);
const b: Option<number> = none;

apOption(pureOption(id<number>), a);
// { tag: "some", value: 7 }

apOption(pureOption(id<number>), b);
// { tag: "none" }
```

Ở đây `id<number>` là một chuyên biệt hóa của hàm generic `id` để phù hợp kiểu của `Option<number>`.

Ta có thể chứng minh bằng hai trường hợp:

1. Nếu `v = some(x)` thì `pure id <*> some(x) = some(id(x)) = some(x)`.
2. Nếu `v = none` thì kết quả của `apOption` là `none`.

Vậy cả hai dạng `Option` đều giữ nguyên ý nghĩa.

### 4.2. Tại sao luật này cần thiết?

Một API có thể mang chữ ký `F<(A → B)> → F<A> → F<B>` nhưng vẫn tự ý bỏ giá trị hoặc thay trạng thái trong lúc áp dụng. Nếu ngay cả `pure id <*> v` cũng không còn tương đương `v`, người dùng không thể tin rằng bước biến đổi trung tính là an toàn.

**Cách nhận diện:** khi nhìn vào một hiện thực `ap`, hãy thay hàm bên trong bằng `id` và kiểm tra xem tất cả dạng giá trị trong ngữ cảnh có còn nguyên ý nghĩa hay không, kể cả nhánh rỗng/lỗi.

## 5. Luật Homomorphism: giá trị thuần bọc trước hay sau đều như nhau

Công thức:

```text
pure f <*> pure x ≈ pure (f x)
```

Cả hàm `f` lẫn giá trị `x` đều **thuần và ở ngoài ngữ cảnh**. Việc đưa cả hai vào ngữ cảnh rồi áp dụng phải giống với việc tính `f(x)` trước và chỉ bọc kết quả một lần.

### 5.1. Ví dụ

```ts
const triple = (n: number): number => n * 3;

const left = apOption(
  pureOption(triple),
  pureOption(7),
);

const right = pureOption(triple(7));

// left  = { tag: "some", value: 21 }
// right = { tag: "some", value: 21 }
```

Không có dữ liệu thiếu hoặc lỗi từ hai thao tác `pureOption`, vì vậy việc đóng gói trước không được làm thay đổi kết quả.

### 5.2. Ý nghĩa trong thiết kế

Homomorphism giới hạn hành vi của `pure` và `ap` trên những phép tính chưa có hiệu ứng/ngữ cảnh đặc biệt. Nếu một `ap` cố thêm tiền tố vào chuỗi, tăng bộ đếm, đổi thứ tự dữ liệu hoặc “nuốt” giá trị ngay cả khi cả hai đầu vào được tạo bằng `pure`, luật này có thể bị vi phạm.

**Cách nhận diện:** chọn một hàm thuần `f` và giá trị thuần `x`, so sánh `ap(pure(f), pure(x))` với `pure(f(x))`.

## 6. Luật Interchange: chuyển một đối số thuần sang phía hàm

Công thức:

```text
u <*> pure y ≈ pure (\f -> f y) <*> u
```

Ở đây, `u : F<(A → B)>` là **một hàm nằm trong ngữ cảnh**, còn `y : A` là **giá trị thông thường**.

Vế trái: lấy hàm từ `u` rồi áp dụng cho `y` đã được bọc.

Vế phải: đặt **hàm “nhận một hàm rồi áp dụng nó lên y”** vào ngữ cảnh, sau đó áp dụng cho giá trị hàm trong `u`.

### 6.1. Ví dụ với hàm nằm trong `Option`

```ts
const plusFive = (n: number): number => n + 5;
const functions: Option<(n: number) => number> =
  some(plusFive);

const y = 10;

const leftInterchange = apOption(
  functions,
  pureOption(y),
);

const applyToY = (f: (n: number) => number): number =>
  f(y);

const rightInterchange = apOption(
  pureOption(applyToY),
  functions,
);

// Cả hai là some(15).
```

Nếu `functions = none`, cả hai vế đều trả `none`. Nếu `functions = some(f)`, cả hai đều trả `some(f(y))`. Hai trường hợp bao trùm mọi giá trị `Option` cho kiểu đang xét.

### 6.2. Vì sao Interchange không nói “đảo thứ tự mọi hiệu ứng”?

Luật interchange áp dụng khi **đối số ở phía phải được tạo bằng `pure y`**. Nó không cho phép đổi chỗ tùy tiện hai phép tính có hiệu ứng, chẳng hạn hai lời gọi mạng hoặc hai thao tác ghi tệp.

Trong một Applicative mà việc thực thi hiệu ứng có thứ tự, có thể tồn tại:

```text
liftA2 (,) actionA actionB
```

và

```text
liftA2 (flip (,)) actionB actionA
```

Hai biểu thức có thể mang cùng cặp giá trị cuối cùng nhưng thực hiện hiệu ứng theo thứ tự khác nhau. **Tính giao hoán của hiệu ứng không phải một trong bốn luật Applicative cơ bản.**

**Cách nhận diện:** trong phương trình interchange, kiểm tra thật kỹ yếu tố nào là `pure` và yếu tố nào mang ngữ cảnh. Nếu cả hai đầu vào đều có hiệu ứng, không được viện dẫn luật này để hoán đổi chúng.

## 7. Luật Composition: ghép hàm và ghép phép áp dụng phải nhất quán

Công thức:

```text
pure (.) <*> u <*> v <*> w ≈ u <*> (v <*> w)
```

Trong đó:

```text
u : F<(B → C)>
v : F<(A → B)>
w : F<A>

(.) f g x = f (g x)
```

Vế phải tính `v <*> w` để đưa `w` qua hàm ở `v`, sau đó áp dụng hàm ở `u` lên kết quả. Vế trái trước tiên **hợp thành hai hàm trong ngữ cảnh** bằng `(.)` rồi áp dụng hàm hợp thành ấy lên `w`.

### 7.1. Diễn giải bằng giá trị cụ thể

```text
u = some(double)       -- double : Number → Number
v = some(plusOne)      -- plusOne : Number → Number
w = some(10)

Vế phải:
u <*> (v <*> w)
= some(double) <*> some(11)
= some(22)

Vế trái:
pure (.) <*> u <*> v <*> w
= some(double ∘ plusOne) <*> some(10)
= some(22)
```

Nếu một trong `u`, `v` hoặc `w` là `none` thì cả hai vế cùng trả `none`. Cách nhóm các phép áp dụng không được làm thay đổi ý nghĩa của `Option`.

### 7.2. Ví dụ TypeScript

```ts
const composeNumber = (
  outer: (n: number) => number,
) => (
  inner: (n: number) => number,
) => (value: number): number =>
  outer(inner(value));

const double = (n: number): number => n * 2;
const plusOne = (n: number): number => n + 1;

const u: Option<(n: number) => number> = some(double);
const v: Option<(n: number) => number> = some(plusOne);
const w: Option<number> = some(10);

const leftComposition = apOption(
  apOption(
    apOption(pureOption(composeNumber), u),
    v,
  ),
  w,
);

const rightComposition = apOption(
  u,
  apOption(v, w),
);

// Cả hai là some(22).
```

### 7.3. Luật này cho phép và không cho phép điều gì?

- Cho phép **đổi cách nhóm các phép áp dụng** qua các bước hợp thành đúng kiểu.
- Cho phép suy luận về một pipeline được tạo bằng những hàm thuần đã được đưa vào ngữ cảnh.
- Không cho phép hoán vị `u`, `v` và `w` theo thứ tự tùy ý.
- Không chứng minh callback có thể thực thi song song hoặc ngay lập tức; đó là quyết định của mô hình hiệu ứng và runtime.

**Cách nhận diện:** viết rõ kiểu của `u`, `v`, `w`; nếu không thể điền các kiểu đó hoặc đổi thứ tự hai hàm, có thể bạn đã viết sai phương trình composition.

## 8. Liên hệ với Functor và `liftA2`

Functor có hai luật:

```text
map id fa ≈ fa

map (g ∘ f) fa ≈ map g (map f fa)
```

Applicative cung cấp phép `map` qua `pure` và `ap`:

```text
map f fa = pure f <*> fa
```

Bốn luật Applicative, cùng yêu cầu tương thích này, bảo đảm phép `map` được suy ra hành xử đúng theo các luật Functor.

Một helper thường gặp là `liftA2`: nâng hàm có hai đối số vào hai giá trị có ngữ cảnh:

```text
liftA2 : (A → B → C) → F<A> → F<B> → F<C>

liftA2 f x y = pure f <*> x <*> y
```

Ở TypeScript với `Option`:

```ts
function liftA2Option<A, B, C>(
  f: (a: A) => (b: B) => C,
  first: Option<A>,
  second: Option<B>,
): Option<C> {
  return apOption(
    apOption(pureOption(f), first),
    second,
  );
}

const fullName = (first: string) =>
  (last: string): string => first + " " + last;

liftA2Option(
  fullName,
  some("Nguyễn"),
  some("An"),
);
// some("Nguyễn An")

liftA2Option(
  fullName,
  some("Nguyễn"),
  none,
);
// none
```

Các quy luật giúp việc **đóng gói một hàm thuần**, **tách một phép tính thành các bước**, và **hợp thành các bước ấy** có cơ sở về ngữ nghĩa. Chúng không cần biết trước kiểu dữ liệu bên trong là chuỗi, số hay object.

### 8.1. Applicative khác Monad ở khả năng phụ thuộc dữ liệu

Với Applicative, cấu trúc kết hợp đã được chọn từ trước: có `F<A>` và `F<B>` rồi kết hợp bằng hàm thuần. Các phép kiểm tra có thể **độc lập** vì việc quyết định phép kiểm tra thứ hai không cần giá trị tạo ra bởi phép kiểm tra thứ nhất.

Với Monad, `flatMap` có dạng ý tưởng:

```text
flatMap : F<A> → (A → F<B>) → F<B>
```

Phép tính ở bước tiếp theo có thể **được lựa chọn dựa vào kết quả A** của bước trước. Applicative đặc biệt rõ nghĩa khi thiết kế các phép biến đổi độc lập, còn `flatMap` cần thiết khi tác vụ sau phụ thuộc dữ liệu của tác vụ trước.

Khả năng mô tả các bước độc lập không có nghĩa mọi Applicative đều mặc định chạy song song. Nhiều instance thực thi tuần tự; muốn song song phải xem ngữ nghĩa hoặc API cụ thể.

## 9. Applicative cho Validation: gộp kết quả kiểm tra độc lập

Một ứng dụng thường cần xác thực **email** và **tuổi** của cùng bản đăng ký. Hai kiểm tra không phụ thuộc kết quả của nhau: nếu email sai, người dùng vẫn muốn biết tuổi cũng sai.

Ta có thể tạo một Applicative mang ngữ cảnh `Validation`:

```ts
type Validation<A> =
  | Readonly<{ tag: "valid"; value: A }>
  | Readonly<{ tag: "invalid"; errors: readonly string[] }>;

const valid = <A>(value: A): Validation<A> => ({
  tag: "valid",
  value,
});

const invalid = (...errors: string[]): Validation<never> => ({
  tag: "invalid",
  errors,
});

function apValidation<A, B>(
  wrappedFunction: Validation<(value: A) => B>,
  wrappedValue: Validation<A>,
): Validation<B> {
  if (
    wrappedFunction.tag === "invalid" &&
    wrappedValue.tag === "invalid"
  ) {
    return {
      tag: "invalid",
      errors: [
        ...wrappedFunction.errors,
        ...wrappedValue.errors,
      ],
    };
  }

  if (wrappedFunction.tag === "invalid") return wrappedFunction;
  if (wrappedValue.tag === "invalid") return wrappedValue;

  return valid(wrappedFunction.value(wrappedValue.value));
}
```

Ngữ cảnh `invalid` giữ danh sách lỗi. Khi hai phía đều thất bại, `apValidation` **nối lỗi** từ phía hàm trước, phía đối số sau; khi hai phía hợp lệ, ta áp dụng hàm rồi trả `valid(result)`.

```ts
const validateEmail = (email: string): Validation<string> =>
  email.includes("@")
    ? valid(email)
    : invalid("Email thiếu ký tự @");

const validateAge = (age: number): Validation<number> =>
  Number.isInteger(age) && age >= 18
    ? valid(age)
    : invalid("Tuổi phải là số nguyên từ 18 trở lên");

type Registration = Readonly<{
  email: string;
  age: number;
}>;

const buildRegistration = (email: string) =>
  (age: number): Registration => ({ email, age });

const rejected = apValidation(
  apValidation(
    valid(buildRegistration),
    validateEmail("invalid-email"),
  ),
  validateAge(15),
);

// {
//   tag: "invalid",
//   errors: [
//     "Email thiếu ký tự @",
//     "Tuổi phải là số nguyên từ 18 trở lên"
//   ]
// }

const accepted = apValidation(
  apValidation(
    valid(buildRegistration),
    validateEmail("an@example.com"),
  ),
  validateAge(22),
);
// { tag: "valid", value: { email: "an@example.com", age: 22 } }
```

Khi đã có nhiều kết quả kiểm tra độc lập, Applicative có thể **tích lũy lỗi** thay vì chỉ trả lỗi đầu tiên. Việc nối danh sách lỗi có tính kết hợp và danh sách rỗng là phần tử đơn vị theo ý nghĩa danh sách, tạo cơ sở cho các luật kết hợp của mô hình Validation.

### 9.1. Một sự phân biệt quan trọng: tích lũy lỗi không phải điều kiện bắt buộc của Applicative

Một kiểu `Result/Either` chỉ trả **lỗi đầu tiên** cũng có thể là Applicative hợp luật. Mặt khác, `Validation` thường thiết kế `ap` để tích lũy lỗi theo cách vừa minh họa.

Điều kiện cần là **instance cụ thể tuân thủ các luật mà nó cam kết**. Không có luật Applicative nào tự động đòi mọi kiểu thất bại phải gộp tất cả lỗi.

Với ví dụ `Validation` này, ta giả định việc kết hợp danh sách lỗi giữ thứ tự và tuân theo tính kết hợp của phép nối. Nếu chọn một phép gộp lỗi không kết hợp hoặc có hiệu ứng phụ, lập luận về luật cần được xem xét lại.

### 9.2. Không nhầm độc lập với đánh giá song song

Hai lời gọi `validateEmail(...)` và `validateAge(...)` trong ví dụ TypeScript đã được **đánh giá khi truyền đối số** cho lời gọi `apValidation`. Dù mô hình biểu diễn phép kiểm tra độc lập, mã không tự tạo luồng song song và cũng không nhất thiết lazy.

Khi kết hợp các lời gọi API thực, phải chọn rõ chiến lược tuần tự/song song, retry, hủy tác vụ, xử lý ngoại lệ và thứ tự hiệu ứng. Các luật Applicative không thay cho thiết kế vận hành.

## 10. Nhận diện một `ap` sai luật

Một hàm có đúng **chữ ký kiểu** vẫn có thể sai về **ngữ nghĩa**.

### 10.1. Phản ví dụ cố tình phá luật Identity

Giả sử có người triển khai `ap` cho `Option` như sau:

```ts
function brokenAp<A, B>(
  _wrappedFunction: Option<(value: A) => B>,
  _wrappedValue: Option<A>,
): Option<B> {
  return none;
}

brokenAp(pureOption(id<number>), some(5));
// none
```

Nhưng luật identity đòi:

```text
pure id <*> some(5) ≈ some(5)
```

Đã có một phản ví dụ: `none` và `some(5)` không tương đương. Chỉ một phản ví dụ hợp lệ là đủ để kết luận instance không thỏa toàn bộ bộ luật.

### 10.2. Không phải mọi kết quả trông “lạ” đều là vi phạm

`Option` dừng khi thiếu giá trị, còn `Validation` gộp nhiều lỗi. Điều đó **không có nghĩa một trong hai sai luật**: chúng có hợp đồng ngữ cảnh khác nhau.

Tương tự, phép `ap` trên danh sách có thể được thiết kế theo nhiều cách, chẳng hạn áp dụng **mọi hàm cho mọi phần tử** (tích Descartes), hoặc ghép các vị trí tương ứng theo `ZipList`. Những ngữ nghĩa này cần một `pure` phù hợp và phải thỏa luật tương ứng. Đừng suy ra cách `ap` của một cấu trúc chỉ từ tên kiểu hoặc một ví dụ đơn lẻ.

### 10.3. Tính thuần và những ranh giới của phương trình

Ở mức hình thức, luật nói về **tương đương ngữ nghĩa**. Trong mã JavaScript có hiệu ứng ngoài, cần xét thêm:

- Callback có sửa biến ngoài, ghi log hay gọi mạng không?
- Việc chuyển biểu thức từ vế này sang vế kia có làm khác thời điểm hoặc số lần gọi callback không?
- Giá trị là object có thể sửa đổi hay chỉ đọc?
- Việc so sánh dựa trên nội dung, danh tính object, lỗi, thứ tự hiệu ứng hay thời điểm hoàn tất?

Với các hàm thuần và dữ liệu bất biến, lập luận thường đơn giản hơn. Nếu cần biểu diễn hiệu ứng như dữ liệu, phải xác định chính xác hợp đồng hiệu ứng của instance Applicative thay vì chỉ so sánh kết quả cuối.

## 11. Cách kiểm tra bốn luật trong thực hành

Trước khi tuyên bố một API là Applicative hợp luật, nên đi theo các bước:

1. **Xác định `F` và ý nghĩa ngữ cảnh.** `none`, `invalid` hoặc các trạng thái khác phải được định nghĩa rõ.
2. **Xác định `pure` và `ap`.** Chúng có đúng chữ ký kiểu không, và có xử lý mọi nhánh của `F` không?
3. **Định nghĩa phép so sánh hợp lý.** So sánh theo nội dung/nhánh/lỗi và thứ tự nếu đó là một phần ngữ nghĩa.
4. **Kiểm tra bốn luật.** Thử trường hợp đơn giản, trường hợp rỗng, trường hợp thất bại và nhiều hàm lồng nhau.
5. **Kiểm tra các giả định.** Hàm được truyền có thuần không? Dữ liệu có tính bất biến đủ để áp dụng các phép thay thế không?
6. **Dùng property-based testing khi phù hợp.** Kiểm tra trên nhiều giá trị và hàm đại diện; bổ sung suy luận hình thức khi cần chứng minh luật tổng quát.

### 11.1. Bộ kiểm tra nhỏ cho `Option`

Đoạn mã sau sử dụng các định nghĩa `Option`, `pureOption`, `apOption`, `id` và `composeNumber` đã xuất hiện ở trên. Hàm `equalOption` so sánh nhánh và giá trị số, không so tham chiếu object:

```ts
function equalOption(
  a: Option<number>,
  b: Option<number>,
): boolean {
  if (a.tag !== b.tag) return false;
  if (a.tag === "none") return true;
  return b.tag === "some" && Object.is(a.value, b.value);
}

const samples: Option<number>[] = [
  none,
  some(-2),
  some(0),
  some(5),
];

const funcs: Option<(n: number) => number>[] = [
  none,
  some((n) => n + 1),
  some((n) => n * 3),
];

const assertLaw = (ok: boolean, label: string): void => {
  if (!ok) throw new Error("Sai luật: " + label);
};

// 1. Identity
for (const value of samples) {
  assertLaw(
    equalOption(apOption(pureOption(id<number>), value), value),
    "identity",
  );
}

// 2. Homomorphism
const increment = (n: number): number => n + 1;
assertLaw(
  equalOption(
    apOption(pureOption(increment), pureOption(4)),
    pureOption(increment(4)),
  ),
  "homomorphism",
);

// 3. Interchange
for (const wrappedFn of funcs) {
  const y = 4;
  assertLaw(
    equalOption(
      apOption(wrappedFn, pureOption(y)),
      apOption(
        pureOption((f: (n: number) => number) => f(y)),
        wrappedFn,
      ),
    ),
    "interchange",
  );
}

// 4. Composition
for (const outer of funcs) {
  for (const inner of funcs) {
    for (const value of samples) {
      const leftSide = apOption(
        apOption(
          apOption(pureOption(composeNumber), outer),
          inner,
        ),
        value,
      );
      const rightSide = apOption(
        outer,
        apOption(inner, value),
      );

      assertLaw(
        equalOption(leftSide, rightSide),
        "composition",
      );
    }
  }
}
```

Các trường hợp trên kiểm tra cả `some` và `none`, cùng một số hàm thuần điển hình. **Kiểm thử hữu hạn không phải chứng minh tất cả giá trị và hàm**. Với `Option`, một phép chứng minh đầy đủ thường xét từng biến thể `none`/`some` theo định nghĩa `apOption` rồi đối chiếu các phương trình.

### 11.2. Đọc luật từ cách hiện thực

Khi được yêu cầu đánh giá một `ap` mới, có thể hỏi:

| Luật | Kiểm tra nhanh | Dấu hiệu đáng nghi |
| --- | --- | --- |
| Identity | `ap(pure(id), v)` có đúng `v`? | Mất phần tử, đổi lỗi, thêm hiệu ứng vô cớ |
| Homomorphism | `ap(pure(f), pure(x))` có giống `pure(f(x))`? | Bọc thuần làm biến đổi kết quả hoặc thêm hành vi |
| Interchange | `ap(u, pure(y))` có giống `ap(pure(f => f(y)), u)`? | Xử lý khác nhau giữa hàm trong ngữ cảnh và giá trị thuần |
| Composition | Ghép `u`, `v`, `w` theo hai phía phương trình có giống nhau? | Kết hợp không nhất quán, bỏ nhánh, gộp lỗi sai thứ tự |

Đây là những câu hỏi **nhận diện và kiểm tra luật**, không thay thế việc xác định rõ kiểu, ngữ nghĩa tương đương và các điều kiện cần của instance.

## 12. Những nhầm lẫn phổ biến

1. **“Có `pure` và `ap` là Applicative.”** Chưa đủ: chúng còn phải thỏa bốn luật và nhất quán với `map`.
2. **“Identity chỉ là luật Functor.”** Functor có `map id fa = fa`; Applicative có luật liên quan nhưng riêng biệt: `pure id <*> v = v`.
3. **“Homomorphism giống identity.”** Identity giữ nguyên một giá trị đã có ngữ cảnh; homomorphism so sánh việc **bọc hai giá trị thuần rồi tính** với **tính trước rồi bọc**.
4. **“Interchange cho phép đảo chỗ hai hiệu ứng.”** Không đúng: phương trình chứa `pure y`; giao hoán hiệu ứng là tính chất bổ sung.
5. **“Composition cho phép đổi thứ tự mọi hàm.”** Không đúng: luật đổi cách nhóm hợp thành, vẫn giữ `g` trước `f` trong `f (g x)`.
6. **“Applicative luôn chạy song song.”** Không đúng: các phép tính có thể độc lập về dữ liệu nhưng instance có thể thực thi tuần tự.
7. **“Validation tích lũy lỗi là Applicative duy nhất đúng.”** Không đúng: các ngữ nghĩa khác, như dừng ở lỗi đầu tiên, vẫn có thể hợp luật.
8. **“Dùng `map` hoặc `<*>` là hết tác dụng phụ.”** Không đúng: tính thuần và ranh giới I/O phải được thiết kế riêng.
9. **“Hai vế luật phải dùng cùng object.”** Không nhất thiết: điều cần là tương đương theo nghĩa đã công bố, có thể là cùng nội dung và nhánh lỗi.
10. **“Test qua vài ví dụ chứng minh luật đúng.”** Không đúng: ví dụ tìm được phản chứng, nhưng chứng minh tổng quát cần lập luận trên mọi trường hợp thích hợp.

## 13. Bài tập tự kiểm tra

**Bài 1 — Điền luật.** Viết đủ bốn phương trình Applicative và giải thích trong một câu vai trò của `pure` ở từng luật.

**Bài 2 — Chọn đúng phương trình.** Đâu là luật interchange?

```text
A. pure id <*> v = v
B. u <*> pure y = pure (\f -> f y) <*> u
C. pure f <*> pure x = pure (f x)
D. pure (.) <*> u <*> v <*> w = u <*> (v <*> w)
```

Hãy giải thích tại sao biểu thức ở phía phải của đáp án đúng cần một **hàm nhận hàm**.

**Bài 3 — Tính bằng tay.** Với `u = some(n => n * 2)`, `v = some(n => n + 1)`, `w = some(5)`, hãy tính hai vế của luật composition và ghi rõ thứ tự thực hiện phép tính.

**Bài 4 — Phản ví dụ.** Cho `brokenAp` luôn trả `none`. Hãy dùng `v = some(1)` để xác định luật bị vi phạm; giải thích vì sao chữ ký kiểu không phát hiện được lỗi.

**Bài 5 — Applicative và lỗi.** Nếu `validateEmail` và `validateAge` đều trả `invalid`, `apValidation` sẽ cho ra những lỗi nào? Nếu thay phép nối lỗi bằng một phép gộp không có tính kết hợp, bạn cần xem lại luật nào?

**Bài 6 — Tính giao hoán.** Tại sao không thể tự kết luận `liftA2 (,) actionA actionB` tương đương với `liftA2 (flip (,)) actionB actionA` khi hai action ghi log hoặc thực hiện I/O?

**Bài 7 — Map và flatMap.** Hãy phân biệt việc ghép hai phép kiểm tra độc lập bằng Applicative với việc lấy dữ liệu từ bước thứ nhất để quyết định có chạy bước thứ hai hay không. Trường hợp nào cần `flatMap`?

**Bài 8 — Kiểm tra luật.** Tự viết `apOption` theo `Option`, rồi kiểm tra bốn luật với `some`, `none` và hai hàm số thuần. Giải thích vì sao chỉ thử một vài giá trị không đủ làm chứng minh hình thức.

### Gợi ý đáp án

- **Bài 1:** Identity giữ `v`; homomorphism giữ ý nghĩa khi bọc các giá trị thuần; interchange chuyển đối số thuần vào hàm áp dụng; composition giữ ý nghĩa khi thay đổi cách nhóm hàm trong ngữ cảnh.
- **Bài 2:** **B**. `pure (\f -> f y)` chứa hàm nhận một hàm `f` rồi áp dụng nó cho `y`.
- **Bài 3:** `v <*> w = some(6)`; sau `u` được `some(12)`. Vế trái tạo hàm `double ∘ plusOne` rồi áp dụng cho `5`, cũng `some(12)`.
- **Bài 4:** Luật **identity**: `pure id <*> some(1)` phải là `some(1)`, nhưng `brokenAp` trả `none`.
- **Bài 5:** Kết quả chứa cả lỗi email và lỗi tuổi theo thứ tự xác định. Phép gộp không kết hợp có thể làm hỏng **composition** khi nhóm các phép áp dụng.
- **Bài 6:** Đổi thứ tự chạy hiệu ứng có thể làm thay đổi log, thời điểm ghi hoặc trạng thái; không có luật giao hoán chung.
- **Bài 7:** Các kiểm tra độc lập phù hợp với Applicative. Nếu phép tính sau phụ thuộc vào giá trị của phép tính trước, dùng `flatMap`/Monad hoặc thiết kế cấu trúc phụ thuộc riêng.
- **Bài 8:** Kiểm thử hữu hạn có thể phát hiện phản chứng nhưng không bao phủ vô hạn giá trị/hàm; chứng minh theo cấu trúc `Option` phải xét `some` và `none` cùng các phép kết hợp tương ứng.

## Kết luận

Bốn quy luật **identity, homomorphism, interchange và composition** xác định cách `pure` và `<*>` phải tương tác để một Applicative có thể dùng làm phép biến đổi tổng quát đáng tin cậy. Identity giữ nguyên ngữ cảnh khi áp dụng hàm đồng nhất; homomorphism giữ ý nghĩa của phép tính thuần; interchange xử lý nhất quán một đối số thuần; composition bảo đảm cách ghép các hàm trong ngữ cảnh không làm thay đổi nghĩa. Các quy luật này tạo cơ sở cho việc kết hợp dữ liệu độc lập, viết `liftA2`, kiểm tra Validator và tái cấu trúc pipeline; khi áp dụng vào ứng dụng thực tế, luôn xét thêm tính thuần, mô hình lỗi, thứ tự hiệu ứng và chiến lược đánh giá.
