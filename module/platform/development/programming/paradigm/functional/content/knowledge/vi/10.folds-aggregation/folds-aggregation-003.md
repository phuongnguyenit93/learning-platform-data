# Giá trị khởi đầu và vai trò của kết quả khi tập rỗng

Trong lập trình hàm, phép **gấp** (*fold*) biến một tập hợp các phần tử thành một kết quả tích lũy: tổng tiền, tích số, chuỗi ghép, trạng thái thống kê, bảng nhóm, v.v. Khi gọi `reduce` hoặc viết hàm gấp đệ quy, lập trình viên thường chú ý đến phép kết hợp nhưng dễ bỏ qua **giá trị khởi đầu** (*initial value*, *seed*). Trên thực tế, giá trị này quyết định kiểu của trạng thái tích lũy, cách thuật toán xử lý phần tử đầu tiên và, đặc biệt, **kết quả khi đầu vào rỗng**.

Bài học thuộc chương **Gấp và tích lũy** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ học cách chọn giá trị khởi đầu dựa vào ý nghĩa của phép toán, phân biệt **giá trị đơn vị** (*identity element*) với giá trị khởi đầu tùy ý, hiểu trường hợp không tồn tại kết quả, và đặt việc gấp vào mô hình hàm thuần, dữ liệu bất biến và hợp thành phép tính.

## 1. Phép gấp là gì và seed tham gia ở đâu?

Xét danh sách các khoản thanh toán `[120, 80, 200]` (đơn vị nghìn đồng). Muốn cộng tổng doanh thu, ta khởi đầu với `0`, rồi lần lượt cộng từng phần tử:

```text
seed = 0
  |
  v
0 + 120 = 120
      |
      v
120 + 80 = 200
      |
      v
200 + 200 = 400  --> kết quả
```

Trong TypeScript:

~~~ts
const amounts: readonly number[] = [120, 80, 200];

const total = amounts.reduce(
  (accumulator, amount) => accumulator + amount,
  0 // Giá trị khởi đầu (seed).
);

console.log(total); // 400
~~~

Chữ ký khái quát của `reduce` khi cung cấp seed là:

~~~ts
// A: kiểu phần tử; B: kiểu kết quả / bộ tích lũy.
function fold<A, B>(
  items: readonly A[],
  reducer: (accumulator: B, item: A) => B,
  initial: B
): B {
  let accumulator = initial;

  for (const item of items) {
    accumulator = reducer(accumulator, item);
  }

  return accumulator;
}
~~~

Điểm then chốt: **`initial` đã là một giá trị thuộc kết quả tích lũy**, ngay cả trước khi có phần tử nào được duyệt. Với phép gấp trái (*left fold*), ta có thể hình dung:

\[
\operatorname{foldl}(f,z,[x_1,x_2,\ldots,x_n])
=f(\ldots f(f(z,x_1),x_2)\ldots,x_n)
\]

Ở đây, `z` là seed và `f` là hàm nhận trạng thái tích lũy cùng một phần tử mới. Việc `A` và `B` có thể khác nhau cho phép ta biến danh sách đối tượng thành một con số, một bản ghi thống kê hoặc một cấu trúc khác.

## 2. Khi đầu vào rỗng, fold phải trả về gì?

Khi `items = []`, vòng lặp không thực hiện lần nào; do đó:

\[
\operatorname{foldl}(f,z,[]) = z
\]

Đây là tính chất định nghĩa của phép fold có seed, không phải trường hợp ngoại lệ:

~~~ts
const empty: readonly number[] = [];

console.log(empty.reduce((sum, x) => sum + x, 0)); // 0
console.log(empty.reduce((p, x) => p * x, 1));    // 1
~~~

Kết quả `0` hoặc `1` không đến từ dữ liệu rỗng. Nó đến từ **giá trị mà người viết chương trình lựa chọn trước khi xử lý dữ liệu**.

Do đó, khi thiết kế một phép gấp, phải trả lời hai câu hỏi:

1. Nếu không có phần tử nào, đầu ra nào có ý nghĩa với bài toán?
2. Giá trị đó có kết hợp đúng với những phần tử xuất hiện về sau không?

Chẳng hạn, tổng doanh thu của **một tập giao dịch thực sự rỗng** thường có thể là `0`; còn **giá trung bình của tập rỗng** không có một giá trị số học hợp lệ. Hai câu trả lời khác nhau dù đều dùng `reduce`.

## 3. Giá trị đơn vị: seed phù hợp với phép kết hợp

Nếu phép tích lũy dựa trên một phép toán hai ngôi \(\oplus\) trên cùng một tập giá trị, **giá trị đơn vị** `e` thỏa mãn:

\[
e \oplus x = x \quad \text{và} \quad x \oplus e = x
\]

Nói cách khác, ghép `e` vào không làm thay đổi giá trị `x`.

| Phép kết hợp | Ví dụ | Giá trị đơn vị | Fold khi rỗng |
| --- | --- | --- | --- |
| Tổng số | `a + b` | `0` | `0` |
| Tích số | `a * b` | `1` | `1` |
| Ghép chuỗi | `a + b` | `""` | `""` |
| Nối danh sách | `a.concat(b)` | `[]` | `[]` |
| Logic OR | `a || b` | `false` | `false` |
| Logic AND | `a && b` | `true` | `true` |

Ví dụ độc lập:

~~~ts
const values: readonly number[] = [2, 3, 4];
const labels: readonly string[] = ["A", "B", "C"];
const flags: readonly boolean[] = [true, false, true];

const sum = values.reduce((a, b) => a + b, 0);          // 9
const product = values.reduce((a, b) => a * b, 1);      // 24
const text = labels.reduce((a, b) => a + b, "");         // "ABC"
const any = flags.reduce((a, b) => a || b, false);      // true
const all = flags.reduce((a, b) => a && b, true);       // false
~~~

Chọn sai seed có thể tạo kết quả sai ngay cả với tập không rỗng:

~~~ts
const nums: readonly number[] = [2, 3, 4];

nums.reduce((a, b) => a * b, 0); // 0: sai nếu mục tiêu là tích 24.
nums.reduce((a, b) => a * b, 1); // 24: đúng.
~~~

`0` là giá trị đơn vị của phép cộng nhưng là **phần tử hấp thụ** của phép nhân (`0 * x = 0`). Vì vậy không tồn tại một “seed mặc định” đúng cho mọi phép gấp.

### Vì sao `every([])` là `true` còn `some([])` là `false`?

Có thể hiểu hai hàm này như hai phép gấp logic:

~~~ts
const allSatisfied = (xs: readonly boolean[]): boolean =>
  xs.reduce((acc, x) => acc && x, true);

const anySatisfied = (xs: readonly boolean[]): boolean =>
  xs.reduce((acc, x) => acc || x, false);

console.log(allSatisfied([])); // true
console.log(anySatisfied([])); // false

console.log([].every(() => false)); // true
console.log([].some(() => true));   // false
~~~

`true` là đơn vị của AND vì `true && x === x`; `false` là đơn vị của OR vì `false || x === x`. Đây cũng là trực giác của **chân lý rỗng** (*vacuous truth*): không có phần tử nào vi phạm điều kiện “mọi phần tử đều đạt”.

Cần diễn giải kết quả theo ngữ cảnh: nếu nghiệp vụ yêu cầu **phải có ít nhất một người duyệt**, thì `approvals.every(isApproved)` không đủ; phải kết hợp thêm `approvals.length > 0`.

## 4. Khi nào fold có thể bỏ seed?

JavaScript cho phép gọi `Array.prototype.reduce` mà không truyền giá trị khởi đầu:

~~~ts
const data: readonly number[] = [10, 20, 30];

data.reduce((a, b) => a + b);    // 60.
data.reduce((a, b) => a + b, 0); // 60.
~~~

Khi thiếu seed, JavaScript chọn **phần tử hiện có đầu tiên** làm bộ tích lũy rồi bắt đầu gọi callback từ phần tử tiếp theo. Cách này tạo ra hai khác biệt:

- Với một phần tử, `reduce` trả ngay phần tử đó; callback không được gọi.
- Với mảng rỗng (hoặc mảng thưa không có phần tử hiện hữu), **không có phần tử nào để chọn** nên `reduce` ném `TypeError`.

~~~ts
const singleton: readonly number[] = [7];
const noNumbers: readonly number[] = [];

console.log(singleton.reduce((a, b) => a + b)); // 7.

// Lệnh sau ném TypeError khi thực thi:
// noNumbers.reduce((a, b) => a + b);
~~~

Với seed tường minh, callback được gọi đúng một lần cho mỗi phần tử hiện hữu được duyệt, và đầu vào rỗng trả về seed. Với `reduce` trên mảng JavaScript, các vị trí trống của *sparse array* bị bỏ qua; vì vậy “số phần tử” ở đây là số vị trí có giá trị thực sự được duyệt, không nhất thiết là thuộc tính `length`.

**Nguyên tắc thực hành:** nếu có kết quả rỗng hợp lệ, thường nên truyền seed tường minh. Nếu bài toán không có một kết quả rỗng hợp lệ, hãy biểu diễn khả năng không có kết quả bằng kiểu dữ liệu hoặc kiểm tra điều kiện đầu vào, thay vì vô tình phụ thuộc vào ngoại lệ.

## 5. Không phải phép tổng hợp nào cũng có giá trị đơn vị hợp lệ

### 5.1. Tìm giá trị lớn nhất: rỗng là “không có”

Với số thực hữu hạn, không có một số hữu hạn nào là giá trị đơn vị của phép `max` trên toàn bộ miền số thực. Có thể dùng `-Infinity` trong miền số mở rộng, nhưng trả `-Infinity` như một mức doanh thu thực tế thường gây hiểu nhầm.

Thay vào đó, ta có thể dùng `null` biểu thị **không có phần tử**:

~~~ts
function maximum(
  numbers: readonly number[]
): number | null {
  return numbers.reduce<number | null>(
    (currentMax, n) =>
      currentMax === null || n > currentMax ? n : currentMax,
    null
  );
}

console.log(maximum([12, 8, 19])); // 19.
console.log(maximum([]));          // null.
~~~

Đây là một dạng của kiểu **Option/Maybe**: kết quả hoặc có giá trị (`number`), hoặc vắng mặt (`null`). Trong ngôn ngữ có kiểu tổng đại số (*algebraic data type*), có thể biểu diễn tường minh thành `Some(value)` hoặc `None`.

Đối với `min`, ta có thể dùng cách tương tự. Một seed kiểu `0` sẽ sai nếu danh sách toàn số âm hoặc toàn số dương tùy phép so sánh; đó không phải giá trị trung lập chung cho `max`/`min`.

### 5.2. Giá trị trung bình: seed là trạng thái, không phải trung bình

Giá trung bình số học của tập rỗng không xác định, vì công thức `sum / count` có mẫu số `0`. Nếu viết `reduce` để cộng và sau đó chia cho `length`, tập rỗng có thể tạo `NaN`.

Giải pháp: gấp để lấy **cả tổng lẫn số lượng**, rồi quyết định cách biểu diễn tập rỗng:

~~~ts
type Stats = Readonly<{
  sum: number;
  count: number;
}>;

function average(numbers: readonly number[]): number | null {
  const stats = numbers.reduce<Stats>(
    (acc, value) => ({
      sum: acc.sum + value,
      count: acc.count + 1
    }),
    { sum: 0, count: 0 }
  );

  return stats.count === 0
    ? null
    : stats.sum / stats.count;
}

console.log(average([10, 20, 30])); // 20.
console.log(average([]));           // null.
~~~

Ở đây, `{ sum: 0, count: 0 }` là **trạng thái khởi đầu hợp lệ** để tính thống kê. Bản thân kết quả cuối cùng có thể là `null`. Đừng nhầm **giá trị khởi đầu của bộ tích lũy** với **giá trị đầu ra sau khi diễn giải trạng thái đó**.

Ta còn có thể hợp thành các phần thống kê từ nhiều nhóm: `combine({sum:a,count:m},{sum:b,count:n}) = {sum:a+b,count:m+n}`. Phép kết hợp này có giá trị đơn vị `{sum:0,count:0}`, rất hữu ích trong xử lý song song hay tổng hợp theo phân vùng.

## 6. Seed có thể không phải giá trị đơn vị

Mọi phép fold có seed đều định nghĩa được kết quả khi rỗng; **không phải seed nào cũng là giá trị đơn vị**.

Ví dụ, một báo cáo tính tổng chi phí với phí mở dịch vụ `15` đơn vị:

~~~ts
function totalCost(
  prices: readonly number[],
  openingFee: number
): number {
  return prices.reduce(
    (total, price) => total + price,
    openingFee
  );
}

console.log(totalCost([20, 30], 15)); // 65.
console.log(totalCost([], 15));       // 15.
~~~

Seed `15` có nghĩa **chi phí nền đã tồn tại** trước khi cộng các mặt hàng. Đây là lựa chọn đúng **chỉ nếu** nghiệp vụ thực sự thu phí ngay cả khi giỏ không có mặt hàng. Nếu phí chỉ áp dụng khi có ít nhất một mặt hàng, nên thể hiện điều kiện đó rõ ràng:

~~~ts
function totalCostOnlyIfNonEmpty(
  prices: readonly number[],
  openingFee: number
): number {
  if (prices.length === 0) return 0;
  return prices.reduce((total, price) => total + price, openingFee);
}
~~~

Hai hàm có cùng phép cộng nhưng **khác quy tắc nghiệp vụ cho tập rỗng**. Seed là một phần của hợp đồng hành vi, không phải chi tiết cú pháp có thể chọn tùy ý.

### Tập rỗng và dữ liệu chưa được cung cấp là hai trường hợp khác nhau

Trong ứng dụng thực tế, `[]` thường có nghĩa “đã truy vấn thành công nhưng không có bản ghi”. Ngược lại, `undefined`, lỗi mạng hoặc dữ liệu chưa tải có thể có nghĩa “chưa biết có bản ghi hay không”. Nếu đánh đồng cả hai bằng `input ?? []`, ta sẽ dễ hiển thị `0` dù dữ liệu chưa từng được tải thành công.

Có thể mô tả trạng thái rõ ràng bằng một kiểu phân biệt:

~~~ts
type RevenueResult =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "loaded"; amounts: readonly number[] };

function displayRevenue(state: RevenueResult): string {
  switch (state.kind) {
    case "loading":
      return "Đang tải";
    case "error":
      return "Không thể tải: " + state.message;
    case "loaded":
      return String(
        state.amounts.reduce((sum, n) => sum + n, 0)
      );
  }
}
~~~

Chỉ nhánh `loaded` mới có cơ sở để kết luận tổng bằng `0` khi `amounts` rỗng.

## 7. Giá trị đơn vị, tính kết hợp và Monoid

Nếu phép toán hai ngôi \(\oplus\) vừa **kết hợp** (*associative*) vừa có **giá trị đơn vị** `e`, cặp cấu trúc này là một **Monoid**:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

\[
e \oplus x = x = x \oplus e
\]

Ba ví dụ gần gũi: số với phép cộng và seed `0`; chuỗi với phép nối và seed `""`; danh sách với phép nối và seed `[]`.

Hai tính chất mang lại lợi ích cụ thể:

1. **Tập rỗng có kết quả hợp lệ:** trả giá trị đơn vị `e`.
2. **Có thể ghép các nhóm:** gấp các phần dữ liệu trước, sau đó kết hợp kết quả từng phần, vẫn giữ nguyên ý nghĩa khi phép toán thực sự kết hợp.

Ví dụ xử lý các đợt thanh toán độc lập:

~~~ts
const foldSum = (xs: readonly number[]): number =>
  xs.reduce((total, x) => total + x, 0);

const day1 = [100, 200];
const day2 = [50];

const entirePeriod = foldSum([...day1, ...day2]);
const combinedDays = foldSum(day1) + foldSum(day2);

console.log(entirePeriod); // 350.
console.log(combinedDays); // 350.
~~~

Với số nguyên an toàn, phép cộng có ý nghĩa kết hợp trong miền giá trị đang xét. Nhưng với số dấu phẩy động theo IEEE 754, việc đổi cách nhóm phép cộng có thể tạo sai lệch do làm tròn; với số quá lớn, có thể vượt miền số nguyên an toàn. Do vậy, tính chất đại số phải được áp dụng với **miền dữ liệu và biểu diễn số cụ thể**, không mặc nhiên bảo đảm kết quả bit-for-bit cho mọi kiểu số máy.

### Fold trái và fold phải không phải lúc nào cũng như nhau

Thứ tự gấp quan trọng khi phép kết hợp **không có tính kết hợp**, chẳng hạn phép trừ:

~~~ts
const xs: readonly number[] = [1, 2, 3];

const left = xs.reduce(
  (acc, x) => acc - x,
  0
); // ((0 - 1) - 2) - 3 = -6.

const right = xs.reduceRight(
  (acc, x) => x - acc,
  0
); // 1 - (2 - (3 - 0)) = 2.
~~~

Cả hai trường hợp đều có đầu ra `0` khi mảng rỗng, nhưng kết quả không rỗng khác nhau. **Một seed định nghĩa được kết quả rỗng không có nghĩa phép toán tự động kết hợp, hay fold trái/phải có thể hoán đổi.** Sự phân biệt này rất quan trọng khi tối ưu, song song hóa hoặc viết fold đệ quy.

## 8. Tính bất biến và sự an toàn của seed chứa đối tượng

Seed có thể là mảng, `Map`, đối tượng thống kê hoặc một kiểu phức tạp. Khi đó cần quan tâm **quyền sở hữu và thay đổi trạng thái**.

Ví dụ hàm thuần về mặt hành vi, tạo mới kết quả mỗi lần gọi:

~~~ts
function collectPaidIds(
  orders: readonly { id: string; paid: boolean }[]
): string[] {
  return orders.reduce<string[]>(
    (ids, order) =>
      order.paid ? [...ids, order.id] : ids,
    []
  );
}

console.log(collectPaidIds([])); // [].
~~~

Cách viết này tạo mảng mới khi cần thêm id, nên không thay đổi danh sách đầu vào hay bộ tích lũy trước đó. Tuy nhiên, toán tử `[...ids, order.id]` sao chép mảng: nếu thêm nhiều phần tử, chi phí có thể tăng mạnh. Ta có thể dùng một mảng cục bộ thay đổi được với `push` rồi trả về nó; điều quan trọng là **không làm lộ hoặc tái sử dụng trạng thái có thể thay đổi giữa các lần gọi**.

Một sai lầm thường gặp là dùng **cùng một đối tượng seed** giữa nhiều lần tính toán và thay đổi nó tại chỗ:

~~~ts
const sharedSeed: string[] = [];

function collectUnsafe(ids: readonly string[]): string[] {
  return ids.reduce((acc, id) => {
    acc.push(id); // Sửa trực tiếp sharedSeed.
    return acc;
  }, sharedSeed);
}

collectUnsafe(["A"]);
console.log(collectUnsafe([])); // ["A"], không phải []!
~~~

Tập rỗng vốn phải trả seed, nhưng ở đây seed đã bị **nhiễm trạng thái từ lần gọi trước**. Đây là tác dụng phụ quan sát được khiến kết quả phụ thuộc vào lịch sử thực thi.

Nếu chủ động dùng mutation cục bộ để tăng hiệu năng, cần tạo seed mới **bên trong mỗi lần gọi**:

~~~ts
function collectSafe(ids: readonly string[]): string[] {
  return ids.reduce((acc, id) => {
    acc.push(id);
    return acc;
  }, [] as string[]);
}

console.log(collectSafe(["A"])); // ["A"].
console.log(collectSafe([]));    // [].
~~~

Tuy `acc.push` là mutation, trạng thái được tạo mới và không lọt ra ngoài cho đến khi hoàn tất, nên hàm này có thể vẫn thuần tại ranh giới quan sát được. Trong thực tế, thiết kế nên cân nhắc cả tính dễ suy luận, độ lớn dữ liệu và chi phí cấp phát.

## 9. Quy trình chọn seed khi thiết kế phép gấp

Với một phép tổng hợp mới, hãy đi theo thứ tự sau:

1. **Xác định kiểu trạng thái tích lũy và kết quả cuối:** có giống nhau không? Ví dụ tính trung bình cần `{sum,count}` trước khi cho ra `number | null`.
2. **Xác định ý nghĩa của tập rỗng:** `0`, `1`, `true`, danh sách rỗng, hay “không có kết quả”?
3. **Kiểm tra phép kết hợp:** seed có là đơn vị của phép toán hay chỉ là giá trị nền theo nghiệp vụ? Có tính kết hợp để đổi cách nhóm hay chạy song song không?
4. **Xét trạng thái và tác dụng phụ:** seed chứa mảng/đối tượng có được tạo mới mỗi lần gọi không? Có bị callback sửa và dùng lại ngoài ý muốn không?
5. **Kiểm thử ít nhất ba nhóm đầu vào:** rỗng, đúng một phần tử, nhiều phần tử (thêm trường hợp cực trị hoặc không hợp lệ theo miền dữ liệu).

Bảng đối chiếu nhanh:

| Nhu cầu | Trạng thái/seed khuyến nghị | Ý nghĩa khi rỗng |
| --- | --- | --- |
| Tổng doanh thu đã tải thành công | `0` | Có 0 đơn vị doanh thu |
| Tích các hệ số | `1` | Giá trị trung lập của phép nhân |
| Có ít nhất một phần tử hợp lệ | `false` | Không có phần tử nào thỏa |
| Tất cả phần tử hợp lệ | `true` | Không có phần tử phản ví dụ |
| Ghép một chuỗi tên | `""` | Chuỗi trống |
| Danh sách kết quả | `[]` mới cho mỗi lần gọi | Danh sách trống |
| Tìm giá trị lớn nhất | `null` hoặc Option/Maybe | Không có giá trị lớn nhất |
| Tính trung bình | `{sum:0,count:0}` | Trạng thái rỗng; xuất `null` |
| Nhóm theo khóa | `new Map()` mỗi lần gọi | Không có nhóm |

## 10. Bài tập tự kiểm tra

**Bài 1 — sửa lỗi seed.** Đoạn mã sau trả `0` với bất kỳ đầu vào nào. Vì sao? Sửa seed sao cho tích của `[2, 3, 4]` là `24` và tích của tập rỗng là `1`.

~~~ts
const multiplyAll = (xs: readonly number[]): number =>
  xs.reduce((result, x) => result * x, 0);
~~~

**Bài 2 — phân biệt không có dữ liệu.** Một dashboard có ba trạng thái: đang tải, tải thành công với `[]`, và tải thành công với `[0, 0]`. Trạng thái nào cho phép kết luận tổng doanh thu bằng `0`? Có thể kết luận giá trị trung bình của `[]` bằng `0` không?

**Bài 3 — tìm phần tử nhỏ nhất.** Viết `minimum(xs: readonly number[]): number | null` dùng `reduce`. Thử với `[]`, `[5]` và `[5, -2, 9]`. Giải thích tại sao không nên lấy `0` làm seed nếu muốn tìm min của mọi tập số.

**Bài 4 — logic nghiệp vụ.** Một danh sách người duyệt rỗng làm `every(isApproved)` trả `true`. Nếu quy định yêu cầu ít nhất một người duyệt **và** tất cả đều đồng ý, hãy viết biểu thức điều kiện đúng.

**Gợi ý đối chiếu:** bài 1 đổi seed thành `1`; bài 2 chỉ hai trạng thái tải thành công cho phép kết luận tổng bằng `0`, trung bình của `[]` nên biểu diễn là không có giá trị; bài 3 khởi đầu `null` và thay `null` bằng phần tử đầu tiên khi xuất hiện; bài 4 sử dụng `approvals.length > 0 && approvals.every(isApproved)`.

---

**Ghi nhớ:** giá trị khởi đầu là một phần của định nghĩa phép fold. Với đầu vào rỗng, fold trả về chính seed; vì vậy chọn seed là **quyết định về ý nghĩa kết quả**, không chỉ là cách tránh lỗi khi gọi `reduce`. Seed có thể là giá trị đơn vị của một phép toán kết hợp, một trạng thái thống kê ban đầu, hoặc một giá trị nền có chủ đích. Nếu tập rỗng không có kết quả hợp lệ, hãy biểu diễn sự vắng mặt thay vì gán một con số tùy tiện.
