# Hợp thành nhiều bước với kiểu trung gian có ý nghĩa

Trong một ứng dụng thực tế, dữ liệu hiếm khi đi trực tiếp từ đầu vào đến kết quả cuối cùng. Một đơn hàng có thể trải qua các bước: **nhận dữ liệu thô → kiểm tra hợp lệ → tính giá → tạo bản xem trước → lưu hoặc gửi đi**. Nếu mọi bước đều nhận và trả một đối tượng chung chung như `Data`, `object` hoặc `any`, người đọc rất khó biết dữ liệu đang ở trạng thái nào, bước nào đã chạy và bước nào còn thiếu.

**Hợp thành hàm** (*function composition*) giúp kết nối những phép biến đổi nhỏ thành một quy trình lớn. **Kiểu trung gian có ý nghĩa** giúp mô tả chính xác **đầu ra của bước này là đầu vào hợp lệ của bước nào**. Kết hợp hai ý tưởng, ta có một pipeline mà hệ kiểu và tên gọi cùng kể lại câu chuyện nghiệp vụ: dữ liệu vừa parse không đồng nghĩa đã được kiểm tra; đơn hàng hợp lệ không đồng nghĩa đã được tính giá; bản xem trước chưa phải một giao dịch đã được lưu.

Bài thuộc chương **Thiết kế bằng hàm** của module **FUNCTIONAL_PROGRAMMING**, tập trung vào hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, xử lý lỗi bằng `Result`, ranh giới tác dụng phụ và các đánh đổi khi ứng dụng tư duy hàm vào phần mềm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn đạt một quy trình thành chuỗi hàm có **kiểu đầu vào/đầu ra tương thích**.
2. Phân biệt **kiểu biểu diễn dữ liệu** với **kiểu thể hiện trạng thái hoặc bảo đảm nghiệp vụ**.
3. Dùng các kiểu `Raw`, `Validated`, `Priced` và `Preview` để ngăn ghép sai thứ tự các bước.
4. Chọn khi nào nên dùng `type alias`, đối tượng có tên, **branded type** hoặc **discriminated union**.
5. Hợp thành các hàm thuần bằng `compose`/`pipe` và hợp thành phép tính có thể thất bại bằng `map`/`flatMap` của `Result`.
6. Giải thích vì sao kiểu không thể thay thế **kiểm tra đầu vào lúc chạy**, đặc biệt khi nhận JSON hoặc dữ liệu mạng.
7. Đặt I/O ở ranh giới thay vì giấu việc ghi dữ liệu, gọi mạng hoặc gửi email trong các bước được giả định là thuần.
8. Thiết kế kiểm thử theo từng chuyển trạng thái, kiểm thử toàn pipeline và đánh giá độ phức tạp của các kiểu trung gian.

## 2. Hợp thành là nối các hợp đồng hàm

Cho hai hàm:

\[
f: A \rightarrow B
\qquad\text{và}\qquad
g: B \rightarrow C
\]

Ta có thể tạo một hàm mới:

\[
g\circ f: A \rightarrow C
\]

với định nghĩa:

\[
(g\circ f)(a)=g(f(a)).
\]

Ví dụ TypeScript:

```ts
const trim = (input: string): string => input.trim();
const toUpperCase = (input: string): string => input.toUpperCase();
const addPrefix = (input: string): string => "Mã: " + input;

function formatCode(raw: string): string {
  return addPrefix(toUpperCase(trim(raw)));
}

console.log(formatCode("  fp-001 ")); // "Mã: FP-001"
```

Ở đây, mỗi bước nhận `string` và trả `string`. Kiểu tương thích nên việc nối các bước khá đơn giản.

Nhưng khi một quy trình có nhiều bước khác ngữ nghĩa, việc chỉ dùng `string` hoặc `number` cho mọi trạng thái có thể **che giấu lỗi**:

```ts
function parsePrice(raw: string): number {
  return Number(raw);
}

function applyDiscount(price: number): number {
  return price * 0.9;
}

// TypeScript cho phép, nhưng dữ liệu chưa được xác thực.
const suspicious = applyDiscount(parsePrice("not-a-number"));
// NaN
```

Vấn đề không phải cú pháp hợp thành; vấn đề là **hợp đồng giữa hai bước quá yếu**. Hàm `parsePrice` trả kiểu `number` nhưng giá trị có thể là `NaN`, vô hạn hoặc số âm trong khi `applyDiscount` có thể mong một số tiền hợp lệ.

### Điều kiện cơ bản của pipeline

Với chuỗi:

\[
A\xrightarrow{f}B\xrightarrow{g}C\xrightarrow{h}D
\]

mỗi bước cần:

- Một **kiểu đầu vào** thể hiện yêu cầu của bước đó.
- Một **kiểu đầu ra** phản ánh những gì bước đó thực sự đã bảo đảm.
- Quy tắc rõ về trường hợp **thất bại** nếu không thể tạo kết quả hợp lệ.
- Sự phân biệt giữa **phép biến đổi giá trị** và **thao tác có tác dụng phụ**.

Hệ kiểu kiểm tra sự tương thích tĩnh, còn điều kiện nghiệp vụ phải được cài đặt và kiểm thử một cách đúng đắn.

## 3. Kiểu trung gian nên nói điều gì?

Đặt tên một kiểu trung gian không chỉ nhằm giảm số dòng khai báo. Tên kiểu nên trả lời: **“Tại thời điểm này, dữ liệu có nghĩa gì và đã thỏa điều kiện nào?”**

Ví dụ một pipeline đơn hàng:

| Giai đoạn | Kiểu minh họa | Bảo đảm mong muốn |
| --- | --- | --- |
| Nhận đầu vào | `RawOrder` | Dữ liệu mới nhận, chưa tin cậy |
| Xác thực | `ValidatedOrder` | Có mã đơn, số lượng nguyên dương, đơn giá không âm |
| Tính giá | `PricedOrder` | Có tổng tiền đã tính và kiểm tra giới hạn |
| Trình bày | `OrderPreview` | Có nội dung và số tiền để hiển thị |
| Ghi dữ liệu | `PersistedOrder` hoặc kết quả lưu | Đã có xác nhận từ nơi lưu trữ |

Các kiểu khác nhau là hữu ích vì chúng thể hiện **những bảo đảm khác nhau**. Một `OrderPreview` không nên được diễn giải như bằng chứng đã thanh toán; một `ValidatedOrder` không nên được dùng như hóa đơn đã tính tiền.

```mermaid
flowchart LR
  A["RawOrder"] -->|"validate"| B["ValidatedOrder"]
  B -->|"price"| C["PricedOrder"]
  C -->|"render"| D["OrderPreview"]
  C -->|"lệnh I/O tại ranh giới"| E["Kết quả lưu"]
```

Sơ đồ thể hiện **chuyển trạng thái về mặt ý nghĩa**. Mỗi mũi tên nên có một hợp đồng rõ; không phải mọi mũi tên đều là phép tính thuần. Lưu trữ và gửi thông báo là tác dụng phụ nên cần ranh giới xử lý lỗi riêng.

### Kiểu trung gian tốt khác gì đối tượng tùy ý?

Một kiểu tốt:

- Có **tên gắn với một khái niệm nghiệp vụ**.
- Chỉ chứa dữ liệu phù hợp với giai đoạn hiện tại.
- Là **đầu ra cụ thể** của một bước và **đầu vào cụ thể** của bước kế tiếp.
- Giảm nhu cầu kiểm tra đi kiểm tra lại những điều kiện đã được bảo đảm.
- Không hứa hẹn quá mức: tên `PaidOrder` chỉ đúng khi hệ thống thật đã xác nhận thanh toán.

Một kiểu như `Step2Data` hoặc `ProcessedThing` thường kém hơn `ValidatedOrder` vì không nói được sự khác nhau về ý nghĩa.

## 4. Từ `unknown` đến `RawOrder`: xác định ranh giới tin cậy

Dữ liệu bên ngoài — JSON, form, API hoặc file — không thể tự động đáng tin cậy chỉ vì ta khai báo kiểu TypeScript.

```ts
type RawOrder = Readonly<{
  orderId: unknown;
  quantity: unknown;
  unitPriceVnd: unknown;
}>;

// Minh họa dữ liệu thô từ một nguồn bên ngoài.
const raw: RawOrder = {
  orderId: " A-001 ",
  quantity: 2,
  unitPriceVnd: 125_000,
};
```

`unknown` yêu cầu mã phải **kiểm tra kiểu trước khi dùng**. Đây là lựa chọn tốt ở ranh giới không tin cậy; khác với `any`, `unknown` không cho phép tự ý cộng, nhân hay truy cập thuộc tính mà không thu hẹp kiểu.

Nếu dữ liệu bắt đầu từ chuỗi JSON:

```ts
const requestBody: unknown = JSON.parse(
  '{"orderId":"A-001","quantity":2,"unitPriceVnd":125000}',
);
```

`JSON.parse` có thể thất bại nếu chuỗi không hợp lệ, và sau parse ta vẫn phải kiểm tra **hình dạng** dữ liệu. Không nên khẳng định `JSON.parse(...) as ValidatedOrder` là đủ để “xác thực”; ép kiểu không thực hiện kiểm tra nào lúc chạy.

### Vì sao không dùng luôn `ValidatedOrder`?

Nếu hàm nhận trực tiếp `ValidatedOrder` ngay tại ranh giới mạng, hệ thống có nguy cơ **tin một lời hứa kiểu tĩnh chưa được thực thi**. Tốt hơn, đặt hàm kiểm tra riêng để chuyển dữ liệu chưa tin cậy thành dạng đã được chứng nhận bởi quy tắc nghiệp vụ.

Trong thực tế, nên tách:

1. **Kiểm tra cấu trúc:** Đúng trường, đúng kiểu nguyên thủy, xử lý trường thiếu/thừa.
2. **Kiểm tra ngữ nghĩa:** Số lượng dương, đơn giá không âm, mã đơn hợp lệ, giới hạn giá trị.
3. **Kiểm tra quy tắc có ngữ cảnh:** Hàng còn kho, người dùng có quyền, khuyến mãi còn hiệu lực — có thể cần I/O nên không phải lúc nào thực hiện thuần.

Những bảo đảm khác nhau có thể xứng đáng với **những kiểu trung gian khác nhau** nếu chúng được nhiều bước tiêu thụ.

## 5. Branded type: phân biệt những con số khác nghĩa

Trong TypeScript, `number` có thể dùng cho nhiều khái niệm: số lượng, đơn giá, tỷ lệ, khoảng cách hoặc mã định danh. Nhưng hai giá trị cùng kiểu nguyên thủy không nhất thiết thay thế được cho nhau.

Ta có thể dùng **branded type** để đánh dấu khác biệt ở thời điểm kiểm tra kiểu:

```ts
type Quantity = number & { readonly __brand: "Quantity" };
type Vnd = number & { readonly __brand: "Vnd" };
type OrderId = string & { readonly __brand: "OrderId" };

type ValidatedOrder = Readonly<{
  orderId: OrderId;
  quantity: Quantity;
  unitPriceVnd: Vnd;
}>;
```

Nếu hàm cần `Quantity`, TypeScript không chấp nhận một `number` thông thường ở vị trí đó nếu chưa chuyển kiểu có chủ ý. Điều này giúp hạn chế nhầm **số lượng** với **đơn giá** khi các tên biến hoặc API phức tạp.

**Giới hạn quan trọng:** Brand không tồn tại ở runtime. Một phép ép kiểu `as Quantity` có thể bị lạm dụng để qua mặt kiểm tra; brand chỉ đáng tin nếu chỉ được tạo bởi những hàm đã **kiểm tra điều kiện cần thiết** và mã khác không tự ý giả mạo.

### Khi nào brand đáng dùng?

Nên cân nhắc khi:

- Hai giá trị có cùng kiểu nền nhưng **khác đơn vị hoặc quy tắc**.
- Nhầm lẫn giữa chúng từng gây lỗi hoặc có hậu quả lớn.
- Có quy trình **xác thực/chuyển đổi tập trung**.
- Nhiều hàm tiêu thụ loại giá trị đó.

Với một ứng dụng nhỏ có hai biến đơn giản, việc đặt tên rõ `quantity` và `unitPriceVnd` có thể đã đủ. Không phải mọi số hay chuỗi đều cần được brand.

## 6. Ví dụ xuyên suốt: kiểu đầu vào, lỗi và kết quả

Ta xây dựng một pipeline đơn hàng có ba loại trạng thái chính và lỗi có cấu trúc. Các đoạn mã dưới đây tạo thành một ví dụ **có thể ghép trong cùng tệp TypeScript** theo thứ tự.

```ts
type Quantity = number & { readonly __brand: "Quantity" };
type Vnd = number & { readonly __brand: "Vnd" };
type OrderId = string & { readonly __brand: "OrderId" };

type RawOrder = Readonly<{
  orderId: unknown;
  quantity: unknown;
  unitPriceVnd: unknown;
}>;

type ValidatedOrder = Readonly<{
  orderId: OrderId;
  quantity: Quantity;
  unitPriceVnd: Vnd;
}>;

type PricedOrder = Readonly<{
  orderId: OrderId;
  quantity: Quantity;
  subtotalVnd: Vnd;
  shippingVnd: Vnd;
  totalVnd: Vnd;
}>;

type OrderPreview = Readonly<{
  title: string;
  totalLabel: string;
  totalVnd: Vnd;
}>;

type DomainError =
  | Readonly<{
      type: "INVALID_INPUT";
      field: "orderId" | "quantity" | "unitPriceVnd";
      reason: string;
    }>
  | Readonly<{
      type: "AMOUNT_OVERFLOW";
      operation: "subtotal" | "total";
    }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function ok<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}
```

Một số quyết định thiết kế:

- `RawOrder` dùng `unknown` vì các trường chưa được kiểm tra.
- `ValidatedOrder` chỉ xuất hiện khi kiểm tra đầu vào thành công.
- `PricedOrder` bổ sung thông tin tiền đã tính.
- `OrderPreview` là dữ liệu phục vụ hiển thị, không phải bản ghi thanh toán.
- `DomainError` có nhãn phân biệt, cho phép người gọi phân loại nguyên nhân.

Chữ `Vnd` ở đây biểu diễn **số nguyên đơn vị đồng** trong một ví dụ đơn giản. Với ứng dụng tài chính thực tế, cần xác định phạm vi giá trị, cách làm tròn, tiền tệ và có thể sử dụng số nguyên chính xác lớn hoặc kiểu decimal. Brand không tự xử lý được sai số số học.

## 7. Giai đoạn 1 — Xác thực và tạo `ValidatedOrder`

Một hàm kiểm tra thuần nhận dữ liệu thô và tạo `Result<ValidatedOrder, DomainError>`. Nó không chạm mạng, cơ sở dữ liệu hoặc đồng hồ.

```ts
function validateOrder(
  raw: RawOrder,
): Result<ValidatedOrder, DomainError> {
  if (typeof raw.orderId !== "string") {
    return err({
      type: "INVALID_INPUT",
      field: "orderId",
      reason: "Mã đơn phải là chuỗi",
    });
  }

  const orderId = raw.orderId.trim();

  if (orderId.length === 0 || orderId.length > 64) {
    return err({
      type: "INVALID_INPUT",
      field: "orderId",
      reason: "Mã đơn rỗng hoặc quá dài",
    });
  }

  if (
    typeof raw.quantity !== "number"
    || !Number.isSafeInteger(raw.quantity)
    || raw.quantity <= 0
  ) {
    return err({
      type: "INVALID_INPUT",
      field: "quantity",
      reason: "Số lượng phải là số nguyên an toàn dương",
    });
  }

  if (
    typeof raw.unitPriceVnd !== "number"
    || !Number.isSafeInteger(raw.unitPriceVnd)
    || raw.unitPriceVnd < 0
  ) {
    return err({
      type: "INVALID_INPUT",
      field: "unitPriceVnd",
      reason: "Đơn giá phải là số nguyên an toàn không âm",
    });
  }

  return ok({
    orderId: orderId as OrderId,
    quantity: raw.quantity as Quantity,
    unitPriceVnd: raw.unitPriceVnd as Vnd,
  });
}
```

Hàm trả về một trong hai dạng:

```ts
const good = validateOrder({
  orderId: " A-001 ",
  quantity: 2,
  unitPriceVnd: 125_000,
});
// Ok({ orderId: "A-001", quantity: 2, unitPriceVnd: 125000 })

const bad = validateOrder({
  orderId: "A-002",
  quantity: -3,
  unitPriceVnd: 125_000,
});
// Err({ type: "INVALID_INPUT", field: "quantity", ... })
```

**Tại sao đây là kiểu trung gian có ý nghĩa?** `ValidatedOrder` cho thấy các điều kiện cấu trúc và miền giá trị đã được kiểm tra. Những bước phía sau không phải lặp lại `typeof` và `Number.isSafeInteger` cho từng trường.

Tuy nhiên, bảo đảm này chỉ đúng **nếu giá trị được tạo qua quy trình được tin cậy**. TypeScript có thể bị qua mặt bằng ép kiểu, `any` hoặc dữ liệu mutable. Để giữ hợp đồng, hãy hạn chế nơi tạo brand, dùng dữ liệu bất biến và kiểm soát nguồn đầu vào.

## 8. Giai đoạn 2 — Tính giá và tạo `PricedOrder`

Bước tính giá chỉ nhận `ValidatedOrder`, không nhận `RawOrder`. Ta thêm một chính sách giá là cấu hình được cung cấp từ bên ngoài:

```ts
type PricingPolicy = Readonly<{
  freeShippingThresholdVnd: Vnd;
  standardShippingFeeVnd: Vnd;
}>;

function priceOrder(
  order: ValidatedOrder,
  policy: PricingPolicy,
): Result<PricedOrder, DomainError> {
  const subtotal = order.quantity * order.unitPriceVnd;

  if (!Number.isSafeInteger(subtotal) || subtotal < 0) {
    return err({
      type: "AMOUNT_OVERFLOW",
      operation: "subtotal",
    });
  }

  const shipping = subtotal >= policy.freeShippingThresholdVnd
    ? 0
    : policy.standardShippingFeeVnd;

  const total = subtotal + shipping;

  if (!Number.isSafeInteger(total) || total < 0) {
    return err({
      type: "AMOUNT_OVERFLOW",
      operation: "total",
    });
  }

  return ok({
    orderId: order.orderId,
    quantity: order.quantity,
    subtotalVnd: subtotal as Vnd,
    shippingVnd: shipping as Vnd,
    totalVnd: total as Vnd,
  });
}
```

Tại đây có **hai nhóm bảo đảm**:

1. `ValidatedOrder` bảo đảm số lượng và đơn giá có giá trị phù hợp.
2. `PricedOrder` bảo đảm đã tính xong tổng tiền và các kết quả không vượt giới hạn số nguyên an toàn của mô hình.

`priceOrder` vẫn trả `Result` vì ngay cả khi từng đầu vào là số an toàn, **phép nhân hoặc phép cộng** vẫn có thể vượt miền số an toàn.

Chính sách `PricingPolicy` cũng phải được xác thực tại nơi tạo ra nó; ví dụ giả định hai giá trị cấu hình là `Vnd` hợp lệ. Nếu cấu hình đến từ JSON hoặc biến môi trường chưa kiểm tra, cần một bước `validatePricingPolicy` riêng ở ranh giới.

### Vì sao không đổi `ValidatedOrder` thành `PricedOrder` bằng cách gắn thêm field tại chỗ?

Trong hàm `priceOrder` ở trên, nhánh thành công dùng `return ok({ ... })` để tạo một **đối tượng mới** từ các trường đã được xác thực và các giá trị vừa tính. Hàm không sửa `order`, không thêm thuộc tính vào đối tượng của người gọi và không làm cho những tham chiếu khác bất ngờ thấy một trạng thái đã thay đổi.

Việc trả một `PricedOrder` mới giúp dấu vết dữ liệu và ranh giới kiểu rõ ràng hơn. Bất biến ở mức TypeScript vẫn cần được hỗ trợ bằng cách kiểm soát tham chiếu mutable hoặc đóng băng/sao chép dữ liệu khi thực sự cần bảo đảm ở runtime.

## 9. Giai đoạn 3 — Tạo bản xem trước từ dữ liệu đã có giá

Một bước trình bày không cần biết cách parse đầu vào hay tính tiền. Nó chỉ cần `PricedOrder`:

```ts
function renderPreview(order: PricedOrder): OrderPreview {
  return {
    title: "Đơn " + order.orderId,
    totalLabel: order.totalVnd.toLocaleString("vi-VN") + " đ",
    totalVnd: order.totalVnd,
  };
}
```

Kiểu hàm:

\[
\operatorname{renderPreview}:
PricedOrder \rightarrow OrderPreview
\]

Bước này có thể xem là **hàm thuần theo hợp đồng trình bày** nếu locale, quy tắc định dạng và môi trường thực thi được kiểm soát phù hợp. Trong ví dụ, locale được ghi rõ, nhưng hệ thống quốc tế hóa thực tế có thể cần tiêm bộ định dạng hoặc chính sách hiển thị đã xác định.

Lưu ý sự khác nhau:

- `PricedOrder`: dữ liệu giá **đã tính**, có thể dùng cho các quy trình nghiệp vụ tiếp theo.
- `OrderPreview`: dữ liệu **trình bày** cho người dùng; không chứng minh hóa đơn đã được lưu hoặc thanh toán.

Kiểu trung gian giúp ngăn những đoạn mã “mang bản xem trước đi ghi như một hóa đơn đã thu tiền” chỉ vì chúng đều có `totalVnd`.

## 10. Ghép các bước có thể thất bại bằng Result

Vấn đề còn lại: `validateOrder` và `priceOrder` đều có thể trả lỗi, trong khi `renderPreview` chỉ biến đổi giá trị thành công.

Ta định nghĩa hai thao tác:

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B,
): Result<B, E> {
  if (result.ok === false) return result;
  return ok(transform(result.value));
}

function flatMapResult<A, B, E>(
  result: Result<A, E>,
  next: (value: A) => Result<B, E>,
): Result<B, E> {
  if (result.ok === false) return result;
  return next(result.value);
}
```

- `mapResult`: callback `A → B` **không thể trả một Result lỗi mới theo hợp đồng**; nó chỉ biến đổi khi có `Ok`.
- `flatMapResult`: callback `A → Result<B,E>` có thể trả **lỗi của bước tiếp theo** và không tạo một Result lồng nhau.
- Cả hai giữ nguyên `Err` của bước trước và không gọi callback nếu đã thất bại.

Pipeline hoàn chỉnh:

```ts
function makePreview(
  raw: RawOrder,
  policy: PricingPolicy,
): Result<OrderPreview, DomainError> {
  const validated = validateOrder(raw);

  const priced = flatMapResult(
    validated,
    (order) => priceOrder(order, policy),
  );

  return mapResult(priced, renderPreview);
}
```

Mỗi bước được nối đúng kiểu:

\[
RawOrder
\xrightarrow{\text{validate}}
Result<ValidatedOrder, Error>
\xrightarrow{\text{flatMap price}}
Result<PricedOrder, Error>
\xrightarrow{\text{map render}}
Result<OrderPreview, Error>
\]

Ở đây ký hiệu `Error` trong sơ đồ là tên rút gọn của `DomainError`.

Khi validate lỗi, `priceOrder` và `renderPreview` không chạy. Khi tính giá báo overflow, `renderPreview` không chạy. Nếu mọi bước thành công, ta nhận đúng `OrderPreview`.

### Ví dụ gọi hoàn chỉnh

```ts
const policy: PricingPolicy = {
  freeShippingThresholdVnd: 500_000 as Vnd,
  standardShippingFeeVnd: 30_000 as Vnd,
};

const success = makePreview(
  { orderId: "A-001", quantity: 2, unitPriceVnd: 125_000 },
  policy,
);
// Ok({
//   title: "Đơn A-001",
//   totalLabel: "280.000 đ",
//   totalVnd: 280000
// })

const invalid = makePreview(
  { orderId: "", quantity: 2, unitPriceVnd: 125_000 },
  policy,
);
// Err({ type: "INVALID_INPUT", field: "orderId", ... })
```

Giá `2 × 125.000 = 250.000` chưa đạt ngưỡng miễn phí vận chuyển, nên tổng là `250.000 + 30.000 = 280.000`.

Hai câu lệnh `as Vnd` ở ví dụ trên giả định chính sách **đã được xác thực**. Trong sản phẩm thật, không nên cấp phát brand bằng ép kiểu tùy tiện ở mọi nơi; hãy tạo policy qua một hàm khởi tạo có kiểm tra và chỉ cho phép các bước khác nhận dữ liệu từ nơi đó.

## 11. Vì sao `map` và `flatMap` là hai phép khác nhau?

Xét `validateOrder(raw)` trả `Result<ValidatedOrder, DomainError>`. Nếu gọi:

```ts
const nested = mapResult(
  validateOrder(raw),
  (order) => priceOrder(order, policy),
);
// Result<Result<PricedOrder, DomainError>, DomainError>
```

Từ `Result` bên ngoài, callback đã tạo **một Result khác**, nên kiểu bị lồng. Nếu bước sau là phép tính cũng có thể thất bại, dùng `flatMapResult` để kết quả có dạng:

```ts
const flat = flatMapResult(
  validateOrder(raw),
  (order) => priceOrder(order, policy),
);
// Result<PricedOrder, DomainError>
```

Có thể ghi nhớ:

| Callback | Thao tác | Kiểu đầu ra |
| --- | --- | --- |
| `A → B` | `map` trên `Result<A,E>` | `Result<B,E>` |
| `A → Result<B,E>` | `map` | `Result<Result<B,E>,E>` |
| `A → Result<B,E>` | `flatMap` | `Result<B,E>` |

Đây là mối liên hệ thực dụng giữa **Functor** (biến đổi bên trong ngữ cảnh) và **Monad** (nối các phép tính có cùng kiểu ngữ cảnh). Không cần dùng hệ thống typeclass phức tạp để áp dụng điều này cho một pipeline cụ thể.

## 12. Dùng `pipe` khi mọi bước đều trả giá trị thuần

Không phải pipeline nào cũng cần `Result`. Nếu từng bước là hàm thuần chắc chắn trả giá trị, một helper `pipe` nhỏ có thể làm rõ luồng dữ liệu:

```ts
function pipe2<A, B, C>(
  first: (a: A) => B,
  second: (b: B) => C,
): (a: A) => C {
  return (a) => second(first(a));
}

function pipe3<A, B, C, D>(
  first: (a: A) => B,
  second: (b: B) => C,
  third: (c: C) => D,
): (a: A) => D {
  return (a) => third(second(first(a)));
}

const normalizeCode = pipe3(
  (value: string) => value.trim(),
  (value: string) => value.toUpperCase(),
  (value: string) => "ORDER-" + value,
);

console.log(normalizeCode(" a001 ")); // "ORDER-A001"
```

Một lợi ích của khai báo `pipe3<A,B,C,D>` là TypeScript kiểm tra kiểu của **các mũi nối**. Nếu bước thứ nhất trả `number` mà bước thứ hai chỉ nhận `User`, đoạn mã không tương thích kiểu thông thường sẽ báo lỗi.

Nhưng helper tổng quát không phải lúc nào tốt hơn một hàm bình thường:

```ts
function normalizeCodeSimple(value: string): string {
  return "ORDER-" + value.trim().toUpperCase();
}
```

Hai phiên bản giải quyết cùng bài toán; phiên bản ngắn có thể dễ đọc hơn. Dùng `pipe` khi nó thực sự làm **trình tự biến đổi và hợp đồng giữa các bước** trở nên sáng sủa.

### Phân biệt `compose` và `pipe`

Trong nhiều thư viện:

- `compose(f, g)(x)` thường chạy `g` trước rồi `f`: đọc từ phải sang trái.
- `pipe(x, f, g)` hoặc `pipe(f, g)(x)` tùy API thường diễn đạt chạy `f` rồi `g`: đọc từ trái sang phải.

Tên hàm và chữ ký phụ thuộc thư viện. Đừng đoán bằng thói quen; hãy xem kiểu và ví dụ cụ thể, đặc biệt khi dùng API có hàm nhiều tham số.

## 13. Khi kiểu trung gian là một bảo đảm nghiệp vụ

Không phải mọi bước biến đổi đều chỉ “thêm vài trường”. Đôi khi kiểu trung gian mang một **bất biến nghiệp vụ** (*invariant*).

Ví dụ một đơn hàng đã có địa chỉ hợp lệ và phương thức vận chuyển:

```ts
type Address = Readonly<{
  street: string;
  city: string;
}>;

type ShippableOrder = Readonly<{
  orderId: OrderId;
  address: Address;
  shippingMethod: "standard" | "express";
}>;
```

Tên `ShippableOrder` gợi ý rằng đơn hàng **đủ điều kiện về dữ liệu để bắt đầu quy trình vận chuyển**. Nhưng việc “đủ điều kiện” có thể còn cần kiểm tra kho hàng, hạn chế địa lý, trạng thái thanh toán hoặc quyền thao tác.

Do đó:

- Nếu kiểu chỉ bảo đảm **có địa chỉ và phương thức giao hàng**, hãy đặt tên hoặc tài liệu hóa chính xác bảo đảm đó.
- Nếu kiểu mang nghĩa **được phép giao hàng về nghiệp vụ**, phải xác thực đầy đủ những điều kiện liên quan trước khi tạo nó.
- Nếu điều kiện phụ thuộc vào dữ liệu bên ngoài **có thể thay đổi**, bản bảo đảm có thể cần thời điểm kiểm tra, phiên bản hoặc xác nhận lại tại lúc thực thi.

**Kiểu trung gian không thay thế kiểm tra điều kiện biến động theo thời gian.** Đơn hàng được xác nhận còn hàng lúc 10 giờ không có nghĩa kho vẫn còn hàng khi gửi yêu cầu xuất kho lúc 11 giờ.

## 14. Discriminated union cho các trạng thái loại trừ nhau

Nếu một đối tượng dùng nhiều cờ Boolean, nó có thể biểu diễn những trạng thái vô nghĩa:

```ts
type WeakJob = {
  isPending: boolean;
  isRunning: boolean;
  isDone: boolean;
  error?: string;
};

// Có thể tạo trạng thái mâu thuẫn:
const impossible: WeakJob = {
  isPending: true,
  isRunning: true,
  isDone: true,
};
```

Một **discriminated union** giúp diễn đạt những trạng thái **loại trừ nhau**:

```ts
type JobState<T, E> =
  | Readonly<{ status: "pending" }>
  | Readonly<{ status: "running"; startedAt: number }>
  | Readonly<{ status: "succeeded"; value: T }>
  | Readonly<{ status: "failed"; error: E }>;

function summarizeJob<T, E>(job: JobState<T, E>): string {
  switch (job.status) {
    case "pending":
      return "Chưa bắt đầu";
    case "running":
      return "Đang chạy";
    case "succeeded":
      return "Hoàn thành";
    case "failed":
      return "Thất bại";
  }
}
```

Ở đây, trạng thái `succeeded` **bắt buộc có** `value`; trạng thái `failed` **bắt buộc có** `error`. Không thể vừa `pending` vừa `succeeded` trong một giá trị hợp lệ của union.

### Một trạng thái không phải một sự kiện

Ví dụ `JobState.status === "succeeded"` chỉ có ý nghĩa nếu được tạo **sau khi thao tác thật sự hoàn tất**. Không nên đánh dấu `succeeded` ngay khi kế hoạch gửi yêu cầu được tạo.

Kiểu thể hiện ý định thiết kế; tính đúng còn phụ thuộc vào **quy tắc tạo và chuyển trạng thái** của chương trình.

## 15. Khi một kiểu tên mới chỉ là bí danh, không phải loại dữ liệu mới

TypeScript hỗ trợ:

```ts
type Email = string;
type OrderId = string;

function sendOrderEmail(id: OrderId, email: Email): void {
  // Minh họa chữ ký; không thực hiện I/O trong thân.
}
```

Ở đây `Email` và `OrderId` đều chỉ là alias của `string`. Hệ kiểu **không tự phân biệt** hai loại này:

```ts
const email: Email = "person@example.test";
const id: OrderId = "A001";

// TypeScript vẫn chấp nhận sai thứ tự vì đều là string:
sendOrderEmail(email, id);
```

Nếu sai thứ tự đối số là rủi ro thực tế, có thể dùng branded type hoặc gộp tham số trong một object có trường tên rõ:

```ts
type SendOrderEmailInput = Readonly<{
  orderId: string;
  recipientEmail: string;
}>;

function sendOrderEmailClear(input: SendOrderEmailInput): void {
  // Nhận object giúp tránh đảo vị trí chuỗi.
}

sendOrderEmailClear({
  orderId: "A001",
  recipientEmail: "person@example.test",
});
```

**Không có một lựa chọn duy nhất đúng cho mọi hệ thống.** Object có tên trường thường là đủ để làm rõ API; brand hữu ích khi nhiều tầng hoặc nhiều API có nguy cơ trộn các giá trị cùng kiểu nền.

## 16. Kiểu lỗi cũng là kiểu trung gian có ý nghĩa

Một pipeline không chỉ đi theo con đường thành công. Khi thất bại, **lỗi cũng cần giữ ý nghĩa**, thay vì biến mọi lỗi thành chuỗi `"Có lỗi"`.

Trong ví dụ đơn hàng, ta đã dùng:

```ts
type DomainError =
  | { type: "INVALID_INPUT"; field: string; reason: string }
  | { type: "AMOUNT_OVERFLOW"; operation: "subtotal" | "total" };
```

Ở ranh giới API, có thể chuyển lỗi nghiệp vụ thành thông báo hoặc mã trạng thái:

```ts
type PublicError = Readonly<{
  code: "INVALID_ORDER" | "CALCULATION_FAILED";
  message: string;
}>;

function toPublicError(error: DomainError): PublicError {
  switch (error.type) {
    case "INVALID_INPUT":
      return {
        code: "INVALID_ORDER",
        message: "Dữ liệu đơn hàng không hợp lệ",
      };

    case "AMOUNT_OVERFLOW":
      return {
        code: "CALCULATION_FAILED",
        message: "Không thể tính tổng đơn hàng",
      };
  }
}
```

Một `DomainError` cần thiết để suy luận hoặc ghi nhận lỗi trong lõi; một `PublicError` giúp kiểm soát những gì người dùng cuối được nhìn thấy. Hai kiểu khác nhau vì **mục đích sử dụng khác nhau**, không chỉ để có thêm tên.

Khi đổi kiểu lỗi, có thể mất thông tin chẩn đoán nếu bỏ lỗi gốc quá sớm. Nên giữ dữ liệu kỹ thuật ở ranh giới nội bộ phù hợp và chỉ phát thông điệp đã lọc ra ngoài. Không đưa thông tin nhạy cảm như token, stack trace hoặc nội dung truy vấn bí mật vào phản hồi công khai.

### Khi các bước có loại lỗi khác nhau

Giả sử validate trả `Result<ValidatedOrder, ValidationError>`, còn tính giá trả `Result<PricedOrder, PricingError>`. Để hợp thành, ta có thể:

- Chuyển cả hai loại lỗi thành một **`DomainError` có nhãn**.
- Dùng một hàm `flatMapW` mở rộng lỗi thành union `ValidationError | PricingError`.
- Xử lý hoặc làm giàu thông tin lỗi tại ranh giới của mỗi module.

Không nên ép tất cả thành `any` hoặc `unknown` rồi xóa khả năng phân loại. Việc đổi ngôn ngữ lỗi phải là một bước thiết kế có chủ ý.

## 17. Tác dụng phụ nằm ở đâu trong pipeline?

Một pipeline dữ liệu thuần thường có dạng:

```text
RawOrder
  → validateOrder
  → priceOrder
  → renderPreview
  → OrderPreview
```

Nhưng những hành động như **lưu đơn**, **gửi email** hoặc **gọi API thanh toán** có thể tác động đến thế giới thật, nên không được lẫn với các bước chuyển giá trị thông thường.

Một cách tách là xây kế hoạch lệnh từ dữ liệu đã tính:

```ts
type SaveOrderCommand = Readonly<{
  kind: "SaveOrder";
  orderId: OrderId;
  amountVnd: Vnd;
}>;

function makeSaveOrderCommand(
  priced: PricedOrder,
): SaveOrderCommand {
  return {
    kind: "SaveOrder",
    orderId: priced.orderId,
    amountVnd: priced.totalVnd,
  };
}
```

`makeSaveOrderCommand` **không ghi dữ liệu**; nó chỉ mô tả việc cần làm. Interpreter ở ranh giới sẽ quyết định khi nào gọi kho dữ liệu thật, ghi nhận kết quả và xử lý lỗi.

Hoặc có thể dùng cổng phụ thuộc được truyền tường minh:

```ts
type OrderRepository = Readonly<{
  save: (command: SaveOrderCommand) => Promise<void>;
}>;

async function persistOrder(
  command: SaveOrderCommand,
  repository: OrderRepository,
): Promise<void> {
  await repository.save(command);
}
```

Lời gọi `persistOrder` tạo tác dụng phụ **khi chạy**, còn việc tạo `SaveOrderCommand` là một phép biến đổi thuần theo dữ liệu. Hai phần có thể kiểm thử bằng những cách khác nhau.

**Cảnh báo:** `Promise<void>` từ `save` có thể bị từ chối; hệ thống phải quy định hợp đồng lỗi, retry, idempotency và ranh giới giao dịch. Một kiểu `SaveOrderCommand` không phải bằng chứng đã lưu thành công.

## 18. Khi có bước bất đồng bộ hoặc dữ liệu thay đổi theo thời gian

Hợp thành các hàm thuần khác với hợp thành **tác vụ bất đồng bộ**. Giả sử giá khuyến mãi cần gọi một dịch vụ bên ngoài trước khi tính tiền:

```ts
type Discount = Readonly<{
  percent: number;
}>;

type DiscountPorts = Readonly<{
  fetchDiscount: (orderId: string) => Promise<Discount | undefined>;
}>;

async function fetchDiscountFor(
  order: ValidatedOrder,
  ports: DiscountPorts,
): Promise<Discount | undefined> {
  return ports.fetchDiscount(order.orderId);
}
```

Một chuỗi `Array.map` hoặc `pipe3` cho hàm đồng bộ không tự chờ `Promise`. Khi cần bất đồng bộ, có thể viết điều phối `async/await` rõ ràng hoặc dùng `Task`/`ReaderTask` với các combinator phù hợp.

Cần phân biệt:

1. **Kiểu dữ liệu tại từng bước:** `ValidatedOrder`, `Discount`, `PricedOrder`.
2. **Ngữ cảnh tính toán:** `Promise<...>`, `Result<...,E>`, hoặc `Promise<Result<...,E>>`.
3. **Thời điểm thực thi:** một lời gọi tạo Promise thường có thể khởi động I/O ngay khi được gọi.
4. **Tính mới của dữ liệu:** một mức giảm giá kiểm tra từ đầu có thể đã hết hiệu lực lúc xác nhận thanh toán.

### Kết hợp async và Result

Một thao tác bất đồng bộ có thể trả:

```ts
type LookupError = Readonly<{
  type: "DISCOUNT_SERVICE_UNAVAILABLE";
}>;

async function loadDiscount(
  orderId: string,
): Promise<Result<Discount | undefined, LookupError>> {
  // Minh họa đường dữ liệu; không thực hiện mạng thật.
  return ok(orderId === "A-001" ? { percent: 10 } : undefined);
}
```

`Promise<Result<...>>` có nghĩa là sau khi tác vụ hoàn thành, ta nhận kết quả có thể thành công hoặc thất bại được mô tả bằng kiểu. Nhưng Promise ngoài vẫn **có khả năng bị từ chối** bởi exception không được xử lý; không nên giả định Result bao trọn mọi lỗi lúc chạy.

Nếu loại lỗi của bước truy vấn khuyến mãi khác lỗi của bước tính giá, người thiết kế cần chỉ rõ cách chuyển hoặc hợp nhất lỗi. Việc “ghép thành một pipeline đẹp” không quan trọng bằng **khả năng nhận diện chính xác trạng thái và đường lỗi**.

## 19. Kiểm thử theo kiểu trung gian, không chỉ kiểm tra đầu ra cuối

Một pipeline nhiều bước nên được kiểm thử theo **từng chuyển trạng thái**.

### Kiểm thử giai đoạn validate

Đầu vào cần bao gồm:

- Mã đơn thiếu, không phải chuỗi, rỗng hoặc quá dài.
- Số lượng `0`, âm, thập phân, `NaN`, vô hạn, quá giới hạn số nguyên an toàn.
- Đơn giá âm hoặc không phải số.
- Đầu vào hợp lệ sau chuẩn hóa mã đơn.

Kiểm tra không chỉ `ok === true/false` mà cả **loại lỗi** và **trường lỗi** được báo.

### Kiểm thử giai đoạn tính giá

Với `ValidatedOrder` đã được tạo hợp lệ:

- Đơn dưới ngưỡng chịu phí vận chuyển.
- Đơn đúng ngưỡng được miễn phí theo quy định.
- Tổng tiền có giá trị chính xác theo đơn vị đã chọn.
- Phép nhân vượt `Number.MAX_SAFE_INTEGER` trả lỗi `AMOUNT_OVERFLOW`.
- Policy được cấp hợp lệ; bản thân việc kiểm tra policy nên có kiểm thử riêng ở ranh giới.

### Kiểm thử giai đoạn render

`renderPreview` nên nhận dữ liệu `PricedOrder` đã được xây từ các phép tính đúng và trả đúng nhãn, đơn vị, ngôn ngữ. Nó không cần mock repository hoặc gọi API.

### Kiểm thử toàn pipeline

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const policy: PricingPolicy = {
  freeShippingThresholdVnd: 500_000 as Vnd,
  standardShippingFeeVnd: 30_000 as Vnd,
};

const good = makePreview(
  { orderId: "A-001", quantity: 2, unitPriceVnd: 125_000 },
  policy,
);

assert(good.ok === true, "Đơn hợp lệ phải tạo được bản xem trước");

if (good.ok === true) {
  assert(good.value.totalVnd === 280_000, "Tổng tiền chưa đúng");
}

const bad = makePreview(
  { orderId: "A-002", quantity: -1, unitPriceVnd: 100_000 },
  policy,
);

assert(bad.ok === false, "Số lượng âm phải báo lỗi");

if (bad.ok === false) {
  assert(bad.error.type === "INVALID_INPUT", "Sai loại lỗi");
}
```

Những ví dụ này là **kiểm tra minh họa**, chưa phải bộ Content QA chuyên môn hoặc kiểm thử toàn diện. Hệ thống thực tế có thể bổ sung kiểm thử dựa trên thuộc tính (*property-based testing*) về giới hạn, bất biến và cách các bước hợp thành.

## 20. Các sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Mọi bước nhận và trả `any` hoặc `object` | Không thấy hợp đồng và trạng thái xử lý | Dùng kiểu cụ thể theo từng giai đoạn |
| Mọi bước đều trả `Order` nhưng âm thầm thêm field | Dễ nhầm “đã kiểm tra” với “đã tính giá” | Tạo `ValidatedOrder`, `PricedOrder` rõ nghĩa |
| Ép `RawOrder as ValidatedOrder` | Bỏ qua kiểm tra dữ liệu thật | Chỉ tạo kiểu đã kiểm tra qua hàm validate |
| Dùng `number` cho số lượng và tiền không phân biệt | Dễ truyền nhầm đơn vị | Tên trường rõ, object tham số hoặc brand khi cần |
| Lạm dụng brand cho mọi biến nhỏ | Code rườm rà, nhiều ép kiểu giả | Brand đúng chỗ có bảo đảm nghiệp vụ thực |
| Gọi `map` khi callback trả Result | Có `Result<Result<...>>` lồng nhau | Dùng `flatMap`/`bind` nếu muốn kết hợp lỗi |
| Biến mọi lỗi thành chuỗi `"Có lỗi"` | Mất ngữ cảnh chẩn đoán | Dùng union lỗi có nhãn, chuyển tại ranh giới |
| Coi `Promise` như giá trị có sẵn | Sai thứ tự I/O hoặc quên await | Dùng orchestration async có kiểu rõ |
| Trộn lưu dữ liệu vào bước tính giá | Khó kiểm thử và tái sử dụng | Tách lõi thuần và ranh giới hiệu ứng |
| Tạo hơn chục kiểu chỉ để đổi tên field một lần | Chi phí nhận thức vượt lợi ích | Chỉ thêm kiểu khi nó biểu thị một bảo đảm hữu ích |
| Đặt `PaidOrder` trước khi thanh toán thật hoàn thành | Trạng thái sai về nghiệp vụ | Chỉ tạo trạng thái sau xác nhận thực tế |
| Tin brand hoặc `Readonly` là kiểm tra runtime | Dữ liệu vẫn có thể sai/mutable | Kiểm tra dữ liệu và quản lý bất biến đúng cách |

## 21. Tiêu chí lựa chọn số lượng kiểu trung gian

Không có công thức yêu cầu “mỗi hàm phải có một kiểu đầu ra riêng”. Số kiểu trung gian hợp lý là số kiểu giúp hệ thống **dễ hiểu, khó dùng sai và vẫn dễ bảo trì**.

Một kiểu trung gian thường đáng tạo khi ít nhất một điều sau đúng:

1. Bước vừa hoàn thành một **kiểm tra hoặc chuyển trạng thái nghiệp vụ quan trọng**.
2. Nhiều hàm tiêu thụ dữ liệu ở trạng thái đó.
3. Cùng kiểu nguyên thủy hiện đang đại diện cho **hai ý nghĩa dễ nhầm**.
4. Có nguy cơ gọi một chức năng khi chưa đủ điều kiện, ví dụ tính tiền trước khi validate.
5. Kiểu giúp tách **quy tắc thuần** khỏi **dữ liệu biên/I/O**.
6. Kiểu cung cấp một nơi định nghĩa và kiểm thử **bất biến**.

Ngược lại, chưa cần tạo kiểu nếu một phép `trim` chuỗi nhỏ chỉ dùng một lần, không có bảo đảm mới và việc chia quá nhiều bước khiến người đọc mất dấu quy trình.

### Quy tắc đặt tên

Ưu tiên tên kể về **ý nghĩa**:

- `RawUserInput`, `ParsedRequest`, `ValidatedOrder`.
- `PricedOrder`, `ShippingQuote`, `OrderPreview`.
- `PaymentAuthorized` chỉ khi đã có bằng chứng xác nhận ủy quyền thanh toán.

Tránh các tên chỉ nói về vị trí trong pipeline như `Data2`, `StepBOutput`, `NextInput`, vì khi chèn thêm bước, tên nhanh chóng sai và không giải thích thêm nghiệp vụ.

## 22. Bài tập thực hành

### Bài 1 — Chọn kiểu đúng

Một hàm `calculateInvoice` chỉ được phép nhận đơn đã kiểm tra hợp lệ. Nên khai báo nó là `(raw: RawOrder) => Invoice` hay `(order: ValidatedOrder) => Result<PricedOrder, PricingError>`?

**Gợi ý đáp án:** Kiểu thứ hai diễn đạt rõ **tiền điều kiện** và khả năng tính giá thất bại. Việc dùng `Result` phụ thuộc miền số và quy tắc giá thực tế; nếu đã có bảo đảm không thể thất bại, có thể trả `PricedOrder` trực tiếp.

### Bài 2 — Nhận diện chỗ sai kiểu

Cho:

```ts
function validate(raw: RawOrder): Result<ValidatedOrder, DomainError> {
  return validateOrder(raw);
}

function price(
  order: ValidatedOrder,
  policy: PricingPolicy,
): Result<PricedOrder, DomainError> {
  return priceOrder(order, policy);
}

// Vì sao không thể gọi trực tiếp?
// price(validate(raw), policy);
```

**Đáp án:** `validate(raw)` có kiểu `Result<ValidatedOrder,DomainError>`, không phải `ValidatedOrder`. Cần mở ngữ cảnh Result bằng `flatMapResult(validate(raw), valid => price(valid, policy))` để chỉ chạy bước tính giá trên nhánh thành công.

### Bài 3 — Đặt tên kiểu theo trạng thái

Một luồng nhập địa chỉ có ba trạng thái: dữ liệu form thô, dữ liệu địa chỉ đã xác thực và kết quả báo giá vận chuyển. Hãy đặt tên ba kiểu có ý nghĩa.

**Gợi ý đáp án:** `RawAddressInput`, `ValidatedAddress` và `ShippingQuote`. Các tên này kể rõ điều gì đã được kiểm tra hoặc tính toán.

### Bài 4 — Mất lỗi vì ép kiểu

Cho:

```ts
const raw: unknown = { quantity: -5 };

// Cách này có thật sự validate không?
// const order = raw as ValidatedOrder;
```

**Đáp án:** Không. `as` là chỉ thị cho trình kiểm tra kiểu, không chạy điều kiện nghiệp vụ. Cần kiểm tra hình dạng và miền giá trị rồi mới tạo `ValidatedOrder` qua một hàm được tin cậy.

### Bài 5 — Map và flatMap

Cho:

```ts
declare const parsed: Result<ValidatedOrder, DomainError>;
declare const policy: PricingPolicy;

const nested = mapResult(parsed, (x) => priceOrder(x, policy));
```

`nested` có kiểu gì? Làm thế nào để nhận một `Result<PricedOrder, DomainError>`?

**Đáp án:** `Result<Result<PricedOrder,DomainError>,DomainError>`. Dùng `flatMapResult(parsed, x => priceOrder(x, policy))` để kết hợp lỗi và làm phẳng một lớp Result.

### Bài 6 — Tránh nhầm hai số

Một hệ thống có kiểu `quantity: number` và `priceVnd: number`. Việc đặt tên field rõ ràng đã đủ chưa, khi nào nên dùng `Quantity` và `Vnd`?

**Gợi ý đáp án:** Với API nhỏ, object tham số có tên trường có thể đủ. Brand hữu ích khi nhiều module/đối số cùng kiểu nền có thể bị đảo hoặc cần bảo đảm miền giá trị được tạo qua validation. Brand không thay thế kiểm tra runtime.

### Bài 7 — Trạng thái có giá trị

Một tiến trình cần biểu diễn `pending`, `running`, `succeeded` và `failed`. Vì sao union có trường `status` và dữ liệu tương ứng thường tốt hơn bốn cờ Boolean?

**Đáp án:** Union làm các trạng thái loại trừ nhau và buộc trạng thái thành công có giá trị, trạng thái lỗi có thông tin lỗi. Bộ cờ Boolean cho phép tổ hợp mâu thuẫn như vừa chạy vừa hoàn thành.

### Bài 8 — Kiểu trước và sau I/O

Một hàm tạo `SaveOrderCommand` rồi interpreter mới ghi đơn hàng. Có thể dùng `SavedOrder` làm kiểu kết quả của hàm tạo lệnh không?

**Đáp án:** Không nên, vì tạo lệnh chỉ mô tả ý định. Kiểu `SavedOrder` hoặc `PersistedOrder` chỉ có nghĩa sau khi hệ thống lưu xác nhận thành công, theo hợp đồng xác định.

### Bài 9 — Tái cấu trúc pipeline

Có ba bước thuần: `trim: string → string`, `parse: string → Result<number,E>`, `format: number → string`. Hãy tổ chức pipeline để lỗi parse không bị làm mất.

**Đáp án tham khảo:**

```ts
type E = Readonly<{ code: "INVALID_NUMBER" }>;
type R<T> = Result<T, E>;

function parseNumber(text: string): R<number> {
  const n = Number(text);
  return Number.isFinite(n)
    ? ok(n)
    : err({ code: "INVALID_NUMBER" });
}

function makeLabel(input: string): R<string> {
  const parsed = parseNumber(input.trim());
  return mapResult(parsed, (n) => "Giá trị: " + n);
}
```

`trim` là bước thuần chắc chắn trả chuỗi; `parseNumber` tạo Result; `mapResult` chỉ định dạng khi parse thành công và giữ nguyên lỗi nếu thất bại.

## 23. Ghi nhớ

**Hợp thành nhiều bước với kiểu trung gian có ý nghĩa** không phải việc tạo thật nhiều `type` cho mọi biến. Đó là cách **đặt tên và kiểm chứng những chuyển trạng thái quan trọng** trong quá trình xử lý: từ dữ liệu chưa tin cậy sang dữ liệu hợp lệ, từ dữ liệu hợp lệ sang kết quả đã tính, từ kết quả nghiệp vụ sang bản trình bày hoặc hành động I/O.

Mỗi hàm nên cho biết mình **cần dữ liệu ở trạng thái nào** và **tạo ra bảo đảm gì**. `map` nối những bước biến đổi giá trị thuần trong ngữ cảnh; `flatMap` nối những bước cũng có thể thất bại; `Result` giúp giữ đường lỗi; các kiểu có nhãn và brand giúp hạn chế nhầm lẫn khi hợp đồng phức tạp. Nhưng hệ kiểu không thay được validation lúc chạy, sự thuần không tự đến từ tên hàm, và các thao tác I/O cần ranh giới cùng quy tắc lỗi riêng. Mục tiêu cuối cùng là **một pipeline dễ đọc, kiểm thử độc lập được và khó sử dụng sai hơn**, chứ không phải mức trừu tượng cao nhất có thể.
