# Thiết kế API hàm với tên, kiểu và thứ tự tham số rõ ràng

Một API tốt không chỉ **chạy đúng**: người đọc cần đoán được hàm làm gì, dữ liệu nào được phép đưa vào, kết quả thể hiện điều gì và có tác dụng phụ nào cần lưu ý. Điều này đặc biệt quan trọng trong **lập trình hàm (Functional Programming)**, nơi chương trình thường được xây dựng bằng cách ghép nhiều phép biến đổi nhỏ qua `map`, `filter`, `reduce`, phép hợp thành và các ngữ cảnh như `Option` hoặc `Result`.

Ví dụ, hai hàm `process(x, y)` và `discountBy(rate)(price)` có thể thực hiện một phép tính tương tự nhau, nhưng hàm thứ hai cho biết **ý định**, **đơn vị tham số**, **phạm vi sử dụng** và **cách chuyên biệt hóa phép tính**. Khi các hàm được dùng lặp lại trong một pipeline, những quyết định về **tên, kiểu và thứ tự tham số** ảnh hưởng trực tiếp đến độ dễ đọc, khả năng kiểm thử và nguy cơ dùng nhầm.

Bài học thuộc chương **Thiết kế bằng hàm** hướng tới việc thiết kế API ở mức mô hình ngôn ngữ: ưu tiên hàm thuần khiết, dữ liệu bất biến, chữ ký kiểu nói lên hợp đồng, hàm bậc cao khi thực sự hữu ích, xử lý lỗi có kiểu và cách cô lập tác dụng phụ. Các ví dụ dùng **TypeScript** nhưng nguyên tắc áp dụng được ở nhiều ngôn ngữ hàm và đa mô hình khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đặt tên hàm theo **hành vi có thể quan sát**, phân biệt thao tác tính toán, kiểm tra, tìm kiếm, biến đổi và hiệu ứng.
2. Thiết kế chữ ký kiểu để thể hiện **miền đầu vào, kết quả, tình huống thiếu dữ liệu và lỗi dự kiến**.
3. Chọn thứ tự tham số phù hợp cho **gọi trực tiếp, partial application, currying và pipeline**, không áp dụng máy móc một quy tắc cho mọi API.
4. Phân biệt tham số ổn định (*configuration*) với dữ liệu biến thiên (*data*) và cân nhắc `data-first`/`data-last`.
5. Tách **functional core** và **imperative shell**, giữ tác dụng phụ và phụ thuộc ngoại vi tường minh.
6. Đánh giá một API qua ví dụ sử dụng, luật cơ bản, khả năng mở rộng và những đánh đổi thực tế.

## 1. Chữ ký API là một hợp đồng giữa người viết và người dùng

Xét hai cách viết:

```ts
function process(a: number, b: number): number {
  return a - a * b;
}
```

và:

```ts
function applyDiscount(
  originalPrice: number,
  discountRate: number
): number {
  return originalPrice * (1 - discountRate);
}
```

Ở dạng thứ nhất, rất khó biết `a`, `b` đại diện cho gì, đơn vị nào hợp lệ và thứ tự của chúng có quan trọng không. Dạng thứ hai khá hơn: tên và tham số thể hiện ý định. Tuy nhiên, vẫn còn những câu hỏi:

- `discountRate` được biểu diễn bằng `0.2` hay `20` khi giảm 20%?
- Giá trị âm, lớn hơn `1` hoặc `NaN` được xử lý thế nào?
- Giá tiền có thể dùng số dấu phẩy động không, hay cần đơn vị nhỏ nhất của tiền tệ?
- Kết quả được làm tròn ra sao?
- Hàm có quyền thay đổi một đối tượng giá ở bên ngoài không?

**Một API rõ ràng có ba tầng hợp đồng**:

| Tầng | Câu hỏi | Cách thể hiện |
|---|---|---|
| **Tên** | Hàm định làm điều gì? | Tên có ý nghĩa nghiệp vụ, nhất quán về động từ |
| **Kiểu** | Đầu vào và đầu ra hợp lệ có hình dạng gì? | Kiểu miền dữ liệu, kiểu hợp, generic, readonly |
| **Ngữ nghĩa** | Các điều kiện, lỗi, thứ tự và tác dụng phụ là gì? | Quy ước rõ, kiểm tra biên, luật, ví dụ và kiểm thử |

Không có một chữ ký kiểu nào tự chứng minh toàn bộ ý nghĩa chương trình. TypeScript có thể bảo đảm số lượng và loại tham số ở mức biên dịch, nhưng **không tự kiểm tra tỷ lệ có nằm trong khoảng `[0,1]`**, hay liệu hàm có lén ghi log. Cần đồng bộ tên, kiểu và cách cài đặt.

### 1.1. API được thiết kế từ nơi gọi

Thay vì chỉ nhìn thân hàm, hãy phác thảo vài lời gọi:

```ts
const discounted = applyDiscount(1000, 0.2);
const highlighted = products.filter(isAvailable);
const names = users.map(toDisplayName);
```

Sau đó đọc các lời gọi như một câu có nghĩa:

- “Áp dụng giảm giá 20% cho giá 1000”.
- “Lọc những sản phẩm còn hàng”.
- “Ánh xạ người dùng thành tên hiển thị”.

Nếu người đọc phải mở định nghĩa để hiểu **một tham số là gì**, đó là tín hiệu nên cải thiện tên, kiểu hoặc cấu trúc đối số.

## 2. Đặt tên hàm theo hành vi, tránh các từ chung chung

### 2.1. Động từ nên nói lên loại hành vi

| Ý định | Tên gợi ý | Tên dễ gây nhầm |
|---|---|---|
| Tính giá trị mới | `calculateTotal`, `computeTax` | `handle`, `process` |
| Chuyển đổi biểu diễn | `formatAmount`, `normalizeEmail` | `fix`, `updateData` |
| Kiểm tra điều kiện | `isEligible`, `hasPermission` | `check`, `permission` |
| Tìm giá trị có thể thiếu | `findUserById` | `getUser` nếu hành vi thiếu không rõ |
| Phân tích đầu vào có thể sai | `parsePositiveInt` | `convert` nếu lỗi không rõ |
| Tạo giá trị dữ liệu | `createOrder`, `buildSummary` | `doOrder` |
| Thực hiện I/O hoặc thay đổi môi trường | `saveOrder`, `sendEmail` | `makeOrder` khi thực tế có ghi dữ liệu |

Các động từ như `get`, `read`, `fetch`, `find` thường mang kỳ vọng khác nhau giữa các dự án. Ví dụ `fetch` thường gợi ý I/O hoặc network, còn `find` có thể gợi ý giá trị không tồn tại là điều bình thường. Không có từ điển phổ quát, nhưng **quy ước nhất quán trong một API** sẽ giảm sự mơ hồ.

### 2.2. Tên hàm predicate là một câu hỏi đúng/sai

```ts
type Product = Readonly<{
  name: string;
  stock: number;
}>;

const isAvailable = (product: Product): boolean =>
  product.stock > 0;

const products: readonly Product[] = [
  { name: "A", stock: 0 },
  { name: "B", stock: 3 }
];

const available = products.filter(isAvailable);
// Chỉ chứa sản phẩm B.
```

`isAvailable` nói rõ đây là **điều kiện boolean**, phù hợp cách đọc `filter(isAvailable)`. Tránh đặt tên `available` rồi trả boolean nếu tên đó thường được hiểu như một giá trị hoặc danh sách.

### 2.3. Đừng hứa nhiều hơn điều hàm bảo đảm

Tên `validateOrder` dễ gợi ý “đảm bảo đơn hàng hợp lệ”, trong khi hàm có thể chỉ kiểm tra một điều kiện. Khi chỉ kiểm tra một quy tắc, tên như `hasValidQuantity` hoặc `isShippingAddressPresent` thường chính xác hơn.

Một hàm tên `sortUsers` có thể khiến người dùng băn khoăn nó **trả mảng mới hay sửa mảng gốc**. Nếu môi trường có cả phiên bản biến đổi tại chỗ và phiên bản bất biến, nên dùng quy ước rõ:

```ts
function sortNamesCopy(names: readonly string[]): string[] {
  return [...names].sort((a, b) => a.localeCompare(b));
}
```

Tên `sortNamesCopy` tuy dài hơn nhưng làm rõ việc tạo bản sao. Nếu thư viện dùng quy ước mọi hàm đều trả giá trị mới, có thể chọn tên ngắn hơn và công bố tính bất biến như một **hợp đồng chung**.

## 3. Kiểu là công cụ thiết kế, không chỉ để tránh lỗi biên dịch

### 3.1. Phân biệt các khái niệm có cùng biểu diễn kỹ thuật

`number` có thể là tuổi, phần trăm, số tiền, điểm số hoặc khoảng thời gian. Nếu các giá trị có cùng kiểu nhưng **không được hoán đổi cho nhau**, chữ ký nên có cách diễn đạt rõ hơn.

Ví dụ đơn giản:

```ts
type Discount = Readonly<{
  rate: number; // Tỷ lệ trong khoảng 0..1 sau khi kiểm tra.
}>;

type Price = Readonly<{
  cents: number; // Số đơn vị tiền nhỏ nhất, nguyên và không âm.
}>;

function applyDiscountToPrice(
  price: Price,
  discount: Discount
): Price {
  return {
    cents: Math.round(price.cents * (1 - discount.rate))
  };
}
```

Ngay trong chữ ký đã rõ `Price` và `Discount` **không phải cùng một loại tham số**. Tuy nhiên, các đối tượng `Price` và `Discount` có thể được tạo sai nếu không kiểm tra đầu vào. Hàm trên giả định dữ liệu **đã hợp lệ**, và chọn chính sách làm tròn đến đơn vị tiền nhỏ nhất. Trong ứng dụng thực, cần kiểm tra giới hạn số nguyên an toàn, tỷ lệ hợp lệ và quy tắc làm tròn nghiệp vụ.

### 3.2. Đưa kiểm tra biên vào constructor có kiểu kết quả

Khi dữ liệu đến từ bên ngoài, một API xây giá trị hợp lệ có thể trả `Result` thay vì ném ngoại lệ cho lỗi dự kiến:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

function ok<A>(value: A): Result<A, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

type PriceError =
  | "NEGATIVE_PRICE"
  | "UNSAFE_AMOUNT";

function makePrice(cents: number): Result<Price, PriceError> {
  if (!Number.isSafeInteger(cents)) {
    return err("UNSAFE_AMOUNT");
  }
  if (cents < 0) {
    return err("NEGATIVE_PRICE");
  }
  return ok({ cents });
}

type DiscountError = "INVALID_DISCOUNT";

function makeDiscount(rate: number): Result<Discount, DiscountError> {
  if (!Number.isFinite(rate) || rate < 0 || rate > 1) {
    return err("INVALID_DISCOUNT");
  }
  return ok({ rate });
}
```

Thay vì `applyDiscountToPrice(1000, 20)` với hai con số mơ hồ, API khuyến khích:

```ts
const maybePrice = makePrice(1000);
const maybeDiscount = makeDiscount(0.2);

if (maybePrice.ok && maybeDiscount.ok) {
  const finalPrice = applyDiscountToPrice(
    maybePrice.value,
    maybeDiscount.value
  );
  // finalPrice.cents === 800
}
```

**Lưu ý về độ chính xác:** đây là mô hình giảng dạy dùng `number` với số nguyên ở đơn vị nhỏ nhất. Tính toán nhân với tỷ lệ vẫn dùng số dấu phẩy động và làm tròn; ứng dụng tài chính cần chọn chính sách số học, thuế và làm tròn chính xác hơn tùy yêu cầu. Kiểu `Readonly` cũng không tự đóng băng đối tượng tại runtime.

### 3.3. Tránh biến mọi thứ thành `string` hoặc `boolean`

Một API với nhiều boolean ít mang ý nghĩa:

```ts
function renderReport(
  text: string,
  compact: boolean,
  includeTitle: boolean
): string {
  return (includeTitle ? "Báo cáo: " : "") +
    (compact ? text.trim() : text);
}

renderReport("  Doanh thu  ", true, false);
// true và false có nghĩa gì nếu chỉ nhìn lời gọi?
```

Đưa ý định vào tên trường:

```ts
type ReportOptions = Readonly<{
  layout: "compact" | "normal";
  includeTitle: boolean;
}>;

function renderReportWithOptions(
  text: string,
  options: ReportOptions
): string {
  const body = options.layout === "compact" ? text.trim() : text;
  return (options.includeTitle ? "Báo cáo: " : "") + body;
}

renderReportWithOptions("  Doanh thu  ", {
  layout: "compact",
  includeTitle: false
});
```

Khi số lượng tham số tăng hoặc có các lựa chọn độc lập, **đối tượng cấu hình có tên trường** thường rõ hơn ba, bốn giá trị vị trí. Nhưng với hàm toán học ngắn như `add(a, b)`, biến tất cả đối số thành đối tượng lại có thể quá rườm rà.

## 4. Chọn thứ tự tham số: `data-first` và `data-last`

Một quyết định mang tính thiết kế trong API hàm là **đưa dữ liệu vào trước hay sau các tham số điều khiển**.

### 4.1. `Data-first`: thuận tiện gọi trực tiếp

```ts
function filterByMinScore(
  scores: readonly number[],
  minimum: number
): number[] {
  return scores.filter(score => score >= minimum);
}

const passed = filterByMinScore([40, 60, 90], 60);
// [60, 90]
```

Ưu điểm của **data-first**:

- Dễ nhận ra **đối tượng đang được xử lý** ngay ở đối số đầu tiên.
- Tự nhiên với nhiều API hướng dữ liệu và phương thức đối tượng, chẳng hạn `array.map(f)`.
- Thuận tiện khi lời gọi độc lập, dữ liệu đã có sẵn tại nơi gọi.

Nhược điểm: nếu muốn tái sử dụng “lọc theo điểm tối thiểu 60” như một hàm một ngôi, ta cần một wrapper hoặc API hỗ trợ partial application.

### 4.2. `Data-last`: thuận tiện tạo hàm chuyên biệt

```ts
function filterAtLeast(minimum: number) {
  return (scores: readonly number[]): number[] =>
    scores.filter(score => score >= minimum);
}

const passed60 = filterAtLeast(60);

const a = passed60([40, 60, 90]); // [60, 90]
const b = passed60([70, 30, 80]); // [70, 80]
```

Ở đây `minimum` là **cấu hình ổn định**, còn `scores` là **dữ liệu thay đổi theo lần gọi**. Cách sắp xếp `configuration → data` giúp tạo hàm `passed60` bằng **partial application**: cố định một phần thông số để nhận hàm có thể tái sử dụng.

Đây không phải quy luật bắt buộc của Functional Programming. Điều quan trọng là **cách dùng thực tế của API**. Nếu hàm chủ yếu dùng trong pipeline và thường cố định cấu hình trước, data-last có lợi. Nếu hàm chủ yếu được gọi trực tiếp với dữ liệu đã có, data-first có thể rõ hơn.

### 4.3. So sánh hai lựa chọn

| Tiêu chí | Data-first | Data-last |
|---|---|---|
| Cách gọi độc lập | `filter(data, predicate)` | `filter(predicate)(data)` |
| Tái sử dụng cấu hình | Cần wrapper hoặc partial helper | Tự nhiên khi trả hàm |
| Tích hợp API JavaScript chuẩn | Gần nhiều phương thức như `array.filter` | Cần hàm tiện ích riêng |
| Đọc pipeline dữ liệu | Có thể cần lambda bọc | Dễ truyền một hàm một ngôi vào `pipe` |
| Rủi ro | Thứ tự dễ dài dòng khi cố định cấu hình | Nhiều cặp ngoặc, hàm bậc cao có thể khó hiểu |

**Khuyến nghị thực hành:** chọn quy ước nhất quán cho một nhóm API, ghi rõ ở tài liệu và đừng trộn hai kiểu tùy tiện nếu người dùng khó phân biệt.

## 5. Currying và partial application không phải lúc nào cũng giống nhau

**Currying** biến hàm nhiều tham số thành chuỗi các hàm nhận từng tham số:

\[
f:(A,B)\rightarrow C
\quad\Rightarrow\quad
\operatorname{curry}(f):A\rightarrow(B\rightarrow C).
\]

Ví dụ:

```ts
const multiply = (a: number, b: number): number => a * b;

const multiplyCurried = (a: number) =>
  (b: number): number => a * b;

const triple = multiplyCurried(3);

triple(5);               // 15
multiplyCurried(3)(5);   // 15
multiply(3, 5);          // 15
```

**Partial application** là việc cố định một số tham số để tạo hàm mới. Currying là một cách giúp partial application trở nên tự nhiên, nhưng ta có thể cố định tham số bằng closure mà không cần curry toàn bộ hàm:

```ts
const tripleDirect = (value: number): number =>
  multiply(3, value);
```

Không nên curry mọi API chỉ để “trông giống lập trình hàm”. Nếu việc gọi thường xuyên cần tất cả tham số cùng lúc, hàm đa tham số trực tiếp có thể dễ đọc hơn. Nếu một hàm được chuyên biệt hóa theo tham số cấu hình nhiều lần, curry hoặc hàm bậc cao là lựa chọn hữu ích.

### 5.1. Thứ tự tham số ảnh hưởng tên hàm được tạo

```ts
const divideBy = (denominator: number) =>
  (numerator: number): number =>
    numerator / denominator;

const half = divideBy(2);

half(10); // 5
```

Tên `divideBy` làm rõ tham số đầu là **mẫu số**, tránh nhầm với một hàm tên chung chung `divide` có thể hiểu `divide(a)(b)` là `a/b` hoặc `b/a`. Với phép toán **không giao hoán** như trừ và chia, tên và thứ tự càng cần tường minh.

Nếu mẫu số bằng 0, ví dụ này cho kết quả theo số học JavaScript (`Infinity` hoặc `NaN` trong các trường hợp tương ứng). Một API nghiệp vụ có yêu cầu nghiêm ngặt nên kiểm tra và trả lỗi có kiểu thay vì chấp nhận giá trị đặc biệt một cách vô thức.

## 6. Thiết kế hàm cho pipeline: mỗi bước có một nhiệm vụ

Một pipeline rõ ràng thường là chuỗi các **hàm một ngôi**, trong đó đầu ra của bước trước phù hợp với đầu vào của bước sau:

\[
A \xrightarrow{f} B \xrightarrow{g} C.
\]

Ta có thể viết trực tiếp:

```ts
const normalizeName = (name: string): string =>
  name.trim().toLowerCase();

const hasText = (name: string): boolean =>
  name.length > 0;

const inputName = "  LAN  ";

const normalized = normalizeName(inputName);
const valid = hasText(normalized);
// normalized === "lan"; valid === true
```

Với hai bước, lời gọi lồng nhau hoặc các biến trung gian là đủ:

```ts
const validAgain = hasText(normalizeName(inputName));
```

Khi pipeline dài, một `pipe` hỗ trợ tuần tự một số hàm có thể tăng khả năng đọc. Ví dụ tối giản với **ba bước có kiểu tường minh**:

```ts
function pipe3<A, B, C, D>(
  input: A,
  first: (value: A) => B,
  second: (value: B) => C,
  third: (value: C) => D
): D {
  return third(second(first(input)));
}

const result = pipe3(
  "  Lan  ",
  (s: string) => s.trim(),
  (s: string) => s.toLowerCase(),
  (s: string) => s.length
);

// result === 3
```

Hàm `pipe3` minh họa việc **kiểu đầu ra của bước trước phải tương thích với kiểu đầu vào của bước sau**. Một thư viện production có thể cung cấp `pipe` với nhiều overload hoặc cú pháp khác, nhưng kiểu ở từng bước vẫn quan trọng.

### 6.1. Tránh point-free làm mất ý nghĩa nghiệp vụ

*Point-free style* là cách ghép hàm mà không nhắc trực tiếp tới đối số cuối:

```ts
const isNonEmpty = (value: string): boolean =>
  value.length > 0;

const normalize = (value: string): string =>
  value.trim();

const isMeaningful = (value: string): boolean =>
  isNonEmpty(normalize(value));
```

Ở đây có thể viết bằng các combinator hợp thành tổng quát, nhưng tên `isMeaningful` và thân hàm ngắn vẫn dễ hiểu. Không nên hy sinh tên biến hoặc bối cảnh nghiệp vụ chỉ để tránh viết một lambda.

## 7. Thiết kế `map`, `filter` và `reduce` dễ dùng mà không gây bất ngờ

### 7.1. Hàm truyền cho `map` nên nói rõ kết quả

```ts
type User = Readonly<{
  firstName: string;
  lastName: string;
}>;

function toDisplayName(user: User): string {
  return [user.firstName, user.lastName]
    .map(part => part.trim())
    .filter(part => part.length > 0)
    .join(" ");
}

const users: readonly User[] = [
  { firstName: "Lan", lastName: "Nguyễn" },
  { firstName: "An", lastName: "Trần" }
];

const displayNames = users.map(toDisplayName);
// ["Lan Nguyễn", "An Trần"]
```

Tên `toDisplayName` gợi ý chuyển **User → string**. Nếu gọi là `handleUser`, người đọc có thể nghĩ nó ghi dữ liệu hoặc thực hiện một hành động khác.

### 7.2. Predicate nên có thể tái sử dụng

```ts
function hasLastName(user: User): boolean {
  return user.lastName.trim().length > 0;
}

const validUsers = users.filter(hasLastName);
```

Một predicate thuần khiết có thể được dùng trong `filter`, bài kiểm thử hay kiểm tra trước khi tạo dữ liệu. Không nên để `hasLastName` tự ghi log, sửa đối tượng hoặc ném ngoại lệ vì thiếu một thuộc tính mà kiểu đã bảo đảm tồn tại.

### 7.3. `reduce` cần nói rõ accumulator và đơn vị

```ts
type LineItem = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

function lineTotalCents(item: LineItem): number {
  return item.unitPriceCents * item.quantity;
}

function sumLineTotalsCents(items: readonly LineItem[]): number {
  return items
    .map(lineTotalCents)
    .reduce((sum, cents) => sum + cents, 0);
}
```

Tên `sumLineTotalsCents` mô tả rõ **đơn vị** và **quy tắc gộp**; giá trị khởi tạo `0` là phần tử đơn vị của phép cộng. Ví dụ giả định giá và số lượng đều là số nguyên hợp lệ, không âm và không làm tràn miền số nguyên an toàn. Một API thực tế nên kiểm tra các ràng buộc này tại ranh giới.

Đối với phép gộp không kết hợp (hoặc số học dấu phẩy động), đổi cách nhóm của `reduce` có thể làm thay đổi kết quả. API có thể nói rõ liệu thứ tự có ý nghĩa và có cho phép xử lý song song hay không.

## 8. Tham số tùy chọn, cấu hình và các giá trị mặc định

Một API dễ sử dụng không nên bắt mọi người gọi lặp lại cùng những lựa chọn mặc định:

```ts
type NormalizeOptions = Readonly<{
  trim: boolean;
  lowercase: boolean;
}>;

const defaultNormalizeOptions: NormalizeOptions = {
  trim: true,
  lowercase: false
};

function normalizeLabel(
  input: string,
  options: NormalizeOptions = defaultNormalizeOptions
): string {
  const trimmed = options.trim ? input.trim() : input;
  return options.lowercase ? trimmed.toLowerCase() : trimmed;
}

normalizeLabel("  Hello  "); // "Hello"
normalizeLabel("  Hello  ", {
  trim: true,
  lowercase: true
}); // "hello"
```

Ở đây đối tượng cấu hình có tên trường giúp tránh các cặp boolean mơ hồ. Giá trị mặc định được xác định tại một nơi, nhưng **không phải mọi cấu hình đều nên có mặc định**. Nếu việc thiếu cấu hình có thể dẫn đến quyết định nghiệp vụ sai, yêu cầu người gọi truyền rõ sẽ tốt hơn.

### 8.1. Cấu hình ổn định và dữ liệu biến đổi

Nếu nhiều nhãn đều phải được chuẩn hóa theo cùng chính sách, có thể cung cấp một API dạng **factory**:

```ts
function createNormalizer(options: NormalizeOptions) {
  return (input: string): string =>
    normalizeLabel(input, options);
}

const normalizeForSearch = createNormalizer({
  trim: true,
  lowercase: true
});

const searchKeys = ["  Lan ", "AN "].map(normalizeForSearch);
// ["lan", "an"]
```

Đây là cách đóng gói một **chính sách ổn định** vào closure. Nó khác với dùng một biến toàn cục dễ bị thay đổi: ở đây mỗi hàm được tạo mang một cấu hình được truyền vào tường minh. Tuy nhiên, `Readonly` không tự đóng băng đối tượng cấu hình ở runtime; nếu tham chiếu bị sửa bên ngoài, hành vi có thể thay đổi. Khi cần bảo đảm thực sự, nên sao chép dữ liệu cấu hình hoặc dùng cơ chế bất biến phù hợp.

## 9. Kiểu trả về cho lỗi và giá trị thiếu

Một API không nên dùng cùng một kiểu để biểu thị nhiều tình huống mà người gọi cần phân biệt.

### 9.1. `Option` cho “không tìm thấy” bình thường

```ts
type Option<A> =
  | Readonly<{ kind: "some"; value: A }>
  | Readonly<{ kind: "none" }>;

function findUserByName(
  users: readonly User[],
  firstName: string
): Option<User> {
  const found = users.find(user => user.firstName === firstName);
  return found === undefined
    ? { kind: "none" }
    : { kind: "some", value: found };
}
```

Ở đây “không có người dùng phù hợp” được xem là **trường hợp hợp lệ**. Chữ ký `Option<User>` buộc người gọi xét cả nhánh `some` lẫn `none`.

### 9.2. `Result` cho dữ liệu không hợp lệ có lý do

```ts
type ParseError = Readonly<{
  kind: "invalid_integer";
  input: string;
}>;

function parseNonNegativeInt(
  input: string
): Result<number, ParseError> {
  if (input.trim() === "") {
    return err({ kind: "invalid_integer", input });
  }

  const value = Number(input);
  if (!Number.isSafeInteger(value) || value < 0) {
    return err({ kind: "invalid_integer", input });
  }

  return ok(value);
}
```

Hàm `parseNonNegativeInt` nói rõ nó nhận chuỗi và **có thể thất bại**. Không nên đặt tên `toNumber` rồi âm thầm dùng `0` khi đầu vào không hợp lệ, bởi đó là một chính sách nghiệp vụ ẩn.

### 9.3. Tác dụng phụ và bất đồng bộ nên hiện diện trong hợp đồng

Nếu hàm đọc dữ liệu từ mạng, người dùng cần biết nó bất đồng bộ và có thể thất bại. Một API ví dụ:

```ts
type LoadError =
  | Readonly<{ kind: "network" }>
  | Readonly<{ kind: "not_found" }>;

type UserRepository = Readonly<{
  findById(
    id: string,
    signal: AbortSignal
  ): Promise<Result<User, LoadError>>;
}>;
```

Ở đây `Promise` thể hiện kết quả đến sau, `Result` thể hiện hai nhánh thành công/lỗi và `AbortSignal` thể hiện khả năng gửi yêu cầu hủy. Chữ ký **không bảo đảm** mọi thao tác sẽ hủy được ngay; phần hiện thực phải tuân theo hợp đồng cụ thể của nguồn dữ liệu.

**Không nên giấu I/O bên trong một hàm tên `normalizeUser` hoặc `calculateTotal`.** Lỗi và tác dụng phụ cần được tách khỏi phép tính thuần khiết để dễ quan sát, kiểm thử và tái sử dụng.

## 10. Tiêm phụ thuộc rõ ràng thay cho đọc môi trường ẩn

Một thiết kế khó kiểm thử:

```ts
// Phản ví dụ: hàm phụ thuộc môi trường toàn cục.
function createGreetingHidden(name: string): string {
  return name + " - " + new Date().toISOString();
}
```

Hàm có tham số `name` nhưng còn phụ thuộc **thời gian hiện tại**. Hai lần gọi cùng một tên tại các thời điểm khác nhau có thể khác kết quả. Để đưa phụ thuộc vào hợp đồng, hãy truyền thời điểm như dữ liệu:

```ts
function createGreeting(
  name: string,
  timestamp: string
): string {
  return name.trim() + " - " + timestamp;
}

const timestamp = "2026-01-01T00:00:00.000Z";
const message = createGreeting("Lan", timestamp);
```

Ở ranh giới I/O, một hàm khác có thể đọc đồng hồ rồi gọi `createGreeting`. Khi ấy phần tính toán dễ kiểm thử vì không cần giả lập toàn bộ môi trường chạy.

### 10.1. Tiêm bộ đọc dữ liệu thay vì gắn cứng vào `fetch`

Một hàm nghiệp vụ dùng repository rõ ràng:

```ts
async function displayUserName(
  repository: UserRepository,
  userId: string,
  signal: AbortSignal
): Promise<Result<string, LoadError>> {
  const result = await repository.findById(userId, signal);

  return result.ok
    ? ok(toDisplayName(result.value))
    : result;
}
```

Tham số `repository` là một **phụ thuộc cần cho tác dụng phụ**, `userId` là dữ liệu truy vấn và `signal` điều khiển vòng đời tác vụ. Nếu mỗi lần gọi cùng repository, có thể tạo một hàm chuyên biệt hóa:

```ts
function createDisplayUserName(repository: UserRepository) {
  return (userId: string, signal: AbortSignal) =>
    displayUserName(repository, userId, signal);
}
```

Điều này giảm việc lặp lại tham số phụ thuộc ở nhiều nơi, nhưng không nên che giấu phụ thuộc đến mức người dùng không biết hàm có I/O. Phần tên, kiểu trả về và tài liệu vẫn phải phản ánh đây là công việc bất đồng bộ.

## 11. Trường hợp thiết kế lại API từng bước

Giả sử cần tính tổng tiền của một giỏ hàng sau khi giảm giá. Một thiết kế ban đầu:

```ts
function calc(
  items: { p: number; q: number }[],
  x: number,
  y: boolean
): number {
  const total = items.reduce((s, item) => s + item.p * item.q, 0);
  return y ? total * (1 - x) : total;
}
```

Đoạn mã này có một số vấn đề:

- Tên `calc`, `p`, `q`, `x` và `y` không mô tả miền dữ liệu.
- `y` là boolean mơ hồ, khó đọc ở lời gọi.
- `x` có thể là tỷ lệ `0..1` hoặc phần trăm `0..100`.
- Chữ ký nhận mảng có thể thay đổi dù hàm chỉ cần đọc.
- Không rõ số tiền là đơn vị nào và cách làm tròn được xử lý ở đâu.

### 11.1. Bước 1 — Đặt tên dữ liệu và chính sách

```ts
type CartLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

type CheckoutPolicy = Readonly<{
  discountRate: number;
  applyDiscount: boolean;
}>;
```

Mặc dù ở mức này đã rõ hơn, việc dùng boolean `applyDiscount` khiến trạng thái “không giảm giá nhưng vẫn truyền một tỷ lệ khác 0” có thể tồn tại. Nếu logic chỉ có hai khả năng **không giảm giá** hoặc **giảm giá theo tỷ lệ**, một kiểu hợp có nhãn diễn đạt chặt hơn.

### 11.2. Bước 2 — Dùng kiểu hợp cho lựa chọn nghiệp vụ

```ts
type DiscountPolicy =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "rate"; rate: number }>;

function applyDiscountPolicy(
  subtotalCents: number,
  policy: DiscountPolicy
): number {
  switch (policy.kind) {
    case "none":
      return subtotalCents;
    case "rate":
      return Math.round(subtotalCents * (1 - policy.rate));
  }
}
```

Hợp kiểu buộc người gọi chọn một trường hợp. Nếu là `none`, không có trường `rate` thừa gây hiểu lầm.

### 11.3. Bước 3 — Chia thành các hàm thuần khiết nhỏ

```ts
function calculateLineTotalCents(line: CartLine): number {
  return line.unitPriceCents * line.quantity;
}

function calculateSubtotalCents(
  lines: readonly CartLine[]
): number {
  return lines
    .map(calculateLineTotalCents)
    .reduce((sum, value) => sum + value, 0);
}

function calculateCheckoutTotalCents(
  lines: readonly CartLine[],
  policy: DiscountPolicy
): number {
  const subtotal = calculateSubtotalCents(lines);
  return applyDiscountPolicy(subtotal, policy);
}

const cart: readonly CartLine[] = [
  { unitPriceCents: 2000, quantity: 2 },
  { unitPriceCents: 1000, quantity: 1 }
];

const totalCents = calculateCheckoutTotalCents(cart, {
  kind: "rate",
  rate: 0.1
});
// Subtotal = 5000; tổng sau giảm = 4500.
```

Trong ví dụ này, các hàm **chỉ nhận dữ liệu và trả dữ liệu**. Chúng không đọc đồng hồ, gửi yêu cầu mạng hay sửa giỏ hàng bên ngoài. Việc lưu hóa đơn, ghi thanh toán hoặc gửi email nên diễn ra ở **lớp điều phối I/O** có hợp đồng riêng.

**Điều kiện giới hạn:** những hàm trên giả định dữ liệu đã được kiểm tra: `unitPriceCents` và `quantity` là số nguyên không âm phù hợp, `rate` nằm trong khoảng `0..1` và các phép tính không vượt giới hạn số nguyên an toàn. Ở hệ thống thực, hãy xây constructor/validator có kiểu `Result`, chính sách làm tròn và quy tắc xử lý tiền tệ rõ ràng trước khi chạy phép tính. Tính thuần khiết không tự đồng nghĩa với tính đúng đắn của miền nghiệp vụ.

### 11.4. Bước 4 — Chọn API cho nhiều điểm sử dụng

Nếu hầu hết nơi gọi có **giỏ hàng và chính sách đều đã sẵn**, `calculateCheckoutTotalCents(lines, policy)` dạng data-first là dễ hiểu.

Nếu ứng dụng thường xuyên sử dụng **một chính sách cố định** để tính nhiều giỏ hàng, có thể thêm helper:

```ts
function checkoutWith(policy: DiscountPolicy) {
  return (lines: readonly CartLine[]): number =>
    calculateCheckoutTotalCents(lines, policy);
}

const tenPercentOff = checkoutWith({
  kind: "rate",
  rate: 0.1
});

const totals = [
  [{ unitPriceCents: 1000, quantity: 1 }],
  [{ unitPriceCents: 2000, quantity: 1 }]
].map(tenPercentOff);

// totals = [900, 1800]
```

Hai API **không nhất thiết phải loại trừ nhau**. Thư viện có thể cung cấp một hàm cơ sở rõ ràng và một helper tạo hàm chuyên biệt, miễn tên và chức năng không làm người gọi nhầm lẫn.

## 12. Tên, kiểu và thứ tự tham số liên quan tới khả năng tiến hóa API

Một thiết kế API tốt cần tính đến thay đổi về sau:

**Trường hợp thêm tham số cấu hình.** Nếu hôm nay có hai lựa chọn định dạng, ngày mai có thể có năm lựa chọn. Đối tượng `options` có tên trường sẽ dễ mở rộng hơn một chuỗi tham số boolean. Tuy nhiên, thay đổi giá trị mặc định cũng có thể thay đổi hành vi của người dùng cũ, cần quản lý phiên bản hoặc hợp đồng tương thích.

**Trường hợp thêm nhánh lỗi.** Nếu một hàm đang trả `Result<A, E>`, mở rộng thêm mã lỗi sẽ khiến người dùng cần bổ sung xử lý ở những nơi duyệt đầy đủ loại lỗi. Đây có thể là một thay đổi hợp đồng đáng kể, không chỉ là chi tiết cài đặt.

**Trường hợp đổi thứ tự tham số.** Với hai giá trị cùng kiểu `number`, TypeScript có thể **không phát hiện** khi người dùng truyền ngược `rate` và `price`. Bởi vậy, những quyết định thứ tự và tên tham số nên được đưa ra sớm, nhất quán và kiểm tra bằng ví dụ nơi gọi.

**Trường hợp đổi hàm thuần thành I/O.** Một hàm `A → B` chuyển sang `A → Promise<B>` là thay đổi lớn đối với các pipeline đang dùng. Không nên lén thêm I/O vào thân mà vẫn giữ tên có vẻ chỉ biến đổi dữ liệu.

### 12.1. Các nguyên tắc kiểm thử hợp đồng

| Phần hợp đồng | Cách kiểm thử hữu ích |
|---|---|
| Tên và thứ tự | Viết ví dụ lời gọi thực tế; kiểm tra nhầm tham số |
| Kiểu miền dữ liệu | Kiểm tra trường hợp biên và từ chối giá trị không hợp lệ |
| Hàm thuần khiết | Cùng đầu vào cho cùng đầu ra; không sửa tham số |
| Tính bất biến | Đầu vào không thay đổi sau khi gọi hàm |
| Giá trị thiếu/lỗi | Mọi nhánh `Option`/`Result` có tình huống kiểm thử |
| Hàm bậc cao | Hàm chuyên biệt hóa hoạt động đúng với nhiều dữ liệu |
| Pipeline | Kiểu giữa các bước khớp và thứ tự phép biến đổi rõ |
| I/O và hủy | Fake repository, lỗi dự kiến, tín hiệu hủy và cleanup |

Với những API có luật đại số, có thể thêm **property-based testing** để kiểm tra nhiều dữ liệu được sinh tự động. Ví dụ, một hàm `normalize` được kỳ vọng lũy đẳng thì nên thử `normalize(normalize(x)) = normalize(x)`; nhưng không được tự áp dụng luật này cho mọi phép biến đổi chỉ vì tên gọi giống “chuẩn hóa”.

## 13. Checklist ngắn trước khi công bố một API

Trước khi đưa một hàm vào thư viện hoặc dùng rộng rãi, hãy đọc lại các câu hỏi:

1. **Tên** có nêu đúng hành vi? Có dùng từ quá chung như `process`, `handle`, `doSomething` không?
2. **Tham số** có tên và kiểu biểu đạt đơn vị, vai trò và ràng buộc? Có nhiều boolean hoặc nhiều `number` dễ đảo vị trí không?
3. **Thứ tự** có phù hợp với cách sử dụng chủ yếu? Có cần chuyên biệt hóa cấu hình bằng partial application không?
4. **Kiểu kết quả** có nêu rõ trường hợp thiếu dữ liệu, lỗi nghiệp vụ và I/O bất đồng bộ không?
5. **Tác dụng phụ** có nằm trong hợp đồng? Có hàm nào tên như phép biến đổi thuần nhưng âm thầm đọc hoặc ghi môi trường không?
6. **Tính bất biến** có được tôn trọng ở mức hành vi, không chỉ dựa trên `readonly` trong hệ thống kiểu?
7. **Cách hợp thành** có dễ đọc không? Có chọn `data-first`/`data-last` nhất quán, không thêm nhiều abstraction không cần thiết không?
8. **Khả năng thay đổi về sau** có được cân nhắc? Các lựa chọn mặc định, nhánh lỗi và cách làm tròn có được công bố rõ không?

Không có API hoàn hảo cho mọi dự án. Mục tiêu là giảm **chi phí hiểu và chi phí dùng sai**, đồng thời để hệ thống có các ranh giới rõ ràng giữa miền dữ liệu, phép biến đổi và tác dụng phụ.

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao `process(a: number, b: number): number` là chữ ký kém rõ ràng? Hãy đề xuất tên và tên tham số cho trường hợp tính giá sau giảm.

**Câu 2.** Cho hai API `filterByMinimum(values, minimum)` và `filterAtLeast(minimum)(values)`. API nào phù hợp hơn khi thường xuyên tạo một hàm lọc theo mức `60`? Vì sao?

**Câu 3.** Phân biệt **currying** và **partial application**. Viết cách tạo một hàm nhân đôi mà không cần curry hàm nhân hai tham số.

**Câu 4.** Tại sao `renderReport("text", true, false)` khó đọc? Đề xuất cách biểu diễn tốt hơn khi có nhiều lựa chọn độc lập.

**Câu 5.** Một hàm `findUserById` có thể không tìm thấy người dùng nhưng đó là tình huống bình thường. Nên trả `User`, `Option<User>` hay ném ngoại lệ? Giải thích theo hợp đồng nghiệp vụ.

**Câu 6.** Một hàm `loadUser(id)` gọi mạng và có thể thất bại. Chữ ký nào làm rõ hơn tác dụng phụ bất đồng bộ: `User`, `Promise<User>` hay `Promise<Result<User, LoadError>>`? Sự lựa chọn phụ thuộc điều gì?

**Câu 7.** Xét mã `items.sort(compare)` trong JavaScript. Vì sao cần cẩn trọng nếu hàm được quảng bá như một phép biến đổi dữ liệu bất biến? Hãy nêu một cách bảo toàn mảng đầu vào.

**Câu 8.** Trong ví dụ giỏ hàng, tại sao kiểu `DiscountPolicy` có hai nhánh `none` và `rate` rõ hơn cặp `(rate, applyDiscount: boolean)`?

**Câu 9.** Một hàm `normalize` đọc `Date.now()` để thêm thời gian vào kết quả. Nó có còn là pure function không? Nên đổi chữ ký ra sao để phần định dạng có thể kiểm thử thuần khiết?

<details>
<summary>Đáp án gợi ý</summary>

1. Vì tên và tham số không nói lên ý định, đơn vị và thứ tự. Ví dụ `applyDiscount(originalPrice, discountRate)`, tốt hơn nữa dùng kiểu `Price` và `Discount` hợp lệ.
2. `filterAtLeast(60)` cho phép tạo hàm `passed60` dùng nhiều lần. Đó là trường hợp **data-last** thuận tiện cho partial application.
3. Currying đổi hàm nhiều đối số thành chuỗi hàm một đối số. Partial application cố định một số tham số để tạo hàm mới. Có thể viết `const double = (x: number) => multiply(2, x)` với `multiply(a,b)` thông thường.
4. Các boolean vị trí không cho biết ý nghĩa ở nơi gọi. Dùng đối tượng tùy chọn có tên trường, chẳng hạn `{ layout: "compact", includeTitle: false }`.
5. `Option<User>` rõ hơn nếu không tìm thấy là điều bình thường. Nếu không tìm thấy là vi phạm nghiệp vụ có lý do cần báo, `Result<User, NotFoundError>` có thể phù hợp hơn.
6. `Promise<Result<User,LoadError>>` mô tả rõ cả thời điểm có kết quả và lỗi dự kiến. `Promise<User>` vẫn có thể hợp lệ nếu dự án quy định Promise rejection và lớp gọi xử lý ngoại lệ rõ ràng; điều quan trọng là hợp đồng nhất quán.
7. `Array.prototype.sort` **sửa chính mảng được gọi**. Có thể dùng `[...items].sort(compare)`, hoặc phương thức trả mảng mới nếu runtime hỗ trợ, thay vì sửa đầu vào.
8. Kiểu hợp loại bỏ trạng thái mâu thuẫn “không giảm giá nhưng vẫn chứa tỷ lệ”, khiến người gọi phải chọn một chính sách nghiệp vụ rõ ràng.
9. Không, vì cùng đầu vào có thể cho kết quả khác theo thời điểm. Đọc đồng hồ ở lớp I/O và truyền `timestamp` như một tham số cho hàm định dạng thuần khiết.

</details>

## Ghi nhớ

- **Tên hàm** nên thể hiện đúng hành vi có thể quan sát; tránh động từ chung chung, làm rõ hàm tính toán, kiểm tra, tìm kiếm hay thực hiện I/O.
- **Kiểu** phải giúp phân biệt các khái niệm nghiệp vụ, trường hợp thiếu giá trị và lỗi dự kiến; TypeScript không tự đảm bảo tất cả bất biến runtime.
- **Thứ tự tham số** là quyết định sử dụng API: `data-first` thuận tiện khi gọi trực tiếp, `data-last` thuận tiện khi cố định cấu hình để tạo hàm một ngôi và ghép pipeline.
- **Currying và partial application** là công cụ, không phải đích đến; chỉ áp dụng khi chúng làm mã dễ dùng và dễ hiểu hơn.
- **Pure function, dữ liệu bất biến và ranh giới I/O tường minh** giúp API dễ hợp thành, kiểm thử và thay đổi.
- Thiết kế API nên được đánh giá từ **nơi gọi, những trường hợp biên và khả năng dùng sai**, không chỉ từ thân cài đặt.
