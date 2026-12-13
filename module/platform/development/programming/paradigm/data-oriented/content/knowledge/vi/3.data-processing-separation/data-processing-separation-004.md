# Tổ chức các phép xử lý theo trường hợp sử dụng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **trường hợp sử dụng** (*use case*) là gì, và vì sao nên tổ chức phép xử lý quanh mục tiêu của người dùng hoặc hệ thống thay vì chỉ quanh bảng dữ liệu.
2. Xác định rõ **đầu vào, kết quả, điều kiện trước, bất biến, lỗi dự kiến và tác động bên ngoài** của một trường hợp sử dụng.
3. Tách **điều phối ứng dụng** khỏi **phép biến đổi dữ liệu** và khỏi các thành phần đọc/ghi cơ sở dữ liệu, mạng, hàng đợi.
4. Phân biệt luồng **command** (yêu cầu thay đổi) với **query** (yêu cầu đọc), đồng thời hiểu rằng tách hai luồng không nhất thiết đòi hỏi kiến trúc CQRS đầy đủ.
5. Thiết kế các hàm xử lý có thể tái sử dụng đúng mức, kiểm thử độc lập, kiểm soát quyền truy cập và cập nhật đồng thời.
6. Nhận biết nơi tư duy data-oriented giúp tổ chức theo lô, cải thiện mẫu truy cập dữ liệu, và khi nào các kỹ thuật như ECS/SIMD không liên quan tới bài toán nghiệp vụ.

## 1. Vấn đề: cùng một dữ liệu nhưng có nhiều mục tiêu xử lý

Giả sử hệ thống bán hàng có một đối tượng `Cart` (giỏ hàng). Có ít nhất bốn thao tác liên quan:

- **Thêm sản phẩm vào giỏ:** kiểm tra giỏ còn mở, xác minh mã hàng, lấy giá đáng tin cậy, cập nhật số lượng và lưu.
- **Xem báo giá giỏ hàng:** đọc các dòng hàng, tính tổng tiền, trả kết quả, không sửa trạng thái.
- **Thanh toán giỏ hàng:** xác thực điều kiện thanh toán, áp dụng chính sách giá, phối hợp với tồn kho và dịch vụ thanh toán.
- **Đọc danh sách giỏ hàng:** tìm kiếm, phân trang, chọn một số trường phục vụ hiển thị.

Cả bốn đều “làm gì đó với Cart”, nhưng **mục tiêu, dữ liệu cần đọc, quy tắc, kết quả và tác động** rất khác nhau.

Nếu tổ chức toàn bộ mã vào một `CartService` khổng lồ, các phương thức có thể dùng chung quá nhiều trạng thái và phụ thuộc:

```typescript
// Phác thảo một thiết kế đang gặp vấn đề.
class CartService {
  // Một đối tượng có thể đồng thời phụ thuộc repository, catalog,
  // thanh toán, tìm kiếm, cache, logger và email...
  async addItem(...) { /* ... */ }
  async getQuote(...) { /* ... */ }
  async checkout(...) { /* ... */ }
  async listCarts(...) { /* ... */ }
}
```

Khi `getQuote` chỉ cần tính tổng, nó vẫn có thể bị kéo vào những khởi tạo phụ thuộc cần cho thanh toán. Quy tắc “không thêm hàng vào giỏ đã đóng” có thể nằm rải rác ở các phương thức. Việc xác định hành vi của một request vì thế tốn công.

**Tổ chức theo trường hợp sử dụng** nghĩa là thiết kế từng đường xử lý theo **một mục tiêu có thể diễn đạt bằng động từ nghiệp vụ**: “thêm sản phẩm”, “xem báo giá”, “xác nhận thanh toán”. Mỗi use case có hợp đồng và trách nhiệm rõ; các phép tính nghiệp vụ dùng chung được đưa vào những hàm nhỏ, độc lập.

> Tư duy trung tâm của Data-Oriented Programming: **mỗi mục tiêu cần đọc dữ liệu gì, biến đổi dữ liệu thế nào, tạo kết quả gì và ở đâu cần thực hiện I/O?**

## 2. Trường hợp sử dụng là gì, và không phải là gì?

**Use case** mô tả một tương tác đạt được mục tiêu có ý nghĩa đối với người dùng hoặc hệ thống khác. Nó có thể được kích hoạt bởi HTTP API, giao diện, tác vụ nền, message queue hoặc lệnh CLI.

Ví dụ:

| Use case | Mục tiêu | Đầu vào chính | Kết quả chính | Có ghi trạng thái? |
|---|---|---|---|---|
| `AddItemToCart` | Thêm một sản phẩm vào giỏ đang mở | Giỏ, SKU, số lượng, người thao tác | Mã giỏ và phiên bản mới hoặc lỗi | Có |
| `GetCartQuote` | Xem tổng tiền theo giá đã ghi nhận trong giỏ | Mã giỏ, người yêu cầu | Tạm tính và phiên bản giỏ hoặc lỗi | Không |
| `CheckoutCart` | Khởi tạo quá trình thanh toán hợp lệ | Mã giỏ, thông tin thanh toán, khóa yêu cầu | Trạng thái quy trình/đơn hàng hoặc lỗi | Có, thường gồm nhiều bước |
| `ListMyCarts` | Hiển thị các giỏ phù hợp điều kiện tìm kiếm | Người dùng, bộ lọc, phân trang | Danh sách bản ghi tóm tắt | Không |

**Không nên đồng nhất** các khái niệm sau:

- **Use case ≠ HTTP endpoint:** cùng một use case có thể được gọi từ web, mobile hoặc queue; adapter mới là nơi ánh xạ HTTP/giao thức sang input.
- **Use case ≠ một thao tác CRUD:** `updateCart` nói dữ liệu bị sửa, còn `AddItemToCart` nói mục đích, điều kiện và quy tắc của lần sửa.
- **Use case ≠ một hàm thuần:** use case có thể cần đọc/ghi I/O, kiểm tra quyền và điều phối nhiều thành phần. Phần **quyết định nghiệp vụ** bên trong nên được tách thành phép biến đổi dễ kiểm tra khi phù hợp.
- **Use case ≠ toàn bộ quy trình doanh nghiệp:** “hoàn tất mua hàng” có thể cần nhiều bước hoặc nhiều use case phối hợp; không nên cố nhồi mọi thứ vào một hàm chỉ vì chúng xuất hiện trên cùng một màn hình.

Một use case tốt thường có tên như một **lời yêu cầu**, xác định được khi nào hoàn thành, khi nào thất bại, và hậu quả của việc chạy lại.

## 3. Mô tả hợp đồng use case trước khi viết mã

Trước khi triển khai, nên trả lời các câu hỏi sau:

| Thành phần hợp đồng | Câu hỏi | Ví dụ: `AddItemToCart` |
|---|---|---|
| Tác nhân (*actor*) | Ai được phép yêu cầu? | Người sở hữu giỏ |
| Đầu vào | Cần thông tin gì, đến từ đâu? | `cartId`, `sku`, `quantity` |
| Tiền điều kiện | Trạng thái nào phải có trước khi xử lý? | Giỏ tồn tại, thuộc người dùng, còn mở |
| Quy tắc nghiệp vụ | Thế nào là kết quả hợp lệ? | Số lượng nguyên dương; giá lấy từ catalog đáng tin cậy |
| Đầu ra | Trả gì khi thành công? | `cartId` và `newVersion` |
| Lỗi dự kiến | Những tình huống bị từ chối là gì? | Không có giỏ, sản phẩm không tồn tại, giỏ đã đóng |
| Tác động bên ngoài | Cần đọc/ghi gì? | Đọc cart/catalog; ghi cart nếu phiên bản khớp |
| Tính đồng thời | Hai request tới cùng lúc xử lý thế nào? | Ghi nguyên tử với kiểm tra phiên bản |
| Chạy lại | Request bị gửi lại có an toàn không? | Thêm hàng có thể cộng đôi; cần chiến lược idempotency khi yêu cầu |

Đối với `GetCartQuote`, hợp đồng lại khác: cần đọc giỏ có quyền truy cập, tính tổng tiền và trả báo giá, **không lưu thay đổi**. Hai use case có thể chia sẻ cấu trúc `Cart`, nhưng không nhất thiết chia sẻ phần điều phối.

### Phân biệt đầu vào kỹ thuật và đầu vào nghiệp vụ

Một request HTTP có thể chứa cookie, header, session, token và JSON. Không phải mọi trường này đều nên đi vào phép tính nghiệp vụ.

Ví dụ, tầng API xác thực token và tạo ngữ cảnh đã tin cậy:

```text
POST /carts/C-17/items
  body: { "sku": "BOOK-01", "quantity": 2 }
  authentication: thông tin xác thực của request

          |
          v

ActorContext { actorId: "U-51" }  // từ lớp xác thực
AddItemInput { cartId: "C-17", sku: "BOOK-01", quantity: 2 }
```

**Không tin một `userId` tự khai trong body như bằng chứng về quyền sở hữu.** Danh tính người yêu cầu phải đến từ lớp xác thực hoặc cơ chế tin cậy tương đương. Use case nhận thông tin đã được xác thực và vẫn kiểm tra quyền với tài nguyên đích.

## 4. Cấu trúc ba phần: adapter, điều phối và phép tính

Một cách tổ chức dễ áp dụng là:

1. **Adapter đầu vào:** nhận request thô, xác thực giao thức và gọi use case.
2. **Application use case:** điều phối đọc dữ liệu, kiểm tra quyền, gọi phép biến đổi, ghi kết quả và tạo phản hồi.
3. **Domain/data transformation:** định nghĩa dữ liệu nghiệp vụ và các hàm quy tắc dễ kiểm thử; không gọi database hoặc mạng.

Các thao tác truy cập thế giới bên ngoài nằm sau **port/interface**, được triển khai bởi adapter lưu trữ hoặc tích hợp.

```mermaid
flowchart TD
    H["HTTP / Queue / CLI adapter"] --> U["AddItemToCart use case"]
    U --> R["CartRepository port"]
    U --> P["ProductCatalog port"]
    U --> D["addLine(cart, product, quantity)"]
    D --> S["Cart mới hoặc lỗi"]
    S --> U
    U --> O["Kết quả cho adapter"]
    R -.-> I["Database adapter"]
    P -.-> C["Catalog adapter"]
```

Trong sơ đồ này, mũi tên từ use case đến port là **phụ thuộc ở mức mã nguồn**. Database adapter triển khai port đó. Tùy framework, việc tạo và truyền các dependency có thể nằm trong composition root.

### Không tách lớp chỉ vì sơ đồ

Một ứng dụng nhỏ có thể đặt các hàm trong cùng một file và vẫn giữ ranh giới rõ: ví dụ `handleAddItem` gọi `addLine` rồi `repository.saveIfVersionMatches`. Khi hệ thống lớn hơn, mới cần tách file/module theo khả năng thay đổi và quyền sở hữu.

Tách thành nhiều thư mục nhưng tất cả cùng phụ thuộc vào biến toàn cục hoặc cùng sửa một object tùy ý thì **không giải quyết được vấn đề gốc**.

## 5. Ví dụ xuyên suốt: tổ chức hai use case quanh giỏ hàng

Ta sẽ xây dựng một ví dụ TypeScript tập trung vào:

- **Command:** `AddItemToCart` — có ghi dữ liệu.
- **Query:** `GetCartQuote` — chỉ đọc và tính tạm tính.

Mô hình giả định giá được **chụp lại khi thêm dòng hàng**. Nếu SKU đã có trong giỏ và người dùng thêm số lượng, ví dụ giữ đơn giá của dòng đang có; việc cập nhật giá khi checkout là một chính sách khác, không nằm trong ví dụ này. Giá trong giỏ là dữ liệu báo giá minh họa, chưa chứng minh đã chốt giá hoặc thực hiện thanh toán.

### 5.1. Định nghĩa dữ liệu nghiệp vụ

```typescript
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Cart = Readonly<{
  id: string;
  ownerId: string;
  status: "open" | "checked_out";
  version: number;
  lines: ReadonlyArray<CartLine>;
}>;

type Product = Readonly<{
  sku: string;
  unitPriceVnd: number;
  sellable: boolean;
}>;

type AddItemInput = Readonly<{
  cartId: string;
  sku: string;
  quantity: number;
}>;

type GetQuoteInput = Readonly<{
  cartId: string;
}>;

type ActorContext = Readonly<{
  actorId: string;
}>;

type CartQuote = Readonly<{
  cartId: string;
  cartVersion: number;
  currency: "VND";
  subtotalVnd: number;
}>;

type AddItemReceipt = Readonly<{
  cartId: string;
  newVersion: number;
}>;
```

**Vì sao các cấu trúc này không nằm chung?**

- `Cart` và `CartLine` biểu diễn **trạng thái** và bất biến của giỏ.
- `AddItemInput` mô tả **ý định thay đổi**.
- `GetQuoteInput` mô tả **yêu cầu đọc**.
- `CartQuote` và `AddItemReceipt` mô tả **kết quả của từng use case**.

Không nên trả toàn bộ `Cart` một cách mặc định cho mọi API chỉ vì nó có sẵn. Mỗi use case cần kết quả đủ dùng, tránh lộ các trường nội bộ và giảm phụ thuộc của client vào cấu trúc lưu trữ.

### 5.2. Lỗi dự kiến cũng là dữ liệu

```typescript
type UseCaseErrorCode =
  | "INVALID_INPUT"
  | "NOT_FOUND"
  | "FORBIDDEN"
  | "CART_CLOSED"
  | "PRODUCT_NOT_FOUND"
  | "PRODUCT_UNAVAILABLE"
  | "CATALOG_INVALID"
  | "INVALID_STATE"
  | "QUANTITY_OVERFLOW"
  | "AMOUNT_OVERFLOW"
  | "VERSION_CONFLICT";

type UseCaseError = Readonly<{
  code: UseCaseErrorCode;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: UseCaseError }>;

function fail(
  code: UseCaseErrorCode,
  message: string
): Result<never> {
  return { ok: false, error: { code, message } };
}
```

Việc trả lỗi dạng `Result` giúp giao diện nhận diện `VERSION_CONFLICT` khác với `INVALID_INPUT`. Ở adapter HTTP, các mã lỗi có thể được ánh xạ sang mã trạng thái phù hợp; ví dụ, xung đột phiên bản có thể trả HTTP 409. Không nên để domain chứa trực tiếp `Response` hoặc mã lỗi riêng của framework web.

**Giới hạn:** lỗi do database mất kết nối, timeout hoặc bug không nhất thiết là lỗi nghiệp vụ dự kiến. Chúng cần được bắt, phân loại và giám sát tại ranh giới phù hợp, tránh âm thầm chuyển mọi lỗi thành `NOT_FOUND`.

### 5.3. Kiểm tra dữ liệu thô tại ranh giới

TypeScript chỉ bảo vệ kiểu lúc biên dịch; payload từ JSON vẫn phải kiểm tra tại runtime:

```typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function nonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function positiveSafeInteger(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value > 0;
}

function parseAddItem(raw: unknown): Result<AddItemInput> {
  if (!isRecord(raw) ||
      !nonEmptyString(raw.cartId) ||
      !nonEmptyString(raw.sku) ||
      !positiveSafeInteger(raw.quantity)) {
    return fail("INVALID_INPUT", "Yêu cầu thêm sản phẩm không hợp lệ");
  }

  return {
    ok: true,
    value: {
      cartId: raw.cartId,
      sku: raw.sku,
      quantity: raw.quantity
    }
  };
}

function parseGetQuote(raw: unknown): Result<GetQuoteInput> {
  if (!isRecord(raw) || !nonEmptyString(raw.cartId)) {
    return fail("INVALID_INPUT", "Mã giỏ không hợp lệ");
  }
  return { ok: true, value: { cartId: raw.cartId } };
}
```

Hai hàm parse có hợp đồng **riêng theo use case**: lấy báo giá không cần trường `sku` hay `quantity`. Bước parse này chưa xác minh quyền hay kiểm tra các thuộc tính trong database; nhiệm vụ đó diễn ra khi đã có thông tin người dùng và tài nguyên.

### 5.4. Phép biến đổi nghiệp vụ thuần cho use case thêm hàng

```typescript
function addLine(
  cart: Cart,
  product: Product,
  quantity: number
): Result<Cart> {
  if (cart.status !== "open") {
    return fail("CART_CLOSED", "Chỉ có thể thêm hàng vào giỏ đang mở");
  }
  if (!positiveSafeInteger(quantity)) {
    return fail("INVALID_INPUT", "Số lượng phải là số nguyên dương");
  }
  if (!nonEmptyString(product.sku) ||
      !Number.isSafeInteger(product.unitPriceVnd) ||
      product.unitPriceVnd < 0) {
    return fail("CATALOG_INVALID", "Thông tin giá sản phẩm không hợp lệ");
  }
  if (!product.sellable) {
    return fail("PRODUCT_UNAVAILABLE", "Sản phẩm chưa thể bán");
  }
  if (!Number.isSafeInteger(cart.version) ||
      cart.version < 0 ||
      cart.version === Number.MAX_SAFE_INTEGER) {
    return fail("INVALID_STATE", "Phiên bản giỏ không hợp lệ");
  }

  const current = cart.lines.find(line => line.sku === product.sku);
  let nextLines: ReadonlyArray<CartLine>;

  if (current !== undefined) {
    const nextQuantity = current.quantity + quantity;

    if (!Number.isSafeInteger(nextQuantity)) {
      return fail("QUANTITY_OVERFLOW", "Tổng số lượng vượt giới hạn");
    }

    // Giữ giá snapshot đã ghi ở dòng hàng hiện tại.
    nextLines = cart.lines.map(line =>
      line.sku === product.sku
        ? { ...line, quantity: nextQuantity }
        : line
    );
  } else {
    nextLines = [
      ...cart.lines,
      {
        sku: product.sku,
        quantity,
        unitPriceVnd: product.unitPriceVnd
      }
    ];
  }

  return {
    ok: true,
    value: {
      ...cart,
      version: cart.version + 1,
      lines: nextLines
    }
  };
}
```

Hàm `addLine` không biết ai gọi HTTP, giỏ đến từ PostgreSQL hay cache, hoặc khi nào lưu. Nó chỉ xử lý **quyết định nghiệp vụ**: giỏ đã đóng thì từ chối; giỏ đang mở thì tạo một trạng thái mới hợp lệ.

Giả thiết đầu vào của hàm là `Cart` nội bộ đã được xác thực khi tạo/khôi phục và các dòng hiện tại không trùng SKU. Nếu dữ liệu lưu trữ có thể bị hỏng, cần kiểm tra các bất biến đó tại ranh giới khôi phục hoặc bổ sung kiểm tra domain. Trong môi trường thực tế, việc tạo giá trị `Cart` không nên là cách bỏ qua bất biến.

Dù các trường được khai báo `Readonly`, bản sao ở ví dụ là **bản sao nông** (*shallow copy*), và TypeScript không đóng băng object ở runtime. Kỷ luật sở hữu dữ liệu và lớp biên vẫn cần được duy trì.

### 5.5. Phép tính thuần cho use case xem báo giá

```typescript
function calculateQuote(cart: Cart): Result<CartQuote> {
  let subtotalVnd = 0;

  for (const line of cart.lines) {
    if (!nonEmptyString(line.sku) ||
        !positiveSafeInteger(line.quantity) ||
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0) {
      return fail("INVALID_STATE", "Dòng hàng có dữ liệu không hợp lệ");
    }

    const lineTotal = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(subtotalVnd + lineTotal)) {
      return fail("AMOUNT_OVERFLOW", "Tổng tiền vượt giới hạn an toàn");
    }

    subtotalVnd += lineTotal;
  }

  return {
    ok: true,
    value: {
      cartId: cart.id,
      cartVersion: cart.version,
      currency: "VND",
      subtotalVnd
    }
  };
}
```

Với cùng `cart`, hàm trả cùng kết quả và không thay đổi giỏ. Vì vậy có thể dùng trong `GetCartQuote`, hoặc ở một use case khác khi cần kiểm tra tạm tính.

Tuy nhiên, **đừng tự động gọi `GetCartQuote` từ `CheckoutCart`** chỉ để tái sử dụng phép tính: use case đọc có thể mang thêm quyền, định dạng API, caching hoặc chính sách hiển thị khác. Hãy tái sử dụng **`calculateQuote`** hoặc một domain service độc lập có hợp đồng phù hợp.

Lưu ý ví dụ chỉ tính tạm tính từ giá được ghi trong giỏ, chưa bao gồm thuế, phí giao hàng, giảm giá hay xác nhận giá mới từ catalog. Nếu muốn báo giá cuối cùng, cần biểu diễn đầy đủ chính sách liên quan và thời điểm chốt giá.

## 6. Tầng use case: điều phối I/O và gọi các hàm thuần

Các hàm domain ở trên đã có đầu vào/đầu ra rõ ràng. Bây giờ ta nối chúng với nơi đọc/ghi dữ liệu qua port.

### 6.1. Định nghĩa port theo nhu cầu thực tế

```typescript
interface CartRepository {
  findById(cartId: string): Promise<Cart | null>;

  // Adapter phải kiểm tra phiên bản và ghi trong một thao tác nguyên tử.
  saveIfVersionMatches(
    nextCart: Cart,
    expectedVersion: number
  ): Promise<boolean>;
}

interface ProductCatalog {
  findBySku(sku: string): Promise<Product | null>;
}

type AddItemDependencies = Readonly<{
  carts: CartRepository;
  products: ProductCatalog;
}>;

type GetQuoteDependencies = Readonly<{
  carts: CartRepository;
}>;
```

So sánh hai dependency:

- `AddItemToCart` cần **repository và catalog**.
- `GetCartQuote` chỉ cần **repository**.

Đây là lợi ích quan trọng khi tổ chức theo use case: phụ thuộc của từng đường xử lý được giới hạn theo nhu cầu của nó. Một tác vụ chỉ đọc không phải khởi tạo kết nối với cổng thanh toán hoặc dịch vụ tồn kho nếu không dùng chúng.

### 6.2. Use case `AddItemToCart`

```typescript
async function handleAddItem(
  rawInput: unknown,
  actor: ActorContext,
  deps: AddItemDependencies
): Promise<Result<AddItemReceipt>> {
  const parsed = parseAddItem(rawInput);
  if (!parsed.ok) return parsed;

  const { cartId, sku, quantity } = parsed.value;

  const cart = await deps.carts.findById(cartId);
  if (cart === null) {
    return fail("NOT_FOUND", "Không tìm thấy giỏ hàng");
  }
  if (cart.ownerId !== actor.actorId) {
    return fail("FORBIDDEN", "Không có quyền sửa giỏ hàng");
  }

  const product = await deps.products.findBySku(sku);
  if (product === null) {
    return fail("PRODUCT_NOT_FOUND", "Không tìm thấy sản phẩm");
  }
  if (product.sku !== sku) {
    return fail("CATALOG_INVALID", "Catalog trả sai mã sản phẩm");
  }

  const changed = addLine(cart, product, quantity);
  if (!changed.ok) return changed;

  const saved = await deps.carts.saveIfVersionMatches(
    changed.value,
    cart.version
  );
  if (!saved) {
    return fail(
      "VERSION_CONFLICT",
      "Giỏ hàng vừa được cập nhật; cần tải lại rồi thử lại"
    );
  }

  return {
    ok: true,
    value: {
      cartId,
      newVersion: changed.value.version
    }
  };
}
```

Đọc hàm từ trên xuống, có thể chỉ ra **đúng thứ tự**: parse → tìm giỏ → xác minh chủ sở hữu → lấy sản phẩm → chuyển trạng thái → lưu với phiên bản → tạo phản hồi.

Phép ghi `saveIfVersionMatches` phải **thực hiện kiểm tra và cập nhật nguyên tử** trong database. Chỉ kiểm tra `version` trong mã rồi ghi riêng ở bước sau sẽ tạo khoảng đua (*race condition*). Adapter lưu trữ cũng cần bảo vệ quyền/trạng thái tương ứng nếu có nhiều đường ghi khác nhau.

`AddItemToCart` là một **command có thay đổi trạng thái**. Nếu client gửi lại cùng yêu cầu sau khi mất kết nối, hệ thống có thể cộng thêm số lượng **lần thứ hai**. Các API yêu cầu chạy lại an toàn cần chiến lược idempotency (ví dụ khóa yêu cầu được lưu cùng kết quả ở ranh giới giao dịch), chứ không chỉ dựa vào `version`.

### 6.3. Use case `GetCartQuote`

```typescript
async function handleGetCartQuote(
  rawInput: unknown,
  actor: ActorContext,
  deps: GetQuoteDependencies
): Promise<Result<CartQuote>> {
  const parsed = parseGetQuote(rawInput);
  if (!parsed.ok) return parsed;

  const cart = await deps.carts.findById(parsed.value.cartId);
  if (cart === null) {
    return fail("NOT_FOUND", "Không tìm thấy giỏ hàng");
  }
  if (cart.ownerId !== actor.actorId) {
    return fail("FORBIDDEN", "Không có quyền xem giỏ hàng");
  }

  return calculateQuote(cart);
}
```

Use case này **không gọi `saveIfVersionMatches`**. Điều cần kiểm chứng là request có quyền xem giỏ, trạng thái đọc có hợp lệ và kết quả tính toán đúng. Đây là luồng **query**.

Nếu hệ thống cần báo giá từ dữ liệu mới nhất trong một tình huống nhiều người cùng sửa, cần xác định mức nhất quán của phép đọc; phiên bản `cartVersion` trong kết quả giúp client biết snapshot đã dùng. Một query đọc không đồng nghĩa với “dữ liệu luôn mới ngay lập tức”.

### 6.4. Minh họa hai luồng cạnh nhau

```mermaid
flowchart LR
    subgraph C["Command: AddItemToCart"]
      direction TB
      C1["Parse + authorize"] --> C2["Read cart + product"]
      C2 --> C3["addLine()"]
      C3 --> C4["CAS save"]
      C4 --> C5["Receipt / Error"]
    end
    subgraph Q["Query: GetCartQuote"]
      direction TB
      Q1["Parse + authorize"] --> Q2["Read cart"]
      Q2 --> Q3["calculateQuote()"]
      Q3 --> Q4["Quote / Error"]
    end
```

Sơ đồ thể hiện một dạng phân biệt **Command–Query Separation** ở mức use case. Nó **không tự động là CQRS đầy đủ** với hai mô hình lưu trữ, hai database, event sourcing hoặc cơ chế đồng bộ bất đồng bộ. Chỉ áp dụng các cơ chế phức tạp đó khi yêu cầu quy mô và mô hình dữ liệu thực sự cần.

## 7. Chia sẻ logic đúng chỗ mà không làm các use case lệ thuộc nhau

Khi tổ chức theo trường hợp sử dụng, câu hỏi thường xuất hiện là: “Nếu hai use case cùng tính tạm tính hoặc kiểm tra trạng thái mở, có bị trùng mã không?”

Câu trả lời là **chia sẻ phép tính hoặc quy tắc có cùng ý nghĩa**, còn giữ phần điều phối riêng khi mục đích khác nhau.

| Nên chia sẻ | Vì sao? | Không nên chia sẻ máy móc |
|---|---|---|
| `calculateQuote(cart)` | Phép tính nghiệp vụ thuần, hợp đồng nhất quán | Gọi `handleGetCartQuote` từ `handleCheckout` chỉ để lấy tổng |
| `addLine(cart, product, qty)` | Bảo vệ bất biến và tạo trạng thái kế tiếp | Dùng một `updateCart(anyPatch)` cho mọi thao tác nghiệp vụ |
| Hàm parse hoặc quy tắc kiểm tra nhỏ | Cùng bất biến, cùng lỗi đầu vào | Một schema chung chứa vô số trường tùy chọn cho tất cả use case |
| Kiểu `Cart`, `CartLine` thuộc phạm vi domain | Nhiều thao tác dùng cùng mô hình có ý nghĩa | Trả nguyên bản ghi database ra mọi API |
| Port lưu trữ với trách nhiệm rõ | Các use case cần đọc/ghi tài nguyên chung | Inject tất cả service vào một “God Service” dù không dùng |

**Nguyên tắc thiết kế:** nếu hai use case thay đổi vì những lý do khác nhau, chúng cần biên điều phối độc lập. Nếu hai phép tính thực hiện cùng một **bất biến miền**, có thể đặt phép tính chung trong domain.

Ví dụ `CheckoutCart` có thể tái sử dụng `calculateQuote`, nhưng vẫn phải tự chịu trách nhiệm về giá có hiệu lực, tồn kho, điều kiện thanh toán và tính nhất quán. Không nên tận dụng toàn bộ luồng `GetCartQuote` vì luồng hiển thị có thể không đáp ứng yêu cầu của việc thu tiền.

## 8. Tổ chức mã theo mục tiêu sử dụng

Một cấu trúc tham khảo dành cho hệ thống có nhiều chức năng giỏ hàng:

```text
cart/
  domain/
    cart-types.ts
    cart-rules.ts             # addLine(), calculateQuote(), các bất biến
  use-cases/
    add-item/
      input.ts                # AddItemInput và validate/parse
      handle.ts               # handleAddItem()
    get-quote/
      input.ts
      handle.ts               # handleGetCartQuote()
    checkout/
      handle.ts               # Luồng thanh toán riêng
  ports/
    cart-repository.ts
    product-catalog.ts
  adapters/
    http-cart-routes.ts
    sql-cart-repository.ts
    external-product-catalog.ts
```

Cấu trúc trên là ví dụ **trình bày về cách chia trách nhiệm**, không yêu cầu tạo các file thực tế trong bài học này.

Có hai hướng sắp xếp thường gặp:

| Sắp xếp | Ưu điểm | Điều cần cân nhắc |
|---|---|---|
| Theo lớp kỹ thuật ở mức toàn ứng dụng: `controllers/`, `services/`, `repositories/` | Quen thuộc, ít khó khăn khi ứng dụng nhỏ | Các phần của một use case có thể rải ở nhiều thư mục xa nhau |
| Theo chức năng/use case: `cart/use-cases/add-item/`, `cart/use-cases/get-quote/` | Dễ lần theo một mục tiêu từ đầu vào tới kết quả; hạn chế phụ thuộc không cần thiết | Có thể xuất hiện nhiều file nhỏ, cần quy tắc rõ về code chia sẻ |

Không có cấu trúc thư mục tối ưu cho mọi dự án. Một nhóm nhỏ có thể chỉ dùng hai module và vài hàm, miễn là vẫn nhìn thấy biên giữa **dữ liệu, quy tắc và tác động phụ**.

### Đặt tên theo ý định

Nên đặt tên như `AddItemToCart`, `GetCartQuote`, `CancelOrder`, `ApproveRefund` thay vì các tên quá rộng như `ProcessData` hoặc `Execute`.

Tên use case nên trả lời được: **“Người dùng hoặc hệ thống mong đạt kết quả gì sau thao tác này?”** Khi yêu cầu thay đổi, tên cụ thể còn giúp tìm đúng code, test, log và tài liệu liên quan.

## 9. Khi một use case cần nhiều bước I/O

`AddItemToCart` tương đối đơn giản vì chỉ có một thao tác ghi sau phép biến đổi. `CheckoutCart` phức tạp hơn:

```text
Xác thực giỏ và người mua
  -> kiểm tra điều kiện checkout
  -> tính lại giá/chính sách có hiệu lực
  -> phối hợp giữ hàng trong kho
  -> khởi tạo thanh toán
  -> cập nhật đơn/trạng thái quy trình
  -> phát thông báo phù hợp
```

Không thể giả định toàn bộ các bước thuộc một giao dịch database; cổng thanh toán, kho hàng và hệ thống thông báo có thể thuộc các dịch vụ khác nhau.

Có thể chia trách nhiệm:

- **Domain:** kiểm tra giỏ hợp lệ, tính số tiền từ dữ liệu đã chốt, xác định trạng thái cho phép chuyển tiếp.
- **Application:** điều phối thứ tự, truyền context, gọi port, xử lý kết quả và quyết định cách thử lại.
- **Infrastructure:** kết nối các hệ thống ngoài, thực thi giao dịch cục bộ và chính sách timeout/retry.
- **Process manager/saga (khi cần):** điều phối quy trình nhiều bước, ghi lại tiến độ, thử lại có kiểm soát và bù trừ các bước đã hoàn thành.

Cần phân biệt *yêu cầu thanh toán* với *thanh toán đã thành công*. Một use case bắt đầu checkout có thể trả trạng thái `payment_pending`; chỉ sau khi nhận và xác minh kết quả thanh toán tin cậy, hệ thống mới có thể chuyển sang `paid`.

**Không giải quyết giao dịch phân tán bằng cách chỉ đổi tên hàm thành `checkout()`.** Tổ chức use case rõ giúp nhận ra vấn đề và đặt cơ chế nhất quán ở đúng ranh giới.

## 10. Kiểm soát đồng thời, idempotency và phiên bản

Các use case thay đổi dữ liệu phải đối mặt với việc nhiều yêu cầu đến đồng thời. Ví dụ:

1. Yêu cầu A và B đều đọc giỏ phiên bản 5.
2. A thêm sản phẩm X, tạo giỏ phiên bản 6 và ghi thành công.
3. B thêm sản phẩm Y dựa trên phiên bản 5.
4. Nếu B ghi đè vô điều kiện, thay đổi từ A có thể bị mất.

Với **compare-and-swap** hoặc cập nhật điều kiện dựa trên phiên bản, B sẽ nhận xung đột; use case có thể báo client tải lại hoặc thực hiện chiến lược thử lại phù hợp.

```sql
-- Chỉ là minh họa ý tưởng; câu lệnh thực tế phụ thuộc schema.
UPDATE carts
SET payload = :new_payload,
    version = :new_version
WHERE id = :cart_id
  AND version = :expected_version;
-- Thành công khi đúng một bản ghi được cập nhật.
```

Cần đảm bảo thao tác kiểm tra và ghi diễn ra nguyên tử, cùng quy tắc bảo vệ quyền và trạng thái. Nếu yêu cầu có thể bị gửi lại do mạng, cần thêm **idempotency**: một khóa duy nhất cho từng ý định, kết quả đã xử lý được ghi nhớ trong phạm vi thích hợp, tránh cộng số lượng hoặc thu tiền hai lần.

**Idempotency khác concurrency control:**

- Kiểm tra phiên bản giải quyết hai yêu cầu đang sửa **cùng trạng thái dựa trên bản cũ**.
- Idempotency giải quyết một **ý định được gửi lặp**, thường do retry sau timeout.
- Một hệ thống có thể cần cả hai.

## 11. Kiểm thử đúng cấp độ của từng phép xử lý

Vì phần domain nhận dữ liệu và trả kết quả, ta có thể kiểm tra quy tắc mà không cần database thật.

```typescript
const cart: Cart = {
  id: "C-17",
  ownerId: "U-51",
  status: "open",
  version: 3,
  lines: []
};

const book: Product = {
  sku: "BOOK-01",
  unitPriceVnd: 120_000,
  sellable: true
};

const added = addLine(cart, book, 2);
if (!added.ok) throw new Error("Thêm hàng phải thành công");

if (cart.lines.length !== 0 || cart.version !== 3) {
  throw new Error("Hàm đã sửa trạng thái đầu vào");
}

if (added.value.version !== 4 ||
    added.value.lines.length !== 1 ||
    added.value.lines[0].quantity !== 2) {
  throw new Error("Trạng thái kế tiếp không đúng");
}

const quote = calculateQuote(added.value);
if (!quote.ok || quote.value.subtotalVnd !== 240_000) {
  throw new Error("Tính tạm tính sai");
}
```

Với tầng use case, mock/stub hoặc repository giả có thể xác nhận những hành vi có ý nghĩa:

| Kiểm thử | Điều cần kiểm chứng |
|---|---|
| Input số lượng âm hoặc SKU rỗng | Từ chối trước khi xử lý nghiệp vụ |
| Người dùng không sở hữu giỏ | Trả `FORBIDDEN`, không ghi |
| Catalog không có sản phẩm | Trả `PRODUCT_NOT_FOUND`, không ghi |
| Giỏ đã đóng | Trả `CART_CLOSED` |
| Ghi không khớp phiên bản | Trả `VERSION_CONFLICT` và không báo thành công |
| Use case xem báo giá | Chỉ đọc giỏ, trả đúng tạm tính, không gọi lưu |
| Adapter SQL | Kiểm tra phiên bản và ghi phải nguyên tử |
| Yêu cầu lặp | Theo chính sách idempotency nếu API cam kết hỗ trợ |

Không nên chỉ viết test “đã gọi đúng ba hàm nội bộ” mà không kiểm tra **kết quả, bất biến hoặc tác động thực sự cần bảo đảm**. Đối với adapter database, integration test trên công nghệ lưu trữ thật mới kiểm chứng được tính nguyên tử của phép cập nhật có điều kiện.

### Cách suy luận bằng bảng quyết định

Ví dụ với `AddItemToCart`:

| Giỏ tồn tại | Có quyền | Giỏ mở | Sản phẩm bán được | Kết quả |
|---|---|---|---|---|
| Không | — | — | — | `NOT_FOUND` |
| Có | Không | — | — | `FORBIDDEN` |
| Có | Có | Không | — | `CART_CLOSED` |
| Có | Có | Có | Không | `PRODUCT_UNAVAILABLE` hoặc `PRODUCT_NOT_FOUND` |
| Có | Có | Có | Có | Có thể tạo trạng thái mới; vẫn phải xử lý xung đột ghi |

Thứ tự kiểm tra ảnh hưởng cả **phản hồi và bảo mật**: một API có thể cố ý trả `NOT_FOUND` thay cho `FORBIDDEN` để không tiết lộ tài nguyên tồn tại. Khi đó hợp đồng phản hồi phải được quyết định nhất quán ở biên ứng dụng.

## 12. Hiệu năng và cách truy cập dữ liệu theo từng use case

Việc tách command/query cho phép từng luồng đọc **đúng dữ liệu cần thiết**:

- `AddItemToCart` cần giỏ với các dòng hàng và phiên bản, sản phẩm có giá và trạng thái bán.
- `GetCartQuote` cần các trường để tính tạm tính; có thể không cần thông tin hiển thị sản phẩm.
- `ListMyCarts` thường chỉ cần id, trạng thái, tổng và thời gian cập nhật. Một truy vấn projection/phân trang có thể phù hợp hơn việc tải mọi dòng hàng.
- Một tác vụ tổng hợp hàng triệu đơn có thể cần dữ liệu theo cột hoặc xử lý theo lô để tránh tải trường không dùng đến.

Đó là điểm giao nhau giữa **tổ chức use case** và **Data-Oriented Design hướng hiệu năng**: mỗi phép xử lý có mẫu truy cập và khối lượng dữ liệu riêng.

### Khi nào batch, locality, ECS và SIMD có ý nghĩa?

| Kỹ thuật | Tình huống có thể thích hợp | Giới hạn |
|---|---|---|
| **Batch** | Tính tổng hợp/đối soát nhiều bản ghi trong một lượt | Không nên gom các yêu cầu nghiệp vụ độc lập thành một giao dịch khổng lồ |
| **Data locality** | Thuật toán quét lượng lớn dữ liệu số với mẫu truy cập lặp lại | Query nghiệp vụ có thể bị chi phối bởi I/O hơn là cache CPU |
| **SoA** | Duyệt một vài thuộc tính của rất nhiều phần tử | Cần giữ đồng bộ các cột; có thể bất tiện khi xử lý từng thực thể |
| **ECS** | Game/mô phỏng có nhiều component và system cùng áp dụng phép xử lý cho các nhóm entity | Không mặc định thích hợp cho CRUD giỏ hàng hay thanh toán |
| **SIMD** | Phép tính số độc lập, lặp lại trên các mảng lớn; nền tảng hỗ trợ vector hóa | Không tự xuất hiện khi chỉ đổi thiết kế thư mục/use case |

Ví dụ, `GetCartQuote` trên vài dòng hàng chủ yếu cần **đúng hợp đồng và quy tắc tiền tệ**, không cần ECS. Ngược lại, hệ thống mô phỏng hàng triệu hạt có thể tổ chức use case “cập nhật chuyển động” thành một system xử lý hàng loạt vị trí và vận tốc; ở đó bố cục bộ nhớ và SIMD đáng cân nhắc sau khi đo.

**Không phải mọi phép biến đổi phải bất biến.** Ở biên nghiệp vụ, trạng thái mới giúp dễ theo dõi; ở vòng lặp nặng, cập nhật tại chỗ trong vùng nhớ có chủ sở hữu rõ ràng có thể tiết kiệm cấp phát. Dù chọn cách nào, yêu cầu là **biết dữ liệu nào bị sửa, ở đâu và bởi ai**.

### Đừng tối ưu sớm dựa trên tên kỹ thuật

Nếu `ListMyCarts` chậm vì gọi database từng giỏ (N+1 queries), việc chuyển code sang ECS sẽ không giải quyết nguồn gốc. Nên quan sát truy vấn, số round-trip, kích thước response, index, cache và độ chính xác của projection trước. Nếu `GetCartQuote` tính toán vài phép nhân/cộng, tối ưu vector hóa khó đem lại lợi ích đáng kể so với việc giảm I/O.

## 13. Những lỗi thiết kế thường gặp

### Lỗi 1: Chia use case theo tên màn hình hoặc endpoint

Một màn hình có thể thực hiện “xem giỏ”, “thêm hàng”, “thanh toán”. Gộp tất cả thành `CartPageUseCase` làm biên xử lý quá rộng.

**Cách cải thiện:** chia theo hành động có hậu quả và hợp đồng riêng; adapter giao diện phối hợp việc gọi phù hợp.

### Lỗi 2: Dùng một bộ cập nhật tổng quát cho mọi nghiệp vụ

`updateCart({ ...patch })` cho phép client sửa tùy ý `status`, `ownerId` hoặc `price` sẽ bỏ qua ý nghĩa nghiệp vụ.

**Cách cải thiện:** dùng những thao tác như `AddItemToCart`, `RemoveItemFromCart`, `CheckoutCart` với quy tắc cụ thể. Cập nhật trường chung chỉ hợp lý khi ranh giới quyền và bất biến đủ rõ.

### Lỗi 3: Mỗi use case tự sao chép tất cả quy tắc chung

Nếu từng use case tự viết lại cách tính tổng tiền hoặc xác minh trạng thái, logic dễ lệch nhau.

**Cách cải thiện:** đưa cùng một bất biến vào domain function có hợp đồng ổn định; use case chỉ điều phối.

### Lỗi 4: Gọi use case này từ use case khác chỉ để tái sử dụng vài dòng

`CheckoutCart` gọi `GetCartQuote` có thể vô tình kéo thêm logic hiển thị, caching hay quyền riêng của query.

**Cách cải thiện:** tái sử dụng phép tính `calculateQuote`, hoặc chia một service miền có mục đích rõ. Chỉ điều phối nhiều use case khi đó là một **quy trình nghiệp vụ thực sự** và có quyết định rõ về giao dịch, thứ tự và lỗi.

### Lỗi 5: Giấu I/O trong hàm được coi là thuần

Một hàm `calculateTotal()` tự gọi `Date.now()`, đọc catalog từ mạng và sửa cache khiến kết quả khó tái hiện.

**Cách cải thiện:** lấy dữ liệu phụ thuộc bên ngoài ở tầng điều phối rồi truyền snapshot vào phép tính. Nếu kết quả phụ thuộc thời gian hoặc phiên bản chính sách, đưa chúng vào hợp đồng đầu vào/kết quả.

### Lỗi 6: Dùng use case làm nơi chứa mọi quy tắc

Một handler dài hàng trăm dòng với nhiều nhánh tính giá, kiểm tra tồn kho, chuyển trạng thái và SQL làm mất khả năng phân biệt domain với I/O.

**Cách cải thiện:** giữ handler thể hiện thứ tự bước; tách phép tính và bất biến miền thành hàm có đầu vào/đầu ra rõ, để adapter phụ trách chi tiết tích hợp.

### Lỗi 7: Xem test hàm thuần là đủ để xác nhận hệ thống

Hàm `addLine` chạy đúng không bảo đảm `saveIfVersionMatches` nguyên tử, người dùng bị chặn đúng quyền hoặc retry không tạo bản ghi trùng.

**Cách cải thiện:** kiểm thử domain, use case và adapter ở các cấp độ phù hợp; mỗi cấp kiểm tra trách nhiệm của nó.

## 14. Quy trình thực hành tổ chức use case mới

Khi nhận một yêu cầu phát triển, có thể thực hiện theo thứ tự:

1. **Đặt tên mục tiêu:** “Người dùng muốn làm gì?” — dùng động từ nghiệp vụ.
2. **Viết bảng hợp đồng:** đầu vào, actor, tiền điều kiện, bất biến, kết quả, lỗi và tác động.
3. **Vẽ luồng dữ liệu:** nguồn dữ liệu → validation → phép biến đổi → kết quả → nơi lưu/gửi.
4. **Phân biệt command/query:** có thay trạng thái không; cần kiểm soát version, transaction, idempotency ra sao?
5. **Thiết kế kiểu dữ liệu:** dùng đơn vị rõ ràng, trạng thái hợp lệ, các trường bắt buộc và lỗi có cấu trúc.
6. **Viết phép tính nghiệp vụ:** ưu tiên hàm dễ tái hiện khi thích hợp; không nhúng I/O nếu có thể tách.
7. **Định nghĩa port vừa đủ:** mỗi use case chỉ nhận dependency thật sự cần.
8. **Triển khai điều phối:** gọi đúng thứ tự, xử lý lỗi, kiểm tra quyền và ghi có kiểm soát.
9. **Kiểm tra các đường đi quan trọng:** thành công, từ chối, xung đột đồng thời, request bị gửi lại, lỗi tích hợp.
10. **Quan sát rồi mới tối ưu:** đo latency, round-trip I/O, kích thước dữ liệu đọc, cấp phát và CPU để chọn batch/SoA/SIMD khi phù hợp.

## 15. Bài tập và gợi ý giải

### Bài 1 — tách một hàm lớn thành các use case

Hệ thống có hàm `manageOrder(orderId, action, payload)` với ba `action`: `"view"`, `"cancel"`, `"refund"`. Hàm dùng chung repository, payment gateway và dịch vụ email.

**Yêu cầu:** đặt tên các use case riêng, liệt kê input/output, dependency và loại tác động của mỗi use case.

**Gợi ý:**

| Use case | Dependency chính | Kết quả minh họa |
|---|---|---|
| `GetOrderDetails` | OrderRepository (read) | Dữ liệu đơn hàng được phép xem |
| `CancelOrder` | OrderRepository (read/write), chính sách hủy | Trạng thái hủy hoặc lỗi |
| `RequestRefund` | OrderRepository, PaymentPort, quản lý quy trình | Yêu cầu hoàn tiền/trạng thái hoặc lỗi |

`RequestRefund` không nên coi kết quả “đã hoàn tiền” là chắc chắn ngay sau khi gửi yêu cầu sang cổng thanh toán; cần mô hình hóa trạng thái và phản hồi bên ngoài.

### Bài 2 — sửa dữ liệu có điều kiện

Một người dùng thay đổi số lượng sản phẩm trong giỏ. Hãy thiết kế `ChangeItemQuantity` với:

- Input: `cartId`, `sku`, `newQuantity`;
- Tiền điều kiện: giỏ thuộc người dùng, còn mở, SKU đã tồn tại;
- Bất biến: `newQuantity` là số nguyên dương;
- Kết quả: phiên bản mới hoặc lỗi;
- Tác động: cập nhật giỏ nếu version hiện tại vẫn khớp.

**Gợi ý:** viết hàm thuần `changeQuantity(cart, sku, quantity)` trả `Result<Cart>` rồi để handler làm parse → read → authorize → transition → CAS save.

### Bài 3 — phân biệt use case và domain function

`CheckoutCart` cần tính tạm tính. Có sẵn `handleGetCartQuote` và `calculateQuote`. Bạn nên tái sử dụng thành phần nào? Vì sao?

**Gợi ý:** `calculateQuote` thể hiện phép tính với đầu vào được xác định; `handleGetCartQuote` là luồng use case phục vụ đọc và có thể chứa chính sách phân quyền, định dạng hoặc dữ liệu đầu ra riêng. Checkout có thể dùng domain function nhưng phải bổ sung việc chốt giá và quy tắc thanh toán của chính nó.

### Bài 4 — xác định chỗ cần hiệu năng

Một endpoint liệt kê 10.000 đơn hàng mất 3 giây, trong đó truy vấn dữ liệu chiếm 2,8 giây và tính tổng chiếm 0,2 giây. Đề xuất thứ tự điều tra.

**Gợi ý:** bắt đầu bằng query plan, số truy vấn, dữ liệu trả về, index, batch loading/projection. Chỉ cân nhắc tối ưu bộ nhớ, vector hóa hoặc thuật toán tính tổng nếu phép đo chứng minh phần CPU đáng kể.

### Bài 5 — phân tích race condition

Hai yêu cầu thêm hàng cùng đọc giỏ phiên bản 9; yêu cầu A ghi thành công phiên bản 10, yêu cầu B cũng cố ghi dựa trên phiên bản 9. Điều gì phải xảy ra nếu repository thực hiện kiểm tra phiên bản nguyên tử?

**Gợi ý:** B nhận `VERSION_CONFLICT`; use case không được báo thành công. Nếu tự động retry, phải đọc lại giỏ và đánh giá lại quy tắc, đồng thời đảm bảo request lặp không được áp dụng hai lần ngoài ý định.

## 16. Ghi nhớ

- **Use case là mục tiêu có hợp đồng**, không chỉ là tên endpoint hoặc thao tác CRUD.
- **Mỗi use case có luồng riêng:** dữ liệu vào → kiểm tra → xử lý → kết quả → tác động cần thiết.
- **Domain function giữ quy tắc dùng chung**, application handler điều phối, adapter thực hiện I/O.
- **Command và query có trách nhiệm khác nhau**; query chỉ đọc có thể không cần phụ thuộc ghi và thanh toán.
- **Quyền truy cập, đồng thời và idempotency** là một phần của thiết kế use case thay đổi dữ liệu.
- **Tổ chức theo nhu cầu dữ liệu** cũng giúp nhận ra khi cần projection, batch hoặc tối ưu bộ nhớ, nhưng không mặc định phải dùng ECS, SoA hoặc SIMD.

Khi đứng trước một tính năng mới, hãy bắt đầu bằng câu hỏi: **“Mục tiêu của thao tác này là gì, cần dữ liệu nào để quyết định, quy tắc nào phải đúng và trạng thái nào được phép thay đổi?”** Từ đó, mã nguồn có thể chia theo những luồng xử lý mà người đọc hiểu được và có thể kiểm tra độc lập.
