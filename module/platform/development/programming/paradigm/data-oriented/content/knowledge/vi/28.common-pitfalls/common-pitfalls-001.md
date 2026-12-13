# Đồng nhất định hướng dữ liệu với việc bỏ mọi đối tượng và kiểu dữ liệu

Trong chương **Lỗi thường gặp** của module **DATA_ORIENTED_PROGRAMMING**, một cách hiểu sai rất phổ biến là: *“Đã lập trình định hướng dữ liệu thì phải bỏ mọi object, class, interface, type, enum và thay tất cả bằng mảng số hoặc cấu trúc trần.”* Từ suy nghĩ này, nhóm phát triển có thể chuyển một mô hình nghiệp vụ dễ đọc thành những `number[]` không có tên trường, thay kiểu `Money` bằng một số nguyên không kèm đơn vị, hoặc xóa mọi validation với hy vọng chương trình sẽ nhanh hơn.

Kết quả thường đi ngược mục tiêu: **dữ liệu khó hiểu hơn, lỗi khó phát hiện hơn, quyền sở hữu trạng thái mơ hồ và hiệu năng chưa chắc cải thiện**. Lối tiếp cận có ích hơn là hỏi: *dữ liệu được biểu diễn theo hợp đồng nào, những phép biến đổi nào thực sự cần thiết, các consumer truy cập trường nào và cấu trúc nào phù hợp ở từng ranh giới?*

**Data-Oriented Programming (DOP)** hướng tới việc coi dữ liệu có cấu trúc rõ và các phép xử lý là những đối tượng thiết kế quan trọng; nhiều cách tiếp cận DOP ưu tiên biến đổi tường minh, hạn chế trạng thái ẩn và làm hợp đồng dễ quan sát. **Data-Oriented Design (DOD)** thường tập trung vào bố cục dữ liệu và mẫu truy cập thực tế của phần cứng — tính cục bộ, cache, batch, SoA, ECS, SIMD — khi cần hiệu năng. Hai hướng có điểm giao nhau nhưng **không đồng nhất**, và không hướng nào đưa ra quy tắc tổng quát “cấm mọi đối tượng và kiểu dữ liệu”.

**Mục tiêu học tập:** phân biệt *object, class, instance, value, type, schema, memory layout*; hiểu lợi ích của kiểu tường minh và runtime validation; nhận biết tác hại của các mảng vô danh hoặc dữ liệu `any`; thiết kế hàm xử lý thuần với DTO có kiểu; chọn AoS/SoA/ECS theo mẫu truy cập thay vì định kiến; xây ranh giới chuyển đổi có thể kiểm thử; và phân tích ví dụ TypeScript/Java cùng bài tập thực hành.

## 1. Nhầm lẫn cốt lõi: “định hướng dữ liệu” không phải “không được có object”

Những phát biểu sau **không tương đương**:

| Phát biểu | Đánh giá | Lý do |
|---|---|---|
| “Xem dữ liệu là hợp đồng tường minh” | Phù hợp DOP | Biết trường, kiểu, quan hệ và bất biến |
| “Tách phần xử lý khỏi đối tượng lưu trữ khi có ích” | Phù hợp DOP | Dễ kiểm thử và tái sử dụng phép biến đổi |
| “Tối ưu bố cục cho mẫu truy cập nóng” | Phù hợp DOD | Tránh đọc trường không dùng, cải thiện locality khi đo được |
| “Không dùng bất kỳ JavaScript object nào” | **Sai như một quy tắc chung** | Plain object/record vẫn là một cách chứa dữ liệu |
| “Cấm TypeScript type/Java record/enum” | **Sai** | Type làm miền giá trị và ràng buộc rõ hơn |
| “Đổi toàn bộ dữ liệu thành `number[]` sẽ nhanh hơn” | **Chưa có bằng chứng** | Lỗi semantic, conversion và cache có thể làm tệ hơn |
| “Mọi class đều là thiết kế OOP xấu” | **Sai** | Class có thể quản lý resource, invariants hoặc adapter rõ ràng |
| “Bỏ runtime validation vì đã có type” | **Sai** | Dữ liệu JSON/DB không được type-check ở runtime chỉ nhờ khai báo |

**Tiêu chí đúng không phải số lượng object**, mà là *mức độ tường minh của hợp đồng, tính đúng đắn, sự phù hợp của cấu trúc với thao tác và chi phí đã đo*.

Trong một hệ thống, việc dùng object để mô tả đơn hàng trên API, `Map` để tra cứu nhanh, `Float64Array` để xử lý hàng triệu giá trị và class để giữ kết nối database là lựa chọn **hoàn toàn có thể nhất quán** với tư duy định hướng dữ liệu.

## 2. Cần tách bốn khái niệm hay bị gọi chung là “đối tượng”

Từ “object” có nhiều nghĩa tùy ngôn ngữ và ngữ cảnh:

1. **Giá trị có tên trường:** `{ id: "A", amount: 100 }` trong JavaScript/TypeScript; `record` trong Java. Nó có thể chỉ đóng vai trò dữ liệu.
2. **Instance của class:** có thể mang trạng thái, method, identity, quyền truy cập và invariant. Có class hữu ích; có class quá ràng buộc dữ liệu với hành vi.
3. **Đối tượng được quản lý trong heap:** một khái niệm runtime/bộ nhớ. Bỏ cú pháp `class` không đồng nghĩa loại mọi heap allocation.
4. **Thiết kế hướng đối tượng:** cách phân chia trách nhiệm, encapsulation, inheritance, message dispatch... Không thể suy ra kiến trúc chỉ từ việc có từ khóa `object` hoặc `new`.

Ví dụ:

```ts
type Position = Readonly<{ x: number; y: number }>;

const position: Position = { x: 12, y: 34 };

function translate(
  p: Position,
  dx: number,
  dy: number
): Position {
  return { x: p.x + dx, y: p.y + dy };
}
```

Đây là **lập trình lấy dữ liệu làm đầu vào và đầu ra tường minh** dù dữ liệu được biểu diễn bằng object. Không có nghĩa mỗi object phải giữ hành vi phức tạp hay được cập nhật trong bộ nhớ tại chỗ.

**Ngược lại**, thay `Position` bằng mảng `[12,34]` không tự làm code “định hướng dữ liệu hơn”:

```ts
const positionWithoutContract = [12, 34];

// 12 là x hay y? Là mét, pixel hay kinh độ?
// Hàm xử lý phải dựa vào quy ước vị trí không nhìn thấy.
```

## 3. “Kiểu dữ liệu” cũng có nhiều lớp khác nhau

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Static type** | Công cụ biên dịch hỗ trợ ràng buộc và IDE | TypeScript `type Order`, Java `record Order` |
| **Runtime type** | Dạng dữ liệu tồn tại khi chạy | `typeof x`, Java runtime class |
| **Schema/hợp đồng wire** | Quy định JSON/Protobuf/DB nhận giá trị nào | `schemaVersion`, required fields, enum |
| **Domain value type** | Tên và bất biến theo nghiệp vụ | `Money`, `OrderId`, `Quantity` |
| **Representation type** | Cấu trúc dùng trong hot loop/storage | `Float64Array`, `Int32Array`, SoA, chunk |
| **Type tag/discriminant** | Phân biệt các biến thể dữ liệu hợp lệ | `kind: "created" | "cancelled"` |

Một hệ có thể **đồng thời** dùng tất cả những lớp trên, mỗi loại tại một ranh giới thích hợp. Không nên đưa một `Float32Array` nhị phân trực tiếp vào mọi API nghiệp vụ chỉ vì đó là representation của kernel hiệu năng.

### Đặc biệt với TypeScript

Các khai báo `type` và `interface` phục vụ type checking **trước khi chạy**; chúng không tạo runtime validator tự động. Viết `const order = JSON.parse(text) as Order` **không xác nhận** JSON đúng schema. Kết luận “DOP bỏ mọi type để chạy nhanh” còn thiếu cơ sở: nhiều kiểu TypeScript được xóa khi biên dịch và **không tự tạo chi phí kiểm tra runtime**.

### Đặc biệt với Java

`record`, `enum`, `sealed interface`, `class` vẫn là các cấu trúc có runtime semantics và allocation tùy hoàn cảnh; không nên đồng nhất chi phí của chúng. Với đoạn code chạy nóng, JVM có thể inline, scalar-replace hoặc escape-analyze trong những điều kiện cụ thể, nhưng **không được mặc định mọi object được loại allocation**. Đo bằng JMH/JFR khi đó thực sự là nút thắt.

## 4. Phân biệt DOP, DOD và OOP mà không dựng đối lập giả

Ba góc nhìn trả lời những câu hỏi khác nhau:

| Góc nhìn | Câu hỏi chính | Ví dụ lựa chọn |
|---|---|---|
| **DOP** | Dữ liệu biểu diễn điều gì? Hàm nhận gì và trả gì? | DTO có schema, pure functions, explicit result |
| **DOD** | Dữ liệu nào được đọc cùng nhau, với tần suất nào? | SoA cho vòng quét, batch, ECS chunk |
| **OOP** | Trách nhiệm và các invariant thuộc thành phần nào? | Resource-owning class, service boundary, strategy |

Đây không phải ba nhãn loại trừ lẫn nhau. Ví dụ một hệ thống thanh toán có thể:

- Dùng `Money`/`Order` dạng record bất biến để biểu diễn hợp đồng.
- Dùng hàm thuần để tính tổng và kiểm tra một phép biến đổi.
- Dùng class `OrderRepository` quản lý kết nối DB, transaction và lỗi hạ tầng.
- Dùng bảng cột để tổng hợp hàng triệu dòng trong một job analytics.
- Dùng object projection cho response JSON.

**Điều cần tránh** là gắn chặt mọi thuật toán vào một cây object mutable khó quan sát *khi* nó cản trở việc kiểm thử/tối ưu, **không phải loại bỏ cú pháp object trong toàn bộ ứng dụng**.

## 5. Triệu chứng của việc bỏ đối tượng và kiểu một cách máy móc

Một thiết kế đang đi lệch thường có dấu hiệu:

- Mọi hàm nhận `number[][]` và các comment như “cột 7 là status”.
- Hệ thống truyền `Record<string, any>` qua hàng chục lớp rồi mới phát hiện typo.
- Giá trị tiền, khoảng thời gian, entity ID, array index đều được viết thành `number` không có tên miền.
- Mọi trạng thái được mã hóa thành `0/1/2/3` không có enum/tag hoặc bảng mapping.
- Schema chỉ tồn tại trong trí nhớ của một người; không có validation hoặc version.
- Chỉ vì muốn “không OOP”, code chuyển sang một module có các biến toàn cục mutable.
- Một vòng xử lý nóng nhận data layout tối ưu, nhưng API ngoài cũng bị ép dùng offsets/buffers.
- Khi lỗi xảy ra, không biết `rows[i][3]` là amount, currency hay timestamp.

### Ví dụ phản mẫu

```ts
// [orderId, currencyCode, priceMinor, qty, deleted]
type RawRow = (number | string)[];

function totalBad(rows: RawRow[]): number {
  let total = 0;
  for (const row of rows) {
    if (row[4]) continue;
    total += Number(row[2]) * Number(row[3]);
  }
  return total;
}
```

Vấn đề:

1. `row[4]` phụ thuộc truthiness: `"false"` cũng là truthy.
2. `row[2]` có thể là chuỗi sai, tạo `NaN`; `Number()` không làm validation nghiệp vụ.
3. Chẳng ai kiểm tra tiền tệ nên có thể cộng USD với VND.
4. Không biết số tiền đang là đơn vị nhỏ nhất hay đơn vị chính.
5. Một schema mới chèn cột có thể làm đổi ý nghĩa tất cả offset.
6. Không có kiểm tra độ dài hay trạng thái bản ghi.

**Chuyển từ object sang tuple thô không chứng minh được bất cứ cải thiện hiệu năng nào**, trong khi mức độ rủi ro semantic đã tăng ngay từ ví dụ nhỏ.

## 6. Cách thay thế: dữ liệu có hình dạng rõ và xử lý tường minh

Xây một hợp đồng cho đơn hàng, không bắt dữ liệu phải sở hữu method:

```ts
type Currency = "VND" | "USD";

type OrderLine = Readonly<{
  sku: string;
  unitPriceMinor: number; // Số nguyên theo đơn vị nhỏ nhất.
  quantity: number;       // Số nguyên dương.
}>;

type OrderData = Readonly<{
  orderId: string;
  currency: Currency;
  lines: ReadonlyArray<OrderLine>;
}>;

type Money = Readonly<{
  currency: Currency;
  amountMinor: number;
}>;

function calculateOrderTotal(order: OrderData): Money {
  let total = 0;
  for (const line of order.lines) {
    const sub = line.unitPriceMinor * line.quantity;
    if (!Number.isSafeInteger(sub) || sub < 0) {
      throw new Error("Line subtotal out of safe range");
    }
    if (!Number.isSafeInteger(total + sub)) {
      throw new Error("Order total out of safe range");
    }
    total += sub;
  }
  return { currency: order.currency, amountMinor: total };
}
```

Hàm nhận một value và trả value mới:

```ts
const order: OrderData = {
  orderId: "order-17",
  currency: "VND",
  lines: [
    { sku: "book-1", unitPriceMinor: 200_000, quantity: 2 },
    { sku: "ship", unitPriceMinor: 0, quantity: 1 }
  ]
};

const result = calculateOrderTotal(order);
console.log(result);
// { currency: "VND", amountMinor: 400000 }
```

Điểm mạnh không nằm ở việc `OrderData` là object hay class. Điểm mạnh là:

- Field có **tên và đơn vị**.
- `Currency` giới hạn những mã được công bố ở type level.
- Hàm tính không lấy một global `currentCurrency` hay sửa đơn hàng ngầm.
- Số tiền được giữ theo **số nguyên minor units**; tránh dùng float thập phân tùy tiện cho tiền.
- Các phép toán có kiểm tra safe integer trước khi công bố kết quả.
- Không tính tổng các order khác tiền tệ thành một số vô danh.

**Điều kiện tiên quyết:** dữ liệu đến từ JSON/API phải được **validate** trước khi gọi hàm tính. Kiểu `OrderData` chỉ thể hiện hợp đồng cho đoạn code đã type-check, không biến giá trị chưa tin cậy thành hợp lệ.

## 7. Runtime validation mới tạo ranh giới tin cậy

Trong TypeScript, `JSON.parse` thường trả dữ liệu được type là `any` ở nhiều API; nếu ép kiểu ngay, có thể bỏ qua toàn bộ runtime contract. Hãy coi input là `unknown` và chuyển thành DTO đã validate.

```ts
const MAX_LINES = 10_000;
const MAX_QTY = 100_000;

function isPlainRecord(x: unknown): x is Record<string, unknown> {
  if (x === null || typeof x !== "object" ||
      Array.isArray(x)) return false;
  const proto = Object.getPrototypeOf(x);
  return proto === Object.prototype || proto === null;
}

function hasOnlyKeys(
  x: Record<string, unknown>,
  allowed: ReadonlyArray<string>
): boolean {
  return Object.keys(x).every((key) => allowed.includes(key));
}

function token(value: unknown, name: string): string {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(value)) {
    throw new Error(name + ": invalid identifier");
  }
  return value;
}

function parseOrder(value: unknown): OrderData {
  if (!isPlainRecord(value) ||
      !hasOnlyKeys(value, ["orderId", "currency", "lines"])) {
    throw new Error("Invalid order object");
  }
  const orderId = token(value.orderId, "orderId");
  if (value.currency !== "VND" && value.currency !== "USD") {
    throw new Error("Unsupported currency");
  }
  if (!Array.isArray(value.lines) ||
      value.lines.length > MAX_LINES) {
    throw new Error("Invalid lines length");
  }

  const lines: OrderLine[] = [];
  for (let i = 0; i < value.lines.length; i++) {
    // Sparse JS array có hole khác một phần tử hợp lệ.
    if (!Object.prototype.hasOwnProperty.call(value.lines, i)) {
      throw new Error("Sparse lines array not allowed");
    }
    const row: unknown = value.lines[i];
    if (!isPlainRecord(row) ||
        !hasOnlyKeys(row, ["sku", "unitPriceMinor", "quantity"])) {
      throw new Error("Invalid order line");
    }
    const sku = token(row.sku, "sku");
    if (typeof row.unitPriceMinor !== "number" ||
        !Number.isSafeInteger(row.unitPriceMinor) ||
        row.unitPriceMinor < 0 ||
        Object.is(row.unitPriceMinor, -0)) {
      throw new Error("Invalid unit price");
    }
    if (typeof row.quantity !== "number" ||
        !Number.isSafeInteger(row.quantity) ||
        row.quantity <= 0 || row.quantity > MAX_QTY) {
      throw new Error("Invalid quantity");
    }
    lines.push({
      sku,
      unitPriceMinor: row.unitPriceMinor,
      quantity: row.quantity
    });
  }
  return { orderId, currency: value.currency, lines };
}
```

**Hợp đồng ví dụ:** cho phép đơn hàng rỗng (tổng bằng 0), miễn ID/mã tiền tệ hợp lệ; không cho phép line có `quantity=0` hay `unitPriceMinor` âm; từ chối key lạ để dễ phát hiện schema drift. Nếu domain đòi ít nhất một dòng, bổ sung `lines.length > 0` và test tương ứng. Không tự thay đổi policy chỉ để tránh một trường hợp biên.

Lưu ý parser này là **ví dụ đơn giản**: với nguồn `JSON.parse`, object có dữ liệu thông thường; còn object tùy ý từ một Proxy/getter độc hại có thể có side effect khi đọc field. Hệ thống production có thể dùng schema library đã kiểm chứng, giới hạn kích thước payload **trước khi parse**, phân loại lỗi và giới hạn CPU/memory. Việc dùng object **không cản trở** thiết kế ranh giới an toàn.

## 8. Kiểm thử hợp đồng kiểu dữ liệu và xử lý

Các ví dụ trong phần TypeScript có thể đặt cùng một module và sử dụng `node:assert/strict`:

```ts
import assert from "node:assert/strict";

const valid = parseOrder({
  orderId: "order-17",
  currency: "VND",
  lines: [
    { sku: "book-1", unitPriceMinor: 200_000, quantity: 2 },
    { sku: "ship", unitPriceMinor: 0, quantity: 1 }
  ]
});

assert.deepStrictEqual(calculateOrderTotal(valid), {
  currency: "VND",
  amountMinor: 400_000
});
assert.deepStrictEqual(calculateOrderTotal(
  parseOrder({ orderId: "empty-1", currency: "USD", lines: [] })
), { currency: "USD", amountMinor: 0 });

assert.throws(() => parseOrder({
  orderId: "bad-1", currency: "VND",
  lines: [{ sku: "x", unitPriceMinor: -1, quantity: 1 }]
}));
assert.throws(() => parseOrder({
  orderId: "bad-2", currency: "VND",
  lines: [{ sku: "x", unitPriceMinor: 10, quantity: 0 }]
}));
assert.throws(() => parseOrder({
  orderId: "bad-3", currency: "EUR", lines: []
}));
assert.throws(() => parseOrder({
  orderId: "bad-4", currency: "VND", lines: [], unexpected: true
}));
assert.throws(() => calculateOrderTotal({
  orderId: "overflow",
  currency: "VND",
  lines: [{
    sku: "x",
    unitPriceMinor: Number.MAX_SAFE_INTEGER,
    quantity: 2
  }]
}));
```

**Hai mức kiểm tra khác nhau:** parser đảm bảo input đúng schema/miền; hàm nghiệp vụ đảm bảo phép tính không tràn miền an toàn. Kiểm thử cả hai giúp thay đổi storage/layout mà không phá semantics. Nếu đối tác gửi giá trị lớn hơn giới hạn `number` an toàn, cần một representation khác (ví dụ decimal string + `bigint`, với quy tắc serialization rõ), không chỉ bỏ type và hy vọng phép cộng đúng.

## 9. Discriminated union tốt hơn “mảng các mã trạng thái”

Khi dữ liệu có nhiều biến thể, cách đơn giản là gắn **discriminant** thay vì để những vị trí trong mảng mang ý nghĩa theo “mode” ẩn:

```ts
type OrderEvent =
  | Readonly<{
      kind: "created";
      orderId: string;
      total: Money;
    }>
  | Readonly<{
      kind: "cancelled";
      orderId: string;
      reason: string;
    }>
  | Readonly<{
      kind: "shipped";
      orderId: string;
      trackingCode: string;
    }>;

function assertNever(value: never): never {
  throw new Error("Unhandled event: " + JSON.stringify(value));
}

function formatEvent(event: OrderEvent): string {
  switch (event.kind) {
    case "created":
      return event.orderId + ": " +
        event.total.amountMinor + " " + event.total.currency;
    case "cancelled":
      return event.orderId + " cancelled: " + event.reason;
    case "shipped":
      return event.orderId + " shipped " + event.trackingCode;
    default:
      return assertNever(event);
  }
}
```

Khi thêm `kind: "returned"` vào union mà chưa xử lý nó, TypeScript có thể báo lỗi ở `assertNever` trong đường code type-check đầy đủ. **Đây là lợi ích của kiểu dữ liệu, không phải trở ngại cho DOP.**

Ở ranh giới mạng/file, vẫn cần runtime validation để từ chối `kind` lạ, thiếu field hoặc field sai type. Discriminated union không thay thế parser; nó giúp **đoạn xử lý đã được validate** an toàn và dễ duy trì hơn.

## 10. Giá trị và danh tính không phải một

Một plain object có thể được dùng như **giá trị**: quan tâm nội dung của nó. Một thực thể nghiệp vụ còn có **danh tính**: hai bản ghi cùng nội dung không nhất thiết là cùng order hoặc entity.

```ts
const a = { x: 1, y: 2 };
const b = { x: 1, y: 2 };

console.log(a === b); // false: khác tham chiếu JS.
console.log(a.x === b.x && a.y === b.y); // true: cùng giá trị.
```

Trong ECS, **index của slot** còn không phải định danh thực thể dài hạn. Khi compact/swap-remove, một entity có thể đổi offset; ID hoặc handle có generation giữ logic nhận dạng. Trong persistence hoặc serialization sang world khác, có thể cần **persistent ID** riêng thay vì lưu nguyên runtime slot/generation.

**Hàm thuần** có thể biến đổi giá trị mà không cần identity; **entity store** có thể quản lý ID, version và quyền cập nhật. Không thể thay thế cả hai bằng một `number` trần rồi coi đó là đơn giản hóa an toàn.

## 11. Java records: có object nhưng vẫn làm hợp đồng tường minh

Java 17 có `record` giúp biểu diễn những kiểu dữ liệu nhỏ có tên trường. Ví dụ dưới tự chứa, có thể lưu thành `OrderExample.java`. Nó cho thấy **không có xung đột bắt buộc** giữa dùng class/record và thiết kế hàm xử lý tách khỏi dữ liệu.

```java
import java.util.List;
import java.util.Objects;

public final class OrderExample {
    enum Currency { VND, USD }

    record Line(String sku, long unitMinor, int quantity) {
        Line {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku");
            }
            if (unitMinor < 0 || quantity <= 0) {
                throw new IllegalArgumentException("price/qty");
            }
        }
    }

    record Order(
        String id,
        Currency currency,
        List<Line> lines
    ) {
        Order {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("orderId");
            }
            Objects.requireNonNull(currency, "currency");
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
        }
    }

    record Money(Currency currency, long minorUnits) {}

    static Money total(Order order) {
        long sum = 0;
        for (Line line : order.lines()) {
            long sub = Math.multiplyExact(
                line.unitMinor(), line.quantity()
            );
            sum = Math.addExact(sum, sub);
        }
        return new Money(order.currency(), sum);
    }

    public static void main(String[] args) {
        Order order = new Order(
            "order-17",
            Currency.VND,
            List.of(
                new Line("book-1", 200_000L, 2),
                new Line("ship", 0L, 1)
            )
        );
        System.out.println(total(order));
        // Money[currency=VND, minorUnits=400000]
    }
}
```

Những điểm cần nhìn:

- `Order` và `Line` là **object**, nhưng đại diện cho dữ liệu có hợp đồng rõ, không chứa kết nối DB hoặc mạng.
- `List.copyOf` tạo một snapshot của **cấu trúc danh sách** và từ chối phần tử null; `Line` là record chỉ giữ primitive/chuỗi nên ví dụ không có field mutable bên trong cần sao chép sâu.
- `Math.multiplyExact/addExact` bảo vệ khỏi overflow `long`; nếu business cần miền lớn hơn 64-bit, phải chọn kiểu khác.
- `total` là hàm xử lý tường minh, không cần thay đổi các record.
- Java object có runtime costs tùy workload. Ví dụ minh họa **tính dễ hiểu và correctness**, không tuyên bố nó nhanh hơn hay chậm hơn SoA.

**Không đồng nhất record với “deep immutable” tổng quát.** Record giữ các field final, nhưng một record chứa `byte[]`, `List` các object mutable hoặc một `Map` mutable vẫn có thể lộ mutation nội bộ. Cần defensive copy/ownership theo hợp đồng.

## 12. Class hữu ích ở ranh giới tài nguyên và hạ tầng

Không phải mọi thành phần nên biến thành “hàm thuần” một cách gượng ép. Kết nối database, transaction, clock, file handle hoặc queue có **vòng đời** và side effects cần được quản lý. Một class nhỏ có thể làm việc đó rõ ràng:

```ts
interface OrderStore {
  find(orderId: string): Promise<OrderData | null>;
  save(order: OrderData): Promise<void>;
}

class OrderService {
  constructor(private readonly store: OrderStore) {}

  async totalById(orderId: string): Promise<Money | null> {
    const order = await this.store.find(orderId);
    if (order === null) return null;
    return calculateOrderTotal(order);
  }
}
```

`OrderService` có dependency tường minh qua constructor; phép tính nằm ở `calculateOrderTotal` và có thể test không cần database. Nếu `OrderStore` là một adapter đọc SQL/HTTP, nó cần xử lý transaction, decode và validation theo đường dữ liệu của hệ thống.

**Lựa chọn đúng không phải “class hay không class”**. Đó là **tách vùng side effects khỏi phép biến đổi thuần**, giảm trạng thái ẩn, xác định ownership và làm dữ liệu có schema rõ.

## 13. Không nhầm “dữ liệu có kiểu” với “mô hình object quá cồng kềnh”

Một hệ thống OOP có thể có một object `Order` ôm đủ trách nhiệm:

```text
Order
 ├── state và các collection mutable
 ├── kết nối database / network
 ├── hàm kiểm tra quyền
 ├── hàm tính giá và thuế
 ├── cache giá trị tính trước
 ├── định dạng JSON / UI
 └── gửi email / audit
```

Vấn đề ở đây không phải **có kiểu `Order`**; vấn đề là **một object trộn dữ liệu, xử lý và side effects** khiến kết quả khó tái lập, dễ thay đổi ngầm và khó tái sử dụng.

Một thiết kế tách lớp trách nhiệm:

```mermaid
flowchart LR
    I["Input JSON / database"] --> V["Parse + validate"]
    V --> D["OrderData có schema rõ"]
    D --> P["Hàm tính giá thuần"]
    P --> R["Money / PricingResult"]
    R --> A["Adapter: DB, HTTP, UI, audit"]
    D --> X["Adapter bố trí dữ liệu cho batch nếu cần"]
    X --> K["Kernel SoA / query / aggregation"]
    K --> R
```

Các adapter có thể là class, function hoặc module tùy công nghệ. **Đừng chuyển toàn bộ kiến trúc sang một dạng class phức tạp khác chỉ để tránh class cũ.** Cân nhắc chi phí thay đổi và khả năng kiểm tra được mỗi bước.

## 14. Kiểu dữ liệu còn giúp diễn đạt invariant nghiệp vụ

Một giá trị `number` đơn thuần không nói rõ:

- Nó là tiền, khoảng cách, epoch milliseconds, index hay entity ID?
- Có được âm hay không?
- Có là số nguyên an toàn hay cho phép số thực?
- Hai giá trị có cùng đơn vị không?
- Giá trị có thuộc một currency hoặc schema version cụ thể không?

Nếu xử lý bằng số trần ở mọi tầng, những câu hỏi đó biến thành *quy ước bất thành văn*. DOP nên làm các ràng buộc quan trọng **dễ thấy trong model và ranh giới**.

### Type branding giúp phát hiện trộn miền ở compile time

```ts
declare const orderIdBrand: unique symbol;
declare const entityIdBrand: unique symbol;

type OrderId = string & { readonly [orderIdBrand]: true };
type EntityId = string & { readonly [entityIdBrand]: true };

function parseOrderId(input: unknown): OrderId {
  if (typeof input !== "string" ||
      !/^order-[A-Za-z0-9_-]+$/.test(input)) {
    throw new Error("Invalid OrderId");
  }
  return input as OrderId;
}

function findOrder(id: OrderId): string {
  return id;
}

const orderKey = parseOrderId("order-123");
findOrder(orderKey); // Hợp lệ.

// findOrder("order-123"); // TypeScript có thể báo lỗi ở compile time.
// findOrder(entityKey);   // EntityId không phải OrderId.
```

**Giới hạn:** brand trong ví dụ là đặc tính **static type**, không phải một tag hiện hữu trên runtime string. Có thể dùng `as OrderId` để lách kiểm tra; dữ liệu từ mạng phải luôn đi qua parser/trusted constructor. Brand hữu ích để tránh trộn các ID trong **đoạn code đã type-check**, không thay thế authorization hoặc runtime schema.

### Dùng wrapper object khi nó làm invariant rõ hơn

Không nhất thiết mọi type chỉ là alias. Một domain có thể cần `DurationMs`, `Latitude` hoặc `Money` được tạo qua smart constructor/validator; object hoặc record là lựa chọn hợp lý nếu nó ngăn dùng giá trị không hợp lệ. Quyết định kiểu dữ liệu phải dựa vào **lỗi nào cần phòng tránh**, không dựa vào quy tắc “ít object là tốt”.

## 15. DOD chọn bố cục dựa trên mẫu truy cập, không dựa vào khẩu hiệu

Trong DOD, cách đặt dữ liệu phụ thuộc những thao tác thường chạy:

| Mẫu truy cập | Cấu trúc có thể phù hợp | Vì sao |
|---|---|---|
| Hiển thị một đơn hàng đầy đủ | Object/record dạng AoS | Các field được dùng cùng nhau |
| Đọc một order theo ID | Map/index/DB query | Truy cập theo khóa thay vì quét toàn bộ |
| Quét vị trí của 1 triệu thực thể | SoA/chunk các cột hot | Giảm kéo theo field lạnh |
| Xử lý log liên tiếp | Batch/columnar projection | Tiết kiệm dispatch và đọc trường chọn lọc |
| Cập nhật nhiều field của một entity | AoS/chunk theo archetype có thể hợp lý | Các field có thể được truy cập cùng nhau |
| Mật độ rất thưa, tập ID rộng | Sparse set/hash map/danh sách index | Tránh mảng có kích thước theo max ID |
| Phép tổng hợp dữ liệu lịch sử | SQL/columnar storage/index | Chuyển computation tới công cụ phù hợp |

**Không có một representation tốt cho mọi thao tác.** Một dữ liệu thường có nhiều *views*: DTO cho API, index cho lookup, bảng/cột cho analytics, archetype chunk cho simulation.

Ví dụ một tập đơn hàng được xử lý theo từng ID không nhất thiết nên chuyển sang SoA. Việc tạo 10 cột chỉ để lấy một order là chi phí không có lợi; ngược lại, một vòng quét hàng triệu `value` có thể được cải thiện nếu không phải đọc/chạm những object và field không cần thiết.

## 16. AoS và SoA: biến đổi biểu diễn, không xóa khái niệm dữ liệu

Xét các thực thể chuyển động 2D. Biểu diễn AoS có schema tường minh:

```ts
type Particle = Readonly<{
  entityId: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
}>;

function moveAoS(
  particles: ReadonlyArray<Particle>,
  deltaSeconds: number
): Particle[] {
  if (!Number.isFinite(deltaSeconds) || deltaSeconds < 0) {
    throw new Error("Invalid deltaSeconds");
  }
  return particles.map((p) =>
    p.active ? {
      ...p,
      x: p.x + p.vx * deltaSeconds,
      y: p.y + p.vy * deltaSeconds
    } : p
  );
}
```

Đây là một hàm xử lý tường minh theo DOP. Đối với một simulation có hàng triệu thực thể, có thể chuẩn bị representation SoA:

```text
AoS (mỗi record chứa các field):
  [id,x,y,vx,vy,active], [id,x,y,vx,vy,active], ...

SoA (các field nằm trong cột liên tục):
  ids    = [ id0, id1, id2, ... ]
  x      = [  x0,  x1,  x2, ... ]
  y      = [  y0,  y1,  y2, ... ]
  vx     = [ vx0, vx1, vx2, ... ]
  vy     = [ vy0, vy1, vy2, ... ]
  active = [   1,   0,   1, ... ]
```

SoA vẫn có **một schema rõ ràng**, chỉ khác cách bố trí:

```ts
type ParticleColumns = Readonly<{
  entityIds: Int32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  active: Uint8Array;
}>;

function particlesToColumns(
  particles: ReadonlyArray<Particle>
): ParticleColumns {
  const n = particles.length;
  const data: ParticleColumns = {
    entityIds: new Int32Array(n),
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
    active: new Uint8Array(n)
  };
  for (let i = 0; i < n; i++) {
    const p = particles[i];
    if (!Number.isSafeInteger(p.entityId) ||
        p.entityId < 0 || p.entityId > 2_147_483_647 ||
        typeof p.active !== "boolean" ||
        ![p.x, p.y, p.vx, p.vy].every(Number.isFinite)) {
      throw new Error("Invalid particle");
    }
    data.entityIds[i] = p.entityId;
    data.x[i] = p.x;
    data.y[i] = p.y;
    data.vx[i] = p.vx;
    data.vy[i] = p.vy;
    data.active[i] = p.active ? 1 : 0;
  }
  return data;
}
```

Đoạn này cố ý dùng `Float64Array` để giữ precision tương đương `number` của TypeScript trong phép tính mẫu. Nếu dùng `Float32Array`, phải **định nghĩa lại hợp đồng sai số**, không tuyên bố round-trip của mọi số binary64 chính xác.

### Kernel theo cột

```ts
function moveColumns(
  input: ParticleColumns,
  deltaSeconds: number
): ParticleColumns {
  if (!Number.isFinite(deltaSeconds) || deltaSeconds < 0) {
    throw new Error("Invalid deltaSeconds");
  }
  const n = input.x.length;
  if ([input.entityIds, input.y, input.vx, input.vy, input.active]
       .some((col) => col.length !== n)) {
    throw new Error("Column lengths differ");
  }

  const nextX = input.x.slice();
  const nextY = input.y.slice();
  for (let i = 0; i < n; i++) {
    if (input.active[i] !== 1) {
      if (input.active[i] !== 0) {
        throw new Error("Invalid active mask");
      }
      continue;
    }
    nextX[i] = input.x[i] + input.vx[i] * deltaSeconds;
    nextY[i] = input.y[i] + input.vy[i] * deltaSeconds;
  }
  return { ...input, x: nextX, y: nextY };
}

function columnsToParticles(data: ParticleColumns): Particle[] {
  const n = data.x.length;
  if ([data.entityIds, data.y, data.vx, data.vy, data.active]
        .some((col) => col.length !== n)) {
    throw new Error("Column lengths differ");
  }
  const out: Particle[] = [];
  for (let i = 0; i < n; i++) {
    if (data.active[i] !== 0 && data.active[i] !== 1) {
      throw new Error("Invalid active mask");
    }
    out.push({
      entityId: data.entityIds[i],
      x: data.x[i], y: data.y[i],
      vx: data.vx[i], vy: data.vy[i],
      active: data.active[i] === 1
    });
  }
  return out;
}
```

**Điểm cần phân biệt:** `moveColumns` là một hàm tạo **hai buffer vị trí mới** và tái sử dụng các cột bất biến theo hợp đồng của input. Nó phù hợp ví dụ value-oriented, nhưng có **chi phí copy**. Một kernel tối ưu thực tế có thể cập nhật buffer owned in-place hoặc double-buffer có barrier; phải nêu quyền sở hữu và điều kiện đồng thời, không âm thầm đổi semantics.

### Test tương đương

```ts
const demoParticles: Particle[] = [
  { entityId: 7, x: 1, y: 2, vx: 4, vy: 6, active: true },
  { entityId: 42, x: 3, y: 5, vx: 9, vy: 9, active: false },
  { entityId: 99, x: -2, y: 8, vx: -1, vy: 2, active: true }
];

const movedObject = moveAoS(demoParticles, 0.5);
const movedColumns = columnsToParticles(
  moveColumns(particlesToColumns(demoParticles), 0.5)
);
assert.deepStrictEqual(movedColumns, movedObject);
assert.deepStrictEqual(demoParticles[1], {
  entityId: 42, x: 3, y: 5, vx: 9, vy: 9, active: false
});

assert.deepStrictEqual(
  columnsToParticles(moveColumns(particlesToColumns([]), 0.5)),
  []
);
```

**Không dùng `sum(x)` làm phép so duy nhất**. Hai entity có thể bị tráo vị trí nhưng tổng x vẫn bằng nhau. Test cần so theo **ID, tập field và thứ tự khi thứ tự là một phần contract**.

## 17. Typed arrays là kiểu dữ liệu, không phải việc “bỏ type”

Những cấu trúc như `Float64Array`, `Int32Array`, `Uint8Array` bản thân đã mang **ràng buộc biểu diễn**:

- `Int32Array` lưu số nguyên signed 32-bit; **không** giữ nguyên mọi số nguyên an toàn JavaScript.
- `Float32Array` làm tròn từ binary64 về binary32.
- `Uint8Array` có miền mỗi phần tử 0–255 và phù hợp một số mask/buffer.
- `BigInt64Array` lưu signed 64-bit, cần logic `bigint` và quy tắc JSON riêng.
- `DataView` diễn đạt byte offset, endian và các kiểu số nhị phân cụ thể.

Chúng giúp bố trí dữ liệu sát phần cứng nhưng **không tự diễn đạt ngữ nghĩa** như “đơn vị tiền”, “ID của entity”, “nhiệt độ Celsius” hay “thời điểm UTC”. Vì vậy nên có **hai lớp**:

```text
Domain schema / contract
  Particle, Money, OrderId, UTC timestamp
            |
            | validate + map
            v
Storage / kernel schema
  Float64Array, Uint8Array, chunk offsets
            |
            | process
            v
Domain result / projection
```

Một mảng `Float64Array` không chứa tên trường hoặc đơn vị trong chính các byte. **Tên và invariant có thể được giữ bằng type wrapper, module API, schema metadata và test**, thay vì để mọi caller tự đoán index.

### Phản ví dụ: ID bị cắt khi nhét vào Int32Array

```ts
const largeId = 2 ** 32 + 1;
const ids = Int32Array.of(largeId);
console.log(ids[0]); // 1, KHÔNG còn là 4294967297.
```

Nếu entity ID của hệ thống lớn hơn miền int32, dùng `Int32Array` mà không mapping là **mất danh tính**. Có thể dùng ID lookup/mapping tới index dày, `BigInt64Array` với giới hạn rõ, hoặc key dạng string trong một lớp khác. “Bỏ mọi type” không làm byte lưu trữ tự trở nên an toàn.

## 18. DOP không có nghĩa mọi hàm đều phải tạo object mới

Một nguyên tắc hữu ích là làm **quyền thay đổi dữ liệu và side effect tường minh**, chứ không phải bắt buộc mọi operation đều clone hàng triệu phần tử.

Hai API khác nhau nhưng đều có thể hợp lý:

```ts
type ReadonlyPosition = Readonly<{ x: number; y: number }>;

// Value transformation: không sửa input.
function moved(p: ReadonlyPosition, dx: number): ReadonlyPosition {
  return { x: p.x + dx, y: p.y };
}

// Mutation có hợp đồng: caller cấp và sở hữu buffer.
function moveOwnedBuffer(
  x: Float64Array,
  velocityX: Float64Array,
  dt: number
): void {
  if (x.length !== velocityX.length ||
      !Number.isFinite(dt)) {
    throw new Error("Invalid buffer input");
  }
  for (let i = 0; i < x.length; i++) {
    x[i] += velocityX[i] * dt;
  }
}
```

**Hàm thứ hai có side effect**, nhưng nó được công bố qua tên, tham số và contract; có thể là giải pháp thích hợp cho hot loop nếu một worker sở hữu buffer và không có reader đồng thời. Cần test tính đúng, overflow/NaN theo miền, thời điểm release và quy tắc công bố snapshot.

Điều cần tránh là:

- Một helper tưởng như thuần nhưng sửa shared buffer ở nơi khác.
- Một cache/static global lưu kết quả lần trước không có version.
- Hai worker cùng ghi một chunk mà không có ownership hoặc synchronization.
- Một `subarray` trông như snapshot nhưng vẫn chia sẻ backing buffer.

**Mutation ẩn gây khó kiểm soát; mutation tường minh, có ownership, vẫn có chỗ đứng trong thiết kế lấy dữ liệu làm trung tâm.**

## 19. Alias và thời gian sống: object/array nào cũng có rủi ro

Không phải chỉ object/class mới có aliasing. Typed array có `subarray` chia sẻ bộ nhớ:

```ts
const backing = new Float64Array([10, 20, 30, 40]);
const alias = backing.subarray(1, 3);
const snapshot = backing.slice(1, 3);

backing[1] = 99;
console.log(alias[0]);    // 99: view chia sẻ backing buffer.
console.log(snapshot[0]); // 20: copy độc lập.
```

Với object JavaScript, hai biến cũng có thể cùng tham chiếu một giá trị mutable. Với ECS/chunk, một index/view cũ có thể trỏ nhầm entity sau swap-remove. **Loại bỏ class không loại bỏ aliasing**, mà đôi khi làm contract về ownership ít rõ hơn.

### Chọn một chính sách ownership

| Chính sách | Ý nghĩa | Chi phí/rủi ro |
|---|---|---|
| Dữ liệu immutable theo hợp đồng | Nhiều reader an toàn về mặt logic | Có thể cần copy hoặc persistent structure |
| Mutable owned buffer | Một owner duy nhất tại một thời điểm | Cần lease/barrier/version khi đổi owner |
| Double buffering | Read snapshot A, write snapshot B rồi swap | Thêm footprint và đồng bộ |
| Shared atomic buffer | Truy cập đồng thời theo protocol | Khó kiểm thử, cần memory model phù hợp |
| Copy on boundary | Adapter sở hữu bản sao độc lập | CPU và allocation tăng |

**Một mô hình DOP có kiểu rõ giúp ghi những quy tắc này**, trong khi raw pointer/index không kèm hợp đồng có thể làm lỗi khó truy.

## 20. ECS không loại bỏ entity/component types

Trong **Entity–Component–System (ECS)**:

- **Entity** là danh tính logic, thường được biểu diễn bằng ID/handle.
- **Component** là tập dữ liệu thuộc một ý nghĩa (Position, Velocity, Health...).
- **System** là phép xử lý tập entity/component tương ứng.
- **Archetype/chunk/sparse set** là lựa chọn bố trí và tra cứu để xử lý nhanh.

ECS không nói rằng mọi component phải là `number[]` không tên. Một thiết kế có thể mô tả:

```ts
type PositionComponent = Readonly<{ x: number; y: number }>;
type VelocityComponent = Readonly<{ vx: number; vy: number }>;

type EntityHandle = Readonly<{
  worldId: string;
  index: number;
  generation: number;
}>;
```

Ở ranh giới API, type rõ giúp tránh nhầm `Position.x` với `Velocity.vx` hoặc bỏ qua generation của entity. Trong hot loop, runtime có thể lưu các component dưới dạng typed arrays và chunk theo archetype. **Kiểu logic và layout vật lý không nhất thiết trùng nhau**.

### Phản mẫu: dùng dense index làm entity identity

```text
Trước xóa:
  slot 0 -> Entity 7
  slot 1 -> Entity 42
  slot 2 -> Entity 9001

Xóa slot 1 bằng swap-remove:
  slot 0 -> Entity 7
  slot 1 -> Entity 9001

Giữ index=1 như "Entity 42" → đọc nhầm Entity 9001.
```

Giải pháp gồm mapping entity→dense offset, generation/version để phát hiện stale handle và persistent ID riêng khi serialize qua world. Việc chỉ lưu `number` không kèm loại định danh có thể làm lỗi này trầm trọng hơn.

## 21. SIMD và batch cũng cần hợp đồng type và layout

SIMD có thể xử lý nhiều lane cùng lúc, nhưng việc vector hóa phụ thuộc:

- Kiểu phần tử: `float32`, `float64`, `int32`... và width.
- Độ liên tục/stride, alignment, khả năng gather/scatter.
- Mask và cách xử lý lane inactive.
- Numeric semantics, overflow, floating-point rounding.
- Tail khi `N` không chia hết vector width.
- Compiler/ISA/runtime thực tế.

Chuyển từ `number` sang `Float32Array` có thể tăng cơ hội xử lý vector hoặc giảm memory bandwidth, **nhưng làm thay đổi precision**; đây là quyết định **hợp đồng dữ liệu**, không chỉ tối ưu “xóa type”.

```ts
const exactInBinary64 = 0.1;
const representedAsFloat32 = Math.fround(exactInBinary64);
console.log(exactInBinary64 === representedAsFloat32); // false.
```

Một bộ test phải có `N=0,1,W-1,W,W+1` (với W là vector width **thực tế**), mask sparse/dense, giá trị biên và so với scalar reference. Cần kiểm tra code máy/benchmark nếu muốn khẳng định compiler đã vector hóa. **Tên SoA hay một vòng không có `if` không tự chứng minh có SIMD**.

## 22. Serializing raw buffer không giống serializing domain schema

Một object `Money` có currency và amount là một **giá trị miền**. Hai cách serialize sau không mang cùng bảo đảm:

```ts
const domainMoney: Money = {
  currency: "USD",
  amountMinor: 12345
};

const goodWireValue = JSON.stringify({
  schemaVersion: 1,
  currency: domainMoney.currency,
  amountMinor: domainMoney.amountMinor
});

// Một số nguyên 12345 trong buffer không ghi được currency,
// schemaVersion hay quy tắc endian nếu không có protocol.
const rawAmount = new BigInt64Array([12345n]);

console.log(goodWireValue);
console.log(rawAmount[0]); // 12345n.
```

**Cả hai cách biểu diễn có thể hữu ích**: DTO JSON phục vụ API tương tác, binary buffer phục vụ xử lý/lưu trữ hiệu năng. Nhưng binary protocol cần định nghĩa version, endianness, width, alignment, null/presence, mapping currency và validation. Chỉ truyền các bytes trần mà không có schema là chuyển **kiến thức miền từ type sang một quy ước không được công bố**, không phải tối ưu dữ liệu đáng tin.

### Lưu ý về `BigInt`

`JSON.stringify` mặc định không serialize `bigint` như `number` thông thường. Nếu dùng `BigInt64Array` để giữ số nguyên 64-bit, adapter phải quy định cách chuyển thành chuỗi decimal hoặc binary wire, cách parse và giới hạn. Kiểu tĩnh rõ ràng giúp **không vô tình làm tròn ID hoặc tiền lớn** khi đi qua `number`.

## 23. Tiến hóa schema sẽ khó hơn nếu bỏ tên trường và version

Khi một nhóm chuyển hết dữ liệu thành mảng không đặt tên:

```text
V1: [id, amountMinor, timestamp]
V2: [id, currency, amountMinor, timestamp]
```

Mã đọc V1 có thể tiếp tục lấy `row[1]` làm tiền, nhưng với V2 `row[1]` lại là currency. Nếu cả hai là số hoặc chuỗi có thể ép kiểu, lỗi có thể **không ném exception** mà tạo output sai.

Một contract có schema version và field tên rõ:

```ts
type WireV1 = Readonly<{
  schemaVersion: 1;
  id: string;
  amountMinor: number;
}>;

type WireV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  currency: Currency;
  amountMinor: number;
}>;

type WireOrder = WireV1 | WireV2;

function readCurrency(value: WireOrder): Currency | null {
  if (value.schemaVersion === 2) return value.currency;
  // V1 không đủ dữ liệu để suy ra currency!
  return null;
}
```

Ví dụ này chỉ minh họa **phân biệt các phiên bản**. Ở input wire từ bên ngoài, phải validate schemaVersion/field types trước khi coi dữ liệu là `WireOrder`. Nếu V1 không lưu currency, migration đúng cần bảng tra cứu lịch sử hoặc giải quyết thiếu dữ liệu; **không được bịa currency** để ép schema mới.

**Lớp mapping riêng** giúp một hot kernel tiếp tục dùng layout của nó mà không khiến mọi client phải biết chi tiết offset và version storage.

## 24. Type rõ cũng giúp quan sát và chẩn đoán lỗi

Khi production báo lỗi:

```text
Error:
  index=5, value=-100, result=NaN
```

thông tin ấy chưa đủ để biết `index=5` là field nào, giá trị đến từ đâu hay vì sao invalid. Một lỗi có cấu trúc:

```text
INVALID_ORDER_LINE
  orderId=order-17
  lineIndex=5
  field=unitPriceMinor
  reason=NEGATIVE_PRICE_NOT_ALLOWED
  schemaVersion=2
  source=orders-api
```

dễ xử lý hơn nhiều. Các tên này đến từ **hợp đồng dữ liệu**, không phải do một cây class lớn.

Với hệ có nhiều client/version, ghi **schema version, run ID và field/path** còn hỗ trợ:

- Tìm nguồn dữ liệu bị sai.
- Đối chiếu phép migrate và wire format.
- Khoanh vùng lỗi theo tenant/batch.
- Thiết kế test regression.
- Theo dõi số lỗi theo contract mà không phải log toàn bộ payload nhạy cảm.

**Bảo mật:** không lưu nguyên thẻ thanh toán, token hoặc PII chỉ vì có schema. Runtime types và audit trail cần theo chính sách dữ liệu; type-level correctness không tự bảo đảm privacy hoặc authorization.

## 25. Đừng rơi vào cực đoan ngược lại: thiết kế quá nhiều type/lớp

Phê phán việc “bỏ mọi type” **không** có nghĩa phải viết một class riêng cho từng số nguyên, field hoặc phép cộng.

Một ví dụ quá mức:

```text
AbstractEntity
  └── AbstractOrder
       └── ConcreteOrder
            └── OrderWithLineItems
                 └── OrderWithCurrency

Mỗi trường lại có 3 wrapper và 5 interface trung gian.
```

Nếu hệ thống chỉ cần truyền một DTO nhỏ giữa hai hàm, cấu trúc ấy có thể làm chi phí đọc và bảo trì cao hơn giá trị kiểm soát invariant.

### Chọn mức trừu tượng theo rủi ro

| Tình huống | Có thể dùng |
|---|---|
| Một cặp tọa độ tạm trong hàm nhỏ | `{ x, y }` hoặc tuple có kiểu và tên rõ |
| ID đi xuyên nhiều service | `OrderId`/`EntityId` hoặc kiểu/branded parser |
| Giá trị có đơn vị và quy tắc nghiệp vụ | `Money`, `DurationMs`, factory/validator |
| Biến thể có logic khác nhau | Discriminated union/sealed hierarchy |
| Thao tác phụ thuộc DB/network | Adapter class hoặc interface rõ |
| Hot loop qua triệu phần tử | Typed arrays/SoA/chunk nếu số đo ủng hộ |
| Chỉ một báo cáo SQL | Schema/SQL view có thể rõ hơn mô hình object phức tạp |

**Đặt kiểu khi nó mua được sự rõ ràng hoặc ngăn một lớp lỗi cụ thể.** Giữ các DTO nhỏ, có trách nhiệm duy nhất, và tránh inheritance không cần thiết. Trong DOP, dữ liệu dễ hiểu và hàm tường minh là mục tiêu, **không phải số lượng type tối đa**.

## 26. Dynamic data không đồng nghĩa vô cấu trúc

Đôi khi một hệ thống **thực sự** cần hỗ trợ field chưa biết trước: metadata tùy biến, JSON extension, event payload có version hoặc biểu mẫu người dùng tự định nghĩa. Khi ấy có thể dùng cấu trúc động, nhưng cần ranh giới kiểm tra:

```ts
type MetadataValue = string | number | boolean | null;

type ValidMetadata = Readonly<Record<string, MetadataValue>>;

function parseMetadata(input: unknown): ValidMetadata {
  if (!isPlainRecord(input)) {
    throw new Error("Expected metadata object");
  }
  const entries = Object.entries(input);
  if (entries.length > 64) {
    throw new Error("Too many metadata fields");
  }
  const result: Record<string, MetadataValue> = Object.create(null);
  for (const [key, value] of entries) {
    if (!/^[a-z][a-z0-9_]{0,31}$/.test(key)) {
      throw new Error("Invalid metadata key");
    }
    if (!(value === null || typeof value === "string" ||
          typeof value === "boolean" ||
          (typeof value === "number" && Number.isFinite(value)))) {
      throw new Error("Invalid metadata value");
    }
    if (typeof value === "string" && value.length > 256) {
      throw new Error("Metadata value too long");
    }
    result[key] = value as MetadataValue;
  }
  return result;
}
```

Đây vẫn là **dữ liệu có hợp đồng**: giới hạn số field, định dạng key và các loại giá trị được phép. `Record<string, MetadataValue>` linh hoạt hơn type liệt kê từng field, nhưng không phải `Record<string, any>` vô kiểm soát.

Nếu extension field chứa dữ liệu đặc biệt quan trọng, có thể áp dụng thêm **schema riêng theo `kind/version`**. Không nên suy ra từ nhu cầu dữ liệu động rằng mọi dữ liệu nghiệp vụ phải bỏ type.

## 27. Những sai lầm về hiệu năng khi loại object

**Nhầm số object với tổng chi phí:** một mảng object nhỏ có thể nằm trong cache hoặc được JIT tối ưu đủ tốt; một SoA nhiều cột cũng có thể tăng số cache line chạm và phí conversion.

**Giảm allocation nhưng tăng retention:** một object pool giữ sẵn mảng lớn có thể làm allocation rate giảm nhưng tăng RSS/peak memory.

**Tăng copy để “tránh object”:** biến object thành typed arrays ở mỗi request, tính một lượt, rồi lại dựng object; tiền copy có thể vượt lợi ích của hot loop.

**Giảm type checks bằng cách bỏ validation:** hai phiên bản không còn cùng hợp đồng an toàn; benchmark không công bằng.

**Nhầm SIMD với raw arrays:** có `Float32Array` không đồng nghĩa compiler đã vector hóa; cần xem mã máy/profiler hoặc benchmark đại diện.

**Nhầm big-O với locality:** cả AoS và SoA quét `O(N)`, nhưng khác mẫu truy cập và working set. Không tự kết luận bên nào thắng nếu không đo.

**Không tính dữ liệu thưa:** nếu 0,01% entity active, quét toàn bộ N slot có thể kém hiệu quả hơn compact K entity, dù mảng được bố trí liên tục.

**Không tính concurrency:** layout mới có thể giảm thời gian kernel nhưng tăng contention ở mapping/allocator hoặc cần barrier nhiều hơn.

### Công thức chi phí chuyển đổi phải được hiểu như một giả thuyết

Nếu dữ liệu ban đầu là AoS, được xử lý k lượt rồi xuất kết quả, một mô hình đơn giản:

\[
T_{\mathrm{AoS}}(k)=k\,T_{\mathrm{AoS,scan}}
\]

\[
T_{\mathrm{SoA}}(k)=T_{\mathrm{convert-in}}
+k\,T_{\mathrm{SoA,scan}}+T_{\mathrm{convert-out}}.
\]

Khi `T_{\mathrm{AoS,scan}} > T_{\mathrm{SoA,scan}}`, điểm hòa vốn giả định:

\[
k >
\frac{T_{\mathrm{convert-in}}+T_{\mathrm{convert-out}}}
{T_{\mathrm{AoS,scan}}-T_{\mathrm{SoA,scan}}}.
\]

**Không dùng công thức như kết quả thực nghiệm**: workload, GC, buffer reuse, query/serialization và memory bandwidth có thể thay đổi theo k. Nó giúp nêu câu hỏi cần đo: dữ liệu có được sử dụng đủ nhiều lượt để **khấu hao conversion** hay không?

## 28. Benchmark có kiểm tra đầu ra: không suy đoán hiệu năng

Ví dụ sau so **đường đầy đủ AoS** và **đường đầy đủ có chuyển SoA**, tính cả tạo output và kiểm tra semantics trước khi đo. Không in số liệu “nhanh hơn” giả:

```ts
import { performance } from "node:perf_hooks";

function timeRepeated<T>(
  label: string,
  operation: () => T,
  observe: (result: T) => number,
  rounds = 100
): { label: string; msPerRun: number; checksum: number } {
  if (!Number.isSafeInteger(rounds) || rounds <= 0) {
    throw new Error("Invalid rounds");
  }
  let checksum = 0;
  for (let i = 0; i < 10; i++) {
    checksum += observe(operation());
  }
  const start = performance.now();
  for (let i = 0; i < rounds; i++) {
    checksum += observe(operation());
  }
  const elapsed = performance.now() - start;
  return { label, msPerRun: elapsed / rounds, checksum };
}

const testRows: Particle[] = Array.from(
  { length: 20_000 },
  (_, i): Particle => ({
    entityId: i,
    x: i % 17, y: i % 11,
    vx: (i % 5) - 2, vy: (i % 7) - 3,
    active: i % 4 !== 0
  })
);
const dt = 0.01;

const byObject = moveAoS(testRows, dt);
const byColumns = columnsToParticles(
  moveColumns(particlesToColumns(testRows), dt)
);
assert.deepStrictEqual(byColumns, byObject);

const baseline = timeRepeated(
  "AoS end-to-end transformation",
  () => moveAoS(testRows, dt),
  (rows) => rows.length === 0 ? 0 : rows[0].x
);
const candidate = timeRepeated(
  "SoA including conversion and export",
  () => columnsToParticles(
    moveColumns(particlesToColumns(testRows), dt)
  ),
  (rows) => rows.length === 0 ? 0 : rows[0].x
);

console.log({ baseline, candidate });
// Chưa có con số trên phần cứng thật, không khẳng định bên nào thắng.
```

**Giới hạn của microbenchmark:** một process, một kích thước dữ liệu, warm-up đơn giản, checksum nhỏ và thứ tự A→B cố định có thể tạo thiên lệch JIT/GC/cache. Đồng hồ trong ví dụ cũng bao gồm bước `observe`/cập nhật checksum ở mỗi lượt; overhead này có thể đáng kể đối với kernel cực ngắn. Đo đáng tin cậy cần nhiều lần chạy/process, đảo thứ tự, đổi N/mật độ/mẫu truy cập, profile allocation và đo workload ứng dụng thực. Trong ví dụ, các kiểu input đã được tạo từ fixture hợp lệ; nếu production phải parse/validate dữ liệu không tin cậy thì cần đưa trách nhiệm tương ứng vào cả hai phương án trước khi so sánh end-to-end.

### Những metric phải đặt cạnh nhau

| Metric | Câu hỏi |
|---|---|
| p50/p95/p99 latency hoặc tick time | Đường thực có nhanh hơn ổn định? |
| Request/record/tick throughput | Số công việc hoàn thành mỗi đơn vị thời gian |
| Allocation bytes/op và GC | Tạo object/buffer mới có giảm không? |
| Peak/retained memory, RSS | Giữ nhiều buffer lâu hơn không? |
| Conversion time | SoA có được tái sử dụng đủ để hòa vốn? |
| Cache misses, branch misses **nếu hỗ trợ** | Có bằng chứng nào giải thích thay đổi không? |
| Test correctness | Có mất entity/field/tràn/đổi độ chính xác không? |

**Một thắng lợi trong benchmark kernel-only không tự là thắng lợi của sản phẩm.** Đặc biệt khi chuyển mô hình object dễ hiểu sang SoA/ECS phức tạp, chi phí thiết kế/duy trì cũng cần cân nhắc.

## 29. Kiểm thử nhiều kiểu lỗi thay vì chỉ mảng dữ liệu “đẹp”

Một chiến lược test cho quyết định object ↔ representation tối ưu:

| Nhóm | Ca cần thử | Bất biến |
|---|---|---|
| Rỗng | 0 dòng/0 entity | Kết quả rỗng hoặc giá trị trung lập đúng |
| Singleton | 1 dòng active/inactive | Xử lý đúng 1 hoặc 0 lần |
| Zero | Unit price 0, tọa độ 0 | Không nhầm 0 với missing |
| Số/ID biên | Safe integer, int32 max, số âm không hợp lệ | Từ chối/cast đúng hợp đồng |
| Dữ liệu thưa | ID cách xa nhau, mask 0/1 | Không dùng max ID như array length thiếu kiểm soát |
| Ordering | Input bị hoán vị, list có thứ tự | Giữ thứ tự nếu bắt buộc |
| Lossy layout | `Float32Array` từ binary64 | Sai số đã quy định |
| Missing fields | Schema thiếu `currency` hoặc `quantity` | Không đoán default nguy hiểm |
| Invalid enum | `kind` hoặc `currency` không hỗ trợ | Parser từ chối |
| Entity lifecycle | Xóa, compact, tái dùng slot | Không dùng stale handle |
| Ownership | View giữ qua buffer reuse | Không có alias ngoài contract |
| Concurrency | Nhiều worker, barrier | Không đọc output chưa hoàn tất |
| Rất lớn | N, batch size, tổng nhiều dòng | Không overflow hoặc vượt budget |

**Differential testing** có thể so một phiên bản object/record rõ ràng với một kernel SoA/ECS tối ưu. Chọn một oracle có cấu trúc khác hoặc golden cases độc lập, để tránh cùng bug ở cả hai implementation.

### Một property test đơn giản cho tính tương đương

```ts
for (const n of [0, 1, 2, 3, 31, 32, 33, 257]) {
  for (const divisor of [2, 3, 5, 17]) {
    const rows: Particle[] = Array.from(
      { length: n }, (_, i): Particle => ({
        entityId: i,
        x: i - 10, y: i + 10,
        vx: (i % 7) - 3, vy: (i % 11) - 5,
        active: i % divisor !== 0
      })
    );
    const expected = moveAoS(rows, 0.25);
    const actual = columnsToParticles(
      moveColumns(particlesToColumns(rows), 0.25)
    );
    assert.deepStrictEqual(actual, expected);
  }
}
```

Đoạn này thử nhiều kích thước, mật độ và phần tử biên với dữ liệu xác định, **chưa phải property-based generator tổng quát**. Trong hệ thống thật, bổ sung seed ngẫu nhiên có thể tái lập, shrink input gây lỗi, numeric extremes, input lỗi và test vòng đời/dữ liệu đồng thời.

## 30. Khi nào nên giữ object/class, khi nào nên chuyển layout?

Một quy trình quyết định ngắn:

```mermaid
flowchart TD
    A["Bắt đầu từ dữ liệu/hợp đồng có tên field"] --> B{"Có mục tiêu hiệu năng chưa đạt?"}
    B -->|"Không"| C["Giữ giải pháp đơn giản, dễ bảo trì"]
    B -->|"Có"| D["Profile: nút thắt ở đâu?"]
    D --> E{"Data access/layout là nút thắt?"}
    E -->|"Không"| F["Tối ưu đúng I/O, thuật toán, queue, GC..."]
    E -->|"Có"| G["Xem AoS/SoA, index, batch, ECS chunk"]
    G --> H["Định nghĩa mapping và ownership"]
    H --> I["So correctness với representation cũ"]
    I --> J["Đo kernel + end-to-end + memory"]
    J --> K{"Lợi ích có ý nghĩa, hợp đồng giữ nguyên?"}
    K -->|"Có"| L["Chọn layout mới ở phạm vi cần thiết"]
    K -->|"Không"| C
```

Ở đây **object/record là mặc định có thể đọc được**, không phải bắt buộc vĩnh viễn. **SoA/ECS là tối ưu có bằng chứng**, không phải dấu hiệu duy nhất cho thấy lập trình viên “đã hiểu DOP”.

Một số quyết định thực tế:

- **Hệ giao dịch:** giữ `Money`/`Order` dạng DTO có kiểu, hàm tính tường minh, repository bên ngoài.
- **Game loop/ECS:** lưu các component nóng theo chunk/SoA, nhưng duy trì type và handle contract.
- **Analytics:** dùng bảng/columnar format cho truy vấn quét nhiều dòng; dùng object projection cho API.
- **Streaming:** dùng messages có schema/version và buffer/batch trong bộ xử lý, không lộ pointer/offset ra mạng.
- **Small script:** typed plain object + function thường đơn giản và đủ nhanh.

Không có lý do phải viết lại toàn bộ hệ thống nếu nút thắt chỉ nằm trong một kernel chiếm 5% CPU. Đặt tối ưu tại **ranh giới có chi phí đo được** thường giảm rủi ro và dễ bảo trì hơn.

## 31. Những ngộ nhận cần sửa

**“DOP cấm object.”** Không. Một object/record có tên trường rõ là cách biểu diễn dữ liệu hữu ích. Cái cần kiểm soát là trạng thái ẩn, coupling và hợp đồng không tường minh.

**“DOD cấm class.”** Không. DOD hỏi về mẫu truy cập và layout ở nơi cần hiệu năng. Class quản lý kết nối, transaction hoặc nguồn tài nguyên vẫn có vai trò.

**“DOP và DOD là cùng một thứ.”** Không hẳn. DOP nhấn mạnh mô hình dữ liệu và cách xử lý; DOD thường đi sâu chi phí bố trí và truy cập của phần cứng. Cách dùng thuật ngữ còn tùy trường phái, nên tránh coi một định nghĩa duy nhất là phổ quát.

**“Kiểu dữ liệu làm chương trình TypeScript chạy chậm hơn.”** Khai báo type/interface TS thường bị xóa sau biên dịch; runtime validation và layout mới là những thứ có chi phí đo được. Với Java, object/record có runtime semantics khác và phải profile riêng.

**“Dùng number[] nghĩa là đã data-oriented.”** Không. Một mảng positional không có schema có thể khó hiểu và dễ dùng sai hơn object có tên field.

**“Càng ít class thì càng ít heap allocation.”** Không tự động. Plain object, closure, mảng, string và adapter vẫn có thể tạo allocation.

**“Có object tức là có trạng thái mutable.”** Không. Có thể coi object là value, dùng Readonly, immutable record hoặc defensive copy. Ngược lại, typed array thường mutable.

**“Readonly TypeScript làm mọi dữ liệu immutable ở runtime.”** Không. Đây là ràng buộc type-check; nested object/typed array/alias vẫn cần ownership và validation.

**“Bỏ function/method thì processing sẽ data-oriented hơn.”** Không. DOP vẫn cần hàm xử lý; điều quan trọng là input/output và side effects rõ ràng.

**“Một biến kiểu `any` linh hoạt hơn nên dễ tiến hóa schema.”** Không mặc định. `any` che lỗi compile time và có thể biến schema drift thành lỗi production.

**“Một tuple số luôn nhỏ hơn object nên chắc chắn nhanh hơn.”** Không. Runtime representation, object shape, boxing, allocation, access pattern và conversion quyết định chi phí.

**“Static type đủ để tin mọi JSON nhận từ mạng.”** Không. TypeScript type bị xóa và parser bên ngoài có thể trả dữ liệu chưa hợp lệ.

**“Dùng domain type Money là thiết kế OOP phải tránh.”** Không. Nó bảo vệ currency/đơn vị và có thể là một record/DTO dữ liệu thuần.

**“Có thể cộng hai giá trị tiền vì cả hai là number.”** Không. Currency, minor units và miền số phải được kiểm tra theo hợp đồng.

**“Định danh entity chỉ là một số nguyên slot.”** Không. Dense offset có thể đổi; handle/generation và persistent ID có vai trò riêng.

**“Struct of Arrays không có type.”** Sai. Mỗi cột còn có element type; schema phải liên kết tên trường, độ dài và quan hệ theo index.

**“Dùng Float32 thay number là không mất thông tin.”** Sai với nhiều số binary64; phải chấp nhận precision và test.

**“SIMD có vì đã đổi sang typed array.”** Không. Cần compiler/hardware support, data layout, dependencies và bằng chứng code sinh/benchmark.

**“Mọi phép biến đổi nên copy để không có mutation.”** Không bắt buộc. Owned in-place buffer hoặc double buffering có thể phù hợp khi quyền ghi/snapshot rõ.

**“Dùng subarray sẽ có snapshot độc lập.”** Không. Nó chia sẻ backing buffer; lifetime và aliasing vẫn quan trọng.

**“Object lookup luôn chậm hơn sparse set.”** Không. Phụ thuộc mật độ, ID distribution, working set và workload.

**“Chỉ số cache miss thấp chứng minh layout mới tối ưu.”** Không. Kiểm tra end-to-end throughput, latency, allocation và bộ nhớ; không tối ưu một counter riêng lẻ.

**“Một ví dụ benchmark nhanh hơn là đủ để refactor toàn hệ thống.”** Không. Cần nhiều run, dữ liệu đại diện, đúng semantics và dự toán chi phí bảo trì.

**“Nếu code dùng type nhiều hơn sẽ mất tính linh hoạt.”** Không nhất thiết. Discriminated union, versioned schema và dynamic metadata có validation vẫn cho phép tiến hóa có kiểm soát.

## 32. Bài tập và tình huống áp dụng

### Tình huống A — API chỉ nhận mảng positional

Một nhóm đổi endpoint từ `{orderId,currency,amountMinor}` thành `["A1",1,2500]` để “bỏ object”. Sau đó client V2 bổ sung field ở giữa và client cũ vẫn đọc sai vị trí.

> **Gợi ý:** Thiếu schema version và trường có tên/mapping. Giữ DTO có version hoặc wire schema nhị phân được đặc tả rõ; raw tuple chỉ phù hợp nếu mọi ranh giới hiểu chính xác layout và có validation/migration.

### Tình huống B — Unit price bị cộng lẫn tiền tệ

Hệ thống dùng `number` cho cả USD cents và VND minor units rồi cộng thành một total.

> **Gợi ý:** Có thể biểu diễn `Money={currency,amountMinor}` và cấm cộng hai currency khác nhau; không tự đổi currency theo cấu hình hiện tại nếu dữ liệu lịch sử thiếu nguồn.

### Tình huống C — “Xóa mọi class” làm mất transaction

Nhóm thay `OrderRepository` bằng các hàm dùng biến toàn cục `db` và `currentTransaction`. Unit test chạy độc lập pass, nhưng hai request đồng thời sửa nhầm transaction.

> **Gợi ý:** Hàm thuần tính nghiệp vụ có ích; nhưng transaction/resource lifetime phải có context/ownership tường minh. Một class adapter hoặc context parameter có thể tốt hơn global mutable state.

### Tình huống D — Không có type nên enum bị lẫn

Trạng thái `["created","cancelled","shipped"]` bị lưu dưới số `0,1,2`, một phiên bản mới chèn `"paid"` ở vị trí 1, làm những bản ghi cũ đổi nghĩa.

> **Gợi ý:** Dùng discriminant có tên, schema version và mapping/migration rõ; không coi thứ tự mảng là ổn định xuyên phiên bản nếu chưa được đặc tả.

### Tình huống E — Quét triệu bản ghi nhưng không đo

Một developer chuyển object sang SoA vì “chắc chắn nhanh”, song request chỉ tính tổng một lần và phải chuyển đổi hai chiều.

> **Gợi ý:** Đo kernel-only và end-to-end, tính import/export, memory peak và N/mật độ. Chỉ giữ SoA ở hot path nếu lợi ích thật sự lớn hơn chi phí.

### Tình huống F — ID bị mất sau ép kiểu

Entity ID có giá trị `2^32+1` được lưu vào `Int32Array` rồi đọc lại thành 1.

> **Gợi ý:** Type của representation không đủ miền ID. Dùng stable mapping, kiểu 64-bit có contract hoặc key khác; test giới hạn và round-trip.

### Tình huống G — Bỏ nhánh làm đọc dữ liệu inactive

Một kernel có `NaN` trong slot inactive theo hợp đồng. Phiên bản branchless thay `if (active[i]) sum+=x` bằng `sum+=x*mask`; tổng thành NaN.

> **Gợi ý:** Phép biến đổi **không tương đương** trên miền hợp lệ. Không được đọc/nhân giá trị inactive kiểu float khi contract cho phép sentinel; dùng mask chuẩn hoặc đổi hợp đồng/representation có chủ đích.

### Tình huống H — ECS swap-remove và stale index

Một system giữ dense index=9 từ tick trước. Tick hiện tại entity tại index 9 đã bị xóa, slot được gán cho entity khác.

> **Gợi ý:** Index không phải identity. Dùng entity handle/generation, query snapshot version và cập nhật map sau structural changes; test stale reference.

### Tình huống I — `Readonly` bị hiểu nhầm là bất biến hoàn toàn

Một DTO có field `values: Float64Array` khai báo trong `Readonly<{...}>`. Reader khác vẫn có thể sửa `values[0]`.

> **Gợi ý:** `Readonly` chỉ khóa property assignment ở type level, không bảo vệ nội dung backing buffer. Dùng copy/lease/single owner và test aliasing.

### Tình huống J — Java record quá mức

Để biểu diễn một cặp tọa độ dùng trong hàm riêng, nhóm tạo 12 wrapper classes, một abstract factory và 4 interface, gây khó đọc.

> **Gợi ý:** Một record nhỏ hoặc tuple có tên rõ có thể đủ. DOP không yêu cầu tối đa hóa type; trừu tượng phải chống được lỗi hoặc phục vụ reuse thực.

### Tình huống K — Schema đến từ khách hàng có field tùy biến

Product cho phép metadata động và nhóm tuyên bố “không thể dùng type vì không biết key trước”.

> **Gợi ý:** Có thể dùng `Record<string, MetadataValue>`, giới hạn key/value/size và schema theo extension kind khi cần. Động không có nghĩa `any` và bỏ validation.

### Tình huống L — Float32 được coi là bản sao chính xác

Một pipeline chuyển số thực `0.1` từ binary64 sang `Float32Array` rồi test `===` với nguồn, dẫn đến sai khác.

> **Gợi ý:** Đây là chuyển đổi precision; quy định phép so `Math.fround(original)` hoặc error tolerance có căn cứ. Không lờ sai số chỉ để tăng tốc.

### Tình huống M — Cùng tổng nhưng sai entity

Sau compact SoA, hai entity bị tráo vị trí; aggregate sum vẫn đúng nên nhóm coi migration layout thành công.

> **Gợi ý:** So theo persistent/entity ID và từng field, kiểm tra mapping và order khi cần. Tổng chỉ là bất biến bổ trợ.

### Tình huống N — Buffer pool giữ RAM quá nhiều

Nhóm giảm allocation bằng cách giữ một pool cỡ lớn; throughput kernel tăng 10%, nhưng peak RSS vượt giới hạn container.

> **Gợi ý:** Đo allocation, retained/peak memory, GC và end-to-end. Đặt pool budget/shrink policy; một tối ưu vượt memory limit không đạt yêu cầu.

### Tình huống O — Authorization biến mất trong DTO

Vì muốn “chỉ dùng dữ liệu”, nhóm truyền tất cả field và user ID trần vào hàm ghi DB nhưng bỏ bước kiểm tra quyền.

> **Gợi ý:** Tách authorization policy thành boundary/logic tường minh; DOP không cho phép bỏ security invariants. Type và schema không tự đồng nghĩa người dùng được phép cập nhật dữ liệu.

### Tình huống P — Cải tiến có lợi cho simulation nhưng không cho API

Một SoA layout cải thiện FPS ở game loop vì quét hàng chục lượt trên cùng chunk. Nhóm muốn áp dụng y nguyên cho REST API chỉ đọc một record mỗi request.

> **Gợi ý:** Mẫu truy cập và amortization khác nhau. Giữ SoA/chunk ở simulation, object DTO ở API nếu hợp đồng và số đo phù hợp; mapping tại ranh giới.

## 33. Checklist lựa chọn kiểu dữ liệu và biểu diễn

1. **Nêu mục tiêu nghiệp vụ** trước khi chọn class, record, tuple hoặc typed array.
2. **Phân biệt DOP với DOD**: hợp đồng xử lý và bố trí phần cứng liên quan nhưng khác trọng tâm.
3. **Không cấm object/class/type theo khẩu hiệu**.
4. **Không tạo hệ phân cấp class thừa** chỉ để “có type”.
5. **Ghi schema có tên trường và đơn vị** cho giá trị có nghĩa nghiệp vụ.
6. **Tách field optional, required và null** rõ ràng.
7. **Định nghĩa runtime validation** cho JSON/DB/network ở ranh giới.
8. **Dùng `unknown` thay `any`** khi xử lý dữ liệu chưa tin cậy.
9. **Dùng discriminant/enum/version** cho những biến thể có semantic khác nhau.
10. **Không đánh đồng domain ID với offset/index** của storage.
11. **Giữ currency/units/range/precision trong contract**.
12. **Chọn loại số đủ miền**: int32, safe integer, float32/64 hoặc bigint khi phù hợp.
13. **Không bỏ ràng buộc an toàn** vì benchmark muốn giảm chi phí validation.
14. **Cho phép class ở ranh giới tài nguyên/side effects** khi giúp quản lý lifecycle.
15. **Ưu tiên hàm xử lý input/output tường minh** cho logic dễ tái lập.
16. **Hạn chế global state và mutation ẩn**, không bắt buộc mọi thứ phải clone.
17. **Ghi quyền sở hữu và thời gian sống của buffer/view**.
18. **Tối ưu theo mẫu truy cập thực tế**, không theo số lượng object trên source.
19. **Giữ layout nóng tách khỏi DTO public** khi hai consumer có nhu cầu khác nhau.
20. **Kiểm tra AoS/SoA theo cùng semantics** với oracle độc lập.
21. **Đo conversion/import/export**, không chỉ kernel.
22. **Kiểm tra N=0,1, sparse, dense, nhiều ID và tail**.
23. **Kiểm tra mapping entity ID↔dense offset và generation** trong ECS.
24. **Định nghĩa precision/tolerance** khi chuyển giữa float64/float32.
25. **Có schema version và migration rõ** khi thay wire/storage.
26. **Giữ provenance và lỗi có cấu trúc** khi đổi layout/biến đổi dữ liệu.
27. **Đo throughput, latency, allocation và peak memory** trên workload đại diện.
28. **Dùng counter cache/SIMD chỉ khi công cụ hỗ trợ**, không tự suy đoán kết quả.
29. **Xem cả chi phí bảo trì và độ phức tạp của mapping**.
30. **Không áp dụng một layout cho mọi domain**, tận dụng các projection khác nhau.
31. **Ghi quyết định thiết kế và điều kiện thay đổi** để tránh tối ưu theo trào lưu.
32. **Bổ sung regression tests** cho những lỗi type/identity/ownership đã gặp.

## Kết luận

**Đồng nhất định hướng dữ liệu với việc bỏ mọi đối tượng và kiểu dữ liệu là một sai lầm về mục tiêu.** DOP không yêu cầu biến mọi mô hình thành mảng vô danh; ngược lại, nó hưởng lợi từ **dữ liệu có hợp đồng, tên trường, kiểu miền và các phép xử lý rõ ràng**. DOD cũng không ra lệnh xóa class: nó giúp **đặt dữ liệu theo mẫu truy cập và chi phí đo được** tại những đường xử lý cần tối ưu.

Một thiết kế trưởng thành có thể dùng **object/record cho domain values**, class/adapter cho transaction hoặc resource lifetime, union/schema cho API, map/index cho lookup và **SoA/ECS/chunk/typed array cho hot path**. Mỗi representation có nhiệm vụ và ranh giới riêng; việc chuyển đổi được validate, kiểm thử tương đương và đo đầy đủ chi phí. Không phải “ít type” hay “nhiều type” mới chứng minh tính định hướng dữ liệu. **Giải pháp tốt là giải pháp giữ đúng ngữ nghĩa, làm dữ liệu dễ hiểu, kiểm soát trạng thái và chỉ trả thêm độ phức tạp khi có lợi ích thực tế được xác minh.**
