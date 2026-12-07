# Kết hợp phép chiếu, phép so sánh và quy tắc sắp xếp

## Mục tiêu học tập

Khi một ứng dụng hiển thị danh sách công việc, sản phẩm hoặc giao dịch, yêu cầu “sắp xếp theo nhiều tiêu chí” nghe có vẻ đơn giản. Nhưng một đặc tả thực tế có thể là: **công việc đang mở đứng trước**, trong mỗi nhóm thì **mức ưu tiên cao đứng trước**, tiếp theo **hạn xử lý sớm đứng trước**, công việc **chưa có hạn xuống cuối**, rồi so **tên người phụ trách** và cuối cùng dùng **mã công việc** để tạo thứ tự xác định.

Nếu nhét mọi điều kiện vào một comparator dài, mã dễ chứa lỗi thiếu trường hợp bằng nhau, đảo chiều sai, xử lý `null` thiếu nhất quán hoặc vô tình phụ thuộc trạng thái bên ngoài. Lập trình hàm (Functional Programming) cung cấp một kỹ thuật rõ ràng: **tách phép chiếu lấy khóa, phép so sánh các khóa và quy tắc ghép nhiều tiêu chí** thành những hàm nhỏ có hợp đồng kiểm chứng được.

Bài thuộc chương **Hợp thành hàm** của module **FUNCTIONAL_PROGRAMMING**. Nội dung liên kết với mục tiêu nền tảng của module: pure function, dữ liệu bất biến, hàm bậc cao, composition, suy luận về side effects, những ý tưởng đại số như Functor/Monad và đánh đổi khi thiết kế phần mềm. Trọng tâm ở đây là **hợp thành comparator theo ngữ nghĩa**, chứ không phải chỉ viết một lệnh `sort` cho ngắn.

Sau bài học, bạn có thể:

1. Phân biệt **phép chiếu (projection/key selector)**, **phép so sánh (comparator)** và **quy tắc sắp xếp (ordering policy)**.
2. Xây comparator cho đối tượng từ comparator của khóa thông qua `compareBy`/`contramap`.
3. Ghép comparator theo **thứ tự từ trái sang phải**, chỉ dùng tiêu chí sau khi tiêu chí trước trả bằng nhau.
4. Chọn tăng/giảm riêng từng khóa; giải thích vì sao đảo toàn bộ comparator không tương đương đảo một tiêu chí.
5. Xử lý `null`/`undefined` và giá trị không hợp lệ mà không tạo thứ tự mâu thuẫn.
6. Xây chính sách sắp xếp tên theo locale và **tie-break xác định** theo ID.
7. Phân biệt **stable sort** với **total order** và hiểu các giới hạn của cả hai.
8. Kiểm tra các quy luật comparator: tự so, đối xứng về dấu, bắc cầu và tính nhất quán.
9. Giữ data input không thay đổi khi JavaScript `sort` vốn sửa array tại chỗ.
10. Nhận diện hậu quả của callback so sánh có side effect, đọc thời gian hoặc gọi I/O.
11. Đánh giá chi phí so sánh, projection đắt và kỹ thuật **decorate–sort–undecorate**.
12. Viết một chương trình TypeScript độc lập để sắp bảng công việc nhiều tiêu chí và tự kiểm tra các ranh giới quan trọng.

> Các ví dụ dùng **TypeScript strict** và JavaScript hiện đại, không yêu cầu thư viện FP bên thứ ba. Đoạn chương trình đầy đủ sử dụng API có trong môi trường **ES2020** với `Intl.Collator` và `Array.sort`; `toSorted` (ES2023) được giới thiệu như một lựa chọn bổ sung. `Readonly` của TypeScript là ràng buộc kiểu tĩnh, **không tự đóng băng object ở runtime**.

## 1. Bài toán: một yêu cầu sắp xếp có nhiều nghĩa

Một bảng công việc có các trường:

```ts
type Status = "OPEN" | "BLOCKED" | "CLOSED";
type Priority = "URGENT" | "HIGH" | "NORMAL" | "LOW";

type Ticket = Readonly<{
  id: string;
  status: Status;
  priority: Priority;
  dueDate: string | null;
  owner: string;
}>;
```

Sản phẩm yêu cầu thứ tự:

1. **Trạng thái:** `OPEN` trước `BLOCKED`, trước `CLOSED`.
2. **Ưu tiên:** `URGENT` trước `HIGH`, trước `NORMAL`, trước `LOW`.
3. **Hạn xử lý:** ngày sớm trước ngày muộn; **không có hạn (`null`) ở cuối mỗi nhóm**.
4. **Người phụ trách:** theo quy tắc sắp tên tiếng Việt đã thống nhất.
5. **ID:** tăng dần để phá hòa, giúp thứ tự lặp lại được nếu ID duy nhất.

Mỗi bước có quy tắc so riêng. Đặc biệt, **ưu tiên không có nghĩa là alphabetical order**: `URGENT` phải đứng trước `HIGH` dù thứ tự chữ cái có thể khác. Tương tự, giá trị `null` là **thiếu hạn** theo hợp đồng, không phải ngày giả như `1970-01-01`.

### 1.1. Hợp đồng kết quả

```text
Input:  danh sách Ticket đã validate
Policy: các tiêu chí có thứ tự ưu tiên xác định
Output: danh sách Ticket mới được sắp xếp
Không sửa: thứ tự phần tử trong danh sách gốc
Lỗi:    dữ liệu ngày/trạng thái/ưu tiên sai phải bị từ chối
```

Trước khi tối ưu, hãy viết rõ **thứ tự mong đợi**. Không lấy output của comparator vừa viết làm đặc tả.

### 1.2. Vì sao trường hợp bằng nhau quan trọng?

Hai công việc `OPEN + URGENT` có thể cùng hạn. Nếu comparator chỉ xét status/priority/dueDate và trả `0`, hai công việc ấy **bằng nhau theo quan hệ so sánh** dù ID khác nhau. Đây có thể là chủ đích, nhưng nếu cần kết quả xác định qua các thứ tự input khác nhau, phải thêm tie-break.

## 2. Ba thành phần: chiếu khóa, so khóa, ghép quy tắc

Tách bài toán thành ba thao tác:

| Thành phần | Ký hiệu | Trách nhiệm |
| --- | --- | --- |
| **Phép chiếu** | `project: T → K` | Lấy thuộc tính/khóa có ý nghĩa |
| **Comparator khóa** | `compareKey: (K,K) → number` | Định nghĩa thứ tự trên giá trị khóa |
| **Ghép quy tắc** | `thenBy: (Comparator<T>, Comparator<T>) → Comparator<T>` | Chỉ dùng tiêu chí sau khi tiêu chí trước hòa |

Ví dụ:

```ts
const dueDateOf = (ticket: Ticket): string | null =>
  ticket.dueDate;

const compareIsoDates = (a: string, b: string): number =>
  a < b ? -1 : a > b ? 1 : 0;
```

Chỉ hai hàm trên **chưa đủ**: `dueDateOf` có thể trả `null`, trong khi `compareIsoDates` chỉ nhận string. Cần một quy tắc đặt giá trị thiếu ở cuối, rồi mới **nâng** comparator lên kiểu `Ticket`.

### 2.1. Một biểu thức toán học

Gọi \(\pi:T\rightarrow K\) là phép chiếu và \(c_K:K\times K\rightarrow\mathbb{R}\) là comparator. Ta tạo comparator của `T`:

\[
c_T(x,y)=c_K(\pi(x),\pi(y)).
\]

`compareBy` chính là cách đặt tên và tái sử dụng công thức đó.

### 2.2. Lợi ích tách trách nhiệm

- Thay thứ tự ưu tiên không cần sửa cơ chế so hai object.
- Thay quy tắc xử lý null không cần sửa phép lấy dueDate.
- Có thể test comparator chuỗi/ngày mà không cần tạo Ticket.
- Có thể ghép một comparator mới mà không viết lại tất cả `if`.
- Có thể cache projection khi phép chiếu tốn thời gian.

## 3. Comparator là quan hệ thứ tự, không phải phép trừ tùy tiện

Trong JavaScript/TypeScript:

```ts
type Comparator<T> = (left: T, right: T) => number;
```

Ý nghĩa **chỉ dựa trên dấu**:

- Trả một số **âm**: `left` đứng trước `right`.
- Trả **0**: hai giá trị bằng nhau **theo tiêu chí hiện tại**.
- Trả một số **dương**: `left` đứng sau `right`.

Vì thế, `-17`, `-1` hay `-0.3` đều có nghĩa “đứng trước”, không cần ép comparator luôn trả đúng `-1`.

### 3.1. Comparator số an toàn với miền đã validate

```ts
function compareFinite(a: number, b: number): number {
  if (!Number.isFinite(a) || !Number.isFinite(b)) {
    throw new RangeError("Only finite numbers are comparable");
  }

  return a < b ? -1 : a > b ? 1 : 0;
}
```

Với các số nguyên an toàn đã validate, một số ví dụ còn dùng `a - b`. Nhưng phép trừ không phải công thức tổng quát hoàn hảo: với giá trị không hữu hạn, `NaN` hoặc các miền số đặc biệt, nó có thể tạo kết quả không hợp lệ.

### 3.2. Comparator chuỗi theo mã đơn vị

```ts
function compareCodeUnit(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}
```

Đây là thứ tự của chuỗi JavaScript theo đơn vị UTF-16, **không phải tự động là thứ tự ngôn ngữ tiếng Việt**. Nó phù hợp cho một số identifier chuẩn hóa, nhưng không nên dùng như thuật toán sắp tên người theo locale.

### 3.3. Đừng dùng boolean comparator

```ts
// Sai hợp đồng sort:
const bad = (a: number, b: number) => a > b;
```

Một callback trả boolean không cung cấp đủ ba trường hợp âm/0/dương, có thể vi phạm tính phản đối xứng về dấu. TypeScript nên khai báo `Comparator<T>` để bắt lỗi kiểu ngay khi có thể.

## 4. Các quy luật comparator cần giữ

Comparator được truyền cho sort thường được giả định là **nhất quán**. Một comparator không hợp lệ có thể khiến kết quả sai hoặc phụ thuộc cách engine gọi callback.

### 4.1. Tự so phải hòa

\[
sign(c(a,a))=0.
\]

Nếu một đối tượng tự so với chính nó mà comparator trả dương, quan hệ thứ tự đã mâu thuẫn.

### 4.2. Đối xứng về dấu

\[
sign(c(a,b))=-sign(c(b,a)).
\]

Nếu `a` đứng trước `b`, khi đảo đối số, `b` phải đứng sau `a`. Nếu `a` và `b` hòa thì đảo cũng hòa.

### 4.3. Bắc cầu

Nếu `a ≤ b` và `b ≤ c` thì `a ≤ c`:

\[
c(a,b)\le 0\land c(b,c)\le 0\Rightarrow c(a,c)\le 0.
\]

Ví dụ comparator dựa trên `Math.random()` không có tính nhất quán cần thiết. Hai lần so cùng cặp có thể đảo chiều.

### 4.4. Cùng đầu vào, cùng kết quả

Một comparator không nên đọc `Date.now()`, thay đổi global rank map, gọi API hoặc dùng mutable counter trong logic quyết định. Nếu dữ liệu ngoài cần thiết, hãy lấy **snapshot** trước rồi chuyển thành khóa ổn định.

### 4.5. `0` không nhất thiết nghĩa là hai object giống nhau

```ts
const byPrice = (a: Product, b: Product) =>
  compareFinite(a.priceCents, b.priceCents);
```

Hai sản phẩm có cùng giá nhưng khác SKU có `byPrice(a,b) === 0`. Đây là **tương đương theo một khóa**, không phải bằng nhau của mọi trường hay `a === b`.

### 4.6. Total order và total preorder

Một comparator có thể tạo **total preorder** khi nhiều giá trị khác nhau được xem như hòa theo khóa. Khi thêm một khóa ID duy nhất và có thứ tự tổng quát, ta thường thu được thứ tự xác định cho từng phần tử riêng biệt trong dataset. Nhưng **ID trùng** vẫn có thể cho hòa; cần uniqueness ở boundary nếu đòi tính xác định tuyệt đối theo ID.

## 5. `compareBy`: nâng comparator qua một phép chiếu

Hãy viết một hàm bậc cao:

```ts
type Comparator<T> = (a: T, b: T) => number;
type Projection<T, K> = (value: T) => K;

function compareBy<T, K>(
  project: Projection<T, K>,
  compareKey: Comparator<K>
): Comparator<T> {
  return (left, right) =>
    compareKey(project(left), project(right));
}
```

Điểm quan trọng: `compareBy` **không sắp xếp danh sách ngay**. Nó nhận hai hàm và **trả về một hàm so sánh mới**.

### 5.1. Ví dụ so theo giá

```ts
type Product = Readonly<{
  sku: string;
  priceCents: number;
}>;

const byPrice: Comparator<Product> = compareBy(
  product => product.priceCents,
  compareFinite
);
```

Thay vì phải viết logic so `priceCents` lần nữa, ta **tái sử dụng comparator số** qua projection.

### 5.2. Ví dụ so theo độ dài tên

```ts
const byNameLength: Comparator<Product> = compareBy(
  product => product.sku.length,
  compareFinite
);
```

Comparator có thể so một **khóa suy ra**, không nhất thiết là field được lưu sẵn.

### 5.3. Khả năng suy luận theo kiểu

`compareBy<T,K>` buộc:

- `project` nhận `T` và trả `K`.
- `compareKey` nhận **hai `K`**.
- Hàm mới nhận **hai `T`**.

Nếu projection trả `number` mà comparator lại nhận `string`, TypeScript có thể cảnh báo khi generic được khai báo đúng.

### 5.4. `compareBy` không che được tác dụng phụ của projection

```ts
let calls = 0;

const badProjection = (product: Product): number => {
  calls++; // State ẩn, không thuần.
  return product.priceCents;
};
```

Ngay cả khi comparator số thuần, `compareBy(badProjection, compareFinite)` vẫn gọi một phép chiếu có hiệu ứng. **Hợp thành không biến tự động một thành phần impure thành pure.**

## 6. Liên hệ `contramap`: đổi miền đầu vào của comparator

Về mặt đại số, comparator là một phép toán tiêu thụ hai giá trị `K`. Khi có hàm `T → K`, ta chuyển cách so `K` thành cách so `T`. Điều này thường được gọi là **contramap**.

\[
contramap(\pi,c_K)(x,y)=c_K(\pi(x),\pi(y)).
\]

Về mặt code, `compareBy` và `contramap` ở ngữ cảnh này thực hiện cùng ý tưởng.

### 6.1. Tại sao là *contra*?

Một hàm `project: Ticket → number` cho phép biến `Comparator<number>` thành `Comparator<Ticket>`, tức là **đi ngược chiều so với mũi tên của phép chiếu ở vị trí đầu vào**:

```text
Ticket ──project──> number
  ↑                     │
  └──── Comparator<Ticket> ← Comparator<number>
```

Đây là trực giác về **contravariance**: biến đổi một thứ tiêu thụ giá trị qua phép chiếu trước khi tiêu thụ.

### 6.2. Luật identity theo giá trị

```ts
function identity<T>(value: T): T {
  return value;
}

const compareA = compareBy(identity<number>, compareFinite);
```

Với mọi cặp số trong miền hợp lệ, `compareA(a,b)` có cùng dấu và kết quả như `compareFinite(a,b)`. Đây là **tương đương về kết quả**, không buộc chúng là cùng reference hàm.

### 6.3. Luật composition của phép chiếu

Giả sử:

```text
f: A → B
g: B → C
compareC: Comparator<C>
```

Ta có:

\[
compareBy(f,compareBy(g,compareC))
\equiv compareBy(g\circ f,compareC)
\]

theo kết quả so sánh, với các hàm thuần. Đây là một cách nhìn khác về **hợp thành hàm**: không cần viết comparator cho mọi kiểu trung gian nếu đã có các phép chiếu rõ nghĩa.

### 6.4. Liên hệ Functor/Monad nhưng không đánh đồng

`map` trên collection/Result thường **biến đổi giá trị nằm trong ngữ cảnh**; `contramap` trên comparator biến đổi **đầu vào của một bộ tiêu thụ giá trị**. Chúng có hướng thay đổi kiểu khác nhau. Monad/`flatMap` không phải điều kiện để làm sắp xếp nhiều khóa.

## 7. `thenBy`: ghép comparator theo thứ tự từ trái sang phải

Một comparator nhiều tiêu chí dùng **thứ tự từ điển (lexicographic ordering)**:

1. So tiêu chí A.
2. Nếu A khác 0, dùng ngay kết quả A.
3. Nếu A bằng 0, mới so tiêu chí B.

```ts
function thenBy<T>(
  primary: Comparator<T>,
  secondary: Comparator<T>
): Comparator<T> {
  return (a, b) => {
    const first = primary(a, b);
    return first !== 0 ? first : secondary(a, b);
  };
}
```

Ví dụ:

```ts
const byPriceThenSku = thenBy(
  compareBy((p: Product) => p.priceCents, compareFinite),
  compareBy((p: Product) => p.sku, compareCodeUnit)
);
```

Nếu hai sản phẩm khác giá, SKU **không có quyền đảo quyết định giá**. Nếu bằng giá, SKU phân biệt chúng.

### 7.1. Biểu thức toán học

Với comparator \(c_1\) và \(c_2\):

\[
(c_1\oplus c_2)(a,b)=
\begin{cases}
c_1(a,b), & c_1(a,b)\ne 0\\
c_2(a,b), & c_1(a,b)=0.
\end{cases}
\]

Ký hiệu \(\oplus\) ở đây nghĩa là **ưu tiên comparator đầu tiên, rồi phá hòa bằng comparator thứ hai**; không phải phép cộng số học.

### 7.2. Sai lầm hay gặp: cộng các kết quả comparator

```ts
// Sai quy tắc ưu tiên:
const wrong = (a: Product, b: Product) =>
  byPrice(a, b) + bySku(a, b);
```

Nếu `byPrice(a,b) = -1` còn `bySku(a,b) = +1`, tổng bằng `0` dù theo yêu cầu **giá phải quyết định trước**. Khi dùng lexicographic order, **không cộng điểm của các comparator**.

### 7.3. Sai lầm khác: dùng `||` tùy tiện

```ts
const value = primary(a, b) || secondary(a, b);
```

Trong JavaScript, nếu comparator luôn trả **số hữu hạn hợp lệ**, `0` là falsy và đoạn này thường biểu đạt đúng ý “nếu 0 thì qua bước sau”. Nhưng nó khó nêu hợp đồng bằng `first !== 0`, và có thể che lỗi `NaN` (cũng falsy). Vì vậy với mã nghiệp vụ cần audit, nên dùng nhánh **so chính xác với 0**.

## 8. Ghép nhiều tiêu chí mà vẫn đọc được

Để không lồng `thenBy(thenBy(...),...)` quá sâu, ta có thể nhận danh sách comparator:

```ts
function compareChain<T>(
  ...comparators: readonly Comparator<T>[]
): Comparator<T> {
  return (a, b) => {
    for (const compare of comparators) {
      const result = compare(a, b);

      if (result !== 0) {
        return result;
      }
    }

    return 0;
  };
}
```

Ví dụ:

```ts
const order = compareChain(
  byStatus,
  byPriority,
  byDueDate,
  byOwner,
  byId
);
```

Dòng đầu tiên là **quy tắc ưu tiên cao nhất**. Mỗi comparator tiếp theo chỉ được gọi nếu tất cả tiêu chí trước hòa.

### 8.1. Identity của phép ghép

```ts
const alwaysEqual = <T>(_a: T, _b: T): number => 0;
```

Với comparator đúng hợp đồng:

\[
alwaysEqual\oplus c \equiv c
\]

\[
c\oplus alwaysEqual \equiv c
\]

Và `compareChain<T>()` trả comparator luôn hòa. Đây là **phần tử đơn vị** của phép ghép thứ tự từ điển.

### 8.2. Phép ghép có tính kết hợp theo kết quả

Với comparator thuần và nhất quán:

\[
(c_1\oplus c_2)\oplus c_3
\equiv c_1\oplus(c_2\oplus c_3)
\]

Điều này cho phép tái cấu trúc danh sách tiêu chí mà không đổi ý nghĩa, **miễn giữ nguyên thứ tự từ trái sang phải**.

### 8.3. Không có tính giao hoán nói chung

\[
c_1\oplus c_2 \not\equiv c_2\oplus c_1
\]

`byPriority` rồi `byDueDate` khác `byDueDate` rồi `byPriority`: công việc ưu tiên cao nhưng hạn xa sẽ đổi vị trí tương đối với công việc ưu tiên thấp nhưng hạn gần.

**Thứ tự của danh sách comparator chính là chính sách nghiệp vụ**, không phải chi tiết trình bày.

## 9. Tăng/giảm riêng từng khóa

Đảo comparator có thể viết:

```ts
function reversed<T>(
  compare: Comparator<T>
): Comparator<T> {
  return (a, b) => compare(b, a);
}
```

Khi muốn **giá giảm dần, SKU tăng dần**:

```ts
const byPriceDescSkuAsc = compareChain(
  reversed(byPrice),
  bySku
);
```

Điểm dễ nhầm:

```ts
const byPriceAscSkuAsc = compareChain(byPrice, bySku);

const allDescending = reversed(byPriceAscSkuAsc);
```

`allDescending` đảo **cả giá lẫn SKU**, không chỉ đảo giá.

### 9.1. Vì sao đổi thứ tự tham số thay vì nhân -1?

Nếu comparator trả `Number.MIN_SAFE_INTEGER`, số hữu hạn khác `-1`, hoặc comparator tổng quát có giá trị số đặc biệt, đổi `compare(a,b)` thành `compare(b,a)` thể hiện ý định trực tiếp. Với comparator hợp lệ, nó bảo toàn dấu đảo chiều mà không phụ thuộc cách biểu diễn số.

### 9.2. Tạo hàm `descendingBy`

```ts
function descendingBy<T, K>(
  project: (value: T) => K,
  compareKey: Comparator<K>
): Comparator<T> {
  return reversed(compareBy(project, compareKey));
}
```

Đây là **hợp thành của hai hàm bậc cao**: nâng comparator qua projection rồi đảo chiều.

### 9.3. Thứ tự ưu tiên không nhất thiết là “descending”

Với `Priority` là union các string, `"URGENT"` không tự mang một số lớn hoặc nhỏ. Ta cần **ánh xạ nghiệp vụ**:

```ts
type Priority = "URGENT" | "HIGH" | "NORMAL" | "LOW";

const rank: Readonly<Record<Priority, number>> = {
  URGENT: 0,
  HIGH: 1,
  NORMAL: 2,
  LOW: 3
};
```

Khi số nhỏ nghĩa là ưu tiên cao, comparator **tăng dần theo rank** đã tạo đúng quy tắc “ưu tiên cao đứng trước”. Không cần gọi `reversed` thêm lần nữa.

## 10. Quy tắc sắp theo thứ tự miền, không theo tên enum

Giả sử:

```ts
type Status = "OPEN" | "BLOCKED" | "CLOSED";

const statusRank: Readonly<Record<Status, number>> = {
  OPEN: 0,
  BLOCKED: 1,
  CLOSED: 2
};
```

`Object`/record map này là **dữ liệu chính sách sắp xếp**. Nếu nghiệp vụ muốn `BLOCKED` lên đầu, chỉ đổi rank và test expected; không sửa cơ chế `compareBy`.

```ts
const byStatus: Comparator<Ticket> = compareBy(
  ticket => statusRank[ticket.status],
  compareFinite
);
```

### 10.1. Vì sao không dùng `localeCompare` cho status?

Nếu sắp chữ `"BLOCKED" < "CLOSED" < "OPEN"`, ta có thứ tự của tên code, **không có nghĩa nghiệp vụ**. Khi tên enum đổi, thứ tự sẽ vô tình đổi.

### 10.2. Bảo vệ trạng thái không nằm trong rank map

TypeScript sẽ bắt nhiều lỗi khi dữ liệu được tạo từ code đã type-check. Nhưng HTTP/JSON vẫn có thể gửi `status: "IN_REVIEW"` hoặc thiếu trường. Lúc đó `statusRank[ticket.status]` có thể thành `undefined` tại runtime nếu bypass validation. Phải **decode và validate** từ `unknown` trước khi sắp xếp.

### 10.3. Version của chính sách

Nếu thứ tự do cấu hình bên ngoài quyết định, nên chụp **một snapshot rank table** tại đầu phép sắp xếp thay vì để comparator đọc bảng có thể thay đổi giữa những lần gọi. Với báo cáo/audit, ghi phiên bản chính sách để tái hiện thứ tự khi cần.

## 11. Giá trị thiếu: `nullsLast` và `nullsFirst`

“Không có hạn xử lý” là một tình trạng khác với “ngày có giá trị bằng 0” hoặc “ngày không parse được”.

Một comparator cho `T|null`:

```ts
function nullsLast<T>(
  compare: Comparator<T>
): Comparator<T | null> {
  return (a, b) => {
    if (a === null && b === null) return 0;
    if (a === null) return 1;
    if (b === null) return -1;
    return compare(a, b);
  };
}

function nullsFirst<T>(
  compare: Comparator<T>
): Comparator<T | null> {
  return (a, b) => {
    if (a === null && b === null) return 0;
    if (a === null) return -1;
    if (b === null) return 1;
    return compare(a, b);
  };
}
```

### 11.1. Kết hợp với phép chiếu ngày

```ts
const byDueDate: Comparator<Ticket> = compareBy(
  ticket => ticket.dueDate,
  nullsLast(compareCodeUnit)
);
```

Nếu `dueDate` là chuỗi **ngày ISO đã validate theo `YYYY-MM-DD`**, thứ tự chuỗi code-unit trùng thứ tự ngày lịch cho cùng dạng và hệ lịch đã thống nhất.

### 11.2. Đảo chiều mà giữ null ở cuối

Đây là một lỗi tinh tế:

```ts
const desc = reversed(nullsLast(compareCodeUnit));
```

`desc` **đưa null lên đầu**, vì đảo comparator đảo toàn bộ quan hệ, gồm cả chính sách null. Nếu cần “ngày muộn trước, null vẫn ở cuối”, hãy đảo **comparator giá trị không null** trước:

```ts
const dueDescNullLast = nullsLast(
  reversed(compareCodeUnit)
);
```

Quy tắc này còn áp dụng cho số thiếu, tên thiếu và các giá trị `Option`.

### 11.3. `undefined` khác `null` theo hợp đồng

Hàm ở trên chỉ xử lý **`null`**. Nếu nguồn có thể chứa `undefined`, cần một bước chuẩn hóa hoặc comparator cho `T|null|undefined`. Đừng mặc định cả hai là một nếu API có ý nghĩa riêng.

Ví dụ:
- `null`: người dùng chủ động bỏ trống.
- `undefined`: trường chưa được cung cấp hoặc object không đúng schema.

Tốt nhất là **giải nghĩa tại boundary** để core nhận một kiểu rõ.

## 12. Ngày giờ: chỉ so chuỗi khi đã có định dạng chuẩn

So string `"2026-01-09" < "2026-12-01"` là hợp lý nếu cả hai đều là ngày ISO cùng độ dài, zero-padded và đã validate.

Không áp dụng bừa cho:

```text
9/1/2026
2026-1-9
01-12-2026
2026-02-30
```

Ngay cả chuỗi phù hợp mẫu `dddd-dd-dd` cũng có thể là **ngày lịch không tồn tại**.

### 12.1. Tách parse/validate khỏi comparator

```text
Raw string ──validate──> ISO date key
                            ↓
                     compareCodeUnit
```

Không để comparator mỗi lần so lại chạy parser phức tạp, đọc timezone hoặc sửa object.

### 12.2. Khi cần thời điểm thay vì ngày lịch

Một `Instant` hoặc timestamp UTC cần quy tắc riêng. Chuỗi ISO có timezone offset khác nhau **không tự sắp theo cùng thứ tự thời điểm nếu chỉ so lexicographic**.

Ví dụ cùng một thời điểm có thể được biểu diễn bằng `2026-01-01T00:00:00Z` và `2026-01-01T07:00:00+07:00`. Phải chuẩn hóa về instant (epoch milliseconds/seconds hoặc thư viện time phù hợp) trước khi so.

### 12.3. Lưu ý về DST và ngày lịch

Nếu yêu cầu “hạn xử lý sớm nhất theo ngày làm việc ở Việt Nam”, mô hình đúng là **ngày lịch + vùng chính sách**, không đơn thuần lấy hai epoch và chia cho 24 giờ. Phép chiếu phải phản ánh **định nghĩa miền** trước khi xây comparator.

## 13. Chuỗi tiếng Việt và `Intl.Collator`

Sắp xếp tên người là nơi một comparator theo UTF-16 thường không đáp ứng kỳ vọng.

```ts
const vietnameseCollator = new Intl.Collator("vi", {
  usage: "sort",
  sensitivity: "variant",
  numeric: true
});

function compareVietnameseNames(
  a: string,
  b: string
): number {
  return vietnameseCollator.compare(a, b);
}
```

`Intl.Collator` có thể xem xét đặc trưng ngôn ngữ và `numeric: true` giúp xử lý chuỗi có chữ số theo kiểu `"Mục 2"` trước `"Mục 10"` trong trường hợp phù hợp.

### 13.1. `Collator` không phải phép so định danh

Trong một số chế độ sensitivity, nhiều chuỗi khác nhau có thể được xem như tương đương theo collation. Nếu yêu cầu **thứ tự hoàn toàn xác định** cho export/cache/serialization, thêm ID canonical sau tên:

```ts
const byNameThenId = compareChain(
  compareBy((x: Ticket) => x.owner, compareVietnameseNames),
  compareBy((x: Ticket) => x.id, compareCodeUnit)
);
```

### 13.2. Cố định policy locale khi cần tái hiện

Thứ tự collation có thể phụ thuộc dữ liệu Unicode/ICU và options của runtime. Khi yêu cầu **byte-for-byte giống nhau giữa nhiều môi trường**, cần kiểm soát version, locale/options, hoặc dùng khóa sort được chuẩn hóa theo quy tắc sản phẩm.

### 13.3. Không tự gọi `toLowerCase` rồi xem là xử lý locale đầy đủ

`toLowerCase` hoặc `normalize("NFC")` có mục đích riêng; chúng không thay thế hoàn toàn thứ tự ngôn ngữ tự nhiên. Nếu cần bỏ dấu, phân biệt chữ hoa/thường hay chữ số, phải **định nghĩa chính sách** và test trên dữ liệu tiếng Việt có dấu.

## 14. Stable sort và tie-break: hai thuộc tính khác nhau

Từ ECMAScript 2019, `Array.prototype.sort` theo chuẩn phải **ổn định**: khi comparator trả 0, các phần tử tương đương giữ nguyên thứ tự tương đối từ input.

```ts
const rows = [
  { id: "B", group: 1 },
  { id: "A", group: 1 },
  { id: "C", group: 2 }
];

const sorted = [...rows].sort(
  (a, b) => compareFinite(a.group, b.group)
);

// B, A, C: nhóm 1 giữ thứ tự B trước A của input.
```

### 14.1. Ổn định không đồng nghĩa kết quả độc lập input

Đảo input thành `A, B, C` thì khi sort chỉ theo `group`, A vẫn đứng trước B. Cả hai kết quả đều stable.

Nếu yêu cầu:
> Cùng tập công việc phải có cùng thứ tự output dù dữ liệu load từ DB trả thứ tự ban đầu khác nhau.

thì phải thêm **tie-break theo khóa ổn định**, chẳng hạn `id` nếu ID duy nhất.

### 14.2. ID là khóa cuối, không phải khóa đầu

```ts
const order = compareChain(
  byStatus,
  byPriority,
  byDueDate,
  byOwner,
  byId
);
```

Nếu chuyển `byId` lên đầu, thứ tự sẽ gần như hoàn toàn theo ID, còn các quy tắc nghiệp vụ khác ít có cơ hội áp dụng. Thứ tự từ điển là **ưu tiên không thể tráo tùy tiện**.

### 14.3. Trường hợp khóa trùng

Nếu có hai bản ghi cùng `id` nhưng payload khác, comparator cuối vẫn có thể trả 0. Muốn ID là tie-break duy nhất, boundary phải **xác thực uniqueness** của ID hoặc có một thứ tự cuối cùng khác theo contract.

### 14.4. Explicit index tie-break khi cần bảo toàn input order

Trong một sort không bảo đảm stable hoặc khi muốn mã hóa ý nghĩa “giữ thứ tự ban đầu khi hòa” thành dữ liệu, có thể gắn `originalIndex` vào từng phần tử và dùng nó ở cuối comparator. Khi đó thứ tự vẫn phụ thuộc input, nhưng phụ thuộc **có chủ đích và có thể kiểm tra**.

## 15. Không sửa dữ liệu nguồn: `sort`, `toSorted` và copy-on-write

JavaScript `Array.prototype.sort` sửa chính mảng nhận lời gọi. Nếu mảng được chia sẻ, người khác có thể quan sát thay đổi thứ tự.

```ts
const input = [9, 2, 7];
const alias = input;

input.sort(compareFinite);

console.log(alias); // [2, 7, 9]
```

Một wrapper tạo bản sao:

```ts
function sortCopy<T>(
  input: readonly T[],
  compare: Comparator<T>
): T[] {
  const copy = [...input];
  copy.sort(compare);
  return copy;
}
```

### 15.1. Mutation cục bộ khác mutation quan sát được

Trong `sortCopy`, array `copy` mới được tạo và chưa leak ra caller. `copy.sort` là mutation **cục bộ có kiểm soát**, có thể triển khai một phép biến đổi thuần theo giá trị **nếu comparator và giá trị chia sẻ ổn định**.

Điều này không đòi phải thay mọi vòng lặp hoặc `sort` cục bộ bằng cơ chế persistent structure. FP xem xét **hiệu ứng quan sát được qua hợp đồng**, không chỉ việc có ký hiệu gán.

### 15.2. `toSorted` khi môi trường hỗ trợ

```ts
const output = input.toSorted(compareFinite);
```

`toSorted` được tiêu chuẩn hóa trong ECMAScript 2023 và trả array mới. Cần kiểm tra phiên bản JS runtime/TypeScript lib hoặc polyfill tương thích nếu dự án phải chạy môi trường cũ.

### 15.3. Mảng mới không có nghĩa element mới

`sortCopy` tạo mảng khác nhưng phần tử object vẫn là **những reference cũ**. Nếu một Ticket có nested mutable object, caller sửa nó có thể ảnh hưởng cả mảng gốc và mảng kết quả. Muốn snapshot ổn định cần **value object bất biến hoặc defensive copy đúng tầng**.

### 15.4. Không phải comparator nào cũng safe với mutation

Ngay cả khi array được copy, callback `compare(a,b)` có thể gọi `a.tags.push(...)` hoặc đổi rank map global. Như vậy phép sort vẫn có hiệu ứng. **Copy array không làm mọi callback trở thành pure.**

## 16. Xây chính sách sắp xếp công việc bằng các khối đơn giản

Áp dụng các hàm đã học vào `Ticket`:

```ts
const STATUS_RANK: Readonly<Record<Status, number>> = {
  OPEN: 0,
  BLOCKED: 1,
  CLOSED: 2
};

const PRIORITY_RANK: Readonly<Record<Priority, number>> = {
  URGENT: 0,
  HIGH: 1,
  NORMAL: 2,
  LOW: 3
};

const byStatus: Comparator<Ticket> = compareBy(
  ticket => STATUS_RANK[ticket.status],
  compareFinite
);

const byPriority: Comparator<Ticket> = compareBy(
  ticket => PRIORITY_RANK[ticket.priority],
  compareFinite
);

const byDueDate: Comparator<Ticket> = compareBy(
  ticket => ticket.dueDate,
  nullsLast(compareCodeUnit)
);

const byOwner: Comparator<Ticket> = compareBy(
  ticket => ticket.owner,
  compareVietnameseNames
);

const byId: Comparator<Ticket> = compareBy(
  ticket => ticket.id,
  compareCodeUnit
);

const ticketOrder = compareChain(
  byStatus,
  byPriority,
  byDueDate,
  byOwner,
  byId
);
```

### 16.1. Mỗi dòng biểu đạt một quyết định

`byPriority` không “trừ chuỗi” mà dùng rank có ý nghĩa nghiệp vụ. `byDueDate` không tự chuyển null thành một ngày giả. `byOwner` dùng locale có chủ đích. `byId` phá hòa theo khóa ổn định.

### 16.2. Hạn sớm chỉ đứng trước trong cùng nhóm ưu tiên

Nếu một việc `HIGH` đến hạn hôm nay và một việc `URGENT` đến hạn tuần sau, `URGENT` vẫn đứng trước vì **priority đã quyết định trước dueDate**.

Nếu sản phẩm muốn “sắp theo hạn rồi ưu tiên”, đổi thứ tự trong `compareChain`. Đây là **thay đổi chính sách**, không phải refactor tương đương.

### 16.3. Sắp giảm một phần mà không phá chính sách null

```ts
const byDueDescKeepNullLast: Comparator<Ticket> = compareBy(
  ticket => ticket.dueDate,
  nullsLast(reversed(compareCodeUnit))
);
```

Hàm trên sắp **ngày muộn trước ngày sớm trong nhóm có hạn**, nhưng vẫn để `null` cuối. Nó khác `reversed(byDueDate)`.

## 17. Validation phải xảy ra trước sorting

Dữ liệu đến từ REST/JSON, CSV hoặc message broker có thể thiếu field, chứa ngày không tồn tại hoặc priority lạ.

Một comparator không nên bị giao trách nhiệm:
- Parse cấu trúc JSON.
- Chẩn đoán tất cả lỗi của input.
- Gọi database để bù thông tin thiếu.
- Chuyển giá trị sai thành rank 0.
- Sinh ID ngẫu nhiên để phá hòa.

Các bước nên là:

```mermaid
flowchart TD
    A["Raw input: unknown"] --> B["Decode và validate"]
    B -->|Lỗi| C["Result/Error: field + reason"]
    B -->|Hợp lệ| D["Immutable Ticket snapshots"]
    D --> E["compareBy/projection"]
    E --> F["compareChain/ordering policy"]
    F --> G["sortCopy"]
    G --> H["Danh sách mới, input không đổi"]
```

### 17.1. Không đồng nhất `null` với invalid date

Một trường có kiểu `string|null` theo hợp đồng:
- `null` nghĩa là **chưa đặt hạn**, hợp lệ.
- `"2026-12-09"` là ngày hợp lệ.
- `"2026-02-30"` là **ngày sai** và phải trả lỗi, không được xếp vào nhóm null.
- `undefined` là field thiếu, trừ khi boundary quy định nghĩa riêng.

### 17.2. Nhánh lỗi nên mang ngữ cảnh

```ts
type DecodeError = Readonly<{
  code: "INVALID_DATE" | "INVALID_STATUS" | "INVALID_ID";
  field: string;
}>;
```

Lỗi có kiểu giúp caller hiển thị thông báo thích hợp. Không nên tự convert mọi dữ liệu không hợp lệ thành `"OPEN"` hoặc `1970-01-01` chỉ để comparator không ném lỗi.

### 17.3. Số tiền, điểm và timestamp

Nếu projection trả `number`, hãy quyết định xử lý `NaN`, `Infinity`, số âm, integer overflow hoặc precision trước khi so. Comparator không nên che lỗi dữ liệu bằng cách trả 0 cho mọi giá trị không thể so.

## 18. Hợp thành phép chiếu nhiều tầng

Không phải lúc nào khóa nằm trực tiếp trên object.

```ts
type Person = Readonly<{
  profile: Readonly<{
    name: string;
    department: Readonly<{
      code: string;
    }>;
  }>;
}>;
```

Ta có thể tách phép chiếu:

```ts
const profileOf = (p: Person) => p.profile;
const departmentOf = (profile: Person["profile"]) =>
  profile.department;
const codeOf = (department: Person["profile"]["department"]) =>
  department.code;

function compose<A, B, C>(
  f: (b: B) => C,
  g: (a: A) => B
): (a: A) => C {
  return a => f(g(a));
}

const departmentCode = compose(
  codeOf,
  compose(departmentOf, profileOf)
);

const byDepartmentCode = compareBy(
  departmentCode,
  compareCodeUnit
);
```

### 18.1. Đọc theo luồng dữ liệu

```text
Person
  ↓ profileOf
Profile
  ↓ departmentOf
Department
  ↓ codeOf
code: string
  ↓ compareCodeUnit
Thứ tự giữa hai Person
```

Với các bước nghiệp vụ quan trọng, **đặt tên projection** như `departmentCode` thường dễ bảo trì hơn một biểu thức point-free nhiều tầng không có tên.

### 18.2. Trường nested optional

Nếu `profile` hoặc `department` có thể vắng, phép chiếu phải trả `Option/Result` hoặc `T|null` theo hợp đồng. Không nên dùng `!` non-null assertion chỉ để im lỗi TypeScript và rồi lỗi runtime khi thiếu dữ liệu.

### 18.3. Relation của composition

`compareBy(compose(f,g), compareC)` tương đương với nâng comparator qua `f` rồi `g` theo kiểu phù hợp. Các phép ghép này chỉ có lợi nếu **chiếu khóa là phép tính có nghĩa, ổn định và không gây hiệu ứng**.

## 19. Lựa chọn thiết kế: Comparator<T> hay cấu trúc SortKey<T>?

Có hai cách thể hiện policy.

### 19.1. Cách A: danh sách comparators

```ts
const order = compareChain(
  byStatus, byPriority, byDueDate, byOwner, byId
);
```

Dễ đọc thứ tự ưu tiên, tái sử dụng từng tiêu chí và thay đổi linh hoạt.

### 19.2. Cách B: một projection trả khóa tổng hợp

```ts
type TicketSortKey = Readonly<{
  statusRank: number;
  priorityRank: number;
  dueDate: string | null;
  owner: string;
  id: string;
}>;

function keyOf(ticket: Ticket): TicketSortKey {
  return {
    statusRank: STATUS_RANK[ticket.status],
    priorityRank: PRIORITY_RANK[ticket.priority],
    dueDate: ticket.dueDate,
    owner: ticket.owner,
    id: ticket.id
  };
}
```

Ta viết comparator cho `TicketSortKey` và nâng nó qua `keyOf`.

### 19.3. Lợi ích của khóa tổng hợp

- Làm rõ dữ liệu thực sự tham gia so sánh.
- Có thể cache nếu projection đắt.
- Dễ log **có kiểm soát** tại shell khi cần giải thích kết quả.
- Có thể kiểm thử “sort key của Ticket này là gì?” độc lập với thuật toán sort.
- Có thể version hóa chính sách projection.

### 19.4. Đánh đổi

Một khóa tổng hợp tạo object mới nếu được tính lặp lại trong comparator. Nếu dùng `compareBy(keyOf, compareSortKey)` trực tiếp, mỗi lần so có thể tạo hai key object. Với dữ liệu nhỏ không đáng kể; với workload lớn, có thể **tính key một lần cho mỗi item** trước khi sort.

## 20. Decorate–sort–undecorate: tính projection đắt một lần

Cách này còn được gọi là *Schwartzian transform* trong một số hệ sinh thái:

1. **Decorate:** tính `key(item)` một lần và giữ item gốc.
2. **Sort:** sắp các entry theo khóa đã tính.
3. **Undecorate:** lấy lại item theo thứ tự.

```ts
function sortByCachedKey<T, K>(
  items: readonly T[],
  project: (item: T) => K,
  compareKey: Comparator<K>
): T[] {
  const decorated = items.map((item, index) => ({
    item,
    key: project(item),
    index
  }));

  decorated.sort((a, b) => {
    const result = compareKey(a.key, b.key);

    // Khóa hòa: giữ thứ tự input bằng index.
    return result !== 0
      ? result
      : compareFinite(a.index, b.index);
  });

  return decorated.map(entry => entry.item);
}
```

### 20.1. Chi phí của projection lặp lại

Khi dùng:

```ts
items.sort(compareBy(expensiveKey, compareKey));
```

với sort dựa trên so sánh, comparator có thể được gọi O(n log n) lần. Mỗi lần `compareBy` chạy sẽ gọi projection **hai lần**.

Với decorate–sort–undecorate, projection được gọi **n lần**, còn comparator giữa keys được gọi trong lúc sort. Chi phí tổng là:

\[
O(n\cdot C_{project} + n\log n\cdot C_{compareKey})
\]

với giả định comparison sort có độ phức tạp điển hình O(n log n).

### 20.2. Không phải lúc nào cache cũng thắng

- Phải cấp phát `n` entry và key objects.
- Hai lượt `map` tăng allocation.
- Với projection đơn giản như `ticket.id`, chi phí lưu key có thể vượt lợi ích.
- Cache giữ snapshot của key tại thời điểm decorate; nếu dữ liệu mutable bị sửa đồng thời, cần chính sách đọc nhất quán.

**Hãy đo trên workload thực**, không suy đoán “cache luôn nhanh”.

### 20.3. Index tie-break có ý nghĩa gì?

`index` tạo thứ tự ổn định ngay cả khi comparator khóa trả 0. Nhưng nó **không làm kết quả độc lập với thứ tự input**. Nếu sản phẩm yêu cầu deterministic output từ cùng một tập bất kể thứ tự fetch, phải dùng khóa miền duy nhất như `id` trước index.

## 21. Sắp xếp đối tượng có khóa đắt hoặc từ hệ thống ngoài

Comparator không nên:

```ts
const badCompare = async (a: Ticket, b: Ticket) => {
  const x = await fetchPriority(a.id);
  const y = await fetchPriority(b.id);
  return x - y;
};
```

`Array.sort` cần **number đồng bộ**, không chờ `Promise<number>`. Cách trên sai contract và có thể dẫn đến kết quả không dự đoán được.

### 21.1. Lấy snapshot trước

```text
Shell:
  - Load tickets
  - Fetch priority/rating theo batch
  - Validate response
  - Xây immutable sort keys

Pure core:
  - Compare keys
  - Sort bản sao
  - Return ordered tickets
```

Nếu dữ liệu bên ngoài thay đổi trong khi đang sort, ta có một **sự khác nhau giữa những lần gọi comparator**, phá tính nhất quán. Snapshot giúp đóng băng ý nghĩa của một lần tính.

### 21.2. Không đẩy log vào comparator

Một comparator có thể được gọi nhiều lần, theo thứ tự engine quyết định. Nếu ghi audit trong đó, kết quả audit sẽ phụ thuộc số lần so và thuật toán nội bộ, không phải số ticket. Muốn log thứ tự cuối, hãy log một **sự kiện sau khi sort** tại shell, với chính sách bảo vệ dữ liệu phù hợp.

### 21.3. Với nhiều nguồn, cần rõ thời điểm snapshot

Nếu status lấy lúc t0 nhưng priority lấy lúc t1, policy cần quyết định sự lệch đó có chấp nhận được không. Pure comparator không chữa được vấn đề **stale snapshot**; đây là trách nhiệm boundary/orchestration.

## 22. Tính phức tạp và hiệu năng thực tế

Với `n` phần tử và comparator thuần:

| Hoạt động | Ước lượng thường gặp | Điểm cần đo |
| --- | --- | --- |
| Tạo bản sao mảng | O(n) | Allocation và bộ nhớ tạm |
| Comparison sort | O(n log n) điển hình | Số lượt comparator, phân bố input |
| M comparator trong chain | Tối đa M phép so mỗi cặp | Mức hòa ở từng khóa |
| Projection O(1) | Thường nhẹ nhưng lặp nhiều lần | Callback overhead/JIT |
| Projection đắt | Có thể chiếm phần lớn thời gian | Tính một lần rồi cache |
| So tên với Collator | Phụ thuộc độ dài và locale | Cost của key và collation |
| Full tie-break theo ID | Có thể tăng số lần so khóa cuối | Đổi lại kết quả xác định |

### 22.1. Phép so từ điển có lợi thế dừng sớm

Nếu hầu hết cặp khác status, `byPriority`, `byDueDate`, `byOwner` và `byId` **ít khi chạy**. Nếu hầu hết có cùng status/priority, các khóa sau chạy nhiều hơn. Hiệu năng phụ thuộc **phân bố dữ liệu**, không chỉ số comparator.

### 22.2. Sắp chỉ một phần có thể không cần full sort

Nếu cần **top 10 công việc khẩn nhất** trong hàng triệu dòng, full sort O(n log n) có thể không phải giải pháp tối ưu. Có thể dùng heap/top-k với O(n log k) trong điều kiện phù hợp, hoặc chiến lược selection khác. Nhưng **vẫn phải dùng comparator đúng hợp đồng** và định nghĩa tie-break cho top-k nếu yêu cầu xác định.

### 22.3. Benchmark phải giữ semantics

Không so cách A có đủ status/priority/due/owner/id với cách B chỉ sắp theo priority rồi bảo B nhanh hơn. Hai trường hợp khác nghiệp vụ.

Để đánh giá:
- Cùng dữ liệu và cùng kết quả expected.
- Có xác nhận input không bị sửa khi contract yêu cầu.
- Đo cả thời gian và allocation.
- Warmup, nhiều lần đo, độ biến thiên và môi trường runtime.
- Lặp với kích thước và phân bố “mức hòa” khác nhau.

### 22.4. Số liệu microbenchmark khác latency toàn hệ thống

Nếu gọi API truy vấn DB chiếm 90% thời gian, tối ưu comparator 2 lần có thể chỉ cải thiện phần nhỏ latency cuối cùng. **Tối ưu đúng vùng nóng** dựa trên profile, không chỉ vì biểu thức `sort` trông phức tạp.

## 23. Chương trình TypeScript đầy đủ: quy tắc bảng công việc

Chương trình dưới đây kết hợp:

- Comparator số, chuỗi, locale và nullable.
- Phép chiếu `compareBy`, ghép `compareChain`, đảo chiều `reversed`.
- Thứ tự trạng thái/ưu tiên theo rank nghiệp vụ.
- Hạn sớm trước, thiếu hạn cuối.
- Tên người phụ trách và ID để tie-break.
- Decode dữ liệu `unknown` từ boundary, kiểm tra ngày ISO hợp lệ.
- Sắp xếp bản sao, so kết quả với oracle đã xác định thủ công.
- Kiểm tra luật comparator, trường hợp null, đảo chiều theo từng khóa và không sửa input.
- Thử cached-key sort cho **cùng một thứ tự giá trị**.

Lưu vào `SortCompositionDemo.ts`; biên dịch TypeScript strict, target ES2020 trở lên. Không cần thư viện bên ngoài.

```ts
type Comparator<T> = (left: T, right: T) => number;
type Projection<T, K> = (value: T) => K;

function sign(value: number): -1 | 0 | 1 {
  if (!Number.isFinite(value)) {
    throw new RangeError("Comparator returned non-finite number");
  }

  return value < 0 ? -1 : value > 0 ? 1 : 0;
}

function compareFinite(a: number, b: number): number {
  if (!Number.isFinite(a) || !Number.isFinite(b)) {
    throw new RangeError("Only finite numbers supported");
  }

  return a < b ? -1 : a > b ? 1 : 0;
}

function compareCodeUnit(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function compareBy<T, K>(
  project: Projection<T, K>,
  compareKey: Comparator<K>
): Comparator<T> {
  return (a, b) => compareKey(project(a), project(b));
}

function reversed<T>(
  compare: Comparator<T>
): Comparator<T> {
  return (a, b) => compare(b, a);
}

function compareChain<T>(
  ...comparators: readonly Comparator<T>[]
): Comparator<T> {
  return (a, b) => {
    for (const compare of comparators) {
      const result = compare(a, b);

      if (result !== 0) {
        return result;
      }
    }

    return 0;
  };
}

function nullsLast<T>(
  compare: Comparator<T>
): Comparator<T | null> {
  return (a, b) => {
    if (a === null && b === null) return 0;
    if (a === null) return 1;
    if (b === null) return -1;
    return compare(a, b);
  };
}

function sortCopy<T>(
  input: readonly T[],
  compare: Comparator<T>
): T[] {
  return [...input].sort(compare);
}

function sortByCachedKey<T, K>(
  values: readonly T[],
  project: Projection<T, K>,
  compareKey: Comparator<K>
): T[] {
  const decorated = values.map((value, index) => ({
    value,
    index,
    key: project(value)
  }));

  decorated.sort((a, b) => {
    const first = compareKey(a.key, b.key);

    return first !== 0
      ? first
      : compareFinite(a.index, b.index);
  });

  return decorated.map(item => item.value);
}

type Status = "OPEN" | "BLOCKED" | "CLOSED";
type Priority = "URGENT" | "HIGH" | "NORMAL" | "LOW";

type Ticket = Readonly<{
  id: string;
  status: Status;
  priority: Priority;
  dueDate: string | null;
  owner: string;
}>;

const STATUS_RANK: Readonly<Record<Status, number>> = {
  OPEN: 0,
  BLOCKED: 1,
  CLOSED: 2
};

const PRIORITY_RANK: Readonly<Record<Priority, number>> = {
  URGENT: 0,
  HIGH: 1,
  NORMAL: 2,
  LOW: 3
};

const collator = new Intl.Collator("vi", {
  usage: "sort",
  sensitivity: "variant",
  numeric: true
});

const compareOwner: Comparator<string> = (a, b) =>
  collator.compare(a, b);

const byStatus: Comparator<Ticket> = compareBy(
  t => STATUS_RANK[t.status],
  compareFinite
);

const byPriority: Comparator<Ticket> = compareBy(
  t => PRIORITY_RANK[t.priority],
  compareFinite
);

const byDueDate: Comparator<Ticket> = compareBy(
  t => t.dueDate,
  nullsLast(compareCodeUnit)
);

const byOwner: Comparator<Ticket> = compareBy(
  t => t.owner,
  compareOwner
);

const byId: Comparator<Ticket> = compareBy(
  t => t.id,
  compareCodeUnit
);

const ticketOrder = compareChain(
  byStatus,
  byPriority,
  byDueDate,
  byOwner,
  byId
);

type TicketSortKey = Readonly<{
  statusRank: number;
  priorityRank: number;
  dueDate: string | null;
  owner: string;
  id: string;
}>;

function ticketKey(t: Ticket): TicketSortKey {
  return {
    statusRank: STATUS_RANK[t.status],
    priorityRank: PRIORITY_RANK[t.priority],
    dueDate: t.dueDate,
    owner: t.owner,
    id: t.id
  };
}

const compareTicketKeys: Comparator<TicketSortKey> =
  compareChain(
    compareBy((k: TicketSortKey) => k.statusRank, compareFinite),
    compareBy((k: TicketSortKey) => k.priorityRank, compareFinite),
    compareBy((k: TicketSortKey) => k.dueDate, nullsLast(compareCodeUnit)),
    compareBy((k: TicketSortKey) => k.owner, compareOwner),
    compareBy((k: TicketSortKey) => k.id, compareCodeUnit)
  );

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function ok<T>(value: T): Readonly<{ ok: true; value: T }> {
  return { ok: true, value };
}

function err<E>(error: E): Readonly<{ ok: false; error: E }> {
  return { ok: false, error };
}

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}

// Kiểm tra ngày lịch ISO, không chỉ format chữ.
function isIsoDate(value: string): boolean {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);

  if (match === null) {
    return false;
  }

  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);

  if (year < 1 || month < 1 || month > 12) {
    return false;
  }

  const leap = year % 4 === 0
    && (year % 100 !== 0 || year % 400 === 0);

  const daysInMonths = [
    31, leap ? 29 : 28, 31, 30, 31, 30,
    31, 31, 30, 31, 30, 31
  ];

  return day >= 1 && day <= daysInMonths[month - 1];
}

type DecodeIssue =
  | "INVALID_OBJECT"
  | "INVALID_ID"
  | "INVALID_STATUS"
  | "INVALID_PRIORITY"
  | "INVALID_OWNER"
  | "INVALID_DUE_DATE";

function decodeTicket(input: unknown): Result<Ticket, DecodeIssue> {
  if (!isRecord(input)) {
    return err("INVALID_OBJECT");
  }

  const { id, status, priority, dueDate, owner } = input;

  if (typeof id !== "string" || id.trim() === "") {
    return err("INVALID_ID");
  }

  if (
    status !== "OPEN"
    && status !== "BLOCKED"
    && status !== "CLOSED"
  ) {
    return err("INVALID_STATUS");
  }

  if (
    priority !== "URGENT"
    && priority !== "HIGH"
    && priority !== "NORMAL"
    && priority !== "LOW"
  ) {
    return err("INVALID_PRIORITY");
  }

  if (typeof owner !== "string" || owner.trim() === "") {
    return err("INVALID_OWNER");
  }

  if (
    dueDate !== null
    && (
      typeof dueDate !== "string"
      || !isIsoDate(dueDate)
    )
  ) {
    return err("INVALID_DUE_DATE");
  }

  return ok({ id, status, priority, dueDate, owner });
}

function check(
  condition: unknown,
  message: string
): asserts condition {
  if (!condition) throw new Error(message);
}

// O(n^3): chỉ dùng cho tập test nhỏ.
function checkComparatorLaws<T>(
  values: readonly T[],
  compare: Comparator<T>
): void {
  for (const a of values) {
    check(sign(compare(a, a)) === 0,
      "Reflexivity failed");

    for (const b of values) {
      check(
        sign(compare(a, b)) === -sign(compare(b, a)),
        "Sign antisymmetry failed"
      );

      for (const c of values) {
        if (compare(a, b) <= 0 && compare(b, c) <= 0) {
          check(compare(a, c) <= 0,
            "Transitivity failed");
        }
      }
    }
  }
}

function runDemo(): void {
  const tickets: readonly Ticket[] = [
    {
      id: "T-104",
      status: "OPEN",
      priority: "HIGH",
      dueDate: "2026-12-12",
      owner: "Bình"
    },
    {
      id: "T-102",
      status: "OPEN",
      priority: "URGENT",
      dueDate: null,
      owner: "An"
    },
    {
      id: "T-107",
      status: "BLOCKED",
      priority: "URGENT",
      dueDate: "2026-12-09",
      owner: "Cường"
    },
    {
      id: "T-101",
      status: "OPEN",
      priority: "URGENT",
      dueDate: "2026-12-09",
      owner: "Bình"
    },
    {
      id: "T-103",
      status: "OPEN",
      priority: "URGENT",
      dueDate: "2026-12-09",
      owner: "An"
    },
    {
      id: "T-105",
      status: "CLOSED",
      priority: "LOW",
      dueDate: null,
      owner: "Dung"
    },
    {
      id: "T-106",
      status: "OPEN",
      priority: "HIGH",
      dueDate: "2026-12-09",
      owner: "Ánh"
    },
    {
      id: "T-108",
      status: "OPEN",
      priority: "URGENT",
      dueDate: "2026-12-09",
      owner: "An"
    }
  ];

  const inputOrder = tickets.map(t => t.id).join(",");

  const sorted = sortCopy(tickets, ticketOrder);
  const ids = sorted.map(t => t.id).join(",");

  // Oracle xác định trước theo 5 quy tắc.
  const expected =
    "T-103,T-108,T-101,T-102,T-106,T-104,T-107,T-105";

  check(ids === expected, "Sai thứ tự bảng công việc");
  check(
    tickets.map(t => t.id).join(",") === inputOrder,
    "sortCopy đã thay đổi input"
  );

  // Các Ticket object được dùng lại; array root là mới.
  check(sorted !== tickets, "Phải tạo array mới");
  check(sorted[0] === tickets[4],
    "Phần tử vẫn là reference bất biến được chia sẻ");

  // Cache key tạo cùng thứ tự giá trị.
  const cached = sortByCachedKey(
    tickets, ticketKey, compareTicketKeys
  );

  check(
    cached.map(t => t.id).join(",") === expected,
    "Cached-key ordering sai"
  );

  // Quy tắc due null-last ở hai chiều.
  const asc = nullsLast(compareCodeUnit);
  const descKeepNullLast = nullsLast(reversed(compareCodeUnit));

  check(asc("2026-12-09", "2026-12-12") < 0,
    "Ngày sớm phải trước");
  check(asc(null, "2026-12-12") > 0,
    "null phải cuối");
  check(descKeepNullLast("2026-12-09", "2026-12-12") > 0,
    "Ngày muộn trước ở chiều giảm");
  check(descKeepNullLast(null, "2026-12-12") > 0,
    "Giảm dần nhưng null vẫn ở cuối");

  // Đảo toàn chuỗi KHÁC đảo riêng priority.
  const reverseAll = sortCopy(tickets, reversed(ticketOrder));
  check(reverseAll[0].id === "T-105",
    "Đảo toàn thứ tự phải đưa CLOSED/LOW lên trước");

  const priorityDescOnly = compareChain(
    byStatus,
    reversed(byPriority),
    byDueDate,
    byOwner,
    byId
  );
  const changed = sortCopy(tickets, priorityDescOnly);
  check(changed[0].priority === "HIGH",
    "Đảo riêng priority trong nhóm OPEN");

  // Boundary validation cho dữ liệu unknown.
  const parsed = decodeTicket({
    id: "T-200",
    status: "OPEN",
    priority: "NORMAL",
    dueDate: "2028-02-29",
    owner: "An"
  });

  check(parsed.ok && parsed.value.id === "T-200",
    "Phải chấp nhận ngày nhuận hợp lệ");

  const invalid = decodeTicket({
    id: "T-X",
    status: "OPEN",
    priority: "HIGH",
    dueDate: "2026-02-30",
    owner: "An"
  });

  check(!invalid.ok && invalid.error === "INVALID_DUE_DATE",
    "Phải từ chối ngày lịch không tồn tại");

  check(!isIsoDate("2026-02-29"),
    "2026 không là năm nhuận");
  check(isIsoDate("2028-02-29"),
    "2028 là năm nhuận");

  // Property tests cỡ nhỏ: comparator laws.
  checkComparatorLaws(tickets, ticketOrder);

  // Đổi thứ tự nguồn không đổi kết quả vì ID duy nhất.
  const permuted = [...tickets].reverse();

  check(
    sortCopy(permuted, ticketOrder)
      .map(t => t.id).join(",") === expected,
    "Không ổn định theo tập giá trị có ID duy nhất"
  );

  console.log("PASS: projection, comparison, ordering and laws");
  console.log("Sorted IDs: " + ids);
  console.log("Original IDs: " + inputOrder);
}

runDemo();
```

Đầu ra dự kiến:

```text
PASS: projection, comparison, ordering and laws
Sorted IDs: T-103,T-108,T-101,T-102,T-106,T-104,T-107,T-105
Original IDs: T-104,T-102,T-107,T-101,T-103,T-105,T-106,T-108
```

### 23.1. Vì sao chương trình có thể kiểm tra độc lập?

- `STATUS_RANK`/`PRIORITY_RANK` mã hóa chính sách nghiệp vụ rõ ràng.
- `compareBy` nâng comparator từ khóa sang Ticket, không thay đổi giá trị.
- `compareChain` dùng tiêu chí sau **chỉ khi hòa**.
- `nullsLast` phân biệt không có hạn với một ngày cụ thể.
- `collator` thể hiện chính sách so tên tiếng Việt.
- `byId` khiến thứ tự với các ID duy nhất có thể tái hiện.
- `sortCopy` giữ array gốc không đổi.
- `decodeTicket` xác thực schema và ngày ISO ở boundary.
- `checkComparatorLaws` kiểm tra các luật trên **tập input hữu hạn**, không tự chứng minh tính đúng cho mọi dữ liệu.
- `sortByCachedKey` cho thấy cách tính projection một lần khi cần.

### 23.2. Những giới hạn được nêu rõ

- Dữ liệu Ticket ví dụ chỉ chứa primitive/string/null; không mô hình nested mutable object.
- `Readonly<Ticket>` không tự làm giá trị runtime bất biến khi caller có alias mutable.
- `Intl.Collator` có thể phụ thuộc cấu hình locale/ICU; ID tie-break làm rõ những trường hợp tên hòa trên môi trường đã chọn.
- `decodeTicket` trả một lỗi tại một thời điểm theo thứ tự validation; với import cần báo mọi lỗi, hãy thiết kế kiểu tích lũy riêng.
- Chương trình không kiểm tra **ID trùng** trong cả danh sách; nếu cần, validate uniqueness ở boundary.
- Thứ tự ngày ISO lexicographic chỉ được bảo đảm trong miền **calendar date có định dạng và hệ lịch thống nhất**.
- Không đo hiệu năng thực tế. Cached-key sort cấp phát thêm entry; chỉ chọn sau profiling/benchmark có workload.
- `sortCopy` không đảm bảo tính đúng nếu comparator đọc state mutable hoặc có side effects.
- Chương trình không làm I/O; `console.log` chỉ nằm ở cuối phần trình diễn.

## 24. Các phép kiểm thử nên có trước khi đưa comparator vào hệ thống

Comparator thường được tái sử dụng ở UI, export, báo cáo hoặc batch; cần bộ test cụ thể.

### 24.1. Expected tính tay

Tạo một tập nhỏ có:
- Status khác nhau.
- Priority khác nhau trong cùng status.
- DueDate khác nhau trong cùng priority.
- Một trường hợp dueDate null.
- Owner khác nhau cùng ngày.
- ID khác nhau nhưng các khóa trên hòa.

Tính **thứ tự expected trước** bằng cách đọc đặc tả, không lấy kết quả `sort` làm expected.

### 24.2. Test comparator laws

Với tập dữ liệu hữu hạn, kiểm tra:

```text
sign(c(a,a)) = 0
sign(c(a,b)) = -sign(c(b,a))
c(a,b) <= 0 && c(b,c) <= 0 ⇒ c(a,c) <= 0
```

Ngoài ra, kiểm tra cùng một cặp trả cùng kết quả khi gọi nhiều lần, nhất là nếu có risk clock/cache/state.

### 24.3. Property hoán vị

Nếu comparator cuối dùng khóa unique:

```text
sort(permutation(xs), order) == sort(xs, order)
```

so **thứ tự ID**, trong điều kiện input chứa cùng tập Ticket và không có ID trùng. Nếu comparator để hòa mà không có unique tie-break, property này **không nhất thiết đúng** vì stable sort giữ thứ tự input.

### 24.4. Property non-interference

`sortCopy(xs,c)` không được đổi thứ tự `xs` hoặc mutate các phần tử. Có thể lưu snapshot ID, dùng deep-freeze trong test khi thích hợp, và kiểm tra các object ở các vị trí trước/sau.

### 24.5. Mutation tests

Cố tình thay:
- `statusRank.OPEN = 0` thành `2`.
- Đổi `nullsLast` thành `nullsFirst`.
- Bỏ `byId`.
- Đảo `byPriority`.
- Dùng `sort` trên mảng caller.

Một bộ test tốt phải phát hiện những thay đổi trái hợp đồng.

### 24.6. Test từng comparator nhỏ

Kiểm tra `compareFinite` trên số âm, 0, số dương và dữ liệu không hữu hạn; kiểm tra `nullsLast` trên null/null, null/date, date/date; kiểm tra `compareOwner` trên cặp tên đại diện theo chính sách locale.

### 24.7. Tách đo hiệu năng khỏi unit tests

Không dùng “test chạy trong 2 ms trên laptop tác giả” làm oracle chất lượng. Muốn benchmark comparator phải có **warmup, độ biến thiên, môi trường, dữ liệu đại diện và cùng kết quả**.

## 25. Các nhầm lẫn phổ biến về projection và comparator composition

1. **“Phép chiếu tự sắp xếp danh sách.”** Sai: projection chỉ lấy khóa; comparator mới định nghĩa thứ tự; sort mới thực thi.
2. **“`compareBy` nhận một khóa là đủ.”** Không: phải có thứ tự trên khóa hoặc dùng một comparator mặc định được quy định rõ.
3. **“Hàm bậc cao luôn thuần.”** Không nếu callback đọc/ghi state ẩn.
4. **“Comparator trả boolean được.”** Không theo hợp đồng âm/0/dương.
5. **“Dùng `a-b` luôn an toàn.”** Không với `NaN`, vô cực hoặc miền số không phù hợp.
6. **“`cmp(a,b)=0` nghĩa là `a===b`.”** Không: bằng nhau chỉ theo khóa đã chọn.
7. **“Comparator có thể trả kết quả ngẫu nhiên.”** Không: cần consistency để sort đúng.
8. **“Tính bắc cầu chỉ quan trọng trong toán.”** Sai: thuật toán sort dựa vào quan hệ thứ tự nhất quán.
9. **“`thenBy` cộng hai kết quả comparator.”** Sai: chỉ dùng tiêu chí sau khi tiêu chí đầu hòa.
10. **“`thenBy(a,b)` tương đương `thenBy(b,a)`.”** Sai: ưu tiên đã thay đổi.
11. **“Đảo comparator ghép chỉ đảo khóa đầu.”** Sai: `reversed(compareChain(...))` đảo toàn bộ quan hệ.
12. **“Đảo `nullsLast` vẫn giữ null cuối.”** Sai: phải đảo comparator non-null **trước** khi bọc nullsLast.
13. **“Sort theo tên enum luôn đúng thứ tự nghiệp vụ.”** Không: trạng thái và ưu tiên cần mapping rank.
14. **“Undefined và null luôn cùng nghĩa.”** Không: phụ thuộc schema và boundary.
15. **“Một chuỗi khớp `YYYY-MM-DD` chắc là ngày hợp lệ.”** Không: `2026-02-30` không tồn tại.
16. **“Hai timestamp có offset khác nhau so chuỗi sẽ đúng thứ tự thời điểm.”** Không: cần normalize về instant.
17. **“UTF-16 order đồng nghĩa tên tiếng Việt được sắp tự nhiên.”** Không: cần policy locale/collation.
18. **“`Intl.Collator` luôn cho cùng kết quả trên mọi ICU version.”** Không nên mặc định nếu cần reproducibility tuyệt đối.
19. **“Stable sort khiến output độc lập input.”** Sai: trường hợp comparator hòa giữ thứ tự ban đầu.
20. **“Thêm ID tie-break không cần validate ID unique.”** Chưa đủ nếu ID có thể trùng.
21. **“`sort` luôn trả mảng mới.”** Sai: nó sửa array.
22. **“`toSorted` có ở mọi JavaScript runtime.”** Không: cần kiểm tra hỗ trợ ES2023.
23. **“Copy array cũng deep-copy tất cả Ticket.”** Sai: phần tử object còn chung reference.
24. **“Chỉ cần Readonly là đủ an toàn runtime.”** Không: TypeScript chỉ kiểm tra kiểu tĩnh.
25. **“Dùng async comparator trong `sort` sẽ tự await.”** Sai: sort yêu cầu comparator đồng bộ.
26. **“Có thể query DB trong comparator vì sẽ chỉ gọi vài lần.”** Sai: số lần/thứ tự gọi không phải hợp đồng business; gây I/O và inconsistency.
27. **“Dùng `Date.now()` trong comparator không ảnh hưởng tính đúng.”** Có thể phá consistency giữa các lượt so.
28. **“Tối ưu bằng cache key luôn nhanh hơn.”** Không: tốn allocation và có thể không cần cho projection rẻ.
29. **“Path `compareBy` luôn được gọi đúng một lần mỗi Ticket.”** Không: comparator có thể chiếu lại nhiều lần.
30. **“Top-k bắt buộc phải full sort.”** Không: có thể dùng cấu trúc/thuật toán selection khác khi workload lớn.
31. **“Một bộ test sắp xếp ví dụ chứng minh mọi comparator law.”** Không: kiểm thử hữu hạn chỉ tăng độ tin cậy.
32. **“Một lỗi data có thể xử lý bằng cách gán rank mặc định.”** Nguy hiểm nếu che invalid input; phải có policy rõ.
33. **“Comparator composition đồng nghĩa tính tổng trọng số.”** Không: lexicographic order khác weighted score.
34. **“Viết nhiều comparator luôn khó bảo trì hơn một hàm dài.”** Chưa chắc: tên, hợp đồng và test có thể giảm chi phí hiểu.
35. **“Đúng output một lần là đủ để đổi engine/sort library.”** Không: cần kiểm tra stable semantics, dữ liệu biên, kiểu và hiệu năng.
36. **“Functor/Monad là điều kiện tiên quyết để ghép comparator.”** Không: có thể dùng compareBy, thenBy trực tiếp; contramap là cách giải thích đại số nếu cần.

## 26. Bài tập thực hành

**Bài 1 — Khái niệm.** Phân biệt projection, comparator và sort bằng kiểu hàm. `compareBy` là hàm bậc cao vì sao?

**Bài 2 — Cơ bản.** Viết `compareNumbers` trả số âm/0/dương cho hai số hữu hạn mà không dùng phép trừ.

**Bài 3 — Projection.** Với `type Book={title:string,pages:number}`, viết comparator tăng theo pages dùng `compareBy`.

**Bài 4 — Khóa suy ra.** Viết comparator theo độ dài `title` của Book. Nếu độ dài bằng nhau, thêm title tăng theo mã đơn vị.

**Bài 5 — Thứ tự tiêu chí.** Hai công việc: A ưu tiên URGENT hạn 20/12, B ưu tiên HIGH hạn 08/12. Với priority trước dueDate, việc nào đứng trước? Đảo ưu tiên tiêu chí thì sao?

**Bài 6 — thenBy.** Vì sao `byPrice(a,b)+bySku(a,b)` có thể sai? Nêu một ví dụ với hai kết quả là -1 và +1.

**Bài 7 — Luật.** Giải thích tính tự so, phản đối xứng về dấu và bắc cầu. Viết test với ba số 1,2,3.

**Bài 8 — Identity.** Comparator luôn trả 0 có vai trò gì với `thenBy`/`compareChain`?

**Bài 9 — Composition.** Vì sao `thenBy(thenBy(a,b),c)` và `thenBy(a,thenBy(b,c))` tương đương nếu comparator thuần, nhưng `thenBy(a,b)` và `thenBy(b,a)` không tương đương?

**Bài 10 — Đảo riêng tiêu chí.** Viết comparator giá giảm và SKU tăng. Vì sao không dùng `reversed(compareChain(byPrice,bySku))`?

**Bài 11 — Rank.** Ánh xạ `OPEN/BLOCKED/CLOSED` thành rank theo yêu cầu. Nếu chỉ sort tên string thì sao?

**Bài 12 — Nulls.** Viết `nullsLast` cho ngày string. So `null` với `"2026-12-09"`, `null` với `null` và hai ngày có giá trị.

**Bài 13 — Giảm ngày nhưng null cuối.** Hãy xây comparator giảm ngày trong nhóm có hạn, vẫn để null ở cuối. Chỉ ra công thức sai.

**Bài 14 — Calendar date.** Chuỗi `"2026-02-30"` phù hợp mẫu số nhưng có hợp lệ không? Vì sao phải validate trước sorting?

**Bài 15 — Timezone.** So hai chuỗi timestamp `"2026-01-01T00:00:00Z"` và `"2026-01-01T07:00:00+07:00"` theo lexicographic có thể sai ý nghĩa thời điểm thế nào?

**Bài 16 — Locale.** Vì sao so tên người bằng `a<b` chưa đủ? Chọn và mô tả một cấu hình `Intl.Collator("vi", ...)`.

**Bài 17 — Stable sort.** Nếu hai item cùng price nhưng ID khác nhau, stable sort theo price sẽ làm gì? Làm thế nào output không phụ thuộc thứ tự input?

**Bài 18 — Không sửa input.** Viết `sortCopy` và test array đầu vào giữ nguyên thứ tự sau sort.

**Bài 19 — Aliasing.** `sortCopy` có tạo object Ticket mới không? Nếu Ticket chứa `tags: string[]`, rủi ro gì tồn tại?

**Bài 20 — Nested projection.** Cho `Employee.profile.department.code`, hãy dựng projection có tên và comparator theo code.

**Bài 21 — Contramap.** Với `f:A→B`, `g:B→C`, giải thích quy luật hợp thành của `compareBy` qua `f` và `g`.

**Bài 22 — Cached key.** Khi `project(item)` rất đắt, giải thích decorate–sort–undecorate giảm số lần gọi projection thế nào và đánh đổi allocation gì.

**Bài 23 — Async.** Vì sao `sort(async (a,b)=>...)` không hợp lệ? Đề xuất xử lý khi khóa so cần lấy từ API.

**Bài 24 — Complexity.** Nếu `n` rất lớn nhưng chỉ cần top 10, full sort có thể là lãng phí ra sao? So complexity O(n log n) với heap top-k O(n log k) trong mô hình thường gặp.

**Bài 25 — Test laws.** Thiết kế test kiểm tra tính bắc cầu của comparator trên tập Ticket nhỏ, test null, tie-break và độc lập với hoán vị input.

**Bài 26 — Bài tổng hợp.** Cho 8 Ticket ở mục 23, tự tính thứ tự theo status, priority, dueDate, owner và ID; nêu vì sao `T-102` (URGENT nhưng null due) đứng sau ba công việc URGENT có hạn nhưng trước công việc HIGH.

### Gợi ý đáp án

- **Bài 1:** Projection `T→K` lấy khóa, comparator `(K,K)→number` so khóa, sort dùng comparator để trả collection được sắp. `compareBy` nhận hai hàm và trả hàm mới.
- **Bài 2:** `return a < b ? -1 : a > b ? 1 : 0` sau khi reject `NaN`/vô cực theo hợp đồng.
- **Bài 3:** `compareBy((b:Book)=>b.pages,compareFinite)`.
- **Bài 4:** `compareChain(compareBy(b=>b.title.length, compareFinite),compareBy(b=>b.title,compareCodeUnit))` với annotation kiểu Book phù hợp.
- **Bài 5:** A trước B khi priority quan trọng hơn; B trước A khi dueDate quan trọng hơn.
- **Bài 6:** Kết quả -1 + 1 = 0 làm mất quyết định của tiêu chí giá; phải dùng tiêu chí phụ **chỉ khi giá hòa**.
- **Bài 7:** `cmp(a,a)=0`, dấu `cmp(a,b)` đảo khi đổi chỗ, và `a≤b≤c⇒a≤c`. Test các cặp/bộ ba trên `[1,2,3]`.
- **Bài 8:** Hàm luôn hòa là identity: `thenBy(alwaysEqual,c)` và `thenBy(c,alwaysEqual)` tương đương c.
- **Bài 9:** Nhóm ngoặc không thay đổi tiêu chí đầu tiên khác 0; đổi thứ tự a/b thay **tiêu chí nào quyết định trước**.
- **Bài 10:** `compareChain(reversed(byPrice),bySku)`. Đảo cả chain cũng đảo tie-break SKU.
- **Bài 11:** `OPEN:0,BLOCKED:1,CLOSED:2`; sort string cho thứ tự chữ cái không phải nghiệp vụ.
- **Bài 12:** `null` so với ngày trả dương, `null`/`null` trả 0, ngày so theo comparator non-null.
- **Bài 13:** `nullsLast(reversed(compareCodeUnit))`; `reversed(nullsLast(compareCodeUnit))` sai vì đẩy null lên đầu.
- **Bài 14:** Không hợp lệ, vì tháng 2 năm 2026 không có ngày 30; format không đủ kiểm tra lịch.
- **Bài 15:** Hai chuỗi có thể biểu diễn cùng instant nhưng có dạng ký tự khác; cần parse/normalize về UTC instant.
- **Bài 16:** UTF-16 không phải collation tiếng Việt; ví dụ `new Intl.Collator("vi",{usage:"sort",sensitivity:"variant",numeric:true})`.
- **Bài 17:** Stable sort giữ thứ tự input giữa các phần tử giá hòa; thêm ID unique làm khóa cuối để có thứ tự xác định.
- **Bài 18:** `const out=[...input].sort(compare)`; so danh sách ID input trước/sau và expected out.
- **Bài 19:** Không, chỉ array mới; object phần tử còn reference cũ. Nested mutable tags có thể thay đổi qua alias ở cả hai nơi.
- **Bài 20:** `departmentCode=(e:Employee)=>e.profile.department.code`; `compareBy(departmentCode,compareCodeUnit)`.
- **Bài 21:** `compareBy(f,compareBy(g,compareC))` tương đương `compareBy(g∘f,compareC)` theo giá trị.
- **Bài 22:** Thay vì projection khoảng O(n log n) lượt, decorate tính O(n) lần; tốn bộ nhớ O(n) entry/key và lượt map.
- **Bài 23:** `sort` cần number đồng bộ; fetch khóa ở shell trước, chuẩn hóa thành snapshot rồi sort với comparator thuần.
- **Bài 24:** Heap top-k với k nhỏ có thể gần O(n log k), so với full sort thường O(n log n); vẫn cần tie-break và đo overhead.
- **Bài 25:** Tạo ba vòng lặp trên tập nhỏ để test tính bắc cầu, cặp null/date và cặp ID khác; hoán vị input phải giữ output ID khi ID unique.
- **Bài 26:** `T-103, T-108, T-101, T-102, T-106, T-104, T-107, T-105`. Ba URGENT có hạn 09/12 đứng trước URGENT không hạn; toàn bộ URGENT của OPEN vẫn trước HIGH.

## Kết luận

**Kết hợp phép chiếu, phép so sánh và quy tắc sắp xếp** là một ứng dụng thực tế của **hợp thành hàm và hàm bậc cao**. Phép chiếu `T→K` tách khóa nghiệp vụ khỏi object; comparator định nghĩa thứ tự có quy luật trên khóa; `compareBy` nâng comparator theo projection; `thenBy`/`compareChain` ghép nhiều tiêu chí mà **không đánh mất độ ưu tiên** của tiêu chí đứng trước.

Những chi tiết như **ngày thiếu, thứ tự tăng/giảm riêng từng khóa, locale tiếng Việt, stable sort và tie-break bằng ID** không phải chuyện trang trí: chúng quyết định output đúng hay sai. Một comparator tốt phải **thuần, nhất quán, bắc cầu**, chạy trên dữ liệu đã validate và không tự gây hiệu ứng bằng cách gọi DB, clock hay random. Khi sắp xếp, hãy tạo bản sao nếu không được phép sửa input, và nhớ rằng copy array không tự deep-copy phần tử.

Khi thiết kế production, ưu tiên **các comparator nhỏ có tên, thứ tự ghép đúng đặc tả, test oracle/luật/ca biên và benchmark có dữ liệu đại diện**. Chỉ cache projection khi chi phí thực sự đáng kể. Mục tiêu không phải dùng nhiều combinator nhất, mà là **biến chính sách sắp xếp thành một cấu trúc hàm dễ đọc, dễ kiểm tra và dễ thay đổi mà vẫn giữ đúng hợp đồng nghiệp vụ**.
