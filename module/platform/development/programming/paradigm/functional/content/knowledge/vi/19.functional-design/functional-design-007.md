# Chọn ranh giới hàm theo khái niệm nghiệp vụ thay vì số dòng

Một hàm dài chưa chắc thiết kế kém, và một hàm chỉ có hai dòng chưa chắc thiết kế tốt. Trong **thiết kế bằng hàm**, ranh giới hợp lý xuất hiện khi ta nhận diện được một **khái niệm, quyết định hoặc bất biến của nghiệp vụ** có tên gọi và hợp đồng riêng. Số dòng là dấu hiệu để xem xét độ phức tạp, nhưng không phải tiêu chuẩn quyết định nơi bắt đầu và kết thúc một hàm.

Bài này thuộc module **`FUNCTIONAL_PROGRAMMING`**. Ta dùng tư duy hàm thuần (*pure function*), dữ liệu bất biến, hợp thành và hàm bậc cao để lựa chọn ranh giới dễ hiểu, dễ kiểm thử và dễ thay đổi. Những nguyên tắc ấy cũng giúp định vị tác dụng phụ ở lớp thích hợp, thay vì để các thao tác lưu dữ liệu hoặc gửi yêu cầu mạng làm mờ quy tắc nghiệp vụ.

Sau khi học, bạn có thể:

- Xác định ranh giới hàm theo **trách nhiệm nghiệp vụ** và những lý do thay đổi độc lập.
- Đặt tên hàm, đầu vào và đầu ra để bộc lộ ý nghĩa, thay vì che giấu nó sau các bước thao tác kỹ thuật.
- Tách kiểm tra điều kiện hợp lệ, tính toán và I/O thành những hợp đồng rõ ràng mà vẫn giữ được một luồng hợp thành dễ đọc.
- Nhận diện cả hai cực đoan: một hàm ôm nhiều quyết định không liên quan và quá nhiều hàm nhỏ không có khái niệm riêng.
- Thiết kế và thay đổi một quy trình báo giá minh họa bằng TypeScript mà không phải sửa tràn lan.

## 1. Độ dài mã không định nghĩa trách nhiệm

Xét một hàm:

```ts
const applyPercentage = (amount: number, rate: number): number =>
  Math.floor(amount * rate);
```

Hàm này ngắn, nhưng tên `applyPercentage` chưa cho biết đó là khuyến mãi, thuế, phí dịch vụ hay tỷ lệ hoàn tiền. Không phải lúc nào một hàm tổng quát cũng xấu: nếu cả hệ thống thật sự có một phép toán dùng chung với quy tắc làm tròn thống nhất, nó có thể phù hợp. Tuy nhiên, dùng nó làm **giao diện nghiệp vụ duy nhất** sẽ khiến nơi gọi phải nhớ những quy tắc nằm rải rác:

```ts
const discount = applyPercentage(subtotal, 0.1);
const shipping = subtotal - discount >= 500_000 ? 0 : 30_000;
```

Người đọc phải tự suy ra vì sao giảm giá là `10%`, vì sao miễn phí vận chuyển từ `500.000` đồng, và ngưỡng miễn phí vận chuyển dựa trên số tiền **trước hay sau giảm giá**. Nếu các quyết định ấy thực sự thuộc chính sách bán hàng, chúng xứng đáng có tên trong mô hình:

```ts
const discount = calculatePromotionDiscountVnd(subtotal, coupon);
const afterDiscount = subtotal - discount;
const shipping = calculateShippingFeeVnd(afterDiscount);
```

Ở chiều ngược lại, tách mọi phép cộng, phép so sánh, thao tác gán hoặc biểu thức một dòng thành các hàm như `subtractTwoNumbers`, `checkIfGreaterOrEqual`, `returnObject` thường chỉ khiến người đọc phải nhảy qua nhiều nơi để hiểu một quyết định đơn giản.

> **Nguyên tắc:** Hãy hỏi “hàm này biểu diễn quyết định nào của hệ thống?” trước khi hỏi “hàm này dài bao nhiêu dòng?”.

Một hàm ngắn mà kết hợp hai quyết định độc lập vẫn có thể cần tách. Một hàm dài dùng để diễn đạt **một thuật toán hoặc một chính sách thống nhất**, có luồng đọc rõ ràng, có thể giữ nguyên hoặc chỉ cần trích helper kỹ thuật khi việc đó làm sáng nghĩa hơn.

## 2. Cách tìm ranh giới từ ngôn ngữ nghiệp vụ

Khi trao đổi yêu cầu với người phụ trách sản phẩm, hãy ghi lại các **cụm động từ có ý nghĩa** và điều kiện đi kèm:

- **Kiểm tra giỏ hàng:** mỗi mặt hàng cần có mã, giá và số lượng hợp lệ.
- **Tính tiền hàng:** cộng giá từng mặt hàng nhân số lượng.
- **Áp dụng khuyến mãi:** mã `SAVE10` chỉ có hiệu lực khi tiền hàng đạt ngưỡng.
- **Tính phí vận chuyển:** dựa trên tiền hàng sau khi trừ giảm giá.
- **Lập báo giá:** kết hợp các khoản thành giá cuối và chi tiết thành phần.
- **Lưu báo giá:** chuyển bản báo giá sang hệ thống lưu trữ.

Những cụm trên là ứng viên cho hàm hoặc thành phần riêng vì chúng có **ý nghĩa**, **điều kiện hợp lệ** hoặc **lý do thay đổi** khác nhau. Dù vậy, một cụm từ trong yêu cầu không bắt buộc tương ứng với một hàm: có trường hợp nó chỉ là một trường dữ liệu hoặc một nhánh bên trong quyết định lớn hơn.

| Câu hỏi thiết kế | Dấu hiệu nên có ranh giới | Ví dụ |
| --- | --- | --- |
| Có tên nghiệp vụ ổn định? | Người trong lĩnh vực có thể giải thích nó mà không đọc mã | “Phí vận chuyển”, “Điều kiện dùng voucher” |
| Có bất biến cần bảo vệ? | Đầu ra chỉ được tạo khi các điều kiện cụ thể được thỏa mãn | Không báo giá giỏ hàng rỗng |
| Có lý do thay đổi độc lập? | Chính sách mới có thể được sửa riêng | Ngưỡng miễn phí vận chuyển thay đổi |
| Có đầu vào/đầu ra rõ ràng? | Hàm nhận đúng dữ liệu cần và trả kết quả có nghĩa | `calculateShippingFeeVnd(payableVnd)` |
| Có thể hợp thành tự nhiên? | Kết quả của bước trước cung cấp đủ thông tin cho bước sau | Giảm giá → giá sau giảm → phí vận chuyển |
| Có cần I/O hay trạng thái bên ngoài? | Cần một ranh giới adapter để kiểm soát hiệu ứng | Lưu báo giá vào cơ sở dữ liệu |

**Tính kết dính** (*cohesion*) là tiêu chí xuyên suốt: những dòng mã trong cùng hàm nên cùng phục vụ một trách nhiệm có thể gọi tên. Khi sửa một chính sách mà phải thay logic của nhiều trách nhiệm không liên quan, ranh giới hiện tại có thể đang đặt sai.

## 3. Ví dụ: báo giá giỏ hàng và các quy tắc rõ ràng

Ta thiết kế chức năng báo giá cho một cửa hàng minh họa. Quy tắc được nêu cụ thể để tránh nhập nhằng:

1. Mỗi giỏ hàng phải có ít nhất một dòng. Mã sản phẩm không được trống; đơn giá tính bằng đồng Việt Nam là số nguyên không âm; số lượng là số nguyên dương.
2. **Tiền hàng** bằng tổng `đơn giá × số lượng` của tất cả dòng.
3. Mã `SAVE10` giảm `10%` tiền hàng nếu tiền hàng từ **200.000 đồng** trở lên; mã `NONE` không giảm. Số tiền giảm làm tròn xuống đồng nguyên.
4. **Tiền hàng sau giảm** bằng tiền hàng trừ giảm giá.
5. Phí vận chuyển bằng **0 đồng** nếu tiền hàng sau giảm từ **500.000 đồng** trở lên, ngược lại là **30.000 đồng**.
6. **Tổng thanh toán** bằng tiền hàng sau giảm cộng phí vận chuyển.

Đây chỉ là chính sách ví dụ để nghiên cứu cách chọn ranh giới hàm; nó không đại diện cho thuế hoặc chính sách thương mại thực tế.

Sơ đồ hợp thành:

```mermaid
flowchart TD
    I["Các dòng hàng + mã khuyến mãi"] --> V["Kiểm tra giỏ hàng"]
    V -->|Giỏ hợp lệ| S["Tính tiền hàng"]
    V -->|Không hợp lệ| E["Trả lỗi có kiểu"]
    S --> D["Tính giảm giá theo chính sách"]
    D --> P["Tính tiền hàng sau giảm"]
    P --> F["Tính phí vận chuyển"]
    F --> Q["Lập báo giá"]
    S --> Q
    D --> Q
    P --> Q
    Q --> R["Báo giá bất biến"]
```

Chúng ta có thể viết toàn bộ bằng một hàm rất dài, rồi gọi I/O bên trong. Nhưng việc đặt tên những **chính sách riêng** giúp người đọc nhận ra nơi cần thay đổi khi cửa hàng điều chỉnh voucher hoặc quy tắc vận chuyển.

## 4. Một phiên bản khó mở rộng

Đây là cách viết có khả năng hoạt động với dữ liệu hợp lệ, nhưng dồn quá nhiều trách nhiệm vào một hàm:

```ts
// Mã minh họa thiết kế cần cải thiện.
const createAndSaveQuote = async (cart: CartLine[], coupon: string) => {
  if (cart.length === 0) {
    throw new Error("Empty cart");
  }

  let sum = 0;
  for (const line of cart) {
    if (line.quantity <= 0 || line.unitPriceVnd < 0) {
      throw new Error("Invalid line");
    }
    sum += line.quantity * line.unitPriceVnd;
  }

  const discount = coupon === "SAVE10" && sum >= 200_000
    ? Math.floor(sum * 0.1)
    : 0;
  const payable = sum - discount;
  const shipping = payable >= 500_000 ? 0 : 30_000;

  const quote = { subtotalVnd: sum, discountVnd: discount,
    payableVnd: payable, shippingVnd: shipping,
    totalVnd: payable + shipping };

  console.log("Calculated quote", quote);
  await repository.save(quote);
  return quote;
};
```

Các tên `CartLine` và `repository` ở đây là thành phần được giả định đã có để minh họa; phiên bản chạy độc lập sẽ xuất hiện ở mục tiếp theo.

Vấn đề không nằm ở việc đoạn mã này dài hay ngắn, mà ở **sự pha trộn trách nhiệm**:

- Xác thực dữ liệu có lỗi và cần phản hồi đầu vào theo hợp đồng.
- Quyết định giảm giá và vận chuyển là chính sách nghiệp vụ.
- Dựng báo giá là hợp thành dữ liệu.
- In log và lưu kho là tác dụng phụ phụ thuộc môi trường.

Khi thay chính sách giảm giá, sửa lớp lưu trữ hoặc thử nghiệm lỗi nhập liệu, cùng một hàm bị tác động. Nếu `repository.save` lỗi, người gọi còn phải phân biệt ngoại lệ I/O với ngoại lệ do giỏ hàng không hợp lệ. Nếu chỉ thử phần tính giá, bài kiểm thử có thể cần giả lập cả hệ thống lưu trữ.

Ngược lại, cũng đừng biến mã thành hàng chục hàm một dòng như `add`, `multiply`, `greaterThanOrEqual` chỉ vì muốn “mỗi hàm ngắn”. Những helper đó không tự nói lên hợp đồng nghiệp vụ và có thể làm tăng chi phí đọc mã.

## 5. Thiết kế lại bằng các hàm mang ý nghĩa nghiệp vụ

Ta dùng TypeScript để mô hình hóa các khái niệm tường minh. Toàn bộ các khối mã trong mục này được viết nối tiếp để có thể ghép thành **một ví dụ hoàn chỉnh**.

### 5.1. Kiểu dữ liệu và kết quả kiểm tra

```ts
type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type Coupon = "NONE" | "SAVE10";

type QuoteError =
  | Readonly<{ kind: "EmptyCart" }>
  | Readonly<{ kind: "InvalidLine"; sku: string }>
  | Readonly<{ kind: "AmountOverflow" }>;

type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  payableVnd: number;
  shippingVnd: number;
  totalVnd: number;
}>;

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A>(value: A): Result<A, never> => ({
  ok: true,
  value,
});

const err = <E>(error: E): Result<never, E> => ({
  ok: false,
  error,
});
```

Tên `unitPriceVnd` và `subtotalVnd` nói rõ đơn vị của số tiền, giúp tránh trộn số tiền nguyên với tỷ lệ phần trăm hoặc số tiền dùng đơn vị khác. `QuoteError` biểu diễn những trường hợp từ chối báo giá đã được dự kiến.

### 5.2. Ranh giới kiểm tra giỏ hàng

```ts
const validateCart = (
  lines: readonly CartLine[],
): Result<readonly CartLine[], QuoteError> => {
  if (lines.length === 0) {
    return err({ kind: "EmptyCart" });
  }

  for (const line of lines) {
    const invalid =
      typeof line.sku !== "string" ||
      line.sku.trim().length === 0 ||
      !Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0 ||
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0;

    if (invalid) {
      return err({ kind: "InvalidLine", sku: String(line.sku) });
    }
  }

  const total = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0,
  );

  if (!Number.isSafeInteger(total)) {
    return err({ kind: "AmountOverflow" });
  }

  // Trả một bản sao nông của danh sách, tránh phụ thuộc
  // vào thay đổi thêm/bớt phần tử ngoài hàm.
  return ok(lines.map((line) => ({ ...line })));
};
```

Hàm `validateCart` có trách nhiệm **quyết định một giỏ có đủ điều kiện để báo giá hay không**. Nó trả lỗi dưới dạng dữ liệu, không in log và không lưu cơ sở dữ liệu. Quy tắc kiểm tra số nguyên an toàn là ranh giới thực dụng của ví dụ dùng `number`; sản phẩm tài chính cần cân nhắc giới hạn, số nguyên lớn hoặc thư viện tiền tệ phù hợp.

Do ví dụ nhận `CartLine[]` đã có kiểu, mã không thay thế bước *parse* dữ liệu `unknown` từ JSON hay API. Trong hệ thống thật, cần kiểm tra cả cấu trúc đầu vào trước khi truyền vào hàm này. `readonly` trong TypeScript hỗ trợ kỷ luật bất biến ở thời điểm kiểm tra kiểu; nó không tự `Object.freeze` mọi đối tượng ở runtime.

### 5.3. Các hàm chính sách có tên riêng

```ts
const calculateSubtotalVnd = (
  lines: readonly CartLine[],
): number =>
  lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0,
  );

const calculatePromotionDiscountVnd = (
  subtotalVnd: number,
  coupon: Coupon,
): number =>
  coupon === "SAVE10" && subtotalVnd >= 200_000
    ? Math.floor(subtotalVnd / 10)
    : 0;

const calculateShippingFeeVnd = (
  payableVnd: number,
): number =>
  payableVnd >= 500_000 ? 0 : 30_000;
```

Mỗi hàm mang một **chính sách có thể giải thích**:

- `calculateSubtotalVnd` hiện thực định nghĩa tiền hàng, không quyết định giảm giá.
- `calculatePromotionDiscountVnd` sở hữu quy tắc đủ điều kiện và tỷ lệ của mã khuyến mãi.
- `calculateShippingFeeVnd` sở hữu quy tắc vận chuyển và nhận **số tiền sau giảm**, nên điều kiện “miễn phí vận chuyển tính sau khuyến mãi” hiển thị ngay qua hợp đồng.

Hai hàm sau chỉ một vài dòng, nhưng **có lý do tồn tại ngay cả khi ngắn**: chúng đại diện cho hai quyết định nghiệp vụ có thể thay đổi độc lập. Nếu ngày mai chính sách vận chuyển thay đổi, khu vực sửa đổi đã rõ.

### 5.4. Hàm hợp thành báo giá

```ts
const quoteCart = (
  lines: readonly CartLine[],
  coupon: Coupon,
): Result<Quote, QuoteError> => {
  const checked = validateCart(lines);
  if (!checked.ok) return err(checked.error);

  const subtotalVnd = calculateSubtotalVnd(checked.value);
  const discountVnd =
    calculatePromotionDiscountVnd(subtotalVnd, coupon);
  const payableVnd = subtotalVnd - discountVnd;
  const shippingVnd = calculateShippingFeeVnd(payableVnd);

  return ok({
    subtotalVnd,
    discountVnd,
    payableVnd,
    shippingVnd,
    totalVnd: payableVnd + shippingVnd,
  });
};
```

`quoteCart` là một **hàm điều phối ở cấp nghiệp vụ**: nó mô tả **báo giá được cấu thành từ những gì**. Dù phần thân chứa nhiều lời gọi, mục đích của nó vẫn là một khái niệm thống nhất: tạo báo giá hợp lệ. Không cần tách `const payableVnd = subtotalVnd - discountVnd` thành helper mới nếu phép trừ đó đã rõ nghĩa trong ngữ cảnh.

Thử một giỏ hàng:

```ts
const outcome = quoteCart(
  [{ sku: "BOOK", unitPriceVnd: 250_000, quantity: 2 }],
  "SAVE10",
);

console.log(outcome);
```

Kết quả dự kiến:

```json
{
  "ok": true,
  "value": {
    "subtotalVnd": 500000,
    "discountVnd": 50000,
    "payableVnd": 450000,
    "shippingVnd": 30000,
    "totalVnd": 480000
  }
}
```

Đơn có tiền hàng `500.000` đồng nhưng tiền hàng **sau giảm** còn `450.000` đồng, nên vẫn trả `30.000` đồng phí vận chuyển. Đây là một tình huống cho thấy tại sao **ngữ nghĩa đầu vào của hàm vận chuyển** quan trọng hơn số dòng mã.

Lưu ý: ví dụ dùng số tiền và quy tắc đơn giản để tập trung vào ranh giới hàm. Nếu hệ thống xử lý số lượng cực lớn, thuế phức tạp, ngoại tệ, nhiều lần làm tròn hoặc giá ở nhiều thời điểm khác nhau, cần thiết kế một mô hình tiền tệ và chính sách nhất quán hơn.

## 6. Hàm “điều phối” có nhất thiết phải ngắn?

Nhìn vào `quoteCart`, có thể thấy nó chủ yếu gọi các hàm khác. Điều đó không khiến nó trở thành “wrapper thừa”. Giá trị của hàm điều phối là bộc lộ **quy trình nghiệp vụ**:

```text
validateCart
    ↓
calculateSubtotalVnd
    ↓
calculatePromotionDiscountVnd
    ↓
payableVnd
    ↓
calculateShippingFeeVnd
    ↓
Quote
```

Hàm điều phối có thể dài hơn khi chính sách nghiệp vụ thực sự cần nhiều bước hoặc nhiều nhánh. Ta chỉ nên tách khi có một trách nhiệm mới xuất hiện, một bất biến riêng cần bảo vệ, hoặc khi cách tổ chức hiện tại gây khó khăn rõ ràng cho việc đọc và thay đổi.

So sánh ba kiểu tách hàm:

| Kiểu thiết kế | Ví dụ | Đánh giá |
| --- | --- | --- |
| Tách theo giới hạn số dòng | “Đủ 10 dòng thì cắt thành `helper1`” | Không ổn định; ranh giới có thể cắt ngang một quyết định |
| Tách theo từng toán tử | `multiplyPrice`, `addMoney`, `compareThreshold` | Dễ phân mảnh; chỉ hữu ích nếu các phép toán chứa bất biến thực sự |
| Tách theo khái niệm nghiệp vụ | `validateCart`, `calculatePromotionDiscountVnd`, `calculateShippingFeeVnd` | Làm lộ chính sách và lý do thay đổi độc lập |

Đôi khi `calculateSubtotalVnd` có thể chỉ là một biểu thức `reduce` đặt ngay trong `quoteCart`. Quyết định giữ nó riêng nên dựa vào việc **tiền hàng có phải khái niệm được dùng chung, cần kiểm thử hoặc giải thích độc lập hay không**, chứ không phải “một dòng thì phải tách” hoặc “một dòng thì phải gộp”.

## 7. Giữ tác dụng phụ ở ranh giới thích hợp

Việc **tính báo giá** khác với việc **lưu báo giá**. Tách hai khái niệm sẽ giúp phần tính toán vẫn thuần và kiểm thử chỉ bằng đầu vào/đầu ra.

Ví dụ một lớp ứng dụng có adapter lưu trữ:

```ts
interface QuoteRepository {
  save(quote: Quote): Promise<void>;
}

const createAndSaveQuote = async (
  lines: readonly CartLine[],
  coupon: Coupon,
  repository: QuoteRepository,
): Promise<Result<Quote, QuoteError>> => {
  const computed = quoteCart(lines, coupon);
  if (!computed.ok) return computed;

  await repository.save(computed.value);
  return computed;
};
```

Ý nghĩa ranh giới:

- `quoteCart` sở hữu **quy tắc báo giá**; cùng dữ liệu đầu vào sẽ cho cùng kết quả khi các hàm liên quan thuần.
- `createAndSaveQuote` sở hữu **điều phối tác dụng phụ**. Nó chỉ gọi repository khi đã có báo giá hợp lệ.
- `QuoteRepository` là một cổng phụ thuộc; cách thực hiện I/O nằm trong adapter của ứng dụng. Bản thân kiểu giao diện không khiến thao tác lưu trữ trở thành thuần.

Trong mã minh họa, lỗi I/O làm Promise reject và **không** được gán nhầm thành `QuoteError`. Ứng dụng thực tế cần định nghĩa chính sách lỗi hạ tầng riêng hoặc chuyển các ngoại lệ đã biết thành kiểu lỗi thích hợp tại adapter. Nếu một chức năng cần phát sự kiện, gửi email hoặc lưu nhiều nơi, thứ tự hiệu ứng và khả năng phục hồi phải được thiết kế rõ ràng.

Điều này là một ứng dụng của **functional core, imperative shell**: các quyết định nghiệp vụ có thể được xây dựng từ hàm thuần; lớp vỏ điều khiển thời điểm và cách thức tương tác với thế giới bên ngoài.

## 8. Chọn đầu vào, đầu ra để bảo vệ ý nghĩa

Một ranh giới hàm tốt không chỉ có **tên**, mà còn có **hợp đồng** vừa đủ.

### Truyền đúng dữ liệu cần dùng

Hàm `calculateShippingFeeVnd(payableVnd)` cần một số tiền, nên không nhất thiết phải nhận cả đối tượng `Order`, kết nối CSDL, cấu hình toàn hệ thống và request HTTP. Nhận quá nhiều dữ liệu làm tăng phụ thuộc và tạo cơ hội để hàm chạm vào chi tiết không liên quan.

Tuy nhiên, nếu chính sách vận chuyển thật sự phụ thuộc vùng giao hàng, khối lượng và gói thành viên, một đối tượng nghiệp vụ như `ShippingContext` có thể phù hợp hơn danh sách 8 tham số rời rạc. Tránh “primitive obsession” khi các tham số có quan hệ chặt chẽ và có bất biến chung.

### Trả về một khái niệm thay vì những biến rời rạc

`Quote` nhóm những thành phần có ý nghĩa chung của báo giá: tiền hàng, giảm giá, phí vận chuyển và tổng tiền. Kiểu trả về tường minh giúp nơi gọi biết dữ liệu nào đã được tính, tránh phải truyền song song nhiều mảng hoặc tái tính các khoản theo công thức khác.

### Bảo vệ bất biến tại điểm tạo giá trị

Những điều kiện như “số lượng dương”, “tổng tiền không âm” hoặc “không giảm giá vượt tiền hàng” nên được kiểm tra hoặc bảo đảm ở **ranh giới tạo ra** dữ liệu tương ứng. Trong mô hình lớn hơn, có thể tạo kiểu `NonEmptyCart`, `MoneyVnd` hoặc `ValidatedCoupon` qua constructor an toàn. Kiểu đó có ý nghĩa nếu nó giúp nhiều thao tác phía sau không phải kiểm tra lại cùng một bất biến.

Kiểu TypeScript không bảo đảm dữ liệu runtime từ JSON là hợp lệ, và `Readonly` không tự tạo bất biến sâu. Vì vậy, ranh giới parse và validate vẫn cần thiết, đặc biệt khi dữ liệu đến từ I/O hoặc thư viện không kiểm soát được.

### Giữ lỗi theo khái niệm

`EmptyCart`, `InvalidLine` và `AmountOverflow` là những trường hợp từ chối tạo báo giá dự kiến. Việc đưa chúng vào `Result<Quote, QuoteError>` giúp bên gọi phân nhánh minh bạch. Một lỗi truy cập cơ sở dữ liệu không thuộc khái niệm “giỏ hàng không hợp lệ” thì không nên bị đổi thành `InvalidLine` chỉ để mọi hàm có cùng kiểu lỗi.

## 9. Khi thay đổi yêu cầu, ranh giới nào bị ảnh hưởng?

Một cách đánh giá thiết kế là mô phỏng yêu cầu mới và xem thay đổi lan đến đâu.

| Thay đổi nghiệp vụ | Vị trí cần xem xét trước | Lý do |
| --- | --- | --- |
| `SAVE10` chỉ còn áp dụng từ 300.000 đồng | `calculatePromotionDiscountVnd` | Đây là chính sách đủ điều kiện khuyến mãi |
| Miễn phí vận chuyển từ 400.000 đồng sau giảm | `calculateShippingFeeVnd` | Đây là quy tắc vận chuyển |
| Không chấp nhận số lượng vượt một hạn mức | `validateCart` | Đây là bất biến của đầu vào báo giá |
| Cần trả thêm trường tổng số mặt hàng | `Quote` và `quoteCart` | Đây là dữ liệu cấu thành báo giá |
| Chuyển từ CSDL A sang CSDL B | Adapter triển khai `QuoteRepository` | Không làm thay đổi công thức tính tiền |
| Mã khuyến mãi có ngày hết hạn và nhiều đối tượng khách | Hợp đồng và chính sách khuyến mãi | Chính sách cần thêm dữ liệu và có thể cần bước xác thực riêng |

Không phải lúc nào thay đổi cũng giới hạn đúng **một hàm**. Ví dụ ngưỡng miễn phí vận chuyển nếu lấy từ cấu hình theo thị trường sẽ cần thay **hợp đồng truyền chính sách** và cách gọi ở lớp điều phối. Mục tiêu là **vị trí sửa đổi có lý do rõ ràng**, chứ không phải lời hứa rằng một yêu cầu mới chỉ sửa một tệp.

Nếu hai hàm thường xuyên phải sửa cùng nhau do cùng một chính sách và không có lý do độc lập để tái sử dụng, cân nhắc gộp hoặc gom chúng vào một mô-đun nghiệp vụ. Ngược lại, nếu một hàm chứa cả hai quy tắc vốn có người chịu trách nhiệm khác nhau, nên cân nhắc tách.

## 10. Hàm bậc cao và cấu hình chính sách: chỉ trừu tượng hóa khi có nhu cầu

Khi nhiều thị trường dùng **cùng một cách tính phí** nhưng khác ngưỡng và mức phí, ta có thể truyền chính sách như dữ liệu:

```ts
type ShippingPolicy = Readonly<{
  freeFromVnd: number;
  standardFeeVnd: number;
}>;

const makeShippingFeeCalculator = (
  policy: ShippingPolicy,
): ((payableVnd: number) => number) =>
  (payableVnd) =>
    payableVnd >= policy.freeFromVnd
      ? 0
      : policy.standardFeeVnd;

const vnShippingFee = makeShippingFeeCalculator({
  freeFromVnd: 500_000,
  standardFeeVnd: 30_000,
});

console.log(vnShippingFee(450_000)); // 30000
```

Hàm `makeShippingFeeCalculator` là **hàm bậc cao**: nó trả về một hàm mới, đóng trên một `ShippingPolicy` cụ thể. Cách này phù hợp khi việc thay đổi cấu hình là một yêu cầu có thật và các thị trường cùng chia sẻ cấu trúc chính sách.

Tuy nhiên, không nên vội tạo một `RuleEngine<TContext, TDecision, TEffect>` tổng quát chỉ để hỗ trợ duy nhất một chính sách phí vận chuyển. Trừu tượng hóa quá sớm sẽ che khuất từ vựng nghiệp vụ và chuyển độ phức tạp từ dòng mã rõ nghĩa sang các tầng cấu hình khó theo dõi.

Trước khi tạo hàm bậc cao hoặc chiến lược, hãy trả lời: **Những biến thể thực sự nào cần thay đổi? Phần nào giữ nguyên? Người bảo trì sẽ tìm chính sách ở đâu?** Nếu chưa có bằng chứng, một hàm nghiệp vụ trực tiếp thường dễ hiểu hơn.

## 11. Khi nào giữ chung và khi nào tách riêng?

Hãy đánh giá theo bảng sau, thay vì đặt ra giới hạn như “không quá 20 dòng”.

| Giữ chung khi… | Cân nhắc tách khi… |
| --- | --- |
| Các bước chỉ là chi tiết để thực hiện **một quyết định** | Có hai quyết định nghiệp vụ có **lý do thay đổi độc lập** |
| Tách ra sẽ tạo hàm chỉ chuyển tiếp biến mà không thêm ý nghĩa | Một đoạn có **tên nghiệp vụ ổn định** và hợp đồng riêng |
| Người đọc hiểu trọn vẹn logic khi ở cùng một nơi | Một bất biến quan trọng cần được kiểm tra và bảo vệ tập trung |
| Việc chia quá nhỏ buộc phải đi qua nhiều hàm mới thấy toàn bộ quy tắc | Nhiều luồng cần dùng lại đúng cùng một **chính sách**, tránh cài đặt khác nhau |
| Helper tổng quát sẽ thêm nhiều tham số và làm tên hàm mơ hồ | Tác dụng phụ có thể cô lập ở một adapter, để lõi vẫn thuần |

Không có tiêu chí nào tự động quyết định mọi trường hợp. Một đoạn logic được lặp lại hai lần chưa chắc đã nên trích hàm chung nếu hai đoạn đại diện cho **hai khái niệm khác nhau** và có thể sớm thay đổi theo hai hướng khác nhau. Ngược lại, một chính sách chỉ được gọi ở một nơi vẫn có thể đáng đặt tên riêng vì tên đó bảo vệ ý nghĩa và làm rõ phép hợp thành.

## 12. Cách đọc và cải thiện một hàm hiện có

Khi cần chỉnh một hàm đang khó hiểu, dùng trình tự sau:

1. **Tìm đầu vào, đầu ra và tác dụng phụ:** hàm đọc gì, trả gì, sửa gì, gọi dịch vụ nào?
2. **Ghi lại câu chuyện nghiệp vụ:** những quyết định nào được thực hiện? Điều kiện nào làm chúng đúng hoặc sai?
3. **Đánh dấu các bất biến:** những dữ liệu nào phải hợp lệ trước khi dùng; lỗi nào là trường hợp dự kiến?
4. **Đặt tên cho quyết định:** ví dụ “xác thực giỏ”, “tính giảm giá”, “tính phí vận chuyển” thay vì `phase1`, `phase2`.
5. **Chọn hợp đồng tối thiểu:** mỗi hàm cần dữ liệu nào, trả giá trị hoặc lỗi gì, có nên thuần không?
6. **Giữ luồng hợp thành ở mức dễ đọc:** tạo một hàm điều phối thể hiện thứ tự nghiệp vụ và giữ tác dụng phụ ở ranh giới phù hợp.
7. **Xem lại theo thay đổi thực tế:** mô phỏng thay đổi chính sách, kiểm tra nơi phải sửa và những bất biến có thể bị phá vỡ.

Trong thực hành, nên thực hiện thay đổi từng phần, giữ hành vi hiện có bằng những tình huống kiểm tra có ý nghĩa. Mục tiêu không phải gia tăng số lượng hàm, mà làm cho **lý do tồn tại của mỗi hàm** trở nên rõ ràng.

## 13. Những lỗi thiết kế thường gặp

**Chỉ đếm dòng để quyết định tách.** Một công thức nhiều bước có cùng mục tiêu chưa chắc phải chia. Ngược lại, hai chính sách độc lập nằm sát nhau trong năm dòng vẫn có thể cần tên riêng.

**Đặt tên theo kỹ thuật mà giấu nghiệp vụ.** Các tên `processData`, `step2`, `helper` hoặc `execute` không cho thấy hàm bảo vệ điều gì. Ưu tiên động từ và danh từ thuộc lĩnh vực: `validateCart`, `calculateShippingFeeVnd`, `createQuote`.

**Trộn quy tắc với I/O.** Nếu tính giá đồng thời gọi CSDL và in log, kiểm thử chính sách phụ thuộc hạ tầng. Hãy để lõi tính toán dùng dữ liệu đã có; lớp vỏ chịu trách nhiệm gọi và xử lý thất bại của I/O.

**Tách ra quá nhiều wrapper vô nghĩa.** Những hàm chỉ đổi tên một toán tử phổ thông, không chứa hợp đồng hay bất biến, thường tạo thêm bước điều hướng thay vì tăng khả năng hiểu. Chỉ trích helper khi tên của nó bộc lộ ý nghĩa mới hoặc giảm độ phức tạp rõ ràng.

**Tái sử dụng sai chỉ vì các phép toán giống nhau.** Giảm giá và tính thuế cùng nhân với tỷ lệ, nhưng chính sách làm tròn và điều kiện áp dụng có thể khác. Có thể dùng helper toán học bên trong, nhưng giao diện nghiệp vụ nên thể hiện hai quyết định riêng.

**Truyền toàn bộ đối tượng lớn cho mọi hàm.** Hàm phí vận chuyển không nhất thiết cần truy cập hồ sơ khách hàng, kết nối DB hay đối tượng request. Tham số thừa làm tăng phụ thuộc và tạo đường cho hành vi ngoài ý muốn.

**Nhầm kiểu `readonly` với bất biến tuyệt đối.** TypeScript kiểm tra kiểu khi biên dịch, không tự ngăn mã JavaScript khác sửa đối tượng. Với dữ liệu đầu vào bên ngoài, cần kiểm tra runtime và thiết kế quyền sở hữu dữ liệu.

**Đưa ra abstraction trước khi thấy biến thể thật.** Một chính sách duy nhất không cần DSL, plugin system hay rule engine. Để quy tắc nghiệp vụ cụ thể và dễ đọc trước; mở rộng khi có nhu cầu đã quan sát.

## 14. Bài tập vận dụng

**Bài 1 — Tách theo ý nghĩa.** Một hàm `placeOrder` vừa kiểm tra địa chỉ giao hàng, tính tiền hàng, kiểm tra điều kiện sử dụng voucher, gửi yêu cầu thanh toán và lưu đơn. Hãy đề xuất các ranh giới hàm, ghi rõ hàm nào nên thuần, hàm nào là adapter I/O, giá trị nào phải được truyền từ bước trước sang bước sau. Giải thích mỗi ranh giới dựa trên **khái niệm và bất biến**, không dựa trên số dòng.

**Bài 2 — Thay đổi chính sách.** Với ví dụ `quoteCart`, đổi quy tắc miễn phí vận chuyển thành “tiền hàng **trước giảm** từ 500.000 đồng”. Bạn phải sửa nơi nào để hợp đồng nói đúng quy tắc mới? Đề xuất tên tham số mới để không đánh đồng `subtotalVnd` và `payableVnd`. Kiểm tra giỏ hàng `500.000` đồng dùng `SAVE10`: tổng mới phải là `450.000` đồng vì được miễn phí vận chuyển.

**Bài 3 — Cân nhắc tách hay gộp.** Một chương trình có `multiply(x, y)`, `calculateTax(amount, rate)` và `calculateDiscount(amount, rate)`. Có nên chỉ giữ `multiply` rồi xóa hai hàm nghiệp vụ? Hãy lập luận theo quy tắc làm tròn, điều kiện áp dụng, ý nghĩa và lý do thay đổi. Sau đó nêu một tình huống thật sự nên tái sử dụng helper toán học.

**Bài 4 — Thiết kế hợp đồng lỗi.** Giả sử giỏ hàng chứa giá âm, số lượng bằng 0 và một danh sách rỗng. Hãy phân biệt lỗi cấu trúc dữ liệu, lỗi nghiệp vụ dự kiến và lỗi lưu trữ. Đề xuất liệu `validateCart` nên dừng ở lỗi đầu tiên hay tích lũy lỗi theo kiểu `Validation` khi người dùng đang sửa biểu mẫu. Giải thích vì sao quyết định này không bắt `calculateShippingFeeVnd` phải biết đến HTTP.

**Câu hỏi tự kiểm tra:** Một hàm dài 40 dòng chỉ triển khai một thuật toán định giá thống nhất, còn một hàm 6 dòng vừa quyết định miễn phí vận chuyển vừa ghi dữ liệu xuống DB. Hàm nào chắc chắn cần xem lại ranh giới trách nhiệm trước? **Hàm 6 dòng**, vì trộn quyết định nghiệp vụ với tác dụng phụ; độ dài 40 dòng chỉ là tín hiệu để kiểm tra khả năng đọc và bất biến, chưa đủ để kết luận phải tách.

Thiết kế bằng hàm có giá trị khi mã nguồn phản ánh **cách nghiệp vụ được diễn giải**, giúp người đọc tìm đúng chỗ của một quy tắc và hiểu rõ dữ liệu đi qua các bước. Đặt ranh giới theo khái niệm, hợp đồng và lý do thay đổi sẽ tạo ra những hàm có trách nhiệm rõ ràng, hợp thành tự nhiên và dễ kiểm thử. Số dòng vẫn có thể được dùng để phát hiện phần khó đọc, nhưng không thay thế được việc hiểu bản chất của từng quyết định.
