# Cân bằng tính tổng quát với khả năng đọc và nhu cầu hiện tại

## 1. Câu hỏi thiết kế: tổng quát đến mức nào là đủ?

Trong Functional Programming, các ý tưởng **pure function**, dữ liệu bất biến, hàm bậc cao, hợp thành và kiểu dữ liệu mô tả ngữ cảnh giúp ta tái sử dụng logic. Khi đã quen với `map`, `filter`, `reduce`, Functor hay Monad, người học rất dễ đi từ “một hàm nhỏ giải quyết bài toán cụ thể” sang “một thư viện tổng quát xử lý mọi tình huống”.

Tuy nhiên, **một hàm tổng quát hơn không tự động là một thiết kế tốt hơn**. Mỗi lớp trừu tượng có chi phí: số kiểu phải hiểu, tham số cấu hình, thông báo lỗi, quy tắc thực thi, dấu vết khi debug và phạm vi kiểm thử. Trong một dự án, độ tổng quát chỉ hữu ích khi nó giúp giải quyết **biến thể có thật hoặc biến thể có cơ sở chắc chắn**, thay vì che khuất nghiệp vụ hiện tại.

Xem hai cách viết:

```ts
// Cách 1: thể hiện thẳng nhu cầu hiện tại.
function activeCustomerEmails(
  customers: ReadonlyArray<Customer>,
): string[] {
  return customers
    .filter((customer) => customer.active)
    .map((customer) => customer.email);
}
```

```ts
// Cách 2: tạo một công cụ tổng quát cho mọi dạng pipeline.
function runPipeline<A, B, C>(
  input: ReadonlyArray<A>,
  predicate: (value: A) => boolean,
  select: (value: A) => B,
  transform: (value: B) => C,
): C[] {
  return input.filter(predicate).map(select).map(transform);
}
```

Hai đoạn có **hợp đồng khác nhau**: cách 2 luôn bắt buộc thêm một phép `transform`, rồi đẩy ý nghĩa của “khách hàng đang hoạt động” và “email” ra khỏi tên hàm. Nếu hiện chỉ có một truy vấn khách hàng, cách 2 có thể làm mã **khó đọc hơn** mà không giải quyết nhu cầu nào rõ ràng.

Ngoài ra, ví dụ đầu giả định `Customer` có `active: boolean` và `email: string` đã được xác thực. Nếu email có thể thiếu hoặc khách hàng không được phép nhận thông báo, cả hai cách đều còn thiếu quy tắc nghiệp vụ. Việc làm hàm tổng quát không thay thế việc **làm rõ hợp đồng dữ liệu**.

Bài này thuộc chương **Thiết kế bằng hàm**, đặt trong module **FUNCTIONAL_PROGRAMMING**: học suy luận về pure function, bất biến, hợp thành, đệ quy, lazy evaluation, Functor/Monad và đánh đổi khi áp dụng phong cách hàm vào thiết kế phần mềm. Mục tiêu là lựa chọn **mức trừu tượng có ích** chứ không phải chứng minh rằng mọi bài toán đều cần một framework FP.

### Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt **tái sử dụng thực sự** với **tổng quát hóa dự đoán**.
2. Quyết định lúc nào nên giữ hàm theo nghiệp vụ, trích helper, viết hàm bậc cao hoặc dùng abstraction có sẵn.
3. Xây API vừa giữ tính thuần, kiểu dữ liệu rõ, vừa dễ đọc ở nơi sử dụng.
4. Nhận diện những dấu hiệu trừu tượng quá sớm: quá nhiều cấu hình, generic khó suy luận, lỗi bị xóa và mất tên miền nghiệp vụ.
5. Refactor dựa trên **các biến thể đã quan sát**, cùng phép kiểm thử bảo toàn hành vi.
6. Cân nhắc hiệu năng, tác dụng phụ, vòng đời dữ liệu và chi phí học tập của đội ngũ.

## 2. Hai cực đoan đều có giá phải trả

### 2.1. Mọi nơi đều viết lại từ đầu

Giả sử ba phần của ứng dụng đều phải tính tổng một trường số. Nếu cùng lặp đi lặp lại các vòng lặp gần như giống nhau, ta có:

- Nhiều nơi phải sửa khi phát hiện lỗi.
- Các quy tắc xử lý đầu vào rỗng hoặc giá trị không hợp lệ có thể khác nhau ngoài ý muốn.
- Mỗi nơi tự quyết định cách xử lý số máy, làm tròn và tràn số.
- Khó xác định đâu là quy tắc chung, đâu là nghiệp vụ riêng.

Trích một phép cộng tổng có **hợp đồng ổn định** có thể giảm lỗi và giúp kiểm thử tập trung.

### 2.2. Mọi nơi đều được đưa vào một “bộ máy” tổng quát

Một abstraction quá rộng thường có các dấu hiệu:

```ts
type PipelineConfig<T> = Readonly<{
  enabled?: boolean;
  sort?: boolean;
  reverse?: boolean;
  skipEmpty?: boolean;
  ignoreErrors?: boolean;
  before?: (value: T) => T;
  after?: (value: T) => T;
  custom?: (value: T) => unknown;
}>;

// Ví dụ phản diện: cấu hình tăng liên tục, ý nghĩa các tổ hợp
// và kiểu kết quả không còn rõ từ chữ ký.
```

Khi mỗi nhu cầu mới được giải quyết bằng một cờ, API dễ hình thành hàng chục tổ hợp. Một số tổ hợp mâu thuẫn nhau hoặc chỉ được dùng đúng một chỗ. Người đọc phải khám phá **cách kết hợp các cờ** trước khi biết chương trình thật sự làm gì.

Điểm tối ưu nằm giữa hai cực đoan:

> **Tổng quát hóa phần đã chứng minh là chung; giữ riêng phần mang ý nghĩa nghiệp vụ hoặc chính sách chưa ổn định.**

Một thiết kế tốt không cần tối đa hóa độ tái sử dụng. Nó cần giảm tổng chi phí **đọc, thay đổi, kiểm thử, vận hành** trong bối cảnh sản phẩm hiện tại.

## 3. Bốn mức trừu tượng thường gặp

Có thể xem khả năng tổng quát theo các mức, mỗi mức phù hợp với một loại vấn đề.

| Mức | Hình thức | Khi thường phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **1. Hàm nghiệp vụ cụ thể** | `calculateInvoice(lines)` | Luật miền nghiệp vụ rõ, chỉ một vài nơi dùng | Có thể trùng phần kỹ thuật đơn giản |
| **2. Helper có hợp đồng hẹp** | `sumBy(items, select)` | Nhiều nơi thật sự cùng một phép toán | Dùng helper sai miền số hoặc sai điều kiện |
| **3. Hàm bậc cao có cấu hình hành vi** | `filter(predicate)`, `map(f)` | Cấu trúc điều khiển chung, biến thể là callback | Quá nhiều tầng callback, khó debug |
| **4. Abstraction đa hình ở mức thư viện** | Functor, Monad, Traversable, effect system | Nhiều cấu trúc có quy luật chung, đội ngũ hiểu mô hình | Kiểu phức tạp, chi phí học và tích hợp |

Không nên xem đây là con đường bắt buộc phải đi từ 1 tới 4. Với một quy tắc xác thực SKU chỉ dùng ở bước tạo đơn, **hàm nghiệp vụ cụ thể** có thể là đích đến cuối cùng. Với một thuật toán ánh xạ mảng, **`Array.map` có sẵn** tốt hơn một helper tự xây lại.

### 3.1. “Trừu tượng” và “tổng quát” là hai khái niệm liên quan nhưng khác nhau

Một hàm có thể **trừu tượng hóa ý định** bằng tên nghiệp vụ mà không hề tăng số loại đầu vào:

```ts
function eligibleForFreeShipping(
  totalVnd: number,
): boolean {
  return totalVnd >= 500_000;
}
```

Hàm này rất cụ thể, nhưng tên của nó diễn đạt **một quy tắc có thể thay đổi**. Việc đặt tên đã che chi tiết ngưỡng để những nơi sử dụng không phải lặp một hằng số.

Trái lại, một hàm generic như `<T>(value: T) => value` rất tổng quát về kiểu, nhưng không cho biết **nghiệp vụ** nào đang được thực hiện. Trong thiết kế phần mềm, độ rõ của ý định có thể quan trọng hơn số kiểu dữ liệu mà hàm chấp nhận.

## 4. Bắt đầu từ nhu cầu có thể quan sát được

Trước khi tạo một helper mới, hãy viết một mô tả ngắn về bài toán:

- Đầu vào thực tế gồm những gì, được bảo đảm đến mức nào?
- Đầu ra cần chứa trường nào, với kiểu và thứ tự nào?
- Điều kiện thành công và lỗi là gì?
- Những chính sách nào đang cố định: làm tròn, thiếu dữ liệu, timezone, thứ tự, quyền truy cập?
- Có bao nhiêu nơi thực sự dùng cùng hành vi?
- Một thay đổi dự kiến trong thời gian gần có ảnh hưởng những nơi đó theo **cùng cách** không?

Một abstraction chỉ nên che đi **sự biến thiên không quan trọng với người gọi**. Nếu nó che mất một bất biến nghiệp vụ quan trọng, giá trị tái sử dụng có thể thấp hơn chi phí hiểu mã.

### 4.1. Một ví dụ về chính sách số tiền

Hai bài toán có thể đều dùng phép cộng nhưng khác nhau về hợp đồng:

1. Tính tổng số lượng sản phẩm: cần số nguyên không âm, có thể xử lý lớn bằng `number` trong giới hạn an toàn.
2. Tính tổng tiền: cần đơn vị tiền, giới hạn tràn số, làm tròn và chính sách chiết khấu.

Cả hai có thể dùng `reduce((a,b) => a+b,0)` ở mức máy, nhưng không nên tự suy chúng là **cùng một nghiệp vụ**.

```ts
const quantities = [2, 1, 3];
const count = quantities.reduce((a, b) => a + b, 0);
// 6

const prices = [199_000, 50_000];
const totalVnd = prices.reduce((a, b) => a + b, 0);
// 249000
```

Hai phép tính giống cấu trúc, nhưng nếu tạo một hàm `moneySum` tổng quát cho tất cả số, dễ đánh đồng các yêu cầu miền. Ngược lại, nếu cần nhiều phép tổng **trên dữ liệu đã kiểm tra** và không có chính sách tiền bổ sung, một `sumBy` hẹp là hợp lý.

## 5. Case study: thiết kế phép lập tổng tiền đơn hàng

Ta sẽ đi từ hàm cụ thể tới helper có khả năng tái sử dụng, rồi xác định giới hạn **không nên tổng quát hóa**.

### 5.1. Mô hình dữ liệu và lỗi

```ts
type LineItem = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Invoice = Readonly<{
  lineCount: number;
  quantity: number;
  totalVnd: number;
}>;

type InvoiceError = Readonly<{
  code: "invalid_quantity" | "invalid_price" | "amount_overflow";
  lineIndex: number;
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

Ở đây số tiền được biểu diễn bằng **số nguyên VND** để tránh làm tròn ở từng phép tính. `number` chỉ biểu diễn chính xác số nguyên trong phạm vi `Number.isSafeInteger`. Nếu nghiệp vụ cần số rất lớn hoặc đơn vị thập phân khác, phải thay mô hình, không chỉ sửa generic của hàm tổng.

### 5.2. Phiên bản cụ thể, đọc được và có kiểm tra

```ts
function calculateInvoice(
  lines: ReadonlyArray<LineItem>,
): Result<Invoice, InvoiceError> {
  let quantity = 0;
  let totalVnd = 0;

  for (const [lineIndex, line] of lines.entries()) {
    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0
    ) {
      return err({ code: "invalid_quantity", lineIndex });
    }

    if (
      !Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0
    ) {
      return err({ code: "invalid_price", lineIndex });
    }

    const lineTotal = line.quantity * line.unitPriceVnd;

    if (
      !Number.isSafeInteger(lineTotal) ||
      !Number.isSafeInteger(totalVnd + lineTotal) ||
      !Number.isSafeInteger(quantity + line.quantity)
    ) {
      return err({ code: "amount_overflow", lineIndex });
    }

    quantity += line.quantity;
    totalVnd += lineTotal;
  }

  return ok({
    lineCount: lines.length,
    quantity,
    totalVnd,
  });
}
```

Ví dụ đầu vào:

```ts
const items: ReadonlyArray<LineItem> = [
  { sku: "BOOK", quantity: 2, unitPriceVnd: 120_000 },
  { sku: "PEN", quantity: 3, unitPriceVnd: 15_000 },
];

calculateInvoice(items);
// ok({ lineCount: 2, quantity: 5, totalVnd: 285000 })

calculateInvoice([]);
// ok({ lineCount: 0, quantity: 0, totalVnd: 0 })
```

**Điểm đáng chú ý:** Vòng lặp dùng accumulator `let` cục bộ, nhưng không sửa `lines` hoặc dữ liệu dùng chung. Trong những giả định về snapshot đầu vào, hàm là một phép biến đổi có kết quả xác định và trạng thái tạm được đóng gói. Tính thuần không đồng nghĩa cấm tuyệt đối mọi phép gán nội bộ.

Tên `calculateInvoice` bộc lộ ý nghĩa. `InvoiceError` lưu loại lỗi và vị trí dòng. Một helper cực kỳ tổng quát chỉ nhận callback cộng số khó bảo toàn các bất biến đó nếu người gọi không tự kiểm tra.

### 5.3. Có nên trích `sumBy` ngay?

Giả sử một báo cáo khác cần lấy tổng số liệu đã được xác thực. Ta có thể trích helper **không mang chính sách validation**:

```ts
function sumBy<T>(
  items: ReadonlyArray<T>,
  select: (item: T) => number,
): number {
  let total = 0;

  for (const item of items) {
    total += select(item);
  }

  return total;
}

const totalQuantities = sumBy(
  items,
  (item) => item.quantity,
);
// 5
```

`sumBy` nhận selector `T → number`, dùng được với nhiều kiểu `T`. Nhưng nó **không tự kiểm tra số nguyên, tràn số, NaN hoặc hiệu ứng của selector**. Không nên thay `calculateInvoice` bằng một vài lời gọi `sumBy` nếu điều đó khiến các điều kiện nghiệp vụ quan trọng bị bỏ quên.

Quyết định tốt hơn là:

- Giữ `calculateInvoice` chịu trách nhiệm về **quy tắc lập hóa đơn**.
- Chỉ dùng `sumBy` ở nơi có **đầu vào đã được kiểm tra** và cần đúng phép cộng đơn giản.
- Nếu thật sự có nhiều phép tính cần cùng chính sách số an toàn, trích một **helper hẹp về safe integer** với kiểu lỗi rõ, không mở rộng thành “tính toán số học vạn năng”.

### 5.4. Vì sao `sumBy` có thể không còn là tối ưu nếu gộp nhiều chỉ số?

Nếu cần cả `lineCount`, `quantity` và `totalVnd`, gọi `sumBy` nhiều lần có thể duyệt mảng nhiều lần, làm phân tán việc kiểm tra lỗi và tạo đầu ra ở nhiều nơi. Một vòng lặp rõ ràng thường tốt hơn ba pass có logic validation khác nhau.

Mục tiêu của “functional design” không phải số lần dùng `reduce`, mà là **cách diễn đạt tính toán có thể kiểm tra và bảo trì**. Một `reduce` thuần hoặc một vòng lặp accumulator cục bộ đều có thể phục vụ mục tiêu ấy.

## 6. Dấu hiệu cho thấy có một abstraction chung thật sự

Hai đoạn mã giống nhau về cú pháp **chưa chắc** nên dùng chung một hàm. Cần xem chúng có:

1. **Cùng lý do thay đổi**: nếu quy tắc chung đổi, các nơi dùng sẽ muốn đổi cùng lúc.
2. **Cùng bất biến**: các trường hợp rỗng, lỗi, đơn vị và thứ tự được xử lý giống nhau.
3. **Cùng mô hình dữ liệu đầu vào/đầu ra** ở mức có thể diễn tả rõ bằng kiểu.
4. **Không phải truyền quá nhiều cờ** để khôi phục các ngoại lệ riêng.
5. **Tên gọi có ý nghĩa chung** và dễ giải thích ở nơi sử dụng.
6. **Bộ kiểm thử chung** có thể xác minh hành vi ở nhiều nơi.

Đôi khi hai đoạn mã hiện tại có cùng 10 dòng vì ngẫu nhiên, nhưng sẽ phát triển khác nhau khi nghiệp vụ đổi. Trích chung ngay khiến chúng bị **liên kết thay đổi** (*coupling*) mà trước đó không có.

### 6.1. Rule of Three là gợi ý, không phải định luật

Một phương pháp thực dụng là:

- Lần đầu: triển khai bài toán đúng và rõ.
- Lần thứ hai: so sánh hai tình huống, nhận diện điểm khác.
- Khi lần thứ ba lặp một **mẫu ổn định**: cân nhắc trích abstraction.

Không cần chờ đúng ba bản sao nếu hai nơi đã dùng cùng một thuật toán phức tạp, có yêu cầu sửa đồng bộ hoặc có tính chất đại số rõ ràng. Ngược lại, ba đoạn giống nhau nhưng có **chính sách khác nhau** có thể nên được giữ riêng.

Câu hỏi tốt hơn số lần lặp là: *“Tôi có thể viết một hợp đồng duy nhất mà mọi nơi sử dụng đều muốn tuân theo không?”*

## 7. Đặt tên theo miền nghiệp vụ trước khi nghĩ tới generic

Các tên `process`, `handle`, `transform`, `execute` ít mang thông tin. Khi chúng xuất hiện với nhiều tham số kiểu và callback lồng nhau, người đọc phải suy ngược từ chi tiết triển khai.

So sánh:

```ts
// Khó đọc nếu không có ngữ cảnh:
const total = process(lines, select, validate, combine, initial);

// Rõ hơn về ý định:
const invoice = calculateInvoice(lines);
```

Nếu cần cấu hình nghiệp vụ, ưu tiên **giá trị cấu hình có tên rõ** thay vì danh sách callback khó đoán:

```ts
type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  standardFeeVnd: number;
}>;

function shippingFee(
  orderTotalVnd: number,
  policy: ShippingPolicy,
): number {
  return orderTotalVnd >= policy.freeThresholdVnd
    ? 0
    : policy.standardFeeVnd;
}
```

Chữ ký này còn cần ranh giới xác thực `policy` và `orderTotalVnd` nếu đến từ nguồn ngoài. Nhưng nó đã làm rõ **các tham số thực sự là quy tắc giao hàng**, thay vì một framework callback cố giải mọi dạng định giá.

### 7.1. Hàm tên miền có thể gọi helper tổng quát bên dưới

Ta không phải chọn một trong hai cực “chỉ hàm nghiệp vụ” hoặc “chỉ thư viện generic”. Có thể xếp lớp:

```text
Mã điều phối nghiệp vụ
        │
        ▼
calculateInvoice / shippingFee / validateCustomer
        │
        ▼
Helper hẹp như sumBy, groupBy, mapResult
        │
        ▼
Array.map / reduce / Map / các phép toán ngôn ngữ
```

Ở mỗi tầng, người đọc chỉ cần biết **hợp đồng của tầng bên dưới**, không phải hiểu toàn bộ cơ chế để đọc logic hiện tại.

## 8. Hàm bậc cao: tách cấu trúc lặp khỏi chính sách khác nhau

**Higher-order function** nhận hoặc trả hàm, giúp chia sẻ **mẫu điều khiển** mà không cố định hành vi riêng. Ví dụ `filter` đã là abstraction ổn định: cơ chế duyệt danh sách là chung, predicate là biến thể.

```ts
type Customer = Readonly<{
  id: string;
  email: string;
  active: boolean;
  verified: boolean;
}>;

const customers: ReadonlyArray<Customer> = [
  { id: "C-1", email: "a@example.test", active: true, verified: true },
  { id: "C-2", email: "b@example.test", active: true, verified: false },
  { id: "C-3", email: "c@example.test", active: false, verified: true },
];

const canReceiveNotice = (c: Customer): boolean =>
  c.active && c.verified;

const recipients = customers
  .filter(canReceiveNotice)
  .map((c) => c.email);

// ["a@example.test"]
```

Ở đây `filter` và `map` là abstractions tổng quát **đã có sẵn**, còn `canReceiveNotice` là **quy tắc nghiệp vụ có tên**. Đây thường là thiết kế tốt hơn việc viết một `selectAndNotifyEligibleCustomers` rất dài hoặc tạo `generalFilteringEngine` mới.

### 8.1. Không nên biến mọi callback thành cấu hình động

Có những biến thể phù hợp với hàm bậc cao:

- `predicate` thay đổi theo nơi lọc.
- `select` thay đổi theo nơi ánh xạ.
- `combine` thực hiện phép gộp có luật rõ.
- `onError` chỉ nên là callback khi **chính sách lỗi thực sự có thể thay thế**.

Nhưng nếu một nghiệp vụ bắt buộc áp dụng cùng một điều kiện bảo mật ở mọi nơi, việc đưa điều kiện đó ra thành callback tùy chọn có thể cho phép người gọi **vô tình hoặc cố ý bỏ qua** bất biến. Tổng quát hóa phải giữ được điều kiện bắt buộc, không biến mọi quy tắc thành option.

## 9. Hợp thành hàm: giản lược dòng dữ liệu nhưng đừng giấu thứ tự

Với `f: A → B` và `g: B → C`, hàm hợp thành `g ∘ f` áp dụng `f` trước, rồi `g`. Một helper `pipe2` có thể làm ý nghĩa từ trái sang phải rõ hơn:

```ts
function pipe2<A, B, C>(
  first: (value: A) => B,
  second: (value: B) => C,
): (value: A) => C {
  return (value) => second(first(value));
}

const trim = (value: string) => value.trim();
const lower = (value: string) => value.toLowerCase();

const normalize = pipe2(trim, lower);

normalize("  HELLO "); // "hello"
```

Đây là abstraction vừa đủ khi có nhiều lần hợp thành hai bước. Tuy nhiên, một hàm `pipe` nhận **số bước bất kỳ, mọi hiệu ứng, mọi kiểu** có thể dẫn tới một hệ kiểu khó đọc hoặc phải dùng `any`.

Ví dụ cách xây quá rộng:

```ts
// Ví dụ cần tránh nếu nó xóa mọi quan hệ kiểu:
function unsafePipe(
  ...steps: Array<(value: any) => any>
): (input: any) => any {
  return (input) =>
    steps.reduce((value, step) => step(value), input);
}

const broken = unsafePipe(
  (n: number) => n + 1,
  (s: string) => s.toUpperCase(),
);

// TypeScript không bảo vệ được mâu thuẫn kiểu ở ranh giới này.
```

Dùng `any` làm mọi callback đều có vẻ khớp kiểu. Nhưng ở runtime, `broken(3)` sẽ ném lỗi khi gọi `toUpperCase` trên số. Generic chỉ có ích nếu nó **bảo toàn quan hệ kiểu**, không phải chỉ khiến chữ ký trông đa hình.

### 9.1. Point-free style chỉ là một lựa chọn biểu đạt

Hai cách viết:

```ts
const codes = customers.map((customer) => customer.id);

const selectId = (customer: Customer): string => customer.id;
const codesWithNamedFunction = customers.map(selectId);
```

đều rõ ràng. `selectId` chỉ đáng trích nếu có tên mang ý nghĩa, tái sử dụng hoặc giúp đọc tốt hơn.

Ngược lại, rút một wrapper kiểu `array.map((text) => parseInt(text, 10))` thành `array.map(parseInt)` là **sai**: `map` truyền thêm `index` làm đối số thứ hai của `parseInt`, bị hiểu thành radix. Vì thế, refactor sang point-free không chỉ là đổi cú pháp; phải kiểm tra **arity**, `this`, đối số phụ và tác dụng phụ.

## 10. Generic type: bảo toàn quan hệ kiểu thay vì xóa ý nghĩa

Một generic tốt diễn đạt quan hệ bất biến giữa kiểu đầu vào và kiểu đầu ra.

```ts
function firstOrNone<T>(
  items: ReadonlyArray<T>,
): T | undefined {
  return items[0];
}

const firstNumber = firstOrNone([10, 20]);
// number | undefined

const firstLabel = firstOrNone(["A", "B"]);
// string | undefined
```

Hàm không cần biết `T` là số hay chuỗi; hành vi lấy phần tử đầu hoàn toàn giống nhau. Kiểu generic ghi được chính xác **đầu ra cùng kiểu với phần tử đầu vào**.

Một dấu hiệu abstraction sai là thay mọi kiểu thành `unknown` và ép kiểu ở nơi dùng:

```ts
function firstUnknown(
  items: ReadonlyArray<unknown>,
): unknown {
  return items[0];
}

// Người gọi phải kiểm tra/ép kiểu để biết ý nghĩa kết quả.
```

Không phải `unknown` luôn xấu: nó rất phù hợp ở **ranh giới dữ liệu chưa tin cậy**. Nhưng nếu hàm đã biết quan hệ kiểu `T → T` mà dùng `unknown`, API đánh mất thông tin không cần thiết.

### 10.1. Generic không thay thế union nghiệp vụ

Một kết quả validation có thể là:

```ts
type ValidationError = Readonly<{
  code: "missing_sku" | "invalid_quantity";
  field: "sku" | "quantity";
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; errors: ReadonlyArray<ValidationError> }>;
```

Ở đây generic `T` được dùng để lưu kiểu giá trị thành công, còn **mã lỗi** vẫn là union chuyên biệt. Việc tạo một type `UniversalResponse<T, E, Context, Meta, Flags>` không cần thiết nếu hiện tại chỉ có một chính sách validation.

## 11. Khi `Option` và `Result` giúp đọc tốt hơn

Không phải chỉ kiểu dữ liệu thường mới rõ ràng. Một abstraction như `Option` hoặc `Result` có thể **đơn giản hóa** khi nó thể hiện một trạng thái thực sự đang lặp lại.

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function mapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => B,
): Result<B, E> {
  return input.ok
    ? { ok: true, value: f(input.value) }
    : input;
}
```

Hợp đồng `mapResult` là biến đổi **chỉ trên nhánh thành công**. Hàm này có thể đáng dùng chung nếu nhiều màn hình/luồng nghiệp vụ có `Result`.

Nhưng nếu một nơi chỉ có một lệnh `if (!result.ok) return result`, viết ra trực tiếp có thể dễ hiểu hơn tạo một helper mới chỉ để thay một dòng. Đừng cố bắt mọi người sử dụng Monad cho mọi chuỗi điều kiện.

### 11.1. Chọn đúng lớp ngữ cảnh, không tự xóa lỗi

Với một thao tác tải dữ liệu:

- `Option<Customer>` nghĩa là có khách hàng hoặc không.
- `Result<Customer, LookupError>` nghĩa là truy vấn thành công hoặc lỗi với nguyên nhân.
- `Result<Option<Customer>, LookupError>` nghĩa là truy vấn có thể lỗi; nếu thành công vẫn có thể không tìm thấy.

Nếu generic hóa bằng cách biến tất cả lỗi thành `none` để giảm số nhánh, người dùng có thể không phân biệt “không tìm thấy” với “không được truy cập”. Mục tiêu là **API dễ đọc nhưng không làm mất thông tin nghiệp vụ**.

### 11.2. Khi nào Functor/Monad là abstraction đúng?

Khi nhiều phép biến đổi cùng ngữ cảnh có các luật và quy tắc ổn định, `map` và `flatMap` giúp tránh mã kiểm tra lỗi lặp lại. Khi chỉ có một hàm trả `Result` và không có chuỗi phụ thuộc, kiểu dữ liệu rõ có thể là đủ.

Đừng tạo một framework đa hình hỗ trợ **mọi cấu trúc F<A>** chỉ vì dự án đang dùng Array và Result. TypeScript không hỗ trợ higher-kinded types trực tiếp như một số ngôn ngữ FP; cấu trúc thư viện tổng quát thường đòi quy ước mã hóa kiểu phức tạp. Chỉ nhận chi phí đó khi có nhu cầu tái sử dụng thực và đội ngũ đã hiểu mô hình.

## 12. Hợp đồng lỗi: điều gì thuộc helper và điều gì thuộc nghiệp vụ?

Cùng một thao tác parse có thể được dùng ở nhiều nơi, nhưng **cách xử lý lỗi** khác nhau:

```ts
function parsePositiveInteger(
  text: string,
): number | undefined {
  if (!/^[1-9][0-9]*$/.test(text)) return undefined;

  const value = Number(text);
  return Number.isSafeInteger(value)
    ? value
    : undefined;
}
```

Helper này diễn tả đúng một việc: parse chuỗi số nguyên dương theo chính sách ký tự và giới hạn số. Nó không tự quyết định:

- Lỗi này hiển thị cho người dùng bằng ngôn ngữ nào.
- Có cần dừng cả lô dữ liệu hay thu mọi lỗi.
- Dòng CSV nào đang sai.
- HTTP response có status code gì.
- Có nên retry hay không.

Những điều đó thuộc lớp nghiệp vụ hoặc ranh giới ứng dụng. Nếu đưa tất cả vào helper bằng `onInvalid`, `retry`, `httpCode`, `rowIndex` và `localize`, API sẽ trộn **parse** với **điều phối và trình bày lỗi**.

### 12.1. Giữ lỗi có cấu trúc

```ts
type FieldError = Readonly<{
  field: "quantity";
  code: "invalid_positive_integer";
}>;

function validateQuantity(
  text: string,
): Result<number, FieldError> {
  const parsed = parsePositiveInteger(text);

  return parsed === undefined
    ? { ok: false, error: {
        field: "quantity",
        code: "invalid_positive_integer",
      } }
    : { ok: true, value: parsed };
}
```

`parsePositiveInteger` có thể là helper chung, `validateQuantity` mang tên nghiệp vụ và lỗi có trường. Hai tầng được tách để tránh việc một thay đổi UI phải sửa cả thuật toán parse.

## 13. Cấu hình có ích khi biến thể thật sự độc lập

Configuration có thể đúng khi nhiều sản phẩm cùng dùng một thuật toán nhưng khác một vài tham số có ý nghĩa rõ.

Ví dụ chính sách giao hàng:

```ts
type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  standardFeeVnd: number;
}>;

const standardPolicy: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
};

const promotionPolicy: ShippingPolicy = {
  freeThresholdVnd: 250_000,
  standardFeeVnd: 20_000,
};

shippingFee(300_000, standardPolicy);  // 30000
shippingFee(300_000, promotionPolicy); // 0
```

Đây là cấu hình có **hai biến thể rõ**, không cần callback hoặc if rải rác. Song cần bảo đảm policy được kiểm tra và là một **snapshot ổn định**. Nếu đọc policy từ cấu hình mutable toàn cục, một phép tính báo giá có thể thay đổi giữa các bước.

### 13.1. Khi cờ làm abstraction suy yếu

Nếu có:

```ts
type ShippingOptions = Readonly<{
  allowFree?: boolean;
  forceStandard?: boolean;
  ignoreThreshold?: boolean;
  specialCustomer?: boolean;
  legacyMode?: boolean;
}>;
```

thì trước khi thêm cờ mới, hãy hỏi:

- Có tổ hợp cờ nào vô nghĩa hoặc mâu thuẫn?
- Có bao nhiêu tổ hợp thực sự được dùng?
- Độ ưu tiên giữa các cờ có được thể hiện bằng kiểu không?
- Những biến thể có nên là **những chính sách có tên khác nhau**?

Nhiều lựa chọn Boolean thường tạo một không gian trạng thái lớn khó kiểm thử. Khi chỉ có hai hoặc ba loại hành vi thực, một **discriminated union** có thể rõ hơn:

```ts
type ShippingMethod =
  | Readonly<{ kind: "standard"; feeVnd: number }>
  | Readonly<{ kind: "free" }>;

function feeByMethod(method: ShippingMethod): number {
  return method.kind === "free" ? 0 : method.feeVnd;
}
```

Cách này khiến những trạng thái không hợp lệ khó được biểu diễn hơn. Đổi lại, nó không tự giải mọi trường hợp mở rộng tương lai; nên chọn union dựa trên những lựa chọn thực sự đã có.

## 14. Thiết kế theo trục thay đổi, không theo hình dạng cú pháp

Hai hàm cùng dùng `reduce` có thể không nên hợp nhất nếu **lý do thay đổi** khác nhau.

Ví dụ:

```ts
const countProducts = (products: ReadonlyArray<unknown>) =>
  products.length;

const totalStock = (
  products: ReadonlyArray<{ stock: number }>,
): number =>
  products.reduce((acc, product) => acc + product.stock, 0);
```

Cả hai có thể được viết bằng `reduce`, nhưng `countProducts` vốn chỉ cần `length`. Nếu tạo một hàm `aggregateProducts` với callback tùy biến và tham số seed cho cả hai, người đọc phải theo dõi một abstraction không cần thiết chỉ để đếm phần tử.

Ngược lại, ba hàm đều thực hiện cùng quy tắc **kiểm tra và chuyển mã bưu chính**, nhưng mỗi nơi sao chép regex, parse và lỗi, là ứng viên trích helper tốt: tất cả cùng thay đổi khi quy tắc xác thực đổi.

### 14.1. Tránh abstraction dựa trên “trùng vài dòng”

Câu hỏi thiết kế không phải “tôi có thể trích mã giống nhau không?” mà là:

> “Nếu hành vi này đổi, các nơi sử dụng có muốn đổi **theo cùng một quyết định** không?”

Nếu câu trả lời là không, việc giữ hai hàm ngắn và có tên riêng có thể giảm coupling.

## 15. Mức trừu tượng vừa đủ trong xử lý bất đồng bộ

Trong ứng dụng thật, nhiều tác vụ có I/O: gọi HTTP, đọc DB, ghi sự kiện. Một abstraction tổng quát hóa mọi thao tác có hiệu ứng thường tạo khó khăn nếu nó không nói rõ **thứ tự, lỗi, retry và hủy**.

### 15.1. Giữ lõi tính toán độc lập với repository

```ts
type Repository = Readonly<{
  loadItems: (orderId: string) =>
    Promise<ReadonlyArray<LineItem>>;
}>;

async function createInvoiceFromRepository(
  orderId: string,
  repository: Repository,
): Promise<Result<Invoice, InvoiceError>> {
  const lines = await repository.loadItems(orderId);
  return calculateInvoice(lines);
}
```

`calculateInvoice` là phép biến đổi trên snapshot. `createInvoiceFromRepository` chứa tác dụng phụ vì gọi repository, và **có thể khiến Promise bị reject** nếu nạp dữ liệu thất bại. Điều đó **chưa được** biểu diễn trong `InvoiceError`. Một ứng dụng thật phải chọn có chuẩn hóa lỗi hạ tầng thành `Result` hay để exception đi lên một tầng bắt lỗi riêng.

Thay vì thiết kế ngay một `UniversalEffectRunner`, hãy mô tả chính xác nhu cầu:

- Có cần retry lỗi mạng nào?
- Có cần timeout?
- Có bắt buộc giữ thứ tự đơn hàng?
- Có cần idempotency khi ghi dữ liệu?
- Lỗi nghiệp vụ và lỗi hạ tầng có kênh khác nhau không?

Chỉ khi nhiều luồng có cùng chính sách ổn định mới đáng trích một công cụ điều phối dùng chung.

### 15.2. `Promise.all` không phải abstraction thay được mọi vòng lặp

Nếu các tác vụ **độc lập**, `Promise.all` có thể rút thời gian chờ bằng cách chạy đồng thời. Nhưng nó khởi động các tác vụ đã được tạo, không tự hủy tác vụ khác khi có lỗi và có thể làm tăng tải đột ngột.

Nếu bước sau phụ thuộc dữ liệu trước, chuỗi `await` tuần tự có thể là hợp đồng đúng hơn. Nếu cần giới hạn đồng thời, một scheduler hoặc helper có điều kiện cụ thể có thể cần thiết, nhưng không nên thêm một engine song song khi hiện chỉ có ba request nhỏ và không có nhu cầu.

**Độ tổng quát không thể bù cho việc chọn sai ngữ nghĩa thực thi.**

## 16. Tái sử dụng qua module: ưu tiên hợp đồng ổn định

Một helper trong cùng file có thể được thay đổi dễ dàng cùng người gọi. Khi đưa nó vào thư viện chung và nhiều nhóm dùng, **chi phí thay đổi API tăng lên**.

Trước khi biến một hàm thành public API, xem xét:

- Tên và mô tả có độc lập với một màn hình cụ thể không?
- Các trường hợp biên có được định nghĩa không?
- Chính sách lỗi, giá trị rỗng và thứ tự đầu ra có rõ không?
- Generic có giữ được kiểu, hay cần ép kiểu ở mọi nơi gọi?
- Tính tương thích khi nâng phiên bản sẽ ra sao?
- Những nhu cầu mới có làm hỏng giao diện cũ không?
- Có test luật/contract test bảo vệ các bất biến không?

Một abstraction **chưa ổn định** thường nên ở gần nơi sử dụng trước, để nhóm phát triển quan sát cách nó thay đổi.

### 16.1. Tầng công khai và tầng riêng

```text
Ứng dụng bán hàng
   ├── calculateInvoice()       [nghiệp vụ, công khai cho module]
   ├── validateQuantity()       [nghiệp vụ, công khai khi cần]
   └── sumBy()                  [helper nội bộ, chỉ chia sẻ nếu cần]

Thư viện tiện ích chung
   ├── map / filter              [dùng API chuẩn]
   └── các helper đã ổn định     [có hợp đồng & test]
```

Đặt một helper vào shared library quá sớm có thể tạo sự phụ thuộc hai chiều về quy tắc thay đổi: sửa một nơi khiến nhiều module khác phải cùng điều chỉnh. **Không nhất thiết trích mọi helper thành package riêng**.

## 17. Độ đọc được: người gọi có thấy được dòng dữ liệu không?

Một cách đánh giá abstraction là nhìn vào **nơi sử dụng**, không chỉ nơi định nghĩa.

Câu hỏi kiểm tra:

1. Đọc một câu lệnh, có đoán đúng đầu vào và đầu ra không?
2. Có cần mở năm file để tìm logic thực sự không?
3. Có tên nào biểu thị **ý định nghiệp vụ** không?
4. Lỗi nào có thể xảy ra và sẽ hiển thị ở đâu?
5. Kiểu có giúp IDE phát hiện kết nối sai giữa các bước không?
6. Khi debug, có biết callback nào chạy trước không?
7. Test có thể gọi lõi tính toán không cần mạng/DB không?

### 17.1. Đôi khi hai dòng tường minh hơn một helper bí ẩn

```ts
const eligible = customers.filter(canReceiveNotice);
const emails = eligible.map((customer) => customer.email);
```

Cách viết này có thể rõ hơn:

```ts
const emails = selectRecipients(customers, strategy);
```

nếu `strategy` ẩn nhiều hành vi và người đọc không biết chính sách mặc định. Ngược lại, nếu `selectRecipients` là **một quy tắc nghiệp vụ ổn định** được dùng nhiều nơi, tên đó có thể rõ hơn việc mỗi nơi tự viết lại các bước lọc và ánh xạ.

Không thể đánh giá độ rõ chỉ bằng **số dòng code**.

### 17.2. Đừng làm rơi kiểu ở ranh giới API

Khi một helper chung trả `unknown` hoặc `any`, người gọi có thể phải kiểm tra/ép kiểu lại. Điều này chuyển gánh nặng từ nơi định nghĩa sang mọi nơi sử dụng. Một helper chỉ thực sự dễ dùng khi **kiểu trả về phản ánh đúng quan hệ với kiểu đầu vào**.

## 18. Tính thuần là ràng buộc thiết kế, không phải lý do tạo framework

Pure function giúp tách phụ thuộc bên ngoài, test bằng dữ liệu cố định và suy luận về hợp thành. Nhưng người viết code có thể **đảm bảo giao diện thuần** mà vẫn dùng vòng lặp và đột biến cục bộ.

```ts
function uniqueStrings(
  input: ReadonlyArray<string>,
): ReadonlyArray<string> {
  const seen = new Set<string>();
  const output: string[] = [];

  for (const value of input) {
    if (seen.has(value)) continue;

    seen.add(value);
    output.push(value);
  }

  return output;
}
```

`Set` và mảng output là trạng thái cục bộ do hàm sở hữu, không sửa input. Với mảng chuỗi ổn định, kết quả là phép biến đổi giá trị xác định, giữ thứ tự xuất hiện đầu tiên. Không cần xây một `StateMonadSetTransformer` chỉ để đảm bảo rằng thuật toán là FP.

Ngược lại, nếu hàm dùng `Set` ở module scope để ghi nhớ các giá trị qua nhiều lời gọi, nó thay đổi hợp đồng: kết quả có thể phụ thuộc lịch sử chạy.

### 18.1. Đặt giới hạn hiệu ứng ở ranh giới

Một thiết kế nhiều tầng thường rõ:

```text
API / UI / Repository (I/O, thời gian, mạng)
                 │
                 ▼
Chuyển dữ liệu không tin cậy thành kiểu hợp lệ
                 │
                 ▼
Hàm nghiệp vụ thuần có tên rõ
                 │
                 ▼
Helper phù hợp, nếu thật sự cần
                 │
                 ▼
Kết quả hoặc lỗi có cấu trúc
                 │
                 ▼
Điều phối hiệu ứng của ứng dụng
```

Đây là tư duy **functional core, imperative shell**. Nó tập trung vào **ranh giới** thay vì ép toàn bộ mã của dự án phải trông như chuỗi combinator.

## 19. Thời điểm đánh giá và nhu cầu tối ưu thực tế

Đánh giá lười có thể giảm công việc khi chỉ cần một phần kết quả; nhưng không nên thêm generator hoặc lazy sequence chỉ vì muốn abstraction linh hoạt hơn.

### 19.1. Eager rõ ràng khi dữ liệu nhỏ

```ts
const firstThreeActive = customers
  .filter((customer) => customer.active)
  .slice(0, 3);
```

`filter` duyệt hết mảng và tạo mảng trung gian trước khi `slice` lấy ba phần tử. Với danh sách nhỏ, mã này đơn giản và dễ đọc.

Nếu dữ liệu có hàng triệu phần tử và người dùng chỉ cần ba kết quả đầu tiên, có thể viết một vòng lặp dừng sớm:

```ts
function takeFirstActive(
  input: ReadonlyArray<Customer>,
  limit: number,
): ReadonlyArray<Customer> {
  if (!Number.isSafeInteger(limit) || limit <= 0) return [];

  const result: Customer[] = [];

  for (const customer of input) {
    if (!customer.active) continue;

    result.push(customer);
    if (result.length === limit) break;
  }

  return result;
}
```

Cả hai cho cùng nội dung khi `limit = 3` đối với mảng thông thường có callback thuần, nhưng thực hiện công việc khác. Ta chỉ cần trích `takeFirstActive` khi nhu cầu dừng sớm có ý nghĩa; không cần trước tiên xây một `LazyTransducerEngine` hỗ trợ mọi toán tử.

### 19.2. Đổi lấy hiệu năng phải bảo toàn ngữ nghĩa

Tối ưu một pipeline có thể thay đổi:

- Số lần duyệt và số mảng trung gian.
- Thời điểm callback được gọi.
- Thứ tự tác dụng phụ nếu callback không thuần.
- Điểm phát sinh ngoại lệ.
- Số phần tử được xử lý trước khi dừng.

Với hàm thuần có kết thúc, nhiều phép biến đổi có thể hợp thành an toàn. Với getter, I/O, random hoặc mutation chia sẻ, phép viết lại có thể làm thay đổi hành vi. **Luật đại số phải được áp trong đúng mô hình quan sát**.

## 20. Quy trình refactor từ cụ thể sang tổng quát

Một chu kỳ refactor thực dụng:

### Bước 1 — Viết hàm cụ thể đúng nghiệp vụ

Đặt tên từ hành động thực và kiểu đầu ra mong đợi. Xác định trường hợp rỗng, lỗi, đơn vị và thứ tự.

### Bước 2 — Đưa tác dụng phụ ra ranh giới

Truyền dữ liệu đã xác thực hoặc repository dưới dạng tham số. Tách các bước quyết định có thể test độc lập.

### Bước 3 — Nhận diện phần thật sự trùng

So sánh **invariant**, kiểu, lỗi, và lý do thay đổi; không chỉ so sánh cấu trúc cú pháp.

### Bước 4 — Trích helper nhỏ nhất

Trích logic chung **không yêu cầu thêm cờ** chỉ để giữ hành vi hiện tại. Nếu helper cần nhiều tham số để dùng đúng, cân nhắc giữ hai hàm cụ thể.

### Bước 5 — Giữ wrapper nghiệp vụ ở bên ngoài

Khi helper chung đã có, các hàm theo nghiệp vụ vẫn nên tồn tại nếu tên của chúng giúp nơi sử dụng thể hiện ý định.

### Bước 6 — Kiểm thử bảo toàn hợp đồng

Kiểm tra kết quả, lỗi, thứ tự, trạng thái đầu vào, số phần tử, tính xác định và các trường hợp biên. Không xem compile thành công là bằng chứng đủ cho một phép refactor.

### Bước 7 — Đo lợi ích và chấp nhận quay lại

Nếu API trở nên khó dùng, phải ép kiểu nhiều hơn, hoặc mỗi nhu cầu thêm một cờ, có thể **giảm mức trừu tượng**. Abstraction là một quyết định có thể đảo ngược, không phải thành tựu cần giữ bằng mọi giá.

## 21. Kiểm thử gì khi đưa logic vào abstraction chung?

Một helper tổng quát có thể làm một lỗi xuất hiện ở nhiều nơi, nên cần **contract test** và ví dụ đại diện.

### 21.1. Kiểm thử hành vi của hàm nghiệp vụ

Với `calculateInvoice`, ít nhất kiểm tra:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai dòng mẫu hợp lệ | `ok({ lineCount: 2, quantity: 5, totalVnd: 285000 })` |
| Danh sách rỗng | `ok({ lineCount: 0, quantity: 0, totalVnd: 0 })` |
| Số lượng bằng 0 hoặc âm | `err` với `invalid_quantity` và đúng chỉ số dòng |
| Giá âm hoặc không phải số nguyên an toàn | `err` với `invalid_price` |
| Tích hay tổng vượt số nguyên an toàn | `err` với `amount_overflow` |
| Đầu vào có thể đọc lại sau hàm | Không bị sửa bởi hàm |

Nên dùng so sánh nội dung (**deep equality**) cho các object `Result`. Hai object có cùng trường/giá trị có thể khác identity `Object.is`.

### 21.2. Kiểm thử `sumBy` như helper giới hạn

Với các phần tử hợp lệ, kiểm tra:

```ts
sumBy([], (n: number) => n); // 0
sumBy([1, 2, 3], (n) => n);  // 6

sumBy(
  [{ score: 2 }, { score: 5 }],
  (item) => item.score,
); // 7
```

Nhưng đừng ghi một test giả như “`sumBy` luôn trả số nguyên an toàn”, vì helper đã **không cam kết** như vậy. Nếu cần bất biến đó, API phải được bổ sung chính sách trước khi test.

### 21.3. Kiểm thử luật ở mức abstraction

Với helper Functor hoặc Monad, các luật như identity, composition, left/right identity và associativity là căn cứ kiểm thử quan trọng. Với helper `sumBy`, có thể kiểm tra phép tách lô khi điều kiện số học cho phép:

```text
sumBy(A ++ B, f)
    =
sumBy(A, f) + sumBy(B, f)
```

Đẳng thức toán học này đúng khi phép cộng kết hợp trong miền giá trị được chọn; với số dấu phẩy động `number` có thể bị sai do làm tròn, `NaN` hoặc `Infinity`. Do đó, khi viết property-based test phải xác định **miền đầu vào** và mức tương đương cho phép.

Luật không phải vật trang trí: nó chỉ có ý nghĩa khi được **bảo đảm bởi implementation và điều kiện đầu vào**.

## 22. Bảng quyết định: trích hay chưa trích?

| Câu hỏi | Tín hiệu nên trích | Tín hiệu nên giữ cụ thể |
| --- | --- | --- |
| Nhu cầu tái sử dụng? | Nhiều nơi thật sự dùng cùng hợp đồng | Chỉ một chỗ, biến thể khác mới chỉ dự đoán |
| Chính sách nghiệp vụ? | Giống nhau và thay đổi cùng nhau | Lỗi, làm tròn, bảo mật hoặc thứ tự khác |
| Độ rõ nơi sử dụng? | Tên helper nói được ý định chung | Phải mở triển khai mới hiểu |
| Kiểu dữ liệu? | Generic giữ được quan hệ kiểu | Cần `any`, ép kiểu, union khó kiểm soát |
| Tác dụng phụ? | Có ranh giới tách biệt | Callback ẩn I/O, retry, thời gian |
| Kiểm thử? | Có contract test chung | Mỗi nơi cần quy tắc kiểm thử khác |
| Hiệu năng? | Có đo lợi ích đáng kể | Chỉ “có thể tối ưu sau này” |
| Chi phí bảo trì? | Giảm số nơi phải sửa | Tăng cờ, tầng và dependency |

Đây là công cụ suy luận, không phải bảng chấm điểm máy móc. Ví dụ, một helper giải quyết vấn đề bảo mật phức tạp có thể xứng đáng trích dù chỉ có hai nơi dùng. Một hàm tổng quát đủ ngắn và an toàn có thể hữu ích ngay lần đầu nếu nó là **một phép toán ngôn ngữ tự nhiên** mà người đọc đã quen.

## 23. Những dấu hiệu cảnh báo thường gặp

### 23.1. “Chúng ta có thể sẽ cần” là lý do duy nhất

Nhu cầu tương lai không chắc chắn; mỗi lớp cấu hình mới phải được bảo trì ngay. Ghi nhận khả năng mở rộng, nhưng ưu tiên triển khai một đường đi rõ và có test để sau này mở rộng an toàn.

### 23.2. Tên chung che mất luật nghiệp vụ

`execute`, `handle` và `process` không nói được input cần hợp lệ ra sao. Nếu người gọi không hiểu tác dụng chỉ từ hợp đồng, hãy cân nhắc khôi phục tên nghiệp vụ.

### 23.3. Generic xóa kiểm tra kiểu

`any` giúp compile qua rất nhiều trường hợp, nhưng làm mất đúng lợi ích của TypeScript. Hãy giữ quan hệ kiểu nếu thật sự dùng generic; nếu không, hạ mức tổng quát.

### 23.4. Một cờ mới cho mỗi biến thể mới

Nhiều Boolean làm tăng số trạng thái kết hợp, gây điều kiện lồng và test bùng nổ. Dùng các hàm chuyên biệt, union có phân biệt hoặc cấu hình nhỏ đã xác thực khi thích hợp.

### 23.5. Thư viện chung chứa nhiều phụ thuộc ứng dụng

Một helper chung cần biết HTTP status, giao diện UI, repository, timezone, logging và policy riêng sẽ rất khó tái sử dụng. Cần tách phần lõi thuật toán khỏi lớp điều phối.

### 23.6. Tối ưu hóa phá luật nhưng không có test

Một pipeline dùng callback có hiệu ứng được gộp `map` hoặc đổi thứ tự có thể tạo số lần gọi khác. Nếu phải giữ hiệu ứng, hãy định nghĩa thứ tự và kiểm thử trước khi refactor.

### 23.7. Cố gắng xóa mọi biểu thức cụ thể

Một đoạn như `orders.filter(isPaid)` thường dễ đọc hơn bộ máy policy nhiều tầng. Các hàm nhỏ đã rõ không phải “nợ kỹ thuật” cần che ngay.

## 24. Bài tập tình huống

### Bài 1 — Tên miền hay generic?

Ứng dụng chỉ có một nơi cần tính `eligibleForFreeShipping(totalVnd)`. Một đồng nghiệp đề xuất tạo `createThresholdPredicate<T>` với các callback chuyển đổi kiểu, compare và lỗi. Hãy đánh giá:

- Loại biến thể nào đã tồn tại?
- Có thể biểu diễn bằng một tham số `thresholdVnd` không?
- Có gì khiến abstraction tổng quát giảm độ đọc được?
- Khi nào việc trích một helper threshold thật sự hợp lý?

### Bài 2 — Tìm phần thật sự chung

Ba màn hình đều cộng số, nhưng một màn hình cộng số lượng, một màn hình cộng VND đã kiểm tra và một màn hình cộng số đo thập phân. Hãy xác định phần có thể đưa vào `sumBy`, phần nào cần validation/làm tròn riêng và tại sao không nên lấy một kiểu tiền làm mặc định cho mọi phép cộng.

### Bài 3 — Refactor không đổi lỗi

Viết một phiên bản `calculateInvoice` dùng `reduce` với `Result` accumulator. So sánh với vòng lặp `for...of` trong bài:

- Phiên bản nào dễ đọc hơn?
- Lỗi ở dòng đầu có khiến `reduce` ngừng gọi callback trên các phần tử sau không?
- Các bất biến số học có được bảo toàn không?
- Có sửa mảng nguồn hoặc trạng thái toàn cục không?

Gợi ý: `Array.reduce` tiếp tục duyệt mảng, kể cả khi reducer chỉ truyền tiếp `Result.err`. Vòng lặp `for...of` có thể `return` ngay khi lỗi, tránh xử lý các phần tử sau.

### Bài 4 — Lỗi do ép kiểu

Đoạn `unsafePipe` kết nối callback trả số với callback cần chuỗi. Hãy viết `pipe2` có generic `<A,B,C>` và chứng minh TypeScript báo lỗi cho cách ghép không khớp kiểu.

### Bài 5 — Có nên đổi `map(parseInt)`?

So sánh `["10", "10"].map(parseInt)` với `["10", "10"].map(x => parseInt(x, 10))`. Giải thích vì sao một phép rút wrapper có thể phá hành vi do `map` truyền tham số `index`.

### Bài 6 — Một công cụ chung cho xác thực và thông báo lỗi?

Nhóm phát triển muốn chuyển hàm `parsePositiveInteger` thành helper có callback cho UI, HTTP và logging. Hãy tách thành:

1. Hàm parse thuần.
2. Hàm validate theo miền với mã lỗi.
3. Lớp trình bày hoặc điều phối hiệu ứng.

Nêu rõ lợi ích kiểm thử của cách chia này.

### Bài 7 — Tính lười hay vòng lặp dừng sớm?

Cần lấy ba khách hàng đầu tiên đang hoạt động từ một triệu bản ghi. So sánh `filter(...).slice(0,3)` với `takeFirstActive`. Những dữ liệu đo đạc nào cần có trước khi xây một framework lazy stream?

### Bài 8 — Lựa chọn cấu trúc lỗi

Một endpoint tìm khách hàng có thể không thấy bản ghi, bị từ chối quyền hoặc gặp lỗi mạng. Hãy thiết kế kiểu kết quả dùng `Option` và `Result` phù hợp. Vì sao không nên làm đơn giản API bằng cách đổi mọi trường hợp thành `undefined`?

### Bài 9 — Kiểm thử một abstraction `groupBy`

Đội ngũ trích `groupBy<T,K>` dùng `Map`. Hãy làm rõ:

- Định nghĩa bằng nhau cho khóa `K`.
- Giữ thứ tự phần tử trong từng nhóm không?
- Trường hợp khóa trùng được xử lý thế nào?
- Trả `Map` mutable hay snapshot dữ liệu?
- Có được dùng callback có I/O không?

Chỉ sau khi hợp đồng rõ, hãy quyết định helper đó có phù hợp với tất cả nơi gọi không.

### Bài 10 — Quyết định public API

Một helper `sumBy` hiện dùng trong hai file. Có nên chuyển nó sang package chung cho toàn công ty ngay không? Hãy nêu bằng chứng về độ ổn định, nhu cầu tái sử dụng, giới hạn miền số, khả năng giữ kiểu và trách nhiệm phiên bản cần có trước quyết định.

## 25. Câu hỏi tự đánh giá

1. “Tổng quát” và “dễ đọc” có phải hai tính chất luôn tăng cùng nhau không?
2. Tại sao hai đoạn code giống nhau chưa đủ để kết luận nên trích helper?
3. Khi nào một hàm nghiệp vụ cụ thể lại là abstraction tốt?
4. `sumBy` có nên tự kiểm tra mọi quy tắc tiền tệ không? Vì sao?
5. Một generic tốt nên giữ quan hệ kiểu nào giữa đầu vào và đầu ra?
6. Khi nào dùng `unknown` là phù hợp, và khi nào nó làm mất thông tin không cần thiết?
7. Tại sao nhiều cờ Boolean có thể làm tăng độ phức tạp của một API?
8. Trích helper theo hình dạng cú pháp khác gì trích theo lý do thay đổi?
9. Vì sao `map` và `filter` thường là những abstractions tốt để tái sử dụng?
10. Tác dụng phụ ẩn trong callback có thể làm sai phép gộp pipeline như thế nào?
11. Khi nào nên chọn vòng lặp dừng sớm thay vì dựng một lazy abstraction?
12. Vì sao `Result<Option<A>,E>` có thể biểu diễn ngữ nghĩa rõ hơn `A | undefined`?
13. Điều gì cần được kiểm thử khi chuyển một hàm cụ thể sang helper chung?
14. Khi nào không nên đưa helper nội bộ vào shared library?
15. Tại sao một phép tính sử dụng biến cục bộ có thể vẫn có giao diện thuần?
16. Hai điều kiện nào quan trọng nhất để giữ ranh giới I/O tách khỏi functional core?
17. Vì sao luật Monad về tính kết hợp không cho phép đảo thứ tự nghiệp vụ?
18. Bạn sẽ làm gì nếu một abstraction mỗi tháng phải nhận thêm một tham số mới?
19. Khi nào việc chấp nhận vài dòng trùng có thể tốt hơn một cấu trúc tổng quát?
20. Phép đo nào cho thấy một abstraction đã cải thiện việc bảo trì, không chỉ giảm số dòng?

## 26. Tổng kết: thiết kế vừa đủ, mở rộng có bằng chứng

Có thể tóm tắt tiến trình chọn abstraction:

```text
Nhu cầu cụ thể, kiểu và lỗi rõ
             │
             ▼
Hàm nghiệp vụ thuần, có tên có nghĩa
             │
             ▼
Đã quan sát sự lặp lại của hợp đồng?
       ┌─────┴─────┐
      Không        Có
       │           │
       ▼           ▼
   Giữ cụ thể   Trích helper hẹp
                   │
                   ▼
          Có nhiều cấu trúc dùng
          chung luật và thực sự cần?
             ┌─────┴─────┐
            Không        Có
             │           │
             ▼           ▼
        Giữ helper    Xem xét generic,
        dễ đọc        HOF hoặc thư viện FP
```

**Tính tổng quát có giá trị khi nó làm cho những nhu cầu thật sự khác nhau được biểu diễn bằng một hợp đồng chung đơn giản hơn.** Nếu nó buộc người đọc phải học một mini-framework, ép kiểu ở nơi gọi hoặc lần theo nhiều lớp cấu hình để hiểu một quy tắc nhỏ, có thể mức trừu tượng đã vượt quá nhu cầu.

Trong Functional Programming, các công cụ như `map`, `reduce`, `compose`, `Option`, `Result`, Functor và Monad hỗ trợ ta **suy luận về phép biến đổi, thứ tự và hiệu ứng**. Chúng không thay thế việc hiểu nghiệp vụ, xác định dữ liệu và kiểm tra điều kiện. Một thiết kế tốt có thể kết hợp **hàm miền cụ thể**, **helper tổng quát hẹp**, **dữ liệu bất biến**, và **đột biến cục bộ có đóng gói**, trong khi các tác dụng phụ được quản lý ở ranh giới.

Năng lực cần đạt là biết **khi nào nên trích, khi nào nên giữ riêng và khi nào nên giảm độ tổng quát**. Hãy bắt đầu từ chương trình dễ đọc và đúng hôm nay; để những biến thể thực tế cùng các phép kiểm thử dẫn đường cho abstraction của ngày mai.
