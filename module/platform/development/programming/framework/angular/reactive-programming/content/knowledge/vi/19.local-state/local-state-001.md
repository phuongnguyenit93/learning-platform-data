# Xác định state chỉ thuộc một component hoặc một luồng giao diện

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular có thể biểu diễn trạng thái bằng **Signals**, xử lý các sự kiện và yêu cầu bất đồng bộ bằng **RxJS**, và quản lý trạng thái rộng hơn qua **NgRx**. Trước khi chọn công cụ, cần trả lời một câu hỏi kiến trúc quan trọng hơn: **ai thực sự sở hữu state này, ai cần đọc/ghi nó, và state cần tồn tại bao lâu?**

Ví dụ, trạng thái “menu đang mở” thường chỉ thuộc một component. Ngược lại, một quy trình đặt hàng gồm ba bước có thể cần giữ dữ liệu khi component của từng bước bị thay thế, nhưng không nhất thiết phải tồn tại trên toàn ứng dụng. Đưa cả hai lên Store toàn cục sẽ tăng coupling và chi phí dọn state. Đặt cả hai trong từng component lại khiến dữ liệu của quy trình bị mất khi chuyển bước.

Bài thuộc chương **Trạng thái cục bộ**, tập trung vào cách **xác định state chỉ thuộc một component hoặc một luồng giao diện**, rồi lựa chọn phạm vi lưu trữ, API cập nhật, cơ chế chia sẻ và vòng đời. Các ví dụ kết hợp dữ liệu đồng bộ, HTTP bất đồng bộ, quyền sở hữu subscription và kiểm thử những chuyển đổi trạng thái quan trọng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại state theo **nơi sử dụng**, **người có quyền sửa**, **thời gian sống** và **yêu cầu khôi phục**.
2. Xác định trường hợp dùng `signal` của một component, nâng state lên component cha, hoặc cung cấp **service theo scope của một luồng giao diện**.
3. Phân biệt state cục bộ với **URL state**, **server state**, **state theo phiên** và **NgRx Store** để tránh có nhiều nguồn sự thật.
4. Thiết kế API với `WritableSignal` bên trong owner, `Signal<T>`/`computed` cho dữ liệu đọc và method/`output` cho thao tác ghi.
5. Gắn `toSignal`, `toObservable`, `AsyncPipe` và `takeUntilDestroyed` đúng scope để request hoặc polling không sống lâu hơn mục đích.
6. Nhận diện nhu cầu **giữ mọi event** khác với nhu cầu chỉ cần **snapshot state hiện tại**.
7. Viết test cho tính độc lập giữa hai component, tính dùng chung trong một flow, reset khi flow bị hủy và việc hủy request cũ.

## 2. State cục bộ là gì?

**State cục bộ** là dữ liệu mà **một thành phần giao diện hoặc một nhóm thành phần phục vụ cùng một thao tác/luồng** có quyền sở hữu rõ ràng. “Cục bộ” nói về **phạm vi trách nhiệm và vòng đời**, không chỉ về nơi khai báo một biến.

Ví dụ:

| State | Ai thường sở hữu? | Vòng đời phù hợp |
| --- | --- | --- |
| Tooltip đang hiển thị | Component tooltip | Từ lúc tooltip được tạo tới lúc bị hủy. |
| Một hàng của bảng đang mở rộng | Component bảng hoặc hàng | Tới khi bảng bị thay thế. |
| Bộ lọc tạm trong panel | Panel hoặc component cha của danh sách | Trong màn hình hiện tại. |
| Tab đang chọn trong một trang | Component cha trang | Trong phiên sử dụng trang; URL nếu cần deep link. |
| Bước hiện tại, bản nháp địa chỉ và lựa chọn vận chuyển | Owner của một luồng checkout | Trong toàn bộ checkout, xuyên các component bước. |
| Danh tính người đăng nhập | Auth/session service hoặc Store | Xuyên nhiều route/component; không chỉ một widget. |
| Sản phẩm đã lưu trên backend | Backend là nguồn sự thật | Phụ thuộc hợp đồng API, cache/invalidation. |

Một state không trở thành “global” chỉ vì **hai component** cùng đọc nó. Nếu hai component là con của một màn hình và bị hủy cùng màn hình, component cha hoặc service của màn hình có thể là owner hợp lý nhất.

### 2.1. Một nguyên tắc: owner nhỏ nhất nhưng đủ dài

> Đặt state ở **phạm vi nhỏ nhất bao phủ tất cả consumer hợp lệ** và có **vòng đời đủ dài cho công việc đang thực hiện**.

Phạm vi quá nhỏ làm mất dữ liệu khi consumer chuyển bước; phạm vi quá lớn làm dữ liệu cũ rò rỉ sang trang, phiên hoặc người dùng khác.

```text
App / session (root service, NgRx Store)
│
├── Route A / flow A (route provider hoặc shell component)
│   ├── Step A1  (component-local state)
│   ├── Step A2  (component-local state)
│   └── Summary  (đọc state thuộc flow A)
│
└── Route B / flow B
    ├── Filter panel
    └── Results list

Component A1 bị hủy:
  - State chỉ của A1 kết thúc.
  - State của flow A vẫn có thể tồn tại nếu owner flow còn sống.

Flow A bị hủy:
  - State và subscription do flow A sở hữu được dọn.
  - App/session state không tự biến mất.
```

Sơ đồ thể hiện **vòng đời mong muốn**. Vòng đời thực phụ thuộc chỗ bạn đặt Angular provider, component cha còn tồn tại hay không, cấu hình route và những subscription được tạo từ owner nào.

## 3. Bộ câu hỏi xác định quyền sở hữu

Trước khi viết `signal()`, đặt bốn câu hỏi:

1. **Ai đọc?** Một component, các component con cùng trang, nhiều trang độc lập hay toàn ứng dụng?
2. **Ai ghi?** Chỉ sự kiện UI tại một nơi, nhiều bước của cùng một flow, hay action từ nhiều feature?
3. **Sống bao lâu?** Đến khi đóng popup, rời trang, hoàn thành flow, logout hay reload trình duyệt?
4. **Có cần khôi phục/chia sẻ không?** Back/forward URL, link chia sẻ, refresh trang, mở tab khác hoặc khôi phục sau lỗi mạng?

Sau đó chọn:

| Điều kiện | Điểm khởi đầu hợp lý |
| --- | --- |
| Chỉ một component đọc/ghi, không cần lưu khi nó biến mất. | `signal` field trong component. |
| Một component cha và các con cần phối hợp, tất cả cùng vòng đời. | State ở component cha, truyền giá trị/command qua `input`/`output`. |
| Nhiều component trong một flow cần đọc/ghi và có các bước bị tạo/hủy. | Service được provide theo **flow/route/shell**, không mặc định root. |
| Bộ lọc cần chia sẻ qua URL hoặc Back/Forward. | URL query/path params là nguồn sự thật hoặc được đồng bộ có chính sách rõ. |
| Dữ liệu phải tồn tại sau reload hoặc trên thiết bị khác. | Backend, lưu trữ bền vững hoặc API persistence; Signal chỉ giữ bản xem hiện tại. |
| State liên quan nhiều feature và có action/reducer chung. | Cân nhắc NgRx hoặc service toàn ứng dụng. |

**Không có quy tắc “hơn hai component thì dùng NgRx”.** Phạm vi phụ thuộc nghiệp vụ và vòng đời; số lượng component chỉ là một tín hiệu để xem xét.

## 4. Trường hợp A: state thực sự chỉ thuộc một component

Một panel trợ giúp có nút mở/đóng. Không feature nào khác cần biết panel có mở hay không:

```ts
// help-panel.component.ts
import {
  ChangeDetectionStrategy, Component, computed, signal
} from '@angular/core';

@Component({
  selector: 'app-help-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button
      type="button"
      [attr.aria-expanded]="isOpen()"
      (click)="toggle()"
    >
      {{ buttonLabel() }}
    </button>

    @if (isOpen()) {
      <section aria-label="Hướng dẫn">
        <p>Nội dung hướng dẫn cho màn hình hiện tại.</p>
        <button type="button" (click)="close()">Đóng</button>
      </section>
    }
  `
})
export class HelpPanelComponent {
  readonly isOpen = signal(false);
  readonly buttonLabel = computed(() =>
    this.isOpen() ? 'Ẩn hướng dẫn' : 'Xem hướng dẫn'
  );

  toggle(): void {
    this.isOpen.update(current => !current);
  }

  close(): void {
    this.isOpen.set(false);
  }
}
```

Ở đây `isOpen` có một owner rõ ràng: instance `HelpPanelComponent`. Hai instance panel được tạo ở hai vị trí có **hai Signal riêng**, không làm ảnh hưởng lẫn nhau. Khi Angular hủy một instance, state này không cần lưu ở root service hay Store để phục vụ component khác.

**Phân biệt:** `buttonLabel` là **giá trị dẫn xuất**, nên dùng `computed`, không tạo thêm writable signal và một effect để tự chép nhãn. Các thao tác `toggle()/close()` là **event handlers**, nơi quyền ghi được tập trung.

### 4.1. Một widget có nhiều state vẫn có thể là local

Một bảng có thể giữ `expandedRowId`, `sortDirection`, `pageSize` và `isSettingsOpen`. Số lượng field **không quyết định** việc phải chuyển sang Store. Nếu tất cả chỉ phục vụ một bảng đang hiển thị, component hoặc một helper state theo scope bảng vẫn là lựa chọn hợp lý.

```ts
import { computed, signal } from '@angular/core';

type SortDirection = 'asc' | 'desc';

const expandedRowId = signal<number | null>(null);
const sortDirection = signal<SortDirection>('asc');

const hasExpandedRow = computed(() => expandedRowId() !== null);

function expandOrCollapse(id: number): void {
  expandedRowId.update(current => current === id ? null : id);
}
```

Không đặt state “hàng đang mở rộng” vào NgRx chỉ vì dữ liệu **của các hàng** được lấy từ một Store chung. **Server/Store data** và **UI presentation state** có thể có owner khác nhau.

## 5. Trường hợp B: hai component cần chia sẻ state trong một màn hình

Giả sử `FilterBarComponent` cho người dùng gõ từ khóa, còn `ResultsListComponent` hiển thị kết quả. Bộ lọc là state của **màn hình**, không phải của riêng input và không nhất thiết là state toàn ứng dụng.

Thay vì để hai component cùng sửa một root service tùy ý, ta có thể **nâng state lên component cha**:

```text
                 ResultsPageComponent (owner)
                    query: WritableSignal
                           │
        ┌──────────────────┴──────────────────┐
        ▼                                     ▼
FilterBarComponent                     ResultsListComponent
input(query)                            input(query)
output(queryChange) ───> parent.set(query)

Parent là nơi duy nhất ghi state; các con nhận giá trị và phát ý định.
```

### 5.1. Component con phát ý định qua `output()`

```ts
// filter-bar.component.ts
import {
  ChangeDetectionStrategy, Component, input, output
} from '@angular/core';

@Component({
  selector: 'app-filter-bar',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="product-query">Từ khóa sản phẩm</label>
    <input
      id="product-query"
      [value]="query()"
      (input)="onInput($event)"
    />
  `
})
export class FilterBarComponent {
  readonly query = input.required<string>();
  readonly queryChange = output<string>();

  onInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this.queryChange.emit(value);
  }
}
```

`query` là **input signal chỉ đọc**, không phải nơi để component con gọi `set`. `queryChange` là output báo một **ý định thay đổi**; component cha quyết định có ghi state hay cần kiểm tra/chuẩn hóa dữ liệu trước.

### 5.2. Component danh sách nhận dữ liệu, không sở hữu bộ lọc

```ts
// results-list.component.ts
import { Component, input } from '@angular/core';

@Component({
  selector: 'app-results-list',
  standalone: true,
  template: `<p>Đang lọc theo: {{ query() || 'Tất cả' }}</p>`
})
export class ResultsListComponent {
  readonly query = input.required<string>();
}
```

Ở ví dụ tối giản này, danh sách chỉ minh họa việc nhận filter; việc tải kết quả HTTP được xử lý riêng ở phần sau.

### 5.3. Component cha sở hữu state dùng chung

```ts
// results-page.component.ts
import { Component, computed, signal } from '@angular/core';
import { FilterBarComponent } from './filter-bar.component';
import { ResultsListComponent } from './results-list.component';

@Component({
  selector: 'app-results-page',
  standalone: true,
  imports: [FilterBarComponent, ResultsListComponent],
  template: `
    <app-filter-bar
      [query]="query()"
      (queryChange)="onQueryChange($event)"
    />
    <app-results-list [query]="normalizedQuery()" />
  `
})
export class ResultsPageComponent {
  readonly query = signal('');
  readonly normalizedQuery = computed(() => this.query().trim());

  onQueryChange(value: string): void {
    this.query.set(value);
  }
}
```

Luồng dữ liệu là **một chiều**: cha đưa giá trị xuống; con phát event lên; cha cập nhật Signal. Không có nhu cầu tạo service root chỉ để hai component con cùng biết một chuỗi.

### 5.4. Khi nào cách nâng state lên cha không còn thuận tiện?

Nếu một flow có nhiều component anh em, các bước xuất hiện theo điều kiện và nhiều tầng trung gian phải truyền input/output không liên quan đến mình (**prop drilling**), một service theo scope của flow thường rõ hơn. Nhưng nếu chỉ có cha và hai con, việc truyền input/output vẫn làm quyền sở hữu hiển nhiên và dễ test.

## 6. Trường hợp C: state chỉ thuộc *một luồng giao diện* nhiều bước

Ví dụ quy trình checkout gồm các bước **địa chỉ → thanh toán → xác nhận**. Người dùng chuyển qua lại giữa các bước; component của một bước có thể bị hủy và tạo lại. Bản nháp địa chỉ và lựa chọn hiện tại phải sống **qua lần chuyển bước**, nhưng không nhất thiết phải được giữ trên toàn ứng dụng.

Thay vì đặt mọi dữ liệu vào một root service, tạo **flow-scoped service**.

### 6.1. Service với quyền ghi được kiểm soát

```ts
// checkout-flow.state.ts
import { Injectable, computed, signal } from '@angular/core';

export type CheckoutStep = 'shipping' | 'payment' | 'review';

export interface ShippingDraft {
  recipient: string;
  address: string;
}

@Injectable()
export class CheckoutFlowState {
  private readonly stepState = signal<CheckoutStep>('shipping');
  private readonly shippingState = signal<ShippingDraft>({
    recipient: '',
    address: ''
  });
  private readonly paymentState = signal<'card' | 'cash'>('cash');

  readonly step = this.stepState.asReadonly();
  readonly shipping = this.shippingState.asReadonly();
  readonly paymentMethod = this.paymentState.asReadonly();

  readonly canReview = computed(() => {
    const draft = this.shippingState();
    return draft.recipient.trim().length > 0 &&
      draft.address.trim().length > 0;
  });

  updateShipping(patch: Partial<ShippingDraft>): void {
    this.shippingState.update(current => ({ ...current, ...patch }));
  }

  choosePayment(method: 'card' | 'cash'): void {
    this.paymentState.set(method);
  }

  goTo(step: CheckoutStep): void {
    if (step === 'review' && !this.canReview()) return;
    this.stepState.set(step);
  }

  reset(): void {
    this.stepState.set('shipping');
    this.shippingState.set({ recipient: '', address: '' });
    this.paymentState.set('cash');
  }
}
```

Service giữ **writable signal ở private**, chỉ công bố `Signal<T>` read-only và các method theo **ý định nghiệp vụ**. Điều này ngăn component bất kỳ tự đặt `step = 'review'` khi địa chỉ chưa hợp lệ.

**Bất biến:** `updateShipping` tạo object mới bằng spread; không mutate `shipping()` tại chỗ. `asReadonly()` bảo vệ **API Signal**, nhưng không deep-freeze object. Kiểu và quy ước không sửa object do service trả ra vẫn quan trọng.

### 6.2. Provider ở component cha đại diện flow

```ts
// checkout-page.component.ts
import { Component, inject } from '@angular/core';
import { CheckoutFlowState } from './checkout-flow.state';
import { ShippingStepComponent } from './shipping-step.component';
import { PaymentStepComponent } from './payment-step.component';
import { ReviewStepComponent } from './review-step.component';

@Component({
  selector: 'app-checkout-page',
  standalone: true,
  imports: [
    ShippingStepComponent,
    PaymentStepComponent,
    ReviewStepComponent
  ],
  providers: [CheckoutFlowState],
  template: `
    @switch (flow.step()) {
      @case ('shipping') { <app-shipping-step /> }
      @case ('payment')  { <app-payment-step /> }
      @case ('review')   { <app-review-step /> }
    }
  `
})
export class CheckoutPageComponent {
  readonly flow = inject(CheckoutFlowState);
}
```

`providers: [CheckoutFlowState]` tạo **một instance service cho mỗi instance của CheckoutPageComponent**. Các component con trong cây view có thể inject cùng instance. Khi chuyển bước bằng `@switch`, một bước bị hủy nhưng **CheckoutPageComponent vẫn tồn tại**, vì vậy draft tiếp tục được giữ.

### 6.3. Component bước sử dụng cùng flow

```ts
// shipping-step.component.ts
import { Component, inject } from '@angular/core';
import { CheckoutFlowState } from './checkout-flow.state';

@Component({
  selector: 'app-shipping-step',
  standalone: true,
  template: `
    <label>
      Người nhận
      <input
        [value]="flow.shipping().recipient"
        (input)="changeRecipient($event)"
      />
    </label>
    <label>
      Địa chỉ
      <input
        [value]="flow.shipping().address"
        (input)="changeAddress($event)"
      />
    </label>
    <button type="button" (click)="next()">Tiếp tục</button>
  `
})
export class ShippingStepComponent {
  readonly flow = inject(CheckoutFlowState);

  changeRecipient(event: Event): void {
    this.flow.updateShipping({
      recipient: (event.target as HTMLInputElement).value
    });
  }

  changeAddress(event: Event): void {
    this.flow.updateShipping({
      address: (event.target as HTMLInputElement).value
    });
  }

  next(): void {
    if (this.flow.canReview()) this.flow.goTo('payment');
  }
}
```

```ts
// payment-step.component.ts
import { Component, inject } from '@angular/core';
import { CheckoutFlowState } from './checkout-flow.state';

@Component({
  selector: 'app-payment-step',
  standalone: true,
  template: `
    <p>Thanh toán: {{ flow.paymentMethod() }}</p>
    <button type="button" (click)="flow.choosePayment('card')">
      Dùng thẻ
    </button>
    <button type="button" (click)="flow.choosePayment('cash')">
      Tiền mặt
    </button>
    <button type="button" (click)="flow.goTo('shipping')">
      Quay lại
    </button>
    <button type="button" (click)="flow.goTo('review')">
      Kiểm tra đơn
    </button>
  `
})
export class PaymentStepComponent {
  readonly flow = inject(CheckoutFlowState);
}
```

```ts
// review-step.component.ts
import { Component, inject } from '@angular/core';
import { CheckoutFlowState } from './checkout-flow.state';

@Component({
  selector: 'app-review-step',
  standalone: true,
  template: `
    <p>Người nhận: {{ flow.shipping().recipient }}</p>
    <p>Địa chỉ: {{ flow.shipping().address }}</p>
    <p>Thanh toán: {{ flow.paymentMethod() }}</p>
    <button type="button" (click)="flow.goTo('shipping')">
      Sửa địa chỉ
    </button>
  `
})
export class ReviewStepComponent {
  readonly flow = inject(CheckoutFlowState);
}
```

Trong ví dụ, không có dữ liệu checkout nào bắt buộc phải được đưa vào Store toàn cục. Cả ba component bước dùng chung **một state owner**, vòng đời là trang checkout.

**Giới hạn:** Đây chỉ là **bản nháp giao diện**, chưa có hành vi “Đặt hàng” hay thanh toán thật. Những thao tác ghi đơn hàng cần API, xác nhận server, xử lý lỗi và idempotency; không đặt POST vào `computed` hoặc chỉ suy từ việc chuyển sang bước `review`.

## 7. Nếu các bước checkout là *các route con*?

Nếu luồng được thể hiện bằng nhiều route con như `/checkout/shipping` và `/checkout/payment`, cần chú ý: khi điều hướng, **component đại diện trang** có thể bị hủy nếu cấu hình route thay thế nó. Provider gắn với một component bị hủy **không còn là nơi lưu đủ dài**.

Trong trường hợp đó, có thể provide service ở **route cha**:

```ts
// checkout.routes.ts
import { Routes } from '@angular/router';
import { CheckoutFlowState } from './checkout-flow.state';
import { ShippingStepComponent } from './shipping-step.component';
import { PaymentStepComponent } from './payment-step.component';
import { ReviewStepComponent } from './review-step.component';

export const checkoutRoutes: Routes = [
  {
    path: 'checkout',
    providers: [CheckoutFlowState],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'shipping' },
      { path: 'shipping', component: ShippingStepComponent },
      { path: 'payment', component: PaymentStepComponent },
      { path: 'review', component: ReviewStepComponent }
    ]
  }
];
```

Các route con dùng **route-level injector** do route cha cung cấp, giúp chia sẻ một instance state **trong scope route tương ứng** thay vì mỗi component bước tự tạo state mới.

**Lưu ý vòng đời thật:** Việc hủy một *routed component* không đồng nghĩa Angular đã hủy *route EnvironmentInjector*. Angular Router có thể giữ injector của route trong cấu hình route và tái sử dụng khi điều hướng; không nên hứa rằng “rời URL `/checkout` là route provider luôn được destroy ngay”. Nếu nghiệp vụ yêu cầu xóa draft tuyệt đối ngay lúc rời flow, hãy có **lệnh `reset()`/exit rõ ràng** hoặc một shell component sở hữu vòng đời chắc chắn; kiểm thử navigation/back/forward và chính sách reuse của ứng dụng.

### 7.1. Khi nào chọn shell component thay route provider?

Nếu một `CheckoutShellComponent` là component cha của các step và **được giữ khi điều hướng giữa các child route**, có thể đặt service trong `providers` của shell. Khi shell thực sự bị hủy, component-scoped service được dọn cùng injector của nó. Điều này phù hợp với flow có bắt đầu/kết thúc gắn với một view cha rõ ràng.

**Không** mặc định đặt `providedIn: 'root'` chỉ vì các bước là route khác nhau. Root service tồn tại qua nhiều flow, dẫn tới nguy cơ draft từ lần checkout trước lộ ra ở lần checkout sau nếu quên reset.

## 8. State cục bộ khác state trên URL và backend

Phân biệt ba loại dữ liệu thường bị trộn:

### 8.1. Transient UI state

“Modal đang mở”, “accordion đang mở hàng số 7” thường **không cần khôi phục sau reload**. Signal trong component là đủ.

### 8.2. Navigable/shareable state

“Đang ở trang 4 của danh sách”, “bộ lọc sản phẩm = laptop”, “tab = reviews” có thể cần **Back/Forward** hoặc chia sẻ đường link. Khi đó URL query/path params nên được xem là nguồn sự thật hoặc được đồng bộ hai chiều theo chính sách rõ.

```ts
// Ví dụ đọc query param từ ActivatedRoute:
import { ActivatedRoute } from '@angular/router';
import { map } from 'rxjs';

function observePage(route: ActivatedRoute) {
  return route.queryParamMap.pipe(
    map(params => {
      const raw = Number(params.get('page') ?? '1');
      return Number.isInteger(raw) && raw > 0 ? raw : 1;
    })
  );
}
```

Nếu cứ giữ một Signal `page` không liên hệ URL trong khi nút Back/Forward cũng đổi URL, sẽ có **hai nguồn sự thật**. Thường chọn URL làm owner của trạng thái điều hướng; Signal hoặc Observable chỉ là biểu diễn đọc từ URL. Để ghi, gọi `Router.navigate` với `queryParams` phù hợp, tránh có hai chiều tự cập nhật lẫn nhau vô hạn.

### 8.3. Server state và dữ liệu cần bền vững

Danh sách đơn hàng, số dư, trạng thái thanh toán được xác nhận là **dữ liệu từ server**. Component có thể giữ cache hay bản nháp tạm để hiển thị, nhưng **backend mới là nguồn sự thật** sau khi mutation thành công. Không xem `signal(orderStatus)` là bằng chứng server đã nhận một yêu cầu.

Khi user reload, memory state ở component/service thường mất. Nếu cần khôi phục draft, phải thiết kế lưu phù hợp — ví dụ backend draft ID hoặc browser storage có quy tắc riêng — thay vì chuyển toàn bộ state cục bộ lên root service và mong nó sống qua reload.

**An toàn dữ liệu:** Draft địa chỉ/thanh toán có thể nhạy cảm. Nếu lưu vào URL hoặc storage, phải xác định rõ trường nào được phép lưu, thời hạn và người có quyền truy cập. Không để thông tin thẻ hoặc token bí mật trong query string chỉ để dễ khôi phục flow.

## 9. Một state owner, nhiều giá trị dẫn xuất

Chọn scope đúng chưa đủ; trong scope đó cũng nên có **một nguồn sự thật cho mỗi dữ liệu**. Nếu danh sách sản phẩm và bộ lọc đã là state, **số lượng được lọc** hoặc **tổng tiền** thường là `computed`.

```ts
import { computed, signal } from '@angular/core';

interface Product {
  id: number;
  title: string;
  priceVnd: number;
}

const products = signal<readonly Product[]>([
  { id: 1, title: 'Bàn làm việc', priceVnd: 500_000 },
  { id: 2, title: 'Ghế', priceVnd: 200_000 }
]);

const query = signal('');
const visibleProducts = computed(() => {
  const normalized = query().trim().toLocaleLowerCase('vi-VN');
  return products().filter(product =>
    product.title.toLocaleLowerCase('vi-VN').includes(normalized)
  );
});

const visibleCount = computed(() => visibleProducts().length);

query.set('ghế');
console.log(visibleCount()); // 1.
```

`computed` **đọc Signal và tính toán thuần**, không tự gọi HTTP hay ghi lại Signal khác. Nó lazy/memoized; **không** là nơi phù hợp để đếm từng event hoặc tạo request bất đồng bộ.

Khi cập nhật object/mảng, luôn tạo tham chiếu mới:

```ts
products.update(current => [
  ...current,
  { id: 3, title: 'Đèn bàn', priceVnd: 100_000 }
]);
```

Không dùng `products().push(...)` hoặc sửa object con trực tiếp; mặc định equality của Signal dựa trên `Object.is` và thay đổi tại chỗ có thể không được các consumer nhận diện đúng.

## 10. State cục bộ và Reactive Forms

Form của một component thường đã có **mô hình trạng thái riêng** qua `FormControl`/`FormGroup`: giá trị hiện tại, touched, dirty, pending, valid và errors. Không cần chép từng field FormControl vào một writable Signal nếu không có mục tiêu rõ, vì dễ hình thành **hai nguồn sự thật**.

```ts
// contact-form.component.ts
import { Component } from '@angular/core';
import {
  FormControl, FormGroup, ReactiveFormsModule, Validators
} from '@angular/forms';

@Component({
  selector: 'app-contact-form',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()">
      <label>
        Email
        <input type="email" formControlName="email" />
      </label>
      <button type="submit" [disabled]="form.invalid">
        Gửi
      </button>
    </form>
  `
})
export class ContactFormComponent {
  readonly form = new FormGroup({
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email]
    })
  });

  submit(): void {
    if (this.form.invalid) return;
    const email = this.form.controls.email.value;
    console.log('Submit intent:', email);
    // Tầng service / command handler tiếp nhận thao tác ghi thật.
  }
}
```

Ở ví dụ này, `FormGroup` là owner của **trạng thái nhập liệu cục bộ**. Callback `submit()` là một **event nghiệp vụ**; nếu gửi HTTP thật, cần service và chính sách loading/error/cancel phù hợp. `ReactiveFormsModule` đã cung cấp cơ chế event/value state cho form; không cần tạo một Signal giữ cùng email chỉ để “dùng Signals”.

**Khi form là một bước của wizard**, có thể chuyển *bản nháp hợp lệ* vào flow service khi chuyển bước. Khi bước bị tạo lại, nó khởi tạo form từ draft. Hãy chọn **một chiều đồng bộ rõ ràng** và tránh `valueChanges` ↔ Signal tự ghi qua lại không điều kiện.

## 11. Dữ liệu bất đồng bộ của một màn hình: giữ request ở đúng scope

Màn hình danh sách sản phẩm có query cục bộ và request HTTP theo query mới nhất. UI có thể dùng Signal cho query/state hiện tại; RxJS chịu trách nhiệm debounce và hủy inner request.

### 11.1. Component sở hữu search state

```ts
// local-product-search.component.ts
import { Component, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, startWith, switchMap
} from 'rxjs';

interface ProductDto {
  id: number;
  title: string;
}

type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; items: readonly ProductDto[] }
  | { status: 'error'; query: string; message: string };

@Component({
  selector: 'app-local-product-search',
  standalone: true,
  template: `
    <label>
      Tìm sản phẩm
      <input [value]="query()" (input)="changeQuery($event)" />
    </label>

    <p>Trạng thái: {{ state().status }}</p>
    <p>Số kết quả: {{ resultCount() }}</p>
  `
})
export class LocalProductSearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  private readonly results$ = toObservable(this.query).pipe(
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) return of<SearchState>({ status: 'idle' });

      return this.http.get<readonly ProductDto[]>('/api/products', {
        params: { q: query }
      }).pipe(
        map((items): SearchState => ({
          status: 'success', query, items
        })),
        catchError(() => of<SearchState>({
          status: 'error',
          query,
          message: 'Không tải được sản phẩm'
        })),
        startWith({ status: 'loading', query } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.results$, {
    initialValue: { status: 'idle' } as SearchState
  });

  readonly resultCount = computed(() => {
    const current = this.state();
    return current.status === 'success' ? current.items.length : 0;
  });

  changeQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
```

Ở đây có sự tách biệt:

1. `query` là **state đồng bộ do component sở hữu**, đọc ngay bằng `query()`.
2. `toObservable` kết nối Signal với RxJS và phản ánh **giá trị đã ổn định**, không phải nhật ký mọi phím bấm.
3. `debounceTime` giới hạn request khi người dùng nhập nhanh; `switchMap` chuyển sang request mới, hủy subscription inner cũ còn chờ.
4. `catchError` nằm **trong inner HTTP**, giúp lỗi của một lần tìm kiếm không kết thúc cả luồng query.
5. `toSignal` **subscribe ngay khi được tạo** trong injection context của component và mặc định dọn subscription khi context bị hủy.
6. `resultCount` là giá trị dẫn xuất thuần, không gọi HTTP hoặc thay đổi state.

Với màn hình này, **không cần đưa query lên NgRx Store** nếu không nơi nào khác cần nó. Ngay cả khi dữ liệu sản phẩm dùng chung ở mức feature, trạng thái ô tìm kiếm đang nhập vẫn có thể là local.

### 11.2. Khi màn hình rời đi, request cũ được xử lý thế nào?

Khi Angular hủy component, subscription do `toSignal` sở hữu mặc định được dọn theo context; phần HTTP còn chờ có thể được hủy ở client. `switchMap` cũng hủy subscription inner của query cũ khi có query mới.

**Giới hạn:** Hủy HTTP ở client không có nghĩa server chưa nhận hoặc xử lý request. Đối với yêu cầu đọc dữ liệu (GET), `switchMap` thường phù hợp để tránh kết quả lỗi thời; đối với thao tác ghi quan trọng, không dùng `switchMap` nếu nghiệp vụ đòi **xử lý mọi lệnh** mà không được chủ động loại bỏ.

### 11.3. Trường hợp nhiều component cùng dùng một request

Nếu một widget biểu đồ và một widget KPI cùng cần response, hãy xác định chúng có **cùng resource và cùng vòng đời** không. Có thể đặt stream ở flow-scoped service và sử dụng `shareReplay({ bufferSize: 1, refCount: true })` để chia sẻ một upstream request, nhưng:

- `shareReplay` chỉ chia sẻ subscriber vào **cùng Observable instance**.
- `refCount: true` thường hủy upstream chưa hoàn thành khi consumer cuối rời; **không tự xóa kết quả HTTP đã hoàn thành** khỏi cache của cùng instance.
- `refCount: false` có thể giữ nguồn vô hạn như polling chạy sau khi không còn view.
- “Cần share request” khác “cần state toàn ứng dụng”; cả hai widget có thể chỉ thuộc một màn hình.

Hãy chọn **owner của shared stream** theo mục tiêu, không thêm `shareReplay` như một cách che dấu subscription trùng hoặc thiết kế cache không có chính sách làm mới.

## 12. Event của UI khác snapshot state

Một số trạng thái địa phương chỉ cần giá trị mới nhất: dialog đang mở, tab đang chọn, query đang nhập. Một số thao tác lại cần được xử lý **mỗi lần phát sinh**: nhấn “Thêm vào giỏ”, gửi form, phát log audit hoặc xác nhận một bước trong flow.

```text
Ba lần bấm nút
    │
    ├── state: quantity 0 -> 1 -> 2 -> 3
    │      UI có thể chỉ cần trạng thái ổn định = 3
    │
    └── event: AddItem #1, #2, #3
           Backend có thể cần xử lý đủ từng command
```

`toObservable(signal)` đi qua cơ chế effect/stabilization của Angular; nhiều `set` đồng bộ có thể chỉ bộc lộ giá trị **cuối**. Vì vậy **không dùng nó như nguồn event bắt buộc giữ từng thao tác**.

Nếu một thao tác cần event rõ ràng, phát tại handler/command owner:

```ts
import { Subject } from 'rxjs';

interface AddItemEvent {
  productId: number;
  sequence: number;
}

const addItemSubject = new Subject<AddItemEvent>();
const addItemEvents$ = addItemSubject.asObservable();

let sequence = 0;

function requestAddItem(productId: number): void {
  addItemSubject.next({
    productId,
    sequence: ++sequence
  });
}
```

Ví dụ dùng `Subject` minh họa luồng **event trong bộ nhớ**, không bảo đảm bền vững nếu subscriber chưa nghe, route bị hủy hoặc trang reload. Khi mỗi event cần được backend xác nhận, phải có owner gửi và queue/ACK/idempotency phù hợp.

### 12.1. Ai xử lý event nếu component đóng?

Nếu event chỉ có nghĩa khi UI còn mở (như đóng tooltip), component có thể sở hữu consumer. Nếu event phải hoàn tất **dù component biến mất** (ví dụ xác nhận đơn đã được gửi), không buộc owner của công việc vào component chỉ bằng một subscription `takeUntilDestroyed`; cần service hoặc Effect với scope và chính sách tiếp tục/hủy rõ ràng.

**Vòng đời state và vòng đời lệnh có thể khác nhau.** Trạng thái input là local; lệnh ghi order sau khi người dùng xác nhận có thể thuộc backend/feature effect có vòng đời dài hơn.

## 13. Khi nào cần NgRx, và khi nào không?

NgRx hữu ích cho state có **hợp đồng toàn feature/toàn ứng dụng**, nhiều nơi cùng đọc/ghi và yêu cầu chuyển đổi qua action/reducer/selector rõ ràng. Nhưng **“đang dùng NgRx trong dự án” không có nghĩa mọi state UI phải nằm trong Store**.

Ví dụ ứng dụng thương mại:

| Dữ liệu | Owner gợi ý | Vì sao |
| --- | --- | --- |
| Hover một sản phẩm, modal chi tiết đang mở | Component | Chỉ là UI trình bày. |
| Bộ lọc tạm khi đang mở panel | Component/page | Không nơi khác cần ghi. |
| Bộ lọc áp dụng cần Back/Forward | URL/route | Cần điều hướng và deep link. |
| Bản nháp nhiều bước checkout | Flow-scoped service | Chia sẻ xuyên bước, kết thúc khi flow hoàn tất. |
| Danh tính/phiên đăng nhập | Auth service hoặc Store | Nhiều feature sử dụng, vòng đời theo phiên. |
| Số lượng giỏ hàng có quyền sửa từ nhiều màn hình | Store hoặc domain service có API rõ | Shared domain state. |
| Danh sách sản phẩm từ API | Server + cache có owner | Có refresh, lỗi và quyền truy cập. |
| Trạng thái POST checkout | Effect/service chịu trách nhiệm gửi | Cần server ACK, retry và chống gửi trùng. |

### 13.1. Đừng copy state từ Store sang local Signal chỉ để tạo thêm owner

```ts
import { signal } from '@angular/core';

// Ý tưởng KHÔNG NÊN nếu localCart và Store đều được phép ghi:
const localCart = signal<readonly { productId: number }[]>([]);
// effect(() => localCart.set(store.selectSignal(selectCart)()));
// Sau đó một nút lại gọi localCart.update(...).
```

Nếu Store là nguồn sự thật, ưu tiên selector hoặc `store.selectSignal` để **đọc state Store**; các thao tác ghi qua action/domain API. Local Signal chỉ nên giữ thứ thật sự thuộc UI, chẳng hạn `selectedCartTab` hay `isCouponPanelOpen`.

```ts
import { Component, computed, inject, signal } from '@angular/core';
import { Store } from '@ngrx/store';

interface CartLine { productId: number; quantity: number }
interface AppState { cart: { lines: readonly CartLine[] } }
const selectCart = (state: AppState) => state.cart;

@Component({
  selector: 'app-cart-presentation',
  standalone: true,
  template: `
    <p>Giỏ có sản phẩm: {{ hasItems() }}</p>
    <button type="button" (click)="toggleCouponPanel()">
      Hiện/ẩn mã giảm giá
    </button>
    @if (isCouponPanelOpen()) { <p>Nhập mã giảm giá tại đây.</p> }
  `
})
export class CartPresentationComponent {
  private readonly store = inject(Store<AppState>);
  readonly isCouponPanelOpen = signal(false);
  readonly cart = this.store.selectSignal(selectCart);
  readonly hasItems = computed(() => this.cart().lines.length > 0);

  toggleCouponPanel(): void {
    this.isCouponPanelOpen.update(open => !open);
  }
}
```

Ví dụ giả định ứng dụng đã cấu hình NgRx Store với state có dạng `AppState`. State giỏ hàng có owner rõ là Store; `isCouponPanelOpen` chỉ thuộc component, còn `hasItems` suy ra thuần từ selector và không tạo một bản sao ghi được của giỏ hàng.

### 13.2. Effect phải có owner riêng

NgRx Effect được đăng ký theo ứng dụng/feature, không tự hủy HTTP chỉ vì một component đọc Store rời đi. Nếu một request chỉ còn có nghĩa khi màn hình tồn tại, nên có chính sách cancel theo route/action hoặc chuyển owner sang service có scope màn hình. Nếu request phải hoàn tất dù rời màn hình, scope Effect dài hơn có thể đúng.

Không trông chờ **cơ chế local state** sẽ tự quyết định vòng đời mọi I/O trong toàn ứng dụng.

## 14. Cleanup, reset và điều kiện kết thúc flow

**State local trong bộ nhớ** thường mất khi component owner bị hủy, nhưng một hệ thống thực tế còn có các trường hợp khác:

- Component bị **ẩn** bằng CSS: instance vẫn còn; state và subscription vẫn sống.
- Component bị **loại khỏi view** bằng `@if`: instance có thể bị hủy; local Signal không còn.
- Route đổi nhưng một parent shell vẫn sống: state thuộc parent có thể tiếp tục.
- Service ở **root**: state tiếp tục tồn tại sau khi component hiển thị biến mất.
- Route-level provider: vòng đời injector không nên được suy luận đơn giản từ việc URL đổi; phải kiểm tra cấu hình router.

### 14.1. Khi nào reset?

Một flow checkout nên có **sự kiện kết thúc rõ**: hoàn tất đơn, người dùng chọn “Bỏ qua”, hủy phiên hoặc bắt đầu một lần checkout mới. Những thời điểm đó có thể gọi `CheckoutFlowState.reset()` (hoặc tạo owner mới) để tránh giữ dữ liệu cũ.

**Không reset ngay khi component của một bước bị hủy** nếu toàn flow vẫn còn hoạt động; nếu làm vậy người dùng chuyển qua bước thanh toán rồi quay lại sẽ mất địa chỉ đã nhập.

### 14.2. `takeUntilDestroyed` dọn subscription của đúng owner

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

@Component({
  selector: 'app-local-ticker',
  standalone: true,
  template: `<p>Nhịp hiện tại: {{ tick() }}</p>`
})
export class LocalTickerComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly tick = signal(0);

  constructor() {
    interval(1_000).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => this.tick.set(value));
  }
}
```

Timer ở đây chỉ phục vụ component, nên dọn cùng component là đúng. Nếu timer cần **tiếp tục qua nhiều bước của flow**, hãy chuyển subscription sang flow-scoped service và buộc teardown theo vòng đời service/flow; đừng copy timer vào root service chỉ vì component con có thể bị hủy.

### 14.3. `AsyncPipe` cũng có lifecycle riêng

`AsyncPipe` subscribe khi view cần Observable, tự hủy khi view bị hủy hoặc Observable đầu vào đổi. Với dữ liệu chỉ phục vụ template, `AsyncPipe` thường đơn giản hơn gọi `subscribe` rồi `set` một Signal trung gian.

Nếu hai `AsyncPipe` độc lập trong một view cùng subscribe vào một HTTP cold Observable, chúng **có thể tạo hai request**. Cân nhắc dùng alias trong template để chỉ subscribe một lần, hoặc chia sẻ upstream ở scope đúng khi nhiều consumer thực sự hợp lệ. **Đừng nhầm “hai consumer” với “hai nguồn sự thật”**.

## 15. Những lỗi ownership thường gặp

| Triệu chứng | Nguyên nhân dễ gặp | Hướng xử lý |
| --- | --- | --- |
| Chuyển bước checkout làm mất địa chỉ. | Draft nằm trong component bước bị hủy. | Đưa draft lên owner của toàn flow. |
| Hai checkout độc lập dùng chung bản nháp cũ. | Đưa draft lên root service, quên reset. | Scope theo flow, reset theo lifecycle và phiên. |
| Hai component dùng dữ liệu khác nhau dù tưởng có một service. | Mỗi component khai báo `providers: [StateService]` riêng. | Đặt provider tại ancestor chung hoặc route cha đúng scope. |
| Rời route rồi quay lại vẫn còn state cũ ngoài ý định. | Route/root injector hoặc shell còn giữ service. | Kiểm tra scope, xác định sự kiện reset rõ ràng. |
| Bấm Back đổi URL nhưng UI filter không đổi. | Có local Signal và URL là hai nguồn sự thật. | Chọn URL làm owner, đồng bộ theo một chính sách. |
| Form lỗi/touched không khớp Signal. | Copy FormControl vào Signal rồi cập nhật hai chiều không kiểm soát. | Giữ FormGroup là owner của form hoặc chỉ bridge khi cần. |
| UI không cập nhật khi đổi object. | Mutate object cũ tại chỗ. | Dùng `update` tạo object/array mới. |
| HTTP cũ ghi đè kết quả tìm kiếm mới. | Subscribe thủ công nhiều request, không cancel. | Dùng `switchMap` hoặc khóa request, lưu state typed. |
| Đóng component mà polling vẫn chạy. | Subscription nằm trong root service hoặc `shareReplay` giữ upstream. | Đặt ownership và `refCount`/teardown đúng mục tiêu. |
| Một thao tác được gửi thiếu hoặc gửi trùng. | Dựa vào state snapshot hoặc subscribe trùng thay vì event/command rõ. | Phát event tại handler; kiểm soát queue/ACK/idempotency. |
| NgRx có state cho từng tooltip trên từng trang. | Global hóa UI state không cần thiết. | Đặt ở component, chuyển giao qua input/output nếu cần. |
| Có cả writable Signal và Store cho cùng domain state. | Hai nguồn sự thật cùng được ghi. | Chọn owner duy nhất, đọc state qua selector/computed. |

## 16. Kiểm thử phạm vi state và chuyển đổi

Các test quan trọng phải xác nhận **state thực sự thuộc owner dự kiến**, chứ không chỉ kiểm tra một lần cập nhật đơn lẻ.

### 16.1. Hai instance component có state độc lập

```ts
import { TestBed } from '@angular/core/testing';
import { HelpPanelComponent } from './help-panel.component';

it('hai panel không chia sẻ trạng thái mở/đóng', () => {
  TestBed.configureTestingModule({
    imports: [HelpPanelComponent]
  });

  const first = TestBed.createComponent(HelpPanelComponent);
  const second = TestBed.createComponent(HelpPanelComponent);

  first.detectChanges();
  second.detectChanges();

  first.componentInstance.toggle();

  expect(first.componentInstance.isOpen()).toBeTrue();
  expect(second.componentInstance.isOpen()).toBeFalse();

  first.destroy();
  second.destroy();
});
```

Nếu test này thất bại vì cả hai cùng đổi state, rất có thể state đã bị đặt ở root/global hoặc một biến module-level thay vì thuộc instance component.

### 16.2. Service của flow có API đúng bất biến

```ts
import { CheckoutFlowState } from './checkout-flow.state';

it('không được vào review khi bản nháp chưa hợp lệ', () => {
  const flow = new CheckoutFlowState();

  expect(flow.step()).toBe('shipping');
  expect(flow.canReview()).toBeFalse();

  flow.goTo('review');
  expect(flow.step()).toBe('shipping');

  flow.updateShipping({ recipient: 'Lan', address: 'Hà Nội' });
  expect(flow.canReview()).toBeTrue();

  flow.goTo('review');
  expect(flow.step()).toBe('review');

  flow.reset();
  expect(flow.step()).toBe('shipping');
  expect(flow.shipping()).toEqual({ recipient: '', address: '' });
});
```

Vì `CheckoutFlowState` chỉ dùng Signals thuần và không inject service nào, test logic có thể khởi tạo trực tiếp. Nếu sau này service cần DI, chuyển sang `TestBed.inject` trong context phù hợp.

### 16.3. Hai flow khác nhau phải có instance riêng

```ts
import { TestBed } from '@angular/core/testing';
import { CheckoutPageComponent } from './checkout-page.component';
import { CheckoutFlowState } from './checkout-flow.state';

it('mỗi checkout page có một owner riêng', () => {
  TestBed.configureTestingModule({
    imports: [CheckoutPageComponent]
  });

  const first = TestBed.createComponent(CheckoutPageComponent);
  const second = TestBed.createComponent(CheckoutPageComponent);

  const flowA = first.debugElement.injector.get(CheckoutFlowState);
  const flowB = second.debugElement.injector.get(CheckoutFlowState);

  expect(flowA).not.toBe(flowB);

  flowA.updateShipping({ recipient: 'A' });
  expect(flowA.shipping().recipient).toBe('A');
  expect(flowB.shipping().recipient).toBe('');

  first.destroy();
  second.destroy();
});
```

Test này xác nhận **component-scoped provider**, khác với trường hợp cả hai component lấy cùng một service root. Để kiểm tra các bước trong **cùng** flow dùng một instance, có thể lấy injector của hai child component bằng `By.directive` rồi so sánh với `flowA` của parent.

### 16.4. Kiểm thử mất state khi component con bị hủy?

Với `CheckoutPageComponent` ở mục 6, test một lượt sử dụng hoàn chỉnh:

1. Tạo page; bước hiện tại là `shipping`.
2. Gọi `flow.updateShipping` và `flow.goTo('payment')`; chạy change detection để hủy component shipping.
3. Gọi `flow.goTo('shipping')`; chạy change detection để tạo lại component shipping.
4. Kiểm tra `flow.shipping()` vẫn giữ bản nháp, dù instance shipping step trước đã bị thay.
5. Hủy page; tạo page mới; xác nhận draft bắt đầu từ mặc định.

Đây mới là điều phân biệt **state của một component bước** và **state của cả flow**.

### 16.5. Kiểm thử request bất đồng bộ

Với `LocalProductSearchComponent`, dùng `provideHttpClient()`, `provideHttpClientTesting()` và `HttpTestingController`. Khi test `toObservable`, phải điều khiển sự ổn định/chạy effect của Angular; khi test `debounceTime`, dùng đồng hồ ảo hoặc `fakeAsync`/`tick` tương thích môi trường:

1. Nhập query `'ab'`, cho pipeline ổn định và vượt qua debounce; xác nhận request A.
2. Đổi query `'abc'` khi A chưa `flush`; xác nhận request A đã bị hủy ở client khi `switchMap` chuyển inner.
3. `flush` response B; kiểm tra `state().status === 'success'`, `resultCount()` và query đi kèm là `'abc'`.
4. Gây lỗi cho query mới; xác nhận state báo `error` và việc tìm kiếm lần sau vẫn thực hiện được.
5. Hủy component trong lúc request chưa hoàn tất; xác nhận không còn subscription do component sở hữu.

**Không** suy ra rằng việc `unsubscribe` đã hoàn tác một mutation ở server. Test xác nhận hành vi ở tầng client và hợp đồng hiển thị; test backend riêng mới có thể xác nhận idempotency/transaction.

## 17. Bài tập thực hành

### Bài 1 — Phân loại scope

Một trang có tooltip, modal chỉnh sửa, query tìm kiếm, bước wizard và thông tin đăng nhập. Hãy phân loại từng state vào **component**, **page/flow**, **URL**, **root/session** hoặc **backend** và giải thích lựa chọn. Có dữ liệu nào cần hai biểu diễn đọc nhưng chỉ một nguồn sự thật không?

### Bài 2 — Nâng state lên component cha

Một `FilterBar` đang giữ `signal('')`, trong khi `ResultsList` cần biết query để hiển thị cùng bộ lọc. Hãy chuyển quyền sở hữu query lên `ResultsPage` bằng `input.required<string>()`, `output<string>()` và một event handler. Tại sao không để cả hai con tự tạo writable signal cho cùng query?

### Bài 3 — Wizard ba bước

Người dùng nhập địa chỉ ở bước 1 rồi chuyển bước 2, sau đó quay lại bước 1 và vẫn cần địa chỉ cũ. Hãy xác định owner và vòng đời đúng. Giải thích khác biệt giữa provide service ở từng step, ở component cha và ở root. Khi nào phải reset?

### Bài 4 — Bộ lọc có deep link

Ứng dụng hiển thị danh sách ở `/products?page=3&category=books`. Người dùng nhấn Back và URL đổi về `page=2` nhưng một Signal local còn giữ `3`. Bạn sẽ sửa mô hình nguồn sự thật thế nào? Thành phần nào đọc URL, thành phần nào xử lý thao tác điều hướng?

### Bài 5 — Form local, dữ liệu flow

Một bước wizard dùng `FormGroup` lưu `email` và `address`. Người dùng chọn “Tiếp tục”, component bước bị hủy. Hãy chỉ ra khi nào nên chuyển draft sang flow service, cách khởi tạo lại form khi quay lại và vì sao không cần sao chép mọi trạng thái touched/dirty sang Store.

### Bài 6 — HTTP theo query

Một component có `query` Signal, HTTP GET sản phẩm và cần chỉ hiện kết quả query mới nhất. Hãy phác thảo `toObservable` → `debounceTime` → `switchMap` → `toSignal`, xác định owner của subscription và điều gì xảy ra nếu component bị hủy khi request đang chờ. Trường hợp nào không được dùng `switchMap`?

### Bài 7 — Kiểm thử đúng phạm vi

Viết hai test: (a) tạo hai `HelpPanelComponent` và kiểm tra mở panel A không mở B; (b) tạo hai `CheckoutPageComponent` và xác nhận `CheckoutFlowState` của chúng là hai instance khác nhau. Nêu thêm một test chứng minh state checkout vẫn sống khi một step component bị hủy.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Tooltip/modal thường thuộc component; query là page, hoặc URL nếu cần deep link; wizard thuộc flow; đăng nhập thuộc session/root; dữ liệu server thuộc backend. Có thể có Signal/selector đọc cùng state nhưng chỉ một owner được phép ghi.
2. `ResultsPage` giữ `query = signal('')`; `FilterBar` nhận `query = input.required<string>()` và phát `queryChange = output<string>()`; parent nhận output và gọi `query.set(...)`; `ResultsList` nhận query từ parent. Hai writable signal riêng có thể lệch nhau khi một con đổi mà con kia không biết.
3. Đặt draft vào service của shell/flow để tồn tại xuyên các bước. Service ở mỗi step bị tạo/hủy theo step; root sống quá lâu và dễ giữ dữ liệu cũ; owner flow đủ lâu nhưng vẫn tách khỏi flow khác. Reset khi hoàn thành/hủy flow hoặc bắt đầu phiên mới theo yêu cầu.
4. URL là owner của state điều hướng. Đọc `ActivatedRoute.queryParamMap` để tạo model đang hiển thị, cập nhật URL qua `Router.navigate` khi người dùng đổi filter/page. Không giữ hai state ghi được độc lập rồi mong Back/Forward tự đồng bộ.
5. `FormGroup` sở hữu dữ liệu nhập và validation khi bước đang mở; khi bấm Tiếp tục, lưu phần draft cần giữ vào flow state. Khi quay lại, khởi tạo form từ `flow.shipping()`, không bắt buộc lưu trạng thái touched/dirty cũ. Nếu cần autosave từng ký tự thì phải có chính sách đồng bộ rõ ràng.
6. `query Signal → toObservable → debounceTime → switchMap(HttpClient.get) → typed state → toSignal`. Component là owner, nên hủy component sẽ dọn consumer và request đang chờ ở client. Không dùng `switchMap` cho command ghi dữ liệu mà nghiệp vụ bắt buộc xử lý mọi lần; cân nhắc `concatMap`/queue/ack.
7. Test A/B kiểm tra hai Signal độc lập; hai checkout page lấy `CheckoutFlowState` từ hai injector component và so sánh reference. Test flow: nhập địa chỉ, chuyển sang payment làm shipping step bị hủy, quay lại shipping và xác nhận draft còn; tạo page mới thì draft rỗng.

</details>

## 18. Checklist xác định local state

Trước khi tạo state, hãy kiểm tra:

1. **Ownership:** Ai có quyền ghi? Có một nguồn sự thật cho mỗi dữ liệu không?
2. **Consumers:** Chỉ một component, một parent và các child, hay nhiều feature độc lập?
3. **Lifecycle:** Khi đóng view/chuyển bước/rời route/logout, state phải giữ hay phải mất?
4. **Navigation:** Có cần Back/Forward, deep link, reload hoặc khôi phục sau sự cố không?
5. **Dẫn xuất:** Giá trị nào có thể tính bằng `computed`/selector thay vì lưu thêm writable Signal?
6. **Async:** Ai subscribe, ai cancel request cũ, ai giữ loading/error và dọn tài nguyên?
7. **Events:** Cần snapshot cuối hay phải xử lý từng command với ACK/idempotency?
8. **Tests:** Đã kiểm tra hai owner độc lập, hai consumer trong một flow, reset và teardown chưa?

**Kết luận:** State chỉ thuộc một component nên sống và được ghi **ngay trong component đó**. State dùng chung cho các bước của cùng một luồng giao diện nên có **owner là parent/flow**, đủ dài để dữ liệu không mất khi chuyển bước nhưng không mặc nhiên tồn tại toàn ứng dụng. URL, backend và NgRx chỉ nên trở thành nguồn sự thật khi yêu cầu điều hướng, tính bền vững hoặc chia sẻ xuyên feature thực sự đòi hỏi. Khi quyền sở hữu state được xác định trước, Signals có thể giữ trạng thái đồng bộ rõ ràng, RxJS điều phối tác vụ bất đồng bộ và NgRx phục vụ trạng thái chung mà không tạo các bản sao dữ liệu lệch nhau hoặc những subscription sống quá lâu.
