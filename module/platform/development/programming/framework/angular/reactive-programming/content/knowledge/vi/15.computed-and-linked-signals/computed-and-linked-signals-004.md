# Tổ chức chuỗi computed mà không tạo vòng phụ thuộc

Một màn hình giỏ hàng Angular cần hiển thị **thành tiền**, **giảm giá**, **phí giao hàng** và **số tiền phải thanh toán**. Nếu tạo bốn `signal()` độc lập rồi dùng nhiều `effect()` để cập nhật chúng qua lại, một lần đổi số lượng có thể gây các trạng thái trung gian sai, vòng phản hồi hoặc giá trị cũ ghi đè giá trị mới. Ngược lại, nếu xác định rõ **đâu là dữ liệu người dùng có quyền thay đổi** và **đâu là dữ liệu chỉ được tính từ nguồn**, ta có thể tổ chức thành một chuỗi `computed()` với các cạnh phụ thuộc **một chiều**, không có vòng.

Bài thuộc chương **Giá trị dẫn xuất** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung vào tổ chức trạng thái và sự kiện trong Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp của bài là **tổ chức chuỗi `computed` mà không tạo vòng phụ thuộc**: thiết kế đồ thị phụ thuộc, kiểm soát quyền ghi, hiểu phụ thuộc động, chọn `linkedSignal` khi cần trạng thái vừa phụ thuộc vừa chỉnh sửa được, và xác minh bằng kiểm thử.

> Các ví dụ dùng API Signals của Angular hiện đại. `computed` có trong các phiên bản Angular hỗ trợ Signals; `linkedSignal` được đánh dấu stable từ Angular v20.0. Trước khi chép ví dụ `linkedSignal` vào dự án cũ, cần đối chiếu phiên bản `@angular/core` thực cài. Không có phiên bản cụ thể của dự án được cung cấp cho bài này.

## 1. Mục tiêu học tập

Sau khi học bài, bạn có thể:

1. Phân biệt **source state** (trạng thái được phép ghi) với **derived state** (giá trị có thể tính lại hoàn toàn).
2. Vẽ và kiểm tra một đồ thị phụ thuộc có hướng, không chu trình (**DAG — Directed Acyclic Graph**) cho nhiều tầng `computed`.
3. Giải thích đặc tính **lazy**, **memoized**, **readonly** và **dynamic dependencies** của `computed`.
4. Nhận diện vòng phụ thuộc trực tiếp, gián tiếp, vòng phản hồi qua `effect` và phụ thuộc ngầm do lẫn side effect trong hàm dẫn xuất.
5. Tổ chức một component giỏ hàng thành nhiều `computed` nhỏ, kiểm thử chính xác các con số và tránh nhân bản trạng thái.
6. Dùng `linkedSignal` để giữ lựa chọn có thể sửa, tự điều chỉnh khi danh sách nguồn đổi, mà không đọc lại chính `linkedSignal` trong phép tính.
7. Tích hợp Observable HTTP, Reactive Forms, `toSignal` và NgRx selector mà không tạo đường ghi vòng ngược về nguồn.
8. Viết test xác nhận tính lười, cache, phụ thuộc động, sự thay đổi của source, cập nhật lựa chọn và việc chỉ có một nơi sở hữu quyền ghi.

## 2. Hãy vẽ đồ thị trước khi viết `computed()`

Với Signals, một lần đọc `signalA()` trong phép tính `computedB = computed(() => ...)` tạo **cạnh phụ thuộc từ A tới B**. Nếu một `computedC` đọc B, chuỗi phụ thuộc được hình thành:

```text
signal sourceA ──▶ computed B ──▶ computed C ──▶ template
                    (readonly)     (readonly)
```

Một đồ thị **không có chu trình** nghĩa là không tồn tại đường đi theo các cạnh phụ thuộc rồi quay lại nút ban đầu. Ta gọi đó là DAG. Các tầng dẫn xuất có thể có nhiều đầu vào và phân nhánh; **không bắt buộc là một danh sách tuyến tính**.

Ví dụ tính giá đơn hàng:

```mermaid
flowchart TD
  L["lines: writable signal"] --> N["normalizedLines: computed"]
  N --> S["subtotal: computed"]
  C["coupon: writable signal"] --> D["discount: computed"]
  S --> D
  S --> A["afterDiscount: computed"]
  D --> A
  M["delivery: writable signal"] --> SH["shipping: computed"]
  A --> SH
  A --> T["grandTotal: computed"]
  SH --> T
  T --> UI["Angular template"]
```

Mọi đường đều đi từ **nguồn có quyền ghi** tới **giá trị dẫn xuất**, rồi tới giao diện. Không có cạnh từ `grandTotal` hoặc `shipping` ghi ngược vào `lines`, `coupon` hoặc `delivery`.

### 2.1. Bốn vai trò nên có trong thiết kế

| Vai trò | Cách biểu diễn thường dùng | Ai được phép cập nhật? | Ví dụ |
| --- | --- | --- | --- |
| **Nguồn sự thật** | `signal()` trong owner, NgRx state, kết quả từ server | Event handler, service/action/reducer được giao quyền | Số lượng đặt mua, mã giảm giá người dùng nhập |
| **Dẫn xuất thuần** | `computed()`, selector, `map` thuần | Không được ghi trực tiếp | Thành tiền, số sản phẩm, có đủ điều kiện giảm giá không |
| **State vừa phụ thuộc vừa cho phép chọn** | `linkedSignal()` khi API version hỗ trợ | Người dùng có thể `set`, nguồn đổi làm phép tính liên kết chạy lại | Mục đang chọn trong danh sách hiện hành |
| **Side effect/tác vụ bất đồng bộ** | Event handler, NgRx Effect, RxJS flattening, effect dùng đúng chỗ | Có owner và vòng đời rõ ràng | HTTP save, navigation, telemetry |

**Câu hỏi thiết kế:** nếu có thể xóa một field rồi tính lại hoàn toàn từ những nguồn đã có, field đó thường nên là `computed`, không phải một `signal` thứ hai được cập nhật thủ công.

### 2.2. “Source of truth” không có nghĩa mọi thứ phải ở một Signal

Giỏ hàng có thể có `lines`, `coupon` và `delivery` là ba nguồn độc lập, vì người dùng được phép thay đổi chúng theo ba hành động khác nhau. Không cần dồn tất cả thành một object khổng lồ chỉ để tránh vòng phụ thuộc. Điều cần đảm bảo là **mỗi giá trị dẫn xuất có đường đi rõ ràng trở về các nguồn**, và mỗi nguồn có quy tắc ghi được kiểm soát.

## 3. Hợp đồng của `computed`: readonly, lazy, memoized

`computed` tạo **Signal chỉ đọc** từ một hàm tính giá trị. Khi một Signal được đọc trong hàm ấy, Angular ghi nhận phụ thuộc. Kết quả được tính **khi có người đọc**, ghi nhớ để dùng lại và được tính lại khi phụ thuộc khiến cache không còn hợp lệ.

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
let calculations = 0;

const doubled = computed(() => {
  calculations++;
  return quantity() * 2;
});

console.log(calculations); // 0: mới khai báo, chưa đọc.
console.log(doubled());     // 4
console.log(doubled());     // 4, dùng kết quả đã memoized.
console.log(calculations); // 1

quantity.set(3);            // Làm giá trị dẫn xuất không còn mới.
console.log(calculations); // Vẫn 1: chưa có lượt đọc kế tiếp.
console.log(doubled());     // 6, tính lại theo yêu cầu đọc.
console.log(calculations); // 2
```

Ba điều không nên nhầm:

- **Readonly:** `doubled` không có `set()`/`update()` hợp lệ về kiểu; muốn sửa kết quả, hãy xác định **nguồn nào thực sự cần thay đổi**.
- **Lazy:** nếu không có ai đọc `computed`, phép tính có thể chưa chạy. Không đặt tác dụng phụ quan trọng ở đó và mong nó tự thực thi.
- **Memoized:** đọc lại khi cache hợp lệ không chạy lại hàm. Nhưng đây **không phải** cache HTTP với TTL hoặc cơ chế lưu lâu dài; nó chỉ lưu kết quả dẫn xuất của những dependency hiện hành.

### 3.1. `computed` không tự chạy theo chu kỳ thời gian

```ts
const now = computed(() => Date.now());
// Không tự cập nhật mỗi giây chỉ vì Date.now() thay đổi.
```

Không có Signal nào được đọc trong phép tính trên; Angular không có notification để invalidation khi đồng hồ tiến lên. Nếu UI cần thời gian sống:

```ts
import { toSignal } from '@angular/core/rxjs-interop';
import { interval, map, startWith } from 'rxjs';

// Trong injection context:
readonly now = toSignal(
  interval(1000).pipe(
    startWith(0),
    map(() => Date.now())
  ),
  { initialValue: Date.now() }
);
```

`interval` tạo emission, `toSignal` nhận dữ liệu và đưa vào graph Signal; từ đó những `computed` đọc `now()` mới có dependency hoạt động. Đừng tạo `setInterval` bên trong `computed`: đó là side effect có vòng đời riêng, không phải phép tính thuần.

## 4. Xây dựng chuỗi `computed` giỏ hàng nhiều tầng

Ta xây dựng một component độc lập với ba source có thể ghi: danh sách dòng hàng, mã giảm giá và kiểu giao hàng. Mọi giá trị tiền được mô tả bằng **đồng nguyên (VND) dạng số nguyên** để tránh ví dụ làm tròn số thập phân phức tạp. Mã giảm 10% được làm tròn xuống theo đơn vị VND.

**Quy tắc ví dụ**:

- Chỉ dòng hàng có `quantity > 0` được tính.
- `subtotalVnd` là tổng `quantity × unitPriceVnd` của các dòng hợp lệ.
- Coupon `SAVE10` giảm 10% subtotal khi subtotal ít nhất **200.000 VND**; coupon `NONE` không giảm.
- `afterDiscountVnd` bằng subtotal trừ discount, không âm.
- Đơn hàng 0 VND không tính phí giao.
- Với giao thường: miễn phí nếu sau giảm giá từ **500.000 VND**, ngược lại phí **20.000 VND**.
- Với giao nhanh: phí **30.000 VND** nếu đơn không rỗng.
- `grandTotalVnd` bằng afterDiscount cộng phí giao.

### 4.1. Component Angular

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal
} from '@angular/core';

interface CartLine {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}

interface PricedLine extends CartLine {
  lineTotalVnd: number;
}

type Coupon = 'NONE' | 'SAVE10';
type Delivery = 'standard' | 'express';

@Component({
  selector: 'app-cart-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Giỏ hàng</h2>

    @for (line of pricedLines(); track line.sku) {
      <p>
        {{ line.sku }} — số lượng {{ line.quantity }}:
        {{ line.lineTotalVnd }} VND
      </p>
      <button (click)="increase(line.sku)">Thêm 1</button>
    }

    <p>Tạm tính: {{ subtotalVnd() }} VND</p>
    <p>Giảm giá: {{ discountVnd() }} VND</p>
    <p>Sau giảm: {{ afterDiscountVnd() }} VND</p>
    <p>Phí giao hàng: {{ shippingVnd() }} VND</p>
    <strong>Cần thanh toán: {{ grandTotalVnd() }} VND</strong>

    <button (click)="setCoupon('SAVE10')">Dùng SAVE10</button>
    <button (click)="setCoupon('NONE')">Bỏ coupon</button>
    <button (click)="setDelivery('express')">Giao nhanh</button>
    <button (click)="setDelivery('standard')">Giao thường</button>
  `
})
export class CartSummaryComponent {
  // Ba source state, chỉ ghi qua event handler/method có chủ đích.
  readonly lines = signal<readonly CartLine[]>([
    { sku: 'A', unitPriceVnd: 120_000, quantity: 2 },
    { sku: 'B', unitPriceVnd: 80_000, quantity: 1 }
  ]);

  readonly coupon = signal<Coupon>('SAVE10');
  readonly delivery = signal<Delivery>('standard');

  readonly pricedLines = computed<readonly PricedLine[]>(() =>
    this.lines()
      .filter(line => line.quantity > 0)
      .map(line => ({
        ...line,
        lineTotalVnd: line.unitPriceVnd * line.quantity
      }))
  );

  readonly subtotalVnd = computed(() =>
    this.pricedLines().reduce(
      (sum, line) => sum + line.lineTotalVnd,
      0
    )
  );

  readonly discountVnd = computed(() => {
    const subtotal = this.subtotalVnd();
    return this.coupon() === 'SAVE10' && subtotal >= 200_000
      ? Math.floor(subtotal * 0.1)
      : 0;
  });

  readonly afterDiscountVnd = computed(() =>
    Math.max(0, this.subtotalVnd() - this.discountVnd())
  );

  readonly shippingVnd = computed(() => {
    const amount = this.afterDiscountVnd();

    if (amount === 0) return 0;
    if (this.delivery() === 'express') return 30_000;

    return amount >= 500_000 ? 0 : 20_000;
  });

  readonly grandTotalVnd = computed(() =>
    this.afterDiscountVnd() + this.shippingVnd()
  );

  increase(sku: string): void {
    this.lines.update(lines =>
      lines.map(line =>
        line.sku === sku
          ? { ...line, quantity: line.quantity + 1 }
          : line
      )
    );
  }

  setCoupon(coupon: Coupon): void {
    this.coupon.set(coupon);
  }

  setDelivery(delivery: Delivery): void {
    this.delivery.set(delivery);
  }
}
```

**Đường đi của một sự kiện `increase('A')`:**

1. Event handler cập nhật **source** `lines` theo cách bất biến: tạo array và object mới khi cần.
2. `pricedLines` bị invalidation vì đọc `lines()`.
3. Khi cần hiển thị, `subtotalVnd` có thể được tính lại từ `pricedLines`.
4. `discountVnd` và `afterDiscountVnd` lần lượt nhận dữ liệu mới; `shippingVnd` nhận số tiền sau giảm và phương thức giao hàng.
5. `grandTotalVnd` đọc hai kết quả downstream; Angular cập nhật template theo các Signal được đọc.
6. **Không có callback nào từ `grandTotalVnd` ghi trở về `lines`**. Không cần `effect` để “đồng bộ” các field này.

### 4.2. Tự kiểm tra dữ liệu số học

Với dữ liệu ban đầu:

| Đại lượng | Cách tính | Kết quả |
| --- | --- | --- |
| Dòng A | 120.000 × 2 | 240.000 VND |
| Dòng B | 80.000 × 1 | 80.000 VND |
| Subtotal | 240.000 + 80.000 | 320.000 VND |
| SAVE10 | floor(320.000 × 10%) | 32.000 VND |
| Sau giảm | 320.000 − 32.000 | 288.000 VND |
| Giao thường | 288.000 nhỏ hơn 500.000 | 20.000 VND |
| **Grand total** | 288.000 + 20.000 | **308.000 VND** |

Sau `increase('A')` một lần: subtotal là **440.000 VND**, giảm **44.000 VND**, sau giảm **396.000 VND**, giao thường vẫn **20.000 VND**, tổng **416.000 VND**. Nếu đổi sang giao nhanh sau đó, tổng là **426.000 VND**.

Đây là các kết quả để kiểm thử DAG, không phải chỉ mô tả cú pháp. Nếu khi thay đổi coupon mà `pricedLines` bị tính lại không cần thiết, nên rà đường đọc Signal/thiết kế dependency. Nếu grand total trở thành một writable signal cần cập nhật thủ công, đồ thị có thể đã có nguồn dữ liệu thừa.

## 5. Vòng phụ thuộc trực tiếp và gián tiếp

**Vòng trực tiếp** xảy ra khi một phép tính cần đọc lại chính kết quả của mình:

```ts
import { computed, type Signal } from '@angular/core';

let self!: Signal<number>;

// PHẢN VÍ DỤ — không thực thi/đọc ví dụ này trong ứng dụng.
self = computed(() => self() + 1);
```

Để tính `self()`, Angular phải tính `self()` trước. Không có giá trị nền để đi tới kết quả. Tùy phiên bản và thời điểm đọc, có thể xảy ra lỗi runtime liên quan đến chu trình hoặc phép tính đệ quy; **không dựa vào mã lỗi cụ thể để làm biện pháp thiết kế**.

**Vòng gián tiếp** đi qua nhiều `computed`:

```ts
import { computed, type Signal } from '@angular/core';

let net!: Signal<number>;
let tax!: Signal<number>;

// PHẢN VÍ DỤ: net cần tax; tax lại cần net.
net = computed(() => 100 + tax());
tax = computed(() => net() * 0.1);
```

`net → tax → net` là một vòng phụ thuộc. Đổi tên field hoặc chia sang hai service không làm vòng biến mất.

### 5.1. Phá vòng bằng một đại lượng nguồn chung

Giả sử business rule đúng là “thuế bằng 10% **giá trước thuế**”. Khi ấy cả hai giá trị nên xuất phát từ cùng một nguồn:

```ts
import { computed, signal } from '@angular/core';

const basePrice = signal(100);

const tax = computed(() => basePrice() * 0.1);
const gross = computed(() => basePrice() + tax());
```

Đồ thị mới: `basePrice → tax → gross`, đồng thời `basePrice → gross`. Không có cạnh quay lại `basePrice`. Nếu business rule thật sự định nghĩa thuế trên **giá đã gồm thuế**, hãy diễn giải công thức toán học một cách tường minh và tính bằng một hàm thuần, thay vì tạo hai `computed` gọi nhau để “giải phương trình”.

### 5.2. Vòng có thể xuất hiện chỉ ở một nhánh động

```ts
import { computed, signal, type Signal } from '@angular/core';

const usePeer = signal(false);
let a!: Signal<number>;
let b!: Signal<number>;

a = computed(() => usePeer() ? b() + 1 : 1);
b = computed(() => a() + 1);

// Khi usePeer=false: a chỉ đọc usePeer, giá trị a=1, b=2.
// Khi usePeer=true và đọc a/b: a cần b, b cần a => vòng.
```

Điều này đặc biệt nguy hiểm vì ứng dụng có thể chạy bình thường cho một nhóm người dùng/feature flag, rồi chỉ lỗi ở nhánh hiếm. Cần review **các cạnh có thể tồn tại trong mọi nhánh**, không chỉ trace của lần render hiện tại.

## 6. Vòng phản hồi qua `effect`: nguy cơ khác với vòng `computed`

Một lỗi phổ biến là dùng hai writable Signal cùng biểu diễn một dữ kiện, sau đó dựng effect để giữ chúng “bằng nhau”:

```ts
import { effect, signal } from '@angular/core';

const quantity = signal(2);
const total = signal(0);

// PHẢN VÍ DỤ: duplicate derived state trong một writable signal.
effect(() => {
  total.set(quantity() * 100);
});

// Ở chỗ khác lại có logic suy quantity từ total:
effect(() => {
  quantity.set(total() / 100);
});
```

Về mặt kiến trúc, đây là vòng `quantity → total → quantity`. Ngay cả khi một số lần gán trùng bị bỏ qua theo so sánh bằng nhau, các rule có rounding, clamp, validation hoặc nguồn bất đồng bộ có thể gây chuỗi cập nhật không ổn định. `effect` thường được lên lịch theo ngữ cảnh Angular; không nên dùng nó như cơ chế truyền từng phép tính đồng bộ từ node này sang node khác.

Cách thay thế:

```ts
const quantity = signal(2);
const unitPrice = signal(100);
const total = computed(() => quantity() * unitPrice());

function userChangedQuantity(next: number): void {
  quantity.set(Math.max(0, Math.trunc(next)));
}
```

Ở đây:

- `quantity` là nguồn sở hữu ý định người dùng.
- `total` là kết quả tính thuần, không có quyền ghi.
- Nếu UI cho phép nhập **tổng tiền** ngược để suy số lượng, hãy thiết kế một **event handler rõ ràng** quy đổi `totalInput → quantity`, áp dụng quy tắc làm tròn và cập nhật source **một lần**. Không tạo effect hai chiều vô điều kiện.

### 6.1. Không ghi Signal bên trong một `computed`

```ts
// PHẢN VÍ DỤ — vừa tính vừa sửa source.
const safeQuantity = computed(() => {
  if (quantity() < 1) {
    quantity.set(1); // Ghi ngay trong reactive computation.
  }
  return quantity();
});
```

Angular xem `computed` và template là ngữ cảnh **đọc**; ghi Signal trong lúc tính có thể gây lỗi runtime “signal write in a disallowed context” và tạo những phép tính khó xác định. Hãy chuẩn hóa tại đường ghi:

```ts
function setQuantity(raw: number): void {
  const value = Number.isFinite(raw)
    ? Math.max(1, Math.trunc(raw))
    : 1;

  quantity.set(value);
}

const safeQuantity = computed(() => quantity());
```

Nếu phép tính chỉ trả lại một source nguyên vẹn, không nhất thiết cần `computed` bọc thêm; ví dụ trên chỉ minh họa chỗ chuyển trách nhiệm validation. Ở ứng dụng thực, nguồn có thể được expose dạng readonly tới component con, để mọi đường ghi đi qua một API riêng.

### 6.2. `effect` được dùng vào việc gì?

`effect` phù hợp với tác dụng phụ có chủ đích như đồng bộ một API bên ngoài, ghi log kiểm soát, gắn với một library chỉ nhận callback hoặc hành vi không phải dữ liệu dẫn xuất thuần. Tuy nhiên phải tránh tạo **feedback**:

```ts
// Ví dụ quan sát — không thay ngược price/coupon/lines.
effect(() => {
  console.debug('Cart total:', this.grandTotalVnd());
});
```

Trong thực tế, log có thể chứa thông tin riêng tư và callback có thể chạy nhiều lần; tránh gán thêm state từ log. Khi dùng `effect` cho IO async, cần quản lý cleanup, race và lỗi; nhiều trường hợp RxJS `switchMap`/NgRx Effect phù hợp hơn.

## 7. Phụ thuộc động: `computed` chỉ theo dõi Signal đã đọc

Angular không suy phụ thuộc theo tên biến hoặc toàn bộ source code. Nó theo dõi **các Signal thực sự được đọc trong lần chạy của derivation**. Một nhánh điều kiện có thể thêm hoặc bỏ cạnh phụ thuộc.

```ts
import { computed, signal } from '@angular/core';

const useDiscount = signal(false);
const subtotal = signal(300_000);
const discount = signal(20_000);

const payable = computed(() => {
  if (useDiscount()) {
    return subtotal() - discount();
  }

  return subtotal();
});
```

Khi `useDiscount() === false`, `payable` không đọc `discount()`; thay discount khi vẫn ở nhánh false **không bắt buộc** làm nó tính lại. Khi chuyển useDiscount sang true, lần đọc mới đọc cả subtotal và discount; sau đó thay discount sẽ invalidate kết quả.

### 7.1. Timeline phụ thuộc động

| Bước | Hành động | Phụ thuộc của lần tính gần nhất | `payable()` |
| --- | --- | --- | --- |
| 1 | Đọc lần đầu, `useDiscount=false` | useDiscount, subtotal | 300.000 |
| 2 | `discount.set(50_000)`; đọc lại | Vẫn không cần discount | 300.000 |
| 3 | `useDiscount.set(true)`; đọc lại | useDiscount, subtotal, discount | 250.000 |
| 4 | `discount.set(60_000)`; đọc lại | useDiscount, subtotal, discount | 240.000 |
| 5 | `useDiscount.set(false)`; đọc lại | useDiscount, subtotal | 300.000 |

Điều này giúp tránh việc tính lại không cần thiết, nhưng cũng khiến các vòng phụ thuộc **có điều kiện** khó thấy khi review. Cần kiểm tra cả nhánh được bật bằng feature flag, quyền hoặc trạng thái đăng nhập.

### 7.2. Cẩn thận khi dùng `untracked`

`untracked` cho phép đọc Signal **không tạo cạnh phụ thuộc** trong một reactive computation:

```ts
import { computed, signal, untracked } from '@angular/core';

const count = signal(0);
const debugLabel = signal('cart');
const doubled = computed(() => {
  const value = count();

  // Nhãn chỉ dành cho quan sát; đổi nhãn không cần tính lại doubled.
  const label = untracked(() => debugLabel());
  console.debug(label, value);

  return value * 2;
});
```

Tuy nhiên, **`untracked` không phải mẹo “chặt vòng” đúng nghĩa**. Nếu kết quả của `computed` **thật sự phụ thuộc** vào Signal bị untracked, che cạnh sẽ tạo dữ liệu stale.

```ts
// PHẢN VÍ DỤ: UI cần locale nhưng locale bị bỏ khỏi dependency graph.
const text = computed(() => {
  const language = untracked(() => locale());
  return language === 'vi' ? 'Xin chào' : 'Hello';
});
```

Nếu chỉ đổi `locale`, `text` có thể không được invalidation. Cách đúng là đọc `locale()` bình thường trong computed; chỉ dùng `untracked` cho giá trị thực sự **không ảnh hưởng đến kết quả dẫn xuất** hoặc cần bỏ khỏi tracking có lý do được ghi rõ.

## 8. `linkedSignal`: có thể ghi nhưng vẫn liên kết với nguồn

Một `computed` là readonly. Điều này phù hợp cho subtotal, discount hoặc total. Nhưng không phải trạng thái phụ thuộc nào cũng readonly: người dùng có thể chọn một mục trong danh sách, và khi danh sách thay đổi, mục đang chọn có thể cần được giữ hoặc reset.

| Trường hợp | Lựa chọn |
| --- | --- |
| Đầu ra hoàn toàn do nguồn quyết định, người dùng không được ghi | `computed` |
| Người dùng có thể thay đổi, nhưng giá trị cần thích ứng khi nguồn khác đổi | `linkedSignal` nếu API version hỗ trợ |
| Giá trị độc lập do action/user sở hữu | `signal` |
| Cần gọi HTTP/tác vụ bất đồng bộ | Observable + flattening/NgRx Effect/resource theo version, không nhét IO vào computed |

### 8.1. Giữ lựa chọn khi danh sách đổi

Giả sử một danh sách khóa học khả dụng có thể thay đổi khi bộ lọc thay đổi. Người dùng chọn khóa học B; nếu B vẫn còn trong danh sách mới, ta giữ lựa chọn. Nếu B biến mất, chuyển sang khóa học đầu tiên còn lại.

```ts
import { computed, linkedSignal, signal } from '@angular/core';

interface CourseOption {
  id: string;
  name: string;
}

class CoursePickerState {
  readonly options = signal<readonly CourseOption[]>([
    { id: 'A', name: 'Angular' },
    { id: 'B', name: 'RxJS' }
  ]);

  readonly selectedId = linkedSignal<
    readonly CourseOption[],
    string | null
  >({
    source: () => this.options(),
    computation: (options, previous) => {
      const oldId = previous?.value ?? null;

      return oldId !== null &&
        options.some(option => option.id === oldId)
        ? oldId
        : options[0]?.id ?? null;
    }
  });

  readonly selectedCourse = computed(() =>
    this.options().find(
      option => option.id === this.selectedId()
    ) ?? null
  );

  choose(id: string): void {
    if (this.options().some(option => option.id === id)) {
      this.selectedId.set(id);
    }
  }

  replaceOptions(options: readonly CourseOption[]): void {
    this.options.set(options);
  }
}
```

Diễn biến:

```ts
const picker = new CoursePickerState();

console.log(picker.selectedId()); // 'A'
picker.choose('B');
console.log(picker.selectedId()); // 'B'

// B vẫn ở danh sách mới nên lựa chọn được giữ.
picker.replaceOptions([
  { id: 'B', name: 'RxJS mới' },
  { id: 'C', name: 'NgRx' }
]);
console.log(picker.selectedId()); // 'B'

// B biến mất, lựa chọn reset về mục đầu tiên.
picker.replaceOptions([
  { id: 'C', name: 'NgRx' }
]);
console.log(picker.selectedId()); // 'C'

picker.replaceOptions([]);
console.log(picker.selectedId()); // null
```

### 8.2. Tại sao đoạn code không tạo vòng?

Đồ thị:

```mermaid
flowchart LR
  O["options: writable signal"] --> S["selectedId: linkedSignal"]
  O --> V["selectedCourse: computed"]
  S --> V
  V --> UI["template"]
  CLICK["choose(id): user event"] --> S
```

Trong `computation` của `linkedSignal`, ta **không đọc `this.selectedId()`**. Thay vào đó, API truyền `previous?.value` như một **snapshot giá trị cũ**, để quyết định có thể giữ lựa chọn hay không. `previous.value` không phải một lệnh đọc lại chính node đang tính, nên không tạo vòng `selectedId → selectedId`.

`choose(id)` là một **event handler**, gọi `selectedId.set(id)` khi user chọn. Đây không phải phép ghi ở trong `computed`/`linkedSignal.computation`. Khi options đổi, cơ chế linkedSignal tính lại theo nguồn và tự giữ/reset.

**Lưu ý phiên bản:** `linkedSignal` được đánh dấu stable từ Angular v20.0; ký hiệu generic `linkedSignal<S,D>({source, computation})` dựa trên API hiện hành. Ở ứng dụng v19, cần xác minh chính xác trạng thái/API có sẵn; không giả định mọi dự án có cùng chữ ký và đảm bảo compatibility.

### 8.3. Khi nào không cần `linkedSignal`?

Nếu chỉ cần “mục đầu tiên của danh sách” và người dùng không được chọn khác:

```ts
const firstCourse = computed(() => options()[0] ?? null);
```

`computed` là đủ. Nếu lựa chọn độc lập và không cần reset theo nguồn, một `signal<string | null>(null)` có thể phù hợp. Dùng `linkedSignal` khi trạng thái **vừa có quyền ghi của người dùng vừa có quy tắc chuyển khi source đổi**, chứ không dùng để thay tất cả `computed`.

## 9. Chống phụ thuộc ngược qua selector và HTTP

Một nguồn dữ liệu bất đồng bộ thường đến từ HTTP/Observable hoặc NgRx Store. `computed` nên **chỉ đọc một state đã ổn định về kiểu**, không tự mở subscription mới hoặc dispatch action khi được đọc.

### 9.1. Observable → Signal → computed

Ví dụ service có phương thức `searchCourses(query)` trả Observable từ HTTP, và `query$` là luồng từ khóa đã chuẩn hóa. Khi query mới tới, chỉ kết quả mới nhất cần cập nhật UI:

```ts
import { Component, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith, switchMap } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type LoadState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string };

@Component({
  selector: 'app-course-search-state',
  standalone: true,
  template: `
    <button (click)="search('angular')">Tìm Angular</button>
    <button (click)="search('rxjs')">Tìm RxJS</button>
    <p>Số kết quả: {{ count() }}</p>
  `
})
export class SearchViewStateComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');
  private readonly query$ = toObservable(this.query);

  readonly state = toSignal(
    this.query$.pipe(
      switchMap(query => {
        if (!query) return of<LoadState>({ kind: 'idle' });

        return this.http.get<Course[]>('/api/courses', {
          params: { q: query }
        }).pipe(
          map(items => ({
            kind: 'success' as const,
            query,
            items
          })),
          catchError(() =>
            of<LoadState>({ kind: 'error', query })
          ),
          startWith({ kind: 'loading' } as const)
        );
      })
    ),
    { initialValue: { kind: 'idle' } as LoadState }
  );

  readonly visibleItems = computed(() => {
    const current = this.state();
    return current.kind === 'success' ? current.items : [];
  });

  readonly count = computed(() => this.visibleItems().length);

  search(query: string): void {
    this.query.set(query.trim());
  }
}
```

Ví dụ này giả định ứng dụng đã cung cấp `provideHttpClient()`. `toObservable(this.query)` tạo đường từ Signal đầu vào sang Observable (các cập nhật Signal liên tiếp trong cùng lượt ổn định có thể được gộp theo cơ chế scheduling); `switchMap` quản lý HTTP còn hiệu lực; `toSignal` đưa state từ Observable trở lại graph Signals và quản lý subscription theo injection context component. Các field được khai báo theo đúng thứ tự nguồn → Observable → state → computed. Không gọi `toObservable` hoặc `toSignal` lặp trong một `computed`.

**Đường đi một chiều:** query event → `switchMap` HTTP → `LoadState` → `toSignal` → `visibleItems` → `count` → template. Không có thao tác “count thay đổi → tự gọi lại HTTP” hoặc “visibleItems đổi → ghi lại query”. Nếu muốn refresh, phát **một action/trigger riêng** ở biên đầu vào.

### 9.2. Vì sao không gọi HTTP bên trong computed?

```ts
// PHẢN VÍ DỤ: tạo tác vụ bất đồng bộ trong hàm dẫn xuất.
const results = computed(() => {
  const query = searchQuery();
  api.searchCourses(query).subscribe(items => {
    resultItems.set(items);
  });
  return resultItems();
});
```

Khi `searchQuery` đổi, computation có thể mở thêm subscription; kết quả tới muộn cập nhật `resultItems`, có thể làm `results` invalidation và chạy tiếp. Hệ quả là luồng khó hủy, lỗi khó bắt, có nguy cơ vòng và nhiều request ngoài dự kiến. Dùng `switchMap`/`toSignal` hoặc NgRx Effect để sở hữu IO, còn `computed` chỉ dùng dữ liệu đã sẵn có.

### 9.3. NgRx selector là dữ liệu dẫn xuất của store

NgRx reducer chịu trách nhiệm cập nhật **state nguồn** theo action, còn selector tạo giá trị dẫn xuất. Với Angular Signals, bạn có thể chọn `store.selectSignal(selector)` nếu version NgRx hỗ trợ, hoặc `toSignal(store.select(selector), ...)` tùy kiến trúc dự án.

```ts
// Ví dụ ý tưởng trong component có store đã inject:
readonly cartState = this.store.selectSignal(selectCartState);
readonly itemCount = computed(() =>
  this.cartState().lines.reduce(
    (count, line) => count + line.quantity,
    0
  )
);
```

**Không dispatch action trong `computed`:**

```ts
// PHẢN VÍ DỤ: selector/cartState có thể đổi do action này,
// gây vòng phản hồi khi computed được đọc lại.
readonly count = computed(() => {
  const count = this.cartState().lines.length;
  this.store.dispatch(CartActions.countCalculated({ count }));
  return count;
});
```

Nếu cả Store và component cùng giữ writable state cho một con số dẫn xuất, hãy xác định **nơi sở hữu nguồn**. Một selector/`computed` là đủ cho số đếm; chỉ phát action khi có **ý định người dùng** hoặc kết quả tác vụ cần lưu vào state nguồn.

## 10. Hiệu năng, equality và tính bất biến

### 10.1. Memoization không sửa được mutation sai

`signal()` và `computed()` so sánh thay đổi theo cơ chế equality của Signal; mặc định sử dụng so sánh tương đương `Object.is`. Nếu bạn sửa array/object **tại chỗ** mà không gọi một thao tác cập nhật hợp lệ tạo tham chiếu mới, các consumer có thể không được invalidation như kỳ vọng.

```ts
const lines = signal([
  { sku: 'A', quantity: 1 }
]);

const count = computed(() =>
  lines().reduce((sum, line) => sum + line.quantity, 0)
);

// PHẢN VÍ DỤ: đột biến object trong array cũ.
lines()[0].quantity = 3;
// Không có notification cập nhật Signal phù hợp chỉ từ phép gán này.
```

Cách an toàn:

```ts
lines.update(current =>
  current.map(line =>
    line.sku === 'A'
      ? { ...line, quantity: 3 }
      : line
  )
);
```

`asReadonly()` ngăn caller dùng `set/update` qua API Signal nhưng không bảo vệ khỏi **deep mutation** của object đang được giữ. Khi state phức tạp, giữ quy tắc bất biến trong reducer/service và kiểm thử đường cập nhật.

### 10.2. Cấu trúc DAG giúp giảm tính toán dư

Nếu nhiều phần giao diện cần cùng phép lọc nặng:

```ts
readonly visibleProducts = computed(() =>
  this.products().filter(product =>
    product.category === this.category()
  )
);

readonly visibleCount = computed(() =>
  this.visibleProducts().length
);

readonly visibleTotal = computed(() =>
  this.visibleProducts().reduce(
    (sum, product) => sum + product.price,
    0
  )
);
```

Cả `visibleCount` và `visibleTotal` dùng **một kết quả dẫn xuất chung** `visibleProducts`. Không cần lọc lại trong từng computed. Nếu không ai đọc `visibleTotal`, Angular không cần tính phần tổng ấy; nếu data không đổi, nhiều lần đọc `visibleProducts` có thể dùng kết quả memoized.

Dùng `computed` từng node nhỏ **theo ý nghĩa nghiệp vụ**, nhưng cũng tránh chia thành hàng trăm node một dòng không tạo giá trị đọc hiểu. Đồ thị tốt giúp trả lời được “node nào thay khi nguồn nào đổi?”.

### 10.3. Custom equality có thể che thay đổi thật

`computed` và `signal` hỗ trợ custom equality trong những API tương ứng. Ví dụ dữ liệu dẫn xuất là một mảng ID đã lọc:

```ts
import { computed, signal } from '@angular/core';

const products = signal<readonly { id: string; active: boolean }[]>([]);
const activeIds = computed(
  () => products().filter(p => p.active).map(p => p.id),
  {
    equal: (a, b) =>
      a.length === b.length &&
      a.every((id, index) => id === b[index])
  }
);
```

Nếu đầu ra thật sự chỉ là **mảng ID**, comparator dựa trên ID là hợp lý: các thay đổi khác của product không làm kết quả khác. Nhưng nếu computed trả về cả giá, tên, quyền hoặc stock mà comparator vẫn chỉ so ID, UI có thể **giữ dữ liệu stale**. Equality phải đúng với **toàn bộ dữ liệu quan sát được** của node, không phải một mẹo giảm render bằng mọi giá.

### 10.4. Tên biến và ranh giới giúp review

Tên như `rawLines`, `pricedLines`, `subtotalVnd`, `discountVnd`, `afterDiscountVnd`, `grandTotalVnd` biểu diễn những tầng khác nhau. Đừng tạo `total` ở nhiều service với ba ngữ nghĩa khác nhau. Khi review một node, chỉ cần đọc những source/computed mà node đó gọi; nếu thấy đọc ngược một node downstream hoặc ghi source trong derivation, cần điều chỉnh thiết kế.

## 11. Kiểm thử `computed` và đồ thị phụ thuộc

Với phép tính Signal thuần, không nhất thiết cần TestBed. Có thể tạo `signal`/`computed` trong Jasmine hoặc Jest rồi đọc trực tiếp. Những test này kiểm chứng **giá trị, invalidation và số lần computation**, khác với test giao diện DOM.

### 11.1. Lazy và memoized

```ts
import { computed, signal } from '@angular/core';

it('computed chỉ tính khi đọc và memoize kết quả', () => {
  const source = signal(2);
  let runs = 0;

  const squared = computed(() => {
    runs++;
    return source() ** 2;
  });

  expect(runs).toBe(0);
  expect(squared()).toBe(4);
  expect(squared()).toBe(4);
  expect(runs).toBe(1);

  source.set(3);
  expect(runs).toBe(1);
  expect(squared()).toBe(9);
  expect(runs).toBe(2);
});
```

Test này không khẳng định mọi consumer đều recompute đồng bộ ngay khi source đổi. `computed` ghi nhớ và tính khi được đọc trong trạng thái cache không hợp lệ.

### 11.2. Dynamic dependencies được thêm và bỏ đúng

```ts
import { computed, signal } from '@angular/core';

it('chỉ theo dõi nhánh Signal thực sự được đọc', () => {
  const useA = signal(true);
  const a = signal(10);
  const b = signal(20);
  let runs = 0;

  const chosen = computed(() => {
    runs++;
    return useA() ? a() : b();
  });

  expect(chosen()).toBe(10);
  expect(runs).toBe(1);

  b.set(21); // Nhánh không được đọc trong lần tính gần nhất.
  expect(chosen()).toBe(10);
  expect(runs).toBe(1);

  useA.set(false);
  expect(chosen()).toBe(21);
  expect(runs).toBe(2);

  a.set(11); // a không còn thuộc nhánh hiện hành.
  expect(chosen()).toBe(21);
  expect(runs).toBe(2);
});
```

Test quan trọng vì một nhánh condition ẩn có thể thêm phụ thuộc mới hoặc thậm chí tạo vòng khi tính năng được bật.

### 11.3. Chuỗi DAG cho kết quả đúng

```ts
it('giỏ hàng tính theo một chiều từ source đến total', () => {
  const model = new CartSummaryComponent();

  expect(model.subtotalVnd()).toBe(320_000);
  expect(model.discountVnd()).toBe(32_000);
  expect(model.afterDiscountVnd()).toBe(288_000);
  expect(model.shippingVnd()).toBe(20_000);
  expect(model.grandTotalVnd()).toBe(308_000);

  model.increase('A');

  expect(model.subtotalVnd()).toBe(440_000);
  expect(model.discountVnd()).toBe(44_000);
  expect(model.grandTotalVnd()).toBe(416_000);

  model.setDelivery('express');
  expect(model.grandTotalVnd()).toBe(426_000);
});
```

Vì ví dụ `CartSummaryComponent` không dùng `inject` hoặc constructor lifecycle để tính giá, test có thể tạo instance trực tiếp và kiểm tra phép tính. Với component thực tế có dependencies Angular, hãy dùng `TestBed`; không lấy test này làm bằng chứng DOM đã render đúng.

### 11.4. `linkedSignal` giữ chọn hợp lệ và reset chọn không hợp lệ

```ts
it('linkedSignal giữ lựa chọn nếu còn tồn tại', () => {
  const picker = new CoursePickerState();

  picker.choose('B');
  expect(picker.selectedId()).toBe('B');

  picker.replaceOptions([
    { id: 'C', name: 'NgRx' },
    { id: 'B', name: 'RxJS mới' }
  ]);
  expect(picker.selectedId()).toBe('B');
  expect(picker.selectedCourse()?.name).toBe('RxJS mới');

  picker.replaceOptions([{ id: 'C', name: 'NgRx' }]);
  expect(picker.selectedId()).toBe('C');

  picker.replaceOptions([]);
  expect(picker.selectedId()).toBeNull();
});
```

Đoạn test yêu cầu phiên bản Angular có `linkedSignal` theo API ví dụ. Nó chứng minh quy tắc bảo toàn lựa chọn dựa trên `previous.value`, không cần effect đọc/ghi lại chính selectedId.

### 11.5. Kiểm thử cập nhật bất biến

```ts
it('thay đổi số lượng tạo array mới thay vì sửa object cũ', () => {
  const model = new CartSummaryComponent();
  const before = model.lines();
  const lineA = before.find(item => item.sku === 'A')!;

  model.increase('A');

  expect(model.lines()).not.toBe(before);
  expect(model.lines().find(item => item.sku === 'A')).not.toBe(lineA);
  expect(lineA.quantity).toBe(2);
  expect(model.lines().find(item => item.sku === 'A')?.quantity).toBe(3);
});
```

Nếu một refactor sửa array tại chỗ, test này giúp phát hiện việc vi phạm mô hình source → derived.

### 11.6. Test RxJS cancellation và DOM riêng với logic DAG

```ts
import { Subject, switchMap } from 'rxjs';

it('response cũ không đi vào state khi request bị thay thế', () => {
  const query$ = new Subject<'old' | 'new'>();
  const old$ = new Subject<string>();
  const latest$ = new Subject<string>();
  const received: string[] = [];

  const sub = query$.pipe(
    switchMap(query => query === 'old' ? old$ : latest$)
  ).subscribe(value => received.push(value));

  query$.next('old');
  query$.next('new');
  old$.next('stale');
  latest$.next('fresh');

  expect(received).toEqual(['fresh']);
  sub.unsubscribe();
});
```

`switchMap` giữ quan hệ giữa query và HTTP, còn `computed` giữ quan hệ giữa state và giá trị hiển thị. Test RxJS ở đây không thay thế test Signals. Với component Angular, có thể bổ sung TestBed: thay source, gọi `fixture.whenStable()` hoặc trigger render theo cơ chế version, rồi xác nhận DOM; không dùng một test DOM để suy ra mọi edge DAG đều đúng.

### 11.7. Có nên viết test cố tình tạo vòng?

Không nên đưa một `computed` tự gọi nó vào suite chạy thực tế chỉ để “chắc chắn framework ném lỗi”: điều đó có thể tạo đệ quy nguy hiểm, phụ thuộc version và không cung cấp bảo đảm kiến trúc. Hãy viết test cho **hành vi có thể quan sát** (giá trị, quyền ghi, nhánh động, rollback không xảy ra), review sơ đồ dependency và đặt quy tắc code review không side effect trong derivation.

## 12. Bài thực hành: sửa vòng dẫn xuất của màn hình đặt hàng

Ứng dụng Angular có các source:

- `cartLines`: mảng item chứa `unitPriceVnd` và `quantity`.
- `coupon`: `'NONE' | 'SAVE10'`.
- `delivery`: `'standard' | 'express'`.
- `selectedDeliveryId`: lựa chọn có thể đổi theo người dùng, nhưng danh sách phương thức giao hàng khả dụng có thể thay khi địa chỉ thay đổi.
- `orderApi.save(...)`: HTTP Observable ghi đơn hàng, có thể trả chậm hoặc lỗi.

Code ban đầu:

```ts
const subtotal = signal(0);
const discount = signal(0);
const shipping = signal(0);
const payable = signal(0);

effect(() => {
  subtotal.set(
    cartLines().reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    )
  );
});

effect(() => {
  discount.set(coupon() === 'SAVE10'
    ? Math.floor(subtotal() * 0.1)
    : 0
  );
});

effect(() => {
  shipping.set(payable() > 500_000 ? 0 : 20_000);
});

effect(() => {
  payable.set(subtotal() - discount() + shipping());
});
```

**Yêu cầu:**

1. Vẽ đồ thị phụ thuộc của code ban đầu, chỉ ra vòng đang đi qua `shipping` và `payable`. Vì sao các WritableSignal duplicate source dễ gây trạng thái trung gian không nhất quán?
2. Chuyển `subtotal`, `discount`, `shipping` và `payable` thành `computed` với đồ thị một chiều. Dùng quy tắc giảm giá/giao hàng của mục 4.
3. Với dữ liệu `A: 120.000 × 2` và `B: 80.000 × 1`, coupon SAVE10, giao thường, tính chính xác subtotal/discount/afterDiscount/shipping/payable.
4. Nếu user đổi sang giao nhanh mà không thay giỏ hàng, những node nào **cần** thay và node nào **không cần** tính lại?
5. Thiết kế `linkedSignal` cho `selectedDeliveryId`: giữ lựa chọn nếu danh sách nguồn còn ID đó, ngược lại chọn item đầu tiên hoặc `null`. Không đọc `selectedDeliveryId()` bên trong chính computation.
6. Lệnh `orderApi.save` phải chạy ở đâu? Vì sao không gọi `save().subscribe()` trong `computed(() => payable())`?
7. Nêu kiểm thử cần có cho nhánh subtotal chưa đủ điều kiện coupon, nhánh miễn phí ship, danh sách delivery rỗng và response HTTP tới muộn.

### Tự đối chiếu

Đồ thị code cũ có các cạnh:

```text
cartLines -> subtotal -> discount -> payable
                   \--------------> payable
payable ------------> shipping ----> payable   [VÒNG]
```

`shipping` được tính từ `payable` **đã gồm shipping** rồi lại góp vào `payable`. Đây vừa là vòng phụ thuộc vừa sai ý nghĩa nếu quy tắc miễn phí giao phải dựa trên **số tiền sau giảm, trước phí giao**.

Phương án DAG:

```text
cartLines -> subtotal --------> discount
                |                  |
                +--> afterDiscount <+
coupon ----------------------------^
afterDiscount --> shipping <-- delivery
afterDiscount --> payable  <-- shipping
```

**Kết quả dữ liệu:** subtotal 320.000, discount 32.000, afterDiscount 288.000, shipping 20.000, payable **308.000 VND**. Khi chỉ đổi giao thường sang nhanh, `shipping` thay thành 30.000 và `payable` thay thành **318.000 VND**. `pricedLines`/`subtotal`/`discount`/`afterDiscount` không cần tính lại do không phụ thuộc `delivery`.

Với lựa chọn delivery, `linkedSignal({source: availableOptions, computation: (options, previous) => ...})` cho phép giữ `previous.value` khi còn trong danh sách. `orderApi.save` phải nằm ở event handler hoặc luồng action/effect có xử lý retry/cancellation/confirm, không nằm trong computed; nếu một lệnh ghi bắt buộc hoàn thành, không tự dùng `switchMap` như thể hủy client đồng nghĩa rollback server.

Kiểm thử cần xác nhận đơn 0 VND không phí ship, subtotal dưới 200.000 không được discount, sau giảm từ 500.000 trở lên thì giao thường miễn ship, lựa chọn delivery biến mất sẽ reset, và response của request cũ không cập nhật UI khi nghiệp vụ chỉ cho phép request hiện hành.

## 13. Checklist tổ chức chuỗi `computed`

Trước khi merge một thay đổi Angular Signals, hãy kiểm tra:

- Đã chỉ rõ **nguồn nào được quyền ghi** và **giá trị nào có thể tính lại** chưa?
- Có node `computed` nào gọi chính nó trực tiếp hoặc gọi một node về sau lại đọc nó không?
- Đã vẽ **đồ thị DAG** và kiểm tra cả nhánh phụ thuộc động, không chỉ trường hợp đang render?
- Có dùng `effect` để sao chép derived state sang một writable signal khác mà một `computed` là đủ không?
- Có câu lệnh `set/update` bên trong `computed` hoặc `linkedSignal.computation` không?
- Có `subscribe`/HTTP/dispatch action trong derivation gây side effect hay vòng phản hồi không?
- Có dùng `untracked` để che một phụ thuộc thật sự có ảnh hưởng đến output không?
- Mọi phép chuẩn hóa dữ liệu user có nằm tại **đường ghi/handler** và không tạo vòng đồng bộ hai chiều không?
- Nếu người dùng cần chỉnh một giá trị phụ thuộc, đã cân nhắc `linkedSignal` cùng quy tắc reset/preserve rõ ràng chưa?
- `linkedSignal` có dùng `previous.value` thay vì đọc lại chính giá trị đang tính không? API đã được đối chiếu với version dự án chưa?
- Khi object/array thay đổi, code có cập nhật **bất biến** để notify dependents không?
- Custom `equal` có xét tất cả phần dữ liệu đầu ra mà consumer quan sát không?
- Dữ liệu bất đồng bộ có được đưa vào graph qua `toSignal`/selector với `loading/error` rõ ràng, thay vì mở subscription trong computed không?
- Unit test có xác nhận lazy/memoized, nhánh phụ thuộc động, kết quả số học, thay đổi một source và lựa chọn sau khi nguồn đổi không?
- Test RxJS cancellation và test Angular DOM có được thực hiện ở tầng phù hợp, không đánh đồng chúng với test thuần của DAG không?

## 14. Tài liệu tham khảo và nguyên tắc cuối

Các tài liệu chính thức hữu ích để đối chiếu API với phiên bản dự án:

- [Angular — Signals, computed, dynamic dependencies và untracked](https://angular.dev/guide/signals).
- [Angular — Dependent state with linkedSignal](https://angular.dev/guide/signals/linked-signal).
- [Angular — linkedSignal API](https://angular.dev/api/core/linkedSignal).
- [Angular — NG0600: Signal write in a disallowed context](https://angular.dev/errors/NG0600).
- [Angular — RxJS interop với Signals](https://angular.dev/ecosystem/rxjs-interop).

**Ghi nhớ:** một chuỗi `computed` tốt có **hướng dữ liệu rõ ràng**: nguồn có quyền ghi → phép tính thuần, readonly → giao diện. `computed` là lazy và memoized, với các cạnh phụ thuộc được ghi nhận động; vì thế mọi nhánh điều kiện đều phải được kiểm tra để tránh vòng. `linkedSignal` giải quyết trường hợp đặc biệt “giá trị phụ thuộc nhưng người dùng vẫn được chọn”, còn `effect`/RxJS/NgRx Effect có trách nhiệm riêng đối với side effect hoặc IO. Khi đồ thị không có vòng và quyền ghi được kiểm soát, trạng thái trở nên dễ kiểm thử và ít xuất hiện các phản hồi bất ngờ.
