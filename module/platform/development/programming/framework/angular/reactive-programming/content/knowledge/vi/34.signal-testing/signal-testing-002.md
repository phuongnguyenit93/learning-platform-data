# Kiểm thử computed theo nhiều nhánh phụ thuộc

> **Chương:** Kiểm thử Signals  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một trang thanh toán Angular có phương thức nhận hàng **lấy tại cửa hàng** hoặc **giao tận nơi**. Nếu nhận tại cửa hàng, phí giao hàng luôn bằng 0; nếu giao tận nơi, phí phụ thuộc khu vực nội thành hay vùng xa. Trang còn có ưu đãi: khi có mã giảm giá thì dùng phần trăm của mã; khi không có mã mới xét mức ưu đãi thành viên. Những điều kiện này thường được mô hình hóa bằng `computed()`.

Một unit test chỉ kiểm “giao vùng xa có phí 70.000đ” chưa chứng minh đúng **đồ thị phụ thuộc**. Sau khi chuyển sang nhận tại cửa hàng, đổi `remoteFee` không nên khiến phí giao hàng bị tính lại; sau khi áp mã giảm giá, đổi `memberPercent` không nên ảnh hưởng đến khoản giảm. Nếu phần `computed` giữ nhánh cũ hoặc vô tình đọc tín hiệu không cần thiết, ứng dụng có thể tính toán thừa, đọc dữ liệu ngoài phạm vi hoặc sai khi điều kiện thay đổi.

Bài này hướng dẫn kiểm thử **nhiều nhánh phụ thuộc động** của Angular Signals: dependency được thu thập khi thực thi, nhánh bị bỏ sẽ không còn là dependency, nhánh mới được theo dõi, các `computed` lồng nhau cập nhật đúng, và memoization/lazy evaluation không bị hiểu nhầm là thiếu cập nhật. Ta xây một mô hình báo giá tự chứa, kiểm bằng Jasmine/TypeScript thuần, thêm Angular TestBed và template OnPush, rồi bàn về equality, `untracked`, RxJS interop, lifecycle và kiểm thử quyết định nghiệp vụ bằng bảng trường hợp. Các bài thực hành ở cuối có đáp án để tự đối chiếu.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao `computed()` chỉ phụ thuộc vào những Signals **đã đọc ở lần chạy gần nhất**, không phụ thuộc tất cả Symbols có mặt trong source code.
2. Tạo một mô hình với nhiều `if`/ternary/short-circuit và dự đoán tập dependencies theo từng nhánh.
3. Viết tests xác nhận giá trị đúng khi vào nhánh mới, quay lại nhánh cũ và biến của nhánh không hoạt động không làm computed chạy lại.
4. Phân biệt **lazy evaluation**, **memoization**, invalidation và re-evaluation.
5. Phát hiện bug do điều kiện kiểm tra sai, thứ tự ưu tiên sai, hoặc đọc dữ liệu bên ngoài nhánh đúng.
6. Kiểm tra các `computed` nối tầng (subtotal → discount → total) mà không nhân đôi state.
7. Giải thích vì sao object/array mutation với cùng reference có thể khiến test và UI không cập nhật.
8. Kiểm tra equality tùy chỉnh, `untracked` và các tình huống “ẩn dependency”.
9. Tách tests thuần Signal khỏi tests Angular DOM/OnPush và RxJS integration.
10. Viết ma trận test và các bài tập độc lập có assertion cụ thể, không dựa vào sleep, timer hay implementation internals.

## 1. Mental model: phụ thuộc là các lần đọc thực tế

### 1.1. Ví dụ nhỏ nhất có hai nhánh

~~~ts
import { computed, signal } from '@angular/core';

const choosePrimary = signal(true);
const primary = signal('A');
const secondary = signal('B');

const title = computed(() =>
  choosePrimary() ? primary() : secondary()
);
~~~

Khi `title()` được đọc lần đầu trong trạng thái `choosePrimary() === true`, callback thực sự đọc `choosePrimary` và `primary`; **không đọc `secondary`**. Angular theo dõi tập đó cho lần tính hiện hành.

~~~text
Lần đọc 1: choosePrimary=true
  dependencies: choosePrimary, primary
  value: "A"

Đổi secondary="B2":
  secondary chưa được đọc trong nhánh hiện hành.
  title() vẫn là "A".

Đổi choosePrimary=false; đọc title():
  dependencies mới: choosePrimary, secondary
  value: "B2"

Đổi primary="A2":
  primary không còn là dependency của nhánh hiện hành.
  title() vẫn là "B2".
~~~

Sơ đồ dependency **có thể đổi** qua từng lần tính:

~~~mermaid
flowchart LR
  CH["choosePrimary"] --> TITLE["title computed"]
  A["primary"] --> TITLE
  B["secondary"] -. "chưa theo dõi khi true" .-> TITLE
~~~

Khi chuyển `choosePrimary=false`, vai trò của A và B đảo lại. Điều quan trọng là **đọc thực sự**, không phải việc một Signal được khai báo trong cùng class.

### 1.2. Không phải tất cả Signals nằm trong callback đều là dependencies

~~~ts
const description = computed(() => {
  if (!showDetails()) {
    return 'Đã ẩn';
  }
  return details().description;
});
~~~

Khi `showDetails=false`, `details()` không được gọi. Nếu `details` đổi lúc đang ẩn, giá trị `description` không cần thay đổi và computation không cần chạy lại. Khi `showDetails=true`, lần tính tiếp theo **bắt đầu** đọc `details`, nên các thay đổi sau đó được theo dõi.

### 1.3. Tập phụ thuộc là kết quả của quá trình tính

Viết như công thức:

\[
D_k = \{s \mid \text{Signal }s\text{ được đọc ở lần tính thứ }k\}
\]

Khi một dependency làm `computed` invalidated và consumer đọc lại, Angular tính callback rồi cập nhật tập theo dõi từ `D_k` thành `D_{k+1}`. Vì thế test cần đi theo **trạng thái trước → chuyển nhánh → trạng thái sau**, không chỉ gọi một lần để lấy kết quả.

### 1.4. Vì sao đây là test behavior chứ không chỉ test optimization?

Trên lý thuyết, phép tính đơn giản chạy thừa vài lần có thể chưa đáng kể. Nhưng đọc sai dependency trong ứng dụng lớn có thể dẫn đến:

- Tính lại một bảng tổng hợp hoặc sort lớn khi nhánh đó đang ẩn.
- Kích hoạt subscriber/effect downstream một cách không cần thiết.
- Truy cập dữ liệu một tenant/pane không liên quan trong lúc context khác đang active.
- Làm khó giải thích performance khi đổi một field tưởng như độc lập.
- Che bug: test chỉ đúng ở nhánh đầu tiên, sai khi user chuyển nhánh rồi quay lại.

Ngược lại, test không nên khóa cứng vào số lần chạy nội bộ của Angular hay private reactive graph; chỉ kiểm **đầu ra và behavior quan sát được**. Counter trong computed dùng như **white-box test tool có chủ đích**, không nên thêm side effect kiểu đó vào production model.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Nghĩa | Cách quan sát |
| --- | --- | --- |
| **Signal value** | Snapshot trả về khi gọi `s()` | `expect(s()).toBe(...)` |
| **Tracking** | Computed ghi nhận Signals đã đọc | Đổi active/inactive inputs rồi quan sát invalidation |
| **Invalidation** | Một dependency có thể khiến cache cần tính lại | Đổi dependency, nhưng chưa chắc callback chạy ngay |
| **Recomputation** | Callback computed thực sự được thực thi lại khi cần | Counter trong unit test |
| **Equality suppression** | Giá trị bằng nhau theo comparator có thể không báo downstream đổi | Kiểm downstream behavior, không chỉ result reference |

### 2.1. Computed là lazy và memoized

~~~ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
let evaluations = 0;

const doubled = computed(() => {
  evaluations += 1; // Chỉ để test sự lazy.
  return quantity() * 2;
});

expect(evaluations).toBe(0);
expect(doubled()).toBe(4);
expect(evaluations).toBe(1);
expect(doubled()).toBe(4);
expect(evaluations).toBe(1);

quantity.set(3);
// Computed không bắt buộc chạy ngay trong dòng set().
expect(evaluations).toBe(1);
expect(doubled()).toBe(6);
expect(evaluations).toBe(2);
~~~

Counter không phải business output. Việc `computed` chưa chạy ngay khi `quantity.set(3)` **không phải lỗi**: computation được cập nhật khi có consumer yêu cầu giá trị.

### 2.2. Khi output vẫn bằng giá trị cũ

~~~ts
const count = signal(2);
const parity = computed(() => count() % 2);

expect(parity()).toBe(0);
count.set(4);
expect(parity()).toBe(0);
~~~

`count` đã đổi và `parity` có thể được tính lại khi đọc, nhưng output vẫn 0. Không suy từ “người dùng không thấy UI đổi” rằng dependency không tồn tại.

### 2.3. Điểm cần chú ý với nhiều tầng computed

~~~ts
const count = signal(2);
const isEven = computed(() => count() % 2 === 0);
const statusText = computed(() =>
  isEven() ? 'Chẵn' : 'Lẻ'
);
~~~

Khi count đổi 2 → 4, `isEven()` vẫn true và `statusText()` vẫn “Chẵn”. Một downstream `computed` có thể không chạy lại khi giá trị nguồn **được chứng minh là không đổi theo equality**, dù count ban đầu có thay đổi. Test **không** nên yêu cầu “mọi thay đổi input bắt buộc làm mọi computed chạy lại”.

### 2.4. Test nhánh phải nêu cả value lẫn relationship

Một test tốt trả lời hai câu:

1. **Value contract:** Với đầu vào ở nhánh X, kết quả là gì?
2. **Dependency contract:** Đổi một tín hiệu không được đọc ở nhánh X có làm computation chạy lại không? Khi chuyển sang nhánh Y, các đầu vào Y có được theo dõi không?

Phần đầu là black-box behavior, phần sau có thể dùng counter do chính test đặt trong callback để minh họa cơ chế Angular.

## 3. Mô hình báo giá xuyên suốt: ba lớp nhánh

Ta dùng đơn vị **đồng Việt Nam (VND) nguyên**, không dùng floating-point để đại diện đơn vị tiền nhỏ hơn 1đ. Với phép tính phần trăm, kết quả làm tròn ở từng mức discount. Các input là dữ kiện ví dụ độc lập, không liên kết đến các bài trong module khác.

### 3.1. Business rules được xác định trước khi viết tests

1. `subtotal` = tổng `unitPriceVnd × quantity` của các dòng.
2. Nếu subtotal bằng 0, discount bằng 0 và **không cần đọc** coupon hay membership.
3. Nếu có `couponCode` không rỗng, dùng `couponPercent`; **không cộng thêm** member discount.
4. Nếu không có coupon và là member, dùng `memberPercent`.
5. Nếu không có coupon cũng không phải member, discount bằng 0.
6. Nhận hàng `pickup` có shipping bằng 0.
7. Nhận hàng `delivery` ở `urban` dùng `urbanFeeVnd`; ở `remote` dùng `remoteFeeVnd`.
8. `total` = `Math.max(0, subtotal - discount) + shipping`.

Các quy tắc ưu tiên ở 2–7 tạo **nhánh động**: computed ở một nhánh không nên đọc Signals chỉ được dùng ở nhánh khác.

### 3.2. Implementation TypeScript hoàn chỉnh cho unit tests

~~~ts
// checkout-quote.model.ts
import { computed, signal } from '@angular/core';

export interface QuoteLine {
  readonly id: string;
  readonly quantity: number;
  readonly unitPriceVnd: number;
}

export type Fulfillment = 'pickup' | 'delivery';
export type DeliveryZone = 'urban' | 'remote';

export class CheckoutQuoteModel {
  // Inputs: nguồn writable duy nhất cho mỗi fact.
  readonly lines = signal<readonly QuoteLine[]>([]);
  readonly fulfillment = signal<Fulfillment>('pickup');
  readonly zone = signal<DeliveryZone>('urban');
  readonly urbanFeeVnd = signal(20_000);
  readonly remoteFeeVnd = signal(70_000);
  readonly couponCode = signal<string | null>(null);
  readonly couponPercent = signal(0.15);
  readonly isMember = signal(false);
  readonly memberPercent = signal(0.10);

  // Derived: không đặt thành writable signal.
  readonly subtotalVnd = computed(() =>
    this.lines().reduce(
      (sum, line) =>
        sum + line.quantity * line.unitPriceVnd,
      0
    )
  );

  readonly discountVnd = computed(() => {
    const subtotal = this.subtotalVnd();
    if (subtotal === 0) return 0;

    if (this.couponCode()) {
      return Math.round(
        subtotal * this.couponPercent()
      );
    }

    if (this.isMember()) {
      return Math.round(
        subtotal * this.memberPercent()
      );
    }

    return 0;
  });

  readonly shippingVnd = computed(() => {
    if (this.fulfillment() === 'pickup') {
      return 0;
    }

    return this.zone() === 'remote'
      ? this.remoteFeeVnd()
      : this.urbanFeeVnd();
  });

  readonly totalVnd = computed(() =>
    Math.max(
      0,
      this.subtotalVnd() - this.discountVnd()
    ) + this.shippingVnd()
  );
}
~~~

**Giới hạn bài học:** Model giả định lượng/giá không âm, phần trăm thuộc khoảng 0–1 và couponCode có dạng đã chuẩn hóa; validation thuộc adapter/form/domain command. Trong production nên có validation và quy tắc tiền tệ/currency-specific rounding rõ, không để consumer tự set input vô nghĩa.

### 3.3. Sơ đồ dependencies có điều kiện

~~~mermaid
flowchart LR
  L["lines"] --> SUB["subtotalVnd"]
  SUB --> DISC["discountVnd"]
  CODE["couponCode"] --> DISC
  CP["couponPercent"] -. "khi có code" .-> DISC
  MEMBER["isMember"] -. "khi không có code" .-> DISC
  MP["memberPercent"] -. "khi member và không code" .-> DISC
  METHOD["fulfillment"] --> SHIP["shippingVnd"]
  ZONE["zone"] -. "khi delivery" .-> SHIP
  URBAN["urbanFeeVnd"] -. "delivery urban" .-> SHIP
  REMOTE["remoteFeeVnd"] -. "delivery remote" .-> SHIP
  SUB --> TOTAL["totalVnd"]
  DISC --> TOTAL
  SHIP --> TOTAL
~~~

Lưu ý: Khi subtotal 0, `discountVnd` thậm chí **không đọc couponCode** hoặc `isMember`. Mối phụ thuộc thực tế của computation không phải sơ đồ tĩnh duy nhất.

### 3.4. Bốn snapshot mẫu có kết quả cụ thể

Giả sử một dòng `quantity=2, unitPriceVnd=50_000` nên subtotal = 100.000đ:

| Fulfillment | Zone | Coupon | Member | Discount | Shipping | Total |
| --- | --- | --- | --- | ---: | ---: | ---: |
| pickup | urban (bỏ qua) | không | không | 0 | 0 | 100.000 |
| delivery | urban | không | có 10% | 10.000 | 20.000 | 110.000 |
| delivery | remote | có 15% | có 10% | 15.000 | 70.000 | 155.000 |
| pickup | remote (bỏ qua) | có 15% | không | 15.000 | 0 | 85.000 |

Các hàng không cộng dồn: mỗi hàng được hiểu là trạng thái độc lập, trừ khi một bài test sau cố tình mô tả thứ tự chuyển nhánh.

## 4. Unit test thuần: không cần TestBed để đọc computed

### 4.1. Fixture tối thiểu

Vì `CheckoutQuoteModel` chỉ dùng `signal` và `computed`, không gọi `inject()` hay sử dụng provider, ta có thể khởi tạo bằng `new` ngay trong Jasmine test. Đây là **unit test logic**, không phải integration test DOM.

~~~ts
// checkout-quote.model.spec.ts
import { CheckoutQuoteModel } from './checkout-quote.model';

describe('CheckoutQuoteModel', () => {
  let model: CheckoutQuoteModel;

  beforeEach(() => {
    model = new CheckoutQuoteModel();
    model.lines.set([{
      id: 'L1',
      quantity: 2,
      unitPriceVnd: 50_000
    }]);
  });

  it('tính baseline pickup không discount', () => {
    expect(model.subtotalVnd()).toBe(100_000);
    expect(model.discountVnd()).toBe(0);
    expect(model.shippingVnd()).toBe(0);
    expect(model.totalVnd()).toBe(100_000);
  });

  it('discount thành viên 10%, delivery urban', () => {
    model.isMember.set(true);
    model.fulfillment.set('delivery');
    model.zone.set('urban');

    expect(model.discountVnd()).toBe(10_000);
    expect(model.shippingVnd()).toBe(20_000);
    expect(model.totalVnd()).toBe(110_000);
  });
});
~~~

Không phải chạy `fixture.detectChanges()` mới đọc được `model.totalVnd()`; callback `computed` là logic synchronous/lazy. TestBed chỉ cần khi cần DI, component inputs, DOM, effects có lifecycle hoặc interop có injection context.

### 4.2. Test nên tự tạo state cho từng case

Một test set fulfillment thành delivery rồi test khác không reset sẽ tạo test-order coupling. Dùng `beforeEach` tạo **model mới**, hoặc helper `createQuote(overrides)` tự tạo instance mới. Tránh singleton service instance dùng chung giữa tests nếu không có reset rõ.

~~~ts
function quoteWithAmount(amountVnd = 100_000) {
  const model = new CheckoutQuoteModel();
  model.lines.set([{
    id: 'L1',
    quantity: 1,
    unitPriceVnd: amountVnd
  }]);
  return model;
}
~~~

Trừ khi đề nói “chuyển nhánh”, hai trường hợp “pickup” và “delivery” nên bắt đầu từ hai models độc lập. Khi **kiểm dependency động**, lại cần giữ **cùng computed instance** qua chuỗi thay đổi để chứng minh tập dependencies thực sự chuyển từ nhánh cũ sang nhánh mới.

### 4.3. Value assertions không kiểm hết mô hình reactivity

~~~ts
it('remote fee được dùng khi delivery remote', () => {
  const quote = quoteWithAmount();
  quote.fulfillment.set('delivery');
  quote.zone.set('remote');
  expect(quote.shippingVnd()).toBe(70_000);
});
~~~

Test trên mới chứng minh output. Nó chưa chứng minh đổi `urbanFeeVnd` không làm computed đang ở nhánh remote chạy lại; phần sau sẽ instrument đúng một callback để kiểm điều này.

### 4.4. Luôn tách business rule và cơ chế Angular

**Business rule:** Khi nhận tại cửa hàng, phí giao là 0.  
**Signal contract:** Khi ở nhánh pickup, shipping computed chỉ đọc `fulfillment`; không đọc `zone/urbanFeeVnd/remoteFeeVnd`.

Hai kiểm chứng liên quan nhưng không đồng nghĩa. Một callback có thể luôn đọc cả ba fees rồi cuối cùng vẫn return 0; business result đúng nhưng dependency graph không tối ưu và có thể gây side effects downstream. Unit tests nên có cả hai loại khi performance/branch selectivity là yêu cầu rõ.

## 5. Nhánh giao hàng: chuyển dependency từ urban sang remote

### 5.1. Kiểm giá trị trong tất cả nhánh

~~~ts
describe('shippingVnd - branch values', () => {
  let model: CheckoutQuoteModel;

  beforeEach(() => {
    model = quoteWithAmount();
  });

  it('pickup luôn bằng 0 dù zone là remote', () => {
    model.zone.set('remote');
    model.remoteFeeVnd.set(90_000);
    expect(model.shippingVnd()).toBe(0);
  });

  it('delivery urban dùng urbanFeeVnd', () => {
    model.fulfillment.set('delivery');
    model.zone.set('urban');
    expect(model.shippingVnd()).toBe(20_000);
    model.urbanFeeVnd.set(25_000);
    expect(model.shippingVnd()).toBe(25_000);
  });

  it('delivery remote dùng remoteFeeVnd', () => {
    model.fulfillment.set('delivery');
    model.zone.set('remote');
    expect(model.shippingVnd()).toBe(70_000);
    model.remoteFeeVnd.set(75_000);
    expect(model.shippingVnd()).toBe(75_000);
  });
});
~~~

Ba tests bắt được hầu hết lỗi branch selection như `zone === 'urban' ? remoteFee : urbanFee` hoặc quên điều kiện pickup. Nhưng để xác minh **nhánh không hoạt động bị bỏ dependency**, cần thêm test giữ một instance xuyên suốt.

### 5.2. Test behavior khi chuyển nhánh liên tiếp

~~~ts
it('pickup -> urban -> remote -> pickup theo đúng input hiện hành', () => {
  const q = quoteWithAmount();

  // Trạng thái 1: pickup; zone/fees không có hiệu lực.
  expect(q.shippingVnd()).toBe(0);
  q.remoteFeeVnd.set(95_000);
  expect(q.shippingVnd()).toBe(0);

  // Trạng thái 2: delivery urban.
  q.fulfillment.set('delivery');
  expect(q.shippingVnd()).toBe(20_000);

  // Trạng thái 3: delivery remote.
  q.zone.set('remote');
  expect(q.shippingVnd()).toBe(95_000);

  // Trạng thái 4: quay lại pickup.
  q.fulfillment.set('pickup');
  expect(q.shippingVnd()).toBe(0);
  q.urbanFeeVnd.set(999_000);
  q.remoteFeeVnd.set(999_000);
  expect(q.shippingVnd()).toBe(0);
});
~~~

Test cho thấy **giá trị nhánh mới phản ánh các updates trước đó**, dù tín hiệu ấy không được đọc khi nhánh còn ẩn. Khi chuyển về remote, computed sẽ đọc **giá trị remoteFee mới nhất**, không dùng snapshot cũ.

### 5.3. Counter để kiểm dependency thực sự được bỏ

Counter chỉ đặt trong một `computed` nhỏ tạo **bên trong test**, không thêm vào mã production:

~~~ts
import { computed, signal } from '@angular/core';

it('loại dependency urban khi đã chuyển sang remote', () => {
  const zone = signal<'urban' | 'remote'>('urban');
  const urban = signal(20_000);
  const remote = signal(70_000);
  let evaluations = 0;

  const shipping = computed(() => {
    evaluations++;
    return zone() === 'urban' ? urban() : remote();
  });

  expect(shipping()).toBe(20_000);
  expect(evaluations).toBe(1);

  remote.set(75_000);          // Inactive khi urban.
  expect(shipping()).toBe(20_000);
  expect(evaluations).toBe(1);

  zone.set('remote');          // Chuyển dependency.
  expect(shipping()).toBe(75_000);
  expect(evaluations).toBe(2);

  urban.set(30_000);           // Urban đã bị bỏ theo dõi.
  expect(shipping()).toBe(75_000);
  expect(evaluations).toBe(2);

  remote.set(80_000);          // Remote đang active.
  expect(shipping()).toBe(80_000);
  expect(evaluations).toBe(3);
});
~~~

Test vừa kiểm **không tính lại khi update nhánh inactive**, vừa kiểm **tính lại khi update nhánh active**. Đây là mẫu trung tâm của bài: *tác động phụ thuộc theo nhánh, không theo số biến đã khai báo*.

### 5.4. Bổ sung guard với pickup

~~~ts
it('không theo dõi zone/fees khi pickup', () => {
  const fulfillment = signal<'pickup' | 'delivery'>('pickup');
  const zone = signal<'urban' | 'remote'>('urban');
  const fee = signal(20_000);
  let evaluations = 0;

  const shipping = computed(() => {
    evaluations++;
    if (fulfillment() === 'pickup') return 0;
    return zone() === 'urban' ? fee() : 70_000;
  });

  expect(shipping()).toBe(0);
  expect(evaluations).toBe(1);
  zone.set('remote');
  fee.set(30_000);
  expect(shipping()).toBe(0);
  expect(evaluations).toBe(1);

  fulfillment.set('delivery');
  expect(shipping()).toBe(70_000);
  expect(evaluations).toBe(2);
});
~~~

Ở nhánh pickup, `zone` chưa được đọc nên khi chuyển sang delivery, computed **nhìn thấy zone mới nhất** (remote) và trả 70.000 ngay lần tính đầu tiên sau khi đổi method.

### 5.5. Một bug “đúng kết quả, sai dependency” điển hình

~~~ts
// Vẫn trả 0 khi pickup, nhưng đọc phí trước khi return.
const badShipping = computed(() => {
  const urban = urbanFeeVnd();
  const remote = remoteFeeVnd();
  if (fulfillment() === 'pickup') return 0;
  return zone() === 'remote' ? remote : urban;
});
~~~

Nếu `urbanFeeVnd` hoặc `remoteFeeVnd` đổi lúc pickup, computed có thể invalidated do đã đọc chúng. Hãy đưa các reads vào trong nhánh cần dùng, như model ở mục 3.2. **Không** tối ưu ngược bằng `untracked` bừa bãi: fee phải trở thành dependency khi thật sự giao hàng.

## 6. Coupon và membership: nhánh ưu tiên lồng nhau

### 6.1. Ma trận logic đầy đủ

Với subtotal = 100.000đ, couponPercent = 15%, memberPercent = 10%:

| Có coupon | Là member | Discount | Những signals được đọc trong discount |
| --- | --- | ---: | --- |
| Không | Không | 0 | subtotal, couponCode, isMember |
| Không | Có | 10.000 | subtotal, couponCode, isMember, memberPercent |
| Có | Không | 15.000 | subtotal, couponCode, couponPercent |
| Có | Có | 15.000 | subtotal, couponCode, couponPercent; không đọc member |

Với subtotal = **0**, tất cả 4 hàng đều có discount 0; computation **chỉ cần đọc subtotal**.

### 6.2. Unit test business priority

~~~ts
describe('discountVnd - branch priority', () => {
  it('không có ưu đãi thì 0', () => {
    const q = quoteWithAmount();
    expect(q.discountVnd()).toBe(0);
  });

  it('membership chỉ áp dụng khi không có coupon', () => {
    const q = quoteWithAmount();
    q.isMember.set(true);
    expect(q.discountVnd()).toBe(10_000);
  });

  it('coupon có ưu tiên cao hơn membership', () => {
    const q = quoteWithAmount();
    q.isMember.set(true);
    q.couponCode.set('SAVE15');
    expect(q.discountVnd()).toBe(15_000);
  });

  it('xóa coupon thì quay lại membership hiện hành', () => {
    const q = quoteWithAmount();
    q.isMember.set(true);
    q.couponCode.set('SAVE15');
    expect(q.discountVnd()).toBe(15_000);

    q.memberPercent.set(0.20); // Không áp dụng khi coupon.
    expect(q.discountVnd()).toBe(15_000);

    q.couponCode.set(null);
    expect(q.discountVnd()).toBe(20_000);
  });
});
~~~

### 6.3. Counter kiểm ưu tiên coupon bỏ member dependency

~~~ts
it('coupon branch không tracking memberPercent', () => {
  const coupon = signal<string | null>('SAVE15');
  const couponRate = signal(0.15);
  const member = signal(true);
  const memberRate = signal(0.10);
  let evaluations = 0;

  const discount = computed(() => {
    evaluations++;
    if (coupon()) return Math.round(100_000 * couponRate());
    if (member()) return Math.round(100_000 * memberRate());
    return 0;
  });

  expect(discount()).toBe(15_000);
  expect(evaluations).toBe(1);

  memberRate.set(0.20);
  member.set(false);
  expect(discount()).toBe(15_000);
  expect(evaluations).toBe(1);

  couponRate.set(0.25);
  expect(discount()).toBe(25_000);
  expect(evaluations).toBe(2);

  coupon.set(null);
  expect(discount()).toBe(0); // member đã false.
  expect(evaluations).toBe(3);

  member.set(true);
  expect(discount()).toBe(20_000);
  expect(evaluations).toBe(4);
});
~~~

Điểm đáng chú ý: `memberRate.set(0.20)` lúc chưa active vẫn được lưu. Sau khi gỡ coupon và bật member, lần tính mới đọc **0.20**, không phải 0.10. Dependency tracking không bỏ dữ liệu của Signal; nó chỉ bỏ **liên kết theo dõi thay đổi** khi nhánh không dùng.

### 6.4. Test coupon không vô tình cộng hai ưu đãi

~~~ts
it('không stack coupon và membership khi cùng tồn tại', () => {
  const q = quoteWithAmount();
  q.isMember.set(true);
  q.couponCode.set('SAVE15');

  expect(q.discountVnd()).toBe(15_000);
  // Nếu implementation cộng cả hai sẽ trả 25_000.
  expect(q.totalVnd()).toBe(85_000);
});
~~~

Test về **thứ tự business priority** này nên tồn tại ngay cả khi team thay NgRx facade hoặc refactor computed. Không cần phải biết operator nội bộ nào được dùng để suy ra từ dữ liệu và discount.

### 6.5. Một bug do đọc boolean trước khi vào nhánh

~~~ts
// Anti-pattern về dependency khi coupon đang có hiệu lực.
const discount = computed(() => {
  const member = isMember(); // Đọc quá sớm.
  if (couponCode()) return subtotal() * couponPercent();
  return member ? subtotal() * memberPercent() : 0;
});
~~~

Khi có coupon, `isMember` bị theo dõi dù không ảnh hưởng kết quả. Cách viết `if (couponCode()) ...; if (isMember()) ...` ở mục 3.2 là cách thể hiện rõ priority và dependency. Không nên tạo unit test chỉ assert discount 15.000 rồi kết luận dynamic dependencies đúng.

## 7. Nhánh subtotal bằng 0: phụ thuộc bị rút gọn thêm một tầng

### 7.1. Kiểm quy tắc khi giỏ rỗng

Theo implementation, `discountVnd` bắt đầu bằng việc đọc `subtotalVnd()`. Nếu subtotal = 0, computation return trước khi đọc `couponCode/isMember/rates`.

~~~ts
it('giỏ rỗng có discount 0 dù có coupon và member', () => {
  const q = new CheckoutQuoteModel();
  q.couponCode.set('SAVE15');
  q.isMember.set(true);
  q.couponPercent.set(0.80);
  q.memberPercent.set(0.60);

  expect(q.subtotalVnd()).toBe(0);
  expect(q.discountVnd()).toBe(0);
  expect(q.totalVnd()).toBe(0); // pickup.
});
~~~

Nếu đổi sang `delivery`, shipping vẫn có thể phát sinh ngay cả khi giỏ không có dòng hàng vì **đó là business rule được giả định trong model**; trong hệ thống thật thường không cho giao giỏ rỗng. Nếu nghiệp vụ yêu cầu empty basket → shipping 0, phải chỉnh rule và tests tương ứng, không tự suy từ `discountVnd=0`.

### 7.2. Test bỏ coupon dependency khi subtotal trở về 0

~~~ts
it('subtotal bằng 0 làm bỏ dependency coupon', () => {
  const subtotal = signal(100_000);
  const code = signal<string | null>('SAVE15');
  const rate = signal(0.15);
  let evaluations = 0;

  const discount = computed(() => {
    evaluations++;
    const amount = subtotal();
    if (amount === 0) return 0;
    return code() ? Math.round(amount * rate()) : 0;
  });

  expect(discount()).toBe(15_000);
  expect(evaluations).toBe(1);

  subtotal.set(0);
  expect(discount()).toBe(0);
  expect(evaluations).toBe(2);

  rate.set(0.30);
  code.set(null);
  expect(discount()).toBe(0);
  expect(evaluations).toBe(2);

  subtotal.set(100_000);
  expect(discount()).toBe(0); // code đang null.
  expect(evaluations).toBe(3);

  code.set('SAVE30');
  expect(discount()).toBe(30_000);
  expect(evaluations).toBe(4);
});
~~~

Trong giai đoạn subtotal=0, code và rate không phải dependencies. Khi giỏ có hàng trở lại, computation bắt đầu đọc code; sau khi code được điền, nó lại đọc rate hiện hành. Đây là **dependency graph thay đổi ở hai cấp điều kiện**.

### 7.3. Trường hợp subtotal âm cần được chặn ở đâu?

Nếu một dòng có quantity -2 hay unitPriceVnd âm, `subtotalVnd` có thể cho ra số âm. `Math.max(0, subtotal - discount)` chặn phần giá trị âm trong total, nhưng **không hợp thức hóa dữ liệu sai**. Nên validate `QuoteLine` khi nhận từ form/API/domain command, và test validation riêng:

~~~ts
function validateLine(line: QuoteLine): QuoteLine {
  if (!Number.isSafeInteger(line.quantity) || line.quantity < 0) {
    throw new Error('Invalid quantity');
  }
  if (!Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0) {
    throw new Error('Invalid price');
  }
  return line;
}
~~~

Test `computed` không được tự gánh hết bài toán input validation; tách đúng trách nhiệm giúp phản ánh **đồ thị phụ thuộc** và **domain invariant** rõ hơn.

## 8. Computed nối tầng: kiểm cả chuyển nhánh và kết quả cuối

### 8.1. Đồ thị thật có nhiều tầng

~~~text
lines ──► subtotal ─┬─────────► total
                    └──► discount ──► total
                              ▲
                     coupon/member branches

fulfillment ──► shipping ────► total
                     ▲
                zone + fee branch
~~~

Test `discountVnd()` đúng không đảm bảo `totalVnd()` đúng nếu `total` còn lỗi trừ cộng hoặc một UI layer copy subtotal sang writable signal khác.

### 8.2. Full transition giữ một model qua nhiều nhánh

~~~ts
it('total cập nhật đúng qua các lần chuyển nhánh', () => {
  const q = quoteWithAmount(100_000);

  // T0: pickup, no coupon/member.
  expect(q.totalVnd()).toBe(100_000);

  // T1: delivery urban, fee=20.000.
  q.fulfillment.set('delivery');
  expect(q.totalVnd()).toBe(120_000);

  // T2: member 10%.
  q.isMember.set(true);
  expect(q.totalVnd()).toBe(110_000);

  // T3: coupon 15% wins.
  q.couponCode.set('SAVE15');
  expect(q.totalVnd()).toBe(105_000);

  // T4: remote fee 70.000.
  q.zone.set('remote');
  expect(q.totalVnd()).toBe(155_000);

  // T5: rate member đổi, không ảnh hưởng vì có coupon.
  q.memberPercent.set(0.25);
  expect(q.totalVnd()).toBe(155_000);

  // T6: xóa coupon -> member 25% đang active.
  q.couponCode.set(null);
  expect(q.totalVnd()).toBe(145_000);

  // T7: quay lại pickup -> shipping 0.
  q.fulfillment.set('pickup');
  expect(q.totalVnd()).toBe(75_000);
});
~~~

Từng kết quả đều có thể kiểm bằng công thức:

| Mốc | Subtotal | Discount | Shipping | Total |
| --- | ---: | ---: | ---: | ---: |
| T0 | 100.000 | 0 | 0 | 100.000 |
| T1 | 100.000 | 0 | 20.000 | 120.000 |
| T2 | 100.000 | 10.000 | 20.000 | 110.000 |
| T3 | 100.000 | 15.000 | 20.000 | 105.000 |
| T4 | 100.000 | 15.000 | 70.000 | 155.000 |
| T5 | 100.000 | 15.000 | 70.000 | 155.000 |
| T6 | 100.000 | 25.000 | 70.000 | 145.000 |
| T7 | 100.000 | 25.000 | 0 | 75.000 |

Đây là một test **transition sequence**: khác với tests độc lập ở mục 4, nó chủ ý kiểm việc reactive graph chuyển nhánh rồi quay lại trong cùng instance.

### 8.3. Test downstream không recompute khi computed trung gian không đổi

~~~ts
it('downstream có thể giữ cache khi intermediate output vẫn bằng', () => {
  const count = signal(2);
  let intermediateRuns = 0;
  let downstreamRuns = 0;

  const isEven = computed(() => {
    intermediateRuns++;
    return count() % 2 === 0;
  });
  const label = computed(() => {
    downstreamRuns++;
    return isEven() ? 'Chẵn' : 'Lẻ';
  });

  expect(label()).toBe('Chẵn');
  expect(intermediateRuns).toBe(1);
  expect(downstreamRuns).toBe(1);

  count.set(4);
  expect(label()).toBe('Chẵn');
  expect(intermediateRuns).toBe(2);
  // Khi isEven giữ cùng giá trị boolean, Angular có thể
  // xác nhận label không cần chạy lại.
  expect(downstreamRuns).toBe(1);

  count.set(5);
  expect(label()).toBe('Lẻ');
  expect(downstreamRuns).toBe(2);
});
~~~

Test trên dựa trên contract memoization/equality của computed Angular và là kiểm tra tối ưu hóa trong phiên bản hỗ trợ. Khi cần tính portable theo các phiên bản framework, ưu tiên assert output và số lần thực hiện **work nặng do code của ta sở hữu**, không phụ thuộc vào private scheduling internals.

### 8.4. Dependency gián tiếp không có nghĩa đọc tất cả inputs

`totalVnd` đọc `shippingVnd`. Nếu shipping đang pickup, `total` có dependency lên **computed shipping**, nhưng shipping không theo dõi `remoteFeeVnd`. Vì vậy `remoteFeeVnd.set(...)` không nhất thiết làm `total` re-evaluate. Đây là lợi ích khi tách computations thành những khối thuần, có scope rõ.

### 8.5. Không copy subtotal, discount và total thành ba writable stores

~~~ts
// Anti-pattern: đồng bộ bằng effect từ computed vào writable Signal.
readonly total = signal(0);

effect(() => {
  this.total.set(
    this.subtotal() - this.discount() + this.shipping()
  );
});
~~~

Nếu total chỉ là giá trị dẫn xuất synchronous, dùng `computed`. Một mutable `total` thứ hai có thể tạm lệch khi dependencies đổi; effect scheduling khác với đọc computed ngay. Test trực tiếp graph nên không cần chờ effect hay fake timers.

## 9. Kiểm bảng điều kiện bằng parameterized tests

### 9.1. Trường hợp độc lập phù hợp table-driven

Khi có hai method, hai zones, hai loại promotion và hai mức member, số combination tăng nhanh. Thay vì 20 tests copy/paste, định nghĩa bảng input→expected rõ:

~~~ts
type Scenario = {
  title: string;
  fulfillment: 'pickup' | 'delivery';
  zone: 'urban' | 'remote';
  coupon: string | null;
  member: boolean;
  expectedShipping: number;
  expectedDiscount: number;
  expectedTotal: number;
};

const scenarios: readonly Scenario[] = [
  {
    title: 'pickup, không ưu đãi',
    fulfillment: 'pickup',
    zone: 'urban',
    coupon: null,
    member: false,
    expectedShipping: 0,
    expectedDiscount: 0,
    expectedTotal: 100_000
  },
  {
    title: 'delivery urban + member',
    fulfillment: 'delivery',
    zone: 'urban',
    coupon: null,
    member: true,
    expectedShipping: 20_000,
    expectedDiscount: 10_000,
    expectedTotal: 110_000
  },
  {
    title: 'delivery remote + coupon và member',
    fulfillment: 'delivery',
    zone: 'remote',
    coupon: 'SAVE15',
    member: true,
    expectedShipping: 70_000,
    expectedDiscount: 15_000,
    expectedTotal: 155_000
  },
  {
    title: 'pickup + coupon',
    fulfillment: 'pickup',
    zone: 'remote',
    coupon: 'SAVE15',
    member: false,
    expectedShipping: 0,
    expectedDiscount: 15_000,
    expectedTotal: 85_000
  }
];

for (const s of scenarios) {
  it(s.title, () => {
    const q = quoteWithAmount();
    q.fulfillment.set(s.fulfillment);
    q.zone.set(s.zone);
    q.couponCode.set(s.coupon);
    q.isMember.set(s.member);

    expect(q.shippingVnd()).toBe(s.expectedShipping);
    expect(q.discountVnd()).toBe(s.expectedDiscount);
    expect(q.totalVnd()).toBe(s.expectedTotal);
  });
}
~~~

Các tests được sinh từ bảng nhưng mỗi case **tạo một model mới**; không có rò state qua case. Trong bảng nên dùng expected numbers được tính/kiểm riêng, không tạo expected bằng cách gọi lại chính `q.totalVnd()` — làm vậy chỉ so function với chính nó.

### 9.2. Branch coverage khác line coverage

Một dòng:

~~~ts
return condition() ? a() : b();
~~~

có thể được đánh dấu “covered” sau một test chỉ chạy nhánh A, tùy báo cáo coverage. Kể cả 100% line coverage cũng không bảo đảm:

- Đã đổi A→B→A trong cùng computed instance.
- Đã kiểm invalidation của branch đang active.
- Đã kiểm **không** theo dõi branch inactive.
- Đã kiểm rate khác nhau và thứ tự ưu tiên.

Hãy dùng ma trận **condition × branch × transition × inactive update** hơn là đòi tỷ lệ code coverage mù.

### 9.3. Tổ hợp nhiều chiều dễ gây test explosion

Nếu có 2 fulfillment × 2 zone × 2 coupon states × 2 member states × 3 subtotal levels = 48 combinations. Không phải lúc nào cũng cần đủ 48 tests. Có thể chia:

1. **Decision table** test giá trị đại diện cho mỗi business branch.
2. **Transition tests** kiểm dependency graph thay đổi theo trình tự.
3. **Boundary tests** cho subtotal=0, couponPercent=0/1, quantity/price validation.
4. **Integration tests** kiểm UI/DI khi những giá trị được render thực tế.

Tối ưu số case nhưng đừng bỏ các combination làm thay đổi quyết định nghiệp vụ.

### 9.4. Property-based assertions khi miền input lớn

Với các inputs hợp lệ, có thể phát biểu:

~~~text
discountVnd >= 0
discountVnd <= subtotalVnd
shippingVnd >= 0
totalVnd >= shippingVnd
subtotalVnd = sum(line.quantity * line.unitPriceVnd)
pickup -> shippingVnd = 0
couponCode != null and subtotal > 0 -> memberRate không quyết định discount
~~~

Property-based testing có thể tạo nhiều dữ kiện khác nhau, nhưng test **dynamic tracking** vẫn cần chuỗi thay đổi cụ thể và đo dependency behavior; property chỉ kiểm output không đủ chứng minh branch pruning.

## 10. Equality: một thay đổi input chưa chắc tạo output mới

### 10.1. Equality mặc định của Signal

Angular Signals mặc định so sánh bằng một cơ chế tương đương `Object.is`, trừ khi lập trình viên khai báo `equal` tùy chỉnh. Với primitive:

~~~ts
const fee = signal(20_000);
fee.set(20_000);
// Không đổi giá trị theo equality mặc định.
~~~

Test không nên kỳ vọng re-evaluation khi đặt lại cùng giá trị. Với object/array, hai references khác nhau mặc định được xem là khác dù nội dung giống nhau.

### 10.2. Đừng nhầm “dependency active” với “phải phát output khác”

~~~ts
const amount = signal(100_000);
const rate = signal(0.15);
const discount = computed(() =>
  Math.round(amount() * rate())
);

expect(discount()).toBe(15_000);
amount.set(100_001);
expect(discount()).toBe(15_000);
~~~

Vì phép làm tròn, một input đổi nhưng **giá trị discount vẫn bằng**. `amount` vẫn là dependency được đọc; test chỉ nhìn output không thể kết luận Angular đã bỏ dependency ấy. Nếu đang kiểm branch tracking, dùng counter callback hoặc trigger thay đổi **đủ làm output khác** rồi assert kết quả.

### 10.3. `computed(..., { equal })` theo business semantics

Giả sử API trả nhiều phiên bản object có cùng `id/revision` nhưng được cấp references mới:

~~~ts
import { computed, signal } from '@angular/core';

type Summary = { id: string; revision: number };

const selected = signal<Summary>({
  id: 'W42',
  revision: 7
});

const summary = computed(
  () => ({
    id: selected().id,
    revision: selected().revision
  }),
  {
    equal: (a, b) =>
      a.id === b.id && a.revision === b.revision
  }
);
~~~

Comparator định nghĩa “cùng summary” nếu cùng ID và revision. Nhưng nếu UI cần hiển thị một field khác không được xét (ví dụ title), equality đó có thể che update thật. **Chỉ dùng comparator phù hợp với contract của output**, không dùng deep-equal tùy tiện để “giảm renders”.

### 10.4. Test comparator thay vì kiểm private implementation

~~~ts
it('summary thay đổi khi revision thay đổi', () => {
  const selected = signal({ id: 'W42', revision: 7 });
  const vm = computed(
    () => ({
      id: selected().id,
      revision: selected().revision
    }),
    {
      equal: (a, b) =>
        a.id === b.id && a.revision === b.revision
    }
  );

  expect(vm()).toEqual({ id: 'W42', revision: 7 });
  selected.set({ id: 'W42', revision: 7 });
  expect(vm()).toEqual({ id: 'W42', revision: 7 });
  selected.set({ id: 'W42', revision: 8 });
  expect(vm()).toEqual({ id: 'W42', revision: 8 });
});
~~~

Test này kiểm **giá trị output** nhưng chưa chứng minh downstream có hay không bị notify khi equal. Nếu notification optimization là yêu cầu đã có trong contract, có thể thêm downstream computed với counter, đọc ở ranh giới phù hợp và kiểm behavior, thay vì spy vào private Angular graph.

### 10.5. Equality tùy chỉnh có thể phá branch switch

~~~ts
// Anti-pattern: comparator chỉ xét một field không đại diện đủ.
const display = computed(
  () => ({
    mode: mode(),
    amount: amountForMode()
  }),
  { equal: (a, b) => a.amount === b.amount }
);
~~~

Nếu chuyển `mode='pickup'` sang `'delivery'` nhưng amount vẫn 0, comparator có thể giữ **output mode cũ**, khiến UI đọc sai mode. Với union/branch ViewModel, comparator thường phải xét discriminant và mọi fields thuộc hợp đồng; đôi khi giữ equality mặc định đơn giản và an toàn hơn.

## 11. Object/array mutation: “test computed không cập nhật” chưa chắc do nhánh

### 11.1. Mutation in-place không báo Signal đổi reference

~~~ts
interface Item {
  id: string;
  price: number;
}

const items = signal<Item[]>([{ id: 'A', price: 10 }]);
const total = computed(() =>
  items().reduce((sum, item) => sum + item.price, 0)
);

expect(total()).toBe(10);

items()[0].price = 20; // Anti-pattern: mutate object in-place.
// Không có Signal set/update bằng reference mới.
expect(total()).toBe(10); // Computed có thể vẫn dùng cache.
~~~

Việc `items()[0].price = 20` sửa dữ liệu trong object hiện có nhưng không tạo notification; khi đọc `total()`, Angular có thể dùng cache cũ. Không được chẩn đoán nhầm thành “computed không theo dõi item.price” — Angular Signals theo dõi **đọc Signal**, không tự động theo dõi mutation trên từng field JS object.

`Item` trong ví dụ được cố ý khai báo có các field mutable để thể hiện một lỗi **TypeScript vẫn cho phép**. Trong production, ưu tiên khai báo dữ liệu domain là `readonly`/immutable để ngăn cả dạng mutation này ở compile-time; dù vậy, quy tắc tạo reference mới khi cập nhật writable Signal vẫn cần được tuân thủ.

### 11.2. Cập nhật immutable để computed nhận giá trị mới

~~~ts
items.update(previous =>
  previous.map(item =>
    item.id === 'A'
      ? { ...item, price: 20 }
      : item
  )
);
expect(total()).toBe(20);
~~~

`update` trả array reference mới và item reference mới tại ID thay đổi, giúp Signal nhận đúng state transition.

### 11.3. Đừng sort input array ngay trong computed

~~~ts
const sorted = computed(() =>
  items().sort((a, b) => a.price - b.price)
);
~~~

`Array.sort` mutate array đang được giữ trong Signal; computed nên là phép dẫn xuất thuần:

~~~ts
const sorted = computed(() =>
  [...items()].sort((a, b) => a.price - b.price)
);
~~~

### 11.4. Test source không bị mutate bởi projection

~~~ts
it('sort computed không làm đổi thứ tự input', () => {
  const items = signal<readonly Item[]>([
    { id: 'A', price: 20 },
    { id: 'B', price: 10 }
  ]);
  const sorted = computed(() =>
    [...items()].sort((a, b) => a.price - b.price)
  );

  expect(sorted().map(x => x.id)).toEqual(['B', 'A']);
  expect(items().map(x => x.id)).toEqual(['A', 'B']);
});
~~~

Đây là test quan trọng khi thay một chain RxJS `map(items => items.sort(...))` bằng Signals: code thuần có thể có cùng output nhưng làm hỏng input owner.

### 11.5. Dữ liệu đọc qua API bên ngoài Signal

~~~ts
const profile = { loyaltyRate: 0.10 };
const isMember = signal(true);
const discount = computed(() =>
  isMember() ? 100_000 * profile.loyaltyRate : 0
);
~~~

Nếu sau đó sửa `profile.loyaltyRate = 0.20`, không có Signal notification vì `profile` là object JS thường. Khi computed re-evaluate bởi lý do khác, nó **có thể** nhìn thấy 0.20, tạo hành vi khó dự đoán. Nếu giá trị phải reactive, bọc bằng Signal/read-only projection có ownership rõ; nếu đó là constant, đừng mutation sau khởi tạo.

## 12. `untracked`: công cụ hữu ích nhưng dễ che dependency

### 12.1. Mục đích của `untracked`

`untracked` cho phép đọc một Signal **không ghi nhận dependency của lần đọc đó** trong reactive context hiện hành. Ví dụ một tính toán chỉ cần `price` để cho ra kết quả nhưng muốn thêm diagnostics text không ảnh hưởng dependency:

~~~ts
import { computed, signal, untracked } from '@angular/core';

const price = signal(100);
const debugLabel = signal('cart #42');

const amount = computed(() => {
  const label = untracked(debugLabel);
  // label chỉ được dùng để diagnostics minh họa.
  void label;
  return price() * 2;
});
~~~

Đổi `debugLabel` không invalidates `amount`; đổi `price` thì có.

### 12.2. Test sự khác nhau giữa tracked/untracked

~~~ts
it('đọc untracked không tạo dependency', () => {
  const price = signal(10);
  const label = signal('first');
  let evaluations = 0;

  const amount = computed(() => {
    evaluations++;
    void untracked(label);
    return price() * 2;
  });

  expect(amount()).toBe(20);
  expect(evaluations).toBe(1);

  label.set('second');
  expect(amount()).toBe(20);
  expect(evaluations).toBe(1);

  price.set(11);
  expect(amount()).toBe(22);
  expect(evaluations).toBe(2);
});
~~~

Đây là một **chủ đích rõ**: debugLabel không được dùng quyết định output. Dùng untracked để “fix số lần recompute” mà bỏ một input nghiệp vụ là bug.

### 12.3. Anti-pattern: bỏ dependency mà output thật sự cần

~~~ts
const zone = signal<'urban' | 'remote'>('urban');
const urbanFee = signal(20_000);
const remoteFee = signal(70_000);

const wrongShipping = computed(() =>
  zone() === 'remote'
    ? untracked(remoteFee)  // Sai: fee phải là dependency!
    : urbanFee()
);
~~~

Khi đang remote, `remoteFee.set(80_000)` **không** làm computed dirty; đọc lại `wrongShipping()` vẫn có thể thấy cache 70.000. Chỉ khi một dependency khác (như `zone`) đổi và computation thực thi lại, remoteFee mới được đọc, tạo hiện tượng “lâu lâu mới cập nhật”.

### 12.4. Test phát hiện việc vô tình dùng untracked

~~~ts
it('remote fee phải là dependency active', () => {
  const q = quoteWithAmount();
  q.fulfillment.set('delivery');
  q.zone.set('remote');
  expect(q.shippingVnd()).toBe(70_000);

  q.remoteFeeVnd.set(80_000);
  expect(q.shippingVnd()).toBe(80_000);
});
~~~

Test này không cần biết implementation dùng `untracked` hay không. Nó sẽ fail nếu remoteFee không được tracking đúng khi nhánh remote active.

### 12.5. `untracked` không phải một công cụ “tắt reactivity toàn cục”

`untracked(() => { ... })` hoặc `untracked(signalGetter)` chỉ ngăn việc ghi nhận dependencies trong reactive context ở phạm vi lời gọi. Nó không xóa Signal state, không chặn chính Signal được cập nhật và không tự unsubscribe một HTTP Observable.

## 13. Short-circuit và optional access cũng tạo nhánh

### 13.1. Biểu thức `&&` hoặc `||` ẩn một dependency

~~~ts
const enabled = signal(false);
const threshold = signal(5);
const count = signal(10);

const canProceed = computed(() =>
  enabled() && count() >= threshold()
);
~~~

Khi `enabled=false`, JS short-circuit khiến `count()` và `threshold()` **không được đọc**. Khi enabled true, cả hai bắt đầu được tracking.

~~~ts
it('enabled=false bỏ count/threshold', () => {
  const enabled = signal(false);
  const count = signal(10);
  const threshold = signal(5);
  let runs = 0;
  const result = computed(() => {
    runs++;
    return enabled() && count() >= threshold();
  });

  expect(result()).toBeFalse();
  expect(runs).toBe(1);
  count.set(20);
  threshold.set(10);
  expect(result()).toBeFalse();
  expect(runs).toBe(1);

  enabled.set(true);
  expect(result()).toBeTrue();
  expect(runs).toBe(2);
});
~~~

### 13.2. `||` cũng có dependency tùy nhánh

~~~ts
const fallback = signal('Guest');
const provided = signal<string | null>(null);
const name = computed(() =>
  provided() || fallback()
);
~~~

Nếu provided là chuỗi khác rỗng, fallback không được đọc. Nhưng `provided=''` (chuỗi rỗng) cũng dẫn đến fallback do truthiness, khác với toán tử nullish:

~~~ts
const nameNullish = computed(() =>
  provided() ?? fallback()
);
~~~

Khi provided='', `nameNullish()` trả '' và không theo dõi fallback. Đây có thể là **business rule khác**, không phải chỉ cách viết. Test phải ghi rõ “rỗng” được coi là thiếu hay giá trị hợp lệ.

### 13.3. Optional chaining có thể bỏ đọc Signals phía sau

~~~ts
const selected = signal<{ id: string } | null>(null);
const details = signal<Record<string, string>>({});

const selectedTitle = computed(() => {
  const current = selected();
  if (current === null) return 'Chưa chọn';
  return details()[current.id] ?? 'Không tìm thấy';
});
~~~

Khi selected=null, computed không đọc `details()`. Update details không cần tính lại title cho màn hình chưa chọn. Khi chọn một ID, `details()` bắt đầu trở thành dependency. Cách này tốt hơn việc luôn gọi `details()` rồi chỉ kiểm selected=null ở cuối.

### 13.4. Dependency tracking là theo Signal, không theo phần tử của object

Trong `selectedTitle`, một lần đọc `details()` khiến computed phụ thuộc vào **Signal chứa cả record**, không riêng key `details()[current.id]`. Nếu cập nhật record bằng reference mới ở key khác, selectedTitle có thể được tính lại dù title đang chọn không đổi. Muốn dependency hẹp theo entity, có thể phân chia owner/selectors theo key (khi complexity đáng giá), dùng cache computed hoặc equality phù hợp. Không phóng đại rằng Angular tự tracking từng property của object JS.

### 13.5. “Đọc trước để log” có thể làm tracking rộng hơn

~~~ts
const title = computed(() => {
  const snapshot = details(); // Đọc sớm vì debug.
  if (!selected()) return 'Chưa chọn';
  return snapshot[selected()!.id] ?? 'Không tìm thấy';
});
~~~

Dù khi chưa chọn, output là “Chưa chọn”, computed vẫn tracking `details`. Nếu diagnostics không phải input business, dùng logging tại một boundary phù hợp hoặc `untracked` với hiểu biết rõ; tốt nhất là **đặt reads sau guard** để code phản ánh dependency thật.

## 14. Angular component test: logic đúng chưa chắc DOM đúng

### 14.1. Standalone OnPush component đọc computed

Unit test trên `CheckoutQuoteModel` xác nhận domain calculation. Angular component test cần xác nhận template thật sự **đọc computed đang hoạt động** và Angular render đúng khi inputs thay đổi.

~~~ts
// quote-summary.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  signal
} from '@angular/core';
import { CheckoutQuoteModel } from './checkout-quote.model';

@Component({
  selector: 'app-quote-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p data-testid="subtotal">
      {{ quote.subtotalVnd() }}
    </p>
    <p data-testid="discount">
      {{ quote.discountVnd() }}
    </p>
    <p data-testid="shipping">
      {{ quote.shippingVnd() }}
    </p>
    <strong data-testid="total">
      {{ quote.totalVnd() }}
    </strong>

    @if (showDetails()) {
      <section data-testid="details">
        Phương thức: {{ quote.fulfillment() }}
      </section>
    }
  `
})
export class QuoteSummaryComponent {
  readonly quote = new CheckoutQuoteModel();
  readonly showDetails = signal(false);
}
~~~

Template trực tiếp đọc Signals. Khi value thay đổi, Angular theo dõi Signal được đọc bởi template và đánh dấu view cần cập nhật. `OnPush` không yêu cầu lập trình viên tự thay đổi một object reference của component nếu component đọc Signal; nhưng unit test vẫn cần một render boundary.

### 14.2. Test DOM khi chuyển từ pickup sang remote

~~~ts
import { TestBed } from '@angular/core/testing';
import { QuoteSummaryComponent } from './quote-summary.component';

describe('QuoteSummaryComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [QuoteSummaryComponent]
    }).compileComponents();
  });

  it('render computed total khi đổi nhiều nhánh', async () => {
    const fixture = TestBed.createComponent(
      QuoteSummaryComponent
    );
    const q = fixture.componentInstance.quote;
    q.lines.set([{
      id: 'L1',
      quantity: 2,
      unitPriceVnd: 50_000
    }]);
    fixture.detectChanges();

    const totalText = () =>
      fixture.nativeElement
        .querySelector('[data-testid="total"]')
        .textContent.trim();

    expect(totalText()).toBe('100000');

    q.fulfillment.set('delivery');
    q.zone.set('remote');
    q.couponCode.set('SAVE15');

    await fixture.whenStable();
    fixture.detectChanges();
    expect(totalText()).toBe('155000');

    q.fulfillment.set('pickup');
    await fixture.whenStable();
    fixture.detectChanges();
    expect(totalText()).toBe('85000');
  });
});
~~~

`fixture.detectChanges()` là lần render rõ ràng trong test; `fixture.whenStable()` hỗ trợ các cơ chế cập nhật được Angular test environment lên lịch, đặc biệt với OnPush/zoneless setups. Không dùng `setTimeout(100)` để “cho computed tính xong”: bản thân computed là synchronous khi được đọc, còn DOM update tuân theo Angular rendering.

### 14.3. Kiểm @if branch khi chỉ render chi tiết theo điều kiện

~~~ts
it('ẩn/hiện nhánh chi tiết theo Signal', async () => {
  const fixture = TestBed.createComponent(
    QuoteSummaryComponent
  );
  fixture.detectChanges();
  const details = () => fixture.nativeElement
    .querySelector('[data-testid="details"]');

  expect(details()).toBeNull();
  fixture.componentInstance.showDetails.set(true);
  await fixture.whenStable();
  fixture.detectChanges();
  expect(details().textContent).toContain('pickup');

  fixture.componentInstance.showDetails.set(false);
  await fixture.whenStable();
  fixture.detectChanges();
  expect(details()).toBeNull();
});
~~~

Điều này kiểm **template control flow**, không phải nguyên tắc dynamic dependencies của `quote.shippingVnd`. Muốn kiểm `shippingVnd` không tracking remote fee lúc pickup, test cơ chế ở mục 5 vẫn phù hợp hơn vì DOM không quan sát được trực tiếp số lần callback computed chạy.

### 14.4. Tách sai DOM mapping khỏi sai business computation

Nếu `q.totalVnd()===155_000` nhưng DOM hiển thị `120000`, khả năng cao template đang đọc một writable mirror hoặc biến cũ; không nên sửa logic `computed` trước khi xác định binding.

Nếu cả unit `q.totalVnd()` lẫn DOM cùng trả sai, kiểm decision table/branch ordering trong model.

Một bộ test tốt có **nhiều unit tests nhanh** và **ít component integration tests** cho những bindings/conditional render quan trọng.

## 15. Test signal inputs: setInput trước khi đọc required input

Angular hỗ trợ signal-based inputs như `input()`, `input.required()`. Chúng cũng có thể là dependencies của `computed()`; trong component tests cần đi qua **component input binding mechanism**, không cố gọi `.set()` trên InputSignal (nó không phải writable Signal của component).

### 15.1. Component có nhiều nhánh trên input

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-price-badge',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <span data-testid="price">{{ displayVnd() }}</span>
  `
})
export class PriceBadgeComponent {
  readonly baseVnd = input.required<number>();
  readonly saleEnabled = input(false);
  readonly salePercent = input(0.10);

  readonly displayVnd = computed(() => {
    const base = this.baseVnd();
    if (!this.saleEnabled()) return base;
    return Math.round(base * (1 - this.salePercent()));
  });
}
~~~

Khi `saleEnabled=false`, `displayVnd` không đọc `salePercent`. Khi bật sale, nó bắt đầu tracking `salePercent`. `baseVnd` là required input, phải được cung cấp trước khi template/computed đọc.

### 15.2. Test qua `ComponentRef.setInput`

~~~ts
it('input branch chuyển từ normal sang sale rồi quay lại', () => {
  TestBed.configureTestingModule({
    imports: [PriceBadgeComponent]
  });
  const fixture = TestBed.createComponent(PriceBadgeComponent);

  // Cung cấp required input trước detectChanges.
  fixture.componentRef.setInput('baseVnd', 100_000);
  fixture.componentRef.setInput('saleEnabled', false);
  fixture.detectChanges();

  const badgeText = () =>
    fixture.nativeElement.querySelector('[data-testid="price"]')
      .textContent.trim();

  expect(badgeText()).toBe('100000');

  fixture.componentRef.setInput('salePercent', 0.25);
  fixture.detectChanges();
  expect(badgeText()).toBe('100000'); // Sale đang tắt.

  fixture.componentRef.setInput('saleEnabled', true);
  fixture.detectChanges();
  expect(badgeText()).toBe('75000');

  fixture.componentRef.setInput('saleEnabled', false);
  fixture.detectChanges();
  expect(badgeText()).toBe('100000');
});
~~~

Đây là test về **consumer input contract**; không cần ép kiểu `fixture.componentInstance.saleEnabled as WritableSignal` để gọi `set()`. `setInput` diễn đạt đúng luồng dữ liệu của Angular parent→child.

### 15.3. Cẩn thận khi read required input quá sớm

Nếu tạo component rồi gọi `fixture.componentInstance.displayVnd()` trước khi set `baseVnd`, Angular có thể báo required input chưa được cung cấp. Đó không phải lỗi dynamic tracking. Trong test:

~~~text
createComponent
→ componentRef.setInput('baseVnd', validNumber)
→ detectChanges / đọc computed
→ assert
~~~

Với input transform/alias, dùng tên public input binding đúng như component contract. Test required input missing có thể viết riêng khi muốn kiểm error behavior.

### 15.4. Parent-driven test khi có nhiều input liên kết

Nếu hai inputs phải thay cùng nhau trong một change detection pass, host component test hoặc `setInput` cả hai trước `detectChanges` sẽ tránh quan sát một trạng thái trung gian không có trong hợp đồng. Ngược lại, nếu UI thật có thể nhận inputs lần lượt, nên test các trạng thái trung gian có ý nghĩa.

## 16. Service computed có DI: khi nào cần TestBed?

### 16.1. Model thuần và service có injection khác nhau

`CheckoutQuoteModel` ở mục 3 không inject gì; `new CheckoutQuoteModel()` đủ. Nếu một `@Injectable()` cần config, service khác hoặc lifecycle, dùng Angular TestBed để tạo **đúng injection context**.

~~~ts
import {
  Injectable,
  InjectionToken,
  computed,
  inject,
  signal
} from '@angular/core';

export const DEFAULT_MEMBER_RATE =
  new InjectionToken<number>('DEFAULT_MEMBER_RATE');

@Injectable()
export class MemberPriceService {
  private readonly defaultRate =
    inject(DEFAULT_MEMBER_RATE);

  readonly baseVnd = signal(100_000);
  readonly enabled = signal(false);
  readonly overrideRate = signal<number | null>(null);

  readonly finalVnd = computed(() => {
    const base = this.baseVnd();
    if (!this.enabled()) return base;
    const rate = this.overrideRate() ?? this.defaultRate;
    return Math.round(base * (1 - rate));
  });
}
~~~

`overrideRate` chỉ được đọc khi enabled=true. `defaultRate` là **DI value**, không phải reactive Signal; nếu application có nhu cầu cập nhật config theo runtime, đưa config vào Signal/observable bridge với owner rõ, không mutate một object DI rồi mong computed tự theo dõi.

### 16.2. Test override provider

~~~ts
import { TestBed } from '@angular/core/testing';

describe('MemberPriceService', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        MemberPriceService,
        {
          provide: DEFAULT_MEMBER_RATE,
          useValue: 0.12
        }
      ]
    });
  });

  it('enabled=false bỏ overrideRate, true đọc rate mới', () => {
    const service = TestBed.inject(MemberPriceService);
    expect(service.finalVnd()).toBe(100_000);

    service.overrideRate.set(0.20);
    expect(service.finalVnd()).toBe(100_000);

    service.enabled.set(true);
    expect(service.finalVnd()).toBe(80_000);

    service.overrideRate.set(null);
    expect(service.finalVnd()).toBe(88_000);
  });
});
~~~

Nếu một service được provide tại **root**, TestBed inject một instance trong test environment; nếu provide tại **component**, nhiều components có thể có nhiều instances với Signals độc lập. Khi dependency scope là yêu cầu, test DI ownership riêng, không tự xem một unit test của service là bằng chứng toàn app sử dụng đúng instance.

### 16.3. `TestBed.runInInjectionContext` không tự biến computed thành async

Để chạy một hàm tạo `toSignal`/`inject` cần context, có thể dùng `TestBed.runInInjectionContext(() => ...)`. Nhưng callback `computed` chỉ đọc Signals đồng bộ vẫn được đánh giá khi consumer gọi. Tránh dùng `fakeAsync/tick` cho một expression computed không có scheduler.

### 16.4. Teardown của service

Nếu service chỉ có Signals/computed thuần, thông thường không có manual subscription cần cleanup. Nếu service dùng `toSignal`, `effect` hoặc timers, lifetime gắn với injector/DestroyRef; khi test cần chứng minh cleanup, dùng TestBed/component fixture teardown và test nguồn Observable tương ứng. **Không** gán thuộc tính leak-free cho computed đơn thuần rồi suy rằng mọi upstream RxJS subscription cũng đã dừng.

## 17. Dữ liệu RxJS đi vào computed: hai loại dependency khác nhau

Một feature Angular có thể nhận HTTP/WebSocket stream bằng RxJS, rồi chuyển dữ liệu hiện hành thành Signal để UI dùng `computed`. Cần phân biệt:

1. **Dependency của computed:** Những Signals được callback đọc ở nhánh hiện hành.
2. **Subscription của RxJS source:** Subscription do `toSignal` hoặc service tạo để nhận values từ Observable.

Thay đổi nhánh của computed **không tự động** hủy một subscription RxJS độc lập đang được `toSignal` sở hữu.

### 17.1. Mô hình state từ Observable

~~~ts
import {
  Injectable,
  InjectionToken,
  computed,
  inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

export type RemoteQuoteState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'ready'; amountVnd: number }
  | { kind: 'error'; message: string };

export const REMOTE_QUOTE_STATE =
  new InjectionToken<Observable<RemoteQuoteState>>(
    'REMOTE_QUOTE_STATE'
  );

@Injectable()
export class RemoteQuoteProjection {
  private readonly source$ = inject(REMOTE_QUOTE_STATE);

  readonly remote = toSignal(this.source$, {
    initialValue: { kind: 'idle' } as RemoteQuoteState
  });

  readonly label = computed(() => {
    const state = this.remote();
    switch (state.kind) {
      case 'idle':
        return 'Chưa tính';
      case 'loading':
        return 'Đang tính';
      case 'ready':
        return state.amountVnd + ' VND';
      case 'error':
        return state.message;
    }
  });
}
~~~

`RemoteQuoteProjection.label` phụ thuộc vào Signal `remote`. Mỗi emission của Observable cập nhật `remote` theo cơ chế interop, sau đó đọc `label()` sẽ dẫn xuất nhánh tương ứng. Vì payload là một discriminated union **nằm trong một Signal**, Angular theo dõi **toàn bộ Signal remote**, không riêng field `message` hoặc `amountVnd`.

### 17.2. Test với `BehaviorSubject` điều khiển đầu vào

~~~ts
import { TestBed } from '@angular/core/testing';
import { BehaviorSubject } from 'rxjs';

describe('RemoteQuoteProjection', () => {
  let source: BehaviorSubject<RemoteQuoteState>;

  beforeEach(() => {
    source = new BehaviorSubject<RemoteQuoteState>({
      kind: 'idle'
    });
    TestBed.configureTestingModule({
      providers: [
        RemoteQuoteProjection,
        {
          provide: REMOTE_QUOTE_STATE,
          useValue: source.asObservable()
        }
      ]
    });
  });

  afterEach(() => source.complete());

  it('đổi nhánh idle/loading/ready/error', () => {
    const projection = TestBed.inject(RemoteQuoteProjection);

    expect(projection.label()).toBe('Chưa tính');
    source.next({ kind: 'loading' });
    expect(projection.label()).toBe('Đang tính');
    source.next({ kind: 'ready', amountVnd: 145_000 });
    expect(projection.label()).toBe('145000 VND');
    source.next({ kind: 'error', message: 'HTTP 503' });
    expect(projection.label()).toBe('HTTP 503');
  });
});
~~~

Ở đây `BehaviorSubject.next` phát **đồng bộ** đến subscription của `toSignal`. Vì test đọc `projection.label()` trực tiếp và không cần DOM, không dùng sleep hoặc `fakeAsync/tick`. Nếu nguồn Observable có debounce/timers, hãy kiểm scheduler của RxJS riêng bằng TestScheduler.

### 17.3. Tại sao `toSignal` chưa chắc là lazy đối với source Observable?

~~~ts
const source$ = new Observable<number>(subscriber => {
  console.log('subscribed');
  subscriber.next(42);
});

// Khi chạy trong injection context:
const latest = toSignal(source$, { initialValue: 0 });
~~~

`toSignal` subscribe source Observable khi được tạo, **không đợi** một `computed` khác đọc `latest()`. Vì vậy:

~~~text
Không đọc latest() trong computed hiện hành
!=
Không có subscription tới source$.
~~~

Nếu không muốn bắt đầu HTTP khi một nhánh UI inactive, thiết kế **request intent/cancellation ở lớp RxJS hoặc owner service**; đừng kỳ vọng dynamic dependency pruning của computed tự ngăn HTTP.

### 17.4. Một source có error khác với union error value

Nếu Observable gọi `subscriber.error(...)` rồi kết thúc, điều đó **khác** việc source phát `{kind:'error',message:'...' }` dưới dạng next value. `toSignal` có thể lưu lỗi và ném khi đọc Signal, tùy interop contract; nếu UI muốn một nhánh error ổn định và tiếp tục nghe trigger mới, hãy chuyển lỗi recoverable thành typed state **trong đúng inner request pipeline** trước khi tới `toSignal`.

Ví dụ mô tả cấu trúc:

~~~ts
const vm$ = requestIds$.pipe(
  switchMap(id =>
    api.getById(id).pipe(
      map((item): RemoteQuoteState => ({
        kind: 'ready',
        amountVnd: item.amountVnd
      })),
      catchError(() => of<RemoteQuoteState>({
        kind: 'error',
        message: 'Tải dữ liệu thất bại.'
      })),
      startWith({
        kind: 'loading'
      } as RemoteQuoteState)
    )
  )
);
~~~

Đây là một **pipeline fragment** sử dụng `switchMap/map/catchError/of/startWith` từ RxJS và một giả định `api.getById()`. `switchMap` chịu trách nhiệm hủy GET cũ, `computed` chỉ map state đã được phát. Đừng đặt một `subscribe()` mới bên trong callback computed.

### 17.5. Test ranh giới kết nối với API

Ở đây có ba trách nhiệm cần test riêng:

| Layer | Test | Bằng chứng |
| --- | --- | --- |
| RxJS orchestration | TestScheduler/HTTP testing | Old request bị cancel, inner errors được xử lý |
| `toSignal` adapter | TestBed + controllable Subject | Emission trở thành Signal value |
| `computed` projection | Unit read hoặc service test | Nhánh ready/error/idle cho label đúng |

Không dùng một test “label=HTTP 503” để tuyên bố HTTP cancellation đã đúng; test ấy chỉ chứng minh một error **value** được render.

## 18. `effect()` và `computed()` khác loại test

### 18.1. Computed là giá trị dẫn xuất đồng bộ

~~~ts
const width = signal(10);
const area = computed(() => width() * width());

width.set(11);
expect(area()).toBe(121);
~~~

Test `computed` đọc giá trị trực tiếp; callback được tính khi cần, không phụ thuộc vòng effect scheduling.

### 18.2. Effect dành cho side effects, không phải mirror derived state

~~~ts
// Anti-pattern: dùng effect để giữ một copy có thể ghi của total.
const totalWritable = signal(0);
effect(() => {
  totalWritable.set(
    subtotal() - discount() + shipping()
  );
});
~~~

Lỗi thiết kế ở đây không phải test framework chậm. `totalWritable` là một owner dư của dữ liệu dẫn xuất; nó có thể đi lệch giữa thời điểm inputs thay đổi và effect được scheduler chạy. Nếu giá trị chỉ phụ thuộc Signals đồng bộ, dùng `computed`.

### 18.3. Test effect cần một scheduler/lifecycle boundary

Trong Angular, effects được thực thi trong cơ chế scheduling/change detection phù hợp với effect type. Tránh viết:

~~~ts
source.set(2);
expect(spy).toHaveBeenCalledWith(2); // Có thể quá sớm.
~~~

Ngay sau `source.set`, một effect chưa chắc đã chạy đến lần mới. Trong TestBed/component fixture, tạo injection context hợp lệ, rồi dùng synchronization API phù hợp Angular version/runner (ví dụ `fixture.detectChanges()`, `await fixture.whenStable()`) trước assertion. Không sửa test bằng sleep tùy ý.

Ngược lại, nếu nhiệm vụ là kiểm **computed nhiều nhánh**, đừng bọc nó trong một effect rồi chờ scheduler chỉ để lấy giá trị; đọc `computed()` trực tiếp đơn giản và ít flaky hơn.

### 18.4. Side effect trong computed phá tính thuần

~~~ts
// Anti-pattern:
const quote = computed(() => {
  if (isMember()) {
    analytics.record('member-read'); // Side effect.
  }
  return amount() * (isMember() ? 0.9 : 1);
});
~~~

Vì computed lazy/memoized, số lần `analytics.record` phụ thuộc số lần derivation cần tính lại; analytics có thể không phát cho mọi user event. Hãy xử lý analytics tại **event/command boundary** phù hợp, không dựa vào số lần computed được evaluate.

### 18.5. Một computed không được tự subscribe HTTP

~~~ts
// Anti-pattern: callback tạo work bất đồng bộ rồi return dữ liệu cũ.
const currentProduct = computed(() => {
  api.getById(selectedId()).subscribe(product => {
    productCache.set(product);
  });
  return productCache();
});
~~~

Mỗi lần computed chạy có thể tạo subscription độc lập, lỗi và cleanup bị tách rời. Test về branch tracking không thể cứu thiết kế này. Hãy tách **intent→RxJS stream→Signal state→pure computed**:

~~~text
selectedId Signal / route intent
  → RxJS switchMap GET và catchError
  → toSignal typed request state
  → computed projection
  → Angular template
~~~

### 18.6. Điểm nguy hiểm của update Signal trong computed

Một computed callback nên là phép tính thuần; viết vào Signals khác từ callback có thể bị Angular chặn hoặc tạo feedback loops khó kiểm soát. Test “nó có chạy một lần không?” không giải quyết vấn đề thiết kế. Chuyển state mutations sang event handlers, reducer/command service hoặc effect có scope/cleanup đúng khi đó thực sự là side effect.

## 19. Kiểm tra không đọc nhánh inactive bằng pure function spies

Counter trong callback computed là công cụ minh họa. Nếu cần kiểm một **tác vụ đắt do code của ta sở hữu** không bị gọi khi nhánh không sử dụng, spy vào pure helper function còn nêu rõ hợp đồng hơn:

~~~ts
function expensiveEstimate(feeVnd: number): number {
  return feeVnd * 2;
}
~~~

### 19.1. Test helper chỉ chạy khi advanced mode active

~~~ts
it('không chạy expensive estimator khi advanced=false', () => {
  const advanced = signal(false);
  const base = signal(100);
  const advancedFee = signal(70);
  const estimate = jasmine.createSpy('estimate')
    .and.callFake((value: number) => value * 2);

  const total = computed(() => {
    if (!advanced()) return base();
    return base() + estimate(advancedFee());
  });

  expect(total()).toBe(100);
  expect(estimate).not.toHaveBeenCalled();

  advancedFee.set(90);
  expect(total()).toBe(100);
  expect(estimate).not.toHaveBeenCalled();

  advanced.set(true);
  expect(total()).toBe(280);
  expect(estimate).toHaveBeenCalledOnceWith(90);

  advancedFee.set(100);
  expect(total()).toBe(300);
  expect(estimate).toHaveBeenCalledTimes(2);
});
~~~

Tại nhánh false, không đọc `advancedFee` và không gọi helper. Khi true, helper chạy với giá trị mới nhất. Test này không phụ thuộc vào private API của Signals; nó kiểm công việc thực của ứng dụng có bị gọi thừa không.

### 19.2. Cẩn trọng với spy chỉ thấy function calls

Nếu computed không được **đọc lại** sau input update, helper không được gọi ngay dù nhánh active. Vì thế test phải có một consumer `total()` tại thời điểm muốn quan sát. Nếu không, kết luận “Angular không tracking advancedFee” là sai: computed đang lazy.

### 19.3. Khi nào không nên kiểm count chính xác?

Nếu tác vụ rất nhẹ (ví dụ cộng hai số), số lần computation chạy có thể không phải một phần business contract. Count assertions gây coupling với optimization của Angular và dễ vỡ qua version change. Nên tập trung **giá trị, nhánh, khả năng phục hồi, identity và reference semantics**; chỉ kiểm count nếu:

- Có performance requirement được đo.
- Helper thực sự là phép tính đắt/không được gọi khi nhánh ẩn.
- Test mô tả rõ lifecycle/read boundary.
- Có thể tránh spy private Angular implementation.

### 19.4. Đo performance đúng cấp

Một test kiểm helper chỉ gọi một lần không chứng minh UX p95 cải thiện. Với danh sách hàng nghìn items, có thể cần benchmark/Profiler, memoization và kiểm số lần sort thực tế. Bài unit này xác nhận **hành vi dependency pruning**, không thay performance testing của cả feature.

## 20. Tình huống nhiều nhánh hơn: quyền truy cập, selection và loading

Một màn hình chi tiết work item có thứ tự ưu tiên:

1. Không có quyền xem → chỉ trả “Không có quyền”.
2. Có quyền nhưng chưa chọn item → “Chưa chọn”.
3. Đã chọn và đang loading → “Đang tải ID”.
4. Đã chọn, không loading → lấy title từ entity cache; thiếu thì “Không tìm thấy”.

Mỗi guard nên được đặt **trước** khi đọc Signals của các nhánh sau.

### 20.1. Implementation

~~~ts
import { computed, signal } from '@angular/core';

type WorkItemBrief = {
  id: string;
  title: string;
};

export class DetailTitleModel {
  readonly canView = signal(false);
  readonly selectedId = signal<string | null>(null);
  readonly loading = signal(false);
  readonly entities =
    signal<Readonly<Record<string, WorkItemBrief>>>({});

  readonly title = computed(() => {
    if (!this.canView()) return 'Không có quyền';

    const id = this.selectedId();
    if (id === null) return 'Chưa chọn';

    if (this.loading()) return 'Đang tải ' + id;

    return this.entities()[id]?.title ?? 'Không tìm thấy';
  });
}
~~~

### 20.2. Bảng dependencies theo nhánh

| Điều kiện | Result | Active signal reads |
| --- | --- | --- |
| canView=false | “Không có quyền” | canView |
| canView=true, selectedId=null | “Chưa chọn” | canView, selectedId |
| canView=true, ID=P42, loading=true | “Đang tải P42” | canView, selectedId, loading |
| canView=true, ID=P42, loading=false | Title hoặc missing | canView, selectedId, loading, entities |

Lưu ý: `entities` là một Signal chứa record. Khi ở nhánh thứ tư, computed theo dõi **cả record Signal**, không chỉ entity P42. Đó là điểm cần đánh giá về performance nếu mỗi tick push tạo một record mới.

### 20.3. Full transition test có đủ nhánh

~~~ts
it('tracing quyền -> selection -> loading -> ready -> revoke', () => {
  const model = new DetailTitleModel();
  model.entities.set({
    P42: { id: 'P42', title: 'Kiểm thử Signals' }
  });

  expect(model.title()).toBe('Không có quyền');

  model.canView.set(true);
  expect(model.title()).toBe('Chưa chọn');

  model.selectedId.set('P42');
  model.loading.set(true);
  expect(model.title()).toBe('Đang tải P42');

  model.loading.set(false);
  expect(model.title()).toBe('Kiểm thử Signals');

  model.canView.set(false);
  expect(model.title()).toBe('Không có quyền');
  model.entities.set({
    P42: { id: 'P42', title: 'Nội dung mới' }
  });
  expect(model.title()).toBe('Không có quyền');
});
~~~

Test về **hiển thị** khi revoke không chứng minh cache đã được purge hoặc backend đã thực thi authorization. Khi auth scope đổi thật, feature owner còn phải xóa dữ liệu nhạy cảm và ngăn kết quả cũ từ HTTP/WebSocket ghi lại Store; cần unit reducer/integration/security tests riêng.

### 20.4. Counter xác minh không theo dõi entity cache khi bị chặn

~~~ts
it('revoke gỡ entities khỏi dependency hiện hành', () => {
  const canView = signal(true);
  const entities = signal({ P42: 'A' });
  let evaluations = 0;

  const title = computed(() => {
    evaluations++;
    return canView() ? entities().P42 : 'Ẩn';
  });

  expect(title()).toBe('A');
  expect(evaluations).toBe(1);

  canView.set(false);
  expect(title()).toBe('Ẩn');
  expect(evaluations).toBe(2);

  entities.set({ P42: 'B' });
  expect(title()).toBe('Ẩn');
  expect(evaluations).toBe(2);

  canView.set(true);
  expect(title()).toBe('B');
  expect(evaluations).toBe(3);
});
~~~

Khi user được cấp quyền lại, computed đọc giá trị cache hiện hành. Nhưng trong **hệ thống bảo mật thực**, cache có thể phải được revalidate sau khi quyền thay đổi; không hiển thị nội dung từ quyền cũ chỉ vì Signal đang chứa nó.

### 20.5. Tại sao test cần kiểm cả “đổi lúc ẩn”?

Nếu chỉ test chuyển `canView=true → false`, ta biết title đã ẩn nhưng chưa biết Signal entities cũ đã bị gỡ dependency hay chưa. Một test đủ ý nghĩa phải:

1. Đọc computed ở nhánh ready.
2. Chuyển sang nhánh forbidden và **đọc** để kích hoạt re-evaluation.
3. Đổi entities trong lúc forbidden.
4. Đọc lại, kiểm callback không chạy.
5. Cho phép xem lại và kiểm giá trị cập nhật được đọc.

Chỉ `canView.set(false)` mà **không đọc computed** trước khi đổi entities sẽ không kiểm được “dependency sau khi rút khỏi nhánh”; computed lazy có thể chưa re-evaluate, nên test phải tạo đúng read boundary.

## 21. Test strategy có thể giải thích cho code review

### 21.1. Từ sơ đồ phụ thuộc sang test cases

Một chiến lược có thể lặp lại cho mỗi computed nhiều nhánh:

1. **Liệt kê conditions** theo đúng thứ tự được kiểm trong callback.
2. **Đánh dấu Signals được đọc** trên mỗi đường đi.
3. **Liệt kê output expected** trên mỗi đường đi.
4. Viết **case khởi đầu** cho từng branch.
5. Viết **transition cases** có chuyển nhánh trước/sau.
6. Đổi **inactive input** trong lúc không được theo dõi, đọc lại và kiểm tính toán không bị gọi thừa nếu đây là requirement.
7. Đổi **active input** rồi đọc lại, kiểm output mới.
8. Kiểm các consumers downstream hoặc UI ở một số trạng thái đại diện.

Tài liệu test plan có thể theo mẫu:

~~~text
Computed: shippingVnd
Guard 1: fulfillment === pickup
  Reads: fulfillment
  Expected: 0

Guard 2: delivery, zone === remote
  Reads: fulfillment, zone, remoteFeeVnd
  Expected: remoteFeeVnd

Guard 3: delivery, zone === urban
  Reads: fulfillment, zone, urbanFeeVnd
  Expected: urbanFeeVnd

Critical transitions:
  pickup -> remote -> urban -> pickup
  update urban fee while remote (inactive)
  update remote fee while urban (inactive)
  update zone/fees while pickup (inactive)

Downstream:
  totalVnd includes correct shipping result
  OnPush template displays total after changes
~~~

### 21.2. Unit test và component test có claim khác nhau

| Test | Chứng minh | Không chứng minh |
| --- | --- | --- |
| `expect(q.shippingVnd()).toBe(...)` | Business output một state | Bỏ dependency inactive |
| Counter trong computed test | Behavior re-evaluation theo reads | Toàn app performance |
| Scenario table | Nhiều combinations đầu vào/đầu ra | Transition trong một instance |
| Transition test | Graph thay nhánh A→B→A | DOM binding OnPush |
| TestBed component | Template nhận giá trị và render đúng | Inner HTTP cancellation |
| TestBed `setInput` | InputSignal binding cập nhật computed | Backend data contract |
| `toSignal` + Subject | Observable values chuyển thành Signal | HTTP request lifetime nếu không test |
| RxJS TestScheduler | Cancellation/timing của source stream | DOM và actual network |
| Effect/integration test | Side effect/lifecycle/wiring | Pure branch result nếu không assert |

Một suite “đầy đủ” không nhất thiết chạy mọi cấp cho mọi computed. Dùng mức test **nhỏ nhất nhưng thực sự thực thi trách nhiệm cần chứng minh**.

### 21.3. Đặt tên test theo transition

Tên yếu:

~~~text
should work
computed returns expected value
updates correctly
~~~

Tên rõ:

~~~text
pickup ignores remoteFee updates
switching remote -> urban removes remoteFee dependency
coupon has priority over member and restores member on coupon removal
empty subtotal drops coupon dependency until items return
signal input setInput changes the active branch in OnPush DOM
~~~

Tên càng nêu rõ tình huống và điều kiện quan sát, reviewer càng dễ nhận ra một nhánh chưa được kiểm.

### 21.4. Kiểm cô lập và tính tái lập

Không tái sử dụng một model toàn cục qua nhiều tests. Không dùng random/race không seed để “thỉnh thoảng” bắt lỗi. Nếu dùng fake timer/TestScheduler, restore state sau test. Khi có DI/TestBed, cấu hình providers trong từng suite phù hợp. Các computed thuần nên được kiểm **hoàn toàn đồng bộ và deterministic**.

### 21.5. Những test nhạy framework version

Một số Angular versions thay đổi cơ chế scheduling của effects và fixture stabilization, nhưng **giá trị computed theo dependencies** vẫn có nghĩa khi trực tiếp đọc. Hãy phân loại:

- Contract ổn định: `computed` lazy/memoized, tracking theo reads, update value từ active inputs.
- Framework integration: Angular fixture/OnPush/zoneless scheduling và input binding.
- Implementation details: private reactive graph, internal dirty flags, số lần scheduling không có public guarantee.

Đừng dùng private symbol của Angular để “xem deps” trong tests. Hãy kiểm behavior thông qua signals, callbacks do mình viết và DOM public APIs.

### 21.6. Vì sao không cần thời gian thực cho bài toán này?

Nếu một test computed thuần dùng:

~~~ts
await new Promise(resolve => setTimeout(resolve, 100));
expect(model.totalVnd()).toBe(...);
~~~

thời gian chờ không tạo thêm correctness. `computed()` trả giá trị đồng bộ khi đọc; timer chỉ làm suite chậm và flaky. Khi nguồn là HTTP/debounce, mock nguồn đó ở layer riêng hoặc dùng TestScheduler/HttpTestingController.

## 22. Anti-patterns trong computed nhiều nhánh

| Anti-pattern | Tác hại | Kiểm thử hoặc cách sửa |
| --- | --- | --- |
| Đọc `remoteFee()` trước guard pickup | Inactive fee vẫn là dependency | Đưa read vào nhánh delivery remote; counter test |
| Đọc `isMember()` trước kiểm coupon | Member update tính lại discount dù coupon active | Đọc theo đúng priority |
| Luôn gọi `couponPercent()` dù couponCode null | Read dư, khó suy dataflow | Chỉ gọi trong coupon branch |
| Chỉ assert một giá trị tại initial state | Không phát hiện bug khi switch A→B→A | Transition test cùng instance |
| Chỉ test output, tuyên bố đã kiểm pruning | Output bằng nhau không chứng minh callback không chạy | Counter/test helper khi performance contract |
| Chỉ test recomputation count, không assert value | Có thể đếm đúng nhưng công thức sai | Assert số tiền/label theo decision table |
| Xem tất cả Signals trong source là dependencies | Hiểu sai dynamic tracking | Liệt kê reads theo từng path |
| Không đọc computed sau khi chuyển branch | Chưa chắc dependency graph đã được cập nhật | Tạo explicit read boundary |
| Expect computed chạy đồng bộ trong chính `set()` | Không hiểu lazy memoization | Đọc `computed()` trước khi assert count |
| Expect downstream chạy lại dù intermediate output bằng | Equality có thể giữ downstream cache | Test output/contract, không phụ thuộc internals |
| Mutate `signalArray()[i].field` | Reference không đổi, thiếu notification | Immutable `update` với new reference |
| Sort `items().sort(...)` bên trong computed | Mutate source owner, sinh hidden side effect | Sort trên copy |
| Dùng `untracked` cho remoteFee thật | Active branch không nhận fee update | Tracking bình thường cho business input |
| Dùng equality chỉ so amount, bỏ branch kind | Có thể giữ ViewModel mode lỗi thời | Comparator xét đủ output contract |
| Dùng `||` thay `??` mà không xét empty string | Nhánh fallback có thể khác business rule | Tests null/undefined/empty/0 |
| Đọc cả record trước guard selected=null | Recompute dư khi chưa chọn item | Đưa `entities()` sau guard |
| Nghĩ track từng property trong object | Record Signal vẫn dependency toàn bộ object | Per-key projection/selector nếu cần |
| Dùng computed để gọi HTTP/subscribe | Work async không có owner/cancellation rõ | RxJS pipeline rồi toSignal |
| Dùng effect mirror computed vào writable Signal | Tạo state duplicate và scheduling race | Computed thuần |
| Đặt analytics vào computed | Số lần chạy không bằng số user events | Ghi tại event/command boundary |
| `InputSignal as WritableSignal` để set trong test | Test bypass Angular input contract | `fixture.componentRef.setInput` |
| Đọc `input.required()` trước khi set | Required input error, không phải branch bug | setInput trước read/detectChanges |
| Dùng `TestBed` cho mọi computed thuần | Suite nặng, khó chẩn đoán | Unit test bằng new + direct read |
| Dùng `setTimeout` chờ computed | Chậm, flaky, không có ích | Direct synchronous read |
| Cho rằng branch inactive làm `toSignal` unsubscribe source | Nhầm reactive graph với RxJS subscription | Test source lifecycle riêng |
| Test remote error union rồi nhận là đã test HTTP cancel | Hai boundary khác nhau | TestScheduler/HttpTestingController |
| Một model singleton cho mọi tests | State rò giữa cases | Per-test fresh instance |
| Copy expected từ chính hàm đang test | Tautology, không phát hiện công thức sai | Independent expected values |
| Trộn input validation với branch computation | Khó định ranh trách nhiệm | Validate ở boundary, computed derived |
| Dựa vào private Angular dirty flags/graph | Coupling implementation | Public signals + counters/DOM |

### 22.1. Một lỗi phổ biến khi đổi thứ tự guard

~~~ts
// Thay vì guard subtotal trước:
const discount = computed(() => {
  const code = couponCode(); // Read dư khi subtotal=0.
  if (subtotal() === 0) return 0;
  if (code) return subtotal() * couponPercent();
  // ...
});
~~~

Kết quả khi giỏ rỗng vẫn bằng 0 nên tests thông thường vẫn xanh; nhưng dependency `couponCode` vẫn được theo dõi. Phải có test như mục 7.2 hoặc code review read path.

### 22.2. Lỗi giữa two branches có cùng giá trị

Giả sử remoteFee và urbanFee cùng bằng 20.000. Test chuyển zone urban → remote rồi assert shipping=20.000 **không** biết computed có chọn đúng branch không. Hãy đặt các fee **khác nhau** trong test branch selection hoặc dùng counter/helper spies có owner rõ.

~~~ts
it('không dùng trùng fixture value cho hai branches', () => {
  const q = quoteWithAmount();
  q.fulfillment.set('delivery');
  q.urbanFeeVnd.set(21_000);
  q.remoteFeeVnd.set(73_000);

  q.zone.set('urban');
  expect(q.shippingVnd()).toBe(21_000);

  q.zone.set('remote');
  expect(q.shippingVnd()).toBe(73_000);
});
~~~

### 22.3. Lỗi “trạng thái đổi nhưng computed không chạy”

Khi một test thất bại, chẩn đoán theo thứ tự:

1. Đã gọi `set/update` hay chỉ mutate reference?
2. Computed đã được **đọc** sau khi input đổi chưa?
3. Input ấy có thật sự là dependency của **nhánh hiện hành** không?
4. Dùng `untracked` hoặc equality comparator loại bỏ thông báo không?
5. Giá trị mới có khác output cũ hay bị rounding/equality giữ nguyên?
6. Nếu chỉ DOM sai: Angular fixture đã render/stabilize chưa?
7. Nếu nguồn là Observable: upstream subscription và emissions có đúng không?

Không thêm `detectChanges()` hoặc một delay vào tất cả tests trước khi trả lời các câu trên; nhiều lỗi nằm ở object mutation/branch logic, không phải scheduler.

### 22.4. Mức độ nghiêm trọng của lỗi tùy contract

Không đọc một Signal không liên quan khi nhánh inactive chủ yếu là **tính đúng của dependency graph** và performance. Nhưng nếu computed dùng một dữ liệu **nhạy cảm**, việc không đọc nó khi bị chặn không phải biện pháp security đủ; dữ liệu vẫn có thể nằm trong cache và API server còn phải enforce authorization. Tests cần nêu giới hạn này để tránh false confidence.

## 23. Ba tình huống code review áp dụng

### 23.1. Case A — Dashboard có filter cơ bản và advanced

Một bảng dữ liệu cho phép chuyển:

~~~text
mode=basic:
  filter theo status, bỏ qua advancedSearchText

mode=advanced:
  filter theo status + advancedSearchText + dateRange
~~~

Implementation:

~~~ts
const basicStatus = signal<'all' | 'open'>('all');
const advanced = signal(false);
const advancedText = signal('');
const range = signal<{ from: number; to: number } | null>(null);
const items = signal<readonly {
  id: string;
  status: 'open' | 'done';
  title: string;
  updatedAt: number;
}[]>([]);

const visible = computed(() => {
  let result = items().filter(item =>
    basicStatus() === 'all' || item.status === 'open'
  );

  if (!advanced()) return result;

  const text = advancedText().toLocaleLowerCase();
  result = result.filter(item =>
    item.title.toLocaleLowerCase().includes(text)
  );

  const dates = range();
  if (dates) {
    result = result.filter(item =>
      item.updatedAt >= dates.from &&
      item.updatedAt <= dates.to
    );
  }
  return result;
});
~~~

**Test plan:** basic ignores `advancedText/range`; advanced tracks cả hai; về basic bỏ dependencies; `range=null` bỏ date comparison; với date range còn 1 item, test boundary inclusive at from/to. Đồng thời kiểm không mutate `items()` và không lẫn cached results từ mode cũ.

**Điểm cải thiện có thể cần:** đọc `basicStatus()` trong callback filter cho từng item. Angular computed vẫn tracking một Signal, nhưng gọi nhiều lần không cần thiết; có thể đặt `const status=basicStatus()` trước filter để code dễ suy luận. Tuy nhiên nếu `items()` rỗng, bản hiện tại **không đọc** basicStatus ở all-filter callback (vì không chạy callback), khiến tập dependency thay đổi tùy độ dài mảng. Nếu business muốn filter mode luôn được coi là input, đọc status ngoài vòng filter. Đây là một ví dụ nhánh **phụ thuộc do iteration** không chỉ do `if`.

### 23.2. Case B — Modal bị ẩn nhưng source vẫn cập nhật

Modal hidden:

~~~ts
const isOpen = signal(false);
const selected = signal<string | null>(null);
const entityMap = signal<Record<string, string>>({});

const modalTitle = computed(() => {
  if (!isOpen()) return '';
  const id = selected();
  return id === null ? '' : (entityMap()[id] ?? '');
});
~~~

Khi `isOpen=false`, updates `selected/entityMap` không phải dependencies hiện hành. Khi bật `isOpen=true`, computed đọc **state mới nhất**, không một snapshot cũ được chụp lúc modal đóng.

Điều này **không** chứng minh WebSocket/poll subscription dừng lúc đóng modal. Nếu backend stream chỉ cần cho modal, owner/lifecycle phải được quyết định ở RxJS/service, không chỉ nhờ computed branch.

### 23.3. Case C — Readiness từ nhiều nguồn

~~~ts
const authenticated = signal(false);
const permissionsReady = signal(false);
const dataReady = signal(false);

const canRender = computed(() =>
  authenticated() &&
  permissionsReady() &&
  dataReady()
);
~~~

Do short-circuit, khi authenticated=false computed không theo dõi `permissionsReady/dataReady`; khi authenticated=true nhưng permissionsReady=false, nó chưa theo dõi `dataReady`. Test nên có các chuyển:

~~~text
false, false, false -> false
true,  false, true  -> false
true,  true,  true  -> true
false, true,  true  -> false
true,  true,  true  -> true
~~~

Nhưng **không** dùng một Signal boolean `authenticated` trên client làm bằng chứng authorization thật. Backend và state scope vẫn phải được bảo vệ riêng. Test computed chỉ đảm bảo **derived UI readiness contract**.

## 24. Bài tập thực hành

Các bài A–J **độc lập** trừ khi mỗi bài ghi rõ một chuỗi chuyển trạng thái trong cùng instance. Không mang dữ kiện cuối bài này sang bài khác. Dùng Jasmine-style assertions; nếu dự án chạy Jest/Vitest thì đổi matcher tương đương. **Chỉ dựa vào semantics công khai của Signals**, không inspect private reactive graph.

### 24.1. Bài A — Dynamic dependency với true/false

Cho:

~~~ts
const primaryMode = signal(true);
const primaryValue = signal(10);
const fallbackValue = signal(30);
let evaluations = 0;

const output = computed(() => {
  evaluations++;
  return primaryMode()
    ? primaryValue()
    : fallbackValue();
});
~~~

Thực hiện theo thứ tự:

~~~text
1. output() được đọc lần đầu.
2. fallbackValue.set(40); output() được đọc.
3. primaryMode.set(false); output() được đọc.
4. primaryValue.set(20); output() được đọc.
5. fallbackValue.set(50); output() được đọc.
6. primaryMode.set(true); output() được đọc.
~~~

**Yêu cầu:** điền output và evaluations ở cả sáu bước; tại mỗi bước, cho biết tín hiệu nào là dependency hiện hành. Giải thích vì sao primaryValue=20 được sử dụng khi quay lại primary mode.

### 24.2. Bài B — Phí giao và total xuyên nhiều nhánh

Với một `CheckoutQuoteModel` mới, lines chỉ có một item quantity=1, unitPriceVnd=120.000, không coupon, không member. Các bước:

~~~text
T0: pickup, remote fee=70.000, urban fee=20.000.
T1: delivery urban.
T2: urban fee đổi thành 25.000.
T3: delivery remote.
T4: urban fee đổi thành 40.000 trong khi vẫn remote.
T5: pickup; remote fee đổi thành 90.000.
T6: delivery remote lần nữa.
~~~

**Yêu cầu:** tính `shippingVnd` và `totalVnd` tại T0–T6; giải thích ở T4 và T5 việc đổi fee có phải active dependency hay không. Viết ít nhất hai assertions sau mỗi lần chuyển mode.

### 24.3. Bài C — Coupon ưu tiên, membership lấy giá trị mới nhất

Với subtotal 200.000, couponPercent=15%, memberPercent=10%, ban đầu không coupon và không phải member:

~~~text
S0: ban đầu.
S1: isMember=true.
S2: couponCode='SAVE15'.
S3: memberPercent=25% khi coupon vẫn active.
S4: couponCode=null.
S5: isMember=false.
~~~

**Yêu cầu:** tính `discountVnd` và `totalVnd` ở tất cả S0–S5, giả sử pickup; xác định `isMember` và `memberPercent` có phải dependencies khi coupon active không. Vì sao test chỉ khẳng định S2 có discount 30.000 chưa đủ?

### 24.4. Bài D — Giỏ rỗng và short-circuit

Cho:

~~~ts
const subtotal = signal(0);
const couponCode = signal<string | null>('SAVE30');
const couponRate = signal(0.30);
let executions = 0;

const discount = computed(() => {
  executions++;
  const amount = subtotal();
  if (amount === 0) return 0;
  return couponCode()
    ? Math.round(amount * couponRate())
    : 0;
});
~~~

Thực hiện:

~~~text
D0: đọc discount().
D1: couponRate=0.50; đọc discount().
D2: couponCode=null; đọc discount().
D3: subtotal=100.000; đọc discount().
D4: couponCode='SAVE50'; đọc discount().
~~~

**Yêu cầu:** tính discount và executions tại mỗi bước. Trong D1/D2, code và rate có phải dependencies không? Tại D4, vì sao kết quả dùng rate 50% dù rate đã thay khi subtotal=0?

### 24.5. Bài E — Lazy, memoization và giá trị bằng nhau

Cho:

~~~ts
const value = signal(2);
let runs = 0;
const parity = computed(() => {
  runs++;
  return value() % 2;
});
~~~

Trình tự:

~~~text
E0: chưa đọc parity.
E1: đọc parity() hai lần.
E2: value.set(4), chưa đọc parity.
E3: đọc parity().
E4: value.set(5), đọc parity().
E5: value.set(5), đọc parity().
~~~

**Yêu cầu:** dự đoán `runs` và `parity` ở E0–E5. Vì sao một giá trị output bằng nhau ở E1 và E3 không chứng minh dependency bị mất?

### 24.6. Bài F — Mutable object gây stale result

Code:

~~~ts
const lines = signal([
  { id: 'L1', quantity: 1, unitPriceVnd: 80_000 }
]);
const total = computed(() =>
  lines().reduce(
    (sum, l) => sum + l.quantity * l.unitPriceVnd,
    0
  )
);

expect(total()).toBe(80_000);
lines()[0].unitPriceVnd = 120_000;
~~~

**Yêu cầu:** có chắc `total()` sau mutation trả 120.000 không? Viết cách cập nhật đảm bảo reactive notification; thêm test bảo vệ source array khỏi bị mutating sort trong computed.

### 24.7. Bài G — `untracked` được dùng sai

~~~ts
const mode = signal<'pickup' | 'delivery'>('delivery');
const deliveryFee = signal(20_000);

const shipping = computed(() =>
  mode() === 'pickup'
    ? 0
    : untracked(deliveryFee)
);
~~~

**Yêu cầu:** với mode=delivery và đã đọc shipping=20.000, sau `deliveryFee.set(30_000)` thì đọc `shipping()` trả gì và vì sao? Sửa computed; viết một test chứng minh fee được theo dõi khi delivery nhưng không được theo dõi khi pickup.

### 24.8. Bài H — InputSignal và OnPush component test

Sử dụng `PriceBadgeComponent` ở mục 15. Bắt đầu:

~~~text
baseVnd=120.000
saleEnabled=false
salePercent=0.10
~~~

Thực hiện:

~~~text
H0: render.
H1: salePercent đổi thành 0.25 khi saleEnabled=false.
H2: saleEnabled=true.
H3: baseVnd=200.000 khi saleEnabled=true.
H4: saleEnabled=false.
~~~

**Yêu cầu:** tính displayVnd tại H0–H4. Trong test, phải dùng API nào để đổi `InputSignal`? Cần gọi `detectChanges`/stabilization ở ranh giới nào? Vì sao gọi `fixture.componentInstance.baseVnd.set(200_000)` sai?

### 24.9. Bài I — `toSignal` không tự hủy nguồn khi computed bỏ nhánh

Trong injection context, một service có:

~~~ts
const notifications$ = new Observable<number>(subscriber => {
  subscribeCount++;
  const intervalId = setInterval(() => subscriber.next(1), 1000);
  return () => {
    unsubscribeCount++;
    clearInterval(intervalId);
  };
});
const live = toSignal(notifications$, { initialValue: 0 });
const show = signal(false);
const label = computed(() => show() ? live() : -1);
~~~

**Yêu cầu:** chỉ đọc `label()` khi show=false thì `notifications$` đã được subscribe chưa? `show.set(false)` có tự unsubscribe nguồn không? Test nào nên kiểm lifecycle subscription, test nào nên kiểm computed branch? Có nên dùng real `setInterval` trong unit test để chứng minh dependency graph không?

### 24.10. Bài J — Lập kế hoạch test cho feature nhiều nhánh

Một admin dashboard có:

~~~text
canView=false -> "Forbidden"
canView=true, selectedId=null -> "Choose item"
canView=true, selectedId='P42', loading=true -> "Loading P42"
canView=true, selectedId='P42', loading=false ->
  records()['P42']?.title ?? "Missing"
~~~

Ngoài ra, một `toSignal(api.list$)` nhận dữ liệu theo tenant; product yêu cầu logout T1 rồi login T2 không được lộ cache T1. Team hiện chỉ có test `canView=true, P42 ready`.

**Yêu cầu:**

1. Liệt kê ít nhất năm branch/transition tests còn thiếu cho `computed title`.
2. Nêu cách kiểm record Signal không bị tracking khi canView=false.
3. Phân biệt test computed với test cancellation/scope/authorization.
4. Cho biết test nào cần `TestBed` và test nào dùng `new DetailTitleModel()`.
5. Giải thích vì sao DOM hiện Forbidden sau logout **chưa đủ** chứng minh dữ liệu T1 đã được xóa khỏi cache hoặc backend đã từ chối truy cập.

## 25. Lời giải và tự đối chiếu

### 25.1. Đáp án bài A — Re-evaluation theo nhánh hiện hành

| Bước | Thao tác | output | evaluations | Tracked dependencies |
| --- | --- | ---: | ---: | --- |
| 1 | Đọc lần đầu, primaryMode=true | 10 | 1 | primaryMode, primaryValue |
| 2 | fallback=40, đọc | 10 | 1 | primaryMode, primaryValue |
| 3 | primaryMode=false, đọc | 40 | 2 | primaryMode, fallbackValue |
| 4 | primaryValue=20, đọc | 40 | 2 | primaryMode, fallbackValue |
| 5 | fallbackValue=50, đọc | 50 | 3 | primaryMode, fallbackValue |
| 6 | primaryMode=true, đọc | 20 | 4 | primaryMode, primaryValue |

Ở bước 2, `fallbackValue` chưa được đọc nên đổi nó không làm computation dirty. Ở bước 3, lần tính mới đọc fallbackValue=40 và **bỏ primaryValue** khỏi dependencies. Ở bước 6, primaryValue đã được cập nhật 20 từ bước 4, nên computation đọc **giá trị hiện hành 20** chứ không dùng snapshot 10.

Assertions có thể viết:

~~~ts
expect(output()).toBe(10);
expect(evaluations).toBe(1);

fallbackValue.set(40);
expect(output()).toBe(10);
expect(evaluations).toBe(1);

primaryMode.set(false);
expect(output()).toBe(40);
expect(evaluations).toBe(2);

primaryValue.set(20);
expect(output()).toBe(40);
expect(evaluations).toBe(2);

fallbackValue.set(50);
expect(output()).toBe(50);
expect(evaluations).toBe(3);

primaryMode.set(true);
expect(output()).toBe(20);
expect(evaluations).toBe(4);
~~~

Nếu chỉ kiểm steps 1, 3, 6 bằng output, test chưa chứng minh inactive updates không tạo recomputation; thêm counter như trên là phù hợp vì đề bài hỏi chính semantics này.

### 25.2. Đáp án bài B — Phí giao và total

Subtotal luôn **120.000đ** và discount luôn **0đ** trong toàn bài.

| Mốc | Fulfillment/zone | Shipping | Total |
| --- | --- | ---: | ---: |
| T0 | pickup | 0 | 120.000 |
| T1 | delivery urban | 20.000 | 140.000 |
| T2 | delivery urban, urbanFee=25.000 | 25.000 | 145.000 |
| T3 | delivery remote | 70.000 | 190.000 |
| T4 | remote, urbanFee đổi 40.000 | 70.000 | 190.000 |
| T5 | pickup, remoteFee đổi 90.000 | 0 | 120.000 |
| T6 | delivery remote | 90.000 | 210.000 |

Ở T4, `urbanFeeVnd` không phải dependency của nhánh remote; đổi urbanFee không ảnh hưởng shipping hoặc total. Ở T5, khi computed đã được **đọc** sau khi chuyển pickup, `remoteFeeVnd` không còn là dependency; đổi remoteFee tiếp tục không làm shipping re-evaluate.

**Quan trọng về read boundary:** Nếu gọi `fulfillment.set('pickup')` rồi **lập tức** gọi `remoteFeeVnd.set(90_000)` trước khi đọc `shippingVnd()`, dependency graph có thể vẫn đang giữ nhánh remote từ lần tính trước cho tới khi callback được chạy lại. Result cuối vẫn 0 khi đọc, nhưng **không thể từ đó khẳng định remote fee chưa từng là dependency tại thời điểm cập nhật**. Để test pruning, đọc shipping sau khi đổi pickup rồi mới đổi remote fee.

~~~ts
const q = quoteWithAmount(120_000);
expect(q.shippingVnd()).toBe(0);
expect(q.totalVnd()).toBe(120_000);

q.fulfillment.set('delivery');
expect(q.shippingVnd()).toBe(20_000);
expect(q.totalVnd()).toBe(140_000);

q.urbanFeeVnd.set(25_000);
expect(q.shippingVnd()).toBe(25_000);
expect(q.totalVnd()).toBe(145_000);

q.zone.set('remote');
expect(q.shippingVnd()).toBe(70_000);
expect(q.totalVnd()).toBe(190_000);

q.urbanFeeVnd.set(40_000);
expect(q.shippingVnd()).toBe(70_000);
expect(q.totalVnd()).toBe(190_000);

q.fulfillment.set('pickup');
expect(q.shippingVnd()).toBe(0); // Branch graph updated.
q.remoteFeeVnd.set(90_000);
expect(q.shippingVnd()).toBe(0);
expect(q.totalVnd()).toBe(120_000);

q.fulfillment.set('delivery');
expect(q.shippingVnd()).toBe(90_000);
expect(q.totalVnd()).toBe(210_000);
~~~

### 25.3. Đáp án bài C — Coupon/member priority

Vì pickup, shipping = 0 suốt chuỗi. Subtotal = 200.000đ:

| Mốc | Coupon | Member | Member rate | Discount | Total |
| --- | --- | --- | ---: | ---: | ---: |
| S0 | null | false | 10% | 0 | 200.000 |
| S1 | null | true | 10% | 20.000 | 180.000 |
| S2 | SAVE15 | true | 10% | 30.000 | 170.000 |
| S3 | SAVE15 | true | 25% | 30.000 | 170.000 |
| S4 | null | true | 25% | 50.000 | 150.000 |
| S5 | null | false | 25% | 0 | 200.000 |

Ở S2 và S3, callback nhận diện `couponCode` truthy rồi return kết quả từ `couponPercent`. Nó **không đọc `isMember/memberPercent`**; vì thế memberRate 25% ở S3 được lưu nhưng không ảnh hưởng discount. Sau S4, nhánh member active và đọc 25% hiện hành.

Một test chỉ assert discount=30.000 ở S2 chưa đủ: implementation có thể vô tình đọc memberRate hoặc cộng discount sai ở bước sau, trong khi kết quả S2 vẫn tình cờ đúng. Dùng **transition test** và, nếu cần, counter để xác nhận inactive member updates không gây computation chạy lại.

### 25.4. Đáp án bài D — Subtotal=0 bỏ coupon dependencies

| Bước | Input nổi bật | Discount | executions | Tracked dependencies |
| --- | --- | ---: | ---: | --- |
| D0 | subtotal=0 | 0 | 1 | subtotal |
| D1 | rate=50%, subtotal=0 | 0 | 1 | subtotal |
| D2 | code=null, subtotal=0 | 0 | 1 | subtotal |
| D3 | subtotal=100.000, code=null | 0 | 2 | subtotal, couponCode |
| D4 | code=SAVE50, rate=50% | 50.000 | 3 | subtotal, couponCode, couponRate |

Tại D1/D2, `couponRate` và `couponCode` chưa được callback đọc vì điều kiện `amount===0` return trước. Chúng **không phải dependencies** của computation tại thời điểm đó, nhưng Signals vẫn giữ giá trị mới. Tới D4, code đã active và `couponRate()` trả 0.50.

### 25.5. Đáp án bài E — Lazy và equal output

| Bước | Thao tác | runs | parity value |
| --- | --- | ---: | --- |
| E0 | Chưa đọc | 0 | Chưa được tính |
| E1 | Đọc hai lần | 1 | 0 |
| E2 | set(4) chưa đọc | 1 | Lần đọc cuối vẫn 0; cache có thể bị invalidated |
| E3 | Đọc sau set(4) | 2 | 0 |
| E4 | set(5), đọc | 3 | 1 |
| E5 | set(5) cùng primitive, đọc | 3 | 1 |

`value` là dependency vì callback đã đọc `value()`. Khi 2 → 4, computed được tính lại ở E3 nhưng phép modulo vẫn bằng 0. **Cùng output** không đồng nghĩa “không có tracking”. E5 không tính lại vì giá trị signal source không đổi theo equality mặc định.

### 25.6. Đáp án bài F — Immutable update

Không chắc total trở thành 120.000 sau mutation vì Angular chưa nhận event thay đổi của Signal; computed có thể giữ cache 80.000. Sửa:

~~~ts
lines.update(previous =>
  previous.map(line =>
    line.id === 'L1'
      ? { ...line, unitPriceVnd: 120_000 }
      : line
  )
);
expect(total()).toBe(120_000);
~~~

Test bảo vệ source array:

~~~ts
it('sorting projection không mutate source', () => {
  const source = signal([
    { id: 'A', unitPriceVnd: 120 },
    { id: 'B', unitPriceVnd: 80 }
  ]);
  const sorted = computed(() =>
    [...source()].sort(
      (a, b) => a.unitPriceVnd - b.unitPriceVnd
    )
  );

  expect(sorted().map(x => x.id)).toEqual(['B', 'A']);
  expect(source().map(x => x.id)).toEqual(['A', 'B']);
});
~~~

Ở cả hai trường hợp, Signals theo dõi **thay đổi giá trị reference của source**, không theo dõi phép gán vào từng field JS object như Proxy deep-reactive framework.

### 25.7. Đáp án bài G — Untracked làm missing dependency

Với code ban đầu, lần đầu `shipping()` trả **20.000** và chỉ theo dõi `mode`, không theo dõi `deliveryFee` do bọc trong `untracked`. Sau `deliveryFee.set(30_000)`, chưa có tracked dependency nào thay đổi, nên lần đọc sau **vẫn có thể trả giá trị cache 20.000**. Nếu về pickup rồi trở lại delivery, computation lại chạy và nhìn thấy giá trị 30.000, tạo bug khó chẩn đoán.

Sửa:

~~~ts
const shipping = computed(() =>
  mode() === 'pickup' ? 0 : deliveryFee()
);
~~~

Một test bao gồm cả nhánh active và inactive:

~~~ts
it('delivery theo dõi fee, pickup không theo dõi fee', () => {
  const mode = signal<'pickup' | 'delivery'>('delivery');
  const fee = signal(20_000);
  let runs = 0;

  const shipping = computed(() => {
    runs++;
    return mode() === 'pickup' ? 0 : fee();
  });

  expect(shipping()).toBe(20_000);
  expect(runs).toBe(1);

  fee.set(30_000);
  expect(shipping()).toBe(30_000);
  expect(runs).toBe(2);

  mode.set('pickup');
  expect(shipping()).toBe(0);
  expect(runs).toBe(3);

  fee.set(40_000);
  expect(shipping()).toBe(0);
  expect(runs).toBe(3);

  mode.set('delivery');
  expect(shipping()).toBe(40_000);
  expect(runs).toBe(4);
});
~~~

### 25.8. Đáp án bài H — InputSignals và OnPush

`displayVnd` tính theo:

~~~text
saleEnabled=false: baseVnd
saleEnabled=true: round(baseVnd * (1-salePercent))
~~~

| Mốc | baseVnd | saleEnabled | salePercent | displayVnd |
| --- | ---: | --- | ---: | ---: |
| H0 | 120.000 | false | 10% | 120.000 |
| H1 | 120.000 | false | 25% | 120.000 |
| H2 | 120.000 | true | 25% | 90.000 |
| H3 | 200.000 | true | 25% | 150.000 |
| H4 | 200.000 | false | 25% | 200.000 |

Sử dụng `fixture.componentRef.setInput` cho public inputs:

~~~ts
const fixture = TestBed.createComponent(PriceBadgeComponent);
fixture.componentRef.setInput('baseVnd', 120_000);
fixture.componentRef.setInput('saleEnabled', false);
fixture.componentRef.setInput('salePercent', 0.10);
fixture.detectChanges();

const priceText = () =>
  fixture.nativeElement.querySelector('[data-testid="price"]')
    .textContent.trim();

expect(priceText()).toBe('120000');

fixture.componentRef.setInput('salePercent', 0.25);
fixture.detectChanges();
expect(priceText()).toBe('120000');

fixture.componentRef.setInput('saleEnabled', true);
fixture.detectChanges();
expect(priceText()).toBe('90000');

fixture.componentRef.setInput('baseVnd', 200_000);
fixture.detectChanges();
expect(priceText()).toBe('150000');

fixture.componentRef.setInput('saleEnabled', false);
fixture.detectChanges();
expect(priceText()).toBe('200000');
~~~

`InputSignal` là read-only từ phía component: method `.set()` không thuộc public contract của `fixture.componentInstance.baseVnd`. Dùng Angular binding API `setInput` rồi render/stabilize ở nơi DOM cần kiểm. Đối với logic `computed` thuần, không cần TestBed.

### 25.9. Đáp án bài I — toSignal source subscription độc lập

`toSignal(notifications$)` **subscribe khi được tạo trong injection context**, nên dù `show=false` và `label()` chỉ trả -1, nguồn `notifications$` vẫn có một subscription. `show.set(false)` không tự gọi teardown của subscription nguồn; subscription thuộc owner/injector của `toSignal`.

Để chứng minh không cần real timers:

~~~ts
import {
  computed,
  signal
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';

it('toSignal source lifecycle khác computed branch', () => {
  TestBed.configureTestingModule({});
  let subscriptions = 0;
  let unsubscriptions = 0;

  const source$ = new Observable<number>(() => {
    subscriptions++;
    return () => {
      unsubscriptions++;
    };
  });

  const { show, label } = TestBed.runInInjectionContext(() => {
    const live = toSignal(source$, { initialValue: 0 });
    const show = signal(false);
    const label = computed(() =>
      show() ? live() : -1
    );
    return { show, label };
  });

  expect(subscriptions).toBe(1);
  expect(label()).toBe(-1);
  show.set(true);
  expect(label()).toBe(0);
  show.set(false);
  expect(label()).toBe(-1);
  expect(unsubscriptions).toBe(0);

  // Destroy injector owning toSignal.
  TestBed.resetTestingModule();
  expect(unsubscriptions).toBe(1);
});
~~~

Test này quan sát ownership **của source Observable** bằng teardown callback. Test branch có thể dùng một computed thuần với counter và Signal values. Không nên đưa real `setInterval` vào unit test để kiểm computed — timer là một bài toán scheduling khác và dễ gây leaked handles/flaky tests.

### 25.10. Đáp án bài J — Phân tầng correctness

Ít nhất năm tests cần bổ sung cho `computed title`:

1. `canView=false` → “Forbidden”, kể cả selectedId và records có giá trị.
2. `canView=true, selectedId=null` → “Choose item”.
3. `canView=true, selectedId=P42, loading=true` → “Loading P42”.
4. `loading=false, records[P42] tồn tại` → title hiện hành.
5. `loading=false, records[P42] thiếu` → “Missing”.
6. `ready → canView=false` → forbidden, record changes không gọi tính lại.
7. `forbidden → canView=true` → đọc title hiện hành (nếu scope vẫn hợp lệ).
8. `selectedId=P42 → P41` → đúng title P41, không P42.
9. `loading=true → false` → nhánh records bắt đầu được tracking.

**Test dependency prune:** tạo một `computed` trong test với counter, đọc ở nhánh ready, set canView=false rồi **đọc lại**, thay records bằng reference mới, đọc tiếp; count không đổi. Sau khi bật canView=true, đọc lại và kiểm records mới được dùng. Không dựa vào private graph.

**Cấp test:**

| Điều cần chứng minh | Test thích hợp |
| --- | --- |
| Conditional reads và labels | `new DetailTitleModel()` + direct computed reads |
| OnPush/template button/status | Component TestBed/fixture |
| RxJS stream → Signal | TestBed + controllable Subject/DI |
| Cancel GET T1 khi tenant đổi | RxJS TestScheduler/HttpTestingController |
| Reducer không nhận response scope cũ | Pure reducer/feature integration |
| Backend từ chối unauthorized T1 data | Backend security/integration |

DOM render “Forbidden” sau logout chỉ chứng minh **UI branch** đang ẩn dữ liệu; nó không chứng minh entities T1 đã được purge khỏi memory/cache hoặc server đã chặn request không có quyền. Test bảo mật cần xác minh owner state/persistence/authorization riêng; `computed` không phải access-control boundary.

**Tự đánh giá:** nếu người học tự chỉ ra **đường đọc nào đang active, đường nào đã bị bỏ, khi nào computed re-evaluate, và test nào chỉ kiểm DOM thay vì subscription/data scope**, người học đã nắm được đặc tính quan trọng nhất của computed nhiều nhánh.

## 26. Checklist review và khung áp dụng cho dự án

### 26.1. Trước khi viết test

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| **Computed này dùng để dẫn xuất gì?** | Output contract được mô tả rõ |
| **Inputs nào là Signals thật?** | Không kỳ vọng tracking field JS object thường |
| **Có bao nhiêu nhánh điều kiện?** | Đã liệt kê guards/short-circuits |
| **Nhánh nào có ưu tiên cao hơn?** | Coupon vs member, forbidden vs ready rõ |
| **Tập reads mỗi nhánh?** | Có bảng dependency theo đường đi |
| **Nhánh inactive có thật sự không đọc signals kia?** | Code đặt reads sau guard |
| **Có nhiều tầng computed không?** | Đã map subtotal/discount/shipping/total |
| **Equality hoặc rounding có thể che output change?** | Giá trị test được chọn để phân biệt |
| **Input validation ở đâu?** | Không để invalid domain data làm sai kết luận |
| **Signals/DI/lifecycle ở scope nào?** | Model thuần vs service/component rõ |

### 26.2. Test các nhánh và transitions

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| **Mỗi nhánh có ít nhất một output test?** | Empty/normal/special/failed theo domain |
| **Có test A→B→A trong cùng instance?** | Graph đổi rồi khôi phục đúng |
| **Có update input inactive trong khi nhánh ấy ẩn?** | Đọc computed rồi kiểm không re-evaluate khi cần |
| **Có update input active?** | Output và re-evaluation phù hợp |
| **Có đọc computed sau mỗi branch switch?** | Không nhầm lazy cache với tracking mới |
| **Nhánh có thể trả cùng một output?** | Test dùng values phân biệt hoặc counter |
| **Có test guard subtotal=0?** | Không đọc coupon/member khi empty |
| **Có test coupon ưu tiên member?** | Không stack discounts ngoài contract |
| **Có test fallback khi null/empty/false?** | `||` và `??` semantics đúng |
| **Có test downstream total?** | Tổng phản ánh discount/shipping và lines |
| **Có test immutable object update?** | Không mutate signal array/object |
| **Có test source bị mutate bởi sort không?** | Dùng clone trước khi sort |

### 26.3. Equality, untracked và recomputation

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| **Đang test value hay số lần callback chạy?** | Claim được tách rõ |
| **Biết computed lazy/memoized?** | Không expect callback chạy ngay ở set |
| **Set cùng primitive có làm value đổi không?** | Không chờ recompute vô ích |
| **Custom equality có phản ánh đủ union fields?** | Không bỏ discriminant/mode |
| **Có `untracked` trên business input không?** | Không che dependency cần thiết |
| **Counter dùng ở đâu?** | Chỉ test instrumentation, không production side effects |
| **Test có dựa private Angular internals không?** | Dùng public API/counters/DOM |
| **Helper đắt chạy trong nhánh nào?** | Spy helper thuộc application khi cần |
| **Số lần chạy có là requirement thật không?** | Không overfit optimizer behavior |

### 26.4. Angular và RxJS integration

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| **Logic thuần có dùng TestBed không cần thiết?** | Ưu tiên new model, direct reads |
| **Component OnPush render đúng không?** | ComponentFixture + detectChanges/stabilization |
| **Required InputSignal được set trước read?** | `componentRef.setInput` đúng name |
| **Test có ép InputSignal thành WritableSignal?** | Không |
| **DI config có được override đúng injector?** | Service TestBed |
| **toSignal subscribe source khi nào?** | Hiểu nó subscribe lúc tạo |
| **Đổi computed branch có hủy RxJS subscription không?** | Không mặc nhiên; test owner riêng |
| **Lỗi Observable và error value phân biệt?** | Typed state/pipeline riêng |
| **Cần kiểm HTTP cancellation không?** | TestScheduler/HttpTestingController |
| **Có dùng sleep để chờ computed không?** | Không, đọc trực tiếp |
| **Effect side effects có scheduler contract khác không?** | Test effect riêng theo Angular version |
| **Auth/tenant isolation có cần backend test?** | Không tin UI branch là security enforcement |

### 26.5. Mẫu mô tả test plan trong pull request

~~~text
Feature: Quote summary / computed branch testing
Computed: shippingVnd
  Branches: pickup; delivery urban; delivery remote.
  Active reads: fulfillment; conditional zone and selected fee.
  Tests:
    - output per branch
    - pickup -> urban -> remote -> pickup transitions
    - inactive fee updates do not recompute
    - active fee update recomputes

Computed: discountVnd
  Branches: subtotal zero; coupon; member; no promotion.
  Priority: coupon wins over membership.
  Tests:
    - table values and rounding
    - zero subtotal ignores coupon/member updates
    - coupon branch ignores member rate
    - removing coupon uses latest member value

Computed: totalVnd
  Inputs: subtotalVnd, discountVnd, shippingVnd
  Tests:
    - total invariants, transition sequence
    - no writable duplicate total state

Angular integration:
  OnPush quote summary renders values through template.
  ComponentRef.setInput for InputSignals if applicable.

RxJS boundaries:
  toSignal Observable subscription and cancellation tested separately.
  No assumption that computed branch pruning unsubscribes HTTP.

Notes:
  Source lines updated immutably.
  No private Signal graph APIs.
  Each independent case creates a new model.
~~~

### 26.6. Sơ đồ quyết định nhanh

~~~mermaid
flowchart TD
  A["Cần test điều gì?"] --> B{"Output computed từ Signals thuần?"}
  B -->|"Có"| C["new model + direct reads"]
  C --> D["Decision table + A→B→A transitions"]
  D --> E{"Cần chứng minh nhánh inactive không tính lại?"}
  E -->|"Có"| F["Counter/spied pure helper trong unit test"]
  E -->|"Không"| G["Assert business values"]
  B -->|"Không"| H{"Component/InputSignal/DOM?"}
  H -->|"Có"| I["TestBed + setInput/fixture render"]
  H -->|"Không"| J{"Observable, HTTP, effect lifecycle?"}
  J -->|"Có"| K["TestScheduler/HTTP testing/DI lifecycle"]
  J -->|"Không"| L["Xác định owner boundary và invariant"]
~~~

### 26.7. Những điều không nên tuyên bố sau một test

- `expect(total()).toBe(155000)` **không** chứng minh inactive dependencies đã bị bỏ.
- Counter không đổi khi Signal source đổi **không** chứng minh có bug nếu computed chưa được đọc lại hoặc source bằng nhau.
- DOM OnPush cập nhật đúng **không** chứng minh HTTP cũ đã bị cancel.
- `canView=false` làm title “Forbidden” **không** chứng minh cache tenant cũ bị xóa.
- `toSignal` value đúng **không** chứng minh source Observable đã dọn subscription khi UI chuyển nhánh.
- 100% line coverage **không** thay được tests A→B→A, inactive changes và equality boundaries.

### 26.8. Bốn câu hỏi để nhớ

1. **Nhánh hiện hành thực sự đã đọc những Signals nào?** Chỉ những lần đọc ấy tạo dependencies, trừ khi được `untracked` cố ý.
2. **Sau khi chuyển nhánh đã có consumer đọc computed chưa?** Nếu chưa, callback có thể vẫn lazy và chưa cập nhật đồ thị phụ thuộc.
3. **Đổi nhánh inactive và active có behavior khác nhau không?** Test value, và test recomputation khi đó thực sự là yêu cầu.
4. **Có đang lẫn một lớp khác vào test không?** DOM, RxJS subscription, Angular effect scheduling và backend authorization cần những tests riêng.

**Kết luận:** Kiểm thử `computed()` có nhiều nhánh phụ thuộc không dừng ở việc khẳng định “đầu vào A trả kết quả X”. Trong Angular Signals, callback computed là **lazy, memoized và theo dõi động đúng những Signals đã được đọc ở lần tính gần nhất**. Khi `if`/ternary/short-circuit đổi đường đi, dependencies ở nhánh cũ bị bỏ và nhánh mới được theo dõi sau khi computed tính lại. Một bộ tests đáng tin phải kiểm giá trị ở mọi nhánh có ý nghĩa, chuyển A→B→A trong cùng instance, cập nhật tín hiệu inactive rồi active, kiểm các tầng derived, và phân biệt cache/equality với missing notification do mutation/untracked. Dùng unit tests đọc `computed()` trực tiếp cho logic, counter hoặc pure helper spies khi cần kiểm pruning, TestBed cho InputSignals/OnPush DOM và RxJS tests cho nguồn bất đồng bộ. **Computed không thay thế HTTP cancellation, không tự quản subscription nguồn của toSignal, và không phải hàng rào bảo mật.** Khi mỗi test nói rõ nhánh nào đang active, output nào phải đúng và ranh giới nào đang được kiểm, team có thể refactor Signals, RxJS hay NgRx mà vẫn giữ được tính đúng đắn và khả năng suy luận của luồng trạng thái.











