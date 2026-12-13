# Phân biệt lỗi cấu trúc, lỗi chuyển đổi và lỗi nghiệp vụ

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **lỗi cấu trúc (structural error)**, **lỗi chuyển đổi (conversion error)** và **lỗi nghiệp vụ (business/domain error)** theo điều kiện phát sinh và trách nhiệm xử lý.
2. Thiết kế một đường đi dữ liệu rõ ràng: **đầu vào thô → kiểm tra cấu trúc → chuyển đổi/chuẩn hóa → kiểm tra quy tắc miền → dữ liệu hợp lệ để xử lý**.
3. Xây dựng hợp đồng lỗi có **mã lỗi ổn định, loại lỗi, đường dẫn trường và thông điệp**; lựa chọn cách báo một lỗi hoặc nhiều lỗi.
4. Viết ví dụ TypeScript với kiểu `unknown`, kiểm tra tại runtime, phép chuyển đổi có kiểm soát và kết quả `Result` tường minh.
5. Phân định lỗi đầu vào dự kiến với lỗi hệ thống, biết cách ánh xạ lỗi tới API, logging, kiểm thử và xử lý theo lô.
6. Giải thích vì sao phát hiện lỗi ở đúng ranh giới giúp giảm trạng thái biến đổi khó kiểm soát mà vẫn phù hợp với các yêu cầu hiệu năng.

## 1. Vì sao phải phân loại lỗi?

Trong Data-Oriented Programming (DOP), dữ liệu là thành phần trung tâm: hệ thống cần biết dữ liệu đang có **hình dạng gì**, có thể **diễn giải** thành kiểu/đơn vị nào và **đáp ứng quy tắc nghiệp vụ** hay chưa. Nếu gộp mọi vấn đề thành một thông báo `"Invalid data"`, người dùng không biết phải sửa gì; người phát triển cũng không biết lỗi nằm ở bước kiểm tra schema, ở phép parse hay ở luật nghiệp vụ.

Xét ba request gửi đến API lập đơn hàng:

```json
// Ví dụ A: quantityText là number, khác hợp đồng kiểu string.
{
  "customerId": "C-77",
  "lines": [{ "sku": "BOOK-7", "quantityText": 2 }]
}
```

```json
// Ví dụ B: đúng kiểu string nhưng không chuyển được sang số nguyên.
{
  "customerId": "C-77",
  "lines": [{ "sku": "BOOK-7", "quantityText": "2.5" }]
}
```

```json
// Ví dụ C: chuyển được sang số nguyên 0 nhưng vi phạm quy tắc bán hàng.
{
  "customerId": "C-77",
  "lines": [{ "sku": "BOOK-7", "quantityText": "0" }]
}
```

Ba giá trị gây ra ba loại vấn đề khác nhau:

- **A — cấu trúc:** trường có kiểu không đúng như hợp đồng dữ liệu thô.
- **B — chuyển đổi:** chuỗi tồn tại và đúng kiểu, nhưng không thể chuyển theo quy tắc “số nguyên không âm viết dạng thập phân”.
- **C — nghiệp vụ:** số `0` là một số nguyên hợp lệ sau chuyển đổi, nhưng số lượng đặt hàng phải lớn hơn 0.

Cách phân chia này đặc biệt hữu ích khi một hệ thống xử lý dữ liệu từ nhiều nguồn: HTTP, file CSV, message queue, cơ sở dữ liệu cũ hoặc sự kiện liên dịch vụ. Nó tạo ra **ranh giới tin cậy rõ ràng**, giúp từng hàm xử lý chỉ phải làm đúng một nhiệm vụ.

> Phân loại lỗi là **một hợp đồng do hệ thống lựa chọn**, không phải quy luật cố định của ngôn ngữ lập trình. Cùng một giá trị có thể được gọi khác nhau nếu schema đầu vào khác. Hãy viết rõ “đầu vào nào được chấp nhận” trước khi quyết định tên loại lỗi.

## 2. Ba loại lỗi dưới góc nhìn hợp đồng dữ liệu

| Loại | Câu hỏi kiểm tra | Ví dụ | Nơi phát hiện phù hợp | Hướng xử lý |
|---|---|---|---|---|
| **Cấu trúc** | Có đủ trường, đúng kiểu, đúng dạng object/list và biến thể dữ liệu không? | `lines` phải là mảng nhưng nhận chuỗi; thiếu `customerId` | Kiểm tra schema/shape ở biên | Yêu cầu sửa cấu trúc payload hoặc phiên bản schema |
| **Chuyển đổi** | Giá trị có thể chuyển từ biểu diễn bên ngoài sang kiểu/đơn vị chuẩn một cách không mơ hồ không? | `"12.5"` thành số nguyên; ngày không hợp lệ; số vượt miền an toàn | Parser/converter tường minh | Trả lỗi định dạng, đơn vị, precision hoặc phạm vi biểu diễn |
| **Nghiệp vụ** | Giá trị đã có kiểu/ngữ nghĩa đúng có thỏa luật của miền trong bối cảnh hiện tại không? | Số lượng `0`; hết tồn kho; đơn đã đóng; vượt hạn mức | Hàm kiểm tra miền/use case | Từ chối hoặc đề nghị hành động hợp lệ theo quy tắc |

**Một ví dụ khác — ngày giao hàng:**

- Gửi `{ "deliveryDate": 42 }` trong khi hợp đồng yêu cầu chuỗi là lỗi cấu trúc.
- Gửi `"ngày mai"` trong khi converter chỉ nhận ngày ISO `YYYY-MM-DD` là lỗi chuyển đổi.
- Gửi ngày hợp lệ nhưng trước ngày hiện tại hoặc ngoài khung giao hàng của đơn vị vận chuyển có thể là lỗi nghiệp vụ.

Quy tắc cần được mô tả rõ để hai nhóm phát triển không báo lỗi khác nhau cho cùng một input.

### 2.1. Lỗi cú pháp đầu vào nằm ở đâu?

Trước khi kiểm tra cấu trúc, trình đọc có thể không parse được JSON vì thiếu dấu phẩy hoặc dấu ngoặc:

```text
{ "customerId": "C-77", "lines": [
```

Đây chính xác là **lỗi cú pháp hoặc giải mã (syntax/decoding error)** ở tầng giao thức. Một API có thể đặt nó vào nhóm lỗi cấu trúc ở ranh giới đầu vào, hoặc định nghĩa một loại `SYNTAX` riêng. Trong bài học này, ta giả định adapter đã parse thành một giá trị JavaScript kiểu `unknown`; ví dụ TypeScript bắt đầu từ bước kiểm tra cấu trúc. Đừng coi lỗi JSON syntax là lỗi nghiệp vụ.

Tương tự, timeout mạng, mất kết nối database hay hết bộ nhớ là **lỗi hệ thống/vận hành**, không thuộc ba loại lỗi dữ liệu dự kiến trên. Chúng cần chiến lược xử lý và quan sát riêng.

## 3. Nhìn lỗi như sự thất bại của một hợp đồng theo giai đoạn

Một đường xử lý dữ liệu có thể mô tả như sau:

```mermaid
flowchart TD
    A["Nguồn bên ngoài<br/>JSON / CSV / queue"] --> P["Decode / parse"]
    P --> S["Kiểm tra cấu trúc<br/>shape, required, types"]
    S -->|Hợp lệ| C["Chuyển đổi và chuẩn hóa<br/>units, numbers, dates"]
    S -->|Không hợp lệ| E1["STRUCTURE errors"]
    C -->|Hợp lệ| B["Kiểm tra nghiệp vụ<br/>invariants, state, catalog"]
    C -->|Không hợp lệ| E2["CONVERSION errors"]
    B -->|Hợp lệ| D["Dữ liệu miền<br/>đủ điều kiện xử lý"]
    B -->|Không hợp lệ| E3["BUSINESS errors"]
    D --> U["Use case / thay đổi trạng thái"]
```

Mỗi hộp nên có một hợp đồng đầu vào và đầu ra cụ thể:

\[
\begin{aligned}
\operatorname{checkShape}&: \text{unknown}\to\operatorname{Result}(\text{RawDTO}, \text{StructureIssues})\\
\operatorname{convert}&: \text{RawDTO}\to\operatorname{Result}(\text{DomainInput}, \text{ConversionIssues})\\
\operatorname{checkBusiness}&: \text{DomainInput}\times\text{Snapshot}\to\operatorname{Result}(\text{AcceptedData}, \text{BusinessIssues})
\end{aligned}
\]

**Snapshot** ở đây là thông tin ngữ cảnh đã được lấy từ nguồn tin cậy tại một thời điểm, ví dụ danh mục giá và tồn kho. Hàm nghiệp vụ có thể dùng snapshot làm tham số để không phải tự gọi database.

Việc có ba giai đoạn không bắt buộc phải tạo ba lớp, ba service hay ba HTTP endpoint. Với chức năng nhỏ, có thể triển khai bằng các hàm trong một module. Điều quan trọng là **nguyên nhân lỗi và thời điểm phát hiện rõ ràng**.

### 3.1. Cùng một giá trị, loại lỗi phụ thuộc hợp đồng

Giả sử trường `quantity` trên API được định nghĩa là **số nguyên JSON**, không phải chuỗi:

```json
{ "quantity": 2.5 }
```

Nếu schema yêu cầu số nguyên ngay ở tầng cấu trúc, đây là lỗi cấu trúc/schema. Nếu schema chỉ yêu cầu `number`, việc `2.5` bị từ chối ở bước lượng đặt hàng phải nguyên có thể được xếp là lỗi nghiệp vụ. Nếu hệ thống nhận chuỗi `"2.5"` rồi cố chuyển sang integer, đó là lỗi chuyển đổi.

Không cần tranh luận tên “đúng tuyệt đối”; cần thống nhất **quy tắc, mã lỗi và cách xử lý** giữa những nơi cùng dùng hợp đồng.

## 4. Thiết kế thông tin lỗi như dữ liệu có cấu trúc

Chỉ trả một chuỗi `"Sản phẩm không hợp lệ"` thường không đủ. Lỗi cần có mã ổn định và vị trí để client biết trường nào gây lỗi.

Một dạng kết quả tham khảo:

```json
{
  "ok": false,
  "issues": [
    {
      "category": "CONVERSION",
      "code": "INVALID_INTEGER_TEXT",
      "path": "$.lines[0].quantityText",
      "message": "Số lượng phải được viết bằng chữ số nguyên không âm."
    }
  ]
}
```

Các thành phần:

| Trường | Ý nghĩa | Lưu ý |
|---|---|---|
| `category` | Nhóm nguyên nhân chính | `STRUCTURE`, `CONVERSION`, `BUSINESS` |
| `code` | Định danh lỗi để xử lý bằng chương trình | Ổn định, không phụ thuộc ngôn ngữ hiển thị |
| `path` | Vị trí dữ liệu gây lỗi | `$.lines[0].quantityText` hoặc JSON Pointer, cần quy ước thống nhất |
| `message` | Mô tả dễ hiểu | Có thể dịch theo ngôn ngữ người dùng |
| `details` (tùy chọn) | Giới hạn hoặc giá trị kỳ vọng có thể công khai | Không tiết lộ thông tin nhạy cảm |

Không nên để client phân tích `message` vì thông điệp có thể thay đổi theo ngôn ngữ, cách diễn đạt hoặc chính sách sản phẩm. Hãy dựa vào `code` và `path` để đánh dấu trường, hiển thị hướng dẫn hoặc đưa ra thao tác tiếp theo.

### 4.1. Fail-fast và gom nhiều lỗi

Hai chiến lược thường gặp:

- **Fail-fast:** dừng khi phát hiện lỗi đầu tiên; phù hợp luồng cần kiểm tra tuần tự, lỗi phụ thuộc nhau hoặc không nên tiết lộ thêm thông tin.
- **Collect errors:** thu thập nhiều lỗi độc lập trong một lượt; hữu ích với biểu mẫu có hàng chục trường hoặc file import lớn, giúp người dùng sửa một lần.

Không được chạy kiểm tra nghiệp vụ trên dữ liệu chưa chuyển đổi xong chỉ để “gom đủ lỗi”. Ví dụ, khi `quantityText` chứa `"abc"`, phép tính số lượng không nên chạy với giá trị `NaN`. Nếu gom lỗi nhiều giai đoạn, cần phân nhánh theo từng bản ghi/trường đã được xác nhận hợp lệ và giữ nguyên quan hệ phụ thuộc giữa các bước.

### 4.2. Bảo mật khi báo lỗi

Các lỗi như “tài khoản khác đang sở hữu đơn” hoặc “SKU bí mật có trong kho khác” có thể tiết lộ dữ liệu không được phép. Tầng ứng dụng phải kiểm tra quyền và có thể trả mã chung như `NOT_FOUND` hoặc `FORBIDDEN` theo chính sách an toàn. Lỗi nội bộ cần được ghi log có kiểm soát, không gửi stack trace hoặc chuỗi SQL thô tới client.

## 5. Ví dụ TypeScript: đặt hàng theo một đường ống ba giai đoạn

Ta xây dựng API giả định nhận payload:

```json
{
  "customerId": "C-77",
  "lines": [
    { "sku": "BOOK-7", "quantityText": "2" },
    { "sku": "PEN-1", "quantityText": "3" }
  ]
}
```

**Giả định của ví dụ:**

- Đầu vào là một object có `customerId: string` và `lines` là mảng các object `{ sku: string, quantityText: string }`.
- `quantityText` dùng chuỗi chữ số thập phân; có thể có khoảng trắng ở hai đầu, nhưng **không chấp nhận** `"02"`, `"2.0"`, `"+2"` hoặc `"2e3"`.
- Chuyển đổi chỉ cho phép số nguyên thuộc miền an toàn của JavaScript `number`; `"0"` **chuyển đổi hợp lệ**, sau đó bị từ chối theo luật đặt hàng.
- Mỗi đơn phải có ít nhất một dòng; SKU không rỗng, không trùng; số lượng mỗi dòng từ 1 đến 100 và không vượt tồn kho được biết.
- Giá bằng số nguyên VND lấy từ **snapshot catalog tin cậy**, không tin đơn giá do client tự gửi.
- Ví dụ chỉ mô tả bước thẩm định và tạo **báo giá đơn hàng**, chưa đặt giữ kho, chưa thu tiền hay ghi đơn vào database.

Các đoạn TypeScript ở phần 5 được trình bày theo thứ tự và có thể ghép vào cùng một file để thử.

### 5.1. Kiểu kết quả và phân loại lỗi

```typescript
type ErrorCategory = "STRUCTURE" | "CONVERSION" | "BUSINESS";

type ErrorCode =
  | "EXPECTED_OBJECT"
  | "MISSING_OR_WRONG_TYPE"
  | "EXPECTED_ARRAY"
  | "INVALID_INTEGER_TEXT"
  | "INTEGER_OUT_OF_RANGE"
  | "EMPTY_CUSTOMER"
  | "EMPTY_LINES"
  | "INVALID_SKU"
  | "DUPLICATE_SKU"
  | "INVALID_QUANTITY"
  | "UNKNOWN_PRODUCT"
  | "PRODUCT_UNAVAILABLE"
  | "INSUFFICIENT_STOCK"
  | "INVALID_CATALOG"
  | "TOTAL_OVERFLOW";

type Issue = Readonly<{
  category: ErrorCategory;
  code: ErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<Issue> }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure<T>(issues: ReadonlyArray<Issue>): Result<T> {
  return { ok: false, issues };
}

function issue(
  category: ErrorCategory,
  code: ErrorCode,
  path: string,
  message: string
): Issue {
  return { category, code, path, message };
}
```

Với kiểu hợp `Result<T>`, người gọi có thể kiểm tra `ok` để biết nhánh nào an toàn để truy cập. Các lỗi dự kiến được thể hiện bằng dữ liệu, không cần phụ thuộc vào chuỗi của exception từ thư viện thứ ba.

Tách `ErrorCode` khỏi `message` cũng giúp thay đổi câu chữ hoặc hỗ trợ đa ngôn ngữ mà vẫn giữ API ổn định.

### 5.2. Giai đoạn 1 — kiểm tra cấu trúc

Ta giữ các giá trị số lượng dưới dạng **chuỗi** ở mô hình đầu vào thô. Điều đó làm rõ bước chuyển đổi xảy ra ở đâu.

```typescript
type RawLine = Readonly<{
  sku: string;
  quantityText: string;
}>;

type RawOrder = Readonly<{
  customerId: string;
  lines: ReadonlyArray<RawLine>;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function checkStructure(raw: unknown): Result<RawOrder> {
  if (!isRecord(raw)) {
    return failure([
      issue("STRUCTURE", "EXPECTED_OBJECT", "$",
        "Đầu vào phải là một object.")
    ]);
  }

  const customerId = raw.customerId;
  const linesRaw = raw.lines;

  if (typeof customerId !== "string") {
    return failure([
      issue("STRUCTURE", "MISSING_OR_WRONG_TYPE",
        "$.customerId", "customerId phải là chuỗi.")
    ]);
  }

  if (!Array.isArray(linesRaw)) {
    return failure([
      issue("STRUCTURE", "EXPECTED_ARRAY",
        "$.lines", "lines phải là một mảng.")
    ]);
  }

  const lines: RawLine[] = [];
  const issues: Issue[] = [];

  for (let i = 0; i < linesRaw.length; i++) {
    const line: unknown = linesRaw[i];
    const path = "$.lines[" + i + "]";

    if (!isRecord(line)) {
      issues.push(issue("STRUCTURE", "EXPECTED_OBJECT",
        path, "Mỗi dòng phải là một object."));
      continue;
    }

    if (typeof line.sku !== "string") {
      issues.push(issue("STRUCTURE", "MISSING_OR_WRONG_TYPE",
        path + ".sku", "sku phải là chuỗi."));
    }

    if (typeof line.quantityText !== "string") {
      issues.push(issue("STRUCTURE", "MISSING_OR_WRONG_TYPE",
        path + ".quantityText", "quantityText phải là chuỗi."));
    }

    if (typeof line.sku === "string" &&
        typeof line.quantityText === "string") {
      lines.push({
        sku: line.sku,
        quantityText: line.quantityText
      });
    }
  }

  if (issues.length > 0) return failure(issues);
  return success({ customerId, lines });
}
```

Hàm `checkStructure` **chưa** kiểm tra `"0"`, `"2.5"` hay trạng thái hàng trong kho. Nó chỉ cam kết rằng trường mà converter cần đã tồn tại dưới kiểu phù hợp.

Những điểm cần lưu ý:

1. **Dùng `unknown` ở ranh giới.** Nếu viết `const raw = JSON.parse(text) as RawOrder`, phép ép kiểu không tạo ra kiểm tra runtime.
2. **Kiểm tra `null` và array.** Trong JavaScript, `typeof null === "object"` và array cũng là object; chỉ kiểm tra `typeof` sẽ chưa đủ.
3. **Phân biệt thiếu trường với giá trị sai kiểu.** Ví dụ gộp thành một mã `MISSING_OR_WRONG_TYPE` để dễ học. API thực có thể có mã riêng `REQUIRED_FIELD`, `WRONG_TYPE`.
4. **Không đưa mọi thuộc tính bên ngoài vào domain.** Hàm chỉ chọn những trường cần dùng; chính sách xử lý trường lạ (bỏ qua hay từ chối) cần thống nhất theo phiên bản hợp đồng.
5. **Không tin `Readonly` là xác thực runtime.** `Readonly` giúp hạn chế gán trong TypeScript, không làm dữ liệu JSON đáng tin hoặc đóng băng object lúc chạy.

### 5.3. Giai đoạn 2 — chuyển đổi và chuẩn hóa có kiểm soát

Sau khi cấu trúc hợp lệ, ta chuyển quantity từ chuỗi sang số nguyên an toàn và chuẩn hóa khoảng trắng cho mã định danh theo quy ước ví dụ:

```typescript
type OrderLineInput = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderInput = Readonly<{
  customerId: string;
  lines: ReadonlyArray<OrderLineInput>;
}>;

function convertOrder(raw: RawOrder): Result<OrderInput> {
  const lines: OrderLineInput[] = [];
  const issues: Issue[] = [];

  for (let i = 0; i < raw.lines.length; i++) {
    const rawLine = raw.lines[i];
    const text = rawLine.quantityText.trim();
    const path = "$.lines[" + i + "].quantityText";

    // Chỉ chấp nhận số nguyên không âm dạng thập phân chuẩn.
    // "0" chuyển được; quy tắc > 0 thuộc tầng nghiệp vụ.
    if (!/^(0|[1-9][0-9]*)$/.test(text)) {
      issues.push(issue("CONVERSION", "INVALID_INTEGER_TEXT",
        path, "Số lượng phải là chuỗi số nguyên không âm."));
      continue;
    }

    const quantity = Number(text);
    if (!Number.isSafeInteger(quantity)) {
      issues.push(issue("CONVERSION", "INTEGER_OUT_OF_RANGE",
        path, "Số lượng vượt giới hạn số nguyên an toàn."));
      continue;
    }

    lines.push({
      sku: rawLine.sku.trim(),
      quantity
    });
  }

  if (issues.length > 0) return failure(issues);

  return success({
    customerId: raw.customerId.trim(),
    lines
  });
}
```

**Tại sao không dùng chuyển đổi tự động?**

```typescript
Number("");          // 0
Number("   ");       // 0
parseInt("12abc", 10); // 12
Number("2e3");       // 2000
Number("9007199254740993"); // có thể bị làm tròn, không chính xác
```

Các biểu thức trên có thể tạo kết quả mà người gửi **không có ý định** hoặc hợp đồng không chấp nhận. Việc kiểm tra định dạng trước khi chuyển tránh biến dữ liệu sai thành một giá trị có vẻ hợp lệ.

**Không phải mọi chuẩn hóa đều vô hại.** Chuyển `sku` sang chữ hoa, bỏ dấu, đổi múi giờ hoặc thay đơn vị tiền có thể thay đổi ý nghĩa và gây xung đột mã. Chỉ chuẩn hóa khi hợp đồng ghi rõ; nếu không, hãy giữ nguyên và từ chối dữ liệu không đúng chuẩn. Ví dụ này chủ động trim khoảng trắng theo quy tắc đã nêu.

**Giới hạn về số và tiền:** `Number.isSafeInteger` kiểm soát miền số nguyên chính xác trong JavaScript `number`. Với định danh số lớn, tiền yêu cầu độ chính xác rất cao hoặc giá trị vượt miền an toàn, nên cân nhắc `bigint` hay thư viện số thập phân phù hợp, kèm quy tắc serialize và API rõ ràng. Không chuyển trực tiếp dữ liệu tiền thành `Float32Array` chỉ vì muốn tiết kiệm bộ nhớ.

### 5.4. Giai đoạn 3 — kiểm tra nghiệp vụ với dữ liệu đã có nghĩa

Sau bước conversion, `quantity` đã là số nguyên an toàn, nhưng có thể bằng 0. Tiếp theo, use case áp dụng các quy tắc của miền đặt hàng và thông tin sản phẩm từ nguồn tin cậy.

```typescript
type CatalogProduct = Readonly<{
  sku: string;
  active: boolean;
  stock: number;
  unitPriceVnd: number;
}>;

type OrderQuote = Readonly<{
  customerId: string;
  currency: "VND";
  totalVnd: number;
  lineCount: number;
}>;

function checkBusiness(
  input: OrderInput,
  catalog: ReadonlyMap<string, CatalogProduct>
): Result<OrderQuote> {
  const issues: Issue[] = [];

  if (input.customerId === "") {
    issues.push(issue("BUSINESS", "EMPTY_CUSTOMER",
      "$.customerId", "Mã khách hàng không được rỗng."));
  }
  if (input.lines.length === 0) {
    issues.push(issue("BUSINESS", "EMPTY_LINES",
      "$.lines", "Đơn hàng cần ít nhất một dòng."));
  }

  const seen = new Set<string>();
  let totalVnd = 0;

  for (let i = 0; i < input.lines.length; i++) {
    const line = input.lines[i];
    const path = "$.lines[" + i + "]";

    if (line.sku === "") {
      issues.push(issue("BUSINESS", "INVALID_SKU",
        path + ".sku", "SKU không được rỗng."));
      continue;
    }
    if (seen.has(line.sku)) {
      issues.push(issue("BUSINESS", "DUPLICATE_SKU",
        path + ".sku", "SKU không được lặp trong đơn."));
      continue;
    }
    seen.add(line.sku);

    if (line.quantity < 1 || line.quantity > 100) {
      issues.push(issue("BUSINESS", "INVALID_QUANTITY",
        path + ".quantityText", "Số lượng mỗi dòng phải từ 1 đến 100."));
      continue;
    }

    const product = catalog.get(line.sku);
    if (!product) {
      issues.push(issue("BUSINESS", "UNKNOWN_PRODUCT",
        path + ".sku", "Không thể đặt SKU này."));
      continue;
    }

    if (!product.active) {
      issues.push(issue("BUSINESS", "PRODUCT_UNAVAILABLE",
        path + ".sku", "Sản phẩm chưa được phép bán."));
      continue;
    }

    // Catalog đã được xác thực khi được đọc/khôi phục.
    if (!Number.isSafeInteger(product.stock) ||
        product.stock < 0 ||
        !Number.isSafeInteger(product.unitPriceVnd) ||
        product.unitPriceVnd < 0 ||
        product.sku !== line.sku) {
      issues.push(issue("BUSINESS", "INVALID_CATALOG",
        path + ".sku", "Dữ liệu sản phẩm không hợp lệ."));
      continue;
    }

    if (line.quantity > product.stock) {
      issues.push(issue("BUSINESS", "INSUFFICIENT_STOCK",
        path + ".quantityText", "Số lượng vượt tồn kho hiện có."));
      continue;
    }

    const lineTotal = line.quantity * product.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(totalVnd + lineTotal)) {
      issues.push(issue("BUSINESS", "TOTAL_OVERFLOW",
        path, "Tổng tiền vượt giới hạn tính toán."));
      continue;
    }

    totalVnd += lineTotal;
  }

  if (issues.length > 0) return failure(issues);

  return success({
    customerId: input.customerId,
    currency: "VND",
    totalVnd,
    lineCount: input.lines.length
  });
}
```

Ở giai đoạn này, **cấu trúc và chuyển đổi đã được bảo đảm** bởi hai hàm trước. Quy tắc miền có thể tập trung vào điều kiện thật sự quan trọng: khách hàng hợp lệ, mặt hàng có thể bán, đủ tồn kho, giới hạn số lượng và cách tính tiền.

Trong ví dụ, `INVALID_CATALOG` được đặt trong nhóm BUSINESS để trả về một `Result` thống nhất, nhưng trên hệ thống thực tế lỗi từ **dữ liệu catalog nội bộ bị hỏng** thường là lỗi nguồn dữ liệu/hệ thống cần cảnh báo vận hành, không phải lỗi người dùng có thể sửa. Do đó API nên phân loại tiếp theo **nguồn gây lỗi** trước khi quyết định phản hồi.

**Quan trọng về đồng thời:** tồn kho trong `catalog` chỉ là snapshot. Sau khi hàm trả báo giá thành công, một đơn khác có thể đã mua hết hàng. Bước đặt hàng thực sự phải kiểm tra và giữ/trừ tồn kho bằng cơ chế nhất quán phù hợp (giao dịch, cập nhật có điều kiện, reservation...), không coi phép kiểm tra snapshot là cam kết tồn kho.

### 5.5. Ghép ba giai đoạn thành một hàm điều phối rõ ràng

```typescript
function inspectOrder(
  raw: unknown,
  catalog: ReadonlyMap<string, CatalogProduct>
): Result<OrderQuote> {
  const structured = checkStructure(raw);
  if (!structured.ok) return structured;

  const converted = convertOrder(structured.value);
  if (!converted.ok) return converted;

  return checkBusiness(converted.value, catalog);
}

const rawGood: unknown = {
  customerId: "C-77",
  lines: [
    { sku: "BOOK-7", quantityText: "2" },
    { sku: "PEN-1", quantityText: "3" }
  ]
};

const catalog = new Map<string, CatalogProduct>([
  ["BOOK-7", {
    sku: "BOOK-7", active: true,
    stock: 10, unitPriceVnd: 50_000
  }],
  ["PEN-1", {
    sku: "PEN-1", active: true,
    stock: 100, unitPriceVnd: 5_000
  }]
]);

const result = inspectOrder(rawGood, catalog);
// {
//   ok: true,
//   value: {
//     customerId: "C-77", currency: "VND",
//     totalVnd: 115000, lineCount: 2
//   }
// }
```

Nhờ các hàm cùng dùng `Result<T>`, luồng thành công và thất bại trở nên rõ ràng: nếu giai đoạn hiện tại lỗi, giai đoạn tiếp theo **không được chạy với dữ liệu chưa đạt hợp đồng**.

Điều này cũng giúp kiểm thử tách biệt:

- Kiểm tra shape không cần catalog.
- Chuyển đổi có thể kiểm thử bằng `RawOrder` cố định.
- Quy tắc miền có thể kiểm thử bằng `OrderInput` và snapshot catalog trong bộ nhớ.
- Điều phối có thể kiểm thử theo loại lỗi trả về mà không cần database thật.

## 6. Những tình huống giống nhau bề ngoài nhưng khác bản chất

| Đầu vào hoặc hoàn cảnh | Cấu trúc | Chuyển đổi | Nghiệp vụ | Kết luận với hợp đồng ví dụ |
|---|---|---|---|---|
| `lines: "BOOK-7"` | Sai kiểu (không phải array) | Chưa chạy | Chưa chạy | `STRUCTURE / EXPECTED_ARRAY` |
| Thiếu `quantityText` | Thiếu trường bắt buộc | Chưa chạy | Chưa chạy | `STRUCTURE / MISSING_OR_WRONG_TYPE` |
| `quantityText: 2` | Sai kiểu (đòi chuỗi) | Chưa chạy | Chưa chạy | `STRUCTURE / MISSING_OR_WRONG_TYPE` |
| `quantityText: "2.5"` | Đúng kiểu | Chuỗi không phải integer text | Chưa chạy | `CONVERSION / INVALID_INTEGER_TEXT` |
| `quantityText: "9007199254740993"` | Đúng kiểu | Vượt integer an toàn | Chưa chạy | `CONVERSION / INTEGER_OUT_OF_RANGE` |
| `quantityText: "0"` | Đúng kiểu | Chuyển được số 0 | Số lượng phải ≥ 1 | `BUSINESS / INVALID_QUANTITY` |
| `quantityText: "101"` | Đúng kiểu | Chuyển được 101 | Vượt hạn mức 100/dòng | `BUSINESS / INVALID_QUANTITY` |
| `quantityText: "4"`, hàng còn 3 | Đúng kiểu | Chuyển được 4 | Không đủ tồn kho | `BUSINESS / INSUFFICIENT_STOCK` |
| `sku: "NOT-EXIST"` | Đúng kiểu | Trim thành chuỗi | SKU không tồn tại | `BUSINESS / UNKNOWN_PRODUCT` |
| `customerId: "   "` | Đúng kiểu | Trim thành chuỗi rỗng | Thiếu mã khách có nghĩa | `BUSINESS / EMPTY_CUSTOMER` |

Bảng này có thể dùng làm **bảng quyết định kiểm thử**. Điểm quan trọng là kiểm tra **loại lỗi cùng mã lỗi và vị trí**, chứ không chỉ xác nhận hàm trả `ok: false`.

## 7. Khi nào nên chuyển đổi, khi nào nên từ chối?

Một nguồn dữ liệu có thể đến từ nhiều hệ thống với kiểu biểu diễn khác nhau. Chuyển đổi giúp hệ thống dùng mô hình nội bộ nhất quán, nhưng cũng có thể che khuất sai sót nếu tự động quá rộng.

### 7.1. Quy tắc chuyển đổi phải tường minh

| Dữ liệu ngoài | Có thể chuyển đổi khi | Rủi ro nếu chuyển tùy ý |
|---|---|---|
| `"1200"` thành integer | Hợp đồng chấp nhận số nguyên dạng chuỗi | `"12abc"` bị cắt thành 12 |
| `"2026-12-13"` thành ngày | Có chuẩn ngày, múi giờ và cách hiểu ngày rõ | Ngày bị lệch do timezone |
| `"1.25"` thành tiền | Biết đơn vị, precision và rounding | Sai cent hoặc trượt độ chính xác |
| `"active"` thành enum | Có bảng ánh xạ được công bố | Bỏ qua giá trị trạng thái mới, nhầm nghĩa |
| `null` thành giá trị mặc định | Có quy tắc mặc định rõ và hợp pháp | Mất phân biệt “không cung cấp” với “không có” |
| Chuỗi có khoảng trắng thành mã chuẩn | Hợp đồng cho phép trim | Hai định danh khác nhau vô tình thành một |

Ví dụ, `"1,234"` có thể được hiểu là một nghìn hai trăm ba mươi bốn hoặc một phẩy hai ba bốn, tùy locale. Nếu hệ thống cần nhận số từ nhiều quốc gia, định dạng phải được truyền và kiểm tra tường minh. Không nên suy đoán locale từ nội dung.

### 7.2. Missing, null, empty và zero là những giá trị khác nhau

Bốn tình huống có thể mang ngữ nghĩa khác nhau:

```json
{}
```

```json
{ "discountCode": null }
```

```json
{ "discountCode": "" }
```

```json
{ "discountCode": "0" }
```

Với một API cập nhật từng phần, **không gửi trường** có thể nghĩa là “giữ nguyên”, còn `null` là “xóa giá trị”. Nếu converter gộp cả hai thành chuỗi rỗng, hệ thống có thể làm mất thông tin ý định của người dùng.

Với tiền tệ, số `0` thường hợp lệ và quan trọng; không được dùng kiểm tra truthy như `if (!amount)` để đồng nhất 0 với undefined.

### 7.3. Chuyển đổi là hoạt động có thể mất thông tin

Chuyển số thực sang số nguyên bằng cách làm tròn, chuẩn hóa Unicode, đổi timezone, hoặc loại trường lạ đều có thể thay đổi dữ liệu. Nếu làm như vậy, cần mô tả **quy tắc và hậu quả** trong hợp đồng:

- Hệ thống đang **parse** một biểu diễn tương đương hay **biến đổi ý nghĩa**?
- Giá trị nào được chấp nhận và giá trị nào bị từ chối?
- Có cần lưu đầu vào gốc để đối soát hay không?
- Có cần ghi phiên bản schema hoặc chính sách chuyển đổi để tái hiện kết quả?

**Không nên dùng làm tròn để “sửa” input không hợp lệ** nếu miền yêu cầu số nguyên chính xác. Ví dụ số lượng 2,5 sản phẩm phải bị từ chối, không lén biến thành 3.

## 8. Phân biệt quy tắc cấu trúc với bất biến nghiệp vụ

Một schema có thể định nghĩa `minimum: 1` cho số lượng. Vậy “quantity = 0” là lỗi schema hay nghiệp vụ?

Câu trả lời: **phụ thuộc vào ranh giới kiến trúc đã thỏa thuận**.

Có hai cách hợp lý:

1. **Đặt toàn bộ bất biến đơn giản tại schema API.** Khi đó `quantity < 1` được báo lỗi validation/schema ở biên. Cách này hữu ích nếu API muốn từ chối sớm và chia sẻ schema với frontend.
2. **Schema chỉ chịu trách nhiệm biểu diễn, domain chịu trách nhiệm luật.** Khi đó một số nguyên 0 được parse thành công và bị domain từ chối. Cách này giúp tách rành mạch phép chuyển đổi khỏi quyết định nghiệp vụ.

Trong bài học, ta chọn cách thứ hai để làm rõ ba loại lỗi. Hệ thống thật có thể kiểm tra cùng bất biến ở cả biên lẫn domain theo mục đích khác nhau: biên hỗ trợ thông báo sớm, domain bảo vệ trạng thái ở mọi đường gọi (HTTP, queue, CLI, job).

**Không được chỉ dựa vào frontend hoặc JSON Schema để bảo vệ bất biến cốt lõi**, vì dữ liệu còn có thể đi vào từ tác vụ nền, tích hợp hoặc mã nội bộ.

### 8.1. Quy tắc nghiệp vụ có thể phụ thuộc trạng thái hiện tại

Một request hoàn toàn đúng schema và chuyển đổi có thể vẫn thất bại:

- Đơn hàng đã thanh toán nên không thể sửa.
- Tài khoản không đủ quyền yêu cầu hoàn tiền.
- Khách vượt hạn mức mua.
- Giá khuyến mãi đã hết hiệu lực.
- Số lượng đặt vượt tồn kho.
- Mã voucher đã sử dụng.

Những quy tắc này cần thêm **ngữ cảnh miền** hoặc dữ liệu đã đọc từ repository. Hãy lấy ngữ cảnh ở tầng điều phối rồi truyền vào hàm quyết định nếu có thể. Khi dữ liệu được đọc ở thời điểm khác nhau, cần xét tính đồng thời và giao dịch.

### 8.2. Lỗi nghiệp vụ không đồng nghĩa lỗi “người dùng nhập sai”

Một yêu cầu có thể hợp lệ khi gửi nhưng bị từ chối vì cạnh tranh tài nguyên, ví dụ người khác vừa mua hết sản phẩm. Lỗi này không phải lỗi chuyển đổi. API có thể trả thông báo phù hợp như “Sản phẩm không còn đủ số lượng”, hướng dẫn tải lại báo giá hoặc chỉnh số lượng.

Đồng thời, lỗi này có thể biến mất sau khi cập nhật trạng thái hệ thống; cách xử lý retry, hiển thị UI hay compensation phụ thuộc nghiệp vụ. Không retry mù quáng một command có thể gây tác động ghi lặp.

## 9. Ranh giới I/O và nguồn gốc lỗi

Một hệ thống thực tế không chỉ có ba hàm như ví dụ. Nó còn có HTTP adapter, repository, catalog service, hàng đợi và công cụ theo dõi.

```mermaid
flowchart LR
    H["HTTP / Queue / File"] --> S["Decode + shape"]
    S --> C["Convert"]
    C --> A["Use case"]
    R["Repository / external API"] --> A
    A --> D["Domain decision"]
    D --> W["Write / publish"]
    S -.-> E["Error mapper"]
    C -.-> E
    A -.-> E
    D -.-> E
    W -.-> E
```

**Lỗi dữ liệu và lỗi hạ tầng cần được phân biệt:**

| Tình huống | Bản chất | Xử lý điển hình |
|---|---|---|
| `quantityText` không đúng dạng | Conversion | Trả lỗi định dạng, không retry tự động |
| Sản phẩm đã ngừng bán | Business | Trả kết quả từ chối, cho người dùng chọn mặt hàng khác |
| Database timeout | Infrastructure | Ghi log, chỉ thử lại nếu phù hợp với deadline và idempotency |
| Không parse được JSON | Syntax/decoding | Báo request sai cú pháp, không gọi domain |
| Dữ liệu nội bộ vi phạm bất biến | Data integrity / system | Cảnh báo vận hành, hạn chế lộ thông tin |
| Ghi phiên bản cũ bị xung đột | Concurrency/business conflict | Tải lại trạng thái, quyết định thử lại hoặc báo xung đột |
| Không đủ quyền xem tài nguyên | Authorization | Kiểm tra trước khi tiết lộ dữ liệu, theo chính sách truy cập |

Không nên dùng `catch (error) { return INVALID_INPUT; }` cho mọi exception. Cách này có thể biến lỗi server thành lỗi client, che giấu sự cố vận hành và dẫn tới retry sai.

### 9.1. Gắn lỗi với các giai đoạn để dễ quan sát

Các phép đo hữu ích:

- Số lượng `STRUCTURE` theo endpoint và phiên bản client.
- Số lượng `CONVERSION` theo tên trường hoặc kiểu dữ liệu ngoài.
- Tỷ lệ `BUSINESS` theo mã lỗi nghiệp vụ (không cần ghi giá trị nhạy cảm).
- Tỷ lệ lỗi hạ tầng, timeout, retry và circuit breaker.
- Thời gian xử lý từng giai đoạn và lượng dữ liệu bị từ chối trước khi đến domain.

Nếu một đợt triển khai khiến `INVALID_INTEGER_TEXT` tăng mạnh từ một client, nguyên nhân có thể là thay đổi định dạng dữ liệu. Nếu `INSUFFICIENT_STOCK` tăng trong giờ cao điểm, đó có thể là biến động nghiệp vụ. Nếu timeout database tăng, cần điều tra hạ tầng; sửa schema không giải quyết được.

Để theo dõi, nên dùng **correlation ID/trace ID** thay vì lưu toàn bộ payload có dữ liệu khách hàng. Cần có cơ chế loại bỏ hoặc che thông tin nhạy cảm trong log.

## 10. Ánh xạ lỗi sang HTTP và giao diện

Ở tầng API, các mã lỗi nội bộ có thể được ánh xạ sang phản hồi phù hợp.

| Nhóm lỗi | HTTP thường được cân nhắc | Ví dụ |
|---|---|---|
| JSON syntax sai | `400 Bad Request` | Thiếu dấu ngoặc trong JSON |
| Cấu trúc request không hợp lệ | `400` hoặc `422 Unprocessable Content` theo quy ước API | Sai kiểu trường, thiếu mảng bắt buộc |
| Chuyển đổi không thể thực hiện | `400` hoặc `422` | Chuỗi số sai định dạng |
| Quy tắc nghiệp vụ không thỏa | `422`, `409 Conflict` hoặc mã khác tùy bối cảnh | Số lượng 0, trạng thái đơn xung đột |
| Không có quyền | `403 Forbidden` hoặc `404` để hạn chế tiết lộ | Không sở hữu đơn hàng |
| Không tìm thấy tài nguyên | `404 Not Found` | Không tồn tại đơn |
| Phụ thuộc bên ngoài quá tải | `503 Service Unavailable` hoặc mã phù hợp | Service tạm không sẵn sàng |
| Lỗi server bất ngờ | `500 Internal Server Error` | Lỗi lập trình/chưa xử lý |

**Không có ánh xạ 1–1 bắt buộc** giữa ba nhóm lỗi và HTTP status. Nhiều API dùng `422` cho cả lỗi validation lẫn nghiệp vụ; một số dùng `400` cho mọi payload không hợp lệ. Điều quan trọng là giữ quy ước nhất quán, ghi tài liệu API và cho client dựa vào **error code** cụ thể.

Ví dụ giao diện có thể đánh dấu trường dựa trên `path`:

```json
{
  "error": {
    "code": "INVALID_QUANTITY",
    "category": "BUSINESS",
    "issues": [
      {
        "path": "$.lines[0].quantityText",
        "message": "Số lượng mỗi dòng phải từ 1 đến 100."
      }
    ],
    "traceId": "example-trace-id"
  }
}
```

`traceId` chỉ là giá trị minh họa. Trong ứng dụng thật, lấy trace ID từ hệ thống tracing và bảo đảm không lộ thông tin xác thực hay nội bộ.

### 10.1. Độ ổn định của hợp đồng lỗi

Client có thể dùng `INVALID_QUANTITY` để hiển thị hướng dẫn khác với `INSUFFICIENT_STOCK`. Vì vậy:

- Hạn chế đổi nghĩa của mã lỗi đã công bố.
- Nếu thay đổi schema hoặc enum, cần quản lý phiên bản và tương thích.
- Không buộc client phân tích chuỗi `message`.
- Ghi rõ `path` dùng JSONPath-like syntax hay JSON Pointer, và có tham chiếu tới **input thô** hay mô hình sau chuẩn hóa.
- Phân biệt lỗi có thể sửa bằng cách thay request với lỗi cần lấy lại trạng thái từ server.

Một hợp đồng lỗi nhất quán là một phần của **hợp đồng dữ liệu**, không chỉ là lớp trang trí cho exception.

## 11. Kiểm thử: phân biệt đúng nguyên nhân, không chỉ phát hiện lỗi

Nên kiểm thử theo ranh giới của từng hàm thay vì chỉ gọi `inspectOrder` rồi kiểm tra `ok === false`.

### 11.1. Ma trận kiểm thử ba giai đoạn

| Ca kiểm thử | Input hoặc trạng thái | Kỳ vọng |
|---|---|---|
| Shape thiếu `lines` | `{ customerId: "C-77" }` | `STRUCTURE / EXPECTED_ARRAY` |
| Shape sai `sku` | `sku: 23` | `STRUCTURE / MISSING_OR_WRONG_TYPE` |
| Conversion sai chuỗi | `quantityText: "1.5"` | `CONVERSION / INVALID_INTEGER_TEXT` |
| Conversion tràn miền an toàn | `quantityText: "9007199254740993"` | `CONVERSION / INTEGER_OUT_OF_RANGE` |
| Business số lượng 0 | `quantityText: "0"` | `BUSINESS / INVALID_QUANTITY` |
| Business vượt tồn | Quantity 5, stock 3 | `BUSINESS / INSUFFICIENT_STOCK` |
| Business trùng mã | Hai dòng cùng SKU | `BUSINESS / DUPLICATE_SKU` |
| Thành công | BOOK 2 × 50.000, PEN 3 × 5.000 | `totalVnd = 115000` |

### 11.2. Ví dụ kiểm tra mã và loại lỗi

```typescript
const wrongType: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: 2 }]
};

const structureResult = inspectOrder(wrongType, catalog);

if (structureResult.ok ||
    structureResult.issues[0]?.category !== "STRUCTURE") {
  throw new Error("Phải báo lỗi cấu trúc");
}

const badNumber: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: "2.5" }]
};

const conversionResult = inspectOrder(badNumber, catalog);

if (conversionResult.ok ||
    conversionResult.issues[0]?.code !== "INVALID_INTEGER_TEXT") {
  throw new Error("Phải báo lỗi chuyển đổi");
}

const zeroQuantity: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: "0" }]
};

const businessResult = inspectOrder(zeroQuantity, catalog);

if (businessResult.ok ||
    businessResult.issues[0]?.code !== "INVALID_QUANTITY") {
  throw new Error("Phải báo lỗi nghiệp vụ");
}
```

Với hàm thuần, có thể dùng dữ liệu đầu vào cố định để thử cả các tình huống biên, không cần database thật. Đối với quy tắc phụ thuộc kho, trạng thái đơn, quyền hoặc thời điểm, hãy dùng snapshot được truyền tường minh khi unit test và bổ sung integration test cho phần đọc/ghi thực.

**Các bất biến có thể kiểm tra bằng property-based testing:**

- Nếu `checkStructure` thành công thì mọi dòng đều có `sku` và `quantityText` kiểu string.
- Nếu `convertOrder` thành công thì mọi quantity là số nguyên an toàn không âm.
- Nếu `checkBusiness` thành công thì từng dòng có quantity trong [1, 100], SKU không trùng, sản phẩm đang bán và đủ tồn theo snapshot.
- Hàm kiểm tra không sửa payload và catalog đầu vào.

Các thuộc tính này giúp phát hiện lỗi ở biên của nhiều giá trị khác nhau, đặc biệt với chuỗi số dài, mảng lớn hoặc trường hợp thiếu/null.

## 12. Xử lý import hàng loạt và luồng dữ liệu lớn

Ở pipeline xử lý file CSV hoặc hàng triệu event, một bản ghi sai không nhất thiết phải khiến cả batch thất bại. Cần quyết định **đơn vị xử lý lỗi**.

### 12.1. Các lựa chọn khi gặp lỗi

| Chính sách | Cách hoạt động | Phù hợp khi |
|---|---|---|
| **Reject whole batch** | Chỉ ghi khi mọi bản ghi hợp lệ | Import cần tính nguyên tử toàn bộ |
| **Accept valid rows** | Ghi những dòng đạt hợp đồng, xuất báo cáo lỗi theo dòng | Import lớn, người dùng muốn sửa riêng bản ghi sai |
| **Quarantine / dead-letter** | Đưa event không xử lý được vào vùng cách ly có metadata | Streaming, nguồn cần điều tra và phát lại |
| **Fail-fast stream** | Dừng toàn bộ luồng khi gặp lỗi nghiêm trọng | Dữ liệu có tính phụ thuộc cao, không thể tiếp tục an toàn |

Khi nhận một triệu bản ghi, không nên luôn giữ **toàn bộ payload lỗi** trong RAM. Có thể giới hạn số vấn đề trả về mỗi batch, stream kết quả kiểm tra hoặc ghi bản tóm tắt vào kho chuyên dụng. Cần phân biệt lỗi dữ liệu không thể tự sửa bằng retry với lỗi tạm thời từ dependency có thể thử lại.

### 12.2. Ngân sách xử lý lỗi và bộ nhớ

Trong một vòng xử lý theo lô:

- Cấu trúc: kiểm tra kiểu và schema có thể thực hiện từng bản ghi.
- Chuyển đổi: áp dụng quy tắc đơn vị, parse và chuẩn hóa có kiểm soát.
- Nghiệp vụ: có thể cần lookup catalog; cân nhắc truy vấn theo lô để tránh N+1 round-trip.
- Phản hồi: giữ số dòng, mã lỗi và vị trí cần thiết; giới hạn dữ liệu giữ trong bộ nhớ.

Đây là nơi các nguyên tắc **Data-Oriented Design** có thể bổ sung cho Data-Oriented Programming: nếu profiler cho thấy scan/memory là nút thắt, dùng projection, xử lý theo lô, bố trí dữ liệu theo cột (SoA) hoặc vòng lặp thuận tiện cho locality. SIMD chỉ hữu ích với phép toán phù hợp, dữ liệu liên tục và nền tảng hỗ trợ; nó không giúp hợp thức hóa input sai. ECS thường thích hợp với mô phỏng/game có nhiều component, không phải lựa chọn mặc định cho API validation.

### 12.3. Không đánh đổi tính đúng để tăng throughput

Một số tối ưu nguy hiểm:

- Bỏ qua kiểm tra ở ranh giới chỉ vì “producer đã kiểm tra rồi”.
- Dùng `parseInt` để tránh từ chối chuỗi sai định dạng.
- Dùng floating-point precision thấp cho tiền tệ.
- Dùng chung đối tượng lỗi mutable giữa nhiều worker rồi ghi đè `path`.
- Retry mọi bản ghi lỗi khiến queue tăng mãi.
- Gom batch quá lớn gây peak memory vượt giới hạn.

Có thể tối ưu **cách triển khai kiểm tra**, ví dụ biên dịch schema trước, hạn chế cấp phát trung gian, vector hóa phép kiểm tra số học hoặc chỉ đọc cột cần thiết. Nhưng hợp đồng dữ liệu và tập giá trị được chấp nhận phải giữ nguyên, trừ khi chính sách phiên bản được thay đổi có chủ đích.

## 13. Những lỗi thiết kế phổ biến

### Lỗi 1: Ép kiểu thay cho xác thực

`raw as OrderInput` chỉ thay đổi cách compiler nhìn giá trị, không sửa dữ liệu thực. Hãy dùng parser ở ranh giới `unknown`.

### Lỗi 2: Để converter quyết định chính sách nghiệp vụ

Một converter tự chuyển `"0"` thành `1` hoặc tăng số lượng vượt tồn là đã can thiệp vào nghiệp vụ. Hãy để converter chuyển biểu diễn và domain quyết định cho phép hay từ chối.

### Lỗi 3: Chặn mọi lỗi bằng một `try/catch` rồi trả `INVALID_INPUT`

Lỗi server có thể bị che giấu, giám sát bị sai và client không biết khi nào nên retry. Phân biệt lỗi dự kiến từ `Result` với lỗi hạ tầng/chưa dự kiến và ghi log theo chính sách.

### Lỗi 4: Chỉ kiểm tra một lần ở frontend

Dữ liệu có thể đến từ API khác, job hoặc message queue. Domain phải tiếp tục bảo vệ những bất biến quan trọng ở nơi trạng thái được thay đổi.

### Lỗi 5: Trả lỗi nghiệp vụ trước khi kiểm tra quyền

Thông báo “SKU này còn 3 chiếc trong kho riêng” có thể để lộ thông tin. Quyền truy cập nên được xác định tại biên use case; phản hồi lỗi phải tôn trọng phạm vi thông tin của người gọi.

### Lỗi 6: Gộp thiếu trường, null, chuỗi rỗng và số 0

Những giá trị này có thể có ý nghĩa khác nhau theo hợp đồng. Đặc biệt với cập nhật từng phần, gộp thiếu và null có thể vô tình xóa dữ liệu.

### Lỗi 7: Dùng tên loại lỗi để bỏ qua ngữ nghĩa miền

“Quantity 0” có thể là lỗi schema hoặc nghiệp vụ theo thiết kế, nhưng không được chấp nhận chỉ vì bước parse chạy được. Hãy giữ một bất biến nhất quán trong mọi đường cập nhật.

### Lỗi 8: Kiểm tra tồn kho rồi cho rằng đặt hàng đã thành công

Kiểm tra từ snapshot không bảo đảm trạng thái vẫn đúng đến lúc ghi. Cần giao dịch/cập nhật có điều kiện hoặc cơ chế reservation để giữ tính nhất quán.

## 14. Quy trình áp dụng cho một API mới

1. **Mô tả đầu vào thô:** những loại dữ liệu, trường bắt buộc, mảng và biến thể nào được chấp nhận?
2. **Xác định biểu diễn nội bộ:** số nguyên hay số thập phân, đơn vị tiền, thời gian/múi giờ, enum và định danh.
3. **Đặt ranh giới chuyển đổi:** parse/normalize những gì, giá trị nào bị từ chối, có mất thông tin không?
4. **Viết bất biến miền:** giới hạn số lượng, trạng thái hợp lệ, quyền, tồn kho, quy tắc chính sách.
5. **Định nghĩa hợp đồng lỗi:** nhóm, mã ổn định, đường dẫn, thông điệp, lỗi công khai và lỗi nội bộ.
6. **Tách xử lý khỏi I/O:** adapter decode, use case lấy ngữ cảnh, hàm domain xử lý dữ liệu có nghĩa.
7. **Lựa chọn chiến lược lỗi:** fail-fast hay collect; reject batch hay cách ly từng bản ghi.
8. **Viết test phân loại:** ví dụ sai shape, parse thất bại, vi phạm domain, phụ thuộc hỏng và dữ liệu hợp lệ.
9. **Đo hiệu năng trên dữ liệu thực:** quan sát tỷ lệ lỗi, latency từng bước, allocation, throughput và queue.
10. **Quản lý phiên bản hợp đồng:** khi thay schema, converter hoặc bất biến, kiểm tra client cũ và dữ liệu đã lưu.

## 15. Bài tập thực hành

### Bài 1 — phân loại lỗi theo ba ranh giới

Một API nhận:

```json
{
  "userId": "U-15",
  "deliveryDateText": "2026-02-30",
  "quantityText": "3"
}
```

Hợp đồng: `deliveryDateText` là chuỗi ngày ISO hợp lệ; `quantityText` là chuỗi số nguyên không âm; giao hàng không được chọn ngày trong quá khứ.

**Yêu cầu:** phân biệt ngày `"2026-02-30"` bị từ chối ở bước nào; ngày hợp lệ nhưng đã qua có thể bị từ chối ở bước nào; `quantityText` là number thay vì string thuộc nhóm nào.

**Gợi ý:** nếu trình chuyển đổi kiểm tra ngày tồn tại trên lịch, ngày 30/02 không chuyển được (`CONVERSION`). Một ngày có thật nhưng trước thời điểm cho phép là `BUSINESS`. Sai kiểu ở `quantityText` là `STRUCTURE`.

### Bài 2 — giữ nguyên ý định khi nhận `null`

API PATCH hồ sơ cho phép: trường `nickname` vắng mặt nghĩa là không đổi, `nickname: null` nghĩa là xóa nickname, còn chuỗi khác rỗng nghĩa là đặt tên.

**Yêu cầu:** thiết kế kiểu input và bộ phân biệt ba trường hợp mà không gộp thiếu, null và chuỗi rỗng.

**Gợi ý:** cần kiểm tra sự tồn tại của thuộc tính (ví dụ `Object.hasOwn` hoặc `Object.prototype.hasOwnProperty.call` tùy môi trường) trước khi đọc giá trị; định nghĩa ba biến thể rõ ràng của command cập nhật.

### Bài 3 — thiết kế response lỗi

Giả sử một đơn có hai dòng: dòng 0 có `quantityText: "3.5"`, dòng 1 có `quantityText: "999999999999999999999999"`.

**Yêu cầu:** viết một phản hồi lỗi cấu trúc thống nhất, có `category`, `code`, `path` và `message` cho cả hai dòng. Có nên gọi `checkBusiness` ngay trong request này không?

**Gợi ý:** cùng thuộc nhóm `CONVERSION`, nhưng mã khác nhau là `INVALID_INTEGER_TEXT` và `INTEGER_OUT_OF_RANGE`. Không gọi nghiệp vụ với dữ liệu chuyển đổi chưa đầy đủ.

### Bài 4 — kiểm tra bất biến tồn kho

Một request có `quantityText: "4"`, catalog trả stock = 3, sản phẩm đang bán. Sau đó người dùng thử gửi lại request.

**Yêu cầu:** đây là lỗi loại nào, client nên hướng dẫn gì và vì sao retry nguyên request không luôn tạo ra kết quả mới?

**Gợi ý:** `INSUFFICIENT_STOCK` là lỗi nghiệp vụ dựa vào snapshot. Client cần cập nhật dữ liệu hoặc chỉnh số lượng; retry không giúp nếu tồn kho không đổi. Khi có thay đổi đồng thời, quyết định đặt hàng phải dùng cơ chế nhất quán ở thời điểm ghi.

### Bài 5 — phân biệt lỗi nguồn dữ liệu và lỗi người dùng

Catalog nội bộ trả đơn giá âm, trong khi client gửi đúng mọi trường. Giải thích vì sao không nên trả lỗi “khách nhập sai đơn giá”, và nên đặt cảnh báo ở đâu.

**Gợi ý:** dữ liệu catalog là nguồn tin cậy được kỳ vọng đúng hợp đồng nhưng đã bị hỏng. Cần kiểm tra ở ranh giới khôi phục/tích hợp, chặn nghiệp vụ có thể gây sai và báo vận hành; phản hồi cho client không nên tiết lộ chi tiết nội bộ.

## 16. Ghi nhớ

- **Lỗi cấu trúc:** đầu vào không đúng hình dạng, trường hoặc kiểu mà hợp đồng yêu cầu.
- **Lỗi chuyển đổi:** biểu diễn đầu vào không thể biến thành giá trị nội bộ theo quy tắc chính xác, không mơ hồ.
- **Lỗi nghiệp vụ:** dữ liệu đã có nghĩa nhưng không thỏa bất biến hoặc ngữ cảnh miền hiện tại.
- **Lỗi hệ thống:** timeout, mất kết nối, dữ liệu nội bộ hỏng hoặc bug cần phân loại thêm; không được gộp vô điều kiện vào lỗi người dùng.
- **Mỗi ranh giới có đầu vào và kết quả rõ:** dùng `unknown`, parser, converter, hàm nghiệp vụ và `Result` phù hợp.
- **Giữ mã lỗi ổn định:** client dùng `code`/`path`; thông điệp có thể được dịch và thay đổi.
- **Tối ưu sau khi đo:** xử lý theo lô, projection, locality, SoA hay SIMD có thể giảm chi phí nhưng không được thay đổi tập dữ liệu hợp lệ một cách vô ý.

Trong lập trình định hướng dữ liệu, phân biệt đúng lỗi cấu trúc, chuyển đổi và nghiệp vụ là cách **giữ ý nghĩa của dữ liệu xuyên suốt luồng xử lý**. Nó giúp biết chính xác dữ liệu bị từ chối ở đâu, vì sao, ai có thể sửa và hàm tiếp theo được phép giả định điều gì. Khi các hợp đồng được tôn trọng, chương trình dễ kiểm thử, ít lệ thuộc vào trạng thái ngầm và có cơ sở để tối ưu hiệu năng một cách an toàn.
