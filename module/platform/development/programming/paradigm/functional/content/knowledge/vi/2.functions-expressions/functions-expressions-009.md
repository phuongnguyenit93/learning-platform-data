# Hàm ẩn danh, hàm có tên và lựa chọn theo khả năng đọc

Trong lập trình hàm, **hàm là một giá trị**: ta có thể gán hàm vào biến, truyền cho hàm khác, trả hàm về từ một hàm và hợp thành các phép biến đổi từ những hàm nhỏ. JavaScript và TypeScript cung cấp nhiều cách viết hàm, từ `function` có tên, biểu thức hàm ẩn danh đến arrow function. Cú pháp nào cũng có thể hữu ích; điều quyết định cách chọn là **người đọc có hiểu được ý định và hợp đồng của hàm tại nơi sử dụng hay không**.

Bài học nằm trong chương **Hàm và biểu thức** của module **`FUNCTIONAL_PROGRAMMING`**. Ta sẽ kết nối việc đặt tên hàm với các mục tiêu lớn hơn của lập trình hàm: viết hàm thuần, hạn chế thay đổi dữ liệu, sử dụng hàm bậc cao, hợp thành các bước xử lý và tách tác dụng phụ. Các ví dụ dùng TypeScript, nhưng cách suy nghĩ về tên gọi và khả năng đọc áp dụng được cho nhiều ngôn ngữ có hàm như giá trị.

Sau bài học, bạn có thể:

- Phân biệt **khai báo hàm có tên**, **biểu thức hàm ẩn danh**, **biểu thức hàm có tên** và **arrow function**.
- Chọn cách diễn đạt một callback dựa trên độ phức tạp, mức độ quan trọng của quy tắc và khả năng tái sử dụng.
- Giải thích những khác biệt cần nhớ về `hoisting`, phạm vi tên, `this`, closure và đệ quy.
- Tổ chức chuỗi `filter`, `map`, `reduce` sao cho mỗi bước rõ ý nghĩa nghiệp vụ.
- Tránh nhầm “hàm có tên” với “hàm thuần” hoặc “hàm ẩn danh” với “hàm khó gỡ lỗi”.

## 1. Hàm là giá trị trong mô hình lập trình hàm

Một chương trình có thể coi hàm như đối số của hàm khác:

```ts
type Transformer = (value: number) => number;

const double: Transformer = (value) => value * 2;

const applyTwice = (
  operation: Transformer,
  value: number,
): number => operation(operation(value));

console.log(applyTwice(double, 3)); // 12
```

`double` là một **giá trị có kiểu hàm**. `applyTwice` là **hàm bậc cao** vì nhận một hàm làm đối số. Ta có thể thay `double` bằng một phép biến đổi khác mà không sửa cấu trúc `applyTwice`.

Việc viết hàm dưới dạng có tên hay ẩn danh **không thay đổi nguyên lý hàm là giá trị**. Điều cần cân nhắc là chức năng của hàm có cần một tên riêng để người đọc nhận ra ý nghĩa hay không.

Ví dụ, đây là phép biến đổi đơn giản có thể nhận ra ngay tại nơi gọi:

```ts
const doubled = [1, 2, 3].map((value) => value * 2);
// [2, 4, 6]
```

Nhưng nếu callback kiểm tra một chính sách dài và được lặp lại ở nhiều nơi, việc gói nó thành hàm có tên giúp biểu diễn cùng một quy tắc bằng một thuật ngữ chung.

## 2. Bốn hình thức viết hàm thường gặp

### 2.1. Khai báo hàm có tên (*function declaration*)

```ts
function calculateSubtotal(
  unitPriceVnd: number,
  quantity: number,
): number {
  return unitPriceVnd * quantity;
}

const subtotal = calculateSubtotal(25_000, 3); // 75000
```

Tên `calculateSubtotal` là một định danh có thể được gọi trong phạm vi khai báo. Hàm có cấu trúc rõ, phù hợp cho một thao tác được dùng nhiều lần hoặc một quy tắc có tên gọi ổn định.

Ở phạm vi module thông thường, khai báo hàm có thể được gọi **trước vị trí khai báo** trong mã nguồn vì cơ chế hoisting của JavaScript. Điều này không có nghĩa là nên sắp xếp các hàm thiếu tổ chức; đặt định nghĩa tại nơi dễ tìm vẫn quan trọng.

### 2.2. Biểu thức hàm ẩn danh (*anonymous function expression*)

```ts
const calculateLineTotal = function (
  unitPriceVnd: number,
  quantity: number,
): number {
  return unitPriceVnd * quantity;
};

const total = calculateLineTotal(25_000, 3); // 75000
```

Từ khóa `function` không có tên ngay sau nó, nên đây là **biểu thức hàm ẩn danh**. Biểu thức tạo ra một giá trị hàm, được gán cho biến `calculateLineTotal`. Biến này là tên mà phần còn lại của chương trình dùng để gọi hàm.

Trong JavaScript hiện đại, tên `calculateLineTotal` có thể được **suy ra** làm thuộc tính `name` của hàm. Vì vậy, “biểu thức ẩn danh” không đồng nghĩa với việc tên hàm luôn rỗng trong công cụ gỡ lỗi.

### 2.3. Biểu thức hàm có tên (*named function expression*)

```ts
const calculateLineTotalNamed = function lineTotal(
  unitPriceVnd: number,
  quantity: number,
): number {
  return unitPriceVnd * quantity;
};

console.log(calculateLineTotalNamed(25_000, 3)); // 75000
```

Đây vẫn là **biểu thức**, nhưng hàm được gắn tên riêng `lineTotal`. Tên này thường chỉ có hiệu lực **bên trong chính thân hàm**, hữu ích cho đệ quy hoặc thể hiện tên khi gỡ lỗi. Bên ngoài, bên gọi sử dụng biến `calculateLineTotalNamed`; không thể mặc nhiên gọi `lineTotal(...)` ở phạm vi ngoài.

Cần phân biệt rõ **tên định danh bên ngoài** và **tên tự tham chiếu bên trong**. Trong một số tình huống, đặt cả hai tên khác nhau chỉ làm tăng độ rối; nên dùng khi tên nội bộ thực sự có ích.

### 2.4. Arrow function

```ts
const calculateLineTotalArrow = (
  unitPriceVnd: number,
  quantity: number,
): number => unitPriceVnd * quantity;
```

Arrow function thuận tiện cho các phép biến đổi ngắn, nhất là khi truyền trực tiếp vào `map`, `filter` hoặc các hàm bậc cao. Cú pháp mũi tên thể hiện giá trị trả về trực tiếp khi dùng dạng biểu thức.

Nếu cần nhiều câu lệnh, dùng thân khối và `return`:

```ts
const calculateDiscount = (
  subtotalVnd: number,
): number => {
  if (subtotalVnd < 200_000) {
    return 0;
  }

  return Math.floor(subtotalVnd * 0.1);
};
```

Trong trường hợp này, arrow function vẫn có thể đọc được. Việc thân hàm có nhiều dòng **không tự động bắt buộc** chuyển sang `function declaration`; hãy chọn cách biểu diễn nhất quán với mã nguồn và trách nhiệm của hàm.

## 3. So sánh ở mức cú pháp và hành vi

| Hình thức | Ví dụ ngắn | Tên để người gọi sử dụng | Đặc điểm cần nhớ |
| --- | --- | --- | --- |
| Khai báo có tên | `function f(x) { return x; }` | `f` | Khai báo hàm được hoist trong phạm vi tương ứng |
| Biểu thức hàm ẩn danh | `const f = function (x) { return x; };` | Biến `f` | Biến `const` chỉ dùng được sau khi khởi tạo |
| Biểu thức hàm có tên | `const f = function inner(x) { return x; };` | `f`; `inner` có hiệu lực trong thân hàm | Hữu ích cho tự tham chiếu |
| Arrow function | `const f = (x) => x;` | Biến `f` nếu được gán | `this` theo phạm vi bao ngoài; không có `arguments` riêng |

Các hình thức trên đều có thể trở thành hàm nhận vào và trả ra dữ liệu. Tuy nhiên, **arrow function và hàm thường không phải lúc nào cũng thay thế được nhau**: ngữ nghĩa `this`, `arguments` và việc dùng với `new` khác nhau. Ta sẽ xét rõ ở phần 7.

### 3.1. Hoisting và thứ tự khởi tạo

Với khai báo hàm ở phạm vi module, cách gọi sau có thể hoạt động:

```ts
const result = triple(4); // 12

function triple(value: number): number {
  return value * 3;
}
```

Trong khi đó, biến `const` chứa hàm chưa thể được dùng trước khi chạy đến vị trí khởi tạo:

```ts
// Đây là ví dụ lỗi; không chạy trong cùng file mẫu phía trên.
const result = tripleArrow(4); // ReferenceError ở runtime

const tripleArrow = (value: number): number => value * 3;
```

Lúc đó, `tripleArrow` nằm trong **temporal dead zone** của khai báo `const`. TypeScript cũng có thể báo lỗi biên dịch vì biến được dùng trước khi khai báo. Điểm khác biệt nằm ở **cách khai báo và khởi tạo biến**, chứ không phải ở độ thuần của hàm.

Tổ chức mã dễ đọc thường quan trọng hơn việc tận dụng hoisting. Không nên dùng khả năng gọi trước khi định nghĩa làm lý do duy nhất để chuyển mọi arrow function sang khai báo hàm.

## 4. Khi callback ẩn danh làm mã dễ đọc hơn

Callback ẩn danh hữu ích khi nó **ngắn, có ý nghĩa hiển nhiên và chỉ cần hiểu ngay tại vị trí gọi**.

```ts
const pricesVnd = [25_000, 40_000, 15_000];

const withTaxVnd = pricesVnd.map(
  (priceVnd) => Math.round(priceVnd * 1.08),
);
```

Trong ví dụ này, giả định tỷ lệ `8%` và quy tắc làm tròn chỉ để minh họa phép ánh xạ; đây không phải hướng dẫn áp dụng thuế. Người đọc có thể hiểu thao tác số học ngay tại chỗ. Nếu đây là chính sách tài chính thực tế phải dùng ở nhiều nơi, nên đặt tên cho chính sách và đưa con số hoặc cách làm tròn vào hợp đồng rõ ràng.

Một trường hợp khác là kết hợp các phép biến đổi đơn giản:

```ts
const names = ["  Lan  ", "  Minh  ", "  An  "];

const normalizedNames = names
  .map((name) => name.trim())
  .filter((name) => name.length >= 3);

// ["Lan", "Minh"]
```

Cấu trúc chuỗi `map` rồi `filter` đủ để người đọc biết trình tự. Nếu tách hai callback này thành `trimWhitespace` và `hasThreeCharacters` chỉ để đạt quy định “không dùng hàm ẩn danh”, số bước điều hướng có thể tăng mà không thêm ý nghĩa.

Tuy nhiên, nếu điều kiện kiểm tra “tên hợp lệ” có quy tắc nghiệp vụ phức tạp hơn (ví dụ xử lý ký tự Unicode, giới hạn độ dài hoặc hiển thị lỗi), nên đưa nó thành hàm có tên và có trường hợp kiểm thử riêng.

## 5. Khi hàm có tên giúp lộ rõ ý định nghiệp vụ

Giả sử một ứng dụng bán vé cần chọn những vé **được phép hoàn tiền**. Chính sách minh họa: vé đã thanh toán, chưa sử dụng và còn ít nhất `24` giờ trước thời gian khởi hành.

Viết toàn bộ điều kiện trong callback:

```ts
type Ticket = Readonly<{
  id: string;
  paid: boolean;
  used: boolean;
  departureEpochMs: number;
  priceVnd: number;
}>;

const nowEpochMs = 1_800_000_000_000;

const eligibleTickets = tickets.filter(
  (ticket) =>
    ticket.paid &&
    !ticket.used &&
    ticket.departureEpochMs - nowEpochMs >= 24 * 60 * 60 * 1000,
);
```

Đoạn mã dựa trên một biến `tickets` giả định có sẵn. Nó chưa quá dài, nhưng có một khái niệm nghiệp vụ cần được nhận diện: **vé đủ điều kiện hoàn tiền**. Ta có thể đặt tên cho nó:

```ts
const HOURS_BEFORE_DEPARTURE = 24;
const MS_PER_HOUR = 60 * 60 * 1000;

function isRefundEligible(
  ticket: Ticket,
  nowEpochMs: number,
): boolean {
  const remainingMs = ticket.departureEpochMs - nowEpochMs;

  return (
    ticket.paid &&
    !ticket.used &&
    remainingMs >= HOURS_BEFORE_DEPARTURE * MS_PER_HOUR
  );
}

const eligibleTickets = tickets.filter(
  (ticket) => isRefundEligible(ticket, nowEpochMs),
);
```

Phần `filter` giờ diễn đạt *đang lọc theo tiêu chí gì*; phần `isRefundEligible` giải thích *tiêu chí ấy gồm những điều kiện nào*. Nếu có thêm API hiển thị trạng thái vé hoặc kiểm tra yêu cầu hoàn tiền, các nơi đó có thể dùng chung quy tắc khi ngữ nghĩa thật sự giống nhau.

Tên `isRefundEligible` còn mang giá trị như một câu phát biểu có thể kiểm chứng. Khi quy tắc thay đổi từ 24 sang 48 giờ, người bảo trì biết cần xem xét nơi nào.

**Chú ý:** Biến thời gian được truyền vào hàm, không đọc trực tiếp `Date.now()` trong thân hàm. Nhờ đó, `isRefundEligible` là hàm thuần đối với các đối số: cùng `ticket` và `nowEpochMs` thì kết quả giống nhau. Việc lựa chọn hàm có tên không tự tạo tính thuần; **cách lấy dữ liệu và hành vi bên trong** mới quyết định điều đó.

## 6. Callback có tên khi dùng nhiều lần hoặc cần giải thích riêng

Có thể truyền thẳng một hàm có tên khi chữ ký phù hợp:

```ts
type Product = Readonly<{
  sku: string;
  available: boolean;
  priceVnd: number;
}>;

const isAvailable = (product: Product): boolean => product.available;
const getPriceVnd = (product: Product): number => product.priceVnd;

const activePricesVnd = products
  .filter(isAvailable)
  .map(getPriceVnd);
```

Đoạn này giả định danh sách `products` đã được cung cấp. Ý nghĩa của chuỗi thao tác rất dễ đọc: lọc mặt hàng có sẵn, rồi lấy giá.

Khi hàm nhận thêm đối số tùy biến, cần thận trọng trước khi truyền trực tiếp vào API như `map` hoặc `filter`. Các hàm mảng trong JavaScript truyền nhiều đối số cho callback: `(value, index, array)`. Nếu hàm nhận đối số thứ hai với **ý nghĩa khác** (ví dụ là thuế suất), truyền trực tiếp có thể gây lỗi ngầm.

Ví dụ nên tránh:

```ts
const multiply = (value: number, factor: number): number =>
  value * factor;

// Sai ý nghĩa: factor nhận chỉ số index 0, 1, 2...
const wrong = [10, 20, 30].map(multiply);
// [0, 20, 60]
```

Cách an toàn hơn là **cố định tham số có ý nghĩa nghiệp vụ** bằng arrow function:

```ts
const factor = 2;

const correct = [10, 20, 30].map(
  (value) => multiply(value, factor),
);
// [20, 40, 60]
```

Trong trường hợp này, callback ẩn danh giúp làm rõ cách nối hai hợp đồng khác nhau. Việc viết thêm callback chỉ một dòng là có ích vì nó ngăn sự nhầm lẫn giữa `index` và `factor`.

## 7. Những khác biệt ngữ nghĩa không nên bỏ qua

### 7.1. `this` của arrow function là lexical

Arrow function **không có `this` riêng**; nó giữ `this` từ phạm vi bao ngoài lúc được tạo. Hàm thường nhận `this` dựa trên cách gọi (trừ khi đã được `bind` hoặc dùng một cơ chế cụ thể khác).

Một trường hợp arrow giúp thể hiện ý định là trả callback từ method của lớp:

```ts
class PriceFormatter {
  constructor(private readonly currency: string) {}

  makeFormatter(): (value: number) => string {
    return (value) => this.currency + ": " + value.toString();
  }
}

const format = new PriceFormatter("VND").makeFormatter();
console.log(format(25000)); // "VND: 25000"
```

Arrow giữ `this` của lời gọi `makeFormatter`, nên sau khi trả về vẫn truy cập đúng `currency`. Nếu dùng `function (value) { return this.currency ... }` mà không bind, `this` có thể không còn là đối tượng `PriceFormatter` khi callback được gọi; TypeScript với cấu hình nghiêm ngặt còn có thể báo lỗi về `this`.

**Không nên** thay toàn bộ method của đối tượng bằng arrow một cách máy móc. Hàm method thông thường vẫn phù hợp khi muốn `this` thể hiện đối tượng tại thời điểm gọi; arrow field có những đánh đổi riêng về cách tạo hàm và hành vi kế thừa.

### 7.2. `arguments` và khả năng làm constructor

Hàm thường có thể truy cập đối tượng `arguments` của lời gọi nó; arrow function không có `arguments` riêng. Với TypeScript, nên ưu tiên tham số tường minh hoặc rest parameter:

```ts
const sum = (...values: number[]): number =>
  values.reduce((total, value) => total + value, 0);

console.log(sum(1, 2, 3)); // 6
```

Arrow function cũng **không thể được gọi bằng `new`** và không có `prototype` dùng cho vai trò constructor như hàm thông thường. Nếu cần tạo đối tượng bằng lớp hoặc constructor, hãy dùng cấu trúc phù hợp thay vì đổi cú pháp tùy tiện.

### 7.3. Arrow function trả object literal

Với dạng biểu thức, muốn trả về object literal trực tiếp, cần đặt nó trong ngoặc:

```ts
const toLabel = (id: string) => ({ id, selected: false });

console.log(toLabel("A"));
// { id: "A", selected: false }
```

Nếu viết `(id) => { id, selected: false }`, dấu ngoặc nhọn được hiểu là **thân khối lệnh**, không phải object literal được trả về. Đây là chi tiết cú pháp nhỏ nhưng dễ tạo lỗi khi biến đổi dữ liệu bằng `map`.

### 7.4. Tên nội bộ và đệ quy

Biểu thức hàm có tên hữu ích khi hàm cần **tự gọi** mà không phụ thuộc tên biến bên ngoài:

```ts
type TreeNode = Readonly<{
  value: string;
  children: readonly TreeNode[];
}>;

const countNodes = function countNodeRecursively(
  node: TreeNode,
): number {
  return 1 + node.children.reduce(
    (count, child) => count + countNodeRecursively(child),
    0,
  );
};

const tree: TreeNode = {
  value: "root",
  children: [
    { value: "left", children: [] },
    { value: "right", children: [] },
  ],
};

console.log(countNodes(tree)); // 3
```

Tên `countNodeRecursively` chỉ có ý nghĩa bên trong thân hàm, còn `countNodes` là cách bên ngoài gọi. Khả năng tự tham chiếu này giúp minh họa cú pháp; nó không có nghĩa mọi hàm đệ quy đều phải dùng named function expression. Một khai báo hàm có tên như `function countNodes(...)` cũng là lựa chọn rất dễ đọc.

Với cây có độ sâu lớn, đệ quy trực tiếp có thể gặp giới hạn call stack; cách xử lý bằng vòng lặp với stack tường minh hoặc chiến lược khác có thể phù hợp hơn. Việc đặt tên không thay đổi giới hạn thực thi đó.

## 8. Tên hàm và khả năng gỡ lỗi

Một lý do thường được nêu để tránh hàm ẩn danh là “không thấy tên trong stack trace”. Nhận định ấy **không hoàn toàn đúng** với JavaScript hiện đại. Runtime thường có cơ chế suy ra tên từ biến hoặc thuộc tính, chẳng hạn:

```ts
const normalizeEmail = (email: string): string =>
  email.trim().toLowerCase();

console.log(normalizeEmail.name); // thường là "normalizeEmail"
```

Tuy nhiên, tên hiển thị trong stack trace còn phụ thuộc runtime, trình biên dịch, minifier, source map và cách hàm được tạo. **Không nên dựa vào `Function.name` như hợp đồng nghiệp vụ ổn định** sau khi build.

Đặt tên vẫn quan trọng theo hai cách:

1. **Khả năng đọc mã:** người xem `filter(isRefundEligible)` có thể biết ý định mà chưa mở phần cài đặt.
2. **Khả năng định vị:** một hàm có tên miền nghiệp vụ cụ thể thường dễ tìm bằng công cụ tìm kiếm, dễ đặt breakpoint và dễ thảo luận trong code review.

Với callback chỉ làm `x => x + 1`, tên riêng hiếm khi tăng khả năng gỡ lỗi tương xứng với độ phân mảnh tạo ra. Nhưng với một quy tắc nghiệp vụ gồm nhiều điều kiện, tên có thể giúp giảm đáng kể thời gian tìm hiểu hành vi.

## 9. Tên rõ ràng hỗ trợ hợp thành hàm

Một chuỗi biến đổi dữ liệu có thể đi từ biểu thức ẩn danh sang các hàm có tên khi ý nghĩa phức tạp tăng dần. Xét danh sách thanh toán:

```ts
type Payment = Readonly<{
  id: string;
  status: "paid" | "pending" | "failed";
  amountVnd: number;
  refundedVnd: number;
}>;

const payments: readonly Payment[] = [
  { id: "P1", status: "paid", amountVnd: 100_000, refundedVnd: 20_000 },
  { id: "P2", status: "pending", amountVnd: 50_000, refundedVnd: 0 },
  { id: "P3", status: "paid", amountVnd: 80_000, refundedVnd: 0 },
];

const isSettled = (payment: Payment): boolean =>
  payment.status === "paid";

const netPaidAmountVnd = (payment: Payment): number =>
  payment.amountVnd - payment.refundedVnd;

const totalNetPaidVnd = payments
  .filter(isSettled)
  .map(netPaidAmountVnd)
  .reduce((total, amount) => total + amount, 0);

console.log(totalNetPaidVnd); // 160000
```

Ta chọn:

- `isSettled` có tên riêng vì nó xác định **những giao dịch nào được tính**; tên phản ánh quyết định thuộc lĩnh vực.
- `netPaidAmountVnd` có tên riêng vì nó xác định **số tiền ròng**; nếu chính sách hoàn tiền đổi, nơi xem xét đã rõ.
- Callback `(total, amount) => total + amount` được để ẩn danh vì chỉ là phép cộng hiển nhiên, không có chính sách độc lập.

Ví dụ giả định `refundedVnd` hợp lệ và không vượt `amountVnd`. Trong hệ thống thực, bất biến này phải được bảo vệ ở ranh giới tạo hoặc kiểm tra `Payment`. Nếu trạng thái “paid” có thể gồm giao dịch đang bị tranh chấp, định nghĩa `isSettled` cần phản ánh chính sách chính xác.

**Đánh đổi:** nếu toàn bộ pipeline chỉ được dùng một lần và các tên tạo thêm quá nhiều bước điều hướng, có thể giữ vài biểu thức inline. Nếu các quy tắc được dùng ở nhiều nơi, việc đặt tên giúp tránh sao chép logic hoặc những biến thể âm thầm khác nhau.

## 10. Closure: hàm ẩn danh vẫn có thể chứa trạng thái ẩn

Một hàm ẩn danh có thể **đóng trên** biến của phạm vi bao ngoài. Đó là cơ chế closure, rất hữu ích cho việc tạo hàm có tham số đã được cố định:

```ts
const minimumAmountVnd = 200_000;

const hasMinimumAmount = (
  amountVnd: number,
): boolean => amountVnd >= minimumAmountVnd;

console.log(hasMinimumAmount(250_000)); // true
```

Nếu `minimumAmountVnd` là `const` chứa số bất biến và không có tác dụng phụ khác, hàm này có thể được suy luận như phép so sánh dựa trên cấu hình đã chốt. Nhưng nếu closure bắt biến **có thể thay đổi**, hành vi có thể thay đổi theo thời gian dù đối số giống nhau:

```ts
let thresholdVnd = 200_000;

const isAboveThreshold = (amountVnd: number): boolean =>
  amountVnd >= thresholdVnd;

console.log(isAboveThreshold(250_000)); // true
thresholdVnd = 300_000;
console.log(isAboveThreshold(250_000)); // false
```

Tên hàm không thể bảo đảm tính thuần ở đây. Chọn cách thiết kế rõ ràng hơn bằng **tham số tường minh**:

```ts
const meetsThreshold = (
  amountVnd: number,
  thresholdVnd: number,
): boolean => amountVnd >= thresholdVnd;

console.log(meetsThreshold(250_000, 200_000)); // true
console.log(meetsThreshold(250_000, 300_000)); // false
```

Và nếu cùng một ngưỡng được dùng ở nhiều phép gọi, có thể tạo hàm bậc cao:

```ts
const makeMinimumAmountPredicate = (
  thresholdVnd: number,
): ((amountVnd: number) => boolean) =>
  (amountVnd) => meetsThreshold(amountVnd, thresholdVnd);

const qualifiesForPromotion = makeMinimumAmountPredicate(200_000);

console.log(qualifiesForPromotion(250_000)); // true
```

Đây là cách kết hợp **hàm có tên làm ranh giới chính sách** với **arrow function ẩn danh làm chi tiết thực hiện**. Không nhất thiết mọi hàm con đều cần tên riêng.

## 11. Quy tắc chọn nhanh theo khả năng đọc

| Tình huống | Lựa chọn thường hợp lý | Lý do |
| --- | --- | --- |
| Biến đổi một dòng, ý nghĩa rõ tại chỗ | Arrow function inline | Ít điều hướng, thấy phép biến đổi ngay |
| Điều kiện thể hiện một quy tắc nghiệp vụ | Hàm có tên rõ nghĩa | Có thể tìm, giải thích, dùng lại và kiểm thử riêng |
| Hàm được export như giao diện module | Khai báo hàm hoặc biến `const` có tên tường minh | Hợp đồng và tên ổn định với nơi gọi |
| Cần đệ quy hoặc tự tham chiếu | Khai báo có tên hoặc named function expression | Định danh tự gọi rõ ràng |
| Callback cần giữ `this` của phạm vi bao ngoài | Arrow function | Ngữ nghĩa `this` lexical phù hợp |
| Cần method dùng `this` theo cách gọi | Method hoặc hàm thường phù hợp | Không vô tình khóa `this` của phạm vi ngoài |
| Nhiều callback có cùng một chính sách | Trích hàm có tên | Giảm nguy cơ sửa một chỗ, quên chỗ khác |
| Hàm chỉ chuyển tiếp một phép toán hiển nhiên | Giữ inline nếu rõ | Tránh thêm tầng trừu tượng không có ý nghĩa |

Đây là những **điểm xuất phát để cân nhắc**, không phải bộ luật tuyệt đối. Cấu trúc module, phong cách nhất quán của nhóm, quy tắc lint và đặc điểm ngôn ngữ cũng có ảnh hưởng. Mục tiêu là để người đọc không phải lần theo quá nhiều tên vô nghĩa, cũng không phải giải mã những callback dài chứa các quyết định quan trọng.

### Một phép thử nhỏ khi code review

Đọc dòng gọi hàm và tự hỏi:

- **Đọc riêng dòng này, tôi có biết đang biến đổi hay kiểm tra điều gì?**
- **Nếu quy tắc thay đổi, có một nơi rõ ràng để sửa không?**
- **Tên hàm có thêm ý nghĩa so với biểu thức được bọc bên trong không?**
- **Hàm có cần dữ liệu bên ngoài hoặc gây tác dụng phụ mà tên gọi chưa thể hiện không?**
- **Dùng callback trực tiếp có làm sai ý nghĩa tham số `index`/`array` hoặc `this` không?**

Nếu một callback dài đến mức người đọc phải dừng lại để hiểu nhiều nhánh điều kiện, đó là dấu hiệu nên cân nhắc hàm có tên. Nhưng không cần đặt tên chỉ vì công cụ báo “quá ba dòng” mà không xét đến trách nhiệm của mã.

## 12. Những hiểu lầm thường gặp

**“Hàm ẩn danh luôn khó đọc.”** Sai: một callback `(x) => x * 2` thường rõ hơn việc tạo hàm riêng `double` chỉ dùng một lần. Khả năng đọc phụ thuộc ngữ cảnh.

**“Hàm có tên luôn thuần.”** Sai: `function save() { ... }` vẫn có thể ghi cơ sở dữ liệu hoặc sửa biến toàn cục. Tính thuần là thuộc tính của **hành vi**, không phải cú pháp hoặc tên.

**“Dùng arrow function ở mọi nơi cho nhất quán.”** Không hẳn: arrow không có `this` riêng, không làm constructor bằng `new`, và có ngữ nghĩa khác hàm thường. Phải chọn theo yêu cầu thực thi.

**“Đặt tên càng nhiều càng tốt.”** Quá nhiều tên cho các thao tác không có khái niệm riêng làm mã bị phân mảnh. Tên cần trả lời được “vì sao hàm này tồn tại?”.

**“Named function expression làm tên nội bộ xuất hiện ở mọi phạm vi.”** Không: tên nội bộ như `inner` có phạm vi gắn với thân hàm; không thể tự động gọi `inner()` ở ngoài.

**“Arrow function không có tên trong stack trace.”** Không phải lúc nào cũng vậy: nhiều runtime suy ra tên từ biến hoặc thuộc tính. Tuy nhiên tên hiển thị có thể thay đổi sau đóng gói và rút gọn mã.

**“`map` chỉ truyền một đối số cho callback.”** Sai: `map` truyền thêm chỉ số và mảng; `filter` cũng vậy. Truyền trực tiếp một hàm có tham số thứ hai mang ý nghĩa khác có thể gây bug khó phát hiện.

**“Đổi một biểu thức hàm sang khai báo hàm luôn giữ nguyên hành vi.”** Không phải trong mọi ngữ cảnh: thứ tự khởi tạo, phạm vi, `this` và quy tắc module có thể ảnh hưởng. Cần hiểu mục đích trước khi refactor.

## 13. Bài tập vận dụng

**Bài 1 — Tìm tên nghiệp vụ.** Cho đoạn mã lọc đơn hàng:

```ts
const eligible = orders.filter(
  (order) =>
    order.status === "paid" &&
    !order.cancelled &&
    order.totalVnd >= 300_000,
);
```

Hãy chọn tên thể hiện chính sách, ví dụ `qualifiesForLoyaltyPoints`, và viết lại callback gọi hàm có tên. Giải thích vì sao việc dùng tên mới giúp người đọc hiểu mục đích tốt hơn. Giả định `orders` và các trường dữ liệu đã được kiểm tra hợp lệ.

**Bài 2 — Không trích hàm vô ích.** Với `[1, 2, 3].map((n) => n + 1)`, hãy giải thích khi nào nên giữ inline và khi nào hàm `increment` có thể có ý nghĩa thật, chẳng hạn được dùng trong một phép hợp thành nhiều bước hoặc mang hợp đồng rõ ràng.

**Bài 3 — Phát hiện lỗi callback.** Chạy về mặt lý luận:

```ts
const multiplyBy = (value: number, factor: number): number =>
  value * factor;

const unexpected = [2, 4, 6].map(multiplyBy);
const intended = [2, 4, 6].map((value) => multiplyBy(value, 3));
```

Dự đoán hai mảng. **Đáp án:** `unexpected` là `[0, 4, 12]` do `factor` nhận `index` `0, 1, 2`; `intended` là `[6, 12, 18]`. Tại đây arrow callback giúp cố định tham số theo ý muốn.

**Bài 4 — Tính thuần và closure.** Viết hai phiên bản kiểm tra một mức chiết khấu: một phiên bản đọc biến `let` bên ngoài, một phiên bản nhận ngưỡng như đối số. Phân tích khả năng kiểm thử và lý do kết quả có thể thay đổi dù đầu vào chính giống nhau.

**Bài 5 — Phân biệt tên và phạm vi.** Tạo một named function expression dùng đệ quy để tính tổng từ `1` đến `n` với `n` là số nguyên không âm. Gọi qua biến bên ngoài, sau đó giải thích vì sao tên đặt sau từ khóa `function` chỉ dùng được trong thân hàm. Cân nhắc giới hạn call stack khi `n` quá lớn.

**Câu hỏi tự kiểm tra:** Một callback hai dòng tính điều kiện phức tạp theo chính sách hoàn tiền, còn một callback bốn dòng chỉ chuẩn hóa chuỗi theo các thao tác rõ ràng. Có phải callback bốn dòng chắc chắn cần trích hàm trước? **Không.** Callback thể hiện **chính sách hoàn tiền** có khả năng đáng đặt tên hơn, vì tên giúp bộc lộ và bảo vệ khái niệm nghiệp vụ. Số dòng chỉ là tín hiệu phụ.

Trong thiết kế hàm, lựa chọn giữa **ẩn danh và có tên** tốt nhất xuất phát từ ý nghĩa mà người đọc cần nắm. Dùng biểu thức ngắn tại chỗ khi thao tác hiển nhiên; đặt tên khi hàm thể hiện một quy tắc, bất biến, hợp đồng hoặc ý định cần được nhận diện. Hiểu thêm khác biệt về hoisting, `this`, phạm vi tên và closure sẽ giúp những lựa chọn đó vừa dễ đọc vừa giữ đúng hành vi của chương trình.
