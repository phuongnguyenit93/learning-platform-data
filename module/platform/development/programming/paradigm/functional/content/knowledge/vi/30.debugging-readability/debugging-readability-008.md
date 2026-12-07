# Đánh giá khả năng bảo trì khi nhóm có mức quen thuộc khác nhau với lập trình hàm

## Mục tiêu học tập

Một hệ thống có thể dùng **hàm thuần (pure function)**, **dữ liệu bất biến (immutable data)**, `map`/`filter`/`reduce`, composition, `Option`/`Result` và những trừu tượng như Functor hoặc Monad để giảm tác dụng phụ và làm luồng dữ liệu dễ suy luận. Tuy nhiên, **khả năng bảo trì (maintainability) không phải thuộc tính chỉ của đoạn mã**: nó còn phụ thuộc vào **những người sẽ đọc, sửa, gỡ lỗi, kiểm thử và vận hành đoạn mã ấy**.

Trong một nhóm có người mới làm quen với lập trình hàm, người thành thạo Java/TypeScript hướng đối tượng và người đã dùng FP nhiều năm, một biểu thức `pipe(map(...), chain(...))` rất tự nhiên với người này nhưng có thể khiến người khác khó lần theo lỗi trong ca trực. Ngược lại, một quy trình hàng trăm dòng có mutable state và I/O lẫn vào điều kiện nghiệp vụ cũng có thể khó bảo trì cho cả ba người.

Vấn đề không phải chọn phe “functional” hoặc “imperative”, mà là **đánh giá chi phí hiểu, thay đổi, kiểm thử và vận hành trong một nhóm cụ thể, tại một thời điểm cụ thể**.

Sau bài học, bạn có thể:

1. Phân biệt **khả năng đọc**, **khả năng hiểu**, **khả năng thay đổi**, **khả năng gỡ lỗi**, **khả năng kiểm thử** và **khả năng vận hành**.
2. Giải thích vì sao mức quen thuộc với `map`/`flatMap`, higher-order functions, lazy evaluation, Functor/Monad và generic types ảnh hưởng đến chi phí bảo trì.
3. Nhận diện các lợi ích của hàm thuần, dữ liệu bất biến và luồng dữ liệu tường minh **mà không coi chúng là bảo đảm tự động**.
4. So sánh đoạn mã mệnh lệnh, chuỗi phép biến đổi hàm và phong cách kết hợp dựa trên **cùng một yêu cầu nghiệp vụ**.
5. Chọn **tên hàm, kiểu dữ liệu, ranh giới hiệu ứng và điểm quan sát** giúp nhóm gỡ lỗi nhanh hơn.
6. Tạo rubric đánh giá có trọng số theo nhu cầu dự án và diễn giải điểm số như **giả định cần kiểm chứng**, không như chân lý.
7. Thiết kế bài thực nghiệm nhỏ để đo **thời gian hiểu/thay đổi**, lỗi phát sinh, số lần cần trợ giúp và độ ổn định khi xử lý sự cố.
8. Lập kế hoạch onboarding, code review, tài liệu và chuyển đổi từng bước, tránh phụ thuộc vào một “chuyên gia FP duy nhất”.
9. Biết khi nào nên giữ một vòng lặp đơn giản, khi nào dùng `map`/`filter` và khi nào trừu tượng mạnh hơn thực sự có lợi.
10. Gắn quyết định về phong cách mã với **khả năng bảo trì lâu dài**, không chỉ số dòng hoặc sở thích tác giả.

> Ví dụ chủ yếu dùng **TypeScript ở chế độ strict** để minh họa mô hình ngôn ngữ; các nguyên tắc tương tự áp dụng cho Java, Kotlin, C# và các hệ sinh thái khác. Các ví dụ `Option`/`Result`/`flatMap` chỉ minh họa lựa chọn thiết kế; TypeScript không tự có một kiểu `Either` hay Monad tiêu chuẩn trong thư viện lõi. Không có số liệu khảo sát thật nào được giả định cho nhóm của bạn.

## 1. Định nghĩa khả năng bảo trì theo công việc thực tế

Một định nghĩa thực dụng:

> Mã dễ bảo trì khi nhóm có thể **hiểu đúng hành vi hiện tại, thay đổi theo yêu cầu mới, phát hiện và sửa lỗi, kiểm tra không gây hồi quy và vận hành an toàn** với chi phí chấp nhận được.

Không nên gộp tất cả vào “mã trông đẹp”.

| Khía cạnh | Câu hỏi khi bảo trì | Dấu hiệu kiểm chứng |
| --- | --- | --- |
| Đọc hiểu | Người không viết mã có nắm được luật nghiệp vụ? | Có thể giải thích input → output |
| Điều hướng | Tìm được nơi quy tắc được áp dụng? | Ít lần nhảy tệp không cần thiết |
| Thay đổi | Thêm luật mới ở bao nhiêu điểm? | Phạm vi diff và test cần sửa |
| Gỡ lỗi | Tái hiện và khoanh vùng lỗi dễ không? | Có đầu vào, kết quả trung gian, error rõ |
| Kiểm thử | Có thể kiểm tra quy tắc không dựng hạ tầng phức tạp? | Unit tests có oracle độc lập |
| Vận hành | Có thấy được lỗi khi chạy thật? | Log/trace ở ranh giới I/O, runbook |
| Onboarding | Thành viên mới đạt năng lực sửa an toàn ra sao? | Thực hành có phản hồi, không đoán mò |
| Rủi ro nhân sự | Bao nhiêu người có thể review và sửa phần lõi? | Không lệ thuộc một người |

Những tín hiệu trên có thể đo một cách thô trong một thí nghiệm, nhưng **không biến thành chỉ số tuyệt đối**. Ví dụ số tệp cần mở còn phụ thuộc IDE và cách chia module; thời gian sửa lỗi bị ảnh hưởng bởi độ khó của lỗi.

### 1.1. Không đánh đồng bảo trì với số dòng mã

```ts
const result = pipe(data, M(F), C(G), R(H));
```

Một dòng có thể chứa nhiều tầng trừu tượng chưa được giải thích. Ngược lại:

```ts
const validated = validateOrder(order);
if (!validated.ok) return validated;

const priced = calculatePrice(validated.value);
return applyShipping(priced);
```

Ba bước đặt tên có thể làm luồng nghiệp vụ dễ thấy hơn, dù nhiều dòng hơn.

### 1.2. Tối ưu cho người đọc sẽ đến sau

Người sửa mã sau sáu tháng có thể không nhớ lý do một `chain` có mặt, tại sao `traverse` cần thiết hoặc một callback được thực thi khi nào. Mã dễ bảo trì nên chứa **đủ thông tin để khôi phục quyết định**, chứ không chỉ đòi người đọc nhớ một bộ thuật ngữ.

## 2. Mức quen thuộc FP không phải một nhãn nhị phân

Không thể chỉ chia nhóm thành “biết FP” và “không biết FP”. Mức quen thuộc có nhiều chiều:

| Năng lực | Bắt đầu | Thực hành | Chuyên sâu |
| --- | --- | --- | --- |
| Pure functions | Biết khái niệm | Tách được core khỏi I/O | Phân tích hiệu ứng gián tiếp |
| Immutability | Biết tránh sửa input | Xử lý alias và nested updates | Thiết kế cấu trúc/chia sẻ cấu trúc |
| Higher-order functions | Dùng `map`/`filter` | Hợp thành callback rõ ràng | Thiết kế combinator tổng quát |
| Error modeling | Dùng exception/nullable | Dùng `Result`, `Option` | Hợp thành lỗi theo kiểu |
| Functor/Monad | Chưa cần dùng | Hiểu `map`/`flatMap` | Suy luận quy luật và thiết kế API |
| Debugging FP | Đọc được pipeline nhỏ | Đặt điểm quan sát hữu ích | Gỡ lỗi lazy/async/combinator sâu |

Đây là **khung mô tả kỹ năng**, không phải bảng phân loại giá trị con người. Một người giỏi thiết kế hệ thống, transaction hoặc bảo mật có thể ít dùng thuật ngữ Monad; một người quen Monad có thể chưa hiểu miền nghiệp vụ.

### 2.1. Chênh lệch quen thuộc làm tăng chi phí dịch khái niệm

Người viết nghĩ:

```text
chain = ghép một phép tính có ngữ cảnh
```

Người đọc mới có thể phải tra:

```text
chain là gì?
khác map ở đâu?
context ở đây là Promise, Optional hay Result?
nhánh lỗi biến mất khi nào?
callback chạy lúc nào?
```

Chi phí này có thể hợp lý nếu trừu tượng giải quyết một vấn đề lặp nhiều lần. Nhưng nếu chỉ thay một `if` đơn giản bằng nhiều helper khó tìm, chi phí học có thể vượt lợi ích.

### 2.2. Hai chi phí phải xét cùng lúc

- **Chi phí trước mắt:** đọc, học, review và sửa bug hôm nay.
- **Chi phí về sau:** mở rộng luật, tránh lỗi từ mutable state, test hồi quy và bảo trì qua nhiều năm.

Không chọn giải pháp chỉ vì nó quen tay trong một tuần; cũng không chọn giải pháp vì “sau này chắc sẽ cần Monad” mà chưa có yêu cầu thực tế.

## 3. Lập trình hàm giúp bảo trì qua những cơ chế nào?

Có những lợi ích có cơ sở kỹ thuật:

1. **Pure function** giới hạn nguyên nhân của kết quả vào đầu vào, giúp tái hiện lỗi và viết test không phụ thuộc database/clock.
2. **Immutable values** giảm khả năng một nhánh sửa dữ liệu mà nhánh khác đang dùng; lịch sử state ít ảnh hưởng hơn.
3. **Explicit data flow** làm đầu vào, các phép biến đổi và đầu ra rõ hơn.
4. **Typed errors** như `Result<T,E>` có thể làm nhánh thất bại rõ hơn thay vì nuốt exception hoặc trả `null` mơ hồ.
5. **Composition** cho phép ghép những bước độc lập, có hợp đồng nhỏ và test riêng.
6. **Algebraic laws** hỗ trợ suy luận về `map`, `reduce`, `flatMap` hoặc Collector khi dùng đúng tiền điều kiện.
7. **Functional core – imperative shell** tách quyết định nghiệp vụ khỏi cách thực hiện I/O.

Nhưng lợi ích **phụ thuộc cách triển khai**. Nếu callback trong `map` viết vào biến toàn cục, nếu dữ liệu “readonly” vẫn trỏ tới object mutable hoặc nếu `Result` bị bọc/giải bọc liên tục, ta không thu được đầy đủ lợi ích.

### 3.1. Mã trông functional chưa chắc thuần

```ts
const audit: string[] = [];

const totals = orders.map(order => {
  audit.push(order.id);
  return calculateTotal(order);
});
```

`map` ở đây tạo hiệu ứng với `audit`. Người đọc có thể kỳ vọng pipeline thuần nhưng thực tế cần suy luận thêm về thứ tự và số lần callback.

### 3.2. Lợi ích lớn nhất không luôn là cú pháp

Nếu một vòng lặp có biến local riêng, không sửa input và trả giá trị xác định, nó cũng có thể là **lõi thuần dễ test**. Không cần đổi mọi vòng lặp thành một chuỗi `reduce` để nhận lợi ích của FP.

## 4. Phong cách FP có thể làm bảo trì khó hơn khi nào?

Có ít nhất sáu nguồn chi phí:

- **Trừu tượng quá sớm:** một nghiệp vụ một bước bị bọc qua nhiều helper tổng quát.
- **Point-free quá mức:** không thấy tên tham số, khó biết dữ liệu nào đang đi qua hàm nào.
- **Generic types phức tạp:** lỗi kiểu dài và khó giải thích cho thành viên mới.
- **Nhiều mức ngữ cảnh:** `Option<Result<Promise<T>>>` hoặc những phép `flatMap` lồng nhau khó theo nếu không có hợp đồng.
- **Lazy/async execution:** việc thực thi callback xảy ra ở nơi/thời điểm khác nơi pipeline được khai báo.
- **Thiếu điểm quan sát:** pipeline dài không cho thấy bước nào sinh ra dữ liệu sai.

Điều này không có nghĩa các kỹ thuật trên vốn xấu. Chúng hữu ích **khi đủ nhiều bài toán cùng dạng** và nhóm có tài liệu, tooling và kiến thức phù hợp.

### 4.1. Độ ngắn không đồng nghĩa độ dễ gỡ lỗi

```ts
const total = entries
  .filter(e => e.active)
  .map(e => e.priceCents * e.quantity)
  .reduce((a, b) => a + b, 0);
```

Đoạn này ngắn, quen với nhiều nhóm và phù hợp cho tập dữ liệu nhỏ.

Nhưng khi lỗi do giá âm, `NaN`, số lượng không hợp lệ hoặc overflow xuất hiện, có thể cần thêm **validation có ngữ nghĩa** và các bước tên rõ ràng, thay vì gộp tất cả vào một pipeline.

### 4.2. Sự mới lạ không tương đương sự kém chất lượng

Một thành viên chưa gặp `flatMap` có thể thấy nó khó đọc ban đầu. Điều đó **không chứng minh** `flatMap` là thiết kế kém; có thể đào tạo một khái niệm nhỏ và dùng thống nhất sẽ làm toàn codebase rõ ràng hơn. Đánh giá cần xét **mức học cần thiết** và **lợi ích sau học**.

## 5. So sánh ba cách biểu diễn cùng một quy tắc

Giả sử cần tính tổng giá các dòng hàng hợp lệ, không sửa input. Để đơn giản, các dòng đã được xác thực trước:

```ts
type Line = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

const items: readonly Line[] = [
  { sku: "BOOK", unitPriceCents: 12_000, quantity: 2 },
  { sku: "PEN", unitPriceCents: 6_000, quantity: 1 }
];
```

Kết quả dự kiến: `30_000` đơn vị cent.

### 5.1. Cách A: vòng lặp thuần, tên rõ ràng

```ts
function subtotalWithLoop(lines: readonly Line[]): number {
  let total = 0;

  for (const line of lines) {
    total += line.unitPriceCents * line.quantity;
  }

  return total;
}
```

Ưu điểm: dễ đặt breakpoint vào từng dòng, ít trừu tượng và dễ hiểu với nhiều nền tảng. Nhược điểm: khi có nhiều biến đổi lặp lại, thân hàm có thể dài; cần tự chú ý không sửa input.

### 5.2. Cách B: pipeline tường minh

```ts
function subtotalWithPipeline(lines: readonly Line[]): number {
  return lines
    .map(line => line.unitPriceCents * line.quantity)
    .reduce((total, amount) => total + amount, 0);
}
```

Ưu điểm: làm rõ “chuyển từng dòng thành tiền → gộp thành tổng”, thường quen với TypeScript/JavaScript. Nhược điểm: có thể tạo collection trung gian và khi nghiệp vụ nhiều nhánh cần tách bước.

### 5.3. Cách C: các hàm nghiệp vụ có tên rồi hợp thành

```ts
function lineTotal(line: Line): number {
  return line.unitPriceCents * line.quantity;
}

function sumMoney(values: readonly number[]): number {
  return values.reduce((total, value) => total + value, 0);
}

function subtotalNamed(lines: readonly Line[]): number {
  const lineAmounts = lines.map(lineTotal);
  return sumMoney(lineAmounts);
}
```

Ưu điểm: `lineTotal` có thể test riêng và tái dùng; breakpoint/stack dễ chỉ ra bước nghiệp vụ. Nhược điểm: với một phép tính chỉ dùng một lần, thêm helper có thể không đáng; dễ phân tán logic qua nhiều tệp nếu chia quá nhỏ.

### 5.4. Cả ba cách đều có thể thuần

Điểm cần kiểm tra là **cùng đầu vào, cùng kết quả, không sửa state ngoài**, chứ không phải số lượng `map` hoặc `for`.

Việc so sánh bảo trì nên yêu cầu người tham gia **giải thích, thay đổi và debug** cả ba trên cùng một đặc tả, thay vì hỏi họ thích cú pháp nào khi vừa đọc lướt.

## 6. Cân bằng “chi tiết vừa đủ” và “trừu tượng vừa đủ”

Một biểu thức:

```ts
const payable = pipe(order, validate, price, discount, shipping);
```

có thể rõ nếu nhóm đã thống nhất rằng:

- `validate` trả về kiểu gì và lỗi được chuyển tiếp ra sao?
- `price` và `discount` dùng tiền trước hay sau thuế?
- `shipping` nhận `Quote` hay `Order`?
- `pipe` là function composition đồng bộ, async hay có cơ chế xử lý Result?

Nếu chưa thống nhất, tên ngắn không đủ để hiểu hợp đồng.

### 6.1. Đặt tên theo **quyết định nghiệp vụ**

Nên ưu tiên:

```text
calculateSubtotal
applyDiscount
calculateShippingFromNet
validateLineItem
buildPaymentDecision
```

hơn những tên trừu tượng thiếu ngữ cảnh:

```text
doIt
transform3
f
h
runStep
```

`map` là thuật ngữ tốt khi thực sự đang ánh xạ container; không cần đổi tên mọi `map` thành “convertData”, nhưng helper nghiệp vụ xung quanh nó nên nói rõ ý nghĩa.

### 6.2. Một helper đáng tạo khi nó giúp ít nhất một việc

- Thể hiện **một quy tắc có tên** trong đặc tả.
- Được dùng lại có cùng semantics ở nhiều vị trí.
- Làm cho điều kiện lỗi/test dễ xác định.
- Cho phép đặt breakpoint hoặc quan sát tại ranh giới ổn định.
- Giảm số khái niệm phải giữ trong đầu cùng lúc.

Không có công thức “mọi hàm tối đa 5 dòng”. Hãy xét **lợi ích hiểu và thay đổi**, không lấy quy định cơ học làm mục tiêu.

### 6.3. Ký hiệu toán học có thể đúng nhưng thiếu ngữ cảnh

`f ∘ g` biểu diễn composition rất gọn; một function `compose` có thể hữu ích với nhóm đã quen. Nhưng code nghiệp vụ nên diễn giải **g là bước nào, f là bước nào**, nhất là nếu thứ tự thực thi ngược thứ tự đọc khiến người mới nhầm.

## 7. Kiểu dữ liệu rõ ràng giúp bridge giữa các mức quen thuộc

FP có thể trở nên dễ đọc hơn khi mỗi bước có **input/output types dễ tra**.

Ví dụ:

```ts
type Currency = "USD" | "VND";

type Money = Readonly<{
  minorUnits: number;
  currency: Currency;
}>;

type Invoice = Readonly<{
  id: string;
  lines: readonly Line[];
}>;

type Quote = Readonly<{
  invoiceId: string;
  subtotalCents: number;
  payableCents: number;
}>;
```

TypeScript có structural typing; việc thêm type alias `Money` không tự ngăn mọi phép cộng tiền khác currency. Nếu nghiệp vụ cần bảo đảm mạnh hơn, phải thêm hàm kiểm tra/hợp đồng hoặc branded type phù hợp.

### 7.1. Tránh hàm nhận/trả `any` để che độ khó

```ts
function compute(x: any): any {
  return x;
}
```

Nó có vẻ đơn giản nhưng chuyển chi phí hiểu hợp đồng sang runtime. Một hàm có kiểu rõ:

```ts
function calculateSubtotal(
  lines: readonly Line[]
): number {
  return lines.reduce(
    (total, line) =>
      total + line.unitPriceCents * line.quantity,
    0
  );
}
```

làm reviewer biết ngay miền input và output. Trong code thực, cần thêm validation/overflow theo quy tắc tiền tệ.

### 7.2. Để generic ở mức cần thiết

Hàm trợ giúp tổng quát:

```ts
function mapValues<T, U>(
  values: readonly T[],
  transform: (value: T) => U
): U[] {
  return values.map(transform);
}
```

dễ hiểu, nhưng **không cần viết lại `Array.map`** nếu nó không thêm invariant, logging boundary, API convention hoặc khả năng tái sử dụng có ý nghĩa. Một wrapper tổng quát chỉ chuyển lời gọi sẽ khiến người đọc phải nhảy thêm một tệp mà không nhận được thông tin mới.

### 7.3. Đừng ép mọi thành viên phải hiểu higher-kinded types để sửa phí giao hàng

Một library FP chuyên sâu có thể cần HKT để mã hóa kiểu tổng quát của Functor/Monad. Nhưng nếu tác vụ hàng ngày là thêm một luật phí, có thể đặt **API miền đơn giản** lên trên trừu tượng thư viện.

Nhờ đó người mới làm việc ở lớp `calculateShippingFromNet`, trong khi người phụ trách thư viện có thể bảo trì combinator tổng quát phía dưới.

## 8. Lỗi có kiểu: dễ bảo trì nếu làm rõ nhánh, khó nếu quá nhiều lớp

Một kiểu `Result` đơn giản:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type PricingError =
  | Readonly<{ code: "INVALID_QUANTITY"; sku: string }>
  | Readonly<{ code: "INVALID_PRICE"; sku: string }>
  | Readonly<{ code: "OVERFLOW" }>;
```

Khi kết quả được biểu diễn bằng union, người đọc có thể biết **có những nhánh lỗi nào** từ kiểu và được compiler hỗ trợ narrowing.

### 8.1. Ưu tiên nhánh lỗi thấy được với người chưa quen combinator

```ts
function quoteOrError(order: Order): Result<Quote, PricingError> {
  const checked = validateOrder(order);

  if (!checked.ok) {
    return { ok: false, error: checked.error };
  }

  return calculateQuote(checked.value);
}
```

Dù nhiều dòng hơn một biểu thức `chain`, nó làm rõ “validation trước, pricing sau”. Đây có thể là một **giao diện bảo trì tốt** cho nhóm hỗn hợp.

### 8.2. Khi nào `flatMap` giúp ích?

Nếu nhiều bước đều có kiểu:

```text
A → Result<B, E>
B → Result<C, E>
C → Result<D, E>
```

thì một `flatMap` có thể gỡ bớt việc lặp lại các nhánh `if (!result.ok)`. Nếu nhóm biết rõ luật lan truyền lỗi và cùng dùng một thư viện, code có thể **ít bug và dễ thay đổi hơn**.

Nhưng không nên viết một bộ combinator mới với generic phức tạp cho duy nhất một hàm nghiệp vụ có hai bước. **Tái sử dụng và mức quen thuộc của nhóm** phải là một phần của quyết định.

### 8.3. Cẩn thận với lỗi không được mô tả

`Result<Quote, PricingError>` không tự bao phủ:

- Lỗi mất kết nối database trong application shell.
- Timeout gọi service.
- Lỗi coding như truy cập dữ liệu null ngoài hợp đồng.
- Lỗi serialization của adapter.

Nếu bọc tất cả thành `PricingError`, có thể làm mất khả năng gỡ lỗi. Cần phân biệt **lỗi miền** và **lỗi hạ tầng**, cả trong kiểu lẫn observability.

## 9. Điểm quan sát có ý nghĩa: debug pipeline mà không phá tính thuần

Một pipeline dài:

```ts
const result = input
  .filter(isEligible)
  .map(calculateNet)
  .filter(isPositive)
  .reduce(sum, 0);
```

Khi tổng sai, người mới có thể phải mở nhiều callback để tìm phần gây lỗi. Có thể tách thành bước có tên:

```ts
const eligibleOrders = input.filter(isEligible);
const netAmounts = eligibleOrders.map(calculateNet);
const positiveAmounts = netAmounts.filter(isPositive);
const totalNet = positiveAmounts.reduce(sum, 0);
```

Cả hai biểu diễn có thể cho cùng kết quả nếu các callback thuần và không có semantics khác. Phiên bản thứ hai giúp:

- Đặt breakpoint sau validation/filter.
- Quan sát kích thước mỗi collection.
- Xác định bước bắt đầu xuất hiện dữ liệu sai.
- Đọc được **tên biến phản ánh nghiệp vụ**.

Đổi lại, có thể tạo/tham chiếu nhiều giá trị trung gian. Nếu performance quan trọng, cần benchmark thay vì giả định cách dễ debug luôn nhanh.

### 9.1. Debug tạm thời không phải kiến trúc observability

Trong lúc phát triển, có thể dùng debugger để xem `eligibleOrders` hoặc in dữ liệu thử. Nhưng logging trong từng pure mapper:

```ts
const totals = orders.map(order => {
  console.log(order.id); // Hiệu ứng I/O trong mapper.
  return calculateNet(order);
});
```

có thể gây rủi ro lộ dữ liệu, tạo noise và khiến logic phụ thuộc cách gọi callback. Trong chương trình sản xuất, nên **đặt log/trace ở ranh giới shell**, với trường dữ liệu đủ để tìm request và trạng thái xử lý.

### 9.2. Không log dữ liệu nhạy cảm để “dễ debug”

Log ID sự kiện, mã lỗi, độ dài input hoặc version của policy **khi phù hợp** thường tốt hơn dump toàn bộ hồ sơ khách hàng, token hoặc dữ liệu thanh toán. Cần tuân thủ quy tắc bảo mật, lưu giữ và phân quyền của dự án.

### 9.3. Lazy evaluation làm thay đổi nơi cần đặt breakpoint

Với iterator, generator, stream hoặc task lazy, việc khai báo pipeline **không có nghĩa callback đã chạy**. Các callback chạy khi tiêu thụ kết quả. Tài liệu debug nên chỉ rõ **terminal/consumer** và thời điểm evaluate, để tránh “đặt breakpoint mà không thấy gọi”.

## 10. Functional core – imperative shell là ranh giới dễ truyền đạt

Đây là một thiết kế thường giúp **người chưa quen FP lẫn người đã quen FP** phân chia trách nhiệm rõ:

```mermaid
flowchart TD
    A["API / CLI / Job / Event"] --> B["Imperative shell: parse, load, clock"]
    B --> C["Snapshot và kiểu dữ liệu miền"]
    C --> D["Functional core: pure validation & decision"]
    D --> E["Result / Quote / Commands"]
    E --> F["Imperative shell: persist, log, send"]
    F --> G["DB / Network / UI"]
```

Lõi trả **dữ liệu/ý định**, lớp ngoài chịu trách nhiệm **thực thi hiệu ứng**.

### 10.1. Vì sao ranh giới này có lợi cho bảo trì?

- Khi giá tính sai, tái hiện bằng dữ liệu input và unit test.
- Khi email không được gửi, xem adapter, retry, network và log/trace tương ứng.
- Reviewer domain có thể tập trung vào quy tắc, không phải API database.
- Reviewer hạ tầng có thể tập trung vào transaction/idempotency.
- Thành viên mới có một sơ đồ để định vị lỗi trước khi đọc nhiều tầng abstraction.

### 10.2. Không có ranh giới nào miễn phí

Tách core/shell có thể thêm DTO, mapping và file. Nếu ứng dụng chỉ có vài dòng code một lần chạy, nhiều lớp quá mức không đáng. Cần giữ **độ phức tạp tỷ lệ với vòng đời và rủi ro**.

### 10.3. Pure function không thay thế transaction

Hai request có thể cùng lấy snapshot tồn kho và cùng được pure decision chấp nhận. Nếu lớp shell commit không đồng bộ, có thể bán quá số lượng. Tính thuần giúp kiểm thử **quyết định theo snapshot**, còn transaction/version/lock/idempotency cần được xử lý và test tại ranh giới.

## 11. Gỡ lỗi cần cả thông tin lỗi lẫn khả năng truy vết

Một hệ thống dùng `Result` có thể trả:

```ts
{ ok: false, error: { code: "INVALID_QUANTITY", sku: "BOOK" } }
```

Điều này tốt hơn một `false` không giải thích được nguyên nhân. Nhưng chỉ mã lỗi cũng có thể chưa đủ để gỡ lỗi sản xuất nếu không biết input version, request correlation hoặc bước nào đã xử lý.

### 11.1. Cấu trúc lỗi miền

Một lỗi có kiểu nên trả thông tin **đủ để người dùng hoặc người vận hành xử lý**, tránh phơi bí mật:

```ts
type DomainError = Readonly<{
  code: "INVALID_PRICE" | "INVALID_QUANTITY" | "OVERFLOW";
  sku?: string;
}>;
```

### 11.2. Cấu trúc log hạ tầng

Ở shell, một log có thể chứa:

```text
event=quote_rejected
request_id=<correlation-id>
order_id=<id-nếu-được-phép>
error_code=INVALID_QUANTITY
policy_version=v4
```

Trong đó `request_id` và `policy_version` do lớp ngoài cung cấp hoặc lấy theo cơ chế của hệ thống. Không cần làm pure core đọc thời gian hoặc logger để có observability.

### 11.3. Gỡ lỗi không chỉ nhìn stack trace

Với pipeline nhiều higher-order functions, stack trace có thể chứa frame generic như `map`, `flatMap` hoặc callback vô danh. Một chiến lược tốt:

1. Tái hiện bằng input nhỏ.
2. Xem hợp đồng từng pure function.
3. Chèn breakpoint tại những ranh giới **có tên**.
4. So sánh expected output của từng bước.
5. Chỉ sau đó điều tra scheduler, I/O hoặc cache nếu phép tính lõi đúng.

### 11.4. Đừng vô tình biến debug code thành hiệu ứng thường trực

Một `tap` dùng để log mọi intermediate value có thể hữu ích trong phiên debug, nhưng không mặc nhiên là phép biến đổi thuần. Nếu dùng `tap` trong production, định nghĩa rõ **chức năng, khả năng redaction và cách tắt**, tránh biến nó thành đường ghi dữ liệu không kiểm soát.

## 12. Kiểm thử là tài liệu thực thi giúp cân bằng chênh lệch kiến thức

Ví dụ chính sách phí:

```text
Phí giao hàng:
  net = 0             → 0
  0 < net < 50.000   → 4.000
  net >= 50.000      → 0
```

Một bộ test với các giá trị `0`, `1`, `49_999`, `50_000`, `50_001` giúp người mới **hiểu hợp đồng ngay cả khi chưa quen style triển khai**.

### 12.1. Test pure functions có giá trị đọc hiểu

```ts
function shippingFee(netCents: number): number {
  if (!Number.isSafeInteger(netCents) || netCents < 0) {
    throw new RangeError("Invalid net");
  }

  if (netCents === 0 || netCents >= 50_000) {
    return 0;
  }

  return 4_000;
}
```

Expected:

```text
shippingFee(0)     = 0
shippingFee(1)     = 4000
shippingFee(49999) = 4000
shippingFee(50000) = 0
shippingFee(50001) = 0
```

Người đọc không cần biết library Functor hoặc cách wiring database để xác minh quy tắc.

### 12.2. Khi refactor functional, giữ oracle độc lập

Nếu chuyển một vòng lặp sang `map`/`reduce`, không nên lấy output mới để sửa test expected cho qua. Phải giữ **hợp đồng nghiệp vụ** ổn định, so sánh các đường triển khai bằng test và kiểm tra input không bị mutate.

### 12.3. Property tests giúp luật ít lệ thuộc implementation

Chẳng hạn khi giá và số lượng không âm, trong miền an toàn:

```text
subtotal >= 0
discount >= 0
discount <= subtotal
net = subtotal - discount
```

Những tính chất này có thể kiểm tra nhiều input. Nhưng chúng **không thay thế case expected tính tay**: nếu cả subtotal và discount cùng sai, một số property vẫn có thể đúng.

### 12.4. Không dùng test để ép mọi chi tiết private

Test nên bảo vệ **hành vi quan sát được**, không đòi mã luôn dùng đúng một callback hoặc một số lần `map`. Điều đó giúp đổi phong cách mà không làm vỡ test khi ý nghĩa vẫn giữ nguyên.

## 13. Code review cho nhóm có mức quen thuộc khác nhau

Một review tốt không chỉ hỏi “code này có functional không?”, mà hỏi **người chưa viết nó có thể chứng minh điều gì từ hợp đồng?**

Checklist chung:

1. **Điều kiện đầu vào:** hàm nhận dữ liệu kiểu nào, có thể null/empty/invalid không?
2. **Kết quả và lỗi:** output, error codes và trường hợp overflow có rõ?
3. **Side effects:** callback có ghi log, mutation, I/O hay đọc state ẩn không?
4. **Aliasing:** `readonly` có thực sự ổn định ở runtime không; object lồng có mutable không?
5. **Data flow:** có thể mô tả các bước theo ngôn ngữ miền?
6. **Abstraction:** helper tạo thêm giá trị hay chỉ là lớp chuyển tiếp?
7. **Debugging:** đặt breakpoint ở đâu, có đủ trace ở shell?
8. **Testing:** có ca biên, invariant, expected độc lập và non-interference không?
9. **Performance:** độ dài pipeline, allocations, tính lười và số lần callback có quan trọng không?
10. **Knowledge transfer:** người bảo trì tiếp theo có thể tìm tài liệu/ ví dụ ở đâu?

### 13.1. Câu hỏi review hữu ích hơn lời phán xét phong cách

Thay vì:

> “Sao không viết functional cho đẹp?”

hãy hỏi:

> “Có cách tách tính phí khỏi repository để test độc lập không?”

Thay vì:

> “Monad này khó hiểu, bỏ hết đi.”

hãy hỏi:

> “Có thể đặt tên bước nghiệp vụ, kiểu output và ví dụ cho nhánh lỗi để mọi người debug không?”

Các câu hỏi này hướng review đến **hành vi và khả năng bảo trì**.

### 13.2. Tài liệu cho abstraction mới

Nếu thêm `chainResult` hoặc `traverseResult` vào codebase, nên có:

- Một dòng mô tả ý nghĩa và chữ ký.
- Ví dụ trước/sau với dữ liệu thật.
- Quy tắc lan truyền lỗi.
- Phân biệt `map` và `flatMap`.
- Cách debug và một hoặc hai test luật đơn giản.

Không nhất thiết viết một giáo trình category theory cho mọi PR.

## 14. Onboarding và chia sẻ kiến thức không nên dựa vào một người

Một rủi ro của mã trừu tượng cao là **chỉ một hoặc hai người hiểu**, dù thuật toán rất đẹp. Nhưng việc tránh mọi abstraction cũng có thể tạo nợ kỹ thuật lâu dài. Cần phân phối hiểu biết bằng thực hành có kế hoạch.

### 14.1. Lộ trình học theo công việc

| Giai đoạn | Mục tiêu | Bài tập nhỏ |
| --- | --- | --- |
| 1. Luồng dữ liệu | Hiểu input/output và pure function | Viết test cho `shippingFee` |
| 2. Bất biến | Nhận diện alias và mutation | Sửa một bug `sort()` in-place |
| 3. Hàm bậc cao | Hiểu `map`, `filter`, `reduce` | Chuyển vòng lặp thuần sang pipeline |
| 4. Lỗi có kiểu | Hiểu `Result`, `Optional` | Thêm nhánh validation mới |
| 5. Composition | Tái sử dụng bước có hợp đồng | Hợp thành hai phép tính |
| 6. Abstraction nâng cao | Học `flatMap`/Functor/Monad khi dùng thực | Đọc API thật và test luật |
| 7. Vận hành | Biết lần theo lỗi ở shell | Tái hiện một lỗi bằng trace/test |

Mục tiêu là **thực hiện được sửa đổi an toàn**, không phải thuộc định nghĩa trừu tượng.

### 14.2. Pair review và documentation examples

Người quen FP giải thích *tại sao* `flatMap` giảm lặp lỗi; người giỏi domain rà soát việc tính phí có đúng quy tắc. Hai góc nhìn bổ sung cho nhau.

Một tài liệu tốt thường cần **một ví dụ cụ thể có expected rõ** hơn mười trang định nghĩa khái niệm mà không gắn vào hệ thống.

### 14.3. Tránh phụ thuộc chuyên gia

Trước khi thông qua một library FP tùy biến, hỏi:

- Có bao nhiêu người có thể sửa nó khi tác giả vắng mặt?
- Có test cho các quy luật và behavior không?
- Tài liệu/guide có đủ để onboard một người mới?
- Có cách debug lỗi mà không cần tác giả trực tiếp?
- Có thể giữ API miền đơn giản cho phần lớn công việc?

Không quy chụp “người chưa biết FP” là yếu kém; **thiết kế tốt phải chịu được thay đổi thành viên và trao quyền học**.

## 15. Phụ thuộc thư viện, công cụ và chi phí nhận thức

Hai lựa chọn kỹ thuật có thể cùng đúng nhưng khác chi phí vận hành:

- Dùng các khả năng TypeScript/Java chuẩn: `map`, `filter`, `reduce`, kiểu union.
- Dùng một thư viện FP có `pipe`, `Option`, `Either`, `Task`, `traverse` và những kiểu generic nâng cao.

### 15.1. Khi thư viện mang lại lợi ích thật

Thư viện có thể hữu ích nếu:

- Nhiều nghiệp vụ cùng xử lý async + lỗi theo một mô hình.
- Tính toàn vẹn kiểu giúp giảm những lỗi lặp lại.
- API có tài liệu, ví dụ và cộng đồng/bảo trì tốt.
- Nhóm có kế hoạch đào tạo và nguyên tắc sử dụng thống nhất.
- Chi phí migration, dependency và debugging chấp nhận được.

### 15.2. Khi thư viện làm tăng gánh nặng

Cân nhắc nếu:

- Toàn hệ thống dùng một combinator ít người hiểu cho một nghiệp vụ rất nhỏ.
- Số lớp generic khiến một lỗi type mất nhiều thời gian để chẩn đoán.
- Cách xử lý lỗi bị trộn giữa exception, Promise rejection và Result mà không có quy ước.
- Một dependency có vòng đời hoặc nâng cấp không rõ.
- Debugger/source map làm mất ngữ cảnh cần thiết.

Không kết luận thư viện cụ thể “tốt” hay “xấu” chỉ dựa trên độ dài tên hàm. Cần kiểm tra **API thực tế trong dự án và đội ngũ đang sử dụng**.

### 15.3. Quy ước tối thiểu hữu ích

Một codebase hỗn hợp nên có quy ước rõ:

```text
- Core nghiệp vụ không gọi trực tiếp DB, HTTP, Date.now().
- Hàm nhận collection không sửa input trừ khi API ghi rõ.
- Lỗi miền dùng Result/Error code nhất quán.
- Không viết side effect trong mapper/combiner thuần.
- Đặt tên từng bước biến đổi quan trọng.
- Abstraction nâng cao cần ví dụ, test và chủ sở hữu bảo trì.
- Log/trace ở shell theo quy tắc bảo mật dữ liệu.
```

Quy ước **ngắn, kiểm chứng được** thường hữu ích hơn một bộ cấm đoán phong cách dài nhưng khó thực thi.

## 16. Một thí nghiệm nhỏ để đánh giá bảo trì công bằng

Đánh giá theo cảm giác trong một cuộc họp dễ bị chi phối bởi người nói to hoặc người viết bản gốc. Có thể tổ chức một thí nghiệm nội bộ nhỏ, phục vụ **cải tiến cách làm của nhóm**, không dùng để xếp hạng nhân sự.

### 16.1. Chọn hai hoặc ba phiên bản tương đương

Ví dụ với một quy tắc báo giá:

- A: vòng lặp thuần và điều kiện tường minh.
- B: pipeline `map`/`filter` với helper có tên.
- C: composition với `Result`/`flatMap` nếu bài toán có nhiều bước lỗi thật.

Yêu cầu cả ba:

- Trả cùng kết quả, cùng chính sách lỗi.
- Không sửa input, hoặc có mutation được nêu rõ trong hợp đồng.
- Có cùng test đầu vào và expected độc lập.
- Có cùng tài liệu yêu cầu nghiệp vụ.
- Không được một phiên bản nhận lợi thế do tài liệu riêng tốt hơn.

### 16.2. Giao các nhiệm vụ mô phỏng công việc thật

1. **Explain:** nói lại luồng dữ liệu và những nhánh lỗi bằng lời.
2. **Change:** thêm luật miễn phí giao hàng theo ngưỡng mới.
3. **Debug:** tìm bug được cài chủ đích, ví dụ dùng `>` thay `>=`.
4. **Test:** viết thêm một ca biên bị bỏ sót.
5. **Review:** nhận diện side effect hoặc aliasing không mong muốn.

Mỗi nhiệm vụ có tiêu chí hoàn thành khách quan, không dùng “thấy code đẹp” làm chuẩn duy nhất.

### 16.3. Giảm sai lệch trong thiết kế

- Người tham gia có thể tự nguyện, được thông báo mục đích.
- Chia nhóm theo **mức quen thuộc tự khai báo**, không gán nhãn năng lực con người.
- Đảo thứ tự phiên bản: nhóm 1 thử A rồi B, nhóm 2 thử B rồi A.
- Sử dụng bài toán tương đương nhưng không để bài thứ hai chỉ là nhớ đáp án bài thứ nhất.
- Cho thời gian đọc quy tắc và IDE tương đương.
- Thu phản hồi định tính về điều gây khó và thứ đã giúp.
- Không dùng kết quả cá nhân như KPI xếp hạng.

### 16.4. Dữ liệu cần ghi

| Chỉ báo | Diễn giải | Giới hạn |
| --- | --- | --- |
| Thời gian hiểu | Mất bao lâu diễn giải đúng code | Ảnh hưởng bởi domain familiarity |
| Thời gian thay đổi | Từ nhận yêu cầu đến test pass | Ảnh hưởng tooling và bài toán |
| Số bug/hồi quy | Những lỗi cụ thể còn sót | Mẫu nhỏ dễ dao động |
| Số lần cần gợi ý | Phần nào cần tra/tìm trợ giúp | Không đồng nghĩa kém năng lực |
| Độ tự tin + lý do | Người sửa có hiểu nguyên nhân? | Tự đánh giá mang tính chủ quan |
| Khả năng giải thích | Người khác review được không? | Phụ thuộc cách đặt câu hỏi |

Kết quả quan trọng nhất là **phát hiện điểm nghẽn của code và quá trình học**, không chứng minh một phong cách luôn hơn phong cách khác.

### 16.5. Không công bố số liệu tưởng tượng

Nếu chưa chạy thí nghiệm, hãy viết “chưa đo” thay vì nói “functional làm thời gian debug giảm 40%”. Những tỷ lệ cụ thể chỉ có ý nghĩa khi có **dữ liệu, điều kiện và cách đo** minh bạch.

## 17. Rubric có trọng số: công cụ thảo luận, không phải chân lý

Một nhóm có thể đưa ra tiêu chí chấm từ 1 đến 5, trong đó 5 nghĩa là **phù hợp hơn với nhu cầu bảo trì đã định**. Trọng số phải phản ánh dự án thật.

Ví dụ **hoàn toàn giả định** cho một dịch vụ có nhóm đa kinh nghiệm, thường xuyên phải sửa chính sách giá và ứng trực:

| Tiêu chí | Trọng số | Phương án A: bước có tên rõ | Phương án B: composition chuyên sâu |
| --- | ---: | ---: | ---: |
| Dễ đọc luồng nghiệp vụ | 25% | 4 | 2 |
| Dễ thay đổi quy tắc | 20% | 4 | 3 |
| Dễ gỡ lỗi khi sự cố | 20% | 4 | 2 |
| Khả năng kiểm thử | 15% | 4 | 5 |
| Onboarding hiện tại | 10% | 5 | 2 |
| Tính sẵn có của tooling/tài liệu | 10% | 5 | 2 |

Tính điểm theo tổng trọng số:

\[
Score = \sum_i weight_i \times rating_i
\]

Với trọng số phần trăm được chuẩn hóa về 1:

\[
Score_A = 4{,}20,\qquad Score_B = 2{,}65
\]

Đây **không phải kết luận thực nghiệm**. Nếu nhóm khác đã dùng thư viện `Result`/`Task` nhiều năm, cùng tiêu chí có thể cho điểm ngược lại. Thậm chí một dịch vụ xử lý lỗi async cực phức tạp có thể hưởng lợi lớn từ composition chuyên sâu.

### 17.1. Tại sao cần trọng số?

Một script chạy một lần không có on-call và một payment service có yêu cầu audit/rollback khác nhau. Cùng code style có thể được đánh giá khác theo **nguy cơ lỗi và thời gian tồn tại**.

### 17.2. Không dùng rubric để che việc thiếu bằng chứng

Nếu chấm “debugging = 5” chỉ vì thích kiểu code, con số không có sức thuyết phục. Mỗi điểm nên liên hệ với:

- Một nhiệm vụ cụ thể.
- Một quan sát hoặc ví dụ code.
- Một rủi ro được nêu.
- Một giả định cần kiểm chứng.

### 17.3. Quyết định vẫn có thể là giải pháp kết hợp

Nếu A tốt cho team hiện tại, B tốt cho logic xử lý lỗi phức tạp, có thể dùng **API miền dễ đọc ở phía ngoài** và combinator chuẩn ở bên trong thư viện, kèm tài liệu. Không bắt buộc tất cả module dùng cùng mức trừu tượng.

## 18. Chiến lược thay đổi từng bước thay vì viết lại toàn bộ

Một dự án OOP/imperative có thể muốn tăng lợi ích của FP. Đừng coi đích đến là “đổi mọi thứ sang Monad”.

### 18.1. Lộ trình tăng dần

1. Viết **characterization tests** cho hành vi cũ, kể cả trường hợp biên.
2. Xác định I/O và mutation trên object dùng chung.
3. Tách một hàm tính toán chỉ nhận input có kiểu và trả output có kiểu.
4. Đảm bảo hàm không sửa input; dùng local builder nếu phù hợp.
5. Đặt tên và test các quy tắc nghiệp vụ.
6. Dùng `map`/`filter`/`reduce` khi thực sự rõ hơn vòng lặp.
7. Chỉ thêm `Result`/`flatMap` khi lỗi có kiểu và composition lặp lại đủ nhiều.
8. Cập nhật code review guide, ví dụ và runbook.
9. Đo tác động lên bảo trì, performance và sự cố trước khi mở rộng.

### 18.2. Giữ đường rollback rõ ràng

Một refactor đổi kiến trúc nhưng không đổi hành vi nên có:

- Test đầu vào/đầu ra độc lập.
- Diff theo các bước nhỏ, không trộn thay đổi semantics.
- Biện pháp quan sát lỗi/rollback khi triển khai.
- Người review từ cả góc nhìn domain và runtime.
- Giới hạn phạm vi nếu một abstraction khiến debug khó hơn kỳ vọng.

### 18.3. Chống “đảo nợ kỹ thuật”

Đổi một khối imperative khó hiểu thành chuỗi combinator không ai bảo trì không tự xóa nợ kỹ thuật; nó có thể chỉ **chuyển chi phí** từ việc theo dõi mutation sang việc theo dõi abstraction. Mục tiêu phải là **giảm tổng chi phí qua vòng đời**.

## 19. Chương trình TypeScript hoàn chỉnh: lõi rõ ràng và shell riêng

Ví dụ dưới đây mô phỏng một nghiệp vụ đủ nhỏ để người mới đọc, đồng thời đủ thực tế để minh họa các lợi ích của functional design:

- Mỗi dòng hàng có mã, đơn giá cent và số lượng.
- Đầu vào phải có mã đơn, ít nhất một dòng, phần trăm giảm giá nguyên từ 0 đến 100.
- Lõi kiểm tra dữ liệu và trả `Result<Quote, DomainError>`.
- Không sửa `order.lines` và không gọi I/O trong lõi.
- Cộng tiền sử dụng số nguyên an toàn của JavaScript; nhân trung gian cũng được kiểm tra.
- Shell có trách nhiệm lưu quote và ghi audit, được biểu diễn bằng interface để có thể test.

**Lưu toàn bộ vào `maintainability-demo.ts`**, dùng TypeScript với `strict` và thư viện JavaScript hỗ trợ `Number.isSafeInteger`. Không cần một thư viện FP chuyên dụng.

```ts
type LineItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  lines: readonly LineItem[];
  discountPercent: number;
}>;

type Quote = Readonly<{
  orderId: string;
  subtotalCents: number;
  discountCents: number;
  payableCents: number;
}>;

type ErrorCode =
  | "EMPTY_ID"
  | "EMPTY_ORDER"
  | "INVALID_DISCOUNT"
  | "INVALID_LINE"
  | "OVERFLOW";

type DomainError = Readonly<{
  code: ErrorCode;
  sku?: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: DomainError }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure(
  code: ErrorCode,
  sku?: string
): Readonly<{ ok: false; error: DomainError }> {
  return {
    ok: false,
    error: sku === undefined ? { code } : { code, sku }
  };
}

function safeAdd(a: number, b: number): Result<number> {
  const result = a + b;

  return Number.isSafeInteger(result)
    ? success(result)
    : failure("OVERFLOW");
}

function calculateLineTotal(
  item: LineItem
): Result<number> {
  if (
    item.sku.trim().length === 0 ||
    !Number.isSafeInteger(item.unitPriceCents) ||
    item.unitPriceCents < 0 ||
    !Number.isSafeInteger(item.quantity) ||
    item.quantity <= 0
  ) {
    return failure("INVALID_LINE", item.sku);
  }

  const value = item.unitPriceCents * item.quantity;

  return Number.isSafeInteger(value)
    ? success(value)
    : failure("OVERFLOW", item.sku);
}

// Functional core: chỉ nhận các giá trị đã cho,
// tạo kết quả mới, không ghi I/O hoặc sửa input.
function calculateQuote(order: Order): Result<Quote> {
  if (order.id.trim().length === 0) {
    return failure("EMPTY_ID");
  }

  if (order.lines.length === 0) {
    return failure("EMPTY_ORDER");
  }

  const percent = order.discountPercent;

  if (
    !Number.isInteger(percent) ||
    percent < 0 ||
    percent > 100
  ) {
    return failure("INVALID_DISCOUNT");
  }

  // Mutation chỉ nằm ở biến local riêng tư.
  let subtotal = 0;

  for (const item of order.lines) {
    const lineTotal = calculateLineTotal(item);

    if (!lineTotal.ok) {
      return lineTotal;
    }

    const next = safeAdd(subtotal, lineTotal.value);

    if (!next.ok) {
      return next;
    }

    subtotal = next.value;
  }

  // Quy tắc mẫu: làm tròn xuống theo cent.
  const scaledDiscount = subtotal * percent;

  if (!Number.isSafeInteger(scaledDiscount)) {
    return failure("OVERFLOW");
  }

  const discount = Math.floor(scaledDiscount / 100);
  const payable = subtotal - discount;

  return success({
    orderId: order.id,
    subtotalCents: subtotal,
    discountCents: discount,
    payableCents: payable
  });
}

// Imperative shell: có tác dụng phụ tường minh.
type Ports = Readonly<{
  save: (quote: Quote) => void;
  audit: (event: string, id: string) => void;
}>;

function processOrder(
  order: Order,
  ports: Ports
): Result<Quote> {
  const outcome = calculateQuote(order);

  if (!outcome.ok) {
    ports.audit("quote_rejected", order.id);
    return outcome;
  }

  // Với ứng dụng thật, save có thể lỗi hoặc transaction
  // cần trả kiểu Result/Promise riêng ở tầng shell.
  ports.save(outcome.value);
  ports.audit("quote_saved", order.id);

  return outcome;
}

function check(
  condition: unknown,
  message: string
): asserts condition {
  if (!condition) {
    throw new Error(message);
  }
}

function runDemo(): void {
  const inputLines: LineItem[] = [
    { sku: "BOOK", unitPriceCents: 12_000, quantity: 2 },
    { sku: "PEN", unitPriceCents: 6_000, quantity: 1 }
  ];

  const order: Order = {
    id: "ORDER-1",
    lines: inputLines,
    discountPercent: 10
  };

  const originalLength = inputLines.length;
  const originalQuantity = inputLines[0].quantity;

  const first = calculateQuote(order);

  check(first.ok, "Báo giá hợp lệ không thể thất bại");
  check(first.value.subtotalCents === 30_000, "Sai subtotal");
  check(first.value.discountCents === 3_000, "Sai discount");
  check(first.value.payableCents === 27_000, "Sai payable");

  check(inputLines.length === originalLength,
    "Core đã sửa danh sách input");
  check(inputLines[0].quantity === originalQuantity,
    "Core đã sửa dòng hàng của caller");

  const second = calculateQuote(order);
  check(second.ok, "Cùng input phải thành công");
  check(second.value.payableCents === first.value.payableCents,
    "Cùng input phải có cùng kết quả");

  const invalid: Order = {
    ...order,
    lines: [
      { sku: "BOOK", unitPriceCents: 12_000, quantity: 0 }
    ]
  };

  const invalidResult = calculateQuote(invalid);

  check(!invalidResult.ok, "Phải từ chối số lượng 0");
  check(invalidResult.error.code === "INVALID_LINE",
    "Sai mã lỗi của item");

  const overflow: Order = {
    ...order,
    lines: [
      {
        sku: "BIG",
        unitPriceCents: Number.MAX_SAFE_INTEGER,
        quantity: 2
      }
    ]
  };

  const overflowResult = calculateQuote(overflow);
  check(!overflowResult.ok, "Phải báo lỗi overflow");
  check(overflowResult.error.code === "OVERFLOW",
    "Sai mã overflow");

  const stored: Quote[] = [];
  const auditEvents: string[] = [];

  const ports: Ports = {
    save: quote => { stored.push(quote); },
    audit: (event, id) => {
      auditEvents.push(event + ":" + id);
    }
  };

  const processed = processOrder(order, ports);
  check(processed.ok, "Shell không nên làm mất Quote");
  check(stored.length === 1, "Shell phải lưu một Quote");
  check(auditEvents[0] === "quote_saved:ORDER-1",
    "Shell phải ghi audit đúng");

  console.log("PASS: core and shell checks");
  console.log(first.value);
}

runDemo();
```

Đầu ra tương đương:

```text
PASS: core and shell checks
{
  orderId: 'ORDER-1',
  subtotalCents: 30000,
  discountCents: 3000,
  payableCents: 27000
}
```

Cách hiển thị object phụ thuộc runtime, nhưng các giá trị được kiểm tra bằng `check` trước khi in.

### 19.1. Vì sao đây là một **giao diện bảo trì** tốt cho nhóm hỗn hợp?

- `calculateQuote` có tên nghiệp vụ và input/output rõ.
- Mỗi nhánh `if (!result.ok)` phơi bày đường lỗi để người mới theo dõi.
- `calculateLineTotal` tách một quy tắc dễ test riêng.
- `Result` có union đơn giản thay vì nhiều combinator tổng quát.
- Việc thay đổi `subtotal` diễn ra chỉ ở biến local; không sửa dữ liệu của caller.
- `processOrder` biểu diễn rõ các hiệu ứng `save`, `audit`.
- Có thể thêm compositional helper về sau nếu nhiều bước xử lý lỗi lặp lại thực sự.

### 19.2. Phạm vi cố ý chưa mô hình hóa

- Không xét currency conversion, tax hoặc các quy định thanh toán thực tế.
- Không có persistence thật; `save` của demo chỉ push vào mảng local trong test.
- Không có xử lý khi adapter `save` ném lỗi; hệ thống thật cần semantics transaction/retry và outcome riêng.
- Không có input validation cho dữ liệu JavaScript không đúng shape (chữ ký TypeScript không thay thế runtime schema validation tại HTTP boundary).
- Nếu input bị sửa qua alias trong khi tính, `readonly` không bảo đảm snapshot runtime.
- Kết quả `Quote` chứa scalar nên không bị ảnh hưởng bởi sửa input sau đó; kiểu `Readonly` không tự đóng băng object ở runtime.
- Không chạy benchmark; mục tiêu là **định vị logic và tác dụng phụ để nhóm bảo trì dễ hơn**, không tối ưu CPU.

### 19.3. Cách sửa một luật mới

Giả sử yêu cầu: đơn có `subtotal >= 100_000` được chiết khấu thêm 1.000 cent sau phần trăm (và không giảm xuống dưới 0). Nhóm nên:

1. Viết expected theo đặc tả, nhất là `99_999` và `100_000`.
2. Thêm một pure helper có tên `applyLoyaltyDiscount` nếu luật đủ độc lập.
3. Chỉ thay `calculateQuote` hoặc cấu trúc kết quả liên quan, không sửa `ports.save`.
4. Chạy unit tests, kiểm tra overflow và non-interference.
5. Review tên và vị trí luật với thành viên ít quen FP lẫn người hiểu domain.

Việc tách core/shell giúp thay luật mà không cần mô phỏng database hoặc biết thư viện Monad.

## 20. Checklist quyết định trước một abstraction FP mới

Khi có đề xuất thêm `pipe`, `compose`, `traverse`, `TaskEither` hoặc một helper tổng quát, nhóm có thể trả lời:

| Câu hỏi | Nếu câu trả lời chưa rõ |
| --- | --- |
| Nó giải quyết lỗi/lặp lại nào đang có? | Giữ phiên bản đơn giản |
| Có bao nhiêu chỗ sử dụng thật? | Tránh tổng quát hóa trước |
| Kiểu đầu vào/đầu ra và lỗi có mô tả được? | Bổ sung type alias và ví dụ |
| Người chưa biết thuật ngữ có hiểu bài toán sau 10 phút hướng dẫn? | Cần tài liệu/bước tên rõ |
| Debugger/stack trace giúp khoanh vùng lỗi không? | Bổ sung ranh giới quan sát |
| Có test cho luật và nhánh lỗi? | Hoàn thiện tests trước |
| Có người review/duy trì ngoài tác giả? | Chia sẻ kiến thức và ownership |
| Có làm đổi performance hoặc ordering semantics? | Benchmark/test khi cần |
| Có đường migration/rollback? | Chia nhỏ thay đổi |
| Lợi ích có vượt chi phí học và dependency? | Đo với công việc đại diện |

### 20.1. Mức trừu tượng có thể khác theo khu vực

- Hàm tính toán một điều kiện đơn giản: **đặt tên và viết trực tiếp**.
- Pipeline biến đổi danh sách vài bước: `map`/`filter`/`reduce` là lựa chọn hợp lý nếu rõ.
- Hệ thống có nhiều lỗi kết hợp: `Result`/`flatMap` có thể giảm lặp.
- Thư viện xây dựng API tổng quát: Functor/Monad laws có thể rất hữu ích.
- Lớp tích hợp I/O: ưu tiên **giao thức hiệu ứng, timeout, retry và observability**, không giả vờ các lời gọi mạng là pure.

### 20.2. Nguyên tắc chọn mức trừu tượng

**Chọn mức thấp nhất vẫn diễn đạt đúng luật, giảm lặp có ý nghĩa và hỗ trợ bảo trì bởi những người thực tế sẽ làm việc với mã.** Không cần xem mọi abstraction là xấu; chỉ đòi nó chứng minh giá trị.

## 21. Những hiểu nhầm thường gặp

1. **“Mã functional luôn dễ đọc hơn imperative.”** Không: còn phụ thuộc mức trừu tượng, miền nghiệp vụ và kinh nghiệm nhóm.
2. **“Người chưa biết Monad không thể làm việc tốt với FP.”** Sai: có thể làm việc hiệu quả với pure functions, immutable values và `map`/`filter`.
3. **“Dùng càng nhiều combinator càng bảo trì tốt.”** Không: abstraction không phù hợp có thể tăng cognitive load.
4. **“Vòng lặp `for` luôn impure.”** Sai: biến local riêng tư và không sửa input vẫn có thể tạo pure function.
5. **“`map` luôn thuần.”** Sai: callback có thể ghi log hoặc sửa biến ngoài.
6. **“Readonly TypeScript làm dữ liệu bất biến runtime.”** Không: alias mutable vẫn có thể sửa object.
7. **“Ít dòng hơn đồng nghĩa nhanh debug hơn.”** Sai: code ngắn có thể che luồng dữ liệu/lỗi.
8. **“Nhiều hàm nhỏ luôn tốt.”** Không nếu khiến luồng nghiệp vụ phân tán quá mức.
9. **“Đặt tên `f`, `g`, `h` là đủ vì toán học chính xác.”** Không đủ để người đọc hiểu quyết định miền.
10. **“`Result` giải quyết mọi lỗi hạ tầng.”** Sai: cần phân biệt domain errors với timeout/DB/network.
11. **“Không có exception nghĩa là không có lỗi.”** Sai: lỗi có thể được mã hóa thành giá trị và vẫn phải xử lý.
12. **“Hàm có input/output thuần thì không cần log/trace.”** Không: shell và hệ thống vận hành vẫn cần quan sát.
13. **“Đặt `console.log` trong mọi mapper là cách observability tốt.”** Sai: gây side effects, noise và rủi ro dữ liệu.
14. **“Bộ test pass nghĩa là code dễ bảo trì.”** Chưa chắc: test đúng là một khía cạnh, còn navigation và onboarding.
15. **“100% coverage chứng minh thay đổi sau này dễ dàng.”** Không: coverage không bảo đảm oracle tốt hoặc API rõ.
16. **“Nhân sự giỏi được đo bằng độ quen thuộc với FP.”** Không: kỹ năng hệ thống, domain và debugging bổ sung nhau.
17. **“Chỉ cần tác giả code hiểu là đủ.”** Sai: hệ thống cần review, ứng trực và chuyển giao.
18. **“Một lần đọc lướt đủ đánh giá maintainability.”** Yếu: nên thử giải thích/sửa/debug nhiệm vụ thực tế.
19. **“Kết quả thử nghiệm trên một nhóm luôn đúng với nhóm khác.”** Sai: kỹ năng và workload thay đổi.
20. **“Rubric có số là bằng chứng khoa học tự động.”** Không: điểm giả định cần nguồn quan sát và ngữ cảnh.
21. **“Bỏ hết thư viện FP sẽ giảm mọi nợ kỹ thuật.”** Không: có thể tăng boilerplate và bug xử lý lỗi.
22. **“Thêm thư viện FP sẽ làm mọi lỗi ít đi.”** Không nếu API khó hiểu hoặc dùng sai hợp đồng.
23. **“Chỉ cần đào tạo một người để giữ library.”** Rủi ro phụ thuộc cá nhân; cần chia sẻ hiểu biết.
24. **“Tách pure core khỏi DB là lãng phí abstraction.”** Tùy quy mô, nhưng có thể đem lại lợi ích test và định vị lỗi rất rõ.
25. **“Pure function tự làm transaction đúng.”** Sai: commit cạnh tranh cần concurrency control.
26. **“Source map và debugger đủ, không cần đặt tên bước.”** Tooling hữu ích nhưng code có tên vẫn giảm chi phí hiểu.
27. **“Refactor functional chỉ cần đổi syntax.”** Sai: phải bảo toàn error, ordering và side-effect semantics.
28. **“Đổi expected theo output mới là cách hợp lệ để test pass.”** Sai khi hợp đồng nghiệp vụ không đổi.
29. **“Thời gian sửa càng nhanh thì kỹ sư càng giỏi.”** Không dùng một bài thử để đánh giá con người; mục tiêu là cải thiện mã và quy trình.
30. **“Đánh giá bảo trì chỉ nhìn performance.”** Sai: vận hành, kiến thức nhóm, lỗi hồi quy và chi phí thay đổi đều quan trọng.

## 22. Bài tập thực hành

**Bài 1 — Định nghĩa.** Viết một định nghĩa maintainability bằng các công việc có thể quan sát; giải thích vì sao “ít dòng” không tự chứng minh dễ bảo trì.

**Bài 2 — Đánh giá nhóm.** Một nhóm có hai người quen `map`/`filter`, một người dùng `Result` và một người chuyên backend OOP. Hãy phân biệt “mức quen thuộc FP” với “năng lực thiết kế tổng thể”; đề xuất cách chia review công bằng.

**Bài 3 — So sánh vòng lặp và pipeline.** Viết hai phiên bản tính subtotal của `Line[]`: một vòng `for` và một `map`/`reduce`. Nêu điều kiện để cả hai thuần.

**Bài 4 — Phát hiện effect.** Vì sao `orders.map(o => {audit.push(o.id); return price(o)})` không thuần? Chuyển audit sang lớp ngoài khi phù hợp.

**Bài 5 — Đặt tên.** Đổi ba helper `f`, `g`, `h` thành những tên thể hiện validation, discount và shipping trên giá trị sau giảm.

**Bài 6 — Result.** Mô hình hóa hai nhánh lỗi `INVALID_PRICE` và `INVALID_QUANTITY` bằng union. Nêu lợi ích và chi phí khi dùng `Result` thay exception.

**Bài 7 — map và flatMap.** Một hàm `validate` có kiểu `Order → Result<ValidOrder,E>` và `price` có kiểu `ValidOrder → Result<Quote,E>`. Giải thích vì sao ghép bằng `map` thông thường có thể tạo Result lồng, còn `flatMap`/`chain` giúp phẳng.

**Bài 8 — Debug pipeline.** Cho `filter(...).map(...).filter(...).reduce(...)` trả số sai. Hãy tách bốn bước có tên và nêu điểm đặt breakpoint để tìm sai lệch.

**Bài 9 — Observability.** Một sự cố báo giá bị từ chối xảy ra ở shell. Đề xuất ba trường log có ích mà không dump dữ liệu khách hàng nhạy cảm.

**Bài 10 — Test.** Với luật phí `0→0`, `1..49999→4000`, `>=50000→0`, viết năm ca boundary rõ expected và giải thích tại sao hữu ích cho người mới.

**Bài 11 — Ownership.** Một `readonly Line[]` được truyền vào pure function nhưng object phần tử vẫn bị một alias khác sửa. Điều gì có thể xảy ra? Nêu cách kiểm soát tại ranh giới.

**Bài 12 — Code review.** Viết ba câu hỏi review cho một PR thêm `traverseResult`; tập trung vào API, test và khả năng gỡ lỗi thay vì nhận xét về “đẹp/xấu”.

**Bài 13 — Onboarding.** Lập lộ trình ba nhiệm vụ nhỏ giúp người mới từ hiểu `map` đến sửa một luật validation có `Result`.

**Bài 14 — Thí nghiệm công bằng.** Thiết kế bài thử A/B so hai cách viết cùng nghiệp vụ. Cần làm gì để tránh hiệu ứng nhớ đáp án và khác biệt tooling?

**Bài 15 — Metric.** Chọn ba metric phản ánh bảo trì, nêu một yếu tố gây nhiễu của mỗi metric. Vì sao không dùng làm KPI đánh giá cá nhân?

**Bài 16 — Rubric.** Dùng trọng số và điểm giả định ở mục 17, tính điểm cho A và B. Vì sao không được trích chúng như kết quả nghiên cứu thực tế?

**Bài 17 — Thư viện.** Nêu hai điều kiện một thư viện FP mang lại giá trị và hai dấu hiệu nó đang tạo gánh nặng trong codebase.

**Bài 18 — Refactor nhỏ.** Một service đang đọc DB, tính phí, ghi log và gửi email trong cùng một method. Lập kế hoạch tách core/shell theo các PR nhỏ có test hồi quy.

**Bài 19 — Chương trình.** Với `ORDER-1` ở mục 19, tính subtotal/discount/payable bằng tay, nêu vì sao `calculateQuote` dễ test không cần mock.

**Bài 20 — Vận hành.** Hai request đều tính được pure decision “còn một hàng”. Vì sao hệ thống vẫn cần transaction khi cả hai commit?

**Bài 21 — Quyết định.** Bạn có quyền chọn thêm một combinator chuyên sâu cho một chức năng chỉ gồm hai bước validation/price. Hãy viết lập luận chọn/không chọn dựa trên chi phí học, khả năng debug, tái sử dụng và thời gian sống của code.

**Bài 22 — Tình huống tổng hợp.** Một ứng dụng có 50 module, một số chuyên gia FP và nhiều người mới. Hãy đề xuất quy ước FP tối thiểu, chương trình chuyển giao, cách đo hiệu quả và tiêu chí dừng một đợt refactor.

### Gợi ý đáp án

- **Bài 1:** Maintainability là năng lực hiểu, thay đổi, debug, test và vận hành an toàn với chi phí chấp nhận; ít dòng có thể tăng abstraction và thời gian tra cứu.
- **Bài 2:** Không lấy số combinator đã biết làm toàn bộ năng lực; review có cả người am hiểu domain, runtime và FP, có cơ hội giải thích hai chiều.
- **Bài 3:** Vòng lặp dùng `let total` riêng tư; pipeline dùng `lines.map(...).reduce(...,0)`; cả hai không sửa input và callback không có hiệu ứng.
- **Bài 4:** `audit.push` cập nhật state ngoài; lõi trả giá trị, lớp shell ghi audit ở bước phù hợp theo hợp đồng.
- **Bài 5:** Ví dụ `validateOrder`, `applyDiscount`, `calculateShippingFromNet`.
- **Bài 6:** `type Error = {code:"INVALID_PRICE"} | {code:"INVALID_QUANTITY"}`; Result giúp nhánh lỗi tường minh nhưng làm API và kiểu phức tạp hơn nếu dùng quá mức.
- **Bài 7:** `map` giữ thêm một lớp Result khi callback trả Result; `flatMap` lấy giá trị thành công và trả một Result phẳng, lan truyền lỗi theo hợp đồng.
- **Bài 8:** Tạo `eligible`, `amounts`, `positives`, `total`; xem bước đầu tiên có dữ liệu khác expected.
- **Bài 9:** Ví dụ `request_id`, `error_code` và `policy_version`, kiểm soát dữ liệu được log theo policy.
- **Bài 10:** `0→0`, `1→4000`, `49999→4000`, `50000→0`, `50001→0`; bắt lỗi rỗng và off-by-one.
- **Bài 11:** Kết quả có thể phụ thuộc mutation ngoài; dùng immutable snapshot, copy đúng tầng và ranh giới sở hữu phù hợp.
- **Bài 12:** “Nó có type signature và example không?”, “Có test luật/nhánh lỗi?”, “Khi sai, debug ở bước nào?”.
- **Bài 13:** Viết test cho `shippingFee`; dùng `map` để chuyển `Line` thành amount; thêm nhánh `INVALID_QUANTITY` cho `Result` và review cùng đồng đội.
- **Bài 14:** Cùng yêu cầu, công cụ và tài liệu; đảo thứ tự A/B, dùng nhiệm vụ tương đương nhưng khác dữ liệu; không xếp hạng nhân sự.
- **Bài 15:** Thời gian hiểu (nhiễu do domain), thời gian sửa (nhiễu IDE), số regression (nhiễu độ khó test); dùng ở mức cải tiến code/quy trình.
- **Bài 16:** `A=4,20` và `B=2,65` theo điểm giả định; cần dữ liệu đo thật mới được dùng như kết quả thực nghiệm.
- **Bài 17:** Có nhiều điểm dùng lại và hỗ trợ xử lý lỗi nhất quán; dấu hiệu gánh nặng: khó debug và chỉ một người hiểu/thiếu tài liệu.
- **Bài 18:** Test hành vi cũ → tách input/snapshot → pure pricing → typed result → shell thực thi I/O → integration test rollback/retry.
- **Bài 19:** `subtotal=30_000`, `discount=3_000`, `payable=27_000`; lõi không gọi DB, logger, clock, nên kiểm tra bằng input/output.
- **Bài 20:** Hai quyết định dùng snapshot cũ có thể đều đúng nhưng commit cạnh tranh; cần version/atomic update/transaction.
- **Bài 21:** Nếu chỉ hai bước, ít reuse và nhóm chưa quen, nhánh tường minh có thể tốt hơn. Nếu có nhiều chuỗi Result và thư viện chuẩn đã được nhóm dùng, combinator có thể giúp.
- **Bài 22:** Quy ước pure core, không mutate input, Result nhất quán, log ở shell, test biên; đào tạo qua nhiệm vụ, đo thời gian hiểu/sửa/hồi quy trên mã đại diện; dừng khi chi phí hoặc rủi ro tăng mà không có bằng chứng lợi ích.

## Kết luận

**Khả năng bảo trì của mã Functional Programming phải được đánh giá trong bối cảnh nhóm và vòng đời sản phẩm**, không chỉ bằng mức “thuần”, số combinator hay độ ngắn của biểu thức. Hàm thuần, dữ liệu bất biến, lỗi có kiểu và luồng dữ liệu tường minh giúp thu hẹp phạm vi suy luận và tạo test độc lập. Nhưng composition chuyên sâu, generic types và nhiều mức ngữ cảnh có thể làm tăng thời gian hiểu hoặc gỡ lỗi nếu thiếu ranh giới, tên rõ và kiến thức được chia sẻ.

Với một nhóm có mức quen thuộc FP khác nhau, giải pháp thường hiệu quả là **đưa lợi ích của FP vào lõi nghiệp vụ qua những API có tên và kiểu dễ đọc**, giữ I/O ở imperative shell, viết test có expected rõ, và chỉ nâng độ trừu tượng khi nó giải quyết sự lặp lại hoặc rủi ro cụ thể. **Onboarding, code review, observability và tài liệu** là một phần của thiết kế, không phải công việc bổ sung sau khi code hoàn thành.

Quyết định cuối cùng nên dựa trên **nhiệm vụ bảo trì thật, thí nghiệm công bằng và tiêu chí phù hợp với đội ngũ**, chứ không phải thành kiến rằng FP luôn khó hoặc luôn tốt. Mã dễ bảo trì là mã cho phép những người sẽ chịu trách nhiệm tiếp theo **hiểu đúng, sửa an toàn và xác minh được kết quả**.
