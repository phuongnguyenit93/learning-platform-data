# Lược đồ dữ liệu và sự khác biệt giữa hình dạng với giá trị hợp lệ

Trong **Data Oriented Programming (DOP)**, chương trình thường truyền các giá trị dữ liệu tường minh giữa những hàm xử lý. Muốn các hàm độc lập, dễ kiểm thử và ít trạng thái biến đổi, trước hết ta phải thống nhất **hợp đồng dữ liệu**: dữ liệu có hình dạng nào, từng giá trị được phép nhận gì và điều kiện nào khiến toàn bộ dữ liệu có ý nghĩa trong nghiệp vụ. Đó là trọng tâm của chương **Hợp đồng dữ liệu**.

Một lỗi phổ biến là nhìn thấy đối tượng có đủ trường và đúng kiểu rồi kết luận rằng nó hợp lệ. Thực tế, `{ "quantity": -3 }` vẫn có trường `quantity` kiểu số; một đơn hàng có thể có toàn giá trị dương nhưng số tiền giảm lại lớn hơn tổng tiền hàng. Hình dạng đúng chỉ là một phần của tính hợp lệ.

> **Ý chính:** *Lược đồ dữ liệu* (data schema) mô tả cấu trúc và có thể mô tả nhiều ràng buộc trên giá trị. *Hình dạng* (shape) là phần nói về trường, kiểu và cách lồng ghép dữ liệu. *Giá trị hợp lệ* (valid value) là giá trị thỏa **toàn bộ những quy tắc được áp dụng trong một ngữ cảnh xác định**, bao gồm những quy tắc có thể nằm ngoài lược đồ.

## 1. Hình dạng, lược đồ và hợp đồng dữ liệu

Ba khái niệm liên quan nhưng không hoàn toàn đồng nhất:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Hình dạng dữ liệu** | Có những trường nào? Kiểu dữ liệu và cấu trúc lồng nhau ra sao? | `quantity` là số; `lines` là mảng các bản ghi. |
| **Lược đồ dữ liệu** | Cấu trúc và những ràng buộc nào được biểu diễn một cách có hệ thống? | `quantity` phải là số nguyên tối thiểu bằng `1`; `lines` có ít nhất một phần tử. |
| **Hợp đồng dữ liệu** | Bên tạo và bên dùng dữ liệu cam kết gì về ý nghĩa, tính hợp lệ, phiên bản và xử lý lỗi? | Đơn giá tính theo đồng; không trùng mã sản phẩm trong đơn; không chấp nhận sửa đơn đã thanh toán. |

Một **lược đồ** có thể được viết bằng JSON Schema, ngôn ngữ định nghĩa kiểu, ràng buộc SQL, giao thức trao đổi dữ liệu hoặc tài liệu có cấu trúc. Không nên nói “schema chỉ kiểm tra hình dạng”: nhiều ngôn ngữ schema hỗ trợ `minimum`, `enum`, độ dài chuỗi hoặc quy tắc kết hợp. Tuy nhiên, không phải ràng buộc nghiệp vụ nào cũng biểu diễn hoặc thực thi hiệu quả bằng một schema tĩnh.

Ví dụ, định dạng `2026-12-01T09:00:00Z` có thể thỏa quy tắc thời gian ISO 8601, nhưng **không thể biết chỉ từ định dạng** liệu thời điểm này có được phép dùng cho một giao dịch đang diễn ra hay không. Tính hợp lệ có thể phụ thuộc trạng thái hiện tại, cơ sở dữ liệu, quyền truy cập hoặc thời gian hệ thống.

Đối với DOP, mô tả rõ những cấp độ này giúp phần xử lý nhận đầu vào có nghĩa, tránh để mỗi hàm tự đoán “dữ liệu đã được kiểm tra đến đâu”.

## 2. Ví dụ xuyên suốt: dữ liệu đơn hàng

Giả sử hệ thống nhận một đơn hàng bằng JSON:

```json
{
  "orderId": "ORD-2026-042",
  "currency": "VND",
  "lines": [
    { "sku": "BOOK-01", "quantity": 2, "unitPriceDong": 150000 },
    { "sku": "PEN-02", "quantity": 3, "unitPriceDong": 20000 }
  ],
  "discountDong": 10000
}
```

Hợp đồng của ví dụ quy định một dòng cho mỗi `sku`, số lượng là **số nguyên dương**, đơn giá và tiền giảm là **số nguyên không âm** tính bằng đồng Việt Nam. Tổng tiền trước giảm là `2 × 150.000 + 3 × 20.000 = 360.000` đồng; số tiền phải trả là `350.000` đồng. Trước khi cho phép xác nhận đơn, hệ thống còn phải biết mã sản phẩm có tồn tại và có được bán hay không.

Hãy phân biệt những trường hợp sau:

| Dữ liệu đầu vào | Hình dạng cơ bản | Tính hợp lệ theo hợp đồng |
|---|---|---|
| `"quantity": 2` | Đúng kiểu số | Hợp lệ nếu các điều kiện khác cũng thỏa. |
| `"quantity": "2"` | **Sai** kiểu (chuỗi thay cho số) | Không hợp lệ, dù con người có thể đọc thành số 2. |
| `"quantity": 0` | Đúng kiểu số | Không hợp lệ vì số lượng phải lớn hơn 0. |
| `"quantity": 1.5` | Đúng kiểu số | Không hợp lệ vì số lượng phải là số nguyên. |
| `"discountDong": 400000` | Đúng kiểu số | Không hợp lệ khi tổng trước giảm chỉ có 360.000 đồng. |
| Hai dòng có `sku` trùng nhau | Đúng cấu trúc mảng | Không hợp lệ theo quy tắc “mỗi SKU một dòng”. |
| `sku` đúng định dạng nhưng không có trong danh mục | Đúng cấu trúc và có thể đúng quy tắc trường | Chưa hợp lệ về nghiệp vụ khi kiểm tra danh mục. |

Ở đây, “hình dạng cơ bản” chỉ xét tên trường và kiểu. Một schema đầy đủ có thể **tự bắt lỗi** `quantity: 0` bằng `minimum: 1`, nhưng không tự giải quyết mọi quy tắc liên trường hoặc cần tra cứu dữ liệu bên ngoài.

## 3. Các tầng xác thực dữ liệu

Có thể chia kiểm tra thành nhiều tầng để biết lỗi phát sinh ở đâu và ai chịu trách nhiệm:

| Tầng | Ví dụ câu hỏi | Cách kiểm tra thường dùng |
|---|---|---|
| **Cú pháp/giải mã** | Chuỗi đầu vào có phải JSON hợp lệ? | Bộ phân tích cú pháp JSON. |
| **Cấu trúc (shape)** | Có `lines` không? `lines` có phải mảng? | Schema/kiểm tra kiểu lúc chạy. |
| **Giá trị từng trường** | `quantity` có nguyên dương? `currency` có là `VND`? | `minimum`, `enum`, hàm kiểm tra trường. |
| **Ràng buộc liên trường/tập dữ liệu** | `discountDong <= subtotal`? Các `sku` có duy nhất? | Hàm kiểm tra toàn bản ghi hoặc toàn tập. |
| **Ràng buộc tham chiếu/ngữ cảnh** | SKU có tồn tại, đang bán và thuộc đúng gian hàng? | Tra cứu danh mục, quan hệ dữ liệu, chính sách nghiệp vụ. |
| **Trạng thái và thời gian** | Đơn đã thanh toán có còn được sửa? | Kiểm tra trạng thái hiện tại và luật chuyển trạng thái. |
| **Tính nhất quán khi ghi** | Hai yêu cầu đồng thời có tạo trùng `orderId`? | Khóa duy nhất, giao dịch, kiểm soát đồng thời. |

Đây là cách **phân loại trách nhiệm**, không phải quy định rằng mỗi tầng bắt buộc phải có một thư viện riêng. Chẳng hạn, JSON Schema có thể đảm nhận cả cấu trúc lẫn nhiều ràng buộc giá trị; SQL `CHECK` đảm nhận một phần kiểm tra dữ liệu khi ghi; còn giao dịch bảo vệ tính nhất quán lúc nhiều yêu cầu cùng chạy.

Một giá trị có thể hợp lệ ở tầng đầu nhưng không hợp lệ ở tầng sau. Vì vậy, kết quả “đã parse JSON” hoặc “đã khớp kiểu TypeScript” không được xem là giấy chứng nhận hợp lệ toàn diện.

## 4. Mô tả schema bằng JSON Schema

Đây là một JSON Schema minh họa theo draft 2020-12 cho **đầu vào tạo đơn** của ví dụ (lược bỏ một số ràng buộc phức tạp để dễ đọc):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "currency", "lines", "discountDong"],
  "additionalProperties": false,
  "properties": {
    "orderId": { "type": "string", "minLength": 1 },
    "currency": { "const": "VND" },
    "discountDong": { "type": "integer", "minimum": 0 },
    "lines": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity", "unitPriceDong"],
        "additionalProperties": false,
        "properties": {
          "sku": { "type": "string", "minLength": 1 },
          "quantity": { "type": "integer", "minimum": 1 },
          "unitPriceDong": { "type": "integer", "minimum": 0 }
        }
      }
    }
  }
}
```

Trong ví dụ này:

- `required` quy định các trường bắt buộc; trường có trong `properties` **không mặc nhiên là bắt buộc** nếu thiếu `required`.
- `type` và `items` kiểm tra cấu trúc; `minimum`, `minLength`, `minItems` và `const` còn ràng buộc giá trị.
- `additionalProperties: false` chọn chính sách **đóng** đối với trường lạ. Đây là lựa chọn thiết kế của hợp đồng API; với giao thức cần mở rộng linh hoạt, có thể chọn chính sách khác và nêu rõ quy định tương thích.
- `minLength: 1` không loại bỏ chuỗi toàn khoảng trắng; nghiệp vụ có thể yêu cầu cắt khoảng trắng hoặc kiểm tra riêng.
- Schema này **chưa** kiểm tra `discountDong` không vượt tổng đơn, các dòng có `sku` duy nhất, tình trạng bán của SKU hay đơn đã được thanh toán. `uniqueItems` (nếu được thêm) so sánh **toàn bộ phần tử**, không bảo đảm duy nhất theo một trường `sku`.

JSON Schema là **tài liệu khai báo**, cần bộ kiểm tra phù hợp để thực thi. Khi dùng JavaScript, `number` có giới hạn số nguyên an toàn; schema `type: "integer"` không thay thế kiểm tra miền số của ứng dụng. Với tiền tệ lớn hoặc yêu cầu chính xác cao, nên thiết kế biểu diễn số nguyên/decimal phù hợp ngay tại hợp đồng, thay vì mặc định mọi số JSON đều an toàn sau khi chuyển sang `number`.

## 5. Kiểu tĩnh không thay thế xác thực lúc chạy

Trong TypeScript, ta có thể mô tả hình dạng của một đơn hàng đã được chấp nhận:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceDong: number;
}>;

type OrderDraft = Readonly<{
  orderId: string;
  currency: "VND";
  lines: readonly OrderLine[];
  discountDong: number;
}>;
```

Tuy nhiên, kiểu `number` vẫn cho phép `0`, `-5`, `2.75`, `NaN` hoặc số nguyên không an toàn; kiểu `string` vẫn cho phép `""`. `readonly` giúp kiểm soát phép gán trong quá trình kiểm tra kiểu nhưng **không tự khóa đối tượng lúc chạy**, đặc biệt không xác thực dữ liệu từ mạng hoặc cơ sở dữ liệu.

Lúc nhận JSON từ bên ngoài, cần coi dữ liệu là `unknown` cho đến khi đã kiểm tra. Một cách viết bộ kiểm tra nhỏ, tự chứa, minh họa ranh giới này:

```ts
type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; errors: readonly string[] }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function isNonBlank(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function isMoney(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value >= 0;
}

function isQuantity(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value > 0;
}

function hasOnlyKeys(
  value: Record<string, unknown>,
  allowed: readonly string[]
): boolean {
  return Object.keys(value).every(key => allowed.includes(key));
}

function parseOrderDraft(raw: unknown): ParseResult<OrderDraft> {
  if (!isRecord(raw) || !hasOnlyKeys(raw,
    ["orderId", "currency", "lines", "discountDong"])) {
    return { ok: false, errors: ["Đối tượng đơn hàng không hợp lệ"] };
  }

  const { orderId, currency, lines, discountDong } = raw;
  if (!isNonBlank(orderId) || currency !== "VND" ||
      !Array.isArray(lines) || !isMoney(discountDong)) {
    return { ok: false, errors: ["Trường bắt buộc/kiểu/giá trị sai"] };
  }
  if (lines.length === 0) {
    return { ok: false, errors: ["Đơn phải có ít nhất một dòng"] };
  }

  const seenSku = new Set<string>();
  const parsedLines: OrderLine[] = [];
  let subtotalDong = 0;

  for (let i = 0; i < lines.length; i++) {
    const row: unknown = lines[i];
    if (!isRecord(row) ||
        !hasOnlyKeys(row, ["sku", "quantity", "unitPriceDong"]) ||
        !isNonBlank(row.sku) || !isQuantity(row.quantity) ||
        !isMoney(row.unitPriceDong)) {
      return { ok: false, errors: [`Dòng ${i + 1} không hợp lệ`] };
    }
    if (seenSku.has(row.sku)) {
      return { ok: false, errors: [`Trùng SKU: ${row.sku}`] };
    }

    const lineTotal = row.quantity * row.unitPriceDong;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(subtotalDong + lineTotal)) {
      return { ok: false, errors: ["Tổng tiền vượt giới hạn an toàn"] };
    }

    seenSku.add(row.sku);
    parsedLines.push({
      sku: row.sku,
      quantity: row.quantity,
      unitPriceDong: row.unitPriceDong
    });
    subtotalDong += lineTotal;
  }

  if (discountDong > subtotalDong) {
    return { ok: false, errors: ["Tiền giảm vượt tổng tiền hàng"] };
  }

  return {
    ok: true,
    value: { orderId, currency, lines: parsedLines, discountDong }
  };
}
```

Trong ví dụ trên, bộ kiểm tra xử lý cả **hình dạng**, **giá trị từng trường**, **tính duy nhất trong mảng**, **giới hạn số nguyên an toàn** và **quan hệ giữa tiền giảm với tổng tiền**. Chính sách từ chối trường lạ được thống nhất với JSON Schema minh họa. Hàm trả về `ParseResult` thay vì âm thầm ép kiểu (`as OrderDraft`) hay tự chuyển chuỗi `"2"` thành số `2`; nếu sản phẩm muốn cho phép chuyển đổi, đó phải là một bước chuẩn hóa được mô tả rõ.

Bộ kiểm tra minh họa **chưa thể xác nhận SKU có được phép mua hay không**, chưa bảo vệ `orderId` duy nhất trên toàn cơ sở dữ liệu và chưa xác định người dùng có quyền tạo đơn. Đây không phải lỗi của việc tách schema với logic; đó là những trách nhiệm đòi hỏi ngữ cảnh khác. Trong ứng dụng thực tế, nên dùng bộ kiểm tra đáng tin cậy, kiểm thử các nhánh lỗi và thiết kế thông điệp lỗi đủ cụ thể cho người dùng hoặc bộ ghi log.

### Sau khi kiểm tra, hàm tính toán trở nên đơn giản

```ts
function totalAfterDiscountDong(order: OrderDraft): number {
  const subtotal = order.lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceDong,
    0
  );
  return subtotal - order.discountDong;
}

const payload: unknown = {
  orderId: "ORD-2026-042",
  currency: "VND",
  lines: [
    { sku: "BOOK-01", quantity: 2, unitPriceDong: 150000 },
    { sku: "PEN-02", quantity: 3, unitPriceDong: 20000 }
  ],
  discountDong: 10000
};

const result = parseOrderDraft(payload);
if (result.ok) {
  console.log(totalAfterDiscountDong(result.value)); // 350000
} else {
  console.error(result.errors);
}
```

`totalAfterDiscountDong` là phép biến đổi thuần: không đọc thời gian, không kết nối SQL và không sửa đầu vào. Hàm này **giả định đầu vào đã thỏa hợp đồng**; một biến tự khai báo hoặc bị ép kiểu thành `OrderDraft` vẫn có thể chứa giá trị sai. Vì vậy, cần kiểm soát luồng dữ liệu đi qua bước xác thực, không xem chú thích kiểu là bằng chứng kiểm tra thực tế.

## 6. Tính hợp lệ phụ thuộc vào ngữ cảnh và trạng thái

Đơn hàng có thể vượt qua mọi kiểm tra ở trên nhưng vẫn không được phép thực hiện. Ví dụ:

- **Ràng buộc tham chiếu:** `BOOK-01` chưa tồn tại trong danh mục sản phẩm.
- **Ràng buộc kinh doanh:** `PEN-02` đã ngừng bán, hoặc người mua không được phép mua mặt hàng đó.
- **Ràng buộc trạng thái:** đơn ở trạng thái `paid` nên không được đổi `quantity` hay `discountDong`.
- **Ràng buộc đồng thời:** hai yêu cầu cùng tạo `ORD-2026-042`; cả hai có thể vượt qua kiểm tra ở bộ nhớ trước khi ghi, nhưng khóa duy nhất và giao dịch mới bảo đảm kết quả cuối cùng nhất quán.
- **Ràng buộc thời điểm:** chương trình khuyến mãi chỉ áp dụng trong một khoảng thời gian hoặc cho một nhóm khách hàng cụ thể.

Với các kiểm tra này, ta cần xác định **dữ liệu bổ sung** và **thời điểm đánh giá**. Một hàm tính kết quả dựa trên dữ liệu ngữ cảnh được truyền vào vẫn có thể thuần:

```ts
type ProductPolicy = Readonly<{
  sku: string;
  isSellable: boolean;
}>;

function allProductsSellable(
  order: OrderDraft,
  products: readonly ProductPolicy[]
): boolean {
  const sellable = new Set(
    products.filter(p => p.isSellable).map(p => p.sku)
  );
  return order.lines.every(line => sellable.has(line.sku));
}
```

Hàm trên coi `products` là **ảnh chụp dữ liệu tại thời điểm kiểm tra**; nó chưa giải quyết việc danh mục thay đổi ngay sau đó. Nếu một quyết định phải đúng tại thời điểm ghi, cần kiểm tra lại hoặc dùng giao dịch, ràng buộc dữ liệu và cơ chế đồng thời thích hợp. Phân biệt rõ kiểm tra *giá trị* với cam kết *trạng thái hệ thống* là phần thiết yếu của hợp đồng.

## 7. Thiết kế ranh giới xác thực trong DOP

Một cách tổ chức nhất quán là nhận dữ liệu chưa đáng tin, kiểm tra/chuẩn hóa, sau đó mới chuyển cho các hàm nghiệp vụ. Tác dụng phụ như truy vấn SQL và ghi đơn được điều phối ở ranh giới:

```mermaid
flowchart TD
    R[HTTP / JSON / thông điệp] --> P[Giải mã cú pháp]
    P --> S[Kiểm tra shape và giá trị cục bộ]
    S -->|Hợp lệ| D[OrderDraft đã kiểm tra]
    S -->|Sai| E[Trả lỗi có cấu trúc]
    D --> C[Kiểm tra quy tắc nghiệp vụ có ngữ cảnh]
    C -->|Sai| E
    C -->|Được phép| F[Hàm tính toán / biến đổi dữ liệu]
    F --> W[Ghi bằng giao dịch và ràng buộc CSDL]
    W --> O[Phản hồi / sự kiện sau khi ghi thành công]
    W -->|Xung đột hoặc lỗi| E
```

Luồng này chỉ là một mẫu. Ứng dụng đọc dữ liệu để báo cáo có thể không cần ghi; hệ thống tính tiền bằng SQL có thể đẩy phần tổng hợp xuống cơ sở dữ liệu. Mục tiêu của DOP là **ranh giới dữ liệu rõ**: hàm xử lý nhận dữ liệu hợp đồng đã biết và trả kết quả tường minh, còn nơi xác thực đầu vào và nơi thực thi các tác dụng phụ được xác định.

Với giao diện người dùng, có thể kiểm tra sớm để phản hồi nhanh. Tuy nhiên, **kiểm tra phía client không thay thế kiểm tra ở máy chủ** vì dữ liệu gửi qua mạng có thể bị sửa hoặc đến từ client khác. Việc sử dụng lại cùng một mô tả schema ở nhiều nơi giúp giảm sai lệch, nhưng quyền truy cập và tính nhất quán vẫn phải được bảo vệ ở phía có thẩm quyền.

### Có thể đặt quy tắc ở đâu?

| Loại quy tắc | Vị trí phù hợp | Lưu ý |
|---|---|---|
| Tên trường, kiểu, trường bắt buộc | Schema của API + kiểm tra runtime | Có thể dùng để sinh tài liệu và kiểm thử hợp đồng. |
| Số lượng nguyên dương, tiền không âm | Schema và/hoặc hàm kiểm tra miền | Tránh diễn giải khác nhau giữa các dịch vụ. |
| Giảm giá không vượt tổng | Hàm kiểm tra toàn đơn hàng | Cần truy cập đồng thời các dòng và tiền giảm. |
| SKU đang được bán | Dịch vụ nghiệp vụ đọc danh mục đáng tin cậy | Có thể đổi theo thời điểm; phải xét độ mới của dữ liệu. |
| Khóa đơn hàng duy nhất | Chỉ mục/khóa duy nhất tại CSDL | Kiểm tra trước khi ghi không tránh được tranh chấp đồng thời. |
| Không sửa đơn đã thanh toán | Quy tắc chuyển trạng thái + ghi có điều kiện/giao dịch | Phải đánh giá trên trạng thái được bảo vệ khỏi cập nhật cạnh tranh. |

## 8. Lược đồ, `null`, trường thiếu và phiên bản hợp đồng

Một số chi tiết nhỏ gây nhiều lỗi tích hợp:

**Trường thiếu khác với `null`.** Với JSON, một trường có thể không xuất hiện hoặc xuất hiện với giá trị `null`. Ví dụ, không có `discountDong` có thể có nghĩa “bên gửi dùng phiên bản chưa hỗ trợ giảm giá”, trong khi `"discountDong": null` có thể là yêu cầu “không biết giá trị”. Hai trường hợp không tự động tương đương với `0`. Nếu muốn mặc định bằng `0`, hợp đồng phải ghi rõ bước áp dụng giá trị mặc định.

**Trường mới có thể là thay đổi tương thích hoặc phá vỡ tương thích.** Ví dụ, thêm `couponCode` dưới dạng trường tùy chọn có thể tương thích với client cũ *nếu bên nhận cho phép trường mở rộng*. Với `additionalProperties: false` trong ví dụ, client cũ sẽ từ chối trường mới; khi đó phải điều phối phiên bản hoặc đổi chính sách nhận trường. Ngược lại, bắt buộc thêm trường `taxDong` ở mọi yêu cầu tạo đơn thường là thay đổi phá vỡ tương thích đối với bên gửi cũ.

**Đổi ý nghĩa nghiêm trọng hơn đổi tên.** Nếu `unitPriceDong` từ “giá trước thuế” thành “giá sau thuế” nhưng không đổi hợp đồng hay phiên bản, mọi bên đọc có thể tính sai dù hình dạng JSON vẫn hợp lệ. Cần giữ rõ đơn vị, quy tắc làm tròn, cách tính thuế/giảm giá và thời điểm áp dụng.

Khi phát triển schema, nên thực hiện có kiểm soát:

1. Mô tả phiên bản hiện tại và các bên sản xuất/tiêu thụ dữ liệu.
2. Phân loại thay đổi: thêm trường tùy chọn, thêm giá trị enum, bỏ trường, đổi kiểu, đổi ý nghĩa hoặc thay quy tắc nghiệp vụ.
3. Xác định chiến lược tương thích: chấp nhận cả dạng cũ/mới trong giai đoạn chuyển tiếp, ánh xạ dữ liệu hoặc cung cấp phiên bản API riêng.
4. Bảo đảm trình đọc, trình ghi, bộ kiểm tra và dữ liệu lưu trữ được chuyển đổi theo thứ tự phù hợp.
5. Kiểm tra các trường hợp biên và xác thực lại những bất biến nghiệp vụ sau di trú.

**Lưu ý về enum:** thêm một giá trị mới có thể khiến chương trình phía nhận đang xử lý toàn bộ các trường hợp cũ bị thiếu nhánh, dù về mặt JSON vẫn là một chuỗi hợp lệ. Cần xét khả năng tương thích theo **ngữ nghĩa của người tiêu thụ**, không chỉ theo cú pháp schema.

## 9. Liên hệ với xử lý theo lô, tính cục bộ, ECS và SIMD

Trong DOP, hợp đồng dữ liệu logic nên được phân biệt với **biểu diễn vật lý phục vụ xử lý**. Ví dụ, một danh sách `OrderLine[]` tiện lợi cho API, nhưng khi xử lý hàng triệu dòng để tổng hợp số lượng hoặc doanh thu, có thể chuyển các giá trị cần dùng thành các cột số liên tiếp.

```text
Biểu diễn theo bản ghi (AoS):
[{ sku: "A", quantity: 2, unitPriceDong: 100 },
 { sku: "B", quantity: 3, unitPriceDong: 200 }]

Biểu diễn theo cột (SoA):
quantities:     [2,   3]
unitPricesDong: [100, 200]
```

Cả hai có thể thể hiện cùng quan hệ logic giữa các giá trị nếu **phần tử tại cùng chỉ số** đại diện cho cùng dòng. Với SoA, việc lệch chỉ số giữa hai cột là một lỗi hợp đồng dữ liệu nghiêm trọng mà kiểm tra kiểu mảng riêng lẻ không phát hiện được.

Các phép xử lý **theo lô** và bố trí dữ liệu liên tục có thể khai thác tính cục bộ bộ nhớ; dữ liệu số đồng dạng có thể tạo cơ hội cho **SIMD**, tùy ngôn ngữ, CPU và trình biên dịch. **ECS (Entity Component System)** cũng tách dữ liệu component khỏi system xử lý, cần hợp đồng rõ để các system hiểu đúng thuộc tính của component. Nhưng không có kỹ thuật nào tự bảo đảm dữ liệu hợp lệ hoặc hiệu năng cao: phải kiểm tra quy tắc tại ranh giới thích hợp và đo thời gian, bộ nhớ, chi phí chuyển đổi trên khối lượng thực tế.

Một hướng tiếp cận hợp lý là **kiểm tra tính hợp lệ trước khi chuyển dữ liệu sang đường xử lý tối ưu**, duy trì các bất biến khi biến đổi biểu diễn và tránh lặp lại những kiểm tra tốn kém trong vòng lặp nóng nếu đã có ranh giới đáng tin cậy. Nếu nguồn dữ liệu hoặc trạng thái có thể thay đổi, cần kiểm tra lại điều kiện bị ảnh hưởng.

## 10. Những hiểu nhầm thường gặp

- **“Đúng kiểu là hợp lệ.”** Sai. `quantity: -1` vẫn là số; trường có thể đúng kiểu nhưng vi phạm miền giá trị.
- **“JSON Schema chỉ mô tả cấu trúc.”** Không chính xác. Schema có thể chứa nhiều ràng buộc giá trị; chỉ có những quy tắc phụ thuộc ngữ cảnh hoặc không được biểu diễn mới cần lớp kiểm tra khác.
- **“TypeScript đã kiểm tra dữ liệu trả từ API.”** Sai. Kiểu tĩnh biến mất khi chạy, và việc ép kiểu không xác thực đầu vào.
- **“Chỉ cần một lần kiểm tra ở giao diện.”** Không đủ. Server cần tự xác thực dữ liệu và quyền; cơ sở dữ liệu cần bảo vệ các ràng buộc nhất quán khi ghi.
- **“Nếu từng dòng hợp lệ thì cả đơn hàng hợp lệ.”** Sai. Hai dòng có thể trùng SKU, hoặc tiền giảm vượt tổng; cần kiểm tra liên trường và toàn tập.
- **“Đã kiểm tra trước khi ghi thì không thể xung đột.”** Sai. Trạng thái có thể thay đổi giữa lúc đọc và ghi; cần giao dịch và cơ chế đồng thời khi quy tắc yêu cầu.
- **“Giá trị hợp lệ luôn đúng ở mọi thời điểm.”** Sai. Giá bán, quyền truy cập và trạng thái đơn hàng có thể thay đổi, nên kết quả kiểm tra gắn với ngữ cảnh và thời điểm.

## 11. Bài tập tự kiểm tra

1. Phân loại lỗi của `{ "quantity": "3" }`, `{ "quantity": -3 }` và một đơn hàng có `discountDong` lớn hơn tổng tiền: lỗi hình dạng, lỗi giá trị một trường hay lỗi liên trường?
2. Tại sao khai báo `type Quantity = number` chưa đủ để bảo đảm số lượng là số nguyên dương? Có thể kiểm tra điều kiện này ở những ranh giới nào?
3. Với quy tắc mỗi `sku` chỉ xuất hiện một lần, vì sao JSON Schema `uniqueItems` không tự đảm bảo duy nhất theo `sku`?
4. Nếu một SKU hợp lệ lúc kiểm tra nhưng bị ngừng bán ngay trước khi ghi, hệ thống cần xem xét những cơ chế nhất quán nào?
5. Khi thêm trường `couponCode`, chính sách `additionalProperties: false` ảnh hưởng ra sao đến client cũ? Bạn sẽ triển khai thay đổi theo thứ tự nào?
6. Nếu chuyển đơn hàng từ AoS sang SoA để tính tổng nhanh hơn, bất biến nào phải được bảo toàn và đo số liệu gì để chứng minh lợi ích?

**Ghi nhớ:** Hình dạng cho biết dữ liệu *trông như thế nào*; ràng buộc giá trị và quy tắc nghiệp vụ cho biết dữ liệu *có được chấp nhận hay không trong ngữ cảnh cụ thể*. Một hợp đồng DOP tốt mô tả rõ cả hai, xác thực ở những ranh giới thích hợp và cho phép các hàm xử lý dữ liệu đã kiểm tra mà không phải gắn logic nghiệp vụ vào cấu trúc lưu trữ hay phương tiện truyền tải.
