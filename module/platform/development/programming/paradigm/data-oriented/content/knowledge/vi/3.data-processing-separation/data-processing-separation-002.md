# Hàm xử lý nhận dữ liệu tường minh và trả về kết quả tường minh

Trong chương **Tách dữ liệu và xử lý** của **Data-Oriented Programming (DOP)**, một trong những thói quen quan trọng nhất là thiết kế hàm để người đọc có thể trả lời ngay hai câu hỏi: **hàm cần dữ liệu gì để chạy?** và **sau khi chạy, người gọi nhận được kết quả gì?**

Thay vì để logic phụ thuộc vào biến toàn cục, trạng thái ẩn trong đối tượng, thời gian hệ thống hoặc thao tác I/O xen giữa phép tính, ta đưa các đầu vào cần thiết vào tham số và biểu diễn đầu ra bằng giá trị trả về có hợp đồng rõ ràng. Cách làm này giúp **theo dõi luồng dữ liệu, kiểm thử, kiểm soát thay đổi trạng thái và tái sử dụng mã**. Khi xử lý tập dữ liệu lớn, cùng tư duy ấy còn giúp nhận diện phần nào nên được chạy theo lô, trên bộ đệm liên tục, hoặc giao cho một system trong **ECS**. Tuy nhiên, lựa chọn biểu diễn dữ liệu và tối ưu bộ nhớ vẫn phải dựa trên khối lượng công việc thực tế.

## 1. “Tường minh” trong hợp đồng hàm nghĩa là gì?

Một hàm xử lý có đầu vào và đầu ra tường minh thường thể hiện các đặc điểm sau:

- **Đầu vào được khai báo:** tham số cho biết dữ liệu cần đọc, chính sách áp dụng và ngữ cảnh cần thiết. Người gọi không phải biết một biến bí mật ở nơi khác.
- **Đầu ra được mô tả:** kiểu trả về cho biết kết quả, trạng thái không tìm thấy hoặc lỗi dự kiến. Nếu có nhiều kết quả, một cấu trúc có tên trường cụ thể thường dễ hiểu hơn một mảng theo vị trí.
- **Hợp đồng và bất biến rõ ràng:** kiểu dữ liệu, đơn vị đo, điều kiện hợp lệ, trường hợp biên và cách xử lý lỗi có thể được kiểm tra.
- **Tác động phụ được xác định:** nếu hàm phải ghi dữ liệu, phát sự kiện hoặc thay đổi bộ đệm, tài liệu và API cho biết rõ hành vi đó.
- **Quyền sở hữu dữ liệu dễ theo dõi:** biết tham số nào chỉ được đọc, dữ liệu nào được tạo mới và phần nào có thể bị sửa tại chỗ.

Đây là một **định hướng thiết kế**, không phải luật “mọi hàm phải thuần” hoặc “mọi hàm phải trả về một object”. Các hàm điều phối I/O vẫn cần thiết; mục tiêu là đặt chúng ở ranh giới dễ nhận biết.

### Minh họa luồng dữ liệu

```mermaid
flowchart LR
    A["Dữ liệu đầu vào có hợp đồng"] --> B["Kiểm tra / chuẩn hóa"]
    P["Chính sách, ngữ cảnh được truyền vào"] --> C["Hàm xử lý"]
    B --> C
    C --> D["Kết quả tường minh"]
    D --> E["Lưu trữ / HTTP / giao diện<br/>ở ranh giới tác động phụ"]
```

Luồng trên phù hợp với DOP vì dữ liệu có thể được biểu diễn bằng record, collection hoặc kiểu miền nghiệp vụ; mã xử lý nằm trong hàm riêng. Hợp đồng dữ liệu giúp người gọi biết **đầu vào nào là hợp lệ** và **đầu ra nào có thể xuất hiện**.

## 2. Nhận diện các phụ thuộc và kết quả bị ẩn

Hãy xét hai cách mô tả hàm:

```ts
// Thiết kế khó suy luận: phụ thuộc và kết quả nằm ngoài tham số/trả về.
let currentTaxRate = 0.08;
let latestTotal = 0;

function calculateTotalHidden(subtotal: number): void {
  latestTotal = Math.round(subtotal * (1 + currentTaxRate));
}

calculateTotalHidden(100_000);
console.log(latestTotal); // 108_000, nếu currentTaxRate vẫn là 0.08
```

Ở đây, tên hàm nghe như thực hiện tính toán, nhưng hợp đồng không thể hiện:

1. Hàm **đọc** biến ``currentTaxRate`` có thể thay đổi từ nơi khác.
2. Hàm **ghi** biến ``latestTotal`` dùng chung.
3. Kiểu trả về ``void`` không nói cho người gọi biết kết quả tính toán.
4. Hai lời gọi với cùng ``subtotal`` có thể tạo giá trị khác nếu thuế thay đổi; các lời gọi đồng thời cũng có thể can thiệp trạng thái chung.

Biến đổi đầu tiên là đưa phụ thuộc và kết quả ra giao diện hàm:

```ts
function calculateTotal(
  subtotalCents: number,
  taxRate: number
): number {
  return Math.round(subtotalCents * (1 + taxRate));
}

const totalCents = calculateTotal(100_000, 0.08); // 108_000
```

Hàm thứ hai không đọc hay ghi biến toàn cục; chính sách thuế được đưa vào tham số, kết quả trả về trực tiếp. Ví dụ đơn giản này **chưa có kiểm tra dữ liệu và quy tắc làm tròn đầy đủ**; phần tiếp theo sẽ xây dựng hợp đồng phù hợp hơn cho một bài toán thực tế.

### Những dạng phụ thuộc ẩn thường gặp

| Phụ thuộc hoặc kết quả ẩn | Biểu hiện trong mã | Hướng xử lý |
|---|---|---|
| Cấu hình toàn cục | Hàm đọc biến cấu hình có thể thay đổi | Truyền chính sách/snapshot cấu hình vào hàm |
| Thời gian hiện tại | Gọi ``Date.now()`` trong phép tính nghiệp vụ | Truyền ``nowMs`` hoặc thời điểm đã lấy từ bên ngoài |
| Sinh số ngẫu nhiên | Gọi ``Math.random()`` giữa quy tắc xử lý | Truyền giá trị ngẫu nhiên hoặc bộ sinh có hợp đồng rõ |
| Trạng thái trong đối tượng | Hàm đọc/ghi trường biến đổi không có trong chữ ký | Truyền dữ liệu trạng thái vào và trả trạng thái/kết quả mới |
| I/O | Hàm tự gọi database, HTTP, email, file | Tách việc truy xuất/lưu trữ khỏi phép tính chính |
| Logging/metrics | Phép tính tự ghi log nhiều nơi | Đưa logging ra bộ điều phối hoặc khai báo phụ thuộc rõ |
| Sửa dữ liệu đầu vào | Gọi ``sort()``, ``push()`` trên mảng người gọi cung cấp | Trả bản sao hoặc nêu hợp đồng mutate rõ ràng |
| Lỗi dự kiến bị che giấu | Trả ``undefined`` hoặc ném ngoại lệ không có quy ước | Dùng union kiểu kết quả hoặc quy tắc lỗi nhất quán |

Phụ thuộc tường minh **không đồng nghĩa** mọi hàm nhận thật nhiều tham số rời rạc. Khi các giá trị tạo thành cùng một khái niệm, hãy đóng gói thành bản ghi có tên trường rõ.

## 3. Định nghĩa dữ liệu đầu vào và đầu ra có ý nghĩa

Với ví dụ tính tiền đơn hàng, cần phân biệt ít nhất ba nhóm dữ liệu:

1. **Dữ liệu đơn hàng:** danh sách mặt hàng, số lượng, đơn giá.
2. **Chính sách tính toán:** giảm giá, thuế, phí vận chuyển.
3. **Kết quả:** tiền hàng, số tiền giảm, thuế, phí vận chuyển, tổng cuối cùng.

Để minh họa nguyên tắc **không mập mờ về đơn vị**, sử dụng số nguyên đơn vị tiền nhỏ nhất (``cents``) và mức phần trăm theo **basis points** (bps), trong đó 10.000 bps tương ứng 100%. Ví dụ giảm giá 10% là 1.000 bps.

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;        // số nguyên dương
  unitPriceCents: number;  // số nguyên không âm
}>;

type PricingPolicy = Readonly<{
  discountBps: number;      // 0..10_000
  taxBps: number;           // 0..10_000 trong ví dụ minh họa
  shippingCents: number;   // số nguyên không âm
}>;

type Quote = Readonly<{
  subtotalCents: number;
  discountCents: number;
  taxableCents: number;
  taxCents: number;
  shippingCents: number;
  totalCents: number;
}>;

type PricingErrorCode =
  | "EMPTY_ORDER"
  | "INVALID_LINE"
  | "INVALID_POLICY"
  | "AMOUNT_OVERFLOW";

type PricingResult =
  | Readonly<{ ok: true; value: Quote }>
  | Readonly<{ ok: false; code: PricingErrorCode; message: string }>;
```

Ở cấp API, cấu trúc này cho thấy:

- Mọi khoản tiền có **đơn vị rõ ràng**, hạn chế trộn tiền và tỷ lệ.
- Các giá trị điều khiển phép tính đều nằm trong ``PricingPolicy``.
- Kết quả thành công có **tên trường cụ thể** và không đòi hỏi người gọi đọc biến toàn cục.
- Lỗi được biểu diễn thành **một nhánh có kiểu**; người gọi phải xét ``ok`` trước khi truy cập ``value``.

**Lưu ý:** ``Readonly`` của TypeScript chỉ bảo vệ ở cấp kiểm tra kiểu và không tự tạo bất biến sâu cho mọi cấu trúc lồng nhau. Phần thực thi vẫn phải kiểm tra dữ liệu ở ranh giới nếu đầu vào đến từ mạng, file hoặc mã không đáng tin cậy.

## 4. Ví dụ hoàn chỉnh: tính báo giá từ đầu vào tường minh

Hàm dưới đây nhận **các dòng đơn hàng** và **chính sách**. Nó kiểm tra lỗi dự kiến, tính kết quả, rồi trả ``PricingResult``. Quy tắc nghiệp vụ minh họa: tính tiền hàng, trừ giảm giá có làm tròn về cents, tính thuế trên phần sau giảm giá, cuối cùng cộng phí vận chuyển **không chịu thuế**.

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type PricingPolicy = Readonly<{
  discountBps: number;
  taxBps: number;
  shippingCents: number;
}>;

type Quote = Readonly<{
  subtotalCents: number;
  discountCents: number;
  taxableCents: number;
  taxCents: number;
  shippingCents: number;
  totalCents: number;
}>;

type PricingErrorCode =
  | "EMPTY_ORDER"
  | "INVALID_LINE"
  | "INVALID_POLICY"
  | "AMOUNT_OVERFLOW";

type PricingResult =
  | Readonly<{ ok: true; value: Quote }>
  | Readonly<{ ok: false; code: PricingErrorCode; message: string }>;

function calculateQuote(
  lines: ReadonlyArray<OrderLine>,
  policy: PricingPolicy
): PricingResult {
  if (lines.length === 0) {
    return { ok: false, code: "EMPTY_ORDER",
      message: "Đơn hàng không có sản phẩm" };
  }

  if (
    !Number.isInteger(policy.discountBps) ||
    policy.discountBps < 0 || policy.discountBps > 10_000 ||
    !Number.isInteger(policy.taxBps) ||
    policy.taxBps < 0 || policy.taxBps > 10_000 ||
    !Number.isSafeInteger(policy.shippingCents) ||
    policy.shippingCents < 0
  ) {
    return { ok: false, code: "INVALID_POLICY",
      message: "Chính sách tính tiền không hợp lệ" };
  }

  let subtotalCents = 0;
  for (const line of lines) {
    if (
      line.sku.trim().length === 0 ||
      !Number.isSafeInteger(line.quantity) || line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceCents) ||
      line.unitPriceCents < 0
    ) {
      return { ok: false, code: "INVALID_LINE",
        message: "Một dòng đơn hàng không hợp lệ" };
    }

    const lineTotal = line.quantity * line.unitPriceCents;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(subtotalCents + lineTotal)) {
      return { ok: false, code: "AMOUNT_OVERFLOW",
        message: "Tổng tiền vượt giới hạn số nguyên an toàn" };
    }
    subtotalCents += lineTotal;
  }

  const discountCents =
    Math.round(subtotalCents * policy.discountBps / 10_000);
  const taxableCents = subtotalCents - discountCents;
  const taxCents = Math.round(taxableCents * policy.taxBps / 10_000);
  const totalCents = taxableCents + taxCents + policy.shippingCents;

  if (
    !Number.isSafeInteger(discountCents) ||
    !Number.isSafeInteger(taxCents) ||
    !Number.isSafeInteger(totalCents)
  ) {
    return { ok: false, code: "AMOUNT_OVERFLOW",
      message: "Kết quả vượt giới hạn số nguyên an toàn" };
  }

  return {
    ok: true,
    value: {
      subtotalCents,
      discountCents,
      taxableCents,
      taxCents,
      shippingCents: policy.shippingCents,
      totalCents,
    },
  };
}

const lines: OrderLine[] = [
  { sku: "BOOK-A", quantity: 2, unitPriceCents: 120_000 },
  { sku: "BOOK-B", quantity: 1, unitPriceCents: 50_000 },
];

const policy: PricingPolicy = {
  discountBps: 1_000, // 10%
  taxBps: 800,        // 8%
  shippingCents: 15_000,
};

const result = calculateQuote(lines, policy);
if (result.ok) {
  console.log(result.value);
  // subtotalCents: 290000
  // discountCents: 29000
  // taxableCents: 261000
  // taxCents: 20880
  // shippingCents: 15000
  // totalCents: 296880
} else {
  console.error(result.code, result.message);
}
```

Hàm có thể được gọi trong một bài kiểm thử bằng dữ liệu cố định. Hai lời gọi với **cùng giá trị dữ liệu đầu vào** sẽ tạo cùng kết quả, nếu không có nơi khác sửa các đầu vào trong lúc hàm thực thi. Nó không cần biến thuế toàn cục, đồng hồ hệ thống, database hay bộ nhớ dùng chung để đưa ra quyết định.

Mã trên minh họa hợp đồng rõ ràng, **không phải thư viện tính tiền dùng trực tiếp trong sản phẩm**. Với quy mô tiền lớn, phép nhân số thực trung gian có thể chịu giới hạn của IEEE 754 ngay cả khi kết quả sau cùng còn trong miền số nguyên an toàn; chính sách làm tròn pháp lý và thuế thực tế cũng phức tạp hơn. Trong hệ thống tài chính cần xem xét phép toán số nguyên chính xác (chẳng hạn ``bigint`` hoặc thư viện decimal), miền giá trị tối đa và quy tắc làm tròn tại từng bước.

### Vì sao phải tách cả lỗi thành đầu ra có hợp đồng?

Hàm thường gặp các lỗi **dự kiến** do dữ liệu đầu vào: đơn hàng rỗng, số lượng âm, chính sách sai, giá trị vượt giới hạn. Một dạng kết quả phân biệt bằng trường ``ok`` cho phép người gọi xử lý lỗi như dữ liệu:

```ts
const invalid = calculateQuote([], policy);

if (!invalid.ok) {
  // Có thể ánh xạ code thành mã phản hồi API hoặc thông báo giao diện.
  console.log(invalid.code); // "EMPTY_ORDER"
}
```

Điều này **không có nghĩa cấm ngoại lệ**. Lỗi bất ngờ về lập trình, tài nguyên hoặc hạ tầng có thể được xử lý bằng cơ chế ngoại lệ/giám sát phù hợp. Hãy xác định nhất quán loại lỗi nào thuộc hợp đồng kết quả, loại nào thuộc lỗi vận hành.

## 5. Tách phép tính khỏi phần giao tiếp với thế giới bên ngoài

Phép tính và I/O có trách nhiệm khác nhau. Một hệ thống đặt hàng thực tế phải nhận HTTP, xác thực, đọc bảng giá, tính báo giá, lưu trạng thái và gửi phản hồi. **Không cần nhồi tất cả vào hàm tính báo giá**.

Có thể chia thành:

| Lớp xử lý | Vai trò | Ví dụ |
|---|---|---|
| **Tiếp nhận** | Giải mã, xác thực người gọi, chuẩn hóa dữ liệu ngoài | Nhận JSON, kiểm tra trường bắt buộc |
| **Logic biến đổi** | Nhận dữ liệu tường minh, áp dụng quy tắc nghiệp vụ, tạo kết quả | ``calculateQuote(lines, policy)`` |
| **Điều phối** | Gọi các thành phần đúng thứ tự; quyết định ghi hay trả lỗi | Lấy chính sách, tính báo giá, gọi lưu trữ |
| **Tác động phụ** | Làm việc với database, mạng, log, email, file | Ghi báo giá, phát sự kiện, trả HTTP |

```mermaid
flowchart TD
    A["HTTP / Queue / CLI"] --> B["Parse và validate"]
    B --> C["Đọc dữ liệu/chính sách cần thiết<br/>I/O"]
    C --> D["calculateQuote<br/>Logic theo dữ liệu"]
    D --> E{"Kết quả hợp lệ?"}
    E -->|"Không"| F["Ánh xạ lỗi và trả phản hồi"]
    E -->|"Có"| G["Lưu và phát kết quả<br/>I/O"]
```

Ví dụ cách điều phối một hàm tính thuần với thao tác lưu bên ngoài:

```ts
type QuoteStore = {
  save(quote: Quote): Promise<void>;
};

async function createAndSaveQuote(
  lines: ReadonlyArray<OrderLine>,
  policy: PricingPolicy,
  store: QuoteStore
): Promise<PricingResult> {
  const result = calculateQuote(lines, policy);
  if (!result.ok) return result;

  await store.save(result.value); // Tác động phụ hiển thị trong code điều phối.
  return result;
}
```

Ví dụ này giả định ``QuoteStore`` và các kiểu đã được định nghĩa ở phần trước. Hàm điều phối **không còn thuần** vì có ghi dữ liệu, nhưng thao tác ghi là **tường minh trong API thông qua dependency** và được đặt sau khi phép tính hợp lệ. Lỗi I/O từ ``save`` có thể khiến Promise bị từ chối; sản phẩm thực tế cần hợp đồng bổ sung cho lỗi lưu trữ, idempotency và trạng thái giao dịch.

**Một nhầm lẫn thường gặp:** “truyền database vào tham số” không làm hàm trở thành hàm thuần. Nó chỉ làm **phụ thuộc hiển lộ**. Muốn phép tính dễ suy luận, hãy đưa dữ liệu đã đọc vào hàm tính; để database ở lớp điều phối.

## 6. Thời gian, ngẫu nhiên và cấu hình cũng là dữ liệu đầu vào

Nhiều phép tính trông có đủ tham số nhưng vẫn đọc phụ thuộc ngoài chữ ký:

```ts
// Kết quả thay đổi theo đồng hồ hệ thống; phụ thuộc bị ẩn.
function isExpiredHidden(expireAtMs: number): boolean {
  return Date.now() >= expireAtMs;
}

// Thời điểm so sánh được truyền vào, dễ kiểm thử lại tình huống cũ.
function isExpired(expireAtMs: number, nowMs: number): boolean {
  return nowMs >= expireAtMs;
}

console.log(isExpired(2_000, 1_999)); // false
console.log(isExpired(2_000, 2_000)); // true
```

Nếu quy tắc phụ thuộc ngày nghỉ, múi giờ, phiên bản chính sách hoặc lựa chọn ngẫu nhiên, hãy truyền **giá trị hoặc chính sách cần thiết** vào hàm. Chẳng hạn, bộ điều phối lấy thời gian từ clock một lần rồi truyền xuống các bước, giúp mọi bước đánh giá theo **cùng một mốc**.

Với dữ liệu ngẫu nhiên, tùy mục tiêu có thể truyền sẵn các giá trị được sinh, hoặc truyền một bộ sinh có trạng thái. Cách thứ hai làm dependency hiển lộ nhưng **chưa tạo tính thuần**; muốn khả năng phát lại kết quả, cần quản lý seed/trạng thái sinh và thứ tự gọi.

## 7. Không tự ý sửa đầu vào: phân biệt “đọc” và “ghi”

Một hàm dễ hiểu cần làm rõ quyền ghi lên dữ liệu. Ví dụ:

```ts
// Có tác động phụ: sort() thay đổi chính mảng người gọi truyền vào.
function sortScoresInPlace(scores: number[]): void {
  scores.sort((a, b) => a - b);
}

// Trả kết quả mới: không sửa mảng gốc.
function sortedScores(scores: ReadonlyArray<number>): number[] {
  return [...scores].sort((a, b) => a - b);
}

const original = [9, 3, 5];
const ordered = sortedScores(original); // [3, 5, 9]
console.log(original);                  // [9, 3, 5]
```

Ở phiên bản tạo mới, người gọi biết kết quả nằm trong ``ordered`` và đầu vào không bị sửa. Cách này có thể tốn thêm sao chép và cấp phát. Khi xử lý dữ liệu lớn, thay đổi tại chỗ vẫn có thể hợp lý nếu hàm **công bố rõ quyền sở hữu và tác động phụ**, ví dụ qua tên ``sortScoresInPlace`` hoặc kiểu output buffer riêng.

Lưu ý rằng ``ReadonlyArray<T>`` trong TypeScript hạn chế thao tác ghi qua **kiểu khai báo**, không bảo vệ tuyệt đối khi chạy. Nếu ``T`` là object có trường biến đổi, ``ReadonlyArray<T>`` cũng không tự khóa các object bên trong.

### Đầu vào không bị sửa và hàm thuần: liên quan nhưng không đồng nhất

- **Không sửa đầu vào** là một tính chất cụ thể.
- **Hàm thuần** còn đòi hỏi kết quả và hành vi có thể suy ra từ đầu vào, không có các tác động phụ quan sát được. Hàm không sửa mảng nhưng tự đọc đồng hồ hoặc gọi API vẫn không thuần.
- **Dependency tường minh** giúp quản lý side effect nhưng không tự bảo đảm không có side effect.
- **Kết quả tường minh** không nhất thiết phải cấp phát đối tượng mới; có thể là một kiểu số, chuỗi, union, record hoặc bộ đệm đầu ra được khai báo rõ.

## 8. Kết hợp với xử lý theo lô, SoA, ECS và SIMD

DOP hướng tới **dữ liệu rõ nghĩa và phép biến đổi tường minh**; DOD xem thêm **dữ liệu nằm ở đâu và được CPU truy cập như thế nào**. Trong tác vụ cập nhật hàng trăm nghìn thực thể, ta vẫn có thể giữ ranh giới xử lý rõ ngay cả khi dùng bộ đệm hiệu năng cao.

Giả sử chuyển động chỉ cần tọa độ và vận tốc. Một hợp đồng dữ liệu theo cột:

```ts
type MotionInput = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

type PositionOutput = Readonly<{
  x: Float32Array;
  y: Float32Array;
}>;

function advanceBatch(
  input: MotionInput,
  deltaSeconds: number
): PositionOutput {
  const { x, y, vx, vy } = input;
  const count = x.length;
  if (
    y.length !== count || vx.length !== count || vy.length !== count ||
    !Number.isFinite(deltaSeconds) || deltaSeconds < 0
  ) {
    throw new Error("Kích thước hoặc bước thời gian không hợp lệ");
  }

  const nextX = new Float32Array(count);
  const nextY = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    nextX[i] = x[i] + vx[i] * deltaSeconds;
    nextY[i] = y[i] + vy[i] * deltaSeconds;
  }
  return { x: nextX, y: nextY };
}

const positions = advanceBatch({
  x: Float32Array.from([10, 20]),
  y: Float32Array.from([5, 8]),
  vx: Float32Array.from([2, -1]),
  vy: Float32Array.from([0, 3]),
}, 0.5);

console.log([...positions.x]); // [11, 19.5]
console.log([...positions.y]); // [5, 9.5]
```

Hàm có hợp đồng **đầu vào là các mảng thành phần**, đầu ra là tọa độ mới. Nó không sửa dữ liệu đầu vào, và việc xử lý theo chỉ số biểu thị các phần tử tương ứng của cùng thực thể. Dạng **SoA** có thể tăng tính cục bộ khi quét cùng trường qua số lượng lớn thực thể, trong khi cách viết theo lô giúp giảm chi phí gọi hàm lặp lại. Tuy nhiên, mỗi lần gọi vẫn **cấp phát hai mảng kết quả**, có thể tốn chi phí nếu thực hiện ở mọi frame. Ngoài ra, các typed array vẫn là vùng nhớ có thể thay đổi từ bên ngoài, nên quyền sở hữu/khả năng truy cập đồng thời phải được kiểm soát.

### Khi cần cập nhật trên bộ đệm tái sử dụng

Nếu profile cho thấy cấp phát đầu ra là chi phí lớn, có thể cung cấp **output buffer** tường minh do bên gọi sở hữu:

```ts
function advanceInto(
  input: MotionInput,
  deltaSeconds: number,
  output: PositionOutput
): PositionOutput {
  const count = input.x.length;
  if (
    input.y.length !== count ||
    input.vx.length !== count ||
    input.vy.length !== count ||
    output.x.length !== count ||
    output.y.length !== count ||
    !Number.isFinite(deltaSeconds) ||
    deltaSeconds < 0
  ) {
    throw new Error("Dữ liệu chuyển động không hợp lệ");
  }

  // Hợp đồng: output không được chồng lấn vùng nhớ với input.
  // Người gọi phải đảm bảo ràng buộc này.
  for (let i = 0; i < count; i++) {
    output.x[i] = input.x[i] + input.vx[i] * deltaSeconds;
    output.y[i] = input.y[i] + input.vy[i] * deltaSeconds;
  }
  return output;
}
```

``advanceInto`` **có tác động phụ có chủ đích**: ghi vào ``output.x`` và ``output.y``. Tính tường minh nằm ở **chữ ký hàm và hợp đồng quyền sở hữu**, không phải ở việc tự nhận đây là hàm thuần. Nếu các typed array là các view của cùng một ``ArrayBuffer`` hoặc được nhiều tác vụ sửa đồng thời, cần quy tắc kiểm tra/chia vùng riêng; ví dụ chỉ ghi điều kiện hợp đồng mà chưa tự xác minh chống chồng lấn.

Trong **ECS**, system có thể nhận các component ``Position``, ``Velocity`` (và trạng thái bước thời gian) làm đầu vào, rồi ghi bộ đệm position theo quy tắc sở hữu. **Batching** và **SIMD** có thể được xem xét khi mẫu truy cập và phép toán phù hợp; typed array/SoA **không tự động chứng minh mã JavaScript dùng SIMD**. Nên benchmark với dữ liệu thật, cân nhắc độ chính xác số học, bộ nhớ và chi phí tổ chức lại dữ liệu.

## 9. Thiết kế API hàm để dễ đọc, dễ nối thành luồng xử lý

Một số quyết định thường hữu ích:

| Quyết định | Gợi ý | Lý do |
|---|---|---|
| Nhiều tham số cùng ngữ nghĩa | Dùng kiểu record có tên trường | Khó truyền nhầm đơn vị hoặc sai thứ tự tham số |
| Đầu ra nhiều trường | Trả record cụ thể | Người gọi lấy đúng trường cần dùng |
| Kết quả có thể vắng mặt | Chọn union, ``null`` hoặc ``Option`` theo quy ước | Tránh trạng thái thiếu mập mờ |
| Lỗi dữ liệu dự kiến | Trả ``Result`` có phân biệt thành công/lỗi | Dễ ánh xạ lỗi và viết test |
| Đọc dữ liệu ngoài | Tách ở lớp I/O, truyền dữ liệu đã kiểm tra cho logic | Dễ thay nguồn dữ liệu và kiểm thử |
| Cập nhật tại chỗ | Đặt tên rõ, nêu vùng có thể ghi và quyền sở hữu | Tránh mutation bất ngờ |
| Hàm xử lý quá nhiều việc | Chia thành các bước chuẩn hóa, tính toán và điều phối | Mỗi bước có hợp đồng nhỏ, dễ thay đổi |

Ví dụ ba hàm nhỏ có thể nối lại thành pipeline:

```ts
type Measurement = Readonly<{ value: number; valid: boolean }>;
type Summary = Readonly<{ count: number; mean: number | null }>;

function selectValid(
  samples: ReadonlyArray<Measurement>
): Measurement[] {
  return samples.filter((sample) =>
    sample.valid && Number.isFinite(sample.value)
  );
}

function summarize(samples: ReadonlyArray<Measurement>): Summary {
  const sum = samples.reduce((total, sample) => total + sample.value, 0);
  return {
    count: samples.length,
    mean: samples.length === 0 ? null : sum / samples.length,
  };
}

function summarizeValid(
  samples: ReadonlyArray<Measurement>
): Summary {
  return summarize(selectValid(samples));
}

const summary = summarizeValid([
  { value: 10, valid: true },
  { value: 100, valid: false },
  { value: 20, valid: true },
]);
console.log(summary); // { count: 2, mean: 15 }
```

Luồng này dễ diễn giải: ``selectValid`` nhận danh sách và trả danh sách được lọc; ``summarize`` nhận danh sách và trả kết quả tổng hợp; ``summarizeValid`` điều phối hai phép biến đổi. **Điều kiện tiền đề của ``summarize``** là danh sách đầu vào đã chứa các giá trị cần thống kê; trong ví dụ, bước trước chịu trách nhiệm lọc dữ liệu sai. Nếu xử lý hàng triệu phần tử, có thể kết hợp lọc và cộng dồn trong **một vòng lặp** để tránh cấp phát mảng tạm. Hợp đồng đầu vào/đầu ra vẫn giữ được, dù cách thực thi thay đổi.

## 10. Kiểm thử theo hợp đồng: cùng đầu vào, đầu ra có thể kiểm chứng

Với hàm tính toán có đầu vào tường minh, test không cần khởi tạo database, gắn mock phức tạp hay chỉnh biến toàn cục:

```ts
// Các định nghĩa calculateQuote, lines, policy thuộc ví dụ ở mục 4.
const validResult = calculateQuote(lines, policy);
if (!validResult.ok || validResult.value.totalCents !== 296_880) {
  throw new Error("Giá trị báo giá không đúng");
}

const emptyResult = calculateQuote([], policy);
if (emptyResult.ok || emptyResult.code !== "EMPTY_ORDER") {
  throw new Error("Đơn rỗng phải trả lỗi đã định nghĩa");
}
```

Những nhóm trường hợp cần kiểm tra thường gồm:

1. **Hợp lệ điển hình:** kết quả đúng với chính sách cụ thể.
2. **Ranh giới:** danh sách rỗng, số lượng bằng 0, mức giảm 0% và 100%, khoảng thời gian sát ranh giới.
3. **Dữ liệu không hợp lệ:** ``NaN``, ``Infinity``, giá trị âm, sai đơn vị, thiếu trường sau bước parse.
4. **Quy tắc làm tròn và độ chính xác:** trường hợp ra phần lẻ cents, giới hạn biểu diễn số.
5. **Tính không thay đổi đầu vào:** kiểm tra dữ liệu gốc sau lời gọi nếu hợp đồng cam kết không mutate.
6. **Tác động phụ ở ranh giới:** test hàm điều phối với bộ lưu trữ giả, xác minh chỉ lưu khi tính hợp lệ; xử lý riêng lỗi I/O.

Hàm thuần giúp có thể kiểm thử theo đầu vào–đầu ra, nhưng **không bảo đảm mã đúng**. Hợp đồng vẫn cần rõ, test phải đại diện cho quy tắc thực tế và không chỉ lặp lại cách triển khai.

## 11. Những sai lầm nên tránh

**“Đưa mọi thứ vào một tham số ``context`` là tường minh.”** Chưa chắc. Một đối tượng chứa hàng chục dịch vụ và trạng thái mutable có thể che giấu phụ thuộc thực sự. Ưu tiên dữ liệu/khả năng đúng nhu cầu của hàm.

**“Hàm trả dữ liệu thì tự động thuần.”** Không đúng. Hàm vừa trả object vừa ghi database hoặc sửa biến toàn cục vẫn có tác động phụ. Đầu ra tường minh và tính thuần là hai thuộc tính khác nhau.

**“Không thể áp dụng DOP khi cần hiệu năng.”** Không đúng. Có thể biểu diễn hợp đồng ở ranh giới, tách logic xử lý, rồi dùng bộ đệm có quyền sở hữu rõ và các hàm biến đổi theo lô ở đoạn nóng. Đo đạc quyết định chỗ nào cần đánh đổi sao chép lấy tốc độ.

**“Càng nhiều hàm nhỏ càng tốt.”** Không hoàn toàn. Tách hàm giúp rõ trách nhiệm, nhưng quá nhiều lớp bọc không tạo giá trị có thể làm luồng xử lý khó theo dõi, tăng chi phí tạo dữ liệu trung gian. Phân tách theo **hợp đồng và mục đích**, không theo một số dòng cố định.

**“Kiểu tĩnh đã bảo đảm dữ liệu hợp lệ.”** Không đúng với dữ liệu ngoài chương trình và nhiều giới hạn runtime. Hãy kiểm tra schema, bất biến, phạm vi giá trị và dữ liệu đến từ I/O trước khi đưa vào hàm nghiệp vụ.

**“Mọi lỗi đều phải là Result.”** Không phải yêu cầu tuyệt đối. Cần phân biệt lỗi dữ liệu dự kiến với lỗi lập trình hoặc hạ tầng, chọn quy ước nhất quán để người gọi biết cách xử lý.

## 12. Bài tập ứng dụng

### Tình huống A — Quy tắc hết hạn

Hàm kiểm tra mã giảm giá hiện gọi ``Date.now()`` và đọc biến ``currentCampaign``. Hãy đề xuất chữ ký hàm dễ kiểm thử.

> **Gợi ý:** Nhận dữ liệu mã, chính sách chiến dịch đã xác thực và mốc ``nowMs`` được truyền từ lớp điều phối; trả kiểu kết quả nêu rõ còn hiệu lực, đã hết hạn hoặc không hợp lệ. Test tại thời điểm sát ranh giới mà không cần can thiệp đồng hồ hệ thống.

### Tình huống B — Xử lý cảm biến

Một hàm nhận 1 triệu số đo nhưng vừa lọc, tính trung bình, ghi log và gửi email cảnh báo. Mục nào nên tách ra?

> **Gợi ý:** Tách kiểm tra/chuẩn hóa dữ liệu, phép tổng hợp và quyết định cảnh báo thành logic xử lý dữ liệu. Đưa logging và gửi email ra lớp điều phối. Nếu ``filter().map().reduce()`` tạo quá nhiều mảng tạm, có thể dùng một vòng lặp tổng hợp trên các buffer liên tục mà vẫn trả kết quả tường minh.

### Tình huống C — Cập nhật vị trí trong ECS

Một system đang cập nhật tọa độ tại chỗ để giảm cấp phát. Điều này có trái với “hàm xử lý nhận dữ liệu tường minh và trả kết quả tường minh” không?

> **Gợi ý:** Không nhất thiết. Hãy công bố các component/buffer đầu vào, đầu ra được phép mutate, bước thời gian, quyền sở hữu và yêu cầu đồng bộ. Trạng thái đầu ra có thể được truyền qua output buffer do người gọi quản lý; cần ghi rõ side effect, dù hàm không thuần.

## Kết luận

**Hàm xử lý nhận dữ liệu tường minh và trả về kết quả tường minh** giúp biến luồng xử lý từ phụ thuộc ẩn thành hợp đồng có thể đọc, kiểm thử và kiểm chứng. DOP khuyến khích biểu diễn dữ liệu rõ ràng, tách xử lý khỏi mô hình dữ liệu và hạn chế mutation chia sẻ; còn khi cần tối ưu DOD, cùng nguyên tắc hợp đồng tường minh có thể áp dụng cho **mảng theo cột, xử lý theo lô, ECS và bộ đệm đầu ra có kiểm soát**, với khả năng khai thác locality hoặc SIMD khi công cụ phù hợp. Điểm cốt lõi là **biết chính xác dữ liệu nào đi vào, kết quả nào đi ra và vùng trạng thái nào được phép thay đổi**, sau đó dùng kiểm thử đúng đắn cùng benchmark để lựa chọn cách thực thi.
