# Functor lồng nhau và biến đổi qua nhiều lớp ngữ cảnh

## 1. Khi một giá trị nằm trong nhiều lớp bao

Trong Functional Programming, **Functor** diễn tả khả năng áp dụng một hàm biến đổi lên các giá trị **nằm bên trong một ngữ cảnh** mà vẫn giữ hình thức ngữ cảnh đó. Với mảng, `map` biến đổi từng phần tử; với một giá trị tùy chọn, `map` chỉ biến đổi khi giá trị có mặt; với kết quả có thể lỗi, `map` chỉ biến đổi nhánh thành công.

Khi viết ứng dụng thực tế, dữ liệu thường lồng nhiều lớp:

- `Array<Option<A>>`: có danh sách các vị trí, nhưng từng vị trí có thể không có giá trị.
- `Option<Array<A>>`: có thể không có cả danh sách; nếu có thì các phần tử bên trong là `A`.
- `Result<Option<A>, E>`: phép xử lý có thể lỗi; nếu thành công, vẫn có thể không tìm thấy giá trị.
- `Promise<Result<Array<A>, E>>`: dữ liệu đến bất đồng bộ, có thể lỗi nghiệp vụ, và chứa một danh sách.

Bài toán là chuyển một giá trị `A` thành `B` bằng hàm thuần `f: A → B` mà vẫn **bảo toàn những lớp bao** đó:

```text
A  ─────────── f ───────────> B

G<A> ────── mapG(f) ────────> G<B>

F<G<A>> ── mapF(mapG(f)) ──> F<G<B>>
```

Trong `F<G<A>>`, `mapF` đi qua lớp **ngoài**, rồi `mapG` đi qua lớp **trong**. Nếu có ba, bốn lớp, ta nâng hàm lần lượt qua các lớp đến khi chạm giá trị `A`.

Đây là kiến thức về **mô hình ngôn ngữ**: cấu trúc ngữ cảnh nói điều gì về dữ liệu, khi nào callback thực thi, và điều gì được bảo toàn. Các ví dụ dùng TypeScript với kiểu `Option`/`Result` tự định nghĩa. TypeScript/JavaScript không có hai kiểu này như cấu trúc chuẩn của ngôn ngữ.

### Mục tiêu của bài học

Sau bài này bạn cần giải thích và thực hành được cách `map` qua hai hoặc nhiều lớp; phân biệt thứ tự lớp bao; dùng hai luật Functor để suy luận về phép hợp thành; nhận ra thời điểm `map` không đủ và cần `flatMap`, `sequence` hoặc `traverse`; đồng thời tránh đưa tác dụng phụ, trạng thái mutable hoặc giả định sai về lazy evaluation vào các phép biến đổi.

## 2. Nhắc lại luật Functor và ý nghĩa của `map`

Ở mức khái niệm, một Functor `F` cung cấp phép ánh xạ:

```text
mapF : (A → B) → F<A> → F<B>
```

Ví dụ đơn giản với mảng:

```ts
const pricesVnd: ReadonlyArray<number> = [100_000, 200_000];

const labels = pricesVnd.map((n) => String(n) + " VND");
// ["100000 VND", "200000 VND"]
```

Mảng vẫn là mảng, giữ đúng số vị trí và thứ tự phần tử. Hàm được truyền cho `map` quyết định **nội dung mới**; Functor quyết định **cách đi qua cấu trúc**.

Một thứ có phương thức tên `map` chưa đủ để được coi là Functor đúng nghĩa. Hai luật phải được bảo toàn theo một quan hệ tương đương thích hợp.

### Luật đồng nhất (identity)

```text
mapF(id, fa) = fa

với id(x) = x.
```

Ánh xạ bằng hàm đồng nhất không thay đổi ý nghĩa của cấu trúc.

### Luật hợp thành (composition)

Với `f: A → B` và `g: B → C`:

```text
mapF(g, mapF(f, fa)) = mapF(g ∘ f, fa)

(g ∘ f)(x) = g(f(x))
```

Hai lượt ánh xạ liên tiếp tương đương một lượt ánh xạ bằng hàm hợp thành, **giữ thứ tự `f` trước rồi `g`**.

```ts
const xs = [1, 2, 3];
const plusOne = (n: number) => n + 1;
const doubled = (n: number) => n * 2;

const left = xs.map(plusOne).map(doubled);
const right = xs.map((n) => doubled(plusOne(n)));
// Cả hai: [4, 6, 8].
```

Luật composition **không** nói `xs.map(f).map(g)` bằng `xs.map(g).map(f)`. Hai hàm thuần vẫn có thể không giao hoán.

Các định luật trên được hiểu trước hết với những phép biến đổi **thuần, có kiểu phù hợp**, và quan sát **giá trị ngữ nghĩa**. Trong JavaScript, hai mảng có nội dung bằng nhau có thể khác tham chiếu, nên không thể dùng `Object.is` để kiểm chứng luật identity cho mọi cách hiện thực `map`.

## 3. Tạo Functor `Option` bên cạnh mảng

`Option<T>` diễn tả một giá trị kiểu `T` có thể **có** (`some`) hoặc **vắng mặt** (`none`):

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const none: Option<never> = { kind: "none" };

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.kind === "some"
    ? some(f(option.value))
    : none;
}
```

Thử nghiệm:

```ts
mapOption(some(4), (n) => n * 2);           // some(8)
mapOption(none as Option<number>, (n) => n * 2); // none
```

Với `none`, callback không chạy và trạng thái thiếu dữ liệu được bảo toàn. Với `some`, callback chạy một lần trên dữ liệu bên trong.

Đặt tên tương tự cho mảng:

```ts
function mapArray<A, B>(
  values: ReadonlyArray<A>,
  f: (value: A) => B,
): ReadonlyArray<B> {
  return values.map(f);
}
```

Hai ngữ cảnh có hành vi khác nhau:

| Functor | Số giá trị bên trong | Cách `map` hoạt động |
| --- | --- | --- |
| `Array<A>` | Không, một hoặc nhiều phần tử | Chạy callback trên từng phần tử theo thứ tự |
| `Option<A>` | Không hoặc đúng một | Chỉ chạy callback ở nhánh `some` |

Từ đây xuất hiện một câu hỏi quan trọng: **nếu mỗi phần tử mảng lại là Option thì callback nào cần chạy trước?**

## 4. `Array<Option<A>>`: danh sách các giá trị có thể thiếu

Giả sử hệ thống ghi nhận ba lần đo, trong đó lần thứ hai không thu được số liệu:

```ts
const measurements: ReadonlyArray<Option<number>> = [
  some(10),
  none,
  some(20),
];
```

Ta muốn nhân đôi các giá trị có mặt nhưng vẫn giữ nguyên vị trí bị thiếu.

Một lần `map` thông thường chỉ lấy ra `Option<number>`; callback không trực tiếp nhận `number`. Ta cần **map trong map**:

```ts
const result = measurements.map((option) =>
  mapOption(option, (n) => n * 2),
);

// [some(20), none, some(40)]
```

Diễn giải:

1. `measurements.map` duyệt các phần tử của mảng bên ngoài.
2. Tại từng vị trí, `mapOption` xem nó là `some` hay `none`.
3. Chỉ giá trị số nằm trong `some` mới được nhân đôi.
4. Mảng kết quả vẫn có ba vị trí; vị trí thứ hai vẫn là `none`.

Hình thức kiểu:

```text
ReadonlyArray<Option<number>>
    │  mapArray
    ▼
Option<number>
    │  mapOption(n => n * 2)
    ▼
Option<number>
    │
    ▼
ReadonlyArray<Option<number>>
```

Cách làm này phù hợp khi **vị trí thiếu là thông tin nghiệp vụ**: lịch sử đo đạc theo ngày, các trường trong mẫu khảo sát, danh sách kết quả theo học viên hoặc các dòng trong báo cáo.

### Tạo helper cho lớp bao cố định

```ts
function mapArrayOption<A, B>(
  items: ReadonlyArray<Option<A>>,
  f: (value: A) => B,
): ReadonlyArray<Option<B>> {
  return mapArray(items, (item) => mapOption(item, f));
}

const labels = mapArrayOption(
  measurements,
  (n) => String(n) + " units",
);
// [some("10 units"), none, some("20 units")]
```

`mapArrayOption` là phép ánh xạ của **Functor hợp thành** `Array ∘ Option`. Nó biến đổi `Array<Option<A>>` thành `Array<Option<B>>` mà không tự ý bỏ lớp nào.

## 5. `Option<Array<A>>`: cả danh sách có thể không tồn tại

Đảo thứ tự hai lớp sẽ đổi ngữ nghĩa dữ liệu:

```ts
const maybeList: Option<ReadonlyArray<number>> =
  some([10, 20]);

const doubledList = mapOption(
  maybeList,
  (values) => values.map((n) => n * 2),
);
// some([20, 40])
```

Ở đây:

1. `mapOption` đi qua **Option ngoài cùng**.
2. Chỉ khi Option là `some`, callback mới nhận mảng và gọi `Array.map`.
3. Nếu Option là `none`, không có mảng nào được duyệt.

```ts
const listNotAvailable: Option<ReadonlyArray<number>> = none;

const stillUnavailable = mapOption(
  listNotAvailable,
  (values) => values.map((n) => n * 2),
);
// none
```

Helper cho ngữ cảnh này:

```ts
function mapOptionArray<A, B>(
  value: Option<ReadonlyArray<A>>,
  f: (item: A) => B,
): Option<ReadonlyArray<B>> {
  return mapOption(value, (items) => mapArray(items, f));
}
```

Ba tình huống cần phân biệt:

```ts
const noList: Option<ReadonlyArray<number>> = none;
const emptyList: Option<ReadonlyArray<number>> = some([]);
const someList: Option<ReadonlyArray<number>> = some([1, 2]);
```

| Trạng thái | Ý nghĩa có thể chọn |
| --- | --- |
| `none` | Chưa có hoặc không khả dụng cả danh sách |
| `some([])` | Danh sách đã có, nhưng rỗng |
| `some([1,2])` | Danh sách đã có hai phần tử |

**`Array<Option<A>>` không tương đương `Option<Array<A>>`.** Kiểu đầu cho phép từng vị trí thiếu riêng; kiểu sau chỉ nói có hay thiếu **toàn bộ danh sách**. Không thể dùng `map` để tự động hoán đổi hai lớp mà không quyết định ý nghĩa của phần tử thiếu.

## 6. Không được tự ý đổi thứ tự các lớp ngữ cảnh

Xem một form có ba trường, trường thứ hai đang trống:

```ts
const fields: ReadonlyArray<Option<string>> = [
  some("name"),
  none,
  some("email"),
];
```

`Array<Option<string>>` giữ nguyên ba vị trí. Để đưa thành `Option<ReadonlyArray<string>>`, ta phải chọn **một chính sách**:

- Nếu trường nào thiếu thì coi cả form chưa hợp lệ: trả `none`.
- Nếu bỏ những trường thiếu: trả mảng gồm `"name"`, `"email"`, nhưng mất vị trí thứ hai.
- Nếu điền giá trị mặc định: trả mảng đủ ba phần tử, nhưng đã bổ sung một quyết định nghiệp vụ.
- Nếu muốn giữ lỗi giải thích được: dùng `Result` với thông tin lỗi thay cho `Option.none`.

Không có một đáp án mặc định duy nhất. Tên kiểu giúp làm rõ lựa chọn:

| Kiểu | Điều gì được giữ lại? |
| --- | --- |
| `Array<Option<A>>` | Các vị trí và trạng thái có/không của từng vị trí |
| `Option<Array<A>>` | Có/không của cả mảng; mảng bên trong nếu tồn tại |
| `Array<Result<A,E>>` | Kết quả hoặc lỗi riêng cho từng phần tử |
| `Result<Array<A>,E>` | Thành công/lỗi chung của cả phép xử lý |

Trong lý thuyết, chuyển `F<G<A>>` thành `G<F<A>>` được gọi là một dạng **đổi vị trí ngữ cảnh**; phép `sequence` có thể thực hiện việc này **khi cấu trúc hỗ trợ**, với quy luật và chính sách cụ thể. Hai phép `map` riêng lẻ không đủ.

## 7. `Result<Option<A>, E>`: thành công nhưng không tìm thấy vẫn khác lỗi

`Result<A,E>` diễn tả phép tính thành công với `A` hoặc thất bại với `E`. Ta định nghĩa một phiên bản đơn giản:

```ts
type Result<T, E> =
  | Readonly<{ kind: "ok"; value: T }>
  | Readonly<{ kind: "err"; error: E }>;

function ok<T>(value: T): Result<T, never> {
  return { kind: "ok", value };
}

function err<E>(error: E): Result<never, E> {
  return { kind: "err", error };
}

function mapResult<A, B, E>(
  value: Result<A, E>,
  f: (a: A) => B,
): Result<B, E> {
  return value.kind === "ok"
    ? { kind: "ok", value: f(value.value) }
    : value;
}
```

Một truy vấn tìm mã sản phẩm có thể có ba kết quả:

```ts
type LookupError = "forbidden" | "unavailable";

const found: Result<Option<number>, LookupError> =
  ok(some(7));

const missing: Result<Option<number>, LookupError> =
  ok(none);

const failed: Result<Option<number>, LookupError> =
  err("forbidden");
```

Chuyển mã số thành nhãn bằng cách đi qua hai lớp:

```ts
function labelLookup(
  result: Result<Option<number>, LookupError>,
): Result<Option<string>, LookupError> {
  return mapResult(result, (optionalId) =>
    mapOption(optionalId, (id) => "ID-" + id),
  );
}

labelLookup(found);   // ok(some("ID-7"))
labelLookup(missing); // ok(none)
labelLookup(failed);  // err("forbidden")
```

Phân biệt **`ok(none)` và `err(...)`**: truy vấn thành công nhưng không tìm thấy bản ghi là một trạng thái khác với lỗi quyền truy cập hoặc lỗi mạng. `mapResult` giữ lỗi, `mapOption` giữ giá trị vắng mặt.

### Đổi thứ tự: `Option<Result<A,E>>`

`Option<Result<A,E>>` lại mang ý nghĩa: có thể **chưa có kết quả để xét**; nếu có, kết quả đó thành công hoặc lỗi.

```ts
const notAttempted: Option<Result<number, LookupError>> =
  none;

const triedButFailed: Option<Result<number, LookupError>> =
  some(err("forbidden"));

const succeeded: Option<Result<number, LookupError>> =
  some(ok(10));

const mapped = mapOption(
  succeeded,
  (r) => mapResult(r, (n) => n * 2),
);
// some(ok(20))
```

Nếu nghiệp vụ phân biệt “chưa chạy truy vấn” với “đã chạy và không tìm thấy”, cách sắp lớp Option/Result cần được chọn theo **trạng thái thực sự muốn biểu diễn**.

## 8. `Promise<Result<A,E>>`: kết quả bất đồng bộ có lớp lỗi riêng

Trong JavaScript, `Promise` có phương thức `then` để biến đổi giá trị khi Promise hoàn thành thành công. Ta có thể dùng nó để minh họa việc nâng một **hàm đồng bộ** qua lớp bất đồng bộ:

```ts
function mapPromise<A, B>(
  promise: Promise<A>,
  f: (value: A) => B,
): Promise<B> {
  return promise.then(f);
}
```

Biến đổi qua Promise và Result:

```ts
const apiResult: Promise<Result<number, LookupError>> =
  Promise.resolve(ok(200));

const labeledApiResult: Promise<Result<string, LookupError>> =
  mapPromise(apiResult, (result) =>
    mapResult(result, (code) => "HTTP-" + code),
  );

// await labeledApiResult -> ok("HTTP-200")
```

Nếu bên trong là `err("unavailable")`, callback `mapResult` không chạy và lỗi được giữ nguyên. Nhưng nếu **Promise bị reject**, callback thành công của `then` cũng không chạy và Promise mới tiếp tục bị reject; `mapResult` **không tự bắt Promise rejection**.

```text
Promise.resolve(err("forbidden"))
  -> Promise fulfilled với Result lỗi nghiệp vụ

Promise.reject(Error("network"))
  -> Promise bị reject, chưa có Result để map
```

Ứng dụng cần chuẩn hóa lỗi mạng, lỗi đọc dữ liệu, lỗi nghiệp vụ và retry ở ranh giới I/O. `Promise<Result<A,E>>` thường đòi quy định rõ nhánh lỗi nào được quản lý ở tầng nào.

**Lưu ý về ngữ nghĩa:** `Promise` không đồng nghĩa đánh giá lười. Hàm tạo Promise có thể bắt đầu I/O ngay khi được gọi; `then` chỉ đợi và biến đổi kết quả. Nếu callback trả thenable hoặc một Promise mới, JavaScript tự hợp nhất kết quả theo cơ chế `then`; đây là chi tiết khác với một `map` thuần túy tổng quát. Các luật Functor cho Promise nên hiểu trong mô hình quan sát thích hợp và với callback đồng bộ, thuần, thay vì đòi cùng tham chiếu Promise hay cùng lịch microtask.

## 9. Đi qua bốn lớp: `Promise<Result<Array<Option<A>>,E>>`

Giả sử dịch vụ trả danh sách đơn hàng; request có thể lỗi và một vài vị trí không có đơn hàng. Mục tiêu: hiển thị chuỗi tóm tắt cho từng đơn hợp lệ.

```text
Promise<
  Result<
    ReadonlyArray<
      Option<Order>
    >,
    LookupError
  >
>
```

Hàm nghiệp vụ thuần:

```ts
type Order = Readonly<{
  id: string;
  amountVnd: number;
}>;

type OrderView = Readonly<{
  label: string;
  amountLabel: string;
}>;

function toOrderView(order: Order): OrderView {
  return {
    label: "Đơn " + order.id,
    amountLabel: String(order.amountVnd) + " VND",
  };
}
```

Nâng nó qua bốn lớp theo thứ tự **Promise → Result → Array → Option**:

```ts
type LoadedOrders =
  Promise<Result<ReadonlyArray<Option<Order>>, LookupError>>;

type LoadedViews =
  Promise<Result<ReadonlyArray<Option<OrderView>>, LookupError>>;

function mapLoadedOrders(source: LoadedOrders): LoadedViews {
  return mapPromise(source, (result) =>
    mapResult(result, (items) =>
      mapArray(items, (option) =>
        mapOption(option, toOrderView),
      ),
    ),
  );
}
```

Dùng với dữ liệu mẫu:

```ts
const loaded: LoadedOrders = Promise.resolve(
  ok([
    some({ id: "A1", amountVnd: 200_000 }),
    none,
    some({ id: "B2", amountVnd: 80_000 }),
  ]),
);

const transformed = await mapLoadedOrders(loaded);

// ok([
//   some({ label: "Đơn A1", amountLabel: "200000 VND" }),
//   none,
//   some({ label: "Đơn B2", amountLabel: "80000 VND" }),
// ])
```

Bốn lớp vẫn mang ý nghĩa cũ:

1. **Promise:** kết quả đến bất đồng bộ.
2. **Result:** lỗi nghiệp vụ vẫn là lỗi.
3. **Array:** ba vị trí được giữ đúng thứ tự.
4. **Option:** vị trí thiếu vẫn là `none`.

`toOrderView` chỉ chạy **hai lần** đối với hai giá trị `some`. Nếu Result là lỗi, nó không chạy; nếu Promise reject, callback của `then` cũng không chạy.

Có thể đặt tên cho toàn bộ phép biến đổi như `mapLoadedOrders` để mã nghiệp vụ gọi lại dễ đọc. Việc có nhiều callback lồng nhau phản ánh **chiều sâu thật của kiểu dữ liệu**; trước khi cố làm chúng biến mất, cần xem có lớp nào thực sự không cần thiết trong miền nghiệp vụ.

## 10. Vì sao hợp thành hai Functor vẫn tuân luật?

Giả sử `F` và `G` đều là Functor hợp lệ trên các kiểu phù hợp. Định nghĩa:

```text
H<A> = F<G<A>>

mapH(f) = mapF(mapG(f))
```

Ta có thể giải thích hai luật của `H` từ các luật của `F`, `G`.

### 10.1. Luật đồng nhất

```text
mapH(id, value)
  = mapF(mapG(id), value)
  = mapF(id, value)          [identity của G]
  = value                    [identity của F]
```

Vì vậy, ánh xạ hàm đồng nhất qua hai lớp **không thay đổi giá trị ngữ nghĩa của dữ liệu lồng**.

```ts
const nested: ReadonlyArray<Option<number>> = [
  some(3),
  none,
  some(7),
];

const identityMapped = mapArrayOption(nested, (x) => x);
// Tương đương về nội dung với [some(3), none, some(7)].
```

Tham chiếu mảng hoặc đối tượng `some` có thể khác vì `map` tạo cấu trúc mới; điều đó không vi phạm luật khi ta so sánh theo **giá trị ngữ nghĩa**.

### 10.2. Luật hợp thành

Với `f: A → B` và `g: B → C`:

```text
mapH(g, mapH(f, value))
      =
mapH(g ∘ f, value)
```

Lý do là từng lớp đều bảo toàn việc hợp thành hàm. Với mảng Option:

```ts
const f = (n: number) => n + 2;
const g = (n: number) => n * 3;

const separate = mapArrayOption(
  mapArrayOption(nested, f),
  g,
);

const combined = mapArrayOption(
  nested,
  (n) => g(f(n)),
);

// Cả hai: [some(15), none, some(27)].
```

Đây là cơ sở để gộp các pipeline có nhiều lượt `map` khi callback thuần. Nó giữ **thứ tự `f` trước, `g` sau**; không hề chứng minh `f` và `g` giao hoán.

### 10.3. Ví dụ một lần duyệt thay cho hai lần

```ts
const twoPasses = nested
  .map((item) => mapOption(item, (n) => n + 1))
  .map((item) => mapOption(item, (n) => n * 2));

const onePass = nested.map((item) =>
  mapOption(item, (n) => (n + 1) * 2),
);
```

Cả hai tương đương về dữ liệu đầu ra nếu các phép biến đổi thuần. `onePass` duyệt mảng ngoài một lần thay vì hai; nhưng có nên thay không còn tùy kích thước dữ liệu, độ rõ ràng của mã và đo lường hiệu năng. Với callback có tác dụng phụ, việc gộp như vậy có thể đổi **thứ tự các tác dụng phụ giữa các phần tử**: hai lượt `map` hoàn thành toàn bộ `f` trước toàn bộ `g`, còn một lượt gọi `f` rồi `g` trên từng phần tử.

## 11. Phân biệt `map`, `flatMap`, `sequence`, `traverse`

Đây là bốn thao tác dễ bị nhầm khi gặp kiểu lồng:

| Thao tác | Ý tưởng | Dạng kết quả |
| --- | --- | --- |
| `map` | Biến đổi nội dung, giữ ngữ cảnh | `F<A> → F<B>` |
| `flatMap`/`bind` | Ghép bước trả lại cùng kiểu ngữ cảnh, gỡ lớp phát sinh | `F<A> → F<B>` từ `A → F<B>` |
| `sequence` | Đổi vị trí hai lớp ngữ cảnh theo luật cho phép | `F<G<A>> → G<F<A>>` khi cấu trúc hỗ trợ |
| `traverse` | Biến đổi mỗi phần tử thành kết quả có ngữ cảnh rồi gom chúng | `F<A> → G<F<B>>` khi cấu trúc hỗ trợ |

Không phải cặp Functor bất kỳ nào cũng cho phép đổi lớp bằng `sequence`; thao tác này cần **cấu trúc đại số bổ sung** như Applicative/Traversable và một ngữ nghĩa cụ thể.

### 11.1. `flatMap` gỡ lớp ngữ cảnh cùng loại

Giả sử hàm biến đổi một số thành Option:

```ts
function safeHalf(n: number): Option<number> {
  return n % 2 === 0 ? some(n / 2) : none;
}

const mapped = mapOption(some(8), safeHalf);
// some(some(4)): có hai lớp Option.
```

Nếu muốn kết quả chỉ có một lớp Option:

```ts
function flatMapOption<A, B>(
  value: Option<A>,
  f: (item: A) => Option<B>,
): Option<B> {
  return value.kind === "some" ? f(value.value) : none;
}

flatMapOption(some(8), safeHalf); // some(4)
flatMapOption(some(7), safeHalf); // none
```

`flatMapOption` gỡ lớp Option mà callback tạo ra. Nó **không tự chuyển** `Array<Option<A>>` thành `Option<Array<A>>`.

### 11.2. `sequence`: tất cả phần tử phải có mặt

Một chính sách hợp lý cho danh sách các giá trị tùy chọn là: **chỉ trả cả danh sách nếu tất cả các giá trị đều có mặt**.

```ts
function sequenceOptionArray<A>(
  items: ReadonlyArray<Option<A>>,
): Option<ReadonlyArray<A>> {
  const values: A[] = [];

  for (const item of items) {
    if (item.kind === "none") return none;
    values.push(item.value);
  }

  return some(values);
}
```

Kết quả:

```ts
sequenceOptionArray([some(1), some(2)]);
// some([1, 2])

sequenceOptionArray([some(1), none, some(3)]);
// none

sequenceOptionArray([]);
// some([]): không có phần tử nào vi phạm điều kiện.
```

Đây là chuyển `Array<Option<A>> → Option<Array<A>>` với chính sách **gặp một `none` thì kết quả toàn bộ là `none`**. Nếu muốn bỏ phần tử thiếu, đó là một phép khác và kết quả thông thường là `Array<A>`. Nếu muốn giữ vị trí thiếu, nên giữ `Array<Option<A>>`.

Đoạn mã dùng mảng cục bộ được cập nhật, nhưng không sửa dữ liệu đầu vào và không tác động ra ngoài. Với giá trị đầu vào hợp lệ, hàm cho kết quả xác định. Đó là ví dụ dùng **đột biến cục bộ có kiểm soát** để tránh sao chép accumulator không cần thiết.

### 11.3. `traverse`: vừa biến đổi vừa thu ngữ cảnh

Thay vì có sẵn `Array<Option<A>>`, ta có `Array<string>` và hàm parse mỗi chuỗi thành `Option<number>`:

```ts
function parsePositiveInt(text: string): Option<number> {
  const n = Number(text);
  return Number.isSafeInteger(n) && n > 0 ? some(n) : none;
}
```

`map` thông thường tạo danh sách các Option:

```ts
const parsedEach = ["12", "7", "bad"].map(parsePositiveInt);
// [some(12), some(7), none]
```

`traverse` tạo một **Option của danh sách kết quả**:

```ts
function traverseOptionArray<A, B>(
  items: ReadonlyArray<A>,
  f: (item: A) => Option<B>,
): Option<ReadonlyArray<B>> {
  const result: B[] = [];

  for (const item of items) {
    const mapped = f(item);
    if (mapped.kind === "none") return none;
    result.push(mapped.value);
  }

  return some(result);
}

traverseOptionArray(["12", "7"], parsePositiveInt);
// some([12, 7])

traverseOptionArray(["12", "bad"], parsePositiveInt);
// none
```

Với callback thuần và có kết thúc, kết quả tương đương `sequenceOptionArray(items.map(f))`. Nhưng `items.map(f)` thực thi `f` cho **mọi phần tử** trước khi `sequence` chạy; còn `traverseOptionArray` có thể dừng sớm khi gặp `none`. Nếu `f` có tác dụng phụ hoặc không kết thúc, hai cách viết có thể khác nhau về thời điểm và số lần thực thi; không nên áp luật đại số máy móc cho callback không thuần.

## 12. Lồng `Result`: lỗi từng phần tử và lỗi toàn bộ

`Array<Result<A,E>>` cho phép **mỗi dòng** có lỗi riêng; `Result<Array<A>,E>` biểu diễn **cả phép xử lý** thành công hoặc lỗi. Một phép `sequence` có thể chuyển giữa hai dạng theo chính sách fail-fast:

```ts
function sequenceResultArray<A, E>(
  rows: ReadonlyArray<Result<A, E>>,
): Result<ReadonlyArray<A>, E> {
  const values: A[] = [];

  for (const row of rows) {
    if (row.kind === "err") return row;
    values.push(row.value);
  }

  return ok(values);
}

const rows: ReadonlyArray<Result<number, string>> = [
  ok(10),
  err("row-2-invalid"),
  ok(30),
];

sequenceResultArray(rows);
// err("row-2-invalid")
```

**Lỗi đầu tiên theo thứ tự danh sách** được giữ lại, các dòng thành công không được trả khi đã gặp lỗi. Nếu nghiệp vụ muốn **thu tất cả lỗi** để người dùng sửa trong một lượt, cần accumulator hoặc kiểu kết quả **tích lũy lỗi**; `sequenceResultArray` kiểu fail-fast chưa đáp ứng yêu cầu.

Vì thứ tự mảng quyết định lỗi đầu tiên, việc đảo thứ tự kiểm tra có thể thay đổi lỗi được hiển thị. Luật Functor không cho phép tự ý tráo thứ tự các phép kiểm tra và các tác dụng phụ.

## 13. Bất biến dữ liệu, hiệu năng và đánh giá lười

### 13.1. `map` không tự bảo đảm hàm thuần

```ts
let calls = 0;

const source: ReadonlyArray<Option<number>> = [
  none,
  some(2),
  some(5),
];

const observed = mapArrayOption(source, (n) => {
  calls += 1;
  return n * 10;
});

// calls === 2
```

Mã giúp thấy rõ số lần gọi callback, nhưng hàm biến đổi đang **sửa biến bên ngoài**, nên không thuần. Với các hàm thuần có kết thúc, việc gộp các phép `map` được hỗ trợ bởi luật Functor; với hàm có log/I/O/trạng thái, thay đổi cấu trúc pipeline có thể đổi số lần và thứ tự hiệu ứng.

### 13.2. `Readonly` không đồng nghĩa bất biến sâu

```ts
type Person = Readonly<{
  name: string;
  tags: ReadonlyArray<string>;
}>;

const persons: ReadonlyArray<Option<Person>> = [
  some({ name: "Lan", tags: ["admin"] }),
];

const renamed = mapArrayOption(
  persons,
  (person): Person => ({
    ...person,
    name: person.name.toUpperCase(),
  }),
);
```

`map` tạo mảng mới và wrapper `some` mới, nhưng phép trải `{ ...person }` chỉ sao chép một tầng; `tags` có thể vẫn chia sẻ tham chiếu với dữ liệu cũ. `Readonly` chỉ hỗ trợ kiểm tra kiểu tại lúc biên dịch TypeScript, không đóng băng đối tượng lúc chạy. Nếu hệ thống có tham chiếu mutable khác, phải thiết kế snapshot và quyền sửa phù hợp.

### 13.3. Mỗi lớp có thời điểm đánh giá riêng

- `Array.map` trong JavaScript thường thực thi callback đồng bộ khi được gọi.
- `mapOption` chỉ thực thi callback ở `some`.
- `mapResult` chỉ thực thi callback ở `ok`.
- `Promise.then` chờ kết quả fulfilled; request có thể đã bắt đầu từ trước.
- Generator/iterator có thể tạo phần tử theo nhu cầu, nhưng **không tự ghi nhớ mọi phần tử đã tạo**.

Do đó lồng Functor không tự quyết định eager hay lazy. Đưa một hàm đọc thời gian hoặc trạng thái mutable vào callback có thể khiến kết quả phụ thuộc lúc ép đánh giá. Khi cần suy luận về kết quả, hãy dùng các hàm thuần và chuyển phụ thuộc bên ngoài thành đầu vào tường minh.

### 13.4. Chọn mức trừu tượng theo yêu cầu

Hai lần `map` trên mảng lớn có thể tạo hai mảng trung gian; gộp các phép biến đổi thuần thành một lần có thể giảm bộ nhớ tạm và số lượt duyệt. Nhưng một helper trừu tượng cho bốn lớp `F<G<H<I<A>>>>` cũng có thể làm mã khó hiểu nếu nhóm phát triển không dùng chúng thường xuyên. Ưu tiên đặt tên phép biến đổi theo **ý nghĩa nghiệp vụ**, kiểm tra hiệu năng bằng dữ liệu đại diện, và giữ mức trừu tượng vừa đủ.

## 14. Ứng dụng thực tế: hiển thị đơn hàng có vị trí thiếu

Giả sử một UI cần hiển thị đơn hàng nhận từ API; API có thể thất bại, trong khi một số vị trí không có dữ liệu đơn.

Kiểu kết quả có thể là:

```text
Promise<Result<ReadonlyArray<Option<Order>>, LoadError>>
```

Thiết kế theo các ranh giới:

1. **Lớp I/O** lấy dữ liệu, quản lý timeout, request, retry và chuyển lỗi thành một hợp đồng thống nhất.
2. **Lớp xác thực** kiểm tra dữ liệu nhận từ bên ngoài trước khi gọi đó là `Order` hợp lệ.
3. **Lõi nghiệp vụ thuần** định nghĩa `toOrderView` cùng phép map qua các ngữ cảnh tương ứng.
4. **Lớp hiển thị** phân biệt request lỗi, danh sách rỗng, vị trí thiếu và đơn hàng hợp lệ.

Kết quả là dữ liệu được biến đổi mà không tự che giấu lỗi hoặc mất vị trí trong danh sách. Nếu lớp ngữ cảnh quá sâu đối với nhu cầu thực, có thể thay bằng một kiểu trạng thái nghiệp vụ được đặt tên cụ thể, ví dụ `Loading | LoadFailed | LoadedRows`. Quyết định về hình thức kiểu phải phục vụ cách sản phẩm xử lý trạng thái chứ không nhằm tối đa hóa số lớp Functor.

Liên hệ với tư duy **functional core, imperative shell**: lõi thuần thực hiện ánh xạ nội dung; lớp ngoài chịu trách nhiệm I/O và tác dụng phụ. Việc có `Promise`, `Result` và `Option` giúp phân biệt loại ngữ cảnh, nhưng không tự đảm bảo ứng dụng đã xử lý đúng giao dịch, retry hay lỗi mạng.

## 15. Những nhầm lẫn thường gặp

### Nhầm 1 — `map` ở lớp ngoài đã xử lý giá trị trong cùng

`measurements.map((x) => x)` vẫn trả `Array<Option<number>>`. Muốn nhân số bên trong phải đi qua `mapOption`.

### Nhầm 2 — Đảo các lớp ngữ cảnh không thay đổi gì

`Array<Option<A>>` giữ trạng thái thiếu **theo từng vị trí**; `Option<Array<A>>` giữ trạng thái thiếu **của cả danh sách**. Hai kiểu không thay thế tùy tiện.

### Nhầm 3 — `flatMap` luôn giải quyết mọi kiểu lồng

`flatMapOption` dùng để nối các bước trả `Option` và gỡ một lớp Option, không tự biến mảng các Option thành Option của mảng. `sequence` và `traverse` giải quyết những bài toán khác.

### Nhầm 4 — Bỏ lỗi trong `Result` là một phép `map` hợp lệ

`mapResult` giữ nhánh `err`. Nếu muốn chuyển lỗi thành giá trị mặc định, phải có một bước phục hồi **có tên và chính sách nghiệp vụ rõ ràng**; không xóa thông tin lỗi một cách ngầm định.

### Nhầm 5 — `Promise<Result<A,E>>` chỉ có một loại lỗi

Promise có thể reject, trong khi Result có thể là `err`. Chúng cần được phân loại ở ranh giới ứng dụng.

### Nhầm 6 — Cứ viết `map` là chương trình tự thuần và bất biến

Callback vẫn có thể sửa biến ngoài hoặc object bên trong. `ReadonlyArray` và `Readonly` chỉ hỗ trợ kiểm tra kiểu; purity và bất biến runtime cần dựa trên hành vi thực sự của chương trình.

## 16. Bài tập thực hành

### Bài 1 — Biến đổi qua `Array<Option<number>>`

```ts
const scores: ReadonlyArray<Option<number>> = [
  some(6),
  none,
  some(9),
];
```

Yêu cầu: nhân điểm với `10` nhưng giữ vị trí thiếu. Kết quả mong đợi là `[some(60), none, some(90)]`.

Gợi ý:

```ts
const scaled = scores.map((opt) =>
  mapOption(opt, (n) => n * 10),
);
```

Giải thích vì sao `scores.map((n: number) => n * 10)` không phù hợp kiểu đầu vào.

### Bài 2 — Danh sách thiếu khác danh sách rỗng

Cho:

```ts
const a: Option<ReadonlyArray<number>> = none;
const b: Option<ReadonlyArray<number>> = some([]);
```

Dùng `mapOptionArray` để nhân đôi từng phần tử. Dự đoán cả hai kết quả, rồi giải thích tại sao `none` và `some([])` không nên bị gộp chung.

### Bài 3 — Kết quả thành công nhưng không có dữ liệu

```ts
const x: Result<Option<number>, string> = ok(some(5));
const y: Result<Option<number>, string> = ok(none);
const z: Result<Option<number>, string> = err("offline");
```

Áp dụng `(n) => n + 1` qua hai lớp. Kết quả mong đợi: `ok(some(6))`, `ok(none)`, `err("offline")`.

### Bài 4 — Chuyển `Array<Option<A>>` thành `Option<Array<A>>`

Dự đoán kết quả của:

```ts
sequenceOptionArray([some(1), some(2)]);
sequenceOptionArray([some(1), none, some(3)]);
sequenceOptionArray([]);
```

Đáp án: `some([1,2])`, `none`, `some([])`. Tại sao `some([])` là hợp lý với chính sách “tất cả phần tử đều có mặt”?

### Bài 5 — Chọn đúng phép biến đổi

| Đầu vào và kết quả mong muốn | Công cụ phù hợp |
| --- | --- |
| `Option<number> → Option<string>` với `number → string` | `mapOption` |
| `Option<Option<number>> → Option<number>` | `flatMap` hoặc join |
| `Array<Option<number>> → Option<Array<number>>` | `sequence` |
| `Array<string> → Option<Array<number>>` bằng parser trả Option | `traverse` |
| `Promise<Result<Order,E>> → Promise<Result<View,E>>` | `mapPromise` kết hợp `mapResult` |

### Bài 6 — Kiểm tra luật Functor hợp thành

Với `nested = [some(3), none, some(7)]`, `f(n) = n + 2`, `g(n) = n * 3`, chứng minh:

```text
mapArrayOption(mapArrayOption(nested, f), g)
    =
mapArrayOption(nested, x => g(f(x)))
```

Hai phía phải có nội dung `[some(15), none, some(27)]`. Lý do hình thức là luật composition của cả Array lẫn Option, không chỉ vì ba giá trị mẫu tình cờ giống nhau.

### Bài 7 — Kiến trúc nhập dữ liệu

Một ứng dụng nhập CSV muốn **hiển thị mọi lỗi kiểm tra** của 1.000 dòng, chỉ ghi dữ liệu khi tất cả dòng hợp lệ.

Bạn sẽ giữ `Array<Result<Row, ValidationError>>` trong lúc kiểm tra hay chuyển ngay thành `Result<Array<Row>, ValidationError>`? Nếu dùng `sequenceResultArray` fail-fast của bài, những lỗi nào sẽ không được trả? Hãy đề xuất cách tích lũy lỗi kèm số dòng, xác định phần nào là hàm thuần và phần nào cần truy cập I/O.

### Câu hỏi tự đánh giá

1. Làm thế nào nâng `f: A → B` thành `F<G<A>> → F<G<B>>`?
2. Luật identity của `F` và `G` giúp chứng minh identity của Functor hợp thành ra sao?
3. Luật composition có cho phép tráo thứ tự `f` và `g` không?
4. Vì sao `Option<Array<A>>` không biểu diễn trực tiếp được “vị trí thứ hai thiếu”?
5. `Result<Option<A>,E>` khác `Option<Result<A,E>>` về các trạng thái nghiệp vụ thế nào?
6. Vì sao Promise rejection không tự thành `Result.err` khi gọi `mapResult`?
7. `flatMap` và `sequence` giải quyết hai loại lồng nhau khác nhau ở đâu?
8. Vì sao `sequenceOptionArray([])` trả `some([])` theo chính sách đã chọn?
9. Trong tình huống nào `traverseOptionArray` dừng sớm và khác `array.map(f)` rồi `sequence` về số lần gọi callback?
10. Điều kiện gì cho phép gộp hai lượt `map` qua nhiều lớp mà vẫn giữ ngữ nghĩa?

## 17. Nắm vững lớp bao trước khi tối ưu pipeline

Công thức trọng tâm:

```text
f                   : A → B
mapG(f)             : G<A> → G<B>
mapF(mapG(f))       : F<G<A>> → F<G<B>>
```

Với nhiều lớp hơn, tiếp tục **map qua lớp ngoài, rồi lớp trong** cho đến khi chạm đúng kiểu giá trị cần biến đổi. Khi các lớp là Functor hợp lệ và hàm biến đổi thuần, cấu trúc hợp thành vẫn bảo toàn luật đồng nhất và hợp thành.

Nhưng **thứ tự lớp cũng là ý nghĩa của dữ liệu**. Một danh sách các giá trị thiếu khác một danh sách có thể không tồn tại; lỗi một dòng khác lỗi cả request; bất đồng bộ khác giá trị đã sẵn sàng. `map` biến đổi trong khi giữ ngữ cảnh; `flatMap` gỡ một lớp ngữ cảnh cùng loại khi nối bước; `sequence`/`traverse` chuyển và thu ngữ cảnh theo chính sách rõ ràng.

Hiểu được những khác biệt này giúp vận dụng Functional Programming trong thiết kế phần mềm: giữ dữ liệu bất biến, không che giấu lỗi hoặc mất thông tin, kiểm soát tác dụng phụ ở ranh giới, và chọn các hàm bậc cao có hợp đồng đúng với nghiệp vụ.
