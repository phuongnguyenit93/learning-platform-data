# Giữ template đơn giản và đưa biến đổi có thể kiểm thử vào mã

> **Chương:** RxJS trong Angular  
> **Module:** ANGULAR_REACTIVE_PROGRAMMING — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong Angular, một template có thể viết nhiều biểu thức: lọc mảng, kiểm tra quyền, ghép chuỗi, đổi đơn vị, gọi phương thức, dùng `AsyncPipe` và kết hợp các điều kiện. Điều đó không có nghĩa template là nơi thích hợp để **tổ chức toàn bộ logic biến đổi dữ liệu**. Khi biểu thức trở nên phức tạp, người đọc khó xác định trạng thái nào là nguồn sự thật, Angular sẽ đánh giá biểu thức bao nhiêu lần và có thể kiểm thử một quyết định nghiệp vụ mà không cần khởi tạo cả component hay DOM hay không.

Chủ đề này tập trung vào một thiết kế có tính thực dụng:

> **Template mô tả điều cần hiển thị và sự kiện người dùng. TypeScript sở hữu việc chuyển dữ liệu thành ViewModel, chính sách bất đồng bộ và các quy tắc có thể kiểm thử.**

Trong module `ANGULAR_REACTIVE_PROGRAMMING`, ta dùng RxJS khi có luồng sự kiện/bất đồng bộ; Signals hoặc NgRx khi cần chủ sở hữu trạng thái phù hợp. Dù chọn công cụ nào, mục tiêu vẫn là **template dễ đọc, logic không bị giấu trong markup, không tạo subscription vô ý, và các chuyển đổi trạng thái có thể được xác minh bằng test**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết khi nào biểu thức trong template đang chứa quá nhiều logic hoặc tạo chi phí không rõ ràng.
2. Thiết kế một `ViewModel` gồm state và dữ liệu hiển thị thay vì nhiều biểu thức rải rác.
3. Dùng `map`, `combineLatest`, `switchMap`, `catchError`, `startWith`, `shareReplay` và các hàm thuần để chuyển dữ liệu trong TypeScript.
4. Chọn `AsyncPipe`, `toSignal`, `computed` hoặc NgRx selector theo chủ sở hữu dữ liệu và vòng đời.
5. Viết template Angular với `@let`, `@if`, `@for`, `@switch` chủ yếu để hiển thị, không gánh nghiệp vụ.
6. Kiểm thử phép biến đổi thuần, lịch phát Observable, hủy request cũ và ánh xạ trạng thái mà không phụ thuộc vào template phức tạp.

## 1. Phân ranh giới giữa template và mã TypeScript

Template Angular rất phù hợp để:

- Hiển thị thuộc tính đã chuẩn bị: `{{ vm.totalLabel }}`, `{{ product.name }}`.
- Rẽ nhánh theo state hiển thị: `@switch (vm.status)`.
- Lặp tập dữ liệu đã chuẩn bị: `@for (item of vm.items; track item.id)`.
- Phát sự kiện: `(click)="reload()"`, `(input)="onSearchChanged(...)"`.
- Áp dụng binding trình bày đơn giản: `[disabled]="!vm.canSubmit"`, `[class.selected]="item.selected"`.

Mã TypeScript thích hợp hơn để:

- Chuẩn hóa, lọc, sắp xếp, nhóm và tính tổng dữ liệu.
- Quyết định quyền thao tác, ngữ nghĩa empty/loading/error/forbidden.
- Kết hợp route, form, HTTP và state từ nhiều nguồn.
- Điều khiển request đồng thời, hủy request cũ, retry phù hợp và vòng đời.
- Chuyển kết quả domain thành dữ liệu **đã sẵn sàng để trình bày**.

Đây **không** phải lệnh cấm mọi biểu thức trong template. Phép nối class CSS đơn giản hoặc đọc một field của object là bình thường. Ranh giới quan trọng là: **nếu biểu thức quyết định nghiệp vụ, lặp lại ở nhiều nơi hoặc cần test riêng, hãy đưa nó vào một hàm thuần, computed/selector hoặc RxJS pipeline**.

### 1.1. Anti-pattern: một dòng template làm quá nhiều việc

~~~html
<!-- Minh họa anti-pattern: nhiều tính toán/điều kiện trong template. -->
<p>
  Tổng:
  {{ products
      .filter(p => p.active && p.price > 0)
      .reduce((sum, p) => sum + p.price * p.quantity, 0) }}
</p>
<button
  [disabled]="cart.length === 0 ||
              !user?.permissions?.includes('checkout') ||
              cart.some(item => item.quantity < 1)">
  Thanh toán
</button>
~~~

Đoạn này có các vấn đề:

1. **Nghiệp vụ bị rải trong markup.** Điều kiện sản phẩm hợp lệ hay quyền checkout không còn tên rõ ràng để reuse và test.
2. **Phép tính có thể bị đánh giá nhiều lần.** Angular đánh giá các expression trong quá trình change detection; `filter`/`reduce` tạo công việc mỗi lần được đánh giá, không tự memoize chỉ vì biểu thức nằm trong interpolation.
3. **Khó thiết kế trạng thái nhất quán.** Nếu còn loading, sản phẩm chưa tải xong có thể bị hiểu là mảng trống và disabled button vì sai lý do.
4. **Khó kiểm thử.** Để kiểm tra quy tắc tính tổng có thể phải dựng fixture/template, trong khi bản chất đó chỉ là phép biến đổi dữ liệu.
5. **Nguy cơ nhân bản logic.** Nếu hiển thị tổng ở header và footer, hai nơi có thể vô tình dùng các tiêu chí lọc khác nhau.

Cú pháp minh họa trên cũng dễ gây lỗi template tùy trình phân tích expression của phiên bản Angular. Thay vì cố “nhồi” thêm cú pháp JS vào HTML, hãy thiết kế dữ liệu hiển thị trước.

### 1.2. Mục tiêu: một ViewModel dễ đọc

~~~ts
interface CartViewModel {
  validItems: CartItemView[];
  subtotal: number;
  subtotalText: string;
  canCheckout: boolean;
  message: string | null;
}
~~~

~~~html
<p>Tổng: {{ vm.subtotalText }}</p>
<button type="button" [disabled]="!vm.canCheckout">
  Thanh toán
</button>
@if (vm.message) {
  <p role="status">{{ vm.message }}</p>
}
~~~

Template trên chỉ quyết định **cách đặt ViewModel lên giao diện**. Quy tắc tạo `validItems`, `subtotal`, `canCheckout` được đặt ở TypeScript có tên, đầu vào và đầu ra rõ ràng.

## 2. Dùng hàm thuần để chuyển domain data thành ViewModel

**Hàm thuần** là điểm bắt đầu tốt nhất cho logic chỉ cần đầu vào đồng bộ. Hàm không gọi HTTP, không tự cập nhật Signal, không đọc biến global thay đổi ngầm và không làm thay đổi dữ liệu đầu vào.

### 2.1. Thiết kế domain và display model

~~~ts
interface CartItem {
  id: string;
  name: string;
  unitPrice: number;
  quantity: number;
  active: boolean;
}

interface UserPermissions {
  canCheckout: boolean;
}

interface CartItemView {
  id: string;
  label: string;
  lineTotal: number;
}

interface CartViewModel {
  items: CartItemView[];
  subtotal: number;
  subtotalText: string;
  canCheckout: boolean;
  message: string | null;
}

function buildCartViewModel(
  items: readonly CartItem[],
  user: UserPermissions,
  formatAmount: (amount: number) => string
): CartViewModel {
  const validItems = items.filter(item =>
    item.active &&
    Number.isFinite(item.unitPrice) &&
    item.unitPrice >= 0 &&
    Number.isInteger(item.quantity) &&
    item.quantity > 0
  );

  const displayItems = validItems.map(item => ({
    id: item.id,
    label: item.name + ' × ' + item.quantity,
    lineTotal: item.unitPrice * item.quantity
  }));

  const subtotal = displayItems.reduce(
    (total, item) => total + item.lineTotal,
    0
  );

  const canCheckout = user.canCheckout && displayItems.length > 0;

  return {
    items: displayItems,
    subtotal,
    subtotalText: formatAmount(subtotal),
    canCheckout,
    message: !user.canCheckout
      ? 'Tài khoản không có quyền thanh toán.'
      : displayItems.length === 0
        ? 'Chưa có sản phẩm hợp lệ trong giỏ hàng.'
        : null
  };
}
~~~

Trong ví dụ, `formatAmount` được truyền như một dependency thuần để test dễ kiểm soát. Một ứng dụng thực tế cần bổ sung quy tắc làm tròn tiền, thuế, khuyến mãi, đơn vị tiền tệ và giới hạn số lượng theo nghiệp vụ. **Không dùng số thực JavaScript trực tiếp cho tính toán tiền nhạy cảm** nếu yêu cầu phải chính xác tuyệt đối; có thể dùng đơn vị nhỏ nhất (ví dụ số nguyên đồng) hoặc thư viện decimal được phê duyệt.

### 2.2. Unit test hàm thuần không cần Angular

~~~ts
describe('buildCartViewModel', () => {
  const money = (amount: number) => amount + ' đ';

  it('tính subtotal từ item hợp lệ', () => {
    const vm = buildCartViewModel(
      [
        {
          id: 'A', name: 'Sách', unitPrice: 100,
          quantity: 2, active: true
        },
        {
          id: 'B', name: 'Ẩn', unitPrice: 50,
          quantity: 3, active: false
        }
      ],
      { canCheckout: true },
      money
    );

    expect(vm.subtotal).toBe(200);
    expect(vm.subtotalText).toBe('200 đ');
    expect(vm.items.map(item => item.id)).toEqual(['A']);
    expect(vm.canCheckout).toBeTrue();
  });

  it('không cho thanh toán khi người dùng thiếu quyền', () => {
    const vm = buildCartViewModel(
      [{
        id: 'A', name: 'Sách', unitPrice: 100,
        quantity: 1, active: true
      }],
      { canCheckout: false },
      money
    );

    expect(vm.canCheckout).toBeFalse();
    expect(vm.message).toContain('không có quyền');
  });

  it('không thay đổi mảng đầu vào', () => {
    const items: CartItem[] = [{
      id: 'A', name: 'Sách', unitPrice: 100,
      quantity: 1, active: true
    }];
    const before = JSON.stringify(items);

    buildCartViewModel(items, { canCheckout: true }, money);

    expect(JSON.stringify(items)).toBe(before);
  });
});
~~~

Đây là lợi ích thực tế nhất của việc đưa biến đổi ra khỏi template: test chỉ cần **đầu vào và đầu ra**, không cần render DOM hoặc giả lập toàn bộ service HTTP.

### 2.3. Tránh đột biến và đặt tên theo ngữ nghĩa

~~~ts
// Dễ gây side effect ngoài dự kiến nếu items dùng chung nơi khác:
const sorted = items.sort((a, b) => a.name.localeCompare(b.name));

// Tạo mảng mới, giữ domain data không bị đột biến:
const sortedSafely = [...items].sort(
  (a, b) => a.name.localeCompare(b.name)
);
~~~

Hàm thuần làm giảm rủi ro một màn hình tự làm đổi dữ liệu mà màn hình khác đang dùng. Kể cả khi dùng Signal, NgRx hay RxJS, nguyên tắc **không mutate dữ liệu nguồn nếu đó không phải hợp đồng rõ ràng** giúp việc so sánh và phát hiện thay đổi ổn định hơn.

## 3. Thế nào là “template đơn giản” trong Angular hiện đại?

Template đơn giản **không nhất thiết là template ngắn nhất**. Một template có vài nhánh `@switch` cho state `loading/success/error` vẫn rõ ràng hơn một expression lồng nhiều toán tử điều kiện và nhiều `AsyncPipe`.

### 3.1. Dùng `@switch` cho state có ý nghĩa

~~~html
@let vm = state();

@switch (vm.kind) {
  @case ('loading') {
    <p role="status">Đang tải dữ liệu...</p>
  }
  @case ('error') {
    <p role="alert">{{ vm.message }}</p>
  }
  @case ('success') {
    <p>Có {{ vm.items.length }} kết quả.</p>
    @for (item of vm.items; track item.id) {
      <article>
        <h3>{{ item.title }}</h3>
        <p>{{ item.subtitle }}</p>
      </article>
    } @empty {
      <p>Đã tải xong nhưng chưa có kết quả.</p>
    }
  }
}
~~~

Ở đây `state()` là một Signal có kiểu phân biệt bằng field `kind`. Template không cần biết request HTTP nào thắng, đối tượng API có thuộc tính gì khác, hay bộ lọc nào đã được áp dụng.

### 3.2. Dùng `@let` hoặc `@if (...; as ...)` để tránh lặp nhiều lời gọi đọc

~~~html
<!-- Một lần lấy giá trị Observable theo một vùng template. -->
@if (vm$ | async; as vm) {
  <h2>{{ vm.heading }}</h2>
  <p>{{ vm.totalText }}</p>
  <button [disabled]="!vm.canSubmit">Lưu</button>
}
~~~

Hoặc với Angular hỗ trợ `@let`:

~~~html
@let vm = vm$ | async;
@if (vm) {
  <h2>{{ vm.heading }}</h2>
  <p>{{ vm.totalText }}</p>
}
~~~

`AsyncPipe` subscribe Observable và quản lý unsubscribe theo view. Cách dùng một alias giúp tránh việc viết `(vm$ | async)?.field` lặp lại ở nhiều nơi, vốn tạo nhiều `AsyncPipe` instance và có thể gây nhiều subscription vào cold source. Dù `AsyncPipe` tự dọn lifecycle, điều đó **không tự biến nhiều subscription thành một subscription**.

Lưu ý: `@if (vm$ | async; as vm)` chỉ vào nhánh khi giá trị truthy. Khi Observable trả `null`/`undefined` vì chưa phát, không hiển thị nội dung nhánh; hãy thiết kế trạng thái khởi tạo rõ ràng nếu cần loading ngay. Với boolean/number giá trị 0, cần tránh dùng truthiness làm thay đổi ý nghĩa dữ liệu.

### 3.3. Tránh gọi phương thức tốn công trong template

~~~html
<!-- Anti-pattern: hàm được gọi trong quá trình change detection. -->
<p>{{ calculateTotal(products) }}</p>
@for (item of getSortedProducts(); track item.id) {
  <p>{{ item.name }}</p>
}
~~~

Angular có thể đánh giá các biểu thức trên nhiều lần khi change detection chạy. Nếu `getSortedProducts()` tạo một mảng mới mỗi lần hoặc `calculateTotal` tốn CPU, hiệu năng và việc truy vết thay đổi trở nên kém rõ ràng.

Đưa các phép tính vào:

- Hàm thuần, gọi trong RxJS `map` khi dữ liệu nguồn đổi.
- `computed` khi nguồn là Signal.
- NgRx selector memoized khi dữ liệu thuộc Store.
- Pure pipe nếu chỉ là phép định dạng/trình bày có đầu vào rõ ràng, không làm side effect.

Không phải phương thức đơn giản nào trong template cũng sai. Ví dụ `trackById` hoặc phép kiểm tra một field nhỏ có thể có giá trị thực dụng. Tiêu chí chọn là **chi phí, tính thuần, số lần sử dụng và khả năng kiểm thử**, không phải quy tắc máy móc “cấm gọi mọi hàm”.

## 4. Dựng ViewModel bằng RxJS thay vì ghép dữ liệu trong HTML

Khi state đến từ nhiều nguồn bất đồng bộ, một ViewModel có thể là **một Observable duy nhất** phát kết quả đã chuẩn bị sẵn:

~~~ts
import { combineLatest, map } from 'rxjs';

interface ListViewModel {
  visibleItems: Product[];
  count: number;
  canEdit: boolean;
}

// products$, category$, permissions$ là các Observable đã có dữ liệu hợp lệ.
const vm$ = combineLatest([
  products$,
  category$,
  permissions$
]).pipe(
  map(([products, category, permissions]): ListViewModel => {
    const visibleItems = products.filter(product =>
      category === 'all' || product.category === category
    );

    return {
      visibleItems,
      count: visibleItems.length,
      canEdit: permissions.includes('products:edit')
    };
  })
);
~~~

`combineLatest` chỉ phát khi **mỗi nguồn đã phát ít nhất một giá trị**. Nếu `permissions$` chưa có giá trị, `vm$` chưa phát; cần chủ động xác định trạng thái đang xác thực/loading hoặc giá trị khởi tạo có ý nghĩa. Không đặt `startWith([])` trên mọi nguồn chỉ để ép ViewModel phát nếu mảng rỗng sẽ làm người dùng nhầm “chưa tải dữ liệu” với “đã tải thành công nhưng không có kết quả”.

### 4.1. Tách luồng lấy dữ liệu khỏi luồng biến đổi hiển thị

Với trang tìm kiếm sản phẩm:

~~~mermaid
flowchart TB
    Q["FormControl.valueChanges: từ khóa"] --> D["Chuẩn hóa, debounce, distinctUntilChanged"]
    D --> S["switchMap: HTTP tìm kiếm + state tải"]
    S --> C["combineLatest: trạng thái tải + sắp xếp"]
    O["FormControl.valueChanges: cách sắp xếp"] --> C
    C --> VM["Hàm thuần toViewModel"]
    VM --> SG["toSignal hoặc AsyncPipe"]
    SG --> T["Template: @switch / @for / click"]
~~~

Vị trí quan trọng là **sắp xếp không gây request mới**. Chỉ từ khóa cần gửi HTTP; thay đổi tiêu chí sort chỉ tính lại ViewModel từ dữ liệu đang có. Nếu đặt cả sort và query trong `combineLatest` rồi `switchMap` HTTP ở cuối, mỗi lần đổi sort có thể gửi GET mới dù server không cần làm gì.

### 4.2. Bốn câu hỏi để xác định nơi đặt một biến đổi

| Câu hỏi | Nếu câu trả lời là “có” | Vị trí thường phù hợp |
| --- | --- | --- |
| Quy tắc này phụ thuộc dữ liệu nghiệp vụ, quyền hoặc trạng thái? | Cần tên, test và có thể dùng lại | Hàm thuần / selector / ViewModel |
| Quy tắc này quyết định *khi nào* phải gọi API? | Cần kiểm soát đồng thời và hủy | RxJS pipeline, Effect hoặc service điều phối |
| Quy tắc này chỉ định dạng một giá trị đã biết? | Không đổi nghiệp vụ | Pipe thuần, hàm định dạng hoặc field đã tạo |
| Quy tắc này cần đọc nhiều lần trong template? | Tránh lặp tính toán/subscription | Signal `computed` hoặc `vm$`/`toSignal` |

**Đừng đẩy toàn bộ logic vào một class component khổng lồ.** Khi nhiều feature cùng dùng một phép biến đổi, đưa hàm thuần sang module domain/presentation riêng hoặc sử dụng một facade/service có trách nhiệm rõ ràng. Khi chỉ một component nhỏ cần biểu thức đơn giản, có thể giữ logic ngay trong file component nhưng **không ép nó vào template**.

## 5. Ví dụ Angular hoàn chỉnh: tìm kiếm và sắp xếp sản phẩm

### 5.1. Yêu cầu nghiệp vụ

Một trang danh sách:

1. Người dùng nhập từ khóa; chờ 250 ms để giảm request khi đang gõ.
2. Nếu gõ từ khóa mới trước khi HTTP cũ trả lời, kết quả từ khóa cũ không được làm thay đổi trang.
3. Có hai cách sắp xếp: theo tên và giá tăng dần; **đổi sort không gọi HTTP mới**.
4. Hiển thị riêng **loading**, **error** và **success với mảng rỗng**.
5. Template không tự gọi `filter/sort/reduce`; việc sắp xếp có thể unit test độc lập.
6. Rời component phải dọn subscription và request đang chờ ở client.

Ví dụ này dùng Angular hiện đại với standalone component, Reactive Forms, RxJS và `toSignal`. Các endpoint chỉ mang tính minh họa và phải được backend hỗ trợ.

### 5.2. Kiểu dữ liệu và hàm trình bày thuần

~~~ts
interface Product {
  id: number;
  name: string;
  price: number;
}

type SortMode = 'name' | 'price-asc';

type QueryState =
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; products: Product[] }
  | { kind: 'error'; query: string; message: string };

interface ProductCard {
  id: number;
  title: string;
  priceLabel: string;
}

type SearchViewModel =
  | { kind: 'loading'; query: string }
  | { kind: 'error'; query: string; message: string }
  | {
      kind: 'success';
      query: string;
      cards: ProductCard[];
      summary: string;
    };

const priceFormatter = new Intl.NumberFormat('vi-VN', {
  style: 'currency',
  currency: 'VND',
  maximumFractionDigits: 0
});

function toSearchViewModel(
  state: QueryState,
  sort: SortMode
): SearchViewModel {
  if (state.kind === 'loading') {
    return { kind: 'loading', query: state.query };
  }

  if (state.kind === 'error') {
    return {
      kind: 'error',
      query: state.query,
      message: state.message
    };
  }

  const sorted = [...state.products].sort((a, b) =>
    sort === 'price-asc'
      ? a.price - b.price || a.id - b.id
      : a.name.localeCompare(b.name, 'vi') || a.id - b.id
  );

  return {
    kind: 'success',
    query: state.query,
    cards: sorted.map(product => ({
      id: product.id,
      title: product.name,
      priceLabel: priceFormatter.format(product.price)
    })),
    summary: sorted.length === 0
      ? 'Không tìm thấy sản phẩm phù hợp.'
      : 'Tìm thấy ' + sorted.length + ' sản phẩm.'
  };
}
~~~

Hàm `toSearchViewModel` không gọi Angular API, không truy cập DOM và không phát HTTP. Nó:

- Tôn trọng trạng thái `loading/error` mà không tự biến thành success.
- Tạo mảng mới trước `sort` để không thay đổi dữ liệu được chia sẻ từ API.
- Có tie-breaker theo `id` khi tên hoặc giá bằng nhau, giúp thứ tự ổn định theo quy tắc được đặt ra.
- Tạo `summary` và `priceLabel` **trước khi vào template**.

Trong ứng dụng thật, miền giá tiền cần chính sách kiểu số và làm tròn phù hợp, đặc biệt nếu có tiền tệ thập phân. Định dạng `Intl.NumberFormat` trong ví dụ là chi tiết hiển thị; quy tắc thanh toán phải được xác nhận tại domain/backend.

### 5.3. Service HTTP

~~~ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProductSearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products/search', {
      params: { q: query }
    });
  }
}
~~~

`HttpClient.get` trả Observable cold. Mỗi lần subscribe có thể khởi động một GET. Service chỉ biết cách giao tiếp API và kiểu dữ liệu, **không đọc FormControl, không đổi state của component và không tự subscribe**.

### 5.4. Component: một pipeline dữ liệu, một Signal cho template

~~~ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import {
  FormControl, ReactiveFormsModule
} from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, combineLatest, debounceTime,
  distinctUntilChanged, map, of,
  startWith, switchMap
} from 'rxjs';

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="product-query">Từ khóa</label>
    <input id="product-query"
           type="search"
           [formControl]="queryControl" />

    <label for="sort-mode">Sắp xếp</label>
    <select id="sort-mode" [formControl]="sortControl">
      <option value="name">Theo tên</option>
      <option value="price-asc">Giá tăng dần</option>
    </select>

    @let view = vm();

    @switch (view.kind) {
      @case ('loading') {
        <p role="status">Đang tìm sản phẩm...</p>
      }
      @case ('error') {
        <p role="alert">{{ view.message }}</p>
      }
      @case ('success') {
        <p>{{ view.summary }}</p>
        @for (card of view.cards; track card.id) {
          <article>
            <h3>{{ card.title }}</h3>
            <p>{{ card.priceLabel }}</p>
          </article>
        } @empty {
          <p>Danh sách trống.</p>
        }
      }
    }
  `
})
export class ProductSearchComponent {
  private readonly api = inject(ProductSearchApi);

  readonly queryControl = new FormControl('', {
    nonNullable: true
  });
  readonly sortControl = new FormControl<SortMode>('name', {
    nonNullable: true
  });

  private readonly queryState$ = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query =>
      this.api.search(query).pipe(
        map(products => ({
          kind: 'success',
          query,
          products
        } as QueryState)),
        startWith({ kind: 'loading', query } as QueryState),
        catchError(() => of<QueryState>({
          kind: 'error',
          query,
          message: 'Không thể tải kết quả tìm kiếm.'
        }))
      )
    )
  );

  private readonly sort$ = this.sortControl.valueChanges.pipe(
    startWith(this.sortControl.value)
  );

  private readonly vm$ = combineLatest([
    this.queryState$,
    this.sort$
  ]).pipe(
    map(([queryState, sort]) =>
      toSearchViewModel(queryState, sort)
    )
  );

  readonly vm = toSignal(this.vm$, {
    initialValue: { kind: 'loading', query: '' } as SearchViewModel
  });
}
~~~

Để chạy ví dụ cần cấu hình `provideHttpClient()` và endpoint mẫu. `toSignal` được gọi trong injection context của component, đăng ký `vm$` khi tạo Signal và mặc định tự hủy subscription theo vòng đời component.

**Vì sao template đơn giản?** Nó chỉ chứa input binding, `@switch` và `@for`. Không biết về debounce, HTTP, policy hủy, chuyển lỗi, tính toán sắp xếp hay định dạng tiền.

### 5.5. Theo dõi từng hành vi và hệ quả

| Tác động | Pipeline phản ứng | Điều template nhận |
| --- | --- | --- |
| Component được tạo | `toSignal` subscribe; `initialValue` có loading ngay; lần query đầu đi qua debounce | Loading ngay khi render |
| Người dùng nhập từ khóa | `valueChanges` → trim → debounce → distinct | Không phát request cho từng phím trong lúc gõ liên tục |
| Sau 250 ms không gõ tiếp | `switchMap` tạo GET mới, inner phát `loading` | Loading cho truy vấn mới |
| HTTP trả mảng | `map` thành success, `toSearchViewModel` sắp xếp/tạo cards | Summary và cards đã chuẩn bị |
| Người dùng đổi sort | Chỉ `sort$` phát; `combineLatest` tính lại ViewModel | Danh sách sắp theo tiêu chí mới, không GET thêm |
| HTTP lỗi | `catchError` trong inner tạo state error; outer vẫn sống | Thông báo lỗi, vẫn có thể tìm kiếm tiếp |
| Người dùng đổi từ khóa khi GET còn chạy | Khi query mới **qua debounce**, `switchMap` hủy inner cũ | Không nhận kết quả của inner đã bị hủy |
| Component bị destroy | `toSignal` unsubscribe nguồn | Các request đang hoạt động bị hủy ở client nếu nguồn hỗ trợ |

**Điểm tinh tế về thời điểm hủy:** ở pipeline trên, `debounceTime(250)` đứng **trước `switchMap`**, nên request cũ chỉ bị hủy khi từ khóa mới đi qua debounce. Đây là chủ đích giảm HTTP nhưng có một khoảng thời gian mà response cũ vẫn có thể đến sau lúc người dùng bắt đầu gõ từ mới, trước khi query mới được phát. Nếu yêu cầu là “ngay khi nhấn một phím mới, dữ liệu cũ không còn được hiện”, hãy đổi chính sách hủy bằng cách đưa việc chờ vào inner:

~~~ts
import { distinctUntilChanged, map, of, startWith, switchMap, timer } from 'rxjs';

const queryState$ = queryControl.valueChanges.pipe(
  startWith(queryControl.value),
  map(value => value.trim()),
  distinctUntilChanged(),
  switchMap(query =>
    timer(250).pipe(
      switchMap(() => api.search(query)),
      map(products => ({
        kind: 'success', query, products
      } as QueryState)),
      startWith({ kind: 'loading', query } as QueryState),
      catchError(() => of<QueryState>({
        kind: 'error', query,
        message: 'Không thể tìm kiếm.'
      }))
    )
  )
);
~~~

Ở biến thể này, mỗi thay đổi từ khóa được `switchMap` ngoài xử lý **ngay**, hủy inner cũ; request mới chỉ bắt đầu sau timer. UI cũng phát loading ngay khi người dùng đổi query. Hai cấu trúc đều hợp lệ, nhưng **không có cùng ngữ nghĩa thời gian** — vì vậy việc đặt operator trong TypeScript giúp ta kiểm thử và quyết định rõ ràng, thay vì để logic bị giấu trong template.

### 5.6. Cẩn thận với việc đọc giá trị FormControl ban đầu

`startWith(this.queryControl.value)` lấy giá trị tại **lúc pipeline được tạo**. Với component ở ví dụ, control được khởi tạo ngay và pipeline có một subscription; đây là giả định hợp lệ. Nhưng nếu Observable được tái sử dụng trong service, có nhiều subscription xảy ra sau khi control đã đổi, seed cũ có thể gây nhầm.

Khi cần đọc **giá trị hiện tại tại đúng thời điểm subscribe**, dùng `defer`:

~~~ts
import { defer, startWith } from 'rxjs';

const currentQuery$ = defer(() =>
  queryControl.valueChanges.pipe(
    startWith(queryControl.value)
  )
);
~~~

Đây là một ví dụ của nguyên tắc rộng hơn: **đưa việc lựa chọn giá trị khởi tạo vào nơi có thời điểm rõ ràng**, thay vì lấy seed mặc định để che việc thiếu state.

## 6. `AsyncPipe` hay `toSignal`: chọn một cách đọc hợp lý

Cả `AsyncPipe` và `toSignal` đều kết nối Observable với template Angular, nhưng chúng tạo **một ranh giới subscription khác nhau**:

| Tiêu chí | `AsyncPipe` | `toSignal` |
| --- | --- | --- |
| Nơi subscribe | View/template nơi pipe được dùng | Thời điểm gọi `toSignal` trong injection context |
| Cách template đọc | `vm$ \| async` | `vm()` |
| Tình trạng trước thông báo đầu | Pipe có thể trả `null` | Có thể cung cấp `initialValue` hoặc dùng yêu cầu sync |
| Cleanup mặc định | Theo vòng đời view, pipe tự unsubscribe | Theo `DestroyRef` của injection context |
| Nhiều nơi đọc cùng giá trị | Dùng alias hoặc một pipe tại ranh giới | Một Signal được dùng lại nhiều lần, không tạo nhiều subscription khi đọc |
| Dùng lại với `computed` | Cần bước sang Signal hoặc giữ rxjs composition | `computed` có thể dẫn xuất đồng bộ từ Signal |
| Khi Observable luôn phát đồng bộ | Không cần thiết lập đặc biệt | Có thể dùng `requireSync: true` khi thực sự bảo đảm |

### 6.1. Phương án `AsyncPipe` cho ví dụ tìm kiếm

Nếu không cần `toSignal`, giữ `vm$` public và dùng pipe đúng một lần:

~~~ts
import { AsyncPipe } from '@angular/common';
import { Component } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { startWith } from 'rxjs';

@Component({
  selector: 'app-product-search-async',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" />

    @if (vm$ | async; as vm) {
      @switch (vm.kind) {
        @case ('loading') {
          <p>Đang tìm...</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
        @case ('success') {
          <p>{{ vm.summary }}</p>
          @for (card of vm.cards; track card.id) {
            <p>{{ card.title }}</p>
          }
        }
      }
    }
  `
})
export class ProductSearchAsyncComponent {
  // Tái sử dụng queryControl và pipeline tương tự mục 5.
  // Khai báo tất cả dependencies trong component thực tế.
}
~~~

Đoạn trên minh họa **cách trình bày**; không phải class tự chạy độc lập vì `queryControl` và `vm$` chưa được khai báo ở class rút gọn. Nếu áp dụng trong code thực, mang đầy đủ phần source của mục 5 vào component hoặc một facade.

Để hiển thị loading ngay thay vì đợi query đi qua debounce, `vm$` có thể có state khởi tạo hợp lệ ở downstream:

~~~ts
const vm$ = derivedViewModel$.pipe(
  startWith({ kind: 'loading', query: '' } as SearchViewModel)
);
~~~

Seed loading ở **ranh giới ViewModel** là thông báo UI, không làm backend thay đổi. Nếu luồng này được subscribe nhiều lần, mỗi subscription nhận seed của mình, nhưng source bên dưới có thể vẫn gây HTTP trùng; nếu cần chia sẻ giữa consumer, hãy thiết kế một shared observable có scope và chính sách cache phù hợp.

### 6.2. Phương án `toSignal`

~~~ts
import { toSignal } from '@angular/core/rxjs-interop';

readonly vm = toSignal(this.vm$, {
  initialValue: { kind: 'loading', query: '' } as SearchViewModel
});
~~~

Một Signal do `toSignal` tạo được đọc nhiều lần qua `vm()` mà không tạo thêm subscription khi đọc. Tuy nhiên **mỗi lần gọi hàm `toSignal(this.vm$)` mới** là một lần chuyển đổi/subscription mới; không gọi lại nó trong getter, computed, template hoặc handler chỉ để lấy giá trị hiện tại.

**Không dùng `requireSync: true` nếu Observable không bảo đảm phát ngay lúc subscribe.** Đặc biệt:

- `HttpClient.get(...)` phát bất đồng bộ, không tự bảo đảm sync.
- `startWith(loading)` ở cuối pipeline có thể phát ngay; khi đó `requireSync` có cơ sở nếu mọi nhánh trước/sau không loại bỏ seed.
- Một shared source dùng `share()` không replay có thể phát seed đồng bộ cho subscriber đầu nhưng **không** cho subscriber sau; không nên suy luận `requireSync` an toàn cho mọi subscriber.

`initialValue` chỉ cấp giá trị cho Signal trước emission đầu tiên; nó **không phát một sự kiện RxJS** hay ép HTTP gửi request mới.

### 6.3. Một source, một chủ sở hữu

Một phương án đơn giản nhất là **component sở hữu một `vm$` hoặc một Signal ViewModel**, template chỉ đọc nó. Nếu hai sibling component cần chung dữ liệu, đặt owner ở facade/service đúng scope và lựa chọn chia sẻ/invalidation rõ ràng.

~~~ts
import { shareReplay } from 'rxjs';

// Ví dụ chỉ khi feature thật sự cần nhiều subscriber
// và chấp nhận việc replay state gần nhất.
const sharedVm$ = buildVmPipeline().pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

`shareReplay` có thể tránh nhiều HTTP đồng thời và phát lại state cho subscriber mới, nhưng không tự biết dữ liệu bao giờ hết hạn, thay đổi user hay đổi route. Nếu owner giữ shared Observable quá lâu, nó có thể replay dữ liệu cũ. **Không dùng shareReplay để chữa mọi template có nhiều AsyncPipe**; trước hết xem có thể giảm số subscription bằng cách đọc một ViewModel và dùng alias không.

## 7. Signals và `computed`: đưa tính toán đồng bộ ra khỏi template

Khi dữ liệu đã nằm trong Signal, `computed` là nơi phù hợp cho giá trị dẫn xuất thuần. Tính toán được theo dõi theo dependency; các lần đọc tiếp theo không cần gọi lại hàm thuần nếu dependency chưa thay đổi.

### 7.1. Từ input Signal đến ViewModel có thể kiểm thử

~~~ts
import {
  ChangeDetectionStrategy, Component,
  computed, signal
} from '@angular/core';

interface Todo {
  id: string;
  title: string;
  completed: boolean;
}

type TodoFilter = 'all' | 'active' | 'completed';

function selectTodos(
  todos: readonly Todo[],
  filter: TodoFilter
): Todo[] {
  return todos.filter(todo =>
    filter === 'all' ||
    (filter === 'active' && !todo.completed) ||
    (filter === 'completed' && todo.completed)
  );
}

@Component({
  selector: 'app-todo-list',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="setFilter('all')">Tất cả</button>
    <button type="button" (click)="setFilter('active')">Chưa xong</button>
    <button type="button" (click)="setFilter('completed')">Đã xong</button>

    @let vm = viewModel();
    <p>{{ vm.count }} công việc phù hợp.</p>

    @for (todo of vm.todos; track todo.id) {
      <p>{{ todo.title }}</p>
    } @empty {
      <p>Không có công việc phù hợp.</p>
    }
  `
})
export class TodoListComponent {
  readonly todos = signal<Todo[]>([
    { id: '1', title: 'Viết bài', completed: false },
    { id: '2', title: 'Kiểm thử', completed: true }
  ]);

  readonly filter = signal<TodoFilter>('all');

  readonly viewModel = computed(() => {
    const visible = selectTodos(this.todos(), this.filter());
    return {
      todos: visible,
      count: visible.length
    };
  });

  setFilter(filter: TodoFilter): void {
    this.filter.set(filter);
  }
}
~~~

Lợi ích:

- Template không biết điều kiện lọc cụ thể.
- `selectTodos` có thể unit test độc lập.
- `computed` có thể cache giá trị dẫn xuất giữa những lần đọc không làm đổi dependency.
- Sự kiện click **thay đổi source Signal**, không trực tiếp sửa mảng hiển thị đã tính.

**Cẩn trọng với mutation:** nếu dùng `this.todos().push(...)`, Angular Signals có thể không nhận biết thay đổi theo cách mong muốn vì tham chiếu Signal không đổi và không gọi `set/update`. Hãy cập nhật bất biến:

~~~ts
addTodo(todo: Todo): void {
  this.todos.update(previous => [...previous, todo]);
}
~~~

Mọi `computed` cần là phép tính thuần. Không gọi API hay gửi analytics trong computed: vì nó có thể được đánh giá lại khi dependency đổi và theo nhu cầu đọc; nó không phải nơi thực thi side effect có bảo đảm đúng một lần.

### 7.2. Dùng `toSignal` cho async và `computed` cho display đồng bộ

Nếu chỉ một Observable cung cấp dữ liệu và phần còn lại là state Signal:

~~~ts
import { computed, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

// products$ là Observable<Product[]> của owner dữ liệu.
readonly products = toSignal(products$, {
  initialValue: [] as Product[]
});

readonly sort = signal<SortMode>('name');

readonly sortedProducts = computed(() => {
  const products = this.products();
  const sort = this.sort();

  return [...products].sort((a, b) =>
    sort === 'price-asc'
      ? a.price - b.price
      : a.name.localeCompare(b.name, 'vi')
  );
});
~~~

Đây là mẫu **Observable cho dữ liệu bất đồng bộ, Signal cho trạng thái đồng bộ, computed cho view**. Nhưng `initialValue: []` có nghĩa UI sẽ thấy mảng rỗng ngay cả khi HTTP chưa trả; nếu cần phân biệt loading/success empty, **chuyển toàn bộ Observable sang state có discriminant** thay vì khởi tạo bằng `[]`:

~~~ts
type RemoteProducts =
  | { kind: 'loading' }
  | { kind: 'success'; data: Product[] }
  | { kind: 'error'; message: string };

const productsState = toSignal(remoteProductsState$, {
  initialValue: { kind: 'loading' } as RemoteProducts
});
~~~

### 7.3. Pure pipe khác với `computed` ra sao?

Angular pure pipe phù hợp cho phép định dạng hoặc biến đổi thuần trong template, chẳng hạn `currency`, `date`, hoặc một pipe tự viết có đầu vào/đầu ra rõ ràng.

~~~html
<p>{{ product.price | currency:'VND':'symbol':'1.0-0':'vi' }}</p>
~~~

Pure pipe được Angular gọi lại khi phát hiện **đầu vào thay đổi theo cơ chế pipe**, không phải vì mọi lần change detection đều phải chạy lại tính toán. Nhưng pure pipe không nên trở thành chỗ chứa logic nghiệp vụ nhiều nhánh hoặc HTTP; nó cũng không tự giải quyết các phép tổng hợp phức tạp phụ thuộc nhiều nguồn state.

Nếu biến đổi đó thực sự là **một giá trị trạng thái dùng nhiều nơi**, có thể tốt hơn khi đặt nó trong ViewModel/`computed`. Nếu chỉ là định dạng một field ở một vị trí và đầu vào là kiểu rõ ràng, pure pipe là lựa chọn hợp lý. **Đơn giản hóa template không đồng nghĩa cấm pipe.**

## 8. NgRx: selector là nơi tính ViewModel từ Store

Với state cấp feature/toàn ứng dụng, NgRx reducer sở hữu state và selector giúp tạo dữ liệu dẫn xuất. Khi viết logic trong selector, template không cần biết cấu trúc phức tạp của store.

### 8.1. Selector memoized trả ViewModel

~~~ts
import { createSelector } from '@ngrx/store';

// Giả định selectProducts và selectSelectedCategory
// là các selector đầu vào đã được định nghĩa trong feature.
export const selectProductListVm = createSelector(
  selectProducts,
  selectSelectedCategory,
  (products, category) => {
    const visibleProducts = products.filter(product =>
      category === 'all' || product.category === category
    );

    return {
      products: visibleProducts,
      count: visibleProducts.length,
      isEmpty: visibleProducts.length === 0
    };
  }
);
~~~

Selector là một phép biến đổi thuần, thường được memoize theo các input selector. Nếu state đầu vào không đổi theo tham chiếu và selector không bị invalidate, NgRx có thể dùng lại kết quả; template đọc ViewModel đó mà không cần lặp lại `filter`.

**Không đưa HTTP, dispatch action, thao tác storage, analytics hoặc mutation vào selector.** Selector cần phản ánh state hiện tại, không được bí mật tạo thêm side effect khi component subscribe hoặc khi state thay đổi.

### 8.2. Component đọc selector; Effect làm I/O

~~~ts
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-store-product-list',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      <p>{{ vm.count }} sản phẩm.</p>
      @for (product of vm.products; track product.id) {
        <p>{{ product.name }}</p>
      }
    }
  `
})
export class StoreProductListComponent {
  private readonly store = inject(Store);
  readonly vm$ = this.store.select(selectProductListVm);
}
~~~

HTTP nên thuộc service/NgRx Effect khi được kích hoạt bằng action, không nằm trong selector hay template. Nếu 2 component đều dispatch action `loadProducts` khi khởi tạo, có thể có 2 yêu cầu tải; **thêm `share()` vào selector không xóa được 2 action**. Cần giải quyết chính sách tải ở feature/Effect hoặc owner dữ liệu.

### 8.3. ViewModel NgRx cần biểu diễn trạng thái bất đồng bộ

Nếu store có `products`, `loading` và `error` rải thành field, selector có thể dựng một union state cho template:

~~~ts
type ProductsVm =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'success'; products: Product[]; count: number };

export const selectProductsVm = createSelector(
  selectProducts,
  selectProductsLoading,
  selectProductsError,
  (products, loading, error): ProductsVm => {
    if (loading) return { kind: 'loading' };
    if (error) return { kind: 'error', message: error };
    return {
      kind: 'success',
      products,
      count: products.length
    };
  }
);
~~~

Đoạn trên giả định store đã có **trạng thái tải đầu tiên** được khởi tạo chính xác; nếu `loading = false` và `error = null` trước khi từng yêu cầu được gửi, selector có thể báo success với `[]` dù chưa load. State domain nên có thêm `idle/notLoaded` hoặc một trạng thái tải chính xác để phân biệt. ViewModel chỉ **diễn đạt state thật**, không nên chữa một mô hình dữ liệu thiếu ngữ nghĩa bằng gán mảng rỗng mặc định.

### 8.4. Đặt logic ở đâu khi dùng RxJS, Signals và NgRx?

| Loại logic | Angular/RxJS | Signals | NgRx |
| --- | --- | --- | --- |
| Lọc/sắp xếp đồng bộ | Hàm thuần trong `map` của `vm$` | Hàm thuần trong `computed` | Hàm thuần trong `createSelector` |
| Lấy dữ liệu HTTP | Service + `switchMap/concatMap/...` | Service/nguồn async, đưa kết quả vào state | Effect điều phối HTTP |
| Đọc state từ template | `AsyncPipe` | `signal()` / `computed()` / `toSignal` | `store.select(...) \| async` hoặc chuyển sang Signal theo nhu cầu |
| Mutation nghiệp vụ | Lệnh rõ ràng vào service/state owner | `signal.set/update` tại owner | Action → reducer thuần; Effect cho I/O |
| Kiểm thử phép biến đổi | Hàm thuần | Hàm thuần / computed | Selector projector và kết quả selector |
| Cleanup nguồn bất đồng bộ | `AsyncPipe`, `toSignal`, `takeUntilDestroyed` | `toSignal` / cleanup của owner | Framework quản lý Effect subscription; chính sách inner do Effect quyết định |

Không nhất thiết dùng cả ba công nghệ trong một component. **Chọn mức trừu tượng đơn giản nhất đáp ứng lifecycle và scope**: trạng thái cục bộ đồng bộ dùng Signal; chuỗi sự kiện bất đồng bộ dùng RxJS; state chia sẻ phức tạp có action/reducer/effects có thể dùng NgRx.

## 9. Side effect và vòng đời: template không nên điều phối request

Các dạng side effect phổ biến gồm HTTP ghi, điều hướng, gửi analytics, lưu storage và cập nhật state do người khác sở hữu. Chúng phải nằm ở **ranh giới thực thi có trách nhiệm rõ ràng**, không xuất hiện dưới hình thức một phương thức được template gọi liên tục trong quá trình rendering.

### 9.1. Không gọi API trong getter dùng bởi template

~~~ts
// Anti-pattern: getter được đọc khi template đánh giá expression.
get products() {
  return this.api.search(this.queryControl.value);
}
~~~

~~~html
<!-- Mỗi lần đọc getter có thể tạo một Observable mới. -->
@if (products | async; as items) {
  <p>{{ items.length }} sản phẩm.</p>
}
~~~

Nếu getter tạo Observable mới mỗi lần Angular đọc, identity nguồn có thể đổi liên tục. `AsyncPipe` coi reference mới là Observable mới và có thể unsubscribe/subscribe lại, gây request thừa hoặc dữ liệu chập chờn. Đặt nguồn thành **readonly field**, một ViewModel pipeline ổn định hoặc một method xử lý **sự kiện có chủ đích**, không tạo HTTP khi template chỉ đang hỏi “giá trị hiện tại là gì?”.

### 9.2. `tap` quan sát, không phải nơi sinh subscribe phụ

~~~ts
// Anti-pattern: tác vụ ghi bị tách khỏi vòng đời của pipeline.
const results$ = queryChanges$.pipe(
  tap(query => {
    this.api.recordSearch(query).subscribe();
  }),
  switchMap(query => this.api.search(query))
);
~~~

`tap` không đợi `recordSearch` hoàn tất, không tự xử lý lỗi của request phụ và khi outer bị hủy không mặc nhiên hủy subscription do `subscribe()` bên trong tạo ra.

Nếu ghi log tìm kiếm chỉ là analytics “best effort”, cân nhắc giao cho một service telemetry có hợp đồng riêng, giới hạn lưu lượng và chính sách retry. Nếu một side effect là bước bắt buộc của workflow, mô hình hóa nó thành Observable trong pipeline với flattening phù hợp; tránh giấu `subscribe` bên trong `map/tap`.

### 9.3. `AsyncPipe`, `toSignal` và `takeUntilDestroyed` là các owner khác nhau

~~~ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

const destroyRef = inject(DestroyRef);

const subscription = events$.pipe(
  switchMap(event => api.load(event.id)),
  takeUntilDestroyed(destroyRef)
).subscribe(updateLocalState);
~~~

Nếu phải subscribe thủ công, đặt `takeUntilDestroyed` **sau** flattening để khi destroy downstream unsubscribe cả inner đang chạy. Nếu đặt nó **trước `switchMap`**, outer complete có thể khiến `switchMap` **đợi inner hiện hành complete** thay vì hủy ngay.

Không cần thêm `takeUntilDestroyed` vào nguồn đã được `AsyncPipe`/`toSignal` sở hữu chỉ vì “cẩn thận”, trừ khi có lý do vòng đời khác. Quan trọng hơn là **mỗi subscription có một chủ sở hữu, và ta biết điều gì xảy ra khi chủ sở hữu biến mất**.

### 9.4. Hủy ở client khác với hủy ở server

`switchMap` hoặc unsubscribe có thể ngăn response của request cũ cập nhật ViewModel, và `HttpClient` thường hủy request đang chờ ở phía client. Nhưng server có thể đã nhận và thực hiện tác vụ. Vì vậy không dùng `switchMap` để “hủy giao dịch đã ghi” hoặc bảo đảm POST chỉ làm một lần; thao tác ghi quan trọng cần idempotency/transaction và chính sách concurrency riêng.

### 9.5. Không nhân đôi subscription vào cold source

~~~ts
const products$ = http.get<Product[]>('/api/products');

// Hai AsyncPipe riêng có thể tạo hai subscription vào GET cold:
// Trong template: {{ (products$ | async)?.length }}
// và @for (p of (products$ | async) ?? []; ...)
~~~

Đọc bằng một alias của `AsyncPipe` hoặc dùng một `toSignal` có thể tránh vấn đề. Nếu nhiều consumer thật sự cần chung nguồn, dùng shared observable có phạm vi và lifecycle cụ thể (`share` cho in-flight, `shareReplay` khi cần replay) và xác định cách refresh dữ liệu. **Đừng thêm sharing chỉ vì sợ mọi subscription; hãy xác định đâu là nguồn cold thực sự có side effect**.

## 10. Một phép biến đổi phải có một ngữ nghĩa duy nhất

Việc đưa logic ra khỏi template giúp phát hiện nhiều lỗi không liên quan trực tiếp đến RxJS nhưng rất dễ làm UI nói sai:

### 10.1. `loading` khác với success có mảng rỗng

~~~ts
type RemoteState<T> =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; data: T }
  | { kind: 'error'; message: string };
~~~

Nếu một GET trả `[]` thì đó vẫn là **success với danh sách rỗng**. Nếu API chưa trả, không tự dùng `[]` làm bằng chứng “không có kết quả”. Template đơn giản nhất thường xuất phát từ kiểu state **không nhập nhằng**.

### 10.2. Logic quyền phải được kiểm tra tại backend

~~~ts
const canEdit = permissions.includes('products:edit');
~~~

ViewModel có thể đặt `canEdit` để ẩn/vô hiệu hóa nút đúng giao diện. Nhưng đây chỉ là quyết định hiển thị; API thực hiện thao tác ghi vẫn phải kiểm tra quyền. Đưa logic ra TypeScript giúp code được test, **không biến frontend thành tầng cấp quyền tin cậy**.

### 10.3. Sắp xếp và giới hạn phân trang

Một ViewModel có thể tính `visibleItems` từ một tập dữ liệu đã tải. Nếu backend phân trang, **sort local chỉ sắp xếp trang hiện tại**, không được ghi “đã sắp toàn bộ hệ thống” nếu dữ liệu thực tế nằm trên nhiều trang.

Hãy phân biệt:

- **Client sort**: không gọi API, phù hợp khi danh sách đủ nhỏ và đã có tất cả dữ liệu liên quan.
- **Server sort**: thay đổi sort là một tham số truy vấn; phải đi vào luồng request và dùng `switchMap`/state phù hợp.

Tương tự, phép tính tổng trên một trang không thể được hiển thị như tổng của toàn bộ tập dữ liệu trừ khi hợp đồng backend cung cấp số liệu đúng.

### 10.4. Kiểm soát định dạng theo locale

Nếu một hàm format phụ thuộc locale hiện hành, nó không còn là hàm chỉ nhận một số rồi luôn trả cùng chuỗi trong mọi ngữ cảnh. Có thể:

- Truyền locale/currency làm tham số của hàm.
- Dùng Angular pipe định dạng trong template nếu chỉ là hiển thị đơn giản.
- Tạo field `formattedPrice` trong ViewModel nếu cần kiểm soát format và dùng lại.

Với locale có thể đổi trong runtime, bảo đảm locale là **dependency reactive** của ViewModel/pipe phù hợp. Không tính một lần rồi giữ string cũ sau khi người dùng đổi ngôn ngữ.

## 11. Kiểm thử phép biến đổi không cần render DOM

Vì template chỉ dùng field từ ViewModel, phần lớn logic có thể được kiểm tra **trước khi Angular bắt đầu render**.

### 11.1. Test `toSearchViewModel`: không mutate và sort đúng

~~~ts
describe('toSearchViewModel', () => {
  const products: Product[] = [
    { id: 2, name: 'Chuột', price: 300 },
    { id: 1, name: 'Bàn phím', price: 100 },
    { id: 3, name: 'Màn hình', price: 200 }
  ];

  it('sắp xếp giá tăng dần, không sửa mảng nguồn', () => {
    const originalIds = products.map(p => p.id);

    const vm = toSearchViewModel(
      { kind: 'success', query: '', products },
      'price-asc'
    );

    expect(vm.kind).toBe('success');
    if (vm.kind !== 'success') return;

    expect(vm.cards.map(card => card.id)).toEqual([1, 3, 2]);
    expect(products.map(p => p.id)).toEqual(originalIds);
    expect(vm.summary).toBe('Tìm thấy 3 sản phẩm.');
  });

  it('phân biệt success rỗng với loading', () => {
    const vm = toSearchViewModel(
      { kind: 'success', query: 'khong-co', products: [] },
      'name'
    );

    expect(vm.kind).toBe('success');
    if (vm.kind !== 'success') return;
    expect(vm.cards).toEqual([]);
    expect(vm.summary).toBe('Không tìm thấy sản phẩm phù hợp.');
  });

  it('giữ lỗi và không cố đọc products', () => {
    const vm = toSearchViewModel(
      {
        kind: 'error',
        query: 'angular',
        message: 'API lỗi'
      },
      'name'
    );

    expect(vm).toEqual({
      kind: 'error',
      query: 'angular',
      message: 'API lỗi'
    });
  });
});
~~~

Không cần khởi tạo `ProductSearchComponent`, không cần giả API hay kích hoạt change detection. Lý do là **điều kiện và phép biến đổi có chủ sở hữu rõ ràng**.

### 11.2. Test signal computed bằng thay đổi dependency

~~~ts
import { TestBed } from '@angular/core/testing';

it('lọc lại Todo khi filter thay đổi', () => {
  TestBed.configureTestingModule({
    imports: [TodoListComponent]
  });

  const fixture = TestBed.createComponent(TodoListComponent);
  const component = fixture.componentInstance;

  expect(component.viewModel().count).toBe(2);

  component.setFilter('active');
  expect(component.viewModel().todos.map(todo => todo.id)).toEqual(['1']);

  component.setFilter('completed');
  expect(component.viewModel().todos.map(todo => todo.id)).toEqual(['2']);

  fixture.destroy();
});
~~~

Ví dụ kiểm tra giá trị `computed` sau khi đổi source Signal. Nếu mục tiêu chỉ kiểm tra logic lọc, test trực tiếp `selectTodos` còn đơn giản hơn; còn test `computed` giúp xác nhận wiring dependencies trong component.

### 11.3. Test selector NgRx mà không render template

~~~ts
describe('selectProductListVm', () => {
  it('trả số lượng và danh sách đã lọc', () => {
    const products = [
      { id: 1, name: 'Sách', category: 'book' },
      { id: 2, name: 'Chuột', category: 'tech' }
    ];

    // Với createSelector, có thể kiểm tra projector thuần.
    const vm = selectProductListVm.projector(products, 'book');

    expect(vm.count).toBe(1);
    expect(vm.products.map(item => item.id)).toEqual([1]);
  });
});
~~~

Trong ứng dụng thật, kiểu `Product` phải thống nhất với các selector của feature. Nếu sản phẩm có nhiều field bắt buộc, fixture test cần cung cấp đủ chúng. Đây là mẫu kiểm tra **quy tắc lọc của projector**, không phải kiểm thử toàn bộ Store integration.

## 12. Test RxJS theo thời gian: response cũ không được ghi đè

Phép biến đổi thuần kiểm tra **dữ liệu ra**; với luồng phản ứng, ta còn phải kiểm tra **khi nào** dữ liệu ra và **subscription nào bị hủy**.

### 12.1. Marble test cho `switchMap` và trạng thái

~~~ts
import {
  catchError, map, of, startWith, switchMap
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chỉ giữ kết quả query mới nhất', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const queries$ = hot('a--b------|', {
      a: 'an',
      b: 'angular'
    });

    const old$ = cold('-----x|', {
      x: ['old']
    });
    const current$ = cold('--y|', {
      y: ['new']
    });

    const state$ = queries$.pipe(
      switchMap(query =>
        (query === 'an' ? old$ : current$).pipe(
          map(items => 'success:' + query + ':' + items[0]),
          startWith('loading:' + query),
          catchError(() => of('error:' + query))
        )
      )
    );

    expectObservable(state$).toBe('a--b-c----|', {
      a: 'loading:an',
      b: 'loading:angular',
      c: 'success:angular:new'
    });

    expectSubscriptions(old$.subscriptions).toBe('^--!');
    expectSubscriptions(current$.subscriptions).toBe('---^--!');
  });
});
~~~

Giải thích:

1. Query `an` ở mốc 0 tạo inner cũ và phát loading.
2. Query `angular` ở mốc 3 hủy inner cũ và phát loading mới.
3. Inner cũ dự kiến có `x` ở mốc 5 nhưng đã bị hủy; `x` không xuất hiện.
4. Inner mới phát `y` ở mốc 5 và hoàn tất ở mốc 6; kết quả là success của query mới.
5. Luồng query hoàn tất ở mốc 10, state kết thúc.

`expectSubscriptions` là phần quan trọng: nó chứng minh **lý do** dữ liệu cũ không có mặt, chứ không chỉ xác nhận chuỗi output trùng với mong đợi trong một lần chạy.

### 12.2. Test lỗi được xử lý trong inner để form tiếp tục sống

~~~ts
import {
  catchError, of, switchMap
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('nhận query mới sau khi request trước báo lỗi', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const queries$ = hot('a---b---|', {
      a: 'A', b: 'B'
    });
    const fail$ = cold('--#');
    const success$ = cold('-s|', {
      s: 'Kết quả B'
    });

    const states$ = queries$.pipe(
      switchMap(query =>
        (query === 'A' ? fail$ : success$).pipe(
          catchError(() => of('Đã xử lý lỗi A'))
        )
      )
    );

    expectObservable(states$).toBe('--e--s--|', {
      e: 'Đã xử lý lỗi A',
      s: 'Kết quả B'
    });
  });
});
~~~

`catchError` trong inner kết thúc riêng request lỗi và cho outer tiếp tục nhận query mới. Nếu đặt `catchError(() => of(...))` ngoài `switchMap`, sau lỗi đầu tiên nó có thể thay cả luồng nhập bằng một `of(...)` hoàn tất, khiến lần tìm kiếm tiếp theo không còn hoạt động.

## 13. Test Angular: ViewModel đổi nhưng HTTP không bị gọi thừa

Unit test một hàm thuần cho thấy phép sort đúng. Integration test Angular cần chứng minh component đã **kết nối đúng nguồn**: sau khi HTTP trả dữ liệu, đổi sort chỉ cập nhật UI, **không phát một GET mới**.

### 13.1. Dùng `HttpTestingController` và thời gian giả

~~~ts
import {
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  fakeAsync, TestBed, tick
} from '@angular/core/testing';

describe('ProductSearchComponent', () => {
  it('sort local không tải HTTP lần hai', fakeAsync(() => {
    TestBed.configureTestingModule({
      imports: [ProductSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    const fixture = TestBed.createComponent(ProductSearchComponent);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    // Query đầu tiên đi qua debounceTime(250).
    tick(250);

    const request = http.expectOne(req =>
      req.url === '/api/products/search' &&
      req.params.get('q') === ''
    );

    request.flush([
      { id: 2, name: 'A - giá cao', price: 300 },
      { id: 1, name: 'Z - giá thấp', price: 100 }
    ]);
    fixture.detectChanges();

    const headings = () => Array.from(
      (fixture.nativeElement as HTMLElement)
        .querySelectorAll('article h3')
    ).map(node => node.textContent?.trim());

    // Theo tên: A rồi Z.
    expect(headings()).toEqual(['A - giá cao', 'Z - giá thấp']);

    fixture.componentInstance.sortControl.setValue('price-asc');
    fixture.detectChanges();

    // Theo giá tăng dần: Z rồi A.
    expect(headings()).toEqual(['Z - giá thấp', 'A - giá cao']);
    http.expectNone('/api/products/search');

    fixture.destroy();
    http.verify();
  }));
});
~~~

Fixture cố ý dùng thứ tự theo tên **khác** thứ tự theo giá, nên test xác nhận cả **UI sắp xếp lại** lẫn **không GET mới**. Nếu chọn dữ liệu có hai thứ tự trùng nhau, test chỉ chứng minh không refetch nhưng chưa chứng minh người dùng thấy sắp xếp đúng. Chẳng hạn:

~~~ts
const products = [
  { id: 2, name: 'A - giá cao', price: 300 },
  { id: 1, name: 'Z - giá thấp', price: 100 }
];

// Theo tên: A, Z.
// Theo giá tăng dần: Z, A.
~~~

Khi viết bộ test cuối cùng, nên dùng fixture phân biệt hai trường hợp rồi assert danh sách heading trước/sau. Đây là bài học về **chất lượng dữ liệu test**, không chỉ là code test chạy xanh.

### 13.2. Test việc hủy GET cũ

~~~ts
it('hủy HTTP query cũ sau khi query mới qua debounce', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [ProductSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(ProductSearchComponent);
  const http = TestBed.inject(HttpTestingController);

  // Lần tải đầu:
  tick(250);
  const oldRequest = http.expectOne(req =>
    req.url === '/api/products/search' &&
    req.params.get('q') === ''
  );

  // Gõ query mới; chưa hết debounce, request cũ còn chờ.
  fixture.componentInstance.queryControl.setValue('angular');
  tick(249);
  expect(oldRequest.cancelled).toBeFalse();

  // Vượt ngưỡng debounce, switchMap đổi inner.
  tick(1);
  expect(oldRequest.cancelled).toBeTrue();

  const newRequest = http.expectOne(req =>
    req.url === '/api/products/search' &&
    req.params.get('q') === 'angular'
  );
  newRequest.flush([{ id: 5, name: 'Angular', price: 100 }]);

  expect(fixture.componentInstance.vm().kind).toBe('success');
  fixture.destroy();
  http.verify({ ignoreCancelled: true });
}));
~~~

Test này cố ý chứng minh **ngữ nghĩa debounce đứng trước `switchMap`** ở mục 5: request cũ **chưa** bị hủy ngay khi gọi `setValue('angular')`, mà chỉ bị hủy khi query đã được phát sau 250 ms. Nếu đổi sang biến thể đưa timer vào inner, kỳ vọng cancellation phải chuyển tới **ngay lúc input mới phát**.

**Lưu ý về client/server:** `HttpTestingController` kiểm tra `cancelled` ở phía client. Không được suy ra một thao tác đã tới server chắc chắn được rollback chỉ vì Observable bị hủy.

### 13.3. Kiểm thử template có cần render DOM không?

Chỉ nên dựng fixture/template cho các hành vi **thật sự thuộc presentation**, ví dụ:

| Điều cần chứng minh | Mức test phù hợp |
| --- | --- |
| Thuật toán sort/filter/tính tổng | Unit test hàm thuần |
| `computed` cập nhật khi dependency đổi | Test Signal/component |
| Selector NgRx trả ViewModel đúng | Test projector hoặc selector |
| HTTP cũ bị hủy khi input mới | `TestScheduler` và/hoặc `HttpTestingController` |
| Khi loading hiện role status | Component/template TestBed |
| Khi lỗi hiện role alert | Component/template TestBed |
| `@for` track ID và render tên | Component/template TestBed |
| Không tải lại HTTP chỉ do đổi sort | Angular integration test |

Nếu mọi quy tắc nghiệp vụ đều bị kiểm tra bằng DOM query, test vừa chậm vừa gắn với chi tiết markup. Tách ViewModel giúp **đa số test chỉ kiểm tra dữ liệu**, còn số ít test cần DOM xác nhận Angular binding và khả năng truy cập.

## 14. Tách data, presentation và event handler cho dễ bảo trì

Một phân tách hữu ích cho feature vừa và lớn:

~~~mermaid
flowchart LR
    A["FormControl, Route, Actions"] --> B["Facade / reactive pipeline"]
    B --> C["API service, Effect"]
    C --> D["Dữ liệu + remote state"]
    D --> E["Pure mapper / selector / computed"]
    E --> F["ViewModel"]
    F --> G["Template"]
    G -->|"click, change"| A
~~~

Các ranh giới:

1. **API service**: biết endpoint, DTO, HTTP options; không biết cấu trúc DOM.
2. **Pipeline/facade/Effect**: biết nguồn sự kiện, chính sách đồng thời, xử lý lỗi, hủy tác vụ.
3. **Pure mapper/selector/computed**: biết cách tạo ViewModel từ state hiện tại.
4. **Component**: kết nối dependency và cung cấp command/observable/signal cho template.
5. **Template**: trình bày ViewModel và phát event có tên dễ hiểu.

Không bắt buộc tạo năm file cho một tính năng nhỏ. Nếu component chỉ có một `computed` vài dòng, giữ cùng file có thể đơn giản hơn. Khi phép biến đổi có thể dùng lại, cần test riêng hoặc trở nên dài, đưa nó sang mô-đun TypeScript để **giảm liên kết với Angular**.

### 14.1. Dùng command có tên thay vì giải quyết nghiệp vụ trong `(click)`

~~~html
<!-- Hạn chế logic nhiều bước trong template: -->
<button type="button"
        (click)="selectedId = item.id; loading = true; load(item.id)">
  Xem
</button>
~~~

Thay bằng:

~~~html
<button type="button" (click)="selectProduct(item.id)">
  Xem
</button>
~~~

~~~ts
selectProduct(id: number): void {
  this.selectedProductId.set(id);
}
~~~

Sau đó pipeline (hoặc Effect/store) quan sát `selectedProductId` qua ranh giới rõ ràng để tải chi tiết. Nếu hành động cần gồm nhiều bước, phương thức có tên mô tả **ý định nghiệp vụ**, không phải một danh sách thao tác UI ẩn trong template.

### 14.2. Ưu tiên state bất biến có discriminant

~~~ts
type DetailVm =
  | { kind: 'idle' }
  | { kind: 'loading'; id: number }
  | { kind: 'success'; product: Product }
  | { kind: 'error'; id: number; message: string };
~~~

Kiểu union giúp mỗi nhánh template chỉ đọc field có ý nghĩa. Không cần rải nhiều field như `isLoading`, `hasError`, `currentProduct`, `isEmpty` với các tổ hợp đôi khi tự mâu thuẫn.

Với TypeScript strict và template type checking, Angular có thể hỗ trợ narrowing theo `@switch`. Tuy nhiên, nếu ViewModel vẫn cho phép tổ hợp state mâu thuẫn thì template không tự sửa được dữ liệu.

### 14.3. Tên ViewModel phản ánh điều người dùng thấy

Ưu tiên:

~~~ts
interface CheckoutVm {
  totalPriceText: string;
  canPlaceOrder: boolean;
  reasonDisabled: string | null;
}
~~~

thay vì:

~~~ts
interface UnclearVm {
  a: number;
  b: boolean;
  c: string | null;
}
~~~

Không nhất thiết mọi field phải kết thúc bằng `Text/Label`, nhưng tên nên rõ liệu nó là **dữ liệu domain**, **format trình bày** hay **quyết định cho phép thao tác**. Điều này giúp tránh tính lại các quy tắc ngầm ở template.

## 15. Anti-pattern và cách refactor

| Dấu hiệu trong code | Vì sao gây vấn đề | Hướng sửa |
| --- | --- | --- |
| Template gọi `getSortedItems()` mỗi lần render | Có thể tính toán/mảng mới liên tục | `computed` / hàm thuần trong `map` |
| Template chứa điều kiện quyền dài | Quy tắc khó reuse/test, dễ lệch giữa màn hình | Field `canEdit/canSubmit` từ ViewModel |
| Nhiều `AsyncPipe` vào một HTTP cold | Nhiều subscription có thể gửi nhiều GET | Một alias ViewModel hoặc shared source có owner |
| Getter tạo `http.get(...)` và template đọc getter | Thay đổi Observable reference khi change detection | Khai báo một field/pipeline ổn định |
| `subscribe` trong `subscribe` | Hủy/error/concurrency bị phân tán | `switchMap/concatMap/mergeMap/exhaustMap` |
| `tap` chứa `subscribe()` | Tác vụ phụ mất chủ sở hữu lifecycle | Mô hình side effect rõ ràng trong pipeline/Effect |
| `catchError` ngoài `switchMap` trên form lâu sống | Lỗi một request có thể kết thúc luôn nguồn form | Xử lý lỗi trong inner nếu cần tiếp tục |
| Seed `[]` để “hết loading” | Nhập nhằng giữa chưa tải và success empty | State `loading/success/error` |
| `startWith` cố định lúc tạo pipeline nhưng subscription muộn | Có thể seed giá trị cũ | `defer` khi cần đọc thời điểm subscribe |
| Dùng `shareReplay(1)` không invalidation | Replay dữ liệu đã cũ | Xác định owner/cache lifespan/refresh |
| Gọi `toSignal` nhiều lần trên cùng Observable | Tạo nhiều subscription ngoài dự kiến | Một Signal được lưu thành readonly field |
| Chỉ test template để kiểm tra sort/filter | Test chậm và phụ thuộc markup | Unit test hàm thuần / selector |
| Dùng `switchMap` cho lệnh thanh toán để “hủy lệnh trước” | Unsubscribe client không hoàn tác server | Concurrency policy và idempotency server |
| Sort local trên dữ liệu chỉ một trang nhưng báo sort toàn bộ | Người dùng hiểu sai phạm vi dữ liệu | Server sort hoặc gắn mô tả đúng |
| Template tự biến `error` thành mảng rỗng | Không thể phân biệt thất bại với không có kết quả | ViewModel union state, nhánh error rõ ràng |

## 16. Bài tập thực hành: refactor một trang Angular

### 16.1. Đề bài và giả định

Một trang quản lý công việc có:

- API `GET /api/tasks?q=...` trả danh sách `Task[]`.
- Người dùng nhập từ khóa tìm kiếm.
- Bộ lọc `all/active/completed` chỉ áp dụng **trên toàn bộ mảng API đã trả về**, không gọi HTTP mới khi đổi filter.
- Mỗi task gồm `id`, `title` và `completed`.
- Khi nhập từ khóa mới, kết quả từ khóa cũ không được hiển thị sau khi truy vấn mới có hiệu lực.
- Component hiển thị loading, lỗi và success trống với ý nghĩa riêng biệt.

Đoạn code ban đầu:

~~~ts
class TaskPage {
  tasks: Task[] = [];
  loading = false;

  onQueryChanged(query: string): void {
    this.loading = true;
    this.api.search(query).subscribe(tasks => {
      this.tasks = tasks;
      this.loading = false;
    });
  }

  showTask(task: Task, filter: string): boolean {
    return filter === 'all' ||
      (filter === 'completed' && task.completed) ||
      (filter === 'active' && !task.completed);
  }
}
~~~

~~~html
<input (input)="onQueryChanged(queryInput.value)"
       #queryInput />
@for (task of tasks; track task.id) {
  @if (showTask(task, selectedFilter)) {
    <p>{{ task.title }}</p>
  }
}
~~~

**Yêu cầu A — Phân tích:** chỉ ra tối thiểu năm hạn chế của cách viết ban đầu về subscription, lỗi, trạng thái, dữ liệu cũ, template và kiểm thử.

**Yêu cầu B — Thiết kế:** đề xuất `TaskViewModel` theo union state. Đặt biến đổi lọc trong hàm thuần, computed hoặc RxJS `map`. Không gọi `showTask` trong `@for`.

**Yêu cầu C — RxJS:** phác thảo pipeline `queryChanges$ → switchMap(HTTP) → state` và kết hợp `filterChanges$` để chỉ lọc local. Chỉ rõ vị trí `catchError` để người dùng tiếp tục tìm kiếm sau một lỗi.

**Yêu cầu D — Angular:** viết template chỉ chứa một ranh giới đọc state và các nhánh `loading/error/success`. Sử dụng `@for (...; track task.id)`, không gọi HTTP hay sort/filter trong template.

**Yêu cầu E — Kiểm thử:** nêu ít nhất năm test khác cấp để xác minh hàm lọc, error recovery, hủy request cũ, đổi filter không gọi HTTP, và cleanup khi destroy.

### 16.2. Bài tập đối chiếu phép biến đổi đồng bộ

Cho dữ liệu:

~~~ts
const tasks: Task[] = [
  { id: 'T1', title: 'Đọc tài liệu', completed: false },
  { id: 'T2', title: 'Viết test', completed: true },
  { id: 'T3', title: 'Review code', completed: false }
];
~~~

Với bộ lọc:

1. `'all'`: kết quả phải chứa những ID nào?
2. `'active'`: kết quả phải chứa những ID nào?
3. `'completed'`: kết quả phải chứa những ID nào?
4. Nếu mảng đầu vào rỗng do **API thành công** thì ViewModel phải ở trạng thái nào?
5. Nếu API **chưa trả kết quả** thì có được coi là success rỗng không?

Viết ít nhất hai assertion unit test cho phép lọc thuần và một assertion xác nhận dữ liệu nguồn không bị mutate.

### 16.3. Bài tập chọn `AsyncPipe` và `toSignal`

Một component chỉ đọc `vm$` trong một template, không có biến đổi Signal nào khác. Một component khác cần kết hợp dữ liệu HTTP với một Signal filter cục bộ và dùng kết quả trong nhiều `computed`.

**Câu hỏi:** lựa chọn cách đọc nào đơn giản hơn cho từng component, vì sao? Nêu một trường hợp `toSignal(requireSync: true)` không phù hợp và một trường hợp nhiều `AsyncPipe` vào HTTP cold tạo request trùng.

### 16.4. Bài tập lựa chọn chỗ đặt biến đổi

Đọc các ý tưởng sau và xác định đúng/sai theo ngữ nghĩa:

| Ý tưởng | Câu hỏi cần giải thích |
| --- | --- |
| Đặt `products.sort(...)` ngay trong template | Có mutate dữ liệu hay gây đánh giá lại không? |
| Dùng `computed` để gọi `http.get(...)` mỗi khi filter đổi | `computed` có phải nơi thực hiện side effect không? |
| Dùng `map` để tạo `{ canEdit, formattedPrice }` | Đây có phải phép biến đổi thuận lợi để test không? |
| Dùng `shareReplay(1)` cho danh sách phụ thuộc tài khoản mà không invalidation | Có nguy cơ replay state giữa các phiên không? |
| Đặt `catchError` trong inner `switchMap` cho form tìm kiếm | Sau lỗi có tiếp tục nhận từ khóa mới không? |
| Dùng hàm thuần lọc mảng rồi kiểm thử không render DOM | Có giảm liên kết với template không? |

### 16.5. Bài tập đánh giá kiến trúc

Hãy chọn một feature mình đang làm (tìm kiếm, danh sách đơn hàng, dashboard hoặc form). Viết ra:

1. **Nguồn sự kiện:** những Observable/Signals nào thay đổi?
2. **State chủ sở hữu:** component, facade service hay NgRx Store?
3. **Phép biến đổi thuần:** có thể tách thành hàm đầu vào/đầu ra nào?
4. **State hiển thị:** có cần `idle/loading/success/error` không?
5. **Ranh giới subscription:** ai subscribe và ai hủy?
6. **Kiểm thử:** phép tính nào test đồng bộ, luồng nào dùng marble, phần nào cần TestBed?

Đừng vội tạo tất cả thành nhiều file nếu chưa có nhu cầu. Thiết kế tốt là **đủ rõ để review và test**, không phải số lượng class nhiều nhất.

## 17. Gợi ý đáp án và cách refactor

### 17.1. Những vấn đề trong `TaskPage` ban đầu

- Mỗi `onQueryChanged` tạo một `subscribe` độc lập, không có chính sách hủy request cũ.
- Response đến muộn từ query cũ có thể ghi đè kết quả mới.
- Không có error handler; nếu HTTP lỗi thì `loading` có thể bị kẹt ở true.
- `loading` boolean và `tasks = []` không phân biệt chưa tải, lỗi và success rỗng.
- `showTask` gọi trong template theo từng phần tử qua các lần change detection.
- Quy tắc lọc bị trộn vào markup, khó test và reuse.
- Không có ranh giới lifecycle rõ ràng khi component bị destroy.
- Việc đổi filter có thể khiến template phải đánh giá lại toàn bộ hàm theo từng phần tử thay vì tính một danh sách hiển thị có owner.

### 17.2. Một hàm lọc thuần và ViewModel

~~~ts
interface Task {
  id: string;
  title: string;
  completed: boolean;
}

type TaskFilter = 'all' | 'active' | 'completed';

type TaskRemote =
  | { kind: 'loading' }
  | { kind: 'success'; tasks: Task[] }
  | { kind: 'error'; message: string };

type TaskVm =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'success'; tasks: Task[]; count: number };

function filterTasks(
  tasks: readonly Task[],
  filter: TaskFilter
): Task[] {
  return tasks.filter(task =>
    filter === 'all' ||
    (filter === 'active' && !task.completed) ||
    (filter === 'completed' && task.completed)
  );
}

function toTaskViewModel(
  remote: TaskRemote,
  filter: TaskFilter
): TaskVm {
  if (remote.kind === 'loading') return { kind: 'loading' };
  if (remote.kind === 'error') {
    return { kind: 'error', message: remote.message };
  }

  const visible = filterTasks(remote.tasks, filter);
  return {
    kind: 'success',
    tasks: visible,
    count: visible.length
  };
}
~~~

Hàm `filterTasks` không mutate mảng nguồn. Khi không có item phù hợp, ViewModel có `kind: 'success'` cùng `tasks: []`, không phải error.

### 17.3. Một pipeline điều phối đúng

~~~ts
import {
  catchError, combineLatest, distinctUntilChanged,
  map, of, startWith, switchMap
} from 'rxjs';

// queryChanges$: Observable<string>
// filterChanges$: Observable<TaskFilter>
// api.search(query): Observable<Task[]>
const remote$ = queryChanges$.pipe(
  map(query => query.trim()),
  distinctUntilChanged(),
  switchMap(query => api.search(query).pipe(
    map(tasks => ({
      kind: 'success',
      tasks
    } as TaskRemote)),
    startWith({ kind: 'loading' } as TaskRemote),
    catchError(() => of<TaskRemote>({
      kind: 'error',
      message: 'Không thể tải công việc.'
    }))
  ))
);

const vm$ = combineLatest([
  remote$,
  filterChanges$
]).pipe(
  map(([remote, filter]) =>
    toTaskViewModel(remote, filter)
  )
);
~~~

`filterChanges$` phải có giá trị khởi tạo hợp lệ (ví dụ từ `FormControl.valueChanges.pipe(startWith(control.value))`); nếu không, `combineLatest` sẽ chờ. Việc đổi filter chỉ kích hoạt `map` để tính lại ViewModel; nó **không subscribe HTTP mới** vì `switchMap(api.search)` nằm trên luồng query.

Nếu nguồn `queryChanges$` có thể chưa phát, thêm seed từ giá trị query hiện hành **tại nơi sở hữu form**. Nếu muốn chờ nhập, có thể thêm debounce với chính sách hủy phù hợp. Không tự đặt seed mảng rỗng của kết quả API để che việc chưa phát.

### 17.4. Một template đọc ViewModel

~~~html
@if (vm$ | async; as vm) {
  @switch (vm.kind) {
    @case ('loading') {
      <p role="status">Đang tải công việc...</p>
    }
    @case ('error') {
      <p role="alert">{{ vm.message }}</p>
    }
    @case ('success') {
      <p>{{ vm.count }} công việc.</p>
      @for (task of vm.tasks; track task.id) {
        <p>{{ task.title }}</p>
      } @empty {
        <p>Không có công việc phù hợp.</p>
      }
    }
  }
}
~~~

Giả định component standalone đã import `AsyncPipe`. Template không gọi HTTP, không gọi `filterTasks` trong `@for` và không cần biết bộ lọc được kết hợp thế nào.

### 17.5. Kết quả lọc và các test

| Filter | ID trả về |
| --- | --- |
| `all` | `T1, T2, T3` |
| `active` | `T1, T3` |
| `completed` | `T2` |

Nếu API trả thành công `[]`: ViewModel phải ở `success` với danh sách rỗng. Nếu API chưa trả: là `loading` (hoặc `idle` khi chưa bắt đầu), không được tự coi là success trống.

~~~ts
it('lọc active đúng và không sửa nguồn', () => {
  const source: Task[] = [
    { id: 'T1', title: 'Đọc', completed: false },
    { id: 'T2', title: 'Test', completed: true },
    { id: 'T3', title: 'Review', completed: false }
  ];
  const sourceIds = source.map(task => task.id);

  expect(filterTasks(source, 'active').map(t => t.id))
    .toEqual(['T1', 'T3']);
  expect(filterTasks(source, 'completed').map(t => t.id))
    .toEqual(['T2']);
  expect(source.map(task => task.id)).toEqual(sourceIds);
});
~~~

Nên thêm test lỗi rồi query mới thành công; request query cũ bị hủy; filter đổi không tạo GET; destroy dọn request; template hiển thị đúng state; và dữ liệu backend trả rỗng được biểu diễn đúng.

### 17.6. Lựa chọn `AsyncPipe` và `toSignal`

- Component chỉ có một ViewModel Observable và template đọc một nơi: **`AsyncPipe` với alias** thường đủ, không cần thêm Signal chỉ để thay cú pháp.
- Component có Signals cục bộ và nhiều phép dẫn xuất đồng bộ: **`toSignal` một lần, sau đó `computed`** có thể giúp giữ các dependency cùng một mô hình.
- `toSignal(requireSync: true)` không phù hợp khi nguồn HTTP chỉ phát sau khi nhận response và không có emission đồng bộ được bảo đảm.
- Nhiều `AsyncPipe` dùng vào cùng cold HTTP ở các vị trí khác nhau có thể tạo nhiều subscription/GET; hãy gom thành một ViewModel hoặc chia sẻ nguồn theo owner nếu thực sự nhiều consumer.

Không có công thức “AsyncPipe luôn tốt hơn Signal” hay ngược lại. Điều quan trọng là **ai tạo subscription, khi nào dữ liệu sẵn sàng, và đâu là state source of truth**.

### 17.7. Đánh giá các ý tưởng

1. **Sort trực tiếp trong template:** không nên; nếu gọi `sort` của array có thể mutate source, còn thực thi trong change detection làm chi phí khó kiểm soát.
2. **Computed gọi HTTP:** không nên. `computed` dành cho dẫn xuất thuần; side effect phải có owner và lifecycle riêng.
3. **`map` tạo `canEdit/formattedPrice`:** phù hợp khi là hàm thuần dựa trên đầu vào; dễ test và trình bày.
4. **`shareReplay` không invalidation theo user:** rủi ro replay dữ liệu sai phiên/cũ; cần scope và reset theo auth context.
5. **`catchError` trong inner `switchMap`:** thường đúng cho form tìm kiếm phải tiếp tục sống sau lỗi; ngoại lệ là nghiệp vụ muốn chấm dứt cả chuỗi.
6. **Hàm lọc thuần có test riêng:** rất phù hợp; giảm test phụ thuộc template và giúp dùng lại logic.

## 18. Checklist review trước khi merge

| Câu hỏi | Dấu hiệu đáp ứng |
| --- | --- |
| Template đang làm gì? | Chủ yếu hiển thị field ViewModel, nhánh state và phát sự kiện |
| Logic domain/filter/sort có nằm trong markup không? | Được đưa vào hàm thuần/selector/computed hoặc pipeline |
| Một phép tính được dùng nhiều lần có owner chưa? | Có ViewModel hoặc computed, không tính lại ở nhiều template |
| Có phân biệt loading, error, success trống không? | Kiểu state phản ánh đúng nghiệp vụ |
| HTTP có chạy khi đổi bộ lọc client-only không? | Không; chỉ luồng query cần làm mới dữ liệu mới gọi API |
| Query cũ có bị hủy đúng lúc không? | Vị trí debounce/switchMap phù hợp và có test |
| Có bao nhiêu subscription vào nguồn cold? | Một owner rõ ràng hoặc chia sẻ có chủ đích |
| `AsyncPipe`/`toSignal` có lifecycle rõ không? | Không subscribe thủ công ẩn trong template/getter |
| `requireSync` có thật sự được bảo đảm không? | Có emission đồng bộ cho mọi subscription hoặc dùng initialValue |
| Source có bị mutate bởi sort/filter không? | Hàm dẫn xuất tạo dữ liệu mới khi cần |
| Pure pipe có được dùng đúng phạm vi không? | Chỉ định dạng/biến đổi thuần, không làm side effect |
| Quyền UI có bị hiểu nhầm là quyền server không? | Backend vẫn xác thực và kiểm tra quyền ghi |
| Cache/replay có bị sai phiên/ngữ cảnh không? | Có chủ sở hữu, scope và invalidation |
| Logic có test ở cấp rẻ nhất không? | Unit test mapper/selector trước, marble cho thời gian, DOM test cho presentation |
| Test có dữ liệu đủ phân biệt hành vi không? | Ví dụ sort theo tên và giá cho ra hai thứ tự khác nhau |

**Kết luận:** Template Angular càng rõ khi nó càng ít phải **suy luận nghiệp vụ**. Hãy xây dựng một luồng dữ liệu có chủ sở hữu, dùng RxJS để điều phối sự kiện/bất đồng bộ, dùng hàm thuần hoặc selector/computed để tạo ViewModel, rồi để template chỉ đọc trạng thái và phát command. Khi đặt đúng ranh giới, ta không chỉ rút ngắn HTML mà còn có thể **kiểm chứng riêng từng phép biến đổi, thời điểm hủy request, phạm vi subscription và khả năng phục hồi sau lỗi** — những yếu tố quyết định độ tin cậy của ứng dụng Angular reactive.





