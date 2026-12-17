# Đặt phạm vi provider theo thời gian sống của state

Một ứng dụng Angular có hai cửa sổ chỉnh giỏ hàng xuất hiện đồng thời. Mỗi cửa sổ cần có bản nháp riêng, nhưng cả hai lại đang inject một service khai báo `providedIn: 'root'`. Người dùng chỉnh giỏ thứ nhất thì cửa sổ thứ hai cũng đổi theo. Ở màn hình khác, dịch vụ lưu bản nháp được cung cấp trong route; lập trình viên nghĩ rằng thoát route là state tự biến mất, nhưng khi quay lại dữ liệu cũ vẫn còn. Cả hai lỗi đều bắt nguồn từ cùng một quyết định: **phạm vi provider không phù hợp với thời gian sống mong muốn của state**.

Bài thuộc chương **Dịch vụ trạng thái** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng tới tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Nội dung tập trung vào thiết kế **ranh giới sở hữu state**: đặt service ở root, route, component hay view; nhận diện lúc một injector thật sự bị phá hủy; và bảo đảm những Observable, Signal, cache hoặc kết nối được quản lý đúng vòng đời.

> **Bối cảnh phiên bản:** các ví dụ chính dùng Angular standalone với `@Injectable`, `inject`, `Component.providers`, `Route.providers` và `DestroyRef`. Tính năng `withAutoCleanupInjectors()` chỉ được đánh dấu stable từ Angular **v22.2**, nên được trình bày riêng. Đề bài không cung cấp version thực tế của dự án; hãy đối chiếu `@angular/core` và `@angular/router` đã cài trước khi sử dụng một API theo phiên bản.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **vòng đời nghiệp vụ của state** với **vòng đời instance service** và **vòng đời injector sở hữu service**.
2. Giải thích thứ tự tìm provider của Angular qua `ElementInjector` và `EnvironmentInjector`, gồm trường hợp provider con che provider cha.
3. Chọn `providedIn: 'root'` cho state thực sự toàn ứng dụng; chọn `@Component.providers` cho state riêng của mỗi instance view; chọn `Route.providers` khi một feature cần chia sẻ dependency giữa các route con/guard/resolver và chấp nhận chính sách tồn tại của route injector.
4. Phân biệt `providers` và `viewProviders` khi có projected content.
5. Nhận diện việc điều hướng, `@if`, `RouteReuseStrategy` hoặc logout **có thể** phá hủy view nhưng không nhất thiết phá hủy root/route provider.
6. Gắn `takeUntilDestroyed`, `toSignal`, `toObservable` và resource cleanup vào **đúng `DestroyRef`/injector**, thay vì giả định mọi lời gọi tự gắn với component.
7. Thiết kế ví dụ giỏ hàng có hai instance độc lập, một checkout flow chia sẻ state, và auth/session state cần reset thủ công.
8. Kiểm thử bằng `TestBed` rằng service được chia sẻ đúng phạm vi, hủy đúng lúc và request cũ không ghi đè trạng thái mới.

## 2. Ba vòng đời phải tách riêng

Đầu tiên, không đồng nhất các khái niệm:

| Khái niệm | Câu hỏi thực sự | Ví dụ |
| --- | --- | --- |
| **Thời gian sống nghiệp vụ** | State còn ý nghĩa tới lúc nào? | Bản nháp giỏ A còn đến khi đóng editor A |
| **Thời gian sống của instance service** | Angular đã tạo instance nào và đang inject lại instance nào? | Hai editor có thể cần hai instance `CartDraftStore` |
| **Thời gian sống của injector** | Đối tượng nào sở hữu provider và sẽ destroy dependency khi chính nó bị hủy? | Component `ElementInjector` hoặc route `EnvironmentInjector` |
| **Thời gian sống subscription** | Ai subscribe vào Observable, khi nào unsubscribe? | `toSignal` trong store, `AsyncPipe` trong view |
| **Thời gian sống producer** | HTTP, WebSocket, timer hoặc cache upstream có tiếp tục không? | Root WebSocket có thể sống khi một editor đóng |

Bài toán đúng là làm cho ba lớp đầu **phù hợp**, rồi quản lý hai lớp sau một cách tường minh. Chỉ việc ghi `@Injectable()` không tạo state “toàn cục”, và chỉ việc viết `@Component({providers:[...]})` không tự bảo đảm mọi producer ngoài Angular được dọn nếu code bỏ qua teardown.

### 2.1. Quy tắc quyết định

Hãy bắt đầu từ câu hỏi **“ai cần chia sẻ state này?”**, sau đó hỏi **“sự kiện nào kết thúc quyền sở hữu?”**.

- **Mọi component của cùng ứng dụng** cần cùng một theme/cấu hình → có thể dùng root.
- **Mỗi editor, modal, tab động** cần một bản nháp riêng → component provider.
- **Một vùng feature gồm nhiều route con** cần cùng workflow state → route provider hoặc component shell tùy đời sống mong muốn.
- **Một phiên đăng nhập/tenant hiện hành** có state riêng → có thể cần session-scoped kiến trúc riêng; root service chỉ an toàn nếu chủ động xóa và hủy khi đổi danh tính.
- **Một view ngắn hạn** chỉ hiển thị Observable → đôi khi không cần state service; `AsyncPipe` hoặc Signal trong component đã đủ.

Một provider có thể chứa logic stateless, nên không phải mọi service đều phải thu hẹp scope. Ngược lại, một service chứa Signal mutable, cache hoặc subscription có thể mang dữ liệu cũ qua nhiều màn hình nếu phạm vi quá rộng.

## 3. Angular DI là hệ phân cấp injector

Angular có các tuyến phân giải dependency quan trọng:

1. **`ElementInjector`:** gắn với các element/component/directive trong cây view; `@Component.providers` và `viewProviders` đăng ký tại tầng này.
2. **`EnvironmentInjector`:** dùng cho app/root, route và các phạm vi môi trường được tạo thêm; `bootstrapApplication`, `ApplicationConfig.providers` và `Route.providers` cấu hình theo phạm vi tương ứng.
3. **`ModuleInjector`:** vẫn liên quan khi ứng dụng sử dụng `NgModule`, đặc biệt ở các cấu hình lazy-loaded module.

Khi một component yêu cầu token, Angular ưu tiên tìm trong chuỗi `ElementInjector` liên quan rồi tìm tiếp theo chuỗi `EnvironmentInjector` phù hợp. Token gần hơn có thể **che (shadow)** provider cùng token ở tầng cao hơn. Điều này cho phép một service `providedIn: 'root'` vẫn có **instance riêng** nếu component khai báo lại provider cùng token.

```mermaid
flowchart TD
  P["Platform injector"] --> R["Root EnvironmentInjector"]
  R --> RT["Route EnvironmentInjector"]
  RT --> P1["Editor A ElementInjector"]
  RT --> P2["Editor B ElementInjector"]
  P1 --> C1["Child view của editor A"]
  P2 --> C2["Child view của editor B"]
  R --> G["Các service root"]
  P1 --> SA["CartDraftStore A"]
  P2 --> SB["CartDraftStore B"]
```

Sơ đồ mang tính khái niệm: `ElementInjector` và `EnvironmentInjector` là **hai hệ phân cấp có quy tắc lookup riêng**, không đơn giản là một chuỗi cha-con duy nhất như các mũi tên vẽ. Điều phải nhớ là route có thể cung cấp dependency cho các thành phần nằm trong nhánh route, còn mỗi editor có thể che dependency ấy bằng provider ở element.

### 3.1. Provider registration không luôn đồng nghĩa tạo instance ngay

`providers: [CartDraftStore]` đăng ký cách Angular **sẽ tạo** service khi có lời gọi inject cần đến nó. Không nên suy rằng chỉ cần render một component có `providers` thì constructor của mọi provider đã chạy, kể cả các token không được inject.

```ts
import { Injectable } from '@angular/core';

@Injectable()
export class RarelyUsedState {
  constructor() {
    console.log('Constructed only when requested');
  }
}
```

Nếu class được đăng ký trong `providers` nhưng không có consumer inject, Angular không cần tạo instance. Vì vậy khi test thời gian sống, hãy **inject service để đảm bảo nó đã tồn tại** trước khi khẳng định `ngOnDestroy` sẽ được gọi.

### 3.2. Root singleton là theo root injector, không phải “một instance cho mọi thứ”

`providedIn: 'root'` thường tạo một instance trong **mỗi root application injector**. Nó không hứa một instance duy nhất trên mọi tab browser, mọi request SSR hay mọi Angular app bootstrapped trên cùng trang. `providedIn:'platform'` có phạm vi rộng hơn và có thể chia sẻ giữa nhiều app trên cùng platform; state riêng của người dùng không nên tùy tiện đặt ở đó.

## 4. Bảng chọn scope theo thời gian sống

| Nơi cung cấp | Dùng cho state nào? | Shared với ai? | Lúc nào nên kỳ vọng cleanup? |
| --- | --- | --- | --- |
| `@Injectable({providedIn:'root'})` | Theme, configuration, registry, auth coordinator | Consumer trong cùng app root, nếu không override | Khi root injector/app bị destroy |
| `ApplicationConfig.providers` | Cấu hình app, API client, infrastructure | Theo root app; có thể override token root | Khi root app bị destroy |
| `@Component.providers` | Form draft, modal state, editor riêng | Component đó và descendants được DI thấy | Khi **component instance** bị destroy |
| `@Component.viewProviders` | State nội bộ của template/widget | Component view và view children; không cho projected content truy cập theo mặc định | Theo component instance |
| `Route.providers` | Feature/workflow state, guard/resolver dependencies | Route và nhánh descendants | Theo **route injector**; không mặc định đồng nghĩa rời URL |
| `@NgModule.providers` | App/feature legacy theo ModuleInjector | Module scope tương ứng | Khi module injector thực sự bị destroy |
| Tạo state bằng `signal()` trong component | State rất gần UI | Instance component | Khi component bị destroy, nếu các subscription cũng có teardown |

Hàng **route** cần đọc kỹ: Angular Router có thể **giữ route injector sau khi điều hướng ra ngoài**, kể cả component route đã bị destroy. Trong tài liệu Angular hiện hành, `withAutoCleanupInjectors()` hỗ trợ dọn route injectors không còn dùng, nhưng tính năng này chỉ có từ **v22.2** và là **opt-in**. Do vậy đừng dạy quy tắc “route provider luôn bị hủy ngay khi rời route”.

### 4.1. Sơ đồ quyết định ngắn

```mermaid
flowchart TD
  A{"State có chứa dữ liệu mutable?"}
  A -->|Không| B["Stateless service: root thường phù hợp"]
  A -->|Có| C{"Nhiều editor/modal độc lập?"}
  C -->|Có| D["Component providers: mỗi instance một store"]
  C -->|Không| E{"Cần chung giữa route con/guard?"}
  E -->|Có| F["Route providers + xác minh chính sách reset/cleanup"]
  E -->|Không| G{"Toàn ứng dụng hay gắn với login?"}
  G -->|Toàn ứng dụng| H["Root provider"]
  G -->|Theo phiên| I["Session boundary + clear/cancel khi scope đổi"]
```

Một quyết định thường phải bổ sung: nếu state gắn với **một lần mở trang checkout** thay vì toàn feature, cung cấp store trên **component shell** có thể dễ bảo đảm cleanup hơn route provider mặc định. Nếu một guard cần chính store ấy **trước khi shell được tạo**, route-level provider lại phù hợp hơn nhưng phải kiểm soát cách reset.

## 5. `providedIn: 'root'`: ưu điểm và sai lầm thường gặp

Một service dùng chung cấu hình hiển thị:

```ts
import { Injectable, computed, signal } from '@angular/core';

type Theme = 'light' | 'dark';

@Injectable({ providedIn: 'root' })
export class ThemeState {
  private readonly _theme = signal<Theme>('light');

  readonly theme = this._theme.asReadonly();
  readonly isDark = computed(() => this._theme() === 'dark');

  setTheme(next: Theme): void {
    this._theme.set(next);
  }
}
```

Mọi component inject `ThemeState` từ root (khi không có provider gần hơn che) cùng quan sát một theme. Đây có thể là **đúng nghiệp vụ**: người dùng mong toàn ứng dụng đồng nhất.

Nhưng đổi class thành `CartDraftStore` hoặc `CheckoutPaymentState` rồi giữ `providedIn:'root'` khiến một bản nháp ngắn hạn có nguy cơ sống suốt app. Điều hướng ra ngoài, đóng modal hoặc logout **không tự xóa** các Signal và cache của root service.

### 5.1. Root provider không phải session provider

```text
App bootstrap ----------------------------- App destroy
Root AuthState        [-------------------------------]
User A login               [--- A ---]
Logout                             X
User B login                          [--- B ---]

Root service không bị destroy ở X.
Mọi dữ liệu A trong root state phải được reset theo chính sách.
```

Nếu root service lưu `lastOrders`, `selectedTenantId` hoặc cache response riêng tư, app phải phát auth scope mới và xóa state/cancel request cũ tại **ranh giới logout hoặc đổi tenant**. Đừng xem `providedIn:'root'` là “mỗi lần đăng nhập có một instance”.

### 5.2. Override provider root có tạo instance khác không?

Có. Một component có thể khai báo `providers:[ThemeState]` dù class đã `providedIn:'root'`:

```ts
import { Component, inject } from '@angular/core';
import { ThemeState } from './theme-state';

@Component({
  selector: 'app-theme-preview',
  standalone: true,
  providers: [ThemeState],
  template: '<p>Chế độ tối: {{ localTheme.isDark() }}</p>'
})
export class ThemePreviewComponent {
  readonly localTheme = inject(ThemeState);
}
```

`localTheme` ở đây là **instance riêng của preview**, che root `ThemeState` cho cây component con tương ứng. Đây là cách hữu ích để làm sandbox thử giao diện, nhưng cũng là cách vô tình tạo “tại sao component này không thấy cập nhật root?” nếu khai báo provider trùng mà không chủ ý.

## 6. Component provider: hai editor phải có state độc lập

Giả sử hai bản nháp giỏ hàng xuất hiện trên một trang. Mỗi editor có thể thêm mặt hàng, thay số lượng và hiển thị subtotal. Khi editor A bị đóng, draft A kết thúc; editor B vẫn sống.

### 6.1. Store chỉ có thể được tạo khi được cung cấp

```ts
import {
  Injectable,
  OnDestroy,
  computed,
  signal
} from '@angular/core';

export interface CartLine {
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}

@Injectable()
export class CartDraftStore implements OnDestroy {
  private readonly _lines = signal<readonly CartLine[]>([]);

  readonly lines = this._lines.asReadonly();

  readonly itemCount = computed(() =>
    this._lines().reduce(
      (total, line) => total + line.quantity,
      0
    )
  );

  readonly subtotalVnd = computed(() =>
    this._lines().reduce(
      (total, line) =>
        total + line.quantity * line.unitPriceVnd,
      0
    )
  );

  // Phục vụ bài test chứng minh lifecycle, không phải business state.
  destroyed = false;

  add(
    sku: string,
    unitPriceVnd: number,
    quantity = 1
  ): void {
    if (
      !sku ||
      !Number.isFinite(unitPriceVnd) ||
      unitPriceVnd < 0 ||
      !Number.isInteger(quantity) ||
      quantity <= 0
    ) {
      throw new Error('Invalid cart line');
    }

    this._lines.update(previous => {
      const existing = previous.find(line => line.sku === sku);

      if (existing) {
        return previous.map(line =>
          line.sku === sku
            ? { ...line, quantity: line.quantity + quantity }
            : line
        );
      }

      return [
        ...previous,
        { sku, unitPriceVnd, quantity }
      ];
    });
  }

  reset(): void {
    this._lines.set([]);
  }

  ngOnDestroy(): void {
    this.destroyed = true;
  }
}
```

`CartDraftStore` không khai báo `providedIn:'root'`, nên consumer phải được đặt dưới một provider phù hợp. `lines` được expose dưới dạng readonly Signal để chỉ các method `add/reset` có quyền ghi. Cập nhật theo kiểu bất biến tạo dependency notification cho `computed`.

Trong sản phẩm thật, giá do người dùng truyền từ UI không phải nguồn đáng tin cho tính tiền thanh toán; server phải xác nhận giá. Ví dụ ở đây chỉ minh họa state local.

### 6.2. Component shell cung cấp một store cho cả view con

```ts
import { Component, inject } from '@angular/core';
import { CartDraftStore } from './cart-draft-store';

@Component({
  selector: 'app-cart-line-editor',
  standalone: true,
  template: `
    <button (click)="addBook()">Thêm sách</button>
    <p>Số món: {{ draft.itemCount() }}</p>
  `
})
export class CartLineEditorComponent {
  readonly draft = inject(CartDraftStore);

  addBook(): void {
    this.draft.add('BOOK-A', 120_000);
  }
}

@Component({
  selector: 'app-cart-editor',
  standalone: true,
  imports: [CartLineEditorComponent],
  providers: [CartDraftStore],
  template: `
    <section>
      <app-cart-line-editor />
      <p>Tạm tính: {{ draft.subtotalVnd() }} VND</p>
      <button (click)="draft.reset()">Xóa bản nháp</button>
    </section>
  `
})
export class CartEditorComponent {
  readonly draft = inject(CartDraftStore);
}
```

Mỗi `<app-cart-editor>` có **một ElementInjector riêng chứa provider CartDraftStore**. Component con `app-cart-line-editor` không khai báo lại provider, nên inject store của editor cha gần nhất.

### 6.3. Hai instance trên cùng trang

```ts
import { Component } from '@angular/core';
import { CartEditorComponent } from './cart-editor';

@Component({
  selector: 'app-drafts-page',
  standalone: true,
  imports: [CartEditorComponent],
  template: `
    <h2>Bản nháp A</h2>
    <app-cart-editor />
    <h2>Bản nháp B</h2>
    <app-cart-editor />
  `
})
export class DraftsPageComponent {}
```

Timeline:

| Sự kiện | Store A | Store B |
| --- | --- | --- |
| Hai editor được tạo | Instance A, lines rỗng | Instance B, lines rỗng |
| Nhấn thêm sách trong A | Một line, subtotal 120.000 VND | Vẫn rỗng |
| Nhấn thêm sách hai lần trong B | Giữ dữ liệu của A | Quantity 2, subtotal 240.000 VND |
| Đóng editor A và view thật sự destroy | `ngOnDestroy` của A chạy | B tiếp tục sống và không mất state |
| Tạo editor A mới | Instance mới, lines rỗng | Instance B hiện hành giữ nguyên |

Không dùng CSS `display:none` hoặc `[hidden]` rồi coi editor đã bị destroy; chúng chỉ có thể ẩn DOM. Với control flow `@if` làm **loại bỏ component instance**, Angular mới dọn scope component phù hợp.

## 7. `providers` và `viewProviders`: cùng vòng đời, khác khả năng nhìn thấy

Khi một component là wrapper có `<ng-content>`, hai thuộc tính này ảnh hưởng **đối tượng nào có thể inject** một token:

| Đăng ký | Component và view/template nội bộ | Content được project từ bên ngoài |
| --- | --- | --- |
| `providers: [State]` | Có thể inject | Có thể inject theo quy tắc DI của projected content |
| `viewProviders: [State]` | Có thể inject | **Không tự nhìn thấy** provider này |

Đây là **quy tắc visibility**, không phải thay đổi thời gian sống: cả provider component và view provider đều gắn với instance component.

### 7.1. Widget che store nội bộ khỏi projected content

```ts
import { Component, Injectable, inject, signal } from '@angular/core';

@Injectable()
export class WidgetInternalState {
  readonly expanded = signal(false);
}

@Component({
  selector: 'app-widget-internal-button',
  standalone: true,
  template: `
    <button (click)="state.expanded.set(!state.expanded())">
      Toggle
    </button>
  `
})
export class WidgetInternalButtonComponent {
  readonly state = inject(WidgetInternalState);
}

@Component({
  selector: 'app-widget-shell',
  standalone: true,
  imports: [WidgetInternalButtonComponent],
  viewProviders: [WidgetInternalState],
  template: `
    <app-widget-internal-button />
    <ng-content />
  `
})
export class WidgetShellComponent {}
```

`app-widget-internal-button` là view child tạo từ template của widget, nên thấy `WidgetInternalState`. Một component được khai báo ở template của parent và đưa qua `<ng-content>` **không thấy** `viewProviders` của widget theo mặc định; nó dùng injector thuộc ngữ cảnh khai báo của nó.

Nếu widget muốn cho projected content truy cập shared state của wrapper, cân nhắc `providers` thay vì `viewProviders`. Không đặt store nhạy cảm ở `viewProviders` rồi coi đó là **hệ thống phân quyền bảo mật**: đây chỉ là ranh giới DI trong client, không thay thế xác thực quyền tại server.

## 8. Route provider: chia sẻ workflow giữa các route con

Một checkout flow có hai màn hình: `shipping` và `payment`. Cả hai cần cùng `CheckoutFlowStore`, còn một trang ngoài checkout không cần inject store này.

```ts
import { Injectable, signal, computed } from '@angular/core';

@Injectable()
export class CheckoutFlowStore {
  private readonly _shippingAddress = signal<string | null>(null);
  private readonly _paymentMethod = signal<string | null>(null);

  readonly shippingAddress = this._shippingAddress.asReadonly();
  readonly paymentMethod = this._paymentMethod.asReadonly();

  readonly canSubmit = computed(() =>
    this._shippingAddress() !== null &&
    this._paymentMethod() !== null
  );

  chooseAddress(id: string): void {
    this._shippingAddress.set(id);
  }

  choosePaymentMethod(id: string): void {
    this._paymentMethod.set(id);
  }

  reset(): void {
    this._shippingAddress.set(null);
    this._paymentMethod.set(null);
  }
}
```

Route config:

```ts
import { Routes } from '@angular/router';
import { CheckoutFlowStore } from './checkout-flow-store';
import { CheckoutShellComponent } from './checkout-shell';
import { ShippingPageComponent } from './shipping-page';
import { PaymentPageComponent } from './payment-page';

export const routes: Routes = [
  {
    path: 'checkout',
    component: CheckoutShellComponent,
    providers: [CheckoutFlowStore],
    children: [
      { path: 'shipping', component: ShippingPageComponent },
      { path: 'payment', component: PaymentPageComponent }
    ]
  }
];
```

`ShippingPageComponent` và `PaymentPageComponent` có thể `inject(CheckoutFlowStore)` từ route scope. Khi đi từ shipping sang payment trong cùng nhánh checkout, hai trang có thể thấy **cùng instance** của route provider. Route-level provider còn có thể được sử dụng trong guard/resolver thuộc nhánh đó khi DI context phù hợp.

### 8.1. Cạm bẫy: route provider không mặc định bị hủy khi rời route

Ví dụ:

```text
/checkout/shipping     chọn địa chỉ ADDRESS-1
/checkout/payment      cùng CheckoutFlowStore, canSubmit theo dữ liệu trước
/home                  component checkout có thể bị destroy
/checkout/shipping     route injector có thể vẫn giữ instance store cũ
```

Trong nhiều cấu hình Angular Router, `Route.providers` tạo một `EnvironmentInjector` gắn với **route config** và có thể được giữ lại/cached ngay cả khi route không active. Vì vậy không được viết test chỉ cho `CheckoutShellComponent.ngOnDestroy()` chạy rồi kết luận `CheckoutFlowStore.ngOnDestroy()` chắc chắn đã chạy.

**Cần quyết định rõ một trong các chính sách:**

1. **Muốn giữ draft khi tạm rời checkout:** route scope/cache có thể hữu ích, nhưng phải quy định khi nào hết hạn và có phù hợp quyền phiên hay không.
2. **Muốn một lần mở checkout = một draft mới:** cân nhắc cung cấp store ở `CheckoutShellComponent.providers` thay vì route, nếu không cần guard/resolver dùng instance trước khi shell tạo.
3. **Cần route provider cho guard/resolver nhưng muốn reset trên exit:** dùng cơ chế reset/flow ID rõ ràng và test điều hướng theo version/`RouteReuseStrategy`; không trông chờ tự hủy.
4. **Dự án hỗ trợ automatic route injector cleanup:** bật và kiểm thử cơ chế router được hỗ trợ theo version, không áp dụng tên API mới cho dự án cũ.

### 8.2. Từ Angular v22.2: auto cleanup route injectors là lựa chọn cấu hình

Tài liệu Angular Router hiện hành cung cấp `withAutoCleanupInjectors()` (stable **từ v22.2**):

```ts
import { ApplicationConfig } from '@angular/core';
import {
  provideRouter,
  withAutoCleanupInjectors
} from '@angular/router';
import { routes } from './app.routes';

// Chỉ dùng khi @angular/router đã hỗ trợ API này.
export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes, withAutoCleanupInjectors())
  ]
};
```

Theo cơ chế Router được tài liệu mô tả, tính năng này hướng tới destroy những route `EnvironmentInjector` không còn active hoặc được giữ trong `RouteReuseStrategy`. Với reuse strategy tùy chỉnh, cần xem các hook như `shouldDestroyInjector` và `retrieveStoredRouteHandles` để không dọn injector của handle còn cần attach lại.

**Không đánh đồng tính năng này với hủy mọi root service.** Nếu state thực sự thuộc root injector, route cleanup không destroy root state. Nếu dự án dưới v22.2, phải dùng chính sách cleanup/reset phù hợp với phiên bản, không import `withAutoCleanupInjectors` rồi mong TypeScript biên dịch.

### 8.3. Route reuse và component reuse là hai câu hỏi khác nhau

Một `RouteReuseStrategy` có thể detach và giữ **component instance** khi điều hướng. Khi đó `@Component.providers` của component được giữ cũng có thể tiếp tục sống, vì component chưa bị destroy. Tóm lại:

- Navigation event ≠ destroy component trong mọi cấu hình.
- Destroy component ≠ destroy route injector trong mọi cấu hình.
- Unsubscribe của một consumer ≠ đóng WebSocket chia sẻ của root service.

Với workflow quan trọng, phải test **chính cấu hình Router thực tế**.

## 9. Vòng đời service kéo theo vòng đời RxJS và Signals

Provider scope thực sự quan trọng khi service tự subscribe hoặc tạo Signal từ Observable.

### 9.1. Component-scoped service có `DestroyRef`

```ts
import {
  DestroyRef,
  Injectable,
  inject,
  signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Observable, Subject } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class PriceFeedApi {
  // Producer chung của ví dụ. Ứng dụng thật có thể thay bằng
  // adapter WebSocket có chính sách chia sẻ và teardown riêng.
  private readonly values = new Subject<number>();
  readonly updates$: Observable<number> = this.values.asObservable();

  publishDemoPrice(value: number): void {
    this.values.next(value);
  }
}

@Injectable()
export class LocalPricePanelState {
  private readonly feed = inject(PriceFeedApi);
  private readonly destroyRef = inject(DestroyRef);

  private readonly _lastPrice = signal<number | null>(null);
  readonly lastPrice = this._lastPrice.asReadonly();

  constructor() {
    this.feed.updates$.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: value => this._lastPrice.set(value),
      error: error => {
        // Production: báo trạng thái lỗi có phân loại,
        // không chỉ console hay biến lỗi thành giá 0.
        console.error('Price feed failed', error);
      }
    });
  }
}
```

`LocalPricePanelState` được cung cấp ở component:

```ts
import { Component, inject } from '@angular/core';
import { LocalPricePanelState } from './local-price-panel-state';

@Component({
  selector: 'app-local-price-panel',
  standalone: true,
  providers: [LocalPricePanelState],
  template: `
    @if (state.lastPrice() !== null) {
      <p>Giá hiện hành: {{ state.lastPrice() }}</p>
    } @else {
      <p>Chưa có dữ liệu.</p>
    }
  `
})
export class LocalPricePanelComponent {
  readonly state = inject(LocalPricePanelState);
}
```

Trong scope này, `DestroyRef` inject từ service gắn với element/component có vòng đời tương ứng, nên subscription được dọn khi injector/context ấy bị destroy. Nhưng `PriceFeedApi` là root và source chia sẻ của nó có thể tiếp tục chạy cho subscriber khác. Unsubscribe khỏi `updates$` **không có nghĩa tất cả WebSocket trong app đã đóng**.

### 9.2. `toSignal` và `toObservable` lấy scope nơi được tạo

```ts
import { Injectable, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Injectable()
export class LocalNotificationsState {
  private readonly api = inject(NotificationFeedApi);

  readonly unread = toSignal(this.api.unread$, {
    initialValue: 0
  });
}
```

Nếu `LocalNotificationsState` được provide tại **component**, `toSignal` thường unsubscribe khi context component bị destroy. Nếu class này được provide ở **root**, `toSignal` sẽ sống theo root scope dù một component ngừng sử dụng nó. Nếu nó được provide bởi **route injector**, cần xem vòng đời thực sự của route injector như mục 8.

**Chú ý:** `toSignal` tạo subscription ngay khi được gọi, không chờ template có binding. `AsyncPipe` gắn với view chứa pipe; vì vậy hai cơ chế có thể tạo **ranh giới cleanup khác nhau** ngay trong cùng component.

### 9.3. Mẫu tìm kiếm có scope theo panel

Một widget tìm kiếm có query nội bộ. Mỗi panel cần điều khiển request riêng, nên store thuộc component thay vì root:

```ts
import {
  Injectable,
  computed,
  inject,
  signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  toObservable,
  toSignal
} from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Product[] }
  | { kind: 'error'; query: string };

@Injectable()
export class ProductLookupStore {
  private readonly http = inject(HttpClient);

  readonly query = signal('');
  private readonly query$ = toObservable(this.query);

  readonly state = toSignal(
    this.query$.pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) return of<SearchState>({ kind: 'idle' });

        return this.http.get<Product[]>('/api/products', {
          params: { q: query }
        }).pipe(
          map(items => ({
            kind: 'success' as const,
            query,
            items
          })),
          catchError(() =>
            of<SearchState>({ kind: 'error', query })
          ),
          startWith({ kind: 'loading', query } as const)
        );
      })
    ),
    { initialValue: { kind: 'idle' } as SearchState }
  );

  readonly resultCount = computed(() => {
    const state = this.state();
    return state.kind === 'success' ? state.items.length : 0;
  });

  setQuery(value: string): void {
    this.query.set(value);
  }
}
```

Component:

```ts
import { Component, inject } from '@angular/core';
import { ProductLookupStore } from './product-lookup-store';

@Component({
  selector: 'app-product-lookup',
  standalone: true,
  providers: [ProductLookupStore],
  template: `
    <button (click)="store.setQuery('angular')">Angular</button>
    <button (click)="store.setQuery('rxjs')">RxJS</button>

    @if (store.state(); as vm) {
      @if (vm.kind === 'idle') {
        <p>Chọn từ khóa.</p>
      } @else if (vm.kind === 'loading') {
        <p>Đang tìm {{ vm.query }}...</p>
      } @else if (vm.kind === 'error') {
        <p>Không thể tìm kiếm.</p>
      } @else {
        <p>Số kết quả: {{ store.resultCount() }}</p>
      }
    }
  `
})
export class ProductLookupComponent {
  readonly store = inject(ProductLookupStore);
}
```

Ở đây:

1. Mỗi `ProductLookupComponent` có instance `ProductLookupStore` riêng.
2. `toObservable(query)` phát trạng thái Signal theo lịch effect Angular; nhiều `set` trong một lượt ổn định có thể được gộp.
3. `switchMap` unsubscribe request A khi query B **đã được emit**. Điều này không đồng nghĩa hủy ngay tại từng phím gõ nếu có debounce/coalescing.
4. `catchError` nằm trong inner để một HTTP error không làm stream query dừng hẳn.
5. `toSignal` subscribe vào pipeline khi store được tạo, và dọn theo **scope injector của store**.
6. Nếu component bị hủy khi request đang chạy, subscription inner được dọn; client HTTP có thể bị hủy nhưng server không nhất thiết rollback.
7. Nếu lỡ đưa `ProductLookupStore` vào root, hai widget có thể chia sẻ cùng query/results và store không kết thúc khi một widget đóng.

## 10. State phiên đăng nhập không tự được xóa khi root service sống tiếp

Một sai lầm nguy hiểm hơn việc hai form chia sẻ dữ liệu là **lộ dữ liệu giữa account/tenant**.

```text
T0: User A đăng nhập, mở /orders.
T1: Root OrdersStore giữ orders của A và cache theo query.
T2: A logout; app không reload, root injector còn sống.
T3: User B đăng nhập, mở /orders cùng query.
T4: Nếu không clear state/cache/scope -> B có thể thấy snapshot của A.
```

### 10.1. Quy tắc ranh giới auth

Nếu đặt một store ở root vì nhiều màn hình cần chia sẻ, phải thiết kế **session boundary**:

1. Auth service phát `SessionScope|null`, gồm user/tenant, phiên hoặc generation đã xác thực.
2. Khi logout/đổi account/tenant/quyền, **chuyển trạng thái UI về không có quyền** và xóa dữ liệu riêng tư của phiên cũ.
3. Cancel/đổi nguồn HTTP/WebSocket liên quan; `switchMap` hoặc teardown riêng cần nhận **cả sự kiện null**, không được lọc mất logout.
4. Cache có key theo **query + user + tenant + permission/session generation** nếu response phụ thuộc các chiều đó; invalidate scope cũ khi không còn hợp lệ.
5. Reducer/Signal store phải từ chối response cũ không thuộc `requestId`/scope hiện hành.
6. Backend tiếp tục xác thực và phân quyền mọi request; provider scope trong Angular **không** phải kiểm soát truy cập.

### 10.2. Tránh lọc logout trước `switchMap`

```ts
// PHẢN VÍ DỤ:
const orders$ = sessionScope$.pipe(
  filter(scope => scope !== null),
  switchMap(scope => api.loadOrders(scope))
);
// Logout = null bị loại trước switchMap.
// Inner của user A có thể không bị hủy do logout.
```

Mẫu xử lý null trong nhánh điều phối:

```ts
import { of, switchMap, catchError, map } from 'rxjs';

type OrdersVm =
  | { kind: 'signedOut' }
  | { kind: 'success'; orders: readonly Order[] }
  | { kind: 'error' };

const ordersVm$ = sessionScope$.pipe(
  switchMap(scope => {
    if (scope === null) {
      return of<OrdersVm>({ kind: 'signedOut' });
    }

    return api.loadOrders(scope).pipe(
      map(orders => ({
        kind: 'success' as const,
        orders
      })),
      catchError(() => of<OrdersVm>({ kind: 'error' }))
    );
  })
);
```

`Order`, `SessionScope`, `sessionScope$` và `api` ở đây là API minh họa được khai báo tại service ứng dụng; cách tốt nhất là session scope đến từ nguồn auth đã xác thực. Khi phát `null`, `switchMap` đóng inner hiện hành và cung cấp state signed-out. **Phát null ngay** còn giúp tránh trường hợp một filter giữ inner cũ qua logout.

Ngay cả khi `switchMap` đã cancel một HTTP in-flight, response A đã hoàn tất **có thể còn nằm trong root Signal/NgRx/cache**. Cần reset tại nơi state được lưu; đừng chỉ nghĩ “unsubscribe xong là sạch dữ liệu”.

### 10.3. Component scope không phải cơ chế bảo mật

Dùng `providers:[PrivateOrdersStore]` trong một page giúp giảm thời gian giữ dữ liệu, nhưng quyền truy cập vẫn phải được kiểm tra tại server. Route reuse có thể giữ component và store, còn root cache vẫn có thể giữ snapshot. Không bao giờ dùng Angular DI visibility hoặc việc đóng modal như biện pháp bảo vệ duy nhất.

### 10.4. SSR: không tạo global state singleton dùng chung người dùng

Với server-side rendering, mỗi HTTP request có thể đại diện một người dùng khác. Nếu một biến/module singleton toàn tiến trình giữ dữ liệu private, request sau có thể đọc được dữ liệu request trước. Phạm vi Angular injector và cơ chế cache phải được đánh giá **theo từng request SSR**, đặc biệt khi dùng platform injector hoặc singleton ngoài DI.

Không để token, dữ liệu đơn hàng, session cookie hay body API private ở một cache shared process chỉ vì nó “tiết kiệm fetch”. Phải có request isolation và chính sách cache phù hợp.

## 11. Scope provider còn ảnh hưởng cấu hình và số instance

### 11.1. `useClass`, `useExisting`, `useFactory` và `useValue`

```ts
import { InjectionToken } from '@angular/core';

export const APP_ENDPOINT =
  new InjectionToken<string>('APP_ENDPOINT');

export const DISPLAY_OPTIONS =
  new InjectionToken<{ compact: boolean }>('DISPLAY_OPTIONS');

const providers = [
  { provide: APP_ENDPOINT, useValue: '/api' },
  { provide: DISPLAY_OPTIONS, useFactory: () => ({ compact: false }) }
];
```

Trong `providers`:

- `useClass`: Angular tạo instance class tương ứng theo provider ở scope đó.
- `useExisting`: alias đến **cùng instance** của token đã tồn tại.
- `useFactory`: factory có thể inject dependency từ đúng injector và tạo instance/value cho provider này.
- `useValue`: trả **chính object/value** được đưa vào. Nếu dùng một object mutable làm `useValue` từ module scope ở nhiều component, mỗi component provider không tự clone object ấy; có thể vô tình chia sẻ cùng tham chiếu.

Ví dụ alias:

```ts
import { Injectable } from '@angular/core';

abstract class DraftPort {
  abstract clear(): void;
}

@Injectable()
class DraftStore implements DraftPort {
  clear(): void {}
}

const providers = [
  DraftStore,
  { provide: DraftPort, useExisting: DraftStore }
];
// Inject DraftPort và DraftStore nhận cùng một DraftStore instance
// ở scope chứa provider này.
```

Đừng thay `useExisting` bằng `useClass: DraftStore` rồi giả định hai token cùng một instance: cách đó có thể tạo **hai** instance độc lập.

### 11.2. Mỗi row component có thể tạo quá nhiều state service

```ts
// PHẢN VÍ DỤ nếu muốn toàn danh sách chia sẻ một store.
@Component({
  selector: 'app-product-row',
  providers: [ProductListStore],
  template: '...'
})
class ProductRowComponent {}
```

Nếu màn hình tạo 100 row, có thể có 100 instance `ProductListStore`, mỗi instance có cache hoặc subscription riêng nếu được inject. Nếu state thuộc toàn danh sách, provide tại **list parent** rồi cho row inject từ ancestor, hoặc dùng một service root stateless cho HTTP nếu phù hợp.

Chọn scope quá hẹp cũng gây lỗi giống scope quá rộng: nhân bản IO, cache không hit, mất shared state mong muốn.

### 11.3. Circular dependency trong DI không phải vòng Signals

Hai service inject lẫn nhau có thể gây circular DI error, hoàn toàn khác việc hai `computed` đọc nhau hoặc hai `effect` ghi state qua lại. Giải pháp kiến trúc là đảo chiều phụ thuộc qua interface/port, tách command và query, hoặc đưa state nguồn lên owner chung — **không** vòng tránh bằng việc đổi provider scope ngẫu nhiên.

## 12. TestBed: chứng minh scope bằng identity và state

Các test ở đây quan sát **instance identity** và thời điểm destroy. Chúng là cơ sở để khẳng định provider nằm đúng nơi; không chỉ kiểm tra DOM có tổng tiền đúng.

### 12.1. Hai editor có hai store khác nhau

```ts
import { TestBed } from '@angular/core/testing';
import { CartDraftStore } from './cart-draft-store';
import { CartEditorComponent } from './cart-editor';

it('mỗi CartEditorComponent có một store độc lập', () => {
  const first = TestBed.createComponent(CartEditorComponent);
  const second = TestBed.createComponent(CartEditorComponent);

  const storeA = first.debugElement.injector.get(CartDraftStore);
  const storeB = second.debugElement.injector.get(CartDraftStore);

  expect(storeA).not.toBe(storeB);

  storeA.add('BOOK-A', 120_000, 2);
  expect(storeA.itemCount()).toBe(2);
  expect(storeA.subtotalVnd()).toBe(240_000);

  expect(storeB.itemCount()).toBe(0);
  expect(storeB.subtotalVnd()).toBe(0);

  first.destroy();
  expect(storeA.destroyed).toBeTrue();
  expect(storeB.destroyed).toBeFalse();

  second.destroy();
  expect(storeB.destroyed).toBeTrue();
});
```

Quan trọng: cả hai fixture dùng cùng TestBed root injector, nhưng `CartDraftStore` khác nhau vì provider nằm ở từng **component instance**. Nếu chuyển `CartDraftStore` lên root và bỏ component provider, test này phải thất bại ở assertion identity và phản ánh thay đổi kiến trúc ngoài mong muốn.

### 12.2. Component con nhận store của ancestor

```ts
import { By } from '@angular/platform-browser';
import { TestBed } from '@angular/core/testing';
import { CartLineEditorComponent } from './cart-editor';
import { CartDraftStore } from './cart-draft-store';

it('view child dùng store của editor cha', () => {
  const fixture = TestBed.createComponent(CartEditorComponent);

  const parentStore =
    fixture.debugElement.injector.get(CartDraftStore);

  fixture.detectChanges(); // Tạo view child lần đầu.

  const child = fixture.debugElement.query(
    By.directive(CartLineEditorComponent)
  );

  const childStore = child.injector.get(CartDraftStore);
  expect(childStore).toBe(parentStore);

  fixture.destroy();
});
```

Dùng `fixture.detectChanges()` ở đây để **khởi tạo template/view child** là hợp lý; test này không nhằm chứng minh scheduler tự render sau một Signal emission. Nếu muốn test notification zoneless, không ép `detectChanges()` trước assertion DOM quan trọng.

### 12.3. Root provider có cùng identity giữa consumer

```ts
import { ThemeState } from './theme-state';

it('ThemeState được chia sẻ ở root nếu không override', () => {
  const a = TestBed.inject(ThemeState);
  const b = TestBed.inject(ThemeState);

  expect(a).toBe(b);
  a.setTheme('dark');
  expect(b.isDark()).toBeTrue();
});
```

Test này chứng minh **TestBed root injector** trả một instance. Nó không chứng minh service dùng chung giữa hai tab browser hoặc hai SSR requests. Nếu component khai báo `providers:[ThemeState]`, inject từ component đó sẽ trả instance khác root như đã giải thích ở mục 5.

## 13. TestBed: hủy service khi component bị phá hủy

Một component có thể được đưa vào `@if` rồi bị loại bỏ khi người dùng đóng panel. Điều quan trọng là test chứng minh **destroy thực sự xảy ra**, không chỉ DOM bị ẩn.

```ts
import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { CartEditorComponent } from './cart-editor';
import { CartDraftStore } from './cart-draft-store';

@Component({
  selector: 'app-editor-toggle-host',
  standalone: true,
  imports: [CartEditorComponent],
  template: `
    @if (show()) {
      <app-cart-editor />
    }
  `
})
class EditorToggleHost {
  readonly show = signal(true);
}

it('tắt @if destroy component provider, mở lại có store mới', async () => {
  const fixture = TestBed.createComponent(EditorToggleHost);
  await fixture.whenStable();

  const findEditor = () =>
    fixture.debugElement.query(By.directive(CartEditorComponent));

  const first = findEditor();
  const oldStore = first.injector.get(CartDraftStore);

  oldStore.add('BOOK-A', 120_000);
  expect(oldStore.itemCount()).toBe(1);

  fixture.componentInstance.show.set(false);
  await fixture.whenStable();

  expect(findEditor()).toBeNull();
  expect(oldStore.destroyed).toBeTrue();

  fixture.componentInstance.show.set(true);
  await fixture.whenStable();

  const next = findEditor();
  const newStore = next.injector.get(CartDraftStore);

  expect(newStore).not.toBe(oldStore);
  expect(newStore.itemCount()).toBe(0);

  fixture.destroy();
  expect(newStore.destroyed).toBeTrue();
});
```

Với Angular/TestBed cũ, cần dùng phương thức kích hoạt CD theo phiên bản phù hợp; đoạn test minh họa cơ chế hiện đại với Signal và `whenStable`. Nếu chỉ thay `@if` bằng `[hidden]` thì component không bị destroy, store vẫn là instance cũ và kết quả phải khác.

### 13.1. Nếu custom RouteReuseStrategy giữ handle thì sao?

Khi Router **detach và lưu component**, một test đơn thuần “đã đổi URL” chưa bảo đảm destroy. Muốn test route scope, phải dùng cấu hình Router tương ứng với ứng dụng, mô phỏng detach/attach hoặc automatic cleanup của version, rồi assert instance và `ngOnDestroy` thực tế.

## 14. Test RxJS và service scope: lifecycle không chỉ là identity

Một store component-scoped tự subscribe vào nguồn dài hạn. Test phải chứng minh nó ngừng nhận sự kiện sau destroy.

### 14.1. Fake feed đo subscribe và unsubscribe

```ts
import { Observable, Subject } from 'rxjs';

class FakePriceFeed {
  readonly source = new Subject<number>();
  subscribers = 0;
  teardowns = 0;

  readonly updates$ = new Observable<number>(subscriber => {
    this.subscribers++;

    const inner = this.source.subscribe(subscriber);

    return () => {
      this.teardowns++;
      inner.unsubscribe();
    };
  });
}
```

Test:

```ts
import { TestBed } from '@angular/core/testing';
import { PriceFeedApi } from './price-feed-api';
import { LocalPricePanelComponent } from './local-price-panel';

it('component provider dọn subscription khi panel destroy', () => {
  const fake = new FakePriceFeed();

  TestBed.configureTestingModule({
    providers: [
      { provide: PriceFeedApi, useValue: fake }
    ]
  });

  const fixture = TestBed.createComponent(LocalPricePanelComponent);
  const state = fixture.componentInstance.state;

  expect(fake.subscribers).toBe(1);
  fake.source.next(250_000);
  expect(state.lastPrice()).toBe(250_000);

  fixture.destroy();

  expect(fake.teardowns).toBe(1);
  fake.source.next(300_000);
  expect(state.lastPrice()).toBe(250_000);
});
```

Test này chứng minh subscription thuộc local state đã đóng. Nó **không** chứng minh root `PriceFeedApi` hoặc server socket bị destroy: fake vẫn tồn tại ở TestBed root injector, chỉ không còn subscriber local.

### 14.2. Test hủy HTTP khi panel đổi query hoặc destroy

Trong `ProductLookupStore` mục 9, `switchMap` hủy inner khi query khác đến, còn `toSignal` hủy toàn bộ pipeline khi scope component chết. Để kiểm chứng HTTP client:

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

it('HTTP A bị cancel khi B phát trong pipeline', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);
  const query$ = new Subject<string>();

  const sub = query$.pipe(
    switchMap(query =>
      http.get('/api/products', { params: { q: query } })
    )
  ).subscribe();

  query$.next('A');
  const requestA = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('q') === 'A'
  );

  query$.next('B');
  expect(requestA.cancelled).toBe(true);

  const requestB = httpMock.expectOne(r =>
    r.url === '/api/products' && r.params.get('q') === 'B'
  );
  requestB.flush([]);

  sub.unsubscribe();
  httpMock.verify({ ignoreCancelled: true });
});
```

Đây là test **RxJS/HTTP** trực tiếp, không phải test lifecycle của `ProductLookupComponent`. Muốn kết luận component destroy hủy inner, phải test thêm bằng fake API/teardown spy hoặc HTTP mock với lịch chạy Angular phù hợp; không ép `fixture.whenStable()` trong khi HTTP chưa flush nếu framework coi request đó là pending.

### 14.3. Vì sao `finalize` chưa đủ?

`finalize` chạy khi source `complete`, `error` **hoặc unsubscribe**. Nếu test chỉ đếm `finalize`, không biết nó chạy do user đổi query, component destroy hay HTTP đã trả xong. Dùng fake lưu lý do terminal hoặc `request.cancelled` để xác nhận chính xác trường hợp cần test.

## 15. Những lỗi thường gặp và phương án sửa

### 15.1. “Root giúp khỏi phải thêm providers nhiều nơi”

Nếu state riêng của từng editor được đưa lên root cho tiện, hai editor có thể chia sẻ bản nháp dù người dùng mong độc lập. Thay bằng component provider, hoặc factory/store instance có owner rõ ràng nếu state vượt qua một component cụ thể.

### 15.2. “Route provider sẽ tự biến mất khi rời route”

Không đúng với mọi version/cấu hình Router. Route injector thường được cache; cần xác định chính sách `withAutoCleanupInjectors` nếu phiên bản hỗ trợ, hoặc reset theo workflow ID/exit event, hoặc dùng component shell provider khi đúng nghiệp vụ.

### 15.3. “Đã dùng takeUntilDestroyed là chắc chắn hủy khi rời màn hình”

`DestroyRef` lấy từ **root service** sống theo root. `takeUntilDestroyed(rootDestroyRef)` không đóng subscription chỉ vì một component consumer rời đi. Lấy đúng scope, hoặc tạo subscription tại component và dùng component `DestroyRef`.

### 15.4. “Service scope được chọn theo nơi import class”

Import TypeScript không quyết định DI instance. Instance phụ thuộc **provider được Angular phân giải**; lazy import source code không đồng nghĩa có injector mới nếu không có configuration tạo scope mới.

### 15.5. “Hai Inject khác tên token nhưng cùng useClass sẽ chung state”

`useClass` có thể tạo hai instance ở hai token; muốn alias cùng instance dùng `useExisting`. Với object `useValue` mutable, có thể ngược lại: hai scope dùng **cùng tham chiếu**, không tự clone.

### 15.6. “NgRx luôn là global state và Signal luôn là local”

NgRx store thường được cung cấp ở root cho app-wide state, nhưng feature state có thể được đăng ký theo route/feature; Signal cũng có thể được tạo ở service root. **Phạm vi phụ thuộc owner/provider**, không phụ thuộc thư viện. Khi feature reducer/effect registration có scope riêng, phải test lifecycle theo phiên bản NgRx/Router và chính sách cleanup đã cấu hình.

### 15.7. “Ẩn bằng CSS là destroy service”

`[hidden]`, CSS class hoặc `display:none` không destroy component. Nếu muốn hủy instance, phải tháo component khỏi cây view, dùng `@if` hoặc chuyển route mà Router thực sự destroy (không detach để reuse).

### 15.8. “Mỗi instance service đều có quyền xem cùng dữ liệu”

Scope DI không phải phân quyền. Dữ liệu theo user/tenant cần phân vùng cache, invalidate khi đổi scope, kiểm tra request ID và xác thực ở backend. Component provider làm giảm rò rỉ state do giữ quá lâu, nhưng không thay thế bảo mật.

### 15.9. “Tạo service trong root rồi giữ tham chiếu ở component là component-owned”

Nếu provider của service nằm ở root, việc component giữ reference **không đổi** owner của service thành component. Khi component destroy, root vẫn giữ instance. Nếu component tự đăng ký callback vào root service, phải có unsubscribe/teardown độc lập dù root sống tiếp.

## 16. Bài thực hành: chọn phạm vi cho ba loại state

Ứng dụng Angular có ba vùng:

- **Hai editor giỏ hàng** mở đồng thời. Mỗi editor có `CartLine[]` và subtotal riêng. Người dùng có thể đóng một editor nhưng giữ editor khác.
- **Checkout feature** có `/checkout/shipping` và `/checkout/payment`; hai bước cần dùng chung địa chỉ/ phương thức thanh toán. Sản phẩm yêu cầu **mỗi lần bắt đầu checkout mới thì có draft sạch**, nhưng người dùng có thể quay lại bước shipping trong cùng flow.
- **Auth và lịch sử đơn hàng**: root auth coordinator được dùng ở nhiều trang. User A có thể logout rồi B login trong **cùng runtime**, không reload ứng dụng. HTTP orders đôi lúc trả muộn. Ứng dụng có thể chạy SSR.

### 16.1. Thiết kế ban đầu có vấn đề

```ts
@Injectable({ providedIn: 'root' })
class DraftStore {
  readonly lines = signal<CartLine[]>([]);
}

@Injectable({ providedIn: 'root' })
class OrdersStore {
  readonly orders = signal<Order[]>([]);
}

const routes: Routes = [
  {
    path: 'checkout',
    providers: [CheckoutFlowStore],
    children: [
      { path: 'shipping', component: ShippingPageComponent },
      { path: 'payment', component: PaymentPageComponent }
    ]
  }
];
```

Lập trình viên tin rằng: hai editor lấy DraftStore sẽ tự tách bản nháp; rời checkout sẽ xóa CheckoutFlowStore; logout sẽ tự destroy OrdersStore vì user không còn đăng nhập.

### 16.2. Yêu cầu

1. Chỉ ra ít nhất **ba sai lầm về vòng đời** trong thiết kế ban đầu.
2. Xác định provider scope phù hợp cho `DraftStore`, `CheckoutFlowStore` và `OrdersStore`, có lý do theo nhu cầu chia sẻ và thời điểm kết thúc.
3. Viết một ví dụ `@Component.providers` để hai editor có instance store khác nhau. Nếu một component con cần cùng store với parent, nó lấy từ đâu?
4. Với checkout, so sánh **component shell provider** và **route provider**. Nếu dùng route provider, cần chính sách reset nào? Tính năng cleanup route nào chỉ có từ Angular v22.2?
5. Thiết kế hành động logout A → B: phải xóa state/cache nào, dừng request nào, tránh việc response A ghi đè B thế nào?
6. Nêu lý do **`DestroyRef` ở root service** không biến mất khi một route component bị destroy.
7. Viết ít nhất bốn test: identity hai editor, reset sau destroy/tạo lại, teardown WebSocket, route reuse/cleanup hoặc logout race.
8. Với SSR, vì sao không nên đặt cache đơn hàng của A trong singleton toàn tiến trình?

### 16.3. Tự đối chiếu

**Editor:** đặt `DraftStore` ở `providers:[DraftStore]` của từng editor. Hai editor khác `ElementInjector`, nên có hai instance; child không override thì inject store từ ancestor. `@if` phá hủy editor A mới khiến store A được destroy, nhưng B vẫn hoạt động.

**Checkout:** có hai phương án đúng tùy trách nhiệm. Nếu state chỉ cần sống cùng shell checkout, cung cấp ở `CheckoutShellComponent.providers` để cleanup khi shell thực sự destroy. Nếu guard/resolver hoặc nhiều route con cần DI trước khi shell được tạo, đặt ở `Route.providers` và dùng flow ID/reset hoặc automatic cleanup có điều kiện (Angular **v22.2+** cung cấp `withAutoCleanupInjectors()`). Không dựa vào một lần đổi URL như bằng chứng destroy route injector; custom `RouteReuseStrategy` có thể giữ instance.

**Auth/orders:** có thể giữ auth coordinator ở root, nhưng orders private phải được reset/cancel theo sự kiện logout/đổi user/tenant/quyền. Cache key chứa scope phù hợp, reducer kiểm tra request ID, `switchMap` không được lọc mất logout. Nếu orders chỉ dùng tại một màn hình, component scope giúp cô lập; nếu nhiều màn hình cần chung, root store vẫn cần explicit session boundary.

**Test:** hai fixture của `CartEditorComponent` có store khác nhau; sau destroy một fixture, store của fixture đó ghi nhận teardown trong khi fixture khác không; `@if` false rồi true tạo instance mới; fake feed chứng minh subscription local đã unsubscribe; Router testing chứng minh chính sách reuse hoặc route injector cleanup; auth A logout B login rồi response A tới muộn không thay state B.

**SSR:** service/caches phải được cô lập đúng theo request và user; một singleton module-level dùng chung process cho đơn hàng private có thể lộ dữ liệu cross-request, bất kể frontend dùng provider root hay component.

## 17. Checklist code review và tài liệu

Trước khi chấp nhận vị trí provider của một state service, hãy tự hỏi:

- State phục vụ **toàn app, một feature, một màn hình hay một instance modal/editor**?
- Nó phải kết thúc khi **đóng component, rời flow, logout, đổi tenant/quyền**, hay app destroy?
- Provider đang nằm ở `providedIn:'root'`, `ApplicationConfig.providers`, `Route.providers`, `Component.providers` hay `viewProviders`?
- Nếu có provider cùng token ở nhiều tầng, consumer thực sự inject **instance nào**?
- Có nhầm **đăng ký provider** với **instance đã được tạo** không?
- Một component child có cần share store ancestor không? Có vô tình khai báo lại provider ở child làm nó có state riêng?
- Có projected content không? `viewProviders` có chặn visibility ngoài ý muốn không?
- Với route provider, đã kiểm tra route injector retention, `RouteReuseStrategy` và API auto cleanup theo version chưa?
- Nếu component chỉ bị ẩn CSS, state/subscription có còn sống theo thiết kế không?
- `takeUntilDestroyed`/`toSignal`/`toObservable` được tạo trong injector nào, và injector ấy thực sự destroy khi nào?
- Producer root/WebSocket chia sẻ có cơ chế refCount/teardown riêng, không bị hiểu nhầm là sẽ dừng khi một view rời đi?
- Root store chứa dữ liệu phiên người dùng có reset rõ ràng khi logout/đổi account/tenant/quyền không?
- HTTP lỗi hoặc response cũ có bị giữ trong cache/shared store sau khi scope thay đổi không?
- NgRx feature state và Effects có vòng đời phù hợp với module/route không?
- Có test identity, destroy, teardown, route reuse và auth race không?
- SSR có cô lập dữ liệu private theo request và bảo vệ khỏi global singleton không?

### Tài liệu Angular chính thức

- [Angular — Hierarchical injectors](https://angular.dev/guide/di/hierarchical-dependency-injection).
- [Angular — Defining dependency providers](https://angular.dev/guide/di/defining-dependency-providers).
- [Angular — Debugging DI; providers so với viewProviders](https://angular.dev/guide/di/debugging-and-troubleshooting-di).
- [Angular — Route providers](https://angular.dev/guide/routing/define-routes).
- [Angular — Route interface, providers và EnvironmentInjector](https://angular.dev/api/router/Route).
- [Angular — Route reuse và cleanup injector](https://angular.dev/guide/routing/customizing-route-behavior).
- [Angular — withAutoCleanupInjectors API (v22.2+)](https://angular.dev/api/router/withAutoCleanupInjectors).
- [Angular — DestroyRef API](https://angular.dev/api/core/DestroyRef).
- [Angular — RxJS interoperability](https://angular.dev/ecosystem/rxjs-interop).

**Ghi nhớ:** phạm vi provider chính là **ranh giới sở hữu một instance service**, nhưng thời điểm kết thúc chỉ rõ khi ta biết **injector nào thực sự bị destroy**. `root` không tự reset ở logout; `route` không bảo đảm destroy khi đổi URL; `component` chỉ dọn khi component thật sự bị hủy, không phải lúc bị ẩn. Chọn scope theo thời gian sống nghiệp vụ, giữ đường cập nhật Signals/RxJS một chiều, gắn cleanup đúng `DestroyRef` và kiểm thử instance identity, teardown, route reuse lẫn chuyển phiên. Khi đó state mới không tràn từ editor này sang editor khác hoặc từ người dùng trước sang người dùng sau.
