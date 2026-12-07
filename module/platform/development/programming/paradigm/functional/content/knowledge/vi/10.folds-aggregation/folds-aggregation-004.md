# Phân biệt fold, reduce và tích lũy có thay đổi bộ chứa

Khi học lập trình hàm (*functional programming*), ta thường gặp một phép xử lý quen thuộc: đi qua một tập dữ liệu, cập nhật kết quả trung gian sau mỗi phần tử, rồi trả về kết quả cuối cùng. Trong tài liệu lý thuyết, phép xử lý này thường được gọi là **fold** (phép gấp). Trong JavaScript/TypeScript, ta thường thực hiện nó bằng phương thức **`reduce`**. Tuy nhiên, dùng `reduce` không có nghĩa callback phải thuần khiết: callback vẫn có thể **sửa trực tiếp bộ chứa tích lũy** (`push`, `set`, gán thuộc tính) hoặc sửa cả dữ liệu đầu vào.

Ba điều cần phân biệt là **mô hình trừu tượng** (fold), **API cụ thể** (reduce), và **chiến lược quản lý trạng thái** (tạo bộ tích lũy mới hay thay đổi bộ chứa hiện có). Phân biệt được chúng giúp đọc code chính xác, kiểm soát tác dụng phụ và chọn cách triển khai phù hợp về hiệu năng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả fold dưới dạng giá trị đầu, bước kết hợp và kết quả; hiểu vì sao `Array.prototype.reduce()` là một cách triển khai fold trái.
2. Phân biệt `foldLeft`/`foldRight`, `reduce`/`reduceRight`, tác dụng của giá trị khởi tạo và trường hợp tập rỗng.
3. Nhận ra sự khác nhau giữa tích lũy bất biến, thay đổi **bộ tích lũy cục bộ** và thay đổi **đầu vào hoặc trạng thái chia sẻ**.
4. Viết ví dụ TypeScript gộp dữ liệu theo cả hai chiến lược, đánh giá tính thuần khiết, việc chia sẻ tham chiếu và chi phí sao chép.
5. Chọn `map`, `filter`, `reduce`, `for...of` hoặc kỹ thuật khác theo mục đích, tránh dùng API chỉ vì cú pháp trông giống lập trình hàm.

## 1. Fold là mô hình; reduce là một API; mutation là một lựa chọn

Cho dãy phần tử `[x1, x2, ..., xn]`, một **fold trái** bắt đầu bằng giá trị `seed`, sau đó lần lượt áp dụng một hàm kết hợp `step`:

```text
acc0 = seed
acc1 = step(acc0, x1)
acc2 = step(acc1, x2)
...
accn = step(acc(n-1), xn)
```

Kết quả là `accn`. Đó là một *mẫu tính toán*, độc lập với ngôn ngữ và cấu trúc chứa: có thể dùng để tính tổng, đếm, kết hợp chuỗi, thống kê, tạo từ điển, xây dựng cây, hoặc mang trạng thái khi duyệt dữ liệu.

Trong JavaScript/TypeScript, `Array.prototype.reduce` triển khai quá trình duyệt **từ trái sang phải** và truyền bộ tích lũy giữa các bước:

```ts
const values = [4, 7, 2];

const sum = values.reduce(
  (accumulator, value) => accumulator + value,
  0,
);

console.log(sum); // 13
```

| Bước | Phần tử | `accumulator` trước | `accumulator` sau |
| --- | ---: | ---: | ---: |
| Khởi tạo | — | — | 0 |
| 1 | 4 | 0 | 4 |
| 2 | 7 | 4 | 11 |
| 3 | 2 | 11 | 13 |

Ở ví dụ này, mỗi bước tạo ra một **giá trị số** mới; không có bộ chứa nào bị sửa trực tiếp. Nhưng `reduce` chỉ quy định cách gọi callback và chuyển giá trị trả về sang lần lặp kế tiếp, **không bắt callback phải tạo một đối tượng mới**.

| Khái niệm | Trả lời câu hỏi nào? | Bản chất |
| --- | --- | --- |
| Fold | “Tính kết quả bằng cách gấp các phần tử như thế nào?” | Mô hình trừu tượng của phép tích lũy |
| `reduce` | “Dùng phương thức nào trên mảng JavaScript?” | API của mảng, thường tương ứng fold trái khi có `initialValue` |
| `reduceRight` | “Duyệt mảng theo hướng nào?” | API duyệt từ phần tử cuối về đầu |
| Tích lũy bất biến | “Ở mỗi bước, có tạo giá trị tích lũy mới không?” | Cách quản lý trạng thái, tránh sửa bộ tích lũy trước đó |
| Tích lũy bằng mutation | “Có sửa bộ chứa tích lũy hiện tại không?” | Cách triển khai `push`, `set`, gán thuộc tính... |

**Một vòng `for...of` vẫn có thể thực hiện fold** về mặt thuật toán. **Một lời gọi `reduce` vẫn có thể gây tác dụng phụ**. Cú pháp và phong cách thiết kế là hai chiều độc lập.

## 2. Kiểu dữ liệu của phần tử và bộ tích lũy có thể khác nhau

Trong một fold tổng quát, kiểu phần tử là `A` và kiểu kết quả tích lũy là `B`:

```ts
function foldLeft<A, B>(
  items: readonly A[],
  seed: B,
  step: (acc: B, item: A) => B,
): B {
  return items.reduce(step, seed);
}
```

Ở đây `B` không nhất thiết là `A`. Chẳng hạn, đầu vào là chuỗi nhưng đầu ra là tổng số ký tự:

```ts
const words = ['fold', 'reduce', 'lambda'];

const length = foldLeft(
  words,
  0,
  (sum, word) => sum + word.length,
);

console.log(length); // 16
```

Hoặc đầu vào là số và đầu ra là một cấu trúc thống kê:

```ts
type Stats = Readonly<{ count: number; sum: number }>;

const stats = [4, 7, 2].reduce<Stats>(
  (acc, value) => ({
    count: acc.count + 1,
    sum: acc.sum + value,
  }),
  { count: 0, sum: 0 },
);

// { count: 3, sum: 13 }
const average = stats.count === 0 ? undefined : stats.sum / stats.count;
```

Hàm bước ở đây nhận một `Stats` và một `number`, rồi trả về `Stats` mới. Kiểu tích lũy có thể giàu thông tin hơn kiểu từng phần tử; đó là một lý do fold có thể thực hiện nhiều phép tổng hợp trong một lượt duyệt.

### Giá trị khởi tạo không phải chi tiết phụ

Giá trị `seed` định nghĩa cách xử lý **đầu vào rỗng** và ảnh hưởng đến ý nghĩa toàn bộ phép gấp:

```ts
const empty: number[] = [];

empty.reduce((sum, value) => sum + value, 0);          // 0
empty.reduce((product, value) => product * value, 1); // 1
empty.reduce((sum, value) => sum + value);             // TypeError
```

Khi **không truyền `initialValue`**, `reduce` dùng phần tử *có mặt* đầu tiên của mảng làm giá trị tích lũy ban đầu và bắt đầu callback từ phần tử tiếp theo. Với mảng rỗng hoặc không có phần tử thực sự (mảng thưa chỉ có “lỗ”), cách gọi này ném `TypeError`. Khi có `initialValue`, callback bắt đầu từ phần tử hiện có đầu tiên và tập rỗng cho kết quả chính là `initialValue`.

Khác biệt đó quan trọng khi tích lũy ra kiểu khác kiểu phần tử: hãy **truyền `initialValue` tường minh** và chọn kiểu `B` phù hợp.

Trong đại số, nhiều phép tích lũy có **phần tử đơn vị** (*identity*), như `0` cho phép cộng, `1` cho phép nhân, chuỗi rỗng cho ghép chuỗi và danh sách rỗng cho phép nối danh sách. Một phần tử đơn vị làm cho việc gấp tập rỗng có nghĩa; nhưng không phải mọi phép kết hợp đều có một giá trị đơn vị thích hợp.

## 3. Fold trái và fold phải: hướng duyệt và vị trí tham số

Hai cách gấp thường gặp là:

```text
foldLeft(step, z, [a, b, c])
= step(step(step(z, a), b), c)

foldRight(step, z, [a, b, c])
= step(a, step(b, step(c, z)))
```

Biểu thức thứ hai dùng quy ước `step(item, acc)`, trong khi biểu thức thứ nhất dùng `step(acc, item)`.

Ta có thể biểu diễn hai cách này bằng JavaScript:

```ts
function foldLeft<A, B>(
  xs: readonly A[],
  seed: B,
  step: (acc: B, item: A) => B,
): B {
  return xs.reduce(step, seed);
}

function foldRight<A, B>(
  xs: readonly A[],
  seed: B,
  step: (item: A, acc: B) => B,
): B {
  return xs.reduceRight((acc, item) => step(item, acc), seed);
}

const xs = [1, 2, 3];

foldLeft(xs, 0, (acc, x) => acc - x);  // ((0 - 1) - 2) - 3 = -6
foldRight(xs, 0, (x, acc) => x - acc); // 1 - (2 - (3 - 0)) = 2
```

Phép trừ cho kết quả khác nhau do **không có tính kết hợp** (*associativity*). Với phép cộng các số nguyên trong phạm vi an toàn, hướng gấp thường không làm thay đổi kết quả toán học; nhưng thứ tự vẫn quan trọng với các phép biến đổi nhạy thứ tự hoặc có tác dụng phụ. Với số thực máy tính, ngay cả phép cộng cũng có thể khác kết quả do sai số dấu phẩy động khi đổi nhóm phép tính.

**Cẩn thận với chữ ký callback:** `Array.prototype.reduceRight` vẫn gọi callback theo dạng `(accumulator, currentValue, currentIndex, array)`. Nó duyệt phần tử theo hướng ngược, nhưng **không tự đảo vị trí đối số** để thành `step(item, acc)` như ký hiệu fold phải trong nhiều tài liệu. Bộ bọc `foldRight` ở trên đã hoán đổi hai tham số một cách tường minh.

### Có thể gấp vô hạn bằng `reduceRight` không?

Không. Mảng JavaScript là cấu trúc hữu hạn và `reduce`/`reduceRight` xử lý callback một cách **eager** (thực thi ngay), đi qua các phần tử hiện có trong phạm vi duyệt. Trong các ngôn ngữ có đánh giá lười (*lazy evaluation*), một dạng `foldr` với tham số kết quả đuôi được trì hoãn có thể cho phép xử lý các cấu trúc lười hoặc vô hạn khi hàm kết hợp không cần đến phần còn lại. Tính chất này **không xuất hiện tự động** khi dùng `Array.reduceRight` trong JavaScript.

Nếu muốn dừng ngay khi tìm thấy phần tử, thông thường `find`, `some`, `every` hoặc vòng lặp có `break` rõ nghĩa hơn. `reduce` không có cơ chế `break` thông thường để dừng callback sớm.

## 4. Tích lũy có thay đổi bộ chứa trong `reduce`

Xét mục tiêu biến danh sách số thành danh sách bình phương. Đây là cách dùng `reduce` với **bộ chứa mảng có thể thay đổi**:

```ts
const squares = [1, 2, 3].reduce<number[]>(
  (acc, number) => {
    acc.push(number * number);
    return acc;
  },
  [],
);

console.log(squares); // [1, 4, 9]
```

`acc.push(...)` sửa **chính mảng đang được dùng làm tích lũy**. `return acc` chuyển **cùng tham chiếu** đó vào lượt kế tiếp. Đoạn code đúng về kết quả nhưng callback không thuần khiết nếu xem bộ tích lũy là đối tượng đầu vào của callback.

So sánh phiên bản mỗi bước tạo mảng mới:

```ts
const squares = [1, 2, 3].reduce<number[]>(
  (acc, number) => [...acc, number * number],
  [],
);

// [1, 4, 9]
```

Mỗi bước trả về một mảng mới, giữ nguyên mảng tích lũy trước đó. Tuy nhiên, vì sao chép toàn bộ mảng đang lớn dần tại mỗi bước, tổng số phần tử bị sao chép tăng theo bậc **O(n²)** cho `n` phần tử. Phép `push` trên một mảng được tạo mới bên trong hàm thường có chi phí thêm phần tử **O(1) trung bình**, nên toàn bộ vòng lặp xấp xỉ **O(n)**. Nếu mục đích chỉ là biến đổi một phần tử thành một phần tử, cách diễn đạt rõ và hiệu quả hơn thường là:

```ts
const squares = [1, 2, 3].map((number) => number * number);
```

### Ba loại thay đổi trạng thái cần tách bạch

**1. Thay đổi bộ tích lũy cục bộ, tạo mới trong mỗi lần gọi:**

```ts
function squareList(input: readonly number[]): number[] {
  const result: number[] = [];
  for (const number of input) result.push(number * number);
  return result;
}
```

`result` được tạo mới trong hàm, không có bên ngoài cùng tham chiếu với nó trong khi hàm chạy; `input` giữ nguyên. Hàm có thể **cho hành vi thuần khiết ở ranh giới quan sát được**: cùng dữ liệu đầu vào cho cùng danh sách giá trị đầu ra, không thay đổi trạng thái bên ngoài. Việc dùng biến cục bộ hoặc `push` tự thân không làm hỏng hợp đồng quan sát được ấy. Dù vậy, kết quả là một mảng có thể sửa về sau; nếu ứng dụng cần bất biến lâu dài, phải thêm quy ước hoặc cơ chế bảo vệ thích hợp.

**2. Sửa bộ tích lũy do bên ngoài cung cấp hoặc dùng chung:**

```ts
const shared: number[] = [];

function collect(input: readonly number[]): number[] {
  return input.reduce((acc, number) => {
    acc.push(number);
    return acc;
  }, shared);
}

collect([1]); // shared trở thành [1]
collect([2]); // shared trở thành [1, 2]
```

Hàm `collect` mang **tác dụng phụ quan sát được**, đồng thời kết quả lần gọi sau phụ thuộc lịch sử trước đó. Hãy khởi tạo bộ tích lũy **bên trong mỗi lần gọi** nếu muốn các lời gọi độc lập.

**3. Sửa chính phần tử hoặc mảng đầu vào:**

```ts
type Item = { price: number };

function applyTaxInPlace(items: Item[]): number {
  return items.reduce((sum, item) => {
    item.price = Math.round(item.price * 1.1);
    return sum + item.price;
  }, 0);
}
```

Ở đây `item.price` bị sửa. Các nơi khác giữ tham chiếu đến `items` hoặc `item` sẽ quan sát thấy thay đổi; gọi lại `applyTaxInPlace` tiếp tục cộng thuế lên dữ liệu đã thay đổi. Ngay cả khi biến `items` được khai báo bằng `const`, các đối tượng bên trong vẫn có thể bị sửa.

Ba cách trên **không tương đương về ngữ nghĩa**. Đặc biệt, `reduce` không hề ngăn tác dụng phụ; `Readonly` trong TypeScript chủ yếu giúp kiểm tra kiểu khi biên dịch, không phải cơ chế đóng băng đối tượng lúc chạy.

## 5. Ví dụ thực tế: tổng hợp doanh thu theo nhóm hàng

Giả sử dữ liệu đã được kiểm tra hợp lệ ở ranh giới vào hệ thống. Mỗi dòng bán hàng thuộc nhóm `book` hoặc `tool`, có đơn giá nguyên theo đơn vị nhỏ nhất của tiền tệ và số lượng nguyên không âm. Cần tính số dòng, tổng tiền và tổng tiền theo nhóm. Giả định không có vấn đề vượt phạm vi số nguyên an toàn; hệ thống thực cần xác thực điều đó.

```ts
type Group = 'book' | 'tool';

type Sale = Readonly<{
  group: Group;
  unitCents: number;
  quantity: number;
}>;

type Summary = Readonly<{
  lineCount: number;
  totalCents: number;
  byGroup: Readonly<Record<Group, number>>;
}>;

const sales: readonly Sale[] = [
  { group: 'book', unitCents: 800, quantity: 2 },
  { group: 'tool', unitCents: 500, quantity: 1 },
  { group: 'book', unitCents: 300, quantity: 3 },
];
```

Kết quả mong muốn là `lineCount = 3`, `totalCents = 3000`, `byGroup = { book: 2500, tool: 500 }`.

### 5.1. Fold với bộ tích lũy bất biến ở mỗi bước

```ts
function summarizeImmutable(items: readonly Sale[]): Summary {
  return items.reduce<Summary>(
    (acc, item) => {
      const lineCents = item.unitCents * item.quantity;

      return {
        lineCount: acc.lineCount + 1,
        totalCents: acc.totalCents + lineCents,
        byGroup: {
          ...acc.byGroup,
          [item.group]: acc.byGroup[item.group] + lineCents,
        },
      };
    },
    {
      lineCount: 0,
      totalCents: 0,
      byGroup: { book: 0, tool: 0 },
    },
  );
}

console.log(summarizeImmutable(sales));
// { lineCount: 3, totalCents: 3000, byGroup: { book: 2500, tool: 500 } }
```

Trong callback không có ghi vào `acc` hoặc `item`. Mỗi bước tạo một `Summary` mới, gồm một đối tượng `byGroup` mới; dữ liệu cũ giữ nguyên. Đây là kiểu fold dễ áp dụng suy luận dựa trên đầu vào/đầu ra và tính trong suốt tham chiếu (*referential transparency*).

Vì `byGroup` trong ví dụ chỉ có **hai khóa cố định**, sao chép đối tượng này có chi phí nhỏ, không tăng theo số dòng. Với bộ chứa có thể tăng thành hàng chục nghìn khóa, sao chép toàn bộ bộ chứa mỗi bước lại là vấn đề lớn: cần cân nhắc cấu trúc dữ liệu bất biến có chia sẻ cấu trúc (*persistent data structure*) hoặc kỹ thuật tích lũy cục bộ.

### 5.2. Reduce với bộ tích lũy có thể thay đổi

```ts
function summarizeMutable(items: readonly Sale[]): Summary {
  return items.reduce(
    (acc, item) => {
      const lineCents = item.unitCents * item.quantity;

      acc.lineCount += 1;
      acc.totalCents += lineCents;
      acc.byGroup[item.group] += lineCents;

      return acc;
    },
    {
      lineCount: 0,
      totalCents: 0,
      byGroup: { book: 0, tool: 0 },
    },
  );
}

console.log(summarizeMutable(sales));
// { lineCount: 3, totalCents: 3000, byGroup: { book: 2500, tool: 500 } }
```

Mỗi lượt callback sửa chính đối tượng `acc` đã nhận, rồi trả về cùng tham chiếu. Về mặt callback, đó là mutation; về mặt **hợp đồng của `summarizeMutable`**, bộ chứa được tạo bên trong lần gọi, không chia sẻ với lời gọi khác và không sửa `items`. Do đó hàm có thể giữ hành vi xác định và không tạo tác dụng phụ ra ngoài trong lúc chạy. Cần tránh lưu `acc` vào biến toàn cục, công bố tham chiếu trung gian hoặc dùng lại một seed ngoài hàm.

Trường hợp này minh họa khác biệt quan trọng: **mutation bên trong một phạm vi được cô lập** không giống mutation ở trạng thái chia sẻ. Kiểu trả về `Summary` sử dụng `Readonly`, nhưng đây chỉ là bảo vệ tại lớp kiểu của TypeScript, không ngăn người khác ép kiểu hoặc sửa đối tượng tại runtime.

### 5.3. Khi dùng `for...of` thuận tiện hơn

```ts
function summarizeLoop(items: readonly Sale[]): Summary {
  const result = {
    lineCount: 0,
    totalCents: 0,
    byGroup: { book: 0, tool: 0 },
  };

  for (const item of items) {
    const amount = item.unitCents * item.quantity;
    result.lineCount++;
    result.totalCents += amount;
    result.byGroup[item.group] += amount;
  }

  return result;
}
```

Vòng lặp này thực hiện cùng một phép tích lũy về mặt thuật toán. Với các tác vụ nhiều phép gán vào một bộ chứa cục bộ, `for...of` có thể dễ đọc hơn `reduce`; dùng nó không có nghĩa đã từ bỏ tư duy lập trình hàm. Điều nên giữ là *hợp đồng rõ ràng*, dữ liệu đầu vào không bị thay đổi ngoài ý muốn, và tác dụng phụ được kiểm soát.

| Tiêu chí | `summarizeImmutable` | `summarizeMutable` / `summarizeLoop` |
| --- | --- | --- |
| Cách cập nhật | Trả về `Summary` mới ở từng bước | Sửa một `Summary` cục bộ |
| Khả năng dùng lại snapshot trung gian | Thuận tiện nếu lưu giữ các giá trị trả về | Cần chủ động sao chép trước khi lưu snapshot |
| Mutation trong callback/bước lặp | Không | Có |
| Có sửa `sales` không? | Không | Không |
| Có phụ thuộc trạng thái dùng chung không? | Không trong ví dụ | Không trong ví dụ, vì seed được tạo mới |
| Chi phí | Có cấp phát đối tượng mỗi bước | Ít cấp phát hơn, thường phù hợp bộ chứa lớn |

Không nên suy ra một cách luôn nhanh hơn trong mọi tình huống; chi phí thực phụ thuộc kích thước, cấu trúc bộ chứa và động cơ JavaScript. Nếu hiệu năng là yêu cầu, hãy đo trên dữ liệu đại diện.

## 6. Fold, map, filter và scan: trả về những gì khác nhau?

Các phép này cùng thường nhận hàm làm đối số, nhưng mô tả những ý định khác nhau:

| Phép toán | Đầu vào điển hình | Kết quả | Khi nào chọn? |
| --- | --- | --- | --- |
| `map` | Dãy `A` | Dãy `B` | Mỗi phần tử biến thành một giá trị tương ứng |
| `filter` | Dãy `A` | Dãy con của `A` | Giữ phần tử đạt điều kiện |
| `fold`/`reduce` | Dãy `A`, seed `B` | Một `B` | Tổng hợp cả dãy thành một giá trị hoặc cấu trúc |
| `scan` | Dãy `A`, seed `B` | Dãy các `B` trung gian | Cần toàn bộ lịch sử tích lũy, như tổng cộng dồn |

Ví dụ với `[2, 3, 5]`: `map(x => x * 2)` cho `[4, 6, 10]`; `filter(x => x > 2)` cho `[3, 5]`; `reduce((sum, x) => sum + x, 0)` cho `10`; còn **scan trái có bao gồm seed** cho `[0, 2, 5, 10]`. JavaScript Array không có phương thức `scan` chuẩn phổ thông giống `map`/`reduce`, nhưng có thể tự viết rõ ràng:

```ts
function scanSum(values: readonly number[]): number[] {
  const snapshots = [0];
  let total = 0;

  for (const value of values) {
    total += value;
    snapshots.push(total);
  }

  return snapshots;
}

scanSum([2, 3, 5]); // [0, 2, 5, 10]
```

`scan` giữ cả quá trình; `fold` thường chỉ giữ kết quả cuối cùng. Dùng `reduce` để giả lập `map` hoặc `filter` bằng `push` là có thể, nhưng thường khiến ý định khó thấy hơn so với API chuyên dụng.

## 7. Phép kết hợp, tính kết hợp và khả năng chia nhỏ dữ liệu

Nếu phép gộp `combine` **có tính kết hợp** và có phần tử đơn vị `empty`, ta có cấu trúc thường gọi là **monoid**. Ví dụ, phép nối chuỗi có phần tử đơn vị `''` và giữ nguyên thứ tự:

```text
combine(combine(a, b), c) = combine(a, combine(b, c))
combine(empty, a) = a = combine(a, empty)
```

Khi tính kết hợp đúng, ta có thể chia dữ liệu thành từng khối, fold riêng từng khối, rồi ghép kết quả theo thứ tự phù hợp. Đây là nền tảng cho nhiều kỹ thuật tổng hợp và xử lý song song. Không cần tính giao hoán (*commutativity*): nối chuỗi `a + b` thường khác `b + a`, dù phép nối có tính kết hợp.

**Đừng áp dụng quy tắc ấy cho mọi reducer.** Phép trừ không kết hợp; reducer gắn chỉ số, đọc trạng thái ngoài hoặc gây tác dụng phụ có thể cho kết quả khác khi đổi cách phân nhóm. Cả phép cộng `number` trong JavaScript cũng không kết hợp chính xác dưới số học dấu phẩy động; với dữ liệu tài chính hãy xác định đơn vị số nguyên, phạm vi an toàn và quy tắc làm tròn trước khi gộp.

Đôi khi tài liệu gọi việc **ánh xạ rồi gấp** là `foldMap`: trước tiên biến phần tử thành một giá trị thuộc cấu trúc có phép gộp, sau đó ghép các giá trị lại. `map` liên quan đến ý tưởng **Functor**, còn ghép các bước tính toán trong ngữ cảnh như `Option`/`Result` đôi khi được mô tả bằng **Monad**. Chúng là những mức trừu tượng có quan hệ trong hệ sinh thái FP, nhưng **không bắt buộc** phải dùng Functor/Monad mới hiểu hoặc áp dụng `reduce` đúng.

## 8. Những lỗi thường gặp với reduce và bộ chứa

### Lỗi 1: quên `return acc` sau khi `push`

```ts
// Sai: push trả về độ dài mới của mảng, không trả về mảng.
// const result = [1, 2].reduce((acc, x) => acc.push(x), []);

const result = [1, 2].reduce<number[]>((acc, x) => {
  acc.push(x);
  return acc;
}, []);
```

Trong TypeScript, có thể phát hiện sớm lỗi do callback trả về `number` thay cho `number[]`; trong JavaScript thuần, lỗi có thể xuất hiện ở lần lặp sau do tích lũy đã bị chuyển thành số.

### Lỗi 2: dùng lại seed có thể thay đổi

```ts
const seed: string[] = [];

function collectBad(xs: readonly string[]): string[] {
  return xs.reduce((acc, x) => {
    acc.push(x);
    return acc;
  }, seed);
}

collectBad(['a']); // seed = ['a']
collectBad(['b']); // seed = ['a', 'b']
```

`const` chỉ ngăn gán lại biến `seed`, không ngăn `push`. Cách sửa là tạo `[]` trong **mỗi lần gọi**, hoặc tạo giá trị mới ở từng bước nếu muốn giữ mọi tích lũy bất biến.

### Lỗi 3: nhầm `reduceRight` với một fold phải lazy

`reduceRight` duyệt từ cuối mảng tới đầu; callback vẫn là eager và tham số đầu tiên vẫn là accumulator. Nó không tự cung cấp short-circuit hay hỗ trợ dãy vô hạn.

### Lỗi 4: trộn đọc/ghi mạng vào callback tổng hợp

```ts
// Cấu trúc này chỉ dùng để minh họa tác dụng phụ:
const runningTotals = [10, 20].reduce((sum, amount) => {
  console.log('added', amount); // I/O trong bước tích lũy
  return sum + amount;
}, 0);
```

Kết quả số vẫn là `30`, nhưng callback không thuần khiết do ghi log. Với tác vụ bất đồng bộ, `reduce` không tự `await` promise: phải thiết kế rõ cách xử lý tuần tự/đồng thời và lỗi. Thường nên tách **phần tính kết quả** khỏi phần gọi dịch vụ hoặc ghi dữ liệu, theo hướng *functional core, imperative shell*.

### Lỗi 5: thay đổi mảng nguồn khi đang duyệt

Thêm/xóa phần tử trong chính mảng đang `reduce` có thể tạo hành vi khó đọc. `reduce` xác định độ dài dùng cho lượt duyệt khi bắt đầu, các phần tử được thêm sau vượt quá phạm vi đó không tự được duyệt thêm; việc xóa hoặc thay đổi phần tử có thể ảnh hưởng những lượt chưa xử lý. Ngoài ra, với **mảng thưa** JavaScript, callback bỏ qua các chỉ số không có phần tử. Đầu vào chuẩn hóa thành danh sách thông thường và bất biến thường dễ suy luận hơn.

## 9. Cách quyết định khi thiết kế phần mềm

Trước khi chọn một phép tổng hợp, hãy trả lời lần lượt:

1. **Kết quả mong muốn là gì?** Một giá trị cuối, danh sách đã biến đổi, danh sách đã lọc, hay cả lịch sử tích lũy? Điều này dẫn đến `reduce`, `map`, `filter` hoặc `scan`.
2. **Cần duyệt theo thứ tự nào?** Nếu bước kết hợp không có tính kết hợp, hướng gấp và vị trí đối số quyết định kết quả.
3. **Tập rỗng trả về gì?** Chọn seed có ý nghĩa hoặc mô hình hóa trường hợp thiếu kết quả bằng `Option`/`undefined` có kiểm soát.
4. **Bộ chứa có bị chia sẻ không?** Nếu có, tránh thay đổi tại chỗ không được phép; nếu không, mutation cục bộ có thể là cách hiện thực hiệu quả.
5. **Có tác dụng phụ bên ngoài không?** Tách truy xuất dữ liệu, ghi file, log và gọi API khỏi các phép tính thuần khiết khi có thể.
6. **Kích thước dữ liệu và chi phí ra sao?** Tránh lặp đi lặp lại việc copy một danh sách/map đang lớn lên; đo đạc với dữ liệu thật khi hiệu năng quan trọng.

Lập trình hàm không được quyết định chỉ bởi sự hiện diện của `reduce` hay lambda. Điều cốt lõi là hiểu **phép gấp đang tính gì**, **mỗi bước thay đổi giá trị hay đối tượng nào**, và **trạng thái đó có thể quan sát hoặc bị chia sẻ ở đâu**. Khi phân biệt rõ ba lớp — fold, reduce và mutation — ta có thể áp dụng tư duy hàm linh hoạt mà vẫn thiết kế phần mềm dễ kiểm chứng và hợp lý về hiệu năng.

## 10. Tự luyện tập

**Bài 1 — dự đoán kết quả.** Với đoạn mã sau, hãy cho biết giá trị `output`, `seed` và mối quan hệ tham chiếu giữa chúng:

```ts
const seed: number[] = [];
const output = [2, 3].reduce((acc, x) => {
  acc.push(x * 10);
  return acc;
}, seed);
```

*Đáp án:* Cả `output` và `seed` cùng nhìn thấy `[20, 30]`; `output === seed` là `true`. Callback sửa mảng seed gốc chứ không tạo mảng mới.

**Bài 2 — hướng fold.** Tính `foldLeft([1, 2, 3], 0, (acc, x) => acc - x)` và `foldRight([1, 2, 3], 0, (x, acc) => x - acc)` theo định nghĩa trong bài.

*Đáp án:* Lần lượt là `-6` và `2` do cách đặt ngoặc khác nhau.

**Bài 3 — làm rõ phạm vi mutation.** Viết một hàm đếm số phần tử dương trong `readonly number[]` bằng `reduce`, với seed `0` và callback chỉ trả về một số mới. Sau đó viết phiên bản `for...of` dùng biến đếm cục bộ. Kiểm tra rằng cả hai đều trả về `0` cho danh sách rỗng và không thay đổi mảng đầu vào.

```ts
const countPositiveReduce = (xs: readonly number[]): number =>
  xs.reduce((count, x) => count + (x > 0 ? 1 : 0), 0);

const countPositiveLoop = (xs: readonly number[]): number => {
  let count = 0;
  for (const x of xs) if (x > 0) count++;
  return count;
};

countPositiveReduce([-1, 2, 3]); // 2
countPositiveLoop([-1, 2, 3]);   // 2
```

Hai cách có phong cách thực thi khác nhau nhưng cùng một hợp đồng rõ ràng ở ranh giới hàm. Hãy ưu tiên cách làm mà nhóm có thể đọc, kiểm thử và thay đổi tự tin.
