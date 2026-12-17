# Phụ thuộc động theo nhánh điều kiện trong computed

Trong Angular, `computed` tạo một **Signal dẫn xuất chỉ đọc** từ những Signal khác. Ví dụ, giá hiển thị có thể phụ thuộc vào giá gốc; nhưng **chỉ khi bật chương trình khuyến mãi**, nó mới cần đọc thêm tỷ lệ giảm giá. Khi tắt khuyến mãi, thay đổi tỷ lệ giảm giá không nên bắt ứng dụng tính lại giá hiển thị.

Điểm đặc biệt của Angular Signals là **dependency của `computed` được xác định động theo các Signal thật sự được đọc trong lần tính hiện tại**, không phải theo toàn bộ tên Signal xuất hiện trong mã nguồn. Khi chương trình đi sang nhánh `if` khác, tập dependency có thể thay đổi.

Bài này thuộc chương **Giá trị dẫn xuất** của module **ANGULAR_REACTIVE_PROGRAMMING**. Kiến thức được đặt trong bối cảnh Angular Signals, RxJS và NgRx: tách trạng thái đồng bộ khỏi luồng sự kiện bất đồng bộ, chọn lúc cần cập nhật, tránh việc tạo request không cần thiết và kiểm thử chính xác các chuyển trạng thái. Trọng tâm là **phụ thuộc động trong `computed`**, với `linkedSignal` và RxJS là các phần đối chiếu có liên quan.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích `computed` là **lazy**, **memoized** và chỉ đọc những dependency được truy cập trong lần chạy tính toán.
- Dự đoán tập dependency của một `computed` có các nhánh `if`, toán tử ba ngôi, `&&` hoặc `??`.
- Mô tả lúc đổi nhánh, dependency mới được thêm và dependency cũ không còn được theo dõi cho lần tính hiện tại.
- Viết component Angular có giá trị dẫn xuất theo nhiều điều kiện mà không cần cập nhật thủ công bằng `effect`.
- Phân biệt state dẫn xuất chỉ đọc `computed` với state có thể ghi `linkedSignal` và sự kiện RxJS cần xử lý từng lần.
- Tránh các lỗi đọc Signal quá sớm, mutate object tại chỗ, tạo side effect trong `computed` và đặt logic bất đồng bộ trong hàm tính.
- Kiểm thử cả **giá trị đầu ra** lẫn **số lần hàm tính được gọi** khi dependency ở nhánh đang hoạt động hoặc không hoạt động thay đổi.

## 1. Nhắc lại cơ chế của computed

`computed` nhận một **hàm tính đồng bộ** và tạo ra một `Signal<T>` chỉ đọc:

~~~ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPrice = signal(120_000);

const total = computed(() => quantity() * unitPrice());

console.log(total()); // 240000

quantity.set(3);

console.log(total()); // 360000
~~~

Khi `total()` được đọc lần đầu, Angular chạy hàm tính và theo dõi những Signal được đọc: `quantity()` và `unitPrice()`. Kết quả được cache. Nếu không có dependency nào thay đổi, những lần đọc tiếp theo sử dụng kết quả đã cache.

`computed` có ba tính chất nền tảng:

1. **Lazy (tính khi cần):** khai báo `computed(...)` không nhất thiết làm hàm tính chạy ngay. Hàm được thực thi khi giá trị được đọc và cần tính.
2. **Memoized (lưu kết quả):** sau khi tính, giá trị được giữ lại để các lần đọc tiếp không cần chạy lại hàm khi các dependency liên quan chưa thay đổi.
3. **Theo dõi dependency động:** tập Signal được theo dõi phụ thuộc vào **đường thực thi thật sự đi qua**, gồm những nhánh điều kiện đã được chọn.

`computed` khác một biến JavaScript thông thường:

~~~ts
const initialTotal = quantity() * unitPrice(); // Snapshot.
const reactiveTotal = computed(() => quantity() * unitPrice());
~~~

`initialTotal` là số được tính ngay tại thời điểm biểu thức chạy; nó không tự cập nhật. `reactiveTotal()` là phép tính dẫn xuất từ các Signal tại thời điểm giá trị được yêu cầu.

> **Nguyên tắc:** Một `computed` chỉ phụ thuộc vào những Signal đã được **đọc trong quá trình tính toán mới nhất** của nó. Việc một Signal được nhắc tới ở nhánh không chạy **không làm nó trở thành dependency**.

## 2. Ví dụ cốt lõi: bật/tắt chi tiết làm đổi dependency

Giả sử có nhãn sản phẩm. Ở chế độ thu gọn chỉ hiển thị tên; ở chế độ mở rộng hiển thị tên kèm mô tả.

~~~ts
import { computed, signal } from '@angular/core';

const showDetails = signal(false);
const title = signal('Sách Angular');
const description = signal('Lập trình phản ứng');

const label = computed(() => {
  if (showDetails()) {
    return title() + ' — ' + description();
  }

  return title();
});
~~~

**Lần đọc đầu**, `showDetails()` là false. Angular chạy nhánh `return title()`:

- `showDetails` **được đọc** → là dependency.
- `title` **được đọc** → là dependency.
- `description` **không được đọc** → chưa là dependency.

~~~ts
console.log(label()); // Sách Angular

description.set('Signals và RxJS');

console.log(label()); // Sách Angular, không cần tính lại do description.
~~~

Khi người dùng mở rộng chi tiết:

~~~ts
showDetails.set(true);

console.log(label());
// Sách Angular — Signals và RxJS
~~~

Lần tính mới chạy nhánh true và đọc đủ ba Signal: `showDetails`, `title` và `description`. Từ lúc đó, thay đổi `description` có thể làm `label` bị đánh dấu không còn hợp lệ và được tính lại ở lần đọc cần thiết.

Khi đóng chi tiết lần nữa:

~~~ts
showDetails.set(false);
console.log(label()); // Sách Angular
~~~

Lần tính này chỉ đọc `showDetails` và `title`. Dependency `description` của nhánh true **bị loại khỏi tập dependency hiện hành** sau lần tính mới. Vì vậy, các thay đổi `description` tiếp theo không phải lý do tính lại `label` khi nhánh thu gọn vẫn được sử dụng.

### 2.1. Diễn tiến theo thời gian

| Bước | Thao tác | Nhánh chạy ở lần tính cần thiết | Dependency hiện hành sau khi đọc `label()` | Giá trị nhãn |
| --- | --- | --- | --- | --- |
| 1 | Đọc `label()` khi `showDetails=false` | Thu gọn | `showDetails`, `title` | “Sách Angular” |
| 2 | `description.set('Signals và RxJS')` | Chưa cần chạy lại | Không đổi | “Sách Angular” |
| 3 | `showDetails.set(true)` rồi đọc `label()` | Chi tiết | `showDetails`, `title`, `description` | “Sách Angular — Signals và RxJS” |
| 4 | `description.set('NgRx')` rồi đọc `label()` | Chi tiết | Cả ba | “Sách Angular — NgRx” |
| 5 | `showDetails.set(false)` rồi đọc `label()` | Thu gọn | `showDetails`, `title` | “Sách Angular” |
| 6 | `description.set('Mô tả mới')` | Không cần tính lại nhãn | Không đổi | “Sách Angular” |

**Điểm tinh tế:** Đổi `showDetails` làm giá trị dẫn xuất bị đánh dấu cần tính lại; việc **thực sự tính lại** diễn ra khi có consumer đọc giá trị, ví dụ template hoặc một `computed` khác. Đừng hiểu bảng này là Angular chạy hàm tính ngay lập tức ở mỗi lời gọi `set`.

### 2.2. Dependency graph thay đổi theo nhánh

~~~mermaid
flowchart TB
  subgraph A["Khi showDetails = false"]
    A1[showDetails] --> A3[label computed]
    A2[title] --> A3
    A4[description] -. không được đọc .-> A3
  end
  subgraph B["Khi showDetails = true"]
    B1[showDetails] --> B4[label computed]
    B2[title] --> B4
    B3[description] --> B4
  end
~~~

Đây không phải hai `computed` khác nhau: chỉ có **một `label`**, nhưng danh sách dependency của nó được thiết lập lại khi hàm tính chạy trên một đường điều kiện khác.

## 3. Kiểm chứng bằng bộ đếm số lần tính

Trong kiểm thử, ta có thể dùng một biến đếm để **quan sát** số lần hàm tính được thực thi. Đếm số lần chạy không nên là side effect nghiệp vụ trong `computed` ở sản phẩm; ở đây nó chỉ là công cụ chẩn đoán.

~~~ts
import { computed, signal } from '@angular/core';

const details = signal(false);
const name = signal('A');
const note = signal('B');

let evaluations = 0;

const display = computed(() => {
  evaluations += 1; // Chỉ dùng trong test.
  return details()
    ? name() + ':' + note()
    : name();
});

expect(evaluations).toBe(0); // Lazy: chưa đọc.

expect(display()).toBe('A');
expect(evaluations).toBe(1);

expect(display()).toBe('A');  // Lấy cache.
expect(evaluations).toBe(1);

note.set('C');                 // Nhánh false không đọc note.
expect(display()).toBe('A');
expect(evaluations).toBe(1);

details.set(true);
expect(display()).toBe('A:C');
expect(evaluations).toBe(2);

note.set('D');                 // Nhánh true đang đọc note.
expect(display()).toBe('A:D');
expect(evaluations).toBe(3);

details.set(false);
expect(display()).toBe('A');
expect(evaluations).toBe(4);

note.set('E');
expect(display()).toBe('A');
expect(evaluations).toBe(4);
~~~

Trong test, mỗi lần đọc `display()` khiến Angular cần quyết định có dùng cache hay chạy lại hàm. Vì sau bước đóng chi tiết, `note` không còn là dependency, `note.set('E')` không khiến `display` được tính lại.

**Đừng suy luận “Signal không được đọc trong nhánh hiện tại thì nó không bao giờ ảnh hưởng đến kết quả.”** Khi điều kiện chuyển sang nhánh có đọc Signal ấy, `computed` sẽ lấy **giá trị mới nhất tại thời điểm tính**. Giá trị `note='E'` không bị mất; nó chỉ chưa liên quan trong chế độ thu gọn.

## 4. Dependency động xuất hiện với những cú pháp nào?

Angular theo dõi **lượt đọc Signal trong runtime**. Vì vậy, dependency động không chỉ xuất hiện ở câu lệnh `if`.

### 4.1. Toán tử ba ngôi

~~~ts
const isCompact = signal(true);
const shortName = signal('Angular');
const longName = signal('Lập trình phản ứng với Angular');

const heading = computed(() =>
  isCompact() ? shortName() : longName(),
);
~~~

- Khi `isCompact() === true`: đọc `isCompact` và `shortName`; không đọc `longName`.
- Khi `isCompact() === false`: đọc `isCompact` và `longName`; không đọc `shortName`.

Thay đổi title ở nhánh không hoạt động không cần làm nhãn hiện tại được tính lại. Khi đổi mode, nhánh kia được đánh giá theo giá trị mới nhất.

### 4.2. Short-circuit với `&&` và `||`

~~~ts
const isAdmin = signal(false);
const allowAudit = signal(false);

const showAuditPanel = computed(() =>
  isAdmin() && allowAudit(),
);
~~~

Khi `isAdmin` false, JavaScript **không gọi `allowAudit()`**. Khi đó dependency chỉ có `isAdmin`. Nếu admin trở thành true, lần tính tiếp mới đọc `allowAudit`.

Với `||` cũng vậy:

~~~ts
const forceVisible = signal(true);
const featureEnabled = signal(false);

const visible = computed(() =>
  forceVisible() || featureEnabled(),
);
~~~

Khi `forceVisible` true, `featureEnabled()` không được đọc. Nếu `forceVisible` false, nó được đọc và trở thành dependency.

### 4.3. Nullish coalescing `??`

~~~ts
const manualLimit = signal<number | null>(null);
const defaultLimit = signal(10);

const effectiveLimit = computed(() =>
  manualLimit() ?? defaultLimit(),
);
~~~

- Nếu `manualLimit()` là `null`, hàm phải đọc `defaultLimit()` → cả hai là dependency.
- Nếu `manualLimit()` là `5`, hàm không đọc `defaultLimit()` → chỉ cần theo dõi manual limit.
- Nếu `manualLimit()` là `0`, `??` vẫn chọn `0`; không đọc default limit.

**Không thay `??` bằng `||` nếu `0` là giá trị hợp lệ.** Với `||`, số 0 là falsy, làm nhánh fallback chạy sai ý nghĩa. Quy tắc dependency động phụ thuộc vào cả **cú pháp JavaScript** và **điều kiện nghiệp vụ**.

### 4.4. Guard clause và optional branch

~~~ts
const selectedId = signal<string | null>(null);
const items = signal<readonly { id: string; name: string }[]>([]);

const selectedItem = computed(() => {
  const id = selectedId();

  if (id === null) {
    return null;
  }

  return items().find(item => item.id === id) ?? null;
});
~~~

Khi chưa có lựa chọn, `items()` không được đọc. Khi người dùng chọn id, `items` trở thành dependency và các lần thay đổi danh sách có thể ảnh hưởng đến item được chọn. Khi bỏ chọn, `items` lại rời tập dependency của phép tính.

### 4.5. Hàm con được gọi từ computed

~~~ts
const base = signal(100);
const surcharge = signal(20);
const premium = signal(false);

function calculatePremiumPrice(): number {
  return base() + surcharge();
}

const price = computed(() =>
  premium() ? calculatePremiumPrice() : base(),
);
~~~

Khi `premium` true, lời gọi `calculatePremiumPrice()` diễn ra trong lúc Angular đang theo dõi phép tính `computed`, nên các lượt đọc `base()` và `surcharge()` bên trong helper vẫn là dependency. Angular không đòi tất cả lời gọi Signal phải xuất hiện trực tiếp trong thân arrow function của `computed`.

Ngược lại, **đọc một Signal ngoài hàm tính** rồi giữ vào biến snapshot sẽ không tạo dependency cho các thay đổi sau của Signal đó:

~~~ts
const savedSurcharge = surcharge();

// Đây là một number cố định, không phải Signal read:
const wrongPrice = computed(() =>
  premium() ? base() + savedSurcharge : base(),
);
~~~

Nếu `surcharge` thay đổi, `wrongPrice` không đọc `surcharge()` trong quá trình tính, nên nó không trở thành dependency; nhánh premium tiếp tục dùng snapshot cũ. Hãy đặt việc đọc Signal ở **bên trong đường thực thi của computed** nếu giá trị cần phản ứng.

## 5. Ví dụ Angular: giá khuyến mãi với các tầng dependency động

Bây giờ áp dụng vào một component thực tế. Giao diện có giá gốc, chế độ hiển thị, trạng thái chương trình khuyến mãi và tỷ lệ giảm.

Quy tắc nghiệp vụ:

1. Chế độ **thường** luôn hiển thị giá gốc, **không cần đọc** trạng thái khuyến mãi hoặc phần trăm giảm.
2. Chế độ **khuyến mãi**, nếu chương trình **tắt**, cũng chỉ hiển thị giá gốc; lúc này cần đọc trạng thái chương trình nhưng **chưa cần đọc** tỷ lệ giảm.
3. Chế độ **khuyến mãi** và chương trình **bật**, giá hiển thị phụ thuộc vào giá gốc lẫn tỷ lệ giảm.
4. Giao diện nên hoạt động với `OnPush`, không cần tự subscribe hay gọi `markForCheck()` để cập nhật giá đồng bộ.

~~~ts
import { CurrencyPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal,
} from '@angular/core';

type PriceMode = 'standard' | 'promotion';

@Component({
  selector: 'app-product-price',
  standalone: true,
  imports: [CurrencyPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Giá sản phẩm</h2>

    <p>
      Giá đang hiển thị:
      {{ displayPrice() | currency:'VND':'symbol':'1.0-0' }}
    </p>

    <button
      type="button"
      (click)="mode.set('standard')"
    >
      Giá thường
    </button>
    <button
      type="button"
      (click)="mode.set('promotion')"
    >
      Xem khuyến mãi
    </button>

    <button
      type="button"
      (click)="promotionEnabled.update(value => !value)"
    >
      Bật/tắt chương trình
    </button>
    <button
      type="button"
      (click)="discountPercent.update(value => Math.min(70, value + 10))"
    >
      Tăng giảm giá thêm 10%
    </button>

    <p>Chế độ: {{ mode() }}</p>
    @if (mode() === 'promotion') {
      <p>Chương trình đang bật: {{ promotionEnabled() }}</p>
      @if (promotionEnabled()) {
        <p>Tỷ lệ giảm: {{ discountPercent() }}%</p>
      }
    }
  `,
})
export class ProductPriceComponent {
  readonly mode = signal<PriceMode>('standard');
  readonly basePrice = signal(250_000);
  readonly promotionEnabled = signal(true);
  readonly discountPercent = signal(20);

  readonly displayPrice = computed(() => {
    const base = this.basePrice();

    if (this.mode() === 'standard') {
      return base;
    }

    if (!this.promotionEnabled()) {
      return base;
    }

    return Math.round(
      base * (100 - this.discountPercent()) / 100,
    );
  });
}
~~~

### 5.1. Dependency theo ba trạng thái

| Điều kiện thực tế | Các Signal được đọc trong `displayPrice` | Signal không được đọc |
| --- | --- | --- |
| `mode='standard'` | `basePrice`, `mode` | `promotionEnabled`, `discountPercent` |
| `mode='promotion'` và `promotionEnabled=false` | `basePrice`, `mode`, `promotionEnabled` | `discountPercent` |
| `mode='promotion'` và `promotionEnabled=true` | `basePrice`, `mode`, `promotionEnabled`, `discountPercent` | Không có nguồn phụ nào bị bỏ |

Đây là **tối ưu theo quan hệ dữ liệu thực tế**, không phải tối ưu thủ công kiểu “đánh dấu Signal nào thay đổi”. Nếu chuyển từ giá thường sang khuyến mãi sau vài lần thay `discountPercent`, computed sẽ **đọc tỷ lệ mới nhất** tại lần tính của nhánh khuyến mãi.

### 5.2. Diễn tiến giá cụ thể

Bắt đầu: giá gốc **250.000**, giảm **20%**, chương trình bật, mode thường.

- Đọc `displayPrice()` → **250.000**; tỷ lệ giảm chưa phải dependency.
- Nhấn tăng giảm giá lên **30%** trong mode thường → `displayPrice` vẫn **250.000**.
- Chọn mode khuyến mãi → hàm tính đọc tỷ lệ 30%, kết quả **175.000**.
- Tắt chương trình → giá quay lại **250.000**, và tỷ lệ giảm không còn là dependency hiện hành.
- Tiếp tục tăng tỷ lệ lên **40%** khi chương trình tắt → giá vẫn **250.000**.
- Bật chương trình → đọc tỷ lệ 40%, giá hiển thị **150.000**.

Các con số này diễn giải luật tính giá trong bài học, không phải chính sách chiết khấu của một hệ thống thương mại cụ thể.

### 5.3. Lưu ý về template và dependency của computed

Template ở trên **cũng** đọc `mode()`, `promotionEnabled()` và, khi điều kiện thích hợp, `discountPercent()` để hiển thị thông tin điều khiển. Do vậy, một thay đổi `discountPercent` có thể khiến **view** cần kiểm tra vì template phụ thuộc trực tiếp vào nó, ngay cả khi `displayPrice` không cần tính lại trong mode thường.

Đừng nhầm:

- **Dependency của `displayPrice`:** chỉ những Signal được đọc trong hàm `computed` đang chạy.
- **Dependency của template/view:** những Signal được đọc trong các biểu thức template đang hiển thị.

Phụ thuộc động của `computed` không có nghĩa **toàn bộ component không bao giờ cần render lại** khi một Signal ngoài nhánh `computed` đổi; những consumer khác có thể đang quan sát Signal ấy.

## 6. Mô hình lựa chọn mục trong danh sách

Một tình huống phổ biến khác: chỉ khi người dùng đã chọn một sản phẩm, màn hình mới cần truy cập danh sách chi tiết để tìm mục tương ứng.

~~~ts
import { computed, signal } from '@angular/core';

interface Product {
  id: string;
  name: string;
  price: number;
}

const selectedId = signal<string | null>(null);

const products = signal<readonly Product[]>([
  { id: 'p1', name: 'Sách Angular', price: 120_000 },
  { id: 'p2', name: 'Sách RxJS', price: 90_000 },
]);

const selectedProduct = computed(() => {
  const id = selectedId();

  if (id === null) {
    return null;
  }

  return products().find(product => product.id === id) ?? null;
});
~~~

Khi `selectedId === null`, hàm return sớm; `products()` không được đọc. Khi `selectedId === 'p1'`, hàm đọc `products()` và tìm đúng item.

~~~ts
console.log(selectedProduct()); // null

products.update(current => [
  ...current,
  { id: 'p3', name: 'Sách NgRx', price: 150_000 },
]);

console.log(selectedProduct()); // null; products chưa là dependency.

selectedId.set('p1');

console.log(selectedProduct()?.name); // Sách Angular

products.update(current =>
  current.map(product =>
    product.id === 'p1'
      ? { ...product, name: 'Sách Angular nâng cao' }
      : product,
  ),
);

console.log(selectedProduct()?.name);
// Sách Angular nâng cao
~~~

Có hai điều cần tách biệt:

1. `products.update(...)` tạo **mảng mới** và, nếu sửa một item, **object mới** để Signal có thể thông báo thay đổi theo equality mặc định.
2. `selectedProduct` chỉ theo dõi `products` **khi nhánh đã chọn id được thực thi**.

Nếu mutate `products()[0].name` trực tiếp mà không gọi `set`/`update` với tham chiếu mới, `computed` có thể giữ kết quả cache không còn tương ứng với ý định cập nhật. **Dependency động không thay thế nguyên tắc bất biến.**

### 6.1. Khi xóa một item đang được chọn

Nếu `selectedId() === 'p1'` nhưng `products` không còn `p1`, `selectedProduct()` trả `null`. Đây là trạng thái dẫn xuất hợp lệ mà không cần thêm một effect tự động xóa selection.

Tuy nhiên, nếu yêu cầu nghiệp vụ là **“khi danh sách thay đổi, lựa chọn phải tự chuyển sang item hợp lệ khác”**, đó không còn chỉ là đọc một giá trị dẫn xuất; có thể dùng một state lựa chọn có quy tắc reset như `linkedSignal`, hoặc dùng method nghiệp vụ cập nhật source selection. Phần so sánh này được trình bày ở mục 8.

## 7. Cơ chế lazy, memoization và thời điểm đổi dependency

Một câu trả lời chính xác về `computed` phải phân biệt ba thời điểm:

1. **Khai báo:** gọi `computed(() => ...)` để tạo Signal dẫn xuất.
2. **Thay nguồn:** một Signal được theo dõi gọi `set`/`update` với giá trị được xem là khác.
3. **Đọc kết quả:** consumer gọi `derived()` và Angular tính lại nếu cache không còn hợp lệ.

Trong nhiều tình huống, cập nhật nguồn chỉ làm giá trị dẫn xuất **được đánh dấu cần kiểm tra/tính lại**; việc tính thực tế xảy ra khi có lượt đọc cần kết quả. Vì vậy, các log đặt bên trong computed không phải bộ đếm đáng tin để suy ra số lần người dùng đã nhấn nút hoặc số lần Signal nguồn bị set.

~~~ts
import { computed, signal } from '@angular/core';

const number = signal(1);
let evaluations = 0;

const squared = computed(() => {
  evaluations += 1; // Chỉ dùng để minh họa/test.
  return number() * number();
});

number.set(2);
number.set(3);

// Nếu chưa ai đọc squared(), hàm tính có thể chưa chạy.
console.log(evaluations); // 0

console.log(squared());    // 9
console.log(evaluations);  // 1
~~~

Đây là ví dụ về **tính khi đọc**, không phải một guarantee rằng mọi thao tác trong mọi runtime đều gộp đúng số lần như một scheduler: cần kiểm thử theo **hành vi đọc thực tế** trong component hoặc test.

### 7.1. Một dependency mới có giá trị đã thay đổi từ trước

Giả sử `showDetails` false và `description` được đổi 10 lần. Do `description` không là dependency trong nhánh false, `label` không cần tính lại vì 10 lần thay đổi đó.

Khi `showDetails` thành true, lần tính mới sẽ đọc **giá trị hiện tại** của `description` (lần thay thứ 10). Không tồn tại hàng đợi 10 emission phải “chạy bù”. `computed` biểu diễn **một giá trị dẫn xuất hiện tại**, không phải luồng lưu lịch sử thay đổi.

### 7.2. Lúc branch đổi nhưng computed chưa được đọc

Sau khi gọi `showDetails.set(false)` từ true mà chưa có consumer đọc lại `label()`, đừng cố dựa vào những chi tiết nội bộ như dependency cũ đã bị tháo ngay thời điểm nào. Mô hình ổn định để lập luận là: **khi hàm tính được thực thi cho nhánh mới, dependency được xác lập lại theo những lượt đọc ở nhánh đó**.

Để kiểm thử, hãy **đọc derived Signal sau mỗi lần đổi nhánh** trước khi kiểm tra việc thay đổi một dependency đã trở nên không liên quan. Nhờ vậy, test không phụ thuộc vào lịch đánh giá do consumer khác gây ra.

### 7.3. Computed dẫn xuất từ computed khác

~~~ts
const showTax = signal(false);
const subtotal = signal(100);
const taxRate = signal(0.1);

const tax = computed(() => subtotal() * taxRate());

const total = computed(() =>
  showTax() ? subtotal() + tax() : subtotal(),
);
~~~

Khi `showTax` false, `total` không đọc `tax()`. Khi true, `tax` trở thành dependency trực tiếp của `total`; bản thân `tax` cũng theo dõi `subtotal` và `taxRate`. Angular quản lý việc lan truyền trạng thái không còn hợp lệ theo quan hệ giữa các Signal.

Dùng computed trung gian giúp tách công thức nghiệp vụ, miễn là tránh tạo vòng phụ thuộc giữa các derived Signal.

## 8. So sánh `computed` và `linkedSignal`

Cả hai đều liên quan đến state dựa trên nguồn, nhưng câu hỏi chúng trả lời khác nhau:

- **`computed`:** “Giá trị này **luôn được tính** từ nguồn theo công thức nào?” Kết quả **chỉ đọc**, không có `set`/`update`.
- **`linkedSignal`:** “Giá trị này có **một mặc định được tính theo nguồn**, nhưng người dùng hoặc logic nghiệp vụ vẫn được **ghi đè**, và nó cần được điều chỉnh khi nguồn đổi như thế nào?” Kết quả có thể ghi.

Ví dụ danh sách option và lựa chọn được giữ nếu vẫn còn hợp lệ:

~~~ts
import { linkedSignal, signal } from '@angular/core';

const availableIds = signal<readonly string[]>([
  'small',
  'medium',
]);

const selectedId = linkedSignal({
  source: availableIds,
  computation: (ids, previous) => {
    const oldValue = previous?.value;

    return oldValue != null && ids.includes(oldValue)
      ? oldValue
      : ids[0] ?? null;
  },
});

// Người dùng có thể chọn thủ công:
selectedId.set('medium');

// Danh sách mới vẫn có medium -> giữ lựa chọn:
availableIds.set(['medium', 'large']);
console.log(selectedId()); // medium

// medium không còn hợp lệ -> chọn large:
availableIds.set(['large']);
console.log(selectedId()); // large
~~~

`previous?.value` trong API dạng `source/computation` cho phép chính sách “giữ lựa chọn cũ nếu còn hợp lệ”. Ví dụ này dùng `linkedSignal` để giải quyết **state có thể viết**, không phải thay `computed` cho mọi biểu thức có điều kiện.

### 8.1. Có thể kết hợp dependency động của computed với linkedSignal

~~~ts
import { computed, linkedSignal, signal } from '@angular/core';

const premium = signal(false);
const regularOptions = signal<readonly string[]>(['basic', 'plus']);
const premiumOptions = signal<readonly string[]>(['pro', 'enterprise']);

const visibleOptions = computed(() =>
  premium() ? premiumOptions() : regularOptions(),
);

const chosen = linkedSignal({
  source: visibleOptions,
  computation: (options, previous) => {
    const oldValue = previous?.value;

    return oldValue != null && options.includes(oldValue)
      ? oldValue
      : options[0] ?? null;
  },
});
~~~

Tập dependency của `visibleOptions` là:

- Khi `premium=false`: `premium` và `regularOptions`.
- Khi `premium=true`: `premium` và `premiumOptions`.

`chosen` lại có hợp đồng riêng: khi nguồn option hiện hành thay đổi, nó xác định lựa chọn hợp lệ theo `computation`, nhưng vẫn hỗ trợ `chosen.set(...)` để người dùng đổi lựa chọn.

**Không đồng nhất hai cơ chế:** `computed` là giá trị suy diễn không ghi được; `linkedSignal` là state ghi được với quan hệ tới nguồn. Nếu chỉ cần label, giá, tổng số lượng hoặc điều kiện hiển thị, hãy ưu tiên `computed` để tránh tạo thêm trạng thái có thể bị viết sai.

## 9. Bất biến và equality ảnh hưởng đến dependency động

Một `computed` có thể xác định đúng tập dependency nhưng vẫn không cập nhật như mong đợi nếu code thay đổi object **tại chỗ**.

~~~ts
import { computed, signal } from '@angular/core';

const detailsOpen = signal(true);
const product = signal({ price: 100, discount: 10 });

const displayPrice = computed(() => {
  const current = product();

  return detailsOpen()
    ? current.price - current.discount
    : current.price;
});

console.log(displayPrice()); // 90

product().discount = 20;  // Không nên mutate.

console.log(displayPrice()); // Có thể vẫn là 90 vì cache không bị invalidated.
~~~

Angular Signals dùng cơ chế equality mặc định dựa trên `Object.is`. Với object, mutate thuộc tính không làm tham chiếu của Signal đổi. Hãy cập nhật bất biến:

~~~ts
product.update(current => ({
  ...current,
  discount: 20,
}));

console.log(displayPrice()); // 80
~~~

**Tối ưu hơn theo cấu trúc:** nếu mô hình cần cập nhật discount thường xuyên nhưng giá gốc ít đổi, có thể dùng `price` và `discount` làm hai Signal riêng. Khi đó computed chỉ đọc discount trong nhánh cần nó, giúp biểu diễn dependency động ở cấp field rõ hơn. Nhưng không nhất thiết tách mọi field thành Signal riêng; chọn mô hình phù hợp với quyền sở hữu và mức phức tạp của state.

### 9.1. Equality đầu vào và equality kết quả

Hai lớp so sánh cần phân biệt:

1. **Equality của Signal đầu vào:** một `set` có được coi là thay đổi hay không.
2. **Equality của computed output:** sau khi tính, kết quả mới có được coi là khác kết quả cũ đối với consumer phía sau hay không.

Ngay cả khi hàm tính được chạy lại vì dependency thay đổi, **giá trị kết quả có thể vẫn bằng giá trị trước**. Ví dụ giá gốc đổi nhưng vẫn bị chặn ở cùng ngưỡng hiển thị; một consumer downstream không nhất thiết phải nhận thay đổi ngữ nghĩa nếu kết quả không đổi.

Angular hỗ trợ cấu hình hàm `equal` cho Signal trong những trường hợp cụ thể. Tuy nhiên, đặt một custom equality quá rộng hoặc dùng deep equality không đúng hợp đồng có thể che thay đổi có ý nghĩa, và deep comparison trên cấu trúc lớn có chi phí. **Hãy sửa lỗi mutation và mô hình dependency trước**, rồi mới cân nhắc custom equality nếu có nhu cầu đo được.

## 10. Kết hợp computed với RxJS: state thay đổi khác với event phải xử lý mọi lần

`computed` rất phù hợp để chuẩn hóa **trạng thái hiện tại** trước khi dùng nó làm đầu vào cho một truy vấn bất đồng bộ.

Ví dụ người dùng chọn chế độ tìm kiếm thường hoặc nâng cao:

~~~ts
import { computed, signal } from '@angular/core';

const advanced = signal(false);
const query = signal('angular');
const category = signal('books');

const effectiveQuery = computed(() => {
  const text = query().trim();

  if (!advanced()) {
    return text;
  }

  return text + ' category:' + category();
});
~~~

Khi `advanced=false`, `category` không được đọc, nên thay category **không cần** làm `effectiveQuery` tính lại. Khi bật nâng cao, giá trị dẫn xuất ngay lập tức sử dụng category hiện tại.

Nếu màn hình yêu cầu **tự động tải dữ liệu mỗi khi truy vấn hiệu lực đổi**, có thể nối derived state với RxJS:

~~~ts
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface SearchItem {
  id: string;
  title: string;
}

type SearchVm =
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: SearchItem[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-search-mode',
  standalone: true,
  template: `
    <button (click)="advanced.set(!advanced())">
      {{ advanced() ? 'Dùng tìm kiếm thường' : 'Dùng tìm kiếm nâng cao' }}
    </button>
    <button (click)="query.set('rxjs')">Tìm RxJS</button>
    <button (click)="category.set('devices')">
      Chọn danh mục thiết bị
    </button>

    <p>Truy vấn hiệu lực: {{ effectiveQuery() }}</p>

    @switch (results().kind) {
      @case ('loading') {
        <p>Đang tìm kiếm...</p>
      }
      @case ('ready') {
        <p>Đã tải dữ liệu.</p>
      }
      @case ('error') {
        <p role="alert">Không tải được kết quả.</p>
      }
    }
  `,
})
export class SearchModeComponent {
  private readonly http = inject(HttpClient);

  readonly advanced = signal(false);
  readonly query = signal('angular');
  readonly category = signal('books');

  readonly effectiveQuery = computed(() => {
    const text = this.query().trim();

    return this.advanced()
      ? text + ' category:' + this.category()
      : text;
  });

  readonly results = toSignal(
    toObservable(this.effectiveQuery).pipe(
      distinctUntilChanged(),
      switchMap(query =>
        this.http.get<SearchItem[]>('/api/search', {
          params: { q: query },
        }).pipe(
          map((items): SearchVm => ({
            kind: 'ready',
            query,
            items,
          })),
          catchError(() => of<SearchVm>({
            kind: 'error',
            query,
            message: 'Không tải được kết quả.',
          })),
          startWith({
            kind: 'loading' as const,
            query,
          }),
        ),
      ),
    ),
    {
      initialValue: {
        kind: 'loading',
        query: 'angular',
      } as SearchVm,
    },
  );
}
~~~

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()` và API `GET /api/search?q=...` trả mảng `SearchItem[]`. Mục tiêu là minh họa cách **derived state động** trở thành **nguồn tham số truy vấn**; template được rút gọn, không cần liệt kê items để hiểu dependency.

### 10.1. Vai trò của từng cơ chế

- **`computed`:** tạo một giá trị query đồng bộ, chỉ đọc category khi advanced đang bật.
- **`toObservable`:** đưa Signal dẫn xuất thành luồng RxJS.
- **`distinctUntilChanged`:** không phát tiếp khi chuỗi query vẫn giống nhau.
- **`switchMap`:** khi query hiệu lực mới đến, hủy đăng ký HTTP đọc dữ liệu cũ và bắt đầu request mới.
- **`catchError` trong inner HTTP:** đổi lỗi thành state error thay vì kết thúc luồng tìm kiếm.
- **`toSignal`:** đăng ký pipeline và giữ state gần nhất cho template. Nó subscribe ngay khi được tạo trong injection context, không đợi template đọc `results()`.

### 10.2. Một giới hạn cần nhớ về `toObservable`

`toObservable` dựa vào cơ chế effect của Angular: các cập nhật Signal có thể được **gom theo giai đoạn ổn định**, và không bảo đảm mọi lần `set` liên tiếp sẽ trở thành từng emission riêng biệt.

Vì vậy, ví dụ trên phù hợp với **“truy vấn hiệu lực hiện tại thay đổi thì tải dữ liệu mới nhất”**. Nó **không** phù hợp nếu yêu cầu là **“mỗi lần bấm Tải lại, kể cả cùng query, phải phát một request riêng”**. Để mô hình hóa event như vậy, cần một nguồn sự kiện có ý nghĩa riêng (ví dụ `Subject<void>`, handler hoặc NgRx action), rồi kết hợp với `effectiveQuery()` tại thời điểm xử lý.

### 10.3. Thời điểm đọc state khi request mới bắt đầu

Nếu cần snapshot query chính xác ở **ngay lúc click**, có thể đọc đồng bộ `effectiveQuery()` trong callback event:

~~~ts
const refreshClicks = new Subject<void>();

const manualReload$ = refreshClicks.pipe(
  switchMap(() => {
    const queryAtClick = effectiveQuery();

    return http.get<SearchItem[]>('/api/search', {
      params: { q: queryAtClick },
    });
  }),
);
~~~

Đây là đoạn rút gọn, giả định `http` và `effectiveQuery` đã tồn tại trong scope. Nó khác việc chuyển Signal qua `toObservable`: việc đọc `effectiveQuery()` trong callback đồng bộ cung cấp snapshot tại lần event được xử lý, không phải giá trị cuối cùng Observable đã kịp phát.

**Đừng nhầm phụ thuộc động với công cụ hủy request.** `computed` quyết định **state đồng bộ nào ảnh hưởng đến giá trị dẫn xuất**; `switchMap` quyết định **công việc bất đồng bộ nào còn được theo dõi**.

## 11. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Nghĩ computed phụ thuộc mọi Signal xuất hiện trong mã | Không xét điều kiện runtime | Liệt kê các lời gọi `signal()` thực sự chạy trong từng nhánh |
| Đổi field không dùng trong nhánh hiện tại nhưng đòi recompute | Field chưa được đọc | Chấp nhận tối ưu này; nếu output phải đổi, điều chỉnh logic tính |
| Sau khi đổi nhánh thấy giá trị “cũ” | Chỉ đọc snapshot bên ngoài computed hoặc chưa đọc lại derived | Đọc Signal bên trong nhánh, tránh chụp sớm; xác minh consumer thực sự đọc |
| Đưa mọi `signal()` lên đầu computed | Vô tình đọc cả nguồn không cần thiết | Chỉ đọc nguồn trong nhánh cần nó |
| Mutate object/array giữ trong Signal | Tham chiếu không đổi theo `Object.is` | `set`/`update` bất biến với tham chiếu mới |
| Dùng `effect` để copy `computed` sang WritableSignal | Tạo state trùng, nguy cơ đồng bộ chậm | Dùng trực tiếp `computed` |
| Dùng `computed` để làm HTTP/analytics | Computed phải là phép tính đồng bộ, thuần; có thể được tính lười | Tách side effect ra event handler, RxJS hoặc effect phù hợp |
| Tạo `computed(async () => ...)` rồi nghĩ nhận kết quả API | Kết quả là Promise, dependency sau `await` không theo dõi như mong muốn | Dùng RxJS/resource phù hợp để quản lý async |
| Dùng `untracked` cho nguồn có ảnh hưởng tới output | Loại dependency cần thiết khỏi tracking | Chỉ dùng `untracked` cho lượt đọc phụ trợ không thuộc công thức |
| Cứ Signal đổi là phải có một HTTP request | Nhầm state hiện tại với event từng lần | Dùng event stream rõ nếu phải xử lý mọi thao tác |
| Không phân biệt dependency của computed với của template | Template cũng có thể đọc những Signal khác | Kiểm tra riêng mỗi consumer và điều kiện đang render |
| Kiểm thử chỉ assert output cuối | Không kiểm chứng dependency không hoạt động | Đếm lượt tính trong test và đổi lần lượt từng Signal |

### 11.1. Vì sao không nên đọc tất cả Signal trước `if`?

~~~ts
// Tính đúng giá trị nhưng theo dõi thừa dependency.
const wastefulLabel = computed(() => {
  const show = showDetails();
  const text = title();
  const note = description(); // Luôn đọc!

  return show ? text + ' — ' + note : text;
});
~~~

Ngay cả khi `show=false`, hàm cũng đọc `description()`, nên nó luôn là dependency. Nếu muốn nhánh thu gọn không phụ thuộc mô tả, hãy chuyển việc đọc `description()` **vào nhánh cần nó**:

~~~ts
const efficientLabel = computed(() =>
  showDetails()
    ? title() + ' — ' + description()
    : title(),
);
~~~

Tối ưu dependency động đến từ **cách tổ chức lời gọi Signal**, không cần API “remove dependency” thủ công.

### 11.2. `untracked` có thể làm mất phụ thuộc cần thiết

Angular cung cấp `untracked` để đọc một Signal mà **không đăng ký nó làm dependency** trong một reactive context.

~~~ts
import { computed, signal, untracked } from '@angular/core';

const first = signal('A');
const second = signal('B');

const value = computed(() =>
  first() + '-' + untracked(() => second()),
);
~~~

Trong ví dụ, `second` không được theo dõi. Nếu chỉ `second.set('C')`, `value` có thể tiếp tục dùng kết quả cache cũ. Chỉ khi một dependency được theo dõi như `first` thay đổi và hàm tính chạy lại, kết quả mới đọc `second` hiện tại.

**Không dùng `untracked` để “tối ưu” một dependency có ảnh hưởng thực sự đến output.** Nếu `second` phải là nguyên nhân làm giá trị mới xuất hiện, nó cần được đọc có tracking. `untracked` phù hợp hơn cho lượt đọc ngẫu nhiên/phụ trợ không thuộc quan hệ dữ liệu cần phản ứng.

### 11.3. Computed không phải nơi chạy side effect

Một anti-pattern:

~~~ts
const wrong = computed(() => {
  if (showDetails()) {
    sendAnalyticsEvent('details-opened');
  }
  return title();
});
~~~

Vì computed **lazy và memoized**, side effect trên không bảo đảm chạy đúng một lần cho mỗi lần người dùng mở chi tiết; nó có thể không chạy nếu không có consumer đọc hoặc chạy lại vì dependency khác.

Nếu event “mở chi tiết” cần được ghi nhận **mỗi lần xảy ra**, xử lý tại handler/event stream có quyền sở hữu rõ. Nếu cần đồng bộ hóa một API bên ngoài với state, có thể dùng `effect` với cleanup và vòng đời phù hợp. Đừng biến computed thành công cụ điều phối nghiệp vụ.

## 12. Kiểm thử dependency động bằng Jasmine/Jest

Một bài test tốt cho `computed` có điều kiện cần xác minh ba ý:

1. Lần đọc đầu chỉ đăng ký những dependency được thực thi.
2. Đổi Signal ở nhánh chưa hoạt động không làm phép tính phải chạy lại.
3. Khi đổi nhánh, dependency mới được kích hoạt còn dependency cũ không còn ảnh hưởng theo cách trước đó.

### 12.1. Test rút dependency sau khi đổi nhánh

~~~ts
import { computed, signal } from '@angular/core';

it('chỉ đọc detail khi nhánh detail hoạt động', () => {
  const expanded = signal(false);
  const summary = signal('Tóm tắt');
  const detail = signal('Chi tiết 1');

  let calculations = 0;

  const text = computed(() => {
    calculations += 1; // Chỉ để đếm trong test.

    return expanded()
      ? summary() + ' | ' + detail()
      : summary();
  });

  expect(calculations).toBe(0);

  expect(text()).toBe('Tóm tắt');
  expect(calculations).toBe(1);

  detail.set('Chi tiết 2');
  expect(text()).toBe('Tóm tắt');
  expect(calculations).toBe(1);

  expanded.set(true);
  expect(text()).toBe('Tóm tắt | Chi tiết 2');
  expect(calculations).toBe(2);

  detail.set('Chi tiết 3');
  expect(text()).toBe('Tóm tắt | Chi tiết 3');
  expect(calculations).toBe(3);

  expanded.set(false);
  expect(text()).toBe('Tóm tắt');
  expect(calculations).toBe(4);

  detail.set('Chi tiết 4');
  expect(text()).toBe('Tóm tắt');
  expect(calculations).toBe(4);
});
~~~

Test này cố ý **đọc `text()` sau mỗi lần đổi branch** để chốt tập dependency mới trước khi đổi detail lần tiếp. Đây là cách xác minh công khai dựa trên observable behavior mà không truy cập vào implementation nội bộ của Angular.

### 12.2. Test short-circuit theo hai tầng điều kiện

~~~ts
import { computed, signal } from '@angular/core';

it('không đọc phần trăm giảm khi chương trình tắt', () => {
  const promotionMode = signal(false);
  const enabled = signal(false);
  const discount = signal(10);
  const price = signal(100);

  let evaluations = 0;

  const displayPrice = computed(() => {
    evaluations += 1;

    const base = price();

    if (!promotionMode()) return base;
    if (!enabled()) return base;

    return base * (100 - discount()) / 100;
  });

  expect(displayPrice()).toBe(100);
  expect(evaluations).toBe(1);

  discount.set(20);
  expect(displayPrice()).toBe(100);
  expect(evaluations).toBe(1);

  promotionMode.set(true);
  expect(displayPrice()).toBe(100);
  expect(evaluations).toBe(2);

  discount.set(30);
  expect(displayPrice()).toBe(100);
  expect(evaluations).toBe(2);

  enabled.set(true);
  expect(displayPrice()).toBe(70);
  expect(evaluations).toBe(3);

  discount.set(40);
  expect(displayPrice()).toBe(60);
  expect(evaluations).toBe(4);
});
~~~

Ở lượt cuối, giảm 40% của giá 100 còn 60. Test chứng minh `discount` chỉ trở thành dependency khi **cả mode khuyến mãi và chương trình bật**.

### 12.3. Test chọn item chỉ theo dõi danh sách khi đã chọn

~~~ts
import { computed, signal } from '@angular/core';

it('bỏ qua cập nhật danh sách khi chưa chọn id', () => {
  const selectedId = signal<string | null>(null);
  const items = signal<readonly { id: string }[]>([]);
  let calculations = 0;

  const selected = computed(() => {
    calculations += 1;

    const id = selectedId();
    if (id === null) return null;

    return items().find(item => item.id === id) ?? null;
  });

  expect(selected()).toBeNull();
  expect(calculations).toBe(1);

  items.set([{ id: 'a' }]);
  expect(selected()).toBeNull();
  expect(calculations).toBe(1);

  selectedId.set('a');
  expect(selected()?.id).toBe('a');
  expect(calculations).toBe(2);

  items.set([]);
  expect(selected()).toBeNull();
  expect(calculations).toBe(3);
});
~~~

Ngoài dependency động, test này chứng minh một yêu cầu nghiệp vụ: khi item được chọn bị xóa khỏi nguồn, kết quả dẫn xuất trở về `null`. Không cần thêm một WritableSignal khác để lưu bản sao của object được chọn.

## 13. Kiểm thử trong component Angular

Unit test Signal thuần giúp kiểm tra đồ thị dependency mà không cần dựng view. Tuy nhiên, với một màn hình thực tế, nên kiểm tra cả **việc render theo trạng thái**.

Ví dụ component nhỏ:

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-conditional-label',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p data-testid="label">{{ label() }}</p>
  `,
})
class ConditionalLabelComponent {
  readonly expanded = signal(false);
  readonly title = signal('A');
  readonly description = signal('B');

  readonly label = computed(() =>
    this.expanded()
      ? this.title() + ':' + this.description()
      : this.title(),
  );
}
~~~

Dùng Angular `TestBed`:

~~~ts
import { TestBed } from '@angular/core/testing';

it('hiển thị nội dung đúng theo nhánh', () => {
  TestBed.configureTestingModule({
    imports: [ConditionalLabelComponent],
  });

  const fixture = TestBed.createComponent(
    ConditionalLabelComponent,
  );
  const component = fixture.componentInstance;

  fixture.detectChanges();
  expect(fixture.nativeElement.textContent.trim()).toBe('A');

  component.description.set('C');
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent.trim()).toBe('A');

  component.expanded.set(true);
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent.trim()).toBe('A:C');

  component.expanded.set(false);
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent.trim()).toBe('A');

  fixture.destroy();
});
~~~

Test này kiểm tra **giá trị render cuối** ở mỗi bước, không dùng số lượt change detection làm bằng chứng phụ thuộc động. Muốn xác minh chắc chắn một dependency không kích hoạt tính toán, dùng thêm unit test đếm `calculations` như mục 12.

### 13.1. Trường hợp cần test bất đồng bộ

Nếu `effectiveQuery` được đưa qua `toObservable` rồi `switchMap` HTTP, test cần phân biệt:

- Thay filter ở nhánh **không hoạt động** không làm *giá trị effective query* đổi.
- Khi chuyển sang nhánh hoạt động, query dùng **giá trị hiện tại** của filter.
- Với `HttpTestingController`, có thể assert request đúng tham số và kiểm thử hủy request cũ.
- Do `toObservable` có thể phát bất đồng bộ theo effect và gom các lần cập nhật đồng bộ, test nên dùng cơ chế ổn định của Angular phù hợp, không mặc định mọi `set` đồng nghĩa ngay lập tức có request mới.

Công cụ kiểm thử cần khớp với **mức độ đang kiểm**: unit test Signal cho dependency; integration test Angular/RxJS cho lịch phát HTTP; test component cho UI.

## 14. Checklist thiết kế computed có điều kiện

| Câu hỏi | Tại sao quan trọng? |
| --- | --- |
| **Mọi giá trị ảnh hưởng output có được đọc trong computed không?** | Tránh snapshot quá sớm hoặc untracked nhầm |
| **Nhánh nào thực sự được chạy?** | Quyết định dependency hiện hành |
| **Có đọc thừa Signal trước điều kiện không?** | Có thể làm computed phụ thuộc nguồn không cần thiết |
| **Khi đổi nhánh, nhánh mới có đọc đúng giá trị hiện tại không?** | Không mất dữ liệu đã thay đổi khi nhánh chưa hoạt động |
| **Có mutate object/array trong Signal không?** | Tham chiếu không đổi có thể làm cache sai |
| **Giá trị có thật sự là dẫn xuất chỉ đọc không?** | Nếu người dùng cần ghi đè lựa chọn, cân nhắc linkedSignal |
| **Có chạy side effect hoặc async trong computed không?** | Computed phải thuần, đồng bộ và có thể chạy lười |
| **Có nhầm state hiện tại với từng event không?** | Hai lần nhấn cùng giá trị không đồng nghĩa hai state change |
| **Template có phụ thuộc trực tiếp Signal khác không?** | Render lại của view không chứng minh computed cũng tính lại |
| **Test có kiểm tra nhánh không hoạt động không?** | Dễ bỏ sót lỗi theo dõi dependency thừa hoặc thiếu |

### Quy tắc lựa chọn nhanh

| Nhu cầu | Cơ chế |
| --- | --- |
| Tính label/tổng tiền/quyền hiển thị theo state | `computed` |
| Một công thức chỉ cần đọc dữ liệu bổ sung khi bật mode | `computed` với `if`/toán tử điều kiện |
| Giá trị được suy ra theo nguồn nhưng người dùng được thay đổi lựa chọn | `linkedSignal` |
| Khi state hiệu lực thay đổi thì tải dữ liệu mới nhất | `computed` + `toObservable` + `switchMap`, có xử lý lỗi |
| Khi bấm Tải lại dù filter không đổi vẫn phải gọi request | Event `Subject`/handler/action, đọc state tại thời điểm xử lý |
| Cần lưu state dùng chung xuyên feature với quy tắc cập nhật rõ | Service Signals hoặc NgRx Store tùy quy mô |
| Phải xử lý mọi command ghi theo thứ tự | Event stream với `concatMap` và hợp đồng server, không dùng computed |

## 15. Bài tập tự luyện

**Bài 1 — Dự đoán dependency.** Cho ba Signal `show`, `name`, `description` và `computed(() => show() ? name() + description() : name())`. Hỏi khi `show=false`, đâu là dependency? Đổi `description` có bắt buộc hàm tính chạy lại không? Khi chuyển sang `show=true`, giá trị nào của `description` được đọc?

**Bài 2 — Short-circuit.** Cho `canEdit = computed(() => loggedIn() && hasPermission())`. Nếu `loggedIn=false`, liệu thay `hasPermission` có ảnh hưởng trực tiếp tới computed chưa? Điều gì xảy ra khi `loggedIn` thành true? Giải thích dựa trên thứ tự đánh giá `&&`.

**Bài 3 — Nested conditions.** Một giá sản phẩm chỉ áp dụng mã giảm `coupon()` khi `discountEnabled()` true và `userEligible()` true. Hãy viết `computed` để không đọc `coupon()` khi hai điều kiện chưa cùng đúng. Trình bày tập dependency ở ba trạng thái khác nhau.

**Bài 4 — Chọn item.** Có `selectedId = signal<string|null>(null)` và `products = signal<Product[]>(...)`. Viết `selectedProduct` không đọc `products()` khi id null. Sau khi selected id không còn xuất hiện trong danh sách, kết quả cần là gì? Phân biệt với bài toán “tự chọn item đầu tiên còn hợp lệ”.

**Bài 5 — Sửa tính toán thừa.** Đoạn sau luôn đọc `secondary()`:

~~~ts
const output = computed(() => {
  const primaryValue = primary();
  const secondaryValue = secondary();

  return enabled()
    ? primaryValue + secondaryValue
    : primaryValue;
});
~~~

Hãy sửa để `secondary` chỉ là dependency khi `enabled=true`. Viết test đếm số lần tính ở nhánh false.

**Bài 6 — Bất đồng bộ.** Một `computed` tạo query từ `advanced()`, `keyword()` và `category()`. Khi nâng cao tắt, thay category không đổi query. Tuy nhiên, người dùng vẫn muốn click “Làm mới” hai lần với cùng query để gọi hai request. Cần thêm cơ chế gì ngoài computed? Nếu API GET cũ về muộn, nên chọn operator nào khi chỉ cần kết quả mới nhất?

**Bài 7 — Computed và linkedSignal.** Một dropdown có danh sách option thay đổi; người dùng có quyền chọn option khác giá trị đầu tiên. Nếu chỉ dùng `computed(() => options()[0])` thì gặp hạn chế nào? Hãy chọn `linkedSignal` có chính sách giữ lựa chọn cũ nếu còn hợp lệ, reset khi không còn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Khi show false: `show` và `name`; `description` không được đọc. Khi show true, `description` được đọc bằng giá trị hiện tại, không “phát lại” các giá trị trung gian.
2. JavaScript dừng ở `loggedIn()` false; `hasPermission()` không được đọc. Khi loggedIn true, computed tính lại và bắt đầu theo dõi `hasPermission`.
3. Mẫu: `computed(() => { const base = price(); if (!discountEnabled()) return base; if (!userEligible()) return base; return base - coupon(); })`. `coupon` chỉ được đọc khi cả hai điều kiện đúng.
4. `computed(() => { const id = selectedId(); return id === null ? null : products().find(p => p.id === id) ?? null; })`. Khi item mất khỏi danh sách, kết quả là null; lựa chọn có khả năng reset là state ghi được, phù hợp method riêng hoặc `linkedSignal`.
5. Chuyển `secondary()` vào nhánh true: `computed(() => enabled() ? primary() + secondary() : primary())`. Trong test, đọc output nhánh false, sửa secondary rồi đọc lại; bộ đếm evaluations không tăng.
6. Cần một nguồn event như `Subject<void>` hoặc action refresh; đọc `effectiveQuery()` lúc event được xử lý. `switchMap` phù hợp cho GET chỉ lấy kết quả request mới nhất.
7. `computed` chỉ đọc và luôn buộc lựa chọn theo công thức, không có `set` cho người dùng chọn khác. `linkedSignal` kết hợp `source: options` và `computation` tham chiếu `previous?.value` để giữ lựa chọn còn hợp lệ, fallback option đầu hoặc null.

</details>

## Ghi nhớ

- **`computed` theo dõi động những Signal được đọc trong lần tính hiện tại**, không theo dõi mọi Signal xuất hiện trong source code.
- **Nhánh điều kiện quyết định dependency.** `if`, toán tử ba ngôi, `&&`, `||` và `??` có thể khiến một Signal được đọc hoặc không được đọc.
- **Đổi nhánh có thể thêm hoặc loại bỏ dependency** sau lần tính mới; giá trị ở nhánh trước đó không bị “mất”, chỉ không ảnh hưởng đến output hiện hành.
- **`computed` lazy và memoized.** Không dùng số lần chạy hàm tính như số lần event xảy ra, và không đặt side effect hoặc async request trực tiếp trong computed.
- **Đọc Signal bên trong đường thực thi cần nó.** Đừng chụp snapshot ngoài computed hoặc lạm dụng `untracked` khiến dependency cần thiết biến mất.
- **Cập nhật state bất biến.** Mutate object/array tại chỗ có thể làm kết quả computed tiếp tục dùng cache cũ dù nội dung object đã bị sửa.
- **`linkedSignal` dùng khi giá trị dẫn xuất cần ghi đè theo người dùng**, còn `computed` dành cho phép suy diễn chỉ đọc.
- **RxJS điều phối tác vụ bất đồng bộ và event; computed điều phối state đồng bộ.** Nếu nhấn Tải lại nhiều lần cùng query vẫn phải gửi request, cần event stream riêng.

Khi đọc một `computed` có điều kiện, hãy luôn hỏi: **“Ở nhánh đang chạy, chính xác những lời gọi Signal nào được thực hiện?”** Trả lời được câu hỏi đó là bạn đã nắm được tập dependency hiện hành, điều kiện tính lại và cách thiết kế state dẫn xuất trong Angular cho dễ dự đoán, tối ưu và kiểm thử.
