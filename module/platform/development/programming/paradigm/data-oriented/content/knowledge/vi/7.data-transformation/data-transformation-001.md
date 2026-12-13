# Ánh xạ từng phần tử thành một biểu diễn mới

> **Chương:** Biến đổi dữ liệu  
> **Module:** DATA_ORIENTED_PROGRAMMING — biểu diễn dữ liệu qua hợp đồng rõ ràng, giảm trạng thái biến đổi và tách xử lý khỏi mô hình dữ liệu. Các quyết định về bố trí bộ nhớ, locality, ECS, xử lý theo lô và SIMD được cân nhắc dựa trên workload và phép đo.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Giải thích **ánh xạ từng phần tử** (*mapping*) là phép biến đổi từ một tập/dãy đầu vào sang một tập/dãy đầu ra, trong đó mỗi phần tử được xử lý bởi cùng một quy tắc.
2. Phân biệt **hàm biến đổi**, **cấu trúc kết quả** và **tác dụng phụ**, từ đó thiết kế phép ánh xạ có thể kiểm thử độc lập.
3. Viết các phép ánh xạ TypeScript bằng `Array.map`, vòng lặp và generator; nhận diện khi nào cần `filter`, `flatMap` hoặc `reduce` thay vì `map`.
4. Xây dựng đầu ra mới có hợp đồng rõ ràng từ dữ liệu đã được xác thực, thay vì ép kiểu hoặc xử lý mọi thứ như `unknown`.
5. Phân tích tính bất biến, chia sẻ tham chiếu, chi phí bộ nhớ và ảnh hưởng của ánh xạ tới thứ tự, số phần tử, định danh.
6. Thiết kế chính sách xử lý lỗi theo từng phần tử hoặc theo cả lô mà không âm thầm bỏ bản ghi.
7. Đánh giá chiến lược ánh xạ cho dữ liệu lớn, dữ liệu theo luồng và các biểu diễn phục vụ hiệu năng như SoA.

## 2. Ánh xạ dữ liệu là gì?

Giả sử có một dãy đầu vào:

\[
X = [x_1, x_2, \ldots, x_n]
\]

Và một hàm chuyển đổi cho từng phần tử:

\[
f: A \rightarrow B
\]

Phép ánh xạ tạo ra:

\[
\operatorname{map}(f, X) =
[f(x_1), f(x_2), \ldots, f(x_n)]
\]

**Tư tưởng chính:** mỗi phần tử của đầu vào được chuyển thành một phần tử đầu ra theo cùng quy tắc. Kiểu dữ liệu đầu ra **có thể khác** kiểu đầu vào. Trong trường hợp danh sách thông thường, số lượng và thứ tự vị trí được giữ lại.

Ví dụ:

```ts
const pricesVnd = [10000, 20000, 30000];

const labels = pricesVnd.map(
  (price) => price.toLocaleString("vi-VN") + " VND"
);

// labels là một mảng chuỗi, ví dụ:
// ["10.000 VND", "20.000 VND", "30.000 VND"]
```

Ở đây `pricesVnd` gồm số, còn `labels` gồm chuỗi. Quy tắc biến đổi chỉ làm việc với **một mức giá tại một thời điểm**; `Array.map` đảm nhận việc áp dụng nó trên toàn danh sách.

### 2.1. Phân biệt map với các thao tác liên quan

| Thao tác | Ý nghĩa | Kết quả thường gặp |
| --- | --- | --- |
| **map** | Một phần tử vào → một phần tử ra | Số lượng phần tử được giữ |
| **filter** | Giữ hoặc bỏ phần tử theo điều kiện | Số lượng phần tử có thể giảm |
| **flatMap** | Một phần tử vào → không, một hoặc nhiều phần tử ra rồi làm phẳng một mức | Số lượng có thể tăng hoặc giảm |
| **reduce** | Gom nhiều phần tử thành một giá trị tích lũy | Một tổng, Map, object, danh sách tùy cách viết |
| **forEach** | Thực hiện callback cho các phần tử, không tự tạo danh sách kết quả | Giá trị trả về là `undefined` |
| **sort** | Đổi thứ tự theo tiêu chí | Thứ tự thay đổi; `Array.sort` sửa mảng tại chỗ |

Nếu yêu cầu là “lọc các giao dịch đã thanh toán”, dùng `filter`. Nếu yêu cầu là “tạo một DTO cho mỗi giao dịch”, dùng `map`. Nếu yêu cầu là “tính tổng doanh thu”, dùng `reduce` hoặc vòng lặp tích lũy. Việc gọi tất cả các thao tác này là “map” làm mờ hợp đồng biến đổi.

### 2.2. Hai nghĩa khác nhau của “Map”

Trong TypeScript/JavaScript:

- `Array.prototype.map` là **phép biến đổi từng phần tử**.
- `new Map<K,V>()` là **cấu trúc khóa → giá trị**.

```ts
const numbers = [1, 2, 3];
const squares = numbers.map((n) => n * n);

const byId = new Map<string, number>();
byId.set("item-1", 100);
```

Tên gọi tương tự nhưng vai trò khác nhau. Bài học này tập trung vào **phép ánh xạ dữ liệu**.

## 3. Trước khi map: xác định đầu vào, đầu ra và ranh giới

Một phép ánh xạ hữu ích trong hệ thống phần mềm thường không chỉ là “đổi tên trường”. Ta cần biết:

1. **Đầu vào đã hợp lệ chưa?** Nếu đọc trực tiếp từ API, JSON hoặc file, cần parse và kiểm tra trước khi dùng trong hàm miền.
2. **Đầu ra phục vụ ai?** Giao diện, báo cáo, thuật toán tính toán hay lớp lưu trữ có thể cần các hình dạng khác nhau.
3. **Ý nghĩa nào phải giữ?** Định danh, đơn vị, số tiền, dấu thời gian, thứ tự và quan hệ giữa các trường.
4. **Có được mất dữ liệu không?** Bỏ trường trong DTO không đồng nghĩa xóa trường tại nguồn.
5. **Có tác dụng phụ không?** Hàm chỉ tạo giá trị mới hay còn ghi file, log, cập nhật cache hoặc gọi API?
6. **Có điều kiện thất bại không?** Chuyển đổi số, tìm dữ liệu tham chiếu hoặc làm tròn có thể không thành công.

Một mẫu thiết kế cơ bản:

```mermaid
flowchart LR
    A["Dữ liệu ngoài / JSON"] --> B["Parse và validate"]
    B --> C["Danh sách đối tượng miền hợp lệ"]
    C --> D["map: A → B"]
    D --> E["Danh sách biểu diễn mới"]
    E --> F["API / UI / phân tích"]
    B --> G["Lỗi hợp đồng"]
```

Các giá trị ngoài chưa qua kiểm tra không nên bị ép kiểu chỉ để có thể gọi `map`. Hãy coi xác thực là bước chuyển từ dữ liệu **chưa tin cậy** sang dữ liệu có hợp đồng; ánh xạ sau đó tập trung vào quy tắc chuyển biểu diễn.

## 4. Cú pháp cơ bản trong TypeScript

```ts
const output = input.map((element, index, array) => {
  return transform(element);
});
```

Callback của `Array.map` có thể nhận ba tham số:

- `element`: giá trị hiện tại.
- `index`: vị trí của phần tử trong mảng ban đầu.
- `array`: tham chiếu tới mảng đang được duyệt.

Trong phần lớn các phép ánh xạ miền, chỉ cần `element`. Dùng `index` khi vị trí có ý nghĩa rõ ràng như tạo số thứ tự hiển thị, không dùng nó để thay thế một định danh ổn định.

Ví dụ:

```ts
type Product = Readonly<{
  id: string;
  name: string;
}>;

type ProductRow = Readonly<{
  productId: string;
  displayName: string;
  ordinal: number;
}>;

function toRows(products: readonly Product[]): ProductRow[] {
  return products.map((product, index) => ({
    productId: product.id,
    displayName: product.name,
    ordinal: index + 1
  }));
}
```

Khi sắp xếp hoặc lọc đầu vào, `ordinal` có thể thay đổi. Vì vậy, nó chỉ phù hợp với **số thứ tự của một lần hiển thị**, không phải mã định danh vĩnh viễn.

### 4.1. Có thể đổi hình dạng hoàn toàn

```ts
type Temperature = Readonly<{
  sensorId: string;
  celsius: number;
}>;

type MetricPoint = readonly [string, number];

function toMetricPoints(
  readings: readonly Temperature[]
): MetricPoint[] {
  return readings.map(
    (reading) => [reading.sensorId, reading.celsius]
  );
}
```

Đầu vào là bản ghi, đầu ra là tuple. Ánh xạ không bắt buộc đầu ra có cùng số trường hoặc cùng kiểu với đầu vào, miễn phép chuyển đổi có hợp đồng được công bố.

### 4.2. Cách `map` hoạt động với mảng JavaScript thưa

`Array.map` **không gọi callback tại vị trí trống** của *sparse array*. Nó vẫn giữ độ dài mảng và để lại vị trí trống tương ứng:

```ts
const values = new Array<number>(3);
values[1] = 5;

const doubled = values.map((value) => value * 2);

// doubled.length === 3
// 0 và 2 vẫn là vị trí trống;
// vị trí 1 có giá trị 10.
```

Nếu pipeline giả định “callback chạy đúng `n` lần”, hãy yêu cầu đầu vào là danh sách **dày đặc**, hoặc chuẩn hóa rõ các vị trí trống trước khi ánh xạ. Đây là khác biệt giữa **độ dài mảng** và **số phần tử thực sự hiện diện** trong JavaScript.

## 5. Ví dụ xuyên suốt: từ dòng hàng miền sang DTO hiển thị

Giả sử hệ thống có danh sách dòng hàng đã được kiểm tra:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type OrderLineView = Readonly<{
  sku: string;
  quantityText: string;
  unitPriceText: string;
  lineTotalVnd: number;
  lineTotalText: string;
}>;
```

Hợp đồng minh họa của `OrderLine`:

- `sku` là chuỗi mã sản phẩm không rỗng.
- `quantity` là số nguyên an toàn từ 1 đến 1.000.
- `unitPriceVnd` là số nguyên an toàn không âm, tối đa 1.000.000.000 VND.
- Tổng một dòng phải là số nguyên an toàn.
- Dòng hàng chưa chứa thông tin thuế, phí vận chuyển hoặc chiết khấu.

Hợp đồng của `OrderLineView` khác: nó có các trường chuỗi để giao diện hiển thị. **Chuỗi hiển thị không nên trở thành nguồn dữ liệu để tính tiền**.

### 5.1. Hàm biến đổi cho một dòng hàng

```ts
function formatVnd(amount: number): string {
  return amount.toLocaleString("vi-VN") + " VND";
}

function toOrderLineView(line: OrderLine): OrderLineView {
  const lineTotalVnd =
    line.quantity * line.unitPriceVnd;

  if (!Number.isSafeInteger(lineTotalVnd)) {
    throw new RangeError("Thành tiền vượt số nguyên an toàn");
  }

  return {
    sku: line.sku,
    quantityText: String(line.quantity),
    unitPriceText: formatVnd(line.unitPriceVnd),
    lineTotalVnd,
    lineTotalText: formatVnd(lineTotalVnd)
  };
}
```

Hàm `toOrderLineView` nhận **một** dòng hàng và trả **một** biểu diễn mới. Nó không đọc hay sửa biến toàn cục, không ghi kết quả xuống cơ sở dữ liệu và không làm thay đổi `line`.

Lưu ý: `toLocaleString` tạo chuỗi phụ thuộc các quy tắc locale và môi trường quốc tế hóa. Để đảm bảo chuỗi hiển thị nhất quán giữa các môi trường, ứng dụng có thể cấu hình rõ formatter/locale và kiểm thử trên runtime đích. Giá trị `lineTotalVnd` là số nguyên miền, không phụ thuộc cách trình bày.

### 5.2. Áp dụng cho toàn bộ danh sách

```ts
function toOrderLineViews(
  lines: readonly OrderLine[]
): OrderLineView[] {
  return lines.map(toOrderLineView);
}

const lines: readonly OrderLine[] = [
  { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
  { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
];

const views = toOrderLineViews(lines);
```

Kết quả có **hai** phần tử theo thứ tự `SP-01` rồi `SP-02`. Thành tiền lần lượt là `30.000` và `20.000` VND.

| Thuộc tính | Đầu vào | Đầu ra |
| --- | --- | --- |
| Hình dạng | `OrderLine` | `OrderLineView` |
| Loại dữ liệu | Các trường số và chuỗi miền | Trường miền và chuỗi hiển thị |
| Số phần tử | 2 | 2 |
| Thứ tự | SP-01, SP-02 | SP-01, SP-02 |
| Giá trị tính toán | `quantity`, `unitPriceVnd` | `lineTotalVnd` |
| Mục đích | Nghiệp vụ | Hiển thị/API |

### 5.3. Tại sao không định dạng tiền ngay trong mô hình nguồn?

Nếu lưu đơn giá thành `"15.000 VND"` rồi sử dụng chuỗi này để nhân với số lượng, hàm xử lý sẽ phải phân tích ngược định dạng, xử lý dấu phân cách và đơn vị. Điều đó tạo thêm cơ hội sai số và phụ thuộc locale.

Giữ số tiền ở **biểu diễn miền có đơn vị rõ**; chỉ ánh xạ sang chuỗi tại ranh giới hiển thị hoặc giao tiếp cần định dạng.

## 6. Phép ánh xạ có hợp đồng: điều kiện trước và sau

Với một phép `f: A → B`, cần ghi rõ:

- **Precondition (điều kiện trước):** đầu vào `A` có bất biến gì?
- **Transformation (quy tắc):** trường nào được đổi, tính, giữ lại hay bỏ đi?
- **Postcondition (điều kiện sau):** đầu ra `B` phải thỏa điều kiện nào?
- **Failure policy:** nếu phép biến đổi thất bại thì làm gì?
- **Side-effect policy:** việc đọc/ghi trạng thái ngoài có bị cấm hay không?

Ví dụ cho `toOrderLineView`:

| Thành phần | Quy tắc |
| --- | --- |
| Đầu vào | `quantity` và `unitPriceVnd` là số nguyên an toàn theo miền đã định |
| Đơn vị | VND, không có phần thập phân trong ví dụ |
| Đầu ra | `sku` giữ nguyên, `lineTotalVnd` bằng tích |
| Định dạng | Chuỗi hiển thị dùng locale `vi-VN` |
| Lỗi | Ném `RangeError` nếu thành tiền vượt giới hạn |
| Tác dụng phụ | Không sửa dữ liệu nguồn và không thực hiện I/O |

Khi hàm ánh xạ **có thể thất bại**, không nên gọi nó là hàm toàn phần `A → B` trên toàn bộ kiểu đầu vào nếu kiểu `A` chưa bảo đảm precondition. Có hai phương án hợp lý:

1. Kiểm tra bất biến khi giải mã, để `A` đã đủ điều kiện; hàm chuyển đổi có thể coi là toàn phần trong phạm vi đó.
2. Biểu diễn khả năng thất bại bằng một kiểu kết quả `Result<B>` hoặc ngoại lệ theo hợp đồng; bên gọi phải xử lý.

### 6.1. Đừng nhầm kiểu tĩnh với dữ liệu đã kiểm tra

```ts
const raw: unknown = JSON.parse(
  '{"sku":"SP-01","quantity":"2","unitPriceVnd":15000}'
);

// Sai về thiết kế:
// const line = raw as OrderLine;
// const view = toOrderLineView(line);
```

Ép `as OrderLine` không chuyển chuỗi `"2"` thành số và không kiểm tra bất biến. Để ánh xạ dữ liệu chưa tin cậy, cần một bước kiểm tra thực sự.

## 7. Từ đầu vào chưa tin cậy tới danh sách đủ điều kiện map

Một bộ giải mã nhỏ có thể tạo `OrderLine` từ `unknown`. Ví dụ sau kiểm tra các trường cần dùng và không cho phép mảng rỗng trong phạm vi đơn hàng có dòng hàng.

### 7.1. Kiểu kết quả có lỗi

```ts
type Issue = Readonly<{
  path: string;
  code: "TYPE" | "REQUIRED" | "RANGE" | "FORMAT";
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;

function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object" &&
    input !== null &&
    !Array.isArray(input);
}
```

### 7.2. Giải mã một dòng

```ts
function decodeOrderLine(
  input: unknown,
  path: string
): Result<OrderLine> {
  const issues: Issue[] = [];

  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [
        { path, code: "TYPE", message: "Cần object" }
      ]
    };
  }

  const rawSku = input.sku;
  const rawQuantity = input.quantity;
  const rawPrice = input.unitPriceVnd;

  const sku =
    typeof rawSku === "string" ? rawSku.trim() : "";

  const skuValid =
    /^[A-Z0-9-]{1,32}$/.test(sku);

  const quantityValid =
    typeof rawQuantity === "number" &&
    Number.isSafeInteger(rawQuantity) &&
    rawQuantity >= 1 &&
    rawQuantity <= 1000;

  const priceValid =
    typeof rawPrice === "number" &&
    Number.isSafeInteger(rawPrice) &&
    rawPrice >= 0 &&
    rawPrice <= 1_000_000_000;

  if (!skuValid) {
    issues.push({
      path: path + ".sku",
      code: typeof rawSku === "string" ? "FORMAT" : "TYPE",
      message: "SKU cần 1–32 ký tự A-Z, 0-9 hoặc dấu -"
    });
  }
  if (!quantityValid) {
    issues.push({
      path: path + ".quantity",
      code: typeof rawQuantity === "number" ? "RANGE" : "TYPE",
      message: "quantity phải là số nguyên từ 1 đến 1000"
    });
  }
  if (!priceValid) {
    issues.push({
      path: path + ".unitPriceVnd",
      code: typeof rawPrice === "number" ? "RANGE" : "TYPE",
      message: "unitPriceVnd phải là số nguyên từ 0 đến 1 tỷ"
    });
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  // Các giá trị vừa được kiểm chứng ở runtime.
  return {
    ok: true,
    value: {
      sku,
      quantity: rawQuantity as number,
      unitPriceVnd: rawPrice as number
    }
  };
}
```

Hai phép khẳng định `as number` cuối hàm chỉ xuất hiện **sau khi** kiểm tra runtime đã xác minh loại số và miền của từng trường; chúng không phải thủ thuật thay cho validation. Có thể tổ chức lại mã bằng các guard riêng để tránh cả những phép khẳng định này.

### 7.3. Giải mã toàn bộ danh sách theo chính sách nguyên tử

```ts
function decodeOrderLines(input: unknown): Result<OrderLine[]> {
  if (!Array.isArray(input)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "TYPE",
        message: "Cần mảng"
      }]
    };
  }

  if (input.length < 1 || input.length > 1000) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "RANGE",
        message: "Số dòng phải từ 1 đến 1000"
      }]
    };
  }

  const lines: OrderLine[] = [];
  const issues: Issue[] = [];

  for (let i = 0; i < input.length; i++) {
    if (!(i in input)) {
      issues.push({
        path: "$[" + i + "]",
        code: "REQUIRED",
        message: "Phần tử tại vị trí này bị thiếu"
      });
      continue;
    }

    const decoded = decodeOrderLine(input[i], "$[" + i + "]");
    if (decoded.ok) {
      lines.push(decoded.value);
    } else {
      issues.push(...decoded.issues);
    }
  }

  return issues.length === 0
    ? { ok: true, value: lines }
    : { ok: false, issues };
}
```

Ở đây **một phần tử sai làm toàn bộ lô không được phát hành**. Dù mảng `lines` đã thu thập phần tử hợp lệ trong quá trình kiểm tra, nó không được trả ra ở nhánh lỗi.

Với hệ thống cho phép xử lý từng phần tử độc lập, có thể chọn chính sách chấp nhận một phần; khi đó kết quả phải giữ được chỉ số và định danh để không làm mất hoặc trộn vị trí dữ liệu.

### 7.4. Chuỗi xử lý an toàn

```ts
const rawJson = JSON.stringify([
  { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
  { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
]);

const parsed: unknown = JSON.parse(rawJson);
const decoded = decodeOrderLines(parsed);

if (decoded.ok) {
  const views = decoded.value.map(toOrderLineView);
  console.log(views.length); // 2
} else {
  console.log(decoded.issues);
}
```

**Quan trọng:** ví dụ này chỉ minh họa kiểm tra cấu trúc và miền ở runtime. Trong ứng dụng thực tế cần giới hạn kích thước byte **trước khi parse**, kiểm tra quyền truy cập và các điều kiện nghiệp vụ như SKU có tồn tại. Không nên gửi các thông tin nhạy cảm từ payload vào log lỗi.

## 8. Tính thuần và giảm trạng thái biến đổi

Một phép ánh xạ **thuần** (*pure transformation*) cho cùng một đầu vào thì cho cùng đầu ra theo hợp đồng đã công bố, đồng thời không tạo tác dụng phụ có thể quan sát được ở bên ngoài.

So sánh:

### 8.1. Ánh xạ không sửa nguồn

```ts
type User = Readonly<{
  id: string;
  firstName: string;
  lastName: string;
}>;

type UserLabel = Readonly<{
  id: string;
  fullName: string;
}>;

function toLabel(user: User): UserLabel {
  return {
    id: user.id,
    fullName: user.firstName + " " + user.lastName
  };
}

const users: readonly User[] = [
  { id: "U1", firstName: "An", lastName: "Nguyen" }
];

const labels = users.map(toLabel);
```

`toLabel` không thay đổi `User`. Điều này giúp kiểm thử đơn giản: tạo đầu vào xác định, gọi hàm và so sánh đầu ra.

### 8.2. Phép ánh xạ có tác dụng phụ

```ts
let processed = 0;

const labelsWithSideEffect = users.map((user) => {
  processed++;
  return toLabel(user);
});
```

Đầu ra hiện tại có thể giống `users.map(toLabel)`, nhưng callback còn thay đổi `processed`. Trong code nhiều luồng xử lý hoặc có thể retry, đếm theo cách này dễ tạo sai số nếu một lô bị chạy lại.

Tốt hơn là tách dữ liệu kết quả khỏi **thống kê xử lý**:

```ts
const labels2 = users.map(toLabel);
const processedCount = labels2.length;
```

Với pipeline thật, thống kê có thể được phát từ lớp điều phối khi xác định được một lô đã hoàn thành, thay vì để callback biến đổi trực tiếp phát tác dụng phụ.

### 8.3. `map` không tự bảo đảm callback thuần

`Array.map` là một API thao tác trên mảng; callback của nó có thể:

- Sửa phần tử đầu vào.
- Sửa một object dùng chung.
- Ghi log hoặc gọi API.
- Ném lỗi.
- Dựa vào thời gian hiện tại hoặc số ngẫu nhiên.

Vì vậy, tính thuần là **thuộc tính của quy tắc biến đổi và dữ liệu nó truy cập**, không phải bảo đảm tự động chỉ vì sử dụng phương thức `map`.

## 9. Ánh xạ tạo mảng mới, nhưng không nhất thiết tạo bản sao sâu

Xét:

```ts
type Profile = {
  id: string;
  address: {
    city: string;
  };
};

const profiles: Profile[] = [
  { id: "U1", address: { city: "Hue" } }
];

const copies = profiles.map((p) => ({ ...p }));

copies[0].address.city = "Da Nang";

console.log(profiles[0].address.city);
// "Da Nang" vì address vẫn là cùng tham chiếu.
```

Mảng `copies` là mảng mới; các object ngoài cũng mới do spread. Nhưng `address` vẫn tham chiếu object lồng nhau của dữ liệu nguồn. Đây là **shallow copy**.

Nếu cần độc lập hoàn toàn ở một trường lồng nhau:

```ts
const independent = profiles.map((p) => ({
  ...p,
  address: { ...p.address }
}));
```

Chỉ sao chép các nhánh cần thiết có thể phù hợp hơn sao chép sâu toàn bộ cấu trúc, nhưng cần hiểu **quyền sở hữu dữ liệu** và vị trí có thể cập nhật.

### 9.1. Kiểu `readonly` có giới hạn gì?

`Readonly<T>` trong TypeScript hạn chế gán thuộc tính ở mức kiểm tra kiểu; nó không tự đóng băng đối tượng lúc chạy. `ReadonlyArray<T>` cũng không làm nội dung bất biến sâu. Nếu các module chia sẻ object có thể biến đổi, kết quả ánh xạ có thể bị ảnh hưởng ngoài ý muốn.

Một chiến lược DOP hữu ích là:

- Đặt ranh giới cho nơi được phép sửa.
- Truyền các mô hình/DTO không bị sửa qua các phép biến đổi.
- Dùng bộ đệm mutable riêng cho phần hiệu năng cao nếu cần.
- Tạo bản sao hoặc snapshot khi chuyển giữa các vùng có quyền sở hữu khác nhau.

## 10. Các bất biến cần giữ trong phép map

Với dãy đầu vào dày đặc và quy tắc biến đổi một-vào-một, các bất biến phổ biến gồm:

| Bất biến | Giải thích |
| --- | --- |
| **Cardinality** | Có `n` phần tử đầu vào thì có `n` phần tử đầu ra |
| **Order** | Thứ tự vị trí được giữ, nếu không có thao tác sắp xếp |
| **Identity mapping** | Nếu cần đối chiếu, giữ hoặc ánh xạ định danh một cách tường minh |
| **Domain semantics** | Đơn vị và quy tắc nghiệp vụ không thay đổi âm thầm |
| **Type correctness** | Mỗi phần tử kết quả thỏa hợp đồng kiểu đầu ra |
| **No unintended mutation** | Dữ liệu nguồn không bị sửa ngoài chủ đích |
| **Failure behavior** | Lỗi chuyển đổi được phản hồi rõ ràng, không âm thầm mất phần tử |
| **Determinism** | Nếu được yêu cầu, cùng dữ liệu và tham số cho cùng đầu ra |

**Chú ý:** `Array.map` duy trì `length` và vị trí trên mảng thông thường, nhưng mảng thưa vẫn có lỗ. Nếu callback ném exception, phép gọi bị gián đoạn và không trả về một mảng kết quả hoàn chỉnh.

### 10.1. Map không bảo đảm duy nhất

```ts
const skuIds = ["A", "A", "B"];
const normalized = skuIds.map((id) => id.toLowerCase());
// ["a", "a", "b"]
```

Ánh xạ giữ phần tử trùng. Nếu bài toán yêu cầu mỗi SKU duy nhất, cần **kiểm tra bất biến** hoặc một bước loại trùng có hợp đồng rõ; không thể kỳ vọng `map` tự loại trùng.

### 10.2. Map không phải phép biến đổi đảo được mặc định

Ánh xạ có thể bỏ thông tin:

```ts
const customers = [
  { id: "C1", name: "Lan", phone: "090..." }
];

const names = customers.map((c) => c.name);
```

Từ mảng `names`, không thể khôi phục `id` hoặc `phone` chỉ bằng phép đảo. Nếu cần truy vết, cần giữ khóa nhận diện hoặc dữ liệu nguồn ở nơi có quyền truy cập phù hợp.

## 11. Khi một phần tử không chuyển đổi được: ba chính sách lỗi

Một phép biến đổi thực tế có thể thất bại vì giá trị vượt miền, đơn vị không hỗ trợ, thiếu dữ liệu tham chiếu hoặc phép làm tròn không hợp lệ.

Hãy quyết định trước:

1. **Fail fast / atomic:** một phần tử thất bại thì toàn bộ phép map thất bại.
2. **Per-item result:** mỗi phần tử cho kết quả thành công hoặc lỗi, giữ vị trí tương ứng.
3. **Partition / partial acceptance:** tách kết quả hợp lệ và lỗi; chỉ tiếp tục khi từng phần tử độc lập theo nghiệp vụ.

Không nên viết `try/catch` rồi bỏ phần tử lỗi một cách âm thầm nếu yêu cầu đòi giữ đủ số lượng.

### 11.1. Tạo kết quả một-vào-một có thể thất bại

```ts
type ElementResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: string }>;

function toNonNegativeInteger(
  value: unknown
): ElementResult<number> {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    return {
      ok: false,
      error: "Giá trị phải là số nguyên an toàn không âm"
    };
  }
  return { ok: true, value };
}

const rawValues: unknown[] = [2, "3", 5, -1];

const checked = rawValues.map((value, index) => ({
  index,
  result: toNonNegativeInteger(value)
}));
```

`checked` có **bốn phần tử**, bao gồm cả các kết quả lỗi. Giữ `index` giúp truy vết về dữ liệu gốc.

### 11.2. Tách lỗi thành công sau khi đã map

```ts
type Checked<T> = Readonly<{
  index: number;
  result: ElementResult<T>;
}>;

type Partition<T> = Readonly<{
  accepted: ReadonlyArray<{ index: number; value: T }>;
  rejected: ReadonlyArray<{ index: number; error: string }>;
}>;

function partitionChecked<T>(
  values: readonly Checked<T>[]
): Partition<T> {
  const accepted: { index: number; value: T }[] = [];
  const rejected: { index: number; error: string }[] = [];

  for (const item of values) {
    if (item.result.ok) {
      accepted.push({
        index: item.index,
        value: item.result.value
      });
    } else {
      rejected.push({
        index: item.index,
        error: item.result.error
      });
    }
  }

  return { accepted, rejected };
}
```

Sau khi phân vùng, danh sách `accepted` có thể ít phần tử hơn. Nếu nghiệp vụ yêu cầu một bản ghi đầu vào phải được xử lý thành công hoặc từ chối **cả lô**, không được tự coi `accepted` là thành công toàn bộ. Chính sách chấp nhận một phần chỉ an toàn khi các phần tử thật sự độc lập, có cơ chế theo dõi/retry và không phá vỡ bất biến tổng thể.

### 11.3. Xử lý lỗi trong pipeline sự kiện

Với luồng thanh toán, tồn kho hoặc biến đổi trạng thái:

- Cần giữ `eventId` và phiên bản schema ở kết quả.
- Cần phân biệt lỗi dữ liệu không hợp lệ với lỗi tạm thời của dịch vụ ngoài.
- Có thể cách ly bản ghi sai thay vì thử lại vô hạn.
- Nếu thứ tự theo thực thể quan trọng, không được bỏ một sự kiện giữa luồng rồi tiếp tục áp dụng sự kiện sau mà không xét tính nhất quán.
- Tác dụng phụ phải được xử lý ở lớp điều phối/giao dịch, không nằm rải trong callback map.

## 12. Phân biệt map, filter, flatMap và reduce qua cùng một ví dụ

Giả sử có các dòng hàng:

```ts
const items: readonly OrderLine[] = [
  { sku: "A", quantity: 2, unitPriceVnd: 10000 },
  { sku: "B", quantity: 1, unitPriceVnd: 0 },
  { sku: "C", quantity: 3, unitPriceVnd: 5000 }
];
```

### 12.1. Map: tạo một giá trị cho mỗi dòng

```ts
const lineTotals = items.map(
  (item) => item.quantity * item.unitPriceVnd
);
// [20000, 0, 15000]
```

### 12.2. Filter: chọn những dòng thỏa điều kiện

```ts
const positivePriceLines = items.filter(
  (item) => item.unitPriceVnd > 0
);
// Chỉ còn dòng A và C.
```

### 12.3. FlatMap: mỗi dòng tạo không hoặc nhiều phần tử

```ts
const unitSkus = items.flatMap(
  (item) => Array(item.quantity).fill(item.sku)
);
// ["A", "A", "B", "C", "C", "C"]
```

Trong ví dụ này `flatMap` tạo danh sách gồm một mục cho mỗi đơn vị sản phẩm. Nhưng nếu `quantity` rất lớn, tạo mảng lặp như vậy có thể tiêu tốn bộ nhớ. Không nên dùng chiến lược nhân bản phần tử chỉ để tính tổng số lượng.

### 12.4. Reduce: gộp nhiều dòng thành một tổng

```ts
const subtotalVnd = items.reduce(
  (sum, item) =>
    sum + item.quantity * item.unitPriceVnd,
  0
);
// 35000
```

Trong hệ thống tiền tệ, phải bảo đảm phép tính không vượt miền số nguyên an toàn; đoạn rút gọn này giả định hợp đồng đầu vào đã được kiểm tra và giới hạn tổng không vượt miền.

### 12.5. Khi nào nên kết hợp?

Để hiển thị **những dòng có số lượng lớn hơn 1**, dùng:

```ts
const selectedViews = items
  .filter((item) => item.quantity > 1)
  .map(toOrderLineView);
```

Ở đây `filter` **cố ý** làm giảm số dòng, sau đó `map` tạo biểu diễn hiển thị. Việc tách hai bước giúp ý định rõ ràng nhưng có thể tạo thêm một mảng trung gian; nếu đo đạc cho thấy đây là điểm nghẽn, có thể cân nhắc vòng lặp gộp điều kiện và biến đổi.

## 13. Truyền tham số ngoài cho quy tắc map

Không phải mọi phép chuyển đổi đều hoàn toàn độc lập với cấu hình. Ví dụ thuế, locale, tỷ giá hoặc múi giờ có thể là tham số bắt buộc.

Thay vì đọc biến toàn cục:

```ts
let displayCurrency = "VND";

function formatWithGlobal(value: number): string {
  return String(value) + " " + displayCurrency;
}
```

Có thể truyền cấu hình tường minh:

```ts
type DisplayOptions = Readonly<{
  locale: string;
  suffix: string;
}>;

function formatAmount(
  amount: number,
  options: DisplayOptions
): string {
  return amount.toLocaleString(options.locale) +
    " " + options.suffix;
}

const options: DisplayOptions = {
  locale: "vi-VN",
  suffix: "VND"
};

const formatted = [10000, 20000].map(
  (amount) => formatAmount(amount, options)
);
```

Cùng đầu vào và cùng `options` cho cùng ý nghĩa kết quả; không phải phụ thuộc vào một biến cấu hình có thể thay đổi ở nơi khác giữa lúc xử lý. Với locale và runtime khác nhau, chuỗi định dạng có thể khác về ký tự phân cách; cần xác định phạm vi kết quả có thể tái lập khi kiểm thử.

### 13.1. Tránh đọc dữ liệu ngoài thay đổi giữa các phần tử

Một callback truy vấn đồng hồ hệ thống cho từng phần tử:

```ts
const stamped = items.map((item) => ({
  ...item,
  generatedAt: Date.now()
}));
```

Các phần tử có thể nhận thời điểm hơi khác nhau và phép biến đổi không còn thuần theo `items`. Nếu yêu cầu cả lô có một thời điểm tạo snapshot, hãy tính một lần ngoài callback:

```ts
const generatedAt = Date.now();

const stampedConsistently = items.map((item) => ({
  ...item,
  generatedAt
}));
```

Phép biến đổi bây giờ phụ thuộc tường minh vào một tham số đã chọn của lô; vẫn cần phân biệt nó với dữ liệu sự kiện gốc có thời gian phát sinh riêng.

## 14. Ánh xạ có liên quan đến dữ liệu tham chiếu

Một dòng hàng chỉ có `sku`, nhưng giao diện cần tên sản phẩm. Quy tắc ánh xạ lúc này phải tham chiếu một bảng dữ liệu khác.

```ts
type CatalogItem = Readonly<{
  sku: string;
  displayName: string;
}>;

const catalog = new Map<string, CatalogItem>([
  ["SP-01", {
    sku: "SP-01",
    displayName: "Bút bi"
  }],
  ["SP-02", {
    sku: "SP-02",
    displayName: "Sổ tay"
  }]
]);

type NamedLine = Readonly<{
  sku: string;
  name: string;
  quantity: number;
}>;

function toNamedLine(
  item: OrderLine,
  bySku: ReadonlyMap<string, CatalogItem>
): ElementResult<NamedLine> {
  const product = bySku.get(item.sku);

  if (product === undefined) {
    return {
      ok: false,
      error: "SKU không có trong danh mục"
    };
  }

  return {
    ok: true,
    value: {
      sku: item.sku,
      name: product.displayName,
      quantity: item.quantity
    }
  };
}

const namedResults = lines.map(
  (item) => toNamedLine(item, catalog)
);
```

Bảng danh mục được truyền vào hàm, thay vì truy cập một global mutable. Nhưng **tính ổn định** vẫn phụ thuộc bảng đó có bị thay đổi trong lúc map hay không. Nếu cần snapshot nhất quán, hãy cung cấp một phiên bản danh mục cố định hoặc snapshot có quyền sở hữu rõ.

### 14.1. Tránh gọi API cho từng phần tử theo kiểu N+1

Một lỗi hiệu năng phổ biến là mỗi dòng hàng gọi HTTP/database để tra tên SKU:

```ts
// Minh họa ý tưởng không nên lạm dụng:
// await Promise.all(lines.map(async line =>
//   ({ ...line, product: await fetchProduct(line.sku) })
// ));
```

Với 100.000 phần tử, có thể phát sinh 100.000 yêu cầu tới dịch vụ khác. Tốt hơn trong nhiều workload:

1. Thu thập các SKU phân biệt.
2. Truy vấn danh mục theo lô nếu API hỗ trợ.
3. Xây Map tra cứu trong bộ nhớ.
4. Ánh xạ từng phần tử dựa trên snapshot đã có.
5. Xử lý SKU không tồn tại theo chính sách rõ ràng.

Giải pháp này chuyển nhiều yêu cầu lẻ thành một hoặc vài yêu cầu theo lô, nhưng cần lưu ý hạn mức, kích thước lô, lỗi từng phần và độ mới của danh mục.

## 15. Ánh xạ đồng bộ và bất đồng bộ

`Array.map` **không đợi** một callback `async` hoàn thành. Ví dụ:

```ts
async function enrichSku(sku: string): Promise<string> {
  return sku + "-OK";
}

const pending = ["A", "B"].map(async (sku) => {
  return enrichSku(sku);
});

// pending có kiểu Promise<string>[], không phải string[].
```

Nếu cần tập kết quả sau khi các promise hoàn thành:

```ts
const enriched: string[] = await Promise.all(
  ["A", "B"].map((sku) => enrichSku(sku))
);
```

`Promise.all` trả kết quả theo vị trí tương ứng với iterable đầu vào khi tất cả hoàn tất. Nếu một promise bị reject, promise tổng bị reject; điều này **không đồng nghĩa** các yêu cầu khác đã chạy tự động bị hủy.

### 15.1. Cẩn thận với độ đồng thời

Chạy `Promise.all` trên một triệu tác vụ I/O có thể làm quá tải dịch vụ ngoài, giới hạn kết nối hoặc RAM. Cần:

- Giới hạn số tác vụ đồng thời.
- Gom nhóm hoặc phân trang yêu cầu nếu có API hỗ trợ.
- Đặt timeout, retry có giới hạn và chính sách idempotency.
- Phân biệt lỗi tạm thời với lỗi dữ liệu.
- Theo dõi throughput, độ trễ và số tác vụ đang chờ.

Ánh xạ bất đồng bộ không loại bỏ yêu cầu quản lý backpressure và quyền sở hữu tài nguyên.

### 15.2. Giữ nguyên thứ tự hay xử lý ngay khi hoàn tất?

Với `Promise.all`, kết quả cuối cùng được xếp theo thứ tự đầu vào, không phải thứ tự hoàn tất. Nếu yêu cầu xử lý ngay theo thứ tự hoàn tất để giảm độ trễ, đó là một chiến lược điều phối khác; phải xem quan hệ thứ tự nghiệp vụ có bị ảnh hưởng không.

## 16. Khi dữ liệu lớn: eager, lazy và streaming map

`Array.map` thường tạo một mảng mới chứa kết quả, do đó cần đủ bộ nhớ để giữ cả dữ liệu đầu vào lẫn đầu ra trong lúc chuyển đổi. Với dữ liệu nhỏ hoặc trung bình, cách này dễ đọc và rất hữu ích.

Khi có hàng triệu phần tử hoặc luồng dài không giới hạn, có thể cân nhắc **ánh xạ lười** (*lazy mapping*), xử lý theo đoạn hoặc streaming.

### 16.1. Ánh xạ bằng generator

```ts
function* mapIterable<A, B>(
  source: Iterable<A>,
  transform: (value: A) => B
): IterableIterator<B> {
  for (const item of source) {
    yield transform(item);
  }
}

const generated = mapIterable(
  [1, 2, 3],
  (n) => n * n
);

for (const square of generated) {
  console.log(square); // 1, 4, 9
}
```

Khi duyệt generator, mỗi giá trị mới được tạo khi consumer yêu cầu. Không cần xây cả mảng kết quả nếu consumer xử lý rồi thải bỏ từng phần tử. Nhưng:

- Nếu gọi `Array.from(generated)`, kết quả vẫn được giữ thành mảng.
- Nếu nguồn đang ở RAM, bản thân nguồn không biến mất.
- Generator có thể giữ trạng thái duyệt; không nên coi mọi nguồn/generator là tái lặp được.
- Khi dữ liệu đến từ I/O bất đồng bộ, cần cơ chế async iterable hoặc stream phù hợp.

### 16.2. Biến đổi theo lô có giới hạn bộ nhớ

```ts
function processInChunks<A, B>(
  source: readonly A[],
  chunkSize: number,
  transform: (value: A) => B,
  consume: (chunk: readonly B[]) => void
): void {
  if (!Number.isSafeInteger(chunkSize) ||
      chunkSize < 1) {
    throw new RangeError("chunkSize không hợp lệ");
  }

  for (let start = 0; start < source.length; start += chunkSize) {
    const end = Math.min(start + chunkSize, source.length);
    const chunk: B[] = [];

    for (let i = start; i < end; i++) {
      chunk.push(transform(source[i]));
    }

    consume(chunk);
  }
}
```

Hàm tạo tối đa một lô đầu ra cỡ `chunkSize` mỗi lần gọi `consume`, **nếu** consumer không giữ lại các lô trước. Nó không giảm bộ nhớ của mảng nguồn đang có sẵn. Nếu `consume` là bất đồng bộ, cần thiết kế và `await` luồng tiêu thụ thay vì dùng hàm đồng bộ này, nếu không dễ phá vỡ backpressure.

### 16.3. Chọn kích thước lô theo điều gì?

Kích thước lô là một đánh đổi:

| Lô nhỏ | Lô lớn |
| --- | --- |
| Bộ nhớ đệm ít hơn | Bộ nhớ đệm có thể nhiều hơn |
| Kết quả đầu tiên có thể xuất hiện sớm | Có thể phải chờ đủ lô trước khi gửi |
| Overhead điều phối có thể lớn hơn | Giảm overhead mỗi phần tử trong một số pipeline |
| Dễ hủy hoặc thử lại từng đoạn | Cần cân nhắc thử lại cả lô và cô lập lỗi |

Đặt mục tiêu đo cả **throughput** và **độ trễ đầu cuối**, không chỉ thời gian chạy của một callback.

## 17. Map và bố trí dữ liệu trong bộ nhớ

Trong Data Oriented Programming, ánh xạ còn là cách **chuyển từ biểu diễn tiện cho nghiệp vụ** sang biểu diễn thuận tiện cho một workload tính toán.

### 17.1. Array of Structures (AoS) và Structure of Arrays (SoA)

Ví dụ trạng thái hạt:

```ts
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: readonly Particle[] = [
  { x: 1, y: 2, vx: 3, vy: 4 },
  { x: 5, y: 6, vx: 7, vy: 8 }
];
```

Đây là **danh sách bản ghi ở mức logic**. Trong JavaScript, mỗi object có thể là một đối tượng do engine quản lý; không được tự giả định `Particle[]` có bố trí vật lý liên tục giống mảng `struct` trong ngôn ngữ hệ thống.

Nếu workload chỉ quét `x` và `vx` để cập nhật vị trí X, có thể chuyển về các cột:

```ts
type ParticleColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function toParticleColumns(
  source: readonly Particle[]
): ParticleColumns {
  const n = source.length;
  const x = new Float64Array(n);
  const y = new Float64Array(n);
  const vx = new Float64Array(n);
  const vy = new Float64Array(n);

  for (let i = 0; i < n; i++) {
    const p = source[i];
    x[i] = p.x;
    y[i] = p.y;
    vx[i] = p.vx;
    vy[i] = p.vy;
  }

  return { x, y, vx, vy };
}
```

Đây là một phép chuyển đổi toàn tập từ các bản ghi sang các mảng trường, liên quan chặt với tư duy ánh xạ. Nó không đơn thuần là `source.map(...)` tạo một object cho mỗi phần tử, vì đầu ra là **một cấu trúc chứa các cột**.

### 17.2. Tại sao dùng vòng lặp thay vì bốn lần map?

Có thể viết:

```ts
const xs = particles.map((p) => p.x);
const ys = particles.map((p) => p.y);
```

Nhưng nếu cần `Float64Array`, phải xây hoặc chuyển thêm; nếu đọc bốn trường, bốn phép `map` tạo nhiều vòng duyệt và mảng trung gian. Vòng lặp một lượt có thể điền trực tiếp vào các typed array đã cấp phát.

Đây là ví dụ khi **cách diễn đạt logic** và **cách triển khai vật lý** không nhất thiết trùng nhau. Điều quan trọng là đầu ra đúng và chi phí được đo trong workload thật.

### 17.3. Lưu ý đơn vị và độ chính xác

`Float64Array` dùng số thực double, gần với biểu diễn `number` JavaScript. Nếu chuyển sang `Float32Array`, có thể mất chính xác. Với tọa độ mô phỏng, sai số có thể chấp nhận nếu đã định nghĩa ngưỡng; với số tiền hoặc định danh lớn, không nên giảm độ chính xác để tiết kiệm bộ nhớ khi chưa có hợp đồng phù hợp.

Việc gán vào typed array cũng có thể chuyển đổi giá trị đầu vào theo quy tắc runtime. Vì thế, nên validate dữ liệu trước khi chuyển bố trí.

### 17.4. ECS, locality và SIMD

- **ECS:** các system có thể duyệt các tập component đồng nhất. Bước ánh xạ từ dữ liệu nạp hoặc cấu hình sang component phải giữ kiểu và bất biến trước khi lưu vào kho ECS.
- **Locality:** dữ liệu liên tục và trường truy cập cùng nhau có thể giúp CPU sử dụng cache hiệu quả hơn.
- **SIMD:** phép tính cùng loại trên nhiều phần tử có thể thích hợp cho vectorization, nhưng dùng typed array hoặc SoA **không tự chứng minh** runtime đã dùng SIMD.
- **Batch:** có thể giảm overhead chuyển dữ liệu hoặc điều phối, song cũng có chi phí bộ nhớ đệm và độ trễ.

Nếu các phép map chỉ chạy một lần rồi bỏ dữ liệu, chi phí chuyển bố trí có thể lớn hơn lợi ích vòng lặp. Nếu dữ liệu được dùng lại hàng trăm lần, chi phí đó có thể được phân bổ.

## 18. Độ phức tạp thời gian và bộ nhớ

Với mảng dày đặc gồm `n` phần tử, callback chạy `O(1)` thời gian và tạo kết quả kích thước cố định, `Array.map` thường có:

\[
T(n) = O(n),\quad S_{\text{output}}(n) = O(n)
\]

Đây là phân tích mức thuật toán. Chi phí thực tế phụ thuộc:

- Callback có tra cứu map, đọc dữ liệu lồng, cấp phát object hoặc format chuỗi không.
- Kích thước phần tử và chi phí quản lý runtime.
- Dữ liệu nằm trong cache hay phải truy cập RAM.
- Có xảy ra GC hay cấp phát liên tục không.
- Có chuyển đổi giữa biểu diễn API và biểu diễn tính toán không.
- Có I/O bất đồng bộ hay concurrency không.
- Có thể gộp nhiều phép biến đổi trong một lượt duyệt không.

Một callback có chi phí `O(m)` sẽ làm cả phép ánh xạ có chi phí xấp xỉ `O(nm)`. Ví dụ, nếu mỗi phần tử tìm tên SKU bằng cách duyệt toàn danh mục `m` phần tử, ta có thể có chi phí gần `O(nm)`; xây Map tra cứu trước có thể thay đổi đáng kể chi phí tổng, nhưng phải tính cả thời gian xây Map.

### 18.1. Không khẳng định `map` luôn nhanh hơn `for`

Trong JavaScript, tốc độ `Array.map` và vòng lặp `for` phụ thuộc engine, kiểu dữ liệu, callback, phương thức cấp phát, JIT và mức tải. `map` thường rõ ý định và giảm lỗi viết vòng lặp; vòng lặp thủ công có thể thuận tiện khi:

- Cần kết hợp nhiều bước trong một lượt duyệt.
- Muốn điền vào bộ đệm đã cấp phát.
- Muốn dừng sớm khi lỗi.
- Cần kiểm soát thứ tự xử lý và tạo giá trị trung gian.

Cần benchmark **cùng ngữ nghĩa và cùng đầu ra** trước khi kết luận hiệu năng.

### 18.2. Đo cả chi phí chuyển đổi

Giả sử muốn tối ưu W1 = tính tổng trên 1 triệu dòng:

| Thành phần | Mảng object | SoA sau chuyển đổi |
| --- | --- | --- |
| Parse và validate | Cần đo | Cần đo |
| Chuyển bố trí | Có thể không cần | Có chi phí riêng |
| Lặp tính toán | Cần đo | Cần đo |
| Truy cập hoặc cập nhật theo ID | Cần đo | Có thể cần chỉ mục bổ sung |
| Bộ nhớ đỉnh | Cần đo | Cần đo cả lúc tồn tại hai biểu diễn |
| Tính dễ hiểu | Đánh giá | Đánh giá |

Nếu SoA nhanh hơn ở vòng tính toán nhưng phải chuyển mỗi lần nhận yêu cầu, lợi ích tổng thể có thể thấp hoặc âm. Ngược lại, nếu tạo một lần và quét nhiều lần, bố trí theo cột có thể có lợi. Đây là lý do quyết định cấu trúc cần dựa trên **vòng đời và mẫu truy cập** của dữ liệu.

## 19. Thiết kế phép map có thể kiểm thử

Bài kiểm thử nên xác nhận **kết quả**, **bất biến** và **không có thay đổi ngoài ý muốn**, không chỉ xác nhận code chạy thành công.

### 19.1. Các ca kiểm thử thiết yếu

| Ca | Dữ liệu | Kỳ vọng |
| --- | --- | --- |
| Hai dòng hợp lệ | SP-01, SP-02 | Hai DTO, đúng thứ tự |
| Tổng một dòng | `2 × 15000` | `lineTotalVnd=30000` |
| Danh sách rỗng | `[]` | Nếu hàm map độc lập thì trả `[]`; nếu hợp đồng đơn hàng cấm rỗng thì decoder từ chối |
| Sai kiểu | `quantity="2"` | Decoder từ chối trước map |
| Sai miền | `quantity=-1` | Decoder từ chối |
| Giá bằng 0 | `unitPriceVnd=0` | Thành tiền bằng 0 nếu hợp đồng cho phép |
| Số nguyên cận trên | Theo miền đã công bố | Không mất chính xác |
| Định danh | Hai dòng cùng SKU | Không tự loại trùng |
| Dữ liệu nguồn | Snapshot trước/sau map | Không bị sửa |
| Mảng thưa | Thiếu phần tử tại một vị trí | Được xử lý hoặc từ chối theo hợp đồng |
| Lỗi một phần tử | Hàm transform trả lỗi | Không âm thầm làm mất phần tử |
| Bản ghi lồng nhau | Có object con | Không giả định bản sao sâu |

### 19.2. Ví dụ test trực tiếp

```ts
const testLines: readonly OrderLine[] = [
  { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
  { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
];

const before = JSON.stringify(testLines);
const testViews = testLines.map(toOrderLineView);

if (testViews.length !== testLines.length) {
  throw new Error("Map làm đổi số phần tử");
}

if (testViews[0].sku !== "SP-01" ||
    testViews[1].sku !== "SP-02") {
  throw new Error("Map làm sai thứ tự");
}

if (testViews[0].lineTotalVnd !== 30000 ||
    testViews[1].lineTotalVnd !== 20000) {
  throw new Error("Sai phép tính thành tiền");
}

if (JSON.stringify(testLines) !== before) {
  throw new Error("Dữ liệu nguồn bị sửa");
}
```

Cách so sánh qua `JSON.stringify` chỉ thích hợp với ví dụ nhỏ có dữ liệu JSON đơn giản và thứ tự ổn định; nó không phải phép so sánh sâu tổng quát cho Map, Set, vòng tham chiếu, `undefined` hoặc các kiểu runtime khác. Trong test thực, có thể dùng assertion/deep-equality phù hợp.

### 19.3. Kiểm thử tính chất

Với các bộ dữ liệu sinh tự động trong miền hợp lệ, có thể kiểm tra:

1. `views.length === lines.length` với danh sách dày đặc.
2. Với mọi `i`: `views[i].sku === lines[i].sku`.
3. Với mọi `i`: `views[i].lineTotalVnd === lines[i].quantity * lines[i].unitPriceVnd`.
4. Ánh xạ không làm thay đổi dữ liệu nguồn.
5. Gọi lại phép biến đổi với cùng đầu vào và cùng cấu hình cho cùng dữ liệu đầu ra theo hợp đồng.
6. Dữ liệu đã hợp lệ được ánh xạ thành dữ liệu thỏa schema đầu ra.
7. Nếu có lỗi, chính sách lỗi được thực thi nhất quán ở các vị trí khác nhau.

Nếu dùng dữ liệu sinh có seed, cần ghi lại seed và cấu hình để tái hiện lỗi. Các trường hợp số ở cận trên nên có test riêng vì dữ liệu ngẫu nhiên khó bảo đảm chạm đúng biên.

## 20. Lỗi thường gặp khi ánh xạ dữ liệu

| Sai lầm | Vì sao gây vấn đề | Cách khắc phục |
| --- | --- | --- |
| Ép `unknown as Type` rồi map | Dữ liệu chưa được xác thực vẫn có thể sai | Parse/validate, tạo mô hình miền hợp lệ |
| Nhầm `map` với `filter` | Số phần tử hoặc ý nghĩa kết quả không phù hợp | Xác định rõ biến đổi một-vào-một hay chọn lọc |
| Dùng chỉ số mảng làm ID vĩnh viễn | ID thay đổi khi sắp xếp/lọc | Giữ mã định danh miền |
| Sửa object nguồn trong callback | Khó kiểm thử và tạo trạng thái dùng chung | Tạo kết quả mới; quản lý quyền sở hữu |
| Cho rằng `{...item}` là sao chép sâu | Object lồng vẫn được chia sẻ | Sao chép nhánh cần thiết hoặc snapshot |
| Bỏ bản ghi khi transform lỗi mà không báo | Mất dữ liệu và sai đếm | `Result` theo phần tử hoặc lỗi cả lô |
| Format tiền rồi dùng chuỗi để tính toán | Sai đơn vị, lỗi parse và làm tròn | Tính bằng giá trị miền, format tại ranh giới |
| `map(async ...)` nhưng dùng ngay như giá trị | Đầu ra thực chất là Promise[] | `await Promise.all` hoặc điều phối giới hạn concurrency |
| Một lần lookup API cho mỗi phần tử | N+1 request, tải cao | Tra dữ liệu tham chiếu theo lô, xây Map |
| Tạo nhiều mảng trung gian cho workload nóng | Chi phí cấp phát/GC và truy cập bộ nhớ | Đo rồi cân nhắc gộp bước/stream/buffer |
| Chuyển kiểu số sang typed array trước validation | Có thể cắt số hoặc làm tròn sai | Kiểm tra miền trước khi chuyển bố trí |
| Giả định mảng JavaScript luôn dày đặc | `map` bỏ qua vị trí trống | Xác định hợp đồng và kiểm tra hole |
| Kết luận SIMD từ việc dùng SoA | Thiếu bằng chứng thực thi | Profile/đo trên runtime và phần cứng mục tiêu |
| Chỉ tối ưu vòng map, bỏ chi phí parse/serialize | Kết quả không phản ánh pipeline thực | Đo core và end-to-end |

## 21. Bài tập thực hành

### Bài 1 — Viết phép ánh xạ đơn giản

Cho:

```ts
const celsius = [0, 20, 37];
```

Viết phép `map` tạo danh sách số Fahrenheit theo công thức:

\[
F = \frac{9}{5} C + 32
\]

Nêu điều kiện cần kiểm tra nếu dữ liệu được lấy từ JSON chưa tin cậy.

### Bài 2 — Chuyển biểu diễn sản phẩm

Cho kiểu đầu vào:

```ts
type RawProduct = {
  productId: string;
  title: string;
  priceVnd: number;
};
```

Hãy xây `ProductCard` có `id`, `label` và `priceText`; viết hàm chuyển một phần tử, sau đó dùng `map` trên danh sách. Phân biệt dữ liệu phục vụ tính tiền và chuỗi hiển thị.

### Bài 3 — Map hay filter?

Một danh sách sự kiện có `status` bằng `"success"` hoặc `"failed"`. Yêu cầu là tạo tên và mã của **chỉ các sự kiện thành công**. Nên dùng những phép nào? Vì sao chỉ dùng `map` không đủ nếu muốn danh sách đầu ra nhỏ hơn?

### Bài 4 — Mảng lồng nhau và shallow copy

Một danh sách người dùng có `profile.address.city`. Viết phép map tạo danh sách mới, thay thành phố trong bản ghi đầu ra mà không thay đổi bản ghi gốc. Giải thích vì sao spread object ngoài là chưa đủ.

### Bài 5 — Xử lý lỗi từng phần tử

Một lô có bốn chuỗi biểu diễn số lượng: `["2", "0", "abc", "5"]`. Hợp đồng decoder cho phép chuỗi số nguyên dương viết bằng chữ số thập phân ASCII, không chấp nhận số 0. Thiết kế phép map trả `Result<number>` cho từng phần tử và giữ vị trí. Kết quả nào được chấp nhận và từ chối?

### Bài 6 — Async map và giới hạn concurrency

Một mảng có 50.000 mã sản phẩm cần lấy tên từ API. Vì sao `Promise.all(ids.map(fetchProduct))` có thể gây vấn đề? Đề xuất chiến lược xử lý theo lô, giới hạn đồng thời và giữ liên kết giữa mã đầu vào với kết quả/lỗi.

### Bài 7 — Phân tích hiệu năng

Một giải pháp A dùng `Array.map` tạo DTO rồi quét tính tổng. Giải pháp B chuyển sang typed arrays trước và dùng vòng lặp. Hãy liệt kê những chi phí nào phải đo để so sánh công bằng, đồng thời nêu điều kiện khiến B có thể có lợi.

### Bài 8 — Tính đúng đắn của pipeline

Bạn có một luồng sự kiện cần giữ thứ tự theo `cartId`. Một sự kiện không thể chuyển sang mô hình mới. Có được bỏ sự kiện đó rồi map các sự kiện sau không? Đề xuất cách giữ tính nhất quán và cơ chế theo dõi lỗi.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.**

```ts
const fahrenheit = celsius.map((c) => c * 9 / 5 + 32);
// [32, 68, 98.6]
```

Nếu dữ liệu đến từ JSON, cần kiểm tra mảng, từng phần tử là số hữu hạn trong miền mong muốn trước khi biến đổi.

**Bài 2.** Định nghĩa `toCard(product)` trả `{id: product.productId, label: product.title, priceText: ...}`, sau đó `products.map(toCard)`. Giữ `priceVnd` dạng số ở mô hình miền khi còn cần tính tiền.

**Bài 3.** Dùng `events.filter(e => e.status === "success").map(e => ({id:e.id,name:e.name}))`. `filter` thay đổi số phần tử, `map` đổi hình dạng các phần tử được giữ.

**Bài 4.** Cần tạo bản sao cho nhánh `profile` và `address`, ví dụ `{...u, profile:{...u.profile,address:{...u.profile.address,city:"Da Nang"}}}`. Chỉ spread `u` vẫn chia sẻ tham chiếu ở những object lồng.

**Bài 5.** `"2"` và `"5"` hợp lệ; `"0"` sai miền; `"abc"` sai định dạng. Nên dùng biểu thức `/^[0-9]+$/` kết hợp chuyển đổi và kiểm tra `Number.isSafeInteger`, lớn hơn 0, giữ `index` trong kết quả.

**Bài 6.** 50.000 promise đồng thời có thể quá tải API và RAM. Nên gom các mã theo batch nếu API hỗ trợ, giới hạn số request đang chạy, có timeout/retry có giới hạn, ghi kết quả theo `id` hoặc vị trí, phân biệt lỗi tạm thời và lỗi không hợp lệ.

**Bài 7.** Đo parse, validate, chi phí tạo DTO, chi phí chuyển đổi, quét lõi, cấp phát/GC, bộ nhớ đỉnh, cập nhật, độ chính xác số và end-to-end. B có thể có lợi khi quét nhiều lần hoặc dữ liệu lớn, bố trí liên tục phù hợp với mẫu truy cập.

**Bài 8.** Không nên tự ý bỏ một sự kiện khi trạng thái sau phụ thuộc nó. Có thể tạm dừng partition theo `cartId`, cách ly thông điệp lỗi, phát lại sau khi sửa/triển khai decoder và dùng định danh sự kiện để tránh nhân đôi tác dụng phụ.

</details>

## 22. Bảng kiểm trước khi đưa phép ánh xạ vào hệ thống

- [ ] Tôi đã mô tả kiểu và bất biến **đầu vào**.
- [ ] Tôi biết dữ liệu từ ngoài đã được parse/validate ở đâu.
- [ ] Tôi đã định nghĩa kiểu, ý nghĩa và đơn vị **đầu ra**.
- [ ] Tôi biết `map` có giữ số lượng và thứ tự như yêu cầu hay không.
- [ ] Tôi không sử dụng chỉ số như mã định danh nghiệp vụ khi thứ tự có thể thay đổi.
- [ ] Tôi đã quy định xử lý lỗi từng phần tử hay cả lô.
- [ ] Tôi biết callback có tác dụng phụ hoặc sửa đối tượng nguồn hay không.
- [ ] Tôi đã xem xét chia sẻ tham chiếu khi đầu ra chứa object lồng nhau.
- [ ] Tôi đã kiểm soát giới hạn số nguyên, độ chính xác và cách định dạng.
- [ ] Tôi đã xác định chi phí tra cứu dữ liệu tham chiếu và I/O.
- [ ] Với tập lớn, tôi đã xem xét streaming, batch hoặc giới hạn concurrency.
- [ ] Nếu tối ưu SoA/ECS/SIMD, tôi đã đo workload và bảo toàn ngữ nghĩa.

## 23. Thuật ngữ và kết luận

- **Mapping / ánh xạ:** áp dụng một quy tắc biến đổi cho mỗi phần tử và tạo biểu diễn kết quả tương ứng.
- **Element transform:** hàm nhận một phần tử và trả phần tử biểu diễn mới.
- **DTO (*Data Transfer Object*):** cấu trúc dữ liệu dùng để truyền giữa các lớp/dịch vụ, thường khác mô hình miền.
- **Pure function / hàm thuần:** cùng đầu vào cho cùng kết quả theo phạm vi đã định, không gây tác dụng phụ quan sát được.
- **Immutability / bất biến:** không sửa giá trị đã tạo; khác với việc chỉ có khai báo `readonly` ở TypeScript.
- **Shallow copy / bản sao nông:** sao chép lớp ngoài nhưng có thể chia sẻ object lồng.
- **Cardinality / số lượng phần tử:** số phần tử của tập đầu vào/đầu ra trong thao tác đang xét.
- **Filter / FlatMap / Reduce:** lần lượt là lọc, ánh xạ có thể tạo nhiều phần tử rồi làm phẳng, và tích lũy.
- **Result:** kiểu kết quả thể hiện tường minh thành công hoặc thất bại.
- **Eager / Lazy:** tạo toàn bộ kết quả ngay hoặc tạo giá trị khi được yêu cầu.
- **Streaming map:** biến đổi dữ liệu dần theo luồng, không nhất thiết giữ toàn bộ đầu ra.
- **Backpressure:** điều tiết tốc độ sản xuất dữ liệu khi consumer không theo kịp.
- **AoS / SoA:** cách tổ chức dữ liệu theo bản ghi hoặc theo từng cột trường.
- **ECS:** mô hình Entity–Component–System dành cho dữ liệu thực thể và hệ thống xử lý.
- **Locality:** mức độ dữ liệu được truy cập gần nhau trong bộ nhớ, ảnh hưởng tới cache.
- **SIMD:** cơ chế một chỉ thị xử lý nhiều phần tử, cần điều kiện và bằng chứng thực thi.

**Kết luận:** Ánh xạ từng phần tử là công cụ cơ bản để tách **biểu diễn nguồn** khỏi **biểu diễn phục vụ mục đích mới**. Một phép map đáng tin cậy bắt đầu từ đầu vào có hợp đồng, công bố rõ quy tắc chuyển đổi, giữ những bất biến cần thiết và trả lỗi theo chính sách minh bạch. Khi tập dữ liệu lớn, có thể chuyển từ `Array.map` sang xử lý theo lô, streaming hoặc bố trí bộ nhớ chuyên biệt, nhưng phải kiểm chứng rằng cả ý nghĩa nghiệp vụ và tính đúng đắn vẫn được giữ nguyên trước khi đánh giá lợi ích hiệu năng.
