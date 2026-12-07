# Thiết kế kiểu lỗi có cấu trúc và giữ thông tin nghiệp vụ

Trong lập trình hàm (*functional programming*), lỗi **không nhất thiết là một ngoại lệ làm gián đoạn luồng thực thi**. Với những thất bại có thể dự đoán — dữ liệu không hợp lệ, hàng không đủ tồn kho, tài nguyên không tồn tại, thao tác bị từ chối do trạng thái nghiệp vụ — ta có thể biểu diễn chúng như **giá trị có kiểu**. Cách thiết kế này giúp người gọi biết *vì sao* một phép tính thất bại, lựa chọn hướng xử lý phù hợp và tránh làm mất thông tin khi kết hợp nhiều hàm.

Bài thuộc chương **Lỗi và giá trị thiếu** trong module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là **thiết kế kiểu lỗi có cấu trúc và bảo toàn ý nghĩa nghiệp vụ**. Những kiến thức về hàm thuần, dữ liệu bất biến, hợp thành, Functor/Monad và tác dụng phụ sẽ được vận dụng để xây một luồng kiểm tra đơn hàng có thể đọc, kiểm thử và mở rộng.

Sau bài này, người học có thể:

- Phân biệt **lỗi nghiệp vụ dự kiến**, **lỗi hạ tầng**, **giá trị vắng mặt** và **lỗi lập trình**.
- Thiết kế **kiểu tổng có nhãn** (*discriminated union*) để mã hóa các loại lỗi cùng dữ liệu cần thiết.
- Dùng `Result<T, E>` để nối phép tính mà không che giấu nguyên nhân lỗi; phân biệt `map`, `flatMap`, `mapError` và tích lũy lỗi bằng Validation.
- Giữ **mã lỗi ổn định, trường dữ liệu ngữ cảnh, nguyên nhân gốc và khả năng xử lý** khi chuyển lỗi giữa tầng domain, application, adapter, HTTP/UI.
- Kiểm thử các trường hợp thành công/thất bại, xử lý hết các nhánh lỗi và cân nhắc bảo mật thông tin khi hiển thị hoặc ghi log.

## 1. Vì sao một chuỗi thông báo lỗi là chưa đủ?

Một ứng dụng đặt hàng có thể thất bại vì nhiều lý do:

```text
"Dữ liệu không hợp lệ"
"Không đủ hàng"
"Dịch vụ kho không phản hồi"
"Giá đã thay đổi"
```

Nếu mọi hàm chỉ trả một `string`, người gọi phải **đoán lỗi qua nội dung văn bản**:

```ts
function decideByMessage(message: string): string {
  if (message.includes("Không đủ hàng")) {
    return "SHOW_STOCK_WARNING";
  }
  return "SHOW_GENERIC_ERROR";
}
```

Cách này dễ hỏng khi đổi ngôn ngữ, viết lại câu thông báo hoặc có hai lỗi chứa từ tương tự. Hơn nữa chuỗi văn bản không buộc người tạo lỗi cung cấp các chi tiết như mã sản phẩm, số lượng yêu cầu, số lượng còn lại hoặc dịch vụ gặp sự cố.

Thay vào đó, mô hình hóa lỗi bằng **dữ liệu có cấu trúc**:

```ts
type OutOfStockError = Readonly<{
  kind: "out_of_stock";
  sku: string;
  requested: number;
  available: number;
}>;

const error: OutOfStockError = {
  kind: "out_of_stock",
  sku: "PEN-01",
  requested: 6,
  available: 2
};
```

Mã `out_of_stock` cho biết **loại lỗi**; các trường còn lại bảo toàn **sự kiện nghiệp vụ cần thiết** để phản hồi, ghi nhận hoặc đưa ra đề xuất.

| Cách biểu diễn | Người gọi biết gì? | Điểm yếu / điểm mạnh |
| --- | --- | --- |
| `false` | Có thất bại | Không biết lý do, vị trí hoặc cách xử lý |
| `null`/`undefined` | Không có giá trị | Phù hợp với “không có”, nhưng không diễn đạt đủ nhiều loại lỗi |
| Một chuỗi bất kỳ | Có lời mô tả | Khó xử lý tự động, dễ phụ thuộc ngôn ngữ và câu chữ |
| `Error` chung | Có thông báo/stack trong runtime | Không buộc mã hóa trường nghiệp vụ hoặc phân biệt các biến thể |
| **Kiểu lỗi có nhãn** | Có mã ổn định và dữ liệu theo biến thể | Dễ kiểm tra kiểu, phân nhánh, kiểm thử và dịch sang nhiều giao diện |

**Lưu ý:** `Error` của JavaScript vẫn hữu ích cho **lỗi bất thường, stack trace và nguyên nhân kỹ thuật**. Mục tiêu không phải xóa mọi ngoại lệ, mà là biến những thất bại **nằm trong hợp đồng nghiệp vụ** thành dữ liệu tường minh.

## 2. Phân loại đúng trước khi đặt kiểu

Một thiết kế lỗi tốt bắt đầu bằng câu hỏi: **Thất bại này thuộc bản chất nào và ai có thể xử lý?**

### 2.1. Giá trị vắng mặt bình thường

Ví dụ người dùng chưa nhập biệt danh, bản ghi có trường mô tả tùy chọn hoặc truy vấn không bắt buộc có kết quả. Nếu **sự vắng mặt không phải một lỗi**, `Option<T>` hoặc một kiểu optional có thể phù hợp:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

type Profile = Readonly<{
  displayName: Option<string>;
}>;
```

`None` nói “không có giá trị”, không tự suy ra “dữ liệu sai” hay “dịch vụ hỏng”.

### 2.2. Lỗi nghiệp vụ dự kiến

Ví dụ số lượng đặt vượt tồn kho, mã giảm giá đã hết hạn hoặc trạng thái đơn không cho phép hủy. Người dùng hoặc ứng dụng thường có thể **chọn một hành động phục hồi cụ thể**.

Đây là ứng viên tốt cho `Result<T, DomainError>`.

### 2.3. Lỗi hạ tầng hoặc tích hợp

Ví dụ timeout khi gọi kho hàng, mất kết nối, hệ thống phụ trợ không khả dụng, dữ liệu từ đối tác sai hợp đồng. Chúng thường cần **ghi log, thử lại có điều kiện, hoặc phản hồi tạm thời không khả dụng**. Không được gán nhầm lỗi mạng thành “không tồn tại sản phẩm”.

### 2.4. Lỗi lập trình / bất biến nội bộ bị phá vỡ

Ví dụ thao tác trên `undefined` ngoài dự kiến, giả định bất biến bị vi phạm hoặc một nhánh mã không thể xảy ra bị kích hoạt. Không nên biến mọi lỗi lập trình thành một `Err("INVALID_INPUT")`, vì như vậy sẽ che khuất nguyên nhân cần sửa.

| Loại tình huống | Ví dụ | Hình thức ưu tiên (tùy hợp đồng) |
| --- | --- | --- |
| Vắng mặt hợp lệ | Chưa có ảnh đại diện | `Option<Image>` |
| Lỗi xác thực dữ liệu | Số lượng phải dương | `Result<Quantity, ValidationError>` |
| Từ chối nghiệp vụ | Không đủ hàng | `Result<Order, OutOfStockError>` |
| Lỗi tích hợp dự kiến | Kho không phản hồi | `Result<Inventory, InventoryServiceError>` |
| Lỗi lập trình bất ngờ | Truy cập thuộc tính trên `undefined` | Ngoại lệ / fail-fast + giám sát, không ngụy trang thành lỗi nghiệp vụ |

**Không có quy tắc duy nhất** cho mọi hệ thống. Chẳng hạn “không tìm thấy” có thể là `Option`, `Result<_, NotFound>` hoặc một kết quả HTTP 404, tùy **ngữ cảnh** và yêu cầu của người gọi.

## 3. Dùng `Result<T, E>` làm hợp đồng đầu ra

`Result` cho phép mô tả rõ **hai khả năng**:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;
```

Hàm tạo giá trị:

```ts
const ok = <T, E>(value: T): Result<T, E> => ({
  ok: true,
  value
});

const err = <T, E>(error: E): Result<T, E> => ({
  ok: false,
  error
});
```

Có thể tạo một số lỗi có kiểu:

```ts
type QuantityError =
  | Readonly<{ kind: "not_integer"; raw: string }>
  | Readonly<{
      kind: "out_of_range";
      min: number;
      max: number;
      received: number;
    }>;

function parseQuantity(
  raw: string
): Result<number, QuantityError> {
  const text = raw.trim();

  if (!/^[0-9]+$/.test(text)) {
    return err<number, QuantityError>({
      kind: "not_integer",
      raw: text
    });
  }

  const quantity = Number(text);

  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > 100
  ) {
    return err<number, QuantityError>({
      kind: "out_of_range",
      min: 1,
      max: 100,
      received: quantity
    });
  }

  return ok<number, QuantityError>(quantity);
}
```

Kết quả:

```ts
parseQuantity("4");
// { ok: true, value: 4 }

parseQuantity("abc");
// { ok: false, error: { kind: "not_integer", raw: "abc" } }

parseQuantity("250");
// { ok: false, error: {
//   kind: "out_of_range", min: 1, max: 100, received: 250
// } }
```

Ở đây lỗi có **hai biến thể khác nhau**, với thông tin riêng cho từng trường hợp. Người gọi không cần so sánh chuỗi thông báo được viết cho con người.

**Bảo mật:** trường `raw` trong ví dụ phù hợp để giải thích đầu vào số lượng đơn giản; **không nên mặc định lưu nguyên văn** token xác thực, mật khẩu, thông tin thanh toán hoặc dữ liệu cá nhân nhạy cảm vào lỗi hay log. Khi cần nhận diện giá trị đầu vào, hãy cân nhắc dữ liệu tối thiểu, mã tham chiếu hoặc thông tin đã lược bỏ.

### Vì sao `Readonly` có mặt trong kiểu?

`Readonly<{...}>` hỗ trợ ngăn **gán lại thuộc tính ở mức kiểm tra TypeScript**. Trong tư duy FP, lỗi được xem là **một giá trị đã ghi nhận sự kiện**, không phải trạng thái có thể tùy ý sửa từ nhiều nơi:

```ts
const result = parseQuantity("250");

if (!result.ok) {
  // result.error.kind = "not_integer";
  // TypeScript báo lỗi: không được gán cho thuộc tính readonly.
}
```

Tuy nhiên `Readonly` **không đóng băng đối tượng khi chạy** và **không mặc định là deep immutable**. Với mảng chi tiết lỗi hoặc các đối tượng lồng nhau, cần có chính sách bất biến tương ứng.

## 4. Thiết kế *error taxonomy* dựa trên thông tin cần bảo toàn

Một lỗi có cấu trúc tốt nên trả lời rõ những câu hỏi nghiệp vụ:

1. **Loại thất bại là gì?** Mã/biến thể ổn định, độc lập với ngôn ngữ hiển thị.
2. **Phạm vi tác động ở đâu?** Trường nhập liệu, thực thể, mã sản phẩm, bước xử lý.
3. **Thông tin gì giúp người gọi ra quyết định?** Giới hạn, số lượng có sẵn, trạng thái hiện tại, điều kiện cần sửa.
4. **Ai chịu trách nhiệm xử lý?** Người dùng sửa đầu vào, application chuyển luồng, hệ thống thử lại, hay vận hành điều tra.
5. **Thông tin gì không được đưa ra công khai?** Bí mật truy cập, chi tiết hạ tầng, stack, dữ liệu nhạy cảm.

Ví dụ một tập lỗi domain cho đặt hàng:

```ts
type ValidationIssue =
  | Readonly<{
      field: "sku";
      code: "REQUIRED";
    }>
  | Readonly<{
      field: "quantity";
      code: "INVALID_POSITIVE_INTEGER";
    }>
  | Readonly<{
      field: "quantity";
      code: "MAX_EXCEEDED";
      max: number;
    }>;

type DomainError =
  | Readonly<{
      kind: "validation";
      issues: readonly ValidationIssue[];
    }>
  | Readonly<{
      kind: "out_of_stock";
      sku: string;
      requested: number;
      available: number;
    }>
  | Readonly<{
      kind: "price_changed";
      sku: string;
      expectedCents: number;
      actualCents: number;
    }>;
```

Lỗi hạ tầng được mô hình hóa riêng:

```ts
type InfrastructureError =
  | Readonly<{
      kind: "inventory_timeout";
      service: "inventory";
      operation: "read_stock";
    }>
  | Readonly<{
      kind: "inventory_unavailable";
      service: "inventory";
      operation: "read_stock";
    }>;

type AppError = DomainError | InfrastructureError;
```

**Vì sao dùng union thay cho một đối tượng có nhiều trường optional?** Cách viết dưới đây dễ tạo các trạng thái vô nghĩa:

```ts
type WeakError = {
  kind: string;
  sku?: string;
  requested?: number;
  available?: number;
  message?: string;
};
```

Nó cho phép `kind: "out_of_stock"` mà **không có `requested` hoặc `available`**. Ngược lại, union có nhãn yêu cầu mỗi biến thể có đúng các trường quan trọng của nó, giúp loại bỏ nhiều lỗi thiết kế ngay khi biên dịch.

### Đừng biến mỗi tình huống nhỏ thành một kiểu rời rạc khó dùng

Nếu mã lỗi quá thô, ta mất dữ liệu; nếu quá chi tiết, người gọi phải biết hàng trăm biến thể và liên tục cập nhật. Một nguyên tắc là chỉ tạo **biến thể riêng khi cách xử lý hoặc hợp đồng thông tin khác nhau đáng kể**.

Ví dụ có thể gộp nhiều vấn đề một trường vào `validation` với mảng `issues`, trong khi `out_of_stock` và `price_changed` nên có biến thể riêng vì dẫn đến **hành động nghiệp vụ khác nhau**.

## 5. Một case study xuyên suốt: kiểm tra đơn hàng

Ta xây phần lõi xử lý đơn hàng bằng dữ liệu bất biến và các hàm thuần. Giả sử giao diện gửi `sku` và `quantity` dưới dạng chuỗi.

```ts
type RawOrder = Readonly<{
  sku: string;
  quantity: string;
}>;

type OrderDraft = Readonly<{
  sku: string;
  quantity: number;
}>;

type ValidationError = Extract<
  DomainError,
  { kind: "validation" }
>;
```

Hàm kiểm tra có thể **thu thập các lỗi độc lập**:

```ts
function validateOrder(
  input: RawOrder
): Result<OrderDraft, ValidationError> {
  const sku = input.sku.trim();
  const rawQuantity = input.quantity.trim();
  const issues: ValidationIssue[] = [];

  if (sku.length === 0) {
    issues.push({ field: "sku", code: "REQUIRED" });
  }

  const syntacticallyValid = /^[0-9]+$/.test(rawQuantity);
  const quantity = syntacticallyValid
    ? Number(rawQuantity)
    : NaN;

  if (!syntacticallyValid || !Number.isSafeInteger(quantity) || quantity < 1) {
    issues.push({
      field: "quantity",
      code: "INVALID_POSITIVE_INTEGER"
    });
  } else if (quantity > 100) {
    issues.push({
      field: "quantity",
      code: "MAX_EXCEEDED",
      max: 100
    });
  }

  if (issues.length > 0) {
    return err<OrderDraft, ValidationError>({
      kind: "validation",
      issues
    });
  }

  return ok<OrderDraft, ValidationError>({
    sku,
    quantity
  });
}
```

Một số ví dụ:

```ts
validateOrder({ sku: "PEN-01", quantity: "3" });
// Ok({ sku: "PEN-01", quantity: 3 })

validateOrder({ sku: " ", quantity: "0" });
// Err({ kind: "validation", issues: [
//   { field: "sku", code: "REQUIRED" },
//   { field: "quantity", code: "INVALID_POSITIVE_INTEGER" }
// ] })

validateOrder({ sku: "PEN-01", quantity: "101" });
// Err({ kind: "validation", issues: [
//   { field: "quantity", code: "MAX_EXCEEDED", max: 100 }
// ] })
```

**Điểm quan trọng:** lỗi được trả **cùng dữ liệu cấu trúc** mà giao diện có thể dùng để đánh dấu từng trường. Hàm không ghép một câu “Bạn nhập sai” làm kết quả duy nhất.

`validateOrder` là một hàm thuần trong phạm vi dữ liệu đầu vào chuẩn và các phép JavaScript đã dùng. Nó không gọi DB/API, không thay đổi `input` và không ghi log. Dữ liệu từ JSON hoặc nguồn bên ngoài cần được **xác thực cấu trúc trước** khi truyền vào hàm có chữ ký `RawOrder`; TypeScript không tự kiểm tra JSON khi chạy.

## 6. Giữ thông tin nghiệp vụ khi kiểm tra tồn kho

Giả sử một cổng kho cung cấp thông tin đã lấy được:

```ts
type StockSnapshot = Readonly<{
  sku: string;
  available: number;
  unitPriceCents: number;
}>;

type AcceptedOrder = Readonly<{
  sku: string;
  quantity: number;
  totalCents: number;
}>;

type StockError = Extract<
  DomainError,
  { kind: "out_of_stock" }
>;
```

Tách bước nghiệp vụ thành hàm thuần:

```ts
function checkStock(
  draft: OrderDraft,
  stock: StockSnapshot
): Result<AcceptedOrder, StockError> {
  if (draft.quantity > stock.available) {
    return err<AcceptedOrder, StockError>({
      kind: "out_of_stock",
      sku: draft.sku,
      requested: draft.quantity,
      available: stock.available
    });
  }

  return ok<AcceptedOrder, StockError>({
    sku: draft.sku,
    quantity: draft.quantity,
    totalCents: draft.quantity * stock.unitPriceCents
  });
}
```

Hàm trả về lỗi:

```ts
checkStock(
  { sku: "PEN-01", quantity: 6 },
  { sku: "PEN-01", available: 2, unitPriceCents: 3000 }
);

// Err({
//   kind: "out_of_stock",
//   sku: "PEN-01",
//   requested: 6,
//   available: 2
// })
```

Thông tin `requested` và `available` giúp giao diện hiển thị “Bạn đặt 6, hiện còn 2” hoặc đề xuất giảm số lượng. Nếu chỉ trả `Err("Không đủ hàng")`, caller phải **gọi lại kho** để lấy số lượng còn lại hoặc đoán cách phục hồi.

**Các giả định cần nói rõ:** ví dụ này coi `StockSnapshot` đã được xác thực và khớp với `draft.sku`. Trong hệ thống thực tế còn cần bảo đảm tính nhất quán của snapshot, giá trị tiền tệ là số nguyên đơn vị nhỏ nhất, và chống trường hợp tồn kho thay đổi giữa lúc kiểm tra và lúc ghi đơn. Một kết quả `Ok` từ `checkStock` **không tự thực hiện giữ hàng hay giao dịch**.

### Không lấy dữ liệu vận hành làm dữ liệu nghiệp vụ nếu chưa kiểm tra

Thực tế `stock.available` có thể là số âm do lỗi tích hợp hoặc `unitPriceCents` là `NaN`. Đây là **dữ liệu hạ tầng không hợp lệ**, không nên quy thành “khách đặt quá nhiều” một cách vô thức.

Trước khi chạy `checkStock`, adapter hoặc ranh giới ứng dụng nên kiểm tra:

```ts
function isStockSnapshot(value: unknown): value is StockSnapshot {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const record = value as Record<string, unknown>;

  return typeof record.sku === "string" &&
    typeof record.available === "number" &&
    Number.isSafeInteger(record.available) &&
    record.available >= 0 &&
    typeof record.unitPriceCents === "number" &&
    Number.isSafeInteger(record.unitPriceCents) &&
    record.unitPriceCents >= 0;
}
```

Đây là ví dụ kiểm tra cấu trúc **một phần**. Nếu có yêu cầu giá khác 0, giới hạn giá, chuẩn mã sản phẩm, đơn vị tiền, hoặc đồng bộ `stock.sku === draft.sku`, phải bổ sung vào hợp đồng. Loại lỗi khi snapshot không đạt điều kiện nên thể hiện **sai dữ liệu tích hợp** hoặc được xử lý ở ranh giới kỹ thuật thích hợp, không âm thầm tạo lỗi `out_of_stock`.

## 7. Phân biệt `map`, `flatMap` và `mapError` trên `Result`

Một pipeline tốt không mất lỗi đã có khi nối phép tính.

### `map`: biến đổi giá trị thành công

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  return result.ok
    ? ok<B, E>(transform(result.value))
    : err<B, E>(result.error);
}
```

Nếu đã `Err(e)`, `map` giữ **cùng lỗi `e`**; callback không chạy. Nếu `Ok(a)`, callback nhận `a` và trả về giá trị mới.

### `flatMap`: nối bước có thể thất bại

```ts
function flatMapResult<A, B, E>(
  result: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return result.ok
    ? next(result.value)
    : err<B, E>(result.error);
}
```

`flatMap` làm việc với callback `A → Result<B,E>` và **không tạo** `Result<Result<B,E>,E>`. Các lỗi phát sinh từ bước trước và bước sau đều được đưa qua cùng kiểu `E`.

### `mapError`: chuyển kiểu lỗi một cách có ý thức

```ts
function mapError<A, E1, E2>(
  result: Result<A, E1>,
  convert: (error: E1) => E2
): Result<A, E2> {
  return result.ok
    ? ok<A, E2>(result.value)
    : err<A, E2>(convert(result.error));
}
```

Phép này **không sửa dữ liệu thành công**; nó chỉ thay thế **cách biểu diễn lỗi** theo hàm chuyển đổi.

Ví dụ đưa lỗi số lượng sang lỗi xác thực của ứng dụng:

```ts
function toValidationError(
  issue: QuantityError
): ValidationError {
  if (issue.kind === "not_integer") {
    return {
      kind: "validation",
      issues: [{ field: "quantity", code: "INVALID_POSITIVE_INTEGER" }]
    };
  }

  if (issue.received < issue.min) {
    return {
      kind: "validation",
      issues: [{ field: "quantity", code: "INVALID_POSITIVE_INTEGER" }]
    };
  }

  return {
    kind: "validation",
    issues: [{
      field: "quantity",
      code: "MAX_EXCEEDED",
      max: issue.max
    }]
  };
}

const normalized = mapError(
  parseQuantity("250"),
  toValidationError
);
```

**Đánh đổi:** việc chuyển lỗi trên có thể làm mất trường `raw` ở lỗi cũ. Đây là lựa chọn **có chủ đích** vì dữ liệu raw không cần lộ ra ở error contract này. Nếu thông tin có giá trị cho điều tra, có thể giữ nó ở **diagnostic event nội bộ** với mức bảo mật phù hợp, thay vì cố đưa tất cả trường kỹ thuật vào lỗi công khai.

### Khi bước sau có kiểu lỗi khác

`flatMapResult` phía trên yêu cầu hai bước dùng cùng `E`. Trong TypeScript, khi hai hàm trả **hai kiểu lỗi khác nhau**, ta có thể chuẩn hóa mỗi lỗi thành `AppError` trước khi nối, hoặc định nghĩa biến thể `flatMap` trả union `E1 | E2`. Cả hai phải **giữ nguyên khả năng nhận diện** từng trường hợp.

```ts
function flatMapUnion<A, B, E1, E2>(
  source: Result<A, E1>,
  next: (value: A) => Result<B, E2>
): Result<B, E1 | E2> {
  if (!source.ok) {
    return err<B, E1 | E2>(source.error);
  }
  return next(source.value);
}
```

Với các mã lỗi độc lập, union được giữ đến nơi cần chọn chính sách. Việc gộp tất cả thành `"FAILED"` ngay từ bước đầu sẽ làm mất khả năng xử lý nghiệp vụ ở tầng cao hơn.

## 8. Tích lũy nhiều lỗi độc lập và dừng khi có phụ thuộc

Có hai tình huống khác nhau:

- **Kiểm tra độc lập:** tên và số lượng đều có thể kiểm tra ngay, nên người dùng muốn biết **tất cả lỗi một lần**.
- **Kiểm tra phụ thuộc:** chỉ có thể tra tồn kho sau khi biết `sku` và `quantity` hợp lệ; khi đó nên **nối tuần tự**.

Sơ đồ:

```mermaid
flowchart TD
    A["RawOrder"] --> B["Kiểm tra SKU"]
    A --> C["Kiểm tra quantity"]
    B --> D["Gom vấn đề Validation"]
    C --> D
    D --> E{"Đã hợp lệ?"}
    E -->|Không| F["Err(validation issues)"]
    E -->|Có| G["OrderDraft"]
    G --> H["Đọc snapshot tồn kho"]
    H --> I["Kiểm tra stock và giá"]
    I --> J["Ok hoặc DomainError"]
```

Phần `validateOrder` đã dùng mảng `issues` để gom lỗi. Mặt khái niệm, đây là đặc điểm **Applicative Validation**: kết hợp các bước độc lập và **tích lũy** thông tin lỗi qua phép kết hợp nhất quán.

Ngược lại, `Result` fail-fast cùng `flatMap` thường **ngừng tiến hành bước phụ thuộc tiếp theo** ngay khi nhận `Err`. Hai cách không mâu thuẫn: một ứng dụng có thể **tích lũy lỗi tại bước kiểm tra input**, rồi dùng **flatMap** để điều phối các bước cần kết quả từ trước.

**Đừng đồng nhất “trả lỗi đầu tiên” với “chỉ chạy bước đầu tiên”:** trong JavaScript, khi truyền các kết quả đã tính sẵn vào `map2`, biểu thức tạo các đối số đã được đánh giá trước khi vào `map2`. Muốn tránh thực thi một phép tính có chi phí/I/O sau lỗi, phải dùng callback/thunk hoặc điều phối cho phép dừng thật sự.

## 9. Bảo toàn nguyên nhân gốc qua các tầng hệ thống

Một ứng dụng thường có nhiều tầng:

```text
Domain:     out_of_stock, price_changed, validation
Application: điều phối phép tính, quyết định hướng xử lý
Adapter:    timeout, connection_lost, bad_remote_response
Transport:  HTTP status, response body, UI notification
```

Khi chuyển đổi một lỗi, mục tiêu không phải **sao chép mọi dữ liệu**, mà là **giữ những thông tin cần thiết cho quyết định tiếp theo**.

### Giữ trường nghiệp vụ khi nâng lỗi

Ví dụ tạo lỗi application từ lỗi domain bằng một wrapper giữ nguyên `domainError`:

```ts
type ApplicationFailure =
  | Readonly<{
      kind: "domain_failure";
      domainError: DomainError;
    }>
  | Readonly<{
      kind: "dependency_failure";
      dependency: "inventory";
      operation: "read_stock";
      causeCode: "TIMEOUT" | "UNAVAILABLE" | "BAD_RESPONSE";
    }>;

const liftDomainError = (
  error: DomainError
): ApplicationFailure => ({
  kind: "domain_failure",
  domainError: error
});
```

`domainError` được giữ để tầng application vẫn biết `out_of_stock` hay `price_changed`, thay vì biến mọi tình huống thành `"BUSINESS_ERROR"`.

### Giữ nguyên nhân kỹ thuật mà không lộ chi tiết

Giả sử adapter phát hiện lỗi gọi dịch vụ kho:

```ts
type InventoryFailure = Readonly<{
  kind: "inventory_timeout";
  operation: "read_stock";
}>;

const toApplicationFailure = (
  error: InventoryFailure
): ApplicationFailure => ({
  kind: "dependency_failure",
  dependency: "inventory",
  operation: error.operation,
  causeCode: "TIMEOUT"
});
```

Thông tin kỹ thuật như stack trace, tên máy chủ nội bộ, đường dẫn kết nối hoặc request body **không cần nằm trong `ApplicationFailure` trả cho client**. Tùy hệ thống, thông tin điều tra có thể được ghi vào kênh telemetry nội bộ với chính sách quyền truy cập và lưu giữ phù hợp.

Một cấu trúc như sau giúp phân biệt **giải thích cho người dùng** với **chẩn đoán cho vận hành**:

```text
DomainError / ApplicationFailure
      |
      +--> Public error response: mã + chi tiết an toàn
      |
      +--> Internal diagnostic event: traceId + cause + metadata kỹ thuật
```

Khi ghi log, **traceId/correlationId** đóng vai trò liên kết phản hồi với sự kiện nội bộ. Cần sinh/quản lý mã này ở ranh giới yêu cầu hoặc qua hạ tầng tracing; **không dùng mã đó làm thông tin thay thế mọi dữ kiện nghiệp vụ**.

### Chuỗi `cause` có nên là dữ liệu lỗi không?

Với ngoại lệ JavaScript, `Error` có thể mang thông tin `cause`. Điều này hữu ích ở adapter:

```ts
async function readExternalData(): Promise<string> {
  try {
    return await Promise.reject(new Error("network unavailable"));
  } catch (cause: unknown) {
    // Giữ cause để tầng kỹ thuật có thể điều tra.
    throw new Error("Failed to read external data", { cause });
  }
}
```

Ví dụ này minh họa **ngoại lệ và nguyên nhân kỹ thuật**, không phải hàm thuần và không phải API domain theo kiểu `Result`. Khi cần chuyển sang `Result`, hãy bắt lỗi tại **ranh giới I/O**, gán mã kỹ thuật phù hợp và ghi nhận nguyên nhân cho hệ thống giám sát. Không tự chuyển một ngoại lệ bất kỳ thành `"NOT_FOUND"`.

**Không phải mọi `Error` đều an toàn để serialize:** thông báo và stack có thể chứa dữ liệu nhạy cảm; không gửi nguyên văn cho client.

## 10. Ranh giới ngoại lệ: từ `unknown` sang lỗi có kiểu

Hàm gọi mạng hoặc đọc file có thể ném lỗi hay trả Promise bị từ chối. Một nguyên tắc an toàn là **bắt tại ranh giới có trách nhiệm**, xác định điều có thể khẳng định, rồi chuyển về kiểu lỗi application.

Ví dụ giao diện adapter nhận một hàm đọc kho đã được cung cấp:

```ts
type Inventory = StockSnapshot;

type InventoryReadError =
  | Readonly<{ kind: "inventory_unavailable" }>
  | Readonly<{ kind: "inventory_bad_response" }>;

async function loadInventory(
  sku: string,
  fetchRaw: (sku: string) => Promise<unknown>
): Promise<Result<Inventory, InventoryReadError>> {
  let raw: unknown;

  try {
    raw = await fetchRaw(sku);
  } catch (_cause: unknown) {
    // Không khẳng định mọi exception đều là timeout nếu không có tín hiệu.
    return err<Inventory, InventoryReadError>({
      kind: "inventory_unavailable"
    });
  }

  if (!isStockSnapshot(raw)) {
    return err<Inventory, InventoryReadError>({
      kind: "inventory_bad_response"
    });
  }

  if (raw.sku !== sku) {
    return err<Inventory, InventoryReadError>({
      kind: "inventory_bad_response"
    });
  }

  return ok<Inventory, InventoryReadError>(raw);
}
```

Ở đây:

- `fetchRaw` được injection nên adapter dễ kiểm thử bằng stub.
- Kết quả ngoài được coi là `unknown` đến khi kiểm tra.
- Exception không có thông tin xác đáng về loại lỗi được chuyển thành **`inventory_unavailable`**, không tự gắn nhãn `timeout` hoặc `not_found`.
- Dữ liệu sai cấu trúc hoặc không khớp SKU được báo riêng là **`inventory_bad_response`**.
- Việc ghi log nội bộ và bảo toàn `cause` có thể do wrapper/telemetry ở tầng khác đảm nhiệm.

**Giới hạn:** ví dụ chưa phân biệt timeout với các dạng unavailable bằng mã lỗi đặc thù của client, chưa áp dụng retry/hủy, và chưa kiểm chứng mọi quy tắc giá/tồn kho. Khi triển khai thật, cần xác định tín hiệu đáng tin để phân loại, giới hạn thời gian và chính sách nhận dữ liệu.

**Quan trọng:** `Promise<Result<...>>` không bảo đảm hàm luôn hoàn tất. Nếu Promise bị treo hoặc có lỗi trước/ngoài phần `try`, vẫn có nguy cơ không nhận được kết quả. Kiểu đầu ra cho biết cách **biểu diễn những trường hợp đã mô hình hóa**, không phải một chứng minh tổng quát về tính toàn phần.

## 11. Phân nhánh lỗi đầy đủ bằng `never`

Một lợi thế lớn của discriminated union là trình biên dịch có thể hỗ trợ kiểm tra **đã xử lý hết các biến thể** hay chưa.

```ts
function assertNever(value: never): never {
  throw new Error(`Unexpected variant: ${String(value)}`);
}
```

Với kiểu `DomainError`, ta có thể dựng **mã hành động** mà giao diện cần:

```ts
type RecoveryAction =
  | "FIX_INPUT"
  | "REDUCE_QUANTITY"
  | "CONFIRM_NEW_PRICE";

function chooseRecovery(error: DomainError): RecoveryAction {
  switch (error.kind) {
    case "validation":
      return "FIX_INPUT";

    case "out_of_stock":
      return "REDUCE_QUANTITY";

    case "price_changed":
      return "CONFIRM_NEW_PRICE";

    default:
      return assertNever(error);
  }
}
```

Nếu sau này thêm một nhánh `coupon_expired` vào `DomainError`, TypeScript có thể báo lỗi tại `assertNever(error)` cho tới khi code bổ sung chính sách xử lý nhánh mới.

### Exhaustiveness không thay thế kiểm tra runtime

Nếu dữ liệu lỗi được parse từ JSON bên ngoài, người ta có thể gửi:

```json
{ "kind": "an_unknown_error" }
```

TypeScript **không kiểm chứng JSON khi chạy**. Việc đảm bảo mọi đầu vào runtime phù hợp với union vẫn đòi **schema validation** ở ranh giới. `assertNever` bảo vệ tính đầy đủ của **kiểu tĩnh** trong điều kiện dữ liệu thực sự tuân kiểu đó, không biến dữ liệu ngoài thành đáng tin.

**Đừng dùng `default: return "UNKNOWN"` quá sớm** nếu muốn compiler nhắc khi hệ lỗi có biến thể mới. Tuy vậy tại giao diện công khai, một fallback an toàn cho mã lỗi không nhận diện từ hệ thống bên ngoài vẫn có thể là yêu cầu tương thích; cần phân biệt **exhaustiveness nội bộ** với **khả năng chịu dữ liệu API không tương thích**.

## 12. Mã lỗi ổn định, thông điệp thân thiện và quốc tế hóa

**Mã lỗi phục vụ logic; câu chữ phục vụ con người.** Không nên đóng cứng câu tiếng Việt vào lõi nghiệp vụ nếu ứng dụng hỗ trợ nhiều ngôn ngữ.

Ví dụ lỗi:

```ts
const outOfStock: DomainError = {
  kind: "out_of_stock",
  sku: "PEN-01",
  requested: 6,
  available: 2
};
```

Một bộ định dạng cho giao diện tiếng Việt:

```ts
function formatDomainErrorVi(error: DomainError): string {
  switch (error.kind) {
    case "validation":
      return `Có ${error.issues.length} trường cần kiểm tra`;

    case "out_of_stock":
      return `Sản phẩm ${error.sku} chỉ còn ${error.available} sản phẩm, ` +
        `không đủ cho yêu cầu ${error.requested}.`;

    case "price_changed":
      return `Giá của ${error.sku} đã thay đổi. ` +
        "Vui lòng xác nhận lại giá.";

    default:
      return assertNever(error);
  }
}
```

Một trình hiển thị ngôn ngữ khác có thể tạo câu chữ riêng mà **không phải đổi mã `kind` hoặc luật nghiệp vụ**.

Các thành phần nên được phân biệt:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Mã lỗi ổn định | `out_of_stock` | Nhánh xử lý của chương trình |
| Thông tin nghiệp vụ | `sku`, `requested`, `available` | Hỗ trợ đề xuất hành động |
| Thông điệp hiển thị | “Chỉ còn 2 sản phẩm” | Ngôn ngữ/ngữ cảnh người dùng |
| Ngữ cảnh chẩn đoán nội bộ | trace ID, tên operation, cause | Hỗ trợ vận hành |
| HTTP status | 409, 422, 503 theo hợp đồng API | Truyền tải trạng thái ở ranh giới mạng |

**Không nên dùng HTTP status làm mã lỗi nghiệp vụ duy nhất.** Nhiều loại domain error có thể cùng HTTP 409 hoặc 422 nhưng cần hành động khác nhau. Ngược lại một mã lỗi domain có thể được biểu diễn bằng cách khác nếu API sử dụng GraphQL, RPC hoặc cơ chế trả kết quả khác.

### Cân nhắc thông tin nhạy cảm

Ví dụ `sku` và `available` chỉ được hiển thị nếu nghiệp vụ cho phép người dùng biết tồn kho. Một số hệ thống coi tồn kho hoặc giá chiết khấu là thông tin hạn chế; khi đó **public response** chỉ nên chứa trường được phép, còn lỗi domain bên trong có thể giữ nhiều thông tin hơn.

Bảo toàn thông tin **giữa các tầng nội bộ** không có nghĩa **phát tán mọi thông tin ra mọi client**.

## 13. Chuyển lỗi domain sang API mà không làm mất hành động nghiệp vụ

Một ranh giới HTTP có thể chuyển một số lỗi domain sang response có mã rõ ràng:

```ts
type ApiErrorBody = Readonly<{
  code: string;
  message: string;
  details?: readonly ValidationIssue[] |
    Readonly<{ requested: number; available: number }>;
}>;

type ApiFailure = Readonly<{
  status: number;
  body: ApiErrorBody;
}>;
```

Một adapter:

```ts
function toApiFailure(error: DomainError): ApiFailure {
  switch (error.kind) {
    case "validation":
      return {
        status: 422,
        body: {
          code: "ORDER_VALIDATION_FAILED",
          message: "Dữ liệu đơn hàng chưa hợp lệ",
          details: error.issues
        }
      };

    case "out_of_stock":
      return {
        status: 409,
        body: {
          code: "ORDER_OUT_OF_STOCK",
          message: "Không đủ số lượng tồn kho",
          details: {
            requested: error.requested,
            available: error.available
          }
        }
      };

    case "price_changed":
      return {
        status: 409,
        body: {
          code: "ORDER_PRICE_CHANGED",
          message: "Giá sản phẩm đã thay đổi"
        }
      };

    default:
      return assertNever(error);
  }
}
```

Tùy hợp đồng, có thể bổ sung `traceId`, `retryAfter` hoặc `action` **khi những trường đó có ý nghĩa và an toàn**. Việc dùng 409 cho xung đột trạng thái và 422 cho nội dung không hợp lệ chỉ là một **quyết định thiết kế API minh họa**, không phải quy tắc bắt buộc cho mọi hệ thống.

**Thông tin bị lược bỏ có chủ đích:** response `out_of_stock` không đưa nguyên `sku` hoặc giá trị tồn kho nội bộ khác; response `price_changed` không đưa chi tiết giá nếu hợp đồng yêu cầu người dùng tải lại báo giá. Lỗi domain vẫn giữ thông tin cần thiết cho xử lý ở backend.

## 14. Tác dụng phụ, ghi log và nguy cơ trùng lặp

Trong FP, phần tạo/biến đổi lỗi thường là **hàm thuần**:

```ts
const makeOutOfStock = (
  sku: string,
  requested: number,
  available: number
): StockError => ({
  kind: "out_of_stock",
  sku,
  requested,
  available
});
```

Hàm này chỉ tạo một giá trị lỗi, không ghi log hoặc gửi thông báo. Trái lại, các hành vi sau có tác dụng phụ:

- Gửi HTTP response.
- Ghi sự kiện vào log/tracing.
- Tự động thử lại request.
- Cập nhật đơn hàng trong database.
- Gửi email hoặc thông báo cho người dùng.

Nên giữ ranh giới rõ:

```text
Kiểm tra thuần
     ↓
Result<Order, DomainError>
     ↓
Application chọn chính sách
     ├─→ Response công khai
     └─→ Telemetry nội bộ (nếu phù hợp)
```

Một anti-pattern là **mỗi tầng đều ghi log như thể lỗi vừa mới xảy ra**, khiến một lỗi kho bị ghi ba–bốn lần với các message khác nhau. Không chỉ gây nhiễu vận hành mà đôi khi làm lộ dữ liệu nhạy cảm ở nhiều kênh.

Một chính sách thực tế là ghi nhận **một sự kiện kỹ thuật có thể truy vết tại ranh giới thích hợp** và/hoặc dùng tracing liên kết các bước thay vì copy toàn bộ stack vào mọi lỗi domain. Số lượng log cụ thể phụ thuộc kiến trúc và tiêu chuẩn quan sát hệ thống.

### Retry là chính sách, không phải bản chất của lỗi

Một lỗi `inventory_unavailable` có thể được thử lại nếu thao tác là **idempotent**, có budget thời gian và không gây tác dụng phụ nguy hiểm. Nhưng lỗi `out_of_stock` thường không nên tự retry vô hạn: người dùng cần đổi số lượng hoặc chờ trạng thái kho thay đổi.

Một nhãn `retryable: true` trong kiểu lỗi không tự làm thao tác retry **an toàn**. Phải xét **idempotency, số lần thử, backoff, timeout, khả năng hủy và chi phí phụ**.

## 15. Thông tin nào cần giữ và thông tin nào cần loại bỏ?

Quy tắc hữu ích: **giữ đủ để người nhận quyết định đúng; bỏ những gì không thuộc hợp đồng hoặc không an toàn**.

| Dữ liệu lỗi | Nên giữ ở domain/application? | Có nên trả công khai? |
| --- | --- | --- |
| `kind` ổn định | Có | Thường có qua mã API |
| Tên trường hợp lệ/không hợp lệ | Có | Có nếu thuộc form của người dùng |
| Giới hạn số lượng hoặc yêu cầu | Có | Có nếu được phép hiển thị |
| Mã sản phẩm | Có khi cần điều hướng | Phụ thuộc quyền truy cập |
| Mã dịch vụ lỗi | Có ở tầng kỹ thuật | Có thể chuyển thành mã lỗi công khai tổng quát |
| Stack trace | Ở kênh chẩn đoán, có kiểm soát | Thường không |
| API key, mật khẩu, token | Tránh thu thập trong lỗi/log | Không |
| `traceId` | Có để nối log/span | Có thể trả mã vô hại theo chính sách |
| Raw request body | Chỉ thu thập khi thực sự cần, đã loại nhạy cảm | Không mặc định |

**Nguyên tắc dữ liệu tối thiểu:** kiểu lỗi không phải nơi chứa bản sao toàn bộ đối tượng request. Càng nhiều thông tin nằm trong error object, càng nhiều nơi có thể vô tình serialize, log, cache hoặc gửi nó ra bên ngoài.

Để tránh mất ngữ nghĩa, thay vì giữ một chuỗi message dạng tự do, hãy giữ **mã + dữ liệu định hình**. Để giảm nguy cơ rò rỉ, không nên nhét mọi thông tin kỹ thuật vào chính biến thể domain.

## 16. Vòng đời thay đổi kiểu lỗi và tính tương thích

Kiểu lỗi sẽ thay đổi theo thời gian. Nếu public API cung cấp mã lỗi cho ứng dụng di động hoặc đối tác, việc đổi tên hoặc xóa mã lỗi có thể phá vỡ client.

Một số quy tắc thiết kế:

1. **Mã lỗi ổn định**: không tùy tiện đổi `ORDER_OUT_OF_STOCK` vì chỉ thay câu hiển thị.
2. **Có chủ sở hữu hợp đồng**: làm rõ mã nào được cam kết công khai và mã nào chỉ là chi tiết nội bộ.
3. **Phiên bản hóa khi cần**: nếu thay ý nghĩa trường hoặc cấu trúc response không tương thích, cân nhắc API version hoặc giai đoạn chuyển đổi.
4. **Xử lý mã lạ an toàn ở client**: client cần fallback “Không thể hoàn tất thao tác” cho mã chưa được biết.
5. **Exhaustiveness ở nội bộ**: trong TypeScript, dùng discriminated union và `never` để compiler nhắc bổ sung nhánh khi thêm biến thể mới.
6. **Kiểm thử hợp đồng**: kiểm tra mã, trường bắt buộc và ranh giới dữ liệu được phép phát hành.

Cân bằng hai yêu cầu: **kiểu nội bộ càng rõ càng tốt**, còn **hợp đồng công khai phải có chiến lược tương thích**. Không nên vì muốn giữ khả năng mở rộng mà biến mọi lỗi thành `{ code: string; details: any }`, khiến toàn bộ dữ liệu mất kiểm tra kiểu.

## 17. Kiểm thử hành vi và sự bảo toàn thông tin

Kiểm thử lỗi có cấu trúc không chỉ kiểm tra `ok === false`, mà còn phải kiểm tra **đúng biến thể và dữ liệu nghiệp vụ**.

### Kiểm thử hàm validation

```ts
const invalid = validateOrder({
  sku: "",
  quantity: "0"
});

if (invalid.ok) {
  throw new Error("Expected validation failure");
}

if (invalid.error.kind !== "validation") {
  throw new Error("Wrong error kind");
}

const codes = invalid.error.issues.map(
  issue => `${issue.field}:${issue.code}`
);

if (
  !codes.includes("sku:REQUIRED") ||
  !codes.includes("quantity:INVALID_POSITIVE_INTEGER")
) {
  throw new Error("Missing expected validation details");
}
```

### Kiểm thử lỗi tồn kho và thông tin cần giữ

```ts
const stockCheck = checkStock(
  { sku: "PEN-01", quantity: 6 },
  { sku: "PEN-01", available: 2, unitPriceCents: 3000 }
);

if (stockCheck.ok || stockCheck.error.kind !== "out_of_stock") {
  throw new Error("Expected out_of_stock");
}

if (
  stockCheck.error.requested !== 6 ||
  stockCheck.error.available !== 2
) {
  throw new Error("Lost stock information");
}
```

### Kiểm thử phép chuyển sang response

```ts
const api = toApiFailure(stockCheck.error);

if (api.status !== 409 ||
    api.body.code !== "ORDER_OUT_OF_STOCK") {
  throw new Error("Wrong API mapping");
}
```

Các ví dụ là kiểm thử bằng giá trị mẫu. Với hệ thống thật còn cần:

- Các biên số lượng (`0`, `1`, `100`, `101`), chuỗi rỗng, khoảng trắng, số quá lớn, `NaN` từ dữ liệu ngoài.
- Khi có nhiều vấn đề, kiểm tra **đủ mọi lỗi** và thứ tự ổn định nếu UI dựa vào nó.
- Khi `Result` là `Err`, xác minh callback ở bước tiếp theo không bị gọi.
- Khi nhận lỗi hạ tầng, bảo đảm không vô tình chuyển thành lỗi nghiệp vụ.
- Kiểm tra public response **không chứa** stack trace, token hoặc dữ liệu ngoài chính sách.
- Kiểm thử schema/contract và khả năng xử lý mã lỗi không nhận diện.

**Tránh so sánh object bằng `===`** nếu yêu cầu là cùng giá trị cấu trúc. Các lỗi mới tạo có thể là hai object khác tham chiếu nhưng mang cùng nội dung.

## 18. Những ngộ nhận phổ biến

| Nhận định | Đánh giá |
| --- | --- |
| “Lỗi là trường hợp ngoại lệ nên tất cả đều phải `throw`.” | **Sai.** Nhiều thất bại nghiệp vụ dự kiến phù hợp để trả thành `Result`. |
| “`Option` luôn tốt hơn `Result`.” | **Sai.** `Option` diễn đạt sự vắng mặt, còn `Result` giữ được lý do lỗi. |
| “Một chuỗi `message` là đủ cho mọi caller.” | **Sai trong nhiều hệ thống.** Logic xử lý thường cần mã ổn định và dữ liệu riêng cho biến thể. |
| “Có trường `kind` thì lỗi đã có cấu trúc tốt.” | **Chưa đủ.** Cần kiểu biến thể, dữ liệu bắt buộc và quy tắc chuyển đổi rõ ràng. |
| “`mapError` phải giữ nguyên mọi trường ban đầu.” | **Không luôn.** Phải giữ ý nghĩa cần thiết, đồng thời tuân theo bảo mật và hợp đồng tầng nhận. |
| “Mọi ngoại lệ network đều là `timeout`.” | **Sai.** Cần tín hiệu đáng tin để phân loại, hoặc dùng nhóm lỗi hạ tầng chưa xác định. |
| “Trả `Result` bảo đảm không thể có lỗi runtime.” | **Sai.** Runtime còn có exception, nontermination và I/O chưa được mô hình hóa. |
| “`Readonly` đóng băng object ở runtime.” | **Sai.** Đây chủ yếu là giới hạn kiểu tĩnh của TypeScript. |
| “`flatMap` và `map` luôn tạo kết quả như nhau.” | **Sai.** `flatMap` nối bước trả ngữ cảnh, tránh lớp `Result` lồng nhau. |
| “Đã có type thì JSON ngoài luôn hợp lệ.” | **Sai.** Phải xác thực runtime trước khi dùng dữ liệu chưa tin cậy. |
| “Nhiều `Result` độc lập tự động gom mọi lỗi.” | **Sai.** `Result` dạng fail-fast khác với Validation tích lũy lỗi. |
| “Lỗi domain có chứa gì cũng nên trả nguyên cho client.” | **Sai.** Cần giới hạn dữ liệu theo quyền truy cập và chính sách bảo mật. |

## 19. Bài tập tự kiểm tra và lời giải

### Bài 1. Chọn `Option` hay `Result`

Một hồ sơ có thể **chưa có tên hiển thị**; một đơn hàng có thể bị **từ chối vì thiếu tồn kho**. Mỗi trường hợp nên dùng cấu trúc nào?

**Gợi ý đáp án:** Tên hiển thị tùy chọn có thể dùng `Option<string>`. Từ chối do tồn kho nên dùng `Result<Order, OutOfStockError>` hoặc một biến thể trong `DomainError` để giữ `sku`, `requested`, `available`.

### Bài 2. Phân loại lỗi

Hãy phân loại ba tình huống: (a) người dùng nhập `quantity = "abc"`; (b) dịch vụ kho mất kết nối; (c) truy cập thuộc tính của một biến `undefined` do lỗi lập trình.

**Đáp án:** (a) lỗi xác thực dự kiến, (b) lỗi hạ tầng/tích hợp, (c) lỗi chương trình hoặc bất biến bị phá vỡ. Không nên gom cả ba thành `Err("BAD_INPUT")`.

### Bài 3. Tại sao `message` không phải mã lỗi ổn định?

Nếu ứng dụng đổi từ tiếng Việt sang tiếng Anh, điều gì xảy ra khi client kiểm tra `message.includes("Không đủ hàng")`?

**Đáp án:** Nhánh xử lý có thể không hoạt động vì câu hiển thị đổi ngôn ngữ. Thay vào đó dùng mã như `ORDER_OUT_OF_STOCK`, và dùng `message` cho hiển thị.

### Bài 4. Bảo toàn thông tin nghiệp vụ

Cho:

```ts
const failure: DomainError = {
  kind: "out_of_stock",
  sku: "PEN-01",
  requested: 8,
  available: 3
};
```

Khi chuyển thành API response, thông tin nào tối thiểu cần giữ để UI giúp người dùng giảm số lượng?

**Đáp án:** Mã lỗi ổn định đại diện cho tình trạng thiếu hàng, cùng `requested` và `available` **nếu người dùng được phép biết**. `sku` có thể cần nếu một response có nhiều dòng hàng, nhưng việc trả nó hay không phải theo hợp đồng và quyền truy cập.

### Bài 5. Thêm lỗi mới và xử lý hết nhánh

Nếu bổ sung:

```ts
type CouponExpired = Readonly<{
  kind: "coupon_expired";
  couponCode: string;
}>;
```

vào `DomainError`, vì sao `chooseRecovery` với `assertNever` có ích?

**Đáp án:** Compiler sẽ phát hiện `switch` chưa xử lý biến thể mới, giúp bắt buộc quyết định hành động phục hồi thay vì để lỗi rơi im lặng vào một nhánh chung không rõ nghiệp vụ.

### Bài 6. `mapError` có nên đổi `out_of_stock` thành `"FAILED"`?

**Gợi ý đáp án:** Chỉ nên khi tầng nhận **thật sự không cần phân biệt** hoặc không được phép biết chi tiết. Nếu application còn phải hiển thị số lượng tồn, đề xuất thay sản phẩm hoặc ánh xạ trạng thái API 409, việc làm phẳng sớm thành `"FAILED"` sẽ đánh mất thông tin quan trọng.

### Bài 7. Khi nào cần tích lũy lỗi?

Một form có trường `sku` và `quantity` độc lập; người dùng nhập sai cả hai. Nên dùng kiểu kết hợp nào để hiển thị đủ lỗi một lần?

**Đáp án:** Có thể dùng Validation tích lũy lỗi (một Applicative có phép kết hợp danh sách lỗi), hoặc một hàm thuần thu thập danh sách `ValidationIssue` như `validateOrder`. Sau khi đầu vào hợp lệ, dùng `Result`/`flatMap` cho các bước phụ thuộc dữ liệu tiếp theo.

### Bài 8. Thử lại lỗi hạ tầng

Một request tạo đơn bị timeout. Có thể kết luận chưa có đơn hàng được tạo và retry ngay không?

**Đáp án:** Không. Timeout không chứng minh thao tác chưa được áp dụng ở server. Cần xét idempotency key, trạng thái giao dịch, cơ chế truy vấn kết quả, chính sách retry và khả năng tạo trùng đơn trước khi thử lại.

## 20. Checklist thiết kế kiểu lỗi có cấu trúc

Trước khi chốt hợp đồng lỗi, hãy hỏi:

1. **Đó có thực sự là lỗi?** Nếu chỉ thiếu dữ liệu bình thường, `Option` có đủ không?
2. **Ai xử lý?** Người dùng sửa trường, application chuyển luồng, hệ thống retry hay vận hành điều tra?
3. **Mã có ổn định không?** Logic có dựa vào `kind/code` thay vì câu thông báo đa ngôn ngữ không?
4. **Thông tin bắt buộc là gì?** Mỗi biến thể đã mang đủ trường để xử lý nghiệp vụ chưa?
5. **Có thông tin thừa/nhạy cảm không?** Có đang giữ raw request, token, stack hoặc dữ liệu nội bộ trong public error không?
6. **Có phân biệt tầng không?** Domain, application, integration và transport đã rõ ranh giới chưa?
7. **Chuyển lỗi có mất ý nghĩa không?** `mapError` giữ lại nhánh, mã, ngữ cảnh cần thiết và dữ liệu được phép?
8. **Có xử lý hết trường hợp không?** Sử dụng discriminated union và `never` ở phần mã nội bộ thích hợp?
9. **Thứ tự và tính độc lập thế nào?** Cần Validation gom lỗi hay `flatMap` dừng ở bước phụ thuộc?
10. **Runtime có được kiểm tra không?** Dữ liệu `unknown`, JSON và kết quả dịch vụ ngoài đã xác thực chưa?
11. **Khi gặp ngoại lệ thì sao?** Có chính sách phân loại, telemetry, timeout và không che giấu bug không?
12. **Đã kiểm thử hợp đồng chưa?** Kiểm tra đúng biến thể, đủ trường, mapping API và việc không rò rỉ thông tin?

**Kết luận:** Thiết kế kiểu lỗi có cấu trúc giúp đưa các thất bại **dự kiến** vào mô hình dữ liệu của chương trình. `Result`, discriminated union và các phép `map`/`flatMap`/`mapError` làm luồng xử lý rõ ràng hơn, nhưng chất lượng thiết kế nằm ở **phân loại đúng, giữ thông tin nghiệp vụ đủ dùng và đặt ranh giới công khai/bảo mật hợp lý**. Khi lỗi được biểu diễn theo hợp đồng thay vì câu chữ tùy ý, các bước tính toán thuần dễ hợp thành, dễ kiểm thử và người dùng nhận được hướng xử lý cụ thể hơn.
