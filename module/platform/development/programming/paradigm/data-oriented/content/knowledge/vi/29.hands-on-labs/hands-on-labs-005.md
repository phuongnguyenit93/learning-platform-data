# Chuẩn hóa quan hệ khách hàng–đơn hàng và truy vấn bằng chỉ mục

## 1. Bối cảnh và kết quả mong đợi của bài thực hành

Trong lập trình lấy dữ liệu làm trung tâm (**Data Oriented Programming — DOP**), ta mô tả dữ liệu bằng những cấu trúc tường minh, giữ hợp đồng giữa các trường, hạn chế trạng thái biến đổi không được kiểm soát và tách dữ liệu khỏi các phép xử lý. Một ứng dụng thương mại là ví dụ phù hợp vì nó chứa một quan hệ rất phổ biến: **một khách hàng có thể có nhiều đơn hàng; mỗi đơn hàng thuộc đúng một khách hàng**.

Giả sử giao diện nhận một payload từ dịch vụ cũ:

~~~json
[
  {
    "id": "c-101",
    "name": "An",
    "email": "an@example.test",
    "orders": [
      {
        "id": "o-501",
        "placedAt": "2026-12-01T09:00:00.000Z",
        "amountCents": 120000,
        "status": "paid"
      },
      {
        "id": "o-502",
        "placedAt": "2026-12-03T11:30:00.000Z",
        "amountCents": 0,
        "status": "pending"
      }
    ]
  },
  {
    "id": "c-102",
    "name": "Bình",
    "email": null,
    "orders": [
      {
        "id": "o-503",
        "placedAt": "2026-12-02T08:00:00.000Z",
        "amountCents": 9900,
        "status": "cancelled"
      }
    ]
  },
  {
    "id": "c-103",
    "name": "Chi",
    "email": "chi@example.test",
    "orders": []
  }
]
~~~

Dạng lồng nhau này thuận tiện cho giao diện, nhưng nếu mọi nơi lưu cả khách hàng lẫn bản sao thông tin khách hàng trong từng đơn hàng, hệ thống dễ sinh **bản ghi trùng lặp, khó cập nhật nhất quán, thiếu chỉ mục và truy vấn chậm**. Ta cần một mô hình canonical và cách truy cập rõ ràng.

### Kết quả bạn sẽ xây dựng

Kết thúc lab, bạn sẽ có:

1. Mô hình `Customer` và `Order` độc lập, liên hệ bằng `customerId` thay vì object pointer lồng nhau.
2. Bộ **decoder/normalizer** nhận dữ liệu chưa tin cậy và từ chối trùng ID, sai kiểu, số tiền âm, ngày không hợp lệ.
3. Hai bảng tra cứu chính `customerById`, `orderById` và một chỉ mục thứ cấp `ordersByCustomerId`.
4. Các hàm query: tìm khách hàng/đơn hàng theo ID; liệt kê đơn hàng của một khách hàng; lấy trang theo thứ tự thời gian; tính tổng tiền đơn đã thanh toán.
5. Kiểm thử bằng fixture cố định, bao gồm khách hàng chưa có đơn, ID trùng, dữ liệu mồ côi, thứ tự và tính bất biến.
6. Thiết kế SQL tương ứng với `PRIMARY KEY`, `FOREIGN KEY` và composite index.
7. Một phương án đo hiệu năng đối chiếu **quét toàn bộ đơn hàng** với **tra theo chỉ mục** mà không làm khác công việc.

Đây là bài thực hành theo hướng **đúng hợp đồng dữ liệu trước, tối ưu theo mẫu truy cập sau**. Bài có mã TypeScript 5.x minh họa và SQL kiểu PostgreSQL; ví dụ chưa được biên dịch/thực thi trong bước tạo nội dung này.

## 2. Những kiến thức cần nắm trước khi bắt đầu

| Khái niệm | Ý nghĩa trong lab |
|---|---|
| **Thực thể (entity)** | Khách hàng và đơn hàng có danh tính riêng |
| **Khóa chính (primary key)** | `Customer.id` và `Order.id` duy nhất trong phạm vi mỗi bảng |
| **Khóa ngoại (foreign key)** | `Order.customerId` trỏ tới `Customer.id` có thật |
| **Quan hệ 1:N** | Một khách hàng sở hữu 0..N đơn hàng; mỗi đơn hàng thuộc 1 khách hàng |
| **Chuẩn hóa logic** | Tách sự thật về khách hàng khỏi sự thật về đơn hàng |
| **Chỉ mục chính** | Truy vấn nhanh theo ID thực thể |
| **Chỉ mục thứ cấp** | Tìm tất cả đơn hàng theo khóa tham chiếu `customerId` |
| **Snapshot** | Một phiên bản dữ liệu có thể đọc nhất quán |
| **Projection** | Tạo dữ liệu lồng nhau dành riêng cho UI khi cần |
| **Truy vấn có thứ tự** | Kết quả có quy tắc `ORDER BY` tường minh, không dựa thứ tự Map ngẫu nhiên |

### 2.1. Phân biệt chuẩn hóa dữ liệu và “tối ưu cột”

Trong bài này, **chuẩn hóa quan hệ** là phân chia sự thật thành các bản ghi độc lập với khóa và ràng buộc rõ ràng, ví dụ `Customer` và `Order`. Nó **không đồng nghĩa** với biến mọi object thành Structure of Arrays (SoA).

Sau khi chuẩn hóa, dữ liệu có thể được lưu bằng bảng SQL, `Map<ID, Record>`, mảng record, columnar storage hoặc ECS tùy workload. SoA là **bố trí vật lý**; quan hệ khóa ngoại là **hợp đồng logic**.

### 2.2. Đề bài nghiệp vụ và giả định rõ ràng

Lab dùng các quy tắc:

- `Customer.id` và `Order.id` là chuỗi ASCII không rỗng, ổn định. ID không được tự lowercase/trim khi đối chiếu; đầu vào sai định dạng bị từ chối.
- `Customer.name` phải là chuỗi có ít nhất một ký tự không phải khoảng trắng.
- `Customer.email` là chuỗi theo format đơn giản đã công bố hoặc `null`. Việc kiểm email đầy đủ/đã xác minh không nằm trong lab.
- Mỗi đơn hàng thuộc **đúng một** khách hàng. Khách hàng có thể chưa có đơn hàng.
- `amountCents` là số nguyên không âm, không dùng floating-point để biểu diễn tiền theo đơn vị nhỏ nhất.
- `status` thuộc ba giá trị `pending`, `paid`, `cancelled`.
- `placedAt` là chuỗi UTC ISO-8601 chuẩn hóa, có milliseconds và hậu tố `Z`, ví dụ `2026-12-01T09:00:00.000Z`.
- Nếu dữ liệu cùng ID xuất hiện hai lần hoặc một order tham chiếu customer không tồn tại, **từ chối** thay vì chọn bản ghi đầu/cuối tùy tiện.
- Tổng số tiền đã thanh toán trong lab là **tổng `amountCents` của những đơn `paid`**. Đây là mô hình bài học, chưa phải công thức doanh thu kế toán (thuế, hoàn tiền, điều chỉnh, giao dịch thanh toán có thể cần mô hình khác).

Trong ứng dụng thật, hãy thay các quy tắc minh họa bằng hợp đồng nghiệp vụ đã thống nhất. Không mặc định “đơn hàng cancelled phải bằng 0” nếu dữ liệu thực tế còn lưu giá trị ban đầu của đơn bị hủy.

## 3. Phân tích vấn đề của cấu trúc dữ liệu lồng nhau

### 3.1. Hình thức lưu trữ ban đầu

~~~text
customers[]
 |
 +-- Customer c-101
 |     name, email
 |     orders[]
 |       +-- Order o-501
 |       +-- Order o-502
 |
 +-- Customer c-102
 |     orders[]
 |       +-- Order o-503
 |
 +-- Customer c-103
       orders[] = []
~~~

Nếu API chỉ cần hiển thị từng khách hàng kèm danh sách đơn và payload không bị sửa, cách lồng nhau có thể hoàn toàn phù hợp làm **view/DTO**. Vấn đề xuất hiện khi dạng view bị coi là **nguồn sự thật để cập nhật và truy vấn mọi quan hệ**.

### 3.2. Bất thường cập nhật, thêm và xóa

Giả sử một bản ghi lịch sử đơn hàng sao chép `customerName` và `customerEmail` vào từng order:

| orderId | customerId | customerName | customerEmail | amountCents |
|---|---|---|---|---:|
| o-501 | c-101 | An | an@example.test | 120000 |
| o-502 | c-101 | An | an@example.test | 0 |
| o-503 | c-102 | Bình | null | 9900 |

Khi tên An đổi, hệ thống phải sửa **mọi row** chứa khách hàng đó. Nếu một row còn tên cũ, thông tin bị mâu thuẫn. Nếu xóa đơn duy nhất của một khách hàng trong thiết kế chỉ có bảng order kèm customer fields, thông tin khách hàng cũng có thể mất. Nếu chưa có đơn, một khách hàng mới khó được biểu diễn.

Đây là những dạng **update anomaly, delete anomaly và insert anomaly**. Chúng không tự động xảy ra với mọi object graph; chúng xảy ra khi dữ liệu lặp được lưu và sửa như các nguồn sự thật độc lập.

### 3.3. Phụ thuộc hàm trong mô hình

Nếu mỗi ID duy nhất:

\[
\text{customerId} \rightarrow
\{\text{name},\text{email}\}
\]

\[
\text{orderId} \rightarrow
\{\text{customerId},\text{placedAt},\text{amountCents},\text{status}\}
\]

Nghĩa là tên/email phụ thuộc vào **khóa khách hàng**, còn các trường order phụ thuộc vào **khóa đơn hàng**. Gộp cả hai loại sự thật vào một row order làm lặp lại thuộc tính của khách hàng.

### 3.4. Kết quả chuẩn hóa cần hướng tới

~~~text
Customers (authoritative)
  c-101 -> { name: An, email: an@example.test }
  c-102 -> { name: Bình, email: null }
  c-103 -> { name: Chi, email: chi@example.test }

Orders (authoritative)
  o-501 -> { customerId: c-101, placedAt, amountCents, status }
  o-502 -> { customerId: c-101, placedAt, amountCents, status }
  o-503 -> { customerId: c-102, placedAt, amountCents, status }

Secondary index (derived)
  c-101 -> [o-502, o-501]
  c-102 -> [o-503]
  c-103 -> []
~~~

Trong đó danh sách ID thứ cấp được sắp theo `placedAt DESC, id DESC`. Đây là chỉ mục **dẫn xuất**, có thể xây lại từ bảng Orders; không phải nguồn sự thật thứ ba.

## 4. Mô hình dữ liệu trước và sau khi chuẩn hóa

### 4.1. Input DTO lồng nhau

~~~typescript
type OrderStatus = "pending" | "paid" | "cancelled";

type LegacyOrder = Readonly<{
  id: string;
  placedAt: string;
  amountCents: number;
  status: OrderStatus;
}>;

type LegacyCustomer = Readonly<{
  id: string;
  name: string;
  email: string | null;
  orders: readonly LegacyOrder[];
}>;
~~~

Ví dụ này chỉ dùng type để **mô tả**, không coi cast sang `LegacyCustomer[]` là validation runtime. Dữ liệu nhận từ JSON/network phải được xử lý từ kiểu `unknown`.

### 4.2. Canonical entities

~~~typescript
type Customer = Readonly<{
  id: string;
  name: string;
  email: string | null;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  placedAt: string;
  amountCents: number;
  status: OrderStatus;
}>;
~~~

Khác biệt cốt lõi: `Order` **không chứa object Customer** và không sao chép `name/email`. Nó chỉ chứa khóa ngoại `customerId`. Hai loại thực thể có thể được cập nhật/phiên bản hóa có kiểm soát mà không phải sửa hàng loạt bản sao khách hàng.

### 4.3. Biểu đồ quan hệ

~~~text
+------------------------+         +-------------------------+
| Customer               | 1     N | Order                   |
|------------------------|<--------|-------------------------|
| PK id                  |         | PK id                   |
| name                   |         | FK customerId           |
| email nullable         |         | placedAt                |
|                        |         | amountCents             |
|                        |         | status                  |
+------------------------+         +-------------------------+

Customer c-103 vẫn tồn tại khi không có Order nào.
Mỗi Order bắt buộc tham chiếu một Customer hợp lệ.
~~~

### 4.4. Các bất biến phải bảo vệ

| Mã bất biến | Nội dung | Phải kiểm ở đâu |
|---|---|---|
| I1 | Customer IDs duy nhất | Decoder và PK database |
| I2 | Order IDs duy nhất toàn bộ bảng | Decoder và PK |
| I3 | Mọi `Order.customerId` tồn tại | Normalize/transaction và FK |
| I4 | `amountCents` nguyên không âm | Decoder và CHECK |
| I5 | `status` đúng enum | Decoder và CHECK/type |
| I6 | `placedAt` chuẩn UTC | Decoder và kiểu timestamp |
| I7 | Index không chứa ID order không tồn tại | Chỉ mục do canonical builder tạo |
| I8 | Mỗi order trong index xuất hiện đúng một lần | Chỉ mục được dựng theo order PK |
| I9 | Các query cùng snapshot cho cùng kết quả | Ownership/version |
| I10 | Khách hàng không có đơn trả `[]`, ID khách hàng lạ trả “not found” | Contract API |

**Thiết kế test trước khi tối ưu:** mọi bước chuẩn hóa hoặc xây index phải giữ các invariant trên. Một query nhanh hơn nhưng lẫn đơn của hai khách hàng là lỗi nghiêm trọng hơn mọi chênh lệch latency.

## 5. Thiết kế khóa và giá trị thiếu

### 5.1. Khóa định danh phải có nghĩa ổn định

`id` không phải vị trí của phần tử trong array. Xóa phần tử đầu làm các index số học thay đổi; nếu dùng array index làm ID bên ngoài, mọi tham chiếu có thể bị trỏ sai.

Không dùng:

~~~typescript
// Sai khi vị trí array bị coi là danh tính lâu dài.
const externalOrderId = orders.findIndex(o => o.id === "o-502");
~~~

Thay vào đó, giữ `Order.id` ổn định, còn vị trí lưu trữ chỉ là chi tiết triển khai. Có thể dùng mapping `id -> rowIndex` nếu cần lưu dữ liệu thành SoA, nhưng phải cập nhật mapping nhất quán khi reorder/delete.

### 5.2. Phân biệt ba tình huống

| Tình huống | Diễn giải |
|---|---|
| `Customer c-103` tồn tại, không có orders | Kết quả truy vấn là danh sách rỗng |
| ID `c-999` không tồn tại | Not found, không nên giả vờ như khách có 0 đơn |
| Field `orders` thiếu hoặc `null` trong payload yêu cầu mảng | Lỗi schema, không tự chuyển thành danh sách rỗng |

Trong một số API, ID khách hàng không tồn tại cũng có thể trả `[]` để không tiết lộ sự tồn tại của tài khoản. Đó là **chính sách bảo mật/API riêng**; ở lab này ta cố ý dùng kết quả phân biệt để học rõ ngữ nghĩa dữ liệu.

### 5.3. Không nhầm `null` và chuỗi rỗng

`email: null` nghĩa là không có email đã lưu theo schema của bài. `email: ""` là một chuỗi nhưng không phải một địa chỉ email hợp lệ theo quy tắc minh họa; decoder sẽ từ chối. Hai trạng thái này không nên bị gộp bằng truthiness hoặc toán tử mặc định một cách vô ý.

### 5.4. Không dùng số thực cho tiền trong ví dụ

`amountCents = 120000` là số lượng đơn vị nhỏ nhất, không phải 1.200,00 theo format hiển thị. Tính tổng số tiền bằng `bigint` trong ví dụ TypeScript để tránh mất chính xác khi nhiều khoản cộng vượt giới hạn safe integer của `number`.

JSON không serialize `bigint` trực tiếp; API có thể gửi chuỗi decimal hoặc một type tiền có đặc tả tường minh. **Không trộn cent với đơn vị tiền chính** khi tính aggregate.

## 6. Bước 1 — Viết decoder để khóa hợp đồng tại ranh giới

Trước khi xây chỉ mục, ta phải chắc rằng đầu vào có thể biểu diễn được bằng mô hình canonical. Nếu lặng lẽ cho `amountCents: "120000"` thành số, cho `orders: null` thành mảng rỗng, hoặc ghi đè order ID trùng, một index “nhanh” có thể trả kết quả sai mà không báo lỗi.

Các đoạn TypeScript mục 4, 6, 7, 8 và 9 được viết để **ghép theo thứ tự vào cùng một tệp `customerOrderLab.ts`**. Phần `LegacyOrder`, `LegacyCustomer`, `Customer`, `Order` và `OrderStatus` ở mục 4 là các type dùng lại trong phần mã tiếp theo.

### 6.1. Định nghĩa lỗi có mã và đường dẫn

~~~typescript
class ContractError extends Error {
  constructor(
    public readonly code: string,
    public readonly path: string
  ) {
    super(code + " at " + path);
    this.name = "ContractError";
  }
}

function fail(code: string, path: string): never {
  throw new ContractError(code, path);
}

const MAX_CUSTOMERS = 100_000;
const MAX_ORDERS_TOTAL = 1_000_000;
const MAX_ORDERS_PER_CUSTOMER = 100_000;
const MAX_AMOUNT_CENTS = 1_000_000_000_000;

const CUSTOMER_KEYS = ["id", "name", "email", "orders"];
const ORDER_KEYS = ["id", "placedAt", "amountCents", "status"];
~~~

Giới hạn kích thước mang tính **hợp đồng minh họa**. Một production API có thể áp các giới hạn thấp hơn theo request, đồng thời chặn HTTP body size và JSON nesting depth **trước** khi giữ toàn bộ payload trong RAM.

### 6.2. Chỉ chấp nhận record thường, field đủ và không có field lạ

~~~typescript
function requireRecord(
  value: unknown, path: string
): Record<string, unknown> {
  if (typeof value !== "object" ||
      value === null || Array.isArray(value)) {
    return fail("EXPECTED_OBJECT", path);
  }
  const prototype = Object.getPrototypeOf(value);
  if (prototype !== Object.prototype && prototype !== null) {
    return fail("EXPECTED_PLAIN_OBJECT", path);
  }
  return value as Record<string, unknown>;
}

function hasOwn(value: object, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(value, key);
}

function requireExactKeys(
  value: Record<string, unknown>,
  keys: readonly string[],
  path: string
): void {
  for (const key of keys) {
    if (!hasOwn(value, key)) {
      fail("MISSING_FIELD", path + "." + key);
    }
  }
  for (const key of Object.keys(value)) {
    if (!keys.includes(key)) {
      fail("UNKNOWN_FIELD", path + "." + key);
    }
  }
}
~~~

Ví dụ dùng **schema strict**: field lạ bị từ chối. Ở một API mở rộng có versioning, bạn có thể chấp nhận unknown fields theo chính sách tương thích; điều đó cần được xác định và kiểm thử rõ ràng, không phải đặc tính ngầm của `JSON.parse`.

### 6.3. Kiểu ID, tên, email, ngày và tiền

~~~typescript
function requireId(value: unknown, path: string): string {
  if (typeof value !== "string" ||
      !/^[a-z][a-z0-9-]{1,63}$/.test(value)) {
    return fail("INVALID_ID", path);
  }
  return value;
}

function requireName(value: unknown, path: string): string {
  if (typeof value !== "string" ||
      value.trim().length === 0 ||
      value.length > 100) {
    return fail("INVALID_NAME", path);
  }
  // Chỉ validate, không tự sửa danh tính hoặc tên hiển thị.
  return value;
}

function requireEmail(value: unknown, path: string): string | null {
  if (value === null) return null;
  if (typeof value !== "string" ||
      value.length > 254 ||
      !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value)) {
    return fail("INVALID_EMAIL", path);
  }
  return value;
}

function requireAmount(value: unknown, path: string): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      Object.is(value, -0) ||
      value < 0 || value > MAX_AMOUNT_CENTS) {
    return fail("INVALID_AMOUNT", path);
  }
  return value;
}

function requirePlacedAt(value: unknown, path: string): string {
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    return fail("INVALID_TIMESTAMP", path);
  }
  const milliseconds = Date.parse(value);
  if (!Number.isFinite(milliseconds) ||
      new Date(milliseconds).toISOString() !== value) {
    return fail("INVALID_TIMESTAMP", path);
  }
  return value;
}

function requireStatus(value: unknown, path: string): OrderStatus {
  if (value !== "pending" &&
      value !== "paid" &&
      value !== "cancelled") {
    return fail("INVALID_STATUS", path);
  }
  return value;
}
~~~

Trong ví dụ:

- ID dùng **ASCII chữ thường và dấu gạch nối**, dài từ 2 đến 64 ký tự. Đây là lựa chọn cho lab, không phải quy tắc chung về ID thương mại.
- `name` dùng giới hạn 100 **UTF-16 code units**, không tuyên bố đó là 100 graphemes hay 100 byte UTF-8.
- Regex email chỉ minh họa format rất đơn giản; **không xác thực đầy đủ RFC, không chứng minh hộp thư tồn tại**, và không thay chính sách xác minh địa chỉ email của sản phẩm.
- Timestamp được đối chiếu round-trip với `Date.toISOString()` để tránh những dạng ngày không canonical hoặc được runtime normalize ngầm.
- `amountCents: 0` hợp lệ nhưng `"0"`, `null`, `NaN`, số thập phân và số âm bị từ chối.

### 6.4. Vì sao chưa dùng class có getter phức tạp?

Mã mục 6 hướng đến **các object thu được từ JSON.parse**, không phải một sandbox phòng chống mọi JavaScript Proxy, getter có side effect hoặc object bị sửa đồng thời. Nếu API công khai nhận `unknown` từ JavaScript code không đáng tin, cần cân nhắc thêm chính sách snapshot/copy, từ chối accessor descriptors, giới hạn tài nguyên và các cách xử lý side effects.

Trong môi trường server, lớp HTTP/parser vẫn phải chặn body quá lớn, duplicate JSON object keys nếu giao thức yêu cầu, và các rủi ro của parser trước khi gọi normalizer. `JSON.parse` thông thường không giữ lại thông tin key trùng đã bị ghi đè.

## 7. Bước 2 — Định nghĩa chỉ mục và API truy vấn canonical

Ta cần hai bảng khóa chính và một chỉ mục theo khách hàng. Tuy nhiên, **không nên trả `Map` mutable ra bên ngoài** rồi tin rằng TypeScript `ReadonlyMap` tự bảo vệ runtime.

### 7.1. Định nghĩa kết quả truy vấn

~~~typescript
type OrderCursor = Readonly<{
  snapshotVersion: number;
  placedAt: string;
  id: string;
}>;

type OrderPage = Readonly<{
  items: readonly Order[];
  nextCursor: OrderCursor | null;
}>;

type CustomerOrderQueries = Readonly<{
  snapshotVersion: number;
  customerCount: number;
  orderCount: number;
  getCustomer: (id: string) => Customer | undefined;
  getOrder: (id: string) => Order | undefined;
  listOrders: (customerId: string) =>
    readonly Order[] | undefined;
  paidTotalCents: (customerId: string) =>
    bigint | undefined;
  pageOrders: (
    customerId: string,
    limit: number,
    after?: OrderCursor
  ) => OrderPage | undefined;
}>;
~~~

Hai lựa chọn có ý nghĩa:

- `listOrders("c-103")` trả mảng rỗng, còn `listOrders("c-999")` trả `undefined`.
- `paidTotalCents` trả `bigint` vì tổng của nhiều giá trị `amountCents` có thể vượt miền số nguyên an toàn của JavaScript `number`. Caller chuyển sang chuỗi decimal khi xuất JSON.

### 7.2. Thứ tự truy vấn phải xác định

Đơn hàng được sắp theo:

~~~sql
ORDER BY placed_at DESC, id DESC
~~~

`placedAt` có cùng định dạng UTC chuẩn nên so sánh chuỗi lexicographic đồng nghĩa thứ tự thời gian trong phạm vi đó. `Order.id` làm khóa phụ khi hai đơn có timestamp giống nhau, tránh trang bị thứ tự không ổn định.

~~~typescript
function compareOrderDesc(
  a: Pick<Order, "placedAt" | "id">,
  b: Pick<Order, "placedAt" | "id">
): number {
  if (a.placedAt !== b.placedAt) {
    return a.placedAt > b.placedAt ? -1 : 1;
  }
  if (a.id === b.id) return 0;
  return a.id > b.id ? -1 : 1;
}
~~~

Chỉ mục `ordersByCustomerId` trong code sắp mỗi nhóm theo comparator này một lần. Đọc thứ tự dựa trên comparator thay vì dựa vào thứ tự insertion của `Map` hoặc giả định ID tăng theo thời gian.

## 8. Bước 3 — Chuẩn hóa dữ liệu và xây chỉ mục một lần

Quy trình:

~~~text
Input unknown / JSON array
        |
        v
Validate root array, record shape, scalar fields
        |
        v
Customers: Map<customerId, Customer>
Orders:    Map<orderId, Order>
        |
        v
For each order:
  derive customerId from its parent Customer
  verify unique order ID
  append to group of this customer
        |
        v
Sort each group's orders by (placedAt DESC, id DESC)
        |
        v
Freeze canonical records, lists, query facade
        |
        v
Publish one consistent snapshot
~~~

### 8.1. Bộ chuẩn hóa chính

~~~typescript
function normalizeLegacy(
  input: unknown,
  snapshotVersion = 1
): CustomerOrderQueries {
  if (!Number.isSafeInteger(snapshotVersion) ||
      snapshotVersion < 1) {
    return fail("INVALID_VERSION", "snapshotVersion");
  }
  if (!Array.isArray(input) || input.length > MAX_CUSTOMERS) {
    return fail("INVALID_CUSTOMERS", "root");
  }

  const customerById = new Map<string, Customer>();
  const orderById = new Map<string, Order>();
  const grouped = new Map<string, Order[]>();

  for (let i = 0; i < input.length; i++) {
    const path = "root[" + i + "]";
    const rawCustomer = requireRecord(input[i], path);
    requireExactKeys(rawCustomer, CUSTOMER_KEYS, path);

    const customer: Customer = Object.freeze({
      id: requireId(rawCustomer.id, path + ".id"),
      name: requireName(rawCustomer.name, path + ".name"),
      email: requireEmail(rawCustomer.email, path + ".email")
    });

    if (customerById.has(customer.id)) {
      return fail("DUPLICATE_CUSTOMER_ID", path + ".id");
    }
    customerById.set(customer.id, customer);

    const rawOrders = rawCustomer.orders;
    if (!Array.isArray(rawOrders) ||
        rawOrders.length > MAX_ORDERS_PER_CUSTOMER) {
      return fail("INVALID_ORDERS", path + ".orders");
    }

    const thisCustomersOrders: Order[] = [];
    grouped.set(customer.id, thisCustomersOrders);
    for (let j = 0; j < rawOrders.length; j++) {
      const opath = path + ".orders[" + j + "]";
      const rawOrder = requireRecord(rawOrders[j], opath);
      requireExactKeys(rawOrder, ORDER_KEYS, opath);

      const order: Order = Object.freeze({
        id: requireId(rawOrder.id, opath + ".id"),
        customerId: customer.id,
        placedAt: requirePlacedAt(
          rawOrder.placedAt, opath + ".placedAt"
        ),
        amountCents: requireAmount(
          rawOrder.amountCents, opath + ".amountCents"
        ),
        status: requireStatus(rawOrder.status, opath + ".status")
      });

      if (orderById.has(order.id)) {
        return fail("DUPLICATE_ORDER_ID", opath + ".id");
      }
      if (orderById.size >= MAX_ORDERS_TOTAL) {
        return fail("TOO_MANY_ORDERS", opath);
      }
      orderById.set(order.id, order);
      thisCustomersOrders.push(order);
    }
  }

  // Không sửa mảng input; đây chỉ là các mảng mới thuộc builder.
  const ordersByCustomerId =
    new Map<string, readonly Order[]>();
  for (const [customerId, orders] of grouped) {
    orders.sort(compareOrderDesc);
    ordersByCustomerId.set(
      customerId, Object.freeze(orders.slice())
    );
  }

  // Trả query facade, không trả Map nội bộ ra caller.
  return makeQueryFacade(
    snapshotVersion, customerById, orderById,
    ordersByCustomerId
  );
}
~~~

Chính quan hệ **cha–con trong payload lồng nhau** bảo đảm builder có thể gán `order.customerId` từ `customer.id` đã được validate. Khi import dữ liệu dạng bảng Orders độc lập, phải **kiểm khóa ngoại** vì input lúc đó có thể chứa `customerId` không tồn tại; sẽ có bài tập và ví dụ kiểm riêng ở phần sau.

### 8.2. Đặc điểm về quyền sở hữu

- `customerById` và `orderById` chỉ được xây trong hàm, không được lộ qua public API.
- Mỗi `Customer` và `Order` là object mới từ các scalar đã validate và được `Object.freeze`.
- Nhóm orders được tạo mới, sắp xếp rồi freeze trước khi publish.
- Không giữ tham chiếu tới `orders[]` mutable của input.
- `makeQueryFacade` tạo các closure chỉ đọc, không cung cấp method cập nhật map.

Đó là cách dựng một **snapshot đọc-only tại ranh giới API này**, không phải chứng minh mọi JavaScript object bên ngoài đều bất biến sâu. Trong các môi trường worker/shared memory hoặc khi có yêu cầu bảo mật chống code độc hại cùng process, cần mô hình ownership/isolation và runtime controls riêng.

## 9. Bước 4 — Triển khai query facade, aggregate và phân trang

### 9.1. Kiểm cursor từ một request không tin cậy

Một cursor dùng để lấy trang tiếp theo phải thuộc **đúng snapshot** và **đúng khách hàng**. Đừng nhận bất kỳ `placedAt` nào rồi lọc đơn hàng của khách theo giá trị đó mà không kiểm.

~~~typescript
function requireCursor(
  value: unknown,
  snapshotVersion: number,
  customerId: string,
  orderById: ReadonlyMap<string, Order>
): OrderCursor {
  const raw = requireRecord(value, "cursor");
  requireExactKeys(
    raw, ["snapshotVersion", "placedAt", "id"], "cursor"
  );
  if (raw.snapshotVersion !== snapshotVersion) {
    return fail("STALE_CURSOR", "cursor.snapshotVersion");
  }
  const id = requireId(raw.id, "cursor.id");
  const placedAt = requirePlacedAt(
    raw.placedAt, "cursor.placedAt"
  );
  const anchor = orderById.get(id);
  if (anchor === undefined ||
      anchor.customerId !== customerId ||
      anchor.placedAt !== placedAt) {
    return fail("INVALID_CURSOR", "cursor");
  }
  return Object.freeze({ snapshotVersion, placedAt, id });
}
~~~

`snapshotVersion` trong lab là version logic của snapshot tại thời điểm xây. Nó giúp phát hiện **cursor từ một snapshot khác** nếu ứng dụng thực sự tăng version khi dữ liệu đổi. Với API HTTP, version có thể cần được gắn vào token, ký xác thực hoặc tra server-side; một object do client tự viết không đủ bảo đảm phân quyền. **Luôn xác thực khách hàng/tenant và quyền truy cập ở tầng ứng dụng**, không coi cursor hợp lệ là authorization.

### 9.2. Query theo khóa chính và theo chỉ mục thứ cấp

~~~typescript
function makeQueryFacade(
  snapshotVersion: number,
  customerById: ReadonlyMap<string, Customer>,
  orderById: ReadonlyMap<string, Order>,
  ordersByCustomerId: ReadonlyMap<string, readonly Order[]>
): CustomerOrderQueries {
  const facade: CustomerOrderQueries = {
    snapshotVersion,
    customerCount: customerById.size,
    orderCount: orderById.size,

    getCustomer: id => customerById.get(id),
    getOrder: id => orderById.get(id),
    listOrders: customerId => ordersByCustomerId.get(customerId),

    paidTotalCents: customerId => {
      const rows = ordersByCustomerId.get(customerId);
      if (rows === undefined) return undefined;
      let total = 0n;
      for (const row of rows) {
        if (row.status === "paid") {
          total += BigInt(row.amountCents);
        }
      }
      return total;
    },

    pageOrders: (customerId, limit, after) => {
      const rows = ordersByCustomerId.get(customerId);
      if (rows === undefined) return undefined;
      if (!Number.isSafeInteger(limit) ||
          limit < 1 || limit > 100) {
        return fail("INVALID_PAGE_SIZE", "limit");
      }

      let start = 0;
      if (after !== undefined) {
        const cursor = requireCursor(
          after, snapshotVersion, customerId, orderById
        );

        // Các rows đã sort DESC. Tìm vị trí đầu tiên
        // nằm SAU cursor theo cùng comparator.
        let low = 0;
        let high = rows.length;
        while (low < high) {
          const mid = low + Math.floor((high - low) / 2);
          if (compareOrderDesc(rows[mid], cursor) <= 0) {
            low = mid + 1;
          } else {
            high = mid;
          }
        }
        start = low;
      }

      const items = Object.freeze(
        rows.slice(start, start + limit)
      );
      const hasMore = start + items.length < rows.length;
      const nextCursor = hasMore
        ? Object.freeze({
            snapshotVersion,
            placedAt: items[items.length - 1].placedAt,
            id: items[items.length - 1].id
          })
        : null;

      return Object.freeze({ items, nextCursor });
    }
  };
  return Object.freeze(facade);
}
~~~

### 9.3. Độ phức tạp của các thao tác

| Thao tác | Cách thực hiện | Chi phí kỳ vọng/ước lượng |
|---|---|---|
| `getCustomer(id)` | `Map.get` | O(1) trung bình |
| `getOrder(id)` | `Map.get` | O(1) trung bình |
| `listOrders(customerId)` | Lấy nhóm đã dựng sẵn | O(1) trung bình để lấy tham chiếu, O(K) để xuất/duyệt K kết quả |
| `paidTotalCents(customerId)` | Duyệt K đơn thuộc một khách | O(K), không quét toàn bộ M đơn |
| `pageOrders(id,limit,after)` | Map + binary search cursor + slice | O(log K + pageSize), sau khi index đã sort |
| Xây hai Maps | Mỗi khách/đơn đi qua một lần | O(C + M) trung bình |
| Sort nhóm trong index | Sort theo từng khách | Tổng O(Σ Kc log Kc), giới hạn bởi O(M log M) |
| Bộ nhớ index | Mảng tham chiếu theo từng nhóm | O(C + M) ngoài hai Maps |

Ở đây C là số khách hàng, M là tổng số đơn, K là số đơn của khách đang tra. Chi phí `Object.freeze`, tạo objects, Map allocations, GC và nhiều tầng cache không nằm trong ký hiệu Big-O. Một lần gọi `listOrders` không copy mảng: nó trả **mảng đã được freeze** thuộc snapshot, để tránh cấp phát lại mỗi lần query.

### 9.4. Vì sao phân trang cần tie-breaker?

Giả sử:

~~~text
Order o-901: 2026-12-03T11:30:00.000Z
Order o-902: 2026-12-03T11:30:00.000Z
Order o-903: 2026-12-02T08:00:00.000Z
~~~

Nếu chỉ phân trang theo `placedAt`, hai đơn cùng timestamp có thể bị lặp hoặc bị bỏ khi query trang sau. `(placedAt DESC, id DESC)` tạo thứ tự **toàn phần** vì `Order.id` duy nhất.

Trong lab, cursor tham chiếu một order hiện có trong snapshot. Với hệ thống live có xóa/sửa order giữa các lần phân trang, cần định nghĩa cursor expiration/snapshot retention hoặc semantics “trang mới nhất theo keyset”, không tuyên bố tự động có snapshot isolation chỉ vì dùng cursor.

### 9.5. Tại sao tổng tiền không được cache ngay từ đầu?

`paidTotalCents` duyệt các orders đã được index theo khách. Với workload hỏi tổng liên tục, có thể duy trì **materialized aggregate** `paidTotalByCustomerId`, tăng tốc đọc gần O(1). Nhưng aggregate đó là **dữ liệu dẫn xuất phải được cập nhật nhất quán** khi order đổi status, amount, customer hoặc bị xóa.

Trong bài lab cơ bản, ta ưu tiên đúng và đơn giản: chỉ mục `ordersByCustomerId` đã giảm quét toàn bộ M đơn xuống K đơn. Chỉ thêm aggregate index sau khi đo cho thấy việc tính lại thật sự là bottleneck và có thiết kế cập nhật/transaction phù hợp.

## 10. Bước 5 — Fixture, truy vấn mẫu và output kỳ vọng

### 10.1. Dữ liệu thử có khách hàng không có đơn

~~~typescript
function sampleLegacy(): LegacyCustomer[] {
  return [
    {
      id: "c-101",
      name: "An",
      email: "an@example.test",
      orders: [
        {
          id: "o-501",
          placedAt: "2026-12-01T09:00:00.000Z",
          amountCents: 120000,
          status: "paid"
        },
        {
          id: "o-502",
          placedAt: "2026-12-03T11:30:00.000Z",
          amountCents: 0,
          status: "pending"
        }
      ]
    },
    {
      id: "c-102",
      name: "Bình",
      email: null,
      orders: [
        {
          id: "o-503",
          placedAt: "2026-12-02T08:00:00.000Z",
          amountCents: 9900,
          status: "cancelled"
        }
      ]
    },
    {
      id: "c-103",
      name: "Chi",
      email: "chi@example.test",
      orders: []
    }
  ];
}

function check(ok: boolean, label: string): void {
  if (!ok) throw new Error("ASSERT_FAILED: " + label);
}

const store = normalizeLegacy(sampleLegacy(), 7);
check(store.snapshotVersion === 7, "version");
check(store.customerCount === 3, "customerCount");
check(store.orderCount === 3, "orderCount");
check(store.getCustomer("c-101")?.name === "An", "customer");
check(store.getOrder("o-503")?.customerId === "c-102", "foreign key");

const c101Orders = store.listOrders("c-101");
check(
  c101Orders?.map(o => o.id).join(",") === "o-502,o-501",
  "sorted list"
);
check(store.listOrders("c-103")?.length === 0, "empty orders");
check(store.listOrders("c-999") === undefined, "unknown customer");
check(store.paidTotalCents("c-101") === 120000n, "paid total");
check(store.paidTotalCents("c-102") === 0n, "cancelled not paid");
check(store.paidTotalCents("c-103") === 0n, "no orders");

const firstPage = store.pageOrders("c-101", 1);
check(firstPage?.items[0].id === "o-502", "page 1");
check(
  firstPage !== undefined && firstPage.nextCursor !== null,
  "next cursor"
);
const secondPage = store.pageOrders(
  "c-101", 1, firstPage?.nextCursor ?? undefined
);
check(secondPage?.items[0].id === "o-501", "page 2");
check(secondPage?.nextCursor === null, "last page");

console.log("PASS: normalization, index, totals, paging");
~~~

### 10.2. Kết quả logic cần đúng

~~~text
customerCount = 3
orderCount    = 3
orders(c-101) = [o-502, o-501]
orders(c-102) = [o-503]
orders(c-103) = []
orders(c-999) = NOT_FOUND
paidTotal(c-101) = 120000 cents
paidTotal(c-102) = 0 cents
page(c-101, 1): o-502 -> next cursor -> o-501
~~~

Để chạy, ghép các khối TypeScript đã chỉ định theo thứ tự trong một tệp. Với môi trường có TypeScript:

~~~bash
tsc --strict --target ES2022 --lib ES2022,DOM \
  --module commonjs customerOrderLab.ts
node customerOrderLab.js
~~~

Với PowerShell/Windows, có thể viết lệnh `tsc` trên một dòng thay vì dùng ký tự nối dòng `\` của shell POSIX. Mục tiêu đầu tiên của lab là nhận dòng:

~~~text
PASS: normalization, index, totals, paging
~~~

Đây là **kết quả mong đợi khi mã được chạy đúng**, không phải khẳng định đã thực thi mã trong lúc viết bài. Test cụ thể tại STEP_6 hoặc môi trường học tập sẽ xác minh trình biên dịch/runtime thực tế.

## 11. Bước 6 — Negative tests: dữ liệu lỗi không được lọt vào chỉ mục

Một normalizer chỉ có các test dữ liệu hợp lệ là chưa đủ. **Dữ liệu bị từ chối** phải có mã lỗi ổn định và không có snapshot nửa vời được công bố.

### 11.1. Helper kiểm mã lỗi

Tiếp tục thêm vào `customerOrderLab.ts`:

~~~typescript
function expectReject(
  payload: unknown, expectedCode: string
): void {
  let actualCode = "NO_ERROR";
  try {
    normalizeLegacy(payload);
  } catch (error) {
    if (!(error instanceof ContractError)) throw error;
    actualCode = error.code;
  }
  check(
    actualCode === expectedCode,
    "expected " + expectedCode + ", got " + actualCode
  );
}

function expectQueryReject(
  operation: () => unknown, expectedCode: string
): void {
  let actualCode = "NO_ERROR";
  try {
    operation();
  } catch (error) {
    if (!(error instanceof ContractError)) throw error;
    actualCode = error.code;
  }
  check(
    actualCode === expectedCode,
    "query expected " + expectedCode + ", got " + actualCode
  );
}

function alterFirstOrder(
  changes: Record<string, unknown>
): unknown {
  const customers = sampleLegacy();
  return customers.map((customer, index) => {
    if (index !== 0) return customer;
    return {
      ...customer,
      orders: customer.orders.map((order, orderIndex) =>
        orderIndex === 0 ? { ...order, ...changes } : order
      )
    };
  });
}
~~~

### 11.2. Ma trận ca lỗi có thể chạy

~~~typescript
expectReject(null, "INVALID_CUSTOMERS");
expectReject({}, "INVALID_CUSTOMERS");

const duplicateCustomers = sampleLegacy();
expectReject(
  [...duplicateCustomers, duplicateCustomers[0]],
  "DUPLICATE_CUSTOMER_ID"
);

const duplicateOrders = sampleLegacy();
expectReject([
  duplicateOrders[0],
  {
    ...duplicateOrders[1],
    orders: [
      ...duplicateOrders[1].orders,
      { ...duplicateOrders[0].orders[0] }
    ]
  },
  duplicateOrders[2]
], "DUPLICATE_ORDER_ID");

expectReject([
  { id: "c-900", name: "Missing orders", email: null }
], "MISSING_FIELD");

expectReject([
  {
    id: "c-900",
    name: "Invalid orders type",
    email: null,
    orders: null
  }
], "INVALID_ORDERS");

expectReject([
  {
    id: "c-900", name: "Khách", email: "",
    orders: []
  }
], "INVALID_EMAIL");

expectReject([
  {
    id: "C-900", name: "Khách", email: null,
    orders: []
  }
], "INVALID_ID");

expectReject(
  alterFirstOrder({ amountCents: -1 }),
  "INVALID_AMOUNT"
);
expectReject(
  alterFirstOrder({ amountCents: 1.5 }),
  "INVALID_AMOUNT"
);
expectReject(
  alterFirstOrder({ amountCents: "120000" }),
  "INVALID_AMOUNT"
);
expectReject(
  alterFirstOrder({ amountCents: null }),
  "INVALID_AMOUNT"
);
expectReject(
  alterFirstOrder({ placedAt: "2026-02-30T00:00:00.000Z" }),
  "INVALID_TIMESTAMP"
);
expectReject(
  alterFirstOrder({ status: "delivered" }),
  "INVALID_STATUS"
);
expectReject(
  alterFirstOrder({ unexpected: true }),
  "UNKNOWN_FIELD"
);

// Cùng snapshot, cursor không được dùng sai version/khách.
const safePage = store.pageOrders("c-101", 1);
const cursor = safePage?.nextCursor;
check(cursor !== undefined && cursor !== null, "cursor exists");
if (cursor !== undefined && cursor !== null) {
  expectQueryReject(
    () => store.pageOrders("c-101", 1, {
      ...cursor, snapshotVersion: 6
    }),
    "STALE_CURSOR"
  );
  expectQueryReject(
    () => store.pageOrders("c-102", 1, cursor),
    "INVALID_CURSOR"
  );
}
expectQueryReject(
  () => store.pageOrders("c-101", 0),
  "INVALID_PAGE_SIZE"
);

console.log("PASS: invalid input and cursor tests");
~~~

Kết quả mong đợi:

~~~text
PASS: invalid input and cursor tests
~~~

### 11.3. Kiểm thêm những trường hợp biên hợp lệ

Đừng chỉ kiểm dữ liệu bị từ chối. Các ca sau phải được chấp nhận:

- `root=[]`: hai bảng rỗng, không có khách/đơn.
- `orders=[]`: khách hàng tồn tại nhưng danh sách đơn rỗng.
- `email=null`: hợp lệ, khác email chuỗi rỗng.
- `amountCents=0`: hợp lệ, khác số âm và string `"0"`.
- Hai order khác ID nhưng cùng timestamp: sắp theo `id DESC` để bảo đảm thứ tự.
- Danh sách order từ payload chưa sắp: normalizer không làm biến đổi thứ tự trong input, nhưng chỉ mục output có thứ tự canonical.
- Trang có `limit=1`, `limit=100`, trang cuối và khách chưa có order.
- Một khách hàng có nhiều đơn nhưng mọi đơn đều `pending/cancelled`: tổng đã trả bằng `0n`.

Một bộ test chỉ có negative cases có thể khiến validator **quá nghiêm**, từ chối dữ liệu hợp lệ mà người học không nhận ra.

### 11.4. Kiểm aliasing của payload

Input JSON là object có thể mutate. Sau khi normalize, việc sửa payload **không được làm thay đổi snapshot đã publish**:

~~~typescript
const mutableInput = JSON.parse(
  JSON.stringify(sampleLegacy())
) as Array<{
  name: string;
  orders: Array<{ amountCents: number }>;
}>;

const immutableView = normalizeLegacy(mutableInput, 8);
mutableInput[0].name = "Tên đã đổi sau khi build";
mutableInput[0].orders[0].amountCents = 1;

check(
  immutableView.getCustomer("c-101")?.name === "An",
  "customer alias leaked"
);
check(
  immutableView.getOrder("o-501")?.amountCents === 120000,
  "order alias leaked"
);
check(
  Object.isFrozen(immutableView.getCustomer("c-101")),
  "customer should be frozen"
);
check(
  Object.isFrozen(immutableView.listOrders("c-101")),
  "index list should be frozen"
);
~~~

Trong phép thử này, ép kiểu dùng để **mô tả payload test đã được tạo bằng JSON**, không phải dùng để tin dữ liệu từ mạng. `normalizeLegacy` vẫn nhận `unknown` và tự kiểm runtime.

## 12. Bước 7 — Dữ liệu dạng hai bảng: kiểm khóa ngoại trực tiếp

Ở payload lồng nhau, `customerId` của đơn hàng được suy từ node cha. Nhưng khi đọc hai bảng độc lập, một order có thể trỏ đến khách hàng chưa có hoặc đã xóa.

### 12.1. Trường hợp dữ liệu mồ côi

~~~text
Customers:
  c-101
  c-102

Orders:
  o-501 -> c-101   OK
  o-777 -> c-999   ORPHAN: c-999 không tồn tại
~~~

Nếu sử dụng hai bảng trong một database có FK, transaction sẽ bị từ chối khi ghi order `o-777`. Nếu dùng CSV, message bus, cache hoặc in-memory imports, bạn phải bảo vệ quan hệ ở đường nhập tương ứng.

### 12.2. Hàm kiểm tính duy nhất và tham chiếu

Đây là kiểm tra **quan hệ** trên các records đã được kiểm schema/type từ nguồn riêng. Hàm không thay thế decoder cho raw JSON:

~~~typescript
function checkNormalizedReferences(
  customers: readonly Customer[],
  orders: readonly Order[]
): void {
  const knownCustomers = new Set<string>();
  for (let i = 0; i < customers.length; i++) {
    const id = customers[i].id;
    if (knownCustomers.has(id)) {
      fail("DUPLICATE_CUSTOMER_ID", "customers[" + i + "].id");
    }
    knownCustomers.add(id);
  }

  const knownOrders = new Set<string>();
  for (let i = 0; i < orders.length; i++) {
    const order = orders[i];
    if (knownOrders.has(order.id)) {
      fail("DUPLICATE_ORDER_ID", "orders[" + i + "].id");
    }
    knownOrders.add(order.id);
    if (!knownCustomers.has(order.customerId)) {
      fail("ORPHAN_ORDER", "orders[" + i + "].customerId");
    }
  }
}

const knownCustomer = store.getCustomer("c-101");
check(knownCustomer !== undefined, "known customer");
if (knownCustomer !== undefined) {
  const foreignOrder: Order = Object.freeze({
    id: "o-777",
    customerId: "c-999",
    placedAt: "2026-12-04T00:00:00.000Z",
    amountCents: 100,
    status: "paid"
  });

  expectQueryReject(
    () => checkNormalizedReferences(
      [knownCustomer], [foreignOrder]
    ),
    "ORPHAN_ORDER"
  );
}
console.log("PASS: orphan reference rejected");
~~~

### 12.3. Quy tắc khi khách hàng bị xóa

Chọn một chính sách trước khi viết SQL hoặc update cache:

| Chính sách | Ý nghĩa | Điều phải kiểm |
|---|---|---|
| **RESTRICT/NO ACTION** | Không xóa customer khi còn order tham chiếu | FK chặn xóa |
| **CASCADE** | Xóa luôn tất cả order của customer | Nguy cơ xóa lịch sử giao dịch; cần yêu cầu nghiệp vụ rõ |
| **Soft delete** | Giữ khách/order, đánh dấu khách không còn hoạt động | Query và authorization phải xử lý trạng thái |
| **Tách dữ liệu cá nhân** | Giữ lịch sử order nhưng xóa/anonymize PII theo chính sách | Không phá tham chiếu hoặc vi phạm yêu cầu dữ liệu |

Trong lab, ta chọn **không cho xóa cứng khách hàng đang có đơn hàng**. Không chọn cascade theo thói quen cho dữ liệu giao dịch có nghĩa lịch sử.

### 12.4. Không dùng FK thay authorization

FK chỉ xác nhận **ID có tồn tại**, không xác nhận caller có được xem order của customer đó. Với hệ thống nhiều tenant, khóa và FK cần chứa tenant scope hoặc có chính sách cô lập tương đương; ví dụ `(tenantId, customerId)`. Mọi query ở tầng API phải kiểm quyền truy cập phù hợp.

## 13. Bước 8 — Thiết kế SQL chuẩn hóa với PK, FK và composite index

Ta chuyển cùng mô hình logic sang hai bảng quan hệ. Phần SQL dưới đây dùng cú pháp **PostgreSQL minh họa**; tên bảng và kiểu dữ liệu cần điều chỉnh theo database/runtime thực.

### 13.1. DDL cho bảng khách hàng

~~~sql
CREATE TABLE customers (
    id        TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email     TEXT NULL,
    CONSTRAINT customer_id_format
        CHECK (id ~ '^[a-z][a-z0-9-]{1,63}$'),
    CONSTRAINT customer_name_nonblank
        CHECK (char_length(btrim(full_name)) BETWEEN 1 AND 100)
);
~~~

`PRIMARY KEY` đã bảo đảm `id` vừa **NOT NULL** vừa duy nhất. Không tạo một unique index thứ hai trên đúng cột `id` chỉ vì không biết PK có index.

Hợp đồng tên/email trong TypeScript và SQL phải được rà soát về Unicode: `String.length` của JavaScript đếm UTF-16 code units, `char_length` của PostgreSQL đếm ký tự theo biểu diễn DB, còn trim/btrim có thể xử lý nhóm whitespace khác nhau. Hai ví dụ bảo vệ những ràng buộc cốt lõi nhưng **chưa tuyên bố tương đương tuyệt đối cho mọi chuỗi Unicode**. Hệ thống thật phải thống nhất định nghĩa độ dài/normalization và kiểm thử liên nền tảng.

### 13.2. DDL cho bảng đơn hàng

~~~sql
CREATE TABLE orders (
    id           TEXT PRIMARY KEY,
    customer_id  TEXT NOT NULL,
    placed_at    TIMESTAMPTZ NOT NULL,
    amount_cents BIGINT NOT NULL,
    status       TEXT NOT NULL,

    CONSTRAINT order_id_format
        CHECK (id ~ '^[a-z][a-z0-9-]{1,63}$'),
    CONSTRAINT order_amount_bounds
        CHECK (amount_cents BETWEEN 0 AND 1000000000000),
    CONSTRAINT order_status_valid
        CHECK (status IN ('pending', 'paid', 'cancelled')),
    CONSTRAINT order_customer_fk
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);
~~~

Trong SQL, `TIMESTAMPTZ` lưu **thời điểm** theo ngữ nghĩa timezone-aware; nó không lưu nguyên chuỗi input ISO với `Z` như TypeScript snapshot. Khi xuất lại JSON, backend cần chuẩn hóa thành UTC ISO-8601 với precision theo hợp đồng. PostgreSQL có thể giữ precision tới microseconds, trong khi ví dụ TypeScript yêu cầu đúng milliseconds, nên hệ thống production phải có chính sách precision/timezone nhất quán.

### 13.3. Composite index cho truy vấn theo khách và thời gian

~~~sql
CREATE INDEX orders_customer_time_id_idx
ON orders (customer_id, placed_at DESC, id DESC);
~~~

Index này phục vụ query có:

~~~sql
WHERE customer_id = $1
ORDER BY placed_at DESC, id DESC
~~~

Nó bắt đầu bằng `customer_id` để lọc đúng nhóm, tiếp theo là thứ tự cần hiển thị. Bảng `orders` vẫn có primary key trên `id` cho tra một đơn hàng bất kỳ.

**Không mặc định composite index luôn được chọn:** optimizer có thể dùng sequential scan khi bảng nhỏ, thống kê lệch hoặc query khác. Dùng `EXPLAIN` và số đo thực để xác nhận query plan. Index làm **read nhanh hơn trong một số workload** nhưng tăng dung lượng lưu trữ và chi phí insert/update/delete.

### 13.4. Thêm fixture vào database bằng transaction

~~~sql
BEGIN;

INSERT INTO customers (id, full_name, email) VALUES
    ('c-101', 'An', 'an@example.test'),
    ('c-102', 'Bình', NULL),
    ('c-103', 'Chi', 'chi@example.test');

INSERT INTO orders
    (id, customer_id, placed_at, amount_cents, status)
VALUES
    ('o-501', 'c-101', '2026-12-01T09:00:00.000Z', 120000, 'paid'),
    ('o-502', 'c-101', '2026-12-03T11:30:00.000Z', 0, 'pending'),
    ('o-503', 'c-102', '2026-12-02T08:00:00.000Z', 9900, 'cancelled');

COMMIT;
~~~

Chạy SQL này trên một **database thử nghiệm trống hoặc cô lập**. Nếu các ID đã tồn tại, `PRIMARY KEY` sẽ từ chối; không thay bằng `ON CONFLICT DO NOTHING` vô điều kiện vì hành vi đó có thể che dữ liệu trùng cần điều tra.

### 13.5. Test ràng buộc DB, không chỉ test application

Trong môi trường thử riêng, có thể kiểm rằng lệnh sau **bị từ chối bởi FK**:

~~~sql
INSERT INTO orders
    (id, customer_id, placed_at, amount_cents, status)
VALUES
    ('o-777', 'c-999', '2026-12-04T00:00:00Z', 100, 'paid');
~~~

Tương tự, thử insert trùng `customers.id`, `orders.id`, số tiền âm và status lạ. Nếu chạy trong một transaction đã bị lỗi ở PostgreSQL, cần `ROLLBACK` trước khi tiếp tục các test khác.

Đừng chỉ dùng repository fake rồi kết luận DB constraints chắc chắn hoạt động. Test tích hợp phải sử dụng **database engine/cấu hình thực** khi xác minh FK, transaction isolation và index behavior.

## 14. Bước 9 — Viết truy vấn SQL sử dụng đúng chỉ mục

### 14.1. Tra cứu một khách hoặc một đơn

~~~sql
SELECT id, full_name, email
FROM customers
WHERE id = $1;

SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE id = $1;
~~~

Cả hai truy vấn dùng **primary key**. Không cần join với khách hàng để trả một đơn nếu caller chỉ cần `customerId`.

### 14.2. Truy vấn tất cả đơn của một khách

~~~sql
SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE customer_id = $1
ORDER BY placed_at DESC, id DESC;
~~~

Với `$1 = 'c-101'`, kỳ vọng trả `o-502` rồi `o-501`. Nhưng nếu khách không tồn tại, query này cũng trả **0 hàng**, giống trường hợp khách có 0 đơn.

**Để giữ hợp đồng của lab**, tầng application phải kiểm `customers.id` có tồn tại nếu cần phân biệt hai trạng thái, hoặc thiết kế một API response có metadata tồn tại rõ ràng. Đừng suy tồn tại khách hàng chỉ từ việc không thấy đơn.

### 14.3. Đếm số đơn theo khách

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE customer_id = $1
GROUP BY customer_id;
~~~

Lưu ý query trên không có row khi khách tồn tại nhưng không có đơn. Nếu cần trả 0 cho khách đã tồn tại, có thể dùng:

~~~sql
SELECT c.id,
       COUNT(o.id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.id
WHERE c.id = $1
GROUP BY c.id;
~~~

`COUNT(o.id)` thay vì `COUNT(*)` giúp trả 0 khi `LEFT JOIN` tạo một row chứa null cho phía order. Khi customer không tồn tại, toàn query không có row; ngữ nghĩa này phù hợp với `undefined` trong API TypeScript.

### 14.4. Tổng tiền của những đơn đã thanh toán

~~~sql
SELECT c.id,
       COALESCE(
           SUM(o.amount_cents)
               FILTER (WHERE o.status = 'paid'),
           0
       ) AS paid_total_cents
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.id
WHERE c.id = $1
GROUP BY c.id;
~~~

PostgreSQL thường trả `SUM(BIGINT)` bằng kiểu `NUMERIC`; ở backend, xử lý dưới dạng decimal/bigint hoặc string theo driver và contract. Không tự ép tổng lớn thành JavaScript `number` làm mất độ chính xác.

**Kiểm case c-103:** query phải trả một row có tổng 0; còn `c-999` không trả row.

### 14.5. Phân trang bằng keyset thay vì OFFSET dài

Trang đầu:

~~~sql
SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE customer_id = $1
ORDER BY placed_at DESC, id DESC
LIMIT $2;
~~~

Trang tiếp, dùng cursor có `placed_at` và `id`:

~~~sql
SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE customer_id = $1
  AND (placed_at, id) < ($2::timestamptz, $3::text)
ORDER BY placed_at DESC, id DESC
LIMIT $4;
~~~

Với cả hai trường sắp giảm dần, so sánh tuple `<` chọn các bản ghi **đứng sau cursor**. Cú pháp so sánh row và planner cần xác minh theo database engine/version; với thứ tự hỗn hợp ASC/DESC phải thiết kế điều kiện khác cho đúng.

Trong API, cần **giới hạn `LIMIT`**, kiểm cursor thuộc khách hàng được phép truy vấn và xử lý snapshot version. Keyset pagination giảm chi phí bỏ qua nhiều hàng so với `OFFSET` lớn trong nhiều tình huống, nhưng không tự giữ cùng một ảnh chụp dữ liệu khi nhiều request đi qua các transaction khác nhau.

### 14.6. Kiểm query plan và chi phí ghi

Trong một database thử nghiệm có dữ liệu đại diện:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, placed_at, amount_cents, status
FROM orders
WHERE customer_id = 'c-101'
ORDER BY placed_at DESC, id DESC
LIMIT 20;
~~~

`EXPLAIN ANALYZE` **thực sự chạy truy vấn**, có chi phí CPU/I/O và có thể ảnh hưởng hệ thống. Chỉ chạy khi được phép, ưu tiên môi trường thử nghiệm. Với bảng rất nhỏ, sequential scan có thể là lựa chọn tốt; khi dữ liệu lớn và query có tính chọn lọc cao, index có thể có lợi hơn.

Theo dõi cả `INSERT/UPDATE/DELETE`: composite index cần được bảo trì khi order được thêm, đổi `customer_id` hoặc `placed_at`, hoặc bị xóa. **Chỉ mục không miễn phí.**

## 15. Bước 10 — Cập nhật quan hệ mà không làm chỉ mục lỗi thời

Đến đây, chúng ta có snapshot dùng cho truy vấn. Nhưng khi một order mới xuất hiện hoặc khách thay tên, chuyện gì xảy ra?

### 15.1. Phân biệt nguồn sự thật và dữ liệu dẫn xuất

~~~text
Authoritative tables:
  Customers + Orders
        |
        | Build/maintain
        v
Derived query indexes:
  customerById
  orderById
  ordersByCustomerId
        |
        v
Query snapshot version 7
~~~

Nếu tạo order `o-504` thuộc `c-101` mà chỉ sửa `orderById`, còn `ordersByCustomerId` chưa thêm ID mới, thì:

- `getOrder("o-504")` trả có dữ liệu.
- `listOrders("c-101")` lại không có `o-504`.

Hai query cùng một snapshot trả kết quả mâu thuẫn. Đây là một lỗi **invariant giữa index và nguồn**, không phải vấn đề tốc độ.

### 15.2. Cách đơn giản cho bài lab: xây snapshot mới rồi publish

Một cách có thể hiểu rõ và dễ test là:

~~~text
Snapshot v7 (readers đang dùng)
       |
       | nhận batch thay đổi
       v
Validate mọi thay đổi
       |
Build Customers v8 + Orders v8 + indexes v8
       |
Verify invariants / reconcile
       |
Publish một reference tới snapshot v8
       |
Readers cũ hoàn tất trên v7;
readers mới dùng v8.
~~~

Trong một process JavaScript có event loop và không chia sẻ mutable memory, có thể thay reference tới một query facade đã xây đầy đủ ở một điểm publish được kiểm soát. Với nhiều process, shared memory hoặc cache phân tán, cần cơ chế version/transaction/pub-sub tương ứng; **gán một biến JavaScript không làm mọi máy chủ cùng đổi snapshot atomically**.

### 15.3. Minh họa publish một snapshot hoàn chỉnh

Hàm sau dùng cùng normalizer đã viết. Ở đây input là **toàn bộ snapshot dữ liệu mới**, không phải patch:

~~~typescript
class SnapshotRegistry {
  private current: CustomerOrderQueries;

  constructor(initialPayload: unknown) {
    this.current = normalizeLegacy(initialPayload, 1);
  }

  read(): CustomerOrderQueries {
    return this.current;
  }

  replaceAll(nextPayload: unknown): void {
    const version = this.current.snapshotVersion + 1;
    if (!Number.isSafeInteger(version)) {
      fail("INVALID_VERSION", "nextVersion");
    }

    // Có thể ném ContractError; old snapshot vẫn không bị đổi.
    const next = normalizeLegacy(nextPayload, version);
    this.current = next;
  }
}

const registry = new SnapshotRegistry(sampleLegacy());
const oldSnapshot = registry.read();
const changed = sampleLegacy().map(customer =>
  customer.id === "c-101"
    ? { ...customer, name: "An mới" }
    : customer
);
registry.replaceAll(changed);
const newSnapshot = registry.read();

check(oldSnapshot.snapshotVersion === 1, "old version");
check(newSnapshot.snapshotVersion === 2, "new version");
check(oldSnapshot.getCustomer("c-101")?.name === "An",
      "old snapshot mutated");
check(newSnapshot.getCustomer("c-101")?.name === "An mới",
      "new snapshot not published");
~~~

**Giới hạn:** mã trên không có compare-and-set hoặc transaction xuyên luồng/process, không xử lý hai writers cạnh tranh và không có cơ chế tự động giải phóng snapshot cũ. Đây là ví dụ snapshot publication trong lab, **không phải một distributed data store**.

### 15.4. Khi dữ liệu lớn, không thể rebuild toàn bộ mỗi lần

Với hàng chục triệu đơn hàng, rebuild tất cả Maps và sort lại mọi nhóm sau một order mới có thể rất tốn CPU/RAM. Các hướng triển khai nâng cao:

- Cho database quản lý `B-tree index` và FK bằng transaction.
- Dùng **incremental index update** trong một transaction hoặc một vùng write ownership độc quyền.
- Copy-on-write cho **nhóm khách hàng bị ảnh hưởng**, tái sử dụng các nhóm khác nếu cấu trúc cho phép.
- Dùng snapshot version, log sự kiện và rebuild bất đồng bộ với cơ chế version gate.
- Duy trì ordered index thích hợp nếu có nhiều insert vào giữa một nhóm lớn.

Mỗi cách có trade-off giữa update throughput, read latency, bộ nhớ và độ phức tạp. Không đánh đổi tính đúng giữa `orderById` và `ordersByCustomerId` chỉ để giảm chi phí rebuild.

### 15.5. Transaction SQL khi đổi quan hệ

Một lệnh tạo đơn nên có tính nguyên tử:

~~~sql
BEGIN;

INSERT INTO orders
    (id, customer_id, placed_at, amount_cents, status)
VALUES
    ('o-504', 'c-101', '2026-12-05T06:00:00Z', 18000, 'pending');

COMMIT;
~~~

PK chặn order ID trùng, FK chặn tham chiếu khách hàng không tồn tại, CHECK chặn tiền/status sai. Database tự duy trì index trong transaction theo cơ chế engine; application không phải cập nhật một Map tự viết để giữ composite index của SQL.

Nếu cần chuyển một order từ `c-101` sang `c-102`, thay khóa ngoại trong **một transaction** rồi đảm bảo authorization và quy tắc nghiệp vụ cho phép chuyển. Không tự “xóa trong index A” sau đó “thêm vào index B” qua hai bước mà reader có thể quan sát trạng thái trung gian.

## 16. Đồng thời, phiên bản và retry

Giả sử hai nhân viên đồng thời sửa cùng một order:

~~~text
Database:
  o-501 status=pending, version=4

Writer A đọc version=4 -> muốn paid
Writer B đọc version=4 -> muốn cancelled
~~~

Nếu cả hai đều ghi đè không điều kiện, kết quả cuối phụ thuộc thời điểm commit, có thể làm mất quyết định trước đó. Đây là **lost update**, không được giải quyết bằng cách chọn SoA, Map hay thêm chỉ mục.

### 16.1. Conditional update / optimistic locking

Trong schema sản phẩm có thể thêm:

~~~sql
ALTER TABLE orders
ADD COLUMN row_version BIGINT NOT NULL DEFAULT 1
CHECK (row_version >= 1);
~~~

Và cập nhật có điều kiện:

~~~sql
UPDATE orders
SET status = $1,
    row_version = row_version + 1
WHERE id = $2
  AND row_version = $3
RETURNING id, row_version, status;
~~~

Nếu không có row được trả, caller phải phân biệt order không tồn tại với phiên bản đã đổi theo policy. Có thể đọc lại state hiện tại, đánh giá xem hành động có còn hợp lệ rồi thử lại. **Không tự tăng expectedVersion rồi ghi lại quyết định cũ** khi nghiệp vụ đã thay đổi.

`row_version` của một order là revision phục vụ cập nhật một row. Nó **khác** `snapshotVersion` của toàn bộ catalog/query snapshot trong ví dụ TypeScript.

### 16.2. Index không bảo vệ khỏi write skew hay authorization bypass

Index giúp tìm rows nhanh, còn tính nhất quán đến từ transaction, isolation level, constraints và giao thức cập nhật. Khi một quyết định phụ thuộc nhiều rows hoặc ràng buộc xuyên đơn hàng, chỉ kiểm phiên bản của một row có thể chưa đủ.

Trong hệ thống có tenant, phải đưa tenant scope vào cả query và lệnh ghi; `UPDATE ... WHERE id = $2` chưa đủ an toàn nếu `id` có thể đoán được và caller không có quyền truy cập.

### 16.3. Idempotency khi nhận cùng lệnh hai lần

Message hoặc HTTP request có thể bị retry sau khi commit thành công nhưng acknowledgment mất. Hai lần tạo cùng order ID không được sinh hai đơn:

- PK ngăn hai rows có cùng ID.
- Application phải quyết định **retry cùng payload** có được xem là idempotent success hay conflict.
- Nếu chọn idempotent success, phải so nội dung/identity hoặc dùng idempotency key, không âm thầm chấp nhận một order trùng ID nhưng khác amount/customer.

Test phải bao phủ retry sau timeout, hai writers và transaction rollback. Một index nhanh không làm thay thế những bảo đảm này.

## 17. Bước 11 — So quét tuyến tính và truy vấn bằng chỉ mục

### 17.1. Baseline đúng ngữ nghĩa

Giả sử có M đơn hàng, cần tra đơn của Q khách (mỗi khách có thể được tra lặp). Nếu mỗi lần query quét toàn bộ Orders:

\[
T_{\mathrm{scan}} \in O(QM)
\]

về số hàng phải xét, chưa kể sort kết quả. Nếu xây `ordersByCustomerId` một lần:

\[
T_{\mathrm{index}} \approx
T_{\mathrm{build}}(M)
+ T_{\mathrm{sort\ groups}}(M)
+ T_{\mathrm{queries}}(Q,\text{output size}).
\]

Trong trường hợp đã xây index và truy vấn cùng snapshot, lấy **tham chiếu nhóm** trung bình gần O(1), nhưng **đọc/serialize K đơn** vẫn tốn O(K). Không thể tuyên bố query trả 100.000 đơn là O(1) nếu API phải xuất cả 100.000 kết quả.

### 17.2. Reference query bằng full scan

~~~typescript
function scanOrdersForCustomer(
  allOrders: readonly Order[],
  customerId: string
): readonly Order[] {
  // Dùng cùng comparator để giữ đúng thứ tự output.
  const result = allOrders.filter(
    order => order.customerId === customerId
  );
  result.sort(compareOrderDesc);
  return result;
}

function consumeQueries(
  ids: readonly string[],
  query: (id: string) => readonly Order[] | undefined
): Readonly<{ count: number; cents: bigint }> {
  let count = 0;
  let cents = 0n;
  for (const id of ids) {
    const rows = query(id);
    if (rows === undefined) {
      throw new Error("UNKNOWN_QUERY_CUSTOMER");
    }
    for (const order of rows) {
      count++;
      cents += BigInt(order.amountCents);
    }
  }
  return { count, cents };
}
~~~

**Vì sao cần `consumeQueries`?** Nếu benchmark của cách dùng index chỉ đọc `rows.length` nhưng cách scan phải tạo và sort danh sách order, hai phương án sẽ không thực hiện cùng hành vi “đọc mọi đơn cần trả”. Ở đây cả hai đều **duyệt từng order được trả** để tính một checksum nghiệp vụ đơn giản.

### 17.3. Fixture hiệu năng với phân bố xác định

~~~typescript
function generatedFixture(
  customerCount: number,
  ordersPerCustomer: number
): LegacyCustomer[] {
  if (customerCount < 1 ||
      ordersPerCustomer < 0 ||
      customerCount > 10_000 ||
      ordersPerCustomer > 100) {
    throw new Error("INVALID_TEST_SIZES");
  }

  const customers: LegacyCustomer[] = [];
  for (let c = 0; c < customerCount; c++) {
    const orders: LegacyOrder[] = [];
    for (let i = 0; i < ordersPerCustomer; i++) {
      orders.push({
        id: "o-" + (1000 + c * ordersPerCustomer + i),
        placedAt: new Date(
          Date.UTC(2026, 11, 1, 0, 0, i)
        ).toISOString(),
        amountCents: i * 100,
        status: i % 3 === 0 ? "paid" : "pending"
      });
    }
    customers.push({
      id: "c-" + (1000 + c),
      name: "Khách " + c,
      email: null,
      orders
    });
  }
  return customers;
}

const perfInput = generatedFixture(2000, 20);
const perfAllOrders: Order[] = perfInput.flatMap(
  c => c.orders.map(o => ({ ...o, customerId: c.id }))
);
const perfStore = normalizeLegacy(perfInput, 11);
const perfIds: string[] = Array.from(
  { length: 10000 },
  (_, i) => "c-" + (1000 + ((i * 73) % 2000))
);

const scanned = consumeQueries(
  perfIds,
  id => scanOrdersForCustomer(perfAllOrders, id)
);
const indexed = consumeQueries(
  perfIds,
  id => perfStore.listOrders(id)
);
check(scanned.count === indexed.count, "row counts differ");
check(scanned.cents === indexed.cents, "amounts differ");
console.log("PASS: scan and index are equivalent");
~~~

`customerCount=2000`, `ordersPerCustomer=20` tạo 40.000 đơn và 10.000 yêu cầu truy vấn. `perfIds` chỉ chứa khách tồn tại. Không tự coi đây là **đại diện production**: tỷ lệ đơn mỗi khách, timestamp, trạng thái và hot customers trong sản phẩm thật có thể khác.

### 17.4. Kế hoạch đo công bằng

| Phương án | Vùng được tính trong timer | Vùng ngoài timer |
|---|---|---|
| Scan-only | Lọc/sort trả đơn mỗi khách và tiêu thụ mọi row | Tạo `perfAllOrders` |
| Index query-only | Lấy nhóm và tiêu thụ mọi row | Validate, dựng Maps, sort groups |
| Scan end-to-end | Chuẩn bị nguồn chuẩn + toàn bộ Q queries | Chỉ sinh fixture raw |
| Index end-to-end | Normalize/build index + toàn bộ Q queries | Chỉ sinh fixture raw |

Với phép đo **end-to-end**, hai phương án đều phải tính chi phí đầu vào của mình, không cho một bên có sẵn dữ liệu đã validate/convert mà bên kia phải tự làm. Khi dữ liệu được truy vấn nhiều lần, benchmark thêm các mức reuse khác nhau.

Đừng công bố speedup chỉ từ code mẫu không chạy. Dùng harness và thống kê phù hợp (JMH nếu viết lại Java, hoặc bộ đo có warm-up/sampling nhiều lần trên JavaScript), ghi runtime/CPU/GC, kiểm kết quả và phân bố input.

### 17.5. Chỉ mục có thể thua với bảng cực nhỏ

Nếu chỉ có một khách, hai đơn và một query, việc cấp phát Maps, sort nhóm và đóng băng snapshot có thể đắt hơn lọc một mảng nhỏ. Nếu bảng cực lớn và nhiều queries, số thao tác quét thừa có thể chi phối.

Đặt câu hỏi **ngưỡng hòa vốn**:

\[
B + Qc_i \lt Qc_s
\]

trong đó `B` là chi phí build index, `c_i` là chi phí trung bình mỗi query bằng index và `c_s` là scan cost ở quy mô cố định. Với `c_s > c_i`:

\[
Q > \frac{B}{c_s-c_i}.
\]

Đây là mô hình để thiết kế phép đo, không phải dự báo chính xác khi `Q`, `K` hoặc cache state thay đổi; cần đo chi phí build/GC/serialization và mức reuse thật.

## 18. Bước 12 — Tạo view lồng nhau từ nguồn chuẩn hóa

Chuẩn hóa **không có nghĩa UI không bao giờ được dùng dữ liệu lồng nhau**. Ta có thể tái tạo DTO theo nhu cầu hiển thị mà không lưu bản sao khách hàng trong từng order như một nguồn sự thật.

~~~typescript
type CustomerWithOrders = Readonly<{
  customer: Customer;
  orders: readonly Order[];
}>;

function projectCustomerWithOrders(
  queries: CustomerOrderQueries,
  customerId: string
): CustomerWithOrders | undefined {
  const customer = queries.getCustomer(customerId);
  if (customer === undefined) return undefined;
  const orders = queries.listOrders(customerId);
  if (orders === undefined) {
    throw new Error("BROKEN_CUSTOMER_INDEX");
  }
  return Object.freeze({ customer, orders });
}

const profile = projectCustomerWithOrders(store, "c-101");
check(profile?.customer.name === "An", "projection customer");
check(profile?.orders.length === 2, "projection orders");
~~~

Đây là **read model/projection**. Nó không chứa `email` được sao chép vào mọi Order; customer metadata nằm ở `customer`. Nếu API chỉ cần tên và ba đơn gần nhất, có thể trả một projection nhỏ, tránh serialize toàn bộ lịch sử.

Nếu người dùng có quyền đọc một order nhưng không có quyền xem email khách, tầng API phải hạn chế trường được xuất. **Dữ liệu đã chuẩn hóa không tự thực thi bảo mật dữ liệu.**

## 19. Biến thể lab — Chuẩn hóa từ các hàng phẳng bị lặp thông tin khách

Không phải hệ thống cũ nào cũng lưu dữ liệu dạng cây. Có hệ thống lưu mỗi đơn hàng thành một row và chép theo tên/email khách:

~~~text
customerId | customerName | orderId | amountCents
-----------+--------------+---------+------------
c-101      | An           | o-501   | 120000
c-101      | An           | o-502   | 0
c-102      | Bình         | o-503   | 9900
~~~

Ta cần nhóm các row theo `customerId`, xác minh mọi bản sao customer fields nhất quán và kiểm `orderId` duy nhất. **Không dùng first-wins/last-wins** khi dữ liệu lặp mâu thuẫn:

~~~text
c-101 | An    | o-501
c-101 | An M. | o-502

Không thể tự biết tên nào đúng nếu thiếu chính sách source-of-truth.
~~~

### 19.1. Normalizer cho dữ liệu phẳng

Thêm đoạn sau nếu thực hành biến thể này:

~~~typescript
const FLAT_KEYS = [
  "customerId", "customerName", "customerEmail",
  "orderId", "placedAt", "amountCents", "status"
];

function nestedFromFlatRows(input: unknown): LegacyCustomer[] {
  if (!Array.isArray(input) || input.length > MAX_ORDERS_TOTAL) {
    return fail("INVALID_FLAT_ROWS", "rows");
  }

  const grouped = new Map<string, {
    id: string;
    name: string;
    email: string | null;
    orders: LegacyOrder[];
  }>();
  const orderIds = new Set<string>();

  for (let i = 0; i < input.length; i++) {
    const path = "rows[" + i + "]";
    const row = requireRecord(input[i], path);
    requireExactKeys(row, FLAT_KEYS, path);
    const id = requireId(row.customerId, path + ".customerId");
    const name = requireName(
      row.customerName, path + ".customerName"
    );
    const email = requireEmail(
      row.customerEmail, path + ".customerEmail"
    );
    const orderId = requireId(row.orderId, path + ".orderId");

    if (orderIds.has(orderId)) {
      return fail("DUPLICATE_ORDER_ID", path + ".orderId");
    }
    orderIds.add(orderId);

    let customer = grouped.get(id);
    if (customer === undefined) {
      customer = { id, name, email, orders: [] };
      grouped.set(id, customer);
    } else if (customer.name !== name ||
               customer.email !== email) {
      return fail("CONFLICTING_CUSTOMER_FIELDS", path);
    }

    customer.orders.push({
      id: orderId,
      placedAt: requirePlacedAt(
        row.placedAt, path + ".placedAt"
      ),
      amountCents: requireAmount(
        row.amountCents, path + ".amountCents"
      ),
      status: requireStatus(row.status, path + ".status")
    });
  }
  return [...grouped.values()];
}

const flatInput: unknown = [
  {
    customerId: "c-101", customerName: "An",
    customerEmail: "an@example.test", orderId: "o-501",
    placedAt: "2026-12-01T09:00:00.000Z",
    amountCents: 120000, status: "paid"
  },
  {
    customerId: "c-101", customerName: "An",
    customerEmail: "an@example.test", orderId: "o-502",
    placedAt: "2026-12-03T11:30:00.000Z",
    amountCents: 0, status: "pending"
  }
];

const fromFlat = normalizeLegacy(
  nestedFromFlatRows(flatInput), 12
);
check(fromFlat.orderCount === 2, "flat order count");
check(fromFlat.customerCount === 1, "flat customer count");
~~~

### 19.2. Giới hạn quan trọng: dữ liệu phẳng không khôi phục được khách chưa có đơn

Nếu chỉ có bảng mỗi row là **một order**, thì `c-103` chưa có đơn sẽ **không xuất hiện**. `nestedFromFlatRows` không thể tự bịa một khách hàng chưa được biểu diễn trong input.

Để migration **không mất dữ liệu**, bạn cần thêm nguồn danh mục khách hàng độc lập, hoặc một format hàng phẳng có thể biểu diễn khách không có đơn bằng nullable order fields với hợp đồng rõ. Không tạo khách hàng giả từ việc suy đoán ID.

### 19.3. Conflict resolution là chính sách nghiệp vụ

Nếu hai bản sao `customerName` khác nhau, có thể giải quyết theo:

- Bảng customers chính thức là nguồn có thẩm quyền.
- Timestamp/version mới hơn nếu log sự kiện có semantics tin cậy.
- Một quy trình đối soát/quarantine và người chịu trách nhiệm quyết định.

Không tự dùng `rows[0].customerName` hoặc `rows[last]` để “chuẩn hóa” khi dữ liệu mâu thuẫn. Chuẩn hóa phải làm lộ lỗi, không che lỗi.

## 20. Mở rộng sang ba bảng: đơn hàng và dòng hàng

Sau khi làm xong quan hệ Customer–Order, thử thêm thực thể `OrderItem`:

~~~text
Customer (id)
    |
    | 1 : N
    v
Order (id, customerId, placedAt, status)
    |
    | 1 : N
    v
OrderItem (orderId, lineNo, productId, quantity, unitPriceCents)
~~~

### 20.1. Vì sao dòng hàng cần bảng riêng?

Một đơn có thể chứa nhiều sản phẩm. Nếu chép toàn bộ danh sách mặt hàng thành các cột `product1, product2, ...`, số lượng sản phẩm bị đóng cứng và phát sinh null/cột trống. Nếu chép Order metadata vào từng OrderItem row, các field của Order bị lặp.

Mô hình chuẩn:

~~~sql
CREATE TABLE order_items (
    order_id         TEXT NOT NULL,
    line_no          INTEGER NOT NULL,
    product_id       TEXT NOT NULL,
    quantity         INTEGER NOT NULL,
    unit_price_cents BIGINT NOT NULL,

    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id)
        REFERENCES orders(id) ON DELETE RESTRICT,
    CHECK (line_no >= 1),
    CHECK (quantity > 0),
    CHECK (unit_price_cents >= 0)
);
~~~

Khóa chính tổng hợp `(order_id, line_no)` cho phép một order có nhiều dòng, mỗi dòng có vị trí riêng. Nếu một sản phẩm xuất hiện ở hai dòng vì discount/tax rule khác nhau, không được tự `DISTINCT product_id` làm mất multiplicity.

### 20.2. Tổng đơn hàng là dữ liệu nguồn hay dữ liệu dẫn xuất?

Nếu Order có `amountCents` đồng thời OrderItems chứa `quantity × unitPriceCents`, hai biểu diễn có thể mâu thuẫn. Cần quy tắc:

- Nếu amount là số tiền cuối cùng được thanh toán, nó có thể bao gồm thuế, phí, chiết khấu hoặc điều chỉnh và **không bằng** tổng các dòng hàng cơ bản.
- Nếu amount phải bằng tổng dòng hàng theo schema đơn giản, nên tính từ OrderItems hoặc duy trì tổng có transaction/reconciliation.

Không đặt CHECK đơn giản `amount = SUM(items)` ở một hàng SQL như thể một CHECK expression có thể đọc các hàng khác tùy ý. Đó là ràng buộc liên bảng cần trigger/transaction/application logic phù hợp.

### 20.3. Chỉ mục thứ cấp mới

Nếu cần query dòng hàng theo order, dùng một quan hệ dẫn xuất:

~~~text
itemsByOrderId:
  o-501 -> [line 1, line 2]
  o-502 -> []
~~~

Trong SQL, `PRIMARY KEY(order_id,line_no)` đã tạo một index bắt đầu bằng `order_id`, thường phục vụ truy vấn `WHERE order_id = ?` có thứ tự `line_no`. Không thêm index dư nếu chưa có bằng chứng cần.

## 21. Migration từ dữ liệu cũ sang mô hình chuẩn hóa

### 21.1. Kế hoạch chuyển dữ liệu an toàn

1. **Khảo sát nguồn:** xác định mọi nơi lưu customer/order, số bản ghi, tỷ lệ null/trùng, ID scope và những field đang có nghĩa lịch sử.
2. **Chốt hợp đồng:** khóa chính, foreign key, uniqueness, trạng thái, giới hạn tiền và cách xử lý khách chưa có đơn.
3. **Chuẩn bị bảng đích:** tạo Customers/Orders, constraints và index cần thiết trong môi trường kiểm thử.
4. **Đọc và validate:** xây bản ghi canonical từ dữ liệu nguồn, quarantine dữ liệu mâu thuẫn; không lặng lẽ bỏ row để migration “thành công”.
5. **Backfill có kiểm soát:** ghi customers trước, orders sau, với transaction/batches và idempotency phù hợp.
6. **Đối soát:** số lượng khách/đơn, duplicate/orphan count, tổng amount theo trạng thái, sample checksums và các truy vấn quan trọng.
7. **Chuyển reader/writer:** dùng kế hoạch cutover/rollback, xử lý ghi phát sinh trong quá trình backfill; không trộn hai phiên bản dữ liệu.
8. **Theo dõi và dọn dẹp:** phát hiện stale indexes/read models, theo dõi performance/constraint failures rồi mới ngừng đường dữ liệu cũ theo chính sách.

### 21.2. Không dùng “đếm rows giống nhau” làm bằng chứng duy nhất

Nếu dữ liệu nguồn có 1.000 hàng phẳng nhưng mỗi khách xuất hiện 20 lần, sau chuẩn hóa số bản ghi Customers sẽ **ít hơn 1.000** theo thiết kế. Kết quả phải kiểm:

~~~text
distinct customer IDs trước/sau
distinct order IDs trước/sau
order.customerId có FK hợp lệ
sum order amount theo status trước/sau (nếu comparable)
khách không có đơn vẫn còn
duplicate/conflict exceptions được xử lý công khai
~~~

Không dựa vào tổng `amountCents` một cách mù quáng nếu hệ thống cũ có duplicate orders hoặc các bản ghi bị lỗi: phải xác định phạm vi dữ liệu chấp nhận và quy tắc đối soát.

### 21.3. Backfill khi dữ liệu vẫn phát sinh

Nếu ứng dụng vẫn tạo đơn trong lúc migration, có thể xuất hiện “khoảng trống” giữa snapshot backfill và thời điểm cutover. Cần một cách catch-up như:

- Change Data Capture/log có offset và quy tắc replay.
- Dual-write có kiểm soát, kiểm idempotency và phát hiện divergence.
- Khoảng bảo trì dừng writes nếu quy mô/vận hành cho phép.

Không chỉ copy bảng một lần rồi đổi reader trong khi writers cũ vẫn đang ghi mà không có kế hoạch đồng bộ.

## 22. Ma trận kiểm thử tích hợp cho toàn bài thực hành

Một bài lab quan hệ chỉ hoàn thành khi normalizer, index, query và database **cùng tôn trọng các invariant**. Dùng ma trận này làm danh sách test acceptance:

| Mã test | Input / thao tác | Điều phải đúng |
|---|---|---|
| T01 | 3 khách/3 đơn đúng fixture | 3 khách, 3 đơn và mọi FK hợp lệ |
| T02 | Khách `c-103` chưa có đơn | Query trả mảng rỗng, khách vẫn tồn tại |
| T03 | Customer ID không tồn tại | Query trả not found/`undefined` |
| T04 | Trùng `customer.id` | Decoder từ chối, không công bố snapshot |
| T05 | Trùng `order.id` qua hai khách | Decoder từ chối |
| T06 | Flat rows cùng customer ID nhưng khác tên | Quarantine/`CONFLICTING_CUSTOMER_FIELDS` |
| T07 | Order tham chiếu khách `c-999` | FK/import validator từ chối |
| T08 | `email=null` | Chấp nhận, không tự đổi thành chuỗi rỗng |
| T09 | `orders=null` | Từ chối, không biến thành `[]` |
| T10 | `amountCents=0` | Hợp lệ |
| T11 | `amountCents=-1`, số lẻ, string | Từ chối với mã chính xác |
| T12 | Timestamp không canonical | Từ chối hoặc canonicalize theo policy đã chọn |
| T13 | Nhiều orders cùng timestamp | `id DESC` làm tie-breaker ổn định |
| T14 | Trang 1 rồi trang 2 | Không lặp, không bỏ order ở snapshot cố định |
| T15 | Cursor của customer khác | Từ chối |
| T16 | Cursor thuộc snapshot version cũ | `STALE_CURSOR` |
| T17 | Đổi input object sau normalize | Canonical snapshot không đổi |
| T18 | Sửa tên khách trong snapshot mới | Order IDs, customer FKs vẫn đúng |
| T19 | Insert order mới vào DB | PK/FK/CHECK và composite index nhất quán |
| T20 | Xóa cứng khách còn order | DB chặn theo policy RESTRICT |
| T21 | Retry create cùng order ID | Không nhân đôi order |
| T22 | Hai writers cập nhật version cũ | Một writer conflict, không lost update |
| T23 | So scan và index cùng 10.000 queries | Cùng kết quả, số rows và tổng cents |
| T24 | Đếm số đơn khi khách không có order | Trả 0 cho khách tồn tại, not found cho khách lạ |
| T25 | SUM tiền đã trả | Chỉ tính `paid`, không tự cộng `pending/cancelled` |

### 22.1. Khi có một lỗi, không chỉ kiểm exception

Nếu input lỗi ở order cuối cùng của batch, test phải chứng minh:

- Không có một phần snapshot mới được publish.
- Không có row database nào bị commit nếu hợp đồng là **all-or-nothing**.
- Không có event `OrderCreated` bị phát như một sự kiện đã commit.
- Counters/index/revision không tăng ngoài ý muốn.

Với API **per-row result** được cho phép, chính sách khác: row đúng có thể được ghi, row sai nhận mã lỗi riêng. Nhưng hai kiểu operation phải có **tên và hợp đồng khác nhau**, không tự chuyển từ atomic batch sang partial success khi tối ưu streaming.

### 22.2. Test tính đúng không phụ thuộc layout

Nếu sau này dữ liệu Orders được chuyển sang SoA:

~~~text
orderIds[]
customerIds[]
placedAtEpochMillis[]
amountCents[]
statusCodes[]
~~~

hãy kiểm mọi cột có cùng số hàng, mọi index `i` thuộc đúng một Order, mã trạng thái đúng mapping và cursor vẫn cho đúng thứ tự. Không chỉ so tổng số order mà bỏ qua một customer được gán sai.

## 23. Những sai lầm phổ biến khi chuẩn hóa và lập chỉ mục

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Giữ `customerName` trong mọi order như nguồn sự thật | Update anomaly | Tách Customer entity |
| Coi vị trí array là external ID | Reorder/delete làm vỡ tham chiếu | Stable ID + index |
| Dùng `Map.put` ghi đè ID trùng | Mất dữ liệu không cảnh báo | Detect duplicate trước insert |
| Nhầm `[]` và customer not found | Sai semantics | Query tách tồn tại với empty relation |
| Nhầm thiếu `orders` với danh sách rỗng | Che schema lỗi | Kiểm own field và đúng kiểu |
| Tự trim/lowercase ID | Có thể gộp hai danh tính | Validate canonical form theo contract |
| Dùng floating-point cho tiền | Sai độ chính xác | Integer minor units/decimal |
| Bắt `email` luôn là string | Từ chối `null` hợp lệ | Nullable contract tường minh |
| Bỏ khách chưa có order khi migration | Mất dữ liệu | Đọc từ nguồn Customers độc lập |
| Xem flat rows trùng tên khác nhau là bình thường | Mâu thuẫn customer | Source of truth/quarantine |
| Chỉ kiểm trùng `order.id` trong từng customer | Trùng ID giữa các khách | Unique toàn bảng Orders |
| Tạo index trước khi validate | Index có dữ liệu sai | Validate rồi build/publish |
| Lộ mutable `Map` qua API | Caller sửa chỉ mục | Encapsulation/ownership |
| Dùng `readonly` TS như khóa runtime | JavaScript vẫn sửa được backing map | Freeze snapshot values, không lộ maps |
| Cập nhật `orderById` nhưng quên index theo khách | Hai query mâu thuẫn | Atomic maintenance/rebuild |
| Sắp đơn chỉ bằng timestamp | Lặp/bỏ record khi phân trang | Tie-breaker bằng ID |
| Dùng cursor từ snapshot khác | Trang mất nhất quán | Versioned cursor/expiration |
| Không kiểm cursor thuộc khách đang query | Trộn dữ liệu/logic sai | Validate FK/cursor/authorization |
| Dùng `OFFSET` sâu không đo | DB phải bỏ qua nhiều rows | Keyset pagination khi phù hợp |
| Chọn `ON DELETE CASCADE` theo thói quen | Mất lịch sử đơn | Chọn deletion policy có phê duyệt |
| Nghĩ FK đồng nghĩa được phép truy cập | Lộ dữ liệu cross-tenant | Authorization/tenant isolation |
| Dùng `COUNT(*)` với LEFT JOIN rồi mong 0 | Đếm cả null-joined row | `COUNT(o.id)` |
| Ép `SUM(BIGINT)` vào JS `number` | Mất chính xác với tổng lớn | BigInt/decimal/string |
| Bỏ build cost trong benchmark | Index trông nhanh giả tạo | Đo query-only và end-to-end |
| Chỉ test khách có đơn | Không phát hiện mất khách rỗng | T02/T24 |
| Sort IDs riêng, không reorder các cột khác | ID trỏ nhầm order | Reorder theo row/index toàn cục |
| Đo kết quả khác semantics/row count | Speedup vô nghĩa | Oracle độc lập và equal work |
| Cache snapshot mãi không version | Stale index | Versioning và retention |
| Migration chỉ so tổng số rows | Sai với dữ liệu đã tách | Reconcile distinct keys/FKs/totals |

### 23.1. Ba câu hỏi tự kiểm khi thấy query trả sai

1. **Nguồn dữ liệu đúng chưa?** Customer/order IDs, FK, trạng thái và amount đã validate theo cùng schema version chưa?
2. **Chỉ mục có cùng phiên bản không?** `orderById` và `ordersByCustomerId` có được xây/cập nhật từ cùng snapshot không?
3. **Phép query có đúng nghĩa không?** Phân biệt khách không tồn tại với khách không có đơn, có tie-breaker cho cursor và có lọc theo tenant/authorization không?

Nếu thiếu một trong ba, tối ưu cache hay SIMD sẽ chỉ làm lỗi xảy ra nhanh hơn.

## 24. Bài tập mở rộng có đáp án định hướng

### Bài tập A — Vẽ mô hình và khóa

Cho hai khách có tổng cộng năm đơn, một khách thứ ba chưa từng đặt hàng. Vẽ quan hệ Customer–Order, chọn PK/FK và mô tả cách biểu diễn khách chưa có đơn.

**Tiêu chí:** Customers có 3 rows, Orders có 5 rows; `Order.customerId` tham chiếu PK của Customer; không cần chép `name/email` vào mỗi Order.

### Bài tập B — Chuẩn hóa dữ liệu phẳng có mâu thuẫn

Cho ba rows cùng `customerId=c-101`, hai row có email A, một row có email B. Dùng `nestedFromFlatRows` phát hiện conflict. Thiết kế một cách đối soát không dựa first-wins.

**Tiêu chí:** không chọn A/B theo thứ tự input; có nguồn thẩm quyền hoặc quarantine/reconciliation.

### Bài tập C — Nâng cấp decoder

Thêm validation `amountCents` nằm trong 0..1.000.000.000.000, status enum và timestamp UTC canonical, rồi viết test với số âm, phân số, null, ngày 30/2 và status lạ.

**Tiêu chí:** dữ liệu sai bị reject trước khi publish, mã lỗi đúng; số 0 và `email=null` vẫn được chấp nhận.

### Bài tập D — Một ID order xuất hiện ở hai khách

Chèn `o-501` vào cả `c-101` và `c-102`. Xác nhận normalizer trả `DUPLICATE_ORDER_ID`. Giải thích tại sao dedup theo từng nhóm khách không đủ.

**Tiêu chí:** uniqueness được kiểm ở **bảng Order toàn cục**, không phải riêng từng danh sách.

### Bài tập E — Keyset pagination

Thêm hai đơn có `placedAt` giống nhau vào `c-101`. Thử `pageOrders(...,1)` nhiều lần theo cursor cho tới trang cuối. Đối chiếu tất cả IDs với `listOrders`.

**Tiêu chí:** không lặp/bỏ order trong snapshot cố định; thứ tự `placedAt DESC, id DESC`; cursor khác khách hoặc khác version bị từ chối.

### Bài tập F — Query SQL và khách chưa có đơn

Viết SQL trả số đơn và tổng tiền `paid` cho `c-103`. Phân biệt `c-103` với `c-999`. Vì sao `COUNT(*)` trên `LEFT JOIN` có thể trả 1 không mong đợi?

**Tiêu chí:** `COUNT(o.id)=0`, tổng tiền bằng 0, không có row nếu customer không tồn tại.

### Bài tập G — Kiểm FK và chính sách xóa

Trên database thử, thử insert order `o-777` tham chiếu `c-999`. Thử xóa `c-101` khi còn order. Giải thích kết quả theo FK và `ON DELETE RESTRICT`.

**Tiêu chí:** cả hai lệnh vi phạm ràng buộc bị từ chối, không để lại data orphan hoặc xóa lịch sử ngoài policy.

### Bài tập H — Benchmark truy vấn theo chỉ mục

Tạo 2.000 khách × 20 đơn và 10.000 queries xác định. So full scan với `ordersByCustomerId`, kiểm tổng rows/amount trước khi ghi timing. Đo query-only và normalize+query trong nhiều lần chạy.

**Tiêu chí:** cùng workload, cùng output, nêu riêng build/index/GC cost, không công bố speedup cố định chỉ từ Big-O.

### Bài tập I — Snapshot v7/v8

Khởi tạo một snapshot; tạo một phiên bản dữ liệu mới bổ sung `o-504` cho `c-101`. Publish bằng `SnapshotRegistry` và chứng minh reader giữ snapshot cũ không thấy đơn mới, reader lấy snapshot mới có đơn mới.

**Tiêu chí:** old snapshot bất biến; new snapshot có cả `orderById` lẫn group index đồng bộ; không mutate shared Map.

### Bài tập J — Hai writers sửa cùng order

Hai workers cùng đọc `row_version=4`; A đổi status thành `paid`, B đổi thành `cancelled`. Mô tả một interleaving với optimistic locking và cách xử lý version conflict.

**Tiêu chí:** không lost update, không tự retry quyết định cũ khi state đã khác; domain kiểm transition và authorization trước commit.

### Bài tập K — Thêm OrderItem

Thiết kế `OrderItem(orderId,lineNo,productId,quantity,unitPriceCents)`; xây index `itemsByOrderId`, giữ line order. Phân tích khác biệt giữa tổng mặt hàng và tổng tiền đã thanh toán.

**Tiêu chí:** PK tổng hợp hoặc lineId duy nhất, FK tới Order, không nhân bản Order metadata và không gộp các dòng khác nghĩa.

### Bài tập L — Truy vấn an toàn giữa các tenant

Giả sử `c-101` có thể tồn tại ở hai tenant khác nhau. Sửa schema và query để không cho một tenant đọc order của tenant khác. Thiết kế composite key hoặc định danh toàn cục có scope và một negative test.

**Tiêu chí:** FK/PK, query filter và authorization nhất quán theo tenant; chỉ biết order ID không đủ cấp quyền xem dữ liệu.

## 25. Cách tổ chức buổi lab và tiêu chí nghiệm thu

### 25.1. Các mốc hoàn thành

| Mốc | Kết quả cần nộp | Kiểm tra bắt buộc |
|---|---|---|
| **M1 — Mô hình** | ER diagram và định nghĩa Customer/Order | 1:N, PK, FK, nullability, deletion policy |
| **M2 — Decoder** | Normalizer nhận `unknown` | Duplicate/missing/wrong type đều bị từ chối |
| **M3 — Chỉ mục** | Query facade với ba Maps/indexes | Tìm ID, nhóm orders, khách chưa có đơn |
| **M4 — Truy vấn** | Sort ổn định, aggregate, keyset page | Đúng thứ tự, không lặp/bỏ row, cents chính xác |
| **M5 — Database** | DDL PK/FK/CHECK/index và các SELECT | FK orphan fail, query empty-vs-missing đúng |
| **M6 — Tính đúng** | Golden fixtures và negative tests | T01–T25 theo phạm vi triển khai |
| **M7 — Hiệu năng** | Scan vs index query-only và end-to-end | Cùng workload, có build cost và số đo |
| **M8 — Vận hành** | Phương án snapshot update/migration | Không stale index, không lost update, có đối soát |

Có thể dạy theo hai vòng:

**Vòng nền tảng:** M1–M6. Mục tiêu là mô hình dữ liệu đúng, decoder bảo vệ invariant và truy vấn chính xác.

**Vòng nâng cao:** M7–M8. Mục tiêu là đánh giá chi phí chỉ mục, xử lý write consistency và migration thật; không nên làm trước khi correctness PASS.

### 25.2. Rubric đánh giá đề xuất

| Tiêu chí | Điểm tối đa | Yêu cầu |
|---|---:|---|
| Mô hình và hợp đồng dữ liệu | 20 | Chuẩn hóa đúng, không chép thông tin khách vào order làm nguồn thật |
| Validation và referential integrity | 25 | Khóa trùng, sai kiểu, orphan, null/empty xử lý rõ |
| Chỉ mục và kết quả query | 25 | Primary/secondary lookup, thứ tự, cursor, tổng tiền đúng |
| Database, transaction, security | 15 | PK/FK/CHECK/index, update và quyền truy cập phù hợp |
| Benchmark và báo cáo | 10 | Same workload, tách build cost, không kết luận từ một lượt đo |
| Tài liệu và giải thích trade-off | 5 | Có ví dụ, test, limitations, cách tái lập |
| **Tổng** | **100** | |

Đây là rubric hướng dẫn, không phải yêu cầu cố định của hệ thống chấm điểm. Những lỗi như lộ dữ liệu tenant khác, bỏ qua FK hoặc báo kết quả query sai phải được xử lý nghiêm trọng hơn một điểm hiệu năng thấp.

### 25.3. Một báo cáo thực hành có thể tái lập

Mẫu nội dung báo cáo:

~~~text
Lab: Chuẩn hóa khách hàng - đơn hàng
Commit / version: ...
Schema version: ...
Fixture generator / seed: ...
Customer count: ...
Order count: ...
Queries per run: ...
Hit/miss distribution: ...
Validation tests passed: ...
Reference result checksum/counts: ...
Index build and sort cost: ...
Scan query-only time: ...
Indexed query-only time: ...
Scan end-to-end time: ...
Indexed end-to-end time: ...
Runtime/CPU/memory: ...
Statistical variation / number of runs: ...
Limitations: ...
~~~

Các dòng trống phải được điền bằng **số đo thực** hoặc ghi `not measured`, không tạo số liệu giả để hoàn thành bảng.

### 25.4. Cần xem tính đúng trước khi chấp nhận tối ưu

Nếu phiên bản dùng index chạy nhanh hơn nhưng:

- Trả thiếu đơn cuối cùng,
- Không nhận khách có 0 đơn,
- Gộp hai đơn có cùng timestamp,
- Trả order của khách khác,
- Hoặc dùng snapshot version cũ,

thì đây là **lỗi chức năng**, không phải cải thiện hiệu năng. Không báo speedup cho một workload đã làm ít công việc hơn hoặc trả kết quả khác.

## 26. Checklist cuối bài

- [ ] Mô tả được quan hệ một khách hàng có 0..N đơn hàng, mỗi đơn thuộc đúng một khách.
- [ ] Phân biệt entity identity với vị trí phần tử trong array.
- [ ] Giải thích được update/insert/delete anomalies khi lặp customer fields ở orders.
- [ ] Xác định được phụ thuộc hàm của Customer và Order.
- [ ] Phân biệt chuẩn hóa quan hệ với chuyển AoS sang SoA.
- [ ] Có `Customer.id` và `Order.id` độc lập, duy nhất.
- [ ] Có `Order.customerId` làm khóa tham chiếu, không nhúng cả object Customer.
- [ ] Biết khách không có đơn vẫn tồn tại và không đồng nghĩa customer not found.
- [ ] Phân biệt missing, null, empty string, empty list và số tiền 0.
- [ ] Không tự trim/lowercase ID khi không có hợp đồng canonicalization.
- [ ] Không dùng floating-point để đại diện money minor units trong lab.
- [ ] Decoder nhận `unknown` và kiểm schema, scalar types, miền và field lạ.
- [ ] Có quy tắc từ chối duplicate customer IDs, duplicate order IDs toàn cục.
- [ ] Có kiểm referential integrity cho dữ liệu nhập từ hai bảng độc lập.
- [ ] Normalizer tạo object mới, không giữ alias tới payload mutable.
- [ ] Không trả các `Map` mutable ra ngoài query facade.
- [ ] Chỉ mục thứ cấp nhóm đúng orders theo `customerId`.
- [ ] Chỉ mục sắp `placedAt DESC, id DESC` với tie-breaker ổn định.
- [ ] Query `getCustomer`, `getOrder`, `listOrders` trả đúng trường hợp not found.
- [ ] Tính tổng `paid` bằng `bigint` hoặc biểu diễn tiền chính xác tương đương.
- [ ] Không đưa `bigint` thẳng vào JSON mà không có serializer/contract.
- [ ] Cursor có version, anchor ID, timestamp và kiểm đúng customer.
- [ ] Có test phân trang qua nhiều trang, không lặp/bỏ order trên snapshot cố định.
- [ ] Biết keyset pagination không tự tạo snapshot isolation cho dữ liệu live.
- [ ] SQL có PK, FK, CHECK và composite index đúng query pattern.
- [ ] Biết FK không thay thế kiểm authorization/tenant isolation.
- [ ] Biết dùng `COUNT(o.id)` với `LEFT JOIN` để đếm 0 đơn đúng.
- [ ] Thử FK reject orphan order và RESTRICT reject xóa khách còn đơn.
- [ ] Hiểu DB index cần được cập nhật khi thêm/sửa/xóa dữ liệu.
- [ ] Có chiến lược publish snapshot/index nhất quán khi dữ liệu thay đổi.
- [ ] Phân biệt row version phục vụ conditional update với snapshot version phục vụ đọc.
- [ ] Có test concurrent update, idempotent retry và transaction rollback.
- [ ] Không tự chọn bản ghi đầu/cuối khi flat rows có customer fields mâu thuẫn.
- [ ] Biết dữ liệu chỉ chứa orders không khôi phục được khách không có đơn.
- [ ] Có kế hoạch migration/backfill, đối soát và cutover khi writes vẫn tiếp tục.
- [ ] Biết mở rộng sang `OrderItem` bằng FK và primary key phù hợp.
- [ ] Không tính tổng mặt hàng thành amount cuối cùng nếu thiếu thuế/phí/discount policy.
- [ ] Đo query-only và end-to-end riêng khi quyết định dùng chỉ mục.
- [ ] Biết truy vấn trả K bản ghi vẫn cần công việc O(K) để duyệt/serialize.
- [ ] Ghi seed, kích thước, phân bố key, build cost, runtime và độ phân tán số đo.
- [ ] Luôn kiểm output bằng oracle, không nhận kết quả nhanh nhưng sai.
- [ ] Có báo cáo chứa limitations và các invariant chưa được triển khai.

## Kết luận

**Chuẩn hóa quan hệ khách hàng–đơn hàng và truy vấn bằng chỉ mục** là bài thực hành cốt lõi của tư duy Data Oriented Programming: dữ liệu cần **biểu diễn đúng sự thật nghiệp vụ**, xác định danh tính và quan hệ bằng khóa ổn định, rồi mới tổ chức cấu trúc truy cập phù hợp với workload. Khi tách Customer và Order thành hai nguồn sự thật, hệ thống tránh được nhiều bất thường cập nhật, giữ được khách hàng chưa có đơn, và có thể xây các chỉ mục dẫn xuất để tra cứu mà không quét lại toàn bộ dữ liệu.

Trong lab này, decoder bảo vệ các invariant trước khi publish; primary maps tra theo ID, secondary index tra theo customer, danh sách sort ổn định giúp phân trang, còn SQL PK/FK/CHECK và transaction bảo vệ các quan hệ khi có nhiều writers. Chỉ mục được xây hoặc cập nhật từ **cùng một snapshot**, không bao giờ được phép tạo một “nguồn sự thật” khác với bảng Orders.

Hãy giữ nguyên thứ tự suy nghĩ: **chốt hợp đồng → chuẩn hóa → kiểm tính đúng → xây chỉ mục → đo trên workload thật → tối ưu thêm khi có bằng chứng**. AoS, SoA, xử lý theo lô và các kỹ thuật locality có thể được áp dụng ở bước cuối khi dữ liệu và phép truy vấn đã đúng; chúng không thay thế được tính duy nhất, khóa ngoại, phiên bản, bảo mật và quyền sở hữu dữ liệu.
