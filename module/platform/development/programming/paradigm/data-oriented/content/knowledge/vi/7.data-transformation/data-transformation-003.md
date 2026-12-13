# Làm phẳng dữ liệu lồng nhau và phối hợp nhiều nguồn

Trong **Data-Oriented Programming (DOP)**, dữ liệu đầu vào thường không nằm sẵn ở hình dạng thuận lợi nhất cho phép xử lý. Một đơn hàng có danh sách mặt hàng lồng bên trong; thông tin khách hàng nằm ở dịch vụ khác; giá sản phẩm đến từ bảng giá có phiên bản riêng. Để thống kê doanh thu, tính tiền hoặc xuất báo cáo, chương trình phải **làm phẳng** (*flatten*) cấu trúc lồng nhau và **phối hợp nhiều nguồn** (*join/enrich*).

Hai công việc này trông đơn giản nhưng có nhiều quyết định nghiệp vụ: một hàng đầu ra đại diện cho điều gì, khóa nào dùng để ghép, dữ liệu thiếu được xử lý ra sao, có được nhân bản bản ghi hay không, và nguồn nào cung cấp giá trị tại thời điểm tính. Một pipeline rõ hợp đồng giúp giảm trạng thái biến đổi và tách thuật toán xử lý khỏi nguồn lưu trữ; khi cần tối ưu, ta có thể thay cấu trúc bộ nhớ hoặc xử lý theo lô mà vẫn giữ cùng ngữ nghĩa.

Bài thuộc chương **Biến đổi dữ liệu** của module `DATA_ORIENTED_PROGRAMMING`. Sau bài này, bạn có thể:

1. Phân biệt làm phẳng danh sách con với việc hợp nhất tất cả thuộc tính thành một object lớn.
2. Xác định **độ hạt** (*grain*) và các khóa nhận dạng hàng trong kết quả.
3. Chọn kiểu join, bảo vệ tính duy nhất và phát hiện hiện tượng nhân số hàng.
4. Thiết kế các bước kiểm tra, chuẩn hóa, làm phẳng, ghép, tính toán và tổng hợp tách biệt.
5. Xử lý trường hợp thiếu dữ liệu, không đồng bộ phiên bản và hiệu năng của tập dữ liệu lớn.

## 1. Xác định hàng đầu ra đại diện cho điều gì

Giả sử có ba nguồn:

| Nguồn | Hình dạng chính | Khóa | Dữ liệu cần dùng |
| --- | --- | --- | --- |
| `Orders` | Một đơn hàng chứa mảng `lines` | `orderId` | `customerId`, `sku`, `quantity` |
| `Customers` | Mỗi khách hàng là một bản ghi | `customerId` | `city` |
| `Products` | Mỗi sản phẩm có một đơn giá trong snapshot | `sku` | `unitPriceVnd` |

Một đơn hàng có thể có nhiều dòng, nhưng mỗi dòng chỉ cần ghép với **một** khách hàng và **một** sản phẩm tương ứng. Đầu ra có thể chọn hai độ hạt khác nhau:

- **Một hàng trên mỗi dòng đơn hàng:** phù hợp tính thành tiền, tìm sản phẩm bán chạy, tổng hợp theo thành phố.
- **Một hàng trên mỗi đơn hàng:** phù hợp doanh thu theo đơn, số dòng trong đơn, tổng chi tiêu của khách.

Đây là những tập dữ liệu **khác độ hạt**. Trộn chúng vào cùng một cấu trúc mà không ghi rõ ý nghĩa của một hàng sẽ dễ làm cộng trùng doanh thu.

### 1.1. Dữ liệu lồng nhau đầu vào

Ví dụ JSON đơn hàng:

```json
[
  {
    "orderId": "DH-101",
    "customerId": "KH-01",
    "lines": [
      { "sku": "BUT", "quantity": 2 },
      { "sku": "SACH", "quantity": 1 }
    ]
  },
  {
    "orderId": "DH-102",
    "customerId": "KH-02",
    "lines": [{ "sku": "BUT", "quantity": 3 }]
  }
]
```

Trong đầu vào có **2 đơn hàng** nhưng **3 dòng hàng**. Nếu mục tiêu là “một hàng trên mỗi dòng đơn”, cần triển khai mảng `lines` (*explode*) và giữ lại các trường cấp cha cần dùng.

### 1.2. Kết quả sau khi làm phẳng, trước khi join

| orderId | lineNo | customerId | sku | quantity |
| --- | ---: | --- | --- | ---: |
| DH-101 | 1 | KH-01 | BUT | 2 |
| DH-101 | 2 | KH-01 | SACH | 1 |
| DH-102 | 1 | KH-02 | BUT | 3 |

Mỗi dòng giờ có hợp đồng độc lập: `{ orderId, lineNo, customerId, sku, quantity }`. Bộ đôi `(orderId, lineNo)` nhận dạng dòng trong **snapshot đầu vào này**, nếu số thứ tự dòng là duy nhất trong từng đơn.

**Lưu ý:** `lineNo` lấy từ vị trí trong mảng không phải khóa bền vững nếu người dùng được chèn hoặc sắp xếp lại các dòng. Để lưu trữ lâu dài, cập nhật hoặc khử trùng lặp, nên dùng `lineId` ổn định từ nguồn nếu có. Trong các kết quả phân tích ngắn hạn, `lineNo` có thể đủ nếu thứ tự đầu vào được cam kết.

## 2. Ba thao tác dễ bị gọi chung là “làm phẳng”

Từ “flatten” có thể chỉ những phép biến đổi khác nhau. Hãy nêu **đầu vào, đầu ra và cardinality** thay vì chỉ ghi “làm phẳng JSON”.

| Phép biến đổi | Đầu vào | Đầu ra | Số hàng |
| --- | --- | --- | --- |
| **Trải thuộc tính** (*object flatten*) | `{id, address: {city, district}}` | `{id, addressCity, addressDistrict}` | Thường giữ nguyên. |
| **Triển khai phần tử mảng** (*explode/unnest*) | `{orderId, lines: [a, b]}` | Hai hàng: `{orderId, ...a}`, `{orderId, ...b}` | Có thể tăng. |
| **Tổng hợp** (*group/reduce*) | Nhiều dòng đã làm phẳng | Một hàng theo `orderId` | Thường giảm. |
| **Ghép với nguồn khác** (*join/enrich*) | Dòng đơn hàng + bảng sản phẩm | Dòng có thêm đơn giá | Giữ nguyên, tăng hoặc giảm tùy kiểu join và tính duy nhất của khóa. |

Đối với cấu trúc nhiều tầng, có thể làm phẳng theo từng cấp. Ví dụ đơn hàng chứa nhiều kiện, mỗi kiện chứa nhiều sản phẩm: triển khai kiện trước rồi sản phẩm. Nhưng nếu hai mảng con **độc lập** (như `lines` và `coupons`), triển khai cả hai cùng lúc có thể tạo **tích Descartes**: 3 mặt hàng × 2 mã giảm giá thành 6 hàng. Kết quả này chỉ đúng nếu nghiệp vụ thực sự yêu cầu mọi cặp mặt hàng–mã giảm giá.

### Mảng rỗng, trường thiếu và `null`

Giả sử:

```json
{
  "orderId": "DH-103",
  "customerId": "KH-03",
  "lines": []
}
```

Nếu triển khai mảng theo kiểu chỉ phát hàng cho phần tử tồn tại, đơn `DH-103` tạo **0 hàng**. Điều đó không đồng nghĩa đơn hàng không tồn tại. Nếu báo cáo cần đếm cả đơn không có mặt hàng, phải giữ một **tập đơn hàng riêng** hoặc dùng phép mở rộng giữ hàng cha theo chính sách xác định.

Không nên tùy tiện thay `lines: null`, `lines` không có, và `lines: []` bằng cùng một giá trị:

- **Thiếu trường:** dữ liệu không tuân hợp đồng hoặc schema phiên bản cũ.
- **`null`:** có thể biểu diễn “chưa biết/không áp dụng”, nếu hợp đồng cho phép.
- **Mảng rỗng:** danh sách hợp lệ nhưng hiện không có phần tử, nếu nghiệp vụ cho phép.

Trong ví dụ xuyên suốt, đơn hàng bắt buộc có **ít nhất một dòng**. Vì vậy mảng rỗng, thiếu hoặc `null` được trả về dưới dạng **lỗi dữ liệu**, không âm thầm bị bỏ khỏi doanh thu.

## 3. Phối hợp nhiều nguồn: khóa, quan hệ và kiểu join

Sau khi làm phẳng dòng đơn hàng, ta muốn bổ sung:

- `city` bằng cách ghép `customerId` với bảng `Customers`.
- `unitPriceVnd` bằng cách ghép `sku` với bảng `Products`.
- `amountVnd = quantity × unitPriceVnd` bằng phép tính trên giá trị đã ghép.

### 3.1. Phải xác định cardinality trước khi join

Một dòng đơn có **một** mã sản phẩm; tuy nhiên không có gì đảm bảo bảng giá chỉ có một hàng cho mỗi `sku` nếu chứa nhiều phiên bản hoặc nhiều mức giá. Tùy dữ liệu:

| Quan hệ | Ví dụ | Hệ quả khi join |
| --- | --- | --- |
| N:1 (*many-to-one*) | Nhiều dòng đơn dùng cùng một sản phẩm có đúng một đơn giá trong snapshot | Mỗi dòng đầu vào ghép tối đa một bản ghi giá. |
| 1:1 | Một mã đơn ghép với đúng một thông tin vận chuyển | Thường không đổi số hàng nếu cả hai phía đầy đủ và duy nhất. |
| 1:N | Một đơn ghép với nhiều sự kiện giao hàng | Mỗi đơn có thể xuất hiện nhiều lần. |
| N:M | Nhiều mặt hàng ghép với nhiều khuyến mãi đủ điều kiện | Số cặp ghép có thể tăng rất nhanh. |

Ví dụ một dòng đơn hàng `BUT` ghép với **hai** giá `BUT` (giá hiện tại và giá cũ), nếu không lọc theo phiên bản thì kết quả có hai dòng thành tiền. Một phép `SUM(amountVnd)` sau đó có thể bị **đếm đôi**. Vì vậy, nếu hợp đồng yêu cầu mỗi `sku` có một giá, hãy kiểm tra trùng khóa **trước khi join**; không tự chọn “bản ghi đầu tiên”.

### 3.2. Các kiểu join

| Kiểu join | Ý nghĩa | Khi nên dùng |
| --- | --- | --- |
| **Inner join** | Chỉ giữ hàng khớp cả hai phía | Khi chỉ quan tâm bản ghi có tham chiếu đầy đủ và chấp nhận mất hàng không khớp. |
| **Left join** | Giữ toàn bộ hàng nguồn bên trái; phần không khớp có trường tùy chọn | Khi cần biết cả các dòng chưa có thông tin bổ sung. |
| **Full outer join** | Giữ cả các hàng không khớp ở hai phía | Khi cần đối soát hoặc phát hiện bản ghi “mồ côi” từ hai nguồn. |
| **Semi join** | Giữ hàng bên trái nếu có ít nhất một đối tượng khớp; không nhân hàng theo số bản khớp | Khi kiểm tra sự tồn tại, ví dụ sản phẩm có trong danh mục. |
| **Anti join** | Chỉ giữ hàng bên trái không có bản khớp | Khi lập danh sách mã thiếu sản phẩm hoặc khách hàng. |

Trong **pipeline tính tiền** của bài, ta chọn chính sách **strict**: thiếu khách hàng hoặc sản phẩm thì **trả lỗi**, không tính một báo cáo doanh thu thiếu dữ liệu. Trong pipeline **giám sát chất lượng**, có thể dùng left/anti join để thống kê các dòng thiếu rồi chuyển sang hàng đợi xử lý. Cùng dữ liệu, khác mục tiêu thì chính sách join có thể khác.

### 3.3. Chuẩn hóa khóa trước khi ghép

Khóa có thể bị lệch định dạng giữa nguồn: `"BUT"` và `"but"`, khoảng trắng thừa, mã nội bộ khác mã công khai, hoặc kiểu dữ liệu `"0012"` khác số `12`. Không được chuẩn hóa một cách ngẫu hứng:

- Chọn **kiểu và quy tắc mã hóa chuẩn** tại ranh giới nguồn; với mã có số 0 đầu, giữ dạng chuỗi.
- Chỉ `trim`, đổi hoa/thường hay chuẩn hóa Unicode khi nghiệp vụ xác nhận các biến thể được coi là cùng một mã.
- Nếu nguồn dùng mã khác nhau, cần **bảng ánh xạ có kiểm soát**; không nên ghép theo tên hiển thị dễ thay đổi.
- Với khóa ghép nhiều trường, hãy biểu diễn khóa tổ hợp rõ ràng, ví dụ `(sku, priceVersion)`; tránh nối chuỗi mơ hồ có thể va chạm.

## 4. Pipeline có hợp đồng tường minh

Tách mỗi bước thành một phép biến đổi có mục đích:

```mermaid
flowchart TD
    A[Orders thô] --> D[Giải mã và kiểm tra]
    B[Customers từ nguồn khác] --> E[Giải mã và lập chỉ mục]
    C[Products / bảng giá] --> E
    D --> F[Triển khai lines thành dòng]
    E --> G[Join theo customerId và sku]
    F --> G
    G --> H[Tính amountVnd]
    H --> I[Tổng hợp theo orderId]
    H --> J[Xuất bảng dòng đơn]
    I --> K[Xuất bảng tổng đơn]
```

Ở mỗi ranh giới, cần xác định đầu vào đã được xác thực chưa, thứ tự có quan trọng không, tham chiếu có được chia sẻ không, và đầu ra còn giữ đủ thông tin truy vết không.

| Bước | Đầu vào | Đầu ra / bất biến quan trọng |
| --- | --- | --- |
| Giải mã nguồn | JSON, hàng DB hoặc sự kiện | Các bản ghi có trường bắt buộc và giá trị đúng miền. |
| Chuẩn hóa | Mã, thời điểm, đơn vị, giá | Kiểu thống nhất: `sku` là chuỗi, số tiền là số nguyên VND, thời điểm có hệ quy chiếu. |
| Kiểm tra duy nhất | Dữ liệu khách hàng / sản phẩm | Một giá trị cho mỗi khóa theo hợp đồng, hoặc lỗi có cấu trúc. |
| Làm phẳng | Một đơn có nhiều dòng | Mỗi dòng giữ `orderId`, thứ tự dòng và khóa tham chiếu. |
| Ghép | Dòng + chỉ mục khách hàng / sản phẩm | Không nhân bản hàng ngoài dự kiến; phát hiện khóa không khớp. |
| Tính toán | Dòng đã đủ giá trị | Thành tiền hợp lệ, không tràn số nguyên an toàn. |
| Tổng hợp | Dòng theo đơn | Một tổng trên mỗi `orderId`, không đếm trùng. |
| Xuất | Báo cáo hoặc API | Có đơn vị, khóa, version và định dạng ổn định nếu cần. |

Nguyên tắc DOP ở đây là: **dữ liệu rõ nghĩa đi qua những hàm có đầu vào và đầu ra tường minh**; phần đọc database, HTTP hoặc truyền sự kiện đặt ở adapter, không trộn vào công thức tính tiền.

## 5. Ví dụ TypeScript xuyên suốt

Đoạn code sau dùng ba **snapshot đã được giải mã và kiểm tra tại ranh giới I/O**: `orders`, `customers` và `products`. Để tập trung vào thao tác làm phẳng và join, phần ví dụ diễn tả dữ liệu bằng kiểu TypeScript; trong ứng dụng thật, dữ liệu đến từ `unknown`/JSON cần parser runtime kiểm tra cấu trúc lồng nhau, kiểu và các giới hạn trước khi truyền vào.

Quy ước nghiệp vụ:

- Mỗi đơn hàng có mã duy nhất và **ít nhất một dòng**.
- Mỗi `customerId` và mỗi `sku` xuất hiện tối đa một lần trong snapshot danh mục tương ứng.
- `quantity` là số nguyên dương an toàn; `unitPriceVnd` là số nguyên không âm an toàn.
- Thiếu khách hàng hoặc sản phẩm là **lỗi**, không bỏ qua dòng.
- Mỗi dòng giữ `lineNo` bắt đầu từ 1; thứ tự đầu ra theo thứ tự đơn và dòng đầu vào.
- Tính bằng **đồng Việt Nam**, kiểm tra tràn số nguyên an toàn.

### 5.1. Kiểu dữ liệu và kết quả có cấu trúc

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type Order = Readonly<{
  orderId: string;
  customerId: string;
  lines: readonly OrderLine[];
}>;

type Customer = Readonly<{
  customerId: string;
  city: string;
}>;

type Product = Readonly<{
  sku: string;
  unitPriceVnd: number;
}>;

type FlatLine = Readonly<{
  orderId: string;
  lineNo: number;
  customerId: string;
  city: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  amountVnd: number;
}>;

type OrderTotal = Readonly<{
  orderId: string;
  lineCount: number;
  totalVnd: number;
}>;

type Report = Readonly<{
  lines: readonly FlatLine[];
  totals: readonly OrderTotal[];
}>;

type ErrorCode =
  | "INVALID_KEY"
  | "DUPLICATE_KEY"
  | "INVALID_ORDER"
  | "MISSING_CUSTOMER"
  | "MISSING_PRODUCT"
  | "INVALID_PRICE"
  | "OVERFLOW";

type TransformError = Readonly<{ code: ErrorCode; message: string }>;
type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: TransformError }>;

function fail(code: ErrorCode, message: string):
    Readonly<{ ok: false; error: TransformError }> {
  return { ok: false, error: { code, message } };
}
```

Đầu ra `FlatLine` có một hàng trên mỗi dòng đơn; `OrderTotal` có một hàng trên mỗi đơn. Việc tách hai bảng giúp tránh nhầm “mỗi dòng” với “mỗi đơn” khi tổng hợp hoặc báo cáo.

### 5.2. Lập chỉ mục duy nhất cho nguồn được join

Thay vì quét toàn bộ bảng sản phẩm cho từng dòng đơn, lập hai chỉ mục `Map` cục bộ. Trong ví dụ, `Map` chỉ sống trong lời gọi; không xuất bản cho nơi khác sửa.

```ts
function uniqueIndex<T>(
  rows: readonly T[],
  keyOf: (row: T) => string,
  source: string,
): Result<Map<string, T>> {
  const index = new Map<string, T>();

  for (const row of rows) {
    const key = keyOf(row);
    if (typeof key !== "string" || key.trim() === "") {
      return fail("INVALID_KEY", source + ": khóa rỗng hoặc không hợp lệ");
    }
    if (index.has(key)) {
      return fail("DUPLICATE_KEY", source + ": trùng khóa " + key);
    }
    index.set(key, row);
  }

  return { ok: true, value: index };
}
```

Hàm trên kiểm tra tính duy nhất theo **chuỗi khóa nhận được**, chứ không tự quyết định `"but"` có tương đương `"BUT"` hay không. Nếu nghiệp vụ yêu cầu chuẩn hóa, làm việc đó trước khi tạo chỉ mục. Các giá trị `Customer`, `Product` cần được kiểm tra cấu trúc và miền dữ liệu tại adapter; chỉ mục không thay thế bước giải mã.

### 5.3. Làm phẳng, join, tính tiền và tổng hợp

```ts
function buildReport(
  orders: readonly Order[],
  customers: readonly Customer[],
  products: readonly Product[],
): Result<Report> {
  const customersResult = uniqueIndex(
    customers, row => row.customerId, "Customers",
  );
  if (!customersResult.ok) return customersResult;

  const productsResult = uniqueIndex(
    products, row => row.sku, "Products",
  );
  if (!productsResult.ok) return productsResult;

  const customerById = customersResult.value;
  const productBySku = productsResult.value;
  const seenOrders = new Set<string>();
  const flatLines: FlatLine[] = [];
  const orderTotals: OrderTotal[] = [];

  for (const order of orders) {
    if (typeof order.orderId !== "string" ||
        order.orderId.trim() === "" ||
        typeof order.customerId !== "string" ||
        order.customerId.trim() === "" ||
        !Array.isArray(order.lines) ||
        order.lines.length === 0) {
      return fail("INVALID_ORDER", "Đơn hàng thiếu khóa hoặc danh sách dòng");
    }
    if (seenOrders.has(order.orderId)) {
      return fail("DUPLICATE_KEY", "Trùng orderId: " + order.orderId);
    }
    seenOrders.add(order.orderId);

    const customer = customerById.get(order.customerId);
    if (customer === undefined) {
      return fail("MISSING_CUSTOMER", "Thiếu khách: " + order.customerId);
    }

    let totalVnd = 0;
    for (let i = 0; i < order.lines.length; i++) {
      const line = order.lines[i];
      if (typeof line.sku !== "string" ||
          line.sku.trim() === "" ||
          !Number.isSafeInteger(line.quantity) ||
          line.quantity <= 0) {
        return fail("INVALID_ORDER", "Dòng không hợp lệ ở " + order.orderId);
      }

      const product = productBySku.get(line.sku);
      if (product === undefined) {
        return fail("MISSING_PRODUCT", "Thiếu sản phẩm: " + line.sku);
      }
      if (!Number.isSafeInteger(product.unitPriceVnd) ||
          product.unitPriceVnd < 0) {
        return fail("INVALID_PRICE", "Giá không hợp lệ: " + line.sku);
      }

      const amountVnd = line.quantity * product.unitPriceVnd;
      const nextTotal = totalVnd + amountVnd;
      if (!Number.isSafeInteger(amountVnd) ||
          !Number.isSafeInteger(nextTotal)) {
        return fail("OVERFLOW", "Tiền vượt số nguyên an toàn ở " + order.orderId);
      }

      flatLines.push({
        orderId: order.orderId,
        lineNo: i + 1,
        customerId: order.customerId,
        city: customer.city,
        sku: line.sku,
        quantity: line.quantity,
        unitPriceVnd: product.unitPriceVnd,
        amountVnd,
      });
      totalVnd = nextTotal;
    }

    orderTotals.push({
      orderId: order.orderId,
      lineCount: order.lines.length,
      totalVnd,
    });
  }

  return { ok: true, value: { lines: flatLines, totals: orderTotals } };
}
```

Đoạn mã dùng biến `totalVnd`, `flatLines` và các `Map` **cục bộ** để tránh cấp phát không cần thiết trong vòng lặp. Đây là mutation trong phạm vi riêng của hàm; đầu vào không bị sửa, và không có kết nối database hay cache bị gọi ẩn trong phép tính. Một hệ thống cần bảo vệ kết quả khỏi việc caller sửa sau khi trả về có thể tạo snapshot bất biến hoặc quy định rõ quyền sở hữu đầu ra.

### 5.4. Chạy ví dụ với dữ liệu đã chuẩn hóa

```ts
const orders: readonly Order[] = [
  {
    orderId: "DH-101",
    customerId: "KH-01",
    lines: [
      { sku: "BUT", quantity: 2 },
      { sku: "SACH", quantity: 1 },
    ],
  },
  {
    orderId: "DH-102",
    customerId: "KH-02",
    lines: [{ sku: "BUT", quantity: 3 }],
  },
];

const customers: readonly Customer[] = [
  { customerId: "KH-01", city: "Hà Nội" },
  { customerId: "KH-02", city: "Đà Nẵng" },
];

const products: readonly Product[] = [
  { sku: "BUT", unitPriceVnd: 5000 },
  { sku: "SACH", unitPriceVnd: 120000 },
];

const result = buildReport(orders, customers, products);
if (!result.ok) {
  throw new Error(result.error.code + ": " + result.error.message);
}

console.log(result.value.lines.length); // 3.
console.log(result.value.totals);        // DH-101: 130000; DH-102: 15000.
```

Bảng dòng đơn sau khi join và tính thành tiền:

| orderId | lineNo | city | sku | quantity | unitPriceVnd | amountVnd |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| DH-101 | 1 | Hà Nội | BUT | 2 | 5.000 | 10.000 |
| DH-101 | 2 | Hà Nội | SACH | 1 | 120.000 | 120.000 |
| DH-102 | 1 | Đà Nẵng | BUT | 3 | 5.000 | 15.000 |

Bảng tổng đơn:

| orderId | lineCount | totalVnd |
| --- | ---: | ---: |
| DH-101 | 2 | 130.000 |
| DH-102 | 1 | 15.000 |

Tổng doanh thu của hai đơn là **145.000 VND**. Trường `city` lặp lại theo dòng vì độ hạt của bảng là **dòng đơn**. Việc lặp có chủ đích có thể thuận tiện cho phân tích, nhưng không nên hiểu đó là nhiều khách hàng khác nhau.

### 5.5. Khi nào dùng `flatMap()`?

Nếu đầu vào đã được xác thực và bài toán chỉ cần triển khai danh sách con, có thể viết bước làm phẳng bằng `flatMap()` thay vì vòng lặp tường minh:

```ts
const flattened = orders.flatMap(order =>
  order.lines.map((line, index) => ({
    orderId: order.orderId,
    lineNo: index + 1,
    customerId: order.customerId,
    sku: line.sku,
    quantity: line.quantity,
  })),
);
console.log(flattened.length); // 3.
```

`flatMap()` trả về mảng mới gồm các phần tử con được trải ra một cấp và không tự thay đổi mảng đầu vào. Tuy nhiên, nó không tự xác thực giá trị, không giải quyết join hoặc dữ liệu thiếu, và có thể làm cấp phát mảng trung gian lớn. Với pipeline cần dừng ngay khi gặp lỗi hay xử lý theo luồng dữ liệu lớn, vòng lặp tường minh hoặc iterator/generator có thể giúp kiểm soát bộ nhớ và luồng lỗi tốt hơn.

### 5.6. Những giới hạn của ví dụ

Code trên minh họa một snapshot **được xác thực từ trước** và không bị sửa trong thời gian gọi hàm. Chữ ký `readonly` của TypeScript không khóa object tại runtime: nếu adapter gửi cùng mảng cho nơi khác sửa, hàm có thể quan sát dữ liệu thay đổi. Với dữ liệu thực, adapter phải kiểm tra cấu trúc từ `unknown`, tạo bản sao/phiên bản ổn định hoặc có quy tắc ownership tương đương.

Hàm giả định `city` đã hợp lệ theo hợp đồng của `Customers`; nếu thành phố là trường bắt buộc, bộ giải mã phải kiểm tra nó là chuỗi phù hợp. Tương tự, bản ghi `Product` cần có mức giá và **phiên bản giá xác định**. Không nên lấy giá hiện tại để tính lại một đơn đã lập trong quá khứ nếu hợp đồng yêu cầu giá tại lúc đặt hàng.

## 6. Phối hợp dữ liệu không chỉ là ghép khóa

Các nguồn thực tế thường khác nhau về thời gian cập nhật, định dạng, quyền sở hữu và mức độ tin cậy. Ngay cả khi khóa ghép đúng, kết quả vẫn có thể **sai về thời điểm hoặc ngữ nghĩa**.

| Vấn đề | Ví dụ | Cách thiết kế ranh giới |
| --- | --- | --- |
| **Khác thời điểm** | Đơn đặt lúc 9:00, bảng giá đọc lúc 10:00 | Dùng `priceVersion` hoặc giá có hiệu lực tại `orderedAt` theo quy tắc nghiệp vụ. |
| **Dữ liệu đến muộn** | Sự kiện giao hàng đến sau khi báo cáo đã chốt | Dùng event time, cửa sổ và chính sách cập nhật lại báo cáo. |
| **Trùng bản ghi** | Nguồn sự kiện gửi lại vì retry | Dùng ID sự kiện/idempotency key, quy tắc dedupe có thời hạn. |
| **Xung đột thuộc tính** | Hai nguồn cung cấp `city` khác nhau | Quy định nguồn có thẩm quyền, thời điểm hiệu lực và cách ghi nhận xung đột. |
| **Thiếu khóa ngoại** | Đơn tham chiếu `KH-99` nhưng bảng khách chưa có | Chặn, giữ lại chờ bổ sung hoặc xuất danh sách đối soát tùy mục tiêu. |
| **Khác schema** | Nguồn A dùng `customer_id`, nguồn B dùng `customerId` | Adapter chuyển về hợp đồng chung và quản lý phiên bản schema. |
| **Khác đơn vị** | Giá nguồn A bằng VND, nguồn B bằng cent của USD | Quy định mã tiền, hệ đơn vị, tỷ giá/phiên bản và làm tròn trước khi cộng. |
| **Khác quyền truy cập** | Bảng khách có dữ liệu cá nhân không cần cho báo cáo | Chỉ chọn những cột cần thiết; không làm phẳng và phát tán toàn bộ object khách hàng. |

### 6.1. Snapshot nhất quán và nguồn chân lý

Nếu có ba nguồn đọc ở ba thời điểm khác nhau, kết quả không tự nhiên trở thành “ảnh chụp toàn hệ thống”. Cần quyết định một trong những cách:

- **Snapshot chung/transaction**, khi hạ tầng hỗ trợ cùng ranh giới nhất quán.
- **Ghép theo phiên bản hoặc thời điểm hiệu lực**, ví dụ giá sản phẩm tại thời điểm đặt hàng.
- **Nhất quán cuối cùng** (*eventual consistency*) với trạng thái chờ, điều chỉnh hoặc tái tính rõ ràng.
- **Đóng dấu nguồn và thời điểm đọc** để người dùng biết kết quả phản ánh dữ liệu nào.

Đặc biệt với giá, thuế, tỷ giá và chính sách khuyến mãi, **thời điểm có hiệu lực** thường quan trọng hơn “bản ghi mới nhất trong database”.

### 6.2. Các loại khóa và tính lặp lại

Một phép tổng hợp lặp lại với cùng snapshot phải tạo cùng kết quả về giá trị. Để đạt điều đó:

1. Có khóa ổn định cho đơn hàng, dòng hàng, sự kiện và các bản ghi tham chiếu.
2. Dedupe trước khi tính nếu nguồn có cơ chế retry tạo lại bản ghi.
3. Không phụ thuộc thứ tự trả dữ liệu ngẫu nhiên của database; nếu kết quả có thứ tự, quy định khóa sắp xếp rõ.
4. Không dùng thời gian hệ thống hoặc giá hiện tại ẩn bên trong hàm chuyển đổi; truyền thời điểm/phiên bản đã chọn.
5. Khi ghi kết quả đã xử lý, dùng idempotency key hoặc thao tác upsert theo khóa nghiệp vụ phù hợp.

Lưu ý: sắp xếp không đồng nghĩa khử trùng, và khử trùng không nên dùng “giữ bản ghi đầu” nếu chưa có quy tắc chọn bản ghi hợp lệ.

## 7. Hiệu năng: số dòng, chỉ mục và giới hạn bộ nhớ

Với `N` đơn hàng, tổng `L` dòng hàng lồng nhau, `C` khách hàng và `P` sản phẩm, nếu xây chỉ mục băm rồi duyệt từng dòng, chi phí thời gian kỳ vọng của ví dụ là **`O(C + P + N + L)`**, giả định thao tác `Map` có độ phức tạp trung bình gần hằng số. Bộ nhớ cho chỉ mục là **`O(C + P)`** và kết quả đã làm phẳng là **`O(L)`**, chưa tính dữ liệu nguồn, bảng tổng và overhead runtime.

Nếu dùng một vòng `find()` trên toàn bộ `Products` cho từng dòng, phần ghép sản phẩm có thể tăng đến **`O(L × P)`**. Vì vậy, chỉ cần đổi cách tra cứu theo khóa đã có thể cải thiện nhiều mà chưa cần cấu trúc dữ liệu phức tạp.

### 7.1. Chú ý việc số hàng tăng ngoài dự kiến

Giả sử 20.000 dòng đơn hàng được join với một bảng khuyến mãi có **ba hàng phù hợp cho mỗi `sku`**. Một join không kiểm soát cardinality có thể tạo tới **60.000 hàng**. Nếu sau đó cộng thành tiền từng hàng mà không xác định quy tắc khuyến mãi, doanh thu bị nhân sai.

Trước mỗi join, ghi:

- Bên nào có tính duy nhất theo khóa?
- Một hàng đầu vào được phép ghép bao nhiêu hàng?
- Có được bỏ hàng hoặc nhân hàng không?
- Tổng số hàng dự kiến tối thiểu và tối đa là bao nhiêu?
- Nếu không khớp hoặc khớp nhiều, trả lỗi, giữ trạng thái thiếu hay dùng quy tắc chọn bản ghi nào?

### 7.2. Batch, streaming và giữ working set nhỏ

Không phải lúc nào cũng cần làm phẳng toàn bộ lịch sử vào một mảng trong RAM. Có thể:

- Đọc từng phần nguồn `Orders`, phát dòng con dần dần (*streaming flatten*) và tổng hợp sau mỗi đơn.
- Chỉ giữ chỉ mục các bảng tra cứu thực sự cần trong bộ nhớ; với bảng tham chiếu rất lớn, dùng join ở database, partition hoặc dịch vụ tra cứu theo batch.
- Chọn trường cần thiết **trước khi join**, tránh kéo dữ liệu không cần vào working set.
- Với batch, giới hạn số dòng hoặc byte cho mỗi đợt; theo dõi đỉnh bộ nhớ, độ dài hàng đợi và khả năng backpressure.
- Nếu có dữ liệu đến trễ, dùng cửa sổ/event time và cơ chế cập nhật kết quả thay vì chỉ cộng vào bộ đếm không thể sửa.

Kích thước batch là đánh đổi: quá nhỏ gây overhead điều phối, quá lớn làm tăng bộ nhớ và độ trễ công bố kết quả. Cần đo với phân bố kích thước bản ghi và độ lệch khóa thực tế.

### 7.3. AoS, SoA, ECS và SIMD có liên quan thế nào?

Sau khi join xong, bảng kết quả dạng **Array of Structures (AoS)** với từng `FlatLine` thường dễ hiểu và phù hợp API. Nếu chỉ tính `amountVnd` trên hàng triệu dòng, một lõi xử lý có thể chuyển sang **Structure of Arrays (SoA)**: cột `quantity[]` và `unitPriceVnd[]` lưu riêng, cùng chỉ số hàng. Nhưng chi phí chuyển đổi, bộ nhớ và yêu cầu truy vết `orderId` phải được tính.

Trong **ECS**, mỗi entity có các component dữ liệu, còn system duyệt các nhóm có đủ component tương ứng. Đó cũng là thao tác chọn và phối hợp dữ liệu theo điều kiện hiện diện, nhưng **không đồng nhất** với phép join quan hệ; việc thêm/bớt component, archetype và lịch đọc/ghi cần được quản lý riêng.

**SIMD** có thể có ích trong các vòng lặp số học đồng nhất trên mảng liên tục, sau khi dữ liệu đã được ghép. Nó thường không trực tiếp giải quyết việc tìm khóa chuỗi, kiểm tra bản ghi thiếu hoặc join nhiều–nhiều. Với tiền tệ cần chính xác, phải giữ số nguyên an toàn/decimal hoặc quy tắc phù hợp; không nên tự chuyển tiền sang số thực 32-bit chỉ để thuận lợi vector hóa.

## 8. Kiểm thử: xác minh cả dữ liệu và số hàng

Một pipeline có thể tính đúng `quantity × price` cho từng dòng mà vẫn sai tổng vì join nhân bản hoặc làm rơi hàng. Kiểm thử cần bao trùm **cardinality, tính đúng và chính sách lỗi**.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Hai đơn, ba dòng ở ví dụ | Đúng 3 hàng phẳng; tổng `DH-101 = 130000`, `DH-102 = 15000`. |
| Một đơn không có `lines` hoặc mảng rỗng | Lỗi dữ liệu theo hợp đồng strict; không âm thầm mất đơn. |
| `sku` không tồn tại trong bảng sản phẩm | `MISSING_PRODUCT`, không tự dùng giá 0. |
| `customerId` không tồn tại | `MISSING_CUSTOMER`, không tự tạo khách giả. |
| Bảng giá có hai hàng cùng `sku` | `DUPLICATE_KEY` trước khi tính, tránh nhân bản dòng. |
| `orderId` bị lặp | `DUPLICATE_KEY`; không cộng hai lần cùng đơn. |
| `quantity = 0`, âm, không nguyên hoặc không an toàn | `INVALID_ORDER`. |
| Đơn giá âm hoặc không phải số nguyên an toàn | `INVALID_PRICE`. |
| Phép nhân hoặc cộng tiền vượt số nguyên an toàn | `OVERFLOW`, không xuất báo cáo thiếu chính xác. |
| Đổi thứ tự đơn/dòng đầu vào | Giá trị tổng theo mã đơn không đổi; thứ tự bảng dòng theo thứ tự đầu vào nếu hợp đồng quy định. |
| Bảng tham chiếu đổi sau khi chụp snapshot | Kết quả lần tính đang diễn ra vẫn dựa trên snapshot đã chọn. |
| Join với bảng nhiều phiên bản giá | Phải chọn phiên bản hoặc trả lỗi theo chính sách, không vô tình nhân số hàng. |

Có thể bổ sung **bất biến kiểm tra theo thuộc tính**:

- Mỗi `FlatLine` có khóa `orderId` trỏ đến một đơn trong snapshot đầu vào.
- Khi mọi tham chiếu đều hợp lệ và mảng dòng không rỗng, số dòng đầu ra bằng **tổng số dòng trong các đơn**.
- Với mỗi đơn, `totalVnd` bằng tổng `amountVnd` của các dòng có cùng `orderId`.
- Không có hai hàng kết quả cùng cặp `(orderId, lineNo)` trong snapshot.
- Tất cả số tiền có đơn vị VND, không trộn với tiền tệ khác.

## 9. Mẫu phân tích trước khi làm phẳng và phối hợp nguồn

```text
Mục tiêu và độ hạt đầu ra (mỗi hàng đại diện cho điều gì):
Nguồn dữ liệu, cấu trúc lồng nhau, thời điểm/phiên bản của từng nguồn:
Trường bắt buộc, null/thiếu/rỗng và kiểu dữ liệu:
Khóa của bản ghi cha, con và khóa ghép sang nguồn khác:
Quy tắc chuẩn hóa khóa và xử lý bản ghi trùng:
Cardinality dự kiến cho từng quan hệ:
Kiểu join và chính sách với bản ghi không khớp/khớp nhiều:
Quy tắc đơn vị đo, tiền tệ, thời điểm hiệu lực:
Trường nguồn và đường dẫn truy vết cần giữ trong đầu ra:
Thứ tự và tính xác định của pipeline:
Các bước giải mã, flatten, join, tính toán, group và xuất:
Giới hạn dung lượng, working set, batch và backpressure:
Hợp đồng quyền sở hữu, snapshot và trạng thái biến đổi:
Kiểm thử số hàng, tổng tiền, dữ liệu thiếu và dữ liệu đến muộn:
```

**Bài tập thực hành.** Một đơn `DH-201` có hai dòng: `BUT` số lượng 2 và `SACH` số lượng 1. Bảng giá có hai phiên bản giá `BUT`: 5.000 VND hiệu lực trước ngày **01/12/2026** và 6.000 VND hiệu lực từ **01/12/2026**; `SACH` có giá 120.000 VND. Đơn hàng được tạo ngày **05/12/2026**. Hãy:

1. Thiết kế đầu vào có `orderedAt` và quy tắc chọn giá theo thời điểm hiệu lực; nêu rõ timezone hoặc Instant dùng trong so sánh.
2. Làm phẳng hai dòng với khóa `(orderId, lineNo)`, rồi join đúng **một** phiên bản giá cho mỗi dòng.
3. Tính tổng tiền và so sánh với cách join sai cả hai phiên bản `BUT` để thấy lỗi nhân hàng.
4. Nêu chính sách khi giá bị trùng khoảng hiệu lực, chưa có giá phù hợp hoặc sự kiện đơn hàng đến muộn.
5. Đề xuất cách xử lý theo batch nếu có hàng triệu đơn, nhưng không làm mất `orderId`, phiên bản giá và thông tin truy vết.

Làm phẳng dữ liệu lồng nhau và phối hợp nhiều nguồn chỉ thực sự an toàn khi **độ hạt, khóa, cardinality, thời điểm hiệu lực và chính sách lỗi** được công khai. Khi mỗi bước là một phép biến đổi có hợp đồng rõ, ta vừa giữ được thiết kế dễ hiểu và ít trạng thái chia sẻ, vừa có nền tảng để tối ưu chỉ mục, bố trí bộ nhớ, xử lý theo lô hoặc vòng lặp số học khi phép đo cho thấy điều đó cần thiết.
