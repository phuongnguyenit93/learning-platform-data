# Chuyển dữ liệu chưa tin cậy thành dữ liệu đã được xác thực

> **Chương:** Hợp đồng dữ liệu  
> **Module:** DATA_ORIENTED_PROGRAMMING — xây dựng dữ liệu có hợp đồng rõ ràng, tách phần xử lý khỏi mô hình và giảm trạng thái biến đổi; từ đó có thể cân nhắc bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD theo nhu cầu thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chỉ ra **ranh giới tin cậy** (*trust boundary*) và giải thích vì sao một chuỗi JSON phân tích được chưa trở thành dữ liệu nghiệp vụ hợp lệ.
2. Phân biệt **parse**, **validate**, **normalize**, **kiểm tra quy tắc nghiệp vụ** và **ủy quyền**, đồng thời xác định bước nào có thể chuyển một giá trị từ `unknown` thành mô hình có hợp đồng.
3. Thiết kế một bộ giải mã (*decoder*) nhận dữ liệu chưa tin cậy, trả về **giá trị hợp lệ hoặc lỗi có cấu trúc**, tránh ép kiểu thiếu kiểm chứng.
4. Viết phép biến đổi chỉ nhận giá trị đã xác thực, kiểm soát bất biến, số nguyên và đơn vị đo.
5. Xử lý trường hợp thiếu trường, `null`, sai kiểu, sai miền, dữ liệu thừa, mảng quá lớn, số không an toàn và phiên bản hợp đồng khác nhau.
6. Đánh giá cách áp dụng xác thực dữ liệu khi xử lý theo lô và khi chuyển sang bố trí bộ nhớ phục vụ hiệu năng.
7. Lập chiến lược kiểm thử gồm ca hợp lệ, ca sai, ca biên và ca dữ liệu khối lượng lớn.

## 2. Tư duy nền tảng: tin cậy phải có căn cứ

Trong một chương trình, thông tin có thể đến từ:

- HTTP request, WebSocket, message queue hoặc sự kiện do hệ thống khác phát.
- File JSON, YAML, CSV, cấu hình môi trường hay dữ liệu nhập từ người dùng.
- Cơ sở dữ liệu đã lưu từ phiên bản ứng dụng cũ.
- Bộ nhớ đệm, công cụ bên thứ ba, plugin hoặc một thư viện được gọi.
- Một module nội bộ nhưng chưa có hợp đồng chung hoặc có thể bị gọi bằng JavaScript không qua trình kiểm tra kiểu.

Tất cả nguồn trên có thể chứa cấu trúc, kiểu hoặc giá trị không phù hợp với giả định của chức năng đang xử lý. **Nguồn nội bộ không mặc nhiên đồng nghĩa dữ liệu đã hợp lệ**: lỗi ở bước trước, thay đổi schema, dữ liệu lịch sử hoặc đồng bộ chậm vẫn có thể phá vỡ bất biến.

Ví dụ một dịch vụ nhận:

```json
{
  "orderId": "DH-204",
  "lines": [
    {
      "sku": "SP-01",
      "quantity": "2",
      "unitPriceVnd": 15000
    }
  ]
}
```

Cú pháp JSON này hợp lệ. Tuy nhiên, giả sử hợp đồng yêu cầu `quantity` phải là số nguyên dương, thì `"2"` là **chuỗi**, không phải số nguyên. Câu lệnh `JSON.parse` chỉ tạo giá trị JavaScript; nó không xác minh ý nghĩa của `quantity`.

Một lời khẳng định như “dữ liệu ở biến `order` có kiểu `Order`” chỉ đáng tin khi có **bằng chứng kiểm tra hợp lệ** hoặc nguồn tạo được quản lý bằng một hợp đồng có hiệu lực.

### 2.1. Hợp lệ ở mức nào?

Cần phân biệt bốn cấp độ:

| Cấp độ | Câu hỏi | Minh họa |
| --- | --- | --- |
| **Cú pháp hợp lệ** | Dữ liệu có giải mã được theo định dạng không? | Chuỗi là JSON hợp lệ |
| **Cấu trúc và kiểu hợp lệ** | Có đủ trường, đúng kiểu, đúng dạng lồng nhau? | `lines` là array; `quantity` là number |
| **Miền giá trị và ngữ nghĩa hợp lệ** | Các trường đáp ứng bất biến đã công bố? | Số lượng nguyên dương, SKU đúng mẫu, tổng tiền không vượt giới hạn |
| **Hợp lệ theo ngữ cảnh hiện tại** | Người gọi có quyền thao tác, SKU còn tồn tại, trạng thái cho phép? | Người dùng có quyền sửa đơn; sản phẩm được phép bán |

Một đối tượng đã qua kiểm tra cấu trúc **chưa chắc** được phép sử dụng để ghi đơn hàng. Điều kiện như tồn kho hoặc quyền truy cập còn phụ thuộc dữ liệu bên ngoài và thời điểm kiểm tra. Vì vậy, nên đặt tên cho kết quả kiểm tra rõ nghĩa, ví dụ `DecodedOrder`, thay vì dùng nhãn quá rộng “dữ liệu an toàn tuyệt đối”.

## 3. Ranh giới tin cậy và luồng chuyển đổi

Một pipeline có thể mô tả như sau:

```mermaid
flowchart LR
    A["Dữ liệu ngoài chưa tin cậy"] --> B["Giới hạn kích thước + parse"]
    B --> C["Validate schema / kiểu / miền"]
    C --> D["Normalize theo quy tắc"]
    D --> E["Dữ liệu miền đã kiểm tra"]
    E --> F["Kiểm tra ngữ cảnh và quyền"]
    F --> G["Phép biến đổi nghiệp vụ"]
    G --> H["I/O hoặc kết quả"]
    C --> X["Lỗi có cấu trúc"]
    F --> X
```

Các bước có thể được ghép trong một hàm giải mã ở triển khai nhỏ, nhưng **trách nhiệm logic phải tách bạch**:

1. **Giới hạn trước khi parse:** từ chối payload quá lớn hoặc không phù hợp với giới hạn đầu vào. Kiểm soát số byte tại HTTP server/gateway hoặc tầng đọc stream khi có thể.
2. **Parse:** chuyển byte/chuỗi thành giá trị cấu trúc. Lỗi ở đây là lỗi định dạng, không phải lỗi nghiệp vụ.
3. **Validate:** kiểm tra trường, kiểu, miền, số lượng phần tử và quan hệ giữa các trường.
4. **Normalize:** chỉ thực hiện những chuyển đổi đã được hợp đồng cho phép, chẳng hạn cắt khoảng trắng bao quanh mã; tránh tự ý “sửa” dữ liệu sai.
5. **Tạo mô hình miền:** trả ra giá trị có các bất biến tường minh; đây là ranh giới từ dữ liệu chưa tin cậy đến **dữ liệu hợp lệ cho bước kế tiếp**.
6. **Kiểm tra ngữ cảnh và quyền:** xác minh thông tin không thể suy ra từ payload một mình, ví dụ trạng thái đơn hàng, quyền người dùng, sản phẩm được đăng ký.
7. **Biến đổi và I/O:** xử lý trên mô hình đã hợp lệ; giữ nơi phát sinh tác dụng phụ rõ ràng.

Điểm mấu chốt: **xác thực dữ liệu là một phép biến đổi có thể thất bại** (*partial function*). Đầu ra nên thể hiện tường minh cả thành công và lỗi.

## 4. Ví dụ xuyên suốt: hợp đồng của đơn hàng

Giả sử hệ thống nhận một đơn hàng gồm mã đơn và danh sách dòng hàng. Bài này sử dụng hợp đồng minh họa:

| Trường | Kiểu sau xác thực | Ràng buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `orderId` | Chuỗi | Sau khi cắt khoảng trắng hai đầu, dài 1–64 ký tự | Định danh của đơn ở API ví dụ |
| `lines` | Danh sách dòng hàng | Từ 1 đến 1.000 phần tử | Các sản phẩm được đặt |
| `sku` | Chuỗi | Sau khi cắt khoảng trắng, khớp `^[A-Z0-9-]{1,32}$` | Mã sản phẩm dạng chữ hoa, số, dấu gạch nối |
| `quantity` | Số nguyên an toàn | Từ 1 đến 1.000 | Số lượng sản phẩm |
| `unitPriceVnd` | Số nguyên an toàn | Từ 0 đến 1.000.000.000 | Đơn giá bằng VND |
| Tổng tiền | Số nguyên an toàn | Tổng các tích không được vượt miền chính xác | Tiền trước thuế, phí và giảm giá |

Đây là **giới hạn minh họa** cho bài học, không phải tiêu chuẩn của mọi hệ thống bán hàng. Nếu dự án có đơn hàng lớn hơn, nhiều tiền tệ hay giá sau chiết khấu, phải điều chỉnh hợp đồng.

Đơn hàng mẫu hợp lệ:

```json
{
  "orderId": "DH-204",
  "lines": [
    { "sku": "SP-01", "quantity": 2, "unitPriceVnd": 15000 },
    { "sku": "SP-02", "quantity": 1, "unitPriceVnd": 20000 }
  ]
}
```

Kết quả tổng tiền trước các khoản điều chỉnh:

\[
T = 2 \times 15.000 + 1 \times 20.000 = 50.000 \text{ VND}
\]

Dữ liệu này **chưa chứng minh** `SP-01` có thực trong danh mục, hàng còn tồn hoặc người gửi có quyền tạo đơn. Những điều kiện đó cần kiểm tra riêng tại lớp nghiệp vụ/ủy quyền.

## 5. Không dùng ép kiểu thay cho xác thực

Trong TypeScript, ta có thể khai báo:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  orderId: string;
  lines: ReadonlyArray<OrderLine>;
}>;
```

Kiểu TypeScript giúp phát hiện nhiều lỗi **trước khi chạy**, nhưng không chặn một HTTP client gửi dữ liệu tùy ý. Đoạn sau là một lỗi thiết kế:

```ts
const raw = JSON.parse(requestBody);
const order = raw as Order; // Chỉ khẳng định kiểu, không kiểm tra.
```

Nếu `quantity` là chuỗi, TypeScript không chuyển nó thành số. Phép `as Order` không có kiểm tra runtime; phép nhân/cộng sau đó có thể nhận kết quả ngoài dự kiến.

Một giao diện an toàn hơn là:

```ts
function validateOrder(input: unknown): Result<Order> {
  // Kiểm tra runtime và tạo giá trị Order,
  // hoặc trả lỗi có cấu trúc.
}
```

Với `unknown`, code gọi buộc phải **thu hẹp kiểu** trước khi đọc các thuộc tính. Cách này giúp tránh lan truyền giả định chưa được kiểm tra vào các hàm khác.

### 5.1. `any` và `unknown` khác nhau ở đâu?

```ts
function unsafe(value: any) {
  // TypeScript thường cho phép; có thể lỗi lúc chạy.
  return value.lines[0].quantity;
}

function safer(value: unknown) {
  // Lỗi kiểu nếu bỏ kiểm tra:
  // return value.lines[0].quantity;
  return typeof value === "object" && value !== null;
}
```

`unknown` không tự làm dữ liệu hợp lệ. Nó khiến người viết code **không thể dùng giá trị như một cấu trúc đã biết trước khi kiểm tra**.

### 5.2. `readonly` không tự đóng băng runtime

Kiểu `Readonly<T>` và `ReadonlyArray<T>` ngăn nhiều phép gán trong mã TypeScript được kiểm tra kiểu, nhưng không tự tạo bản sao hoặc `Object.freeze`. Nếu cần bảo đảm không bị thay đổi khi dữ liệu đi qua các module hoặc worker, phải thiết kế quyền sở hữu, sao chép, đóng băng khi thích hợp hoặc sử dụng cấu trúc có cơ chế bất biến thực tế.

## 6. Thiết kế kết quả kiểm tra: thành công hoặc lỗi tường minh

Thay vì trả `null` cho mọi lỗi hoặc ném một ngoại lệ mơ hồ, một decoder có thể trả **hợp kiểu phân biệt**:

```ts
type Issue = Readonly<{
  path: string;
  code: "TYPE" | "REQUIRED" | "RANGE" | "FORMAT";
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<Issue> }>;
```

Ví dụ lỗi:

```json
{
  "ok": false,
  "issues": [
    {
      "path": "$.lines[0].quantity",
      "code": "TYPE",
      "message": "Cần số nguyên"
    },
    {
      "path": "$.lines[1].sku",
      "code": "FORMAT",
      "message": "SKU không đúng định dạng"
    }
  ]
}
```

Ưu điểm:

- Người gọi phải xét nhánh `ok` trước khi dùng `value`.
- Mã lỗi ổn định giúp giao diện, log và phân tích lỗi nhất quán.
- Đường dẫn chỉ rõ phần dữ liệu sai, hữu ích cho biểu mẫu và API.
- Không cần gửi nguyên payload vào thông báo lỗi; giảm nguy cơ lộ thông tin nhạy cảm trong log.

Có thể chọn **fail fast** (dừng ở lỗi đầu tiên) hoặc **collect errors** (gom một số lỗi) theo nhu cầu. Gom tất cả lỗi giúp người dùng sửa một lần, nhưng cần giới hạn số lỗi có thể trả về khi đầu vào lớn hoặc độc hại.

## 7. Bộ giải mã TypeScript đầy đủ

Đoạn mã dưới đây giả định đầu vào là giá trị đã thu được từ JSON hoặc một nguồn cần kiểm tra. Bộ giải mã thực hiện kiểm tra cấu trúc, miền số và một phép chuẩn hóa được quy định rõ: `trim()` khoảng trắng ở hai đầu của `orderId` và `sku`.

### 7.1. Hàm kiểm tra object

```ts
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}
```

Điều kiện này loại bỏ `null` và array. Nó phù hợp với ví dụ xử lý giá trị đến từ JSON; nếu nhận các đối tượng JavaScript tùy ý chứa getter, Proxy, Date hoặc prototype đặc biệt, cần chính sách rõ cho nguồn đầu vào đó. `isRecord` **chưa kiểm tra** mọi trường bên trong.

### 7.2. Kiểm tra toàn bộ đơn hàng

Đặt đoạn sau cùng tệp với các kiểu `Order`, `OrderLine`, `Issue`, `Result` và hàm `isRecord` ở trên:

```ts
function validateOrder(input: unknown): Result<Order> {
  const issues: Issue[] = [];

  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "TYPE",
        message: "Đơn hàng phải là object"
      }]
    };
  }

  const rawId: unknown = input.orderId;
  const orderId =
    typeof rawId === "string" ? rawId.trim() : "";

  if (typeof rawId !== "string") {
    issues.push({
      path: "$.orderId",
      code: "TYPE",
      message: "Cần chuỗi"
    });
  } else if (orderId.length < 1 || orderId.length > 64) {
    issues.push({
      path: "$.orderId",
      code: "RANGE",
      message: "Độ dài mã đơn phải từ 1 đến 64"
    });
  }

  const rawLines: unknown = input.lines;
  const lines: OrderLine[] = [];

  if (!Array.isArray(rawLines)) {
    issues.push({
      path: "$.lines",
      code: "TYPE",
      message: "Cần danh sách dòng hàng"
    });
  } else if (rawLines.length < 1 || rawLines.length > 1000) {
    issues.push({
      path: "$.lines",
      code: "RANGE",
      message: "Số dòng hàng phải từ 1 đến 1000"
    });
  } else {
    for (let i = 0; i < rawLines.length; i++) {
      const row: unknown = rawLines[i];
      const prefix = "$.lines[" + i + "]";

      if (!isRecord(row)) {
        issues.push({
          path: prefix,
          code: "TYPE",
          message: "Dòng hàng phải là object"
        });
        continue;
      }

      const rawSku: unknown = row.sku;
      const sku =
        typeof rawSku === "string" ? rawSku.trim() : "";

      const rawQuantity: unknown = row.quantity;
      const quantity =
        typeof rawQuantity === "number" ? rawQuantity : NaN;

      const rawPrice: unknown = row.unitPriceVnd;
      const unitPriceVnd =
        typeof rawPrice === "number" ? rawPrice : NaN;

      const skuValid =
        typeof rawSku === "string" &&
        /^[A-Z0-9-]{1,32}$/.test(sku);
      const quantityValid =
        Number.isSafeInteger(quantity) &&
        quantity >= 1 && quantity <= 1000;
      const priceValid =
        Number.isSafeInteger(unitPriceVnd) &&
        unitPriceVnd >= 0 &&
        unitPriceVnd <= 1_000_000_000;

      if (!skuValid) {
        issues.push({
          path: prefix + ".sku",
          code: typeof rawSku === "string" ? "FORMAT" : "TYPE",
          message: "SKU phải có 1–32 ký tự A–Z, 0–9 hoặc dấu -"
        });
      }
      if (!quantityValid) {
        issues.push({
          path: prefix + ".quantity",
          code: typeof rawQuantity === "number" ? "RANGE" : "TYPE",
          message: "Số lượng phải là số nguyên từ 1 đến 1000"
        });
      }
      if (!priceValid) {
        issues.push({
          path: prefix + ".unitPriceVnd",
          code: typeof rawPrice === "number" ? "RANGE" : "TYPE",
          message: "Đơn giá phải là số nguyên từ 0 đến 1 tỷ VND"
        });
      }

      if (skuValid && quantityValid && priceValid) {
        lines.push({ sku, quantity, unitPriceVnd });
      }
    }
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { orderId, lines }
  };
}
```

### 7.3. Vì sao code này kiểm soát được ranh giới?

1. **Đầu vào là `unknown`.** Không đọc trường bằng cách ép kiểu trước khi xác định object.
2. **Kiểm tra từng trường.** Một chuỗi `"2"` không được ngầm coi là số `2`.
3. **Kiểm tra số nguyên an toàn.** `NaN`, `Infinity`, số thực và số nguyên quá miền chính xác đều bị từ chối.
4. **Giới hạn số lượng phần tử.** Ngăn một mảng hàng triệu dòng đi qua vòng lặp xác thực của ví dụ.
5. **Chuẩn hóa có chủ đích.** `trim()` được áp dụng cho hai trường mã; không tự ý chuyển chữ thường thành chữ hoa.
6. **Không xuất dữ liệu thành công một phần.** Nếu có bất kỳ lỗi nào, kết quả không chứa `Order`; đối tượng hợp lệ được tạo từ các giá trị đã kiểm tra.
7. **Mô hình đầu ra có kiểu.** Phép tính phía sau không phải tiếp tục tìm kiếm kiểu của từng trường.

Bộ giải mã này dùng chính sách **bỏ qua trường không nhận diện** trong object. Nếu hợp đồng yêu cầu từ chối trường lạ, cần bổ sung kiểm tra tập tên trường cho cả đơn hàng và từng dòng; hoặc dùng thư viện schema đã cấu hình chế độ strict. Sự lựa chọn phải nhất quán giữa các dịch vụ.

Đây là decoder minh họa về cấu trúc và miền, chưa bao gồm kiểm tra tính duy nhất của mã đơn trong cơ sở dữ liệu, kiểm tra tồn kho, quyền người dùng hoặc kiểm tra nguồn giá. Những ràng buộc này thuộc bước xác thực theo ngữ cảnh.

### 7.4. Sử dụng với JSON thực tế

```ts
function parseJsonOrder(text: string): Result<Order> {
  let value: unknown;

  try {
    value = JSON.parse(text);
  } catch {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "FORMAT",
        message: "Nội dung không phải JSON hợp lệ"
      }]
    };
  }

  return validateOrder(value);
}

const payload = JSON.stringify({
  orderId: "DH-204",
  lines: [
    { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
    { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
  ]
});

const result = parseJsonOrder(payload);

if (result.ok) {
  console.log(result.value.orderId); // DH-204
  console.log(result.value.lines.length); // 2
} else {
  console.log(result.issues);
}
```

Trong ứng dụng thực, **giới hạn số byte đầu vào phải được áp dụng trước hoặc trong khi đọc payload**, không chờ đến sau `JSON.parse`. Ngoài giới hạn số dòng, nên kiểm soát tổng độ dài dữ liệu, số trường, số nút và độ sâu của tài liệu.

## 8. Từ đối tượng hợp lệ đến phép biến đổi nghiệp vụ

Khi có `Order` sau bước xác thực, phép tính tổng tiền có thể tập trung vào một nhiệm vụ:

```ts
function calculateSubtotalVnd(order: Order): number {
  let total = 0;

  for (const line of order.lines) {
    const amount = line.quantity * line.unitPriceVnd;
    const next = total + amount;

    if (!Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(next)) {
      throw new RangeError(
        "Thành tiền vượt miền số nguyên an toàn"
      );
    }

    total = next;
  }

  return total;
}

const decoded = parseJsonOrder(payload);

if (!decoded.ok) {
  console.log(decoded.issues);
} else {
  console.log(calculateSubtotalVnd(decoded.value)); // 50000
}
```

Trong giới hạn bài toán ví dụ, ngay cả tổng tối đa cũng nhỏ hơn miền số nguyên an toàn:

\[
1000\ \text{dòng} \times 1000\ \text{sản phẩm/dòng}
\times 1.000.000.000\ \text{VND/sản phẩm}
= 1.000.000.000.000.000\ \text{VND}
\]

`1.000.000.000.000.000` nhỏ hơn `Number.MAX_SAFE_INTEGER` (9.007.199.254.740.991), vì vậy số nguyên của ví dụ có thể biểu diễn chính xác bằng `number` JavaScript. Hàm vẫn kiểm tra tràn để nêu rõ ý định và để an toàn hơn nếu các giới hạn đầu vào đổi về sau.

**Vấn đề thiết kế được giải quyết:** vòng lặp tính tiền không cần xử lý `null`, chuỗi số, danh sách sai kiểu hoặc SKU có ký tự lạ. Các trường hợp đó đã được xác minh ở ranh giới. Việc tách này giúp phép biến đổi dễ kiểm thử và giảm số nhánh kiểm tra lặp lại.

### 8.1. Vì sao không phải kiểm tra mọi thứ lại từ đầu?

Nếu `calculateSubtotalVnd` là một hàm nội bộ và chỉ nhận các `Order` do decoder tạo trong phạm vi kiểm soát, ta có thể dựa vào bất biến đã thiết lập. Nếu hàm lại được gọi từ JavaScript không kiểm tra kiểu, từ plugin hoặc nhận đối tượng có thể bị sửa, mức tin cậy thay đổi; khi đó phải quyết định bổ sung phòng vệ ở ranh giới mới.

**Tin cậy là tính chất của một hợp đồng và đường đi dữ liệu, không phải chỉ của tên kiểu.**

### 8.2. Xác thực không đồng nghĩa với bất biến

Một đối tượng đã qua validate vẫn có thể bị sửa ở runtime nếu có tham chiếu có quyền ghi. Với dữ liệu chia sẻ giữa nhiều tác vụ, hãy quy định:

- Ai sở hữu giá trị sau khi validate?
- Có tạo bản sao khi chuyển qua module không?
- Có dùng cấu trúc chỉ đọc, bản chụp hoặc đóng băng runtime không?
- Có điểm nào được phép cập nhật tại chỗ để tối ưu hiệu năng?
- Nếu dữ liệu được thay đổi, trạng thái “đã kiểm tra” còn áp dụng cho giá trị mới không?

Ví dụ, nếu một module ghi `line.quantity = -1` sau khi validate, bất biến cũ đã bị phá. Kiểu `Readonly` trong TypeScript giúp hạn chế lỗi trong mã đã kiểm tra kiểu, nhưng không thay thế quy tắc quyền sở hữu runtime.

## 9. Những trường hợp dễ bị hiểu sai

### 9.1. Thiếu trường, `null` và giá trị rỗng

Ba đầu vào sau mang ý nghĩa khác nhau:

```json
{}
```

```json
{"orderId": null}
```

```json
{"orderId": ""}
```

- **Thiếu trường:** không có thuộc tính `orderId`.
- **Null:** phía gửi chủ động cung cấp `null`.
- **Chuỗi rỗng:** đúng loại chuỗi nhưng không đạt giới hạn độ dài.

Bộ giải mã có thể trả mã lỗi khác nhau để hỗ trợ chẩn đoán; ở ví dụ trên, cả ba đều không thể tạo đơn hàng hợp lệ. Khi phát triển API, cần quyết định rõ trường nào **optional**, trường nào **nullable**, và giá trị mặc định có được cho phép hay không.

Một câu lệnh như `value || defaultValue` dễ làm mất phân biệt giữa `0`, `false`, chuỗi rỗng và giá trị thiếu. Chỉ dùng `??` hay mặc định theo logic khi quy tắc hợp đồng đã được xác nhận.

### 9.2. Chuyển chuỗi sang số

`Number("2")` trả `2`, nhưng `Number("")` và `Number(" ")` trả `0`. Một số chuỗi khác có thể được diễn giải theo cú pháp số không phù hợp nghiệp vụ.

Nếu đầu vào phiên bản cũ có `quantity` ở dạng chuỗi, có thể viết **decoder phiên bản cũ** với quy tắc chuyển đổi chặt (ví dụ chỉ nhận chữ số thập phân không có khoảng trắng thừa, miền giá trị xác định), rồi chuyển về `Order` thống nhất. Không nên rải `Number(value)` vào mọi phép tính và coi đó là giải pháp xác thực.

### 9.3. Số thực, số nguyên lớn và số tiền

Trong JavaScript:

- `number` có thể là số thực, `NaN` hoặc vô cực.
- Một số nguyên vượt `Number.MAX_SAFE_INTEGER` có thể bị mất độ chính xác.
- Dùng `Float32Array` để giữ số tiền VND có thể mất giá trị chính xác.
- Đổi chuỗi thập phân thành số nhị phân rồi làm tròn sai có thể dẫn tới chênh lệch khi tính tiền.

Với phạm vi giá lớn hoặc nhiều tiền tệ, cần thiết kế biểu diễn số phù hợp: số nguyên theo đơn vị nhỏ nhất, số nguyên lớn có hợp đồng chuyển JSON, hoặc thư viện số thập phân chính xác và quy tắc làm tròn công bố. Không dùng ép kiểu làm “cách sửa” trường hợp vượt miền.

### 9.4. Trường lạ, trường trùng và khóa nguy hiểm

Đầu vào có thể chứa trường mới, trường sai tên hoặc khóa gây vấn đề khi được gộp vào object:

```json
{
  "orderId": "DH-204",
  "lines": [],
  "unexpected": true
}
```

Hợp đồng có thể chọn **từ chối trường lạ**, **bỏ qua trường lạ** hoặc **giữ trong vùng mở có giới hạn**. Mỗi lựa chọn ảnh hưởng tới khả năng tiến hóa API và nguy cơ lỗi do gõ nhầm.

JSON văn bản còn có thể chứa **khóa lặp lại** trong cùng một object. Nhiều parser, trong đó có `JSON.parse` JavaScript, chọn giá trị sau cùng; nếu ứng dụng cần phát hiện khóa lặp để bảo vệ hợp đồng, phải kiểm tra ở tầng parser/cơ chế đọc phù hợp trước khi thông tin đó bị mất.

Các khóa như `__proto__`, `constructor`, `prototype` cần được xử lý cẩn thận khi gán hoặc gộp object. `JSON.parse` không tự đồng nghĩa với prototype pollution, nhưng các phép hợp nhất dữ liệu ngoài thiếu kiểm soát có thể tạo lỗ hổng. Nên hạn chế tập khóa, dùng cơ chế sở hữu thuộc tính và tránh trộn sâu payload vào cấu hình có đặc quyền.

### 9.5. Dữ liệu hợp lệ riêng lẻ nhưng sai ở cấp tập hợp

Mỗi dòng hàng có thể hợp lệ mà toàn bộ đơn hàng vẫn vi phạm hợp đồng:

- Hai dòng có cùng SKU khi chính sách không cho phép trùng SKU.
- Tổng số lượng vượt hạn mức đặt hàng.
- Có quá nhiều dòng.
- Mã đơn trùng với đơn đã tồn tại.
- Một sản phẩm không được bán tại khu vực người dùng chọn.

Những bất biến liên trường, liên dòng hoặc liên thực thể phải được kiểm tra ở cấp phù hợp. Đừng chỉ kiểm tra từng trường và kết luận toàn bộ tài liệu đã hợp lệ về nghiệp vụ.

## 10. Validation, normalization và authorization không thể thay thế nhau

Một ví dụ API nhận yêu cầu sửa đơn:

```text
request body                 → parse + validate
mã đơn, số lượng, SKU hợp lệ  → kiểm tra quyền sửa
trạng thái đơn cho phép sửa   → kiểm tra tồn kho / giá
đủ điều kiện thực hiện       → ghi giao dịch / phát sự kiện
```

**Schema validation** kiểm tra cấu trúc và miền dữ liệu. **Business validation** kiểm tra quy tắc miền. **Authorization** kiểm tra chủ thể đang gọi có quyền trên đối tượng và hành động hay không.

Một đơn hàng hợp lệ về cấu trúc vẫn có thể bị từ chối vì người dùng không được sửa đơn đó. Đó là lỗi quyền, không nên trình bày như lỗi `quantity`.

### 10.1. Những kiểm tra có thể mất hiệu lực theo thời gian

Giả sử tại 10:00, hệ thống xác nhận tồn kho đủ 2 sản phẩm; đến 10:01, tồn kho bị giảm bởi giao dịch khác. Kết quả kiểm tra trước đó **không đảm bảo** giao dịch sau vẫn hợp lệ.

Với bất biến liên quan trạng thái chia sẻ, có thể cần transaction, khóa, optimistic concurrency hoặc kiểm tra lại sát thời điểm ghi. Không nên gói một nhãn “đã xác thực” rồi coi nó còn đúng mãi mãi cho mọi nguồn dữ liệu thay đổi.

### 10.2. Phân biệt đối tượng đã giải mã và lệnh được phép thực hiện

Có thể tách hai kiểu logic:

```ts
type CreateOrderInput = Readonly<{
  orderId: string;
  lines: ReadonlyArray<OrderLine>;
}>;

type AuthorizedCommand = Readonly<{
  input: CreateOrderInput;
  actorId: string;
  authorizationCheckedAt: number;
}>;
```

Đây chỉ là **biểu diễn minh họa** các giai đoạn. Không nên dựa vào việc đối tượng có tên `AuthorizedCommand` để thay thế kiểm tra ủy quyền thực sự hoặc kiểm tra lại khi trạng thái thay đổi. Để tránh giả mạo trạng thái “đã kiểm tra”, trong chương trình thực nên kiểm soát nơi có thể tạo kiểu đó, phạm vi sống của nó và quyền truy cập tới tác vụ ghi.

## 11. Sử dụng schema: công cụ làm rõ hợp đồng

Với dữ liệu JSON, một lược đồ như JSON Schema có thể mô tả cấu trúc và giới hạn cơ bản. Dưới đây là lược đồ **minh họa theo draft 2020-12**, phù hợp với hợp đồng ví dụ ở mục 4, ngoại trừ hành vi trim được thực hiện ở bước normalize:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderId", "lines"],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "lines": {
      "type": "array",
      "minItems": 1,
      "maxItems": 1000,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity", "unitPriceVnd"],
        "properties": {
          "sku": {
            "type": "string",
            "pattern": "^[A-Z0-9-]{1,32}$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 1000
          },
          "unitPriceVnd": {
            "type": "integer",
            "minimum": 0,
            "maximum": 1000000000
          }
        }
      }
    }
  }
}
```

**Lưu ý quan trọng:** Lược đồ trên áp dụng cho **dữ liệu trước chuẩn hóa**, nên sẽ từ chối SKU có khoảng trắng bao quanh, trong khi decoder `validateOrder` ở mục 7 có thể chấp nhận sau `trim()`. Ngoài ra, schema từ chối trường lạ còn decoder mẫu bỏ qua trường lạ. Đây là ví dụ cho thấy **hai triển khai “cùng ý tưởng hợp đồng” chưa chắc tương đương**.

Muốn thống nhất, hãy chọn một trong hai chính sách và ghi rõ:

1. **Validate nghiêm ngặt trước normalize:** từ chối đầu vào chứa khoảng trắng thừa hoặc trường lạ; đặt decoder và schema cùng quy tắc.
2. **Normalize trước validate:** chấp nhận những thay đổi được phép, ví dụ trim, rồi validate trên dữ liệu chuẩn; vẫn cần công bố rõ cách xử lý trường lạ và tránh sửa sai âm thầm.

Không nên áp dụng cả hai bộ kiểm tra với chính sách khác nhau rồi coi mọi dữ liệu “được xác thực” như nhau. Các ca kiểm thử hợp đồng phải xác minh **cùng đầu vào cho cùng quyết định chấp nhận hoặc từ chối**.

### 11.1. Schema giải quyết được gì và chưa giải quyết được gì?

Schema hữu ích để xác minh trường bắt buộc, kiểu, miền, mẫu chuỗi và cấu trúc lồng nhau. Nhưng nhiều quy tắc cần xử lý riêng:

- Định danh đơn có duy nhất trong hệ thống hay không.
- Quyền người gửi.
- SKU có trong danh mục sản phẩm không.
- Tổng tiền cần chính sách khuyến mãi, thuế, tỷ giá hay không.
- Ràng buộc nghiệp vụ phải kiểm tra theo transaction hoặc dữ liệu thời gian thực.

Schema là một phần của hợp đồng; **không phải toàn bộ logic nghiệp vụ**.

## 12. Chuyển đổi phiên bản mà không phá vỡ lõi xử lý

Một API có thể tồn tại nhiều phiên bản. Ví dụ v1:

```json
{
  "schemaVersion": 1,
  "orderId": "DH-204",
  "lines": [
    { "sku": "SP-01", "quantity": "2", "unitPriceVnd": 15000 }
  ]
}
```

Và v2:

```json
{
  "schemaVersion": 2,
  "orderId": "DH-204",
  "lines": [
    { "sku": "SP-01", "quantity": 2, "unitPriceVnd": 15000 }
  ]
}
```

Không nên để mọi hàm tính tiền tự hỏi `quantity` đang là chuỗi hay số. Một pipeline rõ hơn:

```mermaid
flowchart LR
    A["Payload v1"] --> B["Decoder v1"]
    C["Payload v2"] --> D["Decoder v2"]
    B --> E["Mô hình Order thống nhất"]
    D --> E
    E --> F["Xử lý nghiệp vụ dùng chung"]
```

Với v1, một bộ giải mã có thể chấp nhận **chuỗi số nguyên thập phân theo quy tắc rõ ràng**; với v2, yêu cầu số nguyên thực sự. Cả hai chỉ tạo `Order` sau khi kiểm tra miền, số nguyên và đơn vị.

Nên chú ý:

- Khai báo phiên bản không tự bảo đảm payload khớp phiên bản.
- Không cho phép decoder tự đoán vô hạn dựa trên trường hiện diện nếu hợp đồng không quy định.
- Khi thêm trường tùy chọn, cần xem bên nhận cũ có từ chối trường lạ không.
- Khi đổi đơn vị hoặc ý nghĩa trường, cần chiến lược migration và khả năng truy vết.
- Khi đổi biểu diễn tiền tệ, phải giữ chính xác số học và ngữ nghĩa đơn vị.

Dữ liệu lưu lâu như sự kiện hoặc bản ghi lịch sử cũng cần quy tắc đọc phiên bản cũ. “Đã ghi vào database” không làm hợp đồng cũ tự cập nhật thành hợp đồng mới.

## 13. Chuyển dữ liệu động sang biểu diễn phù hợp cho tính toán

Một lợi ích của xác thực sớm là phần xử lý có thể chọn bố trí dữ liệu phù hợp mà không phải lặp lại kiểm tra kiểu.

Giả sử cần tính doanh thu cho rất nhiều đơn hàng. Khi đã có danh sách dòng hợp lệ, chương trình có thể chuyển các trường số sang dạng cột:

```text
Đầu vào JSON
    |
    v
Kiểm tra hợp đồng, chuẩn hóa
    |
    v
List<OrderLine> hợp lệ
    |
    +--> Giao diện nghiệp vụ / API
    |
    +--> Chuyển sang mảng quantity và price
                |
                v
          Quét tính toán theo lô
```

### 13.1. Ví dụ SoA sau validation

```ts
type LineColumns = Readonly<{
  quantity: Uint16Array;
  priceVnd: Uint32Array;
}>;

function toLineColumns(order: Order): LineColumns {
  const count = order.lines.length;
  const quantity = new Uint16Array(count);
  const priceVnd = new Uint32Array(count);

  for (let i = 0; i < count; i++) {
    const line = order.lines[i];

    // Miền đã kiểm tra: 1..1000 và 0..1e9.
    // Cả hai miền đều nằm trong giới hạn của
    // Uint16 và Uint32 tương ứng.
    quantity[i] = line.quantity;
    priceVnd[i] = line.unitPriceVnd;
  }

  return { quantity, priceVnd };
}

function sumColumns(columns: LineColumns): number {
  const { quantity, priceVnd } = columns;
  if (quantity.length !== priceVnd.length) {
    throw new Error("Hai cột phải cùng số phần tử");
  }

  let total = 0;
  for (let i = 0; i < quantity.length; i++) {
    total += quantity[i] * priceVnd[i];
    if (!Number.isSafeInteger(total)) {
      throw new RangeError("Tổng vượt giới hạn an toàn");
    }
  }
  return total;
}
```

**Vì sao phải validate trước khi tạo typed array?** Typed array có thể thực hiện chuyển đổi số theo quy tắc ngôn ngữ khi gán, dẫn tới mất phần lẻ hoặc thay đổi giá trị ngoài miền nếu không kiểm tra. Chẳng hạn, ép một số âm hoặc số lớn vào kiểu nguyên không dấu có thể cho kết quả khác giá trị ban đầu. Sau khi đã kiểm tra miền, biểu diễn vật lý mới có ý nghĩa chính xác với dữ liệu nghiệp vụ.

Đây là **Structure of Arrays (SoA)** cho hai trường số. Nó có thể cải thiện tính cục bộ khi quét dữ liệu đồng nhất, nhưng cần tính cả chi phí tạo mảng, bộ nhớ và chuyển đổi dữ liệu. Không nên khẳng định SoA luôn nhanh hơn mảng bản ghi.

### 13.2. Không biến kiểu runtime thành điều kiện nghiệp vụ ngầm

Một quyết định nguy hiểm là chọn `Uint8Array` cho số lượng chỉ vì muốn tiết kiệm RAM mà không kiểm tra hợp đồng. Nếu `quantity=300`, việc gán vào số nguyên 8 bit không dấu sẽ không giữ được đúng giá trị 300.

Thiết kế đúng cần một trong hai hướng:

1. Chọn kiểu chứa đủ miền giá trị hợp lệ.
2. Thay đổi và công bố hợp đồng miền giá trị, đồng thời đảm bảo tất cả bên gửi/nhận đồng thuận.

**Bố trí dữ liệu phải phục vụ hợp đồng**, không âm thầm thay đổi nó.

## 14. Kiểm tra hợp đồng trong xử lý theo lô và luồng

Một dịch vụ có thể nhận một lô hàng nghìn sự kiện từ message queue. Mỗi sự kiện chưa tin cậy ở thời điểm tiếp nhận. Có hai chính sách thường gặp:

| Chính sách | Hành vi | Phù hợp khi |
| --- | --- | --- |
| **Atomic batch** | Có một phần tử sai thì từ chối cả lô | Cần tính toàn vẹn của toàn lô; các phần tử phụ thuộc nhau |
| **Partial acceptance** | Chỉ tiếp nhận phần tử hợp lệ, ghi nhận lỗi cho phần tử sai | Các phần tử độc lập; cần tăng khả năng xử lý luồng lớn |

Không có chính sách chung cho mọi ứng dụng. Một lô giao dịch có ràng buộc tổng thể khác với lô đo cảm biến độc lập.

### 14.1. Mẫu kết quả xử lý lô

```ts
type BatchItemResult =
  | { index: number; ok: true; value: Order }
  | { index: number; ok: false; issues: ReadonlyArray<Issue> };

function validateOrderBatch(values: readonly unknown[]): BatchItemResult[] {
  return values.map((value, index) => {
    const result = validateOrder(value);
    return result.ok
      ? { index, ok: true, value: result.value }
      : { index, ok: false, issues: result.issues };
  });
}
```

Kết quả gắn `index` giúp người gọi biết phần tử nào thất bại. Tuy nhiên, không nên tự động ghi tất cả phần tử hợp lệ xuống cơ sở dữ liệu nếu giao dịch yêu cầu tính nguyên tử của toàn bộ lô. Khi có tác dụng phụ, cần quy định idempotency, thứ tự, cách thử lại và cách xử lý lỗi một phần.

### 14.2. Những lưu ý khi dữ liệu đến liên tục

- **Giới hạn dung lượng lô:** ngăn payload gây cạn bộ nhớ.
- **Backpressure:** giảm hoặc điều tiết nhận thêm khi tốc độ đến lớn hơn tốc độ xử lý.
- **Trùng lặp:** thiết kế khóa sự kiện hoặc cơ chế xử lý lặp để tránh ghi hai lần.
- **Thứ tự:** phân biệt thứ tự nhận, thứ tự sự kiện phát sinh và phiên bản đối tượng.
- **Sự kiện đến muộn:** xác định cửa sổ tái tính hoặc chính sách từ chối.
- **Thông điệp lỗi:** có thể ghi vào vùng cách ly (*quarantine*) hoặc hàng đợi lỗi với quyền truy cập và thời hạn lưu phù hợp.
- **Giám sát:** đo tỷ lệ lỗi schema, mã lỗi phổ biến, phiên bản nguồn, độ trễ validate và số bản ghi bị từ chối.

Khi tính tổng hoặc nhóm, chỉ đưa phần tử đã kiểm tra vào lõi xử lý. Một tối ưu theo lô có thể giảm chi phí điều phối nhưng không được thay đổi quyết định chấp nhận/từ chối của hợp đồng.

## 15. Xác thực, ECS và SIMD: liên hệ với hiệu năng

Data Oriented Programming còn quan tâm tới việc giảm trạng thái biến đổi, tổ chức luồng dữ liệu và đánh giá hiệu năng dựa trên bố trí bộ nhớ.

### 15.1. ECS

Với Entity–Component–System, component thường có kiểu dữ liệu ổn định như `Position {x,y}` hoặc `Velocity {vx,vy}`. Nếu component được tạo từ JSON, file lưu game hoặc dữ liệu mạng, hãy kiểm tra hợp đồng **trước khi đưa vào kho component**.

Ví dụ: `x`, `y` phải là số hữu hạn trong miền mô phỏng. Nếu cho phép `NaN` lọt vào hệ thống vị trí, các bước tính sau có thể lan truyền giá trị không hợp lệ qua rất nhiều entity. Điều này khó tìm hơn lỗi từ chối ngay tại ranh giới.

Một số system cập nhật component tại chỗ để đạt hiệu năng. Bất biến phải được giữ qua các cập nhật đó; việc “component từng qua validate” không bảo đảm nó còn hợp lệ sau mọi phép biến đổi.

### 15.2. SIMD và tính cục bộ

Sau bước kiểm tra, dữ liệu số có cấu trúc đồng nhất có thể được đặt trong mảng liên tục để tăng khả năng truy cập tuyến tính và hỗ trợ một số cách vector hóa.

Tuy nhiên:

- SIMD (*Single Instruction, Multiple Data*) phụ thuộc cả thuật toán, compiler/runtime và phần cứng.
- Mảng typed array **không tự chứng minh** code đã được thực thi bằng SIMD.
- Dữ liệu `Float32Array` có sai số khác số thực double; phải kiểm chứng yêu cầu chính xác.
- Chi phí validate, chuyển đổi và cấp phát có thể chiếm nhiều hơn chi phí vòng lặp nếu dữ liệu chỉ được xử lý một lần.

Vì vậy, cần benchmark cả **lõi tính toán** lẫn **toàn bộ pipeline** từ nhận dữ liệu tới kết quả.

### 15.3. Không để tối ưu làm sai hợp đồng

Trong hệ thống hiệu năng cao, có thể kết hợp kiểm tra và biến đổi vào một lượt duyệt để giảm cấp phát, nhưng phải giữ được các đặc tính:

- Không có giá trị chưa kiểm tra được dùng cho hành động nguy hiểm.
- Lỗi vẫn được xác định rõ nguồn và cách xử lý.
- Không công bố một phần kết quả khi chính sách yêu cầu toàn bộ thao tác nguyên tử.
- Chuyển đổi số giữ đúng miền và đơn vị.
- Không để dữ liệu lỗi làm hỏng trạng thái của các phần tử hợp lệ khác.

Một thiết kế hiệu quả phải **vừa đúng vừa nhanh** theo mục tiêu được đo.

## 16. Chi phí xác thực và cách đo hợp lý

Xác thực có chi phí, nhưng loại bỏ nó có thể khiến lỗi xuất hiện ở nơi khó chẩn đoán. Điều cần làm là **đo và bố trí chi phí đúng chỗ**.

### 16.1. Những đại lượng nên đo

| Chỉ số | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| Parse latency | Thời gian giải mã định dạng | Payload có quá lớn hoặc quá sâu? |
| Validation latency | Thời gian kiểm tra schema và miền | Có đang kiểm tra lặp lại cùng dữ liệu? |
| Error rate | Tỷ lệ bị từ chối theo lý do | Nguồn nào đang gửi dữ liệu sai? |
| Throughput | Số bản ghi/giây đã xử lý | Tầng validate có thành điểm nghẽn? |
| Peak memory | Bộ nhớ đỉnh | Có tạo nhiều bản sao dữ liệu không? |
| End-to-end latency | Từ nhận đến kết quả | Batch, I/O, kiểm tra quyền chiếm bao nhiêu? |
| Conversion cost | Chi phí sang bố trí AoS/SoA | Có được phân bổ qua nhiều lượt quét không? |
| Tail latency (p95/p99) | Độ trễ trong các phần trăm chậm | Có GC, payload ngoại lệ hoặc khóa nóng? |

Khi đo, hãy cố định dữ liệu mẫu, phân bố giá trị, tỷ lệ lỗi, phiên bản code, môi trường và số lần lặp. Một bộ dữ liệu chỉ gồm đầu vào hoàn hảo sẽ không phản ánh chi phí tạo thông báo lỗi, giới hạn kích thước hoặc trường hợp schema phức tạp.

### 16.2. Hai phạm vi đo cần tách

1. **Decoder-only:** từ `unknown` đến `Result<Order>`, đo chi phí validate/normalize.
2. **End-to-end:** từ nhận payload đến tính toán và hoàn tất thao tác, bao gồm parse, validate, kiểm tra quyền, chuyển bố trí và I/O nếu có.

Nếu một thuật toán tổng rất nhanh nhưng parse/validate chiếm phần lớn thời gian, tối ưu SIMD ở vòng tính tổng có thể chỉ cải thiện nhỏ cho toàn bộ yêu cầu. Nếu một bộ dữ liệu được validate một lần rồi quét hàng trăm lần, chi phí validate được phân bổ khác đi.

## 17. Kiểm thử ranh giới tin cậy

Kiểm thử decoder nên tập trung vào **hợp đồng** chứ không chỉ kiểm tra rằng code chạy không ném exception.

### 17.1. Ma trận test tối thiểu

| Nhóm ca | Dữ liệu | Kết quả kỳ vọng |
| --- | --- | --- |
| Hợp lệ cơ bản | Hai dòng, số lượng và giá đúng | `ok=true`, tổng 50.000 VND |
| Đầu vào không phải object | `null`, số, mảng | Từ chối cấu trúc gốc |
| Thiếu trường | Không có `orderId` hoặc `lines` | Từ chối |
| Sai kiểu | `quantity: "2"` | Từ chối |
| Sai miền | `quantity: -1`, `unitPriceVnd: -5` | Từ chối |
| Số thực | `quantity: 1.5` | Từ chối |
| Không hữu hạn | `NaN`/`Infinity` trong giá trị JavaScript đầu vào | Từ chối |
| Mảng rỗng | `lines: []` | Từ chối |
| Quá nhiều dòng | 1.001 dòng | Từ chối trước khi duyệt phần tử |
| SKU sai mẫu | `sku: "sp 01"` | Từ chối |
| Chuẩn hóa được cho phép | `sku: " SP-01 "` | Chấp nhận và trim theo chính sách decoder |
| Cận trên | `quantity=1000`, `unitPriceVnd=1_000_000_000` | Chấp nhận nếu hợp đồng cho phép |
| JSON lỗi cú pháp | Thiếu dấu ngoặc hoặc dấu phẩy | Trả lỗi parse |
| Trường lạ | `extra: true` | Phụ thuộc chính sách strict hay ignore; phải kiểm thử đúng lựa chọn |
| Hành vi quyền | Dữ liệu đúng nhưng người gọi không có quyền | Từ chối ở tầng authorization |

Các ca `NaN` và `Infinity` không thể xuất hiện nguyên văn như số trong **văn bản JSON hợp lệ**, nhưng có thể xuất hiện nếu `validateOrder` nhận giá trị trực tiếp từ JavaScript. Cần phân biệt hai đường vào khi thiết kế test.

### 17.2. Ví dụ test TypeScript đơn giản

Giả sử các hàm đã định nghĩa ở mục 7:

```ts
const validOrder = {
  orderId: "DH-204",
  lines: [
    { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
    { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
  ]
};

const accepted = validateOrder(validOrder);
if (!accepted.ok) {
  throw new Error("Đơn hàng hợp lệ bị từ chối");
}
if (calculateSubtotalVnd(accepted.value) !== 50000) {
  throw new Error("Sai tổng tiền");
}

const invalidOrder = {
  orderId: "DH-205",
  lines: [
    { sku: "SP-01", quantity: "2", unitPriceVnd: 15000 }
  ]
};

const rejected = validateOrder(invalidOrder);
if (rejected.ok) {
  throw new Error("Đầu vào sai kiểu được chấp nhận");
}
if (!rejected.issues.some(
  (issue) => issue.path === "$.lines[0].quantity"
)) {
  throw new Error("Thiếu thông tin vị trí lỗi");
}
```

### 17.3. Kiểm thử tính chất (*property-based testing*)

Ngoài ví dụ cố định, có thể sinh dữ liệu hợp lệ theo hợp đồng và kiểm tra các bất biến như:

- Mọi `Order` do decoder trả `ok=true` đều có từ 1 đến 1.000 dòng.
- Mọi dòng có số lượng và đơn giá trong miền cho phép.
- Tổng tiền không âm.
- Việc chuyển `Order` sang biểu diễn cột không làm đổi tổng tiền.
- Cùng đầu vào hợp lệ, phép biến đổi thuần cho cùng đầu ra.
- Dữ liệu sai kiểu hoặc sai miền không bao giờ tạo kết quả `ok=true`.

Với dữ liệu sinh ngẫu nhiên, hãy cố định seed và lưu lại ca tối thiểu gây lỗi; riêng các ca biên nguy hiểm nên tạo tường minh để đảm bảo được kiểm tra.

## 18. Quy trình rà soát khi triển khai thực tế

Trước khi cho phép một nguồn dữ liệu mới sử dụng chức năng nghiệp vụ, hãy rà soát theo thứ tự:

1. **Nguồn và phạm vi tin cậy:** đầu vào đến từ đâu, có thể sai kiểu hay bị thay đổi trong khi sử dụng không?
2. **Hợp đồng:** tên trường, kiểu, miền, đơn vị, số lượng tối đa, phiên bản và quy tắc null/optional là gì?
3. **Giới hạn tài nguyên:** bao nhiêu byte, độ sâu, số phần tử, thời gian chờ và số lỗi được trả về?
4. **Parse và normalize:** chuyển đổi nào được phép? Có chuyển mất thông tin hoặc làm thay đổi ý nghĩa không?
5. **Validate:** nơi duy nhất nào chịu trách nhiệm tạo dữ liệu có bất biến rõ?
6. **Kiểm tra theo ngữ cảnh:** còn cần tra cứu quyền, trạng thái, tồn kho hoặc tham chiếu nào?
7. **Quyền sở hữu sau validate:** ai có thể sửa giá trị? Điều gì làm kết quả xác thực hết hiệu lực?
8. **Lỗi và quan sát:** lỗi có mã, đường dẫn và cách xử lý rõ, không ghi lộ dữ liệu nhạy cảm?
9. **Xử lý theo lô và hiệu năng:** phép tính nóng có cần biểu diễn khác? Chi phí chuyển đổi có đáng không?
10. **Kiểm thử và tiến hóa:** có test hợp đồng, ca biên, dữ liệu cũ và chiến lược đổi phiên bản?

Mẫu mô tả ngắn có thể dùng trong tài liệu thiết kế:

```text
Tên biên nhận: POST /orders
Nguồn: HTTP client chưa tin cậy
Định dạng: JSON; giới hạn byte ở HTTP layer
Schema: Order v2
Normalize: trim orderId và sku (được công bố)
Validate: kiểu, miền, số dòng và giới hạn số nguyên
Kết quả: Result<Order>
Ngữ cảnh: kiểm tra quyền tạo đơn; kiểm tra SKU/tồn kho
Tác dụng phụ: chỉ ghi khi toàn bộ điều kiện thỏa
Lỗi: mã + đường dẫn; không log toàn bộ payload
Vòng đời: giá trị decoded chỉ dùng trong một request
Đo lường: parse ms, validate ms, tỷ lệ lỗi, p95
Kiểm thử: hợp lệ, sai loại, số biên, dữ liệu cũ
```

## 19. Những sai lầm phổ biến

| Nhầm lẫn | Hệ quả | Cách sửa |
| --- | --- | --- |
| “`JSON.parse` thành công tức là hợp lệ.” | Trường có thể thiếu, sai kiểu hoặc sai miền | Validate sau parse |
| “`as Order` làm dữ liệu thành `Order`.” | Lỗi bị trì hoãn tới lúc tính toán | Nhận `unknown` và giải mã runtime |
| “Dữ liệu đến từ database nên tin được.” | Schema cũ hoặc dữ liệu không nhất quán lọt vào lõi | Kiểm tra ở ranh giới phù hợp và có migration |
| “Có kiểu TypeScript là bất biến runtime.” | Đối tượng vẫn có thể bị sửa | Quản lý ownership và bản sao khi cần |
| “Mọi chuỗi số cứ dùng `Number()`.” | Chuyển ngầm ngoài ý muốn, ví dụ chuỗi rỗng thành 0 | Quy định rõ cú pháp đầu vào và miền số |
| “Chỉ kiểm tra từng trường là đủ.” | Lỗi liên trường, liên bản ghi hoặc ngữ cảnh | Kiểm tra bất biến ở cấp phù hợp |
| “Schema xác nhận quyền truy cập.” | Người dùng có thể thao tác dữ liệu của người khác | Authorization độc lập |
| “Đã kiểm tra tồn kho thì không bao giờ thay đổi.” | Race condition khi ghi | Transaction, đồng bộ hoặc kiểm tra lại |
| “Cứ cho dữ liệu sai vào typed array rồi sửa sau.” | Giá trị bị cắt, đổi dấu hoặc mất chính xác | Validate miền trước khi chuyển bố trí |
| “Gom hết lỗi luôn tốt.” | Payload lớn gây tốn CPU/RAM khi tạo lỗi | Đặt giới hạn kích thước và số lỗi |
| “Có SoA là đã dùng SIMD.” | Kết luận hiệu năng thiếu căn cứ | Đo workload và xác minh cơ chế thực thi |
| “Một decoder dùng mãi cho mọi phiên bản.” | Dữ liệu cũ bị hiểu sai hoặc từ chối không nhất quán | Decoder/migration theo phiên bản |

## 20. Bài tập thực hành

### Bài 1 — Phân biệt các lớp hợp lệ

Một payload JSON chứa `orderId` và `lines` đúng kiểu, nhưng SKU không tồn tại và người gọi không có quyền tạo đơn. Hãy chỉ ra lớp nào có thể chấp nhận dữ liệu, lớp nào phải từ chối và vì sao.

### Bài 2 — Dự đoán decoder

Với hợp đồng và `validateOrder` ở mục 7, hãy xác định kết quả của các trường hợp:

- `quantity: "2"`.
- `quantity: 1.5`.
- `sku: " SP-01 "`.
- `sku: "sp-01"`.
- `unitPriceVnd: 0`.
- `lines: []`.
- `lines` có 1.001 phần tử hợp lệ.
- Có thêm trường `couponCode` ngoài hợp đồng minh họa.

Với ca được chấp nhận, giải thích có xảy ra chuẩn hóa nào không.

### Bài 3 — Thiết kế kết quả lỗi

Một API nhận 500 bản ghi cảm biến và có 12 bản ghi sai kiểu nhiệt độ. Hãy phác thảo cấu trúc kết quả khi hệ thống chấp nhận một phần lô, giữ được chỉ số bản ghi sai. Trường hợp nào bạn sẽ từ chối cả lô?

### Bài 4 — Giá trị tiền và giới hạn số

Một hệ thống mở rộng đơn giá tối đa lên `10^14` VND và mỗi đơn có 10.000 dòng. Vì sao không thể giữ nguyên giả định “tổng tiền luôn là số nguyên an toàn JavaScript”? Đề xuất hướng biểu diễn và các ca kiểm thử cần bổ sung.

### Bài 5 — Xác thực trước SoA

Bạn chuyển các giá trị `quantity` sang `Uint8Array` để chạy vòng lặp nhanh. Hợp đồng cho phép số lượng tối đa 1.000. Hãy chỉ ra ví dụ làm mất dữ liệu và hai cách sửa.

### Bài 6 — Tiến hóa API

API v1 nhận `quantity` là chuỗi gồm chữ số thập phân, API v2 nhận số nguyên. Thiết kế luồng giải mã để cả hai phiên bản dùng chung hàm tính tổng, đồng thời vẫn từ chối chuỗi rỗng, số âm và giá trị ngoài miền.

### Bài 7 — Thiết kế test

Viết danh sách tối thiểu 10 trường hợp test cho decoder nhận danh sách người dùng với mỗi người gồm `userId`, `email` và `active`. Làm rõ các bất biến bạn tự chọn và phân biệt lỗi cú pháp, kiểu, miền, trùng lặp và ngữ cảnh.

<details>
<summary>Gợi ý đáp án</summary>

- **Bài 1:** Cú pháp và cấu trúc có thể hợp lệ; kiểm tra SKU tồn tại và authorization phải từ chối. Một object đúng kiểu không chứng minh người gọi có quyền hoặc mặt hàng hợp lệ theo trạng thái hiện tại.
- **Bài 2:** Chuỗi `"2"`, số thực `1.5`, SKU chữ thường, mảng rỗng và mảng 1.001 phần tử bị từ chối. SKU `" SP-01 "` được trim rồi chấp nhận; giá bằng 0 hợp lệ. Trường `couponCode` bị bỏ qua theo chính sách hiện tại của decoder ví dụ (không được lưu trong `Order`); khi dùng schema strict ở mục 11 thì sẽ bị từ chối.
- **Bài 3:** Trả danh sách thành công cùng danh sách lỗi có `index`, `code` và `path`. Từ chối toàn bộ lô khi một phần tử sai có thể làm vi phạm invariant tổng thể hoặc khi giao dịch cần atomicity.
- **Bài 4:** Tổng tiềm năng tới `10^14 × số lượng × 10.000`, vượt `Number.MAX_SAFE_INTEGER` trong nhiều trường hợp. Cần chọn số nguyên lớn hoặc số thập phân chính xác, định nghĩa cách serialize và kiểm tra tràn/đơn vị; bổ sung ca cận trên và kiểm tra làm tròn.
- **Bài 5:** `quantity=300` vượt giá trị lớn nhất 255 của `Uint8Array`, có thể bị chuyển thành 44 khi gán. Dùng `Uint16Array` đủ miền hoặc thay đổi hợp đồng tối đa 255 nếu nghiệp vụ thực sự cho phép và cập nhật tất cả bên liên quan.
- **Bài 6:** Chọn decoder theo phiên bản, v1 chỉ nhận chuỗi khớp biểu thức số nguyên thập phân có kiểm tra, v2 chỉ nhận number nguyên an toàn; cả hai chuyển về một mô hình `Order` chung. Hàm tính tổng chỉ nhận mô hình này.
- **Bài 7:** Có thể dùng các ca JSON sai cú pháp, thiếu mảng, mảng rỗng nếu bị cấm, sai kiểu phần tử, thiếu `userId`, email không đúng format đã công bố, `active` không phải boolean, `userId` trùng, vượt số phần tử tối đa, chuỗi quá dài, email đúng format nhưng domain chưa được xác minh và người gọi không có quyền. Nêu rõ những kiểm tra nào là dữ liệu và những kiểm tra nào cần hệ thống ngoài.

</details>

## 21. Thuật ngữ và kết luận

- **Untrusted data — Dữ liệu chưa tin cậy:** giá trị chưa có căn cứ đầy đủ để sử dụng theo hợp đồng của chức năng.
- **Trust boundary — Ranh giới tin cậy:** điểm chuyển trách nhiệm giữa nguồn dữ liệu và phần mã xử lý có các giả định xác định.
- **Parsing — Phân tích cú pháp:** biến dữ liệu biểu diễn bằng chuỗi/byte thành giá trị có cấu trúc.
- **Validation — Xác thực/kiểm tra hợp lệ dữ liệu:** kiểm tra cấu trúc, kiểu, miền và bất biến.
- **Normalization — Chuẩn hóa:** chuyển dữ liệu sang biểu diễn thống nhất theo quy tắc công bố.
- **Decoder — Bộ giải mã có kiểm tra:** nhận dữ liệu chưa biết, trả mô hình hợp lệ hoặc lỗi tường minh.
- **Result / discriminated union:** kiểu kết quả biểu diễn rõ nhánh thành công hoặc lỗi.
- **Invariant — Bất biến:** điều kiện phải giữ tại một giai đoạn xác định của vòng đời dữ liệu.
- **Schema — Lược đồ:** đặc tả trường, kiểu, miền giá trị và ràng buộc hình dạng.
- **Semantic validation — Kiểm tra ngữ nghĩa:** quy tắc nghiệp vụ như tổng tiền, mối quan hệ hoặc mã tham chiếu.
- **Authorization — Kiểm tra quyền:** quyết định ai được thực hiện hành động nào với dữ liệu nào.
- **Ownership — Quyền sở hữu:** trách nhiệm thay đổi, chia sẻ và giải phóng dữ liệu.
- **Data layout — Bố trí dữ liệu:** cách tổ chức các giá trị trong bộ nhớ phục vụ mẫu truy cập.
- **Batch processing — Xử lý theo lô:** kiểm tra hoặc tính toán nhiều phần tử cùng nhóm trong một lần xử lý.
- **SIMD — Single Instruction, Multiple Data:** một cơ chế thực thi để áp dụng phép toán lên nhiều phần tử dữ liệu.

Khi xây dựng phần mềm theo hướng dữ liệu, **đừng bắt đầu bằng giả định rằng dữ liệu ngoài đã đúng**. Hãy tiếp nhận qua một hợp đồng rõ, kiểm tra và chuẩn hóa theo chính sách được công bố, tạo mô hình miền có bất biến, rồi mới chuyển dữ liệu vào phép biến đổi hoặc cấu trúc tối ưu cho hiệu năng. Nhờ đó, tính đúng đắn được kiểm soát ở ranh giới, phần xử lý có thể đơn giản và độc lập hơn, còn các quyết định như xử lý theo lô, bố trí SoA, ECS hay SIMD được đưa ra dựa trên workload và bằng chứng đo lường.
