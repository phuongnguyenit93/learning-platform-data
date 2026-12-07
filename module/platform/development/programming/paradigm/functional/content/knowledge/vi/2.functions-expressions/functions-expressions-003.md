# Biểu thức tạo giá trị và câu lệnh điều khiển thực thi

Trong **lập trình hàm (Functional Programming)**, ta thường mô tả bài toán bằng các phép tính tạo ra giá trị, rồi ghép chúng lại để có kết quả lớn hơn. Để đọc và viết kiểu mã này một cách chính xác, cần phân biệt **biểu thức** (*expression*) với **câu lệnh** (*statement*). Đây là sự phân biệt về **cú pháp và ngữ nghĩa của ngôn ngữ**, còn việc một đoạn mã có thuần (*pure*) hay không là một vấn đề khác.

Bài học nằm trong chương **Hàm và biểu thức** của module **FUNCTIONAL_PROGRAMMING**, tập trung vào cách biểu thức tạo giá trị, cách câu lệnh định hướng thực thi và cách lựa chọn cấu trúc phù hợp khi viết phần tính toán theo phong cách hàm.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Nhận diện biểu thức và câu lệnh trong một đoạn chương trình, kể cả khi chúng lồng vào nhau.
- Giải thích vì sao việc **tạo ra giá trị** và việc **điều khiển luồng thực thi** là hai vai trò khác nhau.
- Viết nhánh điều kiện dưới dạng biểu thức khi cần chọn một giá trị; chọn câu lệnh khi cần điều hướng nhiều bước.
- Phân biệt **biểu thức có giá trị** với **biểu thức thuần, không có tác dụng phụ**.
- Suy luận về thứ tự đánh giá, đánh giá ngắn mạch (*short-circuit*) và tác động của chúng lên kết quả.
- Kết hợp các biểu thức và hàm bậc cao để tạo phép tính rõ ràng, đồng thời nhận biết khi vòng lặp hoặc câu lệnh dễ đọc hơn.

## 2. Biểu thức và câu lệnh là gì?

**Biểu thức** là một cấu trúc mà ngôn ngữ cho phép *đánh giá* (*evaluate*) để nhận một giá trị. Ví dụ, trong JavaScript/TypeScript:

```ts
42                         // Giá trị số
10 * 3 + 5                 // 35
"Xin chào".toUpperCase()   // "XIN CHÀO"
quantity > 0               // true hoặc false
isMember ? 90_000 : 100_000
(x: number) => x * x       // Một giá trị là hàm
```

Giá trị thu được có thể được đặt vào biến, truyền làm đối số, trả về từ hàm hoặc dùng làm thành phần của một biểu thức lớn hơn. Biểu thức không nhất thiết tính toán thành công: lời gọi hàm có thể ném ngoại lệ; phép tính cũng có thể không kết thúc.

**Câu lệnh** là cấu trúc được ngôn ngữ dùng để khai báo, tổ chức hoặc điều khiển việc thực thi: khai báo biến, rẽ nhánh, lặp, trả quyền điều khiển khỏi hàm, v.v. Trong JavaScript/TypeScript:

```ts
const quantity = 3;          // Câu lệnh khai báo
if (quantity > 0) {          // Câu lệnh if
  console.log("Có hàng");    // Câu lệnh chứa lời gọi hàm
}
```

Trong ví dụ này, `quantity > 0` là biểu thức tạo ra `true` hoặc `false`. Toàn bộ cấu trúc `if (...) { ... }` là câu lệnh sử dụng kết quả đó để quyết định khối mã nào được chạy.

| Khía cạnh | Biểu thức (*expression*) | Câu lệnh (*statement*) |
| --- | --- | --- |
| Vai trò chủ yếu | Tạo ra hoặc biểu diễn một giá trị | Khai báo, tổ chức hoặc điều hướng thực thi |
| Cách sử dụng điển hình | Gán vào biến, làm đối số, lồng trong phép tính khác | Xuất hiện như một bước trong khối chương trình |
| Ví dụ trong TypeScript | `a + b`, `calculate(a)`, `ok ? x : y` | `const x = ...;`, `if`, `for`, `return` |
| Đánh giá hay thực thi | Thường nói “đánh giá biểu thức” | Thường nói “thực thi câu lệnh” |
| Có thể gây tác dụng phụ? | **Có** | **Có** |

Điểm quan trọng là **phân loại cả cấu trúc theo quy tắc của từng ngôn ngữ**. Không nên suy ra “dòng nào có dấu `=` là biểu thức” hoặc “dòng nào thực hiện công việc thì là câu lệnh”.

### Một dòng có thể chứa cả hai

```ts
const lineTotal = unitPrice * quantity;
```

- `unitPrice * quantity` là **biểu thức** nhân hai số.
- `const lineTotal = ...;` là **câu lệnh khai báo** với biểu thức ở vế phải.

Tương tự:

```ts
function getShippingFee(total: number): number {
  return total >= 500_000 ? 0 : 30_000;
}
```

Trong phần thân hàm, `return` là **câu lệnh**; `total >= 500_000` và toàn bộ phép toán điều kiện `... ? ... : ...` là **biểu thức**. Câu lệnh `return` dùng giá trị của biểu thức để kết thúc lần gọi hàm.

Một **câu lệnh biểu thức** (*expression statement*) cũng tồn tại:

```ts
sendReceipt();  // Lời gọi hàm là biểu thức; cả dòng là câu lệnh biểu thức
```

Giá trị trả về của `sendReceipt()` bị bỏ qua tại vị trí này; động cơ thường là tác dụng phụ, chẳng hạn gửi dữ liệu hoặc ghi nhật ký.

## 3. Điều kiện: chọn một giá trị hay điều khiển hành động?

Giả sử cửa hàng miễn phí vận chuyển cho đơn hàng từ 500.000 đồng. Có thể mô tả cùng một quy tắc bằng câu lệnh:

```ts
let shippingFee: number;

if (total >= 500_000) {
  shippingFee = 0;
} else {
  shippingFee = 30_000;
}
```

Ở đây, câu lệnh `if` chọn một trong hai nhánh **gán** vào biến. Nếu chỉ cần tính một giá trị, JavaScript/TypeScript có **biểu thức điều kiện**:

```ts
const shippingFee = total >= 500_000 ? 0 : 30_000;
```

Biểu thức sau dấu `=` được đánh giá để thu về đúng một mức phí. Biến `shippingFee` chỉ được khởi tạo một lần, nên không cần biến tạm có thể gán lại. Việc tránh gán lại giúp thu hẹp số trạng thái mà người đọc cần theo dõi.

Đây là một khác biệt quan trọng:

- Câu lệnh `if` trong JavaScript/TypeScript **không tự là một giá trị** để viết `const fee = if (...) ...`.
- Biểu thức `condition ? valueA : valueB` **tạo ra giá trị**; chỉ nhánh được chọn mới được đánh giá.

Đừng lạm dụng biểu thức điều kiện khi nhiều nhánh và nhiều thao tác khiến mã khó đọc. Với điều kiện kiểm tra tính hợp lệ rồi thoát sớm, câu lệnh thường minh bạch hơn:

```ts
function describeScore(score: number): string {
  if (score < 0 || score > 100) {
    return "Điểm không hợp lệ";
  }

  if (score >= 80) {
    return "Tốt";
  }

  return score >= 50 ? "Đạt" : "Cần cải thiện";
}
```

### Ngôn ngữ hướng biểu thức có thể khác

Sự phân chia này thay đổi theo ngôn ngữ. **Kotlin** cho phép dùng `if` làm biểu thức:

```kotlin
val shippingFee = if (total >= 500_000) 0 else 30_000
```

**Rust** cũng cho phép `if` là một biểu thức; các nhánh phải trả về kiểu tương thích:

```rust
let shipping_fee = if total >= 500_000 {
    0
} else {
    30_000
};
```

Trong Rust, một khối có thể trả về giá trị của biểu thức cuối nếu không đặt dấu chấm phẩy sau biểu thức đó:

```rust
let final_total = {
    let shipping_fee = 30_000;
    total + shipping_fee
};
```

Ở đây, `let shipping_fee = 30_000;` là câu lệnh, còn `total + shipping_fee` ở cuối khối là biểu thức tạo ra giá trị của cả khối. Nếu viết dấu `;` sau dòng cuối, khối sẽ có giá trị `()` (*unit*) thay vì tổng số tiền.

**Không có quy tắc chung rằng `if` luôn là câu lệnh hoặc luôn là biểu thức.** Luôn kiểm tra cú pháp và quy tắc giá trị của ngôn ngữ đang sử dụng.

## 4. Từ chuỗi hành động sang phép tính tạo giá trị

Xét bài toán cộng tổng tiền những sản phẩm còn hiệu lực trong giỏ hàng. Dữ liệu đầu vào là một danh sách, kết quả mong muốn là một số tiền.

```ts
type CartItem = {
  priceVnd: number;
  quantity: number;
  active: boolean;
};

const cart: readonly CartItem[] = [
  { priceVnd: 120_000, quantity: 2, active: true },
  { priceVnd: 50_000, quantity: 1, active: false },
  { priceVnd: 80_000, quantity: 3, active: true },
];
```

Cách viết theo từng bước điều khiển thực thi:

```ts
let totalVnd = 0;

for (const item of cart) {
  if (item.active) {
    totalVnd += item.priceVnd * item.quantity;
  }
}

// totalVnd = 480_000
```

Để suy luận về mã này, ta theo dõi giá trị thay đổi của `totalVnd` qua từng vòng lặp. Một cách khác là diễn đạt **dòng biến đổi dữ liệu**:

```ts
const totalVnd = cart
  .filter((item) => item.active)
  .map((item) => item.priceVnd * item.quantity)
  .reduce((sum, amount) => sum + amount, 0);

// totalVnd = 480_000
```

Mỗi lời gọi hàm đóng góp một phép biến đổi:

1. `filter` tạo danh sách các phần tử thỏa điều kiện.
2. `map` tạo danh sách số tiền theo từng sản phẩm.
3. `reduce` gộp danh sách số thành một giá trị tổng, bắt đầu từ `0`.

Ta có thể đọc trực tiếp cấu trúc này như một phép tính: **chọn sản phẩm hợp lệ → tính thành tiền → cộng lại**. Đó là lý do tư duy lập trình hàm thường ưu tiên các hàm tạo kết quả và tổ hợp các biểu thức.

Tuy vậy, cần nhớ rằng `filter` và `map` trên `Array` của JavaScript **chạy ngay** và tạo mảng trung gian. Với dữ liệu lớn hoặc khi cần xử lý trong một lượt, `reduce` trực tiếp cũng là một biểu thức hợp lý:

```ts
const totalVnd = cart.reduce(
  (sum, item) =>
    item.active ? sum + item.priceVnd * item.quantity : sum,
  0,
);
```

Bản viết bằng `for` vẫn hoàn toàn hợp lệ và đôi khi dễ hiểu hoặc tối ưu hơn. **Lập trình hàm là cách tổ chức phép tính và kiểm soát tác dụng phụ**, không phải quy tắc cấm mọi câu lệnh.

## 5. Tính thuần không đồng nghĩa với “là biểu thức”

Một biểu thức có thể tạo giá trị **và đồng thời thay đổi thế giới bên ngoài**:

```ts
let counter = 0;

const a = ++counter;        // Biểu thức có giá trị 1 và thay đổi counter
const b = Date.now();       // Biểu thức đọc đồng hồ hệ thống
const c = Math.random();    // Biểu thức có kết quả không cố định
const d = console.log("Hi"); // Biểu thức có tác dụng ghi log; d là undefined
```

Do đó, việc một đoạn mã “viết gọn thành biểu thức” không làm cho nó tự động thuần. **Hàm thuần** có hai đặc điểm cốt lõi: cùng đầu vào thì cho cùng kết quả quan sát được, và không tạo ra tác dụng phụ quan sát được ngoài kết quả trả về.

```ts
const calculateLineTotal = (
  priceVnd: number,
  quantity: number,
): number => priceVnd * quantity;
```

Với cùng các đối số, hàm trên luôn cho cùng kết quả và không thay đổi biến bên ngoài. Có thể thay lời gọi `calculateLineTotal(80_000, 3)` bằng `240_000` mà không làm đổi hành vi quan sát được của chương trình. Tính chất đó gọi là **khả năng thay thế bằng giá trị tương đương** (*referential transparency*).

Ngược lại:

```ts
let calls = 0;

const calculateAndCount = (value: number): number => {
  calls += 1;
  return value * 2;
};
```

Dù `calculateAndCount(3)` luôn trả về `6`, thay lời gọi này bằng `6` sẽ bỏ mất việc tăng `calls`, nên hàm **không thuần**.

Một cách thiết kế dễ suy luận là giữ phần tính toán thuần, còn thao tác I/O ở ranh giới chương trình:

```ts
type Order = {
  id: string;
  priceVnd: number;
  quantity: number;
};

const makeReceipt = (order: Order) => ({
  orderId: order.id,
  totalVnd: order.priceVnd * order.quantity,
});

// Hàm save được truyền từ tầng lưu trữ hoặc hạ tầng.
async function processOrder(
  order: Order,
  save: (receipt: ReturnType<typeof makeReceipt>) => Promise<void>,
) {
  const receipt = makeReceipt(order); // Phép tính thuần
  await save(receipt);                // Ranh giới có tác dụng phụ
  return receipt;                     // Trả về giá trị
}
```

Từ khóa `await` là một phần của biểu thức chờ kết quả trong JavaScript, nhưng việc gọi `save` vẫn có thể tạo tác dụng phụ. Kiểu cú pháp không quyết định độ thuần của phép tính.

## 6. Thứ tự đánh giá và đánh giá ngắn mạch

Ghép các biểu thức chỉ an toàn khi hiểu **biểu thức con nào được đánh giá, theo thứ tự nào**. Trong JavaScript, đối với các toán hạng và lời gọi thông thường, thứ tự đánh giá đi từ trái sang phải:

```ts
const result = first() + second();
```

`first()` được gọi trước `second()`. Nếu hai hàm đều có tác dụng phụ, đổi thứ tự chúng có thể đổi hành vi, dù phép cộng số học có tính giao hoán. Khi các hàm thuần và trả về giá trị số phù hợp, việc suy luận về kết quả đơn giản hơn nhiều.

Một số toán tử **không đánh giá tất cả các vế**:

```ts
const fee = isMember ? memberFee : regularFee;
const title = providedTitle ?? "Chưa có tiêu đề";
const showDetails = isVisible && renderDetails();
```

- Với `condition ? a : b`, chỉ `a` hoặc `b` được đánh giá sau điều kiện.
- Với `a && b`, nếu `a` là *falsy* thì `b` không được đánh giá.
- Với `a || b`, nếu `a` là *truthy* thì `b` không được đánh giá.
- Với `a ?? b`, `b` chỉ được đánh giá khi `a` là `null` hoặc `undefined`.

Trong JavaScript, `&&` và `||` **trả lại một trong các toán hạng**, không nhất thiết trả về kiểu Boolean. Ví dụ `"" || "Mặc định"` trả về `"Mặc định"`, còn `0 ?? 10` trả về `0`.

Hãy xét:

```ts
let count = 0;
const answer = false && ++count;

// answer === false
// count === 0: biểu thức ++count không được đánh giá
```

Mã trên cho thấy một tác dụng phụ có thể bị hoãn hoặc bỏ qua tùy cách biểu thức điều khiển đánh giá. Đặt tác dụng phụ ẩn sâu trong biểu thức điều kiện khiến chương trình khó đọc và khó kiểm thử hơn; khi tác dụng phụ quan trọng, nên biểu diễn các bước rõ ràng.

### Đánh giá ngay và đánh giá lười

**Đánh giá ngay** (*eager evaluation*) nghĩa là phép tính được thực hiện khi biểu thức được đánh giá. Ví dụ `cart.map(...)` trong JavaScript áp dụng callback ngay cho các phần tử; nó không tự trở thành một chuỗi tính toán lười chỉ vì viết theo phong cách hàm.

**Đánh giá lười** (*lazy evaluation*) trì hoãn phép tính đến khi cần kết quả. Với JavaScript, có thể trì hoãn bằng cách truyền một hàm không đối số:

```ts
const expensiveValue = (): number => {
  console.log("Đang tính...");
  return 42;
};

const choose = (useValue: boolean, getValue: () => number) =>
  useValue ? getValue() : 0;

choose(false, expensiveValue); // Không gọi expensiveValue
choose(true, expensiveValue);  // Mới thực hiện phép tính
```

Một hàm như `expensiveValue` được truyền để gọi sau thường được gọi là *thunk*. JavaScript còn có generator và iterator để tạo chuỗi dữ liệu theo nhu cầu; những ngôn ngữ khác có thể hỗ trợ đánh giá lười rộng hơn. **Cú pháp biểu thức** và **chiến lược đánh giá** là hai chiều cần phân biệt.

## 7. Hàm là giá trị: biểu thức có thể tạo ra hàm khác

Trong lập trình hàm, một hàm có thể xuất hiện như một **giá trị**: lưu vào biến, truyền làm tham số, trả về từ hàm. Vì thế, biểu thức không chỉ tạo số hoặc chuỗi mà còn có thể tạo hành vi tính toán để kết hợp về sau.

```ts
type Product = { name: string; priceVnd: number };

const minPrice = (threshold: number) =>
  (product: Product): boolean => product.priceVnd >= threshold;

const products: readonly Product[] = [
  { name: "Sách", priceVnd: 90_000 },
  { name: "Bàn phím", priceVnd: 350_000 },
  { name: "Bút", priceVnd: 15_000 },
];

const premium = products.filter(minPrice(100_000));
// [{ name: "Bàn phím", priceVnd: 350_000 }]
```

`minPrice(100_000)` trả về một hàm có thể dùng làm điều kiện lọc. Ta không cần thay đổi danh sách gốc hay biến đếm bên ngoài. Đây là ví dụ nhỏ của **hàm bậc cao** (*higher-order function*) và **hợp thành phép tính** (*composition*).

Một cách khác để thấy tính “tạo giá trị” là làm việc với `map`:

```ts
const doubled = [1, 2, 3].map((n) => n * 2);
// [2, 4, 6]
```

Hàm callback `(n) => n * 2` trả về biểu thức `n * 2`. Nếu đổi sang thân hàm có dấu ngoặc nhọn, `return` phải được viết rõ:

```ts
const wrong = [1, 2, 3].map((n) => {
  n * 2; // Biểu thức được đánh giá nhưng giá trị bị bỏ qua
});
// [undefined, undefined, undefined]

const right = [1, 2, 3].map((n) => {
  return n * 2; // Câu lệnh return trả giá trị từ callback
});
// [2, 4, 6]
```

Lỗi này phổ biến vì **thân biểu thức** của arrow function được trả về ngầm, còn **thân khối** `{ ... }` không tự trả về biểu thức cuối như Rust.

Khi sang các chủ đề sâu hơn, các cấu trúc như `Option`, `Result`, `Promise` và phép `map`/`flatMap` cho thấy cách kết hợp các phép tính có thể thiếu kết quả, thất bại hoặc bất đồng bộ. Chúng mở đường tới các khái niệm **Functor** và **Monad**, nhưng nền tảng vẫn là: hiểu mỗi bước tạo ra giá trị gì, phép kết hợp thực hiện thế nào và tác dụng phụ được quản lý ở đâu.

## 8. Đệ quy cũng mô tả luồng tính toán bằng giá trị

Vòng lặp thường dùng biến thay đổi theo thời gian. Đệ quy có thể diễn đạt phép tính theo **trường hợp cơ sở** và **kết quả của bài toán nhỏ hơn**:

```ts
function sum(values: readonly number[], index = 0): number {
  return index >= values.length
    ? 0
    : values[index] + sum(values, index + 1);
}

sum([2, 4, 6]); // 12
```

Ở mỗi lần gọi, biểu thức điều kiện chọn `0` hoặc tạo tổng từ phần tử hiện tại và lời gọi đệ quy. Không có biến tích lũy được cập nhật từ bên ngoài.

Nhưng đệ quy không phải lúc nào cũng tốt hơn: JavaScript thường không bảo đảm tối ưu hóa đệ quy đuôi, nên một danh sách rất dài có thể gây tràn ngăn xếp. Đối với phép cộng mảng thông thường, `reduce` hoặc một vòng lặp thường thực dụng hơn. Điều cần học ở đây là cách **mô hình hóa kết quả**, không phải buộc mọi bài toán phải dùng đệ quy.

## 9. Cách lựa chọn trong thiết kế phần mềm

| Tình huống | Cách biểu đạt thường phù hợp | Lý do |
| --- | --- | --- |
| Tính thuế, phí, điểm, định dạng dữ liệu từ đầu vào | Biểu thức/hàm thuần | Dễ ghép, kiểm thử và thay bằng giá trị |
| Chọn một trong hai giá trị đơn giản | Biểu thức điều kiện hoặc `if` mang giá trị nếu ngôn ngữ hỗ trợ | Tránh biến gán lại chỉ để giữ kết quả |
| Lọc, biến đổi, tổng hợp tập dữ liệu | `filter`, `map`, `reduce` hoặc biến thể tương ứng | Thể hiện phép biến đổi theo dữ liệu |
| Kiểm tra điều kiện rồi thoát sớm | Câu lệnh `if` và `return` | Luồng ngoại lệ và điều kiện biên rõ ràng |
| Ghi cơ sở dữ liệu, gọi mạng, xuất log, cập nhật giao diện | Câu lệnh/ranh giới tác dụng phụ rõ ràng | Dễ xác định thời điểm và thứ tự thực thi |
| Xử lý dữ liệu rất lớn, cần giảm cấp phát | Một lượt `reduce`, iterator, generator hoặc vòng lặp | Cân nhắc chi phí thời gian và bộ nhớ |
| Nhiều nhánh điều kiện phức tạp | `switch`/`when`/`match` hoặc các hàm có tên rõ | Tránh lồng toán tử ba ngôi khó theo dõi |

Một số nguyên tắc thực hành:

1. **Hỏi “kết quả của bước này là gì?”** Trước khi viết chuỗi thao tác, hãy xác định kiểu đầu vào, kiểu đầu ra và quy tắc chuyển đổi.
2. **Ưu tiên dữ liệu được truyền rõ ràng.** Một hàm đọc biến toàn cục hoặc thay đổi đối tượng đầu vào có thể làm mờ quan hệ giữa biểu thức và kết quả.
3. **Đừng nhầm bất biến của biến với bất biến của đối tượng.** `const` trong JavaScript ngăn gán lại liên kết biến; thuộc tính của đối tượng vẫn có thể bị thay đổi nếu không có ràng buộc bổ sung.
4. **Giữ nhánh chọn giá trị ngắn, có nghĩa.** Nếu biểu thức lồng nhau khó đọc, hãy đặt tên cho phép tính con hoặc sử dụng câu lệnh.
5. **Tách phép tính khỏi I/O khi có thể.** Điều này giúp kiểm thử quy tắc nghiệp vụ mà không cần dựng cơ sở dữ liệu hay mạng.
6. **Kiểm tra ngôn ngữ cụ thể.** `if`, khối mã, phép gán, dấu chấm phẩy, ngoại lệ và quy tắc đánh giá có thể khác nhau giữa JavaScript, Rust, Kotlin, Haskell hoặc Python.

## 10. Tự kiểm tra

**Câu 1.** Trong TypeScript, hãy chỉ ra biểu thức và câu lệnh:

```ts
const fee = isVip ? 0 : 20_000;
```

**Đáp án:** `isVip`, `0`, `20_000` và toàn bộ `isVip ? 0 : 20_000` đều là biểu thức; cả dòng `const fee = ...;` là câu lệnh khai báo.

**Câu 2.** Đoạn sau in gì và vì sao?

```ts
let attempts = 0;
const result = true || ++attempts;
console.log(result, attempts);
```

**Đáp án:** In `true 0`. Toán tử `||` đánh giá ngắn mạch, nên vế phải `++attempts` không chạy.

**Câu 3.** Vì sao kết quả khác nhau?

```ts
const a = [1, 2].map((n) => n + 1);
const b = [1, 2].map((n) => { n + 1; });
```

**Đáp án:** `a` bằng `[2, 3]` vì callback có thân biểu thức, trả về ngầm. `b` bằng `[undefined, undefined]` vì callback có thân khối và không có câu lệnh `return`.

**Câu 4.** Lời gọi `Date.now()` có phải biểu thức không? Có thuần không?

**Đáp án:** Có, đó là biểu thức lời gọi hàm tạo giá trị. Nó không thuần vì kết quả phụ thuộc thời gian hệ thống, không chỉ đầu vào tường minh.

**Câu 5.** Khi nào vòng lặp và câu lệnh phù hợp hơn chuỗi `filter().map().reduce()`?

**Đáp án:** Khi cần kiểm soát sớm việc dừng, diễn đạt nhiều thao tác có tác dụng phụ, hoặc tránh mảng trung gian trong đường xử lý quan trọng. Tính dễ hiểu và đặc tính thực thi của chương trình quyết định lựa chọn.

## 11. Ghi nhớ

Trong một ngôn ngữ cụ thể, **biểu thức là thứ được đánh giá để lấy giá trị**, còn **câu lệnh tổ chức và điều khiển các bước thực thi**. Chúng thường cùng xuất hiện trong một hàm và bổ sung cho nhau. Lập trình hàm phát huy tác dụng khi phần lớn quy tắc nghiệp vụ được diễn đạt thành những phép tính có đầu vào, đầu ra rõ ràng, dễ hợp thành và ít tác dụng phụ. Hãy lựa chọn cú pháp theo độ rõ ràng, độ đúng và chi phí vận hành, thay vì theo số lượng câu lệnh ít nhất.
