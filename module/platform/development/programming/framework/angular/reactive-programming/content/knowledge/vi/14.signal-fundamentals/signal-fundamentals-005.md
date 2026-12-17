# Phân biệt đọc Signal với gọi hàm thông thường

## 1. Cùng cú pháp `()`, khác hợp đồng phản ứng

Trong Angular, hai biểu thức sau trông gần như giống nhau:

```ts
import { signal } from '@angular/core';

const quantity = signal(2);

function getCurrentQuantity(): number {
  return quantity();
}

quantity();           // Đọc Signal.
getCurrentQuantity(); // Gọi một hàm thông thường.
```

Cả hai đều là **lời gọi hàm trong JavaScript**. Tuy nhiên, `quantity()` mang một ý nghĩa bổ sung: nó **đọc giá trị của một nút trạng thái phản ứng** (*reactive state node*). Nếu thao tác đọc diễn ra trong một ngữ cảnh mà Angular đang theo dõi phụ thuộc, Angular có thể ghi nhận rằng ngữ cảnh ấy phụ thuộc vào `quantity`. Lần thay đổi phù hợp sau đó có thể làm kết quả dẫn xuất mất hiệu lực hoặc khiến view cần được kiểm tra lại.

Ngược lại, một hàm JavaScript thông thường không tự cung cấp hợp đồng như “giá trị nào đã thay đổi” hoặc “kết quả cần được tính lại khi nào”. Hàm có thể lấy dữ liệu từ Signal, biến thường, `Date.now()`, đối tượng bên ngoài hoặc thực hiện tác dụng phụ; Angular không mặc nhiên hiểu mọi nguồn dữ liệu ấy.

**Điểm quan trọng:** không nên khẳng định “hàm thông thường thì không thể reactive”. Nếu một hàm bình thường gọi `quantity()` **đồng bộ bên trong một `computed` hoặc template đang được Angular theo dõi**, việc đọc Signal bên trong hàm ấy vẫn có thể trở thành phụ thuộc của ngữ cảnh hiện tại. Angular theo dõi **lần đọc Signal thực tế**, không yêu cầu mọi hàm trung gian phải là `computed`.

Trong chương **Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**, bài này là nền tảng để tổ chức trạng thái đồng bộ bằng `signal`, `computed`, `effect`, phối hợp với RxJS cho dữ liệu bất đồng bộ, quản lý vòng đời và kiểm thử các chuyển đổi trạng thái. Nó giúp tránh hai lỗi trái ngược: gọi hàm tốn chi phí tính lại không cần thiết và tưởng rằng cứ gọi `mySignal()` ở bất kỳ đâu là Angular sẽ tự đăng ký một cơ chế chạy lại code.

**Mục tiêu học tập:**

1. Giải thích `signal()` là API tạo trạng thái, còn `mySignal()` là thao tác đọc giá trị.
2. Phân biệt đọc một giá trị tức thời với việc **thiết lập phụ thuộc được theo dõi** trong `computed`, `effect` và template.
3. Phân biệt hàm thường tính lại khi được gọi với `computed` tính lười (*lazy*), ghi nhớ kết quả (*memoized*) và tự đánh dấu cần tính lại khi phụ thuộc thay đổi.
4. Hiểu phụ thuộc động, kiểm soát bình đẳng giá trị và lý do không sửa trực tiếp object/array bên trong Signal.
5. Biết khi nào chọn `computed`, hàm thường, `effect`, RxJS Observable, hoặc NgRx selector.
6. Kiểm thử số lần tính toán, thay đổi phụ thuộc và việc Angular render cập nhật đúng trạng thái.

## 2. Signal là gì và “đọc” thực chất làm điều gì?

`signal(initialValue)` tạo một **WritableSignal** có giá trị hiện hành. Khi gọi Signal như hàm không đối số, ta lấy giá trị hiện tại:

```ts
import { signal } from '@angular/core';

const count = signal(1);

console.log(count()); // 1: đọc giá trị hiện hành

count.set(3);         // Ghi giá trị mới vào WritableSignal
console.log(count()); // 3

count.update(previous => previous + 2);
console.log(count()); // 5
```

Trong ví dụ trên:

- `signal(1)` là **hàm tạo Signal** với giá trị khởi tạo bằng 1.
- `count()` là **hàm đọc Signal**; không tự ghi và không tự tăng giá trị.
- `count.set(value)` ghi giá trị mới.
- `count.update(fn)` tính giá trị mới từ giá trị trước.

Một `computed(...)` cũng tạo ra Signal có thể đọc bằng `()`, nhưng là **Signal dẫn xuất chỉ đọc**: kết quả được tính từ các dependency; consumer không gọi `set()` hay `update()` trực tiếp lên computed Signal.

```ts
import { computed, signal } from '@angular/core';

const price = signal(120_000);
const quantity = signal(2);

const total = computed(() => price() * quantity());

console.log(total()); // 240000
quantity.set(3);
console.log(total()); // 360000

// total.set(0); // Không hợp lệ: computed là Signal chỉ đọc.
```

### Đọc Signal không giống subscribe vào Observable

`count()` lấy giá trị đồng bộ, không trả `Subscription`, không gửi request HTTP và không tự tạo một callback lắng nghe riêng. Một Observable RxJS lại được tiêu thụ qua `subscribe`, `async` pipe hoặc chuyển đổi bằng `toSignal`.

| Thao tác | Kết quả trực tiếp | Hợp đồng |
| --- | --- | --- |
| `count()` | Giá trị `number` hiện hành. | Đọc đồng bộ; có thể được track nếu đang ở ngữ cảnh phản ứng. |
| `getCount()` | Giá trị do hàm thường trả về. | Chạy thân hàm mỗi lần được gọi; không tự có cache phụ thuộc. |
| `total()` khi `total = computed(...)` | Kết quả dẫn xuất được memoize. | Tính khi cần, cache cho tới khi phụ thuộc liên quan làm mất hiệu lực. |
| `source$.subscribe(...)` | `Subscription`. | Đăng ký một luồng phát `next/error/complete` theo thời gian. |
| `toSignal(source$)` | Signal phản ánh giá trị Observable gần nhất. | Tạo subscription tới nguồn, có quản lý vòng đời theo Angular. |

Không nên nói “Signal luôn bất đồng bộ” hoặc “Signal là cú pháp viết ngắn của Observable”. Signal đọc được **ngay lập tức**, trong khi Observable có thể chưa phát giá trị đầu tiên; việc theo dõi/lập lịch chạy lại consumer là vấn đề riêng.

## 3. Đọc ở đâu thì Angular ghi nhận phụ thuộc?

Angular chỉ theo dõi dependency khi có một **reactive consumer** đang được thực thi. Một lần gọi `count()` trong code bình thường chỉ trả một giá trị. Lần gọi tương tự bên trong `computed`, `effect` hoặc template có thể được ghi nhận là dependency.

```ts
import { computed, effect, signal } from '@angular/core';

const count = signal(1);

// Chỉ lấy một bản chụp number tại thời điểm này:
const snapshot = count();

// Reactive computation: đọc count khi computed được đánh giá.
const doubled = computed(() => count() * 2);

// Trong injection context của Angular:
effect(() => {
  console.log('count hiện tại:', count());
});

count.set(4);

console.log(snapshot); // Vẫn là 1.
console.log(doubled()); // 8.
```

`snapshot` là một biến thường chứa số 1. Nó **không tự biến thành Signal** chỉ vì giá trị được lấy từ `count()`. Ngược lại, `doubled` vẫn biểu diễn một phép tính phụ thuộc vào `count`.

**Về `effect`:** Angular lên lịch chạy effect theo cơ chế đồng bộ hóa/change detection của framework; không nên giả định callback `effect` chạy **ngay trong** lời gọi `count.set(4)` giống một hàm đồng bộ. Ví dụ thể hiện dependency, không khẳng định một thứ tự `console.log` tuyệt đối giữa các dòng effect và phần code thường.

### Bảng ngữ cảnh đọc

| Vị trí đọc Signal | Có tự tạo dependency được theo dõi? | Cần hiểu thêm |
| --- | --- | --- |
| `const x = count();` trong một hàm tiện ích được gọi trực tiếp ngoài reactive context | Không | Lấy snapshot; không ai tự gọi lại hàm. |
| `computed(() => count() * 2)` | Có | `count` là dependency của computed khi nhánh đó thực sự được đánh giá. |
| `effect(() => console.log(count()))` | Có | Effect chạy lại theo scheduling của Angular khi dependency liên quan thay đổi. |
| Template Angular: `{{ count() }}` | Có | Angular theo dõi Signal được đọc bởi view; với OnPush, thay đổi có thể đánh dấu view cần được kiểm tra. |
| Template: `{{ formatCount() }}`, hàm `formatCount` gọi `count()` đồng bộ | Có thể có | Lần đọc `count()` xảy ra trong ngữ cảnh render; **hàm thường không tự được memoize**. |
| Callback `setTimeout(() => count())` tạo từ trong `computed` | Không phải dependency của lần `computed` đã kết thúc | Callback chạy sau ở ngữ cảnh khác; Angular không retroactively track một lần đọc bất đồng bộ. |
| Đọc bên trong `untracked(() => count())` | Không ghi nhận dependency đối với consumer bao quanh | Hữu ích khi muốn đọc thông tin phụ nhưng không tạo quan hệ kích hoạt lại. |

Đừng nhầm **việc Angular ghi nhận dependency** với **việc JavaScript gọi lại một hàm**. Một Signal chỉ thông báo thay đổi theo cơ chế của nó; code không nằm trong một consumer phản ứng sẽ không tự chạy lại.

## 4. Hàm thông thường tính lại mỗi lần gọi; `computed` ghi nhớ kết quả

Xét phép tính tổng tiền giỏ hàng:

```ts
import { computed, signal } from '@angular/core';

const unitPrice = signal(100_000);
const quantity = signal(2);

let ordinaryEvaluations = 0;
let computedEvaluations = 0;

function calculateTotal(): number {
  ordinaryEvaluations++;
  return unitPrice() * quantity();
}

const total = computed(() => {
  computedEvaluations++;
  return unitPrice() * quantity();
});

console.log(calculateTotal()); // 200000
console.log(calculateTotal()); // 200000
console.log(ordinaryEvaluations); // 2

console.log(computedEvaluations); // 0, chưa hề đọc total().
console.log(total());             // 200000
console.log(total());             // 200000
console.log(computedEvaluations); // 1
```

Mỗi lần `calculateTotal()` được gọi, thân hàm đều chạy lại. `computed` lại **tính lười**: chưa ai đọc `total()` thì chưa cần chạy biểu thức. Khi đã đánh giá, Angular cache kết quả. Những lần đọc tiếp theo có thể dùng lại cache cho tới khi một dependency đã được ghi nhận bị thay đổi.

Thay đổi trạng thái:

```ts
quantity.set(3);

console.log(computedEvaluations); // Vẫn là 1: thay đổi làm mất hiệu lực cache,
                                  // nhưng computed chưa cần tính lại ngay.

console.log(total());             // 300000
console.log(computedEvaluations); // 2

console.log(total());             // 300000, dùng cache
console.log(computedEvaluations); // 2
```

**Đây là điểm khác biệt kỹ thuật cốt lõi.** `computed` không có phép màu biến mọi đoạn code thành nhanh hơn; nó hữu ích khi có một **giá trị dẫn xuất thuần túy** cần nhiều nơi đọc, tốn chi phí tính toán hoặc cần được chia sẻ như một nút trong đồ thị dependency.

### Có phải hàm thông thường là sai?

Không. `formatCurrency(100_000)`, `clamp(3, 0, 10)` hoặc một hàm chuyển đổi nhận tham số và không có tác dụng phụ đều là cách tổ chức code tốt. Nếu một phép tính đơn giản chỉ được gọi một lần trong handler, không nhất thiết phải khai báo `computed`.

Khác biệt nằm ở **mục đích**:

- **Hàm thường:** “Hãy chạy phép tính này ngay với đầu vào hiện tại”.
- **Computed Signal:** “Đây là một giá trị dẫn xuất từ các Signal; giữ nó nhất quán và tính lại khi cần”.
- **Effect:** “Khi những Signal được đọc thay đổi, hãy thực hiện một tác dụng phụ được quản lý vòng đời”.

Không dùng `computed` cho công việc cần gọi HTTP, ghi storage hay điều hướng. Không dùng `effect` chỉ để sao chép một giá trị có thể suy ra bằng `computed`.

## 5. Một hàm bình thường **vẫn có thể** chuyển tiếp việc đọc Signal

Một quan niệm sai là: “chỉ có `count()` viết trực tiếp trong `computed` mới được track”. Angular theo dõi **thao tác đọc** đang xảy ra trong phạm vi đánh giá phản ứng, kể cả khi có nhiều hàm thường ở giữa.

```ts
import { computed, signal } from '@angular/core';

const price = signal(50_000);
const quantity = signal(2);

function getSubtotal(): number {
  return price() * quantity();
}

// getSubtotal là hàm bình thường; bên trong nó vẫn đọc 2 Signal.
const subtotal = computed(() => getSubtotal());

console.log(subtotal()); // 100000
price.set(60_000);
console.log(subtotal()); // 120000
```

Lúc Angular đánh giá `subtotal`, nó gọi `getSubtotal()`, và hàm này đọc `price()`/`quantity()` trên cùng call stack. Các dependency ấy được ghi nhận cho computed.

Nhưng việc biến `getSubtotal()` thành hàm thường **không khiến bản thân nó có cache**:

```ts
const a = getSubtotal(); // Chạy phép nhân.
const b = getSubtotal(); // Chạy phép nhân một lần nữa.
```

Mặt khác, nếu hàm thường đọc một **biến không phải Signal**, Angular không thể tự theo dõi biến đó chỉ vì hàm được gọi trong `computed`:

```ts
const base = signal(100);
let discount = 10; // Biến thường, không reactive.

function readDiscount(): number {
  return discount;
}

const payable = computed(() => base() - readDiscount());

console.log(payable()); // 90
discount = 20;
console.log(payable()); // Có thể vẫn là 90 do cache còn hợp lệ.

// Giải pháp nếu discount là reactive state:
// const discount = signal(10);
// const payable = computed(() => base() - discount());
```

Trong ví dụ này, `discount` không được track, nên thay đổi của nó không tự đánh dấu `payable` cần tính lại. Nếu một dependency khác như `base` thay đổi, phép tính có thể chạy lại và tình cờ đọc giá trị `discount` mới. Không nên dựa vào sự trùng hợp đó như cơ chế cập nhật.

## 6. Dependency graph và phụ thuộc động của `computed`

Một Signal dẫn xuất hình thành các quan hệ phụ thuộc khi được tính. Các quan hệ này có thể **thay đổi theo nhánh điều kiện thực sự được chạy**.

```ts
import { computed, signal } from '@angular/core';

const subtotal = signal(200_000);
const promotionEnabled = signal(false);
const discount = signal(20_000);

const payable = computed(() => {
  const base = subtotal();

  if (!promotionEnabled()) {
    return base; // Không đọc discount() khi không bật khuyến mãi.
  }

  return Math.max(0, base - discount());
});
```

**Lần đọc đầu tiên:**

```text
promotionEnabled = false

subtotal ──────────┐
                   ├── payable()
promotionEnabled ──┘

discount (không phải dependency của nhánh hiện tại)
```

Khi `promotionEnabled()` đang `false`, `payable` chỉ đọc `subtotal` và `promotionEnabled`. Vì vậy:

```ts
console.log(payable()); // 200000

discount.set(50_000);
console.log(payable()); // Vẫn 200000.

promotionEnabled.set(true);
console.log(payable()); // 150000; lần này đã đọc discount().

discount.set(40_000);
console.log(payable()); // 160000.
```

Sau khi khuyến mãi được bật, `discount` trở thành dependency. Nếu sau đó khuyến mãi tắt và `payable` được đánh giá lại, dependency `discount` có thể bị loại khỏi tập phụ thuộc hiện hành. **Angular theo dõi những Signal đã thực sự được đọc trong lần tính gần nhất**, không lấy danh sách dependency cố định bằng cách quét mã nguồn.

### Điều này giúp gì khi thiết kế UI?

- Không cần dựng một đồ thị phụ thuộc thủ công cho mọi nhánh điều kiện.
- Dữ liệu chỉ có ý nghĩa ở một nhánh có thể không làm bẩn computed khi nhánh đó không hoạt động.
- Cần tránh tác dụng phụ bên trong `computed`: nhánh có thể được đánh giá ít lần hơn hoặc vào thời điểm khác với điều bạn dự tính.
- Nếu một computed không cập nhật như mong muốn, hãy kiểm tra **đã có thao tác đọc Signal thực tế trong nhánh hiện tại chưa**, thay vì chỉ nhìn xem tên Signal có xuất hiện trong code hay không.

## 7. Đọc Signal từ Angular template, nhất là component OnPush

Angular template có thể đọc Signal như một hàm không tham số:

```html
<p>Số lượng: {{ quantity() }}</p>
<p>Thành tiền: {{ total() }}</p>
```

Khi template của một component `OnPush` đọc một Signal, Angular ghi nhận dependency của view đó. Khi Signal được cập nhật với giá trị được coi là khác, Angular có thể đánh dấu component cần được kiểm tra lại trong chu kỳ render phù hợp. **Đọc Signal không tự gọi trực tiếp DOM API và không cam kết rằng DOM cập nhật ngay trong cùng dòng lệnh `set()`**.

So sánh việc gọi một phương thức thường trong template:

```ts
// Ví dụ các member của một component.
readonly quantity = signal(2);
readonly unitPrice = signal(100_000);

calculateTotal(): number {
  return this.quantity() * this.unitPrice();
}

readonly total = computed(
  () => this.quantity() * this.unitPrice(),
);
```

```html
<!-- Cả hai đều có thể cho giá trị đúng. -->
<p>Bằng hàm thường: {{ calculateTotal() }}</p>
<p>Bằng computed: {{ total() }}</p>
```

Ở binding đầu, Angular gọi `calculateTotal()` khi binding được đánh giá trong quá trình kiểm tra view. Việc hàm này đọc `quantity()` và `unitPrice()` **vẫn có thể làm view phụ thuộc các Signal ấy**. Tuy nhiên **kết quả của chính phương thức thường không tự được memoize**, nên khi binding được đánh giá lại vì bất kỳ nguyên nhân thích hợp nào, phép nhân lại được thực hiện.

Ở binding sau, `total()` đọc kết quả của computed đã có cơ chế cache. Khi không có dependency liên quan làm mất hiệu lực, phép tính bên trong computed không cần chạy lại chỉ vì template đọc thêm lần nữa.

### Chọn cách nào?

| Tình huống | Ưu tiên | Lý do |
| --- | --- | --- |
| In một Signal có sẵn | `{{ quantity() }}` | Đọc trực tiếp, rõ nguồn dữ liệu. |
| Một công thức dẫn xuất từ vài Signal, dùng ở nhiều nơi | `computed` | Có dependency và cache; tránh tính lại không cần thiết. |
| Hàm định dạng thuần nhận một đối số cố định/nhỏ | Hàm thường hoặc pure pipe | Dễ tái sử dụng; không phải state dẫn xuất dài sống. |
| Phép lọc/sắp xếp danh sách lớn phục vụ nhiều binding | `computed` hoặc selector được memoize | Tránh chạy thuật toán nặng qua mọi lần đánh giá template. |
| Gọi API hoặc sửa state từ template expression | Tránh | Expression nên phục vụ hiển thị, không sinh tác dụng phụ. |
| Công việc bất đồng bộ theo người dùng | RxJS/handler/effect có trách nhiệm rõ | `computed` là phép tính đồng bộ, không phải request manager. |

Không dùng việc so sánh này để khẳng định “gọi hàm trong template luôn gây lỗi hiệu năng”. Với hàm nhỏ và view ít kiểm tra, sự khác biệt có thể không đáng kể. Hãy chọn dựa trên **ý nghĩa trạng thái và chi phí thực tế**, đo khi cần.

## 8. Ví dụ Angular hoàn chỉnh: giỏ hàng với Signal và computed

Component dưới đây có trạng thái đồng bộ (số lượng, giá đơn vị, bật khuyến mãi) và ba giá trị dẫn xuất (thành tiền trước giảm, thành tiền sau giảm, chuỗi hiển thị). Người dùng thao tác bằng nút; không có subscription RxJS vì chưa cần bất đồng bộ.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-cart-price',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Giỏ hàng</h2>

    <p>Giá đơn vị: {{ unitPrice() }} đ</p>
    <p>Số lượng: {{ quantity() }}</p>

    <button type="button" (click)="decrease()" [disabled]="quantity() <= 1">
      Giảm
    </button>
    <button type="button" (click)="increase()">Tăng</button>

    <label>
      <input
        type="checkbox"
        [checked]="promotionEnabled()"
        (change)="togglePromotion()"
      />
      Áp dụng giảm giá
    </label>

    <p>Thành tiền trước giảm: {{ subtotal() }} đ</p>
    <p>Tổng cần trả: <strong>{{ totalLabel() }}</strong></p>
  `,
})
export class CartPriceComponent {
  readonly unitPrice = signal(120_000);
  readonly quantity = signal(2);
  readonly promotionEnabled = signal(false);
  readonly discount = signal(20_000);

  readonly subtotal = computed(
    () => this.unitPrice() * this.quantity(),
  );

  readonly total = computed(() => {
    const beforeDiscount = this.subtotal();

    if (!this.promotionEnabled()) {
      return beforeDiscount;
    }

    return Math.max(0, beforeDiscount - this.discount());
  });

  readonly totalLabel = computed(
    () => new Intl.NumberFormat('vi-VN').format(this.total()) + ' ₫',
  );

  increase(): void {
    this.quantity.update(current => current + 1);
  }

  decrease(): void {
    this.quantity.update(current => Math.max(1, current - 1));
  }

  togglePromotion(): void {
    this.promotionEnabled.update(current => !current);
  }
}
```

**Đọc luồng dữ liệu:**

1. `quantity` và `unitPrice` là state gốc. Giá ban đầu và số lượng ban đầu là dữ kiện **thực của ví dụ**, không phải dữ liệu giả thay thế API.
2. `subtotal` đọc hai Signal và dẫn xuất số tiền trước giảm. Không cần cập nhật thủ công biến `subtotal` trong `increase()`.
3. `total` đọc `subtotal` và `promotionEnabled`. Chỉ khi khuyến mãi bật, nó mới đọc `discount`; đây là ví dụ dependency động.
4. `totalLabel` đọc `total`, nên Angular có thể nối các giá trị dẫn xuất qua một đồ thị phản ứng.
5. Template đọc `quantity()`, `subtotal()` và `totalLabel()`; khi state thay đổi, Angular kiểm tra lại view theo cơ chế change detection/Signal.
6. Handler thay đổi **nguồn sự thật** bằng `update()`, không tự gán lại mọi giá trị dẫn xuất.

### Tính thử bằng tay

| Thao tác | `quantity` | `promotionEnabled` | `subtotal` | `total` |
| --- | ---: | --- | ---: | ---: |
| Khởi tạo | 2 | false | 240.000 | 240.000 |
| Nhấn Tăng | 3 | false | 360.000 | 360.000 |
| Bật khuyến mãi | 3 | true | 360.000 | 340.000 |
| Nhấn Giảm | 2 | true | 240.000 | 220.000 |
| Tắt khuyến mãi | 2 | false | 240.000 | 240.000 |

Khi `promotionEnabled` đang `false`, đổi `discount` không nhất thiết khiến `total` tính lại do `discount` chưa là dependency của nhánh đang hoạt động. Đây là một lợi ích của phụ thuộc động, không phải lỗi bỏ sót cập nhật.

### So sánh với phiên bản hàm thường

Nếu viết:

```ts
calculateSubtotal(): number {
  return this.quantity() * this.unitPrice();
}
```

thì kết quả vẫn có thể đúng khi template gọi `calculateSubtotal()`. Nhưng việc gọi hàm này không có cache riêng. Với một công thức rất nhỏ, chênh lệch có thể không đáng kể; với phép tổng hợp hàng nghìn dòng hoặc sử dụng ở nhiều vị trí, `computed` làm rõ rằng đây là **một giá trị dẫn xuất**, không chỉ là một thao tác tính theo yêu cầu.

## 9. So sánh giá trị và cập nhật bất biến: Signal không tự quan sát việc mutate

Signal phát hiện thay đổi theo cơ chế **equality** khi cập nhật qua API ghi. Theo mặc định, Angular Signals sử dụng phép so sánh dựa trên `Object.is`. Điều này rất quan trọng với object và array.

```ts
import { computed, signal } from '@angular/core';

interface CartItem {
  readonly id: string;
  readonly quantity: number;
}

const items = signal<readonly CartItem[]>([
  { id: 'P01', quantity: 1 },
]);

const totalQuantity = computed(
  () => items().reduce((sum, item) => sum + item.quantity, 0),
);

console.log(totalQuantity()); // 1

// Tạo mảng mới và object item mới:
items.update(previous =>
  previous.map(item => item.id === 'P01'
    ? { ...item, quantity: item.quantity + 1 }
    : item,
  ),
);

console.log(totalQuantity()); // 2
```

Tránh mutate trực tiếp mảng đang được giữ trong Signal:

```ts
// Anti-pattern:
const sameArray = items();
(sameArray as CartItem[]).push({ id: 'P02', quantity: 1 });
items.set(sameArray); // Cùng tham chiếu mảng.

// Với equality mặc định, sameArray có thể được coi là không đổi;
// computed/template không có bảo đảm nhận notification cập nhật đúng.
```

Ngay cả nếu một lần đọc trực tiếp `items()` nhìn thấy dữ liệu đã bị mutate, không có nghĩa các computed/template phụ thuộc sẽ được thông báo đúng cách. Cần tạo **tham chiếu mới** cho phần dữ liệu đã thay đổi và giữ bất biến ở tầng reducer/Signal.

### `set()` cùng giá trị có làm computed chạy lại?

```ts
const count = signal(5);
const triple = computed(() => count() * 3);

console.log(triple()); // 15
count.set(5);          // Cùng giá trị primitive theo Object.is.
console.log(triple()); // 15; không cần thay đổi kết quả.
```

Angular cho phép tùy chỉnh hàm equality trong một số API Signal, nhưng không nên sử dụng tùy chỉnh equality để che việc mutate dữ liệu. Cũng đừng giả định `computed` luôn chạy lại ngay khi có `set()`: nó có cơ chế tính lười và cache.

## 10. `effect`: theo dõi Signal để làm tác dụng phụ, không phải để tính state dẫn xuất

`effect()` hữu ích khi cần đồng bộ trạng thái Signal với một **hệ thống bên ngoài**: logging, API tích hợp thư viện, một cơ chế đo lường đã được kiểm soát hoặc tác vụ đồng bộ khác. Effect **không trả một Signal giá trị dẫn xuất**.

```ts
import {
  Component,
  effect,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-status-diagnostics',
  standalone: true,
  template: `<p>Trang: {{ currentPage() }}</p>`,
})
export class StatusDiagnosticsComponent {
  readonly currentPage = signal('catalog');

  constructor() {
    effect(() => {
      const page = this.currentPage();
      console.debug('Trang đang được xem:', page);
    });
  }
}
```

Angular tự quản lý vòng đời effect được tạo trong injection context thích hợp; effect ở component thường được dọn khi component bị hủy. Tuy vậy, **việc đọc Signal trong một lần gọi hàm thường không tự tạo effect mới**. Đừng đưa `effect()` vào một method được gọi mỗi lần template render.

### Không sử dụng effect để sao chép state có thể tính bằng computed

```ts
// Không khuyến khích nếu total chỉ là kết quả suy ra:
const quantity = signal(2);
const price = signal(100_000);
const total = signal(0);

effect(() => {
  total.set(quantity() * price());
});

// Rõ hơn:
const derivedTotal = computed(() => quantity() * price());
```

Đoạn trên chỉ mô tả ý tưởng trong injection context. Dùng effect để truyền state có thể làm xuất hiện khoảng thời gian state dẫn xuất chưa đồng bộ với state gốc, vòng phản hồi hoặc thứ tự cập nhật phức tạp. `computed` biểu diễn trực tiếp ràng buộc “tổng bằng số lượng nhân đơn giá”.

### `untracked`: đọc thông tin phụ mà không tạo dependency

Đôi khi cần log một thông tin chỉ mang tính bối cảnh:

```ts
import { effect, signal, untracked } from '@angular/core';

const currentUser = signal('U01');
const debugLabel = signal('local-dev');

effect(() => {
  const user = currentUser(); // Dependency.
  const label = untracked(() => debugLabel()); // Không thành dependency.
  console.debug('User:', user, 'Label:', label);
});
```

Khi `debugLabel` đổi, riêng thay đổi ấy **không khiến effect chạy lại**. Nếu `currentUser` đổi, effect chạy và có thể đọc nhãn mới. `untracked` không “đóng băng” giá trị và không hủy subscription hay công việc bên ngoài; nó chỉ thay đổi việc ghi nhận dependency cho lần đọc.

## 11. Khi dữ liệu bất đồng bộ xuất hiện: phối hợp Signal với RxJS

`computed` phù hợp với **dữ liệu dẫn xuất đồng bộ**. Khi kết quả phụ thuộc HTTP, WebSocket hoặc sự kiện bất đồng bộ, hãy để RxJS điều phối luồng rồi chuyển trạng thái cần hiển thị thành Signal khi phù hợp.

Ví dụ một màn hình tìm kiếm sản phẩm:

- `query` là Signal đồng bộ chứa từ khóa mà người dùng nhập.
- `toObservable(query)` tạo Observable phản ánh các giá trị của Signal.
- `switchMap` khởi động request tương ứng và hủy đăng ký request cũ khi có truy vấn mới.
- `catchError` chuyển lỗi tải thành dữ liệu trạng thái có kiểu, không kết thúc toàn bộ luồng nhập liệu.
- `toSignal` lưu trạng thái Observable mới nhất để template đọc bằng `result()`.

```ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Product {
  readonly id: string;
  readonly name: string;
}

type SearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'failed'; query: string; message: string };

@Component({
  selector: 'app-search-with-signals',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Từ khóa</label>
    <input
      id="query"
      type="search"
      [value]="query()"
      (input)="changeQuery($event)"
    />

    @if (result(); as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập ít nhất 2 ký tự để tìm kiếm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ vm.query }}"...</p>
        }
        @case ('failed') {
          <p role="alert">{{ vm.message }}</p>
        }
        @case ('ready') {
          <p>Kết quả: {{ vm.products.length }} sản phẩm.</p>
          <ul>
            @for (product of vm.products; track product.id) {
              <li>{{ product.name }}</li>
            } @empty {
              <li>Không có kết quả phù hợp.</li>
            }
          </ul>
        }
      }
    }
  `,
})
export class SearchWithSignalsComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  readonly result = toSignal(
    toObservable(this.query).pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (query.length < 2) {
          return of<SearchVm>({ kind: 'idle' });
        }

        return this.http.get<readonly Product[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((products): SearchVm => ({
            kind: 'ready',
            query,
            products,
          })),
          catchError(() =>
            of<SearchVm>({
              kind: 'failed',
              query,
              message: 'Không tải được kết quả. Hãy thử lại.',
            }),
          ),
          startWith({ kind: 'loading', query } as SearchVm),
        );
      }),
    ),
    { initialValue: { kind: 'idle' } as SearchVm },
  );

  changeQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
```

### Phân biệt ba hành vi dễ nhầm

1. **Đọc `query()`** chỉ lấy chuỗi hiện tại; nó **không tự khởi động HTTP**.
2. **Thay đổi `query.set(...)`** khiến `toObservable(query)` phản ánh giá trị mới theo cơ chế lập lịch của Angular. Việc quan sát qua effect có thể gộp các cập nhật đồng bộ liên tiếp; **không bảo đảm một emission RxJS cho mọi lần `set()` trung gian**.
3. **Đọc `result()`** lấy VM gần nhất từ subscription do `toSignal` đã thiết lập; không tương đương gọi lại HTTP mỗi khi template đọc.

Việc đặt `catchError` bên trong `switchMap` giúp một request lỗi không chấm dứt luồng từ khóa. `toSignal` mặc định dọn subscription theo injection context của component. `switchMap` giúp response GET cũ không ghi đè truy vấn mới, nhưng việc unsubscribe một HTTP request phía client **không bảo đảm máy chủ ngừng mọi xử lý đã khởi động**.

Nếu backend thực hiện lệnh ghi có tác dụng phụ, cần chiến lược điều phối, định danh thao tác và xác nhận kết quả theo hợp đồng; không dùng `switchMap` chỉ vì muốn “hủy đơn hàng cũ”.

### Khi nào dùng `requireSync: true`?

`toSignal(source$, { requireSync: true })` chỉ phù hợp khi **nguồn thực sự bảo đảm phát đồng bộ ngay lúc subscribe**; ví dụ một nguồn có `startWith(initialState)` đúng vị trí và không bị hoãn ở downstream. Với HTTP chưa có response, dùng `initialValue` có ngữ nghĩa như `{ kind: 'loading' }` hoặc xử lý `undefined` trước emission đầu tiên. Đừng tạo một `Product` giả chỉ để làm thỏa yêu cầu đồng bộ.

## 12. Cách chọn: Signal, hàm thường, computed, effect, Observable và Store

| Nhu cầu | Công cụ phù hợp | Không nên nhầm với |
| --- | --- | --- |
| Giữ trạng thái đồng bộ có thể sửa trong component | `signal` | Một Observable tự tạo subscription mỗi lần đọc. |
| Trả giá trị đồng bộ từ một phép tính khi được gọi | Hàm thường thuần túy | Giá trị dẫn xuất có cache và dependency tự quản lý. |
| Tạo giá trị đồng bộ từ các Signal | `computed` | Effect cần chạy vì tác dụng phụ. |
| Đồng bộ với hệ thống ngoài khi state đổi | `effect` có vòng đời rõ | Computed để truyền state nội bộ. |
| Tìm kiếm HTTP, xử lý trễ, hủy request cũ, retry | RxJS Observable và toán tử phù hợp | Một lời gọi `query()` hoặc `computed` tự gửi HTTP. |
| Hiển thị kết quả Observable trong Angular Signals | `toSignal` | Đọc Signal tự tạo subscription mới. |
| Đưa Signal vào pipeline RxJS | `toObservable` | Bảo đảm mọi `set()` trung gian đều được phát riêng ngay lập tức. |
| State chia sẻ toàn ứng dụng, nhiều action và effect nghiệp vụ | Service/Signal store/NgRx tùy độ phức tạp | State cục bộ bị nhân bản không có nguồn sự thật chung. |

Với NgRx, selector có thể cung cấp dữ liệu dẫn xuất được memoize, còn reducer làm chuyển trạng thái thuần túy. Điều đó tương đồng về **mục tiêu tránh tính lại và giữ tính nhất quán**, nhưng không nên coi mọi selector NgRx là một `computed` Angular giống hệt về cơ chế. Hãy chọn nguồn sự thật và cách dẫn xuất phù hợp với kiến trúc đã có.

**Hướng thực hành:** ưu tiên dùng `computed` khi muốn định nghĩa một giá trị trạng thái, dùng hàm thường khi cần một thao tác tính toán thuần theo yêu cầu, và dùng Observable khi bài toán thực sự là một **luồng sự kiện/bất đồng bộ theo thời gian**.

## 13. Kiểm thử: chứng minh khác biệt về số lần tính và dependency

Thay vì kết luận từ cảm giác hiệu năng, có thể kiểm tra được những thuộc tính quan trọng của `computed` bằng unit test không cần HTTP hay DOM.

### Test 1: hàm thường chạy lại, computed tính lười và memoize

```ts
import { computed, signal } from '@angular/core';

describe('ordinary function vs computed Signal', () => {
  it('tính lại hàm thường ở mỗi call, cache computed khi phụ thuộc không đổi', () => {
    const price = signal(10);
    const quantity = signal(2);
    let functionRuns = 0;
    let computedRuns = 0;

    const ordinary = () => {
      functionRuns++;
      return price() * quantity();
    };

    const derived = computed(() => {
      computedRuns++;
      return price() * quantity();
    });

    expect(computedRuns).toBe(0); // Lazy.
    expect(ordinary()).toBe(20);
    expect(ordinary()).toBe(20);
    expect(functionRuns).toBe(2);

    expect(derived()).toBe(20);
    expect(derived()).toBe(20);
    expect(computedRuns).toBe(1); // Đọc 2 lần, tính 1 lần.

    quantity.set(3);
    expect(computedRuns).toBe(1); // Chưa cần đọc lại.
    expect(derived()).toBe(30);
    expect(computedRuns).toBe(2);
  });
});
```

Test chứng minh **ngữ nghĩa lười và cache**, không phải benchmark về mili giây. Thời gian chạy thực tế còn phụ thuộc lượng dữ liệu, cấu trúc thuật toán, chi phí so sánh và frequency của consumer.

### Test 2: dependency động chỉ gồm những nguồn thực sự được đọc

```ts
import { computed, signal } from '@angular/core';

describe('dynamic dependencies', () => {
  it('chỉ theo dõi discount khi nhánh khuyến mãi hoạt động', () => {
    const subtotal = signal(100);
    const enabled = signal(false);
    const discount = signal(10);
    let evaluations = 0;

    const total = computed(() => {
      evaluations++;
      return enabled()
        ? subtotal() - discount()
        : subtotal();
    });

    expect(total()).toBe(100);
    expect(evaluations).toBe(1);

    discount.set(20);
    expect(total()).toBe(100);
    expect(evaluations).toBe(1); // Discount chưa là dependency.

    enabled.set(true);
    expect(total()).toBe(80);
    expect(evaluations).toBe(2);

    discount.set(30);
    expect(total()).toBe(70);
    expect(evaluations).toBe(3);
  });
});
```

Test làm rõ một nguyên nhân thường gặp của “computed không cập nhật”: Signal bị thay đổi có thể **chưa từng được đọc trong nhánh hiện hành**.

### Test 3: hàm thông thường gọi bên trong computed vẫn theo dõi Signal

```ts
import { computed, signal } from '@angular/core';

describe('tracking xuyên qua hàm trung gian', () => {
  it('ghi nhận lần đọc Signal dù nằm trong hàm thường', () => {
    const amount = signal(5);

    function readAmount(): number {
      return amount();
    }

    const doubled = computed(() => readAmount() * 2);
    expect(doubled()).toBe(10);

    amount.set(7);
    expect(doubled()).toBe(14);
  });
});
```

Đây là phản ví dụ quan trọng đối với phát biểu sai “Angular chỉ track Signal được gọi trực tiếp trong callback của computed”.

## 14. Kiểm thử Angular template và vòng đời đọc Signal

Với component `CartPriceComponent` ở phần 8, kiểm thử DOM cho thấy template phản ứng sau khi state gốc thay đổi. Cần để Angular hoàn thành lượt đồng bộ hóa thích hợp thay vì giả định DOM đổi ngay khi `set()` được gọi.

```ts
import { TestBed } from '@angular/core/testing';
import { CartPriceComponent } from './cart-price.component';

describe('CartPriceComponent', () => {
  it('hiển thị số tiền dẫn xuất theo Signal', async () => {
    const fixture = TestBed.createComponent(CartPriceComponent);
    fixture.detectChanges();

    const component = fixture.componentInstance;
    const content = () => fixture.nativeElement.textContent as string;

    expect(component.total()).toBe(240_000);
    expect(content()).toContain('240.000');

    component.quantity.set(3);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(component.total()).toBe(360_000);
    expect(content()).toContain('360.000');

    component.promotionEnabled.set(true);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(component.total()).toBe(340_000);
    expect(content()).toContain('340.000');

    fixture.destroy();
  });
});
```

Ở đây `content()` là **hàm thường đọc DOM**: nó không tự là Signal hoặc computed và phải được gọi lại khi test muốn quan sát DOM mới. `component.total()` là thao tác đọc computed Signal, còn việc cập nhật DOM vẫn thuộc vòng đời render của Angular.

### Ca biên nên kiểm tra trong ứng dụng thực

| Ca | Điều cần xác minh |
| --- | --- |
| Đọc `signal()` ngoài reactive context | Trả snapshot hiện hành; biến thường được gán trước đó không tự đổi. |
| Đọc computed nhiều lần | Kết quả được cache khi dependency không đổi. |
| Thay Signal không thuộc nhánh computed đang chạy | Không làm tính lại chỉ vì tên nó xuất hiện trong nhánh khác. |
| Hàm thường gọi Signal bên trong computed/template | Việc đọc Signal vẫn có thể được ghi nhận trong consumer bao quanh. |
| Mutate array/object cùng tham chiếu | Không dựa vào việc mutate để kích hoạt reactive update. |
| Dùng `untracked` với Signal phụ | Không tạo dependency cho consumer bao quanh. |
| Lỗi Observable đưa qua `toSignal` | Có state lỗi được xử lý rõ; không để template nhận exception ngoài dự kiến. |
| HTTP A đến muộn sau khi đã chuyển sang B | `switchMap` ngăn kết quả GET cũ cập nhật màn hình mới. |
| Component bị hủy | Subscription do `toSignal` tạo được dọn theo injection context mặc định. |
| Hàm thường trong template có tác dụng phụ | Không dùng biểu thức render để sửa state, gửi HTTP hoặc điều hướng. |

## 15. Các sai lầm cần tránh

### Sai lầm 1: “Cứ gọi một hàm có dấu `()` là reactive”

Không đúng. `count()` có hợp đồng Signal; `calculateCount()` chỉ là hàm thường nếu không được bọc trong cơ chế phản ứng. Chính thao tác đọc Signal trong một reactive consumer mới là điều quan trọng.

### Sai lầm 2: “Đọc `count()` ở bất kỳ đâu đều tự đăng ký lắng nghe”

Không đúng. `const snapshot = count()` ngoài consumer chỉ lấy một giá trị tại thời điểm đó. Không có callback nào được tạo để tự gán lại `snapshot`.

### Sai lầm 3: “Hàm thường không thể tạo dependency của computed/template”

Không đúng. Nếu hàm thường **đồng bộ gọi Signal** trong lúc một computed hoặc template đang được đánh giá, lần đọc Signal vẫn có thể được Angular theo dõi. Điều mà hàm thường thiếu là **memoization riêng cho kết quả của chính hàm**.

### Sai lầm 4: “`computed` chạy lại ngay trong mọi lần `set()`”

`computed` có cơ chế tính lười và cache. Thay đổi dependency có thể đánh dấu kết quả không còn hợp lệ; phép tính được đánh giá lại khi cần đọc. Không nên dùng computed để kích hoạt tác dụng phụ cần xảy ra ngay.

### Sai lầm 5: “Mutate một object bên trong Signal sẽ tự cập nhật toàn bộ view”

Nếu tham chiếu không đổi, equality mặc định có thể không phát hiện cập nhật. Hãy tạo bản sao bất biến bằng `set()`/`update()` và để computed suy ra giá trị mới.

### Sai lầm 6: “Effect là cách chuẩn để đồng bộ hai Signal dẫn xuất”

Nếu `total = price × quantity`, dùng `computed`. Effect dành cho tác dụng phụ có điều kiện và vòng đời, không phải máy sao chép state nội bộ.

### Sai lầm 7: “Đọc Signal trong template sẽ tạo HTTP request mới”

Không đúng. `result()` đọc giá trị hiện hành của Signal; HTTP phát sinh từ pipeline Observable đã kết nối qua `toSignal`/`async` pipe hoặc handler đã được thiết kế. Cần phân biệt **đọc giá trị**, **đăng ký nguồn** và **phát yêu cầu mạng**.

### Sai lầm 8: “`toObservable` phát riêng mọi thay đổi đồng bộ của Signal”

`toObservable` hoạt động thông qua cơ chế theo dõi Signal của Angular; các lần `set()` xảy ra sát nhau có thể được ổn định/gộp trước khi phát tới subscriber. Khi nghiệp vụ cần nhận **mọi action**, không dùng việc đọc state cuối làm thay thế nhật ký sự kiện.

### Sai lầm 9: “Thấy computed không đổi thì Angular chắc chắn bị lỗi”

Hãy kiểm tra dependency động, equality và các object bị mutate. Một Signal chưa được đọc trong nhánh hiện hành hoặc một biến thường không được track là nguyên nhân hợp lý để computed không tính lại.

## 16. Bài tập thực hành: màn hình giá sản phẩm

**Bối cảnh:** Một trang Angular hiển thị số lượng mua, giá đơn vị, giảm giá và tổng thanh toán. Khi người dùng nhập từ khóa tra cứu sản phẩm, giá đơn vị có thể được cập nhật từ HTTP; số lượng và nút khuyến mãi là state đồng bộ.

**Dữ kiện của bài tập (độc lập với ví dụ trước):**

- Số lượng ban đầu: `1`.
- Giá đơn vị ban đầu đã được xác nhận: `80.000 đ`.
- Giảm giá cố định khi bật: `10.000 đ` cho cả đơn.
- Số lượng không được nhỏ hơn `1`.
- API tra giá theo mã sản phẩm có thể phản hồi muộn và có thể trả lỗi; nếu chưa biết giá của một mã mới, **không tự đặt giá bằng 0**.

**Yêu cầu:**

1. Tạo `quantity`, `unitPrice` và `promotionEnabled` bằng `signal()`; định nghĩa `subtotal` và `total` bằng `computed()`.
2. Viết một hàm thường `calculateTotalNow()` tính cùng công thức. Giải thích khi nào nó chạy và vì sao không có cache như computed.
3. Dùng biến đếm trong test để chứng minh `computed` tính lười, dùng cache khi dependency không đổi và tính lại sau khi quantity thay đổi.
4. Viết một hàm trung gian `readQuantity()` gọi `quantity()`, sau đó dùng hàm này trong `computed`. Giải thích vì sao dependency của quantity vẫn được theo dõi.
5. Thiết kế nhánh điều kiện giảm giá sao cho `discount` chỉ được đọc khi `promotionEnabled` bật. Kiểm thử dependency động.
6. Hiển thị dữ liệu bằng Angular template; so sánh việc dùng `{{ total() }}` với `{{ calculateTotalNow() }}` về ngữ nghĩa và chi phí tính.
7. Khi người dùng đổi mã sản phẩm, dùng trạng thái `loading/ready/failed` cho giá bất đồng bộ. Kết hợp RxJS `switchMap` và `toSignal`; không để response giá cũ ghi đè sản phẩm hiện hành.
8. Tạo một trường hợp cập nhật danh sách món hàng; sửa cách mutate trực tiếp mảng thành cập nhật immutable để computed nhận thay đổi đúng cách.
9. Viết ít nhất một unit test Signal và một Angular component test kiểm tra DOM thay đổi sau khi cập nhật trạng thái.

### Tự đối chiếu

Với số lượng `1` và đơn giá `80.000 đ`, tổng chưa giảm là **80.000 đ**; bật giảm giá thì tổng là **70.000 đ**. Tăng số lượng lên `2` thì tổng trước giảm là **160.000 đ**, tổng sau giảm là **150.000 đ**. Giá `0` chỉ được hiển thị nếu API thực sự xác nhận giá bằng 0; khi giá mới chưa tải, biểu diễn rõ `loading`.

Hãy tự trả lời:

- Lần đọc nào chỉ là snapshot, lần đọc nào nằm trong ngữ cảnh theo dõi dependency?
- Giá trị nào nên là Signal gốc, giá trị nào nên là computed, công việc nào cần Observable?
- Một hàm thường đọc Signal có thật sự “không được theo dõi” trong mọi hoàn cảnh không?
- Nếu chưa có response HTTP, giao diện cần biết điều gì thay vì nhận một giá trị giả?

## 17. Tổng kết và nguyên tắc lựa chọn

1. **`count()` là lời gọi hàm nhưng có ngữ nghĩa đọc Signal.** Nó lấy giá trị hiện hành và có thể được ghi nhận làm dependency trong consumer phản ứng.
2. **Đọc Signal không tự tạo subscription ở mọi nơi.** Một biến thường nhận `count()` chỉ là snapshot; nó không được Angular tự gán lại khi Signal thay đổi.
3. **Hàm thường và `computed` khác ở hợp đồng tính toán.** Hàm thường chạy khi được gọi; computed tạo giá trị dẫn xuất có dependency, tính lười và cache.
4. **Dependency được phát hiện theo lần đọc thực tế.** Một hàm trung gian đồng bộ có thể chuyển tiếp lần đọc Signal; nhánh không chạy thì không tạo dependency tương ứng.
5. **Template OnPush đọc Signal được Angular theo dõi.** Thay đổi Signal giúp view được đánh dấu kiểm tra lại; không đồng nghĩa DOM cập nhật ngay lập tức trong cùng dòng `set()`.
6. **Cập nhật Signal theo hướng bất biến.** Tránh mutate object/array rồi set lại cùng tham chiếu; để equality và derived state hoạt động đúng.
7. **Dùng `computed` cho state dẫn xuất; `effect` cho tác dụng phụ rõ ràng.** Đừng dùng effect để sao chép state chỉ có thể tính từ những Signal khác.
8. **Giữ RxJS cho dòng bất đồng bộ.** `toObservable`, `switchMap`, `catchError` và `toSignal` nối dữ liệu HTTP với UI; đọc Signal không thay thế điều phối request.
9. **Kiểm thử semantics thay vì đoán theo cú pháp.** Kiểm tra số lần tính, dependency động, trường hợp mutability, cập nhật DOM, vòng đời subscription và phản hồi HTTP đến muộn.

**Câu hỏi kiểm tra cuối bài:** *Biểu thức này đang đọc một trạng thái phản ứng để khai báo quan hệ phụ thuộc, hay chỉ chạy một hàm lấy kết quả tại thời điểm gọi?* Trả lời được câu hỏi đó sẽ giúp quyết định nên viết `signal`, `computed`, hàm thường, effect hay một Observable trong Angular.
