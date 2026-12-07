# Thiết kế miền đầu vào để biểu diễn điều kiện hợp lệ

Trong lập trình, một hàm thường chỉ có nghĩa trên **một phần** các giá trị mà kiểu dữ liệu phổ thông cho phép. Ví dụ: hàm tính chiết khấu yêu cầu tỷ lệ từ `0` đến `100`; hàm lấy phần tử đầu tiên cần danh sách không rỗng; hàm đặt hàng yêu cầu số lượng nguyên dương; hàm tính căn bậc hai trên số thực cần đầu vào không âm. Nếu cứ viết `number -> number` hoặc `string -> Order`, những yêu cầu đó bị giấu trong `if`, comment, exception hoặc giả định của người gọi.

Một cách nhìn quan trọng của lập trình hàm là: **điều kiện hợp lệ không chỉ là câu lệnh kiểm tra bên trong hàm; nó còn là một phần của mô hình miền đầu vào**. Khi miền đầu vào được mô tả bằng kiểu phù hợp, hàm thuần có thể tập trung vào phép biến đổi chính, còn các dữ liệu chưa được tin cậy sẽ được kiểm tra ở ranh giới.

Bài học nằm trong chương **Hàm và biểu thức** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ xem xét miền xác định của hàm, hợp đồng đầu vào, kiểu tích và kiểu tổng, kiểu được tinh chỉnh (*refinement*), bộ tạo thông minh (*smart constructor*), cách phân biệt `Option` và `Result`, tính toàn phần và cách tổ chức pipeline thuần. Ví dụ dùng TypeScript để minh họa; các nguyên tắc áp dụng tương tự khi thiết kế hàm trong những ngôn ngữ khác.

Sau bài học, người học có thể chọn giữa hai thiết kế `A -> Result<B, E>` và `ValidA -> B`, tránh các trạng thái không hợp lệ ngay từ cấu trúc dữ liệu, đồng thời hiểu rõ giới hạn của kiểu tĩnh: **việc nhận dữ liệu từ mạng hay người dùng vẫn cần kiểm tra khi chạy**.

## 1. Miền xác định là một phần ý nghĩa của hàm

Một hàm trong toán học có **miền xác định** (những giá trị đầu vào được chấp nhận) và **miền đích** của đầu ra. Ta thường ký hiệu:

\[
f : A \rightarrow B.
\]

Nhưng không phải mọi giá trị trong một kiểu dữ liệu lập trình đều là đầu vào có nghĩa của phép tính nghiệp vụ.

Ví dụ phép chia số thực:

\[
\operatorname{divide}(a,b)=\frac{a}{b},
\qquad b\neq 0.
\]

Nếu ký hiệu `Number` cho kiểu số thông thường, chữ ký `divide: Number × Number -> Number` **chưa bộc lộ điều kiện** `b != 0`. Về mặt toán học, miền hợp lệ là:

\[
D=\{(a,b)\in\mathbb{R}^{2}\mid b\neq 0\}.
\]

Khi viết phần mềm, ta có hai lựa chọn khái quát:

- **Giữ miền đầu vào rộng**, rồi mô tả khả năng thất bại trong kiểu trả về: `divide: Number × Number -> Result<Number, Error>`.
- **Thu hẹp miền đầu vào bằng kiểu**, chẳng hạn `NonZeroDivisor`: `divide: Number × NonZeroDivisor -> Number`.

Không có lựa chọn nào đúng cho mọi nơi. Điểm quan trọng là **người gọi có thể biết hàm nhận những dữ liệu nào và hành vi khi dữ liệu sai ra sao**.

### Tiền điều kiện, hậu điều kiện và bất biến

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Tiền điều kiện (*precondition*) | Điều phải đúng trước khi thực hiện | Số lượng phải là số nguyên từ 1 đến 99 |
| Hậu điều kiện (*postcondition*) | Điều bảo đảm sau khi thành công | Tổng tiền không âm nếu các thành phần không âm |
| Bất biến (*invariant*) | Điều luôn đúng với mọi giá trị hợp lệ của mô hình | Một `CartLine` luôn có mã SKU đúng dạng và số lượng hợp lệ |

Những điều kiện này liên quan nhau, nhưng không đồng nhất. Ta dùng **miền đầu vào** để diễn đạt càng nhiều tiền điều kiện càng tốt; dùng hàm tạo hoặc kiểu tổng để bảo toàn bất biến; và dùng kiểm thử, lập luận hoặc hệ thống kiểu để kiểm tra hậu điều kiện.

## 2. Hàm bộ phận và hàm toàn phần

Hàm **bộ phận** (*partial function*) có thể không trả một giá trị hợp lệ cho một số đầu vào thuộc kiểu khai báo. Ví dụ:

~~~ts
function firstUnsafe<T>(items: readonly T[]): T {
  // Ép kiểu che đi trường hợp mảng rỗng.
  return items[0] as T;
}

const head = firstUnsafe<number>([]);
// head mang kiểu number nhưng thực tế là undefined.
~~~

Trong trường hợp mảng rỗng, `firstUnsafe` vi phạm điều người đọc mong đợi ở kiểu `T`. `as T` chỉ yêu cầu TypeScript tin vào một khẳng định; nó không tạo ra phần tử còn thiếu.

Ta có thể làm phép tính **toàn phần đối với miền đã chọn** (*total over its domain*) theo hai cách.

**Cách 1 — đầu vào rộng, kết quả có trường hợp thiếu:**

~~~ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

function firstOption<T>(items: readonly T[]): Option<T> {
  return items.length === 0
    ? { kind: "none" }
    : { kind: "some", value: items[0]! };
}
~~~

`firstOption` mô tả rõ trường hợp rỗng. Ở đây `!` chỉ giúp bộ kiểm tra kiểu nhận biết điều ta đã kiểm tra bằng `length`; tính đúng vẫn dựa trên việc mảng không bị sửa đồng thời trong lúc đọc.

**Cách 2 — chỉ chấp nhận danh sách không rỗng:**

~~~ts
type NonEmptyArray<T> = readonly [T, ...T[]];

function headOf<T>(items: NonEmptyArray<T>): T {
  return items[0];
}

const names: NonEmptyArray<string> = ["Lan", "Minh"];
console.log(headOf(names)); // "Lan"

// headOf([]); // Không hợp kiểu NonEmptyArray<...>.
~~~

Trong cách 2, trạng thái “mảng rỗng” không còn nằm trong miền đầu vào mà chữ ký của `headOf` cho phép. Nhưng cần kiểm tra dữ liệu trước khi biến một mảng bất kỳ thành `NonEmptyArray<T>`; không được ép `[] as unknown as NonEmptyArray<T>` rồi xem đó là bằng chứng tồn tại phần tử.

**Tính toàn phần trong chương trình thực tế còn có giới hạn:** một chữ ký hợp lệ không tự bảo đảm chương trình luôn kết thúc hoặc không gặp lỗi tài nguyên, tràn stack, lỗi runtime hay lỗi ngoài mô hình. Ở đây, ta đang nói về việc **các trường hợp đầu vào hợp lệ đã được định nghĩa rõ**, không phải chứng minh mọi tiến trình đều kết thúc.

## 3. Vì sao kiểm tra bằng `if` ở mọi nơi chưa phải thiết kế miền tốt?

Xét một hàm đặt số lượng:

~~~ts
function calculateSubtotal(
  unitPriceCents: number,
  quantity: number
): number {
  if (
    !Number.isSafeInteger(unitPriceCents) ||
    unitPriceCents < 0 ||
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > 99
  ) {
    throw new Error("Dữ liệu giá hoặc số lượng không hợp lệ");
  }

  return unitPriceCents * quantity;
}
~~~

Hàm đã có kiểm tra, nhưng kiểu `(number, number) => number` không nói:

- `unitPriceCents` là số nguyên không âm, hay đơn vị là đồng, xu, phần trăm?
- `quantity` là số lượng dương, hay là số tăng/giảm có thể âm?
- Nếu dữ liệu sai, hàm ném lỗi gì?
- Các hàm nghiệp vụ khác có phải **lặp lại** cùng điều kiện không?

Việc kiểm tra lặp lại tạo nguy cơ **bất nhất**: một hàm chấp nhận `0`, hàm khác từ chối; một nơi dùng `Number.isInteger`, nơi khác quên kiểm tra `NaN`.

Cách tiếp cận theo miền:

~~~text
Dữ liệu thô
  string | number | unknown
          |
          | Kiểm tra và tạo giá trị miền
          v
  UnitPriceCents, Quantity
          |
          | Hàm nghiệp vụ thuần
          v
       Subtotal
          |
          | Định dạng / I/O
          v
     UI, HTTP, database
~~~

Lõi nghiệp vụ có thể giả định **các giá trị đã được xác thực đúng cách**, thay vì tự parse cùng một điều kiện tại mọi bước.

## 4. Thiết kế kiểu theo ý nghĩa, không chỉ theo biểu diễn

Trong TypeScript, nhiều giá trị khác nghĩa có cùng biểu diễn `number`: giá tiền, số lượng, độ tuổi, phần trăm, thời gian. Nếu dùng chúng như nhau, người gọi có thể vô tình hoán đổi đối số:

~~~ts
function subtotalUnsafe(
  priceCents: number,
  quantity: number
): number {
  return priceCents * quantity;
}

// Biên dịch được nhưng ngữ nghĩa vô lý:
subtotalUnsafe(3, 250_000);
~~~

Trong ví dụ này, `3` là số lượng và `250_000` là đơn giá; viết ngược vẫn hợp kiểu. Chữ ký dùng toàn `number` không giúp phát hiện lỗi.

Đối với miền quan trọng, ta có thể dùng các **kiểu mang tên** và bộ tạo thông minh. Một lựa chọn TypeScript là *branded types*, trong đó một `number` hoặc `string` được đánh dấu ở **mức kiểu** để khó dùng nhầm.

### 4.1. Định nghĩa các kiểu miền

~~~ts
declare const quantityBrand: unique symbol;
declare const centsBrand: unique symbol;
declare const skuBrand: unique symbol;

type Quantity = number & {
  readonly [quantityBrand]: "Quantity";
};

type UnitPriceCents = number & {
  readonly [centsBrand]: "UnitPriceCents";
};

type Sku = string & {
  readonly [skuBrand]: "Sku";
};

type DomainError = Readonly<{
  field: string;
  code: string;
  message: string;
}>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;
~~~

Ba `brand` có tác dụng **phân biệt ý nghĩa ở compile time**, dù biểu diễn runtime vẫn là số hoặc chuỗi. Chúng không tự chạy bất kỳ kiểm tra hợp lệ nào.

**Lưu ý:** `declare const ...: unique symbol` ở đây chỉ dùng để tạo nhãn kiểu; các symbol không cần xuất hiện trong giá trị runtime. TypeScript xóa kiểu khi dịch sang JavaScript.

### 4.2. Smart constructor là “cửa vào” của miền

Thay vì để người gọi tự tạo `Quantity` từ `number`, ta tập trung kiểm tra trong một hàm:

~~~ts
function makeQuantity(raw: unknown): Result<Quantity, DomainError> {
  if (
    typeof raw !== "number" ||
    !Number.isSafeInteger(raw) ||
    raw < 1 ||
    raw > 99
  ) {
    return {
      ok: false,
      error: {
        field: "quantity",
        code: "INVALID_QUANTITY",
        message: "Số lượng phải là số nguyên từ 1 đến 99"
      }
    };
  }

  return { ok: true, value: raw as Quantity };
}

function makeUnitPriceCents(
  raw: unknown
): Result<UnitPriceCents, DomainError> {
  if (
    typeof raw !== "number" ||
    !Number.isSafeInteger(raw) ||
    raw < 0
  ) {
    return {
      ok: false,
      error: {
        field: "unitPriceCents",
        code: "INVALID_PRICE",
        message: "Đơn giá phải là số nguyên an toàn không âm"
      }
    };
  }

  return { ok: true, value: raw as UnitPriceCents };
}

function makeSku(raw: unknown): Result<Sku, DomainError> {
  if (typeof raw !== "string") {
    return {
      ok: false,
      error: {
        field: "sku",
        code: "INVALID_SKU",
        message: "Mã SKU phải là chuỗi"
      }
    };
  }

  const normalized = raw.trim().toUpperCase();

  if (!/^[A-Z0-9-]{3,20}$/.test(normalized)) {
    return {
      ok: false,
      error: {
        field: "sku",
        code: "INVALID_SKU",
        message: "SKU phải dài 3–20 ký tự A–Z, 0–9 hoặc dấu -"
      }
    };
  }

  return { ok: true, value: normalized as Sku };
}
~~~

Miền `Quantity` là tập con của `number`: chỉ số nguyên an toàn từ `1` đến `99`. Miền `UnitPriceCents` là số nguyên an toàn không âm. `Sku` là chuỗi đã chuẩn hóa và khớp biểu thức quy định.

Các giới hạn `99`, `3–20` và ký tự SKU là **lựa chọn nghiệp vụ minh họa**, không phải quy chuẩn chung cho mọi hệ thống. Điều cần học là cách **chuyển một điều kiện lặp lại thành một khái niệm miền được đặt tên**.

### 4.3. Hàm nghiệp vụ nhận giá trị đã hợp lệ

~~~ts
function lineSubtotalCents(
  price: UnitPriceCents,
  quantity: Quantity
): bigint {
  return BigInt(price) * BigInt(quantity);
}
~~~

Hàm này không cần viết lại các điều kiện `Number.isSafeInteger`, `quantity > 0` hay `price >= 0`. Với hai đầu vào đã được tạo đúng hợp đồng, nó tính tổng bằng `bigint` để không mất độ chính xác khi nhân vượt miền số nguyên an toàn của `number`.

Ta cố ý trả `bigint`, **không ép ngược** về `UnitPriceCents` vì “đơn giá” và “tổng tiền của một dòng” là hai khái niệm khác nhau. Nếu nghiệp vụ muốn kiểu `SubtotalCents` riêng, cần định nghĩa và bảo đảm miền của kiểu kết quả đó. JavaScript `bigint` cũng có quy tắc serialize riêng: `JSON.stringify` không mặc định hỗ trợ `bigint`, nên lớp I/O phải có cách chuyển đổi được quy định rõ.

Ví dụ sử dụng:

~~~ts
const price = makeUnitPriceCents(250_000);
const count = makeQuantity(3);

if (price.ok && count.ok) {
  const total = lineSubtotalCents(price.value, count.value);
  console.log(total); // 750000n
}

console.log(makeQuantity(0).ok);     // false
console.log(makeQuantity(3.5).ok);   // false
console.log(makeQuantity(NaN).ok);   // false
console.log(makeQuantity(12).ok);    // true
~~~

Một hệ thống có thể dùng `bigint` ngay từ đầu để biểu diễn số tiền thay vì giới hạn ở `number`. Việc chọn kiểu số là quyết định về miền và tài nguyên, không chỉ về cú pháp.

## 5. Điều kiện hợp lệ gồm cả cấu trúc và quan hệ giữa các trường

Tạo `Sku` và `Quantity` hợp lệ mới bảo đảm từng **trường** riêng lẻ. Một thực thể còn có thể có quy tắc **giữa các trường**.

Ví dụ tạo dòng hàng:

~~~ts
type CartLine = Readonly<{
  sku: Sku;
  quantity: Quantity;
}>;

function makeCartLine(
  sku: Sku,
  quantity: Quantity
): CartLine {
  return { sku, quantity };
}
~~~

Trong miền này, từng trường đã được chứng thực, nên `makeCartLine` có thể là một hàm thuần đơn giản. Nhưng dữ liệu thô từ form chưa thể gọi hàm ấy trực tiếp theo kiểu tĩnh. Ta cần một **lớp chuyển đổi**.

### 5.1. Kiểm tra nhiều trường và gom lỗi độc lập

Nếu mỗi trường có thể sai độc lập, trả các lỗi của cả hai trường giúp người dùng sửa biểu mẫu trong một lượt.

~~~ts
function parseCartLine(
  rawSku: unknown,
  rawQuantity: unknown
): Result<CartLine, readonly DomainError[]> {
  const sku = makeSku(rawSku);
  const quantity = makeQuantity(rawQuantity);

  if (!sku.ok || !quantity.ok) {
    const errors: DomainError[] = [];
    if (!sku.ok) errors.push(sku.error);
    if (!quantity.ok) errors.push(quantity.error);
    return { ok: false, error: errors };
  }

  // TypeScript thu hẹp được hai giá trị trong nhánh còn lại
  // vì trường hợp lỗi đã được trả về trước.
  return {
    ok: true,
    value: makeCartLine(sku.value, quantity.value)
  };
}

const validLine = parseCartLine(" sku-123 ", 2);
const invalidLine = parseCartLine("!", -1);

console.log(validLine);
// { ok: true, value: { sku: "SKU-123", quantity: 2 } }

console.log(invalidLine);
// { ok: false, error: [lỗi SKU, lỗi số lượng] }
~~~

Hai phép kiểm tra `makeSku` và `makeQuantity` không cần kết quả của nhau. Cách thu thập nhiều lỗi này có quan hệ với mô hình **Applicative Validation**: nhiều kiểm tra độc lập được thực hiện rồi các lỗi được kết hợp. Ví dụ trên dùng câu lệnh rõ ràng thay vì xây một trừu tượng Applicative tổng quát.

Khi một điều kiện **phụ thuộc** kết quả của điều kiện trước (ví dụ phải biết loại sản phẩm để quyết định giới hạn số lượng), ta nên xử lý theo giai đoạn: xác thực loại sản phẩm, sau đó mới chạy điều kiện theo loại đã biết. Không được giả định mọi phép kiểm tra đều độc lập.

### 5.2. Hợp lệ theo kiểu chưa chắc hợp lệ theo trạng thái hiện tại

Giả sử `quantity = 3` là một `Quantity` hợp lệ. Nhưng kho chỉ còn `2` sản phẩm, nên yêu cầu đặt `3` **không hợp lệ trong trạng thái kho hiện tại**.

~~~ts
type Inventory = Readonly<{
  available: number;
}>;

type Reservation = Readonly<{
  remaining: number;
  reserved: Quantity;
}>;

function reserve(
  inventory: Inventory,
  requested: Quantity
): Result<Reservation, DomainError> {
  if (
    !Number.isSafeInteger(inventory.available) ||
    inventory.available < 0
  ) {
    return {
      ok: false,
      error: {
        field: "inventory",
        code: "INVALID_INVENTORY",
        message: "Snapshot tồn kho không hợp lệ"
      }
    };
  }

  if (requested > inventory.available) {
    return {
      ok: false,
      error: {
        field: "quantity",
        code: "OUT_OF_STOCK",
        message: "Số lượng yêu cầu vượt tồn kho"
      }
    };
  }

  return {
    ok: true,
    value: {
      remaining: inventory.available - requested,
      reserved: requested
    }
  };
}
~~~

`Quantity` chứng minh một điều kiện **độc lập với trạng thái kho**: số lượng dương trong giới hạn. Nó không chứng minh “sản phẩm hiện còn đủ”. Quy tắc còn hàng phụ thuộc vào một **snapshot bên ngoài**, nên cần kiểm tra khi xử lý nghiệp vụ và còn cần cơ chế giao dịch/đồng bộ khi thật sự trừ tồn kho.

Đây là giới hạn thực tế của khẩu hiệu “làm trạng thái không hợp lệ trở nên không thể biểu diễn”: ta có thể loại bỏ nhiều sai lệch *cấu trúc*, nhưng không thể đưa mọi thông tin thay đổi theo thời gian vào một kiểu tĩnh đơn giản.

## 6. Kiểu tích: gom điều kiện cùng tồn tại

Nếu một phép tính luôn cần **cả** giá và số lượng, ta có thể dùng kiểu tích (*product type*). Trong TypeScript, object chứa nhiều trường bắt buộc là một dạng kiểu tích:

~~~ts
type PriceRequest = Readonly<{
  unitPrice: UnitPriceCents;
  quantity: Quantity;
}>;

function subtotal(request: PriceRequest): bigint {
  return lineSubtotalCents(
    request.unitPrice,
    request.quantity
  );
}
~~~

Chữ ký `PriceRequest -> bigint` cho thấy hàm cần một cặp giá–số lượng với tên trường rõ ràng. Điều đó hạn chế lỗi do đảo vị trí đối số và giúp mở rộng dữ liệu khi nghiệp vụ phát triển.

Nhưng không nên cho `PriceRequest` chứa hàng chục trường **không cần thiết** rồi bắt mọi hàm phải nhận toàn bộ. Thiết kế miền tốt còn có nghĩa là **chỉ yêu cầu đúng thông tin cần để tính toán**.

## 7. Kiểu tổng: biểu diễn các trường hợp hợp lệ loại trừ nhau

Một nguồn lỗi thường gặp là một object chứa các cờ Boolean và nhiều trường tùy chọn có thể mâu thuẫn:

~~~ts
type ShippingBad = {
  isPickup: boolean;
  storeId?: string;
  address?: string;
};

// Cấu trúc này cho phép:
// { isPickup: true, address: "..." } nhưng không có storeId,
// hoặc { isPickup: false } mà chẳng có địa chỉ.
~~~

Bài toán thật có **hai chế độ**: nhận tại cửa hàng hoặc giao đến địa chỉ. Ta nên biểu diễn chúng bằng kiểu tổng (*sum type*), tức một giá trị là **một trong các trường hợp** có dữ liệu phù hợp:

~~~ts
type Pickup = Readonly<{
  kind: "pickup";
  storeId: string;
}>;

type Delivery = Readonly<{
  kind: "delivery";
  address: string;
}>;

type Shipping = Pickup | Delivery;

function describeShipping(shipping: Shipping): string {
  switch (shipping.kind) {
    case "pickup":
      return "Nhận tại cửa hàng " + shipping.storeId;
    case "delivery":
      return "Giao đến " + shipping.address;
  }
}
~~~

Ở nhánh `pickup`, TypeScript biết có `storeId`; ở nhánh `delivery`, nó biết có `address`. Không cần kiểm tra một tập hợp cờ có thể mâu thuẫn. Với dữ liệu thô, ta vẫn phải kiểm tra `storeId` hoặc `address` **không rỗng** trước khi tạo `Pickup` hay `Delivery`; kiểu `string` tự nó chưa bảo đảm điều này.

### 7.1. Điều kiện hợp lệ phụ thuộc vào biến thể

Nếu chế độ giao hàng yêu cầu cả địa chỉ và mã khu vực còn nhận tại cửa hàng yêu cầu mã cửa hàng, mô hình có thể mở rộng:

~~~ts
type ShippingChoice =
  | Readonly<{
      kind: "pickup";
      storeId: string;
    }>
  | Readonly<{
      kind: "delivery";
      address: string;
      zoneCode: string;
    }>;
~~~

Thay vì một kiểu có các trường `storeId?`, `address?`, `zoneCode?` và những điều kiện chéo rối rắm, ta để **mỗi biến thể chứa đúng những trường bắt buộc của nó**.

Không phải tất cả trạng thái sai biến mất: `address: ""` vẫn hợp kiểu `string`. Do đó, kiểu tổng và smart constructor **bổ sung cho nhau**, chứ không thay thế nhau.

## 8. Phân biệt dữ liệu thiếu, dữ liệu sai và đầu vào hợp lệ

Ba tình huống cần phân biệt:

1. **Không có giá trị** là một trường hợp bình thường của miền, như không có mã giảm giá.
2. **Giá trị được cung cấp nhưng không hợp lệ**, như mã có ký tự cấm.
3. **Giá trị hợp lệ**, như mã đã được chuẩn hóa.

Kiểu `Option<T>` phù hợp khi chỉ có hai khả năng “có/không có”. Kiểu `Result<T,E>` phù hợp khi cần giữ nguyên nhân thất bại.

~~~ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

function optionalSku(
  raw: unknown
): Result<Option<Sku>, DomainError> {
  if (raw === null || raw === undefined || raw === "") {
    return {
      ok: true,
      value: { kind: "none" }
    };
  }

  const parsed = makeSku(raw);

  if (!parsed.ok) {
    return { ok: false, error: parsed.error };
  }

  return {
    ok: true,
    value: { kind: "some", value: parsed.value }
  };
}
~~~

Trong ví dụ, chuỗi rỗng đúng bằng `""` được coi là **không nhập mã**; nhưng chuỗi chỉ chứa khoảng trắng sẽ đi qua `makeSku`, được trim rồi báo lỗi. Đây là một **chính sách có chủ đích**: nếu sản phẩm muốn coi chuỗi toàn dấu cách là “không nhập”, phải chuẩn hóa và khai báo quy tắc đó rõ ràng.

Dữ liệu không hợp lệ **không nên tự động bị đổi thành `none`** nếu lỗi cần được hiển thị. Nếu mọi lỗi đều bị gộp thành “không có mã”, hệ thống sẽ khó phân biệt tình huống người dùng không nhập với việc người dùng nhập sai.

## 9. Tách parse, validate và xử lý nghiệp vụ

Ta thường thấy một hàm “làm tất cả”:

~~~ts
function submitUnsafe(input: any) {
  // Đọc input, đổi chuỗi thành số, kiểm tra điều kiện,
  // tính tiền, gọi API và hiển thị lỗi trong một khối.
}
~~~

Hàm kiểu này có quá nhiều trách nhiệm và dùng `any`, khiến lỗi có thể lọt qua kiểm tra kiểu. Tốt hơn là chia pipeline rõ:

~~~text
HTTP/Form/JSON
   |
   |  unknown (chưa tin cậy)
   v
Parse dữ liệu thô
   |
   |  Cấu trúc có kiểu
   v
Validate và tạo giá trị miền
   |
   |  Sku, Quantity, UnitPriceCents
   v
Pure domain function
   |
   |  Result<Giá trị kết quả, Lỗi nghiệp vụ>
   v
Adapter: lưu, ghi log, trả HTTP
~~~

### Parse khác validate

**Parse** biến cú pháp thành dữ liệu có cấu trúc: từ chuỗi `"12"` sang số `12`; từ JSON sang object có các trường đúng kiểu. **Validate** kiểm tra quy tắc miền: số lượng có phải số nguyên từ `1` đến `99` hay không, mã SKU có được hỗ trợ không. Trong thực tế hai bước có thể được kết hợp trong một hàm parse miền, miễn hợp đồng rõ.

~~~ts
function parseQuantityText(
  raw: unknown
): Result<Quantity, DomainError> {
  if (typeof raw !== "string" || !/^[1-9]\d*$/.test(raw)) {
    return {
      ok: false,
      error: {
        field: "quantity",
        code: "INVALID_FORMAT",
        message: "Số lượng phải là chuỗi chữ số dương"
      }
    };
  }

  return makeQuantity(Number(raw));
}

console.log(parseQuantityText("12").ok);  // true
console.log(parseQuantityText("0").ok);   // false
console.log(parseQuantityText("12x").ok); // false
console.log(parseQuantityText(" 12").ok); // false
~~~

Ví dụ này **cố tình không trim** dữ liệu đầu vào. Một ứng dụng có thể muốn chấp nhận `" 12 "` và chuẩn hóa; khi đó hãy thay quy tắc tại ranh giới và kiểm thử. Dù dùng chính sách nào, hàm `makeQuantity` vẫn kiểm tra miền số cuối cùng. Chuỗi rất dài khiến `Number(raw)` thành số không an toàn hoặc vô hạn cũng bị `makeQuantity` từ chối.

### Không dùng giá trị mặc định để che dữ liệu sai

~~~ts
const rawQuantity = "not-a-number";

const wrongDefault = Number(rawQuantity) || 1;
// 1, dù người dùng thực sự đã nhập một giá trị sai.

console.log(wrongDefault);
~~~

Việc cho mặc định `1` có thể hợp lệ **khi trường không được nhập** và nghiệp vụ quy định như vậy. Nhưng đổi một chuỗi sai thành `1` không thông báo có thể gây đơn hàng khác ý muốn. Nên phân biệt rõ “trống”, “sai định dạng” và “hợp lệ”, rồi chỉ áp dụng mặc định ở trường hợp được cho phép.

## 10. Hàm thuần có miền hẹp dễ hợp thành hơn

Khi các phép tính bên trong dùng cùng một mô hình đầu vào đã hợp lệ, ta có thể ghép chúng mà không lặp lại kiểm tra.

Giả sử:

~~~ts
function addHandlingFee(
  subtotalCents: bigint,
  feeCents: bigint
): bigint {
  return subtotalCents + feeCents;
}

function applyPercentDiscount(
  totalCents: bigint,
  percent: number
): bigint {
  // Đây chỉ là ví dụ phạm vi nội bộ:
  // caller chịu trách nhiệm bảo đảm percent là số nguyên 0..100.
  return totalCents * BigInt(100 - percent) / 100n;
}
~~~

Hàm `applyPercentDiscount` **vẫn có một tiền điều kiện ngầm**. Nếu nhiều phần của hệ thống dùng nó, nên đặt tên miền của tỷ lệ và tạo hàm kiểm tra ở ranh giới:

~~~ts
declare const percentBrand: unique symbol;

type DiscountPercent = number & {
  readonly [percentBrand]: "DiscountPercent";
};

function makeDiscountPercent(
  raw: unknown
): Result<DiscountPercent, DomainError> {
  if (
    typeof raw !== "number" ||
    !Number.isSafeInteger(raw) ||
    raw < 0 ||
    raw > 100
  ) {
    return {
      ok: false,
      error: {
        field: "discount",
        code: "INVALID_DISCOUNT",
        message: "Chiết khấu phải là số nguyên từ 0 đến 100"
      }
    };
  }

  return { ok: true, value: raw as DiscountPercent };
}

function discount(
  totalCents: bigint,
  percent: DiscountPercent
): bigint {
  return totalCents * BigInt(100 - percent) / 100n;
}
~~~

Giờ chữ ký `discount(totalCents, percent: DiscountPercent)` bộc lộ điều kiện miền tốt hơn. Việc làm tròn ở đây là **phép chia nguyên làm tròn xuống về 0** cho số không âm; chính sách làm tròn tiền trong hệ thống thật phải được xác định riêng, không suy ra từ khái niệm hàm thuần.

Đây cũng là bài học về **hợp thành**: từng hàm có một hợp đồng đầu vào đủ rõ thì chuỗi xử lý dễ kiểm tra hơn; ngược lại, nếu mỗi hàm mang một giả định mơ hồ, ghép nhiều hàm sẽ tích lũy rủi ro.

## 11. Định luật thay thế biểu thức và giá trị hợp lệ

Một hàm thuần cho phép suy luận bằng cách thay lời gọi bằng kết quả khi **đầu vào có nghĩa**:

~~~ts
const multiply = (a: bigint, b: bigint): bigint => a * b;

const x = multiply(2n, 3n);
const y = multiply(2n, 3n);

// Cùng đối số, không tác dụng phụ -> cùng giá trị.
console.log(x === y); // true
~~~

Nhưng nếu một hàm nhận dữ liệu thô và tự gọi `Date.now()`, `Math.random()` hoặc đọc trạng thái chia sẻ, kết quả có thể thay đổi dù đầu vào như nhau. Thiết kế miền đầu vào chặt chẽ giúp loại một loại bất định về **dữ liệu**, nhưng **chưa bảo đảm tính thuần**. Ta còn phải kiểm soát phụ thuộc ẩn và tác dụng phụ.

Trong toán học, ta chỉ có thể áp dụng luật biến đổi biểu thức trên **miền mà phép toán được định nghĩa**. Tương tự, những suy luận như:

\[
f(g(x)) = (f\circ g)(x)
\]

cần biết `g(x)` thuộc miền hợp lệ của `f`. Nếu `g` có thể thất bại, ta không thể nối hai hàm như những hàm thường mà bỏ qua ngữ cảnh lỗi.

### Hợp thành các bước có thể thất bại bằng `Result`

~~~ts
function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return input.ok
    ? next(input.value)
    : { ok: false, error: input.error };
}

function parseAndPrice(
  quantityText: unknown,
  unitPriceRaw: unknown
): Result<bigint, DomainError> {
  return flatMapResult(
    parseQuantityText(quantityText),
    quantity => flatMapResult(
      makeUnitPriceCents(unitPriceRaw),
      price => ({
        ok: true,
        value: lineSubtotalCents(price, quantity)
      })
    )
  );
}
~~~

Đây là mô hình hợp thành khi một bước chỉ có thể tiến hành **nếu bước trước thành công**. `flatMapResult` dừng ở lỗi đầu tiên. Nếu hai trường được kiểm tra độc lập và UI muốn hiển thị tất cả lỗi, hãy dùng chiến lược tích lũy lỗi ở mục 5 thay vì ép các bước vào chuỗi dừng sớm.

Ý tưởng kết nối với **Monad** nằm ở khả năng ghép `A -> Result<B,E>` mà không tạo `Result<Result<B,E>,E>`. Không cần cài đặt một thư viện Monad tổng quát mới học được cách phân biệt miền hợp lệ với dữ liệu thô.

## 12. Kiểu tĩnh chưa đủ: ranh giới runtime và khả năng giả mạo

Branded type của TypeScript **không phải bằng chứng runtime không thể phá vỡ**.

~~~ts
const forged = 0 as Quantity; // Ép kiểu được, nhưng sai miền.

// Không được sử dụng assertion như một cách thay thế makeQuantity.
~~~

JavaScript chạy không mang thông tin brand; mã gọi từ JavaScript, dữ liệu JSON, ép kiểu `as`, `any` và các thư viện không đáng tin có thể tạo giá trị sai. Vì thế:

- Xem dữ liệu từ mạng, file, URL, UI và database ngoài là **`unknown` tại ranh giới**, trừ khi đã có một cơ chế xác thực đáng tin cậy.
- Đặt smart constructor trong module miền; chỉ xuất ra kiểu và các hàm tạo, hạn chế cho mã khác tạo bằng assertion theo quy ước và review.
- Kiểm tra lại khi giải mã hoặc tái tạo giá trị từ dữ liệu đã serialize: JSON không giữ các brand.
- Đừng xem `Readonly` là bất biến sâu ở runtime; các object hoặc mảng được chia sẻ vẫn có thể bị sửa qua một tham chiếu khác.
- Với quy tắc phụ thuộc trạng thái bên ngoài (tồn kho, hạn mức hiện tại, quyền truy cập), thực hiện **kiểm tra nghiệp vụ và đồng bộ tại thời điểm hành động**.

Nếu ứng dụng yêu cầu bảo đảm chặt chẽ hơn, có thể sử dụng class có constructor ẩn và hàm tạo kiểm tra, schema validation, mô hình bất biến sâu hoặc các khả năng refinement/dependent type của ngôn ngữ khác. Mỗi lựa chọn có chi phí thiết kế và giới hạn riêng.

### Tránh để trạng thái hợp lệ bị phá sau khi tạo

Giả sử một `CartLine` hợp lệ giữ tham chiếu đến object mutable bên trong. Sau khi tạo, nơi khác sửa object đó, làm mất bất biến; smart constructor không còn đủ. Vì vậy, bất biến **phải được bảo toàn cả sau thời điểm khởi tạo**, bằng cách giữ dữ liệu bất biến, tạo bản sao phòng vệ, đóng gói trạng thái hoặc kiểm soát quyền sửa.

Với `Sku` là chuỗi và `Quantity` là số trong ví dụ, các giá trị nguyên thủy không bị sửa tại chỗ. Với mảng hoặc object lồng nhau, cần cẩn thận hơn.

## 13. Ranh giới của khẩu hiệu “Make illegal states unrepresentable”

Thiết kế kiểu giúp giảm trường hợp sai, nhưng không có nghĩa **mọi rủi ro đều được giải quyết bằng kiểu**.

| Điều kiện | Có thể biểu diễn bằng kiểu đầu vào? | Cần xử lý bổ sung? |
| --- | --- | --- |
| Phải có ít nhất một phần tử | Có: `NonEmptyArray<T>` | Kiểm tra mảng thô khi tạo |
| Số lượng 1..99 | Có: `Quantity` có smart constructor | Kiểm tra runtime; chống ép kiểu |
| Trạng thái là pickup **hoặc** delivery | Có: discriminated union | Xác thực trường của từng nhánh |
| Phí không âm và chính xác đơn vị | Có thể đặt kiểu riêng | Chọn miền số, quy tắc làm tròn và serialize |
| Sản phẩm đang còn đủ trong kho | Không thể chỉ từ `Quantity` tĩnh | Kiểm tra snapshot, đồng bộ hoặc transaction |
| Người dùng đang có quyền thao tác | Không thể từ kiểu đơn giản không mang bối cảnh | Kiểm tra phân quyền tại thời điểm yêu cầu |
| Email thật sự tồn tại và nhận thư | Không thể từ regex/brand | Cần xác minh hệ thống bên ngoài |
| Chương trình không bao giờ tràn bộ nhớ | Không | Cần kiến trúc, giới hạn tài nguyên, đo lường |

Mục tiêu thực tế là **đưa những điều kiện ổn định của miền vào mô hình dữ liệu**, còn điều kiện động thì kiểm tra ở nơi có thông tin cần thiết. Việc chọn quá nhiều kiểu phức tạp có thể khiến API khó hiểu hơn lợi ích thu được.

## 14. Tiêu chí lựa chọn giữa dữ liệu rộng và dữ liệu đã tinh chỉnh

| Bối cảnh | Thiết kế gợi ý | Lý do |
| --- | --- | --- |
| Hàm tiếp nhận HTTP/JSON | `unknown -> Result<DomainInput, Error>` | Không tin kiểu dữ liệu ngoài |
| Lõi nghiệp vụ nhiều bước | `DomainInput -> Output` hoặc `DomainInput -> Result<Output,E>` | Không lặp lại kiểm tra cấu trúc |
| Hàm có thể thiếu kết quả bình thường | `A -> Option<B>` | Phân biệt có/không |
| Hàm kiểm tra độc lập nhiều trường | `RawFields -> Validation<ValidFields, Errors>` | Gom được nhiều lỗi |
| Hàm chọn bước tiếp theo từ kết quả trước | `A -> Result<B,E>`, ghép bằng `flatMap` | Phụ thuộc dữ liệu rõ ràng |
| Hàm rất nhỏ trong phạm vi cục bộ | Dùng kiểu đơn giản và guard rõ | Tránh trừu tượng hóa quá sớm |
| Giá trị chứa nhiều biến thể loại trừ | Discriminated union | Giảm tổ hợp cờ và trường tùy chọn bất hợp lệ |

Một chỉ dẫn thiết thực: **đừng đặt brand cho mọi số trong chương trình**. Hãy ưu tiên những quy tắc miền có ý nghĩa, được nhiều hàm tái sử dụng, hoặc khi việc dùng nhầm có hậu quả lớn. Khi chỉ có một bước xử lý cục bộ, `if` rõ ràng có thể tốt hơn một bộ khung kiểu trừu tượng.

## 15. Kiểm thử các cửa vào của miền

Smart constructor là điểm tập trung điều kiện hợp lệ. Vì thế, kiểm thử nên bao phủ cả **giá trị hợp lệ** và **các biên bị loại bỏ**:

| Hàm | Giá trị hợp lệ | Giá trị không hợp lệ |
| --- | --- | --- |
| `makeQuantity` | `1`, `50`, `99` | `0`, `-1`, `100`, `1.5`, `NaN`, `"3"` |
| `makeUnitPriceCents` | `0`, `25_000` | `-1`, `Infinity`, `2.5`, số nguyên không an toàn |
| `makeSku` | `"SKU-123"`, `" ab1 "` | `""`, `"!"`, `null`, chuỗi dài quá giới hạn |
| `parseQuantityText` | `"1"`, `"99"` | `"0"`, `"1.5"`, `" 2"`, `"-4"` |

Ví dụ kiểm thử không dùng framework:

~~~ts
const q1 = makeQuantity(1);
const q99 = makeQuantity(99);
const q100 = makeQuantity(100);
const wrongType = makeQuantity("2");

console.log(q1.ok);       // true
console.log(q99.ok);      // true
console.log(q100.ok);     // false
console.log(wrongType.ok);// false

const sku = makeSku(" ab1 ");
console.log(sku.ok && sku.value === "AB1"); // true
~~~

Ngoài kiểm thử ví dụ, có thể dùng **property-based testing** để sinh nhiều giá trị và kiểm tra thuộc tính:

- Mọi `Quantity` tạo thành công đều là số nguyên an toàn trong `[1, 99]`.
- Mọi `Sku` tạo thành công đều là chuỗi chuẩn hóa khớp quy tắc.
- Nếu một hàm nhận `Quantity` và `UnitPriceCents` hợp lệ, kết quả `lineSubtotalCents` không âm.
- Một hành động thất bại không được làm biến đổi snapshot đầu vào nếu hợp đồng yêu cầu hàm thuần.

Kiểm thử không tự chứng minh kiểu không thể bị giả mạo bằng `as` hoặc dữ liệu ngoài. Hợp đồng module, code review và kiểm tra runtime vẫn cần thiết.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Có `number` thì mọi số đều là đầu vào hợp lệ.” | Kiểu số thường rộng hơn miền nghiệp vụ, gồm cả giá trị biên và giá trị đặc biệt. |
| “Chỉ cần `if` ở mỗi hàm, không cần thiết kế kiểu.” | Guard cần thiết, nhưng đặt miền rõ giúp loại lặp lại và giảm bất nhất. |
| “Brand khiến giá trị sai không thể lọt vào ở runtime.” | Brand là ràng buộc compile time; assertion, JavaScript và JSON có thể vượt qua. |
| “Một smart constructor bảo đảm mọi quan hệ động đều đúng.” | Tồn kho, phân quyền và trạng thái bên ngoài cần kiểm tra tại thời điểm sử dụng. |
| “`Readonly` đồng nghĩa với bất biến sâu.” | Nó không tự đóng băng object lồng nhau lúc chạy. |
| “`Option` và `Result` là một.” | `Option` biểu diễn có/không; `Result` phân biệt thành công và lỗi có nguyên nhân. |
| “Hàm tổng không bao giờ gặp exception hay không kết thúc.” | Tổng tính theo miền là khái niệm cần nêu rõ phạm vi; runtime vẫn có giới hạn. |
| “Trạng thái hợp lệ phải chứa nhiều cờ Boolean.” | Các trường hợp loại trừ thường nên biểu diễn bằng kiểu tổng. |
| “Mọi điều kiện đều nên đưa vào kiểu phức tạp.” | Chỉ nên thêm mức trừu tượng mang lại lợi ích rõ rệt. |
| “Dùng hàm thuần thì không cần kiểm tra dữ liệu ngoài.” | Hàm thuần chỉ giúp suy luận sau khi đầu vào thỏa hợp đồng. |

## 17. Bài tập vận dụng

**Bài 1 — xác định miền.** Viết miền xác định của hàm `average(values)` nếu danh sách phải không rỗng. Đề xuất hai chữ ký: một chữ ký nhận danh sách bất kỳ và một chữ ký nhận `NonEmptyArray<number>`. Trường hợp danh sách rỗng được xử lý thế nào?

**Bài 2 — thiết kế kiểu số lượng.** Tạo kiểu `Quantity` biểu diễn số nguyên từ `1` đến `99`. Vì sao smart constructor phải kiểm tra `Number.isSafeInteger`, không chỉ so sánh `raw > 0`? Điều gì xảy ra với `NaN` và `Infinity`?

**Bài 3 — kiểu tổng thay cho cờ.** Một phiếu thanh toán có hai chế độ: trả bằng tiền mặt (`cash`) hoặc chuyển khoản (`transfer`, yêu cầu mã ngân hàng). Hãy viết discriminated union và hàm `describePayment` sao cho nhánh tiền mặt không cần mã ngân hàng.

**Bài 4 — kiểm tra độc lập.** Đầu vào sản phẩm gồm `sku` và `quantity`. Nếu cả hai sai, thiết kế nào trả tất cả lỗi trong một lượt? Nếu số lượng tối đa phụ thuộc loại sản phẩm được tra từ SKU, bước nào phải chờ kết quả trước?

**Bài 5 — nhận diện dữ liệu hợp lệ nhưng không được phép.** `Quantity = 5` hợp kiểu, kho chỉ còn `3`. Nên sửa kiểu `Quantity` để luôn có `quantity <= stock`, hay kiểm tra khi thực hiện đặt hàng? Giải thích ảnh hưởng của cập nhật đồng thời.

**Bài 6 — phân biệt thiếu và sai.** Form có mã giảm giá tùy chọn. Hãy thiết kế kiểu trả về sao cho ba kết quả được phân biệt: không nhập mã, nhập mã không hợp lệ, nhập mã hợp lệ. Vì sao `Option<Sku>` đơn lẻ không đủ nếu cần thông báo lỗi nhập sai?

**Bài 7 — áp dụng miền trong pipeline.** Viết luồng `rawQuantity -> parseQuantityText -> Quantity -> lineSubtotalCents`, kết hợp với `makeUnitPriceCents`. Chỉ ra nơi `Result` xử lý lỗi và nơi phép tính có thể giữ dạng hàm thuần nhận giá trị đã kiểm tra.

**Bài 8 — bảo toàn bất biến.** Có một object `Order` chứa mảng `items`. Smart constructor kiểm tra mảng không rỗng, nhưng sau đó bên ngoài vẫn giữ tham chiếu tới mảng và gọi `splice`. Điều kiện nào có thể bị phá? Hãy đề xuất cách bảo vệ snapshot.

**Bài 9 — lựa chọn mức trừu tượng.** Một hàm nội bộ chỉ dùng một lần để tính `a + b` với hai số đã xác thực. Có cần tạo brand `AddendA` và `AddendB` không? Nêu tiêu chí quyết định thay vì chọn theo khẩu hiệu.

**Gợi ý đối chiếu:** Bài 1: `readonly number[] -> Option<number>` hoặc `NonEmptyArray<number> -> number`, với giả định số và phép cộng phù hợp. Bài 2: kiểm tra số nguyên an toàn và miền; `NaN`, `Infinity`, số thập phân phải bị loại. Bài 3: union `{kind:"cash"} | {kind:"transfer"; bankCode:string}` và kiểm tra `bankCode` ở ranh giới. Bài 4: tích lũy lỗi độc lập; điều kiện theo sản phẩm chỉ chạy khi biết sản phẩm. Bài 5: kiểm tra tồn kho ở thời điểm hành động, có đồng bộ/transaction. Bài 6: `Result<Option<ValidCoupon>, CouponError>`. Bài 7: `Result` xử lý dữ liệu thô; hàm tính tổng nhận kiểu miền. Bài 8: cần sao chép phòng vệ hoặc dữ liệu bất biến sâu. Bài 9: ưu tiên đơn giản khi không có khả năng dùng nhầm mang ý nghĩa nghiệp vụ.

---

**Ghi nhớ:** Thiết kế hàm tốt không chỉ là viết biểu thức đúng; đó còn là **xác định miền đầu vào mà biểu thức có nghĩa**. Khi có thể, hãy đưa tiền điều kiện ổn định vào kiểu dữ liệu qua `NonEmptyArray`, kiểu tổng, brand và smart constructor; dùng `Result`/`Option` ở ranh giới để biểu diễn dữ liệu sai hoặc thiếu. Hãy giữ hàm nghiệp vụ thuần, nhận giá trị đã hợp lệ, và kiểm tra những quy tắc phụ thuộc bối cảnh tại thời điểm sử dụng. **Kiểu giúp diễn đạt hợp đồng, còn dữ liệu ngoài, trạng thái động và tác dụng phụ vẫn cần được quản lý bằng kiểm tra runtime và kiến trúc phù hợp.**
