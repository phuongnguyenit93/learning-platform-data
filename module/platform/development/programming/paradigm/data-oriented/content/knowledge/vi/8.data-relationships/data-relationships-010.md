# Mô hình quan hệ trong bộ nhớ và ranh giới với cơ sở dữ liệu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **quan hệ trong mô hình nghiệp vụ**, **liên kết giữa dữ liệu trong bộ nhớ** và **ràng buộc trong cơ sở dữ liệu**; không nhầm tham chiếu object với khóa ngoại.
2. Lựa chọn cách biểu diễn quan hệ **một–một**, **một–nhiều** và **nhiều–nhiều** bằng ID, bảng liên kết, danh sách cạnh, bản ghi lồng nhau hoặc chỉ mục trong bộ nhớ.
3. Xây dựng **read model** theo nhu cầu xử lý với `Map`, `ReadonlyMap` và nhóm phần tử theo khóa; xác định quyền sở hữu dữ liệu và cách bảo vệ tính toàn vẹn tham chiếu.
4. Tạo các phép **join** và phép biến đổi dữ liệu dễ kiểm thử mà không buộc domain code trực tiếp truy vấn database.
5. Nhận diện ranh giới **snapshot, giao dịch, khóa ngoại, tính đồng thời, cache và phiên bản**; biết vì sao một phép cập nhật thuần trong RAM không thay thế giao dịch lưu trữ.
6. Đánh giá các đánh đổi về **bộ nhớ, locality, N+1 queries, chi phí chỉ mục, AoS/SoA, ECS và xử lý theo lô** trên dữ liệu thực.

## 1. Một quan hệ dữ liệu có ba góc nhìn khác nhau

Giả sử hệ thống bán hàng có **khách hàng**, **đơn hàng**, **dòng hàng** và **sản phẩm**:

- Một khách hàng có thể tạo nhiều đơn.
- Một đơn có nhiều dòng hàng.
- Mỗi dòng hàng tham chiếu một sản phẩm.
- Một sản phẩm có thể xuất hiện trong nhiều đơn khác nhau.

Đây là **quan hệ nghiệp vụ**. Nhưng từ quan hệ đó đến cách lưu và cách xử lý có nhiều quyết định riêng:

| Góc nhìn | Câu hỏi | Ví dụ |
|---|---|---|
| **Mô hình miền** | Khái niệm nào liên hệ với khái niệm nào? Bất biến và vòng đời ra sao? | Đơn phải thuộc một khách hàng; dòng hàng thuộc một đơn |
| **Cơ sở dữ liệu** | Quan hệ được lưu trữ, đánh chỉ mục và bảo vệ bằng ràng buộc/giao dịch như thế nào? | `orders.customer_id` là khóa ngoại tới `customers.id` |
| **Bộ nhớ ứng dụng** | Một phép xử lý cần những dữ liệu nào và nối chúng hiệu quả ra sao? | `Map<OrderId, Order>` và `Map<OrderId, OrderLine[]>` |

**Không có yêu cầu bắt buộc** rằng cấu trúc trong RAM phải giống cấu trúc bảng vật lý. Một request xem báo cáo có thể chỉ cần DTO tổng hợp; một use case sửa đơn cần trạng thái và phiên bản; một job tính doanh thu cần các cột số được xử lý hàng loạt.

Theo tư duy **Data-Oriented Programming (DOP)**, ta biểu diễn hợp đồng dữ liệu và các phép xử lý tường minh; không để logic nghiệp vụ vô tình phụ thuộc vào cách ORM tải bảng, vào một mạng object mutable, hoặc vào trạng thái database được truy xuất ngầm.

### 1.1. Đường đi tổng quát

```mermaid
flowchart LR
    DB["Database<br/>Bảng + khóa ngoại + transaction"] --> AD["Repository / query adapter<br/>Đọc và kiểm tra"]
    AD --> SNAP["Snapshot / read model trong RAM<br/>ID + index + dữ liệu cần thiết"]
    SNAP --> CALC["Phép biến đổi thuần<br/>join, tính tổng, lọc"]
    CALC --> OUT["DTO / kết quả"]
    OUT -.-> USE["Application use case"]
    USE -.-> AD
```

Sơ đồ thể hiện **phân chia trách nhiệm**, không phải đường dữ liệu bắt buộc cho mọi thao tác. Một số truy vấn tổng hợp nên được đẩy xuống database thay vì tải mọi bản ghi vào RAM; một số thao tác cần giao dịch ghi ngay trong repository.

## 2. Mô tả quan hệ trước khi chọn cấu trúc

### 2.1. Cardinality: một–một, một–nhiều, nhiều–nhiều

| Quan hệ | Mô tả | Biểu diễn thường thấy |
|---|---|---|
| **1:1** | Mỗi tài khoản có tối đa một hồ sơ riêng | `profiles.account_id` duy nhất và tham chiếu tài khoản |
| **1:N** | Một khách hàng có nhiều đơn, mỗi đơn thuộc một khách hàng | `orders.customer_id` |
| **N:1** | Nhiều dòng hàng trỏ về một sản phẩm | `order_lines.product_id` |
| **N:M** | Một đơn có nhiều sản phẩm và một sản phẩm xuất hiện trong nhiều đơn | `order_lines` là bảng liên kết có thuộc tính riêng |
| **Quan hệ tùy chọn** | Một đơn có thể chưa gán nhân viên phụ trách | `assigned_to_id` có thể null theo hợp đồng |
| **Quan hệ đệ quy** | Một danh mục có thể có danh mục cha | `categories.parent_id`, cần kiểm soát chu trình |

Một quan hệ **nhiều–nhiều** thường không chỉ là “mảng ID ở hai đầu”. Có thể tồn tại **thuộc tính của liên kết**, ví dụ số lượng, giá tại thời điểm đặt, số thứ tự dòng, ngày tham gia hoặc vai trò.

Trong ví dụ đơn hàng, một dòng hàng có ý nghĩa riêng:

```text
Order O-101
    |-- Line 1: Product P-BOOK, quantity = 2, unitPriceVnd = 50000
    |-- Line 2: Product P-PEN,  quantity = 3, unitPriceVnd = 5000

Order O-102
    |-- Line 1: Product P-BOOK, quantity = 1, unitPriceVnd = 52000
```

Sản phẩm `P-BOOK` xuất hiện trong nhiều đơn, nhưng **giá của dòng hàng** là giá được ghi nhận cho đơn đó. Không nên mặc định lấy giá hiện tại của catalog để tính lại doanh thu lịch sử.

### 2.2. Quan hệ không chỉ là mũi tên

Khi mô tả một liên kết, hãy trả lời:

1. **Có bắt buộc không?** Một dòng hàng có được tồn tại nếu chưa có đơn?
2. **Có bao nhiêu đối tượng ở mỗi đầu?** Một SKU có thể xuất hiện hai lần trong cùng đơn không?
3. **Ai sở hữu vòng đời?** Xóa đơn thì dòng hàng bị xóa, lưu trữ hay chuyển trạng thái?
4. **Ai được thay đổi liên kết?** Quyền gán đơn cho khách hàng thuộc về ai?
5. **Bất biến nào phải giữ?** Đơn đã xác nhận có được sửa dòng hàng không?
6. **Có cần lưu lịch sử?** Giá và tên sản phẩm tại thời điểm mua có cần snapshot?
7. **Ranh giới nhất quán ở đâu?** Khi ghi cần bảo đảm toàn bộ đơn và dòng hàng cùng hợp lệ không?

Những câu trả lời này là quyết định **mô hình miền**, không thể suy ra hoàn toàn từ việc một cột mang tên `*_id`.

## 3. ID ổn định hay tham chiếu object?

Có hai cách hình dung quan hệ giữa một đơn và khách hàng.

### 3.1. Giữ tham chiếu object trực tiếp

```typescript
type CustomerObject = {
  id: string;
  name: string;
};

type OrderObject = {
  id: string;
  customer: CustomerObject;
};

const customer = { id: "C-1", name: "Lan" };
const orderA: OrderObject = { id: "O-1", customer };
const orderB: OrderObject = { id: "O-2", customer };

customer.name = "Tên vừa thay đổi";
console.log(orderA.customer.name); // Tên vừa thay đổi
console.log(orderB.customer.name); // Tên vừa thay đổi
```

Cách này thuận tiện khi làm việc với một đồ thị object đã được quản lý rõ ràng. Tuy nhiên nó mang theo **aliasing**: nhiều nhánh cùng giữ tham chiếu đến một object mutable. Khi cập nhật một nơi, những nơi khác nhìn thấy thay đổi mà không có bước truyền trạng thái tường minh.

Nếu có liên kết ngược `customer.orders`, đồ thị có thể chứa chu trình. Chu trình không sai tự thân nhưng gây khó khăn khi serialize, deep clone, hash, so sánh và phân quyền dữ liệu.

### 3.2. Giữ ID và tra quan hệ khi cần

```typescript
type Customer = Readonly<{
  id: string;
  name: string;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
}>;

const customers = new Map<string, Customer>([
  ["C-1", { id: "C-1", name: "Lan" }]
]);

const order: Order = { id: "O-1", customerId: "C-1" };
const owner = customers.get(order.customerId);
```

Ưu điểm:

- Dữ liệu có **ranh giới danh tính** rõ, không cần tạo graph object có chu trình.
- Có thể thay thế một bản ghi bằng bản mới mà giữ khóa liên kết.
- Dễ tạo projection riêng cho từng use case.
- Có thể serialize ID một cách tường minh, thuận tiện cho API và event.
- Dễ làm rõ trường nào **đang có trong RAM** và trường nào cần đọc từ nguồn khác.

**Nhược điểm:** tham chiếu theo ID cần nơi tra cứu; nếu thiếu bản ghi đích thì có **dangling reference**. Phải bảo vệ tính toàn vẹn khi tạo hoặc khôi phục read model. Nhiều `Map` cũng có overhead bộ nhớ và chi phí duy trì chỉ mục.

### 3.3. Khi nào nên nhúng dữ liệu?

Một `OrderLine` thường được **nhúng vào đơn** trong bộ nhớ nếu:

- Dòng hàng thuộc vòng đời của đơn.
- Một use case thường đọc/ghi tất cả dòng trong cùng đơn.
- Cần bảo vệ bất biến của đơn như giới hạn số dòng hoặc trạng thái đã chốt.

Nhưng một `Product` dùng chung trên toàn hệ thống thường nên được tham chiếu bằng `productId`; không cần nhúng toàn bộ catalog vào mỗi đơn.

Đây là sự kết hợp:

```typescript
type OrderWithEmbeddedLines = Readonly<{
  id: string;
  customerId: string;
  lines: ReadonlyArray<{
    productId: string;
    quantity: number;
    unitPriceVnd: number;
  }>;
}>;
```

**Không có quy tắc “mọi quan hệ đều phải dùng ID” hoặc “mọi thứ đều nhúng”.** Hãy chọn theo **bất biến, vòng đời, nhu cầu truy cập và quyền sở hữu**.

## 4. Ba cách biểu diễn quan hệ trong RAM

| Cách biểu diễn | Ví dụ | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Object graph** | `order.customer.name` | Trực quan cho một use case nhỏ | Aliasing, chu trình, tải ngầm, khó tách snapshot |
| **Bản ghi theo ID** | `ordersById.get(id)`, `order.customerId` | Độc lập danh tính, dễ lập chỉ mục và projection | Cần join và kiểm tra khóa bị thiếu |
| **Chỉ mục/adjacency list** | `linesByOrder.get(orderId)` | Truy cập nhanh các phần tử theo một quan hệ | Tăng bộ nhớ; cập nhật cần đồng bộ chỉ mục |

Một bản ghi theo ID và một chỉ mục không phải hai nguồn sự thật ngang nhau. Tốt nhất nên xác định **nguồn dữ liệu chuẩn (canonical)** và xem chỉ mục như **dữ liệu suy ra (derived data)** có thể xây dựng lại hoặc cập nhật theo hợp đồng.

### 4.1. Adjacency list và chỉ mục thứ cấp

Giả sử có 100.000 dòng hàng. Để lấy dòng của đơn `O-12`, cách quét:

```typescript
const linesForOrder = allLines.filter(
  line => line.orderId === "O-12"
);
```

cần duyệt toàn bộ `allLines`: \(O(N)\) công việc cho mỗi lần truy vấn.

Nếu xây chỉ mục một lần:

```typescript
const linesByOrder = new Map<string, OrderLine[]>();

for (const line of allLines) {
  const group = linesByOrder.get(line.orderId) ?? [];
  group.push(line);
  linesByOrder.set(line.orderId, group);
}

const selected = linesByOrder.get("O-12") ?? [];
```

chi phí xây index là khoảng \(O(N)\), sau đó tra khóa thường có chi phí kỳ vọng gần \(O(1)\), cộng số phần tử của nhóm khi cần duyệt. Đây là mô hình độ phức tạp trung bình của hash map, không phải cam kết tuyệt đối về thời gian chạy.

**Chú ý:** đoạn code vừa rồi dùng `Map` và mảng mutable trong **giai đoạn dựng chỉ mục**. Khi đã công bố read model bất biến, không được để mã khác sửa các mảng này tùy ý. Có thể dùng `ReadonlyMap`/`ReadonlyArray` ở API công khai, factory giới hạn quyền truy cập hoặc đóng băng/kiểm soát ownership theo môi trường.

### 4.2. Chỉ mục ngược

Nếu nghiệp vụ cần biết những đơn nào dùng sản phẩm `P-BOOK`, có thể xây thêm:

```text
linesByOrder:
  O-101 -> [line1, line2]
  O-102 -> [line1]

linesByProduct:
  P-BOOK -> [O-101/line1, O-102/line1]
  P-PEN  -> [O-101/line2]
```

Chỉ mục ngược tăng tốc một kiểu truy vấn nhưng **tăng bộ nhớ và công việc cập nhật**. Không nên tạo mọi hướng index chỉ vì có thể: đo xem những use case nào thực sự cần, hoặc để database thực hiện truy vấn thông qua index phù hợp.

## 5. Database bảo đảm điều gì mà `Map` không tự bảo đảm?

Cơ sở dữ liệu quan hệ có các cơ chế dùng để bảo vệ và lưu trữ liên kết giữa bản ghi: **primary key**, **foreign key**, **unique constraint**, **check constraint**, **transaction**, **isolation**, **index** và các quy tắc khi xóa.

Trong bộ nhớ, `Map` chỉ cung cấp cấu trúc tra cứu. Ví dụ:

```typescript
const orders = new Map([
  ["O-1", { id: "O-1", customerId: "C-NOT-FOUND" }]
]);
// Map không tự biết rằng customerId thiếu bản ghi đích.
```

Một database với khóa ngoại có thể từ chối ghi tham chiếu `customerId` không tồn tại. Nhưng database cũng **không tự hiểu mọi bất biến nghiệp vụ** như “không thêm dòng vào đơn đã thanh toán” trừ khi ràng buộc/transaction/trigger hoặc tầng ứng dụng thực hiện quy tắc đó.

### 5.1. Schema SQL minh họa

Ví dụ sau dùng kiểu và cú pháp gần PostgreSQL; các hệ quản trị khác có thể khác biệt.

```sql
CREATE TABLE customers (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL
);

CREATE TABLE products (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  active BOOLEAN NOT NULL,
  current_price_vnd BIGINT NOT NULL
    CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
  id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL
    REFERENCES customers(id) ON DELETE RESTRICT,
  status TEXT NOT NULL
    CHECK (status IN ('draft', 'submitted')),
  version BIGINT NOT NULL DEFAULT 0
    CHECK (version >= 0)
);

CREATE TABLE order_lines (
  order_id TEXT NOT NULL
    REFERENCES orders(id) ON DELETE CASCADE,
  line_no INTEGER NOT NULL
    CHECK (line_no >= 1),
  product_id TEXT NOT NULL
    REFERENCES products(id) ON DELETE RESTRICT,
  quantity INTEGER NOT NULL
    CHECK (quantity > 0),
  unit_price_vnd BIGINT NOT NULL
    CHECK (unit_price_vnd >= 0),
  PRIMARY KEY (order_id, line_no)
);

CREATE INDEX idx_orders_customer
  ON orders(customer_id);

CREATE INDEX idx_order_lines_product
  ON order_lines(product_id);
```

Ý nghĩa:

- `orders.customer_id` giữ quan hệ khách hàng–đơn hàng.
- Cặp `(order_id, line_no)` xác định duy nhất một dòng của một đơn.
- `order_lines.product_id` bảo vệ sản phẩm tham chiếu phải tồn tại.
- `unit_price_vnd` là **giá chụp tại lúc tạo dòng**, không dùng `products.current_price_vnd` để tính lại lịch sử.
- Khóa ngoại và `CHECK` bảo vệ một số điều kiện ở **mọi đường ghi** vào database.

**Quan trọng về xóa:** `ON DELETE CASCADE` là lựa chọn có tính chính sách, không phải mặc định nên áp dụng. Trong hệ thống bán hàng thực, đơn và dòng có thể bị cấm xóa vật lý sau khi đã xác nhận; thường cần trạng thái lưu trữ, kiểm toán và chính sách dữ liệu phù hợp. Schema minh họa chỉ nêu cách bảo vệ ràng buộc cơ bản.

### 5.2. SQL có thể trả ngay một projection

Không phải request nào cũng cần tải tất cả đơn và sản phẩm vào RAM. Ví dụ để hiển thị đơn:

```sql
SELECT
  o.id AS order_id,
  o.version,
  c.name AS customer_name,
  l.line_no,
  l.product_id,
  p.name AS current_product_name,
  l.quantity,
  l.unit_price_vnd
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
JOIN order_lines AS l ON l.order_id = o.id
JOIN products AS p ON p.id = l.product_id
WHERE o.id = :order_id
ORDER BY l.line_no;
```

Dạng join này trả một dòng SQL cho mỗi dòng hàng, lặp lại một số trường đơn hàng. Adapter có thể nhóm chúng thành DTO; hoặc database có thể dùng phép tổng hợp thích hợp tùy mục tiêu.

Với đơn chưa có dòng, `INNER JOIN` ở ví dụ sẽ không trả bản ghi đơn đó. Nếu use case vẫn cần trả đơn rỗng, phải chọn `LEFT JOIN` và xử lý `NULL` cẩn thận.

**Database join** và **join trong RAM** đều hợp lý tùy mục đích. Chọn nơi thực thi theo số dữ liệu cần đọc, số lần truy vấn, độ mới dữ liệu, chỉ mục, khả năng thay đổi và chi phí mạng.

## 6. Ví dụ TypeScript: xây dựng read model quan hệ trong bộ nhớ

Ta minh họa một mô hình chỉ đọc có thể kiểm tra tính toàn vẹn khi xây dựng từ dữ liệu đã nhận. Các đoạn mã trong phần 6–8 được thiết kế để ghép vào cùng một file TypeScript.

### 6.1. Các bản ghi miền và khóa tham chiếu

```typescript
type Customer = Readonly<{
  id: string;
  name: string;
}>;

type Product = Readonly<{
  id: string;
  name: string;
  active: boolean;
  currentPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  status: "draft" | "submitted";
  version: number;
}>;

type OrderLine = Readonly<{
  orderId: string;
  lineNo: number;
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type RelationalRows = Readonly<{
  customers: ReadonlyArray<Customer>;
  products: ReadonlyArray<Product>;
  orders: ReadonlyArray<Order>;
  orderLines: ReadonlyArray<OrderLine>;
}>;

type MemoryView = Readonly<{
  customersById: ReadonlyMap<string, Customer>;
  productsById: ReadonlyMap<string, Product>;
  ordersById: ReadonlyMap<string, Order>;
  linesByOrder: ReadonlyMap<string, ReadonlyArray<OrderLine>>;
}>;
```

Đây là **mô hình dữ liệu trong bộ nhớ**, không phải object ORM có phương thức `save()` hoặc lazy property gọi SQL.

Giả định `RelationalRows` đã qua tầng giải mã từ nguồn bên ngoài. TypeScript kiểu `Readonly` chỉ giới hạn phép gán tại thời điểm biên dịch; nó không tự xác minh JSON, đảm bảo tham chiếu thực sự tồn tại hoặc ngăn `Map` bị sửa tại runtime.

Một API nhận dữ liệu mạng dưới dạng `unknown` phải parse và kiểm tra kiểu cơ bản trước khi gọi các hàm dưới đây. Ví dụ tiếp tục kiểm tra các bất biến quan trọng để cho thấy cách xây dựng chỉ mục an toàn.

### 6.2. Trả lỗi như dữ liệu

```typescript
type RelationErrorCode =
  | "INVALID_RECORD"
  | "DUPLICATE_KEY"
  | "MISSING_REFERENCE"
  | "INVALID_AMOUNT"
  | "ORDER_NOT_FOUND"
  | "PRODUCT_NOT_FOUND"
  | "ORDER_CLOSED"
  | "PRODUCT_INACTIVE"
  | "VERSION_OVERFLOW"
  | "LINE_NUMBER_OVERFLOW";

type RelationError = Readonly<{
  code: RelationErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: RelationError }>;

function fail(
  code: RelationErrorCode,
  path: string,
  message: string
): Result<never> {
  return { ok: false, error: { code, path, message } };
}

function validId(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function nonNegativeSafeInt(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value >= 0;
}

function positiveSafeInt(value: unknown): value is number {
  return nonNegativeSafeInt(value) && value > 0;
}
```

Tách `code` và `path` khỏi thông điệp giúp client hoặc test xác định nguyên nhân ổn định. Với hệ thống lớn, có thể cần mã lỗi phân biệt dữ liệu người dùng sai với dữ liệu nội bộ bị hỏng, timeout database hoặc xung đột phiên bản.

### 6.3. Kiểm tra và dựng các chỉ mục

Để đơn giản, hàm dùng **fail-fast**: phát hiện lỗi toàn vẹn đầu tiên thì trả lỗi, không xuất bản một `MemoryView` có dữ liệu thiếu liên kết.

```typescript
function buildMemoryView(rows: RelationalRows): Result<MemoryView> {
  const customers = new Map<string, Customer>();
  const products = new Map<string, Product>();
  const orders = new Map<string, Order>();

  // 1. Tạo bảng tra ID cho các thực thể cha.
  for (const customer of rows.customers) {
    if (!validId(customer.id) || typeof customer.name !== "string") {
      return fail("INVALID_RECORD", "customers", "Khách hàng sai dữ liệu");
    }
    if (customers.has(customer.id)) {
      return fail("DUPLICATE_KEY", "customers.id", "Trùng mã khách hàng");
    }
    customers.set(customer.id, customer);
  }

  for (const product of rows.products) {
    if (!validId(product.id) ||
        typeof product.name !== "string" ||
        typeof product.active !== "boolean" ||
        !nonNegativeSafeInt(product.currentPriceVnd)) {
      return fail("INVALID_RECORD", "products", "Sản phẩm sai dữ liệu");
    }
    if (products.has(product.id)) {
      return fail("DUPLICATE_KEY", "products.id", "Trùng mã sản phẩm");
    }
    products.set(product.id, product);
  }

  // 2. Đơn chỉ được tham chiếu khách hàng đang tồn tại.
  for (const order of rows.orders) {
    if (!validId(order.id) ||
        !validId(order.customerId) ||
        !nonNegativeSafeInt(order.version) ||
        (order.status !== "draft" && order.status !== "submitted")) {
      return fail("INVALID_RECORD", "orders", "Đơn có dữ liệu không hợp lệ");
    }
    if (orders.has(order.id)) {
      return fail("DUPLICATE_KEY", "orders.id", "Trùng mã đơn hàng");
    }
    if (!customers.has(order.customerId)) {
      return fail(
        "MISSING_REFERENCE",
        "orders.customerId",
        "Đơn tham chiếu khách hàng không tồn tại"
      );
    }
    orders.set(order.id, order);
  }

  // 3. Gom dòng theo orderId. Dùng Map lồng để phát hiện
  //    lineNo trùng trong từng đơn, không cần nối chuỗi composite key.
  const groups = new Map<string, Map<number, OrderLine>>();

  for (const line of rows.orderLines) {
    if (!validId(line.orderId) ||
        !validId(line.productId) ||
        !positiveSafeInt(line.lineNo) ||
        !positiveSafeInt(line.quantity) ||
        !nonNegativeSafeInt(line.unitPriceVnd)) {
      return fail("INVALID_RECORD", "orderLines", "Dòng hàng sai dữ liệu");
    }

    if (!orders.has(line.orderId) ||
        !products.has(line.productId)) {
      return fail(
        "MISSING_REFERENCE",
        "orderLines",
        "Dòng hàng tham chiếu đơn hoặc sản phẩm không tồn tại"
      );
    }

    let byLineNo = groups.get(line.orderId);
    if (byLineNo === undefined) {
      byLineNo = new Map<number, OrderLine>();
      groups.set(line.orderId, byLineNo);
    }
    if (byLineNo.has(line.lineNo)) {
      return fail(
        "DUPLICATE_KEY",
        "orderLines.lineNo",
        "Trùng số thứ tự dòng trong một đơn"
      );
    }

    byLineNo.set(line.lineNo, line);
  }

  // 4. Chuyển index xây dựng cục bộ thành view có hợp đồng chỉ đọc.
  const linesByOrder = new Map<string, ReadonlyArray<OrderLine>>();

  for (const [orderId, byLineNo] of groups) {
    const lines = Array.from(byLineNo.values())
      .sort((a, b) => a.lineNo - b.lineNo);
    linesByOrder.set(orderId, lines);
  }

  return {
    ok: true,
    value: {
      customersById: customers,
      productsById: products,
      ordersById: orders,
      linesByOrder
    }
  };
}
```

Nhờ bước dựng model, các phép xử lý tiếp theo có thể giả định:

- Mỗi ID cha là duy nhất trong tập dữ liệu vừa đọc.
- Mỗi đơn tham chiếu một khách hàng hiện diện trong snapshot.
- Mỗi dòng hàng tham chiếu một đơn và sản phẩm hiện diện trong snapshot.
- Cặp `(orderId, lineNo)` không trùng.
- Số lượng/giá và phiên bản là những giá trị nguyên an toàn theo hợp đồng ví dụ.
- Danh sách dòng của mỗi đơn được sắp theo `lineNo`.

**Giới hạn quan trọng:** hàm chỉ kiểm tra cấu trúc quan hệ đã được xác định, không chứng minh rằng dữ liệu **đã được đọc từ cùng thời điểm nhất quán**. Nếu adapter tải customers, orders và lines bằng ba truy vấn riêng trong lúc dữ liệu đang thay đổi, có thể thu được snapshot “lai”. Khi yêu cầu tính nhất quán, phải thiết kế giao dịch đọc, phiên bản snapshot hoặc truy vấn phù hợp ở tầng database.

### 6.4. Vì sao không công bố các `Map` mutable thẳng cho mọi nơi?

`ReadonlyMap` giúp ngăn gọi `set`/`delete` bằng kiểu TypeScript thông thường; nhưng object thực vẫn là `Map`. Một nơi có quyền truy cập tham chiếu mutable có thể thay đổi nó.

Vì vậy cần quy tắc **ownership**:

1. `buildMemoryView` giữ các map dựng chỉ mục trong phạm vi cục bộ.
2. Code dùng view chỉ thực hiện tra cứu, không cast ngược để mutate.
3. Khi cần thay đổi, hàm chuyển trạng thái tạo map/array mới hoặc dùng vùng draft sở hữu riêng.
4. Nếu nhận dữ liệu không tin cậy hoặc cần bảo vệ runtime trước plugin bên ngoài, phải có cơ chế đóng gói/copy phù hợp, không chỉ dựa vào `ReadonlyMap`.

Cùng nguyên tắc áp dụng cho các đối tượng `Customer`, `Order` và `OrderLine` được đưa vào map: nếu caller còn giữ alias mutable thì không có tính bất biến thực chất.

## 7. Join trong RAM: tạo projection đúng nhu cầu

Một use case “xem chi tiết đơn hàng” cần:

- Mã đơn và phiên bản.
- Tên khách hàng.
- Các dòng với SKU/tên sản phẩm, số lượng, đơn giá ghi trên dòng và thành tiền.
- Tạm tính đơn.

Đây là **projection**, không phải một bản sao nguyên xi tất cả bảng.

### 7.1. Kiểu dữ liệu đầu ra

```typescript
type OrderDetailLine = Readonly<{
  lineNo: number;
  productId: string;
  currentProductName: string;
  quantity: number;
  unitPriceVnd: number;
  lineTotalVnd: number;
}>;

type OrderDetail = Readonly<{
  orderId: string;
  version: number;
  customerName: string;
  currency: "VND";
  lines: ReadonlyArray<OrderDetailLine>;
  subtotalVnd: number;
}>;
```

Trường `currentProductName` nhấn mạnh tên này được đọc từ catalog **hiện tại trong snapshot**, không được cam kết là tên lúc đặt hàng. Nếu yêu cầu xuất hóa đơn lịch sử với tên tại thời điểm chốt, phải lưu thêm snapshot tên trong `OrderLine` hoặc một nguồn lịch sử có phiên bản.

### 7.2. Hàm join và tính toán thuần

```typescript
function getOrderDetail(
  view: MemoryView,
  orderId: string
): Result<OrderDetail> {
  const order = view.ordersById.get(orderId);
  if (order === undefined) {
    return fail("ORDER_NOT_FOUND", "orderId", "Không tìm thấy đơn");
  }

  const customer = view.customersById.get(order.customerId);
  if (customer === undefined) {
    return fail(
      "MISSING_REFERENCE",
      "orders.customerId",
      "Snapshot thiếu khách hàng được tham chiếu"
    );
  }

  const sourceLines = view.linesByOrder.get(orderId) ?? [];
  const lines: OrderDetailLine[] = [];
  let subtotalVnd = 0;

  for (const line of sourceLines) {
    const product = view.productsById.get(line.productId);
    if (product === undefined) {
      return fail(
        "MISSING_REFERENCE",
        "orderLines.productId",
        "Snapshot thiếu sản phẩm được tham chiếu"
      );
    }

    const lineTotalVnd = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotalVnd) ||
        !Number.isSafeInteger(subtotalVnd + lineTotalVnd)) {
      return fail(
        "INVALID_AMOUNT",
        "orderLines",
        "Tạm tính vượt miền số nguyên an toàn"
      );
    }

    subtotalVnd += lineTotalVnd;
    lines.push({
      lineNo: line.lineNo,
      productId: line.productId,
      currentProductName: product.name,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd,
      lineTotalVnd
    });
  }

  return {
    ok: true,
    value: {
      orderId: order.id,
      version: order.version,
      customerName: customer.name,
      currency: "VND",
      lines,
      subtotalVnd
    }
  };
}
```

`getOrderDetail` không gọi database, không đọc đồng hồ hệ thống và không sửa `view`. Với **cùng một snapshot ổn định** và cùng `orderId`, nó trả cùng kết quả. Đây là một phép biến đổi thuận tiện cho unit test.

Lưu ý kết quả chỉ là **tạm tính theo giá snapshot trong dòng hàng**; chưa bao gồm thuế, phí vận chuyển, khuyến mãi hoặc quyết định có thể thanh toán.

### 7.3. Minh họa dữ liệu và kết quả

```typescript
const rows: RelationalRows = {
  customers: [
    { id: "C-1", name: "Lan" }
  ],
  products: [
    {
      id: "P-BOOK", name: "Sách",
      active: true, currentPriceVnd: 52_000
    },
    {
      id: "P-PEN", name: "Bút",
      active: true, currentPriceVnd: 5_000
    }
  ],
  orders: [
    {
      id: "O-101", customerId: "C-1",
      status: "draft", version: 3
    }
  ],
  orderLines: [
    {
      orderId: "O-101", lineNo: 1,
      productId: "P-BOOK",
      quantity: 2, unitPriceVnd: 50_000
    },
    {
      orderId: "O-101", lineNo: 2,
      productId: "P-PEN",
      quantity: 3, unitPriceVnd: 5_000
    }
  ]
};

const built = buildMemoryView(rows);

if (built.ok) {
  const detail = getOrderDetail(built.value, "O-101");

  if (detail.ok) {
    console.log(detail.value.subtotalVnd); // 115000
    console.log(detail.value.customerName); // "Lan"
  }
}
```

Sản phẩm `P-BOOK` đang có `currentPriceVnd = 52.000` trong catalog, nhưng dòng của đơn đã ghi `unitPriceVnd = 50.000`, nên tạm tính là \(2\times50.000 + 3\times5.000=115.000\) VND. **Đây là minh họa về ranh giới dữ liệu lịch sử và dữ liệu hiện tại.**

## 8. Cập nhật một quan hệ: bản mới trong RAM, ghi có điều kiện ở database

Giả sử use case cần “thêm một dòng hàng vào đơn đang nháp”. Tư duy DOP tách hai phần:

1. **Quyết định và chuyển trạng thái trong RAM:** kiểm tra dữ liệu, tính kết quả mới, không I/O.
2. **Đảm bảo ghi an toàn:** repository xác nhận phiên bản còn đúng và thực hiện thao tác ghi nguyên tử.

### 8.1. Phép chuyển trạng thái trong bộ nhớ

```typescript
type AddLineCommand = Readonly<{
  orderId: string;
  productId: string;
  quantity: number;
}>;

function addLineToDraft(
  view: MemoryView,
  command: AddLineCommand
): Result<MemoryView> {
  if (!validId(command.orderId) ||
      !validId(command.productId) ||
      !positiveSafeInt(command.quantity)) {
    return fail(
      "INVALID_RECORD",
      "command",
      "Thiếu ID hoặc số lượng không hợp lệ"
    );
  }

  const order = view.ordersById.get(command.orderId);
  if (order === undefined) {
    return fail("ORDER_NOT_FOUND", "orderId", "Không có đơn");
  }
  if (order.status !== "draft") {
    return fail("ORDER_CLOSED", "status", "Đơn không còn cho phép sửa");
  }
  if (order.version >= Number.MAX_SAFE_INTEGER) {
    return fail(
      "VERSION_OVERFLOW",
      "orders.version",
      "Phiên bản đã vượt giới hạn an toàn"
    );
  }

  const product = view.productsById.get(command.productId);
  if (product === undefined) {
    return fail("PRODUCT_NOT_FOUND", "productId", "Không có sản phẩm");
  }
  if (!product.active) {
    return fail(
      "PRODUCT_INACTIVE",
      "productId",
      "Sản phẩm không được phép bán"
    );
  }

  const oldLines = view.linesByOrder.get(order.id) ?? [];
  const lastNo = oldLines.length === 0
    ? 0
    : oldLines[oldLines.length - 1].lineNo;

  if (lastNo >= Number.MAX_SAFE_INTEGER) {
    return fail(
      "LINE_NUMBER_OVERFLOW",
      "lineNo",
      "Không thể tạo số thứ tự mới"
    );
  }

  const nextLine: OrderLine = {
    orderId: order.id,
    lineNo: lastNo + 1,
    productId: product.id,
    quantity: command.quantity,
    unitPriceVnd: product.currentPriceVnd
  };

  // Chỉ copy các container bị thay đổi.
  const ordersById = new Map(view.ordersById);
  ordersById.set(order.id, {
    ...order,
    version: order.version + 1
  });

  const linesByOrder = new Map(view.linesByOrder);
  linesByOrder.set(order.id, [...oldLines, nextLine]);

  return {
    ok: true,
    value: {
      ...view,
      ordersById,
      linesByOrder
    }
  };
}
```

Điểm cần nhìn:

- Không sửa `view.ordersById` hay `view.linesByOrder` đầu vào.
- Các map khách hàng và sản phẩm được **chia sẻ** giữa hai phiên bản vì không đổi.
- Chỉ bản ghi đơn bị thay đổi, danh sách dòng của đơn đó và các container cần thiết được tạo mới.
- Cặp `orderId` + `lineNo` vẫn duy nhất nếu read model ban đầu hợp lệ và mọi cập nhật cùng tuân thủ quy tắc.
- `version` tăng một lần cho lần cập nhật trong bộ nhớ.

**Giới hạn:** hàm không kiểm tra người dùng có quyền sửa đơn, không giữ tồn kho, không kiểm tra giá mới có còn hiệu lực ở thời điểm ghi và không ghi database. Những quyết định đó thuộc use case/repository và hợp đồng nghiệp vụ rộng hơn.

Ngoài ra, `new Map(view.linesByOrder)` sao chép bảng tham chiếu top-level; với dữ liệu cực lớn, đây là chi phí \(O(N)\) theo số đơn được đánh chỉ mục. Nếu cập nhật rất thường xuyên, có thể dùng persistent map, index theo phân vùng, draft sở hữu riêng hoặc chỉ xử lý aggregate được tải thay vì sao chép toàn bộ read model toàn hệ thống.

### 8.2. Kiểm soát lost update bằng phiên bản

Hai request cùng đọc đơn phiên bản 3:

```text
Request A đọc version 3  → tạo version 4 với dòng X
Request B đọc version 3  → tạo version 4 với dòng Y

A ghi trước, thành công.
B cố ghi đè nếu không kiểm tra version → có thể mất dòng X.
```

Một thao tác `saveIfVersionMatches` cần kiểm tra và ghi **nguyên tử**. Pseudocode SQL cho một lần thêm dòng:

```sql
BEGIN;

UPDATE orders
SET version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status = 'draft';

-- Nếu số dòng được UPDATE khác 1: ROLLBACK và báo xung đột,
-- không tiếp tục INSERT.

INSERT INTO order_lines (
  order_id, line_no, product_id, quantity, unit_price_vnd
)
SELECT
  :order_id, :line_no, p.id, :quantity, p.current_price_vnd
FROM products AS p
WHERE p.id = :product_id
  AND p.active = TRUE;

-- Nếu INSERT không tạo đúng một dòng, lỗi FK/unique
-- hoặc kiểm tra miền khác thất bại: ROLLBACK.

COMMIT;
```

Đây là **pseudocode** trình bày ý tưởng chứ không phải đoạn SQL độc lập có thể chạy nguyên vẹn trên mọi driver. Application/repository phải kiểm tra row count, rollback khi cần, xử lý exception và lỗi ràng buộc. Nếu cần chốt giá từ chính sách có phiên bản hoặc bảo vệ tồn kho, phải bổ sung cơ chế tương ứng trong giao dịch/luồng nghiệp vụ.

**Điều kiện quan trọng:** khóa ngoại giữ liên kết tồn tại; nhưng nó không tự bảo đảm “đơn chỉ thêm hàng khi nháp”, “tồn kho đủ” hay “khách có quyền”. Cần kiểm tra đúng nơi với mức isolation phù hợp.

### 8.3. Tính nguyên tử trong RAM khác giao dịch database

| Thuộc tính | Hàm xử lý snapshot trong RAM | Database transaction |
|---|---|---|
| Đối tượng bảo vệ | Giá trị đầu vào và đầu ra trong phạm vi hàm | Dữ liệu lưu trữ và các giao dịch đồng thời |
| Thất bại trước khi công bố | Có thể bỏ bản nháp, không trả dữ liệu mới | Có thể rollback công việc trong giao dịch |
| Nhiều request đồng thời | Không tự giải quyết nếu cùng đọc phiên bản cũ | Có isolation, lock, constraint, CAS tùy thiết kế |
| Nhiều service bên ngoài | Không bảo đảm | Một database transaction cũng không bao phủ tự động hệ thống khác |
| Tính lâu dài | Không tự lưu sau restart | Được quản lý theo cơ chế durability của database |

**Copy-on-write không thay thế khóa ngoại, transaction hoặc concurrency control.** Ngược lại, database transaction không làm một object mutable trong RAM trở nên an toàn với mọi nơi đang giữ alias.

## 9. Snapshot trong RAM có thể cũ hoặc thiếu nhất quán

Trong hệ thống sống, database thay đổi liên tục. Một snapshot trong RAM có thể là:

- **Ảnh chụp nhất quán:** dữ liệu được lấy từ cùng một snapshot giao dịch/phiên bản được đảm bảo.
- **Projection có phiên bản:** được xây từ các sự kiện hoặc bản ghi có offset/version, có thể trễ nhưng có thể truy vết.
- **Cache:** giữ dữ liệu để giảm I/O, cần chính sách hết hạn hoặc vô hiệu hóa.
- **Kết quả truy vấn nhất thời:** chỉ hợp lệ cho một request; không nên dùng mãi như nguồn sự thật.

### 9.1. Vấn đề snapshot lai

Nếu adapter chạy:

1. Đọc bảng `orders`.
2. Một giao dịch khác chuyển đơn sang trạng thái `submitted` và ghi thêm dòng.
3. Adapter đọc bảng `order_lines`.

Kết quả trong RAM có thể ghép dữ liệu từ **những thời điểm khác nhau**. Kiểm tra tham chiếu chỉ bảo đảm quan hệ trông có vẻ hợp lệ, không bảo đảm trạng thái là ảnh chụp đã từng tồn tại nguyên vẹn ở một thời điểm.

Khi tính nhất quán quan trọng, có thể:

- Dùng **một câu SQL** hoặc giao dịch đọc với isolation phù hợp.
- Đọc qua **phiên bản** hoặc checkpoint đã được công bố.
- Kiểm tra lại trạng thái tại **thời điểm ghi**.
- Coi read model là **eventually consistent** và chỉ dùng cho báo cáo/UI chấp nhận trễ.

Không mặc định mọi thao tác đọc trong một giao dịch sẽ tự có cùng snapshot ở mọi mức isolation. Cần kiểm tra ngữ nghĩa của database thực tế.

### 9.2. Cache và invalidation

Nếu snapshot sản phẩm được cache, cập nhật tên hoặc giá trong database không tự làm thay đổi Map trong RAM. Cần chính sách:

| Cách làm | Ưu điểm | Rủi ro |
|---|---|---|
| TTL | Dễ triển khai | Dữ liệu cũ trong thời gian TTL |
| Explicit invalidation | Dữ liệu có thể cập nhật nhanh | Phải phát tín hiệu đúng, xử lý mất sự kiện |
| Versioned cache | Có thể gắn kết quả với phiên bản | Cần nguồn version và quy tắc đồng bộ |
| Read-through cache | Adapter tự nạp khi cache miss | Cold request chậm; cache stampede |
| Không cache | Đơn giản về độ mới | I/O và latency có thể cao |

Không nên sử dụng dữ liệu cache làm bằng chứng cuối cùng cho **tồn kho, phân quyền hoặc tiền** nếu nghiệp vụ yêu cầu kiểm tra nhất quán tại thời điểm ghi.

### 9.3. Read model có thể không phải write model

Read model phục vụ hiển thị có thể chứa tên khách hàng, tổng dòng và tên sản phẩm được nối sẵn. Write model lại cần bất biến: đơn thuộc khách hàng nào, có trạng thái gì, version bao nhiêu, có được thay đổi không.

Việc có hai cách nhìn không đồng nghĩa bắt buộc phải áp dụng kiến trúc CQRS đầy đủ. Có thể chỉ tạo hai DTO/projection trong cùng ứng dụng. Khi số đọc lớn hoặc cần mở rộng độc lập, có thể xem xét read model riêng và đồng bộ bằng event, nhưng phải làm rõ **độ trễ dữ liệu, thứ tự event, replay và lỗi đồng bộ**.

## 10. N+1 queries: khi object graph che giấu ranh giới dữ liệu

Một lỗi hiệu năng phổ biến xuất hiện khi ứng dụng tải 100 đơn rồi, với **mỗi đơn**, gọi database thêm một lần để lấy dòng hàng:

```text
1 query: SELECT 100 orders
100 queries: SELECT lines WHERE order_id = ...
= 101 database round-trips
```

Đây là dạng **N+1 query problem**. Một ORM có thuộc tính `order.lines` tải lười (*lazy loading*) có thể làm lời gọi truy vấn trở nên khó nhìn thấy, khiến mã nghiệp vụ tưởng như đang đọc object trong RAM.

Các hướng giải quyết:

- **Batch fetch:** lấy dòng của tất cả đơn cần thiết bằng một hoặc vài truy vấn `WHERE order_id IN (...)`, tùy giới hạn driver và kích thước lô.
- **Join/projection:** chọn những trường cần dùng bằng câu SQL thích hợp.
- **Eager loading có kiểm soát:** tải trước quan hệ sẽ sử dụng, tránh kéo theo toàn bộ object graph.
- **Index đúng truy vấn:** ví dụ index trên `order_lines.order_id` có thể được hỗ trợ sẵn bởi khóa chính bắt đầu bằng `order_id` trong schema minh họa, nhưng phải kiểm tra query plan thực tế.
- **Pagination và streaming:** không tải tất cả đơn và dòng nếu client chỉ cần một trang.
- **Caching hợp lý:** khi dữ liệu có thể dùng lại và chấp nhận độ trễ cập nhật.

Không phải cứ dùng một query JOIN là nhanh nhất. JOIN trên nhiều quan hệ 1:N có thể nhân bản số dòng trả về; batch fetch có thể tốt hơn tùy kích thước và mẫu truy cập. Nên đo **round-trip, bytes transferred, query plan, số bản ghi, latency và peak memory**.

## 11. Độ phức tạp và chi phí bộ nhớ của chỉ mục

Giả sử có:

- \(C\) khách hàng.
- \(P\) sản phẩm.
- \(O\) đơn.
- \(L\) dòng hàng.

Với thuật toán xây dựng trong phần 6:

- Xây map khách hàng, sản phẩm, đơn: công việc kỳ vọng \(O(C+P+O)\).
- Gom dòng theo đơn: công việc kỳ vọng \(O(L)\) với tra cứu hash map trung bình.
- Sắp xếp dòng trong từng đơn: tổng chi phí \(O(\sum_i L_i \log L_i)\), không quá \(O(L \log L)\) trong trường hợp tổng quát.
- Lấy một đơn và tra khách hàng: thời gian tra khóa trung bình gần \(O(1)\).
- Tạo chi tiết một đơn có \(k\) dòng: \(O(k)\) cho các phép tính và tra cứu theo dòng, dưới giả định hash map trung bình.

Chi phí bộ nhớ bổ sung đến từ **các map, entry, mảng nhóm và bản ghi DTO**. Index tăng tốc truy cập nhưng không miễn phí. Chúng có thể giữ tham chiếu khiến object còn sống lâu hơn dự kiến.

### 11.1. Không giữ toàn bộ database trong RAM chỉ để tạo index

Nếu service chỉ xử lý một đơn mỗi request, việc nạp hàng triệu đơn vào Map để tra mỗi lần có thể lãng phí bộ nhớ và tạo vấn đề đồng bộ. Khi đó:

- Repository lấy một **aggregate** hoặc projection theo mã đơn.
- Database thực hiện lọc bằng index.
- Phép biến đổi trong RAM chỉ nhận dữ liệu cần cho use case.

Ngược lại, nếu một job offline cần duyệt nhiều lần trên một snapshot 100.000 dòng, xây chỉ mục một lần có thể hợp lý hơn truy vấn lặp lại.

### 11.2. Normalization và denormalization theo mục tiêu

**Chuẩn hóa dữ liệu** giúp giảm trùng lặp và duy trì quan hệ trong database. Ví dụ, tên sản phẩm hiện tại chỉ được lưu một nơi trong `products`. Tuy nhiên, **giá tại thời điểm đặt** phải lưu trên từng dòng vì đó là một sự kiện/lựa chọn lịch sử khác với giá hiện tại; đây không phải “trùng dữ liệu sai” một cách đơn giản.

**Phi chuẩn hóa có chủ đích** trong read model có thể giảm truy vấn và join, chẳng hạn lưu `customerName` đã được dùng để hiển thị. Đổi lại, cần hiểu:

- Giá trị có thể cũ khi dữ liệu gốc thay đổi.
- Dữ liệu nào là snapshot lịch sử, dữ liệu nào phải cập nhật theo nguồn hiện tại?
- Ai có trách nhiệm làm mới hoặc rebuild projection?
- Đối tượng nào sở hữu bất biến và quyền sửa?

Không áp dụng khẩu hiệu “chuẩn hóa mọi thứ” hoặc “nhúng mọi thứ” mà không xét sự khác nhau giữa **danh tính, lịch sử và nhu cầu đọc**.

## 12. Ranh giới giữa các bounded context và dịch vụ

Trong một hệ thống có nhiều miền, `ProductId` trong Shipping có thể là tham chiếu đến dữ liệu của Catalog chứ không phải khóa ngoại tới cùng database. Ranh giới sở hữu dữ liệu trở nên quan trọng.

Ví dụ:

- **Ordering** sở hữu đơn và dòng hàng.
- **Catalog** sở hữu sản phẩm, tên hiện tại và thuộc tính bán hàng.
- **Inventory** sở hữu khả năng giữ/trừ tồn kho.
- **Billing** sở hữu khoản phải thu và trạng thái thanh toán.

Một read model Ordering có thể dùng **snapshot sản phẩm được cung cấp qua API/event**, chứ không đọc trực tiếp bảng nội bộ của Catalog. Bằng cách này, hệ thống không buộc các bounded context dùng cùng schema hoặc triển khai cùng lúc.

Các câu hỏi cần giải quyết:

1. **Nguồn sự thật là đâu?** Ai được sửa giá và trạng thái bán?
2. **Dữ liệu cần cũ bao lâu thì được?** Trang catalog có thể chịu trễ vài giây; bước thu tiền có thể cần chốt chính sách rõ hơn.
3. **Làm sao xác minh ID xuyên dịch vụ?** Không phải mọi quan hệ có thể bảo vệ bằng FK của một database.
4. **Khi xóa/thay đổi định danh, ai được thông báo?** Dùng contract/event có phiên bản hoặc yêu cầu API.
5. **Nếu một dịch vụ tạm lỗi, hệ thống xử lý thế nào?** Timeout, retry, outbox, cache và trạng thái chờ phải được thiết kế.

Một mảng `productIds` trong RAM không tự cho biết nguồn dữ liệu đó **có mới, có quyền truy cập và còn tồn tại bên dịch vụ khác không**.

## 13. Gắn quan hệ dữ liệu với locality, AoS, SoA, ECS và batch

Phần lớn mô hình ở trên tập trung vào **đúng nghiệp vụ và dễ hiểu**. Trong workload lớn, cấu trúc quan hệ còn ảnh hưởng đến truy cập bộ nhớ và throughput.

### 13.1. AoS và SoA ở mức phép tính

Nếu cần tính tổng hàng triệu dòng, cấu trúc theo bản ghi (*Array of Structures — AoS*) có thể là:

```typescript
type MoneyLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

const lines: ReadonlyArray<MoneyLine> = [
  { productId: "A", quantity: 2, unitPriceVnd: 50_000 },
  { productId: "B", quantity: 3, unitPriceVnd: 5_000 }
];
```

Trong một pipeline số học có kiểu dữ liệu phù hợp, bố trí theo cột (*Structure of Arrays — SoA*) có thể trông như:

```typescript
type MoneyColumns = Readonly<{
  quantities: Int32Array;
  unitPricesVnd: Float64Array;
}>;

function totalColumns(data: MoneyColumns): number {
  if (data.quantities.length !== data.unitPricesVnd.length) {
    throw new Error("Các cột không cùng độ dài");
  }

  let total = 0;
  for (let i = 0; i < data.quantities.length; i++) {
    const lineTotal = data.quantities[i] * data.unitPricesVnd[i];
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(total + lineTotal)) {
      throw new Error("Tổng tiền vượt miền số nguyên an toàn");
    }
    total += lineTotal;
  }
  return total;
}
```

Đoạn code **minh họa bố cục cột**, không phải đề xuất định dạng tiền tệ cho mọi hệ thống. `Float64Array` dùng số IEEE-754 double và không thể biểu diễn chính xác mọi số nguyên vượt `Number.MAX_SAFE_INTEGER`; `Int32Array` bị giới hạn trong miền 32-bit có dấu. Trong ứng dụng tài chính, nên chọn biểu diễn số nguyên/decimal thích hợp, kiểm soát đơn vị và không dùng `Float32Array` làm tiền.

SoA có thể hữu ích khi chỉ quét `quantity` và `unitPriceVnd`, nhưng chi phí chuyển đổi từ object graph sang cột và ngược lại cũng cần đo. Với một đơn chỉ có vài dòng, cách AoS có thể đơn giản hơn nhiều.

### 13.2. Quan hệ kiểu ECS

Trong **Entity–Component–System (ECS)**, entity thường là ID; component chứa dữ liệu như `Position`, `Velocity`; system lấy những entity có component cần thiết rồi cập nhật theo lô.

Quan hệ giữa các entity có thể được biểu diễn bằng ID, component tham chiếu hoặc graph riêng. Ví dụ, quan hệ “đạn được bắn bởi người chơi nào” có thể dùng `ownerEntityId`. Nhưng ECS **không tự bảo đảm toàn vẹn tham chiếu** khi entity bị xóa hoặc ID được tái sử dụng; cần xử lý vòng đời và có thể sử dụng entity handle có generation/version.

ECS có thể giúp locality nếu storage và iteration được thiết kế phù hợp. Tuy nhiên không phải mọi bài toán quan hệ CRUD hay giao dịch đều cần ECS.

### 13.3. Batch và SIMD

Nếu phải xử lý nhiều triệu dòng theo cùng công thức:

- **Batch** giảm overhead mỗi phần tử hoặc số round-trip I/O.
- **Projection** chỉ tải cột cần thiết.
- **SoA/locality** có thể giảm dữ liệu không liên quan được đưa vào cache.
- **SIMD** có thể tăng throughput cho một số phép toán số độc lập khi nền tảng/compiler/runtime hỗ trợ.

Không tự kết luận một giải pháp nhanh hơn từ tên kỹ thuật. Nếu bottleneck là database query hoặc mạng, chuyển sang SoA chưa chắc có ích. Nếu bottleneck là phép join rải rác trên object graph, lập index tốt có thể quan trọng hơn SIMD. Dùng profiler và benchmark trên workload đại diện trước khi thay đổi thiết kế.

## 14. Lỗi thiết kế thường gặp

| Sai lầm | Vì sao có vấn đề | Hướng giải quyết |
|---|---|---|
| Đưa nguyên object ORM ra mọi tầng | Lazy I/O ẩn, trạng thái mutable, coupling với schema | Dùng repository/adapter và DTO/snapshot theo use case |
| Lưu quan hệ ở hai phía mà không có nguồn sự thật | Danh sách con và cha dễ lệch nhau | Chọn canonical ID/reference, index suy ra |
| Không kiểm tra dangling reference | Join thiếu dữ liệu, kết quả ngầm bị bỏ | FK ở DB; validation khi dựng snapshot |
| Cứ nghĩ `ReadonlyMap` đã immutable runtime | Alias mutable vẫn sửa được | Ownership, factory, encapsulation và runtime protection khi cần |
| Nạp toàn bộ bảng vào RAM cho một request | Tốn memory, startup, stale data | Query projection, pagination và aggregate loading |
| Join từng object bằng query riêng | N+1 network/DB round-trips | Batch fetch, join hoặc preloading có kiểm soát |
| Copy toàn bộ graph cho một thay đổi nhỏ | Allocation/GC lớn | Structural sharing, versioned aggregate, mutation cục bộ an toàn |
| Dùng giá catalog hiện tại cho hóa đơn cũ | Sai lịch sử giá | Lưu giá snapshot trên dòng và chính sách giá |
| Coi check FK là đủ bảo vệ nghiệp vụ | FK không biết trạng thái đơn hay quyền | Domain invariants + transaction/application checks |
| Dùng snapshot RAM làm kết quả ghi chắc chắn | Lost update/concurrent conflict | CAS/version, transaction hoặc cơ chế đồng bộ phù hợp |
| Coi nhiều query là snapshot nhất quán | Có thể trộn dữ liệu khác thời điểm | Isolation phù hợp, version hoặc một câu SQL |
| Ép mọi quan hệ dịch vụ khác thành FK chung | Phá ranh giới sở hữu và triển khai | Hợp đồng dịch vụ, event, snapshot có phiên bản |
| Cố dùng ECS/SIMD cho CRUD nhỏ | Tăng phức tạp không đúng bottleneck | Đo tải, tối ưu query/index trước |

## 15. Bài tập thực hành

### Bài 1 — phân loại quan hệ

Một nền tảng học tập có `Student`, `Course`, `Enrollment` và `Instructor`.

**Yêu cầu:** xác định quan hệ sinh viên–khóa học, giảng viên–khóa học; cho biết thuộc tính `enrolledAt` và `progressPercent` nên đặt ở đâu.

**Gợi ý:** sinh viên–khóa học thường là N:M qua `Enrollment`. Thời điểm ghi danh và tiến độ thuộc **liên kết ghi danh**, không thuộc riêng bản ghi Student hay Course. Quan hệ giảng viên–khóa học phụ thuộc nghiệp vụ: một khóa có thể một hay nhiều giảng viên.

### Bài 2 — phát hiện tham chiếu bị thiếu

Cho dữ liệu:

```typescript
const inputRows: RelationalRows = {
  customers: [{ id: "C-1", name: "Lan" }],
  products: [],
  orders: [{
    id: "O-1", customerId: "C-404",
    status: "draft", version: 0
  }],
  orderLines: []
};
```

**Câu hỏi:** `buildMemoryView` phải trả lỗi gì? Nếu thêm một dòng tham chiếu sản phẩm `P-404`, cần kiểm tra ở ranh giới nào?

**Gợi ý:** `MISSING_REFERENCE` từ `orders.customerId`. Với `orderLines.productId` cũng phải kiểm tra tồn tại; ở database có khóa ngoại, ở RAM phải kiểm tra khi dựng/read model và khi thay đổi.

### Bài 3 — giá lịch sử và tên hiện tại

Catalog có giá của `P-BOOK` là 52.000đ; dòng đơn cũ ghi 50.000đ với số lượng 2.

**Yêu cầu:** tính tạm tính của dòng và giải thích vì sao không dùng giá hiện tại. Nếu muốn hiển thị tên sản phẩm tại thời điểm đặt, cần đổi mô hình gì?

**Gợi ý:** \(2\times 50.000=100.000\)đ. Giá snapshot thuộc dòng hàng; tên lịch sử cần một trường snapshot riêng hoặc nguồn versioned history có thể tái tạo.

### Bài 4 — xử lý N+1

Một màn hình hiển thị 200 đơn hàng. Ứng dụng chạy một truy vấn lấy danh sách đơn rồi một truy vấn lấy dòng cho **mỗi đơn**.

**Yêu cầu:** tính số round-trip và nêu ba cách giảm, cùng rủi ro của JOIN trên nhiều quan hệ 1:N.

**Gợi ý:** 201 round-trips. Dùng batch fetch, join/projection hoặc preload có kiểm soát. JOIN nhiều quan hệ con có thể nhân bản số dòng; cần đo query plan và dữ liệu trả về.

### Bài 5 — ranh giới ghi và version

Hai request đọc đơn version 9; mỗi request thêm một dòng khác nhau và tạo phiên bản 10.

**Yêu cầu:** nếu cả hai ghi đè không kiểm tra version, điều gì xảy ra? Cách bảo vệ phù hợp là gì?

**Gợi ý:** có thể mất một cập nhật. Dùng cập nhật có điều kiện `version = 9` trong transaction, kèm insert dòng phù hợp; request thất bại phải đọc lại và đánh giá lại ý định. Retry cần xử lý idempotency nếu request có thể được gửi lặp.

### Bài 6 — xây chỉ mục

Một job đọc 500.000 `OrderLine` và cần tra dòng theo `orderId` hàng nghìn lần.

**Yêu cầu:** so sánh lọc `allLines.filter` mỗi lần với xây `Map<orderId, lines[]>` trước. Phân tích thời gian xây index, thời gian tra và bộ nhớ.

**Gợi ý:** lọc mỗi lần quét \(O(L)\); xây index khoảng \(O(L)\) rồi tra khóa trung bình gần \(O(1)\) cộng số dòng trả về. Chỉ mục tăng memory và phải được cập nhật hoặc xây lại khi nguồn thay đổi.

### Bài 7 — đồng bộ snapshot

Adapter lần lượt đọc đơn, khách hàng và dòng hàng trong ba query; dữ liệu có thể thay đổi giữa các query.

**Yêu cầu:** mô tả cách tạo snapshot lai, cách hạn chế rủi ro và khi nào chấp nhận eventual consistency.

**Gợi ý:** dùng giao dịch đọc có isolation phù hợp, một truy vấn projection hoặc đọc theo version/checkpoint nếu nghiệp vụ cần cùng thời điểm. Trang tổng quan có thể chịu trễ; quyết định ghi cần kiểm tra lại trạng thái tại thời điểm commit.

### Bài 8 — chọn AoS, SoA hoặc database

Bạn có hai use case:

- API xem chi tiết một đơn gồm 5 dòng.
- Job tính thống kê số lượng 20 triệu dòng hàng.

**Yêu cầu:** với từng use case, bạn chọn query, bố trí trong RAM và kỹ thuật tối ưu nào trước? Những chỉ số nào cần đo?

**Gợi ý:** API nhỏ ưu tiên query/projection đúng, quy tắc miền và latency I/O. Job lớn cân nhắc streaming, projection, batch, index và bố trí theo cột khi profiling xác nhận chi phí bộ nhớ/CPU; đo bytes đọc, throughput, peak RAM, allocation và tính đúng.

## 16. Quy trình lựa chọn mô hình quan hệ

Khi thiết kế một quan hệ dữ liệu mới, hãy tự kiểm tra:

1. **Ý nghĩa miền:** liên kết có cardinality, quyền sở hữu và bất biến gì?
2. **Danh tính và vòng đời:** ID có ổn định không; xóa/đổi trạng thái tác động gì?
3. **Nguồn sự thật:** bảng/dịch vụ nào được phép ghi dữ liệu gốc?
4. **Hợp đồng bộ nhớ:** dùng ID, nhúng object, chỉ mục hay projection; ai sở hữu quyền sửa?
5. **Tính toàn vẹn:** khóa ngoại, unique, validation và luật nghiệp vụ được bảo vệ ở đâu?
6. **Snapshot:** đọc dữ liệu có cần cùng phiên bản và cùng thời điểm không?
7. **Kiểm soát ghi:** transaction, version, CAS, lock và idempotency cần thế nào?
8. **Mẫu truy cập:** use case lấy một aggregate, danh sách phân trang hay duyệt hàng triệu dòng?
9. **Hiệu năng:** đo N+1, số query, kích thước result, RAM, cache, locality và CPU trước tối ưu.
10. **Khả năng mở rộng:** cache/read model, schema evolution và ranh giới bounded context có thay đổi không?

## 17. Tổng kết

Một **quan hệ dữ liệu** có thể được biểu diễn bằng khóa ngoại trong database, bằng ID và chỉ mục trong RAM, hoặc bằng DTO tổng hợp dành riêng cho một use case. Mỗi cách phục vụ một trách nhiệm:

- **Database** quản lý lưu trữ, ràng buộc quan hệ và giao dịch theo khả năng của hệ quản trị.
- **Mô hình miền** xác định liên kết có ý nghĩa gì, vòng đời nào hợp lệ và luật nào phải bảo vệ.
- **Read model trong bộ nhớ** tổ chức dữ liệu để phép xử lý dễ hiểu, có hợp đồng và thuận tiện cho truy vấn cần thiết.
- **Phép biến đổi data-oriented** dùng snapshot và quan hệ được cấp tường minh để join, lọc, tính toán hoặc tạo trạng thái mới; không giấu I/O trong hành vi của object.

Điểm then chốt là **không nhầm “dữ liệu nằm trong RAM” với “dữ liệu là nguồn sự thật”**. Một `Map` không thay thế khóa ngoại; một snapshot bất biến không thay thế transaction; một ORM object graph không tự giải quyết vấn đề N+1 hay tính nhất quán. Khi những ranh giới này rõ ràng, bạn có thể kết hợp thiết kế dễ hiểu với index, batch, projection, locality, SoA, ECS hoặc SIMD ở đúng nơi có lợi ích được đo kiểm.
