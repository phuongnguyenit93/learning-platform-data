# Phân biệt map với vòng lặp gây tác dụng phụ

Trong JavaScript/TypeScript, hai đoạn mã sau đều có thể tạo ra danh sách giá đã giảm 10%:

```ts
const prices = [100, 200, 300];

const discounted = prices.map((price) => price * 0.9);
// [90, 180, 270]
```

```ts
const prices = [100, 200, 300];
const discounted: number[] = [];

for (const price of prices) {
  discounted.push(price * 0.9);
}
// [90, 180, 270]
```

Kết quả bằng nhau, nhưng cách diễn đạt khác nhau. `map` nhấn mạnh phép **ánh xạ từ mỗi giá trị đầu vào sang một giá trị đầu ra**, còn vòng lặp thể hiện từng bước thực thi, bao gồm cập nhật bộ chứa `discounted`. Điều này **không** có nghĩa mọi vòng lặp đều gây tác dụng phụ nguy hiểm, hoặc cứ dùng `map` là đã viết hàm thuần khiết.

Trong tư duy lập trình hàm (*functional programming*), câu hỏi quan trọng hơn cú pháp là: **hàm biến đổi có phụ thuộc trạng thái ẩn không, có thay đổi dữ liệu được chia sẻ không và có tạo hiệu ứng quan sát được ra ngoài không?** Ở chương **Functor**, chúng ta sẽ xem `map` vừa là một công cụ xử lý mảng, vừa là một trường hợp cụ thể của phép ánh xạ hàm lên giá trị nằm trong một *ngữ cảnh*. Từ đó có thể nhận biết khi nào dùng `map`, khi nào cần vòng lặp hoặc `forEach` để điều phối tác dụng phụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa **ánh xạ dữ liệu** và **thực thi một vòng lặp có tác dụng phụ**.
2. Nhận ra `Array.prototype.map` **trả về mảng mới** nhưng vẫn có thể chạy callback không thuần khiết hoặc trả về phần tử dùng chung tham chiếu với đầu vào.
3. Giải thích mối liên hệ giữa `map` và **Functor**, bao gồm luật đồng nhất và luật hợp thành.
4. Chuyển đoạn code trộn tính toán và I/O thành **lõi biến đổi thuần khiết** và **lớp điều phối tác dụng phụ**.
5. Lựa chọn đúng giữa `map`, `filter`, `reduce`, `forEach`, `for...of` và `Promise.all` theo ý định và yêu cầu thực thi.
6. Đánh giá ưu, nhược điểm của bất biến dữ liệu, cấp phát mảng mới, mutation cục bộ, xử lý bất đồng bộ và những tình huống dữ liệu lớn.

## 1. `map` diễn đạt một phép biến đổi

Về mặt ý tưởng, phép ánh xạ `map` nhận một cấu trúc `F<A>` và một hàm `f: A → B`, sau đó tạo cấu trúc `F<B>` bằng cách áp dụng `f` lên những giá trị nằm bên trong:

\[
\operatorname{map}: (A\to B)\to F(A)\to F(B).
\]

Đối với mảng, `F<A>` là `Array<A>`. Một phần tử đầu vào kiểu `A` được biến thành phần tử đầu ra kiểu `B`, mảng đầu ra duy trì trình tự các vị trí tương ứng. Ví dụ:

```ts
type Product = Readonly<{
  sku: string;
  priceCents: number;
}>;

type Label = Readonly<{
  code: string;
  displayPrice: string;
}>;

const products: readonly Product[] = [
  { sku: 'BOOK-1', priceCents: 1250 },
  { sku: 'TOOL-2', priceCents: 2000 },
];

const toLabel = (product: Product): Label => ({
  code: product.sku,
  displayPrice: String(product.priceCents) + ' cents',
});

const labels = products.map(toLabel);
// [
//   { code: 'BOOK-1', displayPrice: '1250 cents' },
//   { code: 'TOOL-2', displayPrice: '2000 cents' }
// ]
```

Hàm `toLabel` chỉ đọc đối số và tạo một đối tượng mới. Với cùng đầu vào, nó trả về cùng nội dung; không ghi log, không sửa sản phẩm gốc, không truy cập cơ sở dữ liệu. Đây là ví dụ của **pure function** và cách dùng `map` dễ suy luận.

Một số đặc điểm quan trọng của `Array.prototype.map`:

- `map` gọi callback trên các phần tử **hiện có** của mảng và tạo **một mảng kết quả mới**.
- Callback được gọi theo dạng `(value, index, array)`; nếu chỉ cần giá trị, nên đặt tên và dùng một tham số.
- Đối với mảng thưa (*sparse array*), các vị trí trống không có phần tử sẽ **không được gọi callback** và vẫn là vị trí trống trong kết quả; không nên nhầm điều này với “mọi vị trí đều có giá trị `undefined`”.
- `map` là **eager** trên mảng JavaScript: gọi `map` là thực hiện phép duyệt ngay. Nó không trì hoãn tính toán chỉ vì callback là lambda.

Trong thực hành xử lý dữ liệu thông thường, ta thường dùng **mảng đặc** (*dense array*) để tránh những bất ngờ do vị trí trống.

## 2. Vòng lặp có thể tạo kết quả tương đương, nhưng không tự phân loại là “xấu”

Ta có thể viết một phép biến đổi bằng vòng lặp:

```ts
function toSquares(values: readonly number[]): number[] {
  const result: number[] = [];

  for (const value of values) {
    result.push(value * value);
  }

  return result;
}

toSquares([2, 3, 4]); // [4, 9, 16]
```

Trong ví dụ này, `push` thay đổi **mảng cục bộ mới tạo**. Khi hàm chạy, các bên ngoài chưa có tham chiếu đến mảng `result`, và đầu vào `values` không bị sửa. Vì thế, hàm có thể có **hành vi thuần khiết quan sát được từ bên ngoài**, dù dùng mutation cục bộ để xây dựng kết quả. Cần phân biệt:

| Cách làm | Điều gì bị thay đổi? | Có thể quan sát tác dụng phụ từ ngoài? |
| --- | --- | --- |
| `values.map((x) => x * x)` | Tạo mảng kết quả mới, không sửa `values` | Không, nếu callback thuần khiết |
| Vòng `for...of` với `result.push(...)` | Mảng `result` được tạo cục bộ | Thông thường không, nếu tham chiếu không bị lộ trong quá trình tính |
| `values.forEach((x) => console.log(x))` | Ghi ra thiết bị log | Có |
| `values.map((x) => { shared.push(x); return x; })` | Mảng `shared` dùng chung | Có |
| `values.map((x) => { x.score++; return x; })` | Đối tượng phần tử đầu vào | Có nếu đối tượng được chia sẻ |

**Tính thuần khiết** quan tâm đến **phụ thuộc và hiệu ứng quan sát được** của một phép tính, chứ không kiểm tra xem mã nguồn có chứa vòng lặp, `let` hay `push` hay không. Một thuật toán tối ưu có thể sử dụng mutation ở phạm vi riêng được kiểm soát mà vẫn cung cấp API xác định, không làm đổi đầu vào.

Ở chiều ngược lại, một callback viết bằng lambda và truyền cho `map` có thể có tác dụng phụ. Cú pháp `map` không tự bảo vệ khỏi điều đó.

## 3. Dùng `map` chỉ để gây tác dụng phụ là sai ý định của API

Xét đoạn mã:

```ts
const users = ['An', 'Bình', 'Chi'];

const ignored = users.map((user) => {
  console.log('Xin chào ' + user);
});

// ignored có kiểu void[] và giá trị [undefined, undefined, undefined].
```

Callback không trả về một kết quả biến đổi có ích. Tuy nhiên `map` vẫn cấp phát mảng đầu ra. Giá trị trả về bị bỏ qua và mục đích thực sự chỉ là **ghi log**. Cách diễn đạt rõ ràng hơn:

```ts
users.forEach((user) => {
  console.log('Xin chào ' + user);
});
```

Hoặc:

```ts
for (const user of users) {
  console.log('Xin chào ' + user);
}
```

Trong trường hợp này, `forEach` và `for...of` nói rõ chương trình **thực hiện hành động trên từng phần tử**. `forEach` trả về `undefined`, không tạo mảng kết quả tương ứng. Vòng `for...of` cho phép dùng `break`, `continue` và `await` ở ngữ cảnh thích hợp.

Tác dụng phụ không nhất thiết là lỗi. Ghi log, lưu dữ liệu, gọi API, điều khiển giao diện và cập nhật thiết bị đều là hoạt động cần thiết của phần mềm. Điểm đáng chú ý là **không nên giấu những hoạt động ấy trong một phép biến đổi mà người đọc mong chờ có thể suy luận như dữ liệu đầu vào → dữ liệu đầu ra**.

Đối với tác dụng phụ có thứ tự hoặc có thể thất bại, một vòng lặp rõ ràng thường giúp đặt việc xử lý lỗi, dừng sớm và retry đúng vị trí.

## 4. Dùng `map` không bảo đảm callback thuần khiết

### 4.1. Ghi ra trạng thái bên ngoài

```ts
const auditTrail: string[] = [];
const numbers = [2, 3, 4];

const doubled = numbers.map((number) => {
  auditTrail.push('Processed ' + number);
  return number * 2;
});

// doubled   = [4, 6, 8]
// auditTrail = ['Processed 2', 'Processed 3', 'Processed 4']
```

Mảng `doubled` nhìn có vẻ đúng, nhưng callback còn sửa `auditTrail`. Nếu chỉ kiểm tra kết quả của `map`, ta sẽ bỏ sót hiệu ứng này. Cùng lời gọi có thể để lại trạng thái khác nhau nếu `auditTrail` đã có dữ liệu hoặc bị mã khác sử dụng.

Một phiên bản thuần khiết giữ dữ liệu kiểm toán trong **giá trị trả về**:

```ts
type Processed = Readonly<{
  value: number;
  auditMessage: string;
}>;

const processed: Processed[] = numbers.map((number) => ({
  value: number * 2,
  auditMessage: 'Processed ' + number,
}));

const doubled = processed.map((entry) => entry.value);
const messages = processed.map((entry) => entry.auditMessage);
```

Khi chỉ tạo thông điệp dưới dạng **dữ liệu**, chương trình chưa ghi log. Nếu cần ghi log thật, lớp bên ngoài có thể nhận `messages` rồi phát chúng theo chính sách được chọn.

### 4.2. Đọc biến thay đổi trong closure

```ts
let multiplier = 2;

const scale = (numbers: readonly number[]): number[] =>
  numbers.map((number) => number * multiplier);

scale([3]); // [6]
multiplier = 5;
scale([3]); // [15], đối số vẫn là [3]
```

`map` không ghi ra bên ngoài ở đây, nhưng `scale` **phụ thuộc trạng thái ẩn có thể thay đổi**, khiến cùng đầu vào công khai có thể cho kết quả khác. Hãy đưa yếu tố đó thành đối số tường minh:

```ts
const scale = (
  numbers: readonly number[],
  multiplier: number,
): number[] => numbers.map((number) => number * multiplier);

scale([3], 2); // [6]
scale([3], 5); // [15]
```

Việc có **closure** hoặc **biến tự do** tự thân không làm hàm mất tính thuần khiết; vấn đề là biến ấy có thể thay đổi, trỏ đến dữ liệu mutable hoặc tạo nguồn phụ thuộc phi xác định hay không.

### 4.3. Sửa chính phần tử đầu vào

```ts
type Item = { sku: string; quantity: number };

const items: Item[] = [
  { sku: 'A', quantity: 1 },
  { sku: 'B', quantity: 2 },
];

const updated = items.map((item) => {
  item.quantity += 1;
  return item;
});

console.log(items[0].quantity); // 2: đầu vào đã bị sửa
console.log(updated[0] === items[0]); // true
```

`map` đã tạo **mảng vỏ mới**, nhưng **các đối tượng phần tử vẫn là những đối tượng cũ**. Đó là một bẫy phổ biến khi nhầm việc tạo mảng mới với bất biến dữ liệu sâu.

Phiên bản không sửa đầu vào:

```ts
type Item = Readonly<{ sku: string; quantity: number }>;

const incrementQuantity = (items: readonly Item[]): Item[] =>
  items.map((item) => ({
    ...item,
    quantity: item.quantity + 1,
  }));
```

Lưu ý: `{ ...item }` chỉ sao chép **một mức**. Nếu `item` chứa đối tượng con, các thuộc tính lồng sâu chưa được thay thế vẫn có thể chia sẻ tham chiếu. `Readonly<T>` của TypeScript là ràng buộc ở thời điểm kiểm tra kiểu, không tự đóng băng đối tượng lúc chạy.

## 5. Functor: vì sao `map` có những luật đáng quan tâm?

Trong lập trình hàm, **Functor** là một cách mô tả cấu trúc có thể ánh xạ hàm lên các giá trị mà cấu trúc đó mang theo. Với các kiểu dữ liệu được mô hình hóa theo tham số kiểu `F<A>`, ta thường viết:

\[
\mathrm{map}_{F} : (A \to B) \to F(A) \to F(B).
\]

Điều quan trọng hơn việc đặt tên phương thức là **hai luật Functor**. Các luật này mô tả vì sao những phép biến đổi bằng `map` có thể được tổ chức lại một cách có căn cứ.

### 5.1. Luật đồng nhất (identity)

Ánh xạ hàm đồng nhất không làm thay đổi giá trị theo ý nghĩa của cấu trúc:

\[
\mathrm{map}(\mathrm{id}, fa) = fa,
\qquad \mathrm{id}(x)=x.
\]

Với mảng:

```ts
const values = [1, 2, 3];
const mapped = values.map((x) => x);

// Hai mảng cùng nội dung [1, 2, 3].
console.log(mapped);             // [1, 2, 3]
console.log(mapped === values);  // false: map tạo mảng vỏ mới
```

Luật nói về **sự tương đương giá trị được định nghĩa cho cấu trúc**, không có nghĩa `map` phải trả về đúng **cùng tham chiếu object**. Với mảng, thường so sánh các phần tử và hình dạng mảng; với một kiểu dữ liệu khác, cần xác định quan hệ bằng nhau tương ứng.

### 5.2. Luật hợp thành (composition)

Ánh xạ `f` rồi ánh xạ `g` tương đương với ánh xạ một lần bằng hàm `g ∘ f`:

\[
\mathrm{map}(g,\mathrm{map}(f,fa))
= \mathrm{map}(g\circ f,fa).
\]

Trong JavaScript, thứ tự có thể viết:

```ts
const xs = [1, 2, 3];
const f = (x: number): number => x + 1;
const g = (x: number): string => String(x * 2);

const separate = xs.map(f).map(g);
const combined = xs.map((x) => g(f(x)));

// Cả hai: ['4', '6', '8']
```

Nếu `f` và `g` thuần khiết, luật cho phép ta suy luận về kết quả của cả hai dạng. Dạng `combined` có thể tránh mảng trung gian; dạng `separate` có thể dễ đọc hơn khi mỗi bước có tên rõ ràng. Đây là một đánh đổi thiết kế, không có quy tắc bắt buộc phải gộp mọi phép `map`.

**Không nên áp dụng phép đổi chỗ tùy tiện khi callback có tác dụng phụ.** Thứ tự sự kiện có thể thay đổi:

```ts
const xs = [1, 2];
const events: string[] = [];

const f = (x: number): number => {
  events.push('f' + x);
  return x + 1;
};

const g = (x: number): number => {
  events.push('g' + x);
  return x * 2;
};

xs.map(f).map(g);
console.log(events); // ['f1', 'f2', 'g2', 'g3']

events.length = 0;
xs.map((x) => g(f(x)));
console.log(events); // ['f1', 'g2', 'f2', 'g3']
```

Cả hai vẫn tạo mảng giá trị `[4, 6]`, nhưng lịch sử ghi nhận khác nhau. Khi xét toàn bộ hành vi chương trình, hai cách viết **không tương đương về tác dụng phụ**. Luật Functor là công cụ suy luận hữu ích khi phép ánh xạ tuân theo ngữ nghĩa và các giả định cần thiết, đặc biệt là tính thuần khiết.

## 6. `map` là ý tưởng tổng quát, không chỉ là `Array.map`

Ở đây, chữ **Functor** không đồng nghĩa với đối tượng `Map<K, V>` trong JavaScript. `Map<K, V>` là một cấu trúc lưu cặp khóa–giá trị; Functor là một **khái niệm ánh xạ** có luật.

Một ví dụ dễ hiểu hơn mảng là kiểu `Option<T>` biểu diễn một giá trị **có thể có hoặc không**:

```ts
type Option<T> =
  | Readonly<{ tag: 'some'; value: T }>
  | Readonly<{ tag: 'none' }>;

function mapOption<A, B>(
  option: Option<A>,
  transform: (value: A) => B,
): Option<B> {
  if (option.tag === 'none') {
    return { tag: 'none' };
  }

  return {
    tag: 'some',
    value: transform(option.value),
  };
}

const age: Option<number> = { tag: 'some', value: 20 };
const unknownAge: Option<number> = { tag: 'none' };

mapOption(age, (value) => value + 1);
// { tag: 'some', value: 21 }

mapOption(unknownAge, (value) => value + 1);
// { tag: 'none' }
```

`mapOption` giữ ngữ cảnh **có/không có giá trị**. Khi là `some`, hàm biến đổi chạy một lần; khi là `none`, nó không chạy. Nếu phép biến đổi thuần khiết, cấu trúc này có thể tuân theo hai luật Functor.

Ta có thể thấy cùng ý tưởng trên hai cấu trúc:

| Đặc điểm | `Array.map` | `mapOption` |
| --- | --- | --- |
| Ngữ cảnh mang giá trị | Danh sách các phần tử | Có hoặc không có một phần tử |
| Hàm chuyển `A → B` | Áp dụng vào các phần tử có mặt | Chỉ áp dụng khi `some` |
| Kết quả | `Array<B>` | `Option<B>` |
| Trường hợp không có giá trị | Mảng rỗng vẫn rỗng | `none` vẫn là `none` |
| Duy trì quy luật | Với ánh xạ thuần khiết và ngữ nghĩa tương đương phù hợp | Với ánh xạ thuần khiết và ngữ nghĩa tương đương phù hợp |

Functor liên quan chặt chẽ đến **hàm bậc cao** và **hợp thành hàm**. Khái niệm **Monad** thường xuất hiện khi cần **nối các phép tính vốn trả về một ngữ cảnh**, ví dụ `A → Option<B>`. Phép `map` chỉ yêu cầu `A → B`; nếu callback tự trả về `Option<B>`, `mapOption` sẽ tạo kiểu `Option<Option<B>>`. Việc loại bỏ một lớp ngữ cảnh lồng nhau thuộc chủ đề khác, thường diễn đạt bằng `flatMap`/`chain`.

## 7. Ví dụ thực tế: tạo thông báo và gửi thông báo

Giả sử ứng dụng xử lý các đơn hàng đã được kiểm tra hợp lệ. Hệ thống cần tạo thông báo chứa mã đơn và số tiền, rồi gửi chúng qua một dịch vụ bên ngoài. Đây là tình huống rất dễ trộn **chuyển đổi dữ liệu** và **tác dụng phụ** trong cùng callback `map`.

### 7.1. Phiên bản trộn tính toán và I/O

```ts
type Order = Readonly<{
  id: string;
  customerEmail: string;
  totalCents: number;
}>;

async function sendOrderNotifications(
  orders: readonly Order[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  await Promise.all(
    orders.map(async (order) => {
      const body =
        'Order ' + order.id + ': ' + order.totalCents + ' cents';

      await sendEmail(order.customerEmail, body);
    }),
  );
}
```

Đây là mã **hợp lệ** và `Promise.all` có thể chờ toàn bộ tác vụ được khởi tạo. Tuy nhiên, callback `map` vừa dựng dữ liệu vừa gọi dịch vụ; đọc và kiểm thử phần tạo nội dung vì thế phải xem cả luồng I/O. Ngoài ra, toàn bộ tác vụ được **khởi tạo gần như ngay** trong lượt `map`, có thể gây áp lực lên hệ thống gửi thư nếu danh sách lớn.

### 7.2. Tách phần tạo thông báo thành pure function

```ts
type Notification = Readonly<{
  recipient: string;
  body: string;
}>;

function toNotification(order: Order): Notification {
  return {
    recipient: order.customerEmail,
    body: 'Order ' + order.id + ': ' + order.totalCents + ' cents',
  };
}

function planNotifications(
  orders: readonly Order[],
): Notification[] {
  return orders.map(toNotification);
}

async function deliverSequentially(
  notifications: readonly Notification[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  for (const notification of notifications) {
    await sendEmail(notification.recipient, notification.body);
  }
}

async function processOrders(
  orders: readonly Order[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  const plan = planNotifications(orders);
  await deliverSequentially(plan, sendEmail);
}
```

Kiến trúc này có ranh giới rõ:

```text
Danh sách Order
      |
      v
map(toNotification)
      |
      v
Danh sách Notification          <- dữ liệu, chưa có I/O
      |
      v
deliverSequentially
      |
      v
sendEmail qua dịch vụ ngoài     <- tác dụng phụ, có thể thất bại
```

Lợi ích:

- `toNotification` và `planNotifications` có thể kiểm thử bằng **đầu vào/đầu ra** mà không cần giả lập mạng.
- `deliverSequentially` diễn đạt rõ quyết định **gửi từng thông báo theo thứ tự**; nếu một lần gửi thất bại, hàm dừng ở lỗi đó trừ khi thêm chính sách xử lý.
- Thay đổi quy tắc dựng nội dung thông báo không buộc thay đổi cơ chế gửi.
- Có thể thay cơ chế gửi tuần tự bằng gửi song song có **giới hạn đồng thời**, tùy yêu cầu về tải, thứ tự, retry và idempotency.

Cách tách này thường được gọi là **functional core, imperative shell**: phần lõi biến đổi dữ liệu; phần vỏ thực hiện I/O.

Việc gửi thư có thể bị trùng khi retry. Bài toán đó cần định danh tác vụ, ghi trạng thái hoặc chiến lược idempotency phù hợp; chỉ tách `map` chưa tự giải quyết được các tác dụng phụ đã diễn ra trước khi lỗi.

### 7.3. Gửi song song khi được phép

Nếu các tác vụ gửi độc lập và hạ tầng cho phép đồng thời:

```ts
async function deliverConcurrently(
  notifications: readonly Notification[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  await Promise.all(
    notifications.map((notification) =>
      sendEmail(notification.recipient, notification.body),
    ),
  );
}
```

Ở đây `map` **chủ đích tạo mảng Promise**; kết quả mảng là dữ liệu điều phối có ý nghĩa, và `Promise.all` chờ các Promise ấy. Dù vậy, tác dụng phụ đã được khởi tạo trong callback. Cần hiểu rõ:

- `Promise.all` trả về Promise được fulfilled khi tất cả fulfilled, hoặc rejected khi một đầu việc thất bại; **không tự hủy** những tác vụ còn lại.
- Những tác vụ đã được khởi tạo có thể vẫn tiếp tục chạy sau lần rejected đầu tiên.
- `Promise.all` không cung cấp **giới hạn đồng thời**. Nếu danh sách lớn, cần chia lô hoặc sử dụng cơ chế giới hạn đồng thời phù hợp.
- Nếu nghiệp vụ đòi hỏi **thứ tự gửi**, gửi song song không bảo đảm các tác vụ hoàn tất theo đúng thứ tự đầu vào. Mảng kết quả của `Promise.all`, nếu có, được sắp theo thứ tự đầu vào, nhưng thời điểm hiệu ứng bên ngoài xảy ra có thể khác.

Việc dùng `map` trong trường hợp này không phải “sai”; đây là ví dụ **ánh xạ mỗi yêu cầu thành một Promise** để điều phối I/O một cách tường minh. Điều cần phân biệt là tính thuần khiết của callback và thời điểm tác vụ bắt đầu.

## 8. Những sai lầm phổ biến với `map` và tác dụng phụ bất đồng bộ

### 8.1. `forEach(async ...)` không đợi các Promise

```ts
// DỄ SAI nếu muốn chờ gửi xong:
async function wrong(
  notifications: readonly Notification[],
  sendEmail: (email: string, body: string) => Promise<void>,
): Promise<void> {
  notifications.forEach(async (n) => {
    await sendEmail(n.recipient, n.body);
  });
  // Hàm wrong có thể kết thúc trước các lần gửi.
}
```

`forEach` không dùng giá trị Promise mà callback trả về. Một callback `async` vẫn trả Promise, nhưng vòng `forEach` **không await** nó. Lỗi trong Promise có thể không được truyền tới hàm bao ngoài theo cách người viết mong đợi.

Nếu yêu cầu là xử lý **tuần tự**, dùng:

```ts
for (const notification of notifications) {
  await sendEmail(notification.recipient, notification.body);
}
```

Nếu yêu cầu là xử lý **đồng thời**, tạo mảng Promise và chờ `Promise.all`, đồng thời xem xét tải và lỗi.

### 8.2. `map(async ...)` trả về Promise[], không phải giá trị đã giải quyết

```ts
const delayedSquares = [1, 2, 3].map(async (x) => x * x);
// Kiểu: Promise<number>[]

const squares = await Promise.all(delayedSquares);
// Kiểu: number[]; giá trị: [1, 4, 9]
```

`map` là eager; callback `async` được gọi ngay cho mỗi phần tử mảng. Những Promise nhận được có thể chưa hoàn tất, vì vậy `map` không tự chuyển `Promise<number>[]` thành `number[]`.

### 8.3. Truyền hàm không đúng chữ ký callback

Callback của `Array.map` nhận tối đa ba đối số do mảng truyền: `value`, `index`, `array`. Nếu hàm được truyền **có ý nghĩa khác** cho tham số thứ hai, có thể gây lỗi:

```ts
const values = ['10', '10', '10'];

values.map(parseInt);               // [10, NaN, 2]
values.map((text) => parseInt(text, 10)); // [10, 10, 10]
```

`parseInt` dùng tham số thứ hai làm **cơ số** (*radix*), nhưng `map` truyền **chỉ số** tại vị trí đó. Đây là lỗi chữ ký callback, không phải lỗi do Functor. Để hàm biến đổi dễ tái sử dụng và ít phụ thuộc API gọi, nên viết callback nhận đúng những đối số thật sự cần.

### 8.4. Hiểu nhầm “mảng mới” là “phần tử bất biến”

```ts
const original = [{ value: 10 }];
const copied = original.map((item) => item);

console.log(original === copied);       // false
console.log(original[0] === copied[0]); // true
```

Thay mảng vỏ không thay tham chiếu đối tượng bên trong. Hãy tạo đối tượng mới cho những phần cần biến đổi hoặc sử dụng cấu trúc dữ liệu bất biến thích hợp.

## 9. Chọn `map`, `forEach`, `for...of`, `filter` hay `reduce`?

| Nhu cầu | Công cụ thường phù hợp | Lý do |
| --- | --- | --- |
| Một phần tử đầu vào → một phần tử đầu ra | `map` | Diễn đạt phép biến đổi tương ứng |
| Giữ lại phần tử đạt điều kiện | `filter` | Diễn đạt lựa chọn phần tử |
| Tổng hợp nhiều phần tử thành một kết quả | `reduce`/`fold` | Diễn đạt tích lũy |
| Ghi log, phát sự kiện, cập nhật giao diện với mỗi phần tử | `forEach` hoặc `for...of` | Diễn đạt ý định thực hiện tác dụng phụ |
| Cần `break`, `continue`, hoặc `await` tuần tự | `for...of` | Điều khiển luồng rõ ràng |
| Biến mỗi phần tử thành Promise rồi chờ tất cả | `map` + `Promise.all` | Tạo và điều phối danh sách tác vụ bất đồng bộ |
| Cần phát dần dữ liệu khi được yêu cầu | Iterator/generator phù hợp | Không tạo toàn bộ mảng kết quả ngay |

Ví dụ một chuỗi xử lý thuần khiết:

```ts
type Student = Readonly<{
  name: string;
  active: boolean;
  score: number;
}>;

const activeNames = (students: readonly Student[]): string[] =>
  students
    .filter((student) => student.active)
    .map((student) => student.name);
```

`filter` trả về danh sách học viên đang hoạt động; `map` chuyển đối tượng học viên sang tên. Mỗi bước truyền dữ liệu qua **giá trị trả về**, không cần ghi vào một mảng toàn cục.

Khi cần tổng hợp kết quả thành số:

```ts
const totalActiveScore = (students: readonly Student[]): number =>
  students
    .filter((student) => student.active)
    .reduce((sum, student) => sum + student.score, 0);
```

Một phép `reduce` dùng accumulator cục bộ cũng có thể xây dựng mảng, nhưng nếu chỉ biến đổi từng phần tử, `map` thường rõ ý định hơn. Cùng nguyên tắc đó, dùng `map` chỉ để bỏ kết quả và gây tác dụng phụ thường làm người đọc khó nhận ra vai trò thực sự của đoạn code.

## 10. Độ phức tạp, cấp phát và tối ưu hợp lý

Với mảng thông thường có `n` phần tử, một lượt `map` thực hiện công việc tuyến tính theo số phần tử (`O(n)`, ngoài chi phí thực thi riêng của callback) và cấp phát mảng kết quả mới. Hai lần `map` liên tiếp có thể tạo **một mảng trung gian**:

```ts
const values = [1, 2, 3, 4];

const result = values
  .map((x) => x + 1)
  .map((x) => x * 2);
```

Khi hai callback thuần khiết, có thể hợp thành:

```ts
const result = values.map((x) => (x + 1) * 2);
```

Hoặc dùng một vòng lặp cục bộ:

```ts
const result: number[] = [];

for (const value of values) {
  result.push((value + 1) * 2);
}
```

Hai phương án sau tránh tạo mảng trung gian trong mã nguồn. Nhưng **không nên khẳng định một cách luôn nhanh hơn**: chi phí còn phụ thuộc bộ máy JavaScript, kích thước dữ liệu, dạng callback, khả năng tối ưu hóa và nhu cầu đọc hiểu của nhóm. Với danh sách nhỏ, tính rõ ràng thường quan trọng hơn chênh lệch cấp phát khó nhận thấy.

Những điểm cần cân nhắc:

- **Bất biến sâu có giá thành:** tạo mảng mới dễ suy luận, nhưng sao chép đối tượng sâu trong mọi bước có thể tốn bộ nhớ. Cấu trúc bất biến có chia sẻ cấu trúc có thể giảm chi phí trong một số ứng dụng.
- **Mutation cục bộ có thể hợp lý:** dùng `push` trên mảng mới chỉ được sở hữu trong một hàm không nhất thiết gây tác dụng phụ ra bên ngoài.
- **Tác dụng phụ làm tối ưu khó chứng minh hơn:** hợp nhất hai lần `map` có thể đổi thứ tự log/gọi API ngay cả khi mảng kết quả không đổi.
- **Tính lười là vấn đề khác:** `Array.map` là eager; nếu dữ liệu rất lớn hoặc vô hạn, iterator/generator hoặc pipeline lazy mới là lựa chọn cần xem xét.
- **Tăng khả năng kiểm thử:** các phép chuyển đổi thuần khiết thường được kiểm thử nhanh bằng bảng đầu vào–đầu ra; phần I/O có thể được kiểm thử riêng theo hợp đồng dịch vụ.

## 11. Kiểm tra hai luật Functor bằng ví dụ nhỏ

Đối với mảng số bình thường (không thưa) và các hàm biến đổi thuần khiết, ta có thể kiểm tra luật trên dữ liệu mẫu:

```ts
const xs = [1, 2, 3];
const id = <T>(value: T): T => value;

const f = (x: number): number => x + 10;
const g = (x: number): string => String(x * 2);

const identityHolds =
  JSON.stringify(xs.map(id)) === JSON.stringify(xs);

const compositionHolds =
  JSON.stringify(xs.map(f).map(g)) ===
  JSON.stringify(xs.map((x) => g(f(x))));

console.log(identityHolds);    // true
console.log(compositionHolds); // true
```

Đây là **kiểm tra mẫu**, không phải chứng minh mọi hàm và mọi dữ liệu. `JSON.stringify` chỉ được dùng như cách so sánh giản lược cho các mảng giá trị nguyên thủy trong ví dụ; nó không phải một phép so sánh cấu trúc tổng quát, đặc biệt với `undefined`, mảng thưa, đối tượng vòng hoặc kiểu dữ liệu đặc biệt.

Trong một hệ thống thực tế, có thể dùng **property-based testing** với nhiều dữ liệu sinh ra để tìm phản ví dụ, sau khi định nghĩa rõ **quan hệ bằng nhau** của cấu trúc. Điều quan trọng là các callback trong phép kiểm tra luật cần phù hợp với giả định thuần khiết; nếu callback có I/O, chỉ so sánh mảng kết quả sẽ che giấu khác biệt hành vi quan sát được.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Cứ dùng `map` là lập trình hàm.” | `map` là công cụ ánh xạ; callback vẫn có thể gây tác dụng phụ hoặc đọc trạng thái thay đổi. |
| “Mọi vòng lặp đều không thuần khiết.” | Vòng lặp chỉ sửa dữ liệu cục bộ riêng có thể tạo hàm thuần khiết ở ranh giới quan sát được. |
| “`map` luôn không sửa đầu vào.” | `map` không tự thay mảng vỏ đầu vào, nhưng callback có thể sửa phần tử hoặc chính mảng nguồn. |
| “`map` trả về mảng mới nên toàn bộ dữ liệu đã được sao chép sâu.” | Mảng mới có thể chứa cùng các tham chiếu phần tử. |
| “`forEach` chờ callback `async`.” | `forEach` không chờ hay thu gom các Promise mà callback trả về. |
| “`map(async ...)` trả về mảng kết quả thông thường.” | Nó trả về mảng Promise; muốn đợi kết quả phải xử lý bất đồng bộ tường minh. |
| “Lượt `map` riêng lẻ và hợp thành luôn tương đương, kể cả log.” | Hiệu ứng quan sát được có thể đổi thứ tự khi hợp nhất callback. |
| “Functor là `Map<K,V>` của JavaScript.” | Functor là cấu trúc có phép ánh xạ thỏa luật; `Map<K,V>` chỉ là một kiểu bộ chứa cụ thể. |
| “Bất biến có nghĩa không được dùng `let` hay `push` ở đâu cả.” | Quan trọng là quyền sở hữu dữ liệu, tính thuần khiết quan sát được và khả năng suy luận. |

## 13. Tự luyện tập

### Bài 1 — tìm tác dụng phụ ẩn

Đọc đoạn mã:

```ts
const audit: string[] = [];

function summarize(prices: readonly number[]): number[] {
  return prices.map((price) => {
    audit.push('processed');
    return price * 0.9;
  });
}
```

Hãy trả lời: `map` có tạo mảng mới không? `summarize` có thuần khiết không? Làm thế nào để tách phần tính giá và phần ghi audit?

**Gợi ý đáp án:** `map` tạo mảng kết quả mới, nhưng `audit.push` thay đổi trạng thái bên ngoài nên `summarize` không thuần khiết. Có thể dùng `prices.map(price => price * 0.9)` để tính thuần khiết, rồi ghi thông điệp audit trong lớp bên ngoài theo chính sách riêng.

### Bài 2 — phần tử có được sao chép?

```ts
const input = [{ points: 2 }];
const output = input.map((user) => user);
output[0].points = 9;
```

`input[0].points` bằng bao nhiêu? Tại sao?

**Đáp án:** bằng `9`. `output` là mảng mới nhưng `output[0]` và `input[0]` vẫn là cùng một đối tượng.

### Bài 3 — chọn công cụ

Chọn công cụ biểu đạt rõ nhất cho từng nhu cầu:

1. Lấy danh sách tên từ danh sách người dùng.
2. Chỉ giữ đơn hàng đang hoạt động.
3. Tính tổng doanh thu.
4. Gửi thông báo tuần tự, cần dừng khi lỗi.
5. Tạo mảng Promise để chờ mọi yêu cầu độc lập.

**Đáp án gợi ý:** (1) `map`; (2) `filter`; (3) `reduce`; (4) `for...of` kết hợp `await`; (5) `map` + `Promise.all`, khi chấp nhận chạy đồng thời và có chính sách xử lý lỗi/tải phù hợp.

### Bài 4 — kiểm tra luật hợp thành

Cho `f(x) = x + 2` và `g(x) = 3 × x`. Với `xs = [1, 2]`, hãy tính:

```text
xs.map(f).map(g)
xs.map(x => g(f(x)))
```

**Đáp án:** cả hai cho `[9, 12]` nếu `f`, `g` thuần khiết. Luật hợp thành cho phép suy luận về tính tương đương của giá trị.

### Bài 5 — nhận ra vấn đề với hiệu ứng

Giả sử `f` ghi log `"f"` và `g` ghi log `"g"` trên mỗi phần tử. Vì sao `xs.map(f).map(g)` có thể ghi log theo thứ tự khác `xs.map(x => g(f(x)))`?

**Đáp án:** dạng hai `map` sẽ chạy toàn bộ `f` cho các phần tử trước, rồi toàn bộ `g`; dạng hợp thành chạy `f` và `g` lần lượt trên từng phần tử. Khi log là một phần của hành vi quan sát được, hai đoạn mã không còn tương đương hoàn toàn.

### Bài 6 — chỉnh lại một hàm bất đồng bộ

Hàm sau có thực sự chờ gửi xong mọi thư không?

```ts
async function sendAll(
  emails: readonly string[],
  sendEmail: (email: string) => Promise<void>,
): Promise<void> {
  emails.forEach(async (email) => {
    await sendEmail(email);
  });
}
```

**Đáp án:** không. Để gửi tuần tự, dùng vòng `for...of` và `await sendEmail(email)`. Để gửi đồng thời, có thể dùng `await Promise.all(emails.map(sendEmail))` nếu hạ tầng cho phép và đã có chính sách xử lý lỗi, tải và retry.

## 14. Nguyên tắc sử dụng trong một dự án thật

Khi đọc hoặc thiết kế đoạn code dùng `map`, hãy kiểm tra theo trình tự:

1. **Mục tiêu có thực sự là biến đổi dữ liệu không?** Nếu chỉ cần gọi API hoặc ghi log, dùng cấu trúc thể hiện tác dụng phụ.
2. **Callback nhận gì và trả về gì?** Ưu tiên các hàm nhận đối số tường minh, trả ra giá trị mới và có hợp đồng dễ kiểm thử.
3. **Có tham chiếu hoặc trạng thái chia sẻ nào bị sửa không?** Xem cả mảng nguồn, đối tượng phần tử, biến ngoài và dịch vụ được gọi trong callback.
4. **Có thể áp dụng luật Functor để tái cấu trúc không?** Kiểm tra tính thuần khiết và quan hệ bằng nhau của giá trị trước khi hợp nhất, sắp xếp hoặc tách các phép ánh xạ.
5. **Có tác vụ bất đồng bộ không?** Xác định rõ tuần tự, đồng thời, thứ tự hoàn tất, giới hạn tải, lỗi và retry.
6. **Hiệu năng có thực sự là vấn đề không?** Đánh giá chi phí mảng trung gian và sao chép trên dữ liệu đại diện; có thể dùng vòng lặp cục bộ nếu cần, miễn là ranh giới dữ liệu và tác dụng phụ vẫn rõ ràng.

`map` phát huy giá trị mạnh nhất khi giúp người đọc nhận ra ngay một phép ánh xạ **từ dữ liệu vào sang dữ liệu ra**. Vòng lặp có tác dụng phụ vẫn cần thiết để chương trình tương tác với thế giới. Hiểu Functor và các luật của `map` giúp ta biết **khi nào phép biến đổi có thể hợp thành an toàn**; hiểu phạm vi mutation và tác dụng phụ giúp ta đặt các thao tác có hiệu ứng vào đúng vị trí trong thiết kế phần mềm.
