# Khóa, định danh ổn định và tham chiếu giữa các bản ghi

Trong **Data Oriented Programming (DOP)**, dữ liệu được mô tả bằng những cấu trúc có hợp đồng rõ ràng; các phép xử lý được tách khỏi cách các bản ghi lưu trữ và tham chiếu lẫn nhau. Khi một đơn hàng liên kết tới khách hàng và sản phẩm, lựa chọn khóa và định danh ảnh hưởng trực tiếp đến **tính đúng đắn**, **khả năng thay đổi cấu trúc**, **hiệu năng tra cứu** và **tính toàn vẹn dữ liệu**.

Bài học thuộc chương **Quan hệ dữ liệu** của module **DATA_ORIENTED_PROGRAMMING**. Chúng ta sẽ phân biệt khóa với định danh, chọn định danh bền vững, biểu diễn quan hệ bằng tham chiếu thay vì sao chép tùy tiện, rồi nối các bản ghi qua bảng tra cứu. Cuối bài, ta mở rộng tư duy sang cơ sở dữ liệu, xử lý theo lô, ECS và bố trí bộ nhớ phục vụ tính cục bộ, SIMD.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **định danh (identity)**, **khóa (key)**, **khóa chính**, **khóa ngoại**, **khóa tự nhiên**, **khóa thay thế** và **khóa ghép**.
2. Giải thích vì sao **vị trí phần tử trong mảng** hoặc **địa chỉ bộ nhớ** thường không phải định danh ổn định để lưu hoặc truyền giữa các hệ thống.
3. Thiết kế các bản ghi có tham chiếu bằng ID, chỉ rõ quan hệ một–nhiều và nhiều–nhiều.
4. Kiểm tra **duy nhất**, **tồn tại tham chiếu** và các bất biến liên quan, kể cả khi dữ liệu thay đổi đồng thời.
5. Dùng chỉ mục tra cứu để nối dữ liệu, trình bày kết quả mà không tạo quan hệ ngầm khó kiểm soát.
6. Nêu được đánh đổi giữa dễ hiểu và hiệu năng khi dùng khóa chuỗi, mã số, chỉ mục mảng và các handle có thế hệ trong ECS.

## 2. Bắt đầu bằng bài toán: đơn hàng liên kết với ai?

Giả sử ứng dụng bán sách có ba tập bản ghi:

**Khách hàng**

| ID khách hàng | Tên hiển thị |
| --- | --- |
| C-01 | An |
| C-02 | Bình |

**Sản phẩm**

| ID sản phẩm | Tên | Giá VND |
| --- | --- | ---: |
| P-10 | Sách A | 120.000 |
| P-20 | Bút B | 15.000 |

**Đơn hàng**

| ID đơn | ID khách hàng | Danh sách mặt hàng |
| --- | --- | --- |
| O-100 | C-01 | (P-10, 2), (P-20, 3) |
| O-101 | C-02 | (P-10, 1) |

Ở đây, đơn O-100 tham chiếu đến khách C-01 và hai sản phẩm P-10, P-20. Dữ liệu của khách hàng và sản phẩm có thể nằm trong các bảng, mảng hoặc dịch vụ khác nhau. Để kết nối chúng, chỉ cần một **giá trị định danh được các bên cùng hiểu**, không cần nhúng toàn bộ đối tượng sản phẩm vào mọi đơn.

~~~mermaid
flowchart LR
    C1["Customer C-01"] --> O1["Order O-100"]
    C2["Customer C-02"] --> O2["Order O-101"]
    O1 --> L1["Line (P-10, 2)"]
    O1 --> L2["Line (P-20, 3)"]
    O2 --> L3["Line (P-10, 1)"]
    L1 --> P1["Product P-10"]
    L2 --> P2["Product P-20"]
    L3 --> P1
~~~

Sơ đồ cho thấy **cùng một sản phẩm có thể được nhiều đơn tham chiếu**. Nếu tên sản phẩm thay đổi, bản ghi danh mục cập nhật tại nguồn có thẩm quyền; giao diện có thể đọc tên mới thông qua ID. Riêng tên và đơn giá **đã cam kết tại thời điểm đặt hàng** có thể cần lưu thành ảnh chụp trong đơn để tái hiện lịch sử giao dịch. Khi đó bản sao lịch sử có mục đích khác với dữ liệu danh mục hiện tại.

## 3. Phân biệt định danh, khóa và tham chiếu

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Identity / định danh** | Đây là thực thể logic nào xuyên suốt vòng đời? | Sản phẩm P-10 vẫn là P-10 khi đổi tên. |
| **Key / khóa** | Dùng thuộc tính nào để tìm hoặc phân biệt bản ghi? | `productId`; hoặc bộ `(tenantId, productId)`. |
| **Primary key / khóa chính** | Khóa nào được chọn làm định danh duy nhất trong một bảng? | `products.id`. |
| **Foreign key / khóa ngoại** | Bản ghi này trỏ đến bản ghi có khóa nào? | `order_lines.product_id` trỏ tới `products.id`. |
| **Reference / tham chiếu** | Biểu diễn mối liên hệ bằng dữ liệu nào? | `{ productId: "P-10" }`. |
| **Index / chỉ mục tra cứu** | Làm sao tìm nhanh bản ghi theo khóa? | `Map<string, Product>` hoặc chỉ mục CSDL. |

**Identity** là khái niệm của miền nghiệp vụ: “hai bản ghi này có đang nói về cùng một khách hàng hay không?”. **Key** là biểu diễn được lựa chọn để nhận diện trong một phạm vi cụ thể. Một thực thể có thể có nhiều khóa ứng viên, nhưng không nên để logic nghiệp vụ tùy tiện đổi từ khóa này sang khóa khác.

Ví dụ khách hàng có cả `customerId` lẫn email. Email có thể thay đổi, có thể cần chuẩn hóa và có thể tái sử dụng sau khi tài khoản bị đóng. Dùng email làm **định danh bền vững** thường kéo theo nhiều hệ quả khó quản lý hơn một ID nội bộ ổn định.

### Khóa duy nhất luôn có phạm vi

ID `123` có thể duy nhất trong toàn hệ thống, trong một tenant hoặc chỉ trong một bảng. Nếu hệ thống nhiều khách thuê (*multi-tenant*), cùng một `orderNumber=123` có thể tồn tại ở hai tenant:

~~~text
(tenantId = T1, orderNumber = 123)
(tenantId = T2, orderNumber = 123)
~~~

Khi đó khóa logic có thể là **cặp** `(tenantId, orderNumber)`. Tránh kiểm tra sự tồn tại chỉ bằng `orderNumber` rồi vô tình liên kết sang dữ liệu tenant khác. Ngay cả khi khóa duy nhất toàn cục, việc được phép truy cập bản ghi vẫn là một **quy tắc phân quyền riêng**.

## 4. Khóa tự nhiên, khóa thay thế và khóa ghép

### Khóa tự nhiên (natural key)

Khóa tự nhiên xuất phát từ một thuộc tính có ý nghĩa trong miền, ví dụ mã ISBN của một **ấn bản sách**. Nó chỉ phù hợp nếu thuộc tính đáp ứng đúng quy tắc duy nhất, tính ổn định và phạm vi của thực thể đang mô hình hóa. ISBN của ấn bản không tự định danh mọi mặt hàng tồn kho hay mọi phiên bản sản phẩm thương mại.

**Ưu điểm:** có thể truy tìm theo mã nghiệp vụ quen thuộc, đôi khi không cần bảng ánh xạ thêm. **Rủi ro:** quy tắc miền thay đổi; mã có thể được sửa, tái cấp hoặc có nhiều định dạng; cùng một mã có thể không duy nhất trong phạm vi hệ thống.

### Khóa thay thế (surrogate key)

Khóa thay thế là ID được cấp riêng để định danh bản ghi, ví dụ số nguyên sinh bởi CSDL hoặc UUID được tạo theo thuật toán phù hợp.

**Ưu điểm:** giảm phụ thuộc giữa quan hệ dữ liệu và thuộc tính nghiệp vụ có thể thay đổi. **Đánh đổi:** cần thêm bước ánh xạ từ mã bên ngoài sang ID nội bộ; vẫn phải đặt ràng buộc duy nhất cho mã nghiệp vụ nếu miền yêu cầu.

### Khóa ghép (composite key)

Khóa ghép dùng nhiều cột để nhận diện một bản ghi. Ví dụ quan hệ giữa đơn hàng và sản phẩm có thể dùng `(orderId, productId)` nếu mỗi sản phẩm chỉ xuất hiện một lần trong một đơn.

~~~text
OrderLine key = (orderId, productId)
O-100, P-10 -> quantity = 2
O-100, P-20 -> quantity = 3
~~~

Nếu hợp đồng **cho phép cùng sản phẩm xuất hiện nhiều dòng** trong một đơn (ví dụ mỗi dòng có chính sách thuế hoặc khuyến mại riêng), khóa ghép này không còn duy nhất. Ta cần `lineId` hoặc `(orderId, lineNumber)` cùng các bất biến tương ứng.

| Lựa chọn | Khi phù hợp | Điểm cần giữ |
| --- | --- | --- |
| Mã nghiệp vụ làm khóa | Mã thật sự duy nhất và ổn định trong phạm vi | Quy tắc chuẩn hóa và không tái sử dụng. |
| ID thay thế | Thuộc tính nghiệp vụ có thể đổi; có nhiều nguồn tích hợp | Cấp ID và bảo vệ tính duy nhất. |
| Khóa ghép | Quan hệ được định danh bằng tổ hợp tự nhiên của thành phần | Xác định rõ phạm vi và thứ tự thành phần. |
| Khóa ngoại | Một bản ghi tham chiếu tới thực thể khác | Kiểm tra bản ghi đích tồn tại, chính sách xóa và phân quyền. |

## 5. Định danh ổn định khác vị trí lưu trữ

Đây là một sai lầm dễ gặp khi dùng mảng:

~~~typescript
const customers = [
  { id: "C-01", name: "An" },
  { id: "C-02", name: "Bình" }
];

const linkedCustomerPosition = 1; // hiện trỏ đến Bình
customers.unshift({ id: "C-00", name: "Chi" });

console.log(customers[linkedCustomerPosition].id); // "C-01": sai người!
~~~

Chỉ mục mảng `1` là **vị trí hiện tại**, không phải định danh logic của Bình. Chèn, xóa, sắp xếp và nén dữ liệu có thể làm phần tử đổi chỗ. Tham chiếu `customerId: "C-02"` vẫn diễn đạt cùng khách hàng, miễn hệ thống bảo vệ quy tắc cấp và duy trì ID.

Tương tự:

- **Địa chỉ bộ nhớ/con trỏ:** có thể hết hiệu lực khi bộ nhớ được giải phóng, tái cấp hoặc đối tượng bị di chuyển.
- **Index của kết quả truy vấn:** có thể đổi khi sắp xếp hoặc lọc.
- **Số thứ tự hiển thị:** có thể thay đổi theo cấu hình giao diện.
- **ID ổn định:** có hợp đồng về vòng đời, phạm vi và cách giải quyết khi đối tượng bị xóa.

Một ID ổn định không có nghĩa bản ghi không bao giờ thay đổi. Nó có nghĩa **bản ghi có thể cập nhật thuộc tính mà vẫn giữ cùng danh tính**. Một ID cũng không nên được tự ý tái sử dụng cho thực thể khác, vì tham chiếu cũ có thể nhầm sang đối tượng mới.

### ID ổn định phải có chiến lược cấp phát

Một vài lựa chọn thường gặp:

- **Số nguyên sinh từ CSDL:** gọn, truy cập và lưu trữ hiệu quả trong phạm vi hệ thống cấp phát. Cần điều phối khi hợp nhất dữ liệu từ nhiều nguồn.
- **UUID được sinh đúng quy trình:** thuận tiện để cấp phát ở nhiều nơi; va chạm cực kỳ khó xảy ra với thuật toán và nguồn ngẫu nhiên phù hợp, nhưng cơ sở dữ liệu vẫn cần ràng buộc duy nhất.
- **ID dựa trên thời gian hoặc định dạng sắp xếp được:** có thể hỗ trợ một số kiểu truy vấn, nhưng cần hiểu quy tắc đồng hồ, phân phối, thứ tự và chính sách tạo ID cụ thể.
- **ID gồm namespace:** ví dụ `tenantId` kết hợp với `localId` khi danh tính chỉ duy nhất trong tenant.

Không dùng tính “khó đoán” của ID để thay thế kiểm tra phân quyền; người biết ID vẫn có thể không được phép xem hoặc sửa bản ghi.

## 6. Biểu diễn quan hệ dưới dạng dữ liệu

DOP khuyến khích **cấu trúc dữ liệu tường minh** và các phép biến đổi riêng để nối hoặc chiếu dữ liệu.

~~~typescript
type Customer = Readonly<{
  id: string;
  displayName: string;
}>;

type Product = Readonly<{
  id: string;
  name: string;
  currentPriceVnd: number;
}>;

type OrderLine = Readonly<{
  productId: string;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  lines: readonly OrderLine[];
}>;

const customers: readonly Customer[] = [
  { id: "C-01", displayName: "An" },
  { id: "C-02", displayName: "Bình" }
];

const products: readonly Product[] = [
  { id: "P-10", name: "Sách A", currentPriceVnd: 120_000 },
  { id: "P-20", name: "Bút B", currentPriceVnd: 15_000 }
];

const orders: readonly Order[] = [
  {
    id: "O-100",
    customerId: "C-01",
    lines: [
      { productId: "P-10", quantity: 2 },
      { productId: "P-20", quantity: 3 }
    ]
  },
  {
    id: "O-101",
    customerId: "C-02",
    lines: [{ productId: "P-10", quantity: 1 }]
  }
];
~~~

Quan hệ ở đây thể hiện bằng các **giá trị ID thông thường**: `customerId` và `productId`. Dữ liệu đơn hàng không giữ con trỏ tới đối tượng `Customer` hoặc `Product` cụ thể. Điều này thuận lợi khi tuần tự hóa JSON, lưu vào CSDL, truyền qua queue hoặc tải riêng từng tập bản ghi.

Tuy nhiên, chỉ khai báo kiểu `string` chưa ngăn việc gán nhầm `customerId` vào `productId`. Với ứng dụng lớn, có thể dùng **branded ID types** trong TypeScript hoặc các kiểu ID riêng trong ngôn ngữ có kiểm tra kiểu mạnh hơn. Dù vậy, kiểm tra tại runtime vẫn bắt buộc cho dữ liệu đi vào từ mạng.

## 7. Nối dữ liệu bằng chỉ mục có kiểm tra

Một phép nối dữ liệu (*join*) cần biết **khóa để tra cứu**, chính sách xử lý tham chiếu không tồn tại và dạng kết quả mong muốn. Với dữ liệu nhỏ, duyệt toàn bộ danh sách cho mỗi tham chiếu vẫn chạy được; với nhiều bản ghi, nên tạo bảng tra cứu theo ID.

~~~typescript
type Issue = Readonly<{
  path: string;
  code: "INVALID_ID" | "DUPLICATE_ID" |
        "MISSING_REFERENCE" | "INVALID_QUANTITY";
  message: string;
}>;

type IndexResult<T> = Readonly<{
  index: ReadonlyMap<string, T>;
  issues: readonly Issue[];
}>;

function indexById<T extends { readonly id: string }>(
  rows: readonly T[],
  collection: string
): IndexResult<T> {
  const index = new Map<string, T>();
  const issues: Issue[] = [];
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    const path = collection + "[" + i + "].id";
    if (row.id.trim() === "") {
      issues.push({
        path, code: "INVALID_ID", message: "ID không được rỗng"
      });
    } else if (index.has(row.id)) {
      issues.push({
        path, code: "DUPLICATE_ID", message: "ID bị trùng: " + row.id
      });
    } else {
      index.set(row.id, row);
    }
  }
  return { index, issues };
}

type OrderView = Readonly<{
  orderId: string;
  customerName: string;
  lines: readonly Readonly<{
    productName: string;
    quantity: number;
  }>[];
}>;

type JoinResult = Readonly<{
  views: readonly OrderView[];
  issues: readonly Issue[];
}>;

function resolveOrders(
  sourceCustomers: readonly Customer[],
  sourceProducts: readonly Product[],
  sourceOrders: readonly Order[]
): JoinResult {
  const c = indexById(sourceCustomers, "customers");
  const p = indexById(sourceProducts, "products");
  const o = indexById(sourceOrders, "orders");
  const issues: Issue[] = [...c.issues, ...p.issues, ...o.issues];
  if (issues.length > 0) {
    // Không tạo kết quả nối trên tập có khóa trùng/không hợp lệ.
    return { views: [], issues };
  }

  const views: OrderView[] = [];
  for (const order of sourceOrders) {
    const customer = c.index.get(order.customerId);
    if (customer === undefined) {
      issues.push({
        path: "orders[" + order.id + "].customerId",
        code: "MISSING_REFERENCE",
        message: "Không tìm thấy khách hàng " + order.customerId
      });
      continue;
    }

    const lines: { productName: string; quantity: number }[] = [];
    let valid = true;
    for (let i = 0; i < order.lines.length; i++) {
      const line = order.lines[i];
      const path = "orders[" + order.id + "].lines[" + i + "]";
      const product = p.index.get(line.productId);
      if (product === undefined) {
        valid = false;
        issues.push({
          path: path + ".productId",
          code: "MISSING_REFERENCE",
          message: "Không tìm thấy sản phẩm " + line.productId
        });
      }
      if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
        valid = false;
        issues.push({
          path: path + ".quantity",
          code: "INVALID_QUANTITY",
          message: "Số lượng phải là số nguyên dương"
        });
      }
      if (product !== undefined &&
          Number.isSafeInteger(line.quantity) && line.quantity > 0) {
        lines.push({ productName: product.name, quantity: line.quantity });
      }
    }

    if (valid) {
      views.push({
        orderId: order.id,
        customerName: customer.displayName,
        lines
      });
    }
  }
  // Không công bố kết quả từng phần nếu có tham chiếu lỗi.
  return issues.length === 0 ? { views, issues } : { views: [], issues };
}

const joined = resolveOrders(customers, products, orders);
if (joined.issues.length === 0) {
  console.log(joined.views[0].customerName); // "An"
  console.log(joined.views[0].lines[0].productName); // "Sách A"
}
~~~

Trong đoạn mã này, các `Map` là **chỉ mục tạm** được tạo để phục vụ một lần nối dữ liệu. Nếu bộ dữ liệu ít thay đổi và nhiều truy vấn, có thể duy trì chỉ mục lâu hơn, nhưng khi bản ghi bị thêm, đổi ID hoặc xóa thì chỉ mục cũng phải được cập nhật nhất quán.

**Hợp đồng minh họa:** tất cả ID khác rỗng và duy nhất theo từng tập, mọi tham chiếu đều phải tìm được bản ghi đích, số lượng phải là số nguyên dương. Kết quả nối chỉ được xuất khi không còn lỗi; hàm không thay đổi các bản ghi gốc. Đây là bước tạo **projection để hiển thị**, chưa phải thao tác đặt hàng hay ghi tiền.

Với `n` bản ghi nguồn để lập chỉ mục và `m` tham chiếu phải giải quyết, thời gian kỳ vọng là **O(n + m)** khi dùng bảng băm phù hợp, còn bộ nhớ phụ tỷ lệ với số khóa và dữ liệu kết quả. Dùng `find` quét tất cả sản phẩm cho từng dòng đơn hàng có thể tốn **O(m × số sản phẩm)**.

## 8. Quan hệ một–nhiều và nhiều–nhiều

### Một–nhiều

Một khách hàng có nhiều đơn; mỗi đơn trong ví dụ thuộc đúng một khách. Khóa ngoại `orders.customerId` thể hiện quan hệ, và ta có thể tổng hợp đơn theo khách:

~~~typescript
function countOrdersByCustomer(
  sourceOrders: readonly Order[]
): ReadonlyMap<string, number> {
  const counts = new Map<string, number>();
  for (const order of sourceOrders) {
    counts.set(order.customerId, (counts.get(order.customerId) ?? 0) + 1);
  }
  return counts;
}

console.log(countOrdersByCustomer(orders).get("C-01")); // 1
~~~

Hàm này **đếm tham chiếu**, không tự kiểm tra khóa ngoại. Khi dữ liệu đến từ nguồn chưa được xác thực, cần bước kiểm tra tính toàn vẹn trước hoặc đồng thời với việc tổng hợp.

### Nhiều–nhiều

Một đơn có nhiều sản phẩm; một sản phẩm xuất hiện trong nhiều đơn. Quan hệ cần mang thêm dữ liệu như số lượng và giá tại thời điểm đặt:

~~~text
OrderLine(orderId, productId, quantity, unitPriceAtPurchase)
~~~

`OrderLine` là **bản ghi quan hệ có thuộc tính**, không đơn thuần một mũi tên giữa hai đối tượng. Ta cần quyết định bản ghi quan hệ có danh tính riêng hay được định danh bằng cặp khóa `(orderId, productId)`.

Khi nhiều–nhiều chỉ thể hiện “người dùng theo dõi chủ đề”, bảng liên kết có thể dùng `(userId, topicId)` làm khóa chính. Nhưng nếu một người có thể theo dõi, hủy và theo dõi lại nhiều lần với lịch sử riêng, **mỗi lần đăng ký** có thể cần `subscriptionId` hoặc một khóa bao gồm thời điểm/phiên để không xóa mất lịch sử.

## 9. Toàn vẹn tham chiếu trong cơ sở dữ liệu

Trong cơ sở dữ liệu quan hệ, khóa chính, ràng buộc duy nhất và khóa ngoại là một phần của hợp đồng được hệ thống lưu trữ bảo vệ:

~~~sql
CREATE TABLE customers (
    id VARCHAR(40) PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL
);

CREATE TABLE products (
    id VARCHAR(40) PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    current_price_vnd BIGINT NOT NULL CHECK (current_price_vnd >= 0)
);

CREATE TABLE order_header (
    id VARCHAR(40) PRIMARY KEY,
    customer_id VARCHAR(40) NOT NULL
        REFERENCES customers(id) ON DELETE RESTRICT
);

CREATE TABLE order_line (
    order_id VARCHAR(40) NOT NULL
        REFERENCES order_header(id) ON DELETE CASCADE,
    product_id VARCHAR(40) NOT NULL
        REFERENCES products(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);
~~~

Ví dụ chọn chính sách:

- Xóa khách hàng đang được tham chiếu bởi đơn hàng thì **RESTRICT**; không làm mất đơn một cách ngầm định.
- Xóa một đơn thì có thể xóa các dòng thuộc đơn bằng **CASCADE**, vì dòng là thành phần của đơn trong mô hình này.
- Xóa sản phẩm đã có đơn tham chiếu thì **RESTRICT**. Nhiều hệ thống thương mại chọn **ngừng bán/ẩn sản phẩm** và giữ lịch sử thay vì xóa bản ghi danh mục.

Các lựa chọn này phụ thuộc nghiệp vụ. Không đặt `CASCADE` bừa bãi cho mọi quan hệ vì có thể xóa dây chuyền dữ liệu quan trọng. Cú pháp và hành vi chi tiết có thể khác theo hệ quản trị CSDL; cần kiểm tra hỗ trợ của hệ đang dùng.

### Nối trong SQL

~~~sql
SELECT
    o.id AS order_id,
    c.display_name AS customer_name,
    p.name AS product_name,
    ol.quantity
FROM order_header AS o
JOIN customers AS c ON c.id = o.customer_id
JOIN order_line AS ol ON ol.order_id = o.id
JOIN products AS p ON p.id = ol.product_id
ORDER BY o.id, p.id;
~~~

`JOIN` ở đây tạo **dạng xem dữ liệu** từ các quan hệ. Với `INNER JOIN`, bản ghi không tìm được đối tác sẽ không xuất hiện ở kết quả. Nếu muốn **phát hiện** bản ghi mồ côi trong một nguồn không có khóa ngoại, dùng chiến lược kiểm tra riêng (ví dụ `LEFT JOIN` rồi lọc khóa đích `IS NULL`), thay vì xem việc bản ghi bị biến mất là hợp lệ.

### Kiểm tra tại thời điểm ghi

Giả sử ứng dụng đọc được rằng sản phẩm P-10 tồn tại, nhưng một tiến trình khác xóa sản phẩm ngay trước khi ghi dòng đơn hàng. Việc kiểm tra ở ứng dụng trên snapshot cũ không bảo đảm tham chiếu vẫn đúng lúc commit. **Foreign key, giao dịch và cơ chế phối hợp ở CSDL** mới bảo vệ tính toàn vẹn tại thời điểm ghi.

Với hệ phân tán, khóa ngoại xuyên dịch vụ thường không có cơ chế CSDL chung. Cần định nghĩa **ai sở hữu quan hệ**, xử lý sự kiện xóa/đổi và khả năng đọc bản chiếu trễ. Không coi kiểm tra bằng một HTTP GET trước khi ghi là giao dịch nguyên tử giữa hai dịch vụ.

## 10. ID ổn định và thay đổi theo thời gian

**Đổi tên không đổi danh tính.** Nếu sách P-10 đổi tên hiển thị từ “Sách A” sang “Sách A — tái bản”, đơn hàng vẫn tham chiếu P-10. Nếu khách C-01 đổi email, đơn vẫn thuộc C-01.

**Đổi mã nghiệp vụ có thể khác đổi ID.** Nếu SKU là mã mà nhà vận hành có thể sửa, nên tách `productId` ổn định khỏi `sku` có thể thay đổi:

~~~typescript
type CatalogProduct = Readonly<{
  productId: string; // ID nội bộ ổn định
  sku: string;       // mã nghiệp vụ có thể thay đổi theo quy tắc
  name: string;
}>;
~~~

**Gộp hai thực thể:** Nếu phát hiện hai hồ sơ khách hàng thực chất thuộc cùng một người, không nên tùy tiện xóa một ID và để lại tham chiếu mồ côi. Phải có chính sách gộp, ánh xạ `oldId -> canonicalId`, cập nhật tham chiếu trong phạm vi cho phép và lưu lịch sử/audit khi cần.

**Tách thực thể:** Một bản ghi ban đầu đại diện cho hai thực thể khác nhau không thể chỉ “đổi ID”. Cần quyết định tham chiếu cũ thuộc đối tượng nào, có giữ bản ghi lịch sử chung hay cần bước rà soát.

**Xóa:** Khi dữ liệu bị xóa, tham chiếu cần có hành vi rõ ràng: từ chối xóa, xóa dây chuyền có kiểm soát, đặt tham chiếu `null` nếu hợp đồng cho phép, hoặc dùng *tombstone* để ghi dấu thực thể không còn hoạt động. Soft delete không tự giải quyết yêu cầu xóa dữ liệu nhạy cảm; phải tuân theo chính sách dữ liệu của hệ thống.

## 11. Tham chiếu trong API, sự kiện và cache

Một API có thể trả về các ID chuẩn:

~~~json
{
  "orderId": "O-100",
  "customerId": "C-01",
  "lines": [
    { "productId": "P-10", "quantity": 2 },
    { "productId": "P-20", "quantity": 3 }
  ]
}
~~~

Để giảm số lần tải dữ liệu, API cũng có thể trả một projection đã nối:

~~~json
{
  "orderId": "O-100",
  "customer": { "id": "C-01", "displayName": "An" },
  "lines": [
    { "productId": "P-10", "productName": "Sách A", "quantity": 2 },
    { "productId": "P-20", "productName": "Bút B", "quantity": 3 }
  ]
}
~~~

Projection là **dữ liệu suy diễn** để đọc thuận tiện; không nhất thiết là nguồn có thẩm quyền để cập nhật khách hàng và sản phẩm. Nếu bản đọc đến từ cache hoặc sự kiện bất đồng bộ, tên sản phẩm có thể trễ so với nguồn chuẩn. Bên nhận không được tự sửa sản phẩm thông qua projection mà không qua nơi sở hữu cập nhật.

Đối với sự kiện trên message queue, cần bảo đảm:

1. Sự kiện nói rõ **ID thực thể**, loại thay đổi, phiên bản/số thứ tự nếu cần và ngữ nghĩa thời điểm.
2. Consumer có chính sách khi tham chiếu đích chưa tới, bị xóa hoặc chưa đồng bộ.
3. Việc gửi lại cùng sự kiện không tạo ra quan hệ hoặc bản ghi trùng ngoài ý muốn.
4. Có khả năng nâng cấp schema mà không đổi nghĩa ID một cách âm thầm.

## 12. Bố trí bộ nhớ và tính cục bộ: ID khác chỉ mục vật lý

DOP còn tập trung vào **bố trí bộ nhớ, xử lý theo lô, tính cục bộ và SIMD**. Tham chiếu bằng chuỗi ID dễ hiểu và thuận lợi khi lưu/truyền, nhưng tra cứu bảng băm và truy cập nhiều object nằm rời rạc có thể đắt trong các vòng lặp hàng triệu lần.

Ở tầng xử lý hiệu năng cao, có thể duy trì **ánh xạ ID ổn định sang chỉ mục lưu trữ nội bộ**:

~~~text
Stable IDs:        [P-10, P-20, P-30]
ID -> row index:   P-10 -> 0, P-20 -> 1, P-30 -> 2

priceVnd:          [120000, 15000, 45000]
active:            [1,      1,     0]
~~~

Ở đây `P-10` là ID logic, còn chỉ mục `0` là vị trí trong bảng dữ liệu ở một thời điểm. Nếu nén/sắp xếp lại các mảng, bảng ánh xạ phải được cập nhật. **Không lưu chỉ mục này thành định danh vĩnh viễn trong API hoặc CSDL** trừ khi hợp đồng đặc biệt bảo đảm vị trí không đổi.

### Tham chiếu bằng chỉ mục trong bộ nhớ

Một pipeline có thể giải quyết khóa chuỗi **một lần** ở đầu bước xử lý, sau đó dùng chỉ mục số để quét các cột:

~~~typescript
type ProductColumns = Readonly<{
  idAtRow: readonly string[];
  priceVnd: Float64Array;
  active: Uint8Array;
  rowById: ReadonlyMap<string, number>;
}>;

function priceOf(
  columns: ProductColumns,
  productId: string
): number | undefined {
  const row = columns.rowById.get(productId);
  if (row === undefined) return undefined;
  if (columns.active[row] !== 1) return undefined;
  return columns.priceVnd[row];
}
~~~

Ví dụ giả định độ dài các cột bằng nhau, chỉ mục chỉ chứa các dòng hợp lệ và được đồng bộ khi sắp xếp/di chuyển. Trong thực tế, kiểm tra các bất biến này ở bước xây dựng hoặc cập nhật `ProductColumns`. `Float64Array` không thay thế kiểu số tiền chính xác khi giá trị vượt miền an toàn hoặc cần xử lý decimal.

**Structure of Arrays (SoA)** phù hợp khi phép xử lý chỉ cần một vài cột liên tiếp. Dữ liệu có thể được xử lý thành lô và tận dụng cache tốt hơn tùy workload. SIMD hữu ích cho phép toán số học đều đặn trên mảng, nhưng **tra ID qua bảng băm, join nhiều nguồn và nhánh điều kiện** không mặc nhiên vector hóa hiệu quả. Cần đo trước khi chọn cấu trúc tối ưu.

## 13. ECS: entity ID, slot và generation

Trong **Entity Component System (ECS)**, thực thể thường có ID hoặc *handle* được dùng để liên kết các component. Một hệ thống có thể lưu vị trí, vận tốc, sức khỏe thành các cột riêng, và các system xử lý những cột tương ứng.

Nếu entity E7 đang nằm ở slot số 5, rồi bị xóa, slot đó có thể được dùng lại cho thực thể khác. Một handle chỉ chứa `slot=5` có thể vô tình tham chiếu sang thực thể mới (**stale reference**). Một cách phổ biến là dùng **(slot, generation)**:

~~~text
Entity cũ: (slot=5, generation=12)
Xóa entity -> generation của slot tăng
Entity mới: (slot=5, generation=13)

Handle (5,12) không còn hợp lệ.
~~~

Ví dụ kiểm tra:

~~~typescript
type Handle = Readonly<{ slot: number; generation: number }>;

function isLive(
  handle: Handle,
  generations: Uint32Array,
  alive: Uint8Array
): boolean {
  const slot = handle.slot;
  return Number.isSafeInteger(slot) &&
    slot >= 0 &&
    slot < generations.length &&
    alive.length === generations.length &&
    alive[slot] === 1 &&
    generations[slot] === handle.generation;
}
~~~

Đây là **handle dùng trong runtime**, không nhất thiết là ID bền vững để lưu qua nhiều lần khởi động hoặc truyền giữa các dịch vụ. Hệ thực tế cần kiểm soát vòng đời, tái sử dụng slot, tràn số generation và tính nhất quán giữa các mảng. Khi cần lưu game hoặc đồng bộ mạng, thường cần thêm ánh xạ giữa **persistent entity ID** và **runtime handle**.

## 14. Chọn kiểu tham chiếu phù hợp

| Biểu diễn | Ưu điểm | Rủi ro / điều kiện sử dụng |
| --- | --- | --- |
| **ID ổn định** | Lưu, truyền và tham chiếu lâu dài; ít phụ thuộc vị trí bộ nhớ | Cần chỉ mục tra cứu, quy tắc duy nhất và xử lý đích không tồn tại. |
| **Object lồng nhau** | Đọc thuận tiện, truy cập trực tiếp dữ liệu liên quan | Dễ sao chép dữ liệu sai thời điểm; khó đồng bộ khi nhiều nơi sửa. |
| **Tham chiếu object/con trỏ** | Thuận tiện trong cùng tiến trình và khi vòng đời rõ | Không thể tuần tự hóa trực tiếp; có nguy cơ tham chiếu treo hoặc trạng thái chia sẻ khó kiểm soát. |
| **Chỉ mục số trong mảng** | Gọn, truy cập cột nhanh | Thường không ổn định khi chèn, xóa, nén hoặc sắp lại. |
| **Handle có generation** | Phát hiện nhiều tham chiếu slot cũ trong runtime | Cần quản lý vòng đời/generation; không thay thế ID nghiệp vụ. |
| **Khóa ghép** | Thể hiện trực tiếp phạm vi quan hệ | Phải chuẩn hóa mọi thành phần; có thể tốn chi phí tra cứu/lưu trữ. |

Khi nào **nên sao chép dữ liệu liên quan** thay vì chỉ giữ tham chiếu? Khi cần một **snapshot có ý nghĩa riêng**, chẳng hạn tên và giá sản phẩm đã hiển thị tại lúc mua. Hãy đặt tên rõ trường `unitPriceAtPurchase` để phân biệt với `currentPriceVnd`. Hai giá trị thuộc hai thời điểm và hai hợp đồng khác nhau, không có lý do phải luôn bằng nhau.

## 15. Bất biến và bài kiểm tra nên có

| Bất biến | Cách kiểm tra |
| --- | --- |
| ID không rỗng, đúng định dạng được công bố | Decoder/validator tại ranh giới nhập. |
| Khóa chính duy nhất trong phạm vi | Index unique hoặc primary key trong CSDL; kiểm tra trùng khi import. |
| Khóa ngoại có đích tồn tại | Foreign key tại commit; kiểm tra phù hợp cho dữ liệu ngoài CSDL. |
| Không tham chiếu sang sai tenant | Khóa có phạm vi rõ + kiểm tra authorization riêng. |
| Dòng quan hệ không trùng ngoài ý muốn | Unique theo `(orderId, productId)` hoặc ID dòng, tùy hợp đồng. |
| Xóa không để quan hệ mồ côi | Chính sách RESTRICT, CASCADE, tombstone hoặc quy trình bù trừ. |
| ID không bị tái sử dụng sai danh tính | Quy trình cấp phát và vòng đời nhất quán. |
| Chỉ mục bộ nhớ không trỏ sang dòng sai | Cập nhật ánh xạ khi nén/sắp xếp, kiểm tra generation nếu dùng handle. |

### Một vài tình huống thường bị bỏ sót

**Trùng ID khi import:** Hai bản ghi cùng `id` có thông tin khác nhau. Không được chỉ dùng `Map.set` rồi giữ bản ghi sau mà không báo lỗi, vì việc ghi đè làm mất chứng cứ về xung đột. Quy tắc xử lý phải tường minh: từ chối, gộp có kiểm tra hoặc phân biệt nguồn.

**Tham chiếu mồ côi:** Đơn O-100 chứa `productId="P-99"` nhưng không có sản phẩm P-99. Có thể đó là dữ liệu lỗi, dữ liệu chưa đồng bộ hoặc sản phẩm đã bị xóa. Hợp đồng quyết định từ chối, chờ đồng bộ hay hiển thị thông tin lịch sử; không tự đổi tham chiếu sang một sản phẩm “gần giống”.

**Hai request đồng thời:** Cả hai thấy một ID chưa tồn tại rồi cùng tạo bản ghi có ID đó. Kiểm tra ở ứng dụng chưa đủ; phải đặt ràng buộc duy nhất trong nguồn ghi có thẩm quyền.

**Dữ liệu đã chuẩn hóa nhưng mã hiển thị đổi:** Không nên cập nhật hàng loạt ID chỉ vì đổi nhãn tên, email hoặc SKU; hãy dùng ID ổn định và cập nhật thuộc tính hiển thị theo quy tắc.

## 16. Bài tập vận dụng

**Bài tập 1 — Chọn khóa.** Hệ thống trường học có học viên, khóa học và đăng ký học. Một học viên có thể đăng ký cùng khóa học nhiều lần ở các đợt học khác nhau. Có nên dùng `(studentId, courseId)` làm khóa duy nhất cho bảng đăng ký?

*Gợi ý:* Không đủ nếu mỗi lần đăng ký là một bản ghi nghiệp vụ riêng. Cần `enrollmentId` hoặc khóa ghép thêm `offeringId/termId`, tùy quy tắc đợt học.

**Bài tập 2 — Tìm tham chiếu sai.** Đơn O-102 chứa `customerId="C-03"` trong khi bảng khách hàng chỉ có C-01 và C-02. Điều gì cần xảy ra khi import và khi giao dịch được ghi vào CSDL?

*Gợi ý:* Import phải nêu lỗi `MISSING_REFERENCE` với vị trí `orders[O-102].customerId`. Nếu dùng khóa ngoại, CSDL phải từ chối ghi không thỏa ràng buộc, kể cả khi ứng dụng kiểm tra trước đó đã qua.

**Bài tập 3 — Sắp lại dữ liệu.** Một mảng sản phẩm bị sắp xếp theo giá. Tại sao các đơn hàng lưu `productIndex` có thể sai còn các đơn lưu `productId` vẫn liên kết đúng? Nếu cần hiệu năng, bạn sẽ kết hợp ID và chỉ mục nội bộ thế nào?

*Gợi ý:* Vị trí thay đổi khi sắp xếp. Dùng ID làm quan hệ chính, xây hoặc cập nhật ánh xạ `ID -> row index` sau khi dữ liệu đổi thứ tự.

**Bài tập 4 — ECS.** Một đối tượng bị xóa khỏi slot 5, rồi slot được cấp phát lại. Nếu hai handle lần lượt là `(5,12)` và `(5,13)`, handle nào phải được chấp nhận? Vì sao handle này chưa hẳn là ID phù hợp để lưu vào cơ sở dữ liệu?

*Gợi ý:* Chỉ handle khớp generation và slot còn sống mới được chấp nhận. Runtime handle phụ thuộc vòng đời, bố trí bộ nhớ và chiến lược tái sử dụng slot.

**Bài tập 5 — Nhiều tenant.** Hai tổ chức đều có `orderNumber=101`. Hãy thiết kế khóa duy nhất và tham chiếu khách hàng sao cho không thể gắn đơn của T1 vào khách của T2 chỉ vì cùng số ID cục bộ.

*Gợi ý:* Dùng khóa có phạm vi tenant và áp dụng ràng buộc tham chiếu tương ứng, đồng thời kiểm tra phân quyền trên từng yêu cầu.

## 17. Ghi nhớ

- **Định danh là danh tính logic; vị trí trong mảng, con trỏ hay chỉ mục là cách tổ chức lưu trữ.** Không đồng nhất hai tầng này.
- **Khóa phải có phạm vi và vòng đời rõ.** Khóa tự nhiên thuận tiện khi thật sự ổn định; khóa thay thế tránh ghép danh tính với thuộc tính nghiệp vụ dễ thay đổi.
- **Quan hệ nên được biểu diễn tường minh:** ID, khóa ghép, khóa ngoại hoặc một bản ghi liên kết có thuộc tính riêng.
- **Tham chiếu hợp lệ phải được bảo vệ ở nơi ghi có thẩm quyền.** Decoder, khóa ngoại, giao dịch và chính sách xóa có những nhiệm vụ khác nhau.
- **DOP cho phép tách mô hình logic khỏi bố trí vật lý:** dùng ID ổn định để lưu và truyền, chỉ mục/handle để xử lý theo lô, ECS và tối ưu cache khi cần, với cơ chế ánh xạ nhất quán.
- **Tối ưu khi có dữ liệu đo lường:** tra cứu theo ID, kích thước chỉ mục, locality và khả năng SIMD có chi phí khác nhau; chọn theo workload thật.

**Câu hỏi chốt:** Với mỗi tham chiếu trong hệ thống, bạn có xác định được **khóa đó duy nhất trong phạm vi nào, ai cấp và bảo vệ ID, điều gì xảy ra khi bản ghi đích thay đổi hoặc bị xóa, và tham chiếu còn đúng sau khi dữ liệu được sắp xếp lại** hay không?
