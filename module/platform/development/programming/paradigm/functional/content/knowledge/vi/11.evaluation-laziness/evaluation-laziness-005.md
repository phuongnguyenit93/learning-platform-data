# Đánh giá ngắn mạch và tránh tính phần kết quả không cần thiết

Trong nhiều chương trình, để có đáp án cuối cùng, **không cần thực hiện tất cả các phép tính có thể có**. Nếu điều kiện đầu tiên đã sai, ta không cần kiểm tra điều kiện thứ hai trong phép “và”. Nếu đã tìm thấy sản phẩm phù hợp, ta không cần duyệt tiếp danh sách. Nếu giá trị hiện có đã hợp lệ, ta không cần gọi hàm tạo giá trị dự phòng đắt tiền.

Cách tổ chức như vậy dựa trên **đánh giá ngắn mạch** (*short-circuit evaluation*): chương trình dừng đánh giá phần còn lại của một phép toán hoặc một cấu trúc điều khiển khi kết quả đã được quyết định. Đây là một khía cạnh thiết thực của **đánh giá và tính lười** trong module **FUNCTIONAL_PROGRAMMING**. Hiểu rõ nó giúp xây dựng các hàm dễ suy luận, tránh tác dụng phụ không cần thiết và lựa chọn cấu trúc phù hợp khi tổng hợp, tìm kiếm hoặc kết hợp các phép tính.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa **đánh giá ngay**, **đánh giá ngắn mạch**, **trì hoãn** và **ghi nhớ kết quả đã tính**.
- Dự đoán chính xác toán hạng hay nhánh nào được thực thi với `&&`, `||`, `??`, `?.` và `? :` trong JavaScript/TypeScript.
- Phân biệt kiểm tra *truthy/falsy* với kiểm tra *nullish*; tránh vô tình thay thế những giá trị hợp lệ như `0`, `false` hoặc `""`.
- Dùng `some`, `every`, `find`, vòng lặp thoát sớm, iterator hoặc generator để chỉ xử lý dữ liệu cần thiết.
- Thiết kế phép tính dự phòng theo dạng hàm trì hoãn (*thunk*) và hiểu khi nào cần memoization.
- Nhận diện các giới hạn do tác dụng phụ, exception, bất đồng bộ và thứ tự đánh giá gây ra.

## 2. Đánh giá ngắn mạch là gì?

Hãy xét yêu cầu: chỉ cho phép áp dụng một ưu đãi nếu đơn hàng hợp lệ **và** người mua có quyền sử dụng ưu đãi.

```ts
type Order = { totalVnd: number; confirmed: boolean };

function isValidOrder(order: Order): boolean {
  return order.confirmed && order.totalVnd > 0;
}

function hasPromotionAccess(userId: string): boolean {
  // Minh họa một bước kiểm tra quyền có thể tốn thời gian.
  return userId.startsWith("vip-");
}

function canUsePromotion(order: Order, userId: string): boolean {
  return isValidOrder(order) && hasPromotionAccess(userId);
}
```

Trong biểu thức `a && b`, nếu `a` cho kết quả **falsy**, toàn bộ biểu thức đã biết không thỏa điều kiện “và”; JavaScript **không đánh giá `b`**. Vì vậy, khi đơn hàng không hợp lệ, hàm `hasPromotionAccess` không được gọi.

Một biểu thức có thể tạo ra kết quả từ **một phần của những bước có thể thực hiện**. Điều này khác với việc chạy mọi bước rồi chọn một đáp án.

```mermaid
flowchart TD
  A["Đánh giá điều kiện trái của &&"] --> B{"Giá trị trái truthy?"}
  B -->|Không| C["Trả về giá trị trái; dừng"]
  B -->|Có| D["Đánh giá biểu thức phải"]
  D --> E["Trả về giá trị phải"]
```

Trong JavaScript, toán tử `&&` trả về **giá trị toán hạng**, không bắt buộc là `true` hoặc `false`. Sơ đồ mô tả quy tắc đánh giá; việc hiểu kiểu giá trị trả về rất quan trọng khi dùng toán tử này ngoài biểu thức điều kiện.

### Kiểm chứng bằng dấu vết thực thi

```ts
const trace: string[] = [];

function left(): boolean {
  trace.push("left");
  return false;
}

function right(): boolean {
  trace.push("right");
  return true;
}

const result = left() && right();

console.log(result); // false
console.log(trace);  // ["left"]
```

`right()` không chạy, nên cả giá trị của nó lẫn tác dụng phụ của nó đều không xuất hiện. Đây cũng là lý do phải thận trọng khi đưa các thao tác quan trọng vào nhánh có thể bị bỏ qua.

## 3. Các toán tử đánh giá ngắn mạch trong JavaScript/TypeScript

### 3.1. Toán tử AND: `a && b`

Đầu tiên đánh giá `a`. Nếu `a` là *falsy*, trả về chính `a`. Nếu `a` là *truthy*, đánh giá và trả về `b`.

```ts
false && expensiveCheck(); // false; không gọi expensiveCheck
0 && expensiveCheck();     // 0; không gọi expensiveCheck
true && "Đạt";             // "Đạt"
"có dữ liệu" && 42;        // 42
```

Các giá trị *falsy* thông dụng trong JavaScript gồm `false`, `0`, `-0`, `0n`, `""`, `null`, `undefined` và `NaN`. Mảng rỗng `[]` và đối tượng rỗng `{}` vẫn là *truthy*.

Đối với các điều kiện Boolean thuần, `&&` thích hợp để đặt phép kiểm tra **nhanh, rẻ và đủ để loại bỏ** ở phía trước:

```ts
function canShip(order: Order, isWarehouseOpen: () => boolean): boolean {
  return order.confirmed
    && order.totalVnd > 0
    && isWarehouseOpen();
}
```

Khi một điều kiện trước không đạt, các điều kiện sau không chạy. Nếu phép kiểm tra có tác dụng phụ, thay đổi thứ tự điều kiện có thể thay đổi hành vi chương trình.

### 3.2. Toán tử OR: `a || b`

Nếu `a` là *truthy*, `||` trả về `a` và **bỏ qua `b`**; nếu `a` là *falsy*, đánh giá rồi trả về `b`.

```ts
const title = userTitle || "Không có tiêu đề";
const displayName = preferredName || accountName || "Khách";
```

Mẫu này phù hợp khi muốn dùng giá trị thay thế cho mọi giá trị *falsy*. Nhưng nó có thể gây lỗi nghiệp vụ nếu `0`, `false` hoặc chuỗi rỗng là giá trị hợp lệ:

```ts
const selectedPageSize = 0;

const withOr = selectedPageSize || 20; // 20
// 0 bị coi như chưa có giá trị.
```

Hãy chọn chính xác ý nghĩa của “thiếu giá trị” trước khi chọn toán tử.

### 3.3. Toán tử nullish coalescing: `a ?? b`

`??` chỉ đánh giá vế phải khi vế trái là **`null` hoặc `undefined`**.

```ts
const count = 0;
const enabled = false;
const nickname = "";

console.log(count ?? 10);          // 0
console.log(enabled ?? true);      // false
console.log(nickname ?? "Khách");  // ""
console.log(null ?? "Dự phòng");   // "Dự phòng"
```

So sánh trực tiếp:

| Giá trị bên trái | `left || fallback` | `left ?? fallback` |
| --- | --- | --- |
| `0` | `fallback` | `0` |
| `false` | `fallback` | `false` |
| `""` | `fallback` | `""` |
| `null` | `fallback` | `fallback` |
| `undefined` | `fallback` | `fallback` |
| `"An"` | `"An"` | `"An"` |

**Quy tắc thực hành:** dùng `??` khi ý nghĩa của dự phòng là “chưa có giá trị”; dùng `||` khi yêu cầu thật sự là “giá trị hiện tại không truthy”.

JavaScript yêu cầu **đặt ngoặc khi kết hợp `??` trực tiếp với `&&` hoặc `||`**:

```ts
const result = (storedName ?? fallbackName) || "Khách";
```

Viết các toán tử này liền nhau mà không có ngoặc có thể gây lỗi cú pháp; ngoặc cũng giúp người đọc hiểu thứ tự lựa chọn.

### 3.4. Biểu thức điều kiện: `condition ? a : b`

Đánh giá `condition` trước, sau đó **chỉ đánh giá một nhánh**.

```ts
function calculateStandardShippingFee(_totalVnd: number): number {
  return 30_000;
}

function calculateShippingFee(totalVnd: number): number {
  return totalVnd >= 500_000
    ? 0
    : calculateStandardShippingFee(totalVnd);
}

// calculateStandardShippingFee chỉ chạy nếu đơn hàng dưới ngưỡng.
```

Đây là cách biểu đạt phù hợp khi mỗi nhánh **tạo một giá trị**. Nếu nhánh chứa nhiều bước, nhiều tác dụng phụ hoặc điều kiện lồng nhau, câu lệnh `if` có thể dễ theo dõi hơn.

### 3.5. Optional chaining: `?.`

Optional chaining **dừng đánh giá phần còn lại của một chuỗi truy cập liên tục** nếu giá trị nhận là `null` hoặc `undefined`:

```ts
type Customer = {
  profile?: { city?: string };
};

function getCity(customer: Customer | null): string | undefined {
  return customer?.profile?.city;
}

const city = getCity(null);
// undefined; không cố truy cập thuộc tính trên null.
```

Điểm đặc biệt: chỉ các thao tác **nằm trong phần chuỗi được bảo vệ** mới được bỏ qua.

```ts
let index = 0;
function readNext(items: readonly string[] | null): string | undefined {
  return items?.[index++];
}

const entry = readNext(null);
// entry === undefined; index vẫn là 0.
```

Với lời gọi tùy chọn:

```ts
type Handler = ((message: string) => void) | undefined;

function buildMessage(): string {
  return "Thông báo mới";
}

function invoke(handler: Handler): void {
  handler?.(buildMessage());
}

// buildMessage() không được gọi nếu handler là undefined.
```

Tuy nhiên, `handler?.(...)` chỉ bỏ qua lời gọi khi `handler` *nullish*; nếu có giá trị nhưng không phải hàm, lời gọi vẫn gây lỗi lúc chạy. Optional chaining không thay thế kiểm tra kiểu trong dữ liệu không đáng tin cậy.

Một lưu ý khác về dấu ngoặc:

```ts
const city1 = getCity(null); // undefined; truy cập an toàn qua hàm getCity

// Nếu chỉ viết customer?.profile.city, thuộc tính city vẫn có thể
// gây lỗi khi customer tồn tại nhưng profile là undefined.
```

Việc tách chuỗi bằng ngoặc hoặc phép toán khác có thể chấm dứt phạm vi bảo vệ của optional chaining. Cần bảo vệ mọi cấp thực sự có thể vắng mặt.

## 4. Đánh giá ngắn mạch không đồng nghĩa với đánh giá lười toàn bộ

**Đánh giá ngay** (*eager evaluation*) thực hiện phép tính khi gặp biểu thức theo quy tắc ngôn ngữ. **Đánh giá ngắn mạch** là ngoại lệ có chủ đích: những nhánh đã xác định không cần thiết được bỏ qua. **Đánh giá lười** (*lazy evaluation*) nói rộng hơn về việc trì hoãn phép tính cho đến khi có nhu cầu lấy kết quả.

JavaScript chủ yếu đánh giá đối số hàm **trước khi gọi hàm**:

```ts
function getDefaultName(): string {
  console.log("Tạo tên dự phòng");
  return "Khách";
}

function preferExisting(existing: string | null, fallback: string): string {
  return existing ?? fallback;
}

preferExisting("An", getDefaultName());
// Vẫn in "Tạo tên dự phòng" dù kết quả là "An".
```

Lý do: `getDefaultName()` là **đối số**, nên được đánh giá trước khi `preferExisting` bắt đầu. Việc bên trong hàm dùng `??` không thể hoàn tác phép tính đã diễn ra.

Ngược lại:

```ts
const existing = "An";
const name = existing ?? getDefaultName();
// Không in gì: toán tử ?? bỏ qua vế phải.
```

Khác biệt này cho thấy **vị trí đặt phép tính** quyết định xem nó có thể được bỏ qua hay không.

### Quy tắc về các kiểu biểu thức thường gặp

| Cấu trúc | Những gì được đánh giá | Có thể bỏ qua phần không cần? |
| --- | --- | --- |
| `f(a(), b())` | Đánh giá đối số theo thứ tự rồi gọi `f`, nếu không xảy ra lỗi trước đó | Không tự động |
| `a && b` | `a` trước; `b` chỉ khi `a` truthy | Có |
| `a || b` | `a` trước; `b` chỉ khi `a` falsy | Có |
| `a ?? b` | `a` trước; `b` chỉ khi `a` nullish | Có |
| `condition ? a : b` | Điều kiện rồi đúng một nhánh | Có |
| `value?.property` | Kiểm tra giá trị bên trái trước khi truy cập | Có, trong chuỗi được bảo vệ |
| `if/else` | Điều kiện rồi nhánh tương ứng | Có |
| `array.map(fn)` | Chạy callback ngay cho các phần tử được `map` duyệt | Không trì hoãn kết quả cả mảng |
| `array.reduce(fn, initial)` | Duyệt các phần tử theo cơ chế `reduce` | Không có dừng sớm tích hợp |

Các phương thức mảng JavaScript chỉ gọi callback trên các vị trí mà đặc tả cho phép (chẳng hạn có thể bỏ qua *hole* trong sparse array). Điều quan trọng ở đây là chúng **không tự trở thành lazy** chỉ vì callback là một hàm.

## 5. Trì hoãn bằng thunk: truyền phép tính thay vì kết quả

Một **thunk** thường là hàm không tham số, đại diện cho phép tính có thể được gọi về sau:

```ts
type Thunk<T> = () => T;

function getOrElse<T>(
  value: T | null | undefined,
  fallback: Thunk<T>,
): T {
  return value ?? fallback();
}

function expensiveFallback(): string {
  console.log("Tính dự phòng");
  return "Khách";
}

getOrElse("An", expensiveFallback); // "An"; không in gì
getOrElse(null, expensiveFallback); // "Khách"; mới in log
```

Ở đây, tham số `fallback` chứa **hàm** chứ không chứa kết quả của việc gọi hàm. Vì thế, biểu thức `fallback()` chỉ chạy khi cần.

So sánh:

```ts
getOrElse("An", expensiveFallback);   // Trì hoãn.
getOrElse("An", () => expensiveFallback()); // Cũng trì hoãn.

// getOrElse("An", expensiveFallback()); // Sai kiểu: truyền string thay vì () => string.
```

Có thể dùng thunk trong các API như:

- Giá trị dự phòng chỉ tính khi dữ liệu ban đầu không tồn tại.
- Thông báo lỗi chi tiết chỉ dựng khi cần ném lỗi.
- Phép tính đắt tiền chỉ thực hiện khi một nhánh thực sự cần kết quả.
- Tác vụ bất đồng bộ được khởi chạy sau một bước kiểm tra quyền.

### Trì hoãn không có nghĩa chỉ tính một lần

Một thunk thông thường được **tính lại mỗi lần gọi**:

```ts
let calls = 0;

const compute: Thunk<number> = () => {
  calls += 1;
  return calls * 10;
};

console.log(compute()); // 10
console.log(compute()); // 20
```

Nếu muốn giữ lại kết quả lần đầu để dùng về sau, cần **memoization** — gần với ý tưởng *call-by-need* trong ngữ nghĩa các ngôn ngữ đánh giá lười:

```ts
function once<T>(calculate: () => T): () => T {
  let cache: { value: T } | undefined;

  return () => {
    if (cache === undefined) {
      cache = { value: calculate() };
    }
    return cache.value;
  };
}

let executions = 0;
const getValue = once(() => {
  executions += 1;
  return 42;
});

getValue(); // 42
getValue(); // 42
// executions === 1
```

Bản cài đặt đơn giản này dành cho phép tính **đồng bộ**. Nếu `calculate` ném lỗi thì `cache` vẫn là `undefined`, nên lần gọi sau sẽ thử lại. Nó chưa xử lý trường hợp gọi tái nhập (*reentrancy*) vào chính thunk khi đang tính hoặc các chiến lược lưu lỗi. Memoization còn đổi mô hình bộ nhớ, vòng đời dữ liệu và cách quan sát tác dụng phụ; chỉ dùng khi phù hợp.

## 6. Dừng tìm kiếm và lượng từ tồn tại, mọi phần tử

Với dữ liệu dạng danh sách, có nhiều cách xác định xem **có ít nhất một** phần tử thỏa điều kiện, hoặc **tất cả** phần tử thỏa điều kiện.

### `some`: chỉ cần một phần tử đạt

```ts
const scores = [30, 41, 95, 12, 77];
let checked = 0;

const hasExcellentScore = scores.some((score) => {
  checked += 1;
  return score >= 90;
});

console.log(hasExcellentScore); // true
console.log(checked);           // 3
```

`some` dừng khi callback trả về giá trị truthy. Trong ví dụ, hai phần tử cuối không phải kiểm tra.

### `every`: dừng ngay khi một phần tử không đạt

```ts
const orderAmounts = [150_000, 200_000, -1, 400_000];

const allPositive = orderAmounts.every((amount) => amount > 0);
// false; không cần kiểm tra 400_000.
```

Với mảng rỗng, hai phương thức có kết quả phù hợp ý nghĩa logic:

```ts
[].some(() => true);  // false: không tồn tại phần tử thỏa
[].every(() => false); // true: không có phản ví dụ
```

Kết quả `every([]) === true` đôi khi gây bất ngờ, nhưng đúng với định nghĩa “mọi phần tử của tập rỗng đều thỏa” trong logic.

### `find`: trả về phần tử đầu tiên phù hợp

```ts
type Product = { id: string; inStock: boolean };

const products: readonly Product[] = [
  { id: "p1", inStock: false },
  { id: "p2", inStock: true },
  { id: "p3", inStock: true },
];

const firstAvailable = products.find((product) => product.inStock);
// { id: "p2", inStock: true }
```

Nếu chỉ muốn biết **có hay không**, `some` phù hợp hơn. Nếu cần chính **phần tử tìm thấy**, `find` phù hợp hơn. Hai phương thức có thể ngừng duyệt sớm.

### Bảng chọn phương thức

| Câu hỏi cần trả lời | Phương thức | Điều kiện dừng |
| --- | --- | --- |
| Có ít nhất một phần tử hợp lệ? | `some` | Gặp phần tử đầu tiên cho callback truthy |
| Có phải mọi phần tử hợp lệ? | `every` | Gặp phần tử đầu tiên cho callback falsy |
| Phần tử đầu tiên phù hợp là gì? | `find` | Gặp phần tử đầu tiên phù hợp |
| Vị trí đầu tiên phù hợp? | `findIndex` | Gặp phần tử đầu tiên phù hợp |
| Muốn tất cả kết quả biến đổi? | `map` | Thông thường phải xét toàn bộ mảng |
| Muốn tính tổng/accumulator? | `reduce` | Không cung cấp cơ chế `break` tích hợp |

Nếu bài toán chỉ cần một đáp án đầu tiên, chạy `map` rồi `find` thường làm việc thừa:

```ts
function expensiveScore(product: Product): number {
  // Ví dụ thay cho phép tính phức tạp.
  return product.inStock ? 100 : 0;
}

// Tính điểm cho mọi phần tử trước khi find:
const eager = products
  .map(expensiveScore)
  .find((score) => score >= 90);

// Tính điểm đến phần tử đầu tiên phù hợp:
const lazyEnough = products.find(
  (product) => expensiveScore(product) >= 90,
);
```

`eager` và `lazyEnough` có **kiểu kết quả khác nhau**: bản đầu trả về điểm số, bản sau trả về sản phẩm. Nếu thực sự cần *điểm* của phần tử phù hợp, dùng một vòng lặp có `break` hoặc tóm tắt cả điểm và sản phẩm. Điều cốt lõi là **đặt phép tính đắt tiền trong phạm vi của thao tác có thể dừng sớm**.

## 7. Vì sao `reduce` không tự dừng sớm?

Hàm `reduce` mang tư duy *fold*: lần lượt chuyển trạng thái tích lũy qua các phần tử. Việc trả về một trạng thái “đã có kết quả” **không khiến `reduce` ngừng gọi callback**.

```ts
const values = [2, 4, 7, 9, 10];
let visits = 0;

const foundOdd = values.reduce((found, value) => {
  visits += 1;
  return found || value % 2 !== 0;
}, false);

console.log(foundOdd); // true
console.log(visits);   // 5, dù đã tìm được số lẻ ở phần tử thứ 3
```

Do `||` trong callback đánh giá ngắn mạch, phép kiểm tra `value % 2 !== 0` sẽ được bỏ qua sau khi `found === true`. Nhưng **bản thân callback vẫn được gọi** cho các phần tử tiếp theo. Nếu mục tiêu là dừng toàn bộ công việc, dùng:

```ts
const foundOddFaster = values.some((value) => value % 2 !== 0);
// Dừng sau giá trị 7.
```

Đây là phân biệt giữa:

1. **Bỏ qua phép tính con bên trong callback**; và
2. **Ngừng hoàn toàn việc duyệt các phần tử còn lại**.

Trong các thư viện hàm, một số dạng *fold* hoặc *transducer* có cơ chế dừng sớm, nhưng `Array.prototype.reduce` tiêu chuẩn không tự cung cấp một giá trị tín hiệu `break`. Ném ngoại lệ để thoát `reduce` thường làm rối ý nghĩa của xử lý lỗi; nên chọn một API thể hiện rõ ý định dừng.

## 8. Generator và iterator: xử lý theo nhu cầu

Đối với pipeline nhiều bước, có thể muốn **chỉ tạo phần tử tiếp theo khi người tiêu thụ yêu cầu**. Generator trong JavaScript cho phép diễn đạt một chuỗi như vậy:

```ts
function* squares(
  values: Iterable<number>,
): Generator<number> {
  for (const value of values) {
    console.log("Tính bình phương", value);
    yield value * value;
  }
}

const stream = squares([1, 2, 3, 4, 5]);
// Chưa có log: mới tạo generator.

for (const square of stream) {
  if (square >= 9) {
    console.log("Tìm được:", square); // 9
    break;
  }
}

// Chỉ tính bình phương của 1, 2, 3.
```

Lời gọi `squares(...)` tạo đối tượng generator; thân generator bắt đầu chạy khi iterator được yêu cầu phần tử đầu tiên. `yield` tạm dừng thân hàm cho đến khi có yêu cầu tiếp theo. Vòng `for...of` với `break` không yêu cầu phần tử 4 và 5.

Một hàm biến đổi lười có thể tổng quát hóa:

```ts
function* mapLazy<A, B>(
  source: Iterable<A>,
  convert: (value: A) => B,
): Generator<B> {
  for (const value of source) {
    yield convert(value);
  }
}

const doubled = mapLazy([1, 2, 3, 4], (x) => x * 2);
const first = doubled.next().value; // 2

// Những giá trị còn lại chưa bị convert.
```

Cần phân biệt rằng **mảng đầu vào có thể đã tồn tại trong bộ nhớ**; lười ở đây là phần **biến đổi và tiêu thụ**. Nếu gọi `Array.from(mapLazy(...))`, toàn bộ iterator sẽ bị tiêu thụ để tạo mảng, nên lợi ích tránh tính các phần không cần có thể biến mất.

Thời gian tìm kiếm khi có phần tử phù hợp thứ `k` thường tỷ lệ với số phần tử đã kiểm tra `O(k)` thay vì duyệt đủ `n` phần tử `O(n)`. Nếu không có phần tử phù hợp, vẫn cần duyệt toàn bộ. Với generator, ta đổi một số chi phí quản lý iterator để lấy khả năng trì hoãn và không cần tạo các mảng trung gian lớn.

## 9. Tác dụng phụ và thứ tự đánh giá

Trong **Functional Programming**, short-circuit dễ suy luận nhất khi những phép kiểm tra là **hàm thuần**: đầu vào giống nhau cho kết quả giống nhau và không tạo tác dụng phụ quan sát được.

```ts
function isPositive(value: number): boolean {
  return value > 0;
}

function isSmall(value: number): boolean {
  return value < 100;
}

const acceptable = isPositive(42) && isSmall(42);
// Hai phép kiểm tra thuần, kết quả có thể phân tích bằng logic.
```

Ngược lại, một biểu thức có tác dụng phụ có thể bị bỏ qua:

```ts
const events: string[] = [];

function audit(): boolean {
  events.push("đã kiểm tra");
  return true;
}

const allowed = false && audit();

console.log(allowed); // false
console.log(events);  // []
```

Nếu nghiệp vụ yêu cầu ghi log kiểm toán **dù điều kiện sai**, đặt `audit()` sau toán tử `&&` là lỗi logic. Hãy viết bước kiểm toán riêng với vị trí thực thi rõ ràng.

```ts
audit();
const allowedAfterAudit = false && isSmall(42);
// Audit luôn được thực hiện trước biểu thức điều kiện.
```

### Đổi thứ tự điều kiện có thể đổi hành vi

Trong logic Boolean thuần, `a ∧ b = b ∧ a`. Nhưng xét **quá trình đánh giá biểu thức trong chương trình**, `a() && b()` có thể khác `b() && a()` do log, gọi mạng, ngoại lệ hoặc trạng thái thay đổi.

```ts
const events: string[] = [];

const a = () => {
  events.push("A");
  return false;
};

const b = () => {
  events.push("B");
  return true;
};

a() && b(); // events: ["A"]
```

Nếu đổi thành `b() && a()`, cả `"B"` và `"A"` được ghi. Thứ tự có thể thay đổi tác dụng phụ, ngay cả khi giá trị Boolean cuối vẫn là `false`.

**Không đưa các thao tác bắt buộc phải xảy ra vào nhánh có thể bị bỏ qua.** Khi cần I/O hoặc quản lý lỗi, nên tách chúng thành các bước rõ ràng, giữ phần kiểm tra điều kiện ở dạng thuần khi có thể.

## 10. Đánh giá ngắn mạch trong luồng bất đồng bộ

Một Promise trong JavaScript thường đại diện cho một công việc đã được khởi động khi gọi hàm tạo nó. Vì vậy, muốn **tránh khởi động công việc** thì phải trì hoãn **lời gọi tạo Promise**, không chỉ trì hoãn việc `await`.

```ts
type User = { id: string; active: boolean };

async function fetchEligibility(userId: string): Promise<boolean> {
  // Minh họa lời gọi bất đồng bộ có thể tốn I/O.
  return userId.startsWith("vip-");
}

async function canRedeem(user: User): Promise<boolean> {
  if (!user.active) {
    return false;
  }

  // Chỉ bắt đầu công việc khi người dùng đang hoạt động.
  return await fetchEligibility(user.id);
}
```

Trường hợp dễ nhầm:

```ts
const eligibilityPromise = fetchEligibility("vip-42");
// Công việc của fetchEligibility đã bắt đầu.

if (false) {
  await eligibilityPromise;
}
// Không await không có nghĩa công việc chưa từng chạy.
```

Tương tự, `Promise.all([taskA(), taskB()])` **gọi cả hai hàm tạo Promise trước khi `Promise.all` nhận mảng**. Đây là lựa chọn tốt khi thực sự muốn đồng thời khởi động cả hai, nhưng không phải cơ chế bỏ qua công việc chưa cần.

Nếu muốn khởi động có điều kiện, truyền **hàm tạo tác vụ**:

```ts
type AsyncThunk<T> = () => Promise<T>;

async function useIfEnabled<T>(
  enabled: boolean,
  task: AsyncThunk<T>,
): Promise<T | null> {
  return enabled ? await task() : null;
}

const result = await useIfEnabled(
  false,
  () => fetchEligibility("vip-42"),
);
// Không gọi fetchEligibility.
```

Việc đồng thời hóa và việc dừng sớm phải được thiết kế riêng. `Promise.race` chỉ cho biết Promise nào hoàn thành trước; nó **không tự hủy** những công việc còn lại. Với yêu cầu dừng yêu cầu mạng đang chạy, cần cơ chế hủy phù hợp, chẳng hạn `AbortController` khi API hỗ trợ.

Ngoài ra, việc thực thi tuần tự nhiều phép kiểm tra bất đồng bộ cho phép dừng sớm nhưng có thể tăng độ trễ so với chạy chúng đồng thời. Chỉ nên chọn thứ tự theo chi phí, xác suất dừng sớm và ràng buộc nghiệp vụ thực tế.

## 11. Ví dụ thực tế: chọn mức giá phù hợp

Giả sử một sản phẩm có thể có giá ưu đãi; nếu không có thì dùng giá niêm yết. Phí vận chuyển chỉ cần tính khi tổng tiền chưa đủ ngưỡng miễn phí.

```ts
type CheckoutInput = {
  promotionalPriceVnd?: number | null;
  regularPriceVnd: number;
  quantity: number;
};

function shippingFeeVnd(subtotalVnd: number): number {
  console.log("Tính phí vận chuyển");
  return subtotalVnd < 500_000 ? 30_000 : 0;
}

function calculateTotal(input: CheckoutInput): number {
  const unitPrice = input.promotionalPriceVnd
    ?? input.regularPriceVnd;

  const subtotal = unitPrice * input.quantity;

  const shipping = subtotal >= 500_000
    ? 0
    : shippingFeeVnd(subtotal);

  return subtotal + shipping;
}

calculateTotal({
  promotionalPriceVnd: 0,
  regularPriceVnd: 100_000,
  quantity: 1,
}); // 30_000: ưu đãi 0 đồng được giữ nguyên

calculateTotal({
  promotionalPriceVnd: null,
  regularPriceVnd: 300_000,
  quantity: 2,
}); // 600_000: không gọi hàm tính phí vận chuyển
```

Trong ví dụ:

1. `??` giữ lại `0` là giá hợp lệ, chỉ chọn giá thường khi giá khuyến mãi bị thiếu.
2. Biểu thức điều kiện bỏ qua phép tính phí vận chuyển khi đơn đã đủ ngưỡng.
3. Hàm `calculateTotal` có đầu vào và đầu ra rõ; riêng `shippingFeeVnd` đang có log nên chưa phải hàm thuần. Nếu bỏ log và không đọc trạng thái bên ngoài, quy tắc tính toán có thể thuần và dễ kiểm thử hơn.

Lưu ý: ví dụ tập trung vào ngữ nghĩa đánh giá; hệ thống tiền tệ thực tế cần quy định giới hạn số, đơn vị làm tròn, kiểm tra đầu vào và có thể dùng kiểu số nguyên chính xác phù hợp.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Dùng `||` để chọn giá trị dự phòng khi `0` hoặc `false` hợp lệ | `||` xét *truthiness*, làm mất giá trị hợp lệ | Dùng `??` nếu chỉ thiếu `null`/`undefined` |
| Truyền `expensive()` vào hàm nhận kết quả dự phòng | Đối số đã được tính trước khi gọi hàm | Truyền `() => expensive()`, cho hàm nhận thunk |
| Mong `reduce` dừng sau khi tìm thấy đáp án | `reduce` vẫn tiếp tục duyệt | Dùng `some`, `every`, `find` hoặc vòng lặp có `break` |
| Dùng `map().find()` rồi nghĩ chỉ tính đến kết quả đầu tiên | `map` tạo toàn bộ mảng trung gian trước | Tìm trực tiếp hoặc dùng pipeline lười |
| Viết `a && doImportantSideEffect()` | Tác dụng phụ có thể không xảy ra | Đặt tác dụng phụ ở bước rõ ràng |
| Cho rằng `?.` bảo vệ mọi thuộc tính ở mọi cấp | Chỉ phần chuỗi được bảo vệ mới bỏ qua truy cập | Dùng `?.` ở từng cấp có thể nullish |
| Cho rằng Promise không được `await` thì chưa chạy | Nhiều tác vụ bắt đầu ngay lúc được tạo | Trì hoãn lời gọi bằng thunk |
| Cho rằng memoization không có chi phí | Cache giữ bộ nhớ và thay đổi số lần thực thi | Chỉ cache khi giá trị ổn định, cần tái sử dụng |
| Tái sắp xếp các điều kiện có I/O tùy ý | Thứ tự và nhánh bị bỏ qua ảnh hưởng hành vi | Tách I/O khỏi logic, định nghĩa thứ tự rõ |

Đặc biệt, cần phân biệt **bỏ qua tính toán** với **bỏ qua lỗi**. Nếu một phép tính không chạy thì exception lẽ ra phát sinh từ nó cũng không xuất hiện. Đây là phần của ngữ nghĩa chương trình: thay đổi thứ tự đánh giá có thể làm đổi việc exception nào được ném.

## 13. Bài tập tự kiểm tra

### Bài tập 1 — Dự đoán dấu vết

```ts
const calls: string[] = [];

const yes = () => { calls.push("yes"); return true; };
const no = () => { calls.push("no"); return false; };

const result = no() && yes() || yes();
```

`result` bằng gì, `calls` chứa gì?

**Gợi ý đáp án:** `result === true` và `calls` là `["no", "yes"]`. Vì `no()` là false, `yes()` ở vế phải `&&` bị bỏ qua; cả biểu thức `no() && yes()` là false nên vế phải của `||` được gọi.

### Bài tập 2 — Giá trị 0 và mặc định

```ts
const discountPercent = 0;

const a = discountPercent || 10;
const b = discountPercent ?? 10;
```

**Đáp án:** `a === 10` và `b === 0`. Nếu `0` nghĩa là không giảm giá, `b` bảo toàn dữ liệu đúng hơn.

### Bài tập 3 — Vì sao callback vẫn chạy?

```ts
let count = 0;

[1, 2, 3, 4].reduce((found, item) => {
  count += 1;
  return found || item === 2;
}, false);
```

**Đáp án:** `count === 4`. Biểu thức `found || item === 2` có thể bỏ qua phép so sánh từ sau khi tìm thấy `2`, nhưng `reduce` không dừng các lần gọi callback. Dùng `some((item) => item === 2)` để dừng khi tìm thấy phần tử thứ hai.

### Bài tập 4 — Thiết kế thunk

Viết hàm `getDisplayName(name, fallback)` sao cho `fallback` là một phép tính đắt tiền, chỉ chạy khi `name` là `null` hoặc `undefined`.

**Đáp án tham khảo:**

```ts
function getDisplayName(
  name: string | null | undefined,
  fallback: () => string,
): string {
  return name ?? fallback();
}

const name = getDisplayName("An", () => {
  throw new Error("Không cần tính dự phòng");
});

// name === "An"; không ném lỗi.
```

### Bài tập 5 — Có thực sự lười không?

```ts
const values = [1, 2, 3, 4, 5];

const firstBigSquare = values
  .map((x) => x * x)
  .find((x) => x > 10);
```

**Đáp án:** Kết quả là `16`, nhưng `map` đã tính cả năm bình phương trước khi `find` bắt đầu. Nếu mục tiêu chỉ là tìm bình phương đầu tiên vượt ngưỡng, dùng vòng lặp dừng sớm hoặc generator trì hoãn `map`.

### Bài tập 6 — Bất đồng bộ

Một trang chỉ cần gọi `fetchRecommendations()` nếu người dùng đã đăng nhập. Giải thích tại sao đoạn dưới vẫn có thể chạy I/O khi chưa đăng nhập:

```ts
const promise = fetchRecommendations();

const recommendations = isLoggedIn
  ? await promise
  : [];
```

**Đáp án:** `fetchRecommendations()` đã được gọi để tạo Promise trước khi đánh giá điều kiện. Để tránh khởi động, viết `const recommendations = isLoggedIn ? await fetchRecommendations() : [];`. Nếu tác vụ hỗ trợ hủy, cần xử lý hủy riêng khi đã khởi chạy nhưng không còn cần kết quả.

## 14. Ghi nhớ

**Đánh giá ngắn mạch cho phép tránh thực thi những nhánh không còn cần thiết để tạo kết quả.** Trong JavaScript/TypeScript, các toán tử `&&`, `||`, `??`, `?.` và `? :` có quy tắc bỏ qua khác nhau. Với danh sách, `some`, `every`, `find` và generator giúp dừng hoặc trì hoãn công việc; `reduce` và `map` thông thường không tự cung cấp cơ chế tương tự.

Khi thiết kế theo phong cách lập trình hàm, hãy xác định **điều kiện đủ để biết kết quả**, giữ các bước kiểm tra thuần nếu có thể, trì hoãn phép tính đắt tiền bằng thunk khi phù hợp, và tách các tác dụng phụ bắt buộc khỏi những nhánh có thể bị bỏ qua. Mục tiêu là bảo toàn ý nghĩa chương trình đồng thời tránh thời gian xử lý, I/O và bộ nhớ không cần thiết.
