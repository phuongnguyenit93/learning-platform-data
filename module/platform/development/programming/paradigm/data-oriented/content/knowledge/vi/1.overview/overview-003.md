# Tách dữ liệu khỏi hành vi và biểu diễn phép xử lý một cách tường minh

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích ý nghĩa của việc **tách dữ liệu khỏi hành vi** trong lập trình định hướng dữ liệu (*Data-Oriented Programming* — DOP).
2. Biểu diễn trạng thái, yêu cầu thao tác và kết quả dưới dạng những cấu trúc dữ liệu có hợp đồng rõ ràng.
3. Viết hàm chuyển trạng thái nhận **trạng thái hiện tại + thao tác → trạng thái mới hoặc lỗi**, giúp luồng xử lý có thể đọc, kiểm thử và tái hiện.
4. Phân biệt **phép biến đổi nghiệp vụ** với thao tác đọc/ghi cơ sở dữ liệu, gọi mạng hoặc gửi thông báo.
5. Nhận ra các giới hạn của cách tiếp cận này và liên hệ với thiết kế bộ nhớ, ECS, xử lý theo lô và SIMD khi tối ưu hiệu năng.

## 1. Vì sao phải nhìn lại mối quan hệ giữa dữ liệu và hành vi?

Hãy tưởng tượng tính năng giỏ hàng của một cửa hàng trực tuyến. Một người dùng chọn sản phẩm, thay đổi số lượng rồi thanh toán. Hệ thống phải nắm được:

- **Trạng thái hiện tại:** mã giỏ hàng, các dòng sản phẩm, trạng thái mở/đã thanh toán, phiên bản dữ liệu.
- **Ý định của người dùng:** thêm sản phẩm, xóa sản phẩm, yêu cầu thanh toán.
- **Quy tắc nghiệp vụ:** không được thêm sản phẩm vào giỏ đã thanh toán; số lượng phải là số nguyên dương; không thanh toán giỏ trống.
- **Tác động bên ngoài:** lưu giỏ vào cơ sở dữ liệu, thu tiền, gửi email xác nhận.

Một cách triển khai có thể gom mọi thứ vào một đối tượng:

```typescript
// Ví dụ minh họa cách gộp nhiều trách nhiệm, không phải API hoàn chỉnh.
class ShoppingCart {
  // Vừa sở hữu trạng thái, vừa thay đổi nó, vừa thực hiện I/O.
  async checkout() {
    // Kiểm tra dữ liệu...
    // Sửa trạng thái của this...
    // Ghi cơ sở dữ liệu...
    // Gọi cổng thanh toán...
    // Gửi email...
  }
}
```

Khi muốn biết `checkout()` thực sự làm gì, người đọc phải lần theo các trường đối tượng, hàm phụ và dịch vụ được gọi. Kiểm thử một quy tắc đơn giản như “không thanh toán giỏ trống” có thể kéo theo thiết lập database hoặc mock nhiều phụ thuộc. Nếu một lời gọi bên ngoài lỗi giữa chừng, trạng thái có thể bị sửa một phần.

**Tách dữ liệu khỏi hành vi** giúp chia vấn đề thành những câu hỏi rõ ràng:

1. Giỏ hàng **là dữ liệu gì**?
2. Người dùng **muốn thực hiện thao tác gì**?
3. Với dữ liệu và thao tác đó, **quy tắc nghiệp vụ cho phép kết quả nào**?
4. Sau khi biết kết quả, **hệ thống cần tác động ra bên ngoài ra sao**?

Đây là một lựa chọn thiết kế, không phải tuyên bố rằng lớp (class), đóng gói hoặc phương thức là sai. Một chương trình vẫn có thể sử dụng đối tượng ở nơi cần quản lý tài nguyên, giao diện hoặc vòng đời. Mục tiêu là **làm rõ dữ liệu và phép xử lý**, tránh phụ thuộc vào những thay đổi trạng thái khó quan sát.

## 2. “Tách” cụ thể là tách những gì?

Trong một thiết kế định hướng dữ liệu, có thể nhận diện bốn vai trò:

| Vai trò | Trả lời câu hỏi | Ví dụ giỏ hàng |
|---|---|---|
| **Dữ liệu trạng thái (state)** | Hệ thống đang ghi nhận điều gì? | `Cart` gồm mã, danh sách sản phẩm, trạng thái, phiên bản |
| **Dữ liệu thao tác (command)** | Có yêu cầu thay đổi gì? | `{ type: "add_item", line: ... }` |
| **Phép biến đổi (transition)** | Yêu cầu này hợp lệ không, và trạng thái tiếp theo là gì? | `transitionCart(cart, command)` |
| **Tác động bên ngoài (effect)** | Kết quả cần được lưu/truyền/hiển thị như thế nào? | Ghi database, gọi thanh toán, phát sự kiện |

Một phép biến đổi tường minh thường có dạng:

\[
\operatorname{transition}(S, C)
=
\begin{cases}
\operatorname{Success}(S') & \text{khi thao tác hợp lệ}\\
\operatorname{Failure}(E) & \text{khi thao tác bị từ chối}
\end{cases}
\]

Trong đó:

- \(S\) là trạng thái ban đầu, \(C\) là thao tác, \(S'\) là trạng thái mới, \(E\) là lỗi có cấu trúc.
- **Cùng \(S\) và \(C\)** phải cho cùng kết quả nếu phép chuyển trạng thái là *hàm thuần*.
- Những thông tin dễ thay đổi như thời gian hiện tại, giá sản phẩm lấy từ mạng hoặc danh tính người thao tác cần được đưa vào như **đầu vào rõ ràng**, hoặc xử lý trước trong tầng điều phối.

```mermaid
flowchart TD
    A["Yêu cầu bên ngoài<br/>HTTP / UI / queue"] --> B["Kiểm tra dữ liệu<br/>và quyền truy cập"]
    B --> C["Command hợp lệ"]
    D["State hiện tại"] --> E["transition(state, command)"]
    C --> E
    E --> F{"Kết quả?"}
    F -->|Failure| G["Trả lỗi có cấu trúc"]
    F -->|Success| H["State tiếp theo"]
    H --> I["Lưu với kiểm soát đồng thời"]
    I --> J["Phản hồi / tác động khác"]
```

Sơ đồ biểu diễn **thứ tự trách nhiệm**, không mặc định mọi yêu cầu đều phải được lưu. Chẳng hạn, tính thử tổng tiền có thể chỉ đọc dữ liệu và trả kết quả.

### Một thao tác là dữ liệu có nghĩa gì?

Thay vì gọi một phương thức có nhiều tác động tiềm ẩn, ta có thể mô tả **ý định** bằng một giá trị:

```json
{
  "type": "add_item",
  "line": {
    "sku": "BOOK-01",
    "quantity": 2,
    "unitPriceVnd": 120000
  }
}
```

Giá trị này có thể được ghi log an toàn sau khi loại bỏ dữ liệu nhạy cảm, kiểm tra schema, chuyển giữa các thành phần hoặc đưa vào hàm xử lý. Cấu trúc `type` cho biết loại thao tác; các trường còn lại là tham số của thao tác.

**Lưu ý:** yêu cầu *thêm hàng* là một **command** (ý định có thể bị từ chối), còn sự kiện *đã thêm hàng* là một **event** (sự việc đã được chấp nhận/ghi nhận). Không nên dùng hai khái niệm thay thế lẫn nhau trong thiết kế luồng nghiệp vụ.

## 3. Thiết kế dữ liệu trước: trạng thái, thao tác và hợp đồng

Giả sử ứng dụng cần quản lý giỏ hàng chưa/đã thanh toán. Ta định nghĩa hình dạng dữ liệu độc lập với thao tác xử lý:

```typescript
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Cart = Readonly<{
  id: string;
  status: "open" | "checked_out";
  lines: ReadonlyArray<CartLine>;
  version: number;
}>;

type CartCommand =
  | Readonly<{ type: "add_item"; line: CartLine }>
  | Readonly<{ type: "remove_item"; sku: string }>
  | Readonly<{ type: "checkout" }>;
```

Ba cấu trúc biểu diễn ba ý khác nhau:

- `CartLine` là thông tin về **một dòng sản phẩm**.
- `Cart` là **trạng thái đang được quản lý**.
- `CartCommand` là **tập yêu cầu thao tác có thể hiểu được**.

Kiểu `CartCommand` là một **discriminated union** (hợp kiểu phân biệt bằng trường `type`). Compiler có thể thu hẹp kiểu khi gặp `switch (command.type)`: với `"remove_item"`, dữ liệu chắc chắn có `sku`; với `"checkout"`, không có tham số `line`.

### Hợp đồng không chỉ là tên kiểu

Ta cần phát biểu các bất biến nghiệp vụ:

| Dữ liệu | Hợp đồng và ý nghĩa |
|---|---|
| `Cart.id` | Mã giỏ hàng không rỗng và do hệ thống định danh theo quy tắc nhất quán |
| `Cart.status` | Chỉ chấp nhận `"open"` hoặc `"checked_out"` |
| `CartLine.sku` | Mã sản phẩm không rỗng sau khi loại khoảng trắng đầu/cuối |
| `CartLine.quantity` | Số nguyên dương an toàn |
| `CartLine.unitPriceVnd` | Số nguyên không âm an toàn, đơn vị **đồng Việt Nam** trong ví dụ |
| `Cart.lines` | Không có hai dòng cùng mã `sku` theo quy ước của bài |
| `Cart.version` | Số phiên bản thay đổi, dùng phát hiện việc cập nhật đồng thời |
| Giỏ đã thanh toán | Không cho thêm, xóa hoặc thanh toán lại bằng lệnh thông thường |

Trong TypeScript, `Readonly` giúp tránh một số phép gán sai **ở thời điểm biên dịch**; nó **không đóng băng đối tượng lúc chạy**. Dữ liệu từ API, file hay hàng đợi cũng **không tự trở nên hợp lệ** chỉ vì ta khai báo kiểu `CartCommand`: ở ranh giới I/O vẫn phải kiểm tra giá trị thực.

Ví dụ trên sử dụng `number` cho tiền đồng nguyên để làm rõ ý tưởng. Hệ thống tài chính thực tế cần quy tắc chính xác về tiền tệ, giá, thuế, làm tròn, giới hạn số và có thể phải dùng biểu diễn số nguyên lớn hoặc thư viện số thập phân. Không lấy ví dụ học tập này làm chuẩn tính tiền trong thanh toán thật.

## 4. Biểu diễn quy tắc nghiệp vụ thành hàm chuyển trạng thái

Ta sẽ viết một hàm chỉ nhận `cart` và `command` rồi trả về **thành công hoặc lỗi**. Hàm không đọc database, không gửi email và không thay đổi `cart` gốc.

### 4.1. Biểu diễn kết quả và lỗi thành dữ liệu

```typescript
type DomainErrorCode =
  | "CART_NOT_FOUND"
  | "CART_CLOSED"
  | "INVALID_LINE"
  | "DUPLICATE_SKU"
  | "ITEM_NOT_FOUND"
  | "EMPTY_CART"
  | "WRITE_CONFLICT"
  | "AMOUNT_OVERFLOW";

type DomainError = Readonly<{
  code: DomainErrorCode;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: DomainError }>;

function fail(code: DomainErrorCode, message: string): Result<never> {
  return { ok: false, error: { code, message } };
}

function assertNever(value: never): never {
  throw new Error("Loại command chưa được xử lý");
}
```

Với `Result<T>`, nhánh thành công và thất bại được phân biệt bằng `ok`. Người gọi phải xét kết quả. Việc trả lỗi dưới dạng dữ liệu **không có nghĩa mọi lỗi đều nên được nuốt hoặc chuyển thành lỗi nghiệp vụ**: mất kết nối mạng, bug lập trình hoặc dữ liệu lưu trữ hỏng có thể cần xử lý, báo cáo và giám sát ở tầng khác.

### 4.2. Hàm xử lý riêng, không giấu trạng thái

Đoạn sau sử dụng các kiểu ở phần 3 và 4.1:

```typescript
function isValidLine(line: CartLine): boolean {
  return (
    typeof line.sku === "string" &&
    line.sku.trim().length > 0 &&
    Number.isSafeInteger(line.quantity) &&
    line.quantity > 0 &&
    Number.isSafeInteger(line.unitPriceVnd) &&
    line.unitPriceVnd >= 0
  );
}

function transitionCart(cart: Cart, command: CartCommand): Result<Cart> {
  if (cart.status !== "open") {
    return fail("CART_CLOSED", "Giỏ hàng không còn mở");
  }

  if (!Number.isSafeInteger(cart.version) ||
      cart.version < 0 ||
      !Number.isSafeInteger(cart.version + 1)) {
    throw new RangeError("Phiên bản giỏ hàng không hợp lệ");
  }

  switch (command.type) {
    case "add_item": {
      if (!isValidLine(command.line)) {
        return fail("INVALID_LINE", "Dòng sản phẩm không hợp lệ");
      }
      if (cart.lines.some(line => line.sku === command.line.sku)) {
        return fail("DUPLICATE_SKU", "Sản phẩm đã có trong giỏ");
      }

      return {
        ok: true,
        value: {
          ...cart,
          version: cart.version + 1,
          lines: [...cart.lines, { ...command.line }]
        }
      };
    }

    case "remove_item": {
      if (!cart.lines.some(line => line.sku === command.sku)) {
        return fail("ITEM_NOT_FOUND", "Không tìm thấy sản phẩm");
      }

      return {
        ok: true,
        value: {
          ...cart,
          version: cart.version + 1,
          lines: cart.lines.filter(line => line.sku !== command.sku)
        }
      };
    }

    case "checkout": {
      if (cart.lines.length === 0) {
        return fail("EMPTY_CART", "Không thể thanh toán giỏ trống");
      }

      return {
        ok: true,
        value: {
          ...cart,
          version: cart.version + 1,
          status: "checked_out"
        }
      };
    }

    default:
      return assertNever(command);
  }
}
```

Đáng chú ý:

1. **Đầu vào tường minh:** không có `this`, biến toàn cục hoặc dịch vụ ẩn mà hàm tự sử dụng.
2. **Mỗi nhánh tương ứng một thao tác:** `switch` công khai danh sách hành vi được hỗ trợ. `assertNever` giúp kiểm tra tính đầy đủ khi thêm loại command trong một hợp kiểu được kiểm tra chặt.
3. **Bất biến được bảo vệ tại nơi xử lý:** chỉ chấp nhận dòng hàng hợp lệ, không cho hai SKU trùng nhau và không cho thanh toán giỏ trống.
4. **Trạng thái tiếp theo được tạo ra rõ ràng:** hàm trả về bản ghi giỏ mới, không đột ngột sửa các trường trong giỏ đầu vào.
5. **Lỗi dự kiến trở thành dữ liệu:** màn hình hoặc API có thể xử lý theo `error.code` mà không phải phân tích chuỗi thông báo.

Hàm này **giả định `cart` là trạng thái nội bộ đã hợp lệ** và `command` được tạo qua ranh giới kiểm tra đầu vào phù hợp. `isValidLine` bảo vệ một số bất biến quan trọng, nhưng không thay thế quy trình xác thực payload đầy đủ, phân quyền hoặc kiểm tra giá sản phẩm với hệ thống giá tin cậy.

### 4.3. Thử một chuỗi thao tác và đọc kết quả

```typescript
const initial: Cart = {
  id: "CART-41",
  status: "open",
  lines: [],
  version: 0
};

const addCommand: CartCommand = {
  type: "add_item",
  line: {
    sku: "BOOK-01",
    quantity: 2,
    unitPriceVnd: 120_000
  }
};

const added = transitionCart(initial, addCommand);

if (added.ok) {
  const checkedOut = transitionCart(
    added.value,
    { type: "checkout" }
  );

  // added.value:
  // { id: "CART-41", status: "open",
  //   lines: [{ sku: "BOOK-01", quantity: 2,
  //             unitPriceVnd: 120000 }], version: 1 }

  // checkedOut khi thành công:
  // { ok: true, value: {
  //     id: "CART-41", status: "checked_out",
  //     lines: [...], version: 2
  //   } }
}

// initial vẫn là giỏ trống, version = 0.
```

Đây là một dạng **chuyển trạng thái** (*state transition*). Lệnh `checkout` đưa giỏ từ `open` sang `checked_out` nếu giỏ có ít nhất một dòng hàng. Nếu gọi lại `checkout` trên giỏ đã thanh toán, kết quả là `CART_CLOSED`.

Chú ý: chuyển sang trạng thái `checked_out` trong ví dụ mới thể hiện **quy tắc trạng thái**; hệ thống thương mại thực tế phải gắn trạng thái này với kết quả thanh toán đáng tin cậy và quy trình bảo đảm nhất quán. Không nên xem lời gọi `transitionCart(..., { type: "checkout" })` là đã thực sự thu tiền.

## 5. Tính toán là một phép xử lý khác, có thể dùng chung dữ liệu

Ta có thể bổ sung phép tính tổng tiền độc lập với mọi thao tác sửa giỏ:

```typescript
function calculateSubtotal(cart: Cart): Result<number> {
  let total = 0;

  for (const line of cart.lines) {
    // Bảo vệ phép nhân/cộng khi dùng number.
    const lineTotal = line.quantity * line.unitPriceVnd;

    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(total + lineTotal)) {
      return fail(
        "AMOUNT_OVERFLOW",
        "Tổng tiền vượt giới hạn số nguyên an toàn"
      );
    }

    total += lineTotal;
  }

  return { ok: true, value: total };
}

const quote = transitionCart(
  {
    id: "CART-41",
    status: "open",
    lines: [],
    version: 0
  },
  {
    type: "add_item",
    line: { sku: "BOOK-01", quantity: 2, unitPriceVnd: 120_000 }
  }
);

if (quote.ok) {
  const amount = calculateSubtotal(quote.value);
  // Khi thành công: { ok: true, value: 240000 }
}
```

Nhờ tách dữ liệu và hành vi, `Cart` có thể được dùng bởi:

- `transitionCart` để chuyển trạng thái;
- `calculateSubtotal` để tính số tiền;
- hàm hiển thị để xây dựng dữ liệu cho giao diện;
- hàm phân tích để tổng hợp số dòng hàng hoặc số lượng;
- hàm chuyển đổi để tạo DTO gửi sang dịch vụ khác.

Các hàm có **mối quan tâm khác nhau** mà không cần nhồi toàn bộ hành vi vào một đối tượng giỏ hàng duy nhất.

**Không nên sao chép dữ liệu dẫn xuất tùy tiện.** Nếu `subtotalVnd` có thể tính từ các dòng hàng thì lưu song song nó trong nhiều bản ghi làm tăng nguy cơ hai giá trị không đồng bộ. Trong một số hệ thống, lưu tổng đã tính là cần thiết vì hiệu năng, lịch sử giá hoặc quy tắc kiểm toán; khi đó phải xác định rõ nguồn dữ liệu gốc và thời điểm chốt giá.

## 6. Tách hiệu ứng I/O khỏi quy tắc nghiệp vụ

`transitionCart` chỉ giải quyết “với đầu vào này, trạng thái nào hợp lệ?”. Để sử dụng trong ứng dụng, còn phải lấy giỏ từ nơi lưu trữ và ghi phiên bản mới.

Một lớp điều phối ứng dụng có thể nhận các phụ thuộc **qua tham số**:

```typescript
interface CartRepository {
  findById(cartId: string): Promise<Cart | null>;

  // Phải thực hiện kiểm tra và ghi nguyên tử tại kho dữ liệu.
  saveIfVersionMatches(
    next: Cart,
    expectedVersion: number
  ): Promise<boolean>;
}

async function handleCartCommand(
  cartId: string,
  command: CartCommand,
  repository: CartRepository
): Promise<Result<Cart>> {
  const current = await repository.findById(cartId);

  if (current === null) {
    return fail("CART_NOT_FOUND", "Không tìm thấy giỏ hàng");
  }

  const next = transitionCart(current, command);
  if (!next.ok) return next;

  const saved = await repository.saveIfVersionMatches(
    next.value,
    current.version
  );

  if (!saved) {
    return fail(
      "WRITE_CONFLICT",
      "Giỏ hàng đã thay đổi, cần tải lại và thử lại"
    );
  }

  return next;
}
```

Ở đây:

- `handleCartCommand` là **lớp điều phối** (*application service*): đọc dữ liệu, gọi quy tắc nghiệp vụ, lưu kết quả.
- `transitionCart` vẫn là **hàm thuần**: không biết database đang dùng PostgreSQL, Redis hay một kho dữ liệu giả cho kiểm thử.
- `saveIfVersionMatches` là cách diễn đạt **kiểm soát đồng thời lạc quan** (*optimistic concurrency control*). Kho dữ liệu chỉ được ghi nếu phiên bản hiện tại vẫn bằng `expectedVersion`, và việc kiểm tra/ghi phải **nguyên tử**.
- Giá trị `version` tăng sau mỗi chuyển trạng thái thành công. Hai yêu cầu cùng đọc phiên bản 3 sẽ không thể cùng ghi thành công nếu adapter thực hiện đúng điều kiện phiên bản.

### Vì sao cần tách điều phối?

Giả sử hai yêu cầu thêm hàng đến gần như cùng lúc. Nếu cả hai đều đọc giỏ phiên bản 3 rồi cùng ghi đè, thay đổi từ một yêu cầu có thể biến mất. Với `saveIfVersionMatches`, một yêu cầu ghi thành công lên phiên bản 4, yêu cầu còn lại nhận `WRITE_CONFLICT` để ứng dụng xử lý có chủ đích.

**Ví dụ này chưa bao gồm toàn bộ yêu cầu sản xuất.** Ở ranh giới API cần xác thực command dạng `unknown`, xác minh người dùng được sửa giỏ, lấy giá từ nguồn tin cậy, xử lý lỗi database và xác định chiến lược thử lại. Nếu cần phát sự kiện hoặc gửi email sau khi lưu, phải cân nhắc giao dịch, cơ chế **outbox**, lệnh có khóa idempotency và khả năng chạy lại để tránh phát thông báo trùng hoặc phát thông báo khi giao dịch chưa thành công.

Sự tường minh về phép xử lý giúp **nhìn thấy đúng nơi phải giải quyết các bài toán này**. Nó không tự động giải quyết giao dịch phân tán, bảo mật hoặc lỗi mạng.

## 7. Phân biệt command, event và effect

Ba khái niệm này thường xuất hiện cùng nhau nhưng mô tả các giai đoạn khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ | Có thể bị từ chối? |
|---|---|---|---|
| **Command** | Yêu cầu hoặc ý định thực hiện thao tác | `AddItem { sku, quantity }` | Có; có thể vi phạm bất biến hoặc phân quyền |
| **Event** | Sự kiện nghiệp vụ đã xảy ra | `ItemAdded { cartId, sku, quantity }` | Là dữ kiện đã được chấp nhận; việc *xử lý event* vẫn có thể thất bại |
| **Effect** | Tương tác với thế giới ngoài phép tính thuần | `saveCart`, `chargePayment`, `sendEmail` | Có thể lỗi, phải quyết định cách xử lý và thử lại |

Không nhất thiết hệ thống nào cũng cần event log. Với ứng dụng CRUD đơn giản, một command nhận yêu cầu → chuyển trạng thái → lưu có thể đủ. Với hệ thống phải tích hợp nhiều dịch vụ, event giúp truyền đạt điều đã xảy ra, nhưng kéo theo các câu hỏi về giao hàng lặp, thứ tự và nhất quán.

**Một mô hình tường minh hơn khi có nhiều tác động phụ** là cho phần tính toán trả về cả trạng thái mới lẫn mô tả các việc cần làm:

```typescript
type Effect =
  | Readonly<{
      type: "emit_cart_updated";
      cartId: string;
      newVersion: number;
    }>
  | Readonly<{
      type: "request_checkout";
      cartId: string;
    }>;

type Decision = Readonly<{
  next: Cart;
  effects: ReadonlyArray<Effect>;
}>;
```

`Effect` lúc này mới là **mô tả tác động**, chưa phải hành động đã diễn ra. Một tầng thông dịch (*effect interpreter*) quyết định cách thực hiện. Ví dụ, khi chạy test, tầng này có thể ghi nhận hiệu ứng thay vì gọi mạng thật. Nếu dùng mẫu này, thời điểm ghi dữ liệu và phát hiệu ứng vẫn phải được thiết kế để bảo đảm nhất quán; đơn giản hóa biểu diễn không thay cho độ tin cậy của hạ tầng.

## 8. Làm rõ điều kiện, thứ tự và quyền sở hữu trạng thái

### 8.1. Tránh phụ thuộc ngầm vào thời gian, ngẫu nhiên và môi trường

Xét một yêu cầu đặt giá khuyến mãi:

```typescript
// Khó tái hiện vì tự đọc thời gian hiện tại:
function isPromotionActiveImplicit(endAtMs: number): boolean {
  return Date.now() < endAtMs;
}

// Tường minh: thời gian là đầu vào của phép tính.
function isPromotionActive(
  endAtMs: number,
  nowMs: number
): boolean {
  return nowMs < endAtMs;
}
```

Hàm thứ hai dễ kiểm thử biên thời gian và tái hiện kết quả. Cùng nguyên tắc áp dụng cho tỷ giá, luật giảm giá, nguồn dữ liệu cấu hình hoặc kết quả số ngẫu nhiên: nếu ảnh hưởng kết quả, hãy nêu rõ trong hợp đồng đầu vào hoặc phụ thuộc được truyền vào.

### 8.2. Tách dữ liệu không có nghĩa mọi nơi được sửa mọi trường

Nếu tất cả mô-đun đều có thể thay đổi trực tiếp `cart.status`, các bất biến vẫn dễ bị phá vỡ. Cấu trúc dạng dữ liệu thuần cần đi cùng **quyền sở hữu rõ ràng**:

- Mô-đun nghiệp vụ định nghĩa kiểu, hàm tạo/kiểm tra và các phép chuyển trạng thái hợp lệ.
- Tầng ứng dụng kiểm soát khi nào được đọc/ghi và ai có quyền thao tác.
- Các thành phần hiển thị, phân tích hoặc tích hợp thường chỉ nhận **bản sao / giá trị đọc** hoặc giao diện đủ dùng.

`Readonly` là một công cụ hỗ trợ thiết kế; kiểm soát quyền ghi còn phụ thuộc vào thiết kế module, kiểm tra runtime và quy trình dữ liệu. Nếu dữ liệu cần giữ bí mật, tránh truyền nguyên bản ghi vào log hoặc sự kiện không cần thiết.

### 8.3. Bất biến hay cập nhật tại chỗ?

Bài học ưu tiên tạo trạng thái mới trong ví dụ giỏ hàng vì giúp người đọc theo dõi giá trị trước/sau. Nhưng việc sao chép một mảng hàng triệu phần tử cho từng thay đổi là quá tốn kém.

Một quy tắc thực dụng:

- Ở **ranh giới nghiệp vụ**, dùng dữ liệu có hợp đồng rõ và ưu tiên các phép biến đổi dễ kiểm chứng.
- Trong **vòng lặp tính toán lớn**, có thể dùng mảng số và cập nhật tại chỗ khi chỉ một hệ thống sở hữu vùng nhớ.
- Với **trạng thái chia sẻ đồng thời**, phải thiết kế cơ chế đồng bộ, phiên bản hoặc giao dịch phù hợp.

Điểm chung không phải “không bao giờ `mutate`”, mà là **trạng thái bị thay đổi ở đâu, bởi ai và theo quy tắc nào đều có thể xác định được**.

## 9. Liên hệ với bộ nhớ, ECS, xử lý theo lô và SIMD

“Dữ liệu tách khỏi hành vi” trước hết là một lựa chọn về **cách hiểu và tổ chức trách nhiệm**. Khi lượng dữ liệu lớn, câu hỏi chuyển sang **cách bố trí dữ liệu và phép xử lý để máy tính đọc ít, đọc liên tục và tính hiệu quả hơn**.

### Một ví dụ khác: mô phỏng thực thể

Giả sử có một triệu vật thể, mỗi vật thể có vị trí và vận tốc. Thiết kế hướng từng đối tượng thường có thể nhìn như:

```text
entity1.update(dt)
entity2.update(dt)
entity3.update(dt)
...
```

Nếu mọi lời gọi đều chỉ thực hiện phép tính vị trí từ vận tốc, ta có thể biểu diễn thao tác tập trung:

```text
updatePositions(positions, velocities, dt)
```

Khi đó:

- **Dữ liệu:** mảng vị trí và vận tốc, có thể bố trí theo *Structure of Arrays* (SoA).
- **Hành vi:** vòng lặp cập nhật vị trí trong một system.
- **Xử lý theo lô:** áp dụng cùng phép biến đổi trên nhiều phần tử trong một lượt duyệt.
- **Data locality:** đặt các giá trị được đọc thường xuyên ở vùng nhớ thuận lợi cho truy cập tuần tự.
- **SIMD:** có thể khai thác nhiều phần tử số trong cùng phép toán khi ngôn ngữ, trình biên dịch/runtime và phần cứng hỗ trợ.
- **ECS:** hệ thống có thể nhóm dữ liệu theo component như `Position`, `Velocity` và chạy `MovementSystem` trên những entity phù hợp.

Ví dụ minh họa nguyên tắc với TypeScript:

```typescript
type MotionColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function updatePositions(data: MotionColumns, dt: number): void {
  const size = data.x.length;
  if (
    data.y.length !== size ||
    data.vx.length !== size ||
    data.vy.length !== size
  ) {
    throw new Error("Các mảng phải có cùng kích thước");
  }

  for (let i = 0; i < size; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

Hàm này **có mutation tại chỗ có chủ đích**, vì mục tiêu là tránh cấp phát bản sao lớn trong một đường xử lý liên tục. Nó không phải hàm thuần như `transitionCart`, nhưng phần dữ liệu cần đọc và thay đổi vẫn tường minh trong tham số.

**Điều cần phân biệt:**

1. DOP nhấn mạnh biểu diễn rõ hợp đồng, luồng dữ liệu và phép xử lý; điều đó không buộc phải dùng SoA/ECS.
2. Data-Oriented Design (DOD) về hiệu năng quan tâm bố cục bộ nhớ và mẫu truy cập; điều đó không buộc mọi hàm phải thuần hoặc mọi dữ liệu phải bất biến.
3. ECS có nhiều chiến lược lưu component; bản thân tên ECS không đảm bảo locality.
4. SoA, batch hay SIMD chỉ đáng dùng khi **đo đạc thực tế** cho thấy lợi ích lớn hơn độ phức tạp thêm vào.

Một thiết kế có thể vừa sử dụng phép chuyển trạng thái thuần ở tầng nghiệp vụ, vừa cập nhật tại chỗ ở tầng xử lý số. Hai mức tối ưu giải quyết hai loại vấn đề khác nhau.

## 10. Kiểm thử trở nên trực tiếp như thế nào?

Vì phép chuyển trạng thái nhận đầu vào và trả kết quả, ta có thể kiểm thử với dữ liệu cố định, không phải khởi tạo database.

```typescript
// Dùng lại các kiểu và hàm đã khai báo ở trên.
const emptyCart: Cart = {
  id: "C-TEST",
  status: "open",
  lines: [],
  version: 0
};

const checkoutEmpty = transitionCart(
  emptyCart,
  { type: "checkout" }
);

if (checkoutEmpty.ok || checkoutEmpty.error.code !== "EMPTY_CART") {
  throw new Error("Kiểm thử thanh toán giỏ trống thất bại");
}

const first = transitionCart(emptyCart, {
  type: "add_item",
  line: { sku: "BOOK", quantity: 1, unitPriceVnd: 50_000 }
});

if (!first.ok) {
  throw new Error("Thêm sản phẩm phải thành công");
}

const duplicate = transitionCart(first.value, {
  type: "add_item",
  line: { sku: "BOOK", quantity: 2, unitPriceVnd: 50_000 }
});

if (duplicate.ok || duplicate.error.code !== "DUPLICATE_SKU") {
  throw new Error("Phải từ chối SKU trùng");
}

if (emptyCart.lines.length !== 0 || emptyCart.version !== 0) {
  throw new Error("Hàm đã làm thay đổi đầu vào");
}
```

Các test này kiểm tra **quy tắc quan trọng** thay vì mô phỏng cách hàm được viết. Khi muốn kiểm tra tầng I/O, ta có thể dùng repository giả để xác nhận phiên bản được truyền vào `saveIfVersionMatches`; sau đó dùng integration test với kho dữ liệu thật để xác minh cập nhật có điều kiện thực sự nguyên tử.

Có thể mở rộng bằng kiểm thử dựa trên thuộc tính (*property-based testing*), ví dụ:

- Nếu command thất bại, trạng thái đầu vào không thay đổi.
- Sau mỗi chuyển trạng thái thành công, `version` tăng đúng một.
- Giỏ `checked_out` không thể nhận lệnh chỉnh sửa tiếp theo.
- Không có hai dòng trùng SKU sau chuỗi thao tác hợp lệ.

Đó là các **bất biến hành vi**; chúng mạnh hơn việc chỉ kiểm tra một kết quả ví dụ cụ thể.

## 11. So sánh hai phong cách để chọn đúng điểm áp dụng

| Tiêu chí | Hành vi gắn trong đối tượng có trạng thái | Dữ liệu + phép xử lý tường minh |
|---|---|---|
| Cách đọc thao tác | `cart.addItem(item)` | `transitionCart(cart, {type: "add_item", line: item})` |
| Nơi đặt bất biến | Có thể nằm trong phương thức, constructor, setter | Có thể nằm trong hàm tạo/validate và hàm transition |
| Quan sát thay đổi | Phụ thuộc vào cách phương thức sửa trạng thái | Đầu vào, kết quả và lỗi thường thấy rõ trong chữ ký |
| Kiểm thử | Có thể rất dễ nếu đối tượng ít phụ thuộc | Dễ kiểm thử hàm thuần bằng các giá trị |
| Đóng gói | Có sẵn cơ chế giới hạn truy cập theo lớp/module | Cần thiết kế ranh giới module và quyền cập nhật |
| Phân phối hoặc ghi lại thao tác | Có thể phải chuyển lời gọi thành dữ liệu | Command là giá trị có thể xác thực/tuần tự hóa |
| Hiệu năng | Tùy mô hình đối tượng và mẫu truy cập | Tùy cách lưu trữ, cấp phát và thực thi hàm |

Không phải mọi mô hình có phương thức đều gây tác động ẩn; một đối tượng bất biến với phương thức thuần hoàn toàn có thể dễ hiểu. Ngược lại, một “túi dữ liệu” cho mọi nơi sửa tự do có thể dẫn tới *anemic domain model* thiếu bảo vệ bất biến. Chất lượng thiết kế nằm ở **ranh giới và hợp đồng nhất quán**, không nằm ở việc có hay không có từ khóa `class`.

### Khi nào cách tách này đặc biệt hữu ích?

- Quy tắc nghiệp vụ nhiều nhánh, cần thử nghiệm dễ dàng và truy vết thay đổi.
- Cùng dữ liệu được nhiều thao tác sử dụng, không cần sở hữu vòng đời chung.
- Hệ thống nhận command qua API, hàng đợi hoặc giao diện.
- Các ứng dụng cần tái hiện quyết định từ đầu vào đã lưu, kiểm tra lịch sử thay đổi.
- Xử lý theo lô hoặc tính toán trên số lượng lớn thực thể có phép xử lý giống nhau.

### Những đánh đổi không nên bỏ qua

- **Tăng số lượng kiểu và hàm:** với ứng dụng rất nhỏ, thêm nhiều tầng trung gian có thể khiến việc đọc mã khó hơn.
- **Bản sao trạng thái:** thay đổi bất biến liên tục trên mảng lớn gây chi phí bộ nhớ và cấp phát.
- **Dữ liệu có thể bị sửa trái phép:** nếu không đóng gói các phép biến đổi hợp lệ, một mô-đun khác vẫn có thể phá vỡ hợp đồng.
- **Lược đồ command thay đổi:** khi nhiều dịch vụ giao tiếp, cần quản lý phiên bản, khả năng tương thích và dữ liệu không hợp lệ.
- **I/O vẫn phức tạp:** thao tác thuần không tự giải quyết giao dịch, thử lại, phân quyền hoặc sự kiện gửi lặp.
- **Tối ưu hóa theo cảm giác:** chuyển sang ECS/SoA sớm mà không đo có thể tăng độ phức tạp mà hiệu năng không đổi.

## 12. Quy trình thực hành cho một tính năng mới

Khi thiết kế tính năng, có thể đi theo thứ tự:

1. **Viết ra những sự thật hệ thống cần ghi nhận.** Xác định các bản ghi, quan hệ, trạng thái hợp lệ và đơn vị dữ liệu.
2. **Mô tả ý định người dùng bằng dữ liệu.** Định nghĩa những command cụ thể; tránh một command chung quá nhiều trường không liên quan.
3. **Đặt hợp đồng tại ranh giới đầu vào.** Xác thực schema, phạm vi quyền, giá trị hợp lệ và nguồn dữ liệu tin cậy.
4. **Viết quy tắc dạng hàm có kết quả rõ.** Dữ liệu hiện tại + command → trạng thái mới hoặc lỗi; truyền thông tin thời gian/ngẫu nhiên nếu chúng ảnh hưởng quyết định.
5. **Chỉ định chủ sở hữu trạng thái.** Kiểm soát nơi tạo, sửa, lưu, cập nhật phiên bản hoặc giao dịch.
6. **Đưa I/O vào tầng điều phối.** Đọc và ghi repository, gọi API ngoài, phát sự kiện theo cơ chế bảo đảm phù hợp.
7. **Thử các bất biến và tình huống lỗi.** Có test với giỏ trống, trùng SKU, giỏ đã đóng, lỗi đồng thời và dữ liệu không hợp lệ.
8. **Chỉ tối ưu bố trí dữ liệu sau khi đo.** Nếu phép xử lý lớn là điểm nghẽn, xem locality, batch, SoA, ECS hoặc khả năng vector hóa.

### Bài tập tự luyện

**Bài 1 — làm rõ hành vi.** Một hàm `updateProfile(userId, fields)` hiện vừa cập nhật hồ sơ, tính trạng thái hoàn thành hồ sơ, ghi database vừa gửi email. Hãy đề xuất các dữ liệu đầu vào, hàm thuần và bước I/O. Nếu email gửi lỗi sau khi lưu thành công, bạn muốn hệ thống xử lý ra sao?

**Bài 2 — mở rộng command.** Thêm command `change_quantity` với `sku` và `quantity`. Quy định số lượng mới phải là số nguyên dương; nếu không tìm thấy SKU thì trả lỗi `ITEM_NOT_FOUND`. Chỉ tăng phiên bản khi thành công. Hãy viết thêm một nhánh `switch` và kiểm thử bất biến giỏ gốc không thay đổi.

**Bài 3 — kiểm soát đồng thời.** Hai yêu cầu cùng đọc giỏ phiên bản 7. Yêu cầu A thêm hàng A, yêu cầu B thêm hàng B. Mô tả điều kiện để `saveIfVersionMatches` thành công và cách ứng dụng xử lý xung đột, tránh ghi đè một trong hai thay đổi.

**Bài 4 — đánh đổi hiệu năng.** Một hệ thống cần cập nhật tọa độ cho một triệu hạt mỗi khung hình. Hãy giải thích vì sao tạo một bản sao của mọi hạt ở mỗi vòng lặp có thể tốn chi phí. Bạn sẽ giữ phần nào thuần, phần nào cập nhật tại chỗ và đo chỉ số gì trước khi dùng SoA/SIMD?

**Gợi ý đối chiếu:**

- Bài 1: dữ liệu hồ sơ và yêu cầu chỉnh sửa đi vào hàm kiểm tra/chuyển trạng thái; lưu và gửi thông báo là tác động ngoài. Có thể lưu công việc gửi email bằng outbox để xử lý lại có kiểm soát.
- Bài 2: nhánh command mới cần xác thực số lượng, tìm SKU, tạo mảng mới bằng `map` và chỉ tăng `version` khi cập nhật thành công.
- Bài 3: nếu kiểm tra và ghi là nguyên tử, chỉ một yêu cầu có thể ghi từ phiên bản 7; yêu cầu còn lại phải tải lại dữ liệu, kiểm tra và quyết định có nên áp dụng lại command.
- Bài 4: dùng mảng liên tục và cập nhật có chủ sở hữu rõ ràng cho đường tính toán nóng; đo thời gian chạy, phân bổ bộ nhớ, bộ thu gom rác, hành vi cache và tính đúng của kết quả.

## 13. Tổng kết

**Tách dữ liệu khỏi hành vi** giúp chương trình nói rõ ba điều: **đang có dữ liệu gì, có yêu cầu xử lý gì và kết quả hợp lệ là gì**. Khi trạng thái, thao tác, phép biến đổi và I/O được biểu diễn thành các thành phần dễ nhận diện, mã nguồn thường dễ đọc, dễ kiểm thử và dễ phát hiện ranh giới trách nhiệm.

Trong Data-Oriented Programming, nguyên tắc đó kết hợp với **hợp đồng dữ liệu, giảm trạng thái biến đổi khó quan sát và các hàm xử lý tường minh**. Khi chuyển sang các tác vụ tính toán lớn, cùng cách tư duy về dữ liệu còn giúp đánh giá **bố cục bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD**. Những kỹ thuật hiệu năng này phải được lựa chọn theo dữ liệu thực tế và phép đo; chúng không thay thế yêu cầu về tính đúng, quyền sở hữu và tính dễ hiểu của chương trình.
