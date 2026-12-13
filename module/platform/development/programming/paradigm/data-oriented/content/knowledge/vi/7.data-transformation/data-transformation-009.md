# Hợp thành các phép biến đổi nhỏ thành quy trình xử lý

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **hợp thành hàm** (*function composition*) và vì sao việc ghép các phép biến đổi nhỏ tạo nên một quy trình dữ liệu dễ đọc, dễ kiểm thử.
2. Xác định hợp đồng **đầu vào, đầu ra, bất biến và lỗi** của từng công đoạn, thay vì viết một hàm lớn trộn xác thực, chuyển đổi, tính toán và I/O.
3. Sử dụng các mẫu `map`, `filter`, `reduce`, `flatMap`, `pipe` và `Result` đúng mục đích; phân biệt hợp thành phép biến đổi thuần với điều phối có tác động bên ngoài.
4. Viết một pipeline TypeScript từ dữ liệu đơn hàng thô đến báo giá: **kiểm tra cấu trúc → chuyển đổi → áp dụng quy tắc nghiệp vụ → tính toán → định dạng kết quả**.
5. Thiết kế chính sách xử lý lỗi theo từng công đoạn, theo từng bản ghi và theo lô; hiểu khi nào nên dừng sớm, khi nào nên thu thập lỗi.
6. Nhận ra chi phí của những mảng trung gian, bản sao và việc đọc dữ liệu lặp; biết khi nào streaming, batch, fusion, locality, SoA hoặc SIMD đáng cân nhắc.

## 1. Từ một hàm lớn đến những bước có thể hiểu riêng

Một hệ thống nhận dữ liệu đặt hàng từ API. Để trả về báo giá, nó cần kiểm tra payload, chuyển số lượng từ chuỗi sang số nguyên, xác minh sản phẩm đang bán, lấy đơn giá tin cậy, tính tổng và tạo response.

Nếu tất cả được viết trong một hàm `processOrder` hàng trăm dòng, rất khó xác định:

- Giá trị nào đã được xác thực và giá trị nào vẫn là đầu vào thô?
- Có công đoạn nào đang lén đọc biến toàn cục hoặc gọi database?
- Khi một dòng lỗi, công đoạn nào chịu trách nhiệm trả mã lỗi?
- Muốn thay cách định dạng response có phải sửa cả phần tính tiền?
- Muốn chạy lại đúng phép tính trong bài test có cần thiết lập hệ thống ngoài không?

Cách tiếp cận phù hợp với **Data-Oriented Programming (DOP)** là làm cho các phép biến đổi **hiển lộ bằng dữ liệu đi qua từng bước**:

```mermaid
flowchart LR
    A["Đầu vào thô<br/>unknown"] --> B["Kiểm tra<br/>cấu trúc"]
    B --> C["Chuyển đổi<br/>và chuẩn hóa"]
    C --> D["Áp dụng<br/>quy tắc miền"]
    D --> E["Tính toán"]
    E --> F["Định dạng<br/>kết quả"]
```

Mỗi bước nhận một kiểu dữ liệu có nghĩa rõ ràng và tạo ra một kiểu kết quả có hợp đồng. Toàn bộ pipeline có thể đọc như một câu: **“Từ request thô, kiểm tra rồi chuyển đổi, xác minh, tính và trình bày.”**

Bài học này tập trung vào **cách ghép các phép biến đổi nhỏ**, không đồng nghĩa với việc hệ thống nào cũng phải có năm lớp hay năm service. Một codebase nhỏ có thể đặt các hàm trong cùng một module, miễn là ranh giới dữ liệu và trách nhiệm vẫn rõ.

## 2. Khái niệm cơ bản: hàm biến đổi và hợp thành

Một phép biến đổi dữ liệu thường có dạng:

\[
f: A \rightarrow B
\]

Nó nhận giá trị kiểu \(A\) và tạo giá trị kiểu \(B\). Nếu có một hàm thứ hai:

\[
g: B \rightarrow C
\]

thì ta có thể **hợp thành** để tạo:

\[
g \circ f: A \rightarrow C,\qquad
(g\circ f)(x)=g(f(x))
\]

Điều kiện quan trọng: **kiểu đầu ra của bước trước phải tương thích với đầu vào của bước sau**. Khi không tương thích, cần một bước chuyển đổi rõ ràng thay vì âm thầm ép kiểu.

### 2.1. Ví dụ đơn giản bằng TypeScript

```typescript
function trimText(value: string): string {
  return value.trim();
}

function toUppercase(value: string): string {
  return value.toUpperCase();
}

function addSkuPrefix(value: string): string {
  return "SKU-" + value;
}

const rawSku = "  book-01  ";

const normalized = addSkuPrefix(
  toUppercase(trimText(rawSku))
);

console.log(normalized); // "SKU-BOOK-01"
```

Ba hàm có một trách nhiệm. Khi đọc từ trong ra ngoài, ta thấy thứ tự **trim → uppercase → thêm prefix**.

Lưu ý: chuẩn hóa một SKU thật không nên tự đổi chữ hoa hoặc thêm prefix nếu hợp đồng định danh không cho phép. Đây chỉ là ví dụ minh họa hợp thành chuỗi.

### 2.2. Dùng `pipe` để biểu diễn thứ tự từ trái sang phải

Một helper đơn giản cho ba phép biến đổi:

```typescript
function pipe3<A, B, C, D>(
  input: A,
  first: (value: A) => B,
  second: (value: B) => C,
  third: (value: C) => D
): D {
  return third(second(first(input)));
}

const normalizedSku = pipe3(
  "  book-01  ",
  trimText,
  toUppercase,
  addSkuPrefix
);

console.log(normalizedSku); // "SKU-BOOK-01"
```

Với `pipe`, code đi theo hướng **đầu vào → bước 1 → bước 2 → bước 3**, tương ứng cách ta thường đọc sơ đồ dữ liệu. Nhiều thư viện cung cấp hàm `pipe` có overload hoặc generic hỗ trợ số bước linh hoạt; helper ở đây cố ý giới hạn ba bước để giữ ví dụ dễ kiểm tra kiểu.

### 2.3. Ba tính chất cần ghi nhớ

- **Thứ tự có thể thay đổi kết quả.** `trimText(toUppercase(x))` có thể cùng kết quả với `toUppercase(trimText(x))` trong ví dụ này, nhưng hai bước “làm tròn rồi nhân” và “nhân rồi làm tròn” có thể khác nhau.
- **Phép hợp thành hàm thuần có thể được nhóm lại** mà không đổi kết quả: \((h\circ g)\circ f=h\circ(g\circ f)\), với các hàm xác định và không có tác động phụ ngoài ý muốn.
- **Tính đúng của mỗi hàm chưa đủ để chứng minh pipeline đúng.** Hợp đồng ghép bước, bất biến xuyên suốt và cách xử lý lỗi vẫn phải được kiểm tra.

Cách chia hàm không nên trở thành mục tiêu tự thân. Một hàm một dòng chỉ đáng tách khi có tên mang nghĩa, có thể tái sử dụng, cô lập quy tắc hoặc làm rõ ranh giới.

## 3. Thiết kế pipeline từ hợp đồng dữ liệu

Trước khi triển khai, hãy xác định **hình dạng dữ liệu ở từng giai đoạn**. Với một API báo giá đơn hàng, có thể lập bảng sau:

| Giai đoạn | Đầu vào | Đầu ra | Trách nhiệm |
|---|---|---|---|
| 0. Nhận dữ liệu | JSON/file/message chưa tin cậy | `unknown` | Đã được giải mã ở adapter, chưa đảm bảo schema |
| 1. Kiểm tra cấu trúc | `unknown` | `RawOrder` hoặc lỗi | Các trường bắt buộc tồn tại, đúng kiểu cơ bản |
| 2. Chuyển đổi | `RawOrder` | `NormalizedOrder` hoặc lỗi | Chuỗi số lượng thành số nguyên an toàn, quy tắc chuẩn hóa |
| 3. Kiểm tra miền | `NormalizedOrder` và catalog snapshot | `PricedOrder` hoặc lỗi | SKU tồn tại/đang bán, số lượng hợp lệ, giá tin cậy |
| 4. Tính toán | `PricedOrder` | `Quote` hoặc lỗi | Tính từng dòng, tổng tiền, kiểm tra tràn số |
| 5. Trình bày | `Quote` | `QuoteDto` | Dữ liệu cần trả cho client, không tác động I/O |

**Đặt tên kiểu theo mức độ tin cậy** làm giảm rủi ro gọi nhầm hàm: một `RawOrder` chưa chứa số nguyên dùng được; một `PricedOrder` đã gắn giá từ nguồn tin cậy; một `QuoteDto` là kết quả cho phía sử dụng.

Trong thiết kế data-oriented, kiểu dữ liệu thường không cần sở hữu toàn bộ hành vi. Các hàm độc lập mô tả phép xử lý; module và factory vẫn có nhiệm vụ giữ bất biến.

### 3.1. Hợp đồng mạnh hơn “chỉ có kiểu”

Ví dụ, `quantity: number` chưa nói đó có phải số nguyên, số âm, số lượng tối đa hoặc đơn vị gì. `unitPriceVnd: number` chưa nói đến độ chính xác và nguồn giá.

Hợp đồng nên phát biểu:

- `quantityText` ở biên là chuỗi chữ số thập phân, có thể trim khoảng trắng hai bên nhưng không nhận số mũ hoặc phần thập phân.
- `quantity` sau bước chuyển đổi là số nguyên an toàn không âm; quy tắc miền yêu cầu từ 1 đến 100 cho mỗi dòng.
- SKU là chuỗi không rỗng sau trim, không được lặp trong cùng một đơn.
- Đơn giá là số nguyên VND không âm từ catalog đã kiểm tra, không phải giá client tự khai.
- Tổng tiền phải nằm trong miền số nguyên an toàn. Hệ thống thanh toán thực tế có thể cần `bigint` hoặc thư viện decimal và quy tắc thuế/làm tròn riêng.

**Một bước phải giữ đúng lời hứa với bước kế tiếp**. Nếu converter trả `quantity = NaN` rồi ép kiểu thành `number`, các giai đoạn phía sau vẫn sai dù compiler không báo lỗi.

## 4. Xử lý lỗi khi hợp thành: từ `A → B` đến `A → Result<B>`

Các hàm không phải lúc nào cũng thành công. Parsing có thể từ chối payload; catalog có thể thiếu SKU; tổng tiền có thể tràn giới hạn. Thay vì ném exception cho mọi lỗi dự kiến, ta có thể biểu diễn kết quả:

\[
f: A \rightarrow \operatorname{Result}(B, E)
\]

Trong đó kết quả là **thành công chứa \(B\)** hoặc **thất bại chứa \(E\)**.

Nếu bước thứ hai nhận `B` và trả `Result<C>`, việc ghép cần thực hiện:

- Khi bước 1 thành công: truyền `B` vào bước 2.
- Khi bước 1 thất bại: **không gọi** bước 2; giữ nguyên thông tin lỗi.

Thao tác này thường được gọi là **`flatMap`**, **`bind`** hoặc **`andThen`** đối với kiểu `Result`.

### 4.1. Khác nhau giữa `map` và `andThen`

| Phép ghép | Hàm truyền vào | Kết quả | Dùng khi |
|---|---|---|---|
| `mapResult(result, f)` | `f: A → B` | `Result<B>` | Biến đổi nhánh thành công, hàm `f` không cần trả lỗi |
| `andThen(result, f)` | `f: A → Result<B>` | `Result<B>` | Bước tiếp theo có thể thất bại và cần dừng pipeline |
| `mapError(result, f)` | `f: E → E2` | `Result<A, E2>` | Đổi cách biểu diễn lỗi mà không làm mất nguyên nhân |
| Gom nhiều lỗi | Nhiều validation độc lập | Danh sách lỗi | Biểu mẫu hoặc import cần báo nhiều trường sai cùng lúc |

**Không dùng `map` cho hàm đã trả `Result`** nếu không muốn tạo kiểu lồng `Result<Result<T>>`. Tương tự, không dùng `andThen` để cố gắng chạy tiếp sau một lỗi khi bước sau cần dữ liệu hợp lệ.

### 4.2. Dùng kiểu lỗi ổn định

Một lỗi nên nói được **giai đoạn**, **mã lỗi** và **vị trí** mà không buộc client đọc chuỗi thông báo:

```typescript
type ErrorStage =
  | "STRUCTURE"
  | "CONVERSION"
  | "BUSINESS"
  | "CALCULATION";

type PipelineError = Readonly<{
  stage: ErrorStage;
  code: string;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: PipelineError }>;

function ok<T>(value: T): Result<T> {
  return { ok: true, value };
}

function fail<T = never>(
  stage: ErrorStage,
  code: string,
  path: string,
  message: string
): Result<T> {
  return {
    ok: false,
    error: { stage, code, path, message }
  };
}
```

Các mã như `INVALID_INTEGER_TEXT`, `PRODUCT_UNAVAILABLE` hoặc `TOTAL_OVERFLOW` dễ xử lý hơn việc so sánh nguyên văn chuỗi tiếng Việt.

Trong ứng dụng thật, lỗi database timeout, lỗi mạng, bug hoặc dữ liệu nội bộ hỏng có thể cần **một kênh lỗi vận hành riêng**. Không nên tự động biến chúng thành lỗi người dùng nhập sai.

### 4.3. Hai helper hợp thành kết quả

Các đoạn mã dưới đây tiếp tục sử dụng `Result<T>` vừa định nghĩa:

```typescript
function andThen<A, B>(
  result: Result<A>,
  next: (value: A) => Result<B>
): Result<B> {
  if (!result.ok) {
    return { ok: false, error: result.error };
  }
  return next(result.value);
}

function mapResult<A, B>(
  result: Result<A>,
  transform: (value: A) => B
): Result<B> {
  if (!result.ok) {
    return { ok: false, error: result.error };
  }
  return ok(transform(result.value));
}
```

Ví dụ chuyển đổi dữ liệu đơn giản:

```typescript
function parseNonNegativeInteger(text: string): Result<number> {
  const normalized = text.trim();

  if (!/^(0|[1-9][0-9]*)$/.test(normalized)) {
    return fail(
      "CONVERSION",
      "INVALID_INTEGER_TEXT",
      "$.quantityText",
      "Giá trị phải là chuỗi số nguyên không âm."
    );
  }

  const number = Number(normalized);
  if (!Number.isSafeInteger(number)) {
    return fail(
      "CONVERSION",
      "INTEGER_OUT_OF_RANGE",
      "$.quantityText",
      "Số vượt giới hạn nguyên an toàn."
    );
  }

  return ok(number);
}

function requirePositiveQuantity(value: number): Result<number> {
  return value > 0 && value <= 100
    ? ok(value)
    : fail(
        "BUSINESS",
        "INVALID_QUANTITY",
        "$.quantityText",
        "Số lượng phải từ 1 đến 100."
      );
}

const quantityResult = andThen(
  parseNonNegativeInteger(" 2 "),
  requirePositiveQuantity
);
// { ok: true, value: 2 }

const invalidResult = andThen(
  parseNonNegativeInteger("2.5"),
  requirePositiveQuantity
);
// { ok: false, error: { stage: "CONVERSION", ... } }
```

`requirePositiveQuantity` **không chạy** khi parser từ chối `"2.5"`. Pipeline tránh tình trạng dùng giá trị mặc định giả như 0 rồi tiếp tục tính toán khi không biết dữ liệu đầu vào thật sự có nghĩa gì.

## 5. Ví dụ xuyên suốt: từ payload thô đến báo giá đơn hàng

Ta xây dựng một pipeline thuần có thể thử nghiệm mà không cần khởi tạo database:

```text
unknown
  -> checkOrderShape       -> RawOrder
  -> convertOrder          -> NormalizedOrder
  -> validateAndPrice      -> PricedOrder
  -> calculateQuote        -> Quote
  -> toQuoteDto            -> QuoteDto
```

**Giả định của ví dụ:**

- Dữ liệu bên ngoài đã được giải mã từ JSON thành một giá trị kiểu `unknown`; bước giải mã cú pháp nằm ở adapter.
- `customerId`, `sku` và `quantityText` ở request là chuỗi; `lines` là mảng.
- Converter chấp nhận số nguyên không âm dạng chuỗi thập phân, loại bỏ khoảng trắng hai đầu; không nhận `"02"`, `"2.5"` hoặc `"2e3"`.
- Nghiệp vụ yêu cầu đơn có ít nhất một dòng, không trùng SKU, số lượng từ 1 đến 100 và sản phẩm đang bán, đủ tồn kho **theo snapshot**.
- Đơn giá VND lấy từ catalog tin cậy được truyền vào. Hàm không thu tiền, không đặt giữ kho và không lưu đơn hàng.
- Bài tập sử dụng `number` trong miền nguyên an toàn để minh họa; trong hệ thống tiền tệ phức tạp phải dùng loại số và quy tắc làm tròn phù hợp.

### 5.1. Các mô hình qua từng giai đoạn

```typescript
type RawLine = Readonly<{
  sku: string;
  quantityText: string;
}>;

type RawOrder = Readonly<{
  customerId: string;
  lines: ReadonlyArray<RawLine>;
}>;

type NormalizedLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type NormalizedOrder = Readonly<{
  customerId: string;
  lines: ReadonlyArray<NormalizedLine>;
}>;

type CatalogProduct = Readonly<{
  sku: string;
  unitPriceVnd: number;
  inStock: number;
  active: boolean;
}>;

type CatalogSnapshot = ReadonlyMap<string, CatalogProduct>;

type PricedLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type PricedOrder = Readonly<{
  customerId: string;
  lines: ReadonlyArray<PricedLine>;
}>;

type QuoteLine = Readonly<{
  sku: string;
  quantity: number;
  lineTotalVnd: number;
}>;

type Quote = Readonly<{
  customerId: string;
  lines: ReadonlyArray<QuoteLine>;
  totalVnd: number;
}>;

type QuoteDto = Readonly<{
  customerId: string;
  currency: "VND";
  totalVnd: number;
  items: ReadonlyArray<QuoteLine>;
}>;
```

Các kiểu dữ liệu cho biết **nội dung nào đã được bổ sung** sau mỗi giai đoạn: `NormalizedLine` có `quantity` thay vì `quantityText`; `PricedLine` có đơn giá từ catalog; `QuoteLine` có giá trị thành tiền.

`Readonly` giúp hạn chế gán sai ở mức TypeScript, không đồng nghĩa object hoặc `Map` đã bị đóng băng ở runtime. Catalog ở đây phải được xem là snapshot nội bộ được sở hữu và không thay đổi trong suốt phép tính.

### 5.2. Công đoạn 1 — kiểm tra cấu trúc

```typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function checkOrderShape(raw: unknown): Result<RawOrder> {
  if (!isRecord(raw) ||
      typeof raw.customerId !== "string" ||
      !Array.isArray(raw.lines)) {
    return fail(
      "STRUCTURE",
      "INVALID_ORDER_SHAPE",
      "$",
      "Đơn hàng phải có customerId và mảng lines."
    );
  }

  const lines: RawLine[] = [];

  for (let i = 0; i < raw.lines.length; i++) {
    const line: unknown = raw.lines[i];

    if (!isRecord(line) ||
        typeof line.sku !== "string" ||
        typeof line.quantityText !== "string") {
      return fail(
        "STRUCTURE",
        "INVALID_LINE_SHAPE",
        "$.lines[" + i + "]",
        "Mỗi dòng phải có sku và quantityText dạng chuỗi."
      );
    }

    lines.push({
      sku: line.sku,
      quantityText: line.quantityText
    });
  }

  return ok({ customerId: raw.customerId, lines });
}
```

`checkOrderShape` không cố kiểm tra tồn kho hoặc tính tổng. Nếu request thiếu `lines` hoặc một dòng có `quantityText` là number, nó trả lỗi **STRUCTURE** ngay tại ranh giới.

Việc chỉ chọn các thuộc tính hợp đồng cũng giúp tránh truyền nguyên object không tin cậy sâu vào domain. Với API thật, cần quyết định rõ có cho phép các trường ngoài schema hay không, giới hạn kích thước request và độ dài danh sách để chống quá tải.

### 5.3. Công đoạn 2 — chuyển đổi và chuẩn hóa

```typescript
function convertOrder(raw: RawOrder): Result<NormalizedOrder> {
  const lines: NormalizedLine[] = [];

  for (let i = 0; i < raw.lines.length; i++) {
    const line = raw.lines[i];
    const text = line.quantityText.trim();

    if (!/^(0|[1-9][0-9]*)$/.test(text)) {
      return fail(
        "CONVERSION",
        "INVALID_INTEGER_TEXT",
        "$.lines[" + i + "].quantityText",
        "Số lượng phải là chuỗi số nguyên không âm."
      );
    }

    const quantity = Number(text);
    if (!Number.isSafeInteger(quantity)) {
      return fail(
        "CONVERSION",
        "INTEGER_OUT_OF_RANGE",
        "$.lines[" + i + "].quantityText",
        "Số lượng vượt giới hạn biểu diễn."
      );
    }

    lines.push({
      sku: line.sku.trim(),
      quantity
    });
  }

  return ok({
    customerId: raw.customerId.trim(),
    lines
  });
}
```

Đây là **quy tắc chuyển đổi biểu diễn**: `"2"` thành `2`. Giá trị `"0"` vẫn chuyển thành số 0; việc số lượng phải dương thuộc công đoạn nghiệp vụ.

Đừng dùng `parseInt("12abc", 10)` hoặc `Number("")` như bộ chuyển đổi đầu vào nếu hợp đồng không cho phép các biểu diễn đó. Phải kiểm tra định dạng trước khi chuyển để không làm mất ý nghĩa dữ liệu.

### 5.4. Công đoạn 3 — áp dụng quy tắc nghiệp vụ và dữ liệu tham chiếu

```typescript
function validateAndPrice(
  order: NormalizedOrder,
  catalog: CatalogSnapshot
): Result<PricedOrder> {
  if (order.customerId === "") {
    return fail(
      "BUSINESS", "EMPTY_CUSTOMER",
      "$.customerId", "Mã khách hàng không được rỗng."
    );
  }
  if (order.lines.length === 0) {
    return fail(
      "BUSINESS", "EMPTY_ORDER",
      "$.lines", "Đơn hàng cần ít nhất một dòng."
    );
  }

  const seen = new Set<string>();
  const priced: PricedLine[] = [];

  for (let i = 0; i < order.lines.length; i++) {
    const line = order.lines[i];
    const path = "$.lines[" + i + "]";

    if (line.sku === "") {
      return fail(
        "BUSINESS", "EMPTY_SKU",
        path + ".sku", "SKU không được rỗng."
      );
    }

    if (seen.has(line.sku)) {
      return fail(
        "BUSINESS", "DUPLICATE_SKU",
        path + ".sku", "Một SKU không được xuất hiện hai lần."
      );
    }
    seen.add(line.sku);

    if (line.quantity < 1 || line.quantity > 100) {
      return fail(
        "BUSINESS", "INVALID_QUANTITY",
        path + ".quantityText",
        "Số lượng mỗi dòng phải từ 1 đến 100."
      );
    }

    const product = catalog.get(line.sku);
    if (product === undefined) {
      return fail(
        "BUSINESS", "UNKNOWN_PRODUCT",
        path + ".sku", "Không tìm thấy sản phẩm."
      );
    }

    if (product.sku !== line.sku ||
        !Number.isSafeInteger(product.unitPriceVnd) ||
        product.unitPriceVnd < 0 ||
        !Number.isSafeInteger(product.inStock) ||
        product.inStock < 0) {
      return fail(
        "BUSINESS", "INVALID_CATALOG",
        path + ".sku", "Dữ liệu sản phẩm không hợp lệ."
      );
    }

    if (!product.active) {
      return fail(
        "BUSINESS", "PRODUCT_UNAVAILABLE",
        path + ".sku", "Sản phẩm chưa được phép bán."
      );
    }

    if (line.quantity > product.inStock) {
      return fail(
        "BUSINESS", "INSUFFICIENT_STOCK",
        path + ".quantityText", "Không đủ tồn kho."
      );
    }

    priced.push({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd: product.unitPriceVnd
    });
  }

  return ok({ customerId: order.customerId, lines: priced });
}
```

Công đoạn này không trực tiếp gọi database. Catalog là **giá trị đầu vào tường minh**, có thể thay bằng một `Map` cố định trong test.

**Chú ý về ranh giới:** lỗi `INVALID_CATALOG` từ dữ liệu nội bộ bị hỏng thường cần báo vận hành và phản hồi API chung, thay vì nói người dùng nhập sai. Nhóm lỗi trong ví dụ tập trung vào pipeline nghiệp vụ; tầng ứng dụng vẫn phải phân biệt lỗi do người dùng với sự cố nguồn dữ liệu.

**Chú ý về tồn kho:** có đủ hàng trong snapshot không bảo đảm còn đủ tại thời điểm lưu đơn. Use case đặt hàng thật phải bảo vệ tồn kho bằng giao dịch, cập nhật có điều kiện hoặc cơ chế giữ hàng.

### 5.5. Công đoạn 4 — tính toán có kiểm tra giới hạn

```typescript
function calculateQuote(order: PricedOrder): Result<Quote> {
  let totalVnd = 0;
  const lines: QuoteLine[] = [];

  for (const line of order.lines) {
    const lineTotalVnd = line.quantity * line.unitPriceVnd;

    if (!Number.isSafeInteger(lineTotalVnd) ||
        !Number.isSafeInteger(totalVnd + lineTotalVnd)) {
      return fail(
        "CALCULATION",
        "TOTAL_OVERFLOW",
        "$.lines",
        "Tổng tiền vượt giới hạn số nguyên an toàn."
      );
    }

    totalVnd += lineTotalVnd;
    lines.push({
      sku: line.sku,
      quantity: line.quantity,
      lineTotalVnd
    });
  }

  return ok({
    customerId: order.customerId,
    lines,
    totalVnd
  });
}
```

Hàm nhận dữ liệu đã được `validateAndPrice` kiểm tra. Không cần đọc catalog lần nữa; cũng không cần đọc thời gian, gọi mạng hay sửa bản ghi gốc.

### 5.6. Công đoạn 5 — trình bày dữ liệu đầu ra

```typescript
function toQuoteDto(quote: Quote): QuoteDto {
  return {
    customerId: quote.customerId,
    currency: "VND",
    totalVnd: quote.totalVnd,
    items: quote.lines
  };
}
```

Hàm định dạng không thể tạo lỗi trong những điều kiện hợp đồng đã nêu, nên có dạng `Quote → QuoteDto` thay vì `Quote → Result<QuoteDto>`.

Nếu đầu ra thật sự cần chuyển đổi có thể lỗi (ví dụ ký số hoặc serialize giới hạn kích thước), hãy biểu diễn lỗi đó ở ranh giới thích hợp; đừng giấu tác động ngoài trong một hàm mang tên `toQuoteDto`.

### 5.7. Hợp thành toàn bộ bằng `andThen` và `mapResult`

```typescript
function buildQuote(
  raw: unknown,
  catalog: CatalogSnapshot
): Result<QuoteDto> {
  const structured = checkOrderShape(raw);

  const normalized = andThen(
    structured,
    convertOrder
  );

  const priced = andThen(
    normalized,
    order => validateAndPrice(order, catalog)
  );

  const quoted = andThen(
    priced,
    calculateQuote
  );

  return mapResult(quoted, toQuoteDto);
}
```

Để đọc luồng:

- `checkOrderShape` thất bại → không gọi converter.
- `convertOrder` thất bại → không tra catalog và không tính tổng.
- `validateAndPrice` thất bại → không tạo báo giá.
- `calculateQuote` thất bại → không tạo DTO.
- Mọi bước thành công → trả `Result<QuoteDto>`.

Lưu ý `catalog` được truyền qua closure `order => validateAndPrice(order, catalog)`, **không được đọc từ biến toàn cục**. Nếu trạng thái của catalog có thể thay đổi trong khi hàm chạy do alias mutable, kết quả không còn được bảo đảm thuần. Vì vậy catalog cần được cung cấp như snapshot ổn định.

### 5.8. Chạy thử pipeline

```typescript
const catalog: CatalogSnapshot = new Map([
  ["BOOK-7", {
    sku: "BOOK-7", unitPriceVnd: 50_000,
    inStock: 10, active: true
  }],
  ["PEN-1", {
    sku: "PEN-1", unitPriceVnd: 5_000,
    inStock: 100, active: true
  }]
]);

const input: unknown = {
  customerId: " C-77 ",
  lines: [
    { sku: "BOOK-7", quantityText: "2" },
    { sku: "PEN-1", quantityText: "3" }
  ]
};

const output = buildQuote(input, catalog);

// Khi thành công:
// {
//   ok: true,
//   value: {
//     customerId: "C-77",
//     currency: "VND",
//     totalVnd: 115000,
//     items: [
//       { sku: "BOOK-7", quantity: 2, lineTotalVnd: 100000 },
//       { sku: "PEN-1", quantity: 3, lineTotalVnd: 15000 }
//     ]
//   }
// }
```

Ở đây việc xử lý không cần mutate `input` hoặc thêm thuộc tính tính toán vào các object đầu vào. Có thể dùng cùng dữ liệu trong unit test, replay một quyết định hoặc so sánh kết quả trước và sau khi thay thuật toán.

## 6. Hợp thành theo luồng dữ liệu, không chỉ theo lời gọi hàm

Một pipeline tốt giúp người đọc xác định **giá trị nào đang tồn tại tại mỗi điểm**. Có hai phong cách hợp lý.

### 6.1. Dùng biến trung gian có tên

```typescript
const structured = checkOrderShape(input);
if (!structured.ok) {
  // Xử lý lỗi cấu trúc.
} else {
  const normalized = convertOrder(structured.value);
  // Tiếp tục khi thành công...
}
```

Ưu điểm:

- Dễ đặt breakpoint vào từng bước.
- Dễ ghi metric theo giai đoạn.
- Có thể đọc input/output của bước mà không phải lần theo biểu thức lồng nhau.

Hạn chế: code điều kiện có thể nhiều hơn nếu pipeline dài. Hãy dùng helper `andThen`, hoặc một wrapper kết quả phù hợp với đội ngũ nếu muốn giảm lặp.

### 6.2. Dùng chuỗi phép biến đổi

```typescript
const quoted = andThen(
  andThen(
    andThen(
      checkOrderShape(input),
      convertOrder
    ),
    order => validateAndPrice(order, catalog)
  ),
  calculateQuote
);
```

Ưu điểm là thể hiện sự hợp thành tương đối cô đọng. Hạn chế là các dấu ngoặc lồng có thể khó đọc; khi pipeline nhiều bước, biến trung gian thường giúp bảo trì tốt hơn.

**Nguyên tắc:** chọn cách làm rõ dữ liệu và lỗi, không cố ép mọi luồng thành “one-liner”.

### 6.3. Tránh trộn phần điều phối I/O với biểu thức thuần

Một anti-pattern dễ gặp:

```typescript
// Minh họa anti-pattern; loadCatalog và saveQuote là I/O.
async function processQuoteTooImplicit(raw: unknown) {
  const catalog = await loadCatalog();
  const result = buildQuote(raw, catalog);
  await saveQuote(result); // Có thể đang lưu cả nhánh lỗi!
  return result;
}
```

Vấn đề không chỉ là cú pháp, mà là **điều kiện tiến hành I/O chưa được phát biểu rõ**. Lớp điều phối nên:

1. Xác thực và phân quyền.
2. Lấy catalog/policy phiên bản cần thiết.
3. Gọi pipeline thuần.
4. Chỉ lưu kết quả khi thành công và có nghiệp vụ yêu cầu lưu.
5. Xử lý giao dịch, xung đột phiên bản, timeout và idempotency theo hợp đồng.

Ví dụ minh họa điều phối:

```typescript
interface CatalogPort {
  getSnapshot(): Promise<CatalogSnapshot>;
}

interface QuoteRepository {
  save(quote: QuoteDto): Promise<void>;
}

async function handleQuoteRequest(
  raw: unknown,
  catalogPort: CatalogPort,
  repository: QuoteRepository
): Promise<Result<QuoteDto>> {
  const catalog = await catalogPort.getSnapshot();
  const result = buildQuote(raw, catalog);

  if (!result.ok) return result;

  await repository.save(result.value);
  return result;
}
```

Code này **chưa có phân quyền, giao dịch, retry, quản lý lỗi I/O hoặc hợp đồng giá**. Nó chỉ minh họa vị trí thích hợp của hiệu ứng ngoài phép biến đổi. Một use case **chỉ xem báo giá** thậm chí có thể không cần `repository.save`.

## 7. `map`, `filter`, `reduce` và `flatMap` trong pipeline dữ liệu

Các phép xử lý mảng giúp biểu diễn rõ ý định trên một tập dữ liệu, nhưng cần phân biệt ngữ nghĩa.

| Phép toán | Đầu vào | Kết quả | Câu hỏi nó trả lời |
|---|---|---|---|
| `map` | Mảng \(A\), hàm \(A\to B\) | Mảng \(B\) cùng số phần tử | Mỗi phần tử chuyển thành gì? |
| `filter` | Mảng \(A\), điều kiện \(A\to boolean\) | Mảng con của \(A\) | Giữ phần tử nào? |
| `reduce` | Mảng \(A\), accumulator và reducer | Một giá trị tổng hợp | Gộp các phần tử thành gì? |
| `flatMap` | Mảng \(A\), hàm \(A\to B[]\) | Mảng \(B\) đã làm phẳng một cấp | Một phần tử có thể cho nhiều/không có đầu ra? |
| `andThen` cho Result | `Result<A>`, hàm \(A\to Result<B>\) | `Result<B>` | Bước kế tiếp có thể thất bại thì ghép thế nào? |

### 7.1. Một ví dụ có thể kiểm tra bằng mắt

```typescript
type PurchaseLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  active: boolean;
}>;

const lines: ReadonlyArray<PurchaseLine> = [
  { sku: "BOOK", quantity: 2, unitPriceVnd: 50_000, active: true },
  { sku: "PEN", quantity: 3, unitPriceVnd: 5_000, active: true },
  { sku: "OLD", quantity: 1, unitPriceVnd: 90_000, active: false }
];

const activeTotals = lines
  .filter(line => line.active)
  .map(line => line.quantity * line.unitPriceVnd);

const totalVnd = activeTotals.reduce(
  (sum, lineTotal) => sum + lineTotal,
  0
);

console.log(totalVnd); // 115000
```

Cách viết cho biết ý định: **chọn dòng đang hoạt động → tính thành tiền → cộng tổng**.

**Cẩn trọng:** mẫu bỏ qua hàng không hoạt động chỉ đúng trong một bài toán cụ thể. Trong nghiệp vụ đặt hàng, sản phẩm không hoạt động có thể cần trả lỗi chứ không được tự động lọc bỏ. Tính ngữ nghĩa nghiệp vụ quyết định `filter` hay validation.

### 7.2. Vì sao `reduce` cần giá trị khởi tạo?

Không truyền initial value có thể gây lỗi với mảng rỗng. Với phép cộng, `0` là giá trị đơn vị phù hợp:

```typescript
const empty: number[] = [];
const total = empty.reduce((sum, n) => sum + n, 0);
console.log(total); // 0
```

Với phép nối chuỗi, giá trị đơn vị là `""`; với phép nhân, thường là `1`; với phép hợp danh sách, thường là `[]`. Khi hợp thành phép biến đổi, giá trị khởi tạo và phép gộp phải phù hợp với ý nghĩa toán học/miền.

### 7.3. `flatMap` của mảng không đồng nghĩa `andThen` của Result

```typescript
const groups = [
  { id: "A", values: [1, 2] },
  { id: "B", values: [3] }
];

const allValues = groups.flatMap(group => group.values);
// [1, 2, 3]
```

Ở đây `flatMap` của mảng giải quyết **nhiều giá trị đầu ra cho một giá trị đầu vào**. `andThen` của `Result` giải quyết **nhánh thành công/thất bại**. Hai thứ cùng có cấu trúc hợp thành nhưng không dùng thay thế tùy ý.

## 8. Khi pipeline gặp lỗi: dừng sớm hay gom nhiều vấn đề?

Trong ví dụ `buildQuote`, pipeline **dừng khi giai đoạn hiện tại thất bại**. Đây là lựa chọn hợp lý vì công đoạn sau không được chạy trên dữ liệu chưa đạt hợp đồng.

Tuy nhiên, hệ thống nhập bảng tính có 10.000 dòng có thể muốn trả về tất cả dòng sai để người dùng sửa một lượt. Có hai cấp xử lý lỗi khác nhau:

### 8.1. Dừng trong một bản ghi, tiếp tục sang bản ghi khác

```typescript
type IndexedResult<T> = Readonly<{
  index: number;
  result: Result<T>;
}>;

function quoteBatch(
  inputs: ReadonlyArray<unknown>,
  catalog: CatalogSnapshot
): ReadonlyArray<IndexedResult<QuoteDto>> {
  return inputs.map((input, index) => ({
    index,
    result: buildQuote(input, catalog)
  }));
}
```

Mỗi bản ghi được xử lý độc lập. Nếu dòng 3 sai dữ liệu, các dòng khác vẫn có thể được báo giá. Kết quả gắn `index` để báo lỗi về đúng vị trí. Đây là **partial success ở mức kết quả trong bộ nhớ**, chưa hàm ý dòng thành công đã được ghi xuống database.

### 8.2. Gom lỗi trong cùng một bản ghi

Nếu muốn trả tất cả lỗi độc lập của một object, có thể dùng bộ kiểm tra tích lũy `issues: Issue[]`. Nhưng cần nhớ:

- Có thể gom các lỗi cấu trúc **độc lập** với nhau: thiếu tên và thiếu email.
- Không nên kiểm tra phép nhân số lượng khi số lượng còn là chuỗi sai định dạng.
- Có thể gom lỗi nhiều dòng đã chuyển đổi hợp lệ, nhưng không được nhầm “có kết quả một phần” với “toàn bộ bản ghi hợp lệ”.
- Cần giới hạn số lỗi, dữ liệu được giữ và thông điệp công khai để tránh tăng RAM hoặc lộ dữ liệu.

Một dạng kết quả cho import:

```typescript
type ImportSummary<T> = Readonly<{
  accepted: ReadonlyArray<{ index: number; value: T }>;
  rejected: ReadonlyArray<{
    index: number;
    error: PipelineError;
  }>;
}>;

function partitionResults<T>(
  values: ReadonlyArray<IndexedResult<T>>
): ImportSummary<T> {
  const accepted: Array<{ index: number; value: T }> = [];
  const rejected: Array<{ index: number; error: PipelineError }> = [];

  for (const { index, result } of values) {
    if (result.ok) {
      accepted.push({ index, value: result.value });
    } else {
      rejected.push({ index, error: result.error });
    }
  }

  return { accepted, rejected };
}
```

Với lô rất lớn, lưu tất cả kết quả trong RAM có thể không phù hợp; cân nhắc xử lý từng chunk, streaming hoặc ghi báo cáo ra nơi lưu trữ có kiểm soát.

### 8.3. Dừng khi lỗi và “nguyên tử” không phải một

Dừng pipeline ở bước lỗi bảo đảm **không gọi bước sau với dữ liệu không hợp lệ**. Điều đó không đảm bảo rollback các tác động ngoài đã xảy ra trước đó.

Nếu pipeline vừa gọi thanh toán vừa ghi kho hàng, dừng khi lỗi email không tự hoàn tác thanh toán. Cần thiết kế giao dịch, outbox, saga, cơ chế bù trừ và idempotency ở lớp điều phối, không kỳ vọng `andThen` giải quyết mọi hiệu ứng.

## 9. Tính thuần giúp thử lại, ghi log và kiểm thử như thế nào?

**Hàm thuần** có hai đặc tính:

1. Cùng đầu vào cho cùng kết quả.
2. Không có tác động phụ quan sát được, như sửa dữ liệu đầu vào, ghi file, gọi mạng hoặc đọc trạng thái không khai báo.

`checkOrderShape`, `convertOrder`, `validateAndPrice` và `calculateQuote` có thể được xem là thuần **trong hợp đồng snapshot đã nêu**. `handleQuoteRequest` không thuần vì đọc và ghi dữ liệu bên ngoài.

### 9.1. Test từng công đoạn

Các ví dụ sau dùng lại các hàm, kiểu và catalog trong phần 4–5:

```typescript
const brokenShape: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: 2 }]
};

const shapeCheck = checkOrderShape(brokenShape);
if (shapeCheck.ok ||
    shapeCheck.error.stage !== "STRUCTURE") {
  throw new Error("Phải báo lỗi cấu trúc");
}

const brokenConversion: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: "2.5" }]
};

const conversionCheck = buildQuote(brokenConversion, catalog);
if (conversionCheck.ok ||
    conversionCheck.error.code !== "INVALID_INTEGER_TEXT") {
  throw new Error("Phải báo lỗi chuyển đổi");
}

const emptyQuantity: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: "0" }]
};

const businessCheck = buildQuote(emptyQuantity, catalog);
if (businessCheck.ok ||
    businessCheck.error.code !== "INVALID_QUANTITY") {
  throw new Error("Phải báo lỗi nghiệp vụ");
}

const validQuote = buildQuote(input, catalog);
if (!validQuote.ok || validQuote.value.totalVnd !== 115_000) {
  throw new Error("Báo giá không đúng");
}
```

Kiểm thử này không cần mock HTTP server. Bởi vậy khi lỗi, có thể tìm rõ **công đoạn nào phá hợp đồng**.

### 9.2. Test hợp thành, không chỉ test từng hàm

Một pipeline có thể chứa các hàm đơn lẻ đúng nhưng ghép sai thứ tự. Nên kiểm tra:

- Không gọi giai đoạn sau nếu giai đoạn trước lỗi.
- Tổng tiền cuối đúng với dữ liệu đã kiểm tra.
- SKU rỗng sau trim được từ chối ở công đoạn nghiệp vụ.
- Hai dòng cùng SKU sau chuẩn hóa bị từ chối.
- Đầu vào và snapshot catalog không bị sửa.
- Trường `path` trong lỗi chỉ đúng vị trí payload thô.
- Các phép tính bảo vệ giới hạn số nguyên an toàn.

Với những hàm phù hợp, có thể kiểm tra **thuộc tính** (*property-based testing*): mọi kết quả thành công có `totalVnd` không âm, là số nguyên an toàn; với cùng hai snapshot giống nhau, kết quả bằng nhau; lỗi cấu trúc không dẫn tới gọi catalog.

### 9.3. Logging và tracing: quan sát mà không phá tính thuần

Không nhất thiết phải chèn `console.log` vào mọi hàm domain. Ứng dụng có thể đo thời gian khi gọi từng công đoạn ở tầng điều phối:

```text
trace request
  shape-check: 0.3 ms
  conversion: 0.2 ms
  domain-check: 1.4 ms
  quote: 0.1 ms
  response: 0.2 ms
```

Các con số chỉ để minh họa, không phải kết quả benchmark. Khi ghi log, dùng correlation ID và các mã lỗi ổn định; không ghi nguyên payload chứa thông tin cá nhân hoặc giá nhạy cảm nếu không cần.

Điều này cũng giúp thấy **phần tính toán có thực sự là nút thắt không**, thay vì tối ưu theo cảm giác.

## 10. Hợp thành bất đồng bộ và ranh giới hiệu ứng

Trong ứng dụng thực, không phải dữ liệu nào cũng có sẵn. Có thể cần đọc catalog, cấu hình giá hoặc trạng thái giao hàng. Hãy phân biệt:

- **Phép biến đổi dữ liệu:** xử lý với những giá trị đã được cung cấp.
- **Lớp điều phối I/O:** lấy dữ liệu, xác định phiên bản snapshot, xử lý timeout/ủy quyền rồi gọi phép biến đổi.
- **Lớp lưu/tác động:** ghi kết quả hợp lệ, gửi sự kiện hoặc thông báo.

Một luồng tường minh:

```mermaid
sequenceDiagram
    participant A as API adapter
    participant U as Use case
    participant R as Catalog repository
    participant P as Pure pipeline
    A->>U: Dữ liệu request + actor
    U->>U: Kiểm tra quyền và kích thước đầu vào
    U->>R: Đọc catalog snapshot / phiên bản
    R-->>U: Catalog đã kiểm tra
    U->>P: buildQuote(raw, catalog)
    P-->>U: Result<QuoteDto>
    U-->>A: Báo giá hoặc lỗi
```

Nếu muốn dùng combinator cho hàm bất đồng bộ, có thể định nghĩa `AsyncResult<T> = Promise<Result<T>>` và helper `andThenAsync`, nhưng phải làm rõ lỗi hạ tầng (promise reject) được xử lý ra sao.

Ví dụ về ý tưởng:

```typescript
type AsyncResult<T> = Promise<Result<T>>;

async function andThenAsync<A, B>(
  result: AsyncResult<A>,
  next: (value: A) => AsyncResult<B>
): AsyncResult<B> {
  const resolved = await result;
  if (!resolved.ok) {
    return { ok: false, error: resolved.error };
  }
  return next(resolved.value);
}
```

Helper này chỉ truyền lỗi **được biểu diễn dưới dạng Result**. Nó không bắt exception từ network hay bug. Nếu `result` bị reject, exception vẫn đi ra ngoài để tầng điều phối hoặc middleware phân loại và xử lý.

### 10.1. Có nên chạy các bước song song?

Chỉ chạy song song những bước **độc lập về dữ liệu và tác động**. Ví dụ, lấy catalog và chính sách phí từ hai nguồn không phụ thuộc nhau có thể dùng `Promise.all`; nhưng tính tổng tiền phải đợi những dữ liệu được dùng để tính đã sẵn sàng.

Không cố song song hóa công đoạn `convertOrder` và `validateAndPrice`, vì công đoạn sau cần đầu ra của công đoạn trước. Cũng không thay đổi thứ tự các phép biến đổi có tác động phụ nếu thứ tự mang ý nghĩa nghiệp vụ.

### 10.2. Deadline, retry và idempotency

Nếu lớp điều phối chờ quá lâu:

- Truyền deadline/cancellation tới nơi có thể hỗ trợ.
- Không retry mã lỗi `INVALID_QUANTITY` hay `UNKNOWN_PRODUCT` nếu dữ liệu không đổi.
- Retry lỗi tạm thời phải có backoff và giới hạn số lần.
- Với command ghi dữ liệu, phải có thiết kế idempotency để việc gọi lại không tạo tác động kép.
- Nếu dữ liệu tham chiếu thay đổi theo thời gian, kết quả tính lại có thể khác; cần lưu phiên bản catalog/policy khi hợp đồng yêu cầu khả năng tái hiện.

Hợp thành hàm giúp mô tả **điều kiện chuyển tiếp**, không thay thế chiến lược vận hành của hệ thống phân tán.

## 11. Tối ưu hiệu năng của pipeline: lúc nào dễ đọc và lúc nào tốn kém?

Một pipeline nhiều `map`, `filter` và `reduce` thường rõ nghĩa, nhưng trong JavaScript mỗi lần `map`/`filter` trên mảng thông thường sẽ tạo một mảng kết quả mới. Với dữ liệu nhỏ, chi phí đó thường chấp nhận được. Với hàng triệu phần tử, cần đo.

### 11.1. Các mảng trung gian

```typescript
type MetricRow = Readonly<{
  active: boolean;
  count: number;
  weight: number;
}>;

function totalWeightedActive(rows: ReadonlyArray<MetricRow>): number {
  return rows
    .filter(row => row.active)
    .map(row => row.count * row.weight)
    .reduce((sum, value) => sum + value, 0);
}
```

Nếu có \(N\) dòng, pipeline duyệt nhiều lượt: lọc tạo một mảng con, map tạo mảng các số, reduce lại duyệt mảng số. Độ phức tạp thời gian vẫn là \(O(N)\) nếu số công đoạn cố định, nhưng **số lượt duyệt và lượng cấp phát trung gian** có thể đáng kể.

### 11.2. Fusion: hợp nhất công đoạn trong một vòng lặp

```typescript
function totalWeightedActiveFused(
  rows: ReadonlyArray<MetricRow>
): number {
  let total = 0;

  for (const row of rows) {
    if (!row.active) continue;
    total += row.count * row.weight;
  }

  return total;
}
```

Phiên bản fused có thể không cấp phát các mảng trung gian; tuy nhiên có thể khó tách lỗi và kiểm thử từng bước nếu quy tắc phức tạp. Cần kiểm tra cả tính đúng và benchmark trên dữ liệu đại diện.

**Lưu ý:** đây là ví dụ số học tổng quát, chưa có kiểm tra overflow và precision. Nếu là tiền hoặc số liệu cần chính xác, thêm kiểm tra hoặc dùng biểu diễn phù hợp trong cả hai phiên bản trước khi đánh giá tương đương.

### 11.3. Streaming cho dữ liệu lớn

Với hàng triệu sự kiện, không nhất thiết phải đưa toàn bộ vào một mảng rồi mới xử lý. Một `AsyncIterable` có thể cung cấp từng bản ghi; pipeline chuyển đổi dần và giữ buffer có giới hạn.

```typescript
async function* convertIncomingOrders(
  source: AsyncIterable<unknown>
): AsyncGenerator<Result<NormalizedOrder>> {
  for await (const raw of source) {
    yield andThen(
      checkOrderShape(raw),
      convertOrder
    );
  }
}
```

Hàm generator chứa cơ chế nhận dữ liệu **bất đồng bộ**, không thuần như converter bên trong. Nhưng nó cho phép áp dụng lại chính phép chuyển đổi thuần trên từng phần tử mà không buộc giữ toàn bộ nguồn vào trong RAM.

Ở sản phẩm thật cần quyết định giới hạn queue, concurrency, checkpoint, điều kiện hủy và chiến lược lỗi theo dòng/lô. Streaming không tự giải quyết transaction hay bảo đảm exactly-once.

### 11.4. Batch và quyền sở hữu vùng nhớ

Khi nhiều phần tử dùng chung một nguồn dữ liệu tham chiếu (catalog, policy), đọc nguồn một lần cho cả batch có thể giảm I/O. Nếu các phép tính độc lập và có cùng dữ liệu, có thể xử lý theo lô để giảm overhead.

Trong vòng lặp nóng, **mutation cục bộ** đôi khi hợp lý nếu vùng nhớ có một chủ sở hữu và kết quả chỉ được công bố khi hoàn tất. Ví dụ, builder dùng mảng `lines.push(...)` trong `calculateQuote` là mutation của **mảng mới, chưa chia sẻ**; nó không sửa đầu vào và vẫn giữ đặc tính không có tác động phụ quan sát được.

Không nên hiểu “hàm thuần” đồng nghĩa với “không có phép gán nội bộ”. Điều quan trọng là đầu vào không bị sửa và trạng thái bên ngoài không bị thay đổi.

### 11.5. Locality, SoA, ECS và SIMD

Các kỹ thuật hướng hiệu năng giải quyết những mẫu tải khác với API báo giá nhỏ:

| Kỹ thuật | Khi đáng xem xét | Điều cần đo |
|---|---|---|
| **Projection** | Pipeline chỉ cần vài cột từ bản ghi lớn | Số byte tải, thời gian I/O và deserialize |
| **Structure of Arrays (SoA)** | Quét một vài trường trên hàng triệu bản ghi số | Cache behavior, memory bandwidth, thời gian quét |
| **Data locality** | CPU truy cập dữ liệu theo mẫu tuần tự/lặp lại | Cache miss, thời gian chờ bộ nhớ |
| **Batch processing** | Nhiều phần tử áp dụng cùng thuật toán | Throughput, latency chờ batch, peak memory |
| **SIMD** | Các phép toán số có thể vector hóa | Throughput thực, nền tảng/runtime hỗ trợ |
| **ECS** | Nhiều entity/component và system xử lý theo nhóm | Hiệu quả truy cập component, chi phí quản lý entity |

SoA và ECS không tự động nhanh; SIMD không tự hoạt động vì đổi cách đặt tên hàm. Nếu API đang chờ database 95% thời gian, fusion vài mảng có thể có ít tác động đến latency đầu cuối. Hãy bắt đầu từ tracing, profiling và load test, sau đó mới chọn kỹ thuật.

## 12. Tránh những lỗi thiết kế phổ biến khi ghép pipeline

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Mỗi công đoạn đọc biến toàn cục | Khó tái hiện, khó test | Truyền input, snapshot và chính sách tường minh |
| Dùng ép kiểu thay cho kiểm tra runtime | Dữ liệu sai lọt sâu vào pipeline | Nhận `unknown` ở biên, dùng parser/validator |
| Converter tự “sửa” vi phạm nghiệp vụ | Mất thông tin ý định | Tách chuyển đổi biểu diễn khỏi quyết định miền |
| Đặt `map` cho hàm trả `Result` | Tạo `Result<Result<T>>` hoặc bỏ qua lỗi | Dùng `andThen`/`flatMap` cho hàm có thể thất bại |
| Tiếp tục tính sau lỗi bằng mặc định giả | Che lỗi, báo giá sai | Short-circuit hoặc cấu trúc tích lũy lỗi có hợp đồng |
| Gọi I/O trong hàm tính giá | Kết quả phụ thuộc môi trường | Tách application orchestration khỏi phép biến đổi |
| Tách hàm quá nhỏ, tên không có ý nghĩa | Tăng số lớp nhưng khó đọc hơn | Tách theo hợp đồng/bất biến/mức tái sử dụng |
| Dùng lại use case chỉ để chia sẻ phép tính | Kéo theo quyền, I/O, DTO không liên quan | Tái sử dụng domain function có đầu vào/đầu ra rõ |
| Đảo thứ tự `filter`, `map` tùy tiện | Sai kết quả hoặc làm lộ dòng bị từ chối | Kiểm tra phụ thuộc dữ liệu và quy tắc nghiệp vụ |
| Nhiều mảng trung gian trên dữ liệu rất lớn | Allocation, GC và memory bandwidth tăng | Đo, rồi thử fusion/streaming/chunking |
| Dùng một lỗi chung cho mọi trường hợp | Client không biết sửa gì | Mã lỗi, stage, path ổn định |
| Cho rằng pipeline thuần đảm bảo an toàn ghi | Lost update, ghi trạng thái một phần | Transaction/CAS/idempotency ở biên lưu |

## 13. Quy trình thiết kế một pipeline mới

Khi cần xây một tác vụ xử lý dữ liệu, bạn có thể tiến hành như sau:

1. **Đặt mục tiêu rõ ràng:** từ dữ liệu nào tới kết quả nào, ai sử dụng, kết quả được lưu hay chỉ hiển thị?
2. **Liệt kê ranh giới tin cậy:** dữ liệu thô, dữ liệu đã parse, dữ liệu miền, dữ liệu tham chiếu và dữ liệu đầu ra.
3. **Vẽ sơ đồ các giai đoạn:** mỗi giai đoạn giải quyết một câu hỏi; các giai đoạn sau cần hợp đồng nào từ giai đoạn trước?
4. **Định nghĩa kiểu đầu vào/đầu ra:** phân biệt các biểu diễn và đơn vị đo, tránh dùng một object đa năng cho tất cả bước.
5. **Gắn chiến lược lỗi:** lỗi tại bước nào thì dừng, có gom nhiều lỗi không, cần mã lỗi/path nào?
6. **Tách I/O:** đọc catalog, database, policy ở tầng điều phối; đưa snapshot vào phép biến đổi.
7. **Viết và kiểm thử từng hàm:** có dữ liệu thành công, dữ liệu biên, lỗi và bất biến.
8. **Hợp thành bằng biến rõ nghĩa hoặc combinator:** ưu tiên khả năng lần theo luồng hơn độ ngắn.
9. **Kiểm thử end-to-end hợp đồng:** thứ tự, kết quả, lỗi, quyền, trạng thái và tác động.
10. **Đo rồi tối ưu:** chỉ fusion, batch, streaming, SoA hoặc SIMD khi profiling cho thấy chi phí đáng kể và có cách chứng minh kết quả không đổi.

## 14. Bài tập thực hành

### Bài 1 — hợp thành hàm

Cho ba hàm:

```typescript
const trim = (s: string) => s.trim();
const lower = (s: string) => s.toLowerCase();
const wrap = (s: string) => "[" + s + "]";
```

Hãy dùng `pipe3` để biến `"  HELLO  "` thành `"[hello]"`. Thay đổi thứ tự `wrap` và `trim` có làm kết quả khác không với mọi đầu vào? Cho một ví dụ phản chứng nếu có.

**Gợi ý:** `pipe3("  HELLO  ", trim, lower, wrap)` cho `"[hello]"`. `wrap(trim(" x "))` là `"[x]"`, trong khi `trim(wrap(" x "))` là `"[ x ]"`; vì vậy thứ tự quan trọng.

### Bài 2 — thêm công đoạn giảm giá

Báo giá hiện có `totalVnd`. Hệ thống muốn giảm đúng 10% cho khách có mã khuyến mãi hợp lệ, nhưng quy tắc không cho giảm vượt tiền phải trả.

**Yêu cầu:** xác định **đầu vào**, **chính sách**, **phép biến đổi** và **cách làm tròn** trước khi thêm bước vào pipeline. Viết chữ ký của `applyDiscount(quote, policy): Result<Quote>`. Vì sao không nên chỉ viết `quote.totalVnd * 0.9` trong mọi ngữ cảnh tiền tệ?

**Gợi ý:** phần trăm, đơn vị tiền, rounding, mức tối đa và thời điểm áp dụng thuế cần được định nghĩa rõ. Nên dùng số nguyên hoặc decimal theo chính sách và kiểm tra không âm.

### Bài 3 — phân loại lỗi

Ba request:

- `lines` là chuỗi thay vì mảng;
- `quantityText` là `"1.5"`;
- `quantityText` là `"101"` với quy tắc số lượng tối đa 100.

**Yêu cầu:** cho biết mỗi lỗi xuất hiện ở công đoạn nào và các công đoạn sau có chạy không.

**Gợi ý:** lần lượt `STRUCTURE`, `CONVERSION`, `BUSINESS`. Pipeline ngừng ở công đoạn phát hiện lỗi; công đoạn tiếp theo không nhận dữ liệu chưa hợp lệ.

### Bài 4 — gom lỗi theo bản ghi

Một file có 10.000 đơn hàng; khoảng 50 đơn sai định dạng số lượng. Người dùng muốn biết chính xác những dòng sai mà không từ chối toàn bộ file.

**Yêu cầu:** thiết kế kiểu kết quả chứa `rowIndex`, danh sách dòng được chấp nhận và bị từ chối. Đề xuất cách hạn chế bộ nhớ nếu số dòng tăng lên hàng triệu.

**Gợi ý:** xử lý từng bản ghi như `quoteBatch` và tách kết quả qua `partitionResults`; khi dữ liệu lớn dùng streaming/chunking, giới hạn báo cáo lỗi trong RAM và ghi phần còn lại vào nơi lưu phù hợp.

### Bài 5 — tối ưu pipeline mảng

Một pipeline làm `filter → map → reduce` trên hai triệu dòng, mỗi dòng chỉ có vài trường số. Profiler cho thấy allocation và GC chiếm 35% thời gian.

**Yêu cầu:** viết một vòng lặp fused giữ nguyên điều kiện lọc và phép cộng. Cần benchmark và test gì để xác nhận thay đổi tốt hơn?

**Gợi ý:** kiểm tra kết quả với mảng rỗng, dữ liệu biên và cùng precision; đo throughput, allocation, peak memory và thời gian theo phân bố, không chỉ một lần chạy.

### Bài 6 — tránh tác động ngoài trong domain

`calculateQuote` hiện gọi `Date.now()` để lấy thời điểm khuyến mãi và gọi `fetch(...)` để lấy bảng giá.

**Yêu cầu:** thiết kế lại hợp đồng để phép tính có thể kiểm thử bằng dữ liệu cố định.

**Gợi ý:** application service lấy thời gian/snapshot chính sách một lần rồi truyền `nowMs` và `policy` vào hàm; nếu chúng thay đổi theo thời gian, ghi lại phiên bản hoặc thời điểm áp dụng trong kết quả khi cần tái hiện.

### Bài 7 — kiểm thử thứ tự và quyền ghi

Một pipeline cập nhật dữ liệu hồ sơ có hai công đoạn: chuẩn hóa tên và ghi database. Một thành phần gọi nhầm `save` trước khi dữ liệu vượt qua kiểm tra nghiệp vụ.

**Yêu cầu:** vẽ lại thứ tự hợp lệ, chỉ rõ bước nào là hàm thuần, bước nào là I/O và làm sao tránh ghi trạng thái một phần.

**Gợi ý:** parse → normalize → validate → build next state → save theo transaction hoặc version check. Trong thất bại thuần, chưa có thao tác ghi nào được thực hiện.

## 15. Tổng kết

**Hợp thành các phép biến đổi nhỏ thành quy trình xử lý** là cách xây dựng luồng dữ liệu có thể hiểu theo từng giai đoạn. Mỗi hàm nhận dữ liệu đúng hợp đồng, thực hiện một bước có nghĩa và trả về dữ liệu mới hoặc lỗi có cấu trúc; các hàm được ghép theo thứ tự phụ thuộc dữ liệu.

Trong Data-Oriented Programming, phương pháp này làm rõ điều gì đang được kiểm tra, chuyển đổi và tính toán, đồng thời giúp **giảm trạng thái biến đổi ngầm** và tách các phép xử lý khỏi nơi đọc/ghi dữ liệu. Các helper như `pipe`, `mapResult` và `andThen` hỗ trợ diễn đạt luồng thành công/lỗi, nhưng **không thay thế bất biến nghiệp vụ, quyền truy cập, tính nhất quán hoặc xử lý hạ tầng**.

Đối với dữ liệu lớn, tính dễ đọc và hiệu năng cần được cân bằng: giảm mảng trung gian, xử lý theo lô, streaming hoặc cải thiện locality/SoA/SIMD khi phép đo chứng minh lợi ích. Mục tiêu cuối cùng không phải có nhiều bước nhất hay ít dòng code nhất, mà là **một pipeline đúng, quan sát được, kiểm thử được và phù hợp với kích thước dữ liệu thực tế**.
