# Đầu vào tường minh, giá trị trả về và phụ thuộc từ bên ngoài

Khi nhìn chương trình theo tư duy **Functional Programming**, câu hỏi quan trọng nhất về một hàm là: **“Muốn biết kết quả của hàm này, tôi cần biết những dữ liệu nào?”**. Một hàm dễ suy luận khi những dữ liệu quyết định kết quả được thể hiện qua **đầu vào**, và kết quả tính toán được thể hiện qua **giá trị trả về**. Ngược lại, nếu hàm âm thầm đọc thời gian hệ thống, biến toàn cục, cấu hình đang thay đổi hoặc cơ sở dữ liệu, chỉ nhìn vào danh sách tham số sẽ không đủ để hiểu hành vi của nó.

Bài này thuộc phần *Hàm và biểu thức*, tập trung vào cách nhận diện và thiết kế hợp đồng đầu vào/đầu ra của hàm. Từ đó, ta sẽ kết nối với các nguyên tắc của lập trình hàm như **hàm thuần**, **dữ liệu bất biến**, **hợp thành hàm**, và cách quản lý **tác dụng phụ** khi làm việc với môi trường bên ngoài.

Sau bài học, bạn cần có khả năng:

- Phân biệt tham số tường minh với phụ thuộc ẩn và nhận diện tác động của từng loại.
- Thiết kế hàm để kết quả nghiệp vụ được trả về trực tiếp, thay vì giấu trong trạng thái có thể thay đổi.
- Đưa các giá trị lấy từ đồng hồ, cấu hình, phiên làm việc hay dịch vụ bên ngoài tới ranh giới phù hợp.
- Giải thích vì sao “truyền một dependency vào hàm” **chưa đủ** để khẳng định hàm đó thuần.
- Chọn kiểu trả về thể hiện rõ trường hợp thành công, thiếu dữ liệu và dữ liệu không hợp lệ.

## 1. Nhìn hàm như một hợp đồng giữa đầu vào và đầu ra

Ở mức trừu tượng, một hàm biến đổi một giá trị thuộc miền `A` thành một giá trị thuộc miền `B`:

\[
f : A \rightarrow B
\]

Chẳng hạn, một hàm tính tiền còn phải trả sau giảm giá có thể nhận hai số nguyên biểu diễn đơn vị xu:

~~~ts
function amountAfterDiscount(
  subtotalCents: number,
  discountCents: number
): number {
  return subtotalCents - discountCents;
}

amountAfterDiscount(12_000, 2_500); // 9500
~~~

Hợp đồng của hàm không chỉ gồm kiểu `number → number`. Nó còn bao gồm **ý nghĩa và ràng buộc** của từng giá trị:

- `subtotalCents` là tổng tiền ban đầu tính theo xu, là số nguyên không âm.
- `discountCents` là số tiền giảm, là số nguyên từ `0` đến `subtotalCents`.
- Giá trị trả về cũng tính theo xu và không âm khi đầu vào thỏa các điều kiện trên.

TypeScript kiểm tra được kiểu `number` nhưng không tự kiểm tra những ràng buộc nghiệp vụ ấy. Cần xác thực đầu vào ở một nơi thích hợp nếu dữ liệu đến từ bên ngoài hoặc chưa được đảm bảo hợp lệ.

Một hàm có nhiều tham số cũng có thể được hiểu là nhận một giá trị có cấu trúc. Cách biểu diễn này đặc biệt hữu ích khi mỗi tham số có một ý nghĩa riêng:

~~~ts
type DiscountInput = Readonly<{
  subtotalCents: number;
  discountCents: number;
}>;

function calculateNetCents(input: DiscountInput): number {
  return input.subtotalCents - input.discountCents;
}

calculateNetCents({
  subtotalCents: 12_000,
  discountCents: 2_500,
}); // 9500
~~~

Đối tượng đầu vào làm cho tên các trường xuất hiện ngay tại điểm gọi. Điều này có ích khi một hàm nhận nhiều giá trị cùng kiểu `number`, vì truyền nhầm thứ tự các tham số có thể không gây lỗi biên dịch.

**Điểm cần nhớ:** chữ ký hàm tốt giúp người đọc nhận ra *dữ liệu nào cần có* và *kết quả có nghĩa gì*. Không cần ép mọi hàm chỉ có một tham số; hãy chọn dạng tham số phản ánh đúng hợp đồng.

## 2. Phụ thuộc bên ngoài là gì?

**Phụ thuộc** là bất kỳ thông tin hay khả năng nào mà một hàm cần dùng để tính kết quả hoặc hoàn thành công việc. Phụ thuộc có thể được truyền qua tham số, nhưng cũng có thể bị che giấu trong phần thân hàm hoặc một hàm khác mà nó gọi.

Ví dụ sau không chỉ phụ thuộc vào `subtotalCents`:

~~~ts
let activeTaxRateBps = 800; // 800 điểm cơ bản = 8%

function totalWithCurrentTax(subtotalCents: number): number {
  const taxCents = Math.round(
    (subtotalCents * activeTaxRateBps) / 10_000
  );
  return subtotalCents + taxCents;
}

totalWithCurrentTax(25_000); // 27000 khi activeTaxRateBps = 800

activeTaxRateBps = 1_000;
totalWithCurrentTax(25_000); // 27500 với cùng đối số
~~~

Danh sách tham số chỉ có một giá trị, nhưng kết quả còn phụ thuộc vào biến `activeTaxRateBps`. Hai lần gọi với cùng đối số có thể cho hai kết quả khác nhau. Đó là **phụ thuộc ẩn** vào trạng thái có thể thay đổi.

| Nguồn phụ thuộc | Ví dụ thường gặp | Hậu quả nếu ẩn trong hàm |
| --- | --- | --- |
| Trạng thái dùng chung | Biến toàn cục, trường `this`, cache có thể sửa | Kết quả phụ thuộc những lời gọi trước |
| Thời gian | `Date.now()`, múi giờ mặc định | Kiểm thử phụ thuộc thời điểm chạy |
| Ngẫu nhiên | `Math.random()`, sinh mã giao dịch | Không tái hiện được kết quả chỉ từ đầu vào |
| Cấu hình | Biến môi trường, feature flag, thuế suất | Cùng đối số có thể xử lý theo quy tắc khác |
| Dữ liệu ngoài | HTTP, database, tệp, bộ nhớ dùng chung | Có thể trễ, lỗi, đổi dữ liệu giữa các lần gọi |
| Môi trường chạy | Locale, múi giờ, thư viện hoặc phiên bản runtime | Kết quả hiển thị hoặc cách diễn giải thay đổi |

Một phụ thuộc không tự động là “xấu”. Ứng dụng phải đọc thông tin và tương tác với thế giới thực. Vấn đề thiết kế là **người đọc có thể nhìn thấy phụ thuộc đó ở đâu, kiểm soát nó thế nào và hàm cần bảo đảm điều gì**.

### Phụ thuộc gián tiếp vẫn là phụ thuộc

Giả sử hàm `calculate` chỉ gọi `loadPreferences`, nhưng `loadPreferences` đọc local storage. `calculate` vẫn phụ thuộc vào local storage dù không chứa lời gọi trực tiếp. Khi đánh giá tính thuần hoặc khả năng tái lập của một hàm, phải xem **toàn bộ những hàm được gọi**, không chỉ vài dòng đầu tiên.

Ngược lại, sử dụng biến hằng cục bộ hoặc gọi các hàm thuần khác không làm một hàm trở thành không thuần. Sự khác biệt nằm ở hành vi quan sát được và khả năng thay đổi của thông tin được sử dụng.

## 3. Biến phụ thuộc ẩn thành đầu vào tường minh

Với ví dụ thuế, ta có thể truyền **chính giá trị thuế suất** vào hàm:

~~~ts
type TaxPolicy = Readonly<{
  rateBps: number; // 10000 điểm cơ bản = 100%
}>;

function addTaxCents(
  subtotalCents: number,
  policy: TaxPolicy
): number {
  const taxCents = Math.round(
    (subtotalCents * policy.rateBps) / 10_000
  );
  return subtotalCents + taxCents;
}

const policyAtCheckout: TaxPolicy = { rateBps: 800 };

console.assert(addTaxCents(25_000, policyAtCheckout) === 27_000);
console.assert(addTaxCents(25_000, { rateBps: 1_000 }) === 27_500);
~~~

Khi `subtotalCents` và `policy.rateBps` là các giá trị hợp lệ, ổn định, hàm `addTaxCents` có thể được hiểu và kiểm thử chỉ qua đầu vào. Chính sách làm tròn cũng được thể hiện trong mã bằng `Math.round`. Trong hệ thống thật, chính sách làm tròn, cách áp thuế, số tiền âm, giới hạn số nguyên an toàn và mức thuế hợp lệ phải được xác định theo nghiệp vụ.

Nếu thuế suất đến từ cấu hình dịch vụ, hãy đọc cấu hình **trước khi** gọi hàm tính toán:

~~~ts
// Ranh giới ứng dụng: đọc một phụ thuộc từ môi trường.
const configuredRateBps = Number(process.env.TAX_RATE_BPS);

// Chỉ truyền vào phần logic sau khi đã xác thực giá trị.
if (!Number.isSafeInteger(configuredRateBps) ||
    configuredRateBps < 0) {
  throw new Error("TAX_RATE_BPS không hợp lệ");
}

const finalCents = addTaxCents(25_000, {
  rateBps: configuredRateBps,
});
~~~

Đoạn `process.env` minh họa môi trường Node.js; trên trình duyệt, cấu hình có thể đến từ nguồn khác. Lưu ý: `Number("")` cho kết quả `0`, vì vậy nếu cấu hình bắt buộc phải được khai báo, cần kiểm tra thêm việc giá trị gốc có rỗng hay không. Việc xác thực như thế nên thuộc về bước đọc cấu hình, trước khi tạo `TaxPolicy`.

### “Tường minh” không đồng nghĩa “bất biến”

Một đối tượng truyền qua tham số vẫn có thể bị sửa từ bên ngoài nếu có mã nắm cùng tham chiếu:

~~~ts
const mutablePolicy = { rateBps: 800 };
const readRate = () => mutablePolicy.rateBps;

readRate(); // 800
mutablePolicy.rateBps = 1_000;
readRate(); // 1000
~~~

`Readonly<T>` của TypeScript chủ yếu bảo vệ ở **mức kiểm tra kiểu**, không tự đóng băng dữ liệu tại thời điểm chạy; với đối tượng lồng nhau, nó cũng chỉ áp dụng cho mức thuộc tính được mô tả. Để suy luận đáng tin cậy, cần thống nhất quyền sở hữu dữ liệu hoặc tạo **snapshot ổn định** trước khi tính toán. Với dữ liệu lồng nhau, cần chú ý tới các tham chiếu bên trong.

## 4. Trả kết quả như dữ liệu, không giấu trong trạng thái

Một hàm có thể nhận đầu vào tường minh nhưng vẫn khó hiểu nếu kết quả của nó được thể hiện bằng việc sửa đối tượng dùng chung:

~~~ts
type MutableAccount = {
  balanceCents: number;
};

function applyFeeInPlace(account: MutableAccount, feeCents: number): void {
  account.balanceCents -= feeCents;
}

const account = { balanceCents: 10_000 };
applyFeeInPlace(account, 500);

// Muốn biết kết quả, phải đọc trạng thái mới của account.
console.assert(account.balanceCents === 9_500);
~~~

Chữ ký trả về `void` cho biết hàm không cung cấp giá trị kết quả; hành vi chính của nó là thay đổi trạng thái mà người gọi đang giữ. Ta có thể diễn đạt cùng quy tắc bằng một phép biến đổi:

~~~ts
type Account = Readonly<{
  id: string;
  balanceCents: number;
}>;

function withFeeApplied(account: Account, feeCents: number): Account {
  return {
    ...account,
    balanceCents: account.balanceCents - feeCents,
  };
}

const original: Account = { id: "A1", balanceCents: 10_000 };
const updated = withFeeApplied(original, 500);

console.assert(original.balanceCents === 10_000);
console.assert(updated.balanceCents === 9_500);
~~~

`withFeeApplied` có dạng tư duy `Account × number → Account`: nhận trạng thái cũ và số phí, trả trạng thái mới. Giữ được cả hai giá trị giúp so sánh trước/sau, viết kiểm thử và xây dựng tính năng hoàn tác hoặc lịch sử thay đổi. Điều kiện nghiệp vụ như “không được trừ quá số dư”, “phí không âm” cần được xác thực riêng; ví dụ trên chỉ minh họa cách đưa kết quả vào giá trị trả về.

Không phải mọi thao tác thay đổi nội bộ đều vi phạm tính thuần. Một hàm có thể dùng biến tạm hoặc một mảng chỉ được tạo và sử dụng **trong phạm vi hàm**, miễn là không sửa dữ liệu được chia sẻ và không để lộ tham chiếu mà các lời gọi sau có thể thay đổi kết quả trước. Tính thuần được xét ở **hành vi quan sát được**, không phải chỉ ở việc có hay không từ khóa `let`.

## 5. Phân biệt truyền giá trị với truyền khả năng gây tác dụng phụ

Có hai cách thường gặp để làm một phụ thuộc trở nên tường minh:

1. Truyền **giá trị đã thu thập** như đơn hàng, thời điểm hiện tại, chính sách tính phí.
2. Truyền **khả năng thực hiện công việc** như hàm tải đơn hàng, truy vấn cơ sở dữ liệu, ghi log.

Cách thứ hai thường được gọi là *dependency injection*. Nó giúp nhìn rõ nơi lấy dữ liệu, đổi cách triển khai và dễ mô phỏng tác dụng phụ trong kiểm thử. Nhưng **một hàm gọi dependency có I/O vẫn là hàm có tác dụng phụ**, ngay cả khi dependency đó nằm trong tham số.

Ví dụ sau tách rõ **hàm nghiệp vụ thuần** và **hàm điều phối I/O**:

~~~ts
type Order = Readonly<{
  id: string;
  subtotalCents: number;
}>;

type ShippingPolicy = Readonly<{
  freeFromCents: number;
  standardFeeCents: number;
}>;

type Quote = Readonly<{
  orderId: string;
  shippingCents: number;
  amountDueCents: number;
}>;

// Phần lõi: chỉ biến đổi các giá trị đã được cung cấp.
function quoteOrder(order: Order, policy: ShippingPolicy): Quote {
  const shippingCents =
    order.subtotalCents >= policy.freeFromCents
      ? 0
      : policy.standardFeeCents;

  return {
    orderId: order.id,
    shippingCents,
    amountDueCents: order.subtotalCents + shippingCents,
  };
}

type PricingPorts = Readonly<{
  loadOrder: (id: string) => Promise<Order | null>;
  loadShippingPolicy: () => Promise<ShippingPolicy>;
  saveQuote: (quote: Quote) => Promise<void>;
}>;

// Phần bao ngoài: đọc, ghi và điều phối các tác dụng phụ.
async function createQuote(
  orderId: string,
  ports: PricingPorts
): Promise<Quote | null> {
  const order = await ports.loadOrder(orderId);
  if (order === null) return null;

  const policy = await ports.loadShippingPolicy();
  const quote = quoteOrder(order, policy);
  await ports.saveQuote(quote);
  return quote;
}
~~~

Luồng thực thi của `createQuote` có thể hình dung như sau:

~~~mermaid
flowchart LR
    A["ID đơn hàng"] --> B["loadOrder: I/O"]
    B --> C["loadShippingPolicy: I/O"]
    C --> D["quoteOrder: hàm thuần"]
    D --> E["saveQuote: I/O"]
    D --> F["Trả Quote"]
~~~

Giả sử có đơn hàng `{ id: "O1", subtotalCents: 8_000 }`, ngưỡng miễn phí vận chuyển là `10_000` xu và phí vận chuyển chuẩn là `1_200` xu, phép biến đổi thuần cho kết quả:

~~~ts
const preview = quoteOrder(
  { id: "O1", subtotalCents: 8_000 },
  { freeFromCents: 10_000, standardFeeCents: 1_200 }
);

console.assert(preview.shippingCents === 1_200);
console.assert(preview.amountDueCents === 9_200);
~~~

Không cần cơ sở dữ liệu hoặc mạng để kiểm tra quy tắc này. Trong khi đó, `createQuote` có thể thất bại khi tải hoặc lưu, có thể có độ trễ và phụ thuộc vào trạng thái bên ngoài. Điều đó là bình thường với hàm điều phối.

Trong hệ thống thật, dữ liệu tải về phải được xác thực trước khi truyền vào `quoteOrder`. Nếu chính sách vận chuyển có thể thay đổi giữa lúc đọc và lúc lưu, ứng dụng còn cần quy tắc về **phiên bản chính sách hoặc tính nhất quán giao dịch**; một hàm thuần riêng lẻ không giải quyết được vấn đề đồng thời của cơ sở dữ liệu.

## 6. Thời gian, ngẫu nhiên và ngữ cảnh thực thi

Một số phụ thuộc thường bị bỏ sót vì dễ sử dụng ngay trong phần thân hàm.

### Đồng hồ hệ thống

~~~ts
// Phụ thuộc ẩn: thời gian thực khi gọi.
const isExpiredNow = (expiresAtMs: number): boolean =>
  Date.now() >= expiresAtMs;

// Đầu vào tường minh: thời điểm kiểm tra.
const isExpiredAt = (
  expiresAtMs: number,
  nowMs: number
): boolean => nowMs >= expiresAtMs;

console.assert(isExpiredAt(1_800_000, 1_700_000) === false);
console.assert(isExpiredAt(1_800_000, 1_800_000) === true);
~~~

Ở đây `nowMs` là mốc thời gian được cung cấp từ bên ngoài. Có thể kiểm tra đúng trường hợp ngay trước và đúng thời điểm hết hạn mà không phải chờ đồng hồ thật. Trong hệ thống có múi giờ, nên xác định rõ dữ liệu là **thời điểm tuyệt đối** hay **giờ địa phương**; chỉ truyền một con số không tự giải quyết được sai lệch do quy tắc múi giờ.

### Ngẫu nhiên và sinh định danh

~~~ts
// Lựa chọn dựa vào một giá trị đã được sinh ở ranh giới.
function chooseVariant(bucket: number): "A" | "B" {
  return bucket < 50 ? "A" : "B";
}

// Giả định bucket là số nguyên trong khoảng [0, 99].
const bucket = Math.floor(Math.random() * 100);
const variant = chooseVariant(bucket);
~~~

`chooseVariant` có thể kiểm thử xác định bằng các giá trị `49` và `50`; thao tác `Math.random()` được đặt bên ngoài. Khi cần chạy lại một quy trình ngẫu nhiên phức tạp, có thể dùng bộ sinh giả ngẫu nhiên với *seed* và trạng thái được truyền/trả tường minh. Với định danh yêu cầu tính duy nhất hoặc độ an toàn cao, nguồn sinh phải đáp ứng yêu cầu riêng; không nên thay bằng bộ sinh đơn giản chỉ để có vẻ “thuần”.

### Ngữ cảnh người dùng hoặc locale

Những quy tắc như “người dùng có quyền sửa tài liệu?” hoặc “hiển thị tiền tệ theo định dạng nào?” cũng cần ngữ cảnh. Nếu kết quả phụ thuộc vào vai trò, danh sách quyền, locale hay đơn vị tiền tệ, hãy cân nhắc truyền **đúng phần ngữ cảnh cần thiết** thay vì đọc một đối tượng phiên làm việc toàn cục ngay trong hàm xử lý.

## 7. Đầu ra tường minh còn bao gồm khả năng thiếu dữ liệu và lỗi

Chữ ký `string → number` không diễn đạt trường hợp người dùng nhập một chuỗi không hợp lệ. Với nghiệp vụ, trả một kết quả đặc biệt như `-1` hoặc `NaN` dễ làm lỗi đi xa hơn trong đường ống xử lý. Một cách thiết kế là biểu diễn các trường hợp ngay trong kiểu trả về:

~~~ts
type ParseError = "NOT_A_NONNEGATIVE_INTEGER";

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function parseAmountCents(
  raw: string
): Result<number, ParseError> {
  // Chỉ chấp nhận chữ số thập phân, không nhận chuỗi rỗng.
  if (!/^\d+$/.test(raw)) {
    return { ok: false, error: "NOT_A_NONNEGATIVE_INTEGER" };
  }

  const amountCents = Number(raw);
  if (!Number.isSafeInteger(amountCents)) {
    return { ok: false, error: "NOT_A_NONNEGATIVE_INTEGER" };
  }

  return { ok: true, value: amountCents };
}

const parsed = parseAmountCents("1250");

if (parsed.ok) {
  console.assert(parsed.value === 1250);
} else {
  console.error(parsed.error);
}
~~~

`Result` chứa cả giá trị khi thành công và lý do khi thất bại. `console.error` ở phần sử dụng kết quả là tác dụng phụ; riêng `parseAmountCents` vẫn chỉ biến đổi chuỗi thành một giá trị trả về. Biểu thức chính quy ở đây quy định rõ định dạng đầu vào; hệ thống quốc tế hóa có thể cần quy tắc khác.

Nếu dữ liệu **có thể vắng mặt nhưng không phải lỗi**, có thể dùng `T | null` hoặc một kiểu `Option<T>`. Ví dụ `loadOrder` trả `Promise<Order | null>` để thể hiện trường hợp không tìm thấy đơn hàng. Cần phân biệt “không tồn tại”, “định dạng sai” và “lỗi hệ thống” vì chúng dẫn tới cách xử lý khác nhau.

Việc `throw` ngoại lệ đôi khi vẫn có thể được dự đoán từ đầu vào, nhưng đối với các nhánh thất bại nghiệp vụ **được dự kiến**, kết quả có kiểu thường giúp người gọi thấy rõ nhánh nào cần xử lý. Ngoại lệ có thể phù hợp với lỗi lập trình hoặc điều kiện không thể tiếp tục; đây là lựa chọn thiết kế, không phải quy tắc cấm tuyệt đối.

## 8. Hợp thành hàm chỉ đáng tin khi biết rõ các phụ thuộc

Trong phong cách hàm, ta thường lấy đầu ra của một hàm làm đầu vào của hàm khác:

\[
A \xrightarrow{f} B \xrightarrow{g} C
\]

Ví dụ `parseAmountCents` trả một `Result`. Nếu muốn tiếp tục tính phí, bước sau phải biết cách xử lý trường hợp `ok: false`. Đây là nơi các kiểu `Result`, `Option` cùng thao tác `map`/`flatMap` có thể giúp tổ chức việc hợp thành: chúng cho phép biến đổi giá trị bên trong một ngữ cảnh hoặc nối những bước cũng trả về ngữ cảnh đó. Mục tiêu trước mắt vẫn là **nhìn thấy hợp đồng của từng bước**, không phải áp dụng trừu tượng phức tạp cho mọi lời gọi.

Hàm bậc cao có thể nhận một hàm khác làm đối số. Dù vậy, cần kiểm tra hàm được truyền vào:

~~~ts
const sourceAmounts = [800, 1_200, 2_000];

function atLeast(minCents: number): (amountCents: number) => boolean {
  return (amountCents) => amountCents >= minCents;
}

const filtered = sourceAmounts.filter(atLeast(1_000));
// [1200, 2000]
~~~

`atLeast` tạo ra một *closure* giữ tham số `minCents`. Nó vẫn có thể là thuần vì `minCents` không đổi sau khi hàm được tạo, và lời gọi không tạo tác dụng phụ. **Closure không tự động là một phụ thuộc ẩn có hại**: điều đáng xem xét là nó giữ một giá trị ổn định hay đang đọc một trạng thái có thể thay đổi.

~~~ts
let currentMinimumCents = 1_000;

const meetsCurrentMinimum = (amountCents: number): boolean =>
  amountCents >= currentMinimumCents;

meetsCurrentMinimum(1_500); // true
currentMinimumCents = 2_000;
meetsCurrentMinimum(1_500); // false
~~~

Trong ví dụ sau, kết quả thay đổi vì biến ngoài closure thay đổi. Nếu truyền một predicate như thế vào `filter`, tính toán toàn đường ống cũng chịu ảnh hưởng. Một hàm được viết theo cú pháp hàm bậc cao không mặc nhiên là thuần.

## 9. Lựa chọn mức độ tường minh phù hợp

Đưa phụ thuộc ra ánh sáng có ích, nhưng thiết kế quá mức cũng có chi phí:

| Cách thiết kế | Điểm mạnh | Đánh đổi |
| --- | --- | --- |
| Truyền từng giá trị vào hàm | Hợp đồng rõ; dễ kiểm thử, hợp thành | Nhiều tham số nếu hàm gánh quá nhiều trách nhiệm |
| Nhóm giá trị liên quan trong object có tên | Dễ đọc tại nơi gọi, dễ bổ sung quy tắc | Có thể thành “túi ngữ cảnh” chứa quá nhiều trường không dùng |
| Truyền các hàm I/O qua interface/ports | Thay thế triển khai, kiểm thử điều phối | Hàm gọi I/O vẫn có tác dụng phụ; thêm lớp trừu tượng |
| Đọc global/config ngay trong hàm nghiệp vụ | Ít mã tại nơi gọi | Phụ thuộc khó nhìn thấy, khó tái hiện kết quả |
| Trả dữ liệu mới thay vì sửa input | Dễ so sánh giá trị trước/sau, giảm tương tác ẩn | Có thể tốn bộ nhớ nếu sao chép dữ liệu lớn không cần thiết |

Không cần truyền từng hằng số hiển nhiên như `2` trong phép nhân đôi thành một dependency. Ngược lại, những giá trị có thể thay đổi theo thời điểm, khu vực, chính sách hoặc người dùng thường xứng đáng xuất hiện trong hợp đồng đầu vào.

Trong ứng dụng lớn, một cấu hình đã được xác thực có thể được đóng gói thành object bất biến rồi chia sẻ cho các hàm liên quan. Đừng truyền toàn bộ `AppContext` chứa database, logger, người dùng, cờ tính năng và mọi cấu hình vào một hàm chỉ cần `taxRateBps`; điều đó che bớt hợp đồng nghiệp vụ và tăng liên kết giữa các thành phần.

Tương tự, không nhất thiết tạo một lớp `Service` và interface cho phép cộng hai số. Hãy dùng mức độ trừu tượng **tương xứng với phụ thuộc thật và nhu cầu kiểm thử**, rồi đo hiệu năng nếu các bản sao dữ liệu hoặc chuỗi phép biến đổi trở thành điểm nghẽn.

## 10. Quy trình chuyển một hàm khó suy luận thành hàm rõ hợp đồng

Khi gặp một hàm lớn có đầu vào/đầu ra không rõ, hãy thực hiện theo trình tự:

1. **Liệt kê dữ liệu được đọc:** tham số, biến bên ngoài, trường `this`, đồng hồ, cấu hình, kết quả API và những hàm con có I/O.
2. **Liệt kê hành vi ghi:** sửa tham số, sửa trạng thái dùng chung, lưu dữ liệu, gọi mạng, gửi thông báo hoặc ghi log.
3. **Xác định đầu ra nghiệp vụ:** số tiền, trạng thái mới, quyết định, danh sách lỗi hoặc dữ liệu cần lưu. Biểu diễn đầu ra này bằng kiểu cụ thể.
4. **Chuyển các dữ kiện cần tính sang tham số:** ví dụ `nowMs`, `policy`, `permissions`, `order`; xác thực chúng tại ranh giới tin cậy.
5. **Tách hàm tính toán và hàm điều phối:** lõi nhận/trả giá trị, phần bao ngoài quyết định lúc nào đọc và ghi.
6. **Kiểm thử hành vi với các giá trị cố định:** giá trị thường gặp, biên ngưỡng, dữ liệu thiếu, lỗi và những trường hợp có khả năng sai lệch đơn vị.
7. **Xem lại đánh đổi:** chữ ký có quá dài không, object đầu vào có mang thông tin không cần thiết không, có đang sao chép dữ liệu tốn kém không?

### Bài tự luyện: kiểm tra hạn sử dụng một mã giảm giá

Giả sử có hàm ban đầu như sau:

~~~ts
const CURRENT_REGION = "VN";

function canUseCoupon(coupon: {
  enabled: boolean;
  validRegions: string[];
  expiresAtMs: number;
}): boolean {
  return coupon.enabled &&
    coupon.validRegions.includes(CURRENT_REGION) &&
    Date.now() < coupon.expiresAtMs;
}
~~~

Hãy viết phiên bản mới với tên `canUseCouponAt`, nhận đủ thông tin qua tham số: **coupon**, **region** và **nowMs**, rồi trả về `boolean`. Không chỉnh sửa coupon. Tự kiểm tra ít nhất bốn trường hợp: mã bị tắt, vùng không được hỗ trợ, còn hạn, và đúng thời điểm hết hạn. Với cách so sánh `nowMs < expiresAtMs`, mã sẽ **hết hạn tại chính thời điểm** `expiresAtMs`.

Sau đó trả lời hai câu hỏi: “Nếu `region` lấy từ phiên đăng nhập, ai nên đọc giá trị đó?” và “Nếu cần ghi một sự kiện mỗi khi sử dụng mã giảm giá, sự kiện ấy nằm ở hàm tính điều kiện hay ở lớp điều phối?”. Hãy giải thích bằng sự khác biệt giữa **tính toán kết quả** và **thực hiện tác dụng phụ**.

## Ghi nhớ

Một hàm dễ suy luận khi những thông tin quyết định kết quả của nó **được nhìn thấy trong đầu vào**, còn kết quả nghiệp vụ **được thể hiện trong giá trị trả về**. Hàm thuần cho phép kiểm tra và hợp thành bằng các giá trị cố định; bất biến ngăn thay đổi ngoài dự kiến; hàm bậc cao mở rộng khả năng kết nối các phép biến đổi. Đọc đồng hồ, cấu hình, dịch vụ, ghi log và lưu trữ vẫn là những công việc cần thiết, nhưng nên được tổ chức ở ranh giới rõ ràng. Khi truyền một hàm I/O như dependency, ta làm phụ thuộc dễ quan sát và thay thế hơn; thao tác I/O đó vẫn có tác dụng phụ và cần được xử lý, kiểm thử riêng.
