# Hàm bậc cao trong lọc, sắp xếp, kiểm tra và xử lý lỗi

## Mục tiêu học tập

Trong một chương trình có dữ liệu sản phẩm, tài khoản hoặc giao dịch, chúng ta thường cần **lọc các mục thỏa điều kiện**, **sắp xếp theo nhiều tiêu chí**, **kiểm tra xem tất cả hoặc ít nhất một mục có hợp lệ không**, và **xử lý lỗi mà không làm mất ngữ cảnh**. Những nhu cầu này xuất hiện ở mọi phong cách lập trình. Lập trình hàm (Functional Programming) cung cấp một cách biểu đạt hữu ích: truyền **hành vi** vào một thao tác tổng quát dưới dạng **hàm bậc cao (higher-order function)**.

Một hàm bậc cao là hàm **nhận một hay nhiều hàm làm đối số, hoặc trả về một hàm**. Chẳng hạn, `filter` nhận một *predicate* để chọn phần tử, `sort` nhận *comparator* để quy định thứ tự, `every` nhận điều kiện để kiểm tra toàn tập, còn `mapResult`/`flatMapResult` nhận các phép biến đổi nhằm hợp thành những phép tính có thể thất bại.

Bài học thuộc chương **Hàm bậc cao** của module **FUNCTIONAL_PROGRAMMING**, theo mục tiêu nắm tư duy pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy và lazy evaluation; biết suy luận tác dụng phụ, các ý tưởng Functor/Monad và đánh đổi khi thiết kế phần mềm. Trọng tâm ở đây không phải học thuộc tên phương thức mà là **hiểu hợp đồng callback, ngữ nghĩa lỗi và ranh giới hiệu ứng** để có thể dùng các phép toán này an toàn.

Sau bài học, bạn có thể:

1. Nhận diện *predicate*, *comparator*, *validator*, *mapper* và *error handler* như những hàm được truyền vào hàm khác.
2. Dùng `filter`, `some`, `every`, `find`, `findIndex` và giải thích **short-circuit** cùng trường hợp collection rỗng.
3. Hợp thành predicate bằng `and`, `or`, `not` mà không viết lại logic duyệt danh sách.
4. Sắp xếp theo nhiều khóa với comparator thỏa **tính nhất quán, phản đối xứng về dấu và tính bắc cầu**, không sửa array gốc.
5. Phân biệt lỗi validation, kết quả không tìm thấy và ngoại lệ hạ tầng.
6. Chọn giữa **fail-fast validation** và **tích lũy tất cả lỗi** theo nhu cầu giao diện và nghiệp vụ.
7. Dùng kiểu `Result<T,E>` và các hàm `mapResult`, `flatMapResult`, `mapError` để truyền thành công/lỗi qua pipeline.
8. Nhận diện lỗi khi dùng callback bất đồng bộ trong API duyệt đồng bộ.
9. Phân tích purity, aliasing, chi phí cấp phát, số lần gọi callback và khả năng gỡ lỗi.
10. Viết một chương trình TypeScript độc lập vận dụng lọc – sắp xếp – kiểm tra – xử lý lỗi, kèm các phép kiểm thử không sửa input.

> Các ví dụ dùng **TypeScript** với `strict: true` và JavaScript hiện đại. Chương trình đầy đủ ở phần thực hành chạy được sau khi biên dịch TypeScript với môi trường hỗ trợ ES2020 trở lên. `Readonly<T>`/`readonly T[]` chỉ ràng buộc **kiểu tĩnh**, không tự deep-freeze dữ liệu ở runtime. Không cần thư viện FP ngoài để hiểu các khái niệm trong bài.

## 1. Từ lặp thủ công đến truyền hành vi như dữ liệu

Giả sử cần lọc giá sản phẩm không âm:

```ts
const prices = [12_000, -1, 6_000, 0];

const valid: number[] = [];

for (const price of prices) {
  if (price >= 0) {
    valid.push(price);
  }
}
```

Có hai phần logic:

- **Cách duyệt, tạo danh sách kết quả:** luôn giống nhau với nhiều tác vụ lọc.
- **Điều kiện lựa chọn:** thay đổi theo nghiệp vụ.

Hàm bậc cao tách phần duyệt khỏi điều kiện:

```ts
const valid = prices.filter(price => price >= 0);
```

Ở đây `filter` là hàm bậc cao, còn `price => price >= 0` là hàm được truyền vào. Ta có thể thay predicate mà không phải viết lại vòng lặp.

### 1.1. Mô hình tổng quát

Nếu `T` là kiểu phần tử:

\[
Predicate<T> : T \rightarrow Boolean
\]

\[
filter : (List<T>, Predicate<T>) \rightarrow List<T>
\]

Kiểu TypeScript tương ứng:

```ts
type Predicate<T> = (value: T) => boolean;

function filterValues<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  const output: T[] = [];

  for (const value of values) {
    if (predicate(value)) {
      output.push(value);
    }
  }

  return output;
}
```

`filterValues` tạo array mới và dùng mutation **trên builder cục bộ**. Nó không tự thay đổi array đầu vào. Tuy nhiên, nếu `predicate` ghi vào biến global hoặc sửa object phần tử, toàn bộ lời gọi vẫn có **tác dụng phụ**.

### 1.2. Một hàm có thể trả về hàm khác

```ts
function atLeast(minimum: number): Predicate<number> {
  return value => value >= minimum;
}

const atLeastTen = atLeast(10);

console.log([4, 10, 16].filter(atLeastTen)); // [10, 16]
```

`atLeast` là hàm bậc cao **trả một hàm**. Callback đóng trên `minimum` để tạo điều kiện chuyên biệt. Nếu `minimum` được giữ như một giá trị ổn định và callback không đọc/ghi trạng thái ngoài, phép kiểm tra vẫn có thể thuần.

## 2. Hợp đồng callback quyết định tính đúng của cả pipeline

Một callback không chỉ là “một đoạn code chạy hộ”. Nó có **hợp đồng đầu vào, kết quả, số lần và thời điểm được gọi** do API chủ quản quy định.

| Vai trò | Kiểu khái quát | Ví dụ |
| --- | --- | --- |
| Predicate | `T → boolean` | “Có đang bán không?” |
| Comparator | `(T,T) → number` | “A đứng trước B?” |
| Mapper | `T → U` | “Đổi sản phẩm thành giá” |
| Validator | `T → Result<T,E>` | “Dữ liệu hợp lệ hay lỗi gì?” |
| Error mapper | `E → F` | “Đổi lỗi thấp tầng thành lỗi miền” |
| Error recoverer | `E → Result<T,F>` | “Có phương án khôi phục không?” |
| Reducer | `(A,T) → A` | “Gộp kết quả vào accumulator” |

Các kiểu này chỉ mô tả **hình dạng tham số và kết quả**, không tự chứng minh callback là pure.

### 2.1. Quy tắc thực hành

Khi truyền callback cho một hàm bậc cao, hãy kiểm tra:

1. Nó có phụ thuộc vào giá trị ngoài input, ví dụ `Date.now()` hoặc cache mutable?
2. Nó có sửa đối số, object lồng, biến đóng kín hoặc state toàn cục?
3. Nó có thể ném exception hoặc trả `Promise` không đúng kỳ vọng của API?
4. Nó có cần được gọi **đúng một lần** hay có thể chấp nhận gọi lại/thực thi khác thứ tự?
5. Nó có xử lý giá trị đặc biệt như `NaN`, `null` hoặc phần tử thiếu?
6. Kết quả của nó có **ý nghĩa miền nghiệp vụ** hay chỉ là chi tiết kỹ thuật?

### 2.2. “Callback là hàm” không đủ để bảo đảm purity

```ts
let inspected = 0;

const selected = [3, 5, 7].filter(value => {
  inspected++;              // Ghi trạng thái ngoài.
  return value > 4;
});
```

Array mới `selected` không sửa input, nhưng `inspected` thay đổi. Đây là **phép lọc có side effect**, không nên suy luận như một pipeline thuần hay thay đổi cơ chế duyệt tùy ý.

## 3. `filter`: lựa chọn phần tử, không biến đổi phần tử

`Array.prototype.filter` duyệt những phần tử mà mảng thực sự có tại thời điểm duyệt theo hợp đồng JavaScript, gọi predicate và tạo array mới từ các phần tử được chọn.

```ts
type Product = Readonly<{
  sku: string;
  category: "BOOK" | "TOOL";
  priceCents: number;
  available: boolean;
}>;

const catalog: readonly Product[] = [
  { sku: "BOOK-A", category: "BOOK", priceCents: 12_000,
    available: true },
  { sku: "BOOK-B", category: "BOOK", priceCents: 9_000,
    available: false },
  { sku: "TOOL-A", category: "TOOL", priceCents: 20_000,
    available: true }
];

const availableBooks = catalog.filter(
  product => product.category === "BOOK" && product.available
);

// [{ sku: "BOOK-A", ... }]
```

### 3.1. Kết quả là mảng mới nhưng phần tử được giữ theo tham chiếu

```ts
const selected = catalog.filter(product => product.available);

console.log(selected !== catalog);        // true
console.log(selected[0] === catalog[0]);  // true
```

`filter` **không deep-copy object phần tử**. Nếu phần tử có trường mutable và một alias bên ngoài sửa trường đó, cả hai mảng có thể quan sát thay đổi. `Readonly<Product>` chỉ là ràng buộc static và còn phụ thuộc quyền sở hữu dữ liệu ở runtime.

### 3.2. Khi nào dùng `filter`, khi nào dùng `map`?

- `filter`: quyết định **giữ hay bỏ**, kiểu đầu ra thường vẫn là `T[]`.
- `map`: biến đổi mỗi phần tử thành một `U`, số vị trí được duyệt/đầu ra phụ thuộc hợp đồng map.
- `flatMap`: biến một phần tử thành **0, 1 hoặc nhiều** kết quả và làm phẳng một mức.
- `reduce`: gộp nhiều phần tử vào một kết quả theo accumulator.

```ts
const prices = catalog
  .filter(product => product.available)
  .map(product => product.priceCents);

// [12000, 20000]
```

Việc tách hai bước làm rõ **điều kiện lựa chọn** và **giá trị được tính**.

### 3.3. Callback `filter` có tham số bổ sung

Theo API của array JavaScript, predicate có thể nhận:

```ts
array.filter((value, index, arrayReference) => {
  // ...
  return true;
});
```

Nhưng phụ thuộc vào `index` hoặc `arrayReference` có thể làm kết quả thay đổi khi nguồn bị sắp xếp hoặc tái sử dụng ở một pipeline khác. Với quy tắc nghiệp vụ chỉ phụ thuộc `value`, nên viết predicate theo `value` để dễ tái dùng và kiểm thử.

## 4. `some`, `every`, `find` và `findIndex`: bốn câu hỏi khác nhau

Không phải mọi câu hỏi cần tạo một mảng đã lọc.

| Phương thức | Ý nghĩa | Kết quả | Dừng sớm? |
| --- | --- | --- | --- |
| `some(predicate)` | Có **ít nhất một** phần tử thỏa? | `boolean` | Có, khi gặp `true` |
| `every(predicate)` | **Tất cả** phần tử có thỏa? | `boolean` | Có, khi gặp `false` |
| `find(predicate)` | Phần tử đầu tiên thỏa là gì? | `T \| undefined` | Có, khi tìm được |
| `findIndex(predicate)` | Vị trí phần tử đầu tiên thỏa? | `number`, -1 nếu không có | Có, khi tìm được |
| `filter(predicate)` | Những phần tử thỏa là gì? | `T[]` | Thường duyệt hết nguồn |

```ts
const nums = [2, 4, 7, 10];

const hasOdd = nums.some(n => n % 2 !== 0);      // true
const allPositive = nums.every(n => n > 0);      // true
const firstOdd = nums.find(n => n % 2 !== 0);    // 7
const firstOddIndex = nums.findIndex(n => n % 2 !== 0); // 2
const allOdds = nums.filter(n => n % 2 !== 0);   // [7]
```

### 4.1. Short-circuit là một phần của semantics

`some` dừng khi đã thấy `true`, còn `every` dừng khi đã thấy `false`. Các callback **sau điểm dừng có thể không được gọi**.

Vì thế code sau không nên dùng để đếm số phần tử đã xử lý:

```ts
let seen = 0;

const exists = [10, 20, 30].some(value => {
  seen++;
  return value === 10;
});

// seen có thể chỉ là 1 theo cách duyệt này.
```

Nếu cần kiểm tra đồng thời thu thập đầy đủ lỗi, `every`/`some` dạng dừng sớm **không phải API phù hợp** để vừa kiểm tra vừa ghi danh sách lỗi bằng mutation bên ngoài.

### 4.2. Tập rỗng: `every([])` trả `true`

Về logic:

\[
\forall x \in \varnothing,\ P(x) = true
\]

và:

\[
\exists x \in \varnothing,\ P(x) = false
\]

```ts
console.log([].every(() => false)); // true
console.log([].some(() => true));   // false
console.log([].find(() => true));   // undefined
```

Đây là *vacuous truth* (đúng một cách hiển nhiên do không có phản ví dụ), không phải bug.

Nếu yêu cầu “có ít nhất một dòng và mọi dòng đều hợp lệ”, hãy viết **cả hai điều kiện**:

```ts
function nonEmptyAndAllValid<T>(
  values: readonly T[],
  predicate: (item: T) => boolean
): boolean {
  return values.length > 0 && values.every(predicate);
}
```

### 4.3. `find` trả `undefined` có thể mơ hồ

```ts
const values: Array<number | undefined> = [undefined, 1];

const found = values.find(value => value === undefined);

// found === undefined, dù thực sự có phần tử phù hợp.
```

Khi `undefined` có thể là một giá trị hợp lệ, muốn phân biệt “không tìm được” với “tìm được giá trị undefined”, dùng `findIndex` rồi xét `index !== -1`, hoặc xây một kiểu `Option`/`Result` có nhánh rõ ràng.

## 5. Hợp thành predicate bằng `and`, `or`, `not`

Thay vì lặp lại điều kiện ở nhiều nơi, có thể xây hàm bậc cao trả predicate mới.

```ts
type Predicate<T> = (value: T) => boolean;

function and<T>(
  ...predicates: readonly Predicate<T>[]
): Predicate<T> {
  return value => predicates.every(predicate => predicate(value));
}

function or<T>(
  ...predicates: readonly Predicate<T>[]
): Predicate<T> {
  return value => predicates.some(predicate => predicate(value));
}

function not<T>(predicate: Predicate<T>): Predicate<T> {
  return value => !predicate(value);
}

const positive: Predicate<number> = n => n > 0;
const even: Predicate<number> = n => n % 2 === 0;

const positiveAndEven = and(positive, even);

console.log([3, 4, -2, 6].filter(positiveAndEven)); // [4, 6]
console.log([3, 4, -2, 6].filter(not(even)));       // [3]
```

### 5.1. Luật logic ở mức giá trị

Khi các predicate thuần và luôn trả boolean:

\[
and(p,q)(x)=p(x)\land q(x)
\]

\[
or(p,q)(x)=p(x)\lor q(x)
\]

\[
not(not(p))(x)=p(x)
\]

Và:

\[
and() = true,\qquad or() = false
\]

vì `every` trên danh sách predicate rỗng trả `true` và `some` trả `false`.

### 5.2. Short-circuit vẫn tồn tại bên trong combinator

Trong `and(p,q)`, nếu `p(x)` sai thì `q(x)` có thể không được gọi. Nếu `q` ghi log hoặc phát sự kiện, việc thay thứ tự predicate có thể thay đổi hành vi quan sát. Các luật hoán vị như:

\[
and(p,q)\equiv and(q,p)
\]

chỉ an toàn **theo giá trị** khi predicate không có side effect liên quan tới thứ tự/lượt gọi.

### 5.3. Đặt tên theo miền nghiệp vụ

```ts
const isBook = (p: Product) => p.category === "BOOK";
const isAvailable = (p: Product) => p.available;
const affordable = (limitCents: number) =>
  (p: Product) => p.priceCents <= limitCents;

const sellableBook = and(
  isBook,
  isAvailable,
  affordable(15_000)
);
```

Một predicate có tên `sellableBook` cho người bảo trì biết **ý định**; tổ hợp các bước đơn giản vẫn có thể kiểm tra độc lập. Tuy nhiên cần **validate giá trước** khi dùng điều kiện affordability để dữ liệu lỗi không tự lọt qua như một mặt hàng hợp lệ.

## 6. Một pipeline lọc đúng phải tách validation khỏi selection

Giả sử dữ liệu sản phẩm từ API có giá âm hoặc `NaN`. Nếu chỉ viết:

```ts
const cheap = products.filter(p => p.priceCents <= 15_000);
```

giá `-1` cũng thỏa điều kiện “rẻ hơn 15.000”. Điều này có thể là lỗi nghiệp vụ vì **“giá hợp lệ” và “giá trong ngân sách” là hai quy tắc khác nhau**.

Một pipeline rõ ràng:

```text
Raw input
   ↓ parse / runtime validation
Valid products + validation errors
   ↓ filter theo tiêu chí người dùng
Selected products
   ↓ sort theo comparator hợp lệ
Sorted results
   ↓ format / paginate
Output
```

### 6.1. Không được biến lỗi thành `false` một cách tùy tiện

Nếu một dòng thiếu giá, “không chọn dòng đó” có thể làm giao diện trông bình thường nhưng **lặng lẽ mất thông tin**. Với import dữ liệu, cần báo dòng nào sai. Với bộ lọc hiển thị tạm, có thể quyết định bỏ mục lỗi nhưng vẫn phải **theo hợp đồng**, chứ không nuốt lỗi vô điều kiện.

### 6.2. Thứ tự các bước phải tương ứng yêu cầu

Nếu chỉ cần chọn một vài sản phẩm trong danh sách rất lớn, thường:

```text
validate → filter → sort
```

hợp lý hơn:

```text
validate → sort tất cả → filter
```

vì sort trên ít phần tử hơn có thể giảm chi phí. Nhưng nếu thuật toán dùng ranking/windowing phức tạp hoặc filter phụ thuộc vị trí trong thứ tự, việc đổi thứ tự **có thể đổi semantics**.

## 7. `sort` nhận comparator: một hàm bậc cao có tác dụng thay đổi mảng

`Array.prototype.sort` nhận một comparator:

```ts
type Comparator<T> = (left: T, right: T) => number;
```

Quy ước:

- Kết quả **âm**: `left` đứng trước `right`.
- Kết quả **dương**: `left` đứng sau `right`.
- Kết quả **bằng 0**: coi hai phần tử bằng nhau **đối với thứ tự so sánh**.

Ví dụ sắp xếp số:

```ts
const nums = [20, 3, 100];

nums.sort((a, b) => a - b);

console.log(nums); // [3, 20, 100]
```

### 7.1. Không có comparator, số có thể bị sắp theo chuỗi

```ts
const nums = [20, 3, 100];

nums.sort();

console.log(nums); // [100, 20, 3]
```

Với array số, comparator mặc định so theo **chuỗi**, nên thứ tự này thường không phải thứ tự số học mong muốn.

### 7.2. `sort` sửa array nhận lời gọi

```ts
const input = [9, 2, 7];
const alias = input;

const sorted = input.sort((a, b) => a - b);

console.log(alias);          // [2, 7, 9]
console.log(sorted === input); // true
```

Nếu `input` là state dùng chung hoặc thuộc caller, `sort` là một **tác dụng phụ qua alias**.

### 7.3. Sắp xếp theo phong cách giá trị

```ts
function sortedCopy<T>(
  values: readonly T[],
  compare: Comparator<T>
): T[] {
  const copy = [...values];
  copy.sort(compare);
  return copy;
}

const input = [9, 2, 7];
const output = sortedCopy(input, (a, b) => a - b);

// input  = [9, 2, 7]
// output = [2, 7, 9]
```

Ở đây mutation của `sort` chỉ xảy ra trên **mảng mới riêng tư**. Với comparator thuần và phần tử ổn định, đây là hiện thực hợp lý cho phép biến đổi có semantics thuần theo giá trị.

### 7.4. `toSorted` khi môi trường hỗ trợ

JavaScript hiện đại có `toSorted`, trả mảng mới thay vì sửa input:

```ts
const result = [9, 2, 7].toSorted((a, b) => a - b);
```

Cần kiểm tra **runtime**, `target/lib` TypeScript và yêu cầu tương thích của dự án. Nếu không có, `[...values].sort(compare)` là cách phổ biến.

## 8. Comparator phải tuân theo những quy luật nhất quán

Một comparator không phải hàm tùy ý trả số. Các thuật toán sắp xếp cần nó diễn đạt **quan hệ thứ tự nhất quán**.

Với comparator `cmp(a,b)`:

1. **Tự so:** `cmp(a,a) = 0`.
2. **Phản đối xứng về dấu:** dấu của `cmp(a,b)` đối nghịch dấu của `cmp(b,a)`.
3. **Bắc cầu:** nếu `a` đứng trước `b` và `b` đứng trước `c` thì `a` phải đứng trước `c`.
4. **Nhất quán:** cùng cặp giá trị trong một lần sort nên cho cùng kết quả; không đọc clock/random/mutable global.
5. **Nhóm bằng nhau:** việc trả `0` cho nhiều mục phải có nghĩa rõ ràng, đặc biệt với tiêu chí phụ.

### 8.1. Comparator số rõ dấu

```ts
function compareNumbers(a: number, b: number): number {
  return a < b ? -1 : a > b ? 1 : 0;
}
```

Cách này tránh phụ thuộc trực tiếp vào phép trừ trên các miền số rất lớn, nhưng **chỉ hợp lệ như quan hệ thứ tự thông thường khi dữ liệu được validate là số hữu hạn, không `NaN`**.

Với `NaN`:

```ts
console.log(NaN < 10); // false
console.log(NaN > 10); // false
```

Hàm trên trả `0` như thể `NaN` bằng `10`, một cách xử lý không phù hợp nếu cần thứ tự tổng quát. Hãy **từ chối dữ liệu không hợp lệ** hoặc định nghĩa rõ một comparator có chính sách đặt `NaN` ở đầu/cuối.

### 8.2. Không dùng comparator trả boolean

```ts
// Sai hợp đồng: trả boolean thay vì số âm/0/dương.
const badCompare = (a: number, b: number) => a > b;
```

JavaScript có thể ép `true` thành `1` và `false` thành `0` trong các ngữ cảnh không có kiểm tra kiểu nghiêm, làm mất trường hợp âm và vi phạm đối xứng. TypeScript với kiểu `Comparator<number>` giúp bắt lỗi này ngay từ lúc biên dịch.

### 8.3. Comparator dựa vào nguồn trạng thái ẩn

```ts
let ascending = true;

const unstable = (a: number, b: number) =>
  ascending ? a - b : b - a;
```

Nếu `ascending` thay đổi trong lúc `sort` đang gọi comparator, cùng cặp `a,b` có thể cho kết quả khác. Hãy chụp lựa chọn **trước** khi sắp xếp:

```ts
function numericComparator(
  ascending: boolean
): Comparator<number> {
  return ascending
    ? (a, b) => compareNumbers(a, b)
    : (a, b) => compareNumbers(b, a);
}
```

Trạng thái chọn thứ tự được truyền tường minh khi tạo comparator.

### 8.4. Test comparator theo bộ ba

Với tập mẫu `[1,2,3,4]`, có thể kiểm tra tất cả bộ ba:

```ts
for (const a of values) {
  for (const b of values) {
    for (const c of values) {
      if (cmp(a, b) <= 0 && cmp(b, c) <= 0) {
        check(cmp(a, c) <= 0, "Comparator không bắc cầu");
      }
    }
  }
}
```

Đây là **bài kiểm tra minh họa**, không chứng minh comparator đúng cho mọi giá trị trong miền vô hạn.

## 9. Sắp xếp nhiều khóa: comparator composition và tie-break

Giả sử muốn sắp xếp sản phẩm theo:

1. Giá tăng dần.
2. Nếu cùng giá, SKU tăng dần.

Hai comparator:

```ts
type Comparator<T> = (left: T, right: T) => number;

const byPrice: Comparator<Product> = (a, b) =>
  a.priceCents < b.priceCents ? -1 :
  a.priceCents > b.priceCents ? 1 : 0;

const bySku: Comparator<Product> = (a, b) =>
  a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0;

function thenBy<T>(
  first: Comparator<T>,
  second: Comparator<T>
): Comparator<T> {
  return (a, b) => {
    const primary = first(a, b);
    return primary !== 0 ? primary : second(a, b);
  };
}

const byPriceThenSku = thenBy(byPrice, bySku);
```

`thenBy` là một hàm bậc cao: **nhận hai comparator và trả comparator mới**.

### 9.1. Tại sao cần tie-break?

Nếu hai sản phẩm cùng giá, `byPrice` trả `0`. Theo chuẩn JavaScript, `Array.prototype.sort` được yêu cầu **ổn định (stable)** từ ECMAScript 2019: các phần tử bằng nhau theo comparator giữ thứ tự tương đối ban đầu.

Điều đó không đồng nghĩa kết quả độc lập thứ tự input. Nếu cần thứ tự hiển thị cố định giữa hai input có cùng tập sản phẩm nhưng khác cách sắp xếp ban đầu, thêm khóa phụ như SKU.

### 9.2. Comparator chuỗi và locale

Ví dụ `a.sku < b.sku` sắp theo thứ tự so sánh chuỗi mặc định của JavaScript (dựa trên đơn vị UTF-16). Nếu cần thứ tự ngôn ngữ tự nhiên cho tên tiếng Việt, dùng `Intl.Collator` với locale và options rõ:

```ts
const collator = new Intl.Collator("vi", {
  sensitivity: "base",
  numeric: true
});

const byVietnameseName: Comparator<{ name: string }> =
  (a, b) => collator.compare(a.name, b.name);
```

Việc so sánh phụ thuộc locale/ICU; cần thống nhất môi trường nếu yêu cầu kết quả sắp xếp giữa các deployment phải giống hệt. Không dùng locale-dependent ordering làm khóa lưu trữ duy nhất nếu hệ thống cần một canonical order khác.

### 9.3. Hợp thành comparator không tự sửa input

`thenBy` không duyệt dữ liệu, chỉ tạo comparator. Phép `sort` hoặc `sortedCopy` mới thực hiện việc so sánh các phần tử. Tách **định nghĩa thứ tự** khỏi **thao tác sắp xếp** giúp test comparator mà không phải tạo một danh sách lớn.

## 10. Lọc rồi sắp xếp: ví dụ hoàn chỉnh ở mức miền

Một use case thương mại:

> Hiển thị sách đang bán, giá không quá 15.000 cent, sắp theo giá rồi SKU.

```ts
type Product = Readonly<{
  sku: string;
  category: "BOOK" | "TOOL";
  priceCents: number;
  available: boolean;
}>;

function catalogForDisplay(
  products: readonly Product[],
  maxPriceCents: number
): Product[] {
  const eligible = products.filter(product =>
    product.category === "BOOK"
    && product.available
    && product.priceCents <= maxPriceCents
  );

  // eligible là mảng mới, nên sort chỉ sửa builder cục bộ.
  eligible.sort((a, b) =>
    a.priceCents < b.priceCents ? -1 :
    a.priceCents > b.priceCents ? 1 :
    a.sku < b.sku ? -1 :
    a.sku > b.sku ? 1 : 0
  );

  return eligible;
}
```

### 10.1. Vì sao `eligible.sort` có thể chấp nhận?

`filter` tạo mảng mới riêng cho lời gọi. Không có tham chiếu bên ngoài đến mảng `eligible` trước khi hàm trả về, nên phép sort là **mutation cục bộ có kiểm soát**. Điều này khác với `products.sort` trên mảng của caller.

### 10.2. Điều kiện cần để coi phép biến đổi thuần

- `products` và object phần tử không bị callback sửa.
- `maxPriceCents` là input, không lấy từ một mutable singleton ẩn.
- Dữ liệu đã qua validation số/shape phù hợp.
- Comparator ổn định, không ghi log/cập nhật trạng thái ngoài.
- Không leak tham chiếu đến mảng `eligible` trong lúc đang xây.
- Equality của kết quả được xét theo **giá trị phù hợp với contract**, không đòi mọi lần gọi trả cùng array reference.

### 10.3. Khi nào nên tách helper?

Nếu filter có nhiều luật độc lập hoặc comparator được dùng ở nhiều màn hình, tách `isEligibleBook` và `byPriceThenSku` giúp test riêng. Nếu đó chỉ là đoạn ngắn một lần, đặt tất cả trong một hàm có tên rõ cũng có thể bảo trì tốt.

## 11. Kiểm tra điều kiện: từ boolean đơn giản tới validation có nghĩa

Một predicate thường trả `boolean`:

```ts
const hasPositiveQuantity = (
  line: { quantity: number }
): boolean => line.quantity > 0;
```

Nhưng với form nhập liệu, `false` chưa giải thích **vì sao sai**. Cần phân biệt:

- **Selection:** có chọn mục này để hiển thị không?
- **Validation:** dữ liệu này có đáp ứng hợp đồng không, nếu không thì lỗi nào?
- **Authorization:** người dùng có quyền thực hiện hành động không?
- **Consistency check:** nhiều trường liên quan có thỏa invariant không?

Dùng cùng kiểu predicate cho mọi việc có thể làm mất thông tin lỗi.

### 11.1. Kiểm tra tất cả bằng `every`

```ts
const allPositive = lines.every(
  line => line.quantity > 0
);
```

Cách này hiệu quả nếu chỉ cần **câu trả lời boolean** và không cần biết từng dòng sai.

### 11.2. Tìm lỗi đầu tiên bằng `find`

```ts
const firstInvalid = lines.find(
  line => line.quantity <= 0
);

if (firstInvalid !== undefined) {
  // Có thể báo thông tin của dòng sai.
}
```

Nếu giá trị phần tử có thể là `undefined`, dùng `findIndex` hoặc một kiểu kết quả không mơ hồ.

### 11.3. Tổng hợp tất cả lỗi cần một phép duyệt khác

Để hiển thị **mọi lỗi** của nhiều trường, có thể dùng `flatMap`:

```ts
type Issue = Readonly<{
  code: "INVALID_PRICE" | "INVALID_QUANTITY";
  index: number;
}>;

function issuesOfLine(
  line: { priceCents: number; quantity: number },
  index: number
): Issue[] {
  const issues: Issue[] = [];

  if (!Number.isSafeInteger(line.priceCents)
      || line.priceCents < 0) {
    issues.push({ code: "INVALID_PRICE", index });
  }

  if (!Number.isSafeInteger(line.quantity)
      || line.quantity <= 0) {
    issues.push({ code: "INVALID_QUANTITY", index });
  }

  return issues;
}

const issues = lines.flatMap(issuesOfLine);
```

Ở đây mutation xảy ra trên **mảng `issues` local của mỗi lời gọi**. Nó chỉ tạo dữ liệu lỗi, không ghi vào trạng thái ngoài.

## 12. Hai chiến lược validation: fail-fast và accumulate

Tùy use case, chúng ta nên dừng ở lỗi đầu tiên hoặc thu thập tất cả lỗi.

### 12.1. Fail-fast

```text
validate A ── lỗi ──> dừng
           └─ đúng ──> validate B ── lỗi ──> dừng
                                   └─ đúng ──> tiếp tục
```

Hữu ích khi:

- Các bước phụ thuộc kết quả trước.
- Không thể tiếp tục kiểm tra an toàn khi dữ liệu không hợp lệ.
- Một lỗi là đủ để từ chối yêu cầu.
- Hành động cần short-circuit để tiết kiệm chi phí.

### 12.2. Accumulate

```text
validate A ──> issues A
validate B ──> issues B
validate C ──> issues C
                  ↓
            concat issues
```

Hữu ích khi:

- Form cần hiển thị mọi trường sai trong một lần.
- Import CSV cần báo nhiều dòng lỗi.
- Các kiểm tra độc lập, không cần bước trước thành công.

### 12.3. Không tự tích lũy lỗi phụ thuộc khi input chưa đủ an toàn

Nếu parse giá trị ngày thất bại, không nên cứ gọi hàm tính khoảng thời gian trên giá trị không tồn tại. Hãy chia rõ:

- Tầng parse/shape validation có thể **tích lũy lỗi độc lập**.
- Tầng tính nghiệp vụ phụ thuộc giá trị đã được validate có thể **fail-fast** khi một tiền điều kiện chưa đạt.

### 12.4. Ví dụ chọn chiến lược

| Tình huống | Cách thường hợp lý | Lý do |
| --- | --- | --- |
| Form đăng ký, nhiều trường độc lập | Accumulate | Người dùng sửa một lượt |
| Parse JSON phải có dạng object | Fail-fast ban đầu | Không thể đọc field khi shape sai |
| Pipeline thanh toán nhiều bước phụ thuộc | Fail-fast/Result | Không tính trên dữ liệu chưa hợp lệ |
| Import 10.000 dòng độc lập | Accumulate theo dòng | Báo cáo lỗi đầy đủ |
| Kiểm tra có quyền để hiển thị nút | Boolean predicate | Chỉ cần yes/no ở view; backend vẫn cần auth |
| Kiểm tra một danh sách rỗng có hợp lệ không | Tường minh về yêu cầu nonempty | `every([])` có thể đánh lừa |

## 13. Kiểm tra runtime khác với kiểm tra kiểu tĩnh

Trong TypeScript, một chữ ký:

```ts
function process(product: Product): number {
  return product.priceCents;
}
```

không chứng minh dữ liệu lấy từ JSON/HTTP **thực sự** có kiểu `Product` ở runtime. Type annotation biến mất khi biên dịch sang JavaScript.

### 13.1. Type guard là một predicate có ý nghĩa kiểu

```ts
function isString(value: unknown): value is string {
  return typeof value === "string";
}

const values: readonly (string | number)[] = [
  "A", 10, "B", 20
];

const names: string[] = values.filter(
  (value): value is string => typeof value === "string"
);

// names = ["A", "B"]
```

Kiểu trả về `value is string` cho phép TypeScript **thu hẹp kiểu** sau `filter`. Nhưng type guard có thể bị viết sai; compiler tin lời khai của nó chứ không tự kiểm chứng logic.

### 13.2. Decode `unknown` trước khi dùng logic miền

```ts
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}
```

Sau đó kiểm tra từng trường. Không nên chuyển `JSON.parse(raw) as Product` rồi xem như đã validate. Ép kiểu có thể che dữ liệu thiếu field, `NaN` hoặc giá âm.

### 13.3. Type guard cũng có thể có side effect

```ts
let calls = 0;

function questionableGuard(
  value: unknown
): value is string {
  calls++;
  return typeof value === "string";
}
```

Hàm thỏa chữ ký type guard nhưng ghi biến ngoài. **Hình dạng kiểu** và **tính thuần** là hai vấn đề riêng.

## 14. Kết quả có lỗi dưới dạng dữ liệu: `Result<T,E>`

Một phép tính có thể thất bại theo **nguyên nhân dự kiến**. Thay vì trả `null` hay ném exception cho mọi lỗi, có thể biểu diễn:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function success<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function failure<E>(error: E): Result<never, E> {
  return { ok: false, error };
}
```

Ví dụ parse số lượng:

```ts
function parseQuantity(
  value: number
): Result<number, "INVALID_QUANTITY"> {
  if (!Number.isSafeInteger(value) || value <= 0) {
    return failure("INVALID_QUANTITY");
  }

  return success(value);
}
```

Ở TypeScript, `Result` là **discriminated union**. Khi kiểm tra `result.ok`, compiler có thể narrow thành nhánh có `value` hoặc `error`.

### 14.1. `Result` làm lỗi tường minh

```ts
const quantity = parseQuantity(0);

if (!quantity.ok) {
  console.log(quantity.error); // "INVALID_QUANTITY"
}
```

Lưu ý log này là hiệu ứng ở **lớp trình diễn/thực thi**, không nằm trong phép tính `parseQuantity`.

### 14.2. `Result` khác `Option`

- `Option<T>`/`Maybe<T>` diễn đạt **có hoặc không có giá trị**, không nhất thiết chứa nguyên nhân lỗi.
- `Result<T,E>`/`Either<E,T>` diễn đạt **thành công hoặc thất bại có dữ liệu lỗi**.

Dùng `Option` cho tìm kiếm không thấy mục nếu “không có” là trường hợp bình thường. Dùng `Result` khi caller cần biết **loại lỗi và cách khắc phục**.

### 14.3. Error type nên mang thông tin hành động được

```ts
type QuantityError = Readonly<{
  code: "INVALID_QUANTITY";
  field: "quantity";
  supplied: number;
}>;
```

Với dữ liệu nhạy cảm, không luôn giữ `supplied` trong lỗi/log. Cần chọn lượng thông tin phù hợp với yêu cầu bảo mật và API.

## 15. `mapResult`: biến đổi nhánh thành công, giữ nguyên lỗi

Hàm bậc cao:

\[
mapResult : (Result<A,E>,\ A\rightarrow B)\rightarrow Result<B,E>
\]

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  return result.ok
    ? success(transform(result.value))
    : result;
}
```

Ví dụ:

```ts
const quantity: Result<number, string> = success(3);

const label = mapResult(
  quantity,
  value => "Số lượng: " + value
);

// Success("Số lượng: 3")
```

Khi đầu vào là `Failure`, `transform` **không được gọi**. Điều này giống short-circuit của một phép tính có kênh lỗi.

### 15.1. Không nhầm với `Array.map`

- `Array.map` biến đổi **mỗi phần tử** của collection.
- `mapResult` chỉ biến đổi **giá trị thành công**, không chạm dữ liệu lỗi.

Cả hai minh họa ý tưởng **Functor**: giữ cấu trúc/ngữ cảnh và ánh xạ giá trị ở vị trí phù hợp.

### 15.2. Một số luật cần hiểu theo giá trị

Với hàm thuần `f` và `g`:

\[
mapResult(r,\ identity) \equiv r
\]

\[
mapResult(mapResult(r,f),g)
\equiv mapResult(r,g\circ f)
\]

Ký hiệu `≡` là **tương đương về giá trị/nhánh lỗi theo hợp đồng**, không buộc hai biểu thức trả cùng object reference. Nếu callback ghi log, ném lỗi hoặc đọc state ẩn, các luật quan sát toàn chương trình cần được xét lại.

## 16. `flatMapResult`: hợp thành phép tính có thể thất bại

Nếu callback trả **một Result khác**, dùng `mapResult` thông thường sẽ tạo ngữ cảnh lồng:

```text
Result<A,E>
  --mapResult(A -> Result<B,E>)-->
Result<Result<B,E>,E>
```

Ta thường muốn kết quả phẳng:

```text
Result<A,E>
  --flatMapResult(A -> Result<B,E>)-->
Result<B,E>
```

Cài đặt:

```ts
function flatMapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => Result<B, E>
): Result<B, E> {
  return result.ok
    ? transform(result.value)
    : result;
}
```

Ví dụ luồng tính tiền:

```ts
function validatedPrice(
  cents: number
): Result<number, string> {
  return Number.isSafeInteger(cents) && cents >= 0
    ? success(cents)
    : failure("INVALID_PRICE");
}

function discountedPrice(
  cents: number,
  percent: number
): Result<number, string> {
  if (!Number.isSafeInteger(cents) || cents < 0
      || !Number.isInteger(percent)
      || percent < 0 || percent > 100) {
    return failure("INVALID_INPUT");
  }

  const scaled = cents * percent;

  if (!Number.isSafeInteger(scaled)) {
    return failure("OVERFLOW");
  }

  const reduction = Math.floor(scaled / 100);
  return success(cents - reduction);
}

const checked: Result<number, string> = validatedPrice(12_000);

const finalPrice = flatMapResult(
  checked,
  cents => discountedPrice(cents, 10)
);

// Success(10800)
```

### 16.1. Cơ chế fail-fast

Nếu `validatedPrice` trả `Failure("INVALID_PRICE")`, `discountedPrice` không chạy. Lỗi được **lan truyền tường minh**, tránh tiếp tục tính trên dữ liệu không hợp lệ.

### 16.2. Liên hệ Monad

`flatMap`/`bind` là cơ chế hợp thành phép tính **trả về cùng loại ngữ cảnh**, trong bài này là `Result<_,E>` với kiểu lỗi cố định `E`. Các quy luật Monad như left identity, right identity và associativity giúp suy luận về thứ tự hợp thành **khi callback thuần** và kết quả được so theo giá trị.

Người mới không cần triển khai một hệ thống typeclass tổng quát để tận dụng quy tắc đơn giản: *“Thành công thì chạy bước tiếp, lỗi thì giữ lỗi.”*

### 16.3. Không ép mọi phép kiểm tra vào `flatMap`

Với hai nhánh validation rất ngắn, viết `if (!result.ok) return result` có thể dễ đọc và debug hơn cho nhóm hiện tại. Dùng combinator khi nó **giảm lặp có ý nghĩa** và hợp đồng của nó quen thuộc.

## 17. `mapError` và phục hồi lỗi: xử lý kênh thất bại có trách nhiệm

Một Result có hai kênh: **value** và **error**. `mapResult` biến đổi value; `mapError` biến đổi lỗi.

```ts
function mapError<A, E, F>(
  result: Result<A, E>,
  transformError: (error: E) => F
): Result<A, F> {
  return result.ok
    ? result
    : failure(transformError(result.error));
}
```

Ví dụ:

```ts
type DomainError =
  | Readonly<{ code: "INVALID_PRICE" }>
  | Readonly<{ code: "OVERFLOW" }>;

function toDomainError(message: string): DomainError {
  return message === "OVERFLOW"
    ? { code: "OVERFLOW" }
    : { code: "INVALID_PRICE" };
}

const checked: Result<number, string> =
  failure("INVALID_PRICE");

const domainResult = mapError(
  checked,
  toDomainError
);
```

### 17.1. Không biến tất cả lỗi thành một mã chung

```ts
mapError(result, () => ({ code: "UNKNOWN" }));
```

có thể che nguyên nhân thực. Việc làm mờ lỗi có thể cần ở **API boundary để bảo vệ thông tin nội bộ**, nhưng hệ thống vẫn nên giữ correlation ID/log bảo mật phù hợp để điều tra.

### 17.2. Recovery là quyết định nghiệp vụ

Hàm phục hồi có dạng:

\[
recover : (Result<T,E>,\ E\rightarrow Result<T,F>)
\rightarrow Result<T,F>
\]

```ts
function recover<A, E, F>(
  result: Result<A, E>,
  handler: (error: E) => Result<A, F>
): Result<A, F> {
  return result.ok ? result : handler(result.error);
}
```

Nếu không có sản phẩm giá hợp lệ, có thể **trả lỗi** chứ không tự đưa giá về 0. Dùng default cần một hợp đồng rõ:

```text
“Không có mã giảm giá” → có thể áp dụng giảm 0%
“Giá sản phẩm âm” → không được âm thầm thành giá 0
“Mất kết nối kho giá” → không được giả định giá gần nhất còn đúng
```

### 17.3. Lỗi dự kiến khác exception lập trình/hạ tầng

`Result` thường biểu diễn **lỗi thuộc miền dự kiến**. Không nên catch mọi exception và gắn nhãn “INVALID_USER_INPUT”; điều đó có thể che bug, lỗi hạ tầng, cancellation hoặc resource exhaustion.

## 18. Ngoại lệ, parsing và biên giới giữa đồng bộ/bất đồng bộ

Đôi khi API như `JSON.parse` **ném exception** khi input sai dạng. Có thể biến lỗi parse dự kiến thành Result ở boundary:

```ts
function tryCatch<T, E>(
  action: () => T,
  onError: (error: unknown) => E
): Result<T, E> {
  try {
    return success(action());
  } catch (error: unknown) {
    return failure(onError(error));
  }
}

function parseJson(text: string): Result<unknown, string> {
  return tryCatch<unknown, string>(
    () => JSON.parse(text) as unknown,
    () => "INVALID_JSON"
  );
}
```

### 18.1. Cẩn thận với phạm vi catch

`tryCatch` ở trên catch **bất kỳ** exception đồng bộ nào của `action`; vì vậy nên dùng cho thao tác có hợp đồng ném lỗi rõ, như parse JSON, chứ không phải bọc toàn service rồi tự tuyên bố mọi lỗi là dữ liệu người dùng sai.

### 18.2. `tryCatch` không bắt Promise rejection

```ts
const wrong = tryCatch(
  () => fetch("/products"), // Trả Promise, chưa await.
  () => "NETWORK_FAILED"
);
```

Đối với `Promise`, lỗi bất đồng bộ thường xuất hiện sau khi action đã trả. Cần một hàm `async` có `await` và chính sách retry/cancellation cụ thể, hoặc dùng abstractions như `TaskEither` nếu nhóm đã có thư viện.

### 18.3. Error boundary của UI không thay thế validation

Một error boundary có thể ngăn giao diện sập nhưng không nên dùng để thay các quy tắc validate giá, số lượng hoặc quyền truy cập. **Khả năng chịu lỗi của hệ thống và tính đúng của dữ liệu nghiệp vụ** là hai vấn đề khác nhau.

## 19. Phân tách dữ liệu hợp lệ và lỗi: không đánh đồng “bị loại” với “bị sai”

Giả sử import 1.000 dòng sản phẩm. Có ba trạng thái khác nhau:

- Dòng **hợp lệ và được chọn** bởi bộ lọc.
- Dòng **hợp lệ nhưng không được chọn** (chẳng hạn hết hàng).
- Dòng **không hợp lệ** vì thiếu SKU hoặc có giá âm.

Nếu dùng một predicate tổng hợp:

```ts
const output = rows.filter(
  row => row.priceCents >= 0 && row.available
);
```

dòng bị loại có thể vì **không có hàng**, hoặc vì **dữ liệu lỗi**; không còn thông tin để phân biệt.

### 19.1. Pipeline có hai ngăn kết quả

```ts
type ValidationIssue = Readonly<{
  code: "INVALID_PRICE" | "INVALID_SKU";
  index: number;
}>;

type Validated<T> = Readonly<{
  valid: readonly T[];
  issues: readonly ValidationIssue[];
}>;
```

Khi validate từng dòng, nếu thành công thì đẩy vào `valid`; nếu thất bại thì thêm lỗi vào `issues`. Sau đó mới filter/sort `valid`.

### 19.2. Có thể dùng `reduce`/`fold` để phân vùng

```ts
function partitionResults<T, E>(
  outcomes: readonly Result<T, E>[]
): Readonly<{ values: readonly T[]; errors: readonly E[] }> {
  const values: T[] = [];
  const errors: E[] = [];

  for (const result of outcomes) {
    if (result.ok) values.push(result.value);
    else errors.push(result.error);
  }

  return { values, errors };
}
```

Dù cài bằng vòng lặp và mutable builder local, hàm **không sửa input** hay state ngoài nếu các giá trị đầu vào ổn định. Có thể thay bằng `reduce` nhưng không bắt buộc; đây là ví dụ vì sao functional style là **ngữ nghĩa và ranh giới hiệu ứng**, không chỉ cú pháp.

### 19.3. Khi nào fail-fast vẫn tốt?

Nếu một transaction cần **mọi** dòng hợp lệ mới được commit, có thể tổng hợp lỗi để hiển thị nhưng kết quả nghiệp vụ cuối vẫn là **từ chối toàn bộ** nếu issues không rỗng. “Tích lũy được lỗi” không đồng nghĩa “cho phép xử lý phần thành công”.

## 20. Callback `async` trong lọc và sắp xếp: một bẫy quan trọng

`filter`, `some`, `every`, `find` và `sort` của array JavaScript nhận callback **đồng bộ** theo hợp đồng thông thường. Trả `Promise<boolean>` không làm chúng tự `await`.

### 20.1. Sai: `filter(async predicate)`

```ts
async function isEligibleFromServer(
  id: string
): Promise<boolean> {
  // Giả định gọi API ngoài.
  return id.length > 0;
}

const ids = ["A", "", "B"];

const wrong = ids.filter(async id =>
  await isEligibleFromServer(id)
);
```

Callback trả **Promise**, là object truthy. `filter` không đợi Promise hoàn thành để nhận boolean; kết quả có thể giữ cả các mục sai. TypeScript có thể không tự bắt mọi trường hợp này, vì callback trả một giá trị được dùng theo truthiness.

### 20.2. Đúng: giải quyết Promise trước rồi lọc

```ts
async function filterAsync<T>(
  values: readonly T[],
  predicate: (value: T) => Promise<boolean>
): Promise<T[]> {
  const decisions = await Promise.all(values.map(predicate));

  return values.filter((_, index) => decisions[index]);
}

const chosen = await filterAsync(
  ids,
  isEligibleFromServer
);

// ["A", "B"]
```

`Promise.all` trả decisions theo **thứ tự input**, dù các lời gọi hoàn tất ở thứ tự khác.

### 20.3. Nhưng `Promise.all` không phải lời giải cho mọi workload

- Nó có thể khởi chạy **rất nhiều yêu cầu đồng thời**, gây quá tải provider.
- Một Promise rejection làm `Promise.all` reject; các tác vụ đã khởi chạy không tự bị hủy.
- Muốn giới hạn concurrency cần semaphore, worker pool hoặc thư viện phù hợp.
- Nếu cần **thu mọi lỗi**, xem `Promise.allSettled` và policy phân loại lỗi.
- Các callback I/O **không thuần**; cần retry/idempotency/log ở ranh giới hiệu ứng.

### 20.4. `sort(async comparator)` cũng sai

`sort` cần comparator trả **number ngay lập tức**. Một `Promise<number>` không có nghĩa thứ tự với engine sort. Nếu thứ tự phụ thuộc dữ liệu cần fetch, hãy **fetch/cache các khóa sắp xếp trước**, rồi sort đồng bộ trên snapshot có giá trị ổn định.

## 21. Tác dụng phụ, short-circuit, lazy evaluation và khả năng hợp thành

Một pipeline đồng bộ có thể rất gọn:

```ts
const result = products
  .filter(isAvailable)
  .map(toDisplayProduct)
  .sort(compareDisplayProducts);
```

Nhưng cần hiểu sự khác nhau giữa **mã khai báo** và **thực thi**:

- Array `filter`/`map` thường chạy **eager**, ngay lúc được gọi.
- `sort` làm thay đổi array nhận lời gọi.
- `some`/`every`/`find` dừng sớm theo semantics.
- Iterator/generator/stream lazy có thể trì hoãn callback đến lúc consumer kéo dữ liệu.
- Promise/Task có thời điểm thực thi riêng; không suy ra từ tên `map` rằng callback đồng bộ.

### 21.1. Side effect trong predicate gây phụ thuộc thứ tự

```ts
const audit: string[] = [];

const selected = products.filter(product => {
  audit.push(product.sku);
  return product.available;
});
```

Nếu một lần refactor chuyển sang lazy sequence hoặc dùng short-circuit ở bước trước, số lần `audit.push` có thể thay đổi. Hệ quả là code **phụ thuộc thứ tự gọi callback** chứ không còn chỉ phụ thuộc nội dung input.

### 21.2. Callback có quyền truy cập object mutable

Ngay cả khi array được khai báo `readonly Product[]`, nếu phần tử chứa một `tags: string[]`, callback có thể mutate qua alias khác. Cần **deep immutability/ownership** tương ứng với hợp đồng, không chỉ type wrapper.

### 21.3. Referential transparency dùng quan hệ bằng nhau theo giá trị

Với callback thuần, một số phép biến đổi có thể được hợp thành hoặc thay bằng phiên bản tương đương **về kết quả**. Nhưng JavaScript cho phép so reference identity `===` và quan sát allocation, nên không được nói mọi cách dựng array mới có **cùng tham chiếu**.

### 21.4. Đừng đem I/O vào comparator

Comparator có thể được gọi nhiều lần và theo thứ tự phụ thuộc implementation. Gửi request, ghi database hoặc thay đổi cache khi so sánh có thể gây lỗi và phá luật comparator. Hãy xây **khóa so sánh thuần từ snapshot** trước khi sort.

## 22. Hiệu năng và các đánh đổi khi dùng nhiều hàm bậc cao

Một phép lọc trên `n` phần tử thường có thời gian O(n), một phép tìm cũng có O(n) worst-case, còn sắp xếp tổng quát thường O(n log n) với comparator phù hợp; chi tiết engine có thể khác.

| Tác vụ | Tính chất chi phí | Rủi ro cần xét |
| --- | --- | --- |
| `filter` | Duyệt O(n), tạo mảng kết quả | Allocation, shallow sharing |
| `some`/`every` | Dừng sớm hoặc O(n) | Callback sau điểm dừng không chạy |
| `find` | O(n) worst-case | Không tìm thấy vs `undefined` |
| `map` | Duyệt O(n), tạo mảng | Callback có hiệu ứng, overhead |
| `sort` | Thường O(n log n) | Sửa input, comparator có thể tốn kém |
| `filter().map().sort()` | Nhiều lượt duyệt và cấp phát | Pipeline rõ nhưng có intermediate arrays |
| `reduce` | O(n) nếu callback O(1) | Accumulator, associativity, lỗi |
| `Promise.all(map(async))` | Phụ thuộc I/O và concurrency | Quá tải, rejection, cancellation |

### 22.1. Không lấy Big-O làm số đo tuyệt đối

Với 10 phần tử, một vòng `for` có thể đơn giản hơn pipeline nhiều hàm, nhưng không thể kết luận luôn nhanh hơn trên mọi JIT/runtime. Với dữ liệu lớn, chi phí cấp phát mảng trung gian, comparator và memory locality có thể đáng kể.

### 22.2. Tránh thuật toán bậc hai do HOF lồng

```ts
const result = items.filter(item =>
  allowedIds.some(id => id === item.id)
);
```

Nếu có `n` items và `m` allowed IDs, chi phí có thể O(nm). Với tập ID lớn, tạo `Set` ở bước chuẩn bị rồi lookup thường có hiệu năng tốt hơn trong điều kiện hash thuận lợi:

```ts
const allowed = new Set(allowedIds);

const result = items.filter(item =>
  allowed.has(item.id)
);
```

Đánh đổi: cần cấp phát `Set` và xác định semantics equality của key. Đừng tối ưu khi input quá nhỏ và không có vấn đề thực.

### 22.3. Hạn chế comparator đắt

Nếu comparator mỗi lần tính toán một phép xử lý văn bản, parse ngày hoặc đọc object lồng, số lần gọi có thể nhiều. Có thể **decorate–sort–undecorate**: tính khóa một lần, sort theo khóa, rồi lấy lại giá trị. Tuy nhiên cần phân tích memory và tie-breaking.

### 22.4. Validate trước benchmark

Không so một phiên bản bỏ validation với phiên bản có đầy đủ kiểm tra lỗi. Hai giải pháp chỉ so hiệu năng được khi **cùng hợp đồng, cùng input và cùng phạm vi công việc**.

### 22.5. Đo với mục tiêu thật

Microbenchmark một phép `filter` không thay thế p95 latency của API khi DB/network chiếm phần lớn thời gian. Với sản phẩm thật cần xem throughput, allocation/GC, CPU và tải đồng thời, đồng thời giữ unit/integration tests về tính đúng.

## 23. Chương trình TypeScript hoàn chỉnh: lọc, sắp xếp, kiểm tra và xử lý lỗi

Ví dụ này gom các khái niệm vào một tình huống cụ thể:

- Catalog chứa sản phẩm hợp lệ và một vài dòng lỗi.
- Validate **tất cả các lỗi độc lập trên mỗi dòng**.
- Phân vùng thành sản phẩm hợp lệ và danh sách issues.
- Lọc sách đang bán trong ngân sách.
- Sắp theo giá tăng, nếu bằng thì SKU tăng.
- Dùng `some`/`every` để kiểm tra catalog.
- Dùng `Result`, `flatMapResult`, `mapResult` và `mapError` cho phép tính có thể thất bại.
- Decode JSON ở boundary bằng `unknown` và kiểm tra runtime.
- Kiểm tra rằng input không bị sắp xếp hoặc mutate bởi pipeline.

Lưu toàn bộ vào `HigherOrderCatalogDemo.ts`. Dùng TypeScript với `strict: true`, `target`/`lib` ES2020 hoặc mới hơn. Không yêu cầu dependency ngoài:

```ts
type Category = "BOOK" | "TOOL";

type Product = Readonly<{
  sku: string;
  category: Category;
  priceCents: number;
  available: boolean;
  score: number;
}>;

type IssueCode =
  | "SKU_REQUIRED"
  | "INVALID_PRICE"
  | "INVALID_SCORE";

type ValidationIssue = Readonly<{
  code: IssueCode;
  index: number;
  sku: string;
}>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function success<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function failure<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  return result.ok
    ? success(transform(result.value))
    : result;
}

function flatMapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => Result<B, E>
): Result<B, E> {
  return result.ok
    ? transform(result.value)
    : result;
}

function mapError<A, E, F>(
  result: Result<A, E>,
  transform: (error: E) => F
): Result<A, F> {
  return result.ok
    ? result
    : failure(transform(result.error));
}

type Predicate<T> = (value: T) => boolean;
type Comparator<T> = (a: T, b: T) => number;

function and<T>(
  ...predicates: readonly Predicate<T>[]
): Predicate<T> {
  return value =>
    predicates.every(predicate => predicate(value));
}

function compareNumber(a: number, b: number): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function compareSku(a: Product, b: Product): number {
  return a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0;
}

function thenBy<T>(
  primary: Comparator<T>,
  secondary: Comparator<T>
): Comparator<T> {
  return (a, b) => {
    const first = primary(a, b);
    return first === 0 ? secondary(a, b) : first;
  };
}

const byPrice: Comparator<Product> = (a, b) =>
  compareNumber(a.priceCents, b.priceCents);

const byPriceThenSku = thenBy(byPrice, compareSku);

function validateProduct(
  product: Product,
  index: number
): Result<Product, readonly ValidationIssue[]> {
  const issues: ValidationIssue[] = [];

  if (product.sku.trim().length === 0) {
    issues.push({
      code: "SKU_REQUIRED",
      index,
      sku: product.sku
    });
  }

  if (!Number.isSafeInteger(product.priceCents)
      || product.priceCents < 0) {
    issues.push({
      code: "INVALID_PRICE",
      index,
      sku: product.sku
    });
  }

  if (!Number.isInteger(product.score)
      || product.score < 0
      || product.score > 10) {
    issues.push({
      code: "INVALID_SCORE",
      index,
      sku: product.sku
    });
  }

  return issues.length > 0
    ? failure(issues)
    : success(product);
}

function validateCatalog(
  input: readonly Product[]
): Readonly<{
  valid: readonly Product[];
  issues: readonly ValidationIssue[];
}> {
  const valid: Product[] = [];
  const issues: ValidationIssue[] = [];

  input.forEach((product, index) => {
    const result = validateProduct(product, index);

    if (result.ok) {
      valid.push(result.value);
    } else {
      issues.push(...result.error);
    }
  });

  return { valid, issues };
}

function inCategory(category: Category): Predicate<Product> {
  return product => product.category === category;
}

function priceAtMost(cents: number): Predicate<Product> {
  return product => product.priceCents <= cents;
}

const available: Predicate<Product> =
  product => product.available;

function displayBooks(
  validated: readonly Product[],
  maxPriceCents: number
): Product[] {
  const eligible = validated.filter(
    and(
      inCategory("BOOK"),
      available,
      priceAtMost(maxPriceCents)
    )
  );

  // Mảng eligible là kết quả filter mới, thuộc lời gọi này.
  eligible.sort(byPriceThenSku);
  return eligible;
}

function discountedPrice(
  cents: number,
  percent: number
): Result<number, string> {
  if (!Number.isSafeInteger(cents) || cents < 0
      || !Number.isInteger(percent)
      || percent < 0 || percent > 100) {
    return failure("INVALID_INPUT");
  }

  const scaled = cents * percent;

  if (!Number.isSafeInteger(scaled)) {
    return failure("OVERFLOW");
  }

  const reduction = Math.floor(scaled / 100);
  return success(cents - reduction);
}

function tryCatch<T, E>(
  action: () => T,
  onError: (error: unknown) => E
): Result<T, E> {
  try {
    return success(action());
  } catch (error: unknown) {
    return failure(onError(error));
  }
}

function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object"
    && input !== null
    && !Array.isArray(input);
}

function decodeProduct(input: unknown): Result<Product, string> {
  if (!isRecord(input)) {
    return failure("NOT_OBJECT");
  }

  const {
    sku,
    category,
    priceCents,
    available,
    score
  } = input;

  if (
    typeof sku !== "string" ||
    (category !== "BOOK" && category !== "TOOL") ||
    typeof priceCents !== "number" ||
    typeof available !== "boolean" ||
    typeof score !== "number"
  ) {
    return failure("INVALID_SHAPE");
  }

  // TypeScript đã thu hẹp các kiểu sau kiểm tra runtime.
  return success({
    sku,
    category,
    priceCents,
    available,
    score
  });
}

function check(value: unknown, message: string): asserts value {
  if (!value) throw new Error(message);
}

function runDemo(): void {
  const input: readonly Product[] = [
    {
      sku: "BOOK-B",
      category: "BOOK",
      priceCents: 12_000,
      available: true,
      score: 9
    },
    {
      sku: "BOOK-A",
      category: "BOOK",
      priceCents: 12_000,
      available: true,
      score: 8
    },
    {
      sku: "TOOL-A",
      category: "TOOL",
      priceCents: 20_000,
      available: true,
      score: 10
    },
    {
      sku: "BOOK-OOS",
      category: "BOOK",
      priceCents: 9_000,
      available: false,
      score: 7
    },
    {
      sku: "BROKEN",
      category: "BOOK",
      priceCents: -1,
      available: true,
      score: 7
    },
    {
      sku: "",
      category: "TOOL",
      priceCents: 1_000,
      available: true,
      score: 11
    }
  ];

  const firstSku = input[0].sku;
  const originalOrder = input.map(p => p.sku).join("|");
  const checked = validateCatalog(input);

  check(checked.valid.length === 4,
    "Phải có bốn sản phẩm hợp lệ");
  check(checked.issues.length === 3,
    "Phải có ba lỗi validation");
  check(
    checked.issues.some(
      issue => issue.code === "INVALID_PRICE"
    ),
    "Phải phát hiện giá âm"
  );

  const books = displayBooks(checked.valid, 15_000);

  check(books.length === 2, "Phải có hai sách được chọn");
  check(books.map(p => p.sku).join(",") === "BOOK-A,BOOK-B",
    "Thứ tự giá/SKU sai");

  // some/every và tính chất tập rỗng.
  check(checked.valid.some(available),
    "Phải có ít nhất một sản phẩm có hàng");
  check(
    checked.valid.every(p => p.priceCents >= 0),
    "Valid catalog không được có giá âm"
  );
  check([].every(() => false),
    "every trên tập rỗng phải true");
  check(![].some(() => true),
    "some trên tập rỗng phải false");

  const firstBook = books.find(p => p.sku === "BOOK-A");
  check(firstBook !== undefined, "Phải tìm được BOOK-A");

  // Không sửa input hoặc thứ tự của validated collection.
  check(input[0].sku === firstSku, "Đã sửa dòng đầu");
  check(input.map(p => p.sku).join("|") === originalOrder,
    "Đã sắp xếp input");
  check(checked.valid[0].sku === "BOOK-B",
    "Đã sắp xếp danh sách valid dùng chung");

  // Result: validate và tính chiết khấu.
  const base: Result<number, string> = success(12_000);
  const discounted = flatMapResult(
    base,
    cents => discountedPrice(cents, 10)
  );
  check(discounted.ok && discounted.value === 10_800,
    "Sai giá sau chiết khấu");

  const labelled: Result<string, string> = mapResult(
    discounted,
    cents => cents + " cents"
  );
  check(labelled.ok && labelled.value === "10800 cents",
    "Sai mapResult");

  const invalidDiscount = discountedPrice(12_000, 150);
  const annotated = mapError(
    invalidDiscount,
    message => "DISCOUNT_" + message
  );
  check(!annotated.ok
    && annotated.error === "DISCOUNT_INVALID_INPUT",
    "Sai mapError");

  // Parse JSON: từ unknown qua runtime decoder.
  const json =
    '{"sku":"BOOK-Z","category":"BOOK",'
    + '"priceCents":8000,"available":true,"score":5}';

  const parsed: Result<unknown, string> =
    tryCatch(
      (): unknown => JSON.parse(json),
      () => "INVALID_JSON"
    );

  const decoded = flatMapResult(parsed, decodeProduct);

  check(decoded.ok && decoded.value.sku === "BOOK-Z",
    "Không decode được JSON hợp lệ");

  const badJson: Result<unknown, string> = tryCatch(
    (): unknown => JSON.parse("{not json"),
    () => "INVALID_JSON"
  );

  check(!badJson.ok && badJson.error === "INVALID_JSON",
    "JSON sai phải báo lỗi");

  console.log("PASS: filter, sort, validation, Result and errors");
  console.log("Selected: " + books.map(p => p.sku).join(", "));
  console.log("Issues: " + checked.issues.length);
}

runDemo();
```

Đầu ra tương đương:

```text
PASS: filter, sort, validation, Result and errors
Selected: BOOK-A, BOOK-B
Issues: 3
```

### 23.1. Điều chương trình minh họa

- **Callback là dữ liệu hành vi:** `and` nhận predicates; `thenBy` nhận comparators.
- **Lọc khác validation:** hai sản phẩm không hợp lệ được ghi issues riêng; sách hết hàng chỉ bị loại khỏi kết quả hiển thị.
- **Comparator có tie-break:** hai sách cùng giá vẫn có thứ tự SKU xác định.
- **Mutation có kiểm soát:** `sort` chỉ sửa mảng mới do `filter` tạo, không sửa `input` hay `checked.valid`.
- **Short-circuit và tập rỗng:** `some`/`every` theo hợp đồng.
- **Error-as-data:** `flatMapResult` lan truyền lỗi; `mapError` đổi cách trình bày lỗi.
- **Decode tại boundary:** giá trị `unknown` được kiểm tra shape trước khi dùng như `Product`.

### 23.2. Những giới hạn có chủ ý

- `Product` dùng các trường primitive; ví dụ không xử lý object lồng mutable.
- `decodeProduct` kiểm tra **shape**, còn quy tắc miền như giá không âm/score hợp lệ nằm trong `validateProduct`. Với JSON thật, sau decode cần tiếp tục validation miền.
- `Readonly` không đóng băng array/object runtime; dữ liệu caller phải ổn định trong khi tính.
- Không có I/O thật. `console.log` chỉ nằm ở `runDemo`, ngoài các phép biến đổi thuần.
- Không chạy benchmark; các claim về hiệu năng phải dựa vào phép đo phù hợp.
- `tryCatch` ở đây chỉ bắt exception đồng bộ, không đại diện xử lý Promise rejection hoặc cancellation.
- Chương trình minh họa cả fail-fast qua Result và tích lũy issues bằng một accumulator cục bộ; chúng có **hợp đồng khác nhau**, không nên trộn tùy tiện.

## 24. Kiểm thử các luật và những trường hợp rất dễ sai

Một chiến lược test tốt nên kiểm tra cả **output** lẫn **callback contract**.

### 24.1. Test predicate và phép lọc

```ts
const positive = (x: number) => x > 0;
const even = (x: number) => x % 2 === 0;

check(
  [1, 2, 3, 4].filter(and(positive, even)).join(",") === "2,4",
  "Sai phép and"
);

check(
  [1, 2, 3].filter(not(positive)).length === 0,
  "Sai phép not"
);
```

### 24.2. Test tập rỗng và short-circuit

```ts
check([].every(() => false) === true, "every([])");
check([].some(() => true) === false, "some([])");
check([].find(() => true) === undefined, "find([])");

let calls = 0;
const found = [1, 2, 3].some(value => {
  calls++;
  return value === 1;
});

check(found && calls === 1, "some phải dừng sớm");
```

Phần đếm callback có tác dụng phụ trong **mã test**, không phải ví dụ về pure predicate. Nó giúp xác minh semantics của API, nhưng không nên trở thành một phần nghiệp vụ dựa vào số lượt gọi.

### 24.3. Test comparator

Cho tập phần tử nhỏ, kiểm tra:

- `cmp(a,a) === 0`.
- Dấu `cmp(a,b)` ngược dấu `cmp(b,a)`.
- Nếu `cmp(a,b) <= 0` và `cmp(b,c) <= 0` thì `cmp(a,c) <= 0`.
- Các item có giá bằng nhau được sắp theo SKU.
- Sắp xếp không làm đổi mảng input.
- Mọi giá so sánh đã được validate, không có `NaN`.

### 24.4. Test luật filter theo giá trị

Với predicate thuần:

\[
filter(true, xs)\equiv xs
\]

\[
filter(false, xs)\equiv []
\]

\[
filter(p, filter(q, xs))
\equiv filter(x\mapsto p(x)\land q(x), xs)
\]

Vế trái áp dụng `q` trước rồi `p`; nếu callback có side effects, số lần và thứ tự quan sát có thể khác với biểu thức một lần duyệt.

### 24.5. Test luật của `Result`

Với hàm thuần và Result so theo giá trị:

```text
mapResult(success(x), identity) == success(x)
mapResult(failure(e), f)         == failure(e)
flatMapResult(success(x), f)     == f(x)
flatMapResult(failure(e), f)     == failure(e)
```

Cần viết unit tests cho cả **callback không được gọi ở nhánh lỗi**, đặc biệt khi callback có thể tốn chi phí hay ném exception.

### 24.6. Test dữ liệu lỗi không bị làm mất

Khi validate nhiều dòng:

```text
[valid, invalidPrice, valid, invalidSku]
      ↓
valid.length = 2
issues chứa đúng các lỗi của 2 dòng không hợp lệ
```

Không mặc định `issues.length` bằng số dòng invalid nếu một dòng có thể chứa **nhiều lỗi độc lập**.

## 25. Những nhầm lẫn thường gặp

1. **“Hàm bậc cao chỉ là hàm có nhiều tham số.”** Sai: nó nhận/trả **hàm**.
2. **“Dùng `filter` là code tự thuần.”** Không: predicate có thể gây side effects.
3. **“`filter` deep-copy mọi phần tử.”** Sai: array mới thường chia sẻ tham chiếu phần tử.
4. **“`map` luôn làm thay đổi dữ liệu đầu vào.”** Không: bản thân Array.map tạo array mới; callback có thể gây side effect riêng.
5. **“`some` kiểm tra tất cả phần tử.”** Không: dừng khi thấy phần tử thỏa.
6. **“`every([])` phải false vì không có phần tử hợp lệ.”** Sai: every trên tập rỗng là true; yêu cầu nonempty phải kiểm tra riêng.
7. **“`find` trả undefined luôn có nghĩa không tìm thấy.”** Mơ hồ nếu phần tử hợp lệ có thể là undefined.
8. **“`filter` phù hợp để tích lũy tất cả lỗi qua side effects.”** Không nên: dùng validate/partition có contract rõ.
9. **“Giá âm rẻ nên được đưa vào bộ lọc dưới ngân sách.”** Sai khi giá âm là invalid theo domain.
10. **“`sort` tự tạo array mới.”** Sai: nó sửa array đang gọi.
11. **“`toSorted` có ở mọi runtime JavaScript.”** Không: cần kiểm tra môi trường và TypeScript lib.
12. **“`sort` không truyền comparator vẫn sắp số tăng dần.”** Sai: mặc định so theo chuỗi.
13. **“Comparator có thể trả boolean.”** Sai theo contract số âm/0/dương.
14. **“Một comparator bất kỳ được phép đọc random.”** Không: thứ tự có thể không nhất quán.
15. **“`NaN` là một số bình thường trong comparator theo `<`/`>`.”** Không: so sánh với NaN không có quan hệ thứ tự số học thông thường.
16. **“Sắp xếp stable nghĩa là kết quả không phụ thuộc thứ tự input.”** Sai: những item comparator cho bằng nhau vẫn giữ thứ tự input.
17. **“Có `byPrice` rồi không cần tie-break cho kết quả nhất quán.”** Chưa đủ khi nhiều item đồng giá và yêu cầu thứ tự cố định.
18. **“Lọc và sort có thể đổi thứ tự tùy ý.”** Không nếu selection có phụ thuộc vị trí/rank hoặc semantics khác.
19. **“Một validator chỉ cần trả true/false cho mọi nghiệp vụ.”** Không khi cần mã lỗi hoặc báo từng field.
20. **“Mỗi invalid row chỉ có một lỗi.”** Không: có thể vừa thiếu SKU vừa sai score.
21. **“Tích lũy lỗi luôn tốt hơn fail-fast.”** Không nếu các bước phụ thuộc kết quả trước.
22. **“Kiểu TypeScript bảo đảm JSON là Product.”** Không: cần runtime decoder cho dữ liệu unknown.
23. **“Type guard không thể nói sai.”** Sai: compiler dựa trên lời khai của người viết guard.
24. **“`Result` là một exception được bọc để không cần xử lý.”** Không: caller phải xử lý cả nhánh lỗi.
25. **“`mapResult` gọi mapper cả khi Failure.”** Không: nhánh lỗi được giữ.
26. **“`mapResult` và `flatMapResult` giống nhau.”** Không: flatMap làm phẳng kết quả của callback trả Result.
27. **“Monad bắt buộc phải có để dùng lọc/sort.”** Không: chúng là những HOF có thể hiểu trực tiếp.
28. **“`mapError` nên đổi mọi lỗi thành UNKNOWN.”** Không: làm mất ngữ cảnh có thể cần cho vận hành.
29. **“Cứ xảy ra lỗi là recover bằng giá trị mặc định.”** Nguy hiểm với giá, quyền hoặc thanh toán.
30. **“try/catch bọc mọi callback là xử lý lỗi đầy đủ.”** Không: cần phân biệt lỗi dự kiến/hạ tầng và async rejection.
31. **“`filter(async predicate)` tự đợi Promise.”** Sai: Promise là object truthy và filter đồng bộ.
32. **“`sort(async comparator)` sẽ sắp theo Promise được resolve.”** Sai: comparator phải trả number ngay.
33. **“`Promise.all` tự giới hạn số request đồng thời.”** Không: cần concurrency control nếu nguồn lớn.
34. **“`Promise.all` reject sẽ tự hủy mọi Promise còn lại.”** Không mặc định.
35. **“Array pipeline là lazy như mọi Stream.”** Không: Array.map/filter thực thi eager.
36. **“Kết quả cùng nội dung phải cùng reference `===`.”** Sai: value equality khác identity.
37. **“Nhiều phương thức HOF sẽ luôn tối ưu hơn vòng lặp.”** Không: còn intermediate arrays, callback và JIT.
38. **“Lọc bằng `some` lồng trong filter luôn rẻ.”** Có thể O(nm); cân nhắc Set khi workload lớn.
39. **“Comparator gọi đúng một lần cho mỗi cặp phần tử.”** Không có hợp đồng như vậy; đừng đặt side effects vào comparator.
40. **“Pure core không cần logging ở hệ thống thật.”** Không: logging/trace vẫn cần ở imperative shell, đúng ranh giới bảo mật.

## 26. Bài tập thực hành

**Bài 1 — Nhận diện HOF.** Vì sao `filter` là hàm bậc cao? `atLeast(min)` có phải hàm bậc cao không, vì sao?

**Bài 2 — Predicate.** Viết `isPositive` và `isEven`, lọc dãy `[-2, -1, 0, 1, 2, 3, 4]` lấy các số nguyên dương chẵn.

**Bài 3 — Hợp thành.** Viết `and`/`not` rồi dùng chúng để lọc các sản phẩm không thuộc danh mục TOOL và đang có hàng.

**Bài 4 — Short-circuit.** Với `[2, 4, 5, 8]`, `some(n=>n%2!==0)` gọi predicate bao nhiêu lần trước khi dừng? `every(n=>n%2===0)` thì sao?

**Bài 5 — Tập rỗng.** Dự đoán `[].every(isValid)`, `[].some(isValid)` và `[].find(isValid)`. Nếu đơn hàng phải có ít nhất một dòng và mọi dòng hợp lệ, điều kiện đúng là gì?

**Bài 6 — find và undefined.** Nếu array chứa các phần tử `undefined` hợp lệ, tại sao `find` trả `undefined` chưa đủ để xác định không tìm thấy? Đề xuất giải pháp.

**Bài 7 — Copy-on-write.** Viết `sortedCopy(values)` sắp số tăng mà không đổi mảng input. Viết test non-interference.

**Bài 8 — Comparator.** Cho ba sản phẩm `A(12000)`, `B(12000)`, `C(9000)`. Viết comparator giá tăng rồi SKU tăng, tính thứ tự expected.

**Bài 9 — Quy luật comparator.** Nêu ba quy luật cốt lõi và viết một bộ ba giá trị kiểm tra tính bắc cầu.

**Bài 10 — NaN.** Vì sao comparator `a<b?-1:a>b?1:0` coi NaN như bằng các số khác? Đề xuất chính sách validation hoặc thứ tự cho NaN.

**Bài 11 — Stable sort.** Nếu chỉ sort theo giá và A/B bằng giá, stable sort bảo toàn điều gì? Có bảo đảm thứ tự cố định giữa hai input đảo A/B không?

**Bài 12 — Lọc và sắp xếp.** Thiết kế pipeline hiển thị sách đang bán không quá 15.000 cent; giải thích lý do validate trước filter và filter trước sort.

**Bài 13 — Validation boolean.** Viết `allValid(lines)` bằng `every`; so sánh với `find` lỗi đầu tiên khi cần thông báo cho người dùng.

**Bài 14 — Tích lũy lỗi.** Một dòng có SKU rỗng, giá -1 và score 11. Hãy biểu diễn danh sách issues, và giải thích vì sao `every` không thuận tiện để thu toàn bộ lỗi.

**Bài 15 — Type guard.** Viết `isString(value:unknown):value is string` và dùng `filter` để lấy chuỗi từ mảng mixed values.

**Bài 16 — Result.** Viết `Result<T,E>` dạng discriminated union và hàm `validatedPrice` trả lỗi khi giá âm/không an toàn.

**Bài 17 — mapResult.** Với `Success(3)`, map nhân đôi ra gì? Với `Failure("X")`, callback có chạy không?

**Bài 18 — flatMapResult.** Hợp thành kiểm tra giá rồi giảm 10%. Vì sao dùng `mapResult` cho callback trả Result có thể tạo hai lớp Result?

**Bài 19 — mapError.** Chuyển lỗi chuỗi `"OVERFLOW"` thành `{code:"OVERFLOW"}`. Vì sao không nên đổi mọi loại lỗi thành `UNKNOWN` nếu vẫn cần chẩn đoán?

**Bài 20 — Recover.** Trình bày trường hợp dùng default hợp lý và trường hợp không hợp lý. Tại sao giá âm không được tự chuyển thành 0?

**Bài 21 — Parsing.** Dùng `tryCatch` chuyển `JSON.parse("{broken")` thành `Failure("INVALID_JSON")`. Hành động nào không được `tryCatch` đồng bộ bắt nếu nó trả Promise?

**Bài 22 — Async filter.** Giải thích vì sao `ids.filter(async id=>await check(id))` sai. Viết phiên bản dùng `Promise.all` rồi lọc decisions, nêu một rủi ro concurrency.

**Bài 23 — Complexity.** Với `n` sản phẩm và `m` allowed IDs, dùng `filter` với `some` lồng có độ phức tạp nào ở worst-case? Dùng `Set` có thể thay đổi gì?

**Bài 24 — Law testing.** Đề xuất các test cho `filter(true)`, `filter(false)`, `not(not(p))`, `mapResult(identity)` và `flatMapResult(Failure, f)`.

**Bài 25 — Truy tìm side effects.** Một comparator gọi database để lấy rating và một predicate ghi log. Hãy phân loại hiệu ứng, thiết kế ranh giới lấy snapshot và sắp xếp/lọc thuần.

**Bài 26 — Tổng hợp.** Với catalog có 4 dòng hợp lệ, một dòng giá âm và một dòng vừa thiếu SKU vừa sai score, hãy viết kế hoạch kiểm thử cho: validation issues, filter theo danh mục, comparator tie-break, Result discount, không sửa input và lỗi JSON.

### Gợi ý đáp án

- **Bài 1:** `filter` nhận predicate; `atLeast` trả một predicate, cả hai đáp ứng định nghĩa HOF.
- **Bài 2:** `const isPositive=n=>n>0` và `const isEven=n=>n%2===0`; kết quả `[2,4]`.
- **Bài 3:** `and(not((p)=>p.category==="TOOL"),(p)=>p.available)`; dùng với `products.filter`.
- **Bài 4:** Cả hai thường gọi lần lượt với 2, 4, 5 nên **3 lần**, rồi dừng.
- **Bài 5:** `true`, `false`, `undefined`; điều kiện `lines.length>0 && lines.every(isValid)`.
- **Bài 6:** Vì tìm được một phần tử có giá trị undefined cũng trả undefined; dùng `findIndex` rồi so `-1`, hoặc Option phân biệt.
- **Bài 7:** `const output=[...values]; output.sort((a,b)=>a-b); return output;`. Test `input` vẫn giữ thứ tự.
- **Bài 8:** Thứ tự `C, A, B` với comparator giá rồi SKU.
- **Bài 9:** Tự so bằng 0, phản đối xứng về dấu, bắc cầu; test các bộ ba `1,2,3` cùng những bộ đảo.
- **Bài 10:** Cả hai phép `<`/`>` với NaN trả false; phải reject NaN trước sort hoặc đặt chính sách NaN đầu/cuối tường minh.
- **Bài 11:** Stable giữ thứ tự tương đối A/B **của input** khi comparator trả 0; không tự tạo thứ tự SKU.
- **Bài 12:** Parse/validate → filter category/available/price → sort giá/SKU; validation không để invalid price lọt vào “rẻ”, filter trước sort để giảm số mục cần sắp.
- **Bài 13:** `lines.every(line=>line.quantity>0)` chỉ trả boolean; `find` chỉ ra dòng sai đầu tiên khi cần thông tin lỗi.
- **Bài 14:** Ba issues `SKU_REQUIRED`, `INVALID_PRICE`, `INVALID_SCORE` với cùng index; dùng `flatMap` hoặc builder local để thu tất cả.
- **Bài 15:** `return typeof value==="string";` với type predicate; `values.filter(isString)` cho mảng chuỗi.
- **Bài 16:** Union `{ok:true,value:T} | {ok:false,error:E}`; giá là số nguyên an toàn không âm hoặc Failure mã lỗi.
- **Bài 17:** `Success(6)`; với Failure không chạy callback và giữ `"X"`.
- **Bài 18:** `flatMapResult(checked, price=>discountedPrice(price,10))`; `mapResult` với callback trả Result tạo `Result<Result<...>,E>`.
- **Bài 19:** `mapError(r,e=>({code:e==="OVERFLOW"?"OVERFLOW":"OTHER"}))`; cần giữ đủ dữ liệu để vận hành/khắc phục.
- **Bài 20:** Không có mã khuyến mại có thể mặc định giảm 0 nếu đặc tả cho phép; giá âm là dữ liệu lỗi, không tự thay bằng 0.
- **Bài 21:** `tryCatch(() => JSON.parse(text), () => "INVALID_JSON")`; Promise rejection xảy ra bất đồng bộ cần await/catch ở tầng async.
- **Bài 22:** Promise truthy nên filter đồng bộ giữ sai mục; `const flags=await Promise.all(ids.map(check)); ids.filter((_,i)=>flags[i])`; cần giới hạn concurrency cho workload lớn.
- **Bài 23:** Có thể O(nm); xây Set O(m), kiểm tra membership thường gần O(1) trung bình với key thích hợp, tổng gần O(n+m), đổi lại bộ nhớ Set.
- **Bài 24:** So nội dung kết quả, không so array reference; mọi callback trong nhánh Failure không được gọi.
- **Bài 25:** DB và log là hiệu ứng; lấy dữ liệu rating trước ở shell thành snapshot, sau đó filter/sort bằng comparator/predicate thuần.
- **Bài 26:** Expected 4 valid, 3 issues từ 2 dòng lỗi; kiểm tra danh sách đã lọc, tie-break của hai mục đồng giá, giảm 12.000 thành 10.800, input không đổi, JSON lỗi có mã đúng.

## Kết luận

**Hàm bậc cao giúp biến cách duyệt, sắp xếp và hợp thành lỗi thành các thao tác có thể tái sử dụng, trong khi hành vi nghiệp vụ được truyền qua callback có tên và hợp đồng rõ ràng.** `filter` biểu diễn lựa chọn; `some`/`every`/`find` biểu diễn các kiểu kiểm tra khác nhau; `sort` cần comparator nhất quán và phải được bọc bởi một ranh giới không sửa input nếu muốn giữ ngữ nghĩa bất biến. Validation nên phân biệt **dữ liệu không hợp lệ** với **dữ liệu hợp lệ nhưng bị bộ lọc loại**.

Đối với xử lý lỗi, `Result` và `mapResult`/`flatMapResult`/`mapError` giúp **truyền thành công hoặc thất bại như dữ liệu**, giảm nhánh xử lý trùng lặp khi được áp dụng đúng miền. Tuy nhiên, một callback có side effects vẫn có side effects dù được truyền cho API functional; `filter(async ...)` không tự await; và một phép sort đúng cú pháp chưa chắc đúng quy luật comparator.

Khi thiết kế thực tế, hãy **validate dữ liệu trước, đặt tên predicate/comparator theo miền, xác định fail-fast hay accumulate, giữ tác dụng phụ ở ranh giới thực thi, viết test cho ca biên và đo hiệu năng trên workload đại diện**. Đó là cách hàm bậc cao trở thành công cụ tăng khả năng suy luận và bảo trì, thay vì chỉ làm mã ngắn hơn.
