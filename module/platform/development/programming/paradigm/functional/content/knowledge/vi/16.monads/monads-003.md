# Đưa giá trị vào ngữ cảnh và tránh tạo lớp bọc thừa

Trong lập trình hàm, ta không phải lúc nào cũng có một giá trị `A` để đưa trực tiếp vào hàm `f: A → B`. Có khi giá trị chỉ **có thể tồn tại**, có khi một phép tính **có thể thất bại**, có khi ta làm việc với **nhiều lựa chọn**, hoặc một công việc **chưa được thực thi**. Ta nói giá trị đang nằm trong một **ngữ cảnh**: `Option<A>`, `Result<A>`, `Array<A>`, `Task<A>`, v.v.

`map` giúp biến đổi một giá trị *bên trong* ngữ cảnh. Tuy nhiên, nhiều thao tác quan trọng tự chúng **trả lại một giá trị có ngữ cảnh**. Nếu cứ dùng `map` để nối những thao tác ấy, ta sẽ nhanh chóng tạo các kiểu lồng nhau như `Option<Option<User>>` hoặc `Result<Result<Quote>>`. Đó không chỉ là vấn đề cú pháp: kiểu lồng thường biểu thị **hai tầng ý nghĩa khác nhau**, trong khi điều ta cần chỉ là **một chuỗi tính toán giữ nguyên một ngữ cảnh duy nhất**.

**Monad** cung cấp hai ý tưởng cốt lõi để tổ chức trường hợp này:

- **Đưa một giá trị thông thường vào ngữ cảnh** bằng `of`, `pure` hoặc `return` tùy thư viện/ngôn ngữ.
- **Nối một phép tính trả về ngữ cảnh với phép tính tiếp theo** bằng `flatMap` hoặc `bind`, thay vì tạo thêm tầng bọc không cần thiết.

Bài học thuộc phần **Monad** của module **FUNCTIONAL_PROGRAMMING**, tập trung vào hành vi của `of`/`flatMap`/`join`, quan hệ với `map` và `Applicative`, các ví dụ TypeScript và những giới hạn thực tế khi xử lý tác dụng phụ.

Sau bài học, bạn có thể:

1. Giải thích các kiểu `A`, `F<A>`, `F<F<A>>` và vì sao không nên nhầm chúng.
2. Phân biệt `map` với `flatMap` qua kiểu của hàm biến đổi.
3. Dùng `of` và `flatMap` để viết pipeline cho `Option`, `Result`, mảng và `Task`.
4. Hiểu `join` chỉ loại bỏ **một tầng cùng loại ngữ cảnh**, không tùy tiện bỏ mọi lớp bọc.
5. Kiểm tra ba quy luật Monad để suy luận về tái cấu trúc chương trình.
6. Nhận diện nơi cần giữ tác dụng phụ, lỗi, thứ tự đánh giá và sự phụ thuộc dữ liệu rõ ràng.

## 1. “Đưa giá trị vào ngữ cảnh” nghĩa là gì?

Gọi `F` là một kiểu ngữ cảnh. Ký hiệu `F<A>` chỉ giá trị thuộc kiểu `A` được biểu diễn hoặc được tính **theo quy tắc của `F`**:

| Ngữ cảnh `F` | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `Option` | `Some(5)` hoặc `None` | Có giá trị hoặc không có |
| `Result` | `Ok(5)` hoặc `Err("...")` | Thành công hoặc lỗi |
| `Array` | `[5, 7, 9]` | Không, một hoặc nhiều lựa chọn |
| `Task` | `() => Promise.resolve(5)` | Công việc có thể tạo giá trị khi được chạy |

Một phép toán thường được gọi là `of` hoặc `pure` có kiểu khái niệm:

\[
\operatorname{of}: A\rightarrow F<A>
\]

Ta có thể hiểu nó như việc **đặt một giá trị sẵn có vào cách biểu diễn của ngữ cảnh**. Ví dụ:

~~~ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none = <A>(): Option<A> =>
  ({ tag: "none" });

const ofOption = <A>(value: A): Option<A> =>
  some(value);

const ordinary = 12;
const wrapped = ofOption(ordinary);

console.assert(wrapped.tag === "some");
~~~

Ở đây `ofOption(12)` biểu thị `Some(12)`; nó **không** chạy phép tính có tác dụng phụ nào. Trong ví dụ khác, `ofList(12)` có thể là `[12]`; `ofTask(12)` có thể là một hàm chưa chạy, khi được gọi sẽ trả Promise thành công với `12`. Cùng tên khái niệm nhưng mỗi ngữ cảnh có **cách tạo giá trị** riêng.

### `of` không giống kiểm tra dữ liệu

Gọi `ofOption(value)` không tự xác nhận giá trị hợp lệ, không đọc cơ sở dữ liệu và không chứng minh giá trị tồn tại ngoài đời thực. Nó chỉ đưa **giá trị đã có** vào `Some`:

~~~ts
const one = ofOption(1);           // Some(1)
const missing = none<number>();    // None
const stillPresent = ofOption(undefined); // Some(undefined)

console.assert(one.tag === "some");
console.assert(missing.tag === "none");
console.assert(stillPresent.tag === "some");
~~~

Trong ví dụ này, `Some(undefined)` **khác** `None`. Nếu muốn coi `undefined` hoặc `null` là vắng mặt, phải có **phép chuyển đổi** với quy tắc rõ ràng; bản thân `of` không quyết định điều đó.

Trong Haskell, `return` là một tên khác của phép đưa giá trị vào Monad. **Nó không có nghĩa “thoát khỏi hàm” như từ khóa `return` của JavaScript/TypeScript.** Ở bài này, ta ưu tiên tên `of` để tránh nhầm lẫn.

## 2. map: biến đổi giá trị nhưng giữ nguyên lớp bọc

Với một ngữ cảnh `F<A>` và hàm thông thường `f: A → B`, `map` tạo ra `F<B>`:

\[
\operatorname{map} : F<A> \rightarrow (A\rightarrow B)\rightarrow F<B>
\]

Đây là thao tác đặc trưng của **Functor**. Với `Option`:

~~~ts
function mapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B
): Option<B> {
  return input.tag === "some"
    ? some(transform(input.value))
    : none<B>();
}

const doubled = mapOption(some(6), (n) => n * 2);
const noResult = mapOption(none<number>(), (n) => n * 2);

console.assert(doubled.tag === "some" && doubled.value === 12);
console.assert(noResult.tag === "none");
~~~

Quy tắc được tách bạch:

- Nếu có `Some(a)`, callback `f(a)` được gọi và kết quả được bọc lại thành `Some(b)`.
- Nếu là `None`, callback không chạy và kết quả tiếp tục là `None`.

Khi callback trả **giá trị thông thường**, đây là điều ta cần. Nhưng điều gì xảy ra khi callback **tự trả `Option`**?

## 3. Khi map tạo ra hai lớp ngữ cảnh

Giả sử ta nhận mã người dùng dưới dạng chuỗi. Bước đầu tiên cố gắng chuyển nó thành ID hợp lệ; bước thứ hai tìm người dùng từ danh sách có sẵn. **Cả hai bước đều có thể không trả được giá trị**:

~~~ts
type User = Readonly<{
  id: number;
  displayName: string;
}>;

const users: readonly User[] = [
  { id: 1, displayName: "An" },
  { id: 2, displayName: "Bình" },
];

function parseUserId(raw: string): Option<number> {
  if (!/^[1-9]\d*$/.test(raw)) return none<number>();

  const id = Number(raw);
  return Number.isSafeInteger(id)
    ? some(id)
    : none<number>();
}

function findUserById(id: number): Option<User> {
  const user = users.find((candidate) => candidate.id === id);
  return user === undefined ? none<User>() : some(user);
}
~~~

Nếu chỉ dùng `mapOption`:

~~~ts
const id = parseUserId("2"); // Option<number>

const nested: Option<Option<User>> =
  mapOption(id, findUserById);

console.assert(nested.tag === "some");
if (nested.tag === "some") {
  console.assert(nested.value.tag === "some");
}
~~~

`mapOption` giữ nguyên lớp `Option` bên ngoài, trong khi `findUserById` trả thêm **một `Option<User>` bên trong**. Ta nhận `Option<Option<User>>`. Với chuỗi `"99"`, kết quả sẽ là `Some(None)`; với chuỗi không hợp lệ, kết quả sẽ là `None`.

Hai trường hợp ấy có thể mang ý nghĩa khác nhau nếu nghiệp vụ **cố tình cần hai cấp vắng mặt**. Nhưng ở đây yêu cầu chỉ là: “Nếu ID hợp lệ **và** tìm được người dùng thì trả người dùng; nếu không thì trả `None`”. Ta muốn:

\[
\operatorname{Option<User>}
\quad\text{thay vì}\quad
\operatorname{Option<Option<User>>}
\]

Đây chính là tình huống `flatMap` giải quyết. Ta không cần nhiều phép kiểm tra `tag` thủ công lặp lại ở từng bước.

## 4. flatMap: nối những phép tính cùng một ngữ cảnh

Phép `flatMap`, còn gọi `bind`, thường có kiểu:

\[
\operatorname{flatMap} :
F<A>\rightarrow(A\rightarrow F<B>)\rightarrow F<B>
\]

Sự khác biệt so với `map` nằm ở **kiểu của callback**:

| Thao tác | Callback nhận `A` | Kiểu đầu ra |
| --- | --- | --- |
| `map(fa, f)` | `f: A → B` | `F<B>` |
| `map(fa, g)` với `g: A → F<B>` | `g: A → F<B>` | `F<F<B>>` |
| `flatMap(fa, g)` | `g: A → F<B>` | `F<B>` |

Với `Option`, cách cài đặt rất ngắn:

~~~ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none<B>();
}

const found = flatMapOption(
  parseUserId("2"),
  findUserById
);

const notFound = flatMapOption(
  parseUserId("99"),
  findUserById
);

const invalid = flatMapOption(
  parseUserId("abc"),
  findUserById
);

console.assert(found.tag === "some");
console.assert(notFound.tag === "none");
console.assert(invalid.tag === "none");
~~~

Điểm đáng chú ý: `flatMapOption` **không tự bọc kết quả `next(value)` thêm một lần nữa**. Nó trả trực tiếp `Option<B>` mà `next` đã tạo.

Với `None`, `next` không được gọi. Với `Some(a)`, `next(a)` trả một `Option<B>` và ta dùng **chính kết quả đó**. Đây là cách `flatMap` giữ một **đường ống duy nhất có thể vắng mặt** thay vì tạo lớp `Option` lồng nhau ở mỗi bước.

### Nhiều bước phụ thuộc dữ liệu

Giả sử phải kiểm tra người dùng có tên đủ dài:

~~~ts
function requireLongName(user: User): Option<User> {
  return user.displayName.length >= 3
    ? some(user)
    : none<User>();
}

function findEligibleUser(rawId: string): Option<User> {
  return flatMapOption(
    flatMapOption(parseUserId(rawId), findUserById),
    requireLongName
  );
}

console.assert(findEligibleUser("2").tag === "some");
console.assert(findEligibleUser("1").tag === "none");
console.assert(findEligibleUser("abc").tag === "none");
~~~

Thứ tự là: **chuyển ID → tìm người dùng → kiểm tra tên**. Bước tiếp theo chỉ được thực thi khi bước trước đã cung cấp giá trị. Không cần dùng `!` để ép kiểu hay dựa vào biến toàn cục.

Ở đây `Option` chỉ nói “không có kết quả”; nó không lưu **lý do** bước nào thất bại. Nếu cần phân biệt “ID sai định dạng”, “không có người dùng” và “tên quá ngắn”, hãy cân nhắc `Result` ở phần sau.

## 5. join/flatten: nhìn rõ cơ chế “bỏ bọc một tầng”

Một cách hiểu khác của `flatMap` là kết hợp `map` với thao tác **gộp hai lớp ngữ cảnh cùng loại thành một**. Thao tác đó thường gọi là `join`, `flatten` hoặc `μ`:

\[
\operatorname{join}:F<F<A>>\rightarrow F<A>
\]

Với `Option`:

~~~ts
function flattenOption<A>(
  nested: Option<Option<A>>
): Option<A> {
  return nested.tag === "some"
    ? nested.value
    : none<A>();
}

console.assert(
  JSON.stringify(flattenOption(some(some(7)))) ===
  JSON.stringify(some(7))
);
console.assert(flattenOption(some(none<number>())).tag === "none");
console.assert(flattenOption(none<Option<number>>()).tag === "none");
~~~

Ta có thể xây dựng `flatMap` từ `map` và `flatten`:

\[
\operatorname{flatMap}(fa,f)
=\operatorname{join}(\operatorname{map}(fa,f))
\]

~~~ts
function flatMapViaJoin<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return flattenOption(mapOption(input, next));
}

const result = flatMapViaJoin(
  some(4),
  (n) => n > 0 ? some(n * 10) : none<number>()
);

console.assert(result.tag === "some" && result.value === 40);
~~~

Ngược lại, có thể định nghĩa `flattenOption(nested)` bằng `flatMapOption(nested, identity)`, trong đó `identity(x)=x`. Hai cách nói tương đương về cấu trúc:

~~~text
                  map(f)
Option<A> ───────────────────▶ Option<Option<B>>
      │                                  │
      │ flatMap(f)                       │ flatten
      ▼                                  ▼
  Option<B> ◀────────────────────── Option<B>
~~~

Sơ đồ cho thấy vì sao `flatMap` giữ **một cấp ngữ cảnh** khi callback trả về cùng loại `Option`.

### Không phải loại bọc nào cũng gộp được vào nhau

`join` không có nghĩa là “xóa một lớp generic bất kỳ”. Ví dụ:

- `Option<Option<User>>` có thể gộp bằng `flattenOption`.
- `Result<Result<User>>` có thể gộp bằng `flattenResult` của **cùng ngữ cảnh Result với quy tắc lỗi phù hợp**.
- `Option<Result<User>>` **không thể** đưa trực tiếp vào `flattenOption`, vì lớp bên trong là `Result` chứ không phải `Option`.
- `Task<Option<User>>` có thể là kiểu kết quả **hoàn toàn có chủ ý**: tác vụ chạy bất đồng bộ nhưng có thể không tìm thấy người dùng.

Hai lớp **khác loại** thường chứa hai chiều ý nghĩa khác nhau. Không được “làm phẳng” bằng cách âm thầm xóa thông tin lỗi, sự vắng mặt hoặc khả năng có hiệu ứng.

## 6. of và flatMap có quan hệ như thế nào?

Một Monad thường được mô tả qua hai phép:

\[
\begin{aligned}
\operatorname{of} &: A\rightarrow F<A> \\
\operatorname{flatMap} &: F<A>\rightarrow(A\rightarrow F<B>)\rightarrow F<B>
\end{aligned}
\]

`of` tạo một phép tính trong ngữ cảnh nhưng không thêm thất bại hay lựa chọn bất thường. `flatMap` cho phép nối một bước trả ngữ cảnh với bước tiếp theo.

Nhờ hai phép này, có thể xây dựng `map` theo công thức:

\[
\operatorname{map}(fa,f)
=\operatorname{flatMap}(fa,\lambda a.\operatorname{of}(f(a)))
\]

~~~ts
function mapOptionViaFlatMap<A, B>(
  input: Option<A>,
  transform: (value: A) => B
): Option<B> {
  return flatMapOption(
    input,
    (value) => ofOption(transform(value))
  );
}

const a = mapOption(some(5), (n) => n * 3);
const b = mapOptionViaFlatMap(some(5), (n) => n * 3);

console.assert(JSON.stringify(a) === JSON.stringify(b));
~~~

Vì vậy, **không phải `flatMap` “mạnh hơn” bằng cách tự làm mọi thứ tốt hơn `map`**. Nó chỉ có khả năng diễn đạt **một callback trả về chính ngữ cảnh đó**. Khi callback thực sự trả `B` thông thường, `map` là cách viết rõ nghĩa và ngắn gọn hơn.

### Nhầm lẫn phổ biến: bọc lại quá nhiều

Nếu callback đã trả `Option<B>`, viết thêm `ofOption` quanh kết quả làm sai kiểu mục tiêu:

~~~ts
const correct: Option<number> = flatMapOption(
  some(3),
  (n) => n > 0 ? some(n + 1) : none<number>()
);

const redundant: Option<Option<number>> = mapOption(
  some(3),
  (n) => n > 0 ? some(n + 1) : none<number>()
);

console.assert(correct.tag === "some");
console.assert(redundant.tag === "some");
~~~

`redundant` không sai về mặt kiểu; nó chỉ mang **hai lớp Option**. Nếu ứng dụng chỉ cần biết thành công hoặc vắng mặt trong toàn pipeline, dạng lồng này làm việc đọc, kiểm tra và truyền dữ liệu phức tạp hơn.

**Quy tắc thực hành:** trước khi chọn `map` hay `flatMap`, hãy nhìn vào **kiểu trả về của callback**, không chỉ tên hàm hoặc việc callback có `return`.

## 7. Result: nối bước có thể lỗi mà không chồng Result

`Option` thuận tiện khi chỉ cần biểu thị có/không. Trong nhiều hệ thống, ta cần một **giá trị lỗi có thông tin**. Dùng `Result<A>` với trường lỗi chuỗi:

~~~ts
type Result<A> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: string }>;

const ok = <A>(value: A): Result<A> =>
  ({ ok: true, value });

const err = <A>(error: string): Result<A> =>
  ({ ok: false, error });

function flatMapResult<A, B>(
  result: Result<A>,
  next: (value: A) => Result<B>
): Result<B> {
  return result.ok ? next(result.value) : result;
}
~~~

Ta thiết kế một pipeline nhập số lượng hàng và tính phí:

~~~ts
function parseQuantity(raw: string): Result<number> {
  if (!/^[1-9]\d*$/.test(raw)) {
    return err<number>("Số lượng phải là số nguyên dương");
  }
  const quantity = Number(raw);
  return Number.isSafeInteger(quantity)
    ? ok(quantity)
    : err<number>("Số lượng vượt giới hạn an toàn");
}

function validateStock(quantity: number): Result<number> {
  return quantity <= 5
    ? ok(quantity)
    : err<number>("Không đủ hàng tồn");
}

function priceOrder(quantity: number): Result<bigint> {
  return ok(BigInt(quantity) * 12_000n);
}

function createQuote(rawQuantity: string): Result<bigint> {
  return flatMapResult(
    flatMapResult(parseQuantity(rawQuantity), validateStock),
    priceOrder
  );
}

console.assert(JSON.stringify(createQuote("0")) ===
  JSON.stringify(err<bigint>("Số lượng phải là số nguyên dương")));
console.assert(createQuote("8").ok === false);

const accepted = createQuote("3");
console.assert(accepted.ok && accepted.value === 36_000n);
~~~

Ở ví dụ này, `JSON.stringify` được dùng **chỉ với kết quả lỗi** chứa chuỗi và boolean; nó không hỗ trợ trực tiếp `bigint`. Khi kiểm tra thành công, ta truy cập `value` sau khi thu hẹp nhánh `ok`. Trong hệ thống thực tế, muốn chuyển kết quả chứa `bigint` thành JSON, cần một quy tắc tuần tự hóa rõ ràng như chuyển sang chuỗi hoặc định dạng đơn vị tiền.

### Vì sao Result phù hợp với flatMap?

- `parseQuantity` có thể lỗi khi dữ liệu sai định dạng.
- `validateStock` chỉ có thể chạy khi đã có một số lượng hợp lệ.
- `priceOrder` chỉ nên chạy khi số lượng đã qua kiểm tra tồn kho.

Mỗi hàm trả về **một `Result`**. `flatMapResult` nối chúng lại thành **một `Result<bigint>` cuối** và truyền lỗi tới người gọi.

Nếu `parseQuantity` trả lỗi, `validateStock` và `priceOrder` **không được gọi bởi pipeline này**. Đó là cách diễn đạt luồng **fail-fast** theo sự phụ thuộc dữ liệu. Nhưng `Result` này chưa biểu thị lỗi I/O, timeout hoặc ngoại lệ không được chuyển thành giá trị; các loại lỗi ấy cần được xử lý tại ranh giới phù hợp.

### Khi nào không nên dùng flatMap cho mọi kiểm tra?

Nếu nhiều trường của một biểu mẫu có thể kiểm tra **độc lập**, người dùng thường muốn xem **tất cả lỗi** trong một lần gửi. Chuỗi `flatMapResult` sẽ dừng ở lỗi đầu tiên; một kiểu **Validation Applicative** có phép `ap` tích lũy lỗi có thể phù hợp hơn.

Monad mạnh về **chuỗi bước phụ thuộc kết quả trước**. Applicative có lợi khi **cấu trúc những bước cần chạy đã biết trước** và muốn kết hợp các đầu vào độc lập. Đây là hai góc nhìn bổ sung chứ không loại trừ nhau.

## 8. Mảng: flatMap nối các tập kết quả

Với danh sách, một callback có thể tạo **không, một hoặc nhiều kết quả cho mỗi phần tử**:

~~~ts
function flatMapList<A, B>(
  values: readonly A[],
  next: (value: A) => readonly B[]
): B[] {
  return values.flatMap((value) => [...next(value)]);
}

const words = ["functional", "programming"];

const characters = flatMapList(
  words,
  (word) => word.split("")
);

console.assert(characters.join("") === "functionalprogramming");
~~~

Nếu dùng `map`, ta sẽ nhận `string[][]`: một mảng con chứa từng ký tự cho mỗi từ. Còn `flatMapList` trả một mảng phẳng theo đúng **thứ tự các kết quả của từng phần tử**.

Trong JavaScript, `Array.prototype.flatMap` cũng là sự kết hợp `map` với **làm phẳng đúng một mức** theo quy tắc của mảng:

~~~ts
const numbers = [1, 2, 3];

const nested = numbers.map((n) => [n, n * 10]);
const flat = numbers.flatMap((n) => [n, n * 10]);

console.assert(JSON.stringify(nested) ===
  JSON.stringify([[1, 10], [2, 20], [3, 30]]));
console.assert(flat.join(",") === "1,10,2,20,3,30");
~~~

### Monad danh sách biểu diễn các lựa chọn kế tiếp

Giả sử mỗi nhóm có nhiều cỡ áo và mỗi cỡ có nhiều màu:

~~~ts
const sizes = ["S", "M"];

const variants = flatMapList(
  sizes,
  (size) => ["đỏ", "xanh"].map(
    (color) => ({ size, color })
  )
);

console.assert(variants.length === 4);
console.assert(variants[0].size === "S");
console.assert(variants[3].color === "xanh");
~~~

Ở đây `flatMap` tạo **tích hợp các lựa chọn** từ kết quả của mỗi bước. Nếu bước kế tiếp cần dựa vào cỡ áo để quyết định những màu nào được phép bán, callback có thể trả danh sách màu khác nhau theo `size`.

Không được nhầm phép làm phẳng với xóa dữ liệu tùy ý: `flatMapList` chỉ nối các danh sách một cấp. Với chuỗi nhiều tầng mảng không đồng nhất hoặc có phần tử lồng sâu hơn, cần xác định **kiểu và ý nghĩa** của từng cấp thay vì gọi `flat(Infinity)` cho mọi dữ liệu.

## 9. Task: cùng quy tắc flatMap, nhưng có thời điểm thực thi

Trong một chương trình tương tác với mạng hoặc cơ sở dữ liệu, ta có thể mô tả **Task<A>** là một hàm chưa chạy, khi gọi sẽ trả Promise:

~~~ts
type Task<A> = () => Promise<A>;

const ofTask = <A>(value: A): Task<A> =>
  () => Promise.resolve(value);

function mapTask<A, B>(
  task: Task<A>,
  transform: (value: A) => B
): Task<B> {
  return async () => transform(await task());
}

function flatMapTask<A, B>(
  task: Task<A>,
  next: (value: A) => Task<B>
): Task<B> {
  return async () => {
    const value = await task();
    return next(value)();
  };
}
~~~

`Task` ở đây là kiểu tự định nghĩa, không phải kiểu có sẵn của JavaScript. `ofTask` đưa một giá trị vào ngữ cảnh **tác vụ sẽ thành công với giá trị đó khi được chạy**. `flatMapTask` nhận một tác vụ, chờ kết quả, **dùng kết quả để tạo tác vụ tiếp theo**, rồi chạy tác vụ mới.

### Tại sao map lại dễ tạo Task bọc Task?

~~~ts
const original: Task<number> = ofTask(5);

const nestedTask: Task<Task<number>> = mapTask(
  original,
  (value) => ofTask(value * 10)
);

const oneTask: Task<number> = flatMapTask(
  original,
  (value) => ofTask(value * 10)
);
~~~

`mapTask` giữ lớp `Task` bên ngoài và callback trả thêm một `Task` bên trong. Khi chạy `nestedTask()`, giá trị nhận được là **một hàm Task khác**; muốn nhận số phải gọi tiếp Task đó. Ngược lại, `oneTask()` chạy cả hai bước theo sự phụ thuộc và trả Promise cho số `50`.

### Dấu vết chạy: mô tả trước, hiệu ứng sau

~~~ts
const trace: string[] = [];

const loadUserId: Task<number> = async () => {
  trace.push("load user ID");
  return 7;
};

const loadUserName = (id: number): Task<string> =>
  async () => {
    trace.push("load name for " + id);
    return "Người dùng " + id;
  };

const userNameTask = flatMapTask(loadUserId, loadUserName);

console.assert(trace.length === 0); // Chưa gọi Task nào.

async function demoTask(): Promise<void> {
  const name = await userNameTask();
  console.assert(name === "Người dùng 7");
  console.assert(trace.join("|") ===
    "load user ID|load name for 7");
}

void demoTask();
~~~

Tạo `userNameTask` **không khởi chạy** `loadUserId`. Chỉ khi gọi `userNameTask()`, tác vụ đầu tiên bắt đầu; bước thứ hai phụ thuộc vào ID nên chỉ được tạo và gọi sau khi đã nhận ID.

Đây là khác biệt với **Promise đã được tạo**: executor của `new Promise(...)` chạy ngay khi Promise được khởi tạo; gọi một hàm `async` cũng bắt đầu thực thi phần thân ngay cho đến khi chạm `await` tạm dừng đầu tiên. Việc dùng `Task = () => Promise<A>` giúp **trì hoãn thời điểm bắt đầu** theo chủ ý, nhưng không làm những I/O bên trong trở thành thuần.

### Không phải flatMap nào cũng đồng thời

Vì `next` nhận **giá trị đầu ra** của Task trước, `flatMapTask` ở trên mô tả một chuỗi **tuần tự có phụ thuộc dữ liệu**. Nếu hai tác vụ đã được xác định độc lập, ta có thể kết hợp chúng theo kiểu **Applicative** với một phép `ap` cho Task và cân nhắc `Promise.all` để khởi chạy cùng lúc.

`Promise.all` có thể giúp các tác vụ I/O chồng lấn, nhưng không tự làm một phép tính CPU đồng bộ chạy trên nhiều lõi. Đồng thời, khi một Promise thất bại, những công việc khác không mặc nhiên bị hủy. Những điều này là **ngữ nghĩa thực thi**, không được suy ra chỉ từ kiểu Monad.

### Chạy lại Task là một lựa chọn có hiệu ứng

Một Task đơn giản như ví dụ có thể được gọi nhiều lần:

~~~ts
let runCount = 0;

const countRuns: Task<number> = async () => {
  runCount += 1;
  return runCount;
};

async function checkRuns(): Promise<void> {
  console.assert(await countRuns() === 1);
  console.assert(await countRuns() === 2);
}

void checkRuns();
~~~

Nối Task bằng `flatMap` **không** cam kết thực thi đúng một lần, retry an toàn hay tính idempotent. Nếu Task thực hiện thanh toán, gửi email hoặc ghi dữ liệu, cần một hợp đồng ở tầng điều phối/lưu trữ để quản lý lỗi, retry, hủy và chống thực hiện trùng.

## 10. Những lớp bọc lồng nhau không phải lúc nào cũng “thừa”

Một hiểu lầm nguy hiểm là “Monad luôn làm phẳng mọi kiểu bọc”. Thực tế:

\[
\operatorname{join}:F<F<A>>\rightarrow F<A>
\]

Nó chỉ nói về **hai lớp của cùng một kiểu ngữ cảnh `F`**. Khi hai lớp khác nhau, ta thường **không muốn mất một trong hai ý nghĩa**.

### Ví dụ: Task<Option<User>>

Một truy vấn bất đồng bộ có thể thành công về mặt I/O nhưng **không tìm thấy người dùng**. Kiểu sau diễn đạt chính xác hai chiều đó:

~~~ts
type Task<A> = () => Promise<A>;

declare const getUserFromDatabase:
  (id: number) => Promise<User | null>;

const lookupUserTask = (id: number): Task<Option<User>> =>
  async () => {
    const user = await getUserFromDatabase(id);
    return user === null ? none<User>() : some(user);
  };
~~~

`Task<Option<User>>` nói rằng:

- Việc thực thi Task có thể bị ảnh hưởng bởi thời gian, lỗi mạng hoặc cơ sở dữ liệu.
- Khi Task thực thi thành công, **kết quả nghiệp vụ** có thể là `Some<User>` hoặc `None`.

Chúng không phải hai lớp bọc giống nhau nên **không thể áp dụng `flattenOption` trực tiếp**. Muốn nối tiếp công việc khi có người dùng, có thể viết một hàm điều phối xử lý cả **Task** và **Option**, hoặc dùng một mô hình kết hợp ngữ cảnh có quy tắc rõ ràng.

### Ví dụ: Result<Option<A>>

`Result<Option<A>>` có thể phân biệt:

- `Err("Database unavailable")`: **lỗi hệ thống**.
- `Ok(None)`: truy vấn thành công nhưng **không tìm thấy**.
- `Ok(Some(user))`: truy vấn thành công và có người dùng.

Nếu ép cả ba trường hợp thành một `Option<A>`, ta sẽ **mất chi tiết lỗi hệ thống**. Nếu ép thành `Result<A>`, phải chọn quy tắc chuyển `None` thành lỗi nào hoặc đưa ra biểu diễn khác. Đây là **quyết định nghiệp vụ**, không phải chức năng mặc định của `join`.

### Khi nào cấu trúc lồng là có chủ đích?

`Option<Option<A>>` cũng có thể có ý nghĩa riêng, ví dụ một lớp biểu thị “tham số có được gửi lên không?”, lớp khác biểu thị “nếu gửi, người dùng chọn một giá trị hay cố tình xóa?”. Khi đó:

- `None` ngoài: không cập nhật trường.
- `Some(None)`: cập nhật thành vắng mặt.
- `Some(Some(a))`: cập nhật thành giá trị `a`.

**Không nên tự động gọi `flattenOption`** nếu hai tầng được dùng để phân biệt ba thao tác này; gộp sẽ làm mất thông tin. Hãy xác định **hợp đồng dữ liệu** trước khi xóa bớt lớp bọc.

## 11. Ba quy luật Monad và ý nghĩa của chúng

Monad không chỉ là một kiểu có hai hàm `of` và `flatMap` trông hợp lý. Một triển khai Monad đúng còn phải đáp ứng **ba quy luật cơ bản**, với phạm vi tương đương được xác định phù hợp ngữ cảnh.

### 11.1. Đơn vị trái (*left identity*)

\[
\operatorname{flatMap}(\operatorname{of}(a), f) \equiv f(a)
\]

Nếu chỉ đưa `a` vào ngữ cảnh bằng `of` rồi nối `f`, kết quả phải tương đương với gọi `f(a)` trực tiếp. `of` không được thêm hành vi làm đổi ý nghĩa bước tiếp theo.

### 11.2. Đơn vị phải (*right identity*)

\[
\operatorname{flatMap}(m,\operatorname{of}) \equiv m
\]

Nếu bước tiếp chỉ **bọc lại cùng giá trị**, chuỗi đó không được làm thay đổi ý nghĩa của tính toán ban đầu. Đây là lý do `of` được xem là phần tử đơn vị của phép nối Monad.

### 11.3. Tính kết hợp (*associativity*)

\[
\operatorname{flatMap}(
  \operatorname{flatMap}(m,f),g
)
\equiv
\operatorname{flatMap}(
  m,\lambda x.\operatorname{flatMap}(f(x),g)
)
\]

Luật này cho phép **đổi cách nhóm** một chuỗi tính toán phụ thuộc nhau mà vẫn giữ ý nghĩa: làm `m` rồi `f` rồi `g`, bất kể ta viết hai lời gọi `flatMap` theo nhóm nào.

Quan trọng: **tính kết hợp không đồng nghĩa giao hoán**. Luật không nói rằng ta được đổi thứ tự `f` và `g`, hay tự ý chạy những phép tính phụ thuộc nhau song song.

### Minh họa kiểm tra luật với Option

~~~ts
const f = (n: number): Option<number> =>
  n > 0 ? some(n + 1) : none<number>();

const g = (n: number): Option<string> =>
  some("Giá trị: " + n);

const m: Option<number> = some(3);

// Đơn vị trái
const leftIdentity = flatMapOption(ofOption(3), f);
const direct = f(3);

// Đơn vị phải
const rightIdentity = flatMapOption(m, ofOption);

// Kết hợp
const groupedLeft = flatMapOption(flatMapOption(m, f), g);
const groupedRight = flatMapOption(
  m,
  (value) => flatMapOption(f(value), g)
);

console.assert(JSON.stringify(leftIdentity) === JSON.stringify(direct));
console.assert(JSON.stringify(rightIdentity) === JSON.stringify(m));
console.assert(JSON.stringify(groupedLeft) === JSON.stringify(groupedRight));
~~~

Đây là **kiểm tra trên ví dụ cụ thể**, không phải chứng minh cho mọi giá trị. `JSON.stringify` chỉ được dùng ở đây để so các đối tượng `Option` nhỏ chứa giá trị JSON đơn giản; nó không phải phép so sánh tương đương tổng quát cho hàm, `undefined`, `bigint`, chu trình hoặc trạng thái có hiệu ứng.

### Quy luật giúp tái cấu trúc ra sao?

Giả sử một pipeline xử lý dữ liệu có ba bước:

~~~ts
const step1 = (n: number): Option<number> =>
  n > 0 ? some(n) : none<number>();

const step2 = (n: number): Option<number> =>
  n < 10 ? some(n * 2) : none<number>();

const step3 = (n: number): Option<string> =>
  some("Số: " + n);

const pipeline = (input: Option<number>): Option<string> =>
  flatMapOption(
    flatMapOption(
      flatMapOption(input, step1),
      step2
    ),
    step3
  );
~~~

Nhờ luật kết hợp, ta có thể **đóng gói một nhóm bước** thành một hàm mới mà không thay đổi ý nghĩa đối với `Option` thuần. Đây là cơ sở của tính **khả năng hợp thành** (*composability*).

Với Task hoặc ngữ cảnh có hiệu ứng, cần xét thêm **loại tương đương** mà thư viện cam kết: giá trị cuối, lỗi, thời điểm bắt đầu, số lần gọi, thứ tự và việc dọn tài nguyên. Một phép biến đổi đúng theo mô hình Monad thuần không tự chứng minh rằng tất cả lựa chọn lập lịch và tối ưu runtime đều tương đương về hiệu ứng.

## 12. Monad, Functor và Applicative: chọn đúng phép toán

Một Monad thông thường còn có thể cung cấp các thao tác Functor và Applicative nhất quán, nhưng ba tầng ý tưởng phục vụ ba nhu cầu:

| Nhu cầu | Phép toán | Kiểu callback điển hình |
| --- | --- | --- |
| Biến đổi giá trị đã có bên trong `F` | `map` | `A → B` |
| Kết hợp các `F<A>`, `F<B>` khi các bước đã xác định | `ap`, `liftA2` | Hàm được bọc hoặc hàm nhiều tham số |
| Bước sau cần **giá trị thực tế** của bước trước để chọn phép tính mới | `flatMap` | `A → F<B>` |
| Gộp hai tầng **cùng ngữ cảnh** | `join`, `flatten` | `F<F<A>> → F<A>` |
| Đưa một giá trị sẵn có vào ngữ cảnh | `of`, `pure`, `return` | `A → F<A>` |

Xét bài toán một hệ thống bán hàng:

- `map`: đã có `Option<Price>`, chỉ muốn đổi từ xu sang một biểu diễn hiển thị thuần.
- `ap`: có `Validation<Product>` và `Validation<Quantity>` độc lập, muốn gộp lỗi để tạo dòng hàng.
- `flatMap`: sau khi tải khách hàng mới biết `region` để lựa chọn bước tra bảng thuế nào.
- `of`: đã tính xong một giá trị thuần, muốn trả thành công trong một `Result`.
- `join`: một phép xử lý đang có `Option<Option<A>>` và **hai tầng không có ý nghĩa riêng**, cần lấy về một `Option<A>`.

### Một chuỗi map và flatMap có thể pha trộn

Giả sử sau khi tìm được người dùng, ta chỉ muốn lấy tên:

~~~ts
const userName = mapOption(
  flatMapOption(parseUserId("2"), findUserById),
  (user) => user.displayName
);

console.assert(userName.tag === "some");
if (userName.tag === "some") {
  console.assert(userName.value === "Bình");
}
~~~

Chọn `flatMapOption` cho bước **tìm kiếm có thể vắng mặt**, rồi `mapOption` cho bước **trích xuất thuộc tính thông thường**. Đây thường là cách sử dụng rõ ràng nhất: mỗi phép toán thể hiện đúng **kiểu kết quả** của bước tiếp.

## 13. Các sai lầm thường gặp khi “bỏ lớp bọc”

### Sai lầm 1 — Dùng map cho callback trả cùng ngữ cảnh

~~~ts
const nested: Option<Option<number>> =
  mapOption(some(3), (n) => some(n + 1));

const flat: Option<number> =
  flatMapOption(some(3), (n) => some(n + 1));
~~~

Nếu chỉ cần một trạng thái thành công/vắng mặt, hãy dùng `flatMap`. Nếu hai tầng biểu thị hai quyết định độc lập, giữ nguyên cấu trúc lồng có thể mới đúng.

### Sai lầm 2 — Dùng flatMap cho hàm trả giá trị trần

~~~ts
const correct: Option<number> =
  mapOption(some(3), (n) => n + 1);

const unnecessarilyWrapped: Option<number> =
  flatMapOption(some(3), (n) => ofOption(n + 1));
~~~

Hai biểu thức có thể tương đương theo luật của Monad thuần, nhưng cách đầu **diễn đạt ý định rõ hơn**. Hàm tăng số không phải một phép tính trả thêm ngữ cảnh.

### Sai lầm 3 — Mất thông tin của hai lớp khác loại

`Result<Option<A>>` không đồng nghĩa `Option<A>`. Nếu loại bỏ `Result`, phải quyết định xử lý lỗi thành công/thất bại thế nào. Nếu loại bỏ `Option`, phải quyết định không tìm thấy dữ liệu sẽ được diễn giải ra sao. Không thể tự tạo một phép `flatten` chung bỏ qua những câu hỏi đó.

### Sai lầm 4 — Nhầm Promise với một Task chưa chạy

~~~ts
const events: string[] = [];

const eagerPromise = new Promise<number>((resolve) => {
  events.push("executor");
  resolve(1);
});

console.assert(events.join(",") === "executor");

const delayedTask: Task<number> = () => {
  events.push("task");
  return Promise.resolve(2);
};

console.assert(events.join(",") === "executor");
void delayedTask(); // Chỉ bây giờ mới ghi thêm "task".
~~~

Một Promise đã tạo không còn là mô tả “chưa khởi chạy”; mã của executor đã được gọi. Hơn nữa, **Promise của JavaScript tự đồng hóa (*assimilate*) các Promise/thenable lồng nhau khi resolve**, nên không nên giả định `Promise<Promise<T>>` được giữ nguyên như một giá trị hai tầng ở runtime. Khi cần minh họa **một Task chứa Task khác**, kiểu hàm `Task<Task<T>>` ở trên rõ nghĩa hơn.

### Sai lầm 5 — Cho rằng flatMap tự bảo đảm tính thuần

~~~ts
let counter = 0;

const nextNumber = (n: number): Option<number> => {
  counter += 1;
  return some(n + counter);
};

const a = flatMapOption(some(3), nextNumber);
const b = flatMapOption(some(3), nextNumber);

console.assert(a.tag === "some" && a.value === 4);
console.assert(b.tag === "some" && b.value === 5);
~~~

`flatMapOption` bản thân không ghi vào `counter`, nhưng callback có tác dụng phụ khiến hai lời gọi với cùng đối số trả kết quả khác nhau. **Tên phương thức không tự biến callback thành hàm thuần.**

Một thư viện hiệu ứng có thể tổ chức hiệu ứng bằng Monad một cách có kiểm soát; điều đó khác với việc nói mọi phép tính chứa trong Monad đều thuần hoặc có thể hoán đổi thứ tự tùy ý.

## 14. Bài tập thực hành

Các bài tập dùng những định nghĩa `Option`, `Result`, `Task` và các hàm trong bài. Hãy tự dự đoán **kiểu trả về** trước khi chạy mã, rồi kiểm tra cả trường hợp thành công, vắng mặt và lỗi.

### Bài 1 — Dự đoán số lớp bọc

Với `f: number → Option<string>`, hãy xác định kiểu của:

~~~ts
const a = mapOption(some(5), f);
const b = flatMapOption(some(5), f);
const c = mapOption(none<number>(), f);
~~~

Nêu kiểu của `a`, `b` và `c`. Giải thích vì sao `a` có thêm một lớp `Option`, còn `b` giữ một lớp. `c` có gọi `f` không?

### Bài 2 — Dùng flatMap để tìm người dùng

Từ `parseUserId` và `findUserById`, viết `getDisplayName(raw): Option<string>`. Dùng `flatMap` cho bước tìm người dùng, sau đó dùng `map` để lấy `displayName`. Kiểm tra ba đầu vào `"2"`, `"99"` và `"abc"`. Nêu rõ vì sao không cần kiểu `Option<Option<string>>`.

### Bài 3 — Tự cài đặt flatten

Viết `flattenResult<A>(input: Result<Result<A>>): Result<A>` cho kiểu `Result` trong bài. Kiểm tra ba trường hợp: `Ok(Ok(3))`, `Ok(Err("x"))` và `Err("y")`. Giải thích lý do cả hai dạng lỗi cuối đều được biểu diễn bằng **một `Result<A>`**.

### Bài 4 — Nối quy trình kiểm tra

Viết pipeline nhận giá sản phẩm từ chuỗi, kiểm tra số nguyên không âm, kiểm tra chính sách giảm giá rồi trả tiền phải thanh toán. Mỗi bước trả `Result<bigint>`. Dùng `flatMapResult` để đảm bảo bước tiếp không chạy khi bước trước thất bại. Hãy nêu rõ đơn vị tiền và cách xử lý giá trị quá lớn.

### Bài 5 — Mảng và nhiều lựa chọn

Cho `sizes = ["S", "M"]` và một hàm trả danh sách màu được phép:

~~~ts
const colorsFor = (size: string): readonly string[] =>
  size === "S" ? ["đỏ", "xanh"] : ["đen"];
~~~

Dùng `flatMapList` để tạo những cặp `{ size, color }`. Dự đoán có bao nhiêu phần tử. So sánh với việc dùng `map` và giải thích sự khác biệt về số tầng mảng.

### Bài 6 — Kiểm tra ba quy luật

Với `Option`, chọn một giá trị `m = some(4)`, một giá trị `none` và các hàm `f`/`g` trả về `Option`. Kiểm tra đơn vị trái, đơn vị phải và tính kết hợp. Hãy thử cả trường hợp `f` trả `None`. Giải thích vì sao vài phép thử không thay cho chứng minh tổng quát.

### Bài 7 — Một lớp bọc có chủ ý

Thiết kế một kiểu dữ liệu cập nhật hồ sơ cho trường `nickname`: *không cập nhật*, *xóa nickname* và *đặt nickname mới*. Có thể dùng `Option<Option<string>>`. Giải thích vì sao áp dụng `flattenOption` ở đây sẽ đánh đồng hai thao tác nào.

### Bài 8 — Task và thứ tự hiệu ứng

Tạo hai Task: Task đầu tải `userId`, Task sau tải danh sách đơn hàng theo ID đó. Dùng `flatMapTask` để kết hợp. Ghi dấu vết lúc mỗi Task bắt đầu chạy; xác nhận trước khi gọi Task tổng thì chưa có hiệu ứng. Sau đó gọi Task tổng hai lần và chỉ ra vì sao dữ liệu có thể được tải hai lần; đề xuất nơi cần quản lý cache, retry hoặc idempotency.

## Ghi nhớ

**`of` đưa một giá trị thông thường vào ngữ cảnh; `map` biến đổi giá trị bên trong và giữ lớp bọc; `flatMap` nối một phép tính trả lại chính ngữ cảnh ấy mà không tạo tầng bọc thừa; `join` gộp một lớp `F<F<A>>` thành `F<A>`.** Đây là bộ ý tưởng cơ bản giúp Monad diễn đạt những bước tính toán **phụ thuộc dữ liệu** theo một hợp đồng thống nhất.

Với `Option`, ta nối các bước có thể vắng mặt; với `Result`, ta chuyển tiếp lỗi; với danh sách, ta nối nhiều lựa chọn; với `Task`, ta mô tả tác vụ tiếp theo dựa trên kết quả của tác vụ trước. Ba **quy luật Monad** cho phép thay cách nhóm các bước mà vẫn giữ ý nghĩa trong mô hình phù hợp. Khi áp dụng vào phần mềm thực tế, đừng tự động xóa những lớp bọc có **ý nghĩa nghiệp vụ khác nhau**, và đừng nhầm tính hợp thành với việc các hiệu ứng có thể bị bỏ qua, thực hiện song song hoặc chạy lại một cách an toàn.
