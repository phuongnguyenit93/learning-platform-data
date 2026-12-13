# Báo lỗi theo đường dẫn trường và tập hợp nhiều lỗi

> **Chương:** Hợp đồng dữ liệu  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Biểu diễn lỗi kiểm tra dữ liệu thành các bản ghi có cấu trúc, chỉ rõ vị trí sai, tích lũy các lỗi độc lập và trả kết quả nhất quán cho người dùng, API và hệ thống xử lý theo lô.

Một biểu mẫu đăng ký chứa 20 trường có thể sai nhiều chỗ cùng lúc: email không đúng định dạng, địa chỉ thiếu thành phố và một dòng hàng có số lượng âm. Nếu hệ thống chỉ trả về thông báo chung **“Dữ liệu không hợp lệ”**, người dùng không biết phải sửa ở đâu. Nếu mỗi lần gửi chỉ trả **một lỗi đầu tiên**, họ phải sửa và gửi lại nhiều lần. Nếu thông báo chỉ là chuỗi văn bản, ứng dụng phía trước cũng khó gắn lỗi vào đúng ô nhập liệu hoặc dịch sang ngôn ngữ khác.

Tư duy **Data-Oriented Programming (DOP)** đề cao việc diễn đạt hợp đồng dữ liệu một cách rõ ràng, tách quyết định xử lý khỏi tác dụng phụ và hạn chế trạng thái biến đổi không được kiểm soát. Với kiểm tra dữ liệu (*validation*), tinh thần đó dẫn tới một lựa chọn quan trọng: **lỗi cũng là dữ liệu**. Thay vì ném một exception tùy ý cho mọi trường hợp sai đầu vào, ta có thể trả về **danh sách lỗi có cấu trúc**, mỗi lỗi mang đường dẫn trường, mã lỗi và tham số ngữ cảnh đã được kiểm soát.

Bài học tập trung vào hai kỹ năng có quan hệ chặt chẽ:

1. **Định vị lỗi chính xác** trong đối tượng lồng nhau, mảng và các trường động.
2. **Thu thập nhiều lỗi hợp lệ để báo cùng lúc** mà không tạo lỗi dây chuyền hoặc tiếp tục xử lý dữ liệu không an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích tại sao một lỗi nên có **đường dẫn (path)**, **mã ổn định (code)** và **tham số (params)** thay vì chỉ một câu mô tả.
- Biểu diễn đường dẫn bằng các đoạn có kiểu, chuyển sang **JSON Pointer** khi giao tiếp qua API và tránh nhầm lẫn khi tên trường chứa dấu chấm hoặc dấu gạch chéo.
- Phân biệt **fail-fast** với **error accumulation**, biết khi nào thu thập nhiều lỗi và khi nào phải dừng một nhánh.
- Tổ chức validation theo tầng: cấu trúc → kiểu dữ liệu → điều kiện từng trường → ràng buộc giữa các trường → ràng buộc phụ thuộc tài nguyên ngoài.
- Xây một hàm kiểm tra dữ liệu TypeScript nhận `unknown`, trả `Result<T>` hoặc danh sách vấn đề có cấu trúc; không sử dụng I/O trong phần kiểm tra thuần.
- Tạo phản hồi API, gắn lỗi lên giao diện, kiểm thử đường dẫn và xử lý những tình huống giới hạn như mảng quá lớn, thông tin nhạy cảm và lỗi trùng lặp.

## 2. Lỗi đầu vào là một phần của hợp đồng dữ liệu

Xét yêu cầu thanh toán đơn hàng giả định:

```json
{
  "customerEmail": "khong-hop-le",
  "shippingAddress": {
    "recipient": "",
    "line1": "12 Phố A",
    "city": 42,
    "countryCode": "VNM"
  },
  "items": [
    { "sku": "BOOK-1", "quantity": 0 },
    { "sku": "BOOK-1", "quantity": 2 }
  ]
}
```

Một câu `"Invalid request"` không cho biết nguyên nhân. Danh sách lỗi có cấu trúc có thể thể hiện:

```json
{
  "code": "validation_failed",
  "issues": [
    { "path": "/customerEmail", "code": "invalid_format" },
    { "path": "/shippingAddress/recipient", "code": "blank" },
    { "path": "/shippingAddress/city", "code": "invalid_type" },
    { "path": "/shippingAddress/countryCode", "code": "invalid_format" },
    {
      "path": "/items/0/quantity",
      "code": "out_of_range",
      "params": { "min": 1, "max": 100 }
    },
    {
      "path": "/items/1/sku",
      "code": "duplicate",
      "params": { "firstIndex": 0 }
    }
  ]
}
```

Các vị trí khác nhau được đánh dấu độc lập:

- `/customerEmail` là trường trực tiếp của đối tượng gốc.
- `/shippingAddress/city` là trường thuộc một đối tượng con.
- `/items/0/quantity` là trường `quantity` trong phần tử mảng có chỉ số **0**.
- `/items/1/sku` chỉ vị trí xuất hiện trùng với dòng hàng trước đó.

Phản hồi trên không khẳng định giao dịch đã được chấp nhận; nó chỉ nói **hợp đồng đầu vào chưa đạt yêu cầu**.

### 2.1. Một bản ghi lỗi cần những gì?

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `path` | Vị trí trong cấu trúc dữ liệu mà lỗi liên quan | `/items/1/sku` |
| `code` | Mã máy đọc được, được định nghĩa ổn định | `duplicate` |
| `params` | Tham số an toàn để hiển thị và dịch thông báo | `{ "firstIndex": 0 }` |
| `message` hoặc `messageKey` *(tùy chọn)* | Gợi ý trình bày cho người dùng | `validation.quantity.range` |
| `severity` *(tùy chọn)* | Phân biệt lỗi chặn xử lý với cảnh báo | `error`, `warning` |

**Không nên bắt ứng dụng khách phân tích nội dung `message`** như `"Số lượng phải lớn hơn 0"` để tự suy ra quy tắc. Thông điệp có thể thay đổi theo ngôn ngữ, cách diễn đạt hoặc sản phẩm; `code` và `path` cần có hợp đồng riêng.

### 2.2. Cần phân biệt mã lỗi tổng thể và mã lỗi từng trường

Một phản hồi có thể có mã chung `validation_failed` để thông báo yêu cầu thất bại, trong khi mỗi mục `issues` có mã riêng `required`, `invalid_type` hoặc `duplicate`.

Điều này giúp tầng HTTP quyết định trạng thái và tầng UI quyết định cách gắn lỗi. Một ứng dụng có thể chọn HTTP 400 cho yêu cầu không hợp lệ, hoặc phân biệt lỗi cú pháp và lỗi dữ liệu theo chính sách API. Mã HTTP **không thay thế** danh sách lỗi, và tên mã lỗi phải được tài liệu hóa để tránh phá vỡ client khi đổi cách biểu diễn.

## 3. Đường dẫn trường: đừng chỉ lưu tên trường cuối cùng

### 3.1. Vì sao `field = "quantity"` chưa đủ?

Trong đơn hàng, có thể có hàng trăm dòng `items`. Khi lỗi xảy ra ở `quantity`, tên trường đơn lẻ không chỉ ra dòng nào:

```text
quantity                   ← thiếu vị trí
items[0].quantity          ← rõ dòng đầu
items[17].quantity         ← rõ dòng thứ 18
```

Tình huống tương tự xuất hiện với:

- `contacts[2].email`: email của liên hệ thứ ba.
- `addresses.billing.city`: thành phố của địa chỉ thanh toán.
- `settings["user.name"]`: khóa bản đồ thực sự chứa một dấu chấm.
- Một ràng buộc toàn bộ yêu cầu, ví dụ không được chọn đồng thời hai phương thức loại trừ nhau.

### 3.2. Lưu đường dẫn dưới dạng các đoạn có kiểu

Trong mã nguồn, một lựa chọn đơn giản là giữ đường dẫn như một **mảng các đoạn**:

```typescript
type PathSegment = string | number;
type FieldPath = readonly PathSegment[];

const emailPath: FieldPath = ["customerEmail"];
const quantityPath: FieldPath = ["items", 17, "quantity"];
const dynamicKeyPath: FieldPath = ["settings", "user.name"];
const rootPath: FieldPath = [];
```

Giữ dạng mảng giúp ta:

1. Thêm đoạn mới bằng `[...parent, "field"]` khi duyệt object lồng nhau.
2. Phân biệt chỉ số mảng dạng số với tên thuộc tính dạng chuỗi trong bộ nhớ.
3. Tránh phải ghép và tách chuỗi theo dấu `.` hoặc `[ ]`.
4. Chọn cách xuất sang JSON Pointer, chuỗi dùng trong UI hay nhật ký mà không thay đổi cấu trúc nội bộ.

Dữ liệu đường dẫn cũng phải tuân theo hợp đồng: trong một mảng, chỉ số nên là số nguyên không âm; trong object, khóa là chuỗi. Đối với dữ liệu đầu vào có key do người dùng kiểm soát, phải mã hóa key khi hiển thị hoặc đưa vào URL.

### 3.3. JSON Pointer khi trao đổi dữ liệu

**JSON Pointer** biểu diễn một vị trí trong tài liệu JSON bằng các token phân cách bởi dấu `/`. Nó có quy tắc escape:

- Ký tự `~` trở thành `~0`.
- Ký tự `/` trở thành `~1`.

Ví dụ:

| Các đoạn đường dẫn | JSON Pointer |
| --- | --- |
| `[]` | `""` — trỏ đến toàn bộ tài liệu |
| `["customerEmail"]` | `/customerEmail` |
| `["items", 1, "sku"]` | `/items/1/sku` |
| `["settings", "a/b"]` | `/settings/a~1b` |
| `["settings", "a~b"]` | `/settings/a~0b` |
| `["settings", "user.name"]` | `/settings/user.name` |

Hàm chuyển đổi:

```typescript
type PathSegment = string | number;
type FieldPath = readonly PathSegment[];

function toJsonPointer(path: FieldPath): string {
  return path
    .map((segment) =>
      "/" + String(segment)
        .replace(/~/g, "~0")
        .replace(/\//g, "~1")
    )
    .join("");
}

console.log(toJsonPointer([]));                  // ""
console.log(toJsonPointer(["items", 1, "sku"])); // "/items/1/sku"
console.log(toJsonPointer(["meta", "a/b"]));     // "/meta/a~1b"
```

Lưu ý: token `"1"` trong JSON Pointer không tự mang kiểu số. Khi áp dụng pointer lên tài liệu JSON, **kiểu của nút cha** quyết định token đó là chỉ số mảng hay tên thuộc tính object. Bởi vậy giữ đường dẫn kiểu mảng trong nội bộ vẫn có lợi.

Đừng nhầm `""` — pointer đến **gốc tài liệu** — với `"/"` — pointer đến một thuộc tính có tên chuỗi rỗng ở gốc.

### 3.4. Dot notation hữu ích để đọc, nhưng không phải chuẩn mã hóa chung

`items[1].sku` dễ đọc trong log, nhưng `settings.user.name` có thể chỉ:

- trường `name` của object `user` trong `settings`; hoặc
- một key tên `"user.name"` bên trong `settings`.

Khi cần tính chính xác qua API, hãy dùng một chuẩn path có escaping rõ ràng. Có thể dựng chuỗi dot/bracket để hiển thị cho người phát triển, nhưng không nên dùng nó làm khóa giao thức nếu chưa định nghĩa đầy đủ cách escape.

## 4. Tập hợp nhiều lỗi: cơ chế và giới hạn

### 4.1. Hai chiến lược cơ bản

**Fail-fast** dừng ngay khi phát hiện lỗi đầu tiên:

```text
Kiểm tra email
  ├─ sai → trả lỗi, dừng
  └─ đúng → kiểm tra địa chỉ
               ├─ sai → trả lỗi, dừng
               └─ đúng → kiểm tra các dòng hàng ...
```

**Accumulation** tiếp tục kiểm tra những phần **độc lập**, rồi trả một danh sách:

```text
Kiểm tra email ─────────────┐
Kiểm tra địa chỉ ───────────┤
Kiểm tra từng dòng hàng ────┼─→ danh sách issue
Kiểm tra quy tắc liên trường┘
```

| Tiêu chí | Fail-fast | Tập hợp nhiều lỗi |
| --- | --- | --- |
| Phản hồi cho người dùng nhập biểu mẫu | Có thể phải sửa và gửi lại nhiều lần | Biết nhiều trường cần sửa trong một lượt |
| Lô nhập dữ liệu lớn | Có thể dừng sớm để tiết kiệm chi phí | Tạo báo cáo lỗi theo từng hàng/trường |
| Mã nguồn đơn giản | Thường dễ viết hơn | Cần quy ước gom lỗi và xử lý phụ thuộc |
| Khi lỗi đầu làm các bước sau không an toàn | Phù hợp | Vẫn phải dừng **nhánh phụ thuộc** |
| Sử dụng bộ nhớ cho lỗi | Thường ít hơn | Cần giới hạn số lỗi và kích thước phản hồi |

**Tích lũy lỗi không có nghĩa cứ tiếp tục chạy mọi phép kiểm tra.** Ta chỉ tiếp tục ở những nơi có đủ dữ kiện hợp lệ và không gây nguy hiểm hoặc không tạo thông báo sai.

### 4.2. Tại sao lỗi phụ thuộc phải được chặn?

Giả sử `shippingAddress` đang là chuỗi `"Hà Nội"` thay vì một object. Việc chạy `shippingAddress.city.trim()` có thể gây exception. Trong tình huống này, nên báo:

```json
{
  "path": "/shippingAddress",
  "code": "invalid_type"
}
```

Không nên cố báo tiếp `/shippingAddress/city` là thiếu, bởi **không có một object địa chỉ hợp lệ để kiểm tra trường `city`**. Những lỗi con đó là lỗi dây chuyền do cấu trúc cha sai và khiến người dùng hiểu nhầm.

Ngược lại, nếu `shippingAddress` là object nhưng thiếu `city` và `line1` rỗng, cả hai lỗi con đều có thể được báo vì hai trường tương đối độc lập.

### 4.3. Một quy tắc thực dụng

Đối với mỗi nút dữ liệu:

1. **Kiểm tra hình dạng cha trước:** object, array, chuỗi, số, v.v.
2. **Nếu cha sai loại, ghi lỗi tại cha và dừng nhánh đó.**
3. **Nếu cha đúng loại, kiểm tra các con độc lập** và gom các lỗi.
4. **Chỉ chạy quy tắc liên trường khi các giá trị nó phụ thuộc đã hợp lệ.**
5. **Chỉ tạo giá trị miền nghiệp vụ hoàn chỉnh khi không còn lỗi chặn xử lý.**

Nhờ vậy danh sách lỗi vừa hữu ích vừa tránh được những phép truy cập không an toàn.

## 5. Thiết kế hợp đồng lỗi bằng TypeScript

Một kiểu lỗi rõ ràng giúp cả validator, tầng API và giao diện cùng sử dụng thống nhất:

```typescript
type PathSegment = string | number;
type FieldPath = readonly PathSegment[];

type IssueCode =
  | "required"
  | "invalid_type"
  | "blank"
  | "invalid_format"
  | "not_integer"
  | "out_of_range"
  | "too_few_items"
  | "too_many_items"
  | "duplicate";

type IssueParams = Readonly<Record<string, string | number>>;

type ValidationIssue = Readonly<{
  path: FieldPath;
  code: IssueCode;
  params?: IssueParams;
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly ValidationIssue[] }>;
```

`ValidationResult<T>` buộc phía gọi phân biệt rõ hai nhánh:

- **`ok: true`:** có giá trị `T` đã thỏa các kiểm tra trong hợp đồng validator.
- **`ok: false`:** không có giá trị `T` để đưa vào nghiệp vụ; có danh sách lỗi cần xử lý.

Hợp đồng nên yêu cầu khi `ok === false`, `issues` **không rỗng**. Trong code mẫu dưới đây, ta giữ bất biến đó bằng luồng xử lý; nếu muốn trình biên dịch thể hiện trực tiếp, có thể dùng kiểu tuple `readonly [ValidationIssue, ...ValidationIssue[]]` và tạo một hàm xây dựng lỗi có kiểm tra.

### 5.1. Vì sao không trả “object nửa hợp lệ” làm đầu ra chính?

Một validator có thể biết `email` đã hợp lệ nhưng `items` đang lỗi. Tuy nhiên, nếu trả một `CheckoutRequest` đầy đủ với vài trường `undefined` rồi cho đi tiếp, các hàm nghiệp vụ rất dễ quên kiểm tra.

Có thể xây giao diện xem trước dữ liệu hợp lệ một phần, nhưng nên dùng **kiểu riêng cho phần dữ liệu chưa hoàn chỉnh**. Đối với lệnh cần được thực thi, cách an toàn hơn là **chỉ xuất giá trị domain hoàn chỉnh khi mọi ràng buộc bắt buộc đã đạt**.

### 5.2. Mã lỗi là hợp đồng, không phải lời nhắn ngẫu nhiên

Giả sử `quantity = 0`. Ta có thể trả:

```json
{
  "path": "/items/0/quantity",
  "code": "out_of_range",
  "params": { "min": 1, "max": 100 }
}
```

Giao diện tiếng Việt có thể trình bày **“Số lượng phải từ 1 đến 100”**; giao diện tiếng Anh có thể trình bày **“Quantity must be between 1 and 100”**. Các client không cần phụ thuộc vào đúng câu tiếng Việt.

Không nên nhét dữ liệu đầu vào thô vào mã lỗi, ví dụ `invalid_email_user_example@example.com`, hoặc tạo mã mới từ thông báo exception. Mã cần **ổn định, hữu hạn và có ý nghĩa**.

## 6. Ví dụ hoàn chỉnh: kiểm tra yêu cầu thanh toán

Ta sẽ viết validator cho một yêu cầu gồm email, địa chỉ giao hàng và danh sách sản phẩm. Đây là ví dụ tự chứa, sử dụng TypeScript thông thường và không cần thư viện ngoài.

Các quy tắc được chọn nhằm minh họa:

- `customerEmail` là chuỗi không rỗng và có cấu trúc email tối thiểu.
- `shippingAddress` là object chứa `recipient`, `line1`, `city` và mã quốc gia gồm hai chữ cái.
- `items` là mảng từ 1 đến 100 dòng.
- Mỗi dòng có `sku` không rỗng và `quantity` là số nguyên từ 1 đến 100.
- Hai dòng không được có cùng `sku` sau khi bỏ khoảng trắng đầu/cuối. Ví dụ coi SKU phân biệt chữ hoa/thường; hệ thống thật có thể có hợp đồng khác.

**Giới hạn quan trọng:** Biểu thức email trong ví dụ chỉ kiểm tra định dạng tối thiểu. Nó không thay thế quy trình xác minh quyền sở hữu email hay validator email đầy đủ phù hợp sản phẩm. Mã quốc gia hai chữ cái cũng cần kiểm tra với danh sách quốc gia được phép ở ứng dụng thật, không chỉ kiểm tra dạng chữ.

### 6.1. Kiểu đầu ra

```typescript
type ShippingAddress = Readonly<{
  recipient: string;
  line1: string;
  city: string;
  countryCode: string;
}>;

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type CheckoutRequest = Readonly<{
  customerEmail: string;
  shippingAddress: ShippingAddress;
  items: readonly OrderLine[];
}>;
```

Các kiểu này chỉ nên xuất hiện sau khi dữ liệu `unknown` đã được kiểm tra. Cú pháp `as CheckoutRequest` trên JSON đầu vào **không thực hiện validation tại runtime**.

### 6.2. Các hàm nền tảng

Các đoạn TypeScript từ phần 5 đến 6.5 cùng thuộc một module. Ta dùng mảng `issues` nội bộ để gom kết quả, nhưng không chia sẻ mảng đó ra ngoài trong lúc kiểm tra.

```typescript
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function addIssue(
  issues: ValidationIssue[],
  path: FieldPath,
  code: IssueCode,
  params?: IssueParams
): void {
  issues.push({ path: [...path], code, ...(params ? { params } : {}) });
}

function readNonBlankText(
  value: unknown,
  path: FieldPath,
  issues: ValidationIssue[]
): string | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }

  if (typeof value !== "string") {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }

  const normalized = value.trim();
  if (normalized.length === 0) {
    addIssue(issues, path, "blank");
    return undefined;
  }

  return normalized;
}

function readQuantity(
  value: unknown,
  path: FieldPath,
  issues: ValidationIssue[]
): number | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }

  if (typeof value !== "number" || !Number.isFinite(value)) {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }

  if (!Number.isInteger(value)) {
    addIssue(issues, path, "not_integer");
    return undefined;
  }

  if (value < 1 || value > 100) {
    addIssue(issues, path, "out_of_range", { min: 1, max: 100 });
    return undefined;
  }

  return value;
}
```

Ở đây có sự phân biệt rõ:

- **`undefined`:** trường không có trong object theo cách truy cập thông thường → `required`.
- **`null`:** trường hiện diện nhưng sai kiểu → `invalid_type`.
- **Chuỗi rỗng/đầy khoảng trắng:** có kiểu chuỗi nhưng không có nội dung → `blank`.
- **Số thập phân không nguyên:** `not_integer`.
- **Số nguyên nằm ngoài giới hạn:** `out_of_range`.

Quy ước `undefined` là thiếu trường phù hợp với ví dụ xử lý JSON. Nếu dữ liệu được tạo trực tiếp trong JavaScript và một thuộc tính tồn tại với giá trị `undefined`, có thể cần `Object.hasOwn` để phân biệt **không tồn tại thuộc tính** với **thuộc tính hiện diện có giá trị undefined**. Hợp đồng cần chọn rõ; trong JSON hợp lệ, `undefined` không phải một giá trị có thể biểu diễn.

### 6.3. Kiểm tra object lồng nhau

```typescript
function readShippingAddress(
  value: unknown,
  path: FieldPath,
  issues: ValidationIssue[]
): ShippingAddress | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }

  if (!isRecord(value)) {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }

  const recipient = readNonBlankText(
    value.recipient, [...path, "recipient"], issues
  );
  const line1 = readNonBlankText(
    value.line1, [...path, "line1"], issues
  );
  const city = readNonBlankText(
    value.city, [...path, "city"], issues
  );

  const countryRaw = readNonBlankText(
    value.countryCode, [...path, "countryCode"], issues
  );
  const countryCode = countryRaw?.toUpperCase();

  if (
    countryCode !== undefined &&
    !/^[A-Z]{2}$/.test(countryCode)
  ) {
    addIssue(
      issues, [...path, "countryCode"], "invalid_format"
    );
  }

  if (
    recipient === undefined ||
    line1 === undefined ||
    city === undefined ||
    countryCode === undefined ||
    !/^[A-Z]{2}$/.test(countryCode)
  ) {
    return undefined;
  }

  return { recipient, line1, city, countryCode };
}
```

Điều kiện đầu tiên xác nhận object cha. Nếu cha sai, hàm trả **một lỗi ở đường dẫn cha**, không cố đọc các trường con. Nếu cha đúng kiểu, các trường con được kiểm tra độc lập, vì vậy một địa chỉ có thể báo đồng thời lỗi `recipient` và `city`.

Ví dụ dùng chuẩn hóa `countryCode` thành chữ hoa. Đây là một **quy tắc chuẩn hóa được chọn công khai**, không phải hành vi mọi API đều nên tự thực hiện.

### 6.4. Kiểm tra mảng và quy tắc trùng lặp

```typescript
function readItems(
  value: unknown,
  path: FieldPath,
  issues: ValidationIssue[]
): readonly OrderLine[] | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }

  if (!Array.isArray(value)) {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }

  if (value.length === 0) {
    addIssue(issues, path, "too_few_items");
    return undefined;
  }

  if (value.length > 100) {
    addIssue(issues, path, "too_many_items", { max: 100 });
    return undefined;
  }

  const parsed: OrderLine[] = [];
  const firstSkuIndex = new Map<string, number>();
  let valid = true;

  for (let i = 0; i < value.length; i++) {
    const itemPath = [...path, i];
    const rawItem: unknown = value[i];

    if (!isRecord(rawItem)) {
      addIssue(issues, itemPath, "invalid_type");
      valid = false;
      continue;
    }

    const sku = readNonBlankText(
      rawItem.sku, [...itemPath, "sku"], issues
    );
    const quantity = readQuantity(
      rawItem.quantity, [...itemPath, "quantity"], issues
    );

    if (sku !== undefined) {
      const firstIndex = firstSkuIndex.get(sku);

      if (firstIndex !== undefined) {
        addIssue(
          issues, [...itemPath, "sku"], "duplicate",
          { firstIndex }
        );
        valid = false;
      } else {
        firstSkuIndex.set(sku, i);
      }
    }

    if (sku === undefined || quantity === undefined) {
      valid = false;
    } else {
      parsed.push({ sku, quantity });
    }
  }

  return valid ? parsed : undefined;
}
```

Các lỗi trong mảng được gắn trực tiếp với chỉ số `i`, tính từ **0**. Nếu phần tử thứ ba thiếu `quantity`, đường dẫn là `["items", 2, "quantity"]` hoặc `/items/2/quantity`. Chỉ số 0-based trong API có thể khác số thứ tự hàng hiển thị (1-based); UI cần chuyển đổi tương ứng.

Ở đây, kiểm tra trùng SKU có thể chạy khi `sku` hợp lệ, ngay cả lúc `quantity` của dòng đó sai. Hai quy tắc không phụ thuộc nhau, nên có thể báo cả hai lỗi.

Giới hạn tối đa 100 dòng được kiểm tra **trước khi lặp** để tránh việc một yêu cầu bất thường buộc validator duyệt một danh sách không giới hạn. Trong hệ thống tiếp nhận dữ liệu thực tế, còn cần giới hạn kích thước body và số lượng khóa trước hoặc trong quá trình parse.

### 6.5. Validator tổng hợp

```typescript
function validateCheckout(
  input: unknown
): ValidationResult<CheckoutRequest> {
  const issues: ValidationIssue[] = [];

  if (!isRecord(input)) {
    addIssue(issues, [], "invalid_type");
    return { ok: false, issues };
  }

  const customerEmail = readNonBlankText(
    input.customerEmail, ["customerEmail"], issues
  );

  if (
    customerEmail !== undefined &&
    !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(customerEmail)
  ) {
    addIssue(issues, ["customerEmail"], "invalid_format");
  }

  const shippingAddress = readShippingAddress(
    input.shippingAddress, ["shippingAddress"], issues
  );

  const items = readItems(
    input.items, ["items"], issues
  );

  if (
    issues.length > 0 ||
    customerEmail === undefined ||
    shippingAddress === undefined ||
    items === undefined
  ) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { customerEmail, shippingAddress, items },
  };
}
```

Đây là hàm kiểm tra dữ liệu **không phụ thuộc database hay mạng**:

- Nó nhận `unknown` và trả kết quả có cấu trúc.
- Nó không ném exception để biểu diễn các lỗi đầu vào thông thường.
- Nó chỉ tạo `CheckoutRequest` khi mọi điều kiện bắt buộc đã đạt.
- Thứ tự lỗi ổn định theo thứ tự các bước kiểm tra được viết ra.
- Với cùng đầu vào, không bị các tác vụ khác sửa trong lúc chạy, kết quả giống nhau.

Việc dùng mảng `issues` có thể thay đổi **cục bộ trong một lần gọi hàm** không mâu thuẫn với mục tiêu giảm trạng thái biến đổi dùng chung của DOP. Điều quan trọng là trạng thái đó không bị lộ ra ngoài hoặc chia sẻ giữa các yêu cầu.

### 6.6. Kết quả kiểm tra nhiều lỗi

```typescript
const input: unknown = {
  customerEmail: "khong-hop-le",
  shippingAddress: {
    recipient: " ",
    line1: "12 Phố A",
    city: 42,
    countryCode: "VNM",
  },
  items: [
    { sku: "BOOK-1", quantity: 0 },
    { sku: "BOOK-1", quantity: 2 },
    { sku: "", quantity: "3" },
  ],
};

const result = validateCheckout(input);

if (!result.ok) {
  console.log(result.issues.map((issue) => ({
    path: toJsonPointer(issue.path),
    code: issue.code,
    params: issue.params,
  })));
}
```

Kết quả tương ứng gồm các vấn đề sau (thứ tự phụ thuộc thứ tự các phép kiểm tra trong mã):

| Đường dẫn | Mã lỗi | Nguyên nhân |
| --- | --- | --- |
| `/customerEmail` | `invalid_format` | Chuỗi email không khớp quy tắc định dạng tối thiểu |
| `/shippingAddress/recipient` | `blank` | Chỉ chứa khoảng trắng |
| `/shippingAddress/city` | `invalid_type` | Giá trị là số thay vì chuỗi |
| `/shippingAddress/countryCode` | `invalid_format` | Ba chữ cái thay vì hai chữ |
| `/items/0/quantity` | `out_of_range` | Số lượng bằng 0 |
| `/items/1/sku` | `duplicate` | Trùng SKU ở chỉ số 0 |
| `/items/2/sku` | `blank` | SKU là chuỗi rỗng |
| `/items/2/quantity` | `invalid_type` | Chuỗi `"3"` thay vì số `3` |

Hàm không âm thầm chuyển `"3"` thành số `3`. Nếu API muốn hỗ trợ ép kiểu, cần định nghĩa rõ ràng tại bước chuẩn hóa và nhất quán giữa mọi client. Tránh tự động biến mọi chuỗi thành số, đặc biệt khi dữ liệu chứa mã có số 0 ở đầu hoặc giá trị tiền tệ.

## 7. Quy tắc liên trường: chỉ kiểm tra khi có đủ dữ kiện

Nhiều ràng buộc liên quan nhiều trường, chẳng hạn:

- Nếu `deliveryMethod = "pickup"` thì không cần địa chỉ giao hàng.
- Nếu `invoiceRequested = true` thì mã số thuế phải có định dạng hợp lệ.
- Ngày kết thúc phải sau ngày bắt đầu.
- Tổng số lượng dòng hàng không được vượt giới hạn.
- Không được chọn đồng thời hai tùy chọn loại trừ nhau.

### 7.1. Tránh lỗi dây chuyền do dữ liệu nguồn sai

Giả sử đầu vào có:

```json
{
  "startDate": "khong-phai-ngay",
  "endDate": "2026-11-30"
}
```

Validator nên báo lỗi định dạng tại `/startDate`. Nếu chưa thể chuyển `startDate` thành ngày hợp lệ, nó **không có cơ sở** để đánh giá ràng buộc “`endDate` phải sau `startDate`”. Báo thêm `date_order_invalid` lúc này có thể là lỗi không chính xác.

Mô hình thực hành:

```typescript
type ParsedDate = Readonly<{
  year: number;
  month: number;
  day: number;
}>;

function checkDateOrder(
  start: ParsedDate | undefined,
  end: ParsedDate | undefined,
  issues: ValidationIssue[]
): void {
  if (start === undefined || end === undefined) {
    return; // Thiếu dữ kiện hợp lệ: bỏ qua quy tắc phụ thuộc
  }

  const startKey = start.year * 10000 + start.month * 100 + start.day;
  const endKey = end.year * 10000 + end.month * 100 + end.day;

  if (endKey < startKey) {
    // "invalid_date_order" cần được bổ sung vào IssueCode
    // khi dùng ví dụ này trong validator thực tế.
    issues.push({
      path: ["endDate"],
      code: "invalid_format",
    });
  }
}
```

Ví dụ so sánh trên áp dụng cho **ngày theo lịch** đã được parse/kiểm tra tính hợp lệ (bao gồm ngày trong tháng và năm nhuận), không phải thời điểm có múi giờ. Trong code sản phẩm, nên định nghĩa mã riêng `invalid_date_order` thay vì dùng lại `invalid_format` để diễn đạt một quy tắc khác.

Điều quan trọng không phải phép so sánh `YYYYMMDD`, mà là **phụ thuộc giữa các bước**: phải parse được ngày trước khi xét thứ tự.

### 7.2. Đặt lỗi liên trường ở đâu?

Không phải mọi ràng buộc đều thuộc riêng một trường. Có thể chọn:

1. **Trường có thể sửa để giải quyết lỗi**, ví dụ `["endDate"]` khi ngày kết thúc quá sớm.
2. **Đường dẫn cha chung**, ví dụ `["dateRange"]` nếu cần xem hai đầu mút như một cặp.
3. **Đường dẫn gốc** `[]` nếu toàn bộ tổ hợp dữ liệu không được phép.

Nên chọn một quy tắc nhất quán, tài liệu hóa cho giao diện. Nếu một lỗi áp dụng đồng thời nhiều trường, có thể thiết kế thêm `relatedPaths` hoặc `paths`, nhưng cần xác định rõ thuộc tính nào là vị trí chính và cách client xử lý.

### 7.3. Tập hợp theo nhóm độc lập, dừng theo nhánh phụ thuộc

```mermaid
flowchart TD
    A["Nhận input: unknown"] --> B{"Dạng object hợp lệ?"}
    B -->|Không| X["Issue tại root; dừng toàn bộ nhánh"]
    B -->|Có| C["Kiểm tra các trường độc lập"]
    C --> D["Kiểm tra các phần tử mảng"]
    C --> E["Kiểm tra object lồng nhau"]
    D --> F["Gom issue"]
    E --> F
    F --> G{"Các giá trị phụ thuộc đã hợp lệ?"}
    G -->|Có| H["Kiểm tra ràng buộc liên trường"]
    G -->|Không| I["Bỏ qua ràng buộc cần dữ kiện đó"]
    H --> J["Trả Result: value hoặc issues"]
    I --> J
```

Đây là mô hình kết hợp tính tường minh của dữ liệu lỗi với logic kiểm tra an toàn, tránh hai cực đoan: luôn dừng lỗi đầu tiên hoặc cố kiểm tra mọi thứ bất kể dữ liệu đã sai cấu trúc.

## 8. Validation thuần và kiểm tra phụ thuộc tài nguyên ngoài

Không phải mọi điều kiện đều kiểm tra được chỉ từ payload. Ví dụ:

- Email đã có người dùng khác đăng ký chưa?
- Mã giảm giá còn hiệu lực trong hệ thống hiện tại không?
- `sku` có tồn tại trong kho sản phẩm không?
- Số lượng tồn kho có đủ tại thời điểm đặt hàng không?

Các câu hỏi này phụ thuộc **database, dịch vụ ngoài hoặc trạng thái thay đổi theo thời gian**. Không nên giấu truy vấn trong hàm `validateCheckout(input)` thuần ở phần 6.

Có thể tổ chức thành các bước:

```mermaid
flowchart LR
    A["JSON từ client"] --> B["Parse + kiểm tra hợp đồng dữ liệu"]
    B --> C{"Hợp lệ?"}
    C -->|Không| D["Trả issues theo path"]
    C -->|Có| E["Lấy dữ kiện nghiệp vụ / I-O"]
    E --> F["Đánh giá quy tắc nghiệp vụ"]
    F --> G{"Có được chấp nhận?"}
    G -->|Không| H["Trả lỗi nghiệp vụ có mã rõ"]
    G -->|Có| I["Ghi có transaction và xử lý hiệu ứng"]
```

Sự phân tách này làm rõ hai loại lỗi:

| Loại lỗi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Sai hợp đồng đầu vào** | `/items/1/quantity` không phải số nguyên | Trả lỗi validation, không cần truy vấn database |
| **Sai quy tắc từ dữ kiện hiện tại** | Mã khuyến mãi đã hết hạn | Trả từ chối nghiệp vụ theo chính sách |
| **Xung đột trạng thái đồng thời** | Hai yêu cầu cùng đặt số lượng tồn kho cuối cùng | Transaction, kiểm tra phiên bản hoặc thao tác nguyên tử |
| **Lỗi hạ tầng** | Database mất kết nối | Theo dõi, retry/circuit breaker phù hợp; không đổ lỗi cho một trường đầu vào |

**Không được coi kiểm tra `stock >= quantity` trước lúc ghi là đảm bảo không bán quá tồn kho.** Trạng thái có thể thay đổi giữa lúc kiểm tra và lúc cập nhật; quyết định cuối cùng phải được thực thi với cơ chế nhất quán dữ liệu phù hợp.

Một số lỗi nghiệp vụ có thể được gắn vào trường, ví dụ `/promoCode`, nhưng cách biểu diễn phải phân biệt với lỗi cú pháp/hình dạng đầu vào nếu client cần xử lý khác.

## 9. Từ danh sách lỗi đến phản hồi API

Ứng dụng phía trước thường cần một cấu trúc JSON ổn định:

```json
{
  "type": "validation_error",
  "requestId": "req-example-123",
  "issues": [
    {
      "path": "/customerEmail",
      "code": "invalid_format"
    },
    {
      "path": "/items/0/quantity",
      "code": "out_of_range",
      "params": { "min": 1, "max": 100 }
    }
  ],
  "truncated": false
}
```

Các trường được chọn minh họa một hợp đồng API, không phải một tiêu chuẩn bắt buộc duy nhất.

### 9.1. Những quyết định cần ghi trong tài liệu API

- **Chuẩn path:** JSON Pointer hay cách biểu diễn khác? Con số trong mảng dùng chỉ số 0 hay 1?
- **Phân loại lỗi:** danh sách `code` có những giá trị nào và ý nghĩa ổn định ra sao?
- **Lỗi gốc:** biểu diễn bằng `path: ""` hay một đối tượng lỗi riêng?
- **Thứ tự:** lỗi được gửi theo thứ tự schema, theo chỉ số mảng hay không đảm bảo thứ tự?
- **Số lượng tối đa:** server có cắt bớt lỗi không và client nhận biết bằng cách nào?
- **Độ tương thích:** trường mới trong issue có được phép bổ sung? Client nên xử lý code lạ thế nào?
- **Mức độ chi tiết:** tham số nào được phép hiển thị và tham số nào cần giữ riêng phía máy chủ?

Một chính sách phổ biến là cho client **bỏ qua trường mở rộng không nhận biết** và dùng thông báo dự phòng cho `code` mới, nhưng không tự ý bỏ qua lỗi chặn gửi lại dữ liệu.

### 9.2. Chọn trạng thái HTTP

Đối với HTTP API, cần phân biệt các tình huống:

- JSON không parse được hoặc yêu cầu không đúng kiểu giao thức: thường được xử lý ở ranh giới cú pháp.
- Payload parse được nhưng không thỏa hợp đồng trường: phản hồi lỗi validation.
- Yêu cầu hợp lệ nhưng trạng thái tài nguyên xung đột: phản hồi lỗi nghiệp vụ/xung đột riêng.
- Dịch vụ ngoài tạm thời không khả dụng: phản hồi lỗi hạ tầng phù hợp, có chính sách thử lại.

HTTP 400 và 422 đều xuất hiện trong nhiều thiết kế API cho các tình huống đầu vào không hợp lệ; lựa chọn cụ thể phải nhất quán với hợp đồng của sản phẩm. Không nên gắn mọi exception thành 422 chỉ vì request có trường dữ liệu.

## 10. Gắn lỗi vào giao diện nhập liệu

Danh sách issue thường cần hai hình thức trình bày:

1. **Tại trường:** thông báo bên dưới ô nhập liệu hoặc cạnh dòng mảng bị lỗi.
2. **Tổng hợp:** bản tóm tắt các vấn đề, hữu ích khi biểu mẫu dài hoặc người dùng sử dụng công nghệ hỗ trợ.

Ví dụ:

```text
Thông tin khách hàng
Email: [khong-hop-le        ]
       Email chưa đúng định dạng.

Địa chỉ giao hàng
Người nhận: [             ]
            Vui lòng nhập tên người nhận.

Danh sách sản phẩm
Dòng 1: BOOK-1  Số lượng [0]
                 Số lượng phải từ 1 đến 100.
Dòng 2: BOOK-1  Số lượng [2]
        Mã sản phẩm bị lặp với dòng 1.
```

Giao diện có thể dùng dữ liệu `path` để xác định ô tương ứng. Nhưng khi danh sách mảng bị thay đổi, cần lưu ý:

- Nếu người dùng xóa dòng đầu tiên, chỉ số của những dòng sau thay đổi. **Lỗi của một lần gửi cũ không nên gắn mù quáng vào chỉ số mới.**
- UI nên xóa hoặc tính lại các lỗi liên quan khi dữ liệu thay đổi, hoặc quản lý mã định danh nội bộ cho từng dòng để ánh xạ khi sắp xếp.
- Thông báo phải rõ ràng, có khả năng truy cập bằng bàn phím và công nghệ hỗ trợ; **không chỉ dùng màu sắc** để biểu thị lỗi.
- Lỗi ở đường dẫn gốc hoặc lỗi liên trường có thể cần hiển thị ở mức nhóm thay vì một ô duy nhất.

### 10.1. Dịch thông báo ở đâu?

Một cách tách trách nhiệm:

```text
Server:  { path: "/items/0/quantity",
           code: "out_of_range",
           params: { min: 1, max: 100 } }

UI vi:   "Số lượng phải từ 1 đến 100."
UI en:   "Quantity must be between 1 and 100."
```

Server có thể trả `message` đã bản địa hóa để client đơn giản hơn, hoặc trả `messageKey`/`code` để client dịch. Cả hai đều có thể hợp lý. Dù chọn cách nào, **client không nên buộc phải suy luận từ văn bản để biết loại lỗi**.

Phần `params` cần được định nghĩa theo từng `code`. Ví dụ `out_of_range` dùng `min`, `max`; `duplicate` có thể có `firstIndex`. Không cho phép một tham số không kiểm soát chứa HTML được gắn thẳng vào giao diện dưới dạng mã thực thi.

## 11. Giới hạn khối lượng lỗi và chống quá tải

Một lô nhập có hàng trăm nghìn dòng có thể phát sinh hàng triệu lỗi. Việc cố trả tất cả lỗi trong một phản hồi HTTP sẽ tiêu tốn CPU, bộ nhớ và băng thông, đồng thời khiến UI khó sử dụng.

Cần đặt giới hạn ở nhiều tầng:

1. **Kích thước đầu vào:** giới hạn body, độ sâu lồng nhau, độ dài chuỗi và số phần tử mảng.
2. **Số issue:** ví dụ tối đa 100 hoặc 200 vấn đề cho một yêu cầu tương tác.
3. **Kích thước phản hồi:** giới hạn tổng byte JSON, độ dài path và tham số.
4. **Thời gian kiểm tra:** giới hạn phép kiểm tra phức tạp, tránh biểu thức chính quy có nguy cơ chạy quá lâu.
5. **Dữ liệu nhạy cảm:** tránh sao chép nguyên email, token, mật khẩu hoặc số tài khoản vào phản hồi lỗi và nhật ký.

Ví dụ một collector có hạn mức:

```typescript
type IssueCollector = Readonly<{
  add: (issue: ValidationIssue) => void;
  result: () => Readonly<{
    issues: readonly ValidationIssue[];
    truncated: boolean;
  }>;
}>;

function createIssueCollector(maxIssues: number): IssueCollector {
  if (!Number.isInteger(maxIssues) || maxIssues < 1) {
    throw new Error("maxIssues phải là số nguyên dương");
  }

  const issues: ValidationIssue[] = [];
  let truncated = false;

  return {
    add(issue) {
      if (issues.length < maxIssues) {
        issues.push(issue);
      } else {
        truncated = true;
      }
    },
    result() {
      return {
        issues: [...issues],
        truncated,
      };
    },
  };
}
```

Đây là ví dụ về **giới hạn dữ liệu lỗi được lưu**, không tự dừng các vòng kiểm tra. Muốn cắt giảm CPU, validator phải biết collector đã đủ lỗi và có chính sách dừng việc duyệt dữ liệu còn lại. Khi dừng sớm, `truncated` cần biểu thị chính xác rằng **có thể còn lỗi chưa báo**; không được ngụ ý các trường không xuất hiện trong `issues` đều hợp lệ.

Đối với batch/offline validation, có thể ghi báo cáo theo luồng ra tệp hoặc kho lưu trữ theo trang thay vì giữ toàn bộ trong bộ nhớ. Mỗi issue vẫn giữ path ổn định; bổ sung mã batch, số bản ghi hoặc ID của dòng dữ liệu để có thể tra cứu lỗi ở đúng nguồn.

## 12. Dữ liệu lỗi có thể làm rò rỉ thông tin

Một lỗi như `user_not_found` trong quy trình khôi phục mật khẩu có thể giúp kẻ tấn công xác định tài khoản tồn tại hay không. Một lỗi chứa toàn bộ payload có thể vô tình đưa dữ liệu cá nhân vào log, hệ thống theo dõi hoặc phản hồi cho người dùng không được phép xem.

Vì vậy, cần phân biệt:

| Ngữ cảnh | Có thể hiển thị | Cần tránh |
| --- | --- | --- |
| Biểu mẫu khách hàng gửi dữ liệu của chính họ | Tên trường, ràng buộc độ dài, mã lỗi định dạng | Chi tiết tài khoản người khác, dữ liệu nội bộ |
| API nghiệp vụ có xác thực | Mã lỗi và path đã được phép công bố | Stack trace, tên bảng/SQL, khóa bí mật |
| Nhật ký kỹ thuật nội bộ | Request/correlation ID, mã lỗi, path đã kiểm soát | Mật khẩu, token, dữ liệu thanh toán đầy đủ |
| Lô dữ liệu có thông tin cá nhân | ID bản ghi, chỉ số hàng, mã vi phạm | Sao chép toàn bộ hàng dữ liệu vào thông báo |

Một mô hình lỗi giàu cấu trúc giúp **ẩn dữ liệu nhạy cảm mà vẫn giữ đủ thông tin để sửa lỗi**. Ví dụ `path: "/password", code: "too_short"` có thể hữu ích; ghi trực tiếp giá trị mật khẩu vào `params` thì không nên.

Nếu tên key động do người dùng nhập chứa dữ liệu nhạy cảm, ngay cả **path** cũng có thể mang nội dung cần bảo vệ. Có thể dùng chỉ số hoặc định danh đã mã hóa theo chính sách, hoặc chỉ trả đường dẫn đến object cha.

## 13. Kiểm thử không chỉ kiểm tra số lượng lỗi

Kiểm thử một validator cần xác nhận **cả logic lẫn định vị**. Việc assert `issues.length === 3` là chưa đủ, vì ba lỗi có thể bị gắn nhầm trường.

### 13.1. Kiểm thử tình huống dữ liệu hợp lệ

```typescript
import { strict as assert } from "node:assert";

const validInput: unknown = {
  customerEmail: "buyer@example.com",
  shippingAddress: {
    recipient: "Lan",
    line1: "12 Phố A",
    city: "Hà Nội",
    countryCode: "vn",
  },
  items: [
    { sku: "BOOK-1", quantity: 2 },
  ],
};

const accepted = validateCheckout(validInput);

assert.equal(accepted.ok, true);

if (accepted.ok) {
  assert.equal(accepted.value.shippingAddress.countryCode, "VN");
  assert.equal(accepted.value.items[0].quantity, 2);
}
```

Kiểm thử này thể hiện một quy tắc chuẩn hóa đã chọn: `"vn"` được chuyển thành `"VN"`.

### 13.2. Kiểm thử nhiều lỗi và đường dẫn chính xác

```typescript
const badInput: unknown = {
  customerEmail: "sai",
  shippingAddress: {
    recipient: "",
    line1: "12 Phố A",
    city: 42,
    countryCode: "VNM",
  },
  items: [
    { sku: "BOOK-1", quantity: 0 },
    { sku: "BOOK-1", quantity: 2 },
  ],
};

const rejected = validateCheckout(badInput);
assert.equal(rejected.ok, false);

if (!rejected.ok) {
  const keys = rejected.issues.map(
    (issue) => toJsonPointer(issue.path) + ":" + issue.code
  );

  assert.deepEqual(keys, [
    "/customerEmail:invalid_format",
    "/shippingAddress/recipient:blank",
    "/shippingAddress/city:invalid_type",
    "/shippingAddress/countryCode:invalid_format",
    "/items/0/quantity:out_of_range",
    "/items/1/sku:duplicate",
  ]);
}
```

Bài kiểm tra này bắt được nhiều loại sai sót: bỏ sót lỗi thứ hai, nhầm chỉ số mảng, báo sai mã hoặc thay đổi thứ tự không được dự kiến. Nếu API cố ý không bảo đảm thứ tự, kiểm thử nên so theo **tập hợp đa phần tử (multiset)** các cặp `path + code` thay vì phụ thuộc thứ tự.

### 13.3. Kiểm thử lỗi cấu trúc cha

```typescript
const invalidAddress = validateCheckout({
  customerEmail: "buyer@example.com",
  shippingAddress: "khong-phai-object",
  items: [{ sku: "BOOK-1", quantity: 1 }],
});

assert.equal(invalidAddress.ok, false);

if (!invalidAddress.ok) {
  const paths = invalidAddress.issues.map(
    (issue) => toJsonPointer(issue.path)
  );

  assert.deepEqual(paths, ["/shippingAddress"]);
}
```

Kỳ vọng chỉ có **một lỗi tại object cha**. Nếu validator tạo thêm `/shippingAddress/city` hoặc ném exception, nó đã vi phạm quy tắc dừng nhánh phụ thuộc.

### 13.4. Kiểm thử mã hóa path

```typescript
assert.equal(toJsonPointer([]), "");
assert.equal(toJsonPointer(["a/b"]), "/a~1b");
assert.equal(toJsonPointer(["a~b"]), "/a~0b");
assert.equal(toJsonPointer(["items", 0, "sku"]), "/items/0/sku");
```

Ngoài ví dụ cụ thể, có thể kiểm thử theo thuộc tính (*property-based testing*) đối với quy tắc encode/decode đường dẫn. Bảo đảm mỗi token được escape đúng, kể cả chuỗi rỗng, dấu `/~` và Unicode.

## 14. Những nhầm lẫn thường gặp

**“Chỉ cần thông báo lỗi dễ đọc là đủ.”** Thông báo hỗ trợ con người, nhưng ứng dụng muốn định vị, dịch và xử lý lỗi cần path/code ổn định.

**“Càng báo nhiều lỗi càng tốt.”** Không đúng nếu phần lớn lỗi là dây chuyền từ một object cha sai kiểu hoặc nếu phải tốn nguồn lực quá lớn để liệt kê tất cả. Nên gom các lỗi **độc lập và có ý nghĩa**.

**“Trường không xuất hiện trong danh sách lỗi chắc chắn hợp lệ.”** Không đúng khi validation dừng nhánh vì cha sai, khi hệ thống cắt bớt lỗi hoặc khi có kiểm tra phụ thuộc dữ kiện chưa thực hiện.

**“Có thể sửa lỗi bằng cách ép tất cả dữ liệu sang đúng kiểu.”** Ép kiểu ngầm có thể che lỗi đầu vào, làm mất số 0 ở đầu mã, biến chuỗi trống thành 0 hoặc diễn giải sai đơn vị. Chuẩn hóa phải có hợp đồng rõ ràng.

**“Một biểu thức chính quy đủ để kiểm tra email, ngày và mã quốc gia.”** Regex chỉ có thể xác nhận một phần hình thức. Còn cần kiểm tra tính hợp lệ ngữ nghĩa, miền giá trị hoặc xác minh với nguồn dữ kiện thích hợp.

**“JSON Pointer là đường dẫn tệp máy tính.”** Không. Nó là cách định vị một giá trị **bên trong tài liệu JSON**, với quy tắc escape riêng. Không dùng trực tiếp như đường dẫn filesystem.

**“Có TypeScript interface thì JSON đã hợp lệ.”** Không. Kiểu tĩnh không kiểm tra dữ liệu nhận từ mạng ở runtime.

**“Mọi lỗi từ database đều là lỗi trường input.”** Không. Lỗi kết nối, timeout và xung đột ghi đồng thời phải được xử lý theo đặc tính hạ tầng hoặc nghiệp vụ tương ứng.

**“Có nhiều lỗi thì cứ trả toàn bộ payload để debug.”** Không. Việc trả hoặc ghi lại dữ liệu nhạy cảm có thể gây rủi ro bảo mật và riêng tư.

## 15. Bài tập áp dụng

### Bài tập 1: Xác định đường dẫn

Cho dữ liệu:

```json
{
  "profile": {
    "contacts": [
      { "type": "email", "value": "a@example.com" },
      { "type": "phone", "value": "" }
    ]
  }
}
```

**Yêu cầu:** Viết đường dẫn mảng đoạn và JSON Pointer đến `value` của phần tử thứ hai.

**Gợi ý:** `["profile", "contacts", 1, "value"]` và `/profile/contacts/1/value`. Chỉ số array bắt đầu từ 0.

### Bài tập 2: Chọn điểm dừng một nhánh

Một yêu cầu gửi `shippingAddress: 123`, `customerEmail: "sai"` và `items: []`.

**Yêu cầu:** Xác định các lỗi nên trả cùng lúc và giải thích vì sao không kiểm tra `shippingAddress.city`.

**Gợi ý:** Có thể báo `/shippingAddress:invalid_type`, `/customerEmail:invalid_format`, `/items:too_few_items`. Không có object địa chỉ hợp lệ để duyệt các trường con.

### Bài tập 3: Viết validator cho ngày giao hàng

Yêu cầu gồm `startDate`, `endDate` theo định dạng ngày lịch `YYYY-MM-DD`. Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.

**Yêu cầu:** Xây quy trình kiểm tra ba tầng: hình thức, ngày hợp lệ thực tế, so sánh thứ tự. Khi `startDate` sai định dạng, không tạo lỗi thứ tự ngày.

**Gợi ý:** Hàm parse trả giá trị ngày đã xác thực hoặc issue; quy tắc thứ tự chỉ chạy khi cả hai ngày hợp lệ.

### Bài tập 4: Bảo vệ API trước danh sách khổng lồ

Một client gửi 500.000 dòng hàng, mỗi dòng có năm lỗi.

**Yêu cầu:** Thiết kế chính sách giới hạn input và output. Xác định cách thông báo client rằng danh sách lỗi không đầy đủ.

**Gợi ý:** Giới hạn kích thước body, số dòng tối đa, số issue trong phản hồi và `truncated: true` khi cắt danh sách. Với nhập liệu theo lô, cân nhắc streaming và lưu kết quả theo trang.

### Bài tập 5: Thiết kế lỗi liên trường

Biểu mẫu tạo hóa đơn có `invoiceRequested` và `taxCode`. Khi `invoiceRequested = true`, `taxCode` là bắt buộc. Khi `invoiceRequested = false`, có thể bỏ qua mã thuế tùy chính sách.

**Yêu cầu:** Phân biệt lỗi thiếu `taxCode` với lỗi `invoiceRequested` sai kiểu; đề xuất path để hiển thị lỗi có ích.

**Gợi ý:** Trước tiên kiểm tra `invoiceRequested` phải là boolean. Chỉ khi giá trị hợp lệ là `true` mới chạy quy tắc bắt buộc của `taxCode`. Nếu cần nhập mã, lỗi thường gắn tại `/taxCode`.

### Bài tập 6: Tách validation và nghiệp vụ

Một API đặt hàng cần kiểm tra `quantity > 0`, tồn tại `sku` trong cơ sở dữ liệu và còn đủ hàng.

**Yêu cầu:** Phân chia các bước thành validation thuần, I/O và kiểm tra nghiệp vụ cần giao dịch.

**Gợi ý:** Kiểu/số lượng thuộc validation đầu vào. Tra cứu SKU là I/O. Kiểm tra và trừ tồn kho phải được thực hiện với cơ chế kiểm soát đồng thời, không thể dựa duy nhất vào phép đọc “còn hàng” trước đó.

## 16. Checklist thiết kế hợp đồng lỗi

Khi xây một validator hoặc định dạng phản hồi API mới, có thể kiểm tra các câu hỏi sau:

- **Vị trí:** Mọi issue có path xác định? Có biểu diễn được root, object lồng, array và key động?
- **Ổn định:** Mã lỗi có được định nghĩa, có quy tắc mở rộng phiên bản và cách xử lý mã lạ?
- **Tính hữu ích:** Client có thể đưa lỗi tới đúng trường hoặc nhóm nhập liệu?
- **Tính đúng đắn:** Validator dừng ở nhánh có dữ liệu cha không hợp lệ và chỉ kiểm tra liên trường khi đủ thông tin?
- **Tính hoàn chỉnh:** Có gom các lỗi độc lập thay vì chỉ trả một lỗi tùy ý?
- **Giới hạn:** Có giới hạn độ sâu, độ dài, số phần tử và số issue, cùng cách báo phản hồi bị cắt?
- **An toàn:** Không rò rỉ dữ liệu nhạy cảm, stack trace hay thông tin nội bộ qua path/params/message?
- **Kiểm thử:** Có kiểm tra chính xác `path + code`, không chỉ số lượng lỗi và chuỗi thông báo?
- **Tách trách nhiệm:** Các quy tắc dữ liệu có thể được kiểm tra không I/O? Các ràng buộc phụ thuộc database có cơ chế nhất quán thích hợp?

Đây là danh sách đánh giá dành cho thiết kế, không phải danh sách điều kiện bắt buộc áp dụng nguyên xi cho mọi sản phẩm. Một API nhỏ có thể chọn hợp đồng đơn giản hơn, miễn các hành vi đối với dữ liệu sai được định nghĩa rõ.

## 17. Ghi nhớ

**Lỗi validation là dữ liệu có cấu trúc.** Đường dẫn cho biết **sai ở đâu**; mã lỗi cho biết **sai theo quy tắc nào**; tham số giúp hiển thị chi tiết mà không khiến ứng dụng phụ thuộc vào một câu thông báo cố định.

**Tập hợp lỗi có điều kiện.** Có thể báo nhiều lỗi độc lập trong một lượt kiểm tra, nhưng khi kiểu dữ liệu cha sai hoặc dữ kiện chưa có giá trị hợp lệ, các quy tắc phụ thuộc phải tạm dừng. Kết quả thành công chỉ nên mang **dữ liệu đã đáp ứng hợp đồng**, còn kết quả thất bại mang danh sách vấn đề cần xử lý.

Bằng cách giữ validator tách khỏi I/O và định nghĩa lỗi rõ ràng, hệ thống có thể dùng cùng quy tắc cho HTTP API, biểu mẫu, dữ liệu nhập theo lô và kiểm thử tự động. Cách tổ chức này phù hợp với mục tiêu của **DATA_ORIENTED_PROGRAMMING**: hợp đồng tường minh, xử lý dễ suy luận và dữ liệu được biểu diễn sao cho các thành phần có thể phối hợp an toàn.

