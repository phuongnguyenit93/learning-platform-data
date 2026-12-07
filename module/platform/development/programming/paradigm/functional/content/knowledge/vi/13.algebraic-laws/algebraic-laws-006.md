# Phép toán không giao hoán và sự cần thiết giữ thứ tự

## 1. Vì sao thứ tự là một phần của ý nghĩa chương trình?

Trong **Functional Programming (lập trình hàm)**, chúng ta thường viết chương trình bằng cách **hợp thành các phép biến đổi thuần** thay vì thay đổi trực tiếp trạng thái dùng chung. Điều đó giúp suy luận về đầu vào, đầu ra và tác dụng phụ, nhưng **không có nghĩa các phép biến đổi được phép đổi chỗ tùy ý**.

Ví dụ, với số `5`, hai thao tác “cộng 10” và “nhân 2” tạo ra hai kết quả khác nhau tùy thứ tự:

```text
Cộng 10 rồi nhân 2:    (5 + 10) × 2 = 30
Nhân 2 rồi cộng 10:    (5 × 2) + 10 = 20
```

Mỗi thao tác riêng lẻ đều có thể là một **pure function**. Sự khác nhau vẫn tồn tại vì **thứ tự hợp thành mang thông tin**. Đây là vấn đề đại số và ngữ nghĩa, không nhất thiết liên quan tới lỗi lập trình hoặc tác dụng phụ.

Bài này thuộc chương **Đại số và quy luật**, tập trung giải thích tính **không giao hoán**, phân biệt với tính **kết hợp**, và chỉ ra khi nào phải giữ thứ tự trong `reduce`, hợp thành hàm, biến đổi dữ liệu, xử lý sự kiện, lập trình bất đồng bộ và tối ưu hóa. Những khái niệm nền như dữ liệu bất biến, đệ quy, lazy evaluation, Functor và Monad được liên hệ khi chúng giúp làm rõ tính đúng đắn của một phép biến đổi.

Sau bài học, bạn cần giải thích được:

1. Tại sao `a ⋆ b` có thể khác `b ⋆ a`, dù `⋆` là một phép toán thuần.
2. Tại sao có thể **đổi cách đặt ngoặc** trong một phép toán kết hợp, nhưng vẫn **không được tráo thứ tự phần tử** nếu phép toán không giao hoán.
3. Tại sao một pipeline các hàm thuần có thể đổi kết quả khi đổi thứ tự.
4. Điều kiện nào cho phép tái sắp xếp, gom lô hoặc chạy song song mà vẫn giữ đúng hợp đồng.
5. Cách biểu diễn và kiểm tra thứ tự khi thiết kế ứng dụng thực tế.

## 2. Phân biệt giao hoán, kết hợp và phần tử đơn vị

### 2.1. Tính giao hoán (commutativity)

Một phép toán nhị phân `⋆` trên tập giá trị `S` có tính **giao hoán** khi, với mọi `a, b ∈ S`:

```text
a ⋆ b = b ⋆ a
```

Các ví dụ toán học:

```text
5 + 8 = 8 + 5
4 × 7 = 7 × 4

"ab" ++ "cd" = "abcd"
"cd" ++ "ab" = "cdab"
```

Ký hiệu `++` ở đây là phép **ghép chuỗi**. Nó **không giao hoán**, bởi vì đảo thứ tự phần tử tạo chuỗi khác.

Cũng vậy, phép trừ không giao hoán:

```text
10 - 3 = 7
3 - 10 = -7
```

Khi một phép toán không giao hoán, thay `a ⋆ b` bằng `b ⋆ a` là **một thay đổi có thể làm sai ý nghĩa**, trừ khi có điều kiện riêng bảo đảm hai phía bằng nhau trong trường hợp đang xét.

### 2.2. Tính kết hợp (associativity) không đồng nghĩa giao hoán

Một phép toán có tính **kết hợp** khi:

```text
(a ⋆ b) ⋆ c = a ⋆ (b ⋆ c)
```

Tính kết hợp cho phép **đổi cách đặt ngoặc** mà **giữ nguyên thứ tự** `a, b, c`. Nó không cho phép biến `a, b, c` thành `b, a, c`.

Ghép chuỗi minh họa điều đó rất rõ:

```text
("A" ++ "B") ++ "C" = "ABC"
"A" ++ ("B" ++ "C") = "ABC"

"B" ++ "A" ++ "C" = "BAC"   // Đã đổi thứ tự.
```

Ghép chuỗi **kết hợp nhưng không giao hoán**. Tương tự, nối danh sách và hợp thành hàm (xét bình đẳng theo hành vi của hàm thuần) cũng thường kết hợp nhưng không giao hoán.

Phép trừ không có tính kết hợp:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Cần phân biệt ba hành động:

| Hành động | Ví dụ | Cần quy luật nào? |
| --- | --- | --- |
| Đổi vị trí hai toán hạng | `a ⋆ b` thành `b ⋆ a` | Giao hoán |
| Đổi cách nhóm nhưng giữ thứ tự | `(a ⋆ b) ⋆ c` thành `a ⋆ (b ⋆ c)` | Kết hợp |
| Thay một nhóm bằng kết quả tóm tắt rồi ghép các nhóm | `fold(A ++ B)` bằng `fold(A) ⋆ fold(B)` | Kết hợp, phần tử đơn vị, cùng phép gộp phù hợp và giữ thứ tự nhóm |

**Chú ý với số thực:** Phép cộng số thực lý tưởng có tính kết hợp, nhưng phép cộng `number` dấu phẩy động trong JavaScript có thể bị ảnh hưởng bởi sai số làm tròn khi đổi cách đặt ngoặc. Tối ưu hóa số học thực tế phải xét mô hình số, tràn số, `NaN`, `Infinity` và yêu cầu chính xác; không được áp quy luật trên số thực toán học một cách mù quáng cho mọi biểu thức máy tính.

### 2.3. Phần tử đơn vị và monoid

Giá trị `e` là **phần tử đơn vị** của `⋆` nếu:

```text
e ⋆ a = a
a ⋆ e = a
```

Khi một phép toán **kết hợp** và có **phần tử đơn vị**, ta có cấu trúc đại số gọi là **monoid**. Monoid **không bắt buộc giao hoán**.

| Cấu trúc | Phép toán | Đơn vị | Kết hợp? | Giao hoán? |
| --- | --- | --- | --- | --- |
| Các số nguyên toán học | Cộng | `0` | Có | Có |
| Chuỗi | Nối chuỗi | `""` | Có | Không |
| Danh sách | Nối danh sách | `[]` | Có | Không |
| Các tập hợp | Hợp tập hợp | Tập rỗng | Có | Có |
| Các hàm cùng kiểu `A → A` | Hợp thành | Hàm đồng nhất | Có | Không, nói chung |
| Các số nguyên | Trừ | Không có đơn vị hai phía phù hợp | Không | Không |

*Bảng nói về cấu trúc toán học thích hợp.* Với phép tính số máy, phải kiểm tra lại các giả định về phạm vi giá trị và làm tròn.

Một **monoid không giao hoán** vẫn rất hữu ích: nó cho phép gộp từng phần hoặc thay đổi dấu ngoặc, miễn là không đảo trật tự các phần tử.

## 3. Ví dụ đầu tiên: ghép chuỗi bằng `reduce`

Hãy xem danh sách các bước xử lý theo đúng thứ tự xuất hiện:

```ts
const stages = ["validate", "price", "charge"] as const;

const pipelineName = stages.reduce(
  (text, stage) => text === "" ? stage : text + " -> " + stage,
  "",
);

// "validate -> price -> charge"
```

Nếu đảo danh sách:

```ts
const reversed = [...stages].reverse();

const reversedName = reversed.reduce(
  (text, stage) => text === "" ? stage : text + " -> " + stage,
  "",
);

// "charge -> price -> validate"
```

Ta vẫn dùng cùng một phép gấp, cùng giá trị khởi tạo và cùng callback; **chỉ đổi trật tự đầu vào** đã tạo kết quả khác.

### 3.1. Gấp trái và gấp phải không tự động tương đương

Trong TypeScript/JavaScript, `reduce` duyệt từ trái sang phải còn `reduceRight` duyệt từ phải sang trái. Nếu dùng một phép nối chuỗi với cùng cách ghép `acc + item`, hướng duyệt làm khác thứ tự:

```ts
const letters = ["A", "B", "C"];

const left = letters.reduce((acc, item) => acc + item, "");
// "ABC"

const fromRight = letters.reduceRight((acc, item) => acc + item, "");
// "CBA"
```

Tuy nhiên, có thể dùng `reduceRight` để tạo lại thứ tự ban đầu bằng cách đổi vị trí toán hạng trong callback:

```ts
const sameOrder = letters.reduceRight(
  (acc, item) => item + acc,
  "",
);
// "ABC"
```

Do đó, đừng kết luận máy móc rằng `reduceRight` luôn cho kết quả khác `reduce`. Cần xét **hướng duyệt**, **thứ tự toán hạng trong hàm tích lũy**, **seed** và **tính chất đại số** của phép toán.

### 3.2. Seed là một phần của hợp đồng

Với ghép chuỗi, `""` là phần tử đơn vị tự nhiên. Với danh sách, `[]` là phần tử đơn vị của phép nối. Dùng seed tùy ý sẽ làm thay đổi kết quả:

```ts
const labels = ["A", "B"];

const withPrefix = labels.reduce(
  (acc, value) => acc + value,
  "PREFIX:",
);
// "PREFIX:AB"
```

Đây không còn là phép gấp danh sách thành phép nối “thuần” với phần tử đơn vị, vì seed đã chứa dữ liệu nghiệp vụ. Việc thay đổi cách chia nhóm có thể vẫn hợp lệ theo một lập luận cụ thể, nhưng không nên mặc nhiên coi `"PREFIX:"` như đơn vị trung lập.

## 4. Hợp thành hàm: kết hợp nhưng thường không giao hoán

Một trong những ví dụ quan trọng nhất của phép toán không giao hoán trong Functional Programming là **function composition** (hợp thành hàm).

Với `f: A → B` và `g: B → C`, hợp thành `g ∘ f` là hàm nhận `x` rồi tính `g(f(x))`. Ký hiệu được đọc từ phải sang trái:

```text
(g ∘ f)(x) = g(f(x))
```

Khi cả hai có cùng kiểu đầu vào và đầu ra để đảo được, ta vẫn thường có:

```text
g ∘ f ≠ f ∘ g
```

### 4.1. Hai hàm thuần, hai kết quả khác nhau

```ts
type Transform = (n: number) => number;

const addTen: Transform = (n) => n + 10;
const double: Transform = (n) => n * 2;

const compose = (
  outer: Transform,
  inner: Transform,
): Transform => (value) => outer(inner(value));

const addThenDouble = compose(double, addTen);
const doubleThenAdd = compose(addTen, double);

addThenDouble(5); // 30
doubleThenAdd(5); // 20
```

Cả hai hàm thành phần đều thuần, không dùng biến toàn cục và không tác dụng phụ. Việc đảo thứ tự vẫn thay đổi đầu ra. Do đó, **purity không kéo theo commutativity**.

### 4.2. Vì sao hợp thành hàm có tính kết hợp?

Với các hàm có kiểu ghép được, và khi ta xét tương đương ngoại diên của các hàm thuần:

```text
(h ∘ g) ∘ f
= λx. h(g(f(x)))
= h ∘ (g ∘ f)
```

Nghĩa là đặt ngoặc ở đâu không làm thay đổi thứ tự **f trước, g sau, h cuối**. Đây là cơ sở để tổ chức pipeline thành những đoạn nhỏ rồi ghép lại.

Hàm đồng nhất đóng vai trò phần tử đơn vị:

```ts
const identity: Transform = (n) => n;

compose(identity, addTen)(5); // 15
compose(addTen, identity)(5); // 15
```

Với các hàm thuần cùng kiểu `A → A`, phép hợp thành và hàm đồng nhất tạo thành một monoid theo **tương đương ngoại diên**. Trong JavaScript, các wrapper mới tạo có thể khác **identity của object function** dù cho cùng kết quả khi gọi; vì vậy tính kết hợp ở đây là phát biểu về **hành vi áp dụng hàm**, không phải kết quả của `Object.is`.

### 4.3. Thứ tự trong reducer hợp thành hàm

Một mảng các phép biến đổi có thể được gấp thành một hàm:

```ts
const transforms: ReadonlyArray<Transform> = [
  addTen,
  double,
];

const applyLeftToRight = transforms.reduce<Transform>(
  (combined, next) => (value) => next(combined(value)),
  identity,
);

applyLeftToRight(5); // (5 + 10) * 2 = 30
```

Accumulator ở đây là **một hàm**, không phải một con số. `next(combined(value))` đảm bảo phép biến đổi tiếp theo chạy sau các phép biến đổi đã tích lũy.

Nếu đổi thành `combined(next(value))`, ta đảo thứ tự **áp dụng**. Hai phiên bản có thể cùng biên dịch và cùng đúng kiểu nhưng mang ngữ nghĩa khác nhau. Đây là lý do cần đặt tên rõ ý nghĩa: `applyLeftToRight`, `composeRightToLeft`, hoặc ghi mô tả kiểu thứ tự thực hiện.

## 5. Phép biến đổi dữ liệu: đổi thứ tự `map` và `filter` cần chứng minh

Người học thường thấy pipeline gồm `map`, `filter`, `reduce` và muốn đổi chỗ các bước để tối ưu. Có thể làm như vậy **chỉ khi bảo toàn điều kiện và kiểu**.

Giả sử các đơn hàng có trạng thái và số tiền:

```ts
type Order = Readonly<{
  id: string;
  status: "paid" | "pending";
  amountVnd: number;
}>;

const orders: ReadonlyArray<Order> = [
  { id: "A", status: "paid",    amountVnd: 100_000 },
  { id: "B", status: "pending", amountVnd: 200_000 },
  { id: "C", status: "paid",    amountVnd: 50_000 },
];
```

Muốn lấy **số tiền của các đơn đã thanh toán**, ta có thể viết:

```ts
const paidAmounts = orders
  .filter((order) => order.status === "paid")
  .map((order) => order.amountVnd);

// [100000, 50000]
```

Có thể đổi thành `map` trước rồi `filter` sau **không**? Sau bước `map` ở trên, dữ liệu chỉ còn `number`; thông tin `status` đã mất. Đoạn mã sau không còn diễn tả cùng bài toán:

```ts
const wrong = orders
  .map((order) => order.amountVnd)
  .filter((amountVnd) => amountVnd > 0);

// [100000, 200000, 50000] — không lọc theo trạng thái thanh toán.
```

Muốn đổi thứ tự, cần **một phép biến đổi khác có giữ đủ thông tin** hoặc biến đổi vị từ lọc sao cho ý nghĩa vẫn giữ nguyên. Trong tổng quát, `filter(p).map(f)` không hoán đổi tự do với `map(f).filter(q)` nếu chưa chứng minh `q(f(x)) = p(x)` cho mọi `x` liên quan và các bước là thuần, xác định, không ném lỗi ngoài dự kiến.

### 5.1. Đổi thứ tự hai lần `map`

Hai phép `map` có thể **hợp thành theo thứ tự cố định**, nhưng không nhất thiết tráo được:

```ts
const prices = [5, 10];

const a = prices.map(addTen).map(double);
// [30, 40]

const b = prices.map(double).map(addTen);
// [20, 30]
```

Luật Functor cho mảng nói rằng:

```text
xs.map(f).map(g) = xs.map(x => g(f(x)))
```

khi xét kết quả của các hàm thuần. Đây là **luật hợp thành**, không phải luật giao hoán:

```text
xs.map(f).map(g)  ≠  xs.map(g).map(f)
                    trong trường hợp tổng quát
```

Tương tự, khi dùng `flatMap` để nối các phép biến đổi trong ngữ cảnh danh sách, thứ tự các bước có thể ảnh hưởng cả **giá trị** lẫn **thứ tự phần tử** của danh sách kết quả. Monad laws là các quy luật về cách **kết hợp và dùng đơn vị**, không tuyên bố mọi bước xử lý có thể đổi chỗ.

### 5.2. Một ví dụ mà thứ tự có thể được đổi

Có những phép toán **cụ thể** giao hoán trong một phạm vi. Chẳng hạn, với số nguyên toán học:

```text
(x + 3) + 7 = (x + 7) + 3
```

Hai phép “cộng hằng số” có thể hoán đổi trên cùng miền số nguyên không tràn. Đây là kết luận sau khi chứng minh:

```text
add3(add7(x)) = x + 7 + 3
add7(add3(x)) = x + 3 + 7
```

Không nên mở rộng kết luận ấy sang phép “cộng hằng số” và “nhân hằng số”, phép có làm tròn, hoặc các thao tác có lỗi/trạng thái phụ. **Được phép đổi thứ tự ở một cặp phép biến đổi không suy ra mọi phép biến đổi cùng thư viện đều đổi chỗ được.**

## 6. Phép tính có làm tròn: đúng toán học chưa chắc đúng nghiệp vụ

Trong hệ thống báo giá, hóa đơn hay tồn kho, thứ tự có thể làm khác kết quả ngay cả khi các bước trông đơn giản.

Giả sử giá gốc `101 VND`, giảm `10%` và sau giảm giá phải làm tròn xuống số nguyên VND. Ta định nghĩa:

```ts
const discountTenPercent = (amountVnd: number): number =>
  amountVnd * 0.9;

const floorVnd = (amountVnd: number): number =>
  Math.floor(amountVnd);

const discountThenRound = (price: number) =>
  floorVnd(discountTenPercent(price));

const roundThenDiscount = (price: number) =>
  discountTenPercent(floorVnd(price));

discountThenRound(101); // 90
roundThenDiscount(101); // 90.9
```

Bên thứ nhất trả **giá tiền nguyên VND**, bên thứ hai vẫn còn phần thập phân nên chưa phù hợp với hợp đồng ấy. Nếu tiếp tục làm tròn ở bước sau, một số đầu vào có thể cho cùng giá trị cuối cùng, nhưng **trạng thái trung gian, kiểu số và nơi làm tròn** vẫn khác. Không được tự di chuyển `floor` qua một hàm tính toán bất kỳ.

Ví dụ rõ khác biệt về kết quả với chính hai hàm `Math.floor` và phép nhân `1.1`:

```ts
const increaseTenPercent = (x: number) => x * 1.1;

Math.floor(increaseTenPercent(10.5)); // 11
increaseTenPercent(Math.floor(10.5)); // 11 (cùng giá trị ở đây)

Math.floor(increaseTenPercent(11.5)); // 12
increaseTenPercent(Math.floor(11.5)); // 12.100000000000001 (gần 12.1)
```

Từ góc độ chính sách, **phí vận chuyển tính trước hay sau giảm giá**, **áp mã giảm giá trước hay sau thuế**, và **làm tròn theo dòng hàng hay theo cả đơn** đều phải được đặc tả riêng. Các phép biến đổi nghiệp vụ không giao hoán nói chung; kết quả phải tuân theo chính sách, quy định và hợp đồng dữ liệu của hệ thống.

Với tiền thật, ví dụ dùng số nguyên đơn vị nhỏ nhất, kiểm tra phạm vi số nguyên an toàn hoặc chọn kiểu số thập phân chính xác theo yêu cầu; các số thực trong ví dụ trên chỉ để minh họa **đổi thứ tự làm thay đổi ngữ nghĩa**.

## 7. Thứ tự nghiệp vụ: một kết quả cuối có thể che khuất lỗi giữa đường

Một tình huống quan trọng hơn tổng số cuối là **kiểm tra điều kiện trước khi cập nhật**. Giả sử ví điện tử có `50.000 VND` và không được âm số dư. Có hai thao tác:

- Rút `70.000 VND`.
- Nạp `100.000 VND`.

Nếu **rút trước, nạp sau**, yêu cầu rút phải bị từ chối. Nếu **nạp trước, rút sau**, cả hai thao tác đều hợp lệ và số dư cuối là `80.000 VND`.

Phép cộng tiền trên số nguyên có thể giao hoán, nhưng **thao tác có điều kiện kiểm tra** không giao hoán. Ta cần xem toàn bộ hàm chuyển trạng thái, không chỉ nhìn vào phép cộng trừ.

### 7.1. Biểu diễn các thao tác bằng giá trị bất biến

```ts
type WalletOperation =
  | Readonly<{ kind: "deposit"; amountVnd: number }>
  | Readonly<{ kind: "withdraw"; amountVnd: number }>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: string }>;

function applyWalletOperation(
  balanceVnd: number,
  operation: WalletOperation,
): Result<number> {
  if (
    !Number.isSafeInteger(balanceVnd) ||
    balanceVnd < 0 ||
    !Number.isSafeInteger(operation.amountVnd) ||
    operation.amountVnd < 0
  ) {
    return { ok: false, error: "Số dư hoặc số tiền không hợp lệ" };
  }

  if (operation.kind === "deposit") {
    const next = balanceVnd + operation.amountVnd;

    if (!Number.isSafeInteger(next)) {
      return { ok: false, error: "Vượt phạm vi số nguyên an toàn" };
    }
    return { ok: true, value: next };
  }

  if (operation.amountVnd > balanceVnd) {
    return { ok: false, error: "Không đủ số dư" };
  }

  return { ok: true, value: balanceVnd - operation.amountVnd };
}
```

Hàm `applyWalletOperation` là **hàm thuần**: với cùng `balanceVnd` và `operation`, nó trả cùng một `Result` và không sửa dữ liệu bên ngoài. Việc kiểm tra điều kiện được viết minh bạch thành nhánh thành công hoặc lỗi.

### 7.2. Gấp theo thứ tự đã định

```ts
function runWalletOperations(
  initialBalanceVnd: number,
  operations: ReadonlyArray<WalletOperation>,
): Result<number> {
  return operations.reduce<Result<number>>(
    (result, operation) => {
      if (!result.ok) return result;
      return applyWalletOperation(result.value, operation);
    },
    Number.isSafeInteger(initialBalanceVnd) && initialBalanceVnd >= 0
      ? { ok: true, value: initialBalanceVnd }
      : { ok: false, error: "Số dư ban đầu không hợp lệ" },
  );
}

const withdraw: WalletOperation = {
  kind: "withdraw",
  amountVnd: 70_000,
};

const deposit: WalletOperation = {
  kind: "deposit",
  amountVnd: 100_000,
};

runWalletOperations(50_000, [withdraw, deposit]);
// { ok: false, error: "Không đủ số dư" }

runWalletOperations(50_000, [deposit, withdraw]);
// { ok: true, value: 80000 }
```

Reducer này **dừng việc thay đổi trạng thái tính toán khi gặp lỗi** bằng cách mang `Result` lỗi qua các phần tử còn lại; `Array.reduce` vẫn gọi callback trên các phần tử đó. Đó là một khác biệt quan trọng giữa **bỏ qua các bước sau lỗi** và **dừng vòng lặp thực thi**. Nếu nguồn rất lớn và cần dừng duyệt ngay, `for...of` có thể diễn đạt điều đó rõ hơn.

Trong hệ thống thật, thao tác thanh toán và ghi sổ còn cần khóa chống lặp, xác thực, tính nhất quán giao dịch và bảo vệ khi xử lý đồng thời. Bài này chỉ tập trung vào **mô hình quyết định thuần**: chứng minh thứ tự được truyền vào `runWalletOperations` là một phần của hợp đồng nghiệp vụ.

### 7.3. Một lưu ý về lỗi và kết hợp

Nếu chỉ xét phép cộng các thay đổi đã được chấp nhận, một người có thể đề xuất “cộng tất cả rồi kiểm tra số dư cuối”. Cách đó có thể bỏ qua việc **số dư âm ở một bước trung gian**, vi phạm quy tắc không được rút quá số tiền đang có.

Bất biến phải được kiểm tra **sau mỗi thao tác cần kiểm soát**, chứ không chỉ trên tổng cuối. Điều này giải thích vì sao một phép toán có vẻ giao hoán ở cấp số học có thể không giao hoán khi được nâng thành phép cập nhật có tiền điều kiện, lỗi và thứ tự.

## 8. Tính kết hợp cho phép chia lô, không cho phép đảo thứ tự

Phép nối chuỗi và hợp thành hàm cho phép nhóm lại theo nhiều cách vì chúng **kết hợp**. Ta có thể tận dụng tính chất đó khi xử lý dữ liệu theo lô mà vẫn giữ thứ tự ban đầu.

### 8.1. Nối các phần tử của hai lô

Giả sử có dãy các nhãn:

```ts
const firstBatch = ["validate", "price"];
const secondBatch = ["charge", "receipt"];

const firstText = firstBatch.join(" -> ");
const secondText = secondBatch.join(" -> ");

const all = [...firstBatch, ...secondBatch].join(" -> ");
// "validate -> price -> charge -> receipt"
```

Ta có thể lưu từng phần như mảng rồi nối chúng theo thứ tự:

```ts
const merged = firstBatch.concat(secondBatch);
// ["validate", "price", "charge", "receipt"]

const reversedBatches = secondBatch.concat(firstBatch);
// ["charge", "receipt", "validate", "price"]
```

`concat` kết hợp: `(A.concat(B)).concat(C)` có cùng dãy phần tử với `A.concat(B.concat(C))`. Nhưng `A.concat(B)` thường **khác** `B.concat(A)`. Việc tách lô để tăng hiệu năng không cho phép tự ý gộp lô theo thứ tự hoàn thành nếu thứ tự dữ liệu mang ý nghĩa.

### 8.2. Gộp các hàm chuyển đổi từng phần

Nếu mỗi lô biểu diễn một chuỗi biến đổi trạng thái thuần, ta có thể tóm tắt lô thành **một hàm** rồi hợp thành theo thứ tự lô:

```ts
type Transition = (n: number) => number;

const add3: Transition = (n) => n + 3;
const times2: Transition = (n) => n * 2;
const minus4: Transition = (n) => n - 4;

function combineInOrder(
  first: Transition,
  second: Transition,
): Transition {
  return (state) => second(first(state));
}

const firstBatchTransform = combineInOrder(add3, times2);
const finalTransform = combineInOrder(firstBatchTransform, minus4);

finalTransform(5); // (5 + 3) * 2 - 4 = 12

const wrongOrder = combineInOrder(minus4, firstBatchTransform);
wrongOrder(5); // ((5 - 4) + 3) * 2 = 8
```

Ở đây `combineInOrder` **kết hợp theo hành vi của các hàm thuần**, nhưng không giao hoán. Nó có thể giữ đúng thứ tự các sự kiện trong mô hình event sourcing hoặc các pipeline chuyển trạng thái khi mỗi bước là hàm tổng quát, có kiểu tương thích và không có tác dụng phụ quan sát bên ngoài.

Điều này **không** nói rằng bất kỳ xử lý bất đồng bộ nào cũng có thể chia lô một cách an toàn. Nếu kết quả lô phụ thuộc vào số dư đầu, lỗi ở từng bước, I/O hoặc các ràng buộc bên ngoài, cần giữ đủ thông tin để hợp nhất đúng hoặc không chia lô.

## 9. Xử lý song song: “kết hợp” không có nghĩa “gộp tùy ý”

Trong xử lý song song, một phép gộp có tính kết hợp giúp ta thay đổi **cây tính toán** mà không nhất thiết làm đổi kết quả:

```text
Các phần tử giữ thứ tự nguồn:  A, B, C, D

Gom theo cặp:
    (A ⋆ B) ⋆ (C ⋆ D)

Gom theo cây khác:
    A ⋆ (B ⋆ (C ⋆ D))

Nếu ⋆ kết hợp, hai cách cho cùng kết quả.
```

Nhưng với phép toán **không giao hoán**, biểu thức sau có thể sai:

```text
(B ⋆ A) ⋆ (C ⋆ D)  // Đã tráo vị trí A và B.
```

Vì vậy, nếu dữ liệu được chia thành các lô **có thứ tự**, việc kết quả các lô đến ngẫu nhiên không được tự động quyết định **thứ tự gộp**.

### 9.1. Promise.all bảo toàn thứ tự kết quả, không bảo toàn thứ tự hiệu ứng

JavaScript có một điểm cần phân biệt:

```ts
const urls = ["/a", "/b", "/c"];

const results = await Promise.all(
  urls.map((url) => fetch(url)),
);

// results[0] ứng với "/a"; results[1] ứng với "/b"; ...
```

`Promise.all` trả một mảng kết quả **theo thứ tự các Promise đầu vào**, kể cả khi từng Promise hoàn thành theo thứ tự khác. Tuy nhiên, các request có thể được khởi động và xử lý đồng thời. Do đó, `Promise.all` **không bảo đảm thứ tự tác dụng phụ tại máy chủ**, thứ tự ghi dữ liệu hoặc thời điểm giao dịch hoàn tất.

Các hoạt động như **đọc các trang độc lập** có thể chạy song song nếu hợp đồng cho phép. Những hoạt động như **trừ tồn kho rồi xác nhận đơn**, **ghi sự kiện theo phiên bản**, **trừ tiền rồi hoàn tiền** hoặc **phát lệnh phụ thuộc vào kết quả bước trước** thường cần ràng buộc thứ tự, giao dịch hoặc cơ chế đồng bộ thích hợp.

### 9.2. Phụ thuộc dữ liệu tạo ràng buộc thứ tự

Ví dụ, `validate` kiểm tra đầu vào trước `charge` là một phụ thuộc nghiệp vụ. Ngay cả nếu cả hai có thể được biểu diễn thành hàm, không được hoán đổi:

```text
Dữ liệu đầu vào
    ↓
validate
    ↓
price
    ↓
authorizePayment
    ↓
capturePayment
    ↓
persistReceipt
```

Tác dụng phụ và lỗi làm thứ tự càng quan trọng. Nếu đổi `capturePayment` lên trước `validate`, ứng dụng có thể thu tiền cho đầu vào không hợp lệ. Quy tắc thiết kế là **nêu rõ các phụ thuộc và điều kiện tiên quyết**, sau đó chỉ song song hóa các bước được chứng minh độc lập hoặc có phép cập nhật giao hoán theo đúng mô hình nhất quán cần thiết.

## 10. Dữ liệu có thứ tự: sắp xếp, nhóm và tái phát sự kiện

Một số tập dữ liệu vốn không có thứ tự nghiệp vụ, nhưng có những dữ liệu mà **thứ tự là một thuộc tính thiết yếu**:

- Nhật ký giao dịch tài chính.
- Các sự kiện thay đổi trạng thái theo phiên bản.
- Các lệnh chỉnh sửa tài liệu.
- Các bước xác thực và phân quyền.
- Chuỗi biến đổi hình học.
- Thông điệp điều khiển thiết bị hoặc workflow cần bảo đảm thứ tự.

Không được đánh đồng **thứ tự nhận được**, **thứ tự xử lý**, **thứ tự hoàn thành** và **thứ tự nghiệp vụ**. Chúng có thể khác nhau khi dữ liệu được gửi qua mạng, chạy nhiều worker hoặc có retry.

### 10.1. Sự kiện “set” và “increment” không giao hoán

Giả sử trạng thái ban đầu `5`:

```ts
type CounterEvent =
  | Readonly<{ kind: "set"; value: number }>
  | Readonly<{ kind: "increment"; delta: number }>;

function applyCounter(
  state: number,
  event: CounterEvent,
): number {
  return event.kind === "set"
    ? event.value
    : state + event.delta;
}

const setTen: CounterEvent = { kind: "set", value: 10 };
const addThree: CounterEvent = { kind: "increment", delta: 3 };

const setThenAdd = [setTen, addThree].reduce(applyCounter, 5);
// 13

const addThenSet = [addThree, setTen].reduce(applyCounter, 5);
// 10
```

Dù `increment` đơn lẻ chỉ là phép cộng, `set` và `increment` không giao hoán. Vì vậy **event replay** phải dùng đúng thứ tự sự kiện đã được hệ thống cam kết, thường thông qua số thứ tự/phiên bản của aggregate hoặc cơ chế log có thứ tự.

Đặt dấu thời gian không nhất thiết đủ: hai sự kiện có thể cùng timestamp hoặc đồng hồ giữa các máy không đồng bộ. Nếu nghiệp vụ đòi một thứ tự tổng, cần một cơ chế xác định thứ tự đáng tin cậy và quy tắc xử lý trùng/lệch thứ tự.

### 10.2. Nhóm theo khóa không được làm mất thứ tự trong từng nhóm

Giả sử các sự kiện thuộc hai tài khoản. Việc nhóm theo tài khoản có thể giúp xử lý độc lập **nếu** nghiệp vụ không có ràng buộc chéo tài khoản. Nhưng với từng tài khoản, chuỗi `set -> increment` phải được giữ nguyên.

```ts
type SequencedEvent = Readonly<{
  accountId: string;
  sequence: number;
  event: CounterEvent;
}>;

function orderedAccountEvents(
  events: ReadonlyArray<SequencedEvent>,
  accountId: string,
): ReadonlyArray<SequencedEvent> {
  return events
    .filter((item) => item.accountId === accountId)
    .sort((a, b) => a.sequence - b.sequence);
}
```

Trong ví dụ này, `filter` tạo mảng mới nên `sort` không sửa đầu vào `events`. Hàm chỉ minh họa sắp xếp theo `sequence`, **chưa xác minh** sequence duy nhất, không có khoảng trống, có đúng tài khoản hay không, hoặc thiếu/nhân đôi sự kiện. Các kiểm tra đó thuộc hợp đồng hệ thống.

Nếu hai sự kiện có cùng `sequence`, cần định nghĩa chính sách xử lý xung đột; không dựa vào thứ tự “tình cờ” của mảng để quyết định trạng thái tài chính.

## 11. Khi nào các bước có thể đổi thứ tự?

Không phải thao tác nào cũng không giao hoán. Quan trọng là kiểm tra **đúng phép toán và đúng miền dữ liệu**.

### 11.1. Các trường hợp thường có thể đổi thứ tự

1. **Cộng các số nguyên toán học**: `a + b = b + a`.
2. **Hợp tập hợp**: `A ∪ B = B ∪ A` nếu chỉ quan tâm tập phần tử, không quan tâm thứ tự duyệt.
3. **Hai phép cộng hằng số lên cùng biến**: `addA(addB(x)) = addB(addA(x))` trong miền số không có tràn hoặc hiệu ứng.
4. **Hai cập nhật vào các trường độc lập**: nếu mỗi hàm chỉ sửa một trường bằng cách trả trạng thái mới và không đọc/ghi trường kia, chúng có thể giao hoán theo giá trị trạng thái cuối.

Ví dụ với trạng thái bất biến:

```ts
type Preferences = Readonly<{
  darkMode: boolean;
  fontSize: number;
}>;

const enableDarkMode = (state: Preferences): Preferences => ({
  ...state,
  darkMode: true,
});

const setFontSize = (
  state: Preferences,
): Preferences => ({
  ...state,
  fontSize: 16,
});

const original: Preferences = { darkMode: false, fontSize: 12 };

const a = setFontSize(enableDarkMode(original));
const b = enableDarkMode(setFontSize(original));
// Cả a và b đều có { darkMode: true, fontSize: 16 }.
```

Lý do: mỗi phép chỉ thay một thuộc tính và không phụ thuộc thuộc tính kia. Nếu sau này `setFontSize` chọn cỡ chữ khác dựa vào `darkMode`, kết luận cần được xem xét lại.

### 11.2. Các trường hợp không nên tự ý hoán đổi

| Cặp thao tác | Vì sao thứ tự có thể quan trọng? |
| --- | --- |
| `append("A")` và `append("B")` | Chuỗi có thứ tự; kết quả `AB` khác `BA` |
| `add(10)` và `multiply(2)` | Hai phép hợp thành không giao hoán |
| `set(10)` và `increment(3)` | Gán giá trị và cộng giá trị có tác động khác theo thứ tự |
| `validate` và `charge` | Bước sau có điều kiện tiên quyết và tác dụng phụ |
| `round` và `applyDiscount` | Phép làm tròn có thể làm thay đổi số tiền |
| `filter` và `map` tùy ý | Predicate có thể cần thông tin bị mất hoặc thay đổi |
| Cập nhật cùng một trường | Có thể tạo kết quả cuối khác nhau hoặc mất cập nhật |
| Ghi log/sự kiện | Thứ tự log thường là thông tin nghiệp vụ có thể quan sát |

Điểm quyết định không phải “đều là pure function” hay “đều nằm trong `map`”, mà là **chứng minh được hai thao tác giao hoán theo phép quan sát mà hệ thống cần bảo toàn**.

## 12. Liên hệ với lazy evaluation, Functor và Monad

Các chủ đề nền tảng của lập trình hàm đều liên hệ với thứ tự, nhưng theo cách khác nhau.

### 12.1. Lazy evaluation

Đánh giá lười có thể trì hoãn hoặc tránh tính biểu thức không cần thiết. Với các biểu thức **thuần**, việc trì hoãn thường giúp tối ưu mà vẫn giữ giá trị yêu cầu theo ngữ nghĩa đã chọn. Tuy nhiên, lazy evaluation **không tự cho phép đổi thứ tự các phép toán không giao hoán**.

Ví dụ, một dãy biến đổi `addTen -> double` vẫn cần giữ đúng thứ tự dù từng phần tử chỉ được tính khi có nhu cầu. Nếu có I/O, thời điểm ép đánh giá có thể còn ảnh hưởng tới tác dụng phụ, lỗi và tính kết thúc.

### 12.2. Functor

Luật hợp thành của `map` bảo đảm ta có thể gộp **hai lần biến đổi liên tiếp** thành một lần biến đổi với hàm hợp thành:

```text
map(g, map(f, xs)) = map(g ∘ f, xs)
```

Đó là quyền **gộp cách viết** trong khi giữ `f` trước `g`. Nó **không** nói `map(g, map(f, xs))` luôn bằng `map(f, map(g, xs))`.

### 12.3. Monad

Khi mỗi bước trả về một giá trị trong ngữ cảnh (chẳng hạn `Result` hoặc danh sách), `flatMap`/`bind` cho phép ghép các bước phụ thuộc nhau. Luật kết hợp của Monad cho phép thay đổi **cách đặt ngoặc khi nối các bước**, nhưng **không đảo thứ tự** các bước nghiệp vụ:

```text
(m >>= f) >>= g
   =
m >>= (x => f(x) >>= g)
```

Định luật trên giữ thứ tự `m`, `f`, `g`; nó không tuyên bố `f` và `g` có thể đổi chỗ. Với một `Result` có lỗi, đổi thứ tự có thể thay đổi lỗi đầu tiên gặp phải. Với một tác vụ I/O, đổi thứ tự có thể thay đổi thao tác nào xảy ra trước.

Như vậy, **tính kết hợp** giúp tổ chức các bước, còn **giao hoán** quyết định khi nào được phép tráo các bước. Cả hai đều cần suy luận chính xác theo cấu trúc và tác dụng phụ liên quan.

## 13. Kiểm thử những định luật cần dùng

Đối với một hàm `combine`, có thể viết các tính chất kiểm thử dựa trên các giá trị mẫu. Nhưng trước hết cần biết luật nào đúng về mặt lý thuyết.

### 13.1. Kiểm tra kết hợp và phát hiện không giao hoán

```ts
const concat = (a: string, b: string): string => a + b;

const associativeLeft = concat(concat("A", "B"), "C");
const associativeRight = concat("A", concat("B", "C"));
// Cả hai là "ABC".

const ab = concat("A", "B"); // "AB"
const ba = concat("B", "A"); // "BA"

// Hai biểu thức sau PHẢI khác nhau trong tình huống minh họa:
console.assert(associativeLeft === associativeRight);
console.assert(ab !== ba);
```

Đây là những **ví dụ minh họa**, không phải chứng minh luật cho mọi đầu vào. Kiểm thử theo tính chất (*property-based testing*) có thể tạo nhiều bộ dữ liệu và kiểm tra:

```text
Kết hợp:
combine(combine(a, b), c) == combine(a, combine(b, c))

Đơn vị:
combine(e, a) == a
combine(a, e) == a

Giao hoán, CHỈ nếu đã giả định luật này:
combine(a, b) == combine(b, a)
```

Nếu cấu trúc có dùng đối tượng, cần so sánh **ngữ nghĩa** của giá trị kết quả, không mặc nhiên dùng `===` cho hai đối tượng có nội dung tương đương. Với số thực, cần xác định dung sai phù hợp, hoặc dùng miền số nguyên chính xác nếu yêu cầu là đẳng thức tuyệt đối.

### 13.2. Kiểm thử pipeline bằng dữ liệu không giao hoán

Một lỗi phổ biến là bộ test chỉ dùng những đầu vào mà đảo thứ tự **tình cờ vẫn cho cùng kết quả**. Chẳng hạn nếu số đầu vào là `0` hoặc hàm là identity, một số pipeline sai có thể vượt qua kiểm thử.

Hãy chọn ví dụ buộc sự khác nhau bộc lộ:

```ts
const input = 5;

const expected = double(addTen(input)); // 30
const reordered = addTen(double(input)); // 20

console.assert(expected === 30);
console.assert(reordered !== expected);
```

Với nghiệp vụ, kiểm tra cả:

- Thứ tự sự kiện tạo trạng thái cuối khác nhau.
- Thứ tự bước xác thực và cập nhật có thể tạo lỗi khác nhau.
- Thứ tự trong các nhóm dữ liệu được bảo toàn sau chia lô.
- Hai thao tác được cho phép chạy song song thực sự độc lập theo hợp đồng, kể cả khi chúng hoàn thành lệch thứ tự.
- Trường hợp mảng rỗng, seed, bản ghi trùng, dữ liệu đến muộn và rollback/retry.

Không nên kiểm thử tính giao hoán cho một phép toán vốn không giao hoán; thay vào đó cần kiểm thử **thứ tự bắt buộc được giữ**.

## 14. Bài tập tổng hợp: thiết kế pipeline xử lý sự kiện

Giả sử hệ thống có các sự kiện số nguyên dạng `set` và `increment`. Dữ liệu đã được xác thực gồm mã luồng, sequence và payload:

```ts
type StoredEvent = Readonly<{
  streamId: string;
  sequence: number;
  payload: CounterEvent;
}>;
```

Nhiệm vụ:

1. Chọn một `streamId`, lấy các sự kiện tương ứng, sắp xếp theo `sequence` tăng dần và phát hiện các sequence trùng nhau.
2. Dùng một phép gấp để tính trạng thái ban đầu `0` qua các sự kiện của stream. Có thể tái sử dụng `applyCounter`.
3. Dự đoán kết quả với chuỗi `set 10 -> increment 3 -> set 2` và chuỗi đảo `set 2 -> increment 3 -> set 10`.
4. Giải thích vì sao không được xử lý một stream bằng cách gộp các sự kiện theo **thứ tự worker hoàn thành**.
5. Nếu chia stream thành các lô liên tiếp, đề xuất cách gộp lô mà giữ đúng thứ tự. Cân nhắc dùng hàm chuyển trạng thái làm summary cho từng lô thay vì chỉ lưu số cuối của lô đó.
6. Nêu những thông tin bổ sung cần thiết trước khi áp dụng vào hệ thống thực: nguồn xác định sequence, trùng sự kiện, sự kiện thiếu, giao dịch, idempotency, chính sách retry và các ràng buộc giữa nhiều stream.

Để tự đối chiếu ở bước 3:

```text
0 --set(10)--> 10 --increment(3)--> 13 --set(2)--> 2

0 --set(2)-->  2 --increment(3)-->  5 --set(10)--> 10
```

Cùng các thao tác được dùng, nhưng kết quả cuối khác nhau vì **không giao hoán**.

### Câu hỏi tự đánh giá

1. Tính kết hợp cho phép đổi cách đặt ngoặc như thế nào, và tại sao điều đó không cho phép đổi thứ tự phần tử?
2. Một monoid có nhất thiết giao hoán không? Hãy nêu hai ví dụ monoid không giao hoán.
3. Vì sao `map(f).map(g)` có thể gộp thành `map(g ∘ f)` mà không thể mặc nhiên đổi thành `map(g).map(f)`?
4. Vì sao rút 70.000đ trước khi nạp 100.000đ có thể bị từ chối, trong khi nạp trước rồi rút lại hợp lệ?
5. `Promise.all` giữ thứ tự giá trị trả về ở đâu, và không bảo đảm thứ tự nào?
6. Điều gì phải giữ nguyên khi gộp nhiều lô có phép toán **kết hợp nhưng không giao hoán**?
7. Phép làm tròn khiến những biến đổi số học nào không thể tùy ý đổi chỗ?
8. Khi nào hai cập nhật bất biến lên các trường khác nhau có thể giao hoán, và điều kiện nào làm kết luận mất hiệu lực?
9. Vì sao kiểm thử của một pipeline không giao hoán nên chứa các trường hợp khiến hai thứ tự cho kết quả khác nhau?
10. Có thể dùng tính thuần để suy ra tính giao hoán không? Giải thích bằng ví dụ cộng 10 và nhân 2.

## 15. Nguyên tắc áp dụng vào thiết kế phần mềm

Khi viết hoặc tối ưu một pipeline theo phong cách hàm, hãy dùng quy trình tư duy sau:

1. **Định nghĩa đối tượng được tính:** số tổng, chuỗi có thứ tự, trạng thái, danh sách, kết quả lỗi hay tác vụ có hiệu ứng.
2. **Ghi hợp đồng về thứ tự:** xác định thứ tự nghiệp vụ, điều kiện trước–sau, cách giải quyết sự kiện đồng thời và nguồn cung cấp sequence.
3. **Xác định luật đại số đúng:** phép gộp có kết hợp không, có đơn vị không, và có giao hoán thực sự không? Những luật ấy đúng trên **miền dữ liệu nào**?
4. **Phân biệt nhóm lại với đảo chỗ:** có thể tối ưu cây gộp mà vẫn giữ trật tự; chỉ đảo chỗ nếu chứng minh giao hoán dưới các phép quan sát cần bảo toàn.
5. **Tách tác dụng phụ:** với hàm thuần, có thể kiểm thử các quy luật dễ hơn. Với I/O và lỗi, phải giữ thứ tự được cam kết và cơ chế nhất quán tương ứng.
6. **Kiểm thử trường hợp phân biệt:** chọn dữ liệu khiến đổi thứ tự bộc lộ sự khác nhau; đồng thời kiểm tra mảng rỗng, lỗi, số máy và xử lý đồng thời.

**Điểm cần nắm:** *Associativity* cho phép đổi **cách nhóm**; *commutativity* mới cho phép đổi **thứ tự**. Một phép toán hoàn toàn có thể **kết hợp nhưng không giao hoán** như ghép chuỗi, nối danh sách và hợp thành hàm. Trong Functional Programming, hiểu ranh giới này giúp bạn vận dụng `reduce`, composition, Functor/Monad, xử lý song song và event replay đúng theo ý nghĩa nghiệp vụ, đồng thời tránh những phép refactor tuy trông ngắn hơn nhưng làm chương trình trả kết quả khác.
