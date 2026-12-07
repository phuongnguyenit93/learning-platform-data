# Bài toán biến đổi giá trị nằm trong một ngữ cảnh

## Mục tiêu học tập

Trong lập trình hàm (**Functional Programming**), rất nhiều giá trị không xuất hiện đơn lẻ: một hồ sơ có thể **tồn tại hoặc không**, một phép kiểm tra có thể **thành công hoặc thất bại**, một nguồn dữ liệu có thể chứa **nhiều phần tử**, còn một tác vụ bất đồng bộ có thể **chưa cung cấp kết quả**. Vấn đề là: khi đã có một hàm thuần biến đổi giá trị thông thường, ta làm thế nào để dùng nó trong những tình huống đó mà không liên tục tự viết mã tháo gói, xử lý trường hợp đặc biệt rồi đóng gói lại?

**Functor** cung cấp cách suy luận về bài toán này thông qua một thao tác cốt lõi: `map`.

Sau bài học, người học có thể:

- Giải thích “giá trị nằm trong một ngữ cảnh” là gì, phân biệt **giá trị** với **cấu trúc/ngữ cảnh** chứa giá trị.
- Chuyển một hàm thuần `A → B` thành phép biến đổi `F<A> → F<B>` bằng `map`.
- Viết `map` hợp lý cho `Option`, `Result` và vận dụng `Array.map`; nhận biết ý nghĩa riêng của từng ngữ cảnh.
- Hiểu hai quy luật **identity** và **composition** giúp kiểm tra một phép `map` có bảo toàn ý nghĩa hay không.
- Phân biệt `map` với `flatMap`, `filter`, `forEach` và lưu ý đặc điểm của Promise, dữ liệu bất biến, lazy evaluation, tác dụng phụ.
- Thiết kế các phép biến đổi dễ hợp thành, kiểm thử và mở rộng mà không bỏ quên đường lỗi hay trường hợp không có dữ liệu.

## 1. Vấn đề: giá trị không phải lúc nào cũng đứng một mình

Giả sử ta có hàm chuẩn hóa tên khách hàng:

```ts
const normalizeName = (name: string): string =>
  name.trim().replace(/\s+/g, " ");

normalizeName("  Nguyễn   An  "); // "Nguyễn An"
```

Hàm này nhận một `string` và trả `string`; với cùng đầu vào nó cho cùng kết quả và không sửa trạng thái ngoài. Nhưng ứng dụng thật có thể lấy tên dưới nhiều hình thức:

| Dữ liệu thực tế | Giá trị bên trong | Ngữ cảnh phải giữ |
| --- | --- | --- |
| `string | undefined` | Một tên hoặc không có tên | Sự vắng mặt của giá trị |
| `Option<string>` | `some(name)` hoặc `none` | Có/không có giá trị, được biểu diễn rõ bằng kiểu |
| `Result<string, Error>` | `ok(name)` hoặc `err(error)` | Thành công hoặc lỗi có thông tin |
| `string[]` | Nhiều tên | Thứ tự và số phần tử trong danh sách |
| `Promise<string>` | Tên sẽ có khi tác vụ hoàn tất | Trạng thái bất đồng bộ và cách nhận kết quả |

Nếu với mỗi ngữ cảnh ta phải tự viết khối `if`, vòng lặp, nhánh lỗi và mã đóng gói lại, logic `normalizeName` sẽ bị lẫn với logic xử lý cấu trúc. Điều ta mong muốn là **giữ nguyên ý nghĩa của ngữ cảnh** trong khi thay đổi giá trị bên trong.

Ví dụ:

```text
some("  An  ")         -- map(normalizeName) --> some("An")

none                   -- map(normalizeName) --> none

ok("  An  ")           -- map(normalizeName) --> ok("An")

err("Không tìm thấy")  -- map(normalizeName) --> err("Không tìm thấy")

["  An  ", "  Bình "]  -- map(normalizeName) --> ["An", "Bình"]
```

Mỗi trường hợp dùng **cùng một phép biến đổi giá trị** nhưng để ngữ cảnh quyết định liệu hàm có được gọi hay không và kết quả được đặt lại vào cấu trúc như thế nào.

Đây là câu hỏi cốt lõi của bài học: **Có thể tách phép biến đổi giá trị khỏi quy tắc xử lý ngữ cảnh hay không?**

## 2. Từ hàm thông thường đến phép `map`

Gọi `A` là kiểu dữ liệu đầu vào, `B` là kiểu đầu ra và `F` là một “ngữ cảnh kiểu” (*type constructor*) có thể chứa giá trị kiểu `A`.

```text
       f : A → B

      map(f) : F<A> → F<B>
```

Có thể minh họa:

```mermaid
flowchart LR
    A["Giá trị A"] -->|f| B["Giá trị B"]
    FA["Giá trị trong F&lt;A&gt;"] -->|"map(f)"| FB["Giá trị trong F&lt;B&gt;"]
```

Ý tưởng này thường được gọi là **nâng một hàm** (*lifting*): thay vì gọi `f` trực tiếp trên `A`, ta dùng `map` để áp dụng `f` trong `F<A>`.

Một cách viết chữ ký ở mức khái niệm:

```text
map : (A → B) → F<A> → F<B>
```

Đây là ký pháp mô tả, **không phải cú pháp generic trực tiếp của TypeScript**. TypeScript không có hỗ trợ trực tiếp đầy đủ cho các tham số kiểu bậc cao `F<_>` như một số ngôn ngữ FP; mỗi `Option`, `Result` hoặc `Array` có thể cung cấp hàm `map` riêng. Các thư viện FP có thể mô phỏng abstraction tổng quát này bằng cơ chế kiểu riêng.

Một Functor theo nghĩa lập trình hàm bao gồm:

1. Một cấu trúc/ngữ cảnh kiểu `F` mà ta có thể nói đến `F<A>` và `F<B>`.
2. Một phép `map` đưa hàm `A → B` thành phép biến đổi `F<A> → F<B>`.
3. Hai quy luật **đồng nhất** và **hợp thành**, bảo đảm phép `map` giữ ý nghĩa cấu trúc theo định nghĩa tương đương đã chọn.

**Quan trọng:** Chỉ có phương thức tên `map` hoặc chữ ký phù hợp vẫn chưa đủ chứng minh cấu trúc là Functor hợp luật.

### 2.1. Những gì `map` giữ và những gì `map` đổi

Từ `F<A>` sang `F<B>`:

- **Đổi:** kiểu và giá trị bên trong có thể chuyển từ `A` sang `B`, ví dụ `string` thành `number`.
- **Giữ:** bản chất ngữ cảnh `F`, ví dụ `Option` vẫn là `Option`, `Result` vẫn là `Result`, danh sách vẫn là danh sách.
- **Giữ theo hợp đồng cụ thể:** với `Option` giữ trạng thái có/không; với `Result` giữ nhánh lỗi; với danh sách thông thường giữ số lượng và vị trí phần tử.

“Giữ ngữ cảnh” không có nghĩa phải trả về **cùng tham chiếu đối tượng**. Một mảng mới có cùng nội dung vẫn có thể tương đương theo các quy luật về danh sách.

## 3. `Option`: chỉ biến đổi khi có giá trị

`Option<A>` mô hình hóa dữ liệu **có thể vắng mặt** bằng hai khả năng được đặt tên rõ ràng:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> => ({
  tag: "some",
  value,
});

const none: Option<never> = { tag: "none" };
```

`Option<string>` có thể chứa `some("An")` hoặc `none`. Nếu lấy dữ liệu từ cơ sở dữ liệu mà không tìm thấy tên, `none` giúp phân biệt trường hợp đó với chuỗi rỗng có thật.

### 3.1. Cách làm thủ công dẫn đến lặp mã

Không có thao tác tổng quát, mọi phép biến đổi đều cần kiểm tra trước:

```ts
function normalizeOptionalName(
  input: Option<string>,
): Option<string> {
  return input.tag === "some"
    ? some(normalizeName(input.value))
    : none;
}

function lengthOfOptionalName(
  input: Option<string>,
): Option<number> {
  return input.tag === "some"
    ? some(input.value.length)
    : none;
}
```

Hai hàm khác nhau về **phép tính trên giá trị**, nhưng giống hệt nhau về việc “nếu `some` thì tính; nếu `none` thì giữ nguyên”. Có thể trích quy tắc xử lý ngữ cảnh thành một hàm bậc cao.

### 3.2. Triển khai `mapOption`

```ts
function mapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B,
): Option<B> {
  return input.tag === "some"
    ? some(transform(input.value))
    : none;
}

const nameA: Option<string> = some("  Nguyễn   An  ");
const nameB: Option<string> = none;

mapOption(nameA, normalizeName);
// { tag: "some", value: "Nguyễn An" }

mapOption(nameB, normalizeName);
// { tag: "none" }

mapOption(nameA, (name) => name.length);
// { tag: "some", value: 15 } vì tính trên chuỗi chưa chuẩn hóa
```

`mapOption` không quan tâm `transform` đang chuẩn hóa chuỗi, tính độ dài hay dựng object. Nó chỉ đảm bảo:

- Với `some(x)`, áp dụng `transform(x)` đúng một lần rồi trả `some(result)`.
- Với `none`, trả `none` và **không gọi** `transform`.
- Không tự quyết định việc thiếu dữ liệu là lỗi nghiệp vụ: `none` đơn thuần biểu diễn sự vắng mặt.

Ví dụ tính độ dài sau khi chuẩn hóa:

```ts
const formattedLength = mapOption(
  mapOption(nameA, normalizeName),
  (name) => name.length,
);
// { tag: "some", value: 9 }
```

Ở đây, phép `map` thứ nhất giữ ngữ cảnh `Option` và biến chuỗi đầu vào thành chuỗi chuẩn hóa; phép `map` thứ hai giữ `Option` nhưng chuyển kiểu giá trị trong nó từ `string` sang `number`.

**Lưu ý về TypeScript:** `Readonly` chủ yếu hạn chế phép gán khi kiểm tra kiểu; nó không tự đóng băng object ở runtime. Nếu `transform` nhận object và sửa object đầu vào, API không thể đảm bảo tính thuần chỉ bằng cách đặt tên là `map`.

### 3.3. Từ `null`/`undefined` sang `Option`

Một helper thường dùng khi nhận dữ liệu từ API:

```ts
function fromNullable<A>(
  value: A | null | undefined,
): Option<A> {
  return value == null ? none : some(value);
}

const rawName: string | null = null;

const normalized = mapOption(
  fromNullable<string>(rawName),
  normalizeName,
);
// { tag: "none" }
```

Điều này làm trạng thái thiếu dữ liệu trở thành một biến thể rõ ràng trong kiểu. Nếu một chuỗi rỗng cần được coi là “không có tên”, đó là **quy tắc xác thực riêng**; `fromNullable` không tự quyết định như vậy.

## 4. `Result`: biến đổi giá trị thành công và giữ đường lỗi

`Option` chỉ biết có hay không. Nếu muốn giữ **nguyên nhân thất bại**, ta thường dùng `Result` (còn có tên `Either` ở một số thư viện):

```ts
type Result<A, E> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

const ok = <A, E = string>(value: A): Result<A, E> => ({
  tag: "ok",
  value,
});

const err = <E, A = never>(error: E): Result<A, E> => ({
  tag: "err",
  error,
});

function mapResult<A, B, E>(
  input: Result<A, E>,
  transform: (value: A) => B,
): Result<B, E> {
  return input.tag === "ok"
    ? ok<B, E>(transform(input.value))
    : input;
}
```

`mapResult` cố ý chỉ gọi `transform` trên nhánh `ok`. Nếu đầu vào là `err(error)`, lỗi được giữ nguyên mà không có phép biến đổi giả tạo nào.

```ts
type Customer = Readonly<{
  id: string;
  name: string;
}>;

const customer: Result<Customer, string> = ok({
  id: "c-01",
  name: "  Nguyễn   An  ",
});

const missing: Result<Customer, string> = err(
  "Không tìm thấy khách hàng",
);

const displayName = (c: Customer): string =>
  normalizeName(c.name);

mapResult(customer, displayName);
// { tag: "ok", value: "Nguyễn An" }

mapResult(missing, displayName);
// { tag: "err", error: "Không tìm thấy khách hàng" }
```

Như vậy, **đường thành công** dùng chung được những hàm thuần đã có, còn **đường thất bại** giữ ngữ nghĩa của `Result`.

### 4.1. `map` không tự biến exception thành `err`

Xét một callback ném ngoại lệ:

```ts
const unsafeParse = (text: string): number =>
  JSON.parse(text) as number;

// mapResult(ok("không phải JSON"), unsafeParse);
// Vẫn ném SyntaxError, không tự đổi thành err(...).
```

`mapResult` đã định nghĩa ở trên không `try/catch`, do đó exception có thể thoát ra. Muốn xử lý lỗi bằng `Result`, ranh giới chuyển đổi phải **bắt ngoại lệ và trả `err` một cách tường minh**:

```ts
function parseJson(text: string): Result<unknown, string> {
  try {
    return ok(JSON.parse(text));
  } catch {
    return err("JSON không hợp lệ");
  }
}
```

Phân biệt “thất bại được biểu diễn bằng giá trị `err`” với “ngoại lệ runtime” là điều quan trọng khi thiết kế API. Kiểu `Result` không tự bảo đảm mọi callback hay I/O đều an toàn.

## 5. Danh sách: cùng một hàm áp dụng cho nhiều giá trị

Ở ngữ cảnh danh sách, `map` diễn giải “biến đổi **từng phần tử** theo cùng một quy tắc, giữ thứ tự và số lượng phần tử”:

```ts
const names = [" An ", "  Bình", "Chi  "];

const cleaned = names.map(normalizeName);
// ["An", "Bình", "Chi"]

const lengths = cleaned.map((name) => name.length);
// [2, 4, 3]
```

Khác `Option` và `Result`, danh sách không chọn một nhánh duy nhất. Hàm biến đổi được áp dụng cho từng phần tử; `Array.map` trả một mảng mới.

| Ngữ cảnh | Khi nào gọi hàm biến đổi? | Trường hợp không có giá trị | Ý nghĩa của kết quả |
| --- | --- | --- | --- |
| `Option<A>` | Khi là `some` | `none` | Vẫn là `Option<B>` |
| `Result<A, E>` | Khi là `ok` | `err` | Vẫn giữ kiểu lỗi `E` |
| `A[]` | Với mỗi phần tử thực sự được duyệt | Mảng rỗng | Vẫn là danh sách `B[]` |

Trong JavaScript, mảng **thưa** (*sparse array*) có vị trí trống; `Array.map` giữ các lỗ thay vì gọi callback cho mọi chỉ số. Vì vậy, khi giải thích luật Functor cho danh sách, ta thường xét **danh sách giá trị thông thường** và callback thuần. Các chi tiết `Proxy`, getter và mutation lúc duyệt cần được xử lý theo ngữ nghĩa JavaScript cụ thể.

### 5.1. `map` không phải `filter` hay `reduce`

- `map`: thay đổi nội dung phần tử theo hàm, **giữ ngữ cảnh danh sách và vị trí**.
- `filter`: chọn phần tử thỏa điều kiện, có thể **đổi số lượng phần tử**.
- `reduce`/`fold`: kết hợp nhiều phần tử thành một giá trị tích lũy, có thể **bỏ hẳn lớp danh sách**.
- `forEach`: duyệt để thực hiện một hành động và trả `undefined`, thường dùng tại ranh giới hiệu ứng; không phải `map` biến đổi dữ liệu.

```ts
const source = [1, 2, 3, 4];

source.map((n) => n * 2);          // [2, 4, 6, 8]
source.filter((n) => n % 2 === 0); // [2, 4]
source.reduce((sum, n) => sum + n, 0); // 10
```

Đặt đúng tên phép toán giúp các luật được áp dụng đúng phạm vi. Không nên đòi `filter` giữ số lượng phần tử như `map`.

## 6. Tác vụ bất đồng bộ: biến đổi kết quả trong tương lai

Với tác vụ bất đồng bộ, điều muốn biến đổi có thể **chưa sẵn sàng**. Một phép `map` dành cho một ngữ cảnh kết quả tương lai sẽ mô tả cách xử lý giá trị khi nó xuất hiện.

Trong JavaScript, `Promise.then` có thể thực hiện kiểu biến đổi này:

```ts
const pendingName: Promise<string> =
  Promise.resolve("  Nguyễn   An ");

const normalizedName: Promise<string> =
  pendingName.then(normalizeName);

// Khi Promise hoàn tất: normalizedName nhận "Nguyễn An".
```

Nếu Promise bị từ chối (*rejected*), callback thành công không được gọi và Promise kết quả vẫn từ chối, trừ khi có logic xử lý lỗi ở nơi khác. Tuy nhiên, cần hiểu chính xác những khác biệt sau.

### 6.1. Promise không tự động là lazy

```ts
const request = fetch("/api/profile");
// Lời gọi fetch thường bắt đầu tác vụ tại thời điểm dòng này chạy.

// await request chỉ chờ kết quả, không phải thao tác khởi tạo fetch.
```

`Promise` mô tả kết quả bất đồng bộ; nó không tự bảo đảm **trì hoãn việc bắt đầu công việc**. `then` đăng ký biến đổi kết quả, và callback được lên lịch khi Promise đã hoàn tất thích hợp.

Nếu muốn mô tả **công việc chưa bắt đầu** theo phong cách lazy, có thể sử dụng một **factory**:

```ts
type Task<A> = () => Promise<A>;

const loadProfileName: Task<string> = async () => {
  const response = await fetch("/api/profile");
  if (!response.ok) throw new Error("Không tải được hồ sơ");
  const profile = (await response.json()) as { name: string };
  return profile.name;
};

function mapTask<A, B>(
  task: Task<A>,
  transform: (value: A) => B,
): Task<B> {
  return () => task().then(transform);
}

const loadNormalizedName = mapTask(
  loadProfileName,
  normalizeName,
);

// Đến đây chưa gọi loadProfileName, nên chưa bắt đầu fetch.
// const name = await loadNormalizedName();  // Gọi mới bắt đầu tác vụ.
```

`Task<A>` trong ví dụ là một hàm **tạo tác vụ mỗi khi được gọi**, không phải kiểu Promise đang chạy. Khi gọi `loadNormalizedName()` hai lần, có thể tạo hai yêu cầu khác nhau. Nếu cần kết quả dùng chung, phải bổ sung quy định về memoization, cache hoặc hủy tác vụ.

### 6.2. Cẩn trọng với `then` và giá trị lồng ngữ cảnh

Trong JavaScript, `Promise.then` có hành vi **hấp thụ/đồng hóa Promise hoặc thenable** mà callback trả về. Vì vậy:

```ts
const nested = Promise.resolve(2).then((n) =>
  Promise.resolve(n * 10),
);

// Kiểu thực tế là Promise<number>, không phải Promise<Promise<number>>.
```

Khi callback trả Promise, `then` vừa biến đổi vừa thực hiện cơ chế *flattening* theo đặc tả Promise. Ở mô hình Functor thuần mang tính khái niệm, `map` dành cho hàm `A → B` chỉ được mong đợi tạo `F<B>`. Vì vậy, đừng coi `then` luôn là một hiện thực máy móc của `map` cho mọi kiểu hàm đầu vào; phải xét **ngữ nghĩa Promise và loại callback**.

Ngoài ra, lỗi do callback ném sẽ làm Promise kết quả bị từ chối, khác với `mapResult` thuần ở mục trước. Dùng `Promise` và Functor cần giữ rõ ranh giới thực thi I/O, xử lý lỗi và thời điểm đánh giá.

## 7. Hai quy luật Functor: vì sao một `map` đáng tin cậy?

Nếu một cấu trúc có `map`, làm sao ta biết phép toán ấy thực sự **giữ ý nghĩa ngữ cảnh**?

Hai quy luật cơ bản trả lời câu hỏi này.

### 7.1. Luật đồng nhất (identity)

Gọi `id` là hàm trả nguyên đối số:

```text
id(x) = x

map(id, fa) ≈ fa
```

Khi biến đổi bên trong bằng phép **không làm gì cả**, ý nghĩa của giá trị trong ngữ cảnh phải không thay đổi.

```ts
const id = <A>(value: A): A => value;

mapOption(some(8), id); // some(8), xét theo nội dung
mapOption(none, id);    // none

[1, 2, 3].map(id);      // [1, 2, 3]
```

Ký hiệu `≈` nói về **tương đương ngữ nghĩa phù hợp**, không nhất thiết là phép so sánh `===` cho object. Ví dụ:

```ts
const numbers = [1, 2, 3];
const sameValues = numbers.map(id);

numbers === sameValues; // false: tham chiếu tới hai mảng khác nhau.
```

Hai mảng vẫn có cùng nội dung và thứ tự; đó là điều luật danh sách quan tâm.

### 7.2. Luật hợp thành (composition)

Với hai hàm thuần:

```text
f : A → B
g : B → C

map(g, map(f, fa)) ≈ map(x => g(f(x)), fa)
```

Áp dụng hai lần `map` hay hợp thành hai hàm trước rồi `map` một lần phải mang cùng ý nghĩa.

```ts
const trim = (s: string): string => s.trim();
const length = (s: string): number => s.length;

const input = some("  Lan  ");

const separate = mapOption(
  mapOption(input, trim),
  length,
); // some(3)

const composed = mapOption(
  input,
  (s) => length(trim(s)),
); // some(3)
```

Luật composition giải thích vì sao ta có thể **ghép các phép biến đổi nhỏ** thành bước lớn hơn mà không đổi kết quả quan sát được khi các điều kiện luật được thỏa. Nó không đảm bảo việc ghép bước luôn tối ưu hiệu năng trong mọi cấu trúc.

### 7.3. Phản ví dụ: có tên `map` vẫn có thể sai luật

```ts
function reversedMap<A, B>(
  values: readonly A[],
  f: (value: A) => B,
): B[] {
  return values.map(f).reverse();
}

reversedMap([1, 2, 3], id); // [3, 2, 1]
```

Dù chữ ký `(A → B) → A[] → B[]` trông hợp lý, `reversedMap` vi phạm luật identity của Functor danh sách. Một phép biến đổi “map rồi đảo” có thể hữu ích nếu được **đặt tên đúng**, nhưng không nên quảng bá nó là `map` hợp luật tiêu chuẩn.

### 7.4. Luật phụ thuộc vào tính thuần và cách quan sát

Trong JavaScript, callback có thể thay đổi trạng thái ngoài:

```ts
const events: string[] = [];

const f = (n: number): number => {
  events.push("f:" + n);
  return n + 1;
};

const g = (n: number): number => {
  events.push("g:" + n);
  return n * 2;
};

// Trường hợp 1:
[1, 2].map(f).map(g);
// Nhật ký: f:1, f:2, g:2, g:3.

// Trường hợp 2, nếu xóa nhật ký và gọi lại:
[1, 2].map((n) => g(f(n)));
// Nhật ký: f:1, g:2, f:2, g:3.
```

Giá trị đầu ra trong cả hai trường hợp là `[4, 6]`, nhưng thứ tự side effect khác nhau. Vì thế phép thay thế dựa trên Functor laws cần mô hình **hàm thuần** hoặc một ngữ nghĩa tương đương đủ mạnh để xử lý các hiệu ứng được phép.

## 8. Vì sao cần phân biệt `map` và `flatMap`?

`map` có kiểu ý tưởng:

```text
map : (A → B) → F<A> → F<B>
```

Nếu chính hàm biến đổi lại trả ra ngữ cảnh `F<B>`, kết quả của `map` là **ngữ cảnh lồng nhau**:

```text
f : A → F<B>

map(f, fa) : F<F<B>>
```

Ví dụ tìm khách hàng rồi tìm mã thành phố (cả hai phép có thể không có dữ liệu):

```ts
type Person = Readonly<{
  name: string;
  cityCode?: string;
}>;

const findCityCode = (person: Person): Option<string> =>
  fromNullable(person.cityCode);

const maybePerson: Option<Person> = some({
  name: "An",
  cityCode: "HCM",
});

const nested: Option<Option<string>> =
  mapOption(maybePerson, findCityCode);

// some(some("HCM"))
```

Nếu muốn chuỗi phép tính “thất bại ở bước nào thì dừng ở bước đó”, ta cần `flatMap`:

```ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>,
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none;
}

const cityCode: Option<string> =
  flatMapOption(maybePerson, findCityCode);

// some("HCM")
```

Điểm khác nhau:

| Phép toán | Hàm truyền vào | Kết quả với `Option<A>` | Mục tiêu |
| --- | --- | --- | --- |
| `mapOption` | `A → B` | `Option<B>` | Biến đổi giá trị bên trong |
| `mapOption` với hàm `A → Option<B>` | `A → Option<B>` | `Option<Option<B>>` | Giữ lớp ngữ cảnh lồng nhau |
| `flatMapOption` | `A → Option<B>` | `Option<B>` | Nối bước có thể không có kết quả |

Ví dụ xử lý chuỗi tác vụ phụ thuộc lẫn nhau có thể cần `flatMap`; đây là một bước hướng tới tư duy **Monad**. Functor là ý tưởng cơ sở: **biến đổi phần giá trị mà không tự quyết định thay đổi ngữ cảnh**. Monad bổ sung quy luật để nối những phép tính đã mang ngữ cảnh.

Đừng áp dụng `flatMap` chỉ vì tên nghe “mạnh hơn”: nếu chỉ cần chỉnh tên, tính độ dài hoặc định dạng một giá trị đã có, `map` diễn đạt đúng mục đích và đơn giản hơn.

## 9. Tình huống thực tế: xử lý dữ liệu khách hàng qua nhiều ranh giới

Giả sử API trả về JSON cần kiểm tra cấu trúc trước khi hiển thị. Ta tách ba việc:

1. **Đọc JSON** tại ranh giới hệ thống: có thể phát sinh I/O và ngoại lệ.
2. **Kiểm tra dữ liệu đầu vào**: thành công trả `ok(Customer)`, thất bại trả `err`.
3. **Biến đổi dữ liệu hợp lệ để hiển thị**: dùng `mapResult` với hàm thuần `Customer → CustomerView`.

```ts
type CustomerView = Readonly<{
  id: string;
  displayName: string;
}>;

function validateCustomer(raw: unknown): Result<Customer, string> {
  if (typeof raw !== "object" || raw === null) {
    return err("Dữ liệu khách hàng phải là object");
  }

  const record = raw as Record<string, unknown>;

  if (
    typeof record.id !== "string" ||
    typeof record.name !== "string"
  ) {
    return err("Thiếu id hoặc name hợp lệ");
  }

  return ok({
    id: record.id,
    name: record.name,
  });
}

function toCustomerView(c: Customer): CustomerView {
  return {
    id: c.id,
    displayName: normalizeName(c.name),
  };
}

function formatCustomer(
  raw: unknown,
): Result<CustomerView, string> {
  return mapResult(validateCustomer(raw), toCustomerView);
}

formatCustomer({ id: "c-01", name: "  Nguyễn  An " });
// { tag: "ok", value: { id: "c-01", displayName: "Nguyễn An" } }

formatCustomer({ id: 42, name: "An" });
// { tag: "err", error: "Thiếu id hoặc name hợp lệ" }
```

Điểm mạnh của cách viết này nằm ở **phân chia trách nhiệm**: `validateCustomer` tạo ngữ cảnh thành công/lỗi; `toCustomerView` chỉ xử lý dữ liệu đã hợp lệ; `mapResult` quản lý việc có được phép chạy phép biến đổi hay không.

Nếu hệ thống cần lấy dữ liệu từ mạng, lời gọi `fetch` và `response.json()` nằm ngoài phần lõi thuần, còn phép kiểm tra và định dạng có thể được kiểm thử mà không cần mạng. Đây là cách suy luận về **ranh giới tác dụng phụ** trong FP.

### 9.1. Giữ ngữ cảnh đến khi buộc phải ra quyết định

Khi nhận `Result<CustomerView, string>`, tầng giao diện có thể xử lý đầy đủ hai nhánh:

```ts
function renderCustomer(
  result: Result<CustomerView, string>,
): string {
  return result.tag === "ok"
    ? "Khách hàng: " + result.value.displayName
    : "Không thể hiển thị: " + result.error;
}
```

Thay vì biến `err` thành một tên giả như `"Unknown"` quá sớm, giữ ngữ cảnh lỗi giúp tầng gọi quyết định đúng cách thông báo, ghi log hoặc yêu cầu người dùng nhập lại.

## 10. Hiệu năng, tính lười và đánh đổi thiết kế

Functor là một **hợp đồng biến đổi**, không mặc định một chiến lược thực thi duy nhất:

| Kiểu/ngữ cảnh | Biến đổi thường diễn ra khi nào? | Đánh đổi đáng chú ý |
| --- | --- | --- |
| `Option` trong các hàm ở trên | Ngay khi gọi `mapOption` với `some` | Ít overhead; chỉ một nhánh |
| `Result` trong các hàm ở trên | Ngay khi gọi `mapResult` với `ok` | Giữ lỗi có cấu trúc; callback có thể tự ném ngoại lệ |
| `Array.map` | Duyệt ngay để tạo mảng kết quả | Có thể cấp phát mảng trung gian và chạy tất cả callback |
| `Promise.then` | Callback chạy khi Promise hoàn tất phù hợp | Tác vụ gốc có thể đã bắt đầu; xử lý lỗi và flattening theo Promise |
| `mapTask` trên `Task<A>` | Khi gọi hàm Task mới | Tạo lại tác vụ mỗi lần nếu không có cache |

Nếu cần lấy vài kết quả đầu của nguồn rất lớn, có thể chọn một abstraction dựa trên iterator/generator hoặc stream hỗ trợ phép `map` **lười**. Khi đó việc tạo phép biến đổi không nhất thiết tiêu thụ nguồn ngay. Ngược lại, với danh sách nhỏ, `Array.map` eager có thể đơn giản và dễ đọc hơn.

**Tính lười không bảo đảm tính thuần.** Callback chỉ được gọi muộn vẫn có thể đọc đồng hồ, sửa biến ngoài hoặc gửi HTTP. **Tính bất biến không bảo đảm hiệu năng tốt.** Một pipeline nhiều lần `map` có thể tạo nhiều mảng trung gian; có thể hợp nhất các bước nếu điều kiện hợp thành và tính thuần được đáp ứng, rồi đo đạc khi hiệu năng thực sự quan trọng.

Trong thiết kế, đặt tên rõ API đang làm gì: `map` biến đổi giá trị, `flatMap` nối phép tính có ngữ cảnh, `filter` chọn phần tử, `tap`/`forEach` biểu thị việc quan sát hoặc thực hiện hiệu ứng. Những tên này giúp người đọc dự đoán hành vi và biết quy luật nào áp dụng được.

## 11. Các hiểu nhầm thường gặp

1. **“Functor là một chiếc hộp vật lý.”** Không hẳn. “Hộp” là phép ẩn dụ; ngữ cảnh có thể là tùy chọn, lỗi, danh sách, cấu trúc cây hoặc mô tả phép tính.
2. **“Có phương thức `map` thì chắc chắn là Functor.”** Sai. Phải thỏa luật identity và composition theo ngữ nghĩa thích hợp.
3. **“`map` tự xử lý mọi lỗi.”** Sai. `mapResult` giữ nhánh `err`, nhưng callback ném exception vẫn có thể làm cả lời gọi ném lỗi.
4. **“`map` làm mất ngữ cảnh.”** Sai đối với một Functor hợp luật. `Option<A>` sau khi map vẫn là `Option<B>`; để bỏ lớp ngữ cảnh cần thao tác khác.
5. **“`map` và `flatMap` giống nhau.”** Sai. Khi hàm trả ngữ cảnh, `map` có thể cho hai lớp lồng nhau; `flatMap` nối các phép tính theo luật khác.
6. **“`map` luôn lazy.”** Sai. `Array.map` của JavaScript thường eager; thời điểm thực thi tùy ngữ cảnh.
7. **“Không có tác dụng phụ chỉ vì dùng hàm bậc cao.”** Sai. Callback có thể ghi log, sửa object hoặc gọi API; thay đổi cách hợp thành lúc đó có thể thay đổi thứ tự hiệu ứng.
8. **“Tương đương theo luật nghĩa là `===`.”** Sai. Hai mảng có cùng nội dung thường có tham chiếu khác nhau; luật xét ý nghĩa logic của cấu trúc.

## 12. Bài tập tự kiểm tra

**Bài 1 — Phân tích ngữ cảnh.** Với các giá trị `some(3)`, `err("Lỗi")` và `[1, 2, 3]`, hãy cho biết điều gì giữ nguyên và điều gì biến đổi khi dùng `map` với hàm `n => n * 2`.

**Bài 2 — Viết `map`.** Hoàn thiện hàm `mapOption` chỉ bằng kiểm tra `tag`. Thử trên `some(" An ")` và `none` với hàm `normalizeName`. Giải thích tại sao callback không được gọi trên `none`.

**Bài 3 — Luật Functor.** Viết hai phương trình identity và composition. Với `some(5)`, `f(n) = n + 1` và `g(n) = n * 3`, kiểm tra cả hai vế của luật composition.

**Bài 4 — Phản ví dụ.** Hàm `badMap` sau có hợp luật không?

```ts
const badMap = <A, B>(
  items: readonly A[],
  f: (value: A) => B,
): B[] => items.map(f).slice(1);
```

Hãy chỉ ra trường hợp đầu vào ngắn nhất làm luật identity thất bại.

**Bài 5 — Map hay flatMap?** Cho `findCityCode: Person → Option<string>` và `some(person): Option<Person>`. Kiểu của `mapOption(some(person), findCityCode)` là gì? Vì sao dùng `flatMapOption` có thể hữu ích hơn trong một pipeline tra cứu tiếp theo?

**Bài 6 — Tác dụng phụ.** Vì sao `arr.map(f).map(g)` và `arr.map(x => g(f(x)))` có thể trả cùng mảng nhưng không tương đương khi `f`, `g` cùng viết log? Liên hệ câu trả lời với quy luật composition.

**Bài 7 — Async và lazy.** Trong ví dụ `Task<A>`, thời điểm nào `fetch` bắt đầu chạy? Vì sao chỉ sử dụng `Promise.then` không bảo đảm việc gọi API được trì hoãn?

### Gợi ý đáp án

- **Bài 1:** `some(3) → some(6)`; `err("Lỗi")` giữ nguyên; `[1, 2, 3] → [2, 4, 6]`. Các cấu trúc `Option`/`Result`/danh sách vẫn giữ ý nghĩa tương ứng.
- **Bài 2:** Nếu `tag === "some"`, áp dụng hàm rồi bọc bằng `some`; nếu `none`, trả `none` mà không chạy callback.
- **Bài 3:** `map(id, fa) ≈ fa`; `map(g, map(f, fa)) ≈ map(g ∘ f, fa)`. Với `5`, cả hai vế cho `some(18)`.
- **Bài 4:** `[1]` với `id` cho `[]`, khác `[1]`; identity sai.
- **Bài 5:** Kết quả là `Option<Option<string>>`; `flatMapOption` trả `Option<string>` và nối trực tiếp bước có thể vắng dữ liệu.
- **Bài 6:** Bản hai lượt chạy toàn bộ `f` trước rồi mới toàn bộ `g`; bản hợp thành có thể xen kẽ `f` và `g` theo từng phần tử. Side effect làm điều kiện áp dụng phép thay thế không còn phù hợp.
- **Bài 7:** `fetch` trong factory chỉ chạy khi consumer gọi Task. Với một Promise được tạo từ `fetch` trước đó, yêu cầu đã được bắt đầu tại thời điểm gọi `fetch`.

## Kết luận

**Bài toán Functor giải quyết là biến đổi giá trị đang nằm trong một ngữ cảnh mà vẫn giữ ngữ nghĩa của ngữ cảnh ấy.** Hàm thuần `A → B` có thể được nâng bằng `map` thành phép `F<A> → F<B>`: `Option` chỉ biến đổi khi có giá trị, `Result` chỉ biến đổi khi thành công, còn danh sách biến đổi từng phần tử. Hai luật identity và composition tạo cơ sở để dùng `map` an toàn, hợp thành các phép biến đổi nhỏ và refactor có kiểm soát. Khi xây phần mềm thực tế, cần đồng thời xét tác dụng phụ, lỗi, dữ liệu bất biến và chiến lược đánh giá của từng API, thay vì chỉ nhìn tên `map`.
