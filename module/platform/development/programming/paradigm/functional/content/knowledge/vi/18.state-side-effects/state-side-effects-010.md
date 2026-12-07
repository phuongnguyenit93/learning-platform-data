# Thay đổi cục bộ có đóng gói bên trong một giao diện thuần

## 1. Vấn đề: có thể dùng biến thay đổi trong lập trình hàm không?

Khi học Functional Programming, ta thường được khuyên dùng **pure function** (hàm thuần) và dữ liệu bất biến. Điều này dễ dẫn đến một kết luận quá mạnh: “Hễ có `let`, `push`, `set` hoặc vòng lặp sửa accumulator thì không còn lập trình hàm”. Trên thực tế, cần phân biệt **thay đổi trạng thái bên trong một lần tính toán** với **tác dụng phụ có thể quan sát bên ngoài**.

Xét hai cách tính tổng của một danh sách:

```ts
function sumWithReduce(xs: ReadonlyArray<number>): number {
  return xs.reduce((sum, x) => sum + x, 0);
}

function sumWithLoop(xs: ReadonlyArray<number>): number {
  let sum = 0;

  for (const x of xs) {
    sum += x;
  }

  return sum;
}
```

Hàm thứ hai thay đổi biến `sum` cục bộ. Nhưng nếu `xs` là dữ liệu đầu vào ổn định, các phần tử là số hợp lệ và không có quan sát trạng thái cục bộ, cả hai hàm đều cho cùng tổng theo cùng thứ tự tính, không sửa `xs` và không ghi trạng thái nào bên ngoài.

**Thông điệp chính:** Một hàm có thể sử dụng **đột biến cục bộ được đóng gói** (*encapsulated local mutation*) như chi tiết triển khai, trong khi giao diện của hàm vẫn biểu diễn một phép biến đổi dữ liệu có thể suy luận như hàm thuần.

Điều này không có nghĩa mọi phép sửa đổi cục bộ đều vô hại. Một tham chiếu bị rò rỉ, callback ghi log, nguồn đầu vào có getter gây hiệu ứng, hoặc trạng thái tồn tại qua nhiều lời gọi đều có thể khiến hành vi của hàm phụ thuộc vào những thứ ngoài tham số.

Bài thuộc chương **Trạng thái và tác dụng phụ**, kết nối các chủ đề của module **FUNCTIONAL_PROGRAMMING**: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, fold, lazy evaluation và quản lý hiệu ứng. Ta dùng TypeScript làm ngôn ngữ minh họa, đồng thời giải thích giới hạn bảo đảm của kiểu `Readonly`.

### Mục tiêu học tập

Sau bài này, bạn cần có khả năng:

- Nhận diện một thay đổi trạng thái **chỉ tồn tại bên trong lần gọi** và không lọt ra ngoài.
- Phân biệt tính thuần của **giao diện và hành vi quan sát được** với phong cách viết hoàn toàn không dùng đột biến.
- Viết thuật toán dùng `Map`, `Set`, mảng cục bộ hoặc biến đếm, nhưng không sửa đầu vào hoặc trạng thái chia sẻ.
- Phát hiện các rủi ro **aliasing** (nhiều tham chiếu trỏ vào cùng đối tượng), **escape** (tham chiếu trạng thái cục bộ thoát ra ngoài), và cache có trạng thái.
- So sánh chi phí của bất biến từng bước và cập nhật cục bộ.
- Đặt ranh giới tác dụng phụ rõ ràng trong kiến trúc ứng dụng và kiểm thử được hợp đồng.

## 2. “Hàm thuần” được đánh giá theo điều gì?

Trong mô hình cơ bản, một hàm thuần được kỳ vọng có hai tính chất:

1. **Đầu ra xác định bởi đầu vào**: cùng giá trị đầu vào, theo cùng giả định ngữ nghĩa, cho cùng giá trị kết quả.
2. **Không có tác dụng phụ quan sát được**: không sửa biến toàn cục, đối tượng của người gọi, cơ sở dữ liệu, tệp, đồng hồ, mạng hoặc trạng thái chia sẻ khác.

Một cách suy luận thường dùng là **referential transparency**: ta có thể thay biểu thức bằng giá trị của nó mà không làm thay đổi ý nghĩa chương trình trong mô hình quan sát đang xét.

Ví dụ:

```ts
function addTax(amountVnd: number): number {
  // Ví dụ dùng tỷ lệ số học, chưa xét chính sách làm tròn tiền.
  return amountVnd * 1.1;
}

addTax(100_000); // 110000
addTax(100_000); // 110000
```

Hàm nhận giá trị và trả kết quả, không đọc giờ hệ thống hoặc sửa trạng thái bên ngoài. Nhưng một hàm dùng `let` nội bộ vẫn có thể đạt những tính chất đó:

```ts
function countPositive(xs: ReadonlyArray<number>): number {
  let count = 0;

  for (const x of xs) {
    if (x > 0) count += 1;
  }

  return count;
}
```

`count` là **trạng thái tạm thời của phép tính**. Không có nơi khác tham chiếu trực tiếp biến đó, và sau khi hàm trả về, người gọi chỉ thấy một số.

### 2.1. Điều kiện nền: định nghĩa “cùng đầu vào”

Trong TypeScript, `ReadonlyArray<T>` không làm mảng trở thành bất biến lúc chạy. Nếu người gọi giữ tham chiếu mutable đến mảng và sửa nó giữa hai lần gọi, hai lời gọi đã nhận **hai trạng thái dữ liệu khác nhau**, dù cùng tham chiếu:

```ts
const mutable = [1, 2, 3];

countPositive(mutable); // 3
mutable.push(-10);
countPositive(mutable); // Vẫn 3 vì phần tử mới không dương.

mutable.push(7);
countPositive(mutable); // 4
```

Muốn suy luận theo giá trị, hãy xem đầu vào như **snapshot ổn định**, hoặc dùng cấu trúc dữ liệu bất biến với quyền sở hữu rõ ràng. Kiểu đọc-chỉ giúp hạn chế sửa qua một tham chiếu, không kiểm soát các tham chiếu khác.

### 2.2. Đối tượng và danh tính tham chiếu

Một điểm tinh tế: hàm trả đối tượng mới có thể cho **nội dung tương đương** ở hai lần gọi, nhưng khác identity JavaScript:

```ts
function makePoint(x: number, y: number) {
  return { x, y };
}

const a = makePoint(1, 2);
const b = makePoint(1, 2);

// a và b có nội dung như nhau.
// Object.is(a, b) === false, vì là hai object khác nhau.
```

Vì JavaScript cho phép quan sát **danh tính tham chiếu**, phát biểu “tương đương” của một giao diện thuần thường xét **giá trị dữ liệu** và hợp đồng API, chứ không tự động bảo đảm hai lần gọi tạo cùng object. Nếu chương trình phụ thuộc vào `Object.is`, mutable alias hoặc identity của callback, cần phân tích chính xác ngữ cảnh quan sát. Không thể kết luận referential transparency đầy đủ trong mọi ngữ cảnh JavaScript chỉ từ việc “không gọi I/O”.

## 3. Phân biệt bốn dạng trạng thái

| Dạng trạng thái | Ví dụ | Tính chất chính |
| --- | --- | --- |
| **Biến cục bộ không thoát** | `let sum = 0` bên trong hàm tính tổng | Thường có thể đóng gói để người gọi chỉ thấy kết quả |
| **Đối tượng cục bộ được sửa rồi chuyển thành snapshot** | `Map` tạm để gom nhóm, trả các bản ghi kết quả mới | Hữu ích khi cần hiệu năng, nhưng phải tránh rò tham chiếu |
| **Đầu vào do người gọi sở hữu** | `rows.sort(...)`, `row.tags.push(...)` | Sửa trực tiếp là tác dụng phụ đối với người gọi |
| **Trạng thái tồn tại qua nhiều lời gọi** | Cache module, biến toàn cục, closure chứa counter | Có thể làm kết quả phụ thuộc lịch sử thực thi |

Hai đoạn sau minh họa sự khác biệt:

```ts
let sharedTotal = 0;

function unsafeSum(xs: ReadonlyArray<number>): number {
  for (const x of xs) {
    sharedTotal += x;
  }
  return sharedTotal;
}

unsafeSum([1, 2]); // 3
unsafeSum([1, 2]); // 6: cùng dữ liệu nhưng phụ thuộc lần gọi trước.
```

`unsafeSum` chứa tác dụng phụ vì nó thay đổi `sharedTotal` ngoài phạm vi gọi. Ngược lại:

```ts
function localSum(xs: ReadonlyArray<number>): number {
  let total = 0;

  for (const x of xs) {
    total += x;
  }
  return total;
}

localSum([1, 2]); // 3
localSum([1, 2]); // 3
```

`localSum` tạo trạng thái mới mỗi lần gọi và không làm lộ biến `total`.

## 4. Điều kiện để thay đổi cục bộ được đóng gói an toàn

Trong phạm vi một phép biến đổi giá trị thuần, cần kiểm tra đồng thời các điều kiện sau:

1. **Quyền sở hữu riêng:** Đối tượng được sửa được tạo trong lần gọi và không có tham chiếu mutable nào từ bên ngoài trỏ đến nó.
2. **Không sửa đầu vào:** Không gọi `sort`, `push`, `set` hoặc gán thuộc tính trên đối tượng do người gọi cung cấp, trừ khi đó là hợp đồng hiệu ứng được công bố rõ.
3. **Không rò trạng thái trung gian:** Không trả một closure, iterator, callback hoặc đối tượng chia sẻ cho phép bên ngoài tiếp tục điều khiển accumulator nội bộ, trừ khi giao diện cố ý biểu diễn trạng thái có hiệu ứng.
4. **Không có I/O hoặc trạng thái ẩn:** Không ghi log, đọc đồng hồ, gọi API, thay đổi biến module hoặc sử dụng random không được truyền như đầu vào.
5. **Kết quả có nghĩa tường minh:** Đối với dữ liệu đầu vào tương đương, kết quả giữ các bất biến và nội dung nghiệp vụ tương đương.
6. **Giới hạn lỗi và ngữ nghĩa đánh giá:** Ngoại lệ, getter, proxy, callback và thứ tự xử lý không được âm thầm tạo hành vi ngoài hợp đồng.

Có thể nhìn ranh giới như sau:

```text
              GIAO DIỆN ĐƯỢC QUAN SÁT
           ┌─────────────────────────────┐
Input ────>│ Hàm nhận snapshot dữ liệu    │
           │                             │
           │  private Map / Array / Set  │
           │        ↑ thay đổi cục bộ    │
           │                             │
           │  Chuyển thành kết quả mới   │
           └──────────────┬──────────────┘
                          │
                          ▼
                  Output ổn định

Không có đường tham chiếu từ ngoài vào accumulator.
Không sửa input hoặc trạng thái chia sẻ.
```

Đó là **giao diện thuần với triển khai có đột biến cục bộ**, không phải lời tuyên bố rằng từng câu lệnh bên trong đều là hàm thuần.

## 5. Ví dụ chính: thống kê doanh thu theo danh mục bằng `Map` cục bộ

Giả sử một báo cáo bán hàng phải gom nhiều dòng giao dịch theo `category` để lấy số dòng, số sản phẩm và tổng tiền.

### 5.1. Đầu vào và hợp đồng

```ts
type SaleLine = Readonly<{
  orderId: string;
  category: string;
  quantity: number;
  amountVnd: number;
}>;

type CategorySummary = Readonly<{
  category: string;
  lineCount: number;
  quantity: number;
  amountVnd: number;
}>;

const lines: ReadonlyArray<SaleLine> = [
  { orderId: "O-01", category: "book", quantity: 2, amountVnd: 240_000 },
  { orderId: "O-02", category: "pen",  quantity: 3, amountVnd: 45_000 },
  { orderId: "O-03", category: "book", quantity: 1, amountVnd: 125_000 },
];
```

Giả định dữ liệu được kiểm tra trước khi tính: `quantity` và `amountVnd` là số nguyên an toàn, không âm; các tổng trung gian vẫn trong giới hạn an toàn của `number`. Đối với tiền thật, nếu có thể vượt giới hạn này, nên dùng `bigint` hoặc kiểu decimal phù hợp và kiểm tra tràn số.

Hàm báo cáo cần:

- Không sửa `lines` hoặc bất kỳ `SaleLine` nào.
- Không dùng biến tổng ngoài hàm.
- Tạo kết quả độc lập với accumulator nội bộ.
- Sắp kết quả theo khóa `category` để người gọi không phụ thuộc thứ tự xuất hiện của nhóm đầu tiên.
- Cho cùng nội dung kết quả với cùng snapshot đầu vào.

### 5.2. Triển khai bằng đột biến cục bộ

```ts
type MutableTotals = {
  lineCount: number;
  quantity: number;
  amountVnd: number;
};

function summarizeCategories(
  input: ReadonlyArray<SaleLine>,
): ReadonlyArray<CategorySummary> {
  // Chỉ hàm này sở hữu Map và các bản ghi MutableTotals.
  const byCategory = new Map<string, MutableTotals>();

  for (const line of input) {
    const current = byCategory.get(line.category);

    if (current === undefined) {
      byCategory.set(line.category, {
        lineCount: 1,
        quantity: line.quantity,
        amountVnd: line.amountVnd,
      });
    } else {
      current.lineCount += 1;
      current.quantity += line.quantity;
      current.amountVnd += line.amountVnd;
    }
  }

  // Chuyển state tạm sang các bản ghi kết quả mới.
  const snapshots: CategorySummary[] = Array.from(
    byCategory,
    ([category, totals]) => ({
      category,
      lineCount: totals.lineCount,
      quantity: totals.quantity,
      amountVnd: totals.amountVnd,
    }),
  );

  // Sort chỉ tác động lên mảng snapshots mới.
  snapshots.sort((a, b) =>
    a.category < b.category ? -1 : a.category > b.category ? 1 : 0,
  );

  // Các đối tượng kết quả chỉ có thuộc tính nguyên thủy.
  // Object.freeze tăng bảo vệ runtime ở ranh giới trả về.
  return Object.freeze(
    snapshots.map((item) => Object.freeze(item)),
  );
}
```

Kết quả của ví dụ:

```ts
const summary = summarizeCategories(lines);

// [
//   { category: "book", lineCount: 2, quantity: 3, amountVnd: 365000 },
//   { category: "pen",  lineCount: 1, quantity: 3, amountVnd: 45000 },
// ]
```

Mặc dù `byCategory.set` và các phép `+=` là thao tác sửa dữ liệu, chúng chỉ tác động lên đối tượng được tạo trong hàm. Không có tham chiếu tới các bản ghi `MutableTotals` nào được trả ra. Bản ghi `CategorySummary` được tạo **mới**, chỉ chứa string/number, và bị đóng băng ở ranh giới đầu ra.

**Chỗ đóng gói quan trọng:** `byCategory` không được trả về, không được lưu vào biến ngoài hàm và không bị closure nào sống lâu hơn lần gọi nắm giữ.

### 5.3. Bất biến của vòng lặp

Đối với mỗi danh mục `c`, sau khi xử lý `k` dòng đầu tiên:

- `byCategory.get(c).lineCount` bằng số dòng thuộc danh mục `c` trong `k` dòng đó.
- `quantity` bằng tổng số lượng của chính các dòng ấy.
- `amountVnd` bằng tổng thành tiền của chính các dòng ấy.
- Danh mục chưa xuất hiện thì không có khóa trong `Map`.

Bắt đầu với `Map` rỗng, bất biến đúng khi `k = 0`. Mỗi lần xử lý dòng mới, ta tạo nhóm nếu chưa có hoặc cộng đúng ba đại lượng vào nhóm hiện có. Do đó bất biến tiếp tục đúng sau mỗi bước; sau dòng cuối, mọi nhóm là kết quả cần tìm.

Đây là cách suy luận của **fold**: dù trạng thái được cập nhật tại chỗ, ta vẫn xác định được phép biến đổi từ **trạng thái sau k phần tử** sang **trạng thái sau k+1 phần tử**.

### 5.4. Vì sao `Object.freeze` ở đây là vừa đủ cho ví dụ?

Mỗi `CategorySummary` chỉ gồm string và number, tức không chứa mảng hoặc đối tượng lồng. `Object.freeze(item)` chặn sửa thuộc tính ở runtime; `Object.freeze(array)` chặn thay đổi cấu trúc mảng ở runtime. Vì thế bản snapshot trả về phù hợp với ý định bất biến của kiểu dữ liệu mẫu.

Nếu `CategorySummary` chứa `tags: string[]` hoặc đối tượng lồng khác, `Object.freeze` một tầng **không đủ** để làm chúng bất biến sâu. Không được suy kết luận chung cho mọi đồ thị đối tượng từ ví dụ đơn giản này.

## 6. So sánh với phiên bản xây trạng thái bất biến từng bước

Một cách giữ từng trạng thái trung gian bất biến là tạo `Map` mới sau mỗi dòng:

```ts
type Totals = Readonly<{
  lineCount: number;
  quantity: number;
  amountVnd: number;
}>;

function summarizeByCopying(
  input: ReadonlyArray<SaleLine>,
): ReadonlyMap<string, Totals> {
  return input.reduce<ReadonlyMap<string, Totals>>(
    (previousGroups, line) => {
      const next = new Map(previousGroups);
      const before = previousGroups.get(line.category) ?? {
        lineCount: 0,
        quantity: 0,
        amountVnd: 0,
      };

      next.set(line.category, {
        lineCount: before.lineCount + 1,
        quantity: before.quantity + line.quantity,
        amountVnd: before.amountVnd + line.amountVnd,
      });

      return next;
    },
    new Map<string, Totals>(),
  );
}
```

Ở phiên bản này, callback tạo một `Map` mới và bản ghi tổng mới tại mỗi bước. Các `Map` cũ không bị sửa. Cách đó thuận lợi nếu **trạng thái trung gian cần được chia sẻ hoặc lưu giữ**.

Nhưng khi chỉ cần **kết quả cuối**, sao chép toàn bộ `Map` sau mỗi dòng có thể tốn nhiều bộ nhớ và thời gian.

| Phương án | Trạng thái trong quá trình tính | Chi phí mô hình |
| --- | --- | --- |
| Sao chép `Map` sau mỗi phần tử | Mỗi bước tạo `Map` mới | Có thể tới `O(nk)` thao tác sao chép với `n` dòng, `k` nhóm |
| `Map` cục bộ có cập nhật | Chỉ một `Map` cho lần gọi | Thường `O(n)` trung bình để gom, `O(k)` bộ nhớ |
| `Map` cục bộ rồi sort snapshot | Như trên và thêm một lần sắp xếp | `O(n + k log k)` trung bình, `O(k)` bộ nhớ bổ sung |

Ước lượng dựa trên kỳ vọng trung bình của thao tác `Map`; chi phí hàm băm, so sánh khóa, phân bổ bộ nhớ và giới hạn số máy vẫn ảnh hưởng thực tế. Nếu sử dụng cấu trúc persistent data structure chuyên dụng có **structural sharing**, chi phí sẽ khác sao chép toàn bộ `Map` như trong ví dụ.

**Kết luận thiết kế:** Nếu chỉ cần kết quả cuối và có thể kiểm soát quyền sở hữu, dùng đột biến cục bộ thường thực dụng. Nếu cần giữ nhiều phiên bản trạng thái, cấu trúc persistent hoặc cập nhật bất biến ở từng bước có thể phù hợp hơn. Luôn đo trên tải thực tế.

## 7. Khi nào biến cục bộ không còn “cục bộ” về mặt quan sát?

Một biến được khai báo trong thân hàm chưa chắc được đóng gói. Điều quan trọng là **đối tượng mà biến trỏ tới có được chia sẻ ra ngoài hay không**.

### 7.1. Lộ trạng thái qua closure

```ts
function makeCounter(): () => number {
  let counter = 0;

  return () => {
    counter += 1;
    return counter;
  };
}

const next = makeCounter();

next(); // 1
next(); // 2
next(); // 3
```

`counter` được khai báo cục bộ, nhưng closure trả về **giữ nó sống qua nhiều lần gọi**. Vì vậy hàm `next` là một phép tính có trạng thái: cùng đầu vào (không có tham số), kết quả thay đổi theo lịch sử gọi.

Điều này không phải lỗi: counter trạng thái có thể là giao diện được thiết kế có chủ đích. Nhưng không thể coi `next` là **pure function từ unit đến number**.

### 7.2. Rò tham chiếu đối tượng được sửa

```ts
function makeMutableStore() {
  const store = new Map<string, number>();
  store.set("book", 2);
  return store;
}

const store = makeMutableStore();
store.set("book", 99); // Người gọi sửa được đối tượng trả về.
```

Bản thân `makeMutableStore` tạo `Map` mới mỗi lần gọi và không giữ trạng thái chung, nhưng giao diện trả một **đối tượng mutable**. Vì vậy nó **không cung cấp hợp đồng kết quả bất biến**; mã bên ngoài có thể quan sát thay đổi trên kết quả đó.

Phân biệt hai câu hỏi:

- Có sửa **trạng thái bên ngoài khi tạo kết quả** không?
- Có trả về **giá trị cho phép bên ngoài tạo hoặc quan sát thay đổi sau này** không?

Một hàm có thể không gây tác dụng phụ lên đầu vào, nhưng vẫn cung cấp một đối tượng trạng thái được phép sửa. Nếu mục tiêu là giao diện dữ liệu thuần với kết quả bất biến, nên trả một snapshot độc lập, một kiểu dữ liệu bất biến, hoặc một tập các giá trị nguyên thủy.

### 7.3. `ReadonlyMap` không đóng băng `Map` lúc chạy

```ts
function readOnlyView(): ReadonlyMap<string, number> {
  return new Map([["book", 2]]);
}

const view = readOnlyView();
// TypeScript ngăn gọi view.set(...) qua kiểu ReadonlyMap,
// nhưng đối tượng runtime vẫn là Map có phương thức set.
```

Hơn nữa, `Object.freeze(new Map())` **không vô hiệu hóa phương thức `Map.prototype.set`** vì dữ liệu nội bộ của Map không bị bảo vệ bằng cách đóng băng thuộc tính object thông thường.

Nếu cần bảo đảm bất biến runtime của bảng nhóm, có thể trả mảng các bản ghi giá trị đã đóng băng như ví dụ `summarizeCategories`, hoặc dùng một abstraction có cơ chế ẩn dữ liệu thật sự. Không nên coi một phép ép kiểu hoặc chữ `Readonly` là biện pháp bảo vệ ở runtime.

## 8. Aliasing: hai tên, một đối tượng

**Aliasing** xảy ra khi nhiều tham chiếu cùng trỏ tới một đối tượng. Khi một phía thay đổi đối tượng ấy, phía còn lại cũng quan sát được thay đổi.

```ts
const tags = ["new"];
const product = { id: "P-01", tags };
const copied = { ...product };

tags.push("sale");

// product.tags và copied.tags cùng trỏ tới mảng tags.
// Cả hai giờ chứa ["new", "sale"].
```

Toán tử spread chỉ tạo **bản sao một tầng** cho object. Trường `tags` vẫn là tham chiếu tới cùng mảng. Vì vậy một hàm trả dữ liệu “mới” bằng spread không bảo đảm đã cắt hết các liên kết với input.

### 8.1. Không sửa đầu vào bằng `sort`

`Array.sort` sửa mảng mà nó được gọi trên:

```ts
function sortUnsafe(values: number[]): number[] {
  return values.sort((a, b) => a - b);
}

const original = [3, 1, 2];
sortUnsafe(original);

// original giờ là [1, 2, 3].
```

Nếu muốn biểu diễn phép biến đổi thuần theo giá trị, sao chép mảng trước:

```ts
function sortedCopy(
  values: ReadonlyArray<number>,
): ReadonlyArray<number> {
  return [...values].sort((a, b) => a - b);
}

const original2 = [3, 1, 2];
const sorted = sortedCopy(original2);

// original2 vẫn [3, 1, 2].
// sorted có nội dung [1, 2, 3].
```

`sort` vẫn là phép sửa mảng, nhưng chỉ sửa **bản sao cục bộ**. Đó là đúng tinh thần “thay đổi cục bộ được đóng gói”.

**Lưu ý:** Nếu phần tử là object mutable, `[...values]` sao chép mảng nhưng không sao chép sâu phần tử. Chỉ sắp lại tham chiếu mà không sửa phần tử thì đầu vào không bị đổi thứ tự; nhưng nếu callback hoặc code sau sửa phần tử, tình huống cần phân tích tiếp.

### 8.2. Dữ liệu đọc-chỉ chưa chắc dữ liệu thuần

Các đối tượng có **getter**, `Proxy` hoặc các method do người dùng định nghĩa có thể tạo hiệu ứng ngay khi đọc:

```ts
let reads = 0;

const source = {
  get value(): number {
    reads += 1;
    return 10;
  },
};

function readValue(input: { readonly value: number }) {
  return input.value;
}

readValue(source); // 10, reads tăng.
```

`readValue` trông như chỉ đọc, nhưng truy cập thuộc tính đã gây hiệu ứng từ đối tượng đầu vào. Việc đóng gói phép ghi **của chính hàm** chưa đủ để bảo đảm tính thuần khi đầu vào mang hành vi có hiệu ứng. Với mô hình pure function, thường giới hạn input ở những **giá trị dữ liệu đã được chuẩn hóa**.

## 9. Dùng `Set` cục bộ cho thuật toán tìm phần tử duy nhất

`Set` minh họa một trường hợp khác: đột biến cục bộ giúp loại bỏ phần tử trùng, nhưng kết quả trả ra không cần phơi bày `Set`.

```ts
function uniqueInEncounterOrder<T>(
  input: ReadonlyArray<T>,
): ReadonlyArray<T> {
  const seen = new Set<T>();
  const output: T[] = [];

  for (const item of input) {
    if (seen.has(item)) continue;

    seen.add(item);
    output.push(item);
  }

  return output;
}

uniqueInEncounterOrder(["book", "pen", "book", "gift"]);
// ["book", "pen", "gift"]
```

Hàm sử dụng `Set.add` và `Array.push`, nhưng cả hai đối tượng đều do hàm tạo ra và không phải input. Với đầu vào là **chuỗi hoặc các giá trị nguyên thủy** và không có callback gây hiệu ứng, kết quả xác định và không sửa nguồn.

Điều kiện liên quan đến `T`:

- `Set` so sánh theo cơ chế **SameValueZero** của JavaScript; hai object có nội dung giống nhau nhưng tham chiếu khác nhau vẫn là hai phần tử khác nhau.
- Nếu `T` là object mutable, mảng kết quả giữ **tham chiếu tới các phần tử input**, không có hợp đồng bất biến sâu. Một thiết kế sản phẩm cần quyết định rõ về việc sao chép/đóng băng dữ liệu.
- Nếu thứ tự kết quả quan trọng, ở đây nó được xác định là **thứ tự xuất hiện đầu tiên**. Không tự sắp xếp nếu chưa có quy tắc nghiệp vụ.

Một thuật toán dựa trên `Set` có thể thuần ở mức xử lý giá trị, nhưng tên “unique” phải đi kèm định nghĩa **thế nào là hai phần tử bằng nhau**.

## 10. Đột biến cục bộ bên trong một phép `reduce`

`Array.reduce` chỉ cung cấp **cơ chế duyệt và tích lũy**. Tính thuần không do tên API quyết định mà do hành vi của reducer và quyền sở hữu accumulator.

Ví dụ thứ nhất: reducer trả một object mới mỗi bước:

```ts
type Summary = Readonly<{
  count: number;
  total: number;
}>;

const summary = [2, 3, 5].reduce<Summary>(
  (acc, n) => ({
    count: acc.count + 1,
    total: acc.total + n,
  }),
  { count: 0, total: 0 },
);
// { count: 3, total: 10 }
```

Reducer này không sửa `acc`. Ví dụ thứ hai: reducer sửa một accumulator cục bộ được tạo riêng cho lần gọi:

```ts
function countByKey(
  keys: ReadonlyArray<string>,
): ReadonlyArray<Readonly<{ key: string; count: number }>> {
  const counts = keys.reduce<Map<string, number>>(
    (acc, key) => {
      acc.set(key, (acc.get(key) ?? 0) + 1);
      return acc;
    },
    new Map<string, number>(),
  );

  return Array.from(counts, ([key, count]) => ({ key, count }));
}
```

Trong `countByKey`, callback **không thuần nếu xét riêng từng lần gọi callback** vì nó sửa `acc`. Nhưng accumulator được cấp phát bên trong, không rò ra qua interface, và kết quả được chuyển thành các bản ghi mới. Với input là mảng chuỗi ổn định, toàn hàm có thể được đối xử như **một phép biến đổi giá trị không có hiệu ứng quan sát ngoài**.

Hai mức phân tích không nên bị đánh đồng:

- **Reducer có sửa accumulator không?** Có.
- **Gọi hàm `countByKey` có sửa input hoặc trạng thái chia sẻ không?** Không, trong các giả định đã nêu.

### 10.1. Bẫy: dùng seed chia sẻ

```ts
const sharedMap = new Map<string, number>();

function brokenCount(keys: ReadonlyArray<string>) {
  return keys.reduce((acc, key) => {
    acc.set(key, (acc.get(key) ?? 0) + 1);
    return acc;
  }, sharedMap);
}

brokenCount(["book"]); // book = 1
brokenCount(["book"]); // book = 2: cùng input nhưng dùng lại Map.
```

Chỉ một thay đổi nhỏ — dùng `sharedMap` làm seed thay vì `new Map()` bên trong lần gọi — đã làm lộ lịch sử thực thi. Muốn đóng gói, **mỗi lời gọi phải sở hữu accumulator riêng**, trừ khi hệ thống có một mô hình cache/trạng thái được định nghĩa và không làm sai hợp đồng.

## 11. Làm sao bảo vệ kết quả khỏi đột biến về sau?

Một hàm biến đổi có thể trả về:

- Giá trị nguyên thủy như `number`, `boolean`, `string`.
- Đối tượng hoặc mảng mới **có thể sửa**.
- Cấu trúc bất biến hoặc snapshot đã được đóng băng.
- Giao diện đọc-chỉ tới một object mutable bên dưới.

Những lựa chọn này khác nhau về **hợp đồng của bên nhận**.

### 11.1. Kiểu `Readonly` là giới hạn compile-time

```ts
type UserView = Readonly<{
  id: string;
  roles: ReadonlyArray<string>;
}>;

const user: UserView = {
  id: "U-01",
  roles: ["reader"],
};

// user.id = "U-02";    // TypeScript báo lỗi.
// user.roles.push(...); // TypeScript báo lỗi qua kiểu.
```

Nhưng `Readonly` không tự thực thi `Object.freeze`. Nếu một tham chiếu mutable khác còn tồn tại, object hoặc mảng bên trong có thể thay đổi.

### 11.2. `Object.freeze` một tầng

```ts
const metadata = { category: "book" };
const product = Object.freeze({
  id: "P-01",
  metadata,
});

metadata.category = "gift";

// product.metadata.category giờ là "gift".
// Object.freeze(product) không đóng băng metadata.
```

Với dữ liệu lồng sâu, cần một chiến lược rõ ràng: cấu trúc persistent, snapshot clone theo hợp đồng, hoặc đóng băng đệ quy **có xử lý chu kỳ và các loại object đặc biệt**. Không nên viết một `deepFreeze` ngây thơ rồi giả định nó xử lý an toàn mọi `Map`, `Set`, `Date`, typed array hoặc các object có hành vi đặc biệt.

### 11.3. Tách input, accumulator và output

Một nguyên tắc giúp chứng minh an toàn:

```text
INPUT:       chỉ đọc, có snapshot và ranh giới tin cậy
ACCUMULATOR: có thể sửa nhưng sở hữu riêng và không bị lộ
OUTPUT:      giá trị mới, không trỏ tới state tạm có thể sửa
```

Nếu output chứa object của input, phải cân nhắc chúng có bất biến thực sự không. Nếu output giữ tham chiếu tới accumulator tạm, người gọi có thể quan sát hoặc thay đổi state đó về sau.

Đó là lý do ví dụ `summarizeCategories` sao chép các con số từ `MutableTotals` sang `CategorySummary` mới thay vì trả lại `Map` hoặc bản ghi tạm.

## 12. Cache, memoization và sự khác nhau giữa tối ưu với trạng thái ẩn

Cache thường dùng đột biến để ghi nhớ kết quả tính toán. Nhưng cache có thể nằm ở **ba phạm vi**:

1. **Trong một lời gọi:** Bảng tra cứu được tạo, sử dụng và hủy trong lần tính; không ảnh hưởng các lần gọi sau.
2. **Trong một đối tượng/closure sống lâu:** Các lần gọi chia sẻ cache; cần xem kết quả, thời gian sống và vô hiệu hóa.
3. **Toàn ứng dụng hoặc chia sẻ qua tiến trình:** Cache trở thành một thành phần trạng thái hạ tầng rõ ràng.

Ví dụ cache sống qua nhiều lần gọi:

```ts
function memoizeSquare() {
  const cache = new Map<number, number>();

  return (n: number): number => {
    if (cache.has(n)) return cache.get(n)!;

    const result = n * n;
    cache.set(n, result);
    return result;
  };
}

const square = memoizeSquare();

square(4); // 16, tính và lưu.
square(4); // 16, đọc cache.
```

Với phép tính thuần `n * n`, giá trị quan sát được như nhau, dù số lần tính nội bộ khác. Nhưng đây vẫn là **trạng thái tồn tại qua nhiều lời gọi**, không giống accumulator tạm trong một lần gọi. Nếu hàm được memoize phụ thuộc thời gian, random, I/O hoặc đối tượng mutable, việc dùng lại kết quả có thể thay đổi ngữ nghĩa nghiệp vụ.

Ngay cả với hàm thuần, cache còn có thể làm thay đổi **sử dụng bộ nhớ**, danh tính object được trả, cách lỗi được ghi nhớ hoặc điều kiện cạnh tranh trong hệ thống đồng thời. Do đó không nên coi mọi memoization là hiển nhiên tương đương trong mọi ngữ cảnh JavaScript.

### 12.1. Ví dụ cache sai vì đọc dữ liệu có thể thay đổi

```ts
let currentRate = 1.1;

const cachedRate = (() => {
  let cached: number | undefined;

  return () => {
    if (cached === undefined) cached = currentRate;
    return cached;
  };
})();

cachedRate(); // 1.1
currentRate = 1.2;
cachedRate(); // Vẫn 1.1.
```

Nếu nghiệp vụ muốn **tỷ lệ hiện tại**, cache đã làm kết quả cũ tồn tại quá lâu. Hãy truyền tỷ lệ như **đầu vào tường minh** hoặc quản lý phiên bản/TTL theo hợp đồng. Trạng thái bên trong closure không tự biến một phép đọc phụ thuộc môi trường thành hàm thuần.

## 13. Tác dụng phụ không được che bởi tên “local”

Một phép tính có thể tạo biến cục bộ nhưng vẫn thực hiện I/O hoặc đọc trạng thái ngoài:

```ts
function notPure(amount: number): number {
  let result = amount * 2;
  console.log("calculated", result);
  return result;
}

function notPureEither(): number {
  const time = Date.now();
  return time % 10;
}
```

`notPure` trả kết quả số xác định nhưng **ghi log**. `notPureEither` không ghi trạng thái mà **đọc thời gian hệ thống**, nên cùng lời gọi có thể trả giá trị khác.

Tương tự, truy cập database, gửi email, đọc file, gọi API, tạo số ngẫu nhiên từ nguồn toàn cục hoặc thay đổi DOM đều có thể là hiệu ứng quan sát được. Đưa chúng vào một helper tên `pureTransform` không làm hành vi trở nên thuần.

### 13.1. Ngoại lệ và thất bại cũng cần hợp đồng

Nếu một thuật toán có thể gặp dữ liệu không hợp lệ, có thể:

- **Tiền kiểm**: yêu cầu đầu vào luôn thỏa điều kiện kiểu/miền.
- **Trả `Result`**: biểu diễn lỗi như một giá trị với mã và chi tiết.
- **Ném ngoại lệ**: với lỗi bất thường hoặc hợp đồng API đã chọn.

Một hàm ném lỗi cố định cho cùng đầu vào vẫn có thể **xác định về mặt hành vi** trong một số mô hình, nhưng không thể áp dụng mọi phép biến đổi đại số một cách vô điều kiện khi ngoại lệ và thời điểm đánh giá được quan sát. Với logic nghiệp vụ dự kiến thất bại, `Result` thường làm hợp đồng dễ kiểm thử hơn.

### 13.2. Ví dụ tích lũy lỗi cục bộ rồi trả `Result`

```ts
type Row = Readonly<{
  sku: string;
  quantity: number;
}>;

type ValidationError =
  | "empty_sku"
  | "invalid_quantity";

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function validateRow(
  row: Row,
): Result<Row, ReadonlyArray<ValidationError>> {
  const errors: ValidationError[] = [];

  if (row.sku.trim() === "") errors.push("empty_sku");
  if (!Number.isSafeInteger(row.quantity) || row.quantity <= 0) {
    errors.push("invalid_quantity");
  }

  return errors.length === 0
    ? { ok: true, value: row }
    : { ok: false, error: errors };
}
```

`errors.push` là đột biến cục bộ, và mảng lỗi mới được tạo riêng mỗi lần gọi. Hàm không sửa `row` và báo được **mọi lỗi độc lập** đã kiểm tra. Tuy nhiên, giá trị thành công `value: row` vẫn giữ tham chiếu tới input; nếu yêu cầu snapshot bất biến tại runtime, cần thêm bước sao chép/đóng băng hoặc bảo đảm `row` đã là dữ liệu bất biến.

Cần phân biệt **tích lũy lỗi** trong một lần validation với **I/O có thể lỗi**: hành động ghi dữ liệu sau validation thuộc tầng khác.

## 14. Đặt đột biến cục bộ trong “functional core, imperative shell”

Một kiến trúc thực dụng không cấm mọi thay đổi trạng thái. Nó phân chia:

- **Functional core:** Hàm nhận snapshot, tính toán, có thể dùng state cục bộ nhưng không tương tác bên ngoài. Trả dữ liệu hoặc `Result` có ý nghĩa rõ.
- **Imperative shell:** Đọc request, truy vấn DB, lấy thời gian, phát log, gửi network, điều phối transaction và áp dụng kết quả lên hệ thống.

Ví dụ luồng báo cáo doanh thu:

```text
Đọc dữ liệu từ repository      (I/O, có thể lỗi)
                 │
                 ▼
Kiểm tra và chuẩn hóa snapshot (ranh giới tin cậy)
                 │
                 ▼
summarizeCategories(snapshot)  (lõi tính toán)
   ├─ tạo Map mới
   ├─ cập nhật Map cục bộ
   ├─ tạo và sắp snapshot kết quả
   └─ không sửa input / trạng thái chia sẻ
                 │
                 ▼
Gửi JSON hoặc hiển thị UI       (I/O)
```

Ví dụ interface orchestration:

```ts
type Repository = Readonly<{
  loadSales: () => Promise<ReadonlyArray<SaleLine>>;
}>;

async function buildReport(
  repository: Repository,
): Promise<ReadonlyArray<CategorySummary>> {
  const rows = await repository.loadSales();

  // Phải xác thực snapshot ở ranh giới nếu dữ liệu không tin cậy.
  const report = summarizeCategories(rows);

  return report;
}
```

`buildReport` **không phải hàm thuần** vì phụ thuộc repository/I/O. `summarizeCategories` mới là **lõi tính toán**; những thuật toán như `Map.set` chỉ xuất hiện trong phạm vi của nó và không vượt qua giao diện.

Trong môi trường thực, dữ liệu từ API/DB phải được kiểm tra đúng kiểu và miền, đồng thời phải quyết định xử lý trường hợp tải thất bại bằng `Result` hoặc ngoại lệ. Lời gọi `await` và việc sắp xếp thứ tự các hành động bên ngoài không được ẩn dưới tuyên bố “tất cả đều pure”.

## 15. Liên hệ State, Functor, Monad và lazy evaluation

### 15.1. State có thể được truyền tường minh, không cần biến toàn cục

Mô hình trạng thái thuần thường dùng hàm chuyển:

```text
transition : (State, Action) → State
```

Ví dụ:

```ts
type CounterState = Readonly<{ count: number }>;
type CounterAction = Readonly<{ delta: number }>;

function transition(
  state: CounterState,
  action: CounterAction,
): CounterState {
  return { count: state.count + action.delta };
}
```

Mỗi bước trả state mới. Khi gấp nhiều action thành một kết quả, ta có thể dùng `reduce` với cập nhật bất biến. Nếu **chỉ cần state cuối**, một triển khai nội bộ có thể dùng biến cục bộ để tích lũy mà không lộ state trung gian, miễn giữ đúng bất biến và hợp đồng.

### 15.2. State Monad là mô hình về sự truyền trạng thái, không phải lệnh cấm cập nhật

Ở mức khái niệm, một tính toán trạng thái có thể biểu diễn bằng:

```text
State<S, A> ≈ S → (A, S)
```

Một hàm thuộc kiểu này nhận trạng thái đầu, trả giá trị `A` và trạng thái tiếp theo `S`. Cách biểu diễn cho phép **kết nối các bước có trạng thái** qua một giao diện hàm thuần, không dựa vào biến toàn cục. Nó khác với việc đóng gói một `Map` mutable cục bộ trong một thuật toán: một bên **biểu diễn trạng thái tường minh trong kiểu**, bên kia coi state chỉ là **chi tiết triển khai**.

### 15.3. Functor/Monad laws không hợp thức hóa sửa input

Luật của Functor và Monad giúp suy luận về ánh xạ và hợp thành trong ngữ nghĩa được định nghĩa. Nếu callback của `map` sửa một object dùng chung, một phép tối ưu như gộp hai `map` có thể thay đổi thứ tự hiệu ứng. Còn nếu reducer chỉ sửa state riêng được che kín, ta có thể chứng minh hành vi của **toàn phép biến đổi** mà không cần giả định từng callback thuần.

Do đó cần xác định **cấp độ đang áp luật**: từng callback, hàm bao ngoài hay cấu trúc hiệu ứng.

### 15.4. Lazy evaluation có thể thay đổi khi nào state được tạo và sử dụng

Nếu thay một mảng eager bằng iterator/generator, phép tính có thể diễn ra **theo nhu cầu**. Trạng thái cục bộ bên trong generator thường sống qua **nhiều lần gọi `next()`**; nếu iterator được trả ra ngoài, state đã thoát khỏi phạm vi của lời gọi tạo generator.

```ts
function* counterGenerator() {
  let current = 0;

  while (true) {
    current += 1;
    yield current;
  }
}

const iterator = counterGenerator();
iterator.next().value; // 1
iterator.next().value; // 2
```

Đây là một giao diện **stateful iterator có chủ đích**, không phải một hàm nhận snapshot và trả toàn bộ kết quả bất biến. Không nên nhầm “state được khai báo trong thân generator” với “state không còn quan sát được”.

## 16. Liên hệ với các hệ ngôn ngữ có kiểm soát hiệu ứng

Một số ngôn ngữ và thư viện hỗ trợ những cách mạnh hơn để chứng minh **đột biến không thoát ra ngoài**. Ví dụ, trong Haskell, cơ chế `ST` và `runST` cho phép thực hiện tính toán có tham chiếu thay đổi cục bộ, trong khi hệ kiểu giới hạn việc tham chiếu đó bị rò ra khỏi phạm vi tính toán.

Ý tưởng tổng quát:

```text
Tính toán có state cục bộ, có quyền tạo và sửa tham chiếu
               │
               ▼
Giới hạn phạm vi tham chiếu / quyền truy cập bằng hệ kiểu
               │
               ▼
Trả giá trị kết quả không lộ quyền sửa state nội bộ
```

Đây là một cơ chế có tính hình thức mạnh hơn convention `private Map` của TypeScript. Trong TypeScript, chúng ta chủ yếu dựa vào **phạm vi lexical, API, kỷ luật quyền sở hữu, kiểm thử và cấu trúc dữ liệu**, không có một hệ hiệu ứng hay kiểu tuyến tính chuẩn để tự động chứng minh mọi tham chiếu mutable đều không thể escape.

Cần lưu ý `ST`, `IO` và State Monad là các khái niệm khác nhau: `ST` giới hạn hiệu ứng trạng thái cục bộ theo phạm vi kiểu; `IO` mô tả hành động bên ngoài; State Monad mô hình hóa phép chuyển trạng thái như giá trị hàm. Không nên xem chúng là cùng một cơ chế chỉ vì đều liên quan tới từ “state”.

## 17. Khi nào nên chọn bất biến từng bước thay vì mutation cục bộ?

Không phải mọi thuật toán đều nên dùng một builder mutable. Đánh đổi phụ thuộc nhu cầu:

| Tình huống | Hướng phù hợp | Lý do |
| --- | --- | --- |
| Biến đổi vài số đơn giản | `map`, `reduce` thuần | Ngắn gọn, dễ kiểm tra |
| Duyệt hàng triệu dòng chỉ để lấy tổng cuối | Accumulator cục bộ | Có thể giảm cấp phát trung gian |
| Gom nhóm vào bảng thống kê lớn | `Map` cục bộ, trả snapshot | Thường hiệu quả với dữ liệu lớn |
| Cần undo, time-travel, lưu nhiều phiên bản | Persistent data structure | Giữ được state quá khứ hiệu quả |
| Có nhiều nhánh cùng đọc state | Bất biến/structural sharing | Giảm rủi ro sửa chung |
| Cần iterator/generator sống lâu | Công bố giao diện stateful rõ ràng | State tồn tại qua nhiều lần tiêu thụ |
| Cần cache kết quả | Cache có chính sách | Thời gian sống, invalidation và lỗi phải rõ |
| Cập nhật DB hoặc gửi network | Lớp hiệu ứng riêng | Không thể che tác dụng phụ thật bằng biến cục bộ |

**Nguyên tắc lựa chọn:** Trước khi tối ưu, viết rõ kiểu đầu vào, kiểu đầu ra, quyền sở hữu và các bất biến. Chỉ đưa đột biến cục bộ vào khi nó đơn giản hơn hoặc có lợi ích đo được, và bảo đảm không làm thay đổi ý nghĩa giao diện.

## 18. Kiểm thử một giao diện có đột biến cục bộ

Kiểm thử không nên chỉ hỏi “hàm có trả đúng kết quả cho một ví dụ không?”. Ta cần kiểm tra cả **không sửa đầu vào**, **tính xác định theo snapshot** và **không lộ state giữa các lần gọi**.

### 18.1. Kiểm tra kết quả và bất biến đầu vào

```ts
const input: SaleLine[] = [
  { orderId: "A", category: "book", quantity: 2, amountVnd: 100_000 },
  { orderId: "B", category: "pen", quantity: 1, amountVnd: 10_000 },
];

const before = input.map((row) => ({ ...row }));
const report = summarizeCategories(input);

// Đối chiếu bằng deep equality (trong test runner).
// input có nội dung giống trước khi gọi.
// report đúng danh mục và tổng tiền.
// Không dùng Object.is cho hai mảng kết quả độc lập.
```

Nếu muốn phát hiện việc sửa input sớm trong môi trường phát triển, có thể dùng dữ liệu thử đã được `Object.freeze` phù hợp với cấu trúc của nó; đối với dữ liệu lồng, phải freeze cả phần cần bảo vệ.

### 18.2. Kiểm tra không tích lũy qua nhiều lần gọi

```ts
const firstReport = summarizeCategories(input);
const secondReport = summarizeCategories(input);

// Hai lần gọi có cùng nội dung thống kê.
// Không có count nào tăng thêm do dùng state của lần trước.
```

Nếu thay `Map` cục bộ bằng `Map` ở module scope, phép thử này sẽ giúp phát hiện sai lệch. Cần so sánh giá trị sâu theo hợp đồng; object mới không bắt buộc có cùng identity.

### 18.3. Kiểm tra các trường hợp biên

- **Đầu vào rỗng:** `summarizeCategories([])` trả mảng rỗng.
- **Chỉ một danh mục:** Có đúng một bản ghi tổng.
- **Nhiều danh mục xen kẽ:** Tổng theo danh mục đúng, thứ tự kết quả đã được sắp theo khóa.
- **Giá trị 0:** Không mất các dòng có `quantity` hoặc `amountVnd` bằng 0 khi quy tắc cho phép.
- **Dữ liệu không hợp lệ:** Xác thực tại ranh giới; không để tổng âm, `NaN` hoặc tràn số đi qua âm thầm.
- **Đầu vào đóng băng:** Hàm vẫn chạy nếu chỉ đọc dữ liệu.
- **Đầu vào với alias bên ngoài:** Không sửa object do caller sở hữu; nếu caller sửa trong lúc chạy, hợp đồng snapshot phải được quản lý.
- **Kết quả trả ra:** Không có tham chiếu tới `MutableTotals`; sửa dữ liệu từ bên ngoài không được ảnh hưởng báo cáo đã tạo.
- **Gọi lặp lại:** Không có state giữa các lần gọi.

### 18.4. Property-based testing: tính theo từng nhóm

Với đầu vào hợp lệ, tổng của từng nhóm phải bằng tổng của các dòng thuộc nhóm đó. Tổng `amountVnd` trên mọi nhóm phải bằng tổng `amountVnd` của toàn bộ nguồn (trong miền số chính xác đã giả định).

```text
sum(summary.amountVnd)
    =
sum(input.amountVnd)

sum(summary.lineCount)
    =
input.length

sum(summary.quantity)
    =
sum(input.quantity)
```

Đây là các **bất biến tổng thể** hữu ích để kiểm thử với dữ liệu ngẫu nhiên, nhưng chỉ đúng với hợp đồng báo cáo không lọc dòng và tính toán trong miền số an toàn.

## 19. Bài tập thực hành

### Bài 1 — Phân loại thay đổi trạng thái

Cho bốn hàm, xác định hàm nào chỉ dùng state cục bộ, hàm nào gây tác dụng phụ bên ngoài:

```ts
let globalCount = 0;

function a(xs: ReadonlyArray<number>): number {
  let total = 0;
  for (const x of xs) total += x;
  return total;
}

function b(xs: ReadonlyArray<number>): number {
  for (const x of xs) globalCount += x;
  return globalCount;
}

function c(xs: number[]): number[] {
  xs.sort((x, y) => x - y);
  return xs;
}

function d(xs: ReadonlyArray<number>): number[] {
  return [...xs].sort((x, y) => x - y);
}
```

Gợi ý: `a` và `d` không sửa trạng thái ngoài với đầu vào số thông thường; `b` sửa biến dùng chung; `c` sửa mảng đầu vào.

### Bài 2 — Sửa lỗi lộ accumulator

Cho:

```ts
const totals = new Map<string, number>();

function countCategories(categories: ReadonlyArray<string>) {
  for (const category of categories) {
    totals.set(category, (totals.get(category) ?? 0) + 1);
  }
  return totals;
}
```

Hãy viết lại sao cho:

- Mỗi lời gọi dùng `Map` riêng.
- Không thể sửa `Map` của một lời gọi thông qua kết quả lần gọi trước.
- Trả một mảng các bản ghi `{ category, count }` độc lập.
- Kết quả không phụ thuộc lịch sử gọi.

### Bài 3 — Bắt lỗi `sort` thay đổi đầu vào

Một hàm nhận `ReadonlyArray<Order>` và phải trả các đơn được sắp theo giá. Viết bằng cách sao chép mảng trước khi sắp. Giải thích vì sao chỉ tạo `const sorted = orders` **không phải** bản sao.

### Bài 4 — Shallow clone và aliasing

Với object chứa `tags: string[]`, hãy dùng spread tạo object mới rồi chứng minh mảng tags vẫn được chia sẻ. Đề xuất hợp đồng sao chép phù hợp nếu caller được phép thay đổi `tags` sau khi hàm trả kết quả.

### Bài 5 — Khi nào closure làm state escape?

Phân tích `makeCounter`. Vì sao `counter` vẫn tồn tại sau khi `makeCounter` trả về? Khi nào một counter stateful là giao diện tốt, và khi nào nên thay bằng hàm chuyển trạng thái `(state, action) → state`?

### Bài 6 — Thiết kế báo cáo doanh thu

Mở rộng `summarizeCategories` để trả thêm tổng số đơn phân biệt theo `orderId` trong mỗi nhóm. Bạn có thể dùng `Set` cục bộ cho từng danh mục, nhưng phải:

- Xác định trường hợp một đơn có nhiều dòng cùng danh mục.
- Không trả trực tiếp `Set` mutable của accumulator.
- Chuyển số lượng mã đơn phân biệt thành primitive `orderCount`.
- Nêu chi phí bộ nhớ và bảo đảm không sửa input.

### Bài 7 — Memoization và trạng thái cũ

Một hàm memoize tỷ lệ giá trị ngoại tệ không có TTL và không nhận phiên bản dữ liệu. Giải thích điều gì xảy ra khi tỷ lệ thay đổi, và vì sao “cache ở trong closure” chưa đủ để xem hàm là thuần.

### Bài 8 — Chứng minh bất biến của vòng lặp

Với `summarizeCategories`, hãy phát biểu bất biến sau `k` dòng đã xử lý và chứng minh ba bước: khởi tạo, duy trì, kết thúc. So sánh với cách chứng minh một `reduce` thuần mà callback tạo accumulator mới mỗi bước.

### Câu hỏi tự đánh giá

1. “Không có tác dụng phụ” có đồng nghĩa “không dùng `let` hoặc `push`” không? Vì sao?
2. Điều kiện nào khiến một `Map` cập nhật bên trong hàm có thể được che hoàn toàn khỏi người gọi?
3. Tại sao dùng `Map` ở module scope khác dùng `new Map()` trong mỗi lời gọi?
4. `ReadonlyMap` và `Object.freeze(new Map())` có bảo đảm không ai gọi `set` được ở runtime không?
5. Phân biệt sửa mảng do người gọi truyền vào và sửa bản sao mảng mới trong hàm.
6. Vì sao spread object chưa đủ để sao chép sâu trường `tags`?
7. Tại sao một closure trả về có thể khiến biến `let` “cục bộ” tiếp tục tồn tại sau khi hàm tạo closure kết thúc?
8. Nếu output trả tham chiếu tới object input, những giả định bất biến nào còn cần thiết?
9. Khi nào cần giữ state trung gian, và khi nào đột biến cục bộ giúp tiết kiệm cấp phát?
10. Tại sao cache một phép đọc `Date.now()` hoặc tỷ giá động có thể làm thay đổi ngữ nghĩa?
11. Sự khác nhau giữa **giá trị tương đương** và **cùng object identity** trong JavaScript ảnh hưởng thế nào tới khái niệm giao diện thuần?
12. Làm sao tách xác thực, tính toán và I/O khi xây hệ thống báo cáo dữ liệu?
13. State Monad và `Map` mutable cục bộ giải quyết vấn đề trạng thái theo hai cách khác nhau ra sao?
14. Những trường hợp biên nào nên được đưa vào kiểm thử trước khi thay một fold bất biến bằng accumulator cập nhật tại chỗ?

## 20. Kết luận: bất biến ở ranh giới, quyền sở hữu bên trong

Một cách tư duy thực dụng cho Functional Programming là:

```text
Giao diện:
    Dữ liệu đầu vào ổn định
        ↓
    Hàm có kết quả xác định
        ↓
    Giá trị kết quả độc lập, không làm lộ trạng thái tạm

Triển khai:
    Có thể dùng let, Map, Set, Array.push, Array.sort
    nếu chúng chỉ sửa dữ liệu thuộc riêng lần tính toán.
```

**Pure interface không nhất thiết đòi nội bộ không có bất kỳ phép cập nhật nào.** Điều cần bảo vệ là **không sửa đầu vào hoặc trạng thái chia sẻ**, **không rò tham chiếu mutable**, **không lén thực hiện I/O**, và **không làm kết quả phụ thuộc lịch sử các lần gọi**. Trong JavaScript/TypeScript, các ràng buộc `Readonly` giúp diễn đạt ý định nhưng không thay thế kiểm soát runtime và quyền sở hữu.

Khi các điều kiện được nêu rõ, ta có thể kết hợp lợi ích của hai cách tiếp cận: **tư duy hàm thuần ở ranh giới** để dễ suy luận và kiểm thử; **đột biến cục bộ có kiểm soát bên trong** để giảm cấp phát hoặc đơn giản hóa thuật toán. Cách kết hợp đó đặc biệt hữu ích cho tổng hợp dữ liệu, thống kê, xây dựng cấu trúc trung gian và các phép biến đổi lớn trong kiến trúc phần mềm thực tế.
