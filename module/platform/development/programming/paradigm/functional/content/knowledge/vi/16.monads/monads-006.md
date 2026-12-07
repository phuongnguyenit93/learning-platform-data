# Nối các bước có thể thiếu giá trị hoặc thất bại

## 1. Vấn đề: một chuỗi tính toán không phải bước nào cũng có kết quả

Trong **Functional Programming (lập trình hàm)**, ta thường xây dựng chương trình bằng cách **hợp thành các hàm nhỏ**. Nếu `f: A → B` và `g: B → C`, biểu thức `g(f(a))` diễn tả việc lấy kết quả bước đầu đưa vào bước tiếp theo. Nhưng nhiều nghiệp vụ không bảo đảm tạo ra `B`:

- Tìm tài khoản theo ID có thể **không tìm thấy**.
- Đọc email từ tài khoản có thể **chưa được cung cấp**.
- Phân tích chuỗi số có thể **không hợp lệ**.
- Kiểm tra tồn kho có thể **bị từ chối**.
- Gọi dịch vụ có thể **thất bại** và cần thông tin lỗi.

Khi một bước trả `Option<B>` hoặc `Result<B, E>`, kết quả không còn là `B` thuần túy. Nếu bước sau có kiểu `B → Option<C>` hay `B → Result<C, E>`, cách viết `g(f(a))` không khớp kiểu vì `g` chỉ biết xử lý `B`, không biết cách lấy giá trị từ ngữ cảnh.

Một lối viết truyền thống là kiểm tra từng kết quả:

```ts
function findUsableEmail(
  rows: ReadonlyArray<{ id: string; email?: string }>,
  id: string,
): string | undefined {
  const customer = rows.find((row) => row.id === id);
  if (customer === undefined) return undefined;

  const email = customer.email;
  if (email === undefined) return undefined;

  const normalized = email.trim().toLowerCase();
  if (!normalized.includes("@")) return undefined;

  return normalized;
}
```

Ở chuỗi ngắn, các nhánh `if` rất dễ hiểu. Nhưng khi số bước tăng, logic “nếu không có kết quả thì dừng” hoặc “nếu có lỗi thì chuyển tiếp lỗi” lặp lại ở nhiều nơi. **Monad** cung cấp một phép nối tên là **`flatMap`** hay **`bind`** để diễn tả mẫu chung đó.

```text
A ── f ──> M<B> ── flatMap(g) ──> M<C>
                 với g: B → M<C>

M có thể là ngữ cảnh "có thể thiếu" (Option),
hoặc ngữ cảnh "có thể thất bại" (Result).
```

Ý tưởng trung tâm của bài là **nối các bước phụ thuộc nhau mà không phải tự giải lớp ngữ cảnh và đóng lớp mới ở mỗi bước**. Những ví dụ sử dụng TypeScript để làm rõ mô hình; `Option` và `Result` được tự định nghĩa vì không phải kiểu chuẩn có sẵn trong JavaScript/TypeScript.

## 2. Phân biệt `map`, `flatMap` và `of`

Một Functor cung cấp phép `map` để biến đổi giá trị đã có bên trong một lớp ngữ cảnh. Một Monad bổ sung cách nối các bước mà **chính callback cũng trả một ngữ cảnh**.

| Phép | Kiểu callback | Kiểu kết quả | Vai trò |
| --- | --- | --- | --- |
| `map` | `A → B` | `M<A> → M<B>` | Biến đổi giá trị, giữ ngữ cảnh |
| `flatMap` / `bind` | `A → M<B>` | `M<A> → M<B>` | Nối bước có thể thiếu/thất bại, tránh lớp lồng thừa |
| `of` / `pure` | Nhận một giá trị `A` | `A → M<A>` | Đưa giá trị thường vào ngữ cảnh |

Với `m = some(8)`:

```text
map(m, n => n * 2)
    = some(16)

map(m, n => some(n * 2))
    = some(some(16))      // Hai lớp Option.

flatMap(m, n => some(n * 2))
    = some(16)            // Một lớp Option.
```

Nếu callback trả `Option`, dùng `map` có thể tạo `Option<Option<B>>`. Nếu mục đích là nối các bước cùng ngữ cảnh Option, `flatMap` giúp nhận lại `Option<B>`.

Đây không phải quy tắc “mọi kiểu lồng đều sai”. Một giá trị `Result<Option<A>, E>` có thể cần **hai lớp khác nhau** để phân biệt “truy vấn lỗi” với “truy vấn thành công nhưng không có bản ghi”. `flatMap` nối các bước **cùng loại ngữ cảnh**, còn việc xử lý nhiều loại ngữ cảnh lồng nhau cần mô hình rõ ràng hơn.

## 3. Xây `Option` và nối các bước có thể thiếu

### 3.1. Kiểu dữ liệu tường minh

`Option<T>` diễn tả giá trị **có mặt** hoặc **vắng mặt**:

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const none: Option<never> = { kind: "none" };

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}
```

`some(0)`, `some(false)`, `some("")` vẫn là giá trị **có mặt**. Đây là lý do nên kiểm tra nhánh `kind`, thay vì dùng `if (value)` khiến dữ liệu falsy bị hiểu nhầm là thiếu.

### 3.2. Cài đặt `map` và `flatMap`

```ts
function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.kind === "some"
    ? some(f(option.value))
    : none;
}

function flatMapOption<A, B>(
  option: Option<A>,
  f: (value: A) => Option<B>,
): Option<B> {
  return option.kind === "some"
    ? f(option.value)
    : none;
}
```

Điểm khác biệt ở nhánh `some`: `mapOption` bọc kết quả bằng `some` vì callback trả `B`, còn `flatMapOption` giữ **trực tiếp kết quả Option của callback**.

```ts
function halfIfEven(n: number): Option<number> {
  return n % 2 === 0 ? some(n / 2) : none;
}

mapOption(some(8), halfIfEven);     // some(some(4))
flatMapOption(some(8), halfIfEven); // some(4)
flatMapOption(some(7), halfIfEven); // none
flatMapOption(none as Option<number>, halfIfEven); // none
```

Khi đầu vào là `none`, `flatMapOption` **không gọi** callback. Kết quả thiếu được giữ nguyên mà không buộc hàm sau phải biết lý do thiếu.

### 3.3. Ví dụ khách hàng → email → chuẩn hóa

Giả sử một ứng dụng có bản chụp dữ liệu khách hàng đã xác thực:

```ts
type Customer = Readonly<{
  id: string;
  email?: string;
}>;

const customers: ReadonlyArray<Customer> = [
  { id: "C-01", email: " CONTACT@EXAMPLE.COM " },
  { id: "C-02" },
];

function findCustomer(
  rows: ReadonlyArray<Customer>,
  id: string,
): Option<Customer> {
  const found = rows.find((customer) => customer.id === id);
  return found === undefined ? none : some(found);
}

function readEmail(customer: Customer): Option<string> {
  return customer.email === undefined
    ? none
    : some(customer.email);
}

function normalizeEmail(text: string): Option<string> {
  const email = text.trim().toLowerCase();
  // Quy tắc minh họa, không phải trình xác thực email toàn diện.
  const valid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
  return valid ? some(email) : none;
}
```

Nối các bước:

```ts
function lookupUsableEmail(
  rows: ReadonlyArray<Customer>,
  id: string,
): Option<string> {
  return flatMapOption(
    flatMapOption(findCustomer(rows, id), readEmail),
    normalizeEmail,
  );
}

lookupUsableEmail(customers, "C-01");
// some("contact@example.com")

lookupUsableEmail(customers, "C-02");
// none: khách hàng chưa có email.

lookupUsableEmail(customers, "C-99");
// none: không tìm thấy khách hàng.
```

Mỗi hàm chỉ xử lý **đầu vào phù hợp với kiểu của mình**. `flatMapOption` chịu trách nhiệm không gọi bước tiếp theo khi không có giá trị.

```mermaid
flowchart TD
    A["findCustomer(id)"] --> B{"Có khách hàng?"}
    B -->|Không| X["none"]
    B -->|Có| C["readEmail(customer)"]
    C --> D{"Có email?"}
    D -->|Không| X
    D -->|Có| E["normalizeEmail(email)"]
    E --> F{"Email dùng được?"}
    F -->|Không| X
    F -->|Có| G["some(email đã chuẩn hóa)"]
```

`Option` phù hợp khi nghiệp vụ chỉ cần biết **có giá trị dùng được không**. Nhược điểm là `none` không phân biệt thiếu tài khoản, thiếu email và email không hợp lệ. Nếu cần thông báo chính xác cho người dùng, hãy chuyển sang `Result`.

### 3.4. Khi nào không cần Option riêng?

TypeScript đã hỗ trợ `T | undefined` và toán tử `?.`; với chuỗi truy cập ngắn, chúng thường đủ rõ ràng. `Option` hữu ích khi muốn biến “có/không” thành một **ngữ cảnh nhất quán**, có `map`/`flatMap` và quy luật rõ ràng. Đừng đưa lớp Option vào mọi phép truy cập nếu làm mã phức tạp hơn mà không cải thiện hợp đồng.

## 4. `Result`: thất bại nhưng vẫn giữ nguyên lý do

### 4.1. Khai báo và cài đặt phép nối

`Result<T, E>` có hai nhánh: thành công với `T` hoặc thất bại với `E`.

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function success<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function failure<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

function mapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => B,
): Result<B, E> {
  return result.ok ? success(f(result.value)) : result;
}

function flatMapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => Result<B, E>,
): Result<B, E> {
  return result.ok ? f(result.value) : result;
}
```

Ví dụ ngắn:

```ts
function requirePositive(n: number): Result<number, string> {
  return n > 0 ? success(n) : failure("not_positive");
}

function reciprocal(n: number): Result<number, string> {
  return n !== 0
    ? success(1 / n)
    : failure("division_by_zero");
}

flatMapResult(requirePositive(4), reciprocal);
// success(0.25)

flatMapResult(requirePositive(-4), reciprocal);
// failure("not_positive")
```

Nếu bước thứ nhất lỗi, `reciprocal` không được gọi. Nếu thành công, callback nhận giá trị `number`, không phải `Result<number, string>`.

Hàm `flatMapResult` này dùng cùng loại lỗi `E` cho các bước để dễ theo dõi. Thư viện FP có thể hỗ trợ các bước với kiểu lỗi khác nhau và hợp nhất `E1 | E2`. Mô hình nối không thay đổi: lỗi được giữ lại cho đến khi có thao tác phục hồi được thiết kế riêng.

## 5. Ví dụ đầy đủ: lập báo giá với nhiều lý do thất bại

Hãy dùng một chuỗi **xác thực yêu cầu → tìm sản phẩm → kiểm tra tồn kho → tính tiền**. Đây là ví dụ về phần nghiệp vụ thuần; dữ liệu danh mục được truyền vào, không đọc từ biến toàn cục hoặc gọi API.

### 5.1. Khai báo kiểu

```ts
type Product = Readonly<{
  sku: string;
  priceVnd: number;
  available: number;
}>;

type PurchaseRequest = Readonly<{
  sku: string;
  quantity: number;
}>;

type Matched = Readonly<{
  request: PurchaseRequest;
  product: Product;
}>;

type Quote = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  totalVnd: number;
}>;

type QuoteError =
  | "invalid_sku"
  | "invalid_quantity"
  | "unknown_product"
  | "out_of_stock"
  | "invalid_price"
  | "network_error";

const catalog: ReadonlyArray<Product> = [
  { sku: "BOOK", priceVnd: 120_000, available: 5 },
  { sku: "PEN", priceVnd: 15_000, available: 20 },
];
```

### 5.2. Các hàm thuần theo từng trách nhiệm

```ts
function validateRequest(
  request: PurchaseRequest,
): Result<PurchaseRequest, QuoteError> {
  if (!/^[A-Z0-9-]+$/.test(request.sku)) {
    return failure("invalid_sku");
  }

  if (
    !Number.isSafeInteger(request.quantity) ||
    request.quantity <= 0
  ) {
    return failure("invalid_quantity");
  }

  return success(request);
}

function findProduct(
  request: PurchaseRequest,
  products: ReadonlyArray<Product>,
): Result<Matched, QuoteError> {
  const product = products.find((item) => item.sku === request.sku);
  return product === undefined
    ? failure("unknown_product")
    : success({ request, product });
}

function ensureStock(match: Matched): Result<Matched, QuoteError> {
  return match.request.quantity <= match.product.available
    ? success(match)
    : failure("out_of_stock");
}

function makeQuote(match: Matched): Result<Quote, QuoteError> {
  const { request, product } = match;
  const totalVnd = product.priceVnd * request.quantity;

  if (
    !Number.isSafeInteger(product.priceVnd) ||
    product.priceVnd < 0 ||
    !Number.isSafeInteger(product.available) ||
    product.available < 0 ||
    !Number.isSafeInteger(totalVnd)
  ) {
    return failure("invalid_price");
  }

  return success({
    sku: product.sku,
    quantity: request.quantity,
    unitPriceVnd: product.priceVnd,
    totalVnd,
  });
}
```

Giả định `catalog` là dữ liệu đầu vào đã được kiểm tra, mã SKU duy nhất, và đơn giá tính bằng **số nguyên VND**. Ví dụ kiểm tra `Number.isSafeInteger` để tránh vượt phạm vi an toàn của `number`. Các phép toán này là phần **lập báo giá**; chưa có việc thực sự giữ hàng, trừ tồn kho hoặc thu tiền.

### 5.3. Ghép các bước với `flatMapResult`

```ts
function buildQuote(
  request: PurchaseRequest,
  products: ReadonlyArray<Product>,
): Result<Quote, QuoteError> {
  return flatMapResult(
    flatMapResult(
      flatMapResult(
        validateRequest(request),
        (validated) => findProduct(validated, products),
      ),
      ensureStock,
    ),
    makeQuote,
  );
}

buildQuote({ sku: "BOOK", quantity: 2 }, catalog);
// success({ sku: "BOOK", quantity: 2,
//   unitPriceVnd: 120000, totalVnd: 240000 })

buildQuote({ sku: "BOOK", quantity: 9 }, catalog);
// failure("out_of_stock")

buildQuote({ sku: "MISSING", quantity: 1 }, catalog);
// failure("unknown_product")

buildQuote({ sku: "BOOK", quantity: 0 }, catalog);
// failure("invalid_quantity")
```

Sơ đồ:

```text
PurchaseRequest
      |
      v
validateRequest    -- invalid_sku/invalid_quantity --> Result lỗi
      |
      v
findProduct        -- unknown_product -------------> Result lỗi
      |
      v
ensureStock        -- out_of_stock ----------------> Result lỗi
      |
      v
makeQuote          -- invalid_price ---------------> Result lỗi
      |
      v
Result<Quote, QuoteError>
```

Nếu một bước trả `failure`, các callback tiếp theo của chuỗi `flatMapResult` không được gọi. Lỗi đầu tiên được truyền đến kết quả cuối. Đây là hành vi **fail-fast**, phù hợp vì bước sau cần dữ liệu hợp lệ từ bước trước.

### 5.4. Viết bằng kiểm tra tường minh vẫn hợp lệ

Monad là mô hình hợp thành, không phải lệnh cấm `if`:

```ts
function buildQuoteExplicit(
  request: PurchaseRequest,
  products: ReadonlyArray<Product>,
): Result<Quote, QuoteError> {
  const validated = validateRequest(request);
  if (!validated.ok) return validated;

  const matched = findProduct(validated.value, products);
  if (!matched.ok) return matched;

  const stocked = ensureStock(matched.value);
  if (!stocked.ok) return stocked;

  return makeQuote(stocked.value);
}
```

Hai phiên bản diễn đạt cùng chính sách ngắn mạch. Chuỗi `flatMap` hữu ích khi muốn tái sử dụng khuôn nối; các kiểm tra tường minh có thể dễ đọc hơn khi nhiều giá trị trung gian quan trọng. Chọn cách diễn đạt để **hợp đồng rõ ràng**, không dựa vào số lượng dòng mã.

## 6. Monad laws: phép nối phải giữ được ý nghĩa

Monad được xác định bằng phép đưa giá trị vào ngữ cảnh và phép nối, cùng **ba quy luật**. Các luật giúp giải thích vì sao có thể thay đổi cấu trúc pipeline mà không làm thay đổi kết quả theo **quan hệ tương đương phù hợp**.

Giả sử `m: M<A>`, `f: A → M<B>`, `g: B → M<C>`.

### 6.1. Đơn vị trái (left identity)

```text
flatMap(of(a), f) = f(a)
```

Đưa giá trị `a` vào ngữ cảnh rồi nối `f` tương đương gọi `f` ngay:

```ts
const f = (n: number): Option<number> =>
  n > 0 ? some(n + 1) : none;

flatMapOption(some(3), f); // some(4)
f(3);                      // some(4)
```

`some` là phép `of` của `Option`; `success` là phép `of` của `Result`.

### 6.2. Đơn vị phải (right identity)

```text
flatMap(m, of) = m
```

Một bước chỉ bọc lại giá trị mà không biến đổi không làm khác ý nghĩa chuỗi:

```ts
flatMapOption(some(3), some); // some(3)
flatMapOption(none, some);    // none
```

Mảng/đối tượng kết quả có thể là tham chiếu mới. Đẳng thức ở đây là **tương đương nội dung và hành vi ngữ cảnh**, không mặc nhiên là `Object.is(...) === true`.

### 6.3. Kết hợp (associativity)

```text
flatMap(flatMap(m, f), g)
    =
flatMap(m, a => flatMap(f(a), g))
```

Đổi cách đặt ngoặc không đổi thứ tự thực hiện `f` rồi `g`:

```ts
const half = (n: number): Option<number> =>
  n % 2 === 0 ? some(n / 2) : none;

const label = (n: number): Option<string> =>
  some("value=" + n);

const start: Option<number> = some(8);

const left = flatMapOption(
  flatMapOption(start, half),
  label,
);

const right = flatMapOption(
  start,
  (n) => flatMapOption(half(n), label),
);

// Cả hai: some("value=4")
```

**Luật kết hợp không phải luật giao hoán.** Ta có thể nhóm lại các bước nhưng không được tùy ý đảo thứ tự **kiểm tra tồn kho** và **lập báo giá**, nhất là khi nghiệp vụ hoặc kiểu phụ thuộc vào đầu ra trước đó.

### 6.4. Tại sao các luật có giới hạn trong chương trình thực tế?

Các quy luật được sử dụng khi ngữ nghĩa của `M` được định nghĩa rõ. Với các hàm thuần, có kết thúc và kiểu phù hợp, chúng cho cơ sở để refactor. Nhưng nếu callback đọc đồng hồ, ghi log, sửa biến dùng chung, ném ngoại lệ ngoài `Result` hoặc trả Promise với cơ chế lập lịch riêng, những quan sát như **thứ tự tác dụng phụ, thời điểm lỗi, danh tính đối tượng** có thể khác nhau.

Monad không tự khiến callback thuần. Các luật cũng không phải giấy phép đổi thứ tự mọi hành động có tác dụng phụ.

## 7. Vì sao `map` có thể xây từ `flatMap`?

Một Monad thông thường cũng có cấu trúc Functor. Có thể định nghĩa `map` thông qua `flatMap` và phép tạo ngữ cảnh:

```text
map(m, f) = flatMap(m, x => of(f(x)))
```

Ví dụ:

```ts
function mapOptionUsingBind<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return flatMapOption(option, (value) => some(f(value)));
}

mapOptionUsingBind(some(7), (n) => n * 3);
// some(21)
```

Nếu callback trả một giá trị thường `B`, **`map` vẫn là cách viết rõ hơn**. `flatMap` có giá trị khi callback trực tiếp trả kết quả có ngữ cảnh `M<B>`.

Sự khác nhau giúp tránh lạm dụng các thuật ngữ trừu tượng: hãy bắt đầu từ **kiểu của callback** và **hợp đồng kết quả**, sau đó chọn phép nối tương ứng.

## 8. `Option` và `Result` có ý nghĩa khác nhau

Cả hai đều có thể dừng chuỗi, nhưng thông tin giữ lại khác nhau:

| Kiểu kết quả | Thông tin được biểu diễn |
| --- | --- |
| `some(customer)` | Có khách hàng |
| `none` | Không có giá trị, không chỉ ra nguyên nhân |
| `success(customer)` | Thành công với khách hàng |
| `failure("not_found")` | Không thành công, có lý do |
| `Result<Option<Customer>, E>` | Có thể lỗi; nếu thành công vẫn có thể không tìm thấy |

Nếu cần gắn lỗi cho một `none`, hãy chuyển có chủ đích:

```ts
function optionToResult<A, E>(
  option: Option<A>,
  ifNone: E,
): Result<A, E> {
  return option.kind === "some"
    ? success(option.value)
    : failure(ifNone);
}

const result = optionToResult(
  findCustomer(customers, "C-99"),
  "customer_not_found",
);
// failure("customer_not_found")
```

Bước chuyển này chỉ đúng về ý nghĩa khi người gọi **biết lý do thiếu** hoặc có quyền áp dụng chính sách coi thiếu là lỗi `ifNone`. Nếu `none` ban đầu gộp nhiều nguyên nhân khác nhau, việc gắn một mã lỗi cụ thể có thể làm sai thông báo.

### 8.1. `Result<Option<A>, E>` không phải `Option<Result<A, E>>`

```text
Result<Option<Customer>, E>

success(some(customer)) : truy vấn thành công, có dữ liệu
success(none)           : truy vấn thành công, không tìm thấy
failure(e)              : truy vấn thất bại


Option<Result<Customer, E>>

some(success(customer)) : có kết quả thành công
some(failure(e))        : có kết quả thất bại
none                    : không có kết quả để xem xét
```

Lớp bao bên ngoài quyết định **hành vi được ưu tiên xử lý**. `map` và `flatMap` của một lớp không tự hoán đổi hai lớp khác nhau; điều đó đòi quy tắc chuyển ngữ cảnh bổ sung. Trong thiết kế phần mềm, hãy chọn kiểu biểu diễn đúng các trạng thái nghiệp vụ trước khi viết pipeline.

## 9. Fail-fast khác với thu thập mọi lỗi

Trong chuỗi phụ thuộc, một lỗi khiến các bước sau không có đầu vào hợp lệ. `Result` với `flatMap` thường phù hợp vì **fail-fast**.

Nhưng khi xác thực nhiều trường **độc lập** của một biểu mẫu, UI thường cần hiển thị **tất cả lỗi** cùng lúc:

```text
validateName     -> "name_required"
validateEmail    -> "email_invalid"
validatePassword -> "password_too_short"

Result fail-fast:
  thường trả một lỗi đầu tiên.

Validation tích lũy:
  có thể trả danh sách cả ba lỗi.
```

Nếu các kiểm tra độc lập cần chạy hết, có thể dùng một cấu trúc **Validation** với Applicative và phép gộp lỗi (ví dụ nối danh sách). Không phải mọi Applicative đều tích lũy lỗi; chính **instance và phép kết hợp** xác định hành vi đó.

Một `flatMapResult` nối tuần tự không tự chuyển thành công cụ thu tất cả lỗi. Điều này phản ánh bản chất của **phụ thuộc dữ liệu**: bước sau chỉ chạy khi bước trước đã cung cấp giá trị dùng được.

## 10. `Promise` và chuỗi bất đồng bộ: đừng nhầm hai kênh lỗi

`Promise.then` trong JavaScript có hành vi nối bước gần với trực giác `flatMap`. Khi callback trả Promise, `then` sẽ tiếp nhận trạng thái Promise được trả thay vì để nguyên Promise lồng nhau:

```ts
function loadNumber(): Promise<number> {
  return Promise.resolve(10);
}

function doubleAsync(n: number): Promise<number> {
  return Promise.resolve(n * 2);
}

const task = loadNumber().then(doubleAsync);
// Promise<number> hoàn thành với 20.
```

Tuy nhiên, `Promise` có quy tắc riêng về scheduling, thenable, exception và rejection. Nó cũng **không đồng nghĩa với lazy evaluation**: gọi hàm tạo Promise có thể bắt đầu tác vụ ngay. Khi áp dụng thuật ngữ Monad cho Promise, cần chọn mô hình quan sát phù hợp, tránh coi mọi đặc điểm runtime đều giống một Monad thuần.

Phân biệt hai hình thức thất bại:

```ts
const businessFailure: Promise<Result<number, QuoteError>> =
  Promise.resolve(failure("unknown_product"));

const networkFailure: Promise<Result<number, QuoteError>> =
  Promise.reject(new Error("network failure"));
```

`businessFailure` là Promise **fulfilled** với một giá trị Result lỗi; `networkFailure` là Promise **rejected** và không có `Result` được truyền tới callback thành công. `flatMapResult` không tự bắt Promise rejection.

### 10.1. Tách tác dụng phụ tại ranh giới

Một ứng dụng có thể nhận repository như một phụ thuộc của lớp điều phối:

```ts
type ProductRepository = Readonly<{
  load: (sku: string) => Promise<Product | undefined>;
}>;
```

Sau đó kiểm tra request, gọi repository và dùng các hàm nghiệp vụ thuần:

```ts
async function quoteFromRepository(
  request: PurchaseRequest,
  repo: ProductRepository,
): Promise<Result<Quote, QuoteError>> {
  const checked = validateRequest(request);
  if (!checked.ok) return checked;

  try {
    const product = await repo.load(checked.value.sku);

    if (product === undefined) {
      return failure("unknown_product");
    }

    const matched: Matched = {
      request: checked.value,
      product,
    };

    return flatMapResult(ensureStock(matched), makeQuote);
  } catch {
    return failure("network_error");
  }
}
```

`quoteFromRepository` không thuần vì gọi I/O. `validateRequest`, `ensureStock` và `makeQuote` có thể kiểm thử độc lập bằng dữ liệu cố định. Đây là cách dùng **functional core, imperative shell**: quyết định nghiệp vụ ở hàm thuần, tương tác với hệ thống ngoài ở lớp điều phối.

Trong hệ thống thật, `catch` nên phân biệt lỗi dự kiến (timeout, không kết nối được) với lỗi lập trình, có cơ chế logging/retry thích hợp; thao tác đọc tồn kho trên snapshot cũng không thay thế transaction và khóa chống xung đột khi thực sự đặt hàng. Monad không tự quản lý idempotency hay rollback.

## 11. Nhiều phần tử: `traverse`/`sequence` là bài toán khác

Giả sử có một mảng chuỗi, mỗi chuỗi có thể parse thất bại:

```ts
function parsePositiveInt(text: string): Result<number, string> {
  const n = Number(text);
  return Number.isSafeInteger(n) && n > 0
    ? success(n)
    : failure("invalid_positive_integer");
}

const each = ["2", "5", "bad"].map(parsePositiveInt);
// Array<Result<number, string>>
```

`map` tạo **mảng các Result**. Nếu muốn kết quả là **một Result chứa cả mảng**, cần một phép thu kết quả theo chính sách xác định, ví dụ `traverse` fail-fast:

```ts
function traverseResultArray<A, B, E>(
  items: ReadonlyArray<A>,
  f: (value: A) => Result<B, E>,
): Result<ReadonlyArray<B>, E> {
  const output: B[] = [];

  for (const item of items) {
    const mapped = f(item);
    if (!mapped.ok) return mapped;
    output.push(mapped.value);
  }

  return success(output);
}

traverseResultArray(["2", "5"], parsePositiveInt);
// success([2, 5])

traverseResultArray(["2", "bad", "5"], parsePositiveInt);
// failure("invalid_positive_integer")

traverseResultArray([], parsePositiveInt);
// success([])
```

`traverseResultArray` chuyển `Array<A>` thành `Result<Array<B>, E>` khi callback có kiểu `A → Result<B, E>`. Nếu đã có `Array<Result<A,E>>`, phép `sequence` tương ứng chuyển thành `Result<Array<A>,E>`.

Điểm khác biệt:

- **`flatMap`:** nối các bước phụ thuộc trong một ngữ cảnh.
- **`traverse`:** áp dụng phép biến đổi có ngữ cảnh cho nhiều phần tử rồi thu kết quả.
- **`sequence`:** thu các giá trị đã có ngữ cảnh thành một kết quả chứa cấu trúc.

Với callback thuần và có kết thúc, phiên bản `traverse` trên có kết quả tương ứng với `sequence(items.map(f))`. Nhưng `items.map(f)` đánh giá **tất cả** callback trước khi `sequence` xử lý, còn `traverseResultArray` có thể dừng ở lỗi đầu tiên. Khi callback có hiệu ứng hoặc có thể không kết thúc, sự khác biệt về thời điểm thực thi cần được xem xét.

## 12. Khi nào chuỗi Monad được coi là thuần?

`flatMap` là một **cách hợp thành**, không phải công cụ tự động loại bỏ tác dụng phụ. Ví dụ sau dùng callback có trạng thái ẩn:

```ts
let counter = 0;

const observed = flatMapOption(some(5), (n) => {
  counter += 1; // Tác dụng phụ: sửa biến bên ngoài.
  return some(n + counter);
});
```

Với callback này, chạy lại có thể thay đổi kết quả. Điều đó làm những phép refactor dựa trên quy luật đại số khó chứng minh bằng nghĩa hàm thuần.

Cách tiếp cận có kiểm soát:

1. Đưa đầu vào cần thiết thành tham số thay vì đọc biến ẩn.
2. Biểu diễn trạng thái thay đổi bằng giá trị bất biến, trả trạng thái mới nếu phù hợp.
3. Đặt I/O, thời gian, random, giao dịch ở tầng điều phối hoặc một abstraction về hiệu ứng được định nghĩa rõ.
4. Khi dùng các luật Monad, xác định **kiểu tương đương** cần bảo toàn: giá trị, lỗi, thứ tự tác dụng phụ, thời điểm thực thi hay danh tính tham chiếu.

Trong chương trình thực tế, có thể kết hợp kiểu Monad với thủ tục, vòng lặp và đối tượng. Mục tiêu là **hợp đồng dễ hiểu và dễ kiểm thử**, không phải loại bỏ mọi câu lệnh `if`.

## 13. Các lỗi thiết kế dễ gặp

### Lỗi 1 — `map` trả về ngữ cảnh lồng mà không chủ ý

```ts
mapOption(some(8), halfIfEven);     // Option<Option<number>>
flatMapOption(some(8), halfIfEven); // Option<number>
```

Chọn `flatMap` nếu bước sau thực sự là `A → Option<B>` và muốn tiếp tục trong **một lớp Option**.

### Lỗi 2 — Làm mất lý do thất bại

Đổi mọi `Result.err` thành `none` khiến ứng dụng không phân biệt “không tồn tại” với “không có quyền” hay “mất kết nối”. Chỉ bỏ thông tin lỗi khi nghiệp vụ cho phép và có bước chuyển rõ ràng.

### Lỗi 3 — Dùng giá trị falsy làm dấu hiệu không có kết quả

`0`, `false`, `""` vẫn có thể hợp lệ. Kiểm tra `kind` hoặc `ok` để phân biệt lớp trạng thái với nội dung.

### Lỗi 4 — Tưởng `flatMapResult` tự bắt ngoại lệ

Nếu callback ném `throw`, lỗi sẽ đi theo cơ chế ngoại lệ. `flatMapResult` chỉ xử lý **giá trị Result trả về**. Quyết định chuyển ngoại lệ thành `failure` phải nằm tại ranh giới thích hợp.

### Lỗi 5 — Tưởng Monad tự bảo đảm giao dịch

Lỗi được trả sau một lần gửi thanh toán không tự hoàn tiền; một lần retry không tự tránh giao dịch trùng. Cần idempotency, transaction, khóa và chính sách lỗi riêng.

### Lỗi 6 — Đổi thứ tự các bước vì thấy luật kết hợp

Luật kết hợp chỉ cho phép **đổi cách nhóm**, giữ thứ tự thực hiện. Không thể tự đưa bước tính tiền lên trước kiểm tra dữ liệu, hoặc đổi bất kỳ hai callback nào có phụ thuộc và tác dụng phụ.

### Lỗi 7 — Tạo abstraction quá sâu

TypeScript không hỗ trợ higher-kinded types trực tiếp giống một số ngôn ngữ thiên FP. Các hàm `flatMapOption`/`flatMapResult` rõ tên có thể phù hợp hơn một framework trừu tượng nếu phạm vi ứng dụng nhỏ.

## 14. Kiểm thử luồng thành công và từng điểm thất bại

Với `buildQuote`, nên kiểm thử các trường hợp sau:

| Đầu vào | Kết quả mong đợi |
| --- | --- |
| `{ sku: "BOOK", quantity: 2 }` | Thành công, tổng `240000 VND` |
| `{ sku: "BOOK", quantity: 0 }` | Lỗi `invalid_quantity` |
| `{ sku: "MISSING", quantity: 1 }` | Lỗi `unknown_product` |
| `{ sku: "BOOK", quantity: 9 }` | Lỗi `out_of_stock` |
| Sản phẩm có giá âm hoặc vượt phạm vi số an toàn | Lỗi `invalid_price` |

Các tính chất cần xác minh:

- **Không sửa đầu vào:** `request` và `catalog` vẫn giữ nguyên sau mỗi lời gọi.
- **Tính xác định:** cùng dữ liệu hợp lệ và danh mục cố định cho cùng kết quả.
- **Short-circuit:** khi có lỗi, callback của các bước sau không chạy.
- **Giữ nguyên lỗi:** lý do thất bại được truyền qua các bước nếu chưa có hàm phục hồi.
- **Quy luật Monad:** với các giá trị mẫu, left identity, right identity, associativity đúng theo **nội dung**.
- **Bất biến nghiệp vụ:** tổng tiền là số nguyên an toàn, không âm và được tính từ giá, số lượng phù hợp.

Với các object `some` và `Result`, kiểm tra nội dung bằng **deep equality**, không dùng `===` để suy ra hai giá trị cấu trúc giống nhau vì chúng có thể khác tham chiếu.

## 15. Bài thực hành có lời giải định hướng

### Bài 1 — Nối ba bước Option

Từ `customers`, viết pipeline tìm khách hàng, lấy email rồi chuẩn hóa. Chạy với mã `"C-01"`, `"C-02"` và `"C-99"`. Giải thích vì sao hai trường hợp cuối đều trả `none` và lúc nào cần đổi sang `Result`.

### Bài 2 — So sánh `map` và `flatMap`

Cho `x = some(8)` và `f = halfIfEven`. Dự đoán kiểu/kết quả của `mapOption(x, f)` và `flatMapOption(x, f)`. Nếu `x = none`, `f` có được gọi không?

Đáp án: `some(some(4))`, `some(4)`; với `none`, callback không chạy ở cả hai phép.

### Bài 3 — Giữ lỗi cụ thể

Tạo ba yêu cầu mua hàng: mã không tồn tại, số lượng không hợp lệ và vượt tồn kho. Xác định bước nào phát sinh lỗi, các bước nào bị bỏ qua và lỗi nào tới kết quả cuối.

### Bài 4 — Chứng minh luật Monad

Với `m = some(8)`, `f = halfIfEven` và `g(n) = some("value=" + n)`, đối chiếu:

```ts
const m: Option<number> = some(8);
const g = (n: number): Option<string> => some("value=" + n);

const left = flatMapOption(
  flatMapOption(m, halfIfEven),
  g,
);

const right = flatMapOption(
  m,
  (n) => flatMapOption(halfIfEven(n), g),
);

// Cả hai: some("value=4")
```

Giải thích vì sao hai vế chỉ đổi **cách nhóm**, không đổi thứ tự.

### Bài 5 — Tất cả lỗi biểu mẫu

Một biểu mẫu có ba trường kiểm tra độc lập đều sai. `flatMapResult` fail-fast có trả đủ ba lỗi không? Thiết kế `Validation` hoặc một accumulator thu lỗi gồm mã trường, mã lỗi và thông báo.

### Bài 6 — Promise và Result

Phân biệt `Promise.resolve(failure("unknown_product"))` với `Promise.reject(new Error("network"))`. Tại sao chỉ dùng `flatMapResult` không xử lý được trường hợp Promise bị reject?

### Bài 7 — Từ báo giá tới đặt hàng thật

Thiết kế luồng bao gồm nạp giá đáng tin cậy, xác thực yêu cầu, kiểm tra tồn kho, giữ tồn kho, thu tiền và lưu đơn. Chỉ rõ bước nào là hàm thuần, bước nào I/O, thứ tự nào bắt buộc và cơ chế nào cần thiết khi retry hoặc rollback.

### Câu hỏi tự đánh giá

1. Hàm callback của `map` và `flatMap` khác nhau về kiểu kết quả thế nào?
2. Tại sao `flatMap` tránh được `Option<Option<A>>` khi nối một bước trả Option?
3. Khi nào `Option` không chứa đủ thông tin cho nghiệp vụ?
4. `Result` xử lý lỗi dự kiến khác `throw` ở đâu?
5. Ba luật Monad giúp refactor gì và không cho phép thay đổi gì?
6. Vì sao các bước lập báo giá có thứ tự dù đều có thể là hàm thuần?
7. Vì sao Validation tích lũy lỗi cần cách kết hợp khác chuỗi `Result` fail-fast?
8. `Promise` và `Result` có thể biểu diễn hai kênh thất bại riêng biệt như thế nào?
9. `traverse` khác `flatMap` khi làm việc với danh sách ra sao?
10. Tác dụng phụ nào vẫn phải được quản lý ngay cả khi pipeline dùng Monad?

## 16. Từ phép nối tới thiết kế ứng dụng

Mô hình trung tâm của bài là:

```text
f : A → M<B>
g : B → M<C>

M<A> ── flatMap(f) ──> M<B> ── flatMap(g) ──> M<C>
```

Với `Option`, `M` nghĩa là **có thể thiếu giá trị**. Với `Result`, `M` nghĩa là **thành công hoặc thất bại có lý do**. `flatMap` giữ ngữ cảnh đó xuyên qua chuỗi phụ thuộc, và các luật Monad bảo đảm cách nhóm phép nối nhất quán trong mô hình tương đương đã chọn.

Điều quan trọng khi áp dụng Functional Programming là **xác định đúng trạng thái cần biểu diễn**, **thứ tự nghiệp vụ**, **kiểu của từng bước** và **ranh giới tác dụng phụ**. Khi các yếu tố này rõ ràng, `map`, `flatMap`, `Result` và `Option` giúp tổ chức luồng xử lý có thể thiếu hoặc thất bại thành những hàm nhỏ, dễ kiểm thử và dễ giải thích.
