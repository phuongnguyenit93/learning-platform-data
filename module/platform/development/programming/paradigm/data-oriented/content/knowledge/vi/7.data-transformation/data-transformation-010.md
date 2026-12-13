# Bảo toàn định danh, ràng buộc và tính xác định qua từng bước

> **Chương:** Biến đổi dữ liệu  
> **Module:** DATA_ORIENTED_PROGRAMMING

Một chương trình thường nhận dữ liệu từ API, chuẩn hóa, lọc, sắp xếp, tính toán, gộp nhóm rồi lưu hoặc phát kết quả. Từng bước có thể trông đúng khi xét riêng; lỗi khó phát hiện lại xuất hiện **ở khoảng chuyển tiếp giữa các bước**: mã đơn hàng bị đổi nghĩa, các dòng bị gộp nhầm, quy tắc chỉ đúng trước phép biến đổi, hoặc cùng một đầu vào tạo hai đầu ra khác nhau.

Trong tư duy **Data-Oriented Programming (DOP)**, dữ liệu và hợp đồng được biểu diễn tường minh; phần xử lý được tách thành các phép biến đổi có đầu vào và đầu ra rõ ràng, hạn chế trạng thái dùng chung khó quan sát. Bài học này tập trung vào ba cam kết xuyên suốt một pipeline:

1. **Bảo toàn định danh:** nhận biết bản ghi nào vẫn là cùng thực thể, bản ghi nào là thực thể mới, và dữ liệu đầu ra có quan hệ nguồn gốc gì với đầu vào.
2. **Bảo toàn ràng buộc (invariants):** kết quả của mỗi bước thỏa điều kiện mà bước tiếp theo được phép tin cậy.
3. **Bảo đảm tính xác định (determinism):** cùng đầu vào, cùng chính sách và cùng ngữ cảnh đã khai báo dẫn đến cùng kết quả quan sát được.

Những cam kết này quan trọng với ứng dụng nghiệp vụ, ETL, xử lý sự kiện và tính toán theo lô. Khi dữ liệu được tổ chức dưới dạng SoA, ECS hoặc xử lý SIMD, ta vẫn phải giữ đúng định danh và hợp đồng; lợi ích hiệu năng không thay thế tính đúng đắn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **định danh thực thể**, **định danh của một phiên bản** và **giá trị nội dung** khi dữ liệu đi qua nhiều phép biến đổi.
- Đặt **điều kiện trước (preconditions)** và **điều kiện sau (postconditions)** tại ranh giới mỗi bước, phân biệt validation với lỗi nghiệp vụ và lỗi hạ tầng.
- Xây pipeline có kiểu dữ liệu riêng cho các giai đoạn: đầu vào chưa tin cậy → dữ liệu đã chuẩn hóa → dữ liệu đã tính toán → DTO đầu ra.
- Nhận diện nguồn làm mất tính xác định: đồng hồ, sinh mã ngẫu nhiên, dữ liệu ngoài thay đổi, thứ tự duyệt, so sánh không ổn định, số thực và xử lý song song.
- Viết ví dụ TypeScript bảo toàn khóa đơn hàng và dòng hàng, tính tiền chính xác bằng số nguyên và tạo kết quả theo thứ tự quy định.
- Kiểm thử các bất biến xuyên pipeline, kiểm thử tính lặp lại và sự ổn định của đầu ra khi thay đổi thứ tự dữ liệu không mang ý nghĩa nghiệp vụ.
- Giải thích vì sao hàm thuần và bất biến đầu vào **không tự bảo đảm** việc ghi database không xung đột hoặc xử lý sự kiện đúng một lần.

## 2. Ba câu hỏi phải trả lời sau mỗi phép biến đổi

Giả sử một hệ thống tiếp nhận yêu cầu mua hàng:

```json
{
  "tenantId": "SHOP-A",
  "orderId": "ORD-42",
  "currency": "VND",
  "lines": [
    {
      "lineId": "LINE-2",
      "sku": " book-1 ",
      "quantity": 2,
      "unitPriceMinor": "12500"
    },
    {
      "lineId": "LINE-1",
      "sku": "PEN-2",
      "quantity": 1,
      "unitPriceMinor": "10000"
    }
  ]
}
```

Pipeline cần kiểm tra và chuẩn hóa dữ liệu, tính tổng tiền, đưa kết quả về thứ tự ổn định rồi tạo DTO cho API.

Sau **mỗi bước**, hãy trả lời:

| Cam kết | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| Định danh | Đầu ra có còn mô tả cùng đơn hàng, cùng dòng hàng không? | `tenantId + orderId` và `lineId` có bị thay đổi hoặc trùng lặp không? |
| Ràng buộc | Dữ liệu sau bước này có đủ điều kiện cho bước sau không? | Số lượng là số nguyên dương? Đơn giá không âm? Tổng tiền đúng đơn vị? |
| Tính xác định | Nếu chạy lại cùng dữ liệu và cùng quy tắc, đầu ra có ổn định không? | Thứ tự dòng có được quy định? Tỷ giá và thời gian có bị đọc ngầm? |

Một phép biến đổi có thể hợp lệ ở một phương diện nhưng sai ở phương diện khác. Ví dụ sắp xếp các dòng theo mã sản phẩm không làm sai số tiền, nhưng nếu hệ thống dùng **vị trí phần tử mảng làm định danh**, các cập nhật về sau có thể tác động nhầm dòng.

## 3. Định danh là hợp đồng nghiệp vụ, không phải vị trí bộ nhớ

### 3.1. Phân biệt entity, snapshot và value

Trong ví dụ đơn hàng, định danh ổn định của một đơn có thể là bộ khóa:

```text
Order identity = (tenantId, orderId)

Order-line identity = (tenantId, orderId, lineId)

Order revision identity = (tenantId, orderId, version)
```

Nếu đơn từ `version = 4` đổi sang `version = 5`, nó vẫn là **cùng entity đơn hàng**, nhưng là **snapshot khác**. Nếu một người dùng khác tạo đơn có nội dung tương tự, đó là **entity khác** dù các giá trị như SKU, số lượng và tổng tiền trùng nhau.

Cần tránh ba nhầm lẫn:

- **Tham chiếu object** trong một tiến trình không phải ID bền vững khi truyền qua API hoặc lưu trữ.
- **Chỉ số mảng** có thể đổi sau khi lọc, sắp xếp hoặc nén dữ liệu; không nên dùng làm khóa nghiệp vụ nếu không có hợp đồng vòng đời đặc biệt.
- **Hash nội dung** thay đổi khi nội dung thay đổi và có khả năng va chạm; nó thường phù hợp kiểm tra nội dung hơn là nhận dạng một entity qua thời gian.

### 3.2. Phải quy định phạm vi duy nhất

Chỉ dùng `orderId = "ORD-42"` có thể sai trong hệ thống nhiều cửa hàng: hai tenant có thể cùng sinh mã `ORD-42`. Vì thế ta cần so **cả `tenantId` và `orderId`**, nếu hợp đồng định danh chỉ đảm bảo mã đơn duy nhất trong từng tenant.

```typescript
type OrderIdentity = Readonly<{
  tenantId: string;
  orderId: string;
}>;

function sameOrder(a: OrderIdentity, b: OrderIdentity): boolean {
  return a.tenantId === b.tenantId &&
         a.orderId === b.orderId;
}
```

Trong ví dụ tiếp theo, khóa `tenantId`, `orderId` và `lineId` **đã là mã canonical**, tức tuân theo định dạng thống nhất và phân biệt chữ hoa/chữ thường theo hợp đồng. Không tùy tiện tự động đổi chữ hoa hoặc bỏ khoảng trắng của ID: làm vậy có thể gộp nhầm hai thực thể vốn khác nhau.

### 3.3. Bảo toàn định danh không đồng nghĩa với bảo toàn mọi trường

Khi tính tiền, ta bổ sung `lineTotalMinor` vào dòng hàng. Khi chuẩn hóa SKU, chuỗi `" book-1 "` có thể thành `"BOOK-1"` nếu hợp đồng SKU cho phép. Khi sắp xếp lại các dòng, vị trí mỗi dòng thay đổi.

Các phép biến đổi đó có thể **bảo toàn định danh** vì bộ khóa `tenantId + orderId + lineId` vẫn giữ nguyên. Nhưng nếu một phép biến đổi sửa `lineId` hoặc bỏ mất một dòng không có quy tắc rõ ràng, ta đã vi phạm cam kết.

## 4. Ba loại phép biến đổi và quy tắc định danh khác nhau

Không phải phép biến đổi nào cũng có nghĩa “giữ nguyên từng bản ghi”.

| Loại | Ví dụ | Nghĩa vụ về định danh |
| --- | --- | --- |
| **Một–một (1→1)** | Chuẩn hóa SKU, tính tổng dòng | Bảo toàn ID nguồn nếu vẫn là cùng entity |
| **Lọc (N→M)** | Loại các dòng không thuộc báo cáo | Ghi rõ tiêu chí loại bỏ; các ID còn lại không bị đổi |
| **Gộp (N→1)** | Tổng hợp doanh thu theo ngày và SKU | Tạo **định danh của kết quả tổng hợp**, không dùng bừa ID của một dòng nguồn |
| **Tách (1→N)** | Tách một đơn thành nhiều kiện | Mỗi thực thể con có ID mới; giữ mối liên hệ tới đơn nguồn |
| **Join** | Ghép đơn với catalog giá | Quy định khóa join và lực lượng quan hệ; tránh nhân bản bản ghi không mong muốn |
| **Di trú schema** | V1 → V2 | Giữ ID entity theo hợp đồng; nếu thay ID phải có bảng ánh xạ nguồn–đích |

### 4.1. Gộp dữ liệu làm thay đổi cấp định danh

Giả sử ba sự kiện bán hàng được gộp thành doanh thu của một ngày:

```text
Nguồn:
  (eventId=E-1, ngày=2026-12-01, sku=BOOK-1, tiền=100)
  (eventId=E-2, ngày=2026-12-01, sku=BOOK-1, tiền=200)
  (eventId=E-3, ngày=2026-12-01, sku=PEN-2,  tiền=50)

Đầu ra:
  (ngày=2026-12-01, sku=BOOK-1, tổng=300)
  (ngày=2026-12-01, sku=PEN-2,  tổng=50)
```

Không được gọi dòng doanh thu 300 là sự kiện `E-1`. Nó là **một bản ghi tổng hợp mới**, có thể được định danh bằng `(tenantId, reportDate, sku, reportPolicyVersion)`. Các sự kiện nguồn `E-1` và `E-2` có thể được ghi lại trong **lineage** hoặc một bảng truy vết.

Nếu gộp dữ liệu theo nhiều phiên bản quy tắc, phải đưa phiên bản chính sách vào định danh hoặc metadata của kết quả tùy hợp đồng. Bằng không, hai báo cáo tính theo chính sách khác nhau có thể bị xem như cùng kết quả.

### 4.2. Lưu quan hệ nguồn gốc (*data lineage*)

Với pipeline dài, nên có cách trả lời:

- Bản ghi đầu ra được tạo từ bản ghi nguồn nào?
- Bước hoặc phiên bản chính sách nào tạo ra nó?
- Một bản ghi có bị loại hay được gộp vào bản ghi nào?
- Có thể tái hiện đầu ra khi cung cấp lại dữ liệu và chính sách đã dùng không?

Không nhất thiết lưu toàn bộ chuỗi biến đổi cho mọi ứng dụng. Nhưng với tài chính, kiểm toán, batch import hoặc hệ thống có nhiều bước đối soát, **lineage theo ID và phiên bản** giúp truy tìm sai khác hiệu quả hơn chỉ lưu một câu log.

## 5. Ràng buộc dữ liệu: precondition, invariant và postcondition

### 5.1. Phân biệt ba khái niệm

**Precondition (điều kiện trước)** là điều đầu vào phải thỏa để một phép biến đổi được phép thực hiện. Ví dụ `quantity` phải là số nguyên dương.

**Invariant (bất biến cần duy trì)** là điều luôn phải đúng đối với một trạng thái hợp lệ trong phạm vi thiết kế. Ví dụ mọi dòng hàng phải có `lineId` duy nhất trong một đơn.

**Postcondition (điều kiện sau)** là điều hàm cam kết về kết quả. Ví dụ `totalMinor` của đơn phải bằng tổng `lineTotalMinor` của tất cả dòng.

```text
Dữ liệu từ biên (unknown)
  └─ [Precondition: object đúng schema, ID đúng phạm vi]
     ↓ validate + normalize
Dữ liệu chuẩn (Order)
  └─ [Invariant: lineId duy nhất, quantity > 0, đơn giá hợp lệ]
     ↓ calculate
Dữ liệu tính giá (PricedOrder)
  └─ [Postcondition: lineTotal = quantity × price,
                      total = tổng các dòng,
                      khóa định danh được bảo toàn]
     ↓ serialize
DTO đầu ra
  └─ [Postcondition: tiền là chuỗi thập phân chính xác,
                      thứ tự dòng ổn định,
                      không có bigint trong JSON]
```

### 5.2. Một pipeline an toàn phải có các “cửa” rõ ràng

```mermaid
flowchart TD
    A["JSON / dữ liệu chưa tin cậy"] --> B["Parse + kiểm tra hợp đồng"]
    B --> C{"Dữ liệu hợp lệ?"}
    C -->|Không| X["Kết quả lỗi có path/code"]
    C -->|Có| D["Order chuẩn hóa, ID đã xác minh"]
    D --> E["Tính giá thuần, không I/O"]
    E --> F["PricedOrder + các bất biến tính toán"]
    F --> G["Chuyển đổi sang DTO chuẩn"]
    G --> H["Lưu hoặc trả qua API"]
```

Điều quan trọng: **khi một bước trả lỗi, các bước sau không được tự ý giả định dữ liệu đầu vào đã hợp lệ**. Ví dụ hàm tính giá không nên chạy với một dòng có `quantity = "2"` chỉ vì toán tử trong JavaScript có thể ép chuỗi thành số.

### 5.3. Ràng buộc có thể thay đổi giữa các bước

Một phép tính có thể tạo số vượt phạm vi biểu diễn của kiểu dùng ở đầu ra. Một phép gộp có thể làm tổng tiền lớn hơn giới hạn giao dịch cho phép. Một phép chuẩn hóa có thể làm hai mã trước đó khác nhau trở thành trùng nhau.

Vì vậy không thể chỉ validate ở đầu rồi mặc định mọi ràng buộc tiếp tục đúng. Mỗi phép biến đổi phải xác định **bất biến nó bảo toàn**, **bất biến mới nó tạo ra** và **điều kiện cần kiểm tra lại**.

## 6. Thiết kế kiểu riêng cho từng giai đoạn

Thay vì dùng một object có hàng chục trường tùy chọn xuyên hệ thống, ta có thể định nghĩa các kiểu phù hợp với trạng thái dữ liệu tại mỗi bước:

```typescript
type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceMinor: bigint;
}>;

type Order = Readonly<{
  tenantId: string;
  orderId: string;
  currency: "VND";
  lines: readonly OrderLine[];
}>;

type PricedLine = Readonly<OrderLine & {
  lineTotalMinor: bigint;
}>;

type PricedOrder = Readonly<{
  tenantId: string;
  orderId: string;
  currency: "VND";
  lines: readonly PricedLine[];
  totalMinor: bigint;
}>;

type Issue = Readonly<{
  path: readonly (string | number)[];
  code:
    | "required"
    | "invalid_type"
    | "invalid_format"
    | "out_of_range"
    | "duplicate";
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;
```

Các kiểu trên minh họa một hợp đồng **chỉ đọc tại thời điểm kiểm tra TypeScript**. `Readonly` không làm object bất biến ở runtime và kiểu TypeScript không xác thực JSON nhận từ mạng. Vì vậy phần đầu pipeline **phải nhận `unknown` và thực hiện validation thực sự**.

Trong ví dụ, trường `unitPriceMinor` là số nguyên đơn vị tiền nhỏ nhất theo hợp đồng. Chỉ có `currency: "VND"` để giữ phép tính trong một loại tiền tệ, tránh cộng các giá trị khác đơn vị.

## 7. Bước 1: kiểm tra, chuẩn hóa, không sửa định danh

Chúng ta định nghĩa chính sách đầu vào cụ thể:

- `tenantId`, `orderId` và `lineId` phải là mã canonical gồm chữ hoa ASCII, số, dấu gạch ngang hoặc gạch dưới, từ 1 đến 32 ký tự. Nếu sai, **báo lỗi**, không âm thầm sửa mã.
- `sku` được phép có khoảng trắng đầu/cuối và chữ thường; sau chuẩn hóa sẽ thành chữ hoa ASCII. **Chính sách này chỉ hợp lệ nếu miền nghiệp vụ coi SKU không phân biệt chữ hoa/thường**.
- `quantity` là số nguyên an toàn từ 1 đến 1.000.
- `unitPriceMinor` được truyền dưới dạng chuỗi số nguyên thập phân không âm, tối đa 18 chữ số, không có dấu hay số 0 đầu (ngoại trừ chính giá trị `"0"`).
- `lines` phải có 1 đến 100 phần tử, với `lineId` duy nhất trong đơn.

### 7.1. Bộ đọc giá trị đơn giản

Các đoạn TypeScript từ phần này đến phần 10 được xem là nằm trong **cùng một module**, dùng chung các kiểu đã khai báo.

```typescript
type FieldPath = readonly (string | number)[];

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
  issues: Issue[],
  path: FieldPath,
  code: Issue["code"]
): void {
  issues.push({ path: [...path], code });
}

const ID_FORMAT = /^[A-Z0-9_-]{1,32}$/;
const SKU_FORMAT = /^[A-Z0-9_-]{1,40}$/;
const MONEY_FORMAT = /^(0|[1-9][0-9]{0,17})$/;

function readIdentity(
  value: unknown,
  path: FieldPath,
  issues: Issue[]
): string | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }
  if (typeof value !== "string") {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }
  if (!ID_FORMAT.test(value)) {
    addIssue(issues, path, "invalid_format");
    return undefined;
  }
  return value; // Không tự sửa định danh.
}

function readSku(
  value: unknown,
  path: FieldPath,
  issues: Issue[]
): string | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }
  if (typeof value !== "string") {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }
  const sku = value.trim().toUpperCase();
  if (!SKU_FORMAT.test(sku)) {
    addIssue(issues, path, "invalid_format");
    return undefined;
  }
  return sku; // Chính sách SKU cố ý chuẩn hóa.
}

function readQuantity(
  value: unknown,
  path: FieldPath,
  issues: Issue[]
): number | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }
  if (!Number.isSafeInteger(value)) {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }
  const quantity = value as number;
  if (quantity < 1 || quantity > 1000) {
    addIssue(issues, path, "out_of_range");
    return undefined;
  }
  return quantity;
}

function readPriceMinor(
  value: unknown,
  path: FieldPath,
  issues: Issue[]
): bigint | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }
  if (typeof value !== "string") {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }
  if (!MONEY_FORMAT.test(value)) {
    addIssue(issues, path, "invalid_format");
    return undefined;
  }
  return BigInt(value);
}
```

Mã đọc giá **không chuyển qua `Number`**, nên không mất độ chính xác khi giá trị lớn. Giới hạn 18 chữ số là một **quy tắc minh họa** và cần điều chỉnh theo nghiệp vụ, kho dữ liệu, giới hạn giao dịch và khả năng lưu trữ.

`Number.isSafeInteger(value)` chỉ chấp nhận giá trị số nguyên an toàn; biểu thức cũng trả `false` cho chuỗi, `NaN`, `Infinity` hoặc `null`. Trong ứng dụng, có thể chọn mã lỗi riêng cho “không phải số nguyên” và “sai kiểu”; ví dụ gom những tình huống đó vào `invalid_type` cho ngắn gọn.

### 7.2. Validator tổng hợp và kiểm tra trùng khóa

```typescript
function validateOrder(input: unknown): Result<Order> {
  const issues: Issue[] = [];

  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{ path: [], code: "invalid_type" }],
    };
  }

  const tenantId = readIdentity(
    input.tenantId, ["tenantId"], issues
  );
  const orderId = readIdentity(
    input.orderId, ["orderId"], issues
  );

  const currency = input.currency;
  if (currency === undefined) {
    addIssue(issues, ["currency"], "required");
  } else if (currency !== "VND") {
    addIssue(issues, ["currency"], "invalid_format");
  }

  const lines: OrderLine[] = [];
  const seenLineIds = new Set<string>();
  const rawLines = input.lines;

  if (rawLines === undefined) {
    addIssue(issues, ["lines"], "required");
  } else if (!Array.isArray(rawLines)) {
    addIssue(issues, ["lines"], "invalid_type");
  } else if (rawLines.length < 1 || rawLines.length > 100) {
    addIssue(issues, ["lines"], "out_of_range");
  } else {
    for (let i = 0; i < rawLines.length; i++) {
      const rawLine: unknown = rawLines[i];
      const path: FieldPath = ["lines", i];

      if (!isRecord(rawLine)) {
        addIssue(issues, path, "invalid_type");
        continue;
      }

      const lineId = readIdentity(
        rawLine.lineId, [...path, "lineId"], issues
      );
      const sku = readSku(
        rawLine.sku, [...path, "sku"], issues
      );
      const quantity = readQuantity(
        rawLine.quantity, [...path, "quantity"], issues
      );
      const unitPriceMinor = readPriceMinor(
        rawLine.unitPriceMinor, [...path, "unitPriceMinor"], issues
      );

      if (lineId !== undefined) {
        if (seenLineIds.has(lineId)) {
          addIssue(issues, [...path, "lineId"], "duplicate");
        }
        seenLineIds.add(lineId);
      }

      if (
        lineId !== undefined &&
        sku !== undefined &&
        quantity !== undefined &&
        unitPriceMinor !== undefined
      ) {
        lines.push({
          lineId, sku, quantity, unitPriceMinor,
        });
      }
    }
  }

  if (
    issues.length > 0 ||
    tenantId === undefined ||
    orderId === undefined ||
    currency !== "VND"
  ) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: {
      tenantId,
      orderId,
      currency: "VND",
      lines,
    },
  };
}
```

Bước này **tập hợp được nhiều lỗi độc lập**: một dòng có giá không hợp lệ không khiến các dòng khác bỏ qua kiểm tra. Nhưng nếu `lines` không phải mảng, ta ghi một lỗi tại `["lines"]` và không cố truy cập các phần tử con.

Nếu chuẩn hóa SKU khiến hai chuỗi khác nhau thành cùng SKU, hành vi có hợp lệ không phụ thuộc vào nghiệp vụ: hai dòng cùng SKU **có thể vẫn là hai dòng hợp lệ** vì `lineId` khác nhau. Ví dụ chỉ cấm trùng `lineId`; không tự gộp các dòng chung SKU, bởi việc gộp có thể mất thông tin giảm giá, thuế hay nguồn gốc dòng.

### 7.3. Phân biệt việc chuẩn hóa với tự sửa dữ liệu sai

Với chính sách ví dụ, `" book-1 "` trở thành `"BOOK-1"` vì SKU được định nghĩa không phân biệt chữ hoa/thường và bỏ khoảng trắng ngoài. Nhưng `"ord-42"` ở trường `orderId` phải bị từ chối nếu ID chỉ chấp nhận chuỗi canonical.

Điều này không mâu thuẫn: **mỗi loại dữ liệu có hợp đồng riêng**. Việc chuẩn hóa một thuộc tính mô tả không cấp quyền đổi khóa định danh tùy tiện.

Một tiêu chí hữu ích của chuẩn hóa là tính **lũy đẳng (idempotence)**: chuẩn hóa lại giá trị đã chuẩn phải giữ nguyên kết quả, ví dụ `normalizeSku(normalizeSku(x)) === normalizeSku(x)` với đầu vào hợp lệ. Tuy nhiên, lũy đẳng không chứng minh quy tắc chuẩn hóa phù hợp với mọi hệ thống; việc bỏ dấu tiếng Việt hoặc thay đổi cách viết ID có thể làm mất phân biệt quan trọng.

## 8. Bước 2: tính toán bảo toàn ID và các bất biến số học

Sau khi `validateOrder` thành công, hàm tính giá có thể tin rằng:

- `tenantId`, `orderId` và các `lineId` hợp lệ theo định dạng đã chọn.
- Mỗi `lineId` là duy nhất trong đơn.
- Mỗi `quantity` là số nguyên dương trong phạm vi.
- `unitPriceMinor` là `bigint` không âm.
- Mọi dòng cùng một đơn vị tiền tệ `VND`.

Ta viết hàm tính toán **không sửa đầu vào** và không gọi I/O:

```typescript
function priceOrder(order: Order): PricedOrder {
  const pricedLines: PricedLine[] = order.lines.map(
    (line): PricedLine => ({
      ...line,
      lineTotalMinor:
        line.unitPriceMinor * BigInt(line.quantity),
    })
  );

  // Sắp xếp bản sao mới theo ID canonical.
  pricedLines.sort((a, b) => {
    if (a.lineId < b.lineId) return -1;
    if (a.lineId > b.lineId) return 1;
    return 0;
  });

  const totalMinor = pricedLines.reduce(
    (sum, line) => sum + line.lineTotalMinor,
    0n
  );

  return {
    tenantId: order.tenantId,
    orderId: order.orderId,
    currency: order.currency,
    lines: pricedLines,
    totalMinor,
  };
}
```

Vì phép `sort` chỉ tác động vào **mảng `pricedLines` vừa được tạo**, mảng `order.lines` của đầu vào không bị đổi thứ tự. Hàm bảo toàn `tenantId`, `orderId`, `lineId` và dữ liệu giá của từng dòng.

Một hậu điều kiện quan trọng:

\[
\mathrm{lineTotalMinor}_i
= \mathrm{unitPriceMinor}_i \times \mathrm{quantity}_i
\]

và

\[
\mathrm{totalMinor}
= \sum_{i=1}^{n}\mathrm{lineTotalMinor}_i
\]

Phép nhân/cộng `bigint` bảo toàn chính xác số nguyên trong phạm vi bộ nhớ của runtime; tuy nhiên, **hệ thống nghiệp vụ vẫn cần giới hạn tổng tiền** theo database, API, quy tắc kế toán và loại tiền sử dụng. Không nên hiểu “`bigint` không tràn như `number`” là “mọi tổng tiền đều được phép”.

### 8.1. Tính xác định của thứ tự

Ở ví dụ này, mỗi `lineId` là duy nhất, nên thứ tự tăng dần theo phép so chuỗi canonical tạo một thứ tự toàn phần trên các dòng. Không phụ thuộc vào thứ tự dòng người dùng gửi.

Ta **không dùng `localeCompare`** cho khóa kỹ thuật vì kết quả so sánh ngôn ngữ tự nhiên có thể phụ thuộc locale/cấu hình. So thứ tự chuỗi bằng `<`/`>` trong JavaScript cho ra quy tắc thứ tự UTF-16 xác định đối với các ID ASCII đã giới hạn của ví dụ. Nếu nghiệp vụ đòi hỏi thứ tự hiển thị do người dùng nhập, **không được tự sắp xếp lại** như trên: tính xác định phải tuân theo hợp đồng về ý nghĩa của thứ tự.

## 9. Bước 3: tuần tự hóa có quy tắc, không làm mất độ chính xác

`JSON.stringify` thông thường không tuần tự hóa trực tiếp giá trị `bigint`. Vì vậy cần **DTO xuất ra** với kiểu phù hợp:

```typescript
type PricedOrderDto = Readonly<{
  tenantId: string;
  orderId: string;
  currency: "VND";
  lines: readonly Readonly<{
    lineId: string;
    sku: string;
    quantity: number;
    unitPriceMinor: string;
    lineTotalMinor: string;
  }>[];
  totalMinor: string;
}>;

function toPricedOrderDto(
  order: PricedOrder
): PricedOrderDto {
  return {
    tenantId: order.tenantId,
    orderId: order.orderId,
    currency: order.currency,
    lines: order.lines.map((line) => ({
      lineId: line.lineId,
      sku: line.sku,
      quantity: line.quantity,
      unitPriceMinor: line.unitPriceMinor.toString(10),
      lineTotalMinor: line.lineTotalMinor.toString(10),
    })),
    totalMinor: order.totalMinor.toString(10),
  };
}
```

`bigint` trở thành **chuỗi thập phân**, giữ độ chính xác và tránh việc một client JSON chuyển số lớn thành số thực không chính xác.

Mã này ổn định theo thứ tự các thuộc tính được viết ra và theo thứ tự dòng mà `priceOrder` đã quy định. Tuy nhiên, nếu cần **canonical JSON chính thức** để ký số, tạo content hash hoặc so sánh byte giữa nhiều ngôn ngữ, phải chọn một tiêu chuẩn canonicalization có quy tắc đầy đủ cho tên trường, mã hóa Unicode, giá trị số, thứ tự thuộc tính và serialization. Việc viết DTO bằng một object có thứ tự thuộc tính cố định chỉ là **quy tắc ổn định cục bộ cho ví dụ**, chưa phải tiêu chuẩn canonical hóa liên hệ thống.

## 10. Chạy toàn bộ pipeline và kiểm tra kết quả

```typescript
const raw: unknown = {
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  currency: "VND",
  lines: [
    {
      lineId: "LINE-2",
      sku: " book-1 ",
      quantity: 2,
      unitPriceMinor: "12500",
    },
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      quantity: 1,
      unitPriceMinor: "10000",
    },
  ],
};

const validated = validateOrder(raw);

if (!validated.ok) {
  console.log(validated.issues);
} else {
  const priced = priceOrder(validated.value);
  const dto = toPricedOrderDto(priced);

  console.log(dto.totalMinor);             // "35000"
  console.log(dto.lines[0].lineId);        // "LINE-1"
  console.log(dto.lines[1].lineId);        // "LINE-2"
  console.log(dto.lines[1].sku);           // "BOOK-1"
  console.log(dto.lines[1].lineTotalMinor); // "25000"
}
```

**Quan sát kết quả:**

- Đơn giữ nguyên `tenantId = "SHOP-A"` và `orderId = "ORD-42"`.
- Hai dòng giữ nguyên `lineId`, dù vị trí trong danh sách được sắp xếp lại.
- SKU ở dòng `LINE-2` được chuẩn hóa từ `" book-1 "` thành `"BOOK-1"` theo chính sách đã chọn.
- Dòng `LINE-2` có tổng tiền `2 × 12.500 = 25.000`; dòng `LINE-1` là `10.000`; tổng là `35.000`.
- DTO xuất ra toàn bộ giá trị tiền dưới dạng chuỗi thập phân, giữ chính xác số học.

### 10.1. Minh họa các hợp đồng sau mỗi bước

| Bước | Đầu vào | Đầu ra hợp lệ | Điều được phép tin cậy |
| --- | --- | --- | --- |
| `validateOrder` | `unknown` | `Result<Order>` | Khóa đúng định dạng, dòng duy nhất, giá/số lượng hợp lệ |
| `priceOrder` | `Order` đã hợp lệ | `PricedOrder` | ID được bảo toàn, tổng dòng/tổng đơn chính xác, dòng theo thứ tự canonical |
| `toPricedOrderDto` | `PricedOrder` | `PricedOrderDto` | Chuỗi tiền thập phân không mất độ chính xác, giữ khóa và thứ tự |
| Adapter HTTP | `PricedOrderDto` | Byte JSON | Phụ thuộc chính sách mã hóa, mã trạng thái và giao thức trả dữ liệu |

Trong mã thực, nên đặt các hàm và kiểu ở module sao cho nơi khác không thể tùy ý tạo `Order` “đã hợp lệ” bằng ép kiểu rồi bỏ qua validator. TypeScript không có bảo đảm runtime tuyệt đối, vì thế các thành phần công khai vẫn cần kiểm soát nguồn dữ liệu.

## 11. Tính xác định: cùng dữ liệu đầu vào nghĩa là gì?

Một hàm được gọi là **xác định (deterministic)** khi trong điều kiện đã định nghĩa, cùng đầu vào dẫn đến cùng đầu ra có thể quan sát.

Điều này cần một định nghĩa chính xác về “đầu vào”. Xét hàm:

```typescript
function priceWithCurrentRate(amount: number): number {
  const rate = globalRateTable.USD_TO_VND;
  return amount * rate;
}
```

Hàm nhận `amount` giống nhau nhưng bảng tỷ giá bên ngoài có thể thay đổi. Đầu ra phụ thuộc vào trạng thái **không được biểu diễn trong tham số**.

Một thiết kế dễ tái hiện hơn:

```typescript
type ConversionPolicy = Readonly<{
  numerator: bigint;
  denominator: bigint;
  policyId: string;
}>;

function convertMinorUnits(
  amountMinor: bigint,
  policy: ConversionPolicy
): bigint {
  if (
    policy.numerator < 0n ||
    policy.denominator <= 0n
  ) {
    throw new Error("Chính sách quy đổi không hợp lệ");
  }

  // Minh họa quy tắc làm tròn xuống số nguyên không âm.
  return amountMinor * policy.numerator /
         policy.denominator;
}
```

Hàm trên là một ví dụ về việc đưa **dữ kiện quyết định** vào tham số. Với nghiệp vụ ngoại hối thực tế, còn phải xác định đơn vị của `amountMinor`, thời điểm chốt tỷ giá, số chữ số của từng loại tiền và **quy tắc làm tròn đúng**; không dùng phép chia nguyên này cho tài chính nếu hợp đồng không cho phép.

### 11.1. Nguồn gây mất tính xác định

| Nguồn | Ví dụ | Cách đưa vào hợp đồng |
| --- | --- | --- |
| Đồng hồ | `Date.now()` để quyết định hết hạn | Truyền `now` hoặc thời điểm sự kiện đã chọn |
| Sinh ID/ngẫu nhiên | `Math.random()`, ID mới | Cung cấp ID từ ranh giới hoặc bộ sinh có trạng thái được quản lý |
| Dữ liệu tra cứu | Tỷ giá, bảng giá, cấu hình | Truyền snapshot hoặc `policyVersion`/dữ kiện đã cố định |
| Thứ tự đầu vào | Mảng từ nguồn không đảm bảo thứ tự | Sắp xếp theo khóa ổn định **nếu thứ tự không mang nghĩa nghiệp vụ** |
| Duyệt cấu trúc | `Map`/`Set` có thứ tự chèn khác nhau | Quy định khóa xuất ra và thao tác trên tập có sắp xếp |
| Số thực | Thứ tự cộng khác nhau | Dùng số nguyên chính xác khi phù hợp; quy định cách cộng/làm tròn |
| Đồng thời | Nhiều worker phát kết quả theo thời điểm hoàn tất | Gắn chỉ số/ID và khôi phục thứ tự đầu ra nếu cần |
| Phiên bản phần mềm | Chính sách tính thuế thay đổi | Lưu phiên bản thuật toán, schema và dữ kiện tham chiếu |

### 11.2. Tính xác định không đồng nghĩa với đúng nghiệp vụ

Hàm luôn trả số 0 là xác định nhưng có thể sai hoàn toàn. Một hàm chuyển đổi “ổn định” nhưng làm mất `orderId` cũng sai. **Determinism là một thuộc tính cần kiểm tra bên cạnh ràng buộc và định danh**, không thay thế chúng.

## 12. Thứ tự, khử trùng lặp và các thao tác làm biến đổi tập dữ liệu

### 12.1. Lọc và sắp xếp phải giữ khóa, không dùng index làm ID

Giả sử danh sách dòng có thứ tự ban đầu:

```text
index 0 → LINE-2
index 1 → LINE-1
```

Sau khi sắp xếp tăng dần:

```text
index 0 → LINE-1
index 1 → LINE-2
```

Nếu một sự kiện chỉ lưu `index = 0` để chỉ dòng cần thay đổi, nó sẽ cập nhật nhầm dòng sau khi sắp xếp. Bởi vậy, **index là vị trí trong biểu diễn hiện tại**, còn `lineId` mới là định danh ổn định trong phạm vi đơn.

Nguyên tắc này cũng áp dụng cho ECS hoặc SoA: vị trí của component trong mảng có thể đổi sau khi nén hoặc phân nhóm; handle và ID phải tuân theo quy tắc vòng đời riêng.

### 12.2. Khử trùng lặp cần chọn đúng quan hệ tương đương

Ví dụ nhận ba sự kiện:

```text
(E-1, order=O-1, paid=100)
(E-1, order=O-1, paid=100) ← có thể là event được gửi lại
(E-2, order=O-1, paid=100) ← có thể là một event khác thực sự
```

Không được coi mọi event có cùng số tiền là trùng. Khóa khử trùng lặp thường là **định danh sự kiện theo phạm vi**, ví dụ `(tenantId, eventId)`; đồng thời cần kiểm tra trường hợp **cùng ID nhưng payload mâu thuẫn**.

Một bước xử lý trong bộ nhớ có thể phát hiện trùng ID, nhưng **chưa bảo đảm idempotency khi có hai worker đọc/ghi đồng thời**. Kho dữ liệu cần ràng buộc duy nhất hoặc transaction/ghi có điều kiện; hiệu ứng ngoài như chuyển tiền còn cần khóa idempotency ở đúng hệ thống thực thi.

### 12.3. Thứ tự không được mặc nhiên bỏ qua

Với đơn hàng có dòng khuyến mại áp dụng theo thứ tự nhập hoặc chuỗi giao dịch có quan hệ trước–sau, sắp xếp lại có thể thay đổi ý nghĩa. Khi đó, tính xác định đòi hỏi **bảo toàn thứ tự nguồn và chứng minh nguồn có thứ tự đáng tin cậy**, hoặc đưa số thứ tự nghiệp vụ vào hợp đồng.

Chỉ chuẩn hóa thứ tự khi nghiệp vụ xác nhận thứ tự không mang ý nghĩa, như trong ví dụ tổng tiền đơn hàng bằng phép cộng số nguyên theo các dòng độc lập.

## 13. Tính xác định khi xử lý theo lô và song song

### 13.1. Cộng số thực phụ thuộc thứ tự

Số thực nhị phân không biểu diễn chính xác mọi số thập phân. Phép cộng số thực có sai số làm tròn và **không đảm bảo tính kết hợp như số học thực**:

```javascript
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0
```

Nếu một hệ thống tổng hợp dữ liệu bằng nhiều worker, việc chia lô và gộp kết quả theo thứ tự khác có thể dẫn đến khác biệt nhỏ về số thực. Với tiền trong ví dụ, `bigint` tránh loại sai số này cho các phép cộng/nhân số nguyên; với mô phỏng hoặc số đo thực, có thể cân nhắc chiến lược cộng ổn định, giảm sai số, quy tắc thứ tự cố định hoặc sai số được chấp nhận theo hợp đồng.

Không nên yêu cầu **bit-for-bit giống hệt** trên mọi CPU/runtime nếu thuật toán và thư viện số không đưa ra bảo đảm đó. Cần mô tả chính xác mức xác định mong muốn: cùng thứ tự trong cùng runtime, cùng giá trị số học trong sai số, hay cùng byte sau serialization.

### 13.2. Kết quả song song về theo thứ tự hoàn tất

```typescript
async function fetchInParallel(ids: readonly string[]) {
  return Promise.all(ids.map(async (id) => {
    const value = await fetchOne(id);
    return { id, value };
  }));
}
```

`Promise.all` trả mảng kết quả theo thứ tự **vị trí các Promise đầu vào**, không phải thứ tự chúng hoàn tất. Nhưng một chương trình dùng `push` vào mảng chung từ callback khi hoàn tất có thể có thứ tự phụ thuộc lịch chạy.

Nếu đầu ra cần ổn định, nên **gắn ID hoặc chỉ số đầu vào** và sắp xếp/ghép kết quả theo quy tắc đã chọn. Việc ghép kết quả đúng thứ tự **không tự giải quyết** tình trạng các worker cùng sửa trạng thái chia sẻ hoặc nguồn API trả dữ liệu khác nhau ở các thời điểm khác nhau.

### 13.3. Ghép lô theo khóa thay vì vị trí

Với hệ thống phân tích, mỗi lô có thể mang các bản ghi có thứ tự khác nhau. Khi tổng hợp theo SKU, nên dùng khóa nhóm rõ ràng rồi sắp xếp khóa trước khi xuất:

```typescript
type Sale = Readonly<{
  sku: string;
  amountMinor: bigint;
}>;

function totalsBySku(
  sales: readonly Sale[]
): readonly Readonly<{
  sku: string;
  totalMinor: bigint;
}>[] {
  const totals = new Map<string, bigint>();

  for (const sale of sales) {
    totals.set(
      sale.sku,
      (totals.get(sale.sku) ?? 0n) + sale.amountMinor
    );
  }

  return Array.from(totals, ([sku, totalMinor]) => ({
    sku, totalMinor,
  })).sort((a, b) =>
    a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0
  );
}
```

Hàm giả định `sales` đã được kiểm tra: mã SKU canonical, cùng đơn vị tiền tệ và không có event trùng làm tăng tổng sai. Nếu cần khử trùng lặp, bước đó phải có **định danh sự kiện** và chính sách xử lý lặp trước khi gộp. Việc kết quả được sắp xếp ổn định chỉ làm ổn định thứ tự xuất; nó **không chữa** dữ liệu nguồn bị đếm hai lần.

## 14. Kiểm thử định danh và ràng buộc xuyên giai đoạn

Kiểm thử từng hàm là cần thiết, nhưng các sai sót nghiêm trọng có thể xuất hiện khi **ghép nhiều hàm đúng riêng lẻ**. Vì thế nên kiểm tra cả quan hệ giữa đầu vào và đầu ra.

### 14.1. Kiểm thử định danh và tổng tiền

```typescript
import { strict as assert } from "node:assert";

const rawInput: unknown = {
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  currency: "VND",
  lines: [
    {
      lineId: "LINE-2",
      sku: " book-1 ",
      quantity: 2,
      unitPriceMinor: "12500",
    },
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      quantity: 1,
      unitPriceMinor: "10000",
    },
  ],
};

const validated = validateOrder(rawInput);
assert.equal(validated.ok, true);

if (validated.ok) {
  const source = validated.value;
  const priced = priceOrder(source);

  assert.equal(priced.tenantId, source.tenantId);
  assert.equal(priced.orderId, source.orderId);

  const sourceIds = source.lines
    .map((line) => line.lineId).sort();
  const pricedIds = priced.lines
    .map((line) => line.lineId).sort();

  assert.deepEqual(sourceIds, pricedIds);
  assert.equal(priced.totalMinor, 35000n);

  for (const line of priced.lines) {
    assert.equal(
      line.lineTotalMinor,
      line.unitPriceMinor * BigInt(line.quantity)
    );
  }

  assert.equal(
    priced.lines.reduce(
      (sum, line) => sum + line.lineTotalMinor, 0n
    ),
    priced.totalMinor
  );
}
```

Bài kiểm thử này xác nhận cả **bảo toàn tập định danh dòng** và **ràng buộc số học**, thay vì chỉ kiểm tra tổng giá trị cuối.

### 14.2. Kiểm thử với thứ tự đầu vào khác

```typescript
const reversedRaw = {
  ...rawInput,
  lines: [
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      quantity: 1,
      unitPriceMinor: "10000",
    },
    {
      lineId: "LINE-2",
      sku: "book-1",
      quantity: 2,
      unitPriceMinor: "12500",
    },
  ],
};

const first = validateOrder(rawInput);
const second = validateOrder(reversedRaw);

assert.equal(first.ok, true);
assert.equal(second.ok, true);

if (first.ok && second.ok) {
  const dto1 = toPricedOrderDto(priceOrder(first.value));
  const dto2 = toPricedOrderDto(priceOrder(second.value));

  assert.deepEqual(dto1, dto2);
}
```

Hai đầu vào có **cùng tập dòng và cùng ý nghĩa giá**, nhưng thứ tự ban đầu và cách viết SKU khác. Chúng tạo cùng DTO nhờ quy tắc chuẩn hóa SKU và sắp xếp theo `lineId` đã được định nghĩa trước. Kiểm thử này chỉ phù hợp với hợp đồng ví dụ, nơi **thứ tự các dòng không ảnh hưởng giá đơn hàng**.

### 14.3. Kiểm thử dữ liệu sai không đi qua bước tiếp theo

```typescript
const invalid = validateOrder({
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  currency: "VND",
  lines: [
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      quantity: -1,
      unitPriceMinor: "10000",
    },
    {
      lineId: "LINE-1",
      sku: "BOOK-1",
      quantity: 1,
      unitPriceMinor: "12500",
    },
  ],
});

assert.equal(invalid.ok, false);
if (!invalid.ok) {
  assert.ok(invalid.issues.some(
    (issue) => issue.code === "out_of_range"
  ));
  assert.ok(invalid.issues.some(
    (issue) => issue.code === "duplicate"
  ));
}
```

Khi `ok: false`, không có `Order` hợp lệ để chuyển vào `priceOrder`. Trong môi trường TypeScript, union có phân biệt giúp luồng xử lý đúng rõ ràng hơn; nhưng vẫn cần tổ chức API để nơi khác không dùng ép kiểu phá vỡ hợp đồng.

### 14.4. Kiểm thử các tính chất, không chỉ ví dụ cố định

Một số thuộc tính đáng kiểm thử bằng nhiều bộ dữ liệu, kể cả kiểm thử sinh ngẫu nhiên (*property-based testing*):

- Với mọi `Order` hợp lệ, số dòng trước và sau `priceOrder` phải bằng nhau.
- Với mọi `lineId` hợp lệ duy nhất, kết quả có đúng một dòng mang `lineId` ấy.
- Tổng tiền phải bằng tổng các dòng; không xuất hiện phép trừ, làm tròn hay chuyển đơn vị ngầm.
- Nếu hoán vị các dòng nhưng không đổi nội dung và thứ tự **không mang nghĩa nghiệp vụ**, DTO phải không đổi.
- Nếu chuẩn hóa SKU áp dụng hai lần thì kết quả không đổi.
- Cùng input + cùng chính sách trả cùng output; những dữ kiện thời gian/tỷ giá được truyền tường minh.
- Một lỗi kiểm tra đầu vào không để lại thay đổi một phần trên trạng thái chia sẻ.

Khi dùng dữ liệu sinh ngẫu nhiên để kiểm thử, seed có thể giúp **tái hiện một ca thất bại**. Seed của bộ kiểm thử không nên bị nhầm với yêu cầu rằng mọi thuật toán sản phẩm đều phải dùng ngẫu nhiên cố định.

## 15. Không sửa đầu vào: cách ly mutation ở từng bước

Hàm `priceOrder` tạo mảng mới, nhưng các object đầu vào vẫn có thể bị nơi khác sửa nếu không có bảo đảm ownership. Ví dụ:

```typescript
const order = {
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  currency: "VND" as const,
  lines: [{
    lineId: "LINE-1",
    sku: "PEN-2",
    quantity: 1,
    unitPriceMinor: 10000n,
  }],
};

const alias = order;
alias.lines[0].quantity = 99;
```

`Readonly` là kiểu tĩnh, không phải cơ chế đóng băng tự động tại runtime. Để giữ tính xác định, ta cần một trong các cơ chế:

1. **Sao chép tại biên** và chỉ thao tác trên bản nội bộ thuộc quyền sở hữu của bước xử lý.
2. **Snapshot bất biến** được bảo vệ đúng mức, không còn alias có quyền ghi.
3. **Chuyển quyền sở hữu** khi bàn giao vùng dữ liệu, bên gửi không tiếp tục sửa.
4. **Khoanh mutation cục bộ** trong một workspace mà các bước bên ngoài không giữ tham chiếu tới.

Đối với xử lý batch trên hàng triệu phần tử, việc cập nhật tại chỗ trong **vùng làm việc riêng** có thể tiết kiệm cấp phát so với tạo bản sao toàn bộ sau mỗi phép tính. DOP không đòi hỏi cấm biến cục bộ thay đổi; mục tiêu là **đầu vào/đầu ra và phạm vi tác dụng phụ rõ ràng**.

## 16. Khi pipeline có I/O: tính xác định không đủ để tránh mất cập nhật

Giả sử hai yêu cầu cùng đọc đơn `version = 7` rồi dùng cùng hàm thuần tính ra hai snapshot dự kiến khác nhau. Cả hai hàm có thể xác định, nhưng nếu cùng ghi không điều kiện thì một kết quả sẽ bị **ghi đè**.

Một thiết kế với **optimistic concurrency control**:

```text
A đọc version=7
B đọc version=7

A tính nextA (version dự kiến=8)
B tính nextB (version dự kiến=8)

A ghi WHERE version=7 → thành công, thành version=8
B ghi WHERE version=7 → xung đột, không được ghi đè
```

B phải đọc lại trạng thái mới và đánh giá lại quy tắc theo chính sách, hoặc trả kết quả xung đột. **Không được dùng lại kết quả tính từ snapshot cũ như thể nó vẫn hợp lệ.**

Tương tự, nếu một pipeline phát thông điệp hoặc gọi dịch vụ ngoài:

- Một lần tính thành công chưa có nghĩa database đã **COMMIT**.
- Một event gửi qua queue có thể được nhận **nhiều lần**.
- Một worker có thể dừng sau khi gây hiệu ứng bên ngoài nhưng trước khi ghi trạng thái “đã thực hiện”.
- Cần **idempotency**, giao dịch thích hợp và có thể cần **transactional outbox** cho các bước liên hệ thống.

Bảo toàn định danh, ràng buộc và determinism giúp quyết định dễ hiểu và tái hiện; tính nguyên tử và nhất quán khi thực thi vẫn thuộc về **hợp đồng giao dịch, lưu trữ và giao tiếp giữa các hệ thống**.

## 17. Phiên bản hóa pipeline và khả năng tái lập lịch sử

Một phép biến đổi có thể thay đổi theo thời gian: quy tắc thuế mới, cách chuẩn hóa SKU mới, giới hạn số lượng mới hoặc cách làm tròn mới.

Nếu hệ thống phải tái hiện báo cáo tháng trước, chỉ lưu đầu vào chưa chắc đủ. Có thể cần:

```typescript
type TransformContext = Readonly<{
  schemaVersion: number;
  policyVersion: string;
  effectiveAt: string;
  referenceDataVersion: string;
}>;
```

Lưu cả **dữ liệu đầu vào đã được xác nhận**, **phiên bản thuật toán/chính sách**, **dữ liệu tham chiếu**, **ngữ nghĩa thời gian** và thông tin nguồn gốc thích hợp.

Ví dụ thay đổi quy tắc chuẩn hóa SKU từ phân biệt chữ hoa/thường sang không phân biệt có thể làm thay đổi cách nhận diện dòng trùng. Đổi quy tắc như vậy không chỉ là sửa hàm `toUpperCase()`; cần xem xét dữ liệu hiện tại, cache, khóa lưu trữ, sự kiện cũ và phép đồng nhất ở các bước tiếp theo.

### 17.1. Data lineage giúp giải thích đầu ra

Một metadata đơn giản cho bước xử lý có thể gồm:

```json
{
  "pipeline": "order-pricing",
  "pipelineVersion": "2",
  "sourceOrderKey": ["SHOP-A", "ORD-42"],
  "policyVersion": "pricing-2026-12",
  "processedAt": "2026-12-01T09:30:00Z"
}
```

Thời gian `processedAt` là **metadata từ lớp điều phối**, không nên tự phát sinh bên trong một hàm tính giá mà ta muốn tái hiện từ cùng dữ liệu. Để bảo đảm tái lập chính xác, phải lưu những dữ kiện thực sự ảnh hưởng đến quyết định, không chỉ lưu tên version trong khi nguồn tham chiếu thay đổi âm thầm.

## 18. Kiểm soát chuyển đổi schema và đơn vị dữ liệu

### 18.1. Đổi tên trường chưa chắc đã bảo toàn ý nghĩa

Giả sử dữ liệu cũ dùng:

```json
{ "amount": 125.5, "currency": "USD" }
```

Dữ liệu mới dùng:

```json
{ "amountMinor": "12550", "currency": "USD" }
```

Phép chuyển đổi `amount × 100` chỉ đúng khi hợp đồng cũ nói rõ `amount` là giá trị đô la với hai chữ số thập phân có ý nghĩa và quy tắc làm tròn đã xác định. Nếu `amount` là số thực được tạo từ tính toán với sai số hoặc chỉ là đơn vị cent dưới tên khác, phép nhân sẽ tạo dữ liệu sai.

### 18.2. Mô hình chuyển đổi có version

```typescript
type MoneyV1 = Readonly<{
  schemaVersion: 1;
  amountDecimal: string;
  currency: "USD";
}>;

type MoneyV2 = Readonly<{
  schemaVersion: 2;
  amountMinor: string;
  currency: "USD";
}>;
```

Với chuỗi thập phân chính xác và quy tắc **tối đa hai chữ số sau dấu chấm**, có thể viết parser/chuyển đổi bằng xử lý chuỗi hoặc kiểu decimal thích hợp thay vì dùng số thực rồi làm tròn ngầm. Khi dữ liệu không đủ điều kiện, cần trả lỗi hoặc chuyển vào luồng đối soát thay vì đoán giá trị.

Bảo toàn định danh entity không có nghĩa tự động bảo toàn mọi giá trị khi schema tiến hóa; phải có kiểm thử về **ngữ nghĩa đơn vị, miền giá trị, khả năng tương thích và các trường mới**.

## 19. Những sai lầm thường gặp

**“Pipeline không ném exception nên dữ liệu đã đúng.”** Không. Một phép biến đổi có thể hoàn tất nhưng âm thầm đổi mã ID, mất dòng hoặc sai đơn vị. Phải kiểm tra hậu điều kiện.

**“Cứ giữ nguyên số thứ tự phần tử là đã bảo toàn định danh.”** Không. Lọc, sắp xếp, gộp và nén mảng có thể đổi vị trí. Cần ID có phạm vi rõ ràng.

**“Cùng tổng tiền nghĩa là cùng đơn hàng.”** Không. Tổng tiền là giá trị; định danh đơn hàng là một quan hệ khác.

**“Chỉ validate khi nhận JSON; các bước sau chắc chắn an toàn.”** Không. Một phép nhân có thể vượt giới hạn nghiệp vụ, phép chuẩn hóa có thể sinh trùng khóa, phép join có thể nhân đôi bản ghi và phép gộp có thể mất lineage.

**“Sắp xếp dữ liệu luôn giúp kết quả ổn định.”** Chỉ khi thứ tự không mang nghĩa nghiệp vụ và comparator được định nghĩa nhất quán. Thay đổi thứ tự transaction có thể thay đổi ngữ nghĩa.

**“Dùng `Map` hoặc `Set` thì mọi kết quả luôn theo cùng thứ tự.”** Thứ tự chèn phụ thuộc thứ tự đầu vào; hai tập có cùng nội dung có thể được tạo với thứ tự chèn khác nhau. Cần thứ tự xuất được định nghĩa khi hợp đồng yêu cầu.

**“Hàm thuần tự giải quyết retry và xung đột ghi.”** Không. Hai phép tính thuần dựa trên snapshot cũ vẫn có thể cạnh tranh khi ghi. Cần version, transaction và idempotency theo miền nghiệp vụ.

**“`bigint` giúp mọi phép tính tiền đúng tự động.”** Không. Vẫn có thể dùng sai đơn vị, sai tỷ giá, sai chính sách thuế hoặc sai quy tắc làm tròn.

**“Phần lớn sai khác số thực đều do bug ngẫu nhiên.”** Không. Thứ tự cộng trong phép tính song song có thể tạo khác biệt làm tròn hợp lệ. Phải thiết kế tiêu chí chấp nhận, thứ tự gộp hoặc biểu diễn số phù hợp.

**“Cùng `policyVersion` là có thể tái lập kết quả.”** Chỉ nếu phiên bản đó thực sự xác định được toàn bộ thuật toán và dữ liệu tham chiếu ảnh hưởng tới kết quả.

## 20. Checklist thiết kế pipeline

Khi review một bước biến đổi, hãy kiểm tra:

| Nội dung | Câu hỏi |
| --- | --- |
| **Nguồn dữ liệu** | Dữ liệu đến từ đâu và mức tin cậy thế nào? Có được validate tại ranh giới không? |
| **Định danh** | ID theo phạm vi nào? Bước này giữ, tạo hay gộp thực thể? Có lineage không? |
| **Điều kiện trước** | Hàm đòi hỏi kiểu, phạm vi số, thứ tự hay trạng thái nào? |
| **Điều kiện sau** | Kết quả cam kết những bất biến gì? Có thể kiểm thử tự động không? |
| **Mutation** | Ai sở hữu vùng dữ liệu? Bước có sửa đầu vào hoặc làm rò alias mutable không? |
| **Tính xác định** | Đồng hồ, dữ liệu ngoài, ngẫu nhiên, cấu hình và thứ tự đã có trong input/context chưa? |
| **Độ chính xác** | Đơn vị đo, kiểu số và quy tắc làm tròn có được định nghĩa không? |
| **Lỗi** | Khi bước thất bại, dữ liệu trung gian có bị đưa vào bước sau không? |
| **Kích thước** | Có giới hạn bộ nhớ, số bản ghi, số lỗi và thời gian xử lý không? |
| **Đồng thời** | Có transaction, version check hoặc idempotency ở ranh giới lưu và phát hiệu ứng không? |
| **Tái lập** | Có đủ metadata/schema/policy/reference data để giải thích kết quả cũ không? |

Checklist này nên được áp dụng theo rủi ro thực tế. Một hàm `map` đơn giản cho vài giá trị có thể chỉ cần vài hợp đồng; một pipeline thanh toán nhiều dịch vụ cần đầy đủ kiểm soát định danh, phiên bản và giao dịch.

## 21. Bài tập thực hành

### Bài tập 1: Phát hiện định danh bị đổi sau sắp xếp

Danh sách đầu vào:

```text
[ (lineId=L-7, sku=BOOK, qty=2),
  (lineId=L-3, sku=PEN,  qty=1) ]
```

Sau khi sắp xếp theo `sku`, hệ thống dùng `index = 0` để cập nhật dòng “đầu tiên của người dùng”.

**Yêu cầu:** Giải thích điều gì có thể sai; thiết kế lại lệnh cập nhật với định danh ổn định.

**Gợi ý:** `index` chỉ định vị trí trong một biểu diễn đã thay đổi. Nên dùng `(tenantId, orderId, lineId)` hoặc một handle có vòng đời được quản lý theo hợp đồng.

### Bài tập 2: Đặt precondition/postcondition cho bộ tính tiền

Một hàm nhận các dòng chứa `quantity` và `unitPriceMinor` rồi trả `totalMinor`.

**Yêu cầu:** Viết ít nhất ba điều kiện trước và hai điều kiện sau, gồm điều kiện về đơn vị tiền, số học và định danh.

**Gợi ý:** Tất cả dòng dùng cùng loại tiền, số lượng nguyên dương, giá là số nguyên không âm; sau xử lý, ID của dòng được giữ và tổng bằng tổng các tích.

### Bài tập 3: Khử trùng lặp event

Một queue có các event:

```text
(T1, EV-1, 50000 VND)
(T1, EV-1, 50000 VND)
(T1, EV-2, 50000 VND)
(T2, EV-1, 50000 VND)
```

**Yêu cầu:** Đề xuất khóa dedup theo phạm vi và cho biết còn bao nhiêu event **khác định danh** sau khi loại lặp. Nếu cùng khóa nhưng payload khác, cần xử lý thế nào?

**Gợi ý:** Nếu khóa là `(tenantId, eventId)`, còn ba định danh khác nhau. Cùng khóa và khác payload là xung đột dữ liệu, không nên âm thầm coi là bản sao hợp lệ.

### Bài tập 4: Hai pipeline cho hai thứ tự đầu vào

Một báo cáo nhóm số tiền theo SKU nhận hai danh sách chứa cùng các bản ghi nhưng thứ tự khác nhau.

**Yêu cầu:** Cho biết khi nào có thể kỳ vọng kết quả giống hệt; khi nào thứ tự và số học có thể gây khác biệt?

**Gợi ý:** Với số nguyên chính xác, cùng tập event hợp lệ không trùng và cùng quy tắc nhóm, tổng theo SKU không phụ thuộc thứ tự. Với số thực hoặc khi thứ tự sự kiện mang nghĩa cập nhật trạng thái, cần xem xét thêm.

### Bài tập 5: Tái hiện kết quả lịch sử

Hai lần chạy lại cùng đơn cũ cho hai tổng thuế khác nhau dù dữ liệu đơn không đổi.

**Yêu cầu:** Nêu ít nhất ba dữ kiện hoặc chính sách còn thiếu và cách lưu để tái lập.

**Gợi ý:** Phiên bản quy tắc thuế, thời điểm có hiệu lực, nơi áp dụng thuế, quy tắc làm tròn, dữ liệu tham chiếu và đơn vị tiền có thể ảnh hưởng kết quả.

### Bài tập 6: Biến đổi N→1 mà vẫn truy vết

Ba dòng giao dịch được gộp thành một tổng theo ngày và mã sản phẩm.

**Yêu cầu:** Định nghĩa ID của bản ghi tổng hợp và cách liên kết nó với ID giao dịch nguồn.

**Gợi ý:** Dùng khóa nhóm có phạm vi, ngày, SKU và phiên bản chính sách. Lưu lineage hoặc một cơ chế tra cứu tập nguồn phù hợp; không lấy ID của một giao dịch bất kỳ gán cho bản ghi tổng.

### Bài tập 7: Xử lý xung đột khi ghi

Hai worker cùng đọc `version = 12`, cùng tính bản ghi mới bằng một hàm xác định, rồi đều muốn ghi `version = 13`.

**Yêu cầu:** Chỉ ra điều kiện cần đưa vào truy vấn ghi và hành vi sau khi một worker gặp xung đột.

**Gợi ý:** Ghi có điều kiện `WHERE version = 12`, kiểm tra số hàng được sửa và transaction. Worker thất bại cần đọc lại và tính lại hoặc trả conflict; không được ghi đè kết quả từ snapshot cũ.

## 22. Ghi nhớ

Để một pipeline biến đổi dữ liệu đáng tin cậy, hãy giữ ba câu hỏi xuyên suốt:

- **Định danh:** Dữ liệu đầu ra còn đại diện cho thực thể nào? Những bản ghi bị loại, gộp hoặc tách có được giải thích bằng khóa và lineage?
- **Ràng buộc:** Mỗi bước nhận dữ liệu theo điều kiện gì và phải chứng minh điều gì về kết quả trước khi bàn giao?
- **Tính xác định:** Những dữ kiện nào ảnh hưởng kết quả? Chúng đã được truyền vào hoặc cố định bằng hợp đồng, phiên bản và thứ tự rõ ràng chưa?

Một pipeline có thể dùng hàm thuần, bất biến tại biên và vùng làm việc mutable được sở hữu độc quyền để xử lý nhanh. Với dữ liệu lớn, SoA, xử lý theo lô, ECS và SIMD có thể giúp khai thác cục bộ bộ nhớ và CPU. Tuy nhiên, **hiệu năng không sửa được định danh bị mất, ràng buộc bị vi phạm hoặc kết quả không thể tái lập**.

Giá trị cốt lõi của **DATA_ORIENTED_PROGRAMMING** là biến những yêu cầu tưởng như ngầm định thành **hợp đồng dữ liệu và phép biến đổi có thể quan sát, kiểm thử và lý giải**. Khi từng bước giữ đúng cam kết của mình, toàn pipeline trở nên dễ bảo trì, dễ tối ưu và đáng tin cậy hơn.

