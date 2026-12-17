# Tránh phụ thuộc tùy tiện vào sleep hoặc số lần chạy nội bộ

Một màn hình Angular hiển thị danh mục sản phẩm. Người dùng chọn **chỉ xem hàng còn tồn kho**, chuyển sắp xếp theo **giá**, rồi nhập từ khóa `rxjs`. Component dùng `signal()` cho state nguồn, `computed()` để tạo danh sách hiển thị, `effect()` để đồng bộ một tùy chọn với thư viện ngoài, và RxJS/HTTP để tải kết quả mới.

Khi kiểm thử, có người viết:

```ts
// PHẢN VÍ DỤ: kết quả phụ thuộc lịch chạy của máy.
component.showInStock.set(true);
await new Promise(resolve => setTimeout(resolve, 100));
expect(renderCount).toBe(2);
expect(effectSpy).toHaveBeenCalledTimes(3);
```

Test này chứa **hai giả định giòn**. Thứ nhất, 100 ms không phải một điều kiện hoàn tất của Angular; máy nhanh/chậm, chế độ zoneless, HTTP hoặc Promise pending đều có thể làm test fail ngẫu nhiên. Thứ hai, số lần gọi nội bộ của `computed` hoặc `effect` không mặc nhiên là **hợp đồng của sản phẩm**: Angular có thể memoize phép tính, gộp nhiều lần set, thay đổi dependency động và sắp lịch cập nhật khác nhau theo phiên bản/cấu hình.

Cách kiểm thử bền hơn là đặt câu hỏi **“Sau khi thay đổi input và Angular đạt trạng thái ổn định thích hợp, người dùng hoặc hệ thống ngoài quan sát được gì?”**. Ví dụ: danh sách phải chỉ chứa sản phẩm còn tồn; DOM phải hiện đúng ba dòng; API mới không được bị kết quả cũ ghi đè; một listener phải được cleanup khi component bị hủy. Đây là các **hành vi có ý nghĩa**, không phải những đếm gọi do code hiện tại vô tình tạo ra.

Bài thuộc chương **Kiểm thử Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **tránh phụ thuộc tùy tiện vào sleep hoặc số lần chạy nội bộ** khi kiểm thử `signal`, `computed`, `effect` và những điểm nối với HTTP/NgRx.

> **Phạm vi:** Ví dụ dùng Angular standalone với TestBed và Signals hiện đại, RxJS và TypeScript. Angular v21+ bật zoneless mặc định trừ khi cấu hình lại; TestBed hiện hành ưu tiên zoneless và `fixture.whenStable()` cho change detection đã được Angular lên lịch. `fakeAsync` cần Zone.js và mặc định không phù hợp runner Vitest; nếu dự án dùng Angular cũ hoặc runner có patch riêng, phải đối chiếu cấu hình thực tế. Các sản phẩm, giá và thời điểm trong bài là dữ kiện mô phỏng, không phải dữ liệu giao dịch thật.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích khác nhau giữa **giá trị của Signal**, **thời điểm Angular cập nhật DOM**, **lần thực thi `computed`/`effect`** và **kết quả bất đồng bộ bên ngoài Angular**.
2. Viết pure unit tests cho `signal()/computed()` mà không dùng `sleep` hay TestBed không cần thiết.
3. Kiểm thử `computed` lazy, memoized và dependency động bằng **output observable**, không ràng buộc cứng số lần thực thi hàm derivation.
4. Hiểu equality mặc định `Object.is` và vì sao thay đổi lồng sâu bằng mutation có thể không tạo thông báo reactive.
5. Dùng `fixture.whenStable()` để đợi Angular hoàn tất đồng bộ UI đã được lên lịch; phân biệt với “chờ cho mọi HTTP/Promise trên đời hoàn thành”.
6. Biết khi nào dùng `fixture.componentRef.setInput`, template event và Signal update thay vì sửa field thường rồi ép `detectChanges()`.
7. Kiểm thử `effect` theo **side effect bên ngoài có ý nghĩa**, không theo số lần gọi internal callback.
8. Thiết kế `effect(onCleanup => ...)` và kiểm chứng teardown theo behavior của subscription/listener.
9. Hiểu root effect/component effect, scheduling và vì sao code test không được giả thứ tự chạy giống stack đồng bộ.
10. Dùng `toSignal`/`toObservable` với RxJS mà không giả mọi `signal.set` phát ngay một Observable event.
11. Chọn đúng công cụ cho debounce, HTTP request, Promise và browser timer thay vì `sleep(100)`.
12. Tránh test giòn với `fakeAsync/tick` ở môi trường không dùng Zone.js.
13. Kiểm thử race: A → B, HTTP A về muộn, logout/đổi phiên, và kết quả cuối của view.
14. Biết khi nào số lần gọi có thể là **yêu cầu nghiệp vụ** (gọi API đúng một lần cho một command), khác hoàn toàn “effect chạy N lượt”.
15. Tổ chức các tầng pure state, Angular integration, HTTP/RxJS và end-to-end để tìm lỗi đúng nơi.
16. Thực hành với timeline có dữ kiện và tự đối chiếu đáp án, không cần đọc tài liệu dự án khác.

## 2. Tình huống xuyên suốt và bộ dữ kiện

Ta có ba sản phẩm:

| ID | Tên | Giá hiển thị (VND) | Tồn kho |
| --- | --- | ---: | ---: |
| P-101 | Angular Signals | 180.000 | 5 |
| P-202 | RxJS Operators | 230.000 | 0 |
| P-303 | NgRx Patterns | 260.000 | 2 |

Người dùng thực hiện những thay đổi:

- Ban đầu showInStock = `false`, sort = `'name'`. Màn hình có **3** sản phẩm.
- Bật showInStock = `true`. P-202 hết hàng nên chỉ còn **P-101, P-303**.
- Chuyển sort = `'priceDesc'`. Danh sách trở thành **P-303, P-101**.
- Bật chế độ xem chi tiết giá: derived string được cập nhật theo lựa chọn; không có side effect HTTP.
- Nhập query `angular` rồi nhanh chóng đổi `rxjs`. Dữ liệu HTTP của query trước không được thay thế query sau.
- Chuyển phiên A/T1 `generation=3` sang logout `generation=4`, rồi B/T1 `generation=5`. Dữ liệu private A không được giữ dưới B.

Tổng giá hiển thị của hai sản phẩm còn hàng **P-101 + P-303 = 440.000 VND**, chỉ là phép cộng minh họa, **không phải giá đơn hàng**. Khi cần thanh toán, backend xác minh lại giá, tồn kho, thuế, giảm giá và quyền của user.

### 2.1. Điều gì thực sự cần được kiểm chứng?

| Tình huống | Assertion có ý nghĩa | Assertion dễ giòn |
| --- | --- | --- |
| Bật lọc tồn kho | ID hiển thị là P-101, P-303 | Derivation chạy đúng 2 lần |
| Chuyển sort | Thứ tự là P-303, P-101 | `computed` được đọc bao nhiêu lần |
| Thay hai state liên tiếp | UI cuối đúng lựa chọn cuối | Mỗi `set` bắt buộc tạo một lần render |
| Change detection | DOM hiển thị label cuối khi stable | DOM đổi sau `sleep(50)` |
| Đồng bộ theme với thư viện ngoài | Port đã áp dụng theme mới nhất | Effect callback chạy đúng 3 lần |
| Đổi query A → B | Kết quả B thắng, A bị hủy/bỏ qua | GET A “phải xong sau 25 ms thật” |
| Logout | Không hiện dữ liệu private A | Root effect luôn chạy ở tick thứ hai |
| Component destroy | Listener không còn cập nhật sau destroy | Một internal subscription field có length cố định |

### 2.2. “Số lần chạy” có lúc nào quan trọng?

**Có**, nhưng đó phải là **hợp đồng bên ngoài**. Ví dụ “một lần nhấn Thanh toán chỉ được gửi một command idempotent” hoặc “một user action chỉ phát một analytics event” cần kiểm số event/request theo contract. Ngược lại, việc Angular tự chạy một `effect` callback một hay hai lần không nên là oracle nếu bản thân việc gọi callback chưa phải business event.

Nếu muốn đo performance một `computed` quá tốn kém, có thể **benchmark/instrument** số lần derivation dưới một cấu hình cụ thể. Đó là **performance regression test** có điều kiện rõ, không thay unit test correctness.

## 3. Bản đồ lịch chạy: state, derivation, effect, DOM và I/O

```mermaid
flowchart LR
  EVENT["Người dùng / Test"] --> SRC["Writable signal"]
  SRC --> CMP["Computed: lazy + memoized"]
  CMP --> DOM["Angular template / DOM"]
  SRC --> DOM
  SRC --> EFF["Effect: scheduled"]
  EFF --> PORT["Log / storage / SDK"]
  EVENT --> REQ["RxJS / HTTP input"]
  REQ --> HTTP["HTTP backend / fake"]
  HTTP --> SRC
  TEST["TestBed.whenStable"] --> DOM
  TEST -. "Không tự flush mọi I/O" .-> HTTP
```

Bốn ranh giới:

1. `signal.set/update` đổi **state value** đồng bộ; đọc signal ngay sau đó thường thấy giá trị mới.
2. `computed` là **giá trị dẫn xuất**, đánh giá lazy khi được đọc, memoize và cập nhật dependencies động; không phải một “listener callback” phải chạy mỗi lần set.
3. `effect` được Angular **lên lịch** theo quy tắc change detection/synchronization và có vòng đời DI; đừng coi nó là một callback đồng bộ chạy ngay trong `set`.
4. DOM và các nguồn HTTP/Promise có vòng đời riêng. `fixture.whenStable()` đợi công việc Angular đang theo dõi, còn HTTP do test backend điều khiển bằng `flush`, Promise có thể cần `await`, RxJS timer cần scheduler/fake timers.

### 3.1. Không có một “sleep thần kỳ” cho mọi loại công việc

```text
Test gọi mode.set('dark')
  ├── mode() đọc ngay = 'dark'
  ├── computed(isDark) đọc ngay = true
  ├── Angular đã đánh dấu component cần cập nhật
  └── effect / template được đồng bộ theo Angular scheduling
         └── khi fixture.whenStable() resolve, assert DOM/port

Test gọi HttpClient.get(...)
  ├── HttpTestingController.expectOne(...) thấy request
  ├── Không có response nếu test chưa flush
  └── req.flush(body) → tiếp tục các notifications/callbacks liên quan
```

Đợi `setTimeout(100)` không xác nhận điều kiện cụ thể nào trong sơ đồ. Hơn nữa, test chạy 100 ms thật ở mọi case sẽ làm suite chậm mà vẫn có race.

## 4. Ba anti-pattern cần loại khỏi test sớm

### 4.1. Chờ thời gian thật tùy tiện

```ts
// PHẢN VÍ DỤ:
component.filter.set('rxjs');
await new Promise(resolve => setTimeout(resolve, 50));
expect(fixture.nativeElement.textContent).toContain('rxjs');
```

Sự cố: 50 ms không có ý nghĩa trong giao thức của Angular, nên test có thể pass/fail theo CPU, scheduler, browser và những task không được theo dõi. Thay bằng:

```ts
component.filter.set('rxjs');
await fixture.whenStable();
expect(fixture.nativeElement.textContent).toContain('rxjs');
```

Điều kiện: component **đọc Signal trong template** hoặc đã thông báo Angular bằng cơ chế tương thích; `whenStable` không tự sửa một bug thiếu notification. Trong Angular hiện hành, hướng kiểm thử zoneless khuyến nghị sử dụng notification hợp lệ và để Angular lên lịch DOM update, thay vì ép `fixture.detectChanges()` che mất lỗi production.

### 4.2. Khóa số lần thực thi `computed`/`effect`

```ts
// PHẢN VÍ DỤ:
expect(deriveSpy).toHaveBeenCalledTimes(2);
expect(effectSpy).toHaveBeenCalledTimes(3);
```

Trừ khi API của bạn **công khai cam kết số lượt** ấy, đây là chi tiết scheduling/memoization. Thay bằng assertion:

```ts
expect(vm().ids).toEqual(['P-303', 'P-101']);
expect(externalPort.applied.at(-1)).toEqual('dark');
```

Nếu cần kiểm `teardown`, hãy test producer không còn tạo side effect sau destroy, hoặc tài nguyên đã được đóng, thay vì kiểm effect callback phải chạy đúng N lần.

### 4.3. Cố cho test qua bằng nhiều `detectChanges()` liên tiếp

```ts
// PHẢN VÍ DỤ:
component.title = 'New';
fixture.detectChanges();
fixture.detectChanges();
fixture.detectChanges();
```

Điều này có thể che bug: một property thường đổi mà không có notification, đặc biệt trên OnPush/zoneless. Hãy dùng Signal trong template, `componentRef.setInput` cho input hoặc `ChangeDetectorRef.markForCheck` có owner rõ. Test nên xác minh **cơ chế thay đổi hoạt động đúng** giống production.

## 5. Model Signals thuần: kiểm state đầu ra không cần TestBed

Đầu tiên tách tính toán thuần. Bài dùng một class TypeScript không phụ thuộc Angular DI để test logic derived mà không phải tạo fixture.

### 5.1. Model sản phẩm và state nguồn

```ts
// catalog-filters.ts
import {
  computed,
  signal
} from '@angular/core';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
  readonly stock: number;
}

export type SortMode = 'name' | 'priceDesc';

export const PRODUCTS: readonly Product[] = [
  {
    id: 'P-101',
    name: 'Angular Signals',
    priceVnd: 180_000,
    stock: 5
  },
  {
    id: 'P-202',
    name: 'RxJS Operators',
    priceVnd: 230_000,
    stock: 0
  },
  {
    id: 'P-303',
    name: 'NgRx Patterns',
    priceVnd: 260_000,
    stock: 2
  }
];

export class CatalogFilters {
  private readonly source = signal<readonly Product[]>(
    PRODUCTS
  );

  readonly showInStock = signal(false);
  readonly sortMode = signal<SortMode>('name');
  readonly showPrice = signal(false);

  readonly visible = computed(() => {
    const inStock = this.showInStock();
    const order = this.sortMode();

    const available = inStock
      ? this.source().filter(item => item.stock > 0)
      : [...this.source()];

    return [...available].sort((a, b) =>
      order === 'priceDesc'
        ? b.priceVnd - a.priceVnd
        : a.name.localeCompare(b.name)
    );
  });

  readonly ids = computed(() =>
    this.visible().map(item => item.id)
  );

  readonly totalShownVnd = computed(() =>
    this.visible().reduce(
      (sum, item) => sum + item.priceVnd,
      0
    )
  );

  readonly priceSummary = computed(() =>
    this.showPrice()
      ? this.totalShownVnd().toString()
      : 'Ẩn giá'
  );

  replaceProducts(products: readonly Product[]): void {
    this.source.set([...products]);
  }
}
```

**Lưu ý:** `totalShownVnd` chỉ cộng giá của các sản phẩm **đang hiển thị**, chưa tính số lượng trong giỏ, thuế, phí hoặc giá do server xác nhận. Code tạo mảng mới để không mutate source. `source` private để controller bên ngoài không viết tùy tiện; `showInStock/sortMode` ở đây public writable phục vụ bài test, production có thể đặt private và chỉ lộ methods.

### 5.2. Test theo giá trị cuối, không cần scheduler

```ts
// catalog-filters.spec.ts
import {
  CatalogFilters,
  PRODUCTS
} from './catalog-filters';

describe('CatalogFilters', () => {
  it('bật lọc chỉ giữ sản phẩm có tồn kho', () => {
    const filters = new CatalogFilters();

    // Sort 'name' dựa trên tên chứ không phải thứ tự ID.
    expect(filters.ids()).toEqual([
      'P-101', 'P-303', 'P-202'
    ]);

    filters.showInStock.set(true);

    expect(filters.ids()).toEqual([
      'P-101',
      'P-303'
    ]);
    expect(filters.totalShownVnd()).toBe(440_000);
  });

  it('sort giá giảm dần sau lọc', () => {
    const filters = new CatalogFilters();

    filters.showInStock.set(true);
    filters.sortMode.set('priceDesc');

    expect(filters.ids()).toEqual([
      'P-303',
      'P-101'
    ]);
    expect(filters.totalShownVnd()).toBe(440_000);
  });

  it('giá trị dẫn xuất cập nhật theo source mới', () => {
    const filters = new CatalogFilters();

    filters.replaceProducts([
      PRODUCTS[0],
      PRODUCTS[1]
    ]);

    filters.showInStock.set(true);

    expect(filters.ids()).toEqual(['P-101']);
    expect(filters.totalShownVnd()).toBe(180_000);
  });

  it('ẩn/hiện giá theo feature flag của view', () => {
    const filters = new CatalogFilters();
    filters.showInStock.set(true);

    expect(filters.priceSummary()).toBe('Ẩn giá');

    filters.showPrice.set(true);

    expect(filters.priceSummary()).toBe('440000');
  });
});
```

Đây là pure Signals tests. Không có `sleep`, `fixture.detectChanges` hay `TestBed`, vì test chỉ đọc `computed` **đồng bộ**. Mọi assertion đều dựa trên **nghĩa của dữ liệu**, không phụ thuộc số lần derivation được gọi.

**Chú ý thứ tự ban đầu:** Trong `SortMode='name'`, tên được sắp theo thứ tự **Angular Signals → NgRx Patterns → RxJS Operators**, tức IDs `['P-101','P-303','P-202']`. Assertion kiểm kết quả thật, không tự sắp xếp expected bằng cùng thuật toán đang được kiểm thử.

## 6. `computed` lazy và memoization: kiểm behavior, không khóa số lần gọi

Angular `computed` chỉ đánh giá khi được đọc. Khi dependency đổi, nó bị invalidated và chỉ đánh giá lại khi consumer đọc giá trị mới. Đây là **ngữ nghĩa quan trọng**, nhưng tests không nên biến mọi cache hit/miss thành số lần gọi derivation cố định.

### 6.1. Derived value đúng sau một chuỗi cập nhật

```ts
import { signal, computed } from '@angular/core';

it('computed trả giá trị cuối sau nhiều update liên tiếp', () => {
  const price = signal(180_000);
  const amount = signal(1);

  const total = computed(() =>
    price() * amount()
  );

  expect(total()).toBe(180_000);

  amount.set(2);
  price.set(190_000);
  amount.set(3);

  // Hợp đồng là phép tính cuối, không phải 3 lần derivation.
  expect(total()).toBe(570_000);
});
```

Không có giả định rằng `total` phải được tính đúng ba lần; Angular có thể đợi tới lần đọc cuối cùng để tính lại, và memoization không phải lời hứa về số lượt chạy khi code/test khác nhau.

### 6.2. Đừng dùng `tap`/log trong computed như business event

```ts
// PHẢN VÍ DỤ:
const receipt = computed(() => {
  analytics.track('price-computed');
  return price() * amount();
});
```

Nếu không ai đọc `receipt()`, analytics có thể không được gọi; nếu đọc ở một chỗ khác, số lần gọi có thể thay đổi. `computed` phải là **derivation thuần**. Analytics event có hợp đồng riêng, phát từ user command khi cần, hoặc từ một integration boundary được thiết kế cho side effects.

### 6.3. Equality và dependency chỉ thể hiện kết quả

`computed` ghi nhận các Signals thật sự được đọc trong lần tính. Nếu một nhánh không đọc dependency X, thay đổi X không cần gây kết quả mới. Test nên dùng những giá trị **phân biệt được nhánh**, thay vì đếm “đã track bao nhiêu dependency” bằng spy:

```ts
it('derived chỉ phụ thuộc nhánh đang được chọn', () => {
  const usePromo = signal(false);
  const basePrice = signal(200_000);
  const promoPrice = signal(150_000);

  const displayed = computed(() =>
    usePromo() ? promoPrice() : basePrice()
  );

  expect(displayed()).toBe(200_000);

  promoPrice.set(140_000);
  expect(displayed()).toBe(200_000);

  usePromo.set(true);
  expect(displayed()).toBe(140_000);

  basePrice.set(220_000);
  expect(displayed()).toBe(140_000);

  promoPrice.set(130_000);
  expect(displayed()).toBe(130_000);
});
```

Test này chứng minh **kết quả theo nhánh**; không test implementation “đã đọc promoPrice mấy lần”.

## 7. Equality, mutation lồng sâu và state bất biến

Signals dùng equality function để quyết định có thông báo thay đổi hay không. Mặc định là `Object.is`, nên thay trực tiếp property trong object rồi giữ nguyên reference là một nguồn lỗi phổ biến.

### 7.1. Phản ví dụ mutate tại chỗ

```ts
import { signal, computed } from '@angular/core';

const product = signal({
  id: 'P-101',
  stock: 5
});

const stockLabel = computed(() =>
  product().stock > 0 ? 'Còn hàng' : 'Hết hàng'
);

expect(stockLabel()).toBe('Còn hàng');

// PHẢN VÍ DỤ: mutate object bên trong cùng reference.
product().stock = 0;

// Không có signal.set() với giá trị mới, reactive consumers
// có thể KHÔNG được invalidated.
```

Test dạng `expect(product().stock).toBe(0)` **không chứng minh reactivity**: nó chỉ đọc object đã bị mutate. Nếu computed/DOM không nhận notification, giao diện vẫn có thể hiển thị “Còn hàng”.

### 7.2. Cập nhật immutable và kiểm output

```ts
it('thay object reference cập nhật computed label', () => {
  const product = signal({
    id: 'P-101',
    stock: 5
  });

  const label = computed(() =>
    product().stock > 0 ? 'Còn hàng' : 'Hết hàng'
  );

  expect(label()).toBe('Còn hàng');

  product.update(current => ({
    ...current,
    stock: 0
  }));

  expect(label()).toBe('Hết hàng');
});
```

Đây là test correctness. Có thể dùng `Object.freeze` trong fixture hoặc runtime checks để tìm mutation, nhưng không thay quy tắc cập nhật immutable. `asReadonly()` chỉ giới hạn setter API, **không deep-freeze object**.

### 7.3. Custom `equal` không phải một “cách tăng performance miễn phí”

```ts
import { signal } from '@angular/core';

type Item = {
  readonly id: string;
  readonly updatedAt: number;
};

const selected = signal<Item>(
  { id: 'P-101', updatedAt: 1 },
  {
    equal: (a, b) => a.id === b.id
  }
);
```

Với equality chỉ so ID, `selected.set({id:'P-101',updatedAt:2})` có thể được coi là “không đổi” dù field updatedAt đã khác. Điều này chỉ đúng nếu contract thật sự là “Signal đại diện **ID được chọn**, không phải toàn record”. Nếu UI cần updatedAt, equality đó làm mất notification. Test nên kiểm **dữ liệu hiện thị** cập nhật đúng khi mỗi field có ý nghĩa đổi, không chỉ kiểm spy `equal` gọi bao nhiêu lần.

## 8. Angular TestBed: chờ DOM ổn định, không chờ đồng hồ thật

### 8.1. Component thật đọc Signals trong template

```ts
// stock-board.component.ts
import {
  ChangeDetectionStrategy,
  Component
} from '@angular/core';
import {
  CatalogFilters
} from './catalog-filters';

@Component({
  selector: 'app-stock-board',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Danh mục</h2>

    <label>
      <input
        type="checkbox"
        [checked]="filters.showInStock()"
        (change)="filters.showInStock.set(
          $any($event.target).checked
        )"
      />
      Chỉ còn hàng
    </label>

    <button
      type="button"
      (click)="filters.sortMode.set('priceDesc')"
    >Giá giảm dần</button>

    <p id="count">{{ filters.visible().length }} kết quả</p>

    <ul>
      @for (item of filters.visible(); track item.id) {
        <li [attr.data-id]="item.id">
          {{ item.name }} — {{ item.priceVnd }} VND
        </li>
      }
    </ul>
  `
})
export class StockBoardComponent {
  readonly filters = new CatalogFilters();
}
```

### 8.2. Test DOM qua `fixture.whenStable()`

```ts
// stock-board.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { StockBoardComponent } from './stock-board.component';

describe('StockBoardComponent', () => {
  it('DOM hiển thị đúng hai sản phẩm còn hàng', async () => {
    const fixture =
      TestBed.createComponent(StockBoardComponent);

    await fixture.whenStable();

    const component = fixture.componentInstance;
    component.filters.showInStock.set(true);

    await fixture.whenStable();

    const items = Array.from(
      fixture.nativeElement.querySelectorAll(
        'li[data-id]'
      ) as NodeListOf<HTMLLIElement>
    ).map(li => li.getAttribute('data-id'));

    expect(items).toEqual(['P-101', 'P-303']);
    expect(
      fixture.nativeElement.querySelector('#count')
        ?.textContent
    ).toContain('2 kết quả');
  });

  it('click sorting button tạo thứ tự hiển thị đúng', async () => {
    const fixture =
      TestBed.createComponent(StockBoardComponent);

    await fixture.whenStable();

    const button = Array.from(
      fixture.nativeElement.querySelectorAll(
        'button'
      ) as NodeListOf<HTMLButtonElement>
    ).find(b => b.textContent?.includes('Giá giảm dần'));

    if (!button) throw new Error('Không tìm thấy sort button');

    fixture.componentInstance.filters.showInStock.set(true);
    button.click();

    await fixture.whenStable();

    const items = Array.from(
      fixture.nativeElement.querySelectorAll(
        'li[data-id]'
      ) as NodeListOf<HTMLLIElement>
    ).map(li => li.getAttribute('data-id'));

    expect(items).toEqual(['P-303', 'P-101']);
  });
});
```

Bài dùng `await fixture.whenStable()` để đợi Angular đồng bộ những cập nhật đã được lên lịch bởi **Signal được template đọc** và template event. Không có `setTimeout(100)`, không đo `computed` chạy bao nhiêu lần, không phụ thuộc một số vòng change detection cụ thể.

### 8.3. `whenStable` không phải lời hứa mọi async source đã xong

`whenStable` phản ánh trạng thái ổn định mà Angular test environment biết theo cơ chế scheduling của nó. Nếu code có HTTP request mà test chưa `flush`, hoặc một Promise/native callback ngoài Angular tracking, đừng nghĩ chỉ cần `whenStable` là dữ liệu sẽ xuất hiện. Phải điều khiển nguồn I/O bằng fake/HttpTestingController/Promise có chủ đích **trước** khi đợi render.

### 8.4. Test nên kích hoạt sự kiện như người dùng

Một test click template button kiểm **wiring** event tới state; test gọi `component.filters.sortMode.set(...)` kiểm riêng phản ứng của DOM với state. Cả hai có ích, nhưng không cần test mọi nhánh bằng cả hai nếu trùng lặp. Khi có user click, đừng thay bằng `component.sortMode.set` rồi tuyên bố đã kiểm accessibility/handler.

### 8.5. Với component input: `componentRef.setInput`

Nếu component dùng `input()` của Angular, `fixture.componentRef.setInput('product', value)` mô phỏng **cập nhật input Angular**, bao gồm notification cho OnPush/zoneless. Việc gán trực tiếp một property TypeScript không có notification tương ứng có thể khiến test chạy khác production. Ví dụ có test riêng ở mục 9.

## 9. Input Signals: dùng `componentRef.setInput` thay vì gán giả

Angular `input()` là một **input signal** được framework cung cấp. Khi parent đổi input trong production, Angular có notification và xử lý lifecycle tương ứng; test nên kích hoạt đúng cơ chế.

### 9.1. Component nhận sản phẩm bằng `input.required`

```ts
// product-card.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  input
} from '@angular/core';
import { Product } from './catalog-filters';

@Component({
  selector: 'app-product-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <article [attr.data-id]="product().id">
      <h3>{{ product().name }}</h3>

      @if (product().stock === 0) {
        <p class="availability">Hết hàng</p>
      } @else {
        <p class="availability">Còn hàng</p>
      }
    </article>
  `
})
export class ProductCardComponent {
  readonly product = input.required<Product>();
}
```

### 9.2. Test input update và UI cuối

```ts
// product-card.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { ProductCardComponent } from './product-card.component';
import { PRODUCTS } from './catalog-filters';

it('input mới cập nhật tên và tồn kho trên DOM', async () => {
  const fixture = TestBed.createComponent(
    ProductCardComponent
  );

  fixture.componentRef.setInput('product', PRODUCTS[0]);
  await fixture.whenStable();

  expect(
    fixture.nativeElement.querySelector('h3')?.textContent
  ).toContain('Angular Signals');
  expect(
    fixture.nativeElement
      .querySelector('.availability')?.textContent
  ).toContain('Còn hàng');

  fixture.componentRef.setInput('product', PRODUCTS[1]);
  await fixture.whenStable();

  expect(
    fixture.nativeElement.querySelector('h3')?.textContent
  ).toContain('RxJS Operators');
  expect(
    fixture.nativeElement
      .querySelector('.availability')?.textContent
  ).toContain('Hết hàng');
});
```

Không tự gán vào `product` như property thường; đó là `InputSignal` do Angular kiểm soát. `setInput` làm input update thông qua component reference, phù hợp khi cần kiểm OnPush/zoneless. Không assert `ngOnChanges` được gọi đúng N lần nếu contract thực chỉ yêu cầu DOM đúng sau một input mới.

### 9.3. Khi cần `fixture.detectChanges()`

`fixture.detectChanges()` không sai: nó có ích khi chủ động muốn chạy CD trong một test phù hợp, đặc biệt với suite kế thừa. Nhưng nếu mục tiêu là **kiểm notification và change detection tự chạy khi Signal thay đổi**, lạm dụng `detectChanges()` sau mọi dòng có thể che lỗi. Tốt hơn là thay state bằng Signal/setInput/user event, rồi `await fixture.whenStable()`.

## 10. Kiểm thử `effect` theo hệ quả bên ngoài

`effect` thích hợp khi cần đồng bộ state reactive vào một **imperative external API**, ví dụ thư viện theme, canvas hoặc logging port. Một test nên kiểm API ngoài nhận **giá trị có ý nghĩa**, không đếm callback nội bộ đã chạy bao nhiêu lần.

### 10.1. Port có hợp đồng rõ

```ts
// theme.port.ts
import { InjectionToken } from '@angular/core';

export type Theme = 'light' | 'dark';

export interface ThemePort {
  applyTheme(theme: Theme): void;
}

export const THEME_PORT = new InjectionToken<ThemePort>(
  'Theme Port'
);
```

### 10.2. Component dùng `effect` để áp dụng theme

```ts
// theme-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  signal
} from '@angular/core';
import {
  THEME_PORT,
  Theme
} from './theme.port';

@Component({
  selector: 'app-theme-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Theme: {{ theme() }}</p>
    <button (click)="choose('dark')">Dark</button>
    <button (click)="choose('light')">Light</button>
  `
})
export class ThemePanelComponent {
  private readonly port = inject(THEME_PORT);

  readonly theme = signal<Theme>('light');

  constructor() {
    effect(() => {
      // Port là hệ thống imperative bên ngoài.
      this.port.applyTheme(this.theme());
    });
  }

  choose(next: Theme): void {
    this.theme.set(next);
  }
}
```

Đoạn `effect` này **không tạo một writable Signal thứ hai** hay gọi `set` ngược vào `theme`. Nó đưa giá trị hiện hành sang port, là một side effect có mục đích.

### 10.3. Test giá trị cuối đã áp dụng, không đếm effect callback

```ts
// theme-panel.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  ThemePanelComponent
} from './theme-panel.component';
import {
  THEME_PORT,
  Theme
} from './theme.port';

it('port áp dụng lựa chọn theme cuối cùng', async () => {
  const applied: Theme[] = [];

  TestBed.configureTestingModule({
    providers: [{
      provide: THEME_PORT,
      useValue: {
        applyTheme: (value: Theme) => applied.push(value)
      }
    }]
  });

  const fixture = TestBed.createComponent(
    ThemePanelComponent
  );

  await fixture.whenStable();

  const panel = fixture.componentInstance;
  panel.choose('dark');
  panel.choose('light');
  panel.choose('dark');

  await fixture.whenStable();

  expect(panel.theme()).toBe('dark');
  expect(applied.at(-1)).toBe('dark');
  expect(
    fixture.nativeElement.querySelector('p')?.textContent
  ).toContain('Theme: dark');

  // KHÔNG assert applied.length === 2 hay 4:
  // số lượt chạy effect không là contract ở đây.
});
```

**Điều test chứng minh:** sau các lựa chọn, external port cuối cùng đã nhận dark và UI hiển thị dark. Nó không dựa vào số lần Angular scheduled effect. Nếu sản phẩm cần **mỗi click phát đúng một analytics event**, phát từ `choose`/command handler với event ID và kiểm event đó riêng; đừng lấy số lần `effect` chạy làm đại diện cho số click.

### 10.4. Vì sao `await fixture.whenStable()` đặt sau thay đổi?

Gọi `panel.choose('dark')` đổi Signal đồng bộ, nhưng `effect` có thể chạy vào một đợt Angular synchronization sau đó. Test không nên assert `applied.at(-1)` **ngay lập tức** sau `set` rồi suy rằng effect bị lỗi. `whenStable` đồng bộ tới trạng thái Angular biết đã ổn định. Nó không bảo đảm port tự xử lý một Promise/SDK network độc lập nếu `applyTheme` bất đồng bộ; khi ấy cần fake port có Promise hoàn thành do test điều khiển.

## 11. `effect(onCleanup)`: chứng minh listener được dọn bằng hành vi

Một component đổi ID sản phẩm đang theo dõi. Mỗi ID có nguồn cập nhật giá từ SDK. Nếu effect tạo listener mới mà không cleanup listener cũ, component có thể nhận cập nhật của ID trước, dù màn hình hiện ID mới.

### 11.1. Adapter stream có teardown rõ

```ts
// price-feed.ts
import { Injectable } from '@angular/core';

export type PriceListener = (priceVnd: number) => void;

@Injectable({ providedIn: 'root' })
export class PriceFeed {
  private readonly listeners =
    new Map<string, Set<PriceListener>>();

  listen(
    productId: string,
    listener: PriceListener
  ): () => void {
    const group = this.listeners.get(productId)
      ?? new Set<PriceListener>();

    group.add(listener);
    this.listeners.set(productId, group);

    return () => {
      group.delete(listener);

      if (group.size === 0) {
        this.listeners.delete(productId);
      }
    };
  }

  publish(
    productId: string,
    priceVnd: number
  ): void {
    for (const listener of this.listeners.get(productId) ?? []) {
      listener(priceVnd);
    }
  }
}
```

Đây là **fake/local adapter minh họa**, không phải WebSocket production. Nó phát ngay khi `publish` được gọi; test có thể kiểm kết quả mà không cần `sleep` hoặc chạm vào private subscriber arrays.

### 11.2. Effect cleanup theo dependency thay đổi và component destroy

```ts
// product-price-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  signal
} from '@angular/core';
import { PriceFeed } from './price-feed';

@Component({
  selector: 'app-product-price-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Sản phẩm: {{ productId() }}</p>
    <p id="price">Giá: {{ lastPriceVnd() }} VND</p>
  `
})
export class ProductPricePanelComponent {
  private readonly feed = inject(PriceFeed);

  readonly productId = signal('P-101');
  readonly lastPriceVnd = signal<number | null>(null);

  constructor() {
    effect(onCleanup => {
      const id = this.productId();

      const stop = this.feed.listen(id, price => {
        // Guard khi tín hiệu ngoại lai đến giữa chooseProduct()
        // và lần đồng bộ effect tiếp theo.
        if (this.productId() !== id) return;
        this.lastPriceVnd.set(price);
      });

      onCleanup(() => stop());
    });
  }

  chooseProduct(id: string): void {
    if (this.productId() === id) return;

    // Intent handler sở hữu transition reset dữ liệu cũ.
    this.lastPriceVnd.set(null);
    this.productId.set(id);
  }
}
```

Khi `productId` đổi và effect chạy lại, Angular gọi cleanup của lượt trước trước khi thiết lập listener mới. Khi owner injector bị destroy, effect được cleanup. Không nên thiết kế effect này để phản chiếu Signal sang một Signal thứ hai **nếu có thể chỉ dùng `computed`**; ở đây `lastPriceVnd` thực sự là dữ liệu từ một nguồn imperative ngoài Angular, nên listener + cleanup có mục đích.

### 11.3. Test behavior trước/sau chuyển ID và destroy

```ts
// product-price-panel.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  ProductPricePanelComponent
} from './product-price-panel.component';
import { PriceFeed } from './price-feed';

it('không nhận event ID cũ hoặc sau destroy', async () => {
  const fixture = TestBed.createComponent(
    ProductPricePanelComponent
  );
  const feed = TestBed.inject(PriceFeed);
  const panel = fixture.componentInstance;

  await fixture.whenStable();

  feed.publish('P-101', 180_000);
  expect(panel.lastPriceVnd()).toBe(180_000);

  panel.chooseProduct('P-202');
  await fixture.whenStable();

  expect(panel.lastPriceVnd()).toBeNull();

  feed.publish('P-101', 190_000);
  expect(panel.lastPriceVnd()).toBeNull();

  feed.publish('P-202', 230_000);
  expect(panel.lastPriceVnd()).toBe(230_000);

  fixture.destroy();

  feed.publish('P-202', 250_000);

  // Component đã bị destroy nhưng reference trong test còn đọc được;
  // listener cũ không được phép ghi lên state của component.
  expect(panel.lastPriceVnd()).toBe(230_000);
});
```

Test này kiểm một **hợp đồng cleanup quan sát được**: không có stale price sau đổi ID, không nhận event sau destroy. Nó không đếm effect callback đã chạy N lượt, cũng không cần inspect private `listeners`. Nếu SDK ngoài có teardown async, fake port có thể phát trạng thái đã đóng/Promise để test chờ đúng tín hiệu.

### 11.4. Khi nào cần kiểm số listener?

Nếu contract của SDK yêu cầu **chỉ một kết nối active cho mỗi sản phẩm**, có thể expose `activeCount` từ **fake port** và assert số kết nối, vì đó là hành vi tài nguyên bên ngoài. Nhưng đừng nhầm với `expect(effectSpy).toHaveBeenCalledTimes(2)`: cái thứ hai kiểm scheduler implementation, không kiểm tài nguyên thật.

## 12. Nhiều `signal.set` trong cùng turn không phải nhiều “event”

### 12.1. Trạng thái cuối có thể được gộp

```ts
import { signal } from '@angular/core';

it('ba lần set liên tiếp có trạng thái cuối 3', () => {
  const counter = signal(0);
  counter.set(1);
  counter.set(2);
  counter.set(3);

  expect(counter()).toBe(3);
});
```

**Ý tưởng chính:** `signal.set(1);set(2);set(3)` là ba lần đổi **state value**, không phải lời hứa tất cả effects/templates đều sẽ quan sát đủ 1, 2, 3 như một event log. Angular có thể gộp nhiều cập nhật trước một lần synchronization; derived/view có thể chỉ cần trạng thái cuối.

### 12.2. Nếu mỗi thao tác là event nghiệp vụ, dùng event stream/command

```ts
import { Subject } from 'rxjs';
import { signal } from '@angular/core';

it('ba command được xử lý là ba event nghiệp vụ', () => {
  const addToCart$ = new Subject<void>();
  const count = signal(0);

  const subscription = addToCart$.subscribe(() => {
    count.update(current => current + 1);
  });

  addToCart$.next();
  addToCart$.next();
  addToCart$.next();

  expect(count()).toBe(3);

  subscription.unsubscribe();
});
```

Test này cho phép kiểm **số command được chấp nhận** nếu đó là yêu cầu sản phẩm. Với mutation POST, cần backend idempotency/receipt; client event count không chứng minh server ghi đúng ba lần.

### 12.3. `effect` không phải nơi tốt để phát mọi click

```ts
// PHẢN VÍ DỤ nếu muốn analytics event cho từng click:
const lastClick = signal(0);

effect(() => {
  analytics.track('clicked', lastClick());
});

function click(): void {
  lastClick.update(v => v + 1);
}
```

Nếu `click()` được gọi nhiều lần trước khi effect đồng bộ, effect không bắt buộc phát một event cho mỗi click. Để audit từng click, phát event ở **handler/command source** hoặc NgRx Action stream; Signal lưu trạng thái mới nhất. Test event emission theo explicit commands, không theo đợt effect chạy.

## 13. `toSignal` và `toObservable`: kiểm giá trị, không đếm nhịp nội bộ

### 13.1. `toSignal` từ RxJS Observable

`toSignal` subscribe vào Observable và đưa giá trị mới nhất vào Signal; nó có lifecycle theo injection context. Trong một component, có thể kiểm giá trị và DOM sau khi test phát event.

```ts
// rx-price-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

@Component({
  selector: 'app-rx-price-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p id="value">{{ price() }} VND</p>
  `
})
export class RxPricePanelComponent {
  readonly incoming = new Subject<number>();
  readonly price = toSignal(
    this.incoming.asObservable(),
    { initialValue: 0 }
  );
}
```

```ts
it('toSignal render giá cuối theo event nguồn', async () => {
  const fixture = TestBed.createComponent(
    RxPricePanelComponent
  );

  await fixture.whenStable();

  fixture.componentInstance.incoming.next(180_000);
  fixture.componentInstance.incoming.next(230_000);

  await fixture.whenStable();

  expect(fixture.componentInstance.price()).toBe(230_000);
  expect(
    fixture.nativeElement.querySelector('#value')
      ?.textContent
  ).toContain('230000 VND');

  fixture.destroy();
});
```

Không assert DOM đã vẽ **hai lần** cho hai `next` nếu yêu cầu chỉ là giá cuối. Với `toSignal`, giá trị nguồn có thể được cập nhật khi Observable phát, nhưng Angular template phản ánh khi synchronization xảy ra. `toSignal` được tạo trong injection context của component, nên destroy cleanup subscription theo Angular.

### 13.2. `toObservable(signal)` có thể coalesce updates

`toObservable` dùng Angular effect để đưa Signal vào Observable. Nó có thể phát giá trị ban đầu đồng bộ khi đã có giá trị trong replay và các giá trị sau **bất đồng bộ sau stabilization**; nhiều cập nhật nhanh có thể được gộp.

```ts
// signal-to-observable.component.ts
import {
  Component,
  signal
} from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-counter-stream',
  standalone: true,
  template: `
    <p>{{ count() }}</p>
  `
})
export class CounterStreamComponent {
  readonly count = signal(0);
  readonly count$ = toObservable(this.count);
}
```

```ts
it('toObservable cung cấp trạng thái cuối sau stabilization', async () => {
  const fixture = TestBed.createComponent(
    CounterStreamComponent
  );

  const values: number[] = [];
  const subscription =
    fixture.componentInstance.count$.subscribe(v =>
      values.push(v)
    );

  fixture.componentInstance.count.set(1);
  fixture.componentInstance.count.set(2);
  fixture.componentInstance.count.set(3);

  await fixture.whenStable();

  expect(fixture.componentInstance.count()).toBe(3);
  expect(values.at(-1)).toBe(3);

  // Không assert values === [0,1,2,3].
  subscription.unsubscribe();
});
```

**Không dùng `toObservable(signal)` như event log bắt buộc giữ từng giá trị trung gian.** Nếu cần ghi mọi thao tác thanh toán/giỏ hàng, dùng event stream có semantics rõ. Nếu cần trạng thái view hiện hành, coalescing là chấp nhận được và test nên chú trọng final state.

### 13.3. `requireSync` và lifecycle có contract riêng

`toSignal(source$, { requireSync: true })` yêu cầu source phát đồng bộ ngay khi subscribe; dùng được với nguồn có bảo đảm như `BehaviorSubject`, nhưng không dùng với HTTP/`Promise` vốn bất đồng bộ. Test nên xác minh nguồn được chọn đáp ứng contract sync, không thêm `sleep` để “chữa” một `requireSync` sai.

### 13.4. Signal/Observable là hai abstraction khác nhau

Một Signal đồng bộ cung cấp **giá trị hiện tại**; Observable biểu diễn **chuỗi notifications theo thời gian và subscriptions**. Bridge giữa chúng có thể coalesce hoặc thay đổi timing; test phải theo contract của bridge, không suy mọi setter là một emission tương ứng.

## 14. HTTP/`switchMap`: đừng dùng `sleep` để đợi API

Trong màn hình tìm kiếm, query A=`angular` bị thay bằng B=`rxjs`. Nếu dùng `switchMap` cho GET, client unsubscribe A khi B đến; test có thể điều khiển response **chính xác** bằng `HttpTestingController.flush`.

### 14.1. Adapter HTTP cho bài tập

```ts
// product-search.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Product } from './catalog-filters';

@Injectable({ providedIn: 'root' })
export class ProductSearchApi {
  private readonly http = inject(HttpClient);

  find(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>(
      '/api/products',
      { params: { q: query } }
    );
  }
}
```

`get<readonly Product[]>` chỉ là annotation TypeScript; **không tự validate runtime JSON**. Production nên parse/validate DTO từ server. Dữ liệu API trong ví dụ là fake và backend vẫn xác minh quyền truy cập.

### 14.2. Component hiển thị trạng thái bằng một Signal từ Observable

```ts
// product-search.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';
import { Product } from './catalog-filters';
import { ProductSearchApi } from './product-search.api';

export type SearchVm =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly rows: readonly Product[];
    }
  | { readonly kind: 'error'; readonly query: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Tìm kiếm</h2>
    @if (vm(); as state) {
      @if (state.kind === 'loading') {
        <p>Đang tải {{ state.query }}...</p>
      } @else if (state.kind === 'error') {
        <p role="alert">Lỗi khi tìm {{ state.query }}</p>
      } @else if (state.kind === 'success') {
        <p id="query">Query: {{ state.query }}</p>
        @for (p of state.rows; track p.id) {
          <p class="product" [attr.data-id]="p.id">
            {{ p.name }}
          </p>
        }
      }
    }
  `
})
export class ProductSearchComponent {
  private readonly api = inject(ProductSearchApi);
  private readonly queryCommands = new Subject<string>();

  readonly vm = toSignal(
    this.queryCommands.pipe(
      switchMap(query =>
        this.api.find(query).pipe(
          map(rows => ({
            kind: 'success' as const,
            query,
            rows
          }) satisfies SearchVm),
          startWith({
            kind: 'loading' as const,
            query
          } satisfies SearchVm),
          catchError(() =>
            of({
              kind: 'error' as const,
              query
            } satisfies SearchVm)
          )
        )
      )
    ),
    { initialValue: { kind: 'idle' } as SearchVm }
  );

  search(query: string): void {
    this.queryCommands.next(query.trim());
  }
}
```

`queryCommands` là **user intent stream**, không chỉ là một state Signal. Ở đây search gọi GET ngay theo command. Nếu product yêu cầu debounce input, test `debounceTime` riêng bằng TestScheduler hoặc fake timers phù hợp, không cần `sleep` 100 ms trong Angular component test.

### 14.3. Test HTTP A/B với response được điều khiển

```ts
// product-search.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  ProductSearchComponent
} from './product-search.component';

describe('ProductSearchComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('B hủy A và DOM chỉ hiển thị kết quả B', async () => {
    const fixture = TestBed.createComponent(
      ProductSearchComponent
    );
    const http = TestBed.inject(HttpTestingController);
    const panel = fixture.componentInstance;

    await fixture.whenStable();

    panel.search('angular');

    const reqA = http.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('q') === 'angular'
    );

    panel.search('rxjs');

    expect(reqA.cancelled).toBeTrue();

    const reqB = http.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('q') === 'rxjs'
    );

    reqB.flush([{
      id: 'P-202',
      name: 'RxJS Operators',
      priceVnd: 230_000,
      stock: 0
    }]);

    await fixture.whenStable();

    expect(panel.vm().kind).toBe('success');
    expect(
      fixture.nativeElement
        .querySelector('#query')?.textContent
    ).toContain('Query: rxjs');

    const ids = Array.from(
      fixture.nativeElement.querySelectorAll(
        '.product'
      ) as NodeListOf<HTMLElement>
    ).map(item => item.getAttribute('data-id'));

    expect(ids).toEqual(['P-202']);

    http.verify({ ignoreCancelled: true });
  });

  it('HTTP failure hiển thị lỗi rồi lần search sau vẫn chạy', async () => {
    const fixture = TestBed.createComponent(
      ProductSearchComponent
    );
    const http = TestBed.inject(HttpTestingController);
    const panel = fixture.componentInstance;

    await fixture.whenStable();

    panel.search('angular');
    http.expectOne(req =>
      req.params.get('q') === 'angular'
    ).flush(
      { message: 'Unavailable' },
      { status: 503, statusText: 'Service Unavailable' }
    );

    panel.search('rxjs');
    http.expectOne(req =>
      req.params.get('q') === 'rxjs'
    ).flush([{
      id: 'P-202',
      name: 'RxJS Operators',
      priceVnd: 230_000,
      stock: 0
    }]);

    await fixture.whenStable();

    expect(panel.vm().kind).toBe('success');
    http.verify();
  });
});
```

**Đây là các kết quả có thể quan sát được:** `reqA.cancelled===true`, success B và DOM đúng query. Không assert effect chạy bao nhiêu lần; không đo latency thật; không cần `sleep`. `catchError` nằm trong HTTP inner nên outer command stream vẫn sống sau lỗi.

### 14.4. Client hủy A không đồng nghĩa server đã ngừng

`TestRequest.cancelled` xác nhận HTTP test backend ghi nhận client unsubscribe, **không chứng minh backend production đã rollback/stop**. Với GET search latest-only, chỉ dùng B là hợp lý. Với POST/PATCH/checkout, client cancel không tự hoàn tác giao dịch; backend cần idempotency, transaction và receipt.

## 15. Promise và asynchronous callback: kiểm bằng completion signal

`fixture.whenStable()` rất hữu ích với Angular scheduling, nhưng nếu code đợi một **Promise do SDK ngoài tạo**, hãy **giữ quyền điều khiển Promise trong test** rồi `await` công việc cụ thể. Không ngủ N mili giây và hy vọng promise đã resolve.

### 15.1. Deferred Promise fake

```ts
// deferred.ts
export interface Deferred<T> {
  readonly promise: Promise<T>;
  resolve(value: T): void;
  reject(error: unknown): void;
}

export function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}
```

### 15.2. Một state owner với correlation ID

```ts
// latest-lookup.ts
import { signal } from '@angular/core';

export class LatestLookup {
  private sequence = 0;

  readonly result = signal<string | null>(null);

  async load(
    source: Promise<string>
  ): Promise<void> {
    const myRequestId = ++this.sequence;
    const value = await source;

    if (myRequestId !== this.sequence) {
      return; // Response cũ không được ghi vào state.
    }

    this.result.set(value);
  }

  reset(): void {
    this.sequence += 1;
    this.result.set(null);
  }
}
```

Ví dụ ngắn này chỉ xử lý success, không phân loại rejection; ứng dụng thật cần `try/catch`, error state, session scope/generation và policy cancel. Mục tiêu là minh họa **correlation guard** mà không cần scheduling đoán mò.

### 15.3. Test A đến muộn không ghi đè B

```ts
// latest-lookup.spec.ts
import { LatestLookup } from './latest-lookup';
import { deferred } from './deferred';

it('Promise A muộn không ghi đè B', async () => {
  const a = deferred<string>();
  const b = deferred<string>();
  const store = new LatestLookup();

  const taskA = store.load(a.promise);
  const taskB = store.load(b.promise);

  b.resolve('P-202');
  await taskB;
  expect(store.result()).toBe('P-202');

  a.resolve('P-101');
  await taskA;
  expect(store.result()).toBe('P-202');
});

it('reset trước khi Promise resolve giữ state rỗng', async () => {
  const a = deferred<string>();
  const store = new LatestLookup();

  const task = store.load(a.promise);
  store.reset();

  a.resolve('P-101');
  await task;

  expect(store.result()).toBeNull();
});
```

Test **điều khiển điểm hoàn tất** bằng `resolve()` và chờ đúng `task`; nó không phụ thuộc máy chạy nhanh hay chậm. Nếu API ngoài hỗ trợ cancel, fake còn cần chứng minh `abort()/unsubscribe` được gọi theo hợp đồng, vì guard không dừng công việc nền.

### 15.4. `firstValueFrom` không phải cách làm mọi tác vụ ổn định

Chuyển Observable thành Promise bằng `firstValueFrom` giúp `await`, nhưng một Observable `NEVER` hoặc không emit có thể khiến Promise treo. Luôn xác định điều kiện complete/next, timeout và error path. Không thêm `await firstValueFrom(...)` vào test chỉ để “flush” tất cả effects của Angular; hai scheduler không có hợp đồng đó.

## 16. Angular zoneless, Zone.js, `fakeAsync` và Vitest

### 16.1. Các lựa chọn phụ thuộc runner

| Môi trường | Đồng bộ Angular UI | Timer/Promise test | Cảnh báo |
| --- | --- | --- | --- |
| Angular v21+ zoneless, TestBed hiện hành | `await fixture.whenStable()` | `await`/controlled Promise; runner fake timers khi cần | Không dựa vào `NgZone.onStable` làm oracle |
| Angular Zone.js + Jasmine/Karma hoặc setup tương thích | `fixture.whenStable()`, `detectChanges()` khi có chủ đích | Có thể dùng `fakeAsync`/`tick`/`flushMicrotasks` | `fakeAsync` kiểm Zone tasks, không phải HTTP response fake |
| Vitest trong cấu hình mặc định | `await fixture.whenStable()` | Vitest fake timers/`await` | Angular `fakeAsync` API cảnh báo yêu cầu Zone.js và không hỗ trợ trực tiếp runner Vitest |
| Angular + Vitest có patch Zone đặc biệt | Theo cấu hình cụ thể | Cần kiểm tài liệu patch và suite thực | Không suy mặc định có thể dùng `fakeAsync` |

Đến cuối năm 2026, Angular tài liệu zoneless ghi v21+ mặc định không dùng Zone.js, và TestBed cũng ưu tiên chế độ zoneless. Khi test đang bị fail vì thiếu notification, thêm `sleep` không chữa bug; cần dùng Signal/template listener/`markForCheck`/`setInput` đúng nơi.

### 16.2. `fakeAsync/tick` chỉ khi test thật sự kiểm host timer

```ts
// Chỉ dùng với Zone.js và test runner tương thích.
import {
  fakeAsync,
  flushMicrotasks,
  tick
} from '@angular/core/testing';

it('Zone fakeAsync quản lý microtask và timer', fakeAsync(() => {
  let microtaskDone = false;
  let timeoutDone = false;

  Promise.resolve().then(() => {
    microtaskDone = true;
  });

  setTimeout(() => {
    timeoutDone = true;
  }, 20);

  flushMicrotasks();
  expect(microtaskDone).toBeTrue();
  expect(timeoutDone).toBeFalse();

  tick(20);
  expect(timeoutDone).toBeTrue();
}));
```

Đây là kiểm thử **host timer/microtask dưới Zone**, không phải phép thử rằng Angular effect chạy đúng N lượt. Với Vitest mặc định, dùng native async và fake timers của runner thay vì copy đoạn `fakeAsync`.

### 16.3. Vitest fake timers không phải TestScheduler

```ts
// Mẫu minh họa độc lập dành cho Vitest.
import { afterEach, expect, it, vi } from 'vitest';

afterEach(() => {
  vi.useRealTimers();
});

it('test native timer bằng fake timer của runner', async () => {
  vi.useFakeTimers();

  let done = false;
  setTimeout(() => {
    done = true;
  }, 20);

  await vi.advanceTimersByTimeAsync(19);
  expect(done).toBe(false);

  await vi.advanceTimersByTimeAsync(1);
  expect(done).toBe(true);
});
```

Đây là test `setTimeout`, không phải Angular effect/Signal. Không trộn bừa TestScheduler, fakeAsync và Vitest fake timers vào cùng một test vì mỗi cái điều khiển một hàng đợi khác nhau. Trong Vitest + Angular, một số fake timers có thể ảnh hưởng cách Angular scheduling ổn định; phải dùng test harness và config đúng phiên bản hoặc cô lập pure RxJS unit.

### 16.4. Vì sao `whenStable` có thể không bao giờ resolve?

Nếu component đăng ký một công việc được Angular theo dõi mà **không hoàn tất** (tùy Zone hoặc pending task mechanism), `whenStable` có thể chờ vô hạn. Đây là tín hiệu cần xem owner và lifecycle của task, không phải lý do để đổi sang `sleep(300)`. Trong test:

1. Có request HTTP giả chưa `flush`?
2. Có Promise fake chưa resolve?
3. Có polling interval hoặc subscription bị giữ trong cơ chế theo dõi stability?
4. Có Signal/effect liên tục ghi ngược tạo vòng?
5. Có render hook hoặc custom pending task chưa giải phóng?

Nếu cần kiểm trạng thái **loading**, đừng bắt `whenStable` phải đợi network response chưa có; assert state loading đồng bộ khi thích hợp, sau đó `flush` HTTP và đợi render. `whenStable` không phải API “đợi cho mọi tác vụ Internet hoàn thành”.

## 17. Khi nào kiểm số lần gọi là đúng yêu cầu?

Chủ đề của bài **không cấm mọi phép `toHaveBeenCalledTimes`**. Nó yêu cầu phân biệt **sự kiện có hợp đồng** với **lượt chạy nội bộ của framework**.

### 17.1. So sánh hai loại số đếm

| Điều được đếm | Có nên ràng buộc số cụ thể? | Vì sao |
| --- | --- | --- |
| `computed` derivation callback | Thường **không** | Lazy/memoization và số lần consumer đọc là chi tiết tối ưu hóa |
| Angular `effect` callback | Thường **không** | Scheduling/batching/dependency graph có thể thay đổi |
| Số lần DOM được check | Thường **không** | Cơ chế render của Angular, không phải contract UX |
| Số notification `toObservable` từ nhiều `signal.set` | Thường **không** | Coalescing/stabilization có thể bỏ qua state trung gian |
| Số HTTP GET thật mở cho một intent có dedupe requirement | **Có**, nếu được định nghĩa | Network request là resource/side effect ngoài |
| Số command `Save Order` được chấp nhận | **Có**, nếu business policy quy định | Số hành động nghiệp vụ có hệ quả |
| Số listener active cho một widget | **Có**, nếu leak/duplication là requirement | Resource contract |
| Số kết quả đang hiển thị | **Có** | Output người dùng quan sát được |
| Số lần gửi analytics cho mỗi click được chấp nhận | **Có**, khi contract yêu cầu | Dữ liệu external có ý nghĩa |
| Số sự kiện retry xảy ra sau một lỗi | **Có**, nếu retry policy quy định | Network contract, có thể test bằng scheduler |

### 17.2. Ví dụ “một command → một HTTP POST” là nghiệp vụ

```ts
// order.commands.ts — ví dụ contract, không phải backend thật.
export interface OrderReceipt {
  readonly orderId: string;
  readonly accepted: boolean;
}

export interface OrderApi {
  submit(
    commandId: string
  ): Promise<OrderReceipt>;
}

export class OrderCommandService {
  private readonly pending = new Map<
    string,
    Promise<OrderReceipt>
  >();

  constructor(private readonly api: OrderApi) {}

  submitOnce(commandId: string): Promise<OrderReceipt> {
    const existing = this.pending.get(commandId);
    if (existing) return existing;

    const work = this.api.submit(commandId);

    // Demo giữ receipt Promise cho cùng command trong
    // lifetime của service. Production cần eviction/TTL.
    this.pending.set(commandId, work);

    return work;
  }
}
```

```ts
it('cùng commandId chỉ gọi OrderApi một lần', async () => {
  let calls = 0;

  const api: OrderApi = {
    submit: async commandId => {
      calls += 1;
      return {
        orderId: commandId,
        accepted: true
      };
    }
  };

  const service = new OrderCommandService(api);

  const first = service.submitOnce('CMD-1');
  const second = service.submitOnce('CMD-1');

  expect(await first).toEqual({
    orderId: 'CMD-1',
    accepted: true
  });
  expect(await second).toEqual({
    orderId: 'CMD-1',
    accepted: true
  });

  expect(calls).toBe(1);
});
```

Ở đây `calls===1` là **requirement của một API adapter**: với cùng command ID không phát hai request từ service. Nó không có quan hệ bắt buộc với số lần Angular render hay effect chạy.

**Giới hạn an toàn:** client-side dedup không thay thế **backend idempotency**, vì request có thể đã được gửi trước khi tab reload hoặc mạng retry. Không khẳng định test này chứng minh transaction exactly-once trên server. Map giữ Promise vĩnh viễn có thể tăng memory; production phải có eviction và xử lý kết quả lỗi theo policy.

### 17.3. Nếu cần kiểm performance, lập một suite riêng

Khi sản phẩm có mục tiêu “tính toán lọc 10.000 sản phẩm trong dưới X ms”, hãy làm benchmark có dữ liệu đủ lớn, môi trường chạy xác định và phương pháp đo rõ. Unit test state correctness vẫn kiểm output; không khóa `computed` vào đúng một lượt run vì thêm consumer khác có thể làm số lần đọc khác mà UX vẫn đúng.

## 18. SignalStore và NgRx Store: cùng nguyên tắc kiểm đầu ra

SignalStore cũng là một injectable store với Signals; NgRx Store có action/reducer/selector. Cả hai có thể phối hợp Effects/RxJS, nhưng unit tests về **kết quả state** vẫn không nên phụ thuộc số lần Angular chạy `computed/effect`.

### 18.1. SignalStore đơn giản, test qua public methods

```ts
// catalog-ui.store.ts
import { computed } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';

export interface CatalogUiState {
  readonly selectedProductId: string | null;
  readonly onlyAvailable: boolean;
}

export const CatalogUiStore = signalStore(
  withState<CatalogUiState>({
    selectedProductId: null,
    onlyAvailable: false
  }),

  withComputed(({ selectedProductId }) => ({
    hasSelection: computed(
      () => selectedProductId() !== null
    )
  })),

  withMethods(store => ({
    selectProduct(id: string | null): void {
      patchState(store, {
        selectedProductId: id
      });
    },

    setOnlyAvailable(value: boolean): void {
      patchState(store, {
        onlyAvailable: value
      });
    }
  }))
);
```

```ts
// catalog-ui.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { CatalogUiStore } from './catalog-ui.store';

it('method cập nhật state và computed theo lựa chọn', () => {
  TestBed.configureTestingModule({
    providers: [CatalogUiStore]
  });

  const store = TestBed.inject(CatalogUiStore);

  expect(store.hasSelection()).toBeFalse();

  store.selectProduct('P-101');
  store.setOnlyAvailable(true);

  expect(store.selectedProductId()).toBe('P-101');
  expect(store.onlyAvailable()).toBeTrue();
  expect(store.hasSelection()).toBeTrue();

  store.selectProduct(null);

  expect(store.hasSelection()).toBeFalse();
});
```

Không đếm `withComputed` projector đã chạy bao nhiêu lần. Đoạn ví dụ này không có Effect/HTTP, nên không cần `sleep` hoặc fake timers. Khi SignalStore có `rxMethod` để gọi API, kiểm HTTP/teardown qua fake API hoặc `HttpTestingController`; không dựa vào số lần component CD.

### 18.2. NgRx reducer thuần: assertion trên state transitions

```ts
// selection.reducer.ts
import {
  createActionGroup,
  createReducer,
  on,
  props
} from '@ngrx/store';

export interface SelectionState {
  readonly selectedProductId: string | null;
  readonly onlyAvailable: boolean;
}

export const SelectionActions = createActionGroup({
  source: 'Catalog Selection',
  events: {
    'Product Selected': props<{ id: string | null }>(),
    'Availability Filter Changed':
      props<{ enabled: boolean }>()
  }
});

export const initialSelection: SelectionState = {
  selectedProductId: null,
  onlyAvailable: false
};

export const selectionReducer = createReducer(
  initialSelection,
  on(
    SelectionActions.productSelected,
    (state, { id }) => ({
      ...state,
      selectedProductId: id
    })
  ),
  on(
    SelectionActions.availabilityFilterChanged,
    (state, { enabled }) => ({
      ...state,
      onlyAvailable: enabled
    })
  )
);
```

```ts
it('hai actions tạo state cuối đúng ý định', () => {
  const selected = selectionReducer(
    initialSelection,
    SelectionActions.productSelected({
      id: 'P-303'
    })
  );

  const filtered = selectionReducer(
    selected,
    SelectionActions.availabilityFilterChanged({
      enabled: true
    })
  );

  expect(filtered).toEqual({
    selectedProductId: 'P-303',
    onlyAvailable: true
  });
  expect(initialSelection).toEqual({
    selectedProductId: null,
    onlyAvailable: false
  });
});
```

Pure reducer test không cần TestBed, timing hoặc fixture. Với async NgRx Effect, có thể mock Actions/HTTP, kiểm outcome action và reducer guard theo `requestId/scope/generation`; nếu chỉ quan tâm state cuối sau event, không assert Effect class đã “tick” đúng N lần.

### 18.3. Selector/SignalStore derived là projection, không phải event producer

NgRx `createSelector` memoized và SignalStore `withComputed` đều phục vụ **derived state**. Không phát analytics hoặc gửi HTTP trong projector để rồi test số lần projector chạy. Nếu cần event có ý nghĩa, đặt tại action/method/Effect owner. Nếu cần side effect synchronization, dùng một cổng ngoài có cleanup với lifecycle rõ.

### 18.4. Component local state khác global Store lifetime

Một SignalStore provide ở component bị destroy theo component injector. NgRx Store root hoặc root service có thể sống xuyên điều hướng. Test component destroy **không đủ chứng minh** root cache đã reset khi logout; cần test **session reset và stale outcome guard** tại chủ sở hữu state. Cùng ID sản phẩm dưới user A và user B không có nghĩa kết quả private có thể chia sẻ.

## 19. Time-based RxJS: dùng TestScheduler, không `sleep`

Một form có debounce 300 ms là **contract thời gian của operator**. Ở đây số mili giây được kiểm bởi virtual scheduler, không phải đồng hồ máy.

### 19.1. Hàm pipeline được tách khỏi Angular component

```ts
// search-terms.ts
import {
  Observable,
  SchedulerLike,
  asyncScheduler,
  debounceTime,
  distinctUntilChanged,
  map
} from 'rxjs';

export function debouncedSearchTerms(
  typed$: Observable<string>,
  scheduler: SchedulerLike = asyncScheduler
): Observable<string> {
  return typed$.pipe(
    map(value => value.trim().toLocaleLowerCase('vi')),
    debounceTime(300, scheduler),
    distinctUntilChanged()
  );
}
```

### 19.2. Marble test không đợi 300 ms thật

```ts
// search-terms.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { debouncedSearchTerms } from './search-terms';

it('debounce chỉ phát query cuối', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({ hot, expectObservable }) => {
    // Dùng virtual frames: a ở 0, b ở 100,
    // c ở 200, complete ở 550.
    const typed$ = hot(
      'a 99ms b 99ms c 349ms |',
      {
        a: ' a ',
        b: ' an ',
        c: ' angular '
      }
    );

    const result$ = debouncedSearchTerms(
      typed$, scheduler
    );

    // c tới frame 200 và debounce phát frame 500.
    expectObservable(result$).toBe(
      '500ms x 49ms |',
      { x: 'angular' }
    );
  });
});
```

Đây là **ví dụ marble RxJS**: `debounceTime` dùng scheduler được inject, nên virtual frames có thể kiểm thời điểm cuối một cách đồng bộ. `TestScheduler` **không tự ảo hóa** Promise microtasks, Angular effect synchronization, HTTP hoặc DOM; khi pipeline chuyển qua `from(Promise)`, cần test adapter riêng.

### 19.3. Đặt debounce trước `switchMap` có semantics cần hiểu

Nếu query A tạo GET, user gõ B rồi debounce chờ 300 ms, GET A thường chỉ bị `switchMap` hủy khi **B đã qua debounce**, không nhất thiết ngay lúc phím B được nhập. Nếu yêu cầu “ngừng GET ngay khi user bắt đầu chỉnh query”, cần một luồng cancel riêng hoặc refactor controller; test nên assert subscription teardown tại thời điểm **policy quy định**, không chỉ kiểm final rows.

### 19.4. Test HTTP không cần chạy chung virtual scheduler

Test `HttpTestingController` mục 14 điều khiển GET bằng `req.flush`. Marble test mục 19 điều khiển debounce. Đây là **hai ownership boundaries**: gộp tất cả vào một test dùng `sleep(500)` vừa chậm vừa khó xác định lỗi ở đâu.

### 19.5. Khi dùng fake timers của runner

Một số dự án cần test native `setTimeout` hoặc Angular form debounce trong integration. Khi đó dùng fake timers tương thích runner. Nhưng nếu Angular scheduling trong cùng test bị ảnh hưởng bởi timer mocks, test có thể khó ổn định; nên kiểm debounce bằng pure TestScheduler rồi kiểm UI/HTTP không có debounce ở một test khác khi có thể. Fake timers không thay thế `whenStable` cho mọi update của Angular.

## 20. Các nguồn flaky test và cách tìm nguyên nhân

### 20.1. Trạng thái toàn cục không được reset

Một TestBed suite dùng root service state, spy singleton hoặc `localStorage` chung có thể ảnh hưởng test kế tiếp. Biện pháp: tạo fake provider mỗi test, `fixture.destroy()`/TestBed teardown đúng runner, clear các key test sở hữu, không mutate shared module-level fixture. Không cleanup file/bộ nhớ của môi trường thật bừa bãi.

### 20.2. Một subscription bị bỏ quên

`toObservable` hoặc RxJS `subscribe()` trong component/service có thể sống sau khi test kết thúc nếu không gắn `DestroyRef`/`takeUntilDestroyed` hoặc cleanup. Dấu hiệu: callback của test A chạy trong test B. Biện pháp: giữ `Subscription`, ngắt sau test; kiểm behavior sau destroy.

### 20.3. Tự gọi `fixture.detectChanges()` quá nhiều

Nếu test chỉ pass khi ép CD ba lần liên tiếp, có thể app thiếu notification. Biện pháp: dùng Signal/template listener/`markForCheck`/`setInput`; `await fixture.whenStable()` để Angular tự đồng bộ. `detectChanges` vẫn có chỗ dùng, nhưng không phải công cụ che race.

### 20.4. Assert ngay sau `signal.set` đối với DOM/effect

`signal.set` đổi state đồng bộ nhưng DOM/effect có scheduling. Biện pháp: đọc `signal()` ngay nếu test unit state; đợi `fixture.whenStable()` nếu test template/effect được Angular theo dõi.

### 20.5. Assert số lượt effect chạy

Một thay đổi equality, computed lazy hoặc gộp updates sẽ làm count khác dù external behavior đúng. Biện pháp: assert value ở port, DOM hoặc side effect quan trọng; nếu sự kiện phải emit mỗi click, gắn event vào handler/command, không phát từ effect quan sát trạng thái.

### 20.6. Real network và real sleep trong unit

Network jitter, DNS, CORS, browser throttling làm test không tất định. Biện pháp: `HttpTestingController`, fake adapter, deferred Promise và TestScheduler. Real E2E/network kiểm riêng với retry/timeouts minh bạch, không che bằng sleep nhiều giây.

### 20.7. Promise chưa được resolve/reject

Một `await` trên pending Promise khiến test treo; `whenStable` có thể cũng không giải được. Biện pháp: controlled Promise và explicit resolve/reject; quản lý errors/unhandled rejection; đặt test timeout ở runner và business timeout ở source khi phù hợp.

### 20.8. Timer fake không reset

Bật `vi.useFakeTimers`/`jest.useFakeTimers` rồi không `useRealTimers` có thể ảnh hưởng Angular test tiếp theo. Biện pháp: cleanup trong `afterEach`, không trộn nhiều fake schedulers nếu chưa hiểu owner.

### 20.9. Branch của `computed` thay đổi dependency động

Test spy đo “đã đọc signal X đúng hai lượt” có thể fail khi thêm `@if`/consumer. Biện pháp: kiểm output ở từng branch với dữ liệu khác nhau như mục 6.

### 20.10. Mutation object bên trong Signal

`state().items.push(...)` có thể thay dữ liệu nhưng không notify. Biện pháp: immutable update và test DOM/reactivity, không chỉ đọc object reference đã mutate.

### 20.11. Thời gian UTC/locale/format không được inject

Date/time formatting theo locale và test runner timezone có thể làm assertion string fail. Biện pháp: inject clock/locale, dùng dữ liệu/timezone cố định; không xem `TestScheduler.frame` là UTC timestamp.

### 20.12. Browser animation hoặc render hook không được kiểm soát

`afterNextRender`, `afterRenderEffect`, canvas, ResizeObserver, requestAnimationFrame có lifecycle/host riêng. Biện pháp: mock DOM port hoặc test browser harness thực; không mặc định `whenStable`/TestScheduler sẽ flush toàn bộ native animation queue.

### 20.13. Auth/session thay đổi nhưng cache shared không reset

Một component test có thể đúng sau logout, nhưng root Store vẫn còn private results của user A. Biện pháp: test một owner cấp root với reset, correlation guard và backend authorization. Không đếm effect callback để kết luận cache đã sạch.

### 20.14. Assertion gắn vào internals của Angular

Test gọi private lifecycle hook, kiểm field do compiler sinh hoặc đếm Render cycles sẽ giòn theo version. Biện pháp: ưu tiên public input/output, DOM, Signals public, methods và observable effects. Instrumentation nội bộ chỉ dành cho diagnostic/performance có mục tiêu.

### 20.15. Không phân biệt “notified” với “data đã được chấp nhận”

Một HTTP response từ A có thể tới sau B nhưng reducer từ chối đúng. Test nên kiểm **state cuối và stale guard**, không yêu cầu “A tuyệt đối không được tồn tại trên network” nếu producer có giới hạn cancellation. Client cancellation và state acceptance là hai hợp đồng bổ sung.

## 21. Bài thực hành: test kết quả cuối thay vì đếm nội bộ

Hãy sử dụng các code examples `CatalogFilters`, `StockBoardComponent`, `ThemePanelComponent`, `ProductPricePanelComponent`, `ProductSearchComponent` và `LatestLookup` đã được định nghĩa ở các mục trước. Bài có **sáu ca độc lập** nhằm kiểm đúng owner; đừng gộp tất cả thành một test có hàng chục sleep.

### 21.1. Dữ kiện chung

| Sản phẩm | ID | Giá (VND) | Stock |
| --- | --- | ---: | ---: |
| Angular Signals | P-101 | 180.000 | 5 |
| RxJS Operators | P-202 | 230.000 | 0 |
| NgRx Patterns | P-303 | 260.000 | 2 |

Một phiên đăng nhập giả thuộc **ACCOUNT-A/TENANT-1**, `generation=3`; logout đổi sang `generation=4`; login B/T1 sử dụng `generation=5`. Đây là metadata minh họa để kiểm stale response, không phải credentials.

### 21.2. Ca A — Computed, filter, sort

| Mốc | Thao tác |
| --- | --- |
| A0 | Tạo `CatalogFilters` mặc định: `showInStock=false`, `sortMode='name'` |
| A1 | `showInStock.set(true)` |
| A2 | `sortMode.set('priceDesc')` |
| A3 | `replaceProducts([P-202,P-303])`, giữ lọc chỉ còn hàng |

Câu hỏi:

1. A0 có bao nhiêu sản phẩm, ID theo thứ tự nào, tổng giá hiển thị bao nhiêu VND?
2. A1 còn những sản phẩm nào và tổng giá bao nhiêu?
3. A2 có làm thay tổng giá không? Thứ tự mới là gì?
4. A3 còn những sản phẩm nào? Vì sao P-202 bị loại?
5. Bạn có cần `TestBed`, `whenStable` hoặc `sleep(100)` cho model thuần này không?
6. Vì sao test `toHaveBeenCalledTimes` trên hàm bên trong `computed` không phải lời giải cho các câu trên?

### 21.3. Ca B — DOM và ba lần đổi theme nhanh

| Mốc | Thao tác |
| --- | --- |
| B0 | Tạo fixture `StockBoardComponent`, đợi Angular stable |
| B1 | Bật showInStock |
| B2 | Click nút “Giá giảm dần” |
| B3 | Đợi fixture stable và kiểm các `li[data-id]` |
| B4 | Tạo `ThemePanelComponent` với fake `ThemePort` |
| B5 | Gọi `choose('dark')`, `choose('light')`, `choose('dark')` trong một turn |
| B6 | Đợi fixture stable rồi đọc DOM và giá trị cuối mà port đã nhận |

Câu hỏi:

7. B3, DOM có những ID nào và theo thứ tự nào?
8. B6, port áp dụng theme nào cuối cùng?
9. Có nên assert `effect` chạy chính xác ba lần hay không? Nếu team **thật sự** yêu cầu mỗi click phát một analytics event, đặt event ở đâu?
10. Nếu một test thay Signal rồi `sleep(20)` trước khi đọc DOM, sửa thế nào?
11. Nếu input đến từ parent, nên dùng `setInput` hay gán trực tiếp property trong test OnPush?

### 21.4. Ca C — Cleanup listener theo sản phẩm

| Mốc | Thao tác |
| --- | --- |
| C0 | Tạo `ProductPricePanelComponent`, đợi stable; đang chọn P-101 |
| C1 | `feed.publish('P-101',180_000)` |
| C2 | `chooseProduct('P-202')`, đợi stable |
| C3 | `feed.publish('P-101',190_000)` |
| C4 | `feed.publish('P-202',230_000)` |
| C5 | `fixture.destroy()`, rồi `feed.publish('P-202',250_000)` |

Câu hỏi:

12. Giá sau C1, C2, C3, C4 và C5 lần lượt là gì?
13. Một test “effect đã chạy hai lần” có chứng minh listener cũ được hủy chưa?
14. Nếu SDK phát callback P-101 **ngay giữa** `chooseProduct` và lần effect rerun, guard nào ngăn stale price?

### 21.5. Ca D — HTTP A/B và session switch

| Mốc | Thao tác |
| --- | --- |
| D0 | Component search tạo, `vm.kind='idle'` |
| D1 | User search `angular` → HTTP A pending |
| D2 | User search `rxjs` → HTTP B pending, A bị unsubscribe |
| D3 | B trả P-202 RxJS Operators |
| D4 | Một nguồn khác gửi outcome A vào root Store (không phải cùng HttpTestingController request đã hủy) |
| D5 | Auth logout A/gen3, clear private state; login B/gen5 |
| D6 | Một outcome cũ A/gen3 tới sau login B |

Câu hỏi:

15. D2, `reqA.cancelled` phải là gì?
16. D3, `vm.kind`, query và sản phẩm hiển thị phải là gì?
17. Có thể gọi `reqA.flush` sau khi cancel để giả lập response D4 hay không? Test D4 ở tầng nào?
18. Root reducer phải so những metadata nào để bỏ D4/D6? Nếu không có root Store mà chỉ có `switchMap` trong view, tầng nào đã chặn A?
19. Client unsubscribe có chứng minh server đã dừng xử lý không?

### 21.6. Ca E — Bridge Signals/RxJS và Promise

| Mốc | Thao tác |
| --- | --- |
| E0 | Một `count = signal(0)` được chuyển thành `toObservable(count)` trong Angular component |
| E1 | `count.set(1); count.set(2); count.set(3)` cùng một turn |
| E2 | Đợi Angular ổn định |
| E3 | `LatestLookup.load(promiseA)` rồi `load(promiseB)` |
| E4 | Resolve B với `'P-202'` |
| E5 | Resolve A với `'P-101'` |

Câu hỏi:

20. E2, giá trị cuối nào phải có trong Signal và Observable? Có bắt buộc mọi observer nhận đủ `[0,1,2,3]` không?
21. E4–E5, `LatestLookup.result()` cuối cùng là gì? Cần bao nhiêu `sleep`?
22. Nếu muốn mỗi thay đổi giá trị là một **event phải được xử lý**, có nên dùng `toObservable(signal)` làm event log bắt buộc không?
23. Tại sao không dùng `fixture.whenStable()` để chờ một Promise bên ngoài Angular chưa được fake/resolve?

### 21.7. Ca F — Debounce, test runner và hợp đồng số lượt

Một input RxJS có `debounceTime(300)`. User nhập ba từ khóa tại frame 0, 100 và 200; dừng nhập. Một command `submitOnce('CMD-1')` được gọi hai lần.

Câu hỏi:

24. Query cuối qua debounce ở frame nào nếu tính virtual frames trong `TestScheduler.run`?
25. Công cụ phù hợp để test `debounceTime` mà không chờ 300 ms thật là gì?
26. Có nên dùng Angular `fakeAsync` trong môi trường Vitest zoneless mặc định không?
27. Trường hợp `submitOnce('CMD-1')`, có nên assert adapter được gọi một lần không? Vì sao khác đếm lần `effect`?
28. Nếu `Date.now()` được gọi trong reducer để tạo timestamp, có được coi đó là virtual time của TestScheduler không?
29. Nếu business cần “sau logout, không được hiện hàng private của A”, chọn các assertions state/DOM nào thay vì chạy `sleep(100)`?

### 21.8. Yêu cầu bài nộp

Viết tối thiểu:

- 1 test pure `CatalogFilters` kiểm đúng IDs và tổng giá sau A2.
- 1 test Angular DOM dùng `fixture.whenStable()` và sự kiện click.
- 1 test effect port kiểm **theme cuối**, không kiểm callback run count.
- 1 test cleanup chứng minh event P-101 không làm đổi giá sau khi đã chọn P-202.
- 1 test `HttpTestingController` chứng minh A cancel/B success.
- 1 test deferred Promise B thắng A.
- 1 test marble debounce theo virtual time.
- 1 test root guard/session reset nếu có shared Store.

Không cần sinh file dự án hay chạy backend thật để giải về mặt lý thuyết; dùng code ví dụ đã cung cấp ở các mục trước.

## 22. Đáp án và giải thích theo từng ca

### 22.1. Đáp án ca A — Computed

| Mốc | IDs theo thứ tự | Count | Tổng giá hiển thị |
| --- | --- | ---: | ---: |
| A0 | P-101, P-303, P-202 | 3 | 670.000 VND |
| A1 | P-101, P-303 | 2 | 440.000 VND |
| A2 | P-303, P-101 | 2 | 440.000 VND |
| A3 | P-303 | 1 | 260.000 VND |

A0 theo **tên**: Angular, NgRx, RxJS. A1 loại P-202 vì stock=0. A2 chỉ thay thứ tự, không thay tập giá. A3 thay nguồn thành P-202/P-303, giữ lọc stock nên chỉ còn P-303. Các phép tính: 180.000 + 230.000 + 260.000 = **670.000 VND**; 180.000 + 260.000 = **440.000 VND**. Đây không phải giá giao dịch authoritative.

Không cần TestBed/sleep vì `computed` được đọc đồng bộ. Test theo output; không đếm nội bộ.

### 22.2. Đáp án ca B — DOM và theme

B3 DOM phải có IDs `['P-303','P-101']`. Test phải đợi Angular đồng bộ Signal và template bằng `await fixture.whenStable()` trong môi trường phù hợp. B6 theme cuối là **dark** trong Signal, DOM và external port.

Không có yêu cầu effect callback chạy đúng 3 lượt. Ba `choose` trong một turn có thể dẫn đến những lịch thực thi effect khác nhau theo batching, nhưng external state cuối vẫn phải dark. Nếu cần **mỗi click** thành analytics event, phát event từ handler/command và kiểm ba **business events** riêng, có ID/ownership rõ.

Input của component OnPush nên dùng `componentRef.setInput`; một property gán trực tiếp có thể không tạo notification đúng như parent binding.

### 22.3. Đáp án ca C — Teardown

| Mốc | `lastPriceVnd()` | Lý do |
| --- | ---: | --- |
| C0 | null | Chưa có price event |
| C1 | 180.000 | Listener P-101 nhận event |
| C2 | null | Handler đổi product reset giá cũ |
| C3 | null | Listener P-101 đã cleanup; callback cũ nếu lọt cũng có guard ID |
| C4 | 230.000 | Listener mới của P-202 nhận event |
| C5 | 230.000 | Component destroy hủy listener; event sau destroy bị bỏ |

`onCleanup` quản lý unregister khi dependency đổi hoặc owner destroy. Test đúng là quan sát **không có price stale**, không phải đo số lần effect chạy. Guard `if (this.productId() !== id) return` còn bảo vệ khoảng thời gian hẹp giữa thay Signal và effect synchronization.

### 22.4. Đáp án ca D — HTTP và auth

- D2: `reqA.cancelled===true` theo `switchMap`.
- D3: `vm.kind='success'`, `query='rxjs'`, rows chứa P-202.
- D4: Không dùng `reqA.flush` trên một test request đã cancel để giả “nguồn khác”; thay vào đó **dispatch outcome A trực tiếp vào reducer** hoặc gọi pure guard test. Test kiểm nó bị từ chối.
- D6: Reducer/root owner so **requestId, queryKey, scopeKey, generation**, và đã clear private data khi session đổi.
- Nếu chỉ có một `switchMap` view-local và không có shared mutable state/producer khác, cancelled subscription đã chặn notification A vào cùng consumer; nhưng backend vẫn xử lý request độc lập và authz vẫn phải enforced server-side.
- `HttpTestingController` không chứng minh server rollback/stop. Với POST/PATCH cần backend idempotency/transaction.

### 22.5. Đáp án ca E — Signal/RxJS và Promise

E2: `count()===3`, giá trị cuối quan sát từ `count$` sau stabilization là **3**. Không yêu cầu Observable emit đủ 0, 1, 2, 3; `toObservable` có thể coalesce các update. Một Signal là **state snapshot**, không phải event ledger.

E4 B resolve P-202 và ghi kết quả; E5 A resolve muộn nhưng `LatestLookup` guard request ID nên bỏ. Kết quả cuối **P-202**. Test dùng deferred Promise/`await taskA/taskB`, **không cần sleep**.

Nếu business yêu cầu xử lý **mỗi lần nhấn nút**, dùng Subject/command/action stream rõ. `whenStable` không tự resolve mọi Promise SDK bên ngoài chưa được test điều khiển.

### 22.6. Đáp án ca F — Virtual time và số lượt có hợp đồng

Với input ở frames 0, 100, 200, `debounceTime(300)` phát query cuối ở **frame 500**. Dùng `TestScheduler.run` và fake hot input, không cần chờ 300 ms thật. Angular `fakeAsync` yêu cầu Zone.js; với Vitest zoneless mặc định không phải lựa chọn trực tiếp.

`submitOnce('CMD-1')` có hợp đồng dedupe **một request per commandId** nên test API calls===1 là đúng. Nó khác `effectSpy` calls===N vì API calls là external behavior/contract, effect callback count không được cam kết.

`Date.now()` không được tự ảo hóa bởi TestScheduler, và reducer nên thuần. Nếu cần thời gian nghiệp vụ, inject fake clock/đưa timestamp qua action. Sau logout, assert shared state xóa dữ liệu A, UI không có P-101/P-202 private từ A và outcome có metadata A/gen3 bị từ chối khi B/gen5 active; không dùng sleep.

### 22.7. Gợi ý test bộ lọc pure và UI — đối chiếu bằng assertions ngắn

```ts
// Pure Signals:
const filters = new CatalogFilters();
filters.showInStock.set(true);
filters.sortMode.set('priceDesc');

expect(filters.ids()).toEqual(['P-303', 'P-101']);
expect(filters.totalShownVnd()).toBe(440_000);

// Angular integration:
// fixture.componentInstance.filters.showInStock.set(true);
// click sort button như mục 8;
// await fixture.whenStable();
// expect(displayedIds).toEqual(['P-303', 'P-101']);

// External side effect:
// themePanel.choose('dark');
// await fixture.whenStable();
// expect(themePortValues.at(-1)).toBe('dark');

// Cleanup:
// pricePanel.chooseProduct('P-202');
// await fixture.whenStable();
// feed.publish('P-101', 190_000);
// expect(pricePanel.lastPriceVnd()).toBeNull();

// HTTP:
// panel.search('angular'); const reqA = http.expectOne(...);
// panel.search('rxjs');
// expect(reqA.cancelled).toBeTrue();
// http.expectOne(...).flush(rowsB);
// await fixture.whenStable();
// expect(displayedIds).toEqual(['P-202']);
```

Các dòng có dấu `...` là **pseudocode rút gọn tham chiếu**; code test đầy đủ đã có tại mục 8, 10, 11 và 14. Mục đích bảng này là nhớ **oracle**: dữ liệu cuối, side effect có ý nghĩa, cleanup, không phải lịch nội bộ.

### 22.8. Tiêu chí chấm bài

Bài đạt nếu:

1. Không có `sleep` tùy tiện để “đợi Angular”.
2. Có phân biệt pure Signal read và Angular DOM/effect scheduling.
3. Dùng `whenStable` khi update được Angular thông báo; không ép detectChanges để che bug.
4. Không assert số lượt `computed/effect` nếu không có contract bên ngoài.
5. Chứng minh unsubscribe/cleanup bằng behavior.
6. Dùng fake HTTP và Promise được điều khiển khi có I/O.
7. Dùng TestScheduler khi **thời gian của RxJS scheduler** là điều cần chứng minh.
8. Có session guard khi shared state có thể nhận outcome từ nhiều producers.
9. Kiểm đủ dữ kiện P-101/P-202/P-303, tổng 440.000 VND đúng và không suy đây là giá giao dịch.
10. Cleanup fake timers/subscriptions/fixtures để các tests độc lập.

## 23. Bộ quy tắc viết test không flaky

### 23.1. Công thức kiểm thử bốn bước

1. **Arrange:** tạo state/fixture và fake ports có thể điều khiển, xác định owner của mỗi async task.
2. **Act:** phát một input hoặc command có chủ đích, không chèn sleep.
3. **Synchronize:** chỉ đồng bộ đúng tầng — đọc Signal đồng bộ, `await fixture.whenStable()` cho Angular UI, `req.flush` cho HTTP, `deferred.resolve + await` cho Promise, `TestScheduler.run` cho RxJS virtual time.
4. **Assert:** trạng thái/DOM/side effect/cancellation theo business contract; không assert private run count hoặc một lịch thực thi không được cam kết.

### 23.2. Minh họa checklist nhỏ trong code

```ts
// Khung test với flow rõ ràng:
it('kết quả observable đúng sau một user intent', async () => {
  // Arrange
  const fixture = TestBed.createComponent(StockBoardComponent);
  await fixture.whenStable();

  // Act
  fixture.componentInstance.filters.showInStock.set(true);

  // Synchronize Angular
  await fixture.whenStable();

  // Assert public behavior
  const ids = Array.from(
    fixture.nativeElement.querySelectorAll('li[data-id]')
  ).map((node: Element) =>
    node.getAttribute('data-id')
  );

  expect(ids).toEqual(['P-101', 'P-303']);
});
```

Test không biết Angular chạy bao nhiêu effects hoặc change detection passes, và không cần biết. Nếu nó fail, khả năng cao là **observable behavior** sai hoặc nguồn notification thực sự bị thiếu.

### 23.3. Khi output là “không xảy ra”, kiểm thế nào?

Những yêu cầu như “callback A cũ không được ghi” hoặc “không còn listener sau destroy” là **negative assertions**. Không giải bằng `sleep(50)` rồi xem “chưa xảy ra”. Hãy điều khiển nguồn phát sau khi cần chứng minh:

- Trigger `feed.publish('P-101',190_000)` sau switch, assert state **không đổi**.
- Resolve Promise A **sau** khi B đã thành công, assert value vẫn B.
- Dispatch outcome action A **sau** logout/đổi phiên, assert reducer trả state cũ.
- Gọi `reqB.flush` sau A đã cancel, assert DOM chỉ chứa B.
- Gửi event sau `fixture.destroy`, assert adapter không còn tác động.

Một event **chưa phát trong vòng 50 ms** không chứng minh nó sẽ không bao giờ phát; một event test **chủ động phát vào boundary sau khi owner đã cancel** mới kiểm điều kiện hữu ích.

### 23.4. Làm thế nào debug khi `whenStable` không xong?

Không gia tăng timeout một cách mù quáng. Hãy ghi rõ pending dependencies: HTTP chưa flush, Promise chưa resolve, stream chưa complete, poller/interval có owner sai, effect ghi vòng, fake timer scheduling bị giữ. Tách từng source rồi kiểm bằng công cụ tương ứng.

Nếu test runner đã có timeout, báo lỗi với context của request/fixture còn pending; đừng dùng `Promise.race([fixture.whenStable(),sleep(200)])` làm cách chữa correctness. Timeout có thể dùng làm **safeguard** cho suite, không thay test synchronization protocol.

## 24. Những sai lầm thường gặp

### 24.1. Cứ thay Signal rồi ngủ 100 ms

100 ms không phải mốc change detection Angular cam kết. **Sửa:** đọc Signal trực tiếp nếu test state; `whenStable` nếu test DOM/effect.

### 24.2. Đếm lượt chạy `computed` như business rule

`computed` lazy và memoized; nhiều update trước khi đọc có thể chỉ cần một phép tính. **Sửa:** kiểm giá trị derived ở các nhánh dữ liệu.

### 24.3. Đếm lượt effect để xác minh user click

Một effect quan sát state có thể coalesce; không biểu diễn event history. **Sửa:** đặt business event ở handler/command/action source.

### 24.4. Test DOM pass nhờ gọi `detectChanges` năm lần

Có thể che bug thiếu change notification trong zoneless. **Sửa:** dùng Signal/template event/`setInput` và đợi Angular scheduling.

### 24.5. Gán trực tiếp `component.someInput` rồi trách OnPush

Gán property thường không tương đương parent input binding. **Sửa:** `componentRef.setInput`.

### 24.6. Mutate array/object bên trong Signal rồi expect reactivity

Cùng reference có thể không notify. **Sửa:** cập nhật bất biến; test derived/DOM sau thay đổi.

### 24.7. `toObservable` được dùng như event log chính xác

Nhiều `set` nhanh có thể coalesce. **Sửa:** dùng explicit command/events cho mọi sự kiện cần xử lý.

### 24.8. `effect` ghi ngược Signal để copy derived state

Có thể tạo vòng/scheduling khó kiểm và split-brain. **Sửa:** `computed/linkedSignal` cho data derivation, effect chỉ cho external imperative bridge khi cần.

### 24.9. Không gọi `onCleanup` khi đăng ký resource

Listener cũ sống sau đổi ID/destroy. **Sửa:** dùng teardown được trả về và test event stale sau switch/destroy.

### 24.10. Chỉ assert HTTP B success, bỏ kiểm cancellation

B thành công chưa chứng minh A được unsubscribe. **Sửa:** `TestRequest.cancelled` hoặc `expectSubscriptions` ở unit stream.

### 24.11. Gọi `reqA.flush` sau khi A đã cancel

Không phải cách đáng tin để mô phỏng một producer khác phát stale outcome. **Sửa:** test riêng reducer guard với action outcome A.

### 24.12. Dùng `whenStable` để đợi external SDK Promise chưa controlled

Angular có thể không theo dõi task đó, hoặc nó có thể pending vô hạn. **Sửa:** controlled Promise/port và await task cụ thể.

### 24.13. Test thời gian RxJS bằng real sleep

Chậm và flaky. **Sửa:** `TestScheduler.run` cho operator dùng RxJS schedulers; fake timers cho host timers theo runner.

### 24.14. Trộn `fakeAsync` Zone với Vitest zoneless mặc định

Phụ thuộc cấu hình không phù hợp. **Sửa:** phân biệt phiên bản, runner; dùng native async/fixture.whenStable/fake timers có chủ đích.

### 24.15. Nghĩ root service bị destroy khi component đóng

Root state/caches có thể còn. **Sửa:** explicit logout/reset và stale response guards, test owner thật.

### 24.16. Dùng `Date.now` trong reducer rồi chờ TestScheduler điều khiển

Wall clock khác RxJS virtual clock. **Sửa:** inject Clock hoặc đưa timestamp qua action khi cần deterministic.

### 24.17. Assert số lần render thay vì nội dung user thấy

Thêm một consumer/tooltip có thể đổi render count nhưng không đổi UX. **Sửa:** DOM/ARIA/content/screen state assertions.

### 24.18. Spy trên private method hoặc field compiler sinh

Dễ hỏng khi refactor. **Sửa:** fake port và public interface, kiểm output/hành vi resource.

### 24.19. Dùng sleep để “chứng minh không có event”

Không có event trong 50 ms không chứng minh cancel. **Sửa:** phát event stale có chủ đích vào fake sau teardown và assert không tác động.

### 24.20. Coi client test là backend security test

Cả NgRx guards và HttpTestingController đều ở client. **Sửa:** backend authorization, idempotency, transaction và receipt có integration tests riêng.

## 25. Checklist review và tài liệu chính thức

Trước khi chấp nhận một test Signals, rà soát:

- **Đề bài:** Hành vi cần xác minh là state, DOM, Effect port, subscription, HTTP hay transaction?
- **Owner:** Dữ liệu nào là canonical state? Dữ liệu nào chỉ là projection?
- **Sync:** `signal/computed` có thể assert đồng bộ hay cần Angular synchronization?
- **Computed:** Test giá trị theo branch và equality thay vì spy derivation count?
- **Mutability:** Có tránh object/array mutation lồng sâu?
- **Angular UI:** Signal có được template đọc hoặc notification hợp lệ?
- **TestBed:** Có dùng `fixture.whenStable()` khi muốn Angular đồng bộ tự nhiên?
- **Inputs:** Có dùng `componentRef.setInput` cho Angular input?
- **User event:** Có kiểm template handler bằng event thật khi cần?
- **Effect:** Kiểm kết quả external port, không nội bộ callback run count?
- **Cleanup:** Có kiểm event cũ không còn tác động sau đổi dependency/destroy?
- **Batching:** Test có tránh yêu cầu mỗi `set` thành một render/event?
- **RxJS bridge:** `toObservable` được dùng đúng như stream của **state cuối**, không như event ledger?
- **HTTP:** `provideHttpClient` trước `provideHttpClientTesting`, có `expectOne/flush/verify`?
- **Cancellation:** Có test `reqA.cancelled` hoặc `expectSubscriptions` khi nghiệp vụ yêu cầu?
- **Promise:** Có fake/resolve task và `await` rõ, không sleep?
- **Time:** Có dùng `TestScheduler`/fake clock cho thời gian thuộc chúng?
- **Runner:** Angular zoneless/Zone/Vitest được phân biệt, không gọi fakeAsync trái cấu hình?
- **Root state:** Logout/đổi tenant có reset/cancel và guard session?
- **Counts:** Số call nào là business requirement và số nào chỉ là detail của Angular?
- **Stale:** Có test resolve/emit outcome A sau khi B hoặc session mới active?
- **Cleanup suite:** Fake timers/subscriptions/fixture đã cleanup đúng?
- **SSR:** Có kiểm side effect browser-only qua port thay vì truy cập DOM storage trực tiếp?
- **Security:** Tests frontend không được suy thành bảo đảm authorization backend?
- **Stability:** Có tránh `sleep` tùy tiện và tránh phụ thuộc private internals?

### Tài liệu Angular

- [Angular — Signals overview, computed lazy/memoization và equality](https://angular.dev/guide/signals).
- [Angular — Side effects với effect](https://angular.dev/guide/signals/effect).
- [Angular — Zoneless và testing với TestBed](https://angular.dev/guide/zoneless).
- [Angular — Testing component scenarios và whenStable](https://angular.dev/guide/testing/components-scenarios).
- [Angular — Testing utility APIs](https://angular.dev/guide/testing/utility-apis).
- [Angular — input signal](https://angular.dev/guide/components/inputs).
- [Angular — ComponentFixture](https://angular.dev/api/core/testing/ComponentFixture).
- [Angular — TestBed](https://angular.dev/api/core/testing/TestBed).
- [Angular — effect API](https://angular.dev/api/core/effect).
- [Angular — afterNextRender](https://angular.dev/api/core/afterNextRender).
- [Angular — fakeAsync và yêu cầu Zone.js](https://angular.dev/api/core/testing/fakeAsync).
- [Angular — Chuyển sang Vitest](https://angular.dev/guide/testing/migrating-to-vitest).
- [Angular — RxJS interop: toSignal/toObservable](https://angular.dev/ecosystem/rxjs-interop).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).

### Tài liệu RxJS/NgRx

- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing).
- [RxJS — TestScheduler API](https://rxjs.dev/api/testing/TestScheduler).
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime).
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store).
- [NgRx — RxJS integration/rxMethod](https://ngrx.io/guide/signals/rxjs-integration).
- [NgRx — Store testing](https://ngrx.io/guide/store/testing).
- [NgRx — Effects testing](https://ngrx.io/guide/effects/testing).

**Ghi nhớ:** Kiểm thử Signals tốt tập trung vào **giá trị đúng và hành vi quan sát được**, không vào thời gian ngủ tùy tiện hay số lượt chạy nội bộ. `signal/computed` trả state/derived đồng bộ; DOM và `effect` được Angular lên lịch, nên dùng `fixture.whenStable()` khi phù hợp. `toObservable` có thể gộp cập nhật, không phải event log; những command cần xử lý đủ phải có source sự kiện riêng. HTTP, Promise và RxJS timer có **bộ điều khiển kiểm thử khác nhau**: `HttpTestingController`, deferred Promise/`await` và `TestScheduler`. Chỉ ràng buộc **số lần gọi** khi đó thật sự là hợp đồng nghiệp vụ, như số command/request được chấp nhận, không phải số lần framework reevaluate. Khi có đổi query/session, kiểm **kết quả cuối, teardown và stale guard**, thay vì đoán “sau 100 ms chắc đã xong”.
