# Hàm không tham số, hàm nhiều tham số và cách biểu diễn đầu vào

Trong lập trình hàm (*functional programming*), **hàm** là cách mô tả một phép biến đổi hoặc một phép tính từ **đầu vào** tới **đầu ra**. Hàm có thể không khai báo tham số nào, nhận một tham số, hoặc nhận nhiều tham số. Tuy nhiên, **số lượng tham số trên cú pháp không đủ để kết luận hàm có thuần hay không**, hay nó thực sự phụ thuộc vào những dữ liệu nào.

Bài thuộc chương **Hàm và biểu thức** của module **FUNCTIONAL_PROGRAMMING**. Nội dung tập trung vào cách biểu diễn đầu vào trong mô hình hàm: hàm không tham số, hàm nhiều tham số, tuple/record, currying, partial application, tham số tùy chọn, tham số biến thiên, closure và các ranh giới tác dụng phụ. Các ví dụ TypeScript minh họa cách biến ý tưởng toán học thành thiết kế phần mềm có thể kiểm thử; một số đoạn đối chiếu lambda calculus và Haskell giúp làm rõ khác biệt giữa **mô hình hình thức** với **ngữ nghĩa của ngôn ngữ thực tế**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tham số khai báo** (*parameter*) và **đối số khi gọi** (*argument*), số lượng tham số và số lượng dữ liệu thực sự quyết định kết quả.
2. Mô tả hàm không tham số bằng kiểu `() => A`, biết khi nào đó là một phép tính thuần, một **thunk** trì hoãn, hoặc một lời gọi có tác dụng phụ.
3. So sánh các cách biểu diễn nhiều đầu vào: nhiều tham số trực tiếp, **tuple**, **record/object**, và **hàm curried**.
4. Áp dụng **partial application**, **currying/uncurrying**, các hàm bậc cao và hợp thành mà không nhầm với việc tạo giá trị đã tính.
5. Thiết kế tham số tùy chọn, giá trị mặc định, `rest` và đầu vào được xác thực bằng kiểu dữ liệu phù hợp.
6. Phát hiện phụ thuộc ẩn qua biến ngoài, đồng hồ, I/O, trạng thái mutable; chuyển chúng thành **đầu vào tường minh** hoặc tách ra ranh giới tác dụng phụ.
7. Chọn giao diện đầu vào dễ đọc, phù hợp nghiệp vụ, có thể kiểm thử và không tạo giả định sai về thứ tự đánh giá.

## 1. Hàm nhận gì và trả gì?

Ở mức mô hình, một hàm từ tập/kiểu `A` sang `B` được viết:

\[
f : A \to B
\]

Đọc là “hàm `f` nhận một giá trị thuộc `A` và tạo ra một giá trị thuộc `B`”. Với hàm **toàn phần** (*total*) trong toán học, mỗi giá trị thuộc miền `A` có một kết quả trong `B`. Trong các ngôn ngữ lập trình thực tế, một lời gọi có thể **ném lỗi, không kết thúc hoặc thực hiện tác dụng phụ**, nên chữ ký kiểu `A → B` thông thường chưa bảo đảm tính toàn phần.

Ví dụ TypeScript:

```ts
const square = (x: number): number => x * x;

square(4);  // 16
square(-3); // 9
```

Trong khai báo `(x: number)`, `x` là **tham số** của hàm. Trong biểu thức `square(4)`, `4` là **đối số** được truyền vào.

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| Tham số (*parameter*) | `x` trong `(x: number) => ...` | Tên dữ liệu mà thân hàm sẽ nhận |
| Đối số (*argument*) | `4` trong `square(4)` | Giá trị hoặc biểu thức được cung cấp khi gọi |
| Kiểu đầu vào | `number` | Hợp đồng của miền dữ liệu nhận vào |
| Kiểu đầu ra | `number` | Hợp đồng kiểu của giá trị trả về |
| Lời gọi hàm | `square(4)` | Áp dụng hàm cho đối số |
| Giá trị hàm | `square` | Hàm như một giá trị có thể truyền hoặc lưu |

Hàm trong FP thường được xem như **giá trị hạng nhất** (*first-class value*): có thể gán vào biến, truyền vào một hàm khác, hoặc trả về từ một hàm. Đây là tiền đề cho **hàm bậc cao**, **currying** và **hợp thành**.

## 2. Hàm không tham số: `() => A` có ý nghĩa gì?

Một **hàm không tham số** (*nullary/zero-argument function*) khai báo không nhận đối số tường minh:

```ts
const getFortyTwo = (): number => 42;

getFortyTwo(); // 42
```

Kiểu TypeScript là:

```ts
type Supplier<A> = () => A;
```

Một giá trị `Supplier<number>` nghĩa là “khi gọi hàm không đối số, sẽ nhận một `number` nếu hàm hoàn tất bình thường”. Nó **không nói giá trị có được giữ sẵn hay phải tính**, và cũng **không chứng minh hàm thuần**.

### 2.1. Hàm không tham số hoàn toàn có thể thuần

```ts
const constantName = (): string => "Lambda";

constantName(); // "Lambda"
constantName(); // "Lambda"
```

Nếu `constantName` không đọc trạng thái mutable hay gây hiệu ứng, cùng lời gọi `()` vẫn tạo cùng kết quả. Ta có thể coi đây là phép tính hằng.

Một hàm không tham số thuần có thể cần thiết khi một API yêu cầu **callback**:

```ts
const createDefaultLabel = (): string => "Không có tên";
```

Tuy nhiên, nếu chỉ cần một hằng số và không có lý do trì hoãn, việc dùng trực tiếp:

```ts
const defaultLabel = "Không có tên";
```

thường đơn giản hơn việc bọc giá trị trong hàm.

### 2.2. Hàm không tham số cũng có thể phụ thuộc môi trường

```ts
const currentTime = (): number => Date.now();
const randomNumber = (): number => Math.random();
```

Dù không có đối số, kết quả thay đổi theo thời gian hoặc nguồn ngẫu nhiên bên ngoài. Đây **không phải hàm thuần theo nghĩa phụ thuộc chỉ vào đầu vào tường minh**.

```ts
let counter = 0;

const next = (): number => {
  counter += 1;
  return counter;
};

next(); // 1
next(); // 2
```

`next()` có **cùng danh sách đối số rỗng**, nhưng kết quả phụ thuộc trạng thái `counter` và lời gọi sửa trạng thái. Tính thuần không thể suy từ số lượng tham số.

### 2.3. Khi nào nên dùng hàm không tham số?

- Để **trì hoãn** việc tính toán tới khi thực sự cần.
- Làm callback cho API cần nhà cung cấp giá trị (*supplier/provider*).
- Đóng gói một hành động cần chạy tại **ranh giới I/O** có chủ đích.
- Làm *factory* tạo một đối tượng mới theo chính sách rõ ràng.
- Trả một giá trị cố định nếu giao diện yêu cầu hàm.

Mặt trái là `() => A` **không tự nêu những phụ thuộc ẩn**. Đối với nghiệp vụ cần tái lập và kiểm thử, nên cân nhắc truyền dữ liệu/môi trường rõ ràng thay vì để hàm không tham số tự đọc phụ thuộc bên ngoài.

## 3. Góc nhìn hình thức: hàm không tham số và kiểu `Unit`

Trong lambda calculus thuần, cú pháp cơ bản chỉ cần **trừu tượng hóa một biến**:

```text
λx. M
```

Do đó, một hàm “không có tham số” không phải dạng cú pháp nguyên thủy bắt buộc của mô hình lõi. Trong các hệ có kiểu với **kiểu đơn vị `Unit`** — loại có một giá trị chuẩn `()` — ta có thể mô hình hóa một hàm không cần dữ liệu đầu vào như:

\[
\operatorname{constant} : Unit \to A
\]

Vì `Unit` có một giá trị, hàm không thực sự có **nhiều lựa chọn đầu vào**. Ví dụ theo cú pháp Haskell:

```haskell
constant :: () -> Int
constant () = 42

answer = constant ()
```

`()` trong Haskell vừa có vai trò biểu thị kiểu unit theo ngữ cảnh khai báo vừa là giá trị unit trong biểu thức gọi. **Không đồng nhất hoàn toàn** nó với `void` của TypeScript hay các cơ chế trả về `undefined` của JavaScript.

Để hình dung trong TypeScript:

```ts
type Unit = Readonly<{ tag: "unit" }>;
const unit: Unit = { tag: "unit" };

const constant = (_: Unit): number => 42;

constant(unit); // 42
```

Ở ví dụ này, `Unit` là **một quy ước biểu diễn tùy chọn** để minh họa hàm một tham số nhận một giá trị đơn vị. TypeScript không tự giới hạn các object chỉ vì có một nhãn giống nhau; đây không phải mô hình hình thức đầy đủ của kiểu đơn vị.

**Điểm học thuật:** “không tham số trong cú pháp” và “nhận một giá trị thuộc kiểu chỉ có một phần tử” là hai cách diễn đạt gần nhau về thông tin đầu vào trong một mô hình phù hợp. Nhưng các hiệu ứng runtime như đọc đồng hồ hoặc ghi log **không biến mất** chỉ nhờ dùng `Unit`.

## 4. Hàm một tham số: chọn miền đầu vào tường minh

Hàm một tham số là dạng dễ hợp thành:

```ts
const normalize = (text: string): string =>
  text.trim().toLowerCase();

const length = (text: string): number =>
  text.length;

const normalizedLength = (text: string): number =>
  length(normalize(text));

normalizedLength("  ABC  "); // 3
```

Kiểu:

```text
normalize        : string → string
length           : string → number
normalizedLength : string → number
```

Về mặt thiết kế, việc có đúng một tham số giúp dễ truyền hàm vào các API như `map`, `filter` và `compose`. Song **một tham số có thể là một cấu trúc chứa nhiều dữ kiện**, chẳng hạn record gồm `price`, `quantity` và `currency`.

Vì vậy đừng nhầm **số lượng tham số cú pháp** với **số lượng thông tin đầu vào** của hàm.

## 5. Hàm nhiều tham số trực tiếp

Trong JavaScript/TypeScript, hàm nhận nhiều tham số bằng cách liệt kê:

```ts
const calculateTotal = (
  unitPrice: number,
  quantity: number,
  discountRate: number
): number => unitPrice * quantity * (1 - discountRate);

calculateTotal(100, 3, 0.1); // 270
```

Về mặt ý nghĩa, hàm nhận **bộ ba đầu vào**. Ký hiệu toán học:

\[
calculateTotal : Number \times Number \times Number \to Number
\]

Tích Descartes `A × B × C` là tập các bộ `(a,b,c)` tương ứng; đây là cách mô tả **miền đầu vào tổng hợp**, không bắt buộc chương trình phải dùng tuple đúng nghĩa ở runtime.

Hàm nhiều tham số trực tiếp có ưu điểm:

- Ngắn gọn với ít tham số có vai trò rõ.
- Quen thuộc với API JavaScript.
- Đọc dễ khi lệnh gọi gần nơi định nghĩa và các kiểu không quá giống nhau.

Nhược điểm cần cân nhắc:

```ts
calculateTotal(100, 3, 0.1);
```

Ba giá trị số đều có cùng kiểu `number`; nếu đổi nhầm vị trí `unitPrice` và `quantity`, TypeScript vẫn có thể **không báo lỗi**, dù nghiệp vụ sai.

```ts
calculateTotal(3, 100, 0.1); // 270: trùng ngẫu nhiên về phép nhân
```

Khi bài toán có nhiều đầu vào cùng kiểu nhưng **khác ý nghĩa**, một **record có tên trường** thường dễ hiểu hơn.

## 6. Một tham số dạng tuple: nhóm nhiều đầu vào theo vị trí

**Tuple** là một cấu trúc có số vị trí và kiểu tương ứng đã được chỉ định:

```ts
type PriceInput = readonly [
  unitPrice: number,
  quantity: number,
  discountRate: number
];

const calculateFromTuple = (
  [unitPrice, quantity, discountRate]: PriceInput
): number => unitPrice * quantity * (1 - discountRate);

const input: PriceInput = [100, 3, 0.1];

calculateFromTuple(input); // 270
```

Kiểu hàm giờ là:

```text
PriceInput → number
```

Dù vẫn mang ba dữ kiện, hàm chỉ nhận **một đối số tường minh** tại vị trí gọi: giá trị tuple.

### Khi tuple phù hợp

- Dữ liệu có **số vị trí cố định**, như tọa độ `(x,y)`, khoảng `[start,end]` hoặc một cặp kết quả.
- Hai hoặc ba phần tử có thứ tự tự nhiên được mọi người hiểu thống nhất.
- Dùng làm giá trị đầu vào/đầu ra trung gian của thuật toán.

### Rủi ro của tuple

```ts
const ambiguous: PriceInput = [3, 100, 0.1];
```

Nhãn trong tuple TypeScript giúp người đọc ở IDE, nhưng **không phải kiểu định danh riêng**: một tuple gồm các số vẫn có thể bị hoán đổi các phần tử số mà không bị chặn.

Cần kiểm soát:

- Vị trí có ý nghĩa chính xác.
- Số phần tử và kiểu có hợp đồng rõ.
- `readonly` giúp tránh sửa tuple ở cấp kiểu, nhưng không tự đóng băng mảng runtime.

Một số thư viện lựa chọn tuple vì thao tác vị trí ngắn gọn; nhưng với đối tượng nghiệp vụ nhiều trường, **record thường có ý nghĩa tốt hơn**.

## 7. Một tham số dạng record/object: đầu vào có tên

Ta có thể dùng record để mỗi dữ kiện có tên rõ ràng:

```ts
type PriceRequest = Readonly<{
  unitPrice: number;
  quantity: number;
  discountRate: number;
}>;

const calculateFromRecord = (
  input: PriceRequest
): number =>
  input.unitPrice *
  input.quantity *
  (1 - input.discountRate);

calculateFromRecord({
  quantity: 3,
  discountRate: 0.1,
  unitPrice: 100
}); // 270
```

Có thể dùng destructuring:

```ts
const calculateFromRecord2 = ({
  unitPrice,
  quantity,
  discountRate
}: PriceRequest): number =>
  unitPrice * quantity * (1 - discountRate);
```

Đây vẫn là hàm **một tham số** ở cấp cú pháp — tham số ấy là một object có ba trường.

### Lợi ích

- Tên trường giải thích **vai trò nghiệp vụ** của từng giá trị.
- Thứ tự viết các trường tại nơi gọi **không quan trọng**.
- Dễ bổ sung trường tùy chọn trong tương lai nếu phù hợp với tương thích API.
- Dễ truyền một giá trị có cấu trúc qua các lớp mà không phụ thuộc thứ tự vị trí.

### Đánh đổi

- Phải tạo/truyền object; có chi phí cấp phát/đọc trường tùy trường hợp.
- Tránh gom mọi đầu vào của hệ thống vào một “God object” khổng lồ.
- Dễ tạo nhầm phụ thuộc nếu đối tượng đầu vào chứa DB client, request HTTP, logger hoặc nhiều dữ liệu không liên quan.

**Lựa chọn thực tế:** nếu ba tham số cùng kiểu hoặc nhiều điều kiện nghiệp vụ khiến ý nghĩa của mỗi giá trị quan trọng, record thường tăng tính rõ ràng. Nếu chỉ có hai số `min`, `max` trong một hàm toán học nhỏ, các tham số trực tiếp có thể đủ.

## 8. Currying: từ hàm nhiều tham số sang chuỗi hàm một tham số

**Currying** là phép biến đổi về mặt cấu trúc:

\[
(A \times B \to C)
\;\longleftrightarrow\;
(A \to (B \to C))
\]

Dạng hàm nhiều tham số trực tiếp:

```ts
const addDirect = (a: number, b: number): number => a + b;

addDirect(2, 3); // 5
```

Dạng curried:

```ts
const addCurried = (a: number) =>
  (b: number): number => a + b;

addCurried(2)(3); // 5
```

Dạng thứ hai **nhận `a` rồi trả về một hàm mới nhận `b`**. Trong cách viết đơn giản nhất của lambda calculus:

```text
λa. λb. a + b
```

Phép cộng trong ví dụ là toán tử mở rộng để minh họa; lambda calculus thuần túy không cần có sẵn phép cộng nguyên thủy.

### Vì sao currying hữu ích?

Nó cho phép **cố định một phần đầu vào** để tạo một hàm tái sử dụng:

```ts
const addTax = (rate: number) =>
  (amount: number): number => amount * (1 + rate);

const addVat = addTax(0.1);

addVat(100); // 110
addVat(200); // 220
```

`addTax(0.1)` là một hàm nhận `amount`. `rate` được giữ trong **closure** do lần gọi đầu tạo ra.

### Quy ước đọc kiểu

Trong ký hiệu kiểu hàm, mũi tên thường **kết hợp về bên phải**:

```text
A → B → C = A → (B → C)
```

Đừng hiểu nhầm thành:

```text
(A → B) → C
```

Trong TypeScript, cả hai đều có thể diễn tả nhưng là **hai kiểu hoàn toàn khác nhau**.

## 9. `curry` và `uncurry`: chuyển đổi cách biểu diễn

Với hàm hai đối số, ta có thể viết các adapter kiểu một cách tường minh:

```ts
function curry2<A, B, C>(
  f: (a: A, b: B) => C
): (a: A) => (b: B) => C {
  return a => b => f(a, b);
}

function uncurry2<A, B, C>(
  f: (a: A) => (b: B) => C
): (a: A, b: B) => C {
  return (a, b) => f(a)(b);
}
```

Ví dụ:

```ts
const power = (base: number, exponent: number): number =>
  base ** exponent;

const curriedPower = curry2(power);

curriedPower(2)(3); // 8

const directPower = uncurry2(curriedPower);

directPower(2, 3); // 8
```

Một adapter cho kiểu tuple:

```ts
function tupled2<A, B, C>(
  f: (a: A, b: B) => C
): (pair: readonly [A, B]) => C {
  return ([a, b]) => f(a, b);
}

const multiply = (a: number, b: number) => a * b;
const multiplyPair = tupled2(multiply);

multiplyPair([4, 5]); // 20
```

**Điều cần thận trọng:** các cách biểu diễn có thể **tương đương về giá trị tính được** đối với hàm thuần và đầu vào hợp lệ, nhưng trong JavaScript chúng không nhất thiết tương đương về mọi quan sát runtime:

- Dạng curried tạo thêm các closure.
- `f(a)(b)` khác `f(a,b)` về thời điểm gọi và thứ tự tính các lớp.
- Độ dài tham số phản ánh qua `function.length`, `this`, stack trace và danh tính hàm có thể khác.
- Với hàm có tác dụng phụ hoặc đọc trạng thái mutable, **tách lời gọi làm hai lần** có thể khiến kết quả hoặc thời điểm hiệu ứng thay đổi.

Không nên viết lại một API có hiệu ứng bằng currying rồi mặc định rằng **mọi** hành vi vẫn giữ nguyên.

## 10. Partial application khác currying thế nào?

**Partial application** là thao tác **cố định trước một phần đối số** để tạo hàm mới nhận các đối số còn lại.

Ví dụ từ hàm nhiều tham số:

```ts
const formatAmount = (
  currency: string,
  amount: number
): string => `${amount} ${currency}`;

const inVND = (amount: number): string =>
  formatAmount("VND", amount);

inVND(150); // "150 VND"
```

Không cần viết hàm gốc dưới dạng curried để thực hiện partial application. Ta có thể viết helper tổng quát với hai tham số:

```ts
function partialFirst<A, B, C>(
  f: (a: A, b: B) => C,
  fixed: A
): (b: B) => C {
  return b => f(fixed, b);
}

const formatVND = partialFirst(formatAmount, "VND");

formatVND(150); // "150 VND"
```

So sánh:

| Khái niệm | Điều được thay đổi | Ví dụ |
| --- | --- | --- |
| Currying | Biểu diễn hàm nhiều đầu vào thành chuỗi hàm từng đầu vào | `(a,b) => c` thành `a => b => c` |
| Partial application | Cố định sẵn một số đầu vào để nhận hàm ít đầu vào hơn | `formatAmount("VND", amount)` thành hàm `amount => ...` |
| Closure | Hàm giữ quyền truy cập những liên kết từ phạm vi tạo nó | `fixed` được hàm trả về sử dụng |
| Function composition | Kết quả hàm này trở thành đầu vào hàm khác | `f(g(x))` |

**Currying thường giúp partial application tự nhiên hơn**, nhưng hai khái niệm không đồng nhất. Partial application có thể áp dụng trực tiếp lên một hàm nhiều tham số.

## 11. Đầu vào có thể thiếu: optional, default và `Option`

Một tham số **không bắt buộc** có nhiều ý nghĩa khác nhau. Phải phân biệt:

1. **Người gọi không cung cấp tham số**, nhưng có một giá trị mặc định hợp lý.
2. **Dữ liệu trong nghiệp vụ thực sự không tồn tại** và sự thiếu vắng đó cần được bảo toàn.
3. **Đầu vào thiếu là lỗi hợp đồng**, cần phản hồi có cấu trúc.

### 11.1. Optional parameter

```ts
const greet = (name?: string): string =>
  `Xin chào, ${name ?? "bạn"}!`;

greet("An"); // "Xin chào, An!"
greet();     // "Xin chào, bạn!"
```

`name?: string` cho phép giá trị có thể là `undefined` trong thân hàm. Toán tử `??` chỉ chọn fallback khi giá trị là `null` hoặc `undefined`, **không** thay chuỗi rỗng `""`.

### 11.2. Default parameter

```ts
const greetWithDefault = (
  name: string = "bạn"
): string => `Xin chào, ${name}!`;

greetWithDefault();          // "Xin chào, bạn!"
greetWithDefault(undefined); // "Xin chào, bạn!"
greetWithDefault("An");      // "Xin chào, An!"
```

Trong JavaScript, một **default initializer** được dùng khi đối số thực tế tại vị trí đó là `undefined` hoặc bị bỏ qua; nó **không** tự dùng cho `null`.

```ts
const choose = (value = 10) => value;

choose();          // 10
choose(undefined); // 10
choose(null as any);// null: không kích hoạt mặc định.
```

Dòng có `as any` chỉ minh họa ngữ nghĩa runtime, không khuyến nghị bỏ qua kiểm tra kiểu.

**Cẩn thận tác dụng phụ trong default initializer:**

```ts
let calls = 0;

const makeCode = (
  code: string = `CODE-${++calls}`
): string => code;

makeCode(); // "CODE-1"
makeCode(); // "CODE-2"
```

Giá trị mặc định ở đây **được tính khi lời gọi cần nó**, không phải hằng số được cố định một lần lúc khai báo. Hàm phụ thuộc trạng thái và không thuần.

### 11.3. `Option<T>` cho sự thiếu vắng là dữ liệu nghiệp vụ

Nếu **không có số điện thoại** là trạng thái hợp lệ của hồ sơ, nên diễn đạt một cách rõ ràng:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

type Profile = Readonly<{
  userId: string;
  phone: Option<string>;
}>;
```

Điều này ngăn việc vô tình hiểu `undefined` là `""`, `"unknown"` hoặc một số điện thoại mặc định có ý nghĩa nghiệp vụ khác.

**Nguyên tắc:** giá trị mặc định là **quyết định nghiệp vụ hoặc giao diện**; `Option` bảo toàn sự vắng mặt. Khi **thiếu dữ liệu là lỗi**, nên cân nhắc trả `Result` thay vì tự điền giá trị.

## 12. Rest parameters: số lượng đối số biến thiên

Một số hàm nhận **không cố định** số lượng giá trị cùng loại. Dùng `rest`:

```ts
const sum = (...numbers: readonly number[]): number =>
  numbers.reduce((total, value) => total + value, 0);

sum();         // 0
sum(1, 2, 3);  // 6
```

`...numbers` gom những đối số được truyền thành một mảng. Hàm được khai báo với **một rest parameter**, nhưng tại nơi gọi có thể truyền **0, 1 hoặc nhiều đối số**.

Về mặt mô hình, có thể coi `sum` nhận một **dãy số**:

\[
sum : List(Number) \to Number
\]

Nếu đối số truyền thành một mảng sẵn:

```ts
const values = [1, 2, 3] as const;

sum(...values); // 6
```

Có thể phân biệt hai cách biểu diễn:

```ts
const sumArray = (values: readonly number[]): number =>
  values.reduce((a, b) => a + b, 0);

sumArray([1, 2, 3]); // 6
sum(1, 2, 3);        // 6
```

`sumArray` nhận **một mảng**; `sum` nhận **một số lượng đối số không cố định** và gom lại thành mảng ở runtime.

### Identity của phép gộp

Với phép cộng, `0` là phần tử đơn vị nên `sum()` trả `0` hợp lý. Với những phép gộp khác, mảng rỗng **không phải lúc nào cũng có một kết quả nghiệp vụ phù hợp**:

```ts
const average = (values: readonly number[]): number | null =>
  values.length === 0
    ? null
    : values.reduce((a, b) => a + b, 0) / values.length;
```

Không nên áp dụng máy móc `reduce` trên mảng rỗng mà thiếu giá trị khởi đầu, hoặc trả `NaN` mà không nói rõ hợp đồng. Kiểu `Option`/`Result` có thể phù hợp hơn nếu thiếu dữ liệu cần được xử lý tường minh.

## 13. Độ dài tham số, số đối số và sự khác biệt giữa TypeScript với JavaScript

**Số lượng tham số được khai báo không phải một bảo đảm runtime cố định**. JavaScript thường cho phép gọi hàm với ít hoặc nhiều đối số hơn danh sách tham số; đối số thiếu trở thành `undefined`, đối số thừa thường bị bỏ qua nếu hàm không sử dụng `arguments` hoặc rest.

```ts
function first(a: unknown): unknown {
  return a;
}

first(10); // 10
```

Tại runtime JavaScript có thể gọi tương đương `first()` hoặc `first(10,20)`, nhưng **TypeScript thường báo lỗi kiểu** khi gọi không đúng số đối số theo chữ ký đã khai báo (trừ tùy chọn, rest hoặc các cấu hình đặc biệt).

```ts
const add = (a: number, b: number): number => a + b;

// add(2);    // TypeScript: thiếu đối số.
// add(2, 3, 4); // TypeScript: thừa đối số.
```

Một số chi tiết quan sát runtime:

- `Function.length` đếm số tham số hình thức theo quy tắc JavaScript, **dừng trước tham số có giá trị mặc định đầu tiên**; rest không tính vào con số này.
- `Function.length` **không** phải bản mô tả đầy đủ hợp đồng kiểu hoặc số giá trị đầu vào có thể dùng.
- Hàm có thể sử dụng `arguments`, rest, closure hoặc `this` để lấy dữ liệu không thể đọc hết chỉ từ danh sách tham số.

Ví dụ:

```ts
const withDefault = (a: number, b = 10) => a + b;
const withRest = (...values: number[]) => values.length;

withDefault.length; // 1
withRest.length;    // 0
```

**Đừng viết logic nghiệp vụ phụ thuộc `function.length`** để suy ra số đối số hợp lệ. Hãy dùng **kiểu, validation và hợp đồng rõ**.

## 14. Closure và đầu vào ẩn: điều hàm sử dụng ngoài tham số

Xét:

```ts
let taxRate = 0.1;

const totalWithTax = (price: number): number =>
  price * (1 + taxRate);

totalWithTax(100); // 110
taxRate = 0.2;
totalWithTax(100); // 120
```

Hàm được khai báo **một tham số** `price`, nhưng kết quả thực sự phụ thuộc **hai dữ kiện**: `price` và `taxRate` ở môi trường bên ngoài. Vì `taxRate` có thể thay đổi, hàm không thuần theo đầu vào tường minh.

Một thiết kế tường minh:

```ts
const calculateTotalWithTax = (
  price: number,
  taxRate: number
): number => price * (1 + taxRate);

calculateTotalWithTax(100, 0.1); // 110
calculateTotalWithTax(100, 0.2); // 120
```

Hoặc cố định cấu hình trong một hàm trả về:

```ts
const withTax = (rate: number) =>
  (price: number): number => price * (1 + rate);

const withTenPercent = withTax(0.1);

withTenPercent(100); // 110
```

Trong lần thứ hai, `rate` là **giá trị được truyền vào rõ ràng lúc tạo hàm** và không bị thay đổi trong ví dụ. `withTenPercent` là hàm thuần theo `price` nếu bỏ qua các tác dụng phụ không có trong mã.

### Đưa môi trường vào như một tham số duy nhất

Khi nhiều hàm phụ thuộc chung cấu hình, ta có thể truyền một object cấu hình:

```ts
type TaxPolicy = Readonly<{
  rate: number;
  freeThreshold: number;
}>;

const tax = (
  amount: number,
  policy: TaxPolicy
): number =>
  amount >= policy.freeThreshold
    ? 0
    : amount * policy.rate;
```

Không nên xây một object môi trường chứa **toàn bộ ứng dụng** chỉ để truyền qua mọi hàm. Mỗi phép tính nên nhận **đúng dữ liệu mà nó cần**. Việc tiêm các cổng I/O như clock, repository hoặc HTTP client nên thực hiện ở ranh giới điều phối có hiệu ứng thay vì đặt chúng tùy ý vào hàm tính toán thuần.

## 15. Đầu vào dưới dạng kiểu nghiệp vụ: ngăn nhầm vai trò

Một hàm có hai số:

```ts
const transfer = (fromAccountId: number, toAccountId: number) => {
  // ...
};
```

Không có gì ngăn người gọi **hoán đổi hai số** ở cấp kiểu. Với các giá trị có ý nghĩa nghiệp vụ khác nhau nhưng cùng biểu diễn nền, có thể tạo **branded types** trong TypeScript:

```ts
type AccountId = number & {
  readonly __brand: "AccountId";
};

type AmountCents = number & {
  readonly __brand: "AmountCents";
};
```

Các kiểu đánh dấu như vậy giúp tránh truyền `AmountCents` vào vị trí cần `AccountId`, nhưng **không thay thế kiểm tra dữ liệu runtime**. Cần có constructor/decoder đáng tin để kiểm tra và tạo giá trị đã xác thực.

Một ví dụ thực tế hơn dùng kiểu cấu trúc cho giao dịch:

```ts
type TransferRequest = Readonly<{
  fromAccount: string;
  toAccount: string;
  amountCents: number;
}>;

type TransferError =
  | Readonly<{ kind: "same_account" }>
  | Readonly<{ kind: "invalid_amount" }>;

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const validateTransfer = (
  request: TransferRequest
): Result<TransferRequest, TransferError> => {
  if (
    !Number.isSafeInteger(request.amountCents) ||
    request.amountCents <= 0
  ) {
    return {
      ok: false,
      error: { kind: "invalid_amount" }
    };
  }

  if (request.fromAccount === request.toAccount) {
    return {
      ok: false,
      error: { kind: "same_account" }
    };
  }

  return { ok: true, value: request };
};
```

Đây chỉ là **bước kiểm tra đầu vào thuần**, không phải thao tác chuyển tiền. Việc đọc số dư, giữ tiền, ghi giao dịch và bảo đảm nguyên tử vẫn thuộc ranh giới I/O và quy tắc nghiệp vụ bổ sung.

**Giữ mô hình đầu vào gần với ngữ nghĩa:** cùng là `number`, nhưng `quantity`, `price`, `age` và `duration` có giới hạn, đơn vị đo và cách xử lý khác nhau. Một record có tên trường + validation có thể mang lại nhiều giá trị hơn việc ép tất cả vào một chữ ký nhận các số theo vị trí.

## 16. Tác dụng phụ và lazy evaluation: lời gọi chưa thực hiện

Đôi khi không chỉ muốn truyền **một giá trị**, mà muốn truyền **cách tạo giá trị đó khi cần**. Đây là một **thunk**:

```ts
type Thunk<A> = () => A;
```

Ví dụ hàm chọn giá trị dự phòng:

```ts
function getOrElse<A>(
  value: A | null,
  fallback: Thunk<A>
): A {
  return value === null ? fallback() : value;
}

const fromCache = getOrElse(
  10,
  () => {
    console.log("Tính dự phòng");
    return 99;
  }
);
// fromCache = 10; không in log.
```

Hàm `fallback` **không chạy** khi `value` đã có. Điều đó khác với truyền kết quả đã tính:

```ts
const expensive = (): number => {
  console.log("Đã tính");
  return 99;
};

const eagerResult = getOrElse(10, () => expensive());
// Cũng không gọi expensive khi đã có 10.
```

Nếu thay đổi API thành nhận `fallback: A` và gọi `getOrElse(10, expensive())`, JavaScript sẽ **tính `expensive()` trước khi vào hàm**, dù sau đó không sử dụng.

### Thunk không đồng nghĩa với memoization

```ts
let calls = 0;

const generated: Thunk<number> = () => {
  calls += 1;
  return calls;
};

generated(); // 1
generated(); // 2
```

Gọi hai lần sẽ tính hai lần. **Call by need** là chiến lược đánh giá lười có **chia sẻ kết quả**; còn thunk thông thường chỉ trì hoãn, không tự nhớ kết quả.

Một `() => Promise<A>` cũng có thể dùng để **trì hoãn thời điểm khởi động một tác vụ bất đồng bộ**:

```ts
type Task<A> = () => Promise<A>;

const loadText: Task<string> = () =>
  Promise.resolve("hello");

// Định nghĩa loadText chưa gọi tác vụ.
// loadText() tạo Promise khi được gọi.
```

Nhưng `Promise` đã tạo không nhất thiết lazy; executor của `new Promise` chạy khi khởi tạo. Tên `Thunk`, `IO` hay `Task` chỉ có ý nghĩa khi **hợp đồng thời điểm thực thi** được triển khai đúng.

### Không tự động thuần chỉ vì dùng thunk

```ts
const logNow: Thunk<void> = () => console.log("hi");
```

`logNow` là hàm không tham số, nhưng **có tác dụng phụ khi gọi**. Kỹ thuật trì hoãn kiểm soát **khi nào** hiệu ứng xảy ra, không làm hiệu ứng biến mất.

## 17. Hàm bậc cao: kiểu tham số cũng có thể là hàm

Một tham số không nhất thiết là dữ liệu nguyên thủy; nó có thể là **một hàm khác**. Đây là điểm quan trọng của FP.

```ts
function transform<A, B>(
  value: A,
  f: (input: A) => B
): B {
  return f(value);
}

const result = transform(5, n => n * 2);
// 10
```

`transform` có hai tham số: một giá trị `A` và một hàm `A → B`. Ở góc nhìn toán học, nó nhận một **giá trị và một phép biến đổi**.

### Hợp thành hai hàm

```ts
const compose = <A, B, C>(
  outer: (b: B) => C,
  inner: (a: A) => B
): ((a: A) => C) =>
  a => outer(inner(a));

const trim = (s: string): string => s.trim();
const length = (s: string): number => s.length;

const trimmedLength = compose(length, trim);

trimmedLength("  fp  "); // 2
```

Kiểu của `compose` giúp đảm bảo đầu ra của `inner` khớp đầu vào của `outer`:

```text
inner: A → B
outer: B → C
compose(outer, inner): A → C
```

Cách biểu diễn hàm có kiểu như **đầu vào** của hàm khác là cơ sở cho `map`, `filter`, `reduce`, Functor và Monad. Tuy nhiên, tính hợp thành về kiểu không chứng minh callback không có tác dụng phụ; các quy luật biến đổi pipeline thường cần hàm thuần và khái niệm tương đương phù hợp.

## 18. Chọn giao diện nào cho bài toán thực tế?

Giả sử cần tính phí vận chuyển từ **khối lượng**, **quãng đường** và **mã dịch vụ**. Ta có nhiều lựa chọn:

### A. Nhiều tham số trực tiếp

```ts
const feeDirect = (
  weightKg: number,
  distanceKm: number,
  priority: boolean
): number =>
  weightKg * 1000 + distanceKm * 200 + (priority ? 5000 : 0);
```

Gọi:

```ts
feeDirect(2, 5, true); // 8000
```

Ưu: ngắn, dễ đọc với ít đối số. Nhược: hai số đều có thể bị đảo nhầm; một Boolean không mô tả rõ ý nghĩa bằng một kiểu miền cụ thể.

### B. Một tuple

```ts
type FeeTuple = readonly [
  weightKg: number,
  distanceKm: number,
  priority: boolean
];

const feeTuple = (
  [weightKg, distanceKm, priority]: FeeTuple
): number =>
  weightKg * 1000 + distanceKm * 200 + (priority ? 5000 : 0);

feeTuple([2, 5, true]); // 8000
```

Ưu: thuận tiện cho phép toán hình thức hoặc dữ liệu tuple đã có. Nhược: vị trí số dễ nhầm nếu không có quy ước rõ.

### C. Một record có tên trường

```ts
type DeliveryRequest = Readonly<{
  weightKg: number;
  distanceKm: number;
  service: "standard" | "priority";
}>;

const feeRecord = ({
  weightKg,
  distanceKm,
  service
}: DeliveryRequest): number =>
  weightKg * 1000 +
  distanceKm * 200 +
  (service === "priority" ? 5000 : 0);

feeRecord({
  distanceKm: 5,
  service: "priority",
  weightKg: 2
}); // 8000
```

Ưu: làm rõ đơn vị đo, tránh `boolean blindness` (*một biến Boolean khó tự giải thích tại nơi gọi*), dễ mở rộng khi có thêm thuộc tính nghiệp vụ.

### D. Currying để tạo hàm theo chính sách

```ts
type FeePolicy = Readonly<{
  pricePerKg: number;
  pricePerKm: number;
  prioritySurcharge: number;
}>;

const makeFeeCalculator = (policy: FeePolicy) =>
  (delivery: DeliveryRequest): number =>
    delivery.weightKg * policy.pricePerKg +
    delivery.distanceKm * policy.pricePerKm +
    (
      delivery.service === "priority"
        ? policy.prioritySurcharge
        : 0
    );

const calculateFee = makeFeeCalculator({
  pricePerKg: 1000,
  pricePerKm: 200,
  prioritySurcharge: 5000
});

calculateFee({
  weightKg: 2,
  distanceKm: 5,
  service: "priority"
}); // 8000
```

Dạng này **tách chính sách** khỏi dữ liệu từng yêu cầu. Có thể tiêm chính sách khác cho kiểm thử mà không đọc file cấu hình hoặc biến toàn cục ngay trong hàm.

**Không có một dạng luôn tốt nhất.** Chọn theo:

- Số lượng và vai trò của đối số.
- Mức ổn định của hợp đồng API.
- Khả năng tái sử dụng và partial application.
- Tần suất thay đổi chính sách.
- Nguy cơ đảo nhầm giá trị cùng kiểu.
- Yêu cầu về hiệu năng và chi phí cấp phát.
- Cần dữ liệu truyền qua ranh giới/serialize hay chỉ chạy nội bộ.

## 19. Sai lầm thường gặp khi biểu diễn đầu vào

| Nhận định | Vì sao chưa đúng? |
| --- | --- |
| “Hàm không tham số luôn thuần.” | Nó có thể đọc thời gian, random, I/O hoặc sửa biến ngoài. |
| “Hàm có một tham số chỉ phụ thuộc một dữ kiện.” | Tham số có thể là record lớn; closure cũng có thể chứa dữ kiện ẩn. |
| “Hai tham số `number` là đủ để tránh nhầm vai trò.” | Không; đổi chỗ `price` và `quantity` có thể vẫn hợp kiểu. |
| “Currying và partial application là một.” | Currying đổi cấu trúc hàm, partial application cố định một số đối số. |
| “`f(a)(b)` luôn tương đương hoàn toàn `f(a,b)`.” | Với hiệu ứng, thời điểm gọi, closure, `this` hoặc identity, quan sát runtime có thể khác. |
| “`void`, `undefined` và `Unit` là một khái niệm y hệt.” | Chúng có vai trò khác theo hệ kiểu và ngôn ngữ; cần xét ngữ cảnh. |
| “Tham số optional và default đồng nghĩa.” | Optional cho phép `undefined`; default còn có phép tính khởi tạo khi bị thiếu/`undefined`. |
| “Rest parameter là một số lượng tham số tĩnh bằng số phần tử truyền vào.” | Rest gom nhiều đối số runtime thành mảng. |
| “Dùng `readonly` là dữ liệu chắc chắn bất biến ở runtime.” | TypeScript kiểm tra tĩnh; dữ liệu vẫn có thể bị mutation qua tham chiếu khác. |
| “Một thunk có thể chạy nhiều lần nhưng luôn dùng kết quả cache.” | Trì hoãn không đồng nghĩa memoization. |
| “TypeScript bảo đảm mọi đầu vào từ mạng đều đúng kiểu.” | Dữ liệu bên ngoài cần kiểm tra runtime trước khi coi là kiểu miền. |
| “Chữ ký `(a:A,b:B)=>C` chứng minh hàm luôn trả `C`.” | Hàm có thể ném lỗi, không kết thúc hoặc xảy ra lỗi runtime. |

### Một lỗi rất thực tế: giá trị mặc định làm mất thông tin

```ts
const normalizeQuantity = (quantity = 1) => quantity;

normalizeQuantity(); // 1
```

Trong form đặt hàng, nếu người dùng **quên nhập số lượng** nhưng nghiệp vụ yêu cầu bắt buộc, mặc định `1` có thể che giấu lỗi. Việc dùng default chỉ phù hợp khi **chính sách nghiệp vụ cho phép** tự chọn giá trị đó.

### Một lỗi khác: đóng gói quá mức

```ts
type Everything = {
  httpRequest: unknown;
  database: unknown;
  logger: unknown;
  user: unknown;
  settings: unknown;
};
```

Một hàm tính phí chỉ cần `DeliveryRequest` và `FeePolicy` không nên nhận cả object trên. **Số tham số ít không có nghĩa phụ thuộc ít** nếu tham số duy nhất chứa toàn bộ trạng thái ứng dụng.

## 20. Thực hành: tách đầu vào, xác thực và tính toán thuần

Giả sử form nhập `quantity` ở dạng chuỗi. Hàm thuần tính tiền chỉ nên nhận **số lượng đã hợp lệ**, không tự đọc DOM, query string hoặc response mạng.

Ta tạo kiểu lỗi đầu vào:

```ts
type QuantityError =
  | Readonly<{ kind: "not_integer"; raw: string }>
  | Readonly<{ kind: "outside_range"; min: number; max: number }>;

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;
```

Tạo parser:

```ts
const parseQuantity = (
  raw: string
): Result<number, QuantityError> => {
  const text = raw.trim();

  if (!/^[0-9]+$/.test(text)) {
    return {
      ok: false,
      error: { kind: "not_integer", raw: text }
    };
  }

  const quantity = Number(text);

  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > 100
  ) {
    return {
      ok: false,
      error: { kind: "outside_range", min: 1, max: 100 }
    };
  }

  return { ok: true, value: quantity };
};
```

Một hàm tính toán độc lập giao diện:

```ts
type PricePolicy = Readonly<{
  unitPriceCents: number;
  discountRate: number;
}>;

const calculateCents = (
  quantity: number,
  policy: PricePolicy
): number =>
  Math.round(
    quantity * policy.unitPriceCents * (1 - policy.discountRate)
  );
```

Với ví dụ:

```ts
const policy: PricePolicy = {
  unitPriceCents: 1000,
  discountRate: 0.1
};

const parsed = parseQuantity("3");

if (parsed.ok) {
  const total = calculateCents(parsed.value, policy);
  // total === 2700
}
```

Ta có hai tầng:

```mermaid
flowchart TD
    A["Đầu vào chuỗi từ form/API"] --> B["parseQuantity(raw)"]
    B --> C{"Result?"}
    C -->|Err| D["Thông báo lỗi nhập liệu"]
    C -->|Ok| E["quantity: number hợp lệ"]
    E --> F["calculateCents(quantity, policy)"]
    F --> G["total: number"]
```

Tuy nhiên, **phần tính tiền trên là mô hình minh họa**. Trong hệ thống tiền tệ thực tế cần xác thực `policy`, định nghĩa đơn vị tiền, quy tắc làm tròn và kiểm tra kết quả số nguyên an toàn; tỷ lệ giảm giá dạng dấu phẩy động có thể không phù hợp cho mọi sản phẩm. Nếu cần tính đúng tuyệt đối, có thể biểu diễn chiết khấu bằng **tử số/mẫu số nguyên** và tính toán trên số nguyên an toàn hoặc `bigint` với chính sách làm tròn rõ ràng.

Điều cần rút ra: **parse đầu vào, áp dụng quy tắc và thực hiện I/O** là những trách nhiệm khác nhau. Tách chúng giúp cùng `calculateCents` dùng được cho web, CLI, job hoặc kiểm thử không có UI.

## 21. Bài tập và lời giải mẫu

### Bài 1 — phân loại số lượng tham số

Cho:

```ts
const a = () => 5;
const b = (x: number) => x * 2;
const c = (x: number, y: number) => x + y;
const d = ({ x, y }: { x: number; y: number }) => x + y;
```

Hỏi: mỗi hàm có bao nhiêu **tham số khai báo**, và hàm nào thực chất sử dụng hai dữ kiện đầu vào?

**Đáp án:** `a` có 0; `b` có 1; `c` có 2; `d` có 1 tham số object được destructure. Cả `c` và `d` đều dùng hai dữ kiện `x`,`y`, dù cú pháp khác nhau.

### Bài 2 — kiểm tra tính thuần

```ts
let setting = 10;
const f = (): number => setting * 2;
```

Hàm `f` có thuần theo đầu vào tường minh không? Hãy sửa để dễ kiểm thử.

**Đáp án:** Không nếu `setting` có thể thay đổi bên ngoài giữa các lời gọi; cùng `()` có thể trả kết quả khác. Sửa:

```ts
const twice = (setting: number): number => setting * 2;
```

Sau đó người gọi **truyền giá trị cụ thể**, không để hàm tự đọc biến ngoài.

### Bài 3 — đổi từ hai tham số sang tuple

Cho:

```ts
const distance = (x: number, y: number): number =>
  Math.hypot(x, y);
```

Viết hàm nhận một tuple hai số.

**Một đáp án:**

```ts
const distanceTuple = (
  [x, y]: readonly [number, number]
): number => Math.hypot(x, y);

distanceTuple([3, 4]); // 5
```

### Bài 4 — đổi từ nhiều tham số sang record

```ts
const makeUser = (
  id: string,
  active: boolean
) => ({ id, active });
```

Tạo kiểu `UserInput` và hàm nhận một record, tránh nhầm `active` với một Boolean khác.

**Gợi ý:**

```ts
type UserInput = Readonly<{ id: string; active: boolean }>;

const makeUserFromRecord = ({ id, active }: UserInput) =>
  ({ id, active });

makeUserFromRecord({ active: true, id: "u1" });
```

### Bài 5 — currying và partial application

Cho:

```ts
const multiply = (a: number, b: number): number => a * b;
```

Hãy tạo hàm `triple` **không sửa `multiply`**.

**Một đáp án:**

```ts
const triple = (b: number): number => multiply(3, b);

triple(7); // 21
```

Đây là **partial application**. Nếu muốn dạng curried:

```ts
const multiplyCurried = curry2(multiply);
const tripleCurried = multiplyCurried(3);
```

### Bài 6 — optional và default

Giải thích kết quả:

```ts
const label = (name = "Guest") => `Hi ${name}`;

label();
label(undefined);
label("");
```

**Đáp án:** Lần lượt là `"Hi Guest"`, `"Hi Guest"` và `"Hi "`. Chuỗi rỗng là giá trị có mặt; default **không** thay nó.

### Bài 7 — rest và đầu vào rỗng

Cho:

```ts
const product = (...values: number[]) =>
  values.reduce((result, x) => result * x, 1);
```

`product()` trả gì? Vì sao `1` hợp lý ở đây?

**Đáp án:** Trả `1`, vì `1` là **phần tử đơn vị của phép nhân**. Cũng như tổng rỗng có thể trả `0`, tích rỗng có thể trả `1` theo quy ước đại số. Nếu nghiệp vụ không chấp nhận danh sách rỗng, nên kiểm tra riêng thay vì ngầm trả đơn vị.

### Bài 8 — thunk và thời điểm thực thi

```ts
const create = () => {
  console.log("RUN");
  return 10;
};

const value = create();
const thunk = () => create();
```

Khi nào xuất hiện log?

**Đáp án:** `create()` chạy ngay khi gán `value`, nên in `"RUN"` một lần. Khi gán `thunk`, `create` **chưa chạy** qua hàm đó; mỗi lần gọi `thunk()` sẽ in thêm một lần.

### Bài 9 — chọn dạng tham số

Một hàm tính phí cần `region`, `service`, `weightKg`, `distanceKm`, `insuranceCents`, `isFragile`. Nên dùng sáu tham số trực tiếp hay một record?

**Gợi ý đáp án:** Một **record có tên trường và kiểu nghiệp vụ** thường dễ đọc, hạn chế nhầm tham số cùng kiểu và thuận tiện thay đổi quy tắc. Có thể tách `DeliveryRequest` và `DeliveryPolicy` nếu một nhóm thuộc yêu cầu còn nhóm kia là chính sách; không nên gộp mọi thứ không liên quan vào một object khổng lồ.

### Bài 10 — lỗi khi dữ liệu đến từ API

Một hàm khai báo:

```ts
const charge = (amount: number) => amount * 2;
```

Có thể truyền trực tiếp `JSON.parse(body)` và tin rằng TypeScript sẽ bảo đảm `amount` là số dương hữu hạn không?

**Đáp án:** Không. Dữ liệu từ JSON là dữ liệu runtime chưa đáng tin; cần kiểm tra loại, miền giá trị, đơn vị tiền và quy tắc nghiệp vụ trước khi đưa vào phép tính. Chữ ký `number → number` không chứa mọi giới hạn nghiệp vụ.

## 22. Checklist khi thiết kế đầu vào cho hàm

Trước khi chốt một hàm, hãy trả lời:

1. **Hàm thực sự phụ thuộc dữ liệu nào?** Có phụ thuộc ẩn qua closure, trạng thái ngoài, đồng hồ hay I/O không?
2. **Có cần tham số không?** Nếu không cần dữ liệu và chỉ trả hằng số, dùng giá trị trực tiếp có đơn giản hơn không?
3. **Nhiều tham số trực tiếp hay một record?** Các đối số cùng kiểu có dễ hoán đổi không? Tên trường có làm ý nghĩa rõ hơn không?
4. **Tuple có phù hợp không?** Thứ tự vị trí có ổn định và tự nhiên không?
5. **Có cơ hội currying/partial application không?** Một phần đầu vào có được cố định để tái sử dụng hàm không?
6. **Tham số thiếu có nghĩa gì?** Hợp lệ và dùng default, thiếu giá trị kiểu `Option`, hay lỗi cần `Result`?
7. **Đầu vào biến thiên có quy tắc cho trường hợp rỗng không?** `rest`/danh sách có phần tử đơn vị hay cần báo lỗi?
8. **Dữ liệu bên ngoài đã được xác thực chưa?** Kiểu tĩnh có phản ánh các quy tắc runtime không?
9. **Callback có thể có tác dụng phụ không?** Thời điểm gọi, số lần gọi và khả năng đánh giá lười có được nêu rõ không?
10. **Có thể kiểm thử hàm bằng dữ liệu đầu vào–đầu ra không?** Hay phải dựng cả DB/HTTP/UI chỉ để kiểm tra một phép tính?
11. **Kiểu đầu ra có nói rõ thất bại dự kiến không?** `Option`, `Result` hoặc kiểu miền khác có phù hợp hơn trả `null` tùy tiện không?
12. **Chi phí và tính dễ đọc cân bằng thế nào?** Một record, tuple hoặc closure bổ sung có thực sự mang lại lợi ích so với tham số trực tiếp không?

**Điều cần nhớ:** hàm không tham số, hàm nhiều tham số, tuple, record và currying là những **cách tổ chức giao diện đầu vào**. Chúng không tự quyết định tính thuần, tính toàn phần hoặc khả năng phát sinh tác dụng phụ. Khi đầu vào được mô hình hóa tường minh bằng **kiểu và giá trị mang ý nghĩa nghiệp vụ**, các hàm dễ hợp thành, dễ kiểm thử và ít bị phụ thuộc ngầm; đó là bước đầu quan trọng để xây phần tính toán thuần và kiểm soát hiệu ứng trong thiết kế phần mềm.
