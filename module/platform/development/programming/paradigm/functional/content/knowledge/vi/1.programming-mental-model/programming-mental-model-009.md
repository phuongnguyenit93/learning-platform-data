# Lộ trình học từ phép biến đổi đơn giản đến thiết kế ứng dụng

## 1. Đích đến của lộ trình

**Functional Programming (FP, lập trình hàm)** là cách tổ chức chương trình quanh các phép biến đổi dữ liệu và việc hợp thành hàm. Điểm khởi đầu không phải là thuộc tên các hàm `map`, `filter`, `reduce`, mà là trả lời được ba câu hỏi khi đọc một đoạn mã:

1. **Đầu vào và đầu ra là gì?** Có thể mô tả kết quả như một hàm của dữ liệu đầu vào không?
2. **Điều gì có thể thay đổi?** Hàm có sửa dữ liệu đang được nơi khác sử dụng, hoặc phụ thuộc vào trạng thái ẩn không?
3. **Tác dụng phụ xảy ra ở đâu?** Những thao tác như đọc đồng hồ, gọi API, ghi cơ sở dữ liệu, tạo ngẫu nhiên và gửi thanh toán được quản lý thế nào?

Lộ trình này đi từ **phép biến đổi thuần nhỏ** đến **thiết kế một luồng nghiệp vụ hoàn chỉnh**. Trên đường đi, ta lần lượt nắm pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, ranh giới tác dụng phụ, rồi đọc hiểu Functor/Monad ở mức mô hình ngôn ngữ. Mục tiêu cuối là chọn được phần nào của ứng dụng nên viết theo phong cách hàm và giải thích được đánh đổi của lựa chọn ấy.

Ví dụ dùng **TypeScript** để thể hiện kiểu dữ liệu rõ ràng; tư duy áp dụng tương tự cho JavaScript, Python, Kotlin, Scala, F#, Haskell và các ngôn ngữ khác. Trong ví dụ giỏ hàng, tiền được lưu bằng **số nguyên đồng Việt Nam** (`VND`), tránh sai số làm tròn thường gặp khi biểu diễn số tiền thập phân bằng `number`.

### Bản đồ học tập

| Chặng | Câu hỏi trọng tâm | Kết quả cần làm được |
| --- | --- | --- |
| 1. Phép biến đổi thuần | Khi nào cùng đầu vào luôn cho cùng kết quả? | Viết và kiểm thử hàm không phụ thuộc trạng thái ẩn |
| 2. Dữ liệu bất biến | Cập nhật dữ liệu mà không sửa giá trị cũ ra sao? | Tạo phiên bản mới của danh sách/đối tượng |
| 3. Hàm bậc cao | Diễn tả quy tắc xử lý danh sách thế nào? | Dùng `map`, `filter`, `reduce`, `flatMap` có chủ đích |
| 4. Hợp thành | Ghép các phép biến đổi thành quy trình ra sao? | Thiết kế pipeline có hợp đồng kiểu rõ ràng |
| 5. Đệ quy và đánh giá lười | Xử lý cấu trúc lồng nhau và dữ liệu theo nhu cầu thế nào? | Đọc được recursion và generator; nhận ra giới hạn |
| 6. Ranh giới tác dụng phụ | Đặt I/O, thời gian, lỗi và bất đồng bộ ở đâu? | Tách lõi nghiệp vụ khỏi phần giao tiếp thế giới ngoài |
| 7. Functor/Monad | `map` và `flatMap` khái quát hóa điều gì? | Nhận diện ngữ cảnh giá trị và phép nối các bước phụ thuộc |
| 8. Thiết kế ứng dụng | Chuyển toàn bộ tư duy trên thành hệ thống ra sao? | Xây luồng báo giá và đặt hàng dễ kiểm thử |

Các chặng là **các năng lực phụ thuộc nhau**, không phải số ngày bắt buộc. Chỉ chuyển chặng khi hoàn thành bài tập và giải thích được lý do mã hoạt động.

## 2. Chặng 1 — Bắt đầu từ một phép biến đổi thuần

Giả sử nghiệp vụ yêu cầu tính thành tiền của một dòng hàng. Phiên bản có trạng thái ẩn trông ngắn nhưng khó suy luận:

```ts
let currentPriceVnd = 200_000;
let currentQuantity = 2;

function lineTotalFromGlobals(): number {
  return currentPriceVnd * currentQuantity;
}
```

Kết quả phụ thuộc vào hai biến bên ngoài. Lời gọi giống hệt `lineTotalFromGlobals()` có thể cho kết quả khác sau khi một nơi khác gán lại chúng. Hãy chuyển các phụ thuộc thành tham số:

```ts
function lineTotalVnd(unitPriceVnd: number, quantity: number): number {
  return unitPriceVnd * quantity;
}

lineTotalVnd(200_000, 2); // 400_000
lineTotalVnd(200_000, 2); // Vẫn là 400_000
```

Một **pure function** (hàm thuần) có hai thuộc tính quan trọng:

- Với cùng đầu vào, hàm cho cùng kết quả (tính xác định trong điều kiện đang xét).
- Việc gọi hàm không tạo ra tác dụng phụ quan sát được bên ngoài, như sửa biến toàn cục, thay đổi đối tượng đầu vào, gửi request hoặc ghi tệp.

Do đó, có thể thay biểu thức `lineTotalVnd(200_000, 2)` bằng giá trị `400_000` mà không làm thay đổi hành vi xung quanh. Đây là ý tưởng **referential transparency** (tính trong suốt tham chiếu), giúp suy luận, tái sử dụng và kiểm thử cục bộ.

Một hàm có kết quả tính toán đúng nhưng tự ghi log, sửa mảng đầu vào hoặc đọc `Date.now()` không còn thuần theo nghĩa chặt chẽ. Không phải mọi hàm trong ứng dụng đều cần thuần: điều quan trọng là **nhận diện và cô lập phần không thuần**.

**Bài tập đạt mốc:** Viết các hàm `applyDiscount(priceVnd, percent)` và `isFreeShipping(subtotalVnd, thresholdVnd)`; nêu rõ quy tắc làm tròn và hợp đồng đầu vào. Kiểm tra ít nhất trường hợp giá bằng 0, giá thông thường và giá sát ngưỡng. Đừng để hàm đọc cấu hình hoặc giỏ hàng từ biến toàn cục.

## 3. Chặng 2 — Xem dữ liệu là những giá trị bất biến

Giả sử một dòng hàng gồm mã sản phẩm, đơn giá và số lượng:

```ts
type CartItem = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

const before: ReadonlyArray<CartItem> = [
  { sku: "BOOK", unitPriceVnd: 200_000, quantity: 1 },
  { sku: "PEN", unitPriceVnd: 20_000, quantity: 2 },
];

function changeQuantity(
  items: ReadonlyArray<CartItem>,
  sku: string,
  newQuantity: number,
): ReadonlyArray<CartItem> {
  return items.map((item) =>
    item.sku === sku ? { ...item, quantity: newQuantity } : item,
  );
}

const after = changeQuantity(before, "BOOK", 3);
// before[0].quantity === 1
// after[0].quantity === 3
```

Hàm trả một danh sách mới; danh sách ban đầu vẫn biểu diễn trạng thái trước đó. Cách làm này giảm nguy cơ một phần chương trình sửa dữ liệu mà phần khác không biết, đồng thời giúp giữ lịch sử thao tác, so sánh trạng thái, undo và kiểm thử.

`Readonly` và `ReadonlyArray` giúp TypeScript bắt nhiều phép gán sai **khi kiểm tra kiểu**; chúng không tự đóng băng đối tượng lúc chạy. Phép trải `{ ...item }` cũng chỉ sao chép **một tầng**. Nếu đối tượng có dữ liệu lồng nhau, cần cập nhật từng nhánh liên quan hoặc dùng cấu trúc dữ liệu/công cụ phù hợp. Các phần tử không đổi trong ví dụ được tái sử dụng theo tham chiếu: tính bất biến **không bắt buộc sao chép sâu toàn bộ cây dữ liệu**.

Tính bất biến có chi phí: tạo đối tượng và mảng mới có thể tăng cấp phát bộ nhớ; với bộ dữ liệu lớn hoặc vòng lặp nhạy hiệu năng, phải đo đạc trước khi chọn cấu trúc phù hợp. Tránh biến “bất biến” thành yêu cầu sao chép toàn bộ dữ liệu ở mọi bước.

**Bài tập đạt mốc:** Viết `removeItem(items, sku)` và `replacePrice(items, sku, newPriceVnd)` theo cách không sửa `items`. Chứng minh `before` không thay đổi, kể cả khi phép cập nhật chạm tới phần tử đầu tiên.

## 4. Chặng 3 — Dùng hàm bậc cao để diễn tả ý định

**Hàm bậc cao** (higher-order function) là hàm nhận hàm khác làm tham số hoặc trả về một hàm. Ví dụ, `filter` nhận vị từ kiểm tra phần tử, `map` nhận quy tắc biến đổi, còn `reduce` nhận quy tắc tích lũy.

```ts
const activeItems = before.filter((item) => item.quantity > 0);

const amountsVnd = activeItems.map((item) =>
  lineTotalVnd(item.unitPriceVnd, item.quantity),
);

const subtotalVnd = amountsVnd.reduce(
  (sum, amount) => sum + amount,
  0,
);
// 240_000
```

Đọc pipeline này theo nghĩa nghiệp vụ: **chọn các dòng còn hiệu lực → tính tiền từng dòng → cộng thành tổng**. Thay vì mô tả cách tăng chỉ số vòng lặp, mã mô tả phép biến đổi. Dẫu vậy, `for...of` vẫn hợp lý khi cần duyệt một lần, dừng sớm hoặc tránh cấp phát trung gian; viết theo phong cách hàm là lựa chọn thiết kế, không phải cuộc thi tránh vòng lặp.

Phân biệt các thao tác:

| Phép toán | Vai trò | Kiểu kết quả trực giác |
| --- | --- | --- |
| `map(f)` | Biến đổi từng phần tử, giữ cấu trúc danh sách | `A[] → B[]` |
| `filter(p)` | Giữ phần tử thỏa điều kiện | `A[] → A[]` |
| `reduce(f, seed)` | Gộp dãy thành một giá trị | `A[] → B` |
| `flatMap(f)` | Biến đổi từng phần tử rồi làm phẳng một tầng | `A[] → B[]` |

Ví dụ `flatMap` hữu ích khi mỗi đơn hàng có nhiều dòng hàng:

```ts
type Order = Readonly<{
  id: string;
  items: ReadonlyArray<CartItem>;
}>;

function orderedSkus(orders: ReadonlyArray<Order>): string[] {
  return orders.flatMap((order) => order.items.map((item) => item.sku));
}
```

Đừng nhầm `map` với `forEach`: callback của `map` **trả kết quả biến đổi**; `forEach` thường dùng khi cần thực hiện hành động, ví dụ xuất log, và bản thân nó không tạo mảng kết quả. Việc đặt I/O trong callback của `map` làm mất lợi ích của luồng biến đổi thuần.

**Bài tập đạt mốc:** Từ danh sách đơn hàng, trích toàn bộ mã sản phẩm bằng `flatMap`, lọc những mã có tiền tố `BOOK`, rồi đếm tổng số lần xuất hiện. Giải thích vì sao `reduce` bắt đầu từ `0` cho phép xử lý danh sách rỗng.

## 5. Chặng 4 — Hợp thành các bước nhỏ thành quy trình

**Composition** (hợp thành hàm) nghĩa là đầu ra của bước trước trở thành đầu vào của bước sau. Với `f: A → B` và `g: B → C`, ta được `g ∘ f: A → C`. Điều kiện quan trọng là kiểu dữ liệu và ý nghĩa nghiệp vụ giữa các bước phải khớp nhau.

```ts
const subtotal = (items: ReadonlyArray<CartItem>): number =>
  items.reduce(
    (sum, item) => sum + lineTotalVnd(item.unitPriceVnd, item.quantity),
    0,
  );

const onlyPositiveQuantity = (
  items: ReadonlyArray<CartItem>,
): ReadonlyArray<CartItem> => items.filter((item) => item.quantity > 0);

const calculateCartSubtotal = (items: ReadonlyArray<CartItem>): number =>
  subtotal(onlyPositiveQuantity(items));
```

Hàm `calculateCartSubtotal` chỉ kết hợp hai chính sách; từng bước đều có thể kiểm tra riêng. Khi pipeline phức tạp, đặt tên cho trạng thái trung gian thường rõ hơn lồng nhiều lời gọi:

```ts
function summarizeCart(items: ReadonlyArray<CartItem>) {
  const active = onlyPositiveQuantity(items);
  const amount = subtotal(active);
  return { itemCount: active.length, subtotalVnd: amount };
}
```

Không phải “càng nhiều hàm càng tốt”. Một hàm chỉ đáng tách khi nó có ý nghĩa, có hợp đồng rõ ràng hoặc được tái sử dụng/kiểm thử độc lập. Nếu pipeline liên tục đổi giữa kiểu dữ liệu không tương thích, đó có thể là dấu hiệu các bước chia chưa đúng ranh giới.

**Bài tập đạt mốc:** Thêm các bước `validateCart`, `calculateDiscount` và `calculateShipping`; vẽ luồng từ giỏ hàng đến báo giá. Ghi rõ `validateCart` báo lỗi bằng cách nào, ví dụ trả một kiểu kết quả thành công/thất bại, thay vì âm thầm lọc bỏ dữ liệu lỗi.

## 6. Chặng 5 — Đệ quy và đánh giá lười trong đúng bối cảnh

### 6.1. Đệ quy: giải bài toán bằng phiên bản nhỏ hơn của chính nó

**Recursion** cần có điều kiện dừng và bước đưa bài toán về một trường hợp nhỏ hơn. Nó thường phù hợp với cấu trúc cây, chẳng hạn các nhóm danh mục lồng nhau:

```ts
type Category = Readonly<{
  name: string;
  children: ReadonlyArray<Category>;
}>;

function countCategories(node: Category): number {
  return 1 + node.children.reduce(
    (total, child) => total + countCategories(child),
    0,
  );
}
```

Điều kiện dừng ở đây là nút lá có `children = []`, khi đó `reduce` trả `0` và nút lá được tính là `1`. Bài toán giảm dần theo độ sâu hữu hạn của cây. Nếu dữ liệu có vòng tham chiếu hoặc độ sâu rất lớn, triển khai này có thể không kết thúc hoặc tràn call stack; khi đó cần phát hiện vòng hoặc chuyển sang thuật toán có stack tường minh.

### 6.2. Lazy evaluation: chỉ tính khi có nhu cầu

Với cách đánh giá **eager**, toàn bộ kết quả trung gian thường được tạo ngay. **Lazy evaluation** hoãn tạo giá trị cho tới khi người dùng cần nó. JavaScript có thể mô phỏng luồng lười bằng generator:

```ts
function* positiveItems(
  items: ReadonlyArray<CartItem>,
): Generator<CartItem> {
  for (const item of items) {
    if (item.quantity > 0) yield item;
  }
}

const iterator = positiveItems(before);
const first = iterator.next().value; // Chỉ đi đến phần tử hợp lệ đầu tiên
```

Lazy evaluation có thể tiết kiệm công việc khi chỉ cần vài kết quả đầu, hoặc khi làm việc với luồng dữ liệu dài. Nhưng nó cũng thay đổi **thời điểm** tính toán và thời điểm lỗi xuất hiện; việc truy vết có thể khó hơn. Generator của JavaScript là **iterator có trạng thái khi tiêu thụ**, nên không được đồng nhất máy móc “lazy” với “pure”. Trong Haskell, đánh giá lười là đặc tính cốt lõi của mô hình ngôn ngữ; trong JavaScript/TypeScript, ta thường chủ động dùng iterator, generator hoặc thư viện luồng.

**Bài tập đạt mốc:** Viết `countCategories` cho cây ba tầng và nêu điều kiện dừng. Sau đó tạo generator trả các dòng hàng có số lượng dương; quan sát sự khác nhau giữa lấy phần tử đầu và chuyển toàn bộ kết quả thành mảng.

## 7. Chặng 6 — Quản lý tác dụng phụ tại ranh giới ứng dụng

Ứng dụng thực tế phải đọc dữ liệu, nhận thời gian, gọi mạng, ghi nhận thanh toán và xử lý lỗi. FP không loại bỏ các thao tác này. Nó hướng tới **functional core, imperative shell**: phần lõi đưa ra quyết định bằng phép tính thuần; lớp ngoài thực hiện tương tác với môi trường.

```mermaid
flowchart LR
  A[HTTP / UI / Cơ sở dữ liệu] --> B[Kiểm tra và chuẩn hóa đầu vào]
  B --> C[Hàm nghiệp vụ thuần]
  C --> D[Quyết định / dữ liệu kết quả]
  D --> E[Ghi dữ liệu / gọi dịch vụ]
```

Ví dụ, chính sách báo giá cần giá và số lượng, **không cần** tự đọc cơ sở dữ liệu hay gọi cổng thanh toán:

```ts
type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingVnd: number;
  totalVnd: number;
}>;

type Coupon = "NONE" | "SAVE10";

function quote(items: ReadonlyArray<CartItem>, coupon: Coupon): Quote {
  const active = items.filter((item) => item.quantity > 0);
  const subtotalVnd = subtotal(active);
  const discountVnd = coupon === "SAVE10"
    ? Math.floor(subtotalVnd * 0.1)
    : 0;
  // Chính sách minh họa: miễn phí vận chuyển nếu giỏ trống
  // hoặc tổng tiền TRƯỚC giảm giá đạt 500.000đ.
  const shippingVnd = active.length === 0 || subtotalVnd >= 500_000
    ? 0
    : 30_000;

  return {
    subtotalVnd,
    discountVnd,
    shippingVnd,
    totalVnd: subtotalVnd - discountVnd + shippingVnd,
  };
}
```

Đây là hàm thuần **với tiền điều kiện** `items` đã được kiểm tra: `sku` hợp lệ, `unitPriceVnd` là số nguyên không âm, `quantity` là số nguyên không âm, các phép tính không vượt phạm vi số nguyên an toàn; `coupon` là một giá trị cho phép. Kiểm tra và trả lỗi cho dữ liệu người dùng cần thực hiện ở tầng vào. Việc `filter` bỏ dòng có số lượng `0` là quy tắc nghiệp vụ, không phải cơ chế sửa dữ liệu lỗi như `quantity = -2`.

Tầng điều phối nhận một cổng tác dụng phụ (dependency injection) từ bên ngoài:

```ts
type PaymentGateway = Readonly<{
  charge: (amountVnd: number, idempotencyKey: string) => Promise<string>;
}>;

async function checkout(
  items: ReadonlyArray<CartItem>,
  coupon: Coupon,
  idempotencyKey: string,
  payment: PaymentGateway,
): Promise<{ receiptId: string; amountVnd: number }> {
  // Giả định dữ liệu đã được kiểm tra ở ranh giới đầu vào.
  const amountVnd = quote(items, coupon).totalVnd;
  if (amountVnd <= 0) throw new Error("Không có số tiền cần thanh toán");

  const receiptId = await payment.charge(amountVnd, idempotencyKey);
  return { receiptId, amountVnd };
}
```

`checkout` không thuần vì gọi dịch vụ thanh toán; nó được giữ ngắn để thấy rõ tác dụng phụ xảy ra ở đâu. `PaymentGateway` cho phép dùng implementation thật trong ứng dụng hoặc implementation giả trong kiểm thử. `idempotencyKey` được truyền vào để tầng thanh toán có thể chống giao dịch trùng khi thử lại; **chỉ truyền khóa chưa tự đảm bảo idempotency**, dịch vụ thật phải thực thi chính sách đó.

Cần suy luận về thời gian, random, lỗi và bất đồng bộ tương tự: truyền “thời điểm hiện tại” như một giá trị cho hàm tính hạn dùng; truyền bộ sinh ID hoặc cổng tạo ID từ lớp ngoài; để phần đọc/ghi và xử lý retry nằm ở tầng điều phối. Một hàm `async` không tự nhiên là thuần; mức độ thuần phụ thuộc các thao tác mà nó thực hiện.

**Bài tập đạt mốc:** Thử viết `isExpired(expiry, now)` chỉ phụ thuộc hai tham số. Tạo một cổng `Clock` có phương thức `now()` ở tầng ngoài và chỉ gọi nó trước khi đưa `now` vào hàm thuần. Giải thích vì sao test với thời điểm cố định ổn định hơn test gọi `Date.now()` bên trong hàm.

## 8. Chặng 7 — Functor và Monad như cách nói về ngữ cảnh

Đây là chặng **nâng cao sau khi đã quen `map`, hợp thành và xử lý lỗi**. Hai khái niệm này dễ hiểu hơn khi xem một giá trị đang nằm trong một “ngữ cảnh”: có thể là danh sách nhiều giá trị, một giá trị tùy chọn, một kết quả có lỗi, hoặc một tác vụ bất đồng bộ.

**Functor** khái quát ý tưởng áp dụng một hàm `A → B` cho giá trị bên trong ngữ cảnh, mà vẫn giữ hình thức ngữ cảnh. Với mảng, đó là `map`:

```ts
const pricesVnd = [100_000, 200_000];
const doubled = pricesVnd.map((price) => price * 2);
// [200_000, 400_000]: vẫn là một mảng
```

Functor hợp lệ về mặt toán học phải tuân theo những quy luật cơ bản: `map` với hàm đồng nhất không đổi kết quả, và `map` của phép hợp thành phải tương đương hợp thành hai lần `map`. Các quy luật cho phép thay đổi cách tổ chức pipeline mà vẫn giữ ý nghĩa.

**Monad** thêm phép nối các bước mà mỗi bước lại trả về một giá trị **trong cùng ngữ cảnh**. Với mảng, `flatMap` thực hiện `map` rồi làm phẳng một tầng:

```ts
const groups = [["A", "B"], ["C"]];
const letters = groups.flatMap((group) => group);
// ["A", "B", "C"] thay vì [["A", "B"], ["C"]]
```

Khi một phép tìm kiếm có thể trả về **không có kết quả**, kiểu `Option`/`Maybe` có thể mô hình hóa tình huống ấy; khi một phép tính có thể **thất bại**, `Result`/`Either` thường biểu diễn thành công và lỗi thành hai nhánh tường minh. Một `flatMap` thích hợp cho phép nối các hàm trả cùng loại ngữ cảnh mà không phải kiểm tra thủ công một tầng lồng ở mỗi bước. Một số ngôn ngữ hoặc thư viện cũng đưa ra thao tác tương tự cho bất đồng bộ (`Promise.then` trong JavaScript có hành vi tự kết nối Promise, dù không nên đồng nhất mọi đặc điểm của JavaScript Promise với một Monad toán học tổng quát).

Trong ứng dụng hằng ngày, **chưa cần tự viết thư viện Functor/Monad** để hưởng lợi từ mô hình này. Hãy bắt đầu bằng câu hỏi: “Hàm trả về một giá trị trực tiếp, một tập giá trị, một giá trị có thể thiếu, hay một kết quả có thể lỗi?” Sau đó chọn kiểu và phép kết nối phù hợp. Đổi tên `map` thành thuật ngữ trừu tượng mà không làm rõ kiểu dữ liệu sẽ chỉ khiến mã khó đọc hơn.

**Bài tập đạt mốc:** Giải thích tại sao `orders.map(o => o.items.map(...))` tạo danh sách lồng nhau, còn `orders.flatMap(o => o.items.map(...))` tạo danh sách phẳng. Nêu một tình huống nên trả `Result` thay vì `throw`, chẳng hạn xác thực mã giảm giá theo quy tắc nghiệp vụ.

## 9. Chặng 8 — Từ bài tập nhỏ đến thiết kế ứng dụng

Hãy dùng **ứng dụng báo giá và thanh toán đơn hàng** làm bài thực hành kết hợp. Chức năng tối thiểu: nhận danh sách sản phẩm và mã giảm giá, kiểm tra dữ liệu, tính báo giá, hiển thị kết quả, rồi gửi yêu cầu thanh toán. Chia trách nhiệm như sau:

| Thành phần | Công việc | Tính chất |
| --- | --- | --- |
| Bộ nhận dữ liệu (HTTP/UI) | Nhận JSON, chuyển đổi kiểu, từ chối đầu vào sai | Có tương tác ngoài |
| `validateCart` | Xác nhận số nguyên, giới hạn tiền/số lượng, sản phẩm được phép mua | Có thể thuần nếu nhận đủ dữ liệu |
| `quote` | Tính tổng tiền, giảm giá, phí vận chuyển từ dữ liệu hợp lệ | Thuần |
| Tầng điều phối | Nạp giá đáng tin cậy, gọi báo giá, xử lý kết quả và lỗi | Có tương tác ngoài |
| `PaymentGateway` | Gửi thanh toán, quản lý idempotency, trả kết quả | Có tác dụng phụ |
| Bộ lưu trữ | Lưu đơn, trạng thái thanh toán và lịch sử | Có tác dụng phụ |

Quy trình triển khai theo thứ tự tăng độ khó:

1. **Bước đầu:** Tính `lineTotalVnd` và `subtotal` từ dữ liệu cứng. Kiểm thử bằng phép so sánh giá trị thông thường.
2. **Thêm chính sách:** Cài `quote` với giảm 10% và phí giao hàng. Mỗi chính sách có đầu vào và kết quả định nghĩa trước.
3. **Thêm bất biến:** Cập nhật giỏ hàng bằng `changeQuantity`, giữ nguyên phiên bản trước để kiểm tra sự thay đổi.
4. **Thêm điều kiện biên:** Phân biệt giỏ trống, coupon không hợp lệ, số lượng âm, tiền vượt phạm vi số nguyên. Quy định rõ lỗi thuộc bước kiểm tra đầu vào hay thuộc nghiệp vụ.
5. **Thêm tích hợp:** Viết `checkout` nhận `PaymentGateway`; dùng đối tượng giả để kiểm tra số tiền gửi đi, lỗi và tình huống thử lại.
6. **Thiết kế luồng thật:** Xác định dữ liệu giá nào được phép tin từ client; trong hệ thống thật phải lấy giá được xác thực từ phía server trước khi tính tiền. Phân biệt “báo giá” với “đã thu tiền”; quản lý giao dịch, tính nhất quán, trạng thái thất bại và quan sát lỗi.

### Kiểm tra kết quả bằng ví dụ cụ thể

Các phép tính dưới đây dùng quy tắc vận chuyển của `quote`: tổng hàng **trước giảm giá** từ 500.000đ được miễn phí vận chuyển.

```ts
const book: CartItem = {
  sku: "BOOK",
  unitPriceVnd: 200_000,
  quantity: 2,
};

const a = quote([book], "NONE");
// subtotal = 400.000; discount = 0; shipping = 30.000; total = 430.000

const b = quote([book], "SAVE10");
// subtotal = 400.000; discount = 40.000; shipping = 30.000; total = 390.000

const c = quote([{ ...book, quantity: 3 }], "SAVE10");
// subtotal = 600.000; discount = 60.000; shipping = 0; total = 540.000
```

Một số tính chất nên kiểm thử thay vì chỉ so sánh ba ví dụ cố định:

- Nếu dữ liệu hợp lệ và không có giảm giá âm, `totalVnd` phải không âm.
- Đổi thứ tự các dòng hàng không làm thay đổi tổng tiền nếu chính sách không phụ thuộc thứ tự.
- Chạy `quote` nhiều lần trên cùng dữ liệu hợp lệ cho cùng kết quả và không sửa giỏ hàng.
- Tăng số lượng một sản phẩm có giá dương không làm giảm `subtotalVnd`.
- Với cùng giá trị báo giá, đối tượng `PaymentGateway` giả phải nhận đúng số tiền và khóa chống trùng do lớp ngoài cung cấp.

Các tính chất này giúp nhận diện lỗi kiến trúc: nếu kiểm thử báo giá phải bật server, tạo kết nối mạng hoặc chờ cơ sở dữ liệu, rất có thể phần lõi đang phụ thuộc quá sâu vào phần I/O.

## 10. Tự đánh giá và lựa chọn phong cách thiết kế

Đến cuối lộ trình, hãy tự giải thích các tình huống sau mà không cần chạy mã:

1. **Pure function:** Hai lần gọi hàm có cùng đối số nhưng khác kết quả vì đọc đồng hồ; thuộc tính nào đã bị vi phạm và nên sửa bằng cách nào?
2. **Immutability:** Viết `{ ...state }` nhưng thay đổi `state.user.address.city` vẫn làm dữ liệu cũ đổi theo; vì sao bản sao một tầng chưa đủ?
3. **Higher-order function:** Khi cần lọc, biến đổi và cộng dữ liệu, `filter`/`map`/`reduce` diễn đạt được điều gì mà vòng `for` không thể hiện trực tiếp?
4. **Composition:** Mỗi phép biến đổi hoạt động riêng lẻ, nhưng ghép chúng lại bị sai kiểu; kiểm tra điều gì tại ranh giới giữa hai hàm?
5. **Recursion/lazy:** Khi nào phải lo vòng lặp tham chiếu, stack overflow, hoặc thời điểm thực thi bị trì hoãn?
6. **Effects:** Gọi API, sinh ID, ghi log và thanh toán nên nằm ở đâu để chính sách nghiệp vụ kiểm thử độc lập được?
7. **Functor/Monad:** Khác biệt giữa biến đổi giá trị trong ngữ cảnh bằng `map` và nối các bước trả về ngữ cảnh bằng `flatMap` là gì?

### Đánh đổi khi áp dụng vào phần mềm thực tế

| Tình huống | Điểm mạnh của phong cách hàm | Điều cần cân nhắc |
| --- | --- | --- |
| Tính toán nghiệp vụ, quy tắc giá | Dễ kiểm thử, thay thế và suy luận | Đừng chia nhỏ tới mức mất ngữ cảnh nghiệp vụ |
| Trạng thái giao diện hoặc dữ liệu chia sẻ | Bản cập nhật bất biến giúp dự đoán thay đổi | Cấp phát, sao chép và cấu trúc lồng sâu |
| Xử lý chuỗi dữ liệu | Pipeline dễ đọc, dễ hợp thành | Nhiều bước trung gian có thể tốn bộ nhớ; cần đo hiệu năng |
| Cấu trúc cây | Đệ quy phản ánh cấu trúc dữ liệu | Độ sâu, vòng tham chiếu, giới hạn stack |
| Luồng lớn hoặc chỉ đọc vài phần tử | Lazy tránh tính phần chưa sử dụng | Khó truy vết thời điểm chạy và thời điểm phát sinh lỗi |
| Tích hợp I/O bất đồng bộ | Lõi thuần tách rõ khỏi ngoại vi | Vẫn phải quản trị retry, timeout, nhất quán và lỗi thực tế |
| Kiểu `Option`/`Result` và phép nối | Mô hình hóa lỗi/thiếu dữ liệu minh bạch | Khái niệm trừu tượng có thể làm đội nhóm khó tiếp cận |

Không có ràng buộc phải biến mọi đoạn mã thành hàm thuần. Hệ thống thường kết hợp hợp lý nhiều phong cách: đối tượng giúp đóng gói tài nguyên hoặc vòng đời, hàm thuần giúp thể hiện quy tắc, còn thủ tục điều phối thực hiện các bước tương tác. Tiêu chí đánh giá là **tính đúng đắn, khả năng suy luận, độ dễ kiểm thử, khả năng bảo trì và chi phí vận hành**.

### Dấu hiệu đã sẵn sàng chuyển sang thiết kế ứng dụng lớn hơn

Bạn có thể tự viết một pipeline từ đầu vào đã được xác thực tới kết quả nghiệp vụ; các phép tính cốt lõi không gọi I/O; trạng thái cũ được bảo toàn khi cập nhật; kiểm thử có thể chạy với dữ liệu cố định; mỗi tác dụng phụ có chủ sở hữu rõ ràng; và bạn giải thích được vì sao chọn `map`, `flatMap`, đệ quy hoặc iterator cho tình huống cụ thể. Khi đạt các dấu hiệu đó, bạn đã đi từ việc **biết cú pháp lập trình hàm** tới việc **dùng tư duy hàm để thiết kế phần mềm**.
