# Phân biệt map, flatMap và flatten theo kiểu dữ liệu

## Mục tiêu học tập

Trong lập trình hàm (**Functional Programming**), một phép biến đổi thường không nhận trực tiếp giá trị kiểu `A`, mà nhận giá trị được đặt trong **ngữ cảnh** như `Option<A>` (có hoặc không có dữ liệu), `Result<A, E>` (thành công hoặc lỗi), `A[]` (nhiều giá trị) hay `Promise<A>` (kết quả bất đồng bộ). Khi hàm biến đổi cũng trả về một ngữ cảnh, cần phân biệt rõ **`map`**, **`flatMap`** và **`flatten`** để giữ kiểu và ngữ nghĩa đúng.

Sau bài học, người học có thể:

- Đọc kiểu đầu vào/đầu ra của ba thao tác và dự đoán số lớp ngữ cảnh được tạo hoặc loại bỏ.
- Giải thích vì sao `map` với hàm `A → F<B>` có thể tạo `F<F<B>>`, còn `flatMap` cho `F<B>`.
- Viết và sử dụng ba thao tác trên `Option`, `Result` và danh sách, rồi nhận biết sự khác nhau trong `Promise` của JavaScript.
- Phân biệt **flatten một lớp cùng ngữ cảnh** với việc cố gộp hai kiểu ngữ cảnh khác nhau.
- Hiểu mối quan hệ giữa Functor, Monad, `pure`, các luật Monad và tính hợp thành.
- Lựa chọn thao tác đúng cho bài toán có thể thiếu dữ liệu, có thể thất bại, trả nhiều giá trị hoặc cần thực hiện I/O; giải thích các đánh đổi về side effect, thứ tự và lazy evaluation.

## 1. Vấn đề: khi kết quả của hàm cũng được bọc

Giả sử ta có một giá trị `some("42")` và hàm biến chuỗi thành số, nhưng hàm có thể thất bại. Khi đó chữ ký của phép biến đổi không còn là `string → number` mà là:

```text
parseNumber : string → Option<number>
```

Nếu dùng `map` để chạy `parseNumber` trên `Option<string>`:

```text
Option<string>
    -- map(parseNumber) -->
Option<Option<number>>
```

Vì sao lại có hai lớp `Option`? Vì `map` có nhiệm vụ **giữ lớp ngữ cảnh vốn có** và đặt kết quả trả về của callback vào bên trong. Callback đã trả một `Option<number>`, nên kết quả có dạng `Option<Option<number>>`.

Nếu muốn tiếp tục xử lý số mà chỉ cần biết “có số hay không”, ta thường muốn một lớp:

```text
Option<string>
    -- flatMap(parseNumber) -->
Option<number>
```

Hoặc có thể tách việc đó thành hai bước:

```text
Option<string>
    -- map(parseNumber) -->
Option<Option<number>>
    -- flatten -->
Option<number>
```

Ba thao tác giải quyết ba mục đích khác nhau:

- **`map`:** biến đổi giá trị **bên trong** ngữ cảnh, giữ một lớp ngữ cảnh bên ngoài.
- **`flatten`** (còn gọi là `join`): bỏ đi **một lớp** khi có hai lớp cùng một kiểu ngữ cảnh lồng nhau.
- **`flatMap`** (còn gọi là `bind` hoặc `chain`): áp dụng hàm sinh ngữ cảnh, rồi làm phẳng một lớp; thường diễn đạt một **bước tính toán có ngữ cảnh phụ thuộc kết quả trước**.

Không phải lúc nào lớp lồng nhau cũng là điều cần loại bỏ. Ví dụ `Option<Option<A>>` có thể có ý nghĩa nghiệp vụ riêng: **không có cấu hình**, **có cấu hình nhưng trường bị bỏ trống**, **có giá trị** là ba trạng thái khác nhau. Chỉ dùng `flatten` khi hợp đồng thực sự muốn gộp các trạng thái đó.

## 2. Nhìn chữ ký trước khi nhìn code

Ký hiệu `F` đại diện cho cấu trúc ngữ cảnh; `A`, `B` là kiểu giá trị. Trong các kiểu Monad thông thường, ba chữ ký ở mức khái niệm là:

```text
map     : (A → B)   → F<A>    → F<B>

flatten :              F<F<A>> → F<A>

flatMap : (A → F<B>) → F<A>    → F<B>
```

Về ý tưởng, nếu `F` hỗ trợ `map` và `flatten` phù hợp:

```text
flatMap(f, fa) = flatten(map(f, fa))
flatten(ffa)   = flatMap(id, ffa)
```

Trong đó `id(x) = x`. Các công thức trên cần đúng kiểu và đúng ngữ nghĩa của cấu trúc; chúng không nói mọi API có tên giống nhau đều là Monad hợp luật.

| Phép toán | Callback/đầu vào đặc trưng | Kết quả | Dấu hiệu nhận diện |
| --- | --- | --- | --- |
| `map` | `A → B` và `F<A>` | `F<B>` | Callback trả **giá trị thường** |
| `map` với callback sinh ngữ cảnh | `A → F<B>` và `F<A>` | `F<F<B>>` | **Hai lớp** xuất hiện |
| `flatten` | `F<F<A>>` | `F<A>` | Đã có **hai lớp cùng ngữ cảnh** |
| `flatMap` | `A → F<B>` và `F<A>` | `F<B>` | Callback **tự tạo ngữ cảnh**; muốn nối bước |

Ví dụ minh họa bằng dạng kiểu:

```mermaid
flowchart TD
    A["F&lt;A&gt;"] -->|"map: A → B"| B["F&lt;B&gt;"]
    A -->|"map: A → F&lt;B&gt;"| C["F&lt;F&lt;B&gt;&gt;"]
    C -->|"flatten"| B
    A -->|"flatMap: A → F&lt;B&gt;"| B
```

**Lưu ý về TypeScript:** đây là ký pháp chung. TypeScript không trực tiếp biểu diễn một tham số kiểu bậc cao bất kỳ `F<_>` theo cách đơn giản như Haskell. Trong thực hành, ta định nghĩa những hàm chuyên biệt như `mapOption`, `flatMapResult` hoặc `Array.prototype.flatMap`; một số thư viện FP cung cấp cơ chế giả lập Higher-Kinded Types.

## 3. Option: map giữ trạng thái, flatMap nối các bước có thể vắng mặt

`Option<A>` là kiểu chỉ rõ giá trị `A` **có thể tồn tại** (`some`) hoặc **vắng mặt** (`none`). Ta dùng cùng một định nghĩa cho các ví dụ tiếp theo:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none: Option<never> = { tag: "none" };

function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return input.tag === "some"
    ? some(f(input.value))
    : none;
}

function flattenOption<A>(
  nested: Option<Option<A>>,
): Option<A> {
  return nested.tag === "some" ? nested.value : none;
}

function flatMapOption<A, B>(
  input: Option<A>,
  f: (value: A) => Option<B>,
): Option<B> {
  return flattenOption(mapOption(input, f));
}
```

Các phép này áp dụng ba quy tắc:

- `mapOption(some(x), f) = some(f(x))`; `mapOption(none, f) = none`.
- `flattenOption(some(some(x))) = some(x)`; `flattenOption(some(none)) = none`; `flattenOption(none) = none`.
- `flatMapOption(some(x), f) = f(x)`; `flatMapOption(none, f) = none`.

### 3.1. Biến đổi thông thường: dùng map

```ts
const maybePrice: Option<number> = some(100_000);

const formatted = mapOption(
  maybePrice,
  (vnd) => vnd.toLocaleString("vi-VN") + " đ",
);

// Option<string> = some("100.000 đ")

const missingPrice: Option<number> = none;
mapOption(missingPrice, (vnd) => vnd * 2); // none
```

Callback `number → string` **không tự trả Option**. `map` diễn đạt việc định dạng một giá trị đã có, không thay đổi chính ngữ cảnh có/không.

### 3.2. Hàm có thể không trả số: dùng flatMap

```ts
function parsePositiveInt(raw: string): Option<number> {
  if (!/^[0-9]+$/.test(raw)) return none;
  const value = Number(raw);
  return Number.isSafeInteger(value) && value > 0
    ? some(value)
    : none;
}

const raw: Option<string> = some("42");

const nested: Option<Option<number>> =
  mapOption(raw, parsePositiveInt);
// some(some(42))

const parsed: Option<number> =
  flatMapOption(raw, parsePositiveInt);
// some(42)

const alsoParsed: Option<number> =
  flattenOption(mapOption(raw, parsePositiveInt));
// some(42)
```

Ba kết quả có quan hệ:

```text
mapOption(some("42"), parsePositiveInt)
= some(some(42))

flattenOption(some(some(42)))
= some(42)

flatMapOption(some("42"), parsePositiveInt)
= some(42)
```

Nếu đầu vào là `some("-1")`, `parsePositiveInt` trả `none`. Khi đó:

```ts
mapOption(some("-1"), parsePositiveInt);
// some(none)

flatMapOption(some("-1"), parsePositiveInt);
// none

flatMapOption(none as Option<string>, parsePositiveInt);
// none: callback không được gọi.
```

**Khác biệt ngữ nghĩa:** `some(none)` có thể mang nghĩa “đã có đối tượng ngoài nhưng phép kiểm tra bên trong thất bại”, còn `none` là “không có kết quả ở cấp hiện tại”. `flatten` cố ý gộp hai trường hợp này thành một `none`.

### 3.3. Tại sao flatMap giúp nối nhiều bước?

```ts
const ensureEven = (n: number): Option<number> =>
  n % 2 === 0 ? some(n) : none;

const halfIfEven = (raw: string): Option<number> =>
  flatMapOption(
    parsePositiveInt(raw),
    (value) => flatMapOption(ensureEven(value), (n) => some(n / 2)),
  );

halfIfEven("42"); // some(21)
halfIfEven("43"); // none
halfIfEven("abc"); // none
```

Thứ tự phụ thuộc dữ liệu rất rõ: phải **phân tích chuỗi thành số** rồi mới **kiểm tra chẵn**, sau đó mới **chia hai**. Những bước trả Option nối nhau bằng `flatMap`. Bước cuối chỉ tính `n / 2` mà không thể thất bại có thể dùng `map` gọn hơn:

```ts
const halfIfEvenSimpler = (raw: string): Option<number> =>
  flatMapOption(
    parsePositiveInt(raw),
    (n) => mapOption(ensureEven(n), (even) => even / 2),
  );
```

Đây là nguyên tắc thực hành: **dùng map cho bước thuần cho ra B; dùng flatMap cho bước có ngữ cảnh cho ra F<B>**.

## 4. Result: giữ nguyên lỗi khi map, nối phép tính có thể thất bại khi flatMap

Nếu cần biết **vì sao** thất bại, ta dùng `Result<A, E>`. Trong ví dụ này, `E` là kiểu lỗi và được cố định trong một chuỗi phép tính.

```ts
type Result<A, E> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

const ok = <A, E = string>(value: A): Result<A, E> =>
  ({ tag: "ok", value });

const err = <E, A = never>(error: E): Result<A, E> =>
  ({ tag: "err", error });

function mapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => B,
): Result<B, E> {
  return input.tag === "ok"
    ? ok<B, E>(f(input.value))
    : input;
}

function flattenResult<A, E>(
  nested: Result<Result<A, E>, E>,
): Result<A, E> {
  return nested.tag === "ok"
    ? nested.value
    : nested;
}

function flatMapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => Result<B, E>,
): Result<B, E> {
  return flattenResult(mapResult(input, f));
}
```

So với `Option`, `Result` có thêm nhánh mang **thông tin lỗi**. Việc làm phẳng không xóa hay chuyển lỗi thành giá trị giả; nó giữ nguyên lỗi của nhánh được gặp.

### 4.1. Ví dụ từ chuỗi cấu hình đến cổng máy chủ

```ts
const parsePort = (text: string): Result<number, string> => {
  if (!/^[0-9]+$/.test(text)) return err("Cổng phải là chuỗi chữ số");
  const value = Number(text);
  if (!Number.isSafeInteger(value)) return err("Số vượt phạm vi an toàn");
  return ok(value);
};

const requireValidPort = (value: number): Result<number, string> =>
  value >= 1 && value <= 65535
    ? ok(value)
    : err("Cổng phải nằm trong khoảng 1..65535");

const toAddress = (port: number): string =>
  "127.0.0.1:" + port;

function readAddress(text: string): Result<string, string> {
  return mapResult(
    flatMapResult(parsePort(text), requireValidPort),
    toAddress,
  );
}

readAddress("8080");  // ok("127.0.0.1:8080")
readAddress("80000"); // err("Cổng phải nằm trong khoảng 1..65535")
readAddress("abc");   // err("Cổng phải là chuỗi chữ số")
```

Ở đây:

- `parsePort` trả `Result<number, string>`.
- `requireValidPort` nhận `number` và lại trả `Result<number, string>`: cần `flatMapResult`.
- `toAddress` nhận `number` và trả `string` thông thường: chỉ cần `mapResult`.

Nếu viết `mapResult(parsePort(text), requireValidPort)`, ta nhận `Result<Result<number, string>, string>`, thêm một lớp mà `readAddress` không muốn xử lý.

### 4.2. Hai lớp Result chứa lỗi ở hai vị trí

```text
ok(ok(8080))                → flatten → ok(8080)
ok(err("Cổng sai"))         → flatten → err("Cổng sai")
err("Lỗi đọc cấu hình")     → flatten → err("Lỗi đọc cấu hình")
```

Với kiểu `Result<Result<A, E>, E>`, cả lỗi ở lớp ngoài và lỗi ở lớp trong đều thuộc **cùng kiểu `E`**. Nếu lớp ngoài dùng `NetworkError`, lớp trong dùng `ValidationError` thì kiểu sẽ là `Result<Result<A, ValidationError>, NetworkError>`; không thể tự giả định một `flattenResult` như trên sẽ đúng kiểu hoặc phù hợp nghiệp vụ. Ta cần **chuyển đổi hai loại lỗi** về một kiểu chung (hoặc sử dụng một API hỗ trợ union lỗi và quy tắc tương ứng) rồi mới hợp nhất.

### 4.3. Result không tự bắt mọi ngoại lệ

`mapResult` và `flatMapResult` ở đây chỉ thao tác trên **giá trị `ok`/`err`**. Nếu callback ném exception, exception vẫn thoát khỏi hàm. Muốn chuyển exception thành `err` phải bắt ở ranh giới thích hợp:

```ts
function decodeJson(raw: string): Result<unknown, string> {
  try {
    return ok(JSON.parse(raw));
  } catch {
    return err("JSON không hợp lệ");
  }
}
```

Lỗi được biểu diễn bằng dữ liệu và ngoại lệ của runtime là hai cơ chế riêng. Phân biệt chúng giúp tránh giả định rằng cứ dùng Monad thì mọi side effect đã tự biến mất.

## 5. Array: map giữ từng vị trí, flatMap cho ra nhiều hoặc không phần tử

`Array` cũng có `map` và `flatMap`, nhưng ngữ cảnh của nó là **nhiều phần tử theo thứ tự**. Một callback `A → B[]` có thể cho nhiều kết quả từ một đầu vào.

```ts
const phrases = ["xin chào", "học hàm"];

const nestedWords = phrases.map((s) => s.split(" "));
// [["xin", "chào"], ["học", "hàm"]]

const words = phrases.flatMap((s) => s.split(" "));
// ["xin", "chào", "học", "hàm"]

const alsoWords = phrases.map((s) => s.split(" ")).flat(1);
// ["xin", "chào", "học", "hàm"]
```

Các chữ ký ở mức khái niệm:

```text
map      : (A → B)   → List<A>       → List<B>
flatten  :              List<List<A>> → List<A>
flatMap  : (A → List<B>) → List<A>   → List<B>
```

`Array.prototype.flatMap` của JavaScript tương đương về ý tưởng với `map` rồi `flat(1)` trong cách dùng thuần và mảng thông thường. Thao tác **làm phẳng một lớp** có nghĩa là mảng lồng ở mức đầu tiên được nối thành mảng kết quả, không phải làm phẳng mọi cấp.

### 5.1. Đếm số lớp: flat(1) khác flat(Infinity)

```ts
const deep = [[[1]], [[2, 3]]];

deep.flat(1);        // [[1], [2, 3]]
deep.flat(2);        // [1, 2, 3]
deep.flat(Infinity); // [1, 2, 3]
```

Trong thiết kế Monad, `flatten : F<F<A>> → F<A>` bỏ **một** lớp `F`. Vì vậy, `flat(Infinity)` không phải định nghĩa tổng quát của `flatten`: nó có thể xóa nhiều lớp và làm mất khác biệt cấu trúc mà bài toán còn cần giữ.

### 5.2. Array flatMap không giống Option flatMap

```ts
const values = [1, 2, 3];

const pairs = values.flatMap((n) => [n, n * 10]);
// [1, 10, 2, 20, 3, 30]

const evens = values.flatMap((n) =>
  n % 2 === 0 ? [n] : [],
);
// [2]
```

Với danh sách, `flatMap` có thể:

- Trả `[]` để bỏ một phần tử.
- Trả `[x]` để giữ một phần tử.
- Trả `[x, y, ...]` để sinh nhiều phần tử.

Đây là **ngữ nghĩa của danh sách**, khác với `Option` chỉ có một hoặc không có giá trị. Cùng ký hiệu `flatMap`, nhưng từng kiểu `F` quyết định ý nghĩa của việc nối ngữ cảnh.

### 5.3. Chú ý API thực tế của JavaScript

`Array.flatMap` có hành vi riêng: callback được gọi trên các chỉ số có phần tử của mảng nguồn, và khi kết quả callback là một **mảng**, API làm phẳng một cấp; giá trị không phải mảng từ callback được giữ như một phần tử. Ví dụ:

```ts
[1, 2].flatMap((n) => n * 2); // [2, 4]
```

Đoạn trên hợp lệ trong JavaScript, dù kiểu hàm `A → List<B>` ở mô hình Monad thuần thường mô tả callback trả **danh sách**. Mảng thưa, getter, Proxy và callback có tác dụng phụ có thể khiến việc áp dụng luật hình thức cần xét kỹ; đừng đồng nhất máy móc ngữ nghĩa runtime với mô hình danh sách thuần.

## 6. Promise: map và flatMap không tách thành hai phương thức rõ ràng

Promise của JavaScript biểu diễn một kết quả bất đồng bộ có thể hoàn tất hoặc bị từ chối. API quan trọng là `then`:

```ts
const numberTask: Promise<number> = Promise.resolve(21);

const mapped: Promise<string> =
  numberTask.then((n) => String(n * 2));
// Kết quả hoàn tất với "42".
```

Callback `number → string` được dùng như **biến đổi giá trị**. Nhưng nếu callback trả một Promise khác, `then` **tự đồng hóa/unwrap** Promise hoặc thenable đó:

```ts
const chained: Promise<number> =
  numberTask.then((n) => Promise.resolve(n * 2));
// Kết quả hoàn tất với 42, không giữ Promise<Promise<number>>.
```

Đây là hành vi gần với `flatMap`: callback trả tác vụ bất đồng bộ mới và kết quả được nối vào Promise của phía ngoài.

### 6.1. Vì sao không có flatten(Promise<Promise<A>>) thông thường?

Giả sử một Promise được hoàn tất bằng một Promise khác. Theo ngữ nghĩa JavaScript, Promise ngoài **tiếp nhận trạng thái kết quả** của Promise trong. Vì vậy, ở runtime thông thường không thể giữ ổn định một giá trị “Promise hoàn tất với một Promise làm kết quả bình thường” như cách `some(some(x))` hay `[[x]]` có thể giữ hai lớp.

```ts
const inner = Promise.resolve(10);
const outer = Promise.resolve(inner);

// Kết quả là Promise<number> theo ngữ nghĩa đồng hóa Promise.
outer.then((n) => n + 5); // Promise hoàn tất với 15.
```

TypeScript cũng dùng cơ chế kiểu `Awaited<T>` để mô hình hóa việc giải quyết Promise/thenable. Khái niệm `flatten` của Monad vẫn hữu ích để hiểu **ý nghĩa nối tác vụ**, nhưng một phép `flattenPromise` tách biệt như `flattenOption` thường không cần thiết trong API JavaScript.

### 6.2. Promise không mặc nhiên lazy

```ts
function fetchName(id: string): Promise<string> {
  return fetch("/api/users/" + encodeURIComponent(id))
    .then((response) => {
      if (!response.ok) throw new Error("HTTP " + response.status);
      return response.json() as Promise<{ name: string }>;
    })
    .then((data) => data.name);
}

// const pending = fetchName("u-1");
// Lời gọi trên bắt đầu công việc khi gọi hàm, dù chưa await.
```

Dùng `then` để nối tác vụ không bảo đảm trì hoãn lúc công việc **bắt đầu**. Nếu cần định nghĩa một tác vụ có thể khởi tạo theo nhu cầu, có thể biểu diễn bằng hàm `() => Promise<A>` rồi thiết kế các phép `map`/`flatMap` cho kiểu Task đó.

```ts
type Task<A> = () => Promise<A>;

function mapTask<A, B>(
  task: Task<A>,
  f: (value: A) => B,
): Task<B> {
  return () => task().then(f);
}

function flatMapTask<A, B>(
  task: Task<A>,
  f: (value: A) => Task<B>,
): Task<B> {
  return () => task().then((a) => f(a)());
}
```

Với `mapTask`, hàm biến đổi trả `B`. Với `flatMapTask`, nó trả **tác vụ tạo `B`**, và tác vụ thứ hai chỉ bắt đầu sau khi tác vụ thứ nhất cung cấp `A`. Mỗi lần gọi Task có thể khởi động công việc mới; cache, retry, hủy hoặc đảm bảo chỉ chạy một lần là những chính sách bổ sung.

**Lưu ý:** `then` vừa đồng hóa Promise vừa chuyển ngoại lệ callback thành Promise bị từ chối. Do vậy không nên coi `then` là một `map` thuần và không làm phẳng trong mọi trường hợp.

## 7. Không thể tùy ý flatten hai ngữ cảnh khác nhau

Nhìn kiểu `Option<Result<A, E>>` hoặc `Result<Option<A>, E>`, ta cũng thấy hai lớp. Nhưng đây là **hai kiểu cấu trúc khác nhau**.

```text
Option<Result<A, E>>   -- Option ngoài, Result trong
Result<Option<A>, E>   -- Result ngoài, Option trong
```

Không có phép `flatten : F<F<A>> → F<A>` nào tự động giải quyết việc này, vì hai lớp không cùng một `F`.

Ví dụ:

```ts
const optionalResult: Option<Result<number, string>> =
  some(ok(42));

const resultOptional: Result<Option<number>, string> =
  ok(some(42));

// flattenOption(optionalResult) -- Sai kiểu:
// phần tử của Option bên trong là Result, không phải Option.

// flattenResult(resultOptional) -- Sai kiểu:
// phần tử của Result bên trong là Option, không phải Result.
```

Muốn “bỏ một lớp”, trước tiên phải quyết định **quy tắc nghiệp vụ**: `none` nên thành lỗi, hay `err` nên thành thiếu dữ liệu? Không có câu trả lời thống nhất cho mọi ứng dụng.

Ví dụ, ta có thể chuyển `Option<Result<A, E>>` thành `Result<A, E>` bằng cách tự quy định rằng thiếu dữ liệu là một lỗi:

```ts
function requirePresent<A, E>(
  input: Option<Result<A, E>>,
  onMissing: () => E,
): Result<A, E> {
  if (input.tag === "none") return err(onMissing());
  return input.value;
}

requirePresent(
  optionalResult,
  () => "Không có dữ liệu",
); // ok(42)

requirePresent(
  none as Option<Result<number, string>>,
  () => "Không có dữ liệu",
); // err("Không có dữ liệu")
```

Hàm `requirePresent` là **quy tắc chuyển ngữ cảnh có chủ đích**, không phải `flatten` tổng quát. Các phép như `traverse` và `sequence` trong thư viện FP cho phép **đổi thứ tự hai lớp ngữ cảnh** trong những điều kiện nhất định, nhưng chúng cũng cần định nghĩa rõ hiệu ứng và thứ tự thực thi.

### 7.1. Khi nào cần giữ nguyên hai lớp?

```text
none                  -- Chưa nhận được kết quả tra cứu
some(err("Không hợp lệ")) -- Đã tra cứu nhưng xác thực thất bại
some(ok(42))           -- Đã tra cứu và có kết quả hợp lệ
```

Nếu ba trạng thái có nghĩa khác nhau, `Option<Result<A,E>>` là biểu diễn hợp lý. Dùng một phép chuyển đổi ép tất cả thất bại thành `none` sẽ mất chi tiết lỗi. Tư duy FP không đòi loại bỏ mọi cấu trúc lồng nhau; mục tiêu là **mô hình hóa ý nghĩa đúng và rõ ràng**.

## 8. Quan hệ Functor, Applicative, Monad và luật hợp thành

`map` là thao tác trung tâm của **Functor**. Monad bổ sung cách **nối các phép tính sinh ngữ cảnh** bằng `flatMap`, cùng một phép đưa giá trị vào ngữ cảnh thường gọi là `pure`/`of`/`return`.

```text
Functor:
  map     : (A → B) → F<A> → F<B>

Applicative:
  pure    : A → F<A>
  ap      : F<(A → B)> → F<A> → F<B>

Monad:
  pure    : A → F<A>
  flatMap : (A → F<B>) → F<A> → F<B>
```

Các thao tác phải **tương thích** với nhau theo ngữ nghĩa của kiểu. Monad không chỉ là “có `flatMap`”; một hiện thực hợp lệ còn phải đáp ứng các luật.

### 8.1. Ba luật Monad

Gọi `m : F<A>`, `f : A → F<B>` và `g : B → F<C>`. Ba luật là:

**Đồng nhất trái (left identity):**

```text
flatMap(pure(a), f) ≈ f(a)
```

Đưa một giá trị thuần vào ngữ cảnh rồi nối bằng `f` phải tương đương gọi `f` trực tiếp.

**Đồng nhất phải (right identity):**

```text
flatMap(m, pure) ≈ m
```

Nối một bước chỉ “đóng gói lại” không được thay đổi ý nghĩa của phép tính.

**Tính kết hợp (associativity):**

```text
flatMap(flatMap(m, f), g)
≈ flatMap(m, x => flatMap(f(x), g))
```

Đổi cách **nhóm** hai bước nối không làm thay đổi ý nghĩa, nhưng **không được đổi thứ tự** `f` và `g` tùy tiện.

Với `Option`:

```ts
const pureOption = some;

const f = (x: number): Option<number> =>
  x > 0 ? some(x + 1) : none;

const g = (x: number): Option<string> =>
  x % 2 === 0 ? some("Số chẵn: " + x) : none;

const start: Option<number> = some(3);

const left = flatMapOption(
  flatMapOption(start, f),
  g,
);

const right = flatMapOption(
  start,
  (x) => flatMapOption(f(x), g),
);

// Hai vế tương đương: some("Số chẵn: 4").
```

Các trường hợp `none` cũng nhất quán: khi thiếu giá trị, chuỗi tính toán không gọi những bước phụ thuộc tiếp theo.

### 8.2. Từ flatMap tới map và flatten

Nếu `flatMap` và `pure` hợp luật, ta có thể biểu diễn:

```text
map(f, m)     = flatMap(m, x => pure(f(x)))
flatten(mm)   = flatMap(mm, id)
flatMap(m, f) = flatten(map(f, m))
```

Đây là các mối liên hệ giúp suy luận giữa ba thao tác ở mức kiểu. Trong thực tế, nhiều thư viện chọn `flatMap` làm thao tác cơ bản, còn `map` và `flatten` được xây trên nó, hoặc ngược lại. Điểm quan trọng là **các định nghĩa ấy phải nhất quán theo luật**, không chỉ có chữ ký giống nhau.

Các quy luật Functor/Monad không tự bảo đảm tính thuần của callback JavaScript hay quyết định cách xử lý ngoại lệ/I/O. Khi đưa side effect vào chương trình, khái niệm tương đương quan sát được phải xét cả tác dụng phụ.

## 9. Cách chọn thao tác theo bài toán

| Nhu cầu | Kiểu hàm | Thao tác phù hợp | Kết quả minh họa |
| --- | --- | --- | --- |
| Đổi đơn vị tiền trong `Option<number>` | `number → string` | `mapOption` | `Option<string>` |
| Phân tích chuỗi có thể sai từ `Option<string>` | `string → Option<number>` | `flatMapOption` | `Option<number>` |
| Đã có `Option<Option<A>>` và muốn gộp cấp thiếu dữ liệu | Không có callback mới | `flattenOption` | `Option<A>` |
| Kiểm tra số trong `Result<number,E>` | `number → Result<number,E>` | `flatMapResult` | `Result<number,E>` |
| Định dạng kết quả đã hợp lệ | `A → string` | `mapResult` | `Result<string,E>` |
| Biến từng câu thành danh sách từ | `string → string[]` | `Array.flatMap` | `string[]` |
| Ghép các mảng đã có | `A[][]` | `Array.flat(1)` | `A[]` |
| Chuỗi thao tác bất đồng bộ phụ thuộc kết quả trước | `A → Promise<B>` | `Promise.then` | `Promise<B>` |
| Cần ghép Option và Result | Hai kiểu ngữ cảnh khác nhau | Chuyển/traverse/sequence theo hợp đồng cụ thể | Phụ thuộc quy tắc nghiệp vụ |

### 9.1. Ví dụ: quyết định theo chữ ký, không theo tên hàm

Giả sử bạn viết một quy trình đặt hàng:

```ts
type Order = Readonly<{
  items: readonly number[];
  coupon?: string;
}>;

const subtotal = (order: Order): number =>
  order.items.reduce((sum, price) => sum + price, 0);

const eligibleDiscount = (sum: number): Option<number> =>
  sum >= 100_000 ? some(10_000) : none;

const input: Option<Order> = some({
  items: [70_000, 50_000],
  coupon: "WELCOME",
});

// subtotal: Order → number → map.
const maybeSubtotal: Option<number> =
  mapOption(input, subtotal);

// eligibleDiscount: number → Option<number> → flatMap.
const maybeDiscount: Option<number> =
  flatMapOption(maybeSubtotal, eligibleDiscount);

// Nếu chỉ dùng map:
const nestedDiscount: Option<Option<number>> =
  mapOption(maybeSubtotal, eligibleDiscount);

// maybeSubtotal = some(120000)
// maybeDiscount = some(10000)
// nestedDiscount = some(some(10000))
```

Để hiểu ba dòng cuối, chỉ cần nhìn chữ ký `subtotal : Order → number` và `eligibleDiscount : number → Option<number>`. **Số lớp ngữ cảnh ở kiểu trả về** thường cho thấy ngay nên chọn `map` hay `flatMap`.

**Đánh đổi:** nếu điều kiện “không đủ tổng tiền để giảm giá” phải là **lỗi có giải thích**, trả `Result<number, DiscountError>` sẽ diễn đạt nghiệp vụ rõ hơn `Option<number>`. Quyết định kiểu ngữ cảnh trước, rồi mới chọn phép nối phù hợp.

## 10. Tính thuần, bất biến, eager/lazy và chi phí tính toán

Ba thao tác là công cụ **biến đổi và hợp thành**, không tự quy định mọi đặc điểm thực thi. Những điểm sau ảnh hưởng trực tiếp đến tính đúng đắn và hiệu năng.

### 10.1. Callback có tác dụng phụ vẫn là tác dụng phụ

```ts
const visited: number[] = [];

[1, 2].flatMap((n) => {
  visited.push(n);       // Tác dụng phụ.
  return [n, n * 10];
});

// visited = [1, 2]
```

Callback không thuần có thể làm kết quả phụ thuộc thời gian, trạng thái hoặc thứ tự gọi. Đổi từ hai lượt `map(...).flat(1)` sang `flatMap(...)` với dữ liệu/hiệu ứng phức tạp cần được cân nhắc theo ngữ nghĩa thực tế. Trong thiết kế theo FP, nên đưa side effect đến ranh giới điều phối và giữ các bước nghiệp vụ thuần khi có thể.

### 10.2. Bất biến là hợp đồng riêng

`Readonly` trong TypeScript giúp ngăn phép gán sai khi biên dịch, nhưng không tự đóng băng object lúc chạy. Một hàm `map` có thể nhận tham chiếu đến object và sửa chính object ấy; khi đó các luật về giá trị và việc hợp thành khó suy luận hơn. Dùng dữ liệu bất biến và trả object mới thường giúp kiểm tra tính đúng đắn.

### 10.3. Eager và lazy khác nhau theo kiểu dữ liệu

- `Array.map` và `Array.flatMap` thông thường **eager**: duyệt và tạo mảng kết quả ngay.
- `Option`/`Result` trong các ví dụ chạy callback **ngay khi gặp nhánh có giá trị**.
- `Promise.then` chạy callback bất đồng bộ khi Promise giải quyết; nhưng tác vụ Promise gốc có thể đã **bắt đầu** trước khi gọi `then`.
- `Task<A> = () => Promise<A>` chỉ bắt đầu tác vụ khi consumer **gọi hàm Task**.
- Iterator/generator hoặc cấu trúc lazy có thể tạo phần tử theo yêu cầu, nhưng có thể giữ state duyệt và tài nguyên.

Một cách viết kiểu Monad không mặc nhiên là lazy, thuần hoặc chạy song song.

### 10.4. Map và flatMap không tự làm code nhanh hơn

Nếu callback đã tốn nhiều chi phí, việc gộp thao tác vẫn có thể tốn thời gian tương tự. Với mảng lớn, nhiều lần `map` liên tiếp có thể tạo mảng trung gian; `flatMap` có thể tránh một số bước nhưng cũng tạo/ghép mảng con, và số phần tử đầu ra có thể lớn hơn đầu vào.

Đối với `Array.flat(1)`, việc gộp dữ liệu đòi cấp phát mảng kết quả. Đối với `Option`, việc bọc/khử bọc cũng có chi phí nhỏ; trong các chương trình thông thường, ưu tiên **đúng ngữ nghĩa và dễ đọc** trước khi tối ưu và chỉ đo đạc khi có yêu cầu hiệu năng cụ thể.

## 11. Các hiểu nhầm thường gặp

1. **“map luôn làm phẳng.”** Sai. Trong mô hình Functor, `map` bảo toàn lớp ngoài; nếu callback trả `F<B>`, kết quả thường là `F<F<B>>`.
2. **“flatMap và flatten giống hệt nhau về tham số.”** Sai. `flatMap` nhận **hàm sinh ngữ cảnh**; `flatten` nhận sẵn **hai lớp ngữ cảnh lồng nhau**.
3. **“flatten loại mọi cấp lồng nhau.”** Sai. `flatten : F<F<A>> → F<A>` chỉ loại một lớp, khác `Array.flat(Infinity)`.
4. **“Mọi ngữ cảnh lồng đều nên flatten.”** Sai. `Option<Result<A,E>>` có thể lưu thông tin nghiệp vụ mà ép gộp sẽ làm mất; hai lớp khác `F` còn cần quy tắc riêng.
5. **“flatMap của Array giống hệt Option.”** Sai. Array có thể tạo không, một hoặc nhiều phần tử; Option chỉ có không hoặc một.
6. **“Promise.then chỉ là map thuần.”** Không chính xác. `then` đồng hóa Promise/thenable, chuyển ngoại lệ thành rejected Promise và có quy tắc scheduling riêng.
7. **“Dùng flatMap là không còn lỗi.”** Sai. Với `Result` ta có thể giữ lỗi thành dữ liệu; callback vẫn có thể ném ngoại lệ hoặc gây I/O nếu không có ranh giới kiểm soát.
8. **“Có hàm tên flatMap là Monad hợp luật.”** Sai. Cần `pure`/`of` và ba luật left identity, right identity, associativity với khái niệm tương đương thích hợp.
9. **“flatMap chạy lazy.”** Không đúng trong mọi API. `Array.flatMap` eager; Task/generator có thể lazy tùy thiết kế.
10. **“flatten Result bất kỳ có thể gộp mọi kiểu lỗi.”** Không đúng. Khi các lớp dùng các kiểu lỗi khác nhau, cần chuyển lỗi về một hợp đồng kiểu thống nhất.

## 12. Bài tập tự kiểm tra

**Bài 1 — Đếm lớp ngữ cảnh.** Với `value: Option<number>` và `parse: number → Option<string>`, xác định kiểu kết quả của `mapOption(value, parse)`, `flatMapOption(value, parse)` và `flattenOption(mapOption(value, parse))`.

**Bài 2 — Phân biệt trạng thái.** Hãy viết ý nghĩa có thể có của ba giá trị `none`, `some(none)` và `some(some("An"))` trong kiểu `Option<Option<string>>`. Nếu làm phẳng, thông tin nào bị mất?

**Bài 3 — Result.** Cho `parsePort : string → Result<number,string>` và `requireValidPort : number → Result<number,string>`. Viết cách nối hai bước bằng `flatMapResult`, sau đó định dạng bằng `mapResult`.

**Bài 4 — Array.** Dự đoán kết quả của:

```ts
["a-b", "c"].map((s) => s.split("-"));
["a-b", "c"].flatMap((s) => s.split("-"));
[[[1]], [[2, 3]]].flat(1);
```

**Bài 5 — Promise.** Vì sao `Promise.resolve(1).then(x => Promise.resolve(x + 1))` không trả một Promise có kết quả bình thường là một Promise con? Khi nào tác vụ `fetch` bắt đầu?

**Bài 6 — Kiểu ngữ cảnh khác nhau.** Tại sao `flattenOption(some(ok(3)))` là sai kiểu? Hãy tự đề xuất quy tắc chuyển `none` thành `err("Không có dữ liệu")` mà vẫn giữ lỗi trong `some(err(...))`.

**Bài 7 — Luật Monad.** Viết ba luật với `flatMap` và `pure`. Thử luật associativity trên `Option`, dùng `f(x) = some(x + 1)` và `g(x) = x % 2 === 0 ? some(x) : none`.

**Bài 8 — Quyết định thiết kế.** Một hàm đã có `Option<Order>` và cần tính tổng đơn hàng (không thể thất bại), rồi tra mức chiết khấu có thể vắng mặt. Bước nào dùng `map`, bước nào dùng `flatMap`? Nếu cần giải thích nguyên nhân không được chiết khấu, nên đổi ngữ cảnh nào?

### Gợi ý đáp án

- **Bài 1:** `Option<Option<string>>`, `Option<string>` và `Option<string>`.
- **Bài 2:** `none` có thể nghĩa là không có đối tượng ngoài; `some(none)` nghĩa là có đối tượng nhưng không có trường; `some(some("An"))` có cả hai. Làm phẳng gộp hai loại không có dữ liệu thành `none`.
- **Bài 3:** `flatMapResult(parsePort(text), requireValidPort)`, rồi `mapResult(..., toAddress)`.
- **Bài 4:** `[["a","b"],["c"]]`; `["a","b","c"]`; `[[1],[2,3]]`.
- **Bài 5:** `then` áp dụng quy tắc đồng hóa Promise/thenable; gọi `fetch` thường khởi động yêu cầu mạng ngay lúc thực thi lời gọi.
- **Bài 6:** Vì lớp trong là `Result`, không phải `Option`. Dùng helper xét `none` thành `err` và `some(result)` thì giữ `result`.
- **Bài 7:** `flatMap(pure(a), f) ≈ f(a)`; `flatMap(m, pure) ≈ m`; `flatMap(flatMap(m,f),g) ≈ flatMap(m, x => flatMap(f(x),g))`. Với `Option`, kết quả nhất quán cả khi các bước trả `some` hoặc `none`.
- **Bài 8:** `subtotal : Order → number` nên dùng `mapOption`; `discount : number → Option<number>` nên dùng `flatMapOption`. Nếu cần giải thích thất bại, cân nhắc `Result` với kiểu lỗi cụ thể.

## Kết luận

**`map` biến đổi giá trị trong ngữ cảnh, `flatten` loại một lớp ngữ cảnh lồng cùng kiểu, còn `flatMap` nối phép tính trả về ngữ cảnh và làm phẳng kết quả.** Chỉ cần đọc chữ ký của callback — `A → B` hay `A → F<B>` — và kiểu của dữ liệu đầu vào là có thể chọn phép toán phù hợp trong phần lớn tình huống. Khi chuyển từ `Option` sang `Result`, danh sách hoặc `Promise`, cùng mô hình kiểu sẽ có cách xử lý thiếu dữ liệu, lỗi, số lượng phần tử và bất đồng bộ khác nhau. Hiểu các quy luật Monad, phạm vi của `flatten` và ranh giới tác dụng phụ giúp hợp thành các phép biến đổi một cách rõ nghĩa và kiểm thử được.
