# Monoid: bổ sung phần tử đơn vị để xử lý cả trường hợp rỗng

Giả sử cần tính tổng các khoản tiền trong một danh sách. Với `[10, 20, 30]`, kết quả là `60`. Nhưng nếu danh sách **không có phần tử nào**, chương trình nên trả về gì? Với phép cộng, câu trả lời tự nhiên là `0`; với phép nhân là `1`; với phép nối chuỗi là chuỗi rỗng `""`. Những giá trị khác nhau đó có chung một vai trò đại số: **phần tử đơn vị** (*identity element*).

Trong lập trình hàm (*functional programming*), một **Monoid** là cấu trúc cho phép kết hợp các giá trị cùng kiểu theo một phép toán **có tính kết hợp** (*associative*) và có **phần tử đơn vị hai phía**. Nhờ vậy, có thể tổng hợp tập dữ liệu bất kỳ, bao gồm tập rỗng, bằng một quy tắc thống nhất. Đây là nền tảng để hiểu `fold`/`reduce`, tổng hợp dữ liệu, hợp thành các phép biến đổi và đôi khi chia nhỏ công việc để xử lý song song.

Tuy nhiên, **không thể chọn một “giá trị mặc định” tùy ý rồi gọi nó là phần tử đơn vị**. Giá trị ấy phải thỏa luật cụ thể với phép kết hợp đang dùng. Khi phép toán chưa có phần tử đơn vị trong miền dữ liệu ban đầu, ta có thể **mở rộng miền** bằng cách bổ sung một phần tử mới; đó là trọng tâm của bài học này.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Semigroup** và **Monoid**, nêu đúng các luật đóng, kết hợp và đơn vị.
2. Chứng minh hoặc bác bỏ một giá trị đề xuất là phần tử đơn vị của phép toán.
3. Giải thích cách bổ sung phần tử đơn vị cho một Semigroup và vì sao việc này giải quyết trường hợp rỗng.
4. Viết `Monoid<T>` và tổng hợp dữ liệu với `reduce`, `foldMap` trong TypeScript mà không sửa đầu vào.
5. Xử lý đúng những phép tổng hợp khó chọn giá trị cho tập rỗng, như `min`, `max` và trung bình cộng.
6. Nhận ra các giới hạn thực tế: số thực dấu phẩy động, thứ tự phần tử, mutation, phạm vi chia sẻ dữ liệu và điều kiện để chia nhóm dữ liệu an toàn.

## 1. Từ phép kết hợp đến Semigroup

Ta bắt đầu với một tập hợp các giá trị `S` và một phép kết hợp nhị phân, ký hiệu `⊕`. Phép này nhận **hai giá trị thuộc `S`** và trả về **một giá trị cũng thuộc `S`**:

\[
\oplus : S \times S \longrightarrow S.
\]

Điều kiện trên được gọi là **tính đóng** (*closure*). Ví dụ, tổng của hai số nguyên vẫn là một số nguyên; phép nối của hai chuỗi vẫn tạo ra một chuỗi. Nhưng một hàm nhận hai số và trả về một đối tượng khác kiểu không phải phép kết hợp trên cùng tập số `S`.

Nếu phép toán còn thỏa **tính kết hợp**:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\qquad \forall a,b,c\in S,
\]

thì cặp `(S, ⊕)` tạo thành một **Semigroup**. Ý nghĩa thực tế: ta có thể **đổi cách đặt ngoặc** khi gộp nhiều giá trị mà không đổi kết quả, với giả định đang xét phép bằng nhau theo ngữ nghĩa thích hợp.

Ví dụ trên các số nguyên trong toán học:

```text
(2 + 3) + 5 = 2 + (3 + 5) = 10
```

Phép cộng các số nguyên có tính kết hợp. Ngược lại, phép trừ không có tính kết hợp:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Do hai vế khác nhau, phép trừ không tạo Semigroup trên tập số nguyên với chính phép trừ ấy. Tương tự, `reduce` có thể dùng callback trừ liên tiếp, nhưng điều đó không biến phép trừ thành Monoid.

**Lưu ý về dấu phẩy động:** số `number` trong JavaScript thường là IEEE 754 binary64. Phép cộng `number` có thể **không kết hợp chính xác** vì làm tròn, dù phép cộng số thực lý tưởng có tính kết hợp. Ta sẽ trở lại giới hạn này khi bàn về tính đúng của phép gộp.

## 2. Monoid = Semigroup + phần tử đơn vị

Một **Monoid** là một tập `S` cùng phép `⊕` thỏa hai luật:

1. **Kết hợp:** `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)`.
2. **Đơn vị hai phía:** tồn tại `e ∈ S` sao cho `e ⊕ a = a` **và** `a ⊕ e = a` với mọi `a ∈ S`.

Viết ngắn gọn:

\[
\boxed{\ (S,\oplus,e)\text{ là Monoid}\ }
\]
\[
\begin{aligned}
(a\oplus b)\oplus c &= a\oplus(b\oplus c),\\
e\oplus a &= a,\\
a\oplus e &= a.
\end{aligned}
\]

Ta còn ngầm hiểu `⊕` **đóng** trên `S`. Hai phương trình đơn vị phải cùng đúng; một giá trị chỉ là đơn vị bên trái, nhưng làm thay đổi kết quả khi ở bên phải, **chưa đủ**.

Một Monoid có phần tử đơn vị **duy nhất** đối với phép toán đã chọn. Nếu `e` và `f` đều là đơn vị, thì:

```text
e ⊕ f = f    (vì e là đơn vị bên trái)
e ⊕ f = e    (vì f là đơn vị bên phải)
=> e = f
```

**Phép toán và miền dữ liệu phải được xác định cùng nhau.** Số `0` là đơn vị của phép **cộng**, nhưng không phải đơn vị của phép **nhân**. Chuỗi rỗng là đơn vị của phép **nối chuỗi**, nhưng không có lý do là đơn vị cho mọi phép toán khác trên chuỗi.

| Miền và phép toán | Phần tử đơn vị | Vì sao? |
| --- | --- | --- |
| Số nguyên, cộng `+` | `0` | `0 + a = a = a + 0` |
| Số nguyên, nhân `×` | `1` | `1 × a = a = a × 1` |
| Chuỗi, nối `+` | `""` | Nối chuỗi rỗng vào hai phía không đổi chuỗi |
| Danh sách, nối danh sách | `[]` | Nối danh sách rỗng vào hai phía giữ nguyên nội dung |
| Boolean, phép OR | `false` | `false OR a = a` |
| Boolean, phép AND | `true` | `true AND a = a` |
| Tập hợp, hợp `∪` | `∅` | `A ∪ ∅ = A = ∅ ∪ A` |

Trong bảng, luật được hiểu theo **giá trị và ngữ nghĩa toán học** của tập hợp, danh sách, Boolean và số nguyên. Khi triển khai bằng JavaScript, cần phân biệt bằng nhau về **nội dung** với bằng nhau về **tham chiếu đối tượng**.

### Đơn vị không đồng nghĩa với “giá trị nhỏ nhất”

Đơn vị của phép nhân là `1`, dù `0` nhỏ hơn `1`; đơn vị của phép AND là `true`, dù đôi khi `false` được xem là giá trị mặc định của kiểu Boolean. **Đơn vị phụ thuộc phép kết hợp**, không phụ thuộc “giá trị mặc định” của ngôn ngữ.

## 3. Vì sao cần phần tử đơn vị để gấp tập rỗng?

Với Semigroup, ta có thể gộp một danh sách **không rỗng**:

```text
[a, b, c]
   ↓
(a ⊕ b) ⊕ c
```

Nhưng khi danh sách rỗng, không có phần tử nào để bắt đầu. Nếu đã có Monoid với đơn vị `e`, ta có thể định nghĩa phép gấp thống nhất:

```text
fold([],       ⊕, e) = e
fold([a],      ⊕, e) = e ⊕ a = a
fold([a,b],    ⊕, e) = (e ⊕ a) ⊕ b
fold([a,b,c],  ⊕, e) = ((e ⊕ a) ⊕ b) ⊕ c
```

Giá trị `e` cho ta kết quả **có nghĩa theo luật** khi không có phần tử, đồng thời không làm ảnh hưởng kết quả của các danh sách khác. Điều này tương ứng với giá trị khởi tạo trong `Array.prototype.reduce`:

```ts
const values = [2, 3, 5];

const sum = values.reduce((acc, x) => acc + x, 0);
const product = values.reduce((acc, x) => acc * x, 1);

console.log(sum);     // 10
console.log(product); // 30

const empty: number[] = [];
console.log(empty.reduce((acc, x) => acc + x, 0)); // 0
console.log(empty.reduce((acc, x) => acc * x, 1)); // 1
```

Nếu không truyền `initialValue`, `reduce` dùng phần tử có mặt đầu tiên làm accumulator; với mảng rỗng hoặc mảng thưa không có phần tử, nó ném `TypeError`:

```ts
const empty: number[] = [];

// empty.reduce((acc, x) => acc + x);
// TypeError: Reduce of empty array with no initial value
```

Một API `reduce` luôn có giá trị khởi tạo có thể xử lý mảng rỗng mà không phải xây dựng nhánh điều kiện cho mỗi lời gọi. **Tuy nhiên, không phải mọi `reduce` là một Monoid**: callback có thể nhận kiểu accumulator khác kiểu phần tử, phụ thuộc vị trí, gây tác dụng phụ hoặc dùng phép không kết hợp. Monoid là hợp đồng đại số mạnh hơn một lời gọi phương thức.

### Tại sao `all([])` thường là `true`?

Xét phép kiểm tra “**tất cả** phần tử thỏa điều kiện”. Ta gộp các kết quả Boolean bằng AND:

```ts
const allPassed = (checks: readonly boolean[]): boolean =>
  checks.reduce((acc, ok) => acc && ok, true);

allPassed([true, true, false]); // false
allPassed([]);                  // true
```

Đơn vị của AND là `true`. Với tập rỗng, không có một phần tử nào vi phạm điều kiện “tất cả đều đạt”. Đây là **chân lý rỗng** (*vacuous truth*) trong logic, và được nhất quán với định nghĩa Monoid.

Tương tự, `any([])` theo OR có giá trị `false` vì không có phần tử nào thỏa:

```ts
const anyPassed = (checks: readonly boolean[]): boolean =>
  checks.reduce((acc, ok) => acc || ok, false);
```

Nếu yêu cầu nghiệp vụ muốn danh sách kiểm tra rỗng là **“không hợp lệ”** thay vì `true`, hãy mô hình hóa quy tắc “phải có ít nhất một kiểm tra” **riêng** với phép AND; đừng bí mật đổi đơn vị của AND thành `false`.

## 4. Bổ sung phần tử đơn vị cho một Semigroup

Một Semigroup có tính kết hợp nhưng **có thể chưa có phần tử đơn vị trong miền dữ liệu đang xét**. Ví dụ, tập các **chuỗi không rỗng** với phép nối tạo thành Semigroup: nối hai chuỗi không rỗng vẫn không rỗng và có tính kết hợp. Nhưng chuỗi rỗng `""` **không thuộc tập chuỗi không rỗng**, nên phép nối trên miền này chưa có đơn vị nội tại.

Ta có thể mở rộng miền thành **mọi chuỗi**, bao gồm `""`. Khi đó:

```text
Miền ban đầu:   { "a", "b", "ab", "ba", ... }   (không rỗng)
Phép gộp:       ghép chuỗi

Miền mở rộng:  { "", "a", "b", "ab", "ba", ... }
Đơn vị thêm:   ""
```

Tương tự, tập số nguyên dương với phép cộng có tính kết hợp nhưng không chứa `0`. Khi mở rộng thành tập số nguyên không âm, `0` trở thành đơn vị.

### Cách xây dựng tổng quát: thêm một giá trị `None`

Với một Semigroup bất kỳ `(S, ⊕)`, ta có thể tạo miền mới `S'` gồm **mọi giá trị cũ và một phần tử mới** `e` (đảm bảo `e` khác với mọi phần tử đã có), rồi định nghĩa:

\[
\begin{aligned}
a \otimes b &= a\oplus b &&\text{khi }a,b\in S,\\
e \otimes a &= a,\\
a \otimes e &= a,\\
e \otimes e &= e.
\end{aligned}
\]

Phép `⊗` giữ nguyên phép kết hợp trên những giá trị cũ; phần tử mới chỉ đóng vai trò đơn vị. Tính kết hợp được bảo toàn vì mọi trường hợp chứa `e` đều rút về trường hợp đơn giản hơn, còn trường hợp toàn phần tử cũ đã có tính kết hợp.

Trong lập trình, ta thường biểu diễn phần tử mới bằng một nhánh kiểu dữ liệu, như `None` hoặc `null` nếu `null` **không vốn là giá trị hợp lệ** của miền ban đầu. Cấu trúc “giá trị có thể có hoặc không” thường được gọi là `Option<T>` hoặc `Maybe<T>`.

### Ví dụ: tính `max` mà không phải đoán giá trị rỗng

Nếu chỉ xét các số thực hữu hạn, phép `max` có tính kết hợp nhưng **không có một số hữu hạn nào** nhỏ hơn hoặc bằng mọi số hữu hạn để làm đơn vị. Dùng `0` làm seed là sai khi dữ liệu toàn số âm:

```ts
const temperatures = [-10, -5];

const wrong = temperatures.reduce((acc, x) => Math.max(acc, x), 0);
console.log(wrong); // 0 — không có trong dữ liệu
```

Ta có thể bổ sung trạng thái “chưa có giá trị” và định nghĩa Monoid trên miền mở rộng `number | null`, với tiền điều kiện các số thực sự là **hữu hạn** và không phải `NaN`:

```ts
type OptionalMax = number | null;

function combineMax(a: OptionalMax, b: OptionalMax): OptionalMax {
  if (a === null) return b;
  if (b === null) return a;
  return Math.max(a, b);
}

function maximum(values: readonly number[]): OptionalMax {
  return values.reduce<OptionalMax>(
    (acc, value) => combineMax(acc, value),
    null,
  );
}

console.log(maximum([-10, -5])); // -5
console.log(maximum([]));        // null: không có phần tử
```

`null` là đơn vị vì `combineMax(null, a) = a = combineMax(a, null)`. Các giá trị số vẫn được so sánh bằng phép `max` như ban đầu. Nếu hệ thống cần chấp nhận `NaN`, `null` như dữ liệu thật, hoặc vô cực, phải mô hình hóa miền và quy tắc so sánh rõ ràng; không thể áp dụng nguyên xi ví dụ này.

Việc mở rộng miền **không đồng nghĩa luôn thêm chính số `0`**. Với `max`, ta có thể chọn biểu diễn toán học mở rộng chứa `−∞` làm đơn vị, nhưng trong một chương trình nghiệp vụ, `null`/`None` thường diễn đạt rõ “không có dữ liệu”, tránh nhầm một sentinel với giá trị có thể xuất hiện thật.

## 5. Mô hình hóa Monoid trong TypeScript

Một mô hình đơn giản có thể biểu diễn Monoid bằng **giá trị đơn vị** và **hàm kết hợp**:

```ts
type Semigroup<T> = Readonly<{
  combine: (left: T, right: T) => T;
}>;

type Monoid<T> = Semigroup<T> & Readonly<{
  empty: T;
}>;

function foldMonoid<T>(
  values: readonly T[],
  monoid: Monoid<T>,
): T {
  return values.reduce(
    (acc, value) => monoid.combine(acc, value),
    monoid.empty,
  );
}
```

Chữ `empty` là **tên của đơn vị**, không bắt buộc là “rỗng” theo nghĩa hiển thị. Chẳng hạn Monoid nhân có `empty = 1`, Boolean AND có `empty = true`.

### 5.1. Ví dụ số nguyên bằng `bigint`

Trong ví dụ lý thuyết, cộng số nguyên có tính kết hợp chính xác. TypeScript/JavaScript có kiểu `bigint` giúp thực hiện phép cộng số nguyên mà không chịu giới hạn độ chính xác của `number` ở những giá trị lớn:

```ts
const sumBigInt: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => a + b,
};

const productBigInt: Monoid<bigint> = {
  empty: 1n,
  combine: (a, b) => a * b,
};

foldMonoid([2n, 3n, 5n], sumBigInt);     // 10n
foldMonoid([], sumBigInt);               // 0n
foldMonoid([2n, 3n, 5n], productBigInt); // 30n
foldMonoid([], productBigInt);           // 1n
```

`bigint` là kiểu số nguyên với tính toán chính xác cho các phép này trong giới hạn tài nguyên khả dụng; nó **không trộn trực tiếp** với `number` trong cùng biểu thức số học. Ví dụ dùng cú pháp `bigint` cần môi trường JavaScript/TypeScript hỗ trợ `BigInt` (chẳng hạn target ES2020 trở lên).

### 5.2. Ví dụ chuỗi và mảng bất biến

```ts
const textMonoid: Monoid<string> = {
  empty: '',
  combine: (a, b) => a + b,
};

foldMonoid(['Hello', ', ', 'FP'], textMonoid); // 'Hello, FP'
foldMonoid([], textMonoid);                   // ''

function arrayMonoid<T>(): Monoid<readonly T[]> {
  return {
    empty: [],
    combine: (a, b) => [...a, ...b],
  };
}

foldMonoid([[1], [2, 3]], arrayMonoid<number>()); // [1, 2, 3]
foldMonoid([], arrayMonoid<number>());             // []
```

`combine` cho mảng tạo **một mảng mới** mỗi lần, không gọi `push` trên đầu vào hay trên seed. `readonly` là ràng buộc ở thời điểm kiểm tra kiểu, không đóng băng dữ liệu lúc chạy. Khi dùng mảng hoặc đối tượng làm `empty`, không được tùy tiện sửa giá trị đó rồi tái sử dụng cùng một đối tượng cho các lần gọi sau.

**Luật trên mảng nói về bằng nhau theo nội dung**, không nhất thiết bằng nhau theo tham chiếu. Ví dụ `[].concat([1])` cho mảng có cùng nội dung `[1]`, nhưng kết quả có thể là đối tượng mảng khác; phép so sánh `===` không phải cách kiểm chứng luật Monoid cho mảng.

## 6. Từ `map` và `fold` đến `foldMap`

Không phải lúc nào đầu vào và kết quả tích lũy cũng có **cùng kiểu**. Chẳng hạn đầu vào là các đơn hàng, còn kết quả là tổng tiền. Một mẫu phổ biến trong FP là:

1. **Biến mỗi phần tử đầu vào** thành một giá trị thuộc Monoid kết quả.
2. **Gộp** tất cả giá trị vừa tạo bằng phép `combine` và đơn vị `empty`.

Mẫu này được gọi là **`foldMap`**:

```ts
function foldMap<A, B>(
  items: readonly A[],
  measure: (item: A) => B,
  monoid: Monoid<B>,
): B {
  return items.reduce(
    (acc, item) => monoid.combine(acc, measure(item)),
    monoid.empty,
  );
}

const lengths = ['hi', 'monoid', 'fp'];
const totalLength = foldMap(
  lengths,
  (word) => BigInt(word.length),
  sumBigInt,
);

console.log(totalLength); // 10n
```

Hàm `measure` là phép chuyển từ phần tử kiểu `A` sang một đại lượng kiểu `B`; `Monoid<B>` quy định cách gộp các đại lượng ấy. Tập rỗng vẫn cho kết quả `empty`; chương trình không cần biết “phần tử đầu tiên” là gì.

Liên hệ với kiến thức rộng hơn: phép `map` mang ý tưởng ánh xạ trong **Functor**; việc ghép các phép tính có ngữ cảnh kiểu `Option`/`Result` đôi khi được mô tả bằng **Monad**. Nhưng riêng `foldMap` ở đây chỉ cần một hàm ánh xạ và một Monoid kết quả, **không cần triển khai Monad**.

### Tại sao không phải mọi `reduce` đều là `foldMap`?

`reduce` có thể nhận một callback bất kỳ, thậm chí cập nhật đối tượng dùng chung, dựa vào chỉ số hoặc làm phép trừ. Còn `foldMap` dựa trên một **phép kết hợp có luật**. Nhờ các luật, ta có thể suy luận về trường hợp rỗng, chia khối và đặt ngoặc mà không phụ thuộc chi tiết vòng lặp.

## 7. Ví dụ thực tế: tổng hợp doanh thu và số đơn hàng

Giả sử đã kiểm tra đầu vào ở biên hệ thống: mỗi dòng bán hàng có số lượng và giá tính theo đơn vị nhỏ nhất của tiền tệ, dùng **số nguyên an toàn**, không tràn phạm vi khi cộng nhân. Ta muốn trả về **số dòng**, **tổng doanh thu** và **doanh thu theo loại** trong một lượt duyệt.

```ts
type Category = 'book' | 'course';

type Sale = Readonly<{
  category: Category;
  unitCents: number;
  quantity: number;
}>;

type Summary = Readonly<{
  lineCount: number;
  totalCents: number;
  byCategory: Readonly<Record<Category, number>>;
}>;

const summaryMonoid: Monoid<Summary> = {
  empty: {
    lineCount: 0,
    totalCents: 0,
    byCategory: { book: 0, course: 0 },
  },
  combine: (a, b) => ({
    lineCount: a.lineCount + b.lineCount,
    totalCents: a.totalCents + b.totalCents,
    byCategory: {
      book: a.byCategory.book + b.byCategory.book,
      course: a.byCategory.course + b.byCategory.course,
    },
  }),
};

const sales: readonly Sale[] = [
  { category: 'book', unitCents: 800, quantity: 2 },
  { category: 'course', unitCents: 500, quantity: 1 },
  { category: 'book', unitCents: 300, quantity: 3 },
];

function summarizeSales(items: readonly Sale[]): Summary {
  return foldMap(
    items,
    (item): Summary => {
      const amount = item.unitCents * item.quantity;
      return {
        lineCount: 1,
        totalCents: amount,
        byCategory: {
          book: item.category === 'book' ? amount : 0,
          course: item.category === 'course' ? amount : 0,
        },
      };
    },
    summaryMonoid,
  );
}

console.log(summarizeSales(sales));
// {
//   lineCount: 3,
//   totalCents: 3000,
//   byCategory: { book: 2500, course: 500 }
// }

console.log(summarizeSales([]));
// {
//   lineCount: 0,
//   totalCents: 0,
//   byCategory: { book: 0, course: 0 }
// }
```

Ta đang kết hợp ba Monoid đơn giản: **đếm bằng cộng**, **doanh thu bằng cộng**, và **hai tổng theo loại bằng cộng**. Tích Descartes của các Monoid có thể kết hợp thành một Monoid cho bản ghi `Summary` bằng cách kết hợp từng trường.

Phép `combine` trả về đối tượng mới và không sửa `a` hoặc `b`. Nếu sau này thay `byCategory` cố định bằng một Map chứa rất nhiều khóa, cần cân nhắc chi phí sao chép Map ở mỗi bước hoặc sử dụng cấu trúc dữ liệu bất biến có chia sẻ cấu trúc. Monoid mô tả **luật kết hợp**, chứ không bắt buộc một chiến lược cấp phát bộ nhớ duy nhất.

## 8. Tính trung bình: không phải cứ chọn `0` là giải quyết được tập rỗng

Phép tính trung bình cộng giúp thấy sự khác biệt giữa **phép kết hợp** và **phép biến đổi kết quả sau khi gộp**.

Nếu cố gộp “trung bình của nhóm A” với “trung bình của nhóm B” bằng cách lấy trung bình hai số trung bình, kết quả thường **sai** khi nhóm có kích thước khác nhau:

```text
Nhóm A: [10]             trung bình = 10
Nhóm B: [20, 30, 40]     trung bình = 30

(10 + 30) / 2 = 20       // SAI cho dữ liệu ghép
(10 + 20 + 30 + 40) / 4 = 25  // ĐÚNG
```

Thay vì gộp trung bình trực tiếp, hãy gộp **cặp (tổng, số lượng)**. Hai cặp này có phép cộng từng thành phần với đơn vị `(0, 0)`; sau khi hoàn thành mới lấy tỷ số:

```ts
type Stats = Readonly<{ sum: number; count: number }>;

const statsMonoid: Monoid<Stats> = {
  empty: { sum: 0, count: 0 },
  combine: (a, b) => ({
    sum: a.sum + b.sum,
    count: a.count + b.count,
  }),
};

function average(values: readonly number[]): number | undefined {
  const stats = foldMap(
    values,
    (value): Stats => ({ sum: value, count: 1 }),
    statsMonoid,
  );

  return stats.count === 0 ? undefined : stats.sum / stats.count;
}

average([10, 20, 30, 40]); // 25
average([]);               // undefined
```

`statsMonoid` có phần tử đơn vị `{sum: 0, count: 0}` và giải quyết việc **tổng hợp** dữ liệu rỗng. Nhưng phép **chuyển từ thống kê sang trung bình** vẫn phải xác định điều gì xảy ra khi `count === 0`: ở đây trả `undefined`. Không nên tự khẳng định “trung bình tập rỗng bằng 0” chỉ vì tổng của tập rỗng bằng 0.

Trong ví dụ dùng `number`, các tính chất đại số được hiểu theo số học lý tưởng. Nếu đòi hỏi độ chính xác cao, cần chọn kiểu dữ liệu và thuật toán cộng/đếm phù hợp, cũng như xác định quy tắc làm tròn.

## 9. Tính kết hợp cho phép gộp các khối dữ liệu

Giả sử một danh sách được chia thành hai khối `xs` và `ys`. Với Monoid đúng luật, ta có:

\[
\operatorname{fold}(xs \mathbin{+\!\!+} ys)
= \operatorname{fold}(xs)\oplus\operatorname{fold}(ys),
\]

trong đó `++` là nối danh sách và `fold` dùng cùng `⊕`, `e`. Ví dụ với phép cộng số nguyên:

```text
fold([2,3,5,7])                 = 17

fold([2,3]) = 5
fold([5,7]) = 12
combine(5,12)                  = 17
```

Ta có thể tổng hợp độc lập từng khối rồi kết hợp các kết quả. Nếu phép gộp đắt hoặc dữ liệu lớn, quy luật này hữu ích cho xử lý phân khúc, nhiều tiến trình và kiến trúc MapReduce.

Tuy nhiên cần phân biệt **tính kết hợp** với **tính giao hoán**:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)  // kết hợp
a ⊕ b = b ⊕ a             // giao hoán
```

Monoid **không bắt buộc giao hoán**. Nối chuỗi là ví dụ:

```ts
foldMonoid(['ab', 'cd'], textMonoid); // 'abcd'
foldMonoid(['cd', 'ab'], textMonoid); // 'cdab'
```

Đổi cách **đặt ngoặc** là hợp lệ theo tính kết hợp; đổi **thứ tự các phần tử** chỉ an toàn nếu có thêm tính giao hoán hoặc có lý do nghiệp vụ riêng. Với kết quả cần giữ thứ tự, hệ thống xử lý nhiều khối phải ghép kết quả **theo đúng thứ tự ban đầu**.

### Giới hạn thực tế: `number` và tác dụng phụ

Trong số học dấu phẩy động, hai cách đặt ngoặc có thể khác:

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0
```

Vì vậy, khi xử lý các giá trị `number` thực, không được mặc định phép cộng có tính kết hợp **chính xác về bit**. Kết quả tổng hợp song song có thể khác vài đơn vị làm tròn so với tuần tự. Với tiền, có thể dùng số nguyên theo đơn vị nhỏ nhất trong phạm vi an toàn, `bigint`, hoặc kiểu số thập phân phù hợp; với dữ liệu khoa học cần chiến lược cộng ổn định và chấp nhận dung sai đã xác định.

Tương tự, một `combine` **ghi log, sửa tham số hoặc đọc biến ngoài có thể thay đổi** không bảo đảm việc chia khối sẽ giữ nguyên hành vi quan sát được. Các luật đại số thường được áp dụng thuận lợi nhất cho phép biến đổi thuần khiết và dữ liệu bất biến.

## 10. Kiểm tra luật thay vì chỉ kiểm tra vài kết quả

Một hàm trông giống `combine` chưa chắc tạo Monoid. Ngoài việc kiểm thử trên một số ví dụ, nên kiểm tra **ba luật đại số** với nhiều bộ giá trị (có thể dùng property-based testing trong dự án thực tế).

Ví dụ kiểm tra Monoid cộng `bigint` trên một tập mẫu hữu hạn:

```ts
function checkBigIntMonoidLaws(
  m: Monoid<bigint>,
  samples: readonly bigint[],
): boolean {
  for (const a of samples) {
    if (m.combine(m.empty, a) !== a) return false;
    if (m.combine(a, m.empty) !== a) return false;

    for (const b of samples) {
      for (const c of samples) {
        const left = m.combine(m.combine(a, b), c);
        const right = m.combine(a, m.combine(b, c));
        if (left !== right) return false;
      }
    }
  }

  return true;
}

checkBigIntMonoidLaws(sumBigInt, [-4n, 0n, 3n, 9n]); // true
```

Đây chỉ là **kiểm tra mẫu**, không phải chứng minh toán học cho mọi giá trị. Đối với Monoid mảng/đối tượng, phải dùng cách so sánh **giá trị cấu trúc** thích hợp; `===` có thể báo khác nhau dù nội dung bằng nhau. Cũng cần kiểm tra các giá trị biên: tập rỗng, giá trị đơn vị, số âm, dữ liệu lớn và trường hợp mà thứ tự quan trọng.

### Hai ví dụ vi phạm luật

**Sai đơn vị:**

```ts
const incorrectProduct = {
  empty: 0,
  combine: (a: number, b: number) => a * b,
};

incorrectProduct.combine(incorrectProduct.empty, 5); // 0, không phải 5
```

**Sai tính kết hợp:**

```ts
const incorrectDifference = {
  empty: 0,
  combine: (a: number, b: number) => a - b,
};

(10 - 3) - 2; // 5
10 - (3 - 2); // 9
```

Phép trừ với `0` còn không thỏa đơn vị bên trái vì `0 - a ≠ a` nói chung. Không có cách “sửa” callback trừ thành Monoid chỉ bằng thay giá trị seed mà vẫn giữ nguyên phép trừ và miền số nguyên.

## 11. Mutation, tính bất biến và phần tử đơn vị được chia sẻ

Các luật Monoid mô tả **giá trị**, còn chương trình có thể biểu diễn giá trị bằng đối tượng có thể sửa. Điều này tạo rủi ro khi dùng một đối tượng `empty` chung:

```ts
const sharedEmpty: number[] = [];

function collectBad(items: readonly number[]): number[] {
  return items.reduce((acc, item) => {
    acc.push(item);
    return acc;
  }, sharedEmpty);
}

collectBad([1]); // sharedEmpty = [1]
collectBad([2]); // sharedEmpty = [1, 2] — bị ảnh hưởng bởi lần trước
```

Ngay cả khi `sharedEmpty` được khai báo bằng `const`, các phần tử của mảng vẫn có thể thay đổi. Với dữ liệu mutable, cách đơn giản để tránh chia sẻ không chủ ý là:

- Dùng `combine` không sửa `left`, `right` hoặc `empty`, trả về một giá trị mới; **hoặc**
- Dùng bộ tích lũy mutable **được tạo mới bên trong mỗi lần gọi**, giữ mọi mutation trong phạm vi cục bộ rồi trả về kết quả mà không để lộ trạng thái trung gian.

Ví dụ bộ tích lũy cục bộ:

```ts
function collectLocally(items: readonly number[]): number[] {
  const result: number[] = [];
  for (const item of items) result.push(item);
  return result;
}

collectLocally([1]); // [1]
collectLocally([2]); // [2], độc lập với lần gọi trước
```

Thay đổi một bộ chứa cục bộ không được chia sẻ có thể là cách hiện thực hiệu quả mà vẫn cho hàm có **hành vi thuần khiết ở ranh giới quan sát được**. Nhưng callback `acc.push(item)` tự thân vẫn có mutation. Nếu một `Monoid<T>` được dùng bởi thư viện chia khối, tái sử dụng seed, lưu snapshot hoặc tổng hợp song song, **không nên tự động dùng phép gộp có mutation** mà chưa có hợp đồng sở hữu rõ ràng.

Với kiểu bất biến:

```ts
const concatReadonly: Monoid<readonly number[]> = {
  empty: [],
  combine: (left, right) => [...left, ...right],
};
```

Phép gộp này giữ nguyên các mảng đầu vào. Đổi lại, lặp lại thao tác sao chép một mảng kết quả đang dài dần có thể phát sinh chi phí **O(n²)** cho tổng số phần tử được sao chép trong một phép gấp theo kiểu `[...acc, item]`. Khi dữ liệu lớn, có thể cân nhắc cấu trúc bất biến chia sẻ cấu trúc, nối theo cây/rope, cấp phát có kiểm soát hoặc tích lũy mutable cục bộ rồi cố định kết quả.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Monoid là mọi phép toán có `reduce`.” | `reduce` là API; Monoid yêu cầu **kết hợp, đóng và đơn vị hai phía**. |
| “Seed `0` dùng được cho mọi phép gộp.” | `0` là đơn vị của cộng; nhân dùng `1`, AND dùng `true`, nối chuỗi dùng `""`. |
| “Tập rỗng phải trả về `null`.” | Chỉ khi ta chọn một miền mở rộng trong đó `null` đóng vai trò đơn vị; nhiều phép toán có đơn vị tự nhiên khác. |
| “Có Semigroup thì đã tính được tập rỗng.” | Cần đơn vị để định nghĩa kết quả của fold tổng quát cho tập rỗng. |
| “Tính kết hợp cho phép đảo thứ tự tùy ý.” | Cần **giao hoán** nếu muốn đảo vị trí phần tử mà không đổi kết quả. |
| “`number` cộng trong JavaScript có luật kết hợp tuyệt đối.” | Sai do làm tròn số thực máy; phải xem miền và yêu cầu chính xác. |
| “Phần tử đơn vị là giá trị thấp nhất/lớn nhất.” | Đơn vị được định nghĩa bởi **phép kết hợp**, không bởi thứ tự của miền. |
| “`Readonly` trong TypeScript đảm bảo đối tượng bất biến lúc chạy.” | `Readonly` chủ yếu kiểm tra kiểu, không đóng băng object lúc runtime. |
| “Trung bình tập rỗng bằng `0` vì tổng rỗng bằng `0`.” | Chỉ tổng và đếm có đơn vị; trung bình còn cần chia cho số lượng, trường hợp đếm bằng 0 phải xử lý riêng. |

## 13. Tự luyện tập

### Bài 1 — tìm đơn vị

Hãy xác định đơn vị, nếu có, của các phép sau trên miền được nêu:

1. Phép nhân trên số nguyên.
2. Phép OR trên Boolean.
3. Phép nối trên các chuỗi **không rỗng**.
4. Phép `max` trên tập số thực **hữu hạn**.
5. Phép hợp trên tập hợp.

**Đáp án gợi ý:** (1) `1`; (2) `false`; (3) không có đơn vị **trong miền ban đầu**, có thể thêm chuỗi `""`; (4) không có đơn vị hữu hạn, có thể mở rộng bằng trạng thái `None` hoặc `−∞`; (5) tập rỗng `∅`.

### Bài 2 — kiểm tra luật

Giả sử một chương trình khai báo Monoid cho số nguyên bằng phép trừ và seed `0`. Hãy đưa ra phản ví dụ cho cả luật đơn vị bên trái và luật kết hợp.

**Đáp án gợi ý:** với `a = 5`, `0 - 5 = -5 ≠ 5`; với `a = 10, b = 3, c = 2`, `(10 - 3) - 2 = 5` nhưng `10 - (3 - 2) = 9`.

### Bài 3 — viết một Monoid Boolean

Hoàn thành `allMonoid` và dùng nó để xử lý danh sách rỗng:

```ts
const allMonoid: Monoid<boolean> = {
  empty: true,
  combine: (a, b) => a && b,
};

foldMonoid([true, false], allMonoid); // false
foldMonoid([], allMonoid);            // true
```

**Giải thích:** `true` là đơn vị hai phía của AND; dùng `false` làm seed sẽ làm mọi kết quả gộp bằng `false`.

### Bài 4 — tối đa trên dữ liệu rỗng

Với danh sách số nguyên đã kiểm tra hợp lệ, tại sao dùng `0` làm seed cho phép `max` là sai? Hãy sửa bằng một kiểu có thể biểu diễn “không có giá trị”.

**Đáp án gợi ý:** `max([-10, -5], 0) = 0` là sai vì dữ liệu không chứa `0` và cực đại thật là `-5`. Dùng `number | null` cùng hàm `combineMax` như mục 4, kết quả tập rỗng là `null`.

### Bài 5 — ghép hai khối theo thứ tự

Giả sử `xs = ['A','B']` và `ys = ['C','D']`. Với Monoid nối chuỗi, hãy tính `fold(xs ++ ys)` và so với `combine(fold(xs), fold(ys))`. Điều gì xảy ra nếu đảo vị trí hai kết quả khối?

**Đáp án gợi ý:** `fold(xs ++ ys) = 'ABCD' = 'AB' + 'CD'`. Đảo hai khối cho `'CDAB'`. Phép nối có tính kết hợp nhưng **không giao hoán**.

### Bài 6 — thống kê có nghĩa với tập rỗng

Hãy tạo Monoid cho `{sum: number, count: number}` bằng cộng từng trường, rồi dùng `foldMap` để tính trung bình. Với đầu vào `[]`, nên trả về gì?

**Đáp án gợi ý:** Monoid thống kê có `empty = {sum: 0, count: 0}`. Sau khi gộp, nếu `count === 0` thì trả `undefined`/`None` hoặc báo “không đủ dữ liệu” theo yêu cầu nghiệp vụ; không tự chia cho 0 hoặc gọi trung bình rỗng là 0.

## 14. Cách nhận ra và thiết kế một Monoid đúng

Khi cần tổng hợp dữ liệu, hãy đi qua các bước sau:

1. **Định nghĩa miền `S` và ý nghĩa của bằng nhau.** Đây là số nguyên toán học, số thực máy, chuỗi, danh sách, tập hợp, hay bản ghi tổng hợp?
2. **Chọn phép `combine` đóng trên miền.** Gộp hai giá trị thuộc `S` có luôn trả về một giá trị hợp lệ thuộc `S` không?
3. **Kiểm tra tính kết hợp.** Thay đổi cách đặt ngoặc có giữ nguyên ý nghĩa? Có sai số số học, phụ thuộc thứ tự thực thi hoặc tác dụng phụ không?
4. **Tìm đơn vị hai phía `empty`.** Với mọi `a`, cả `combine(empty, a)` và `combine(a, empty)` đều phải tương đương `a`.
5. **Nếu chưa có đơn vị, xem có thể mở rộng miền không.** Thêm `None` hoặc một phần tử mới tường minh thường an toàn hơn gán bừa một số/sentinel.
6. **Xác định ngữ nghĩa của kết quả rỗng sau tổng hợp.** Tổng rỗng có thể là `0`, nhưng trung bình rỗng vẫn cần mô hình hóa riêng.
7. **Giữ việc gộp dễ suy luận.** Ưu tiên callback thuần khiết và dữ liệu bất biến ở ranh giới; nếu cần mutation vì hiệu năng, kiểm soát quyền sở hữu bộ chứa và phạm vi chia sẻ.

Một Monoid hữu ích vì nó mang theo **quy luật**, không chỉ một hàm gộp và một giá trị seed. Chính các luật ấy giải thích được vì sao có thể dùng chung một phép `fold` cho danh sách rỗng, một phần tử hay nhiều phần tử, đồng thời kết hợp những kết quả trung gian mà vẫn giữ ý nghĩa tính toán.
