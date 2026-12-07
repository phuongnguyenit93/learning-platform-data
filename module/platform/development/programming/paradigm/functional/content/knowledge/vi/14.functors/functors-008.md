# Nhận diện lợi ích thực tế của Functor mà không lạm dụng thuật ngữ

Khi xử lý danh sách sản phẩm, một người dùng có thể chưa tồn tại, một phép tính có thể thất bại hoặc một yêu cầu mạng chưa hoàn tất, ta thường muốn làm cùng một việc: **biến đổi giá trị thành một giá trị khác nhưng giữ cách dữ liệu được tổ chức**. Chẳng hạn, đổi từng sản phẩm thành tên hiển thị, đổi giá trị có thể thiếu thành chuỗi viết hoa, hoặc đổi kết quả đọc dữ liệu thành thông tin phục vụ giao diện.

Đó là trực giác hữu ích nhất của **Functor** trong lập trình hàm: *đưa một hàm biến đổi thông thường vào bên trong một ngữ cảnh mà không tự tay tháo và lắp lại ngữ cảnh ấy ở mọi bước*. Những từ như *Functor*, *map* và *composition* có giá trị khi giúp người lập trình phát hiện quy luật, đơn giản hóa mã và kiểm tra khả năng tái cấu trúc. Nếu chỉ dùng thuật ngữ để mô tả một phép `map` mảng quen thuộc mà không cải thiện hiểu biết hoặc thiết kế, thuật ngữ ấy không đem lại lợi ích thực tế.

Bài học thuộc chương **Functor** của module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và các kiểu diễn đạt sự vắng mặt, thất bại hoặc tính toán bất đồng bộ. Mục tiêu là **nhận diện khi nào khái niệm Functor giúp giải quyết vấn đề**, hiểu hai định luật cốt lõi và biết khi nào một hàm bình thường sẽ đủ rõ ràng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích bằng ngôn ngữ đơn giản ý nghĩa của `map` trên một **ngữ cảnh chứa giá trị**.
2. Nhận diện cách biến đổi trên `Array`, `Option`, `Result` và `Promise`, đồng thời phân biệt đặc điểm thực thi của từng cấu trúc.
3. Phát biểu hai định luật **identity** và **composition**, và giải thích chúng giúp ích gì cho việc chỉnh sửa mã.
4. Phân biệt `map`, `filter`, `flatMap` và hàm xử lý lỗi hoặc cung cấp giá trị dự phòng.
5. Đặt phần tính toán nghiệp vụ vào hàm thuần, để từng cấu trúc quản lý phần ngữ cảnh riêng.
6. Tránh những cách sử dụng mang tính hình thức: wrapper không cần thiết, callback có tác dụng phụ, lồng ngữ cảnh vô tội vạ và trừu tượng hóa khi chưa có nhu cầu.
7. Chọn API cụ thể, tên hàm dễ hiểu và mức trừu tượng phù hợp với mã TypeScript/JavaScript đang viết.

## 2. Vấn đề thực tế: cùng một phép đổi giá trị, nhiều ngữ cảnh

Giả sử quy tắc nghiệp vụ là chuyển giá gốc sang giá có thuế VAT 10%:

```ts
function addVat(priceVnd: number): number {
  return Math.round(priceVnd * 1.1);
}
```

Nếu có đúng một mức giá, gọi hàm là đủ:

```ts
const afterVat = addVat(100_000); // 110_000
```

Nhưng dữ liệu thực tế có nhiều dạng:

| Dữ liệu đang có | Bài toán cần giải quyết | Điều người viết mã muốn giữ |
| --- | --- | --- |
| `number[]` | Áp dụng quy tắc cho từng mức giá | Danh sách và thứ tự phần tử |
| `Option<number>` | Có giá thì tính, không có thì giữ trạng thái không có | Hai trường hợp `some` / `none` |
| `Result<number, Error>` | Thành công thì tính, lỗi thì truyền tiếp lỗi | Trường hợp thành công hoặc lỗi |
| `Promise<number>` | Khi số tiền sẵn sàng thì tính | Kết quả bất đồng bộ và đường từ chối |

Thay vì viết lại quy tắc VAT cho từng trường hợp, ta dùng **một hàm thuần** `addVat: number → number`, rồi áp dụng nó bằng thao tác biến đổi thích hợp của từng cấu trúc.

```ts
const prices = [100_000, 200_000];
const pricesWithVat = prices.map(addVat);
// [110_000, 220_000]
```

Điều đáng chú ý là `map` biến đổi **các giá trị bên trong**, trong khi trách nhiệm “có bao nhiêu phần tử”, “có lỗi không” hoặc “khi nào giá trị đến” vẫn thuộc về cấu trúc đang chứa dữ liệu.

## 3. Mô hình tối thiểu: `map` biến đổi bên trong ngữ cảnh

Ở mức khái niệm, một Functor `F` có thao tác:

\[
\operatorname{map}_F : (A \to B) \to (F<A> \to F<B>)
\]

Có thể đọc như sau:

> Nếu biết biến đổi một giá trị kiểu `A` thành kiểu `B`, ta có cách biến đổi một giá trị trong ngữ cảnh `F<A>` thành một giá trị trong ngữ cảnh `F<B>`.

Trong TypeScript, dạng ý tưởng:

```ts
// Mô tả các kiểu đặc thù, không phải một interface Functor
// tổng quát có thể áp dụng trực tiếp cho mọi kiểu F trong TypeScript.

// Array<A>  + (A -> B) => Array<B>
// Option<A> + (A -> B) => Option<B>
// Result<A, E> + (A -> B) => Result<B, E>
// Promise<A> + (A -> B) => Promise<B>
```

`F` không có nghĩa lúc nào cũng là “hộp chứa một phần tử”. Danh sách có thể chứa nhiều phần tử; Option có thể không có phần tử; Result mang cả nhánh lỗi; Promise mô tả một kết quả đến sau hoặc bị từ chối. Ở các Functor khác, `F<A>` còn có thể biểu diễn môi trường đọc, cấu trúc cây hoặc phép tính có ngữ cảnh đặc biệt.

**Điểm chung** nằm ở **quy tắc ánh xạ** và các **định luật** của nó. Cách cài đặt `map`, chi phí xử lý và hành vi thực thi khác nhau giữa các cấu trúc.

### Điều Functor không tự làm

`map` không có nghĩa là:

- **Lọc phần tử:** loại phần tử thường thuộc nhiệm vụ của `filter`, hoặc một phép biến đổi có khả năng bỏ phần tử được định nghĩa riêng.
- **Nối phẳng các ngữ cảnh:** nếu callback trả về ngữ cảnh mới, `map` thông thường giữ nguyên lớp lồng; `flatMap`/`chain` mới thực hiện kết hợp có làm phẳng.
- **Xử lý lỗi hoặc chọn giá trị dự phòng:** ánh xạ trên Result thường giữ nguyên nhánh lỗi; muốn hồi phục cần thao tác khác.
- **Thực thi lười:** `Array.map` tính ngay; `Promise.then` đăng ký biến đổi cho kết quả tương lai; khái niệm Functor không quyết định chiến lược đánh giá.
- **Bảo đảm hàm callback không có tác dụng phụ:** thư viện có thể nhận bất kỳ callback nào, nhưng việc dùng quy luật đại số để suy luận an toàn thường đòi callback thuần.

## 4. Hai định luật giúp `map` đáng tin cậy

Điều làm Functor trở thành khái niệm đại số thay vì chỉ một hàm tiện ích tên `map` là **các định luật**.

### 4.1. Identity: không đổi giá trị thì không đổi cấu trúc theo nghĩa quan sát

Hàm đồng nhất:

\[
id(x) = x
\]

Định luật:

\[
\operatorname{map}(id, fa) = fa
\]

Nghĩa là ánh xạ bằng hàm không làm thay đổi giá trị phải cho **kết quả tương đương** với cấu trúc ban đầu.

```ts
const numbers = [2, 4, 6];
const sameValues = numbers.map((x) => x);

// Hai mảng có cùng các phần tử theo thứ tự:
console.log(sameValues); // [2, 4, 6]

// Nhưng là hai đối tượng mảng khác nhau:
console.log(sameValues === numbers); // false
```

Định luật nói về **bằng nhau theo ý nghĩa của cấu trúc**, chẳng hạn cùng phần tử theo thứ tự đối với mảng thông thường; nó không nhất thiết nói về **cùng tham chiếu đối tượng** trong JavaScript. Các cấu trúc khác cần có cách kiểm tra tính tương đương phù hợp.

### 4.2. Composition: ánh xạ liên tiếp tương đương hợp thành hàm

Cho hai hàm thuần `f: A → B` và `g: B → C`:

\[
\operatorname{map}(g, \operatorname{map}(f, fa))
=
\operatorname{map}(g \circ f, fa)
\]

Ở đây `g ∘ f` nghĩa là chạy `f` trước rồi chạy `g`:

```ts
const prices = [100, 200, 300];

const addFee = (price: number): number => price + 20;
const format = (price: number): string => String(price) + " VND";

const stepByStep = prices.map(addFee).map(format);

const composed = prices.map(
  (price) => format(addFee(price)),
);

console.log(stepByStep); // ["120 VND", "220 VND", "320 VND"]
console.log(composed);   // ["120 VND", "220 VND", "320 VND"]
```

Định luật cho phép ta **ghép hai bước biến đổi thuần thành một bước** hoặc tách một bước thành nhiều bước có tên rõ, tùy cách viết dễ đọc và hiệu năng mong muốn.

Với `Array.map`, viết một lượt có thể tránh cấp phát mảng trung gian. Nhưng không nên máy móc hợp nhất mọi phép `map`; nhiều bước ngắn có thể dễ hiểu hơn và chi phí thực tế có thể không đáng kể.

### Khi nào không được suy ra hai cách đều tương đương?

Nếu callback có **tác dụng phụ**, số lần hoặc thứ tự chạy callback có thể thay đổi:

```ts
const trace: string[] = [];

const f = (x: number): number => {
  trace.push("f(" + x + ")");
  return x + 1;
};

const g = (x: number): number => {
  trace.push("g(" + x + ")");
  return x * 2;
};

const input = [1, 2];

// input.map(f).map(g) tạo dấu vết:
// f(1), f(2), g(2), g(3)

// input.map((x) => g(f(x))) tạo dấu vết:
// f(1), g(2), f(2), g(3)
```

Hai cách có thể cho cùng mảng kết quả nhưng **khác log**. Nếu log hoặc hiệu ứng là một phần hành vi phải bảo toàn, việc hợp nhất không còn là phép thay thế tương đương toàn bộ chương trình.

**Bài học:** Các định luật Functor được dùng chắc chắn nhất cho **phép biến đổi thuần**, trên một khái niệm tương đương giá trị đã xác định. Một API được đặt tên `map` không tự đảm bảo mọi callback đều thỏa định luật khi quan sát tác dụng phụ.

## 5. Array: trường hợp dễ nhận ra nhất

Danh sách có phép `map` trực tiếp trong JavaScript:

```ts
type Order = Readonly<{
  id: string;
  subtotalVnd: number;
}>;

const orders: readonly Order[] = [
  { id: "A01", subtotalVnd: 100_000 },
  { id: "A02", subtotalVnd: 200_000 },
];

const summaries = orders.map((order) => ({
  label: "Đơn " + order.id,
  amountVnd: addVat(order.subtotalVnd),
}));

// [
//   { label: "Đơn A01", amountVnd: 110000 },
//   { label: "Đơn A02", amountVnd: 220000 }
// ]
```

Ở đây, `map` tập trung vào một việc: **mỗi đơn hàng trở thành một bản tóm tắt**. Người đọc không cần quan tâm chỉ số, biến tích lũy, phép `push` hoặc cách tạo mảng mới.

Với một **mảng thông thường, không có lỗ**, `map` tạo một mảng mới có cùng độ dài và các vị trí tương ứng. Với *sparse array* có lỗ, callback bỏ qua các vị trí không có phần tử và cấu trúc lỗ được giữ lại; quy tắc này quan trọng khi kiểm tra định luật theo ngữ nghĩa mảng JavaScript. `map` không làm sâu dữ liệu thành bất biến: nếu callback chỉnh sửa đối tượng đầu vào, việc tạo mảng mới không xóa tác dụng phụ đó.

### Đừng dùng `map` để chỉ thực hiện hiệu ứng

```ts
const invoices = ["A01", "A02"];

// Khó hiểu: tạo một mảng kết quả undefined rồi bỏ đi.
invoices.map((id) => {
  console.log("In hóa đơn", id);
});

// Rõ ý định thực thi thao tác cho từng phần tử:
invoices.forEach((id) => {
  console.log("In hóa đơn", id);
});
```

`map` phù hợp khi **giá trị mới** là mục tiêu. Với I/O, `forEach` hoặc vòng lặp có kiểm soát lỗi và thứ tự rõ ràng có thể trực tiếp hơn. Nếu muốn tính tổng, `reduce`/`fold` phù hợp. Nếu muốn chỉ giữ phần tử thỏa điều kiện, `filter` phù hợp.

### Cẩn thận với callback nhận thêm tham số

`Array.map` truyền cho callback ba tham số: `(value, index, array)`. Dùng trực tiếp một hàm nhiều tham số có thể làm thay đổi ý nghĩa:

```ts
const values = ["10", "11", "12"];

console.log(values.map(parseInt));
// [10, NaN, 1]
// parseInt nhận index làm radix: parseInt("11", 1) => NaN,
// parseInt("12", 2) => 1.

console.log(values.map((text) => Number.parseInt(text, 10)));
// [10, 11, 12]
```

Định luật Functor thường được diễn đạt với **hàm một đối số** `A → B`. Khi dùng API JavaScript thực tế, nên chủ động tạo callback một đối số nếu hàm đích có thêm tham số tùy chọn ảnh hưởng hành vi.

## 6. Option: biến đổi giá trị có thể vắng mặt

Trong ứng dụng, không phải giá trị nào cũng tồn tại. Một người dùng có thể chưa có biệt danh, một hồ sơ có thể chưa chứa địa chỉ hoặc truy vấn có thể không tìm thấy bản ghi.

Nếu kiểm tra `null` ở mọi phép biến đổi, mã dễ lặp:

```ts
function normalizeName(name: string | null): string | null {
  if (name === null) return null;

  const trimmed = name.trim();
  return trimmed.toUpperCase();
}
```

**Option** mô hình hóa rõ hai trường hợp: `some(value)` và `none`. Ta có thể cài đặt đơn giản trong TypeScript:

```ts
type Option<T> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: T }>;

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}

function none<T = never>(): Option<T> {
  return { kind: "none" };
}

function mapOption<A, B>(
  option: Option<A>,
  fn: (value: A) => B,
): Option<B> {
  if (option.kind === "none") return none();
  return some(fn(option.value));
}
```

Sử dụng:

```ts
const nickname: Option<string> = some("  an  ");
const missing: Option<string> = none();

const normalize = (value: string): string =>
  value.trim().toUpperCase();

console.log(mapOption(nickname, normalize));
// { kind: "some", value: "AN" }

console.log(mapOption(missing, normalize));
// { kind: "none" }
```

**Lợi ích thực tế:** Quy tắc `normalize` không cần biết cách biểu diễn sự vắng mặt. `mapOption` thực hiện phần kiểm tra `some`/`none` một lần ở ranh giới của cấu trúc. Nhờ đó, các quy tắc tính toán dễ dùng lại và dễ kiểm thử riêng.

### Ánh xạ không tự chọn giá trị dự phòng

`mapOption` giữ `none` thành `none`. Nếu giao diện cần một chuỗi cuối cùng, chọn giá trị dự phòng ở **bước tiêu thụ**:

```ts
function getOrElse<T>(option: Option<T>, fallback: T): T {
  return option.kind === "some" ? option.value : fallback;
}

const label = getOrElse(mapOption(missing, normalize), "CHƯA CÓ TÊN");
// "CHƯA CÓ TÊN"
```

Một giá trị hợp lệ như `0`, `false` hay `""` vẫn có thể được bọc trong `some`; không nên đánh đồng chúng với `none`. Nếu đầu vào đã dùng `null`/`undefined`, có thể chuyển thành Option tại ranh giới và sau đó làm việc với cấu trúc rõ ràng:

```ts
function fromNullable<T>(
  value: T | null | undefined,
): Option<T> {
  return value == null ? none() : some(value);
}

const count = fromNullable(0);
console.log(mapOption(count, (n) => n + 1));
// { kind: "some", value: 1 }
```

### Định luật Option có ý nghĩa gì?

- `mapOption(option, x => x)` giữ nguyên `some`/`none` và giá trị bên trong.
- `mapOption(mapOption(option, f), g)` tương đương `mapOption(option, x => g(f(x)))` đối với các phép tính thuần.

Do đó, có thể viết các bước rõ ràng và chỉnh lại cách hợp thành mà không viết lại logic “nếu không có thì bỏ qua” ở từng nơi.

## 7. Result: biến đổi nhánh thành công, giữ nhánh lỗi

**Result** mô hình hóa phép tính có thể thành công hoặc thất bại. Một cấu trúc đơn giản:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function mapResult<A, B, E>(
  result: Result<A, E>,
  fn: (value: A) => B,
): Result<B, E> {
  if (result.ok === false) {
    return { ok: false, error: result.error };
  }

  return { ok: true, value: fn(result.value) };
}
```

Khi có dữ liệu hợp lệ, `mapResult` biến đổi giá trị; khi đã có lỗi, nó **không gọi callback** và giữ nguyên thông tin lỗi.

```ts
function parseQuantity(raw: string): Result<number, string> {
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 0) {
    return { ok: false, error: "Số lượng không hợp lệ" };
  }

  return { ok: true, value };
}

const valid = mapResult(parseQuantity("3"), (q) => q * 25_000);
const invalid = mapResult(parseQuantity("-2"), (q) => q * 25_000);

console.log(valid);
// { ok: true, value: 75000 }

console.log(invalid);
// { ok: false, error: "Số lượng không hợp lệ" }
```

Có hai lợi ích rõ:

1. **Tách tính toán khỏi quản lý lỗi:** Hàm `q => q * 25_000` chỉ biết tính số tiền; `mapResult` quyết định có nên thực hiện nó không.
2. **Giữ thông tin lỗi:** Không cần biến kết quả lỗi thành số mặc định tùy tiện, tránh che giấu dữ liệu không hợp lệ.

Nếu cần thay đổi **nhánh lỗi**, đó là một thao tác khác, thường được gọi `mapError`. Nếu cần **xử lý lỗi và thử cách khác**, hãy sử dụng hàm hồi phục hoặc đối sánh hai nhánh. `mapResult` không tự bắt lỗi ném ra từ callback; nếu callback ném exception, cần mô hình hóa hoặc xử lý exception theo hợp đồng riêng.

### Ví dụ: kết hợp tên hiển thị với dữ liệu hợp lệ

```ts
type User = Readonly<{ firstName: string; lastName: string }>;

function displayName(user: User): string {
  return (user.firstName + " " + user.lastName).trim();
}

const lookup: Result<User, string> = {
  ok: true,
  value: { firstName: "Ngọc", lastName: "Anh" },
};

const rendered = mapResult(lookup, displayName);
// { ok: true, value: "Ngọc Anh" }
```

Hàm `displayName` chỉ có trách nhiệm biến `User` thành `string`. Nó dùng được cho người dùng đơn lẻ, một `Array<User>`, `Option<User>` hay `Result<User,E>` mà không phải chỉnh sửa logic nghiệp vụ.

## 8. Promise: biến đổi kết quả sẽ có trong tương lai

Với Promise, phép biến đổi một giá trị thành một giá trị khác thường được diễn đạt bằng `then`:

```ts
async function fetchDisplayName(): Promise<string> {
  // Mô phỏng giá trị bất đồng bộ.
  return "  BÌNH  ";
}

const normalizedName: Promise<string> =
  fetchDisplayName().then((name) => name.trim().toLowerCase());

// Khi promise hoàn thành, giá trị là "bình".
```

Trong phạm vi callback **đồng bộ, thuần**, `then(f)` có thể được hiểu là đưa `f` vào nhánh **fulfilled** của Promise; nhánh bị từ chối được truyền tiếp nếu không có bộ xử lý lỗi.

Có thể viết hàm tên `mapPromise` để nhấn mạnh thao tác:

```ts
function mapPromise<A, B>(
  pending: Promise<A>,
  fn: (value: A) => B,
): Promise<B> {
  return pending.then(fn);
}

const amount: Promise<number> = Promise.resolve(100_000);
const withVat = mapPromise(amount, addVat);
// Promise cuối cùng fulfilled với 110_000.
```

**Không nên suy ra rằng Promise đợi đến khi gọi `then` mới bắt đầu công việc.** Nhiều thao tác bất đồng bộ được khởi động **ngay khi hàm tạo Promise được gọi**. `then` chỉ đăng ký chuỗi phản ứng cho trạng thái hoàn thành; bản thân nó không bảo đảm đánh giá lười.

Một điểm kỹ thuật quan trọng: `Promise.prototype.then` có cơ chế **đồng hóa Promise/thenable** khi callback trả về một giá trị giống Promise. Vì vậy, `then` vừa có thể diễn đạt việc ánh xạ kết quả đồng bộ, vừa có thể diễn đạt sự kết hợp các phép tính bất đồng bộ. Khi phân tích luật Functor, hãy giới hạn `fn` ở các phép biến đổi giá trị phù hợp và xét tương đương quan sát theo kết quả, vì thời điểm thực thi, side effect và cách xử lý lỗi không thể bỏ qua.

### Ánh xạ một mảng bằng hàm bất đồng bộ cho ra gì?

```ts
async function loadScore(id: number): Promise<number> {
  return id * 10;
}

const promises = [1, 2, 3].map(loadScore);
// Promise<number>[], không phải number[].

const scores = await Promise.all(promises);
// number[] = [10, 20, 30]
```

`Array.map` **không tự chờ** Promise từ callback. `Promise.all` là thao tác phối hợp kết quả bất đồng bộ riêng, có quy tắc thất bại và khởi động công việc riêng. Đây là ví dụ điển hình cho việc hiểu **cấu trúc đầu vào/đầu ra** quan trọng hơn chỉ nhìn tên hàm `map`.

## 9. Map và flatMap: đổi giá trị hay nối ngữ cảnh?

Một callback đơn giản `f: A → B` phù hợp với `map`. Nhưng nếu callback **đã trả về ngữ cảnh**, ta sẽ thấy **ngữ cảnh lồng nhau**.

Với mảng:

```ts
const tokens = ["a b", "c d"];

const nested = tokens.map((text) => text.split(" "));
// [["a", "b"], ["c", "d"]]

const flattened = tokens.flatMap((text) => text.split(" "));
// ["a", "b", "c", "d"]
```

Với Option, ta có cùng tình huống:

```ts
function findCode(text: string): Option<number> {
  const code = Number(text);
  return Number.isSafeInteger(code) && code > 0
    ? some(code)
    : none();
}

const rawCode: Option<string> = some("42");

const nested = mapOption(rawCode, findCode);
// Option<Option<number>>: some(some(42))
```

Nếu ý nghĩa nghiệp vụ là **có một mã hợp lệ hoặc không có mã**, thông thường ta muốn kết quả `Option<number>`. Hãy định nghĩa `flatMapOption`:

```ts
function flatMapOption<A, B>(
  option: Option<A>,
  fn: (value: A) => Option<B>,
): Option<B> {
  return option.kind === "some"
    ? fn(option.value)
    : none();
}

const parsedCode = flatMapOption(rawCode, findCode);
// { kind: "some", value: 42 }
```

Điều này là cầu nối đến **Monad**: một cấu trúc có `flatMap`/`bind` và cách đưa giá trị vào ngữ cảnh theo những định luật phù hợp. Nhưng với bài toán cụ thể, người đọc cần nắm sự khác biệt **“hàm trả giá trị” so với “hàm trả kết quả có ngữ cảnh”** hơn là ghi nhớ một hệ thống thuật ngữ lớn.

| Callback | Thao tác | Kết quả minh họa |
| --- | --- | --- |
| `A → B` | `map` trên `Option<A>` | `Option<B>` |
| `A → Option<B>` | `map` trên `Option<A>` | `Option<Option<B>>` |
| `A → Option<B>` | `flatMapOption` | `Option<B>` |
| `A → B[]` | `map` trên `A[]` | `B[][]` |
| `A → B[]` | `flatMap` trên `A[]` | `B[]` |

**Không phải mọi Functor đều có `flatMap` phù hợp.** Có `map` và hai định luật Functor không tự bảo đảm ta có thể làm phẳng mọi `F<F<A>>`.

## 10. Hai lớp ngữ cảnh: biến đổi đúng tầng

Trong một ứng dụng, ta có thể nhận **danh sách** các kết quả tra cứu, trong đó mỗi kết quả lại có thể **thiếu dữ liệu**:

```ts
type Option<T> =
  | { kind: "none" }
  | { kind: "some"; value: T };

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.kind === "some"
    ? { kind: "some", value: f(option.value) }
    : { kind: "none" };
}

const names: Option<string>[] = [
  { kind: "some", value: " An " },
  { kind: "none" },
  { kind: "some", value: " Bình " },
];

const normalized = names.map((option) =>
  mapOption(option, (name) => name.trim().toUpperCase()),
);

// [
//   { kind: "some", value: "AN" },
//   { kind: "none" },
//   { kind: "some", value: "BÌNH" }
// ]
```

Ở đây có **hai tầng**:

- `Array.map` đi qua từng phần tử của **danh sách**.
- `mapOption` chỉ đi vào nhánh `some` của **mỗi Option**.

Một lỗi thường gặp là cố gọi `names.map((name) => name.trim())` trong khi `name` không phải `string` mà là `Option<string>`. Cần xem chính xác **kiểu đầu vào của callback ở tầng đang biến đổi**.

Không cần đặt tên “Functor composition” cho đoạn mã này trong code ứng dụng nếu `map` lồng nhau đã rõ. Thuật ngữ chỉ hữu ích khi nhóm phát hiện kiểu ghép này lặp lại thường xuyên và muốn giải thích hoặc đóng gói thành một tiện ích chung.

## 11. Lợi ích cụ thể trong thiết kế và bảo trì

### 11.1. Tách quy tắc nghiệp vụ khỏi ngữ cảnh vận chuyển dữ liệu

Nếu quy tắc là `formatMoney: number → string`, ta không cần viết riêng phiên bản xử lý mảng, phiên bản xử lý lỗi hay phiên bản xử lý sự vắng mặt:

```ts
function formatMoney(amountVnd: number): string {
  return amountVnd.toLocaleString("vi-VN") + " đ";
}

const formattedList = [10_000, 25_000].map(formatMoney);
const formattedOption = mapOption(some(15_000), formatMoney);
const formattedResult = mapResult(
  { ok: true, value: 15_000 } as Result<number, string>,
  formatMoney,
);
```

Các hàm `mapOption` và `mapResult` đóng vai trò xử lý ngữ cảnh. Hàm `formatMoney` tập trung vào phép biến đổi số sang chuỗi và có thể được kiểm thử độc lập.

Trong sản phẩm thực tế, định dạng tiền còn liên quan tiền tệ, phân cách hàng nghìn và quy tắc làm tròn. Ví dụ chỉ nhấn mạnh việc tái sử dụng hàm biến đổi.

### 11.2. Làm rõ nhánh nào được xử lý

`mapResult` nói rõ rằng chỉ **giá trị thành công** được biến đổi. `mapOption` nói rõ rằng khi không có giá trị, callback không chạy. `Array.map` cho thấy ta đang dựng một danh sách kết quả mới.

Tư duy này hữu ích khi đọc code: chỉ cần nhìn kiểu `Result<User, Error>` và một lời gọi `mapResult(..., renderUser)`, người đọc hiểu việc thất bại sẽ được truyền qua, không bị thay thành một chuỗi giả.

### 11.3. Tái cấu trúc theo quy luật có kiểm chứng

Định luật composition cho cơ sở để cân nhắc hợp nhất pipeline:

```ts
const normalize = (s: string): string => s.trim();
const capitalize = (s: string): string => s.toUpperCase();

const a = [" a ", " b "].map(normalize).map(capitalize);
const b = [" a ", " b "].map((x) => capitalize(normalize(x)));

// Hai dãy chứa cùng các giá trị theo thứ tự.
```

Khi callback thuần, có thể chọn cách diễn đạt theo nhu cầu đọc hiểu hoặc tránh mảng trung gian. Việc có định luật giúp **giải thích vì sao phép đổi hợp lệ**, thay vì chỉ dựa trên một vài kết quả thử.

### 11.4. Diễn đạt kết quả không có và lỗi bằng kiểu

Option và Result khiến hai tình huống nghiệp vụ quan trọng trở thành **các nhánh có tên và được kiểm tra theo kiểu**. `map` giữ trách nhiệm chuyển đổi giá trị riêng; nơi nào cần chọn giá trị dự phòng hoặc xử lý lỗi thì sử dụng thao tác dành cho nhánh đó. Điều này thường giúp phát hiện việc quên xử lý `none` hoặc nhánh lỗi sớm hơn.

## 12. Điều gì không phải lợi ích của Functor?

Một số cách suy luận dễ dẫn đến thiết kế quá mức:

**“Có `map` thì hiệu năng sẽ tốt hơn vòng lặp.”** Không chắc. `Array.map` tạo mảng mới và gọi callback cho các phần tử áp dụng; vòng lặp có thể tiết kiệm bộ nhớ hoặc dừng sớm. Generator hoặc iterator có thể phù hợp hơn khi dữ liệu lớn hoặc cần đánh giá lười.

**“Dùng Functor thì tự động tránh được tác dụng phụ.”** Sai. `[1, 2].map(console.log)` vẫn ghi log. Tính thuần là đặc tính của phép biến đổi được chọn và cách quản lý trạng thái, không đến từ tên phương thức.

**“Mọi ngữ cảnh có `map` đều như mảng.”** Sai. Promise có thể bị từ chối; Result giữ nhánh lỗi; Option có thể không chứa giá trị; một số Functor không đại diện cho bộ sưu tập phần tử hữu hạn.

**“Cần viết một interface `Functor` chung cho toàn dự án.”** Không nhất thiết. TypeScript không cung cấp trực tiếp **higher-kinded types** theo dạng tổng quát của các ngôn ngữ có hệ kiểu phù hợp. Có thể mô phỏng bằng encoding hoặc thư viện, nhưng việc đó tăng độ phức tạp đáng kể. Với một ứng dụng chỉ có vài dạng dữ liệu, những hàm cụ thể như `mapOption` và `mapResult` có thể dễ hiểu hơn.

**“Định luật Functor chứng minh mọi phép biến đổi đều bảo toàn nghiệp vụ.”** Không. Định luật chỉ nói cách `map` ứng xử với hàm đồng nhất và hợp thành. Nó không chứng minh công thức thuế đúng, thông tin người dùng hợp lệ, hoặc tác vụ mạng có được gọi đúng lúc hay không.

**“Functor và Monad là hai tên cho cùng một thứ.”** Không. Functor cung cấp cách ánh xạ `A → B` vào ngữ cảnh. Monad thêm khả năng hợp thành các phép tính có dạng `A → F<B>` cùng các định luật riêng. Một cấu trúc có `map` không nhất thiết có phép `flatMap` đúng nghĩa.

## 13. Khi nào nên dùng ngay và khi nào chỉ cần hàm đơn giản?

| Tình huống | Lựa chọn thường rõ ràng | Vì sao |
| --- | --- | --- |
| Có một giá trị `A` và một hàm `A → B` | Gọi hàm trực tiếp | Không có ngữ cảnh cần bảo toàn |
| Có danh sách, cần biến từng phần tử | `Array.map` | Rõ ý định tạo danh sách kết quả |
| Có danh sách, cần loại phần tử | `filter` | Diễn đạt lựa chọn phần tử |
| Có danh sách, chỉ cần tìm một phần tử | `find` hoặc `some` | Có thể dừng sớm |
| Có Option, chỉ đổi giá trị khi tồn tại | `mapOption` hoặc phương thức tương ứng | Giữ `none` và tránh lặp kiểm tra |
| Có Result, chỉ đổi nhánh thành công | `mapResult` | Giữ nguyên lỗi |
| Có Promise, cần đổi kết quả khi hoàn tất | `then` với callback đồng bộ thuần, hoặc `await` | Diễn đạt tính toán bất đồng bộ rõ |
| Callback đã trả về Option/danh sách | `flatMap`/`chain` nếu muốn làm phẳng | Tránh lồng ngữ cảnh không cần thiết |
| Cần gọi API, lưu file, ghi log | Hàm/tầng hiệu ứng rõ ràng | Thứ tự thực thi và xử lý lỗi quan trọng |
| Chỉ có một chỗ dùng cấu trúc đơn giản | Mã cụ thể dễ đọc | Chưa cần tạo abstraction Functor tổng quát |

Có thể dùng trình tự ra quyết định:

1. **Tôi có giá trị đơn hay giá trị trong ngữ cảnh?** Nếu đơn, gọi hàm trực tiếp.
2. **Tôi muốn biến đổi giá trị bên trong mà giữ ngữ cảnh?** Nếu có, `map` là ứng viên.
3. **Callback trả về giá trị thường hay lại trả về ngữ cảnh?** Nếu trả về ngữ cảnh, cân nhắc `flatMap`.
4. **Tôi muốn loại, dừng sớm, phục hồi lỗi hay cung cấp giá trị mặc định?** Chọn thao tác đúng mục tiêu, không ép `map` làm mọi việc.
5. **Việc tái cấu trúc có thay đổi tác dụng phụ hay thời điểm chạy không?** Nếu có, không được viện dẫn các luật về giá trị thuần một cách máy móc.
6. **Abstraction này có giúp đồng đội hiểu mã nhanh hơn không?** Nếu không, tên hàm cụ thể và cấu trúc quen thuộc có thể là lựa chọn tốt hơn.

## 14. Kiểm tra định luật bằng ví dụ nhỏ

Các định luật yêu cầu đúng cho **mọi** giá trị thuộc miền hợp lệ và với các callback thích hợp. Kiểm tra một số ví dụ chỉ cho ta **bằng chứng thử nghiệm**, chưa thay thế chứng minh hoặc kiểm thử dựa trên thuộc tính.

Một cách kiểm tra minh họa với Option:

```ts
type Option<T> =
  | { kind: "none" }
  | { kind: "some"; value: T };

const none: Option<number> = { kind: "none" };
const some = (x: number): Option<number> => ({ kind: "some", value: x });

function mapOption<A, B>(
  value: Option<A>,
  fn: (a: A) => B,
): Option<B> {
  return value.kind === "none"
    ? { kind: "none" }
    : { kind: "some", value: fn(value.value) };
}

const cases = [none, some(0), some(5)];
const f = (x: number): number => x + 1;
const g = (x: number): string => String(x * 2);

const same = (a: unknown, b: unknown): boolean =>
  JSON.stringify(a) === JSON.stringify(b);

for (const value of cases) {
  const identity = mapOption(value, (x) => x);
  if (!same(identity, value)) {
    throw new Error("Vi phạm luật identity");
  }

  const stepwise = mapOption(mapOption(value, f), g);
  const combined = mapOption(value, (x) => g(f(x)));
  if (!same(stepwise, combined)) {
    throw new Error("Vi phạm luật composition");
  }
}
```

`JSON.stringify` ở đây chỉ tiện cho **những đối tượng Option nhỏ, phẳng và được tạo nhất quán**. Nó không phải cách so sánh tương đương tổng quát cho mọi cấu trúc JavaScript (ví dụ `undefined`, `Map`, đối tượng có chu kỳ hoặc khác thứ tự khóa). Trong ứng dụng, hãy chọn bộ so sánh theo ngữ nghĩa của kiểu dữ liệu.

Để tăng độ tin cậy, có thể kiểm thử nhiều mẫu theo kiểu *property-based testing*: cả `none`, `some`, giá trị biên, kiểu kết quả khác nhau và các phép biến đổi thuần. Tuy nhiên, định nghĩa đúng của Functor vẫn là **hợp đồng đại số**, không chỉ là tên một hàm và một tập bài kiểm thử.

## 15. Bài tập ứng dụng

### Bài 1 — Nhận diện ngữ cảnh

Cho một danh sách `User[]` và hàm `fullName: User → string`. Hãy xác định kiểu kết quả của `users.map(fullName)` và điều gì được giữ lại từ cấu trúc đầu vào.

**Đáp án:** `string[]`. Danh sách kết quả có giá trị tương ứng với từng phần tử đầu vào, theo cùng thứ tự; với mảng thông thường không có lỗ, số lượng phần tử được giữ nguyên.

### Bài 2 — Option và giá trị mặc định

Với `Option<string>` có giá trị `none`, hãy cho biết `mapOption(value, s => s.toUpperCase())` trả về gì. Nó có tự trả về `"UNKNOWN"` không?

**Đáp án:** Trả về `none` và không chạy callback. Muốn `"UNKNOWN"`, cần thao tác lấy giá trị hoặc cung cấp fallback riêng sau khi ánh xạ.

### Bài 3 — Result đã thất bại

Giả sử `parsePrice("abc")` trả về `{ ok: false, error: "Invalid price" }`. Điều gì xảy ra nếu dùng `mapResult(result, addVat)`?

**Đáp án:** Kết quả lỗi được giữ; `addVat` không được gọi. Nếu muốn phục hồi lỗi, phải dùng cơ chế xử lý lỗi riêng.

### Bài 4 — Định luật composition

Cho `f(x) = x + 2` và `g(x) = x * 3`, áp dụng trên `[1, 2]`. So sánh `map(g, map(f, xs))` và `map(x => g(f(x)), xs)`.

**Đáp án:** Cả hai đều tạo `[9, 12]`. Với phép tính thuần, định luật composition cho phép đổi cách viết mà bảo toàn giá trị quan sát.

### Bài 5 — Map hay flatMap?

Với `["a,b", "c,d"]` và callback `text => text.split(",")`, phân biệt kết quả của `map` và `flatMap`.

**Đáp án:** `map` cho `[["a", "b"], ["c", "d"]]`; `flatMap` cho `["a", "b", "c", "d"]`. `flatMap` làm phẳng một lớp danh sách mà callback tạo ra.

### Bài 6 — Promise và kiểu kết quả

Với `async function fetchOne(id: number): Promise<string>`, kiểu của `[1,2].map(fetchOne)` là gì? Muốn `string[]` thì dùng thao tác nào?

**Đáp án:** `Promise<string>[]`. Có thể dùng `await Promise.all([1, 2].map(fetchOne))` để nhận `string[]` nếu mọi Promise hoàn thành thành công.

### Bài 7 — Phản ví dụ tác dụng phụ

Giả sử `f` và `g` đều thêm thông điệp vào cùng mảng log. Hai biểu thức `xs.map(f).map(g)` và `xs.map(x => g(f(x)))` có chắc giữ nguyên **thứ tự log** không?

**Đáp án:** Không. Cách thứ nhất chạy `f` trên mọi phần tử rồi chạy `g` trên mọi phần tử; cách thứ hai xen kẽ `f` và `g` theo từng phần tử. Phép biến đổi theo luật Functor chỉ bảo đảm tương đương khi dùng quan hệ tương đương và callback phù hợp, thường là thuần.

### Bài 8 — Chọn abstraction vừa đủ

Một màn hình chỉ cần biến `number[]` thành chuỗi hiển thị. Nhóm đề xuất tạo thư viện `GenericFunctor` với nhiều typeclass và type encoding để gọi `map`. Bạn sẽ chọn phương án nào?

**Gợi ý đáp án:** Dùng `prices.map(formatMoney)`, vì thao tác đã rõ và chuẩn của ngôn ngữ. Chỉ cân nhắc abstraction tổng quát khi đã có nhiều kiểu ngữ cảnh và nhu cầu thực sự về API đồng nhất, đội ngũ có khả năng duy trì nó và lợi ích vượt chi phí phức tạp.

## 16. Ghi nhớ

**Lợi ích của Functor là tách hàm biến đổi giá trị khỏi cách quản lý ngữ cảnh của giá trị đó.** Hai định luật **identity** và **composition** cho phép lý giải vì sao `map` có thể thay đổi cách viết mà bảo toàn ý nghĩa giá trị khi callback thuần. Các ví dụ `Array`, `Option`, `Result` và phép biến đổi kết quả Promise cho thấy cùng một ý tưởng nhưng khác quy tắc thực thi, xử lý thiếu dữ liệu, lỗi và thời điểm có kết quả.

Trong thiết kế phần mềm thực tế, chỉ cần nhận ra câu hỏi: **“Tôi đang đổi giá trị bên trong mà muốn giữ ngữ cảnh bên ngoài, đúng không?”** Nếu có, `map` thường phù hợp. Nếu cần lọc, gộp, làm phẳng, dừng sớm hoặc xử lý lỗi, hãy chọn thao tác chuyên biệt. Học thuật ngữ để diễn đạt quy luật và trao đổi chính xác; dùng các hàm cụ thể, rõ tên và dễ kiểm thử để giải quyết bài toán.
