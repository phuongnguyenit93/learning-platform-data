# Phân biệt phong cách lập trình hàm với việc chỉ sử dụng lambda

Trong TypeScript, JavaScript, Java, C# hay Python, ta có thể viết một hàm ngắn ngay tại vị trí sử dụng nó. Cú pháp ấy thường được gọi là **lambda** (trong JavaScript/TypeScript là *arrow function*). Lambda giúp truyền hành vi như một giá trị, nhưng sự xuất hiện của `=>` hay `lambda` **không đủ** để kết luận chương trình đang được thiết kế theo **lập trình hàm** (*functional programming*, FP).

Lập trình hàm là một **cách tổ chức và suy luận về chương trình**: biểu diễn phần lớn logic thành các phép biến đổi dữ liệu có kết quả dễ dự đoán; hạn chế thay đổi trạng thái dùng chung; mô tả, cô lập và kiểm soát các tác dụng phụ; kết hợp các hàm nhỏ để tạo xử lý lớn. Một hệ thống thực tế vẫn phải đọc dữ liệu, gọi API và lưu kết quả. Điều quan trọng là ranh giới giữa tính toán và những tương tác đó có rõ ràng hay không.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **cú pháp lambda**, **hàm bậc cao** và **phong cách lập trình hàm**.
2. Nhận ra một callback dùng lambda nhưng vẫn gây tác dụng phụ, phụ thuộc trạng thái ẩn hoặc thay đổi dữ liệu đầu vào.
3. Thiết kế một luồng xử lý dùng **pure function**, **dữ liệu bất biến** và **hợp thành hàm**, đồng thời đưa I/O ra ranh giới thích hợp.
4. Đặt đệ quy, lazy evaluation, Functor/Monad vào đúng vị trí: những công cụ và khái niệm liên quan đến FP, không phải điều kiện để một chương trình được coi là FP.
5. Đánh giá trường hợp nên áp dụng phong cách hàm và khi nào cần kết hợp cách tiếp cận khác.

## 1. Lambda mô tả *hình thức viết hàm*, FP mô tả *cách thiết kế logic*

Xét đoạn TypeScript sau:

```ts
const prices = [100, 200, 300];
let total = 0;

prices.forEach((price) => {
  total += price;
});

console.log(total); // 600
```

Callback `(price) => { ... }` là một lambda. Tuy nhiên, callback **thay đổi biến `total` bên ngoài phạm vi của nó**. Ta phải theo dõi trình tự thực thi và trạng thái trước/sau mỗi lượt lặp mới hiểu được kết quả. Đây không phải ví dụ tiêu biểu cho phần lõi tính toán thuần hàm.

So sánh:

```ts
const prices = [100, 200, 300];
const total = prices.reduce((sum, price) => sum + price, 0);

console.log(total); // 600
```

`reduce` cũng nhận một lambda, nhưng callback ở đây chỉ dùng đối số và trả ra tổng mới. Trạng thái tích lũy được **truyền tường minh** qua `sum`, không được ghi vào biến dùng chung. Với cùng danh sách đầu vào, phép tính cho cùng kết quả, miễn là các giá trị và phép toán có cùng ngữ nghĩa.

Không phải cứ dùng `reduce` là đã viết FP. Chẳng hạn:

```ts
let extraFee = 10;

const calculate = (prices: readonly number[]) =>
  prices.reduce((sum, price) => sum + price + extraFee, 0);

calculate([100]); // 110
extraFee = 20;
calculate([100]); // 120, dù đối số không đổi
```

Lambda trong `reduce` đã **đọc một biến bên ngoài có thể thay đổi**. `calculate` vì thế không còn xác định hoàn toàn bởi đối số của nó. Nếu phí là một phần đầu vào nghiệp vụ, hãy truyền nó vào hàm:

```ts
const calculate = (prices: readonly number[], extraFee: number) =>
  prices.reduce((sum, price) => sum + price + extraFee, 0);
```

Ví dụ này chỉ minh họa việc làm cho phụ thuộc trở nên tường minh; nếu phí được tính **một lần cho cả đơn hàng**, cần đặt phép cộng phí *ngoài* `reduce`. Tính thuần khiết và **tính đúng của quy tắc nghiệp vụ** là hai yêu cầu khác nhau.

| Câu hỏi | Chỉ sử dụng lambda | Thiết kế theo phong cách hàm |
| --- | --- | --- |
| Trọng tâm | Cách khai báo/truyền một hàm ngắn | Cách phân rã logic, dữ liệu và tác dụng phụ |
| Trạng thái | Có thể đọc hoặc sửa biến bên ngoài | Ưu tiên truyền trạng thái qua tham số và giá trị trả về |
| Dữ liệu đầu vào | Có thể bị sửa trực tiếp | Ưu tiên tạo giá trị mới khi biến đổi |
| Tính dự đoán | Không được bảo đảm bởi cú pháp | Cố gắng tối đa hóa các phép tính xác định, thuần khiết |
| I/O | Có thể xuất hiện trong mọi callback | Được nhận diện, đưa về ranh giới dễ kiểm soát |
| Kiểm thử | Có thể cần thiết lập/khôi phục trạng thái ẩn | Nhiều phép tính kiểm thử được chỉ bằng đầu vào và đầu ra |

> **Phân biệt ba khái niệm:** Lambda là *cú pháp biểu diễn hàm*. Hàm bậc cao (*higher-order function*) là hàm **nhận hàm hoặc trả về hàm**, chẳng hạn `map`, `filter`, `reduce`. FP là *phong cách tổ chức chương trình*. Cả lambda lẫn hàm bậc cao đều có thể được sử dụng theo cách thuần hàm hoặc theo cách phụ thuộc trạng thái.

## 2. Tiêu chí cốt lõi: pure function và tính thay thế bằng giá trị

Một **pure function** có hai tính chất quan trọng:

- Với cùng đầu vào, hàm cho cùng kết quả trong cùng ngữ nghĩa tính toán; không phụ thuộc đồng hồ, giá trị ngẫu nhiên, biến toàn cục có thể thay đổi, phản hồi mạng hay cơ sở dữ liệu ẩn.
- Khi thực thi, hàm không tạo tác dụng phụ quan sát được đối với thế giới bên ngoài: không sửa đối số, không ghi biến dùng chung, không ghi log, không gửi yêu cầu mạng, không ghi file.

```ts
// Thuần khiết: mọi thông tin quyết định kết quả là tham số.
const applyDiscount = (amountCents: number, percent: number): number =>
  Math.round((amountCents * (100 - percent)) / 100);

// Không thuần khiết: phụ thuộc thời điểm chạy.
const currentYear = (): number => new Date().getFullYear();

// Không thuần khiết: thay đổi đối số.
const addItem = (items: string[], item: string): string[] => {
  items.push(item);
  return items;
};
```

Hệ quả hữu ích của tính thuần khiết là **referential transparency** (*tính trong suốt tham chiếu*): có thể thay lời gọi hàm bằng giá trị kết quả của nó mà không làm thay đổi hành vi quan sát được của chương trình. Ví dụ, nếu `applyDiscount(10000, 10)` luôn bằng `9000`, ta có thể thay biểu thức bằng `9000` khi suy luận về phép tính. Điều đó giúp kiểm thử, xem xét mã, tái cấu trúc và đôi khi tối ưu hóa dễ hơn.

Lưu ý: một hàm khai báo bằng `function` thông thường vẫn có thể thuần khiết; một lambda hoàn toàn có thể không thuần khiết. **Tên gọi hoặc cú pháp không quyết định tính thuần khiết.**

## 3. Bất biến dữ liệu: tạo giá trị mới thay vì sửa giá trị cũ

Dữ liệu bất biến (*immutability*) giúp giảm những thay đổi bất ngờ giữa các bước xử lý. Khi cập nhật, ta tạo ra một giá trị mới và giữ nguyên đầu vào:

```ts
type Profile = Readonly<{
  name: string;
  points: number;
}>;

const addPoints = (profile: Profile, earned: number): Profile => ({
  ...profile,
  points: profile.points + earned,
});

const before: Profile = { name: "An", points: 20 };
const after = addPoints(before, 5);

console.log(before.points); // 20
console.log(after.points);  // 25
```

Nếu nhiều nơi cùng giữ tham chiếu đến `before`, không nơi nào bất ngờ nhìn thấy điểm số bị thay đổi do lời gọi `addPoints`. Việc truyền phiên bản trạng thái mới cũng làm rõ *thời điểm* và *nguyên nhân* thay đổi.

Cần hiểu đúng giới hạn công cụ:

- `Readonly<T>` của TypeScript giúp ngăn gán lại thuộc tính **ở thời điểm kiểm tra kiểu**; nó không tự đóng băng đối tượng lúc chạy và chỉ bảo vệ nông (*shallow*).
- Toán tử spread (`{ ...object }`, `[...array]`) sao chép ở mức nông. Những đối tượng lồng bên trong có thể vẫn được chia sẻ.
- Các phép như `array.sort()`, `push()`, `splice()` làm thay đổi mảng gốc. Có thể dùng `[...array].sort(compare)` để sắp xếp bản sao hoặc `toSorted()` khi môi trường hỗ trợ.
- Bất biến không đòi hỏi sao chép sâu mọi cấu trúc ở mọi bước; dữ liệu lớn có thể dùng kỹ thuật chia sẻ cấu trúc hoặc thư viện phù hợp, sau khi cân nhắc chi phí.

Đích đến là **kiểm soát quyền thay đổi và sự chia sẻ trạng thái**, chứ không phải cố loại bỏ mọi phép gán cục bộ.

## 4. Ví dụ xuyên suốt: tính tiền giỏ hàng

Giả sử hệ thống cần tính tổng tiền theo đơn vị xu/đồng nhỏ nhất (`cents`) rồi lưu biên lai. Mỗi mặt hàng có đơn giá và số lượng; mã giảm giá được biểu diễn bằng một tỷ lệ đã được kiểm tra hợp lệ từ `0` đến `100`. Quy tắc ví dụ là **cộng tất cả thành tiền trước, sau đó làm tròn giảm giá một lần trên tổng**. Một hệ thống thực tế cần xác nhận thêm quy tắc thuế, số thập phân và làm tròn theo nghiệp vụ.

### 4.1. Có nhiều lambda nhưng vẫn trộn trạng thái và I/O

```ts
type Item = Readonly<{
  sku: string;
  priceCents: number;
  quantity: number;
}>;

type Cart = Readonly<{
  items: readonly Item[];
  discountPercent: number;
}>;

const auditTrail: string[] = [];

function checkoutTotal(cart: Cart): number {
  let subtotal = 0;

  cart.items.forEach((item) => {
    subtotal += item.priceCents * item.quantity;
    auditTrail.push(`Đã tính ${item.sku}`);
  });

  return Math.round(subtotal * (100 - cart.discountPercent) / 100);
}
```

`checkoutTotal` sử dụng lambda, nhưng ghi vào `auditTrail` ở phạm vi ngoài. Gọi hàm lần hai với giỏ hàng cũ làm thay đổi lịch sử ghi nhận. Hàm vừa tính toán vừa thực hiện một tác dụng phụ; khi kiểm thử phần tính tiền, ta phải để ý đến trạng thái audit.

### 4.2. Tách lõi tính toán thuần khiết khỏi bước ghi dữ liệu

```ts
type Item = Readonly<{
  sku: string;
  priceCents: number;
  quantity: number;
}>;

type Cart = Readonly<{
  items: readonly Item[];
  discountPercent: number;
}>;

type ReceiptLine = Readonly<{
  sku: string;
  amountCents: number;
}>;

type Receipt = Readonly<{
  lines: readonly ReceiptLine[];
  subtotalCents: number;
  finalCents: number;
}>;

// Lõi thuần khiết: không sửa giỏ hàng, không gọi dịch vụ ngoài.
function priceCart(cart: Cart): Receipt {
  const lines = cart.items.map((item): ReceiptLine => ({
    sku: item.sku,
    amountCents: item.priceCents * item.quantity,
  }));

  const subtotalCents = lines.reduce(
    (sum, line) => sum + line.amountCents,
    0,
  );

  return {
    lines,
    subtotalCents,
    finalCents: Math.round(
      subtotalCents * (100 - cart.discountPercent) / 100,
    ),
  };
}

// Vỏ tương tác: phần có tác dụng phụ được thể hiện tường minh.
async function checkout(
  cart: Cart,
  saveReceipt: (receipt: Receipt) => Promise<void>,
): Promise<Receipt> {
  const receipt = priceCart(cart);
  await saveReceipt(receipt);
  return receipt;
}
```

Ở đây:

1. `map` tạo danh sách thành tiền mới từ dữ liệu đầu vào.
2. `reduce` tổng hợp dữ liệu mà không đụng vào biến toàn cục.
3. `priceCart` trả về một `Receipt` hoàn chỉnh và không tự gửi/lưu bất cứ thứ gì.
4. `checkout` phối hợp lưu biên lai qua một phụ thuộc được truyền vào (`saveReceipt`). Chính bước gọi này là tác dụng phụ, có thể thất bại và cần được xử lý ở tầng ứng dụng.

Đây là cấu trúc thường gọi là **functional core, imperative shell**: phần lõi thực hiện các phép biến đổi dễ kiểm chứng, lớp bên ngoài điều phối I/O, thời gian, lưu trữ và giao tiếp hệ thống. Phong cách FP không bắt buộc mọi hàm trong chương trình đều thuần khiết; nó khuyến khích **làm rõ nơi nào có tác dụng phụ và thu nhỏ phạm vi của chúng**.

```text
Đầu vào/API
    |
    v
Kiểm tra và chuẩn hóa dữ liệu   (có thể phát sinh lỗi)
    |
    v
priceCart(cart)                (tính toán thuần khiết)
    |
    v
saveReceipt(receipt)          (I/O: có thể thất bại)
    |
    v
Trả kết quả cho bên gọi
```

Hai lần gọi `priceCart` với đầu vào có cùng giá trị cho cùng nội dung biên lai; nhưng không nên suy ra rằng **hai lần `checkout`** tương đương, vì mỗi lần có thể ghi thêm một bản ghi. Khi thiết kế quy trình thực tế còn cần xử lý trùng lặp thao tác, giao dịch và lỗi mạng.

## 5. Hàm bậc cao và hợp thành: dùng lambda để biểu đạt quy trình

**Hàm bậc cao** nhận hàm như tham số hoặc trả về hàm mới. Nó giúp tách *chính sách biến đổi* khỏi *cơ chế lặp qua dữ liệu*. **Hợp thành hàm** (*function composition*) giúp ghép các phép biến đổi nhỏ thành một luồng có thể đọc từ đầu vào đến đầu ra.

```ts
type User = Readonly<{
  name: string;
  active: boolean;
  points: number;
}>;

const selectActive = (users: readonly User[]): User[] =>
  users.filter((user) => user.active);

const namesByPoints = (users: readonly User[]): string[] =>
  [...users]
    .sort((a, b) => b.points - a.points)
    .map((user) => user.name);

const activeNamesByPoints = (users: readonly User[]): string[] =>
  namesByPoints(selectActive(users));
```

`selectActive` và `namesByPoints` là các bước độc lập, dễ thử nghiệm. Hàm `activeNamesByPoints` biểu đạt cách ghép chúng. Việc sao chép với `[...users]` trước `sort()` tránh thay đổi mảng do bên gọi sở hữu.

Ta còn có thể truyền chính sách như một hàm:

```ts
const keepWhere = <T>(
  items: readonly T[],
  predicate: (item: T) => boolean,
): T[] => items.filter(predicate);

const positive = keepWhere([3, -1, 8], (n) => n > 0); // [3, 8]
```

Điều quyết định không nằm ở toán tử `=>` mà ở việc từng phép biến đổi có **hợp đồng đầu vào/đầu ra rõ ràng**, có giữ nguyên đầu vào không và có thể kết hợp mà không cần biết trạng thái ẩn hay không. Một chuỗi `map().filter().reduce()` chứa log, sửa đối tượng, gọi API hoặc viết vào biến ngoài vẫn có thể khó suy luận.

## 6. Đệ quy và lazy evaluation có vai trò gì?

### Đệ quy: diễn đạt cấu trúc lồng nhau

Trong nhiều ngôn ngữ và tài liệu FP, **đệ quy** là cách tự nhiên để mô tả cấu trúc cây hoặc xử lý một bài toán qua các bài toán con:

```ts
type Tree = Readonly<{
  value: number;
  children: readonly Tree[];
}>;

function sumTree(tree: Tree): number {
  return tree.value + tree.children.reduce(
    (sum, child) => sum + sumTree(child),
    0,
  );
}
```

Hàm không sửa cây; kết quả được cấu thành từ giá trị nút hiện tại và kết quả của các cây con. Dù vậy, **đệ quy không phải dấu hiệu bắt buộc của FP**. Với danh sách tuyến tính, `map`, `reduce` hoặc vòng lặp cục bộ cũng có thể phù hợp. Đệ quy quá sâu trên JavaScript có thể gây tràn ngăn xếp nếu không có kỹ thuật thay thế thích hợp.

### Lazy evaluation: hoãn tính toán đến khi cần

**Lazy evaluation** là chiến lược chỉ tính một giá trị khi có nhu cầu sử dụng. Chẳng hạn, `Generator` trong JavaScript cho phép sinh tuần tự:

```ts
function* numbersFrom(start: number): Generator<number> {
  let current = start;
  while (true) {
    yield current;
    current += 1;
  }
}

const iterator = numbersFrom(10);
iterator.next().value; // 10
iterator.next().value; // 11
```

Ở đây không cần tạo sẵn một mảng vô hạn. Tuy nhiên, `Array.prototype.map()` trong JavaScript thực thi **ngay** trên các phần tử của mảng; nó không trở thành lazy chỉ vì callback là lambda. Tương tự, generator mang trạng thái tiến trình lặp và có thể chứa tác dụng phụ: dùng generator không tự động làm logic thuần khiết. Lựa chọn eager/lazy tùy bài toán, kích thước dữ liệu và khả năng gỡ lỗi.

## 7. Functor và Monad: đặt đúng mức độ trừu tượng

Khi quen với việc kết hợp các hàm, ta có thể gặp hai khái niệm phổ biến trong tài liệu FP:

- **Functor** (trong ngữ cảnh lập trình): một cấu trúc có phép `map` để áp dụng hàm lên giá trị nằm bên trong, đồng thời giữ hình dạng ngữ cảnh. Ví dụ, `Array.map` ánh xạ các phần tử; `Option.map` ánh xạ giá trị nếu giá trị tồn tại.
- **Monad**: một cấu trúc có cách ghép những phép tính **trả về cùng loại ngữ cảnh** mà không sinh ra nhiều lớp bọc lồng nhau. Trong nhiều API, thao tác này có tên `flatMap`, `chain` hoặc `bind`. Việc tuân theo các quy luật kết hợp là một phần quan trọng của khái niệm toán học, không chỉ việc có phương thức mang đúng tên.

Ví dụ tối giản với kiểu dữ liệu tùy chọn `Option<T>`:

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const mapOption = <A, B>(
  option: Option<A>,
  transform: (value: A) => B,
): Option<B> =>
  option.kind === "some"
    ? { kind: "some", value: transform(option.value) }
    : { kind: "none" };

const flatMapOption = <A, B>(
  option: Option<A>,
  transform: (value: A) => Option<B>,
): Option<B> =>
  option.kind === "some" ? transform(option.value) : { kind: "none" };

const parsePositive = (raw: string): Option<number> => {
  const value = Number(raw);
  return Number.isFinite(value) && value > 0
    ? { kind: "some", value }
    : { kind: "none" };
};

const raw: Option<string> = { kind: "some", value: "42" };
const result = flatMapOption(raw, parsePositive);
// { kind: "some", value: 42 }
```

Vì `parsePositive` đã trả về `Option<number>`, gọi `mapOption(raw, parsePositive)` sẽ cho kiểu `Option<Option<number>>`. `flatMapOption` ghép hai bước để nhận `Option<number>` và tự lan truyền trường hợp `none`. Cách này hữu ích khi xử lý chuỗi bước có thể thiếu giá trị hoặc thất bại.

**Không cần bắt đầu học FP bằng Monad.** Nên nắm pure function, bất biến, hàm bậc cao và hợp thành trước. Functor/Monad giúp đặt tên cho các mẫu ghép hàm có quy luật; chúng không thay thế yêu cầu hiểu tác dụng phụ hay quy tắc nghiệp vụ.

## 8. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Có lambda tức là viết FP.” | Lambda chỉ là một cách khai báo hàm; lambda có thể sửa trạng thái, gọi mạng, ghi log. |
| “Dùng `map/filter/reduce` là code đã thuần.” | Phải xem callback có phụ thuộc biến thay đổi, làm biến đổi đối tượng hay tạo I/O không. |
| “Không dùng `let` thì chắc chắn bất biến.” | Đối tượng khai báo bằng `const` vẫn có thể bị thay đổi thuộc tính hoặc phần tử. |
| “FP cấm I/O.” | Ứng dụng cần I/O; FP hướng tới biểu diễn và kiểm soát I/O bằng những ranh giới rõ ràng. |
| “Đệ quy luôn tốt hơn vòng lặp.” | Đệ quy phù hợp với một số cấu trúc; hiệu năng và độ sâu ngăn xếp vẫn cần cân nhắc. |
| “Lazy luôn nhanh hơn.” | Lazy có thể tiết kiệm công tính không cần thiết, nhưng tăng chi phí điều phối và làm hành vi đánh giá khó nhìn thấy hơn. |
| “Chỉ cần chuyển toàn bộ code sang arrow function.” | Việc đổi cú pháp không khắc phục trạng thái ẩn, chia sẻ đối tượng hay luồng tác dụng phụ. |

Một trường hợp dễ nhầm khác là **closure**. Lambda có thể giữ tham chiếu tới biến ở phạm vi bao ngoài:

```ts
let rate = 0.1;
const tax = (base: number) => base * rate;

tax(100); // 10
rate = 0.2;
tax(100); // 20
```

Closure là công cụ hữu ích; vấn đề ở đây là **biến được giữ có thể thay đổi**. Nếu muốn xác định rõ phụ thuộc, có thể truyền `rate` dưới dạng tham số hoặc tạo một hàm với một tỷ lệ được cố định và không bị sửa sau đó.

## 9. Khi nào áp dụng phong cách hàm, khi nào kết hợp?

Phong cách hàm thường mang lại lợi ích rõ ràng cho các phép chuyển đổi dữ liệu, tính giá, kiểm tra quy tắc, xử lý trạng thái, tổng hợp báo cáo, biến đổi AST/cây và logic nghiệp vụ cần kiểm thử nhiều biến thể. Pure function dễ kiểm thử với bảng đầu vào–đầu ra; dữ liệu bất biến giúp hạn chế lỗi do chia sẻ trạng thái; hợp thành giúp tái sử dụng các bước độc lập.

Đổi lại, việc tạo nhiều bản sao có thể tốn bộ nhớ; pipeline nhiều tầng có thể tạo dữ liệu trung gian; các kiểu trừu tượng quá tổng quát dễ khiến đội ngũ khó đọc và gỡ lỗi. Những phần phụ thuộc I/O, tác vụ hiệu năng cao hoặc tương tác với API vốn có trạng thái thường cần lối viết kết hợp. Một số thuật toán thao tác tại chỗ có thể là lựa chọn hợp lý khi được **đóng gói sau một giao diện rõ ràng** và không làm rò rỉ trạng thái bất ngờ.

Một cách áp dụng thực dụng là:

1. **Chỉ rõ đầu vào và đầu ra** của phép tính; truyền vào các phụ thuộc có thể thay đổi như thời gian, cấu hình và tỷ giá.
2. **Tách quy tắc nghiệp vụ ra khỏi I/O**: đọc dữ liệu trước, tính toán bằng hàm thuần khiết, rồi ghi hoặc gọi dịch vụ ở ranh giới.
3. **Ưu tiên bất biến tại các điểm chia sẻ dữ liệu**; tránh sửa đầu vào được bên gọi sở hữu.
4. **Dùng `map`, `filter`, `reduce` và hợp thành khi chúng làm ý định rõ hơn**; không ép các thao tác đơn giản vào pipeline dài khó theo dõi.
5. **Đo đạc khi hiệu năng là yêu cầu thực tế**, đặc biệt với danh sách lớn, cấu trúc lồng sâu và số lần cấp phát bộ nhớ.

## 10. Tự kiểm tra bằng một đoạn code

Hãy xem ví dụ sau:

```ts
const records = [{ score: 4 }, { score: 7 }];
let multiplier = 2;

const result = records.map((record) => {
  record.score *= multiplier;
  return record.score;
});
```

Hãy tự trả lời: (a) đoạn này có dùng lambda không; (b) callback có thuần khiết không; (c) gọi lại với cùng mảng có cho cùng kết quả không; (d) sửa thế nào để thuận tiện suy luận hơn?

**Gợi ý đáp án:** (a) có; (b) không, vì thay đổi `record.score` và đọc `multiplier` có thể thay đổi; (c) không bảo đảm, vì mảng chứa các đối tượng đã bị sửa sau lần chạy trước; (d) biểu diễn hệ số như tham số và trả về mảng mới, giữ nguyên từng đối tượng đầu vào:

```ts
type RecordScore = Readonly<{ score: number }>;

const scaleScores = (
  records: readonly RecordScore[],
  multiplier: number,
): number[] => records.map((record) => record.score * multiplier);

scaleScores([{ score: 4 }, { score: 7 }], 2); // [8, 14]
```

Khi đọc một đoạn code có lambda, đừng dừng ở hình thức. Hãy hỏi **dữ liệu đi vào từ đâu, kết quả đi ra đâu, trạng thái nào bị thay đổi, tác dụng phụ xảy ra ở đâu, và có thể thay phép tính bằng kết quả của nó hay không**. Chính cách đặt câu hỏi và thiết kế theo các câu trả lời đó mới thể hiện tư duy lập trình hàm.
