# Biểu diễn đếm, tổng, tìm cực trị và gom nhóm bằng phép gấp

## 1. Từ vòng lặp tích lũy đến phép gấp

Trong Functional Programming (lập trình hàm), **fold** (phép gấp) là cách biến một dãy giá trị thành **một kết quả tích lũy** bằng cách áp dụng lặp lại cùng một quy tắc. Kết quả đó có thể là số đếm, tổng tiền, phần tử lớn nhất, bảng thống kê, danh sách nhóm hoặc một cấu trúc dữ liệu phức tạp.

Hãy xét cách cộng tiền bằng một vòng lặp:

```ts
let totalVnd = 0;

for (const line of lines) {
  totalVnd += line.amountVnd;
}
```

Ta cần biết trạng thái ban đầu là `0`, phép cập nhật là `totalVnd + line.amountVnd`, và sau khi duyệt hết thì `totalVnd` chứa kết quả. **Fold diễn đạt chính mô hình đó**: giá trị khởi tạo, quy tắc tích lũy và dữ liệu cần duyệt.

Trong JavaScript/TypeScript, `Array.prototype.reduce` là một cách thực hiện **left fold** (gấp từ trái sang phải):

```ts
const totalVnd = lines.reduce(
  (accumulator, line) => accumulator + line.amountVnd,
  0,
);
```

Đọc phép gấp theo bốn thành phần:

| Thành phần | Trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| Dữ liệu đầu vào | `lines` | Dãy phần tử sẽ được duyệt |
| Giá trị khởi tạo (*seed*) | `0` | Kết quả trước khi đọc bất kỳ phần tử nào |
| Hàm tích lũy (*step/reducer*) | `(acc, line) => acc + line.amountVnd` | Nhận kết quả đến hiện tại và phần tử mới, tạo kết quả tiếp theo |
| Kết quả | `totalVnd` | Trạng thái sau khi tiêu thụ toàn bộ dãy |

Với phần tử kiểu `A` và trạng thái tích lũy kiểu `B`, mô hình là:

```text
foldLeft : (dãy A, giá trị đầu B, hàm (B, A) -> B) -> B

acc₀ = seed
acc₁ = step(acc₀, item₁)
acc₂ = step(acc₁, item₂)
...
accₙ = step(accₙ₋₁, itemₙ)
```

Trong `reduce` của JavaScript, callback có thể nhận thêm chỉ số và mảng nguồn, nhưng hai tham số quan trọng để suy luận là **accumulator** và **phần tử hiện tại**. Kiểu của chúng **không bắt buộc giống nhau**: ta có thể gấp dãy đối tượng thành một số, một `Map` hoặc một đối tượng thống kê.

### Dữ liệu dùng xuyên suốt bài học

Ta giả sử mỗi dòng giao dịch đã có thành tiền tính bằng **số nguyên VND**. Đầu vào đã được xác thực sao cho số lượng và số tiền là số nguyên không âm, và các tổng tiền không vượt giới hạn số nguyên an toàn của JavaScript.

```ts
type Line = Readonly<{
  orderId: string;
  category: string;
  quantity: number;
  amountVnd: number;
}>;

const lines: ReadonlyArray<Line> = [
  { orderId: "O-01", category: "book",       quantity: 2, amountVnd: 240_000 },
  { orderId: "O-02", category: "stationery", quantity: 3, amountVnd: 45_000 },
  { orderId: "O-03", category: "book",       quantity: 1, amountVnd: 125_000 },
  { orderId: "O-04", category: "gift",       quantity: 0, amountVnd: 0 },
];
```

Dòng cuối có `quantity = 0` để minh họa sự khác nhau giữa **đếm số dòng** và **đếm số dòng còn hiệu lực**. Đây là quy ước dữ liệu của ví dụ, không phải quy tắc bắt buộc cho mọi hệ thống.

## 2. Đếm bằng fold: xác định chính xác thứ được đếm

Đếm toàn bộ phần tử trong một mảng là bài toán đơn giản:

```ts
const lineCount = lines.reduce(
  (count, _line) => count + 1,
  0,
);
// 4
```

Nếu dữ liệu đã là mảng và chỉ muốn số phần tử, `lines.length` rõ ràng và trực tiếp hơn. Fold hữu ích khi **điều kiện đếm phức tạp**, dữ liệu là một luồng, hoặc ta muốn ghép phép đếm với thống kê khác.

Đếm số dòng có số lượng dương:

```ts
const activeLineCount = lines.reduce(
  (count, line) => count + (line.quantity > 0 ? 1 : 0),
  0,
);
// 3
```

Đếm **tổng số sản phẩm** lại là phép cộng số lượng, không phải đếm dòng:

```ts
const totalQuantity = lines.reduce(
  (quantity, line) => quantity + line.quantity,
  0,
);
// 2 + 3 + 1 + 0 = 6
```

Ba con số `4`, `3` và `6` đều đúng, nhưng trả lời **ba câu hỏi khác nhau**. Khi thiết kế reducer, đặt tên trạng thái theo ý nghĩa nghiệp vụ: `lineCount`, `activeLineCount`, `totalQuantity`; tránh đặt chung là `count` khi có nhiều định nghĩa.

### Bất biến của accumulator khi đếm

Sau khi xử lý `k` phần tử, `activeLineCount` phải đúng bằng số phần tử có `quantity > 0` trong **k phần tử đầu tiên**. Đây là *loop invariant* (bất biến vòng lặp) được viết dưới ngôn ngữ fold. Nó giúp chứng minh hàm đúng:

1. Trước phần tử đầu tiên (`k = 0`), số dòng thỏa điều kiện là `0`.
2. Khi gặp một dòng hợp lệ, cộng `1`; nếu không hợp lệ, cộng `0`.
3. Sau phần tử cuối, số đếm đúng cho cả dãy.

**Tự luyện:** Đếm số dòng thuộc nhóm `"book"` và số dòng có `amountVnd >= 100_000`. Mỗi phép đếm phải xác định rõ điều kiện và giá trị khởi tạo.

## 3. Tính tổng: chọn đại lượng và giá trị đơn vị

Đối với phép cộng, `0` là giá trị khởi tạo tự nhiên vì `0 + x = x`:

```ts
const amountSumVnd = lines.reduce(
  (sum, line) => sum + line.amountVnd,
  0,
);
// 410_000
```

Có thể gộp nhiều phép cộng trong **một lượt duyệt** bằng accumulator là đối tượng:

```ts
type BasicTotals = Readonly<{
  lineCount: number;
  totalQuantity: number;
  amountVnd: number;
}>;

const totals = lines.reduce<BasicTotals>(
  (acc, line) => ({
    lineCount: acc.lineCount + 1,
    totalQuantity: acc.totalQuantity + line.quantity,
    amountVnd: acc.amountVnd + line.amountVnd,
  }),
  { lineCount: 0, totalQuantity: 0, amountVnd: 0 },
);
// { lineCount: 4, totalQuantity: 6, amountVnd: 410000 }
```

Mỗi bước **trả đối tượng trạng thái mới** và không sửa đối tượng `acc` hay dòng đầu vào. Ta đã kết hợp ba reducer nhỏ thành một reducer lớn hơn có trạng thái gồm ba trường.

Không nên coi `sum` là mặc định thích hợp cho mọi bài toán:

- **Tích** có phần tử đơn vị là `1`, không phải `0`.
- **Ghép danh sách** dùng danh sách rỗng làm phần tử đơn vị.
- **Ghép chuỗi** dùng chuỗi rỗng làm phần tử đơn vị.
- **Tính trung bình** cần lưu cả **tổng** và **số lượng**, rồi chia sau khi fold xong.

Ví dụ tính trung bình thành tiền mỗi dòng:

```ts
type AverageState = Readonly<{ count: number; sumVnd: number }>;

const averageState = lines.reduce<AverageState>(
  (state, line) => ({
    count: state.count + 1,
    sumVnd: state.sumVnd + line.amountVnd,
  }),
  { count: 0, sumVnd: 0 },
);

const averageVnd =
  averageState.count === 0
    ? undefined
    : averageState.sumVnd / averageState.count;
// 102_500, tính cả dòng 0 VND
```

Chú ý: trung bình từ `sum / count` không nhất thiết là số nguyên; nếu dùng để tính tiền cần quy định cách làm tròn. **Trung bình của các trung bình** cũng không đúng khi hai nhóm có kích thước khác nhau; thay vào đó cần cộng tổng và số lượng của từng nhóm trước khi chia.

## 4. Tìm cực trị: xử lý dữ liệu rỗng và trường hợp bằng nhau

Tìm giá trị lớn nhất khác tính tổng ở một điểm quan trọng: **danh sách rỗng không có phần tử lớn nhất**. Nếu chọn `0` làm cực đại khởi tạo, ta có thể trả kết quả không tồn tại trong đầu vào; điều này sai khi tìm một bản ghi cụ thể hoặc khi dữ liệu có thể mang số âm.

Hãy dùng `undefined` để biểu diễn “chưa có ứng viên”:

```ts
const largestLine = lines.reduce<Line | undefined>(
  (best, line) =>
    best === undefined || line.amountVnd > best.amountVnd
      ? line
      : best,
  undefined,
);
// O-01, amountVnd = 240_000
```

Cách đọc reducer:

- Chưa có ứng viên thì phần tử đầu tiên trở thành ứng viên.
- Có ứng viên rồi thì thay khi phần tử mới **lớn hơn**.
- Nếu hai phần tử bằng nhau, giữ phần tử gặp **trước** vì phép so sánh dùng `>`.

Tương tự, tìm giá trị nhỏ nhất:

```ts
const smallestLine = lines.reduce<Line | undefined>(
  (best, line) =>
    best === undefined || line.amountVnd < best.amountVnd
      ? line
      : best,
  undefined,
);
// O-04, amountVnd = 0
```

Nếu nghiệp vụ chỉ xét dòng đang hoạt động, cần đưa điều kiện vào bài toán:

```ts
const smallestActiveLine = lines
  .filter((line) => line.quantity > 0)
  .reduce<Line | undefined>(
    (best, line) =>
      best === undefined || line.amountVnd < best.amountVnd
        ? line
        : best,
    undefined,
  );
// O-02, amountVnd = 45_000
```

Lọc trước rồi reduce rất dễ đọc, nhưng tạo một mảng trung gian. Có thể tránh mảng đó bằng reducer có điều kiện nếu xử lý dữ liệu lớn. Cả hai đều có độ phức tạp thời gian `O(n)`.

### Một hàm tổng quát để tìm cực trị

Ta có thể trừu tượng hóa bằng **hàm bậc cao** nhận quy tắc “ứng viên mới tốt hơn ứng viên cũ”:

```ts
function bestBy<T>(
  items: ReadonlyArray<T>,
  isBetter: (candidate: T, current: T) => boolean,
): T | undefined {
  return items.reduce<T | undefined>(
    (best, item) =>
      best === undefined || isBetter(item, best) ? item : best,
    undefined,
  );
}

const mostExpensive = bestBy(
  lines,
  (candidate, current) => candidate.amountVnd > current.amountVnd,
);

const leastExpensive = bestBy(
  lines,
  (candidate, current) => candidate.amountVnd < current.amountVnd,
);
```

Đoạn mã này thể hiện hợp thành hành vi: phần gấp quản lý trạng thái, callback quyết định tiêu chí. Nếu chính sách yêu cầu giải hòa bằng `orderId` hoặc thời gian, hãy viết quy tắc tie-break **tường minh và nhất quán**. Đừng mặc nhiên dựa vào thứ tự đầu vào nếu dữ liệu có thể được xử lý song song hoặc sắp xếp lại.

**Tự luyện:** Tìm dòng có `quantity` lớn nhất; khi hai dòng bằng nhau, chọn `orderId` nhỏ hơn theo thứ tự từ điển. Trả `undefined` với danh sách rỗng.

## 5. Gom nhóm: accumulator không nhất thiết là một con số

**Grouping** chia đầu vào thành các tập theo một khóa. Mỗi dòng có thể được xếp vào nhóm `category`, rồi cả nhóm được tính tổng hoặc tiếp tục xử lý.

Một kết quả có thể là:

```text
book       -> [O-01, O-03]
stationery -> [O-02]
gift       -> [O-04]
```

Nếu dùng `Map<string, Line[]>`, reducer phải lấy nhóm hiện tại, bổ sung dòng mới và cập nhật khóa tương ứng. Phiên bản **giữ accumulator cũ không đổi** như sau:

```ts
function groupByCategory(
  input: ReadonlyArray<Line>,
): ReadonlyMap<string, ReadonlyArray<Line>> {
  return input.reduce<ReadonlyMap<string, ReadonlyArray<Line>>>(
    (groups, line) => {
      const next = new Map(groups);
      const previousItems = groups.get(line.category) ?? [];
      next.set(line.category, [...previousItems, line]);
      return next;
    },
    new Map<string, ReadonlyArray<Line>>(),
  );
}

const groups = groupByCategory(lines);
// groups.get("book") có O-01 và O-03
// groups.get("missing") === undefined
```

Mỗi bước tạo `Map` mới và mảng mới cho nhóm vừa cập nhật; kết quả tích lũy trước bước đó không bị sửa. `ReadonlyMap` và `ReadonlyArray` thể hiện **ý định chỉ đọc khi kiểm tra kiểu**, nhưng TypeScript không tự biến `Map` và các đối tượng thành bất biến lúc chạy.

Nếu không cần giữ toàn bộ dòng của từng nhóm, ta có thể **gom nhóm trực tiếp thành thống kê** để giảm bộ nhớ:

```ts
type CategoryStats = Readonly<{
  lineCount: number;
  amountVnd: number;
}>;

function summarizeCategories(
  input: ReadonlyArray<Line>,
): ReadonlyMap<string, CategoryStats> {
  return input.reduce<ReadonlyMap<string, CategoryStats>>(
    (groups, line) => {
      const previous = groups.get(line.category) ?? {
        lineCount: 0,
        amountVnd: 0,
      };

      const next = new Map(groups);
      next.set(line.category, {
        lineCount: previous.lineCount + 1,
        amountVnd: previous.amountVnd + line.amountVnd,
      });
      return next;
    },
    new Map<string, CategoryStats>(),
  );
}

const categoryStats = summarizeCategories(lines);
// book       -> { lineCount: 2, amountVnd: 365000 }
// stationery -> { lineCount: 1, amountVnd: 45000 }
// gift       -> { lineCount: 1, amountVnd: 0 }
```

Khi thống kê theo nhóm, phải xác định **khóa** và **đại lượng** độc lập. Ví dụ, `lineCount` có nghĩa là số dòng trong nhóm, không nhất thiết là tổng `quantity` của nhóm. Muốn đếm số sản phẩm trong nhóm thì tích lũy `totalQuantity` bằng `line.quantity`.

### Góc nhìn về hiệu năng và đột biến cục bộ

Hai cách dùng `new Map(groups)` ở trên dễ suy luận vì từng trạng thái được giữ nguyên, nhưng việc sao chép toàn bộ bảng khóa ở mỗi bước có chi phí. Với `n` dòng và `k` nhóm, sao chép `Map` có thể tốn đến `O(nk)` thao tác; sao chép mảng nhóm còn có chi phí phụ thuộc độ lớn mỗi nhóm, tệ nhất lên tới `O(n²)` khi mọi dòng nằm trong cùng nhóm.

Nếu yêu cầu xử lý lượng lớn dữ liệu, ta có thể dùng **đột biến cục bộ được kiểm soát** bên trong hàm:

```ts
function summarizeCategoriesFast(
  input: ReadonlyArray<Line>,
): ReadonlyMap<string, CategoryStats> {
  const result = input.reduce<Map<string, CategoryStats>>(
    (groups, line) => {
      const prev = groups.get(line.category) ?? {
        lineCount: 0,
        amountVnd: 0,
      };

      groups.set(line.category, {
        lineCount: prev.lineCount + 1,
        amountVnd: prev.amountVnd + line.amountVnd,
      });
      return groups;
    },
    new Map<string, CategoryStats>(),
  );

  return result;
}
```

Reducer này **có sửa accumulator**, nên bản thân từng callback không thuần. Tuy vậy, `Map` được tạo mới trong lời gọi và không sửa dữ liệu nguồn hoặc trạng thái chia sẻ từ bên ngoài. Với các giả định đó, toàn hàm cho kết quả dữ liệu tương đương cùng đầu vào; hiệu năng trung bình của thao tác `Map` thường giúp đưa việc gom thống kê về `O(n)` thời gian và `O(k)` bộ nhớ bổ sung. `ReadonlyMap` chỉ bảo vệ tại mức kiểu; nếu cần bảo đảm bất biến lúc chạy, phải kiểm soát việc phơi bày đối tượng có thể sửa hoặc cung cấp giao diện không cho sửa.

Hai phiên bản phục vụ **hai yêu cầu thiết kế khác nhau**. Việc chọn phiên bản nào dựa vào tính minh bạch trạng thái, mức tải thực tế và hợp đồng bất biến của ứng dụng. Đừng kết luận “có `reduce` thì chắc chắn thuần”: tính thuần phụ thuộc **hành vi callback**, không phụ thuộc tên API.

`Map` còn tránh được một số rắc rối về khóa đặc biệt như `"__proto__"` khi dùng object thường làm bảng nhóm. Nếu chọn `Record<string, ...>`, phải chủ động xử lý khóa và cấu trúc prototype theo đặc điểm dữ liệu.

**Tự luyện:** Tạo thống kê theo `category` gồm `lineCount`, `totalQuantity` và `amountVnd`. Với `book`, kết quả phải có `lineCount = 2`, `totalQuantity = 3` và `amountVnd = 365_000`.

## 6. Gộp nhiều phép thống kê trong một fold

Ta đã biết cách đếm, cộng tổng và tìm phần tử lớn nhất. Một báo cáo thường cần **tất cả kết quả cùng lúc**. Thay vì chạy nhiều `reduce`, ta dùng accumulator là một “bản tóm tắt”:

```ts
type Summary = Readonly<{
  lineCount: number;
  activeLineCount: number;
  totalQuantity: number;
  amountVnd: number;
  maxLine: Line | undefined;
}>;

const initial: Summary = {
  lineCount: 0,
  activeLineCount: 0,
  totalQuantity: 0,
  amountVnd: 0,
  maxLine: undefined,
};

function addLine(acc: Summary, line: Line): Summary {
  const nextMax =
    acc.maxLine === undefined ||
    line.amountVnd > acc.maxLine.amountVnd
      ? line
      : acc.maxLine;

  return {
    lineCount: acc.lineCount + 1,
    activeLineCount: acc.activeLineCount + (line.quantity > 0 ? 1 : 0),
    totalQuantity: acc.totalQuantity + line.quantity,
    amountVnd: acc.amountVnd + line.amountVnd,
    maxLine: nextMax,
  };
}

const summary = lines.reduce(addLine, initial);
// lineCount: 4
// activeLineCount: 3
// totalQuantity: 6
// amountVnd: 410000
// maxLine: O-01
```

Hàm `addLine` là **pure function** với dữ liệu đã được xác thực: từ cùng `acc` và `line`, nó trả kết quả như nhau, không sửa tham số. Trong ứng dụng, có thể kiểm thử trực tiếp bước này mà không phải thiết lập mạng, cơ sở dữ liệu hay đồng hồ.

Đổi lại, một accumulator rất lớn sẽ khó đọc nếu tất cả chính sách bị trộn chung. Hãy đặt tên ý nghĩa cho từng trường, tách những hàm cập nhật nhỏ khi cần và giữ các phép tính nhất quán. Tập hợp một lượt duyệt chỉ có lợi khi các số liệu thực sự thuộc cùng báo cáo hoặc cùng luồng dữ liệu.

### Diễn giải bằng bất biến của fold

Sau khi xử lý `k` dòng, `summary` phải bằng thống kê tính trên **đúng k dòng đầu**. Có thể phát biểu riêng cho từng trường:

- `lineCount` là số dòng đã đọc.
- `activeLineCount` là số dòng đã đọc có số lượng dương.
- `totalQuantity` là tổng số lượng của các dòng đã đọc.
- `amountVnd` là tổng tiền của các dòng đã đọc.
- `maxLine` là một dòng có tiền lớn nhất trong phần đã đọc, hoặc `undefined` nếu phần đã đọc rỗng; khi bằng nhau, giữ dòng gặp trước.

Những bất biến ấy là “hợp đồng” để thiết kế và đánh giá reducer.

## 7. Vì sao giá trị khởi tạo quan trọng?

Tham số `initialValue` quyết định kết quả trên dãy rỗng và kiểu kết quả muốn thu được.

```ts
const empty: ReadonlyArray<Line> = [];

const count = empty.reduce((acc) => acc + 1, 0);
// 0

const sum = empty.reduce((acc, line) => acc + line.amountVnd, 0);
// 0

const max = empty.reduce<Line | undefined>(
  (best, line) =>
    best === undefined || line.amountVnd > best.amountVnd ? line : best,
  undefined,
);
// undefined
```

Nếu gọi `[].reduce(step)` **không có giá trị khởi tạo**, JavaScript ném `TypeError`. Với mảng không rỗng và không truyền seed, `reduce` lấy phần tử đầu làm accumulator rồi bắt đầu callback từ phần tử thứ hai; lựa chọn này dễ làm kiểu dữ liệu và trường hợp rỗng trở nên khó kiểm soát. Trong học tập và mã nghiệp vụ, **truyền seed rõ ràng** thường giúp hợp đồng dễ hiểu hơn.

Các quy tắc lựa chọn seed:

| Mục tiêu | Seed phù hợp | Kết quả với dãy rỗng |
| --- | --- | --- |
| Đếm | `0` | `0` |
| Tổng | `0` | `0` |
| Tích | `1` | `1` |
| Ghép chuỗi | `""` | `""` |
| Thu thập vào mảng | `[]` | `[]` |
| Gom nhóm | `new Map()` | Map rỗng |
| Tìm một bản ghi cực trị | `undefined` | Không có bản ghi |
| Trung bình | `{ count: 0, sum: 0 }` | Không xác định khi đếm bằng 0 |

Chọn seed là một **quyết định ngữ nghĩa**, không chỉ để làm vừa cú pháp.

## 8. Fold trái, fold phải và tính kết hợp

`reduce` duyệt mảng từ trái sang phải. `reduceRight` duyệt từ phải sang trái. Với phép cộng các số nguyên trong phạm vi an toàn, kết quả tổng không đổi; với phép trừ hoặc ghép cấu trúc có thứ tự, kết quả có thể khác:

```ts
const values = [1, 2, 3];

const left = values.reduce((acc, value) => acc - value, 0);
// ((0 - 1) - 2) - 3 = -6

const right = values.reduceRight((acc, value) => value - acc, 0);
// 1 - (2 - (3 - 0)) = 2
```

Điều này cho thấy **thứ tự và cách kết hợp phép toán** quan trọng. Trong ngôn ngữ lý thuyết, một phép gộp có **tính kết hợp** (*associativity*) khi:

```text
combine(combine(a, b), c) = combine(a, combine(b, c))
```

Nếu thêm một **phần tử đơn vị** (*identity*), chẳng hạn `0` đối với cộng, ta có cấu trúc gọi là **monoid**. Tư duy này rất hữu ích để thiết kế phép gấp có thể gộp kết quả từng phần:

```ts
type PartialTotals = Readonly<{
  lineCount: number;
  amountVnd: number;
}>;

const emptyTotals: PartialTotals = {
  lineCount: 0,
  amountVnd: 0,
};

function mergeTotals(
  left: PartialTotals,
  right: PartialTotals,
): PartialTotals {
  return {
    lineCount: left.lineCount + right.lineCount,
    amountVnd: left.amountVnd + right.amountVnd,
  };
}
```

Nếu thống kê mỗi lô dữ liệu thành `PartialTotals`, ta có thể hợp nhất các lô bằng `mergeTotals`. Cách gộp này đúng trong mô hình số nguyên khi **không tràn phạm vi số nguyên an toàn**. Ngược lại, phép trừ không có tính kết hợp nên không thể tùy tiện chia lô và gộp lại. Số thực dấu phẩy động cũng có vấn đề làm tròn: phép cộng `number` không đảm bảo kết hợp tuyệt đối ở mức bit, dù công thức toán học có tính kết hợp.

**Cực trị** có thể gộp giữa các lô nếu thống nhất tiêu chí và quy tắc xử lý bằng nhau. Nếu cần “phần tử xuất hiện đầu tiên trong toàn bộ dãy”, việc gộp lô phải giữ **thứ tự nguồn**; không thể xử lý thứ tự tùy ý mà vẫn mong quy tắc chọn đầu tiên được giữ.

### Fold, Functor và Monad ở đâu trong bài toán này?

Các khái niệm cùng sống trong mô hình lập trình hàm nhưng làm việc khác nhau:

- `map` (tư duy Functor) **biến đổi từng giá trị** trong cấu trúc: từ `Line[]` sang `number[]` mà vẫn là mảng.
- `flatMap` kết nối các phép biến đổi có kết quả là cấu trúc lồng: từ mỗi đơn hàng ra nhiều dòng hàng, rồi làm phẳng một tầng.
- `fold/reduce` **tóm gọn cả cấu trúc** thành một giá trị tích lũy, ví dụ một số, một kết quả có thể thiếu hoặc một bảng nhóm.

Ví dụ `lines.map(line => line.amountVnd)` cho ra mảng số, rồi `reduce` cộng chúng lại. Ta có thể gộp hai bước thành `lines.reduce((sum, line) => sum + line.amountVnd, 0)` để không tạo mảng trung gian. Đây là một quyết định biểu diễn và hiệu năng; nó không làm thay đổi khái niệm về tác dụng phụ.

## 9. Từ mảng sang luồng dữ liệu và thiết kế ứng dụng

Phép gấp không bị giới hạn bởi mảng. Về mô hình, ta chỉ cần một nguồn phát tuần tự các phần tử và một quy tắc tích lũy. TypeScript có thể diễn tả điều này qua `Iterable<T>`:

```ts
function foldIterable<A, B>(
  source: Iterable<A>,
  seed: B,
  step: (acc: B, item: A) => B,
): B {
  let acc = seed;
  for (const item of source) {
    acc = step(acc, item);
  }
  return acc;
}

function* prices(): Generator<number> {
  yield 100_000;
  yield 25_000;
  yield 50_000;
}

const priceTotal = foldIterable(prices(), 0, (sum, value) => sum + value);
// 175_000
```

`foldIterable` tiêu thụ nguồn khi được gọi. Generator tạo phần tử theo nhu cầu, nhưng việc **gấp toàn bộ dãy** vẫn là thao tác *terminal*, cần đọc hết đầu vào hữu hạn để trả kết quả. Với luồng vô hạn, fold để tính tổng cuối cùng sẽ không kết thúc, trừ khi có điều kiện dừng hoặc một cơ chế cắt luồng riêng.

Nếu dữ liệu được nhận bất đồng bộ từ API hoặc stream, có thể áp dụng cùng tư duy với `AsyncIterable` và `for await...of`, nhưng phần đọc I/O nên được quản lý ở ranh giới ứng dụng. Hàm reducer dùng để tính nghiệp vụ nên tránh đọc trạng thái toàn cục, gửi request hay ghi log tại mỗi phần tử. Khi đó ta dễ tái chạy trên dữ liệu cố định và kiểm thử từng quy tắc.

### Chọn công cụ theo dữ liệu và yêu cầu

| Bài toán | Cách biểu diễn thích hợp | Lưu ý |
| --- | --- | --- |
| Đếm mọi phần tử của mảng | `array.length` | Trực tiếp nhất |
| Đếm theo điều kiện | `reduce` hoặc `filter(...).length` | Một lượt duyệt hoặc ưu tiên dễ đọc |
| Cộng tổng | `reduce(..., 0)` | Xác thực kiểu số và giới hạn |
| Tìm lớn nhất/nhỏ nhất | `reduce` với `undefined` | Quy tắc tie-break và dữ liệu rỗng |
| Gom nhóm giữ mọi phần tử | `reduce` vào `Map<K, T[]>` | Bộ nhớ tăng theo số phần tử |
| Gom thống kê theo khóa | `reduce` vào `Map<K, Stats>` | Chỉ cần trạng thái theo nhóm |
| Tổng hợp nhiều chỉ số | `reduce` vào một `Summary` | Giữ reducer có ý nghĩa rõ ràng |
| Dữ liệu dài hoặc tạo theo yêu cầu | Fold trên `Iterable` | Fold vẫn tiêu thụ dữ liệu để có kết quả |
| Vòng lặp nhạy hiệu năng | `for...of` hoặc cập nhật cục bộ | Đo đạc để chọn cấu trúc phù hợp |

Có thể xem `reduce` là cơ chế **sắp xếp việc tích lũy**, còn đối tượng thống kê, các quy tắc tính tiền và các phép so sánh mới là **nội dung nghiệp vụ**. Phong cách hàm mạnh nhất khi làm cho phần nghiệp vụ ấy rõ ràng, dễ kiểm thử và kiểm soát được tác dụng phụ.

## 10. Bài thực hành tổng hợp: báo cáo doanh thu theo danh mục

**Yêu cầu:** Với đầu vào `lines`, tạo báo cáo gồm tổng số dòng, số dòng hoạt động, tổng số lượng, tổng tiền, dòng tiền lớn nhất và thống kê theo danh mục. Đầu vào giữ nguyên sau khi tính.

Một thiết kế thực dụng có thể dùng hai phép gấp nhỏ với trách nhiệm rõ ràng:

```ts
const overall = lines.reduce(addLine, initial);
const byCategory = summarizeCategories(lines);

const report = {
  overall,
  byCategory,
};
```

Đối chiếu với dữ liệu mẫu:

| Chỉ số | Giá trị mong đợi |
| --- | --- |
| Số dòng | `4` |
| Dòng hoạt động | `3` |
| Tổng số lượng | `6` |
| Tổng tiền | `410_000 VND` |
| Dòng có tiền lớn nhất | `O-01` (`240_000 VND`) |
| Nhóm book | `2` dòng, `365_000 VND` |
| Nhóm stationery | `1` dòng, `45_000 VND` |
| Nhóm gift | `1` dòng, `0 VND` |

Để tự kiểm tra sâu hơn, hãy lần lượt thay đổi dữ liệu:

1. **Mảng rỗng:** Tổng và số đếm về `0`, cực trị là `undefined`, bảng nhóm rỗng; không phát sinh lỗi.
2. **Hai dòng cùng cực đại:** Quy tắc `>` hiện tại giữ dòng xuất hiện trước; hãy làm rõ nếu muốn tiêu chí khác.
3. **Một danh mục có rất nhiều dòng:** So sánh số lượng bản sao khi dùng `new Map(groups)` với phiên bản đột biến cục bộ.
4. **Đổi thứ tự các dòng:** Tổng, số đếm và tổng tiền theo nhóm không đổi; thứ tự các dòng trong nhóm có thể đổi, và cực trị đồng hạng có thể chọn dòng khác.
5. **Dòng không hợp lệ:** Quyết định nơi báo lỗi nếu `quantity` âm, `amountVnd` không phải số nguyên hoặc tổng vượt phạm vi an toàn. Đừng để reducer âm thầm che giấu dữ liệu sai.
6. **Thêm metric trung bình:** Hãy tính doanh thu trung bình trên **dòng hoạt động**, phân biệt với trung bình trên mọi dòng, và xử lý trường hợp không có dòng hoạt động.

### Câu hỏi kiểm tra hiểu biết

- Tại sao `reduce` cần một seed, và seed nào hợp lý khi tìm một **bản ghi** lớn nhất?
- Sự khác nhau giữa “đếm dòng”, “đếm dòng thỏa điều kiện” và “cộng số lượng” là gì?
- Bất biến của accumulator giúp chứng minh tính đúng đắn của reducer thế nào?
- Vì sao việc tạo `Map` và mảng mới trong mỗi bước giúp giữ trạng thái cũ, nhưng có thể tốn tài nguyên?
- Khi reducer sửa một accumulator cục bộ, cần điều kiện nào để hành vi của **toàn hàm** vẫn dễ dự đoán và không làm thay đổi dữ liệu đầu vào?
- Tại sao thống kê `{ sum, count }` thích hợp để gộp trung bình từ các lô, còn lấy trung bình trực tiếp của các trung bình thì có thể sai?
- Điều kiện nào cho phép hợp nhất kết quả fold từ nhiều phần dữ liệu mà không làm đổi ý nghĩa?

Khi trả lời và tự cài đặt được các trường hợp trên, bạn đã nắm được cách nhìn **đếm, tổng, cực trị và gom nhóm như các biến thể của một phép gấp**. Đây là nền tảng để chuyển từ xử lý danh sách nhỏ sang thiết kế luồng tổng hợp dữ liệu: biểu diễn rõ trạng thái, xác định phép kết hợp, kiểm soát trường hợp rỗng và đặt tác dụng phụ tại ranh giới phù hợp.
