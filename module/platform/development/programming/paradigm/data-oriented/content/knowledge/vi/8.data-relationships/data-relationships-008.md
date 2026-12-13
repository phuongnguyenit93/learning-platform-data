# Giữ toàn vẹn tham chiếu khi thêm, sửa hoặc xóa dữ liệu

Trong **Data-Oriented Programming (DOP)**, các giá trị không nhất thiết mang theo một đối tượng sống có phương thức và con trỏ đến mọi đối tượng liên quan. Ta có thể biểu diễn đơn hàng bằng bản ghi chứa `customerId`, dòng hàng bằng `sku`, còn khách hàng và sản phẩm được quản lý trong các bảng dữ liệu độc lập. Cách làm này làm rõ hợp đồng, dễ tách xử lý khỏi lưu trữ và thích hợp khi cần xử lý theo lô.

Tuy nhiên, **tách dữ liệu thành những bảng hoặc tập component cũng tạo ra trách nhiệm bảo vệ quan hệ giữa chúng**. Nếu xóa khách hàng mà vẫn để đơn hàng chứa `customerId` tương ứng, một tham chiếu không còn đích (*dangling reference*) xuất hiện. Nếu cập nhật mã sản phẩm mà không cập nhật các dòng hàng liên quan, báo cáo có thể thiếu dữ liệu hoặc lấy nhầm sản phẩm. Một hàm nghiệp vụ đúng phải bảo toàn những điều kiện này sau mọi thao tác thêm, sửa hoặc xóa.

Bài thuộc chương **Quan hệ dữ liệu** của module `DATA_ORIENTED_PROGRAMMING`. Mục tiêu là hiểu **toàn vẹn tham chiếu** (*referential integrity*) ở cả mô hình nghiệp vụ và bố trí dữ liệu, để giữ các hàm xử lý minh bạch, giảm trạng thái biến đổi được chia sẻ và vẫn có đường tối ưu cho ECS, xử lý batch và bộ nhớ liên tục khi cần.

Sau bài học, bạn sẽ có thể xác định các bất biến tham chiếu, lựa chọn chính sách xóa và cập nhật, viết các phép biến đổi có kết quả rõ ràng, sử dụng khóa ngoại/transaction để tránh trạng thái trung gian sai, và kiểm thử quan hệ ở các thời điểm có cập nhật đồng thời.

## 1. Quan hệ dữ liệu không phải chỉ là một trường ID

Giả sử có ba tập dữ liệu:

| Tập dữ liệu | Khóa định danh | Tham chiếu đi ra | Ý nghĩa |
| --- | --- | --- | --- |
| `Customers` | `customerId` | Không có trong ví dụ | Một khách hàng được nhận diện ổn định. |
| `Products` | `sku` | Không có trong ví dụ | Một sản phẩm có trạng thái còn bán hay ngừng bán. |
| `Orders` | `orderId` | `customerId` và `lines[].sku` | Một đơn hàng của khách, gồm các dòng trỏ đến sản phẩm. |

Ví dụ:

```json
{
  "customers": [
    { "customerId": "KH-01", "name": "Mai" }
  ],
  "products": [
    { "sku": "BUT", "active": true },
    { "sku": "SACH", "active": true }
  ],
  "orders": [
    {
      "orderId": "DH-101",
      "customerId": "KH-01",
      "lines": [
        { "sku": "BUT", "quantity": 2 },
        { "sku": "SACH", "quantity": 1 }
      ]
    }
  ]
}
```

Tồn tại các **quan hệ logic**:

```mermaid
flowchart LR
    C["Customer KH-01"] -->|"được Order tham chiếu"| O["Order DH-101"]
    O -->|"line 1: sku=BUT"| P["Product BUT"]
    O -->|"line 2: sku=SACH"| Q["Product SACH"]
```

Mũi tên trong sơ đồ chỉ quan hệ nghiệp vụ chứ không ám chỉ object hay con trỏ bộ nhớ. Một `customerId` dạng chuỗi có thể được dùng để tra cứu tại một bảng băm, database hoặc API. Điều quan trọng là **ngữ nghĩa của khóa**, không phải việc hai object có cùng vị trí trong bộ nhớ hay không.

### 1.1. Phân biệt định danh và địa chỉ lưu trữ

- **Định danh nghiệp vụ hoặc định danh ổn định** như `customerId` xác định thực thể theo hợp đồng.
- **Khóa ngoại** (*foreign key*) là thuộc tính ở bản ghi tham chiếu sang khóa được quản lý ở tập khác.
- **Vị trí trong mảng**, chỉ số hàng database, địa chỉ bộ nhớ hoặc offset trong buffer chỉ là chi tiết triển khai, trừ khi hệ thống công bố rõ chúng là handle có vòng đời được quản lý.
- **Giá trị hiển thị** như tên khách hàng hoặc tên sản phẩm không nên dùng làm khóa: chúng có thể trùng và thường có thể thay đổi.

Trong ứng dụng nhiều khách thuê (*multi-tenant*), `customerId` có thể chỉ duy nhất **bên trong một tenant**. Khi đó khóa quan hệ thực sự là cặp `(tenantId, customerId)`; chỉ ghép bằng `customerId` có thể vô tình liên kết dữ liệu của hai tenant.

### 1.2. Viết bất biến trước khi viết CRUD

Với phạm vi đơn giản, định nghĩa:

1. Mỗi `orderId` xác định **tối đa một** đơn hàng.
2. Mỗi đơn có `customerId` trỏ tới **một khách hàng đang tồn tại**.
3. Mỗi dòng đơn hàng có `sku` trỏ tới **một sản phẩm đang tồn tại**, `quantity` là số nguyên dương an toàn.
4. Mọi mã tham chiếu phải dùng cùng quy tắc so sánh, chuẩn hóa và phạm vi tenant.
5. Nếu sản phẩm ngừng bán, các đơn lịch sử vẫn phải diễn giải được; nhưng đơn mới có thể bị cấm tham chiếu sản phẩm ấy.

Có thể diễn tả bất biến tham chiếu:

\[
\forall o\in Orders,\quad o.customerId\in Keys(Customers)
\]

\[
\forall o\in Orders,\ \forall l\in o.lines,\quad l.sku\in Keys(Products)
\]

Đây là yêu cầu về **trạng thái hợp lệ sau khi giao dịch được công bố**. Một công đoạn tính toán nội bộ có thể xây dựng dữ liệu tạm thời, nhưng không nên cho bên ngoài quan sát hoặc lưu bền vững một trạng thái vi phạm bất biến.

## 2. Các thao tác thêm, sửa và xóa cần bảo vệ điều gì?

### 2.1. Thêm dữ liệu

Khi thêm đơn hàng mới:

- Kiểm tra `orderId` chưa được sử dụng.
- Kiểm tra khách hàng và tất cả `sku` được tham chiếu tồn tại trong phiên bản dữ liệu có thẩm quyền.
- Kiểm tra các ràng buộc khác: số lượng, đơn vị, trạng thái sản phẩm, quyền truy cập, phạm vi tenant.
- Đảm bảo **không có thao tác khác xóa hoặc thay đổi quan hệ giữa bước kiểm tra và bước ghi**; chỉ kiểm tra trước bằng một truy vấn rời rạc thường chưa đủ.

Nếu khách chưa tồn tại nhưng cần tạo đồng thời với đơn, hai thao tác có thể nằm trong **một transaction**, hoặc trong một luồng nghiệp vụ nhiều dịch vụ có trạng thái chờ và cơ chế bù trừ. Không tự tạo khách “rỗng” để làm cho phép join thành công.

### 2.2. Sửa dữ liệu

Có nhiều loại sửa khác nhau:

| Thao tác | Rủi ro tham chiếu | Cách tiếp cận |
| --- | --- | --- |
| Đổi tên khách hàng | Không làm đổi khóa nếu `customerId` ổn định | Cập nhật giá trị hiển thị mà không đổi ID. |
| Chuyển đơn sang khách khác | `customerId` mới có thể không tồn tại | Xác thực khách mới, quyền và chính sách chuyển sở hữu. |
| Thêm dòng sản phẩm vào đơn | `sku` không tồn tại hoặc đã ngừng bán | Kiểm tra sản phẩm trong cùng ranh giới nhất quán. |
| Đổi `sku` là khóa sản phẩm | Nhiều dòng đơn cũ vẫn trỏ tới mã cũ | Ưu tiên ID bất biến; nếu cần đổi khóa, có migration hoặc `ON UPDATE` theo chính sách. |
| Đổi giá sản phẩm | Đơn lịch sử có thể bị tính lại theo giá mới | Lưu đơn giá đã áp dụng hoặc phiên bản bảng giá vào chứng từ. |
| Chuyển trạng thái sản phẩm sang ngừng bán | Các đơn cũ vẫn trỏ đến sản phẩm tồn tại | Giữ bản ghi, chỉ cấm tham chiếu mới khi nghiệp vụ yêu cầu. |

Một lỗi thiết kế phổ biến là cập nhật khóa chính trực tiếp trong dữ liệu cha rồi “hy vọng” tất cả các tham chiếu sẽ tự tìm đến ID mới. **ID ổn định** thường giúp giảm đáng kể nhu cầu cập nhật lan truyền.

### 2.3. Xóa dữ liệu

Khi đối tượng cha còn được tham chiếu, có bốn nhóm chính sách thường gặp:

| Chính sách | Khi xóa cha | Phù hợp khi | Cần thận trọng |
| --- | --- | --- | --- |
| **RESTRICT / NO ACTION** | Từ chối xóa nếu còn bản ghi con phụ thuộc | Đơn hàng lịch sử không thể mất khách/sản phẩm tham chiếu | `RESTRICT` và `NO ACTION` có chi tiết thời điểm kiểm tra khác nhau tùy DBMS. |
| **CASCADE** | Xóa các bản ghi con theo quan hệ được khai báo | Dữ liệu con thực sự phụ thuộc vòng đời cha, ví dụ `OrderLine` của một đơn bị hủy xóa hẳn | Xóa lan sang quá nhiều cấp; có thể mất dữ liệu cần lưu trữ. |
| **SET NULL** | Chuyển khóa ngoại của con thành `NULL` | Quan hệ thực sự tùy chọn, ví dụ người xử lý hồ sơ đã nghỉ | Cột phải cho phép `NULL`, và hàm nghiệp vụ phải xử lý trạng thái “không có đích”. |
| **Xóa mềm / lưu trữ** | Giữ bản ghi, đánh dấu `archived/deletedAt` | Có yêu cầu lịch sử, kiểm toán hoặc đơn cũ cần tra cứu | Khóa ngoại vẫn tồn tại nhưng logic nghiệp vụ cần phân biệt “còn được dùng” với “còn tồn tại”. |

Không nên lựa chọn `CASCADE` chỉ để tránh lỗi khóa ngoại. **Mỗi cạnh quan hệ có chính sách vòng đời riêng**: khi xóa đơn hàng có thể xóa dòng đơn; khi ngừng bán sản phẩm lại không được xóa mọi đơn hàng từng mua nó.

## 3. Quan hệ và quyền sở hữu: yếu tố quyết định cách xóa

Phải phân biệt:

- **Quan hệ tham chiếu**: đơn hàng biết khách hàng đã đặt hàng; khách hàng có thể tồn tại độc lập với đơn.
- **Quan hệ sở hữu vòng đời**: một dòng đơn hàng có thể không còn ý nghĩa khi đơn hàng gốc bị xóa.
- **Quan hệ lịch sử hoặc kiểm toán**: chứng từ đã phát hành cần giữ các dữ liệu cần thiết dù bản ghi tham chiếu bị vô hiệu hóa hoặc đổi tên.

Ví dụ thiết kế:

```mermaid
flowchart TD
    C[Customer] -->|được tham chiếu| O[Order]
    O -->|sở hữu các dòng| L[OrderLine]
    P[Product] -->|được tham chiếu| L
    O -->|có thể phát hành| I[Invoice immutable]
```

Nếu cho phép xóa một đơn nháp, có thể xóa cả dòng thuộc đơn đó. Nhưng một `Invoice` đã phát hành là chứng từ nghiệp vụ khác: nó có thể cần lưu **snapshot tên hàng, đơn giá, thuế và số tiền**, không chỉ khóa tới một `Product` đang có thể thay đổi. Việc xóa cứng dữ liệu lịch sử phải tuân chính sách lưu trữ và pháp lý áp dụng, không thể suy ra từ sơ đồ kỹ thuật.

## 4. Dùng database để thực thi toàn vẹn tham chiếu

Với cơ sở dữ liệu quan hệ, **khóa ngoại thực sự** và các ràng buộc duy nhất giúp chặn nhiều lỗi ngay cả khi nhiều tiến trình cùng ghi. Ví dụ cú pháp SQL phổ biến (cần điều chỉnh cho hệ quản trị cụ thể):

```sql
CREATE TABLE customers (
    customer_id VARCHAR(40) PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL
);

CREATE TABLE products (
    sku VARCHAR(40) PRIMARY KEY,
    active BOOLEAN NOT NULL
);

CREATE TABLE orders (
    order_id VARCHAR(40) PRIMARY KEY,
    customer_id VARCHAR(40) NOT NULL,
    FOREIGN KEY (customer_id)
      REFERENCES customers(customer_id)
      ON DELETE RESTRICT
      ON UPDATE RESTRICT
);

CREATE TABLE order_lines (
    order_id VARCHAR(40) NOT NULL,
    line_no INTEGER NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id)
      REFERENCES orders(order_id)
      ON DELETE CASCADE,
    FOREIGN KEY (sku)
      REFERENCES products(sku)
      ON DELETE RESTRICT
);
```

Ý nghĩa:

- `orders.customer_id` phải trỏ đến một `customers.customer_id` tồn tại.
- Một dòng phải thuộc một đơn tồn tại; khi xóa đơn theo chính sách phù hợp, các dòng được xóa cùng.
- Không thể xóa cứng sản phẩm còn được dòng đơn tham chiếu.
- Khóa `(order_id, line_no)` ngăn trùng số dòng trong cùng đơn.

Ràng buộc DB không tự kiểm tra **mọi quy tắc nghiệp vụ**. Ví dụ `active = false` không khiến khóa ngoại trở thành không hợp lệ; muốn cấm tạo dòng mới cho sản phẩm ngừng bán, cần thêm xử lý ở transaction/logic có thể ngăn xung đột đồng thời. Cũng không nên mặc định mọi DBMS cho phép, kiểm tra và trì hoãn ràng buộc theo cùng quy tắc.

### 4.1. Vì sao “đọc rồi kiểm tra rồi ghi” chưa chắc an toàn?

Hai giao dịch đồng thời có thể gây tình huống *time-of-check to time-of-use*:

```text
T1: kiểm tra product BUT còn tồn tại
T2: xóa hoặc vô hiệu hóa product BUT
T1: thêm dòng đơn tham chiếu BUT
```

Nếu không có ràng buộc hoặc cơ chế đồng bộ, T1 có thể ghi tham chiếu sai. **Foreign key** sẽ chặn kiểu vi phạm tồn tại tương ứng ở hệ quản trị có thực thi ràng buộc. Với quy tắc nghiệp vụ phức tạp như “chỉ cho mua sản phẩm active”, cần thiết kế transaction và khóa/phiên bản/trạng thái phù hợp; mức cô lập thấp không tự bảo đảm mọi bất biến.

### 4.2. Transaction và trạng thái công bố

Khi tạo đơn cùng nhiều dòng, các bước phải được ghi nguyên tử về mặt nghiệp vụ:

```sql
BEGIN;
INSERT INTO orders (order_id, customer_id)
VALUES ('DH-101', 'KH-01');

INSERT INTO order_lines (order_id, line_no, sku, quantity)
VALUES
  ('DH-101', 1, 'BUT', 2),
  ('DH-101', 2, 'SACH', 1);
COMMIT;
```

Nếu một dòng vi phạm ràng buộc, transaction phải được xử lý lỗi và rollback, không để lại nửa đơn hàng đã ghi. Tùy DBMS, client có thể cần gọi `ROLLBACK` khi gặp lỗi; đoạn SQL chỉ minh họa luồng thành công. Nếu transaction bao gồm thêm hệ thống ngoài database như gửi email, cần outbox/idempotency hoặc cơ chế phối hợp khác thay vì cho rằng `COMMIT` của một database cũng hoàn tác được email.

## 5. Mô hình hóa bằng dữ liệu và hàm tách biệt

Ta có thể biểu diễn một đồ thị quan hệ nhỏ bằng `ReadonlyMap` và các hàm nhận/trả snapshot trạng thái. Đây là cách dễ kiểm thử quy tắc trước khi kết nối database hoặc hệ thống sự kiện.

**Phạm vi ví dụ:** dữ liệu đã được giải mã và kiểm tra ở ranh giới I/O, mã ID không rỗng, số lượng là số nguyên dương an toàn. Hàm bên dưới kiểm tra lại những quy tắc liên quan trực tiếp đến quan hệ. Trạng thái được coi là **snapshot do một chủ sở hữu kiểm soát**, không bị sửa từ nơi khác trong lúc gọi; `ReadonlyMap` chỉ là ràng buộc TypeScript, không đóng băng `Map` ở runtime.

### 5.1. Hợp đồng dữ liệu và mã lỗi

```ts
type Customer = Readonly<{
  id: string;
  name: string;
}>;

type Product = Readonly<{
  sku: string;
  active: boolean;
}>;

type Line = Readonly<{
  sku: string;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  lines: readonly Line[];
}>;

type State = Readonly<{
  version: number;
  customers: ReadonlyMap<string, Customer>;
  products: ReadonlyMap<string, Product>;
  orders: ReadonlyMap<string, Order>;
}>;

type ErrorCode =
  | "INVALID_INPUT"
  | "ALREADY_EXISTS"
  | "NOT_FOUND"
  | "INVALID_REFERENCE"
  | "REFERENCED"
  | "INACTIVE_PRODUCT"
  | "VERSION_CONFLICT";

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; code: ErrorCode; message: string }>;

function fail(code: ErrorCode, message: string):
    Readonly<{ ok: false; code: ErrorCode; message: string }> {
  return { ok: false, code, message };
}

function validId(id: string): boolean {
  return typeof id === "string" && id.trim().length > 0;
}
```

Ta dùng khóa `id` và `sku` như các giá trị định danh ổn định. Một phiên bản mới của `State` có `version` tăng dần, nhưng **đếm phiên bản trong hàm thuần chưa phải khóa cạnh tranh thực sự**. Khi lưu nhiều yêu cầu đồng thời, tầng lưu trữ cần bảo đảm thao tác so sánh-đổi (*compare-and-swap*) hoặc transaction nguyên tử.

### 5.2. Thêm đơn: kiểm tra mọi tham chiếu trước khi công bố

```ts
function addOrder(state: State, order: Order): Result<State> {
  if (!validId(order.id) || !validId(order.customerId) ||
      !Array.isArray(order.lines) || order.lines.length === 0) {
    return fail("INVALID_INPUT", "Đơn thiếu ID, khách hoặc danh sách dòng");
  }
  if (state.orders.has(order.id)) {
    return fail("ALREADY_EXISTS", "orderId đã tồn tại: " + order.id);
  }
  if (!state.customers.has(order.customerId)) {
    return fail("INVALID_REFERENCE", "Không có customerId: " + order.customerId);
  }

  const newLines: Line[] = [];
  for (const line of order.lines) {
    if (!validId(line.sku) || !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0) {
      return fail("INVALID_INPUT", "Dòng đơn hàng không hợp lệ");
    }
    const product = state.products.get(line.sku);
    if (product === undefined) {
      return fail("INVALID_REFERENCE", "Không có sku: " + line.sku);
    }
    if (!product.active) {
      return fail("INACTIVE_PRODUCT", "Sản phẩm ngừng bán: " + line.sku);
    }
    newLines.push({ sku: line.sku, quantity: line.quantity });
  }

  const nextOrders = new Map(state.orders);
  // Sao chép danh sách dòng: không giữ tham chiếu mutable do bên gọi sở hữu.
  nextOrders.set(order.id, {
    id: order.id,
    customerId: order.customerId,
    lines: newLines,
  });
  return { ok: true, value: {
    ...state, version: state.version + 1, orders: nextOrders,
  } };
}
```

Hàm **không sửa** `state.orders` hoặc `order.lines`. Khi bất kỳ tham chiếu nào sai, nó trả lỗi và không xuất bản snapshot mới. Với hợp đồng đơn hàng, thao tác tạo các dòng mới giúp tránh bí danh ngầm với mảng nguồn; trong hệ thống thực, cần xác thực mọi giá trị từ JSON và xác định quy tắc ownership cho cả bảng nguồn.

### 5.3. Chuyển đơn sang khách khác: sửa khóa ngoại, không sửa khóa chính

```ts
function changeOrderCustomer(
  state: State,
  orderId: string,
  nextCustomerId: string,
): Result<State> {
  const order = state.orders.get(orderId);
  if (order === undefined) {
    return fail("NOT_FOUND", "Không tìm thấy đơn " + orderId);
  }
  if (!validId(nextCustomerId) ||
      !state.customers.has(nextCustomerId)) {
    return fail("INVALID_REFERENCE", "Khách mới không tồn tại");
  }
  if (order.customerId === nextCustomerId) {
    return { ok: true, value: state }; // Không có thay đổi, giữ version.
  }

  const nextOrders = new Map(state.orders);
  nextOrders.set(orderId, { ...order, customerId: nextCustomerId });
  return { ok: true, value: {
    ...state, version: state.version + 1, orders: nextOrders,
  } };
}
```

Ở đây `orderId` được giữ nguyên; chỉ quan hệ sở hữu khách thay đổi. Trên sản phẩm thật còn có thể có quy tắc phân quyền, thông báo, kiểm toán hoặc cấm chuyển đơn đã chốt. Đây là các **bất biến bổ sung** phải được kiểm tra trước khi công bố thay đổi.

### 5.4. Xóa sản phẩm: từ chối nếu còn ai tham chiếu

```ts
function removeProduct(state: State, sku: string): Result<State> {
  if (!state.products.has(sku)) {
    return fail("NOT_FOUND", "Không có sản phẩm " + sku);
  }
  for (const order of state.orders.values()) {
    if (order.lines.some(line => line.sku === sku)) {
      return fail("REFERENCED", "Sản phẩm còn được đơn " + order.id + " tham chiếu");
    }
  }

  const nextProducts = new Map(state.products);
  nextProducts.delete(sku);
  return { ok: true, value: {
    ...state, version: state.version + 1, products: nextProducts,
  } };
}

function archiveProduct(state: State, sku: string): Result<State> {
  const product = state.products.get(sku);
  if (product === undefined) {
    return fail("NOT_FOUND", "Không có sản phẩm " + sku);
  }
  if (!product.active) return { ok: true, value: state };

  const nextProducts = new Map(state.products);
  nextProducts.set(sku, { ...product, active: false });
  return { ok: true, value: {
    ...state, version: state.version + 1, products: nextProducts,
  } };
}
```

`removeProduct` thể hiện chính sách **RESTRICT**: xóa không diễn ra nếu còn tham chiếu. `archiveProduct` giữ sản phẩm để những đơn cũ vẫn có thể tra cứu, nhưng `addOrder` đã được thiết kế để từ chối tạo tham chiếu mới tới sản phẩm ngừng bán.

Không nên coi xóa mềm là xóa khỏi mọi truy vấn; các báo cáo và API cần định nghĩa rõ chúng có bao gồm dữ liệu đã archive hay không.

### 5.5. Xóa đơn trước khi xóa khách: thứ tự và thao tác nguyên tử

```ts
function removeOrder(state: State, orderId: string): Result<State> {
  if (!state.orders.has(orderId)) {
    return fail("NOT_FOUND", "Không có đơn " + orderId);
  }
  const nextOrders = new Map(state.orders);
  nextOrders.delete(orderId);
  return { ok: true, value: {
    ...state, version: state.version + 1, orders: nextOrders,
  } };
}

function removeCustomer(state: State, customerId: string): Result<State> {
  if (!state.customers.has(customerId)) {
    return fail("NOT_FOUND", "Không có khách " + customerId);
  }
  for (const order of state.orders.values()) {
    if (order.customerId === customerId) {
      return fail("REFERENCED", "Khách còn đơn " + order.id);
    }
  }
  const nextCustomers = new Map(state.customers);
  nextCustomers.delete(customerId);
  return { ok: true, value: {
    ...state, version: state.version + 1, customers: nextCustomers,
  } };
}
```

Hai thao tác riêng có thể được gọi nối tiếp trên **snapshot tạm**. Nhưng nếu nghiệp vụ yêu cầu “xóa đơn rồi xóa khách” là một hành động duy nhất, chỉ công bố kết quả sau khi **cả hai bước đều thành công**. Nếu ghi vào database, phải sử dụng transaction tương ứng; không thể coi hai lời gọi ghi riêng là nguyên tử chỉ vì ở tầng hàm chúng được gọi liên tiếp.

## 6. Ví dụ chạy và kiểm tra kết quả

Ta tạo một trạng thái minh họa mà các `Map` chỉ được quản lý trong phạm vi ví dụ:

```ts
const initial: State = {
  version: 1,
  customers: new Map([
    ["KH-01", { id: "KH-01", name: "Mai" }],
    ["KH-02", { id: "KH-02", name: "An" }],
  ]),
  products: new Map([
    ["BUT", { sku: "BUT", active: true }],
    ["SACH", { sku: "SACH", active: true }],
  ]),
  orders: new Map(),
};

const created = addOrder(initial, {
  id: "DH-101",
  customerId: "KH-01",
  lines: [{ sku: "BUT", quantity: 2 }],
});
if (!created.ok) throw new Error(created.message);

const blocked = removeProduct(created.value, "BUT");
console.log(blocked.ok); // false: còn đơn tham chiếu BUT.

const archived = archiveProduct(created.value, "BUT");
if (!archived.ok) throw new Error(archived.message);

const secondOrder = addOrder(archived.value, {
  id: "DH-102",
  customerId: "KH-02",
  lines: [{ sku: "BUT", quantity: 1 }],
});
console.log(secondOrder.ok); // false: sản phẩm đã ngừng bán.

const deletedOrder = removeOrder(archived.value, "DH-101");
if (!deletedOrder.ok) throw new Error(deletedOrder.message);
const deletedProduct = removeProduct(deletedOrder.value, "BUT");
console.log(deletedProduct.ok); // true: không còn đơn nào tham chiếu.

console.log(initial.orders.size); // 0: snapshot ban đầu vẫn nguyên.
```

Với chính sách ví dụ, xóa cứng `BUT` trước khi xóa đơn bị chặn; archive cho phép lưu quan hệ lịch sử; còn sau khi xóa đơn liên quan, xóa cứng mới được phép. **Các thao tác không có tác dụng phụ hạ tầng**: lớp điều phối cần quyết định snapshot nào thực sự được commit.

## 7. Kiểm tra toàn vẹn cho cả snapshot

Kiểm tra ở từng thao tác là cần thiết, nhưng chưa đủ khi hệ thống còn nhập CSV, khôi phục bản sao lưu, chạy migration hoặc nhận dữ liệu từ nguồn ngoài. Nên có hàm **quét toàn bộ tập dữ liệu** để tìm tham chiếu mồ côi và khóa không nhất quán.

```ts
type Violation = Readonly<{
  ownerId: string;
  field: string;
  missingKey: string;
}>;

function findOrphans(state: State): readonly Violation[] {
  const problems: Violation[] = [];

  for (const [orderId, order] of state.orders) {
    if (!state.customers.has(order.customerId)) {
      problems.push({
        ownerId: orderId,
        field: "customerId",
        missingKey: order.customerId,
      });
    }
    for (const line of order.lines) {
      if (!state.products.has(line.sku)) {
        problems.push({
          ownerId: orderId,
          field: "lines[].sku",
          missingKey: line.sku,
        });
      }
    }
  }
  return problems;
}
```

Ví dụ, khi nhập một đơn chứa `customerId: "KH-99"` mà không có `KH-99`, hàm đưa ra bản ghi vi phạm cùng mã đơn và tên trường. Đừng tự động sửa dữ liệu bằng cách tạo khách giả hoặc xóa dòng đơn trừ khi nghiệp vụ có chính sách sửa lỗi được phê duyệt. Nên giữ khả năng **đối soát, ghi log có cấu trúc và cách truy vết nguồn**.

Hàm trên **chỉ kiểm tra tham chiếu mồ côi**. Nó chưa kiểm tra trùng khóa khi xây `Map`, tính hợp lệ của toàn bộ số lượng, tính đúng của trường `id` so với khóa của Map, hoặc quy tắc cross-tenant. Trong hệ thống thật cần một bộ kiểm tra toàn vẹn bao quát tất cả bất biến liên quan.

## 8. Đồng thời, snapshot và cập nhật lạc quan

Cách biến đổi `State → Result<State>` hữu ích vì hàm có thể được kiểm thử trên dữ liệu xác định. Nhưng hai request cùng đọc `version = 5` vẫn có thể tự tạo hai bản cập nhật `version = 6` khác nhau. Nếu lớp lưu trữ ghi bản cuối cùng mà không kiểm tra, sẽ xảy ra **lost update**.

### 8.1. Compare-and-swap tại nơi lưu trữ

Một lược đồ cập nhật lạc quan:

```text
1. Đọc state với version = 5.
2. Tính nextState theo hàm nghiệp vụ không gây I/O.
3. Thử commit nếu version hiện tại vẫn bằng 5.
4. Nếu đúng: ghi toàn bộ thay đổi, tăng version thành 6.
5. Nếu sai: không ghi; nạp lại dữ liệu mới rồi tính và kiểm tra lại.
```

**Điểm quyết định** là bước 3 và 4 phải là một thao tác nguyên tử ở nơi lưu trữ. Mỗi hàm tự tăng `version` không đủ bảo vệ nếu hai luồng cùng lấy snapshot cũ. Khi có nhiều bảng quan hệ, cần phạm vi kiểm soát xung đột phù hợp với bất biến, thay vì chỉ cập nhật riêng từng object.

### 8.2. Cập nhật nhiều nguồn và hệ thống phân tán

Nếu `Orders` nằm ở dịch vụ đơn hàng còn `Products` ở dịch vụ danh mục, một transaction SQL cục bộ không thể tự bảo đảm ràng buộc tham chiếu xuyên dịch vụ. Một số lựa chọn:

- **Một nguồn có thẩm quyền cho quan hệ quan trọng**, có API xác thực hoặc giữ dữ liệu tham chiếu cần thiết trong cùng ranh giới giao dịch.
- **Sự kiện và projection** để xây bản sao chỉ đọc phục vụ tra cứu, đi kèm thông tin phiên bản và chính sách nhất quán cuối cùng.
- **Trạng thái chờ xác nhận** khi không thể chứng minh quan hệ ngay; không công bố đơn là hoàn tất trước khi kiểm tra cần thiết.
- **Outbox, retry, idempotency và xử lý bù trừ** cho quy trình trải nhiều hệ thống.
- **Tombstone** (dấu xóa) hoặc sự kiện hủy để phía tiêu thụ biết bản ghi không còn được dùng; đồng bộ thứ tự và phiên bản để tránh sự kiện cũ làm “hồi sinh” dữ liệu.

Tính đúng không đạt được chỉ bằng “có API kiểm tra tồn tại”. Nếu dữ liệu có thể đổi trước khi hành động được commit, giao thức cần nói rõ **ai bảo đảm gì, tại thời điểm nào**.

## 9. Toàn vẹn tham chiếu khi tối ưu bố trí dữ liệu

Trong DOP hoặc Data-Oriented Design, quan hệ có thể được thể hiện bằng ID trong mảng, bảng tra cứu chỉ số hoặc handle tới component. Điều này giảm chi phí duyệt object theo con trỏ, nhưng có thêm rủi ro khi dữ liệu dịch chuyển.

### 9.1. Chỉ số mảng không nhất thiết là ID ổn định

Giả sử một tập thực thể nằm trong mảng liên tục:

```text
index:     0       1       2
entity:   E-10    E-11    E-12
```

Nếu xóa phần tử thứ 1 và dồn mảng, `E-12` có thể chuyển từ index 2 sang index 1. Một tham chiếu đang giữ `index = 2` sẽ sai. Với kỹ thuật `swap-remove` (đổi phần tử cuối vào vị trí bị xóa), nhiều phần tử có thể đổi vị trí theo cách khác; các bảng `entityId → index` phải được cập nhật đồng bộ.

Để bảo vệ quan hệ, có thể:

- Giữ **ID ổn định** riêng với chỉ số vật lý và cập nhật bảng tra cứu khi sắp xếp/xóa.
- Dùng **handle gồm index + generation**; nếu slot được tái sử dụng, generation thay đổi để phát hiện handle cũ.
- Dùng **sparse set / archetype map** theo ECS, với quy tắc cập nhật chỉ mục và di chuyển component.
- **Hoãn thay đổi cấu trúc** đến ranh giới frame hoặc batch, để các system không giữ view đang bị xóa hoặc tái bố trí giữa chừng.

Ví dụ handle:

```ts
type Handle = Readonly<{ slot: number; generation: number }>;
type Slot<T> = Readonly<{ generation: number; value: T | null }>;

function resolveHandle<T>(
  slots: readonly Slot<T>[],
  handle: Handle,
): T | undefined {
  if (!Number.isSafeInteger(handle.slot) || handle.slot < 0 ||
      !Number.isSafeInteger(handle.generation) || handle.generation < 0) {
    return undefined;
  }
  const entry = slots[handle.slot];
  if (entry === undefined || entry.generation !== handle.generation ||
      entry.value === null) {
    return undefined;
  }
  return entry.value;
}
```

Ví dụ trên chỉ minh họa cách **phát hiện** handle lỗi thời. Bộ quản lý slot còn phải tăng generation khi hủy/tái sử dụng, xử lý giới hạn bộ đếm và bảo đảm thao tác đọc/ghi đồng bộ. Không thể bảo đảm an toàn chỉ bằng cách thêm trường generation nhưng không quản lý vòng đời nó.

### 9.2. Xử lý theo lô, SoA và SIMD

Một bảng quan hệ lớn có thể lưu dữ liệu theo **Array of Structures (AoS)** hoặc **Structure of Arrays (SoA)**. Ví dụ bảng dòng đơn dạng SoA có:

```text
orderIds[]     = ["DH-101", "DH-101", "DH-102"]
productIds[]   = ["BUT", "SACH", "BUT"]
quantities[]   = [2, 1, 3]
```

Ba cột phải có **cùng độ dài và cùng cách ánh xạ chỉ số hàng**. Khi lọc, xóa, sắp xếp hoặc chia partition, phải áp dụng cùng một phép hoán vị cho tất cả cột, nếu không sẽ ghép số lượng của dòng này với sản phẩm dòng khác.

Với batch lớn, ta có thể:

1. Kiểm tra khóa tham chiếu theo batch qua chỉ mục hoặc join ở nguồn lưu trữ.
2. Giữ các dòng không hợp lệ trong tập lỗi riêng với khóa truy vết.
3. Chỉ cho xử lý phép tính số học sau khi các tham chiếu cần thiết đã được xác thực.
4. Ghi hoặc công bố kết quả theo ranh giới nguyên tử/phân đoạn rõ nghĩa.

**SIMD** có thể hữu ích khi áp dụng cùng phép tính trên các mảng số liên tục, chẳng hạn số lượng nhân đơn giá sau khi ghép khóa. Nó **không tự giải quyết** việc khóa bị xóa, ID lỗi thời, foreign key giữa nhiều nguồn, hay quy tắc transaction. Cần đo chi phí kiểm tra quan hệ, chuyển đổi AoS/SoA, cache và bộ nhớ đỉnh thay vì chỉ nhìn thời gian một vòng nhân số.

## 10. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Xóa sản phẩm rồi để các dòng đơn còn `sku` cũ | Tham chiếu mồ côi, báo cáo không tra được sản phẩm | RESTRICT hoặc archive/tombstone có chính sách rõ. |
| Dùng `ON DELETE CASCADE` cho mọi quan hệ | Xóa lan truyền vào dữ liệu lịch sử cần giữ | Phân loại quan hệ sở hữu và tham chiếu riêng từng cạnh. |
| Đổi khóa chính vì đổi tên hiển thị | Phải cập nhật hàng loạt khóa ngoại | Tách ID ổn định khỏi tên và mã hiển thị. |
| Kiểm tra tồn tại bằng API rồi ghi rất lâu sau | Quan hệ có thể thay đổi trong khoảng chờ | Transaction, version/lock hoặc giao thức nhất quán. |
| Cho rằng `ReadonlyMap` bảo đảm bất biến runtime | Nơi khác có thể sửa `Map` gốc qua bí danh | Snapshot độc lập, quyền sở hữu và chính sách công bố rõ. |
| Dùng ID chỉ duy nhất trong tenant mà không lưu `tenantId` | Liên kết chéo tenant | Khóa tổ hợp và ràng buộc cùng phạm vi. |
| Không kiểm tra các bản ghi nhập từ batch/migration | Tham chiếu sai lọt vào hệ thống | Kiểm tra toàn tập, quarantine và đối soát. |
| Xóa component ECS khi system còn giữ chỉ số | Handle trỏ nhầm thực thể sau khi tái sử dụng slot | ID/generation và quản lý thay đổi cấu trúc. |
| Thay đổi thứ tự một cột SoA riêng lẻ | Các trường của các hàng bị ghép nhầm | Di chuyển/hoán vị mọi cột cùng nhau. |
| Tin rằng archive tự đủ bảo vệ đơn mới | Đơn mới vẫn có thể trỏ đến sản phẩm ngừng bán | Kiểm tra trạng thái active khi tạo quan hệ mới. |

## 11. Kiểm thử theo bất biến chứ không chỉ theo lời gọi

Những ca thử quan trọng:

1. Tạo đơn với khách và sản phẩm hợp lệ: trả snapshot mới; trạng thái gốc không bị sửa.
2. Tạo đơn với `customerId` không có: trả `INVALID_REFERENCE`, không có đơn mới.
3. Tạo đơn có một `sku` không tồn tại: toàn bộ đơn bị từ chối, không ghi một phần.
4. Tạo đơn có sản phẩm `active = false`: trả `INACTIVE_PRODUCT`.
5. Tạo đơn với `orderId` trùng: trả `ALREADY_EXISTS`.
6. Chuyển đơn sang khách không tồn tại: thất bại, quan hệ cũ giữ nguyên.
7. Xóa sản phẩm/khách còn được tham chiếu: trả `REFERENCED`.
8. Archive sản phẩm: đơn cũ vẫn tham chiếu được, đơn mới không được mua sản phẩm ấy.
9. Xóa đơn rồi xóa sản phẩm không còn tham chiếu: thành công theo chính sách.
10. Hai request đọc cùng version và commit cạnh tranh: chỉ một commit được chấp nhận; request còn lại phải tính lại hoặc báo xung đột.
11. Nhập dữ liệu có tham chiếu mồ côi: bộ kiểm tra toàn tập trả vị trí và khóa lỗi.
12. ECS xóa rồi tái sử dụng slot: handle cũ không thể trỏ nhầm tới thực thể mới.

Có thể viết thêm kiểm thử theo thuộc tính cho trạng thái hợp lệ:

```text
Sau mỗi thao tác thành công:
  mọi order.customerId đều tồn tại trong customers
  mọi order.lines[].sku đều tồn tại trong products
  không có orderId trùng
  số lượng dòng luôn là số nguyên dương hợp lệ
  version chỉ tăng khi trạng thái thay đổi

Sau mỗi thao tác thất bại:
  snapshot đầu vào không thay đổi
  không xuất bản trạng thái mới không hợp lệ
```

Với database, hãy thử cả **cạnh tranh đồng thời và rollback**: unit test hàm thuần không thể thay thế integration test kiểm tra foreign key, isolation và chiến lược commit trên hệ quản trị thật.

## 12. Mẫu thiết kế hợp đồng quan hệ

Trước khi tạo endpoint CRUD hoặc system ECS, trả lời:

```text
Tập dữ liệu và bản ghi nào được tham chiếu:
Định danh ổn định, khóa tổ hợp, phạm vi tenant:
Quan hệ 1:1, 1:N, N:M và tính bắt buộc/tùy chọn:
Quy tắc thêm: cần xác thực đích và trạng thái nào:
Quy tắc sửa: khóa nào bất biến, quan hệ nào được đổi:
Quy tắc xóa cho từng cạnh: RESTRICT / CASCADE / SET NULL / archive:
Điều gì phải được giữ lại để tra cứu lịch sử/kiểm toán:
Transaction, isolation và cơ chế giải quyết ghi cạnh tranh:
Version/snapshot và thời điểm được phép công bố trạng thái:
Nguồn có thẩm quyền nếu quan hệ trải nhiều dịch vụ:
Cách phát hiện tham chiếu mồ côi, log lỗi và sửa dữ liệu:
Handle, generation và cập nhật chỉ mục nếu dùng ECS/SoA:
Giới hạn bộ nhớ, kích thước batch và vị trí kiểm tra tham chiếu:
Kiểm thử bất biến trước/sau khi thêm, sửa, xóa:
```

**Bài tập thực hành.** Hệ thống quản lý khóa học có `Students`, `Courses` và `Enrollments`. Mỗi đăng ký tham chiếu một học viên và một khóa học; mỗi cặp `(studentId, courseId)` chỉ có một đăng ký đang hoạt động. Một khóa học có thể được ngừng mở đăng ký nhưng vẫn phải giữ lịch sử. Hãy thiết kế dữ liệu và bất biến, chọn chính sách khi xóa học viên/khóa học, viết `addEnrollment` và `archiveCourse` bằng hàm nhận–trả snapshot, và mô tả transaction xử lý hai lời gọi đăng ký đồng thời. Cuối cùng, giả sử lưu các `Enrollments` bằng mảng song song, hãy nêu cách lọc hoặc xóa hàng mà không làm các cột mất đồng bộ.

**Kết luận:** Toàn vẹn tham chiếu là **cam kết rằng các quan hệ giữa dữ liệu vẫn có nghĩa sau khi thêm, sửa hoặc xóa**, không chỉ là một thuộc tính `id` có kiểu chuỗi. Giữ khóa ổn định, công khai chính sách vòng đời, kiểm soát cạnh tranh khi commit và kiểm tra tham chiếu ở ranh giới phù hợp giúp chương trình DOP dễ suy luận và dễ thay đổi. Khi tối ưu bằng chỉ mục, buffer, ECS, batch hoặc SIMD, các bất biến ấy vẫn phải được bảo toàn dù cách lưu dữ liệu đã khác.
